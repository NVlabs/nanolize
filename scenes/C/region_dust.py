"""Offshore mineral haze on the port side of flight 376, scene C.

Two depth intervals across the same intrusion. At assembly, integrate a short
sloping path through each and store RGB radiance and opacity on bowed surfaces.
The air rig carries both. Their separation and a small vertical wind gradient
give differential motion past the wing. The saved scene uses two texture
lookups per through-ray.

Compass bearings in degrees. All distances are in metres in BASE_AIR at C323.
"""
import bpy
import numpy as np

import base
import shared


# Balance and placement for the next pass. To move the whole intrusion in the
# gap without changing its pattern, increase AZ_OFFSET towards screen right.
AZ_OFFSET = 0.0
EXTINCTION = .92       # multiplier on the two effective opacities
LIGHT = 1.0            # multiplier on in-scattered radiance
SHEAR_CONTRAST = 1.09  # small-scale relief along the inversion only
FILTER = (1., .974, .864, 1.)  # transmission tint at full extinction

SEED = 730630
CAP_SEED = 19730630
INVERSION_SEED = 730086
BEARINGS = (74., 161.)
ARC_STEPS, HEIGHT_STEPS = 224, 8
MAP_W, MAP_H = 2560, 352
PATH_SAMPLES = 7
# Name, nominal range, lower and upper margins within AIR_BOX, lean, thickness.
COASTAL, MARINE = 0, 1
DEPTHS = (
    ('Coastal', 94600., 30.,  60., 9100., 4820.),
    ('Marine',  77700., 70., 130., 7200., 6810.),
)
# Signed offsets in range. The leading tongue bows out over the Atlantic.
# The farther sheet recedes again to leave blue air above the S1 nose.
BOWS = (
    ((108.1, 6.7, -4300.), (116.87, 4.2, 2400.)),
    ((108.1, 6.7, -1750.),),
)
# Bearing, half span, centre altitude MSL, shear (m/deg), top and bottom
# spreads, optical depth in the coastal and marine parts of the plume.
TONGUES = (
    (110.80,  9.34, 3120.,  14., 345., 1470., .894, .260),
    ( 98.20, 12.60, 2870., -36., 432., 1020., .308, .148),
    (123.45,  9.00, 2930., -48., 256.,  748., .121, .066),
)
# Bearing, half span, fractional loss of density or height change.
OPENINGS = ((102.0, 3.39, .725), (118.46, 3.32, .847))
LOW_BREAKS = ((112.17, 3.25, .876), (118.92, 4.27, .91))
BAYS = ((99.7, 2.4, 360.), (110.2, 1.43, 147.), (118.3, 2.4, 386.))
SWELLS = ((98., 6.3, 245.), (111., 8.7, 55.), (122., 7.5, 137.))
# Material drawn out of line below the shelf. Bearing, span, altitude,
# slope, vertical spread and optical depth. LIP describes lifted material.
TRAILS = (
    (104.7, 5.9, 2780.,  84., 139., .208),
    (113.4, 4.7, 2520., -97., 152., .162),
)
LIP = (113.4, 4.65, 3530., -24., 116., .224)
# Sunlit inversion on the coastal plume. Bearing, altitude above the sea,
# rise per degree, typical thickness of the narrow illuminated rim.
INVERSION = (109., 3245., 18., 46.)
# Local changes of colour. Bearing, span, altitude and vertical spread.
STRAW = (109.8, 5.9, 3220., 520.)
RUSSET = (109.3, 2.6, 2790., 273.)
SEA_POCKET = (112.7, 6.12, 2580., 488.)


# Uneven shallow layers within the plume. Bearing, half length (degrees),
# height, slope, spread in metres, peak optical depth and source radiance.
# At 95 km each 100 m is about four pixels high on the 35 mm lens.
STRAW_LIGHT = (.584, .580, .320)
YELLOW_EARTH = (.487, .397, .224)
IRON_OXIDE = (.398, .293, .266)
GREY_BROWN = (.174, .186, .187)
LAMINAE = (
    ( 96.7, 5.65, 3220., -44., 107., .215, YELLOW_EARTH),
    (104.0, 6.75, 3000., 101.,  89., .144, STRAW_LIGHT),
    (109.6, 5.32, 3290., -24., 129., .348, STRAW_LIGHT),
    (106.3, 3.37, 2640.,  52., 161., .559, GREY_BROWN),
    (111.2, 5.61, 2550.,  94.,  83., .330, IRON_OXIDE),
)
# Trace material well behind the high ice. Keep away from the nose.
REMNANTS = (
    (139.5, 7.91, 3460.,  32., 151., .086, IRON_OXIDE),
    (145.9, 7.62, 3380., -76., 173., .085, YELLOW_EARTH),
    (150.8, 4.80, 2990.,  98., 136., .163, IRON_OXIDE),
)

# Shorter shreds peeling off the top and the two exposed edges. In the
# lower part only a few survive mixing. Same units as the parent layers.
SHREDS = (
    ( 94.8, 2.85, 3070., -111., 62., .246, GREY_BROWN),
    ( 98.1, 2.15, 2910., -173., 74., .192, IRON_OXIDE),
    (100.9, 2.80, 3430.,  176., 88., .152, YELLOW_EARTH),
    (104.8, 2.51, 3030.,  120., 63., .221, YELLOW_EARTH),
    (105.6, 3.06, 3350., -121., 61., .196, STRAW_LIGHT),
    (107.9, 3.83, 3040.,  -96., 103., .768, GREY_BROWN),
    (111.9, 1.90, 3180.,  119., 68., .217, YELLOW_EARTH),
    (113.4, 2.13, 2920.,  158., 54., .232, STRAW_LIGHT),
    (115.7, 3.44, 3450., -137., 81., .170, IRON_OXIDE),
    (117.6, 2.56, 3150.,  127., 71., .121, YELLOW_EARTH),
    (121.4, 3.84, 2900.,  109., 83., .123, GREY_BROWN),
)
LOW_SHREDS = (
    (104.2, 4.12, 2900.,  142., 108., .133, YELLOW_EARTH),
    (108.3, 4.04, 3170., -123., 155., .282, GREY_BROWN),
    (112.3, 3.68, 3060.,  191., 133., .098, IRON_OXIDE),
)


def bell(x, mid, spread):
    return np.exp(-np.square((x - mid) / spread))


def ease(x, lo, hi):
    u = np.clip((x - lo) / (hi - lo), 0., 1.)
    return u*u*(3. - 2.*u)


def _profile(x, centres):
    return sum(a * bell(x, mid, width) for mid, width, a in centres)


def _patch(az, h, shape):
    mid, span, level, spread = shape
    return bell(az, mid, span) * bell(h, level, spread)


def _sheet(az, v, band):
    """Marine edge close to the water, taller part receding towards Africa."""
    _, distance, foot, head, lean, _ = DEPTHS[band]
    floor, ceiling = base.AIR_BOX['DUST']
    lo = floor[2] + foot
    hi = min(ceiling[2], base.DUST_TOP) - head
    z = lo + (hi-lo)*v
    arc = (distance + lean*(v-.5)
           + _profile(az, BOWS[band])
           + 2300.*np.sin((az-125.)*.127 + .51*band)
           + 950.*np.sin((az-87.)*.208 - 1.21*band))
    a = np.radians(az + AZ_OFFSET)
    r = np.maximum(arc, (max(base.DUST_START, floor[0])+900.) / np.sin(a))
    return r*np.sin(a), r*np.cos(a), z


def _eddies(gen, x, y):
    """Sample a new smooth, non-repeating random field at each physical scale."""
    ix, iy = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    fx, fy = x - ix.astype(np.float32), y - iy.astype(np.float32)
    fx = fx*fx*(3. - 2.*fx)
    fy = fy*fy*(3. - 2.*fy)
    ix, iy = ix-ix.min(), iy-iy.min()
    g = gen.standard_normal((iy.max()+2, ix.max()+2), dtype=np.float32)
    return ((g[iy, ix]*(1.-fx) + g[iy, ix+1]*fx)*(1.-fy)
            + (g[iy+1, ix]*(1.-fx) + g[iy+1, ix+1]*fx)*fy)


def _turbulence(gen, az, h):
    """Stretch the top in the wind and pull the foot away at a different angle."""
    drift = _eddies(gen, az/6., h/1600.)
    roll = _eddies(gen, az/2.8 + drift*.23, h/580. - az*.086)
    wind = az + drift*.69 + roll*.265 - (h-3100.)*.00132
    alt = h + 111.*drift + 61.*roll
    tatter = (_eddies(gen, wind/.92, alt/225.)
              + .48*_eddies(gen, wind/.37, alt/116.)
              + .24*_eddies(gen, wind/.125, alt/59.))
    return wind, alt + 42.*tatter, roll, tatter


def _entrainment(a, h):
    """Fold clean marine air into the cap in one shallow rolling billow."""
    x = (a-115.55)/3.15
    y = (h-3300.)/525.
    turn = .99*np.exp(-x*x-y*y)
    c, s = np.cos(turn), np.sin(turn)
    return 115.55 + 3.15*(x*c-y*s), 3300. + 525.*(y*c+x*s)


def _filaments(gen, az, h, roll, tatter):
    """Thin internal structure along the shear at the top of the layer."""
    y = h + 77.*roll + 29.*tatter
    row = _eddies(gen, az/5.4, y/204. + .034*az + .13*tatter)
    veil = _eddies(gen, az/2.3, y/88. - .075*az + .25*row)
    fringe = _eddies(gen, az/.85, y/51. + .082*az + .21*veil)
    curl = _eddies(gen, az/.32 + .23*row, y/49. + .46*fringe - .31*veil)
    return .76*row + .64*veil + .52*fringe + .35*curl


def _shear(band, az, h, height, roll, tatter):
    """Narrow shear zones where drier air strips the inversion downwind.
    Warp the streamlines over long scales before breaking them locally.
    """
    gen = np.random.default_rng(CAP_SEED + band)
    u = az - 112. + .17*roll
    v = h + 39.*roll + 17.*tatter - 21.*u
    wave = _eddies(gen, u/3.1, v/310.)
    u = u + .17*wave
    v = v + wave*48.
    shear = _eddies(gen, u/1.09, v/114.)
    v = v + 19.*shear
    wisp = _eddies(gen, u/.573 + .19*wave, v/49.)
    rag = _eddies(gen, u/.167 + .224*shear, v/35. + .57*wisp)
    ridge = _eddies(gen, u/1.37, v/63. + .25*wisp)
    front = .53*ridge + .29*shear + .77*wisp + .86*rag

    # Restrict the finest structure to exposed parts of the upper interface.
    core = _patch(az, height, (111.36, 8.4, 3125., 431.))
    lift = _patch(az, height, (99., 6.5, 2860., 290.))
    exposure = (.47 + .53*ease(roll-.38*tatter, .85, -.5)) * core + .66*lift
    if band == MARINE:
        exposure *= .44
    return np.tanh(1.53*front)*exposure


def _inversion(az, h, roll, tatter):
    """Light on the exposed edge of the temperature inversion.
    Vary the height, then let short eddies break up the rim and its shade.
    """
    gen = np.random.default_rng(INVERSION_SEED)
    mid, altitude, rise, width = INVERSION
    x = az - mid
    zero = np.zeros_like(x)
    swell = _eddies(gen, x/3., zero)
    fold = _eddies(gen, x/.88, zero)
    fray = _eddies(gen, x/.265, zero)
    crest = (altitude + rise*x + 45.*swell + 19.*fold + 8.*fray
             + 9.*tatter + 12.*roll)
    z = (h - crest) / (width + 14.*np.tanh(swell + fold))
    strand = _eddies(gen, x/1.16 + .13*tatter, z/1.34 + .25*fray)
    seams = _eddies(gen, x/.283 + .09*fold, z/1.25 + .46*strand)
    z += .32*seams + .11*strand
    envelope = bell(x, -1.31, 7.84) * ease(fold + .65*strand, -1.74, .71)
    breakup = .76 + .24*np.tanh(.64*strand + .53*fray + .85*seams)
    rim = (bell(z, 0., 1.) - .49*bell(z, -1.45 + .6*seams, 1.53)
           + .46*bell(z, 1.91 + .79*fray, 1.12))
    return envelope * breakup * rim


def _plumes(band, a, h, roll, tatter, filaments):
    """Three overlapping plumes with a common uneven cap and a diffuse foot."""
    lift = _profile(a, SWELLS) - _profile(a, BAYS)
    height = h - lift - 338.*band
    tau = 0.
    for mid, width, level, tilt, top, bottom, far, near in TONGUES:
        offset = height - level - (a-mid)*tilt
        scale = np.where(offset > 0., top, bottom)
        depth = near if band == MARINE else far
        tau += depth * bell(a, mid, width) * bell(offset, 0., scale)
    if band == MARINE:
        for mid, width, level, tilt, spread, depth in TRAILS:
            z = level + tilt*(a-mid) + .43*lift
            tau += depth * bell(a, mid, width) * bell(h, z, spread)
        # The mixed layer erodes the leading edge. Leave the
        # stretched lower streamers free to drift under the breaks.
        tau *= 1. - ease(h, 2120., 3090.)*_profile(a, LOW_BREAKS)
    else:
        mid, width, level, tilt, spread, depth = LIP
        z = level + (a-mid)*tilt + 62.*roll
        tau += depth * bell(a, mid, width) * bell(height, z, spread)

    ribbon = bell(a, 113.2, 11.6) * bell(height, 3080., 920.)
    tau *= np.clip(1. + ribbon*(.23*filaments + .064*roll), .42, 1.57)
    # A wedge of marine air shears the underside between the intrusions.
    tau *= 1. - .78*_patch(a, height-(a-116.)*82., (116.6, 4.00, 2560., 495.))
    tau *= 1. - _profile(a, OPENINGS)
    # Cleaner air eats into the cap in patches.
    upper = ease(height, 2580., 3300.)
    erosion = ease(roll + .88*tatter + .4*filaments, .24, -1.25)
    tau *= 1. - upper*erosion*(.15 + .33*bell(a, 119., 5.7))
    tau *= np.clip(1. + .106*roll + .13*tatter, .46, 1.45)
    return np.maximum(tau, 0.), height


def _scatter(x, y, z, a, height, roll, tatter, filaments, band):
    """Approximate source radiance from the partial Sun and diffuse skylight."""
    sun = base.SUN_VECTOR
    mu = (x*sun.x + y*sun.y + z*sun.z) / np.sqrt(x*x+y*y+z*z)
    phase = .58
    forward = (1.-phase*phase) / (1.+phase*phase-2.*phase*mu)**1.5  # Henyey-Greenstein
    sunlit = .72 + .32*forward
    pocket = _patch(a, height-(a-110.)*66., SEA_POCKET)
    rim = .095*filaments * _patch(a, height, (113., 10.3, 3030., 1360.))
    rim += .068 * _patch(a, height-(a-113.)*26., (112., 5.3, 3210., 137.))
    rim -= .130 * _patch(a, height-(a-113.)*30., (110., 5.5, 2990., 111.))
    level = sunlit * (1. - .59*pocket - .101*band + .056*roll + .046*tatter + rim)
    level = np.clip(level, .42, 1.052)
    level *= 1.-.33*ease(height + 65.*roll, 2920., 2230.)

    # Partial daylight. The grade already warms the scattered component.
    # Let pale yellow dust sit over a thin redder deposit. Where the cap
    # unravels, shorter wavelengths from the ocean win back the shadows.
    r, g, b = shared._linear(shared.COPPER)[:3]
    cap = ease(height + roll*75., 1920., 3300.)
    straw = _patch(a, height + 28.*filaments, STRAW)
    russet = _patch(a, height - 60.*roll, RUSSET)
    under = (1.-ease(height, 1760., 2720.)) * bell(a, 111., 8.1)
    red = .340 + (.125 + .190*r)*cap + .016*russet - .113*under
    green = .301 + (.106 + .190*g)*cap + .078*straw - .022*russet - .024*under
    blue = (.278 + (.031 + .190*b)*cap - .053*straw + .012*russet
            + .100*band + .140*pocket + .140*under)
    return np.stack((red, green, blue), axis=-1) * level[..., None]


def _stratify(band, az, h, roll, tatter, filaments, tau, source):
    """Let successive shallow intrusions mix into the original column.

    Use the same warped height coordinate for the whole inversion. Nearby
    traces separate slowly, pinch out and merge again. The bottom variations
    are broader and softer where sea haze has mixed up from below.
    """
    gen = np.random.default_rng(376026 + band)
    long_wave = _eddies(gen, az/4.25, h/1550.)
    folds = _eddies(gen, az/1.73 + .16*long_wave, h/870. - .17*az)
    edges = _eddies(gen, az/.258 + .165*folds, h/186. + .54*folds)
    # Folds 2 to 5 km across the top, washed through by 200 to 500 m eddies.
    level = h + 236.*long_wave + 149.*folds + 33.*edges + 27.*tatter
    down = ease(level, 3130., 1960.)
    cell = _eddies(gen, az/4.6 + .46*roll, level/770.)
    tau *= 1. + .25*np.tanh(cell + .75*folds)
    tau *= 1. - down*(.14 + .56*ease(cell+.83*roll, .68, -.62))
    interface = ease(level - 69.*filaments, 1880., 3090.)
    tau *= .74 + .32*interface + .21*np.tanh(.85*filaments + edges*.4)

    if band == MARINE:
        # Cleaner marine air undercuts the leading edge.
        tau *= .76 + .26*np.tanh(.67*folds + .36*filaments)
        tau *= 1. - .57*_patch(az, level, (106., 4.2, 3160., 618.))
        return _layers(LOW_SHREDS, az, level, roll, tatter, filaments, cell, edges, tau, source)

    # Notches between the tongues, including two bites out of the underside.
    # Include their cool air beneath any lifted filaments.
    channels = (_patch(az, level + 138.*(az-104.), (105.9, 1.21, 2610., 487.))
                + _patch(az, level - 83.*(az-108.), (108.2, 1.72, 2260., 461.))
                + _patch(az, level + 52.*(az-111.), (109.2, 1.63, 3210., 431.)))
    tau *= (1.-.84*np.minimum(channels, 1.)) * (.83 + .21*np.tanh(roll + .83*filaments))

    # The last eroded flank is nearly all skylight. Give it a broad, soft
    # body, confined to the existing seaward end of the coastal arc.
    tau += .095*_patch(az, level + 67.*roll, (144., 11.5, 3180., 802.))
    layers = LAMINAE + SHREDS + REMNANTS
    tau, source = _layers(layers, az, level, roll, tatter, filaments, cell, edges, tau, source)

    # Dry air drawn up through the crossing of the two sunward tongues.
    # Keep the underside open, with only a thin backlit fold over it.
    cross = h + 71.*folds + 39.*edges + 27.*tatter
    notch = _patch(az, cross - 222.*(az-106.), (106.2, 1.56, 3150., 376.))
    hollow = _patch(az, cross + 64.*(az-105.), (106.1, 2.67, 2410., 449.))
    tau *= (1. - .88*notch) * (1. - .87*hollow)
    # Intrusions of cleaner air split the crest at two different angles.
    # One drains to the north. The other is caught beneath the lifted lip.
    fade = ease(roll + .54*edges + .68*filaments, -1.35, .92)
    leak = _patch(az, cross + 134.*(az-101.), (100.85, 1.58, 3080., 275.))
    split = _patch(az, cross - 219.*(az-111.), (111., 1.35, 3280., 362.))
    tau *= 1. - (.55 + .43*fade) * (leak + split)
    return tau, source


def _layers(layers, az, level, roll, tatter, filaments, cell, edges, tau, source):
    """Mix according to optical depth before the oblique integration."""
    flux = tau[..., None]*source
    for mid, span, centre, pitch, width, depth, tone in layers:
        # Only evaluate the part of the section this strand occupies.
        section = slice(*np.searchsorted(az[0], [mid-span, mid+span]))
        da = az[:, section] - mid
        u = da/span
        # The different levels do not fold in lockstep. Wind displaces
        # them by tens of metres at different wavelengths along the front.
        gen = np.random.default_rng(round(100*mid))
        bend = _eddies(gen, da/(.29*span), np.zeros_like(da))
        peel = _eddies(gen, da/.554, level[:, section]/339.)
        w = width*(1.-.51*u*u)*(1. + .30*np.tanh(peel-.61*bend))
        normal = (level[:, section] - centre - pitch*da
                  + 48.*roll[:, section] + 27.*filaments[:, section]
                  + 91.*bend + 52.*peel)
        continuity = ease(.72*tatter[:, section] + edges[:, section]
                          + .58*filaments[:, section], -1.21, .21)
        fade = ease(abs(u), 1., .55)
        breakup = np.tanh(.69*cell[:, section] + .346*edges[:, section]
                          + .53*filaments[:, section])
        # The diffuse end seen across the longest slant has much less
        # distinction between clear and dusty air. Soften the gaps there.
        contrast = .47 if mid > 130. else 1.
        modulation = (1. - contrast*.78*(1.-continuity)) * (.81 + contrast*.52*breakup)
        layer = depth*fade*bell(normal, 0., w)*modulation
        tau[:, section] += layer
        flux[:, section] += layer[..., None]*np.array(tone, dtype=np.float32)

    colour = flux / np.maximum(tau, 1.e-6)[..., None]
    # Shallow scallops where a clean slant path opens through the seam.
    cut = (bell(az, 100.8, 1.58) + bell(az, 111.6, .79)
           + bell(az, 116.4, 1.19))
    tau *= 1. - .9*cut*ease(edges + .9*tatter + .57*cell, -1.65, .95)
    return tau, colour


def _overburden(band, az, z, distance, tau):
    """Estimate how much direct sun is intercepted by the upper dust.

    Accumulate up the sloped solar path within each range interval. The
    upper air sees full daylight, the underside increasingly cool sky.
    Convert thickness along the view ray to the depth along the solar path.
    """
    sun = base.SUN_VECTOR
    dz = z[1, 0] - z[0, 0]
    column = np.cumsum(tau[::-1], axis=0)[::-1]
    # Height of the centre of extinction above this sample, weighted
    # by the suspended material. Project that displacement onto the arc.
    moment = np.cumsum((tau*z)[::-1], axis=0)[::-1]
    rise = np.maximum(moment/np.maximum(column, 1.e-7) - z, 0.)
    column *= dz / (sun.z*DEPTHS[band][-1])
    a = np.radians(az + AZ_OFFSET)
    sideways = (np.cos(a)*sun.x - np.sin(a)*sun.y) / sun.z
    offset = rise * sideways / distance
    ix = np.arange(MAP_W, dtype=np.float32)[None,:] + offset/np.radians(az[0,1]-az[0,0])
    ix = np.clip(ix, 0., MAP_W-1.001)
    i = ix.astype(np.int32)
    j = np.arange(MAP_H)[:,None]
    slant = column[j,i] + (ix-i.astype(np.float32))*(column[j,i+1] - column[j,i])
    lost = -np.expm1(-slant)
    # Blue skylight returns to the mineral veil from the open sea.
    return 1. - lost[..., None]*np.array((.92, .68, .35), dtype=np.float32)


def _sample(profile, x, y):
    """Interpolate through the vertical section without wrapping its ends."""
    x = np.clip(x, 0., MAP_W-1.001)
    y = np.clip(y, 0., MAP_H-1.001)
    i, j = x.astype(np.int32), y.astype(np.int32)
    fx = (x - i.astype(np.float32))[..., None]
    fy = (y - j.astype(np.float32))[..., None]
    low = profile[j, i]*(1.-fx) + profile[j, i+1]*fx
    high = profile[j+1, i]*(1.-fx) + profile[j+1, i+1]*fx
    return low*(1.-fy) + high*fy


def _column(band, az, z, distance, tau, source, roll, height):
    """Approximate a finite path through the sheared mass, front to back."""
    profile = np.empty((MAP_H, MAP_W, 4), np.float32)
    profile[..., :3], profile[..., 3] = source, tau
    row = np.arange(MAP_H, dtype=np.float32)[:, None]
    col = np.arange(MAP_W, dtype=np.float32)[None, :]
    # Keep the wind-swept upper surface thin. The path broadens through the
    # folded section and becomes much longer in the mixed layer underneath.
    thickness = DEPTHS[band][-1]
    depth = thickness * np.clip(.98 + .25*np.sin((az-102.)*.33) + .23*roll, .4, 1.51)
    depth *= 1. - .86*ease(height, 1220., 2760.)
    if band == COASTAL:
        depth *= 1. + 1.45*bell(az, 110.7, 5.7)*ease(height, 2350., 2890.)
    depth *= 1. + 1.94*bell(az, 116.7, 3.32)*ease(height, 2630., 3300.)
    if band == MARINE:
        # Spread the near plume over a longer path at the leading edge
        # where it mixes with cooler sea air.
        depth *= 1. + .21*bell(az, 111., 3.88)*ease(height, 1630., 2690.)
    # Height changes along the ray by z/r. The ocean slopes at -r/R,
    # with a shallow .008 rise of the plume relative to the water.
    dh = (z/distance + distance/base.EARTH_R - .008) / (z[1, 0]-z[0, 0])
    dx = (.105 + .152*np.cos((az-113.)*.27)) / (1000.*(az[0, 1]-az[0, 0]))
    light = np.zeros_like(source)
    transmission = np.ones_like(tau)
    for step in range(PATH_SAMPLES):
        travel = ((step+.5)/PATH_SAMPLES - .5) * depth
        local = _sample(profile, col+travel*dx, row+travel*dh)
        opacity = -np.expm1(-local[..., 3]/PATH_SAMPLES)
        light += local[..., :3] * (transmission*opacity)[..., None]
        transmission *= 1.-opacity
    # Mix Shader needs the unassociated colour. It applies opacity once.
    opacity = 1. - transmission
    return opacity, light / np.maximum(opacity, 1.e-5)[..., None]


def _optics(band):
    az = BEARINGS[0] + np.arange(MAP_W, dtype=np.float32)[None, :] * (
        (BEARINGS[1]-BEARINGS[0])/(MAP_W-1))
    v = np.arange(MAP_H, dtype=np.float32)[:, None] / (MAP_H-1)
    x, y, z = _sheet(az, v, band)
    distance = np.hypot(x, y)
    # Use altitude above the curved ocean. Interpolate sag at radial knots.
    rings = np.linspace(distance.min()-1., distance.max()+1., 257)
    sag = np.interp(distance, rings, [base.sag(r, 0.) for r in rings])
    h = z - base.SEA_Z - sag.astype(np.float32)

    gen = np.random.default_rng(SEED + band)
    a, warped_h, roll, tatter = _turbulence(gen, az, h)
    if band == COASTAL:
        a, warped_h = _entrainment(a, warped_h)
    filaments = _filaments(gen, az, h, roll, tatter)
    tau, height = _plumes(band, a, warped_h, roll, tatter, filaments)
    tau *= .66 + .43*ease(x, base.DUST_START, 92000.)  # thickens to the east
    source = _scatter(x, y, z, a, height, roll, tatter, filaments, band)
    tau, source = _stratify(band, az, h, roll, tatter, filaments, tau, source)
    # Haze below the cap receives more skylight than direct sun. Vary the
    # amount with the height of the trade inversion over the water.
    if band == MARINE:
        mix = ease(az, 98., 109.) * ease(az, 126., 117.)
        mix = mix*ease(h + 104.*roll, 3590., 2660.)
        source *= 1. + mix[..., None]*np.array((-.29, -.02, .18), np.float32)
        # Wisps mix down into a deeper body of humid air. Keep this diffuse
        # and cool so that the detached streaks grade out into the Atlantic.
        base_haze = _patch(az, h + 142.*roll + 49.*tatter, (111.3, 9.7, 2930., 770.))
        humid = base_haze*(.090 + .046*np.tanh(.89*roll + .41*filaments))
        scatter = np.array((.162, .239, .343), np.float32)
        source += (scatter - source)*(humid/np.maximum(tau + humid, 1.e-6))[..., None]
        tau += humid
    else:
        # Stretched patches going clear along the exposed lip, separated
        # by quiet air. Foreshortening favours much longer horizontal scales.
        gen = np.random.default_rng(731004)
        crest = h + 69.*roll + 43.*tatter - 44.*(az-110.)
        wide = _eddies(gen, az/1.07, crest/194.)
        fine = _eddies(gen, az/.42 + .21*wide, crest/88. + .34*wide)
        exposure = (bell(az, 107., 5.4) + .91*bell(az, 114.3, 2.4))
        patch = exposure*bell(h, 3250., 574.)*np.tanh(.81*wide + .72*fine)
        tau *= 1. + .51*patch
        source *= 1. + .13*patch[..., None]
        lee = ease(h + 89.*roll + 44.*tatter, 3080., 2520.)*bell(az, 106.5, 3.1)
        source *= 1. + lee[..., None]*np.array((-.32, -.14, .16), np.float32)
    source *= _overburden(band, az, z, distance, tau)
    alpha, colour = _column(band, az, z, distance, tau, source, roll, height)

    # The last few hundred metres of the oblique path can resolve finer
    # striations. Keep the mixed foot and distant wings smooth.
    slope = SHEAR_CONTRAST * _shear(band, az, h, height, roll, tatter)
    thread = 0.
    if band == COASTAL:
        thread = SHEAR_CONTRAST * _inversion(az, h, roll, tatter)
    # In the thickest paths, attenuation in front of the exposed side
    # of a fold limits how much extra light reaches the camera.
    relief = .288*slope + .65*thread
    relief *= 1. - .68*ease(alpha, .36, .76)*ease(relief, 0., .34)
    colour *= (1. + relief)[..., None]
    alpha = np.clip(alpha*(1. + .294*slope + .48*thread), 0., .75)

    # Fade towards the horizon and down into SEA. Leave transparent margins
    # around all four edges even in oblique reflections.
    dip = np.degrees(np.arctan2(-z, distance))
    alpha *= ease(dip, base.DIP_DEG+.2, base.DIP_DEG+1.23)
    alpha *= ease(az, BEARINGS[0]+1., 101.) * ease(az, BEARINGS[1]-1., 145.)
    alpha *= ease(v, .025, .42) * ease(v, .98, .79)
    result = np.empty((MAP_H, MAP_W, 4), dtype=np.float32)
    result[..., :3], result[..., 3] = colour, alpha
    return result


def _packed(name, values):
    """Store independent channels as a packed float image, with no file I/O."""
    h, w = values.shape[:2]
    image = bpy.data.images.new(name, w, h, alpha=True, float_buffer=True, is_data=True)
    image.file_format = 'OPEN_EXR'
    image.alpha_mode = 'CHANNEL_PACKED'
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(values.ravel())
    image.update()
    image.pack()
    if not image.packed_file:
        raise RuntimeError("DUST could not pack the scattering data")
    return image


def _material(band):
    suffix = DEPTHS[band][0]
    table = _packed('DUST_Integral_' + suffix, _optics(band))
    mat = bpy.data.materials.new('DUST_EMIT_' + suffix)
    mat.use_nodes = True
    mat.cycles.emission_sampling = 'NONE'
    tree = mat.node_tree
    tree.nodes.clear()

    def node(kind, title, x, y):
        n = tree.nodes.new('ShaderNode' + kind)
        n.name = 'DUST_' + title
        n.label = title
        n.location = (x, y)
        return n

    link = tree.links.new
    uv = node('UVMap', 'Fixed to the air', -1570, 210)
    uv.uv_map = 'DUST_Slice'
    wind = node('Attribute', 'Wind profile', -1570, -70)
    wind.attribute_name = 'DUST_Flow'
    advect = node('VectorMath', 'Advection', -1360, -70)
    advect.operation = 'SCALE'
    link(wind.outputs['Vector'], advect.inputs[0])
    # Backtrack from a point in the plume to its source at the S2 gap.
    # A signed time on the scene clock maintains continuity across the cut.
    seconds = advect.inputs['Scale']
    for c in (-48., 560.):
        seconds.default_value = (base.CUES['gap'] - c) / base.FPS
        seconds.keyframe_insert('default_value', frame=c)
    base.linear(tree)
    base.flight_keys(tree).name = 'DUST_Advection_' + suffix
    origin = node('VectorMath', 'Wind upstream', -1110, 100)
    origin.operation = 'ADD'
    link(uv.outputs['UV'], origin.inputs[0])
    link(advect.outputs[0], origin.inputs[1])
    tex = node('TexImage', 'Scattering integral', -850, 100)
    tex.image = table
    tex.extension = 'EXTEND'
    tex.interpolation = 'Cubic'
    link(origin.outputs[0], tex.inputs[0])
    alpha = node('Math', 'Extinction', -560, 300)
    alpha.operation = 'MULTIPLY'
    alpha.inputs[1].default_value = EXTINCTION
    alpha.use_clamp = True
    link(tex.outputs['Alpha'], alpha.inputs[0])
    light = node('Emission', 'Daylight', -210, -120)
    link(tex.outputs['Color'], light.inputs[0])
    light.inputs[1].default_value = LIGHT
    through = node('BsdfTransparent', 'Clear', -60, 180)
    # Preferential extinction of short waves along the longest paths.
    # Transparent closure already carries 1-alpha. Apply the remaining
    # chromatic loss only to light coming through the suspended dust.
    tint = node('MixRGB', 'Blue extinction', -311, 430)
    tint.inputs[1].default_value = (1., 1., 1., 1.)
    tint.inputs[2].default_value = FILTER
    link(alpha.outputs[0], tint.inputs[0])
    link(tint.outputs[0], through.inputs[0])
    mix = node('MixShader', 'Radiance through dust', 180, 120)
    link(alpha.outputs[0], mix.inputs[0])
    link(through.outputs[0], mix.inputs[1])
    link(light.outputs[0], mix.inputs[2])
    out = node('OutputMaterial', 'Observed light', 426, 120)
    link(mix.outputs[0], out.inputs[0])
    return mat


def _arc(collection, band):
    name = 'DUST_' + DEPTHS[band][0]
    nx, ny = ARC_STEPS, HEIGHT_STEPS
    az = np.linspace(*BEARINGS, nx+1)[None, :]
    v = np.linspace(0., 1., ny+1)[:, None]
    x, y, z = _sheet(az, v, band)
    vertices = list(zip(x.ravel(), y.ravel(), np.broadcast_to(z, x.shape).ravel()))
    faces = [(k, k+1, k+nx+2, k+nx+1)
             for j in range(ny) for k in range(j*(nx+1), j*(nx+1)+nx)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    uv = mesh.uv_layers.new(name='DUST_Slice')
    for loop in mesh.loops:
        j, i = divmod(loop.vertex_index, nx+1)
        uv.data[loop.index].uv = ((.5+i*(MAP_W-1)/nx)/MAP_W, (.5+j*(MAP_H-1)/ny)/MAP_H)
    # Project local wind onto the bowed arc, in texture coordinates per
    # second. Low trade wind from 030, veering easterly with height. The
    # differential is only metres per second beside the jet's 350 m/s.
    radius2 = x*x+y*y
    height = z - base.SEA_Z + radius2/(2.*base.EARTH_R)
    shear = ease(height, 1980., 3590.)
    east = -5.1 - 15.8*shear
    north = -8.83 - 6.5*shear
    da = (east*y - north*x) / radius2
    flow = np.zeros((ny+1, nx+1, 3), dtype=np.float32)
    flow[..., 0] = da * (MAP_W-1)/MAP_W / np.radians(BEARINGS[1]-BEARINGS[0])
    attrib = mesh.attributes.new('DUST_Flow', 'FLOAT_VECTOR', 'POINT')
    attrib.data.foreach_set('vector', flow.ravel())
    mesh.materials.append(_material(band))

    ob = bpy.data.objects.new(name, mesh)
    collection.objects.link(ob)
    ob.parent = base.air()  # All 350 m/s of lateral drift and 18 m/s of climb.
    ob.visible_diffuse = ob.visible_shadow = ob.visible_volume_scatter = False
    ob.visible_transmission = False


def build():
    collection = bpy.data.collections.new('DUST')
    bpy.context.scene.collection.children.link(collection)
    for band in range(len(DEPTHS)):
        _arc(collection, band)
