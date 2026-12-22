"""The last reel. Offline synthesis at picture speed, no sampled audio.

Run with python3 sound.py
The mechanical clocks live on the master timeline. Each shot is a mic
position on that timeline. Render through both positions during each cut.
"""
from pathlib import Path
import math
import wave
import numpy as np

OUT = Path(__file__).resolve().parent
SR = 48000
FPS = 24
SIZES = [150, 110, 82, 174, 92, 112]
BOUND = np.cumsum([0, *SIZES]) * (SR // FPS)
N = int(BOUND[-1])
assert N == 30 * SR
T = np.arange(N) / SR
TAU = math.tau
WHITE = 477 / FPS
READER = WHITE + 20 / FPS
RELEASE = WHITE - 30 / FPS
PATCH = 298 / FPS
HALF = round(.025 * SR)
SEED = 19781047
R = np.random.default_rng(SEED)
U = R.uniform


def revolutions(t):
    # Integral of a friction drive rising from 0.399 to 1.599 rps.
    a = np.maximum(0,t)
    return .399*t + 1.20*(a - 2.30 * (1-np.exp(-a/2.30)))


# Each integer turn brings the tip back to the same bent lip. Place one
# full contact within the final S5 frame, carry its flutter over the edit.
axis = np.linspace(0.,9.,90001)
CONTACTS = np.interp(np.arange(10),revolutions(axis),axis)
CONTACTS += BOUND[5]/SR - .032 - CONTACTS[3]
ARRIVAL = CONTACTS[0]


def db(x):
    return 10.0**(x / 20.0)


def rms(x):
    return np.sqrt(np.mean(x * x))


def unit(x):
    return x / max(rms(x), 1.e-12)


def ramp(t, a, b):
    return .5 - .5 * np.cos(np.pi * np.clip((t-a)/(b-a), 0., 1.))


def drift(rate):
    """Irregular modulation. rate is knots/second, range -1..1."""
    n = math.ceil(rate * 30) + 2
    return np.interp(T, np.arange(n)/rate, U(-1., 1., n))


def air(lo, hi, order=3, n=N):
    """Unit-rms fresh Gaussian band, with two finite slopes."""
    f = np.fft.rfftfreq(n, 1 / SR)
    hp = (f / lo)**(2 * order)
    h = np.sqrt((hp/(1+hp)) / (1+(f/hi)**(2*order)))
    z = R.standard_normal(len(f)) + 1j * R.standard_normal(len(f))
    return unit(np.fft.irfft(h * z, n))


def send(dst, start, a):
    k = round(SR * start)
    i, j = max(0, k), min(len(dst), k + len(a))
    if i < j:
        dst[i:j] += a[i-k:j-k]


def knock(dst, at, amp, modes, attack=.00021, bend=0.):
    """One impact into a few inharmonic modes. Each mode has its own decay."""
    for freq, life, gain in modes:
        t = np.arange(int(SR*life*7)) / SR
        phase = freq * U(.992, 1.008) * (t + bend*.005*(1 - np.exp(-t/.005)))
        snd = np.sin(TAU * phase + U(-.65,.65)) * np.exp(-t/life)
        send(dst, at, snd * (1-np.exp(-t/attack)) * amp * gain * U(.8,1.15))


def puff(dst, at, amp, life, attack=.0006):
    """Add one burst envelope to an envelope track."""
    t = np.arange(round(SR * life * 7)) / SR
    send(dst, at, amp * (1 - np.exp(-t/attack)) * np.exp(-t/life))


def flex(dst, at, level, radius, decay):
    """Tension drops quickly in the free length behind the point of contact.

    A packet of inharmonic bending modes slides downward and goes quiet as
    the bend passes. Radius is relative to the tight fold at the join.
    """
    t = np.arange(int(SR * decay * 8))/SR
    u = (t + .004*(1 - np.exp(-t/.0038)))/radius
    modes = np.sin(TAU*418*u) + .64*np.sin(TAU*939*u+.52)
    modes += .49*np.sin(TAU*1763*u-.31) + .24*np.sin(TAU*3214*u)
    send(dst, at, level*modes*(1-np.exp(-t/.00033))*np.exp(-t/decay))


def movement():
    # Geneva cross locks the film after a quarter frame. The click of the
    # pin going in and the weight of the stop excite different parts.
    pin = ((536,.0036,.8),(1434,.0024,.64),(3410,.0015,.38))
    case = ((266,.007,.72),(718,.004,.7),(1167,.005,.53),(2526,.0018,.63))
    unloaded = ((266,.006,.38),(739,.004,.54),(1280,.005,.65),(2592,.002,.67))
    y = np.zeros(N)
    chatter = np.zeros(N)
    for frame in range(-2, 720):
        hit = frame/FPS + .004 + U(-.00019,.00019)
        extra = 1. if hit < WHITE else .87
        amp = db(U(-2.6,2.6)) * (1., .88, 1.12, .94)[frame%4] * extra
        knock(y, hit, .62*amp, pin)
        puff(chatter, hit, amp*.77,.0025)
        lock = hit + 1/96 + U(-.00024,.00024)
        knock(y, lock, amp, case if hit < WHITE else unloaded)
        puff(chatter, lock, amp,.0037)
        puff(chatter, lock+U(.003,.006), amp*.48,.0027)
    y += chatter * (.62*air(590, 3690)+.24*air(1900,6120))
    y = unit(np.tanh(y*.93)) * (1+.08*drift(3.7))
    m = TAU*(60*T + .045*drift(1.7))
    shaft = TAU*24*T + .065*drift(5)
    hum = (.67*np.sin(2*m) + .28*np.sin(m+.46) + .18*np.sin(6*m+.21)
           + .31*np.sin(2*shaft+1.4) + .34*np.sin(4*shaft-.8)
           + .32*np.sin(TAU*(119.55*T+.16*drift(1.2))))
    # The shutter is still passing the opening twice a frame. A little
    # gear mesh sing rides in the bearing rush underneath the impacts.
    gear = air(335, 995) * (1+.18*np.sin(shaft*2)+.15*drift(7))
    gear += .22*np.sin(shaft*23 + .42*np.sin(shaft/6)) * (1+.2*drift(2.7))
    return (y + .49*unit(hum) + .32*gear) * (1+.07*drift(.79))


def film():
    # Four holes per picture on the continuously turning feed. The pulldown
    # itself sounds more like a short scrape than a note.
    perfs, scrape, y = np.zeros((3,N))
    for h in range(-5, int(96*(WHITE+.38))):
        t = h/96 + .002 + U(-.00032,.00032)
        puff(perfs, t, U(.52,1.14), U(.0012,.0026),.00025)
    for j in range(-2, round(WHITE*FPS)):
        t = j/24 + .005 + U(-.00035,.00035)
        puff(scrape, t, db(U(-2.8,2.8)), .0065, .002)
        puff(scrape, t+.010+U(0,.003), U(.34,.64), .003)
        # The moment the acetate goes slack there is a much lower, hollow
        # tuck. Dirt and thickness change the buckling frequency each time.
        knock(y,t+U(.009,.013),U(.26,.55),
              ((U(310,408),.005,.89),(U(766,886),.004,.56)),bend=.45)
    # Repair arrives at the upper roller, gate and scanner in that order.
    pads = ((398,.005,.62),(1346,.005,.88),(2892,.003,.62))
    for at, g in [(PATCH-.066,.88),(PATCH,1.62),(PATCH+.16,1.2),
                  (PATCH+.36,.63),(WHITE-.48,.82),(WHITE-.046,1.5),
                  (WHITE+.03,1.4),(WHITE+.27,1.2),(READER+.12,.8),
                  (21.54,1.3),(21.69,1.7)]:
        knock(y, at, g, pads, bend=.19)
        puff(scrape, at, g*1.2,.007)
        puff(perfs, at+U(.003,.008), g,.005)
    flutter = (.9*air(490,2240)+.38*air(2180,4690))*scrape*(1+.25*drift(13))
    brush = air(1990,7280) * (.048 + .53*perfs)
    y += (flutter + brush + .085*air(375,1200))*(1+.18*drift(4.2))
    # Keep the transient of the taped join but let its small aftershocks
    # across the pads do some of the work of making it stand out.
    y = np.tanh(y*.88) * (1-.67*ramp(T,WHITE,WHITE+.025)) * (1-ramp(T,21.7,21.84))
    flex(y,PATCH-.001,.59,.91,.009)
    flex(y,PATCH+.012,.38,1.16,.011)
    flex(y,PATCH+.161,.41,.97,.009)
    # The last few inches are no longer under back tension. A curl
    # scrapes the magazine throat, skitters across the two feed pads
    # and springs free of the gate. Tight bends have higher modes.
    flex(y,RELEASE+.023,.47,1.63,.017)
    flex(y,RELEASE+.059,.28,1.45,.012)
    flex(y,WHITE-.165,.49,1.29,.013)
    flex(y,WHITE-.122,.32,1.05,.009)
    flex(y,WHITE-.043,.62,.98,.010)
    flex(y,WHITE-.004,1.45,1.18,.015)
    flex(y,WHITE+.009,.78,1.52,.013)
    flex(y,WHITE+.033,.39,1.76,.012)
    # Except for a faint brush at the downstream rollers the fast
    # scrape stops dead when the trailing edge clears the shoe.
    y += flutter * (.47*ramp(T,WHITE-.29,WHITE-.032)
                    *(1-ramp(T,WHITE-.008,WHITE+.002)))
    flex(y,WHITE+.226,.46,1.17,.009)
    flex(y,21.541,.55,1.11,.011)
    flex(y,21.695,.74,1.28,.016)
    return y


def stack():
    # Blade frequency drifts with the extraction fan, independent of print.
    vane = TAU*np.cumsum(141.7 + .72*drift(.84)+.21*drift(6))/SR
    duct = .66*air(84,295) + .43*air(250,860) + .22*air(1000,3100)
    duct *= 1+.085*np.sin(vane)+.14*drift(.65)+.06*drift(5.2)
    whirr = .22*np.sin(vane) + .09*np.sin(vane*2+.53)
    fleck = np.zeros(N)
    for t in U(0,30,56):
        puff(fleck,t,U(.052,.34),U(.002,.027))
    arc = air(1700,5530)*(.092+.04*drift(22)+.03*drift(2.6)+fleck)
    return duct + whirr + arc


def supply():
    # The spindle brake rubs one side of a slightly eccentric, nearly bare
    # reel, then brings it gently to rest once there's no pull on the hub.
    drag = 1-ramp(T,RELEASE,RELEASE+2.36)
    # These reels were fitted independently. Offset the rub so that both
    # contacts of the slow reel are audible between fast passes in S2.
    rot = np.cumsum((1.093+.051*T/RELEASE)*drag)/SR - .392
    rub = np.exp(11*(np.cos(TAU*rot)-1))
    y = air(370,1460)*(.15+.52*rub) + air(1110,3850)*(.09+.13*rub)
    y *= (1+.21*np.sin(TAU*6*rot)) * (1+.2*drift(6))
    rim = ((322,.024,.69),(597,.018,.73),(1745,.006,.42))
    for n in np.where(np.diff(np.floor(rot))>0)[0]:
        knock(y,n/SR+U(-.012,.012),U(.42,.85),rim)
    knock(y,RELEASE,1.8,rim)
    return y*drag


def winding():
    # Lose tension at the last holdback. The felt drive picks up speed.
    turns = revolutions(T-ARRIVAL)
    rub = np.exp(5.4*(np.cos(TAU*turns-.6)-1))
    low = air(119,398)
    # The uneven full roll loads the bearing low down once per turn.
    # Weighted towards the bass to separate it from the lighter rim above.
    w = .71*low + .36*air(540,1340) + .14*air(1650,3320)
    # Less bearing load when the print goes slack. The hiss from the
    # turning flange stays, but its rumble falls away under the first slap.
    loaded = 1-ramp(T, ARRIVAL-.32, ARRIVAL+.05)
    return (w*(.48+(.43+.33*loaded)*rub+.08*np.sin(TAU*turns*6))
            +(.17+.22*loaded)*low*rub) * (1+.17*drift(3.3))


def loose_end():
    y, whip, edge = np.zeros((3,N))
    shell = ((193,.034,.52),(462,.019,.69),(1035,.011,.72),(2567,.004,.37))
    # First the tail rasps through the lower throat. Its fold catches,
    # then briefly flutters against the turns of stock behind it.
    puff(whip,21.77,.28,.087,.043)
    for a in [21.81,21.918,21.963,22.027]:
        puff(edge,a,U(.22,.53),U(.009,.017))
        knock(y,a,U(.14,.36),shell,bend=.28)
    for i,t in enumerate(CONTACTS):
        g = (.81 if not i else 1.)*db(U(-1.6,1.6))
        span = 1.24 - .40*(1-np.exp(-i/2.3))
        puff(whip,t-.108*span,g*.36,.052*span,.029*span)
        puff(edge,t-.046*span,g*.29,.030*span,.016)
        puff(edge,t,g,.011,.00049)
        knock(y,t,g,shell, bend=.15)
        for j in range(4):
            tap = t + (.017,.041,.073,.122)[j] * U(.80,1.25)*span
            puff(edge,tap,g*U(.47,.89),.010)
            knock(y,tap,g*(.48-.095*j),shell,bend=-.21)
        # The long free stretch flexes in the air on the back swing.
        puff(whip, t+.19*span, g*U(.12,.29),.068,.044)
    y += whip*air(428,1900) + edge*(.64*air(1080,2980)+.46*air(1900,5100))
    y = np.tanh(y*1.36)
    # The kink doesn't catch equally hard each time. A loose fold on
    # the first pass, then an occasional glancing blow as it winds up.
    catch = [-.55,.35,-1.1,.45,-.75,1.48,-1.36,.62,-.37,1.24]
    for i,t in enumerate(CONTACTS):
        radius = 1.29-.25*(1-np.exp(-i/2))+.06*math.sin(2.3*i)
        flex(y,t,.33,radius,.009)
        flex(y,t+.014+.003*math.sin(3.8*i),.14,1.23*radius,.012)
        sl = slice(round((t-.077)*SR),round((t+.18)*SR))
        u = T[sl] - t
        y[sl] *= 1 + (db(catch[i])-1)*ramp(u,-.077,-.008)*(1-ramp(u,.105,.18))
    return y


def optical():
    # A road wash and the body of something moving past the posts. Dirt
    # on a mono optical stripe, then damaged leader through the light slit.
    y = (.65*air(108,397)+.37*air(355,1380)+.18*air(1440,3430))
    y *= .47+.31*drift(1.12)+.12*drift(3.8)
    # The reflection slides past. A single passing body, glimpsed from
    # behind the fence in the print. Its pitch drifts as it recedes.
    d = np.sqrt(6.7**2 + (11.2*(T-16.45))**2)
    turn = TAU*(93*(T-d/343) + .16*drift(1.8))
    y += (.38*np.sin(turn)+.28*np.sin(2*turn+.21)+.15*np.sin(turn*3)
          +.41*air(187,525)+.39*air(550,1530)) * (6.7/d)**.67
    y *= (1-ramp(T,17.62,18.91))
    # Longer scratches alternately ride into the sound slit and out.
    # A last short cluster about half a foot before the cut end,
    # then a clean stretch before the cell sees the unobstructed lamp.
    scuff = ramp(T,17.84,19.67)
    wear = np.random.default_rng(SEED+33)
    scratches = np.interp(T,np.arange(721)/24,wear.uniform(-1,1,721))
    hiss = .081+scuff*(.31+.14*scratches)
    hiss += .23*ramp(T,READER-.43,READER-.28)*(1-ramp(T,READER-.26,READER-.13))
    hiss *= 1-.63*ramp(T,READER-.118,READER-.050)
    y += hiss * air(804,4200)*(1+.21*drift(17))
    pops = np.zeros(N)
    for t in list(U(0,19,62))+list(U(18.3,READER,44)):
        puff(pops,t,U(.14,.84),U(.001,.008))
    for t,g in [(PATCH+.16+20/FPS,1.95),(19.26,2.7),(READER,2.85)]:
        knock(y,t,g,((115,.023,.59),(347,.012,.54),(827,.005,.45)))
        puff(pops,t,g*.65,.011)
    y = np.tanh(.68*(y + pops*air(330,3550)))
    # A missing patch of track, then a burst of light onto the cell.
    # The loudspeaker cone and its baffle have a much lower resonance than
    # the tape crossing the guides in front of the operator.
    y *= 1 - .85*ramp(T,19.16,19.205)*(1-ramp(T,19.26,19.295))
    t = np.arange(round(.17*SR))/SR
    pop = .88*np.sin(TAU*92*t)*np.exp(-t/.022)
    pop += .63*np.sin(TAU*217*t)*np.exp(-t/.014)
    pop += .56*np.sin(TAU*755*t)*np.exp(-t/.006)
    pop *= 1-np.exp(-t/.00016)
    send(y,PATCH+.16+20/FPS,.63*pop)
    send(y,19.26,1.95*pop)
    send(y,READER,.82*pop)
    y *= 1-ramp(T,READER+.004,READER+.074)
    # Through the screen, along the throw and back into the booth.
    # The loudspeaker goes quiet before its reflections die.
    t = np.arange(SR)/SR
    ir = R.standard_normal(SR)*np.exp(-t*6.91)*ramp(t,.085,.147)
    ir = .66*ir/np.linalg.norm(ir)
    ir[round(SR*24/343)] = 1.
    ir[round(SR*30.6/343)] = .34
    ir[round(SR*35.9/343)] = .24
    size = 1 << (N+SR-1).bit_length()
    return np.fft.irfft(np.fft.rfft(y,size)*np.fft.rfft(ir,size), size)[:N]


def stair():
    t = T-3.51
    dist = np.sqrt(17**2 + (9.7*t)**2)
    tone = 78*(T-dist/343) + .35*drift(.68)
    return ((.75*air(69,252)+.36*air(375,1043)+.43*np.sin(TAU*tone)
            +.18*np.sin(2*TAU*tone))*(17/dist)**1.5 * (1+.16*drift(1.6)))


def room():
    return (.57*air(49,188)+.64*air(220,684)+.22*air(720,1950)) * (1+.18*drift(.48))


def door():
    # Air finding the gap at the stair door. Two small movements of
    # a stiff hinge as the leaf yields to the draught and settles.
    gust = ramp(T,.96,2.85)*(1-ramp(T,3.18,5.65))
    gap = (.49*air(720,1900)+.29*air(515,580)+.28*air(175,323))
    gap *= (.18 + gust) * (1+.26*drift(3.2)+.15*drift(11))
    hinge = ((406,.010,.66),(885,.012,.83),(1641,.005,.73))
    for start, dur, level in [(2.51,.32,1.05),(3.91,.18,.60)]:
        t = 0.
        while t < dur:
            force = math.sin(math.pi*t/dur)**.76
            knock(gap,start+t,level*force*U(.71,1.2),hinge,attack=.00072)
            t += U(.007,.011)/(force+.22)
    return gap


# Shot RMS in relative dB, stereo position (-1 left, 1 right), direct
# bandwidth in Hz and reflected/direct energy amplitude ratio. Silence from
# the mechanics themselves is retained. Split these only for film events
# which have a distinct radiation pattern or a very different time scale.
SOURCES = [
    ('Drive', movement,
     [-24,-22,-21.7,-25,-26,-36],
     [-.34,.19,.18,-.76,.38,.32],
     [4750,7430,9500,6100,5400,1570],
     [.92,.48,.28,.57,.49,1.06]),
    ('Stock', film,
     [-30,-23,-19.5,-28,-29,None],
     [-.35,.05,-.09,-.72,.18,.22],
     [4230,7590,10500,6830,7180,1540],
     [1.02,.44,.23,.49,.43,1.12]),
    ('Supply', supply,
     [-34,-24.9,-34,-32,None,None],
     [-.31,-.07,-.17,-.73,0,0],
     [3310,6260,5230,3950,0,0],
     [.87,.44,.42,.63,0,0]),
    ('Roll', winding,
     [-37,-27.7,-37,-33,-24.5,-40],
     [-.27,.10,.28,-.64,-.04,.32],
     [2900,4870,4230,3680,8780,1190],
     [.88,.46,.61,.69,.32,.92]),
    ('Tail', loose_end,
     [None,None,None,None,-22.9,-31.2],
     [0,0,0,0,-.08,.32],
     [0,0,0,0,6380,1580],
     [0,0,0,0,.36,1.10]),
    ('Stack', stack,
     [-22,-26.5,-33,-29,-30,-41],
     [-.53,-.51,-.66,-.83,-.57,.33],
     [4950,6280,5100,4710,3720,1060],
     [.9,.67,.59,.82,.79,1.34]),
    ('Show', optical,
     [-31,-34,-40,-23.4,None,None],
     [.09,.62,.74,.02,0,0],
     [1180,1150,1090,2260,0,0],
     [1.36,1.17,1.32,.83,0,0]),
    ('Car', stair,
     [-33.5,-41,-49,-46,-47,-58],
     [.63,.73,.68,.41,.61,-.55],
     [814,545,403,512,381,260],
     [1.13,1.12,1.06,1.18,1.27,1.7]),
    ('Room', room,
     [-45,-45,-44,-46,-45,-54],
     [.06,.10,.09,.09,.10,-.28],
     [3480,3100,2900,3250,3000,2410],
     [1.42,1.36,1.29,1.39,1.41,1.54]),
    ('Door', door,
     [-36.5,-48,-53,-51,-51,None],
     [.76,.70,.68,.44,.60,0],
     [2190,1640,1370,1630,1460,0],
     [.85,1.19,1.28,1.24,1.24,0])
]


# Metres from the part to the camera. A pair gives the ends of a move.
# optical() already includes the 24 m throw. The car has its own Doppler
# trajectory, and the room tone is diffuse.
PATHS = {
    'Drive':  [(3.7,2.8),(1.25,.95),.32,.90,.81,5.0],
    'Stock':  [(3.6,2.7),(1.20,.90),.25,.82,.62,0],
    'Supply': [(3.7,2.8),(1.35,1.05),.59,.95,0,0],
    'Roll':   [(3.8,2.9),(1.40,1.15),.76,1.18,.55,5.2],
    'Tail':   [0,0,0,0,.55,5.2],
    'Stack':  [(3.0,2.4),1.6,1.15,1.4,1.65,6.0],
    'Show':   [3.,1.,.4,.2,0,0],
    'Door':   [6.,7.,8.,8.,7.,0]
}


def varying_delay(x, samples):
    """Cubic interpolation keeps the changing path from dulling the treble."""
    u = np.abs(np.arange(len(x))-samples)
    k = np.floor(u).astype(int)
    f = u-k
    pad = np.pad(x,(1,2),mode='reflect')
    p,q,r,s = pad[k],pad[k+1],pad[k+2],pad[k+3]
    return q+.5*f*(r-p+f*(2*p-5*q+4*r-s+f*(3*(q-r)+s-p)))


def flight(x, path, start, shot):
    """Sound travel time and direct gain relative to the middle of a move."""
    if isinstance(path, tuple):
        a,b = BOUND[shot:shot+2]
        frac = (np.arange(len(x))+start-a)/(b-a)
        metres = path[0] + (path[1]-path[0])*ramp(frac,.08,.91)
        gain = math.sqrt(path[0]*path[1])/metres
        return varying_delay(x,metres*(SR/343)), gain
    n = round(path*SR/343)
    if n:
        return np.pad(x,(n,0),mode='reflect')[:len(x)],1.
    return x,1.


def house_returns():
    """First reflections of the port, in metres. Listener faces back up the rake.

    Approximate the house as 12 m wide. A low reflection over padded
    seats loses more energy than the return from the plaster ceiling.
    """
    x,y,z = -.733, 0., 1.127
    ear = np.array([1.56,4.12,-.48])
    direct = np.linalg.norm(ear-[x,y,z])
    images = [
        (x,y,2*3.35-z,.73), (x,y,2*(-2.37)-z,.26),
        (-12-x,y,z,.56), (12-x,y,z,.58),
        (-12-x,y,2*3.35-z,.36), (12-x,y,2*3.35-z,.37),
        (x,2*23.64-y,z,.47)]
    for a,b,c,reflect in images:
        d = np.linalg.norm(ear-[a,b,c])
        yield (d-direct)/343, (ear[0]-a)/d, reflect*direct/d


def space(x, shot, pan, cutoff, wet, seed, direct_gain, port=False):
    """Short early reflections and a dense, damped late field in stereo.

    The same input excites both decay tails. The hall seen in reverse
    has a longer path to the first bounce and a slower decay.
    """
    hall = shot == 5
    r = np.random.default_rng(seed)
    dur = 1.17 if hall else .41
    length = int(SR*dur)
    size = 1 << (len(x)+length-1).bit_length()
    f = np.fft.rfftfreq(size, 1/SR)
    # Finite-band mic, with mass of glass + blockwork across the house.
    response = (1 + (f/cutoff)**4)**(-.5) * (1 + (f/11400)**8)**(-.5)
    response *= f**2/np.sqrt(36**4+f**4)
    spectrum = np.fft.rfft(x,size)*response
    direct = np.fft.irfft(spectrum, size)
    t = np.arange(length)/SR
    onset = .030 if hall else .012
    decay = np.exp(-6.91*t/dur)*ramp(t, onset, onset+.018)
    if port:
        # On the house side the glass is the common source of all
        # machine sounds. Every strike excites the same room modes.
        rays = list(house_returns())
    else:
        taps = r.uniform(.009,.08,14) if hall else r.uniform(.0025,.026,12)
        lateral = r.uniform(-1,1,len(taps))
        rays = list(zip(taps,lateral,np.exp(-taps/(onset*2))))
    low = 1540 if hall else 3240
    damp = (1+(f/low)**4)**(-.5)
    end = len(x)
    out = np.zeros((2,end))
    for j,side in enumerate([-1,1]):
        if np.isscalar(pan):
            lag = round(max(-pan*side,0)*18)
            dry = math.sqrt(1+side*.89*pan)*np.roll(direct,lag)[:end]
        else:
            # Keep room reflections fixed as the source moves across the mic.
            dry = varying_delay(direct[:end], 6.-9.*side*pan)
            dry *= np.sqrt(1+side*.89*pan)
        ir = np.zeros(length)
        for time,azi,amp in rays:
            dt = time-.00031*side*azi
            ir[round(SR*dt)] += (1+.37*side*azi)*amp
        if not port:
            ir /= np.linalg.norm(ir)
        tail = r.standard_normal(length)*decay
        if port:
            # Seats and drapery shorten the high end of the late field.
            # Fade to a darker return over the first 160 milliseconds.
            late = 1.48*tail/np.linalg.norm(tail)
            dark = late*ramp(t,.04,.20)
            bass = 1/np.sqrt(1+(f/685)**4)
            diffuse = (np.fft.rfft(late-dark,size)*damp
                       + np.fft.rfft(dark,size)*bass)
            # Long waves in an isotropic field reach both capsules
            # almost together. Use 24 cm spacing for the late reflections.
            if j == 0:
                left_field = diffuse
            else:
                coherence = np.sinc(2*f*.24/343)
                diffuse = left_field*coherence + diffuse*np.sqrt(1-coherence**2)
            impulse = np.fft.rfft(ir,size)*damp + diffuse
        else:
            ir += (1.4 if hall else .79)*tail/np.linalg.norm(tail)
            impulse = np.fft.rfft(ir, size)*damp
        reflections = np.fft.irfft(impulse*spectrum,size)[:end]
        out[j] = dry*direct_gain + wet*reflections
    return out


FADE = ramp(T,0,.4)*(1-ramp(T,29.4,(N-1)/SR))
FADEIN = ramp(np.arange(2*HALF),0,2*HALF-1)


def perspective(source, idx):
    name, fn, gain, pan, cutoff, wet = source
    x = fn()
    stereo = np.zeros((2,N))
    for s,(a,b) in enumerate(zip(BOUND, BOUND[1:])):
        if gain[s] is None:
            continue
        left = a-HALF if a else 0
        right = b+HALF if b<N else N
        # Pre-roll the room through a cut. No sound restarts with the camera.
        start = max(0, left-int(SR*(1.2 if s==5 else .44)))
        path = PATHS[name][s] if name in PATHS else 0
        audible, gain_direct = flight(x[start:right], path, start, s)
        position = pan[s]
        if s == 0 and name in ('Drive','Stock','Supply','Roll','Stack'):
            # Move past the edge of the bench. The taller stack is in
            # the clear first. The head comes forward as we cross it.
            approach = ramp(T[start:right],.6,5.65)
            position = position + .19*(approach-.5)
            if name != 'Stack':
                gain_direct *= .66 + .54*approach
        if name == 'Tail' and s == 4:
            # In the close shot the tip comes down from the throat, then
            # crosses the top of the 367 mm roll from left to right.
            u = T[start:right] - path/343 - ARRIVAL
            across = ramp(u,-.25,-.035)
            position = (.13*(1-across) + across *
                        (position + .183/path * np.sin(TAU*revolutions(u))))
        port = s==5 and name in ('Drive','Roll','Tail','Stack')
        seed = 1978 if port else 702+81*idx+s
        y = space(audible, s, position, cutoff[s], wet[s], seed, gain_direct, port)
        y = y[:,left-start:]
        # Trim using the active portion. Preserve coast, stop and departure.
        last = {'Supply':RELEASE,'Stock':WHITE,'Show':18.6,'Car':6.25}.get(name,30)
        span = min(b, int(last*SR))-left
        measure = rms(y[:,:span]) if span>SR//4 else 0
        if (name=='Car' and s>0) or (name=='Stock' and s==4):
            measure = rms(x[:SR*6])
        y *= db(gain[s])/max(1.e-9,measure)
        if a:
            y[:,:2*HALF] *= FADEIN
        if b<N:
            y[:,-2*HALF:] *= 1-FADEIN
        stereo[:,left:right] += y
    return stereo*FADE


def write_wav(mix):
    dest = OUT/'ambience.wav'
    temp = dest.with_suffix('.part')
    # TPDF at the last step only. Extend the edge fades down to silence.
    dither = (R.random(mix.shape)-R.random(mix.shape))*FADE
    pcm = np.rint(32768*mix + dither)
    assert np.isfinite(pcm).all() and np.max(np.abs(pcm)) < 32768*db(-3)
    with wave.open(str(temp),'wb') as w:
        w.setparams((2,2,SR,N,'NONE','not compressed'))
        w.writeframes(pcm.T.astype('<i2').tobytes())
    with wave.open(str(temp),'rb') as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (2,2,SR,N)
        check = np.frombuffer(w.readframes(N),'<i2').reshape(N,2).T.astype(float) / 32768
    assert -.2 < np.corrcoef(check)[0,1] < .9
    assert np.all(check[:,[0,-1]] == 0)
    # No silent millisecond between fades, including the five edits.
    central = check[:,round(.4*SR):round(29.4*SR)].reshape(2,-1,SR//1000)
    assert np.all(np.any(central != 0, axis=(0,2)))
    temp.replace(dest)
    return check


def as_db(x):
    if x <= 1.e-10:
        return '—'
    return f'{20*math.log10(x):.2f}'


def bands(x):
    # Unwindowed DFT over exactly the indicated samples. Sum L and R power
    # separately so a change of stereo width cannot move a band boundary.
    e = np.sum(np.abs(np.fft.rfft(x,axis=1))**2,axis=0)
    e[0] *= .5
    if x.shape[1] % 2 == 0:
        e[-1] *= .5
    n = x.shape[1]
    indices = [(200*n+SR-1)//SR, (2000*n)//SR+1]
    return [100 * part.sum()/e.sum() for part in np.split(e,indices)]


def peak4(wav):
    """Estimate peaks between the stored samples using 4x FFT interpolation."""
    high = 0.
    for channel in wav:
        spectrum = np.fft.rfft(channel)
        spectrum[-1] *= .5
        high = max(high, 4*np.max(np.abs(np.fft.irfft(spectrum,4*N))))
    return high


def contrast(mono, when):
    """Compare a 23 ms impact to 200 ms of the lead-in, leaving a 50 ms gap."""
    i = round(when*SR)
    hit = mono[i:i+round(.023*SR)]
    prior = mono[i-round(.25*SR):i-round(.05*SR)]
    return 20*math.log10(rms(hit)/rms(prior))


def stats(x):
    return as_db(np.abs(x).max()), as_db(rms(x)), np.corrcoef(x)[0,1]


def notes(wav, levels, scale):
    """Read the handwritten map. Replace the measurement section on rerun."""
    dest = OUT/'SOUNDNOTES.md'
    marker = '## Cue sheet and measurements'
    above = dest.read_text(encoding='utf-8').split(marker)[0].rstrip() if dest.exists() else ''
    lines = [above, '', marker, '']
    put = lines.append
    put(f'- The taped repair passes the upper pads at {PATCH:.3f} s. It passes the gate 0.16 s later.')
    put('- A damaged splice interrupts the optical track. The pop reaches the observation glass around 19.330 s.')
    put(f'- Supply lets go at {RELEASE:.3f} s. The gate clears at {WHITE:.3f} s. '
        f'The last optical edge passes the scanner at {READER:.3f} s, 20 frames later. '
        'Allow another 70 ms for the sound from behind the screen to reach the glass.')
    put(f'- First contact with the roll is at {ARRIVAL:.3f} s. '
        'The spindle accelerates from 0.399 turns per second towards 1.599. '
        'The fourth contact falls in the final frame of S5.')
    put('- Sound from the take-up takes about 2 ms to reach the S5 camera and 15 ms to reach S6.')
    put('')
    put('### Delivered PCM')
    put('')
    peak, level, corr = stats(wav)
    put(f'`ambience.wav` is {wav.shape[1]/SR:.3f} seconds at {SR:,} Hz in stereo, signed 16-bit PCM. '
        f'It contains {wav.shape[1]:,} sample frames and {wav.size:,} individual samples. '
        f'The peak is **{peak} dBFS** ({np.max(np.abs(wav)):.6f} full scale), '
        f'RMS is **{level} dBFS** ({rms(wav):.6f}) and left/right correlation is **{corr:.4f}**. '
        f'The mono fold-down (L + R)/2 measures {as_db(rms(wav.mean(axis=0)))} dBFS RMS.')
    put('')
    put('All master values are read back from the quantized WAV. Peak takes the largest absolute '
        'sample on either side. RMS includes both channels with full scale equal to 1. '
        'The raised-cosine fades last 400 ms at the head and 600 ms at the tail. '
        f'Fourfold FFT interpolation gives an estimated intersample peak of {as_db(peak4(wav))} dBFS.')
    put('')
    mono = wav.mean(axis=0)
    put('### Sync points for the edit')
    put('')
    put('Frames start at 1 within each shot. Source times start at 0 s on the full timeline. '
        'Arrival includes travel to the camera. The gate flutter begins 4 ms before the '
        'first white frame. Rise compares the first 23 ms of each arrival in mono with '
        'a 200 ms reference ending 50 ms earlier.')
    put('')
    put('| Event | Shot | Frame | Source s | Arrival s | Rise dB |')
    put('| --- | --- | ---: | ---: | ---: | ---: |')
    cues = [
        ('Taped join at pads', PATCH, PATCH+PATHS['Stock'][2]/343),
        ('Optical pop', 19.26, 19.26+24.2/343),
        ('First white frame', WHITE, WHITE-.004+PATHS['Stock'][3]/343),
        ('Optical track clears', READER, READER+24.2/343)]
    for i, t in enumerate(CONTACTS):
        flight_time = PATHS['Tail'][4 if i<4 else 5]/343
        cues.append((f'Rim strike {i+1}', t, t+flight_time))
    for event, t, heard in cues:
        sample = round(t*SR)
        s = np.searchsorted(BOUND, sample, side='right')-1
        frame = (sample-BOUND[s])//(SR//FPS)+1
        put(f'| {event} | S{s+1} | {frame} | {t:.3f} | {heard:.3f} | '
            f'{contrast(mono,heard):+.1f} |')
    put('')
    put('### Perspective and frequency balance')
    put('')
    put('Percentages sum the spectral energy of the two channels. The middle band includes both '
        'boundary frequencies. Correlation is the Pearson coefficient at zero lag.')
    put('')
    put('| Span | Peak dBFS | RMS dBFS | L/R | <200 Hz | 200 Hz–2 kHz | >2 kHz |')
    put('| --- | ---: | ---: | ---: | ---: | ---: | ---: |')
    for s, (a,b) in enumerate([(0,N), *zip(BOUND,BOUND[1:])]):
        x = wav[:,a:b]
        pk, r, c = stats(x)
        shares = ' | '.join(f'{n:.2f}%' for n in bands(x))
        put(f'| {"All" if not s else "S"+str(s)} | {pk} | {r} | {c:.4f} | {shares} |')
    put('')
    put('### Layer RMS in dBFS')
    put('')
    put('These are isolated stereo contributions after perspective, reflections, fades and '
        'master gain, before final dither. A dash indicates no measurable contribution. '
        'A crossfade can carry a few milliseconds of one shot into another.')
    put('')
    put('| Layer | S1 | S2 | S3 | S4 | S5 | S6 |')
    put('| --- | ---: | ---: | ---: | ---: | ---: | ---: |')
    for name, values in levels.items():
        put('| '+name+' | '+' | '.join(as_db(n*scale) for n in values)+' |')
    gap = 20*np.log10(np.max(list(levels.values()),axis=0)/levels['Room'])
    put('')
    put(f'The continuous Room layer sits {min(gap):.1f}–{max(gap):.1f} dB below the loudest '
        'individual layer of each shot.')
    put('')
    put('### Cuts')
    put('')
    put('A 50 ms raised-cosine crossfade centred on each cut changes both direct sound and room '
        'response. The maximum step scans successive samples within each channel from 100 ms '
        'before to 100 ms after the cut. The last column is the step across the exact edit. '
        'Both steps are fractions of full scale. Offset is the time of the second sample.')
    put('')
    put('| Cut | Seconds | Max step | PCM units | Side | Offset ms | At edit |')
    put('| --- | ---: | ---: | ---: | --- | ---: | ---: |')
    for s, k in enumerate(BOUND[1:-1],1):
        half_window = SR//10
        delta = np.abs(np.diff(wav[:,k-half_window:k+half_window+1],axis=1))
        ch, loc = np.unravel_index(delta.argmax(),delta.shape)
        md = delta[ch,loc]
        step = delta[:,half_window-1].max()
        offset = 1000*(loc+1-half_window)/SR
        put(f'| S{s} → S{s+1} | {k/SR:.6f} | {md:.6f} | {round(md*32768)} | '
            f'{"LR"[ch]} | {offset:+.3f} | {step:.6f} |')
    put('')
    put('The final cut window includes the fourth rim strike. Its leading edge arrives '
        'before the crossfade starts. The outgoing camera hears the impact and the '
        'incoming camera picks up its decay in the auditorium.')
    put('')
    put('### One-second windows')
    put('')
    put('| Seconds | Peak dBFS | RMS dBFS | L/R |')
    put('| --- | ---: | ---: | ---: |')
    for i in range(N//SR):
        pk, r, c = stats(wav[:,i*SR:(i+1)*SR])
        put(f'| {i}–{i+1} | {pk} | {r} | {c:.4f} |')
    temp = dest.with_suffix('.part')
    temp.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    temp.replace(dest)


def main():
    # Restart the random stream for repeat invocations in one interpreter.
    R.bit_generator.state = np.random.default_rng(SEED).bit_generator.state
    mix = np.zeros((2,N))
    levels = {}
    for idx,source in enumerate(SOURCES):
        y = perspective(source, idx)
        mix += y
        levels[source[0]] = np.array([rms(y[:,a:b]) for a,b in zip(BOUND,BOUND[1:])])
        print('Synthesized', source[0], flush=True)
    scale = db(-4.0)/np.max(np.abs(mix))
    wav = write_wav(mix*scale)
    notes(wav, levels, scale)
    peak, level, corr = stats(wav)
    print(f'{OUT / "ambience.wav"} • {N/SR:.3f} s • {SR} Hz • stereo PCM16')
    print(f'Peak {peak} dBFS, RMS {level} dBFS, stereo correlation {corr:.4f}')
    print(f'Measurements in {OUT / "SOUNDNOTES.md"}')


if __name__ == '__main__':
    main()
