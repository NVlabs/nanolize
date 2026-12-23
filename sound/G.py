"""Eagle / G, bars 41–46. Rebuild the stereo ambience and its measurement sheet.

Run with python3.11 sound.py
All sounds are made here. A frame number prefixed G counts from one.
"""
from functools import partial
from pathlib import Path
import wave
import numpy as np

HERE = Path(__file__).resolve().parent
SR = 48_000
N = SR * 17583 // 1000          # requested sound length, 16 samples short of 422 frames
T = np.arange(N) / SR
EDGES = [0, 71*2000, 141*2000, 211*2000, 334*2000, N]
SHOTS = [slice(a,b) for a,b in zip(EDGES,EDGES[1:])]
XFADE = 2304                    # 48 ms centred on each picture cut
FFT_LEN = 864000                # enough pre-roll for reflections and AC coupling
TAU = 2*np.pi
KEYS = [('VERB',254,-.31), ('5',271,0.), ('NOUN',289,-.31),
        ('9',307,.105), ('ENTR',324,.31)]  # 22.87 mm column pitch
DWELL = (.104,.092,.117,.091,.125)  # rubber lets go, spring reaches the top
CASTING = ((217,.69,.031),(351,.68,.019),(593,.46,.022),(935,.34,.012))
rng = np.random.default_rng(11071969)


def g(frame):
    return (frame-1)/24


def amp(db):
    return 10.**(np.asarray(db)/20.)


def rms(x):
    return np.sqrt(np.mean(x*x))


def unit(x):
    return x / max(rms(x),1.e-12)


def peak(x):
    return np.max(np.abs(x))


def samples(s):
    return round(s*SR)


def clock(duration):
    return np.arange(samples(duration))/SR


def ease(x):
    x = np.clip(x,0.,1.)
    return x*x*(3.-2.*x)


def between(t,a,b):
    return ease((t-a)/(b-a))


def env(t, attack, release):
    # attack and decay constant of a small driven mode, in seconds
    v = (1.-np.exp(-t/attack))*np.exp(-t/release)
    return v / max(v.max(),1.e-15)


def drift(t, hz):
    """Smooth aperiodic movement of a mechanism or of the pressure in a duct."""
    u = (t-t[0])*hz
    i = u.astype(int)
    v = rng.uniform(-1.,1.,i[-1]+2)
    return v[i] + (v[i+1]-v[i])*ease(u-i)


def colour(n, shape):
    """A unique noise field. shape is a row of (Hz, dB) pairs on a log axis."""
    # Keep only the interior of a longer field, even for very short transients.
    m = n + 2048
    f = np.fft.rfftfreq(m, 1/SR)
    hz,db = np.array(shape,dtype=float).reshape(-1,2).T
    weight = amp(np.interp(np.log2(f[1:]), np.log2(hz), db))
    z = rng.standard_normal((2,len(f)-1))
    q = np.empty(len(f),complex)
    q[0] = 0
    q[1:] = weight*(z[0]+1j*z[1])
    return unit(np.fft.irfft(q,m)[1024:1024+n])


def field(shape, correlation):
    """Shared excitation, with independent left and right local resonances."""
    mid = np.sqrt(correlation)*colour(N,shape)
    return np.column_stack([mid+np.sqrt(1.-correlation)*colour(N,shape)
                            for _ in range(2)])


def pair(x):
    return np.column_stack((x,x))


def bus():
    return np.zeros((N,2))


def add(out, at, x, level, pan=0., *, spread=24):
    """Place one contact. Spread is the maximum channel delay in samples.
    Moving close sources take a pair of pan endpoints and use level alone.
    """
    start = samples(at)
    n = len(x)
    edge = min(n//4, samples(.0018))
    x = x.copy()
    x[-edge:] *= ease(np.linspace(1.,0.,edge))
    x[:6] *= ease(np.linspace(0.,1.,6))
    x *= amp(level)/max(peak(x),1.e-14)
    if isinstance(pan,tuple):
        i = np.arange(max(0,-start),min(n,N-start))
        path = pan[0]+(pan[1]-pan[0])*between(i,.07*n,.93*n)
        for ch,side in enumerate((-1,1)):
            out[start+i,ch] += np.sqrt(1.+side*path)*x[i]
        return
    for ch,side in enumerate((-1,1)):
        j = start + round(spread*max(0.,-side*pan))
        a,b = max(0,-j),min(n,N-j)
        if b>a:
            out[j+a:j+b,ch] += np.sqrt(1+side*pan)*x[a:b]


# Close pickup at a coincident pair. Keep the stereo level cues and
# let the first reflected paths provide time differences. Delaying one
# copy of the direct sound hollows out the spring returns in mono.
close_contact = partial(add, spread=0)


def hit(t, modes, attack=.00055, detune=.018):
    """A collection of damped modes (frequency, relative force, decay time).
    All excited by the same short contact, but with non-identical damping.
    """
    x = np.zeros_like(t)
    for f,strength,decay in modes:
        hz = f*rng.uniform(1-detune,1+detune)
        phase = rng.uniform(-.48,.48)
        x += strength*rng.uniform(.83,1.13)*np.sin(TAU*hz*t+phase)*env(
            t,attack*rng.uniform(.8,1.2),decay*rng.uniform(.84,1.12))
    return x


def rotor(t, speed, weights, jitter=.004):
    # Integrate actual shaft speed, including wander, to keep phase continuous.
    phase = np.cumsum((TAU/SR)*speed*(1+jitter*drift(t,2.7)+.0009*drift(t,19.)))
    return unit(sum(a*np.sin(n*phase+rng.uniform(-np.pi,np.pi)) for n,a in weights))


def shell_filter(x):
    # Damped panel / obscured path. Causal pole pair, no pre-echo at a key stop.
    i = np.arange(160)
    kernel = (i+1)*np.exp(-i*TAU*870/SR)
    kernel /= kernel.sum()
    return np.column_stack([np.convolve(np.pad(ch,(len(kernel)-1,0),'reflect'),
                                        kernel,'valid') for ch in x.T])


def cabin_echo(x, seed):
    """Short stereo response of the same small cabin to each source position.
    First hard returns across 0.45–3 m, then scattering from liners and suits.
    """
    local = np.random.default_rng(6900+seed)
    # Put reflected pre-roll into the convolution guard interval. The cabinet
    # is already live on the first sample. The far end never wraps into it.
    m = FFT_LEN
    spectrum = np.fft.rfft(np.pad(x.mean(axis=1),(m-N,0),'reflect'))
    wet = bus()
    tau = clock(.112)
    for c in range(2):
        ir = (local.standard_normal(len(tau))*.013 * between(tau,.004,.009) *
              np.exp(-np.maximum(tau-.007,0)/.0135))
        for t,level in ((.0015,.61),(.0033,.42),(.0047,-.33),(.0061,.25),
                        (.0087,.2),(.0118,-.17),(.017,.107),(.023,.086)):
            ir[samples(t*local.uniform(.8,1.17))] += level*local.uniform(.85,1.17)
        air = np.exp(-np.arange(52)*TAU*3150/SR)
        ir = np.convolve(ir,air/air.sum())
        wet[:,c] = np.fft.irfft(spectrum*np.fft.rfft(ir,m),m)[-N:]
    return wet


class Stage:
    def __init__(self):
        self.mix = bus()
        self.readings = {}
        # Causal two-pole high pass. Keep subsonic offsets from short knocks
        # out of the mix, without moving the onset of any contact earlier.
        s = 1j*np.tan(np.pi*np.fft.rfftfreq(FFT_LEN))/np.tan(np.pi*17/SR)
        self.coupling = s*s/(s*s+np.sqrt(2.)*s+1.)

    def place(self, name, source, gain, pans, far, live=.48):
        """Per-shot trim, azimuth and shielding. Preserve the on-going performance
        across the edit. Both positions see the same sample during their overlap.
        """
        direct = source
        dark = shell_filter(source)
        wet = cabin_echo(source, len(self.readings))
        stem = bus()
        h = XFADE//2
        fade = .5-.5*np.cos(np.linspace(0.,np.pi,XFADE))
        for k,(db,p,d) in enumerate(zip(gain,pans,far)):
            if db is None:
                continue
            i,j = max(0,EDGES[k]-h), min(N,EDGES[k+1]+h)
            # A little sound reaches even a deeply screened listener by reflection.
            bright = amp(-24*d**1.55)
            room = live*(.24+.88*d)
            y = wet[i:j]*room
            for c,s in enumerate((-1,1)):
                delay = round(24*max(0,-s*p))
                ix = slice(max(0,i-delay),j-delay)
                out = slice(max(delay-i,0),None)
                y[out,c] += np.sqrt(1+s*p)*(bright*direct[ix,c]+(1-bright)*dark[ix,c])
                if i<delay:
                    ix = slice(delay-i,0,-1)
                    y[:delay-i,c] += np.sqrt(1+s*p)*(bright*direct[ix,c]+(1-bright)*dark[ix,c])
            if i>0:
                y[:XFADE] *= fade[:,None]
            if j<N:
                y[-XFADE:] *= 1-fade[:,None]
            stem[i:j] += amp(db)*y
        for c in range(2):
            line = np.pad(stem[:,c],(FFT_LEN-N,0),'reflect')
            stem[:,c] = np.fft.irfft(np.fft.rfft(line)*self.coupling,FFT_LEN)[-N:]
        self.readings[name] = np.array([rms(stem[s]) for s in SHOTS])
        self.mix += stem


def life_support(stage):
    # The air return stays comparatively dark. Quiet in every shot, always moving.
    shape = [12,-65,52,-19,105,-7,156,-8,275,0,530,-6,840,-7,1280,-11,
             1780,-10,3200,-15,4900,-23,7500,-24,12900,-46,19000,-92]
    flow = field(shape,.19)
    flow *= amp(1.35*drift(T,1.4)+.78*drift(T,4.7))[:,None]
    stage.place('Return air',flow,[-56,-48,-50,-54,-54],
                [.08,-.1,-.19,-.06,-.08],[.99,.31,.47,.40,.48],live=.32)

    # Winding, blade passage, and the broadband turbulence at the outlet.
    fan = field([10,-76,65,-23,121,-14,163,-4,217,-13,243,-5,319,-8,
                 377,0,433,-4,567,-12,792,-8,1100,-12,1800,-18,
                 2900,-16,5600,-26,8700,-38,14000,-78],.37)
    shaft = rotor(T,53.67,[(1,.29),(2,.73),(3,.21),(7,.52),(14,.17),(21,.047)])
    winding = rotor(T,107.78,[(1,.44),(2,.29),(3,.07)],.001)
    fan += pair(.225*shaft+.117*winding)
    fan *= amp(1.7*drift(T,.82)+.65*drift(T,8.3))[:,None]
    stage.place('Circulator', unit(fan),[-38.4,-33.5,-37.8,-37.,-38.7],
                [.29,-.4,-.6,-.42,-.46],[.94,.35,.68,.62,.73])


def descent(stage):
    # No propellant noise heard in air. Resolve vibration at the truss, floor
    # and panel separately. The bell stays at full power through the last hold.
    root = field([13,-75,26,-24,36,-7,49,0,66,-6,82,-1,102,-12,132,-8,
                  151,-11,178,-20,210,-19,290,-38,610,-80],.81)
    floor = field([36,-78,74,-22,118,-9,149,-2,176,-8,204,0,226,-5,
                   281,-12,334,-6,432,-15,605,-21,920,-20,1600,-39,3200,-88],.41)
    skin = field([90,-82,245,-24,345,-9,488,-4,535,-7,750,0,890,-6,1190,-11,
                  1510,-8,1950,-14,3500,-30,5600,-51,8200,-88],.31)
    fire = between(T,g(36),g(36)+.11)
    brake = between(T,g(89)-.37,g(89)+.03)
    thrust = fire*(.32+.68*brake+.17*np.exp(-((T-g(89)-.055)/.118)**2))
    root *= amp(1.55*drift(T,2.23)+.86*drift(T,10.54))[:,None]
    floor *= amp(1.9*drift(T,4.90)+1.35*drift(T,23.6))[:,None]
    skin *= amp(1.64*drift(T,2.61)+1.6*drift(T,34.97))[:,None]
    # Dural skin excited by the truss. A small amount of contact buzz when
    # the panel reaches its stop gives the vibration a different grain under load.
    strain = np.abs(.87*root+.36*floor)
    chatter = np.maximum(strain-1.42,0.)**1.25
    kernel = np.exp(-np.arange(768)/182)
    chatter = np.column_stack([np.convolve(ch,kernel/kernel.sum(),'full')[:N]
                               for ch in chatter.T])
    skin *= (.78+1.13*np.tanh(chatter*4.))*thrust[:,None]
    drive = (.82*root+.565*floor+.34*skin)*thrust[:,None]
    # Listen through the window frame as counterthrust ends, then through the
    # panel as the hand arrives. Keep the load but let the nearest surface lead.
    focus = -2.7*between(T,g(169),g(184))+1.7*between(T,g(200),g(210))
    drive *= amp(focus)[:,None]
    stage.place('Thrust frame',drive,[-26.5,-26.4,-28.7,-34.7,-36.4],
                [-.19,.02,-.14,.035,.02],[.95,.27,.52,.61,.72],live=.36)
    return (floor+.48*skin)*thrust[:,None]


def control(stage):
    jets = bus()
    # frame, side of hull, transmitted strength, interval to solenoid release
    cues = [(7,.46,-19,.067),(10,-.23,-22,.047),(19,.38,-20,.083),
            (27,-.35,-23,.049),(55,-.39,-21,.051),(59,.30,-23,.066),
            (89,.46,-13,.062),(91.6,-.34,-16,.042),(95.3,.37,-14,.078),
            (102,-.38,-17,.064),(124,.50,-14,.079),(126.8,-.33,-16,.057),
            (132,.41,-17,.050),(149,.36,-19,.073),
            (168,-.47,-14.5,.083),(171.3,.38,-17.5,.051)]
    t = clock(.31)
    for frame,pan,level,close in cues:
        modes = [(62,.95,.066),(108,.64,.042),(151,.57,.035),(259,.45,.029),
                 (414,.46,.015),(762,.29,.016),(1360,.19,.006)]
        if frame<72:
            # Before we come inside, listen at the truss. Left and right
            # brackets load opposite sides of a bending mode. A short kick
            # has little time to excite the low modes of the complete cabin.
            s = np.sign(pan)
            modes = [(62,.28+.12*s,.047),(108,.39-.16*s,.035),
                     (149,.38*s,.027),(259,.56+.21*s,.020),
                     (414,.61-.23*s,.011),(762,.31*s,.009),(1360,.20,.005)]
        body = hit(t,modes,attack=.0017)
        knock = colour(len(t),[52,-76,126,-2,293,0,550,-3,990,-5,2210,-14,5000,-59])
        pulse = body+.72*knock*env(t,.00068,.013)
        add(jets,g(frame),pulse,level,pan)
        valve = hit(t,[(111,.73,.032),(247,.57,.026),(531,.31,.012),(712,.48,.007)])
        add(jets,g(frame)+close,valve+.35*knock[::-1]*env(t,.001,.007),
            level-rng.uniform(7.3,11.2),pan*.87)
    stage.place('Jet valves',jets,[-1.6,.9,-.5,None,None],[0]*5,[.86,.25,.37,1,1])

    clamp = bus()
    for frame,level in [(36,-20.6),(55,-25.7)]:
        t = clock(.45)
        contact = hit(t,[(76,.64,.057),(143,.84,.041),(226,.50,.048),(513,.34,.024),
                         (904,.29,.018),(1422,.10,.012)],attack=.0031)
        add(clamp,g(frame),contact,level,-.28)
        # Flex, spring back, briefly lose contact, then settle. On trim the
        # clamp is already loaded and only its first few contacts carry.
        times = (.011,.023,.037,.058,.081,.116) if frame==36 else (.018,.036,.063,.094,.116,.153)
        for j,dt in enumerate(times):
            ring = hit(t,[(221,.54,.039),(516,.74,.020),(909,.60,.014),(1417,.36,.009)],
                       attack=.00042,detune=.006)
            loss = (1.9 if frame==36 else 3.7)*j
            add(clamp,g(frame)+dt+rng.uniform(-.0018,.0018),ring,
                level-4.1-loss+rng.uniform(-1.4,1.4),-.39)
    stage.place('Bell clamp',clamp,[0,None,None,None,None],[0]*5,[.79,1,1,1,1])


def friction(length, fine=None):
    """A rough surface drawn across a guide. The cable runs at varying speed.
    For the pressure suit, fine sets the contribution of the outer fibres.
    """
    t = clock(length)
    v = between(t,0,length*.28)*(1.-between(t,length*.51,length))
    if fine is None:
        # Two scales of roughness at the roller. Scan along the strands by
        # accumulated travel so their colour follows the pull of the tether.
        body = colour(len(t),[72,-72,242,-30,440,-15,860,-4,1380,0,
                              1730,-5,2100,-2,3130,-9,4620,-27,8400,-74])
        thread = colour(len(t),[550,-70,1460,-8,2370,-4,3280,0,4640,-5,
                                5700,-12,8110,-31,12000,-51,17000,-80])
    else:
        body = colour(len(t),[84,-72,221,-16,410,-2,726,0,1010,-6,2060,-8,
                              2680,-13,4250,-21,7510,-38,12800,-65])
        thread = colour(len(t),[630,-59,1700,-6,2970,-3,3456,0,4470,-9,6220,-5,
                                8500,-12,13200,-32,16500,-56,20000,-82])
    rough = body*amp(3.1*drift(t,23)+1.7*drift(t,68))
    grit = thread*amp(4.5*drift(t,42)+2.8*drift(t,123))
    impulse = np.zeros_like(t)
    times = rng.integers(0,len(t),int(109*length))
    impulse[times] = rng.uniform(-1.7,1.7,len(times))
    u = clock(.006)
    if fine is None:
        bearing = hit(u,[(438,.41,.0022),(942,.54,.0017),(1665,1,.0016),
                         (2691,.45,.0008)],attack=.00016)
        s = t/length
        speed = (.31+.69*between(s,0,.43))*(1.-.88*between(s,.51,.99))
        pos = np.cumsum(speed)
        drag = np.interp(pos,np.arange(len(t)),.65*rough+.56*grit)
        grit = np.convolve(impulse,bearing)[:len(t)]
        return (drag+.56*grit)*v*speed*amp(3.9*drift(t,11.))
    crinkle = hit(u,[(780,.96,.0018),(1530,1.07,.0011),(3780,.84,.0009),
                      (5720,.52,.0006)],attack=.00011)
    rub = rough+(.27+.4*fine)*grit+np.convolve(impulse,crinkle)[:len(t)]
    return rub*v*amp(5.*drift(t,11.))


def restraint(stage):
    reel = bus()
    # Floor reels draw on both sides of the waist. A loaded roller turning,
    # short irregular slips of cable and the anchor rocking in its fitting.
    travel = friction(.496)
    close_contact(reel,g(82),travel,-19.5,.47)
    drum = clock(.052)
    for dt in (.019,.027,.039,.088,.099,.141,.15,.154,.207,.239,.246,.314):
        grain = hit(drum,[(381,.42,.007),(726,.63,.004),(1640,1,.0035),
                          (2691,.59,.0028),(3551,.21,.0019)],.00032,.032)
        grain += .84*colour(len(drum),[394,-62,902,0,1890,-2,3570,-7,8110,-32,
                                       14000,-79])*env(drum,.00026,.004)
        close_contact(reel,g(83.4)+dt+rng.uniform(-.0017,.0017),grain,
            -24.2+rng.uniform(-2.6,2.6),.45 if dt<.18 else .22)
    seat = clock(.22)
    turn = hit(seat,[(171,.71,.025),(312,.56,.017),(628,.95,.012),
                     (1037,.71,.006),(2271,.45,.009),(3765,.23,.005)],.00054)
    wear = colour(len(seat),[221,-62,1156,-3,2416,0,5120,-8,8900,-24,14200,-74])
    turn += .47*wear*env(seat,.00025,.003)
    close_contact(reel,g(93)+.006,turn,-17.4,.42)
    close_contact(reel,g(93)+.025,hit(seat,[(631,.7,.013),(2065,1,.006),(3800,.28,.004)]),
        -26.5,.25)
    close_contact(reel,g(119),friction(.253),-25.6,.33)
    stage.place('Restraint reel',reel,[None,0,None,None,None],
                [0]*5,[1,.19,1,1,1],live=.43)


def suit(stage):
    suit = bus()
    # The shoulder moving backwards against the restraint, then the roll.
    for f,d,lvl,p in [(78,.286,-23,.53),(86,.5,-17.6,.32),(96.4,.206,-24,.26),
                      (121.4,.374,-22.9,.44)]:
        close_contact(suit,g(f),friction(d,.98),lvl,p)
    # Elbow first, then a cuff travelling a shorter arc than the index.
    # The broadest reach is NOUN to 9. Only a small shift to ENTR.
    close_contact(suit,g(239),friction(.432,.67),-26.6,(.72,.36))
    wrist = .36
    for k,(_,frame,p) in enumerate(KEYS):
        time = g(frame)
        end = .21+.72*p
        length = [.242,.263,.319,.257,.209][k]
        lead = [.086,.139,.071,.103,.148][k]
        fold = friction(length,[.68,.34,.46,.73,.22][k])
        level = [-26.8,-29.,-27.2,-25.2,-30.3][k]+rng.uniform(-.6,.6)
        close_contact(suit,time-length-lead,fold,level,(wrist,end))
        # Delay the slack fabric behind the lift so it clears the spring.
        # Cloth takes a moment to pull up behind an extended wrist.
        wrist = end + [.071,-.045,.085,.038,.062][k]
        lag = [.034,.071,.023,.052,.039][k]
        close_contact(suit,time+DWELL[k]+lag,friction(rng.uniform(.118,.184),.24),
            rng.uniform(-35,-30),(end,wrist))
        # Small compression of the pad and tack as it lifts.
        grain_t = clock(.067)
        touch = [-.054,-.042,-.061,-.047,-.072][k]
        for j,delta in enumerate([touch,DWELL[k]-rng.uniform(.013,.032)]):
            rub = colour(len(grain_t),[89,-60,271,-2,425,0,770,-8,1159,-3,
                                      1900,-7,3100,-14,6180,-35,8500,-59])
            pad = rub*env(grain_t,.006 if not j else .002,.010)
            pad += hit(grain_t,[(277,.76,.009),(413,.50,.012),(1037,.33,.005)],.0026)
            close_contact(suit,time+delta,pad,-22.6-4.7*j+rng.uniform(-1.2,1.2),p)
    close_contact(suit,g(329.6),friction(.326,.83),-26.7,(wrist,.62))
    close_contact(suit,g(334.4),friction(.31,.48),-25.4,(.62,.74))
    stage.place('Suit and glove',suit,[None,0,None,-.8,-5.3],[0]*5,
                [1,.15,1,.065,.4],live=.34)


def keyboard(stage):
    """Four things happen at each key. The pad beds (in suit), the detent yields,
    the cap bottoms against the common casting, then the spring returns it.
    """
    keys = bus()
    for j,(_,frame,pan) in enumerate(KEYS):
        at = g(frame)
        level = (-11.2,-14.0,-11.9,-13.6,-9.9)[j]
        pitch = (.966,1.052,.981,1.09,.942)[j]
        lift = DWELL[j]
        t = clock(.132)
        # Chassis is common to all keys. The two legends at the edges have
        # a little more low end and less plastic ring than the little numbers.
        cap = [(705,1,.012),(1129,.79,.0082),(1771,.62,.0062),
               (2551,.54,.0047),(3642,.45,.0038),(4740,.25,.0021)]
        spring = [(1413,.69,.0041),(2381,1,.0027),(3897,.48,.0064),(5526,.27,.002)]
        snap = colour(len(t),[160,-68,517,-16,850,-3,2020,0,3970,-4,
                               5920,-8,8340,-15,13300,-36,18100,-82])
        shoe = hit(t,CASTING,attack=.00094,detune=.006)
        cap_hit = hit(t*pitch,cap,attack=.00017,detune=.012)
        face = (1.14 if abs(pan)>.2 else .81)*shoe+cap_hit
        face += .96*env(t,.00016,.0029)*snap
        # An internal contact moving ahead of bottom dead centre.
        close_contact(keys,at-rng.uniform(.006,.011),
            hit(t,spring,.00014)+.51*snap*env(t,.00014,.00175),level-9.4,pan)
        close_contact(keys,at,face,level,pan)
        close_contact(keys,at+.0037+rng.uniform(-.0008,.0013),
            .7*shoe+hit(t,cap,.00027),level-10.7,pan)
        # The fingertip damps the return. Each stroke has its own dwell.
        back = hit(t*pitch,spring,.00032)+.66*hit(t,cap,.00069)
        back += .39*env(t,.00035,.0035)*snap[::-1]
        close_contact(keys,at+lift,back,level-rng.uniform(11,14),pan)
    stage.place('Key stops and returns',keys,[None,None,None,0,None],
                [0]*5,[1,1,1,.057,1],live=.44)


def casting_response(vibration):
    """Excite the key casting from its mounting feet, still under thrust.
    The same four modes as a struck key, more damped through the back.
    """
    t = clock(.134)
    ir = sum(a*np.sin(TAU*f*t)*np.exp(-t/(.55*decay)) for f,a,decay in CASTING)
    response = np.fft.rfft(ir,FFT_LEN)
    # Excite from changes of load. The FFT guard accommodates the entire
    # response after the last sample, with no wrap at the head.
    def ring(ch):
        change = np.diff(ch,prepend=0.)
        return np.fft.irfft(np.fft.rfft(change,FFT_LEN)*response,FFT_LEN)[:N]
    return unit(np.column_stack([ring(ch) for ch in vibration.T]))


def relay_path(closures):
    """From the covered relay bank to the face of the display.
    The enclosure rounds off the edge of each contact. The feet drive
    three of the casting's upper modes, damped by the panel behind it.
    """
    t = clock(.052)
    ir = (t+1/SR)*np.exp(-t*TAU*1600)
    ir /= ir.sum()
    for (hz,_,decay),coupling in zip(CASTING[1:],(.36,.76,1.)):
        tau = .31*decay
        ir += .75*coupling*2/(tau*SR)*np.sin(TAU*hz*t)*np.exp(-t/tau)
    # The kernel starts at zero delay. The guard interval is longer
    # than the response, so no contact can leak into an earlier frame.
    transfer = amp(4.3)*np.fft.rfft(ir,FFT_LEN)
    return np.column_stack([np.fft.irfft(np.fft.rfft(ch,FFT_LEN)*transfer,
                                         FFT_LEN)[:N] for ch in closures.T])


def display(stage, vibration):
    # A little colour from the powered housing. The ripple stays very low
    # and steady. No oscillator is switched on by either display event.
    case = field([85,-70,163,-13,217,-3,263,-13,336,-8,351,0,421,-16,
                  522,-14,593,-5,720,-13,935,-9,1220,-18,1580,-17,
                  1720,-24,2270,-25,3910,-34,4950,-42,9000,-57,12300,-80],.52)
    case = .79*case+.58*casting_response(vibration)
    supply = rotor(T,399.89,[(1,.65),(2,1.),(3,.11),(4,.19),(6,.08)],.00021)
    # The near hand briefly screens the panel. Let the listening position
    # move up to the glass once all the keys have been released.
    screen = -1.9*between(T,g(244),g(254))+1.9*between(T,g(323),g(339))
    glass = -2.1*between(T,g(331),g(340))+2.1*between(T,g(353),g(357))
    case *= amp(1.8*drift(T,1.97)+.96*drift(T,16.5)+screen+glass)[:,None]
    case += .139*pair(supply)+.041*pair(np.sin(TAU*400.34*T))
    stage.place('Panel housing',case,[None,-49,-50,-39.7,-36.0],
                [0,.02,-.4,.04,-.13],[1,.63,.79,.26,.09],live=.36)

    relays = bus()
    t = clock(.062)
    # Damped closures behind the front glass. Keep the cluster very short
    # so the ear never counts this as another keystroke. PROG itself is silent.
    def cluster(at,count,level,pan):
        offset = 0.
        for i in range(count):
            armature = hit(t,[(584,.32,.006),(1159,.66,.0046),(1790,.89,.0027),
                              (2965,.62,.0018),(4295,.36,.0034)],.00025,.052)
            grit = colour(len(t),[300,-68,904,-6,1650,0,3740,-9,7500,-20,13600,-67])
            add(relays,at+offset,armature+.69*grit*env(t,.00018,.002),
                level+rng.uniform(-2.,1.)-i*.34,pan+rng.uniform(-.09,.09))
            offset += rng.uniform(.0022,.0064)
    cluster(g(234),7,-23.3,-.07)
    for _,frame,_ in KEYS:
        cluster(g(frame)+rng.uniform(.022,.042),rng.integers(1,4),-29.5,.11)
    cluster(g(353),9,-22.8,0.)
    stage.place('Display relays',relay_path(relays),[None,None,None,0,2.3],
                [0]*5,[1,1,1,.38,.22],live=.31)


def transports(stage):
    # Each tape has its own idler and motor. Resolve their teeth through the
    # aperture, with short changes in load as the two scales move independently.
    tapes = bus()
    for j in range(2):
        grain = colour(N,[92,-66,212,-22,364,-4,448,0,663,-6,912,-4,1160,-11,
                          1720,-9,2830,-18,4190,-25,6830,-37,11500,-86])
        drift_load = 1.+.19*drift(T,.93)+.11*drift(T,3.2)
        run = np.zeros_like(T)
        for frame,width,power in [(79,.31,.66),(95,.21,.37),(110,.36,1.),
                                  (131,.23,.63),(157,.42,.43),(208,.61,.29),
                                  (298,.34,.31),(379,.44,.39)]:
            run += power*np.exp(-((T-g(frame)-rng.uniform(-.13,.13))/width)**2)
        speed = (32.71-3.9*j)*(drift_load+.28*run)
        idler = rotor(T,speed,[(4,.31),(6,1.),(12,.71),(21,.35),(34,.07)])
        tape = (grain+.22*idler)*amp(2.1*drift(T,14.)+2.5*drift(T,39.))
        tape *= (.48+.95*run)*drift_load
        pan = (-.27,.24)[j]
        tapes += np.column_stack((np.sqrt(1.-pan)*tape,np.sqrt(1.+pan)*tape))
        tick = clock(.035)
        # The tape doesn't tick once per digit. Quiet intermittent friction.
        pos = 0.
        while pos<g(423):
            pos += rng.uniform(.037,.192)
            if pos>=g(423):
                break
            i = min(N-1,samples(pos))
            tap = hit(tick,[(439,.65,.007),(724,.35,.004),(1358,.38,.004)],.00065)
            add(tapes,pos,tap,rng.uniform(4.1,8.6)+db(.68+run[i]),pan)
    stage.place('Tape drives',unit(tapes),[None,-34.9,-41.5,-43.1,-44.5],
                [0,-.09,-.53,-.18,-.26],[1,.25,.61,.57,.69],live=.47)


def film_camera(stage):
    # Fixed to the bar in the LMP window. A governed 6 fps movement runs right
    # through the cuts. Different impacts every cycle, small speed wander.
    motor = colour(N,[64,-80,128,-26,237,-9,402,0,517,-4,807,-7,1050,-3,
                      1524,-13,2148,-9,3600,-14,5600,-26,10900,-62,15000,-87])
    speed = 6.*(1+.0058*drift(T,1.9)+.002*drift(T,8.4))
    motor += .21*rotor(T,speed,[(22,.61),(32,.81),(66,.64),(131,.27),(232,.06)])
    motor *= amp(-40.9+1.2*drift(T,1.2)+1.1*drift(T,16.9))
    mechanism = bus()
    pos = -.095
    t = clock(.082)
    while pos < g(423):
        pull = hit(t,[(296,.66,.017),(523,.79,.009),(839,1,.005),(1451,.93,.004),
                      (2696,.58,.003),(3839,.21,.0024)],.00039,.013)
        claw = colour(len(t),[273,-72,679,-9,1342,-1,2657,-3,4530,-9,7280,-14,
                              10500,-25,16700,-72])
        pull += .69*claw*env(t,.00045,.005)
        level = rng.uniform(-24.6,-21.1)
        add(mechanism,pos,pull,level)
        # Film sliding over the pressure plate. The gate rub and the claw
        # have different excitations, with a little give before the shoe seats.
        drag = np.convolve(claw[::-1], np.hanning(17)/8., 'same')
        add(mechanism,pos+.0048,drag*env(t,.006,.013),level-rng.uniform(6.,10.))
        seat = hit(t,[(463,.65,.011),(740,1,.008),(1449,.85,.005),(2849,.42,.003)],.00033)
        add(mechanism,pos+rng.uniform(.029,.035),seat,level-rng.uniform(3.6,6.3))
        pos += 1./speed[max(0,min(N-1,samples(pos)))]+rng.uniform(-.0015,.0015)
    # Keep the governed drive running. Shift from the exposed claw sound
    # to vibration through the case as attention passes the bar to Earth.
    beyond = between(T,g(167),g(183))*(1.-between(T,g(212),g(224)))
    clear = amp(-1.75-7.8*beyond)[:,None]
    mechanism += pair(motor)
    enclosed = shell_filter(mechanism)
    transport = (clear*mechanism+(1.-clear)*enclosed)*amp(-2.2*beyond)[:,None]
    stage.place('16 mm transport',transport,[None,-7.8,1.4,-12.5,-14.2],
                [0,.49,-.21,.58,.61],[1,.48,.10,.73,.81],live=.49)

    bar = bus()
    # The crash bar rings after the pulses. The lead catches up with the mount.
    for frame,level in [(89,-16.8),(95.4,-20.2),(124,-18.3),(132,-21.9),
                        (149,-23.1),(168,-17.8),(171.3,-20.1)]:
        t = clock(.25)
        bell = hit(t,[(294,.65,.031),(648,.95,.048),(1270,.43,.021),
                      (1853,.42,.026),(3426,.25,.009)],.00069,.006)
        add(bar,g(frame)+.005,bell,level,.06)
        for j in range(rng.integers(3,7)):
            chatter = hit(t,[(528,.37,.007),(1222,.73,.009),(2620,.68,.004),
                             (4673,.3,.002)],.00019)
            add(bar,g(frame)+.016+.015*j+rng.uniform(-.004,.004),chatter,
                level-2.5-1.94*j+rng.uniform(-1.7,1.7),.19)
        coil = hit(t,[(207,.68,.018),(448,.81,.009),(715,.57,.011)],.0017)
        add(bar,g(frame)+rng.uniform(.10,.16),coil,level-6.5,.29)
    stage.place('Camera bar and lead',bar,[None,-4,0,None,None],
                [0,.47,.22,0,0],[1,.41,.09,1,1],live=.41)


def write_wave(x):
    # Hold the same print gain as the first pass, with 4.8 dB headroom
    # or more. Apply one gain for the whole scene, then triangular dither.
    gain = min(amp(2.9),amp(-4.8)/peak(x))
    quant = np.random.default_rng(353)
    dither = quant.random(x.shape)-quant.random(x.shape)
    raw = np.rint(x*(32768.*gain)+dither).astype('<i2')
    tmp = HERE/'ambience.part'
    with wave.open(str(tmp),'wb') as fp:
        fp.setparams((2,2,SR,N,'NONE','not compressed'))
        fp.writeframes(raw.tobytes())
    dest = HERE/'ambience.wav'
    tmp.replace(dest)
    with wave.open(str(dest),'rb') as fp:
        assert (fp.getframerate(),fp.getnchannels(),fp.getsampwidth(),fp.getnframes())==(SR,2,2,N)
        data = np.frombuffer(fp.readframes(N),'<i2').reshape(-1,2)/32768.
    print(dest, len(data), 'frames, stereo peak',peak(data),'rms',rms(data))
    return data,gain


def db(value):
    return 20.*np.log10(np.maximum(value,1e-15))


def bands(x):
    power = (np.abs(np.fft.rfft(x,axis=0))**2).sum(axis=1)
    # Parseval weighting of the two real-only bins
    power[0] *= .5
    if len(x)%2 == 0:
        power[-1] *= .5
    f = np.fft.rfftfreq(len(x),1/SR)
    return 100*np.histogram(f,bins=(0,200,2000,SR/2),weights=power/power.sum())[0]


def meter(x):
    return db(peak(x)),db(rms(x)),np.corrcoef(x.T)[0,1]


def qc(x,gain,layers):
    """Measure the re-opened PCM file. Stems are tapped just before summation."""
    assert len(x)==N and peak(x)<amp(-3)
    assert -.2 < meter(x)[2] < .9
    heading = '## Measurements'
    out = [heading,'',
           f'{len(x):,} stereo sample frames ({2*len(x):,} individual samples), '
           f'{len(x)/SR:.6f} s at {SR:,} Hz. Signed 16-bit PCM. '
           'The specified 17.583 s ends 16 samples before the end of the 422nd picture frame. '
           'Every cue uses 2,000 samples per picture frame, without time stretching.','',
           'Peak is the largest absolute sample across both channels. RMS uses both channels together. '
           'All levels are dBFS with full-scale sample magnitude equal to 1. '
           'L/R is the Pearson correlation at zero lag. Values below come from the saved WAV except for '
           'individual layers, which include the final gain before dither.','',
           '| Interval | Peak | RMS | L/R | <200 Hz | 200 Hz to <2 kHz | ≥2 kHz |',
           '|---|---:|---:|---:|---:|---:|---:|']
    spans = [('All',x)] + [(f'S{k+1}',x[s]) for k,s in enumerate(SHOTS)]
    for name,y in spans:
        p,r,c = meter(y)
        low,mid,high = bands(y)
        out.append(f'| {name} | {p:.2f} | {r:.2f} | {c:.3f} | {low:.2f}% | {mid:.2f}% | {high:.2f}% |')
    out += ['','Band shares use summed squared FFT magnitudes across both channels. '
            f'The (L + R) / 2 downmix changes RMS by {db(rms(x.mean(axis=1))/rms(x)):+.2f} dB.','',
            '### Per second','',
            '| Time in seconds | Peak | RMS | L/R |', '|---|---:|---:|---:|']
    for i in range(0,N,SR):
        j = min(N,i+SR)
        p,r,c = meter(x[i:j])
        out.append(f'| {i/SR:g}–{j/SR:g} | {p:.2f} | {r:.2f} | {c:.3f} |')
    out += ['','### Layer RMS by shot','',
            'The whole shot counts, including gaps between contacts. A dash means the source is absent. '
            'Very low readings next to a cut can include a short overlap from the neighbouring shot.','',
            '| Source | S1 | S2 | S3 | S4 | S5 |', '|---|---:|---:|---:|---:|---:|']
    for name,values in layers.items():
        row = ' | '.join('—' if r<1e-12 else f'{db(r*gain):.2f}' for r in values)
        out.append(f'| {name} | {row} |')
    bed = db(np.max(list(layers.values()),axis=0)/layers['Return air'])
    out += ['','Return air lies '+', '.join(f'{v:.1f}' for v in bed)+' dB below the strongest layer in S1 through S5 respectively.','',
            '### Continuity','',
            'Each change of position uses complementary raised cosine weights over 48 ms. '
            'Jumps are the largest absolute differences of successive samples in either channel, '
            'expressed as fractions of full scale and in 16-bit counts.','',
            '| Join | Time (s) | Max within ±100 ms | Counts | Offset (ms) | At join |',
            '|---|---:|---:|---:|---:|---:|']
    for k,i in enumerate(EDGES[1:-1]):
        m = samples(.1)
        dif = np.abs(np.diff(x[i-m-1:i+m+1],axis=0)).max(axis=1)
        j = dif.argmax()
        out.append(f'| S{k+1} → S{k+2} | {i/SR:.6f} | {dif[j]:.6f} | {round(dif[j]*32768)} | {(j-m)*1000/SR:+.2f} | {dif[m]:.6f} |')
    out += ['',
            f'RMS in the first and last 100 ms is {db(rms(x[:m])):.2f} and {db(rms(x[-m:])):.2f} dBFS. '
            f'The quietest 20 ms block measures {db(rms_min(x)):.2f} dBFS. '
            'Both ends carry running machinery for the editor.','',
            '### Key travel and register timing','',
            'The key numbers mark the bottom of the stroke. Both peaks cover the first 30 ms from that frame. '
            'The reference RMS covers the preceding 150 ms in stereo.','',
            '| Action | Local | G | Start sample (zero-based) | Stereo peak | Mono peak | Prior RMS |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for name,frame,_ in KEYS + [('01202',353,0)]:
        start = samples(g(frame))
        shot = 4 if frame<335 else 5
        local = frame-EDGES[shot-1]//2000
        window = x[start:start+samples(.030)]
        p = db(peak(window))
        mono = db(peak(window.mean(axis=1)))
        r = db(rms(x[start-samples(.15):start]))
        out.append(f'| {name} | S{shot} f{local} | {frame} | {start:,} | {p:.2f} | {mono:.2f} | {r:.2f} |')
    # A sync check independent of the cue list, using the actual printed sound.
    out += ['', 'The following check ranks whole picture frames by peak level in the saved PCM.','',
            '| Mix | Five highest frames in S4, in time order | Highest frame in S5 |',
            '|---|---|---|']
    for name,signal in [('Stereo',x),('Mono',x.mean(axis=1,keepdims=True))]:
        frames = np.maximum.reduceat(np.abs(signal).max(axis=1),np.arange(0,N,2000))
        strikes = np.sort(np.argsort(frames[211:334])[-5:])+212
        row = ', '.join(f'G{f}' for f in strikes)
        out.append(f'| {name} | {row} | G{335+frames[334:].argmax()} |')
    note = HERE/'SOUNDNOTES.md'
    top = note.read_text().split(heading)[0] if note.exists() else '# Eagle · G'
    note.write_text(top.rstrip()+'\n\n'+'\n'.join(out)+'\n')


def rms_min(x):
    m = samples(.020)
    return np.sqrt(np.mean(x[:len(x)//m*m].reshape(-1,2*m)**2,axis=1).min())


def main():
    stage = Stage()
    life_support(stage)
    vibration = descent(stage)
    control(stage)
    restraint(stage)
    suit(stage)
    keyboard(stage)
    display(stage,vibration)
    transports(stage)
    film_camera(stage)
    data, gain = write_wave(stage.mix)
    qc(data, gain, stage.readings)


if __name__ == '__main__':
    main()
