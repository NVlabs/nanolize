"""Scene G, 11:30 UT. Refine the shared white-light eclipse in its own axes.

All streamer angles below are in degrees counterclockwise from the right
of the *north-up* plate. The Moon is instead in the zenith-up basis.
Radii are in solar semidiameters. Arrays in the field functions have one
row per radius and one column per angle. The shared field supplies the
radial law and the main forms. All refinements are radiance on those same
surfaces, computed at build time. Only scattered light is animated.
"""
import numpy as np
import base
import shared

PREFIX = base.SUN_PREFIXES[0]
RADIANCE = PREFIX + '.radiance'
SCATTER = PREFIX + '.scatter'
FILAMENT_SEED = 73911
TRACE_SEED = 3761103
DEPTH_SEED = 703761
POLAR_SEED = 173690
SHEET_SEED = 170630

# Insert one radial sample in each interval inside each range. Overlap is
# intentional. Each corona ring costs 1,536 faces, each veil ring 3,072.
RADIAL_SPLITS = ((1.04, 2.60), (1.21, 1.97))
# Multipliers for the animated contribution, outside and inside the Moon.
GLARE_GAIN = .428
LIMB_GAIN = .47

# One shallow breath. Let the light subside for the cut to the round cover.
BREATH = ((-12, .13), (1, .145), (32, .235), (62, .60), (85, 1.), (96, .72),
          (113, .085), (128, .025), (161, .075), (196, .145), (221, .17))

# (north-up position, lateral drift, angular width, contrast)
SCOOPS = ((77, -12, 9.6, .79), (109, 20, 8, .65), (-99, -21, 7.3, .71))
LANES = ((9, 2, 3.5, .48), (-19, 10, 3.5, .57), (-45, 23, 1.45, .30),
         (-62, 9, 4.1, .29))
PLUMES = ((60, -13, .43, .79), (-112, -21, .53, .76), (128, 19, .64, .59))
ROOTS = ((31., -7., 4., .32), (193., -4., 6.7, .45))
# Core of the six rays in shared.eclipse. Footpoint, drift, width, break
# above photosphere (five only), relative brilliance and projected length.
THREADS = (
    (  18,   9, .66, .53, .85, 1.52),
    ( -41,  30, .58, .59, .89, 1.72),
    (  -6,   0, .77, .86, .41, 1.02),
    ( -54,  26, 1.5, .29, .44,  .74),
    (  57,  -8, .62, .73, .87,  .62),
    (-119, -19, .81, None, .58,  .82),
)
# Magnetic arcades just beyond the occultation. Footpoint angle,
# transverse radius, height, inclination, near flank and visibility.
ARCHES = ((26.2, .162, .319, -.09, -1, .68),
          (170., .119, .306, -.29,  1, .59),
          (-33., .089, .242,  .33, -1, .58),
          (196., .139, .381, -.17, -1, .46))

# Sparse bundles through the helmets, fan and polar holes. Footpoint,
# bend by large radius, opening, foot count, height over photosphere, light.
BUNDLES = (
    (-130, -14,  4.2,  9, .51, .37), (-112, -18, 3.8, 10, .45, .61),
    (-84,    5,  9.0, 16, .26, .51), (-65,   13, 5.1,  8, .38, .56),
    (-52,   25,  3.6,  9, .60, .42), (-39,   24, 4.2, 14, .85, .36),
    (-10,    4,  5.0,  8, .52, .26), ( 20,    7, 6.7, 13, .80, .31),
    ( 37,   -7,  4.4,  9, .61, .41), ( 58,   -9, 3.9,  9, .54, .58),
    ( 78,  -13,  5.8, 11, .34, .65), ( 96,   12, 8.0, 12, .44, .61),
    (118,   17,  6.1, 10, .29, .47), (147,   15, 3.5,  7, .60, .28),
    (173,    5,  8.9, 10, .37, .22), (201,  -14, 5.3,  8, .54, .36),
    (151,   20,  5.6, 13, .54, .30), (167,    8, 6.1, 12, .58, .48),
    (184,  -13,  8.3,  9, .65, .41), (211,  -16, 5.6, 13, .35, .30),
)

# The edge of each helmet gathers into an existing hairline at a different height.
# angle on limb, final drift, lower & upper widths, neck heights, edge contrast
HELMETS = ((23, 4, 11, 14, .42, .65, .81),
           (-6, .4, 9.1, 8, .32, .48, .67),
           (-37, 24, 10, 8, .36, .56, .62))
# Narrow cusps, several distinct emission sheets in projection per side.
SHEETS = ((.47, .161, .68), (.725, .189, .92), (.94, .40, 1.15),
          (1.08, .185, .74), (1.285, .245, .56))

# Two depths through the plume system.  At a given location there is
# optically thin light both in front of and behind the principal fan.
# Fine scales expressed as the number of correlation lengths per turn.
WISPS = ((.76, .24, 457, 903), (1.16, .82, 301, 742))

# Curved edges in the K corona. Angles at foot, elbow, outer end,
# length, edge softness, sign of side occupied by the sheet, strength.
FOLDS = (
    (141, 156, 165, .81, .46, +1, .67),
    (168, 154, 181, .50, .43, -1, .42),
    (210, 194, 195, .74, .42, -1, .69),
    (214, 211, 200, .55, .35, -1, .54),
    ( 42,  38,  29, .97, .29, -1, .68),
    ( 38,  31,  27, .76, .54, -1, .51),
    ( 11,   5,  24, .66, .39, +1, .70),
    ( 22,  15,  24, .83, .29, -1, .46),
    ( -9, -17,  -8, .65, .55, +1, .48),
    (-20,  -6, -10, .84, .51, -1, .38),
    (-34, -19, -14, .66, .38, -1, .43),
    (-47, -35, -19, .72, .28, +1, .54),
)

# Local correlation scales along and across the projected rays, in solar
# radii and angular intervals per turn. Near crossings of streamer sheets
# these short, slanting textures interrupt the long filaments.
STRANDS = ((.102, 239, .102), (.046, 487, .080), (.025, 916, .047))

# Narrow strands escaping the polar holes. Directions in the north-up
# basis. Foot, angular deflection, spread at the limb, radial extent,
# number of visible strands, intensity relative to the local field.
TUFTS = (
    ( 55.7, -11.4, 1.6, .65,  5, 1.46),
    ( 61.4, -10.0, 2.8, .51,  8, 1.30),
    ( 67.8,  -8.6, 1.3, .28,  5,  .86),
    ( 82.1,  -2.7, 1.5, .44,  5, 1.36),
    ( 89.8,   4.3, 3.5, .30, 12,  .76),
    (101.3,   7.5, 1.9, .46,  7, 1.44),
    (116.4,  17.6, 1.2, .36,  4, 1.04),
    (125.4,  19.4, 4.0, .54,  7,  .62),
    (-64.3,  13.3, 2.2, .53,  8,  .76),
    (-72.2,  10.6, 1.7, .38,  6,  .91),
    (-83.5,   4.5, 3.4, .27,  7,  .98),
    (-92.3,  -3.8, 1.6, .49,  3, 1.61),
    (-103.,  -7.2, 3.0, .44,  7,  .84),
    (-114., -18.2, 2.8, .61,  5, 1.15),
    (-120., -18.9, 1.3, .64,  3, 1.74),
    (-131., -17.1, 4.4, .39,  8,  .87),
)

# Brighter structures seen almost tangent to a folded sheet. The first
# three angles describe the foot, bend and asymptote. Two heights place
# the strongest ridge and set how far it lasts. Last fields are spread
# at the root, strand count and strength. Keep sparse at the poles.
RIBBONS = (
    (  35.,   32.,  27., .41, .53, 2.9,  8, .66),
    (  17.,   18.,  27., .55, .89, 4.5, 13, .77),
    (  11.,   20.,  26., .32, .34, 2.7,  7, .52),
    (  -9.,   -3.,  -8., .50, .67, 3.1, 11, .70),
    ( -14.,  -20.,  -6., .39, .40, 3.7,  6, .57),
    ( -44.,  -24., -12., .68, .72, 2.9,  8, .81),
    ( -31.,  -29., -12., .50, .47, 4.1, 11, .46),
    ( -51.,  -37., -24., .27, .40, 4.4,  6, .50),
    ( 139.,  151., 160., .56, .77, 3.2,  7, .54),
    ( 163.,  152., 169., .31, .34, 4.7, 12, .67),
    ( 178.,  191., 163., .51, .46, 5.1, 10, .48),
    ( 190.,  172., 180., .39, .58, 4.2,  9, .51),
    ( 198.,  204., 187., .42, .64, 3.6, 11, .74),
    ( 207.,  200., 190., .47, .42, 6.5, 16, .58),
    ( 154.,  177., 173., .36, .41, 5.3, 11, .67),
    ( 216.,  209., 188., .34, .44, 1.9,  7, .59),
)


# Column density at the head of each streamer. Foot, bend, angular
# width, change in width with height, peak height, span, contrast.
HEADS = (
    # The western helmets
    ( 26,  1.4,  12, -5, .50, .24, 1.39),
    ( -6,    2,   7,  0, .42, .22,  .91),
    (-36,   20,   9,  0, .43, .24, 2.14),
    # Diffuse eastern fan, including a hollow
    (203,  -14,   9,  0, .43, .30,  .93),
    (153,   10,  10,  0, .54, .34,  .53),
    (187,  -15,   5,  0, .61, .38, -.49),
    # Overlapping flanks in projection
    ( 39,   -4,   5,  0, .60, .40,  .62),
    (-28,    8,   6,  0, .51, .50,  .73),
    (168,    7,  13,  0, .54, .46,  .91),
    # The longer streamer above the short central one and the fine ray
    (-42,   19,   7,  0, .69, .41, 1.44),
    ( -7,    1, 5.1,  0, .48, .19, 1.10),
    ( 20,    5, 5.8,  0, .78, .43,  .63),
)

# The bright eastern fan is made of overlapping sheets. Its northern
# lip reaches further than the small ragged shelf at the southern edge.
# Each row follows the thinner space between sheets, with a bank on
# just one side. Angles along the curve, width at foot & tip, height,
# life of the thinner region, attenuation, side of bright bank.
CHANNELS = (
    (137, 149, 151, 3.6, 1.2, .50, .47, .63,  1),
    (161, 168, 155, 2.9, 4.6, .38, .33, .55, -1),
    (188, 169, 178, 5.8, 1.4, .35, .36, .80,  1),
    (182, 182, 198, 1.4, 5.5, .89, .48, .38, -1),
    (195, 204, 197, 1.8, 3.8, .41, .35, .79,  1),
    (217, 201, 206, 4.6, 4.3, .63, .46, .62, -1),
    ( 34,  28,  25, 2.3, 1.4, .39, .36, .68, -1),
    (  7,  15,  10, 2.8, 4.4, .29, .41, .84,  1),
    (-17, -12,  -9, 2.0, 3.0, .29, .33, .92,  1),
    (-30, -27, -15, 3.9, 1.2, .14, .28, .80, -1),
    (-46, -33, -18, 2.8, 2.7, .50, .46, .61, -1),
)


def _channels(a, h):
    """Unequal flanks. The sheet seen tangent to the line of sight
    stays bright a little further out than the hollow beside it."""
    result = np.ones((len(h), a.size))
    for foot, knee, tip, w1, w2, peak, span, depth, side in CHANNELS:
        da = (a-foot+180)%360-180
        cols = np.where(np.abs(da[0])<42)[0]
        t = 1 - np.exp(-1.62*h)
        bend = 2*t*(1-t)*(knee-foot) + t*t*(tip-foot)
        w = (1-t)*w1+t*w2
        x = (da[:, cols]-bend)*side
        hollow = np.exp(-.5*(x/w)**2-((h-peak)/span)**2)
        crest = np.exp(-.5*((x-1.44*w)/(.27+.17*w))**2-((h-1.27*peak)/span)**2)
        result[:, cols] *= 1 + depth*(.86*crest-hollow)
    # Light turns the corner under the northern tuft of the broad fan.
    result *= 1+.68*_brush(a, 142+17*np.tanh(h), 6.5)*np.exp(-((h-.96)/.59)**2)
    result *= 1-.42*_brush(a, 198, 16)*np.exp(-((h-.81)/.55)**2)
    return result


def _polar_brushes(a, h):
    """The bright walls of the two polar holes gather the footpoints
    of open flux into narrow clumps. A few climb out of the K corona.
    Keep the spaces between these associations darker at low heights."""
    # Foot, final angle, deflection along the way, spread, radial
    # height of maximum contrast, number of bright threads, gain.
    groups = (
        ( 51.,  42.,  2.3, 1.9, .46,  6, 1.36),
        ( 57.,  48.,  4.2, 1.7, .68,  9, 2.4),
        ( 83.,  80., -2.9, 2.4, .32,  7, 1.85),
        (104., 115.,  2.4, 3.1, .39,  8, 1.44),
        (117., 125.,  3.1, 1.3, .25,  4, 1.23),
        (-57., -30., -3.8, 3.6, .48, 11, 1.72),
        (-74., -62., -2.9, 1.5, .29,  7, 1.93),
        (-91., -96.,  2.0, 1.2, .47,  4, 1.85),
        (-104.,-111., -1.2, 2.1, .34,  8, 1.22),
        (-120.,-138., -4.9, 1.8, .62,  6, 2.43),
    )
    rng = np.random.default_rng(130773)
    result = np.zeros((len(h),a.size))
    t = h/(.6+h)
    for foot, tip, drift, spread, top, count, gain in groups:
        da = (a-foot+180)%360-180
        cols = np.where(np.abs(da[0])<37)[0]
        centre = t*(tip-foot) + 4*t*(1-t)*drift
        x = da[:,cols]-centre
        for _ in range(count):
            height = top*rng.uniform(.48,1.19)
            off = rng.normal(0,spread)*(.64+t) + t*rng.normal(0,1.6)
            off += rng.normal(0,4.7)*t*(1-t)
            w = rng.uniform(.17,.53)
            width = np.hypot(w,.4*np.gradient(centre+off,axis=0))
            z = (x-off)/width
            beam = (np.exp(-.5*z*z) + .26*np.exp(-.042*z*z))*w/width
            result[:,cols] += beam*gain*rng.uniform(.39,1.34)*np.exp(-((h-height)/(.84*height))**2)
    deep = _brush(a,93+4*t,27)+_brush(a,-88-12*t,32)
    # Two short clumps of the north polar brush show above the thick
    # side of the Moon, where just the outer part of each ray is exposed.
    tuft = 1.58*_brush(a, 76-7*t**1.6, .34)*np.exp(-((h-.26)/.19)**2)
    tuft += 2.04*_brush(a, 83+5*t-2*t*t, .51)*np.exp(-((h-.34)/.19)**2)
    tuft += 1.22*_brush(a, 95-5*t, .36)*np.exp(-((h-.31)/.15)**2)
    tuft += 1.19*_brush(a, 91-1.4*t, .23)*np.exp(-((h-.21)/.17)**2)
    return (1+3.6*np.tanh((result+tuft)/3.6)) * (1-.59*deep*np.exp(-((h-.32)/.42)**2))


def _polar_edges(a, h):
    """Sparse plumes on the walls of the polar holes. Several rays
    emerge together, opening out faster below the first half radius.
    They appear much foreshortened on the deep side of the Moon."""
    # Uneven sectors of open field. Attenuate the higher fine rays
    # away from the walls, leaving more light close to the occultation.
    t = 1-(1+1.22*h)**-2.1
    holes = (.76*_brush(a, 110+9*t, 6.2) + .54*_brush(a, 89-5*t, 3.8)
             + .68*_brush(a, -59+10*t, 4.7) + .64*_brush(a, -83-7*t, 5.6))
    quiet = 1-holes*(1-np.exp(-h*11))*np.exp(-(h/.85)**2)
    # Footpoint, bend, separation, radial span, peak strength.
    light = np.zeros_like(quiet)
    for foot, drift, split, reach, strength in (
            ( 71.3, -10.2, 3.63, .43, .23),
            ( 96.1,   8.2, 2.57, .39, .14),
            (119.8,  10.3, 2.38, .61, .19),
            (-71.4,  13.8, 2.23, .44, .39),
            (-94.7,  -5.5, 3.41, .37, .16)):
        delta = (a-foot+180)%360-180
        cols = np.where(np.abs(delta[0]) < 28)[0]
        track = drift*t*(.72+.28*t) + 5.1*np.sin(foot)*t*(1-t)
        for pos, w, height, value in ((0,.31,1.,1.),(-.57,.17,.83,.67),
                                      (.84,.21,.58,.73),(-1.01,.53,.38,.45)):
            x = track + pos*split*(.31+t) + .39*np.sin(foot+pos*6+h*5)
            sigma = np.hypot(w,.42*np.gradient(x,axis=0))
            z = (delta[:,cols]-x)/sigma
            peak = np.exp(-((h/reach-.56*height)/(.68*height))**2)
            peak *= .68+.32*np.cos(12*h+foot+pos*4)
            core = np.exp(-.5*z*z)+.33*np.exp(-.032*z*z)
            light[:,cols] += strength*value*peak*core*w/sigma
    return quiet, light


def _ribbons(a, h):
    """Fine streamers at several depths. Use a bent envelope with a
    mixture of faint and much brighter traces near the tangencies."""
    rng = np.random.default_rng(SHEET_SEED)
    field = np.zeros((len(h), a.size))
    for foot, middle, end, peak, span, spread, count, gain in RIBBONS:
        da = (a-foot+180)%360 - 180
        cols = np.where(np.abs(da[0]) < 52)[0]
        off = da[:, cols]
        b = 1-np.exp(-h*rng.uniform(1.31, 1.72))
        common = 2*b*(1-b)*(middle-foot) + b*b*(end-foot)
        for _ in range(count):
            x = rng.normal(0,spread)
            mid = rng.normal(0,spread*.43)
            theta = common + (1-b)**2*x + 2*b*(1-b)*mid + b*b*rng.normal(0, 1.62)
            theta += rng.uniform(-.48,.48)*np.cos(h*rng.uniform(4,9)+x)
            # A fine ray widens in projection as it travels outwards.
            w = rng.uniform(.121, .264)*(1-.14*b)
            width = np.hypot(w, .38*np.gradient(theta, axis=0))
            z = (off-theta)/width
            core = np.exp(-.5*z*z)
            shoulder = np.exp(-.5*((z-np.sign(mid)*2.8)/1.71)**2)
            strength = (core-.29*shoulder)*w/width
            strength *= .73+.27*np.sin(h*(12+mid)+x*3)
            height = np.exp(-((h-peak*rng.uniform(.41,1.4))/(span*rng.uniform(.32,1.06)))**2)
            field[:, cols] += gain*rng.uniform(.57,1.42)*strength*height
    # The complex western helmets resolve into stronger individual
    # filaments. More projected layers blend together across the fan.
    contrast = 1.03 + .48*_brush(a, -15, 55)
    return np.exp(contrast*np.tanh(field))


def _streamer_heads(a, h):
    """Increase the path length at the head of each helmet. The lower
    edge is less steep and the centre is diffuse. Outer rays still fade
    according to the shared radial law."""
    v = 1-np.exp(-1.5*h)
    heads = np.zeros((len(h), a.size))
    for foot, bend, w, taper, peak, span, gain in HEADS:
        shape = _brush(a, foot+bend*v, w+taper*v)
        heads += gain*shape*np.exp(-((h-peak)/span)**2)
    # Shorten the central ray so the two upper points read separately.
    return (1+heads)*(1-.57*_brush(a, -5, 4)*np.exp(-((h-1.19)/.53)**2))


def _polar(a, h):
    """Dark holes at high latitudes, brighter field lines at their edges.
    Rays from a common source diverge until they become nearly radial.
    Let a few fine, bright single threads survive the drop in density."""
    rand = np.random.default_rng(POLAR_SEED)
    plumes = np.zeros((len(h), a.size))
    v = 1 - (1+1.22*h)**-1.6
    for foot, bend, w, length, count, power in TUFTS:
        delta = (a-foot+180)%360-180
        cols = np.where(np.abs(delta[0]) < 45)[0]
        da = delta[:, cols]
        for _ in range(count):
            shift = rand.normal(0, w*.74)
            drift = bend + shift*.85 + rand.normal(0, 1.25)
            theta = shift + drift*v + rand.normal(0, 1.6)*v*(1-v)
            theta -= 1.18*bend*v*(1-v)**2
            # The denser foot and the remaining fine hair do not
            # necessarily peak at the same height.
            width = rand.uniform(.13, .34)*(1+.28*v)
            span = length*rand.uniform(.62, 1.09)
            peak = rand.uniform(.20, .94)
            bright = power*rand.uniform(.38, 1.25)
            line = np.exp(-.5*((da-theta)/width)**2)
            skirt = np.exp(-.5*((da-theta)/(width*3.7))**2)
            plumes[:, cols] += bright*(line+.17*skirt)*np.exp(-((h/span-peak)/.84)**2)
    # Two separate hollows, with a shorter fringe facing the broad fan.
    north = _brush(a, 94, 31)
    south = _brush(a, -92, 26)
    holes = (.83*north + .64*south)*np.exp(-(h/.79)**2)
    holes += .52*_brush(a, 118+14*v, 6.8)*np.exp(-((h-.27)/.22)**2)
    holes += .68*_brush(a, -76+13*v, 5.5)*np.exp(-((h-.31)/.32)**2)
    return np.exp(-holes*(1-np.exp(-h*13))) * (1+2.26*np.tanh(plumes*.59))


def _depth(a, h):
    """Multiple projected heights along the line of sight. Keep the scale
    anisotropic and let it fall away rapidly outside the inner corona."""
    rng = np.random.default_rng(DEPTH_SEED)
    t = np.radians(a)
    layers = np.zeros((len(h), a.size))
    fade = np.exp(-(h/.67)**2)
    for scale, count, contrast in STRANDS:
        shift = rng.uniform(-.8, .8)
        shear = 14*np.sin(2*t+shift) + 2.7*np.sin(7*t-shift)
        across = (a + shear*np.tanh(1.53*h))*(count/360)
        along = (np.log1p(h)+.036*np.sin(15*t+shift))/scale
        i = np.floor(across).astype(int)
        j = np.floor(along).astype(int)
        x = across - i
        y = along - j
        x = x*x*(3-2*x)
        y = y*y*(3-2*y)
        # Only the angular axis wraps.
        noise = rng.normal(size=(np.ptp(j)+2, count))
        j -= j.min()
        v0 = noise[j, i%count]*(1-x) + noise[j, (i+1)%count]*x
        v1 = noise[j+1, i%count]*(1-x) + noise[j+1, (i+1)%count]*x
        layers += contrast*(v0*(1-y) + v1*y)
    return np.exp(1.53*layers*fade)


def _folds(a, h):
    """Projected edge enhancements where an optically thin sheet turns
    edge-on. A sharp bank on one side, softer falloff into the body."""
    total = np.zeros((len(h), a.size))
    for first, middle, end, height, sigma, side, strength in FOLDS:
        bend = np.tanh(h/(height*.93))
        theta = (1-bend)**2*first + 2*bend*(1-bend)*middle + bend*bend*end
        theta += .12*np.sin(h*10+first)
        width = sigma * (.9+.40*bend)
        delta = ((a-theta+180)%360-180)*side
        edge = np.where(delta > 0, (1+(delta/width)**2)**(-.48), np.exp(-.5*(delta/width)**2))
        fade = np.exp(-((h/height-.57)/.62)**2)
        shade = np.exp(-.5*((delta+1.3)/1.18)**2)
        total += strength*(edge-.55*shade)*fade
    return np.exp(.97*np.tanh(total))


def _wisps(a, h):
    """Trace open field lines back to a ribbon of varying brightness.
    A shared, curved footpoint map for each depth keeps them in families.
    Light at the poles comes out in thin brushes. Less contrast in the fan."""
    rng = np.random.default_rng(TRACE_SEED)

    def texture(angle, count):
        # Periodic cubic interpolation avoids a step on the western axis.
        data = rng.normal(size=count)
        t = angle*(count/360)
        i = np.floor(t).astype(int)
        f = t-i
        f = f*f*(3-2*f)
        return (1-f)*data[i%count] + f*data[(i+1)%count]

    rays = 0
    for shear, phase, middle, small in WISPS:
        t = np.radians(a)
        field = 13*np.sin(2*t+.15) + 3.2*np.sin(5*t-phase) + texture(a, 13)
        s = (1-np.exp(-1.82*h))**(1+.68*phase)
        foot = a + shear*field*s + .29*texture(a, 34)*np.sin(7*h+phase)
        light = .71*texture(foot, middle)+.59*texture(foot, small)
        weight = np.clip(.57+.48*texture(foot, 42)+.18*texture(foot, 128), .07, 1.2)
        rays += light*weight
    strength = (.357+.035*np.sin(np.radians(a+.5))**2)*np.exp(-(h/.54)**1.8)
    return np.exp(strength*1.85*np.tanh(rays/1.85))


def _arcades(r, a):
    """Broken tangencies of nested loops seen across the streamer roots.
    Use the same expanding tube for the cavity and the lit edges of a
    given arcade. Its high side turns away earlier from the line of sight."""
    rng = np.random.default_rng(7506)
    light = np.ones((len(r), a.size))
    for angle, w, height, lean, near, contrast in ARCHES:
        da = (a-angle+180)%360-180
        cols = np.where(np.abs(da[0])<26)[0]
        t = np.radians(da[:,cols])
        y = (r*np.cos(t)-1)/height
        x = (r*np.sin(t)-lean*height*y)/w
        x += .19*y*(1-y)*near
        x *= 1-.21*y+.09*np.sin(y*6+angle)
        y += .09*x*x + .20*x*y*near
        shell = np.hypot(x, y)
        z = np.arctan2(y, near*x)
        ridges = np.zeros_like(x)
        for frac, power in ((.57,.48), (.78,.59), (.99,1.46), (1.07,.62), (1.19,.34)):
            phase = rng.uniform(0, 2*np.pi)
            offset = .077*np.sin(3*z+phase)+.037*np.cos(5*z-angle)
            width = rng.uniform(.025,.061)
            x0 = (shell-frac-offset)/width
            crest = np.exp(-.5*x0**2)
            wake = np.exp(-.5*((x0+2.7)/1.61)**2)
            height_along = rng.uniform(.34,1.94) + .27*np.cos(phase)
            path = np.exp(-.5*((z-height_along)/rng.uniform(.44,1.23))**2)
            # Short bright tangencies disappear into diffuse low strands.
            path *= .79+.21*np.cos(3.1*z+phase+frac*2)
            ridges += (crest-.53*wake)*power*path
        cavity = np.exp(-(shell/.84)**4) * (.80+.20*np.sin(4*z+.45))
        light[:,cols] *= (1-.56*contrast*cavity)*np.exp(contrast*np.tanh(ridges))
    return light


def _footpoints(a, h):
    """Resolve the narrow bands between neighboring streamer bases.
    Their fans open at unequal rates and feather into the brighter
    sheets within the inner half solar radius."""
    rng = np.random.default_rng(30673)
    result = np.zeros((len(h),a.size))
    for angle, turn, width, length, count in (
            (  38, -13, 4.8, .31,  9), (  12,  18, 5.1, .41, 11),
            (  -8,  -9, 3.8, .25,  6), ( -21,  13, 3.1, .24,  8),
            ( -48,  14, 5.7, .33, 13), ( -78,   6, 6.8, .19, 14),
            (-101, -10, 4.4, .24,  7), ( 137,  17, 6.2, .38,  8),
            ( 158,   6, 4.1, .37, 10), ( 177,   4, 5.9, .27, 15),
            ( 188,   8, 3.8, .32,  5), ( 207,  -4, 5.7, .24, 11)):
        delta = (a-angle+180)%360-180
        cols = np.where(np.abs(delta[0]) < 34)[0]
        t = np.tanh(1.98*h)
        common = turn*t
        for _ in range(count):
            x0 = rng.normal(0,width)
            track = common + x0*(1-.41*t) + t*(1-t)*rng.normal(0,10)
            w = rng.uniform(.16,.53)*(1+.8*t)
            sigma = np.hypot(w,.40*np.gradient(track,axis=0))
            z = (delta[:,cols]-track)/sigma
            z *= rng.choice((-1,1))
            bank = np.exp(-.5*z**2) - .7*np.exp(-.5*((z-2.34)/1.73)**2)
            root = rng.uniform(.05,.19)
            fade = np.exp(-((h-root)/(length*rng.uniform(.29,.92)))**2)
            gain = .68 if angle >= 137 else 1.
            result[:,cols] += gain*bank*fade*(w/sigma)*rng.uniform(.51,1.55)
    return np.exp(1.08*np.tanh(result))


def _helmets(a, h):
    """Let the two flanks of each helmet narrow to a cusp at unequal rates."""
    result = np.zeros((len(h), a.size))
    for angle, bend, w1, w2, h1, h2, amount in HELMETS:
        c = angle + bend*(1-np.exp(-1.5*h))
        for width, neck in ((-w1, h1), (w2, h2)):
            for frac, sigma, scale in SHEETS:
                s = np.sin(width*.68+frac*14)
                theta = c + frac*width / (1 + (h/(neck*(frac+.114*s)))**2.37)
                theta += (s*.84+.16*np.sin(h*9.+s*6))*np.exp(-h*1.3)
                f = _brush(a, theta, sigma)
                opening = _brush(a, theta+np.sign(width)*(1.36+s*.48), sigma*2.4)
                line = f - .41*opening
                result += amount*scale*line*np.exp(-((h/neck-.86-.30*s)/.76)**2)
    return np.exp(.94*np.tanh(result))


def _filaments(a, h):
    """Trace small families of nearby curved rays. Positive & negative
    contrast within a family. Avoid putting texture on the background."""
    rng = np.random.default_rng(FILAMENT_SEED)
    detail = np.zeros((len(h), a.size))
    for angle, bend, w, count, scale, contrast in BUNDLES:
        da = (a-angle+180)%360-180
        cols = np.where((da > min(0, bend)-w*3) & (da < max(0, bend)+w*3))[1]
        offset = da[:, cols]
        iso = np.sin(np.radians(angle))**2
        # Polar fields diverge, those in helmets gather toward cusps.
        converge = -.75 + iso
        group = np.zeros((len(h), len(cols)))
        for _ in range(count):
            x0 = rng.normal(0, w*.69)
            length = scale*rng.uniform(.67, 1.64)
            k = rng.uniform(.19, .54)
            drift = (1-np.exp(-2.05*h))*((.43+iso*.24) + (.57-iso*.24)*h*h/(h*h+k*k))
            x = x0 + (bend + x0*converge + rng.normal(0, 2.6))*drift
            x += .69*np.sin(11*h+x0)*np.exp(-h*1.6)
            sigma = np.exp(rng.uniform(np.log(.16), np.log(.56)))
            peak = rng.uniform(.04, .75)*length
            strength = rng.uniform(.42, 1.06) * (-1 if rng.random() < .34 else 1)
            width = sigma*(1+.45*drift)
            # Account for the distance swept by a curved strand across a ring.
            sigma = np.hypot(width, .40*np.gradient(x, axis=0))
            ridge = width/sigma*np.exp(-.5*((offset-x)/sigma)**2)
            taper = np.exp(-((h-peak)/(.67*length))**2)
            group += strength*ridge*taper
        detail[:, cols] += contrast*group
    return np.exp(.93*np.tanh(detail))


def _west_column(a, h):
    """Light along the sightline through the front of the western helmet.
    A cavity in one arcade still has foreground plasma. Follow the older
    field towards the cusp, keeping a few thin edges tangent to the lens."""
    t = h/(.42+h)
    centre = 25.6-3.7*t+6.4*t*t
    width = 1.3+7.1/(1+(h/.54)**3)
    column = .58*_brush(a, centre, width)*np.exp(-((h-.25)/.30)**2)
    # Two flanks have different thicknesses and cease to be visible
    # edge-on at different distances down the axis of the streamer.
    for offset, bend, scale, sigma, peak, span, gain in (
            (-9.6,  2.1, .52, .27, .57, .36, 1.6),
            (-6.8, -1.2, .36, .34, .29, .28, 1.3),
            ( 3.1,  1.6, .47, .23, .74, .35, 1.8),
            ( 5.2,  2.8, .72, .38, .49, .43,  .9),
            ( 9.1,  1.2, .58, .21, .42, .24, 1.2)):
        track = centre + offset/(1+(h/scale)**2.4) + bend*t*(1-t)*4
        sigma = np.hypot(sigma, .4*np.gradient(track, axis=0))
        end = np.exp(-((h-peak)/span)**2)
        column += gain*end*(_brush(a, track, sigma)+.3*_brush(a, track, 3.5*sigma))
    return column


def _fan(a, h):
    """As the line of sight leaves each sheet the path through it
    shortens. Let the distant edges taper at different heights, with a
    short, very fine ridge where the view just grazes a fold."""
    # Position near the surface, direction at height, height of the
    # fold, width, slope of the bright bank, contrast.
    folds = (
        (134., 158., 1.04, 2.2, -1, 1.26),
        (146., 162.,  .68, 4.7,  1, -.54),
        (141., 169.,  .81, 2.7, -1,  .73),
        (171., 177.,  .87, 3.3, -1, -.37),
        (186., 184., 1.03, 5.2,  1,  .69),
        (194., 185.,  .42, 3.2,  1, -.53),
        (209., 192.,  .73, 1.5,  1, 1.08),
        (201., 200.,  .68, 2.8,  1, -.63),
        (213., 202.,  .74, 1.3,  1, 1.23),
    )
    field = np.ones((len(h), a.size))
    v = 1-(1+h)**-1.86
    rng = np.random.default_rng(37673)
    for foot, end, peak, width, side, gain in folds:
        track = foot+(end-foot)*v + 1.8*np.sin(3.9*h+foot)*v*(1-v)*3
        width = width*(1.26-.54*v)
        delta = (a-foot+180)%360-180
        cols = np.where(np.abs(delta[0]) < 51)[0]
        x = (delta[:,cols]-(track-foot))*side
        duration = np.exp(-((h-peak)/(.10+.34*peak))**2)
        profile = np.exp(-.5*(x/width)**2)
        if gain > 0:
            # Tangencies in front of the diffuse body overlap in
            # projection. Only fragments survive through the shelf.
            for _ in range(7):
                centre = rng.normal(.44, .54)*width + rng.uniform(-4,4)*(h-peak)
                span = rng.uniform(.095,.28)
                distance = peak*rng.uniform(.56,1.18)
                w = np.hypot(rng.uniform(.17,.52),.42*np.gradient(track+side*centre,axis=0))
                ridge = np.exp(-.5*((x-centre)/w)**2-((h-distance)/span)**2)
                profile += rng.uniform(.15, .86)*ridge
        field[:,cols] *= 1+gain*duration*profile
    # A single fine return across the brighter northern shelf.
    turn = 141+17.6*v-2.6*np.exp(-((h-.45)/.38)**2)
    line = _brush(a, turn, .345) + .22*_brush(a, turn-.88, .46)
    field *= 1 + .83*line*np.exp(-((h-1.08)/.49)**2)
    return field


def _scattered(r, a, d, intensity):
    """Blur the visible light at the roots in angle, then in linear height.
    None of the covered Sun (or the pink line behind the Moon) contributes.
    Weights include the varying widths of the annuli."""
    dr = np.gradient(r[:, 0])
    area = np.clip(.5 + d / dr[:, None], 0, 1)
    src = np.minimum(intensity, 16) * area
    spectrum = np.fft.rfft(src, axis=1)
    freq = np.arange(spectrum.shape[1])

    def blur(sigma):
        width = sigma / r
        smooth = np.fft.irfft(spectrum*np.exp(-.5*(freq*width)**2), axis=1)
        weights = np.exp(-.5*((r-r.T)/sigma)**2)*dr[None, :]
        return (weights @ smooth) / (np.sqrt(2*np.pi)*sigma)

    # The wider tail is weaker. Keep all of the optical change near the source.
    inner, outer = blur(.056), blur(.159)
    halo = .61*inner + .39*outer
    radiance = halo*np.exp(-(np.maximum(d, 0)/.50)**2)
    u = np.clip((.65-d)/.34, 0, 1)
    radiance *= u*u*(3-2*u)
    mask = .041 + .91*_brush(a, 205, 18) + .29*_brush(a, 24, 15) + .77*_brush(a, -68, 21)
    # The final edge of the shared field (8 solar radii) stays dark.
    static = (.041*inner + .060*outer + .084*blur(.30)
              + .091*blur(.57))*np.clip((r[-1]-r)/2, 0, 1)

    # Light crossing the lunar limb. Sample only exposed flux. Short
    # range scatter should follow the variation of the individual roots,
    # while the weaker skirt combines light from adjacent streamers.
    def exposed(width):
        weights = np.exp(-np.maximum(d, 0)/width)*area*dr[:, None]
        ray = (intensity*weights).sum(axis=0)/weights.sum(axis=0)
        kernel = np.exp(-.5*(freq*width)**2)
        return np.sqrt(np.maximum(0, np.fft.irfft(np.fft.rfft(ray)*kernel)))

    limb = (exposed(.009), exposed(.074), (radiance*mask).max(axis=0))
    return radiance*mask, static, limb


def _read(mesh):
    def get(data, prop):
        v = np.empty((len(data), 3), dtype='f')
        data.foreach_get(prop, v.ravel())
        return v.astype(float)

    p = get(mesh.vertices, 'co')
    r = np.hypot(p[:, 0], p[:, 1])
    a = np.degrees(np.arctan2(p[:, 1], p[:, 0]))
    return r, a, get(mesh.attributes[RADIANCE].data, 'vector')


def _brush(angles, center, width):
    return np.exp(-.5 * (((angles - center + 180) % 360 - 180) / width)**2)


def _feathers(a, h):
    """Shape the scoops and the two differently lit rims of the east fan."""
    u = 1 - np.exp(-1.5*h)
    light = 1 + .25*_brush(a, 145+11*u, 5) - .48*_brush(a, 217-10*u, 6)
    # Lower-density open flux at the poles, scattered plumes at the edges.
    polar = _brush(a, 94, 24) + _brush(a, -89, 27)
    light *= 1 - .46*polar*np.exp(-(h/.53)**2)
    light *= 1 - .36*_brush(a, 184-15*u, 7)*np.exp(-((h-.46)/.30)**2)
    for angle, bend, w, strength in SCOOPS + LANES:
        light *= 1 - strength*_brush(a, angle+bend*u, w)*(.35+.65*(1-np.exp(-10*h)))
    for angle, bend, w, strength in ROOTS + PLUMES:
        light *= 1 + strength*_brush(a, angle+bend*u, w)*np.exp(-1.8*h)
    return light


def _threads(a, h):
    """Trace the long crests in the shared streamer heads. Seen edge
    on, a sheet has a sharp crest just inside a lower-density lane.
    Near the foot the two sides overlap in projection. At large radii
    the brighter lip fades into one slow arc, away from the limb."""
    light = np.ones((len(h), a.size))
    u = 1 - np.exp(-1.5*h)
    for angle, bend, w, gap, power, length in THREADS:
        da = (a-angle+180)%360-180
        cols = np.where(np.abs(da[0]) < abs(bend)+13)[0]
        mid = bend*u
        off = da[:,cols] - mid
        # The limbward end follows the rising field. The outer part
        # barely turns on the plate. Choose a different bank for each.
        k = np.cos(angle*.74)
        side = np.sign(k)
        turn = w*np.tanh((h-.44-.21*k)*2.3) + .19*np.sin(4*h+angle)
        turn += 1.38*k*np.exp(-((h-.50)/.46)**2)
        x = side*off-turn
        width = w*(.36+.09*np.cos(6*h+angle))
        sigma = np.hypot(width,.42*np.gradient(mid+side*turn,axis=0))
        spine = np.exp(-.5*(x/sigma)**2)*width/sigma
        bank = np.where(x>0, np.exp(-.5*(x/(2.03*w))**2),
                        np.exp(-.5*(x/(.6*w))**2))
        trough = np.exp(-.5*((x+w*1.37)/(.84*w))**2)
        flare = .71+.29*np.tanh(1.4*np.sin(8*h+angle))
        profile = flare*spine+.72*bank-.36*trough
        depth = (1-np.exp(-5*h))*np.exp(-((h/length-.93)/.86)**2)
        field = 1 + power*depth*(1.28*profile+.35*spine)
        if gap is not None:
            hollow = np.exp(-.5*((x+.1*w)/w)**2-((h-gap)/.093)**2)
            field *= 1 - .68*hollow
        light[:,cols] *= field
    return light


def _light(mesh, rgb, scattered):
    """Bake the static field and the scattered component to the shared mesh.
    Only camera rays pick up the change in glare. Preserve the existing
    Emission node and its strength control for lighting.
    """
    mesh.attributes[RADIANCE].data.foreach_set('vector', np.asarray(rgb, dtype='f').ravel())
    att = mesh.attributes.new(SCATTER, 'FLOAT_VECTOR', 'POINT')
    att.data.foreach_set('vector', np.asarray(scattered, dtype='f').ravel())
    mesh.update()
    tree = mesh.materials[0].node_tree
    link = tree.links.new
    em = next(n for n in tree.nodes if n.type == 'EMISSION')
    source = em.inputs['Color'].links[0].from_socket
    source.node.location = (-410, 100)

    def node(kind, name, x, y):
        n = tree.nodes.new('ShaderNode' + kind)
        n.name = n.label = name
        n.location = x, y
        return n

    field = node('Attribute', 'Veiling light', -650, -160)
    field.attribute_name = SCATTER
    b = node('Value', 'Root glare', -915, -410)
    for frame, value in BREATH:
        b.outputs[0].default_value = value
        b.outputs[0].keyframe_insert(data_path='default_value', frame=frame)
    action = tree.animation_data.action
    action.name = mesh.name + '.Exposure'
    for fc in action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = 'BEZIER'
            key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'

    ray = node('LightPath', 'Path', -915, -545)
    gate = node('Math', 'Lens only', -650, -438)
    gate.operation = 'MULTIPLY'
    link(ray.outputs['Is Camera Ray'], gate.inputs[0])
    link(b.outputs[0], gate.inputs[1])
    scale = node('VectorMath', 'Shoulder', -410, -180)
    scale.operation = 'SCALE'
    link(field.outputs['Vector'], scale.inputs[0])
    link(gate.outputs[0], scale.inputs['Scale'])
    add = node('VectorMath', 'Recorded light', -115, 0)
    add.operation = 'ADD'
    link(source, add.inputs[0])
    link(scale.outputs[0], add.inputs[1])
    link(add.outputs[0], em.inputs['Color'])


def _sample_radii(mesh, r, a, rgb, disk=False):
    """A finer grid only for radiance. Split the shared quads radially,
    retaining all original points, lunar relief and both boundaries.
    A solid disk has one extra vertex at the centre and a triangle fan."""
    per_strip = np.ones(len(r)-1, dtype=int)
    lower = r[:-1, 0]
    if disk:
        # Three extra samples where the much weaker veil dies into
        # black, 4-20 px in from the limb in the 640 mm lens.
        f = lower/r[-1, 0]
        per_strip[(f > .93) & (f < .97)] += 2
        per_strip[(f > .97) & (f < .98)] += 1
    else:
        for low, high in RADIAL_SPLITS:
            per_strip[(lower > low) & (lower < high)] += 1
    n = np.repeat(np.arange(len(per_strip)), per_strip)
    t = np.arange(len(n)) - np.repeat(np.cumsum(per_strip)-per_strip, per_strip)
    weight = (t/per_strip[n])[:, None]
    if disk:
        weight = 1-(1-weight)**1.47
    radii = np.vstack([r[n] + weight*(r[n+1]-r[n]), r[-1:]])

    def split(data):
        inner = data[n] + weight[..., None]*(data[n+1]-data[n])
        return np.concatenate([inner, data[-1:]])

    coords = np.empty((len(mesh.vertices),3), dtype='f')
    mesh.vertices.foreach_get('co', coords.ravel())
    points = split(coords[int(disk):].reshape(rgb.shape)).astype('f', copy=False)
    j = np.arange(len(radii)*a.size, dtype=np.int32).reshape(-1, a.size)
    k = np.roll(j, -1, axis=1)
    faces = np.stack((j[:-1], j[1:], k[1:], k[:-1]), axis=2).reshape(-1, 4)
    loops = faces.ravel()
    starts = np.arange(0, faces.size, 4, dtype=np.int32)
    if disk:
        points = np.vstack((coords[:1], points.reshape(-1,3)))
        fan = np.stack((np.zeros_like(j[0]), j[0]+1, k[0]+1), axis=-1)
        loops = np.concatenate((loops+1, fan.ravel()))
        starts = np.r_[starts, faces.size+3*j[0]].astype(np.int32)
    mesh.clear_geometry()
    mesh.vertices.add(points.size//3)
    mesh.vertices.foreach_set('co', points.ravel())
    mesh.loops.add(loops.size)
    mesh.loops.foreach_set('vertex_index', loops)
    mesh.polygons.add(len(starts))
    mesh.polygons.foreach_set('loop_start', starts)
    mesh.update(calc_edges=True)
    if RADIANCE not in mesh.attributes:
        mesh.attributes.new(RADIANCE, 'FLOAT_VECTOR', 'POINT')
    return radii, split(rgb)


def _corona(mesh):
    rr, aa, rgb = _read(mesh)
    # Read the actual angular sampling from the first annulus.
    na = np.count_nonzero(np.abs(rr-rr[0]) < 1.e-6)
    r, a = rr[::na, None], aa[None, :na]
    rgb = rgb.reshape(-1, na, 3)
    r, rgb = _sample_radii(mesh, r, a, rgb)
    h = np.maximum(r - 1, 0)
    t = np.radians(a - base.NORTH)
    dx, dy = base.MOON
    # Signed height above the Moon in the frame of the Sun.
    d = np.hypot(r*np.cos(t)-dx, r*np.sin(t)-dy) - shared.MOON_RATIO
    # The original radial law and solar structure carry the picture.
    light = _feathers(a, h) * (.48 + .87*np.exp(-14*np.maximum(d, 0)))
    light *= _polar(a, h)*_polar_brushes(a, h)
    holes, wall = _polar_edges(a, h)
    light *= holes
    light *= _streamer_heads(a, h) * _ribbons(a, h)
    light *= _threads(a, h)
    light *= _filaments(a, h)*_helmets(a, h)
    light *= _wisps(a, h)*_arcades(r, a)
    light *= _folds(a, h)*_depth(a, h)
    light *= _channels(a, h)
    light *= _fan(a, h)
    # Smaller channels in the polar holes as the open field spreads.
    light *= 1-.53*_brush(a, 73-9*np.tanh(2*h), 3.1)*np.exp(-((h-.22)/.29)**2)
    light *= 1-.78*_brush(a, 96+11*np.tanh(1.4*h), 4.4)*np.exp(-((h-.22)/.38)**2)
    light *= 1-.66*_brush(a, -86+3*np.tanh(2.5*h), 4.4)*np.exp(-((h-.14)/.25)**2)
    light *= _footpoints(a, h)
    light *= 1 - .29*_brush(a, -4, 55)
    light *= 1 - .49*_brush(a, 7+6*h, 3.6)*np.exp(-((h-.35)/.30)**2)
    # Quieter tips than an exposure with a radial neutral density filter.
    light *= .81+.19*np.exp(-(h/.90)**3)
    light *= 1 - .12*_brush(a, 191, 43)

    # Slight blue-green cast in the fainter scattered light.
    rgb *= 1 + (1-np.exp(-h*4))[..., None]*[-.105, .012, .102]
    # Scattered photospheric continuum. Warm spill in the denser inner
    # sheets is surrounded by the cooler, much fainter outer envelope.
    inner = np.exp(-(h/.39)**2)*(.67+.33*np.cos(np.radians(a))**2)
    rgb *= 1+inner[..., None]*[.29, .018, -.217]
    rgb *= light[..., None]
    # Integrate the shorter path through the foreground separately.
    west = 3.6*_west_column(a, h)*r**-4.8
    rgb += west[..., None]*[1.03, 1., .96]
    rgb += (1.98*wall*r**-5.2)[..., None]*[.92, 1., 1.12]
    # At low heights a short path through the unresolved foreground
    # gives a rapid rise into white. Keep the polar holes translucent.
    unresolved = (2.9 + 3.4*np.cos(np.radians(a+5))**2)*r**-18.7
    # Correlate the short path with the density along the same radial
    # spoke. The lunar offset exposes the steepest part on only one side.
    unresolved *= (.23 + 1.13*light/(.51+light))*holes
    rgb += unresolved[..., None]*[1.2, 1., .85]
    # Keep headroom in the bright banks with the chosen stock. A few
    # roots still go to white, without washing out the adjacent valleys.
    bright = rgb[..., 1]
    rgb *= (1 - .44*bright/(bright+4.5))[..., None]
    glow, diffuse, limb = _scattered(r, a, d, rgb[..., 1])
    scattered = GLARE_GAIN*glow[..., None]*[1.09, .99, .88]
    rgb += diffuse[..., None]*[.91, 1.02, 1.26]
    # A fraction of the smooth continuum comes from a much longer path
    # through dust. It extends past the narrow rays and is less flattened.
    # No illumination of the aircraft or change to the sky shader.
    dust = .171*r**-3.42*(.89+.11*np.cos(np.radians(2*a-4)))
    dust *= np.exp(-(h/2.42)**3)*np.clip((r[-1]-r)/2, 0, 1)
    rgb += dust[..., None]*[.91, .99, 1.08]
    # Match the point spread on both sides of the occultation.
    # On the exposed side approximate the edge spread of the lens over
    # its first pixel. Use solar units so the effect follows both lenses.
    transmission = .5+.5*np.tanh(d/.004)
    rgb *= transmission[..., None]
    scattered *= transmission[..., None]
    _light(mesh, rgb, scattered)
    return limb


def _moon(mesh, rim):
    r, a, rgb = _read(mesh)
    # Each spoke ends on one triangle at the central vertex. Keep its
    # coordinates and the shared veil values at all the original samples.
    n = 4*len(mesh.polygons) - len(mesh.loops)
    angles = a[1:n+1]
    radii, field = _sample_radii(mesh, r[1:].reshape(-1,n), angles,
                                 rgb[1:].reshape(-1,n,3), disk=True)
    rgb = np.vstack((rgb[:1], field.reshape(-1,3)))
    a = np.r_[a[0], np.tile(angles,len(radii))]
    r = np.r_[r[0], radii.ravel()]
    dx, dy = base.MOON
    t = np.radians(a)
    # Put scatter on the same position angle about the Sun, allowing for
    # the off-axis occultation. Hold the original relief and black centre.
    theta = np.degrees(np.arctan2(r*np.sin(t)+dy, r*np.cos(t)+dx)) + base.NORTH

    def sample(profile):
        angles = np.arange(len(profile))*360/len(profile)
        return np.interp(theta, angles, profile, period=360)
    core, wide, glare = map(sample, rim)

    # Normalize by the actual irregular radius so the soft light follows
    # the edge, including the mountain relief, without creating bright specks.
    inside = 1 - radii/radii[-1:]
    u = shared.MOON_RATIO*np.r_[1., inside.ravel()]
    offset = dx*np.cos(t) + dy*np.sin(t)
    # Narrow the mid-tone part of the shared veil without cutting into
    # the relief. Fade the correction before reaching the dark centre.
    rgb *= (1 - .48*(1-np.exp(-u/.004))*np.exp(-u/.049))[:, None]
    # The core spans a couple of pixels in S2. The two soft wings
    # are successively fainter and less directional. Both die to black.
    thin = np.maximum(-offset/np.hypot(dx, dy), 0)**4
    edge = .228*core**1.46*np.exp(-(u/.0042)**1.55)
    skirt = wide*(.013*np.exp(-u/.0165) + .0015*np.exp(-u/.061))
    rgb += edge[:, None]*[.91, .99, 1.13]
    rgb += (skirt*(1+.38*thin))[:, None]*[.82, .96, 1.24]
    # The thinnest side is near the pole, away from the two long
    # streamers. Short-range scatter there carries the warmer core.
    near = (.14*edge + .061*core*np.exp(-u/.0135))*thin**2
    rgb += near[:, None]*[1.24, .98, .76]
    spill = glare*(.040*np.exp(-u/.006) + .0065*np.exp(-u/.036))
    _light(mesh, rgb, (spill*LIMB_GAIN)[:, None]*[1.07, .98, .99])


def build():
    """Keep the shared lens constraint, solar coordinates and dormant contact."""
    root = base.make_eclipse()
    layers = {o.name: o.data for o in root.children}
    rim = _corona(layers[PREFIX+'.corona'])
    _moon(layers[PREFIX+'.moon'], rim)
