"""BANK | Broken cirriform shelf viewed along its edge from 001.

Coordinates refer to BASE_AIR at C323. U increases toward the north (screen
left). V is height before curvature. All cross sections and lighting are
generated on the build host. The farm sees meshes and packed maps.

For a layout change, start at RIDGES, OUTFLOW and FALLSTREAKS below.
The two ends of the same ledge are separated by the flight corridor.
NORTH crosses the tail in S1. SOUTH sheds the veil beyond the S2 wing.
S3 catches the cold toe of the long fall across the upper left. No
sky change, volume domain, external data or render-time script.
"""
import math
from math import sin, cos, radians
import numpy as np
import bpy
import base

SEED = 376303
ANVIL_SEED, FALL_SEED, THREAD_SEED, PASS_SEED = 11, 21, 31, 38
OUTBOARD_FALL = FALL_SEED + 2
HEADS, ANVILS, FALLS, THREADS = 5, 4, 6, 2
WIND_SECONDS = 20.
WIND_KEYS = (-48, 560)

# The datum at C323 is sea level plus the height of the inversion.
LOW, HIGH = base.AIR_BOX['BANK']
TOP = base.SEA_Z + base.ICE_TOP
# Per ridge, from near to far. Depth samples, optical shells and lateral
# samples per radian. WIDTH is the half depth in units of half height.
VOLUME_STEPS = (49, 46, 42, 40, 38)
SLABS = (3, 3, 2, 2, 1)
RAYS = (1850, 1620, 1410, 1430, 980)
WIDTH = 1.26
# Size texture fields relative to this northing, close to the S1–S2 cut.
VIEW_Y = 3300.
DETAIL_DISTANCE = 4600.
CONTRAST_DISTANCE, OPACITY_DISTANCE = 21300., 57300.

# Optical constants in linear light. Shared gain kept on each material.
SKYLIGHT = (.024, .051, .114)
DIRECT = (.552, .565, .585)
AIRLIGHT = (.268, .345, .46)
GAIN = .922

# Inner groups belong to one formation with a large bite out of it to ESE.
# x y z, half length/height, bearing of the long edge, pitch, optical depth
# and nuclei (normalised horizontal, vertical, long radius, short radius).
NORTH = (4270, 3410, -325, 2120, 416, 8, -.027, 3.7,
        ((-.56, .24, .4, .168), (-.30, .145, .258, .33), (.04, .03, .212, .52),
         (.23, .03, .273, .446), (.57, -.08, .4, .36)))
SOUTH = (4640, -4070, -679, 2540, 660, 46, .101, 3.24,
        ((-.63, -.031, .315, .249), (-.32, .094, .28, .36), (.02, .007, .251, .598),
         (.316, .03, .35, .475), (.66, .152, .26, .229)))
RETURN = (11950, 430, -591, 5100, 655, 17, -.049, 3.76,
        ((-.61, .087, .218, .225), (-.38, .18, .283, .21), (-.124, .10, .304, .595),
         (.086, -.106, .256, .353), (.5, .13, .33, .52), (.63, .11, .34, .33)))
BIGHT = (11620, -11980, -643, 5980, 775, 42, -.019, 3.17,
        ((-.52, -.08, .45, .3), (-.27, -.01, .33, .57), (.12, .13, .28, .386),
         (.28, .047, .21, .395), (.633, .08, .337, .252)))
DISTANT = (30850, -9370, -1335, 9680, 572, 26, -.031, 2.32,
        ((-.66, -.02, .275, .267), (-.47, .098, .186, .42), (.163, .19, .312, .44),
         (.51, .03, .23, .52), (.68, -.04, .27, .31)))
RIDGES = (NORTH, SOUTH, RETURN, BIGHT, DISTANT)
# Pulled away at the top of the inversion. Last two largely lost in air.
OUTFLOW = ((4930, 2950, -206, 1910, 171, 16, .032, .963),
           (6035, -3680, -355, 3490, 243, 42, .03, 1.34),
           (30700, -33750, -924, 12250, 700, 34, .04, 2.92),
           (45900, -12110, -1610, 13060, 697, 7, -.006, 2.08))
# (x,y,z at the spill, width/2, descent, bearing, lateral shear, tau)
FALLSTREAKS = ((4010, 4140, -368, 1030, 842, 13, -680, .266),
               (4385, 3150, -392, 789, 454, 13, -475, .20),
               (4540, -3760, -542, 1670, 926, 46, -767, .33),
               (11650, 520, -453, 2490, 876, 14, -565, .269),
               (12010, -11900, -685, 2690, 1100, 37, -1400, .35),
               (3700, 2700, -476, 1080, 2800, 11, -4950, .145))
FIBRES = ((4760, 2690, -72, 1570, 100, 12, -.038, .77),
          (9030, -8650, -208, 2900, 151, 33, -.021, .79))
GAUZE = (9230, -2490, -417, 2750, 191, 28, .012, .187)


def smooth(a):
    b = np.clip(a, 0., 1.)
    return b*b*(3. - 2.*b)


def random_field(rng, u, v):
    """Cubic value field sampled at distorted metric coordinates."""
    iu = np.floor(u).astype('i')
    iv = np.floor(v).astype('i')
    a, b = smooth(u - iu.astype('f')), smooth(v - iv.astype('f'))
    iu -= iu.min()
    iv -= iv.min()
    table = rng.standard_normal((iv.max() + 2, iu.max() + 2), dtype='f')
    return (((1. - a)*table[iv, iu] + a*table[iv, iu + 1])*(1. - b) +
            ((1. - a)*table[iv + 1, iu] + a*table[iv + 1, iu + 1])*b)


def fractal(rng, u, v, n=5, g=.54):
    f = random_field(rng, u, v)
    for j in range(1, n):
        u, v = 1.91*u + .73*v, 1.91*v - .73*u
        f += g**j*random_field(rng, u, v)
    return f


def blur(a, px):
    """Box integral, repeated for a softer penumbra."""
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (px + 1, px)
        s = np.cumsum(np.pad(a, pad, 'edge'), axis=axis, dtype=np.float64)
        width = 2*px + 1
        if axis == 0:
            summed = s[width:] - s[:-width]
        else:
            summed = s[:, width:] - s[:, :-width]
        a = (summed/width).astype('f')
    return a


def fall_threads(rng, spec, u, v, torn):
    """Crystals peel away from a few small generating cells on the lip.

    Follow parcels through successive changes of wind as they descend.
    The parent mesh already shears south, so only *differential* speeds
    go here. The finest threads stop first and leave holes in the curtain.
    """
    length, half = spec[3:5]
    t = .5*(1. - v)
    h = 2.*half
    x = u*length
    # Several speeds in one column. First bend steepens the shafts,
    # the next draws out their ends almost laterally.
    meander = fractal(rng, 2.9*x/h, t*5.4, 4, .57)
    eddy = fractal(rng, x/h*12. + .44*meander, 11.*t, 4, .56)
    offset = (meander*(.006 + .013*t) + .004*eddy)*h
    cloud = np.zeros_like(eddy)
    # Source across the veil, initial spread, density, end, veer, count.
    sources = ((-.56, .024, .30, .51, .086, 5),
               (-.33, .040, .57, .62, .125, 6),
               (-.144,.012, .22, .36, .113, 4),
               (-.042,.019, .76, .85, .114, 7),
               (.109, .034, .94, .96,-.097, 12),
               (.287, .016, .49, .567,-.054, 7),
               (.376, .044, .73, .66,-.222, 10),
               (.583, .026, .51, .49,-.203, 5))
    for root, spread, amount, limit, veer, count in sources:
        # The bunches split, turn and hook off with a little overshoot.
        curve = rng.uniform(.111, .535)
        low = rng.uniform(.32, .52)
        turn = smooth((t - low)/.57)
        az = .5*rng.uniform(-.118,.146)
        centre = root*length + h*(veer*t + curve*t*(1.-t) - .135*t*turn +
                                   az*np.sin(4.2*t))
        # As the more persistent streaks drop through the shear layer,
        # let the first few bend back towards the shelf.
        hook = smooth((t - low)/.34)*t*t
        centre += h*hook*(.22*np.sin(14.9*root) + .074)
        for j in range(count):
            du = rng.normal(0, spread)*length
            start = rng.uniform(.01,.216)
            end = min(.999, limit*rng.uniform(.66, 1.07))
            width = rng.uniform(.005, .016)*h
            shift = du*(.8 + .8*t) + h*rng.uniform(-.075,.075)*t**2
            fall = centre + shift + .014*h*np.sin(t*rng.uniform(4.5,8.2)+rng.uniform(0,6.28))
            plume = (x - fall + offset)/(width*(.64 + 1.03*t))
            section = np.exp(-plume**2)*(.35 + .24*rng.random())*amount
            fade = smooth((t - start)/.14)*smooth((end - t)/(.16+.15*end))
            cloud += fade*section
    # Loose ice frays at several scales, with darker gaps between curls.
    spray = fractal(rng, x/h*39. + .82*meander, t*22. + .61*eddy, 4, .65)
    stream = 1. - np.exp(-cloud*(.89 + .31*smooth(eddy)))
    stream *= (.6 + .55*smooth(.46 + .35*torn + .23*eddy + .12*spray))
    return np.maximum(0., stream*(.94 + .16*spray + .11*eddy))


def veil(rng, m, u, v, outboard):
    """Ice crystals slip out into dry air. Wind shear rotates along a fall
    streak. Uneven cells supply ice and the small filaments fan apart."""
    length, h = m[3:5]
    t = (1. - v)*.5
    along = u*length/h
    humidity = fractal(rng, along*.88, v*.84, 4, .55)
    eddies = fractal(rng, along*1.7 + .11*humidity, v*1.33, 5, .6)
    path = (along + .16*t**2*humidity + .095*t*eddies
            + .139*np.sin(v*2.2 + along*1.73 + .17*eddies))
    # Outboard veil. The wind backs below the ice, widening the
    # groups of filaments as they fall into the dry layer.
    if outboard:
        path += (.521*u - .36)*np.sin(3.2*t) + .077*eddies + .084*humidity + .041*humidity*eddies
    flocks = np.zeros_like(path)
    for i in range(5):
        origin, spread = rng.uniform(-.64, .64), rng.uniform(.065, .23)
        slope = rng.uniform(-.6, .6)
        stop = rng.uniform(.5, .97)
        strand = (path*h/length - origin + .1*slope*t)/(spread*(.85 + t))
        flocks += np.exp(-strand**2)*smooth((stop + .053*eddies - t)/.335)
    thin = fractal(rng, path*17., v*1.92, 4, .62)
    fine = fractal(rng, path*38. + .32*humidity, v*3.44, 4, .64)
    mid = fractal(rng, path*4.73, v*.92, 4, .55)
    mass = smooth((.94 - abs(u + .076*humidity))/.61)*smooth((t - .005)/.23)
    mass *= smooth((1. - t)/.26)*smooth(.09 + .69*flocks + .16*humidity)
    mass *= smooth(.48 + .17*mid + .12*thin + .09*fine + .073*humidity)
    if h > 950.:
        # The deepest fall has had time to diffuse. Its root still catches
        # the light. It becomes weak, cirriform gauze at the wing bearing.
        fray = fractal(rng, along*5. + eddies, v*13. + .5*humidity, 4, .62)
        age = smooth((t - .34)*2.87)
        radius = max(3, round(mass.shape[0]*.028))
        dispersed = blur(blur(mass, radius), radius)
        mass += .83*age*(dispersed - mass)
        mass *= (.53 + .86*age)*(.89 + .205*fray)

    if outboard:
        fray = fractal(rng, along*2.9 + eddies*.63, v*6.94 + .345*humidity, 5, .659)
        mass *= (.85 + .186*fray)*(.67 + .646*smooth(.565*mid + .37*humidity + .185))
        mass *= smooth((.864 - t + .085*humidity + .07*eddies)*3.3)
        crystal = fall_threads(rng, m, u, v, fray)
        mass = .635*mass + 1.44*crystal
        mid += .56*crystal
    return mass*(.87 - .53*t), .56*mid + .33*eddies + .11*thin


def streaming(rng, spec, kind, u, v):
    """The crowns advect into wind-flattened ice. Split at the far end and
    feather out along a common, gently changing direction."""
    half, h = spec[3:5]
    scale = half/h
    s = u*scale
    air = fractal(rng, s*.137, v*.53, 4, .54)
    ripple = fractal(rng, s*.45 + .12*air, v*1.35, 5, .6)
    path = v + .21*air + .12*ripple
    dry = fractal(rng, s*.283, path*2.64, 5, .56)
    veins = fractal(rng, s*.82 + .41*air, path*8.1 + .47*dry, 5, .61)
    bent = path + .036*veins
    if kind == 'thread':
        amp = np.exp(-((bent + .09)/.21)**2) + .64*np.exp(-((bent - .26 - .18*u)/.097)**2)
        m = amp*smooth((.96 - abs(u))/.59)*smooth(.56 + .32*dry + .2*veins)
        if spec is FIBRES[0]:
            m *= .34 + .47*smooth(.25 + .35*ripple + .21*air - .87*u)
    else:
        # Thinner and more stringy towards the southern tip
        width = (.37 + .11*u + .11*air + .084*ripple)
        amp = smooth((.23 + width - abs(bent))/(.32 + width*.44))
        m = amp*smooth(.44 + .26*dry + .157*veins + .126*ripple + .21*u)
        m *= smooth((1. - abs(u))/.47)
    # Erosion between wind-parallel filaments. The falling side shears
    # and mixes more vigorously than the top of the outflow.
    curl = fractal(rng, 1.91*s + .61*air, bent*4.3 + .27*ripple, 5, .66)
    comb = fractal(rng, s*2.76 + .26*curl, bent*16.73 + .88*curl, 4, .57)
    fray = fractal(rng, 5.19*s + dry, bent*8.55 + .86*curl, 4, .64)
    mix = smooth(.44 - .58*bent + .12*dry)
    moist = .28*comb + .18*fray + .27*curl + .125*veins
    m *= (.78 + mix*.16 + moist*(.31 + mix*.27))*smooth(1.05 + .73*moist + .16*dry - .2*mix)
    return m, .38*ripple + .24*dry + .24*veins + .61*moist


# Wind has pulled a few pieces off the long ledges. Group them along
# receding spurs of the same formation. The break to ESE between them
# is the long opening on the dust. Horizontal range, azimuth from a point
# in air space 1.6 km N, height before sag, half length and half height,
# skew, grade, peak optical depth, number of surviving peaks.
REMNANTS = (
    (34200,  92.6, -1940, 5630, 398, -12,  .021, 1.37, 6),
    (23600,  97.3, -1440, 3240, 424,  19, -.043, 1.68, 4),
    (47100, 102.6, -2520, 6020, 466,   6, -.015, 1.14, 3),
    (38000, 119.7, -2270, 3210, 525, -11,  .044,  .94, 3),
    (26900, 124.8, -1650, 4010, 372,  14, .036, 1.43, 5),
    (16740, 132.4, -1220, 2190, 374, -16,  .074, 1.27, 3),
    (43600, 138.1, -2880, 7790, 430,   0,  .017, 1.90, 5),
    (29600, 146.5, -2110, 5580, 509,  17, -.015, 2.07, 5),
    (14990, 154.3, -1180, 1180, 342,  -9,  .052, 1.02, 3),
    (18100, 141.9, -1570, 3470, 295, 20, -.035, 1.01, 4),
    (32150, 145.3, -2840, 3160, 302,  2,  .019, 1.11, 3),
)


def remnant_field(rng, spec, u, v):
    """Scattered cores near the limit of visibility. At these distances
    the convolutions within a single curl are unresolved. Pay for relief
    along the silhouette instead, with hooks and hollows below a thin,
    common ice cap. Sizes are relative to each spur's half-height.
    """
    aspect = spec[3]/spec[4]
    n = spec[8]
    s = u*aspect
    swell = fractal(rng, s*.36, v*.78, 4)
    curl = fractal(rng, .97*s + .13*swell, v*2.4 + .29*swell, 5, .64)
    broken = fractal(rng, s*4.1 - .55*curl, v*8.3 + .68*swell, 4, .62)
    y = v + .088*swell + .056*curl + .045*broken
    x = u + (.13*curl + .52*y + .22*swell)/aspect
    air = fractal(rng, .66*s + .17*curl, y*7., 4, .61)
    # Knots and trailing plumes. One of the knots has a torn, higher
    # crown with more moisture left. The next has split into filaments.
    xs = np.sort(rng.uniform(-.84, .84, n))
    wet = int(rng.integers(n))
    ice = np.zeros_like(y)
    lip = np.zeros_like(y)
    for i, x0 in enumerate(xs):
        radius = rng.uniform(.45, 1.15)/n
        height = rng.uniform(.115, .39) if i != wet else rng.uniform(.41, .55)
        thick = rng.uniform(.55, 1.18)
        dz = rng.uniform(-.18, .25)
        tilt = rng.uniform(-.17, .17)
        p = (x-x0)/radius
        q = (y-dz-p*tilt)/height
        edge = 1. - p*p - q*q + .29*curl + .16*broken
        ice += thick*smooth((edge + .34)/1.25)
        fibre = .2 + .6*rng.random()
        top = (y - dz - height*.56 - .069*air)/(.049 + .26*height)
        lip += fibre*np.exp(-(p*.56 + .44)**2 - top**2)
    core = (ice*(.95 + .22*curl + .13*broken) + .56*lip*smooth(.52 + .33*air))
    core *= smooth((1. - abs(u))/.23)
    return core, .32*swell + .44*curl + .32*broken + .39*air


def remnants(coll):
    for i, (r, az, z, a, h, skew, grade, tau, knots) in enumerate(REMNANTS):
        theta = radians(az)
        spec = (r*sin(theta), 1600. + r*cos(theta), z, a, h, az - 90. + skew, grade, tau, knots)
        shell(coll, 'Slip_%02d'%(i + 1), spec, 'slip', 61 + i)


# The wind pulls loose high crystals ahead of the thick southern tip.
# The last three groups are the cold, diffuse toe of the very deep virga
# descending across S3. They pass off to the left as the probe clears.
FRAYS = (
    (3340, -4770, -844, 1270, 166, 38,  .163, .812),
    (3240, -4960, -965, 920, 120, 34, .022, .357),
    (4440, -3080, -674, 957, 137, 37, .073, .46),
    (5720, -2570, -466, 940, 92, 51, -.042, .57),
    (11300,-920, -901, 1970, 222, 26, .055, .49),
    (10440, 1930, -767, 1440, 190, 14, -.057, .66),
    (12860, -12420, -950, 2200, 201, 44, .072, .65),
    (3140, 332, -2630, 688, 161, 11, .419, .402),
    (3380, 202, -2920, 540, 121, 14, .23, .215),
    (3450, -920, -3193, 409, 98, 18, .294, .318),
)
FRAY_SEED = 83


def fray_field(rng, spec, u, v):
    """Cirrus uncinus breaking away. A short dense head, brush of strands
    turned by wind shear, larger curl and mixing at the trailing end.
    """
    s = u*spec[3]/spec[4]
    body = fractal(rng, s*.32, v*.91, 4, .56)
    roll = fractal(rng, s*.64 + .13*body, 2.2*v + .17*body, 5, .52)
    mix = fractal(rng, s*1.91 + .29*roll, 4.46*v + .21*body, 5, .64)
    # Comb the centre, except in vortices. Keep the filaments together
    # by changing the elevation of the entire flow before subdividing.
    y = v + .161*body + .075*roll + .048*mix + .26*u*u
    x = u + .048*roll + .026*mix
    fan = fractal(rng, .82*s + .32*mix, y*14. + .41*roll, 4, .62)
    fray = fractal(rng, s*3.62 - .35*mix, 11.*y + .59*roll, 5, .62)
    ice = np.zeros_like(y)
    plume = np.zeros_like(y)
    scale = rng.uniform(.24,.32)
    for i in range(4):
        start = rng.uniform(-.54, .63)
        extent = rng.uniform(.41,.79)
        base_y = rng.uniform(-.26,.37)
        rise = rng.uniform(.16,.39)
        trail = (start - x)/extent
        dh = y - base_y + rise*trail*trail
        width = scale*rng.uniform(.42,1.21)
        knot = np.exp(-((trail/.41)**2+(dh/width)**2))
        ice += knot*rng.uniform(.30, 1.06)
        # Side striations get narrower towards the leading edge.
        for j in range(3):
            delta = rng.uniform(-.96, .96)
            line = dh + width*delta*(.39 + .76*trail) + .022*fan
            strand = np.exp(-(line/rng.uniform(.045,.135))**2)
            plume += strand*smooth(.91 - trail)*smooth(.89 + 1.84*trail)
    dry = smooth(.61 + .249*roll + .29*fan + .21*mix + .17*fray)
    mass = (.64*ice + .46*plume)*(.65 + .27*fray + .235*fan + .19*mix)
    mass *= (.38 + .86*dry)*smooth((.94 - abs(u))/.43)
    return np.maximum(0.,mass), .34*mix + .44*fray + .46*fan


def frays(coll):
    for i, spec in enumerate(FRAYS):
        shell(coll,'Fray_%02d'%(i+1), spec, 'fray', FRAY_SEED+i)


def field(seed, spec, kind, res):
    """Bake a translucent field for the fine ice outside the dense crowns."""
    rng = np.random.default_rng(SEED + seed)
    nu, nv = res
    u = np.linspace(-1, 1, nu, dtype='f')[None, :]
    v = np.linspace(-1, 1, nv, dtype='f')[:, None]
    if kind == 'fall':
        mass, ripple = veil(rng, spec, u, v, seed == OUTBOARD_FALL)
    elif kind == 'slip':
        mass, ripple = remnant_field(rng, spec, u, v)
    elif kind == 'fray':
        mass, ripple = fray_field(rng, spec, u, v)
    else:
        mass, ripple = streaming(rng, spec, kind, u, v)
        if spec is OUTFLOW[1]:
            # A dry intrusion splits this anvil just over the opening
            # onto the dust. A few streaks overshoot the gap downwind.
            mass *= .32 + .68*smooth((.72 - u)*1.83 + .22*ripple)
            gap = u - .545 - .068*v + .028*ripple
            gap += .039*np.sin(u*14.18 + v*3.87 + .74*ripple)
            breach = smooth((.132 - abs(gap))/.093)
            mass *= 1. - .967*breach
            mass *= .51 + .49*smooth(.33 + .61*ripple + .2*v + 1.43*(.36-u))
        elif spec is OUTFLOW[3]:
            mass *= .27 + .73*smooth(.74 + .43*ripple + .32*v + 2.23*(u + .63))
    ends = smooth((1. - abs(u))/.14)*smooth((1. - abs(v))/.17)
    density = np.maximum(mass*ends, 0.)
    shade = blur(density, max(2, nv//35))
    sun = base.SUN_VECTOR
    slant = (sun.x*sin(radians(spec[5])) + sun.y*cos(radians(spec[5])))/sun.z
    sh = shade.copy()
    for i in range(1, 9):
        k = max(1, round(i*nv*.033))
        shift = round(k*slant*nu*spec[4]/(nv*spec[3]))
        sh[:-k] += np.roll(shade[k:], -shift, axis=1)
    facing = np.exp(-.31*sh)
    if kind == 'fall':
        light = .413 + .127*v + .07*ripple
        if seed == OUTBOARD_FALL:
            light += .091 - .25*smooth((v - .12)*1.95)
    elif kind == 'fray':
        light = .201 + .346*facing + .218*v + .129*ripple
        if spec[2] < -2000:
            light *= .858
    elif kind == 'slip':
        # Backlit terraces. The shearing flow breaks the rim
        # into ice needles. The last light only grazes their upper side.
        light = .063 + .545*facing + .292*v + .106*ripple
    elif kind == 'thread':
        light = .908 + .057*ripple + .059*v
    elif kind == 'gauze':
        light = .75 + .06*ripple + .107*v
        rgba_dry = smooth(.41 + .71*ripple - .32*v)
        density *= .35 + .65*rgba_dry
    else:
        light = .496 + .342*facing + .137*v + .108*ripple
    rgba = np.ones((nv, nu, 4), dtype='f')
    rgba[:, :, 0] = 1. - np.exp(-density*spec[7])
    rgba[:, :, 1] = np.clip(light, 0., 1.)
    rgba[:, :, 2] = shade
    return rgba

# --- Optical model for the head of each bank ---------------------------------
# Use the full vertical profile here since the aircraft is skimming the cloud.
# Field coordinates are in units of half height. t points away from the plane,
# u runs along the rim and v is up. Stagger depths so the ice overhangs itself.


def resize(a, shape):
    """Trilinear interpolation up to the requested shape, one axis per pass."""
    for axis, n in enumerate(shape):
        old = a.shape[axis]
        if old == n:
            continue
        centered = np.linspace(.0, old - 1, n, dtype='f')
        j = np.minimum(centered.astype('i'), old - 2)
        f = (centered - j).astype('f').reshape(tuple(n if i == axis else 1 for i in range(len(shape))))
        lo = np.take(a, j, axis=axis)
        hi = np.take(a, j + 1, axis=axis)
        a = lo + f*(hi - lo)
    return a


def loft(rng, shape, aspect, freq=.94, steps=4, rough=.56):
    """Anisotropic turbulence in the body. Frequencies in inverse heights."""
    freq = np.array((1., 1.13, 1./aspect[1]))*freq
    dims = np.array([2.*WIDTH, 2., 2.*aspect[0]])
    a = None
    for n in range(steps):
        s = tuple(np.minimum(np.ceil(dims*freq).astype(int) + 1, shape))
        r = rng.standard_normal(s, dtype='f')
        if a is not None:
            a = resize(a, s) + r*(rough**n)
        else:
            a = r
        freq *= 2.13
    return resize(a, shape)


def wind_rolls(phi, rng, x, y, t, sheet, roll, mix):
    """The front of a head sheds smaller folds downwind. Use convolved
    rolls for this intermediate scale (20 to 150 m), i.e. between
    the modelled generating cells and the ragged evaporation boundary.
    Light is computed *after* the folds are rolled out of the skin.
    """
    shift = fractal(rng, x*1.61 - .82*y, sheet*3.51 + .16*roll, 4, .54)
    fold = y + .048*shift - .033*roll + .027*mix
    # Draw long creases in a few places only. Turbulent eddies break
    # their coherence as ice disperses below the crest.
    gust = smooth(.52 + .31*roll - .25*shift + .35*y)
    up = x + .082*mix + .73*fold
    sky = np.abs(fractal(rng, up*1.91, fold*8.98 + .33*mix, 4, .52))
    over = np.abs(fractal(rng, up*3.96, fold*14.8 + .39*sky, 4, .57))
    seam = np.exp(-((sky - .036)/.274)**2)
    back = np.exp(-((over - .15)/.42)**2)
    ridge = (.14 - .64*seam + .095*(1.-sky) + .075*mix)
    torn = (.084 - .33*back - .11*(sky - .74) + .095*shift)
    # Tilt the last curls so their sun-facing lip overhangs a hollow.
    depth = smooth(.81 + t*1.74)
    phi += (gust*ridge)[None]*(.67 - .41*depth)
    phi += ((.35 + .17*gust)*torn)[None]*depth


def shear_erosion(phi, spec, seed, u, v, t, eddy, disp):
    """Resolve the edges flowing off the thicker cores. A sheet of drier
    air cuts shallow shelves across the bank. Narrow rolls under it entrain
    the loose ice. The upwind faces stay scalloped. Coordinates are in
    local half heights and are independent of the sightline.
    """
    rng = np.random.default_rng(SEED + seed*971)
    # Lean the sheet at the wind discontinuity. Flow across the lip can
    # reverse locally at an eddy. Vary the length of the ripples with it.
    sheet = v + .025*disp + .022*eddy + .088*np.sin(.97*u + seed + .78*v)
    roll = fractal(rng, 1.76*u - .18*eddy, 5.3*sheet, 5, .54)
    rough = smooth(.47 - .66*v + .31*disp)
    sheet += (.021 + .014*rough)*roll
    small = fractal(rng, 5.19*u + .26*roll, 13.6*sheet, 4, .61)
    tuft = fractal(rng, 13.8*u + .76*roll, 23.4*v + .47*small, 3, .61)
    curl = .065*roll + .058*small + .044*tuft
    # A few knots rounded on top, soft and strung out underneath.
    lee = smooth(.67 - .91*v + .16*eddy)
    crest = np.abs(fractal(rng, u*2.81 + .56*sheet, sheet*5.4 - .21*small, 4, .57))
    plume = (.78 + .36*rough)*curl + (.66 - crest)*.102*(1. - lee)
    if spec is SOUTH:
        # Break the oval tail into two lips at different depths. The
        # upper one reaches farther out, with ragged air just underneath.
        across = u + 2.23 + .29*v
        path = sheet - .104*across + .066 + .018*small
        tongue = np.exp(-((across + .43)/.87)**2 - ((path - .132)/.12)**2)
        notch = np.exp(-((across + .32)/.73)**2 - (path/.080)**2)
        plume += .32*tongue - .79*notch
        tail = smooth((-u - 1.36)*1.73)
        step = sheet + .196 + .067*across + .026*tuft
        plunge = .54*smooth(-step*9.) + .29*np.exp(-((step-.021)/.089)**2)
        plume += tail*(.14*small - .82*plunge)
        cloudbase = sheet - .121*across + .063
        plume -= .38*tail*np.exp(-((cloudbase+.017*tuft)/.056)**2)
        # Hollow out the front only, revealing the shadowed layer within.
        split = .148*np.sin(across*1.62) + sheet + .038*small
        groove = np.exp(-(split/.125)**2 - (across/1.27)**2)
        phi -= .905*groove[None]*smooth(.76 - 1.85*t)
        # Slanted gaps through two of the high, backlit shoulders.
        for x, y, length, depth, slope in ((-.28,.34,.50,.089,.22),
                                          (1.36,.28,.66,.081,-.15)):
            p = (u - x) + .035*eddy
            z = sheet - y - slope*p + .014*tuft
            slit = np.exp(-(p/length)**2 - (z/depth)**2)
            phi -= (.57*slit)[None] * smooth(.93 + 1.4*t)
        # Tear the long, shadowed ledge where the largest fall begins.
        lip = sheet + .233 - .105*np.sin(u*2.7) + .019*small
        plume -= .41*np.exp(-(lip/.071)**2 - ((u-.23)/.92)**2)
    if spec is NORTH:
        # Pluck the exposed lip of the closest ledge into streamers,
        # leaving two little holes with sky showing between them.
        line = sheet + .097*np.sin(1.93*u) + .024*small
        tufted = np.exp(-((u+1.73)/1.16)**2)
        plume += .174*tufted*(.74*roll + .72*small + .22*tuft)
        veil = line - .106 + .037*np.sin(u*5.1) + .03*roll
        plume -= .455*tufted*np.exp(-(veil/.071)**2)
        plume -= .44*tufted*np.exp(-((veil-.164)/.048)**2)*smooth(.33 + .48*eddy)
    if spec is BIGHT or spec is RETURN:
        # Interrupt the unbroken blue-grey hem of the middle distance.
        bay = sheet + .22 + .051*np.sin(3.4*u) + .022*small
        gaps = smooth(.39 + .44*roll - .07*disp)
        plume -= .58*gaps*smooth(-bay*9.)
        dry = smooth(.55 + .5*disp - .12*small)
        plume -= .38*dry*np.exp(-((sheet + .14 + .014*tuft)/.045)**2)
        plume += .16*np.exp(-((sheet - .041 + .016*tuft)/.091)**2)
        plume -= .29*np.exp(-((bay - .093)/.067)**2)*smooth(.53 + .27*disp)
    if spec is DISTANT:
        # A narrow valley behind the gap splits up the longest chord.
        # The two depths slide across each other during the wing shot.
        slot = u + 9.78 + .39*sheet + .18*roll + .17*small + .13*eddy
        notch = np.exp(-(slot/1.28)**4)
        plume -= 1.38*notch
        ledge = smooth((-u - 5.86)/1.45)
        plume += ledge*(.28*roll + .139*disp + .17*tuft + .13*small)
        plume -= .88*ledge*smooth((-sheet-.025+.12*roll)*4.8)
    else:
        wind_rolls(phi, rng, u, v, t, sheet, roll, small)
    phi += plume[None]
    return sheet, rough


def cells(spec, seed, dims):
    """Confluent tilted cells, with smaller, lateral rolls on the weather edge."""
    rng = np.random.default_rng(SEED + seed*149)
    nt, nv, nu = dims
    l = spec[3]/spec[4]
    # The coarsest mesh carries low frequency distortion of the flow.
    shape = (nt, nv//2, nu//2)
    u = np.linspace(-l, l, shape[2], dtype='f')[None, None, :]
    v = np.linspace(-1, 1, shape[1], dtype='f')[None, :, None]
    t = np.linspace(-WIDTH, WIDTH, nt, dtype='f')[:, None, None]
    a = u + .64*v + .36*loft(rng, shape, (l, 1.46), .88, 5, .54)
    b = v + .146*loft(rng, shape, (l, 1.67), 1.14, 5, .55)
    c = t + .42*b + .105*loft(rng, shape, (l, 1.32), 1.27, 4, .61)
    phi = np.full_like(a, -8.)
    # Use the tilted boundary for the broad shape, alternating outthrusts and
    # recessed bays. Each cell has a different windward tip.
    for cx, cy, rx, ry in spec[8]:
        cx *= l
        rx *= l
        cz = rng.uniform(-.30, .32)
        rz = rng.uniform(.69, 1.33)*ry + .019
        def bulb(x, y, z, dx, dy, dz):
            # Restrict work to the span occupied by this lobe.
            x0 = max(0, int((x - dx - .93 + l)*.5/l*shape[2]))
            x1 = min(shape[2], int((x + dx + .93 + l)*.5/l*shape[2]) + 2)
            s = np.s_[:, :, x0:x1]
            dist = ((a[s] - x)/dx)**2 + ((b[s] - y)/dy)**2 + ((c[s] - z)/dz)**2
            np.maximum(phi[s], (1. - dist)*min(1., dy*2.), out=phi[s])
        bulb(cx, cy, cz, rx, ry, rz)
        for j in range(5):
            da = rng.uniform(-.96, .96)
            h = rng.uniform(.17, .56)
            rise = rng.uniform(.52, .97)*math.sqrt(1. - da**2)
            if j == 0:
                rise *= -.87
            bulb(cx + da*rx, cy + ry*rise, cz + rz*rng.uniform(-.67, .12),
                 h*rx*.74, h*ry, h*rz)
    del a, b, c
    # Erode the top and bottom, resolving successively smaller hot curls.
    phi += (-.33 + .32*loft(rng, shape, (l, 2.58), 1.25, 4, .52)
            + .214*loft(rng, shape, (l, 1.42), 3.3, 5, .68))
    phi = resize(phi, dims)
    v = np.linspace(-1, 1, nv, dtype='f')[None, :, None]
    u = np.linspace(-1, 1, nu, dtype='f')[None, None, :]
    scud = loft(rng, dims, (l, 1.68), 14., 3, .65)
    # Coarser, directionally stretched erosion towards the lower inversion.
    f = v[0]
    uc = np.linspace(-l, l, nu, dtype='f')[None, :]
    slip = np.random.default_rng(SEED + seed*7)
    disp = fractal(slip, uc*.93, f*1.24, 6, .59)
    eddy = fractal(slip, uc + .16*disp, f*2. + .34*disp, 7, .62)
    ridge = fractal(slip, uc*3. + .56*disp, f*7. + eddy, 6, .66)
    phi += (.132*eddy + .102*ridge)[None, :, :]
    phi += .112*scud
    # An oblique tongue of dry air bites into the underside of the
    # near shelf and reveals the other, sunlit rank as we pass it.
    if spec is NORTH:
        split = uc - .10 + .686*f + .142*disp + .087*eddy + .021*ridge
        jaw = f - .159 + .073*eddy + .075*disp
        reach = smooth((-jaw[None, :, :] + .23*t)/.404)
        width = .294 + .116*smooth(-2.41*f + .07*eddy)
        r = (split[None, :, :] - .16*t - .034*scud)/width
        phi -= 1.369*reach*np.exp(-r**2)
    if spec is SOUTH:
        # A ragged transverse fissure above the strongest fall streak.
        # Carve through the sunward side first, to light the inside wall.
        j = uc - 1.13 + .15*eddy + .074*ridge
        v0 = f + .153 - .089*j + .063*eddy + .121*disp + .041*ridge
        face = (j[None, :, :] + .265*t)/.566
        hollow = np.exp(-face**2 - ((v0[None, :, :] - .194*t)/.156)**2)
        phi -= 1.35*hollow
        dry = smooth((-f - .38 + .063*ridge + .067*eddy + .086*disp)*3.72)
        phi -= .638*dry[None, :, :]
    # Keep the major boundaries and existing fissures. Shear away fine
    # strata of the lower face *before* solving the sun path through it.
    sheet, rough = shear_erosion(phi, spec, seed, uc, f, t, eddy, disp)
    slope = 3.5 + 2.1*smooth(.35 + .71*sheet - .25*rough)
    q = smooth((phi + .122)*slope[None]) * np.maximum(.005, .83 + .25*scud)
    q *= smooth((1. - abs(u))/.144)*smooth((1. - abs(v))/.21)
    q *= smooth((WIDTH - abs(t))/.19)
    return q


def illumination(k, spec):
    """Optical path from each sample to sunlight, along the lead's bearing."""
    nt, nv, nu = k.shape
    dz = 2./(nv - 1)
    dt = 2.*WIDTH/(nt - 1)
    du = 2.*spec[3]/spec[4]/(nu - 1)
    sun = base.SUN_VECTOR
    angle = radians(spec[5])
    forward = sun.x*cos(angle) - sun.y*sin(angle)
    lateral = sun.x*sin(angle) + sun.y*cos(angle)
    vertical = sun.z - lateral*spec[6]
    sl = dz/vertical
    x = sl*forward/dt
    y = sl*lateral/du
    # Bilinear propagation. The widening penumbra also approximates short
    # path scattering. Everything below a column of dense ice goes blue.
    w = np.zeros((nt, nu), dtype='f')
    optical = np.empty_like(k)
    for j in reversed(range(nv)):
        row = k[:, j, :]*(sl*.5)
        optical[:, j, :] = w + row
        w += row*2.
        w[:-1, :] = (1. - x)*w[:-1, :] + x*w[1:, :]
        w[-1, :] = 0.
        w[:, :-1] = (1. - y)*w[:, :-1] + y*w[:, 1:]
        w[:, -1] = 0.
    return optical


def heads(spec, seed):
    """Integrate a self-shadowed ice field onto several curved meshes.
    The maps store local scattered light, independent of the shot.
    """
    nt = VOLUME_STEPS[seed - 1]
    l = spec[3]/spec[4]
    nu = int(2*l*RAYS[seed - 1]*spec[4]/math.hypot(spec[0], spec[1] - VIEW_Y))
    nv = round(nu/l)
    dims = nt, nv, nu
    k = cells(spec, seed, dims)*(3.15*spec[7])
    optical = illumination(k, spec)
    # Direct sun plus soft forward scatter from the part above this column.
    vis = .7*np.exp(-optical*1.37) + .30*np.exp(-optical*.244)
    phi = np.linspace(-1., 1., nv, dtype='f')[None, :, None]
    vis *= 1.096 + .179*phi
    dt = 2.*WIDTH/(nt - 1)
    layers = []
    count = SLABS[seed - 1]
    if count == 3:
        sections = np.split(np.arange(nt), [round(nt*.39), round(nt*.59)])
    else:
        sections = np.array_split(np.arange(nt), count)
    for ids in sections:
        # Integrate against the view extinction from back to front.
        a = np.zeros((nv, nu), dtype='f')
        g = np.zeros_like(a)
        z = np.zeros_like(a)
        for j in reversed(ids):
            tau = k[j]*dt
            r = 1. - np.exp(-tau)
            g += (vis[j] - g)*r
            z += ((j*dt - WIDTH) - z)*r
            a += (1. - a)*r
        rgba = np.ones((nv, nu, 4), dtype='f')
        rgba[:, :, 0] = a
        # Approximate forward scattering on the sun-facing sides of curls.
        # Sample the gradient of effective optical depth at three scales.
        coverage = a + .00001
        source = g/coverage
        c = ids.mean()*dt - WIDTH
        path = z - c*a
        light = np.zeros_like(path)
        sun = base.SUN_VECTOR
        side = (sin(radians(spec[5]))*sun.x + cos(radians(spec[5]))*sun.y)/sun.z
        for frac, weight in ((.009, .44), (.029, .39), (.061, .17)):
            b = max(1, round(nv*frac))
            folded = blur(path - .11*a, b)
            fv, fu = np.gradient(folded*nv*.5)
            light += weight*np.tanh((fv + side*fu)*.61)
        # Small channels remain visible in shadow, with the bright lip confined
        # to the top face. Damp detail over the horizon.
        erosion = (a - blur(a, max(2, round(.023*nv))))
        sparkle = (source - blur(g, 4)/(blur(a, 4) + .00001))
        # Low bounce deep in the blue underside. Use the local height of
        # the column, not a common base across the entire cloud.
        span = max(2, round(.036*nv))
        solid = blur(a, span)
        bottom = (np.cumsum(solid, axis=0, dtype='f') + .5*span)
        foot = 1. - smooth(bottom/(bottom[-1:] + span)*2.45)
        foot *= smooth(.69 - .99*phi[0])
        fine = (.254*light + .113*erosion + .76*sparkle)*(.428 + .74*source)
        energy = (.997*source + fine + .013)*(1. - .34*foot)
        # Concentrate forward scattering on thin protruding rims.
        # Look along the projected gradient of light rather than the
        # whole outline, to leave thin wisps in lee shadow as well.
        direct = blur(g, 2)
        dl = np.gradient(direct)
        edge = (dl[0] + side*dl[1])*(nv/25.)
        energy += .132*np.tanh((source - .34)*2.2)*solid*source
        energy -= .112*np.tanh(edge)*smooth(source*1.71)
        # Rounded shoulder in the last fraction of a stop leaves detail
        # in the lit corners even as the main ridge rolls towards the sun.
        high = np.maximum(energy - .81, 0.)
        rgba[:, :, 1] = np.clip(energy - high + .19*(1. - np.exp(-high/.19)), 0., 1.)
        # Turbulence weight. Preserve calm interiors in shade and change
        # ripple scale only where the sun grazes rolls or thin ice.
        rim = np.abs(light) + abs(sparkle) + abs(erosion)
        rgba[:, :, 2] = smooth(1.35*rim + .74*source - .199)
        # Centre each shell where the beam scatters. Smooth its relief
        # before meshing to prevent foldovers.
        b = max(2, nv//10)
        loc = c + .81*blur(blur(z - c*a, b), b)
        layers.append((rgba, loc))
    return layers


def ice_material(name, rgba, dist, kind):
    """Pack opacity, direct illumination and local texture weight in RGB.
    The two-sided shader is visible to camera and glossy rays only.
    """
    img = bpy.data.images.new('BANK_' + name + '_field', width=rgba.shape[1],
                              height=rgba.shape[0], alpha=False, is_data=True)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(np.clip(rgba, 0., 1.).ravel())
    img.update()
    img.pack()
    m = bpy.data.materials.new('BANK_EMIT_' + name)
    m.use_nodes = True
    m.cycles.emission_sampling = 'NONE'
    nt = m.node_tree
    nt.nodes.clear()

    def node(kind, x, y, *values, **kwargs):
        ob = nt.nodes.new('ShaderNode' + kind)
        ob.location = (x, y)
        for k, v in kwargs.items():
            setattr(ob, k, v)
        for i, val in enumerate(values):
            if val is None:
                continue
            if hasattr(val, 'node'):
                nt.links.new(val, ob.inputs[i])
            else:
                ob.inputs[i].default_value = val
        return ob

    def calc(x, y, op, *values, clamp=False):
        return node('Math', x, y, *values, operation=op, use_clamp=clamp).outputs[0]

    detail_layer = kind == 'head' and dist < 20000.
    tc = node('TexCoord', -3470 if detail_layer else -2220, 196)
    tex = node('TexImage', -1990, 160, tc.outputs['UV'], image=img,
               extension='EXTEND', interpolation='Cubic', label='Opacity / Sun / Texture')
    r, g, b = node('SeparateXYZ', -1630, 150, tex.outputs[0]).outputs
    if detail_layer:
        detail = min(1., (DETAIL_DISTANCE/dist)**1.06)
        # Sub-grid ripples reach down to a few metres in the closest head.
        # A rest coordinate keeps fine erosion on a deforming crest.
        rest = node('Attribute', -3470, -240, attribute_name='BANK_metric')
        p = node('VectorMath', -3230, -230, rest.outputs['Vector'],
                 (1.12, .927, 1.24), operation='MULTIPLY').outputs[0]
        k = node('TexNoise', -2790, -215, p, None, 1./(17.7 + .000811*dist), 3.4, .62,
                 label='Frayed ice')
        k.inputs['Distortion'].default_value = .63
        # Approximate optical gradients below the cell spacing by a short
        # directional difference towards the sun. Turbulent patches at the
        # rim catch the light, leaving softer low-contrast gaps in their lee.
        up = node('VectorMath', -3010, -595, p, tuple(base.SUN_VECTOR*6.1),
                 operation='ADD').outputs[0]
        l = node('TexNoise', -2790, -765, up, None, 1./(17.7 + .000811*dist), 3.4, .62,
                 label='Along the sun path')
        l.inputs['Distortion'].default_value = .63
        # An irregular, fractional displacement of the precomputed field
        # keeps the cap fringes from breaking along the texel grid.
        dv = node('VectorMath', -2670, 390, k.outputs['Color'], (.5, .5, .5), operation='SUBTRACT').outputs[0]
        factor = (3.45*detail/rgba.shape[1], 3.74*detail/rgba.shape[0], 0.)
        dv = node('VectorMath', -2470, 390, dv, factor, operation='MULTIPLY').outputs[0]
        uv = node('VectorMath', -2240, 390, tc.outputs['UV'], dv, operation='ADD').outputs[0]
        nt.links.new(uv, tex.inputs[0])
        hollow = calc(-1800, -640, 'SUBTRACT', k.outputs[0], l.outputs[0])
        d = calc(-1800, -383, 'SUBTRACT', k.outputs[0], .5)
        soft = calc(-1410, 405, 'SUBTRACT', 1., r)
        edge = calc(-1200, 395, 'MULTIPLY', r, soft)
        erode = calc(-1190, 159, 'MULTIPLY', d, 1.87 + 1.12*detail)
        r = calc(-965, 400, 'MULTIPLY_ADD', edge, erode, r, clamp=True)
        activity = calc(-1170, -100, 'MULTIPLY_ADD', b, .77*detail, .128*detail)
        d0 = calc(-1180, -460, 'MULTIPLY_ADD', d, .28, hollow)
        shade = calc(-977, -140, 'MULTIPLY', d0, activity)
        g = calc(-755, -34, 'ADD', g, shade, clamp=True)

    # Measure air path from the aircraft origin to preserve the haze
    # even on rays bouncing off the glass and wing.
    geo = node('NewGeometry', -955, -400)
    path = node('VectorMath', -715, -750, geo.outputs['Position'], operation='LENGTH').outputs[1]

    def attenuate(x, y, meters):
        loss = calc(x, y, 'MULTIPLY', path, -1./meters)
        return calc(x + 210, y, 'EXPONENT', loss)

    # The longer slant paths through ice are cooler in the south. The
    # ridge bordering the dust opening has a slightly warmer lit edge.
    key = name.split('_')[:2]
    sky, direct = SKYLIGHT, DIRECT
    if key == ['Crest', '03']:
        direct = (.57, .561, .542)
        sky = (.047, .07, .125)
    elif key == ['Crest', '01']:
        direct = (.521, .537, .557)
        sky = (.041, .07, .125)
    elif key == ['Crest', '04']:
        direct = (.469, .509, .566)
        sky = (.032, .059, .128)
    elif key == ['Crest', '02']:
        direct = (.563, .572, .60)
    airlight = AIRLIGHT
    if kind == 'fray':
        direct = (.458,.516,.603)
    if kind == 'slip':
        # More low, warm haze returning along these nearly level rays.
        airlight = (.275, .309, .393)
        direct = (.57, .556, .508)
        sky = (.042, .072, .142)
    contrast = attenuate(-460, -760, CONTRAST_DISTANCE)
    visible = attenuate(-460, -520, OPACITY_DISTANCE)
    trans = calc(180, 427, 'MULTIPLY', r, visible)
    # A small directional term survives multiple scattering.
    mu = node('VectorMath', -715, -345, geo.outputs['Incoming'],
            tuple(-base.SUN_VECTOR), operation='DOT_PRODUCT').outputs[1]
    phase = calc(-460, -256, 'MULTIPLY_ADD', mu, .29, .858)
    exposure = calc(-233, 0, 'MULTIPLY', g, phase, clamp=True)
    scatter = node('MixRGB', 0, 110, exposure, (*sky, 1.), (*direct, 1.)).outputs[0]
    col = node('MixRGB', 217, 52, contrast, (*airlight, 1.), scatter).outputs[0]
    tr = node('BsdfTransparent', 418, 285).outputs[0]
    em = node('Emission', 415, 100, col, GAIN, label='Scattered light').outputs[0]
    mix = node('MixShader', 630, 255, trans, tr, em)
    node('OutputMaterial', 858, 255, mix.outputs[0])
    return m


def shell(coll, name, spec, kind, seed, shear=0., layer=None):
    """Sweep an eroded shell along its bearing and bind its optical map."""
    x0, y0, z0, a, b, bearing, grade = spec[:7]
    dist = math.hypot(x0, y0 - VIEW_Y)
    phi = radians(bearing)
    if layer is None:
        pitch = max(3.5, dist/1170.)
        if kind == 'fray':
            pitch *= .385
        if kind == 'slip':
            pitch *= .61
        if kind in ('thread', 'anvil'):
            pitch *= .71
        if kind == 'fall':
            pitch *= .426 if seed == OUTBOARD_FALL else 1.14
        nu, nv = max(224, round(2*a/pitch)), max(64, round(2*b/pitch))
        rgba = field(seed, spec, kind, (nu, nv))
    else:
        rgba, distortion = layer
        nv, nu = rgba.shape[:2]
    mat = ice_material(name, rgba, dist, kind)
    # Round shoulders protrude toward the flight corridor. Fine ice
    # recedes with the wind.
    nx, ny = max(56, min(272, nu//5)), max(15, min(74, nv//5))
    uu = np.linspace(-1, 1, nx + 1)
    vv = np.linspace(-1, 1, ny + 1)
    du, dv = np.meshgrid(uu, vv)
    r = np.random.default_rng(SEED + seed + 2401)
    bend = b*(.075*fractal(r, du*a/b*.79, dv*.96, 4, .41)
              + .33*(dv - .12)**2 - .21*np.cos(du*4. + seed))
    if layer is not None:
        bend = bend*.34 + b*resize(distortion, (ny + 1, nx + 1))
    lift = .037*b*fractal(r, du*a/b*.69, dv*.57, 4, .44)
    if kind == 'fall' and b > 950.:
        # The long, steeply sheared veil is viewed obliquely beyond the
        # probe. Reduce its lateral wrinkles as the crystals spread out.
        bend *= .167
        lift *= .429
    if kind == 'head' and spec is RETURN:
        # The centre of this lower lip lifts above the northern edge of
        # the dust corridor. Retain the hanging ends to either side.
        lift += 69.*np.exp(-((du + .078)/.356)**2)*smooth((.028 - dv)/.641)
    if kind == 'head' and spec is SOUTH:
        # Wind-flatten the lower face and cant it into the path of the virga.
        dry = np.exp(-((du - .08)/.29)**2)*smooth((-dv + .12)/.69)
        lift += 123.*dry
        shear = -.083*a
    verts = []
    fall_exp = .993 if kind == "fall" and b > 950. else 1.35
    for u, v, offset, swell in zip(du.ravel(), dv.ravel(), bend.ravel(), lift.ravel()):
        along = a*u + shear*((1. - v)*.5)**fall_exp
        x = x0 + sin(phi)*along + cos(phi)*offset
        y = y0 + cos(phi)*along - sin(phi)*offset
        curve = base.sag(x, y)
        lean = base.shelf_phase(x, y) - y - .31*x
        z = z0 + TOP + curve + b*v + grade*a*u + swell + .12*lean
        # Smooth levelling at the inversion to avoid a cut-off profile.
        top = HIGH[2] + curve - 1.
        z -= 41.*np.logaddexp(0., (z - top)/41.)
        verts.append((x, y, z))
    idx = np.arange((nx + 1)*(ny + 1)).reshape(ny + 1, nx + 1)[:-1, :-1].ravel()
    faces = np.stack((idx, idx + nx + 1, idx + nx + 2, idx + 1), axis=1)
    # An integral image lets us skip quads whose whole UV extent is empty.
    support = (rgba[:, :, 0] > .0007).astype('i')
    cumulative = np.pad(support, ((1, 0), (1, 0))).cumsum(axis=0).cumsum(axis=1)
    i0, j0 = np.meshgrid(np.arange(nx), np.arange(ny))
    x0 = np.maximum(0, (i0*nu/nx).astype(int) - 4)
    y0 = np.maximum(0, (j0*nv/ny).astype(int) - 4)
    x1 = np.minimum(nu, ((i0 + 1)*nu/nx).astype(int) + 5)
    y1 = np.minimum(nv, ((j0 + 1)*nv/ny).astype(int) + 5)
    used = cumulative[y1, x1] - cumulative[y0, x1] - cumulative[y1, x0] + cumulative[y0, x0]
    faces = faces[(used > 0).ravel()]
    # Keep a margin for cubic filtering and remove the unused vertices.
    vertices, face_indices = np.unique(faces.ravel(), return_inverse=True)
    verts = np.asarray(verts, dtype='f')[vertices]
    faces = face_indices.reshape(-1, 4)
    if (np.any(verts.min(axis=0) < LOW) or np.any(verts.max(axis=0) > HIGH)
            or verts[:, 0].min() < base.MID_EDGE):
        raise ValueError('Ice outside BANK envelope in '+name)
    mesh = bpy.data.meshes.new('BANK_' + name)
    mesh.from_pydata(verts.tolist(), [], faces.tolist())
    mesh.update()
    uv = mesh.uv_layers.new(name='BANK_ice')
    coords = np.stack((du, dv), axis=2).reshape(-1, 2)[vertices]*.5 + .5
    uv.data.foreach_set('uv', coords[faces].astype('f').ravel())
    if kind == 'head' and dist < 20000.:
        attr = mesh.attributes.new('BANK_metric', 'FLOAT_VECTOR', 'POINT')
        attr.data.foreach_set('vector', verts.ravel())
    mesh.materials.append(mat)
    ob = bpy.data.objects.new('BANK_' + name, mesh)
    coll.objects.link(ob)
    ob.parent = base.air()
    ob.visible_shadow = False
    ob.visible_diffuse = False
    ob.visible_volume_scatter = False
    ob.visible_transmission = False
    advection(ob, kind, seed, phi, coords)
    return ob


def advection(ob, kind, seed, phi, coords):
    """A few m/s of local shear relative to the entire translating air mass.
    The crystal fall streaks stay tied to their source at the top and spread
    under it. The broken tips catch the flow above the inversion instead.
    """
    if kind == 'slip':
        return
    mesh = ob.data
    u, v = coords.T
    # Streaks slip slightly towards the south. The thin fibres spread in
    # the opposite direction. These are differential velocities in m/s.
    if kind == 'head':
        # The edge slips past its denser core. Each section follows the
        # same velocity field, to avoid tearing the lighting solution.
        edge = (v - .5)*2.
        wind = np.sin(seed*1.8 + u*11.3 + .62*edge)
        swell = np.cos(u*19.28 - seed*.83)
        along = edge*(2.36 + .95*wind - .41*swell)
        normal = edge*(.31*wind - .13)
        vertical = (.37*wind + .19*swell)*(.41 + .59*abs(edge))
    elif kind == 'fray':
        # The detached ends broaden as they mix. Crystals low in the
        # deep veil have fallen into faster southbound air.
        tip = smooth(1. - u)
        speed = np.sin(u*6. + 1.17*seed + v*.79)
        if seed >= FRAY_SEED+7:
            along = -2.1 - tip*(1.67 + .63*speed)
            vertical = -.77 + .33*speed
        else:
            along = -tip*(2.32 + .47*speed) + 1.32*(v-.5)
            vertical = -.18 + .45*speed
        normal = -.46*tip
    elif kind == 'fall':
        s = smooth(1. - v)
        along = -s*(3.1 + 1.22*np.sin(seed*.81 + u*6.24) + .48*np.sin(15.*u))
        normal = -.51*s
        vertical = -s*(.72 + .22*np.cos(7.8*u + seed))
    else:
        s = smooth(v)*(.4 + .6*(1. - u))
        along = s*(1.6 + .69*np.sin(7.*u + seed)) + .5
        normal = s*.35
        vertical = .076*np.sin(u*6.7 + seed)*s
    dx = along*sin(phi) + normal*cos(phi)
    dy = along*cos(phi) - normal*sin(phi)
    delta = np.stack((dx, dy, vertical), axis=1)
    # All keys use C frames. The original mesh is exactly the C323 shape.
    ob.shape_key_add(name='BANK_Rest', from_mix=False)
    wind = ob.shape_key_add(name='BANK_Shear', from_mix=False)
    wind.slider_min = -1.
    key = mesh.shape_keys
    key.name = ob.name + '_shear'
    xyz = np.empty(len(mesh.vertices)*3, dtype='f')
    mesh.vertices.foreach_get('co', xyz)
    xyz = xyz.reshape(-1, 3)
    # As the ice reaches the temperature inversion vertical motion
    # stalls. Keep the full keyed range inside the PACKAGE limits too.
    delta[:, 2] *= smooth((HIGH[2]-xyz[:, 2])/26.)
    target = xyz + WIND_SECONDS*delta
    wind.data.foreach_set('co', target.astype('f').ravel())
    for frame in WIND_KEYS:
        wind.value = (frame - base.TOP_FRAME)/(WIND_SECONDS*base.FPS)
        wind.keyframe_insert('value', frame=frame)
    base.linear(key)
    base.flight_keys(key).name = ob.name + '_wind'


def ridges(coll):
    for i in range(HEADS):
        for j, layer in enumerate(heads(RIDGES[i], i + 1)):
            shell(coll, 'Crest_%02d_%d'%(i + 1, j), RIDGES[i], 'head', i + 1, layer=layer)


def outflow(coll):
    for i in range(ANVILS):
        shell(coll, 'Anvil_%02d'%(i + 1), OUTFLOW[i], 'anvil', ANVIL_SEED + i)


def virga(coll):
    for i in range(FALLS):
        x, y, z, w, drop, bearing, shear, tau = FALLSTREAKS[i]
        profile = (x, y, z - drop*.5, w, drop*.5, bearing, 0., tau)
        shell(coll, 'Virga_%02d'%(i + 1), profile, 'fall', FALL_SEED + i, shear)


def strands(coll):
    for i in range(THREADS):
        shell(coll, 'Filament_%02d'%(i + 1), FIBRES[i], 'thread', THREAD_SEED + i)
    shell(coll, 'Open_pass', GAUZE, 'gauze', PASS_SEED)


def build():
    """Build one shelf with three ranks in the shared air frame."""
    coll = bpy.data.collections.new('BANK')
    bpy.context.scene.collection.children.link(coll)
    ridges(coll)
    outflow(coll)
    virga(coll)
    strands(coll)
    remnants(coll)
    frays(coll)
