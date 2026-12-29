"""Starboard upper enamel. Only the SKIN slot on the original RR58 wing is modified.

The permanent shared batches carry all stencils, heads and panel seams. This
pass records handling *in the paint*. Two data maps are made at assembly,
in metres in the frame of the wing, and stored in the .blend. No disk cache,
Python callbacks or screen coordinates. All changes of light are reflections.
"""
import math
import bpy
import numpy as np
import base
import shared
import assets

SEED = 376050
APRON_MM = .10                # finer than one in-focus S3 pixel
APRON_DY = .108               # omit blank area on the inboard side
APRON_SIZE = (.544,.336)
FIELD_MM = 2.5                # near and mid field excluding macro detail
NEUTRAL = 128./255.
# Leave a little room for the raised lips either side of a cut.
RELIEF = 36./255.
# First two numbers are offsets in m from the inspection centre. Then
# CCW heading of a stroke, half-length, half-width, radius of curvature.
WIPES = (
    (-.159, .157, 219, .157, .051, .251),
    (-.051, .221, 167, .163, .035, .425),
    ( .214, .062, 106, .092, .038, .33),
)
WIPE_PRESSURE = (.63, .76, .47)  # the last pass is almost dry
# CCW from aft. Radius, arc half-length and width in m.
CRESCENTS = ((132.,.206,.046,.00086), (23.,.214,.027,.00063))
# Short sections of the score where the enamel has started to craze.
# Index of crescent, distance along it, spread, number of fractures.
CRAZING = ((0,.015,.009,36),(0,-.018,.005,11),(1,-.011,.004,17))
# Clusters near the two tool rests. Each scratch has its own taper and clock.
HAIRS = (
    (-.158,.139,  27, .021, 7),
    (-.177,.121,  52, .015, 4),
    ( .183,.109, 147, .032, 6),
    ( .199,.085, 111, .013, 3),
)
# Irregular flakes lifted by grit at the ends of tool tracks.
NICKS = (
    (-.1631,.1356, 34., .0019,.00053),
    (-.1604,.1371, 46., .00059,.00038),
    ( .1778,.1181, 154.,.0013,.00034),
    ( .1921,.0887, 128.,.00083,.00045),
)
# Cluster origins, size, count of pores identified by the polish.
PORES = (
    (-.161,.134, .007,21), (-.192,.106,.021,17),
    (-.146,.196, .024,19), (-.083,.208,.006,12),
    ( .182,.106, .011,25), ( .216,.046,.016, 9),
    ( .155,.171, .023,14),
)
# Grit embedded in the cloth leaves a few scores through the clearcoat.
GRIT = (
    (-.106,.206,189., .039, .49, 6),
    (-.087,.195,186., .023, .42, 5),
    (-.058,.222,196., .024, .32, 4),
    ( .170,.151,144., .022, .37, 4),
)
# Along the curved edge of a wipe the pad rocks onto its seam. Only the
# heaviest part of that pass scores through the varnish.
PAD_EDGES = (
    (-.129,.190,202.,.078,.009,.263,49),
    (-.066,.213,187.,.061,.005,.415,32),
    ( .207,.083,122.,.057,.007,.303,43),
)
# Abrasive compound gathered where the fold in the cloth took pressure.
RUB_BANDS = (
    (-.116,.211,186.,.027,.006,.34,92),
    (-.156,.176,208.,.013,.004,.22,36),
    ( .182,.110,146.,.010,.003,.30,14),
)
DULL = ((-.218,.086,218,.034,.015), (.218,-.004,96,.022,.009))
# Partial impressions in dried compound at the turn of the rag. Last
# three values are the patch in the supplied opacity map and its strength.
CONTACTS = (
    (-.2053, .0912,  31., .0153,.0112, 1017,874, .65),
    (-.2282, .0864,  45., .0148,.0101,  662,979, .49),
    (-.2287, .0597,  47., .0132,.0107,  855,159, .30),
)
# Old abrasion intersected by the more recent polishing. Headings of
# the fine lines need not follow the newer strokes. Lengths in metres.
UNDER_WAX = (
    (-.216,.100,  11., .018,.016, .49, 16),
    (-.185,.168,  89., .018,.014,-.15, 12),
    (-.134,.186, 161., .025,.017,-.37, 19),
    (-.099,.213,  22., .045,.009, .54,  5),
    ( .218,.026,  57., .024,.013, .20, 15),
    ( .201,.077, -30., .018,.004,-.21,  7),
    ( .038,.213, -17., .029,.007, .22, 10),
    ( .071,.210,  37., .015,.012, .27,  6),
)
# Stations from shared._wing_markings. The j=18 disc belongs to COVER.
TRANSVERSE = (35.90,40.05,43.28)
WALK = (37.15,40.02,3.95)
JOINTS = (2.48,WALK[2],5.81)
TRAILS = ((40.05,4.775,.63,.027), (40.05,4.09,.29,.016), (43.28,5.37,.34,.019))
RINGS = tuple((j,base.COVER_XY[1]) for j in (19,20,21,22))
# Fixed-wing blanks also visible from the fin. These stations are on the
# same seal lines, continuing the two turn-key sizes in the shared batches.
OUTER = ((23,5.07),(24,5.07)) + tuple((j,6.76) for j in range(19,25))
OUTER_AGE = ((.12,.034),(-.084,-.029),(.088,.041),(-.05,-.04),
             (-.124,-.027),(.014,.058),(.171,.083),(.073,.052))
# Two-pin tool engagement on the smaller screw-in blanks, indexed by
# station. Clocking varies with seal compression after servicing.
PIN_ANGLES = {19:12.,20:127.,22:68.}
OUTER_PIN = {(23,5.07):166.,(19,6.76):113.,(20,6.76):81.,
             (22,6.76):34.,(23,6.76):46.}
PIN_RADIUS = .069
PIN_PROFILE = ((-1.85,.20,0),(-.61,.215,3),(-.38,.24,3),(-.12,.41,3),
               (.04,.63,1),(.28,.76,2),(.72,.805,2),(1.05,.765,1),
               (1.35,.66,1),(1.87,.35,0),(3.46,-.16,0))
BURNISHED = (19,21)
SEAT_HEADS = 8
WORN_HEADS = (0,1,3,7)
WIPED_HEADS = (0,2,3,7)
BUFFS = ((119,3.98),(123,3.92),(127,3.98))
DASH_COUNT = 14
# Index and fraction of the 205 mm walk pitch, number of flecks.
DASH_RUBS = ((6,.137,5),(10,.414,3))
RUB_STEPS = 11
RING_SEGMENTS = 224
HEAD_SEGMENTS = 24
SHOULDER = ((-.92,.86,0),(-.22,1.23,1),(-.05,1.28,2),(.18,1.302,2),
            (.54,1.214,2),(.95,.992,1),(1.3,.513,1),(1.84,.28,0),(3.6,-.13,0))
HEAD_RUNS = ((2.48,111,132),(3.95,111,153))
HEAD_PROFILE = ((-.58,.55,0),(-.19,.735,1),(.06,.85,1),(.43,.80,2),
                (.98,.68,1),(1.40,.53,0),(1.98,.28,0),(3.04,-.133,0))
POLISHED = ((-.58,.55,0),(-.19,.77,1),(.06,.85,1),(.36,.845,2),
            (.82,.763,2),(1.58,.63,2),(1.99,.55,2),(2.45,.328,0),(3.47,-.133,0))
JOINT_SEGMENTS = 384
# Transmission through the aged inboard varnish at the common mount.
# This fades back to the shared clearcoat across the outboard transition.
COAT_TINT = (.784,.779,.772,1.)
COAT_GAIN = .225
RELIEF_M = .000102            # maximum cut, includes overlaps
PEEL_SCALE = 1530.           # grain about 0.65 mm across
CLEAN_FIELD = .845           # retains fine marks under the clearcoat
POLISH_RADIUS = (.37, .87)   # reach from the working position, smooth falloff
POLISH_TINT = (.926,.990,1.,1.)
AGED_TINT = (.835,.832,.821,1.)
WALK_GLOSS = .038            # roughness of the polished fold
# Differences between removable panels and their neighbours, in inspection order.
CLOSURES = ((.088,.018),(-.096,-.033),(.062,.028),(.011,.023))
# Old compound left by successive removals, along a fraction of each seal.
# Centre angle and extent in radians, radius relative to seal and width in m.
RESIDUE = (
    (1.46,.82,.010,.015), (4.38,.72,-.023,.016),
    (2.92,.89,.014,.024), (.14,.96,-.011,.021),
)
IMPERFECTION = 'acg_surfaceimperfections003'

def smooth(x):
    t = np.clip(x,0.,1.)
    return t*t*(3.-2.*t)


class Patina:
    """R and G store loss of reflectance and change of roughness.
    Both rest at byte 128. B stores cut depth locally, panel ID at distance.
    EXTEND therefore gives clean lacquer around both maps.
    Draw only in the small bounds touched by a mark.
    """
    def __init__(self, name, cx, cy, sx, sy, texel_mm):
        self.name = 'SKIN_'+name
        self.xy = (cx,cy)
        self.size = (sx,sy)
        self.px = texel_mm / 1000.
        w,h = round(sx/self.px),round(sy/self.px)
        self.x = (np.arange(w,dtype='f')+.5-w*.5)*self.px
        self.y = (np.arange(h,dtype='f')+.5-h*.5)*self.px
        self.data = np.zeros((h,w,4),dtype='f')
        self.data[:,:,:2] = NEUTRAL
        self.data[:,:,3] = 1.

    def patch(self, x,y, rx,ry):
        a,b = np.searchsorted(self.x,[x-rx,x+rx])
        c,d = np.searchsorted(self.y,[y-ry,y+ry])
        return self.data[c:d,a:b], self.x[None,a:b]-x, self.y[c:d,None]-y

    def stroke(self, x,y, angle, hx,hy, radius=None):
        a = math.radians(angle)
        c,s = math.cos(a),math.sin(a)
        sag = hx*hx*.65/abs(radius) if radius else 0.
        p,u,v = self.patch(x,y,abs(c)*hx+abs(s)*(hy+sag),abs(s)*hx+abs(c)*(hy+sag))
        t = c*u+s*v
        n = -s*u+c*v
        if radius:
            n -= t*t/(2.*radius)
        return p,t/hx,n/hy

    def pack(self):
        h,w = self.data.shape[:2]
        im = bpy.data.images.new(self.name,w,h,alpha=False,is_data=True)
        im.colorspace_settings.name = 'Non-Color'
        np.clip(self.data,0.,1.,out=self.data)
        im.pixels.foreach_set(self.data.ravel())
        im.update()
        im.pack()
        del self.data
        return im


def lay(p, f, dirt, scuff, depth=0.):
    p[:,:,0] += f*dirt
    p[:,:,1] += f*scuff
    if depth:
        p[:,:,2] += f*depth


def fibres(rng, u, pitch):
    """Irregular pressure across the folded edge of a cloth."""
    n = math.ceil(4./pitch)
    taps = rng.standard_normal(n+1).astype('f')
    i = np.clip((u+2.)/pitch,0.,n-.01)
    j = i.astype(np.int32)
    return taps[j]+(taps[j+1]-taps[j])*smooth(i-j.astype('f'))


def wipe_passes(m,rng):
    for i,s in enumerate(WIPES):
        p,t,q = m.stroke(*s)
        # A cloth picks up compound in streaks, then runs dry.
        q += .073*np.sin(3.8*t+i)+.012*np.sin(9.9*t+i)
        q *= 1. + t*(.23,-.21,.31)[i]
        f = smooth((1.-t*t-q*q)/.78)*WIPE_PRESSURE[i]
        lines = fibres(rng,q+.021*t,.15)*.40 + fibres(rng,q,.029)*.38
        lines += fibres(rng,q-.013*t,.008)*.27
        pressure = .76+.18*np.sin(8.*q+13.*t)+.19*np.cos(19.*q-5.*t)
        amount = f*(.46 + lines*pressure + .24*np.sin(4.*t+i))*(1.-.3*t)
        lay(p,amount,.074,.098)
        lay(p,f,-.083,-.062)
        lay(p,f*smooth((q-.17)*2.),.074,.078)


def pad_edges(m):
    """Feather the wiped field into the isolated tool scores."""
    rng = np.random.default_rng(SEED+9)
    for x,y,az,h,w,r,total in PAD_EDGES:
        a = math.radians(az)
        c,s = math.cos(a),math.sin(a)
        for i in range(total):
            u,v = rng.normal(0,(.50*h,.65*w))
            v += u*u/(2*r)
            l = rng.uniform(.005,.036)
            px,py = x+c*u-s*v,y+s*u+c*v
            p,t,q = m.stroke(px,py,az+math.degrees(u/r)+rng.normal(0,1.9),
                             l,rng.uniform(.00015,.00058),r)
            f = smooth((1.-q*q-t*t)*1.5)*np.clip(.65+.40*fibres(rng,t,.124),0,1)
            # Some fibres pick up compound while adjacent ones smear it.
            factor = rng.uniform(-.066,.080)
            lay(p,f,factor,factor*.96,rng.uniform(.011,.072))


def crescents(m,rng):
    for phi,r,length,width in CRESCENTS:
        a = math.radians(phi)
        p,t,q = m.stroke(r*math.cos(a),r*math.sin(a),phi+90,length,width,r+.026)
        slip = .075*fibres(rng,t,.06)+.19*np.sin(4.*t)
        q += slip
        f = smooth((1.-t*t-q*q)/.69)*(.70+.35*fibres(rng,t,.08))
        f *= np.clip(.9+.44*fibres(rng,q,.18),0,1.3)
        f *= .74 + .19*np.sin(12.*t+phi)+.09*np.sin(31.*t)
        lay(p,f,.192,.149,.438)
        lay(p,smooth(1.-t*t-(q*3.+1.99)**2),-.083,-.077)


def broken_edge(m):
    rng = np.random.default_rng(SEED+8)
    for i,station,spread,total in CRAZING:
        phi,r,_,width = CRESCENTS[i]
        a = math.radians(phi)
        for _ in range(total):
            along = rng.normal(station,spread)
            offset = r - along*along/(2.*(r+.026)) + rng.normal(-width*.58,width*.64)
            x = offset*math.cos(a)-along*math.sin(a)
            y = offset*math.sin(a)+along*math.cos(a)
            l = min(.00219,.00015+abs(rng.normal(0.,.00075)))
            w = rng.uniform(.00013,.00043)
            p,t,q = m.stroke(x,y,phi+90+rng.normal(4.,24.),l,w)
            f = smooth((1.-t*t-q*q+.26*fibres(rng,t,.23))*2.1)
            lay(p,f,.31,.088,rng.uniform(.39,.81))


def tool_hairs(m,rng):
    for x,y,angle,length,num in HAIRS:
        for j in range(num):
            dx,dy = rng.normal(0,.0024,2)
            w = rng.uniform(.00013,.00033)
            l = length*rng.uniform(.21,.57)
            p,t,q = m.stroke(x+dx,y+dy,angle+rng.normal(0,5),l,w,rng.uniform(.1,.57))
            f = smooth((1.-t*t-q*q)/.80)
            f *= np.clip(.7+.31*fibres(rng,t,.18),0,1.)
            rolled = smooth(1.-t*t-((q+.78)/.45)**2)
            lay(p,rolled,-.117,-.074,-.084)
            lay(p,f,rng.uniform(.12,.25),.127,.51)


def dragged_grit(m,rng):
    chatter = np.random.default_rng(SEED+10)
    for x,y,angle,h,radius,count in GRIT:
        for j in range(count):
            along = rng.uniform(-.46,.46)*h
            offset = rng.normal(0.,.00235)
            h0 = h*rng.uniform(.33,1.)
            p,t,q = m.stroke(x-along,y-offset,angle+rng.normal(0,1.8),h0,
                              rng.uniform(.00025,.00048),radius*rng.uniform(.77,1.2))
            # Brief chatter, predominantly a continuous score through the paint.
            q += .19*np.sin(4.*t+j)+.045*fibres(rng,t,.073)
            pressure = smooth(1.-t*t)*np.clip(.81+.24*fibres(rng,t,.128),0,1.)
            # Vary the depth as well as the width. A constant flank angle
            # reflects the entire horizon as parallel pencil lines.
            bite = np.clip(.78+.34*fibres(chatter,t,.20)+.112*fibres(chatter,t,.031),.24,1.12)
            q += .073*fibres(chatter,t,.095)
            f = np.maximum(0.,pressure-np.abs(q)*(1.+.174*np.cos(j+t*7.)))
            # Most grains fall out of the fold before reaching the far
            # side. A few persist to leave a longer, separate trace.
            if j%3:
                bite *= .26 + .58*smooth(.8-1.7*t*t+.42*np.sin(8*t+j))
            lay(p,f*bite,.221,.109,rng.uniform(.47,.788))
            # Displaced lacquer collects unevenly along the wall of the cut.
            edge = smooth(1.-((q-pressure*.93)/.43)**2)*pressure*(.62+.34*np.sin(j+t*17.))
            lay(p,edge,-.074,-.039,-.084)


def tool_flecks(m,rng):
    rng_lip = np.random.default_rng(SEED+7)
    for nick in NICKS:
        p,t,q = m.stroke(*nick)
        irregular = .53+.18*fibres(rng,t,.27)+.12*fibres(rng,q,.47)
        dip = smooth(1.1-t*t-q*q)
        lay(p,dip,-.059,-.035)
        hull = irregular-t*t-q*q
        lifted = smooth((.42-np.abs(hull+.093))/.36)
        lifted *= .54+.23*fibres(rng_lip,t,.19)-.24*q
        lay(p,lifted,-.189,-.09,-.137)
        lay(p,smooth(hull*4.4),.45,.185,.67)
    for cx,cy,scale,num in PORES:
        for i in range(num):
            x,y = rng.normal((cx,cy),scale)
            w = min(.00054,.00015+abs(rng.normal(0,.00017)))
            p,t,q = m.stroke(x,y,rng.normal(13.,25.),w*rng.uniform(1.,2.15),w)
            lay(p,smooth(1.-t*t-q*q),rng.uniform(.17,.46),.12,rng.uniform(.09,.35))


def rubbed_spots(m,rng):
    for i,spot in enumerate(DULL):
        p,t,q = m.stroke(*spot)
        # A turn of the wrist leaves pressure on one side of the fold.
        q += t*t*.35
        f = smooth(1.-t*t-q*q)
        lay(p,f*(.77+.26*fibres(rng,q,.07)+.35*fibres(rng,t,.3)),
            (.026,.055)[i],(.052,.108)[i])


def contact(m):
    """Pushes of two fingers, one dragged. Only a fraction of the traces
    survives polishing. Resample in the existing lacquer map at assembly.
    """
    im = bpy.data.images.load(assets.path('acg_fingerprints009','opacity'),check_existing=False)
    try:
        im.name = 'SKIN_Contact source'
        im.colorspace_settings.name = 'Non-Color'
        w,h = im.size
        pixels = np.empty((h,w,4),dtype='f')
        im.pixels.foreach_get(pixels.ravel())
        alpha = pixels[::-1,:,0].copy()
    finally:
        bpy.data.images.remove(im)
    rng = np.random.default_rng(SEED+22)
    for x,y,angle,rx,ry,u,v,strength in CONTACTS:
        p,t,q = m.stroke(x,y,angle,rx,ry)
        # 0.085 mm per texel of the pressure source. A little slip and
        # compression towards the pad. Subsample before the cubic read.
        a = u+t*rx/.000085+12*q*q
        b = v-q*ry/.000085-8*np.sin(t*2)
        i,j = a.astype(np.int32),b.astype(np.int32)
        a,b = a-i,b-j
        ridges = ((1.-b)*((1.-a)*alpha[j,i]+a*alpha[j,i+1]) +
                   b*((1.-a)*alpha[j+1,i]+a*alpha[j+1,i+1]))
        texture = .81 + .28*fibres(rng,t+.2*q,.28) + .14*fibres(rng,q,.38)
        contact = smooth((1.-t*t-q*q)/.65)*np.clip(texture,0.,1.25)*strength
        lay(p,contact*ridges,.253,.304,-.029)


def previous_service(m):
    """Shallow intersecting hairlines. A polished bank on one side of a
    scratch briefly catches light, even where most of the groove is filled.
    """
    rng = np.random.default_rng(SEED+23)
    for x,y,az,span,scatter,r,n in UNDER_WAX:
        for j in range(n):
            u,v = rng.normal(0.,(.37*span,.6*scatter))
            angle = math.radians(az)
            px = x+u*math.cos(angle)-v*math.sin(angle)
            py = y+u*math.sin(angle)+v*math.cos(angle)
            length = rng.uniform(.14,1.)*span
            halfwidth = rng.uniform(.000128,.000311)
            p,t,q = m.stroke(px,py,az+rng.normal(0,5.4),length,halfwidth,
                             r*rng.uniform(.68,1.71))
            q += .127*fibres(rng,t,.176)
            bite = np.clip(.43+.43*fibres(rng,t,.148),0.,1.)
            cut = smooth((1.-t*t-q*q)/.68)*bite
            rolled = smooth(1.-t*t-((q-.98)/.63)**2)*bite
            lay(p,cut,rng.uniform(.008,.082),.039,rng.uniform(.031,.146))
            lay(p,rolled,-.066,-.043,-.045)


def compound(m):
    """A few chalky flecks torn off the dry edge, some pulled into a
    very short tail. The worn side scatters, the side it cleaned shines.
    """
    rng = np.random.default_rng(SEED+24)
    for x,y,az,spread,number in ((-.201,.102,226.,.011,22),(-.127,.172,213.,.006,14),
                                 (-.068,.223,177.,.017,17),(.212,.057,109.,.016,14),
                                 (.066,.204,181.,.007,11)):
        for _ in range(number):
            cx,cy = rng.normal((x,y),spread)
            w = rng.uniform(.00017,.00067)
            l = w*rng.uniform(1.,3.4)
            angle = rng.normal(az,14.)
            p,t,q = m.stroke(cx,cy,angle,l,w)
            crumb = smooth((.8-t*t-q*q+.18*fibres(rng,t,.43)+.11*fibres(rng,q,.52))*2.)
            lay(p,crumb,-.098,.104,-.106)
            lay(p,crumb*smooth(3.*t+.27),.269,.101,.209)
            if rng.random()<.31:
                p,t,q = m.stroke(cx,cy,angle,l*rng.uniform(2.,5.),w*.8)
                lay(p,smooth(1.-t*t-q*q)*smooth(t*5.),.074,-.082,.093)


def microgrooves(m):
    rng = np.random.default_rng(SEED+5)
    for x,y,az,span,width,radius,count in RUB_BANDS:
        a = math.radians(az)
        for j in range(count):
            u = rng.normal(0.,span)
            v = rng.normal(0.,width)+u*u/(2.*radius)
            px = x+u*math.cos(a)-v*math.sin(a)
            py = y+u*math.sin(a)+v*math.cos(a)
            angle = az + math.degrees(u/radius) + rng.normal(0,3.)
            h = rng.uniform(.0008,.0097)
            w = rng.uniform(.000165,.00031)
            p,t,q = m.stroke(px,py,angle,h,w,radius)
            f = smooth(1.-t*t-q*q)*(.86+.13*fibres(rng,t,.24))
            lay(p,f,.043,.076,rng.uniform(.14,.371))


def apron():
    x,y = base.COVER_XY
    m = Patina('Service',x,y+APRON_DY,*APRON_SIZE,APRON_MM)
    m.y += APRON_DY  # all stroke coordinates remain relative to COVER_XY
    rng = np.random.default_rng(SEED)
    wipe_passes(m,rng)
    crescents(m,rng)
    broken_edge(m)
    tool_hairs(m,rng)
    rubbed_spots(m,rng)
    dragged_grit(m,rng)
    tool_flecks(m,rng)
    microgrooves(m)
    pad_edges(m)
    contact(m)
    previous_service(m)
    compound(m)
    # The hardware and its own wear are a separate pass. Fade the local
    # treatment out before the keep-clear radius and before the map ends.
    r = np.hypot(m.x[None,:],m.y[:,None])
    f = smooth((r-base.COVER_CLEAR)/.007)*smooth((.307-r)/.046)
    f *= smooth((m.size[0]/2.-np.abs(m.x[None,:]))/.012)
    f *= smooth((m.size[1]/2.-np.abs(m.y[:,None]-APRON_DY))/.012)
    for k in range(3):
        offset = NEUTRAL if k<2 else 0.
        layer = m.data[:,:,k]
        layer -= offset
        layer *= f
        layer += offset
    # A constant bias cancels in Bump, whose height is differentiated.
    m.data[:,:,2] *= 1.-RELIEF
    m.data[:,:,2] += RELIEF
    return m


def joints(m):
    # Only one very fine change of lacquer across a flush join in addition
    # to the two long strakes carrying paired flush heads.
    x,y = m.x[None,:]+m.xy[0], m.y[:,None]+m.xy[1]
    u = smooth((x-35.2)/.7)*smooth((44.60-x)/.41)
    v = smooth((y-2.24)/.2)*smooth((base.ROOT_END-y)/.39)
    for station in TRANSVERSE:
        f = np.exp(-np.abs((x-station)/.011))*u*v
        lay(m.data,f,.092,.077)
    for station in JOINTS:
        f = np.exp(-np.abs((y-station)/.010))*u*v
        lay(m.data,f,.064,.036)
    panel = smooth((x-TRANSVERSE[1])/.007)*smooth((TRANSVERSE[2]-x)/.007)
    panel = panel*smooth((y-JOINTS[1])/.007)*smooth((JOINTS[2]-y)/.007)
    lay(m.data,panel,.011,-.023,1.)


def joint_dirt(m,rng):
    for x,y,length,width in TRAILS:
        p,dx,dy = m.patch(x-m.xy[0]+length*.5,y-m.xy[1],length*.51,width*1.5)
        t = dx/length+.5
        q = (dy-.009*t)/width
        f = smooth(1.-t-q*q)*smooth(t*120.)
        lay(p,f*(.66+.28*fibres(rng,q,.14)+.2*fibres(rng,t,.3)),.177,.113)
    # Narrow runs within the wider traces. The wind combs these aft from
    # small patches of old compound. Their clean edges break up first.
    wind = np.random.default_rng(SEED+27)
    for x,y,length,width in TRAILS:
        p,dx,dy = m.patch(x-m.xy[0]+length*.5,y-m.xy[1],length*.54,width*2.6)
        t = dx/length+.5
        for _ in range(4):
            offset = wind.uniform(-.78,.9)*width
            radius = wind.uniform(.004,.016)
            q = (dy-offset-t*.009-.0012*np.sin(t*5.+x))/radius
            f = smooth(1.-q*q-t/wind.uniform(.22,1.12))*smooth(t*94.)
            f *= .67+.15*fibres(wind,t,.08)+.23*fibres(wind,q,.3)
            lay(p,f,.147,.114)
        t = t*length
        lay(p,smooth(1.-(t/.043)**2-(dy/(1.21*width))**2),.116,.12)
    # Aft tails picked up from three particular packing rings.
    for j,y,phi,run in ((19,5.07,-.35,.31),(20,6.76,.5,.123),(21,6.76,.79,.43)):
        r = base.COVER_RADIUS if j%3==0 else .110
        x = 20.30+j*.975+r*math.cos(phi)
        y += r*math.sin(phi)
        p,t,q = m.stroke(x-m.xy[0]+run*.45,y-m.xy[1]+.004,1.8,run*.5,.024)
        q -= .25*t*t
        f = smooth((1.-t-t*.1-q*q)*.63)*smooth((t+.94)*23.)
        lay(p,f*(.78+.26*fibres(wind,q,.16)+.1*fibres(wind,t,.11)),.162,.134)


def access_points(m,rng):
    for (j,y),(age,haze) in zip(RINGS+OUTER,CLOSURES+OUTER_AGE):
        x = 20.30+j*.975
        r = base.COVER_RADIUS if not j%3 else .110
        p,dx,dy = m.patch(x-m.xy[0],y-m.xy[1],r+.085,r+.085)
        d = np.hypot(dx,dy)
        a = np.arctan2(dy,dx)
        width = .049+.026*np.cos(a-j)+.014*np.sin(3.*a+y)
        f = smooth(1.-np.abs(d-r)/width)
        f *= .58+.22*np.sin(a*3.+j)+.28*np.cos(a+j*2.)
        lay(p,f,.196,.112)
        lay(p,smooth((r-d)/.008),age,haze)
    for j,y in BUFFS:
        p,t,q = m.stroke(19.31+.16*j-m.xy[0],y-m.xy[1],rng.uniform(-21,40),.046,.017)
        lay(p,smooth(1.-t*t-q*q),-.112,-.071)


def handling(m):
    """Where a rag rocked across or caught in a seal, the remnant
    compound spreads in short overlapping bands. Keep most arcs clean.
    """
    rng = np.random.default_rng(SEED+26)
    for j,y in RINGS+OUTER:
        r = base.COVER_RADIUS if j%3==0 else .110
        x = 20.30+j*.975
        p,dx,dy = m.patch(x-m.xy[0],y-m.xy[1],r+.096,r+.096)
        d = np.hypot(dx,dy)
        a = np.arctan2(dy,dx)
        for i in range(rng.integers(1,4)):
            phi = rng.uniform(0,math.tau)
            span = rng.uniform(.23,1.18)
            t = np.arctan2(np.sin(a-phi),np.cos(a-phi))/span
            offset = rng.uniform(-.008,.019)
            width = rng.uniform(.014,.035)
            q = (d-r-offset-.009*np.sin(2.*t+phi)-t*t*.007)/width
            rag = smooth((1.-t*t-q*q)*1.3)
            rag *= .72+.23*fibres(rng,t,.097)+.41*fibres(rng,q,.165)
            loss = rng.uniform(.072,.232) if not i else rng.uniform(-.123,.159)
            lay(p,rag,loss,.67*loss)
            lay(p,smooth(1.-t*t-((q+.75)*2.8)**2),-.073,-.092)
        # Turn marks in the paint next to the pin key.
        if j%3:
            fillet = smooth(1.-((d-PIN_RADIUS)/.007)**2)
            lay(p,fillet*smooth(np.sin(2.*a+j)),.12,.098)
    # The larger passes are outside the service reach in S3.
    for x,y,angle,l,w,bend in ((38.746,5.156,25.,.211,.067,.25),
                               (39.658,5.018,-31.,.146,.048,.28),
                               (40.74,6.618,161.,.261,.058,-.42),
                               (42.593,5.144,47.,.157,.049,-.25)):
        p,t,q = m.stroke(x-m.xy[0],y-m.xy[1],angle,l,w,bend)
        trace = smooth(1.-t*t-q*q)*(.69+.28*fibres(rng,q,.115))
        lay(p,trace,-.11,-.06)


def seal_residue(m):
    rng = np.random.default_rng(SEED+6)
    for (j,y),(angle,span,dr,width) in zip(RINGS,RESIDUE):
        x = 20.30+j*.975
        r = base.COVER_RADIUS if j%3==0 else .110
        p,dx,dy = m.patch(x-m.xy[0],y-m.xy[1],r+.087,r+.087)
        a = np.arctan2(dy,dx)-angle
        t = np.arctan2(np.sin(a),np.cos(a))/span
        q = (np.hypot(dx,dy)-r-dr)/width + .36*np.sin(4.*t)+.10*np.cos(13.*t)
        f = smooth(1.-t*t-q*q)
        lay(p,f*(.78+.42*fibres(rng,q,.27)+.49*fibres(rng,t,.137)),.215,.089)
        lay(p,smooth(1.-t*t-(q-.93)**2),-.074,-.065)
        if j%3==0:
            for k in WIPED_HEADS:
                a = math.tau*k/SEAT_HEADS
                ox,oy = base.COVER_BOLT_R*math.cos(a),base.COVER_BOLT_R*math.sin(a)
                p,t,q = m.stroke(x+ox-m.xy[0],y+oy-m.xy[1],rng.uniform(-20,20),.036,.012)
                lay(p,smooth(1.-t*t-q*q)*(.9+.55*fibres(rng,q,.26)),.196,.163)


def sockets(j,y,angle):
    phi = math.radians(angle)
    for a in (phi,phi+math.pi):
        yield (20.30+j*.975+PIN_RADIUS*math.cos(a),
               y+PIN_RADIUS*math.sin(a),a)


def pin_centres():
    for j,angle in PIN_ANGLES.items():
        yield from sockets(j,base.COVER_XY[1],angle)
    for (j,y),angle in OUTER_PIN.items():
        yield from sockets(j,y,angle)


def socket_wear(m):
    rng = np.random.default_rng(SEED+11)
    for x,y,a in pin_centres():
        p,t,q = m.stroke(x-m.xy[0],y-m.xy[1],math.degrees(a)+90,.027,.012,PIN_RADIUS)
        lay(p,smooth(1.-t*t-q*q)*(.91+.42*fibres(rng,q,.33)),
            rng.uniform(.079,.227),.07)


def walkway(m,rng):
    x0,x1,y0 = WALK
    p,dx,dy = m.patch((x0+x1)*.5-m.xy[0],y0-m.xy[1]-.15,(x1-x0)*.5,.417)
    f = smooth(((x1-x0)/2.-np.abs(dx))/.18)*smooth((.405+dy)/.18)
    f *= smooth((.15-dy)/.029)
    lay(p,f*(.85+.15*fibres(rng,dx,.147)),.051,.084)
    for j,u,_ in DASH_RUBS:
        x = x0+(x1-x0)*(j+u)/DASH_COUNT
        p,t,q = m.stroke(x-m.xy[0],y0-m.xy[1],rng.uniform(62,115),.048,.018)
        lay(p,smooth(1.-t*t-q*q),.12,.17)
    # The pressure fades off to either side of the walk. Be a little
    # uneven along this joint, the reach ends ahead of the spanwise seam.
    rng = np.random.default_rng(SEED+28)
    for x,l,az in ((38.377,.145,27.),(38.585,.103,33.),(39.285,.178,-9.)):
        p,t,q = m.stroke(x-m.xy[0],y0-m.xy[1]+.008,az,l,.079,.5)
        w = smooth(1.-t*t-q*q)*(.85+.28*fibres(rng,q,.18))
        lay(p,w,.11,.062)
        lay(p,smooth(1.-t*t-((q-.69)*3.8)**2),-.068,-.072)


def field():
    m = Patina('Panels',40.,4.7,9.5,5.,FIELD_MM)
    rng = np.random.default_rng(SEED+1)
    joints(m)
    joint_dirt(m,rng)
    access_points(m,rng)
    seal_residue(m)
    socket_wear(m)
    handling(m)
    walkway(m,rng)
    return m


class Finish(shared._Graph):
    """Extend the dedicated lacquer, retaining the shared Principled values."""
    def __init__(self,mat):
        self.mat,self.tree,self.heights = mat,mat.node_tree,{}
        self.bsdf = self.tree.nodes.get('Principled BSDF')

    def arrange(self):
        # Leave the inherited shader and the new paths editable, with every
        # link going left to right. Downstream sockets set the vertical order.
        nodes = list(self.tree.nodes)
        levels = {}
        def visit(n,level):
            if levels.get(n,-1)>=level:
                return
            levels[n] = level
            for socket in n.inputs:
                for link in socket.links:
                    visit(link.from_node,level+1)
        visit(next(n for n in nodes if n.type=='OUTPUT_MATERIAL'),0)
        heights = {'TEX_IMAGE':370,'TEX_NOISE':490,'TEX_COORD':365,
                   'BSDF_PRINCIPLED':620,'MAP_RANGE':370,'VECT_MATH':350}
        for level in range(max(levels.values())+1):
            at_level = [n for n,rank in levels.items() if rank==level]
            y = sum(heights.get(n.type,260) for n in at_level)*.5
            for n in at_level:
                n.location = (350-level*280,y)
                y -= heights.get(n.type,260)

    def map(self, coord, m, interpolation='Linear'):
        image = m.pack()
        centre = self.vec('SUBTRACT',coord,(*m.xy,0.),-12)
        scale = self.vec('MULTIPLY',centre,(1./m.size[0],1./m.size[1],0.),-11)
        uv = self.vec('ADD',scale,(.5,.5,0.),-10)
        n = self.node('TexImage',-9,m.name)
        n.image,n.extension = image,'EXTEND'
        n.interpolation = interpolation
        return self.bind(n,[(0,uv)])

    def noise(self, coord, scale, detail, col, name):
        return self.bind(self.node('TexNoise',col,name),[(0,coord),('Scale',scale),('Detail',detail)])

    def remap(self,x,a,b,lo,hi,col,name):
        n = self.node('MapRange',col,name)
        return self.bind(n,[(0,x),(1,a),(2,b),(3,lo),(4,hi)])

    def madd(self,x,y,z,col):
        n = self.node('Math',col)
        n.operation = 'MULTIPLY_ADD'
        return self.bind(n,[(0,x),(1,y),(2,z)])

    def photo(self, uv, asset, mapname, label, col):
        im = bpy.data.images.load(assets.path(asset,mapname),check_existing=False)
        im.name = 'SKIN_'+label
        im.colorspace_settings.name = 'Non-Color'
        n = self.node('TexImage',col,label)
        n.image = im
        return self.bind(n,[(0,uv)])

    def surface(self,xy):
        # Unbroken vertical streaks on the source become traces running aft.
        # Preserve the native texture around the sharp part of S3. In the
        # broad fields, vary the length and offset of the traces over a metre.
        delta = self.vec('SUBTRACT',xy,base.COVER,-13)
        distance = self.vec('LENGTH',delta,None,-12)
        field = self.remap(distance,.40,1.15,0.,1.,-11,'Distance from service')
        cloud = self.noise(xy,.74,1.5,-13,'Flow across panels')
        dev = self.vec('SUBTRACT',cloud.node.outputs[1],(.5,.5,.5),-12)
        bend = self.vec('MULTIPLY',dev,(.83,.29,0.),-11)
        uv = self.vec('ADD',xy,self.vec('SCALE',bend,field,-10),-9)
        parts = self.node('SeparateXYZ',-8)
        self.bind(parts,[(0,uv)])
        st = self.bind(self.node('CombineXYZ',-7),[(0,parts.outputs[1]),(1,parts.outputs[0])])
        tone = self.photo(self.vec('MULTIPLY',st,(1.74,.88,0.),-6),
                          IMPERFECTION,'opacity','Airflow',-5)
        speck = self.photo(self.vec('MULTIPLY',uv,(1.232,1.232,0.),-7),
                           'acg_metal063','rough','Stipple',-6)
        # Hairlines already in the lacquer before the last polish. Use
        # the fine, dark tail only. Long clean areas stay between them.
        old = self.photo(self.vec('MULTIPLY',st,(1.76,1.54,0.),-6),
                         'acg_metal035','rough','Fine wear',-5)
        fine = self.remap(old,.161,.232,1.,0.,-4,'Old hairlines')
        fine.node.interpolation_type = 'SMOOTHERSTEP'
        stain = self.remap(tone,.052,.49,-.032,.208,-4,'Residual film')
        grain = self.remap(speck,.012,.485,-.062,.255,-4,'Finish variation')
        mottling = self.remap(cloud,.2,.8,-.082,.116,-4,'Soft changes in paint')
        # The serviced area has been wiped more recently. Keep a continuous
        # grain under COVER, without another circle on the paint.
        film_amount = self.madd(field,.60-CLEAN_FIELD,CLEAN_FIELD,-4)
        grain_amount = self.madd(field,.85-CLEAN_FIELD,CLEAN_FIELD,-5)
        mixed = self.madd(stain,film_amount,self.math('MULTIPLY',grain,grain_amount,-4),-3)
        return self.madd(mottling,field,mixed,-2),fine

    def polish(self,xy,macro,tint):
        # Fine hazing in the rubbed varnish scatters sky blue most strongly
        # at a shallow view angle. Clearer paths follow the rag. Keep the
        # smooth wing normal here so that isolated cuts do not turn into dots.
        radius = self.vec('LENGTH',self.vec('SUBTRACT',xy,base.COVER,-12),None,-11)
        reach = self.remap(radius,*POLISH_RADIUS,1.,0.,-10,'Reach of cloth')
        reach.node.interpolation_type = 'SMOOTHERSTEP'
        split = self.node('SeparateXYZ',-7)
        self.bind(split,[(0,macro)])
        haze = self.remap(split.outputs[1],NEUTRAL-.045,NEUTRAL+.160,1.,.18,-6,'Wax retained')
        incident = self.node('Fresnel',-7,'Glancing reflection')
        incident.inputs['IOR'].default_value = 1.49
        glancing = self.remap(incident.outputs[0],.056,.137,0.,1.,-6,'Blue at grazing angles')
        glancing.node.interpolation_type = 'SMOOTHSTEP'
        weight = self.math('MULTIPLY',glancing,haze,-5)
        film = self.bind(self.node('MixRGB',-4,'Polished clearcoat'),
                         [(0,weight),(1,AGED_TINT),(2,POLISH_TINT)])
        return self.bind(self.node('MixRGB',0,'Falloff across service panel'),
                         [(0,reach),(1,tint),(2,film)])

    def make(self):
        p = self.bsdf.inputs
        original = p['Roughness'].links[0].from_socket
        xy = self.node('TexCoord',-14,'Wing metres').outputs['Object']
        # Sub-pixel scratches are smoother in motion with a cubic filter.
        macro = self.map(xy,apron(),'Cubic')
        mid = self.map(xy,field())
        both = self.vec('ADD',macro,mid,-8)
        treatment = self.vec('SUBTRACT',both,(2*NEUTRAL,2*NEUTRAL,0.),-7)
        split = self.node('SeparateXYZ',-6,'Soil, rub, cut')
        self.bind(split,[(0,treatment)])
        dirt,abrasion,_ = split.outputs
        a = self.node('SeparateXYZ',-7,'Close scratches')
        self.bind(a,[(0,macro)])
        scar = a.outputs[2]
        a = self.node('SeparateXYZ',-7,'Cool replacement')
        self.bind(a,[(0,mid)])
        repair = a.outputs[2]
        site = self.math('SUBTRACT',a.outputs[0],NEUTRAL,-6)
        s = self.node('SeparateXYZ',-12)
        self.bind(s,[(0,xy)])
        y = s.outputs[1]
        fade = self.remap(y,base.ROOT_END-.57,base.ROOT_END-.055,1.,0.,-10,'Feather to outboard')
        depth = self.remap(y,base.ROOT_END-1.52,base.ROOT_END-.13,1.,0.,-10,'Inboard coating')
        depth.node.interpolation_type = 'SMOOTHERSTEP'
        tint = self.bind(self.node('MixRGB',-1,'Varnish age'),
                         [(0,depth),(1,(1.,1.,1.,1.)),(2,COAT_TINT)])
        tint = self.polish(xy,macro,tint)
        # At the common mount Fresnel masks variations underneath the
        # clearcoat. The rings that have been worked most have lost some
        # of that film too. Keep the macro varnish and outboard end intact.
        residue = self.math('MULTIPLY',site,fade,-4)
        tint = self.vec('SCALE',tint,self.madd(residue,-.57,1.,-3),-2)
        layer,fine = self.surface(xy)
        layer = self.madd(fine,.119,layer,-2)
        loss = self.math('MAXIMUM',self.math('ADD',dirt,layer,-4),-.069,-3)
        scuff = self.madd(layer,.62,abrasion,-4)
        level = self.math('MULTIPLY',loss,fade,-3)
        wear = self.math('MULTIPLY',scuff,fade,-3)
        col = self.vec('SCALE',tuple(p['Base Color'].default_value[:3]),self.math('SUBTRACT',1.,level,-2),-1)
        col = self.vec('ADD',col,self.vec('SCALE',(-.046,-.011,.026),repair,-2),0)
        rough = self.math('MAXIMUM',self.math('ADD',original,wear,-1),.153,0)
        coat = self.math('MAXIMUM',self.madd(wear,.59,p['Coat Roughness'].default_value,-2),.024,-1)
        weight = self.madd(depth,COAT_GAIN,p['Coat Weight'].default_value,-1)
        weight = self.madd(residue,-.53,weight,0)
        peel = self.noise(xy,PEEL_SCALE,1.7,-5,'Spray stipple')
        height = self.madd(peel,.125,self.math('MULTIPLY',scar,-1./(1.-RELIEF),-4),-3)
        # Very low draw in the underlying sheet changes the *reflected*
        # band. Long axis aft, continuous even under the inspection lid.
        sheet = self.noise(self.vec('MULTIPLY',xy,(7.8,16.8,4.),-6),1.,1.,-5,'Roll in sheet')
        height = self.madd(sheet,3.85,height,-2)
        height = self.madd(fine,-.083,height,-2)
        amp = self.math('MULTIPLY',fade,RELIEF_M,-3)
        n = self.node('Bump',-1,'Lacquer flow')
        normal = self.bind(n,[('Strength',1.),('Distance',amp),('Height',height)])
        col.node.label = 'Panel colour'
        wear.node.label = 'Clearcoat wear'
        rough.node.label = 'Enamel roughness'
        coat.node.label = 'Varnish roughness'
        weight.node.label = 'Varnish thickness'
        self.bind(self.bsdf,[('Base Color',col),('Roughness',rough),
                             ('Coat Tint',tint),('Coat Weight',weight),('Coat Roughness',coat),
                             ('Normal',normal),('Coat Normal',normal)])
        self.arrange()


# The inherited flat pieces are at z +0.90 / 1.20 / 1.45 mm. Form the
# very small returns up to them from the lacquer on either side. At these
# stations the main shell is within 0.10 mm of Z, so bury the last station.
class Pressings:
    def __init__(self):
        self.vert, self.faces, self.ids = [],[],[]

    def strip(self, a,b, material, flip=False):
        for j in range(len(a)-1):
            face = (a[j],b[j],b[j+1],a[j+1])
            self.faces.append(face[::-1] if flip else face)
            self.ids.append(material)

    def row(self, pts):
        i = len(self.vert)
        self.vert.extend(pts)
        return list(range(i,len(self.vert)))

    def lip(self, x,y,r, profile,n, phase, roll=1.):
        last = None
        for dr,h,slot in profile:
            row = []
            for i in range(n):
                a = math.tau*i/n
                dx = (r+.001*dr)*math.cos(a)
                dy = (r+.001*dr)*math.sin(a)
                dh = .001*h*roll*(1.+.048*math.cos(a+phase)+.026*math.sin(5*a+phase))
                row.append((x+dx,y+dy,base.Z(x+dx,y+dy)+dh))
            curr = self.row(row)
            curr.append(curr[0])
            if last:
                self.strip(last,curr,slot)
            last = curr

    def mesh(self, name,col,mats):
        name = 'SKIN_'+name
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vert,[],self.faces)
        for mat in mats:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index',self.ids)
        mesh.polygons.foreach_set('use_smooth',[True]*len(self.faces))
        mesh.update()
        ob = bpy.data.objects.new(name,mesh)
        col.objects.link(ob)
        ob.parent = base.jet()
        return ob


def finishes():
    # Shared paint continues up to the narrow polished breaks. Private copies
    # of finish colours for the stone-dulled alloy and burnished shoulders.
    lacquer = base.skin_material('SKIN')
    mats = [lacquer]
    for title,mean in [('Flange',.345),('Buffed',.162)]:
        mat = shared.finish('alloy','SKIN_'+title)
        p = mat.node_tree.nodes.get('Principled BSDF')
        remap = p.inputs['Roughness'].links[0].from_node
        remap.inputs['To Min'].default_value = mean-.102
        remap.inputs['To Max'].default_value = mean+.102
        remap.inputs[0].links[0].from_node.inputs['Scale'].default_value = 93.
        mats.append(mat)
    rub = shared.finish('ink','SKIN_Chafe')
    p = rub.node_tree.nodes.get('Principled BSDF').inputs
    p['Base Color'].default_value = shared._linear('#D0CEC1')
    p['Roughness'].default_value = .33
    p['Coat Weight'].default_value = .18
    mats.append(rub)
    return mats


def picked_edges(col,mats):
    """Very short ridges of displaced finish at the four tool nicks.

    The bases of the curls are in the actual triangles. Analytic Z is
    accurate for the pressed seats but its error exceeds this paint film.
    Width, length and relief are in mm until the ray cast.
    """
    from mathutils.bvhtree import BVHTree
    wing = bpy.data.objects[base.JET+'.Starboard.Ogive']
    surface = BVHTree.FromObject(wing,bpy.context.evaluated_depsgraph_get())
    b = Pressings()
    rng = np.random.default_rng(SEED+25)
    substrate = shared.finish('alloy','SKIN_Keyed')
    p = substrate.node_tree.nodes.get('Principled BSDF').inputs
    p['Base Color'].default_value = shared._linear('#827762')
    p['Metallic'].default_value = .29
    # Form the steeper wall where the cutting edge first caught. The low
    # upturned enamel on the other side breaks off halfway along the cut.
    for i,(x,y,az,h,w) in enumerate(NICKS):
        x += base.COVER[0]
        y += base.COVER[1]
        a = math.radians(az)
        c,s = math.cos(a),math.sin(a)
        for sign in (-1,1):
            last = None
            shift = rng.uniform(-.53,.25)
            pressure = rng.uniform(.77,1.3)
            profile = ((-.38,-.026,1),(-.22,.061,1),(-.07,.119,2),(.14,.106,3),
                       (.38,.072,0),(.67,.027,0),(.94,-.024,0))
            for j in range(23):
                u = j/11.-1.
                along = h*(u*(.95 if sign>0 else .56)+shift*.58)
                height = pressure*(1.-u*u)*rng.uniform(.72,1.18)
                if sign<0:
                    height *= .62
                shoulder = w*(.61-.25*u*u+rng.normal(0.,.10))
                pts = []
                for v,z,_ in profile:
                    across = sign*(shoulder+w*v*rng.uniform(.94,1.07))
                    px,py = x+c*along-s*across,y+s*along+c*across
                    hit = surface.ray_cast((px,py,0.),(0.,0.,-1.))[0]
                    dz = z*height-.027*u**4
                    pts.append((px,py,hit.z+dz*.001))
                row = b.row(pts)
                if last:
                    b.strip(last,row,0,sign<0)
                    for k,(_,_,slot) in enumerate(profile[1:]):
                        b.ids[-6+k] = 1 if slot==2 and i%2 else slot
                last = row
    b.mesh('LiftedEdges',col,[mats[0],substrate,mats[1],mats[2]])


def seats(col,mats):
    # Keep the pre-existing dark seal clearly visible between the two rolls.
    # Two brighter, worked inner folds reflect a little of the blue band.
    # Sections list radius relative to the seat and height (mm), then
    # material for the interval just traversed. The last edge is under paint.
    rng = np.random.default_rng(SEED+2)
    b = Pressings()
    for index,(j,y) in enumerate(RINGS+OUTER):
        x = 20.30+j*.975
        r = base.COVER_RADIUS if not j%3 else .110
        near = index < len(RINGS)
        polished = j in BURNISHED if near else (j,y) in ((24,5.07),(20,6.76))
        metal = 2 if polished else 1
        section = (
            (-13.8,-.14,0),(-11.,.058,0),(-8.8,.16,0),(-7.68,.355,0),
            (-6.81,.67,0),(-6.32,1.01,0),(-6.03,1.11,1),(-5.69,1.13,metal),
            (-5.33,1.034,metal),(-5.02,.72,1),(-4.72,.48,1),(-3.8,.33,1),
            (-1.27,.33,1),(-.58,.63,1),(.01,.775,1),(.40,.75,1),(.78,.64,0),
            (1.74,.32,0),(3.84,.097,0),(6.76,-.14,0))
        if polished:
            section = (
                (-16.,-.14,0),(-12.,.062,0),(-10.50,.241,0),(-9.47,.59,0),
                (-8.56,1.24,0),(-8.16,1.54,1),(-7.94,1.616,metal),(-7.72,1.645,metal),
                (-7.43,1.632,metal),(-7.16,1.581,metal),(-6.68,1.451,metal),
                (-6.18,1.313,metal),(-5.61,1.155,metal),(-5.12,1.019,metal),
                (-4.64,.702,1),(-4.35,.37,1),(-3.9,.22,1))+section[12:]
        # Compression and finish vary independently from one replacement
        # to another. Leave some original paint intact on the inner lip.
        phase = rng.uniform(0,math.tau)
        first = len(b.ids)
        n = RING_SEGMENTS if near else 104
        roll = rng.uniform(.92,1.02) if near else rng.uniform(.69,1.)
        b.lip(x,y,r,section,n,phase,roll)
        for ring in range(1,len(section)):
            dr,h,slot = section[ring]
            if slot==0 or dr > -4.:
                continue
            for k in range(n):
                a = k*math.tau/n
                pressure = math.cos(a+phase)+.32*math.cos(5*a-phase)+.13*math.sin(11*a+dr)
                if pressure > .69:
                    b.ids[first+(ring-1)*n+k] = 0 if pressure > 1.05 else 1
        if j%3==0:
            for k in range(SEAT_HEADS):
                a = math.tau*k/SEAT_HEADS
                cx = x+base.COVER_BOLT_R*math.cos(a)
                cy = y+base.COVER_BOLT_R*math.sin(a)
                steps = HEAD_SEGMENTS if near else 16
                if (k+index-2)%8 in WORN_HEADS:
                    b.lip(cx,cy,.007,SHOULDER,steps,a+j)
                else:
                    b.lip(cx,cy,.007,HEAD_PROFILE,steps,a+j,1.30)
            # Key returns, open in the centre for the existing slotted
            # plug. The second band carries a little tool burnish.
            key = ((-1.5,.29,0),(-.31,.66,1),(.13,.91,1),(.68,1.14,metal),
                   (1.1,1.16,metal),(1.9,.94,1),(2.7,.63,1),(4.2,.31,0),(7.6,-.20,0))
            b.lip(x,y,.015,key,56,phase,roll)
    b.mesh('InspectionReturns',col,mats[:3])


def pin_seats(col,mats):
    # Preserve the original underlying enamel. The floor sits inside
    # a shallow rolled metal socket, under a millimetre proud of the skin.
    b = Pressings()
    for x,y,a in pin_centres():
        first = len(b.vert)
        b.lip(x,y,.0044,PIN_PROFILE,HEAD_SEGMENTS,a)
        b.faces.append(tuple(range(first,first+HEAD_SEGMENTS)))
        b.ids.append(3)
    recess = shared.finish('dark','SKIN_Pin')
    b.mesh('PinSeats',col,mats[:3]+[recess])


def countersinks(col,mats):
    rng = np.random.default_rng(SEED+3)
    b = Pressings()
    for y,lo,hi in HEAD_RUNS:
        for j in range(lo,hi+1):
            x = 19.31+.16*j
            for yc in (y-.03,y+.03):
                rubbed = any(j==i and abs(yc-pos)<.001 for i,pos in BUFFS)
                profile = POLISHED if rubbed else HEAD_PROFILE
                if not rubbed and rng.uniform()<.42:
                    slot = int(rng.choice((0,1,2)))
                    profile = tuple((d,z,slot if -.2<d<1. else f) for d,z,f in profile)
                b.lip(x,yc,.006,profile,HEAD_SEGMENTS,rng.uniform(0,math.tau),
                      rng.uniform(.87,1.075))
    b.mesh('Countersinks',col,mats[:3])


def _satin():
    """Old touch-up along a line. The gloss comes back in patches."""
    mat = shared.finish('white','SKIN_Satin')
    surface = Finish(mat)
    p = surface.bsdf.inputs
    p['Base Color'].default_value = shared._linear('#B8B9B7')
    p['Coat Weight'].default_value = .29
    pos = surface.node('TexCoord',-5,'Sheet').outputs['Object']
    worn = surface.noise(pos,4.6,2.3,-4,'Touch up')
    gloss = surface.remap(worn,.29,.68,.142,.302,-2,'Spread')
    gloss.node.interpolation_type = 'SMOOTHERSTEP'
    surface.tree.links.new(gloss,p['Coat Roughness'])
    surface.arrange()
    return mat


def cross_seams(col,mats,satin):
    """The lacquer rolls down on both sides of the 4.2 mm shared line.
    Loose sealant is kept on the leading bank of the joint. Run the
    return back under the paint at the walk and before the outer panel.
    """
    b = Pressings()
    ys = np.linspace(4.01,base.ROOT_END-.083,194)
    for x in TRANSVERSE[1:]:
        for sign in (-1.,1.):
            last = None
            for dx,z,slot in ((1.5,.28,0),(2.,.77,1),(2.25,.858,1),
                              (2.84,.884,2),(3.87,.657,2),(5.13,.319,2),
                              (7.38,.108,2),(9.4,.025,2),(11.,-.19,2)):
                px = x+sign*dx*.001
                row = []
                for y in ys:
                    s = min(1.,(y-ys[0])/.115,(ys[-1]-y)/.215)
                    j = .82+.11*math.sin(17.*y+x)+.056*math.cos(83.*y-sign*x)
                    h = z*(j+.08*sign-.116*math.cos(6.*y+x))
                    h *= 1.-.28*math.exp(-((y-5.83)/.105)**2)
                    row.append((px,y,base.Z(px,y)+.001*((h+.19)*s-.19)))
                curr = b.row(row)
                if last:
                    b.strip(last,curr,slot,sign<0.)
                last = curr
    b.mesh('LacquerReturns',col,mats[:2]+[satin])


def edge(col,mats,satin):
    # A rolled shoulder against the two long faces of the walk joint.
    b = Pressings()
    xs = np.linspace(WALK[0]-.4,44.4,JOINT_SEGMENTS+1)
    for side in (-1.,1.):
        last = None
        for dy,h,slot in ((.00195,.47,0),(.00291,.868,1),(.00329,.916,1),
                           (.00368,.81,1),(.0043,.679,2),(.0055,.487,2),
                           (.0065,.335,2),(.0074,.20,0),(.0093,.024,0),(.0109,-.15,0)):
            y = WALK[2]+dy*side
            pts = []
            for x in xs:
                k = min(1., (x-xs[0])*4., (xs[-1]-x)*4.)
                # On the edges of the most used section the shoulder has
                # been flattened. The inner lip remains below finish.py's
                # fitted walk paint. Only the outer slope changes.
                load = .128*math.exp(-((x-39.07)/.136)**2)-.294*math.exp(-((x-38.42)/.198)**2)
                load += .101*math.sin(13.*x)+.067*math.cos(22.*x+side)+.038*math.sin(51.*x)
                # Lacquer flattened where boots turned on the walk edge.
                # Break up the smooth finish over a few centimetres at a time.
                grit = .13*math.cos(71*x+side)+.087*math.sin(122*x)
                gouge = .68*math.exp(-((x-38.733)/.018)**2)+.36*math.exp(-((x-38.53)/.061)**2)
                scale = 1.+(load+grit-gouge)*math.exp(-((dy-.0058)/.0016)**2)
                scale = max(.26, min(scale,1.28))
                dh = .001*h*scale*k-.00014*(1.-k)
                pts.append((x,y,base.Z(x,y)+dh))
            row = b.row(pts)
            if last:
                start = len(b.ids)
                b.strip(last,row,slot,side>0)
                # The smoother facet remains only where boots have
                # polished it. The other lengths scatter instead.
                if h>0.:
                    for i,x in enumerate(xs[:-1]):
                        contact = (.69*math.sin(9.8*x+side)+.44*math.sin(31.*x)
                                   +.22*math.cos(47.*x-side))
                        patched = math.cos(95.6*x+side)+.65*math.sin(72.34*x)>.94
                        if contact<.12 or abs(x-38.734)<.028 or patched:
                            b.ids[start+i] = 3
            last = row
    # A 2.82 mm rubbed facet in the enamel. The shot's bank carries
    # the reflected sky along it, most clearly between the aft dashes.
    polished = shared.finish('white','SKIN_Walk')
    surface = Finish(polished)
    p = surface.bsdf.inputs
    pos = surface.node('TexCoord',-5,'Along walk').outputs['Object']
    rub = surface.noise(pos,13.6,2.4,-4,'Dulling of lip')
    gloss = surface.remap(rub,.32,.57,WALK_GLOSS,.361,-2,'Polished fold')
    gloss.node.interpolation_type = 'SMOOTHERSTEP'
    surface.tree.links.new(gloss,p['Coat Roughness'])
    p['Coat Weight'].default_value = .72
    surface.arrange()
    b.mesh('WalkEdge',col,[mats[0],mats[1],polished,satin])


def chafes(col,mats):
    # Thin rubbed-through flecks conform to two dashes. The contact datum
    # here is the top of the actual ink polygons, including their chord error.
    from mathutils.bvhtree import BVHTree
    ink = bpy.data.objects[base.JET+'.Starboard.Skin.ink']
    on_ink = BVHTree.FromObject(ink,bpy.context.evaluated_depsgraph_get())
    b = Pressings()
    rng = np.random.default_rng(SEED+4)
    x0,x1,y = WALK
    for i,(j,offset,count) in enumerate(DASH_RUBS):
        x = x0+(x1-x0)*(j+offset)/DASH_COUNT
        for k in range(count):
            dx,dy = rng.uniform(-.011,.011),rng.uniform(-.003,.003)+(i-.5)*.0025
            r = rng.uniform(.0033,.0077)*(1. if i==0 else .81)
            length = rng.uniform(.005,.011)
            last = None
            for u in np.linspace(-1.,1.,RUB_STEPS):
                pts = []
                w = r*rng.uniform(.81,1.1)
                for v in (-1.,-.64,-.1,.62,1.):
                    px = x+dx+v*w+u*length*(.44-.71*i)
                    py = y+dy+u*length
                    z = on_ink.ray_cast((px,py,0),(0,0,-1))[0].z
                    height = .000128*(.82-u*u-v*v)
                    pts.append((px,py,z+height))
                row = b.row(pts)
                if last:
                    b.strip(last,row,0,True)
                last = row
    b.mesh('DryScuffs',col,mats[3:])


def build():
    col = base.collection('SKIN')
    mats = finishes()
    Finish(mats[0]).make()
    picked_edges(col,mats)
    seats(col,mats)
    pin_seats(col,mats)
    countersinks(col,mats)
    satin = _satin()
    cross_seams(col,mats,satin)
    edge(col,mats,satin)
    chafes(col,mats)
