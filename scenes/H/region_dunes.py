"""H | The folds that come back.

A curved, mobile Ténéré floor with one diffuse material. The large dunes
are geometry. Two small-scale transport experiments and a map of exposed
slopes and basin edges are packed with the far mineral survey.

Chart units are kilometres at H130. u points NW (306°) and v SW (216°).
In the S2 opening look around -8 < u < 27, 109 < v < 145. Lighting comes
from the common world and filtered Sun. Nothing needs Python after build.
"""

import math

import bpy
import numpy as np

import base
import shared


NAME = 'DUNES_'
SEED = 376130
OPEN_H = 130
BEARING = 216.
SAND = (.374, .219, .134)
SAND_KNEE, SAND_LIMIT = .635, .872
LEVEL = 1.0               # local albedo gain
FOLD_DETAIL = 1.0         # small cliff edges, flats and deflation streaks
CROSSWIND_DETAIL = .897   # finer, oblique sand lines

# The lengths of the following tuples are the counts of landforms.
# Three broad provinces. Centre, across / along reach, turn from v, strength.
DISTRICTS = (
    (-19., 145., 48., 63.,  14., .98),
    (  2.,  82., 35., 48.,  30., 1.0),
    ( 58.,  57., 52., 68., -25., .85),
)
# Seven linked ridges. Intercept at v=83, slope, bow, near/far end,
# accretion width in km, height in m.
CRESTS = (
    (-14.8, .30,   .84, 81., 113., 1.73, 37.),
    (-10.7, .58,   .39, 71., 101., 1.58, 48.),
    ( -6.0, .42,   .48, 54., 105., 2.01, 67.),
    ( -2.3, .55, -1.32, 68.,  88., 1.08, 42.),
    (  .35, .28,  -.94, 62., 110., 1.59, 76.),
    (  6.7, .42,  -.16, 63.,  93., 2.20, 59.),
    ( 10.0, .29,  1.55, 54., 101., 1.48, 46.),
)
# Crest numbers are zero-based. Negative means near end, positive far end.
CUTS = {0: -1, 3: 1, 5: 1}
SOFT_ENDS = {1: 1, 2: -1, 4: 1, 6: -1}
SADDLES = {2: (91., 1.81), 4: (78.5, 1.38)}
SCOURS = {0, 1, 2, 4, 5}
FORK = 2
OPEN_PAN = 2

# Centre, half widths and turn from v in degrees. All follow bend().
FLATS = (
    (-12.41, 81., 1.48, 6.6, 29.),
    ( -3.2, 85., 1.24,  5.7, 29.),
    (  .87, 73., 2.31, 9.8, 21.),
    (  6.3, 91., 1.94,  7.0, 30.),
)
BREAKS = ((-2.8, 91., .89, 2.35, -52.), (-1.2, 78.6, 1., 1.8, -60.),
          (-11.2, 68., .51, 3.1, 19.))
TONGUES = ((-4.7, 67., .53, 5.8, 14.), (11.4, 88., .83, 6.2, 12.))
COMBS = ((-5.8, 84., 8., 14., 28.), (5.7, 73., 5.9, 13., 13.))

# One 704-square texture. Crossing winds in R/G, slip faces and pans in B.
SIZE = 704
PAN_CHART = (-16., 56., 34., 50.)   # left, near, width, length
# Steps, supply, hop, response to height, lateral creep, pickup, patchiness, bed size.
WINDS = (
    (35, .53, 5.8, 1.69, .157, .346, 5.3, 12),
    (37, .60, 7.1, 1.62, .169, .31, 4.31, 11),
)
TRAINS = ((.757, 20.1, 1.24), (-.692, 18.6, 1.25))  # deflection, km, contrast

# Each pair gives a boundary (degrees or km) and the number of intervals
# since the previous boundary. Concentrate vertices in the southern opening.
AZ = ((0, 0), (186, 32), (201, 28), (236, 290), (247, 24), (294, 93), (360, 21))
RAD = ((0, 0), (42, 14), (58, 21), (106, 160), (133, 44), (167, 19),
       (base.LAND_FADE[1] / 1000., 13))


def step(a, b, t):
    x = np.clip((t-a)/(b-a), 0., 1.)
    return x*x*(3.-2.*x)


def field(u, v, seed):
    """Quintic lattice noise for large, slowly turning lines on the shell."""
    g = np.random.default_rng(SEED + seed).uniform(-1., 1., (256, 256))
    # Keep the far chart in single precision while evaluating geometry
    # with the original double-precision coordinates.
    g = g.astype(np.result_type(u, v, np.float32), copy=False)
    p, q = np.floor(u), np.floor(v)
    i, j = p.astype(int), q.astype(int)
    a, b = u-p, v-q
    a = a*a*a*(a*(a*6.-15.)+10.)
    b = b*b*b*(b*(b*6.-15.)+10.)
    low = g[i % 256, j % 256]*(1.-a) + g[(i+1) % 256, j % 256]*a
    high = g[i % 256, (j+1) % 256]*(1.-a) + g[(i+1) % 256, (j+1) % 256]*a
    return low*(1.-b) + high*b


def axes(u, v, spec):
    p, q, width, length, degrees = spec
    t = math.radians(degrees)
    c, s = math.cos(t), math.sin(t)
    return (c*(u-p) - s*(v-q))/width, (s*(u-p) + c*(v-q))/length


def lens(u, v, spec):
    across, along = axes(u, v, spec)
    return np.exp(-across**2 - along**2)


def beds(u, v, features):
    return np.maximum.reduce([lens(u, v, spec) for spec in features])


def bend(u, v):
    # Long swings in wind, medium scallops and smaller coalescing slips.
    a = field(u/10., v/17., 1)
    b = field(u/5., v/6., 2)
    c = field(u/1.6, v/2.2, 3)
    d = field(u/1.05, v/.91, 4)
    return (u + 1.6*a + .77*b + .29*c + .132*d,
            v + 1.19*field(u/6., v/13., 5) + .42*c - .18*d)


def provinces(u, v):
    """Older ridge directions reappear away from the active central field."""
    undulation, facies = 0., 0.
    for i, (p, q, w, h, turn, weight) in enumerate(DISTRICTS):
        x, y = axes(u, v, (0., 0., 1., 1., turn))
        mass = lens(u, v, (p, q, w, h, turn))*weight
        undulation += mass*(field(x/3.4, y/14., 10+i) + .44*field(x/1.9, y/6., 20+i))
        facies += mass*field(x/8., y/15., 30+i)
    return undulation, facies


def profile(u, v, k, values):
    """Signed distance across the ridge in local widths, and remaining height."""
    p, m, bow, a, b, w, _ = values
    x = u - p - m*(v-83.) - bow*((v-83.)/17.)**2
    shift = np.sin(.58*v+k*.65)*np.sin(v*.18-k*.8)
    x += .53*shift + .14*np.sin(v*2.08+k*k)

    start = .95 if CUTS.get(k) == -1 else (16. if SOFT_ENDS.get(k) == -1 else 6.8)
    end = 1.25 if CUTS.get(k) == 1 else (16. if SOFT_ENDS.get(k) == 1 else 7.9)
    length = step(a, a+start, v)*step(b, b-end, v)
    if k in SADDLES:
        s, size = SADDLES[k]
        length *= 1. - .95*np.exp(-((v-s)/size)**2)
    # The upwind reach thins on the outside of the bend where the
    # long ridge begins to turn. The opposite end is still accreting.
    if k == 0:
        loss = np.exp(-((v-92.75)/2.45)**2)
        length *= 1. - .50*loss
        x -= 1.07*loss
        w *= 1. - .37*loss
    if k == 6:
        length *= .90 + .15*np.sin(.79*v+.64*shift)
    t = x/(w*(.78 + .23*np.sin(.51*v+k) + .16*length + .15*shift))
    length *= .94 + .06*np.cos(.26*v+k) + .12*shift
    return t, length, shift


def ridge(u, v, k, values):
    """Long stoss slope, shorter slip face, local blows and leeward scour."""
    ht = values[-1]
    t, length, shift = profile(u, v, k, values)
    face = np.exp(-(t/np.where(t > 0, 1.15, .52))**2)*length
    brink = (.21+t)*np.exp(-((t-.06)/.425)**2)*length

    scour = 0.
    if k in SCOURS:
        width = .49 + .12*np.sin(.44*v+.93*k)
        trough = np.exp(-((t+1.04+shift*.24)/width)**2)
        scour = trough*length*(.67+.32*np.sin(v*.33-k))
    if k == FORK:
        fork = step(88., 76., v)
        arm = np.exp(-((t+1.47*fork)/.44)**2)*step(72.5, 78.3, v)*fork**.36
        face = np.maximum(face, arm*.975)
        scour *= 1. - step(.22, .51, arm)
        brink += arm*(.11 + t + 1.47*fork)*.51
    return ht*face - 11.*scour, face, scour, brink


def pan_coords(x, y, k):
    """A shallow basin with two uneven lobes under the keel of the jet."""
    a, b = axes(x, y, FLATS[k])
    if k == OPEN_PAN:
        a += .18*np.sin(4.81*b-.83) - .245*b*b
        b += .15*a + .10*np.sin(a*4.18)
        a *= 1. + .36*np.exp(-((b-.34)/.25)**2) - .21*np.exp(-((b+.17)/.22)**2)
    return a, b


def pan_distance(x, y, k):
    a, b = pan_coords(x, y, k)
    return a*a+b*b


def flats(x, y, crests):
    """The thin, paler ground is broken by stretches of old gravel."""
    remnants = field((x-.5*y)/1.26, y/2.14, 76) + .61*field((x-.5*y)/.57, y/1.13, 83)
    basins = [pan_distance(x, y, k) for k in range(len(FLATS))]
    pan = np.exp(-np.minimum.reduce(basins))*np.clip(1.-.49*remnants-.46*crests, .08, 1.2)
    pan = np.maximum(pan, step(.78, .21, basins[OPEN_PAN])*(.99-.11*remnants))
    return pan, beds(x, y, BREAKS)


def formations(u, v):
    """Relief in m and the wind-sorted mineral fractions carried by it."""
    x, y = bend(u, v)
    roll, pigment = provinces(x, y)
    relief = 20.*roll + 22.*pigment
    bright, dark, slope = 0., 0., 0.
    for k, values in enumerate(CRESTS):
        z, face, scour, brink = ridge(x, y, k, values)
        relief += z
        bright += face
        dark += scour
        slope += brink

    tongue = beds(x, y, TONGUES)
    pan, chalk = flats(x, y, bright)
    relief = (relief + 29.*tongue)*(1.-.78*pan-.51*chalk)
    light = .87 + .245*roll + .21*pigment + .26*bright - .20*dark
    light += .35*tongue + .34*pan + .21*chalk

    # Warm fine deposits over the old hardpan. Let the cross dunes peter out here.
    ochre = np.clip(.89*pan+.63*chalk-.26*bright+.18*roll, -.7, 1.)
    colors = np.maximum(.47, light)[..., None]*np.array(SAND)
    colors *= 1. + ochre[..., None]*np.array([.129, .108, .029])
    # Pale silt separates from the red iron-rich ridge and darker reg.
    silt = step(.08, .93, pan)
    colors *= 1. + silt[..., None]*np.array([.121, .218, .163])
    # Fine oxidised sand over the downwind shoulder, dark shingle below.
    fines = step(.26, 1.18, bright + .47*slope - .49*dark)
    colors *= 1. + fines[..., None]*np.array([.18, .118, .045])
    bare = np.clip(1.-1.32*pan-.81*chalk, 0., 1.)
    combs = [lens(x, y, s)*bare for s in COMBS]
    masks = np.stack(combs + [np.maximum(pan, chalk)], -1)

    # In the west the oblique port view only resolves the largest
    # bleached swathes. Let three remnants emerge through the dust.
    west = (u > 46.) & (u < 161.) & (v > 8.) & (v < 124.)
    a, b = x[west], y[west]
    a += 1.64*field(a/4.1, b/6.2, 125)
    b += 1.19*field(a/8.2, b/3.5, 126)
    # Interrupt the three exposures with the dark floor between them.
    # An arm of loose sand bends across the gravel at the western end.
    fade = step(46.,65.,a)*step(161.,142.,a)*step(8.,31.,b)*step(124.,99.,b)
    ridges = field(a/3.8, b/6.6, 127)
    basin = field((a-.62*b)/5.9, b/10.2, 128)
    arm = a - .013*(b-58.)**2 + 1.4*basin
    old = lens(a, b, (89., 52., 4.8, 14., -8.)) * step(-.4,.64,basin+.33*ridges)
    old += .58*lens(a, b, (102., 59., 2.9, 12., 29.))
    old += .57*lens(a, b, (119., 59., 6.2, 11., -58.))*step(-.09,.73,ridges-basin)
    old += 1.34*lens(arm, b, (112., 54., 1.92, 18., 51.))
    old += .81*lens(arm, b, (114., 51., 2.6, 7., 22.))
    old *= fade*(.76+.39*ridges)
    pavement = lens(arm, b, (102., 51., 4.1, 17., 52.)) * fade
    colors[west] *= 1.-(.57*pavement)[:,None]
    colors[west] += old[:, None]*np.array([.45,.288,.171])
    return relief, colors, masks, np.stack((bright, slope, dark), -1)


# The 110 mm S2 looks over the near field. At H130 even the last row
# sees land ~110 km out. The far flanks of the same sand sea come into
# view through both the opening below the jet and the gap above the wing.
# All coordinates are on the H130 survey, never relative to the camera.
FAR_CHART = (-31., 98., 68., 60.)
FAR_SIZE = (2688, 1008)  # 25 m across, 60 m along the foreshortened view
# u at 122 km, trend, curvature, width, near / far limits, supply.
# Roughly the same transport as in CRESTS, petering out on older ground.
FLANKS = (
    (-16.3, .58,  1.3, 1.81, 105., 135., .64),
    ( -7.4, .21, -1.3, 1.32, 109., 139., .54),
    ( -2.8, .64,   .8,  .91, 108., 127., .81),
    (  6.4, .51,  -.9, 1.64, 102., 145., .97),
    (  9.1, .29,  1.5,  .85, 107., 124., .72),
    ( 16.3, .67,  -.9, 1.96, 103., 143., .82),
    ( 20.7, .27,  -.6, 1.04, 114., 151., .67),
    ( 26.1, .16, -1.2, 1.51, 104., 138., .61),
)
FAR_CUTS = {2: 1, 4: 1, 6: -1}
FAR_SOFT = {1: 1, 3: 1, 5: -1, 7: -1}
FAR_SADDLES = {3: (129.3, 1.56), 5: (118.8, 1.29)}
FAR_SCOURS = {1, 2, 3, 4, 5}
FAR_FORK = 3
FAR_PANS = ((-4.5, 121., 1.6, 5.6, 28.), (3.5, 124., 2.1, 8.2, 24.),
            (12., 118., 1.1, 6.4, 31.), (19.8, 131., 2.6, 9.1, 16.))
FAR_BREAKS = ((8.26, 129.3, .94, 3.1, -39.), (14.1, 118.6, .74, 2.2, -47.),
              (-4.1, 112., .82, 3.5, 15.))
FAR_TONGUES = ((-.53, 128.8, .47, 4.2, 43.), (18.9, 112.3, .54, 5.8, 18.))
FAR_COMBS = ((2.5, 116., 9.2, 16., 27.), (13.5, 121., 8.0, 14.2, 16.))
# Narrow lines of mobile sand on the flanks. Centre, half-width,
# half-length, bearing from v and bow in units of half-width.
FAR_LIPS = ((20.6, 114.1, .43, 8.1, 32., 1.02),
            (24.1, 118.4, .29, 4.3, 21., -.68),
            (12.2, 115.1, .41, 5.6, 18., -.47))


def transverse(u, v):
    """Slip faces of shorter ridges growing across the larger folds.

    Superpose three nearby spacings, each with a different wind bearing.
    As the fronts drift out of phase the shorter ridges merge or divide.
    On an exposed flank a short dark lee follows a longer pale shoulder.
    """
    phase = 2.*math.pi*u
    wave = (np.sin(phase) + .68*np.sin(.79*phase + 1.83*v) +
            .52*np.sin(1.29*phase - 2.41*v))
    slope = (np.cos(phase) + .54*np.cos(.79*phase + 1.83*v) +
             .67*np.cos(1.29*phase - 2.41*v))
    return np.tanh(2.1*slope)*np.exp(-((wave-.23)/.77)**2)


def far_sand(u, v, coarse=False):
    """Low accumulations, deflation troughs and the remains of old pan floors.

    Evaluate the broad form on the shell. Resolve the narrower avalanche
    faces separately in a unique map. The same bends drive both scales.
    """
    change = field((u-.35*v)/6.7, v/9.5, 130)
    bow = field(u/2.1, v/3.3, 131)
    cross = field((u+.49*v)/1.48, v/1.7, 132)
    x = u + .93*change + .49*bow + .23*cross
    y = v + 1.1*field(u/9., v/7., 133) - .36*bow
    if not coarse:
        slot = field((u-.38*v)/.61, v/1.1, 134)
        ripple = field((u+.64*v)/.24, v/.76, 135)
        nick = field(u/.149, v/.29, 136)
        x += .142*slot + .063*ripple + .026*nick
        y += .18*cross - .098*ripple + .08*nick
        # Fine drifts of quartz advance unevenly over the gravel,
        # in streaks following bends in the old drainage.
        track = x-.39*y+.26*bow-.11*slot
        vein = field(track/.37, (y+.4*x)/1.42, 137)
        fine = field((track+.07*ripple)/.129, (y+.4*x)/.58, 138)
        invasion = step(.08, .67, vein+.47*fine+.28*slot)
    sand = np.zeros_like(x)
    reg = np.zeros_like(x)
    dy = y - 122.

    def trace(t, run, bend):
        # Mobile grains on a wide shoulder, terminating abruptly on the
        # lee side. The old, darker pavement crops out beyond the toe.
        width = np.where(t < 0., np.float32(.57), np.float32(1.22))
        mass = np.exp(-(t/width)**2)
        toe = t+1.05+.18*bend
        scoured = np.exp(-(toe/.47)**2)
        if not coarse:
            edge = t + .14*slot + .075*ripple + .035*nick
            lip = np.exp(-((edge+.22)/.23)**2)
            face = np.exp(-((edge+.52)/.187)**2)
            tail = (edge-.62+.19*cross+.18*bend)/.145
            slip = np.exp(-tail*tail)-.7*np.exp(-((tail+1.34)/1.12)**2)
            mass *= .65+.16*slot+.08*ripple+.14*vein+.07*fine
            mass += lip*(.72+.31*cross+.14*vein) + slip*step(-.12,.55,slot-.6*bow)*.5
            scoured += face*(.83+.42*slot)
            scoured *= .86 + .34*ripple + .21*nick
            scoured *= 1.-.73*invasion
            mass += .36*invasion*np.exp(-((t+.68)/.79)**2)
        return mass*run, scoured*run

    for k, (p, slope, curve, w, a, b, supply) in enumerate(FLANKS):
        start = 1.1 if FAR_CUTS.get(k)==-1 else (13. if FAR_SOFT.get(k)==-1 else 5.3)
        end = .86 if FAR_CUTS.get(k)==1 else (17. if FAR_SOFT.get(k)==1 else 7.6)
        run = supply*step(a, a+start, y)*step(b, b-end, y)
        if not run.any():
            continue
        if k in FAR_SADDLES:
            at, width = FAR_SADDLES[k]
            run *= 1.-.98*np.exp(-((y-at)/width)**2)
        bend = np.sin(.39*dy+k*2.1)*np.cos(.13*dy-k)
        run *= .94 + .22*bend + .15*bow
        offset = x-p-slope*dy-curve*(dy/12.)**2
        offset += .68*bend + .19*np.sin(1.13*dy-k)
        t = offset/(w*(.94+.19*change+.15*cross-.15*bend))
        load, wash = trace(t, run, bend)
        if k == FAR_FORK:
            fork = step(124.,112.,y)
            arm = (t+1.88*fork-.19*bend)/.59
            extra, hollow = trace(arm, run*step(109.,114.,y)*step(.07,.62,fork), bow)
            load = np.maximum(load, extra)
            wash = np.maximum(wash, hollow)
        if k in FAR_SCOURS:
            reg = np.maximum(reg, wash*(.9+.37*bow-.21*bend))
        sand = np.maximum(sand, load)
    sand += .63*beds(x, y, FAR_TONGUES)
    reg *= step(.62,.06,sand)

    # Bright old lake beds survive best in the deflation corridors.
    # Abraded crescents of silt on the rim. Outcrops interrupt the floor.
    distance = np.minimum.reduce([a*a+b*b for a,b in
                                  (axes(x, y, s) for s in FAR_PANS)])
    extent = np.sqrt(distance)+.13*bow+.18*cross
    pan = step(1.19, .36, extent)
    if not coarse:
        edge = extent+.096*slot+.06*ripple+.04*nick+.084*vein
        plate = step(.86, .62, edge)
        seam = np.exp(-((edge-.77)/.09)**2)*step(-.52,.45,slot+.57*cross)
        gap = np.exp(-((edge-.97)/.14)**2)
        pan = (.31*pan + .35*plate + .78*seam)*(.98+.24*slot+.16*nick)
        # The pale floor is washed back in dark, feathered tongues.
        bay = step(.07, .60, cross-.42*slot+.3*nick)
        pan *= 1.-.85*bay*invasion
        sand += .23*gap*step(-.3,.57,vein+.48*nick)
        reg = np.maximum(reg, gap*step(.68,-.11,slot)*.65)
    pan += .75*beds(x, y, FAR_BREAKS)
    pan *= step(.91,.17,sand)
    if not coarse:
        # Remnant slip faces between the major folds. The short face and
        # its apron appear on opposite sides of a wavy wind front. The
        # front can fork or die as the local sand supply runs out.
        def slips(across, along, seed):
            front = field(across, along, seed)
            above = field(across+.38, along, seed)
            below = field(across-.38, along, seed)
            return np.tanh((below-above)*1.27)*np.exp(-(front/.44)**2)
        grain = slips((track-.15*y+.17*cross)/.48, (y+.54*x)/2.4, 139)
        swale = x+.53*y+.37*bow-.32*cross
        ribs = slips(swale/.34, (y-.46*x)/1.65, 140)
        lees = step(.07,.63,sand+.34*reg+.11*vein)*(1.-step(.24,.74,pan))
        fresh = step(-.21,.62,bow-.61*slot-.34*ripple)
        polish = step(.21,.64,cross-.43*change+.23*slot)
        strip = lees*(.59*grain*fresh+.43*ribs*polish)
        sand = np.maximum(0.,sand+.72*strip)
        reg = np.maximum(0.,reg-.69*strip)

        # Thin drifts cross the troughs and run out on the old lake beds.
        # Smaller tongues form at the ends of longer lobes along a valley.
        flow = u - .58*v + .21*bow + .17*slot + .055*ripple
        along = v + .54*u - .31*cross
        bank = field(flow/.59, along/2.12, 141)
        toe = field((flow+.12*bank)/.155, along/.91, 142)
        lobes = bank + .67*toe + .25*nick
        apron = step(-.28,.61,lobes) * step(.03,.44,reg+.48*pan)
        reg *= 1. - .63*apron
        sand += .29*apron
        # Scattered scraps of crust, especially just inside the pale rim.
        crust = step(.04,.55,pan) * step(.26,.78,.69*toe-bank+.38*fine)
        pan *= 1. - .58*crust
        reg += .21*crust
        # Sand advances across the fork, leaving pockets of exposed gravel.
        split = lens(x, y, (2.54,119.5,1.78,5.1,51.))
        fans = split*step(-.71,.32,slot+.62*vein+.36*nick)*step(.035,.44,reg)
        sand += .32*fans
        reg *= 1. - .72*fans

        # A younger wind runs across the two older flanks. Leave gaps
        # of bare reg both within the field and between the two remnants.
        a = u - .33*v + .37*change + .36*bow + .17*slot + .07*ripple
        b = v + .33*u + .52*cross
        tail = beds(x, y, ((21.4,114.5,1.9,9.1,31.), (26.9,121.6,2.4,7.5,18.)))
        tail *= step(-.73,.41,.55*slot+.76*cross+.34*vein+.45*bank)
        head = lens(x,y,(10.4,116.2,3.2,7.5,13.))
        head += .75*lens(x,y,(1.8,116.5,2.8,8.2,33.))
        head *= step(-.28,.75,-.56*slot+.68*bank+.58*cross+.25*toe)
        # Gradual deflection around the low outcrops, no sharp boundary.
        ripples = transverse((a+.08*vein+.18*bank)/.71, b/2.91)
        other = transverse((u+.48*v+.31*bow+.22*cross+.09*vein+.05*nick)/.53,
                           (v-.39*u+.72*slot)/2.21)
        offshoot = tail*(.32+.77*ripples) + head*(.09+.43*other)
        sand = np.maximum(0., sand + offshoot)
        reg = np.maximum(0., reg - .66*offshoot)

        # At a bend the old ridge splits into unequal crests, sand on
        # the windward edge and exposed pavement on the steeper return.
        brink = u + .36*bow + .12*slot + .09*cross + .06*fine
        for *spec, curve in FAR_LIPS:
            across, along = axes(brink, v, spec)
            crest = (across + curve*along**2 + .26*ripple) / (1. + .33*vein)
            run = np.exp(-along**2) * step(-.76,.4,bank+.53*toe+.55*change)
            slope = np.exp(-(crest/np.where(crest > 0., 2.07, .59))**2)
            slip = np.exp(-((crest+1.08)/.74)**2)
            sand += run*(.94*slope-.28*slip)
            reg += run*(.89*slip-.78*slope)

        # Fines winnow out in streaks along the exposed, mixed margins.
        # Let undisturbed silt and deeper hollows stay smooth.
        rim = step(.06,.57,reg+.45*pan) * step(.03,.56,sand+.37*pan)
        strands = field((flow+.036*nick+.08*bank)/.093,(v+.41*u+.19*slot)/1.16,143)
        bar = rim*step(-.29,.64,vein+.45*cross+.29*slot)
        flake = bar*np.tanh(2.37*strands+.81*fine)
        reg -= .59*flake
        sand += .53*flake
    lo, near, w, h = FAR_CHART
    taper = step(0.,8.,np.minimum(u-lo,lo+w-u))*step(0.,11.,np.minimum(v-near,near+h-v))
    if coarse:
        combs = [lens(x, y, s)*taper*(1.-step(.0,.73,pan)) for s in FAR_COMBS]
        # Where the winds meet, favour one then the other as the ridge
        # turns. Superimposing both across an entire face looks woven.
        turn = step(-1.4,1.4,x-8.3-.29*(y-116.)+1.8*bow+.89*change)
        combs[0] *= 1.-.82*turn
        combs[1] *= .23+.77*turn
        return (38.*sand-11.*reg)*taper, np.stack(combs+[pan*taper], -1)
    return np.clip(np.stack((sand, reg, pan), -1)*taper[..., None], 0., 1.)


def far_chart():
    """RGB fractions of sand, dark reg and evaporites. No baked lighting."""
    w, h = FAR_SIZE
    left, near, width, length = FAR_CHART
    data = np.ones((h, w, 4), 'f')
    u = left + (np.arange(w, dtype='f') + .5)*width/w
    v = near + (np.arange(h, dtype='f') + .5)*length/h
    # Use strips to bound memory. Formations outside a strip drop out
    # before the costlier slope and scour calculations.
    for row in range(0, h, 112):
        rows = slice(row, row+112)
        data[rows, :, :3] = far_sand(u[None, :], v[rows, None])
    im = bpy.data.images.new(NAME+'Far deposits', width=w, height=h, alpha=False, is_data=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    return im


def far_pigment(g, chart, pigment):
    left, near, w, h = FAR_CHART
    mapping = g.node('Mapping', 0, NAME+'Far survey')
    uv = g.bind(mapping, [(0, chart), (1, (-left/w, -near/h, 0.)), (3, (1./w, 1./h, 1.))])
    strata = g.node('TexImage', 0, NAME+'Mineral fractions')
    strata.image = far_chart()
    strata.interpolation = 'Cubic'
    strata.extension = 'EXTEND'
    sand, reg, pan = g.split(g.bind(strata, [(0, uv)]))
    # Oxidised sand, cool pavement and grey cream silt under blue light.
    pigment = g.scale(pigment, g.add(1., g.mul(-.61, reg)))
    pigment = g.vec('ADD', pigment, g.scale((.50, .274, .138), sand), 0)
    return g.vec('ADD', pigment, g.scale((.42, .345, .224), pan), 0)


def intervals(spec):
    return np.concatenate([np.linspace(a, b, n, endpoint=False)
                           for (a, _), (b, n) in zip(spec, spec[1:])])


def shell(group):
    """One closed circumference, with a triangle fan beneath the aircraft."""
    theta = np.radians(intervals(AZ))
    radius = np.r_[intervals(RAD)[1:]*1000., base.LAND_FADE[1]]
    az, rad = np.meshgrid(theta, radius)
    ids = np.arange(rad.size).reshape(rad.shape)
    nxt = np.roll(ids, -1, axis=1)
    faces = np.stack((ids[:-1], nxt[:-1], nxt[1:], ids[1:]), -1).reshape(-1, 4).tolist()
    faces.extend((ids.size, j, i) for i, j in zip(ids[0].tolist(), nxt[0].tolist()))

    az, rad = np.r_[az.ravel(), 0.], np.r_[rad.ravel(), 0.]
    x, y = np.sin(az)*rad, np.cos(az)*rad
    origin = base.ground_offset(OPEN_H)
    east, north = (x+origin.x)*.001, (y+origin.y)*.001

    def coord(heading):
        d = base.bearing(heading)
        return east*d.x + north*d.y

    u, v = coord(BEARING+90.), coord(BEARING)
    relief, colors, comb, rock = formations(u, v)
    # Relief and sub-grid material share the same ground coordinates.
    lo, near, width, depth = FAR_CHART
    inside = (u > lo) & (u < lo+width) & (v > near) & (v < near+depth)
    deposits, masks = far_sand(u[inside], v[inside], coarse=True)
    relief[inside] += deposits
    comb[inside] = np.maximum(comb[inside], masks)
    xyz = np.stack((x, y, relief - base.sag(rad)), -1)
    mesh = bpy.data.meshes.new(NAME+'Ténéré')
    mesh.from_pydata(xyz.tolist(), [], faces)
    mesh.update()
    mesh.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    ob = bpy.data.objects.new(NAME+'Erg', mesh)
    group.objects.link(ob)
    # Camera-visible only. Leave common diffuse fill and specular return alone.
    ob.visible_shadow = ob.visible_glossy = ob.visible_diffuse = False
    ob.visible_transmission = ob.visible_volume_scatter = False

    def save(key, arr):
        data = mesh.attributes.new(NAME+key, 'FLOAT_VECTOR', 'POINT').data
        data.foreach_set('vector', arr.astype('f').ravel())

    save('Pigment', colors)
    save('Comb', comb)
    save('Brink', rock)
    save('Chart', np.stack((u, v, np.zeros_like(u)), -1))
    return ob


def drift(ob):
    """Re-express the Earth's sag around the moving aircraft tangent."""
    frames = (0, 140, base.C3, 420, 560, 700, max(base.START.values())+216)
    loc, tilt = [], []
    for h in frames:
        d = base.ground_offset(h)
        loc.append((h, (d.x, d.y, base.LAND_Z - base.sag(d.length))))
        # First order dZ = -(x dx + y dy)/R. The finer d² term is in loc.
        tilt.append((h, (-d.y/base.EARTH_R, d.x/base.EARTH_R, 0.)))
    base.hkey(ob, 'location', loc).name = NAME+'Ground track'
    base.hkey(ob, 'rotation_euler', tilt)


def substrate(rng, shape, w, h):
    """Periodic random bed for the crosswind calculation."""
    nw, nh = max(1, int(shape[1]/w)), max(1, int(shape[0]/h))
    g = rng.random((nh, nw), dtype=np.float32)-.5
    x = np.linspace(0., nw, shape[1], endpoint=False).astype('f')
    y = np.linspace(0., nh, shape[0], endpoint=False).astype('f')[:, None]
    i, j = x.astype('i'), y.astype('i')
    a = .5 - .5*np.cos(np.pi*(x-i))
    b = .5 - .5*np.cos(np.pi*(y-j))
    low = g[j, i]*(1.-a) + g[j, (i+1) % nw]*a
    high = g[(j+1) % nh, i]*(1.-a) + g[(j+1) % nh, (i+1) % nw]*a
    return (low*(1.-b) + high*b).astype('f')


def bed(seed, shape, steps, sand, hop, k, creep, wind, coverage, size):
    """Build-time sand transport with lee shelter and lateral slumping.

    These are dimensionless model cells. The material turns each solution
    into the direction and scale of its own local wind field.
    """
    rng = np.random.default_rng(seed)

    def coarse(w, h):
        return substrate(rng, shape, w, h)

    source = coarse(23, 34)
    rock = .39*coarse(7, 9) + .81*coarse(size, 19) + .27*coarse(4, 4)
    supply = 1. + (source+rock*.84)*coverage
    h = np.clip((rng.random(shape, dtype=np.float32)-.5)*.31+sand*supply, 0., 6.)
    x = np.arange(shape[1], dtype=np.int32)
    row = (np.arange(shape[0], dtype=np.int32)*shape[1])[:, None]
    mean_hop = hop*(1.+coarse(17, 26)*.77 + coarse(7, 9)*.36)

    for _ in range(steps):
        rise = rock+h
        rise -= np.roll(rise, 1, 1)
        pickup = wind*(1.+.17*rise)
        pickup *= np.clip(1.+.69*(rise+.17), 0., 1.)
        pickup = np.minimum(h, pickup)
        # Hops get longer high on a crest. Deposit a fraction in each
        # neighbouring cell, then occasionally carry the load sideways.
        travel = np.clip(h*k+mean_hop+rng.normal(0., .87)+.78*rise, 1., 23.)
        hops = travel.astype(np.int32)
        residue = pickup*(travel-hops).astype(np.float32)
        target = (row + (x+hops) % shape[1]).ravel()
        a = np.bincount(target, (pickup-residue).ravel(), minlength=h.size).reshape(shape)
        b = np.bincount(target, residue.ravel(), minlength=h.size).reshape(shape)
        incoming = a + np.roll(b, 1, 1)
        if rng.random() < .21:
            incoming = np.roll(incoming, rng.choice((-1, 1)), 0)
        h += incoming - pickup

        # Slow ordinary creep, much faster beyond the model's repose slope.
        for dim, amount in ((1, .039), (0, creep)):
            dz = h - np.roll(h, 1, dim)
            flow = amount*dz + (.33-amount)*(dz-np.clip(dz, -.76, .76))
            h += np.roll(flow, -1, dim) - flow
    # At the edges of a patch the thinner mobile sand runs ahead of the
    # taller centre. Accumulate the differential shift over several hops.
    load = h.copy()
    for span in (1, 2, 4, 8):
        for axis in (0, 1):
            load = .50*load + .25*(np.roll(load, span, axis) + np.roll(load, -span, axis))
    travel = x + 9.3*np.tanh(.83*load)
    shift = np.floor(travel).astype(np.int32)
    f = travel-shift
    h = h.ravel()
    return h[row + shift % shape[1]]*(1.-f) + h[row + (shift+1) % shape[1]]*f


def saltation(i):
    """Estimate the variation in lee and stoss reflectance below mesh scale."""
    h = bed(SEED+80+i, (SIZE, SIZE), *WINDS[i])
    dz = np.roll(h, -1, 1) - np.roll(h, 1, 1)
    local = h - .5*(np.roll(h, -4, 1) + np.roll(h, 4, 1))
    return .5 + .5*np.tanh(-.53*dz + .42*local + .033*(h-1.1))


def slips(x, y, arm, floor, score):
    """Remnants of transverse slip faces inside each broad sand ridge.

    The brighter grains thin abruptly on the sheltered side. A
    dark strip of exposed debris follows some of the foot of the slope.
    Work on the finer chart so the narrow lips need no geometry edges.
    """
    def marks(t, length, shift, wind):
        turn = .096*arm + .049*floor - .088*score
        drift = t - .082 + .12*shift + turn + .153*wind
        line = drift / (.085+.028*wind+.052*length)
        cap = np.exp(-(line/np.where(line > 0., 1.52, .51))**2)
        exposed = np.exp(-((line+1.24)/1.48)**2)
        sand = step(-.85, .45, wind+.58*arm+.31*floor)
        wash = .31 + .81*step(-.63, .63, score-.58*wind)
        surface = (.12 + .53*sand)*cap - (.17*sand + .21*wash)*exposed
        # Short tongues accumulate just below the lip, following older
        # crosswinds at an angle to the buried fold.
        fan = step(-.26, .54, score+.53*arm-.32*wind)
        at = (drift-.43-.16*score+.12*floor-.21*shift)/(.18+.049*wind)
        split = np.exp(-at**2) - .96*np.exp(-((at+.95)/.87)**2)
        return length*(surface + .356*fan*split)

    field_sum = np.zeros_like(x)
    for k, spec in enumerate(CRESTS):
        t, length, shift = profile(x, y, k, spec)
        wind = field(y/1.93, x/2.81, 101+k)
        field_sum += marks(t, length, shift, wind)
        if k == FORK:
            fork = step(88., 76., y)
            arm_len = step(72.5, 78.3, y)*fork**.36
            arm_len *= step(.08, .46, fork)
            field_sum += marks(t+1.47*fork, arm_len, shift, wind)
    return field_sum


def pan_edges():
    """Short wind cuts and remnant spurs along the four flat margins."""
    lo, near, w, h = PAN_CHART
    u = lo + (np.arange(SIZE)+.5)*w/SIZE
    v = near + (np.arange(SIZE)+.5)*h/SIZE
    u, v = np.meshgrid(u, v)
    x, y = bend(u, v)
    x += .147*field(u/.63, v/.76, 92) + .064*field(u/.27, v/.21, 93)
    y += .19*field(u/.52, v/.78, 94) + .088*field(u/.19, v/.37, 95)
    c = field((u-.5*v)/1.7, v/2.9, 81)
    arm = field((u-.47*v)/.49, v/1.25, 79)
    floor = field((u-.47*v)/.29, v/.63, 71)
    score = field((u+.42*v)/.39, v/.77, 67)
    den = step(-.46, .52, c+.48*arm)
    result = slips(x, y, arm, floor, score)
    for k in range(len(FLATS)):
        across, along = pan_coords(x, y, k)
        d = (across+.22*c+.14*arm+.079*floor)**2 + (along+.17*c-.13*score)**2
        bound = np.sqrt(d) - .78
        wash = step(.09, -.065, bound)*(.15+.27*arm+.14*floor)
        toe = .71*np.exp(-((bound+.051)/.073)**2)*den
        lee = .42*np.exp(-((bound-.067)/.108)**2)*den
        if k == OPEN_PAN:
            # Old surface exposed on only one side, crossed by fresh sand.
            side = step(-.37, .89, across+.22*arm)
            shelf = np.exp(-((bound+.14)/.18)**2)
            pavement = np.exp(-((bound-.14+.058*score)/.127)**2)
            streak = field((u-.32*v)/.18, v/.94, 97)
            bar = step(.03, .49, arm+.42*floor+.35*streak)
            result += side*(.23*shelf - (.11+.31*bar)*pavement)
            wash += step(.06, -.35, bound)*(.15*streak-.42*bar)
        result += toe - lee + wash
    # The blue channel is a unique chart. Ease to neutral at the edges.
    taper = step(0., 1.7, np.minimum(u-lo, lo+w-u))*step(0., 2., np.minimum(v-near, near+h-v))
    return np.clip(.5 + taper*result*.63, .01, .99).astype('f')


def bake():
    data = np.stack((saltation(0), saltation(1), pan_edges(), np.ones((SIZE, SIZE), 'f')), -1)
    image = bpy.data.images.new(NAME+'Crosswinds', width=SIZE, height=SIZE, alpha=False)
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(data.astype('f').ravel())
    image.update()
    image.pack()
    return image


class SandGraph(shared._Graph):
    """Ordinary scene nodes. All land detail is evaluated in the moving chart."""

    def scalar(self, name, amount):
        return self.value(NAME+name, amount, 0)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b, 0)

    def add(self, a, b):
        return self.math('ADD', a, b, 0)

    def scale(self, vec, k):
        return self.vec('SCALE', vec, k, 0)

    def noise(self, p, scale, detail, rough, label, warp=0.):
        n = self.node('TexNoise', 0, NAME+label)
        n.noise_dimensions = '2D'
        self.bind(n, [(0, p), ('Scale', scale), ('Detail', detail),
                      ('Roughness', rough), ('Distortion', warp)])
        return n.outputs

    def split(self, vec):
        n = self.node('SeparateXYZ', 0)
        self.bind(n, [(0, vec)])
        return n.outputs

    def data(self, key):
        n = self.node('Attribute', 0, NAME+key)
        n.attribute_name = NAME+key
        return n.outputs['Vector']

    def smooth(self, x, a, b, c, d, name):
        n = self.node('MapRange', 0, NAME+name)
        n.interpolation_type = 'SMOOTHSTEP'
        return self.bind(n, [(0, x), (1, a), (2, b), (3, c), (4, d)])

    def horizontal(self, p):
        xy = self.vec('MULTIPLY', p, (1., 1., 0.), 0)
        return self.vec('LENGTH', xy, None, 0)

    def sample(self, image, name, channel, p, scale, turn=0., offset=(0., 0., 0.)):
        a = self.node('Mapping', 0, NAME+name+' chart')
        uv = self.bind(a, [(0, p), (1, offset), (2, (0., 0., turn)), (3, scale)])
        n = self.node('TexImage', 0, NAME+name)
        n.image = image
        n.interpolation = 'Cubic'
        n.extension = 'EXTEND' if channel == 2 else 'REPEAT'
        return self.split(self.bind(n, [(0, uv)]))[channel]

    def layout(self):
        # Nodes are created upstream first. Keep editable controls easy to find.
        cols, heights = {}, {}
        for n in self.tree.nodes:
            if not n.name.startswith(NAME):
                n.name = NAME+n.name
            level = 1 + max((cols[link.from_node] for pin in n.inputs for link in pin.links),
                            default=-1)
            cols[n] = level
            y = heights.get(level, 0)
            n.location = (level*295, y)
            size = {'MAPPING': 510, 'TEX_IMAGE': 385, 'TEX_NOISE': 470, 'TEX_COORD': 335,
                    'NEW_GEOMETRY': 390, 'MAP_RANGE': 320, 'VALUE': 145}.get(n.type, 248)
            heights[level] = y - size


def small_dunes(g, st, masks, supply, rock, image):
    """Two opposing fine combs break at the edge of exposed flats."""
    # The bed changes under the wind. Bow the lines over the crests
    # and feed the smaller dunes on the lee side of each high ridge.
    bright, slope, scour = rock
    shift = g.add(g.mul(slope, .49), bright)
    st = g.vec('ADD', st, g.scale((.404, -.122, 0.), shift), 0)
    lee = g.smooth(slope, -.052, .208, .90, 1.27, 'Over the crest')
    feed = g.smooth(scour, .11, .68, 1., .37, 'Bedrock')
    flats = g.smooth(masks[2], .17, .61, 1., .15, 'Fine deposits')
    supply = g.mul(g.mul(supply, flats), g.mul(lee, feed))
    waves = []
    for i, (angle, period, intensity) in enumerate(TRAINS):
        val = g.sample(image, 'Sand waves '+str(i+1), i, st, (1./period, .57/period, 1.), -angle)
        amount = g.add(.037, g.mul(masks[i], intensity))
        waves.append(g.mul(g.add(val, -.50), amount))
    comb = g.mul(g.add(*waves), supply)
    return g.mul(comb, g.scalar('Crosswind detail', CROSSWIND_DETAIL))


def mineral_streaks(g, chart, st, supply, pan):
    """Long streaks of gravel exposed downwind with shorter erosion marks."""
    dust = g.noise(chart, 10., 2.7, .59, 'Revealed gravel', .12)['Fac']
    line = g.vec('DOT_PRODUCT', st, (.902, -.432, 0.), 0)
    along = g.vec('DOT_PRODUCT', st, (.432, .902, 0.), 0)
    along = g.mul(along, .194)
    wind = g.bind(g.node('CombineXYZ', 0), [(0, line), (1, along)])
    veins = g.noise(wind, 5.9, 3., .60, 'Shingle', .23)['Fac']
    grain = g.add(g.mul(g.add(veins, -.5), 1.14), g.mul(g.add(dust, -.5), .8))
    grain = g.mul(grain, g.add(.20, g.mul(.71, supply)))
    channels = g.vec('MULTIPLY', wind, (1., .79, 1.), 0)
    spurs = g.noise(channels, 1.78, 4., .475, 'Deposits', .055)['Fac']
    scored = g.smooth(spurs, .39, .61, -.12, .17, 'Erosion')
    grain = g.add(grain, g.mul(scored, g.add(.28, g.mul(.94, pan))))
    return grain, veins, spurs


def crest_edges(g, rock, little, warp, veins, spurs):
    """A worn shoulder of lighter sand and the dark trough behind it."""
    bright, slope, scour = rock
    broken = g.mul(g.add(little, -.5), .22)
    shoulder = g.add(g.add(bright, broken), g.mul(g.add(spurs, -.5), .46))
    shoulder = g.add(shoulder, g.mul(g.add(veins, -.5), .36))
    drop = g.smooth(shoulder, .45, .75, 0., 1., 'Lee side')
    brim = g.smooth(shoulder, .76, .965, 0., 1., 'Over the lip')
    side = g.smooth(slope, -.03, .21, .035, .32, 'Slope')
    worn = g.mul(g.math('SUBTRACT', drop, brim, 0), side)
    lip = g.add(bright, g.add(warp, -.52))
    lip = g.add(lip, g.mul(g.add(veins, -.5), .66))
    lip = g.smooth(lip, .67, 1.05, 0., .21, 'Loose tips')
    local = g.add(g.mul(slope, .67), g.mul(scour, -.331))
    return g.add(g.add(local, lip), worn)


def hardpan(g, chart, pan, little, veins, image):
    lo, near, w, h = PAN_CHART
    shelf = g.sample(image, 'Scoured margins', 2, chart, (1./w, 1./h, 1.),
                     offset=(-lo/w, -near/h, 0.))
    apron = g.add(pan, g.mul(g.add(veins, -.5), .52))
    apron = g.add(apron, g.mul(g.add(little, -.5), .8))
    pale = g.smooth(apron, .32, .82, 0., .31, 'Light detritus')
    return g.add(pale, g.mul(g.add(shelf, -.502), 1.48))


def gravel(g, color, pan, veins, spurs, little, detail):
    """Small, stranded bars of coarse grains in the palest deposits."""
    sand = g.smooth(g.split(color)[0], .49, .79, 0., 1., 'Exposed silt')
    bed = g.smooth(pan, .18, .74, 0., 1., 'Pan floor')
    # Only the seams that have been stripped of fines show through.
    cover = g.add(g.mul(veins, .47), g.mul(spurs, .34))
    cover = g.add(cover, g.mul(little, .19))
    reg = g.smooth(cover, .371, .514, .274, 0., 'Gravel bars')
    amount = g.mul(g.mul(bed, sand), g.mul(reg, detail))
    return g.scale(color, g.math('SUBTRACT', 1., amount, 0))


def haze(g, chart, r, color):
    """Attenuate the reflected light in long views. DUST owns the veil."""
    west = g.vec('DOT_PRODUCT', chart, (1., 0., 0.), 0)
    air = g.smooth(west, 3., 51., 1., .33, 'Western extinction')
    distance = g.smooth(r, 79000., 177000., 1., .48, 'Long slant path')
    color = g.scale(color, g.mul(air, distance))
    diff = g.bind(g.node('BsdfDiffuse', 0, NAME+'Twilit sand'), [(0, color)])
    # The main fade stays centred on the aircraft throughout. A second,
    # smaller fade covers the extremity of the translating mesh.
    reach = g.smooth(r, *base.LAND_FADE, 0., 1., 'Into Hair')
    coords = g.node('TexCoord', 0).outputs['Object']
    outer = g.horizontal(coords)
    end = base.LAND_FADE[1]
    rim = g.smooth(outer, end-16000., end-500., 0., 1., 'Outer fade')
    reach = g.add(reach, g.mul(g.math('SUBTRACT', 1., reach, 0), rim))
    # Cycles switches from land to sky in the denoising guide along a
    # single contour. Spread that decision across samples in a pixel.
    # Zero mean, fixed to the moving land and zero at both ends of the fade.
    fine = g.node('TexWhiteNoise', 0, NAME+'Subpixel fade')
    sample = g.bind(fine, [(0, coords)])
    weight = g.mul(reach, g.math('SUBTRACT', 1., reach, 0))
    reach = g.add(reach, g.mul(weight, g.mul(.26, g.add(sample, -.5))))
    tr = g.bind(g.node('BsdfTransparent', 0), [])
    return g.bind(g.node('MixShader', 0), [(0, reach), (1, diff), (2, tr)])


def material(ob):
    g = SandGraph(NAME+'Sand and reg')
    image = bake()
    chart = g.data('Chart')
    masks = g.split(g.data('Comb'))
    rock = g.split(g.data('Brink'))
    r = g.horizontal(g.node('NewGeometry', 0).outputs['Position'])
    # Turn the wind with the substrate. Let short lips take their own course.
    warp = g.noise(chart, .47, 4., .49, 'Deflected flow')
    st = g.vec('ADD', chart, g.scale(warp['Color'], .83), 0)
    little = g.noise(st, 2.35, 2.5, .52, 'Torn ends')
    st = g.vec('ADD', st, g.scale(little['Color'], .129), 0)
    spots = g.noise(st, .39, 3., .535, 'Varying supply', .17)['Fac']
    active = g.smooth(spots, .369, .639, .071, 1., 'Bare patches')

    comb = small_dunes(g, st, masks, active, rock, image)
    grain, veins, spurs = mineral_streaks(g, chart, st, active, masks[2])
    crests = crest_edges(g, rock, little['Fac'], warp['Fac'], veins, spurs)
    flats = hardpan(g, chart, masks[2], little['Fac'], veins, image)
    forms = g.add(g.add(crests, flats), grain)
    detail = g.scalar('Fold detail', FOLD_DETAIL)
    texture = g.add(comb, g.mul(forms, detail))
    near = g.smooth(r, 82500., 150000., 1., .205, 'Dust erases detail')
    tone = g.add(1., g.mul(near, texture))
    tone = g.math('MAXIMUM', tone, .43, 0)
    pigment = far_pigment(g, chart, g.data('Pigment'))
    color = g.scale(pigment, g.mul(tone, g.scalar('Land level', LEVEL)))
    # Preserve the hue as tightly packed layers approach a light sand
    # albedo. Red is the largest channel before the blue world fill.
    red = g.split(color)[0]
    excess = g.math('MAXIMUM', 0., g.add(red, -SAND_KNEE), 0)
    spread = SAND_LIMIT - SAND_KNEE
    t = g.mul(excess, 1./spread)
    soft = g.mul(spread, g.math('TANH', t, 0., 0))
    peak = g.add(SAND_KNEE, excess)
    gain = g.math('DIVIDE', g.add(SAND_KNEE, soft), peak, 0)
    color = g.scale(color, gain)
    color = gravel(g, color, masks[2], veins, spurs, little['Fac'], detail)
    g.to_surface(haze(g, chart, r, color), 0)
    g.layout()
    ob.data.materials.append(g.mat)


def build():
    group = bpy.data.collections.new('DUNES')
    bpy.context.scene.collection.children.link(group)
    land = shell(group)
    drift(land)
    material(land)
