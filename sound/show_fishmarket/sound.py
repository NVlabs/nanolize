"""The First Weighing. Render an original 15 second stereo location track.

Run with Blender's standalone Python and numpy. All generators operate in
continuous film time. Only the virtual microphone changes at the picture cuts.
"""
from pathlib import Path
import wave
import math
import numpy as np

HERE = Path(__file__).resolve().parent
SR, FPS = 48000, 24
N = SR * 15
T = np.arange(N) / SR
TAU = 2 * np.pi
CUTS = (5., 10.)
DISSOLVE = .050
# Editorial estimates, frames numbered from 1 in each shot.
PAIL_FRAMES = (11, 34, 62, 81, 109)
RELEASE_FRAME = 64
FLICKER_FRAME = 73

def at(shot, frame):
    return 5 * (shot-1) + (frame-1) / FPS

def rng(i):
    return np.random.default_rng(19761100 + i)

def rms(x):
    return float(np.sqrt(np.mean(x*x)))

def unit(x):
    return x / max(1e-12, rms(x))

def db(x):
    return 20 * math.log10(max(1e-12, x))

def peak(x):
    return np.max(np.abs(x))

def ease(x):
    return .5 - .5*np.cos(np.pi*np.clip(x, 0., 1.))

def window(t, duration, attack, release):
    return ease(t / attack) * ease((duration-t) / release)

def timeline(sec):
    return np.arange(round(sec * SR)) / SR

def stamp(dst, start, sound):
    i = round(start * SR)
    a,b = max(i,0), min(i+len(sound),len(dst))
    if b > a:
        dst[a:b] += sound[a-i:b-i]

def mod(r, step, t=T):
    """Smooth random contour with independently drawn knot heights."""
    q = t / step
    i = q.astype(int)
    v = r.uniform(-1., 1., i[-1] + 2)
    return v[i] + (v[i+1] - v[i]) * ease(q-i)

def phase(hz):
    return np.cumsum(hz) * (TAU/SR)

def texture(r, low, high, n=N, tilt=0., order=3):
    """Stationary band of random pressure. Tilt is amplitude/octave in powers of f."""
    f = np.fft.rfftfreq(n, 1/SR)
    f[0] = 1.
    band = (f/low)**tilt / np.sqrt((1+(low/f)**(2*order))*(1+(f/high)**(2*order)))
    band[0] = 0
    spec = r.standard_normal(len(f)) + 1j*r.standard_normal(len(f))
    return unit(np.fft.irfft(band*spec,n))

def taps(r, start, stop, low, high):
    t = start
    while t < stop:
        yield t
        t += r.uniform(low, high)

def level(r):
    return 10.**(r.uniform(-3,3)/20.)

def field(sound, focus=0.):
    """Two extended sources, with shared low-frequency pressure.

    Retain some common treble for a small patch of running water, but let
    high frequencies decorrelate almost completely over the open quay.
    """
    a, b = np.fft.rfft(sound()), np.fft.rfft(sound())
    f = np.fft.rfftfreq(N,1/SR)
    coherence = focus + (.84-focus)/(1+(f/318)**2.5)
    mid = (a+b)*(.5*np.sqrt(1+coherence))
    side = (a-b)*(.5*np.sqrt(1-coherence))
    return np.column_stack((np.fft.irfft(mid+side),np.fft.irfft(mid-side)))

def bite(t, tau, rise=.0004):
    return (1-np.exp(-t/rise))*np.exp(-t/tau)*ease((t[-1]-t)/(.2*t[-1]))

def modes(r, t, resonances):
    """Damped partials of a struck object. Each triple is Hz, decay, pressure."""
    s = np.zeros_like(t)
    for freq, tau, gain in resonances:
        s += np.sin((TAU*freq)*t + r.uniform(-.32,.32))*bite(t,tau)*gain
    return s

def foam(r, freq, tau, rise):
    # An entrained bubble contracts slightly while ringing. Keep the attack
    # finite even for the very short, high-pitched bubbles of the rivulet.
    t = timeline(7*tau+.001)
    p = TAU*freq*((1+rise)*t + rise*tau*np.expm1(-t/tau))
    return np.sin(p)*bite(t,tau,min(.00065,.4/freq))

def trickle(r, freq, density):
    # Air pockets bunch at the leading edge of each little surge of water.
    out = np.zeros(N)
    flow_rate = .52+.34*mod(r,.30)+.14*mod(r,.043)
    h = .001
    while h<15:
        active = flow_rate[int(h*SR)]
        f = np.clip(freq * (1.12-.34*active)*np.exp(r.normal(0,.47)), 310., 7800.)
        tau = r.uniform(2.7,8.2) / f**.98
        stamp(out,h,level(r)*foam(r,f,tau,r.uniform(.025,.19)))
        h += r.uniform(.11,1.89)/(density*(.25+1.55*active))
    hiss = texture(r, freq*.57, freq*2.8, tilt=-.48)
    flow = texture(r, freq*.17, freq*.9, tilt=-.66)
    return (.82*unit(out)+.40*hiss*(1+.65*mod(r,.032))+.82*flow)*(.31+1.28*flow_rate)

def gurgle(r, freq, duration):
    # A pocket of trapped air empties in a train of ever smaller bubbles.
    t = timeline(duration)
    burst = np.zeros_like(t)
    h = .0
    while h < duration*.89:
        u = h/duration
        f = freq*(.75+1.28*u)*r.uniform(.73,1.41)
        stamp(burst,h,level(r)*foam(r,f,5.6/f,.19))
        h += r.uniform(.004,.025)*(1.25-.84*u)
    spray = texture(r,.85*freq,3.7*freq,len(t),-.51)
    return (burst+.10*spray)*window(t,duration,duration*.12,duration*.37)

# Common weather drives separate textures, canvas and hardware.
GUST = .64 + .15*mod(rng(1),.82)
for t0, width, amp in ((1.73,.64,.63),(3.94,.42,.25),(6.71,.52,.55),
                       (8.89,.32,.21),(11.8,.96,.32),(14.1,.32,.16)):
    GUST += amp * np.exp(-.5*((T-t0)/width)**2)

def air():
    r = rng(2)
    def draught():
        return (texture(r,65,610,tilt=-.51) + .26*texture(r,480,4200,tilt=-.79))*(1+.13*mod(r,.48))
    return field(draught)

def wind():
    r = rng(3)
    # Wind works in through the open right side first. The force reaches
    # the row of roof posts a fraction of a second later.
    def whuff():
        return (texture(r,52,335,tilt=-.45) +
                texture(r,240,1070,tilt=-.74)*GUST**.7*.64 +
                texture(r,940,4150,tilt=-.81)*GUST**1.3*.19)*(1+.22*mod(r,.43))
    air = field(whuff)
    air[:,0] *= np.interp(T-.18,T,GUST)
    air[:,1] *= np.interp(T+.18,T,GUST)
    # Air over the edge of the corrugations. A drifting band of noise,
    # strongest in the gusts. Two quadratures avoid a pure whistle.
    edge = phase(182+142*GUST+39*mod(r,.37))
    throat = np.sin(edge)*texture(r,2,41) + np.cos(edge)*texture(r,2,41)
    air += (throat*GUST**2)[:,None]*[.24,.09]
    return air

def harbour():
    r = rng(4)
    def under_wall():
        # Short chop builds against stone, breaks and runs back in smaller tongues.
        wash, spat, lap = np.zeros(N), np.zeros(N), np.zeros(N)
        for h in taps(r,-.8,15,.42,1.28):
            t = timeline(r.uniform(.86,1.66))
            amp = level(r)
            stamp(wash,h,amp*window(t,t[-1],.32,.72))
            if r.random() < .83:
                stamp(lap,h+.31,amp*gurgle(r,r.uniform(280,515),r.uniform(.16,.44)))
            for k in range(r.integers(2,6)):
                u = timeline(r.uniform(.065,.45))
                stamp(spat,h+r.uniform(.19,.85),amp*level(r)*window(u,u[-1],.032,.28))
        deep = texture(r,78,430,tilt=-.4)
        splash = texture(r,430,3760,tilt=-.7)
        return (deep*(.29+wash)+.47*splash*(.32*wash+spat) +
                .32*trickle(r,743,66)*(.27+spat) + 1.31*lap)
    return field(under_wall,.12)

def diesel():
    r = rng(5)
    # A distant six-cylinder four-stroke near 560 RPM. Unequal firing impulses
    # with a little governor hunting, valve noise and load variation.
    speed = 562 + 7*mod(r,1.53) + 3*mod(r,.29) + 1.7*mod(r,.044)
    crank = phase(speed/60)
    firing = crank*3+.021*np.sin(crank*.5)
    body = np.zeros(N)
    for k, a in enumerate([.17,1.,.72,.32,.27,.20,.10,.09,.05],1):
        body += a*np.sin(k*firing+r.uniform(0,TAU))*(1+.18*mod(r,.47))
    load = 1+.16*np.sin(.5*crank)+.10*np.sin(crank+1.4)+.09*mod(r,.08)
    clatter = texture(r,148,645,tilt=-.75)*(.09+.76*(.5+.5*np.cos(firing))**5)
    exhaust = texture(r,58,198,tilt=-.5)*(.19+.41*(.5+.5*np.cos(firing-1.93))**3)
    return (body+clatter+exhaust)*load*(1+.15*mod(r,.89))

def drain():
    r = rng(6)
    def thread():
        stream = trickle(r,1260,155) + .80*texture(r,150,694,tilt=-.33)*(1+.52*mod(r,.38))
        for h in taps(r,r.uniform(.29,1.4),15,.73,2.36):
            stamp(stream,h,level(r)*2.7*gurgle(r,r.uniform(450,834),r.uniform(.14,.36)))
        return stream
    return field(thread,.23)

def drop(r, bowl):
    # Wet contact, air entrainment a few milliseconds later, then spray.
    t = timeline(.265)
    if bowl:
        body = [(196,.058,.45),(323,.043,.27),(484,.024,.20),(855,.011,.1)]
        f = r.uniform(740,1150)
    else:
        body = [(368,.017,.36),(670,.012,.19),(1080,.007,.07)]
        f = r.uniform(1150,2010)
    sound = modes(r,t,body)
    sound += bite(t,.006)*texture(r,465,3820,len(t),-.74)*.45
    sound += bite(t,.018)*texture(r,1810,8200,len(t),-.44)*.16
    cavity = r.uniform(.007,.016)
    plip = foam(r,f,r.uniform(.006,.011),.265)
    stamp(sound,cavity,1.13*plip)
    # Short comb of returns from inside the pail. The ledge is open.
    if bowl:
        stamp(sound,cavity+.0013,.28*plip)
        stamp(sound,cavity+.0031,.19*plip)
    for _ in range(r.integers(4,11)):
        b = foam(r,r.uniform(1680,4650), r.uniform(.001,.004),.14)
        stamp(sound,.013+r.exponential(.018),.18*level(r)*b)
    return sound

def bucket():
    r = rng(7)
    out = np.zeros(N)
    times = [.31,1.36,2.18,3.31,4.37]+[at(2,f) for f in PAIL_FRAMES]+[10.41,11.24,12.38,13.31,14.37]
    for h in times:
        stamp(out,h,level(r)*drop(r,True))
        if r.random() < .52:
            stamp(out,h+r.uniform(.082,.173),.21*drop(r,False))
    return out

def melt():
    r = rng(8)
    runoff = field(lambda: trickle(r,1770,142),.49)
    # One thread briefly checks as the large drop gathers at its lip.
    release = at(3,RELEASE_FRAME)
    current = 1+.29*mod(r,.54)-.28*window(T-release+.48,.75,.34,.17)
    return runoff * current[:,None]

def wrack():
    # Faster threads slide together below the cheek. Small channels in the
    # crushed ice open and close, flexing the wet ribbon in short strokes.
    r = rng(20)
    out = np.zeros((N,2))
    for h in (.43,1.67,2.94,4.22,5.18,6.11,7.31,8.6,9.61,10.36,11.06,11.71,12.93,13.90):
        dur = r.uniform(.23,.59)
        t = timeline(dur)
        q = ease(t/dur)
        trickling = np.zeros(len(t))
        for delay in taps(r,.015,dur*.8,.047,.15):
            little = gurgle(r,r.uniform(1340,2370),r.uniform(.051,.125))
            stamp(trickling,delay,little*level(r))
        # Soft underside of the weed against the ice beneath the sharper fizz.
        brush = texture(r,284,1310,len(t),-.61)*(.17+.14*mod(r,.034,t))
        fizz = texture(r,2350,6970,len(t),-.46)*(.072+.055*mod(r,.013,t))
        water = (trickling+brush+fizz)*window(t,dur,dur*.41,dur*.46)
        pan = -.11+.34*q
        stamp(out,h,level(r)*water[:,None]*np.sqrt(np.column_stack([1-pan,1+pan])))
    return out

def beads():
    r = rng(9)
    out = np.zeros(N)
    main = at(3,RELEASE_FRAME)
    for h in [.42,1.89,2.75,4.2, 5.91,6.55,7.91,9.13,9.77, 10.24,11.46,main+.112,13.68,14.52]:
        hero = abs(h-main-.112)<.001
        amp = 1.32 if hero else .84*level(r)
        # A small adhesion sound before the drop lands on the lower wet ledge.
        stamp(out,h-.112,(.19 if hero else .09)*amp*foam(r,2480,.004,.16))
        if hero:
            # A faint crepitation as the meniscus parts, then free fall.
            u = timeline(.067)
            neck = texture(rng(72),2100,7150,len(u),-.61)
            stamp(out,main-.053,.042*neck*window(u,.067,.049,.017))
        stamp(out,h,amp*drop(r,False))
        stamp(out,h+r.uniform(.049,.105),.16*amp*drop(r,False))
    return out

def puddle():
    # Distinct little ring sources across the reflective strip of stone.
    r = rng(11)
    out = np.zeros((N,2))
    for h in taps(r,.14,15,.115,.68):
        f = r.uniform(1270,3680)
        t = timeline(.062)
        ring = .38*bite(t,.004,.00025)*texture(r,1400,8200,len(t),-.48)
        stamp(ring,r.uniform(.003,.010),foam(r,f,r.uniform(.002,.005),.10))
        if r.random()<.35:
            stamp(ring,.019,.25*foam(r,f*1.43,.002,.12))
        p = r.uniform(-.68,.68)
        stamp(out,h,level(r)*ring[:,None]*np.sqrt([1-p,1+p]))
    return out

def halyards():
    r = rng(12)
    out = np.zeros(N)
    for t0 in (.62,2.28,3.81,5.27,6.1,7.18,9.32,10.83,12.28,13.98):
        amp = level(r)
        t = timeline(.26)
        # Rope drags first. Contact excites the same hollow spar, with a
        # shorter, brighter knock against the hardware on the rebound.
        stamp(out,t0-.17,.048*amp*texture(r,360,2650,len(t),-.74)*window(t,.201,.125,.056))
        h = t0
        for j in range(r.integers(1,4)):
            tube = modes(r,t,[(296,.042,.26),(528,.031,.37),(963,.026,.27),
                              (1782,.021,.18),(2828,.034,.09)])
            hit = texture(r,280,4670,len(t),-.74)*bite(t,.009,.00136)
            pin = modes(r,t,[(1813,.066,.12),(3267,.039,.09),(4176,.030,.06)])
            stamp(out,h,amp*level(r)*(.84*tube+.76*hit+pin*(.45+j*.66)))
            h += r.uniform(.083,.263)
            amp *= r.uniform(.26,.74)
    return out

def cloth(r, starts, stiff):
    # Coarse folds fill, then buckle in quick succession. High sounds from
    # the stiff fabric's smaller folds ride those same pressure changes.
    out = np.zeros(N)
    for t0 in starts:
        t = timeline(r.uniform(.46,.84))
        w = window(t,t[-1],.24,.27)
        low = 185 if stiff else 79
        billow = texture(r,low,low*4,len(t),-.52)
        rub = texture(r,low*4,low*22,len(t),-.75)
        flex = (.71+.29*mod(r,.035,t))*(.89+.11*mod(r,.009,t))
        y = (.57*billow+rub*(.49 if stiff else .29))*w*flex
        for h in taps(r,.106,t[-1]-.13,.053,.17):
            u = timeline(r.uniform(.078,.147))
            flap = texture(r,low,low*2.8,len(u),-.30)
            flap += .61*texture(r,low*3.4,low*16,len(u),-.64)
            stamp(y,h,flap*level(r)*window(u,u[-1],r.uniform(.009,.03),.089))
            if stiff:
                for _ in range(8):
                    v = timeline(.027)
                    snap = texture(r,1270,7360,len(v),-.61)
                    stamp(y,h+r.uniform(0,.068),.40*snap*bite(v,.004,.0006))
        stamp(out,t0,level(r)*y)
    return out * GUST

def canvas():
    return cloth(rng(13),(.26,1.24,1.84,3.51,4.14,6.28,8.59,11.38,13.81),False)

def apron():
    return cloth(rng(14),(1.6,3.76,5.56,6.45,7.71,8.58,11.73,13.95),True)

def lot_chain():
    r = rng(15)
    out = np.zeros(N)
    for h in (1.12,1.91,2.51,4.14,6.7,7.23,9.12,11.65,13.97):
        t = timeline(.16)
        # Friction at a link; a short descending rasp under load.
        f = r.uniform(541,725) * (1.19-1.86*t+.11*mod(r,.013,t))
        grain = texture(r,980,3520,len(t),-.41)
        a = phase(f)
        squeak = (.54*np.sin(a)+np.sin(2*a)+.24*np.sin(3*a))*(.77+.29*grain)
        stamp(out,h-.125,.095*window(t,.16,.061,.079)*squeak)
        for j in range(r.integers(2,5)):
            t = timeline(.23)
            bell = modes(r,t,[(1431,.016,.21),(2524,.022,.26),
                              (3591,.045,.33),(5092,.032,.19)])
            tap = texture(r,885,6067,len(t),-.54)*bite(t,.0037)
            stamp(out,h+j*r.uniform(.025,.047),level(r)*(.52*tap+bell)*(.69**j))
    return out

def fluorescent():
    r = rng(16)
    # UK mains and a loose lamination in a second ballast further back.
    cycles = phase(50+.048*mod(r,.83))
    core = (.87*np.sin(cycles*2)+.19*np.sin(2.0039*cycles+.85)
            +.42*np.sin(3.999*cycles+.76)+.25*np.sin(cycles*6)
            +.15*np.sin(cycles*8)+.09*np.sin(cycles*12+.3))
    hum = .28*np.sin(1.994*cycles+.73)+.12*np.sin(4.007*cycles)
    fuzz = texture(r,634,3200,tilt=-.37)*(.088+.31*np.sin(cycles)**14)
    live = np.ones(N)
    starter = np.zeros(N)
    t0 = at(1,FLICKER_FRAME)
    for h,dur in ((t0,.157),(t0+.234,.051),(t0+.326,.081)):
        live -= window(T-h,dur,.006,.008)
        t = timeline(.121)
        contact = modes(r,t,[(819,.012,.57),(2150,.021,.37),(3670,.017,.18)])
        spit = texture(r,710,5670,len(t),-.16)*bite(t,.008)
        stamp(starter,h,1.54*contact)
        stamp(starter,h+dur,level(r)*(5.15*spit+1.61*contact))
    return ((core+fuzz)*live + hum + starter)*(.96+.13*mod(r,.51))

def scale():
    r = rng(17)
    out = np.zeros(N)
    for h in (1.68,3.31,5.88,6.21,7.08,8.17,9.33,11.72,14.06):
        t = timeline(.145)
        for j in range(r.integers(2,5)):
            hit = texture(r,879,5990,len(t),-.58)*bite(t,.0031,.0005)
            ring = modes(r,t,[(671,.012,.25),(1488,.016,.25),(2581,.021,.17),(4302,.023,.11)])
            stamp(out,h,(.68*hit+ring)*level(r)*.57**j)
            h += r.uniform(.035,.072)
    return out

def ice():
    r = rng(18)
    out = np.zeros((N,2))
    for h in (.82,2.17,3.68,4.51,5.24,6.07,7.34,8.72,9.21,
              10.59,10.97,11.82,12.08,13.46,14.11,14.39):
        p = r.uniform(-.54,.31)
        pos = np.sqrt([1-p,1+p])
        strength = level(r) * (.61 if h in (10.97,12.08,14.39) else 1.)
        t = timeline(.116)
        skirt = texture(r,1200,7340,len(t),-.75)*window(t,t[-1],.063,.04)
        stamp(out,h-.08,.047*strength*skirt[:,None]*pos)
        for j in range(r.integers(2,6)):
            f = r.uniform(1350,2930)
            # Unequal splinters, low clunk through the wet slats, a tiny
            # fractured edge skittering away at the end of the cluster.
            crystal = modes(r,t,[(424,.015,.21),(f,.013,.36),
                                  (1.71*f,.007,.27),(2.44*f,.006,.12)])
            impact = texture(r,714,8870,len(t),-.29)*bite(t,.0051,.00062)
            stamp(out,h,strength*(.46*impact+crystal)[:,None]*pos)
            h += r.uniform(.012,.076)
            strength *= r.uniform(.44,.80)
    return out

def gull():
    # A broken, nasal, falling mew in the distance. The strained middle
    # splits into two rough voices, with quite a lot of unvoiced air.
    r = rng(19)
    out = np.zeros(N)
    for h,dur,hz,gain in ((.83,.33,877,.54),(4.38,.84,891,.93),(5.34,.32,786,.54),
                          (8.98,.29,919,.52),(9.69,.66,846,.81),(13.13,.47,794,.55)):
        t = timeline(dur)
        u = t/dur
        # The short answering yelps have a faster onset and a broken fall.
        contour = ([.72,1.025,1.16,1.07,.96,.79,.80,.67] if dur < .4 else
                   [.65,.78,1.073,1.13,1.08,.90,.76,.58])
        course = np.interp(u,[0,.06,.20,.32,.48,.74,.84,1],contour)
        wavering = .022*np.sin(TAU*(8.7*t+1.83*t*t)+r.uniform(0,TAU))
        freq = hz * (course+wavering+.047*mod(r,.024,t)+.019*mod(r,.0026,t))
        rough = window(t,dur,.28*dur,.42*dur)
        a = phase(freq)
        b = phase(freq*(.965+.026*mod(r,.02,t)))
        split = (.28*np.sin(b)+.31*np.sin(2*b)+.13*np.sin(3*b))*rough
        voice = ((.46+.25*rough)*np.sin(a)+(.71-.35*u)*np.sin(2*a+.31)
                 +.21*np.sin(3*a)+.09*np.sin(4*a)+split)
        breath = texture(r,761,3270,len(t),-.43)
        quaver = (1+.14*mod(r,.017,t)) * (1+.15*np.sin(.5*a)+.17*breath)
        pressure = window(t,dur,.116*dur,.415*dur)*(.57+.43*rough)
        stamp(out,h,gain*pressure*(voice*quaver+.19*breath))
    return out

# Wide exterior under a hard, open-sided roof. Distinct direct paths and
# short stereo returns, no large interior reverb on the close perspective.
PAD = 6000
LENGTH = N + SR
def shed():
    r = rng(10)
    t = timeline(.52)
    def side(early):
        ir = r.normal(size=len(t))*.018*ease((t-.023)/.025)*np.exp(-np.maximum(t-.035,0)/.072)
        ir *= ease((t[-1]-t)/.10)
        for ms, weight in early:
            ir[round(SR*ms/1000)] += weight
        return ir
    left = side([(8.6,.50),(17.1,.47),(31.2,-.26),(49.3,.17),(74,.09)])
    right = side([(11.2,.45),(21.9,.39),(38.4,.32),(55.7,-.17),(81,.075)])
    f = np.fft.rfftfreq(LENGTH,1/SR)
    room = 1 / np.sqrt((1+(100/(f+.01))**4)*(1+(f/3350)**6))
    return [np.fft.rfft(ir,LENGTH)*room for ir in (left,right)]

RETURNS = shed()
FADE = ease(T/.4) * ease((T[-1]-T)/.6)
MASKS = [ease((T-c)/DISSOLVE+.5) for c in CUTS]
MASKS = [1-MASKS[0], MASKS[0]-MASKS[1], MASKS[1]]
SECTION = 5*SR
F = np.fft.rfftfreq(SECTION+2*PAD,1/SR)

def moving_path(sound, position, side):
    """Level and interaural delay during a camera glide, with cubic interpolation."""
    x = np.arange(len(sound)) - (.00038*SR)*np.maximum(0.,-side*position)
    i = np.floor(x).astype(int)
    d = x-i
    # The padding is discarded well before either edge of the transform.
    i = np.clip(i,1,len(sound)-3)
    sample = (sound[i-1]*(-d*(1-d)*(2-d)/6) +
              sound[i]*(1+d)*(1-d)*(2-d)/2 +
              sound[i+1]*(1+d)*d*(2-d)/2 -
              sound[i+2]*(1+d)*d*(1-d)/6)
    return sample*np.sqrt(1+side*position)

def place(source, levels, pans, corners, reflected):
    """Three views of one performance with a 50 ms complementary cosine fade.
    levels: nominal full-track RMS trims in dB. Positive pan is screen right.
    A pair of positions within a shot follows the camera from start to end.
    corners: acoustic screening in Hz. reflected: pressure ratio of returns.
    """
    raw = source()
    if raw.ndim == 1:
        raw = np.column_stack([raw,raw])
    raw = unit(raw)
    mono = np.fft.rfft(raw.mean(axis=1),LENGTH)
    room = unit(np.column_stack([np.fft.irfft(mono*h,LENGTH)[:N] for h in RETURNS]))
    dry = np.pad(raw,((PAD,PAD),(0,0)))
    wet = np.pad(room,((PAD,PAD),(0,0)))
    out = np.zeros((N,2))
    for i,(level_db,p,corner,send) in enumerate(zip(levels,pans,corners,reflected)):
        start = i*SECTION
        span = slice(start,start+SECTION+2*PAD)
        lo = max(0,start-PAD)
        hi = min(N,start+SECTION+PAD)
        keep = slice(lo-start+PAD,hi-start+PAD)
        shade = 1/np.sqrt((1+(F/corner)**6)*(1+(39/(F+.001))**6))
        gain = 10**(level_db/20) / np.sqrt(1+send**2)
        moving = isinstance(p,tuple)
        if moving:
            position = p[0]+(p[1]-p[0])*ease((np.arange(2*PAD+SECTION)-PAD)/SECTION)
            p = .5*(p[0]+p[1])
        for j,s in enumerate((-1,1)):
            theta = max(-s*p,0.)
            # Short interaural lag and shadow of the head on the far side.
            if moving:
                direct = np.fft.rfft(moving_path(dry[span,j],position,s))
            else:
                lag = np.exp(-1j*(TAU*.00038*theta)*F)
                direct = np.fft.rfft(dry[span,j])*np.sqrt(1+s*p)*lag
            direct /= np.sqrt(1+(F*theta/6800)**2)
            echo = np.fft.rfft(wet[span,j])
            signal = np.fft.irfft((direct+send*echo)*shade)
            out[lo:hi,j] += signal[keep]*gain*MASKS[i][lo:hi]
    return out * FADE[:,None]

# name, generator, level, pan, low-pass corner and reflection ratio by shot
SOURCES = [
    ('Shed air',air,(-49,-52,-53),(.00,.00,.00),(5200,4800,4300),(.24,.26,.24)),
    ('Wind',wind,(-26,-32,-37),(.09,.12,.11),(5800,3300,1950),(.18,.28,.34)),
    ('Harbour chop',harbour,(-27,-36,-43),(.51,.49,.44),(4700,2200,1260),(.21,.38,.51)),
    ('Diesel',diesel,(-29,-30,-42),(.32,.23,.17),(707,470,282),(.30,.37,.44)),
    ('Drain',drain,(-29,-39,-49),((.04,-.35),-.31,-.39),(8800,3200,1580),(.17,.35,.49)),
    ('Tap and pail',bucket,(-49,-31,-45),(.19,(.69,.47),.68),(2700,7600,2100),(.47,.19,.32)),
    ('Ice runoff',melt,(-52,-35,-30),(-.23,(-.03,-.21),.14),(2580,6300,12300),(.45,.26,.065)),
    ('Water in wrack',wrack,(-59,-44,-34),(-.20,-.12,.105),(1980,5320,11300),(.44,.27,.068)),
    ('Ledge drops',beads,(-55,-40,-32),(-.20,(.00,-.20),.025),(2300,6800,13800),(.44,.25,.055)),
    ('Puddle rings',puddle,(-40,-53,-60),((.06,-.26),-.24,-.34),(9700,3100,1800),(.18,.41,.53)),
    ('Halyards',halyards,(-34,-46,-49),(.63,.54,.46),(3820,2840,1770),(.48,.54,.61)),
    ('Canvas',canvas,(-32,-44,-54),((-.47,-.65),-.50,-.32),(5100,2800,1620),(.27,.36,.54)),
    ('Chain',lot_chain,(-43,-51,-58),((-.32,-.50),-.46,-.39),(5600,3580,2190),(.29,.40,.46)),
    ('Tube',fluorescent,(-37,-43,-52),((-.36,-.5),-.41,-.36),(4750,3660,2180),(.27,.38,.48)),
    ('Oilskin',apron,(-47,-36,-45),(-.37,-.56,-.60),(2730,7210,3540),(.39,.24,.41)),
    ('Scale',scale,(-58,-46,-52),(.08,(.41,.23),.57),(3100,7310,3150),(.43,.23,.32)),
    ('Shifting ice',ice,(-60,-45,-40),(-.24,(-.04,-.22),-.12),(2380,5500,11900),(.51,.26,.07)),
    ('Gull',gull,(-40,-44,-49),((-.57,-.41),-.32,-.40),(2910,2530,2000),(.56,.61,.64)),
]

def correlation(y):
    return float(np.corrcoef(y.T)[0,1])

def frequency_shares(y):
    # Parseval: count both signs of each frequency except DC and Nyquist.
    p = np.sum(abs(np.fft.rfft(y,axis=0))**2,axis=1)
    p[1:-1] *= 2
    f = np.fft.rfftfreq(len(y),1/SR)
    i,j = np.searchsorted(f,[200,2000],side='left')
    return 100*np.array([p[:i].sum(),p[i:j].sum(),p[j:].sum()])/p.sum()

def interpolated_peak(y):
    # The zero endpoints also make a good boundary for sinc interpolation.
    value = 0.
    for channel in y.T:
        spec = np.fft.rfft(channel)
        spec[-1] *= .5
        value = max(value,peak(np.fft.irfft(spec,4*len(channel))*4))
    return value

def report(y, layers, gain):
    path = HERE/'SOUNDNOTES.md'
    marker = '<!-- measurements -->'
    notes = '# The First Weighing · location sound'
    if path.exists():
        notes = path.read_text(encoding='utf-8').partition(marker)[0].rstrip()
    sections = np.split(y,3)
    measured = [('Film',y)] + [(f'S{i}',s) for i,s in enumerate(sections,1)]
    lines = [notes,'',marker,'','## Cue sheet','',
        f'All {len(layers)} layers are synthesised in NumPy on one continuous timeline. At each cut a 50 ms raised-cosine crossfade blends two perspectives on those sounds. Level, direction, high-frequency roll-off and the amount of reflected sound vary with the camera. Reflections continue across the edits.',
        '',
        f'- **S1** · The canvas fills around 1.73 s. The tube falters from frame {FLICKER_FRAME} ({at(1,FLICKER_FRAME):.3f} s). A gull call beginning at 4.38 s carries into the stall.',
        f'- **S2** · Pail strikes land at frames {", ".join(map(str,PAIL_FRAMES))} ({", ".join(f"{at(2,f):.3f}" for f in PAIL_FRAMES)} s in the film). A gust lifts the apron. A softer gull call carries across the second cut.',
        f'- **S3** · The featured bead releases at frame {RELEASE_FRAME} ({at(3,RELEASE_FRAME):.3f} s) and hits the lower wet surface at {at(3,RELEASE_FRAME)+.112:.3f} s. Smaller drops bracket the release.',
        '',
        'Frame counts begin at 1 within each shot. Adjust `FLICKER_FRAME`, `PAIL_FRAMES` and `RELEASE_FRAME` at the top of `sound.py` for picture sync. Running `python3 sound.py` in this directory rebuilds the WAV and refreshes these measurements.',
        '',
        '## File checks','',
        f'Measured from the written 16-bit little-endian PCM, interleaved stereo, {SR:,} Hz. **{len(y)/SR:.6f} s** · **{len(y):,} frames** ({len(y):,} samples per channel, {y.size:,} sample values altogether). The 0.400 s opening and 0.600 s closing fades follow half cosines. Both channels begin and end at zero.',
        '',
        'Levels are in dBFS relative to a full-scale sample. Peak is the greatest absolute sample in either channel. RMS uses both channels equally. Correlation is the Pearson coefficient. Band shares sum the energy in both channels, with 200 Hz in the middle band and 2 kHz in the upper band.',
        '',
        '| Span | Peak | RMS | L/R correlation | Below 200 Hz | 200 Hz–2 kHz | 2 kHz and up |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for name,s in measured:
        lo,mid,hi = frequency_shares(s)
        lines.append(f'| {name} | {db(peak(s)):.2f} | {db(rms(s)):.2f} | {correlation(s):+.4f} | {lo:.2f}% | {mid:.2f}% | {hi:.2f}% |')
    tp = interpolated_peak(y)
    mono = y.mean(axis=1)
    t_peak = (np.argmax(np.abs(y))//2)/SR
    lines += ['',f'The highest sample occurs at {t_peak:.4f} s. Fourfold sinc interpolation gives an estimated peak of {db(tp):.2f} dBTP. Folding down as (L + R)/2 gives {db(rms(mono)):.2f} dBFS RMS. No clipped samples.',
              '','### Per second','','| Film seconds | Peak dBFS | RMS dBFS |','| ---: | ---: | ---: |']
    for i,s in enumerate(np.split(y,15)):
        lines.append(f'| {i}–{i+1} | {db(peak(s)):.2f} | {db(rms(s)):.2f} |')
    lines += ['','### Layer RMS in dBFS','',
              'Each layer includes its own direct sound, reflections, perspective, master gain and end fades. These are floating-point contributions before the final 16-bit dither.',
              '','| Source | S1 | S2 | S3 |','| --- | ---: | ---: | ---: |']
    for name,values in layers.items():
        lines.append(f'| {name} | ' + ' | '.join(f'{db(v*gain):.2f}' for v in values)+' |')
    offsets = [db(max(v[i] for v in layers.values())/layers['Shed air'][i]) for i in range(3)]
    lines += ['',f'The continuous air bed is {offsets[0]:.1f}, {offsets[1]:.1f} and {offsets[2]:.1f} dB below the strongest layer by RMS in S1, S2 and S3 respectively.',
              '','### Cut continuity','',
              'Maximum absolute change between adjacent samples of the same channel within 100 ms on either side of each cut. The last column isolates the change from the final sample of one shot to the first of the next. One PCM count is 1/32,768 of full scale.',
              '', '| Cut | Largest jump | Fraction of full scale | Channel | Time relative to cut | At cut, L / R counts |',
              '| --- | ---: | ---: | --- | ---: | ---: |']
    for c in CUTS:
        m = round(c*SR)
        radius = SR//10
        diff = np.abs(np.diff(y[m-radius:m+radius+1],axis=0))
        row,ch = np.unravel_index(diff.argmax(),diff.shape)
        v = diff[row,ch]
        left,right = np.abs(y[m]-y[m-1])*32768
        lines.append(f'| {c:.3f} s | {v*32768:.0f} counts | {v:.7f} | {"LR"[ch]} | {(row+1-radius)*1000/SR:+.3f} ms | {left:.0f} / {right:.0f} |')
    lines += ['','Checks are numerical. Neither a listening pass nor the final picture was available.','']
    assert tp < 10**(-3/20) and all(-.2<correlation(s)<.9 for _,s in measured)
    assert np.max(abs(y[[0,-1]])) == 0
    temp = path.with_suffix('.tmp')
    temp.write_text('\n'.join(lines),encoding='utf-8')
    temp.replace(path)

def main():
    mix = np.zeros((N,2))
    layers = {}
    print('Source levels before master gain, in dBFS (S1/S2/S3 RMS and maximum peak)')
    for name,*args in SOURCES:
        y = place(*args)
        layers[name] = [rms(s) for s in np.split(y,3)]
        mix += y
        print(name, [round(db(v),1) for v in layers[name]], round(db(peak(y)),1),flush=True)
    gain = 10**(-4.3/20)/peak(mix)
    mix *= gain
    assert np.isfinite(mix).all() and peak(mix)<.707
    # High-pass triangular dither at the quantiser, after the programme
    # fades. This carries the quiet tails below one PCM count without
    # rounding whole milliseconds to zero. Taper its last millisecond too.
    r = rng(73)
    dither = np.diff(r.random((N+1,2)),axis=0)
    end = ease(np.linspace(0.,1.,SR//1000))[:,None]
    dither[:len(end)] *= end
    dither[-len(end):] *= end[::-1]
    pcm = np.rint(mix*32768+dither).astype('<i2')
    temp = HERE/'ambience.tmp'
    with wave.open(str(temp),'wb') as w:
        w.setparams((2,2,SR,N,'NONE','not compressed'))
        w.writeframes(pcm.tobytes())
    with wave.open(str(temp),'rb') as w:
        assert w.getparams()[:4] == (2,2,SR,N)
        sent = np.frombuffer(w.readframes(N),dtype='<i2').astype(float).reshape(N,2)/32768
    assert np.array_equal(np.rint(sent*32768),pcm)
    report(sent,layers,gain)
    temp.replace(HERE/'ambience.wav')
    print(f'Wrote {HERE / "ambience.wav"} and {HERE / "SOUNDNOTES.md"}')
    print(f'Master gain {db(gain):+.2f} dB, peak {db(peak(sent)):.2f} dBFS, '
          f'RMS {db(rms(sent)):.2f} dBFS, stereo correlation {correlation(sent):+.4f}')

if __name__ == '__main__':
    main()
