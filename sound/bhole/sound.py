"""Sounding | stereo ambience, 24 frames per second.

Run with python3 sound.py.
All oscillators, excitations, room responses and event times live in this file.
"""
import math
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RATE = 48000
TAU = 2 * np.pi
CUTS = (0., 9., 15., 19.5, 23.5, 30.)
N = int(CUTS[-1] * RATE)
SHOTS = tuple(slice(round(a*RATE), round(b*RATE)) for a,b in zip(CUTS, CUTS[1:]))
CROSS = .048
T = np.arange(N) / RATE
MIX = np.zeros((N, 2))
LEVELS = {}
PEAKS = {}

# Picture cues that may need slipping relative to the first frame of a shot.
BEACON = 123
SLIP = 10.93  # thermal release is timed between film frames
YIELD = 50
SEAT = 71
CATCH = 73
LOCK = 110

def cue(shot, frame):
    return CUTS[shot-1] + (frame-1)/24

def amp(db):
    return 10.**(db/20.)

def db(x):
    return 20.*np.log10(np.maximum(1.e-12, x))

def rms(x):
    return np.sqrt(np.mean(x*x))

def unit(x):
    return x / max(1.e-12, rms(x))

def peak(x):
    return np.abs(x).max()

def rise(t, a, b):
    u = np.clip((t-a)/(b-a), 0., 1.)
    return u*u*(3.-2.*u)

def swell(t, a, b, c, d):
    return rise(t, a, b) * (1.-rise(t,c,d))

def bump(t, at, width):
    return np.exp(-0.5*((t-at)/width)**2)

def drift(t, sec):
    # Cubic interpolation of non-repeating irregular knots.
    z = t - t[0]
    k = rng.uniform(.62, 1.38, 4+math.ceil(z[-1]/(.62*sec))).cumsum()*sec
    k -= k[1]
    y = rng.uniform(-1,1,len(k))
    i = np.searchsorted(k,z)-1
    return y[i] + rise(z,k[i],k[i+1])*(y[i+1]-y[i])

def wash(t, *bands):
    """Independent random-phase pressure modes. Each band is centre Hz,
    width (one sigma, in Hz), and optionally its peak relative amplitude.
    No frequencies below 21 Hz. Each draw spans the whole performance.
    """
    n = len(t)
    m = min(n//2, 1+math.ceil(max(b[0]+5*b[1] for b in bands)*n/RATE))
    f = np.arange(m)*(RATE/n)
    shape = np.zeros(m)
    for b in bands:
        shape += (b[2] if len(b)==3 else 1.) * bump(f, b[0], b[1])
    shape *= rise(f,21,31) * (1-rise(f,13500,17200))
    spectrum = (rng.normal(size=m)+1j*rng.normal(size=m))*shape
    return unit(np.fft.irfft(spectrum, n=n))

def rotation(t, f, flutter=.003, rate=.54):
    speed = f * (1.+flutter*(drift(t,rate)+.19*drift(t,.075)))
    return (TAU/RATE)*np.cumsum(speed)

def shaft(theta, *partials):
    return sum(g*np.sin(p*theta+rng.uniform(-np.pi,np.pi)) for p,g in partials)

def shift(x, n):
    if not n:
        return x
    y = np.zeros_like(x)
    y[n:] = x[:-n]
    return y

def filter_top(x, hz):
    # Guard intervals discarded at the crossfade protect all audible samples.
    if hz is None:
        return x
    f = np.fft.rfftfreq(len(x), 1/RATE)
    return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1+(f/hz)**6), n=len(x))

def taps(x, delays):
    y = np.zeros_like(x)
    for ms,level in delays:
        y += level*shift(x, round(RATE*.001*ms))
    return y

def pickup(x, opposite, spacing):
    # Steer the delay continuously through centre. A gentle high shelf
    # takes some brightness out of the off-axis signal.
    side = np.maximum(0., opposite)
    if np.isscalar(opposite):
        # Match the moving pickup's fractional delay even at a fixed pan.
        samples = spacing*side
        whole = int(samples)
        fraction = samples-whole
        y = (1.-fraction)*shift(x,whole) + fraction*shift(x,whole+1)
    else:
        n = np.arange(len(x))
        y = np.interp(n-spacing*side,n,x,left=0.)
    if np.max(side) > 0:
        y += .72*side*(filter_top(y,2500)-y)
    return y*np.sqrt(1-opposite)

def diffuse_tail(x, channel):
    # Dense short reflections from the rack, blankets and curved wall
    # after the discrete early returns. The room impulse stays fixed.
    g = np.random.default_rng(6841+channel)
    t = np.arange(round(.115*RATE))/RATE
    env = rise(t,.009,.022)*np.exp(-t/.021)*rise(t,.115,.084)
    impulse = env*g.standard_normal(len(env))
    impulse /= np.sqrt(np.sum(impulse**2))
    n = 1 << (len(x)+len(impulse)-2).bit_length()
    return np.fft.irfft(np.fft.rfft(x,n)*np.fft.rfft(impulse,n),n)[:len(x)]

def field(x, pan, wet, interior):
    """Direct pickup with interchannel delay, plus short, asymmetric returns.
    Outside the returns are travelling along the aluminium structure.
    """
    # The compact cabin pair (21 mm) keeps short bright contacts intact
    # in mono. Outside, the contact pickups sit farther apart.
    spacing = 3 if interior else 12
    l = pickup(x,pan,spacing)
    r = pickup(x,-pan,spacing)
    if interior:
        wall = filter_top(x,4300)
        a = ((2.55,.64),(5.1,-.43),(7.93,.34),(12.57,.29),(19.8,-.18),
             (23.54,.17),(34.3,.125),(46.3,-.072),(61.5,.046))
        b = ((1.87,.52),(4.3,.49),(6.74,-.39),(10.52,.33),(14.4,.22),
             (22.75,-.19),(37.1,.11),(49.5,.07),(58.6,-.054))
        l += wet*.38*diffuse_tail(wall,0)
        r += wet*.38*diffuse_tail(wall,1)
    else:
        wall = x
        a = ((3.9,.62),(9.7,-.52),(16.3,.33),(34.5,.25),(67,-.14))
        b = ((2.3,.54),(6.2,.4),(13.5,-.53),(24.4,.35),(53.1,.17))
    return np.column_stack((l+wet*taps(wall,a),r+wet*taps(wall,b)))

FADES = rise(T,0,.4)*rise(T,30.-1/RATE,29.4)

class Source:
    """Print one continuous source across all its camera views."""
    def __init__(self, name, seed, first, last):
        global rng
        rng = np.random.default_rng(seed)
        self.name = name
        self.first = first
        self.start = max(0,round((CUTS[first-1]-.15)*RATE))
        self.end = min(N,round((CUTS[last]+.15)*RATE))
        self.t = T[self.start:self.end]

    def print(self, x, views, transient=False, decor=None, spots=()):
        # Each view sets dB (RMS or peak for actions), pan, reflection level,
        # and high cut. A pair of pan values traverses the image with the shot.
        result = np.zeros_like(MIX)
        for i,(level,pan,wet,top) in enumerate(views,self.first-1):
            cut,end = CUTS[i:i+2]
            s = max(0,round((cut-.15)*RATE))
            e = min(N,round((end+.15)*RATE))
            t = T[s:e]
            portion = slice(s-self.start,e-self.start)
            if callable(pan):
                pan = pan(t)
            elif isinstance(pan,tuple):
                pan = pan[0]+(pan[1]-pan[0])*rise(t,cut,end)
            dry = filter_top(x[portion],top)
            y = field(dry,pan,wet,i==4)
            # Several discrete parts may belong to the same assembly.
            for spot,position in spots:
                y += field(filter_top(spot[portion],top),position,wet,i==4)
            if decor is not None:
                # Diffuse vibrations reaching either ear from different panels.
                for k in (0,1):
                    y[:,k] += filter_top(decor[k][portion],top)
            seg = y[SHOTS[i].start-s:SHOTS[i].stop-s]
            measure = peak(seg) if transient else rms(seg)
            y *= amp(level)/max(1.e-12,measure)
            gain = np.ones(len(t))
            if i:
                gain *= rise(t,cut-CROSS/2,cut+CROSS/2)
            if i<4:
                gain *= rise(t,end+CROSS/2,end-CROSS/2)
            result[s:e] += y*gain[:,None]
        result *= FADES[:,None]
        MIX[:] += result
        PEAKS[self.name] = peak(result)
        LEVELS[self.name] = np.array([rms(result[q]) for q in SHOTS])

def return_duct():
    v = Source('Return',2711,1,5)
    t = v.t
    duct = ((58,13),(106,28,.61),(177,24,.47),(276,41,.24),
            (470,123,.125),(860,260,.056),(1700,610,.018),(3800,900,.008))
    x = wash(t,*duct)*(.97+.14*drift(t,1.3))
    diffuse = [.88*wash(t,*duct)*(1+.08*drift(t,.54)) for _ in range(2)]
    v.print(x,[(-59,-.02,.68,139),(-56,-.25,.58,224),(-54,.35,.67,343),
               (-56,.21,.8,420),(-50.75,-.28,.72,4200)],decor=diffuse)

def keel():
    v = Source('Keel',2981,1,5)
    t = v.t
    theta = rotation(t,46.3,.0019,1.29)
    a = shaft(theta,(1,1.),(2,.54),(3,.325),(4,.141),(6,.053))
    b = shaft(rotation(t,46.57,.003,1.01),(1,.215),(2,.153),(3,.062))
    # Structural modes broaden the stationary drive sound.
    modes = ((38,4.2),(61,6,.71),(91,4,.67),(127,15,.44),(213,14,.26))
    x = a+b+.42*wash(t,*modes)
    presence = (.42+.70*rise(t,.28,6.3))*(.90+.14*drift(t,2.3))
    presence *= 1-.29*bump(t,17.3,1.2)
    presence *= 1+1.32*rise(t,27.6,29.3)
    x *= presence
    scatter = [.46*presence*wash(t,*modes) for _ in range(2)]
    v.print(x,[(-36.5,-.23,.23,185),(-35.1,.37,.27,258),(-37,-.38,.43,191),
               (-34,.23,.38,161),(-36,-.26,.44,177)],decor=scatter)

def hot_loop():
    v = Source('Loop',5022,1,2)
    t = v.t
    theta = rotation(t,36.16,.004,.93)
    pump = shaft(theta,(1,.38),(2,.74),(3,.29),(5,.18),(10,.081))
    flow = ((82,14),(149,26,.67),(206,24,.42),(330,45,.25),(627,144,.093))
    load = (1+.15*drift(t,.68)+.09*drift(t,.155))
    x = .56*pump+(.69+.047*np.sin(theta))*wash(t,*flow)*load
    x *= .82+.38*bump(t,12.1,1.33)
    # Let the first glimpse of the ship bring in the overtones of this
    # same loop. Some vibration remains on speakers that lose the keel bass.
    approach = .39+.61*rise(t,2.1,6.4)
    scatter = [.46*approach*wash(t,*flow) for _ in range(2)]
    v.print(x*approach,[(-46.,-.41,.41,262),(-32.8,(-.08,.44),.27,620)],
            decor=scatter)

def drum():
    v = Source('Drum',3150,3,3)
    t = v.t
    angle = 2*(t-15.65)
    load = ((1+np.cos(angle))*.5)**5
    drive = rotation(t,2*268/TAU,.002,.26)
    rotor = shaft(drive,(1,.64),(2,.49),(3,.17),(6,.109),(9,.034))
    bearing = wash(t,(63,15),(126,14,.64),(277,30,.45),(443,36,.26),(836,74,.13))
    x = rotor*(.74+.29*load)+bearing*(.53+.46*load+.08*drift(t,.084))
    # An imperfect bearing seat loads at the same angle every turn.
    # Only the eccentricity repeats, with new excitation at each pass.
    race = [(172,.054,.47),(313,.037,.48),(495,.019,.76),(802,.012,.51),
            (1052,.006,.31)]
    for k,depth in enumerate((1.,.85)):
        at = 15.65+k*np.pi
        x += (.32*depth*bump(t,at-.033,.095)*
              wash(t,(238,38),(517,32,.87),(751,89,.56),(1042,96,.24)))
        for dt in (-.05,.012,.036):
            knock(x,t,at+dt+rng.uniform(-.005,.005),rng.uniform(.55,1.04)*depth,
                  race,.0009,.23,.008,pitch=rng.uniform(.95,1.03))
    x *= 1-.56*rise(t,16.65,19.55)
    v.print(x,[(-32.45,(-.5,-.62),.29,1040)])

def fan():
    v = Source('Fan',427,4,5)
    t = v.t
    rpm = rotation(t,31.68,.0027,.67)
    blades = shaft(rpm,(2,.18),(7,.31),(14,.091),(21,.038))
    other = shaft(rotation(t,32.14,.0037,.74),(2,.16),(7,.125),(14,.05))
    duct = ((84,16),(169,52,.91),(263,30,.8),(401,100,.63),
            (723,139,.31),(1235,256,.155),(2180,581,.062),(3910,1054,.021),(7400,1900,.006))
    grill = wash(t,(482,31),(795,83,.53),(1412,235,.49),(3030,860,.17),(6250,1320,.054))
    # The first few inches of the move carry the listener past the grille.
    # High air noise falls away off-axis. The motor and the room stay present.
    past = rise(t,23.88,26.23)
    away = rise(t,27.63,29.48)
    air = wash(t,*duct)*(.67+.09*drift(t,.45)+.026*np.sin(7*rpm))
    jet = grill*(.24+.063*drift(t,.24))*(1.-.43*past-.24*away)
    direct = air*(1.-.11*past-.16*away) + jet + .87*blades + other
    pres = 1+.13*rise(t,20.,23.)-.18*past-.205*away
    diffuse = [.47*(1-.06*past-.105*away)*wash(t,*duct) for _ in range(2)]
    v.print(direct*pres,[(-37.5,-.35,.49,316),(-27.45,(.275,.49),.29,9600)],
            decor=diffuse)

def knock(x,t,at,level,modes,attack=.0006,grain=.16,ring=.007,
          bands=((440,184),(1300,460,.45),(2800,868,.17)),pitch=1.):
    """Finite contact followed by modes of the struck object.
    Each mode gives frequency, amplitude decay time and initial weight.
    """
    s = t.searchsorted(at)
    e = min(len(t),s+int(7*RATE*max(ring,max(m[1] for m in modes))))
    u = t[s:e]-at
    if len(u) < 12:
        return
    y = np.zeros_like(u)
    # Pitch relaxes very slightly as the point of impact unloads.
    phase = TAU*pitch*(u+.000071*(1.-np.exp(-u/.008)))
    for f,tau,a in modes:
        y += a*np.sin(f*phase*rng.uniform(.994,1.006)+rng.uniform(-.55,.55))*np.exp(-u/tau)
    y += grain*wash(u,*bands)*np.exp(-u/ring)
    y *= rise(u,0,attack)*rise(u,u[-1],.82*u[-1])
    x[s:e] += level*y/max(1.e-9,peak(y))

def flash():
    v = Source('Flash',501,1,1)
    t = v.t
    x = np.zeros_like(t)
    # At the late flash, the switching current couples to the structural pickup.
    # Keep the 24-frame clock. Independently shaped discharges, no pitched ping.
    for k,depth in enumerate([1.,.61,.82,.72]):
        at = cue(1,BEACON+24*k)+rng.uniform(-.004,.005)
        i = t.searchsorted(at)
        s = slice(i,i+int(.27*RATE))
        u = t[s]-at
        pulse = swell(u,0,.003,.016,.024)
        recharge = swell(u,.017,.046,.052,.25)*np.exp(-u/.128)
        spark = wash(u,(389,92),(673,111,.7),(932,136,.31),(1425,224,.18))
        x[s] += depth*(.47*pulse*spark+.19*recharge*wash(u,(129,24),(245,31,.43)))
        knock(x,t,at+.001,.46*depth,[(177,.029,.8),(586,.013,.53),(799,.008,.38)],.0018)
    v.print(x,[(-32.5,-.52,.36,1170)],transient=True)

def pivots():
    v = Source('Pivots',7077,2,2)
    t = v.t
    current = rotation(t,69.8,.028,.54)
    drive = shaft(current,(1,.66),(2,.52),(4,.22),(6,.13),(8,.058))
    joints = wash(t,(114,9),(234,15,.55),(375,31,.37),(664,64,.155))
    load = (.16+.67*bump(t,10.69,.70)+.46*bump(t,13.55,.79))
    x = (.26*drive+.23*joints)*load*(1+.24*drift(t,.22))
    # A few neighbouring thermal slips, only one prominent.
    hinge = [(102,.12,.34),(236,.082,.62),(373,.061,.56),(598,.039,.45),
             (847,.023,.43),(1265,.015,.195),(1703,.011,.143)]
    # Three sets of roots slide at different points in the track.
    # The loudest slip and its little aftershock stay on the same pin.
    inboard,near,far = (np.zeros_like(t) for _ in range(3))
    for part,a,g,p in [(far,9.775,.51,.82),(near,SLIP,1.,1.),
                       (near,SLIP+.094,.36,1.028),(far,12.674,.43,.68),
                       (inboard,13.401,.7,.91),(near,14.11,.32,.74)]:
        knock(part,t,a,g,hinge,.0018,.17,.012,pitch=p)
    v.print(x,[(-37.35,(-.31,.38),.28,1580)],
            spots=((near,.345),(inboard,-.185),(filter_top(far,660),-.48)))

def dish():
    v = Source('Dish',3080,2,2)
    t = v.t
    moving = .65*swell(t,9.22,10.39,11.22,12.97)+.43*swell(t,12.83,13.31,13.69,14.51)
    speed = 85+33*moving+2*drift(t,.45)
    phi = rotation(t,speed,.0052,.2)
    gimbal = shaft(phi,(1,.41),(2,.53),(4,.23),(5,.078),(6,.04))
    friction = wash(t,(142,21),(298,32,.42),(542,51,.30),(771,42,.12))
    x = moving*(.65*gimbal+.32*friction)*(.94+.11*drift(t,.11))
    v.print(x,[(-41.5,(-.26,-.62),.33,775)])

def shutter():
    v = Source('Shutter',9427,4,4)
    t = v.t
    u = swell(t,19.49,20.41,21.03,22.52)
    # Hinge turning very little. Spindle unloads into a soft stop.
    theta = rotation(t,51.+12.4*u,.019,.42)
    worm = shaft(theta,(2,.41),(3,.55),(6,.21),(9,.104))
    track = wash(t,(95,19),(196,25,.63),(354,23,.43),(515,65,.26),(963,117,.104))
    x = (.29*worm+.32*track)*u*(.98+.24*drift(t,.116))
    joint = [(129,.06,.61),(308,.052,.61),(477,.029,.38),(805,.013,.27)]
    for at,fill in [(20.25,.21),(20.86,.37),(21.745,.28)]:
        knock(x,t,at,fill,joint,.0027,.172,.012,pitch=rng.uniform(.91,1.09))
    v.print(x,[(-37.3,(.47,.23),.23,904)])

def window_seat():
    v = Source('Rim',4237,4,4)
    t = v.t
    at = cue(4,SEAT)
    # Broad pane modes driven through the gasket when the shutter seats.
    modes = [(119,.083,.78),(228,.059,.64),(385,.042,.47),(631,.019,.24),
             (879,.026,.17)]
    x = np.zeros_like(t)
    knock(x,t,at,1.,modes,.0025,.14,.007)
    knock(x,t,at+.067,.22,modes,.0033,.13,.005,pitch=.98)
    # A second, lightly coupled pane takes a little longer to settle.
    glass = [(231,.141,.85),(392,.108,.65),(658,.083,.40),(1008,.053,.16)]
    inside = np.zeros_like(t)
    knock(inside,t,at+.006,.215,glass,.012,.13,.007)
    v.print(x,[(-25.4,-.06,.39,1050)],transient=True,spots=((inside,-.27),))

def friction(x,t,start,end,cycles,amount,profile,sharpness):
    """Braid sliding over a lip, or the much shorter draw of the keeper.
    A congregation of tiny irregular contacts excites a continuous surface.
    Both density and pressure change through a pull.
    """
    s = slice(t.searchsorted(start),t.searchsorted(end))
    u = t[s]-start
    v = u/(end-start)
    density = cycles*(.44+.56*np.sin(np.pi*v)+.16*drift(u,.041))
    phase = np.cumsum(density)/RATE
    idx = np.nonzero(np.diff(np.floor(phase)))[0]
    shiver = np.zeros_like(u)
    for i in idx:
        w = rng.uniform(.0014,.0059)*sharpness
        sub = slice(i,i+round(5*w*RATE))
        z = (u[sub]-u[i])/w
        shiver[sub] += rng.uniform(.57,1.2)*z*np.exp(1-z)*rise(z,5.,3.74)
    pressure = (1+.29*drift(u,.027)+.13*drift(u,.004))
    ripples = (.40+.60*shiver/(.15+shiver.mean()))
    x[s] += amount*pressure*ripples*wash(u,*profile)*swell(v,0,.23,.66,1.)

def guide():
    v = Source('Guide',8213,3,3)
    t = v.t
    # Nominal jacket pitch 2.5 mm. Friction changes as the braid loads the lip.
    # The guide vibrates through the loaded length between two pulleys.
    # The more tightly drawn the braid, the shorter the round trip.
    at = cue(3,YIELD)
    braid = ((196,48),(386,54,.62),(663,80,.53),(1093,218,.27),
             (1670,359,.105),(2300,610,.027))
    x = .084*wash(t,*braid)*(.94+.34*drift(t,.29))
    friction(x,t,14.86,16.53,160,.18,braid,.87)
    friction(x,t,16.33,at+.098,160,.29,braid,.87)
    friction(x,t,at+.22,19.64,160,.133,braid,.87)
    # Contact pressure unloads at the damper and builds again as it returns.
    load = swell(t,at-.79,at-.076,at-.023,at+.103)
    release = swell(t,at-.047,at+.02,at+.074,at+.425)
    x *= (1.-.63*release)
    flight = .0036/np.sqrt(1.+.58*load-.15*release+.075*drift(t,.18))
    n = np.arange(len(t))
    reflected = x
    response = x.copy()
    for _ in range(4):
        reflected = (.37+.16*load)*np.interp(n-RATE*flight,n,reflected,left=0.)
        response += reflected
    # A much duller vibration at the probe socket. Let it trail the
    # guide a little longer as the length of deployed line increases.
    # Assumed 6 m paid out by the cut, 50 m/s transverse wave speed.
    delay = RATE*(6.+.40*(t-15.))/50.
    socket = np.interp(n-delay,n,filter_top(response,615),left=0.)
    socket *= (.23+.32*rise(t,15.27,18.81))
    v.print(response,[(-36.75,(-.43,.23),.20,1960)],spots=((socket,.63),))

def damper():
    v = Source('Damper',535,3,3)
    t = v.t
    at = cue(3,YIELD)
    x = np.zeros_like(t)
    # The loaded guide gives, then returns. It is still paying out at the cut.
    yoke = [(136,.079,.96),(293,.048,.82),(575,.032,.46),(877,.024,.31),(1419,.012,.19)]
    for off,g,p in [(-.23,.42,.91),(-.038,.78,1.),(0,1.83,.97),(.149,.68,1.05),(.416,.26,.98)]:
        knock(x,t,at+off,g,yoke,.0012,.24,.009,pitch=p)
    x += (.125*bump(t,at+.024,.136)*wash(t,(142,13),(202,14,.67),(432,51,.43)))
    v.print(x,[(-16.6,-.27,.19,1520)],transient=True)

def keeper():
    v = Source('Keeper',95,5,5)
    t = v.t
    at = cue(5,CATCH)
    x = np.zeros_like(t)
    cloth = ((338,104),(702,179,.81),(1270,288,.69),(2314,544,.49),
             (3613,812,.32),(5573,1103,.21),(8387,1232,.13))
    # A very small brush, then webbing accelerating against a stitched loop.
    friction(x,t,at-1.873,at-1.49,86,.045,cloth,.83)
    friction(x,t,at-.66,at-.17,122,.083,cloth,.62)
    friction(x,t,at-.231,at+.054,218,.112,cloth,.69)
    friction(x,t,at+.35,at+.787,95,.048,cloth,.54)
    # Thick soft cover and metal fitting. The pull has very little inertia.
    cover = [(148,.047,.72),(283,.033,1.),(478,.023,.52),(820,.014,.31)]
    eye = [(533,.019,.49),(1292,.015,.78),(2236,.008,.53),(3710,.006,.33),(5207,.004,.17)]
    knock(x,t,at,.82,cover,.0012,.32,.011)
    knock(x,t,at+.008,.51,eye,.00029,.34,.0033,cloth)
    knock(x,t,at+.043,.26,eye,.00041,.24,.0037,cloth,pitch=.96)
    knock(x,t,at+.582,.17,cover,.0027,.23,.009,pitch=.92)
    def corner(t):
        return -.19-.21*rise(t,at-2.1,at)+.095*rise(t,at,at+1.15)
    v.print(x,[(-8.,corner,.12,11900)],transient=True)

def pages():
    v = Source('Leaves',2004,5,5)
    t = v.t
    at = cue(5,CATCH)
    x = np.zeros_like(t)
    paper = ((758,199),(1531,341,.86),(2498,430,.82),(3978,526,.72),
             (5741,914,.61),(8147,1140,.4),(11667,1553,.18))
    edge = [(411,.014,.57),(930,.008,.62),(1538,.006,.44),(3597,.004,.21)]
    # A leaf bending slowly produces brief avalanches of fine wrinkles,
    # a little later than the cover. Skew the cluster towards its first snap.
    for a,d,g in [(-.89,.25,.045),(-.211,.263,.058),(.041,.248,.16),(.243,.21,.119),
                  (.692,.28,.072),(.943,.145,.037)]:
        # The bowed leaf rubs softly along its whole edge. Bright fibres
        # arrive in short groups where the paper actually buckles.
        sl = slice(t.searchsorted(at+a),t.searchsorted(at+a+d))
        local = t[sl]
        rub = np.zeros_like(local)
        friction(rub,local,at+a,at+a+d,133,.85*g,paper,.47)
        wrinkles = np.zeros_like(local)
        for centre in rng.uniform(.08,.78,int(3+8*d)):
            pressure = rng.uniform(.61,1.28)
            span = rng.uniform(.004,.024)
            wrinkles += pressure*bump(local,at+a+centre*d,span*.84)
            for dt in np.sort(rng.exponential(span,rng.integers(2,7))):
                if centre*d+dt > d:
                    continue
                weight = pressure*g*rng.uniform(.64,1.92)*np.exp(-.55*dt/span)
                knock(x,t,at+a+centre*d+dt,weight,edge,.00019,.99,.0018,paper,
                      pitch=rng.uniform(.71,1.49))
        body = filter_top(rub,2640)
        x[sl] += body*.86 + (rub-body)*(.11+1.14*np.tanh(wrinkles))
    def edge_pan(t):
        return -.105-.16*rise(t,at-1.17,at)+.23*rise(t,at+.014,at+.94)
    v.print(x,[(-13.2,edge_pan,.14,12300)],transient=True)

def relay():
    v = Source('Lock',990,5,5)
    t = v.t
    at = cue(5,LOCK)
    x = np.zeros_like(t)
    housing = [(273,.041,.62),(592,.019,1.),(1154,.015,.64),(1747,.011,.44),
               (2771,.0067,.36),(4169,.004,.20)]
    contacts = [(871,.009,.40),(2135,.006,.66),(3219,.004,.52),(5741,.0031,.26)]
    edge = ((880,403),(2412,750,1.3),(4727,1162,.69),(8817,1201,.26))
    # One small relay. Short plunger travel, contact bounce, panel response.
    knock(x,t,at-.013,.41,housing,.00035,.35,.0036,edge,.91)
    knock(x,t,at,.86,housing,.00026,.29,.0041,edge)
    knock(x,t,at+.0007,.62,contacts,.00012,.48,.0019,edge)
    knock(x,t,at+.0036,.36,contacts,.00012,.4,.001,edge,1.06)
    knock(x,t,at+.021,.22,housing,.00061,.31,.0037,edge,.97)
    v.print(x,[(-12.6,.45,.28,11700)],transient=True)

def bands(x):
    """Parseval, both channels, with singleton DC and Nyquist bins."""
    transform = np.fft.rfft(x,axis=0)
    power = np.sum(np.abs(transform)**2,axis=1)
    power[0] *= .5
    if len(x)%2 == 0:
        power[-1] *= .5
    hz = np.fft.rfftfreq(len(x),1/RATE)
    edges = (hz.searchsorted(200.), hz.searchsorted(2000.,side='right'))
    energy = np.array([z.sum() for z in np.split(power,edges)])
    return energy*100/energy.sum()

def treble_fold(x):
    # Compare power above 2 kHz before and after averaging the channels.
    fft = np.fft.rfft(x,axis=0)[len(x)*2000//RATE+1:]
    if len(x)%2 == 0:
        fft[-1] /= np.sqrt(2.)
    return 10*np.log10(np.mean(np.abs(fft.mean(axis=1))**2)/np.mean(np.abs(fft)**2))

def corr(x):
    return np.corrcoef(x.T)[0,1]

def interpolated_peak(x):
    """Check between PCM samples with 4x band-limited interpolation.

    Both ends have faded to zero. Padding the spectrum adds intermediate
    points without changing the existing ones. Split the old Nyquist bin.
    """
    highest = 0.
    for channel in x.T:
        bins = np.fft.rfft(channel)
        bins[-1] *= .5
        dense = np.fft.irfft(bins,4*len(x))*4
        assert peak(dense[::4]-channel) < 1.e-9
        highest = max(highest,peak(dense))
        del dense
    return highest

def report(x, gain):
    path = HERE/'SOUNDNOTES.md'
    marker = '## Timings and measurements'
    previous = path.read_text() if path.exists() else '# Sounding'
    lines = [previous.split(marker)[0].rstrip(), '', marker, '']
    add = lines.append
    add('The table gives nominal cue times and the nearest frame in each shot. The two channel readings cover the full mix from 5 ms before the cue to 45 ms after it. Mono change compares the RMS of their average with stereo RMS over the same 50 ms.')
    add('')
    add('| Cue | Shot frame | Time (s) | L dBFS RMS | R dBFS RMS | Mono change (dB) |')
    add('|---|---:|---:|---:|---:|---:|')
    for name,shot,at in [('First tracking pulse',1,cue(1,BEACON)),
                         ('Radiator pin slips',2,SLIP),
                         ('Tip damper yields',3,cue(3,YIELD)),
                         ('Shutter settles on rim',4,cue(4,SEAT)),
                         ('Keeper takes load',5,cue(5,CATCH)),
                         ('Contacts seat',5,cue(5,LOCK))]:
        frame = 1+round((at-CUTS[shot-1])*24)
        u = x[round((at-.005)*RATE):round((at+.045)*RATE)]
        left,right = [db(rms(z)) for z in u.T]
        fold = db(rms(u.mean(axis=1))/rms(u))
        add(f'| {name} | S{shot} · {frame} | {at:.3f} | {left:.2f} | {right:.2f} | {fold:+.2f} |')
    add('')
    add('Run `python3 sound.py` to regenerate the sound and these tables. The seeds are fixed. The master uses a single gain change, with no clipping or peak limiting. It has a 400 ms entrance, a 600 ms exit and triangular dither at 16 bits. All mix readings below come from reopening the rendered PCM. Checks are numerical only.')
    add('')
    add(f'**ambience.wav** · {len(x)/RATE:.3f} seconds · {RATE:,} Hz · stereo signed 16-bit PCM · {len(x):,} frames ({x.size:,} individual samples) · {RATE//24:,} stereo frames per picture frame.')
    add('')
    add(f'**Whole track** · {db(peak(x)):.2f} dBFS peak ({peak(x):.6f} full scale) · {db(rms(x)):.2f} dBFS RMS ({rms(x):.6f} full scale) · L/R correlation {corr(x):.4f} · {(db(rms(x.mean(axis=1)))-db(rms(x))):.2f} dB change when folded to mono by averaging.')
    add('')
    top = db(interpolated_peak(x))
    add(f'The estimated peak with 4× interpolation is {top:.2f} dBFS. The largest PCM sample occurs at {np.argmax(np.abs(x))//2/RATE:.5f} s.')
    add('')
    add('Peak is the largest absolute sample in either channel. RMS pools both channels. All levels use 32,768 counts as 0 dBFS. Correlations are zero-lag Pearson coefficients. Energy percentages sum the squared Fourier amplitudes from both channels, counting both frequencies of each conjugate pair. The middle band includes both endpoints.')
    add('')
    add('### Perspective and spectrum')
    add('')
    add('| View | Peak dBFS | RMS dBFS | L RMS | R RMS | L/R corr. | <200 Hz | 200–2,000 Hz | >2,000 Hz |')
    add('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for label,seg in [('All',x)]+[(f'S{i}',x[s]) for i,s in enumerate(SHOTS,1)]:
        b = bands(seg)
        p = ' | '.join(f'{v:.4f}%' if v >= .00005 else '<0.0001%' for v in b)
        add(f'| {label} | {db(peak(seg)):.2f} | {db(rms(seg)):.2f} | {db(rms(seg[:,0])):.2f} | {db(rms(seg[:,1])):.2f} | {corr(seg):.4f} | {p} |')
    add('')
    add(f'The cabin uses a close stereo pair to keep the fine sounds of the paper and relay clear in mono. Above 2 kHz the level change on folding S5 to mono is {treble_fold(x[SHOTS[4]]):.2f} dB.')
    add('')
    add('### Source RMS by shot, in dBFS')
    add('')
    add('Each row is an isolated stereo source at its final mix gain, including the fades and excluding the shared dither. The figures cover the whole shot, so brief events read low. The last column gives each source’s highest sample anywhere in the film. A dash means silence or below −120 dBFS. Small values in adjacent shots include the 24 ms of overlap on each side of a cut.')
    add('')
    add('| Source | S1 | S2 | S3 | S4 | S5 | Peak dBFS |')
    add('|---|---:|---:|---:|---:|---:|---:|')
    for name,values in LEVELS.items():
        line = ' | '.join('—' if a*gain < 1.e-6 else f'{db(a*gain):.2f}' for a in values)
        add(f'| {name} | {line} | {db(PEAKS[name]*gain):.2f} |')
    add('')
    head = np.max(np.array(list(LEVELS.values())),axis=0)
    spread = db(head/LEVELS['Return'])
    floor = db(np.sqrt(np.mean(x.reshape((-1,RATE//20,2))**2,axis=(1,2))))
    add(f'The continuous **Return** bed sits {spread.min():.1f}–{spread.max():.1f} dB below the loudest source by shot RMS. The quietest 50 ms block between the entrance and exit fades measures {floor[8:-12].min():.2f} dBFS RMS.')
    add('')
    add('### Cut checks')
    add('')
    add(f'Complementary cubic gain ramps crossfade the two views over {CROSS*1000:.0f} ms ({round(CROSS*RATE):,} samples per channel), centred on the picture cut. The maximum is the largest absolute change between adjacent samples on either channel within ±100 ms. Offset gives the time of the later sample relative to the cut. The final column isolates the exact boundary.')
    add('')
    add('| Cut at s | Max counts | Max / full scale | Offset ms | Side | Boundary / full scale |')
    add('|---:|---:|---:|---:|---|---:|')
    for cut in CUTS[1:-1]:
        k = round(cut*RATE)
        radius = RATE//10
        dx = np.abs(np.diff(x[k-radius:k+radius+1],axis=0))
        j,c = np.unravel_index(np.argmax(dx),dx.shape)
        m = dx[j,c]
        add(f'| {cut:.3f} | {round(m*32768):,} | {m:.6f} | {(j+1-radius)*1e3/RATE:+.3f} | {"LR"[c]} | {peak(x[k]-x[k-1]):.6f} |')
    add('')
    add('### One-second readings')
    add('')
    add('| Interval, s | Peak dBFS | RMS dBFS | L/R corr. |')
    add('|---|---:|---:|---:|')
    for i,sec in enumerate(x.reshape((-1,RATE,2))):
        add(f'| {i}–{i+1} | {db(peak(sec)):.2f} | {db(rms(sec)):.2f} | {corr(sec):.4f} |')
    temp = path.with_suffix('.part')
    temp.write_text('\n'.join(lines)+'\n')
    temp.replace(path)

def save():
    # Preserve the level of the room if a contact cue is moved or removed.
    gain = min(amp(2.25),amp(-4.5)/peak(MIX))
    master = MIX*gain
    assert np.isfinite(master).all() and peak(master) < amp(-3)
    noise = np.random.default_rng(31291)
    dither = noise.random(master.shape)-noise.random(master.shape)
    pcm = np.rint(master*32768+dither*FADES[:,None]).astype('<i2')
    path = HERE/'ambience.wav'
    temp = path.with_suffix('.part')
    with wave.open(str(temp),'wb') as f:
        f.setparams((2,2,RATE,N,'NONE','not compressed'))
        f.writeframes(pcm.tobytes())
    with wave.open(str(temp),'rb') as f:
        assert (f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getnframes()) == (2,2,RATE,N)
        check = np.frombuffer(f.readframes(N),'<i2').reshape(N,2)/32768.
    assert peak(check) < amp(-3)
    assert -.2 < corr(check) < .9
    assert all(-.2 < corr(check[q]) < .9 for q in SHOTS)
    bed_gap = db(np.max(list(LEVELS.values()),axis=0)/LEVELS['Return'])
    assert np.all((20 <= bed_gap) & (bed_gap <= 30))
    assert np.all(check[[0,-1]] == 0.)
    assert np.all(np.any(check.reshape(-1,RATE//100,2),axis=(1,2)))
    temp.replace(path)
    print(f'{path}  {N/RATE:.3f} s  {N:,} stereo frames  {RATE:,} Hz  16-bit PCM')
    print(f'Master  peak {db(peak(check)):.2f} dBFS  RMS {db(rms(check)):.2f} dBFS  correlation {corr(check):.4f}')
    for i,s in enumerate(SHOTS,1):
        x = check[s]
        print(f'S{i}  peak {db(peak(x)):.2f} dBFS  RMS {db(rms(x)):.2f} dBFS  correlation {corr(x):.4f}')
    return check,gain

if __name__ == '__main__':
    return_duct()
    keel()
    hot_loop()
    flash()
    pivots()
    dish()
    drum()
    guide()
    damper()
    shutter()
    window_seat()
    fan()
    keeper()
    pages()
    relay()
    report(*save())
