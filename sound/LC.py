"""The height of the tower — original stereo ambience, 24 fps.

Run in the stand-alone Blender Python. No Blender scene or audio resources
are required. All times on the mix timeline are seconds from the head of C.
"""
from pathlib import Path
import os
import math
import wave
import json
import numpy as np

OUT = Path(__file__).resolve().parent
RATE = 48_000
FPS = 24
SPF = RATE // FPS
LENGTHS = np.array([61, 62, 62, 61, 105])
CUTS = np.r_[0, np.cumsum(LENGTHS)] * SPF
N = int(CUTS[-1])
HALF = 1152                 # 48 ms overlaps, centred on picture cuts
HANDLE = RATE // 2          # let reflections & filters run either side
C = 343.
CRANE = 281 * SPF
DIP = 211 * SPF
SEED = 19690716

# Contract camera centres, in shared.py's pad coordinates.
SITES = ((-12.55, 13.90, 5.75), (740., -122., -20.),
         (-1.62, 14.08, 41.35), (906.3078, -422.6183, -20.52),
         (2600., -695.2869, 4.))
# Inferred range clocks. S1 at 48 fps matches the two lip heights and
# avoids replaying the rise at the cut. Its f13 knock leads water at T+2.
CLOCKS = ((1.70, 48.), (3., 30.), (5.05, 36.), (6.81, 24.), (9.4, 25.))
# Subset of shared.RISE for estimating the acoustic path without bpy.
RISE = ((.30, .45, 1., 2., 3., 4., 5., 6., 8., 10., 10.8, 11., 12., 14.),
        (0., .019, .4, 2.6, 7., 13.6, 22.6, 34., 64., 104., 124.1, 129., 155., 218.))


def gain(db):
    return 10. ** (np.asarray(db) / 20.)


def rms(a):
    return np.sqrt(np.mean(a*a))


def unit(a):
    return a / max(rms(a), 1.e-14)


def ease(u):
    u = np.clip(u, 0., 1.)
    return u*u*(3. - 2.*u)


def rise(t, a, b):
    return ease((t-a)/(b-a))


def shape(t, *knots):
    """Smooth automation through (seconds, level) pairs."""
    u = np.interp(t, [p[0] for p in knots], np.arange(len(knots)))
    i = np.minimum(u.astype(int), len(knots)-2)
    v = np.array([p[1] for p in knots])
    return v[i] + (v[i+1]-v[i])*ease(u-i)


def bell(t, center, width):
    return np.exp(-.5*((t-center)/width)**2)


def gust(rng, t, mean_period):
    """Aperiodic control curve with unevenly spaced extrema in [-1, 1]."""
    seq = rng.uniform(.48, 1.56, math.ceil(2.2*np.ptp(t)/mean_period)+6)
    knots = t[0] + (np.cumsum(seq)-2.2)*mean_period
    a = rng.uniform(-1., 1., len(knots))
    u = np.interp(t, knots, np.arange(len(knots)))
    i = np.minimum(u.astype(int), len(knots)-2)
    return a[i] + (a[i+1]-a[i])*ease(u-i)


def level(rng, t, *controls):
    return gain(sum(db*gust(rng, t, period) for period, db in controls))


def tint(x, lo, hi, slope=0., order=2., speed=1.):
    """Smooth band and tilt (dB/octave). Heads and tails lie outside the edit."""
    n = len(x)
    f = np.fft.rfftfreq(n, speed/RATE)
    f[0] = 1.
    filt = (f/lo)**(slope / 6.0206)
    filt /= np.sqrt((1.+(lo/f)**(order*2.))*(1.+(f/hi)**(order*2.)))
    filt[0] = 0.
    return np.fft.irfft(np.fft.rfft(x)*filt, n)


def noise(rng, n, *band):
    return unit(tint(rng.standard_normal(n), *band))


def pan(x, p):
    """Equal power, p from -1 (left) to 1 (right). Centre is unity per ear."""
    return np.column_stack((x*np.sqrt(1.-p), x*np.sqrt(1.+p)))


def spread(mid, side, width, p=0.):
    result = pan(unit(mid), p)
    s = unit(side)*width
    result[:, 0] += s
    result[:, 1] -= s
    return unit(result)


def late(x, seconds):
    n = round(RATE*seconds)
    y = np.zeros_like(x)
    if n:
        y[n:] = x[:-n]
    else:
        y[:] = x
    return y


def field(t, *arrivals):
    """Unequal gusts, each (peak time, width, amount)."""
    return sum(g*bell(t, a, w) for a, w, g in arrivals)


class View:
    def __init__(self, index):
        self.i = i = index
        self.x, self.y, self.z = SITES[i]
        self.dur = LENGTHS[i]/FPS
        self.n = int(LENGTHS[i]*SPF+2*HANDLE)
        self.t = (np.arange(self.n)-HANDLE)/RATE
        start, rate = CLOCKS[i]
        self.speed = FPS/rate
        self.T = start + self.speed*self.t
        self.close = i in (0, 2)
        self.body = slice(HANDLE, -HANDLE)
        # Approximate retarded range time by two path-length iterations.
        dx, dy = (-3.27, 3.27) if self.close else (0., 0.)
        d2 = (self.x-dx)**2 + (self.y-dy)**2
        ret = self.T
        for _ in range(2):
            h = np.interp(ret, *RISE)
            ret = self.T - np.sqrt(d2+(self.z-h)**2)/C
        self.emitted = ret
        self.stems = {}

    def rng(self, number):
        return np.random.default_rng([SEED, self.i, number])

    def air(self, rng, lo, hi, tilt=-2., order=2.):
        return noise(rng, self.n, lo, hi, tilt, order, self.speed)

    def put(self, name, x, db, env=1.):
        assert x.shape == (self.n, 2)
        s = x * (gain(db)/rms(x[self.body])) * np.asarray(env).reshape(-1,1)
        # Particularly at half speed, remove infrasonic displacement and
        # the offset from asymmetrical waveforms before crossing angles.
        if name in ('Five engines','Jet shear','South outflow','North outflow'):
            s = colour_stereo(s, 17., 13900., 0., 3.5)
        self.stems[name] = s


def cape():
    """Continuous, lightly gusting coast. A little brighter over the lagoon."""
    rng = np.random.default_rng([SEED, 800])
    t = (np.arange(N+2*HANDLE)-HANDLE)/RATE
    def wind(a, b):
        return noise(rng, len(t), a, b, -3.)
    puff = level(rng, t, (.83, 3.3), (.193, 1.6))
    low = spread(wind(60, 415), wind(90, 640), .63, .12*gust(rng,t,1.13))
    reed = spread(wind(480, 3200), wind(780, 5100), .92, .23*gust(rng,t,.55))
    surf = spread(wind(170, 1250), wind(260, 1490), .83, -.11)
    w = (low*puff[:,None] + .52*reed*level(rng,t,(.47,4.5),(.106,1.7))[:,None]
         + .48*surf*level(rng,t,(1.3,3.3),(.21,2.1))[:,None])
    w = unit(w[HANDLE:-HANDLE])
    scale = np.full(N, -44.8)
    for j, db in enumerate([-45.,-46.,-45.5,-49.8,-45.]):
        a, b = CUTS[j:j+2]
        scale[a:b] = db
    for cut in CUTS[1:-1]:
        scale[cut-HALF:cut+HALF] = shape(np.arange(-HALF, HALF), (-HALF,scale[cut-1]),(HALF,scale[cut]))
    return w*gain(scale)[:,None]


def steepen(v, x, travel):
    """Time displacement of a pressure trace. Compressions catch up with
    slower air ahead. At a crossing collapse the fold to a single front,
    and restore finite bandwidth before mixing the trace.
    """
    n = np.arange(len(x))
    u = n - (RATE*travel/v.speed)*np.tanh(.66*x)
    u = .5*(np.maximum.accumulate(u) + np.minimum.accumulate(u[::-1])[::-1])
    return np.interp(n, u, x)


def fractures(v, driver, limit):
    """Unequal packets of N-shaped compression waves from the five jets.

    Place the first front of a packet preferentially on rising pressure.
    Smaller fronts arrive in its wake. Sample at range time, so even the
    tiny events stretch with an overcranked camera.
    """
    r, t = v.rng(12), v.emitted
    raw = np.zeros(v.n)
    slope = driver - late(driver,.0013/v.speed)
    a = t[0] + .04
    while a < t[-1]-.08:
        left, right = np.searchsorted(t, [a,a+.012])
        hit = t[left+np.argmax(slope[left:right])]
        energy = gain(r.uniform(-5.5,4.5))
        count = int(r.integers(2, 11))
        size = np.exp(r.uniform(np.log(.00068), np.log(.0042)))
        for k in range(count):
            tau = size*r.uniform(.54, 1.48)
            lo, hi = np.searchsorted(t,[hit,hit+8.*tau])
            u = (t[lo:hi]-hit)/tau
            amp = energy*gain(r.uniform(-4.2, 4.2))*np.exp(-1.22*k/count)
            raw[lo:hi] += amp*(1.-u)*np.exp(-u)*(1.-np.exp(-u*44.))
            hit += r.uniform(.0011,.0058)
        a += r.uniform(.009, .042)
    cap = tint(raw, 91., limit, -.7, 3.2, v.speed)
    # Gentle containment of rare coincidences before the outward path.
    return unit(np.tanh(0.15*unit(cap)))


def return_path(v):
    """Jet noise reflected off the launcher, steelwork and hard surfaces.
    Early taps followed by dense scatter. No closed room resonance.
    """
    r = v.rng(45)
    i = v.i
    direct = v.stems['Five engines'] + v.stems['Jet shear']
    x = tint(direct.mean(axis=1), 83., [1670,950,2150,775,640][i], -1.2,2.5,v.speed)
    first = [.037,.067,.021,.093,.079][i]/v.speed
    spread_time = [.095,.24,.145,.29,.31][i]/v.speed
    wet = np.zeros_like(direct)
    for ch in range(2):
        ir = np.zeros(round((first+spread_time)*RATE))
        for sec, amp in ((0.,.82),(.019,.56),(.051,-.31)):
            ir[round((first+sec+r.uniform(0.,.0021))*RATE)] += amp
        delays = r.uniform(0,spread_time,1800)
        values = r.standard_normal(len(delays))*np.exp(-3.7*delays/spread_time)
        np.add.at(ir, ((first+delays)*RATE).astype(int), values*.068)
        nfft = 2**int(len(x)+len(ir)-1).bit_length()
        wet[:,ch] = np.fft.irfft(np.fft.rfft(x,nfft)*np.fft.rfft(ir,nfft),nfft)[:v.n]
    p = [-.47,.34,.31,.26,.38][i]
    v.put('Tower return', wet*np.sqrt([1-p,1+p]), [-35.,-33.,-34.,-36.,-29.][i])


def across_water(v):
    """Very short additional path in the open. Use the image of the source
    in the water plane (shared.PAD_SEA), so the reflection moves with the
    retarded source, independent of the visible climb.
    """
    if v.close:
        return
    z = np.interp(v.emitted,*RISE)
    path = np.sqrt(v.x**2+v.y**2+(v.z-z)**2)
    reflected = np.sqrt(v.x**2+v.y**2+(v.z+z+2.*26.12)**2)
    bounce = v.t+(reflected-path)/(C*v.speed)
    amount = {1:.11,3:.24,4:.17}[v.i]
    for name in ('Five engines','Jet shear'):
        s = v.stems[name]
        for ch in (0,1):
            slightly_soft = tint(s[:,ch],35.,1120.,-.45,2.,v.speed)
            s[:,ch] += amount*np.interp(v.t,bounce,slightly_soft)


def open_jet(v):
    """Late arrival from the climb. The portion of jet exposed above
    the deck grows from a few metres to two widths of the hole.
    Pick out the compression fronts of that same pressure record.
    """
    gap = np.interp(v.emitted,*RISE)-2.8
    clear = rise(gap,4.8,19.)
    shear = v.stems['Jet shear']
    direct = (v.stems['Five engines'] + shear).mean(axis=1)
    slope = np.diff(direct,prepend=direct[0])
    # Keep the steep compressions in irregular packets. Soften the high
    # end for the long path and put the positive lobe just behind the
    # pressure rise (five samples), so the attack keeps its shape.
    slope = slope / rms(slope[v.body])
    sharp = np.maximum(0.,slope-1.28)
    snap = tint(np.tanh(sharp*.35)**2, 850.,3110.,.4,3.6,v.speed)
    gusts = level(v.rng(87),v.emitted,(.112,3.2),(.032,1.7))
    exposed = late(snap,5./RATE)*gusts*clear
    shear += pan(exposed,-.12+.11*clear)*.157


def pressure(v):
    """Turbulent jet mass and its much faster, intermittent shear noise."""
    r, i, t, q = v.rng(1), v.i, v.t, v.emitted
    # Power follows clearance of the liner. At the tracking site T~2.95
    # reaches the microphone at T+10.8. Bar 14 opens at S4 frame 27.
    if i == 0:
        weight = shape(t, (0.,1.24),(.54,.96),(.98,1.04),(1.82,1.08),(2.43,1.14))
        edge = shape(t, (.4,.47),(.72,.55),(1.09,.97),(2.,1.24))
    elif i == 1:
        weight = .98 + .18*rise(q, 2.02, 2.71)
        edge = .55 + .7*rise(q, 2.05, 2.62)
    elif i == 2:
        weight = shape(q, (5.,.69),(5.89,.88),(6.33,1.18),(6.61,1.33))
        edge = shape(q, (5.,.42),(5.97,.59),(6.19,.90),(6.51,1.43))
    elif i == 3:
        weight = shape(t, (.12,1.1),(.76,.76),(26/24,.42),(1.55,.5),(2.46,.83))
        edge = shape(t, (0.,1.07),(1.15,.62),(2.24,.92))
    else:
        pin = (CRANE-CUTS[4])/RATE
        # Through 2.7 km of air the bass builds ahead of the cracks.
        # The strongest pressure swell crests in the crossing frame.
        dt = t - pin
        weight = shape(dt, (-1.33,.26),(-.67,.31),(-.32,.41),(-.218,.36),
                       (-.133,.63),(-.097,.61),(-.047,.79),(.009,2.11),
                       (.102,1.42),(.37,1.03),(.78,.84),(1.38,.99),
                       (1.99,.85),(2.48,.94),(2.79,.83))
        # The tower reflects the direct wave later. Within that direct
        # wave the five turbulent streams have different path lengths.
        # Use the 9.243 m engine circle to fan out the steepest rise.
        offset = []
        for k in range(4):
            a = math.pi/4 + k*math.pi/2
            d = math.hypot(v.x-4.6215*math.cos(a), v.y-4.6215*math.sin(a))
            offset.append((d-math.hypot(v.x,v.y))/(C*v.speed))
        front = sum(rise(dt-lag,-.018,.015) for lag in offset+[0.]) / 5.
        edge = shape(dt, (-1.27,.11),(-.68,.21),(-.37,.24),(-.195,.37),
                     (-.126,.29),(-.071,.49),(-.041,.46),(.012,.79))
        edge += front*shape(dt,(.015,1.36),(.102,.67),(.286,.22),(.84,.08),
                            (1.22,.15),(1.63,.12),(2.14,.23),(2.58,.09),(2.92,.21))

    # Correlate the different scales of eddies, but leave local fluctuations.
    swell = level(r,q,(.42,2.5),(.117,1.8),(.032,1.7))
    if i == 4:
        sustain = rise(dt,-.111,.0)*(1.-rise(dt,.034,.29))
        swell += .83*sustain*(1.-swell)
        swell *= gain(-1.55*bell(dt,1.97,.093))
    def air(*band):
        return v.air(r, *band)
    bass = air(30 if i==4 else 33,117,-3.4,3.5)
    chest = air(86,257,-3.,2.6)
    throat = air(246,1040 if v.close else 611,-4.8)
    driver = (1.29 if i==4 else 1.)*bass + .68*chest + .34*throat
    # Compression / expansion asymmetry and roughness of the pressure wave.
    drive = unit(driver)
    nonlinear = steepen(v, drive, [.00097,.0022,.00091,.0025,.0032][i])
    pushed = nonlinear + .18*(nonlinear*nonlinear - np.mean(nonlinear*nonlinear))
    body = spread(tint(pushed,29,1180,-.1,3,v.speed),air(66,384,-3.), [.30,.28,.24,.28,.28][i],
                  [.045,-.105,-.155,-.068,-.116][i])
    v.put("Five engines", body, [-21.8,-26.2,-21.1,-28.5,-18.4][i], weight*swell)
    tear = air(190,960,-3.3,2.4)
    edge_limit = [6650,2480,7080,1920,1840][i]
    ragged = air(690,edge_limit,-4.1)
    grit = air(1920,edge_limit*1.28,-2.)
    fray = fractures(v,drive,edge_limit)
    fronts = unit(tint(nonlinear, 330.,edge_limit,1.2,3.,v.speed))
    width = .50 if v.close else .34
    pan_pos = [.07,-.15,-.24,-.09,-.14][i]
    if i == 4:
        # Steep arrivals come in ragged bunches. Keep the roar underneath
        # continuous as the hard edge spreads away from the tower.
        bursts = level(v.rng(72),q,(.173,3.3),(.047,1.9))
        bursts = 1. + (bursts-1.)*rise(dt,.066,.34)
        fray *= bursts
        fronts *= .45+.55*bursts
        width = .27+.17*rise(dt,.08,1.55)
        pan_pos += .11*rise(dt,.41,2.42)
    shred = (tear + .63*ragged + (.23 if v.close else .068)*grit +
             [.79,1.16,.94,1.22,2.08][i]*fray + .68*fronts)
    side = air(310,edge_limit,-4.) + .8*late(fray,.0047/v.speed)
    crackle = spread(shred, side, width, pan_pos)
    v.put("Jet shear", crackle, [-24.6,-31.,-23.8,-32.,-21.25][i],
          edge*swell*level(r,q,(.113,1.9),(.022,1.9),(.006,1.7)))
    if i == 4:
        open_jet(v)
    return_path(v)
    across_water(v)


def trench(v):
    """Two streams off the wedge with different path lengths and spectra."""
    i, t = v.i, v.t
    for j, y in enumerate([-54.5,82.5]):
        r = v.rng(4+j)
        dist = math.sqrt(v.x**2+(v.y-y)**2+(v.z+16.)**2)
        q = v.T - (dist+abs(y))/C
        def wind(*band):
            return v.air(r,*band)
        low = wind(33-5*j, 105-17*j, -2.2, 3.7)
        rumble = wind(93-16*j, 260-62*j,-3.7)
        churn = wind(183-12*j, 761-209*j,-3.7)
        low = unit(np.tanh(low*.54))
        eddy = (.51-.10*j)*churn*level(r,q,(.165,3.6),(.041,2.7))
        p = [.58,-.39,-.39,-.53,-.33][i]*(1-2*j)
        if i == 3:
            # At the lagoon we can separate the two open ends. A load on
            # the wedge excites both. q accounts for the extra 87 m by
            # the north route. Let the coarser outer roll trail the lip.
            # The shared swells are mixed with independent local eddies.
            def surge(time):
                return field(time,(3.81,.083,.58),(4.19,.126,1.),
                             (4.43,.048,.31),(5.29,.094,.78),(5.91,.146,.87))
            hit = surge(q)
            roll = surge(q-.095-.053*j)
            low *= .61+.84*roll
            rumble *= .64+.84*hit
            eddy *= .57+.83*hit
            p = (2*j-1)*(.45+.20*roll)
        rolling = low + .83*rumble + eddy
        x = spread(rolling,wind(75,421,-3.),.31,p)
        env = level(r,q,(.34,2.6),(.15,2.2),(.041,1.8))
        env *= 1.+.21*bell(q,3.07,.17)+.16*bell(q,4.21,.28)
        if i == 3:
            env *= shape(t, (.16,.935),(.65,.87),(26/24,.635),(1.84,.74),(2.5,.81))
            if j:
                env *= gain(1.34)
        if i == 4:
            env *= .50+.57*rise(q,2.82,3.17)
        v.put(("South outflow","North outflow")[j], x,
              [-31.,-26.4,-33.,-27.5,-25.7][i]-j*[.6,1.8,1.,1.55,.9][i], env)


# A contact excites several inharmonic modes. The last column is the time
# for the amplitude to fall to 1/e, in range seconds. No sampled strikes.
DECK = ((86,1.,.052), (151,.86,.033), (238,.51,.066), (488,.31,.023),
        (917,.26,.032), (1503,.17,.018), (2754,.13,.008))
PORT = ((163,.92,.034), (284,1.,.041), (395,.56,.021), (654,.47,.029),
        (1397,.47,.019), (2050,.31,.012), (3471,.14,.008))
BOLT = ((332,.54,.008), (751,.96,.006), (1298,.74,.011),
        (2452,.87,.005), (3321,.45,.003), (5617,.32,.002))
ICE = ((617,.59,.008), (1420,1.,.004), (2319,.84,.0045), (3664,.55,.0031),
       (6373,.51,.0017), (8381,.24,.001))
PIPE = ((177,.60,.022), (291,.89,.017), (647,.80,.014),
        (881,.49,.018), (1102,.42,.012), (2142,.35,.007))


def strike(v, r, dest, when, p, amp, modes, pitch=1., contact=.0003,
           decay=1., rasp=.5):
    """One driven contact, including a brief rough scrape on impact."""
    first = max(0, math.ceil(when*RATE) + HANDLE)
    end = min(v.n, first + round(6*max(d for _,_,d in modes)*decay*RATE/v.speed))
    if end-first < 64:
        return
    u = (v.t[first:end]-when)*v.speed
    y = np.zeros(len(u))
    for freq, power, life in modes:
        f = pitch*freq*r.uniform(.983, 1.017)
        if f*v.speed > 16200.:
            continue
        life *= decay*r.uniform(.84,1.14)
        active = min(len(u), int(6*life*RATE/v.speed)+1)
        z = u[:active]
        y[:active] += (power*gain(r.uniform(-3.,3.))*np.exp(-z/life)
                       * np.sin(2*np.pi*f*z+r.uniform(-.67,.67)))
    # A short, coloured friction transient. The contact width is the
    # difference between a flake, a plate, a fastener and a hose end.
    m = min(len(y), max(55, int(42*contact*RATE/v.speed)))
    w = r.standard_normal(m)
    k = np.hanning(min(33,max(6,round(contact*RATE*.45))))
    scratch = np.convolve(w, k/np.linalg.norm(k), 'same')
    y[:m] += rasp*scratch*np.exp(-u[:m]/(contact*5.))
    y *= (1.-np.exp(-u/contact)) * amp
    y[-45:] *= np.linspace(1.,0.,45)
    pair = pan(y,p)
    if modes is ICE:
        # A 10 cm stereo pair hears a shower of airborne fragments at
        # different times. Leave the direct, conducted knocks coherent.
        lag = round(abs(p)*.10*RATE/(C*v.speed))
        if lag:
            ear = 0 if p>0 else 1
            pair[lag:,ear] = pair[:-lag,ear].copy()
            pair[:lag,ear] = 0.
    dest[first:end] += pair


def colour_stereo(x, *band):
    return np.column_stack([tint(channel, *band) for channel in x.T])


def ice(v):
    if not v.close:
        return
    i, r = v.i, v.rng(8)
    # Time of plate strike at the grille, lateral position and relative size.
    # Most of the shower is early, before spray or glare obscures the shell.
    bursts = [
        (-.037,-.69,.79), (.081,-.56,.91), (.273,-.21,1.19),
        (.419,.04,.62), (.573,-.62,.41), (.681,.39,.87),
        (.986,.63,1.04), (1.171,.36,.52), (1.352,-.16,.38),
        (1.805,.68,.39), (2.11,-.21,.27), (2.303,.51,.2)
    ] if i == 0 else [
        (-.049,.36,.51), (.139,-.44,1.06), (.315,-.22,.81),
        (.524,.14,.55), (.694,.51,1.23), (.89,-.51,.62),
        (1.024,.34,.82), (1.185,.47,.37), (1.387,-.26,.3),
        (1.798,.42,.24), (2.095,-.51,.17)
    ]
    taps = np.zeros((v.n,2))
    for when, p, scale in bursts:
        # The struck steel responds as well as the ice. Fragments land at
        # different pitches and scatter on both sides of the first contact.
        strike(v,r,taps,when,p,.72*scale,PORT if i else DECK,1.06,
               .00031,.46,1.22)
        strike(v,r,taps,when+.0008,p,scale*1.4,ICE,
               r.uniform(.71,1.18)/max(.63,scale),.00011,.82,1.12)
        for _ in range(int(r.integers(9,26))):
            dt = r.uniform(.007,.177)**1.13 / v.speed
            pos = np.clip(p+r.normal(0,.19+dt),-.89,.89)
            size = scale*gain(r.uniform(-5.8,3.1))*np.exp(-dt*6.)
            strike(v,r,taps,when+dt,pos,.62*size,ICE,r.uniform(.86,1.81),
                   .00012,r.uniform(.54,1.14),1.26)
            if r.random() < .32:
                strike(v,r,taps,when+dt+r.uniform(.009,.043),pos*.9,
                       .28*size, BOLT,r.uniform(.94,1.24),.00017,.53,1.1)
    taps += late(taps[:,::-1],.0087/v.speed)*.18 + late(taps,.021/v.speed)*.11
    x = colour_stereo(taps, 250., 7100., -.2, 3.6)
    # Tiny pieces rustling between the distinct plate impacts.
    curtain = spread(v.air(r,1450,7200,-1),v.air(r,2070,7900,-2),.85)
    curtain *= (level(r,v.T,(.011,4.5),(.053,3.1),(.141,2.6))
                * (1.-.94*rise(v.t,.81,1.43)))[:,None]
    v.put('Ice on steel', unit(x) + .23*unit(curtain), -33.5 if i==0 else -34.2)


def fitting(v):
    if not v.close:
        return
    r, t = v.rng(9), v.t
    port = v.i==2
    modes = PORT if port else DECK
    p = .57 if port else .27
    # A low structural path follows the very same burn driving the air.
    drive = v.stems['Five engines'].mean(axis=1)
    f0 = 164. if port else 95.
    rail = tint(drive, f0*.89, f0*1.11, 0., 5.,v.speed)
    rail2 = tint(drive, f0*1.59, f0*2.01, 0., 5.,v.speed)
    chassis = pan(unit(rail)+.6*unit(rail2), .57*p)
    # The loose retaining plate hits the stop in flurries at load reversals.
    taps = np.zeros_like(chassis)
    force = unit(rail+.38*unit(rail2)*rms(rail))
    times = np.flatnonzero((force[1:]>.77) & (force[:-1]<=.77))
    for j in times:
        if r.random()>.65:
            continue
        dt = t[j]+r.uniform(0.,.0021)
        size = gain(r.uniform(-5.,4.1))
        for k in range(int(r.integers(1,4))):
            strike(v,r,taps,dt,p+r.uniform(-.1,.1),size, BOLT,
                   1.17 if port else .83,.00028,.91,.61)
            dt += r.uniform(.0019,.006)/v.speed
            size *= r.uniform(.34,.89)
    clank = np.zeros_like(chassis)
    # Real frame cues in between isolated loose-joint hits.
    knocks = ((-.078,.74),(.328,.6),(.642,1.02),(1.196,.63),(1.481,.79),
              (1.713,.54),(1.910,.83),(2.31,.68)) if port else (
              (-.019,.87),(.13,1.1),(.517,1.46),(.872,.63),
              (1.142,.53),(1.807,.93),(1.975,.54),(2.412,.76))
    for when, size in knocks:
        side = p+r.uniform(-.17,.17)
        strike(v,r,clank,when,side,size,modes,1.,.00069,1.,.84)
        strike(v,r,clank,when+r.uniform(.013,.033),side,.38*size,
               modes,.94,.00057,.48,1.14)
    env = (shape(t,(.14,.92),(1.,.69),(1.5,1.3),(1.81,1.22),(2.41,.76))
           if port else shape(t,(.04,1.13),(.52,1.17),(1.52,.68),(2.32,.72)))
    taps = unit(taps)
    if port:
        # A loose clip rides against its stop under sustained pressure.
        # Let the harder clunks through while the fine chatter breaks up.
        clearance = level(v.rng(91),v.T,(.064,4.8),(.023,2.1))
        taps *= (.76*clearance*(1.-.57*bell(t,35/24,.111)))[:,None]
    vibration = .53*unit(chassis) + .64*taps + .82*unit(clank)
    v.put('Port chatter' if port else 'Deck knocks',
          colour_stereo(vibration,41.,5100.,0.,3.5),-27.8 if port else -27., env)


def fin(v):
    if v.i!=2:
        return
    r,t = v.rng(15), v.t
    # The moving fin both displaces air and scatters some of the same
    # pressure heard directly. Sample its leading spar and trailing strip.
    # Local form of the shared rise curve on T+4..8, and southward lean.
    age = v.T - 6.
    h = 34.+12.6*age+age**2*np.where(age<0,1.2,1.1+.05*age)
    tilt = np.deg2rad(1.5)*rise(v.T,1.7,5.7)*(1.-rise(v.T,5.7,9.7))
    sound = (v.stems['Five engines'] + v.stems['Jet shear']).mean(axis=1)
    wing = np.zeros((v.n,2))
    for radius,z,p,g,soft in ((7.05,8.0,.18,.77,1580.),(8.29,7.22,.4,1.,2440.),
                              (9.48,6.40,.56,.64,2800.),(8.12,5.03,.39,.68,1310.)):
        y = radius/math.sqrt(2)
        dy = y*np.cos(tilt)-z*np.sin(tilt)-v.y
        dz = h+y*np.sin(tilt)+z*np.cos(tilt)-v.z
        d = np.sqrt((v.x+y)**2+dy**2+dz**2)
        # A moving edge gives both paths a slight Doppler shift. Estimate
        # the shorter, incoming leg in the frame of the rising vehicle.
        hop = math.hypot(radius-4.6215,z)/C
        echoed = np.interp(v.T-hop,v.emitted,sound)
        bounce = unit(tint(echoed,340.,soft,-.8,2.7,v.speed))
        air = v.air(r,205.,860.,-2.3) + .69*v.air(r,710.,soft,-2.5)
        # The narrow spar leads. A turbulent wake clears the port last.
        env = (.87*bell(dz,0,.88)+.3*bell(dz,1.07,1.84))
        env *= (9./d)*level(r,v.T,(.051,2.),(.012,1.9))
        piece = (air + .235*bounce)*env*g
        for channel,side in enumerate((-1.,1.)):
            arrival = t + (d-side*.05*p)/(C*v.speed)
            wing[:,channel] += math.sqrt(1.+side*p)*np.interp(t,arrival,piece)
    v.put('Fin passage',wing,-31.65)


def arms(v):
    """Truss friction and loose pipes, across three quarters of a kilometre."""
    if v.i != 1:
        return
    r = v.rng(21)
    hinges = np.zeros((v.n, 2))
    hoses = np.zeros_like(hinges)
    vapour = np.zeros_like(hinges)
    # Use the swing timing and easing from shared.set_tower. The
    # bearings have a little play, so the bolted flanges respond to
    # short, irregular runs of friction as the lines take up load.
    modes = ((174, .56, .077), (293, .69, .081), (496, 1., .061),
             (724, .79, .043), (1146, .65, .037), (1463, .42, .026))
    slip = np.zeros_like(hinges)
    for k,(height,travel) in enumerate(zip([53.,66.,73.,84.,96.],[6.4,7.4,7.7,8.4,9.])):
        x = 2.76 if k<2 else 3.72
        path = math.sqrt((x-v.x)**2+(16.04-v.y)**2+(height-v.z)**2)
        q = v.T-path/C
        u = np.clip((q-.53)/(travel-.08),0,1)
        sweep = ease(u)
        load = .27 + 4*u*(1.-u)*(1.+.36*(1.-2.*sweep))
        pos = .18+k*.032+.16*rise(q,.52,3.8)
        # Intermittent stick and slip on the loaded bearings.
        f = r.uniform(145.,223.)
        flex = v.air(r,.84*f,1.13*f,-1.,6.)
        rasp = v.air(r,380.,1100.,-2.4,3.2)
        grip = np.zeros(v.n)
        for _ in range(4):
            a = r.uniform(.83,2.95)
            grip += bell(q,a,r.uniform(.057,.19))*gain(r.uniform(-4.,4.))
        hinges += pan((flex+.57*rasp)*load*grip*level(r,q,(.076,2.6),(.023,2.3)),pos)

        # Estimate the fraction of the stroke that takes up the slack
        # in each line, then convert to arrival time at the east site.
        s = v.rng(120+k)
        angle = sweep*(1.+.36*(1.-sweep))
        strain = [.037,.165,.072,.088,.161][k]
        onset = np.interp(strain,angle,v.t)
        strength = [1.,.66,.47,.85,.42][k]
        pitch = [1.14,1.02,.925,.87,.81][k]
        n = int(s.integers(6,15))
        when = onset
        for step in range(n):
            u0 = step/(n-1)
            force = strength*(.39+.63*math.sin(math.pi*u0))*gain(s.uniform(-4.,3.))
            strike(v,s,slip,when,.35+.04*k,force,modes,pitch*s.uniform(.982,1.018),
                   s.uniform(.00047,.001),s.uniform(.63,.98),1.16)
            when += s.uniform(.005,.023)*(1.41-u0)/v.speed
        # One softer, loose coupling knocks back as the load comes off.
        strike(v,s,hoses,when+s.uniform(.03,.085),.32+.041*k,1.43*strength,
               PIPE,.97*pitch,.0011,1.62,1.35)
        start = r.uniform(.66,1.12)
        while start<2.94:
            when = (start+path/C-CLOCKS[1][0])/v.speed
            size = gain(r.uniform(-5.,3.))*np.exp(-.58*(start-.78))
            strike(v,r,hoses,when,.16+k*.061,size,PIPE,r.uniform(.81,1.08),
                   .0016,1.31,1.67)
            strike(v,r,hoses,when+r.uniform(.027,.081),.25,.37*size,PIPE,
                   .92,.0011,.72,1.41)
            start += r.uniform(.29,.73)
        breath = v.air(r,521.,2100.,-3.2,3.5)
        env = np.exp(-.83*(q-.64))*(.47+grip)*level(r,q,(.067,3.7),(.021,1.9))
        vapour += pan(breath*env,pos)

    def distant(x):
        # Stagger reflections from the far faces of the tower. Keep the
        # initial contact to the right and soften both paths over distance.
        out = x.copy()
        for delay, amount in ((.014,.28),(.039,.19),(.064,-.13),(.095,.10)):
            out += amount*late(x[:,::-1],delay/v.speed)
        return colour_stereo(out,121.,1410.,-.22,3.8)
    v.put('Truss flex',distant(.74*unit(hinges)+unit(slip)),-34.45)
    v.put('Loose lines',distant(hoses),-36.9)
    v.put('Vapour at disconnects',vapour,-40.8)


def droplets(v, r, density, close):
    """Thin first splash then a short rising water resonance per drop."""
    y = np.zeros((v.n,2))
    when = -.15
    while when < v.dur+.11:
        pos = r.uniform(-.85,.86)
        size = gain(r.uniform(-5.9,4.))
        for _ in range(int(r.integers(2,7))):
            when_hit = when+r.uniform(0.,.052)
            f = r.uniform(1310.,6200.) if close else r.uniform(421.,2940.)
            damp = r.uniform(.0014,.0056)
            amp = size*gain(r.uniform(-5.,3.))
            a = round(when_hit*RATE)+HANDLE
            b = a+round(7.*damp*RATE/v.speed)
            u = (v.t[a:b]-v.t[a])*v.speed
            env = amp*(1.-np.exp(-u/.00017))*np.exp(-u/damp)
            pitch = 2.*np.pi*f*u*(1.+.046*u/damp)
            splash = r.standard_normal(len(u))
            splash = np.convolve(splash, (.15,.36,.46,.36,.15), 'same')
            y[a:b] += pan((np.sin(pitch)+splash*1.43)*env, pos)
        when += r.exponential(1./density)/v.speed
    return colour_stereo(y,352.,6460. if close else 3820.,-.9,3.)


def deck_water(v):
    """Close socket. One header feeds the deck and the four slot faces.
    Sample the 29 ML_NOZZLES and the front of the curtain in shared.py.
    The slot fills downward while the deck streams cross open steel.
    """
    r = v.rng(230)
    q = v.T
    outlets = [(s*10.45,y,2.998) for s in (-1,1)
               for y in (-9.1,-7.,-4.95,-2.9,2.9,4.95,7.,9.1)]
    outlets += [(x,s*10.45,2.998) for s in (-1,1)
                for x in (-8.2,-5.5,-2.8,2.8,5.5,8.2)] + [(0.,10.45,2.998)]
    assert len(outlets) == 29

    def path(x,y,z):
        # Project the source on the right axis of ML_E8. The pair is
        # 10 cm across, as for the fragments hitting steel.
        dx, dy = x-v.x, y-v.y
        d = math.sqrt(dx**2+dy**2+(z-v.z)**2)
        return d, (-13.9*dx-11.99*dy)/(math.hypot(13.9,11.99)*d)

    def hear(a,p):
        stereo = pan(a,p)
        ch = 0 if p>0 else 1
        stereo[:,ch] = late(stereo[:,ch],.10*abs(p)/(C*v.speed))
        return stereo

    jets, curtain = np.zeros((2,v.n,2))
    # The west and north branches fill together but the spray tears off
    # in sheets at different times on each. Distant rows are screened.
    for x,y,z in outlets:
        d,p = path(x,y,z)
        u = q-2.-d/C
        open_fraction = rise(u,0.,r.uniform(.18,.28))
        state = level(r,u,(.072,4.2),(.014,3.4))
        liquid = v.air(r,350.,1740.,-1.4)
        cloud = v.air(r,1700.,8470.,-1.5,3.)
        stream = (.82*liquid + cloud*level(r,u,(.009,4.),(.04,3.2)))
        env = open_fraction + .8*bell(u,.097,.041)*rise(u,0.,.068)
        jets += hear(stream*state*env,p)*(6./d)**1.36

    # A low wash in the well first, then hotter, intermittent bursts
    # as water meets the flow. Wind carries some of it back to the socket.
    sides = [(s*6.21,y) for s in (-1,1) for y in (-4.55,0.,4.55)]
    for x,y in sides + [(y,x) for x,y in sides]:
        d,p = path(x,y,2.596)
        u = q-2.-d/C
        fill = rise(u,0.,.31)
        sheet = v.air(r,157.,970.,-2.4)
        steam = v.air(r,1160.,5050.,.3,3.)
        rush = field(u-r.uniform(-.035,.035),
                     (.291,.051,.99),(.50,.068,.69),(.778,.034,.77))
        flash = rise(u,.08,.264)*(.48+rush)*level(r,u,(.029,5.2),(.005,2.8))
        curtain += hear((sheet*fill + 1.15*steam*flash)*level(r,u,(.111,3.)),p)/d
    v.put('Hole curtain',curtain,-35.1)

    # A few nearer showers return from the lip. The first is broken
    # up by the rail, then the rest wash over the sides of the socket.
    flecks = droplets(v,v.rng(240),64.,True)
    spray = field(q,(2.16,.022,1.),(2.368,.036,.78),(2.583,.022,.94),
                    (2.70,.046,.41),(2.893,.028,.67))
    flecks *= (rise(q,2.11,2.158)*(.16+spray))[:,None]
    # The C13 valve knocks reach the fitting through the supply pipe.
    header = np.zeros_like(jets)
    strike(v,v.rng(241),header,.503,.17,.83,PIPE,.81,.0015,1.24,1.03)
    strike(v,r,header,.524,-.22,.42,DECK,1.02,.0014,.84,.67)
    v.put('Deck quench',unit(jets)+.54*unit(flecks)+.61*unit(header),-32.19)


def spray(v):
    i, r, t = v.i, v.rng(23), v.t
    if i == 0:
        deck_water(v)
    elif i == 2:
        jets = np.zeros((v.n,2))
        for path,p in [(2.41,.18),(3.7,.43),(5.5,.74),(7.88,-.26)]:
            u = v.T-path/C
            froth = v.air(r,226.,1170.,-1.9)
            spray = v.air(r,1570.,7650.,-2.4)
            hiss = v.air(r,890.,2800.,.4)
            stream = .92*froth + .71*spray*level(r,u,(.047,3.8),(.007,3.)) + .63*hiss
            jets += pan(stream*level(r,u,(.178,3.3),(.037,2.8)),p)
        beads = droplets(v,r,53.,True)
        x = unit(jets) + .57*unit(beads)
        v.put('Arm 2 runoff',x,-33.,1.-.37*rise(t,1.22,2.22))
    else:
        # Distant spray. Earlier parked arms are already wet. No added
        # percussive parking sounds when the last arms appear to stop.
        dist = math.hypot(v.x,v.y)
        wet = v.T - dist/C
        steam = spread(v.air(r,451.,1650.,-2.7),v.air(r,531.,1874.,-3.2),.48,.22)
        env = level(r,wet,(.18,3.),(.035,1.7))
        env *= .4+.67*rise(wet,2.,2.34)
        v.put('Distant spray',steam,[-50.,-42.1,-50.,-42.,-48.][i],env)


def lagoon(v):
    if v.i!=3:
        return
    r, t = v.rng(26), v.t
    # Wind chop breaking in the narrow strip at the foot of the frame.
    movement = level(r,t,(.137,2.7),(.035,2.4),(.015,1.8))
    chop = field(t,(-.091,.18,.71),(.358,.092,.62),(.773,.16,.39),
                 (1.178,.121,1.),(1.421,.211,.53),(1.919,.094,.51),
                 (2.33,.22,.69))
    foam = v.air(r,548.,3240.,-2.8)
    laps = v.air(r,176.,650.,-1.4)
    side = v.air(r,345.,2050.,-3.)
    wash = spread(laps+.78*foam,side,.84,-.37+.29*gust(r,t,.49))
    drops = droplets(v,r,39.,False)
    wavelets = wash*movement[:,None] + .3*unit(drops)
    v.put('Lagoon chop',wavelets*(.21+chop)[:,None],-38.2)


def render():
    stems = {"Cape wind":cape()}
    for i in range(5):
        v = View(i)
        pressure(v)
        trench(v)
        fitting(v)
        ice(v)
        fin(v)
        arms(v)
        spray(v)
        lagoon(v)
        # Equal-power overlaps operate on independent, pre-rolled captures.
        a, b = CUTS[i:i+2]
        l, h = max(0,a-HALF), min(N,b+HALF)
        g = np.ones(h-l)
        u = np.arange(2*HALF)/(2*HALF-1)
        fade = np.sin(.5*np.pi*ease(u))
        if i > 0:
            g[:2*HALF] = fade
        if i < 4:
            g[-2*HALF:] = fade[::-1]
        for name, x in v.stems.items():
            if name not in stems:
                stems[name] = np.zeros((N,2))
            stems[name][l:h] += x[HANDLE+l-a:HANDLE+h-a]*g[:,None]
    return stems


def master(stems):
    # A single static level change, common to every source.
    x = sum(stems.values())
    k = gain(-3.8) / np.max(np.abs(x))
    for y in stems.values():
        y *= k
    return x*k


def write(x):
    path = OUT/"ambience.wav"
    rng = np.random.default_rng([SEED, 16])
    pcm = np.rint(x*32768. + (rng.random(x.shape)-rng.random(x.shape))).astype('<i2')
    assert x.shape == (N,2) and np.all(np.isfinite(x)) and np.max(np.abs(x)) < gain(-3.)
    tmp = path.with_suffix(".wav.tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        w.writeframes(pcm.tobytes())
    with wave.open(str(tmp), "rb") as w:
        assert (w.getnframes(),w.getframerate(),w.getnchannels(),w.getsampwidth()) == (702000,RATE,2,2)
        out = np.frombuffer(w.readframes(N), dtype="<i2").astype(float).reshape((N,2))/32768.
    assert np.array_equal(pcm, out*32768.) and np.max(abs(out)) < gain(-3.)
    os.replace(tmp, path)
    return out


def dbfs(value):
    return 20.*math.log10(float(value)) if value else -math.inf


def peak(x):
    return np.max(np.abs(x))


def oversampled_peak(x):
    """Check for between-sample overs at quarter-sample offsets."""
    value = peak(x)
    k = np.arange(-32,33)
    padded = np.pad(x, ((32,32),(0,0)), mode='reflect')
    for fraction in (.25, .5, .75):
        impulse = np.sinc(k-fraction)*np.kaiser(len(k),9.)
        impulse /= impulse.sum()
        for channel in padded.T:
            value = max(value,peak(np.convolve(channel,impulse[::-1],'valid')))
    return value


def shares(x):
    """One-sided Fourier energy, including DC and counting Nyquist once."""
    f = np.fft.rfftfreq(len(x),1./RATE)
    energy = np.sum(np.abs(np.fft.rfft(x,axis=0))**2,axis=1)
    energy[1:] *= 2.
    if len(x)%2==0:
        energy[-1] *= .5
    assert np.isclose(energy.sum()/len(x),np.sum(x*x))
    return 100.*np.array([energy[f<200.].sum(),
                          energy[(f>=200.) & (f<=2000.)].sum(),
                          energy[f>2000.].sum()])/energy.sum()


def correlation(x):
    return float(np.corrcoef(x.T)[0,1])


def report(x, stems):
    """Regenerate the measurement appendix from the PCM read back by write().
    Stem figures use the final gains before the one common dither pass.
    """
    cue = int((CRANE-CUTS[4])//SPF+1)
    assert cue==36 and CUTS[4] < 257*SPF < CRANE < 302*SPF < CUTS[5]
    # Keep synthesis stand-alone. When the lead's sheet is present check
    # its five frame counts and the protected cue against the edit.
    contract = OUT/'contracts.json'
    if contract.exists():
        c = json.loads(contract.read_text())
        assert c['fps']==FPS and [s['frames'] for s in c['shots']]==LENGTHS.tolist()
        assert any(e['frame']==cue for e in c['shots'][-1]['events'])
    sec = lambda a: a/RATE
    frame = lambda n: x[(n-1)*SPF:n*SPF]
    mid = x.mean(axis=1)
    mono_delta = dbfs(rms(mid)/rms(x))
    truepeak = oversampled_peak(x)
    r = correlation(x)
    assert -.2 < r < .9 and truepeak < gain(-3.)
    # 25 ms blocks, whole file, including both ends.
    quiet = np.min(np.sqrt(np.mean(x.reshape(-1,1200,2)**2,axis=(1,2))))
    assert quiet > gain(-60.)
    header = "## Measurements from ambience.wav"
    notes = [header, ""]
    add = notes.append
    add(f"**{sec(len(x)):.3f} s** at 48,000 Hz, stereo signed 16-bit PCM. "
        f"{len(x):,} sample frames, {x.size:,} individual samples, "
        f"{len(x)//SPF} picture frames at 24 fps. Each picture frame spans {SPF:,} sample frames.")
    add("")
    add(f"The whole track peaks at **{dbfs(peak(x)):.2f} dBFS** with **{dbfs(rms(x)):.2f} dBFS RMS**. "
        f"The estimated peak at 4× oversampling is {dbfs(truepeak):.2f} dBTP. "
        f"Left/right correlation is **{r:.4f}**. Averaging to mono changes RMS by {mono_delta:+.2f} dB.")
    add("")
    add(f"The first and last 100 ms measure {dbfs(rms(x[:4800])):.2f} and "
        f"{dbfs(rms(x[-4800:])):.2f} dBFS RMS. The quietest 25 ms block measures "
        f"{dbfs(quiet):.2f} dBFS RMS. Both ends run through the cut at full mix level.")
    add("")
    start = dbfs(rms(x[CRANE-RATE:CRANE]))
    finish = dbfs(rms(x[CRANE:CRANE+RATE]))
    loudest = np.argmax(np.mean(x.reshape(-1,SPF,2)**2,axis=(1,2)))+1
    assert loudest == 282 and finish > start
    add(f"**C282** starts at {sec(CRANE):.6f} s, sample frame {CRANE:,} counting from zero. "
        f"The second before the crossing measures {start:.2f} dBFS RMS and the second from the "
        f"crossing measures {finish:.2f} dBFS RMS, a rise of {finish-start:.2f} dB. "
        f"The strongest picture frame by RMS is C{loudest}.")
    add("")
    add("| Cue | Time from scene head (s) | Peak (dBFS) | RMS (dBFS) |")
    add("|---|---:|---:|---:|")
    for n,name in ((13,'Deck valve'),(159,'Fin B'),(212,'Lagoon dip'),(281,'Before the roof'),
                   (282,'Level with the roof'),(283,'Above the roof')):
        y=frame(n)
        add(f"| C{n} · {name} | {(n-1)/FPS:.6f} | {dbfs(peak(y)):.2f} | {dbfs(rms(y)):.2f} |")
    add("")
    add("### Levels by second")
    add("")
    add("The peak is the largest absolute sample in either channel. RMS uses both channels equally. "
        "The last row covers the remaining 625 ms.")
    add("")
    add("| Interval (s) | Peak (dBFS) | RMS (dBFS) | L/R correlation |")
    add("|---:|---:|---:|---:|")
    for a in range(0,N,RATE):
        b = min(a+RATE,N)
        y = x[a:b]
        add(f"| {sec(a):g}–{sec(b):g} | {dbfs(peak(y)):.2f} | {dbfs(rms(y)):.2f} | {correlation(y):.3f} |")
    add("")
    add("### Level and energy across the edit")
    add("")
    add("Percentages use a Fourier transform of each complete interval. Energy is summed across channels. "
        "The middle band includes both endpoints.")
    add("")
    add("| Interval | Peak (dBFS) | RMS (dBFS) | L/R correlation | Below 200 Hz | 200 Hz–2 kHz | Above 2 kHz |")
    add("|---|---:|---:|---:|---:|---:|---:|")
    limits = list(zip(CUTS,CUTS[1:]))
    for name,(a,b) in zip(['Whole','S1','S2','S3','S4','S5'], [(0,N)]+limits):
        y = x[a:b]
        bands = ' | '.join(f'{value:.3f}%' for value in shares(y))
        add(f"| {name} | {dbfs(peak(y)):.2f} | {dbfs(rms(y)):.2f} | {correlation(y):.3f} | {bands} |")
    add("")
    add("### Layer RMS in dBFS")
    add("")
    add("Each layer includes the final gain and the portion of each crossfade inside the shot. "
        "Very low values in the next column can be the last few milliseconds of the previous view. "
        "A dash means the layer is absent. Dither is applied once after summing.")
    add("")
    add("| Layer | S1 | S2 | S3 | S4 | S5 |")
    add("|---|---:|---:|---:|---:|---:|")
    levels = {}
    for name,y in stems.items():
        values = np.array([dbfs(rms(y[a:b])) for a,b in limits])
        levels[name]=values
        row = " | ".join(f"{value:.1f}" if np.isfinite(value) else '—' for value in values)
        add(f"| {name} | {row} |")
    top = np.max(list(levels.values()),axis=0)
    delta = top-levels['Cape wind']
    assert np.all((20. <= delta) & (delta <= 30.))
    add("")
    add(f"The continuous Cape wind sits {delta.min():.1f}–{delta.max():.1f} dB below the strongest layer in each view.")
    add("")
    add("### Cut continuity")
    add("")
    add(f"Each equal-power crossfade spans {2*HALF:,} sample frames ({2000*HALF/RATE:g} ms), "
        "centred on the cut. The search covers 100 ms on either side of the cut. "
        "L and R give the largest absolute change between adjacent samples as a fraction of full scale. "
        "The last column measures just the pair straddling the cut, taking the larger channel.")
    add("")
    add("| Cut | Time (s) | L maximum | R maximum | Largest change (PCM steps) | Offset (ms) | At cut |")
    add("|---|---:|---:|---:|---:|---:|---:|")
    for j,cut in enumerate(CUTS[1:-1],1):
        change=np.abs(np.diff(x[cut-4800:cut+4801],axis=0))
        left,right=change.max(axis=0)
        index=change.argmax()//2
        at=peak(x[cut]-x[cut-1])
        add(f"| S{j} → S{j+1} | {sec(cut):.6f} | {left:.6f} | {right:.6f} "
            f"| {int(change.max()*32768):,} | {(index+1-4800)/48:+.3f} | {at:.6f} |")
    add("")
    add("The figures in this appendix use the exported PCM except the individual layer levels. "
        "I checked the balance numerically without audio playback. The score is separate.")
    add("")
    path = OUT/'SOUNDNOTES.md'
    front = path.read_text().partition(header)[0] if path.exists() else ''
    tmp = path.with_suffix('.md.tmp')
    tmp.write_text(front.rstrip()+'\n\n'+'\n'.join(notes))
    os.replace(tmp,path)


def main():
    stems = render()
    x = write(master(stems))
    report(x, stems)
    print('Frames', len(x), 'dBFS peak/RMS',20*np.log10([abs(x).max(), rms(x)]),
          'corr',np.corrcoef(x.T)[0,1])


if __name__ == "__main__":
    main()
