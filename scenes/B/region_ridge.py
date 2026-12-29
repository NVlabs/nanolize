"""Gando, inland of the apron. All positions in field metres.

The terrain calculations use x = -t (toward the hills) and s measured from
03. Convert to (t,s,z) once, when making a mesh. Nothing uses world textures.

For the next pass
    CRESTS shapes the four overlapping profiles in order of distance.
    The original CLIMB_POST sightline goes through q=.66. From the
    selected 82 mm S4 post, (157,1775), the main wheels clear the first
    crest near field position (-1040,2406). The last beat sees the
    switchback and relay above the northern end.
    STONE_PALETTE sets the separation under ordinary daylight.
    Most of the texture that survives the pan comes from the larger blocks
    of the RIDGE_strata point attribute. RIDGE_cover controls smaller veins.
    LAYOUT holds offset and dimensions within each of base.HAMLETS.
    Wire gusts and thin dust shade use the shared B timeline.
"""
import math
import random
from math import cos, sin, pi
import numpy as np
import bpy
from mathutils.bvhtree import BVHTree
import base
import shared

# The limits here are those of the RIDGE parcel, not of the island.
INLAND = -base.INLAND
POST, STATION, EYE = base.CLIMB_POST
WEST, SOUTH, NORTH = 8700., -6200., 8500.
BELTS, COURTS = base.RIDGES, base.HAMLETS
SEED = 376091
RANGE_SEED = 730630
TRACK_SEED = 16519
SCARP_SEED, THORN_SEED, STEM_SEED = 3701, 3185, 1887
RIBS, CHIPS, FAN_BLOCKS, LOOSE_STONES = 7, 11, 78, 17
# Centres, radii and candidate counts for scattered spurge patches.
THORNS = ((530,1338,22,65,57),(603,1474,34,29,31),(565,1533,11,17,28),
          (735,1515,7,22,24),(667,1661,16,54,43),(707,1784,17,15,17),
          (525,1810,14,32,34),(863,1903,12,33,17),(752,2005,23,45,33),
          (661,2118,31,32,62),(759,2136,36,44,37),(840,2162,20,37,34),
          (538,2299,12,33,36),(615,2530,31,38,38),(734,2450,37,64,32),
          (904,3078,22,57,36),(578,2457,5,16,23),(555,2494,7,16,12))
SPAN_STEPS = 11
TRACK_PITCH, BEND_RADIUS_STEPS = 2.38, 6
RETURN_STEPS, TERRACE_STEPS = 36, 24
# Representative natural stone and dust colours before lighting.
STONE_PALETTE = ((INLAND,'#a28c79'), (770,'#957d65'), (1100,'#846d62'),
                 (1600,'#897e79'), (2300,'#968a88'), (3100,'#9b9eac'),
                 (4420,'#a5aeba'), (6700,'#b7c1cd'))
HEEL = (-.151,.117,.314,-.202,-.36)
PROFILE_STEPS = (40, 13, 25, 16, 19, 14, 20, 14)
AZ_STEPS, MARGIN = 384, 23
# Profiles are reconstructed from the photographs and base.RIDGES.
# q is station offset / nominal distance inland from CLIMB_POST.
CRESTS = (
    ((-.80,.8),(-.62,.75),(-.515,1.17),(-.466,1.04),(-.4,.73),(-.355,.60),(-.29,.538),(-.258,.487),
     (-.235,.469),(-.209,.366),(-.195,.336),(-.16,.46),(-.09,.46),(.035,.245),(.085,.28),(.135,.42),
     (.19,.415),(.254,.29),(.31,.28),(.406,.59),(.47,.65),(.5,.60),(.596,.32),
     (.65,.15),(.74,.25),(.85,.53),(.92,.88),(1.07,.364),(1.18,.73),(1.44,.47)),
    ((-.69,.68),(-.52,.56),(-.445,.61),(-.415,.68),(-.394,.82),(-.342,.89),(-.331,.85),(-.315,.745),(-.291,.56),(-.283,.398),(-.237,.254),(-.21,.288),
     (-.182,.683),(-.158,.634),(-.101,.54),(-.05,.52),(.017,.465),(.065,.56),(.135,.325),(.193,.265),(.231,.203),(.265,.307),
     (.306,.589),(.332,.515),(.406,.29),(.46,.32),(.56,.19),(.67,.14),(.72,.22),
     (.797,.56),(.94,.862),(1.09,.612),(1.168,.872),(1.24,.97),(1.29,1.03),(1.362,.818),(1.56,.52)),
    ((-.88,.63),(-.6,.73),(-.5,.89),(-.432,1.043),(-.401,1.06),(-.389,.972),(-.356,.834),(-.30,.746),(-.273,.507),(-.25,.42),(-.218,.44),
     (-.20,.70),(-.14,.55),(-.07,.425),(-.023,.537),(.034,.67),(.069,.77),(.092,.765),(.11,.49),(.18,.376),(.215,.31),(.244,.315),(.26,.396),
     (.34,.419),(.415,.42),(.54,.39),(.62,.31),(.70,.29),(.78,.495),
     (.89,.926),(1.04,.54)),
    ((-.78,.83),(-.58,.88),(-.46,.826),(-.39,.876),(-.337,1.12),(-.312,1.22),(-.275,1.149),(-.264,.992),(-.231,.915),(-.175,.678),(-.11,.475),
     (-.058,.545),(.015,.584),(.065,.647),(.104,.682),(.124,.662),(.166,.63),(.20,.744),(.222,.713),(.261,.563),(.29,.452),
     (.33,.342),(.40,.293),(.47,.32),(.55,.34),(.59,.31),(.685,.215),(.80,.55),(.96,.865)),
)
# head station at x=980, drift, half-width, depth. Incisions taper on the piedmont.
GULLIES = ((1220,-.12,58,9), (1420,.23,51,6.5), (1608,-.12,33,6),
           (1852,.13,64,5), (2066,-.24,45,7), (2250,.18,35,6.2), (2551,-.21,50,5))
BED_IDS = (1, 3, 5)
FAN_IDS = (0, 1, 3, 4, 5)
WASH_IDS = (0, 2, 3, 6)
# Lithic outcrops, centred at (x,s), long dimension along strike.
SEAMS = ((900,1430,48,153,-.23),(820,1600,29,76,.29),(971,1903,35,150,.42),
         (819,2240,52,190,-.25),(910,2770,60,130,.13))
# Local sections of harder flows exposed in the barrancos. Height in the
# middle of the bed, dip along s, thickness, half-width and half-length.
FLOW_BEDS = ((785,1347,23,-.098,5.8,134,138),
             (818,1411,13,-.049,3.2,125,89),
             (858,1584,11,-.068,3.6,93,65),
             (1382,1246,53,.042,7.2,140,109),
             (883,1721,18,-.07,5.1,84,95),
             (1290,1963,31,.086,7.,208,168),
             (891,2026,16,-.115,3.2,74,81),
             (1518,2390,27,-.044,6.8,248,156),
             (962,2375,20,.075,4.5,120,128),
             (840,2730,14,.124,5.6,145,178))
# The two hillside tracks and the switchback to the relay.
ROUTES = (((543,1227),(630,1290),(679,1346),(735,1371),(836,1470),(823,1531),
           (867,1610),(900,1644),(866,1666),(795,1663),(766,1699)),
          ((564,2547),(563,2492),(570,2460),(643,2350),(710,2262),(775,2227),(864,2220),(889,2251),
           (912,2212),(900,2144),(874,2104),(844,2088),(821,2091),(812,2018),(782,1942)),
          ((884,3071),(850,3109),(831,3151),(793,3175),(772,3236),(796,3266),
           (820,3245),(833,3209),(857,3194),(897,3237),(936,3263),(949,3284)))
CUTS = ((0,3),(0,6),(1,5),(1,8),(2,3),(2,6),(2,8))
TERRACES = ((750,1470,86,4),(775,1760,92,3),(792,2440,115,5))
LINES = ((579,1424, .15,4), (628,1615,-.22,5), (676,2047,.31,3), (533,2403,.04,4))
LEANERS = ((563,1563),(694,1812),(799,1962),(566,2260),(772,2938))
# Local offsets (inland, along strip), depth, frontage, floors.
LAYOUT = (
    ((1,2,10,20,2),(21,-14,12,16,2),(22,11,12,22,1),(-4,30,9,13,1),(47,-4,9,24,2)),
    ((-4,-8,11,19,1),(10,10,9,16,2),(11,28,10,17,2),(27,4,9,24,2),
     (8,-36,14,22,2),(-22,-24,10,10,1),(44,-28,15,24,1),(29,57,11,21,1)),
    ((2,2,8,18,1),(24,6,11,21,2),(-9,27,11,12,1),(16,-23,11,17,1)),
    ((0,1,9,21,2),(23,8,12,17,1),(17,30,12,17,2),(-7,19,11,12,1),
     (-5,-24,11,22,1),(50,21,11,18,2),(15,-39,11,19,2)),
    ((1,-6,9,15,1),(5,11,12,16,2),(27,-8,10,22,1),(25,12,10,15,2),
     (-15,-34,14,22,2),(-12,44,12,19,1))
)
OFFSET_EAVES = (0,4,6,9,11,15,19,22,28)
ADDITIONS = (0,8,14,21,25)
PATCHES = (3,11,21)
WORKSHOPS = (2,11,16,21,29)
PORCHES = (0,6,9,14,17,25)
CISTERNS = (1,3,6,10,13,18,20,24)
YARDS = ((-9,1,18,10),(-33,-18,16,12),(-9,3,15,13),(-11,0,18,11),(-28,-34,17,10))
SHUT = (1,6,9,13,20,28)
# The newer outer houses turn towards the descending lane. Several
# of the end walls also carry an outside stair to the upper flat.
TURN = {16:.216, 23:-.021, 29:-.136}
STAIRS = (9,16,23,28,29)
RISER = .192
# Lines of old walls in plot coordinates. Gaps are lane entrances.
WALLS = (
    (2, ((11,-33),(5,-33),(-5,-30),(-9,-25))),
    (2, ((-10,-21),(-11,-12),(-12,-4))),
    (3, ((8,-42),(-.5,-42),(-14,-51),(-15,-29))),
    (3, ((-15,-21),(-16,-11),(-15,-8))),
    (4, ((-27,-26),(-25,-15),(-23,-9),(-24,3))),
    (4, ((-24,9),(-21,19),(-20,30),(-12,35))),
)


def ease(a,b,u):
    f = np.clip((u-a)/(b-a),0.,1.)
    return f*f*(3.-2.*f)


def value(x,y,k):
    """Continuous, seeded value noise. Jitter the basis for each octave."""
    ax = .8*x + .6*y + .37*k
    ay = .8*y - .6*x - 7.77*k
    i,j = np.floor(ax),np.floor(ay)
    u,v = ease(0.,1.,ax-i),ease(0.,1.,ay-j)
    def r(a,b):
        z = np.sin(a*67.1729 + b*83.5241 + k*76.32) * 43658.5453
        return 2*(z-np.floor(z)) - 1
    return (1.-v)*((1.-u)*r(i,j)+u*r(i+1,j)) + v*((1.-u)*r(i,j+1)+u*r(i+1,j+1))


def inland_spurs(x,s,cut):
    """Ravines in the two older massifs converge towards the plain.
    Keep their width dependent on the size of the flow. Work in metres
    here so a scar keeps its shape through the travelling S3 view too.
    """
    size = 1.+ease(3600.,5600.,x)
    trough = value(x/740.,s/530.,34)
    v = s + size*(105*trough + 21*cut)
    a = value(x/(590*size),v/(162*size),132)
    b = value(x/(346*size),v/(73*size),133)
    c = value(x/(187*size),v/(41*size),134)
    head = abs(a+.33*b+.14*c)
    ravine = ease(.4,.02,head)*(.65+.35*ease(.35,-.53,trough))
    return .63*trough+.48*b+.27*c+.29*cut-1.05*ravine


def profile(x, s):
    """Overlapping, stepped lava flows with scooped-out lower flanks."""
    bank = np.maximum(x-INLAND, 0.)
    q = (s-STATION)/(x+POST)
    rough = value(x/45, s/26, 49)
    cut = value(x/90,s/61,17)
    grain = value(x/15,s/11,63)
    h = 0.*x
    for i, ((t,alt), controls) in enumerate(zip(BELTS, CRESTS)):
        crest = -t
        scale = crest / (-BELTS[0][0])
        a = (s-STATION)/(POST+crest)
        w = value(x/(178*scale),s/(112*scale),i+7)
        g = value(x/(95*scale),s/(35*scale),i+12)
        p = value(x/(350*scale),s/(295*scale),i+1)
        # A scarred shelf running back to a narrower rear slope.
        d = x-crest + scale*(100*p+47*w+15*g+5*rough)
        front = -d/((crest-INLAND)*(.81+.12*p) if not i else crest*(.412+.052*p))
        rear = d/(.298*crest)
        u = np.maximum(front,rear)
        section = (.55*ease(1.15,-.04,u) + .20*ease(.62,.055,u)
                   + .12*ease(.26,.03,u) + .075*ease(.82,.03,u)
                   + .055*ease(.39,.24,u))
        # Foreshortened side ravines end at a blunt scarp on the south.
        skew = ease(-.091,-.27,q) * ease(-.60,-.45,q)
        along = a + (q-a)*skew*(.12,.77,.64,.19)[i] + .011*w + .004*g
        # Narrow channels fork down the broad faces. Stronger on the
        # steeper, older flows than down in the silt around the houses.
        valleys = (s+scale*(17*w+31*p+7*g))
        channel = value(x/(103*scale),valleys/(35*scale), 81+i)
        thumb = value(x/(53*scale),valleys/(22*scale),95+i)
        spur = 1.0 - np.abs(channel+.37*thumb)
        amp = np.interp(along,*zip(*controls)) + .041*p + .032*w + .016*g
        amp += (.11*spur - .071 + .023*thumb)*(.48+.52*ease(1.0,.12,u))
        amp -= .057*ease(.81,.99,spur)*ease(1.,.42,u)*ease(-.52,.56,g)
        # A harder bench of lava has survived above the softer flank.
        lip = d/scale - 20*p + 2.5*thumb
        section += .068*ease(-153,-141,lip)*ease(9,-107,lip)*ease(-.41,.17,w+.48*p)
        h += alt * section * amp * (.94,.80,.85,.97)[i]
    # A continuous apron-side plain with local low benches, even between folds.
    h += (2.95 + cut + .62*rough)*ease(0,340,bank) + 3.1*ease(120,510,bank)
    h += (4*ease(820,1860,x)+6*ease(1880,3500,x)+10*ease(3400,5900,x))*(.94+.06*cut)
    h += (.55*rough+.3*grain+.42*cut)*ease(0.,308.,bank)
    # Short steps across the tilted top of the old flows. Broad spurs
    # descending from them give each distant face a light and a lee side.
    spurs = inland_spurs(x,s,cut)
    highland = ease(1950.,3150.,x)*ease(23.,105.,h)
    h += (10.4+9.6*ease(3550.,5480.,x))*spurs*highland
    # Several uneven beds, with a steeper break on the front face.
    # Thickness grows with the size of the parent formation.
    size = 1.+np.maximum(0,x-990)/2030
    beds = (h+1.8*cut+1.*rough+.3*grain)/size
    for step,width,rise in ((8,2.1,.97),(15,2.7,1.1),(24,3.6,1.51),(36,3.1,1.24),(51,4.8,2.24)):
        h += rise*size*(ease(step-width,step-.5*width,beds) - ease(step-.3*width,step+width*1.8,beds))
    h *= ease(0.,257.,bank)
    return h, q, cut, rough, grain, spurs*highland


def escarpments(x,s,h,cut,rough,grain):
    """Dark jointed rock below a broken, dust-coated shelf. Use the same
    dipping surface for the lip, the face and its discoloured scree."""
    band = np.zeros_like(h)
    step = np.zeros_like(h)
    for a,b,z,dip,thick,w,l in FLOW_BEDS:
        bank = ((x-a)/w)**2+((s-b)/l)**2
        reach = ease(1.3,.4,bank+.22*cut+.18*grain)
        dist = (h-z-(s-b)*dip+1.85*cut+.85*rough+.37*grain)/thick
        core = ease(-.84,-.25,dist)*ease(.7,.33,dist)
        lip = ease(.19,.64,dist)*ease(1.39,.73,dist)
        worn = ease(.51,-.5,rough+.36*grain)
        band += reach*((.58+.48*worn)*core-.48*lip)
        step += reach*(1.13+.54*worn)*(lip+.59*core-.32*ease(1,.1,abs(dist+.58)))
    return h+step,band*(1.-.52*ease(950,1340,x))


def erosion(x,s,h,cut,rough,grain):
    """Drainage, fans, surface staining and jointed caps share the same relief."""
    bed,fan,wash,seam = (np.zeros_like(x) for _ in range(4))
    for j,(yst,drift,width,depth) in enumerate(GULLIES):
        y = yst+(x-980.)*drift + 10.*np.sin(.013*x+2*j) + 9.*cut + 4*rough
        b = np.abs(s-y)
        mask = ease(500,830,x)*ease(1295,1000,x)
        h -= mask*depth*ease(width,0,b)*(.77+.23*grain)
        for side in (-1,1):
            fork = b - side*(s-y) + abs((s-y)-side*(x-817)*(.33+.12*cut))
            h -= mask*depth*.37*ease(807,897,x)*ease(.58*width,.05*width,fork)
        if j in BED_IDS:
            bed += ease(20,1,b)*ease(515,608,x)*ease(1010,831,x)*ease(-.75,-.12,rough+.35*grain)
        if j in FAN_IDS:
            f = ease(620,777,x)*ease(990,782,x)*ease(1,0,b/(19+np.clip(985-x,0,380)*.24))
            h += 1.6*f
            fan += f
        if j in WASH_IDS:
            wash += ease(1,0,((x-617)/102)**2+((s-y)/59)**2+.19*rough)
    for a,b,w,l,m in SEAMS:
        z = ((x-a-m*(s-b)+13*cut+8*rough)/w)**2 + ((s-b)/l)**2
        ledge = ease(1.2,.36,z+.28*grain)
        seam += ledge
        h += ledge*(2.35+.69*rough)
    h,band = escarpments(x,s,h,cut,rough,grain)
    tint = np.clip(.69*fan+.56*bed+.51*wash-.76*seam,-1,1)
    return h, tint, band


def grade(x,s,h,road):
    """Round the longitudinal grade over a few wheelbases and tie it back
    to the banks. Apply each span only where it owns the closest point."""
    dist = np.full_like(x,100.)
    arc = np.zeros_like(x)
    length = 0.
    for (x0,y0),(x1,y1) in zip(road,road[1:]):
        dx,dy = x1-x0,y1-y0
        l = math.hypot(dx,dy)
        t = np.clip(((x-x0)*dx+(s-y0)*dy)/(l*l),0.,1.)
        d = np.hypot(x-x0-t*dx,s-y0-t*dy)
        arc = np.where(d<dist,length+t*l,arc)
        dist = np.minimum(dist,d)
        length += l
    # Gaussian average across the route, then along it.
    idx = dist<25.
    xx,dd = arc[idx],dist[idx]
    marker = np.rint(xx*.5).astype(int)
    w = np.exp(-.5*(dd/6.)**2)
    kernel = np.exp(-.5*(np.arange(-22,23)/7.)**2)
    n = round(length*.5)+1
    def average(a):
        bins = np.bincount(marker,weights=w*a,minlength=n)
        return np.convolve(bins,kernel,mode='same')
    control = average(h[idx])/np.maximum(average(1.),1.e-8)
    # Limit slopes exceeding 14 percent to the broken outer banks.
    for row in (control,control[::-1]):
        for i in range(1,len(row)):
            row[i] = min(row[i],row[i-1]+.28)
    centre = np.interp(xx,np.arange(n)*2.,control)
    h[idx] += .96*ease(23.,4.5,dd)*(centre-h[idx])


def preparation(x,s,h,tint):
    """Graded landings on the slopes. Preserve the larger cascade of levels
    between stair-stepped lots. The terraces have old wall footings.
    """
    if np.max(x) <= INLAND:
        return
    mask = (x>510)&(x<1080)&(s>1170)&(s<3330)
    xx,ss = x[mask],s[mask]
    # A stony shelf under the two streets of the fourth group. Keep the
    # seaward row low and let the older back row break above its roofs.
    t4,s4,_ = COURTS[3]
    u = (xx+t4)*cos(HEEL[3]) - (ss-s4)*sin(HEEL[3])
    v = (ss-s4)*cos(HEEL[3]) + (xx+t4)*sin(HEEL[3])
    bench = ease(-29,-8,u)*ease(98,51,u)*ease(92,38,abs(v))
    h[mask] += bench*(.42+1.74*ease(14,40,u))*ease(45,20,v)
    raw = h[mask]
    cut,weight = np.zeros_like(xx),np.zeros_like(xx)
    for i,((t0,s0,num),layout) in enumerate(zip(COURTS,LAYOUT)):
        a = HEEL[i]
        u = (xx+t0)*cos(a) - (ss-s0)*sin(a)
        v = (ss-s0)*cos(a) + (xx+t0)*sin(a)
        for x0,y0,w,l,n in layout:
            du,dv = u-x0,v-y0
            dist = np.hypot(np.maximum(0,abs(du)-w*.5-3.),np.maximum(0,abs(dv)-l*.5-2.))
            ker = np.exp(-.5*((du/9.)**2+(dv/7.)**2))
            target = np.dot(raw,ker)/(np.sum(ker)+1e-6)
            mix = ease(15,2,dist)
            cut += mix*(target+.018*du-raw)
            weight += mix
    h[mask] += .97*cut/np.maximum(1.,weight)
    tint[mask] = np.where(weight>.5,.27,tint[mask])
    # Drop the end of the spur just seaward of the last group of houses.
    shoulder = ((xx-884)/39.)**2+((ss-2972)/52.)**2
    h[mask] -= 3.6*ease(1.62,.05,shoulder)
    # Long, oblique notches following the cut banks
    for j,k in CUTS:
        (x0,y0),(x1,y1) = ROUTES[j][k:k+2]
        dx,dy = x1-x0,y1-y0
        f = np.clip(((xx-x0)*dx+(ss-y0)*dy)/(dx*dx+dy*dy),0.,1.)
        dist = np.hypot(xx-x0-f*dx,ss-y0-f*dy)
        dip = np.sin(np.pi*f)*ease(19.,1.,dist)
        h[mask] -= 1.92*dip
        # Pale broken back of the bank, with darker fill on its toe.
        inward = ((xx-x0)*dy-(ss-y0)*dx)/math.hypot(dx,dy)
        fresh = ease(16.,3.,dist)*ease(1.,4.,inward)*np.sin(np.pi*f)
        tint[mask] = np.clip(tint[mask]+.54*dip+.47*fresh,-1.,1.)
    section = h[mask]
    for route in ROUTES:
        grade(xx,ss,section,route)
    h[mask] = section
    for a,b,length,count in TERRACES:
        offset = xx - (a+.14*(ss-b)+1.25*np.sin(.079*ss))
        for j in range(count):
            dist = offset - j*11.3
            lev = ease(0.,2.,dist)*ease(12.,6.,dist)*ease(.56,.23,abs((ss-b)/length))
            h[mask] += .32*lev
            tint[mask] = np.clip(tint[mask]+.24*lev,-1.,1.)


# The first seven stream beds above run out onto the plain. Smaller,
# steeper channels cut the harder material above them. Each tuple gives
# a point on the upper course, drift down the strike, half width and depth.
# Close pairs share a spur. Others diverge with the grain of older flows.
DRAINS = (
    # Lower and upper limits, in inland metres
    (680,1175, (
        (948,1365,-.31,43,7),(960,1512,.32,29,5),(939,1759,.07,49,7),
        (941,1967,.21,34,5),(993,2184,-.17,35,6),(1040,2406,.43,79,6),
        (971,2659,.16,36,6),(987,2784,.78,47,8),(996,2927,.60,30,8),
        (1006,2988,.72,28,10),(951,3185,.63,71,9),(930,3362,.41,48,7))),
    (1150,2170, (
        (1556,1234,-.40,48,11),(1634,1402,-.18,73,13),(1716,1655,-.43,49,14),
        (1536,1885,.08,65,10),(1621,2113,.34,42,9),(1822,2436,.21,95,13),
        (1765,3396,.37,80,14),(1730,3498,.57,43,9),(1825,3808,.59,63,16),
        (1891,4206,1.09,67,18),(1862,4325,.77,79,14),(1832,4423,.45,56,15),
        (1480,1196,-.29,33,7.8))),
    (2230,3850, (
        (3159,1775,.36,136,17),(3039,2088,-.33,121,19),(3183,2556,.07,82,14),
        (3247,3988,.23,154,13),(3207,4562,.71,116,25),(3096,4720,.63,80,20),
        (3105,4987,.84,111,27),(2977,5108,.56,104,21))),
    (4610,7650, (
        (6349,-322,-.38,204,32),(6330,280,-.18,174,30),
        (6525,2255,.30,170,31),(6300,2539,.18,190,22),(6075,3068,.51,154,39),
        (5684,5387,.35,147,21),(7004,7062,.69,198,32),(6804,7316,.60,150,38),
        (6645,7488,.92,123,29),(6540,7748,.72,201,37)))
)

# Subvertical exposures of pale tuff, rubble falling in a variable skirt.
# Keep the patchy younger talus distinct from the broad ochre alluvium.
TALUS = (
    (873,1462,87,34,-.45),(841,1669,51,49,.21),(1343,1931,89,62,-.24),
    (872,2025,68,23,.27),(973,2330,60,28,.68),(902,2392,90,36,-.32),
    (765,2488,62,27,.58),(1550,3290,121,50,.35),(914,2796,122,41,.36),
    (874,2899,112,60,.78),(948,2970,49,19,.47),(843,3057,67,33,.60),
    (1650,4102,163,120,-.19),(885,3256,78,55,.10)
)


# Hard lava remnants on the upper rims of the drainage. Along-strike length
# and height are set by the individual flow. The taller ones are several km
# inland and partly lost in the air, small ones stand above the cultivation.
RIMS = ((1488,1237,94,6.1,-.28),(895,1673,29,3.4,.37),
        (1392,1964,68,4.2,.12),(1001,2190,48,3.3,-.14),
        (982,2491,32,3.1,.06),(805,2483,51,3.6,.38),
        (6780,7126,128,13.9,-.18),(3298,4806,103,10.8,.27),
        (1696,3654,72,6.0,.05),(1791,4364,81,7.6,-.23),
        (884,3291,25,3.4,.21),(890,3420,48,4.2,-.39))


def scour(x,s,h,cut,rough,grain):
    """Incise the drainage network, leaving stripped rock at the rim
    and a fine light-coloured deposit on the lower slope. Work below
    the elevation limit so the far coast has a broken profile too.
    """
    slip = np.zeros_like(h)
    ash = np.zeros_like(h)
    for lo,hi,heads in DRAINS:
        reach = hi-lo
        # Only work along the potentially visible faces.
        for i,(a,b,drift,width,depth) in enumerate(heads):
            dx = x-a
            ds = s-b-drift*dx
            keep = (x>lo)&(x<hi)&(abs(ds)<2.9*width)
            xx = x[keep]
            strata = cut[keep]
            grit = rough[keep]
            u = (xx-lo)/reach
            mask = ease(0.,.29,u)*ease(1.,.78,u)
            side = (-1 if i%3==1 else 1)
            d = side*(ds[keep]/width+.18*strata+.083*grit)
            d += .24*np.sin((xx-a)*4.8/reach+i)
            # One bank breaks away more abruptly than the other. The
            # channel wanders, narrows and divides near its head.
            d /= np.clip(1.27-.41*u+.11*grit,.66,1.44)
            gully = np.maximum(0.,1.-abs(d)*np.where(d<0.,1.65,.81))**1.29
            split = ease(.5,.05,abs(d-1.42*(u-.36)))*ease(.34,.62,u)
            cutbank = ease(.37,.09,abs(d+.44))*ease(-.8,.51,strata+.3*grit)
            erosion = mask*(gully+.52*split-.16*cutbank)
            # Narrow crests between two channels survive as knuckles.
            h[keep] -= np.minimum(depth,.57*np.maximum(0.,h[keep]))*erosion*(1.+.14*strata+.07*grit)
            slip[keep] += mask*(.81*gully+.69*split+.58*cutbank)
            ash[keep] += mask*ease(1.21,.16,abs(d-.79))*(1.-.47*u)
    for a,b,r,w,m in TALUS:
        dx = (x-a)/r
        dy = (s-b-m*(x-a))/w
        keep = (abs(dx)<1.45)&(abs(dy)<2.4)
        u = dx[keep]+.19*cut[keep]
        width = 1.-.39*u
        d = (dy[keep]+.19*rough[keep])/width
        fan = ease(1.35,.16,u*u+d*d+.29*grain[keep])
        ash[keep] += fan*(1.22-.37*rough[keep])
        slip[keep] += ease(.54,.12,abs(u-.72))*ease(1.,.26,abs(d))
    # The base of a hard cap spreads into the softer dip slope. Carry
    # some stain down it but leave more loose sand at the outside edge.
    for j,(a,b,length,height,dip) in enumerate(RIMS):
        dx = x-a-dip*(s-b)
        keep = (abs(dx)<1.8*length)&(abs(s-b)<1.5*length)
        v = (s[keep]-b)/length
        u = dx[keep]/length
        side = v + .21*u*(-1 if j%3 else 1)
        r = np.hypot(u+.16,1.28*side)+.11*rough[keep]+.054*grain[keep]
        bank = ease(1.04,.06,r)
        h[keep] += height*(.46*bank+.18*ease(.68,.29,r))
        slip[keep] += bank*(.46-.16*cut[keep])
        ash[keep] += ease(.42,.08,abs(r-.86))*.29*ease(.3,-.6,u)
    return np.minimum(1.15,slip), np.minimum(1.4,ash)


def level(x,s):
    h,q,cut,rough,grain,spurs = profile(x,s)
    h,tint,band = erosion(x,s,h,cut,rough,grain)
    # Lower coastal saddle under the last part of the takeoff. The soft limit
    # handles the oblique look through the backs of several successive ridges.
    dist = np.hypot(x+POST,s-STATION)
    relief = EYE + dist * np.deg2rad(1.387+.15*ease(.68,.925,q)+.051*cut+.016*rough)
    h -= ease(.32,.54,q)*ease(.98,.82,q)*np.maximum(0,h-relief)
    basalt, ash = scour(x,s,h,cut,rough,grain)
    preparation(x,s,h,tint)
    # At the western bank, both end returns meet APRON at INLAND_Z.
    taper = ease(INLAND,INLAND+60,x)
    returns = np.maximum(base.FIELD_START-s,s-base.FIELD_END)
    h += (1.-taper)*ease(0,340,returns)*(1.7+1.2*cut+.45*rough)
    coast = base.FIELD_END + np.maximum(0.,x+base.LITTORAL)*(.32+.50*ease(340,1830,x))
    ledge = coast-s + 55*cut*ease(0,340,x+base.LITTORAL) + 7*rough*ease(0,80,x+base.LITTORAL)
    h *= ease(45,452,ledge)
    datum = base.SHOULDER_Z + (base.INLAND_Z-base.SHOULDER_Z)*ease(-base.APRON_EDGE-2,-base.APRON_EDGE+2,x)
    # Basalt is cut into three shelves at the north end. Only COAST
    # supplies water, which covers the last submerged row.
    chip = (3*rough+4*grain)*ease(0,42,returns)
    cliff = .31*ease(0,-25,ledge)+.33*ease(-21,-56,ledge+chip)+.36*ease(-52,-82,ledge)
    h += datum + (base.SEA_Z-8)*cliff
    h += .67*ease(112,18,ledge)*ease(-44,8,ledge)*ease(0,100,returns)*(1+grain)
    # The south apron runs out onto a broad, eroded plain.
    h += (base.SEA_Z-8)*ease(base.FIELD_START-90,base.FIELD_START-820,s)*ease(144,12,x+base.LITTORAL-9*rough)
    h = h*(1.-ease(NORTH-300,NORTH,s))+ease(NORTH-300,NORTH,s)*(base.SEA_Z-8)
    h *= 1.-.9*ease(SOUTH+600,SOUTH,s)
    # A chromatic separation in the rock, in addition to the atmosphere
    # supplied by the lighting layer. Muted, chalkier horizons.
    u,c = zip(*STONE_PALETTE)
    colors = np.array([shared._linear(v) for v in c])
    rgb = np.stack([np.interp(x,u,v) for v in colors.T[:3]],axis=-1)
    cool = 1-.75*ease(1070,5500,x)
    mottling = (.125*cut+.095*rough+.116*grain+.292*tint)*cool
    mottling += (.15-.080*ease(3600,5800,x))*spurs
    # Rock swept clean by runoff is dark. Powder collects in the
    # hollows on its flanks, downwind of the breaks in the lava.
    mottling -= .35*band
    mottling += (.238*ash-.31*basalt)*(1.+.16*ease(1230,3200,x))
    # The distant top surfaces are lost more quickly in the haze than
    # their outlines. Keep chalky powder below the brightness of the air.
    mottling -= ease(2600,5320,x)*np.maximum(0.,mottling-.11)*.78
    mottling -= .50*ease(48,-20,ledge)
    # Warm powder and much cooler basalt. Outcrops follow contours but
    # break where running water has breached them or alluvium has built up.
    exposed = ease(.72,-.33,cut-.38*rough+grain*.34)*ease(520,853,x)
    dry = (1-exposed)*ease(-.54,.6,rough+.32*cut)
    rgb *= np.maximum(.33,1+mottling)[...,None]
    rgb += (ash*cool)[...,None]*np.array([.026,.015,.008])
    rgb += (basalt*cool)[...,None]*np.array([-.025,-.011,.002])
    rgb += (dry*cool)[...,None]*np.array([.042,.025,.006])
    rgb += (exposed*cool)[...,None]*np.array([-.021,-.004,.009])
    strength = .135+.79*ease(3570,690,x)
    stone = .057*tint+.03*rough-.043*exposed-.067*band+.081*ash-.06*basalt
    sparse = .15*ease(-.26,.35,rough+.25*grain)*ease(1410,760,x)
    return h, rgb, np.stack([strength,stone,sparse-.10],axis=2)


def mesh(col, title, vertices, faces, materials, slots=None, smooth=False):
    name = 'RIDGE_'+title
    me = bpy.data.meshes.new(name)
    me.from_pydata(vertices,[],faces)
    for mat in materials:
        me.materials.append(mat)
    if slots is not None:
        me.polygons.foreach_set('material_index',np.asarray(slots,dtype='i'))
    if smooth:
        me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    me.update()
    obj = bpy.data.objects.new(name,me)
    obj.parent = base.field()
    col.objects.link(obj)
    return obj


def matte(label,code,r=.87):
    m = bpy.data.materials.new('RIDGE_'+label)
    m.diffuse_color = shared._linear(code)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Roughness'].default_value = r
    return m


def rock():
    """Bedded tuff, exposed basalt fingers and patchy low dark ground cover.
    'cover' gives us the relative stain, detail and dust at each range.
    All detail is sampled in field coordinates. No light or air pass here.
    """
    m = matte('Lava and windblown sand','#998576')
    nt = m.node_tree
    p = nt.nodes.get('Principled BSDF')
    p.location = (840,110)
    nt.nodes.get('Material Output').location = (1170,110)
    def node(kind, label, pos):
        n = nt.nodes.new('ShaderNode'+kind)
        n.label, n.location = label, pos
        return n
    def put(n,j,val):
        if hasattr(val,'node'):
            nt.links.new(val,n.inputs[j])
        else:
            n.inputs[j].default_value = val
    def tex(label,v,scale,octaves,pos,warp=0.):
        n = node('TexNoise',label,pos)
        put(n,0,v)
        put(n,'Scale',scale)
        put(n,'Detail',octaves)
        put(n,'Roughness',.645)
        put(n,'Distortion',warp)
        return n.outputs[0]
    def mrange(label,v,a,b,lo,hi,pos):
        n = node('MapRange',label,pos)
        for i,t in enumerate((v,a,b,lo,hi)):
            put(n,i,t)
        return n.outputs[0]
    def math2(op,v,w,pos):
        n = node('Math','',pos)
        n.operation = op
        put(n,0,v)
        put(n,1,w)
        return n.outputs[0]
    def times(c,v,pos):
        n = node('VectorMath','',pos)
        n.operation = 'SCALE' if hasattr(v,'node') else 'MULTIPLY'
        put(n,0,c)
        put(n,'Scale' if hasattr(v,'node') else 1,v)
        return n.outputs[0]

    rock = node('Attribute','Powder, scoria, distance',(-1460,840))
    rock.attribute_name = 'RIDGE_strata'
    deposits = node('Attribute','Hillside exposure',(-1460,570))
    deposits.attribute_name = 'RIDGE_cover'
    parts = node('SeparateXYZ','',(-1230,570))
    put(parts,0,deposits.outputs['Vector'])
    relief,stain,cover = parts.outputs
    co = node('TexCoord','Field metres',(-1660,120)).outputs['Object']
    # Long seams have a much grainier, eroded boundary than the dunes.
    bedding = times(co,(.049,.026,.268),(-1440,100))
    band = tex('Weathered flow fronts',bedding,.72,3.8,(-1210,100),.23)
    exposed = math2('ADD',band,stain,(-965,140))
    vein = mrange('Shelves of rock',exposed,.416,.574,-.31,.128,(-763,146))
    silt = tex('Rainwash',co,.166,2.9,(-1200,-253))
    mottling = mrange('Basalt chips',silt,.32,.674,-.29,.36,(-956,-204))
    d = math2('ADD',vein,mottling,(-500,98))
    islands = tex('Low scrub and loose stone',co,.68,2.,(-1170,-600))
    bias = math2('ADD',islands,cover,(-940,-545))
    speckle = mrange('Wind-scoured ground',bias,.53,.665,0.,-.66,(-736,-482))
    y = math2('ADD',d,speckle,(-274,-6))
    w = math2('MULTIPLY',y,relief,(-41,320))
    scale = math2('ADD',w,1.045,(155,355))
    clamp = math2('MAXIMUM',scale,.29,(344,355))
    # Two broad, thin patches of shade from moving dust in the trade
    # wind. A surface approximation only, registered to the field in
    # metres. Never animate the rock coordinates themselves.
    drift = node('VectorMath','Trade wind in field metres',(-1610,-1020))
    drift.operation = 'ADD'
    put(drift,0,co)
    # Wind to 210 true, nine degrees west of the runway reciprocal.
    for f in range(-6,293,6):
        sec = (f-base.RELEASE)/base.FPS
        travel = base.WIND_SPEED*sec+2.9*math.atan(1.58*(sec-1.05))
        drift.inputs[1].default_value = (sin(pi/20)*travel,cos(pi/20)*travel,0.)
        drift.inputs[1].keyframe_insert('default_value',frame=f)
    nt.animation_data.action.name = 'RIDGE_Wind across the foothills'
    base.master(nt,linear=True)
    flow = drift.outputs[0]
    dist = []
    for j,(origin,dims) in enumerate((((-1010,1660,40),(245,168,330)),
                                      ((-1130,2750,62),(392,215,400)))):
        delta = node('VectorMath','Folds of dust',(-1300,-968-j*252))
        delta.operation = 'SUBTRACT'
        put(delta,0,flow)
        put(delta,1,origin)
        v = times(delta.outputs[0],tuple(1./d for d in dims),(-1066,-975-j*252))
        norm = node('VectorMath','',(-856,-975-j*252))
        norm.operation = 'LENGTH'
        put(norm,0,v)
        dist.append(norm.outputs['Value'])
    edge = math2('MINIMUM',*dist,(-652,-1020))
    broken = tex('Soft feathered edge',flow,.011,2.6,(-848,-1447))
    shade = math2('ADD',edge,broken,(-463,-1052))
    gain = mrange('Dust crossing sun',shade,.89,1.49,.823,1.,(-249,-1047))
    gain.node.interpolation_type = 'SMOOTHSTEP'
    shaded = math2('MULTIPLY',clamp,gain,(408,152))
    albedo = times(rock.outputs[0],shaded,(586,470))
    put(p,'Base Color',albedo)
    put(p,'Roughness',mrange('Powder to fracture',silt,.26,.73,.69,.96,(540,-32)))
    bump = node('Bump','Slabs and rubble',(561,-335))
    put(bump,'Strength',math2('MULTIPLY',relief,.40,(80,-314)))
    put(bump,'Distance',.61)
    put(bump,'Height',y)
    put(p,'Normal',bump.outputs[0])
    return m


def tile(col,name,x,s,mat):
    # Ordered by increasing inland x, increasing station. Positive normals up.
    h,rgb,cover = level(x,s)
    rows,cols = x.shape
    v = np.stack((-x,s,h),axis=2).reshape(-1,3)
    i = np.arange(x.size).reshape(x.shape)[:-1,:-1].ravel()
    f = np.stack([i,i+1,i+cols+1,i+cols],axis=1)
    o = mesh(col,name,v.tolist(),f.tolist(),[mat],smooth=True)
    point_stains(o,rgb,cover)
    return o


def point_stains(o,rgb,cover):
    rows,cols = rgb.shape[:2]
    attr = o.data.color_attributes.new(name='RIDGE_strata',type='FLOAT_COLOR',domain='POINT')
    rgba = np.ones((rows,cols,4),dtype='f')
    rgba[:,:,:3] = rgb
    attr.data.foreach_set('color',rgba.ravel())
    attr = o.data.attributes.new(name='RIDGE_cover',type='FLOAT_VECTOR',domain='POINT')
    attr.data.foreach_set('vector',np.asarray(cover,dtype='f').ravel())


def terrain(col):
    rng = np.random.default_rng(RANGE_SEED)
    limits = [INLAND,1000.,1250.,1730.,2360.,3430.,4460.,6470.,WEST]
    x = np.concatenate([np.linspace(a,b,n,endpoint=False) for a,b,n in
                        zip(limits,limits[1:],PROFILE_STEPS)]+[[WEST]])
    # Most of the samples go to the narrow sector that passes behind the aircraft.
    south = np.maximum(SOUTH+320,STATION-.625*(x+POST))
    # The chosen S4 lens reaches much further north at the cut.
    # Fan out the last spokes along the two foreground shoulders.
    spread = .55*ease(480.,840.,x)*ease(4440.,2000.,x)
    north = np.minimum(NORTH-285,STATION+1.075*(x+POST))
    cols = np.arange(1,MARGIN+1)/MARGIN
    trail = (.18*cols+.82*cols**2.5)
    lower = south[:,None]+(SOUTH-south[:,None])*trail[::-1]
    strip = np.linspace(south,north,AZ_STEPS+1).T
    strip += (spread*(x+POST))[:,None]*np.linspace(0.,1.,AZ_STEPS+1)[None,:]**4.5
    edge_n = strip[:,-1:]
    upper = edge_n+(NORTH-edge_n)*trail
    s = np.hstack([lower,strip,upper])
    x = np.broadcast_to(x[:,None],s.shape).copy()
    # Move samples along spokes so the distant quads cannot fold back.
    jitter = rng.uniform(-.16,.16,x[1:-1].shape)
    jitter[:,:MARGIN+4] = jitter[:,-MARGIN-4:] = 0.
    for coords in (x,s):
        coords[1:-1] += np.where(jitter<0,jitter*np.diff(coords,axis=0)[:-1],
                                           jitter*np.diff(coords,axis=0)[1:])
    gaps = np.diff(s,axis=1)[1:-1]
    shift = rng.uniform(-.105,.105,s[1:-1,1:-1].shape)
    s[1:-1,1:-1] += shift*np.minimum(gaps[:,1:],gaps[:,:-1])
    low = int(np.argmin(abs(s[0]-base.FIELD_START)))
    high = int(np.argmin(abs(s[0]-base.FIELD_END)))
    s[0,low],s[0,high] = base.FIELD_START, base.FIELD_END
    # Remap only the margin at the north end, beyond the field proper.
    # Keep several samples on each of the terraces of the eroded lip.
    stops = (0,34,78,133,162,181,195,207,222,237,254,268,292,314,389)
    edge = np.interp(np.linspace(0,len(stops)-1,s.shape[1]-high-1),np.arange(len(stops)),stops)
    weight = ease(INLAND+760,INLAND,x[:,high:-1])
    edge_start = np.maximum(base.FIELD_END,s[:,high-1:high]+31.)
    s[:,high:-1] += weight*(edge_start+edge-s[:,high:-1])
    mat = rock()
    obj = tile(col,'Barrancos',x,s,mat)
    # At the returns, reuse the exact same boundary vertices as the main mesh.
    for name,ys in [('South plain',s[0,:low+1]),('Northern basalt lip',s[0,high:])]:
        xx,ss = np.meshgrid(np.linspace(-base.LITTORAL,INLAND,RETURN_STEPS),ys,indexing='ij')
        if name.startswith('Northern'):
            nominal = ((xx[:,:-1]+base.LITTORAL)/(INLAND+base.LITTORAL))**1.05
            ss[:,:-1] = base.FIELD_END + nominal*edge + (1.-nominal)*np.linspace(0,130,len(edge))
        tile(col,name,xx,ss,mat)
    # Use exactly the same diagonals that Blender chose on the warped quads.
    me = obj.data
    me.calc_loop_triangles()
    tree = BVHTree.FromPolygons([v.co for v in me.vertices],
                                [f.vertices[:] for f in me.loop_triangles], all_triangles=True)
    return tree, mat


def surface(tree,x,s):
    return tree.ray_cast((-x,s,600),(0,0,-1))[0].z


# Small static details are batched locally per hamlet or feature.
class Masonry:
    def __init__(self, finishes):
        self.v, self.f, self.m = [], [], []
        self.finishes = finishes
        self.keys = list(finishes)

    def face(self,k,indices):
        self.f.append(indices)
        self.m.append(self.keys.index(k))

    def block(self,key,t,s,b,w,l,h,a=0,lean=(0.,0.)):
        """A prism starting at elevation b. a rotates around the vertical."""
        j = len(self.v)
        for q in (0,1):
            for u,v in ((-1,-1),(1,-1),(1,1),(-1,1)):
                self.v.append((t+q*lean[0]+.5*(u*w*cos(a)-v*l*sin(a)),
                               s+q*lean[1]+.5*(u*w*sin(a)+v*l*cos(a)), b+q*h))
        self.face(key,(j+3,j+2,j+1,j))
        self.face(key,(j+4,j+5,j+6,j+7))
        for i in range(4):
            a1,a2 = j+i,j+(i+1)%4
            self.face(key,(a1,a2,a2+4,a1+4))

    def sweep(self,rows,keys):
        offset = len(self.v)
        n = len(rows[0])
        for i,row in enumerate(rows):
            for j,p in enumerate(row):
                k = i*n+j+offset
                if i and j:
                    self.face(keys[j-1],(k-n-1,k-1,k,k-n))
                self.v.append(p)

    def make(self,col,label):
        used = sorted(set(self.m))
        remap = {slot:n for n,slot in enumerate(used)}
        return mesh(col,label,self.v,self.f,[self.finishes[self.keys[k]] for k in used],
                    [remap[k] for k in self.m])


def weather(m,strength,scale=.56):
    """Powdery paint on sun-facing walls, patched in areas a few metres wide."""
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    co = nt.nodes.new('ShaderNodeTexCoord')
    co.location = (-1090,235)
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = 3.3
    n.location = (-875,235)
    nt.links.new(co.outputs['Object'],n.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.location = (-635,220)
    nt.links.new(n.outputs[0],ramp.inputs[0])
    for i,r in enumerate(ramp.color_ramp.elements):
        r.position = (.31,.72)[i]
        r.color = tuple(c*(1+strength*(2*i-1)) for c in m.diffuse_color[:3])+(1.,)
    nt.links.new(ramp.outputs[0],p.inputs['Base Color'])
    # Keep the dry fill matte even where it is dark.
    rough = nt.nodes.new('ShaderNodeMapRange')
    rough.location = (-364,-21)
    rough.inputs[3].default_value = .66
    rough.inputs[4].default_value = .94
    nt.links.new(n.outputs[0],rough.inputs[0])
    nt.links.new(rough.outputs[0],p.inputs['Roughness'])


def paints():
    colors = dict(tufa='#a3917f',concrete='#bdafa1',plaster='#bcb6ae',cream='#d5cbbc',
                  pale='#c1bdbd',earth='#a59084',buff='#ae9e90',rose='#b8a29c',
                  lime='#e0d5c6',old='#91847f',shaded='#736d6b',opening='#423c3c',
                  basalt='#685e59',silt='#9b8578',sill='#b3a89e',
                  wood='#61534b',weathered='#81746b',window='#6d6c69',zinc='#949497',
                  shutters='#77807b',rust='#75645e',lava='#594e50',thorn='#5d523c',brush='#413831',
                  sage='#797256',olive='#514e3e')
    finishes = {k:matte(k,c) for k,c in colors.items()}
    for k in ('plaster','cream','pale','buff','rose','concrete','earth'):
        weather(finishes[k],.135)
    for k in ('silt','tufa','basalt','old'):
        weather(finishes[k],.27)
    for k in ('thorn','olive','sage','brush'):
        weather(finishes[k],.57,4.4)
    for k in ('lava','rust','weathered'):
        weather(finishes[k],.34,1.21)
    return finishes


def roof(box,w,l,top,serial,rng):
    """Shallow parapets, roof washrooms and occasional squat cisterns."""
    eaves = .039*sin(serial+1) if serial in OFFSET_EAVES else 0.
    edge = rng.choice(('sill','concrete','plaster','buff','old'))
    box(edge,.10,.04,top-.07,w+.38,l+.33,.31,eaves)
    box('old',0,0,top+.24,w-.23,l-.29,.045)
    if serial not in WORKSHOPS and serial%3:
        h = rng.uniform(.28,.62)
        box(edge,w*.5-.06,0,top+.215,.19,l+.04,h)
        for sg in (-1,1):
            box(edge,0,sg*(l*.5-.08),top+.228,w-.35,.175,h*.77)
    if serial in PATCHES:
        box('lime',.13*w,.24*l,top+.28,w*.49,l*.28,.055)
    if serial in ADDITIONS:
        u,v,d,b = rng.uniform(-.24,.13)*w,rng.uniform(-.24,.27)*l,rng.uniform(3.3,4.7),rng.uniform(3,4.55)
        box(rng.choice(['plaster','pale','buff']),u,v,top+.12,d,b,2.44)
        box('concrete',u,v,top+2.56,d+.3,b+.28,.24)
        box('weathered',u+d*.5+.04,v+.6,top+.28,.09,.9,1.93)
        box('shaded',u-.26,v-b*.5-.04,top+1.58,1.15,.09,.49)
    if serial in CISTERNS:
        u,v = -.22*w,-.31*l
        box('tufa',u,v,top+.26,2.36,2.06,.41)
        box('concrete',u,v,top+.66,2.11,1.84,1.16)
        box('old',u,v,top+1.82,2.18,1.93,.15)
    if serial%4 == 0:
        box('old',w*.24,l*.34,top+.26,.43,.37,1.39)
        box('buff',w*.24,l*.34,top+1.65,.62,.59,.18)


    # Two newer roof stairs visible across the lower courtyards. The
    # second ends against an older, higher parapet. Keep the projecting
    # concrete rims and the pale fronts broken when seen down the lane.
    if serial in (9,28):
        d,b,h,u,v = ((3.25,4.62,2.40,-.14*w,.25*l) if serial==9
                      else (4.18,4.83,2.61,-.19*w,-.13*l))
        box('earth' if serial==9 else 'buff',u,v,top+.24,d,b,h)
        box('weathered',u+d/2+.042,v-.46,top+.27,.104,1.19,2.17)
        box('opening',u+.36,v-b/2-.032,top+1.61,1.62,.11,.63)
        box('sill',u+.14,v-.06,top+h+.24,d+.72,b+.41,.28,.031)
        box('lime',u-.33,v+.54,top+h+.52,d*.73,b*.48,.08)
        if serial==9:
            box('tufa',u-.25,v-b*.5-.62,top+.25,1.61,1.23,1.17)
            box('sill',u-.23,v-b*.5-.62,top+1.42,1.77,1.48,.14)
        else:
            box('old',w*.5-.08,l*.18,top+.18,.26,l*.55,.72)
    if serial in (6,9,11,19,21,25,28):
        # Lime over the front edge, chipped away at the old drains.
        for f0,f1 in ((-.45,-.27),(-.24,.034),(.072,.19)):
            box('lime' if serial in (11,21,28) else 'sill',
                .10+(.5*w+.194)*cos(eaves)-.5*l*(f0+f1)*sin(eaves),
                .04+(.5*w+.194)*sin(eaves)+.5*l*(f0+f1)*cos(eaves),
                top-.046,.034,l*(f1-f0),.17,eaves)


def facade(box,w,l,floor,story,n,serial,paint,rng):
    """The seaward skin stands proud of a darkened core. Deep punched reveals,
    patched over bays and shutters follow the older, narrow plot divisions."""
    work = serial in WORKSHOPS
    count = max(3,round(l/rng.uniform(2.72,3.7))) if not work else 3
    door_idx = rng.randrange(0,count)
    bay = l/count
    entry = -.5*l+(door_idx+.5)*bay
    deep = .285
    f = w/2
    for j in range(n):
        z = floor+j*story
        head = rng.uniform(2.18,2.61) if not work else story-.43
        box(paint,f-deep/2,0,z+head,deep,l,story-head)
        last = -.5*l
        for k in range(count):
            door = j==0 and door_idx==k
            width = min(.90*bay,4.2) if work and door else (1.45 if door else rng.uniform(.92,1.35))
            v = -.5*l+(k+.5)*bay
            left,right = v-width*.5,v+width*.5
            box(paint,f-deep/2,(left+last)/2,z,deep,left-last,head)
            last = right
            # One opening in some bays is bricked back in.
            if not door and rng.random()<.105:
                box('buff',f-deep*.59,v,z,deep*.82,width,head)
                continue
            sill = .07 if door else (head-.71 if work else rng.uniform(.81,1.18))
            box(paint,f-deep/2,v,z,deep,width,sill)
            if door and serial in SHUT:
                panel = 'opening'
            elif door:
                panel = rng.choice(('wood','shutters','old','weathered','zinc'))
            else:
                panel = rng.choice(('window','shutters','shaded','sill','weathered','concrete'))
            # Pairs of empty upper bays, a blocked light and shutters
            # in different positions, with gaps where the wood has gone.
            if j==1 and serial in (6,9,28) and k in (1,2):
                panel = 'shaded' if k==1 else 'opening'
            if j==1 and serial in (9,19,25) and k==count-2:
                panel = 'buff'
            box(panel,f-deep+.03,v,z+sill,.08,width,head-sill)
            if not door and j==1 and serial in (6,9,19,25,28) and k in (1,2,count-1):
                side = -1 if (k+serial)%3 else 1
                box('shutters' if k!=2 else 'wood',f+.13,v+side*.73*width,z+sill,
                    .15,.51*width,head-sill,side*.18)
                box('concrete',f+.072,v,z+sill-.12,.36,width+.34,.16)
            if door or serial%3==0:
                box('sill',f+.095,v,z+head,.24,width+.26,.14)
            if work and door:
                box('zinc',f+.67,v,z+head+.22,1.66,width+1.,.16)
                box('weathered',f+1.36,v-width/2-.31,z,.12,.135,head+.25)
            if not door and rng.random()<.28:
                box('weathered',f+.07,v+width*.67,z+sill,.15,.32*width,head-sill)
        box(paint,f-deep/2,(l*.5+last)/2,z,deep,l*.5-last,head)
        for end in (-1,1):
            if end<0 and serial in STAIRS:
                continue
            c = 1 if work or serial%4==1 else 2
            for i in range(c):
                x = (-.5+(i+.5)/c)*w
                box('shaded',x,end*(l/2+.028),z+1.18,1.12,.095,1.24)
                if serial%3==1:
                    box('concrete',x,end*(l/2+.06),z+1.09,1.36,.215,.12)


    return entry


def gable_stair(batch,box,tree,xy,w,l,bottom,floor,story,n):
    """Stepped whitewashed cheek facing the lower lane. The broad slab
    and the dusty risers break the shade on a few otherwise blind walls."""
    end = -l*.5
    z = floor+(story if n>1 else story+.27)
    x = w*.5-2.01
    run = 2.*x
    t,s = xy(-x-.42,end-.93)
    foot = surface(tree,-t,s)+.093
    bottom = min(bottom,foot-.45)
    steps = max(2,round((z-foot)/RISER))
    box('tufa',-x-.53,end-.79,bottom,1.06,1.62,foot-bottom)
    # Keep one continuous stepped profile. Each course has a single riser,
    # tread and cheek. Both flanks return into masonry or ground.
    last = None
    for i in range(steps):
        u = -x+run*i/steps
        v = -x+run*(i+1)/steps
        top = foot+(z-foot)*(i+1)/steps
        j = len(batch.v)
        for side in (u,v):
            batch.v.extend([(*xy(side,end-1.61),bottom),(*xy(side,end-1.61),top),
                            (*xy(side,end+.02),top)])
        batch.face('sill',(j,j+3,j+4,j+1))
        batch.face('concrete',(j+1,j+4,j+5,j+2))
        if last is not None:
            batch.face('earth',(last+4,j+1,j+2,last+5))
        else:
            batch.v.append((*xy(-x,end+.02),bottom))
            batch.face('tufa',(j,j+1,j+2,j+6))
        last = j
    box('plaster',x+.77,end-.8,bottom,1.54,1.65,z-bottom)
    box('sill',x+.78,end-.8,z-.15,1.61,1.75,.18)
    box('buff',x+.77,end-1.52,z,1.55,.22,.82)
    if n>1:
        box('shutters',x+.73,end-.041,z+.03,1.01,.13,2.19)
        box('shaded',-2.64,end-.041,z+1.11,1.25,.136,1.03)
        box('sill',x+.71,end-.31,z+2.23,1.56,.67,.15)


def house(batch,tree,t,s,w,l,n,a,serial,rng):
    def xy(u,v):
        return t+u*cos(a)-v*sin(a),s+v*cos(a)+u*sin(a)
    def box(key,u,v,z,d,b,h,delta=0.):
        batch.block(key,*xy(u,v),z,d,b,h,a+delta)
    grade = [surface(tree,-pt[0],pt[1]) for pt in
             (xy(i*w*.5,j*l*.5) for i in (-1,1) for j in (-1,1))]
    bottom = min(grade)-.91
    floor = max(sum(grade)/4+.22,max(grade)-.54)
    work = serial in WORKSHOPS
    story = rng.uniform(3.64,4.37) if work else rng.uniform(2.97,3.64)
    top = floor + story*n
    paint = rng.choice(['plaster','cream','pale','buff','concrete','rose'])
    if serial in STAIRS:
        paint = 'plaster' if serial in (16,23,29) else 'pale'
    boxing = rng.choice(['tufa','earth','old','buff'])
    # Plinth and body, set into the bank on the uphill side.
    box(boxing,0,0,bottom,w+.17,l+.19,floor-bottom+.07)
    box(paint,-.145,0,floor,w-.29,l,top-floor)
    entry = facade(box,w,l,floor,story,n,serial,paint,rng)
    roof(box,w,l,top,serial,rng)
    if serial in STAIRS:
        gable_stair(batch,box,tree,xy,w,l,bottom,floor,story,n)
    if serial in (6,9,19,28):
        # One old external drain and dark splash repair at the foot.
        v = -l*.5+.23 if serial in (9,28) else .5*l-.28
        box('weathered',w*.5+.11,v,bottom,.18,.16,top-bottom+.04)
        box('tufa',w*.5+.13,v,bottom,.37,.4,floor-bottom+.47)
    if serial in PORCHES:
        length = l*rng.uniform(.38,.59)
        v = .19*l
        box('old',w*.5+.96,v,floor+2.68,2.15,length,.18)
        for side in (-1,1):
            box('tufa',w*.5+1.81,v+side*(length*.5-.18),bottom,.23,.23,floor+2.69-bottom)
        box('sill',w*.5+1.03,v,bottom,2.21,length+.51,floor-bottom+.16)
    if serial%5 in (1,2) or max(grade)-min(grade)>.60:
        # Short masonry steps down to the lane.
        for k in range(3):
            box(boxing,w*.5+.24+.43*k,entry,bottom,.44,2.37,max(.12,floor-bottom-.19*k))
    if work:
        side = l*.34 if entry<0 else -l*.34
        box('weathered',w*.5+.77,side,bottom,1.54,1.91,floor-bottom+.71)
        box('concrete',w*.5+.66,side,floor+.71,1.9,2.04,.19)
    return floor


def court(batch,tree,t,s,yaw,width,depth):
    """Dry-walled yards opening onto the track. One leaf of a timber gate."""
    c,sn = cos(yaw),sin(yaw)
    def xy(u,v):
        return t+c*u-sn*v,s+sn*u+c*v
    def wall(u,v,d,b,h,k):
        base_z = [surface(tree,-p[0],p[1]) for p in
                  (xy(u+d*i/2,v+b*i/2) for i in (-1,0,1))]
        z = min(base_z)-.46
        top = max(base_z)+h
        batch.block(k,*xy(u,v),z,d,b,top-z,yaw)
        batch.block('buff',*xy(u,v),top,d+.10,b+.10,.106,yaw)
    for sg in (-1,1):
        wall(0,sg*width*.5,depth,.38,1.31,'old')
    gap = 3.61
    wall(depth*.5,-width*.31,.48,width*.38,1.36,'tufa')
    wall(depth*.5,width*.19+gap*.5,.46,width*.62-gap,1.41,'tufa')
    for v in (-.12*width,-.12*width+gap):
        wall(depth*.5,v,.67,.63,1.88,'sill')
    u,v = depth*.5-.58,-.12*width+.91
    z = surface(tree,-xy(u,v)[0],xy(u,v)[1])
    batch.block('wood',*xy(u,v),z+.07,.17,1.72,1.44,yaw+.60)


def lane_walls(batch,tree,group,t,s,a):
    """Patched retaining walls step along the old lanes. Repeat long
    stretches of dry stone, with light piers where the walls change line."""
    def xy(u,v):
        return t-u*cos(a)-v*sin(a),s+v*cos(a)-u*sin(a)
    rng = random.Random(SEED+531+group)
    for owner,points in WALLS:
        if owner!=group:
            continue
        for p,q in zip(points,points[1:]):
            start,finish = xy(*p),xy(*q)
            angle = math.atan2(finish[1]-start[1],finish[0]-start[0])
            length = math.dist(start,finish)
            count = math.ceil(length/6.5)
            for j in range(count):
                ends = [tuple(u+(v-u)*(j+k)/count for u,v in zip(start,finish))
                        for k in (0,.5,1.)]
                grade = [surface(tree,-x,y) for x,y in ends]
                low = min(grade)-.42
                high = max(grade)+rng.uniform(.84,1.48)*(.73 if group==3 else 1.)
                batch.block(rng.choice(('old','earth','tufa')),*ends[1],low,
                            length/count+.04,.54,high-low,angle)
                batch.block('sill',*ends[1],high,length/count,.64,.15,angle)
                if j==0:
                    batch.block('concrete',*start,low,.74,.73,high-low+.40,angle)


def hamlets(col,tree,finishes):
    serial = 0
    for i,((t,s,num),layout) in enumerate(zip(COURTS,LAYOUT)):
        assert len(layout)==num
        a = HEEL[i]
        batch = Masonry(finishes)
        for x,y,w,l,n in layout:
            rng = random.Random(SEED+84*serial)
            house(batch,tree,t-x*cos(a)-y*sin(a),s+y*cos(a)-x*sin(a),
                  w,l,n,a+TURN.get(serial,0.)+rng.uniform(-.05,.05),serial,rng)
            serial+=1
        x,y,width,depth = YARDS[i]
        court(batch,tree,t-x*cos(a)-y*sin(a),s+y*cos(a)-x*sin(a),a,width,depth)
        lane_walls(batch,tree,i,t,s,a)
        batch.make(col,'Caserio %02d'%(1+i))


def road_surface(obj,rows):
    """Pale wheel tracks fade into the surrounding rubble."""
    pos = np.asarray(rows)
    t,s,z = pos.transpose(2,0,1)
    colour = ['#786155','#a58e7d','#ae9986','#c2af95','#bfaa93','#a48d7b','#816e62']
    strata = np.array([shared._linear(c)[:3] for c in colour])[None,:,:]
    wear = value(t/5,s/8,23)
    patch = value(t/24,s/19,33)
    edge = np.minimum(np.arange(len(rows)),np.arange(len(rows))[::-1])[:,None]
    fade = ease(0,12,edge)
    rgb = strata*(.86+.19*wear+.14*patch+.09*fade)[...,None]
    detail = np.array([.95,.82,.61,.55,.62,.81,.95])[None,:]
    cover = np.stack((np.broadcast_to(detail,wear.shape),.046*wear,-.13+.06*patch),axis=2)
    point_stains(obj,rgb,cover)


def tracks(col,tree,rock_mat):
    """Weathered dirt roads, rounded at the bends, with broken low shoulder,
    a stony infill and seven exposed banks in cuts made in preparation()."""
    rng = random.Random(TRACK_SEED)
    for j,route in enumerate(ROUTES):
        batch = Masonry({'cut':rock_mat})
        rows = []
        lengths = np.linalg.norm(np.diff(np.asarray(route),axis=0),axis=1)
        steps = np.rint(lengths/TRACK_PITCH).astype(int)
        # Roll gently around the apex. Mitres would double the inner
        # bank back on itself on the two tightest hairpins.
        centres = np.vstack([np.linspace(a,b,n,endpoint=False)
                             for a,b,n in zip(route,route[1:],steps)]+[[route[-1]]])
        r = BEND_RADIUS_STEPS
        kernel = np.ones(2*r+1)/(2*r+1)
        for axis in centres.T:
            axis[r:-r] = np.convolve(axis,kernel,mode='valid')
        tangent = np.gradient(centres,axis=0)
        offsets = tangent[:,::-1]*[1,-1]/np.linalg.norm(tangent,axis=1)[:,None]
        index = 0
        for k,samples in enumerate(steps):
            # Crown the hard-packed centre. Grade breaks meet the underlying
            # triangulation using its ray intersections along both margins.
            cuts = (j,k) in CUTS
            for i in range(samples+int(k==len(route)-2)):
                f = i/samples
                x,s = centres[index]
                u,v = offsets[index]
                index += 1
                w = 1.68+.19*sin(.218*s)+rng.uniform(-.13,.15)
                fade = min(1., i/12 if k==0 else 1., (samples-i)/12 if k==len(route)-2 else 1.)
                def slope(d):
                    return surface(tree,x+u*d,s+v*d)
                z = max(slope(-w),slope(0),slope(w)) + .046 - .24*(1.-fade)**2
                before,after = slope(-w-.8),slope(w+.8)
                # The old cut should never flip sides in a single wheelbase.
                # Follow a wide cross-section and feather the banks together
                # when the hillside flattens at the turn.
                if cuts:
                    bias = min(1.,max(0.,.5+(slope(w+5.)-slope(-w-5.))*.35))
                    crest = sin(pi*f)*(.94+.22*sin(.183*s+.07*x)+rng.uniform(-.14,.14))
                    B = before+(1.-bias)*(crest+max(z-before,0.))
                    A = after+bias*(crest+max(z-after,0.))
                else:
                    B,A = before,after
                profile = ((-w-2.3,slope(-w-2.3)-.49),(-w-.71,B),(-w,z),
                           (-.23,z+.065),(w,z),(w+.75,A),(w+2.3,slope(w+2.3)-.49))
                rows.append([(-x-u*d,s+v*d,h) for d,h in profile])
        # Bed the crown on a little fill at the tightest switchbacks.
        for ordered in (rows, rows[::-1]):
            for start,end in zip(ordered,ordered[1:]):
                delta = start[3][2]-end[3][2]-.165*math.dist(start[3][:2],end[3][:2])
                if delta>0.:
                    for j0 in (2,3,4):
                        x0,s0,z0 = end[j0]
                        end[j0] = x0,s0,z0+delta
        batch.sweep(rows,['cut']*6)
        obj = batch.make(col,'Old track %02d'%(1+j))
        road_surface(obj,rows)


def terraces(col,tree,finishes):
    """Weathered stone field boundaries. Return the broken ends into the slope."""
    for i,(a,b,length,count) in enumerate(TERRACES):
        batch = Masonry(finishes)
        rng = random.Random(TRACK_SEED+51+i)
        for j in range(count):
            start = b-rng.uniform(.3,.6)*length
            span = rng.uniform(.69,1.13)*length
            broken = rng.randint(5,10)
            rows = []
            for piece in range(TERRACE_STEPS):
                s = start+span*piece/(TERRACE_STEPS-1)
                x = a+j*11.3+.14*(s-b)+1.25*sin(.079*s)+rng.uniform(-.27,.27)
                z = surface(tree,x,s)
                h = rng.uniform(.40,.83)
                if piece in (0,TERRACE_STEPS-1,broken) or (j==0 and piece in (3,12,13,17)):
                    h = -.33
                rows.append([(-x+.53,s,z-.63),(-x+.32,s,z+h),(-x-.19,s,z+h-.05),
                             (-x-1.28,s,z-.42)])
            batch.sweep(rows,['basalt','tufa','silt'])
        batch.make(col,'Broken bancales %02d'%(i+1))


def clear_of_works(x,s,buffer):
    """Keep outcrops off the tracks and out of the cultivated compounds."""
    for j,(t0,s0,_) in enumerate(COURTS):
        if abs(x+t0)>68+buffer or abs(s-s0)>75+buffer:
            continue
        a = HEEL[j]
        u = (x+t0)*cos(a)-(s-s0)*sin(a)
        v = (s-s0)*cos(a)+(x+t0)*sin(a)
        for fx,fy,w,l,_ in LAYOUT[j]:
            if abs(u-fx)<w*.5+buffer+1.5 and abs(v-fy)<l*.5+buffer:
                return False
        fyx,fys,l,w = YARDS[j]
        if abs(u-fyx)<w*.5+buffer and abs(v-fys)<l*.5+buffer:
            return False
    for road in ROUTES:
        for (x0,s0),(x1,s1) in zip(road,road[1:]):
            dx,ds = x1-x0,s1-s0
            f = min(1.,max(0.,((x-x0)*dx+(s-s0)*ds)/(dx*dx+ds*ds)))
            if math.hypot(x-x0-f*dx,s-s0-f*ds) < 2.6+buffer:
                return False
    return True


def fragment(batch,tree,rng,x,s,w,l,h,key,old=False):
    """An angular fault block embedded in the bank.
    Long, near-level tops on the dykes. Break down toward the toes.
    """
    n = rng.choice((4,5,5,6))
    j = len(batch.v)
    z = surface(tree,x,s)
    a = rng.uniform(.04,.92)
    drift = rng.uniform(-.16,.16)
    slope = rng.uniform(-.13,.13) if old else rng.uniform(-.33,.33)
    low,high = [],[]
    for k in range(n):
        angle = a + (k+rng.uniform(-.17,.17))*2*pi/n
        u,v = w*cos(angle),l*sin(angle)
        d = rng.uniform(.66,1.13)
        toe = surface(tree,x-u*d,s+v*d)
        low.append((-x+u*d,s+v*d,min(toe,z)-h*.46-.12))
        f = d*rng.uniform(.45,.94)
        high.append((-x+u*f,s+v*f+l*drift,z+h*(rng.uniform(.80,1.06)+v/l*slope)))
    batch.v.extend(low+high)
    for k in range(n):
        i0,i1 = j+k, j+((k+1)%n)
        batch.face(key,(i0,i1,i1+n,i0+n))
    batch.face('weathered' if old and rng.random()<.45 else key,
               tuple(range(j+n,j+2*n)))


def outcrops(col,tree,finishes):
    rng = random.Random(SCARP_SEED)
    batch = Masonry(finishes)
    # Breached basalt sheets. Coarse blocks carry the silhouette of the
    # surviving edges. Heavier pieces stand just up-slope of the talus.
    for a,b,w,l,m in SEAMS:
        for i in range(RIBS):
            s0 = b+rng.uniform(-.84,.84)*l
            x0 = a+(s0-b)*m+rng.uniform(-.62,.3)*w
            scale = rng.uniform(.6,1.55)
            for j in range(CHIPS):
                x = x0+rng.uniform(-7,5)*scale
                s = s0+rng.uniform(-19,19)*scale
                size = rng.uniform(.7,2.)*scale if j<4 else rng.uniform(.24,1.07)
                if not clear_of_works(x,s,2.2*size):
                    continue
                key = rng.choice(('basalt','old','basalt','lava','rust'))
                fragment(batch,tree,rng,x,s,size,size*rng.uniform(1.6,3.35),
                         size*rng.uniform(.33,.77),key,old=True)
    batch.make(col,'Broken basalt shelves')

    debris = Masonry(finishes)
    # Islands of scree. Loose cobbles thin and lighten out into the fans.
    for i in FAN_IDS:
        y,m,w,d = GULLIES[i]
        for j in range(FAN_BLOCKS):
            x = rng.uniform(607.,879.)
            s = y+(x-980)*m + rng.gauss(0.,13+.071*(889-x))
            size = rng.uniform(.27,.92)*(.69+.0025*(x-605))
            if clear_of_works(x,s,size):
                fragment(debris,tree,rng,x,s,size,1.1*size,size*rng.uniform(.35,.91),
                         rng.choice(('rust','old','basalt','tufa','weathered')))
    debris.make(col,'Piedmont scree')

    debris = Masonry(finishes)
    for a,b,l,count in TERRACES:
        for j in range(count):
            for k in range(LOOSE_STONES):
                s = b+rng.uniform(-.44,.51)*l
                x = a+j*11.3+.14*(s-b)+1.25*sin(.079*s)-rng.uniform(.38,3.9)
                if clear_of_works(x,s,.7):
                    fragment(debris,tree,rng,x,s,rng.uniform(.26,.82),rng.uniform(.45,1.34),
                             rng.uniform(.21,.69),rng.choice(('old','basalt','rust')))
    debris.make(col,'Fallen wall stones')


def fractures(col,tree,mat):
    """Breached dykes partly buried by slope debris. Follow the actual
    height and colour of each triangle under a formation, including its
    descending side. A flat cap over a falling slope reads as a building.
    """
    rng = random.Random(660371)
    batch = Masonry({'dyke':mat})
    rgb, detail = [], []
    rock = col.objects['RIDGE_Barrancos'].data
    rock.calc_loop_triangles()
    strata = rock.color_attributes['RIDGE_strata'].data

    def crust(t,s,dz,dark):
        pt,_,idx,_ = tree.ray_cast((t,s,600.),(0.,0.,-1.))
        ids = rock.loop_triangles[idx].vertices
        a,b,c = (rock.vertices[j].co for j in ids)
        ba,ca,d = b-a,c-a,pt-a
        den = ba.x*ca.y-ca.x*ba.y
        u = (d.x*ca.y-d.y*ca.x)/den
        v = (d.y*ba.x-d.x*ba.y)/den
        color = np.array([strata[j].color[:3] for j in ids])
        base_tint = np.array((1.-u-v,u,v)) @ color
        rgb.append(np.clip(base_tint*dark,.023,.68))
        detail.append((.83 if t>-1550 else .33,-.026,-.11))
        batch.v.append((t,s,pt.z+dz))

    for a,b,length,height,dip in RIMS:
        n = rng.randint(6,10)
        for i in range(n):
            f = (i+rng.uniform(-.35,.35))/(n-1)-.5
            w = height*rng.uniform(1.38,2.65)
            x = a+f*length*dip-w*rng.uniform(.08,.71)
            s = b+f*length
            h = height*rng.uniform(.29,.81)*(1.-1.64*f*f)
            length_s = length/n*rng.uniform(.71,1.59)
            j = len(batch.v)
            # A low toe, the ragged joint line of the flow, then rubble
            # breaking up the top. Change the bedding angle at each break.
            count = rng.randint(5,8)
            angles = [2*pi*(k+rng.uniform(-.22,.22))/count for k in range(count)]
            heel = rng.uniform(-.35,.27)
            for level,(r,z,value) in enumerate(((1.24,-.44,.88),(.82,.29,.59),(.43,.81,.81))):
                for k,angle in enumerate(angles):
                    radius = r*rng.uniform(.74,1.17)
                    u = w*(cos(angle)*radius-.06*level)
                    v = length_s*(sin(angle)*radius+heel*level*.39)
                    lift = h*(z+rng.uniform(-.19,.17)+heel*sin(angle)*.48)
                    crust(-x+u,s+v,lift,value*rng.uniform(.86,1.14))
                    if level:
                        p,q = j+count*(level-1)+k,j+count*(level-1)+(k+1)%count
                        batch.face('dyke',(p,q,q+count,p+count))
            top = len(batch.v)
            crust(-x-.09*w,s+.53*heel*length_s,h*rng.uniform(.77,1.24),.95)
            for k in range(count):
                batch.face('dyke',(top-count+k,top-count+(k+1)%count,top))
    obj = batch.make(col,'Breached caps')
    obj.data.polygons.foreach_set('use_smooth',np.ones(len(batch.f),dtype=bool))
    point_stains(obj,np.array(rgb)[None,:,:],np.array(detail)[None,:,:])


def scrub_kit(col,finishes):
    """Draw the plants as low, wind-clipped hummocks with dry stalks
    above a denser core. Scatter linked instances, keeping the variants
    themselves out of the render.
    """
    kit = bpy.data.collections.new('RIDGE_Spurge forms')
    col.children.link(kit)
    kit.hide_render = kit.hide_viewport = True
    rng = random.Random(STEM_SEED)
    for i in range(12):
        batch = Masonry(finishes)
        key = ('sage','thorn','olive','olive')[i%4]
        # Stubby central woody crown and two or three windward shoots.
        for j in range(3+i%2):
            heading = j*2.394+rng.uniform(-.31,.31)
            dx = rng.uniform(.22,.60)*cos(heading) if j else 0.
            dy = rng.uniform(.19,.65)*sin(heading) if j else 0.
            size = rng.uniform(.28,.61) if j else rng.uniform(.62,.91)
            h = rng.uniform(.37,.92) if j else rng.uniform(.63,1.24)
            offset = len(batch.v)
            n = 5 if j else 7
            for level,(r,z) in enumerate(((.61,-.34),(1.,.45),(.48,1.))):
                for k in range(n):
                    a = (k+rng.uniform(-.21,.21))*2*pi/n
                    radius = r*rng.uniform(.67,1.23)*size
                    batch.v.append((dx+radius*cos(a)-z*.036,dy+radius*sin(a)-z*.23,
                                    h*(z+rng.uniform(-.19,.14))))
                    if level:
                        v0,v1 = offset+(level-1)*n+k,offset+(level-1)*n+(k+1)%n
                        batch.face(key if level==2 else 'brush',(v0,v1,v1+n,v0+n))
            batch.face(rng.choice(('thorn',key,'sage')),tuple(range(offset+2*n,offset+3*n)))
        obj = batch.make(kit,'Spurge %02d'%i)
        obj.parent = None
    group = bpy.data.node_groups.new('RIDGE_Scrub patches','GeometryNodeTree')
    for direction in ('INPUT','OUTPUT'):
        group.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    def node(name,x,y):
        n = group.nodes.new(name)
        n.location = (x,y)
        return n
    link = group.links.new
    src = node('NodeGroupInput',-492,270)
    kit_info = node('GeometryNodeCollectionInfo',-494,50)
    kit_info.inputs['Collection'].default_value = kit
    kit_info.inputs['Separate Children'].default_value = True
    kit_info.inputs['Reset Children'].default_value = True
    scatter = node('GeometryNodeInstanceOnPoints',-54,275)
    scatter.inputs['Pick Instance'].default_value = True
    link(src.outputs[0],scatter.inputs['Points'])
    link(kit_info.outputs[0],scatter.inputs['Instance'])
    for j,(field,name) in enumerate((('kind','Instance Index'),('turn','Rotation'),('size','Scale'))):
        attr = node('GeometryNodeInputNamedAttribute',-286,100-199*j)
        attr.data_type = 'FLOAT_VECTOR' if j else 'INT'
        attr.inputs['Name'].default_value = 'RIDGE_'+field
        link(attr.outputs[0],scatter.inputs[name])
    link(scatter.outputs[0],node('NodeGroupOutput',188,263).inputs[0])
    return group


def brush(col,tree,finishes):
    """Keep the original plantings at the field edges. Higher up it is
    only the runoff channels and the lee of broken lava that hold water.
    Leave the tops and interfluves mostly bare.
    """
    rng = random.Random(THORN_SEED)
    branches = random.Random(STEM_SEED+1)
    roots,kind,turn,size = [],[],[],[]
    def tuft(x,s,r,hue=None):
        u = branches.uniform
        z = surface(tree,x,s)
        roots.append((-x,s,z-.06*r))
        index = branches.randint(0,11)
        if hue in ('thorn','sage','olive'):
            index = index//4*4+('sage','thorn','olive').index(hue)
        kind.append(index)
        turn.append((u(-.16,.13),u(-.08,.1),u(-.9,.9)))
        size.append((r*u(.74,1.12),r*u(.89,1.21),r*u(.62,1.09)))
    for x0,s0,dx,ds,count in THORNS:
        for j in range(count):
            x,s = x0+rng.gauss(0,dx),s0+rng.gauss(0,ds)
            if x<INLAND+6. or not clear_of_works(x,s,1.42):
                continue
            scale = rng.triangular(.35,1.62,.58)
            if base.release_view(-x,s):
                scale *= .82
            hue = rng.choice(('thorn','sage','thorn','olive','old'))
            for k in range(rng.choice((1,1,2,2,3))):
                r = scale*rng.uniform(.55,1.03)
                tuft(x+rng.uniform(-.68,.68),s-.81*k,r,hue)
    # Separate seed, so a change of density above the farms doesn't
    # affect the details beside the roads.
    rng = random.Random(140377)
    for lo,hi,heads in DRAINS[:2]:
        for a,b,m,w,_ in heads:
            dense = lo<1000 and b>1840
            n = rng.randint(5,8) if dense else rng.randint(2,5)
            for i in range(n):
                xx = rng.uniform(lo+.11*(hi-lo),a)
                ss = b+(xx-a)*m + rng.gauss(0.,w*.37)
                for _ in range(rng.randint(10,36)):
                    x = xx + rng.gauss(0.,w*.32)
                    s = ss + m*(x-xx) + rng.gauss(0.,w*.25)
                    r = rng.triangular(.5,2.05,1.03)
                    if not clear_of_works(x,s,1.42*r) or surface(tree,x,s)<2.:
                        continue
                    tuft(x,s,r)
    points = mesh(col,'Patches of spurges',roots,[],[])
    for name,data,t,prop,dtype in [('kind',kind,'INT','value','i'),('turn',turn,'FLOAT_VECTOR','vector','f'),
                                   ('size',size,'FLOAT_VECTOR','vector','f')]:
        attr = points.data.attributes.new(name='RIDGE_'+name,type=t,domain='POINT')
        attr.data.foreach_set(prop,np.asarray(data,dtype=dtype).ravel())
    points.modifiers.new('RIDGE_Spurges','NODES').node_group = scrub_kit(col,finishes)


def wires(col,finishes,index,heads,sense,supports=((-0.55,0.),(.55,0.))):
    """Suspended lines with a shallow sag. Swing only across the span. Key
    the varying crosswind as a shape key so the attachments stay nailed down.
    """
    batch = Masonry(finishes)
    coords = []
    for span,(a,b) in enumerate(zip(heads,heads[1:])):
        for offset_x,offset_z in supports:
            rows = []
            sag = (.026+.004*sin(3*span+index+offset_x))*(b[1]-a[1])
            for i in range(SPAN_STEPS+1):
                u = i/SPAN_STEPS
                t,s,z = (aa+(bb-aa)*u for aa,bb in zip(a,b))
                bow = sag*4*u*(1-u)
                t += offset_x + sense*bow*.24
                z += offset_z - bow*.97
                row = []
                for j in range(4):
                    theta = j*pi*.5
                    row.append((t+.014*cos(theta),s,z+.014*sin(theta)))
                    coords.append(sense*bow*.129)
                rows.append(row)
            offset = len(batch.v)
            batch.sweep(rows,['wood']*3)
            for i in range(SPAN_STEPS):
                a0 = offset+i*4
                batch.face('wood',(a0+3,a0+7,a0+4,a0))
    o = batch.make(col,'Span %02d'%(index+1))
    o.visible_shadow = False
    o.shape_key_add(name='Rest')
    keys = o.data.shape_keys
    keys.name = o.name+' sway'
    k = o.shape_key_add(name='Gust',from_mix=False)
    k.slider_min = -1.
    for xyz,w in zip(k.data,coords):
        xyz.co.x += w
        xyz.co.z += abs(w)*.27
    for f in range(-6,294,4):
        f1 = f+index*8.73
        k.value = (.42*sin(f1*.121)+.35*sin(f1*.196+.28*index)+.17*cos(f1*.051))
        k.keyframe_insert(data_path='value',frame=f)
    keys.animation_data.action.name = o.name+' breeze'
    base.master(keys)


def poles(col,tree,finishes):
    batch = Masonry(finishes)
    rng = random.Random(SEED+33)
    for index,(x0,s0,m,count) in enumerate(LINES):
        heads = []
        for i in range(count):
            s = s0+i*31.7+rng.uniform(-1.7,1.7)
            x = x0+m*(s-s0)
            z = surface(tree,x,s)
            h = 7.88+rng.uniform(-.31,.42)
            batch.block('wood',-x,s,z-.25,.195,.18,h+.25)
            batch.block('old',-x,s,z+h-.56,1.41,.12,.16)
            for sign in (-1,1):
                batch.block('zinc',-x+sign*.55,s,z+h-.41,.11,.11,.14)
            heads.append((-x,s,z+h-.269))
        # Wind is mostly along these runs. Some turn far enough to put the
        # crosswind on the other side, giving them the opposite deflection.
        wires(col,finishes,index,heads,-1 if m>-.158 else 1)
    for x,s in LEANERS:
        batch.block('weathered',-x,s,surface(tree,x,s)-.2,.18,.17,rng.uniform(4.1,7.6),
                    lean=(rng.uniform(-.26,.11),rng.uniform(-.43,-.24)))
    batch.make(col,'Field telephones')


# The feeder follows the old lots across the little saddle
# behind the apron. The conductors share the wind keys of the phone lines.
FEED = ((654,2503,10.8),(699,2594,12.6),(749,2682,11.8),(797,2762,12.1),
        (847,2858,13.1),(895,2967,11.6),(969,3061,11.4))


def tower(batch,key,t,s,z,height,foot,head,stages):
    """A narrow battered steel trestle. Individual diagonals and feet
    give the silhouette some transparency and a definite taper."""
    def xy(i,k):
        w = foot+(head-foot)*k/stages
        return t+(-1 if i in (0,3) else 1)*w,s+(-1 if i<2 else 1)*w
    for i in range(4):
        x,y = xy(i,0)
        p,q = xy(i,stages)
        batch.block('old',x,y,z-.85,.44,.44,1.08)
        batch.block(key,x,y,z,.133,.133,height,(i%2)*.06,(p-x,q-y))
        for k in range(stages):
            a,b = (i,i+1) if k%2==0 else (i+1,i)
            x0,y0 = xy(a%4,k)
            x1,y1 = xy(b%4,k+1)
            batch.block(key,x0,y0,z+k*height/stages,.085,.085,height/stages,
                        lean=(x1-x0,y1-y0))


def feeder(col,tree,finishes):
    batch = Masonry(finishes)
    heads = []
    supports = ((-1.63,-1.44),(1.63,-1.44),(0.,.12))
    for i,(x,s,height) in enumerate(FEED):
        z = surface(tree,x,s)
        key = ('wood','weathered','wood','shaded','rust','wood','old')[i]
        top = z+height
        tower(batch,key,-x,s,z,height,.58,.165,6)
        batch.block(key,-x,s,top-1.77,3.84,.34,.21)
        batch.block('shaded',-x,s,top-.12,.67,.52,.16)
        for u,v in supports:
            batch.block('opening',-x+u,s,top+v-.17,.18,.16,.195)
        heads.append((-x,s,top))
    batch.make(col,'High tension line')
    wires(col,finishes,len(LINES),heads,-1,supports)


def hill_station(col,tree,finishes):
    # A low service shed and an unlit aerial at the end of the switchback.
    batch = Masonry(finishes)
    t,s = -956.,3294.
    grades = [surface(tree,-t+u,s+v) for u in (-3.5,3.5) for v in (-4.,4.)]
    low,high = min(grades)-.63,max(grades)+.15
    batch.block('tufa',t,s,low,7.4,8.8,high-low,.13)
    batch.block('plaster',t,s,high,5.9,7.2,3.13,.13)
    batch.block('old',t,s,high+3.13,6.35,7.59,.34,.13)
    batch.block('concrete',t,s,high+3.47,6.18,7.44,.16,.13)
    batch.block('shaded',t+.8,s-3.49,high,1.87,.13,2.32,.13)
    batch.block('wood',t+3.03,s-.58,high+1.54,.16,1.59,.73,.13)
    batch.block('sill',t+.76,s-3.81,high+2.42,2.26,.94,.14,.13)
    t,s = -961.,3304.
    z = surface(tree,-t,s)
    tower(batch,'wood',t,s,z,14.63,.78,.20,9)
    batch.block('weathered',t,s,z+14.41,.27,.25,4.63)
    for i,h in enumerate((7.34,11.93,14.27)):
        batch.block('old',t+.16,s,z+h,2.39+.28*i,.21,.14)
        batch.block('wood',t+1.31+.14*i,s,z+h-.63,.13,.12,1.69)
    batch.make(col,'Relay post')


def cistern(col,tree,finishes):
    """A squat limewashed tank. Dirty masonry plinth, chipped coping,
    old concrete cap, little inspection hatch and an outside draw-off."""
    t,s = -764.,2393.
    n = 24
    a = [i*2*pi/n for i in range(n)]
    grades = [surface(tree,-t-3.8*cos(v),s+3.8*sin(v)) for v in a]
    low,base_z = min(grades)-.68,max(grades)+.14
    top = base_z+2.95
    batch = Masonry(finishes)
    layers = ((low,3.69,'old'),(base_z,3.69,'old'),(base_z+.11,3.43,'old'),
              (base_z+.51,3.43,'buff'),(top-.22,3.43,'plaster'),
              (top-.13,3.59,'weathered'),(top+.05,3.59,'pale'),
              (top+.15,3.31,'sill'))
    for j,(z,r,key) in enumerate(layers):
        for i,v in enumerate(a):
            batch.v.append((t+r*cos(v),s+r*sin(v),z+.033*cos(3*v)))
            if j:
                p,q = (j-1)*n+i,(j-1)*n+(i+1)%n
                batch.face(key,(p,q,q+n,p+n))
    batch.face('concrete',tuple(range(len(batch.v)-n,len(batch.v))))
    batch.block('sill',t+.72,s-1.3,top+.1,1.22,1.29,.19,.16)
    batch.block('weathered',t+.72,s-1.3,top+.29,1.34,1.4,.13,.16)
    batch.block('rust',t+2.49,s-2.72,low,.18,.19,top-low)
    batch.block('old',t+2.33,s-2.44,base_z,.46,.6,.6,-.32)
    batch.make(col,'Water for the terraces')


def build():
    col = bpy.data.collections.new('RIDGE')
    bpy.context.scene.collection.children.link(col)
    tree, rock_mat = terrain(col)
    finishes = paints()
    hamlets(col,tree,finishes)
    tracks(col,tree,rock_mat)
    terraces(col,tree,finishes)
    poles(col,tree,finishes)
    feeder(col,tree,finishes)
    hill_station(col,tree,finishes)
    cistern(col,tree,finishes)
    outcrops(col,tree,finishes)
    fractures(col,tree,rock_mat)
    brush(col,tree,finishes)
