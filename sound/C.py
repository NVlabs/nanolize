"""Through the ring, 24 fps. Synthesize contact sound and print its QC sheet.

Run with the Python bundled with Blender. No sound files or DSP packages needed.
Each stem gets its own seed. The heat shield and skirt also respond to actual
peaks in the supporting structure. Frame numbers in the cue list start at one.
"""
from pathlib import Path
import json
import math
import os
import wave

import numpy as np

OUT = Path(__file__).resolve().parent
FS, FPS = 48000, 24
SPF = FS // FPS
BOUND = np.cumsum([0, 71, 70, 158, 88, 105]) * SPF
N = int(BOUND[-1])
CUTS = BOUND[1:-1] / FS
XFADE = .048
TAU = math.tau


def cue(frame):
    return round((frame - 1) * SPF) / FS


CENTER, OUTER, PULL, BREAK = map(cue, (107, 177.92, 189.2, 194))
START, BURNOUT, FULL, FREE = map(cue, (210.8, 285.2, 287.6, 423))
CLEAR, CANT = map(cue, (448.44, 475))


def amp(db):
    return 10. ** (db / 20.)


def rms(x):
    return np.sqrt(np.mean(x*x))


def ramp(t, a, b):
    r = np.clip((t-a)/(b-a), 0., 1.)
    return r*r*(3.-2.*r)


def contour(t, *pairs):
    """Pairs of time and value with a flat tangent at each handoff."""
    v = np.full_like(t, pairs[1], dtype=float)
    for i in range(2, len(pairs), 2):
        sl = slice(*np.searchsorted(t, [pairs[i-2], pairs[i]]))
        v[sl] = pairs[i-1] + (pairs[i+1]-pairs[i-1])*ramp(t[sl], pairs[i-2], pairs[i])
        v[sl.stop:] = pairs[i+1]
    return v


def noise(rng, n, shape, edge=0):
    """Random pressure through the given log-Hz / dB response, unit RMS.

    Extra support on either side keeps FFT wrap out of each take. Start from
    complex Gaussian coefficients. The zero bin and Nyquist stay empty.
    """
    size = 1 << (int(n) + min(8192, n) - 1).bit_length()
    f = np.fft.rfftfreq(size, 1/FS)
    g = amp(np.interp(np.log2(f[1:-1]), np.log2(shape[::2]), shape[1::2],
                      left=-110, right=-110))
    if edge:
        g *= f[1:-1] / np.hypot(f[1:-1], edge)
    spec = np.zeros(len(f), complex)
    spec[1:-1] = g*(rng.standard_normal(len(g))+1j*rng.standard_normal(len(g)))
    i = (size - n) // 2
    x = np.fft.irfft(spec)[i:i+n]
    return x / rms(x)


def drift(rng, t, spacing):
    """Smooth, irregular control voltage on the indicated time scale."""
    span = t[-1]-t[0]
    knots = np.cumsum(rng.uniform(.48, 1.52, int(2.2*span/spacing)+14))*spacing
    knots += t[0] - 2*spacing
    x = np.interp(t, knots, np.arange(len(knots)))
    i = x.astype(int)
    a = x-i
    v = rng.uniform(-1, 1, len(knots)+1)
    return v[i]+(v[i+1]-v[i])*a*a*(3-2*a)


class Take:
    def __init__(self, seed, first=0, last=N/FS):
        self.start = round(first*FS)
        self.end = round(last*FS)
        self.rng = np.random.default_rng(506000+seed)
        self.t = np.arange(self.start, self.end)/FS
        self.x = np.zeros((len(self.t), 2))

    def put(self, stems, key):
        a = stems[key] = np.zeros((N, 2))
        a[self.start:self.end] = self.x

    def view(self, *values):
        """Interpolate the same source across all four changes of viewpoint."""
        assert len(values) == 5
        points = []
        for i, c in enumerate(CUTS):
            points.extend([c-XFADE/2, values[i], c+XFADE/2, values[i+1]])
        return contour(self.t, *points)

    def level(self, *db):
        # Phase-coherent crossfade between the five sets of linear gains.
        return self.view(*(amp(value) for value in db))

    def mod(self, *parts):
        """Irregular dB motion, from long changes of load down to flutter."""
        x = sum(depth*drift(self.rng, self.t, period) for period, depth in parts)
        return amp(x)

    def wash(self, shape, level, pan=0., width=.5, edge=100):
        # Independent common and differential flex. Keep the lowest modes
        # well coupled. Equal-power pan follows the projection on screen.
        n = len(self.t)
        mid = noise(self.rng, n, shape)
        side = noise(self.rng, n, shape, edge)
        w = level / np.sqrt(1. + width*width)
        self.x[:, 0] += w*np.sqrt(1.-pan)*(mid+width*side)
        self.x[:, 1] += w*np.sqrt(1.+pan)*(mid-width*side)
        return mid

    def flex(self, force, modes, level, pan):
        """Response of one loaded patch to the same force as the whole wall.

        Ring each mode with a causal velocity impulse. Normalise the responses
        separately so the weights describe participation after excitation.
        Apply the contact envelope last. A detached patch cannot be heard.
        """
        n = len(force)
        length = int(8*FS*max(decay for _,_,decay in modes))
        size = 1 << (n+length-1).bit_length()
        drive = np.fft.rfft(force, size)
        t = np.arange(length)/FS
        y = np.zeros(n)
        for hz, weight, decay in modes:
            w = TAU*hz
            h = np.exp(-t/decay)*(np.cos(w*t)-np.sin(w*t)/(w*decay))
            h[0] *= .5
            z = np.fft.irfft(drive*np.fft.rfft(h,size))[:n]
            y += z*(weight/rms(z))
        y *= level/rms(y)
        self.x[:,0] += y*np.sqrt(1-pan)
        self.x[:,1] += y*np.sqrt(1+pan)

    def shaft(self, speed, weight, pan, orders, play=.40):
        """A rotating load seen through flexible mounts.

        Only the selected shaft orders come through. Phase slews continuously
        with speed, with extra short-term jitter in the higher orders.
        """
        t, r = self.t, self.rng
        speed = speed*(1+.006*drift(r,t,.21)+.027*drift(r,t,.021))
        theta = (TAU/FS)*np.cumsum(speed) + play*drift(r,t,.012)
        body = np.zeros_like(t)
        for order, strength in orders:
            body += (strength*(1+.43*drift(r,t,.037))
                     *np.sin(order*theta+r.uniform(-np.pi,np.pi)))
        body *= weight*self.mod((.45,2.3),(.056,1.8),(.012,1.3))/rms(body)
        self.x[:,0] += body*np.sqrt(1-pan)
        self.x[:,1] += body*np.sqrt(1+pan)

    def tap(self, time, peak, pan, modes, scale=1., sustain=1., attack=.0015,
            grit=.32, color=None):
        """A local impulse exciting damped, split shell modes and a dry grain.

        Modes give Hz, participation and amplitude time constant in seconds.
        Small differences in participation, phase and path to either rail
        broaden the first reflection without putting bass out of phase.
        """
        i = round(time*FS)-self.start
        if i >= len(self.t):
            return
        n = min(len(self.t)-i, int(7.5*sustain*max(m[2] for m in modes)*FS))
        if i+n <= 0:
            return
        r = self.rng
        t = np.arange(n) / FS
        out = np.zeros((n, 2))
        for hz, gain, decay in modes:
            f = hz*scale*r.uniform(.991, 1.009)
            strength = gain*r.uniform(.80, 1.2)
            weight = strength*np.exp(-t/(decay*sustain*r.uniform(.85, 1.10)))
            th = (TAU*f)*t + r.uniform(-.48, .48)
            a = r.uniform(-.48, .48)*min(1., f/175)
            p = r.uniform(-1., 1.)*min(1., f/510)
            out[:, 0] += (1+a)*weight*np.sin(th-p)
            out[:, 1] += (1-a)*weight*np.sin(th+p)
        if grit:
            d = min(n, int(FS*.068*sustain))
            lag = round(.00017*FS*pan)
            grain = noise(r, d+abs(lag), color or CONTACT)
            response = grit*np.exp(-t[:d]/(.009*sustain))*(1-ramp(t[:d], .83*t[d-1],t[d-1]))
            out[:d, 0] += grain[max(0,lag):max(0,lag)+d]*response
            out[:d, 1] += grain[max(0,-lag):max(0,-lag)+d]*response
        gate = ramp(t, 0, attack)*(1-ramp(t, .94*t[-1], t[-1]))
        out *= gate[:,None]
        # Let the deflection return to neutral with the decay of the
        # low modes. A strike should impart no lasting DC displacement.
        recovery = gate*np.exp(-t/(t[-1]*.11))
        out -= recovery[:,None]*(out.sum(axis=0)/recovery.sum())
        out *= np.sqrt([1-pan, 1+pan])
        out *= amp(peak)/max(1e-9, np.max(np.abs(out)))
        k = max(-i, 0)
        self.x[i+k:i+n] += out[k:]

    def scatter(self, a, b, mean, db, pos, modes, **kw):
        """Impacts at irregular intervals, restricted to contact windows."""
        r = self.rng
        t = a
        while True:
            t += mean*(.20+r.exponential(.8))
            if t >= b:
                break
            self.tap(t, db+r.uniform(-3, 3), r.uniform(*pos), modes,
                     scale=r.uniform(.965, 1.045), sustain=r.uniform(.76, 1.11), **kw)

    def rattle(self, drivers, a, b, pan, threshold, db, scale):
        """Loose fasteners close their clearance on high excursions.

        A 3 ms moving average of the local force finds the large deflections.
        A contact can spring back once or twice, losing energy each time.
        """
        first, last = round(a*FS), round(b*FS)
        force = sum(d[first:last] for d in drivers)
        movement = np.cumsum(force[:,0]*(1-pan)+force[:,1]*(1+pan))
        w = round(.003*FS)
        y = movement[w:]-movement[:-w]
        y /= rms(y)
        hits = np.flatnonzero((y[1:-1]>threshold) &
                              (y[:-2]<y[1:-1]) & (y[1:-1]>=y[2:]))+1
        free = a
        r = self.rng
        for k in hits:
            at = (first+w+k)/FS
            if at < free:
                continue
            gain = db+min(2.,(y[k]-threshold)*2.5)+r.uniform(-2.5,.5)
            pos = pan+r.uniform(-.14,.14)
            tuning = scale*r.uniform(.91,1.10)
            interval = r.uniform(.007,.019)
            for _ in range(r.choice([1,2,3],p=[.4,.4,.2])):
                self.tap(at,gain,pos,CLIP,scale=tuning,sustain=r.uniform(.53,.86),
                         attack=.00072,color=FINE,grit=.87)
                at += interval
                interval *= .62
                gain -= r.uniform(4.,7.)
            free = at+r.uniform(.009,.025)


# Responses of the same construction in different parts of the stack.
CONTACT = (60,-70, 170,-14, 420,-6, 760,0, 1200,-3, 2300,-11, 4700,-21, 8900,-45, 13000,-95)
DULL = (25,-70, 110,-9, 195,0, 360,-3, 540,-11, 1100,-18, 2300,-38, 4500,-84)
FINE = (180,-70, 350,-26, 780,-10, 1600,0, 3100,-4, 5500,-11, 9300,-32, 13500,-84)
GIRDER = ((43,1,.129),(72,.84,.085),(94,.45,.073),(159,.48,.045),
          (238,.29,.063),(371,.19,.026),(551,.13,.034),(890,.095,.021))
PLATE = ((105,.85,.095),(151,.6,.116),(218,1,.074),(311,.47,.056),
         (459,.64,.048),(677,.4,.042),(1038,.24,.028),(1521,.15,.025),(2397,.13,.017))
CLIP = ((321,.48,.027),(648,.8,.021),(881,1,.023),(1374,.72,.018),
        (1927,.57,.017),(2741,.51,.012),(4121,.19,.011),(5293,.1,.008))
FLANGE = ((66,.82,.17),(109,1,.136),(179,.61,.115),(262,.49,.143),
          (344,.34,.070),(598,.37,.065),(792,.29,.080),(1225,.18,.035),(2071,.11,.023))


def cabin(stems):
    a = Take(1)
    t = a.t
    p = a.view(.18,.27,.19,.10,-.045)
    w = a.mod((1.04,1.05),(.19,.46),(.033,.32))
    # Air very far up the stack, a little vane noise and a loaded motor.
    a.wash((24,-75, 52,-20, 98,-4, 151,0, 222,-8, 331,-5, 479,-12,
            615,-10, 980,-21, 1710,-29, 3900,-51, 7200,-90),
           w*a.level(-43,-42.5,-43.8,-42.8,-42),p,.65)
    a.wash((180,-69, 454,-9, 811,-1, 1280,-6, 2500,-18, 5500,-39, 9000,-80),
           w*a.level(-54,-52,-57,-53,-51),p,.86)
    rate = 1 + .004*drift(a.rng,t,1.55) + .0013*drift(a.rng,t,.085)
    ph = (TAU/FS)*np.cumsum(rate)
    for j, f in enumerate((89.3, 90.05, 178.6, 270.15, 625.1)):
        shaft = np.sin(ph*f+a.rng.uniform(0,TAU))*amp((-52,-54,-54,-59,-65)[j])
        shaft *= a.mod((1.7,1.4),(.13,.52))
        a.x[:, j%2] += shaft
        a.x[:, 1-j%2] += shaft*.79
    a.x *= amp(-4.2)
    a.put(stems, 'Cabin')


def pad(stems):
    # Sound already in flight at the end of B. Let crackle go first.
    a = Take(2, 0, 2.93)
    t = a.t
    p = contour(t, 0,-.23, 1.85,-.46)
    low = contour(t, 0,1., .34,.97, 1.3,.47, 2.2,.117, 2.90,0)
    air = contour(t, 0,1., .23,.91, .87,.43, 1.62,.08, 2.14,0)
    load = a.mod((.41,1.82),(.116,1.77),(.034,1.32))
    a.wash((14,-74, 23,-14, 35,-3, 47,0, 76,-1, 108,-6, 170,-10,
            268,-14, 523,-23, 870,-29, 1780,-43, 3100,-84),
           amp(-20.1)*low*load,p,.44)
    a.wash((67,-62, 173,-13, 276,-3, 390,0, 570,-6, 890,-10,
            1400,-12, 3100,-19, 5300,-28, 9500,-53, 15000,-100),
           amp(-23.85)*air*load*a.mod((.018,3),(.004,2)),p,.86)
    # Trains of pressure fronts already reaching the ground observer.
    # Each train has a bearing and a ground return. The individual fronts
    # steepen by different amounts and relax to zero net displacement.
    # Include earlier arrivals so the carry from B runs through sample zero.
    r = a.rng
    lead = round(.12*FS)
    n = len(t)+lead
    u = np.arange(round(.052*FS))/FS
    shocks = np.zeros((n+len(u)+round(.025*FS),2))
    tail = 1-ramp(u,.034,.051)
    for side in (0,1):
        i = 0
        while i < n:
            strength = r.uniform(.48,1.)
            lag = r.integers(5,29)
            ret = r.integers(128,830)
            colour = r.uniform(.7,1.32)
            for _ in range(r.integers(4,20)):
                i += round(FS*r.uniform(.0014,.011))
                if i >= n:
                    break
                # Rounded front, initial overpressure and longer rarefaction.
                sharp = r.uniform(.000043,.000175)*colour
                fall = r.uniform(.0017,.0055)*colour
                recovery = (1-np.exp(-u/.00051))*np.exp(-u/(fall*3.2))*tail
                front = (np.exp(-u/fall)-np.exp(-u/sharp))*ramp(u,0,sharp*1.55)*tail
                front -= recovery*(front.sum()/recovery.sum())
                d = r.integers(8,24)
                edge = front.copy()
                edge[d:] -= front[:-d]
                pulse = strength*r.uniform(.55,1.)*(front+3.82*edge)
                back = .51*pulse+.49*strength*front
                other = i+lag+r.integers(-2,3)
                echo = i+ret+r.integers(-24,25)
                shocks[i:i+len(u),side] += pulse
                shocks[other:other+len(u),1-side] += r.uniform(.32,.55)*back
                shocks[echo:echo+len(u),1-side] += r.uniform(.13,.33)*back
            i += round(FS*r.exponential(.032))
    # Round the fastest rises a little after the long trip through air.
    spread = np.hanning(8)
    shocks = np.stack([np.convolve(ch,spread/spread.sum(),'same')[lead:n]
                       for ch in shocks.T],axis=1)
    a.x += (shocks/rms(shocks))*(amp(-25.65)*air*load)[:,None]*np.sqrt(
        np.stack((1-p,1+p),axis=1))
    a.put(stems, 'Pad')


def f_one(stems):
    thrust = (16,-66, 24,-23, 37,-2, 47,-3, 56,0, 71,-6, 94,-3,
              123,-11, 195,-13, 301,-22, 552,-34, 850,-59, 2000,-90)
    blocks = (60,-66, 91,-16, 138,-4, 163,-1, 195,-8, 242,-2,
              318,-14, 409,-9, 584,-17, 743,-14, 1230,-26, 2600,-52, 5000,-90)
    a = Take(3, 0, 5.79)
    t = a.t
    p = a.view(-.28, .005, 0, 0, 0)
    w = a.mod((.38,1.65),(.079,1.25),(.019,1.6))
    bottom = 1-ramp(t,CENTER,CENTER+.135)
    a.wash((19,-73, 35,-18, 51,-11, 63,0, 69,-3, 87,-13, 117,-7,
            146,-13, 186,-10, 238,-22, 521,-42, 1100,-75),
           w*bottom*a.level(-29,-22,-29,-29,-29),p,.26)
    a.wash(blocks, w*(1-ramp(t,CENTER,CENTER+.064))*a.level(-37,-25,-41,-41,-41),p,.43)
    a.wash(CONTACT, w*(1-ramp(t,CENTER,CENTER+.051))*a.level(-50,-32,-52,-52,-52),p,.32)
    a.tap(CENTER,-15,.02,PLATE,sustain=.60,attack=.001,grit=1.20)
    a.tap(CENTER+.028,-13.8,-.04,GIRDER,scale=.92,sustain=1.31,attack=.0047,color=DULL)
    a.tap(CENTER+.103,-24.5,.19,PLATE,scale=.91,sustain=.9,grit=.6)
    # The valve closes fast, but the centre bearing takes longer to coast down.
    seat = ((381,.51,.042),(712,.78,.034),(857,.54,.047),(1205,.81,.024),
            (1732,.76,.026),(2615,.64,.018),(3311,.49,.013),(4681,.21,.010))
    a.tap(CENTER+.006,-13.7,.01,seat,attack=.00083,grit=.82,color=FINE)
    coast = contour(t,CENTER,1,CENTER+.061,1.09,CENTER+.19,.62,CENTER+.37,0.)
    a.shaft(92.3*(1-.54*ramp(t,CENTER+.009,CENTER+.296)),
            a.level(-36.5,-27,-36,-36,-36)*coast,p,
            ((1,.94),(2,.48),(4,.32),(7,.32),(12,.23)),play=.15)
    # The fixed centre carries a focused rasp under load. The valve seats
    # in two strokes. Only the small steel body rings after the flow stops.
    near = a.view(0,1,0,0,0)
    pressure = (308,-60, 530,-15, 731,-5, 811,-12, 1050,-7, 1572,-10, 1758,0,
                1963,-9, 2430,-13, 2810,-7, 3450,-13, 5130,-28, 9100,-66)
    a.wash(pressure,near*amp(-34)*w*(1-ramp(t,CENTER,CENTER+.037)),p,.19)
    a.tap(CENTER+.031,-19.7,-.063,seat,scale=.84,sustain=1.14,
          attack=.0014,grit=1.11,color=CONTACT)
    a.put(stems, 'Axial')

    b = Take(4, 0, 8.031)
    t = b.t
    p = b.view(-.26, .065, -.37, 0, 0)
    w = b.mod((.58,1.27),(.174,1.75),(.033,1.75),(.006,1.12))
    stop = 1-ramp(t,OUTER,OUTER+.14)
    b.wash(thrust, w*stop*b.level(-26,-21.2,-27,-39,-39),p,.35)
    b.wash(blocks, w*stop*b.level(-33,-26,-34,-37,-37),p,.77)
    # Four independent yokes. The near pair resolve on the cut in.
    for i, side in enumerate([-.43,.37,.62,-.55]):
        pos = p+side*b.view(.18,.89,.22,0,0)
        env = 1-ramp(t,OUTER+i*.007,OUTER+.067+i*.007)
        b.wash(CONTACT, env*b.mod((.17,2.4),(.023,3.36),(.005,2.9))*
               b.level(-53,-40.7,-54,-60,-60),pos,b.view(.47,.68,.47,.47,.47))
        b.tap(OUTER + (.0,.013,.027,.041)[i], -23.3+i*.7, -.33+.23*side, GIRDER,
              scale=.975+.025*i, sustain=.62, attack=.0033, color=DULL)
    b.tap(OUTER+.066,-19.5,-.28,FLANGE,scale=.69,sustain=.77,attack=.006,grit=.16,color=DULL)
    for hz, side in ((90.5,-.53),(92.8,.45),(91.4,.61),(93.5,-.66)):
        pos = p+side*b.view(.21,.92,.22,0,0)
        speed = hz*(1-.25*ramp(t,OUTER,OUTER+.16))
        b.shaft(speed,b.level(-39.4,-34.5,-41,-47,-47)*stop,pos,
                ((1,.76),(2,.41),(3,.51),(5,.26),(9,.135)))
    b.put(stems, 'Yokes')

    c = Take(5, 0, 5.99)
    t = c.t
    w = c.mod((.42,3.15),(.079,2.85),(.016,3.65))
    w *= 1-ramp(t,CUTS[1]-XFADE/2,CUTS[1]+XFADE/2)
    # The separated flow retreats from the fins after the centre cuts.
    w *= contour(t,CENTER+.038,1.,CENTER+.216,.46,CENTER+.78,.68)
    c.wash((110,-70, 290,-11, 360,-3, 503,-10, 691,0, 796,-10, 972,-5,
            1517,-12, 2438,-16, 3714,-20, 6300,-34, 9300,-66),
           w*c.level(-48,-34.7,-34.7,-55,-55),-.39,.81)
    c.scatter(.15,2.90,.26,-44,(-.56,-.15),PLATE,grit=.1,attack=.003)
    c.scatter(3.05,5.54,.195,-31,(-.76,-.17),CLIP,attack=.0007,color=FINE,grit=.96)
    c.tap(CENTER+.136,-28,-.52,CLIP,scale=.79,attack=.0007,grit=.55)
    c.tap(CENTER+.155,-34,-.42,CLIP,scale=.81,attack=.001,grit=.72)
    c.rattle([stems['Axial'],stems['Yokes']],3.01,5.76,-.52,2.31,-20.0,1.13)
    c.put(stems, 'Shield')


def first_split(stems):
    # Only the small motors on the retained cylinder continue to couple.
    a = Take(6, PULL, 12.28)
    t = a.t
    env = (ramp(t,PULL,PULL+.047)*(1-ramp(t,BURNOUT-.064,BURNOUT+.092))
           *a.mod((.29,2.18),(.045,1.72),(.009,1.47)))
    p = contour(t, PULL,-.145, BREAK+.07,-.07, START+.89,.04, BURNOUT,.22)
    a.wash((51,-70, 94,-9, 143,0, 207,-2, 303,-12, 339,-6, 490,-8,
            783,-23, 1530,-41, 2230,-66),env*amp(-34.7),p,.59)
    a.wash(DULL,env*amp(-41.2),p,.71)
    for i, side in enumerate((-.34,.05,-.20,.01)):
        a.tap(PULL+(0,.006,.011,.021)[i],-24-i*.6,side,PLATE,scale=.83,sustain=.49,
              attack=.0018,grit=.43,color=DULL)
    a.tap(BURNOUT+.006,-34,.17,PLATE,scale=.71,attack=.003,grit=.30,color=DULL)
    a.put(stems, 'Ullage')

    b = Take(7, BREAK, START+1.)
    # The quick tear across the lower flange and two slower returns in
    # the long axis. No tail following the detached stage through the gap.
    b.tap(BREAK,-14.1,-.19,PLATE,sustain=.82,attack=.001,grit=1.22)
    b.tap(BREAK+.005,-17.9,-.03,PLATE,scale=1.18,sustain=.75,attack=.0016,grit=.8)
    b.tap(BREAK+.012,-10.2,-.12,GIRDER,scale=.834,sustain=1.49,attack=.0034,grit=.46,color=DULL)
    b.tap(BREAK+.024,-18.7,-.23,FLANGE,sustain=1.65,attack=.0045,grit=.20,color=DULL)
    b.tap(BREAK+.072,-24.3,.16,FLANGE,scale=1.11,sustain=1.33,grit=.48,color=DULL)
    b.tap(BREAK+.113,-25,-.13,GIRDER,scale=.86,sustain=1.13,attack=.009,grit=.08)
    b.tap(BREAK+.0016,-20.8,-.23,CLIP,scale=.86,sustain=.66,attack=.0011,grit=.63)
    b.put(stems, 'Split')


def pump_start(feed, speed, delays):
    """Load five sets of lines through the thrust frame.

    Resolve the changing speed in broad bands of vibration. Per pump, warped
    time follows the shaft. Each support responds more strongly as the
    pressure fluctuations pass through its own mounting resonances. After
    run-up, let the steady vibration already in Feed carry the next shot.
    """
    end = CUTS[2]+XFADE/2
    a = Take(12, START, end)
    t, r = a.t, a.rng
    n = len(t)
    path = contour(t,START,.04, FULL,.26)
    for lag, side in zip(delays, (-.14,.08,.18,-.06,.0)):
        age = t-START-lag
        f = np.interp(t-lag,t,speed[:n])
        f *= r.uniform(.974,1.026)*(1+.016*drift(r,t,.068)+.035*drift(r,t,.013))
        # Pump orders are broadened by fluctuations in the flow.
        u = np.cumsum(f)
        force = noise(r,int(u[-1])+2, (118,-64, 286,-17, 396,-8, 451,-4,
                     498,-11, 661,-18, 766,-11, 898,0, 1000,-12, 1182,-14,
                     1342,-6, 1540,-19, 1790,-13, 2020,-25, 3440,-53, 6700,-95))
        force = np.interp(u,np.arange(len(force)),force)
        # Different lengths of pipe take the load at slightly different rates.
        coupling = (.34+1.28*np.exp(-((f-r.uniform(.61,.71))/.049)**2)
                    +1.02*np.exp(-((f-r.uniform(.82,.91))/.061)**2))
        load = contour(age,0.,0., .09,.51, .32,.77, .73,.68, 1.38,.91,
                       2.61,.54, 3.20,1.11, 3.47,.63)
        drive = (force*coupling*load*a.mod((.159,1.96),(.037,2.21),(.008,2.20))
                 *amp(-42.0+r.uniform(-1.6,1.6)))
        a.x[:,0] += drive*np.sqrt(1-path-side)
        a.x[:,1] += drive*np.sqrt(1+path+side)
    feed.x[:n] += a.x*(1-ramp(t,end-XFADE,end))[:,None]


def second_stage(stems):
    a = Take(8, START)
    t = a.t
    # The small valve impulses precede the weight reaching the crossbeam.
    # Distinct texture here from the broad churning under the F-1s.
    delays = (.0,.017,.041,.058,.089)
    for i, delay in enumerate(delays):
        a.tap(START+delay, -25+a.rng.uniform(-1.85,1.85), a.rng.uniform(-.1,.22),
              PLATE,scale=.81+i*.033,sustain=.71,attack=.002,grit=.5,color=DULL)
    a.tap(START+.122,-20.4,.11,GIRDER,scale=1.08,sustain=1.47,attack=.011,color=DULL)
    gain = contour(t, START,0, START+.27,.24, START+.77,.31, START+1.29,.50,
                   FULL-.24,.69, FULL+.024,1.19, FULL+.20,1.09, FULL+.41,1.14,
                   CUTS[2]-.024,1.14,CUTS[2]+.024,.95, 14.1,1.06, 15.8,.99)
    gain *= a.mod((.66,1.48),(.165,1.06),(.042,1.30),(.013,.85))
    p = contour(t, START,.034, 11.89,.263, CUTS[2]-.024,.27,CUTS[2]+.024,.112,
                15.98,-.08, CUTS[3]-.024,-.08, CUTS[3]+.024,.02)
    # As we sight down the axis, the near thrust member at left remains
    # in view opposite the right-hand line clamps.
    p += contour(t,FREE+.04,0., CLEAR-.16,-.12, CANT,-.052, N/FS,.0)
    # The attached skirt is a large resonator. Once it lets go we retain
    # the smaller, drier response local to the J-2 support.
    gain *= contour(t, FREE-.23,1., FREE,.83, FREE+.081,.68, FREE+.59,.69)
    a.wash((19,-73, 29,-27, 40,-12, 61,-8, 79,0, 92,-3, 118,-9, 141,-2,
            171,-9, 224,-11, 288,-20, 460,-32, 830,-59, 1910,-89),
           gain*a.level(-32,-32,-30.2,-28.3,-28.2),p,.37)
    a.wash((66,-59, 115,-27, 165,-8, 227,0, 270,-5, 329,-3, 389,-9, 455,-6,
            614,-11, 773,-19, 912,-14, 1480,-27, 2700,-47, 5900,-90),
           gain*a.level(-36,-36,-38,-33.1,-30.2),p,.77)
    a.tap(FULL,-23.2,.2,GIRDER,scale=1.12,attack=.009,grit=.11,color=DULL)
    # The crossbeam takes the full load just as the solids run out.
    # Emphasise its first deflection and the short settling motion.
    a.x *= contour(t, FULL-.23,1., FULL-.055,1.09, FULL+.033,1.51,
                   FULL+.16,1.08, CUTS[2]-.024,1.01, CUTS[2]+.024,1.)[:,None]
    a.put(stems, 'Frame')

    b = Take(9, START)
    # Pressure at the line clamps, heard at two different depths.
    gain = contour(t,START,0,START+.09,.13, START+.65,.34, FULL-.25,.89,
                   FULL,1., 12.35,.94)
    gain *= b.mod((.38,1.42),(.14,1.68),(.022,1.96))
    p = contour(t,START,.08,CUTS[2]-.024,.22,CUTS[2]+.024,-.34,14.91,-.09,
                CUTS[3]-.024,.09,CUTS[3]+.024,.26)
    # The line clamps pass closer than the pump block on the rake across
    # the engine bay. Pick out their upper partials on the near left first.
    clamp = contour(t,START,.08,CUTS[2]-.024,.22,CUTS[2]+.024,-.60,13.18,-.73,
                    14.62,.12,15.46,.28,CUTS[3]-.024,.11,CUTS[3]+.024,.39)
    detail = contour(t,CUTS[2]-.024,1.,CUTS[2]+.024,1.15,13.16,1.43,
                     14.46,.82,15.82,.79,CUTS[3]-.024,.84,CUTS[3]+.024,1.)
    # A brief close pass along the lines, then the axis comes into view.
    gain *= contour(t,CUTS[2]-.024,1., CUTS[2]+.024,1.08, 13.19,1.28,
                    14.68,.91, 15.62,.83, CUTS[3]-.024,.83,CUTS[3]+.024,1.)
    gain *= contour(t, FREE-.23,1., FREE,.62, FREE+.097,.56, FREE+1.49,.71)
    # The reverse settles between the two banks. The near pipe at right
    # recedes in the mix as the opening fills the view. All sound remains
    # on the thrust structure. No strike as the rim passes the nozzles.
    p += contour(t,FREE+.31,0., CLEAR+.14,-.13, CANT,-.24, N/FS,-.22)
    clamp += contour(t,FREE+.32,0., CLEAR+.09,-.12, CANT-.12,-.21, N/FS,-.17)
    detail *= contour(t,FREE+.17,1., FREE+.78,.54, CLEAR+.18,.42, CANT,.57)
    b.wash((115,-73, 173,-20, 252,-5, 305,-10, 394,-6, 521,0, 582,-7, 609,-4,
            722,-11, 820,-7, 1180,-11, 1430,-16, 1930,-24, 3540,-46, 5300,-80),
           gain*np.sqrt(detail)*b.level(-40,-40,-42,-36.2,-33.7),clamp,.69)
    line = b.wash((368,-83, 640,-12, 930,-8, 1095,0, 1310,-9, 1681,-5, 2100,-9,
            2891,-12, 3390,-18, 4720,-22, 7100,-37, 12600,-86),
           gain*detail*b.level(-53,-53,-57,-45,-41),clamp,.59)
    # Across the bay the other set of clamps returns the vibration through
    # the crossbeam. Only a broad, heavily damped response reaches this side.
    left = Take(13, FREE)
    u = left.t
    listen = contour(u,FREE,0, FREE+.27,.10, CLEAR+.35,.60, CANT-.19,.93, N/FS,.88)
    left.flex(line[-len(u):],((556,.51,.0043),(876,.88,.0036),(1162,1.,.0032),
                         (1560,.88,.0028),(2106,.71,.0022),(2890,.43,.0018)),
              amp(-49.2)*listen*left.mod((.18,1.92),(.04,1.65)),-.56)
    b.x[-len(u):] += left.x
    b.scatter(12.9,15.98,.51,-40,(-.4,.26),CLIP,grit=.55,color=CONTACT)
    b.scatter(16.25,17.35,.48,-37,(-.18,.4),CLIP,grit=.69,color=FINE,attack=.00065)
    b.scatter(18.75,20.45,.59,-38,(-.21,.45),CLIP,grit=.55,color=FINE,attack=.00065)
    speed = contour(t, START, .43, START+.31,.65, START+1.4,.84, FULL-.087,.986, FULL,1.)
    for hz, side in ((138.8,-.46),(140.4,.40),(142.3,.13),(444.7,.36),(455.8,-.27)):
        b.shaft(speed*hz,gain*b.level(-55,-55,-49,-43.5,-41.1),p+side,
                ((1,.93),(2,.49),(3,.24),(5,.11)))
    pump_start(b, speed, delays)
    b.put(stems, 'Feed')


def skirt(stems):
    a = Take(10, PULL, FREE+.1)
    t = a.t
    # One construction persists from the first plane cut until the second.
    # Vibration in the corrugated wall stops when the connection is lost.
    g = contour(t, PULL,0, PULL+.08,.58, BREAK+.04,1.2, START,.43, FULL,1.0)
    g *= (1-ramp(t,FREE,FREE+.004))*a.mod((.54,1.81),(.091,1.47),(.024,1.93))
    p = contour(t,PULL,-.105, CUTS[2]-.024,.23, CUTS[2]+.024,.41,14.10,.48,
                CUTS[3]-.024,.02, CUTS[3]+.024,-.51, FREE,-.35)
    low = a.wash((42,-76, 74,-8, 108,-1, 143,-13, 175,-6, 216,-15, 259,0,
            298,-10, 345,-5, 448,-17, 613,-11, 750,-26, 1280,-43, 2590,-90),
           g*a.level(-37,-37,-42,-36,-28.6),p,.49)
    high = a.wash((199,-59, 344,-8, 409,-20, 591,-6, 692,-16, 799,-1, 954,-17,
            1230,-12, 1671,-18, 2160,-16, 3160,-28, 5610,-51, 9300,-93),
           g*a.level(-56,-56,-53,-43.1,-37.5),p,.71)
    # Follow a near sector and its neighbour past the lens. The same pairs
    # of modes are excited again at the instant the two flanges come apart.
    near = contour(t,CUTS[2]-.024,1.,CUTS[2]+.024,.53,13.24,.59,14.57,1.55,
                   15.13,1.48,CUTS[3]-.024,.82,CUTS[3]+.024,1.12,17.0,.95)
    a.flex(low+.16*high,((108,.45,.049),(264,1,.028),(344,.62,.020),
                        (594,.66,.015),(809,.60,.010),(1225,.32,.007)),
           g*near*a.level(-55,-55,-49,-39,-32),p*1.36)
    a.flex(high+.16*low,((269,.42,.033),(611,.57,.013),(784,.76,.010),
                        (1210,.72,.007),(1650,.51,.005),(2077,.38,.004)),
           g*near*a.level(-60,-60,-57,-44,-38),p*1.52)
    a.scatter(8.19,11.92,.54,-42,(-.08,.29),PLATE,grit=.21,color=DULL)
    a.scatter(12.52,15.94,.62,-35,(-.14,.57),PLATE,attack=.0014,grit=.38)
    a.rattle([stems['Frame']],12.55,16.02,.50,2.69,-25.3,.77)
    a.rattle([stems['Frame']],16.18,17.40,-.63,2.44,-24.2,.83)
    # Give the last rattle and the joint separate space. Only the wall
    # eases back this far. It remains in contact until the release frame.
    a.x *= contour(t,FREE-.413,1.,FREE-.24,.78,FREE-.083,.55,FREE,.58)[:,None]
    a.put(stems, 'Skirt')

    b = Take(11, FREE, FREE+2.37)
    # At the upper joint the initial wave travels around thin metal.
    # Spread its paths over a few ms from near left to the other rail.
    # These are arrivals in the retained flange, all from one fracture.
    seam = ((343,.64,.043),(603,.79,.045),(793,1,.037),(1216,.94,.031),
            (1650,.79,.021),(2089,.63,.018),(3411,.42,.012),(4651,.19,.009))
    b.tap(FREE, -15.4,-.73,seam,attack=.00098,grit=.81,color=FINE)
    b.tap(FREE+.0027, -18.1,-.44,seam,scale=.976,attack=.00095,grit=.71)
    b.tap(FREE+.0068, -22.1,.25,seam,scale=1.046,attack=.0014,grit=.59)
    b.tap(FREE+.0045, -19.1,-.34,FLANGE,scale=1.04,sustain=1.44,attack=.0032,grit=.14)
    b.tap(FREE+.019, -22.8,.14,PLATE,scale=.93,sustain=.89,attack=.003,grit=.21)
    # Flex through the remaining bolt circle outlasts the fine edge.
    # No second cue for the detached wall passing the bells.
    retreat = ((264,.78,.295),(269,.51,.231),(594,.41,.198),(611,.42,.17),
               (784,.38,.145),(809,.46,.113),(1210,.23,.096),(2077,.18,.069))
    b.tap(FREE+.009,-21.7,.13,retreat,attack=.006,grit=.04)
    b.put(stems, 'Release')


def render():
    contract = OUT/'contracts.json'
    if contract.exists():
        data = json.loads(contract.read_text())
        assert data['fps'] == FPS
        assert [s['frames'] for s in data['shots']] == list(np.diff(BOUND)//SPF)
    stems = {}
    for source in (cabin, pad, f_one, first_split, second_stage, skirt):
        source(stems)
    return stems


def master(stems):
    mix = sum(stems.values())
    assert mix.shape == (984000,2) and np.isfinite(mix).all()
    # One gain for the whole reel, preserving the levels at both edits.
    trim = amp(-4.35)/np.max(np.abs(mix))
    for x in stems.values():
        x *= trim
    r = np.random.default_rng(390011)
    dither = r.random(mix.shape)-r.random(mix.shape)
    pcm = np.rint(mix*(32768*trim)+dither).astype('<i2')
    assert np.max(np.abs(pcm)) < 32768*amp(-3.)
    return pcm


def publish(pcm):
    dst = OUT/'ambience.wav'
    tmp = OUT/'.ambience.wav.part'
    with wave.open(str(tmp),'wb') as w:
        w.setparams((2,2,FS,N,'NONE','not compressed'))
        w.writeframes(pcm.tobytes())
    with wave.open(str(tmp),'rb') as w:
        assert w.getparams()[:4] == (2,2,FS,N)
        check = np.frombuffer(w.readframes(N),dtype='<i2').reshape(-1,2)
        assert np.array_equal(check,pcm)
    os.replace(tmp,dst)
    print(dst, f'{N} frames, {N/FS:.3f} s')
    return check.astype(float)/32768.


def db(a):
    return 20.*np.log10(max(float(a),1.e-12))


def peak(x):
    return np.max(np.abs(x))


def between_samples(x):
    """Peak estimate from four phases of a windowed-sinc interpolator."""
    offsets = np.arange(-32, 33)
    value = peak(x)
    for fraction in (.25, .50, .75):
        h = np.sinc(offsets-fraction)*np.kaiser(len(offsets),9.)
        h /= h.sum()
        for ch in x.T:
            value = max(value,peak(np.convolve(ch,h,'same')))
    return value


def energy(x):
    """Sum channel energies with one-sided Parseval weights."""
    f = np.fft.rfftfreq(len(x),1/FS)
    p = (np.abs(np.fft.rfft(x,axis=0))**2).sum(axis=1)
    p[0] *= .5
    if not len(x) % 2:
        p[-1] *= .5
    bins = np.searchsorted(f,[200.,2000.])
    return [a.sum()*100/p.sum() for a in np.split(p,bins)]


def stats(x):
    return db(peak(x)),db(rms(x)),np.corrcoef(x.T)[0,1]


def table_row(label, x, spectrum=True):
    top, level, corr = stats(x)
    table = f'| {label} | {top:.2f} | {level:.2f} | {corr:.3f} |'
    if spectrum:
        table += ''.join(f' {v:.2f}% |' for v in energy(x))
    return table


def report(x, stems):
    """All mix figures are measured from the reread signed PCM."""
    parts = [x[i:j] for i,j in zip(BOUND,BOUND[1:])]
    assert all(-.2 < stats(part)[2] < .9 for part in [x]+parts)
    reconstructed = db(between_samples(x))
    assert reconstructed < -3.
    loudest = max(db(rms(src[i:j])) for src in stems.values()
                  for i,j in zip(BOUND,BOUND[1:]))
    sustained = max(db(rms(src)) for src in stems.values())
    bed = db(rms(stems['Cabin']))
    assert 20. <= loudest-bed <= 30.
    assert 20. <= sustained-bed <= 30.
    frame_levels = np.sqrt((x.reshape(-1,SPF,2)**2).mean(axis=(1,2)))
    quiet = int(frame_levels.argmin())
    mono = db(rms(x.mean(axis=1)))
    head,tail = (db(rms(sec)) for sec in (x[:FS//10], x[-FS//10:]))
    title = '## Print measurements'
    lines = [title,'',
        f'`ambience.wav` · {FS:,} Hz · stereo signed PCM16 · {len(x)/FS:.3f} s · '
        f'{len(x):,} sample frames ({len(x):,} samples per channel, {x.size:,} values).',
        '',
        'All levels are dBFS, with a full-scale sine at −3.01 RMS. Peak is the largest '
        'absolute sample on either channel. RMS pools both channels. L/R is Pearson '
        'correlation. The three frequency shares sum the power of both channels, '
        'with 200 Hz and 2 kHz assigned to the band above each boundary.',
        '',
        '| Span | Peak | RMS | L/R | Below 200 Hz | 200 Hz–2 kHz | Above 2 kHz |',
        '|---|---:|---:|---:|---:|---:|---:|',
        table_row('Whole',x)]
    for i,part in enumerate(parts,1):
        lines.append(table_row(f'S{i}',part))
    lines += ['',f'Estimated 4× reconstructed peak **{reconstructed:.2f} dBFS**. '
              f'Mono fold-down (L + R)/2 is {mono:.2f} dBFS RMS '
              f'({mono-db(rms(x)):+.2f} dB). The quietest picture frame is C{quiet+1} at '
              f'{db(frame_levels[quiet]):.2f} dBFS RMS. The first and last 100 ms measure '
              f'{head:.2f} and {tail:.2f} dBFS RMS. Both ends run through the edit.',
              '', '### Layers by shot', '',
              f'RMS over each full shot, including rests and crossfades, after the common '
              f'gain and before 16-bit dither. A dash means no contribution. The cabin bed '
              f'averages {bed:.2f} dBFS, {sustained-bed:.1f} dB below the loudest layer '
              f'over the full scene and {loudest-bed:.1f} dB below the loudest layer '
              f'in a single shot.', '',
              '| Source | Whole | S1 | S2 | S3 | S4 | S5 |',
              '|---|---:|---:|---:|---:|---:|---:|']
    for key,layer in stems.items():
        cells = [f'{db(rms(layer)):.2f}']
        for i,j in zip(BOUND,BOUND[1:]):
            v = rms(layer[i:j])
            cells.append(f'{db(v):.2f}' if v else '—')
        lines.append('| '+key+' | '+' | '.join(cells)+' |')
    lines += ['', '### Changes of load', '',
              'Short windows isolate each event from the rests in the shot averages. '
              'Sample offsets are zero-based. The columns give mix RMS in the last '
              '100 ms before the cue, the first 60 ms of the cue and 300–400 ms later. '
              'For ullage start the last window is 100–180 ms later, just before the split.', '',
              '| Cue | Offset | Before | Onset | Later |',
              '|---|---:|---:|---:|---:|']
    for label,at in [('C107 · centre off',CENTER), ('C177.92 · outboards off',OUTER),
                     ('C189.2 · ullage',PULL),('C194 · lower separation',BREAK),
                     ('C210.8 · J-2 start',START),('C287.6 · J-2 mainstage',FULL),
                     ('C423 · ring',FREE)]:
        pos = round(at*FS)
        later = (100,180) if at == PULL else (300,400)
        vals = [db(rms(x[pos+48*m:pos+48*n])) for m,n in ((-100,0),(0,60),later)]
        lines.append(f'| {label} | {pos:,} | '+ ' | '.join(f'{v:.2f}' for v in vals)+' |')
    lines += ['', '### Cut check', '',
              f'Each perspective change takes {XFADE*1000:.0f} ms, centred on the cut. '
              'The same running sources change level, colour and pan along a smooth curve. '
              'Steps are absolute differences between adjacent samples on one channel. '
              'The largest in the ±100 ms window and the step at the edit each use the '
              'larger of L and R. One full-scale unit is 32,768 PCM counts.', '',
              '| Cut | Time (s) | Max counts | Max fraction | Offset (ms) | At cut (counts) |',
              '|---|---:|---:|---:|---:|---:|']
    for i,c in enumerate(BOUND[1:-1],1):
        radius = FS//10
        diffs = np.abs(np.diff(x[c-radius:c+radius+1],axis=0)).max(axis=1)
        k = int(np.argmax(diffs))
        step = diffs[k]
        lines.append(f'| S{i} → S{i+1} | {c/FS:.6f} | {round(step*32768)} | {step:.6f} | '
                     f'{(k+1-radius)*1000/FS:+.2f} | {round(diffs[radius-1]*32768)} |')
    lines += ['', 'The two 400 ms windows below end 62 ms before each cut and begin '
              '62 ms after it. The upper band uses a power-normalised Hann window. '
              'The last column shows how the balance moves across the screen. '
              'Positive values favour the right channel.', '',
              '| Cut | RMS before → after | Above 2 kHz before → after | R minus L (dB) |',
              '|---|---:|---:|---:|']
    for i,c in enumerate(BOUND[1:-1],1):
        rows = []
        for a,b in ((-462,-62),(62,462)):
            z = x[c+a*48:c+b*48]
            window = np.hanning(len(z))
            w = z*(window/rms(window))[:,None]
            high = db(rms(w)) + 10*math.log10(energy(w)[2]/100)
            rows.append((db(rms(z)),high,db(rms(z[:,1]))-db(rms(z[:,0]))))
        lines.append(f'| S{i} → S{i+1} |'+''.join(
            f' {pre:.2f} → {post:.2f} |' for pre,post in zip(*rows)))
    lines += ['', '### Levels by second', '',
              '| Interval (s) | Peak | RMS | L/R |',
              '|---|---:|---:|---:|']
    for i in range(0,len(x),FS):
        j = min(i+FS,len(x))
        lines.append(table_row(f'{i/FS:g}–{j/FS:g}',x[i:j],False))
    notes = OUT/'SOUNDNOTES.md'
    prefix = notes.read_text().split(title,1)[0].rstrip() if notes.exists() else ''
    tmp = OUT/'.soundnotes.part'
    tmp.write_text(prefix+'\n\n'+'\n'.join(lines)+'\n')
    os.replace(tmp, notes)
    print(notes)


if __name__ == '__main__':
    layers = render()
    printed = publish(master(layers))
    print('Peak and RMS, dBFS',20*np.log10([np.max(np.abs(printed)),rms(printed)]))
    print('L/R',np.corrcoef(printed.T)[0,1])
    report(printed, layers)
