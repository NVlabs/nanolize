"""One more portion. All sounds and propagation generated here, at final rate.
Run ./run_all.sh sound from the repository root.
"""
from pathlib import Path
import wave
import numpy as np

ROOT = Path(__file__).resolve().parent
RATE = 48000
N = 15 * RATE
T = np.arange(N) / RATE
TAU = 2 * np.pi
M = 750000  # room for tails before Fourier convolution wraps
F = np.fft.rfftfreq(M, 1 / RATE)
LAYERS = {}


def amp(db):
    return 10 ** (np.asarray(db) * .05)


def rms(x):
    return np.sqrt(np.mean(x * x))


def unit(x):
    return x / rms(x)


def ease(x):
    x = np.clip(x, 0., 1.)
    return x * x * (3 - 2 * x)


def arc(*points, times=T):
    x, y = np.asarray(points).T
    i = np.clip(np.searchsorted(x, times) - 1, 0, len(x) - 2)
    return y[i] + (y[i+1] - y[i]) * ease((times - x[i]) / (x[i+1] - x[i]))


def drift(rng, spacing, times=T):
    # Independent irregularly spaced knots, joined at zero slope.
    knots = np.cumsum(rng.uniform(.54, 1.46, int(times[-1]*2/spacing) + 12) * spacing) - 3 * spacing
    vals = rng.uniform(-1, 1, len(knots))
    i = np.clip(np.searchsorted(knots, times)-1, 0, len(knots)-2)
    return vals[i] + (vals[i+1]-vals[i])*ease((times-knots[i])/(knots[i+1]-knots[i]))


def noise(rng, shape, n=N):
    # shape gives spectral density in dB at log-spaced control points.
    size = M if n == N else n + 512
    f = F if size == M else np.fft.rfftfreq(size, 1/RATE)
    hz, level = np.asarray(shape).T
    envelope = amp(np.interp(np.log2(1+f), np.log2(1+hz), level))
    z = rng.standard_normal(len(f)) + 1j*rng.standard_normal(len(f))
    z[0] = 0
    return unit(np.fft.irfft(z * envelope, n=size)[:n])


def diffuse(rng, shape, common):
    mono = noise(rng, shape)
    return np.column_stack([np.sqrt(common)*mono + np.sqrt(1-common)*noise(rng, shape)
                            for _ in range(2)])


def passband(f, high, low=35, order=2):
    return 1 / np.sqrt((1 + (f/high)**(2*order)) * (1 + (low/(f+.001))**4))


# Complete stereo perspectives overlap for 48 ms across each edit.
def views():
    h = round(.024*RATE)
    for i in range(3):
        start = 5*i*RATE
        end = start + 5*RATE
        s = slice(max(0, start-h), min(N, end+h))
        a = np.arange(s.start, s.stop)
        edit = 1.
        if i:
            edit = ease((a-start+h)/(2*h))
        if i < 2:
            edit = edit*ease((end+h-a)/(2*h))
        yield i, s, ease((a-start)/(5*RATE)), edit


def spread(x, gains, cuts, pans=(0,0,0)):
    # Preserve the pressure of the bed while closing the top end indoors.
    y = np.zeros((N,2))
    spec = np.fft.rfft(x, M, axis=0)
    for i, s, u, edit in views():
        a = np.fft.irfft(spec * passband(F, cuts[i])[:,None], M, axis=0)[:N]
        y[s] += unit(a[s]) * np.sqrt([1-pans[i], 1+pans[i]]) * (amp(gains[i])*edit)[:,None]
    return y


def room(rng, source):
    # Approximated early reflections in the 3.6 x 5.2 m kitchen, then a
    # scattering tail from the benches, tiles and plaster. No repeated delay.
    n = int(.38 * RATE)
    t = np.arange(n) / RATE
    impulse = np.zeros((n,2))
    for k in range(13):
        distance = rng.uniform(.95,2.4) + .68*k
        pan = rng.uniform(-.95,.95)
        for ch, side in enumerate((-1,1)):
            delay = (distance - .085*side*pan)/343
            impulse[round(delay*RATE),ch] += (1 + side*pan*.39) / distance
    scatter = ease((t-.012)/.028) * np.exp(-6.91*np.maximum(t-.027,0)/.36)
    impulse += .022*rng.standard_normal((n,2))*scatter[:,None]
    filt = passband(F,2750,97,1)
    return unit(np.column_stack([np.fft.irfft(source*np.fft.rfft(h,M)*filt, M)[:N]
                                 for h in impulse.T]))


def glide(pair, u):
    if np.ndim(pair) == 0:
        return pair
    return pair[0] + u*(pair[1]-pair[0])


def place(label, signal, seed, angles, levels, cutoff, bounce, transient=False):
    """Three listening positions for one uninterrupted, localised performance.
    Controls are per shot, with optional start/end pairs. Negative pan is left.
    Levels in dB reference the dry RMS or, for transients, the dry peak.
    """
    rng = np.random.default_rng(seed)
    signal = signal / (np.max(abs(signal)) if transient else rms(signal))
    spec = np.fft.rfft(signal, M)
    reflections = room(rng, spec)*rms(signal)
    y = np.zeros((N,2))
    for i, s, u, edit in views():
        if levels[i] is None:
            continue
        pan = glide(angles[i], u)
        g = amp(glide(levels[i], u))*edit
        dry = np.fft.irfft(spec*passband(F,cutoff[i],44), M)[:N]
        # Continuous interaural timing and level changes during the glide.
        # Crossfade separate listening positions instead of slewing across a cut.
        ix = np.arange(s.start, s.stop)
        for ch, side in enumerate((-1,1)):
            j = np.maximum(0., ix - 13*(1 - side*pan))
            a = j.astype(int)
            direct = dry[a] + (dry[a+1]-dry[a])*(j-a)
            y[s,ch] = g*(np.sqrt(1+side*pan)*direct + bounce[i]*reflections[s,ch])
    # Remove FFT residue before isolated events, allowing 5 ms of filter lead.
    if transient:
        first = np.flatnonzero(signal)[0]
        y[:max(0,first-RATE//200)] = 0.
    LAYERS[label] = y


def timespan(dur):
    return np.arange(round(RATE*dur)) / RATE


def send(out, time, event):
    start = round(time*RATE)
    l = max(start, 0)
    r = min(start + len(event), len(out))
    if r > l:
        out[l:r] += event[l-start:r-start]


def arrivals(rng, rate, irregular=.65):
    # Renewal process with a minimum recovery time and a long tail.
    sec = -1.
    while sec < N/RATE:
        sec += ((1-irregular) + irregular*rng.exponential())/rate
        yield sec


def tick(rng, mode, time, attack, life, soften=1):
    # A set of damped, inharmonic modes driven by the same small contact.
    body = np.zeros_like(time)
    for hz, gain, decay in mode:
        body += gain*np.sin(TAU*hz*rng.uniform(.988,1.012)*time)*np.exp(-time/(life*decay))
    grit = rng.standard_normal(len(time))
    for i in range(soften):
        grit[1:] = (grit[1:] + grit[:-1])*.5
    body += .57*grit*np.exp(-time/(.27*life))
    return body*ease(time/attack)*ease((time[-1]-time)/(life*.5))


def air():
    rng = np.random.default_rng(6130)
    wall = diffuse(rng, [(0,-70),(36,-18),(90,0),(170,-3),(290,-4),
                         (600,-14),(1700,-21),(4200,-30),(11000,-60)], .47)
    wall *= amp(1.6*drift(rng,.82)+.85*drift(rng,.23))[:,None]
    LAYERS['Room air'] = spread(wall, [-50,-52,-54], [3500,2100,3800])


def drizzle():
    rng = np.random.default_rng(1191)
    # Distant porous wash and a more granular close splash band.
    street = diffuse(rng, [(12,-60),(70,-17),(195,-5),(415,0),(660,-3),
                            (1190,-7),(2100,-7),(3400,-12),(5700,-17),
                            (8400,-23),(12200,-38),(19000,-58)], .30)
    spray = diffuse(rng, [(40,-80),(360,-35),(1340,-9),(2900,0),(4600,-3),
                           (8700,-8),(14400,-23),(22000,-60)], .11)
    street *= amp(1.7*drift(rng,1.0)+1.25*drift(rng,.34)+.5*drift(rng,.08))[:,None]
    for ch in (0,1):
        spray[:,ch] *= amp(2*drift(rng,.4)+3*drift(rng,.058)+2*drift(rng,.014))
    # Resolve individual impacts on a small patch of shallow water under
    # the hood line. The guide gives 36 impacts/s per square metre.
    ripples = np.zeros((N,2))
    for t in arrivals(rng,36*2.8,.996):
        hit = plip(rng,rng.uniform(1280,3640),rng.uniform(.0021,.0051),
                   rng.uniform(.09,.32),1.65)
        pan = rng.uniform(-.93,.93)
        weight = amp(rng.uniform(-3,3))*rng.choice([-1.,1.])
        for ch,side in enumerate((-1,1)):
            send(ripples[:,ch], t-side*pan*.00025, weight*np.sqrt(1+side*pan)*hit)
    rain = street + .17*spray + .31*unit(ripples)
    LAYERS['Rain on paving'] = spread(rain, [-35,-29,-35],
                                      [3400,7500,2450], [0,-.06,.39])


def tuning():
    # The match is phase-locked to the outgoing scene for exactly 12 frames.
    rng = np.random.default_rng(880)
    wobble = (2.7 * drift(rng,.24) + .54 * drift(rng,.027)) * ease((T-.5)/.4)
    phase = TAU*(880*T + np.cumsum(wobble)/RATE)
    level = arc((0,1),(.50,1),(.85,.69),(1.36,.19),(1.75,.22),(2.64,0),
                (11.2,0),(11.95,.23),(12.28,.17),(13.24,.83),
                (13.55,.78),(14.11,.46),(14.94,0))
    pan = -.37*ease((T-.5)/.7)
    LAYERS['Dial whistle'] = (amp(-32)*level*np.sin(phase))[:,None] * np.sqrt(np.column_stack([1-pan,1+pan]))


def receiver():
    rng = np.random.default_rng(310)
    # Small speaker resonances, limited treble and AGC breathing in the
    # gaps of an AM signal. Occasional small crackles from a weak station.
    cone = [(0,-60),(165,-40),(250,-10),(360,0),(425,-6),(610,-2),(760,-8),
            (1220,-5),(1560,-8),(2000,-5),(2380,-11),(3280,-12),
            (3750,-19),(4650,-35),(6400,-51),(13000,-80)]
    fizz = noise(rng,cone)
    sparks = np.zeros(N)
    for t in arrivals(rng,5.3,.97):
        level = amp(rng.uniform(-3,3))
        for dt in np.r_[0, rng.exponential(.007,rng.integers(0,5))]:
            v = timespan(.019)
            pop = tick(rng, [(640,.63,.69),(1850,.8,.85),(2590,.4,1)],v,.00036,.0026,6)
            send(sparks,t+dt,level*pop)
    static = np.fft.irfft(np.fft.rfft(sparks,M)*passband(F,3550,230),M)[:N]
    breathe = arc((0,-1.5),(.72,-2),(2.1,1.3),(3.9,-.8),(6,-.6),
                  (8.2,-1),(9.12,1.9),(10.3,0),(11.5,1.1),(13.5,-2),(15,-2.6))
    x = (fizz+2.5*static)*amp(breathe+1.8*drift(rng,.56)+.73*drift(rng,.04))
    x = np.tanh(.23*x)
    place('Receiver hiss',x,311, [(-.66,-.79),(.57,.13),-.60],
          [(-33,-36),(-41,-34),(-31.5,-34)], [4750,2650,5200],[.24,.53,.21])


def tube():
    rng = np.random.default_rng(319)
    mains = TAU*np.cumsum(49.97+.044*drift(rng,1.6))/RATE
    # A gently beating ballast and a trace of current at each re-strike.
    body = (.31*np.sin(mains)+np.sin(2*mains+.34)+.48*np.sin(4*mains+1.4)
            +.22*np.sin(6*mains+2.1)+.11*np.sin(8*mains)+.057*np.sin(12*mains))
    body += .21*np.sin(2*mains+TAU*.34*T) + .10*np.sin(4*mains-TAU*.49*T)
    field = noise(rng, [(90,-70),(370,-14),(1180,-4),(2240,0),(5700,-7),(13000,-38)])
    body += .15*field*(.26+np.cos(mains+.52)**16)*amp(3*drift(rng,.19))
    place('Tube and ballast',body*amp(1.25*drift(rng,1.35)),320,[-.55,(.45,.09),-.14],
          [(-41,-39),-50,-40], [4400,1500,5200],[.37,.65,.26])


def passing():
    rng = np.random.default_rng(31986)
    # Small delivery bike on a side road. Delay of a moving source, changes
    # in engine load and the wet hiss at the tyres all share the same pass.
    d = np.hypot(27.5, 9.2*(T-5.68))
    retarded = T - d/343
    rpm = arc((0,3420),(2.9,4090),(3.91,4170),(4.37,3230),(5.5,3460),
              (7.1,4020),(8.8,4240),(11.1,3720),(15,3910))
    hz = (rpm/60 + .72*drift(rng,.39) + .50*drift(rng,.053))
    phase = TAU*np.cumsum(hz)/RATE
    phi = np.interp(retarded,T,phase) + TAU*hz[0]*np.minimum(0.,retarded)
    motor = np.zeros(N)
    for h, weight in enumerate([.7,1,.54,.44,.26,.16,.11,.055,.04],1):
        motor += weight*amp(1.5*drift(rng,.45))*np.sin(h*phi+rng.uniform(0,TAU))
    motor *= amp(1.4*drift(rng,.08) + arc((0,0),(3.84,0),(4.2,-5),(4.67,0),(8,0),(11,-1)))
    tyre = noise(rng,[(0,-60),(84,-10),(151,0),(280,-1),(510,-7),(1120,-14),
                       (2100,-17),(4500,-31),(8400,-57)])
    passing = motor + 1.55*tyre*amp(1.5*drift(rng,.29))
    passing *= arc((0,.25),(1.5,.64),(4.3,1),(6.6,1),(8.34,.60),(10.56,.1),(11.9,0)) * 27.5/d
    place('Distant engine',passing,462, [(-.54,-.1),(.11,-.55),.56],
          [-38,-36,-43], [880,1600,690],[.58,.37,.65])


def plip(rng, hz, life, rise, grit=.6):
    # A short pressure transient followed by an entrained air bubble.
    # Integrate an asymptotic rise in resonance as the bubble pinches off.
    t = timespan(6*life)
    u = t/life
    phase = TAU*hz*life*(u + rise*(u + np.expm1(-u)))
    body = np.sin(phase) + .23*np.sin(1.83*phase+.3)*np.exp(-u)
    tap = rng.standard_normal(len(t))
    width = max(2, int(.24*RATE/hz))
    tap = np.convolve(tap, np.ones(width)/np.sqrt(width), 'same')
    tap -= np.convolve(tap,np.ones(4*width)/(4*width),'same')
    return ((body + grit*tap) * np.exp(-u) * ease(u/.16)*ease(6-u))


def bubble_stream(rng, rate, low, high, size, satellites):
    z = np.zeros(N)
    for t in arrivals(rng, rate, .92):
        hz = np.exp(rng.uniform(np.log(low),np.log(high)))
        life = size*rng.uniform(.80,1.24)/hz
        level = amp(rng.uniform(-3,3))
        send(z,t,level*plip(rng,hz,life,rng.uniform(.10,.40),.83))
        for k in range(rng.integers(satellites+1)):
            ratio = rng.uniform(1.12,2.67)
            send(z,t+rng.exponential(life*1.8),
                 level*.54*plip(rng,hz*ratio,life/ratio,rng.uniform(.13,.37),1.1))
    return unit(z)


def pots():
    rng = np.random.default_rng(945)
    # Two depths of bubbling, a moving convection bed and a ticking rim.
    convection = noise(rng,[(10,-70),(70,-17),(134,-4),(175,0),(200,-3),
                            (310,-5),(410,-4),(612,-10),(866,-15),
                            (1520,-19),(3100,-30),(6700,-56)])
    fizz = noise(rng,[(10,-60),(270,-18),(716,-5),(1380,0),(2700,-6),
                      (4800,-9),(7600,-14),(15400,-45)])
    big = bubble_stream(rng,5.4,236,604,3.1,4)
    lip = bubble_stream(rng,35,710,2420,3.8,3)
    lift = arc((0,-2),(1.19,-1),(2.24,1.5),(3.13,-1.5),(4.06,1.6),(4.75,-.6),
               (5.55,2.1),(6.1,1.6),(6.95,-1.5),(7.97,0),(9.2,-1.8),
               (10.93,.7),(12.83,-1),(14.17,.56),(15,-1.9))
    heat = amp(lift+1.4*drift(rng,.19)+.83*drift(rng,.052))
    base = convection*amp(1.8*drift(rng,.27))
    base += .31*fizz*amp(1.75*drift(rng,.08)+1.3*drift(rng,.025))
    # Limit individual big bubbles gently before adding the quieter bed.
    soup = .89*base + 3.0*np.tanh(.25*big) + 2.65*np.tanh(.3*lip)
    place('Open stock',soup*heat,945,[(.37,.54),(-.32,-.74),.46],
          [(-30.3,-27),(-27.25,-34),-37.5], [4950,6250,2600],[.35,.25,.50])

    clear = noise(rng, [(10,-65),(190,-24),(490,-1),(675,-3),(1250,0),
                        (1670,-7),(2670,-8),(5700,-12),(12000,-32),(18000,-53)])
    clear *= amp(2.25*drift(rng,.48)+1.4*drift(rng,.093)+1.2*drift(rng,.034))
    clear += 2.85*np.tanh(.18*bubble_stream(rng,13,975,2860,3.6,2))
    place('Blanching water',clear,946,[(-.26,-.37),(.63,.24),.72],
          [(-40,-37),(-34.5,-37),-43], [3200,6100,3400],[.42,.13,.38])


def steam():
    rng = np.random.default_rng(1978)
    pressure = arc((0,-4),(.71,-6),(1.49,0),(2.55,-4),(4.3,-6),(5.71,-5),
                   (6.16,-1),(6.61,3.5),(6.9,1.3),(7.18,2.4),(7.84,-4),
                   (9,-2),(11.14,-3.5),(11.9,0),(13,-4),(15,-5))
    seam = noise(rng, [(0,-80),(410,-42),(1470,-13),(2200,-3),(2500,0),
                       (2840,-5),(3750,-3),(6250,-4),(9800,-11),(15600,-32),(20500,-60)])
    seam *= amp(pressure + 1.23*drift(rng,.14)+1.5*drift(rng,.037))
    place('Bamboo seam',seam,1979,[(.56,.69),(-.29,-.66),.16],
          [-43,-38,-47], [5200,6200,3500],[.34,.31,.45])


def fire():
    rng = np.random.default_rng(816)
    hearth = noise(rng,[(8,-70),(60,-16),(103,-3),(128,0),(218,-3),
                         (380,-10),(620,-13),(1510,-22),(2900,-33),(6100,-49)])
    glow = amp(2.8*drift(rng,.72)+1.7*drift(rng,.31)+1.4*drift(rng,.083))
    angles = [(.40,.56),(-.37,-.72),.43]
    place('Coal draught',hearth*glow,817,angles,
          [(-38,-34),(-36,-40),-43], [3400,3600,2100],[.41,.38,.57])
    snaps = np.zeros(N)
    for s in arrivals(rng,2.25,.82):
        for dt in np.r_[0.,rng.exponential(.063,rng.integers(0,5))]:
            hz = rng.uniform(860,2430)
            life = rng.uniform(.0022,.0062)
            t = timespan(life*7)
            modes = [(hz,.62,.69),(hz*1.63,.45,.6),(hz*2.32,.25,.56),(413,.27,1)]
            flake = tick(rng,modes,t,.00023,life,1)
            send(snaps,s+dt,amp(rng.uniform(-3,3))*(.58 if dt else 1)*flake)
    place('Coal ticks',snaps*glow,818,angles,
          [(-17,-11.5),(-16,-23),-25], [6250,5700,3400],[.25,.28,.44],True)


def hood():
    # Separate east and west little watersheds under the same hood. Most
    # raindrops disappear in the wash, only the larger ones ping the sheet.
    for east in (0,1):
        rng = np.random.default_rng(3149+east)
        tin = np.zeros(N)
        runoff = np.zeros(N)
        for sec in arrivals(rng,17,.98):
            scale = rng.uniform(.68,1.52)
            modes = [(297*scale,.38,.82),(558*scale,.56,1),
                     (970*scale,.41,.72),(1660*scale,.29,.68),(3205*scale,.14,.46)]
            impact = tick(rng,modes,timespan(.079),.00046,rng.uniform(.008,.014),2)
            send(tin,sec,amp(rng.uniform(-3,3))*impact)
        # Water building up and breaking loose from the lip, in small runs.
        for sec in arrivals(rng,1.18,.66):
            start = sec
            for k in range(rng.integers(1,6)):
                hz = rng.uniform(873,2270)
                dur = rng.uniform(.004,.009)
                wet = plip(rng,hz,dur,.54,1.45)
                spray = plip(rng,rng.uniform(2750,4400),.0027,.35,1.8)
                splat = amp(rng.uniform(-3,3))
                send(runoff,start,splat*wet)
                send(runoff,start+.004,splat*.6*spray)
                if east:
                    # The grate by the east stream responds below the splash.
                    rattle = tick(rng,[(465,.5,.97),(924,.48,.85),(2370,.39,.52)],
                                  timespan(.088),.0008,.014,3)
                    send(runoff,start-.001,splat*.68*rattle)
                start += rng.uniform(.059,.197)
        traffic = amp(1.3*drift(rng,.91) + .94*drift(rng,.21))
        bank = 'East' if east else 'West'
        angles = [(-.32,-.45),(.68,.51),.74] if east else [(.23,.31),(-.54,-.72),.37]
        place(bank+' tin',tin*traffic,411+east,angles,
              [-23,-18,-29], [3140,10230,3100],[.50,.17,.38],True)
        place(bank+' eave drops',runoff*traffic,431+east,angles,
              [-19,-15,-28], [3020,8310,2350],[.48,.21,.47],True)


def sign():
    rng = np.random.default_rng(294)
    strain = np.zeros(N)
    # A fraction of a turn on a rusty hook. Stick/slip clusters come and go
    # at the ends of a 3.8 s swing with different forces on the two hooks.
    for i in range(8):
        start = 1.045 + i*1.9 + rng.uniform(-.055,.055)
        length = rng.uniform(.12,.31)
        modes = [(381,.45,1),(821,.65,.84),(1640,.36,.75),(2370,.21,.65)]
        dt = 0
        while dt < length:
            force = np.sin(np.pi*dt/length)**.8
            tooth = tick(rng,modes,timespan(.035),.00064,.0053,4)
            send(strain,start+dt,tooth*amp(rng.uniform(-3,3)) * force * (.59 if i%2 else 1))
            dt += rng.uniform(.004,.017)*(1.52-force)
    place('Sign wire',strain,295,[.53,-.73,.32],
          [-26,-25,-37],[3110,4850,1890],[.47,.26,.53],True)


def ladle():
    rng = np.random.default_rng(396)
    drips = np.zeros(N)
    # The lip lets go, then the drop lands on a shallow, already wet surface.
    # Keep a little inharmonic ring under the much quicker liquid part.
    for impact, strength in [(1.785,.69),(4.122,.63),(6.143,.58),(7.386,1.0),
                             (8.715,.79),(11.314,.66),(14.133,.54)]:
        hz = rng.uniform(905,1280)
        send(drips,impact-.225,strength*.083*plip(rng,1760,.0026,.32,.42))
        send(drips,impact,strength*plip(rng,hz,.0085,.51,.81))
        send(drips,impact+.012,strength*.48*plip(rng,hz*1.77,.0053,.32,.86))
        modes = [(552,.45,.8),(1440,.65,1),(2072,.37,.67),(3860,.21,.51)]
        metal = tick(rng,modes,timespan(.28),.00073,.042,3)
        send(drips,impact+.0008,strength*.62*metal)
    place('Ladle drips',drips,397,[(.41,.57),(-.21,-.54),.29],
          [-25,-12,-31], [4130,8560,2670],[.36,.23,.47],True)


def scuff(rng, duration, contour, rise, grain):
    # Sliding contact. A noisy fibre band breaks up into shorter scratches.
    t = timespan(duration)
    motion = noise(rng,contour,len(t))
    ripples = (grain*drift(rng,.009,t) + .67*grain*drift(rng,.029,t))
    env = np.minimum(1, t/(duration*rise)) * np.minimum(1,(t[-1]-t)/(duration*(1-rise)))
    return motion*ease(env)*amp(ripples)


def draught():
    rng = np.random.default_rng(1934)
    gust = arc((0,-5),(1.39,-6),(2.88,1.1),(3.77,-1),(4.52,-6),
               (6.8,-6),(8,0),(8.94,1.8),(9.65,-1),(10.57,1.1),(11.27,-.6),
               (12.5,-5),(13.17,-2),(13.8,-2.6),(15,-6))
    current = noise(rng,[(20,-55),(72,-16),(174,0),(357,-4),(615,-7),
                         (843,-7),(1530,-15),(2600,-26),(4600,-44)])
    place('Air over elm',current*amp(gust+1.9*drift(rng,.27)+.84*drift(rng,.066)),510,
          [(-.45,-.67),.19,.07], [-42,-48,-39], [3300,1500,5400],[.32,.51,.18])
    paper = np.zeros(N)
    page = [(55,-60),(163,-14),(308,0),(550,-4),(806,-9),(1240,-8),
            (2770,-10),(4800,-12),(8750,-16),(15300,-36),(21800,-75)]
    for start,force in [(2.94,.61),(3.25,.42),(8.16,.45),(8.878,.8),
                        (9.218,1.),(9.452,.65),(10.636,.34),(12.97,.24)]:
        length = rng.uniform(.147,.269)
        send(paper,start,force*scuff(rng,length,page,.44,4.5))
        # Page falls back onto the date block.
        tap = tick(rng,[(286,.83,.92),(510,.41,.49),(782,.24,.41)],
                   timespan(.078),.0019,.013,4)
        send(paper,start+length*.88,force*2.6*tap)
        send(paper,start+length*.84,force*1.16*scuff(rng,.089,page,.12,3.5))
    place('Calendar leaf',paper,511,[-.64,(.49,.16),-.53],
          [-23,-18,-27],[7150,4950,6600],[.27,.38,.27],True)
    cane = np.zeros(N)
    for sec in arrivals(rng,2.15,.84):
        for dt in rng.exponential(.078,rng.integers(2,9)):
            hz = rng.uniform(517,1090)
            r = tick(rng,[(hz,.75,.94),(2.27*hz,.51,.69),(3.11*hz,.26,.59)],
                     timespan(.063),.00082,rng.uniform(.005,.012),4)
            send(cane,sec+dt,amp(rng.uniform(-3,3))*r)
    place('Reed curtain',cane*amp(2.2*gust),512,[(.24,.16),(.26,-.19),-.56],
          [-25,-22,-31], [4460,3100,3520],[.48,.58,.5],True)


def board():
    rng = np.random.default_rng(690)
    wrapper = np.zeros(N)
    flour = [(50,-65),(170,-22),(411,-2),(553,0),(910,-5),(1820,-7),
             (2980,-6),(4900,-9),(8400,-15),(12200,-24),(18500,-53)]
    # Slight adhesion at the beginning. A soft landing against floured wood.
    for start,dur,force in [(10.657,.39,.73),(11.214,.36,1.),(11.565,.135,.65),
                            (12.953,.22,.44),(13.463,.31,.48)]:
        send(wrapper,start,force*scuff(rng,dur,flour,.31,4.6))
        for j in range(12):
            dt = rng.uniform(.12,.65)*dur
            slide = scuff(rng,rng.uniform(.013,.039),flour,.21,3.)
            send(wrapper,start+dt,slide*force*.66*amp(rng.uniform(-3,3)))
    tap = tick(rng,[(265,1,1),(376,.76,.88),(831,.35,.74)],
               timespan(.092),.0027,.013,6)
    send(wrapper,11.657,2.35*tap)
    send(wrapper,13.693,1.18*tap)
    place('Wrapper tip',wrapper,691,[0,0,(-.18,.02)],
          [None,None,-21], [0,0,11500],[0,0,.085],True)

    bead = np.zeros(N)
    film = [(60,-70),(350,-23),(780,-3),(1280,0),(1860,-5),
            (3280,-6),(5980,-12),(10000,-20),(17600,-46)]
    send(bead,11.92,.068*scuff(rng,.416,film,.81,3.))
    for offset,hz,amount in [(0,3186,.21),(.049,2820,.19),(.137,2321,.3),
                             (.225,2011,.35),(.317,1420,1.),(.332,2312,.54)]:
        send(bead,11.984+offset,amount*plip(rng,hz,.0051,.39,.53))
    # Glazed bowl has only a trace of upper ring. The bead stays on the china.
    resonance = tick(rng,[(1890,.44,1),(3290,.21,.61),(4680,.17,.46)],
                     timespan(.25),.00091,.032,5)
    send(bead,12.302,.28*resonance)
    place('Rinse bead',bead,692,[0,0,.53],[None,None,-16.5],
          [0,0,10600],[0,0,.09],True)


def make_mix():
    air()
    drizzle()
    receiver()
    tube()
    passing()
    pots()
    steam()
    fire()
    hood()
    sign()
    ladle()
    draught()
    board()
    tuning()


def master():
    # Keep the reference tuning level absolute. One fixed trim for other faders.
    carried = LAYERS['Dial whistle']
    gain = (ease(T/.4) * ease(((N-1)/RATE - T)/.6))[:,None]
    mix = sum(v for k,v in LAYERS.items() if k != 'Dial whistle')
    trim = min(1., (amp(-4.1)-np.max(abs(carried)))/np.max(abs(mix*gain)))
    for layer in LAYERS.values():
        layer *= gain
        if layer is not carried:
            layer *= trim
    # Check the show-to-show match including the head fade.
    match = carried[:RATE//2]
    reference = amp(-32)*np.sin(TAU*880*T[:RATE//2])*gain[:RATE//2,0]
    assert np.max(np.abs(match-reference[:,None])) < 1e-10
    stereo = sum(LAYERS.values())
    rng = np.random.default_rng(486)
    pcm = np.rint(stereo * 32768 + rng.random(stereo.shape) - rng.random(stereo.shape))
    pcm[[0,-1]] = 0
    assert np.isfinite(pcm).all() and np.max(abs(pcm)) < amp(-3)*32768
    return pcm.astype('<i2')


def write_wave(pcm):
    temp = ROOT / '.ambience.tmp'
    with wave.open(str(temp), 'wb') as w:
        w.setparams((2, 2, RATE, N, 'NONE', 'not compressed'))
        w.writeframes(pcm.tobytes())
    with wave.open(str(temp), 'rb') as w:
        assert w.getparams()[:4] == (2, 2, RATE, N)
        check = np.frombuffer(w.readframes(N), dtype='<i2').reshape((N,2))
        assert np.array_equal(check, pcm)
    temp.replace(ROOT / 'ambience.wav')
    return check / 32768.


def db(v):
    return f'{20*np.log10(v):.2f}' if v > 0 else '—'


def bands(x):
    spectra = abs(np.fft.rfft(x, axis=0))**2
    spectra[[0,-1],:] *= .5
    p = spectra.sum(axis=1)
    hz = np.fft.rfftfreq(len(x), d=1/RATE)
    lo = p[hz < 200].sum()
    hi = p[hz > 2000].sum()
    return 100*np.array([lo,p.sum()-lo-hi,hi])/p.sum()


def report(x):
    path = ROOT / 'SOUNDNOTES.md'
    marker = '## PCM measurements'
    before = path.read_text().split(marker)[0].rstrip() if path.exists() else '# One more portion'
    shots = np.split(x,3)
    corr = np.corrcoef(x.T)[0,1]
    assert -.2 < corr < .9
    out = [before,'',marker,'',
           f'Checked the written samples of `ambience.wav`. {len(x)/RATE:.3f} s at 48,000 Hz, '
           f'{len(x):,} stereo frames ({x.size:,} signed 16-bit samples, interleaved L/R).',
           '',
           f'Overall peak **{db(np.max(abs(x)))} dBFS**, RMS **{db(rms(x))} dBFS**, '
           f'left/right correlation **{corr:.4f}**. The mono average measures '
           f'{db(rms(x.mean(axis=1)))} dBFS RMS.',
           '',
           'Peak takes the larger absolute sample in either channel. RMS averages the squares '
           'of both channels. All levels use 32,768 as full scale.','','| Seconds | Peak dBFS | RMS dBFS |',
           '| --- | ---: | ---: |']
    for i,seg in enumerate(np.split(x,15)):
        out.append(f'| {i}–{i+1} | {db(np.max(abs(seg)))} | {db(rms(seg))} |')
    out.extend(['','### Energy and stereo width','',
                'One-sided Fourier energy of both channels summed over each interval, '
                'with the 200 Hz and 2 kHz bins included in the middle band.','',
                '| Interval | Below 200 Hz | 200 Hz to 2 kHz | Above 2 kHz | L/R correlation |',
                '| --- | ---: | ---: | ---: | ---: |'])
    for tag,seg in zip(['All','S1','S2','S3'],[x]+shots):
        a,b,c = bands(seg)
        out.append(f'| {tag} | {a:.2f}% | {b:.2f}% | {c:.2f}% | {np.corrcoef(seg.T)[0,1]:.4f} |')
    out.extend(['','### Edit checks','',
                'For each cut the search covers 100 ms before and 100 ms after. '
                'The last column isolates the exact frame boundary.','','| Cut | Largest adjacent step | Fraction of scale | Location | Step at cut |',
                '| --- | ---: | ---: | --- | ---: |'])
    for sec in (5,10):
        i = sec*RATE
        j = RATE//10
        delta = abs(np.diff(x[i-j:i+j+1],axis=0))
        loc,ch = np.unravel_index(delta.argmax(),delta.shape)
        peak = delta.max()
        out.append(f'| {sec} s | {round(32768*peak):,} counts | {peak:.6f} | '
                   f'{(loc+1-j)*1000/RATE:+.3f} ms, {"LR"[ch]} | {round(32768*delta[j-1].max()):,} counts |')
    out.extend(['','### Layer RMS in dBFS','',
                'Measured after panning, filtering, reflections, camera transitions and end fades, '
                'before summing and 16-bit dither. A dash means the layer has no sound in that shot. '
                'Brief events include the intervening gaps in their five-second average.','',
                '| Layer | S1 | S2 | S3 |','| --- | ---: | ---: | ---: |'])
    for name,sound in LAYERS.items():
        out.append('| '+name+' | '+' | '.join(db(rms(seg)) for seg in np.split(sound,3))+' |')
    out.extend(['','### Perspective check','',
                'The table gives right channel RMS minus left channel RMS in dB. '
                'Positive values place the sound to the right.','',
                '| Source | S1 | S2 | S3 |','| --- | ---: | ---: | ---: |'])
    for key in ('Receiver hiss','Open stock','Blanching water','West tin','East tin'):
        delta = [20*np.log10(rms(v[:,1])/rms(v[:,0])) for v in np.split(LAYERS[key],3)]
        out.append('| '+key+' | '+' | '.join(f'{d:+.1f}' for d in delta)+' |')
    out.extend(['','### Cue and mix details','',
                'The whistle begins at a rising zero crossing, 880 Hz for 24,000 samples '
                '(440 cycles, 12 frames) with a −32 dBFS peak. The entire opening rises over '
                '400 ms. After the match the frequency drifts and the whistle recedes beneath the pot. '
                'It surfaces again during the last shot and dies away with the final 600 ms fade.',
                '',
                'The same continuous sources feed the different camera positions. Each edit blends '
                'two stereo perspectives over 48 ms, centred on the cut. The outside paving bed '
                'is set 6 dB above its indoor level before the fades. The emitter positions, '
                'small-room reflections and timings are estimates from the guide and contracts. '
                'The strongest ladle impact falls at 7.386 s, the leaf stirs around 9.2 s, '
                'the skin settles at 11.657 s and the bead catches at 12.301 s. '
                'These are sound cues chosen from the shot descriptions, without final picture sync.',''])
    temp = ROOT / '.notes.tmp'
    temp.write_text('\n'.join(out))
    temp.replace(path)
    print('\n'.join(out[2:]))


if __name__ == '__main__':
    make_mix()
    audio = write_wave(master())
    report(audio)
