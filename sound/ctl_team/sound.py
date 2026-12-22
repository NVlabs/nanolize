"""The last drops · rain has stopped. Run with Blender's bundled Python and NumPy."""
from pathlib import Path
import wave
import numpy as np

ROOT = Path(__file__).resolve().parent
SR = 48000
SHOT = 5 * SR
N = 3 * SHOT
T = np.arange(N) / SR
TAU = 2 * np.pi
SEED = 19860723
IMPACTS = (10, 34, 47, 79, 106)
MIX = {}


def rng(stream):
    return np.random.default_rng(SEED + stream * 2017)


def rms(x):
    return np.sqrt(np.mean(x*x))


def unit(x):
    return x / max(1.e-14, rms(x))


def gain(db):
    return 10.**(db/20.)


def db(x):
    return 20 * np.log10(max(1.e-14, x))


def smooth(x):
    return .5 - .5 * np.cos(np.pi * np.clip(x, 0, 1))


def drift(r, period, time=T):
    # Cosine interpolated control points with irregular spacing.
    n = int(time[-1]/period * 2) + 6
    knots = np.cumsum(r.uniform(.54, 1.56, n))*period - 2*period
    points = r.uniform(-1., 1., n)
    idx = np.interp(time, knots, np.arange(n), right=n-1.000001)
    k = idx.astype(int)
    return points[k] + (points[k+1]-points[k])*smooth(idx-k)


def phase(freq):
    return TAU/SR * np.cumsum(freq)


def noise(r, low, high, n=N, tilt=0., slope=4):
    # Spectral slope in powers of frequency, with soft Butterworth skirts.
    m = N if n == N else 1 << (n + min(n,4096) - 1).bit_length()
    f = np.maximum(1., np.fft.rfftfreq(m, 1/SR))
    w = f**tilt / np.sqrt((1+(low/f)**(2*slope))*(1+(f/high)**(2*slope)))
    w[0] = 0.
    z = np.fft.irfft(np.fft.rfft(r.standard_normal(m))*w, n=m)
    return unit(z[:n])


def clock(length):
    return np.arange(round(length*SR)) / SR


def put(dst, sec, sound):
    start = round(sec*SR)
    a, b = max(0, start), min(len(dst), start+len(sound))
    if b > a:
        dst[a:b] += sound[a-start:b-start]


def decay(t, attack, tau):
    return (1.-np.exp(-t/attack))*np.exp(-t/tau)*smooth((t[-1]-t)/min(.007, t[-1]*.12))


def point(x, side):
    # Equal power pan. The far ear also lags by up to 0.52 ms.
    side = np.clip(side, -.98, .98)
    if np.ndim(side):
        idx = np.arange(len(x))
        l = np.interp(idx - np.maximum(0.,side)*25., idx, x, left=0.)
        r = np.interp(idx + np.minimum(0.,side)*25., idx, x, left=0.)
    else:
        n = round(abs(side)*25)
        lag = np.pad(x,(n,0))[:len(x)]
        l, r = (lag,x) if side >= 0 else (x,lag)
    return np.stack([l*np.sqrt(1-side), r*np.sqrt(1+side)],axis=1)


def ambience_ir(shot):
    # Reflections off the street, opposite facades and recessed shopfronts.
    # A short scattering tail follows distinct, paired early returns.
    r = rng(90 + shot)
    t = clock(.48)
    stereo = np.zeros((len(t), 2))
    for ms, strength in [(3.4,.52),(8,.6),(14,.57),(21,.32),(32,.4),
                         (47,.28),(63,.23),(85,.16),(111,.10)]:
        pan = r.uniform(-.87,.87)
        delay = round((ms*r.uniform(.81,1.18))*.001*SR)
        stereo[delay,0] += strength*np.sqrt(1-pan)
        stereo[delay-round(pan*23),1] += strength*np.sqrt(1+pan)
    stereo += r.normal(size=stereo.shape)*(.026*smooth((t-.016)/.032)*np.exp(-(t-.038)/.073))[:,None]
    return stereo


IR = [ambience_ir(s) for s in range(3)]
CUT = .048
IN_OUT = smooth(T/.4) * smooth((T[-1]-T)/.6)
# The foreground drifts right as the camera glides left. In S2 the lens
# leaves the stool for the steam. S3 is practically stationary.
GLIDE = smooth(T/5)-.5
PUSH = smooth((T-5)/5)-.5


def place(name, voices, levels, bandwidths, reflections, follow=False):
    """Each voice has one continuous timeline and three pan positions.
    Crossfade the two microphone perspectives over 48 ms about the edit.
    levels are target take RMS, before master gain and film fades. With
    follow=True, preserve the source's own recession relative to take 1.
    """
    layer = np.zeros((N, 2))
    for s in range(3):
        a, b = s*SHOT, (s+1)*SHOT
        # Generous handles for wall returns on both sides of each splice.
        lo, hi = max(0,a-SR//2), min(N,b+SR//2)
        d = slice(lo,hi)
        core = slice(a-lo,b-lo)
        direct = np.zeros((hi-lo,2))
        for x, sides in voices:
            p = sides[s]
            direct += point(x[d], p[d] if np.ndim(p) else p)
        m = 1 << (hi-lo+len(IR[s])-1).bit_length()
        f = np.fft.rfftfreq(m, 1/SR)
        lp = 1./np.sqrt((1.+(f/bandwidths[s])**6)*(1.+(30./np.maximum(1.,f))**8))
        lp[0] = 0.
        z = np.fft.rfft(direct,n=m,axis=0)*lp[:,None]
        dry = np.fft.irfft(z,n=m,axis=0)[:hi-lo]
        bounce = z.mean(axis=1)/np.sqrt(1.+(f/3700)**4)
        wet = np.fft.irfft(np.fft.rfft(IR[s],n=m,axis=0)*bounce[:,None],n=m,axis=0)[:hi-lo]
        level = rms(dry[core])
        mic = dry + wet * (reflections[s]*level/rms(wet[core]))
        if s == 0 or not follow:
            reference = rms(mic[core])
        weight = np.ones(hi-lo)
        if s:
            weight *= smooth((T[d]-5*s)/CUT+.5)
        if s < 2:
            weight *= 1.-smooth((T[d]-5*(s+1))/CUT+.5)
        layer[d] += mic * (gain(levels[s])/reference * weight)[:,None]
    MIX[name] = layer * IN_OUT[:,None]


def town():
    r = rng(1)
    # An open gap between buildings. Independent rolling traffic in the
    # side streets and a shared, softer low rumble through the bricks.
    sources = []
    for side in [-.86,.84,-.17]:
        far = (.74*noise(r,63,250,tilt=-.6)+.51*noise(r,190,860,tilt=-.55)
               +.20*noise(r,640,3500,tilt=-.92))
        far *= 1 + .38*drift(r,1.6) + .13*drift(r,.23)
        sources.append((far, (side,side,side)))
    # Low engine harmonics carry round the corner as a distant vehicle
    # labours up through the gears. Its last swell fills the gap at 12 s.
    f = np.interp(T,[0,3.1,6.7,7.24,10.95,11.34,13.95,15.],
                    [51,58,75,60,79,63,72,69])
    a = phase(f+1.21*drift(r,.49)+.28*drift(r,.046))
    hum = .71*np.sin(a)+.48*np.sin(2*a+.21)+.24*np.sin(3*a+.71)
    hum *= (.23+.39*np.exp(-((T-6.2)/1.19)**2)+.83*np.exp(-((T-12.25)/1.94)**2))
    sources.append((hum,(.33,.47,.52)))
    place('Town air',sources,(-46,-47,-48),(4200,2600,1800),(.5,.63,.74))


def basin():
    r = rng(2)
    flex = rng(12)
    water, shell, spray = (np.zeros(N) for _ in range(3))
    # A damped metal shell loaded with water. The mode frequencies stay
    # put across the film. Impact size and trapped air change every time.
    modes = [(253,.137,.44),(414,.093,.74),(693,.080,.39),(1089,.066,.21),
             (1481,.038,.13),(2385,.033,.10),(3811,.021,.07)]
    for s in range(3):
        for j,frame in enumerate(IMPACTS):
            when = 5*s+(frame-1)/24
            size = (1.03,.88,.75,1.12,.94)[j]*r.uniform(.94,1.06)
            strength = gain(r.uniform(-2.7,2.7))
            t = clock(.68)
            ping = np.zeros(len(t))
            for f,tau,v in modes:
                # Coupled modes of the enamel wall. A small pitch excursion
                # dies away as water stops pressing against the steel.
                bend = flex.uniform(-.012,.008)*.025*(1.-np.exp(-t/.025))
                a = TAU*f*(t+bend)
                split = .26*np.sin(a*1.006+flex.uniform(-1.3,1.3))
                ping += (v*r.uniform(.78,1.2)*decay(t,.002,tau*r.uniform(.9,1.1))
                         *(.76*np.sin(a+r.uniform(-.4,.4))+split))
            put(shell,when+.001,strength*ping)
            # Initial dimple with a short broadband wet slap, then the
            # rising pitch of the entrained bubble as its neck closes.
            t = clock(.125)
            slap = (noise(r,380,2400,len(t))*.48+noise(r,2100,10500,len(t))*.37)
            put(water,when,strength*slap*decay(t,.00065,.0063*size))
            put(water,when,strength*.92*np.sin(phase(490/size*(1+.86*np.exp(-t/.008))))*decay(t,.0006,.012))
            f0 = r.uniform(975,1330)/size
            angle = phase(f0*(1.+r.uniform(.23,.45)*(1.-np.exp(-t/.012))))
            put(water,when+r.uniform(.006,.011),strength*1.28*decay(t,.00083,.013*size)
                *(np.sin(angle)+.13*np.sin(2*angle+.5)))
            # Uneven secondary drops thrown back by the crown.
            for i in range(r.integers(3,8)):
                dt = r.uniform(.018,.127)
                hz = r.uniform(1800,5050)
                bubble = np.sin(phase(hz*(1.+.19*smooth(t/.009))))
                fizz = .48*noise(r,1650,9200,len(t))
                put(spray,when+dt,strength*r.uniform(.09,.31)*(bubble+fizz)*decay(t,.00045,r.uniform(.002,.008)))
            put(spray,when+.009,strength*.14*noise(r,700,5600,len(t),-.48)*decay(t,.008,.029))
    place('Basin',[(water,(.09+.06*GLIDE,.34+.15*PUSH,.29)),
                   (shell,(.06+.06*GLIDE,.28+.15*PUSH,.12)),
                   (spray,(.09+.06*GLIDE,.39+.15*PUSH,.41))],
          (-49,-32,-24.5),(3400,8200,16300),(.81,.44,.16))


def pot():
    r = rng(3)
    # Broken turbulent pulses rise under a finer, changing veil of steam.
    swell = 1.+.36*drift(r,.43)+.19*drift(r,.13)
    steam = noise(r,940,9300,tilt=-.67)*(1+.31*drift(r,.076)+.21*drift(r,.019))
    steam += .72*noise(r,320,2350,tilt=-.53)*(1.+.34*drift(r,.28))
    broth = noise(r,110,640,tilt=-.25)*(.8+.29*drift(r,.16))
    # A few larger cavities open on top, briefly sending up more vapour.
    surge = np.zeros(N)
    gulp = np.zeros(N)
    for when in [.22,1.24,1.72,2.68,4.56,5.58,6.13,7.09,7.85,8.58,9.02,
                 10.16,11.19,12.34,12.68,13.76,14.29]:
        t = clock(.15)
        for j in range(r.integers(2,6)):
            f = r.uniform(165.,460.)
            ring = np.sin(phase(f*(1.+.42*smooth(t/.015))))
            froth = noise(r,280,1640,len(t),-.22)
            put(gulp,when,gain(r.uniform(-3.,3.))*(ring+.42*froth)*decay(t,.002,.014))
            when += r.uniform(.016,.068)
        t = clock(.60)
        put(surge,when-.048,gain(r.uniform(-3.,3.))*decay(t,.022,.155))
    steam *= .79*swell+.62*surge
    pops = np.zeros(N)
    k = .0
    while k < 15:
        k += r.exponential(.024)/(1.+1.25*surge[int(k*SR)])
        t = clock(.066)
        f = np.exp(r.uniform(np.log(255),np.log(3100)))
        amp = gain(r.uniform(-3,3))*swell[min(int(k*SR),N-1)]
        tone = np.sin(phase(f*(1.+r.uniform(.06,.44)*smooth(t/.011))))
        tau = r.uniform(.0028,.007)*np.sqrt(940/f)
        put(pops,k,amp*decay(t,.00051,tau)*(tone+.48*noise(r,.6*f,3*f,len(t))))
    # Leave the last little ring audible as this plume subsides.
    push = gain(1.75*PUSH)*(1.-.32*np.exp(-.5*((T-9.72)/.31)**2))
    place('Stockpot',[(steam*push,(-.13,-.19+.11*PUSH,-.54)),
                      ((.82*broth+.43*unit(gulp))*push,(-.12,-.21+.11*PUSH,-.47)),
                      (unit(pops)*.87*push,(-.12,-.16+.11*PUSH,-.57))],
          (-44,-24,-32),(3600,13200,4200),(.82,.27,.5))


def bike():
    r = rng(4)
    # Small single cylinder under load, running across wet stone.
    x = (T-2.54)*8.
    distance = np.sqrt(x*x+5.1**2)
    pan = .88*x/distance
    rev = np.interp(T,[0,1.32,1.84,2.02,2.2,3.65,4.5,5.1,6.,15.],
                      [58,69,70,60,56,65,68,62,54,47])
    rev += .92*drift(r,.26)+.18*drift(r,.034)
    ph = phase(rev*(1.-8*x/(343*distance))) + .092*drift(r,.031)
    power = (1.+.10*drift(r,.042)-.38*np.exp(-((T-1.995)/.15)**2))
    motor = np.zeros(N)
    for k,mag in enumerate([.25,.84,.60,.49,.53,.33,.24,.24,.18,.15,.10,.08,.07,.06,.05,.04],1):
        motor += mag*np.cos(k*.5*ph-.21*k+(.1 if k < 7 else .49)*drift(r,.16))
    motor *= power
    exhaust = noise(r,85,890,tilt=-.6)*(.29+.31*(.5+.5*np.cos(ph*.5))**4)
    # Each firing excites a short, slightly irregular exhaust crack.
    # The higher resonances are most apparent at closest approach.
    clatter = np.zeros(N)
    t = clock(.031)
    for i in np.where(np.diff(np.floor(ph/(2*TAU)))>0)[0]:
        air = noise(r,455,2580,len(t),-.32)
        impulse = .6*air + np.sin(TAU*r.uniform(512,537)*t)+.58*np.sin(TAU*874*t)
        put(clatter,i/SR+r.uniform(.0002,.0016),gain(r.uniform(-3,3))*decay(t,.00058,.0042)*impulse)
    exhaust += .61*clatter*power*(5.1/distance)
    wheel = (noise(r,340,2150,tilt=-.36)+.57*noise(r,1650,8150,tilt=-.48))*(1+.24*drift(r,.063))
    wake = .23+.62*np.exp(-((T-2.74)/.132)**2)+.44*np.exp(-((T-2.91)/.17)**2)
    approach = (5.1/distance)**1.32*np.exp(-.34*np.maximum(T-3.1,0))
    place('Motorbike',[((motor+exhaust)*approach,(pan,.87,.77)),
                       (wheel*wake*approach**1.28,(pan,.8,.72))],
          (-22.5,-26,-29),(8900,1700,760),(.45,.71,.92),follow=True)


def kerb():
    """Residual trickles and isolated impacts, no curtain of falling rain."""
    r = rng(5)
    streams = []
    for i,side in enumerate([(-.78+.26*GLIDE,-.71,-.86),(.64+.26*GLIDE,.82,.74),(-.31+.33*GLIDE,-.45,-.64)]):
        sound = np.zeros(N)
        # Patches draining unevenly off different lips of stone.
        time = r.uniform(-.4,.36)
        while time < 15:
            time += r.uniform(.31,1.66)
            for j in range(r.integers(1,5)):
                time += r.uniform(.047,.19)
                t = clock(.102)
                size = r.uniform(.6,1.42)
                a = gain(r.uniform(-3.,3.))
                wet = (.53*noise(r,450,3200,len(t),-.39)
                       +.29*noise(r,2500,10400,len(t),-.21))
                put(sound,time,a*wet*decay(t,.00038,.0048*size))
                if r.random() < .48:
                    # Brief air bubbles in puddles. Others strike bare stone.
                    angle = phase(r.uniform(1000,2360)/size*(1.+.36*smooth(t/.008)))
                    put(sound,time+.004,a*.53*np.sin(angle)*decay(t,.0005,.0068*size))
                if r.random() < .65:
                    put(sound,time+r.uniform(.006,.031),a*.22*noise(r,770,5200,len(t))*decay(t,.001,.009))
        # Narrow erratic runnel over stones. It opens into little rasps.
        trickle = noise(r,650,4300,tilt=-.39)*(.9+.58*drift(r,.34)+.28*drift(r,.043))
        t = clock(.044)
        time = 0.
        while time < 15:
            time += r.exponential(.016)
            f = r.uniform(560,2400)
            put(trickle,time,gain(r.uniform(-3.,3.))*3.*decay(t,.00054,.0037)
                *np.sin(phase(f*(1.-.25*np.exp(-t/.004)))))
        sound = 16.*np.tanh(unit(sound)/16.)
        streams.append(((sound+unit(trickle)*.86)*[1.,.74,.53][i],side))
    place('Street water',streams,(-32,-41,-44),(10100,4900,3600),(.32,.67,.87))


def breezes():
    r = rng(6)
    # One source of wind, with the sound following it across the gap.
    gust_times = [.62, 1.28, 3.93, 5.81, 7.43, 8.91, 10.96, 12.51, 14.42]
    gusts = [(v,r.uniform(.19,.51),gain(r.uniform(-3.,3.))) for v in gust_times]
    def pressure(lag):
        return sum(a*np.exp(-((T-v-lag)/w)**2) for v,w,a in gusts)

    shoots, laundry = [], []
    for k,p in enumerate([(.78,.63,.76),(.21,.85,.88),(-.66,-.79,-.61)]):
        env = pressure(.11*k)
        leaf = noise(r,1450,10200,tilt=-.88)*(.75+.51*drift(r,.055)+.28*drift(r,.014))
        # Broad movement of laundry round the line, with tiny separate
        # scritches as stiff, wet leaves turn against each other.
        cloth = noise(r,106,670,tilt=-.72)*(1.+.28*drift(r,.24))
        plant = noise(r,440,2400,tilt=-.78)*(.72+.37*drift(r,.093))
        ticks = np.zeros(N)
        when = .0
        while when < 15.:
            when += r.uniform(.015,.101)
            t = clock(r.uniform(.024,.116))
            put(ticks,when,gain(r.uniform(-3.,3.))*noise(r,r.uniform(900,3800),8050,len(t),-.63)
                *decay(t,r.uniform(.001,.01),r.uniform(.007,.028)))
        tone = .44*leaf+.32*unit(ticks)+.77*plant
        shoots.append((tone*(.32+.77*env),p))
        laundry.append((cloth*(.28+.82*env)*[.75,1.17,.88][k],p))
    place('Wet leaves',shoots,(-35.5,-41,-45),(8200,5600,3500),(.54,.65,.88))
    place('Laundry',laundry,(-35.5,-43,-48),(2100,1300,900),(.66,.78,.93))

    hem = (.21*noise(r,112,720,tilt=-.8)+.10*noise(r,490,4300,tilt=-.75))
    hem *= (.25+pressure(.27))*(1.+.62*drift(r,.064))
    for v,_,amount in gusts:
        # Slack billow, a tightening snap and a softer rebound.
        sec = v+r.uniform(.10,.31)
        for j in range(r.integers(1,4)):
            t = clock(.19)
            cloth = noise(r,86,380,len(t),-.24)
            folds = noise(r,350,2800,len(t),-.29)
            flap = cloth*decay(t,.012,.043)+.42*folds*decay(t,.0026,.018)
            flap += .68*np.sin(phase(102+152*np.exp(-t/.016)))*decay(t,.002,.025)
            put(hem,sec,flap*amount*gain(r.uniform(-3,3))*(.74**j))
            sec += r.uniform(.079,.181)
    place('Canvas',[(hem,(-.19,.095,.36))],(-42,-33.5,-37.5),(2400,6900,5400),(.85,.35,.56))


def fan():
    r = rng(7)
    # Slight slip under changing load. The rotating blades chop the
    # turbulent airflow. The stator buzz is locked to the supply.
    slow = drift(r,1.77)
    shaft = phase(19.45 + .36*slow + .12*drift(r,.24) + .033*drift(r,.04))
    ripple = phase(100.+.016*drift(r,1.7))
    stator = (.49*np.sin(ripple)+.25*np.sin(1.004*ripple+.5)
              +.12*np.sin(2*ripple)+.075*np.sin(3*ripple+.72))
    blades = (.46*np.sin(3*shaft)+.27*np.sin(6*shaft+.7)
              +.21*np.sin(9*shaft+.72)+.08*np.sin(15*shaft))
    movement = .88+.17*slow+.08*drift(r,.35)
    draught = (.55*noise(r,170,670,tilt=-.64)+.29*noise(r,520,3050,tilt=-.79))
    hinge = noise(r,850,1900,tilt=-.51)*(.5+.5*np.sin(shaft))**8
    draught *= (1.+.12*np.sin(shaft)+.28*np.sin(3*shaft+.21)+.13*drift(r,.15))
    fan = stator+movement*(blades+draught+hinge*.38)
    place('Fan',[(fan,(-.19,-.48,-.67))],(-51,-30.8,-38.5),(1550,6600,2500),(.89,.44,.68))


def metal():
    r = rng(8)
    steel = np.zeros(N)
    # Light touches of two different utensils on their hooks, with
    # a tiny scrape leading each group and sporadic rebounds.
    for when,which in [(1.54,0),(3.85,1),(5.82,1),(7.48,0),(8.76,1),
                       (10.83,0),(12.72,1),(13.87,0)]:
        modes = [[(631,.074,.49),(1167,.122,.76),(1873,.143,.53),(2961,.062,.42),
                  (3910,.046,.33),(6130,.025,.15)],
                 [(981,.043,.33),(1472,.088,.72),(2314,.079,.59),(3851,.036,.45),
                  (5340,.026,.28),(7477,.021,.17)]][which]
        t = clock(.159)
        scrape = noise(r,610,5100,len(t),-.21)*(1.+.78*drift(r,.008,t))
        put(steel,when-.093,scrape*decay(t,.03,.051)*.22)
        strength = gain(r.uniform(-3.,3.))
        for j in range(r.integers(1,4)):
            t = clock(.63)
            hit = .41*noise(r,200,8300,len(t))*decay(t,.00023,.005)
            for f,tau,v in modes:
                phi = r.uniform(-3,3)
                # Splitting of modes from a slightly out-of-round shell.
                doublet = np.sin(TAU*f*t+phi)+.56*np.sin(TAU*f*1.0052*t+phi+.31)
                hit += v*r.uniform(.65,1.11)*doublet*decay(t,.00085,tau*r.uniform(.74,1.08))
            put(steel,when,strength*hit)
            when += r.uniform(.038,.152)
            strength *= r.uniform(.31,.64)
    place('Ladles',[(steel,(-.09,.04,-.51))],(-56,-36.5,-47),(2400,11400,3700),(.94,.46,.69))


def alley():
    r = rng(9)
    wood = np.zeros(N)
    # A far door moving in its jamb, a metal catch trailing the wood.
    for when,level,count in [(.91,.42,1),(4.31,1.,2),(6.32,.45,1),(8.98,.56,2),(12.47,.57,1)]:
        t = clock(.46)
        for j in range(count):
            knock = .68*noise(r,103,850,len(t)) * decay(t,.002,.042)
            for f,tau,w in [(91,.063,.81),(161,.077,1.),(282,.057,.71),(412,.031,.34),(687,.03,.19)]:
                knock += np.sin(TAU*f*t)*w*decay(t,.0021,tau)*gain(r.uniform(-3,3))
            put(wood,when,knock*level)
            when += r.uniform(.092,.17)
            level *= .53
        for j in range(r.integers(2,5)):
            click = noise(r,780,3250,len(t))+.75*np.sin(TAU*969*t)+.61*np.sin(TAU*1735*t)
            put(wood,when,level*click*decay(t,.00071,.017))
            when += r.uniform(.026,.078)
            level *= .69
    place('Alley door',[(wood,(.42,.63,.77))],(-43,-48,-51),(2300,1500,1100),(.97,1.04,1.18))


def band_share(x):
    # One-sided Parseval energy, pooled across both channels. All analysis
    # windows are even length. Count DC and the Nyquist bin once each.
    energy = np.sum(abs(np.fft.rfft(x,axis=0))**2,axis=1)
    energy[[0,-1]] *= .5
    freq = np.fft.rfftfreq(len(x),1/SR)
    edges = np.searchsorted(freq,[200,2000])
    bands = np.array([part.sum() for part in np.split(energy,edges)])
    assert np.isclose(2*bands.sum()/len(x), np.sum(x*x))
    return 100*bands/bands.sum()


def correlation(x):
    return np.corrcoef(x.T)[0,1]


def peak(x):
    return np.max(abs(x))


def measure(path, master):
    # Re-open the actual PCM. Only the separate layer measurements need
    # the float mix, since the deliverable is a single stereo print.
    with wave.open(str(path),'rb') as stream:
        assert stream.getparams()[:5] == (2,2,SR,N,'NONE')
        data = stream.readframes(N)
    pcm = np.frombuffer(data,dtype='<i2').astype(np.int32).reshape(N,2)
    x = pcm/32768.
    assert db(peak(x)) < -3
    assert -.2 < correlation(x) < .9
    assert not np.any(x[[0,-1]])
    assert np.all(np.max(abs(x.reshape(-1,SR//100,2)),axis=(1,2)) > 0)
    report = [
        '## Measurements',
        '',
        f'`ambience.wav` runs **{len(x)/SR:.3f} seconds** at {SR:,} Hz. It contains {len(x):,} '
        f'stereo sample frames ({x.size:,} individual signed 16-bit PCM samples). '
        'The checks below use the exported samples. No listening test was available.',
        '',
        f'Peak is **{db(peak(x)):.2f} dBFS**, RMS is **{db(rms(x)):.2f} dBFS** and left/right '
        f'correlation is **{correlation(x):.4f}**. Averaging L and R to mono changes RMS by '
        f'{db(rms(x.mean(axis=1))/rms(x)):.2f} dB.',
        '',
        '### Levels and spectrum',
        '',
        'Peak takes the largest absolute sample in either channel. RMS averages squares over '
        'both channels, with 32,768 counts as full scale. Band shares use summed FFT energy '
        'across the two channels, with 200 Hz and 2 kHz assigned to the bands starting there.',
        '',
        '| Span | Peak dBFS | RMS dBFS | L/R correlation | Below 200 Hz | 200 Hz–2 kHz | Above 2 kHz |',
        '|---|---:|---:|---:|---:|---:|---:|',
    ]
    for label,y in zip(('Full film','S1','S2','S3'),[x]+np.split(x,3)):
        low,mid,high = band_share(y)
        report.append(f'| {label} | {db(peak(y)):.2f} | {db(rms(y)):.2f} | {correlation(y):.4f} '
                      f'| {low:.2f}% | {mid:.2f}% | {high:.2f}% |')
    report.extend(['','| Seconds | Peak dBFS | RMS dBFS |','|---|---:|---:|'])
    for i,y in enumerate(np.split(x,15)):
        report.append(f'| {i}–{i+1} | {db(peak(y)):.2f} | {db(rms(y)):.2f} |')

    report.extend(['','### Layer RMS in dBFS','',
        'Each layer includes its wall returns, camera changes, master gain and fades. '
        'These measurements precede the final 16-bit dither. Bold marks the loudest layer in each shot.',
        '','| Layer | S1 | S2 | S3 |','|---|---:|---:|---:|'])
    layers = {name:np.array([db(master*rms(y)) for y in np.split(track,3)])
              for name,track in MIX.items()}
    leaders = np.max(list(layers.values()),axis=0)
    for name,values in layers.items():
        cells = [f'**{v:.2f}**' if v==m else f'{v:.2f}' for v,m in zip(values,leaders)]
        report.append('| '+name+' | '+' | '.join(cells)+' |')
    diff = leaders-layers['Town air']
    assert np.all((diff >= 20.) & (diff <= 30.))
    report.extend(['',f'The continuous town bed sits {diff[0]:.1f}, {diff[1]:.1f} and {diff[2]:.1f} dB '
                   'below the leading layer in S1, S2 and S3 respectively.',
        '', '### Edit checks', '',
        'Each perspective change uses complementary raised cosines over 48 ms, centred on the cut. '
        'The outer fades run 400 ms in and 600 ms out. Both endpoints are zero. '
        'Every 10 ms block contains signal.',
        '', 'The maximum step compares adjacent samples within one channel across the full ±100 ms window. '
        'The last column isolates the pair straddling the cut.',
        '', '| Cut | Max step in counts | Fraction of full scale | Later sample | Step across cut |',
        '|---|---:|---:|---|---:|'])
    for cut in (5,10):
        k = cut*SR
        origin = k-SR//10
        steps = abs(np.diff(pcm[origin:k+SR//10+1],axis=0))
        i,ch = np.unravel_index(steps.argmax(),steps.shape)
        step = steps[i,ch]
        report.append(f'| {cut} s | {step} | {step/32768:.7f} | {(origin+i+1)/SR:.6f} s '
                      f'{"LR"[ch]} | {steps[SR//10-1].max()} counts |')

    report.extend(['','### Water cues','',
        'Each film frame spans 2,000 sample frames. The table compares basin RMS with the summed '
        'background over the first 50 ms of each impact. Positive values put the strike above the background.',
        '', '| Local frame | S3 onset | S3 sample index from zero | S1 | S2 | S3 |',
        '|---:|---:|---:|---:|---:|---:|'])
    background = sum(y for key,y in MIX.items() if key!='Basin')
    for frame in IMPACTS:
        offset = (frame-1)*(SR//24)
        differences = []
        for s in range(3):
            start = SHOT*s+offset
            seg = slice(start,start+SR//20)
            strike = MIX['Basin'][seg]
            differences.append(db(rms(strike)/rms(background[seg])))
            assert np.argmax(np.max(abs(strike),axis=1)) < SR//24
        report.append(f'| {frame} | {start/SR:.6f} s | {start:,} | '+
                      ' | '.join(f'{v:+.1f} dB' for v in differences)+' |')
    return '\n'.join(report)+'\n'


def write():
    mix = sum(MIX.values())
    master = gain(-3.9)/peak(mix)
    mix *= master
    assert np.all(np.isfinite(mix)) and peak(mix) < gain(-3.)
    r = rng(20)
    # Triangular dither at the last conversion. Keep the endpoints clean.
    pcm = np.rint(mix*32768 + r.random(mix.shape)-r.random(mix.shape)).astype('<i2')
    pcm[[0,-1]] = 0
    path = ROOT/'ambience.wav'
    tmp = path.with_suffix('.tmp')
    with wave.open(str(tmp),'wb') as stream:
        stream.setparams((2,2,SR,N,'NONE','not compressed'))
        stream.writeframes(pcm.tobytes())
    report = measure(tmp, master)
    tmp.replace(path)
    notes = ROOT/'SOUNDNOTES.md'
    if notes.exists():
        plan = notes.read_text(encoding='utf8').partition('## Measurements')[0]
        tmp = notes.with_suffix('.tmp')
        tmp.write_text(plan.rstrip()+'\n\n'+report,encoding='utf8')
        tmp.replace(notes)
    print(path)
    print(report)


if __name__ == '__main__':
    town()
    kerb()
    breezes()
    fan()
    metal()
    alley()
    basin()
    pot()
    bike()
    write()
