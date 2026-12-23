"""Held down | six microphones around Pad 39A.

Run with Blender's standalone Python. Units are metres, seconds and dBFS.
Source time follows the picture edit. The air paths run in real seconds.
There are no input samples or external DSP dependencies.
"""
from functools import lru_cache
from pathlib import Path
import math
import os
import wave

import numpy as np

OUT = Path(__file__).resolve().parent
RATE = 48000
FPS = 24
SPF = RATE // FPS
N = 35083 * (RATE // 1000)  # requested sound length, including the final partial second
LENGTH = (70, 176, 105, 123, 175, 193)
START = np.r_[0, np.cumsum(LENGTH)] * SPF
START[-1] = N
AIR = 349.0                 # warm Cape air
FADE = 2304                 # exact length of a perspective dissolve
PAD = int(.64 * RATE)       # before the edit, including the very first frame
TAIL = int(.16 * RATE)
TAU = 2 * np.pi
SEED = 19690716


def cue(shot, f=1):
    return (START[shot-1] + (f - 1) * SPF) / RATE


JAW, KICK, CLEAR = (cue(4, f) for f in (71, 86, 112))
CRANE = cue(6, 124)
assert JAW * RATE == 421 * SPF and CRANE * RATE == 772 * SPF


def stream(number):
    return np.random.default_rng([SEED, number])


def gain(db):
    return 10. ** (db / 20.)


def rms(a):
    return np.sqrt(np.mean(a * a, dtype=np.float64))


def unit(a):
    return a / max(1.e-12, rms(a))


def ease(x):
    v = np.clip(x, 0., 1.)
    return v * v * (3. - 2. * v)


def step(t, a, b):
    return ease((t - a) / (b - a))


def bump(t, a, b, c, d):
    return step(t, a, b) * step(t, d, c)


def curve(t, *points):
    """Smoothly join time,value controls with flat tangents."""
    ts, ys = np.array(points).T
    q = np.interp(t, ts, np.arange(len(ts)))
    i = np.minimum(len(ts) - 2, q.astype(int))
    return ys[i] + (ys[i+1] - ys[i]) * ease(q-i)


def drift(r, n, rate, amount=1):
    # Independent control points. A fractional start avoids a common pulse.
    a = rate / RATE
    vals = r.uniform(-amount, amount, math.ceil(n*a)+3)
    k = r.uniform(0, 1) + np.arange(n) * a
    ix = k.astype(int)
    return vals[ix] + (vals[ix+1]-vals[ix]) * ease(k-ix)


def flutter(r, n, *speeds):
    db = 0.
    for rate, depth in speeds:
        db = db + drift(r, n, rate, depth)
    return gain(db)


def fftsize(n):
    # Small prime factors for numpy. No circular wrap within a listening window.
    s = 2 ** max(4, int(math.ceil(math.log2(n))))
    return min(k*s//16 for k in (8, 9, 10, 12, 15, 16) if k*s//16 >= n)


@lru_cache(maxsize=32)
def freqs(k):
    f = np.fft.rfftfreq(k, 1/RATE)
    f[0] = .001
    return f


def band(r, n, low, high, slope=.5, formants=(), order=3):
    """Aperiodic air with specified colour per Hz and broad resonances.

    slope=.5 gives equal energy per octave within the passband.
    A formant is (centre, std in octaves, gain in dB).
    """
    k = fftsize(n+32)
    f = freqs(k)
    mag = f ** -slope / np.sqrt((1+(low/f)**(2*order))*(1+(f/high)**(2*order)))
    for hz, sigma, db in formants:
        mag *= gain(db * np.exp(-.5*(np.log2(f/hz)/sigma)**2))
    z = r.standard_normal(len(f)) + 1j*r.standard_normal(len(f))
    z[0] = 0
    return unit(np.fft.irfft(mag*z, n=k)[:n])


def filt(x, low, high, order=2):
    """Band-shape a mono signal. Padding keeps the ends independent."""
    k = fftsize(len(x)+9600)
    f = freqs(k)
    h = 1 / np.sqrt((1+(low/f)**(2*order))*(1+(f/high)**(2*order)))
    return np.fft.irfft(np.fft.rfft(x, k)*h, n=k)[:len(x)]


def pan(m, pos=0., side=0.):
    return np.column_stack(((m+side)*np.sqrt(1.-pos), (m-side)*np.sqrt(1.+pos)))


def field(r, n, low, high, slope=.5, width=.52, pos=0., formants=()):
    m = band(r, n, low, high, slope, formants)
    s = band(r, n, low, high, slope, formants)
    return pan(m, pos, width*s) / math.sqrt(1+width**2)


def scale(x, envelope):
    if np.isscalar(envelope):
        return x * envelope
    return x * envelope[:, None]


class View:
    """One microphone perspective, including the tails needed at the cuts."""
    def __init__(self, shot, tracks):
        self.shot = shot
        self.base = START[shot-1] - PAD
        self.n = START[shot] - self.base + TAIL
        self.t = (self.base + np.arange(self.n)) / RATE
        self.tracks = tracks
        # Equal power over 48 ms, including the handles on either side of the cut.
        h = FADE // 2
        l = 0 if shot == 1 else START[shot-1]-h
        u = N if shot == 6 else START[shot]+h
        self.src = slice(l-self.base, u-self.base)
        self.dst = slice(l, u)
        w = np.ones(u-l)
        theta = ease(np.arange(FADE)/(FADE-1)) * np.pi/2
        if shot > 1:
            w[:FADE] = np.sin(theta)
        if shot < 6:
            w[-FADE:] = np.cos(theta)
        # Give the opening spray less weight. In the upper midrange it
        # would otherwise be as loud as the first wave of flame.
        trim = (-3.25, 0., 0., 0., 0., 0.)[shot-1]
        self.w = gain(trim) * w[:, None]

    def send(self, name, stereo, db=0., envelope=1.):
        if name not in self.tracks:
            self.tracks[name] = np.zeros((N, 2), np.float32)
        dst = self.tracks[name]
        out = scale(stereo, envelope)
        dst[self.dst] += (gain(db) * self.w) * out[self.src]

    def rng(self, family):
        return stream(family * 10 + self.shot)


def air(v):
    """Ground noise stays up under the cuts. The two wides expose the scrub."""
    i, t, n = v.shot - 1, v.t, v.n
    r = v.rng(1)
    where = (.27, -.27, -.12, .21, .29, -.08)[i]
    gust = flutter(r, n, (.73, 2.4), (2.6, 1.35), (8.3, .7))
    wind = field(r, n, 67, 650, .75, .67, where, ((152,.31,2.7),))
    edges = field(r, n, 620, (1800,2600,4150,1950,2800,3850)[i], .68, .86, -where)
    breath = scale(wind, gust) + scale(edges, (.14,.23,.34,.12,.28,.36)[i]*gust**1.65)
    v.send('Cape air', breath, (-54,-52,-52,-47.5,-49.2,-48)[i])
    # Remote storm under a humid ceiling, well below the first engine.
    front = curve(t, (-1,.21), (.12,.38), (.94,.92), (1.44,.63), (2.2,.82),
                  (3.44,.40), (5.7,.19), (11.7,.10), (20,.08), (26,.31),
                  (28.33,.72), (29.7,.55), (32,.25), (36,.15))
    roll = field(r, n, 26, 118, .55, .32, (-.28,-.35,-.35,-.1,.12,.24)[i])
    v.send('Distant weather', roll, -46, front*flutter(r,n,(3.81,2.6),(9,1.3)))


def ridge(v, spray, sheet, pressure):
    """Water hitting the seam as the view lifts past it into the well."""
    t, n, r = v.t, v.n, v.rng(31)
    # The diffuse fan continues off axis. A much narrower ribbon tears
    # across the seam in gusts, then blows out of the line to the bells.
    part = cue(1,56)
    veil = curve(t,(-.5,.87),(.14,.91),(.51,.67),(.87,.74),(1.48,.83),
                 (1.72,.57),(part,.26),(2.89,.37),(3.12,.4))
    angle = curve(t,(-.45,.34),(.18,.11),(.54,.52),(1.1,.04),(1.79,.36),
                  (part,.67),(3.,.53)) + drift(r,n,5.2,.081)
    rush = curve(t,(-.6,.45),(.14,.57),(.443,1.22),(.704,.33),(1.04,.62),
                 (1.38,.51),(1.61,1.3),(1.78,.74),(2.06,.27),(part,.042),
                 (2.63,.062),(2.89,.29),(3.11,.13))
    bright = band(r,n,1540,10570,.42,((4850,.42,3.6),))
    broad = band(r,n,290,2900,.39,((1340,.43,4.9),))
    pulse = flutter(r,n,(7.6,2.6),(23.7,2.3),(66,1.1))
    spray_edge = rush*pulse*(.8*broad + .72*bright*pressure)
    # The impact breaks up into short splats on the sloping refractory.
    # Each has a wide slap, then a finer and slightly later scattering.
    strikes = new(v)
    when = -.57
    while when < 3.:
        when += r.exponential(.068)+.021
        k = round(when*RATE) - v.base
        if k >= n:
            break
        width = r.uniform(.078,.18)
        side = np.clip(angle[k]+r.uniform(-.24,.14),-.5,.78)
        level = -20.5 + dbfs(.19+.86*rush[k])
        puff(v,r,strikes,when,width,level,side,184,1540,.065,.3)
        for _ in range(r.integers(3,9)):
            d = r.exponential(width*.23)
            puff(v,r,strikes,when+d,r.uniform(.006,.045),
                 level-r.uniform(2.8,7.3)-14*d/width,side-r.uniform(-.12,.25),
                 1255,8540,.09,.29)
    hiss = scale(spray,veil*pressure)
    body = scale(sheet,.62+.15*pressure)
    direct = gain(-34.25)*(hiss + body + pan(spray_edge,angle)) + strikes
    v.send('Deflector spray',direct)
    # Reflections are fed by the actual impacts. Keep their darker wash
    # going under the brief hole in the direct sound at f56.
    v.send('Trench echo',reflections(r,direct.mean(axis=1),1),-4.3)


def water(v):
    r, t, n, i = v.rng(2), v.t, v.n, v.shot - 1
    p = (.16,.02,.02,-.19,-.06,-.08)[i]
    # The fan breaks into ribbons. Only the joint shot is under its bright edge.
    spray = field(r, n, 420, (8600,3900,1200,2900,2700,870)[i], .30, .67, p,
                  ((1340,.44,3.9), (4120,.65,2.)))
    sheet = field(r, n, 130, 1240, .48, .5, p-.13)
    pressure = flutter(r, n, (1.62,1.9), (5.7,1.7), (21.82,.89))
    if i == 0:
        ridge(v,spray,sheet,pressure)
    else:
        env = curve(t, (2.32,.56), (2.95,.78), (4,1.), (5.8,.90), (7,.67), (10,.84))
        v.send('Deflector spray', scale(spray,pressure)+.74*sheet,
               (-41.45,-62,-48,-53,-69)[i-1], env)
    if i < 2:
        # Irregular waves on the near surface, a darker falling sheet left.
        waves = field(r,n,112,1020,.23,.51,(-.49,.39)[i], ((420,.31,4.),))
        rake = field(r,n,1230,6100,.32,.62,(-.45,.46)[i])
        wet = flutter(r,n,(2.2,3.),(7.3,2.2),(26,1.22))
        v.send('Runoff', scale(waves + .43*rake, wet), (-35.1,-43.2)[i],
               curve(t,(.2,.87),(1.24,1.12),(2.37,.69),(3.7,1.),(5.9,1.21),(7.5,.28)))
    if i >= 2:
        # Hot water boiling at the apron. Curtain joins at +2 in S5.
        lo = field(r,n,145,880,.31,.72,(0,0,.24,-.05,-.09,-.15)[i])
        high = field(r,n,845,(0,0,1920,3850,4650,1620)[i],.45,.80,p)
        hiss = lo+.60*high
        env = curve(t, (10.2,.22),(11.96,.81),(13.88,1.2),(14.55,.94),(17.4,.86),
                    (18.8,1.03),(20,.91),(23,.75),(23.6,1.28),(25.3,.96),(35.5,.71))
        v.send('Steam', hiss, (0,0,-39,-41,-42,-46)[i],
               env*flutter(r,n,(1.51,2.7),(8.3,1.75)))
    if i > 3:
        foam = field(r,n,305, (4600,1320)[i-4], .42,.61,p,((751,.36,4),))
        x = t - cue(5,89) - (40,1050)[i-4]/AIR
        env = curve(x, (-.57,.0),(-.28,.22),(0,1.1),(.25,1.4),(.63,.92),(2.9,.82),(7,.73))
        v.send('Water curtain',foam,(-34,-58)[i-4],env*flutter(r,n,(3.8,1.9),(11,1.75)))


# The event times are the staggered start *signals* in the slow-motion cut.
# A separate wave has to get from each mouth to the microphone.
DIRECT = ('F-1 #5 centre','F-1 #1 NE','F-1 #3 SW','F-1 #4 SE','F-1 #2 NW')
STARTS = (9, 38, 38, 47, 57)
CYL = ((0., 0.), (3.268, 3.268), (-3.268, -3.268), (3.268,-3.268), (-3.268,3.268))
CAM = ((-16.16,-11.2,1.72),(-343,-188,-18),(6.34,-2.115,3.8),
       (6.8,13.455,38.945),(953,-465,-18))
SOURCE_ZERO = 2.25


def altitude(t):
    """Exit plane, with the same retiming of the first few metres as picture."""
    return np.interp(t, [JAW,CLEAR,19.75,20.42,23.42,24.42,25.42,26.42,27.42,
                         29.42,31.42,CRANE,32.42,33.42,35.42],
                     np.array([0,.15,.27,.46,2.6,7.,13.6,22.6,34,64,104,121.7,
                               129.,155.,218.])-1.55)


def arrival(v, source=(0.,0.), zoffset=0.):
    """Time of emission. The changing path also shifts the pitch."""
    x,y,h = CAM[v.shot-2]
    xy2 = (x-source[0])**2 + (y-source[1])**2
    tx = v.t
    for _ in range(3):
        tx = v.t - np.sqrt(xy2 + (h - altitude(tx) - zoffset)**2) / AIR
    return tx


def fetch(signal, tx):
    q = (tx-SOURCE_ZERO)*RATE
    a = np.clip(q.astype(int),0,len(signal)-2)
    return signal[a] + (signal[a+1] - signal[a]) * np.clip(q-a,0.,1.)


def shocks(r, n):
    """Turbulent groups of steep compression fronts and slower rarefactions.

    The long negative-going part matters as much as the very short rise.
    Each packet is a different size, breaks into smaller fronts, then travels
    the same air path as the underlying jet. No pulse table is replayed.
    """
    a = np.zeros(n)
    t = 0.
    grid = np.arange(8000)/RATE
    while t < n/RATE:
        t += .001 + r.exponential(.029)
        length = np.exp(r.uniform(np.log(.0014),np.log(.011)))
        strength = r.uniform(.53,1.06)
        p = t
        for k in range(r.integers(2,10)):
            first = int(p*RATE)
            if first >= n:
                break
            tau = length*r.uniform(.57,1.35)
            dt = grid[:min(n-first,int(10*tau*RATE))]
            u = dt/tau
            front = (1.-u)*np.exp(-u)*ease(dt/r.uniform(.000085,.00044))
            a[first:first+len(dt)] += strength*r.uniform(.52,1.)*front
            p += r.exponential(.0055) + .00063
            strength *= .92
    a = unit(filt(a, 34, 6100))
    # Keep the little ledge of the front while rounding only the strongest peaks.
    edge = unit(filt(a, 670, 5600))
    return unit(np.tanh((a+.20*edge)*.265))


def coalesced_fronts(r,n):
    """Larger pressure folds among the fine granular turbulence.

    Give the compression a finite rise time and the pressure a long, weaker
    undershoot. Secondary fronts come from the same piece of turbulent flow.
    Distant detail should become intermittent as waves coalesce, with a
    pressure step and some low midrange behind each sharp edge.
    """
    out = np.zeros(n)
    grid = np.arange(int(.31*RATE))/RATE
    # Phase the irregular arrivals so a pressure group from below the
    # tower reaches the long lens at the clearance, 3.05 seconds later.
    t = .144
    while t < n/RATE:
        t += .016 + r.exponential(.084)
        force = r.uniform(.59,1.06)
        scale0 = r.uniform(.0046,.0147)
        when = t
        for k in range(r.integers(2,7)):
            i = round(when*RATE)
            if i >= n:
                break
            scale = scale0*r.uniform(.55,1.18)
            x = grid[:min(n-i, int(scale*11*RATE))]
            u = x/scale
            f = ease(x/r.uniform(.000122,.000299))
            decay = (1.-u)*np.exp(-u)
            # Shorter disturbances ride on the thickest part of the fold.
            e = np.exp(-u*3.9)
            out[i:i+len(x)] += force*f*(decay + .51*e*(1.-3.9*u))
            force *= r.uniform(.56,.93)
            when += r.uniform(.0021,.0217)
    # Keep the power-law tail, with headroom for overlap between fronts.
    y = filt(out,40,7200,order=3)
    return unit(1.26*np.tanh(y/1.26))


def jet_record():
    """Source pressure in three ranges per bell, plus the common shear layer."""
    n = int((N/RATE+.5-SOURCE_ZERO)*RATE)
    t = np.arange(n)/RATE+SOURCE_ZERO
    jets = []
    for j,f in enumerate(STARTS):
        r = stream(700+j)
        u = t - cue(2,f)
        # A short chuff as feed starts, a slower unstable flame under that.
        openvalve = curve(u,(.036,0),(.125,.38),(.24,.51),(.48,.33),(.93,.56),
                          (1.26,.53),(2.05,.82),(3.2,1.))
        wobble = flutter(r,n,(1.37,2.3),(4.76,1.9),(16.72,2.35),(34.62,1.26))
        lo = band(r,n,20.5,174,.48,((57+2*j,.53,3.3),(121+4*j,.22,1.6)))
        # Modest positive pressure skew. Remove DC after the nonlinearity.
        body = unit(filt(np.tanh(.38*lo+.055*lo**2),19,225,3))
        rasp = band(r,n,135,1460,.56,((225+j*12,.42,2.),(674,.38,2.1)))
        hot = band(r,n,965,8600,.6,((1900,.37,1.75),))
        ragged = (.67+.37*np.abs(body)) * wobble
        jets.append(tuple((a*openvalve).astype(np.float32) for a in
                          (body*wobble,rasp*ragged,hot*ragged**1.18)))
    r = stream(800)
    shock = shocks(r,n) * flutter(r,n,(1.96,2.6),(7.29,2.55),(14,1.3))
    # Emission, before propagation. The second rise is as the core escapes
    # the ironwork. It will arrive a little over three seconds late in S6.
    burn = curve(t,(4.74,0.),(5.35,.09),(6.39,.30),(7.11,.28),(8.90,.11),
                 (9.30,.08),(9.94,.52),(10.72,.63),(11.38,1.),(12.55,1.14),
                 (15.2,.88),(20,.8),(24.31,.68),(25.93,.75),(26.55,.93),
                 (27.68,1.),(28.46,1.06),(29.115,1.47),(30.89,1.29),(33.3,1.53))
    large = coalesced_fronts(stream(801),n)
    large *= curve(t,(4.81,0.),(6.24,.29),(7.57,.23),(8.72,.11),(9.67,.51),
                   (10.73,.67),(11.17,1.11),(12.86,1.32),(14.32,1.),(18.,.95),
                   (21.37,.74),(24.11,.73),(25.78,.82),(26.25,1.05),(26.75,1.12),
                   (27.42,.92),(28.59,1.02),(29.13,1.41),(30.1,1.13),(32.55,1.34))
    return jets, (shock*burn).astype(np.float32), large.astype(np.float32)


def reflections(r, x, shot):
    """A few distinct returns and a damped, diffuse tail from real surfaces.

    Relative paths (metres) include the four edges around the opening,
    opposite wall of the trench, bridge/launch tower and distant apron.
    The longer diffuse paths have less top. No feedback or periodic comb.
    """
    i = shot-1
    distances = ((3.8,9.2,14.6,22.2,34.7,46.8), (5.,13.1,30.3,43.2,61.),
                 (10.,21.5,38.6,65.2,109.),(1.3,4.62,8.25,12.2,25.6,39.),
                 (6.5,12.2,19.6,38.,55.2), (17.,40.2,61.,99.,172.))[i]
    rt60 = (.74,.58,1.3,.44,.79,1.82)[i]
    cutoff = (4700,3900,1390,4250,3540,1040)[i]
    n = int(RATE*rt60*1.12)
    h = np.zeros((n,2))
    for k,dist in enumerate(distances):
        pos = (-1)**k * r.uniform(.24,.80)
        taps = (dist/AIR + np.array([pos,-pos])*.000283)*RATE
        h[np.rint(taps).astype(int),np.arange(2)] = (
            r.uniform(.61,1.) * .81**k * np.sqrt([1-pos,1+pos]))
    # The diffuse tail builds behind the early reflections, independently
    # on the two sides of the microphone. Roll off the longest returns.
    a = np.arange(n)/RATE-distances[1]/AIR
    shape = step(a,0,.029)*np.exp(-6.9078*np.maximum(a,0)/rt60)
    h += r.normal(size=h.shape)*shape[:,None]*math.sqrt(29./(rt60*RATE))
    m = fftsize(n+len(x)-1)
    f = freqs(m)
    X = np.fft.rfft(x, m) / np.sqrt((1+(f/cutoff)**4)*(1+(44/f)**4))
    y = np.column_stack([np.fft.irfft(X*np.fft.rfft(ch,m),m)[:len(x)] for ch in h.T])
    # Preserve source dynamics, including silence before ignition.
    return y * (rms(x) / max(rms(y),1.e-9))


def wake(pressure):
    """Energy just behind each incoming compression, at the far microphone.

    The fine spray of turbulence follows the steep edges of a wave train.
    Use their positive slopes to excite short trails. A causal response
    leaves the leading edge intact and the lulls between packets open.
    """
    edges = np.maximum(np.diff(pressure,prepend=pressure[0]),0.)
    t = np.arange(round(.096*RATE))/RATE
    tail = (1.-np.exp(-t/.00086))*(np.exp(-t/.012) + 2.1*np.exp(-t/.0029))
    n = fftsize(len(edges)+len(tail))
    energy = np.fft.irfft(np.fft.rfft(edges**2,n)*np.fft.rfft(tail,n),n)
    envelope = np.sqrt(np.maximum(energy[:len(edges)],0.))
    return unit(np.tanh(.42*unit(envelope)))


def engines(v, record):
    if v.shot == 1:
        return
    jets, shock, large = record
    i, t, n, r = v.shot-2, v.t, v.n, v.rng(3)
    tx = arrival(v)
    # Form the same five paths at every camera. The microphone sits right
    # against a mass of steel in S4. Above it in S5 the baffle disappears.
    bearings = ((.02,-.10,.09,.46,-.43), (0.,-.03,.02,.04,-.04),
                (-.27,.04,-.52,-.38,-.19),(.02,-.05,.14,-.38,.39),
                (.01,.02,-.01,-.01,.02))[i]
    sensitivity = ((1.,.78,1.22,.98,1.04),(1.,)*5,(1.,1.08,.7,1.39,.73),
                   (1.,1.29,.82,1.,1.1),(1.,)*5)[i]
    near = step(tx,23.16,26.68)
    free = step(tx,26.0,29.118)
    # Last of the obstructing truss drops below the main emitting region.
    exposed = step(tx,28.836,29.14)
    drift_right = .14*step(t,CRANE-.46,35.66) if i == 4 else 0.
    cut = (6400,2800,3160,7450,4260)[i]
    # The pressure surge is seen twice, first as spill, then as two banks
    # after the jet pulls down. Carry the dip at the contact in listening time.
    push = curve(tx,(3.22,1.25),(4.42,1.),(5.7,.92),(6.57,1.11),(7.77,1.08),
                 (8.48,.91),(9.18,.48),(9.69,.98),(10.42,.88),(11.12,1.05),
                 (12.12,1.4),(13.7,1.39),(15.0,1.07),(16.38,1.01),(19.22,1.04),
                 (20.24,.94),(22.65,.89),(23.94,.91),(25.28,1.11),(26.63,1.43),
                 (27.27,1.17),(28.1,1.13),(29.12,1.38),(30.07,1.31),(32.4,1.41))
    aim = 1.
    if i == 2:
        aim = curve(t, (14.62,1.),(15.52,1.09),(16.32,.96),(16.82,1.10),
                    (JAW-.37,.82),(JAW-.026,.40),(JAW+.072,.42),
                    (JAW+.47,.79),(KICK+.28,.88),(CLEAR,.74),(19.73,1.))
    elif i == 4:
        aim = curve(t,(27.,1.),(28.36,1.03),(29.28,.78),(30.14,.88),(31.5,.96),(31.99,1.03),
                    (CRANE,1.25),(33.21,1.19),(35.55,1.37))
    motion = flutter(r,n,(1.49,1.34),(5.23,.92),(11.8,1.17))
    engine_level = (-23.7,-29.8,-23.05,-25.4,-26.9)[i]
    mid = (.52,.34,.39,.36+.32*near,.27+.245*free)[i]
    hi = (.166,.063,.092,.079+.154*near,.036+.156*free**2.34+.119*exposed)[i]
    punch = push*aim*motion
    # Air blasting past the rim is masked by the soot then unmasked again.
    over = 1.-.60*bump(tx,6.84,7.93,8.75,9.5)
    thrust = np.zeros((n,2))
    # Travel times differ for the shear just below the lip and the larger
    # disturbances farther down the core. Both arrive late in the wides.
    u = arrival(v,zoffset=-6.3)
    c = filt(fetch(shock,u), 55, (4200,1980,1560,5500,3960)[i])
    path = arrival(v,zoffset=-11.45)
    wave = filt(fetch(large,path),38.,(3710,3040,2450,4350,3910)[i],3)
    if i == 4:
        open_air = .65*free + .35*exposed
        trail = wake(wave + .55*c)
        hi *= 1. + open_air*(.675*trail-.835)
        mid *= 1. + open_air*.15*(trail-1.47)
        # More of the steep face is audible as the pad falls away. Keep
        # the broadened ground reflection darker than the incident wave.
        wave += .76*open_air*filt(wave,1490,5480,3)
        c += .43*open_air*filt(c,1670,5100,3)
    weights = (1., mid*over, hi*over)
    for name,xy,parts,direction,wt in zip(DIRECT, CYL, jets, bearings, sensitivity):
        u = arrival(v,xy)
        sound = np.zeros(n)
        for k,source in enumerate(parts):
            dry = fetch(source,u)
            if k == 2:
                dry = filt(dry,775,cut)
            elif k == 1 and i in (1,2,4):
                dry = filt(dry,114,(0,1030,765,0,945)[i])
            sound += dry*weights[k]
        bell = pan(sound,direction+drift_right) * (wt/math.sqrt(5.))
        v.send(name,bell,engine_level,punch)
        thrust += bell

    crank = (.39,.58,.31,.30+.23*near,.37+.18*free+.107*exposed)[i]
    cracks = pan(c, (-.04,0.,-.18,.04,.04)[i]+drift_right)
    v.send('Jet crackle',cracks,engine_level,crank*aim)
    vivid = (.48,.87,.25,.24+.25*near,.36+.22*free+.103*exposed)[i]
    sway = (-.07,-.05,-.19,.025,.015)[i]+drift_right+drift(r,n,9.,.16)
    front = scale(pan(wave,sway),vivid)
    v.send('Plume fronts',front,engine_level,aim)
    excite = scale(thrust,push*motion) + scale(cracks,crank) + .81*front
    bounce = reflections(r,excite.mean(axis=1),v.shot)
    if i == 4:
        # With the column clear of the pad we hear the much wider ground
        # reflection behind the direct sound. Changing differential paths
        # through moving air smear its high end slightly on each side.
        reflected = filt(excite.mean(axis=1),102,2930)
        times = np.arange(n)
        for ch,(first,second) in enumerate(((.0326,.0737),(.0452,.101))):
            path = first+drift(r,n,2.7,.00061)
            scatter = second+drift(r,n,4.7,.00087)
            x = np.interp(times-RATE*path,times,reflected,left=0.)
            y = np.interp(times-RATE*scatter,times,reflected,left=0.)
            bounce[:,ch] += (.32+.31*free)*(x+.73*y)
        bounce *= .961
    v.send('Steel and apron returns',bounce,engine_level+(-4.8,-4.8,-4.1,-4.65,-3.6)[i],
           aim**.79)


def outlets(v,r,south,env,level,u):
    """S3 looking across the trench. Keep the low pressure at the mouth
    and let the turbulent edge travel farther out on each side.
    """
    n = v.n
    sign = 1 if south else -1
    # The near end advances first. Use emitted time at each opening,
    # then include the changing path to the outer part of the cloud.
    if south:
        spread = curve(u,(8.85,0.),(9.86,.27),(10.77,.41),(11.62,.74),
                       (12.26,.8),(13.74,1.))
    else:
        spread = curve(u,(9.1,0.),(10.35,.18),(10.98,.47),(11.73,.51),
                       (12.18,.73),(13.58,1.))
    # tan(screen angle) / tan(horizontal half field), 46 mm on 36 mm.
    x,y,_ = CAM[1]
    offset = 68.5 + (49. if south else 66.)*spread
    pos = sign*abs(x)*offset / (x*x+y*y+sign*y*offset) * (46./18.)
    dist = np.hypot(x,y+sign*offset)
    dt = (dist - np.hypot(x,y+sign*68.5))/AIR
    body = field(r,n,22,247,.64,.39,.46 if south else -.51,
                 ((42,.33,3.7),(91,.21,3.8)))
    # The short, near path keeps a sharper lip. Behind it the farther
    # outlet rolls in lower and broader, with a longer reflected tail.
    colour = ((710,.54,2.5),) if south else ((284,.54,2.9),)
    hot = field(r,n,235 if south else 138,1240 if south else 884,
                .5,.51 if south else .55,pos,colour)
    chop = shocks(r,n)
    snap = filt(chop,65 if south else 37,1420 if south else 1080)
    vol = flutter(r,n,(1.41,2.3),(5.42,1.92),(12,1.45))
    surge = wake(snap)
    hiss = (.451 if south else .415)*(.44+.66*surge)
    lip = scale(hot,hiss) + (.49 if south else .445)*pan(snap,pos)
    if not south:
        # The two faster expansions of the far bank punch briefly
        # through the hotter steam on the near side.
        rush = bump(u,9.89,10.23,10.55,10.97) + bump(u,11.29,11.72,11.84,12.24)
        lip = scale(lip,1.+.49*rush)
        body = scale(body,1.+.125*rush)
    # The front and its darker, scattered return no longer coincide as
    # the gas moves away from the trench mouth.
    index = np.arange(n)
    out = scale(lip,env*vol)
    pressure = filt(out.mean(axis=1),58,425 if south else 308)
    surface = (.036 if south else .056) + .029*spread
    for j in range(2):
        direct = np.interp(index-RATE*dt,index,out[:,j])
        back = np.interp(index-RATE*(dt+surface-j*.0013*sign),index,pressure)
        out[:,j] = direct + (.27 if south else .36)*back
    out += scale(body,env*vol*(.95 if south else .98))
    v.send('South bank' if south else 'North bank',out,level)


def banks(v):
    """Two separate lateral sources. Direction reverses beyond the trench."""
    if v.shot < 2:
        return
    r,t,n,i = v.rng(4),v.t,v.n,v.shot-2
    x,y,h = CAM[i]
    for south in (True,False):
        end = -68.5 if south else 68.5
        distance = np.sqrt(x*x+(y-end)**2+(h+21.)**2)
        u = t-distance/AIR
        if south:
            pos = (.40,.53,-.31,-.41,-.26)[i]
            level = (-37.,-27.6,-34.,-39.,-35.9)[i]
            env = curve(u,(7.76,0.),(9.44,.37),(10.03,.81),(10.68,.58),
                        (11.21,1.3),(11.81,.92),(12.8,1.41),(14.21,1.13),(15.54,1.4),
                        (17,.92),(19.14,.96),(22.6,1.07),(26,.98),(30,.68),(34,.50))
        else:
            pos = (-.52,-.56,.39,.56,.31)[i]
            level = (-38.,-28.45,-35.,-35.6,-36.8)[i]
            env = curve(u,(8.32,0.),(9.58,.18),(10.47,.68),(11.29,.78),
                        (11.87,1.4),(12.54,1.14),(13.58,1.42),(14.01,.98),(15.42,1.13),
                        (18.14,.84),(20.93,1.2),(24,1.02),(27,.93),(31,.63),(34,.47))
        if v.shot == 3:
            outlets(v,r,south,env,level,u)
            continue
        body = field(r,n,22,247,.64,.39,pos,((42,.33,3.7),(91,.21,3.8)))
        hot = field(r,n,215, (1320,1020,1580,1620,645)[i],.57,.71,pos)
        # Dense rumble at the outlets broken by larger, uneven fronts.
        chop = shocks(r,n)
        snap = pan(filt(chop,45,(1520,1300,1660,1780,990)[i]),pos)
        vol = flutter(r,n,(1.41,2.3),(5.42,1.92),(12,1.45))
        v.send('South bank' if south else 'North bank',body+.44*hot+.49*snap,
               level,env*vol)


def quiet_tail(y, ms=3.):
    count = min(round(ms*.001*RATE),len(y))
    y[-count:] *= ease(np.arange(count,0,-1)/count)
    return y


def put(v, stereo, when, mono, pos, peak_db):
    """Drop a short, dry spot into the take at a continuous time."""
    i = round(when * RATE)-v.base
    a,b = max(0,-i), min(len(mono),v.n-i)
    if b <= a:
        return
    sig = mono[a:b] * (gain(peak_db)/max(np.max(np.abs(mono)),1.e-9))
    stereo[i+a:i+b] += pan(sig,pos)


def new(v):
    return np.zeros((v.n,2))


def spot(v, name, sound, send=-9.5):
    """Early steel returns from the same perspective as the continuous sound."""
    # Fixed seeds for the diffuse returns leave other effects unchanged
    # when a sound is edited, added or removed.
    room = {
        'Beads on steel and clay': 94 if v.shot == 1 else 104,
        'Overhead sequence': 96, 'Start transients': 104,
        'Draft into well': 107, 'Panel chatter': 108,
        'Toe under strain': 110, 'Pneumatic release': 111,
        'Rolling jaw': 112, 'Pins and dies': 113, 'Carrier kick': 114,
        'Tail mast heads': 117, 'Frost fracture': 118, 'Passing pieces': 119
    }
    wet = reflections(v.rng(room[name]),sound.mean(axis=1),v.shot)
    if name == 'Pneumatic release':
        wet = scale(wet,step(v.t,JAW,JAW+.002))
    v.send(name,sound+gain(send)*wet)


def strike(v,r,buf,at,pos,peak,modes,*,attack=.0009,rate=1.,decay=1.,grain=.18,
           bright=4400,bend=.012,variance=2.6):
    """Coupled inharmonic ring of a struck part, damped by its mounting.

    Each mode gives Hz, relative amplitude and amplitude decay time in s.
    Ring starts fractionally sharp as the striker leaves the surface.
    """
    n = int(min(.87,max(q[2] for q in modes)*decay*6.6)*RATE)
    t = np.arange(n)/RATE
    a = np.zeros(n)
    for hz,amp,life in modes:
        f = rate*hz*r.uniform(.997,1.003)
        phase = TAU*f*(t+bend*.021*(1-np.exp(-t/.021)))
        a += (amp*r.uniform(.67,1.13)*np.sin(phase+r.uniform(-.63,.63))
              * np.exp(-t/(life*decay*r.uniform(.82,1.13))))
    a += grain*band(r,n,185,bright,.29)*np.exp(-t/(.010*decay))
    a = quiet_tail(a*ease(t/attack), 9.)
    # Let the struck surface return to rest. Balance the small net impulse
    # over the ring-down so a succession of taps cannot build a DC offset.
    recovery = quiet_tail(t*np.exp(-t/min(.013,n/(10*RATE))), 9.)
    a -= np.sum(a)/np.sum(recovery)*recovery
    put(v,buf,at,a,pos,peak+r.uniform(-variance,variance))


def puff(v,r,buf,at,span,peak,pos,low,high,rise=.08,slope=.35):
    """A valve breath, a splash or a swish, with finite attack and tail."""
    n = int(span*RATE)
    u = np.arange(n)/n
    env = ease(u/rise)*ease((1-u)/(1-rise))**2.4
    x = band(r,n,low,high,slope) * env * flutter(r,n,(17.4,2.5),(43,1.6))
    put(v,buf,at,x,pos,peak+r.uniform(-1.65,1.65))


def falling_water(v):
    if v.shot > 2:
        return
    r = v.rng(5)
    beads = new(v)
    trench = v.shot == 1
    # Larger drops on the ridge leave several smaller and higher skips.
    a = -.58 if trench else 2.44
    while a < (3.28 if trench else 9.6):
        a += r.exponential(.105 if trench else .194) + .013
        p = r.uniform(-.79,.48) if trench else r.uniform(-.16,.79)
        p0 = r.uniform(-24.5,-19.5) if trench else r.uniform(-29.,-23.5)
        if not trench and a > 5.65:
            p0 -= 5.3
        bounce = r.uniform(.021,.091)
        size = r.uniform(.72,1.41)
        first = a
        for j in range(r.integers(2,7)):
            dur = r.uniform(.024,.091)/size
            n = int(dur*RATE)
            dt = np.arange(n)/RATE
            speed = r.uniform(855.,2360.)*size*(1+j*.105)
            body = np.sin(TAU*speed*dt*(1.+r.uniform(3.,12.)*dt))
            lip = np.sin(TAU*speed*r.uniform(1.57,1.86)*dt)
            # A very short surface tick followed by a rising air cavity.
            x = (body*.8+lip*.29)*np.exp(-dt*5.8/dur)
            x += band(r,n,850,6900,.41)*np.exp(-dt*10/dur)*1.21
            x = quiet_tail(x*ease(dt/.00058))
            put(v,beads,first,x,p,p0-2.45*j+r.uniform(-2.1,2.1))
            p = np.clip(p+r.uniform(-.11,.21),-.88,.88)
            first += bounce
            bounce *= r.uniform(.56,.81)
    if trench:
        # Drops come forward over the left-hand runnel as the fan parts.
        beads = scale(beads,curve(v.t,(0,1.11),(.61,1.34),(1.24,.96),(1.95,1.48),
                                  (2.41,1.21),(2.95,1.14)))
    spot(v,'Beads on steel and clay',beads,-7.8 if trench else -13)
    if not trench:
        return
    r = v.rng(32)
    valves = new(v)
    start = cue(1,19)
    for dt,sz,side in ((.008,1.11,.12),(.067,.81,-.1),(.184,1.,.24)):
        strike(v,r,valves,start+dt,side,-20.7-sz,
               ((92,1,.071),(207,.6,.102),(508,.44,.073),(1167,.28,.039)),
               rate=sz,grain=.36,bright=2350,attack=.002)
    puff(v,r,valves,start+.09,.75,-23.,-.07,320,2970,.09)
    puff(v,r,valves,start+.22,.98,-26.8,.24,54,462,.17)
    spot(v,'Overhead sequence',valves,-4.2)


def pipework(v):
    # Pump vibration couples through steel and water lines, then disappears
    # behind the jets. Two machines with a small load-dependent slip.
    if v.shot > 2:
        return
    n,t,r = v.n,v.t,v.rng(6)
    dry = new(v)
    for j,hz in enumerate((59.48,59.93)):
        speed = hz + drift(r,n,1.73,.19) + step(t,.77,1.46)*.26
        theta = TAU*np.cumsum(speed)/RATE
        hum = .65*np.sin(theta)+np.sin(2*theta+.21)+.21*np.sin(4*theta-2.)
        y = hum + .65*band(r,n,78,360,.72,((187,.17,7),))
        dry += pan(y*flutter(r,n,(1.14,1.48),(6.53,.93)),(-.4,.37)[j])
    v.send('Water line vibration',dry,(-46.5,-48.)[v.shot-1])


def curb(v, starts, load):
    """Pressure shakes water loose along the wet edge of the hole.

    A small sheet hits first. Droplets that leave the puddle with different
    vertical speeds fall back in a loose fan. Randomize the short cavity
    rings but let the same damped deck plate colour all of the impacts.
    """
    r, spatter = v.rng(34), new(v)
    block = round(.005*RATE)
    # The two nearer corners of the curb bracket the larger puddle at right.
    # Sound from the SE and NW starts reaches opposite ends of that edge.
    for a, side, level in zip(starts,(.23,-.08,.42,.65,-.38),(-8.,-6.,-3.,0.,-1.)):
        # Use the arriving pressure maximum to time the impulse to the plate.
        k = round(a*RATE)-v.base
        portion = load[k:k+21*block]
        power = np.mean(portion.reshape(-1,block,2)**2,axis=(1,2))
        hit = a + block/RATE*(np.argmax(power)+.5)
        # A slap and a brief spray of progressively smaller impacts.
        puff(v,r,spatter,hit-.011,r.uniform(.105,.193),level-23.3,
             side,412,3050,.099,.19)
        for _ in range(r.integers(14,24)):
            velocity = r.uniform(.048,.69)
            lag = 2.*velocity/9.81
            pos = np.clip(side+r.normal(0,.062+lag),-.73,.83)
            life = r.uniform(.0031,.0094)
            dt = np.arange(round(8*life*RATE))/RATE
            pitch = r.uniform(1310.,3650.) * (1.+lag*2.)
            cavity = np.sin(TAU*pitch*dt*(1.+.074*dt/life))
            grit = band(r,len(dt),1140,8350,.24)
            film = band(r,len(dt),356,1270,.31,((788,.14,4.),))
            tick = (grit+.57*cavity+.46*film)*np.exp(-dt/life)
            at = hit + lag + r.uniform(.001,.008)
            put(v,spatter,at,quiet_tail(tick*ease(dt/.00057)),pos,
                level-25.2+r.uniform(-2.4,2.4)-37*lag)
    spot(v,'Beads on steel and clay',spatter,-12.)


def light_off(v):
    """First colour in the well, lateral rolling fire, then the intake."""
    if v.shot != 2:
        return
    r,t,n = v.rng(7), v.t,v.n
    gulp, starts = new(v), []
    for (x,y),f,pan0 in zip(CYL,STARTS,(.03,-.14,.12,.49,-.43)):
        # Let the red reflection lead each ragged hot start.
        a = cue(2,f)+np.hypot(x+16.16,y+11.20)/AIR+r.uniform(.065,.098)
        starts.append(a)
        d = r.uniform(.83,1.18)
        loud = -19.7 if f == 9 else -18.6
        puff(v,r,gulp,a,.27*d,loud,pan0,37,210,.086,.46)
        puff(v,r,gulp,a+.042,.69*d,loud-4.5,pan0,175,1900,.11,.66)
        puff(v,r,gulp,a+.082,1.07*d,loud-9.2,pan0,1170,5100,.23,.73)
        # Swirling pump exhaust excites a broad climbing band under the start.
        ns = int(RATE*1.62*d)
        u = np.arange(ns)/ns
        source = band(r,ns*2,282.,618.,.22,((418,.074,6.),))
        spin = np.interp(np.cumsum(.44+1.17*ease(u/.83)),np.arange(ns*2),source)
        x = spin*bump(u,0,.28,.42,1)*flutter(r,ns,(4.4,2.),(23.,1.2))
        put(v,gulp,a-.047,x,pan0,loud-10.)
    spot(v,'Start transients',gulp,-7.)
    curb(v,starts,gulp)
    # The burning wave spills over the rim, spreads on the plate, then
    # becomes dull and closes as the soot rises and the induced draft wins.
    roll = new(v)
    for j,(p,d) in enumerate(((-.51,-.16),(.61,.032),(-.03,.26))):
        env = curve(t-d,(4.86,0.),(5.4,.14),(5.98,.43),(6.62,1.02),(7.09,.82),
                    (7.55,1.17),(7.96,.87),(8.44,.62),(8.88,.44),(9.26,.04),(9.55,0.))
        side = p*curve(t,(5.08,.19),(6.60,.97),(7.76,1.),(8.62,.77),(9.28,.18))
        body = band(r,n,61.,358,.63,((107+15*j,.27,3.),))
        edge = band(r,n,264.,2080,.76)*step(t,8.6,6.52)
        churn = (.76+.33*np.abs(body))*flutter(r,n,(4.7,2.62),(14.7,1.3))
        roll += pan((body+edge*.65)*churn*env,side)
    v.send('Fire over rim',roll,-34.1)
    # A moving formant pulls up in frequency and contracts to the opening.
    intake = new(v)
    s = cue(2,153)
    u = (t-s)
    bands = ((-1.04,-.77,-.47,.01,110,606),(-.72,-.34,-.13,.06,380,1510),
             (-.37,-.10,.003,.095,1010,3290))
    for begin,top,end,stop,lo,hi in bands:
        grain = field(r,n,lo,hi,.57,.34,-.06,((np.sqrt(lo*hi),.34,4.),))
        intake += scale(grain,bump(u,begin,top,end,stop)*flutter(r,n,(14.,1.22)))
    v.send('Draft into well',intake,-29.9)
    draw = new(v)
    puff(v,r,draw,s+.035,.53,-14.,.02,29,141,.049,.69)
    puff(v,r,draw,s+.109,.34,-20.,.17,96,750,.15)
    spot(v,'Draft into well',draw,-6.8)


ANVIL = ((73.2,1.,.106),(117.3,.81,.122),(249.,.67,.093),(418.,.75,.067),
         (746.,.53,.15),(1315.,.46,.062),(2249.,.20,.029),(3478.,.13,.019))
DIE = ((171.,.74,.079),(392.,.81,.081),(581.,.63,.106),(987.,.61,.076),
       (1543.,.58,.041),(2312.,.51,.042),(4015.,.27,.027))
BEAM = ((53.,1.,.134),(97.,.76,.143),(219.,.54,.112),(313.,.56,.082),
        (579.,.34,.064),(928.,.16,.11),(1614.,.14,.033))


def steel(v):
    """Forced panel modes and the sporadic rattle of loose fits."""
    if v.shot == 1:
        return
    i,r,t,n = v.shot-2,v.rng(8),v.t,v.n
    p = (-.44,.02,.22,.37,.16)[i]
    a = np.zeros(n)
    for freq,amp,_ in BEAM[:5]:
        a += amp*band(r,n,freq*.87,freq*1.12,.16,((freq,.044,18.),))
    env = curve(t,(2.85,.08),(3.76,.16),(4.63,.24),(5.91,.65),(6.85,1.),
                (7.48,1.24),(9.25,.72),(10.16,1.),(12.77,1.32),(14.66,1.),
                (16.3,1.36),(17.12,1.14),(JAW,.53),(18.11,.62),(19.46,.83),
                (20.51,1.06),(23.63,.77),(26.56,1.08),(28.6,1.03),(33.2,.46))
    v.send('Steel under load',pan(unit(a),p),(-34.9,-47.,-31.,-37.,-52.)[i],
           env*flutter(r,n,(1.59,2.45),(7.71,1.56),(29.,1.62)))
    if i not in (0,2,3):
        return
    rattle = new(v)
    now = (4.81,0,14.37,19.7,0)[i]
    stop = (10.22,0,17.34,26.96,0)[i]
    while now < stop:
        now += r.exponential(.23)+.066
        pitch = r.uniform(1.83,2.46)
        for k in range(r.integers(2,6)):
            strike(v,r,rattle,now,p+r.uniform(-.19,.18),(-24.2,0,-21.3,-24.8,0)[i]-k*1.7,
                   BEAM,rate=pitch,decay=.26,grain=.44,bright=3620)
            now += r.uniform(.018,.052)
    spot(v,'Panel chatter',rattle,-10.6)


def restraint(v):
    if v.shot != 4:
        return
    a, r, t, n = JAW,v.rng(9),v.t,v.n
    # Until release, the same strained contact, buffeted in short bursts.
    pressure = new(v)
    for u,sz in ((15.017,.44),(15.53,.32),(16.21,.62),(16.758,.25),(17.214,.29)):
        puff(v,r,pressure,u,sz,-21.5,-.085,318,1510,.42,.45)
        strike(v,r,pressure,u+.11,.15,-21.,DIE,grain=.47,rate=.73,decay=.68)
    strain = band(r,n,159,1050,.6,((269,.072,8.),(628,.048,7.),(997,.058,6.3)))
    squeeze = bump(t,16.37,17.37,a-.031,a+.002)
    pressure += pan(strain*gain(-31.)*squeeze*flutter(r,n,(6.61,2.1),(13.,2.3)),.05)
    spot(v,'Toe under strain',pressure,-13.4)

    # B422. The local metal path starts exactly here. The three remoter
    # latches fuse with its tail, then comes the breath of the actuator.
    lock = new(v)
    strike(v,r,lock,a,.012,-5.45,ANVIL,attack=.00062,grain=.53,
           bright=6830,bend=.037,variance=0.)
    strike(v,r,lock,a+.0082,.105,-9.7,DIE,attack=.00054,grain=.69,
           bright=6360,rate=1.14,variance=.5)
    for dt,pos,s in ((.0176,-.47,.97),(.024,.38,.89),(.034,-.12,.84)):
        strike(v,r,lock,a+dt,pos,-15.1,ANVIL,rate=s,attack=.0019,grain=.20,
               decay=1.23,bright=2300)
    puff(v,r,lock,a+.006,.192,-14.4,.14,580,6430,.068,.24)
    puff(v,r,lock,a+.047,.37,-18.1,.17,110,1270,.12)
    spot(v,'Pneumatic release',gain(.79)*lock,-10.2)

    # Jaw swings clear. Only the moving end recedes to camera right.
    hinge = new(v)
    for dt,offset,level in ((.069,.065,-19.),(.112,.19,-21.),(.248,.33,-19.4),
                            (.421,.47,-17.6),(.458,.49,-21.4)):
        strike(v,r,hinge,a+dt,offset,level,BEAM,rate=1.1,grain=.51,decay=.53)
    slither = band(r,n,103,1306,.44,((298,.17,5.),(867,.09,3.)))
    shape = bump(t,a+.054,a+.135,a+.24,a+.47)*flutter(r,n,(13.53,2.42),(38.,1.9))
    hinge += pan(slither*gain(-26.3)*shape,.09+.39*step(t,a,a+.44))
    spot(v,'Rolling jaw',hinge,-9.6)

    draw_pins(v)


def draw_pins(v):
    """Slide two scored pins through fixed dies.

    Travel is measured in millimetres. Fit the power law through 19 mm
    at the carrier kick and 150 mm at exit. Read one different surface
    per pin at that speed, while the resonances stay with the die.
    """
    r, t, n = v.rng(33), v.t, v.n
    pins = new(v)
    power = np.log(19/150) / np.log((KICK-JAW)/(CLEAR-JAW))
    x = np.clip((t-JAW)/(CLEAR-JAW), 0, 1)
    distance = 150*x**power
    # The first loaded patches break loose slowly. Farther down the
    # shank we pass more scores in less time. Leave the kick room.
    blemishes = ((2.6, 9., 14., 35., 57., 64., 108., 129., 145.),
                 (5., 11., 24., 43., 51., 74., 91., 116., 138.))
    for j,(p,sz) in enumerate(((-.215,1.),(.185,1.078))):
        # Both pins exit at f112. The second bore rings a little later.
        end = CLEAR + .009*j
        # A length of 150 mm sampled at 3.125 microns. The top of the
        # grain moves through the upper mids as the shoe gains speed.
        surface = band(r,RATE,340,4330,.42,((1480,.41,3.),),order=5)
        grit = np.interp(distance, np.linspace(0,150,RATE),surface)
        fine = band(r,n,540,3710,.47,((1012*sz,.13,5.),(2340*sz,.21,4.)))
        scuff = filt(grit,183,5310,3) + .47*fine
        bind = np.zeros(n)
        for mm in blemishes[j]:
            where = min(146., mm * r.uniform(.95,1.04))
            when = JAW + (CLEAR-JAW)*(where/150)**(1/power)
            # Slow bind leading into the slip, then a short ring.
            width = r.uniform(.039,.085) * (.85+.56*(1-where/150))
            weight = r.uniform(.68,1.25)
            bind += weight*bump(t,when-width,when-.011,when+.005,when+width*.62)
            strike(v,r,pins,when,p,-21.5+dbfs(weight),DIE,rate=.85*sz,
                   decay=r.uniform(.26,.52),grain=.54,attack=.0008,variance=1.)
        # Contact excites different fixed modes in each bore.
        groan = band(r,n,215,1830,.55,((392*sz,.032,14.),(581*sz,.041,10.),
                                       (987*sz,.036,11.),(1543*sz,.027,7.)))
        engage = bump(t,JAW+.092,JAW+.245,CLEAR-.036,CLEAR)
        drag = (.57+.28*x)*engage*flutter(r,n,(15.7,1.5),(41,1.6))
        pins += pan(gain(-31.4)*drag*((.30+1.16*bind)*scuff +
                                      (.31+.70*bind)*groan),p)
        strike(v,r,pins,end,p,-14.35,DIE,rate=sz,decay=.78,variance=.45,
               attack=.00084,bright=6630,grain=.51)
        puff(v,r,pins,end-.042,.101,-21.,p,713,4940,.31)
    spot(v,'Pins and dies',pins,-11.8)


def bridges(v):
    if v.shot < 4:
        return
    i,r,t,n = v.shot-4,v.rng(10),v.t,v.n
    if i == 0:
        # Carriers slide at 19 mm. First coupling is structure-borne, then air.
        head = new(v)
        for dt,side,db in ((.013,.54,-16.),(.034,.52,-19.),(.14,.21,-22.),(.216,.24,-24.)):
            strike(v,r,head,KICK+dt,side,db,BEAM,rate=1.52,grain=.54,
                   bright=3310,attack=.0012,decay=.78)
        puff(v,r,head,KICK+.022,.347,-18.3,.47,495,4750,.049)
        puff(v,r,head,KICK+.11,1.03,-20.7,.57,126,960,.25)
        spot(v,'Carrier kick',head,-7.5)
    if i <= 1:
        heads = new(v)
        y = band(r,n,148,1310,.26,((224,.20,6.2),(586,.19,4.7)))
        v.send('Tail mast heads',pan(y,(.48,-.13)[i]),(-34.4,-38.)[i],
               bump(t,18.33,19.03,20.34,20.61)*flutter(r,n,(9.,2.32)))
        if i == 1:
            # Rubber-buffered heads disappearing into the three stationary
            # hoods. There is deliberately no slam from hold-down cover one.
            for dt,p,db in ((.013,-.5,-18.4),(.081,.33,-21.5),(.146,.51,-21.2)):
                strike(v,r,heads,cue(5,17)+dt,p,db,BEAM,rate=1.7,grain=.31,
                       attack=.004,bright=1910,decay=.84)
                puff(v,r,heads,cue(5,17)+dt-.056,.26,db-5.,p,260,1640,.22)
            spot(v,'Tail mast heads',heads,-4.4)
    if i >= 1:
        # Arm motors and structure, through the bridge in S5. In the long
        # view they are below the roar. No close mechanism at the crane cue.
        u = t - (.063 if i == 1 else 1077./AIR)
        g = field(r,n,89,1270 if i==1 else 466,.56,.35,.39 if i==1 else .16,
                  ((180,.14,4.), (387,.082,5.2)))
        v.send('Service arms',g,(-37.4,-54.7)[i-1],
               step(u,30.53,27.31)*flutter(r,n,(1.75,1.92),(7.8,1.61)))


def tumble(v,snow):
    """The last large plates cross the letters as normal speed returns.

    A turning plate alternates between a broad face pushing air and a thin
    edge shedding finer turbulence. Follow a short arc around bridge height.
    The distance to the listener sets attenuation and arrival time together.
    """
    r = v.rng(35)
    # Frame at bridge height, depth (m), lateral offset (m), lateral and
    # downward speeds (m/s), spin (rev/s), level (dB at 4.8 m).
    plates = ((122.3,4.4,-1.8,-3.3,9.7,2.8,-30.6),
              (131.6,4.7, 2.0, 3.8,14.1,4.3,-30.5),
              (137.7,5.8,-1.3,-2.5,15.4,3.3,-32.5),
              (143.6,7.6, 1.5,-1.6,18.7,5.1,-33.4))
    gust = v.rng(36)
    for frame,depth,x0,vx,speed,spin,db in plates:
        start = cue(5,frame)
        sl = slice(*np.searchsorted(v.t,[start-.64,start+.62]))
        t = v.t[sl]-start
        n = len(t)
        x = x0 + vx*t
        z = speed*t + .5*9.81*t*t
        distance = np.sqrt(depth**2+x*x+z*z)
        pos = np.clip((23./18.)*x/depth,-.86,.86)
        angle = TAU*spin*(t+.23*t*t) + r.uniform(.34,1.21) + drift(r,n,9.5,.31)
        # The broken edge catches the stream on one pass and misses
        # it on the next as the spin axis slews in the wash.
        skew = gust.uniform(1.9,3.9)*TAU*t + drift(gust,n,6.2,.45)
        angle += .36*np.sin(skew)
        face = np.cos(angle)**2 * (.45+.55*np.cos(skew)**2)
        flap = band(r,n,365,2360,.42,((1027,.43,3.),))
        rim = band(r,n,1780,8160,.28,((r.uniform(3300,5380),.36,4.2),))
        # Air rolls off the ragged edge as the plate rolls out of broadside.
        shear = np.maximum(np.sin(2*angle+.39),0.)
        catch = .22+.91*np.cos(skew)**4
        drag = (.11+.93*face)*flap + (.13+1.23*catch*shear**1.36)*rim
        close = bump(z,-3.7,-.55,.4,4.42)*4.8/distance
        noise = drag*gain(db)*close*flutter(r,n,(17.,2.6),(47.,3.),(94.,1.7))
        source = pan(noise,pos)
        arrival_t = t + distance/AIR
        for j in range(2):
            snow[sl,j] += np.interp(t,arrival_t,source[:,j],left=0.,right=0.)


def shedding(v):
    if v.shot != 5:
        return
    r, t, n = v.rng(11),v.t,v.n
    tear, snow = new(v),new(v)
    # Low debonding of a sheet from the tank followed by finer lateral
    # breaks. Fracture lengths shorten with the return to running speed.
    waves = ((16,-.23,1.0),(35,.13,.89),(48,.32,.47),(69,-.11,.9),
             (76,.25,.72),(91,-.27,.46),(107,.34,.51),(123,-.15,.30))
    for f,p,weight in waves:
        a = cue(5,f)+r.uniform(.009,.041)
        speed = 1.+1.33*ease((f-49)/74)
        trim = 20*np.log10(weight)
        shell = ((143.,1.,.069),(227.,.87,.059),(459.,.47,.051),
                 (823.,.46,.039),(1435.,.49,.027),(2347.,.39,.012))
        strike(v,r,tear,a,p,-14.7+trim,shell,grain=.89,rate=.83*speed**.53,
               decay=1.4/speed,bright=5480,bend=-.043,variance=1.14)
        puff(v,r,tear,a-.062/speed,.34/speed,-16.2+trim,p,430,3830,.23)
        # Branching cracks run across the skin in two uneven bursts.
        for sign in (-1,1):
            b,where = a,p
            for j in range(r.integers(8,17)):
                b += (.005+r.exponential(.022))/speed
                where = np.clip(where+sign*r.uniform(.005,.06),-.84,.84)
                scale0 = r.uniform(.61,1.12)*speed**.31
                strike(v,r,tear,b,where,-18.8+trim-j*.42,
                       ((583.,1.,.015),(1553.,.74,.018),(2918.,.47,.023),(5184.,.46,.009)),
                       attack=.00043,rate=scale0,decay=1.36/speed,grain=1.39,bright=7550)
        # Individual plates pass either side. Their wake and smaller flecks
        # reach us later. The largest do not shatter like bottles.
        for j in range(r.integers(5,10)):
            b = a + r.uniform(.18,1.75)/speed
            where = np.clip(p+r.uniform(-.55,.55),-.86,.86)
            span = r.uniform(.16,.46)/speed**.6
            puff(v,r,snow,b,span,-22.4+trim,where,641,6720,.38,.57)
            if j % 3 == 0:
                strike(v,r,snow,b+.49*span,where,-22.8+trim,
                       ((922.,1.,.021),(2131.,.6,.017),(3493.,.47,.012)),grain=1.01,
                       decay=r.uniform(.71,1.42),rate=r.uniform(.62,1.35),attack=.00061)
    # A few close sheets tumble through the field, flutter then vanish below.
    for a,p,q,span in ((20.89,-.20,-.81,.62),(21.72,.31,.82,.72),(22.96,-.03,-.59,.51),
                       (23.49,.13,.84,.42)):
        u = (t-a)/span
        x = band(r,n,650,5510,.51,((1615,.39,4.),))
        air = bump(u,0,.47,.53,1.)*flutter(r,n,(13./span,2.6),(5.1/span,2.5))
        snow += pan(x*gain(-32.9)*air,p+(q-p)*ease(u))
    spot(v,'Frost fracture',tear,-11.5)
    tumble(v,snow)
    spot(v,'Passing pieces',snow,-13.7)


def render():
    tracks = {}
    record = jet_record()
    for i in range(1, 7):
        print('Mixing S%d' % i, flush=True)
        v = View(i, tracks)
        air(v)
        water(v)
        engines(v,record)
        banks(v)
        falling_water(v)
        pipework(v)
        light_off(v)
        steel(v)
        restraint(v)
        bridges(v)
        shedding(v)
    return tracks


def write_pcm(tracks):
    mix = sum(tracks.values(), np.zeros((N,2), dtype=float))
    master = gain(-4.) / np.max(np.abs(mix))
    mix *= master
    assert np.all(np.isfinite(mix))
    rng = stream(10000)
    dither = rng.random(mix.shape) - rng.random(mix.shape)
    pcm = np.rint(32768.*mix + dither).astype('<i2')
    target = OUT / 'ambience.wav'
    temp = target.with_suffix('.wav.part')
    with wave.open(str(temp),'wb') as w:
        w.setparams((2, 2, RATE, N, 'NONE', 'not compressed'))
        w.writeframes(pcm.tobytes())
    with wave.open(str(temp),'rb') as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (2,2,RATE,N)
        y = np.frombuffer(w.readframes(N), '<i2').reshape(N,2)/32768.
    assert len(y) == N and np.abs(y).max() < gain(-3.)
    assert -.2 < correlation(y) < .9
    os.replace(temp, target)
    print('Written', target, 'RMS',20*np.log10(rms(y)), 'trim',20*np.log10(master), flush=True)
    return y, master


def dbfs(x):
    return 20.*np.log10(max(1.e-15,float(x)))


def correlation(x):
    a, b = x.T
    a, b = a-np.mean(a), b-np.mean(b)
    return np.mean(a*b)/(rms(a)*rms(b))


def intersample_peak(y):
    """Estimate peak between samples by 8x Fourier interpolation.

    Overlapping margins put discontinuities from the transform outside
    the block being measured. Reflect the two file edges for this test.
    """
    block, pad, up = 8192, 1024, 8
    a = np.pad(y, ((pad,pad+block), (0,0)), mode='reflect')
    maximum = 0.
    for start in range(0,len(y),block):
        x = a[start:start+block+pad*2]
        z = np.fft.rfft(x,axis=0)
        z[-1] *= .5
        interpolated = np.fft.irfft(z,n=up*len(x),axis=0)
        count = min(block,len(y)-start)
        maximum = max(maximum, up*np.max(np.abs(interpolated[up*pad:up*(pad+count)])))
    return maximum


def energies(x):
    """Sum both channels' squared Fourier magnitudes, DC and Nyquist once."""
    k = fftsize(len(x))
    f = np.fft.rfftfreq(k,1/RATE)
    power = sum(abs(np.fft.rfft(ch,n=k))**2 for ch in x.T)
    power[1:-1] *= 2.
    power /= k
    bounds = (np.searchsorted(f,200,side='left'), np.searchsorted(f,2000,side='right'))
    values = np.array([z.sum() for z in np.split(power,bounds)])
    assert abs(values.sum()/np.sum(x*x) - 1) < 1.e-8
    return values/values.sum()*100


def measure(y, master, tracks):
    """Measure re-opened PCM. Source contributions use the same master gain."""
    target = OUT/'SOUNDNOTES.md'
    previous = target.read_text(encoding='utf-8') if target.exists() else ''
    heading = '## Measurements'
    lines = [previous.partition(heading)[0].rstrip(), '', heading, '']
    out = lines.append
    shots = [slice(a,b) for a,b in zip(START[:-1],START[1:])]
    pk = np.max(np.abs(y))
    interp = intersample_peak(y)
    assert interp < gain(-3.)
    peak_frame = np.unravel_index(np.argmax(abs(y)),y.shape)[0]
    a,b = y.T
    mono = (a+b)*.5
    d = int(.10*RATE)
    short = y[:N//480*480].reshape(-1,480,2)
    quiet = np.sqrt(np.min(np.mean(short**2,axis=(1,2))))
    out(f'`ambience.wav` runs **{len(y)/RATE:.3f} s**. It contains **{len(y):,} stereo sample frames** '
        f'({y.size:,} samples in all), 48,000 Hz, signed 16-bit little-endian PCM. '
        'The requested audio duration ends 16 samples per channel before the mathematical end of 842 frames at 24 fps. '
        'All cues and cuts use 2,000 sample frames per picture frame.')
    out('')
    out(f'**Peak {dbfs(pk):.2f} dBFS · RMS {dbfs(rms(y)):.2f} dBFS · L/R correlation {correlation(y):+.3f}.** '
        f'The peak is {pk:.6f} full scale at {peak_frame/RATE:.6f} s (B{peak_frame//SPF+1}). '
        f'The estimated peak at 8× oversampling is {dbfs(interp):.2f} dBTP. '
        f'Mono (L + R)/2 measures {dbfs(rms(mono)):.2f} dBFS RMS, a change of {dbfs(rms(mono)/rms(y)):+.2f} dB.')
    out('')
    out(f'Left and right RMS levels are {dbfs(rms(a)):.2f} and {dbfs(rms(b)):.2f} dBFS. '
        f'Mean offsets are {np.mean(a):+.7f} and {np.mean(b):+.7f} of full scale.')
    out('')
    out(f'No scene fades. The first and last 100 ms measure {dbfs(rms(y[:d])):.2f} and '
        f'{dbfs(rms(y[-d:])):.2f} dBFS RMS. The quietest 10 ms block is {dbfs(quiet):.2f} dBFS RMS. '
        f'The continuous Cape air bed is {dbfs(max(rms(tr) for tr in tracks.values())/rms(tracks["Cape air"])):.1f} dB '
        'below the loudest layer over the scene.')
    out('')
    out('Numbers below come from the reopened WAV except for the individual source levels, taken just before dither. '
        'Peak means the largest absolute sample across both channels. RMS uses mean square over both channels. '
        'Bands sum the power in both channels separately, then divide by their combined power.')
    out('')
    out('### Shot levels and share of energy')
    out('')
    out('| Interval | Peak dBFS | RMS dBFS | L/R | Below 200 Hz | 200 Hz to 2 kHz | Above 2 kHz |')
    out('| --- | ---: | ---: | ---: | ---: | ---: | ---: |')
    def row(name,x):
        e = energies(x)
        out(f'| {name} | {dbfs(np.max(abs(x))):.2f} | {dbfs(rms(x)):.2f} | {correlation(x):+.3f} | '
            + ' | '.join(f'{q:.2f}%' for q in e) + ' |')
    row('Full mix',y)
    for k,s in enumerate(shots,1):
        row('S%d'%k,y[s])
    row('Bar 14',y[702*SPF:772*SPF])
    row('Bar 15',y[772*SPF:])
    out('')
    out('### Sync checks')
    out('')
    out('The two cue windows are one picture frame long. Sample offsets start at zero. '
        'The level change compares each frame with the preceding four frames together.')
    out('')
    out('| Cue | Shot frame | Time (s) | Sample offset | Peak dBFS | RMS dBFS | RMS change |')
    out('| --- | --- | ---: | ---: | ---: | ---: | ---: |')
    for name,shot,frame in [('First motion',4,71),('Above the crane',6,124)]:
        ix = round(cue(shot,frame)*RATE)
        win = y[ix:ix+SPF]
        lead = y[ix-4*SPF:ix]
        out(f'| {name} · B{ix//SPF+1} | S{shot} f{frame} | {ix/RATE:.6f} | {ix:,} '
            f'| {dbfs(np.max(abs(win))):.2f} | {dbfs(rms(win)):.2f} | {dbfs(rms(win)/rms(lead)):+.2f} dB |')
    out('')
    out('### Layer RMS in dBFS')
    out('')
    out('Includes pan, propagation, returns assigned to the source, the 48 ms edit overlap and '
        f'the common {dbfs(master):+.2f} dB gain. A dash marks silence or a contribution below −120 dBFS. '
        'A few very low readings in adjacent shots are crossfade tails. Short impacts are averaged over the whole shot.')
    out('')
    out('| Source | S1 | S2 | S3 | S4 | S5 | S6 |')
    out('| --- | ---: | ---: | ---: | ---: | ---: | ---: |')
    for name,x in tracks.items():
        v = [rms(x[s])*master for s in shots]
        out('| '+name+' | '+' | '.join(f'{dbfs(z):.2f}' if z > 1.e-6 else '—' for z in v)+' |')
    out('')
    out('### Edit continuity')
    out('')
    out('Each equal-power crossfade spans 2,304 sample frames centred on the cut. '
        'The first two differences are the maximum absolute step between adjacent samples in each channel '
        'from 100 ms before to 100 ms after. The last column is the larger difference at the cut itself. '
        'All are fractions of full scale.')
    out('')
    out('| Cut | Time (s) | L max | R max | Larger max | At cut |')
    out('| --- | ---: | ---: | ---: | ---: | ---: |')
    for i,x in enumerate(START[1:-1],1):
        changes = np.abs(np.diff(y[x-d:x+d+1],axis=0))
        lmax,rmax = np.max(changes,axis=0)
        out(f'| S{i} to S{i+1} | {x/RATE:.6f} | {lmax:.6f} | {rmax:.6f} | '
            f'{changes.max():.6f} | {changes[d-1].max():.6f} |')
    out('')
    out('### Per second')
    out('')
    out('Times are measured from the start of this scene. The last interval is 83 ms.')
    out('')
    out('| Seconds | Peak dBFS | RMS dBFS | L/R |')
    out('| --- | ---: | ---: | ---: |')
    for a in range(0,N,RATE):
        b = min(N,a+RATE)
        x = y[a:b]
        out(f'| {a/RATE:g}–{b/RATE:g} | {dbfs(np.max(abs(x))):.2f} | {dbfs(rms(x)):.2f} | '
            f'{correlation(x):+.3f} |')
    out('')
    temp = target.with_suffix('.md.part')
    temp.write_text('\n'.join(lines),encoding='utf-8')
    os.replace(temp,target)


if __name__ == '__main__':
    tracks = render()
    audio, master = write_pcm(tracks)
    measure(audio, master, tracks)
