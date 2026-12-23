"""Pad 39A, scene B. Offline stereo synthesis. Run with Blender's standalone Python.

All launch cues are in range seconds, all acoustic waveforms in playback seconds.
No recordings, score, plug-ins, scene imports, or resources outside this directory.
"""
from pathlib import Path
import math
import random
import wave

import numpy as np

OUT = Path(__file__).resolve().parent
SR = 48000
N = 20458 * SR // 1000        # Requested audio length, 16 samples shy of 491/24
CUTS = np.array([0, 70, 158, 263, 333, 403, 491]) * (SR // 24)
CUTS[-1] = N
FIRST_T = [-8.9, -6.45, -3.8625, -2.22, -.46, -.06]
CAM_FPS = [144, 35, 64, 40, 180, 50]
FADE = 1152                   # Half a 48 ms overlap
PAD = SR // 2                 # Handles for sound in flight, reflections and tails
TAU = math.tau
C = 343.
# From shared.F1_START, F1_GLOW and SV_F1_XY, engine numbers 1,2,3,4,5
COMMAND = (-6.1, -5.9, -6.1, -6., -6.4)
GLOW = (-4.6, -4.4, -4.6, -4.5, -4.9)
BELL_XY = np.array([[1,1],[-1,1],[-1,-1],[1,-1],[0,0]]) * (4.6215 / math.sqrt(2))
CAMERA = [(6.29,.26,-2.195), (9.4,-.3,-10.485), (345.5,-193.5,-21.475),
          (342.95,-198.,-21.5), (6.355,-.315,-.945), (6.845,-3.98,6.19)]
PAN = [(-.02,-.36,-.67,-.55,-.4), (.38,.23,-.24,-.41,0),
       (.07,.025,-.07,-.035,0), (.04,.015,-.04,-.025,0),
       (.08,-.32,-.64,-.57,-.35), (.02,-.39,-.59,-.34,-.31)]
TRACKS = [
    'Cape air', 'Upper relief vent', 'Deflector spray', 'Steel knocks and vibration', 'Igniters and flecks',
    'Turbines and exhaust film', 'F-1 cores', 'Fireball and downdraught', 'Pressure crackle',
    'South discharge', 'North discharge', 'Ice on steel', 'Jaw release',
    'Draw pins', 'Carrier and hose'
]


def samples(t):
    return round(SR*t)


def dbgain(db):
    return 10.**(db/20.)


def rms(x):
    return np.sqrt(np.mean(x*x))


def unit(x):
    return x / max(1e-14, rms(x))


def ease(x):
    u = np.clip(x, 0., 1.)
    return u*u*(3.-2.*u)


def up(t, a, b):
    return ease((t-a)/(b-a))


def hill(t, at, left, right):
    return np.exp(-.5*((t-at)/np.where(t < at, left, right))**2)


def noise(rng, n, low, high, color=.35, poles=3):
    """A fresh stationary draw from a smooth band spectrum, at unit RMS."""
    m = 1 << (n-1).bit_length()
    f = np.arange(m//2+1)*(SR/m)
    f[0] = .01
    shape = (f/low)**(-color) / np.sqrt((1+(low/f)**(2*poles)) *
                                         (1+(f/high)**(2*poles)))
    z = rng.standard_normal((2,len(f)))
    y = np.fft.irfft((z[0]+1j*z[1])*shape)
    return unit(y[:n])


def wander(rng, n, hz):
    """Smooth aperiodic randomness. Several time scales can drive one sound."""
    s = np.arange(n)*(hz/SR) + rng.random()
    k = s.astype(np.int32)
    a = rng.uniform(-1, 1, k[-1]+2)
    return a[k]+(a[k+1]-a[k])*ease(s-k)


def scatter(rng, start, end, rate):
    t = start
    while True:
        t += (.18 + .82*rng.exponential()) / rate
        if t >= end:
            return
        yield t


def ring(rng, base, decay, attack=.00055, bite=.28):
    """Short excitation of a lossy casting or plate with inharmonic modes."""
    n = samples(6*decay)
    t = np.arange(n)/SR
    a = up(t, 0, attack)
    x = np.zeros(n)
    for h,w,length in ((1,.68,1), (1.63,.41,.69), (2.77,.36,.92), (4.39,.25,.43),
                       (7.63,.18,.35), (11.46,.15,.22), (17.21,.085,.21)):
        f = base * h * rng.uniform(.965, 1.035)
        if f < 12500:
            x += w*np.exp(-t/(length*decay))*np.sin(TAU*f*t + rng.uniform(-.7,.7))
    x += bite * np.exp(-t/(.145*decay)) * noise(rng,n,max(280,base*.6),7920,.12)
    return a*x*up(t, 6*decay, 5.4*decay)


def event(dst, at, x, pan, gain=1., itd=.00029):
    """Place mono signal at a time in the shot, with ILD and arrival-time cue."""
    start = PAD+samples(at)
    delay = round(pan*SR*itd)
    for c,side in enumerate((-1,1)):
        i = start+max(0, -side*delay)
        a,b = max(0,i), min(i+len(x), len(dst))
        if b > a:
            dst[a:b,c] += gain*math.sqrt(1+side*pan)*x[a-i:b-i]


def diffuse(rng, n, lo, hi, width, color=.35):
    mid = noise(rng,n,lo,hi,color)
    side = width*noise(rng,n,lo,hi,color)
    return np.column_stack((mid+side, mid-side))/math.hypot(1., width)


class View:
    """Stereo perspective at one camera, including reflections and their decay."""
    def __init__(self, j):
        self.j = j
        self.s = j+1
        self.start,self.end = map(int,CUTS[j:j+2])
        self.dur = (self.end-self.start)/SR
        self.n = self.end-self.start+2*PAD
        self.t = (np.arange(self.n)-PAD)/SR
        self.slow = CAM_FPS[j]/24
        self.T = FIRST_T[j]+self.t/self.slow
        self.far = self.s in (3,4)
        x,y,z = CAMERA[j]
        self.dist = np.sqrt(np.sum((BELL_XY-(x,y))**2,axis=1)+z*z)
        self.pan = PAN[j]
        self.lag = 1.2 if self.far else self.dist[4]/C
        self.emit = self.T-self.lag
        self.buffers = {}
        self.reflections()

    def rng(self, group):
        return np.random.default_rng([5061107, self.s, group])

    def when(self, T):
        return (T-FIRST_T[self.j])*self.slow

    def blank(self):
        return np.zeros((self.n,2))

    def reflections(self):
        # First returns via steel walls, overhang or ground, lengths in metres.
        r = self.rng(0)
        paths,tail,top = [
            ([2.6,5.1,9.4,14.1,18.2,28.1],.074,5800),
            ([3.7,8.6,11.3,17.,24.7,34.6],.097,4600),
            ([3.2,18.8,32.,53.,90.],.132,1810),
            ([3.8,16.9,37.,51.,85.],.145,1560),
            ([2.4,5.7,10.8,13.2,19.1],.062,5900),
            ([2.9,7.9,13.3,21.4,31.8],.068,4350)][self.j]
        n = samples(5*tail)
        self.m = 1 << (self.n+n-1).bit_length()
        f = np.fft.rfftfreq(self.m,1./SR)
        # Early specular returns and independently damped later scattering.
        self.ir = []
        for c in range(2):
            ir = np.zeros(n)
            for k,d in enumerate(paths):
                j = samples((d+r.uniform(-.78,.78))/C)
                ir[j] = r.uniform(.69,1)*(-1 if (c+2*k)%5==2 else 1)*.80**k
            t = np.arange(n)/SR
            diffuse_ir = (up(t,.016,.054)*np.exp(-t/tail)*r.standard_normal(n))
            h = np.fft.rfft(ir,self.m)/(1+1j*f/top)**2
            h += np.fft.rfft(diffuse_ir,self.m)*.050/(1+1j*f/(top*.42))**2
            # Restrict the response to the physical path interval, including
            # after filtering. This also removes numerical wrap-around of the
            # FFT filter ahead of a mechanical hit.
            ir = np.fft.irfft(h)[:n]
            ir[:samples((min(paths)-.82)/C)] = 0.
            ir[-960:] *= up(np.arange(960),959,0)
            self.ir.append(np.fft.rfft(ir,self.m))

    def send(self, key, x, wet=.0):
        # wet is return RMS / source RMS. No feedback or cyclic convolution.
        if wet and np.any(x):
            a = np.fft.rfft(x.mean(axis=1),self.m)
            y = np.column_stack([np.fft.irfft(a*h)[:self.n] for h in self.ir])
            y[np.abs(y) < 1e-13] = 0.
            x += y * (wet*rms(x)/max(rms(y),1.e-12))
        # Remove vanishing Gaussian tails well below the file's noise floor.
        x[np.abs(x)<1e-13] = 0.
        self.buffers[TRACKS[key]] = x

    def cut(self, stems):
        start = max(0,self.start-FADE)
        end = min(N,self.end+FADE)
        idx = np.arange(start,end)
        weight = np.ones(len(idx))
        if self.start:
            weight *= np.sin(.25*TAU*up(idx,self.start-FADE,self.start+FADE))
        if self.end<N:
            weight *= np.cos(.25*TAU*up(idx,self.end-FADE,self.end+FADE))
        for name,x in self.buffers.items():
            stems[name][start:end] += x[PAD+idx-self.start]*weight[:,None]


def surroundings(v):
    j,n,t,T = v.j,v.n,v.t,v.T
    # Wind against openings and scrub. The more exposed sites have a little
    # more edge. Both ends have full handles, like a piece of a longer reel.
    r = v.rng(1)
    soft = diffuse(r,n,61,432,.49,.63)
    gust = diffuse(r,n,290,2560 if v.far else 1620,.85,.78)
    curve = dbgain(2.4*wander(r,n,.86)+1.1*wander(r,n,3.1))
    air = soft+.42*gust*curve[:,None]
    v.send(0,air*curve[:,None]*[.0135,.0135,.017,.036,.041,.035][j])
    # Thin upper relief carried into B, mostly screened by the body.
    r = v.rng(2)
    x = v.blank()
    hiss = (.82*noise(r,n,741,3960 if v.far else 8180,.24)
            + .29*noise(r,n,1644,2168,.31,6)+.36*noise(r,n,317,1246))
    env = dbgain(1.9*wander(r,n,1.3)+1.6*wander(r,n,7.2))
    env *= 1.-up(T-([86,95,414,414,86,79][j]/C),.45,.75)
    if v.s==1:
        # Keep A's running hiss at the join. As the foreground fills, leave
        # the faint, screened part of that high vent behind the hot grains.
        env *= 1.-.51*up(t,.085,.49)
    event(x,-.5,hiss*env,[.32,.48,.10,.14,.36,.29][j],
          [.089,.027,.008,.005,.016,.019][j])
    v.send(1,x,.55)

    # Two rows of deflector heads. Turbulence over the lip, beads on the liner.
    r = v.rng(3)
    x = v.blank()
    for p in [-.63,.48]:
        w = (.46*noise(r,n,123,606,.1)+.55*noise(r,n,471,2450,.49)
             +(.08 if v.far else .52)*noise(r,n,1628,7860,.77))
        amp = dbgain(2.9*wander(r,n,1.4)+1.6*wander(r,n,14)+1.8*wander(r,n,37))
        event(x,-.5,w*amp,p if not v.far else .08*p,.71)
    if v.s <= 2:
        for at in scatter(r,-.22,v.dur+.12,9 if v.s==1 else 29):
            f = r.uniform(740,2690)
            life = r.uniform(.0035,.012)
            a = np.arange(samples(life*6))/SR
            y = np.sin(TAU*f*(a+7*a*a))*np.exp(-a/life)
            y += .51*noise(r,len(y),1200,6800,.09)*np.exp(-2.*a/life)
            event(x,at,up(a,0,.00043)*y,r.uniform(-.83,.83),r.uniform(.94,1.86))
    if v.s==2:
        # Intermittent sheets, then the finer hiss of water struck by hot gas.
        for at,p in [(.32,-.63),(1.19,.56),(1.84,-.35),(1.97,-.18)]:
            y = noise(r,n,982,6140,.56)*hill(t,at,.023,.071)
            event(x,-.5,y,p,.60)
    if v.s in (2,3):
        steam = hill(v.emit,-4.24,.135,.236)
        wash = diffuse(r,n,356,1590 if v.far else 4120,.45,.81)
        x += wash*(steam*(2.37 if v.far else .72))[:,None]
    if v.s==2:
        x *= (1.-.14*up(v.emit,-4.98,-4.40))[:,None]
    v.send(2,x*[.080,.139,.020,.015,.019,.016][j], [.46,.32,.68,.66,.53,.48][j])


def transmission(v):
    # Contacts come through the common steel before the airborne discharge.
    if v.far:
        return
    r = v.rng(4)
    x = v.blank()
    if v.s==1:
        for t,p,g in [(.007,.03,.69),(.021,-.27,.42),(.047,-.57,.27),(.083,-.17,.22)]:
            event(x,t,ring(r,r.uniform(87,116),.113,.0017),p,g)
            event(x,t+.003,ring(r,302,.067),p,.46*g)
        # Low, hollow response of the common steel box to the igniters.
        event(x,.013,ring(r,57,.195,.0026,.09),-.14,.63)
        shell = .89*noise(r,v.n,82,218,.4)+.50*noise(r,v.n,274,512,.7)
        env = up(v.t,.036,.109)*(.18+.82*np.exp(-np.maximum(v.t-.27,0)/.54))
        event(x,-.5,shell*env,.09,.141)
    if v.s==2:
        for i in (4,0,2,3,1):
            at = v.when(COMMAND[i]+v.dist[i]/4520.)
            p = v.pan[i]
            event(x,at,ring(r,119,.095,.00095,.31),p,.83 if i==4 else .64)
            event(x,at+.011,ring(r,271,.094,.00071,.26),p,.37)
            event(x,at+r.uniform(.048,.087),ring(r,178,.051),p,.22)
    if v.s>=5:
        # Bracket and wall buzzing under load, intermittent contact chatter.
        strain = (noise(r,v.n,75,118,.2,7)+.48*noise(r,v.n,271,356,.25,7)
                  +.23*noise(r,v.n,818,1110,.08,5))
        level = (.162 if v.s==5 else .108)*dbgain(3*wander(r,v.n,4.2))
        event(x,-.5,strain*level,.43)
        for at in scatter(r,-.25,v.dur+.1,9):
            for d in np.cumsum(r.uniform(.004,.024,r.integers(2,6))):
                event(x,at+d,ring(r,r.uniform(184,323),.022,.00047),
                      r.uniform(.18,.72),r.uniform(.14,.27))
    v.send(3,x,[.49,.45,0,0,.24,.19][v.j])


def spark_paths(v):
    """First F-1 of shared.igniters and _specks, default seed.

    Reconstruct the two sprays without a Blender import. Grains receive one
    shared camera clock. Both the sound path and the pan change during flight.
    """
    r = random.Random(506+703)
    cam = np.array(CAMERA[v.j])
    x,y = BELL_XY[0]
    right = np.array([y-cam[1],cam[0]-x,0])
    right /= np.linalg.norm(right)
    for j in range(88):
        a = (.07+j%2)*math.pi
        p = (x+1.62*math.cos(a),y+1.62*math.sin(a),.18)
        b = a+math.pi+r.uniform(-1.01,1.01)
        side = r.uniform(3.,15.)
        vel = np.array([math.cos(b)*side,math.sin(b)*side,r.uniform(-21.,-5.)])
        birth = r.uniform(.006,.215)
        radius = r.uniform(.0027,.0102)
        drag,life = r.uniform(1.,4.6),r.uniform(.13,.48)
        r.choice(range(3))  # material draw in the geometry generator
        u = np.minimum(np.arange(math.ceil(life*120)+1)/120.,life)
        terminal = np.array([0.,0.,-9.80665])/drag
        pos = p+terminal*u[:,None]+(vel-terminal)*(-np.expm1(-u[:,None]*drag)/drag)
        hit = np.flatnonzero((np.abs(pos[:,:2]).max(axis=1)>6.816)|(pos[:,2]<-4.82))
        if hit.size:
            u,pos = u[:hit[0]+1],pos[:hit[0]+1]
        dist = np.linalg.norm(pos-cam,axis=1)
        pan = np.clip((pos-cam)@right*2.56/dist,-.84,.84)
        yield v.slow*(birth+u+dist/C),dist,pan,radius/.008


def sputter(r, life, center):
    """A little tearing of hot gas with a short, asymmetric pressure pulse."""
    a = np.arange(samples(life*6))/SR
    y = noise(r,len(a),center*.37,center*1.8,.10,4)
    y += .61*noise(r,len(a),center*.84,center*1.07,.3,7)
    y *= (.64+.46*wander(r,len(a),391))*np.exp(-a/life)
    h = a/(.19*life)
    y += 1.65*(1.-h)*np.exp(-h)
    return y*up(a,0,.00017)*up(a,6*life,5.2*life)


def igniters(v):
    if v.s>2:
        return
    r = v.rng(5)
    n,t = v.n,v.t
    x = v.blank()
    if v.s==1:
        # Two opposed jets inside the near bell, then a more distant answer.
        # The continuous component ends as the extension charges burn out.
        for p,start,bloom,g in [(.64,.076,.53,.94),(-.60,.091,1.04,.99),
                                (-.69,.136,.76,.46)]:
            a = t-start
            env = up(a,0,.012)*(.37*np.exp(-np.maximum(a,0)/.062)
                    +.061*up(a,1.67,1.06)+.129*hill(t,bloom,.118,.196))
            spurt = dbgain(3.3*wander(r,n,6.1)+2.2*wander(r,n,44.))
            jet = noise(r,n,308,2860,.61)+.36*noise(r,n,1910,7330,.54)
            event(x,-.5,jet*spurt*env,p,g)

        # Individual grains pop in short clumps. The last ones approach
        # the lens after the two continuous streams have already stopped.
        for arrival,dist,pan,size in spark_paths(v):
            for start in scatter(r,arrival[0],min(arrival[-1],v.dur+.08),1.22):
                at = start
                level = r.uniform(.19,.372)*size**.8
                for _ in range(r.integers(1,5)):
                    if at>arrival[-1]:
                        break
                    d = np.interp(at,arrival,dist)
                    p = np.interp(at,arrival,pan)
                    pop = sputter(r,r.uniform(.0011,.0047),r.uniform(1730,4910))
                    event(x,at,pop,p,level*4.48/d)
                    at += r.uniform(.002,.015)
                    level *= r.uniform(.61,1.04)
    else:
        for i,e in enumerate(GLOW):
            for at in scatter(r,v.when(e+.04),v.dur+.1,12):
                event(x,at,ring(r,r.uniform(810,2138),.009,.00027,.51),
                      v.pan[i]+r.uniform(-.19,.19),r.uniform(.134,.252))
    v.send(4,x,.28 if v.s==1 else .45)


def steepen(x, advance, spread):
    """Nonlinear propagation of one pressure trace.

    In retarded time, compressions outrun rarefactions. Use the Hopf–Lax
    solution of inviscid Burgers flow on -pressure. Maximising the integrated
    pressure less a quadratic travel cost resolves crossing characteristics
    into shock fronts. Advance is in samples per unit of pressure, spread
    is the final loss of sharpness in samples. Both are sound design controls.
    """
    radius = math.ceil(advance*peak(x))+1
    integral = np.cumsum(np.pad(x, radius, mode='edge'))
    envelope = integral[radius:radius+len(x)].copy()
    for i in range(-radius,radius+1):
        src = integral[radius+i:radius+i+len(x)]
        np.maximum(envelope,src-i*i/(2*advance),out=envelope)
    p = np.diff(envelope,prepend=envelope[0])
    w = np.exp(-.5*(np.arange(-16,17)/spread)**2)
    return np.convolve(p,w/w.sum(),mode='same')


def shear_envelope(cores):
    """Short, uneven bursts from compression fronts reaching the near lip.

    Take the energy in the steep positive edges of the actual pressure
    trace. Use a fast attack and a longer decay for gas entrained behind
    them. Both ears pick up the same disturbance.
    """
    slope = np.diff(cores,axis=0,prepend=cores[:1])
    edge = np.maximum(0.,slope/rms(slope)-1.35)
    power = (edge**2).mean(axis=1)
    t = np.arange(samples(.086))/SR
    impulse = up(t,0,.0014)*np.exp(-t/.010)*up(t,.086,.078)
    m = 1 << (len(power)+len(t)-1).bit_length()
    wake = np.fft.irfft(np.fft.rfft(power,m)*np.fft.rfft(impulse,m))
    return unit(.14+np.tanh(.59*unit(wake[:len(power)])))


def lightoff(v, turbines, i, weight):
    """First turbulent discharge across one dark lip, heard below the slab."""
    r = v.rng(620+i)
    start = v.when(GLOW[i]+v.dist[i]/C)
    # Broad low flutter, then shorter eddies tearing free of the extension.
    # Engines 1 and 3 light together but have different paths to the mount.
    length = r.uniform(.053,.088)
    a = np.arange(samples(5*length))/SR
    scale = r.uniform(.86,1.16)
    front = noise(r,len(a),134*scale,456*scale,.23,5)
    edge = noise(r,len(a),535*scale,2120*scale,.55,4)
    surge = up(a,0,r.uniform(.008,.023))*np.exp(-a/length)
    roll = hill(a,r.uniform(.032,.052),.014,.027)
    spit = dbgain(3.2*wander(r,len(a),44.)+1.8*wander(r,len(a),116.))
    y = (.91*front*surge+edge*(.56*surge+.33*roll))*spit
    y *= up(a,5*length,4*length)
    # The edge is less diffuse than the low roar reflected off the wedge.
    # Balance the two rear bells against the longer path across the well.
    gain = (.64,.98,.76,.81,.68)[i]
    event(turbines,start,y,1.67*v.pan[i],gain*weight)


def engines(v):
    if v.s == 1:
        return
    j,n = v.j,v.n
    r = v.rng(6)
    turbines = v.blank()
    cores = v.blank()
    weight = 1./v.dist**.79
    if v.s == 5:
        weight[0] *= 1.40
    weight /= np.linalg.norm(weight)
    # Nearby jets share loading against the deflector. At a distance the
    # separate arrival paths smooth most of these fast pressure variations.
    q = v.rng(61)
    load = dbgain((.84 if v.far else 1.68)*wander(q,n,3.25)
                  +(.74 if v.far else 1.04)*wander(q,n,8.8))
    v.load = load
    # Each engine has its own pump start, hot turbine flow and main pressure.
    # The banks are heard almost as a point at the metric sites.
    for i in (4,0,2,3,1):
        path = v.dist[i]/C if not v.far else 1.2+(v.dist[i]-396.6)/C
        t = v.T-path
        spin = t-COMMAND[i]
        glow = t-GLOW[i]
        main = t-(-3.62+(COMMAND[i]+6.4)*.46)
        pan = v.pan[i]
        # Unsteady shaft and blade partials lost in a broadening rush of gas.
        speed = .2+.8*up(spin,-.15,2.56)
        f = r.uniform(84.,96.)*speed*(1+.035*wander(r,n,4.61)+.018*wander(r,n,27.))
        ph = (TAU/SR)*np.cumsum(f)
        shaft = (.47*np.sin(ph)+.31*np.sin(ph*2.013)+.20*np.sin(ph*5.118))
        shaft += .64*noise(r,n,155,682,.65)
        op = up(spin,0,.09)*(.66+.34*speed+.82*hill(spin,.066,.036,.18))
        val = op*(1.-.79*up(glow,-.22,.97))
        gas = (.45*noise(r,n,293,871,.14)+noise(r,n,553,2680,.68)
                +(.13 if v.far else .57)*noise(r,n,2140,7940,.75))
        flow = (.25*op+.54*up(glow,-.1,.48)+.35*up(main,0,1.5))
        flow *= dbgain(1.57*wander(r,n,2.8)+2.41*wander(r,n,13.9))
        drive = [0,.18,.066,.049,.191,.106][j]
        if v.s==6:    # changing shadow of the shoe and skirt
            drive *= .88+.25*up(v.T,.67,1.50)
        event(turbines,-.5,drive*(shaft*val+gas*flow*load),pan,weight[i])
        if v.s==2:
            lightoff(v,turbines,i,weight[i])

        # A broad, low pressure maximum, irregular entrainment and a smaller
        # faster motion at the turbulent edge. No fixed engine bass tone.
        start = up(glow,0,.145)
        power = start*(.14+.18*up(glow,.05,.74)+.117*hill(glow,.103,.042,.162))
        # Brief distinct blows in the throat before the five streams merge.
        power += up(glow,0,.027)*hill(glow,.048,.025,.071)*(.16 if v.far else .39)
        power += .26*up(main,-.025,.32)+.42*up(main,.17,1.6)
        surge = dbgain(1.85*wander(r,n,2.2)+1.75*wander(r,n,7.7)+1.41*wander(r,n,24))
        buff = noise(r,n,31,111,.37,4)
        body = noise(r,n,87,316,.79)
        rip = noise(r,n,274,1090 if v.far else 1630,.89)
        pressure = .70*buff+.61*body+(.23 if v.far else .365)*rip
        pressure *= surge*load
        # Steep compression fronts carry more energy than rarefactions.
        pressure += .095*(pressure*pressure-1.)
        drive = [0,1.18,.84,.553,1.,.84][j]
        if v.s==6:
            drive *= .84+.25*up(v.T,.50,1.41)
        event(cores,-.5,drive*power*pressure,pan,weight[i])

    if v.s>=3:
        # High-pressure core alone. Preserve air, turbine detail and all
        # mechanical attacks on separate paths.
        advance,spread = [(42,2.8),(42,2.8),(21,1.75),(27,2.68)][v.s-3]
        for c in (0,1):
            channel = cores[:,c]
            channel[:] = unit(steepen(channel,advance,spread))*rms(channel)
    if v.s==5:
        v.shear = shear_envelope(cores)
        turbines *= (.79*v.shear)[:,None]
    v.send(5,turbines,[0,.36,.68,.63,.28,.34][j])
    v.send(6,cores,[0,.38,.56,.60,.33,.39][j])


def fireball(v):
    if not v.far:
        return
    r = v.rng(7)
    n,t = v.n,v.emit
    x = v.blank()
    # Three overlapping rolls of different scale. The first dark puff, the
    # large orange heads and their retreat are all retarded by the same path.
    for pan,e,scale in [(-.17,-3.58,.25),(.16,-3.29,.45),(-.11,-3.064,.54)]:
        front = up(t,e-.035,e+.042)*np.exp(-np.maximum(0,t-e)/.263)
        bloat = hill(t,e+.124,.11,.194)
        bloat *= up(t,e-.046,e+.075)
        body = noise(r,n,27,74,.33,4)+.61*noise(r,n,87,264,.77)
        rush = noise(r,n,169,934,.84)
        event(x,-.5,(body*(front+.70*bloat)+.53*rush*bloat)*scale,pan)
    # As the heads are pulled back, air accelerates down the throat.
    # From this distance the rim is near centre. The jet carries the source
    # behind the liner, leaving only a muffled rush from below.
    draw = up(t,-2.72,-2.51)*up(t,-2.29,-2.40)
    mouth = noise(r,n,154,357,.27,5)
    rim = noise(r,n,298,484,.36,6)
    cavity = noise(r,n,72,194,.51,5)
    crest = up(t,-2.61,-2.47)
    under = up(t,-2.50,-2.36)
    gust = dbgain(2.7*wander(r,n,11.)+1.7*wander(r,n,27.))
    core = mouth*np.sqrt(crest*(1.-under))+.82*cavity*np.sqrt(under)
    breath = .90*rim*np.sqrt(1.-crest)
    event(x,-.5,(core+breath)*gust*draw,.01,.53)
    v.send(7,x*(.91 if v.s==3 else .76),.51)


def pressure_front(tau, edge):
    # Rounded, positive shock, falling through zero into a broader negative
    # return. Zero integral even when the leading edge is comparatively slow.
    a = np.arange(samples(8*tau))/SR
    h = a/tau
    env = up(a,0,edge)*np.exp(-h)
    return env*(1-h*(env.sum()/np.dot(env,h)))


def crackle(v):
    if v.s<=2:
        return
    r = v.rng(8)
    j,n = v.j,v.n
    x = v.blank()
    # Bursts of uneven, asymmetric fronts with smaller shocks in their wake.
    # The separated sites have a broader arrival and less high-frequency tearing.
    rate = [0,0,19,24,23,32][j]
    for at in scatter(r,-.25,v.dur+.1,rate):
        p = r.uniform(-.34,.32) if v.far else r.uniform(-.72,.67)
        if v.s==6:
            p = p*.77-.172
        amp = r.uniform(.83,1.54)
        scale = r.uniform(.0017,.0058)*(1.30 if v.s==5 else 1.)
        for k in range(r.integers(2,9)):
            a = scale*r.uniform(.47,1.37)
            edge = r.uniform(.000165,.00032) if v.far else r.uniform(.000098,.000184)
            y = pressure_front(a,edge)
            u = np.arange(len(y))/SR
            y += (.091 if v.far else .13)*noise(r,len(y),426,
                   2208 if v.far else 5920,.65)*up(u,0,edge)*np.exp(-u/(a*1.08))
            event(x,at,y,p+r.uniform(-.084,.084),amp*r.uniform(.68,1.21))
            at += r.uniform(.0019,.014)
            amp *= r.uniform(.69,1.12)
    t = v.emit
    strength = up(t,-3.63,-3.47)*(.26+.47*up(t,-3.33,-2.92)+.27*up(t,-2.64,-1.75))
    strength *= dbgain(2.48*wander(r,n,4.8)+1.43*wander(r,n,24.8))
    grit = diffuse(r,n,525,2420 if v.far else 5210,.51,.83)
    x += grit*(.048 if v.far else .067)
    if v.s==6:
        strength *= .84+.25*up(v.T,.68,1.2)
    if v.s==5:
        strength *= .58+.47*v.shear
    x *= (strength*v.load*[0,0,.64,.83,1.19,1.04][j])[:,None]
    v.send(8,x,.51 if v.far else .28)


def trench(v):
    if v.s<4:
        return
    for i,(sign,mouth,onset) in enumerate([(-1,-54.5,-3.19),(1,82.5,-2.79)]):
        r = v.rng(9+i)
        path = np.linalg.norm(np.array(CAMERA[v.j])-(0,mouth,-17.8))
        t = v.T-onset-path/C
        n = v.n
        # The nearer head breaks up first. Steam fills out above a much
        # darker, pulsating discharge. Its image spreads out along the trench.
        w = .84*noise(r,n,35,147,.53)+.49*noise(r,n,97,420,.58)
        a = noise(r,n,341,1910 if i==0 else 1320,.89)
        w *= dbgain(2.6*wander(r,n,3.6)+1.6*wander(r,n,8))
        a *= dbgain(3.1*wander(r,n,2.4)+1.9*wander(r,n,13))
        burst = hill(t,.13,.05,.19)+.69*hill(t,.49,.083,.159)
        vol = up(t,0,.14)*(.64+.54*burst+.26*up(t,.21,.63))
        p = sign*(.47+.32*up(t,.02,.93))
        if v.s==4:
            # The near head rolls over first. Its bright spray retreats
            # behind the body of the cloud. A lower, rougher leading edge
            # breaks out of the further mouth a moment later. Keep the
            # pressure between the pedestals centred throughout.
            if i==0:
                edge = a*(1.-.50*hill(t,.78,.14,.22))
                base = w*vol
                edge *= .66*up(t,.03,.24)*vol
            else:
                lift = up(t,0,.076)
                roll = hill(t,.113,.048,.115)+.69*hill(t,.31,.061,.112)
                rush = noise(r,n,414,1210,.33,5)
                rush *= dbgain(2.8*wander(r,n,8.)+1.6*wander(r,n,29.))
                edge = .54*a*up(t,.095,.27)*vol+.87*rush*roll*lift
                base = w*vol*(1.+.15*roll)
            # Separate the two turbulent edges before their lower,
            # broader returns fill in behind them.
            pe = sign*(.55+.265*up(t,.02,.39))
            x = np.column_stack((base*np.sqrt(1-p)+edge*np.sqrt(1-pe),
                                 base*np.sqrt(1+p)+edge*np.sqrt(1+pe)))
        else:
            source = (w+.61*a*up(t,.04,.29))*vol
            x = np.column_stack((source*np.sqrt(1-p),source*np.sqrt(1+p)))
        # Further ear hears the discharge slightly later. The image moves
        # out from the mouth as the brighter part of the rush builds up.
        c = int(sign<0)
        an = np.arange(n)
        x[:,c] = np.interp(an-SR*.00037*np.abs(p),an,x[:,c])
        x *= ([.29,.087,.121] if i==0 else [.26,.064,.099])[v.j-3]
        v.send(9+i,x,.59 if v.far else .48)


def fracture(r):
    """An ice plate flexes, then breaks into a spray of much shorter cracks."""
    t = np.arange(samples(.063))/SR
    x = np.zeros_like(t)
    for start in [0., *scatter(r,.001,r.uniform(.013,.036),286)]:
        u = np.maximum(0.,t-start)
        length = r.uniform(.0013,.0039)
        f = r.uniform(780,1620) if not start else r.uniform(1850,4110)
        env = up(u,0,.00021)*np.exp(-u/length)
        modes = (np.sin(TAU*f*u)+.46*np.sin(TAU*f*r.uniform(1.63,2.17)*u))
        tear = noise(r,len(t),f*.81,8460,.16)
        amp = 1. if not start else r.uniform(.44,.85)*math.exp(-start/.028)
        x += amp*env*(.46*modes+.58*tear)
    return x*up(t,.062,.053)


def ice(v):
    if v.s not in [1,5,6]:
        return
    r = v.rng(11)
    q = v.rng(111)
    x = v.blank()
    # Frame, side, weight. A plate rattles apart into several smaller chips.
    groups = {1:[(8.8,.68,.24),(40,-.42,.31),(57,.48,.23)],
              5:[(12,.52,.69),(26.5,-.35,.88),(48,.31,.61),(57,-.41,1.02)],
              6:[(6,.52,.36),(37,-.44,.41),(50.8,.68,.54),(54.2,.47,.37),
                 (59.3,.11,.73),(72.6,-.62,.51),(75.2,-.35,.39),(85.4,.47,.74)]}
    for frame,p,g in groups[v.s]:
        at = (frame-1)/24.
        g *= 1.11 if v.s==1 else 1.30
        # A plate turns, presenting first its edge then the broad face.
        # Its path finishes on the side where it hits, including the very
        # short difference in arrival time between ears.
        sweep = noise(r,v.n,881,7011,.49)
        dt = q.uniform(.071,.158)
        path = p*(1.76*up(v.t,at-dt,at)-.76)
        y = sweep*hill(v.t,at-.28*dt,.26*dt,.22*dt)
        if v.s>=5:
            at += q.uniform(.001,.012)
            y *= dbgain(2.6*wander(q,v.n,32.))
            y += .73*noise(q,v.n,477,1720,.65)*hill(v.t,at-.69*dt,.27*dt,.18*dt)
            event(x,at,fracture(q),p,.78*g)
        idx = np.arange(v.n)
        for c,side in enumerate((-1,1)):
            delay = SR*.00029*np.maximum(0.,-side*path)
            x[:,c] += .19*g*np.sqrt(1+side*path)*np.interp(idx-delay,idx,y)
        event(x,at,ring(r,r.uniform(362,551),.027,.00033,.55),p,g)
        for delay in scatter(r,.003,r.uniform(.106,.274),87):
            f = r.uniform(1104,2987)
            event(x,at+delay,ring(r,f,r.uniform(.005,.016),.00028,.55),
                  np.clip(p+r.uniform(-.26,.26),-.86,.86),
                  g*r.uniform(.34,.66)*np.exp(-delay/.164))
    v.send(11,x,.23 if v.s!=1 else .37)


def pin_travel(T):
    """Distance through the dies, in metres. First two segments of shared.rise."""
    u = np.clip((T-.30)/.15,0,1)
    z = .019*ease(u)-.15*.24*u*u*(1-u)
    u = np.clip((T-.45)/.55,0,1)
    return z+.381*ease(u)+.55*u*(1-u)*((1-u)*.24-u*1.1)


def pin_rub(r, z):
    """Read a rough steel surface at the speed of the rising shoe.

    Fine and coarse scratches pass the die edge faster as the pin pulls
    through. The two dies respond with slightly different damped modes.
    Texture lengths and resonances are estimates.
    """
    def surface(step_mm):
        q = z*(1000/step_mm)
        x = np.arange(math.ceil(q[-1])+1)
        return np.interp(q,x,r.standard_normal(len(x)))

    grit = .57*surface(.026)+.71*surface(.082)+.36*surface(.172)
    # The load at the cutting edge varies with position on the taper.
    stress = dbgain(3.*np.tanh(surface(5.4))+1.9*np.tanh(surface(1.6)))
    contact = up(z,0,.0014)*up(z,.150,.143)
    force = grit*stress*contact
    # Short impulse response of the contact under load. No steady oscillator.
    t = np.arange(samples(.042))/SR
    response = np.zeros_like(t)
    for freq,decay,level in [(381,.004,.31),(683,.0038,.59),(1056,.0038,.72),
                             (1511,.0032,.67),(2382,.0021,.56),(3395,.0015,.32)]:
        response += level*np.cos(TAU*r.uniform(.92,1.08)*freq*t)*np.exp(-t/decay)
    # Leave the short ring intact when the pin runs out of the die.
    scrape = np.convolve(force,response)
    scrape *= .212/rms(scrape[:len(z)])
    scrape[:len(z)] += .097*force
    return scrape


def release(v):
    if v.s!=6:
        return
    r = v.rng(12)
    t = v.t
    at = v.when(.30)
    assert samples(at)+v.start == (422-1)*2000
    x = v.blank()
    # Stored energy leaves the east bearing first in the direct pickup.
    # The other contacts reach us through the deck within 50 ms range time.
    for delay,p,level in [(0.,.0,1.),(.013,-.59,.35),(.024,-.28,.32),(.042,-.18,.27)]:
        a = at+delay*v.slow
        event(x,a,ring(r,87,.106,.00084,.30),p,2.41*level)
        event(x,a,ring(r,387,.073,.00031,.46),p,1.77*level)
        event(x,a+.004,ring(r,1375,.034,.00023,.49),p,.74*level)
        h = np.arange(samples(.26))/SR
        event(x,a,(noise(r,len(h),78,1670,.52)*np.exp(-h/.034)
              *up(h,0,.00048)),p,1.01*level)
    event(x,at+.127,ring(r,206,.071,.00069,.37),.14,.98)
    event(x,v.when(.497),ring(r,133,.093,.001,.34),.18,.94)
    v.send(12,x,.28)

    # Sample the same lift as the picture. Larger grooves clatter at fixed
    # positions on the pins, much further apart in time at the start.
    active = (v.T>=.30)&(v.T<.80)
    travel = pin_travel(v.T[active])
    seconds = t[active]
    clear = np.interp(.150,travel,seconds)
    assert abs(np.interp(.019,travel,seconds)-v.when(.45)) < 1./SR
    x = v.blank()
    z = travel[travel<=.150]
    for j,(p,dt) in enumerate([(-.13,.0),(.11,.007)]):
        r = v.rng(130+j)
        event(x,seconds[0]+dt,pin_rub(r,z),p)
        for pos in scatter(r,.0004,.149,183.):
            a = np.interp(pos,travel,seconds)
            event(x,a+dt,ring(r,r.uniform(270,535),.013,.00034,.62),p,r.uniform(.21,.405))
        event(x,clear+dt,ring(r,r.uniform(293,326),.050,.00059,.33),p,.92)
    v.send(13,x,.23)

    r = v.rng(14)
    x = v.blank()
    kick = v.when(.45)
    event(x,kick,ring(r,237,.067,.00043,.56),.36,1.21)
    # Pneumatic exhaust trails the mechanical trip. Hose whips behind the jaw.
    age = t-kick-5./C*v.slow
    puff = up(age,0,.017)*np.exp(-np.maximum(age,0)/.142)
    hiss = noise(r,v.n,939,7203,.38)+.41*noise(r,v.n,307,1658,.31)
    # Place the broad air jet and whip by level, with less interchannel
    # delay to keep their high end intact when folded to mono.
    event(x,-.5,hiss*puff,.40,.52,itd=.00009)
    event(x,v.when(.535),ring(r,197,.058,.00045,.46),.47,.76)
    lash = noise(r,v.n,396,3910,.45)
    for T,p,g in [(.69,.52,.88),(.837,.69,.49)]:
        a = v.when(T)
        event(x,-.5,lash*hill(t,a,.038,.062),p,.40*g,itd=.00009)
        event(x,a,ring(r,344,.021,.00039,.58),p,g)
        whip = pressure_front(.0021,.00022)
        u = np.arange(len(whip))/SR
        whip += .52*noise(r,len(u),1800,7390,.13)*up(u,0,.0003)*np.exp(-u/.0039)
        event(x,a-.004,whip,p+.06,g,itd=.00009)
    event(x,v.when(1.05),ring(r,136,.098,.0012,.39),.56,.81)
    # The mast visor folds in. There is no second slam from the open east hood.
    event(x,v.when(1.36),ring(r,231,.064,.0008,.44),.57,.47)
    v.send(14,x,.38)


def db(level):
    return 20.*np.log10(np.maximum(1.e-15,level))


def peak(x):
    return np.max(np.abs(x))


def corr(x):
    return np.corrcoef(x.T)[0,1]


def mixdown(stems):
    x = sum(stems.values())
    # Suppress subsonics and keep a rounded top. Causal Butterworth response
    # avoids a pre-echo on the unlock. Extend running material over the ends.
    m = 1 << (N+SR-1).bit_length()
    f = np.fft.rfftfreq(m,1/SR)
    s = 1j*f/22
    h = s*s/(s*s+np.sqrt(2)*s+1)
    s = 1j*f/12900
    h /= s*s+np.sqrt(2)*s+1
    for c in range(2):
        a = np.pad(x[:,c],SR//2,mode='reflect')
        x[:,c] = np.fft.irfft(np.fft.rfft(a,m)*h)[SR//2:SR//2+N]
    print('Unscaled RMS %.3f, peak %.3f' % (rms(x),peak(x)))
    x /= (1+(x/4.18)**4)**.25
    gain = dbgain(-4.3)/peak(x)
    x *= gain
    r = np.random.default_rng(11071969)
    pcm = np.rint(32768*x+r.random(x.shape)-r.random(x.shape))
    assert np.isfinite(pcm).all() and peak(pcm) < 32768*dbgain(-3)
    return pcm.astype('<i2'),gain


def bands(x):
    # Hann windows with 75% overlap, energy summed over both channels.
    n = 16384
    w = np.hanning(n)[:,None]
    y = np.pad(x,((n//2,n//2),(0,0)),mode='reflect')
    p = np.zeros(n//2+1)
    for a in range(0,len(y)-n+1,n//4):
        spec = np.fft.rfft(w*y[a:a+n],axis=0)
        p += (np.abs(spec)**2).sum(axis=1)
    p[[0,-1]] *= .5
    i,j = np.searchsorted(np.fft.rfftfreq(n,1./SR),[200.,2000.])
    return 100*np.array([p[:i].sum(),p[i:j].sum(),p[j:].sum()])/p.sum()


def true_peak(x):
    # Four phases of windowed-sinc reconstruction with reflected handles.
    best = peak(x)
    a = np.arange(-32,33)
    for phase in (.25,.5,.75):
        kernel = np.sinc(a-phase)*np.kaiser(len(a),9.)
        for c in range(2):
            y = np.convolve(np.pad(x[:,c],32,mode='reflect'),
                            kernel/kernel.sum(),mode='valid')
            best = max(best,peak(y))
    return best


def report(x, stems, gain, tp):
    lines = ['## Checks on the rendered WAV','']
    add = lines.append
    add(f'PCM stereo, 48,000 Hz, signed 16-bit. {len(x):,} sample frames per channel, '
        f'{x.size:,} individual samples. Duration {len(x)/SR:.6f} s. '
        'The requested 20.458 s audio cut ends 16 sample frames before 491/24 s.')
    add('')
    add(f'Peak {db(peak(x)):.2f} dBFS, estimated 4× true peak {tp:.2f} dBTP, '
        f'RMS {db(rms(x)):.2f} dBFS. L/R correlation {corr(x):+.3f}. '
        f'Mono fold-down RMS {db(rms(x.mean(axis=1))):.2f} dBFS.')
    add('')
    add('All figures below use the quantised file except the individual layers. '
        'Peak is the larger absolute channel value. RMS averages both channels’ squared samples, '
        'with 1.0 as full scale. Bands use 16,384-sample Hann windows with 75% overlap.')
    add('')
    add('| Interval | Peak dBFS | RMS dBFS | L/R | <200 Hz | 200 Hz–2 kHz | >2 kHz |')
    add('|---|---:|---:|---:|---:|---:|---:|')
    def row(label,y):
        lo,mid,hi = bands(y)
        add(f'| {label} | {db(peak(y)):.2f} | {db(rms(y)):.2f} | {corr(y):+.3f} | '
            f'{lo:.2f}% | {mid:.2f}% | {hi:.2f}% |')
    row('Scene',x)
    for i,(a,b) in enumerate(zip(CUTS,CUTS[1:])):
        row('S%d'%(i+1),x[a:b])
    add('')
    add('### Seconds from the head')
    add('')
    add('| Seconds | Peak dBFS | RMS dBFS | L/R |')
    add('|---|---:|---:|---:|')
    for i in range(0,N,SR):
        end = min(i+SR,N)
        y = x[i:end]
        add(f'| {i/SR:g}–{end/SR:g} | {db(peak(y)):.2f} | {db(rms(y)):.2f} | {corr(y):+.3f} |')
    add('')
    add('### Layer RMS by shot in dBFS')
    add('')
    add('Each layer includes its own early reflections, scattering, cut overlaps and final gain. '
        'Levels are taken before common filtering, soft peak control and triangular dither. '
        'A dash indicates digital silence in that layer. Short tails can cross a cut.')
    add('')
    add('| Layer | S1 | S2 | S3 | S4 | S5 | S6 |')
    add('|---|---:|---:|---:|---:|---:|---:|')
    levels = []
    for name,y in stems.items():
        values = np.array([rms(y[a:b])*gain for a,b in zip(CUTS,CUTS[1:])])
        levels.append(db(values))
        cols = ['—' if value==0 else f'{db(value):.1f}' for value in values]
        add('| '+name+' | '+' | '.join(cols)+' |')
    add('')
    gaps = np.max(levels,axis=0)-levels[0]
    add('In S1 through S6 the continuous air bed sits '+
        ', '.join(f'{gap:.1f}' for gap in gaps)+' dB below the strongest layer, respectively.')
    add('')
    add('### Picture cuts')
    add('')
    add('Each pair of overlapping perspectives uses a smooth equal-power crossfade '
        'over 2,304 sample frames (48 ms), centred on the edit. '
        'Differences are absolute neighbouring sample changes within a channel. '
        'The search extends 100 ms on either side. The last column measures only the edit itself.')
    add('')
    add('| Cut | Time (s) | Max Δ / full scale | 16-bit steps | Channel | Offset (ms) | Δ at edit / full scale |')
    add('|---|---:|---:|---:|:---:|---:|---:|')
    for i,k in enumerate(CUTS[1:-1]):
        d = np.abs(np.diff(x[k-SR//10:k+SR//10+1],axis=0))
        a,c = np.unravel_index(np.argmax(d),d.shape)
        add(f'| S{i+1} → S{i+2} | {k/SR:.6f} | {d[a,c]:.6f} | {round(d[a,c]*32768)} | '
            f'{"LR"[c]} | {(a-SR//10+1)*1000/SR:+.3f} | {peak(x[k]-x[k-1]):.6f} |')
    add('')
    add('### Continuity')
    add('')
    unlock = (422-1)*(SR//24)
    hit = np.argmax(np.abs(x))//2
    before,after = db(rms(x[unlock-2400:unlock])),db(rms(x[unlock:unlock+2400]))
    add(f'The largest sample occurs {1000*(hit-unlock)/SR:.2f} ms into B422. '
        f'RMS over the 50 ms just before and after the release goes from {before:.2f} '
        f'to {after:.2f} dBFS. The jaw layer has no signal before the release.')
    add('')
    add(f'First and last 50 ms RMS are {db(rms(x[:2400])):.2f} and {db(rms(x[-2400:])):.2f} dBFS. '
        'No head or tail fade. All timings refer to scene B before the editor adds crossfades to A and C.')
    add('')
    notes = OUT/'SOUNDNOTES.md'
    if notes.exists():
        old = notes.read_text().split(lines[0])[0].rstrip()+'\n\n'
        tmp = notes.with_suffix('.md.tmp')
        tmp.write_text(old+'\n'.join(lines))
        tmp.replace(notes)
    print('\n'.join(lines))


def main():
    stems = {name:np.zeros((N,2)) for name in TRACKS}
    for j in range(6):
        v = View(j)
        for layer in (surroundings,transmission,igniters,engines,fireball,
                      crackle,trench,ice,release):
            layer(v)
        v.cut(stems)
        print(f'S{j+1} mixed',flush=True)
    pcm,gain = mixdown(stems)
    unlock = 421*(SR//24)
    jaw = stems['Jaw release']
    assert not np.any(jaw[:unlock]) and peak(jaw[unlock:unlock+48])>.1
    out = OUT/'ambience.wav'
    tmp = out.with_suffix('.wav.tmp')
    with wave.open(str(tmp),'wb') as w:
        w.setparams((2,2,SR,N,'NONE','not compressed'))
        w.writeframes(pcm.tobytes())
    with wave.open(str(tmp),'rb') as w:
        assert w.getparams()[:4] == (2,2,SR,N)
        data = np.frombuffer(w.readframes(N),dtype='<i2').reshape(-1,2)
        assert np.array_equal(data,pcm)
        x = data.astype(float)/32768
        tp = db(true_peak(x))
        assert -.2 < corr(x) < .9 and tp < -3.
    tmp.replace(out)
    report(x,stems,gain,tp)


if __name__=='__main__':
    main()
