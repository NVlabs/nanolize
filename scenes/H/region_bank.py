"""BANK | One bank behind. H1–224, eastern Niger.

One curved shell per bank. The 230° shell carries four sections at
different ranges. ray_uv() solves their relative motion as seen from
the aircraft. sum_sections() combines their light in one camera hit.
Local X increases with azimuth, Y is range, Z is elevation. Geometry
uses metres. Only the analytic profiles use km.

optics() computes a clear path to the Sun and diffuse sky on each section
at build time. BANK_Transport stores premultiplied coefficients for cool
sky, direct return and copper haze in RGB, with transmission in A.
cloud_shader() reads the common moving shadow projected onto these fields.
The texture moves with the cloud. Nothing depends on execution at render.

For balance use BANK_Crest on BANK_EMIT_Penumbra. OPENING is timed in H.
LOBES, CAPS and SHOULDERS set the silhouette. HIGH_CELLS and FRONT_CELLS
sit in the larger rises. SHEARS, FRAY and SCUD draw out the loose ice.
DRAFTS sets the density beneath the lip. Keep a separate
random stream per layer so that one edit does not reshuffle the rest.
"""
import math

import bpy
import numpy as np

import base
import shared


SEED = 730630
DRAFT_SEED = SEED + 88
ICE_SEED = SEED + 197
CURL_SEED = SEED + 71
SHELF_SEED = SEED + 92
TUFT_SEED = SEED + 422
CAP_SEED = SEED + 117
CREST_GAIN = 5.42
LOWER_LIMIT = 8580.  # ASL, above the SILK overlap

N_SOUTH = 3
N_DISTANT = (5, 5, 7, 4)
MAIN_GRID = (384, 58)
FAR_GRID = (96, 14)
MAIN_OPTICS = (2048, 160)
FAR_OPTICS = (864, 68)
LAYERS = ('Outflow', 'Windward', 'Tumbling', 'Undercut')
N_LAYERS = len(LAYERS)
RISE = (4.9, 7.6, 3.46, 1.4)  # central vertical speeds in m/s
N_TURRETS = (11,17,15,16)
N_FRONT = (9,5,9,4,6,5,5)
HEIGHT_KEYS = (0,84,168,base.C3,421,615,840)
# H-time. Slate shade with rose in the indirect return, open to ivory.
OPENING = ((-12,.045),(1,.061),(35,.137),(57,.417),(85,.657),
           (113,.837),(141,1.047),(155,1.1),(186,1.13),(224,1.16),
           (base.C3,1.23),(615,1.4),(840,1.5))

# Distances in km on the face. Each tuple is x, altitude,
# lateral and vertical half extents, shear (dx/dh), optical depth.
LOBES = ((-6.46,9.59,2.48,.64,-.61,1.51),
         (-2.61,9.78,2.63,.918,-.38,2.32),
         (1.02,9.69,3.40,.81,-.83,2.16),
         (7.36,9.53,4.54,.74,-1.08,1.7))
SHOULDERS = ((-10.6,9.19,2.45,.32,-.37,.46),
             (-7.62,9.27,1.56,.32,-.65,.67),
             (-4.41,9.58,1.69,.50,-.86,1.31),
             (-.51,9.21,2.68,.29,-1.2,.91),
             (3.03,9.54,1.49,.52,-1.03,1.47),
             (4.81,9.41,1.28,.39,-.54,.88),
             (10.65,9.13,2.69,.36,-.88,.84))
VEILS = ((-7.92,10.38,5.74,.11,-3.61,.41),
         (5.65,10.51,6.12,.156,-5.6,.29))
BAYS = ((-5.17,9.31,1.62,.44,-1.24,.91),
        (5.54,9.35,1.84,.49,-1.18,.94))
CAPS = ((-7.32,10.12,2.06,.159,-3.46,.69),
        (-3.65,10.48,2.24,.277,-2.1,1.5),
        (.38,10.19,2.68,.286,-2.3,1.02),
        (6.13,10.05,3.13,.24,-2.88,1.12))
SADDLES = ((-5.21,10.54,.98,.54,-.52,.98),
           (4.01,10.28,1.42,.52,-.39,.91))
SPLITS = ((-7.92,9.92,4.7,.116,-1.36,.9),
          (2.12,10.48,3.71,.081,-1.36,.68),
          (8.61,9.73,5.77,.15,-1.28,.73))
SHADOWS = ((-3.98,9.34,7.57,.098,-2.38,1.54),
           (6.67,9.25,6.66,.104,-2.82,1.38))
SPURS = ((-10.84,9.61,4.34,.14,-2.34,.83),
         (3.23,9.87,2.75,.23,-1.88,.86),
         (11.15,9.37,3.88,.16,-2.62,.62))
# One torn-off tuft with a dark keel and wind-combed tip.
OUTLIER = (-9.84,9.891,.73,.209,-.47,.28)
OUTLIER_TIP = ((-10.51,9.951,1.29,.058,-3.4,.26),
               (-10.29,9.944,.31,.081,-.92,.41),
               (-9.99,9.976,.234,.109,-.68,.54),
               (-9.76,10.064,.28,.136,-.74,.93),
               (-9.12,10.011,.81,.073,-2.72,.35))
N_TUFT = (2,6,7,5,3)
TUFT_VEIL = ((-10.57,9.846,1.36,.064,-4.2,.21),
             (-9.1,9.86,1.45,.081,-2.34,.25),
             (-8.94,9.835,1.22,.054,-3.37,.19))

# Smaller clusters are attached to those main profiles.
SKIRT = ((-7.1,9.06,6.55,.158,-4.27,.44),
         (1.73,9.14,8.61,.19,-3.71,.72),
         (8.67,8.96,5.72,.137,-2.65,.54))
# Ice spreading across the base of the bank, dragged into the dust.
DRAFTS = ((-7.81,9.34,2.48,.51,-1.91,1.09),
          (-6.93,9.01,3.63,.36,-2.84,.84),
          (-2.34,9.21,3.74,.608,-1.95,1.41),
          (1.11,8.94,4.93,.285,-3.61,.95),
          (3.32,9.21,2.15,.44,-2.39,.75),
          (8.58,9.18,3.26,.39,-2.92,.74))
# Lower on the face, the spill from the rising cells stretches into
# broken, nearly horizontal rolls. Sheltered gaps show the haze behind.
SHELF = ((-3.52,9.34,.83,.142,-1.27,.74),
         (-2.61,9.477,1.28,.149,-2.62,1.06),
         (-1.91,9.268,1.51,.079,-4.41,.67),
         (.09,9.454,.74,.106,-1.48,.51),
         (.59,9.41,.92,.059,-2.32,.42))
SHELF_CURLS = (6,9,7,3,6)
LOW_HEADS = ((-2.53,9.55,.41,.184,-.43,.76),
             (-1.99,9.561,.325,.155,-.52,1.12),
             (-1.49,9.51,.41,.163,-.36,.67),
             (-.37,9.48,.264,.14,-.72,.73))
N_LOW_HEADS = (7,6,9,5)
CURLS = ((-4.17,10.295,.78,.301,-1.43,1.3),
         (-3.99,10.561,.41,.156,-.9,1.24),
         (-3.68,10.63,.33,.183,-.47,1.36),
         (-3.44,10.343,.38,.361,-.61,1.22),
         (-3.31,10.635,.28,.177,-.24,1.18),
         (-2.94,10.438,.221,.165,.01,.97),
         (-2.84,10.471,.145,.078,-.37,.98))
# The higher sweep beyond the lit tips turns away from the sun.
LEE = ((-4.18,10.571,.52,.098,-2.61,.84),
       (-3.94,10.602,.241,.114,-.82,.91),
       (-3.32,10.68,.346,.188,-.41,1.22),
       (-3.05,10.555,.41,.104,-1.61,.75))
N_LEE = (5,4,8,6)
# Each parent rise feeds a few dense billows into the blown tips.
# The smaller rises break up the two broad sweeps on the front.
HEADS = ((-7.44,10.02,.47,.20,-1.16,.82),
         (-6.54,9.88,.74,.23,-.26,.73),
         (-4.11,10.185,.46,.38,-.37,1.14),
         (-3.88,10.39,.28,.24,-.81,.88),
         (-3.39,10.62,.269,.191,-.87,1.19),
         (-2.85,10.32,.48,.28,-1.37,.9),
         (-1.23,10.12,1.02,.27,-.9,.73),
         (1.72,10.03,.71,.35,-1.17,.82),
         (3.26,9.78,.51,.26,-.72,.72))
N_HEADS = (8,9,14,6,7,12,9,13,7)
N_ROLLS = (7,14,8,11,6)
ROLLS = ((-6.63,9.66,1.55,.41,-.61,.86),(-3.21,9.83,1.34,.6,-.52,1.03),
         (-.49,9.55,1.31,.49,-.74,.85),(.19,9.85,2.45,.51,-.81,1.04),
         (7.25,9.61,3.84,.44,-.87,1.02))
BREAKERS = ((-7.1,10.015,1.12,.228,-.84,1.2),(-5.82,9.83,.73,.194,-.62,1.1),
            (-4.4,9.86,.7,.204,-.48,.91),(-3.74,10.22,1.05,.283,-.31,1.37),
            (-2.72,10.16,.61,.22,-.6,1.),(-1.24,9.57,.6,.205,-.34,.74),
            (1.43,9.68,1.4,.32,-.91,1.03),(3.42,9.93,.63,.19,-.44,.8))
N_BREAKERS = (12,8,6,15,9,7,13,6)
# The wisps drawn off the two windward caps, above the opposing shears.
TIPS = ((-10.74,10.124,3.79,.072,-4.9,.56),(-7.83,10.194,2.21,.063,-4.7,.61),
        (-8.95,10.136,1.81,.103,-4.6,.32),(7.12,10.132,4.93,.116,-5.3,.46),
        (5.61,10.189,3.11,.071,-5.1,.36))


def sat(x):
    return np.clip(x, 0., 1.)


def fade(x):
    x = sat(x)
    return x*x*(3.-2.*x)


def noise(x, z, rng):
    # Wrap the table once for fast lookups on the large shell.
    # Preserve the original seeded field and order of interpolation.
    a = np.empty((257,257),dtype='f')
    a[:256,:256] = rng.standard_normal((256,256))
    a[256,:256] = a[0,:256]
    a[:,256] = a[:,0]
    a = a.ravel()
    px,pz = np.floor(x),np.floor(z)
    u,v = fade(x-px),fade(z-pz)
    j = (pz.astype('i')&255)*257+(px.astype('i')&255)
    return ((a[j]*(1.-u)+a[j+1]*u)*(1.-v)
           +(a[j+257]*(1.-u)+a[j+258]*u)*v)


def eddies(x, z, rng):
    n = 0.
    for amp in (.78,.57,.35,.235,.148,.097):
        n += amp*noise(x,z,rng)
        x,z = 1.74*x+1.03*z, -1.03*x+1.74*z
    return n


def plume(x, z, shape):
    a,b,w,h,s,tau = shape
    y = (z-b)/h
    u = (x-a-s*(z-b))/w
    return tau*fade(1.16-y*y-u*u)


def cluster(x, z, patterns):
    return sum(plume(x,z,s) for s in patterns)


def wind(x, z, rng):
    """Advection to windward on the steep lobes. Wide wisps retain the
    same large shear, but only part of the vertical billow motion."""
    bulk = eddies(x*.82,z*2.6,rng)
    shear = eddies(x*1.49+.26*bulk,z*3.73,rng)
    skin = eddies(x*3.+.25*shear,z*6.2+.31*bulk,rng)
    return x+.207*shear+.067*skin,z+.092*bulk+.047*shear+.027*skin,skin


def turrets(x, z, knots, count, rng):
    """Overlapping tongues of denser ice in each upwelling. Follow the
    shoulders of one parent, then gather in smaller overlapping groups."""
    v = np.zeros_like(x)
    dx = x.shape[1]/(base.BANKS[0][3]*.001)
    for shape,n in zip(knots,count):
        x0,z0,w,h,s,t = shape
        for j in range(n):
            p = rng.uniform(-.94,.94)
            dz = h*math.sqrt(1.-p*p)*rng.uniform(-.12,.91)
            a,b = x0+p*w+s*dz,z0+dz
            radius = rng.uniform(.23,.52)*h
            for k in range(rng.integers(3,6)):
                size = radius if k==0 else rng.uniform(.21,.75)*radius
                xx = a+(0. if k==0 else rng.normal(0,.93))*radius
                zz = b+(0. if k==0 else rng.normal(.16,.5))*radius
                stretch = rng.uniform(.86,2.3)
                lo = max(0, int((xx-size*stretch-1.6)*dx+x.shape[1]*.5))
                hi = min(x.shape[1],int((xx+size*stretch+1.6)*dx+x.shape[1]*.5))
                sl = np.s_[:,lo:hi]
                puff = (xx,zz,size*stretch,size,rng.uniform(-.72,.16),rng.uniform(.23,.76)*t)
                v[sl] += plume(x[sl],z[sl],puff)
    return v


def upwellings(x, z):
    """Sunward cells against a spreading upper shelf. As a pocket
    rises, pull nearby tongues outward into gaps in the blown cap."""
    rng = np.random.default_rng(ICE_SEED)
    roll = eddies(1.91*x,3.34*z,rng)
    fingers = eddies(4.67*x+.31*roll,7.79*z-.28*roll,rng)
    t = z+.056*roll+.031*fingers
    u = x+.065*roll+.044*fingers
    core = cluster(u,t,HEADS)
    lobules = turrets(u,t,HEADS,N_HEADS,rng)
    return (.89*core+.94*lobules)*np.exp(.24*fingers)


def skin(x, z, rng):
    """Cell weathering in the curl of each lobe. The small rolls collect
    in groups, tracing part of a leading edge with clear space between."""
    wave = eddies(.87*x+z*.42,2.3*z,rng)
    v = eddies(1.92*x+wave*.31,3.3*z+wave*.34,rng)
    base_layer = eddies(.44*x,z*6.+.23*v,rng)
    # A rolling line of several unequal heads on a single upwelling.
    u = x+.142*wave+.073*v
    t = z+.083*v+.041*base_layer
    heads = turrets(u,t,ROLLS,N_ROLLS,rng)
    core = .45*cluster(u,t,ROLLS)
    holes = (1.-cluster(u,t,BAYS))
    u2 = x+.076*wave+.031*v
    t2 = z+.038*base_layer+.028*v
    smaller = turrets(u2,t2,BREAKERS,N_BREAKERS,rng)
    mass = (.73*heads+.58*smaller+core)*np.exp(.24*v+.28*base_layer)*holes
    # The near face cuts across the bright, more distant saddle.
    mass *= 1.-plume(u2,t2,(-2.04,9.67,1.04,.39,.31,.9))
    return mass + upwellings(x,z)


def crownlets(u, t, rng):
    """Small breaking curls, concentrated on the west-facing edge of
    the high head. Shorter, deeper tips to the windward side."""
    s = eddies(2.87*u,t*7.,rng)
    v = t+.046*s
    peaks = cluster(u,v,CURLS)
    roughness = fade(.49+.62*s+.41*eddies(8.*u+1.4*s,v*12.,rng))
    return peaks*(.77+.42*roughness)


def upper_shear(x, z):
    """The churning edge of the wind shadow behind the highest knot."""
    rng = np.random.default_rng(CAP_SEED)
    swell = eddies(2.51*x,6.26*z,rng)
    ice = eddies(6.6*x+.41*swell,z*12.5,rng)
    u = x+.071*swell+.036*ice
    t = z+.038*swell+.021*ice
    hood = cluster(u,t,LEE)+turrets(u,t,LEE,N_LEE,rng)
    hood *= .53+.61*fade(.47+.75*ice)
    return hood


def stream(u, z, source, rng, broken):
    """Differential drift of a plume smears the upwind edge into bands.
    The ice is sparse between these bands, with denser tips emerging."""
    fibre = eddies(.74*u+.88*z,19.*z,rng)
    sheet = eddies(.44*u,7.1*z-.11*fibre,rng)
    v = z+.031*sheet+.006*fibre
    density = cluster(u,v,source)
    gust = fade(.49+.91*sheet+.35*fibre)
    return density*(.28+.91*gust)*(.51+.54*broken)


def low_skirt(x, v, rng):
    """Wind pulls the banks into low streaks trailing from the heads."""
    shear = eddies(x*.85,v*14.,rng)
    low = v+.014*shear
    s = cluster(x,low,SKIRT)
    return s*fade(.71+.59*shear)


def downflows(x, z):
    """The lower curls feed a less distinct ice shelf. Light leaks
    through long openings left by the faster air above the shelf."""
    rng = np.random.default_rng(DRAFT_SEED)
    wide = eddies(.48*x,2.96*z,rng)
    rake = eddies(.79*x+.14*wide,8.74*z+.26*wide,rng)
    thin = eddies(.91*x+z,18.3*z+.55*rake,rng)
    u = x+.17*rake+.29*wide
    v = z+.073*wide+.037*rake+.017*thin
    tails = cluster(u,v,DRAFTS)
    tails *= .48+.47*fade(.44+.66*rake)+.23*fade(.38+.81*thin)
    # A little returning copper seen through a thinning of the sheet.
    curl = z+.018*thin+.051*wide
    gap = plume(x,curl,(-3.43,9.14,3.26,.16,-3.7,.82))
    tails *= 1.-gap
    return tails


def shelf(x, z, mass):
    """Dense ice rolls over a layer of drier air. Break the base of
    the central head into curled edges with a slanting gap behind."""
    rng = np.random.default_rng(SHELF_SEED)
    flow = eddies(.78*x,5.3*z,rng)
    rake = eddies(2.3*x+.18*flow,17.2*z-.26*flow,rng)
    u = x+.163*flow+.084*rake
    v = z+.046*flow+.031*rake+.037*np.sin(.95*x+.74)
    area = plume(x,z,(-.76,9.37,3.61,.316,-1.88,1.))
    slot = plume(u,v,(-1.16,9.415,1.47,.105,-1.94,1.))
    tail = cluster(u,v,SHELF)+turrets(u,v,SHELF,SHELF_CURLS,rng)
    flutter = fade(.53+.56*flow+.42*rake)
    mass *= 1.-area*(.26+.29*flutter)
    mass *= 1.-.67*slot
    # Turbulent air pushes up where the shallower streaks meet.
    curl = eddies(x*4.2,z*6.8,rng)+.45*eddies(x*7.3,z*15.7,rng)
    X = x+.11*flow+.096*curl
    Z = z+.053*curl+.019*rake
    knots = cluster(X,Z,LOW_HEADS)+turrets(X,Z,LOW_HEADS,N_LOW_HEADS,rng)
    rolls = tail*(.18+.91*flutter)+knots*np.exp(.31*curl)
    return mass+rolls,rolls


def outlier(x, z, u, v):
    """A short-lived updraught. Little lobes still feed a long wisp
    from the low side of the head as the upper edge blows away."""
    rng = np.random.default_rng(TUFT_SEED)
    whorl = eddies(3.8*x,6.1*z,rng)
    ruffle = eddies(7.3*x+.47*whorl,12.1*z,rng)
    p = .91*x+.09*u+.047*whorl+.032*ruffle
    q = .92*z+.08*v+.031*whorl+.022*ruffle
    ice = plume(.64*p+.36*u,.67*q+.33*v,OUTLIER)
    ice += cluster(p,q,OUTLIER_TIP)+turrets(p,q,OUTLIER_TIP,N_TUFT,rng)
    ice *= 1.-plume(p,q,(-9.89,10.055,.085,.127,.62,.81))
    ice += stream(p,z,TUFT_VEIL,rng,fade(.44+.63*whorl))
    ice *= 1.-.77*fade((10.015-z)/.23)
    return ice*np.exp(.3*whorl+.26*ruffle)*fade(.82+.45*ruffle)


def western(x, z, slab, rng):
    """Rear anvil, four broken heads, their near faces and a dark foot."""
    if slab==2:
        return skin(x,z,rng),.68
    u,v,fleck = wind(x,z,rng)
    w = z*.78+v*.22
    tear = fade(.42+.79*eddies(x*.84,w*12.,rng))
    if slab == 0:
        mass = cluster(u,v,((-3.6,9.48,7.36,.77,-1.31,.78),
                            (4.83,9.43,6.61,.65,-2.4,.63)))
        streak = stream(u,w,SPLITS,rng,tear)
        streak += stream(u,.77*z+.23*w,VEILS,rng,tear)
        streak += stream(u,z*.87+w*.13,TIPS,rng,tear)
        return (mass+streak)*np.exp(fleck*.3), .32
    us = x*.56+u*.44
    vs = z*.38+v*.62
    if slab == 1:
        mass = cluster(u,v,LOBES)*.83
        mass += turrets(us,vs,LOBES,N_TURRETS,rng)*.66
        crown = stream(u,.49*v+.51*z,CAPS,rng,tear)
        # The highest fan is blown away on its right side.
        crown *= 1.-plume(u,v,(-2.05,10.58,1.48,.48,-.16,1.))
        mass += crown+stream(u,w,SPURS,rng,tear)
        mass *= (1.-cluster(u,v,SADDLES))*(1.-cluster(u,v,BAYS))
        mass += outlier(x,z,u,v)
        exposed = crownlets(us,.68*z+.32*v,rng)
        mass *= 1.-plume(us,vs,(-2.33,10.66,1.03,.39,.42,.78))
        # A sliver of shadow just under the cap separates its thin edge
        # from the broad upper return, clearest at H155.
        exposed *= 1.-plume(us,vs,(-3.52,10.552,.73,.07,.33,.71))
        mass += exposed
        # A ragged notch in the taller head, leading to the next catch.
        mass *= 1.-plume(us,vs,(-5.22,10.39,.93,.47,.18,.86))
        # Open the low side of the notch. A wisp remains across it.
        mass *= 1.-plume(u,v,(-5.64,10.06,.65,.27,-.5,.69))
        mass *= 1.-plume(us,vs,(-3.71,10.66,.35,.28,.37,.85))
        return mass*np.exp(fleck*.31), 1.
    mass = cluster(u,v,SHOULDERS)*.83+.87*stream(u,z*.83+w*.17,SHADOWS,rng,tear)
    mass += turrets(us,vs,SHOULDERS,N_FRONT,rng)
    mass *= 1.-cluster(u,v,BAYS)
    mass += low_skirt(u,.76*z+.24*w,rng)
    mass += downflows(x,z)*1.26
    foot = plume(u,w,(.61,8.94,13.11,.278,-5.18,.72))
    mass += foot*(.31+.79*fade(.55+tear))
    return mass*np.exp(fleck*.25), .14


def distant(x, z, i, rng, top, bottom, width):
    """Low contrast remote concentrations within the seam."""
    u,v,fleck = wind(x,z,rng)
    depth = top-bottom
    lumps = []
    for j in range(N_DISTANT[i-1]):
        centre = rng.uniform(-.43,.43)*width
        lumps.append((centre,bottom+depth*rng.uniform(.32,.68),
                      rng.uniform(.056,.24)*width,depth*rng.uniform(.14,.34),
                      rng.uniform(-2.3,-.31),rng.uniform(.22,.59)))
    mass = cluster(u,v,lumps)+plume(u,v,(0.,bottom+.44*depth,
                       .46*width,.32*depth,-1.7,.27))
    wisps = fade(.47+.67*eddies(.54*x+.23*fleck,z*9.3,rng))
    # Distant horizontal anvil plane, below the tenuous higher towers.
    low = z+.47*(v-z)
    wispy = fade(.49+.67*eddies(u*.8,z*16.,rng))
    tongue = plume(u,low,(-.05*width,bottom+.32*depth,
                          .49*width,.105*depth,-3.3,.55))
    mass *= (.42+1.21*wisps)
    mass += tongue*wispy
    mass *= (.24 if i==1 else .33)
    return mass,(.11,.26,.5,.61)[i-1]


def spread(a, rx, rz):
    """Separable tent filter. Scale is in samples on the sheared section."""
    def box(x,r):
        x = np.pad(x,((0,0),(r+1,r)),mode='edge')
        s = np.cumsum(x,axis=1,dtype='d')
        k = 2*r+1
        return ((s[:,k:]-s[:,:-k])/k).astype('f')
    rx,rz = max(1,round(rx)),max(1,round(rz))
    return box(box(box(box(a,rx),rx).T,rz),rz).T


def sun_slope(az):
    """Shear of a vertical section along the common solar ray."""
    return math.sin(math.radians(base.SUN_AZ-az))/math.tan(math.radians(base.SUN_EL))


def attenuation(tau, dx, dz, az):
    """Projected optical thickness looking along the light, on each
    individual bank shell. Two broad lobes approximate indirect sky."""
    slope = sun_slope(az)
    x = np.arange(tau.shape[1])
    y = np.arange(tau.shape[0])[:,None]
    def offset(a,by):
        pos = np.clip(x+by*y,0,tau.shape[1]-1.001)
        j = pos.astype('i')
        t = pos-j
        return a[y,j]*(1-t)+a[y,j+1]*t
    k = slope*dz/dx
    aligned = offset(tau,k)
    path = np.cumsum(aligned[::-1],axis=0)[::-1]-.5*aligned
    T = offset(path,-k)*dz
    clear = np.exp(-4.2*spread(T,.065/dx,.03/dz))
    soft = np.exp(-2.1*spread(T,.32/dx,.19/dz))
    return clear,soft,slope


def relief(tau, dx, dz, slope):
    """The near surface swells outward where the cloud thickens. Probe
    different path lengths in the curls and on the broader shelves."""
    surf = np.log1p(tau)
    lit = 0.
    for size,weight in ((.26,.39),(.105,.29),(.047,.19),(.023,.13)):
        b = spread(surf,size/dx,size*.72/dz)
        nz,nx = np.gradient(b,dz,dx)
        lit += weight*fade(.47-1.46*size*(nz+slope*nx))
    return lit


def face_texture(i, slab, tau, x, z, dx, dz, slope):
    """The windward underside is dark even inside a bright cap. Compute
    the small shadows cast by clumps lying across the projected ray."""
    rng = np.random.default_rng(CURL_SEED+100*i+slab)
    curl = eddies(x*2.63,z*3.96,rng)
    curl += .41*eddies(x*6.2,z*11.4,rng)
    flare = np.log1p(tau)*np.exp(.26*curl)
    dz0,dx0 = np.gradient(spread(flare,.038/dx,.034/dz),dz,dx)
    value = fade(.48-.136*(dz0+slope*dx0))
    rough = fade(.44+curl*.55)
    sky = .18+.63*value+.25*rough
    return sky


# Individual thermals within the upper 800 m of the existing four heads.
# Transverse position, ASL, horizontal and vertical radii, tilt, opacity.
# The tall tips have a very small footprint. Others spill sideways, with
# flat sections of calm air in between. All lengths in these tables in km.
HIGH_CELLS = (
    (-8.03,10.10,.34,.092,-1.83,.68),
    (-7.21,10.08,.19,.166,-.97,.76),
    (-6.95,10.13,.114,.137,-.25,1.09),
    (-6.81,10.02,.284,.159,-.36,.82),
    (-6.11,10.08,.38,.128,-1.7,.68),
    (-5.48,9.90,.206,.084,-.38,1.18),
    (-4.73,10.25,.179,.243,-.22,1.11),
    (-4.42,10.36,.219,.243,-.4,1.17),
    (-4.25,10.48,.11,.132,-.38,1.11),
    (-4.14,10.58,.164,.104,-.86,1.04),
    (-3.56,10.51,.325,.226,-.29,1.16),
    (-3.41,10.68,.14,.174,-.16,1.34),
    (-3.25,10.66,.081,.129,-.45,.94),
    (-3.04,10.36,.137,.25,-.28,1.09),
    (-2.56,10.20,.35,.138,-.9,.85),
    (-1.12,10.21,.46,.124,-1.49,.81),
    (-.15,10.18,.19,.201,-.33,1.04),
    (.12,10.26,.27,.25,-.47,1.07),
    (.26,10.41,.102,.173,-.37,.94),
    (1.14,10.22,.55,.143,-1.76,.84),
    (2.51,10.01,.27,.19,-.71,.79),
    (3.62,9.78,.351,.091,-1.59,.64),
    (6.71,10.03,.292,.149,-.56,1.14),
    (7.86,10.01,.41,.154,-1.11,.77))
FRONT_CELLS = (
    (-7.48,9.89,.22,.116,-.76,.63),
    (-6.31,9.81,.137,.12,-.48,.85),
    (-6.02,9.75,.286,.163,-.39,.93),
    (-5.86,9.79,.148,.125,-.46,.91),
    (-4.48,9.92,.367,.142,-.54,.81),
    (-4.31,10.24,.14,.212,-.19,.97),
    (-4.09,10.36,.171,.225,-.3,1.17),
    (-3.92,10.51,.137,.162,-.6,1.06),
    (-3.66,10.41,.094,.141,-.29,.87),
    (-3.17,10.14,.246,.176,-.16,.92),
    (-2.939,10.233,.148,.269,-.33,.97),
    (-2.71,10.11,.254,.147,-.31,1.05),
    (-2.13,10.11,.169,.115,-.71,.79),
    (-1.65,9.85,.22,.167,-.31,.74),
    (-.88,10.04,.174,.27,-.12,1.08),
    (-.71,10.08,.191,.157,-.62,.69),
    (-.08,9.95,.407,.149,-.47,.83),
    (.99,9.92,.313,.157,-1.7,.86),
    (1.84,10.06,.528,.243,-.57,.93),
    (2.24,10.13,.222,.292,-.34,.87),
    (2.41,10.19,.101,.18,-.76,.82),
    (7.21,9.89,.47,.172,-.43,.94),
    (-4.82,10.261,.182,.164,-.46,.83),
    (-4.67,10.168,.141,.125,-.37,.59),
    (-5.16,10.257,.184,.072,-2.17,.48),
    (.78,10.191,.127,.129,-.62,.48),
    (1.99,9.86,.234,.163,-.76,.91),
    (2.43,9.98,.263,.083,-1.46,.56),
    (-7.60,10.141,.103,.099,-.34,.39),
    (-7.29,10.017,.256,.071,-2.3,.89),
    (-6.34,10.199,.212,.148,-.38,.88),
    (-6.29,10.296,.096,.108,.23,.99),
    (-6.19,10.04,.123,.158,-.12,1.02),
    (-6.86,10.063,.394,.064,-1.52,.69))


def convection(x,z,slab,dx,dz,slope):
    """Near surface and chord lengths of interlocking rising heads.
    Compute the fine directional occlusion here once, in the moving
    material frame, including the little overhangs between neighbours.
    Only coefficients of scattered radiance go to the shell on the farm.
    """
    rng = np.random.default_rng(SEED+831*slab)
    heads = HIGH_CELLS if slab==1 else FRONT_CELLS
    # Work only above the foot. The last two frequencies model the
    # eroded outer surface, roughly 80 and 40 metres across.
    j0 = max(0, int((9.32-float(z[0,0]))/dz))
    u,v = x[j0:],z[j0:]
    swell = noise(2.82*u+.9*v,4.83*v,rng)
    curl = noise(6.1*u+1.56*v,7.7*v+.32*swell,rng)
    fine = noise(12.3*u-4.7*v,6.8*u+11.5*v+.28*curl,rng)
    mist = noise(23*u+7*v,-11*u+21*v+.46*fine,rng)
    turb = noise(8.9*u+9*v,-12.1*u+7.9*v+.64*mist,rng)
    X = u+.039*swell+.016*curl+.021*turb+.011*mist
    Z = v+.034*curl-.022*swell-.022*fine+.012*mist-.011*turb
    face = np.zeros_like(X)
    tau = np.zeros_like(X)
    # All children sit on the edge of an upwelling. The front edge of
    # each roll occludes a different fraction of the bank behind.
    def lobe(a,b,w,h,s,weight,d):
        k = np.searchsorted(u[0], (a-w-abs(h*s)-.28,a+w+abs(h*s)+.28))
        sl = np.s_[:,k[0]:k[1]]
        y = Z[sl]-b
        r2 = ((X[sl]-a-y*s)/w)**2 + (y/h)**2
        chord = np.sqrt(np.maximum(1.-r2,0.))
        tau[sl] += (1.94*weight)*chord*fade((1.-r2)*2.6)
        face[sl] = np.maximum(face[sl],d*chord)
    for a,b,w,h,s,t in heads:
        depth = (w*h)**.5*rng.uniform(.74,1.26)
        lobe(a,b,w,h,s,t,depth)
        # Taller cauliflower and shorter offshoots of the same column.
        for j in range(rng.integers(5,12)):
            angle = rng.uniform(-.43,3.5)
            c = rng.uniform(.68,1.12)
            y = h*c*math.sin(angle)
            radius = min(w,h)*rng.uniform(.21,.57)
            x0 = a+w*c*math.cos(angle)+s*y
            lobe(x0,b+y,radius*rng.uniform(.79,1.74),radius,
                 rng.uniform(-.69,.37),t*rng.uniform(.39,.87),
                 depth*rng.uniform(.32,.83))
    # Small boils emerge at the edge of each cell. Perturb the chord
    # lengths and the front depth together, with less erosion inside.
    windward = noise(5.8*X+2.97*Z,7.9*Z-2.34*X,rng)
    slant = noise(13.8*X-4.1*Z+.56*windward,15.4*Z+7.3*X,rng)
    roll = np.abs(.71*windward+.44*slant+.23*turb)
    rough = np.exp(.21*fine+.15*mist-.49*roll)
    tau *= rough*1.27
    face *= np.exp(.164*fine+.12*mist-.25*roll+.049*slant)
    # Shadow march from the face towards the projected Sun. As the ray
    # climbs it moves away from the observer, so it can meet the same
    # column again. Use broad and fine probes to allow diffusion.
    back = (math.cos(math.radians(base.SUN_AZ-base.BANKS[0][0])) /
            math.tan(math.radians(base.SUN_EL)))
    broad = spread(face,.022/dx,.025/dz)
    nz,nx = np.gradient(.71*broad+.29*face,dz,dx)
    ndl = -(nz+slope*nx+back)/np.sqrt(1.+nx*nx+nz*nz)
    occ = np.zeros_like(u)
    for rise in (.042,.089,.157,.258,.401,.66):
        sx,sz = int(round(slope*rise/dx)),int(round(rise/dz))
        behind = np.roll(broad,(-sz,-sx),axis=(0,1))
        behind[-sz:] = 0.
        if sx>0:
            behind[:,-sx:] = 0.
        elif sx<0:
            behind[:,:-sx] = 0.
        occ = np.maximum(occ,(behind-broad+rise*back)/(.078+.4*rise))
    sun = (.07+.98*fade((ndl+.22)/1.04))*np.exp(-1.31*occ)
    sun = .82*sun+.18*spread(sun,.051/dx,.045/dz)
    result = np.zeros_like(x)
    light = np.zeros_like(x)
    result[j0:],light[j0:] = tau,sun
    return result,light


# Detached strips of saturated air. Last coordinate is an angle to
# horizontal, degrees. Negative is a low tip at screen right. Most of
# the drawn-out fan is just a few percent of the thickness of the heads.
FRAY = (
    (-12.32,10.01,.86,.063,-2.93,.58,1.4),
    (-11.08,10.29,1.41,.081,-2.7,.72,2.1),
    (-9.82,10.19,.82,.058,-3.12,.58,-.6),
    (-8.44,10.32,.57,.13,-1.04,.93,1.6),
    (-5.5,10.59,.82,.061,-3.03,.41,2.4),
    (-1.91,10.485,.91,.092,-2.41,.52,1.9),
    (2.91,10.31,1.21,.107,-3.67,.56,-1.4),
    (4.06,10.03,.71,.069,-2.1,.89,1.2),
    (8.93,10.42,1.83,.083,-4.6,.5,-1.7),
    (11.38,10.14,1.21,.13,-1.4,.69,2.6))
# The lower fragments follow the nearer face across the two bays.
SCUD = (
    (-11.98,9.83,.83,.086,-1.86,.76,-1.2),
    (-9.01,9.43,1.88,.079,-3.94,.81,2.5),
    (-7.51,9.81,.72,.128,-1.27,1.5,-.5),
    (-5.04,9.69,1.31,.131,-1.86,1.16,-1.8),
    (-3.18,9.992,.81,.073,-2.11,.92,1.62),
    (-2.58,9.916,.64,.052,-2.21,.81,-2.21),
    (-2.11,10.023,.37,.072,-3.68,.69,1.14),
    (-3.91,10.116,.73,.067,-1.33,.57,2.61),
    (-1.68,9.91,1.19,.052,-2.16,.62,-.71),
    (-.84,9.51,2.82,.114,-2.3,1.32,-.4),
    (3.54,9.74,1.56,.16,-1.3,.96,1.),
    (5.11,9.35,2.18,.103,-1.75,1.35,1.6),
    (10.03,9.66,1.91,.116,-1.97,.93,-1.1))


def fraying(x,z,slab):
    """Ice spilled over the top in the distance. Ragged, darker strips
    break away from the flat shelf nearest the aircraft. The two are at
    different ranges and expose different slits of the horizon in motion.
    """
    rng = np.random.default_rng(SEED+436+slab)
    swell = noise(.57*x+z*.22,3.6*z,rng)
    wave = noise(1.13*x+z*.62,9.7*z+.28*swell,rng)
    drape = noise(3.6*x+z+.74*wave,16.8*z-.77*swell,rng)
    grain = noise(7.2*x+1.6*z,22.3*z+.41*drape,rng)
    X = x+.18*wave+.052*drape+.044*grain
    Z = z+.045*swell+.038*wave+.021*drape+.013*grain
    gusts = fade(.46+.63*wave+.41*drape+.22*grain)
    scraps = np.zeros_like(x)
    for a,b,w,h,s,t,angle in (SCUD if slab else FRAY):
        V = Z-math.tan(math.radians(angle))*(X-a)
        scraps += plume(X,V,(a,b,w,h,s,t))
    if slab==3:
        # Small and ragged along the windward edge, especially where
        # the rising column meets the weaker flow below the summit.
        overlap = plume(x,z,(-2.79,9.992,1.84,.241,-1.21,1.))
        t = noise(6.82*x+2.*z+.62*grain,11.47*z-.52*wave,rng)
        mist = noise(12.3*x-3.61*z,19.24*z+.51*grain,rng)
        scraps *= 1.+overlap*(.23+.82*t+.54*mist).clip(-1.,1.62)
    if slab==0:
        # Upper winds off the tall updraught disperse its ice over
        # roughly 11 km, far enough to reach the isolated western tuft.
        y = .27*Z+.73*z-.038*(X+4.)+.0056*np.square(X+7.)
        scraps += plume(X,y,(-8.19,10.55,5.76,.095,-4.4,.57))
        scraps += plume(X,y,(-6.16,10.62,2.61,.041,-3.05,.61))
    # Dry air entrained along one boundary knocks out irregular
    # intervals, leaving a few short plumes descending from the rift.
    draw = noise(2.33*x+z*1.78+.55*wave,6.2*z+.38*drape,rng)
    bend = noise(1.9*x-z*.74+.34*draw,12.95*z+.88*grain,rng)
    flecks = fade(.47+.67*draw+.4*bend+.44*drape)
    return scraps*(.14+.98*gusts)*(.078+1.12*flecks)*np.exp(.28*grain+.21*draw)


def shelf_shadow(x,z):
    """Shallow band just below the condensing layer. The ice vanishes
    quickly into dry air apart from streaks where it falls out below."""
    rng = np.random.default_rng(SEED+1672)
    a = noise(x*.37,z*2.6,rng)
    b = noise(x*1.18+z*.36,z*4.76+a*.37,rng)
    c = noise(x*3.11,z*9.9+b*.37,rng)
    v = z+.071*a+.037*b+.016*c
    u = x+.23*b+.09*c
    shelf = cluster(u,v,((-5.41,9.41,3.67,.254,-1.77,1.26),
                         (-.16,9.26,4.25,.23,-1.31,1.49),
                         (6.3,9.22,5.6,.164,-1.39,.88)))
    shelf *= fade((z-9.091+.028*b+.02*c)/.134)
    shelf *= 1.-cluster(u,v,BAYS)
    return shelf*(.44+.78*fade(.57+.31*a+.41*b+.14*c))


# Top ice carried by the faster eastward flow out of the dense heads.
# Measured from the four rise centres, seven irregularly frayed ends
# include an older, lower strand blowing through the left-hand saddle.
# x, z, distance blown, vertical rise, width, bow, optical depth.
SHEARS = ((-6.78,10.17,2.96,.05,.11,.128,.97),
          (-4.48,10.47,1.87,-.053,.071,.068,.79),
          (-3.29,10.722,2.48,-.094,.066,.102,.82),
          (.21,10.464,2.13,.042,.096,.073,.87),
          (7.06,10.196,3.87,-.139,.088,.184,.96),
          (-4.69,10.391,1.42,-.153,.066,.111,1.31),
          (2.64,10.182,2.29,.07,.112,.125,1.12))


def filaments(x,z):
    """A comb of ice opens up downwind of each crest. Follow the same
    curved streamlines, but let uneven mixing disperse the tails.
    """
    rng = np.random.default_rng(SEED+3)
    roll = noise(x*1.9,z*3.6,rng)
    shear = noise(x*.53,z*12.3-.67*roll,rng)
    gale = noise(4.72*x+1.42*z,z*19.8+.21*roll,rng)
    result = np.zeros_like(x)
    for a,b,w,dz,h,arc,t in SHEARS:
        start,stop = np.searchsorted(x[0],(a-w-.3,a+.46))
        s = np.s_[:,start:stop]
        r = (a-x[s])/w
        p = sat(r)
        v = z[s]-b-dz*p-4.*arc*p*(1.-p)
        v += .032*roll[s]+.016*shear[s]+.009*gale[s]
        v /= h*(.74+.71*p)
        comb = fade(.51+.6*shear[s]+.49*gale[s]+.37*np.sin(6.17*v+roll[s]))
        length = fade(1.+r*6.)*fade((1.-r+.15*roll[s])*1.47)
        result[s] += t*length*(.12+1.16*comb)*np.exp(-v*v)
    return result


def falling_ice(x,z):
    """Two patches at the near, cooler edge trail off under the bank.
    Slower air at the bottom leaves the strands lagging to the right.
    """
    rng = np.random.default_rng(SEED+163)
    # The wind weakens unevenly under the shelf. Pull out a few
    # off-axis streaks, then lose them behind the dust.
    height = 9.65-z
    bend = noise(.75*x,2.2*z,rng)
    roll = noise(2.8*x+.47*bend,4.3*z,rng)
    u = x-(1.42+.52*bend)*height**2+.055*roll+.17*height
    swell = noise(1.3*u,1.21*z,rng)
    ribs = noise(6.27*u+.69*swell,2.52*z,rng)
    trace = noise(17.82*u-.52*ribs,5.29*z,rng)
    v = z+.016*ribs+.072*swell+.042*roll
    ice = cluster(x,v,((-5.08,9.38,.89,.263,-.87,.59),
                       (1.57,9.29,1.75,.268,-.98,.61)))
    haze = fade(.39+.39*swell+.28*ribs+.18*trace+.12*bend)
    return ice*(.17+.76*haze)*fade((z-8.913)/.392)


def optics(i, slab, x, z, w, bottom, top):
    rng = np.random.default_rng(SEED+100*i+slab)
    tau,level = (western(x,z,slab,rng) if i==0 else
                 distant(x,z,i,rng,top,bottom,w))
    dx,dz = float(x[0,1]-x[0,0]),float(z[1,0]-z[0,0])
    edge = (fade((w*.5-abs(x))/(w*.08)) *
            fade((z-bottom)/(.305 if i==0 else .39)) *
            fade((top-z)/(.117 if i==0 else .235)))
    rel = sat((z-bottom)/(top-bottom))
    if i==0 and slab==1:
        hood = upper_shear(x,z)
        blown = filaments(x,z)
        tau += hood+blown
    if i==0 and slab==3:
        tau,roll = shelf(x,z,tau)
    if i==0 and slab in (0,2,3):
        # Below the core, let fine ice dissolve into longer low streaks.
        # Keep the thinnest overlapping tails out of one another's way.
        low = fade((.40-rel)/.25)
        low_shape = spread(tau,.064/dx,.021/dz)
        tau += .62*low*(low_shape-tau)
        if slab != 3:
            tau *= 1.-.27*low
    if i==0 and slab in (1,2):
        slope = sun_slope(base.BANKS[0][0])
        plume_depth,cell_sun = convection(x,z,slab,dx,dz,slope)
        # Higher thermals are separated by cooler downdraughts.
        notch = plume(x,z,(-3.81,10.82,.23,.24,-.31,.97))
        notch += plume(x,z,(-2.37,10.56,.84,.31,-.4,.96))
        notch += plume(x,z,(-.56,10.47,.46,.31,-.46,.88))
        tau *= 1.-notch
        tau += plume_depth
        # A pair of long gaps through the right cap and a short
        # break between the two curls above the smaller western spur.
        rake = noise(2.43*x+z,9.2*z,np.random.default_rng(SEED+226+slab))
        breaks = plume(x,z+.054*rake,(1.37,10.42,.74,.419,-.93,.92))
        breaks += plume(x,z+.031*rake,(2.68,10.39,.49,.323,-1.24,.81))
        breaks += plume(x,z+.062*rake,(-7.16,10.31,.324,.23,-.23,.76))
        tau *= 1.-breaks
        plume_depth *= 1.-breaks
        # Only the main pair of peaks reach the thin upper layer.
        # Let detached droplets sublimate in the drier air above it.
        dry = fade((z-10.61+.037*rake)/.205)*fade((x+2.08)/.87)
        tau *= 1.-.94*dry
    if i==0 and slab in (0,3):
        scraps = fraying(x,z,slab)
        if slab==0:
            # Clear some daylight between the detached parts of the
            # old outflow, leaving a little aerosol in the gaps.
            tau *= 1.-.8*fade((z-9.85)/.44)
        else:
            base_shadow = shelf_shadow(x,z)
            fall = falling_ice(x,z)
            tau += base_shadow+fall
        tau += scraps
    tau *= edge
    a = 1.-np.exp(-tau)
    sky,ambient,slope = attenuation(tau,dx,dz,base.BANKS[i][0])
    lit = relief(tau,dx,dz,slope)
    small = face_texture(i,slab,tau,x,z,dx,dz,slope) if i==0 else .5
    # Diffuse hemisphere and reddish dust below the ice.
    blue = .011+.061*rel+.091*rel*(.5*ambient+.5*lit)*(.26+1.2*lit)
    dust = .008+.065*rel**1.63
    key = level*(.014+.95*lit**1.13)*(.09+.16*ambient+.75*sky)*(.13+rel**1.22)
    if i==0:
        # A torn hole in the overlying shear lets one lobe pick up the light.
        shade = eddies(x*.73,z*1.83,rng)
        hot = .061+1.86*np.exp(-((x+4.01-.82*shade)/3.12)**2)
        hot += 1.1*np.exp(-((x+4.17)/1.94)**2-((z-10.01)/.27)**2)
        hot += .26*np.exp(-((x-6.5)/3.15)**2)+.77*np.exp(-((x+9.81)/.39)**2)
        key *= hot*(.68+.49*fade(.53+shade))*(.62+.38*fade(a*2.))
        # Fine sunward folds read within the light before a larger
        # shadow has time to form, especially on the broad cap.
        fleecing = eddies(4.*x+.9*shade,9.*z,rng)
        key *= .77+.35*fade(.55+.68*fleecing)
        key *= .56+.9*small
        if slab == 2:
            # The small ice cells shadow the folds beneath them.
            key *= .53+.85*small
            # Angular sky caught between the small heads and the
            # spreading fan. Preserve a few clear slivers of light.
            ice = plume(x,z,(-3.37,10.57,1.11,.26,-.26,1.))
            ice += plume(x,z,(-2.89,10.33,.41,.17,-.84,.74))
            key *= 1.-.61*ice*fade(.64-.8*fleecing)
            # Shade returns in the backs of the lifted tongues.
            key *= .77+.35*fade(.57+1.3*fleecing)
            blue *= .75+.33*small
        if slab == 1:
            key *= 1.-.69*plume(x,z,(-5.47,10.,1.29,.51,-.85,1.))
            key *= 1.-.67*plume(x,z,(-2.17,10.38,1.14,.59,-.74,1.))
            # The leeward face sees a softer, cooler swathe of sky.
            key *= 1.-.94*fade(1.65*hood)*(.71+.29*fade(.49+fleecing))
            # A slip in the shadow exposes the windward side.
            curl = plume(x,z,(-3.93,10.412,1.24,.421,-.58,1.))
            key *= 1.+.94*curl*small+.43*fade(hood)*small**2
        # The clear shaft is narrow. Its sides light the mist but only
        # the wind-cut upper face of the middle rise sees the source.
        peak = np.exp(-((x+3.61+.45*shade)/2.19)**2)
        high = fade((rel-.45)/.35)
        key *= (.44+.56*peak+.15*high)*(.66+.48*high)
        if slab in (1,2):
            # The thin edges return a narrow band of light while the
            # shadow wraps well up the face of the column underneath.
            cover = 1.-np.exp(-1.45*plume_depth*edge)
            scatter = (.012+1.26*cell_sun**1.36)*(.12+1.13*high)
            scatter *= (.106+.94*peak+.101*fade((x+1.8)/1.4))
            scatter *= .41+.81*small
            scatter *= (.66+.37*sky)*(.94 if slab==1 else .8)
            key += cover*(scatter-.81*key)
            blue *= 1.+cover*(.64*cell_sun-.29)
            dust *= 1.-.14*cover
        # A cold fold separates the two high thermals. One side
        # catches the full light, the other a warmer, thinner fringe.
        pocket = plume(x+.11*shade,z+.056*fleecing,(-4.39,10.31,1.42,.51,-.38,.61))
        key *= 1.-pocket
        key *= .84+.38*fade((small-.43)*2.6)
        blue *= .55+.38*small
        if slab==1:
            # Narrow paths through ice pick up the warm horizon. Keep
            # some feathery translucent threads against the clear air.
            lace = (1.-np.exp(-1.56*blown))*sky
            blue *= 1.-.46*lace
            dust *= 1.-.24*lace
            key = key*(1.-.73*lace)+(.055+.27*peak)*lace*(.46+small)
            tuft = plume(x,z,(-9.91,10.081,.54,.154,-1.65,1.))
            key += .139*tuft*sky*(.19+.81*lit)*(.42+small)
        # Higher optical depth attenuates a ray traveling obliquely
        # through the distant veil, softening the peaks of the light.
        key = key/(1.+.138*key)
        # Diffuse colour continues into the face even below a sharp lip.
        key = .946*key+.054*spread(key,.091/dx,.067/dz)
        # Air scatters the low horizon through thin ice nearer the umber.
        dust += (.116,.022,.016,.009)[slab]*np.exp(-((rel-.41)/.32)**2)
        a *= .997-.16*fade((.27-rel)/.26)
        # The lower parts remain sunk in shadow.
        h = fade((rel-.068)/.465)
        blue *= .54+.46*h
        dust *= .68+.32*h
        # The last light from the horizon is scattered back into the
        # falling ice, particularly along thin, fraying lower edges.
        umber = fade((.7-rel)/.56)
        amber = umber*(.64+.56*(1.-a))
        dust += amber*(.067,.047,.034,.018)[slab]
        blue *= 1.-.54*umber
        # The unlit sides scatter copper from the lower half of the sky.
        dust += (.031,.044,.027,.006)[slab]*(1.-a*.65)*fade((.86-rel)/.36)
        key *= 1.-.69*umber
        a *= 1.-.11*umber
        # Sky reflected by ice on the underside vs. copper light passing
        # through. Keep the lower shadow cool even against the dust.
        underside = fade((.54-rel+.033*shade)/.31)
        dust *= 1.-.64*underside
        blue *= .77+.28*high+.31*underside
        if slab==3:
            # A small amount of light reaches the upper side of the
            # rolls through the openings in the overhanging ice.
            edge_light = fade(roll)*(.15+.85*lit)*(.16+.84*small)
            blue += .022*edge_light
            key += .067*edge_light*(.13+.87*sky)
            dust += .012*edge_light
            shadow = 1.-np.exp(-1.06*base_shadow)
            curtain = 1.-np.exp(-2.42*fall)
            blue += .009*curtain
            dust += .012*curtain
            blue *= 1.-.36*shadow
            dust *= 1.-.52*shadow
            key *= 1.-.75*shadow
            # Light enters sideways at the thin lip. Vary the colour
            # between diffuse blue on the near roll and warm haze below.
            fringe = (1.-np.exp(-1.21*scraps))*(.14+.86*lit)
            key += .041*fringe*peak*(.56+small)
            blue += .023*fringe*(.54+small)
            dust *= 1.-.53*fringe
        if slab==0:
            lane = fade(1.22*scraps)
            dust *= 1.-.19*lane
            key *= 1.-.57*lane
            blue *= 1.-.24*lane
        # Atmospheric scattering rolls off the broad, nearly white
        # highlights. Keep the luminous accents on the finer folds.
        diffuse = spread(key,.116/dx,.086/dz)
        key = key / (1.+.58*diffuse)
        # Returns at grazing incidence come from the outer few tens of
        # metres of ice. Narrow the lit edge against its own shadow.
        if slab in (1,2):
            shallow = spread(key,.061/dx,.043/dz)
            exposed = fade((key-shallow)/(.052+shallow)+.5)
            light = .739+.51*exposed
            key *= light / (1.+.16*key)
            blue *= .88+.25*exposed
            # Much of the outer shoulder remains on the shadow side.
            side = fade((x+.54+.42*shade)/1.92)
            key *= 1.-.26*side
            blue *= 1.-.09*side
            # Diffuse sky reaches the whole flank. The thin direct
            # return splits into smaller patches beyond the main crest.
            mist = fade((x+.16+.38*shade)/2.69)
            mist *= fade((3.74-x+.31*shade)/1.13)
            key *= 1.-.56*mist
            blue *= 1.-.25*mist
            dust += .017*mist
            blue += .018*mist
            key += mist*.21*spread(key,.14/dx,.081/dz)
            # Farther west the rolls merge into scattered sky light.
            dusk = plume(x,z+.13*shade,(-7.32,10.18,1.34,.85,-.51,.49))
            key *= 1.-dusk
            blue *= 1.-.4*dusk
            dust += .025*dusk
        # Leave a shaded pocket between the rolls below the crown.
        gap = plume(x+.16*shade,z+.05*fleecing,(-2.57,9.988,1.93,.39,-.82,.77))
        key *= 1.-gap
        dust *= 1.-.39*gap
        blue *= 1.-.22*gap
    else:
        dust += (.19+.031*(i-2)) if i>1 else .095
        blue += (.138+.039*(i-2)) if i>1 else .064
    data = np.stack((a*blue,a*key,a*dust,1.-a),axis=-1)
    return data.astype('f')


def sum_sections(g, tex, opening):
    """Composite the four sections back to front before the camera ray
    continues. Each gets its own ray intercept on the moving bank.
    Distant banks only use the first section. Missing attributes there
    return (0,0,0), the transparent border around the packed data.
    """
    age = g.value('BANK_Parallax',0.,0)
    base.hkey(age,'default_value',[(0,0.),(base.C3,1.)])
    rgb = t = None
    for j,name in enumerate(LAYERS):
        def field(tag):
            node = g.node('Attribute',0)
            node.attribute_name = 'BANK_'+name+tag
            return node.outputs['Vector']
        drift = g.vec('SCALE',field('_Drift'),age,1)
        uv = g.vec('ADD',field('_Ray'),drift,2)
        data = g.node('TexImage',3,'BANK_'+name)
        data.image = tex
        data.extension = 'EXTEND'
        g.bind(data,[(0,uv)])
        light, through = data.outputs
        if name=='Tumbling':
            # The near curls are in the lee of the taller cells.
            # Scattered light precedes the direct return into this fold.
            wrap = g.node('MapRange',4,'BANK_Near light')
            wrap.interpolation_type = 'SMOOTHSTEP'
            k = g.bind(wrap,[(0,opening),(1,.42),(2,1.08),(3,.61),(4,1.07)])
            scale = g.bind(g.node('CombineXYZ',5),[(0,1.),(1,k),(2,1.)])
            light = g.vec('MULTIPLY',light,scale,6)
        if j == 0:
            rgb,t = light,through
        else:
            rgb = g.vec('ADD',g.vec('SCALE',rgb,through,3+j),light,4+j)
            t = g.math('MULTIPLY',t,through,3+j)
    return rgb,t


def cloud_shader(tex):
    """Common shadow in filter space. Premultiplied diffuse sky and
    transmitted direct light go to camera only. No light sampling."""
    g = shared._Graph('BANK_EMIT_Penumbra')
    g.mat.cycles.emission_sampling = 'NONE'
    co = g.node('TexCoord',0,'BANK_Projection')
    co.object = bpy.data.objects[base.CONE+'.Filter']
    radius = co.object.parent['radius_m']
    xy = g.vec('MULTIPLY',co.outputs['Object'],(1.,1.,0.),1)
    d = g.math('SUBTRACT',g.vec('LENGTH',xy,None,2),radius,3)
    d = g.math('DIVIDE',d,shared.SHADOW_RANGE,4)
    src = co.object.data.materials[0].node_tree.nodes['Direct fraction']
    beam = g.ramp(d,[(s.position,s.color[:3]) for s in src.color_ramp.elements],5,'BANK_Solar fraction')
    beam = g.math('MULTIPLY',beam,base.SUN_POWER/math.pi,6)
    gain = g.value('BANK_Crest',CREST_GAIN,6)
    op = g.value('BANK_Return',0.,6)
    action = base.hkey(op,'default_value',OPENING,'BEZIER')
    action.name = 'BANK_Pale return'
    scatter,t = sum_sections(g,tex,op)
    sep = g.node('SeparateXYZ',8)
    g.bind(sep,[(0,scatter)])
    fill, catch, dust = sep.outputs
    # Tie the opening to the elevation of the ice and the Hcone path.
    position = g.node('NewGeometry',5).outputs['Position']
    z = g.vec('DOT_PRODUCT',position,(0.,0.,.00046),6)
    delay = g.math('SUBTRACT',g.math('SUBTRACT',-1.54,z,7),
                   g.math('MULTIPLY',beam,10.8,7),8)
    # The first light reaches the western ends and the tallest part
    # of the cap. Delayed by depth and projected shadow, the secondary
    # heads and the isolated tuft recover closer to H113 and H141.
    phase = g.node('MapRange',9,'BANK_Release')
    phase.interpolation_type = 'SMOOTHSTEP'
    lag = g.bind(phase,[(0,delay),(1,1.02),(2,1.66),(3,-.07),(4,.71)])
    width = g.math('SUBTRACT',1.,lag,10)
    rise = g.math('DIVIDE',g.math('SUBTRACT',op,lag,10),width,11)
    edge = g.node('MapRange',12,'BANK_Graze')
    edge.interpolation_type = 'SMOOTHSTEP'
    caught = g.bind(edge,[(0,rise),(1,-.1),(2,1.1),(3,0.),(4,1.)])
    # Broad diffuse scattering precedes the broken direct return.
    diffuse = g.math('MULTIPLY',op,.355,11)
    thin_light = g.math('MULTIPLY',caught,.76,13)
    opened = g.math('ADD',diffuse,thin_light,14)
    power = g.math('MULTIPLY',g.math('ADD',.035,beam,7),opened,15)
    ivory = g.math('MULTIPLY',g.math('MULTIPLY',catch,gain,9),power,16)
    col = g.vec('SCALE',(.62,.777,1.13),fill,9)
    air = g.vec('SCALE',(1.,.53,.29),dust,9)
    warmth = g.node('MixRGB',15,'BANK_Warmth')
    # Shorter paths at the top retain a pale peach edge. The light
    # reaching into the lee below has travelled through more dust.
    upper = g.node('MapRange',13,'BANK_High ice')
    upper.interpolation_type = 'SMOOTHSTEP'
    high = g.bind(upper,[(0,z),(1,-4.3),(2,-3.76),(3,.16),(4,1.)])
    tint = g.math('MULTIPLY',high,opened,14)
    colour = g.bind(warmth,[(0,tint),(1,(1.,.34,.22,1.)),(2,(1.,.607,.384,1.))])
    glint = g.vec('SCALE',colour,ivory,17)
    rgb = g.vec('ADD',g.vec('ADD',col,air,10),glint,18)
    emit = g.bind(g.node('Emission',19),[(0,rgb)])
    # Slightly higher extinction at short wavelengths through the veil.
    thin = g.math('MULTIPLY',g.math('SUBTRACT',1.,t,11),t,12)
    tint = g.vec('SCALE',(.044,.002,-.048),thin,13)
    trans = g.vec('ADD',tint,t,14)
    transparent = g.bind(g.node('BsdfTransparent',19),[(0,trans)])
    g.to_surface(g.bind(g.node('AddShader',20),[(0,emit),(1,transparent)]),21)
    # Space the tall image, mapping and geometry nodes in the editor.
    for node in list(g.tree.nodes):
        node.location.y *= 2.1
        if not node.name.startswith('BANK_'):
            node.name = 'BANK_' + node.name
    return g.mat


def project_height(obj, origin, r):
    """The translating deck also sinks as it moves away over the Earth."""
    points = []
    for h in HEIGHT_KEYS:
        motion = base.deck_offset(h,'BANK')
        dist = (origin+motion).to_2d().length
        points.append((h,origin.z+base.sag(r)-base.sag(dist)))
    base.hkey(obj,'location',points,index=2).name = obj.name+'_Fall'


def advect(obj, xyz, wind, az):
    """A few metres per second of differential flow. Measure geometry
    at contact and key one velocity field, held under the bulk drift."""
    span = HEIGHT_KEYS[-1]-base.C3
    dt = span/base.FPS
    obj.shape_key_add(name=obj.name+'_Contact',from_mix=False)
    obj.data.shape_keys.name = obj.name+'_Weather'
    key = obj.shape_key_add(name=obj.name+'_Shear',from_mix=False)
    key.slider_min = -1.
    # Compensate for the change in local vertical as the curved Earth
    # translates. The centre-height term is keyed on the object already.
    motion = base.deck_offset(HEIGHT_KEYS[-1],'BANK')
    ax = motion.dot(base.bearing(az+90.))
    ay = motion.dot(base.bearing(az))
    offset = wind*dt
    offset[:,2] -= (xyz[:,0]*ax+xyz[:,1]*ay)/base.EARTH_R
    key.data.foreach_set('co',(xyz+offset).astype('f').ravel())
    keys = [(h,(h-base.C3)/span) for h in (0,base.C3,HEIGHT_KEYS[-1])]
    base.hkey(key,'value',keys).name = obj.name+'_Flow'


def velocities(i, slab, az, x, f, lip):
    """Upper ice spreads downwind as new cells rise into it."""
    a = math.radians(az)
    east,north,_ = base.WIND['BANK']
    along = east*math.cos(a)-north*math.sin(a)
    away = east*math.sin(a)+north*math.cos(a)
    aloft = f+.5
    gust = (.66*f+.11*np.sin(.00142*x+slab))*(.52 if i else 1.)
    lift = 0.
    if not i:
        # A down-going current either side of a warm core.
        for j,(centre,_,width,_,_,_) in enumerate(LOBES):
            d = ((x-centre*1000.)/(width*560.))**2
            lift += RISE[j]*(1.-1.9*d)*np.exp(-d)
        lift *= (.21+.8*lip)*(.68,1.,.73,.31)[slab]
    envelope = fade(aloft/.41)*fade((1.-aloft)/.24)
    lift *= envelope
    across = along*gust
    if not i and slab in (1,2):
        # The individual crowns turn over on a smaller scale than the
        # lobe. Upflow spreads out on both sides of the rising column.
        # At 110 mm, 7 m/s at the cap gives ~3 px in five seconds.
        # Taper the vertical wind at the upper boundary of the ice.
        z = (aloft-1.)*(base.BANKS[0][2]-LOWER_LIMIT)
        for x0,z0,width,height,speed in (
                (-6910.,-836.,561.,416.,3.4),
                (-4160.,-402.,493.,354.,6.6),
                (-3180.,-196.,409.,321.,8.9),
                (-2270.,-826.,661.,429.,5.1),
                (227.,-419.,491.,334.,5.7),
                (1931.,-812.,649.,410.,3.3)):
            r = (x-x0+.46*(z-z0))/width
            v = (z-z0)/height
            wind = speed*np.exp(-r*r-v*v)
            lift += (1.-1.83*r*r)*wind*fade(-z/192.)
            across += 1.77*v*r*wind
        # The tattered top and the lower, nearer folds have a shear.
        across += (1.8 if slab==2 else -2.1)*fade((aloft-.5)/.45)
    return np.stack((across,away*gust,lift),-1)


def active_faces(data, nx, nz):
    """Exclude empty sections from the camera path. Leave a guard band
    wider than the image filter around every wisp, even at the ends."""
    occupancy = np.pad(data[...,3]<1.,((1,0),(1,0)))
    s = occupancy.cumsum(axis=0).cumsum(axis=1)
    nv,nu = data.shape[:2]
    def span(n,k):
        a = np.linspace(0,k-1,n+1)
        return np.maximum(0,a[:-1].astype(int)-3),np.minimum(k,a[1:].astype(int)+5)
    x0,x1 = span(nx,nu)
    z0,z1 = span(nz,nv)
    depth = (s[z1[:,None],x1]+s[z0[:,None],x0]
            -s[z0[:,None],x1]-s[z1[:,None],x0])
    return depth>0


def bilinear(data, u, v):
    """Sample the depth and local wind at an estimated ray intercept."""
    h,w = data.shape[:2]
    x,y = sat(u)*(w-1), sat(v)*(h-1)
    i,j = np.minimum(w-2,x.astype(int)),np.minimum(h-2,y.astype(int))
    a,b = (x-i)[...,None],(y-j)[...,None]
    return ((data[j,i]*(1-a)+data[j,i+1]*a)*(1-b)
           +(data[j+1,i]*(1-a)+data[j+1,i+1]*a)*b)


def ray_uv(h, x, y, z, wind, field, floor):
    """Sight through the rolled bank from the aircraft datum at H.
    Solve at the ends of the approach, then interpolate the intercepts
    over the small change of angle (~2 degrees). The two opening lenses
    are within 370 m of this datum against 135 km to the bank.
    """
    az,r,crest,width,_ = base.BANKS[0]
    move = base.deck_offset(h,'BANK')
    across,along = (move.dot(base.bearing(a)) for a in (az+90,az))
    dt = (h-base.C3)/base.FPS
    X = x+across+dt*wind[...,0]
    Y = r+y+along+dt*wind[...,1]
    drop = base.sag(np.hypot(X,Y))
    Z = z+dt*wind[...,2]-base.ALTITUDE-drop
    u,v = .5+x/width,(z-floor)/(crest-floor)
    for _ in range(5):
        depth,wx,wy,wz = bilinear(field,u,v).transpose(2,0,1)
        ratio = (r+along+depth+dt*wy)/Y
        u = .5+(X*ratio-across-dt*wx)/width
        v = (Z*ratio+base.ALTITUDE+drop*ratio**2-dt*wz-floor)/(crest-floor)
    # Limit overshoot to the transparent gutter between atlas sections.
    pad = 2.7/(MAIN_OPTICS[1]-1)
    return np.clip(u,-.01,1.01),np.clip(v,-pad,1.+pad)


def shell(collection, parent, atlas, y0, i):
    """One curved shell per bank. On the main bank trace four depth
    sections through a common sloping envelope. This keeps independent
    flow and parallax without four noisy transparent paths per pixel.
    """
    az,r,crest,width,depth = base.BANKS[i]
    tag = '%03d_' % az + ('Lip' if i==0 else 'Far')
    nx,nz = MAIN_GRID if not i else FAR_GRID
    nu,nv = MAIN_OPTICS if not i else FAR_OPTICS
    # Keep the low wisps inside the ENU envelope and above SILK. In
    # the south the lowest ice is on the near edge of the shelf.
    low_edge = r+depth*(.5 if i<2 else -.25)
    clearance = 11220. if i<2 else 11210.
    floor = max(LOWER_LIMIT,base.ALTITUDE+base.sag(math.hypot(low_edge,width*.5))-clearance)
    u,v = np.meshgrid(np.linspace(-.5*width,.5*width,nu,dtype='f'),
                      np.linspace(floor,crest,nv,dtype='f'))
    x,z = np.meshgrid(np.linspace(-width*.5,width*.5,nx+1),np.linspace(floor,crest,nz+1))
    f = (z-floor)/(crest-floor)-.5
    xc = x/width
    fields = []
    for slab in range(1 if i else N_LAYERS):
        data = optics(i,slab,u*.001,v*.001,width/1000,floor/1000,crest/1000)
        start = y0+slab*(nv+8)
        atlas[start:start+nv,:nu] = data
        ridges = spread(1.-data[...,3],.028*nu,.18*nv)
        lip = bilinear(ridges[...,None],xc+.5,f+.5)[...,0]
        roll = .032*np.sin(xc*12.+slab*4.+i)+.016*np.cos(xc*23.-i)-.049*(lip-.39)
        y = depth*((.355-.235*slab)+.14*f+roll) if not i else depth*(.72*f+roll)
        wind = velocities(i,slab,az,x,f,lip)
        fields.append(np.dstack((y,wind)))
    if not i:
        # Slope the envelope from the low near edge to the high far
        # edge, with a little room for wind within the assigned depth.
        y = .98*depth*f
        wind = fields[1][...,1:]
    origin = base.deck(az,r,crest)
    Z = z-crest-(base.sag(np.hypot(r+y,x))-base.sag(r))
    xyz = np.stack((x,y,Z),-1).astype('f')
    ids = np.arange(x.size).reshape(x.shape)
    faces = np.stack((ids[:-1,:-1],ids[:-1,1:],ids[1:,1:],ids[1:,:-1]),axis=-1)
    if i:
        faces = faces[active_faces(data,nx,nz)]
    used,indices = np.unique(faces.ravel(),return_inverse=True)
    points = xyz.reshape(-1,3)[used]
    obj = base._mesh(collection,tag,points.tolist(),indices.reshape(-1,4).tolist())
    advect(obj,points,wind.reshape(-1,3)[used],az)
    obj.parent = parent
    obj.location = origin
    obj.rotation_euler.z = -math.radians(az)
    project_height(obj,origin,r)
    base._camera_only(obj)
    for slab,field in enumerate(fields):
        def coordinates(h):
            a,b = (xc+.5,f+.5) if i else ray_uv(h,x,y,z,wind,field,floor)
            return np.stack(((.5+a*(nu-1))/atlas.shape[1],
                             (.5+y0+slab*(nv+8)+b*(nv-1))/atlas.shape[0],
                             np.zeros_like(a)),-1)
        def store(tag, vectors):
            name = 'BANK_'+LAYERS[slab]+tag
            attr = obj.data.attributes.new(name,'FLOAT_VECTOR','POINT')
            attr.data.foreach_set('vector',vectors.reshape(-1,3)[used].astype('f').ravel())
        uv = coordinates(0)
        store('_Ray',uv)
        if not i:
            store('_Drift',coordinates(base.C3)-uv)
    return obj


def build():
    """Build after base.build_base() and before base.setup_shot()."""
    c = bpy.data.collections.new('BANK')
    bpy.context.scene.collection.children.link(c)
    weather = bpy.data.objects.new('BANK_Advect',None)
    c.objects.link(weather)
    keys = [(h,base.deck_offset(h,'BANK')) for h in (0,base.C3,HEIGHT_KEYS[-1])]
    base.hkey(weather,'location',keys).name = 'BANK_Transit'
    # Procedural scattering data stored with the scene, no external texture.
    main_h,far_h = MAIN_OPTICS[1]+8,FAR_OPTICS[1]+8
    atlas = np.zeros((N_LAYERS*main_h+(1+N_SOUTH)*far_h,MAIN_OPTICS[0],4),'f')
    atlas[:,:,3] = 1.
    parts = [shell(c,weather,atlas,4,0)]
    for i in range(1,2+N_SOUTH):
        parts.append(shell(c,weather,atlas,4+N_LAYERS*main_h+far_h*(i-1),i))
    tex = bpy.data.images.new('BANK_Transport',atlas.shape[1],atlas.shape[0],alpha=True,
                              float_buffer=True,is_data=True)
    tex.colorspace_settings.name = 'Non-Color'
    tex.alpha_mode = 'CHANNEL_PACKED'
    tex.pixels.foreach_set(atlas.ravel())
    tex.update()
    tex.pack()
    mat = cloud_shader(tex)
    for ob in parts:
        ob.data.materials.append(mat)
