"""The first mark. Render the sea-anchor mix with Blender's standalone Python.

All waveforms and room responses are synthesized here. No samples or plugins.
Times in the edit are seconds, channel arrays have shape (2, samples).
"""
from pathlib import Path
import wave
import math
import numpy as np

HERE = Path(__file__).resolve().parent
SR = 48_000
FPS = 24
SPF = SR // FPS
N = 384 * SPF
CUTS = np.array([0, 88, 156, 244, 384]) * SPF
SHOTS = list(zip(CUTS[:-1], CUTS[1:]))
T = np.arange(N) / SR
TAU = math.tau
PROOF, WEST, EAST = (156 + np.array([10, 16, 24])) / FPS
CROWN = CUTS[3] / SR
HALF = .024                   # 48 ms centred camera dissolves
PAIR_DELAY = .059 / 346.      # close stereo pair, 59 mm effective spacing
FULL = np.zeros((2, N))
STEMS = {}


def samples(s):
    return int(round(s * SR))


def clock(s):
    return np.arange(samples(s)) / SR


def seeded(seed):
    return np.random.default_rng(209003120606 + seed)


def db(x):
    return 10. ** (np.asarray(x) / 20.)


def meter(x):
    return 20 * np.log10(np.maximum(x, 1e-12))


def rms(x):
    return np.sqrt(np.mean(x*x))


def unit(x):
    return x / rms(x)


def peak(x):
    return np.max(np.abs(x))


def step(t, a, b):
    u = np.clip((t-a)/(b-a), 0., 1.)
    return u*u*(3-2*u)


def gate(t, a, b, attack, release):
    return step(t, a, a+attack) * (1-step(t, b-release, b))


def swell(t, center, width):
    return np.exp(-.5*((t-center)/width)**2)


def edit(levels):
    """Amplitude values at the four cameras. Unchanged levels stay flat."""
    y = np.full(N, float(levels[0]))
    for k, i in enumerate(CUTS[1:-1]):
        ix = slice(i-samples(HALF), i+samples(HALF))
        y[ix] += (levels[k+1]-levels[k]) * step(T[ix], i/SR-HALF, i/SR+HALF)
        y[ix.stop:] = levels[k+1]
    return y


def osc(freq, phase=0.):
    return np.sin(TAU/SR * np.cumsum(freq) + phase)


def wander(r, t, rate):
    # Cubic interpolation of independent bounded values. No periodic LFO.
    u = (t-t[0])*rate + r.random()
    i = u.astype(np.int64)
    v = r.uniform(-1, 1, i[-1]+2)
    u -= i
    return v[i] + (v[i+1]-v[i]) * u*u*(3-2*u)


def band(r, t, lo, hi, order=3, tilt=0.):
    """Gaussian pressure in a soft band, tilt in powers of frequency."""
    n = len(t)
    m = (n + 1023) // 1024 * 1024
    if n >= SR:
        m = (n + 11999) // 12000 * 12000
    f = np.fft.rfftfreq(m, 1/SR)
    f[0] = 1.
    shape = ((1+(lo/f)**(2*order))*(1+(f/hi)**(2*order)))**-.5
    if tilt:
        shape *= f**tilt
    z = r.standard_normal(len(f)) + 1j*r.standard_normal(len(f))
    z[0] = 0.
    return unit(np.fft.irfft(z*shape, n=m)[:n])


def pan(x, pos):
    """Equal power, -1 left. Short arrival difference for point sources."""
    stereo = np.array([np.sqrt(1-pos)*x, np.sqrt(1+pos)*x])
    if np.ndim(pos) == 0:
        d = round(abs(pos) * PAIR_DELAY * SR)
        if d:
            ear = stereo[int(pos < 0)]
            ear[d:] = ear[:-d].copy()
            ear[:d] = 0.
    else:
        samples_in = np.arange(x.size)
        for c, side in enumerate((1., -1.)):
            delay = PAIR_DELAY * SR * np.maximum(side*pos,0.)
            stereo[c] = np.interp(samples_in-delay,samples_in,stereo[c],left=0.)
    return stereo


def field(r, t, lo, hi, shared=.32, tilt=0.):
    """Mix direct and two independent diffuse pressures at a given coherence."""
    c = np.sqrt(shared)*band(r, t, lo, hi, tilt=tilt)
    return np.array([c + np.sqrt(1-shared)*band(r, t, lo, hi, tilt=tilt)
                     for _ in range(2)])


def dull(x, hz, poles=1):
    """Causal short low pass for occlusion, reflections and distant detail."""
    tau = SR/(TAU*hz)
    one = np.exp(-np.arange(1+int(8*tau))/tau)
    one /= one.sum()
    h = one
    for _ in range(poles-1):
        h = np.convolve(h, one)
    if x.ndim == 1:
        return np.convolve(x,h)[:len(x)]
    return np.stack([np.convolve(ch,h)[:len(ch)] for ch in x])


def image_source(x, position, cutoff):
    y = pan(dull(x,cutoff),position)
    middle = float(np.mean(position))
    if abs(middle) > .05:
        far = int(middle < 0)
        y[far] = dull(y[far], 14000/(1+3*abs(middle)))
    return y


def hall(direct, seed, send):
    """Image arrivals and two decorrelated tails for a 60 x 48 x 28 m bay.

    The first floor, ledge and wall paths depend on the source. Diffuse
    pressure builds up behind them. The top end dies against the open roof
    and machinery first. The two shoes get very little of this return.
    """
    r = seeded(1000+seed)
    t = clock(1.24)
    early, cloud = (np.zeros((2,len(t))) for _ in range(2))
    for extra_m, gain in [(2.3,.69),(5.7,.46),(11.8,.54),(18.2,.56),
                          (26.3,.38),(39.6,.36),(56.8,.27),(68.4,.23)]:
        at = samples(extra_m*r.uniform(.88,1.12)/346.)
        side = r.uniform(-.85,.85)
        for c,p in enumerate([-side,side]):
            early[c,at-round(13*p)] = gain*math.sqrt(1+p)
    early = dull(early,4200)
    for c in range(2):
        for lo, hi, rt60, weight in [(57,370,1.35,.48), (250,2100,1.02,.86),
                                      (1500,7300,.56,.69)]:
            cloud[c] += (weight * band(r,t,lo,hi) *
                         np.exp(-6.908*(t-.049)/rt60))
    cloud *= gate(t,.029,t[-1],.046,.07)
    response = unit(early) + 1.28*unit(cloud)
    # Linear convolution. Silence added at the end keeps the decay in the
    # hall, even if a key sound ends just before an edit.
    dry = direct.mean(axis=0)
    size = len(t)+len(dry)
    nfft = 1 << (size-1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(dry,nfft) * np.fft.rfft(response,nfft),
                       nfft)[:,:size]
    last = np.flatnonzero(dry)[-1]
    wet[:,last:] *= 1-step(np.arange(size-last)/SR,.92,1.14)
    wet *= db(send) * math.sqrt(np.sum(direct**2)/np.sum(wet**2))
    wet[:,:len(dry)] += direct
    return wet


def stereo():
    return np.zeros_like(FULL)


def place(dst, when, sound):
    i = samples(when)
    a, b = max(0, i), min(dst.shape[-1], i+sound.shape[-1])
    if a < b:
        dst[..., a:b] += sound[..., a-i:b-i]


def layer(name, y, level=None, start=0., by_peak=False):
    """Store energies after fades, then free the stem. Only one master trim."""
    if level is not None:
        y = y * (db(level) / (peak(y) if by_peak else rms(y)))
    tmp = stereo()
    place(tmp, start, y)
    tmp *= MASTER
    FULL[:] += tmp
    STEMS[name] = [rms(tmp[:, a:b]) for a,b in SHOTS]


def inside(name, y, start, level, seed, send, by_peak=False):
    strength = db(level)/(peak(y) if by_peak else rms(y))
    sound = hall(y, seed, send) * strength
    route = stereo()
    place(route, start, sound)
    layer(name, route*edit([0.,1.,1.,0.]))


# One fade at either end of the entire print, no tail into the next scene.
MASTER = gate(T, 0., T[-1], .400, .600)


def spindrift():
    """Little clumps breaking off the long edge of a crest in the wide.

    Many overlapping short, damped resonances. They share an arrival
    direction within each clump, but burst at different times and sizes.
    Keep them well down in the wash at the height of the first camera.
    """
    r = seeded(57)
    width = samples(3.6)
    spray = np.zeros((2,width))
    t = clock(.039)
    for at, side, strength in [(.29,.56,.39),(.73,-.37,.63),(1.53,.34,.5),
                               (1.88,.17,.74),(2.11,-.2,1.),(2.36,-.57,.92),
                               (2.73,-.35,.63),(3.06,-.76,.41)]:
        ripple = np.zeros(samples(.5))
        for _ in range(19):
            offset = r.uniform(.011,.377)
            center = r.uniform(730.,2630.)
            size = r.uniform(.52,1.)
            for _ in range(r.integers(15,35)):
                f = np.clip(center*r.lognormal(0.,.49),460.,5380.)
                decay = r.uniform(2.6,5.2)/f
                # Pressure rises fast and pitch lifts slightly as air escapes.
                tone = np.sin(TAU*f*t*(1+.068*(1-np.exp(-t/.004))))
                tone *= np.exp(-t/decay)*gate(t,0.,t[-1],.00056,.006)
                place(ripple,offset+.018*abs(r.normal()),tone*size*r.uniform(.5,1.))
        ripple *= gate(clock(.5),0.,.50,.086,.25)
        place(spray,at,strength*image_source(ripple,side,3470))
    return unit(spray)


def weather():
    r = seeded(1)
    air = field(r, T, 75, 1800, .21, -.71)
    air += .34*field(r, T, 360, 4500, .18, -.6)
    layer('Air bed', air * (1+.16*wander(r,T,2.1)), -50.6)
    # Exposed microphones hear the turbulent low band and top separately.
    gust = 1 + .29*wander(r,T,1.7) + .13*wander(r,T,4.3)
    gust += .55*swell(T,1.15,.64)+.44*swell(T,11.3,.8)+.88*swell(T,14.95,.95)
    # The wind crosses two metres of open steel from screen right.
    moving = np.stack([np.interp(T-.17,T,gust), np.interp(T+.14,T,gust)])
    low = field(r,T,50,430,.48,-.43)
    high = field(r,T,370,3600,.19,-.59)
    buff = field(r,T,29,116,.62,-.6)
    wind = low * moving + .36*high*moving**1.5 * edit([1,.28,.18,1])
    wind += .31*buff*gust**2
    layer('Wind', wind * edit(db([-33.,-47.,-51.,-31.5])))
    roll = field(r,T,84,720,.26,-.26)
    fizz = field(r,T,680,5900,.09,-.55)
    # One larger swell passes the wall in this view. Separated slaps hit
    # the perforations first. The high wash trails back over the trough.
    crest = .52 + .17*wander(r,T,1.8)+.97*swell(T,2.17,.59)+.64*swell(T,11.5,1.2)
    foam = np.stack([np.interp(T-.41,T,crest), np.interp(T-.15,T,crest)])
    foam *= 1+.12*wander(r,T,13.4)
    # A backwash leaves the lower links clear, then the wall fills again.
    # The aerated top follows the heavier water. Leave a little space for
    # the gear as the water drops away at either end of the wide.
    retreat = 1-.38*swell(T,.81,.21)-.44*swell(T,3.27,.23)
    sea = roll*crest + .46*fizz*foam**1.36*retreat*edit([1,.17,.09,.29])
    for at, pos, level in ((.38,.64,.29),(.95,-.56,.39),(1.61,.22,.54),
                           (1.94,-.16,.96),(2.28,-.49,.76),(2.66,-.62,.59)):
        t = clock(.88)
        heave = band(r,t,67,330,tilt=-.52)*gate(t,0.,.52,.116,.34)
        spume = band(r,t,420,3700,tilt=-.49)*gate(t,.06,.87,.143,.61)
        spume *= .79+.31*wander(r,t,23)+.13*wander(r,t,68)
        place(sea,at,level*image_source(heave+.8*spume,pos,4700))
    place(sea,0.,.195*spindrift())
    layer('Sea and spray', sea*edit(db([-29.,-44.,-50.,-48.])))
    return gust


def harbour():
    r = seeded(4)
    # Two slow marine diesels. A six-cylinder four-stroke bank fires three
    # times a revolution. Torque pulses, stack noise and a drifting governor.
    result = stereo()
    for j, base in enumerate((9.35, 9.63)):
        load = swell(T,2.55,.53)+.28*swell(T,5.05,.8)+.48*swell(T,11.36,1.16)
        rps = base + .39*load+.082*wander(r,T,3.7)+.072*wander(r,T,11.1)
        p = np.cumsum((3*TAU/SR)*rps)
        p += .04*wander(r,T,39.) + .06*np.sin(p/3+.9)
        x = sum(a*np.sin(k*p+r.uniform(0,TAU))
                for k,a in enumerate([0,.32,.85,.65,.41,.31,.22,.23,.21,.1,.08,.04]) if k)
        # The exhaust comes through in pulses. Slight inequalities in the
        # cylinder bank also give it a much slower, once-per-cycle shudder.
        fire = (.5+.5*np.sin(p))**3
        exhaust = (.63+.89*fire)*(1+.22*np.cos(p/6)+.17*np.sin(p/3+.54))
        x += .64*band(r,T,58,285,3,-.62) * exhaust
        x += .33*band(r,T,213,720) * exhaust**1.65
        x *= (1+.13*wander(r,T,3.)+.39*load)
        result += pan(x, edit([-.12,-.51,-.31,-.29])+.15*j)
    through_steel = edit([0.,.72,.93,.47])
    result = result*(1-through_steel) + dull(result,177,2)*through_steel
    layer('Tug diesel', unit(result)*edit(db([-31.,-43.,-49.,-48.])))
    prop = field(r,T,136,900,.33,-.35)
    churn = 1.1 + .2*wander(r,T,7)+.56*swell(T,2.84,.51)
    prop += .4*field(r,T,490,2100,.51,-.46)*edit([1.,.3,.21,.18])
    prop *= 1+.18*osc(13.8 + 1.14*load+.27*wander(r,T,6.8))
    layer('Prop wash', prop*churn*edit(db([-40.,-52.,-58.,-54.])))


def fan():
    r = seeded(7)
    hz = 19.6 + .09*wander(r,T,1.36)
    blade = osc(5*hz)
    x = (.74*field(r,T,75,535,.37,-.7)+.28*field(r,T,400,2300,.14,-.48))
    x *= 1 + .13*blade + .08*osc(hz) + .11*wander(r,T,3.5)
    x += pan(.55*blade + .24*osc(4.97*hz)+.23*osc(10*hz)+.11*osc(15*hz,.7), -.33)
    behind_shoulder = edit([.95,0.,.86,.95])
    x = x*(1-behind_shoulder) + dull(x,620)*behind_shoulder
    layer('Extractor', unit(x)*edit(db([-79.,-34.,-39.,-83.])))


def slide():
    r = seeded(8)
    start = 3.89
    t = clock(2.56)
    speed = gate(t, .08, 1.93, .34, .39)
    pressure = gate(t,0.,2.41,.12,.37)
    pump = 81.+13.*speed+1.19*wander(r,t,7)
    hum = .8*osc(pump)+.5*osc(2*pump)+.31*osc(4*pump)+.25*osc(7*pump)
    travel = np.cumsum(speed)/SR
    ways = band(r,t,79,462,tilt=-.6)+.31*band(r,t,610,3550,tilt=-.58)
    # Under load, the bearing chatters most as it crosses a pair of
    # raised joints. Two narrow friction bands bend under the running ram.
    friction = (.28 + .82*swell(travel,.31,.068)
                + .57*swell(travel,1.17,.12) + .64*swell(travel,1.45,.035))
    guide = 688+96*speed+37*wander(r,t,5.)+11*wander(r,t,28.)
    rasp = band(r,t,3,42)*osc(guide)+.46*band(r,t,2,102)*osc(guide*2.41)
    ways += .74*rasp*friction
    x = .73*pressure*hum+ways*speed*(1+.24*wander(r,t,16))
    # The seal takes pressure before travel and bleeds down over the last
    # few centimetres. A rubber buffer catches the ledge at the end.
    valve = band(r,t,880,4900,tilt=-.5)*(.30*swell(t,.125,.049)
                                        +.40*swell(t,1.89,.089))
    x += valve*pressure
    u = clock(.46)
    buffer = .97*iron(r,u,68,.073)+.38*iron(r,u,211,.057)
    place(x,1.904,buffer*1.74)
    # The edge of the platform retreats towards the wall. The return run
    # of chain folds into the dark.
    pos = -.12-.24*travel/travel[-1]
    drawing_back = pan(dull(x,4950),pos) * (1-.17*travel/travel[-1])
    inside('Ledge ram',drawing_back,start,-30.,8,-6.5)

    # Regular link pitch with physical acceleration, clearances, and a
    # quieter hit on the opposite side of the guide a few ms later.
    pitches = np.arange(.013, travel[-1], .096)
    times = np.interp(pitches+r.uniform(-.006,.006,len(pitches)),travel,t)
    y = np.zeros_like(t)
    for at in times:
        u = clock(.235)
        tone = iron(r,u,r.uniform(246,314),.027)
        contact = band(r,u,865,5800)*np.exp(-u/.009)*gate(u,0.,.067,.0009,.02)
        strength = r.uniform(.55,1.)*(.6+.4*speed[samples(at)])
        place(y,at,strength*(tone+.83*contact))
        place(y,at+r.uniform(.008,.021),.44*strength*iron(r,u,573,.021))
    y *= 1-.33*step(travel,1.14,1.49)
    inside('Carrier chain',image_source(y,-.43,4950),start,-17.,18,-6.3,True)


def grips():
    r = seeded(9)
    t = clock(1.36)
    y = np.zeros((2,len(t)))
    # Paired screw jacks, one a little behind the other. When the Belleville
    # washers meet resistance the motors slow and the tread seats quietly.
    for pos, lag in ((-.12,0.),(.19,.051)):
        u = t-lag
        speed = gate(u,0.,.91,.17,.16)
        f = 148+31*speed-74*step(u,.53,.92)+1.8*wander(r,t,6.4)
        p = np.cumsum(f)*TAU/SR
        spindle = .61*np.sin(p)+.43*np.sin(p*3+.5)+.25*np.sin(p*6.0)
        thread = .51*band(r,t,152,1120,tilt=-.46)
        x = (thread+spindle)*speed*(1+.16*wander(r,t,26))
        x += band(r,t,700,3640,tilt=-.2)*.39*gate(u,.34,1.01,.41,.18)
        seat = clock(.39)
        thump = iron(r,seat,r.uniform(95,109),.072)*.8+iron(r,seat,173,.052)*.48
        place(x,.858+lag,thump*1.68)
        y += image_source(x,pos,3700)
    inside('Grip pack',y,5.39,-30.4,9,-5.8)


def dispatch():
    r = seeded(10)
    steps = np.zeros((2,samples(2.08)))
    floor = iron(seeded(101),clock(.34),143,.061)
    for i, (at, pos) in enumerate(((.038,.37),(.556,.51),(1.047,.62))):
        t = clock(.34)
        # Heel and sole on the booth deck. Glass leaves mainly the thud
        # in the floor and a little friction, no sharp footfall.
        body = iron(r,t,r.uniform(88,107),.054)
        body += .74*floor
        toe = band(r,t,97,480)*np.exp(-t/.043)*gate(t,0.,.3,.004,.08)
        place(body,r.uniform(.06,.1),.79*toe)
        body += .35*band(r,t,230,1450)*gate(t,.014,.146,.063,.056)
        x = dull(body,650,2)
        place(steps,at,[.72,1.,.81][i]*image_source(x,pos,880))
    inside('Dispatch footsteps',steps,3.78,-21.7,10,-7.8,True)


def iron(r, t, f, decay):
    # Inharmonic steel modes. Progressively shorten decay on higher partials.
    sound = np.zeros_like(t)
    for i, (ratio, amp) in enumerate(((1,.93),(1.62,.94),(2.74,.69),(4.82,.59),
                                      (7.17,.42),(11.72,.38),(18.61,.24),(29.3,.13))):
        freq = f*ratio*r.uniform(.975,1.025)
        if freq > 12000:
            break
        sound += amp*np.exp(-t/decay*(1+.35*i))*np.sin(TAU*freq*t+r.uniform(0,TAU))
    return sound*gate(t,0.,t[-1],.00062,.03)


def rigging():
    r = seeded(26)
    chain = stereo()
    # A fender lifts and falls once. Its hanger chatters, then takes the
    # strain in a shorter cluster, and finally settles with two loose links.
    # The same shackle and hollow coaming answer each blow.
    t = clock(.31)
    pin = iron(r,t,703,.083)+.44*iron(r,t,1106,.078)
    steel = .66*iron(r,t,137,.075)+.46*iron(r,t,294,.088)
    for at, power, count, gap in ((.616,1.,6,.056),(1.931,.83,4,.026),
                                  (3.091,.62,2,.078)):
        motion = np.zeros(samples(.79))
        place(motion,.049,steel)
        delay = 0.
        for k in range(count):
            clink = iron(r,t,r.uniform(360,590),r.uniform(.048,.074))
            clink += .38*iron(r,t,r.uniform(932,1386),.039) + .63*pin
            strength = r.uniform(.55,1.)
            place(motion,delay,strength*clink)
            place(motion,delay+r.uniform(.006,.015),.28*strength*pin)
            delay += gap*r.uniform(.74,1.28)*(1-.52*k/count)
        direct = image_source(motion,-.56,3280)
        place(chain,at,power*direct)
        place(chain,at+.033,power*.32*dull(direct[::-1],1850))
    # The centre quay has its own moorings. Only the low, water-borne
    # knocks on the plating leak through the west loading door.
    quay = seeded(262)
    for at, weight in [(3.693,.62),(4.932,.91),(6.558,.54),(8.91,.72)]:
        links = steel + .65*iron(quay,t,346,.061)
        place(links,.046,.72*iron(quay,t,414,.062))
        place(chain,at,.16*weight*image_source(links,-.63,720))
    layer('Mooring chain',chain,-14.5,by_peak=True)

    line = stereo()
    t = clock(.36)
    mast = iron(seeded(261),t,463,.092)
    for at, pos, weight, freq in [(.49,.58,.67,415),(.865,.57,.57,412),
                                  (1.512,.57,.95,414),(1.629,.57,.56,396),
                                  (2.887,.56,.58,418),(3.318,.53,.97,420),
                                  (11.152,.62,.88,492),(11.226,.63,.58,482),
                                  (12.318,.64,.51,485),(13.868,.62,.77,479),
                                  (14.555,.63,.88,484),(14.744,.65,.53,482)]:
        slap = .68*iron(r,t,freq,.064)+.51*iron(r,t,freq*2.4,.022)
        slap += band(r,t,810,4180)*np.exp(-t/.012)*gate(t,0.,.16,.0013,.08)
        if at < CROWN:
            slap += .64*mast
        place(line,at,weight*image_source(slap,pos,3100 if at < CROWN else 5650))
    for at,weight in [(3.745,.86),(4.06,.59),(5.92,.91),(8.25,.68),(8.32,.51)]:
        fitting = .72*mast+iron(quay,t,382,.068)
        place(line,at,weight*image_source(fitting,-.58,1180))
    layer('Halyard',line*edit([1.,.17,.096,.62]),-16.1,by_peak=True)


def terns():
    """Brief, rough double syllable over the sea and a single, higher bird.
    No clean oscillator by itself. A fluctuating throat, short broadband
    breaks and a watery, delayed return keep the calls in the distance.
    """
    r = seeded(27)
    birds = stereo()
    for when, length, freq, side, level in [
            (1.009,.138,1390,.62,-37.4),(1.194,.304,1280,.49,-35.7),
            (2.873,.224,1420,.19,-40.7),(12.94,.286,1360,.41,-41.4)]:
        t = clock(length)
        u = t/length
        curve = np.interp(u,[0,.12,.28,.4,.53,.78,1],[.77,.91,1.03,1,.97,.85,.62])
        f = freq*(curve + .035*wander(r,t,42.)+.026*wander(r,t,121.))
        p = TAU/SR*np.cumsum(f)
        voice = (.72*np.sin(p)+.85*np.sin(2*p+.36)+.26*np.sin(3*p+1.2))
        voice *= .85+.26*wander(r,t,72.)+.17*np.sin(.5*p)
        voice += .58*band(r,t,1130,3260)+.18*band(r,t,2150,4900)
        voice *= gate(u,0.,1.,.20,.41)*(.88+.24*wander(r,t,18.))
        drift = -.23 if when<CROWN else .14
        dry = image_source(voice,side+drift*(t-length*.5),3600)
        dry *= db(level)/rms(dry)
        place(birds,when,dry)
        place(birds,when+r.uniform(.057,.086),.23*dull(dry[::-1],2370))
    layer('Terns',birds)


def high_steel(gust):
    r = seeded(34)
    t = clock(16.-CROWN+HALF)
    g = gust[-len(t):]
    # Narrow eddies across the slit behind the rail and its small fasteners.
    # Move noise bands with the airspeed instead of adding pure sine tones.
    edge = np.zeros((2,len(t)))
    for base, width, pos, amp in [(285,46,-.41,1.),(411,23,.37,.61),
                                   (990,46,-.22,.43),(1720,109,.42,.19)]:
        center = base*(.81+.15*g+.047*wander(r,t,2.12))
        air = band(r,t,1.3,width)*osc(center)
        air += .64*band(r,t,2.,width*1.35)*osc(center,.5*math.pi)
        air *= (1+.25*wander(r,t,4.26))*g**1.68*step(t,0.,2*HALF)
        # The narrowest gap only sings when the rail catches a full gust.
        if base == 990:
            air *= .17+1.35*step(g,1.21,1.81)
        edge += amp*image_source(air,pos,5400)
    layer('Rail whistle',edge,-34.9,CROWN-HALF)

    # A sleeve inflates, then loses tension on the leeward seam. The hem
    # makes short groups of low flaps, distinct from the hard metal fastener.
    sleeve = stereo()
    for at, count in [(10.62,3),(11.06,5),(12.51,2),(13.54,4),(14.32,6),(15.12,3)]:
        for j in range(count):
            t = clock(r.uniform(.086,.142))
            # A soft pocket of air runs down the sleeve and the hem cracks
            # as it draws taut. On the following folds the crack is softer.
            flap = .82*band(r,t,121,449)+.55*band(r,t,650,1970)
            flap *= gate(t,0.,t[-1],.011,.76*t[-1]) * np.exp(-t/.053)
            hem = band(r,t,1350,5710,tilt=-.36)
            flap += (.76 if j==0 else .37)*hem*gate(t,.015,.044,.0018,.026)
            flutter = r.uniform(.58,1.)*gust[samples(at)]
            place(sleeve,at,flutter*image_source(flap,.52,4900))
            at += r.uniform(.042,.093)
    layer('Windsock',sleeve,-17.2,by_peak=True)

    tag = stereo()
    for at, count, power in [(10.814,3,.62),(11.295,6,.96),(11.946,2,.54),
                             (12.701,3,.62),(13.869,5,.82),(14.591,7,1.),
                             (15.306,4,.73)]:
        for j in range(count):
            t = clock(.156)
            # Card corner flex, foil eye and a very short ring in the tube.
            flex = band(r,t,1170,4850)+.47*band(r,t,3460,9700)
            flex *= gate(t,0.,.084,.0017,.076)*np.exp(-t/.018)
            tick = .47*iron(r,t,588,.02) + .56*iron(r,t,1930,.016)
            # A glancing corner often misses the eyelet entirely.
            flex += tick*(1. if j==0 or r.random()<.38 else .18)
            flex += .36*band(r,t,387,928)*gate(t,0.,.052,.004,.046)
            x = image_source(flex,-.59+r.uniform(-.04,.04),9800)
            x *= r.uniform(.54,1.)*power
            place(tag,at,x)
            place(tag,at+.0058,.18*dull(x[::-1],5400))
            at += r.uniform(.036,.084)*(1.5/gust[samples(at)])**.52
    layer('Permit tag',tag,-18.2,by_peak=True)


def knocks():
    r = seeded(11)
    u = clock(.19)
    finger = iron(r,u,716,.018)+.53*iron(r,u,1244,.009)
    place(finger,.0138,.58*iron(r,u,473,.011))
    inside('Proof contactor',image_source(finger,-.33,8100),PROOF,-23.,20,-10.,True)

    shoes = np.zeros((2,samples(1.13)))
    returns = np.zeros((2,samples(1.44)))
    for at, pos, f, amp in ((WEST,-.36,112,1.),(EAST,.43,101,.83)):
        t = clock(.54)
        impact = iron(r,t,f,.066)
        impact += .88*iron(r,t,63,.049)
        impact += gate(t,0.,.22,.00067,.075) * (
            1.3*band(r,t,240,2900)*np.exp(-t/.009)
            + .7*band(r,t,100,620)*np.exp(-t/.029)
            + .64*band(r,t,2000,8400)*np.exp(-t/.0035))
        impact = np.tanh(.39*impact)
        direct = image_source(impact,pos,8600 if at == WEST else 5100)
        place(shoes,at-WEST,amp*direct)

        # Braid slides over its backing plate then takes up slack. A
        # pressure return has a much softer front than the pin coming free.
        u = clock(.68)
        # A shorter west loop takes up first. Its pressure dies away before
        # the far seat lets go, leaving the second attack unobscured.
        span = .235 if at == WEST else .382
        speed = gate(u,.022,span,.037,span*.72)
        hose = (.74*band(r,u,235,1120)+.53*band(r,u,1300,5350,tilt=-.45))
        hose *= speed*(.78+.23*wander(r,u,30.))
        hose += .47*band(r,u,95,470)*gate(u,.059,span+.041,.086,.129)
        # A soft double rub from the braided jacket at full extension.
        rub = band(r,u,450,1620)*(.62+.38*np.sin(TAU*32*u))
        hose += .53*rub*swell(u,span-.066,.036)
        place(returns,at-WEST,amp*image_source(hose,pos*.93,5900 if at==WEST else 3600))
    inside('Release shoes',shoes,WEST,-5.3,11,-14.,True)
    inside('Hydraulic returns',returns,WEST,-38.2,21,-8.8)


def motors(r, t, shaft, doppler, outside):
    """Common loaded drive frequency, ten independent armatures and housings.

    The inverter and slot orders are sound design choices. Their rate follows
    the shared drum geometry, including the jump in story time at the crown.
    """
    center = (115. + 108.*shaft) * doppler
    rotor = shaft*doppler
    whine = np.zeros((2,len(t)))
    for row in range(5):
        # Alternate the motor ends. Give each pair a slightly different
        # switching frequency, with a weak ripple from the rotating load.
        clock_error = (row-2)*.0023
        for side in (-1,1):
            freq = center*(1+clock_error+side*.00085)
            freq *= 1+.004*wander(r,t,7.)+.007*wander(r,t,37.)
            phase = np.cumsum(freq)*(TAU/SR)+r.uniform(0.,TAU)
            phase += .16*osc(rotor*3,r.uniform(0,TAU))+.27*wander(r,t,93.)
            tone = (.79*np.sin(phase)+.34*np.sin(phase*2+.9)
                    + .18*np.sin(phase*3+2.4))
            tone *= 1+.24*wander(r,t,8.3)+.12*osc(rotor*2,r.random()*TAU)
            pos = side*(.063 if outside else .185)
            whine += pan(tone,pos)
    # Less direct sound reaches the crown. Load noise broadens both the
    # motor's main band and the soft higher whirr of the windings.
    color = np.zeros_like(whine)
    for multiple, width, power in [(1,24,1.),(2,38,.56),(3,51,.31)]:
        sidebands = field(r,t,1.,width,.42)
        color += power*sidebands*osc(center*multiple,r.uniform(0.,TAU))
    core = (.52 if outside else .68)*unit(whine)+.55*unit(color)
    if outside:
        # Lower slot orders only reach useful audio frequencies after the cut.
        for order, weight in [(24,.33),(48,.38),(96,.19)]:
            line = osc(order*rotor*(1+.008*wander(r,t,13.1)),r.uniform(0.,TAU))
            core += weight*line*(1+.28*wander(r,t,7.9))
    core += .68*field(r,t,107,692,.49,-.63)
    core += .32*field(r,t,490,1990,.29,-.58)
    return unit(core)


def tread_texture(age, outside):
    """Scan the four running lanes in metres, not at constant playback speed.

    Consecutive drum pairs cross the same patch 1.2 metres apart. There is
    little travel in the close view. At the crown the five passes bunch up,
    with a slowly shortening interval as the car climbs.
    """
    r = seeded(388 if outside else 387)
    z = 12.5 + .1075*age**2
    pressure = np.zeros((2,len(z)))
    for lane in range(4):
        # A different irregular patch of carbon under each tread. The
        # compressed contact averages out features finer than a few mm.
        points = np.arange(z[0]-2.5,z[-1]+2.51,r.uniform(.006,.009))
        grit = r.standard_normal(points.size)
        grit = .25*grit[:-2]+.5*grit[1:-1]+.25*grit[2:]
        grain = r.uniform(.031,.056)
        ridges = np.arange(points[0],points[-1]+grain,grain)
        rough = r.standard_normal(ridges.size)
        grit *= 1+.42*np.interp(points[1:-1],ridges,rough)
        strike = np.zeros_like(z)
        for row in range(-2,3):
            track = z + row*1.2
            strike += r.uniform(.68,1.)*np.interp(track,points[1:-1],grit)
        pressure += pan(strike,(lane-1.5)*(.074 if outside else .15))
    # The housings do not pass the slow deflection or the very top end.
    return unit(dull(pressure - dull(pressure,85,2),1280,2))


def guide_returns(direct, t, height, distance):
    """Scatter off a fixed grating and the two guide cheeks as 07 clears.

    Resample each reflected path by its changing excess flight time. Near
    the fork this makes a brief pitch spread, then the paths converge and
    the diffuse return falls away into open air.
    """
    mono = direct.mean(axis=0)*step(t,0.,.008)
    wet = np.zeros_like(direct)
    place(wet,.0064,.19*image_source(mono,-.39,2490))
    for x, y, h, level in [(-6.1,-1.8,22.6,.23),(6.4,1.4,23.,.19)]:
        incoming = np.sqrt(x*x+y*y+(height-h)**2)
        outgoing = math.sqrt(x*x+(12.4+y)**2+h*h)
        arrival = t + (incoming+outgoing-distance)/346.
        return_gain = level*(7./incoming)**.85
        bounce = np.interp(t,arrival,mono*return_gain,left=0.)
        wet += image_source(bounce,x/13.,3170)
    return wet


def drive():
    r = seeded(13)
    motor = stereo()
    tread = stereo()
    for outside, start, end, level, roll in [
        (False, 6.59, CROWN+HALF, -25.8, -30.1),
        (True, CROWN-HALF, 16., -24.9, -28.2)]:
        t = clock(end-start)
        if outside:
            age = t+start-CROWN+42.08
            # Solve for the emission time of the sound reaching the rail.
            # Use that same position for pitch, level, contact and echoes.
            heard = age
            for _ in range(4):
                height = 12.5+.1075*age**2 - 177.
                distance = np.hypot(12.4,height)
                age = heard-distance/346.
            doppler = 346./(346.+.215*age*height/distance)
            gain = (28./distance)**.94
            moving = gain
            pos = .0
        else:
            age = np.maximum(t+start-EAST,0.)
            doppler = 1.
            gain = (.16*step(t,0.,.39)+.65*step(age,0.,1.22)+.26*step(age,.79,2.58))
            moving = gain*step(age,0.,.33)
            pos = .17
        shaft = .215*age/(TAU*.2795)
        core = motors(r,t,shaft,doppler,outside)
        press = field(r,t,52,263,.55,-.36)
        # A short patch of tread first scuffs in place, then feeds smoothly.
        fine = field(r,t,460,2460,.30,-.44)
        rub = field(r,t,242,1060,.38,-.29)
        roll_mark = osc(shaft*4*doppler,.64)
        grind = press + .58*rub + .27*fine
        grind *= 1+.12*roll_mark+.19*wander(r,t,14)+.12*wander(r,t,51)
        grind += (.54 if outside else .44)*tread_texture(age,outside)
        if not outside:
            grind += .46*fine*swell(age,.61,.27)
        else:
            # Turbulence off the underside flushes out of the split guides.
            grind += .43*rub*swell(age,42.48,.36)
        for bus, source, volume, envelope, seed in (
            (motor,core,level,gain,35),(tread,grind,roll,moving,36)):
            direct = unit(source)*envelope
            if outside:
                hf_loss = .64*step(distance,29.,83.)
                feed = direct*(1-hf_loss) + dull(direct,935)*hf_loss
                feed += guide_returns(direct,t,height,distance)
                feed *= step(t,0.,2*HALF)
            else:
                # The close view is from the west. Retain the right-hand
                # arrival of the car against the more diffuse hall reflections.
                direct *= np.sqrt([[1-pos],[1+pos]])
                feed = hall(direct,seed,-8.5)[:,:len(t)]
                feed *= 1-step(t,t[-1]-2*HALF,t[-1])
            place(bus,start,db(volume)*feed)
    layer('Electric drive',motor)
    layer('Roller contact',tread)


def shares(x):
    """Percent of BOTH channels' energy. Count paired DFT bins twice."""
    power = (np.abs(np.fft.rfft(x))**2).sum(axis=0)
    power[1:-1] *= 2
    f = np.fft.rfftfreq(x.shape[1],1/SR)
    parts = np.add.reduceat(power, [0,*np.searchsorted(f,[200.,2000.])])
    return 100*parts/power.sum()


def interpolated_peak(x):
    # Fourfold band-limited interpolation, taking care with the Nyquist bin.
    largest = 0.
    for ch in x:
        z = np.fft.rfft(ch)
        z[-1] *= .5
        largest = max(largest,4*peak(np.fft.irfft(z,n=4*len(ch))))
    return largest


def inspect(path, gain):
    with wave.open(str(path),'rb') as stream:
        assert stream.getparams()[:4] == (2,2,SR,N)
        raw = stream.readframes(N)
    pcm = np.frombuffer(raw,dtype='<i2').reshape(N,2).T.astype(np.int32)
    assert pcm.shape == (2,N)
    assert not np.any(pcm[:,[0,-1]])
    y = pcm/32768.
    interpolated = interpolated_peak(y)
    assert max(peak(y),interpolated) < db(-3.)
    assert all(-.2 < np.corrcoef(y[:,a:b])[0,1] < .9 for a,b in SHOTS+[(0,N)])
    # Check the interior for dropped audio. Exclude only the two master ramps.
    interior = y[:,samples(.4):N-samples(.6)]
    quiet = np.sqrt(np.mean(interior.reshape(2,-1,samples(.01))**2,axis=(0,2))).min()
    assert quiet > 0.

    rows = [
        '## Measurements from the printed WAV',
        '',
        f'**{N/SR:.3f} s** at {SR:,} Hz, stereo signed 16-bit PCM. '
        f'{N:,} sample frames, {N:,} samples per channel and {2*N:,} individual samples.',
        '',
        f'Overall peak **{meter(peak(y)):.2f} dBFS** ({peak(y):.6f} full scale). '
        f'RMS **{meter(rms(y)):.2f} dBFS** ({rms(y):.6f} full scale). '
        f'Left/right correlation **{np.corrcoef(y)[0,1]:.4f}**. '
        f'Fourfold interpolated peak {meter(interpolated):.2f} dBFS.',
        '',
        'Peak is the largest absolute sample on either channel. RMS pools both '
        'channels with full scale equal to 1. The mono check uses the average '
        'of left and right. Energy sums both channels in the frequency domain '
        'with 200 Hz in the middle band and 2 kHz in the upper band.',
        '',
        '| Window | Peak dBFS | RMS dBFS | L/R correlation | Mono RMS dBFS | <200 Hz | 200 Hz–2 kHz | ≥2 kHz |',
        '|---|---:|---:|---:|---:|---:|---:|---:|'
    ]
    for index, (a,b) in enumerate([(0,N)]+SHOTS):
        part = y[:,a:b]
        name = f'S{index}' if index else 'Whole WAV'
        bands = ' | '.join(f'{v:.2f}%' for v in shares(part))
        rows.append(f'| {name} | {meter(peak(part)):.2f} | {meter(rms(part)):.2f} | '
                    f'{np.corrcoef(part)[0,1]:.4f} | {meter(rms(part.mean(axis=0))):.2f} | {bands} |')
    rows.extend(['','### One-second windows','','| Seconds | Peak dBFS | RMS dBFS |',
                 '|---|---:|---:|'])
    for sec in range(N//SR):
        part = y[:,sec*SR:(sec+1)*SR]
        rows.append(f'| {sec}–{sec+1} | {meter(peak(part)):.2f} | {meter(rms(part)):.2f} |')

    rows.extend(['','### Release detail','',
                 'Each window starts on the cue and covers 40 ms of the finished mix. '
                 'Rise compares its RMS with the preceding 40 ms. Mono loss compares '
                 'the stereo RMS with the RMS after averaging the channels.',
                 '', '| Cue | Peak dBFS | Left RMS dBFS | Right RMS dBFS | Rise dB | Mono loss dB |',
                 '|---|---:|---:|---:|---:|---:|'])
    assert samples(EAST)-samples(WEST) == 8*SPF
    for name, at in [('Proof relay',PROOF), ('West shoe',WEST), ('East shoe',EAST)]:
        i = samples(at)
        width = samples(.04)
        hit = y[:,i:i+width]
        rise = meter(rms(hit)/rms(y[:,i-width:i]))
        loss = meter(rms(hit)/rms(hit.mean(axis=0)))
        rows.append(f'| {name} | {meter(peak(hit)):.2f} | '
                    f'{meter(rms(hit[0])):.2f} | {meter(rms(hit[1])):.2f} | '
                    f'{rise:+.2f} | {loss:.2f} |')

    rows.extend(['','### Climb through the time cut','',
                 'The strongest frequency in the drive band rises in both views. '
                 'The level at the gallery falls as 07 recedes. These are 0.5 s Hann '
                 'windows on the finished stereo mix, including wind and machinery. '
                 'Band RMS is corrected for window power.',
                 '', '| Shot | Centre time, s | Band, Hz | Strongest bin, Hz | Band RMS dBFS |',
                 '|---|---:|---:|---:|---:|'])
    win = np.hanning(samples(.5))
    frequencies = np.fft.rfftfreq(len(win),1/SR)
    for at in (8.25,8.75,9.75,10.50,11.50,12.50,13.50,14.50,15.10):
        shot, lo, hi = ('S3',110,175) if at<CROWN else ('S4',600,765)
        i = samples(at)-len(win)//2
        spectrum = np.fft.rfft(y[:,i:i+len(win)]*win)
        power = np.sum(abs(spectrum)**2,axis=0)/(len(win)*np.sum(win**2))
        selected = (frequencies>=lo) & (frequencies<hi)
        strongest = frequencies[selected][power[selected].argmax()]
        level = meter(np.sqrt(power[selected].sum()))
        rows.append(f'| {shot} | {at:.2f} | {lo}–{hi} | {strongest:.0f} | {level:.2f} |')

    rows.extend(['','### Layer RMS by shot','',
                 'Values in dBFS include panning, reflections, the camera changes, '
                 'the end fades and the common master gain, before rounding to PCM. '
                 'Each average includes the whole shot, so a short contact can '
                 'read low here. A dash means no samples from that layer. '
                 'Small values in adjoining shots include reflections and crossfades.',
                 '', '| Layer | S1 | S2 | S3 | S4 |','|---|---:|---:|---:|---:|'])
    for name, energies in STEMS.items():
        levels = ' | '.join(f'{meter(v*gain):.1f}' if v else '—' for v in energies)
        rows.append(f'| {name} | {levels} |')
    difference = meter(np.max(list(STEMS.values()),axis=0)/np.array(STEMS['Air bed']))
    assert np.all((difference >= 20.) & (difference <= 30.))
    rows.extend(['', 'The continuous bed sits ' + ', '.join(f'{d:.1f}' for d in difference) +
                 ' dB below the leading layer by shot, in order. '
                 f'The quietest 10 ms block between the two ramps measures {meter(quiet):.2f} dBFS.',
                 '', '### Cut continuity','',
                 'Each perspective blends for 48 ms, centred on the edit. '
                 'These are maximum absolute differences between neighbouring samples '
                 'in either channel over ±100 ms. The final column isolates the sample '
                 'pair straddling the cut. One PCM count is 1/32768 of full scale.',
                 '',
                 '| Cut | Sample frame from zero | Largest jump, counts | Full scale | Channel | Offset, ms | At cut, counts |',
                 '|---|---:|---:|---:|---|---:|---:|'])
    for index, at in enumerate(CUTS[1:-1],1):
        h = samples(.1)
        delta = np.abs(np.diff(pcm[:,at-h:at+h+1]))
        ear, i = np.unravel_index(np.argmax(delta),delta.shape)
        jump = delta[ear,i]
        rows.append(f'| S{index} → S{index+1} | {at:,} | {jump} | {jump/32768:.6f} | '
                    f'{"LR"[ear]} | {(i-h+1)*1000/SR:+.3f} | {delta[:,h-1].max()} |')
    return '\n'.join(rows)+'\n'


def write():
    # Write and read back a complete temporary print before replacing the take.
    gain = db(-4.2)/peak(FULL)
    pcm = np.rint(32768*gain*FULL.T).astype('<i2')
    tmp = HERE/'ambience.wav.tmp'
    with wave.open(str(tmp),'wb') as f:
        f.setparams((2,2,SR,N,'NONE','not compressed'))
        f.writeframes(pcm.tobytes())
    report = inspect(tmp,gain)
    tmp.replace(HERE/'ambience.wav')
    notes = HERE/'SOUNDNOTES.md'
    if notes.exists():
        cue_sheet = notes.read_text().partition('## Measurements from the printed WAV')[0]
        replacement = notes.with_suffix('.md.tmp')
        replacement.write_text(cue_sheet.rstrip()+'\n\n'+report)
        replacement.replace(notes)
    print(report)


def main():
    FULL.fill(0.)
    STEMS.clear()
    gust = weather()
    harbour()
    rigging()
    terns()
    high_steel(gust)
    fan()
    slide()
    grips()
    dispatch()
    knocks()
    drive()
    write()


if __name__ == '__main__':
    main()
