"""Houston, scene H. Run with python3.11 sound.py.
Append --report to refresh the measurement section in SOUNDNOTES.md.

All synthesis is local. The rooms, transducers and switch are approximations,
timed to the film's 24 fps shot contract. All levels in this file are dBFS,
using 1.0 for full scale and RMS over both channels unless marked peak.
"""
from pathlib import Path
import os
import sys
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
SR = 48000
FRAME = SR // 24
POINTS = np.cumsum([0, 61, 62, 87]) * FRAME
SAMPLES = int(POINTS[-1])
HALF = int(.024 * SR)         # 48 ms centred on a cut
PAD = int(.62 * SR)           # handle for tails and filter settling
TAU = 2 * np.pi


def at(frame):
    return (frame - 1) * FRAME / SR


def rms(x):
    return np.sqrt(np.mean(x*x))


def gain(db):
    return 10.0 ** (db/20.0)


def set_rms(x, db):
    return x * (gain(db) / rms(x))


def ease(x):
    u = np.clip(x, 0, 1)
    return u*u*(3 - 2*u)


def gate(t, a, b, c, d):
    return ease((t-a)/(b-a)) * ease((d-t)/(d-c))


def soft_random(rng, t, seconds):
    """Unit-ish, rounded aperiodic fluctuations with unequal knot spacing."""
    count = int(2.2*(t[-1]-t[0])/seconds) + 8
    s = t[0] - seconds + np.cumsum(rng.uniform(.54, 1.49, count)*seconds)
    vals = rng.normal(size=count)
    i = np.clip(np.searchsorted(s, t) - 1, 0, count-2)
    k = ease((t-s[i]) / (s[i+1]-s[i]))
    return vals[i]*(1-k) + vals[i+1]*k


def noise(rng, n, spectrum):
    """Filtered turbulence. Control points (Hz, dB per octave of bandwidth).
    Draw independent complex amplitudes, then trim the extra FFT handle.
    """
    length = 1 << int(n + min(n//8, 4096) - 1).bit_length()
    f = np.fft.rfftfreq(length, 1/SR)
    freq, db = np.asarray(spectrum).T
    f[0] = 1e-3
    level = np.interp(np.log(f), np.log(freq), db, left=-110, right=-110)
    z = rng.standard_normal(len(f)) + 1j*rng.standard_normal(len(f))
    z *= gain(level)/np.sqrt(f)
    z[0] = 0
    return set_rms(np.fft.irfft(z)[:n], 0)


def locate(mono, pos, lag=True):
    """Constant power, with a small interaural delay on the far ear."""
    # Restrict the delay to preserve the telephone band on a mono fold.
    shift = int(round(abs(pos) * .00015 * SR)) if lag else 0
    far = np.roll(mono, shift) if shift else mono
    l, r = (far, mono) if pos > 0 else (mono, far)
    return np.column_stack((l * np.sqrt(1-pos), r * np.sqrt(1+pos)))


def wash(rng, t, curve, side, direct):
    """A localised grille over a diffuse uncorrelated field."""
    mid = locate(noise(rng, len(t), curve), side)
    space = np.column_stack([noise(rng, len(t), curve) for _ in range(2)])
    return np.sqrt(direct) * mid + np.sqrt(1-direct) * space


def rotor(rng, t, shaft, harmonics, drift, with_phase=False):
    """A shaft and its partials, with slippage and small load variations."""
    speed = shaft + drift*(soft_random(rng, t, .38)
                           + .18*soft_random(rng, t, .064))
    phase = np.cumsum(speed)*(TAU/SR)
    y = np.zeros_like(t)
    for partial, level in harmonics:
        y += gain(level) * np.sin(partial*phase + rng.uniform(0, TAU))
    y = set_rms(y, 0)
    return (y,phase) if with_phase else y


class View:
    """Local time is zero at the first frame. Never fade either film edge."""

    def __init__(self, shot, layers):
        self.i = shot
        start, end = POINTS[shot:shot+2]
        self.t = np.arange(-PAD, end - start + PAD)/SR
        a, b = max(0, start - HALF), min(SAMPLES, end + HALF)
        self.dst = slice(a, b)
        self.src = slice(PAD + a - start, PAD + b - start)
        self.play = slice(PAD, -PAD)
        self.fader = np.ones((b-a, 1))
        theta = ease((np.arange(2*HALF)+.5)/(2*HALF))*np.pi/2
        if start:
            self.fader[:2*HALF, 0] = np.sin(theta)
        if end < SAMPLES:
            self.fader[-2*HALF:, 0] = np.cos(theta)
        self.layers = layers

    def random(self, source):
        return np.random.default_rng([19690720, self.i, source])

    def add(self, name, x, db=None):
        if db is not None:
            x = x * (gain(db)/rms(x[self.play]))
        if name not in self.layers:
            self.layers[name] = np.zeros((SAMPLES, 2))
        self.layers[name][self.dst] += x[self.src] * self.fader
        return x


def plenum():
    # One uninterrupted return path deep in the building, even through
    # the elided seconds. Only its perspective changes.
    rng = np.random.default_rng(196907201510)
    t = np.arange(-PAD, SAMPLES + PAD)/SR
    x = wash(rng, t, [(19,-75),(35,-17),(48,-8),(78,0),(110,-5),(158,-2),
                      (281,-12),(535,-16),(1110,-22),(4400,-50)], 0, .54)
    db = np.full_like(t, -55.0)
    for cut, change in zip(POINTS[1:-1], [1.0, -1.8]):
        db += change * ease((t*SR - cut + HALF)/(2*HALF))
    return (x * gain(db + .68*soft_random(rng,t,.73))[:,None])[PAD:-PAD]


def ventilation(v):
    """Ceiling vanes. A different, much nearer outlet in the gallery."""
    t, i, rng = v.t, v.i, v.random(1)
    side = [-.45, .225, -.51][i]
    bass = wash(rng, t, [(23,-50),(38,-11),(52,-6),(82,-2),(117,-5),
                         (155,0),(234,-2),(392,-5),(570,-15),(1250,-55)], side*.6, .53)
    rush = wash(rng, t, [(116,-64),(245,-12),(394,-6),(560,-2),(675,-4),
                         (905,-1),(1230,-4),(1920,-7),(2840,-11),(4850,-22),
                         (7600,-40),(11000,-70)], side, [.42,.50,.23][i])
    bass *= gain(soft_random(rng,t,.65)*.89)[:,None]
    rush *= gain(soft_random(rng,t,.27)*.76 + soft_random(rng,t,.048)*.33)[:,None]
    if i == 1:
        # A lull at the grille leaves the darker air under the last lean.
        rush *= gain(-2.75*ease((t-at(43))/.39))[:,None]
    # Low, broad blade-pass resonance heard through several bends.
    vane = noise(rng, len(t), [(51,-54),(83,-22),(95,0),(102,-15),
                               (132,-21),(190,-7),(210,-23),(330,-50)])
    y = bass + [.72,.91,.50][i]*rush + .26*locate(vane,side*.5)
    return v.add("Ceiling air", y, [-33.7,-33.0,-36.2][i])


def consoles(v):
    """Cooling fans in perforated housings and transformer laminations."""
    t, i, rng = v.t, v.i, v.random(2)
    near = [.68, .13, .96][i]
    side = [.40, -.23, .24][i]
    motor = wash(rng,t,[(30,-60),(62,-18),(101,-7),(142,-2),(163,-6),
                       (214,0),(289,-7),(373,-3),(542,-6),(870,-15),
                       (1430,-27),(2700,-60)], side, .27+.41*near)
    teeth = wash(rng,t,[(183,-49),(423,-13),(640,-6),(876,-2),(1090,-7),
                        (1440,-3),(2190,-6),(3200,-7),(4300,-9),
                        (6500,-18),(9000,-32),(12000,-68)], side, .24+.34*near)
    fan, angle = rotor(rng,t,[28.77,28.84,28.43][i],
                       [(2,-6),(5,0),(10,-6),(15,-12),(25,-20)],.056,True)
    # Five blades sweep a grille. One blade passes a little closer.
    buffeting = .05*np.sin(5*angle) + .102*np.sin(angle) - .054*np.cos(2*angle+1.17)
    teeth *= (1 + near*buffeting)[:,None]
    other = rotor(rng,t,29.13,[(2,-5),(5,0),(10,-4),(15,-12)],.067)
    line = rotor(rng,t,59.99,[(1,-5),(2,0),(3,-14),(4,-9),(6,-15),(8,-22),(12,-26)],.009)
    if i == 2:
        # The writing shelf screens the grille. Low fan pressure gets
        # around it more easily than the hiss from the perforations.
        teeth *= .83
    y = (motor + (.24 + .5*near)*teeth*gain(.8*soft_random(rng,t,.24))[:,None]
         + (.12 + .20*near)*locate(fan,side)
         + .19*locate(other,-.48)
         + (.18 + .18*near)*locate(line,side*.65, False))
    y *= gain(.59*soft_random(rng,t,.41) + .18*soft_random(rng,t,.041))[:,None]
    return v.add("Console banks", y, [-32.5,-39.0,-31.45][i])


def plot_drive(t, rng):
    """Friction transmitted through a loaded carriage behind the screen."""
    # The cross steps to its next fix on f36. At 15 m the drive reaches
    # the camera about one frame later. Pressure rises as the guide binds.
    k = t - at(36) - 15/343
    speed = gate(k, -.142, -.073, -.054, .016)
    pressure = .72 + .62*gate(k, -.069, -.027, -.014, .021)
    # Many unequal contacts excite the same small group of panel modes.
    # Thin them out as the carriage slows instead of pitching down the case.
    force = np.zeros_like(t)
    ix = rng.random(len(t)) < (1370/SR)*speed
    force[ix] = rng.choice([-1,1],ix.sum()) * gain(rng.uniform(-3,3,ix.sum()))
    case = modes(np.arange(3500)/SR, [
        (289,.17,.012), (462,.44,.0081), (738,.60,.0048),
        (923,.42,.0032), (1291,.19,.0021)], .00062)
    rub = convolve(force*pressure, case)
    hiss = noise(rng,len(t),[(158,-45),(362,-8),(516,0),(857,-3),
                              (1310,-11),(2120,-34),(3280,-64)])
    x = rub + .40*hiss*speed*pressure
    field = in_room(x,rng,.05,-.5)
    return field / rms(field[(k>-.097)&(k<.022)])


def projectors(v):
    if v.i == 2:
        return
    t, i, rng = v.t, v.i, v.random(3)
    air = wash(rng,t,[(49,-58),(103,-17),(158,-11),(237,-4),(361,-6),(470,-1),
                      (621,-7),(840,-9),(1110,-13),(1490,-15),(2450,-30),
                      (3800,-56)], [.13,.21][i], [.33,.16][i])
    drives = np.zeros_like(air)
    for side, rpm in zip([-.44,.09,.53],[1728,1743,1760]):
        drives += locate(rotor(rng,t,rpm/60,[(4,-8),(8,0),(16,-5),(24,-14)],.041),side)
    y = air*gain(soft_random(rng,t,.45)*.63)[:,None] + .162*drives
    if i == 0:
        y += .86*plot_drive(t,rng)
    else:
        y[:,0] = convolve(y[:,0],np.hanning(23)/11)
        y[:,1] = convolve(y[:,1],np.hanning(23)/11)
    v.add("Rear projection", y, [-34.0,-46.0][i])


def convolve(x, h):
    """Linear convolution, retaining input length (including handles)."""
    n = 1 << int(len(x)+len(h)-2).bit_length()
    return np.fft.irfft(np.fft.rfft(x, n)*np.fft.rfft(h, n), n)[:len(x)]


def in_room(x, rng, side, wet_db, desk=False):
    """Stereo early reflections and a darker diffuse tail.

    wet_db is reflected/direct energy in dB. The wet stem is normalised
    separately so an impulse and a continuous sound can use the same space.
    """
    t = np.arange(int(.54*SR))/SR
    ir = np.zeros((len(t), 2))
    # Short paths via the shelf, scope and adjacent cabinets, longer ones
    # to the suspended ceiling and gallery. Distances are path differences.
    paths = [(.28,.75),(.63,-.47),(1.44,.35)] if desk else []
    paths += [(2.59,.41),(4.83,-.31),(7.36,.26),(9.71,.21),(13.8,-.18),(17.5,.14)]
    for distance, level in paths:
        when = int(distance*rng.uniform(.9,1.1)/343 * SR)
        az = rng.uniform(-.85,.85)
        delay = int(SR * .00053*az)
        ir[when + max(delay, 0), 0] += level*np.sqrt(1-az)
        ir[when + max(-delay, 0), 1] += level*np.sqrt(1+az)
    for c in (0,1):
        # A little absorption at each bounce.
        ir[:,c] = convolve(ir[:,c], np.array([.08,.21,.29,.22,.13,.07]))
        low = noise(rng,len(t),[(40,-50),(105,-6),(255,0),(630,-1),(1600,-20),(3700,-62)])
        high = noise(rng,len(t),[(430,-50),(1000,-4),(1640,0),(3950,-6),(7100,-22),(13500,-60)])
        diffuse = ease((t-.012)/.034) * (low*gain(-60*t/.57) + high*gain(-60*t/.32))
        ir[:,c] += set_rms(diffuse,-5.5 if desk else -1.8) / np.sqrt(len(t))
    reflected = np.column_stack([convolve(x,h) for h in ir.T])
    return locate(x,side) + set_rms(reflected,wet_db)*rms(x)


def lean(v):
    """The gallery hears little of the chairs through the glass.
    The trench shirt, vest taking weight and two fabrics at CAPCOM move
    differently. Time the weight, with cloth moving a little ahead.
    """
    t, rng = v.t, v.random(4)
    y = np.zeros((len(t),2))
    for j,(frame,pan,level) in enumerate(((17,.46,-42.0),
                                          (32,.05,-38.9),
                                          (46,-.34,-38.2))):
        k = t-at(frame)
        if j == 0:
            # A sleeve slides off the edge. Almost no seat movement.
            fold = (.30*gate(k,-.284,-.223,-.205,-.149)
                    + gate(k,-.183,-.049,-.031,.059))
            sink = .24*gate(k,-.156,-.036,.013,.114)
        elif j == 1:
            # Slow change of load, with one small catch in the vest.
            fold = (.58*gate(k,-.339,-.18,-.156,.084)
                    + .69*gate(k,-.092,-.056,-.042,-.009))
            sink = gate(k,-.245,-.029,.012,.165)
        else:
            # Pinstripe shoulder and a much softer knit settling behind.
            fold = (gate(k,-.144,-.067,-.047,.033)
                    + .48*gate(k,-.043,.029,.062,.192))
            sink = .39*gate(k,-.098,-.026,-.002,.105)
        cloth = noise(rng,len(t),[(150,-55),(380,-18),(630,-8),
                                    ([940,865,1130][j],0),(1480,-4),
                                    (1970,-10),(2700,-22),(4000,-44),(6000,-75)])
        drag = gain(np.clip(2.9*soft_random(rng,t,.018)
                            + 1.5*soft_random(rng,t,.0037),-6,6))
        pitch = [241,184,222][j]
        flex = noise(rng,len(t),[(48,-51),(100,-16),(pitch,0),(1.22*pitch,-9),
                                 (1.87*pitch,-6),(647,-13),(1200,-37),(1900,-64)])
        x = cloth*drag*fold + flex*sink
        if j == 1:
            # Upholstery sticks and lets go in little groups as the
            # chair unloads. The mount resonates briefly with each slip.
            slips = np.zeros_like(t)
            ix = rng.random(len(t)) < 380*sink**2/SR
            slips[ix] = rng.choice([-1,1],ix.sum())*gain(rng.uniform(-3,3,ix.sum()))
            mount = modes(np.arange(3800)/SR,[(172,.80,.010),(305,.36,.006),
                                              (483,.21,.004)],.0016)
            x += .54*convolve(slips,mount)
        local = in_room(x,rng,pan,2.1)
        y += local*gain(level)/rms(local[(k>-.155)&(k<.055)])
    v.add("Cotton and seats",y)


def circuit(v, room, switch):
    """Very small one-ear receivers. The only signal passed is room sound.

    The shot change moves our listening position. In the wide view give
    the listeners just enough presence for the handoff to register.
    """
    t, i, rng = v.t, v.i, v.random(5)
    def receiver(slope):
        return noise(rng,len(t),[(156,-62),(310,-21),(405,-12),(741,-8),
                                  (1150,-4),(1480,-8),(1920,-2),(2240,0),
                                  (2750,-4-slope),(3220,-13-slope),(3840,-37),
                                  (5600,-72)])

    def edge(k):
        # Brief irregular conduction at the edge of a circuit change.
        return (gate(k,-.004,.001,.003,.016)
                + .35*gate(k,.012,.022,.027,.058))

    n = receiver([1,6,0][i])
    sparse = soft_random(rng,t,.0023)
    line = n*gain(.93*soft_random(rng,t,.157) + .64*sparse)
    # The worn contacts make the edge grainier than the steady open line.
    # Drive the same tiny receiver with sparse current and pass only the
    # restricted headset band. Individual grains last a few milliseconds.
    specks = v.random(12)
    pulses = np.zeros_like(t)
    ix = specks.random(len(t)) < (424/SR)
    pulses[ix] = specks.choice([-1.,1.],ix.sum()) * gain(specks.uniform(-3,3,ix.sum()))
    earpiece = modes(np.arange(512)/SR,[(730,.36,.00074),(1420,.47,.00053),
                                         (1940,.45,.00091),(2497,.29,.00061)],.00036)
    dust = set_rms(convolve(pulses,earpiece),0)
    oxide = receiver(4)*np.tanh(.55*sparse) + .41*dust
    if i == 0:
        # Already receiving. Uneven high-band static from the incoming
        # link, then the circuit closes just before the next plot mark.
        k = t-1.255
        open_line = 1-ease((k+.052)/.075)
        rf = v.random(14)
        fringe = noise(rf,len(t),[(475,-57),(1150,-22),(1680,-10),(2130,-5),
                                  (2490,0),(2760,-3),(3020,-13),(3670,-57)])
        rough = np.clip(.5 + .27*soft_random(rf,t,.137)
                        + .13*soft_random(rf,t,.041),0,1)
        x = (.085+.69*open_line)*line + rough*fringe*open_line
        x += oxide*((.30+.44*rough)*open_line+2.21*edge(k))
        y = in_room(x,rng,.42,-7.6)
        v.add("Headset circuit",y,-38.55)
    elif i == 1:
        # Listen along the support circuit, well below the gallery air.
        # One incoming contact. Leave the common line open as GUIDO
        # settles at f17, before the slower turn towards Flight.
        k = t-at(8)
        windows = [
            (.48, gate(k,-.035,.009,.088,.387), 1.01, 2220),
            (.06, gate(t,at(16.5),at(25.2),at(28.9),at(36)), .63, 1760),
            (-.42, gate(t,at(35.4),at(41.4),at(42.8),at(48.5)), .80, 2330)]
        y = locate(line*(.089+.24*gate(k,.15,.39,1.29,1.74)),0)
        for j,(pan,env,amp,resonance) in enumerate(windows):
            shell = noise(rng,len(t),[(213,-60),(406,-19),(688,-9),
                                     (1190,-6),(1390,-13),(resonance,0),
                                     (resonance+310,-6),(3030,-21),(3650,-50),(5200,-85)])
            flow = gain(np.clip(1.25*soft_random(rng,t,.096),-3,3))
            x = (.43*line + .83*shell*flow + .17*oxide)*env*amp
            if j == 0:
                x += 1.74*oxide*edge(k)
            y += in_room(x,rng,pan,-4.4)
        v.add("Headset circuit",y,-43.35)
    else:
        # In transmit, the local mic picks up the room and the last
        # vibrations of the very same switch. A little of this returns
        # in the earphone, after passing through both transducers.
        k = t-at(18)-.004
        f = np.fft.rfftfreq(len(t),1/SR)
        response = gain(np.interp(f,[0,180,300,490,840,1270,1710,1960,2450,3100,3780,5000],
                                    [-90,-45,-24,-10,0,-5,1,-4,-1,-16,-45,-85]))
        # A boom half a metre away samples a different part of the
        # diffuse field. Follow its pressure envelope, retaining only
        # a little coherent pickup to avoid combing the direct sound.
        diffuse = noise(v.random(15),len(t),[(131,-30),(290,-8),(640,-2),
                                            (927,0),(1470,-5),(2180,-4),
                                            (3510,-10),(5700,-28),(8100,-61)])
        here = np.fft.irfft(np.fft.rfft(room)*response)
        window = np.hanning(4097)
        energy = np.convolve(here*here,window/window.sum(),'same')
        field = np.fft.irfft(np.fft.rfft(diffuse)*response)
        impact = np.fft.irfft(np.fft.rfft(switch.mean(axis=1))*response)
        near = field*np.sqrt(energy)/rms(field) + .19*here + .16*impact
        feedback = np.roll(set_rms(near,0),int(.0038*SR))
        # The electrical contact conducts immediately. Let the noise
        # floor come up more slowly than the switch itself so that the
        # shelf resonance stays with the cap on the right.
        contact = ease(k/.009)
        open_line = ease(k/.064)
        settle = np.exp(-np.maximum(k,0)/.48)
        x = (.109 + open_line*(.24+.54*settle))*line + .67*oxide*edge(k)
        x += contact*(.56-.31*settle)*feedback
        x += open_line*(.12+.18*settle)*oxide
        v.add("Headset circuit",in_room(x,rng,-.36,-11,True),-37.3)


def modes(t, partials, rise=.00022):
    """A struck object. Each mode has frequency, amplitude and 1/e time."""
    u = np.maximum(t,0)
    x = np.zeros_like(u)
    for f, amplitude, decay in partials:
        x += amplitude * np.sin(TAU*f*u) * np.exp(-u/decay)
    return x * ease(u/rise)


def traverse(surface, path):
    """Sample the grain at sub-sample positions as the point slows.
    Windowed sinc suppresses the mirrored overtones of linear interpolation.
    """
    kernel = np.arange(-9,11)
    origin = np.floor(path).astype(int)
    value = np.zeros(len(path))
    norm = np.zeros(len(path))
    for tap in kernel:
        offset = origin + tap - path
        w = np.sinc(offset)*(.5+.5*np.cos(np.pi*offset/10))
        value += w*surface[np.clip(origin+tap,0,len(surface)-1)]
        norm += w
    return value/norm


def graphite(v):
    t, rng = v.t, v.random(6)
    stop = at(6)
    # Traverse fibres in distance, so the friction darkens and the grains
    # separate as the pencil slows. Pressure briefly falls in a crease.
    speed = np.clip(.63 + .25*gate(t,.076,.127,.137,.171)
                    + .057*soft_random(rng,t,.018),0,1)
    speed *= 1-ease((t-.157)/(stop-.157))
    path = np.cumsum(speed)
    paper = noise(rng,len(t),[(320,-46),(890,-16),(1740,-9),(2730,-3),
                              (4110,-4),(5130,0),(6910,-1),(9110,-15),
                              (12400,-43),(16000,-70)])
    friction = np.zeros_like(t)
    moving = (t>-.20) & (t<stop)
    friction[moving] = traverse(paper,path[moving])
    pressure = (.46 + .40*gate(t,.087,.128,.156,.199)
                - .24*gate(t,.023,.059,.076,.097))
    pressure *= gate(t,-.20,-.06,stop-.022,stop)*np.sqrt(speed)
    pressure *= gain(1.68*soft_random(rng,t,.0078)+1.1*soft_random(rng,t,.0013))

    marks = np.zeros_like(t)
    ix = rng.random(len(t)) < (.022*speed)
    marks[ix] = rng.choice([-1.,1.],ix.sum())*gain(rng.uniform(-3,3,ix.sum()))
    lead = modes(np.arange(720)/SR,[(1240,.19,.0026),(2285,.48,.0014),
                                     (3520,.63,.00073),(5365,.34,.00053)],.00016)
    grit = convolve(marks*pressure,lead)
    pad = noise(rng,len(t),[(64,-54),(273,-10),(500,-2),(795,-1),(1140,-8),
                           (1670,-20),(3000,-54)])
    x = pressure*(friction+.49*pad) + 1.25*grit
    y = in_room(x,rng,-.43,-12.8,True)
    y *= gain(-34.0)/rms(y[(t>=0)&(t<stop)])
    v.add("Graphite",y)


def lead_tension(v):
    """Jacket against a shirt, then the slack leaves the rubber lead."""
    t, rng = v.t, v.random(7)
    k = t-at(12)
    cloth = noise(rng,len(t),[(148,-59),(338,-10),(510,-3),(824,-5),(1030,0),
                              (1410,-3),(1980,-4),(3400,-12),(5900,-19),(8400,-48)])
    rub = noise(rng,len(t),[(75,-46),(189,-11),(314,0),(495,-4),(790,-9),
                            (1240,-13),(2380,-33),(5200,-60)])
    slips = gain(1.74*soft_random(rng,t,.013) + 1.38*soft_random(rng,t,.0036))
    sleeve = (gate(k,-.276,-.182,-.166,-.076)*.51
              + gate(k,-.159,-.084,-.065,-.009))
    jacket = gate(k,-.105,-.033,-.006,.013)
    scratch = cloth*slips*sleeve
    edge = .83*rub*jacket
    # A few fibre catches when the cord bears on the desk edge.
    for offset in rng.uniform(-.081,-.007,8):
        edge += gain(rng.uniform(-6,0))*modes(k-offset, [
            (rng.uniform(390,535),.67,.0051),(rng.uniform(963,1110),.62,.0028)])
    # The jacket binds at the edge. A few short slips run into a
    # soft stop as the tension transfers through the lead.
    tug = modes(k+.002,[(172,.48,.020),(332,1.35,.016),(521,1.02,.0095),
                         (925,.75,.0056)],.0032)
    bind = gate(k,-.052,-.019,-.009,.005)
    edge += .65*bind*(rub + .55*slips*cloth)
    y = in_room(scratch,rng,-.32,-11.5,True)
    y += in_room(edge + 3.25*tug,rng,-.08,-10.6,True)
    y *= gain(-32.15)/rms(y[(k>-.18)&(k<.036)])
    v.add("Headset lead",y)


def key(v):
    """One stroke, no release. The snap, stop and tiny rebounds are one sound."""
    t, rng = v.t, v.random(8)
    k = t-at(18)-.91/343
    guide = noise(rng,len(t),[(96,-45),(253,-12),(440,-3),(634,-8),(1270,0),
                               (1760,-4),(2650,-15),(4420,-33),(6300,-60)])
    # Soft take-up, resistance from the spring, then the last fraction
    # of a millimetre slipping through the guide before it bottoms.
    load = (.64*gate(t,at(14),at(15.25),at(15.48),at(16.97))
            + gate(k,-.091,-.037,-.023,-.0018))
    travel = guide * gain(1.7*soft_random(rng,t,.009))*load
    # A folded metal tray, the cap in its guide, a much lighter sprung leaf.
    chest = [(173,.44,.032),(318,.55,.021),(578,.42,.017),(847,.30,.014)]
    cap = [(753,.62,.010),(1181,.79,.0075),(1874,.69,.0064),
           (2643,.48,.0038),(4398,.30,.0022)]
    leaf = [(1552,.47,.0097),(3172,.69,.0037),(4644,.40,.0024),(6791,.13,.0015)]
    slips = np.zeros_like(t)
    grit = v.random(13)
    ix = grit.random(len(t)) < 590*load**2/SR
    slips[ix] = grit.choice([-1,1],ix.sum())*gain(grit.uniform(-3,3,ix.sum()))
    travel += .39*convolve(slips,modes(np.arange(1900)/SR,cap,.00064))
    strike = modes(k+.0018,leaf,.00014)*.79
    strike += modes(k,cap,.00017) + modes(k+.00023,chest,.00087)
    strike += .31*modes(k-.00371,cap) - .16*modes(k-.00826,leaf)
    burr = noise(rng,len(t),[(180,-56),(473,-17),(1330,-2),(2150,0),
                             (3150,-3),(4510,-5),(6210,-11),(8400,-26),(14100,-80)])
    strike += burr*(.39*gate(k,-.002,-.0016,.0006,.006)
                    + .19*gate(k,.002,.004,.006,.018))
    snap = in_room(strike,rng,.258,-10.5,True)
    snap *= gain(-4.1)/np.max(np.abs(snap))
    slide = in_room(travel,rng,.36,-13.5,True)
    slide *= gain(-35.2)/rms(slide[(k>-.14)&(k<-.02)])
    return v.add("AIR GND", slide + snap)


def render():
    layers = {"Return plenum": plenum()}
    for i in range(3):
        v = View(i, layers)
        air = ventilation(v)
        racks = consoles(v)
        projectors(v)
        switch = None
        if i == 1:
            lean(v)
        if i == 2:
            graphite(v)
            lead_tension(v)
            switch = key(v)
        circuit(v, (air+racks).mean(axis=1), switch)
    return layers


def write_mix(layers):
    x = sum(layers.values())
    assert x.shape == (SAMPLES, 2) and np.max(np.abs(x)) < gain(-3)
    # Triangular dither, one quantisation only. Read back and check the
    # candidate WAV before atomically replacing the last usable file.
    rng = np.random.default_rng(1023853)
    pcm = np.rint(32768*x + rng.random(x.shape)-rng.random(x.shape)).astype('<i2')
    dest = HERE / 'ambience.wav'
    tmp = dest.with_suffix('.wav.tmp')
    with wave.open(str(tmp), 'wb') as f:
        f.setparams((2,2,SR,SAMPLES,'NONE','not compressed'))
        f.writeframes(pcm.tobytes())
    with wave.open(str(tmp),'rb') as f:
        assert f.getparams()[:5] == (2,2,48000,420000,'NONE')
        readback = np.frombuffer(f.readframes(SAMPLES),'<i2').reshape(-1,2)
    assert np.array_equal(readback,pcm)
    y = readback.astype(np.float64)/32768
    for a,b in [(0,SAMPLES),*zip(POINTS[:-1],POINTS[1:])]:
        assert -0.2 < np.corrcoef(y[a:b].T)[0,1] < .9
    assert np.argmax(abs(y))//(2*FRAME) == 140
    report = measure(y, layers)
    os.replace(tmp, dest)
    return dest, report


def db(x):
    return 20*np.log10(x)


def intersample_peak(x):
    # 8x peak estimate, 65 sample Blackman-windowed sinc.
    j = np.arange(-32,33)
    peak = np.max(abs(x))
    for frac in np.arange(1,8)/8:
        h = np.sinc(j+frac)*np.blackman(len(j))
        for ch in x.T:
            peak = max(peak,np.max(abs(np.convolve(ch,h/h.sum(),'same'))))
    return peak


def bands(x):
    # Parseval weights. Count DC and Nyquist once, other bins twice.
    f = np.fft.rfftfreq(len(x),1/SR)
    energy = np.sum(abs(np.fft.rfft(x,axis=0))**2,axis=1)
    energy[1:-1] *= 2
    edges = [np.searchsorted(f,200),np.searchsorted(f,2000,side='right')]
    return [100*y.sum()/energy.sum() for y in np.split(energy,edges)]


def measure(x, layers):
    peak = intersample_peak(x)
    assert peak < gain(-3)
    n, ch = np.unravel_index(np.argmax(abs(x)),x.shape)
    spans = [slice(a,b) for a,b in zip(POINTS[:-1],POINTS[1:])]
    out = [
        "## Measurements",
        "",
        f"Read back `ambience.wav` as stereo 16-bit PCM at {SR:,} Hz. "
        f"{len(x):,} sample frames ({x.size:,} channel samples) give exactly "
        f"{len(x)/SR:.3f} s, or 210 frames at 24 fps.",
        "",
        "Levels use dBFS with 1.0 as full scale. Peak is the largest absolute sample "
        "in either channel. RMS includes both channels. Correlation is Pearson L/R.",
        "",
        "| Interval in seconds | Peak | RMS | L/R correlation |",
        "|---|---:|---:|---:|"]

    def row(label, y):
        out.append(f"| {label} | {db(abs(y).max()):.2f} | {db(rms(y)):.2f} "
                   f"| {np.corrcoef(y.T)[0,1]:.3f} |")

    row("Whole scene",x)
    for a in range(0,len(x),SR):
        b = min(a+SR,len(x))
        row(f"{a/SR:g}–{b/SR:g}",x[a:b])
    for i,span in enumerate(spans,1):
        row(f"S{i}",x[span])
    out += ["",
            f"The peak lands in S3 f18, {'LR'[ch]} channel, zero-based sample {n:,} "
            f"({n/SR:.6f} s). The 8× interpolated peak estimate is {db(peak):.2f} dBFS. "
            f"Folding to (L + R) / 2 changes RMS by {db(rms(x.mean(axis=1))/rms(x)):.2f} dB.",
            "",
            "### Layer RMS in dBFS",
            "",
            "Each row uses the entire shot after the 48 ms equal-power crossfades, "
            "before the final 16-bit dither. A dash marks silence, including numerical "
            "roundoff below −240 dBFS. The first 24 ms of "
            "S3 retain a trace of projection sound and the pencil enters in the last 24 ms of S2. "
            "The S3 clothing value is the very end of a reflection, below the 16-bit noise floor.",
            "",
            "| Layer | S1 | S2 | S3 |",
            "|---|---:|---:|---:|"]
    levels = []
    for name,layer in layers.items():
        values = [rms(layer[span]) for span in spans]
        levels.append(values)
        labels = [f"{db(y):.2f}" if y>1e-12 else "—" for y in values]
        out.append(f"| {name} | " + " | ".join(labels) + " |")
    margin = db(np.max(levels,axis=0)/np.array(levels[0]))
    assert np.all((margin>=20)&(margin<=30))
    def strongest_50(name):
        # Whole-shot RMS conceals the balance of short transients.
        power = (layers[name][spans[2]]**2).mean(axis=1)
        e = np.r_[0.0,np.cumsum(power)]
        n = SR//20
        return db(np.sqrt(np.max(e[n:]-e[:-n])/n))

    out += ["",
            "The return plenum sits " + ", ".join(f"{m:.2f}" for m in margin[:2])
            + f" and {margin[2]:.2f} dB below the strongest layer in S1, S2 and S3 respectively.",
            "",
            "In S3, the loudest 50 ms of each gesture measure "
            f"{strongest_50('Graphite'):.2f} dBFS RMS for graphite, "
            f"{strongest_50('Headset lead'):.2f} for the lead and "
            f"{strongest_50('AIR GND'):.2f} for the detent.",
            "",
            "### Spectral energy",
            "",
            "Shares come from summed channel power over each full interval, including DC.",
            "",
            "| Interval | Below 200 Hz | 200 Hz through 2 kHz | Above 2 kHz |",
            "|---|---:|---:|---:|"]
    for label,y in zip(["Whole scene","S1","S2","S3"],[x]+[x[s] for s in spans]):
        out.append(f"| {label} | " + " | ".join(f"{p:.2f}%" for p in bands(y)) + " |")

    out += ["",
            "### Continuity",
            "",
            "Maximum absolute step between adjacent samples of the same channel, "
            "over 100 ms on either side of each cut. The last column isolates the actual edit boundary.",
            "",
            "| Cut | Time in s | Max step in PCM counts | Fraction of full scale | Step in dBFS | At edit L / R in counts |",
            "|---|---:|---:|---:|---:|---:|"]
    for i,c in enumerate(POINTS[1:-1],1):
        change = np.max(abs(np.diff(x[c-SR//10:c+SR//10+1],axis=0)))
        l,r = np.rint(abs(x[c]-x[c-1])*32768).astype(int)
        out.append(f"| S{i} → S{i+1} | {c/SR:.6f} | {change*32768:.0f} "
                   f"| {change:.7f} | {db(change):.2f} | {l} / {r} |")
    quietest = np.min(np.sqrt(np.mean(x.reshape(-1,SR//100,2)**2,axis=(1,2))))
    out += ["",
            f"First and last 50 ms RMS are {db(rms(x[:2400])):.2f} and "
            f"{db(rms(x[-2400:])):.2f} dBFS. The quietest 10 ms block is "
            f"{db(quietest):.2f} dBFS. Neither scene boundary has a fade."]
    return "\n".join(out) + "\n"


if __name__ == '__main__':
    parts = render()
    path, meters = write_mix(parts)
    print(path)
    print(meters)
    if '--report' in sys.argv:
        notes = HERE / 'SOUNDNOTES.md'
        original = notes.read_text(encoding='utf-8') if notes.exists() else ''
        head = original.partition('## Measurements')[0].rstrip()
        notes.write_text(head + '\n\n' + meters,encoding='utf-8')
