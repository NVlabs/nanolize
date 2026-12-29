"""The length of a minute, F.  Run with Blender's standalone Python and NumPy.

All synthesis is at 48 kHz. Fx times are arrivals at the listener. A sound lives
on the uncut timeline, with a new listening position on either side of an edit.
The mix is linear up to the single gain and dither at the output.
"""
from pathlib import Path
import zlib
import wave
import math
import numpy as np

OUT = Path(__file__).resolve().parent
FS, FPS = 48000, 24
N = 30292 * FS // 1000
FRAMES = np.array([1,113,197,344,504,616,728])
EDGES = (FRAMES - 1) * (FS // FPS)
EDGES[-1] = N                          # include the specified final 16 samples
XFADE = 48 * FS // 1000
HALF = XFADE // 2
TAU = math.tau
T = np.arange(N) / FS
CUT = EDGES[3] / FS
RELEASE = (727-1) * (FS//FPS)
R = np.random.default_rng(376)


def seed(name):
    # Independent streams keep the other parts unchanged when editing one cue.
    global R
    R = np.random.default_rng(zlib.crc32(name.encode()) + 19730630)


def s(t):
    return round(t * FS)


def db(d):
    return np.power(10., np.asarray(d) / 20.)


def rms(x):
    return np.sqrt(np.mean(x*x))


def norm(x):
    return x / max(1.e-15, rms(x))


def smooth(x):
    u = np.clip(x, 0., 1.)
    return u*u*(3.-2.*u)


def knots(t, points):
    """Smooth raised transitions between (time, value) pairs."""
    a, b = np.asarray(points, dtype=float).T
    ix = np.interp(t, a, np.arange(a.size))
    i = np.minimum(ix.astype(int), len(a)-2)
    return b[i] + (b[i+1]-b[i])*smooth(ix-i)


def drift(n, rate):
    """A unit-scale, nonrepeating deviation. Interpolate on a fine control grid."""
    m = int(n/FS*rate)+5
    q = np.linspace(1., 1.+n/FS*rate, max(8, min(n, 24*m)))
    i = q.astype(int)
    x = q - i
    w = R.standard_normal(m+2)
    a, b, c, d = w[i], w[i+1], w[i+2], w[i+3]
    y = b+.5*x*(c-a+x*(2.*a-5.*b+4.*c-d+x*(3.*(b-c)+d-a)))
    return np.interp(np.arange(n), np.linspace(0,n-1,len(y)), y)


def gain(n, *variations):
    # Pairs of knot rate (Hz) and scatter (dB).
    changes = sum(dev * drift(n, rate) for rate, dev in variations)
    return db(6.*np.tanh(changes/6.))


def noise(n, *profile):
    """Shape independent Gaussian FFT bins by a measured-in-dB spectral sketch.
    No repeated segments. Always generate a little more than the exposed span.
    """
    chunk = 48000 if n >= FS//2 else (1024 if n > 512 else 128)
    length = (n//chunk+1)*chunk
    f = np.fft.rfftfreq(length, 1./FS)
    hz, levels = np.asarray(profile).reshape(-1,2).T
    env = db(np.interp(np.log(np.maximum(f,1)), np.log(hz), levels,
                       left=-110., right=-110.))
    x = (R.standard_normal(len(f))+1j*R.standard_normal(len(f))) * env
    x[0] = 0.
    return norm(np.fft.irfft(x, n=length)[:n])


def angle(freq, phase=0.):
    return TAU*np.cumsum(freq, dtype=float)/FS + phase


def path(value, p):
    # Values evenly spaced along a move, scalar for a fixed mic.
    if np.isscalar(value):
        return value
    j = np.arange(len(value), dtype=float)
    return knots(p, list(zip(j/j[-1],value)))


def viewpoints():
    """Expose both positions around each cut. Sum of the gains is one."""
    fade = .5 - .5*np.cos(np.linspace(0., np.pi, XFADE))
    for i, (a, b) in enumerate(zip(EDGES[:-1], EDGES[1:])):
        lo, hi = max(0,a-HALF), min(N,b+HALF)
        mix = np.ones(hi-lo)
        if i:
            mix[:XFADE] = fade
        if b != N:
            mix[-XFADE:] = fade[::-1]
        ix = np.arange(lo, hi, dtype=float)
        yield i, slice(lo,hi), ix, np.clip((ix-a)/(b-a), 0., 1.), mix


def edits(levels):
    y = np.zeros(N)
    for i, part, ix, p, w in viewpoints():
        y[part] += db(path(levels[i],p))*w
    return y


def kernel(fc):
    # Short, zero-phase low pass. fc is the approximate half-power point.
    sigma = np.sqrt(np.log(2))*FS/(TAU*fc)
    m = math.ceil(4*sigma)
    h = np.exp(-.5*(np.arange(-m,m+1)/sigma)**2)
    return h/h.sum()


def convolve(x, h):
    """Overlap-add a mono or stereo impulse response."""
    mono = h.ndim == 1
    if mono:
        h = h[:,None]
    block = 16384
    size = block - len(h) + 1
    H = np.fft.rfft(h, block, axis=0)
    y = np.zeros((len(x)+block,h.shape[1]))
    for j in range(0, len(x), size):
        X = np.fft.rfft(x[j:j+size], block)
        y[j:j+block] += np.fft.irfft(H*X[:,None], block, axis=0)
    return y[:len(x),0] if mono else y[:len(x)]


def cabin():
    """A short first bounce off trim, deck and guard, then the 2.63 m bore.
    Keep the stereo scatter, progressively absorb the upper partials.
    """
    n = s(.144)
    h = np.zeros((n,2))
    for delta, amp in [(.72,.70),(1.38,.55),(1.97,.44),(2.63,.40),
                       (3.22,.31),(3.88,.26),(4.72,.23),(5.26,.19),(6.1,.14)]:
        delay = (delta+R.uniform(-.13,.13))/343
        p = R.uniform(-.95,.95)
        sign = R.choice([-1,1])
        for ear, side in enumerate((-1,1)):
            k = s(delay-.00028*p*side)
            h[k,ear] += sign*amp*np.sqrt(1+.8*side*p)
    t = np.arange(n)/FS
    tail = smooth((t-.008)/.010)*np.exp(-t/.023)
    h += .040*R.standard_normal(h.shape)*tail[:,None]
    h = np.column_stack([np.convolve(a,kernel(3400),'same') for a in h.T])
    return h / np.sqrt(np.sum(h*h)/2)


def point(raw, positions, close_pair=None):
    """Place a mono part. Each shot gives dB trim, pan (-1 left) and occlusion.
    The last parameter ranges from 0 (at the aperture) to 1 (past two racks).
    close_pair selects one shot with near-coincident directional mics.
    Direct sound changes bandwidth, ITD, level and direct/reflected ratio.
    """
    nz = np.flatnonzero(raw)
    start, stop = max(0, nz[0]-256), min(N, nz[-1]+s(.150))
    signal = raw[start:stop]
    mid = np.convolve(signal,kernel(3350),'same')
    far = np.convolve(signal,kernel(940),'same')
    room = convolve(signal,cabin())
    # A narrow motor line mustn't end up panned by a chance room resonance.
    room *= .85*rms(signal)/np.maximum(1.e-15, np.sqrt(np.mean(room*room,axis=0)))
    dark = np.column_stack([np.convolve(a,kernel(1220),'same') for a in room.T])
    space = np.zeros((N,2))
    for i, part, ix, p, w in viewpoints():
        if part.start>=stop or part.stop<=start or positions[i] is None:
            continue
        level, pan, d = [path(v,p) for v in positions[i]]
        k = np.arange(max(start,part.start),min(stop,part.stop))
        u, v = k-part.start, k-start
        pan = pan if np.isscalar(pan) else pan[u]
        d = d if np.isscalar(d) else d[u]
        trim = (w*db(level))[u]
        y = signal[v]*(1.-d)**2 + 2.*d*(1.-d)*mid[v] + d*d*far[v]
        y *= (1.-.39*d)
        # For the very close insert use 36 mm between capsules. Use more
        # level difference for direction. Keep the longer paths of the room.
        close = (i+1 == close_pair)
        baseline = .036/343. if close else .00052
        balance = np.clip(pan*1.34,-.98,.98) if close else pan*.88
        for ear, side in enumerate((-1,1)):
            delay = np.maximum(0.,-side*pan)*FS*baseline
            # Independent delay heads on the two sides of an edit.
            z = np.interp(k-delay,k,y) * np.sqrt(1.+side*balance)
            bounce = (1.-d)*room[v,ear]+d*dark[v,ear]
            space[k,ear] += trim*(z+(.155+.61*d)*bounce)
    return space


def field(common, left, right, share, bias=0.):
    """Distributed source on both sides of the fuselage."""
    a = np.sqrt(share)*norm(common)
    b = np.sqrt(1.-share)
    return np.column_stack([(a+b*norm(left))*np.sqrt(1.-bias),
                            (a+b*norm(right))*np.sqrt(1.+bias)])


class Mix:
    def __init__(self):
        self.track = np.zeros((N,2))
        self.shot_rms = {}
        self.shutter_rms = None
        # Two-stage 600 ms fade. Leave some gain for the shutter at F727,
        # and bring its metal tail smoothly all the way down within that frame.
        left = (N-1)/FS-T
        self.fade = smooth(T/.4) * (.73*smooth(left/.6)+.27*smooth(left/.054))

    def add(self, name, x):
        assert x.shape == (N,2) and np.isfinite(x).all()
        assert name not in self.shot_rms
        x *= self.fade[:,None]
        self.shot_rms[name] = np.array([rms(x[a:b]) for a,b in zip(EDGES,EDGES[1:])])
        if name == 'Shutter':
            assert np.max(abs(x[:RELEASE])) < 1.e-10
            self.shutter_rms = rms(x[RELEASE:RELEASE+FS//FPS])
        self.track += x

    def write(self):
        seed('dither')
        scale = db(-4.5) / np.abs(self.track).max()
        pcm = self.track*(32768*scale)
        pcm += (R.random(pcm.shape)-R.random(pcm.shape))*self.fade[:,None]
        pcm = np.rint(pcm)
        assert np.abs(pcm).max() < 32768*db(-3.)
        tmp = OUT / '.ambience.part'
        with wave.open(str(tmp),'wb') as f:
            f.setparams((2,2,FS,N,'NONE','not compressed'))
            f.writeframes(pcm.astype('<i2').tobytes())
        with wave.open(str(tmp),'rb') as f:
            assert (f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getnframes())==(2,2,FS,N)
            check = np.frombuffer(f.readframes(N),'<i2').reshape(N,2)/32768
            assert len(check)==N and np.all(check[[0,-1]]==0.)
        tmp.replace(OUT/'ambience.wav')
        print('Wrote ambience.wav  %d frames   gain %+.2f dB' % (N,20*np.log10(scale)))
        return check, {k:v*scale for k,v in self.shot_rms.items()}, self.shutter_rms*scale


def through_floor(under):
    """Motion of the deck common to both sides, then a lightly loaded joint."""
    # The lowest wavelengths span the cabin. Couple the two sides of the
    # floor, leaving the higher vibration free to differ across the aisle.
    mid = under.mean(axis=1)
    side = (under[:,0]-under[:,1])*.5
    side -= .64*np.convolve(side,kernel(108),'same')
    # Short damped responses of the frame and rails. Drive these with the
    # same vibration we hear through the floor, including the engine beats.
    t = np.arange(s(.126))/FS
    def mode(freq, decay):
        return np.exp(-t/decay)*np.sin(TAU*freq*t)
    h = (.76*mode(75.3,.021)+mode(131.8,.015)+.68*mode(177.2,.012)
         +.48*mode(288.4,.0093)+.26*mode(391.6,.008))
    frame = norm(convolve(mid,h))
    mid = mid+.26*frame
    # Where the channel bears on a bolt it can unload momentarily on the
    # larger excursions. Each little return excites the metal in the rack.
    seed('floor channel')
    force = norm(frame+.28*mid)
    gap = np.clip(1.87+.32*drift(N,1.35)+.16*drift(N,6.53),1.25,2.54)
    pressure = np.logaddexp(0.,12.*(force-gap))/12.
    contact = np.diff(pressure,prepend=pressure[0])
    plate = (.72*mode(478,.0053)+mode(716,.0047)
             +.92*mode(1225,.0038)+.59*mode(1938,.0021))
    joint = convolve(contact,plate)
    joint = np.tanh(joint/(3.8*rms(joint)))
    joint *= edits([(-2.,0.),-5.,-9.,-10.,(-1.,-4.,-8.),-12.])
    # Short path to one side of the rack and a return across the two rails.
    hop = s(.527/343.)
    other = np.zeros(N)
    other[hop:] = joint[:-hop]
    stereo = np.column_stack((mid+side+.49*joint+.45*other,
                              mid-side+.89*joint+.21*other))
    return stereo/rms(stereo)


def aircraft(mix):
    seed('slotted spine')
    def vent():
        return noise(N,28,-65,67,-12,116,-4,184,0,278,-3,359,-1,494,-8,
                     705,-8,1130,-13,2280,-16,4400,-25,6800,-39,11500,-80)
    diffuse = field(vent(),vent(),vent(),.16)
    mix.add('Ceiling air',diffuse*(db(-51.2)*gain(N,(.43,.47),(2.2,.16)))[:,None])

    seed('under the wing')
    def skin():
        return noise(N,18,-60,29,-12,44,-3,58,-5,68,-1,86,-4,108,-6,135,-3,
                     171,-7,216,-10,280,-12,325,-10,435,-17,625,-19,790,-26,
                     980,-30,1830,-44,3800,-80) * gain(N,(.64,.53),(3.6,.21))
    def pair(offset):
        p = 0.
        for centre in (68.6,69.04):
            ph = angle(centre+offset+drift(N,.42)*.145+drift(N,4.)*.052,R.uniform(0,TAU))
            p += (.71*np.sin(ph)+.38*np.sin(2*ph+.26)+.13*np.sin(5*ph+1.42)
                  +.048*np.sin(9*ph+.87))*gain(N,(.48,.86))
        return skin()+.265*p
    low = noise(N,21,-65,34,-13,47,-2,63,-3,79,-1,92,-6,121,-4,187,-12,
                249,-16,342,-24,810,-53,1270,-80)
    under = field(low,pair(-.14),pair(.38),.48,
                  edits([-26,-28,-19,-18,-24,-20]))
    level = edits([(-25.6,-28),-29.6,(-30.4,-32.6),-35.2,(-27.8,-29.5,-32.6),(-34,-38)])
    movement = gain(N,(.32,.59),(1.1,.15))
    under = through_floor(under)
    mix.add('Engines through floor',under*(level*movement)[:,None])

    seed('window line')
    def rush():
        return noise(N,65,-68,122,-23,216,-6,325,-4,440,-2,558,0,705,-7,910,-5,
                     1200,-9,1550,-10,2070,-11,2980,-15,3910,-22,6400,-30,11500,-62)
    side = field(rush(),rush(),rush(),.27,
                 -edits([-10,-12,-17,-18,-20,-19])+edits([-32,-32,-18,-19,-11,-22]))
    # Pressure through the skin and the thinner sound at the window seals
    # are correlated. The wall takes out the top. Its return across the
    # bore colours the surviving low mids, with the opposite pane farther
    # from the listener. Leave the other side's reflections a little later.
    wall = np.column_stack([np.convolve(z,kernel(1060),'same') for z in side.T])
    back = wall.copy()
    for ear, offset in enumerate((.09,-.15)):
        k = s((2.63+offset)/343.)
        back[k:,ear] += .23*wall[:-k,1-ear]
        j = s((.49-offset)/343.)
        back[j:,ear] += .19*wall[:-j,ear]
    leak = edits([(-.6,-6.5,-10.),(-7.,-12.,-9.),-4.,-6.,(-4.,-8.),-8.])
    side = side*leak[:,None] + back*(1.-leak[:,None])
    air = edits([(-26.1,-30.3,-35.5),(-31.5,-33.5),(-35,-38),-41.4,(-32.8,-36.2),(-38.5,-43.3)])
    side *= (air*gain(N,(.76,.71),(2.46,.46),(11.3,.14)))[:,None]
    # Air from E is briefly present at the glass, then masked by the liner.
    def top():
        return noise(N,354,-61,712,-17,1240,-7,1940,-2,3250,0,5100,-6,7600,-15,11200,-38,17300,-90)
    edge = field(top(),top(),top(),.11,-.28)
    side += edge * (air*db(-6-24*smooth((T-.24)/1.54)))[:,None]
    mix.add('Air behind liner',side)

    seed('aft cooling')
    th = angle(182.3+drift(N,.7)*.62+drift(N,5.)*.15)
    fan = noise(N,71,-72,145,-15,187,-3,299,-3,477,-8,548,-2,667,-8,885,-12,
                1350,-18,2030,-22,3500,-50,5600,-90)
    fan += (.19*np.sin(th)+.115*np.sin(th*3.+.33)+.045*np.sin(th*6))*gain(N,(.7,.85))
    fan *= gain(N,(.4,.58),(1.74,.42))
    mix.add('Aft cooling',point(norm(fan),[
        (-43,.41,.89),(-41.5,.38,.72),(-45.3,.53,.95),(-47.8,.6,.96),
        ((-36.3,-39),-.45,.68),(-47,.53,.96)]))


def motor(mix):
    seed('constant tape speed')
    # A continuously powered rotor. The nominal line persists into G. Separate
    # bearing roughness and pole harmonics share its (very small) speed errors.
    spin = angle(103.+.052*drift(N,1.04)+.095*drift(N,6.7)+.16*drift(N,27.3),.19)
    hum = (.535*np.sin(spin)+.26*np.sin(2*spin-.71)+.114*np.sin(3*spin+1.72)
           +.06*np.sin(6*spin+.4)+.033*np.sin(12*spin+1.34))
    metal = noise(N,58,-59,79,-24,99,-6,105,0,114,-12,145,-15,188,-12,209,-5,232,-15,
                  294,-11,350,-16,436,-14,627,-9,725,-18,830,-17,1290,-21,
                  2020,-25,3100,-31,4900,-39,8000,-69)
    hum *= gain(N,(.38,.46),(3.4,.21))
    rotation = angle(6.17+drift(N,1.4)*.056)
    case = .56*metal*(1+.088*np.cos(rotation)+.043*np.cos(2*rotation+.29))
    # From the slot up to the clock. Lose the line of sight to the casing,
    # keep the motor vibration transmitted by their common bolted upright.
    # Keep the rotor phase continuous on the way into the hold.
    view = smooth((T-26.88)/2.44)
    y = (hum + case*(1.-.62*view))/rms(hum+case)
    mix.add('Tape motor',point(y,[
        ((-36.5,-29.8),(.32,.12),(.66,.43)),(-38.3,.39,.79),
        ((-31.2,-31.4,-27.9),(.15,.04),(.37,.21)),
        ((-26.6,-26.2,-27.3),(.05,.015),.12),(-40.2,-.44,.89),
        ((-29.3,-28.1),(.08,.03),.39)]))


# Spectra for small, dry, mechanically excited surfaces. Only contact events
# use the modal responses below. The sliding materials have no tuned pitch.
FELT = (66,-64,122,-22,216,-6,375,0,672,-4,923,-5,1240,-9,1820,-12,
        2850,-17,4160,-21,6080,-29,9450,-50,15500,-90)
TWILL = (110,-65,233,-21,476,-7,737,-4,926,-8,1360,-6,2080,-2,2650,0,
         3800,-7,4610,-5,6460,-13,8000,-18,12200,-39,16800,-81)
STEEL = (110,-59,228,-20,435,-9,688,-6,940,-9,1490,-3,1910,-8,2920,0,
         3620,-11,4370,-7,6120,-12,8800,-17,11300,-32,15300,-65,18900,-90)
VINYL = (81,-61,144,-19,218,-6,301,-2,458,-5,634,-2,882,-9,1160,-4,1635,-7,
         2090,-4,2800,-12,3580,-9,4700,-18,5560,-17,8500,-42,11500,-82)
CAST = (63,-64,137,-13,228,-3,268,-9,346,-4,544,0,693,-6,783,-2,980,-11,
        1410,-7,1790,-13,2310,-9,2860,-19,4080,-25,6350,-40,12100,-90)
NIB = (256,-65,432,-25,731,-12,1080,-6,1570,-7,2100,-5,2610,0,3390,-2,
       4300,-9,5020,-4,6850,-10,9240,-15,11800,-28,15100,-60,18400,-95)


def lay(y, t, part):
    a = s(t)
    b = min(a + len(part),len(y))
    if b>max(a,0):
        y[max(a,0):b] += part[max(-a,0):b-a]


def rub(y, start, duration, level, surface, high=None,
        shape=(0.,1.,.8,0.), scatter=1., ripple=0.):
    """Time-varying contact pressure. Grain density follows a curved stroke.
    Level is nominal dB RMS at full contact. Head and tail always tapered.
    """
    n = s(duration)
    t = np.arange(n)/n
    contact = path(shape,t)
    travel = np.cumsum(.026+contact)
    x = noise(n,*surface)
    if high is not None:
        # The faster parts of the gesture uncover the asperities.
        x = x*(1.-.46*contact) + noise(n,*high)*(.79*contact)
    if ripple:
        x *= 1.+.32*np.cos(TAU*ripple*travel/travel[-1]+R.uniform(0,TAU))
    x *= gain(n,(7.1,1.42*scatter),(47,2.3*scatter),(194,1.75*scatter))
    lay(y,start,db(level)*x*contact*smooth(t*34)*smooth((1.-t)*34))


def modes(t, tune, hardness):
    # Damped inharmonic modes. The first few oscillations bend very slightly
    # as the contact unloads. Frequencies, e-folding times in ms, weights.
    y = np.zeros(len(t))
    for freq, ms, strength in tune:
        life = .001*ms*R.uniform(.90,1.14)
        a = TAU*freq*R.uniform(.992,1.008)
        y += (strength*R.choice((-1,1))*np.exp(-t/life)
              * np.sin(a*(t+hardness*.000021*(1-np.exp(-t/.0018)))+R.uniform(-.3,.3)))
    return y


def hit(y, at, level, tune, surface=STEEL, attack=.00032, contact=.0019, grain=.43):
    """A single contact, with independently scattered modes and excitation.
    Specify a peak, so the small number of events cannot set arbitrary headroom.
    """
    n = s(7.*max(contact,max(x[1] for x in tune)*.001))
    t = np.arange(n)/FS
    z = modes(t,tune, .00031/attack)
    z += grain*noise(n,*surface)*np.exp(-t/contact)
    z *= smooth(t/attack)*smooth((t[-1]-t)/.002)
    lay(y,at, z*(db(level)/np.max(np.abs(z))))


def scatter(y, start, length, intervals, levels, tune, surface, pressure,
            attack=.00028, contact=.0009, grain=.8):
    """An irregular series of broad, very small contact bursts."""
    t = R.uniform(0.,intervals[0])
    while t<length:
        f = np.interp(t/length,np.linspace(0,1,len(pressure)),pressure)
        if f>.04:
            hit(y,start+t,R.uniform(*levels)+20*np.log10(f),tune,
                surface,attack,contact,grain)
        t += R.uniform(*intervals)/(.46+.8*f)


def spot(mix, name, y, shot, pan, depth=.1, level=0., close=False):
    settings = [None] * 6
    settings[shot-1] = (level,pan,depth)
    mix.add(name,point(y,settings,close_pair=shot if close else None))


def cloth(mix):
    seed('pale cover')
    y = np.zeros(N)
    rub(y,.45,1.03,-38.5,FELT,TWILL,(0,.5,.86,.44,.20,.34,0),1.16)
    rub(y,1.81,.49,-42.6,TWILL,shape=(0,.88,.42,.2,0))
    spot(mix,'Drape',y,1,-.51,.77,3.4)

    seed('elbow')
    y = np.zeros(N)
    rub(y,1.14,.97,-32.6,FELT,TWILL,(0,.14,.6,1,.57,.26,.57,.14,0),1.26)
    rub(y,1.62,.36,-38.3,TWILL,shape=(0,.4,.19,.8,.44,.16,0),scatter=1.47)
    rub(y,2.24,.45,-35.0,FELT,TWILL,(0,.85,.62,.17,.2,0),1.24)
    scatter(y,1.37,.63,(.009,.043),(-39,-33),
            [(454,1.3,.42),(1513,.8,.25)],TWILL,[.1,.77,.42,.16,.6,0])
    spot(mix,'Passing cuff',y,1,(.46,.66,.28),(.18,.055,.31))


def scan_phase():
    # The change of time is straight cut picture. Cross-dissolve the two
    # different motion envelopes underneath it, never glide between speeds.
    x = smooth((T-CUT+.024)/.048)
    return TAU*(T-.302), TAU*(T-CUT+.70)/11., x


def london(mix):
    seed('sliding mirror')
    early, late, x = scan_phase()
    fast = np.sin(early)
    slow = np.sin(late)
    load = (1.-x)*fast + x*slow
    movement = (1.-x)*abs(fast) + x*abs(slow)
    # Rolling guide, faint tooth mesh, and cam pressure in the alloy box.
    # A return stroke carries less load than a forward stroke.
    pressure = (.14+.73*movement**1.63+.225*load)
    gr = noise(N,*CAST) * gain(N,(3.6,.93),(24,1.51),(95,.68))
    sw = noise(N,89,-61,164,-8,195,-3,248,-8,368,-6,460,-2,480,0,574,-7,
               700,-14,962,-6,1220,-12,1680,-17,2220,-15,3380,-32,5810,-67)
    gear = angle(315.+6.*load+1.93*drift(N,4.4)+3.2*drift(N,23))
    gearnoise = .19*np.sin(gear)+.068*np.sin(gear*2+.58)+.026*np.sin(gear*5+.26)
    # As the guide slows we can hear individual irregularities in it.
    # Its texture is fixed in space, revisited at each pass of the cam.
    depth = np.cumsum(R.uniform(-1,1,97))
    depth -= np.linspace(depth[0],depth[-1],len(depth))
    grain = np.interp(.5+.5*((1-x)*np.cos(early)+x*np.cos(late)),
                      np.linspace(0,1,len(depth)),norm(depth-depth.mean()))
    y = (pressure*gr*(1.+.14*grain)+.39*(.34+.66*movement)*sw+
         (1.-x)*gearnoise*(.80+.3*movement)+.15*x*sw)
    y *= gain(N,(.97,.64),(15.,.62))
    reference = rms(y)
    # At 1/11 speed there is much less continuous sliding hiss. Follow the
    # shoe along the same rail. A handful of tight spots now pass slowly
    # enough for us to pick out separate changes in pressure. The tiny
    # slips excite the same midrange resonances as the fast return stroke.
    position = .5+.5*np.cos(late)
    drag = np.zeros(N)
    for centre, width, height in [(.87,.022,.73),(.724,.015,.45),(.688,.020,.94),
                                   (.45,.029,.78),(.394,.014,.34),(.23,.025,.61)]:
        drag += height*np.exp(-.5*((position-centre)/width)**2)
    drag *= np.abs(slow)**.72
    body = np.convolve(sw,kernel(970),'same')
    crawl = (.39*pressure*gr*(1.+.19*grain)+(.145+.15*movement)*body
             +.15*sw*(.30+.70*movement))
    flutter = np.diff(gr,prepend=gr[0])
    # Keep this variation separate from the random stream used below
    # for the individual changes of direction.
    rail_rng = R.bit_generator.state
    crawl += drag*(.33*norm(flutter)+.53*sw)*gain(N,(14,1.3),(72,2.2))
    R.bit_generator.state = rail_rng
    y = ((1.-x)*y + x*crawl)/reference
    rail = [(242,14,1.),(453,10,.66),(779,12,.47),(1504,5.4,.26),(2601,4.3,.12)]
    # Closures are more like a softly weighted shoe changing faces than a tick.
    for i in range(14):
        t = i+.302 + R.normal(0,.0045)
        hit(y,t,R.uniform(8.8,12.5),rail,CAST,.0013,.0048,.38)
        hit(y,t+R.uniform(.009,.019),R.uniform(1.5,5.5),rail,VINYL,.00085,.0028,.43)
        hit(y,t+.502+R.normal(0,.006),R.uniform(4.,8.3),rail,CAST,.0017,.0037,.27)
    for t in (CUT+4.8,CUT+10.3,CUT+15.80):
        hit(y,t,5.8,rail,CAST,.0025,.006,.33)
    mix.add('London slide',point(y,[
        ((-33.7,-29.3,-25.8),(.25,-.16),(.55,.25)),(-37.6,.46,.69),
        ((-30.4,-33.4,-37.8),-.36,(.38,.6)),(-42.4,-.33,.63),
        (-52.1,-.46,.94),((-31.5,-31.1,-35.7,-39.8),(-.34,-.48),(.23,.36))]))

    seed('meter supply')
    # Very low mechanical panel buzz. No oscillator connected to the digits.
    p = angle(399.64+.22*drift(N,.78)+.31*drift(N,5.7))
    lam = noise(N,85,-54,145,-17,218,-8,350,-13,390,-4,402,-3,437,-14,
                692,-19,799,-6,825,-18,1116,-22,1204,-14,1310,-22,1940,-30,3580,-65)
    y = (.56*lam+.44*np.sin(p)+.28*np.sin(2*p+.52)+.065*np.sin(3*p+.24)
         +.091*np.sin(angle(400.17+.51*drift(N,.86))))
    y *= gain(N,(.31,.87),(4.1,.38))
    mix.add('Panel supply',point(norm(y),[
        ((-49,-40),.29,(.72,.36)),(-53,.49,.83),(-46.3,.28,.51),
        (-48.8,.32,.67),(-60,-.5,.93),((-43,-39.3,-43),.18,.27)]))


def paris(mix):
    seed('Paris slide and sector')
    # A softly spinning gyro stays powered. The load from the pivot is local.
    a = angle(266.4+.48*drift(N,.65)+.57*drift(N,6.1))
    gyro = noise(N,79,-57,138,-25,206,-15,264,-5,315,-11,388,-9,530,0,557,-8,
                 690,-15,803,-7,1000,-17,1620,-14,2120,-22,3090,-27,6600,-60)
    y = db(-36.7)*norm(.65*gyro+.36*np.sin(a)+.106*np.sin(2*a)+.041*np.sin(4*a+.57))
    y *= gain(N,(.93,.93),(19.3,.36))
    motion = ((4.88,1.59,-27.4),(6.68,.83,-30.),(7.63,.29,-36.2))
    rail = [(318,10,.59),(627,8,1.),(1244,7.5,.27),(2820,2.7,.21)]
    for t, duration, level in motion:
        press = (0,.17,.56,.94,.84,.62,.37,.18,0)
        rub(y,t,duration,level,CAST,VINYL,press,.68)
        n = s(duration)
        speed = path(press,np.arange(n)/n)
        g = angle(244.+117*speed+5.4*drift(n,8.3)+4.6*drift(n,30.8))
        buzz = np.sin(g)+.49*np.sin(2*g+.4)+.225*np.sin(5*g+.37)
        lay(y,t,db(level-6.8)*buzz*speed*gain(n,(6.9,1.24),(23.,.49)))
        hit(y,t+.12*duration,level+7.2,rail,VINYL,.00093,.0036,.3)
        hit(y,t+.93*duration,level+6.3,rail,CAST,.00136,.004,.27)
    mix.add('Steering carriage',point(y,[
        ((-11.,-8.8),.46,.78),((.16,2.1,.27),(-.16,.09),(.28,.15)),
        (-12.3,.6,.85),(-13.1,.6,.9),(-10.4,-.41,.82),(-14.3,.6,.86)]))

    seed('white bellows')
    y = np.zeros(N)
    hose = [(217,8,.68),(418,9,.8),(633,6,1.),(1074,4,.35),(1968,2.2,.13)]
    for t, length, folds, level in [(5.34,.73,(.02,.24,.32,.51,.79,.96),-25.8),
                                    (6.96,.41,(.11,.52,.81),-28.9)]:
        rub(y,t-.079,length+.21,level-8,VINYL,FELT,(0,.23,.87,.39,.55,.26,0),1.06)
        for frac in folds:
            ct = t+length*frac+R.uniform(-.013,.013)
            hit(y,ct,level+R.uniform(-2.,2.2),hose,VINYL,.001,.0039,.38)
            rub(y,ct-.019,.065,level-11.5,FELT,VINYL,(0,.39,.93,.45,.1,0))
        # At the end of the pull the cuff sticks for a moment. A short
        # strain excites both the vinyl lip and the air in the ribbed hose.
        k = t+.68*length
        rub(y,k,.31*length,level-11.2,VINYL,TWILL,(0,.19,.6,.35,.98,.53,.21,0),1.16)
        lip = [(396,9,.49),(938,6,.82),(1864,4,.62),(2653,2.4,.45),(3510,2,.29)]
        scatter(y,k,.32*length,(.004,.021),(level-7.5,level-1.8),lip,VINYL,
                [.06,.35,.87,.31,.98,.48,.08],.00054,.00236,.49)
    spot(mix,'Hose collar',y,2,(.22,.45),.24,5.8)


def hand(mix):
    seed('wrist')
    # A five-beat escapement, audible only very close. Different pallet faces.
    y = np.zeros(N)
    fork = [(1723,2.1,.42),(3285,1.4,.86),(5680,1.25,.66),(7530,.75,.39)]
    case = [(1328,3.1,.6),(2581,2.1,.68),(4694,1.2,.8),(7080,1.,.26)]
    for i in range(29):
        time = 8.301+i*.2 + R.normal(0,.0011)
        level = R.uniform(-27.4,-23.6)-2.6*(i%2)
        level += np.interp(time,[8.3,8.86,9.93,10.9,11.86,13.93],[-8,0,-1.7,-2.3,-9,-34])
        hit(y,time,level-3.8,fork,STEEL,.000122,.00064,.66)
        hit(y,time+R.uniform(.0022,.0039),level,case,STEEL,.00015,.00079,.47)
    spot(mix,'Watch',y,3,(-.4,-.28,-.56),(.035,.155,.45),2.3,close=True)

    seed('knurl')
    y = np.zeros(N)
    # Cloth on the underside, then the much shorter, coarser print of skin.
    rub(y,8.64,.79,-34.9,FELT,TWILL,(0,.66,.47,.86,.29,.08,0),1.14)
    rub(y,9.22,.47,-31.3,VINYL,FELT,(0,.3,1,.22,.34,0))
    grip = [(287,5.6,.66),(772,3.5,1.),(1140,4.6,.41),(2430,2.4,.24)]
    hit(y,9.421,-18.6,grip,FELT,.0011,.003,.52)
    # A short turn and a release. The knurl does not ratchet. Its ridges
    # accelerate beneath the pad and die out as the hand takes the load.
    for start,duration,level,teeth in [(9.476,1.091,-27.5,14),(10.824,.377,-32.7,4)]:
        pr = (0.,.32,.81,.93,.58,.54,.46,.11,0.)
        rub(y,start,duration,level,VINYL,TWILL,pr,.96,teeth)
        for j in range(teeth):
            loc = (j+.5+R.uniform(-.14,.14))/teeth
            loc = np.arccos(1.-2.*loc)/np.pi
            q = np.interp(loc,np.linspace(0.,1.,len(pr)),pr)
            hit(y,start+loc*duration,level+R.uniform(1.8,7.8)+20*np.log10(q),
                grip,VINYL,.00060,.0027,.71)
        rub(y,start+.27*duration,.71*duration,level-5.1,CAST,FELT,
            (0,.19,.49,.87,.39,.8,.12,0),1.03)
    rub(y,11.207,.495,-35.1,FELT,TWILL,(0,.25,.76,.3,.13,.3,0),1.22)
    spot(mix,'Thumb and knurl',y,3,(-.19,-.065,-.11),(.12,.045,.29),close=True)

    seed('control lead')
    y = np.zeros(N)
    rub(y,10.265,1.45,-32.8,VINYL,CAST,(0,.25,.32,.6,.45,.79,1,.21,.13,0),.92)
    # A loop of sheathed cable comes under tension. Short increments of
    # static friction, a flexing ferrule and a soft return through the strap.
    lug = [(172,14,.87),(376,13,.92),(730,8,.34),(1717,3,.28)]
    scatter(y,10.76,.64,(.013,.055),(-29.,-23.7),lug,VINYL,[0,.69,.32,.44,.98,.21,0],
            .0012,.0033,.45)
    n = s(.54)
    t = np.arange(n)/FS
    strain = knots(t,[(0,0),(.15,.45),(.19,.18),(.272,.94),(.382,.56),(.41,.14),(.54,0)])
    b = angle(253+95*strain+drift(n,37)*11.+drift(n,162)*6.)
    lay(y,10.783,db(-34.)*strain*(np.sin(b)+.53*np.sin(2*b+.3)+.37*np.sin(4*b-.6))
        *gain(n,(18.,2.5),(66,1.6)))
    hit(y,11.249,-17.35,lug,VINYL,.0014,.0048,.36)
    hit(y,11.265,-24.2,[(436,18,.75),(873,14,.37),(1372,13,.26)],CAST,.00072,.0017,.21)
    rub(y,11.63,.323,-38.1,VINYL,FELT,(0,.57,.68,.21,0))
    # The sheath creeps in the ferrule twice before the stop bears weight.
    # Small slips come closer together as the free length runs out. Leave
    # the pitch of the collar independent of the bending of the lead.
    state = R.bit_generator.state
    lip = [(743,4.8,.46),(1331,3.7,.68),(2186,2.6,1.),(3475,1.9,.55)]
    for at,length,level in [(10.852,.112,-28.4),(11.038,.2,-25.5)]:
        u = 0.
        while u < 1.:
            level_at_u = level + R.uniform(-2.,2.) + 7.*np.log10(.08+u)
            hit(y,at+length*u,level_at_u,lip,VINYL,.00042,.0018,.38)
            u += R.uniform(.007,.026)*(1.34-.77*u)/length
    hit(y,11.2508,-19.7,lip,VINYL,.00051,.002,.43)
    R.bit_generator.state = state
    spot(mix,'Control lead',y,3,(-.16,-.41,-.52),(.34,.12,.29),close=True)


def chart(mix):
    seed('chart')
    fast, slow, x = scan_phase()
    # A lightly damped arm hunting around its trace. The paper advances even
    # when the arm is still. The pen samples new paper in proportion to path
    # length, so fast strokes lift both pitch and pressure of the scratch.
    # Blend the two actual velocities, so a jump of position across the
    # time cut cannot itself make a stroke on the paper.
    lateral = -TAU*((1-x)*np.sin(fast+.36)+x*np.sin(slow+.36)/11.)
    hunt = .26*drift(N,4.73)+.085*drift(N,13.46)+.012*drift(N,48.4)
    speed = np.hypot(1.36, lateral+np.gradient(hunt)*FS)
    speed = np.tanh(speed/9.95)
    v = np.cumsum(.155+.835*speed)
    v /= max(1.,v[-1]/(N-1))
    texture = noise(N,*NIB)
    scrub = np.interp(v,np.arange(N),texture)
    y = scrub*speed**1.34*gain(N,(7.4,1.2),(54,2.36),(352.,2.12))
    # Pencil-thin steel guide vibration and the dry sound of paper winding.
    spring = noise(N,161,-68,338,-23,616,-6,798,-13,1081,-3,1226,0,1291,-10,
                   1620,-16,2190,-7,3040,-24,3650,-14,5510,-35,9170,-70)
    y += .28*spring*speed*gain(N,(12,1.86),(61,1.14))
    roller = noise(N,62,-57,142,-11,220,-6,327,-1,370,0,417,-7,545,-17,690,-11,
                   845,-14,1190,-18,2330,-22,3850,-30,6410,-40,10700,-71)
    y += (.28*roller+.079*noise(N,*TWILL))*gain(N,(.91,1.17),(14,.85))
    # A little wrinkle passes the pressure bar as the wrist withdraws.
    rub(y,11.542,.62,-4.5,FELT,TWILL,(0,.69,.22,.97,.4,.16,0),1.07)
    rub(y,12.312,.29,-6.2,TWILL,NIB,(0,.29,.78,.48,.08,0),1.36)
    # The forearm masks the point of the pen during the last correction.
    # Its withdrawal exposes the scratch before the wrinkle arrives.
    arm = knots(T,[(10.27,0.),(10.76,.72),(11.15,1.),(11.50,0.)])
    y += .49*arm*(np.convolve(y,kernel(950),'same')-y)
    mix.add('Chart and nib',point(norm(y),[
        ((-48.,-40.),.31,.59),(-54,.54,.94),
        ((-39.6,-38.1,-38.8,-33.4,-30.7,-38.2),(.31,.45,.29),(.22,.095,.34)),
        ((-41.,-45.5),.47,.63),(-61,-.59,.96),((-43,-48),.38,.51)],close_pair=3))


def reels(mix):
    seed('oxide path')
    # A steel guide and the running edge of the tape make a small, quite
    # directional noise just inside the slot.
    surface = noise(N,172,-68,304,-27,607,-15,809,-10,1150,-10,1330,-6,2020,-2,
                    2490,-7,3200,-2,4650,-7,5280,-7,6550,-12,8180,-24,13430,-60,16310,-90)
    wrap = noise(N,97,-66,218,-12,467,-6,628,0,711,-4,1036,-2,1390,-10,1815,-7,
                 2900,-21,4900,-28,6850,-43,10900,-90)
    roller = angle(4.03+drift(N,.82)*.044+drift(N,4.67)*.062)
    grit = surface*(.92+.054*np.cos(roller))*gain(N,(1.2,.8),(9.,.89),(128,1.75))
    y = (.43*grit+.6*wrap*(1.+.082*np.cos(roller+.97))*gain(N,(1.6,.73),(23,1.11)))
    # Small changes in contact, with no edit or interruption of the tape.
    for t,l,amp in [(13.31,.46,-3.3),(15.79,.59,-2.7),(17.33,.21,-4.6),
                    (18.54,.66,-2.9),(20.09,.26,-3.5)]:
        rub(y,t,l,amp,VINYL,NIB,(0,.53,.28,.79,.31,.14,0),.95)
    mix.add('Tape at guides',point(norm(y),[
        (-49,.26,.73),(-56,.51,.97),((-47.5,-45,-35.7),(.12,.015),(.62,.24)),
        ((-36.3,-36.9,-37.1),(-.1,.065),.12),(-59.8,-.51,.98),(-46.,.08,.69)]))

    # Both rotating flanges reflect sound from the same strip of tape.
    # Wavelengths longer than the openings diffract around the metal.
    # Only the upper part of the noise is strongly shadowed by a spoke.
    fine = norm(grit-np.convolve(grit,kernel(1720),'same'))
    samples = np.arange(N,dtype=float)
    for name, side, r1, r2, phase in [('Supply reel',-1,.105,.088,1.3),
                                      ('Take-up reel',1,.058,.082,-1.7)]:
        seed(name)
        # Film time jumps F343/344. No rate ramp and no sample splice on
        # either bearing. Dissolve only the aperture/load functions.
        spin1 = phase + .1905*T/r1
        spin2 = phase + side*.89 + .1905*(T-CUT)/r2
        x = smooth((T-CUT+.024)/.048)
        def colour(th):
            # One eccentricity per turn and five broad openings, slightly
            # unequal. The flange filters the sound from inside the slot.
            wobble = .26*np.cos(th+.27) + .07*np.cos(2*th-.3)
            air = (.075*np.sin(5*th+phase)+.026*np.sin(10*th+phase))*(1+wobble)
            return 1.+wobble+air
        load = ((1-x)*colour(spin1)+x*colour(spin2))*gain(N,(1.18,.86),(5.8,.51))
        brush = noise(N,117,-58,243,-16,354,-11,551,-6,803,-11,1109,-3,1499,-9,
                      1941,-2,2192,-6,2510,-4,3780,-14,4500,-15,6600,-27,11000,-70)
        race = noise(N,55,-63,98,-16,124,-8,169,-3,225,-11,270,-1+side*2,321,-7,391,0,464,-3,
                     555,-10,646+side*55,-6-side*3,830,-9,1340,-15,1920,-27,3610,-37,5450,-69)
        vibration = angle(236.45+side*1.87+drift(N,2.17)*2.6+drift(N,27.)*1.39)
        y = ((1.+.38*(load-1.))*race + (.35+.046*side)*load**1.23*brush
             +.17*np.sin(vibration)*load)
        y *= gain(N,(.57,.44),(19.2,.57))
        # A thin band from the moving tape escapes between the spokes.
        # The two sides have different incidence at the aperture. Let the
        # left edge emerge as we come down to it, then hear the right.
        def flange(th):
            # Vary excess path length with the point on the moving rim.
            # Render both paths at the time cut, with no sweep of the delay.
            sector = 5*th+phase
            distance = .167+.041*side+.038*np.cos(th+.35)+.012*np.sin(sector+.8)
            fine_return = np.interp(samples-distance*(FS/343.),samples,fine)
            opening = .225+.775*(.5+.5*np.sin(sector))**1.15
            return opening, opening*fine_return
        early_open, early_return = flange(spin1)
        late_open, late_return = flange(spin2)
        aperture = (1.-x)*early_open+x*late_open
        reflection = (1.-x)*early_return+x*late_return
        edge = noise(N,420,-72,980,-30,1420,-17,1940+side*190,-3,2260+side*190,0,
                     2580+side*190,-13,3780,-15,4400,-9,5530,-20,9860,-70)
        y += (.51*edge*aperture+.365*reflection)*load*gain(N,(7.1,1.28),(52.,1.56))
        close = (-32.1,-29.25,-34.6,-32.3,-33.8) if side<0 else (-34.7,-35.2,-30.1,-33.9,-33.4)
        mix.add(name,point(norm(y),[
            (-47.5,.16*side+.26,.71),(-54.,.49,.96),
            ((-46.1,-44.6,-34.8+side*.86),(.16*side,.44*side),(.56,.2)),
            (close,(.62*side,.71*side),.125),
            (-59.,-.43,.94),(-45.8,.24*side,.67)]))


def camera(mix):
    # The selector stop and the shutter live on the same metal box. A short,
    # repeatable response of its plates, driven by each moving part. Use two
    # different coupling strengths. Most of the selector already strikes the
    # body, whereas the small curtain stops are inside the enclosure.
    body = [(146,32,.39),(212,26,1.),(347,20,.72),(614,14,.82),
            (766,17,.55),(1498,9,.38),(2165,6,.27)]
    def housing(signal, amount):
        t = np.arange(s(.158))/FS
        h = sum(amp*np.exp(-t/(.00073*life))*np.sin(TAU*freq*t)
                for freq,life,amp in body)
        h *= smooth(t/.00065)*smooth((t[-1]-t)/.004)
        return signal + amount*np.convolve(signal,h,'full')[:len(signal)]/np.linalg.norm(h)

    seed('foam and gimbal')
    y = np.zeros(N)
    # A small tilt at the padded supports. The spring in the pull of the
    # control lead follows it by a fraction of a second.
    pivot = [(164,25,1.),(316,17,.78),(533,14,.42),(1409,7,.23)]
    rub(y,21.29,1.34,-29.4,FELT,CAST,(0,.11,.56,.94,.49,.64,.32,.25,0),.87)
    rub(y,21.78,.63,-34.8,VINYL,FELT,(0,.7,.27,.52,.2,0),1.31)
    hit(y,21.683,-22.1,pivot,FELT,.0027,.0083,.41)
    hit(y,22.426,-24.6,pivot,CAST,.0018,.005,.27)
    spot(mix,'Padded gimbal',y,5,(.03,-.06),(.21,.36))

    seed('gimbal cable')
    y = np.zeros(N)
    rub(y,21.795,1.06,-32.6,VINYL,TWILL,(0,.28,.42,.76,.38,.56,.22,0),1.13)
    tie = [(369,7,.63),(833,5,.67),(1631,4,.47),(2510,3,.35)]
    scatter(y,22.15,.58,(.026,.11),(-29,-24.5),tie,VINYL,[.4,.86,.2,.59,.88,.16,0],
            .00081,.0025,.38)
    rub(y,22.67,.47,-36.3,CAST,VINYL,(0,.2,.47,.68,.22,0),1.29)
    hit(y,22.845,-21.1,tie,VINYL,.00079,.004,.48)
    spot(mix,'Gimbal cable',y,5,(-.26,-.46,-.33),.26)

    seed('select six by six')
    y = np.zeros(N)
    # A manually turned sector, a brief loading of the indexing spring,
    # then one substantial low stop. Leave half a second after seating.
    seat = (602-1)/FPS
    fork = [(351,13,.64),(651,12,.82),(983,7,.56),(2118,6,.31),(3583,3.1,.27)]
    rub(y,23.472,.399,-34.1,FELT,TWILL,(0,.21,.91,.47,.39,0),1.25)
    hit(y,23.859,-20.25,body,CAST,.0017,.0049,.49)
    hit(y,23.882,-23.7,fork,STEEL,.00067,.0018,.32)
    rub(y,23.87,1.17,-27.3,CAST,VINYL,(0,.22,.37,.64,.92,.79,.52,.37,.22,.48,0),.75,8.7)
    rub(y,24.443,.61,-32.6,VINYL,STEEL,(0,.47,.19,.33,.66,.39,1.,.34,0),.75)
    scatter(y,24.37,.59,(.022,.048),(-31.,-25.8),fork,CAST,[.21,.67,.47,.31,.24,.7,1.],
            .0012,.0026,.38)
    # Face of the detent rides over the shoulder, then drops into the recess.
    hit(y,seat-.069,-23.,fork,VINYL,.0012,.0036,.4)
    hit(y,seat-.021,-18.2,fork,CAST,.00076,.0028,.44)
    hit(y,seat,-11.3,body,CAST,.00066,.0047,.52)
    hit(y,seat+.0087,-15.5,fork,STEEL,.00043,.0021,.4)
    hit(y,seat+.025,-21.7,body,CAST,.0011,.00275,.32)
    hit(y,seat+.062,-28.9,[(459,27,.6),(992,29,.42),(1973,18,.31)],CAST,.0017,.002,.28)
    a,b = s(23.4),s(25.6)
    y[a:b] = housing(y[a:b],.035)
    spot(mix,'Selector and index',y,5,(.08,.17,.26),(.51,.35,.15))

    seed('shutter')
    # Within F727, one release with two curtain arrests a sixtieth apart.
    # There is no winding stroke. Favour the direct arrival in the edit.
    t0 = RELEASE / FS
    y = np.zeros(N)
    shoe = [(323,6,.82),(641,7.2,1.),(1227,4.6,.59),(1921,3.6,.7),
            (3603,2.4,.3),(5280,1.7,.21)]
    gate = [(486,5,.51),(969,4.7,.58),(1530,3.1,.91),(2458,2.6,.67),
            (3340,2.1,.42),(5990,1.73,.31)]
    hit(y,t0+.00064,-6.15,gate,STEEL,.00018,.00096,.86)
    rub(y,t0+.00155,.021,-14.,VINYL,STEEL,(0,.88,.57,.26,.42,.28,.36,0),.54)
    # The shutter, like every other stem, passes through the 600 ms fade.
    # These gains are pre-fade, before the last 13-22 dB of attenuation.
    hit(y,t0+.00477,2.6,shoe,STEEL,.00022,.00166,.90)
    hit(y,t0+.00710,-4.2,gate,STEEL,.000128,.0015,.67)
    hit(y,t0+.00477+1/60,4.9,gate,STEEL,.000156,.0018,.72)
    hit(y,t0+.02368,.42,shoe,CAST,.00034,.00238,.71)
    hit(y,t0+.02930,-6.68,shoe,VINYL,.00057,.0026,.36)
    y[RELEASE:] = housing(y[RELEASE:],.155)
    # Down the aisle from the camera to the guard. First returns from
    # the liner on each side, in addition to the general cabin response.
    direct = y[RELEASE:]
    edges = np.convolve(direct,kernel(3050),'same')
    for across,level in [(1.53,.18),(3.73,.22)]:
        extra = math.hypot(5.,across)-5.
        k = s(extra/343.)
        direct[k:] += level*edges[:-k]
    spot(mix,'Shutter',y,6,.21,.36,2.63)


def dbfs(amplitude):
    return 20.*np.log10(max(float(amplitude),1.e-15))


def peak(x):
    return np.abs(x).max()


def bands(x):
    """Percent of the two channels' energy. No L/R cancellation in the FFT."""
    e = np.sum(abs(np.fft.rfft(x,axis=0))**2,axis=1)
    e[0] *= .5
    if len(x)%2 == 0:
        e[-1] *= .5
    hz = np.fft.rfftfreq(len(x),1./FS)
    j, k = np.searchsorted(hz,200.), np.searchsorted(hz,2000.,'right')
    return 100*np.array([e[:j].sum(),e[j:k].sum(),e[k:].sum()])/np.sum(e)


def interp_peak(x):
    """Extra headroom check by fourfold windowed sinc interpolation."""
    top = peak(x)
    taps = np.arange(-24,25)
    for d in (.25,.5,.75):
        h = np.sinc(taps-d)*np.kaiser(len(taps),8.)
        for ear in x.T:
            top = max(top,peak(np.convolve(ear,h/h.sum(),'same')))
    return top


def report(x, stems, shutter_rms):
    """Meter unpacked PCM and linear mix contributions, and update the notes."""
    def row(*cells):
        lines.append('| '+' | '.join(str(v) for v in cells)+' |')

    def header(*cells):
        row(*cells)
        row('---',*['---:']*(len(cells)-1))

    def stat(name, y):
        r = np.corrcoef(y.T)[0,1]
        assert -.2 < r < .9
        row(name,f'{dbfs(peak(y)):.2f}',f'{dbfs(rms(y)):.2f}',f'{r:.3f}',
            *[f'{v:.2f}%' for v in bands(y)])

    mark = '## Measurements'
    notes = OUT/'SOUNDNOTES.md'
    intro = notes.read_text(encoding='utf8').split(mark)[0].rstrip() if notes.exists() else ''
    lines = [intro,'',mark,'']
    put = lines.append
    put(f'`ambience.wav` runs **{len(x)/FS:.3f} s** at {FS:,} Hz. '
        f'There are **{len(x):,} stereo sample frames** ({x.size:,} signed 16-bit PCM samples). '
        'Each picture frame occupies 2,000 sample frames. The final 16 sample frames '
        'complete the requested millisecond duration after the 727th frame.')
    put('')
    true = interp_peak(x)
    assert true < db(-3.)
    put(f'Peak is the highest absolute sample on either side, relative to 32,768. '
        'RMS averages the squares of both channels. All mix results below come from '
        'decoding the 16-bit WAV. A separate 4× interpolated peak estimate is '
        f'**{dbfs(true):.2f} dBFS**. Left and right RMS are {dbfs(rms(x[:,0])):.2f} '
        f'and {dbfs(rms(x[:,1])):.2f} dBFS. The mono average is {dbfs(rms(x.mean(axis=1))):.2f} dBFS.')
    put('')
    put('L/R is zero-lag Pearson correlation. Spectral percentages sum the squared Fourier '
        'amplitudes of both channels, including the band edges in the middle band. '
        'Rounding can shift a total by 0.01%.')
    put('')
    header('Span','Peak dBFS','RMS dBFS','L/R','Below 200 Hz','200 Hz–2 kHz','Above 2 kHz')
    stat('Whole file',x)
    for j,(a,b) in enumerate(zip(EDGES,EDGES[1:]),1):
        stat(f'S{j}',x[a:b])

    put('\n### Layer RMS by shot\n')
    put('Values in dBFS include stereo placement, reflections, the crossfades, fades and overall gain, '
        'measured before dither and rounding. The denominator is the full shot duration even for a brief contact. '
        'A dash means the source is absent.')
    put('')
    header('Part',*[f'S{i}' for i in range(1,7)])
    for label,v in stems.items():
        row(label,*['—' if z==0 else f'{dbfs(z):.1f}' for z in v])
    span = 20*np.log10(np.max(list(stems.values()),axis=0)/stems['Ceiling air'])
    assert span.min()>=20. and span.max()<=30.
    put('')
    put(f'Across these shots the ceiling bed sits {span.min():.1f}–{span.max():.1f} dB '
        'below the loudest layer in each shot. The engines lead in S1–S3 and S5. The motor leads in S4 and S6. '
        'The selector seats at F602. During F727 the shutter alone measures '
        f'{dbfs(shutter_rms):.2f} dBFS RMS. '
        f'The largest sample in the whole file falls at {(np.abs(x).argmax()//2)/FS:.6f} s.')
    put('\n### Edit checks\n')
    put('The opening fade lasts 400 ms. The 600 ms closing fade has a second slope '
        'in its last 54 ms to carry the shutter and taper its tail. Both ends reach zero. '
        'Each perspective change uses a 48 ms raised-cosine crossfade centred on the frame cut.')
    put('')
    put('Largest jump is the maximum absolute difference between adjacent samples in the same '
        'channel, over both channels within ±100 ms. The last column examines just the '
        'pair straddling the edit. FS means a fraction of full scale.')
    put('')
    header('Cut','Time (s)','Sample frame¹','Max jump (PCM)','Max jump (FS)','dBFS','Side','At cut (FS)')
    for j,k in enumerate(EDGES[1:-1],1):
        win = np.abs(np.diff(x[k-s(.100):k+s(.100)+1],axis=0))
        m = win.max()
        row(f'S{j} → S{j+1}',f'{k/FS:.6f}',f'{k:,}',round(m*32768),f'{m:.7f}',f'{dbfs(m):.2f}',
            'LR'[win.argmax()%2],f'{peak(x[k]-x[k-1]):.7f}')
    put('\n¹ Zero-based index of the first stereo frame after the cut.')
    put('\n### Levels by second\n')
    header('Seconds','Peak dBFS','RMS dBFS','L/R')
    for a in range(0,N,FS):
        b = min(a+FS,N)
        part = x[a:b]
        row(f'{a/FS:g}–{b/FS:g}',f'{dbfs(peak(part)):.2f}',f'{dbfs(rms(part)):.2f}',
            f'{np.corrcoef(part.T)[0,1]:.3f}')
    put('')
    put('Rebuild with `python -m film audio --work out`. '
        'The program uses seeded NumPy synthesis, writes the WAV and refreshes these measurements. '
        'Levels are measured on the generated samples.')
    tmp = OUT/'.soundnotes.part'
    tmp.write_text('\n'.join(lines)+'\n',encoding='utf8')
    tmp.replace(notes)
    print(f'Peak {dbfs(peak(x)):.2f} dBFS. RMS {dbfs(rms(x)):.2f} dBFS. '
          f'Correlation {np.corrcoef(x.T)[0,1]:.3f}. Wrote {notes.name}.')


def main():
    bus = Mix()
    aircraft(bus)
    motor(bus)
    cloth(bus)
    london(bus)
    paris(bus)
    hand(bus)
    chart(bus)
    reels(bus)
    camera(bus)
    report(*bus.write())


if __name__=='__main__':
    main()
