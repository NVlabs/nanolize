"""North Spur 17. Offline Foley, acoustics and scoreless stereo mix.
Run with the Blender distribution's python3.11. All time is in seconds.
"""
from pathlib import Path
import os
import wave
import numpy as np

HERE = Path(__file__).resolve().parent
SR = 48000
SHOT = 5 * SR
N = 3 * SHOT
T = np.arange(N, dtype=float) / SR
TAU = 2 * np.pi
R = np.random.default_rng(1789)
CUTS = (5., 10.)
XFADE = .048


def rms(x):
    return np.sqrt(np.mean(x*x))


def unit(x):
    return x / max(rms(x), 1e-14)


def db(x):
    return 20*np.log10(np.maximum(x, 1e-15))


def amp(d):
    return 10.**(d/20.)


def ease(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3.-2.*x)


def ramp(t, at, length):
    return ease((t-at)/length)


def curve(times, vals):
    """Raised transitions between automation knots with zero end slopes."""
    i = np.searchsorted(times, T, side='right').clip(1,len(times)-1)
    times, vals = np.array(times), np.array(vals)
    return vals[i-1] + (vals[i]-vals[i-1])*ease((T-times[i-1])/(times[i]-times[i-1]))


def flow(hz, n=N):
    """Aperiodic bounded turbulence, random position between smooth knots."""
    p = np.arange(n)*(hz/SR)
    k = p.astype(int)
    values = R.uniform(-1,1,k[-1]+2)
    return values[k] + (values[k+1]-values[k])*ease(p-k)


def band(low, high, n=N, slope=6):
    # Circular FFT convolution on a unique noise draw. No tiled samples.
    f = np.fft.rfftfreq(n, 1/SR)
    mask = 1 / np.sqrt((1+(low/np.maximum(f,1e-8))**slope)*(1+(f/high)**slope))
    mask[0] = 0
    z = R.standard_normal((2,len(f)))
    return unit(np.fft.irfft((z[0] + 1j*z[1])*mask, n=n))


def tone(freq):
    return TAU/SR * np.cumsum(freq)


def spread(low, high, shared=.35):
    """Partly coherent sound field with two independent skirts."""
    return (np.sqrt(shared)*band(low, high) +
            np.sqrt(1-shared)*np.array([band(low,high),band(low,high)]))


def frame(f):
    return (f-1)/24.


def beats(*frames):
    for start in (0, 5, 10):
        for f in frames:
            yield start+frame(f)


def gusts(delta=0):
    # Local strides are the same in all views but the air keeps moving.
    out = np.zeros_like(T)
    for i,at in enumerate(beats(26,78,106)):
        w = [.365,.53,.235][i%3]
        x = T-at-delta
        out += [1.,1.16,.74][i%3]*np.exp(-.5*(x/np.where(x<0,w*.71,w))**2)
    return out


def voltage():
    t,v = [-1.], [1.]
    for start in (0, 5, 10):
        for f,value in [(67.7,1),(68,.12),(69.9,.13),(70.2,.86),(72,.78),
                        (73.9,.8),(74.1,.08),(75,.12),(75.28,.5),(75.7,.1),
                        (77.1,.085),(77.4,.31),(77.8,.12),(78.9,.11),
                        (79.38,.87),(80.7,1.07),(84,1.)]:
            t.append(start + frame(f))
            v.append(value)
    return curve(t+[16],v+[1.])


G = gusts()
# The front takes 360 ms to traverse the stereo field. Pan the faster
# eddies and scouring powder. Leave the diffuse low pressure in both ears.
SWEEP = gusts(.18)-gusts(-.18)
V = voltage()
AC = tone(50. + .065*flow(1.35) + .025*flow(6) + .45*(1-V))
A, B = [ramp(T,c-XFADE/2,XFADE) for c in CUTS]
WEIGHTS = np.stack((1-A, A-B, B))
FADE = np.sin(np.pi/2 * np.minimum(1,T/.4)) * np.sin(np.pi/2 * np.minimum(1,T[::-1]/.6))


def bed():
    return ((.8+.15*flow(.84))*spread(72,310,.37) +
            (.24+.08*flow(1.25))*spread(230,850,.23))


def wind():
    pressure = (.67+.63*G+.24*flow(2.4)+.11*flow(8.1))*spread(37,141,.73)
    bluster = (.52+.84*G+.21*flow(3.2))*spread(113,405,.31)
    edge = (.32+.49*gusts(.105)+.13*flow(2.55))*spread(300,790,.18)
    # No static hiss. The lee eddies breathe independently of the leading front.
    lee = (.18+.26*gusts(.23)+.12*flow(4.9))*spread(580,1580,.19)
    # Air spills over the gate and roof. The hollow frequencies move with
    # wind speed. Offset the gust envelope on each ear as the front passes.
    u = flow(1.18)
    p = tone(132 + 51*gusts(.04) + 19*u + 7*flow(8))
    hollow = band(.6,21)*np.cos(p)+band(.6,21)*np.sin(p)
    q = tone(491 + 191*gusts(.13) + 74*flow(1.82) + 22*flow(9))
    ripple = band(.8,57)*np.cos(q)+band(.8,57)*np.sin(q)
    move = .74 + .61*np.array([gusts(-.117),gusts(.117)])
    eddies = (.85*bluster + edge + .7*lee + move*(.29*hollow+.16*ripple)
              + .14*move**2*spread(265,770,.14))
    return pressure+eddies*np.sqrt([1-.86*SWEEP,1+.86*SWEEP])


def powder():
    x = .17*spread(850,4200,.23)
    for ch,dt in enumerate([-.145,.145]):
        g = gusts(dt)
        x[ch] += (.35+.74*g+.18*flow(3.8)+.1*flow(13.))*band(550,2010)
        x[ch] += (.12+.47*g+.1*flow(9.))*band(1690,6590)
    # Narrow, fast stereo passes within the three larger sweeps.
    for at in beats(26,78,106):
        for _ in range(R.integers(4,8)):
            center = at + R.normal(0,.20)
            width = R.uniform(.05,.19)
            dur = int(7*width*SR)
            t = (np.arange(dur)-dur/2)/SR
            dust = band(R.uniform(700,1800), R.uniform(2600,6900),dur)
            env = np.exp(-.5*(t/width)**2)
            pan = .86*np.tanh(t/width)
            jitter = (.92+.25*flow(28,dur)) * R.uniform(.34,.68)
            add(x,center-3.5*width, dust*env*jitter*np.sqrt([1-pan,1+pan]))
    return x*np.sqrt([1-.44*SWEEP,1+.44*SWEEP])


def wire():
    # Stranded steel: partially locked modes with fraying, non-tonal edges.
    out = np.zeros(N)
    for lower, excursion, delay, level in [(338,64,.07,.77),(476,112,.185,.53),(759,79,.01,.23)]:
        # The last pull leaves a strand ringing across the change of view.
        speed = .78*gusts(delay)+.22*gusts(delay+.29)
        u = flow(1.75)
        # The strands start singing at different loads. Small, irregular
        # releases in tension keep them from tracking in parallel.
        load = speed + .21*u + .09*flow(4.8)
        p = tone(lower + excursion*(load+.038*flow(12)) + 2.2*flow(28))
        skirt = band(.8,11)
        body = np.sin(p) + .13*np.sin(p*2.013) + .065*np.sin(3.01*p)
        catch = .58+.42*ease((load-.2)/.67)+.17*flow(2.25)
        out += level * (.14+speed**1.23) * (.74+.19*u+.13*flow(6.7)) * (
            catch*(.38+.19*skirt)*body + .29*band(2,26)*np.cos(p)+.24*band(lower*.75,lower*1.5))
    return out


def diesel():
    # Four cylinders, four strokes, 1500 rpm under a 50 Hz alternator load.
    theta = AC/2 + .026*flow(5) + .009*flow(30)
    firing = .76*np.sin(2*theta) + .56*np.sin(4*theta+.87) + .37*np.sin(6*theta+2)
    firing += .24*np.sin(3*theta) + .14*np.sin(5*theta+1.3) + .22*np.sin(8*theta-.41)
    flutter = (1+.21*np.sin(theta/2)+.08*flow(15))
    exhaust = band(53,290)*(.28+.25*np.maximum(0,np.sin(2*theta))**2)
    # One cylinder hits harder. The short, rough combustion pulse precedes
    # the softer exhaust beat, which travels farther across the snow.
    knock = (.5+.5*np.sin(2*theta+1.1+.1*np.sin(theta/2)))**7
    clatter = band(310,1150)*(.09+.59*knock*flutter**2)
    return (.89+.13*flow(1.2)+.14*V)*(flutter*firing + exhaust + clatter)


def ballast():
    buzz = np.zeros(N)
    for h,level in enumerate([.45,.54,.5,.17,.32,.17,.28,.21,.12,.09,.06,.13,.04,.05,.025],1):
        buzz += level*np.sin(2*h*AC + R.uniform(-3,3) + .045*flow(9.))
    buzz += .21*np.sin(2*AC*1.0023) + .13*np.sin(6*AC*.9987+.34)
    pulse = (.26+.74*(.5+.5*np.sin(2*AC))**3)
    spit = (.17*band(830,2910)+.098*band(2600,6800))*pulse
    # Half-cycle bursts as the arc tries to hold at the two catches. Dusty
    # metal vibrates more during restrike, then the steady buzz takes over.
    spark = np.zeros(N)
    for start in (0,5,10):
        for f,a in [(70,.77),(75.25,.41),(77.39,.38),(79,1.)]:
            t = start + frame(f)
            for i in range(R.integers(2,5)):
                contact(spark,t+i*.010+R.uniform(.0005,.002),a*R.uniform(.65,1.2),
                        [(906,.5,.018),(2103,.36,.009)],1360,7140,.0031,.00048)
    return (.86+.12*flow(8)+.046*flow(65))*(V*buzz+(V+5*V*(1-V))*spit)+.77*spark


def fan():
    # Angular speed lags the short voltage interruptions by a few tenths.
    speed = np.convolve((V[::240]-1), np.exp(-np.arange(300)/91.)/91.)[:len(V[::240])]
    hz = 34.3 + .38*flow(1.7)+.07*flow(7.7) + 6.*np.interp(T,T[::240],speed)
    p = tone(hz)
    blades = (.27*np.sin(7*p)+.16*np.sin(7*p*1.034)+.14*np.sin(14*p+.81))
    wash = (.63*spread(155,560,.39)+.39*spread(525,1300,.23)+.22*spread(1120,2770,.19))
    # One rough bearing, briefly audible as the blades coast down.
    bearing = ((.5+.5*np.cos(p))**9 * (.41+.17*flow(7.3))
               * (band(430,990)+.49*band(1440,2490)) * (1+.68*(1-V)))
    return (hz/34.)**2 * (.94+.1*flow(3.5)) * (blades+bearing+wash*(1+.095*np.cos(p)+.08*np.sin(7*p)))


def supply():
    core = (.34*np.sin(AC)+.55*np.sin(AC*2+1)+.41*np.sin(AC*2.004+.62)
          + .38*np.sin(AC*4+.15)+.23*np.sin(AC*6.01)+.24*np.sin(AC*8)
          + .16*np.sin(AC*12+.79)+.09*np.sin(AC*16.006+.42))
    return (.92+.07*flow(3))*V**1.3*(core + .16*band(100,450) + .12*band(550,1840)*(.57+.4*np.sin(2*AC)))


def add(dst, at, event):
    i = round(at*SR)
    a,b = max(0,i), min(N,i+event.shape[-1])
    if b>a:
        dst[...,a:b] += event[...,a-i:b-i]


def contact(dst,at,level,body,lo,hi,decay,attack=.00055,pitch=1.):
    """Short noisy attack transfers its momentum to damped modes of a solid."""
    n = int(SR*max([decay]+[tau for _,_,tau in body])*7)
    t = np.arange(n)/SR
    x = band(lo,hi,n)*np.exp(-t/decay)
    for f,a,tau in body:
        x += a*np.sin(TAU*f*pitch*t+R.uniform(-.8,.8))*np.exp(-t/tau)
    add(dst,at,level*x*ease(t/attack)*ease((t[-1]-t)/.003))


def level():
    """Individual events stay within 6 dB of one another at the source."""
    return amp(R.uniform(-3.,3.))


def cloth(light=False):
    # Cloth fills roughly once per gust. Several shorter folds travel the hem
    # before it goes slack. Heavy vinyl couples to the empty metal truck bed.
    x = np.zeros(N)
    for at in beats(26,78,106):
        at += R.uniform(-.14,-.05) if light else R.uniform(-.05,.14)
        for k in range(R.integers(3,6) if light else R.integers(2,4)):
            strength = level()*(1 if k==0 else .65)
            n = int((.15 if light else .26)*SR)
            t = np.arange(n)/SR
            size = R.uniform(.8,1.2)
            p = tone((270 if light else 98)*(1+.98*np.exp(-t/.024))*size)
            drum = (np.sin(p)*.57+.7*band(115,425,n)) * np.exp(-t/.033)
            snap = band(650,4700,n)*np.exp(-t/.011)
            fold = band(310,1470,n)*np.exp(-t/.036)*(1+.44*flow(115,n))
            x0 = (.47 if light else 1.2)*drum + (.91 if light else .46)*snap + fold
            add(x, at, strength*x0*ease(t/.0028)*ease((t[-1]-t)/.031))
            if not light:
                contact(x,at+.009,strength*.58,[(89,.8,.075),(198,.51,.044),(671,.24,.022)],
                        100,670,.019,.0035)
            at += R.uniform(.039,.09) if light else R.uniform(.104,.204)
    return x


def cable(wall=False):
    x = np.zeros(N)
    tower = [(156,.66,.066),(363,.47,.11),(903,.25,.076),(1170,.15,.051)]
    conduit = [(127,.79,.061),(284,.64,.037),(517,.53,.026)]
    for at in beats(26,78,106):
        # The heavy bight lags. Its jacket scrapes, then the clamp takes a shock.
        at += R.uniform(.18,.39) if wall else R.uniform(.08,.24)
        n = int(.26*SR)
        t = np.arange(n)/SR
        rub = band(203,920,n)*(.9+.64*flow(89,n)+.37*flow(27,n))
        add(x, at-.15, .23*rub*np.sin(np.pi*t/.26)**2)
        a = level()
        contact(x,at,a,conduit if wall else tower,110,844,.019,.0021)
        contact(x,at+.014,a*.51,[(736,.56,.021),(1754,.38,.026)],500,2300,.008)
        contact(x,at+R.uniform(.066,.127),a*.31,conduit if wall else tower,150,680,.024,.0041)
    return x


def tag():
    x = np.zeros(N)
    plate = [(153,.72,.071),(281,.74,.043),(466,.42,.055),(883,.35,.026)]
    tag_metal = [(1411,.57,.031),(2897,.87,.029),(4218,.83,.017),(6490,.41,.014)]
    link = [(2221,.58,.009),(3686,.73,.019),(5607,.52,.012)]
    for at in beats(26,78,106):
        first = at+R.uniform(.075,.21)
        for k in range(R.integers(2,5)):
            strength = level()*(1 if k==0 else .63)
            for _ in range(R.integers(2,6)):
                contact(x,first+R.uniform(-.048,.011),.25*level(),link,2100,8800,.0017,.0003,R.uniform(.97,1.04))
            contact(x,first,strength*.86,plate,250,3200,.007)
            contact(x,first+.001,strength,tag_metal,1700,5800,.004,.00036)
            contact(x,first+R.uniform(.012,.024),strength*.39,tag_metal,1400,5890,.003)
            first += R.uniform(.056,.133)
    return x


def bead(x,at,a,hz,tau):
    # Wet contact followed by a bubble's short upward chirp and spray.
    n = int(8*tau*SR)
    t = np.arange(n)/SR
    freq = hz*(1.+R.uniform(.15,.29)*(1.-np.exp(-t/(tau*.67))))
    p = tone(freq)
    body = (.89*np.sin(p)+.26*np.sin(1.94*p)+.21*band(900,5350,n))*np.exp(-t/tau)
    plip = .7*band(1380,8100,n)*np.exp(-t/(tau*.35))
    add(x,at,a*(body+plip)*ease(t/.00043)*ease((t[-1]-t)/.0012))


def shovel():
    # The scoop rings at fixed pitches even as the size of the drops changes.
    x = np.zeros(N)
    blade = [(303,.47,.044),(685,.69,.029),(1471,.44,.037),(2972,.17,.034)]
    for at in beats(12,43,58,93,116):
        at += R.uniform(-.068,.068)
        a = level()
        contact(x,at,a*.69,blade,440,3580,.0046,.00062)
        bead(x,at+.002,a,R.uniform(1010,1840),R.uniform(.005,.011))
        for _ in range(R.integers(2,5)):
            bead(x,at+R.uniform(.009,.048),.20*level(),R.uniform(1980,3800),.0034)
    return x


def melt():
    # Four little runs, never a continuous pouring sound. The long run passes
    # the gasket just as the meter loses voltage. Each film of water pins,
    # breaks free and leaves a small wet trace with a few quieter satellites.
    x = np.zeros(N)
    pan = np.zeros(N)
    for at in beats(16,46,65,99):
        hero = abs((at%5)-frame(65)) < .01
        dur = .55 if hero else R.uniform(.132,.283)
        at += R.uniform(-.024,.024)
        n = int(dur*SR)
        v = np.arange(n)/n
        start = round(at*SR)
        pan[start:start+n] = (.64 if hero else .34)*(ease(v*1.2)-.48)
        pan[start+n:start+n+SR//7] = pan[start+n-1]
        slip = (.15+.69*flow(45,n)**2+.21*flow(95,n))
        rub = (.32*band(420,1970,n)+.13*band(2300,5400,n))
        add(x,at,slip*rub*np.sin(np.pi*v)**1.6)
        for i in range(11 if hero else R.integers(3,7)):
            when = at+dur*R.uniform(.03,.95)
            bead(x,when,.35*level(),R.uniform(1420,3410),R.uniform(.0021,.0057))
        when = at+(.344 if hero else dur*.82)
        bead(x,when,1.08 if hero else .75*level(),R.uniform(850,1370),.0096)
        contact(x,when,.31,[(532,.52,.032),(1055,.65,.014)],360,2350,.008,.0011)
    return x*np.sqrt([1-pan,1+pan])


def grains():
    # Scattered fine ice, not raindrops. Each dies against the glass within
    # a few milliseconds. Dense flecks at glancing incidence skip once.
    x = np.zeros((2,N))
    at = 0.
    while at < 15.:
        g = G[int(at*SR)]
        n = int(SR*R.uniform(.009,.022))
        t = np.arange(n)/SR
        tau = R.uniform(.00095,.00265)
        pan = R.uniform(-.82,.82)
        a = level()*R.uniform(.4,1.)*(.67+.41*g)
        hit = band(1650,9720,n)*np.exp(-t/tau)
        hit += .56*np.sin(TAU*1759*t)*np.exp(-t/.004)
        hit *= ease(t/.00051)*ease((t[-1]-t)/.002)
        stereo = a*hit*np.sqrt([[1-pan],[1+pan]])
        add(x,at,stereo)
        if R.random()<.21:
            add(x,at+R.uniform(.005,.018),stereo*.42)
        at += .0007+R.exponential(1/(41+116*g))
    return x


def relay():
    x = np.zeros(N)
    case = [(313,.67,.045),(713,1.05,.021),(1360,.72,.013),(2375,.61,.009)]
    spring = [(859,.46,.026),(1650,.73,.010),(3570,.61,.005)]
    for start in range(0,15,5):
        for f,delay,a in [(68,.019,.9),(70,.026,.75),(74,.018,.74),(79,.031,1),(83,.018,.47)]:
            at = start+frame(f)+delay
            a *= R.uniform(.82,1.13)
            contact(x,at,a*.7,spring,970,6410,.0022)
            contact(x,at+R.uniform(.0045,.009),a,case,270,3150,.005)
            contact(x,at+R.uniform(.013,.019),a*.30,spring,800,4800,.0028)
    # A smaller return as traffic settles. Its onset precedes the cut by
    # over three frames. Only damped cabinet vibration passes through the cut.
    for at in beats(117):
        at += R.uniform(-.017,.009)
        contact(x,at,.52*level(),spring,815,3190,.0038)
        body = [(281,.46,.087),(553,.27,.067),(913,.32,.081),(1522,.19,.052)]
        contact(x,at+.009,.51*level(),body,250,2430,.009,.0009)
    return x


# A source continues across both cuts. Each view has a different transmission
# filter, direct-to-reflected ratio and acoustic position on the stereo stage.
def reflection_ir(side):
    # Close, irregular returns from corrugated metal, fence and bare stone.
    h = np.zeros(int(.16*SR))
    for t,a in zip([.004,.009,.015,.023,.034,.049],[.6,.47,-.33,.29,-.24,.17]):
        h[round((t+side*.00038+R.uniform(-.0008,.0008))*SR)] = a
    t = np.arange(len(h))/SR
    h += .02*R.standard_normal(len(h))*np.exp(-t/.049)*ramp(t,.009,.012)*ramp(.16-t,0,.02)
    return h


PAD = N+12000
F = np.fft.rfftfreq(PAD,1/SR)
IR = np.fft.rfft([reflection_ir(-1),reflection_ir(1)],n=PAD)
MIX = np.zeros((2,N))
rows = []
cue_levels = {}
CUE_FRAMES = (67,68,70,74,78,79,81)


MOVE = [ease(T/5-s)-.5 for s in range(3)]
YARD = (.85,.12,.03)
HUT = (.42,1.,.10)
RACK = (.4,.95,.43)


def stage(name,seed,source,gains,pans,limits,wet,approach=(0.,0.,0.)):
    global R
    R = np.random.default_rng(seed)
    x = source()
    diffuse = x.ndim == 2
    spec = np.fft.rfft(x,n=PAD)
    mono = spec.mean(axis=0) if diffuse else spec
    reflections = np.fft.irfft(IR*mono/np.sqrt(1+(F/2250.)**4),n=PAD)[:,:N]
    y = np.zeros((2,N))
    for s,(gain,pan,hz,rev) in enumerate(zip(gains,pans,limits,wet)):
        trans = 1./np.sqrt(1+(F/hz)**4)
        dry = np.fft.irfft(spec*trans, n=PAD)[...,:N]
        if not diffuse:
            # Small interaural travel time, constant-power pair of gains.
            lag = int(round(.00054*SR*abs(pan)))
            far = np.pad(dry,(lag,0))[:N]
            dry = np.array([far,dry] if pan>=0 else [dry,far])
        # S1 tracks left past the foreground. S2 edges to the right and in,
        # raising the direct level of nearby sources against their echoes.
        motion = approach[s]*MOVE[s]
        pos = pan + (.136,-.145,-.028)[s]*motion
        dry *= np.sqrt([1-pos,1+pos])
        a,b = s*SHOT,(s+1)*SHOT
        wet_gain = rev*rms(dry[:,a:b])/rms(reflections[:,a:b])
        field = dry*amp((1.16,2.46,.39)[s]*motion) + wet_gain*reflections
        y += field*WEIGHTS[s]*(amp(gain)/rms(field[:,a:b]))
    y *= FADE
    MIX[:] += y
    rows.append((name,[rms(y[:,i*SHOT:(i+1)*SHOT]) for i in range(3)]))
    if name in ('Ballast','Power supply','Blower','Relay'):
        start = SHOT if name=='Ballast' else 2*SHOT
        samples = SR//24
        cue_levels[name] = np.array([rms(y[:,start+(f-1)*samples:start+f*samples]) for f in CUE_FRAMES])
    print('%-23s'%name, ' '.join('%6.1f'%db(l) for l in rows[-1][1]),' peak %5.1f'%db(np.max(abs(y))),flush=True)


def mix():
    rows.clear()
    cue_levels.clear()
    MIX.fill(0)
    #                               target dB RMS       pan (R positive)     low-pass Hz          reflected/direct
    stage('Crag air', 11, bed,       [-45,-50,-49], [-.12, .00, .11], [1200, 950, 700], [.15,.18,.21])
    stage('Wind', 13, wind,          [-22,-29,-34], [-.03,-.09,-.10], [2800,1910,1080], [.10,.22,.28])
    stage('Spindrift', 14, powder,   [-29,-30,-36], [ .00, .02,-.02], [6300,7900,9100], [.12,.11,.06])
    stage('Guys', 19, wire,          [-30,-36,-43], [ .42, .62, .67], [2120,1640,1300], [.29,.42,.50])
    stage('Bed cover', 20, cloth,    [-36,-49,-57], [-.62,-.78,-.81], [3870,1600, 920], [.23,.43,.54],YARD)
    stage('Windsock', 21, lambda: cloth(True),
                                     [-38,-51,-60], [ .61, .69, .74], [4820,1600, 940], [.20,.34,.48],YARD)
    stage('Feeder loop', 22, cable,  [-40,-48,-55], [ .46, .64, .72], [1900,1250, 810], [.31,.47,.51])
    stage('Wall cable', 23, lambda: cable(True),
                                     [-54,-40,-49], [-.16,-.61,-.73], [ 960,3460,1660], [.37,.18,.33],HUT)
    stage('Door tag', 25, tag,       [-55,-37,-49], [-.09,-.18,-.68], [1640,7510,2280], [.42,.17,.36],HUT)
    stage('Shovel drops', 26, shovel,[-60,-42,-51], [-.17,-.43,-.72], [1820,7560,3210], [.45,.21,.31],HUT)
    stage('Gasket melt', 27, melt,   [-74,-57,-42], [ .05, .24,-.33], [ 760,2150,8850], [.48,.33,.07],RACK)
    stage('Ice on pane', 29, grains, [-75,-58,-41], [ .05, .27, .01], [ 990,2350,9500], [.49,.31,.06],RACK)
    stage('Diesel', 24, diesel,      [-32,-31,-36], [ .35, .48, .54], [ 420, 590, 350], [.32,.23,.38])
    stage('Ballast', 28, ballast,    [-52,-28,-41], [-.09,-.23,-.74], [1110,5400,2800], [.44,.17,.33],HUT)
    stage('Blower', 35, fan,         [-54,-41,-26], [ .03, .28, .17], [ 620,1050,2060], [.43,.29,.13],RACK)
    stage('Power supply', 38, supply,[-53,-40,-28], [ .05, .27,-.05], [ 580,1050,1710], [.44,.32,.16],RACK)
    stage('Relay', 45, relay,        [-56,-45,-37], [ .08, .33, .19], [ 940,2120,3900], [.48,.24,.12],RACK)


def save():
    master = MIX - MIX.mean(axis=1,keepdims=True)*FADE/FADE.mean()
    gain = amp(-4.2)/abs(master).max()
    samples = master.T*(32768*gain)
    dither = np.random.default_rng(765)
    samples += (dither.random(samples.shape)-dither.random(samples.shape))*FADE[:,None]
    assert np.isfinite(samples).all() and abs(samples).max() < 32768*amp(-3)
    pcm = np.rint(samples).astype('<i2')
    path = HERE/'ambience.wav'
    tmp = path.with_suffix('.wav.tmp')
    with wave.open(str(tmp),'wb') as file:
        file.setparams((2,2,SR,N,'NONE','not compressed'))
        file.writeframes(pcm.tobytes())
    with wave.open(str(tmp),'rb') as file:
        assert file.getparams()[:4] == (2,2,SR,N)
        data = np.frombuffer(file.readframes(N),'<i2').reshape(N,2).T/32768.
    assert np.array_equal(pcm,data.T*32768.)
    peak4 = check(data)
    os.replace(tmp,path)
    report(data,gain,peak4)
    print('Gain %.2f, RMS %.2f, peak %.2f, correlation %.3f'%(db(gain),db(rms(data)),db(abs(data).max()),np.corrcoef(data)[0,1]))
    return data,gain


def energy_shares(data):
    # Parseval weights on the real FFT. Count DC and Nyquist only once.
    f = np.fft.rfftfreq(data.shape[1],1/SR)
    e = (np.abs(np.fft.rfft(data))**2).sum(axis=0)
    e[[0,-1]] *= .5
    return np.array([e[f<200].sum(),e[(f>=200)&(f<2000)].sum(),e[f>=2000].sum()])*100/e.sum()


def oversampled_peak(data):
    """Independent 4x band-limited interpolation to catch intersample peaks."""
    peak = 0.
    for x in data:
        f = np.fft.rfft(x)
        f[-1] *= .5
        peak = max(peak,4*abs(np.fft.irfft(f,n=4*len(x))).max())
    return peak


def check(data):
    assert np.isfinite(data).all() and data.shape == (2,N)
    assert np.all(data[:,[0,-1]]==0)
    assert -.2 < np.corrcoef(data)[0,1] < .9
    peak4 = oversampled_peak(data)
    assert abs(data).max() < amp(-3) and peak4 < amp(-3)
    layers = db(np.array([row[1] for row in rows]))
    assert len(set(layers.argmax(axis=0))) > 1
    assert np.all((layers.max(axis=0)-layers[0]>=20) & (layers.max(axis=0)-layers[0]<=30))
    return peak4


def report(data,gain,peak4):
    """Regenerate only the measured section, preserving the listening plan."""
    notes = HERE/'SOUNDNOTES.md'
    marker = '## WAV measurements'
    head = notes.read_text().split(marker)[0].rstrip() if notes.exists() else '# North Spur 17'
    text = [head,'',marker,'']
    line = text.append
    count = data.shape[-1]
    line(f'`ambience.wav` is {count/SR:.3f} s of {SR:,} Hz, stereo, signed 16-bit PCM. '
         f'The file contains {count:,} stereo frames ({count:,} samples per channel, '
         f'{data.size:,} samples in total). The first and last stereo frames are both zero.')
    line('')
    line('The mix figures use the 16-bit file read back from disk. Peak is the largest absolute sample '
         'on either channel. RMS averages the squared samples across both channels. Both use a full-scale '
         'amplitude of 32,768 as 0 dBFS. The band shares sum left and right energy from a real FFT.')
    line('')
    line('| Interval | Peak dBFS | RMS dBFS | L/R correlation | <200 Hz | 200 Hz–<2 kHz | ≥2 kHz |')
    line('| --- | ---: | ---: | ---: | ---: | ---: | ---: |')
    for label,x in [('Full film',data)]+[(f'S{s+1}',data[:,s*SHOT:(s+1)*SHOT]) for s in range(3)]:
        bands = ' | '.join(f'{p:.2f}%' for p in energy_shares(x))
        line(f'| {label} | {db(abs(x).max()):.2f} | {db(rms(x)):.2f} | {np.corrcoef(x)[0,1]:.4f} | {bands} |')
    line('')
    line(f'Fourfold band-limited interpolation estimates a peak of {db(peak4):.2f} dBFS. '
         f'The mono fold (L + R)/2 measures {db(rms(data.mean(axis=0))):.2f} dBFS RMS, '
         f'{db(rms(data)/rms(data.mean(axis=0))):.2f} dB below stereo.')
    line('')
    line('### Each second of the master')
    line('')
    line('| Time in s | Peak dBFS | RMS dBFS | L/R correlation |')
    line('| --- | ---: | ---: | ---: |')
    for i in range(count//SR):
        x = data[:,i*SR:(i+1)*SR]
        line(f'| {i}–{i+1} | {db(abs(x).max()):.2f} | {db(rms(x)):.2f} | {np.corrcoef(x)[0,1]:.4f} |')
    line('')
    line('### Layer RMS in dBFS')
    line('')
    line('Each stereo layer includes its reflections, crossfades, end fades and final gain. '
         'These values precede the final PCM rounding and dither. Very quiet entries are distant carryovers.')
    line('')
    line('| Layer | S1 | S2 | S3 |')
    line('| --- | ---: | ---: | ---: |')
    for name,levels in rows:
        line('| '+name+' | '+' | '.join(f'{db(gain*m):.2f}' for m in levels)+' |')
    depth = db(np.array([l for _,l in rows]))
    diff = depth.max(axis=0)-depth[0]
    line('')
    line(f'The crag air sits {diff[0]:.1f}, {diff[1]:.1f} and {diff[2]:.1f} dB below the strongest '
         'layer in S1, S2 and S3 respectively.')
    line('')
    line('### Power event by picture frame')
    line('')
    line('RMS in dBFS over the 2,000 stereo samples of each listed frame. '
         'A dash marks a relay level below −100 dBFS. The blower slows after the supply drops.')
    line('')
    line('| Frame | S2 ballast | S3 power supply | S3 blower | S3 relay |')
    line('| --- | ---: | ---: | ---: | ---: |')
    for k,f in enumerate(CUE_FRAMES):
        vals = [db(cue_levels[n][k]*gain) for n in ('Ballast','Power supply','Blower','Relay')]
        line(f'| {f} | '+' | '.join(f'{v:.1f}' if v>=-100 else '—' for v in vals)+' |')
    line('')
    line('### Cut checks')
    line('')
    line('Absolute differences between successive samples on the same channel. Each search covers '
         '100 ms on both sides of the cut. The last column isolates the pair straddling the cut itself. '
         'All amplitudes are fractions of full scale.')
    line('')
    line('| Cut | Max L | Max R | Largest jump in PCM counts | Offset of largest jump | At cut, max L or R |')
    line('| --- | ---: | ---: | ---: | ---: | ---: |')
    for c in CUTS:
        i,h = int(c*SR),SR//10
        jumps = abs(np.diff(data[:,i-h:i+h+1],axis=1))
        l,r = jumps.max(axis=1)
        offset = (jumps.max(axis=0).argmax()+1-h)*1000/SR
        exact = jumps[:,h-1].max()
        line(f'| {c:.1f} s | {l:.7f} | {r:.7f} | {jumps.max()*32768:.0f} | {offset:+.3f} ms | {exact:.7f} |')
    tmp = notes.with_suffix('.md.tmp')
    tmp.write_text('\n'.join(text)+'\n')
    os.replace(tmp,notes)


if __name__ == '__main__':
    mix()
    save()
