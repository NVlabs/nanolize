"""Still open. Generate in place with the numpy bundled with Blender."""
from pathlib import Path
import wave
import numpy as np

ROOT = Path(__file__).resolve().parent
SR = 48000
N = 15 * SR
T = np.arange(N) / SR
TAU = 2 * np.pi
SHOT = 5 * SR
HALF = round(.025*SR)
PEAK = 10**(-32/20)


def amp(db):
    return 10.**(db/20.)


def rms(x):
    return np.sqrt(np.mean(np.square(x, dtype=np.float64)))


def unit(x):
    return x / max(1e-14, rms(x))


def smooth(x):
    u = np.clip(x, 0., 1.)
    return u*u*(3.-2.*u)


def change(a, b):
    return smooth((T-a)/(b-a))


FADE = change(0., .4) * (1-change(14.4, (N-1)/SR))
F = np.fft.rfftfreq(N, 1/SR)


def band(rng, lo, hi, tilt=0., n=N):
    """Independent coloured field. Tilt is the power on frequency in amplitude."""
    f = F if n == N else np.fft.rfftfreq(n, 1/SR)
    z = rng.standard_normal(len(f)) + 1j*rng.standard_normal(len(f))
    z *= (f+lo)**tilt / np.sqrt((1+(lo/np.maximum(f, .1))**6)*(1+(f/hi)**8))
    z[0] = 0.
    return unit(np.fft.irfft(z, n=n))


def wander(rng, step, t=T):
    # Interpolate at unequally spaced knots, with stationary ends at each knot.
    x = rng.uniform(.43, 1.55, int(2.5*(t[-1]/step+3))).cumsum()*step - 2*step
    u = np.interp(t, x, np.arange(len(x)))
    j = np.minimum(u.astype(int), len(x)-2)
    y = rng.uniform(-1, 1, len(x))
    return y[j] + (y[j+1]-y[j])*smooth(u-j)


def field(rng, bands, common):
    """Distributed source with shared centre energy and independent side grains."""
    def draw():
        return sum(gain*band(rng, lo, hi, tilt) for gain, lo, hi, tilt in bands)
    middle = draw()*np.sqrt(common)
    return np.column_stack([middle+np.sqrt(1-common)*draw() for _ in range(2)])


def scatter(dst, when, event):
    i = int(round(when*SR))
    l, h = max(0, i), min(len(dst), i+len(event))
    if h > l:
        dst[l:h] += event[l-i:h-i]


def rooms():
    """Short, unequal paths off stone and plaster. A separate tail behind the pass."""
    rng = np.random.default_rng(186)
    paths = {}
    for name, first, decay, hz in (('road', .016, .49, 2950), ('shop', .006, .29, 4400)):
        size = int(.5*SR)
        ts = T[:size]
        ir = np.zeros((size,2))
        for i, dt in enumerate([1,1.41,1.72,2.02,2.84,3.65,4.3]):
            side = (-1)**i*rng.uniform(.25, .8)
            for ear in range(2):
                d = side*(1-2*ear)
                idx = int((dt*first+d*.00037)*SR)
                ir[idx, ear] += (1-.48*d)*np.exp(-.32*i)
        for ear in range(2):
            tail = rng.normal(size=size)*smooth((ts-first*1.2)/.014)*np.exp(-6.9*ts/decay)
            ir[:,ear] += tail*(1.3/np.linalg.norm(tail))
        f = np.fft.rfftfreq(N+size, 1/SR)
        paths[name] = np.fft.rfft(ir, n=N+size, axis=0) / np.sqrt(1+(f[:,None]/hz)**4)
    return paths


class Mix:
    def __init__(self):
        self.paths = rooms()
        self.sum = np.zeros((N,2))
        # Exclude DC and subsonic bias from one-sided pressure pulses. Leave
        # padding beyond the ends so opposite ends of the take do not interact.
        self.padded = N + SR//2
        freqs = np.fft.rfftfreq(self.padded,1/SR)
        self.highpass = (freqs**3 / np.sqrt(freqs**6 + 27.**6))[:,None]
        self.levels = {}

    def layer(self, label, src, levels, pan, cutoff, wet, space='shop', travel=(0.,0.,0.)):
        """Set relative level at the source, then mix two perspectives over 50 ms."""
        src = unit(src)
        mid = src.mean(axis=1) if src.ndim == 2 else src
        h = self.paths[space]
        size = 2*(len(h)-1)
        bounce = np.fft.irfft(np.fft.rfft(mid,n=size)[:,None]*h, axis=0)[:N]
        bounce = unit(bounce)
        # Travel gives the change in dB over the camera move in each shot.
        # Interaural delay follows the camera, including the rightward slide.
        # Keep each listener stationary across the overlap to avoid a pitch jump.
        stereo = np.zeros_like(self.sum)
        for s in range(3):
            start, end = s*SHOT, (s+1)*SHOT
            sl = slice(max(0,start-HALF), min(N,end+HALF))
            u = T[sl]-s*5
            position = pan[s]
            a,b = (position,position) if np.isscalar(position) else position
            p = a+(b-a)*smooth(u/5)
            weight = smooth((u+.025)/.05) if s else 1.
            if s < 2:
                weight = weight * smooth((5.025-u)/.05)
            weight = weight*amp(travel[s]*(smooth(u/5)-.5))
            pad = 1200
            outer = slice(max(0, sl.start-pad), min(N, sl.stop+pad))
            inside = slice(sl.start-outer.start, sl.stop-outer.start)
            t0 = np.arange(sl.start,sl.stop)-outer.start
            n = outer.stop-outer.start
            f = np.fft.rfftfreq(n,1/SR)
            for ear in (0,1):
                v = p*(2*ear-1)
                x = src[outer,ear] if src.ndim==2 else src[outer]
                fc = cutoff[s] * (1+.23*v.mean())
                # A little warmth from the street canyon and a soft top octave.
                colour = (1+.38/(1+(f/207)**3)) / np.sqrt(1+(f/9650)**4)
                dry = np.fft.irfft(np.fft.rfft(x)*colour/np.sqrt(1+(f/fc)**4), n=n)
                if src.ndim==1:
                    dry = np.interp(t0+v*.00031*SR, np.arange(n), dry)
                else:
                    dry = dry[inside]
                stereo[sl,ear] += weight*amp(levels[s])*(
                    dry*np.sqrt(1+v)+wet[s]*bounce[sl,ear])/np.sqrt(1+wet[s]**2)
        spectrum = np.fft.rfft(stereo,n=self.padded,axis=0)
        stereo = np.fft.irfft(spectrum*self.highpass,axis=0)[:N]
        self.sum += stereo
        self.levels[label] = shot_rms(stereo*FADE[:,None])


def shot_rms(x):
    return np.array([rms(part) for part in np.split(x,3)])


def spots(rng, rate, first=-.16, last=15.0):
    t = first
    while t < last:
        yield t
        t += (.08+rng.exponential(.92))/rate


def strength(rng):
    return amp(rng.uniform(-3.,3.))


def point(dst, when, x, pan):
    for i in range(2):
        v = (2*i-1)*pan
        scatter(dst[:,i],when-.00031*v,x*np.sqrt(1+v))


def decay(t, attack, life):
    return smooth(t/attack)*np.exp(-t/life)


def pip(t, hz, life, rise=.0, attack=.00045):
    # Rapid early pitch rise as the air pocket pinches off.
    u = t/life
    cycles = hz*(t+rise*life*(u+np.expm1(-u)))
    return np.sin(TAU*cycles)*decay(t,attack,life)


def drop(rng, hz, size, splash, length=2048):
    t = T[:length]
    impact = band(rng,330/size,5900/size,-.38,length)
    wash = band(rng,210/size,1850/size,-.31,length)
    tap = impact*decay(t,.0004,.002*size)
    spray = wash*decay(t,.0022,.006*size)
    life = rng.uniform(.0023,.0058)*size
    pocket = pip(t,hz,life,rng.uniform(.12,.38))
    tap += splash*spray + .34*pip(t,rng.uniform(240,590)/size,.003*size,.21)
    scatter(tap,rng.uniform(.001,.005)*size,pocket*rng.uniform(.12,1.28))
    tap *= smooth((t[-1]-t)/.004)
    return tap


def rain_grains(rng):
    field = np.zeros((N,2))
    for at in spots(rng,108):
        pan = rng.uniform(-.96,.96)
        hz = rng.uniform(2300,5500)
        grain = drop(rng,hz,rng.uniform(.54,.93),.53,1024)
        point(field,at,grain*strength(rng),pan)
    for at in spots(rng,6.1):
        pan = rng.uniform(-.84,.84)
        grain = drop(rng,rng.uniform(970,2600),rng.uniform(.94,1.39),.85)
        point(field,at,grain*1.77*strength(rng),pan)
        if rng.random() < .41:
            point(field,at+rng.uniform(.012,.045),drop(rng,3200,.67,.74)*.68,pan)
    return unit(field)


def tin(mix):
    # The thin metal sounds quite different near a fastener and in mid sheet.
    rng = np.random.default_rng(1859)
    roof = np.zeros((N,2))
    t = T[:4096]
    modes = [(273,.023,.31),(462,.015,.36),(648,.012,.24),
             (1103,.016,.38),(1542,.01,.55),(2434,.008,.34),(3670,.005,.27)]
    for at in spots(rng,92):
        pan = rng.uniform(-.85,.85)
        stiff = rng.uniform(.81,1.21)
        tap = .86*band(rng,635,7180,-.41,len(t))*decay(t,.00048,.0037)
        for f,tau,g in modes:
            tap += 1.34*g*rng.uniform(-1.,1.)*pip(t,f*stiff*rng.uniform(.95,1.05),tau)
        tap *= smooth((t[-1]-t)/.012)
        point(roof,at,tap*strength(rng),pan)
    roof *= amp(1.8*wander(rng,.5)-2.2*change(4.2,13.3))[:,None]
    mix.layer("Rain on tin",roof,(-37,-31,-35),((-.09,-.18),(.02,-.06),-.04),
              (3500,8900,5700),(.48,.21,.18),'road',(.45,1.65,-.21))


def runoff(mix):
    rng = np.random.default_rng(176)
    water = field(rng,[(1.03,87,602,-.52),(.8,480,1700,-.45),(.47,1500,4900,-.7)],.4)
    pockets = np.zeros_like(water)
    for at in spots(rng,36):
        size = rng.uniform(.65,1.5)
        height = rng.uniform(340,1120)/size
        w = rng.uniform(.51,.89)
        pan = rng.uniform(-.63,.74)
        for _ in range(rng.integers(1,4)):
            t = T[:3072]
            y = pip(t,height,.008*size,rng.uniform(.06,.26),.0017)
            y += .47*decay(t,.0015,.008*size)*band(rng,180,1390,-.35,len(t))
            point(pockets,at,y*strength(rng)*smooth((t[-1]-t)/.01),pan)
            at += rng.uniform(.004,.024)
            height /= w
    flow = unit(water)+.65*unit(pockets)
    flow *= amp(1.65*wander(rng,.34)+1.25*wander(rng,.98))[:,None]
    mix.layer("Gutter current",flow,(-33,-30,-38),((.22,.13),(.4,.26),.34),
              (3100,5600,1650),(.27,.14,.42),'road',(.72,1.81,-.36))

    # Landings follow detachments by the fall from z=2.53. Pauses between strings.
    for east, starts in enumerate((
            [.32,1.89,2.68,4.15,5.19,6.94,8.10,9.75,11.35,12.87,14.34],
            [-.48,1.02,2.55,3.62,5.95,7.32,8.67,10.55,12.19,13.74])):
        hits = np.zeros(N)
        for s in starts:
            at = s+np.sqrt(2*2.53/9.81)
            interval = rng.uniform(.077,.147)
            for _ in range(rng.integers(3,7)):
                size = rng.uniform(1.17,1.85)
                hz = rng.uniform(650,1590) if east else rng.uniform(920,2210)
                y = drop(rng,hz,size,1.03,4096)
                # Reflected spray, with a low iron response only by the grate.
                for k in range(rng.integers(2,6)):
                    scatter(y,rng.uniform(.002,.036),drop(rng,rng.uniform(1700,3700),
                            rng.uniform(.52,.91),.59,1024)*rng.uniform(.12,.36))
                if east:
                    t = T[:len(y)]
                    y += .27*pip(t,348,.02)+.21*pip(t,812,.014)+.12*pip(t,1657,.008)
                scatter(hits,at,y*strength(rng))
                at += interval*rng.uniform(.57,1.55)
                interval *= 1.1
        if east:
            mix.layer("East drops at grate",hits,(-42,-36,-45),((.21,.11),(.52,.36),.61),
                      (3300,7200,2300),(.49,.19,.38),'road',(1.13,2.95,-.56))
        else:
            mix.layer("West drops on stone",hits,(-41,-36,-44),((-.02,-.17),(-.09,-.32),-.44),
                      (3500,8500,2600),(.42,.18,.38),'road',(.3,-.37,-.27))


def outside(mix):
    rng = np.random.default_rng(701)
    air = field(rng, [(1,43,165,-.6),(.72,155,550,-.7),(.35,530,1700,-.65)],.38)
    air *= amp(2*wander(rng,1.2))[:,None]
    mix.layer("Town air",air,(-51,-53,-54),(0,0,0),(2400,1700,910),(.33,.4,.55),'road')
    rain = field(rng, [(.63,160,660,-.3),(.92,660,3300,-.55),(.51,2800,10100,-.35)],.15)
    rain = unit(rain)*.86 + .7*rain_grains(rng)
    rain *= amp(1.6*wander(rng,.71)+.65*wander(rng,.14)-2*change(2,14))[:,None]
    mix.layer("Drizzle on flags",rain,(-28,-34,-39),(0,.05,-.09),
              (11000,7400,3100),(.09,.14,.23),'road',(-1.34,-2.05,-1.24))


def spokes(mix):
    # The bicycle stays still. Thin steel takes only a fraction of the rain.
    rng = np.random.default_rng(321)
    frame = np.zeros(N)
    t = T[:6144]
    for when in (.54,.772,1.46,2.37,3.54,4.44,6.63,9.31,11.56,13.78):
        pitch = rng.uniform(.87,1.23)
        y = .66*drop(rng,2760,.81,.42)
        scatter(frame,when,y*strength(rng))
        ring = (.18*pip(t,567*pitch,.032) + .098*pip(t,1154*pitch,.022)
                + .24*pip(t,2554*pitch,.013) + .16*pip(t,3717*pitch,.008))
        scatter(frame,when,ring*strength(rng)*smooth((t[-1]-t)/.018))
        if rng.random()<.56:
            scatter(frame,when+rng.uniform(.048,.15),drop(rng,2980,.74,.41)*.45)
    frame *= amp(-12*change(1.3,4.85))
    mix.layer("Bicycle rim",frame,(-52,-54,-62),((-.19,-.87),-.83,-.72),
              (9300,2650,1150),(.11,.46,.65),'road')


def street_life(mix):
    # A loaded small engine passes the mouth of the next street. The wall takes
    # away its higher harmonics as it rounds the corner.
    rng = np.random.default_rng(618)
    rev = (57 + 13*change(.2,3.1) - 8.4*change(3.35,4.25)
           + 5.3*change(4.73,6.24) - 13*change(6.2,9.1))
    rev += 1.1*wander(rng,.27) + .39*wander(rng,.05)
    angle = TAU*np.cumsum(rev)/SR
    motor = sum(g*np.sin(angle*n+rng.uniform(0,TAU)) for n,g in
                ((.5,.23),(1,.88),(1.5,.19),(2,.72),(3,.43),(4,.29),(6,.21),(7,.09)))
    engine = motor*amp(wander(rng,.065)+1.4*wander(rng,.22))
    wet_road = .84*band(rng,60,284,-.6) + .46*band(rng,320,1300,-.78)
    passby = -6.8+7.5*change(.25,2.26)-4*change(3.6,5.24)-6.2*change(6.23,11.6)
    swish = amp(passby)*(engine + wet_road)
    mix.layer("Distant engine",swish,(-42,-48,-56),((.69,.39),(.26,.13),.05),
              (970,480,225),(.64,.92,1.12),'road')

    # Damp shirts taking up slack. The wind continues at the rail during S2.
    cotton = np.zeros(N)
    for start, length in ((.76,.63),(3.13,1.21),(5.87,.64),(9.3,.69),(12.68,.96)):
        t = T[:round(length*SR)]
        flap = band(rng,96,440,-.32,len(t))
        flap += .73*band(rng,650,3180,-.62,len(t))
        flap *= np.sin(np.pi*t/length)**2*amp(2.85*wander(rng,.061,t))
        for j in range(3):
            snap = band(rng,190,1470,-.6,8192)*decay(T[:8192],.009,.025)
            scatter(flap,rng.uniform(.19,.68)*length,snap*strength(rng)*1.91)
        scatter(cotton,start,flap*strength(rng))
    mix.layer("Balcony laundry",cotton,(-44,-49,-59),((-.23,-.31),-.44,-.64),
              (2950,2080,960),(.41,.5,.76),'road')

    # Shallow swing, one hook sticking a little before the other releases.
    hooks = np.zeros(N)
    for when in (.93,2.81,4.69,5.97,7.84,9.72,10.94,12.83,14.7):
        start = when+rng.uniform(-.041,.041)
        for side in range(2):
            duration = rng.uniform(.086,.226)
            t = T[:round(duration*SR)]
            load = np.sin(np.pi*t/duration)**1.6
            slip = amp(2.85*wander(rng,.009,t))
            metal = (710+285*side+40*wander(rng,.018,t)+rng.uniform(64,120)*load)
            phi = TAU*np.cumsum(metal)/SR
            rubbed = (.21*np.sin(phi)+.092*np.sin(2.02*phi)+.036*np.cos(3.14*phi))
            rubbed += .29*band(rng,960,2770,-.8,len(t))+.2*band(rng,245,680,-.4,len(t))
            event = load*slip*rubbed
            click = .42*pip(t,355,.021)+.32*pip(t,1310,.013)+.2*pip(t,2746,.009)
            click += band(rng,420,4600,-.42,len(t))*decay(t,.00064,.005)
            scatter(event,duration*.4,click)
            scatter(hooks,start,event*strength(rng)*smooth((t[-1]-t)/.004))
            start += rng.uniform(.029,.107)
    mix.layer("Sign hooks",hooks,(-54,-46,-51),((-.21,-.34),(-.34,-.54),-.78),
              (2100,5800,3100),(.48,.25,.37),'road',(-1.03,-1.14,.06))


def simmer(rng, small):
    # Separate the submerged roll, the surface film and air escaping from clusters.
    speed = 1.46 if small else 1
    body = .86*band(rng,77*speed,258*speed,-.34) + band(rng,290*speed,915*speed,-.55)
    activity = amp(2.4*wander(rng,.36) + 2*wander(rng,.062))
    vapour = band(rng,1020*speed,5840*speed,-.64)*amp(2.3*wander(rng,.61))
    bubbles = np.zeros(N)
    t = T[:4096]
    for start in spots(rng,7.2 if small else 15):
        base = rng.uniform(220.,620.)*speed
        depth = strength(rng)
        at = start
        for _ in range(rng.integers(2,7)):
            hz = base*rng.uniform(.67,1.5)
            tau = rng.uniform(.005,.017)*np.sqrt(380/hz)
            ts = pip(t,hz,tau,rng.uniform(.045,.31),.0014)
            ts += .76*decay(t,.0018,tau*.72)*band(rng,hz*.7,hz*2.8,-.5,len(t))
            y = pip(t, hz*rng.uniform(2.1,4.3),.003,.24)
            y += .58*decay(t,.0008,.003)*band(rng,1300,5700,-.4,len(t))
            scatter(ts,rng.uniform(.003,.018),y*rng.uniform(.16,.66))
            scatter(bubbles,at,ts*smooth((t[-1]-t)/.012)*depth*strength(rng))
            at += rng.uniform(.009,.041)
            base *= rng.uniform(.95,1.15)
    if small:
        return (.57*unit(body) + .41*unit(bubbles))*activity + .93*vapour
    return (.91*unit(body) + .85*unit(bubbles))*activity + .44*vapour


def kitchen(mix):
    left = ((-.12,-.22),(-.15,-.32),(-.47,-.49))
    mix.layer("Stockpot",simmer(np.random.default_rng(784),False),(-48,-37,-29),
              left,(1500,3200,8600),(.63,.43,.15),travel=(.6,1.5,-.15))
    mix.layer("Little pot",simmer(np.random.default_rng(1111),True),(-56,-42,-33),
              ((.16,.07),(.38,.28),(.64,.62)),(1350,4250,10800),(.65,.38,.11),travel=(.9,2.65,.27))

    rng = np.random.default_rng(829)
    draft = (.87*band(rng,51,188,-.45)+.52*band(rng,245,825,-.77))
    draft *= amp(2*wander(rng,.69)+1.2*wander(rng,.10))
    embers = np.zeros(N)
    t = T[:4096]
    for at in spots(rng,2.3):
        # A fracture in the coal, then smaller grains settling against the grate.
        level = strength(rng)
        for k in range(rng.integers(1,5)):
            pitch = rng.uniform(.71,1.45)
            fracture = band(rng,1250,9250,-.32,len(t))*decay(t,.00034,.00186)
            fracture += .51*band(rng,260,1500,-.3,len(t))*decay(t,.0005,.004)
            fracture += .32*pip(t,586*pitch,.006)+.14*pip(t,2200*pitch,.0031)
            fracture += .14*pip(t,318,.012)
            scatter(embers,at,level*fracture*smooth((t[-1]-t)/.007))
            at += rng.uniform(.009,.091)
            level *= rng.uniform(.35,.81)
    coals = unit(draft) + .42*unit(embers)
    mix.layer("Coal range",coals,(-58,-46,-38),left,(1220,3850,9700),(.61,.47,.19))

    # Still hot, no boil or moving cutlery at the bowl. A barely audible wet slip.
    film = np.zeros(N)
    t = T[:9600]
    for at in (.74,3.44,6.81,9.22,10.87,11.23,12.66,13.39):
        hz = rng.uniform(1450,2750)
        film_noise = band(rng,750,4600,-.77,len(t))*decay(t,.014,.032)
        event = film_noise*.15
        for k in range(rng.integers(2,5)):
            pin = .37*pip(t,hz*rng.uniform(.78,1.18),.004,.12,.001)
            pin += .13*band(rng,830,7900,-.36,len(t))*decay(t,.0008,.004)
            pin += .023*pip(t,3280,.013)
            scatter(event,rng.uniform(.014,.107),pin*strength(rng))
        scatter(film,at,event*smooth((t[-1]-t)/.012)*strength(rng))
    mix.layer("Wet rim",film,(-78,-68,-52),((.03,-.05),(.1,-.05),-.13),
              (900,2100,11200),(.7,.42,.046))


def machines(mix):
    rng = np.random.default_rng(422)
    # Three blades passing a guard. A slight bearing wobble rides on the slow drift.
    turns = TAU*np.cumsum(9.1+.34*wander(rng,.88)+.075*wander(rng,.18))/SR
    hum = sum(a*np.sin(TAU*f*T+offset) for a,f,offset in
              ((.51,50.,1.8),(.29,49.62,.4),(.57,100.,.2),(.29,100.33,2.7),
               (.17,199.87,1.),(.05,300.21,.2)))
    whir = (band(rng,89,325,-.5) + .57*band(rng,470,1450,-.54))
    whir *= (1+.18*np.sin(3*turns)+.12*np.sin(turns)+.065*np.cos(6*turns))
    grille = band(rng,1380,3100,-.2)*np.exp(4*(np.cos(turns)-1))
    fan = (.94*whir+.88*hum+.42*grille)*amp(1.35*wander(rng,.95))
    mix.layer("Exhaust fan",fan,(-55,-43,-38),((.09,-.06),(.05,-.09),-.08),
              (980,1860,2600),(.79,.59,.49))

    # Through a small loudspeaker, variable tuning static and short contact noises.
    hiss = band(rng,460,3290,-.14)+.6*band(rng,1140,2080,-.1)
    hiss *= amp(1.55*wander(rng,.27)+2*wander(rng,.062))
    contact = np.zeros(N)
    for at in (1.93,3.18,4.2,6.29,8.74,9.22,10.77,12.44,13.61,13.89,14.16):
        for k in range(rng.integers(2,6)):
            y = band(rng,730,3550,-.42,2048)*decay(T[:2048],.00054,.006)
            scatter(contact,at,y*strength(rng))
            at += rng.uniform(.006,.039)
    radio = (hiss+contact*2.4)*amp(5.2*change(11.7,13.66)-6.3*change(13.98,14.53))
    mix.layer("Receiver hiss",radio,(-63,-52,-45),((.11,.05),(.24,.14),.24),
              (1190,2100,3550),(.77,.56,.34),travel=(.7,1.6,.09))


def bridge():
    # The next scene starts on index zero. Use integer cycles for the shared part.
    t = (np.arange(N)-N)/SR
    phase = 880*t + 2.4*np.minimum(t+.5,0.)**2
    signal = PEAK*change(13.78,14.5)*np.sin(TAU*phase)
    return np.repeat(signal[:,None], 2, axis=1)


def db(x):
    if x == 0:
        return '−∞'
    return f'{20*np.log10(x):.2f}'


def energy(x):
    # Sum stereo powers before dividing, with single weight at DC and Nyquist.
    freq = np.fft.rfftfreq(len(x),1/SR)
    p = np.sum(np.abs(np.fft.rfft(x,axis=0))**2,axis=1)
    p[1:-1] *= 2
    a, b = np.searchsorted(freq,[200,2000],side='left')
    b += int(freq[b]==2000)
    return 100*np.array([p[:a].sum(),p[a:b].sum(),p[b:].sum()])/p.sum()


def measurements(path, levels):
    with wave.open(str(path),'rb') as w:
        assert w.getparams()[:5] == (2,2,SR,N,'NONE')
        x = np.frombuffer(w.readframes(N),dtype='<i2').reshape(N,2)/32768.
    peak = np.abs(x).max()
    corr = np.corrcoef(x.T)[0,1]
    assert peak < amp(-3) and -.2 < corr < .9
    assert np.all(np.any(x.reshape(-1,SR//100,2)!=0,axis=(1,2)))
    assert not np.any(x[0])
    assert np.all(x[-1]==np.rint(-PEAK*np.sin(TAU*880/SR)*32768)/32768)
    # Fourfold Fourier interpolation checks headroom between PCM samples.
    interpeak = 0.
    for ear in x.T:
        freq = np.fft.rfft(ear)
        freq[-1] *= .5
        interpeak = max(interpeak, np.abs(4*np.fft.irfft(freq,n=4*N)).max())
    assert interpeak < amp(-3)

    rows = [
        '## Measurements from ambience.wav',
        '',
        f'{N/SR:.3f} seconds at {SR:,} Hz, stereo signed 16-bit PCM. '
        f'{N:,} sample frames, {N:,} samples per channel, {2*N:,} samples in all. '
        'Every 10 ms block contains signal.',
        '',
        f'Peak **{db(peak)} dBFS** ({peak:.6f} full scale), RMS **{db(rms(x))} dBFS** '
        f'({rms(x):.6f} full scale). The 4× interpolated peak is {db(interpeak)} dBFS. '
        f'Left/right correlation is **{corr:.4f}**. The mono average measures '
        f'{db(rms(x.mean(axis=1)))} dBFS RMS.',
        '',
        'Peak takes the larger absolute sample across both channels. RMS averages the '
        'squared samples of both channels before taking the root. Full scale is 32,768.',
        '',
        '| Seconds | Peak dBFS | RMS dBFS |',
        '|---|---:|---:|']
    for sec,y in enumerate(np.split(x,15)):
        rows.append(f'| {sec}–{sec+1} | {db(np.abs(y).max())} | {db(rms(y))} |')
    rows += ['', '### Layer RMS in dBFS', '',
        'Values include panning, distance filtering, reflections, fades and master gain. '
        'Each layer is measured separately just before summing to 16-bit PCM. '
        'The two receiver rows separate the hiss from the calibrated tone.',
        '',
        '| Layer | S1 | S2 | S3 |',
        '|---|---:|---:|---:|']
    for name, value in levels.items():
        rows.append('| '+name+' | '+' | '.join(map(db,value))+' |')
    rows += ['', '### Energy by band and stereo balance', '',
        'Both channels contribute to the power spectrum. The middle band includes both boundary frequencies.',
        '',
        '| Span | Below 200 Hz | 200 Hz–2 kHz | Above 2 kHz | L/R correlation |',
        '|---|---:|---:|---:|---:|']
    for label,y in zip(('Full','S1','S2','S3'),[x]+np.split(x,3)):
        bands = ' | '.join(f'{v:.2f}%' for v in energy(y))
        rows.append(f'| {label} | {bands} | {np.corrcoef(y.T)[0,1]:.4f} |')
    rows += ['', '### Edit checks', '',
        'Each 50 ms crossfade spans 1,200 samples per side of the cut. '
        'The table measures absolute steps between consecutive samples in the same channel. '
        'The offset marks the earlier sample of the largest step in the ±100 ms window.',
        '',
        '| Cut | Window maximum (full scale) | PCM counts | Channel | Offset | Step at cut (full scale) |',
        '|---|---:|---:|---|---:|---:|']
    for sec in (5,10):
        k = sec*SR
        h = SR//10
        delta = np.abs(np.diff(x[k-h:k+h+1],axis=0))
        dt,ear = np.unravel_index(delta.argmax(),delta.shape)
        jump = delta[dt,ear]
        edge = np.abs(x[k]-x[k-1]).max()
        rows.append(f'| {sec} s | {jump:.6f} | {round(32768*jump)} | {"LR"[ear]} | '
                    f'{(dt-h)*1000/SR:+.2f} ms | {edge:.6f} |')
    rows += ['',f'The final sample is {round(x[-1,0]*32768)} counts on both channels. '
             'The next sample on the shared oscillator is zero with positive slope.', '']
    return '\n'.join(rows)


def publish(mix):
    path = ROOT/'ambience.wav'
    tmp = path.with_suffix('.wav.tmp')
    x = mix.sum * FADE[:,None]
    gain = min(amp(-23.5)/rms(x),amp(-4.3)/np.abs(x).max())
    carrier = bridge()
    reference = PEAK*np.sin(TAU*880*np.arange(SR//2)/SR)
    assert np.max(np.abs(carrier[-SR//2:]-reference[:,None])) < 1e-11
    levels = {k:v*gain for k,v in mix.levels.items()}
    levels['Radio whistle'] = shot_rms(carrier)
    out = x*gain + carrier
    assert np.abs(out).max() < amp(-3)
    data = np.rint(out*32768).astype('<i2')
    with wave.open(str(tmp),'wb') as w:
        w.setparams((2,2,SR,N,'NONE','not compressed'))
        w.writeframes(data.tobytes())
    report = measurements(tmp,levels)
    tmp.replace(path)
    notes = ROOT/'SOUNDNOTES.md'
    if notes.exists():
        prefix = notes.read_text(encoding='utf-8').partition('## Measurements from ambience.wav')[0]
        update = notes.with_suffix('.md.tmp')
        update.write_text(prefix.rstrip()+'\n\n'+report,encoding='utf-8')
        update.replace(notes)
    print(path)
    print(report)


def main():
    mix=Mix()
    outside(mix)
    tin(mix)
    runoff(mix)
    spokes(mix)
    street_life(mix)
    kitchen(mix)
    machines(mix)
    publish(mix)


if __name__=='__main__':
    main()
