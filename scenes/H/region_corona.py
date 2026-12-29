"""H / CORONA. Substructure on the shared, stationary white-light corona.

Coordinates within Hsun.corona are north-up with east to the left. Angles here
are counter-clockwise from west. h is altitude above the Sun in solar radii.
The fixed polar grid stores the broad continuum. The finer density ratios live
in a packed, log-spaced lookup on this same surface, behind the shared occultor.
The animated part is local contrast and the exposure of the far streamers only.

Tuning in order of scale
    large_scale and the inherited Hsun.radiance control the profile.
    helmet_splits, outer_sheets and plumes resolve the extended white rays.
    northern_ray, root_strands and LOOPS shape the flow near third contact.
    hydrogen integrates the basal layer, tufts and spur behind the Moon.
    closed_sheets overlaps four small arcades under the western brush.
    WASH sets a radius in R, FALLOFF a fractional loss far from the limb.
    Use base.hkey for both. All other fields are invariant in solar space.
"""
import math
import numpy as np
import bpy
import base

TAU = 2 * math.pi
C3 = base.CONTACT_ANGLE + math.radians(base.NORTH)
RPIX = base.solar_pixels('S3')
SEED_RAYS, SEED_HYDROGEN = 730630, 120730
# Sampling of the density ratio. Each angular sample is 0.75 S3 pixel at r=1.
NA, NR = 12288, 432
SCALE_H, OUTER_H, INNER_H = .039, 1.98, -.0025
GUARD = 3
N_SHARED = 1536
# North-up degrees, drift in degrees, scale, depletion.
CHANNELS = ((9, 1, 3.4, .25), (-20, 9, 3.2, .38), (-62, 16, 4.8, .22),
            (49, -8.2, 2.2, .32), (71, -4, 3., .21))
SCOOPS = ((62, -5, 1.7, .055), (43, -12, 3.9, .15), (-115, -18, 3., .14))
# Shared narrowing brushes, from shared.eclipse. The first three split.
BRUSH_ENDS = ((18, 9, .66), (-41, 30, .58), (-6, 0, .77), (-54, 26, 1.5))
FEET = ((24, .29, 5.8), (-46, -.14, 5.1))
SCALLOPS = ((32, -3, .21), (-35, 16, .19))
# Root relative to C3 in radians, lean, fork height, reach, contrast.
FORKS = ((-.209, -.28, .058, .37, .47), (.013, -.173, .039, .36, .37),
         (.124, -.11, .032, .26, .43))
SPLITS = ((-.321, -.35), (-.217, -.28), (-.058, -.233), (.019, -.19), (.194, -.085))
# Small arcades at the bases of existing structures. Offset from C3 in radians,
# half width, altitude, lean and relative excess.
LOOPS = ((-.267, .037, .061, -.55, .48), (.154, .019, .038, .22, .26),
         (-.102, .014, .028, -.21, .22))
CUSPS = ((-.89,.122,.38,.14,.27), (-.51,.108,.31,-.1,.30),
         (-.255,.083,.174,.071,.22), (.253,.061,.26,-.10,.24), (.725,.116,.27,-.14,.22))
# Hydrogen irregularities in arc length (at the S3 scale) from C3.
KNOTS = ((-344, 6, 11), (-122, 5, 13), (51, 9, 6.8), (281, 4, 10))
DROPOUTS = ((-235, 40), (138, 21), (315, 31))
SPUR = -144
# Field-aligned tufts from a thin base, seen in projection. Longitude in
# S3 pixels, spread, length multiplier and drift at the foot. Most spicules
# remain hidden behind the Moon. A few taller tufts reach clear of the lip.
JETS = ((-424,22,1.42,.8),(-374,12,1.4,.42),(-285,16,1.22,.53),(-175,11,1.37,-.4),
        (-105,16,1.21,-.69),(13,8,1.38,-.32),(87,11,1.20,-.54),
        (204,20,.67,.23),(266,9,.98,.75),(392,16,1.4,-.36))
# Slender clumps of hydrogen near the two smaller bright condensations.
# Arc distance, height, half spread, inclination, optical depth.
CLUMPS = ((216,12.4,9.,-.59,2.9), (277,16.,5.,.22,1.3))
# Families containing a handful of resolved rays. Each row is a projected
# sheet with a small opening angle. Foot relative
# to C3, bend over the low corona, slope change, spread, divergence,
# length, excess, number of strands.
FAMILIES = (
    (-.795,  .17,  -.33, .043,  .32, .67, .12, 6),
    (-.529, -.31,   .18, .042, -.78, .47, .18, 8),
    (-.444, -.45,   .22, .014,  .56, .71, .15, 5),
    (-.362, -.49,   .28, .035, 1.01, .24, .27, 7),
    (-.206, -.246, -.31, .018,  .33, .36, .25, 8),
    (-.082, -.084, -.25, .025, 1.50, .22, .23, 4),
    ( .003, -.245, -.082, .022,  .72, .37, .13, 7),
    ( .096, -.16,   .27, .031, -.25, .34, .20, 4),
    ( .232, -.23,  -.10, .024, 1.40, .40, .18, 8),
    ( .354, -.13,   .11, .046, -.45, .68, .16, 8),
    ( .396, -.02,  -.12, .009, 1.22, .34, .24, 5),
    ( .590,  .18,  -.31, .025,  .75, .19, .18, 4),
    ( .863,  .252, -.06, .044,  .71, .48, .16, 8),
)
SEED_FAMILIES = 376
SEED_SPICULES = 1207
# Closed flux seen obliquely against the broad west brush. Longitude, half
# width, height and shear all in solar coordinates, then relative contrast.
WEST_SHEETS = ((-.253,.174,.29,.26,.21), (.219,.146,.23,-.42,.31),
               (.469,.112,.17,-.16,.19))
# The visible parts of the northern plumes are split by much fainter
# inclined veils. Longitude from the contact, drift, width,
# depth at the strongest part and height of the under-dense region.
FLUTES = ((-.092,-.144,.046,.49,.112), (.082,-.07,.034,.61,.18),
          (.343,-.14,.052,.35,.206), (.49,-.17,.033,.39,.14),
          (.669,.063,.081,.41,.25), (.774,.085,.024,.36,.18))
# location, spread in pixels, count and mean inclination at the root
TUFTS = ((-480,32,10,-.44), (-366,20,18,.69), (-272,16,11,.41),
         (-161,27,21,-.36), (-47,19,12,-.64), (25,7,8,-.22),
         (81,15,13,-.39), (208,28,21,.28), (270,11,16,.66),
         (399,23,19,.24), (469,32,14,-.39))
# Azimuth from C3 (rad), effective depth and magnetic strength for open fans.
# Opposite polarities allow adjacent tufts to first open, then bunch together.
POLES = ((-.94, .103, .068), (-.734,.116,-.071),(-.46,.064,.053),
         (-.32,.047,-.023), (-.249,.034,.022), (-.183,.052,.031),
         (-.083,.025,-.011), (-.032,.036,.028), (.048,.031,.016),
         (.163,.069,-.031), (.24,.052,.040), (.38,.049,-.02),
         (.477,.063,.041), (.613,.097,.023), (.895,.14,-.067))


# South polar crown and the shaded border of the eastern fan. Azimuth,
# inclination, divergence and extent of each small plume (radians and R).
SOUTH = ((-130.,-.48,.78,.45), (-122.,-.51,.95,.69), (-119.,-.47,.38,.84),
         (-101.,-.21,.79,.37),(-85.,.06,1.10,.42), (-73.,.24,.73,.49))
# Radius of the low-contrast patch and peak fractional loss in faint veils.
WASH = ((1,0), (base.C3-1,0), (base.C3,.008), (295,.021), (309,.042),
        (337,.081), (354,.108), (393,.146), (450,.18), (532,.19), (615,.204))
FALLOFF = ((1,0), (base.C3,0), (337,.014), (393,.05), (421,.094),
           (435,.154), (449,.249), (477,.466), (505,.642), (532,.721), (615,.78))


def clip(x):
    return np.clip(x, 0., 1.)


def ease(x):
    x = clip(x)
    return x*x*(3. - 2.*x)


def gau(x):
    return np.exp(-x*x)


def periodic(phase, knots):
    """Interpolate random knots on a closed ring. Phase measured in radians."""
    u = phase * (len(knots) / TAU)
    i = np.floor(u).astype('i')
    f = u - i.astype(u.dtype)
    f *= f * (3 - 2*f)
    i %= len(knots)
    return knots[i] * (1 - f) + knots[(i + 1) % len(knots)] * f


def noise(phase, n, seed, stream=SEED_RAYS):
    rng = np.random.default_rng([stream, seed])
    return periodic(phase, rng.standard_normal(n).astype('f'))


def blur_ring(x, n):
    for j in range(n):
        x = .5*x + .25*(np.roll(x, -1, axis=1) + np.roll(x, 1, axis=1))
    return x


def continuum(mesh):
    """Unmix the two spectra at original vertices, retaining the shared flow,
    its precise angular orientation, and even the old hydrogen height envelope.
    """
    xyz = np.empty(3*len(mesh.vertices), 'f')
    rgb = np.empty_like(xyz)
    mesh.vertices.foreach_get('co', xyz)
    mesh.attributes[base.SUN+'.radiance'].data.foreach_get('vector', rgb)
    xyz = xyz.reshape(-1, N_SHARED, 3)
    rgb = rgb.reshape(xyz.shape)
    h = xyz[:, :1, 0].copy() - 1.
    a = (np.arange(N_SHARED, dtype='f') * (TAU/N_SHARED))[None,:]
    height = np.maximum(h,0.)
    w = np.exp(-4*height)
    cr, cg, cb = .84+.16*w, .933+.026*w, 1.-.063*w
    cold = (.62*rgb[:,:,1] - .003*rgb[:,:,0]) / (.62*cg - .003*cr)
    warm = (rgb[:,:,0] - cr*cold) / .62
    original = cold + warm
    # Width, as if fully uncovered, in S3 pixels. Sampled every .002 R.
    pink = clip(warm / np.maximum(original, 1e-12))
    crown = np.sum(pink[2:11],axis=0) * (.002*RPIX)
    # Ease sharp facets in the inherited point field before resolving the hairs.
    soft = blur_ring(original, 6)
    bright = .26*original + .74*soft
    # In the outer grid the plume can traverse a whole cell between two
    # radii. Keep the pedestal here and resolve its thin ridges further below.
    broad = blur_ring(soft, 19)
    bright += .61*ease((height-.16)/.47)*(broad-bright)
    bright *= large_scale(a,height)
    bright /= (1.+(bright/26.)**4)**.25
    # A very slight gradient in colour temperature near the polar holes,
    # cool in the empty channels, warmer over the densest helmet bases.
    polar = .044*np.sin(a)**2*(1.-np.exp(-h*14))
    white = np.stack((cr-polar, cg-polar*.1, cb+polar),axis=-1)*bright[...,None]
    # Flatter local continuum exposed through the rising veiling light.
    quiet = blur_ring(white, 22)
    return a, h, white, quiet, crown


def large_scale(a,h):
    """Model the dark cavities and soften four outer ends in the common grid."""
    flow = 1. - np.exp(-1.5*h)
    d = np.degrees(a)
    def dist(center):
        return (d-center+180) % 360 - 180
    gain = 1.-.035*np.exp(-9*h)
    # A little less column depth between the two bright bases in the west.
    # Preserve room for the returning point on the shoulder of the negative.
    gain = gain*(1.-.176*gau(dist(14+5*flow)/29.)*gau(h/.224))
    # Leave room for the eye to go to the chromosphere. Less depth in the
    # nearest sheet under the big west brush, particularly on the trailing
    # side of its foot. The distant tapered spine stays at full intensity.
    west = gau(dist(20.-6.*flow)/37.)
    gain *= 1.-.254*west*gau((h-.057)/.22)
    gain *= 1.-.105*gau(dist(57.-5.*flow)/19.)*gau(h/.092)
    for angle, delta, width, depth in CHANNELS:
        x = dist(angle+delta*flow) / width
        gain = gain*(1.-depth*gau(x)*ease(h/.12))
    for angle, delta, width, low in SCOOPS:
        x = dist(angle+delta*flow)/width
        gain *= 1.-.38*gau(x)*ease((h-low+.07)/.17)*gau(h/.72)
    for angle, offset, width in FEET:
        x = dist(angle+offset*10*flow)/width
        gain *= 1.+offset*gau(x-1.1*flow)*gau((h-.09)/.22)
    for angle, drift, low in SCALLOPS:
        x = dist(angle+drift*flow)
        arch = low+.047*np.cos(x*1.25)+.019*np.sin(x*2.65)
        gain *= 1.-.38*gau(x/5.2)*ease((h-arch)/.11)*gau(h/.76)
    for i,(angle,shift,width) in enumerate(BRUSH_ENDS):
        x = dist(angle+shift*flow) / width
        gain *= 1.-.31*gau(x/1.62)*ease((h-.48-i*.05)/1.05)
    return gain


def helmet_splits(a,h):
    """Fine density on the three long western streaks. Distinct opening
    angles, slightly different depths. Keep the eastern fan relatively quiet.
    """
    flow = 1.-np.exp(-1.5*h)
    def distance(i):
        angle, shift, width = BRUSH_ENDS[i]
        d = (a-np.radians(angle+shift*flow)+np.pi) % TAU - np.pi
        return d/np.radians(width)
    # Upper western taper. The brightest fold is separated at the base.
    u = distance(0) + .71*gau((h-.51)/.26) - .29*flow
    amp = ease((h-.08)/.44)*gau(h/1.44)
    core = .33*gau(u/(.97-.61*flow)) + .115*gau((u-1.7*np.exp(-2.1*h))/.32)
    hollow = .16*gau((u+1.03)/.83)
    result = amp*(core-hollow+.032*noise(u,15,55)*gau(u/3.))
    # Low western brush. A gently bowed curtain seen almost edge on.
    u = distance(1) - .93*np.sin(3.3*h+.91)
    amp = ease((h-.07)/.25)*gau(h/1.04)
    core = .24*gau(u/.55)+.11*gau((u+2.-1.52*flow)/.34)
    result += amp*(core-.12*gau((u-.97)/1.26)+.043*noise(u*.14,73,56)*gau(u/3.6))
    # Fainter equatorial split. It has opened up considerably further out.
    u = distance(2) - .23*flow
    amp = ease(h/.23)*gau((h-.18)/.66)
    branch = .12*gau((u-1.15*flow)/.63) + .21*gau((u+.23*flow)/.39)
    result += amp*(branch-.099*gau((u+.91)/.67)+.028*noise(u*.15,72,57)*gau(u/2.8))
    # The ribbons converge out of the wide shoulders at different
    # heights. The soft far walls remain visible through the darker
    # seams. All four stay registered with the shared brush axes.
    for i,(spread,reach,bias,fold) in enumerate(((5.4,.88,-.91,.54),
                                                 (6.7,.61,1.18,.66),
                                                 (3.8,.59,1.42,.34),
                                                 (3.6,.46,-.74,.53))):
        extent = gau((h-fold)/reach)
        w = 1.+(spread-1.)*gau((h-.16)/reach)
        q = distance(i)/w-bias*gau((h-fold)/(.82*reach))
        rim = (.22,.24,.19,.095)[i]*gau(q/(.21,.29,.15,.39)[i])
        gap = (.165,.21,.14,.073)[i]*gau((q+.46)/(.28,.32,.49,.56)[i])
        wavering = noise(q,34,388+i)+.78*noise(q+.22*h,86,393+i)
        vane = (.082,.115,.089,.063)[i]*wavering*gau(q/1.38)
        result += extent*ease((h-.17)/.31)*(rim-gap+vane)
    return result


def outer_sheets(a,h):
    """In the west the long rays point down in S4. Vary the projected depth
    across each one. Keep the three bright shared axes and the lobes between.
    These scale lengths are well outside the much smaller limb structures.
    """
    d = np.where(a>np.pi, a-TAU, a)
    t = 1.-np.exp(-1.5*h)
    # The long taper, seen edge on. The bright wall comes into view later
    # than the broad base. Folds on the far wall stay softer and dimmer.
    w = .203-.168*ease((h-.28)/.98)
    x = (d-np.radians(25.+2*t))/w
    upper = (.24*gau((x-.11)/.56) - .37*gau((x-.85)/.39)
             + .25*gau((x+.52)/.17) + .094*noise(x,28,290)*gau(x))
    upper *= gau((h-.53)/.55)
    # A bright fold converges across this larger structure. Its far side
    # is almost lost by the time the main crest becomes visible.
    curl = x-.39+.49*ease((h-.32)/.65)
    upper += (.19*gau(curl/.075)+.13*gau((curl-.15)/.19))*gau((h-.57)/.34)
    # Two adjacent veils converge toward the low, swept-back thread.
    y = d-np.radians(-41.+30*t)
    ribbon = y-.043*gau((h-.55)/.32)+.014
    wake = (.44*gau(ribbon/.018) + .18*gau((ribbon+.018)/.006)
            - .28*gau((y+.056)/.032) + .13*noise(ribbon,251,291)*gau(y/.084))
    wake *= gau((h-.49)/.58)
    # Broad equatorial brush with one short, blunt end. Across this gap the
    # finest thread is visible for much further than its parent envelope.
    v = d+math.radians(6.)
    gap = .12+.23*gau((v+.035)/.069)
    equator = (.24*gau((v-.037)/.068)*gau((h-.37)/.19)
               - gap*gau(v/.14)*ease((h-.36)/.46)
               + .15*gau((v+.011*gau((h-.38)/.24))/.0072)*gau((h-.53)/.42))
    return (upper+wake+equator)*ease((h-.11)/.26)*ease((1.68-h)/.57)*ease((.776-d)/.108)


def plumes(a,h):
    """Density along several overlapping bundles. Different perspective depths
    have different inclinations. Resonant streaks turn gradually over the ends
    of the larger helmets. The east fan stays much softer than either pole.
    """
    flow = 1.-np.exp(-1.5*h)
    f = a + (.29*np.sin(2*a+.12)+.098*np.sin(5*a-.8))*flow
    north = np.sin(a)**2
    # A dominant plane per sector. More diffuse filaments in depth.
    cross = .042*noise(a, 58, 13)*h*np.exp(-7*h)
    u = f + cross + .017*noise(a,19,14)*flow
    v = a + (.17*np.sin(a+.66)+.026*noise(a,32,15))*flow
    w = a - (.112+.047*np.cos(a)) * np.log1p(h)
    close = np.exp(-h*5.3)
    trace = clip(.46+.23*noise(f,59,22)+.21*noise(a,23,23))
    filament = (.084*noise(u,935,1)+.072*noise(u,2430,2)
                +.04*noise(u,4770,3)+.042*noise(v,605,4)
                +.029*noise(v,1300,5)+.029*noise(w,1352,6))
    filament += close*(.055*noise(u,3806,7)+.024*noise(w,3842,8))
    filament *= trace*(.46+.61*north)*(.34+.64*np.exp(-2.*h))
    # A much shorter, softer field of unresolved roots.
    filament += (.053*noise(w,655,9)+.043*noise(v,339,10))*np.exp(-5.7*h)*north
    return filament


def equatorial_roots(a,h):
    """Striations flowing into the western helmet in the left edge of S3.
    Follow its bowed cavity walls and taper into a single soft brush in S4.
    """
    d = np.where(a>np.pi,a-TAU,a)
    # Phase surfaces in the field of two opposite buried sources.
    r = d+.09+.042*np.exp(-h*8.)-.046*ease(h/.46)
    y = h+.086
    inner = np.arctan2(r+.123,y)-np.arctan2(r-.123,y)
    outer = np.arctan2(r+.183,y)-np.arctan2(r-.19,y)
    # The arcade rises in front of a broader, lower-density sheet.
    leg = r * (.87+.28*h+3.4*h*h)+.15*h*np.exp(-7.*h)
    lobe = (.37+.23*np.sin(inner*6+.3))*ease(np.abs(r)/.106)
    threads = (.106*noise(inner,104,147)+.067*noise(inner,291,148)
               +.049*noise(outer,158,149))
    folds = .063*noise(leg,515,150)+.042*noise(leg,1603,151)
    folds += .058*noise(leg-.037*h,1617,152)*gau((r-.099)/.183)
    peak = .18*gau((leg-.158)/.009) - .10*gau((leg+.056)/.028)
    field = (lobe*threads+folds+peak)*ease((.53-np.abs(d))/.33)*gau(h/.38)
    for i,(off,width,alt,slant,power) in enumerate(WEST_SHEETS):
        x = (d-off-slant*h)/width
        y = .18+h/alt
        # Each shell is an extended curtain. The side seen edge on resolves
        # into fine ribbons, the opposite side dissolves into the continuum.
        psi = np.arctan2(x+1,y)-np.arctan2(x-1,y)
        psi += (.13-.055*i)*x*gau(x*.74)
        limb = .55-.39*np.tanh(x*(-1 if i==1 else 1))
        envelope = gau((psi-1.46)/.29)*limb
        veins = (.52*noise(psi,109,200+i)+.29*noise(psi,256,203+i)
                 +.11*noise(psi+.075*x,372,206+i))
        density = envelope*(.97+veins)-1.05*gau((psi-1.93)/.44)
        if i == 1:
            # Oblique bright ribbons across one end of the dimmer cavity.
            surface = psi-.14*x+.078*gau((x+.46)/.4)
            ridge = .73*gau((surface-1.51)/.034)+.39*gau((surface-1.58)/.058)
            density += .39*ridge*gau((x-.53)/.46)-.4*gau((x+.29)/.57)*gau((y-.84)/.36)
        field += power*density*gau((y-.89)/.77)*gau(x/1.78)*ease((.773-np.abs(d))/.108)
    return field


# Four small arcades in the western streamer bases. Azimuth, horizontal
# and vertical scale, lean, side showing the front leg and optical depth.
LOW_LOOPS = ((-.024,.083,.14,-.37,-1,.29),(.184,.103,.211,-.39,1,.34),
             (.426,.048,.141,.07,1,.24),(.603,.067,.104,-.32,-1,.29))


def closed_sheets(a,h):
    """The open rays are seen through low closed field lines at the
    equator. Three scales of density along the same field. Locally a narrow
    fold turns edge-on, revealing the front leg over the fainter return.
    """
    d = np.where(a>np.pi,a-TAU,a)
    total = np.zeros(np.broadcast(a,h).shape,'f')
    for i,(off,width,alt,tilt,side,power) in enumerate(LOW_LOOPS):
        t = h/alt
        x = (d-off-tilt*h)/width
        y = t+.126
        # Fan at the near foot, converging a little towards the crown.
        u = side*x*(1.14-.26*gau((t-.53)/.46)) + (.18-.046*i)*t*t
        psi = np.arctan2(u+1.02,y)-np.arctan2(u-.91,y)
        psi += (.14-.068*i)*u*gau(u*.89)+.083*gau((u+.45)/.46)*gau((t-.74)/.39)
        if i == 1:
            # Flatten the trailing shoulder where the overlying open
            # field displaces the lower loop. Only one leg is edge-on.
            psi -= .113*gau((u+.21)/.53)*gau((t-.84)/.51)
        horizon = .61+.16*i
        near = gau((u-horizon)/1.01) * gau((t-.55)/.76)
        far = .47*gau((u+.82)/.75)*gau((t-.38)/.53)
        crest = (1.29,1.39,1.52,1.24)[i]
        # Angles subtended by the two buried magnetic poles index the
        # adjacent nested shells. Select only part of each line in depth.
        core = psi-crest
        strand = .32*noise(psi,67,360+i)+.24*noise(psi,161,365+i)
        strand += .22*noise(psi-.07*u,89,370+i)
        body = (.63+strand)*gau(core/.27)
        line = gau((core+.052)/.039) + .4*gau((core-.091+.058*u)/.065)
        glancing = gau((u-.64)/.62)*gau((t-.80)/.65)
        sheath = (near+far)*body+.54*glancing*line
        shadow = gau((u+.027)/.74)*gau((t-.45)/.46)
        lane = gau((core-.38+.082*u)/.12)*gau((u-.63)/.61)
        if i == 1:
            sheath *= .16+.93*ease((u+.19)/.96)
            shadow *= .92-.71*gau((u+.4)/.49)
        total += power*(sheath-1.24*shadow-.39*lane)
    return total*ease((.77-np.abs(d))/.112)*ease((.39-h)/.144)


# Oblique sheets seen tangent to the line of sight. North-up longitude,
# starting and limiting slope, bend height, projected spread, divergence,
# strongest height, reach, contrast. Narrow seams disappear into a
# diffuse back wall within a fraction of a solar radius.
TANGENTS = (
    (-.085, .44,-.19,.094,.042, .4,.131,.110,.30),
    ( .024,-.33, .11,.096,.013, .8,.178,.112,.32),
    ( .077, .76,-.43,.085,.028,-.6,.146,.117,.48),
    ( .203,-.92, .06,.065,.011, .7,.116,.072,.37),
    ( .253, .12,-.29,.142,.036, .2,.193,.091,.245),
    ( .369,-.74,-.09,.104,.023,-.3,.162,.092,.32),
    ( .533,-.47, .29,.073,.029, .6,.092,.083,.33),
    ( .758,-.64, .14,.065,.013, .9,.128,.093,.22),
    (1.202, .26,-.47,.131,.024, .8,.147,.119,.28),
    (1.477, .43,-.12,.093,.036,1.4,.107,.134,.28),
    (1.695,-.17, .22,.082,.017, .8,.176,.121,.31),
    (1.731, .12, .42,.126,.030, .1,.232,.123,.31),
    (1.896,-.32, .26,.171,.029, .6,.113,.143,.26),
    (2.035, .61, .14,.093,.051,-.4,.176,.135,.28),
)


def projected_sheets(s,h):
    """Integrate the changing lean of each packet. The bright caustic
    along one side is narrower than the diffuse side. The trough beyond
    it belongs to the same sheet, so it turns with the strands."""
    out = np.zeros(np.broadcast(s,h).shape,'f')
    if h[0,0] >= .55:
        return out
    for i,(a,lo,hi,k,width,div,peak,reach,power) in enumerate(TANGENTS):
        t = 1.-np.exp(-h/k)
        centre = a + hi*h + (lo-hi)*k*t
        half = width*(1.+div*t)
        # Keep the extra calculation local to the projected strip.
        first,last = np.searchsorted(s[0], (np.min(centre-4.5*half), np.max(centre+4.5*half)))
        span = slice(first,last)
        q = (s[:,span]-centre)/half
        if i in (0,2,5,6,8,10,13):
            q = -q
        phase = q + .15*t*gau(q) - .31*h
        overlap = .72+.28*noise(phase+.9*h,8,417+i)
        wisps = (.39*noise(phase,42,437+i)+.21*noise(phase,91,457+i))
        spine = gau((phase+.12)/.099)+.39*gau((phase+.32+.34*h)/.18)
        body = gau(q/.93)*(.35+wisps) + .67*spine*overlap
        trough = gau((q-.99)/.71) * (.74-.14*noise(q,14,477+i))
        # The broad western sheet crosses this one in projection,
        # obscuring the seam for part of its length.
        if i == 4:
            body *= .67-.42*gau((h-.211)/.035)
            trough *= .28
        out[:,span] += power*(body-trough)*gau((h-peak)/reach)
    return out*ease((.55-h)/.122)


def far_pole(a,h):
    """Fainter polar plume on the other side, feathered in scattered light."""
    shift = 1.-np.exp(-1.5*h)
    scatter = np.zeros(np.broadcast(a,h).shape,'f')
    for i,(foot,lean,spread,reach) in enumerate(SOUTH):
        q = a - (TAU+math.radians(foot)+lean*shift/1.5)
        fan = q/(1+spread*h)
        width = .021 if i != 2 else .009+.006*gau(h/.26)
        power = (.16 if i != 2 else .24)*gau(h/reach)*(.54+.46*ease(h/.34))
        small = .43*noise(fan,851,75+i)+.39*noise(fan,269,67+i)
        wing = .013+.017*gau((h-.063)/reach)
        tip = gau(fan/width) + .41*gau((fan+wing)/(.005+.003*h))
        scatter += power*(tip-.51*gau((fan-.036)/.023)+gau(fan/.063)*small)
    return scatter


def eastern_fan(a,h):
    """Veils behind the broad eastern helmet, less radial than in the holes."""
    f = 1.-np.exp(-1.8*h)
    d = a-math.pi
    gathered = d*(1+.76*f)+.078*f*np.sin(6*d+.17)
    shreds = .048*noise(gathered,413,84)+.092*noise(gathered,121,85)
    current = np.arctan2(d+.11,h+.36)
    # One darker fold above its illuminated foot, downstream from the large
    # cavity. Leave the bright rim of the shared loop exposed in places.
    rim = .28+.24*gau((d-.106)/.35)+.081*current
    brush = gau((d-.17)/.33)*(.91*gau((h-rim)/.05)-1.4*gau((h-rim+.12)/.084))
    # A second faint sheet lies obliquely across the upper arch, diffusing
    # its crest on the side toward the pole.
    lip = d+.214-.187*f-.081*gau((h-.32)/.23)
    mantle = (.19*gau(lip/.195) - .24*gau((lip+.215)/.077)
              + .11*noise(lip,78,292)*gau(lip/.21))*gau((h-.47)/.38)
    # Keep the broad fan, and a softer set of streamers at the boundary
    # with the polar rays. One dense inner tongue dissolves early.
    split = d+.442-.18*f
    dark = -.34*gau(split/.081)*gau((h-.35)/.29)
    lip = split+.14-.056*gau((h-.28)/.33)
    rays = (.21*gau(lip/.035)+.08*noise(lip,398,398)*gau(lip/.09))*gau((h-.17)/.39)
    layers = (.15*brush+shreds*gau(h/.81)+mantle)*gau(d/.53)+dark+rays
    # The broad eastern veil resolves into a few overlapping curtains
    # above the Moon in S4. A near fold peels off one edge of the
    # illuminated base and merges back into the upper fan. The far edge
    # faces us more directly and stays diffuse like the 1973 plate.
    bend = (1.-np.exp(-4.1*h))/4.1
    for i,(foot,tilt,drift,width,crest,power) in enumerate((
            (-.326,.35,-.044,.062,.36,.22),(-.107,-.052,.17,.107,.54,.21),
            ( .064,-.28,.082,.052,.28,.26),( .244,.019,-.135,.089,.41,.146),
            ( .377,-.42,.065,.089,.34,.19))):
        centre = foot+tilt*bend+drift*(h-bend)
        w = width*(1.+(.69,-.27,1.2,-.46,.34)[i]*f)
        q = (d-centre)/w
        if i in (1,3):
            q = -q
        u = q + .18*gau((h-crest)/.24)
        depth = gau((h-crest)/(.24+.35*crest))
        seam = gau((u-.14)/.16) + .63*gau((u+.22-.27*f)/.082)
        gap = gau((q+.79)/.57)
        threads = .55*noise(q,31,530+i)+.39*noise(u,58,535+i)
        edge = (threads+.29)*gau(q/.95)+.89*seam-.94*gap
        layers += power*edge*depth
    return layers*ease((1.-np.abs(d))/.32)


def open_flux(s,h):
    """Height-dependent part of the flux function of a row of buried
    2D line sources, in locally unwrapped coordinates. Each phase labels one
    streamline. Effective current sheet depths in solar radii. Feet fixed.
    """
    phi = np.zeros(np.broadcast(s,h).shape,'f')
    for pole,depth,strength in POLES:
        x = s-pole
        phi += strength*(np.arctan2(x,h+depth) - np.arctan2(x,depth))
    return phi * np.exp(-h/.73)*ease((1.2-np.abs(s))/.25)


def root_strands(s,h,flux):
    """Sheets seen at different azimuths through the northern hole. Resolve a
    short, much finer component in the concentrated flux near the limb. Keep
    the long, hazy part of each sheet in the common continuum.
    """
    bend = (1.-np.exp(-2.6*h))/2.6
    lean = -.31*gau((s+.23)/.59)+.27*gau((s-.8)/.33)
    u = s + .69*flux - lean*bend
    # Weak fields behind the bright plumes emerge along a different plane.
    v = s + .21*flux - (.32*lean+.078)*h
    # Concentrations of rays and gaps have correlated sizes at the foot.
    cluster = ease(.48+.47*noise(u,88,211)+.19*noise(u,177,212))
    depth = .047+.174*cluster
    veil = .21+.84*cluster
    fine = (.112*noise(u,1567,213)+.109*noise(u,3367,214)
            +.062*noise(u,4798,215))
    second = .056*noise(v,787,216)+.051*noise(v,2280,217)
    taper = gau((h-.026)/depth)
    # Very short unresolved columns immediately above the spicules.
    baselets = (.082*noise(u,769,218)+.067*noise(v,3063,219))*gau(h/.061)
    # The low rays come in sheaves. In projection, the filaments on
    # the near wall of a sheaf cross the back wall and fade sooner.
    # Concentrate the sharpest ones in small patches just off contact.
    wall = s + .38*flux - lean*.48*bend + .042*bend
    mouth = ease(.20+.56*noise(wall,161,351)+.34*noise(wall,54,353))
    foot = noise(wall,1757,355) + .58*noise(wall,3202,357)
    fiber = .143*foot*mouth*gau((h-.044)/.098)
    return 1.13*veil*fine*taper + second*gau(h/.144) + baselets + fiber


def open_sheets(s,h,flux):
    """Folded density near the pole. Long dark channels give way to shorter
    bright threads where the front and back faces overlap along the ray.
    """
    t = 1.-np.exp(-3.*h)
    phase = s + .50*flux
    filaments = np.zeros_like(phase)
    for i,(off,drift,width,power,height) in enumerate(FLUTES):
        x = (phase - off - drift*t/3.)/(width*(.73+.71*t))
        low = gau((h-height*.76)/height)
        lip = (.94+.27*noise(phase-drift*t/3.,231,240+i))
        d = x + .09*gau((h-height*.81)/.082)
        # A delicate crest emerges on the brighter wall of each channel.
        strands = (.52*gau((d+1.23)/.133)+.69*gau((d+1.03)/.036)
                   +.34*gau((d+1.49)/.26))
        filaments += power*low*(lip*strands - gau(d/.81))
    return filaments


def thin_folds(a,h):
    """Shorter, partly resolved tangles at the transition between closed
    and open flux. Correlate density much further along a line than across.
    """
    f = (1.-np.exp(-2.3*h))/2.3
    s = a + f*(.31*np.sin(2*a)+.092*np.sin(5*a-.8))
    u = s + .0043*noise(s,96,267) + .0016*noise(s+1.3*h,77,273)
    # Intermittent knots of density in the same sheet fade separately with
    # height, modulating the narrow strands without sliding them sideways.
    cluster = ease(.55+.34*noise(s,54,263)+.21*noise(s+.66*h,71,266))
    brights = noise(u,1213,268)+.51*noise(u,1954,271)
    dim = noise(u+.021*h,2380,269)
    bright = brights*noise(s-.29*h,547,270) + dim*noise(s+.14*h,1278,272)
    depth = .133+.13*np.cos(a+.55)**2
    return (.032+.047*cluster)*bright*gau((h-.038)/depth)*(.32+.68*cluster)


def fan_sheets(s,h):
    """Near the high-latitude thread, follow discrete magnetic flux bundles.
    Use distinct column width, curvature, azimuth and visibility in depth.
    The wisps lead the eye to the small opening just above the foot.
    """
    detail = np.zeros(np.broadcast(s,h).shape, 'f')
    f = (1.-np.exp(-1.5*h))/1.5
    rng = np.random.default_rng(SEED_FAMILIES)
    for foot,angle,curl,spread,diverge,length,excess,count in FAMILIES:
        direction = foot + angle*f + curl*f*f
        spread_at_h = spread*(1.+diverge*f)
        d = s - direction
        # One edge folds gently away from the other, leaving a dark pocket.
        p = d / spread_at_h
        detail += excess*gau(h/(length*1.1))*(.56*gau(p)-.91*gau((p-1.64)/.91))
        for i in range(count):
            gap, slant = rng.normal(size=2)
            width = rng.uniform(.0010,.0038)
            stretch = rng.uniform(.46,1.65)
            reach = rng.uniform(.44,1.17)*length
            lum = rng.uniform(.39,1.21)*excess
            j = (d - spread_at_h*gap*.81 - slant*.021*f)/(width*(1.+stretch*h))
            light = gau((h-reach*.18)/(.72*reach))*lum
            detail += light*(.85*gau(j)+.22*gau(j/3.))
    return detail * ease((1.14-np.abs(s))/.16)


# Small bundles at different inclinations to the line of sight. Longitude
# and spread in rad, projected lean at the foot and at height, scale height,
# contrast, number of filaments. Only the short, visible part of each ray.
WISPS = ((-.382,.022,-.42,-.06,.116,.33,5),
         (-.265,.009,-.51,.11,.173,.44,4),
         (-.192,.020,-.12,-.41,.129,.315,7),
         (-.085,.011,-.28,.16,.086,.33,4),
         ( .050,.018,.04,-.27,.109,.27,3),
         ( .164,.016,-.41,-.09,.169,.35,4),
         ( .253,.019,-.02,-.37,.142,.38,6),
         ( .382,.041,.18,-.22,.195,.43,8),
         ( .630,.022,-.09,.31,.148,.34,3),
         ( .863,.031,.36,.08,.161,.30,5))


def fine_plumes(s,h,flux):
    """Short edge-on folds passing in front of the larger plumes. Their
    common root can be nearly hidden by a neighbouring long bright sheet.
    Sample the fine ridges above the resolving limit of the polar map.
    """
    rng = np.random.default_rng(1954)
    detail = np.zeros_like(flux)
    if h[0,0] >= .37:
        return detail
    for off,span,low,high,length,power,n in WISPS:
        fan = 1.-np.exp(-h/length)
        turn = high*h + (low-high)*length*fan
        left,right = np.searchsorted(s[0],(off-.29,off+.29))
        region = slice(left,right)
        f = s[:,region] - off - turn + .38*flux[:,region]
        for i in range(n):
            x0 = span*rng.uniform(-1.,1.)
            shift = rng.normal()*.027
            d = f - x0*(1.+.7*fan) - shift*h
            reach = length*rng.uniform(.44,1.13)
            peak = reach*rng.uniform(.14,.79)
            w = rng.uniform(.00087,.00176)*(1.+.72*fan)
            u = d/w
            profile = gau(u)+.23*gau(u/2.81)
            # Differentiate one margin when projected into a rarefaction.
            side = rng.choice((-1.,1.))
            profile -= rng.uniform(.16,.56)*gau((u-2.3*side)/1.94)
            strength = rng.uniform(.48,1.25)*power
            detail[:,region] += strength*profile*gau((h-peak)/(.55*reach))
    return detail*ease((.37-h)/.11)


def split_hairs(s,h):
    """Narrow folds, partly hidden behind the nearby rays. Two walls are
    tangent near the root of each fold. With height, foreshortening leaves
    one wall bright for longer and a slim channel opens between them.
    """
    flow = (1.-np.exp(-1.5*h))/1.5
    detail = np.zeros(np.broadcast(s,h).shape, 'f')
    for i,(foot,tilt,fork,end,light) in enumerate(FORKS):
        d = s - foot - tilt*flow + (.02-.012*i)*h*h
        t = ease((h-fork)/(.193,.235,.131)[i])
        sep = (.019,-.021,.015)[i]*t
        w = (.00175,.00218,.00194)[i]+.0016*h
        early = gau((h-.048)/(.63*end))
        late = gau((h-fork)/(.72*end))
        near,far = d/w,(d-sep)/(w*(1.18-.29*t))
        # Let the two sides resolve at slightly different heights.
        thin = gau(near)+.24*gau(near/3.4)
        faint = gau(far)+.36*gau(far/2.5)
        shadow = gau((d-.47*sep)/(w+.19*np.abs(sep)))
        relief = .51*gau((d+.005-.14*sep)/(.006+1.1*w))
        detail += light*(early*(thin-relief) + late*((.30+.62*t)*faint-.91*t*shadow))
    for i,(foot,tilt) in enumerate(SPLITS):
        turn = (.004,-.013,.011,-.004,.019)[i]*ease((h-.019)/.27)
        d = s - foot - tilt*flow - turn
        reach = (.32,.37,.24,.43,.275)[i]
        w = (.00133,.00172,.00233,.00158,.00142)[i]+.0028*h
        mid = (.11,.07,.053,.104,.064)[i]
        # A very fine edge on one side of a shallower dark furrow.
        line = d/w * (1 if i in (1,2,4) else -1)
        ridge = .29*gau((line-2.37)/.8)*gau((h-mid)/.149)
        dim = (.32+.012*i)*gau(line)+.09*gau(line/3.9)
        detail += (ridge-dim)*gau((h-mid)/(.65*reach))
    return detail


def northern_ray(s,h):
    """The slim double plume just west of the polar hole on the IAP plate.
    Retain shared.eclipse's 57 degree axis. Two feet converge unevenly into
    a thinner undulating sheet, with a little low-lying structure between.
    """
    flow = 1. - np.exp(-1.5*h)
    center = math.radians(57.)-C3-math.radians(8.)*flow
    x = s-center
    t = h/(h+.11)
    # A deep shadow between the large western helmet and the bright plume.
    hole = .58*gau((x+.105+.17*t)/(.095+.046*t)) + .31*gau((x-.064)/.052)
    inner = .18*gau(x/.048)
    loss = (hole+inner)*(.35+.65*ease(h/.112))*gau(h/.68)
    peak = .046*t*gau((h-.061)/.286)
    foot = x - peak
    # Attenuation with height, converging luminous envelopes tapering out.
    w = .0043+.009*gau(h/.074)+.006*h
    d = .033*gau(h/.116)+.004-.003*t
    body = .34*gau(foot/w) + .22*gau((foot-d)/(.64*w+.0015))
    braid = .18*gau((foot+d*.61)/(.46*w))-.21*gau((foot-d*.5)/(.48*w))
    # One filament resolves as two, then disappears behind the deeper veil.
    crest = foot+.0026*gau((h-.17)/.088)
    spine = .82*gau(crest/(.0011+.0019*h))+.43*gau((crest-.58*w)/.00147)
    spine *= gau((h-.16)/.24)
    # The near side of the polar plume resolves first and is then
    # foreshortened into the narrow far ray. Do not double that spine.
    return (body+braid+.83*spine)*gau(h/.46)*ease((h+.025)/.12)-loss


def small_helmets(s,h):
    """Cool cavities between the feet, with overlapping asymmetrical cusps.
    Work inside the pre-existing larger streamer groups.
    """
    density = np.zeros(np.broadcast(s,h).shape,'f')
    for off,half,top,tilt,weight in CUSPS:
        t = h/top
        x = (s-off-tilt*h+.032*t*t)/half
        # Fan rims come in at different heights along the line of sight.
        foreshortening = .89 + .21*ease(t*1.6)
        halfwidth = foreshortening*np.sqrt(1./(1.+np.maximum(t,0.)**4.3))
        d = x/halfwidth
        bright = gau((d+.90)/.24)+.7*gau((d-1.04)/.34)+.28*gau((d+.77)/.05)
        low = gau((d-.13)/.68)*gau(t/.92)
        density += weight*gau(t/1.37)*(.75*bright - 1.20*low)
    return density


def arcades(s,h):
    """Low closed field lines projected onto the base of larger coronal fans.
    The difference in angle subtended by two poles is constant along the loop.
    Allow different perspective and partial visibility along the two legs.
    """
    density = np.zeros(np.broadcast(s,h).shape,'f')
    for i,(off,half,top,lean,weight) in enumerate(LOOPS):
        x = (s-off-lean*h)/half
        y = h/top+.17
        phase = np.arctan2(x+1.,y)-np.arctan2(x-.96,y)
        phase += (.10-.07*i)*x*gau(x/1.8)
        outer = gau((phase-1.44)/.094)
        inner = gau((phase-1.596-.025*x)/.054)
        limb = .84-.37*np.tanh(x-.14)
        # Break the arch into fine, partially superimposed ribbons.
        lines = 1.+.19*noise(phase,101,121+i)
        sheath = limb*(outer+.76*inner+.35*gau((phase-1.22)/.21))*lines
        # A deeper, off-centre hollow under the first arch, otherwise lost
        # against the illuminated foot of the large western streamer.
        socket = .72*gau((x-.19)/.78) if i == 0 else 0.
        cavity = (.82+socket)*ease((phase-1.58)/.43)
        density += weight*gau(y/1.73)*(sheath-cavity)
    return density


def spicules(x,y):
    """Narrow jets gathered into visible tufts, independent of the general
    chromospheric height field. Keep each tip translucent and irregular.
    """
    rng = np.random.default_rng(SEED_SPICULES)
    tau = np.zeros(np.broadcast(x,y).shape,'f')
    for centre,sigma,n,tilt in TUFTS:
        for k in range(n):
            foot = centre+rng.normal()*sigma
            angle = tilt + rng.normal()*.19
            width = rng.uniform(.62,1.56)
            reach = rng.triangular(5.,9.,17.)
            curl = rng.normal()*.008
            strength = rng.uniform(1.72,4.)
            for ref,span,scale,lean in JETS:
                weight = math.exp(-((foot-ref)/span)**2)
                reach *= 1.+weight*(scale-1.)
                angle += .67*(lean-tilt)*weight
            a,b = np.searchsorted(x[0], [foot-46,foot+46])
            q = (x[:,a:b]-foot-y*angle-curl*y*y)/(width*(1.+.021*y))
            tau[:,a:b] += strength*gau(q)*ease((reach-y)/(.43*reach))
    return tau


def rising_spur(x,y):
    """Low surge seen obliquely against the white rays. The two rising
    threads shear apart and continue into a much less dense, frayed crest.
    Project part of a third, lower knot through the opening at its foot."""
    u = x-SPUR
    dx = u + .96*y - .041*y*y + .6*np.sin(y*.47)
    stalk = gau((dx+5.2)/(1.56+.063*y))*ease((24.7-y)/6.)
    low = gau((dx+10.4-.19*y)/1.18)*ease((20.2-y)/7.)
    near = gau((dx-3.8-.24*y)/1.15)*ease((16.1-y)/9.)
    # The bright side turns over. Follow it only as far as the kink.
    p = (u-1.6-.25*y)/17.8
    level = y-22.1-3.8*p+6.1*p*p+1.61*np.sin(5.*p+.4)
    high = gau(level/1.32)*gau((p+.32)/.55)
    crest = gau((level-3.5+1.9*p)/1.6)*gau((p-.18)/.39)
    haze = gau((level+1.6)/4.7)*gau((p+.43)/.58)
    tail = gau((y-19.-.23*u+.013*u*u)/1.42)*gau((u-17.)/10.1)
    pore = gau((dx+1.6)/1.94)*gau((y-14.2)/5.1)
    surge = stalk+.51*low+.32*near+.59*high+.31*crest+.21*haze+.12*tail
    return surge*(1.-.91*pore)


def condensations(x,y):
    """Irregular, folded tips. The ridge dims and broadens on only one end."""
    result = np.zeros(np.broadcast(x,y).shape,'f')
    for i,(off,height,width,slope,strength) in enumerate(CLUMPS):
        p = (x-off-slope*y)/width
        level = y-height+3.8*p*p-.9*np.sin(4.6*p+1.7*i)
        tip = gau(level/2.52)*gau((p-.22)/.98)
        curl = gau((level-3.5+p)/1.48)*gau((p-.37)/.63)
        stem = gau((p+.54+.023*y)/.31)*ease((height-y+1.5)/5.)
        result += strength*(tip+.39*curl+1.2*stem)
    return result


def hydrogen(a,h,crown, underlying):
    """A basal chromosphere and spicule forests. Coordinates in projected
    S3 pixels for setting widths. Heights are above the solar limb. Occultation
    is entirely by the moving Hsun.moon, so breaks follow real local relief.
    Return local tint *relative* to the white-light field.
    """
    x = (a-C3)*RPIX
    y = h*RPIX
    def f(theta, n, index):
        return noise(theta,n,index,SEED_HYDROGEN)
    regular = periodic(a, crown)
    # Sum line-of-sight optical depths of an exponentially thinning layer
    # and spicules seen at three inclinations. The projected tips feather
    # through the white corona without a physical radius cut.
    # Denser parts of the basal layer project a little further into view.
    # The tips above it keep their distinct heights and inclinations.
    rise = 1.12+.105*gau(x/202.)+.075*f(a,118,30)
    altitude = np.maximum(0.,y)/np.maximum(.94,rise)
    tilt = .33*f(a,101,1) + .16*f(a,380,2)
    jet = a - (tilt+.05*f(a,1420,3))*h
    column = .48*f(jet,530,4) + .42*f(jet,1990,5) + .31*f(jet,4049,6)
    basefilm = np.maximum(1.6,2.69+.096*regular+1.28*f(a,353,8))
    tau = 9.4*np.exp(-(altitude/basefilm)**1.7)
    for k,slant in enumerate((-.44, .24, .04)):
        phase = jet + slant*h
        f0 = f(phase,710+250*k,17+k)
        f1 = f(phase,3660+396*k,22+k)
        top = (.344*regular+1.92*f(phase,196,7)+1.44*f0+1.72*f1).clip(1.,16.)
        tau += (1.12+.75*clip(f0))*np.exp(-(altitude/top)**2.8)*clip(.58+.4*f1+.2*f0)
    texture = clip(.56+.30*column+.25*f(a+.35*h,3012,9))
    tau += 1.28*texture*gau(altitude/(3.+5.*texture))
    strands = spicules(x,y)
    tau += 1.09*strands
    # Rafts of jets leave slanted, partly transparent openings. Let light
    # through individual columns even on the longer stretches of the arc.
    cover = ease(.54+.42*f(jet,254,27)+.12*f(jet,902,28))
    tau *= (.29+.85*cover)*(.64+.56*texture)
    # Three windows where the brighter spicules give out.
    modulation = 1.05+.21*f(a,69,10)+.24*f(jet,1027,11)+.21*f(jet,403,12)
    for i,(position, extent) in enumerate(DROPOUTS):
        # The opening broadens higher up. The opposite banks of the
        # opening have different inclinations and column density.
        shear = (.61,-.39,.28)[i]
        d = (x-position-shear*y+3.3*column)/(extent+.49*y)
        opening = np.exp(-np.abs(d)**(2.85,4.1,3.4)[i])
        modulation *= 1.-(.991,.999,.984)[i]*opening
    # Resolution falls off across each forest of spicules. Keep a
    # largely opaque bed, with grooves that taper down to the base.
    shear = .18*f(a,110,38)+.37*f(a,36,39)
    edge = a-shear*h
    veil = ease(.59+.43*f(edge,1430,41)+.20*f(edge,2776,40))
    reed = ease(.51+.31*f(jet,481,42)+.22*f(jet,1959,43))
    cover = .13+.78*veil+.38*reed
    tau *= clip(modulation) * ease((.67-np.abs(a-C3))/.27)
    tau *= 1.+(cover-1.)*ease((y+.56)/6.3)
    # In the thinnest places the line of sight threads the gap between
    # jets. Only local, sloping slits within a few of the dense groups.
    shear = .36*f(a,68,45)
    drift = a-h*shear
    opening = ease(.48*f(drift,572,46)+.27*f(drift,2201,47))
    tau *= 1.-.91*opening*ease((y+1.)/4.8)
    # Short tangential threads across the rising columns, visible only
    # within a few groups. Vary the filling fraction on the *low* side
    # too, where a uniform optical depth leaves a hard crimson line.
    gaps = (gau((x+42.-.57*y)/9.) + .89*gau((x-73.+.34*y)/7.)
            + .96*gau((x-227.-.7*y)/14.) + .91*gau((x+151.+.2*y)/6.))
    porosity = ease(.35+.32*f(drift,367,53)+.23*f(jet,1093,54))
    tau *= (1.-.95*gaps)*(.33+.76*porosity+.22*gau(x/105.))
    for off,high,span,slope,bend,thickness in (
            (-370,10,12,-.32,.012,1.25),(-87,10,14,.28,.018,2.17),
            (-21,8,8,-.39,.056,1.67),(56,9,12,.52,.034,1.02),
            (103,11,7,-.41,.013,2.22),(249,11,15,.23,.017,1.36)):
        delta = x-off
        z = y-high-slope*delta+bend*delta**2
        veil = gau(z/thickness)+.6*gau((z+2.6+.21*delta)/1.44)
        tau += 1.54*veil*gau(delta/span)*(.19+.82*texture+.36*reed)
    pale = np.zeros_like(tau)
    for i,(position, width, rise) in enumerate(KNOTS):
        dx = x-position-y*(.28-.19*i)
        # The hottest column fans across the top of its neighbour.
        z = y-rise*.69-.10*dx
        k = gau(dx/width)*gau(z/(.62*rise))
        shoulder = (i-1.7)*width*.51
        thread = gau((dx+shoulder-.31*z)/1.64)*gau((z-.4)/(.77*rise))
        pale += (.72*k+.63*thread)*(.56+.25*reed+.34*texture)
    spur = rising_spur(x,y)*(.26+.66*texture+.19*reed)
    knots = condensations(x,y)*(.32+.78*texture)
    tau += 5.6*spur+2.64*pale+knots
    # Slightly brighter column edges let individual jets survive on the
    # disc's white shoulder. Keep the hydrogen reddish, even in the knots.
    tips = clip(strands*.52)*ease((y-3.1)/4.6)
    line = (.62*reed+.38*texture)*ease((y-.25)/4.)
    hue = clip(.57+.29*f(jet,161,13)+.19*f(a,1112,14))
    hot = np.maximum(.198, .353+.184*column+.128*texture+.84*pale+.52*spur
                     +.15*tips+.17*clip(knots)+.17*line+.106*f(jet,219,26))
    # Brightest hydrogen columns self-absorb. Leave some headroom in red
    # even in the isolated bright knots before the first white valley.
    hot /= (1.+(hot/1.11)**6)**(1./6.)
    g = .004+.36*pale+.005*hue+.059*spur+.018*line**3+.014*tips
    b = (.023+.063*hue+.285*pale-.068*spur+.014*reed).clip(.01,.33)
    # Optically thick at low altitudes. As the filling fraction falls, the
    # underlying Thomson-scattered continuum shines through the forest.
    # Use a separate line intensity to retain colour over bright helmets.
    opaque = 1.-np.exp(-tau)
    colour = np.stack((hot,g,b),axis=-1)
    lines = colour*(12.1+.076*underlying)
    return 1. + opaque[...,None]*(lines / underlying - 1.)


def density_table(crown, white, radial):
    # A log scale concentrates resolution at the roots. Tile across a single
    # guarded seam on the west, far from C3. Radial sample spacing there is
    # about 0.53 px in S3, 0.15 px in S4.
    loglo, loghi = np.log1p([INNER_H/SCALE_H, OUTER_H/SCALE_H])
    a = np.arange(-GUARD,NA+GUARD,dtype='f')[None,:] * (TAU/NA)
    h = SCALE_H * np.expm1(np.linspace(loglo,loghi,NR,dtype='f')[:,None])
    gain = np.ones((NR, a.size, 4),dtype='f')
    block = 16
    # The adjoining western helmet crosses azimuth zero. Evaluate it on
    # both sides of the texture wrap, even though C3 itself is well clear.
    local = np.where(a-C3 > np.pi, a-C3-TAU, a-C3)
    # Interval searches in fine_plumes and projected_sheets must see
    # monotone azimuth, including the part west of the zero crossing.
    limb = np.flatnonzero(np.abs(local[0])<1.2)
    limb = limb[np.argsort(local[0,limb])]
    s = local[:,limb]
    south = (a[0]>3.28) & (a[0]<5.43)
    pole_weight = ease(np.minimum(a[:,south]-3.28,5.43-a[:,south])/.14)
    east = np.abs(a[0]-np.pi)<1.04
    western = (a[0]<.78) | (a[0]>TAU-1.05)
    # Feather the ends of the fitted sheets inside their evaluation
    # patches. Never leave a radial cut in a far, low-contrast fan.
    da = (a[:,western]+np.pi) % TAU - np.pi
    west_weight = ease(np.minimum(.78-da,da+1.05)/.117)
    for start in range(0, NR, block):
        rows = slice(start, start+block)
        height = np.maximum(h[rows],0.)
        field = plumes(a, height) + thin_folds(a,height)
        field[:,south] += pole_weight*far_pole(a[:,south],height)
        field[:,east] += eastern_fan(a[:,east],height)
        field[:,western] += west_weight*(helmet_splits(a[:,western],height)
                                        + outer_sheets(a[:,western],height))
        field[:,western] += equatorial_roots(a[:,western],height)
        if height[0,0]<.39:
            field[:,western] += closed_sheets(a[:,western],height)
        flux = open_flux(s,height)
        open_rays = fan_sheets(s+.78*flux,height)+split_hairs(s+.62*flux,height)
        open_rays += root_strands(s,height,flux) + open_sheets(s,height,flux)
        open_rays += fine_plumes(s,height,flux) + projected_sheets(s+C3,height)
        loops = arcades(s,height) + small_helmets(s,height)
        field[:,limb] += (open_rays+loops+northern_ray(s,height))*ease((1.2-np.abs(s))/.12)
        # Give the darker, more tenuous folds a longer range than the
        # bright ones. Protect the shoulder of the negative at the feet.
        limit = np.where(field<0.,1.13,.75).astype('f')
        ratio = np.exp(limit*np.tanh(1.11*field/limit)*ease((OUTER_H-height)/.92))
        gain[rows,:,:3] = ratio[...,None]
    limb = np.abs(a[0]-C3)<.76
    rows = slice(0, np.searchsorted(h[:,0],.027))
    # Interpolate the continuum on the same surface for hydrogen line transfer.
    j = np.searchsorted(radial[:,0], h[rows])
    k = a[:,limb] * (N_SHARED/TAU)
    i = k.astype('i')
    f = (k-i)[...,None]
    t = ((h[rows]-radial[:,0][j-1]) / (radial[:,0][j]-radial[:,0][j-1]))[...,None]
    lo = (1.-f)*white[j-1,i]+f*white[j-1,i+1]
    hi = (1.-f)*white[j,i]+f*white[j,i+1]
    continuum = ((1.-t)*lo + t*hi)*gain[rows,limb,:3]
    gain[rows,limb,:3] *= hydrogen(a[:,limb], h[rows], crown, continuum)
    # Copy the periodic guards exactly, down to the last float. This also
    # removes the small sin(2 pi) error from the western hair fields.
    gain[:,:GUARD] = gain[:,NA:NA+GUARD]
    gain[:,NA+GUARD:] = gain[:,GUARD:2*GUARD]
    # Float data, linear ratios above and below unity. No external file.
    image = bpy.data.images.new('CORONA_Density', width=a.size, height=NR,
                                alpha=False, float_buffer=True, is_data=True)
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(gain.ravel())
    image.update()
    image.pack()
    return image


def vector_attribute(mesh, tag, array, domain='POINT'):
    attr = mesh.attributes.new('CORONA_'+tag, 'FLOAT_VECTOR', domain)
    attr.data.foreach_set('vector',np.ascontiguousarray(array,'f').ravel())


def register_fields(mesh,a,h,white,quiet):
    # Coordinates on face corners preserve the one wrap, using polar
    # registration on the actual shared mesh. The logarithmic radial pitch
    # resolves the hydrogen band to a fraction of an S3 pixel.
    loglo, loghi = np.log1p([INNER_H/SCALE_H, OUTER_H/SCALE_H])
    uv = np.zeros(white.shape, dtype='f')
    uv[:,:,0] = (a*NA/TAU+GUARD+.5)/(NA+2*GUARD)
    uv[:,:,1] = (.5+(NR-1)*(np.log1p(h/SCALE_H)-loglo)/(loghi-loglo))/NR
    ids = np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index', ids)
    corners = uv.reshape(-1,3)[ids].reshape(-1,N_SHARED,4,3)
    corners[:,-1,2:,0] += NA/(NA+2*GUARD)
    vector_attribute(mesh,'Polar',corners, 'CORNER')
    # Anisotropic loss of resolving power around C3, longer along the limb.
    masks = np.zeros_like(white)
    along = (1.+h)*np.sin(a-C3)
    normal = (1.+h)*np.cos(a-C3)-1.
    # Above the spicules, contrast goes sooner in the direction of
    # the two first neighbouring valleys. The higher one leads. At
    # the limb stay registered with finish.match_limb_scatter.
    lead = .246*gau((along-.098)/.068) + .131*gau((along+.152)/.078)
    shoulder = 1.-lead*ease((h-.016)/.034)*gau(h/.19)
    masks[:,:,0] = (along*shoulder)**2 + (1.24*normal)**2 + .000012
    # The faint veils subside before the denser axial cores. Evaluate this
    # on the shared field so that loss of contrast never moves a filament.
    brightness = quiet[:,:,1]
    # Long folds edge-on to the observer keep a visible spine after
    # the transparent sides fade into the brightening air. The falloff
    # varies with projected depth, leaving the innermost rays untouched.
    reach = .63+.047*np.sin(3*a-.81)+.065*np.sin(7*a+.3)
    masks[:,:,1] = ease((h-.128)/reach) * (1.-.50*ease((brightness-.018)/.39))
    vector_attribute(mesh,'Distance',masks)
    vector_attribute(mesh,'Continuum',quiet)
    mesh.attributes[base.SUN+'.radiance'].data.foreach_set('vector',white.astype('f').ravel())
    mesh.update()


def response(tree, image):
    """Leave the shared emission strength intact and available for look.py."""
    link = tree.links.new
    emit = next(n for n in tree.nodes if n.type=='EMISSION')
    source = emit.inputs['Color'].links[0].from_node
    source.location = -1260, 0
    def node(kind,name,x,y, *values,op=None):
        n = tree.nodes.new('ShaderNode'+kind)
        n.name = 'CORONA_'+name
        n.label, n.location = name, (x,y)
        if op:
            n.operation = op
        for i,val in enumerate(values):
            if isinstance(val,bpy.types.NodeSocket):
                link(val,n.inputs[i])
            elif val is not None:
                n.inputs[i].default_value = val
        return n
    def read(name,x,y):
        n = node('Attribute',name,x,y)
        n.attribute_name = 'CORONA_'+name
        return n.outputs['Vector']
    def key(name,x,y,values):
        v = node('Value',name,x,y).outputs[0]
        action = base.hkey(v,'default_value',values)
        action.name = 'CORONA_Exposure'
        return v
    uv = read('Polar', -1580,350)
    tex = node('TexImage','Fine roots',-1350,395,uv)
    tex.image = image
    tex.interpolation = 'Linear'
    tex.extension = 'EXTEND'
    detailed = node('VectorMath','Strands',-1000,260,source.outputs['Vector'],
                    tex.outputs[0],op='MULTIPLY')
    masks = node('SeparateXYZ','Weights',-1570,-355,read('Distance',-1800,-355))
    # Reduce local contrast by 0.76 * r^4/(r^4+d^4) against a quiet
    # continuum. The short shoulder keeps rose on either side of the bead.
    # The distance field includes a small positive bias where r and d vanish.
    radius = key('Contact loss',-1560,-240,WASH)
    r2 = node('Math','Area',-1350,-240,radius,radius,op='MULTIPLY').outputs[0]
    r4 = node('Math','Transition',-1150,-120,r2,r2,op='MULTIPLY').outputs[0]
    d2 = masks.outputs[0]
    d4 = node('Math','Distance power',-1370,-490,d2,d2,op='MULTIPLY').outputs[0]
    den = node('Math','Profile',-1150,-400,r4,d4,op='ADD')
    mix = node('Math','Scatter',-940,-245,r4,den.outputs[0],op='DIVIDE')
    reduced = node('Math','Low contrast',-745,-180,mix.outputs[0],.76,op='MULTIPLY')
    exposure = key('Outer loss',-1280,-690,FALLOFF)
    fall = node('Math','Outer exposure',-675,-510,masks.outputs[1],exposure,op='MULTIPLY')
    level = node('Math','Retention',-450,-510,1.,fall.outputs[0],op='SUBTRACT')
    continuum = read('Continuum',-785,440)
    wash = node('MixRGB','Exposed strands',-475,120,reduced.outputs[0],
                detailed.outputs[0],continuum)
    final = node('VectorMath','Falloff',-170,80,wash.outputs[0],op='SCALE')
    link(level.outputs[0],final.inputs['Scale'])
    link(final.outputs[0],emit.inputs['Color'])


def build():
    # No added objects or light paths. Keep the H_SHARED object, material,
    # parent and z order. Only this single-user mesh carries the new fields.
    corona = bpy.data.objects[base.SUN+'.corona']
    assert corona.parent == base.solar() and corona.location.z == 0
    mesh, mat = corona.data, corona.data.materials[0]
    assert mesh.users == 1 and mat.users == 1
    a,h,white,quiet,crown = continuum(mesh)
    image = density_table(crown, white, h)
    group = bpy.data.collections.new('CORONA')
    bpy.context.scene.collection.children.link(group)
    group['surface'] = corona.name
    group['density'] = image.name
    response(mat.node_tree, image)
    register_fields(mesh,a,h,white,quiet)
