"""C / The last white cloud. Synthesize the co-moving exterior, then audit the PCM.

Run with Blender's Python 3.11. All sounds are synthesized locally.
"""
from pathlib import Path
import wave
import numpy as np

HERE = Path(__file__).resolve().parent
RATE = 48_000
N = 16_292 * RATE // 1000
T = np.arange(N, dtype=np.float64) / RATE
CUTS = (np.array([112, 196, 280]) * (RATE // 24)).tolist()
SHOTS = [slice(i, j) for i, j in zip([0] + CUTS, CUTS + [N])]
XFADE = 2400  # 50 ms, centred on the picture cut
TAU = 2 * np.pi

# Long, fresh noise records. Trim almost 300 ms of filter guard at each end.
FFT_N = 810_000
LOG_F = np.log2(np.maximum(1., np.fft.rfftfreq(FFT_N, 1 / RATE)))


def amp(db):
    return np.power(10., db * .05)


def rms(x):
    return np.sqrt(np.mean(x * x))


def db(x):
    return 20 * np.log10(max(x, 1e-12))


def ease(x):
    return .5 - .5 * np.cos(np.pi * np.clip(x, 0, 1))


def line(*knots):
    """Raised cosine between successive (seconds, value) control points."""
    times, values = np.array(knots).T
    return interpolate(T, times, values)


def interpolate(t, times, values):
    u = np.interp(t, times, np.arange(len(times)))
    i = np.minimum(u.astype(np.int32), len(times) - 2)
    f = .5 - .5 * np.cos(np.pi * (u - i))
    return values[i] * (1 - f) + values[i + 1] * f


def views(a, b, c, d):
    """Four perspectives on the same waveform, crossfaded at unity sum."""
    v = (a, b, c, d)
    y = np.full(N, a, dtype=float)
    for cut, old, new in zip(CUTS, v, v[1:]):
        i = cut - XFADE // 2
        y[i:i + XFADE] = old + (new - old) * ease(np.linspace(0, 1, XFADE))
        y[i + XFADE:] = new
    return y


def levels(*db_values):
    return views(*amp(np.asarray(db_values, float)))


def swell(t, before, after):
    """Two-sided Gaussian. Durations are distances to half amplitude."""
    return np.exp2(-np.square((T - t) / np.where(T < t, before, after)))


def flutter(rng, period, depth):
    """Irregular times as well as levels. Interpolate the smooth control at 2 kHz."""
    count = int(2 * (T[-1] + 3 * period) / period) + 3
    times = np.cumsum(period * rng.uniform(.55, 1.45, count)) - 2 * period
    coarse = T[::24]
    y = interpolate(coarse, times, rng.uniform(-depth, depth, count))
    return np.interp(T, coarse, y)


def field(rng, spectrum, pan, coherence, gain, lag_us=0, rate_change=None):
    """One shaped direct field and two independent diffuse components.

    Spectrum is relative dB of amplitude vs frequency in Hz. Coherence is
    the fraction of common power. Pan is -1..1. For moving air the common
    component reaches one ear slightly earlier. Keep the first mono notch
    above the useful band by reducing the delay in the upper registers.
    """
    hz, dbs = np.asarray(spectrum).T
    shape = amp(np.interp(LOG_F, np.log2(hz), dbs))
    shape[0] = 0
    guard = (FFT_N - N) // 2
    if rate_change is not None:
        # Compress the eddy spacing slightly as the local flow speeds up.
        # Read the padded stream, with no wrap or changes to cue timing.
        read = np.arange(N) + guard + np.cumsum(rate_change)
        assert read.min() >= 0 and read.max() < FFT_N-1
        i = read.astype(np.int32)
        part = read - i

    def noise():
        z = np.fft.rfft(rng.standard_normal(FFT_N))
        z *= shape
        a = np.fft.irfft(z, FFT_N)
        a = (a[guard:guard + N] if rate_change is None
             else a[i] * (1-part) + a[i+1] * part)
        return a / rms(a)

    direct = np.sqrt(coherence) * noise()
    diffuse = np.sqrt(1 - coherence)
    ears = []
    for sign in (-1, 1):
        lead = (np.interp(T + sign*pan*lag_us*.5e-6, T, direct)
                if lag_us else direct)
        ears.append((lead + diffuse * noise()) * gain * np.sqrt(1 + sign * pan))
    return np.stack(ears)


def exhaust():
    """Large pressure cells in the merged exhaust, then shorter eddies near the lip."""
    r = np.random.default_rng(37601)
    p = views(-.235, .115, -.395, -.31)
    # The launch perspective carries over the first bar. Let the lowest
    # frequencies go first. The nozzles themselves are screened in S2.
    pressure = line((0, 0), (1.12, -.35), (2.25, -3.7), (2.92, -3.9),
                    (4.64, -8.8), (6.95, -13), (8.2, -16), (10.7, -22), (14, -42))
    breathing = flutter(r, .32, 1.65) + flutter(r, .057, 1.0)
    body = field(r, [(14,-74), (26,-25), (46,-3), (68,0), (114,-3), (194,-12),
                     (330,-29), (650,-62), (1200,-95)],
                 .63*p, .79, levels(-18.5,-23.7,-31.5,-45) * amp(pressure + breathing))
    # Faster mixing noise is carried by the pressure waves, a little later
    # at the fine scale. Avoid a constant white top or a second ignition.
    gust = np.tanh((body[0] + body[1]) / (.18 * amp(pressure) + .01))
    edge = line((0,0), (2.33,-1.1), (4.68,-2.8), (6.4,-3.7), (8.2,-6.6),
                (11.66,-13), (14.05,-32))
    grain = amp(edge + .62*breathing + flutter(r,.014,1.65))
    body += field(r, [(38,-61),(85,-24),(150,-7),(235,0),(380,-3),(790,-12),
                      (1540,-24),(3200,-49),(6600,-91)],
                  p, views(.48,.64,.45,.4), levels(-24,-27,-38,-53) * grain * (1 + .23*gust))
    delayed = np.pad(gust[:-17], (17, 0), mode='edge')
    body += field(r, [(185,-61),(465,-21),(890,-5),(1500,0),(2440,-6),
                      (3960,-18),(6200,-36),(11000,-81)],
                  1.12*p, .38, levels(-37,-32.8,-53,-66) * grain *
                  amp(flutter(r,.006,2.45)) * (1 + .28*delayed))
    return body


def cores():
    """Four turning machines behind the rush. Frequencies are design pitches."""
    r = np.random.default_rng(37602)
    out = np.zeros((2, N))
    blade = np.zeros_like(out)
    air = np.random.default_rng(37612)
    # Over the port wing the direct path to the shafts is screened.
    # Keep a little rotation through the structure, with a more diffuse
    # pressure field around it. The shaft speeds themselves stay steady.
    path = np.random.default_rng(37622)
    wing_view = views(0,1,0,0)
    screen = wing_view * line((4.59,.28),(5.31,.58),(5.83,1),(6.67,.72),
                              (7.55,.89),(8.19,1))
    direct = amp(-1.7*wing_view - 5.7*screen)
    scattered = .29*wing_view + .42*screen
    duct_phase = (1.35, 1.73, 2.12, 2.38)
    drift = line((0,-1.1),(2.85,-.76),(6.52,.73),(9.5,1.03),(15.8,1.37))
    # Two pairs viewed through the airframe. Very little of each shaft
    # reaches the front. Use accumulated phase through the changes of view.
    for i, offset in enumerate((-.81, .46, -.16, 1.04)):
        pan = views(-.175, (.19 if i < 2 else .41), -.42, -.29)
        hz = 103 + offset + drift + flutter(r,.45,.21) + flutter(r,.031,.18)
        phi = r.uniform(0,TAU) + np.cumsum(hz) * (TAU / RATE)
        hp = np.cumsum(158 + 1.44*offset + .56*drift + flutter(r,.18,.37)) * (TAU / RATE)
        signal = (.82*np.sin(phi) + .31*np.sin(2*phi+r.uniform(0,TAU))
                  + .21*np.sin(3*phi+r.uniform(0,TAU)) + .52*np.sin(hp+r.uniform(0,TAU))
                  + .14*np.sin(4*hp+r.uniform(0,TAU)))
        # Smooth, independently varying propagation paths, one per duct.
        # At 103 Hz a quarter cycle corresponds to about 0.7 m in cold air.
        spread = -duct_phase[i] + flutter(path,.061,1.35) + flutter(path,.021,.59)
        wash = (.82*np.sin(phi + spread) + .29*np.sin(2*(phi + spread))
                + .18*np.sin(3*(phi + spread)) + .5*np.sin(hp + 1.5*spread))
        signal = direct*signal + scattered*wash
        signal *= amp(flutter(r,.25,2.1) + flutter(r,.037,.85))
        # Ragged peaks tied to each rotor, with phase scattered by
        # turbulent ducts. The high orders should almost dissolve into air.
        teeth = (.56*np.sin(7*phi + flutter(air,.021,2.27)) +
                 .62*np.sin(17*phi + flutter(air,.009,2.65)) +
                 .26*np.sin(19*hp + flutter(air,.005,2.74)))
        teeth *= amp(flutter(air,.08,2.32) + flutter(air,.018,1.86))
        for channel, sign in enumerate((-1, 1)):
            out[channel] += signal * np.sqrt(1 + sign*pan)
            blade[channel] += teeth * np.sqrt(1 + sign*pan)
    decay = line((0,0),(4.67,-1.0),(6.55,-1.5),(8.18,-4.8),(10.97,-10),(13.92,-38))
    # Above the wing we still get the duct colour. At the nose let the
    # pitched part recede first or it hangs in the gap below the wind.
    out *= levels(-33.6,-36.4,-54.2,-64.0) * amp(decay)
    out += blade * levels(-46.8,-42.6,-70,-82) * amp(decay)
    # No pure sine out on its own. A slightly ragged compressor colour
    # comes through the port wing, then disappears with the change of side.
    out += field(r, [(58,-64),(112,-22),(172,-6),(315,0),(365,-8),(468,-4),
                     (687,-16),(940,-18),(1490,-16),(1710,-8),(1930,-20),
                     (2420,-24),(2990,-16),(3210,-26),(5100,-70)],
                 views(-.23,.305,-.47,-.33), .54,
                 levels(-35,-32,-48,-65)*amp(decay+flutter(r,.148,1.5)))
    return out


def wing():
    r = np.random.default_rng(37603)
    # The change of loading is heard in the airflow through and past the
    # outer hinge. Flex modulates that air briefly, without a servo cue.
    pass_by = swell(5.83, .217, .314)
    settle = swell(6.28, .26, .405)
    t = np.maximum(T-5.79, 0.)
    flex = np.sin(TAU * (3.15*t - .11*t*t)) * np.exp(-2.68*t) * ease(t/.084)
    change = 4.28*pass_by + 1.4*settle + 1.94*flex
    leave = line((0,-1.5),(3.72,0),(4.69,-.5),(6.14,-1.15),
                 (8.14,-4.1),(10.76,-10),(13.94,-33))
    gust = flutter(r,.21,1.34) + flutter(r,.026,1.15)
    motion = views(-.21,.29,-.45,-.34)
    motion -= views(0,.485,0,0)*line((4.94,0),(5.91,1),(6.68,.91),(8.12,.36))
    stream = .136*pass_by - .06*settle + .081*flex + flutter(r,.094,.021)
    y = field(r, [(45,-68),(98,-27),(166,-7),(270,0),(490,-6),
                  (840,-14),(1500,-39),(3200,-78)],
              .7*motion, views(.52,.63,.42,.41),
              levels(-31,-27.7,-38,-52)*amp(leave+gust+.57*change), lag_us=350)
    y += field(r, [(123,-56),(320,-21),(550,-7),(730,-2),(990,-4),
                   (1320,0),(1960,-8),(3000,-15),(5060,-39),(8600,-88)],
               motion, views(.38,.6,.38,.36),
               levels(-37,-29.2,-48,-64)*amp(leave+.75*gust+change+flutter(r,.011,1.38)),
               lag_us=165, rate_change=stream)
    y += field(r, [(620,-64),(1400,-25),(2260,-5),(2850,0),(4680,-5),
                   (6100,-13),(8400,-33),(12400,-78)],
               motion-.07, .43,
               levels(-52,-38,-68,-82)*amp(leave+gust+1.38*change+flutter(r,.005,1.82)),
               rate_change=stream*.77)
    return y


def forebody():
    """From probe to cheek. The wide rush thins to close, smooth slider flow."""
    r = np.random.default_rng(37604)
    p = views(.26,.42,.211,.102)
    p -= views(0,0,1,0) * line((8.56,0),(9.45,.106),(10.64,.17),(11.56,.209))
    p -= line((11.85,0),(12.83,.229),(13.78,.121))
    clear = line((0,-1.3),(4.63,0),(8.2,-.25),(8.77,.28),(9.33,-2.4),
                 (10.03,-1.62),(11.66,-3.4),(12.72,-5.9),(14.05,-15.6),(16.3,-17.1))
    sweep = flutter(r,.31,1.0) + flutter(r,.051,.73)
    # Let the fine edge show through as the white leaves the point.
    # A little lower air follows the camera onto the slider before the
    # curl takes it away. Avoid an abrupt change of scale in the treble.
    uncover = views(0,0,1,0)*ease((T-10.78)/.82)
    tail = views(0,0,0,1)*(1 - ease((T-11.7)/.71))
    y = field(r, [(50,-68),(121,-30),(224,-9),(412,0),(620,-5),(920,-9),
                  (1640,-23),(3450,-58),(6200,-84)],
              p, .53, levels(-36,-37,-27.9,-33.7) * amp(clear*1.36+sweep+2.7*tail), lag_us=320)
    arc = p + views(.097,.097,.071,.097) - .187*swell(9.38,.41,.64)
    y += field(r, [(181,-74),(410,-39),(738,-16),(1150,-3),(1680,0),
                   (2410,-4),(3530,-12),(5430,-24),(9200,-58),(12000,-81)],
               arc, views(.35,.4,.57,.69), levels(-43,-41,-30.8,-32.1) *
               amp(clear+.67*sweep+1.2*tail+flutter(r,.017,.94)), lag_us=128)
    y += field(r, [(1200,-68),(2120,-29),(3060,-9),(4270,0),(5570,-2),
                   (6830,-9),(9200,-26),(13600,-72)],
               arc, .36, levels(-60,-55,-44,-39.6) *
               amp(clear*.73+sweep+1.9*uncover+flutter(r,.009,1.21)))
    return y


def seals(far):
    """Different edges on the same slider. Leave their dry hiss unbroken."""
    r = np.random.default_rng(37605 + int(far))
    # The near pane drifts left towards the dial match as the curl leaves.
    follow = ease((T-11.75)/3.53)
    p = views(.25,.4,(-.035 if far else .012),(.34 if far else -.088))
    p -= (.12 if far else .165)*follow
    # The turbulence at each bezel relaxes as the glaze of white leaves it.
    release = 13.68 if far else 13.11
    colour = line((8.16,-2.8),(10.37,-.5),(11.7,-.58),(release-.32,-.32),
                  (release+.29,-4.1),(16.3,-4.75))
    fibre = flutter(r,.205,.68) + flutter(r,.036,.47) + flutter(r,.006,.38)
    tilt = -2.6 - 2.6*line((13.56,0),(13.97,1)) if far else 0.
    # Pick up the same thread on both sides of the cut. At this range
    # give the curl the bright edge and let the gasket stay underneath.
    reveal = views(0,0,1,0)*ease((T-10.76)/.84)
    blue = 0 if far else (.66*views(0,0,0,1) + 1.55*ease((T-13.31)/.71))
    drift = amp(colour+fibre+tilt+blue+2.45*reveal)
    # In clear air the two edges slowly converge in colour. Keep moving
    # through the join into the cabin without another accent on the hold.
    stretch = line((12.26,0),(13.12,-.034),(13.93,.008),(16.29,.098))
    if far:
        stretch *= -.65
    centre = 4190 if far else 3510
    y = field(r, [(460,-84),(1200,-38),(centre*.57,-15),(centre*.84,-3),
                  (centre,0),(centre*1.26,-4),(centre*1.76,-15),
                  (centre*2.40,-36),(13450,-82)],
              p, views(.3,.38,.46,.67), levels(-np.inf,-np.inf,-42.8,-37.5)*drift,
              rate_change=stretch)
    y += field(r, [(320,-72),(890,-22),(1310,-5),(1660,0),(2430,-5),
                   (3700,-36),(7200,-84)],
               p, .49, levels(-np.inf,-np.inf,-42.1,-40.5) *
               amp(2.43*colour+tilt+flutter(r,.11,.91)))
    y += field(r, [(2700,-80),(4260,-32),(5710,-7),(7130,0),(8650,-9),
                   (10900,-26),(15500,-70)],
               p, .41, levels(-np.inf,-np.inf,-60,-50.5)*drift*amp(2.75*reveal))
    return y


def shreds():
    """Air disturbed by streaks of high ice. A common front and finer unsteady tails."""
    r = np.random.default_rng(37607)
    # The pressure wake lasts longer than the fine turbulent front. The
    # last three parameters set the width in metres, time offset of the
    # front in seconds and relative level of high frequency turbulence.
    # A negative offset puts a torn edge ahead of its wake. The narrowest
    # front has a characteristic crossing time of about one frame.
    # t, rise, fall, dB, entry pan, exit pan, width, offset, fine dB
    passes = [(1.04,.17,.25,-3.1,.39,-.32,41,-.070,-1.4),
              (2.29,.24,.34, .2,.45,-.52,59,-.11,  .4),
              (2.77,.071,.165,-4.3,.22,-.39,27,.012,1.8),
              (3.94,.115,.253,-1.4,.49,-.32,34,-.031,1.2),
              (5.33,.16,.245,-1.1,.34,-.21,21,-.082, .2),
              (6.95,.24,.346,-2.6,.44,-.46,48, .061,-1.6),
              (8.73,.125,.227,-2.8,.46,-.26,19,-.046,1.4),
              (9.39,.20,.256, .0,.31,-.51,36,-.059,-.4),
              (10.72,.107,.204,-2.2,.41,-.39,15,.026,1.7),
              (12.32,.282,.425,-.8,.52,-.27,87,.019,-.76)]
    air = np.zeros(N)
    grain = np.zeros(N)
    position = np.zeros(N)
    front = np.zeros(N)
    traverse = np.zeros(N)
    for c, a, b, trim, p, q, span, offset, fine in passes:
        s = slice(max(0,round((c-4*a)*RATE)), min(N,round((c+4*b)*RATE)))
        u = T[s]-c
        w = np.exp2(-(u / np.where(u<0,a,b))**2) * amp(trim)
        air[s] += w
        wake = p + (q-p)*ease((u+.92*a)/(.92*a+1.05*b))
        position[s] += w*wake
        dt = span/350.
        v = (u-offset)/dt
        # Front, then the longer, ragged lee. Let the finest thread
        # travel while the softer wake is still filling the field.
        weight = np.exp2(-np.square(v/np.where(v<0,.54,1.23)))
        f = (.22*w + weight*amp(trim)) * amp(fine)
        track = p+(q-p)*ease((v+.68)/1.57)
        front[s] += f
        traverse[s] += f*track
        step = -1.7*a
        while step < 2.2*b:
            length = r.uniform(.011,.064)
            grain[s] += f * amp(r.uniform(-5.1,.7)) * np.exp2(-((u-step)/length)**2)
            step += r.uniform(.042,.136)
    p = position / (air + .001)
    edge = traverse / (front + .001)
    # Leave the carriers independent of the number of small wisps.
    r = np.random.default_rng(37617)
    trace = flutter(r,.024,1.59) + flutter(r,.008,1.35)
    sweep = .205*edge + flutter(r,.065,.028)
    # S1. The broad first break is well away from the mount. The next
    # comes very close. Its little splinter stays over the wing on the
    # left instead of starting a fresh crossing from the right.
    splinter = line((2.50,0),(2.71,1),(2.81,1),(3.05,0))
    edge -= .28*splinter
    p -= .23*splinter
    y = field(r, [(52,-74),(120,-29),(240,-6),(365,0),(590,-3),
                  (940,-8),(1630,-21),(3100,-46),(6100,-83)],
              p*.82, .55, levels(-27.6,-31.6,-31.8,-41.5)*air*amp(trace*.63),
              lag_us=380)
    y += field(r, [(235,-78),(598,-31),(1140,-11),(1950,0),(2820,-3),
                   (4230,-10),(6630,-26),(11500,-77)],
               .43*p+.57*edge, views(.49,.52,.57,.62), levels(-31.2,-32.1,-31.5,-34.) *
               (.39*air+.45*front+.47*grain) * amp(trace),
               lag_us=126, rate_change=sweep)
    y += field(r, [(850,-76),(2410,-28),(4020,-5),(5690,0),(8200,-9),
                   (10300,-24),(15500,-74)],
               edge, .32, levels(-43,-42.1,-39.8,-36.7)*(.37*front+.97*grain) *
               amp(trace + flutter(r,.003,2.45)),
               rate_change=.64*sweep)
    # Approximate the loss of the fine edge with range. Mix a smoothed
    # copy of this same pressure record into the more distant passes.
    # Symmetric taps keep the arrival times and stereo delays intact.
    distance = line((0,57),(1.25,57),(1.98,10),(2.45,10),(2.75,25),
                    (3.1,25),(3.73,42),(4.18,38),(4.62,10))
    haze = .95*(distance-10)/47
    taps = np.exp(-.5*(np.arange(-9,10)/2.15)**2)
    for ch in y:
        first = ch[:CUTS[0]]
        first += haze[:CUTS[0]] * (np.convolve(first, taps/taps.sum(), 'same') - first)
    return y + forked_wake()


def forked_wake():
    """The two ends of the last moving veil overlap on the slider."""
    r = np.random.default_rng(37627)
    # Feed both wakes while the same front is crossing the crown. The
    # nearer, rougher stream opens out to the left and disperses first.
    # The finer one becomes exposed as that side falls away.
    near = line((12.26,0),(12.61,.67),(12.84,1),(13.055,.82),(13.36,0))
    far = line((12.49,0),(13.02,.56),(13.27,1),(13.55,.67),(13.89,0))
    left = line((12.31,.06),(12.74,-.396),(13.17,-.508))
    right = line((12.42,.1),(13.31,.448),(13.77,.23))
    ripple = flutter(r,.116,1.2) + flutter(r,.018,.87)
    y = field(r, [(290,-63),(740,-24),(1360,-7),(1970,-1),(2830,0),(4260,-9),
                  (6100,-21),(9700,-56),(14200,-93)],
              left,.66, near*amp(-35.95+ripple+flutter(r,.008,1.6)),
              lag_us=104, rate_change=.09*near)
    y += field(r, [(630,-67),(1600,-26),(2870,-9),(3960,-1),(4940,0),
                   (6750,-9),(8400,-20),(12900,-69)],
               right,.61, far*amp(-38.55+ripple+flutter(r,.012,1.57)),
               lag_us=65, rate_change=-.107*far)
    return y


def high_air():
    r = np.random.default_rng(37608)
    breeze = flutter(r,1.15,.89) + flutter(r,.227,.52)
    # Let the background lose a little level with the receding bass and
    # lean back in under the last curl. These are slow changes, no gating.
    breeze += line((0,1.6),(1.1,.96),(3.1,-.2),(4.5,-1.4),(5.55,0),
                   (8.05,-1),(9,.05),(11.5,-.48),(12.33,.56),(15.8,-.81))
    # Some of the diffuse field stays with the low rush until the crown clears.
    breeze -= 1.9*ease((T-11.86)/.65)
    return field(r, [(58,-67),(126,-24),(233,-6),(394,0),(610,-4),(1210,-11),
                     (2500,-16),(4480,-28),(7600,-58),(13500,-93)],
                 flutter(r,1.8,.082), .26, levels(-44,-49,-52,-60.7)*amp(breeze))


def render():
    layers = {'Exhaust':exhaust(), 'Cores':cores(), 'Wing':wing(),
              'Forebody':forebody(), 'Near seal':seals(False), 'Far seal':seals(True),
              'Shreds':shreds(), 'High air':high_air()}
    env = ease(T/.4) * ease(T[::-1]/.6)
    mix = sum(layers.values()) * env
    master = amp(-4.25) / np.max(np.abs(mix))
    # Keep the layer measurements on the same scale as the PCM mix.
    for layer in layers.values():
        layer *= env * master
    mix *= master
    assert np.all(np.isfinite(mix)) and np.max(np.abs(mix)) < amp(-3)
    # Triangular dither just at quantization. Taper it below the last few
    # sample values at each end so the splice itself is digital zero.
    rng = np.random.default_rng(19730630)
    dither = (rng.random(mix.shape)-rng.random(mix.shape)) * np.minimum(1., 50*env)
    pcm = np.rint(mix.T * 32768 + dither.T).astype('<i2')
    return layers, pcm


def write_file(pcm, target, layers):
    """Read the temporary WAV back and pass every check before replacing the last mix."""
    tmp = target.with_suffix('.wav.tmp')
    with wave.open(str(tmp), 'wb') as w:
        w.setparams((2, 2, RATE, N, 'NONE', 'not compressed'))
        w.writeframes(pcm.tobytes())
    with wave.open(str(tmp), 'rb') as w:
        assert w.getparams()[:4] == (2, 2, RATE, N)
        saved = np.frombuffer(w.readframes(N), dtype='<i2').reshape(-1,2)
        assert np.array_equal(saved, pcm)
    report = audit(layers, saved.T.astype(float) / 32768)
    tmp.replace(target)
    return report


def peak(x):
    return np.max(np.abs(x))


def energy_bands(stereo):
    """Sum spectral energies of both channels. Include 200 and 2000 Hz in the middle."""
    n = stereo.shape[1]
    powers = np.sum(np.abs(np.fft.rfft(stereo, axis=1))**2, axis=0)
    powers[1:(n+1)//2] *= 2
    k = np.arange(len(powers)) * RATE
    totals = np.array([powers[k < 200*n].sum(),
                       powers[(k >= 200*n) & (k <= 2000*n)].sum(),
                       powers[k > 2000*n].sum()])
    assert np.isclose(totals.sum() / (2*n*n), rms(stereo)**2)
    return 100 * totals / totals.sum()


def interpolated_peak(stereo):
    """4x bandlimited reconstruction of the whole faded record."""
    result = 0.
    for channel in stereo:
        z = np.fft.rfft(channel)
        z[-1] *= .5
        result = max(result, peak(np.fft.irfft(z, N*4))*4)
    return result


def sliding_bed_gap(layers):
    """Compare the air with the loudest single layer in every 100 ms window."""
    def energy(x):
        width = RATE // 10
        acc = np.empty(x.shape[1] + 1)
        acc[0] = 0
        np.cumsum(np.sum(x*x, axis=0), out=acc[1:])
        return acc[width:] - acc[:-width]

    bed = energy(layers['High air'])
    assert np.all(bed > 0)
    highest = bed.copy()
    for tag, x in layers.items():
        if tag != 'High air':
            np.maximum(highest, energy(x), out=highest)
    delta = 10*np.log10(highest/bed)
    return delta.min(), delta.max()


def audit(layers, pcm):
    """All mix checks use read-back samples. Only source RMS is pre-quantization."""
    corr = np.corrcoef(pcm)[0, 1]
    tp = interpolated_peak(pcm)
    assert np.all(pcm[:, [0,-1]] == 0)
    assert peak(pcm) < amp(-3) and tp < amp(-3)
    assert -.2 < corr < .9
    assert peak(sum(layers.values()) - pcm) < 1.51 / 32768
    report = [
        '## Measurements from ambience.wav',
        '',
        f'**{N/RATE:.3f} s · {RATE:,} Hz · stereo · signed 16-bit PCM.** '
        f'{N:,} stereo frames, {N:,} samples per channel, {2*N:,} sample values in all. '
        'At 24 fps the 391 picture frames span 782,000 samples per channel. '
        'The requested duration leaves 16 extra samples per channel at the faded tail. '
        'The 0.400 s rise and 0.600 s fade use half cosines. Both channels start and end at zero.',
        '',
        f'**Peak {db(peak(pcm)):.2f} dBFS · RMS {db(rms(pcm)):.2f} dBFS · L/R correlation {corr:.4f}.** '
        f'The 4× interpolated peak is {db(tp):.2f} dBFS. The mono average loses '
        f'{db(rms(pcm)/rms(pcm.mean(axis=0))):.2f} dB RMS. '
        'Full scale is 32,768 counts. Peak uses the larger absolute sample in either channel. '
        'Combined RMS is the square root of the mean of the squared samples over both channels.',
        '',
        '### Perspective and spectrum',
        '',
        'Percentages use the sum of left and right spectral energies over each exact interval. '
        'The middle band includes both boundaries. Levels are in dBFS.',
        '',
        '| Interval | Peak | RMS | L/R correlation | <200 Hz | 200 Hz–2 kHz | >2 kHz |',
        '|---|---:|---:|---:|---:|---:|---:|'
    ]
    for i, window in enumerate([slice(0,N)] + SHOTS):
        x = pcm[:,window]
        low, mid, high = energy_bands(x)
        label = f'S{i}' if i else 'Whole'
        report.append(f'| {label} | {db(peak(x)):.2f} | {db(rms(x)):.2f} | '
                      f'{np.corrcoef(x)[0,1]:.4f} | {low:.3f}% | {mid:.3f}% | {high:.3f}% |')
    report.extend([
        '',
        '### Source RMS in dBFS',
        '',
        'Each source carries its mix gain, pan, crossfades and end fades. '
        'Source measurements precede the final triangular dither. '
        'A dash means the source is absent. The tiny seal levels at the end of S2 are the incoming crossfade.',
        '',
        '| Source | S1 | S2 | S3 | S4 |',
        '|---|---:|---:|---:|---:|'
    ])
    for name, audio in layers.items():
        row = [rms(audio[:,s]) for s in SHOTS]
        report.append('| ' + name + ' | ' +
                      ' | '.join(f'{db(v):.2f}' if v else '—' for v in row) + ' |')
    gaps = [max(db(rms(x[:,s])) for x in layers.values()) -
            db(rms(layers['High air'][:,s])) for s in SHOTS]
    assert min(gaps) >= 20 and max(gaps) <= 30
    min_gap, max_gap = sliding_bed_gap(layers)
    assert 20 <= min_gap <= max_gap <= 30, (min_gap, max_gap)
    report += [
        '',
        f'The continuous high air sits {min(gaps):.1f}–{max(gaps):.1f} dB below the strongest source in each shot. '
        f'Across all 100 ms windows, sliding one sample at a time, that gap ranges from {min_gap:.1f} to {max_gap:.1f} dB. '
        'The four shaft pitches drift around 103 Hz with a second set near 158 Hz. '
        'These are sound design choices. Uneven higher partials follow the same rotations.',
        '',
        '### Picture cuts',
        '',
        f'At each cut a raised cosine crossfade lasts {XFADE*1000/RATE:.0f} ms '
        f'({XFADE:,} samples), split equally on either side of the cut. '
        'The maximum steps compare neighbours within each channel from 100 ms before to 100 ms after. '
        'The last column isolates the two samples straddling the cut itself.',
        '',
        '| Join | Cut time (s) | Sample index from zero | Max L (counts) | Max R (counts) | Largest step / full scale | At cut / full scale |',
        '|---|---:|---:|---:|---:|---:|---:|'
    ]
    for i, cut in enumerate(CUTS, 1):
        side = RATE // 10
        step = np.abs(np.diff(pcm[:,cut-side:cut+side+1], axis=1))
        left, right = np.rint(step.max(axis=1) * 32768).astype(int)
        report.append(f'| S{i} → S{i+1} | {cut/RATE:.6f} | {cut:,} | {left:,} | {right:,} | '
                      f'{step.max():.6f} | {step[:,side-1].max():.6f} |')
    report += [
        '',
        '### Levels by second',
        '',
        '| Seconds | Peak dBFS | RMS dBFS | Left RMS | Right RMS | L/R correlation |',
        '|---|---:|---:|---:|---:|---:|'
    ]
    for a in range(0,N,RATE):
        b = min(N,a+RATE)
        x = pcm[:,a:b]
        report.append(f'| {a/RATE:g}–{b/RATE:g} | {db(peak(x)):.2f} | {db(rms(x)):.2f} | '
                      f'{db(rms(x[0])):.2f} | {db(rms(x[1])):.2f} | {np.corrcoef(x)[0,1]:.4f} |')
    report += [
        '',
        '### Last curl',
        '',
        'Positive channel differences favour the right. The final interval is the hold on blue up to the start of the delivery fade.',
        '',
        '| Cue | Seconds | RMS dBFS | Right minus left (dB) | >2 kHz |',
        '|---|---|---:|---:|---:|'
    ]
    for cue, a, b in [('Across crown',12.23,12.42), ('Near strand',12.88,13.08),
                      ('Far strand',13.43,13.63), ('Blue',14.,N/RATE-.6)]:
        x = pcm[:,round(a*RATE):round(b*RATE)]
        report.append(f'| {cue} | {a:g}–{b:g} | {db(rms(x)):.2f} | '
                      f'{db(rms(x[1])/rms(x[0])):+.2f} | {energy_bands(x)[2]:.1f}% |')
    return '\n'.join(report) + '\n'


def update_notes(report):
    notes = HERE / 'SOUNDNOTES.md'
    header = '## Measurements from ambience.wav'
    original = notes.read_text(encoding='utf-8') if notes.exists() else ''
    text = original.partition(header)[0].rstrip() + '\n\n' + report
    tmp = notes.with_suffix('.md.tmp')
    tmp.write_text(text, encoding='utf-8')
    tmp.replace(notes)


if __name__ == '__main__':
    stems, samples = render()
    analysis = write_file(samples, HERE / 'ambience.wav', stems)
    update_notes(analysis)
    print(analysis)
