"""Columbia, bars 31–35. Render from any directory with Python 3 and NumPy.

One continuous performance, four acoustic perspectives. No sound files,
rendered images or external synthesis libraries are inputs to the mix.
"""
from pathlib import Path
import wave

import numpy as np


OUT = Path(__file__).resolve().parent
SR, FPS = 48000, 24
SPF = SR // FPS
FRAMES = (70, 141, 70, 70)
LIMITS = np.cumsum((0, *FRAMES)) * SPF
COUNT = int(LIMITS[-1])
CUTS = LIMITS[1:-1]
DISSOLVE = int(.048 * SR)
LIFT = (LIMITS[1] + 35 * SPF) / SR   # S2, frame 36
LOS = LIMITS[3] + 52 * SPF            # S4, frame 53
# Run the room before and after the cut. Trim after filtering & reflections.
N = 16 * SR
PAD = (N - COUNT) // 2
TAKE = slice(PAD, PAD + COUNT)
T = (np.arange(N) - PAD) / SR
HZ = np.fft.rfftfreq(N, 1/SR)
LOG_HZ = np.log2(np.maximum(HZ, 1.))
TAU = 2 * np.pi


def gain(db):
    return np.power(10., np.asarray(db) * .05)


def rms(x):
    return np.sqrt(np.mean(x*x))


def unit(x):
    return x / rms(x[TAKE])


def curve(points):
    """Amplitude transfer, specified in dB at irregular intervals in octaves."""
    f, level = np.array(points).T
    return gain(np.interp(LOG_HZ, np.log2(f), level))


def noise(rng, points):
    """A full-length random pressure history with this spectral envelope."""
    spectrum = rng.standard_normal(HZ.size) + 1j*rng.standard_normal(HZ.size)
    spectrum *= curve(points)
    spectrum[0] = spectrum[-1] = 0.
    return unit(np.fft.irfft(spectrum, n=N))


def wander(rng, hz):
    """Smooth, bounded, nonperiodic fluctuations of loading, flow, etc."""
    step = int(SR / (hz * 15))
    # Synthesize slowly changing variables at a lower rate, including handles.
    t = np.arange(-step, N+2*step, step)
    f = np.fft.rfftfreq(len(t), step/SR)
    v = np.fft.irfft(np.fft.rfft(rng.standard_normal(len(t))) *
                     np.exp(-.5*(f/hz)**2), n=len(t))
    v -= v.mean()
    return np.interp(np.arange(N), t, np.tanh(.72*v/rms(v)))


def swell(centre, up, down):
    """Unit crest with two different Gaussian shoulders (seconds)."""
    t = T - centre
    return np.exp(-.5*(t/np.where(t < 0, up, down))**2)


def airflow(lag):
    """One uneven surge followed by a lull, first at the duct, then the page.

    This controls turbulence only. Shaft, mount and sound travelling through
    the metal continue independently while the air moves across the cabin.
    """
    return (2.15*swell(LIFT-.51+lag,.26,.23)
            - 3.35*swell(6.22+lag,.94,1.28))


def perspective(gains):
    """Sample-locked raised cosine crossfades of the same running source."""
    a = np.empty(N)
    a[:PAD + CUTS[0]] = gains[0]
    h = DISSOLVE // 2
    w = .5 - .5*np.cos(np.linspace(0, np.pi, DISSOLVE))
    for k, cut in enumerate(CUTS):
        i = PAD + cut
        a[i-h:i+h] = gains[k] + w*(gains[k+1] - gains[k])
        a[i+h:] = gains[k+1]
    return a


def cabin_return(rng, fft, side):
    """Short reflections from enamel, glass and a much softer couch behind.

    The offsets below are excess travel time in milliseconds. A sparse first
    group decays into a diffuse component with a ~115 ms decay to -60 dB.
    Each side gets a different path to the ear through the same small volume.
    """
    ir = np.zeros(N)
    for ms, level in ((1.72,.54), (3.31,.43), (5.53,.36), (6.9,-.29),
                      (8.37,.26), (11.1,.22), (14.5,-.18), (17.8,.14)):
        arrival = ms + rng.uniform(-.48,.48) + side*rng.uniform(-.2,.2)
        ir[int(SR*arrival/1000)] += level*rng.uniform(.78,1.14)
    s = np.arange(int(.15*SR)) / SR
    tail = (1-np.exp(-s/.004))*np.exp(-s/.0166)*rng.standard_normal(s.size)
    start = round(.006*SR)
    ir[start:start+len(tail)] += .61 * tail / np.linalg.norm(tail)
    filt = curve([(12,-40),(48,-8),(115,-2),(300,0),(960,-2),
                  (2000,-5),(4800,-14),(8500,-30),(18000,-65)])
    return np.fft.irfft(fft * np.fft.rfft(ir) * filt, n=N)


def loudest_rms(x, ms):
    w = round(ms*.001*SR)
    squares = np.cumsum(np.r_[0., x*x])
    return np.sqrt(np.max(squares[w:]-squares[:-w])/w)


def place(src, db, pan, treble, wet, seed, spot=False):
    """One mono source to stereo. Positive pan is screen right.

    Split direct sound smoothly to let the far ear hear less top. Reflections
    remain short and are progressively stronger relative to distant sources.
    Pan and gain change on the cut. Keep the interaural time offset constant
    to avoid flanging across the short dissolves.
    """
    rng = np.random.default_rng(seed)
    norm = loudest_rms(src, 60) if spot else rms(src[TAKE])
    src = src/norm
    fft = np.fft.rfft(src)
    pan = np.array(pan)
    direct = gain(db) / np.sqrt(1 + gain(wet)**2)
    shift = .00060*pan.mean()
    y = np.empty((COUNT,2))
    for ch, ear in enumerate((-1, 1)):
        # Short interaural delay for low frequencies. At higher frequencies
        # keep the phase difference below 90 degrees for a clean mono sum,
        # and let intensity differences carry the directional information.
        delay = max(0, -ear*shift)
        direct_fft = fft * np.exp(-1j*1.39*np.tanh(TAU*HZ*delay/1.39))
        high = np.fft.irfft(direct_fft * (HZ*HZ/(HZ*HZ + 710**2)), n=N)
        low = np.fft.irfft(direct_fft,n=N) - high
        body = perspective(direct * np.sqrt(1 + .73*ear*pan))
        detail = perspective(direct * gain(treble) * np.sqrt(1 + ear*pan))
        direct_ear = low*body + high*detail
        room = cabin_return(rng, fft, ear)
        room *= (rms(src[TAKE])/rms(room[TAKE]))
        y[:,ch] = (direct_ear + perspective(direct*gain(wet))*room)[TAKE]
    return y


def machinery(rng):
    """Two transmission paths from the same loaded fan and its mounts."""
    load = wander(rng, .33)
    slip = wander(rng, 1.21)
    # A shaft and a low, nearly synchronous vibration conducted by the frame.
    # No fixed musical intervals between the two drives. The upper orders
    # spread with turbulence, leaving only a little periodic sound in the air.
    shaft = TAU/SR*np.cumsum(79.32 + .29*load + .067*slip)
    mount = TAU/SR*np.cumsum(78.61 + .15*wander(rng,.42))
    torque = .32*np.sin(shaft) + .175*np.sin(mount+1.1)
    torque += .12*np.sin(2*shaft + .74) + .059*np.sin(3*mount - .2)
    modes = noise(rng, [(19,-55),(33,-14),(46,-5),(61,-1),(68,-5),
                        (79,1),(96,-5),(119,-7),(135,-1),(148,-8),
                        (173,-10),(213,-6),(238,-14),(294,-16),
                        (336,-10),(372,-18),(535,-24),(880,-34),
                        (1600,-42),(3400,-57),(6500,-80)])
    ring = noise(rng, [(52,-56),(110,-25),(171,-18),(212,-8),
                       (255,-9),(298,-2),(322,-12),(448,-5),(490,-12),
                       (629,-10),(787,-17),(1050,-26),(1970,-36),(4600,-68)])
    # Through the seal we pick up the larger hatch panel as well as the
    # retainer. Let the two surfaces vibrate under the same shaft load,
    # with different resonances and less transfer of the low rumble.
    panel = noise(np.random.default_rng(117),
                  [(19,-48),(35,-14),(52,-6),(72,-1),(94,-6),(115,-3),
                   (142,0),(158,-7),(189,-6),(223,-12),(260,-17),
                   (340,-20),(550,-28),(1100,-48),(2500,-75)])
    structure = ((.55*modes + .83*panel + torque)*gain(.61*load + .62*wander(rng,.94)) +
                 .35*ring*gain(1.1*slip - .82*load))
    duct = noise(rng, [(26,-69),(55,-12),(84,-3),(113,-1),(146,1),
                       (166,-2),(203,-2),(253,-4),(311,-8),(374,-6),
                       (443,-11),(540,-9),(618,-10),(698,-15),
                       (1020,-14),(1660,-23),(2340,-28),(4000,-38),(9200,-67)])
    blades = noise(rng, [(60,-80),(324,-38),(438,-19),(473,-6),(495,-15),
                         (540,-7),(556,0),(579,-9),(690,-17),(850,-27),
                         (1020,-22),(1112,-15),(1240,-23),(1740,-40),(3100,-72)])
    # A small eccentricity changes the clearance once a revolution. Keep
    # the blade sound soft, with no steady oscillator above the airflow.
    clearance = 1 + .19*np.sin(shaft + .56) + .072*np.sin(2*shaft + 1.46)
    passing = shaft*7 + .93*wander(rng,2.8)
    whir = .178*np.sin(passing) + .059*np.sin(2*passing + 1.7*wander(rng,4.2))
    # The finer eddies in the grille die out first when flow eases.
    # Split the same air signal so there is no phase step as it changes.
    flow = airflow(0.)
    fine = np.fft.irfft(np.fft.rfft(duct) * (HZ**2/(HZ**2 + 285**2)), n=N)
    duct += fine*(gain(1.44*flow) - 1)
    blower = (duct*(1+.046*np.sin(passing))*gain(1.40*load + .78*slip)
              + (.265*blades + whir)*clearance*gain(1.6*wander(rng,.82) + .47*flow)
              + .113*np.sin(2*shaft+1.75))
    return structure, blower


def draught(rng):
    """A weak cross-flow grazing the cabin side of the sealed port."""
    under = noise(rng, [(25,-72),(68,-18),(100,-6),(137,0),(164,-1),
                        (211,-1),(240,-4),(317,-2),(460,-6),(630,-10),
                        (750,-9),(980,-15),(1400,-20),(3000,-40),(7200,-80)])
    air = noise(rng, [(94,-60),(273,-19),(405,-9),(611,-2),(803,-3),
                      (1220,-2),(1418,-6),(1900,-11),(2180,-17),
                      (3100,-20),(4600,-22),(5800,-26),(8200,-36),
                      (11100,-55),(15200,-79)])
    flow = (1.80*wander(rng,.49) + .66*wander(rng,1.95)
            + airflow(.42)
            + .98*swell(.60,.22,.28) + 1.22*swell(9.73,.24,.19)
            - 2.25*swell(13.22,1.56,2.21))
    return under*gain(flow*.48) + .49*air*gain(1.43*flow + .84*wander(rng,4.6))


def return_air(rng):
    """Diffuse continuous floor low in the mix."""
    shape = [(22,-66),(54,-18),(86,-7),(142,-2),(222,-4),(295,-3),
             (453,-8),(720,-10),(1470,-15),(2050,-21),(3600,-26),
             (7400,-40),(12900,-66)]
    middle = noise(rng, shape)
    level = perspective(gain([-55.,-53.6,-55.2,-55.9]))
    return np.stack([(level*unit(.74*middle + noise(rng, shape)) *
                      gain(.8*wander(rng,.5)))[TAKE] for _ in range(2)],axis=1)


def earpiece(rng):
    """Only the very small air path from a distant open receiver."""
    # A broad shoulder keeps the tiny driver from whistling through the
    # lull in the draught. Let the noise ease slowly under the Earth hold.
    hush = noise(rng, [(155,-80),(370,-40),(510,-22),(680,-10),(900,-7),
                       (1200,-9),(1530,-5),(1890,-1.75),(2220,-1.6),(2470,0),
                       (2700,-2),(2890,-9),(3120,-20),(3500,-40),(4200,-68)])
    return hush*gain(.88*wander(rng,1.2) + .58*wander(rng,8.0)
                     - 3.55*swell(6.28,1.1,1.29))


def loss_of_signal(x):
    """Take out the receiver alone, including its reflections, by S4 f53."""
    w = round(.135*SR)
    x[LOS-w:LOS] *= (.5+.5*np.cos(np.linspace(0,np.pi,w)))[:,None]
    x[LOS:] = 0
    return x


def flex(rng, x, centre, weight, base, length):
    """A minute release of tension. A few inharmonic damped modes excited
    by a rubbing fibre. Each impulse starts and ends at zero displacement."""
    start = PAD + round(SR*centre)
    u = np.arange(round(SR*length))/SR
    shape = (1-np.exp(-u/.00038))**2 * np.exp(-7*u/length)
    shape *= np.minimum(1, (length-u)/.002)
    pulse = np.zeros_like(u)
    for f, a in ((.71,.54),(1.,1.),(1.63,.72),(2.37,.4),(3.24,.27)):
        phase = rng.uniform(0,TAU)
        pitch = f*base*rng.uniform(.966,1.042)
        pulse += a*np.sin(phase + TAU*pitch*u*(1 - .026*u/length))
    x[start:start+len(u)] += weight*shape*pulse


def checklist(rng):
    """One small left-hand lift. Paper friction changes as the crease loads."""
    fibre = noise(rng, [(190,-65),(460,-21),(630,-9),(884,-8),(1040,-4),
                        (1320,-10),(1640,-4),(2200,-7),(2700,-4),(3140,-9),
                        (3600,-7),(4650,-12),(5840,-17),(8110,-27),(10100,-35),
                        (12800,-52),(17500,-84)])
    sheet = noise(rng, [(60,-75),(180,-18),(269,-5),(337,-4),(472,-6),
                        (583,0),(656,-5),(858,-6),(989,-14),(1320,-15),
                        (1720,-20),(2500,-32),(6100,-77)])
    # Fine uneven slip followed by softer release of the edge back into the band.
    body = np.zeros(N)
    fine = np.zeros(N)
    grains = np.zeros(N)
    for off, rise, fall, amp in ((-.119,.064,.044,.28),(-.024,.036,.065,.68),
                                 (.052,.015,.042,.38),(.181,.027,.067,.17),
                                 (.452,.084,.049,.15),(.583,.037,.083,.22)):
        env = amp*swell(LIFT+off, rise, fall)
        body += env
        # On the way back the paper is already up against the cloth band.
        # Let the sheet bend again with very little sliding friction.
        slide = .84 if off > .3 else 1.
        fine += env*rng.uniform(.69,1.24)*slide
        pos = -rise
        while pos < fall*1.3:
            strength = rng.uniform(.60,1.18)*amp*slide
            flex(rng,grains,LIFT+off+pos,strength,
                 rng.uniform(1060,2130),rng.uniform(.005,.018))
            pos += rng.uniform(.004,.016)
    for off, amp, pitch in ((-.048,.62,676),(.004,1.35,806),(.019,.77,920),
                            (.142,.35,670),(.537,.43,574)):
        flex(rng,grains,LIFT+off,amp,pitch,.036)
    rub = fibre*fine*gain(3.4*wander(rng,46.)+2.1*wander(rng,121.))
    return .42*rub + .75*sheet*body*gain(2.5*wander(rng,20.)) + 1.22*grains


def tether(rng):
    """Slower, woollier grain of a sewn fold, with no impact at its tip."""
    fibres = noise(rng, [(60,-70),(165,-25),(234,-10),(416,-5),(561,-6),
                         (783,-1),(916,-6),(1240,-3),(1446,-8),(1740,-6),
                         (2250,-11),(3250,-18),(4380,-20),(6490,-34),(9600,-65)])
    grain = np.zeros(N)
    bends = np.zeros(N)
    slip = np.zeros(N)
    for centre, span, amp in ((.744,.184,.91),(.998,.102,.45),
                              (2.312,.204,.69),(3.51,.26,.71),
                              (5.60,.16,.49),(9.901,.318,.66)):
        bend = amp*swell(centre,.37*span,.53*span)
        bends += bend
        # Only a quick bend drags the yarns audibly across one another.
        slip += bend*min(1., .20*amp/span)
        pos = -span*.75
        while pos < .85*span:
            level = amp*np.exp(-3.8*(pos/span)**2)*rng.uniform(.61,1.19)
            flex(rng,grain,centre+pos,level,rng.uniform(450,1130),.028)
            pos += rng.uniform(.006,.016)*(1+abs(pos)/span)
    body = np.fft.irfft(np.fft.rfft(fibres)/(1 + (HZ/1750)**4), n=N)
    rub = body*bends + (fibres-body)*(.35*bends + .56*slip)
    return .74*rub*gain(2.8*wander(rng,20.) + 2*wander(rng,5.6)) + grain


def scene():
    # Four gains, pans, high shelves and reflected/direct ratios for S1–S4.
    # The two spot faders use a 60 ms reference. Their long gaps stay empty.
    stem = {}
    structure, blower = machinery(np.random.default_rng(11075))
    stem["Retainer"] = place(structure, [-29.4,-34,-30.2,-28.2],
        [.30,.23,.29,.15], [0,-2.4,-.4,1.7], [-9,-5,-8.6,-13], 410)
    # Turbulence on a broad surface. Two parts of the same moving air
    # stream are individually random and move together under a surge.
    air_db = [-28.6,-31.6,-28.8,-27.9]
    left = place(draught(np.random.default_rng(3587)), air_db,
        [-.55,-.35,-.54,-.64], [0,-1.3,-.1,.8], [-8,-5,-8.5,-10], 562)
    right = place(draught(np.random.default_rng(726)), air_db,
        [.46,.32,.44,.53], [-.5,-1.8,-.6,.2], [-7,-4,-7.9,-9.4], 63)
    stem["Liner air"] = .77*left + .638*right
    stem["Tether"] = place(tether(np.random.default_rng(374)),
        [-37.8,-40.3,-38.3,-37.8], [.43,.31,.42,.53],
        [.8,-1.4,.6,1.4], [-11,-7,-10,-12], 197, spot=True)
    stem["Checklist"] = place(checklist(np.random.default_rng(5376)),
        [-35.5]*4, [-.57]*4, [0]*4, [-8.0]*4, 1969, spot=True)
    stem["Room tone"] = return_air(np.random.default_rng(1176))
    stem["Aft blower"] = place(blower, [-31.9,-28.9,-31.7,-33.5],
        [-.26,-.31,-.29,-.24], [-2.8,-.5,-2.6,-3.9], [-3,-5,-3.2,-2.1], 262)
    # The couch absorbs much of the return. As the view angles left from
    # the lower-right seal the earpiece stays well off to the right.
    stem["Receiver"] = loss_of_signal(place(earpiece(np.random.default_rng(1083)),
        [-48.2,-46.84,-48.24,-48.4], [.55,.44,.55,.75],
        [-.8,-.45,-1.,-1.3], [-6.7,-7.8,-6.6,-6.2], 930))
    # Suppress inaudible FFT tails between the isolated actions. All windows
    # are many decay times outside the events and their acoustic returns.
    stem["Tether"][LIMITS[3]:] = 0.
    stem["Checklist"][:LIMITS[1]] = 0.
    stem["Checklist"][LIMITS[2]:] = 0.
    return stem


def render():
    layers = scene()
    mix = sum(layers.values())
    assert mix.shape == (702000,2) and np.isfinite(mix).all()
    master = min(gain(-24.8)/rms(mix), gain(-4.)/np.max(np.abs(mix)))
    for a in layers.values():
        a *= master
    # TPDF dither once at the final 16-bit conversion. No compression or fade.
    rng = np.random.default_rng(53135)
    samples = np.rint(mix*master*32768 + rng.random(mix.shape) - rng.random(mix.shape))
    assert np.max(np.abs(samples)) < 32768*gain(-3.)
    pcm = samples.astype('<i2')
    pending = OUT / '.ambience.pending.wav'
    with wave.open(str(pending), 'wb') as output:
        output.setparams((2,2,SR,COUNT,'NONE','not compressed'))
        output.writeframes(pcm.tobytes())
    with wave.open(str(pending),'rb') as source:
        assert source.getparams()[:4] == (2,2,SR,COUNT)
        raw = np.frombuffer(source.readframes(COUNT),dtype='<i2').reshape(COUNT,2)
    assert np.array_equal(raw,pcm)
    pending.replace(OUT/'ambience.wav')
    return layers, raw.astype(float)/32768


def db(x):
    return 20.*np.log10(x)


def energy(x):
    """Share of stereo energy in the three bands. Use all samples with
    uniform weighting. Count each conjugate pair twice, endpoints once."""
    hz = np.fft.rfftfreq(len(x), 1/SR)
    p = np.sum(np.abs(np.fft.rfft(x, axis=0))**2, axis=1)
    p[1:] *= 2
    if len(x) % 2 == 0:
        p[-1] *= .5
    assert np.isclose(p.sum()/len(x), np.sum(x*x))
    bands = [p[hz<200], p[(hz>=200) & (hz<=2000)], p[hz>2000]]
    return np.array([b.sum() for b in bands])*100/p.sum()


def audio_report(layers, mix):
    """Return a Markdown report from the decoded PCM and the final faders."""
    sections = list(zip(LIMITS[:-1], LIMITS[1:]))
    assert not np.any(layers["Receiver"][LOS:])
    assert np.max(np.abs(mix)) < gain(-3)
    notes = [
        "## Measurements",
        "",
        f"The decoded `ambience.wav` is {SR:,} Hz stereo signed 16-bit PCM. "
        f"Each channel has {len(mix):,} samples, for {mix.size:,} values "
        f"across both channels. The track runs exactly {len(mix)/SR:.3f} s "
        f"or {len(mix)//SPF} frames at {FPS} fps.",
        "",
        "Peak is the largest absolute sample on either channel. RMS averages "
        "squared sample values across both channels. Both use dBFS, with "
        "32768 as full scale. The final row covers the last fractional second.",
        "",
        "| Seconds | Peak | RMS | Left RMS | Right RMS | L/R correlation |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for i,j in [(0,COUNT)] + [(i,min(COUNT,i+SR)) for i in range(0,COUNT,SR)]:
        x = mix[i:j]
        label = "Whole" if j-i==COUNT else f"{i/SR:g}–{j/SR:g}"
        corr = np.corrcoef(x.T)[0,1]
        assert -.2 < corr < .9
        notes.append(f"| {label} | {db(np.max(abs(x))):.2f} | {db(rms(x)):.2f} | "
                     f"{db(rms(x[:,0])):.2f} | {db(rms(x[:,1])):.2f} | {corr:.3f} |")
    notes.extend([
        "",
        "### Layer RMS by shot in dBFS",
        "",
        "Levels include panning, reflections, perspective and master gain "
        "before dither. An em dash marks an inactive source. Each measurement "
        "includes the full shot, including gaps between movements.",
        "",
        "| Layer | S1 | S2 | S3 | S4 |",
        "|---|---:|---:|---:|---:|",
    ])
    def row(name, values):
        notes.append("| "+name+" | "+" | ".join(values)+" |")
    for name,x in [*layers.items(),("PCM mix",mix)]:
        levels = [rms(x[i:j]) for i,j in sections]
        row(name,[f"{db(v):.2f}" if v else "—" for v in levels])
    gaps = []
    for i,j in sections:
        top = max(rms(x[i:j]) for x in layers.values())
        gaps.append(db(top/rms(layers["Room tone"][i:j])))
    assert all(20 <= g <= 30 for g in gaps)
    row("Bed below leading layer, dB",[f"{g:.2f}" for g in gaps])
    notes.extend([
        "",
        "### Energy and stereo",
        "",
        "Band shares come from the sum of both channels’ squared FFT "
        "magnitudes across each full interval. The middle band includes "
        "both boundary frequencies. Mono uses the average of left and right.",
        "",
        "| Interval | Below 200 Hz | 200 Hz to 2 kHz | Above 2 kHz | L/R correlation | Mono change, dB |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for k,(i,j) in enumerate([(0,COUNT)] + sections):
        x = mix[i:j]
        row("Whole" if k==0 else f"S{k}", [f"{v:.2f}%" for v in energy(x)] +
            [f"{np.corrcoef(x.T)[0,1]:.3f}", f"{db(rms(x.mean(axis=1))/rms(x)):.2f}"])
    notes.extend([
        "",
        "### Continuity",
        "",
        "The window extends 100 ms each side of the edit. The two channel "
        "columns give the largest absolute step between adjacent samples "
        "in 16-bit counts. The last two columns use fractions of full scale "
        "and take the larger step across channels.",
        "",
        "| Picture event | Seconds | Left | Right | Window maximum | Exactly at edit |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    events = [(35*SPF,"S1 f36"),(CUTS[0],"S1 to S2"),(CUTS[1],"S2 to S3"),
              (CUTS[1]+35*SPF,"S3 f36"),(CUTS[2],"S3 to S4"),
              (CUTS[2]+35*SPF,"S4 f36"),(LOS,"S4 f53 · radio out")]
    h = SR//10
    for n,name in events:
        diffs = np.abs(np.diff(mix[n-h:n+h+1],axis=0))
        l,r = np.max(diffs,axis=0)*32768
        step = np.max(np.abs(mix[n]-mix[n-1]))
        notes.append(f"| {name} | {n/SR:.6f} | {l:.0f} | {r:.0f} | "
                     f"{np.max(diffs):.6f} | {step:.6f} |")
    # Look at each possible 100 ms span, including the first and last.
    def moving_power(x):
        sq = np.cumsum(np.r_[0.,np.mean(x*x,axis=1)])
        return (sq[h:]-sq[:-h])/h
    power = moving_power(mix)
    paper = moving_power(layers["Checklist"])
    centre = (np.argmax(paper) + h/2) / SR
    bed = moving_power(layers["Room tone"])
    leading = np.zeros_like(bed)
    for name, layer in layers.items():
        if name != "Room tone":
            np.maximum(leading, moving_power(layer), out=leading)
    assert power.min() > 0 and bed.min() > 0
    gap = 10*np.log10(leading/bed)
    assert gap.min() >= 20 and gap.max() <= 30
    notes.extend([
        "",
        f"The first and last 100 ms measure {db(rms(mix[:h])):.2f} and "
        f"{db(rms(mix[-h:])):.2f} dBFS RMS. The quietest 100 ms interval "
        f"measures {db(np.sqrt(power.min())):.2f} dBFS RMS. "
        f"Across all {len(gap):,} possible 100 ms windows, room tone stays "
        f"{gap.min():.2f} to {gap.max():.2f} dB below the loudest layer in each window.",
        "",
        f"The loudest 100 ms of paper movement occur around {centre:.3f} s "
        f"at {db(np.sqrt(paper.max())):.2f} dBFS RMS. The lift falls at "
        f"{LIFT:.3f} s. The receiver and its reflections are zero from "
        f"stereo sample frame {LOS:,} onward, counting from zero. The remaining "
        f"{(COUNT-LOS)/SR:.3f} s of cabin sound measure {db(rms(mix[LOS:])):.2f} dBFS RMS.",
    ])
    return "\n".join(notes) + "\n"


if __name__ == "__main__":
    stems, audio = render()
    print(audio_report(stems,audio),end="")
