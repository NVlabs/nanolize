"""The trade wind, B1–280. Rebuild with Blender's stand-alone Python and numpy.

Synthetic sound only. Time in seconds, speed in m/s, bearings relative to
the camera. All source levels in the edit are relative dB before mastering.
"""
from pathlib import Path
from functools import lru_cache
import math
import wave
import zlib

import numpy as np


OUT = Path(__file__).resolve().parent
SR = 48000
FRAME = SR // 24
N = 11_667 * SR // 1000
SHOT = 70 * FRAME
CUTS = (SHOT, 2 * SHOT, 3 * SHOT)
ROLL = 2000
XFADE = 2400                   # 50 ms centered on a cut
D = SHOT + 2 * ROLL            # samples per angle with handles
LOCAL = (np.arange(D) - ROLL) / SR
M = 4 * SR                     # room for propagation and scattered returns
SOURCE = (np.arange(M) - M // 2) / SR
TAU = 2 * np.pi
ROTATE = 112 / 24
LIFT = 196 / 24
FOLD = 224 / 24
VROT = 170 * 1852 / 3600 - 10 * math.cos(math.radians(9))
ACCEL = (190 - 170) * 1852 / 3600 / (LIFT - ROTATE)
TRUCK_MIC = (3.64, 8.42, 1.12)   # aft of the mains, starboard, up
AXLE_SPACING = 1.615
HANDOFF = 103.0                # shared mechanical motif
OUTER, INNER, PORT = 'Outer starboard', 'Inner starboard', 'Port pair'
SPOOL, ROAD, TRUCK = 'Spools and intake', 'Loaded mains', 'Truck and strut'
FLOW, VERGE, WIND, SEA = 'Slipstream', 'Sleeve and verge', 'Trade wind', 'Atlantic'
LAYERS = (OUTER, INNER, PORT, SPOOL, ROAD, TRUCK, FLOW, VERGE, WIND, SEA)


def seed(tag):
    # Independent sequences let one element be retimed without changing the rest.
    return np.random.default_rng(zlib.crc32(('Gando 376 / '+tag).encode()))


def gain(x):
    return np.power(10., x / 20.)


def rms(x):
    return np.sqrt(np.mean(x*x))


def unit(x):
    return x / max(rms(x), 1.e-14)


def smooth(x):
    a = np.clip(x, 0., 1.)
    return a*a*(3.-2.*a)


def rise(t, a, b):
    return smooth((t-a)/(b-a))


def swell(t, center, attack, fall=None):
    return np.exp(-.5*((t-center)/np.where(t<center, attack, fall or attack))**2)


def curve(t, *points):
    # Interpolate envelope knots without steps in slope at either end.
    x, y = np.reshape(points, (-1, 2)).T
    k = np.searchsorted(x, t).clip(1, len(x)-1)
    return y[k-1] + (y[k]-y[k-1])*rise(t, x[k-1], x[k])


def wander(rng, rate, n=M):
    """Random modulation with a continuously varying slope and no loop."""
    k = math.ceil(rate*n/SR)+3
    a = np.arange(n)*rate/SR + rng.random()
    i = a.astype(int)
    v = rng.uniform(-1., 1., k)
    return v[i] + (v[i+1]-v[i])*smooth(a-i)


def phase(hz):
    return np.cumsum(hz) * (TAU/SR)


@lru_cache(maxsize=12)
def bins(n):
    return np.fft.rfftfreq(n, 1/SR)


@lru_cache(maxsize=80)
def tint(n, shape):
    # Profile in dB per Hz, interpolated along a log-frequency axis.
    f, d = np.reshape(shape, (-1, 2)).T
    return gain(np.interp(np.log(bins(n)+.01), np.log(f), d))


def filter_audio(x, *shape):
    n = len(x)
    return np.fft.irfft(np.fft.rfft(x)*tint(n, shape), n)


def colour(rng, *shape, n=M):
    return unit(filter_audio(rng.standard_normal(n), *shape))


def diffuse(rng, n, shape, both=.44, flutter=1.):
    # A broad field retains a common pressure component on downmix.
    centre = colour(rng, *shape, n=n)
    pair = []
    for _ in range(2):
        side = colour(rng, *shape, n=n)
        side *= 1+flutter*(.18*wander(rng, 7.1, n)+.09*wander(rng, 29, n))
        pair.append(np.sqrt(both)*centre + np.sqrt(1-both)*side)
    return np.stack(pair, axis=1)


def pan_level(x, pan):
    p = np.asarray(pan)[..., None]
    return x*np.sqrt(1+p*np.array([-1., 1.]))


def speed(t):
    return VROT + ACCEL*(t-ROTATE)


def travel(t):
    return (t-ROTATE)*(VROT + .5*ACCEL*(t-ROTATE))


class Ear:
    """A tracking microphone or a panning ground position.

    For the apron and verge, solve for emission time including the headwind.
    Reading source time at that variable rate gives Doppler on the whole
    signal, including turbulent noise and short irregular pressure fronts.
    """
    def __init__(self, j, aft=12.61, across=0., height=3.6):
        self.j = j
        self.far = j in (1, 3)
        t = self.t = LOCAL+j*SHOT/SR
        self.emit = t
        if self.far:
            cam_back, cam_side, cam_z = ((215., -208., 11.7) if j==1 else
                                          (137., 267., 4.8))
            center = (j+.5)*SHOT/SR
            dt = .76
            for _ in range(6):
                self.emit = t-dt
                along = travel(self.emit)-travel(center)+cam_back-aft-9.88*dt
                lateral = across-cam_side-1.56*dt
                z = height + np.maximum(0., self.emit-LIFT)**2*1.66
                self.range = np.sqrt(lateral**2+along**2+(cam_z-z)**2)
                dt = self.range/348.
            self.axial = along/self.range
            self.bounce = (np.sqrt(self.range**2+4*cam_z*z)-self.range)/348.
        else:
            cam_back, cam_side, cam_z = (15.43, 6.38, 3.66) if j==0 else TRUCK_MIC
            self.range = math.dist((cam_back, cam_side, cam_z), (aft, across, height))
            extra = np.maximum(0., t-LIFT)**2*1.66
            self.bounce = (np.sqrt(self.range**2+4*(cam_z+extra)*(height+extra))
                           -self.range)/348.
        self.center = self.emit[D//2]
        self.read = M//2 + SR*(self.emit-self.center)

    def hear(self, x, pan, rng, scatter=.45, reflection=.28, walls=0.):
        """Direct wave, tarmac and diffuse returns. Delay and shade the far ear."""
        x = unit(x)
        soft = filter_audio(x, 100,0, 600,-.4, 1800,-2, 4300,-6, 9000,-17, 18000,-42)
        dull = filter_audio(soft, 100,0, 650,-1, 2100,-9, 8200,-34)
        grid = np.arange(len(x))
        sides = []
        for ear in (-1, 1):
            p = ear*pan
            read = self.read + (.00028*SR)*p
            direct = np.interp(read, grid, x)
            shade = .58*np.maximum(0., -p)
            direct += shade*(np.interp(read, grid, soft)-direct)
            echo = np.interp(read-SR*self.bounce, grid, soft)
            direct = (direct+reflection*echo)*np.sqrt(1+.86*p)
            scattered = np.zeros_like(direct)
            # Different patches of runway, nacelle and apron. No feedback loop.
            a = .023 if self.far else .005
            for k in range(4):
                seconds = a*((k+1)*.87+rng.uniform(-.31,.39))
                drift = (.0008 if self.far else .00012)*wander(rng, 3.6, D)
                reflected = np.interp(read-SR*(seconds+drift), grid, soft if k<2 else dull)
                scattered += reflected*(.66-.108*k)
            if walls:
                scattered += walls*np.interp(read-SR*rng.uniform(.14, .21), grid, dull)
            sides.append(direct + scatter*scattered)
        return unit(np.stack(sides, axis=1))


def shocks(rng, flow):
    """Uneven packets of steep positive pressure jumps with a longer trough.

    Each size has its own arrival process. The area of each bipolar pulse
    is zero, including the slower recovery behind it.
    """
    power = np.zeros(M)
    for rate, ms, amp in ((218., 2.3, .74), (462., 1.07, .66), (1020., .46, .34)):
        hit = np.zeros(M)
        times = rng.integers(0, M, rng.poisson(M*rate/SR))
        strength = gain(rng.uniform(-3., 3., len(times)))
        np.add.at(hit, times, strength)
        u = np.arange(int(9*ms*.001*SR))/(ms*.001*SR)
        h = np.exp(-u)*(1-u)*(1-np.exp(-u*46.))
        h -= np.exp(-u*.55)*h.sum()/np.exp(-u*.55).sum()
        power += amp*unit(np.fft.irfft(np.fft.rfft(hit)*np.fft.rfft(h, M), M))
    packets = .20 + .80*rise(flow+.60*wander(rng, 91), -.72, 1.0)
    return unit(power*packets)


def steepen(x, steps):
    """Pressure fronts catch up with the air ahead of them.

    Conservative, upwind steps of Burgers' equation in retarded time.
    Positive pressures advance, negative pressures lag, leaving very
    different shapes on the compression and expansion sides of a wave.
    """
    dt = .85/np.max(abs(x))
    for _ in range(steps):
        flux = np.minimum(x,0.)**2 + np.roll(np.maximum(x,0.)**2,-1)
        x += (.5*dt)*(flux-np.roll(flux,1))
    return x


def exhaust(j, k):
    """Four independent annuli, numbered from the starboard wingtip."""
    rng = seed('pipe %d.%d'%(j,k))
    y = (6.30, 4.90, -4.90, -6.30)[k]
    mic = Ear(j, across=y)
    low = colour(rng, 18,-74, 32,-13, 53,-2, 83,0, 136,-5, 204,-12, 460,-32, 1500,-70)
    body = colour(rng, 56,-62, 135,-9, 198,-1, 328,0, 560,-5, 950,-8,
                  1800,-15, 3200,-27, 7000,-58)
    edge = colour(rng, 300,-70, 735,-18, 1100,-5, 1800,0, 3200,-2,
                  5700,-7, 8700,-11, 13000,-23, 18000,-48)
    eddy = .17*wander(rng, 6) + .19*wander(rng, 22) + .12*wander(rng, 67)
    crack = shocks(rng, .57*low+.46*body+2.2*eddy)
    # Behind the aircraft the hot inner shear layer is directly audible.
    # From under the wing it is baffled by the length of the pod.
    rasp = (.74,.51,.21,.41)[j]
    air = (.26,.16,.10,.12)[j]
    if j==1:
        # As the apron view opens into the pipes, steep fronts reach the
        # listener over the broader side-on sound. Work in emission time.
        aspect = np.interp(SOURCE+mic.center, mic.emit, mic.axial)
        exposed = rise(aspect,.49,.725)
        rasp *= .52 + 1.32*exposed
        air *= .83 + .32*exposed
    if j==0:
        # The first pressure fronts come through as the generator disappears.
        # The second mouth has its own, later surge just inside the frame.
        t = SOURCE+mic.center
        rasp *= .57+.54*rise(t,.33,.98)
        if k==0:
            rasp *= 1+.18*swell(t,1.09,.16,.24)
        elif k==1:
            rasp *= 1+.19*swell(t,2.67,.17,.11)
    throat = (1.24,1.,1.,1.)[j]*unit(low+.105*(low**2-1))*(1+.65*eddy)
    throat += (.84,.76,.65,.68)[j]*body*(1+eddy)
    throat += crack*rasp*(1+eddy+.23*wander(rng, 51))
    x = steepen(throat,(32,42,10,42)[j])
    x += air*edge*(1+.82*eddy)
    x *= 1+.21*wander(rng, 2.8)
    if mic.far:
        x = filter_audio(x, 60,0, 750,-.4, 1800,-1.8, 3000,-4, 6000,-11, 11000,-27, 19000,-68)
    if j==0:
        # The two starboard mouths have different, short cavity returns.
        x += .22*np.roll(x, (238,268,244,260)[k]) + .13*np.roll(x, 491-13*k)
        if k==0:
            # Hear less of the on-axis treble as the adjacent mouth enters.
            angled = filter_audio(x, 1100,0, 2400,-1.5, 4400,-4, 8500,-8, 18000,-12)
            x += rise(SOURCE+mic.center,2.35,2.83)*(angled-x)
    offset = (0, -.10, -.24, -.32)[k]
    pan = ((.29,-.63,-.68,-.78)[k] + .12*rise(LOCAL,1.77,2.83),
           (.53,.48,.30,.25)[k]-.13*rise(LOCAL,.2,2.89),
           -.29+offset,
           -.41+.27*rise(LOCAL,.20,2.86)+offset*.27)[j]
    # Immediately behind the lip the direct wave dominates the tarmac.
    if j==0:
        scatter = (.35,.39,.56,.59)[k]
    elif j==1:
        scatter = .74-.22*rise(mic.axial,.43,.73)
    else:
        scatter = .58 if j==2 else .74
    stereo = mic.hear(x, pan, rng, scatter=scatter,
                      reflection=(.23,.44,.30,.39)[j], walls=(0.,.61,0.,.28)[j])
    if mic.far:
        # Increasing range, increasingly axial view into the four jets.
        stereo *= ((mic.range[D//2]/mic.range)**.76)[:,None]
    if j==1:
        # A little space to read the name between the sleeve and rotation.
        stereo *= gain(-1.65*swell(LOCAL,1.31,.34,.29))[:,None]
    return stereo


def compressor(j):
    """Slightly unequal rotating assemblies, casing buzz and intake rush."""
    mic = Ear(j, aft=2., across=3., height=3.44)
    rng = seed('shafts %d'%j)
    t = SOURCE + mic.center
    total = np.zeros(M)
    octave = .30 if j else .12+.18*rise(t,.71,1.43)
    for offset in (-.68, .23, .82, -.15):
        lp = HANDOFF+offset + 1.8*rise(t,.1,2.7) + .25*wander(rng, 2.6)
        hp = 157.8+.96*offset+.86*rise(t,.4,2.)+.53*wander(rng, 4.3)
        p = phase(lp+.39*wander(rng, 23))+rng.uniform(0, TAU)
        q = phase(hp+.50*wander(rng, 15))+rng.uniform(0, TAU)
        # A pitch shared with the preceding apron generator gets swallowed.
        teeth = (.37*np.sin(p)+octave*np.sin(2*p+.41)+.21*np.sin(3*p+.14)
                 +.20*np.sin(q)+.12*np.sin(4*q)+.066*np.sin(7*q-.3))
        whine = (.109*np.sin(18*p+.39*wander(rng, 87))
                 +.056*np.sin(21*q+.62*wander(rng, 115))
                 +.059*np.sin(9*p+.26*wander(rng, 61)))
        whine *= (1.,2.15,1.24,2.45)[j]
        total += (teeth+whine)*(.84+.22*wander(rng, 5))
    whirr = colour(rng, 120,-40, 337,-2, 570,-7, 880,-1, 1730,-12, 1880,-4,
                  2060,-11, 3350,-8, 4700,-16, 10100,-38)
    x = unit(total) + whirr*(.74+.25*wander(rng, 6.2))
    if j==0:
        # Resolve one shaft first. Keep the other three and the intake
        # behind it until the irregular pressure fronts begin to dominate.
        p = phase(HANDOFF+.31*wander(rng, 2.1)+1.5*rise(t,.34,.97))
        radial = 2.05*np.sin(p)+.40*np.sin(2*p+.32)+.32*np.sin(4*p-.6)
        x *= .46+.54*rise(t,.37,1.14)
        x += (1-rise(t,.49,1.14))*radial
    if mic.far:
        x = filter_audio(x, 100,0, 700,-1, 2000,-2.7, 3500,-7, 7500,-26, 16000,-56)
    pan = (-.13, -.24+.17*rise(LOCAL,.34,2.85), .33, -.23+.17*LOCAL)[j]
    return mic.hear(x, pan, rng, .51, .16 if j==0 else .28)


def turbulent_band(rng, hz, width):
    """Air shedding from an edge. Both quadratures have random bandwidth-limited drive."""
    phi = phase(hz)
    envelope = (width*.51,0, width,-4, 2*width,-19, 4*width,-47, 8*width,-78)
    return (colour(rng,*envelope,n=D)*np.cos(phi)
            + colour(rng,*envelope,n=D)*np.sin(phi))


def slipstream(j):
    rng = seed('airframe %d'%j)
    fat = diffuse(rng, D, (40,-66, 90,-10, 162,-2, 265,0, 530,-6,
                           1200,-15, 2400,-29, 5100,-60), .36)
    h = diffuse(rng, D, (220,-65, 520,-15, 1100,-3, 1680,-6, 2650,-3,
                         4300,-7, 6500,-13, 12000,-25, 16900,-55), .27)
    drift = wander(rng, 4.67, D)
    x = fat + h*(.86,.36,.95,.56)[j]*(1+.33*drift[:,None])
    if j==2:
        # Wind round the exposed metal is present on both sides of release.
        # Air speed drives this sound. The road uses the lower ground speed.
        v = speed(LOCAL+2*SHOT/SR)+9.88
        for diameter, width, pan in ((.032,72.,-.29),(.013,137.,.31)):
            hz = .19*v/diameter*(1+.05*wander(rng,8.,D))
            band = turbulent_band(rng,hz,width)
            x += pan_level(band[:,None],pan)*(.22+.13*drift[:,None])
    if j==3:
        # The nose and the broad wash move right. Localise the gust
        # separately as it crosses the foot of the fin, then trails left.
        x = pan_level(x,.02+.13*LOCAL)
        dt = LOCAL-(FOLD-3*SHOT/SR)
        hz = 1200.-590.*rise(dt,-.30,.58)+110.*wander(rng,6.,D)
        billow = turbulent_band(rng,hz,262.)
        ragged = .81+.24*wander(rng,18.,D)
        behind = rise(dt,-.31,.09)
        drift_pan = .11-.57*behind-.18*rise(dt,.05,.58)
        x += pan_level((billow*ragged*swell(dt,.0,.20,.235))[:,None],drift_pan)
        # The more distant stream breaks up a little later and fades
        # under the dry, nearer grass. Give it independent turbulence.
        wake = turbulent_band(rng,.74*hz,189.)
        wake *= (.36+.14*wander(rng,13.,D))*swell(dt,.32,.11,.23)
        x += pan_level(wake[:,None],-.24-.15*rise(dt,.10,.65))
        return unit(x)
    p = (.05, -.19, .10)[j]
    return pan_level(unit(x), p)


def patch(rng, y, at, duration, level, modes, noise=.20, detune=.023):
    """Damped friction-excited modes. 'at' is in the timebase of y."""
    start = round(at*SR)
    stop = min(len(y), start+round(SR*duration*6))
    if start < 0 or stop <= start:
        return
    u = np.arange(stop-start)/SR
    v = np.zeros_like(u)
    for f, weight, decay in modes:
        f *= rng.uniform(1-detune, 1+detune)
        v += weight*np.sin(TAU*f*u+rng.uniform(-.8,.8))*np.exp(-u/(duration*decay))
    v += noise*rng.standard_normal(len(u))*np.exp(-3*u/duration)
    v *= 1-np.exp(-u/(.001+.065*duration))
    y[start:stop] += v*level


def tread_path(v, axle, lane):
    """Solve |r + u*t| = c*t with air velocity u relative to the truck."""
    aft, side, z = TRUCK_MIC
    dx = (axle-.5)*AXLE_SPACING-aft
    dy = 3.84+(lane-.5)*.640-side
    r2 = dx*dx + dy*dy + (.24-z)**2
    along = v+9.88
    dot = along*dx+1.56*dy
    a = 348.**2-along**2-1.56**2
    return (np.sqrt(dot*dot+r2*a)+dot)/a, math.sqrt(r2)


def mains(j):
    """Each trailing tyre encounters the same strip 1.615 m later."""
    mic = Ear(j, aft=0., across=3.84, height=.24)
    rng = seed('tarmac %d'%j)
    t = SOURCE+mic.center
    circumference = np.pi*1.143
    rev = TAU*travel(t)/circumference
    ix = np.arange(M)
    v = speed(t)
    spacing = AXLE_SPACING
    back = ix-SR*2*spacing/(v+np.sqrt(v*v-2*spacing*ACCEL))
    axles = [np.zeros(M), np.zeros(M)]
    # As the flat spot shrinks, the path from the leading edge to
    # the trailing one shortens. Keep the tread hiss off the free hub.
    depth = .040*(1-rise(t,LIFT-.235,LIFT))
    crossing = 2*np.sqrt(depth*(1.143-depth))/v
    shared = 1/np.sqrt(1+(bins(M)/420.)**4)
    # Two tracks 640 mm apart, with transverse scars shared between them.
    scars = np.zeros(M)
    seams = []
    s = .07
    while s < M/SR:
        duration, strength = rng.uniform(.014,.036), gain(rng.uniform(-3,3))
        seams.append((s,duration,strength))
        patch(rng, scars, s, duration, strength,
              [(57,1.,1.),(117,.84,.83),(204,.52,.51),(417,.42,.29),(970,.33,.21)], .74)
        s += rng.uniform(.085,.39)
    scars = unit(filter_audio(scars, 20,-60, 44,-1, 200,0, 1600,-4, 4800,-16, 9000,-54))
    if j==2:
        # Keep sync on the nearest (rear outer) patch. Delay the other
        # three by their extra flight time. All share the final lift cue.
        near, _ = tread_path(v,1,1)
        weights = np.zeros(2)
    for lane in range(2):
        road = colour(rng, 18,-60, 35,-11, 52,-2, 75,-6, 92,0, 146,-3,
                      232,-12, 530,-36, 1100,-70)
        profile = (63,-65, 156,-5, 320,-8, 530,-4, 940,-11,
                   1550,-10, 2300,-14, 4500,-23, 8200,-47)
        grit = colour(rng, *profile)
        road *= 1+.38*wander(rng, 15)+.25*wander(rng, 46)
        texture = 1+.32*wander(rng, 6.2)+.20*wander(rng, 54)
        # Same scars, same broad patches of roughness. The centimetre-scale
        # hiss depends on which part of each tyre meets the aggregate.
        other = colour(seed('rear tread %d.%d'%(j,lane)), *profile)
        rear = np.fft.irfft(shared*np.fft.rfft(grit)+np.sqrt(1-shared**2)*np.fft.rfft(other))
        for a in range(2):
            # Unbalanced tyre and cavity motion. The 2nd and 3rd orders
            # remain audible even on a small reproducer above the fundamental.
            angle = rev*(1+rng.uniform(-.001,.001)) + rng.uniform(0,TAU)
            angle += .072*wander(rng, 9.)
            roll = (.27*np.sin(angle)+.78*np.sin(angle*2+.2)
                    +.42*np.sin(angle*3-.6)+.23*np.sin(angle*5)+.13*np.sin(angle*8))
            roll *= 1+.24*wander(rng, 3.4)+.27*wander(rng, 11.)
            pos = back if a else ix
            rasp = texture*(grit if not a else rear)
            leading = np.interp(pos, ix, rasp)
            trailing = np.interp(pos-crossing*SR, ix, rasp)
            excite = np.interp(pos, ix, road+.32*scars)
            excite += (.80*leading+.33*trailing)*(.60+.40*np.sqrt(depth/.040))
            tyre = excite*(1+.29*np.cos(angle)+.18*np.cos(2*angle+.3))+.63*roll
            if j==2:
                delay, distance = tread_path(v,a,lane)
                tyre = np.interp(ix-SR*(delay-near),ix,tyre)/distance
                weights[a] += 1/distance**2
            axles[a] += tyre
    pair = np.zeros((D,2))
    for a, x in enumerate(axles):
        if j!=2:
            x = filter_audio(x, 100,0, 400,-1, 1200,-6, 3000,-15, 8500,-50)
        p = (-.24, -.27+.35*rise(LOCAL,.36,2.83), .37-.62*a)[j]
        # hear() normalises each axle. Restore their relative distances.
        pair += mic.hear(x, p, rng, .38, .42)*(math.sqrt(weights[a]) if j==2 else 1.)
    return unit(pair), seams


def undercarriage(j, seams=()):
    rng = seed('truck %d'%j)
    mic = Ear(j, aft=0., across=3.84, height=1.02)
    t = SOURCE+mic.center
    v = speed(np.minimum(t,LIFT))*np.exp(-.033*np.maximum(t-LIFT,0.))
    wheel = phase(v/(np.pi*1.143))
    ring = colour(rng, 65,-60, 147,-9, 205,0, 380,-10, 590,-5,
                  680,-16, 934,-8, 1390,-16, 2150,-17, 4400,-36, 7000,-58)
    # One nearer hub carries through the other wheels' fluctuating beats.
    # Its rotation drives both the metal and the air through the wheel.
    hub_rng = seed('near hub %d'%j)
    buzz = np.zeros(M)
    for weight in (.45,.47,.60,1.52):
        w = wheel*rng.uniform(.996,1.004) + rng.uniform(0, TAU)
        wobble = .019*wander(hub_rng, 12)+.014*wander(hub_rng, 47)
        rotor = w + wobble + .034*np.sin(w+.39)
        hub = (.34*np.sin(6*rotor+.71)+.19*np.sin(10*rotor+.13)
               +.13*np.sin(15*rotor-.65)+.072*np.sin(31*rotor+.37*wander(rng,58)))
        buzz += hub*weight*(1+.22*wander(hub_rng, 5.7)+.17*wander(hub_rng, 19.))
    buzz *= .91+.52*rise(t,LIFT-.19,LIFT+.02)
    x = buzz + .72*ring*(1+.23*np.cos(wheel*2)+.18*wander(rng, 19))
    if j==2:
        clatter = np.zeros(M)
        modes = [(123.,1.,1.),(271,.67,.83),(561,.72,.47),(910,.51,.43),(1904,.33,.27)]
        at = rng.uniform(.21,.35)
        while at < 2 + LIFT-mic.center-.18:
            patch(rng, clatter, at, rng.uniform(.013,.029), gain(rng.uniform(-3,3)),
                  modes, .31)
            at += rng.uniform(.032,.156)
        # Excite the truck twice at each scar, once at each axle. Each
        # vibration travels through the same beam to the oleo.
        clatter *= .52
        r = seed('truck beam')
        for at, duration, strength in seams:
            time = at+mic.center-M/(2*SR)
            if time > LIFT-.17:
                continue
            v0 = speed(time)
            lag = 2*AXLE_SPACING/(v0+np.sqrt(v0*v0+2*ACCEL*AXLE_SPACING))
            for step in (0., lag):
                patch(r,clatter,at+step+r.uniform(.003,.006),.79*duration,
                      strength*r.uniform(.82,1.17),modes,.26)
        # Sliding piston and a short, damped take-up of slack. No impact
        # at the instant the rubber leaves the ground.
        for offset, amp in ((-.20,.86),(-.125,1.22),(.068,1.48),(.094,.72)):
            patch(rng, clatter, LIFT+offset-mic.center+2, .032, amp, modes)
        x += .47*unit(filter_audio(clatter, 60,-24, 150,0, 2000,0, 5400,-15, 9000,-62))
        seal = colour(rng, 100,-70, 480,-8, 694,0, 974,-11, 1825,-2,
                      2850,-9, 5200,-25, 8900,-62)
        x += 1.24*seal*swell(t, LIFT-.054,.155,.064)
    return mic.hear(x, (.07 if j==2 else .19), rng, .39, .25)


def verge(j):
    rng = seed('grass %d'%j)
    x = np.zeros((D,2))
    if j==1:
        # Brief, bunched cloth flutter as the camera pans past the sleeve.
        cloth = np.zeros(D)
        a = .46
        while a < 2.7:
            patch(rng, cloth, a, rng.uniform(.012,.027), gain(rng.uniform(-3,3)),
                  [(86,1.,1.),(164,.72,.94),(295,.58,.7),(526,.48,.37)], 2.4, .24)
            a += rng.uniform(.051,.148)
        cloth = filter_audio(cloth, 40,-46, 144,-4, 392,0, 1400,-6, 2500,-12, 4400,-33, 8500,-62)
        wind = diffuse(rng, D, (40,-58, 115,0, 198,-3, 460,-9, 970,-13, 2100,-19, 3900,-35), .29)
        x = wind + .56*unit(cloth)[:,None]
        x = pan_level(x, -.55+1.10*rise(LOCAL,.51,1.94))
    if j==3:
        # Gusts at different distances in dry scrub. Short stalks scrape
        # against one another in little trains within the longer wash.
        for p, delay in ((-.58,.0), (.55,.34)):
            rustle = diffuse(rng, D, (83,-56, 260,-3, 560,-1, 1500,-6, 2900,-9,
                                    4700,-11, 6900,-16, 11800,-36, 17100,-70), .38)
            blades = np.zeros(D)
            a = .006
            while a < 2.99:
                patch(rng, blades, a, rng.uniform(.004,.021), gain(rng.uniform(-3,3)),
                      [(540,.36,.8),(1540,.63,.65),(3720,.31,.48)], 1.9,.42)
                a += rng.exponential(.011)
            blades = filter_audio(blades, 150,-66, 600,-3, 2400,0, 6500,-6, 12200,-29, 19000,-76)
            rustle += .26*unit(blades)[:,None]
            envelope = .28+.92*swell(LOCAL,.90+delay,.31,.53)+.36*swell(LOCAL,2.12+delay,.25)
            x += pan_level(rustle,p)*envelope[:,None]
    return unit(x)


def weather(tracks):
    # Two unbroken stems, even through the cut into the wheel close-up.
    rng = seed('030 degrees')
    n = 4*D
    t = np.arange(n)/SR
    gust = (.16*wander(rng, 2.18,n)+.17*wander(rng, 4.6,n)
            +.47*swell(t,4.01,.53,.32)+.68*swell(t,10.46,.65,1.1))
    wind = diffuse(rng, n, (22,-61, 45,-8, 85,0, 158,-5, 353,-11,
                           715,-12, 1460,-18, 2540,-22, 4800,-32, 9600,-60), .30)
    rush = diffuse(rng, n, (95,-66, 305,-11, 555,0, 1080,-4, 2560,-8,
                           4310,-13, 7100,-24, 13000,-61), .18)
    swell1 = colour(rng, 35,-54, 103,-2, 162,-3, 425,-10,
                    785,-13, 1300,-22, 2900,-50, n=n)
    sea = diffuse(rng, n, (68,-60, 193,-4, 480,-6, 940,-10, 1820,-14,
                          3600,-25, 5900,-51), .24)
    sea += .55*swell1[:,None]
    air = wind*(1+.65*gust[:,None]) + rush*(.42+.66*gust[:,None])
    air_pan = np.full(n,.10)
    coast_pan = np.full(n,.49)
    wg = np.full(n,-27.5)
    sg = np.full(n,-37.)
    for cut, w, s, a, c in zip(CUTS, (-33.,-27.5,-40.5),(-39.,-37.,-40.5),
                               (-.21,.08,.23),(.04,.30,-.39)):
        fade = rise(t, (cut-.5*XFADE)/SR, (cut+.5*XFADE)/SR)
        air_pan += (a-air_pan)*fade
        coast_pan += (c-coast_pan)*fade
        wg += (w-wg)*fade
        sg += (s-sg)*fade
    sea *= (.72+.51*swell(t,1.9,.86,1.8)+.38*swell(t,6.37,.81,1.42)
            +.26*swell(t,10.88,.47,1.15))[:,None]
    local_air = pan_level(unit(air), air_pan)
    tracks[WIND][:] = (local_air*gain(wg)[:,None])[:N]
    tracks[SEA][:] = (pan_level(unit(sea), coast_pan)*gain(sg)[:,None])[:N]
    # A gust farther upwind reaches the verge later. Its slow envelope
    # survives that journey, the small eddies at the grass are local.
    z = XFADE/(2*SR)
    apron = rise(t,SHOT/SR-z,SHOT/SR+z)*(1.-rise(t,2*SHOT/SR-z,2*SHOT/SR+z))
    field = rise(t,3*SHOT/SR-z,3*SHOT/SR+z)
    behind = np.interp(t-.239,t,gust)
    near = diffuse(rng,n,(46,-62, 140,-6, 292,-5, 650,-2, 1290,-6,
                           2620,-12, 4310,-16, 6740,-25, 12700,-57),.27)
    near = pan_level(near,air_pan)
    near *= (1+.81*behind+.22*wander(rng,8.7,n))[:,None]
    tracks[VERGE][:] = (near*(gain(-27)*apron+gain(-24)*field)[:,None])[:N]


def mix():
    tracks = {name: np.zeros((N,2)) for name in LAYERS}
    weather(tracks)
    for j in range(4):
        print('S%d'%(j+1), flush=True)
        start = j*SHOT - ROLL
        i = np.arange(D)+start
        use = (i>=0)&(i<N)
        w = np.ones(D)
        if j:
            w *= np.sin(.5*np.pi*rise(i, j*SHOT-XFADE//2, j*SHOT+XFADE//2))
        if j<3:
            w *= np.cos(.5*np.pi*rise(i,(j+1)*SHOT-XFADE//2,(j+1)*SHOT+XFADE//2))
            w[i>=(j+1)*SHOT+XFADE//2] = 0.

        def place(name, stereo, *knots):
            db = curve(LOCAL,*knots)
            tracks[name][i[use]] += (stereo*(gain(db)*w)[:,None])[use]

        outer = exhaust(j,0)
        inner = exhaust(j,1)
        port = (exhaust(j,2)+exhaust(j,3))/np.sqrt(2.)
        shafts = compressor(j)
        air = slipstream(j)
        if j<3:
            road, seams = mains(j)
        if j==0:
            place(OUTER,outer, 0,-13, .36,-8, .64,-5.2, 1.19,-1.6, 1.66,-4.8,
                  2.16,-3.4, 2.39,-1.7, 2.94,-4.9)
            place(INNER,inner, 0,-18, 1.07,-14.8, 1.80,-12., 2.45,-7.2, 2.83,-3.3)
            place(PORT,port, 0,-20., 1.8,-16., 2.86,-14.)
            place(SPOOL,shafts, 0,-6., .36,-7.7, .9,-12., 1.9,-14.8, 2.85,-14.)
            place(ROAD,road, 0,-23, 1.9,-19, 2.91,-17)
            place(FLOW,air, 0,-21, .88,-16., 1.64,-14., 2.45,-17., 2.9,-16.)
        elif j==1:
            place(OUTER,outer, 0,-16., .73,-14.4, 1.62,-14., 2.38,-11.7, 2.91,-11.)
            place(INNER,inner, 0,-16.5, 1.15,-14., 1.81,-13.6, 2.51,-11.7, 2.94,-12.)
            place(PORT,port, 0,-12.2, .51,-11.8, 1.14,-10.6, 1.70,-10., 2.34,-7.8, 2.93,-7.5)
            place(SPOOL,shafts, 0,-15.9, .87,-17.2, 1.61,-18.5, 2.94,-20.6)
            place(ROAD,road, 0,-19., 1.03,-17., 1.80,-16., 2.92,-13.5)
            place(FLOW,air, 0,-24., 1.57,-22., 1.91,-18., 2.49,-17., 2.91,-17.5)
            place(VERGE,verge(j), 0,-36., .78,-23., 1.08,-20., 1.56,-23., 2.23,-33., 2.87,-38.)
        elif j==2:
            place(OUTER,outer, 0,-12., 1.13,-11., 1.67,-10.5, 2.93,-11.1)
            place(INNER,inner, 0,-13., 1.24,-10.7, 2.21,-10.5, 2.93,-10.7)
            place(PORT,port, 0,-18., 1.92,-15.6, 2.94,-15.)
            place(SPOOL,shafts, 0,-15.4, 1.13,-13.6, 2.31,-12.4, 2.90,-12.5)
            place(ROAD,road, 0,-4.2, .56,-2.5, 1.13,-2., 1.64,-1., 1.98,.1, 2.30,1.25)
            place(TRUCK,undercarriage(j,seams), 0,-16., 1.05,-13., 2.07,-11.7, 2.35,-12.1, 2.86,-12.9)
            place(FLOW,air, 0,-14., .77,-11.6, 1.67,-10., 2.29,-8.4, 2.93,-8.2)
        else:
            # First the fold of vapour, then the two wakes reaching the
            # verge. Leave time for the field air to carry the cut to ice.
            place(OUTER,outer, 0,-15., .52,-14., 1.19,-17., 2.4,-30., 2.94,-35.)
            place(INNER,inner, 0,-15.6, .54,-14.6, 1.35,-19., 2.74,-34.)
            place(PORT,port, 0,-13., .71,-12.8, 1.26,-15.6, 2.16,-26., 2.91,-33.)
            place(SPOOL,shafts, 0,-16.5, .67,-17.5, 1.3,-22., 2.89,-38.)
            place(TRUCK,undercarriage(j), 0,-30., .8,-33., 2.94,-45.)
            place(FLOW,air, 0,-21., .28,-18., FOLD-3*SHOT/SR,-13.2, 1.21,-16.7, 2.93,-23.)
            place(VERGE,verge(j), 0,-26., .70,-23., 1.15,-21.5, 1.89,-20., 2.88,-23.)
    return tracks


def printmaster(tracks):
    t = np.arange(N)/SR
    fade = rise(t,0.,.4)*(1.-rise(t,(N-1)/SR-.60,(N-1)/SR))
    # Keep the fundamental of the rolling sound without spending level on DC.
    for stem in tracks.values():
        for ch in range(2):
            pad = np.zeros(576000)
            pad[:N] = stem[:,ch]
            stem[:,ch] = filter_audio(pad, 4,-96, 13,-37, 20,-10, 29,-1.4,
                                      39,0, 8000,0, 13100,-3, 17600,-18, 21200,-70)[:N]*fade
    # Patches lose length, then contact. The wheel itself is on another stem.
    contact = (1-.26*rise(t,LIFT-.24,LIFT-.045))*(1-rise(t,LIFT-.037,LIFT))
    tracks[ROAD] *= contact[:,None]
    mixdown = sum(tracks.values())
    multiplier = gain(-3.8)/np.max(np.abs(mixdown))
    for stem in tracks.values():
        stem *= multiplier
    mixdown *= multiplier
    rng = seed('quantise')
    pcm = np.rint(32768*mixdown+rng.random(mixdown.shape)-rng.random(mixdown.shape))
    pcm[[0,-1],:] = 0
    assert pcm.shape == (N,2) and np.max(abs(pcm)) < 32768*gain(-3)
    return pcm.astype('<i2')


def save(pcm):
    dest = OUT/'ambience.wav'
    temp = dest.with_suffix('.wav.tmp')
    with wave.open(str(temp),'wb') as w:
        w.setnchannels(2)
        w.setframerate(SR)
        w.setsampwidth(2)
        w.writeframes(pcm.tobytes())
    with wave.open(str(temp),'rb') as w:
        assert w.getparams()[:4] == (2,2,SR,N) and w.getcomptype() == 'NONE'
        x = np.frombuffer(w.readframes(N),dtype='<i2').reshape(N,2)
        assert np.array_equal(pcm,x)
    temp.replace(dest)
    return x.astype(float)/32768.


def dbfs(amp):
    return 20*np.log10(max(amp, 1.e-12))


def peak(x):
    return np.max(np.abs(x))


def energy(x):
    """Band shares from the one-sided spectrum, both channels, no window."""
    f = bins(len(x))
    p = np.sum(np.abs(np.fft.rfft(x, axis=0))**2,axis=1)
    p[0] *= .5
    if len(x)%2 == 0:
        p[-1] *= .5
    return 100*np.array([p[f<200].sum(), p[(f>=200)&(f<2000)].sum(),
                         p[f>=2000].sum()])/p.sum()


def intersample(x):
    # Band-limited interpolation at 4x. Use an even, zero-extended length.
    m = 576000
    maximum = 0.
    for channel in x.T:
        spec = np.fft.rfft(channel, n=m)
        spec[-1] *= .5
        maximum = max(maximum, peak(np.fft.irfft(spec, n=4*m))*4)
    return maximum


def report(x, stems):
    """The WAV has already been re-opened and checked against its PCM."""
    path = OUT/'SOUNDNOTES.md'
    marker = '## Measurements'
    intro = path.read_text().split(marker)[0].rstrip() if path.exists() else ''
    notes = [marker,'']
    add = notes.append
    n = len(x)
    corr = np.corrcoef(x.T)[0,1]
    tp = dbfs(intersample(x))
    assert tp < -3 and -.2 < corr < .9
    mono = dbfs(rms(x.mean(axis=1)))
    add(f'`ambience.wav` runs **{n/SR:.3f} s** at {SR:,} Hz in stereo, signed 16-bit PCM. '
        f'It contains **{n:,} sample frames** ({2*n:,} individual samples). '
        'I read the PCM back for these checks. Levels are in dBFS relative to 32,768. '
        'Peak is the maximum magnitude across both channels. RMS includes both channels.')
    add('')
    add(f'The sample peak is **{dbfs(peak(x)):.2f} dBFS** and RMS is **{dbfs(rms(x)):.2f} dBFS**. '
        f'The 4× interpolated peak is {tp:.2f} dBFS. Left/right correlation is **{corr:.4f}**. '
        f'Averaging the channels gives {mono:.2f} dBFS RMS ({mono-dbfs(rms(x)):+.2f} dB).')
    add('')
    add('### One-second windows')
    add('')
    add('| Seconds | Peak | RMS | Left RMS | Right RMS |')
    add('|---|---:|---:|---:|---:|')
    for i in range(0,n,SR):
        part = x[i:i+SR]
        add(f'| {i//SR}–{(i+len(part))/SR:g} | {dbfs(peak(part)):.2f} | {dbfs(rms(part)):.2f} '
            f'| {dbfs(rms(part[:,0])):.2f} | {dbfs(rms(part[:,1])):.2f} |')
    add('')
    add('### Perspective')
    add('')
    add('Layer RMS includes panning, reflections, crossfade spill, fades and final gain before dither. '
        'A dash means below −96 dBFS. The final 16 sample frames belong to S4.')
    add('')
    add('| Layer | S1 | S2 | S3 | S4 | Whole |')
    add('|---|---:|---:|---:|---:|---:|')
    shots = [slice(a,b) for a,b in zip((0,)+CUTS,CUTS+(n,))]
    windows = shots + [slice(0,n)]
    def row(name, v):
        levels = [dbfs(rms(v[sl])) for sl in windows]
        vals = ' | '.join(f'{l:.2f}' if l>=-96 else '—' for l in levels)
        add(f'| {name} | {vals} |')
        return np.array(levels)

    levels = np.stack([row(name,v) for name,v in stems.items()])
    bed = row('Combined wind and Atlantic bed', stems[WIND]+stems[SEA])
    row('**Mix**', x)
    add('')
    gap = np.max(levels[:-2],axis=0)-bed
    add('The continuous bed is '+', '.join(f'{g:.1f}' for g in gap[:3])+
        f' and {gap[3]:.1f} dB below the strongest layer in S1 through S4 respectively, '
        f'and {gap[-1]:.1f} dB below it overall.')
    add('')
    add('### Energy and stereo image')
    add('')
    add('Each band uses the sum of squared Fourier magnitudes for the two channels. '
        'The low band ends just below 200 Hz and the upper band starts at 2 kHz.')
    add('')
    add('| Interval | Peak dBFS | Below 200 Hz | 200 Hz to 2 kHz | 2 kHz and up | L/R correlation |')
    add('|---|---:|---:|---:|---:|---:|')
    def band_row(name,v):
        low, middle, high = energy(v)
        add(f'| {name} | {dbfs(peak(v)):.2f} | {low:.2f}% | {middle:.2f}% | {high:.2f}% | '
            f'{np.corrcoef(v.T)[0,1]:.4f} |')

    for j, sl in enumerate(shots):
        band_row('S'+str(j+1), x[sl])
    band_row('**Whole**',x)
    add('')
    add('### Picture edits')
    add('')
    add('Largest absolute change between neighbours in either channel from 100 ms before '
        'to 100 ms after each cut. The last column isolates the exact pair straddling the edit. '
        'FS is a fraction of full scale.')
    add('')
    add('| Cut | Time (s) | Max (PCM steps) | Max (FS) | At (ms from cut) | Channel | Edit pair (FS) |')
    add('|---|---:|---:|---:|---:|---|---:|')
    for j, i in enumerate(CUTS):
        d = np.abs(np.diff(x[i-SR//10:i+SR//10+1], axis=0))
        off, ch = np.unravel_index(np.argmax(d),d.shape)
        when = 1000*(off+.5-SR//10)/SR
        add(f'| S{j+1} → S{j+2} | {i/SR:.6f} | {int(d.max()*32768):,} | {d.max():.6f} | '
            f'{when:+.2f} | {"LR"[ch]} | {peak(x[i]-x[i-1]):.6f} |')
    add('')
    add('### Wheel release')
    add('')
    add('The two 200 ms windows end 25 ms before B197 and begin 25 ms after it. '
        'The engine level includes all four reheats and the intake. All figures are RMS in dBFS.')
    add('')
    add('| Window | Loaded mains | Truck and strut | Engines | Slipstream | Whole mix |')
    add('|---|---:|---:|---:|---:|---:|')
    i = int(round(LIFT*SR))
    engine = sum(stems[key] for key in (OUTER,INNER,PORT,SPOOL))
    for name, sl in [('Before',slice(i-10800,i-1200)),('After',slice(i+1200,i+10800))]:
        values = [rms(a[sl]) for a in (stems[ROAD],stems[TRUCK],engine,stems[FLOW],x)]
        add('| '+name+' | '+' | '.join(f'{dbfs(v):.2f}' if v else 'Silent'
                                        for v in values)+' |')
    text = '\n'.join(notes)+'\n'
    tmp = path.with_suffix('.md.tmp')
    tmp.write_text(intro+'\n\n'+text)
    tmp.replace(path)
    print(text)


if __name__ == '__main__':
    stems = mix()
    master = save(printmaster(stems))
    report(master,stems)
