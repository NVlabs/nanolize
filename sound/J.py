"""Tranquility Base. Build the cabin stem and its measurement sheet with NumPy.

Run with python3.11 sound.py. Read the probe
angles from shared.py without loading Blender. No input audio required.
Times in seconds are relative to the start of J1.
"""
import ast
from pathlib import Path
import wave
import numpy as np

OUT = Path(__file__).resolve().parent
SR = 48000
SPF = SR // 24
N = 35958 * SR // 1000          # explicit stem duration, 16 samples short of 863/24
TC = np.array([0, 211, 278, 339, 431, 647, 863]) * SPF
TC[-1] = N
TRIM = 82 * SPF
FULL = N + TRIM
FX = int(.048 * SR)
HISTORY = int(.16 * SR)         # pre-roll for mount, panel and bracket
TAU = 2 * np.pi
SEED = 19690720
rng = np.random.default_rng(SEED)
mix = np.zeros((N, 2))
meters = {}


def j(frame):
    """Zero based sample address of the leading edge of a scene frame."""
    return round((frame - 1) * SPF)


def sec(seconds):
    return round(seconds * SR)


def gain(d):
    return 10. ** (np.asarray(d) * .05)


def rms(x):
    return np.sqrt(np.mean(x * x))


def unit(x):
    return x / rms(x)


def add(name, x):
    """Meter a complete stereo stem, then free it after summing."""
    assert x.shape == mix.shape and name not in meters
    meters[name] = [rms(x[a:b]) for a, b in zip(TC, TC[1:])]
    mix[:] += x


def noise(n, points, history=0):
    """Real, non-looping noise from an irregular spectral envelope in Hz and dB.

    The extra length puts the splice implicit in the DFT outside the scene.
    Coefficients get independent complex Gaussian draws. No two takes repeat.
    """
    k = 1 << (n + history + min(2048, n) - 1).bit_length()
    spec = np.zeros(k // 2 + 1, complex)
    hz, db = np.array(points).T
    count = min(len(spec), int(hz[-1] * k / SR) + 1)
    mag = gain(np.interp(np.arange(count) * SR / k, hz, db))
    spec[:count] = mag * (rng.normal(size=count) + 1j * rng.normal(size=count))
    spec[0] = 0.
    raw = np.fft.irfft(spec, k)
    take = np.concatenate((raw[-history:], raw[:n])) if history else raw[:n]
    return take / rms(raw[:n])


def smooth(x):
    q = np.clip(x, 0, 1)
    return q * q * (3 - 2 * q)


def randcurve(n, spacing, amount):
    """Cubic interpolation of random knots with irregular spacing."""
    step = max(2, sec(spacing))
    knots = rng.uniform(.61, 1.45, 4 + int(2*n/step)).cumsum() * step - 1.52*step
    y = rng.uniform(-amount, amount, len(knots))
    out = np.empty(n)
    for a, b, u, v in zip(knots, knots[1:], y, y[1:]):
        if a >= n:
            break
        i, h = max(0, int(a)), min(n, int(b))
        if h > i:
            out[i:h] = u + (v-u)*smooth((np.arange(i, h)-a)/(b-a))
    return out


def arc(n, points):
    """Smooth local automation. Points are in samples and linear gain."""
    y = np.empty(n)
    a, v = points[0]
    y[:a] = v
    for b, w in points[1:]:
        if b > a:
            y[a:b] = v + (w-v)*smooth(np.arange(b-a)/(b-a))
        a, v = b, w
    y[a:] = v
    return y


def cuts(n, vals):
    # The same signal on both sides. Complementary gains sum to unity.
    pts = [(0, vals[0])]
    for cut, l, r in zip(TC[1:-1], vals, vals[1:]):
        if cut + FX//2 > n:
            break
        pts += [(cut-FX//2, l), (cut+FX//2, r)]
    return arc(n, pts)


def mission_edit(raw):
    """Take the missing 3 s + 10 frames out of the running equipment.

    Two different instants are uncorrelated, so use equal power here.
    """
    a, b = j(530) - FX//2, j(530) + FX//2
    out = raw[:N].copy()
    w = .25*TAU*smooth(np.linspace(0, 1, FX))
    out[a:b] = np.cos(w)*raw[a:b] + np.sin(w)*raw[a+TRIM:b+TRIM]
    out[b:] = raw[b+TRIM:]
    return out


def place(y, mid, side, width, levels, pan, movement=1.):
    """Correlated direct sound with independent diffuse pressure fluctuations."""
    g = cuts(len(y), gain(levels)) * movement / np.sqrt(1 + width**2)
    s = side * width
    y[:, 0] += (mid+s) * g * np.sqrt(1 - pan)
    y[:, 1] += (mid-s) * g * np.sqrt(1 + pan)


def air():
    # Cabin return, filtered through the perforated liner. The upper octave
    # falls away faster as the point of view leaves the cabin.
    y = np.zeros_like(mix)
    p = cuts(N, [.02, -.06, 0., .02, .04, .03])
    for width, shape, level, rate in [
        (.68, [(0,-95),(126,-38),(213,-11),(337,-3),(460,-6),(654,0),(707,-3),
               (950,-6),(1250,-12),(1590,-18),(2100,-63)], [-48,-47,-50,-51,-47,-53], .74),
        (.76, [(0,-105),(690,-60),(1030,-15),(1590,0),(2080,-6),(2890,-4),
               (3930,-12),(4900,-20),(6500,-36),(8900,-94)], [-48,-49,-59,-61,-48,-64], .29)]:
        e = gain(randcurve(FULL, 1.95, .72) + randcurve(FULL, rate, .67))
        m, s = (mission_edit(noise(FULL, shape)*e) for _ in range(2))
        place(y, m, s, width, level, p)
    add("Liner air", y)


def motor(fan):
    y = np.zeros_like(mix)
    if fan:
        p = cuts(N, [-.30,-.19,-.11,-.09,.28,.09])
        speed = 118.43
        # Motor and housing have a small slip between them. The spinning
        # blades disturb more air than the winding radiates pitched sound.
        settings = [
            ([(0,-90),(60,-54),(88,-13),(117,0),(155,-5),(223,-4),(340,-16),(496,-58)],
             [-37,-39,-41,-44.5,-39.5,-64], .37, [(1,.30),(1.008,.17),(2,.22)]),
            ([(0,-90),(265,-45),(395,-6),(480,-3),(535,-8),(590,0),(673,-7),(820,-9),
              (1088,-16),(1470,-27),(1950,-73)],
             [-37,-39,-44,-47.5,-38,-57], .54, [(5,.23),(4.987,.13),(10,.075)])]
    else:
        p = cuts(N, [.24,.17,.14,.10,-.27,.16])
        speed = 198.63
        settings = [
            ([(0,-99),(160,-38),(214,-9),(269,-7),(326,-10),(392,0),(456,-10),
              (581,-14),(700,-34),(805,-70)],
             [-43,-42,-46,-48,-43,-59], .47, [(2,.33),(2.015,.17),(1,.12)]),
            ([(0,-97),(550,-61),(690,-6),(790,-1),(987,-12),(1217,-15),(1660,-47),(2000,-90)],
             [-45,-42,-50,-52,-43,-63], .57, [(4,.18),(4.022,.085)])]
    step = speed + randcurve(FULL, 1.8, .71) + randcurve(FULL, .11, .22)
    phi = np.cumsum(step)*(TAU/SR)
    for shape, level, width, partials in settings:
        wav = noise(FULL, shape)
        for ratio, amp in partials:
            phase = (phi*ratio + rng.uniform(0, TAU) + randcurve(FULL,.26,1.14))
            wav += np.sin(phase)*amp * (1 + randcurve(FULL,.84,.3))
        e = gain(randcurve(FULL, 1.22, 1.) + randcurve(FULL,.22,.64))
        e *= 1 + .068*np.sin(phi) + .024*np.sin(phi*2.01)
        m = mission_edit(unit(wav)*e)
        s = mission_edit(noise(FULL, shape)*e)
        move = 1.
        if fan and partials[0][0] == 1:
            move = arc(N, [(j(570), 1.), (j(635), .31)])
        place(y, m, s, width, level, p, move)
    add("Suit fan" if fan else "Coolant pump", y)


def descent():
    end = j(353)
    pre = HISTORY
    y = np.zeros_like(mix)
    p = cuts(end, [-.08,.015,-.03,.03])
    # Modulations common to the mounting ring and the higher sheet modes.
    load = arc(end, [(0,1.04),(j(38),.96),(j(80),1.07),(j(101),.89),(j(127),.96),
                     (j(173),1.04),(j(222),.97),(j(236),1.07),(j(263),1.),
                     (j(300),1.04),(j(326),.97),(end-sec(.008),.97),(end,0)])
    load *= gain(randcurve(end,.18,.86) + randcurve(end,.072,.67))
    flex = None
    for width, shape, level in [
        (.16, [(0,-105),(20,-57),(32,-14),(43,-2),(56,-7),(67,0),(84,-9),
               (95,-5),(114,-13),(159,-43),(210,-85)],[-23.8,-26.2,-27.3,-29.6]),
        (.54, [(0,-85),(72,-48),(114,-14),(138,-1),(150,-6),(181,0),(209,-9),
               (240,-4),(274,-9),(332,-7),(371,-15),(477,-28),(650,-70)],
         [-26.1,-26.8,-29.3,-32.4]),
        (.64, [(0,-99),(238,-47),(338,-9),(456,-4),(544,-10),(617,-6),(680,-14),
               (875,-18),(1170,-28),(1680,-48),(2070,-82)],[-34,-31,-40,-43])]:
        m = noise(end, shape, pre)
        s = noise(end, shape)
        live = load * gain(randcurve(end,.085,1.14))
        if width < .2:
            flex = m
        elif width < .6:
            flex = unit(flex + .48*m)
        if width > .6:
            live *= arc(end, [(j(61),1.),(j(83),.54),(j(187),.66),(j(212),1.),
                              (j(237),1.),(j(245),.71),(j(254),.75),(j(266),.94)])
        place(y[:end], m[pre:], s, width, level, p, live)
    # A small part of the pressure makes the instrument panel strain against
    # its fasteners. Use the actual mount motion to drive the resonances and
    # the window. The two sides have different, short paths through the frame.
    give = arc(end, [(0,.96),(j(58),.84),(j(76),1.12),(j(126),1.05),
                     (j(164),.79),(j(203),.97),(j(243),1.18),(j(302),.94)])
    give = np.pad(give, (pre,0), mode="edge")
    strain = np.maximum(0,flex-give) - .59*np.maximum(0,-flex-1.2*give)
    drive = np.diff(strain, n=2, prepend=[0,0])
    t = np.arange(sec(.083)) / SR
    def response(modes):
        h = sum(amp*np.exp(-1000*t/decay)*np.sin(TAU*freq*t)
                for freq,amp,decay in modes)
        return unit(convolve(drive,h)[pre:pre+end])
    front = response([(276,.26,11),(472,.36,8),(663,.4,7),(918,.11,5),(1330,.08,3)])
    rear = response([(203,.36,9),(343,.24,14),(596,.41,6),(811,.11,5),(1056,.07,4)])
    g = cuts(end,gain([-36,-35,-44,-48])) * load
    y[:end,0] += (.36*front + .85*rear)*g
    y[:end,1] += (.93*front + .19*rear)*g
    assert not y[end:].any()
    add("Descent mount", y)
    return flex



# --- Metal, fibre and rubber in a small pressure cabin ---

def edge(x, rise, fall):
    """Round both edges, remove any residual DC inside the envelope."""
    w = arc(len(x), [(0, 0.), (sec(rise), 1.),
                     (len(x)-sec(fall), 1.), (len(x), 0.)])
    return w * (x - np.average(x, weights=w))


def convolve(a, b):
    n = len(a) + len(b) - 1
    k = 1 << (n-1).bit_length()
    return np.fft.irfft(np.fft.rfft(a,k)*np.fft.rfft(b,k), k)[:n]


def cabin_ir():
    # Fixed geometry for every spot cue. The first paths reflect from metal,
    # followed by short, dull reflections from the liner, hoses and soft suits.
    # Times represent ~0.45 to ~4 m of *extra* path.
    scatter = np.random.default_rng(234107)
    out = []
    for early in [[(1.32,.39),(3.06,-.55),(4.86,.24),(7.58,.27),(8.94,-.14),(11.1,.19)],
                  [(1.91,.45),(2.68,-.38),(5.23,.31),(6.11,.19),(9.41,.24),(12.9,-.19)]]:
        t = np.arange(sec(.070)) / SR
        h = scatter.normal(size=len(t))*.014*smooth((t-.004)/.006)*np.exp(-t/.011)
        for dt, w in early:
            h[sec(dt/1000)] += w
        h = np.convolve(h, np.hanning(12)/5.5)
        out.append(h)
    return out


ROOM = cabin_ir()


def spot(y, start, x, peak, pan, room=.22, delay=.00059):
    """Peak in dBFS at centre. A small head delay, shadow on the far ear,
    and early paths in the cabin, with no outdoor reflections. Set peak
    to None for pre-levelled signals sharing a complementary fade.
    """
    if peak is not None:
        x = x * (gain(peak)/np.max(np.abs(x)))
    for c, side in enumerate((-1, 1)):
        far = max(0, -pan*side)
        k = start + round(far*delay*SR)
        dry = x.copy()
        if far:
            dry = (1-far)*dry + far*np.convolve(x, np.hanning(10)/4.5, 'same')
        y[k:k+len(x), c] += dry * np.sqrt(1 + side*pan)
        wet = convolve(x, ROOM[c])
        y[start:start+len(wet), c] += wet * room * (1-.17*side*pan)


def metal(modes, scale=1., damping=1., attack=.00025, grit=.23, bend=.0):
    """Response of an assembly to a short contact. An inharmonic bank of
    decaying modes, with the high partials usually dying first. Each mode
    specifies frequency, relative level and 1/e decay time in milliseconds.
    """
    n = sec(max(.040, max(dt for f, amp, dt in modes)*.007*damping))
    t = np.arange(n)/SR
    x = np.zeros(n)
    for f, amp, dt in modes:
        decay = dt*.001*damping*rng.uniform(.9,1.08)
        phase = TAU*f*scale*rng.uniform(.986,1.014)*(t + bend*.01*(1-np.exp(-100*t)))
        x += amp*rng.uniform(.78,1.19)*np.sin(phase + rng.uniform(-.7,.7))*np.exp(-t/decay)
    top = min(9400, max(f for f, amp, dt in modes)*scale*2.45)
    r = noise(n, [(0,-69),(.095*top,-7),(.27*top,0),(.49*top,-5),
                  (.67*top,-11),(top,-46),(1.2*top,-72)])
    x += grit*r*np.exp(-t/(.0037*damping))
    return edge(x, attack, .005)


FRAME = [(82,1,31),(126,.74,25),(178,.42,14),(249,.46,21),(383,.26,13),
         (542,.15,15),(793,.11,6)]
BRACKET = [(328,.34,14),(564,.81,7),(941,.6,10),(1483,.52,5),(2223,.31,4),
           (2727,.12,8),(3331,.08,3)]
SCALE = [(231,.22,12),(509,.62,9),(758,.42,12),(1051,.21,8),(1690,.12,5)]
PROBE = [(166,.24,23),(309,.64,15),(465,.47,17),(736,.88,10),(1017,.58,13),
         (1312,.41,7),(1695,.24,6),(2117,.15,4)]
LEG = [(49,1.,46),(78,.91,38),(116,.47,60),(167,.59,29),(221,.48,17),
       (329,.39,22),(469,.17,12),(639,.11,9)]
BUTTON = [(269,.35,13),(518,.48,12),(704,.93,14),(998,.82,7),(1621,.46,6),
          (2351,.47,4),(3076,.19,3),(4106,.11,2)]
DETENT = [(149,.24,16),(307,.91,19),(474,.69,10),(687,.45,8),(986,.59,8),
          (1511,.41,4),(2235,.29,5),(2950,.09,3)]
TOGGLE = [(443,.35,8),(671,.74,10),(863,.59,7),(1247,.55,5),(1949,.54,4),
          (2538,.38,3),(3394,.29,3),(4250,.13,2)]


def window(flex):
    # A loose fit at the right window. Only relatively large excursions of
    # the frame take up the clearance. The resulting small impacts excite the
    # bracket, with no regularly repeating click track.
    n = j(212) + FX//2
    extra = HISTORY
    q = n + extra
    motion = noise(q, [(0,-74),(30,-18),(51,0),(96,-5),(140,-27),(240,-80)])
    motion = .68*motion + .73*flex[:q]
    d = motion * (1 + randcurve(q, .21, .16))
    # The bracket seats against the liner as the drift checks. Less play
    # at the joint, fewer hard edges to excite the bright modes. The flex
    # of the liner rounds off impacts before they reach the microphone.
    seat = arc(q, [(extra+j(38),.06),(extra+j(54),0.),(extra+j(75),1.),
                   (extra+j(127),.92),(extra+j(157),.53),(extra+j(187),.77)])
    gap = 1.53 + .47*seat
    hits = np.maximum(0,d-gap) - .55*np.maximum(0,-d-gap-.27)
    impulse = np.diff(hits, n=2, prepend=[0,0])
    h = metal(BRACKET, grit=.07)
    bright = convolve(impulse, np.convolve(h, np.hanning(12)/5.5))[:q]
    dull = convolve(impulse, np.convolve(h, np.hanning(47)/23))[:q]
    vib = ((1.-seat)*bright+seat*dull)/rms(bright[extra:])
    v = noise(q, [(0,-89),(302,-49),(462,-5),(707,0),(837,-8),(962,-1),(1510,-22),
                  (2250,-38),(3050,-75)])
    lead = 1.58*np.tanh(.45*vib) + .18*v
    lead += .073*noise(q,[(0,-98),(1023,-37),(1612,0),(2089,-6),(3260,-24),(5010,-84)])
    g = gain(arc(n, [(j(60),-30.),(j(81),-34.),(j(142),-33.),(j(178),-31.5)]))
    g *= arc(n, [(j(212)-FX//2,1.), (n,0.)])
    y = np.zeros_like(mix)
    # Include a path off the angled pane. Keep the first arrival coherent
    # through the 1–2 kHz bracket modes when folded to mono.
    y[:n,0] = g*(.71*lead[extra-5:q-5] + .22*convolve(lead,ROOM[0])[extra:q])
    y[:n,1] = g*(1.24*lead[extra:q] + .13*convolve(lead,ROOM[1])[extra:q])
    add("Window bracket", y)


def valves():
    # Loading and unloading at the ascent frame. No audible jet plume.
    y = np.zeros_like(mix)
    for t, dwell, level, pan in [(.844,.082,-17.4,.44),(1.218,.039,-21.5,.31),
                                 (2.943,.063,-18.9,-.38),(6.527,.051,-20.2,.22)]:
        impact = metal(FRAME, 1.66, .8, .0013, .16, .094)
        spot(y, sec(t), impact, level+1.5, pan, .35)
        n = sec(dwell+.018)
        body = noise(n, [(0,-85),(77,-15),(137,-4),(225,0),(381,-8),(521,-7),
                         (840,-24),(1310,-62)])
        spot(y, sec(t), edge(body,.007,.021), level-4.1, pan*.64, .31)
        catch = metal(FRAME, 1.71, .55, .00091, .22)
        spot(y, sec(t+dwell), -catch, level-5.3, pan, .30)
    add("Attitude valves", y)


def gauge():
    # Two small excursions at the panel. The coarse sound of the moving
    # scale ends first, a little residual motion in the drive runs on.
    y = np.zeros_like(mix)
    for t, length, level, scale in [(218,.232,-23.1,1.06),(231.2,.316,-22.4,.90)]:
        n = sec(length)
        a = np.arange(n)/n
        speed = .54 + .41*np.sin(a*np.pi) + randcurve(n,.03,.07)
        phase = TAU*np.cumsum(speed)*scale*771 / SR
        x = noise(n, [(0,-84),(290,-27),(503,-7),(790,-1),(968,-9),(1248,-4),
                      (1644,-15),(2450,-21),(3580,-74)])
        x += .41*np.sin(phase) + .16*np.sin(1.982*phase + .71)
        x *= .82 + randcurve(n,.022,.35)
        spot(y, j(t), edge(x, .058,.088), level, .34, .16)
        spot(y, j(t)+n-sec(.029), metal(SCALE,scale,.75,.00086), level-3.2, .25,.16)
    add("Scale drive", y)


def probe_angles():
    """Read the literal hinge keys without importing Blender's bpy."""
    tree = ast.parse((OUT / 'shared.py').read_text(encoding='utf8'))
    keys = next(node.value for node in tree.body if isinstance(node, ast.Assign)
                and getattr(node.targets[0], 'id', '') == 'J_PROBES')
    return np.array(ast.literal_eval(keys)).T


def hinges():
    # Metalwork heard at a common floor, with less path difference between
    # ears than a nearby airborne source. The lamps themselves are silent.
    frames, left, aft, right = probe_angles()
    patches = np.random.default_rng(SEED + 247)
    for name, angles, pan, scale, level in [
            ("Right probe",right,.29,1.06,-16.),
            ("Aft probe",aft,.03,.83,-18.9),
            ("Left probe",left,-.34,.94,-18.3)]:
        y = np.zeros_like(mix)
        angles = abs(angles)
        first = int(frames[np.flatnonzero(np.diff(angles))[0]])
        last = int(frames[np.argmax(angles)])
        # Contact, followed by a softer take-up of play in the joint.
        modes = PROBE
        if name == "Left probe":
            # Slightly different transmission via the opposite truss.
            modes = [(hz, amp*(1.47 if 1200 <= hz <= 1900 else .95), decay)
                     for hz,amp,decay in PROBE]
        hit = metal(modes,scale,1.07,.00066,.24,.05)
        spot(y, j(first), hit, level, pan, .30, delay=.00027)
        spot(y, j(first)+sec(rng.uniform(.017,.034)),
             metal(PROBE,scale*.89,.59,.001,.17), level-6.8, pan, .3, delay=.00027)
        # The loaded hinge moves fast at first. Draw uneven patches along
        # its travel. Tiny slips within each patch excite the same piece of
        # metal, with fewer impulses per second as the hinge slows.
        t = first + rng.uniform(1.6,3.7)
        span = j(last)-j(first)
        drive = np.zeros(span)
        while t < last - 3:
            progress = (t-first)/(last-first)
            flex = metal(PROBE,scale*rng.uniform(.63,.91),1.25,.0026,.12,.16)
            pk = level-rng.uniform(8.5,13.5)-progress*4.
            dt = rng.uniform(1.7,4.2) * (1 + 2.24*progress)
            a = j(t)
            n = min(j(t+dt*patches.uniform(.19,1.08)),j(last))-a
            path = np.interp(t+np.arange(n)/SPF,frames,angles)  # degrees
            gaps = patches.exponential(patches.uniform(.047,.18),1024)
            sites = path[0]+np.r_[0.,np.cumsum(gaps)]
            ix = np.searchsorted(path, sites[sites < path[-1]])
            force = np.zeros(n)
            force[ix] = patches.normal(size=len(ix))
            # The hinge binds towards one end of the patch, then frees.
            peak = patches.uniform(.12,.77)
            force *= .16+.84*np.exp(-((np.arange(n)/n-peak)/patches.uniform(.09,.4))**2)
            body = convolve(force,flex)
            # Reduce the energy transferred at the last few degrees,
            # where the pad begins to support the load.
            pk -= 6*smooth((path[0]-79.)/11.)
            start = a - j(first)
            take = min(len(body), span-start)
            drive[start:start+take] += gain(pk-3.) * body[:take]/abs(body).max()
            t += dt
        drive[-sec(.042):] *= smooth(np.linspace(1,0,sec(.042)))
        # Carry the same excitation across the cut. Lose some top and
        # level as the camera leaves the panel for the north side.
        fade = smooth((np.arange(span)+j(first)-j(279))/FX+.5)
        far = np.convolve(drive,np.hanning(24)/11.5,mode='same')
        # Use complementary fades on these two correlated perspectives.
        for x, side, amount in [(drive,pan,1-fade),(far,-.65*pan,fade*.81)]:
            spot(y, j(first), x*amount, None, side, .36, delay=.00027)
        assert not y[:j(first)].any() and y[j(first):j(first+1)].any()
        add(name, y)


def feet():
    pads = {}
    for at, pan, scale, level in [(317,-.35,1.,-19.5),(319,.36,1.22,-22.0)]:
        y = pads[at] = np.zeros_like(mix)
        # The pad rolls onto the surface. Let the load build for several
        # milliseconds. The ladder side transmits more of the upper modes
        # of the truss through to the cabin floor.
        spot(y, j(at), metal(LEG,scale,.83,.011,.08,.039),level,pan,.28)
        if at == 317:
            socket = metal(FRAME,scale*1.6,1.,.003,.16,.07)
            spot(y, j(at)+sec(.0043), socket, -21.6, pan*1.1,.24)
        else:
            brace = [(85,.48,28),(122,.35,24),(181,.36,11),(259,.68,21),
                     (362,.86,18),(438,.66,14),(793,.17,7)]
            socket = metal(brace,scale*1.6,1.,.0046,.13,.043)
            spot(y, j(at)+sec(.0031), socket, -21.5, pan,.3)
        n = sec(.144)
        strain = noise(n, [(0,-91),(68,-29),(183,-7),(263,-10),(414,0),(663,-7),
                           (903,-12),(1347,-38),(2306,-83)])
        spot(y, j(at)+sec(.009), edge(strain,.014,.108), level-6,pan,.32)

    # The secondary braces extend a little as the vehicle slides. Excite
    # their modes with small releases under a diminishing lateral load.
    # Use the deceleration in J_SETTLE, with the skid spent at J333.
    slip = np.random.default_rng(SEED + 317)
    for at, t, level, pos in [(317,318.1,-27.4,-.2),(319,320.1,-30.9,.21),(317,322.1,-32.,-.09)]:
        n = j(333) - j(t)
        drag = arc(n, [(0,0.),(sec(.045),1.),(j(324)-j(t),.69),
                       (j(329)-j(t),.31),(n,0.)])
        pulses = np.zeros(n)
        # Sites are spaced irregularly along the travel of the brace.
        steps = np.cumsum(drag)/SR
        sites = slip.uniform(.0008,.008,n//32).cumsum()
        ix = np.searchsorted(steps, sites[sites<steps[-1]])
        pulses[ix] = slip.uniform(.7,1.4,len(ix))*slip.choice([-1,1],len(ix))
        impulse = metal(FRAME,1.16,.79,.002,.12)
        response = convolve(pulses*drag,impulse)[:n]
        spot(pads[at],j(t),edge(response,.002,.033),level,pos,.34)
    for at, name in [(317,"Right pad"), (319,"Forward pad")]:
        assert not pads[at][:j(at)].any() and pads[at][j(at):j(at+1)].any()
        add(name, pads[at])



# --- The hand at the guarded button, then at the controller ---

def rub(seconds, fabric, rate, profile):
    """A fold moving under pressure. Small populations of fibres give way
    independently under a slower envelope, with a second, duller body sound.
    The rubber has fewer contacts, and a short irregular stick-slip component.
    """
    n = sec(seconds)
    shape = arc(n, [(round(frac*n), level) for frac, level in profile])
    slowly = randcurve(n,.023,.22)
    if fabric:
        bass = [(0,-92),(110,-33),(295,-6),(530,-2),(860,-8),(1070,-3),
                (1418,-13),(1740,-10),(2330,-36),(4210,-86)]
        top = [(0,-90),(839,-36),(1331,-12),(1803,-7),(2587,-1),(3100,-6),
               (4190,-3),(5743,-11),(7560,-24),(10240,-69)]
    else:
        bass = [(0,-85),(122,-16),(277,-1),(355,-6),(470,-3),(635,-9),
                (814,-4),(1183,-15),(1570,-23),(2486,-80)]
        top = [(0,-90),(448,-37),(754,-9),(1073,0),(1689,-8),(2122,-13),
               (2628,-10),(3654,-26),(5782,-74)]
    thick = noise(n, bass)
    thin = noise(n, top)
    packet = np.zeros(n)
    i = 0
    while i < n:
        i += round(rng.exponential(SR/rate))
        length = min(n-i,sec(rng.uniform(.0014,.012 if fabric else .021)))
        if length < 4:
            continue
        w = np.arange(length)/length
        packet[i:i+length] += gain(rng.uniform(-3.,3.))*smooth(w*6)*(1-w)**2
    packet = unit(packet)
    if fabric:
        # A moving crease starts in the outer weave and then compresses
        # the lining. Smooth and delay the pressure in the heavier layers.
        roll = np.hanning(sec(.042))
        liner = np.convolve(shape,roll/roll.sum(),mode='full')[:n]
        weave = (.21+packet)*thin
        return edge(.64*liner*thick*(1.+slowly) + .51*shape*weave,.003,.012)
    else:
        dry = .47*thick*(1.+slowly) + .34*thin*(.57+packet)
        # The grip sticks for a few milliseconds at a time. Excite the
        # compliant rubber once on each release, with no sustained squeal.
        slip = np.zeros(n)
        pos = sec(rng.uniform(.008,.021))
        while pos < n:
            many = rng.integers(4, 11)
            spacing = rng.uniform(.0027,.0065)
            for k in range(many):
                if pos >= n:
                    break
                slip[pos] = gain(rng.uniform(-3,3))*(1.-.49*k/many)
                pos += sec(spacing*rng.uniform(.79,1.27)*(1+.56*k/many))
            pos += sec(rng.uniform(.007,.054))
        response = metal([(291,1.,5),(561,.69,4),(915,.55,3),(1398,.17,2)],
                         rng.uniform(.82,1.12),1.,.00027,.14,.08)
        dry += .32*unit(convolve(slip,response)[:n])
    return edge(shape*dry,.003,.005)


def pushbutton():
    y = np.zeros_like(mix)
    # The square cap travels five millimetres under a rubber fingertip.
    # Soften the top end through the stop housing as finger pressure
    # increases. The spring snaps over at J353.
    def seat(at, x, level, contact):
        # A finite contact patch spreads each impulse in time. Keep a
        # little direct sound from inside the housing. Causal at cutoff.
        h = np.hanning(contact)
        h /= h.sum()
        h *= .82
        h[0] += .18
        spot(y,at,np.convolve(x,h),level,-.31,.26,delay=.00039)

    slide = rub(4/24,False,134,[(0,0),(.16,.49),(.31,.23),(.78,1),(1,0)])
    seat(j(349),slide,-27.2,21)
    off = j(353)
    seat(off-sec(.0173),metal(BUTTON,.55,.56,.0012,.22),-23.7,24)
    # Catch, damped return of the spring, then the pressure taken by
    # the flange. All three reach the ear through the same short paths.
    seat(off,metal(BUTTON,.97,.94,.0004,.35,.06),-18.35,10)
    seat(off+sec(.0048),metal(TOGGLE,.96,.49,.00036,.24),-29.1,18)
    seat(off+sec(.0098),-metal(DETENT,.81,.87,.0013,.2),-24.,31)
    add("Stop latch", y)


def hand():
    # Three unequal folds in the pressure cuff. The cloth binds as the
    # hand loads the detent, then the rubber shifts on the polished grip.
    # On the way back the last fold relaxes before the spring seats.
    y = np.zeros_like(mix)
    presses = [
        (433.6,.419,True,232,-22.7,-.23,
         [(0,0),(.18,.32),(.24,.19),(.36,1),(.46,.23),(.53,.06),
          (.65,.18),(.72,.6),(.84,.15),(1,0)]),
        (437.9,.269,False,137,-20.9,-.12,
         [(0,0),(.08,.33),(.21,.20),(.34,.59),(.49,1),(.59,.21),
          (.75,.12),(.83,.31),(1,0)]),
        (443.9,.204,True,152,-28.1,-.28,
         [(0,0),(.19,1),(.27,.21),(.58,.33),(.73,.14),(1,0)]),
        (457.1,.512,True,195,-22.8,-.24,
         [(0,0),(.12,.29),(.24,.79),(.31,.19),(.46,.08),(.52,.67),
          (.63,.28),(.69,1),(.77,.4),(.88,.13),(1,0)]),
        (464.3,.287,False,126,-23.8,-.09,
         [(0,0),(.22,.69),(.37,.33),(.51,1),(.63,.47),(.73,.23),(.81,.16),(1,0)]),
        (475.3,.206,False,101,-27.9,.03,
         [(0,0),(.24,.91),(.55,.38),(.71,.53),(1,0)]),
        (477.6,.259,True,134,-30.1,-.17,
         [(0,0),(.21,.59),(.55,.2),(.66,.45),(.74,.17),(1,0)])]
    for f,d,woven,rate,pk,pan,profile in presses:
        spot(y,j(f),rub(d,woven,rate,profile),pk,pan,.12,delay=.00034)
    add("Glove", y)

    y = np.zeros_like(mix)
    for frame, peak, scale in [(439,-14.1,1.),(469,-16.8,.89)]:
        spot(y,j(frame),metal(DETENT,scale,1.08,.00042,.32,.035),peak,.06,.14)
        # The covered pivot and the return spring have quite different masses.
        spot(y,j(frame)+sec(.0081 if frame==439 else .0031),
             metal(FRAME,scale*1.7,.64,.0013,.14),peak-5.7,.02,.15)
    for f, dur, pk in [(438.3,.315,-23.8),(461.4,.351,-24.6)]:
        boot = rub(dur,False,113,[(0,0),(.15,.74),(.38,.42),(.58,1),(.81,.35),(1,0)])
        spot(y,j(f),boot,pk,.12,.15)
    add("ACA", y)


def checks():
    y = np.zeros_like(mix)
    # Both mode controls to Auto, then a reach to the other bank. These
    # times are reconstructed. The last two straddle the J530 omission.
    # Follow the throw on each side of its snap, including the little
    # release of pressure where a rubber fingertip rides off the lever.
    for f, level, pan, travel, scale, damping, room in [
            (491.75,-21.4,-.31,.027,1.02,1.04,.24),
            (500.20,-21.0, .37,.014, .97, .88,.36),
            (523.65,-20.3,-.19,.043, .82, .85,.24),
            (539.33,-21.8,-.25,.018, .87, .91,.27)]:
        at = j(f)
        pre = at - sec(travel)
        feel = metal(DETENT,.83*scale,.64,.0018,.21)
        spot(y,pre,feel,level-6.5,pan,room)
        snap = metal(TOGGLE,scale,damping,.00032,.36/damping)
        spot(y,at,snap,level,pan,room)
        if f < 510:
            # Paired selectors. The far one has the shorter stroke.
            step = metal(TOGGLE,.71,.48,.00037,.39)
            spot(y,at+sec(.0058*damping),step,level-6.,pan,room)
        else:
            # Override, then arm. More travel in the first, a harder
            # mechanical stop in the second and the same panel behind both.
            back = metal(FRAME,2.31,.72,.0013,.16)
            spot(y,at+sec(.003),back,level-4.5,pan,.25)
            if f > 530:
                spot(y,at+sec(.009),-metal(TOGGLE,.92,.53,.00051,.18),
                     level-5.1,pan,room)
        if travel > .02:
            rub_time = travel + .054
            tip = rub(rub_time,False,158,[(0,0),(.29,.7),(.53,.39),(.77,1),(1,0)])
            spot(y,pre-sec(.031),tip,level-7.5,pan*.94,room)
    add("Switch bank", y)


def master():
    # Linear at all times. Dither is one LSB peak TPDF per channel.
    safety = min(1., gain(-6.) / np.max(np.abs(mix)))
    q = np.rint(mix * (32768*safety) + rng.random(mix.shape) - rng.random(mix.shape))
    assert np.max(np.abs(q)) < 32768 * gain(-3)
    tmp = OUT / ".ambience.tmp"
    path = OUT / "ambience.wav"
    with wave.open(str(tmp), 'wb') as w:
        w.setparams((2, 2, SR, 0, "NONE", "not compressed"))
        w.writeframes(q.astype('<i2').tobytes())
    with wave.open(str(tmp), 'rb') as w:
        assert w.getparams()[:4] == (2, 2, SR, N)
        pcm = np.frombuffer(w.readframes(N), '<i2').astype(float).reshape(N, 2)/32768
    assert -.2 < np.corrcoef(pcm.T)[0,1] < .9
    assert np.all(np.any(pcm.reshape(-1, 48, 2),axis=(1,2)))
    tmp.replace(path)
    print(path, N, 'sample pairs', 'gain', safety)
    print("dBFS peak, RMS", 20*np.log10([abs(pcm).max(),rms(pcm)]))
    print("stereo",np.corrcoef(pcm.T)[0,1])
    return pcm, safety



# --- Measurements on the reopened 16-bit file ---

def db(value):
    return 20 * np.log10(value)


def bands(x):
    # Sum channel energies. Count both frequency signs for every bin
    # except DC and (for an even-length signal) Nyquist.
    power = np.sum(np.abs(np.fft.rfft(x, axis=0))**2, axis=1)
    power[0] *= .5
    if len(x) % 2 == 0:
        power[-1] *= .5
    freq = np.fft.rfftfreq(len(x), 1/SR)
    lo = np.searchsorted(freq, 200)
    hi = np.searchsorted(freq, 2000, side='right')
    energy = np.array([power[:lo].sum(), power[lo:hi].sum(), power[hi:].sum()])
    assert np.isclose(energy.sum(), (len(x)*rms(x))**2)
    return 100 * energy / energy.sum()


def report(pcm, safety):
    """Rebuild the meter tables only. Keep the listening plan in the notes."""
    path = OUT / "SOUNDNOTES.md"
    marker = "## Measurements"
    head = path.read_text(encoding="utf8").split(marker)[0] if path.exists() else ""
    lines = [head.rstrip(), "", marker, ""]
    write = lines.append

    def table(header, rows):
        write("| " + " | ".join(header) + " |")
        write("|---" + "|---:"*(len(header)-1) + "|")
        for row in rows:
            write("| " + " | ".join(row) + " |")
        write("")

    def levels(x):
        return [f"{db(np.max(abs(x))):.2f}", f"{db(rms(x)):.2f}"]

    def summary(name, x):
        return [name, *levels(x), f"{np.corrcoef(x.T)[0,1]:.4f}",
                f"{db(rms(x.mean(axis=1))):.2f}", *(f"{v:.3f}%" for v in bands(x))]

    write(f"`ambience.wav` has **{len(pcm)/SR:.3f} s** at {SR:,} Hz, stereo 16-bit PCM. "
          f"There are {len(pcm):,} sample pairs and {pcm.size:,} individual samples. "
          "The specified audio duration is 16 samples per channel shorter than 863 frames at 24 fps. "
          "Only the end of J863 is trimmed. Every frame onset remains at (J − 1) × 2,000 samples.")
    write("")
    write("The mix measurements use the PCM read back from disk. Levels are in dBFS with 1.0 as full scale. "
          "Peak takes the larger channel magnitude. RMS averages power across both channels. "
          "Mono is the average of L and R. Spectral shares use the squared DFT magnitudes of each channel, "
          "summed over each full interval. The middle band includes both endpoints.")
    write("")
    table(["Range", "Peak", "RMS", "L/R correlation", "Mono RMS", "Below 200 Hz", "200 Hz–2 kHz", "Above 2 kHz"],
          [summary("Full file",pcm)] + [summary(f"S{i}",pcm[a:b])
          for i,(a,b) in enumerate(zip(TC,TC[1:]),1)])
    span = sec(.1)
    hop = sec(.02)
    blocks = pcm[:N//hop*hop].reshape(-1,hop,2)
    low = np.sqrt(np.min(np.mean(blocks**2,axis=(1,2))))
    write(f"First and last 100 ms RMS are {db(rms(pcm[:span])):.2f} and {db(rms(pcm[-span:])):.2f} dBFS. "
          f"The quietest complete 20 ms block measures {db(low):.2f} dBFS. "
          f"Mono costs {db(rms(pcm)/rms(pcm.mean(axis=1))):.2f} dB. "
          "Both ends run at their shot level. The editor owns the film fades.")
    write("")
    write("### Source RMS by shot")
    write("")
    write("Levels include placement, short cabin reflections and all crossfades, before 16-bit dither. "
          "A dash means the source is absent. The window bracket spills 24 ms into S2.")
    write("")
    full = {name: np.sqrt(np.average(np.square(levels),weights=np.diff(TC)))
            for name,levels in meters.items()}
    rows = []
    for name, values in meters.items():
        rows.append([name] + [f"{db(x*safety):.2f}" if x else "—" for x in [full[name]]+values])
    table(["Source", "Full file", "S1", "S2", "S3", "S4", "S5", "S6"],rows)
    write(f"The liner air runs {db(max(full.values())/full['Liner air']):.2f} dB below the loudest source "
          "over the full stem. S4 includes the short live interval before the latch. "
          "The descent mount goes to zero at sample 704,000 and never returns.")
    write("")
    write("### Timing checks")
    write("")
    write("Each level below covers the indicated picture frames, inclusive. Sample offsets start at zero.")
    write("")
    rows = []
    for a,b,label in [(247,247,"Right probe"),(253,253,"Aft probe"),(255,255,"Left probe"),
                      (317,317,"Right pad"),(319,319,"Forward pad"),
                      (340,352,"Driven"),(353,353,"Stop"),(354,401,"Fans clear the stone"),
                      (439,439,"Break detent"),(469,469,"Re-centre"),
                      (490,502,"Both selectors"),(522,525,"Override"),(538,544,"Arm"),
                      (545,644,"Pause"),
                      (670,776,"Transmission space"),(777,863,"Clean tail")]:
        rows.append([label, f"J{a}" + (f"–{b}" if b != a else ""), f"{j(a):,}",
                     *levels(pcm[j(a):min(N,j(b+1))])])
    table(["Cue","Frames","First sample","Peak","RMS"],rows)
    write("### Edits")
    write("")
    write("Each shot change uses a 48 ms crossfade centred on its first frame. "
          "J530 uses an equal-power crossfade over the 82-frame omission. "
          "The largest absolute step between adjacent samples is measured in either channel "
          "within ±100 ms of the cut. The last column measures only the two samples straddling the cut.")
    write("")
    rows = []
    for name,at in zip(["S1 → S2","S2 → S3","S3 → S4","S4 → S5","J530 edit","S5 → S6"],
                       [*TC[1:5],j(530),TC[5]]):
        area = abs(np.diff(pcm[at-span:at+span+1],axis=0))
        i,c = np.unravel_index(np.argmax(area),area.shape)
        step = area[i,c]
        rows.append([name, f"{at/SR:.6f}", "LR"[c], f"{(i+1-span)*1000/SR:+.2f}",
                     f"{int(step*32768)}", f"{step:.7f}", f"{db(step):.2f}",
                     f"{max(abs(pcm[at]-pcm[at-1])):.7f}"])
    table(["Edit","Time (s)","Channel","Offset (ms)","PCM counts","Max step (FS)","Step (dBFS)","At cut (FS)"],rows)
    write("### Peak and RMS by second")
    write("")
    table(["Time (s)", "Peak", "RMS"],
          [[f"{a/SR:.3f}–{min(N,a+SR)/SR:.3f}", *levels(pcm[a:a+SR])] for a in range(0,N,SR)])
    tmp = path.with_suffix(".tmp")
    tmp.write_text("\n".join(lines), encoding="utf8")
    tmp.replace(path)
    print(path)


def main():
    global rng
    rng = np.random.default_rng(SEED)
    mix.fill(0)
    meters.clear()
    air()
    motor(True)
    motor(False)
    flex = descent()
    window(flex)
    valves()
    gauge()
    hinges()
    feet()
    pushbutton()
    hand()
    checks()
    report(*master())


if __name__ == '__main__':
    main()
