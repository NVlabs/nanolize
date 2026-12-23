"""Through the sound barrier, scene D.  Run with Blender's standalone Python.

All synthesis is in float64, then a single gain and TPDF dither to signed PCM.
No source audio, Blender import, score, or render-time dependencies.
"""
from pathlib import Path
import math
import wave

import numpy as np


HERE = Path(__file__).resolve().parent
RATE = 48000
SPF = RATE // 24
FRAMES = (71, 70, 70, 70, 70)
EDGES = np.cumsum((0,) + FRAMES) * SPF
SIZE = int(EDGES[-1])
HALF = int(0.025 * RATE)            # centred 50 ms overlaps
PRE = RATE                          # full handles for filters, air and returns
FIRST = (20., 31.1-35/24, 66.3-35/24, 90.-35/24, 107.125)
C = 343.
BEARING = math.radians(72.058)
DOWN = np.array([math.sin(BEARING), math.cos(BEARING), 0.])
SEA = -26.12
DECK_Z = 2.8
LANCE = 390.                       # early visible length, approximate contact scale
MOUTHS = (-54.5, 82.5)             # shared.PAD_MOUTHS, metres north of deflector
# Recover the world ENU sites from contracts.json camera zones + the shared
# flight positions. The last lens moves downrange at about 212 m/s.
SITES = np.array([(1460., -2900., SEA+11.), (450., -4400., SEA+9.),
                  (3000., -9450., SEA+14.), (5580., -19200., SEA+17.),
                  (12000., -11500., SEA+12000.)])
# The relevant knots from shared.RISE and shared.TRACK, frozen here because
# bpy isn't available to the standalone audio process. Z is relative to pad.
HEIGHT = ((4.,13.6,7.8), (5.,22.6,10.2), (6.,34.,12.6), (8.,64.,17.6),
          (10.,104.,22.7), (10.8,124.10,24.94), (11.,129.,25.5),
          (12.,155.,28.2), (14.,218.,34.1), (30.,1250.+SEA,89.82),
          (60.,6150.+SEA,248.25), (66.3,7800.+SEA,277.9),
          (83.,13600.+SEA,389.), (90.,16970.+SEA,445.96),
          (120.,33120.+SEA,660.12))
RUN = ((14.,.01,.03), (30.,32.,5.65), (60.,1295.,98.29), (66.3,2029.,135.),
       (83.,5471.,297.6), (90.,7940.,404.38), (120.,28120.,997.33))

# Nominal RMS relative to the strongest voice. These are faders, independent
# of the short term dynamics within each take. None means outside this view.
FADERS = {
    'F-1 pressure':   (  0., -3.9, -9.8,-15.5,-22.5),
    # S2 still has a hard ground return. Give the direct rim and wash
    # their own fall in level across the extra 1.2 km to the second mount.
    'Jet wash':       ( -1.8, -5.3,-11.8,-18.4,-27.5),
    'Crackle':        ( -5.8,-11.5,-18.5,-28.0,-38.5),
    'Cape return':    ( -5.3,-8.5,-16.6,-21.8,-33.5),
    'Port wind':      (-19.5,-19.,-16.8,-15.2,-16.0),
    'Tracking drive': (-27.5,-31.,-25.5,-28.5, None),
    'Atlantic':       (-24.0,-32.,-24.8,-24.5, None),
    'EC-135':         ( None,None, None, None,-16.5),
    'Air bed':        (-24.0,-27.,-32.8,-37.2,-38.8),
}


def rms(x):
    return np.sqrt(np.mean(x*x))


def unit(x):
    return x / (rms(x) + 1e-20)


def gain(db):
    return 10.**(db/20.)


def smooth(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3.-2.*x)


def hermite(table, t):
    times, vals, slopes = np.array(table).T
    i = np.searchsorted(times, t).clip(1, len(times)-1) - 1
    h = times[i+1]-times[i]
    u = np.clip((t-times[i])/h, 0., 1.)
    return (vals[i] + (vals[i+1]-vals[i])*smooth(u)
            + h*u*(1.-u)*((1.-u)*slopes[i] - u*slopes[i+1]))


def position(t, depth):
    """Depth measured aft from the lips. The early column impinges on the pad."""
    tilt = np.deg2rad(np.interp(t, (13.2,30.,60.,90.,120.),
                                (0.,3.6,21.6,42.2,56.5)))
    along = hermite(RUN, t) - depth*np.sin(tilt)
    xyz = along[:,None]*DOWN
    xyz[:,2] = np.maximum(-11.52, hermite(HEIGHT,t)-depth*np.cos(tilt))
    return xyz


def propagation(shot, local, depth, bounce=False):
    """Solve t_heard = t_emitted + range(t_emitted, t_heard)/c.

    The acoustic image trails the lens. Sampling on this clock also supplies
    the continuous Doppler change, including motion of the airborne receiver.
    """
    now = FIRST[shot] + local
    mic = np.tile(SITES[shot], (len(now), 1))
    if shot == 4:
        mic += (212.*local)[:,None]*DOWN
    sight = position(now, 0.)-mic
    if bounce:
        mic[:,2] = 2.*SEA-mic[:,2]
    lo, hi = np.zeros_like(now), now.copy()
    for _ in range(32):
        t = (lo+hi)*.5
        dist = np.linalg.norm(position(t, depth)-mic, axis=1)
        early = t+dist/C < now
        lo, hi = np.where(early, t, lo), np.where(early, hi, t)
    ray = position(t, depth)-mic
    sine = ((sight[:,1]*ray[:,0] - sight[:,0]*ray[:,1]) /
            (np.linalg.norm(sight[:,:2], axis=1)*dist))
    return t, dist, sine


class Field:
    """One unlooped time span. Filters work on padded material at either end."""
    def __init__(self, n, seed):
        self.rng = np.random.default_rng(seed)
        self.n = n
        self.t = np.arange(n)/RATE
        self.f = np.fft.rfftfreq(n, 1./RATE)

    def filter(self, x, low, high, slope=1.6):
        # Smooth stop bands. No FFT brick walls or persistent ringing.
        f = self.f
        shape = (f*f/np.sqrt(f**4+low**4)) / np.sqrt(1.+(f/high)**(2.*slope))
        return np.fft.irfft(np.fft.rfft(x)*shape, n=self.n)

    def noise(self, low, high, slope=1.6):
        return unit(self.filter(self.rng.standard_normal(self.n), low, high, slope))

    def respond(self, x, modes):
        """Damped structural modes excited by the sound of the moving air."""
        s = 1j*self.f
        response = sum(level*(s*band)/(s*s + s*band + freq*freq)
                       for freq, band, level in modes)
        return unit(np.fft.irfft(np.fft.rfft(x)*response, n=self.n))

    def wander(self, rate):
        # Jitter both time and amplitude, with smooth joins between extrema.
        k = int(2.*rate*self.n/RATE)+10
        knots = np.cumsum(self.rng.uniform(.52,1.52,k))/rate - 2./rate
        a = self.rng.uniform(-1.,1.,k)
        pos = np.interp(self.t, knots, np.arange(k))
        j = pos.astype(int).clip(0,k-2)
        return a[j] + (a[j+1]-a[j])*smooth(pos-j)

    def swell(self, slow, fast):
        return gain(slow*self.wander(1.85) + fast*self.wander(8.7))

    def scatter(self, x, start, decay, high, low=33., taps=96):
        """Irregular paths, in seconds of excess travel. Independent per ear."""
        dt = self.rng.exponential(decay,taps).clip(0.,4.*decay) + start
        ir = np.zeros(self.n)
        np.add.at(ir, np.rint(RATE*dt).astype(int),
                  self.rng.normal(size=taps)*np.exp(-.32*dt/decay))
        wet = np.fft.irfft(np.fft.rfft(ir)*np.fft.rfft(x), n=self.n)
        return unit(self.filter(wet, low, high, 1.65))

    def reflection_pair(self, x, start, decay, high, low, taps=96):
        # Long wavelengths at this small receiver share nearly the same
        # reflected pressure. The irregular short paths can spread above it.
        left, right = (self.scatter(x, start, decay, high, low, taps) for _ in range(2))
        side = 1. - .80/(1. + (self.f/134.)**6)
        # For independent reflections, squared gains sum to two at each
        # frequency. Keeping the low end together doesn't discard its power.
        mid = np.sqrt(2. - side**2)
        m = np.fft.irfft(np.fft.rfft(.5*(left+right))*mid, n=self.n)
        s = np.fft.irfft(np.fft.rfft(.5*(left-right))*side, n=self.n)
        return m+s, m-s

    def image(self, x, side, width, top, bias=.37, low=46.):
        """Direct wave with interaural delay and level, plus short path spread."""
        mono = unit(x)
        # At long wavelengths preserve the arrival direction. At short ones
        # use level and diffuse paths. A pure interchannel delay would hollow
        # out the upper midrange on mono playback of the wind at the port.
        lo, hi = np.min(side), np.max(side)
        spec = np.fft.rfft(mono)

        def shift(ear, bearing):
            phase = (2.*np.pi*.00031*bearing)*self.f
            phase /= 1. + .68*phase**2
            return np.fft.irfft(spec*np.exp(1j*ear*phase), n=self.n)

        stereo = []
        clouds = self.reflection_pair(mono,.004,.022,top,low)
        for ear, cloud in zip((-1., 1.), clouds):
            direct = shift(ear, lo)
            if hi > lo:
                blend = (side-lo)/(hi-lo)
                direct += blend*(shift(ear, hi)-direct)
            stereo.append(unit(direct+width*cloud)*np.sqrt(1.+ear*bias*side))
        return np.column_stack(stereo)


def wave_front(field, x, advance):
    """Positive pressure outruns low pressure. Catching crests steepen.

    Use a one-way time displacement in samples. The column's acoustic
    bandwidth is limited separately after the front has formed.
    """
    a = np.arange(field.n, dtype=float)
    # Keep interpolation times strictly increasing even inside a piled-up
    # front. Air attenuation smooths the fronts before the final mix.
    eps = 1.e-9
    tx = np.maximum.accumulate((1.-eps)*a - advance*np.tanh(.63*unit(x))) + eps*a
    return np.interp(a, tx, x)


def thrust(field, buffeting):
    # Five overlapping, wandering pressure bands. No pitched rocket drone.
    body = np.zeros(field.n)
    for i in range(5):
        f = field.rng.uniform(78.,139.)
        bell = field.noise(23.+i*3.2, f, 2.1)
        body += bell*field.swell(2.2,2.8)
    core = unit(body) + .46*field.noise(22.,58.,2.5)
    steep = wave_front(field, core, 64.)
    return buffeting * (steep + .094*(steep*steep-np.mean(steep*steep)))


def shear(field, buffeting):
    # Convection in the jet couples the low, coarse shreds to a much
    # finer, intermittent spray that rides on their leading edges.
    roll = field.noise(83.,345.,1.4)*field.swell(2.,3.)
    rip = wave_front(field, roll, 23.)
    fine = field.noise(260.,1060.,1.55)
    fine *= (.65+.24*np.clip(rip, -.9, 2.7))*gain(3.1*field.wander(24.))
    return (rip+.62*fine)*buffeting


def crackle(field, buffeting):
    """Aperiodic packets of bipolar compression fronts, with a sharp rise.

    Random short wave trains overlap. Each response is a fast positive
    pressure followed by a broader rarefaction with equal area.
    """
    r = field.rng
    t = -.2
    n = field.n
    out = np.zeros(n)
    while t < n/RATE:
        t += r.uniform(.023,.092)
        span = r.uniform(.017,.125)
        weight = gain(r.uniform(-3.,3.))
        for sec in t + r.random(r.integers(6,18))**1.48 * span:
            a = round(sec*RATE)
            tau = r.uniform(.00078,.00345)
            k = int(9.*tau*RATE)
            if a < 0 or a+k > n:
                continue
            u = np.arange(k)/(tau*RATE)
            amp = weight*gain(r.uniform(-3.,3.))
            out[a:a+k] += amp*(1.-u)*np.exp(-u)
    # Weaker, denser shocklets between larger packets.
    bed = wave_front(field, field.noise(170.,850.,2.), 17.)
    return (unit(out)+.37*unit(bed))*buffeting


def pad_return(shot, rec, src, time, gap, pressure, wash, fronts, common):
    """The parts of the turbulent column still striking the pad.

    Convection to the deck, sound down the two arms of the trench, then
    a separate air path to the tracking site. The effective convection
    speed and the contact range are estimates. Both paths are excited by
    the same incident flow, with independent turbulence at each mouth.
    """
    margin = gap-LANCE
    contact = 1.-smooth((margin+38.)/86.)
    roll = gain(4.7*np.exp(-((margin+20.)/26.)**2))
    hit = time + gap/1250.
    now = FIRST[shot]+rec.t-PRE/RATE
    incoming = .61*unit(pressure) + .75*unit(wash) + .28*unit(fronts)
    pad = Field(rec.n, 3900+shot)
    result = np.zeros((rec.n, 2))
    for y, strength in zip(MOUTHS, (1., .65)):
        path = abs(y)+np.linalg.norm(SITES[shot] - [0.,y,-17.])
        flow = src.noise(23.,84.,2.25) + .58*src.noise(82.,275.,1.8)
        turnover = wave_front(src, flow*src.swell(3.,2.2), 86.)
        impact = contact*roll*(incoming + 1.25*common*turnover)
        dry = np.interp(now,hit+path/C,impact)
        dry = pad.filter(dry,26.,(365.,273.)[shot],2.1)
        result += strength*pad.image(dry, .01*np.sign(y), .85, 215., low=35.)
    return unit(result)


def launch(shot, rec):
    """Separate the sound paths of lips, mixing region, front and reflection."""
    # 200 Hz control points are plenty for smooth trajectory interpolation.
    ctl = np.linspace(0., rec.n/RATE, 1001)
    paths = [propagation(shot, ctl-PRE/RATE, z) for z in (0.,150.,70.)]
    start = min(path[0][0] for path in paths)-.7
    src = Field(384000, 11069+shot)
    assert max(path[0][-1] for path in paths) < start + src.n/RATE - .3
    time = src.t+start
    common = src.swell(2.45, 1.55)*gain(1.25*src.wander(29.5))
    p = thrust(src, common)
    w = shear(src, common*src.swell(1.5,1.7))
    hotter = 1.+.18*np.tanh(unit(p))
    f = crackle(src, common*src.swell(1.2,2.4)*hotter)
    if shot < 2:
        gap = hermite(HEIGHT,time)-DECK_Z
        deck = pad_return(shot,rec,src,time,gap,p,w,f,common)
        # As the lower plume clears the hard surface, lose the reflected
        # wash and harder rim. The pressure at the lips stays under power.
        surface = 1.-smooth((gap-LANCE+12.)/80.)
        w *= gain(4.6*surface)
        f *= gain(3.2*surface)
    low_air = (233.,206.,145.,114.,90.)[shot]
    mid_air = (1120.,874.,560.,346.,226.)[shot]
    edge_air = (3050.,2110.,1030.,535.,338.)[shot]

    def arrive(x, path, bottom, top, steeper=False):
        emit, distance, bearing = path
        signal = np.interp(np.interp(rec.t, ctl, emit), time, x)
        # Slightly different distances change both pressure and brightness.
        signal *= distance[0]/np.interp(rec.t,ctl,distance)
        if steeper:
            # Causal poles preserve fast attack / slow release asymmetry.
            poles = (1.+1j*rec.f/(1.91*top))**-3
            signal = np.fft.irfft(np.fft.rfft(signal)*poles, n=rec.n)
        return (unit(rec.filter(signal,bottom,top,1.65)),
                np.interp(rec.t, ctl, bearing))

    p, bp = arrive(p,paths[0],24.,low_air)
    w, bw = arrive(w,paths[1],89.,mid_air)
    f, bf = arrive(f,paths[2],(283.,254.,204.,161.,139.)[shot],edge_air,True)
    # The more distant receivers take in a larger fraction of diffuse air.
    spread = (1.,1.27,1.31,1.38,1.18)[shot]
    direct = {
        'F-1 pressure': rec.image(p,bp,.285*spread,160.,.34,68.),
        'Jet wash': rec.image(w,bw,.73*spread,mid_air,.52,130.),
        'Crackle': rec.image(f,bf,.51*spread,edge_air*.68,.58,235.),
    }
    if shot == 4:
        # The reflected field at altitude comes from much earlier in flight.
        path = propagation(shot, ctl-PRE/RATE, 0., bounce=True)
        start = path[0][0]-.75
        time = src.t+start
        ground, _ = arrive(thrust(src,src.swell(2.,2.)), path, 27.,105.)
    else:
        ground = p + (.75 if shot < 2 else .48)*w + .25*f
    ground_top = (435.,334.,203.,155.,91.)[shot]
    # Additional left/right spread from the flats beyond the direct paths.
    width = (.13,.12,.16,.0,.22)[shot]
    ret = np.column_stack(rec.reflection_pair(ground,.024,.101,ground_top,31.,326))
    shared = rec.scatter(ground,.038,.081,ground_top,31.,175)
    ret += .56*shared[:,None]
    ret = ret/np.std(ret,axis=0) * [1.+width,1.-width]
    if shot < 2:
        ret += 1.85*deck
    if shot == 1:
        # Keep pressure under the receding ground return, then trim the
        # swell at S2 frame 68. The wash and crackle retain their transients.
        t = rec.t - PRE/RATE
        support = np.exp(-((t-2.37)/.32)**2)
        dip = np.exp(-((t-2.817)/.078)**2)
        direct['F-1 pressure'] *= gain(1.75*support-6.1*dip)[:,None]
    direct['Cape return'] = ret
    return direct


def port_wind(shot, rec):
    # Soft low eddies, a variable air column around the rim and a much
    # brighter edge on stronger gusts. The last port is in fast slipstream.
    flying = shot == 4
    side = (.32,.33,.38,-.22,.21)[shot]
    a = rec.swell(2.25,.83)
    if not flying:
        # Broader gusts across S3 entry and exit, keep the shoulder quiet.
        if shot == 2:
            a *= gain(-2.2*np.exp(-((rec.t-PRE/RATE-35/24)/.57)**2))
        broad = rec.noise(64.,186.,2.3)
        rim = rec.noise(185.,695.,1.78)
        spray = rec.noise(710.,2540.,1.65)*gain(2.7*rec.wander(5.3))
        x = .77*broad + a*rim + .35*a*a*spray
    else:
        broad = rec.noise(91.,308.,2.4)
        rim = rec.noise(233.,793.,2.1)
        spray = rec.noise(600.,1520.,2.35)
        # Air reaches the lip in uneven patches. Faster eddies brighten
        # the edge first, then drive the lower, damped port vibration.
        flow = Field(rec.n, 13569)
        gust = gain(3.3*flow.wander(1.55) + 1.35*flow.wander(5.5))
        edge = gust*a*gain(1.8*flow.wander(14.))
        glass = np.interp(rec.t-.018, rec.t, edge)
        port = rec.respond(glass*(broad+rim+.36*spray), (
            (149.,21.,.88), (268.,26.,1.), (427.,42.,.98), (965.,104.,.71)))
        x = .55*broad + .51*gust*rim + .39*edge*spray + .73*port
        a = np.sqrt(gust)
    return rec.image(a*x, side, .93, 3600., .88, 103.)


def surf(shot, rec):
    # Separate arrivals along a strip of beach. Smoothed undertow behind
    # the earlier, brighter curl. No discrete drop sounds at this distance.
    x = np.zeros(rec.n)
    t = -4.
    while t < rec.n/RATE:
        t += rec.rng.uniform(1.05,2.8)
        level = gain(rec.rng.uniform(-3.,3.))
        age = rec.t - t
        x += level*smooth(age/.62)*np.exp(-age*.76)
    backwash = np.interp(rec.t-.57,rec.t,x)
    high = (1980.,1000.,1550.,1430.)[shot]
    breaking = rec.noise(340.,high,1.94)*x*rec.swell(.75,1.45)
    roll = rec.noise(98.,430.,2.)*(.26+backwash)
    return rec.image(roll+.88*breaking, .72, .72, high, .95, 180.)


def drive(shot, rec):
    # Small loads on the tracking bearings. Corrections have soft attacks,
    # a slower release and very little weight beside the pressure wave.
    moves = (((13,.19), (47,.24)), ((9,.41),(32,.21)),
             ((9,.29), (59,.24)), ((18,.25), (45,.41)))[shot]
    load = np.zeros(rec.n)
    for frame, dt in moves:
        offset = (rec.t-PRE/RATE-(frame-1)/24)/dt
        load += gain(rec.rng.uniform(-2.9,2.9))*np.exp(-np.where(
            offset<0., (offset*1.5)**2, (.86*offset)**2))
    rpm = 62.+6.5*load+1.2*rec.wander(3.1)+.7*rec.wander(11.4)
    phase = 2.*np.pi*np.cumsum(rpm)/RATE
    strain = .32*np.sin(phase*2.)+.17*np.sin(phase*3.+.18)
    bearing = rec.noise(105.,423.,2.6) + rec.noise(560.,1850.,2.12)*.6
    felt = rec.respond(bearing, ((181.,36.,.83),(518.,60.,.7),(1170.,128.,.78)))
    x = (.25+load)*rec.swell(.75,1.5)*(strain+.51*felt+.39*bearing)
    return rec.image(x, (-.61,-.49,-.55,.54)[shot], .29, 1680., .91)


def aircraft(rec):
    # Slightly unequal spool speeds conduct through the airframe. Modest
    # tonal content, wide vibration bands, no upshift as the rocket moves.
    out = np.zeros((rec.n,2))
    for side, hz in zip((-.34,-.11,.39,.63), (89.7,91.4,90.8,89.3)):
        rpm = hz+.73*rec.wander(1.6)+.36*rec.wander(5.8)
        phase = np.cumsum(rpm)*2.*np.pi/RATE+rec.rng.uniform(0.,2.*np.pi)
        x = .51*np.sin(phase) + .31*np.sin(2.*phase+.5)
        x += .165*np.sin(3.*phase+.72) + .092*np.sin(4.*phase+.26)
        rumble = .72*rec.noise(48.,124.,2.75) + .34*rec.noise(200.,504.,2.25)
        # The wing feeds a narrower vibration into the camera mount.
        # Four unequal drives beat through this same small set of modes.
        frame = rec.respond(.45*x+rumble, ((83.,14.,.85), (174.,19.,.75),
                                            (316.,23.,.61), (463.,38.,.48)))
        x = .94*rumble + .9*x + .32*frame
        shape = rec.swell(1.9,1.1)
        out += rec.image(x*shape,side,.28,760.,.9)
    return out


def open_air():
    # A single uninterrupted low air current shared by the five mixes.
    air = Field(SIZE+2*PRE, 19690716)
    broad = air.noise(77.,610.,1.28)
    a = air.swell(1.7,.57)
    return np.column_stack([
        a*(.54*broad+.78*air.noise(124.,1390.,1.29)+
           .21*air.noise(910.,4400.,1.58)) for _ in range(2)])


def mix():
    tracks = {key: np.zeros((SIZE,2)) for key in FADERS}
    bed = open_air()
    u = smooth((np.arange(2*HALF)+.5)/(2*HALF))
    fade = np.sin(.5*np.pi*u)
    for i, (a,b) in enumerate(zip(EDGES,EDGES[1:])):
        print('Synthesizing S'+str(i+1), flush=True)
        rec = Field(5*RATE, 50600+i)
        sources = launch(i,rec)
        sources['Port wind'] = port_wind(i,rec)
        sources['Air bed'] = bed[a:a+rec.n]
        if i == 4:
            sources['EC-135'] = aircraft(rec)
        else:
            sources['Tracking drive'] = drive(i,rec)
            sources['Atlantic'] = surf(i,rec)
        left, right = max(0,a-HALF), min(SIZE,b+HALF)
        envelope = np.ones(right-left)
        if a > 0:
            envelope[:2*HALF] = fade
        if b < SIZE:
            envelope[-2*HALF:] = fade[::-1]
        for key, x in sources.items():
            y = x[PRE+left-a:PRE+right-a]
            assert len(y) == right-left
            # The continuous bed is coherent across the cut.
            ramp = envelope**2 if key == 'Air bed' else envelope
            level = gain(FADERS[key][i])/rms(x[PRE:PRE+b-a])
            tracks[key][left:right] += y*(ramp*level)[:,None]

    master = sum(tracks.values())
    scale = gain(-4.35)/np.max(np.abs(master))
    for layer in tracks.values():
        layer *= scale
    rng = np.random.default_rng(1231)
    pcm = np.rint(32768.*master*scale + rng.random(master.shape)
                  - rng.random(master.shape)).astype('<i2')
    return tracks, pcm


def write(pcm):
    dest = HERE/'ambience.wav'
    temp = dest.with_suffix('.wav.tmp')
    with wave.open(str(temp),'wb') as w:
        w.setparams((2, 2, RATE, SIZE, 'NONE','not compressed'))
        w.writeframes(pcm.tobytes())
    with wave.open(str(temp),'rb') as w:
        assert w.getparams()[:4] == (2,2,RATE,702000)
        data = np.frombuffer(w.readframes(SIZE),dtype='<i2').reshape(-1,2)
        assert np.array_equal(data, pcm)
        x = data.astype(float)/32768.
        assert np.max(np.abs(x)) < gain(-3.)
    temp.replace(dest)
    print(dest, x.shape, 'peak',np.max(np.abs(x)), 'rms',rms(x))
    return x


def peak(x):
    return np.max(np.abs(x))


def db(x):
    return 20.*np.log10(x)


def corr(x):
    return np.corrcoef(x.T)[0,1]


def oversampled_peak(x):
    # Inspect the other three phases of a 4x windowed-sinc interpolation.
    k = np.arange(-32,33)
    p = peak(x)
    for frac in (.25,.5,.75):
        h = np.sinc(k-frac)*np.kaiser(len(k),9.)
        for y in x.T:
            p = max(p,peak(np.convolve(y,h/h.sum(),mode='same')))
    return p


def bands(x):
    # Count both halves of the real signal's FFT, including DC and Nyquist once.
    power = np.sum(abs(np.fft.rfft(x,axis=0))**2,axis=1)
    power[0] *= .5
    if len(x)%2 == 0:
        power[-1] *= .5
    i = np.arange(len(power))*RATE
    return [100.*power[k].sum()/power.sum()
            for k in (i < 200*len(x), (i >= 200*len(x)) & (i <= 2000*len(x)),
                      i > 2000*len(x))]


def audit(x, tracks):
    """Rebuild only the measurement appendix. x is decoded 16-bit audio."""
    marker = '## Reproduction and measurements'
    lines = [marker,'']
    add = lines.append

    def table(head):
        lines.extend(['','| '+' | '.join(head)+' |',
                      '|'+'---|'*len(head)])

    def row(*cells):
        add('| '+' | '.join(str(c) for c in cells)+' |')

    shots = list(zip(EDGES, EDGES[1:]))
    assert SIZE == 351*SPF == len(x) and x.shape[1] == 2
    assert all(-.2 < corr(x[a:b]) < .9 for a,b in shots)
    assert -.2 < corr(x) < .9 and np.all(np.isfinite(x))
    assert peak(x-sum(tracks.values())) <= 1.51/32768
    true = oversampled_peak(x)
    assert true < gain(-3.)
    add('From the workspace, run `python3.11 sound.py`. '
        'The script uses NumPy and the standard library, fixed seeds and no external audio. '
        'It reopens the PCM file, compares every sample and updates the measurements below.')
    add('')
    add(f'**{len(x)/RATE:.3f} seconds** at {RATE:,} Hz, stereo signed 16-bit PCM. '
        f'{len(x):,} sample frames, {len(x):,} samples per channel, {x.size:,} individual samples. '
        f'Each of the 351 picture frames occupies {SPF:,} stereo frames.')
    add('')
    summary = (f'**Peak {db(peak(x)):.2f} dBFS** ({peak(x):.6f} full scale). '
               f'**RMS {db(rms(x)):.2f} dBFS** ({rms(x):.6f}). '
               f'The 4× interpolated peak estimate is {db(true):.2f} dBTP. '
               f'Left/right correlation is {corr(x):.4f}. '
               f'The mono sum (L + R)/2 changes RMS by {db(rms(x.mean(axis=1))/rms(x)):+.2f} dB.')
    add(summary)
    add('')
    add('### What arrives at the camera')
    add('')
    add('For each sound path the script solves for the earlier emission time using the moving vehicle and the receiver position at arrival. '
        'The table uses the exits at the first and last picture frames. '
        'The crackle and jet wash have their own clocks, with effective origins 70 m and 150 m aft, limited by the deck. '
        'The aircraft return uses a separate path reflected across sea level.')
    table(['Shot','Seen at T+ (s)','Heard from T+ (s)','Travel time (s)'])
    def span(y):
        return f'{y[0]:.3f} → {y[1]:.3f}'

    for i,n in enumerate(FRAMES):
        at = np.array([0., (n-1)/24])
        seen = FIRST[i]+at
        heard, distance, _ = propagation(i,at,0.)
        row('S'+str(i+1),span(seen),span(heard),span(distance/C))
    collar = x[176*SPF:177*SPF]
    protected = x[167*SPF:191*SPF]
    origin = propagation(2,np.array([35/24]),0.)[0][0]
    add('')
    add(f'At D177 ({176/24:.6f} s, stereo frame {176*SPF:,} counting from zero), the picture shows T+66.30 and the direct sound comes from T+{origin:.2f}. '
        f'D177 measures {db(rms(collar)):.2f} dBFS RMS and {db(peak(collar)):.2f} dBFS peak. '
        f'The uncut D168–191 measures {db(rms(protected)):.2f} dBFS RMS and {db(peak(protected)):.2f} dBFS peak. '
        'No shock cue or edit occurs at the collar.')
    add('')
    add('### Levels and frequency balance')
    add('')
    add('Peaks take the greater absolute sample in either channel. RMS pools both channels. '
        'All levels use 32,768 counts as full scale. The three percentages partition the summed stereo spectral energy by frequency.')
    table(['Span','Peak dBFS','RMS dBFS','L/R correlation','<200 Hz','200 Hz–2 kHz','>2 kHz'])
    for label,y in [('Whole',x)]+[(f'S{i}',x[a:b]) for i,(a,b) in enumerate(shots,1)]:
        row(label,f'{db(peak(y)):.2f}',f'{db(rms(y)):.2f}',f'{corr(y):.4f}',
            *(f'{part:.3f}%' for part in bands(y)))
    table(['Interval (s)','Stereo frames','Peak dBFS','RMS dBFS'])
    for a in range(0,len(x),RATE):
        y = x[a:a+RATE]
        row(f'{a/RATE:g}–{(a+len(y))/RATE:g}', f'{len(y):,}',
            f'{db(peak(y)):.2f}',f'{db(rms(y)):.2f}')
    add('')
    add('### Layer RMS in dBFS')
    add('')
    add('Each row is a stereo contribution at final gain, including crossfades, before the common 16-bit dither. '
        'A dagger marks the 25 ms overlap from a neighbouring shot. An empty contribution is shown by a dash.')
    table(['Layer']+[f'S{i+1}' for i in range(len(shots))])
    for key, track in tracks.items():
        cells = []
        for i,(a,b) in enumerate(shots):
            value = rms(track[a:b])
            cells.append('—' if value == 0. else
                         f'{db(value):.2f}'+('†' if FADERS[key][i] is None else ''))
        row(key,*cells)
    margins = [db(max(rms(y[a:b]) for y in tracks.values())/rms(tracks['Air bed'][a:b]))
               for a,b in shots]
    assert min(margins)>20 and max(margins)<30
    add('')
    add(f'The continuous bed sits {min(margins):.1f}–{max(margins):.1f} dB below the strongest layer in each shot. '
        'The F-1 pressure leads the first three shots. Wind at the mount comes forward by S4, then the port and engines share the aircraft view.')
    add('')
    add('### Continuity')
    add('')
    add('Each shot change spans 50 ms (2,400 stereo frames), centred on the cut. Independent takes use an equal-power crossfade. '
        'The same underlying air runs through all five, with complementary gains. '
        'The maximum below is the largest absolute step between neighbouring samples of either channel within 100 ms on each side. '
        'The last column measures just the pair straddling the cut.')
    table(['Cut','Time (s)','Stereo frame','Max step, counts','Max step, full scale','Channel and offset','At cut, full scale'])
    for i,m in enumerate(EDGES[1:-1],1):
        n = RATE//10
        jump = np.abs(np.diff(x[m-n:m+n+1],axis=0))
        j,ch = np.unravel_index(jump.argmax(),jump.shape)
        step = jump[j,ch]
        row(f'S{i} → S{i+1}',f'{m/RATE:.6f}',f'{m:,}',round(step*32768),
            f'{step:.7f}',f'{"LR"[ch]} {(j+1-n)*1000/RATE:+.2f} ms',f'{peak(x[m]-x[m-1]):.7f}')
    window = RATE//40
    levels = db(np.sqrt(np.mean(x.reshape(-1,window,2)**2,axis=(1,2))))
    add('')
    add(f'Both ends run at programme level, ready for the scene overlaps. The first and last 100 ms measure '
        f'{db(rms(x[:n])):.2f} and {db(rms(x[-n:])):.2f} dBFS RMS. '
        f'The quietest 25 ms block measures {levels.min():.2f} dBFS RMS. '
        'Checks are numerical. This pass has no listening review.')
    notes = HERE/'SOUNDNOTES.md'
    if notes.exists():
        prefix = notes.read_text(encoding='utf-8').split(marker,1)[0].rstrip()
        temp = notes.with_suffix('.md.tmp')
        temp.write_text(prefix+'\n\n'+'\n'.join(lines)+'\n',encoding='utf-8')
        temp.replace(notes)
    print(summary)


if __name__ == '__main__':
    stems, encoded = mix()
    result = write(encoded)
    audit(result, stems)
