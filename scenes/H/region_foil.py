"""H01  •  starboard wing in the shadow.

Only top-facing polygons have private finishes.  The sky in the lacquer is
the actual Hair.Horizon, so changing the sky, camera or focus still works.
All coordinates are metres in the aircraft. No lamps, handlers, or drivers.

CLEAN_COAT and ENAMEL_GAIN set the two opening levels. LOAD and TWIST
control the sweep through H57. All the dressed metal, ink and lacquer
share one keyed action, attached only to the top of the starboard wing.
The tiny return radii and screw profiles in Machining are in millimetres.
"""
import math
from math import sin, cos, tau
import bpy
import numpy as np
import base

SIDE = base.JET + '.Starboard.'
START_X, START_Y = 31., 1.45
RAG = 'acg_surfaceimperfections003'   # CC0 opacity only. None gives a flat rag.
SEED = 376061
SEED_FORM, SEED_SCREW = SEED+1, SEED+19
SEED_CLAMP, SEED_SEAM = SEED+33, SEED+117

# Local finish at the S1 opening. H1 match at the frame centre is about
# 200 on the thread, 37 on the skin at three quarters frame height.
CLEAN_COAT = .541
WORN_COAT, WORN_ROUGHNESS = .014, .125
ENAMEL_GAIN = 1.052
PLAIN_ROUGHNESS, PLAIN_PAINT = .05, .92
ROUGHNESS_SCALE = .24
BAY_STRAIN = .76
PRESSED_CROWN = .00156
# A few short changes of radius where panel edges carry the load.
# X, Y, lateral run per m, half width of run, length of run, depth, haze.
SHOULDERS = (
    (38.84,7.74,.11,.018,.16,.000094,.014),
    (39.37,8.15,.04,.036,.26,.00026,.023),
    (39.61,8.12,.02,.013,.16,.00009,.021),
    (40.05,8.28,-.01,.021,.47,.00022,.033),
    (40.46,8.59,-.28,.017,.14,.00011,.055),
    (41.09,8.45,.02,.026,.16,.00025,.032),
    (41.56,8.89,.08,.022,.24,.00019,.054),
    (41.86,8.42,.19,.041,.41,.00031,.065),
)

# Existing panel layout from shared._wing_markings. Section ends are measured
# along the span. Each section is about 1.2 m along the leading edge.
SECTION_ENDS = (8.49, 9.08, 9.68, 10.28, 10.88, 11.41, 11.87, 12.27)
JOINTS = (3.95, 7.95, 8.04)
HATCHES = ((38.825, 5.07, .110), (39.80, 5.07, .110),
           (40.775, 5.07, .147), (40.775, 8.43, .147))
SMALL_PORTS = tuple((x,6.76,.147 if j==2 else .110)
                    for j,x in enumerate((38.825,39.80,40.775,41.75,42.725)))
# Two small sockets on each plain cover. The large centre one uses
# the existing central screw and eight locking bolts.
SPANNER_ANGLES = (.23,-.27,None,.58,-.64)
SPANNER_RAD = .093
# A coat of paint follows a tight radius right out to the tip. Include
# the bottom and side margins in case the mount shifts within the shot.
MARK_WINDOW = (37.08, 46.25, 3.28, 12.65)
FILM_MM = {'seam':.145, 'alloy':.216, 'steel':.269, 'ink':.365, 'reg':.461}
N_HEADS = 32
SEAT_STEPS = 144
# Cover, fastener index, lateral wear at the slot (fraction of radius).
WORKED_SLOTS = {(0,1):.205, (0,2):.172, (0,5):.181, (1,3):.216}
# Bright metal where the raised countersink has been dressed to sit flush.
# All other fasteners retain their darker factory edges.
DRESSED = ((0,1), (0,2), (0,5), (1,3), (1,6), (1,7), (2,4), (2,6))
PLUG_STEPS = 64
# Nominal relief in mm on selected flush screw crowns. The projected
# depth is about one pixel or less, so keep the shared steel and its slot in
# place and give just the face of the fastener the rounded normal.
SWAGE = (.56,.45,.99)
SEED_TOUCH = SEED+217
SEED_WALK = SEED+53
STENCIL_STEPS = 48
DULLED = ((38.56, 3.92), (39.79, 3.98))
# Centre, half-length and width of four wipes, heading after a gloved hand.
WIPES = ((38.70, 4.99, .23, .074, -.41), (39.18, 3.97, .24, .092, .18),
         (40.73, 8.29, .34, .122, -.26), (39.86, 5.17, .19, .063, -.53))
FLOW = ((38.35, 3.98, .44, .009), (39.898, 5.113, .32, .0075),
        (40.90, 5.069, .58, .012))
ARCS = ((0, .129, 2.03, 3.4), (0, .135, 2.38, 3.19), (1, .16, 4.0, 5.52),
        (2, .165, 4.85, 5.99), (3, .19, 2.84, 4.5))
LIP = ((38.75, 7.82, .31, .025), (39.63, 8.11, .18, -.015),
       (41.42, 8.69, .45, .019), (43.31, 9.15, .55, .043))
RUNOUTS = ((38.42,7.56,.36),(39.08,7.93,-.33),
             (39.95,8.16,.12),(40.22,8.31,-.43),(41.12,8.53,.42),
             (41.62,8.44,-.12),(42.98,9.01,-.18),(43.84,9.32,.37))
BUFFS = ((39.71, 3.97, .58, .16, .007, .22),
         (38.73, 4.26, .50, .31, .115, .29),
         (40.16, 4.89, .51, .48, -.026, .23),
         (39.29, 5.27, .37, .26, -.056, .30),
         (40.09, 6.49, .19, .64, -.126, .24),
         (38.83, 6.61, .52, .28, -.021, .22),
         (41.06, 7.95, .71, .094, -.01, .31),
         (39.59, 7.55, .37, .26, .08, .23),
         (42.78, 8.93, .37, .66, -.04, .32))
RETOUCH = (39.42, 3.95)
FADED_ENDS = (21, 24, 28)
COOL_SEAMS = (3.95, 8.04)
NEW_PLATE = 1
# Packed material data at the aircraft's scale. Red, green = slope in local
# coordinates, blue = roughness of the clear top coat, alpha = paint retention.
X0, X1, NX = 37.6, 45.28, 3072
Y0, Y1, NY = 3.35, 12.31, 2240
AMAX = .015
# Slopes in local radians at the outer panel. A change of about 0.5°
# from the joint to the unloaded position. Frame 1 is the matched view.
# The light rolls over the centre of the access cover at the next bar.
# H, chordwise torsion, spanwise deflection
LOAD = ((-20, -.00063, -.00084), (1,0.,0.), (19,.00087,.00202),
        (30,.00031,.00111), (45,-.00103,-.00216), (57,-.00147,-.00512),
        (71,.00028,-.00724), (79,.00082,-.00697), (96,-.00063,-.00904),
        (116,-.0008,-.00952),(165,0.,0.))
TWIST = ((-18,-.0011),(1,0.),(16,.00165),(26,.00207),(41,.00042),
         (53,-.00232),(66,-.00204),(79,.00087),(94,.00194),(116,.00136),
         (156,0.))
FLEX_HZ = (3.,5.)


def clip(x):
    return np.clip(x, 0., 1.)


def soft(x):
    t = clip(x)
    return t*t*(3.-2.*t)


def bell(x):
    return np.exp(-x*x)


class Surface:
    """Work on local windows of one continuous field. No UV islands or tiles."""
    def __init__(self):
        self.dx, self.dy = (X1-X0)/NX, (Y1-Y0)/NY
        self.u = X0 + (np.arange(NX, dtype='f')+.5)*self.dx
        self.v = Y0 + (np.arange(NY, dtype='f')+.5)*self.dy
        self.height = np.zeros((NY,NX), 'f')
        self.polish = np.full_like(self.height, PLAIN_ROUGHNESS)
        self.paint = np.full_like(self.height, PLAIN_PAINT)

    def patch(self, x, y, a, b):
        i,j = np.searchsorted(self.u, (x-a, x+a))
        k,l = np.searchsorted(self.v, (y-b, y+b))
        s = np.s_[k:l, i:j]
        return (self.u[None,i:j]-x, self.v[k:l,None]-y,
                self.height[s], self.polish[s], self.paint[s])

    def pack(self):
        dy,dx = np.gradient(self.height, self.dy, self.dx)
        buf = np.empty((NY,NX,4), 'f')
        buf[:,:,0] = .5-dx*(.5/AMAX)
        buf[:,:,1] = .5-dy*(.5/AMAX)
        buf[:,:,2] = self.polish/ROUGHNESS_SCALE
        buf[:,:,3] = self.paint
        # Ease all four channels back to clean enamel outside the repair
        # area. The rest of the ogive reads the neutral edge texel.
        for axis,extent in ((1,round(.18/self.dx)),(0,round(.116/self.dy))):
            edge=np.moveaxis(buf,axis,0)
            fade=soft(np.linspace(1.,0.,extent,dtype='f'))[:,None,None]
            plain=np.array([.5,.5,PLAIN_ROUGHNESS/ROUGHNESS_SCALE,PLAIN_PAINT],dtype='f')
            for part in (edge[:extent],edge[:-extent-1:-1]):
                part += fade*(plain-part)
        np.clip(buf, 0., 1., out=buf)
        im = bpy.data.images.new('FOIL_Lacquer', width=NX, height=NY,
                                 alpha=True, float_buffer=False)
        im.colorspace_settings.name='Non-Color'
        im.alpha_mode='CHANNEL_PACKED'
        im.pixels.foreach_set(buf.ravel())
        im.update()
        im.pack()
        return im


def sections(s):
    """Forming variations in the detachable sections and their rear rebate."""
    y=s.v[:,None]
    le=np.array([base.LE(t) for t in s.v], 'f')[:,None]
    setback=s.u[None,:]-le
    seal=bell((setback-.575)/.042)
    s.height -= .000075*seal
    s.paint -= .089*seal
    for i,(a,b) in enumerate(zip(SECTION_ENDS,SECTION_ENDS[1:])):
        u=(y-a)/(b-a)
        mask=soft(76*u)*soft(76*(1.-u))*soft(52*(.575-setback))
        s.polish += (.014,.002,.037,.011,.018,.006,.036)[i]*mask
        s.paint -= (.018,.001,.024,.016,.020,.028,.045)[i]*mask
        s.height += (.00009+.00003*cos(i*7.9))*np.sin(math.pi*u)**2*mask*bell((setback-.30)/.24)


def lacquer(s):
    """Spring in the sheet between spars. Strengths are metres. A very
    shallow crown narrows its sky image without masking that image off."""
    x=s.u[None,:]-base.THREAD.x
    y=s.v[:,None]-base.THREAD.y
    # A transverse section near the pair of long joints. Blend the two
    # skins of different curvature along the first pair of outer bays.
    a=soft((s.u[None,:]-40.05)/.09)
    span=y-.255*x
    k=.49+.17*a
    band=bell(span/1.78)
    s.height += (.0027-.0007*a)*bell((span+.044)/k)
    # Skin takes up a slightly different curve panel to panel.
    s.height += band*(.00029*np.sin(5.7*x-4.35*y+.3)
                     +.00016*np.cos(11.3*x+6.24*y+1.2)
                     +.000063*np.sin(20.3*x+10.67*y+1.4*np.sin(3*x-6*y)))
    # Secondary curvature of the pressed sheet. Compress the reflection
    # transversely while letting the gradient fall away near the tip.
    line=span+.003+.059*np.sin(2.8*x)+.112*soft((-x-1.64)/.56)
    radius=.245+.089*soft((x+.67)/.92)+.081*soft((x-1.2)/.61)
    s.height += PRESSED_CROWN*bell(line/radius)*bell((x/2.44)**2)*(1.-.42*bell(x/.34))
    s.polish += (.061*soft((-x-.81)/2.32)+.09*soft((x-1.07)/2.12))*band
    s.polish += .017*soft((x-2.39)/.22)*soft((y+.91)/1.26)
    for a,b,w,d in LIP:
        u,v,h,r,c=s.patch(a,b,w*2.4,1.32)
        m=bell(u/w)*bell((v-.33*u)/.43)
        r += d*m
        h += .00031*m*np.sin(10.5*v+3.4*u)
    # Thin runouts of the raised joints approaching the back spar.
    for n,(a,b,turn) in enumerate(RUNOUTS):
        u,v,h,r,c=s.patch(a,b,.47,.84)
        w=(.026,.059,.051,.021,.047,.031,.044,.036)[n]
        length=(.31,.27,.164,.241,.23,.163,.316,.39)[n]
        slope=u+turn*v+.008*np.sin(n*2.6+23*v)
        key=bell(slope/w)*bell(v/length)
        r += (.024+.014*sin(n*4.421))*key
        h += (.00019+.00013*cos(n*1.55))*key


def press_lines(s,dab):
    """The reflection steps briefly at a few changes of panel radius.
    The footprint stays fixed to the metal as the reflected sky moves."""
    for i,(x,y,k,w,b,d,rough) in enumerate(SHOULDERS):
        u,v,h,r,c=s.patch(x,y,.34,2.7*b)
        along=v/b
        across=(u-k*v+.004*np.sin(21*v+i))/w
        m=bell(across)*bell(along)
        h -= m*d
        marks=dab(1.24*u-.29*v+.3*i,.72*v-.38*i)
        r += rough*m*(.72+1.12*marks)


def formed_edges(s):
    """Changes of radius where individual edge sections load the skin.
    Work from the actual nose stations. Little reaches the inner wing.
    The clear coat remains smooth between the stressed areas."""
    rng=np.random.default_rng(SEED_FORM)
    # Small deviations along the formed panels. Different stock, asymmetry
    # side-to-side at the press, and slight ridges under the enamel.
    for i,(rear,next_end) in enumerate(zip(SECTION_ENDS,SECTION_ENDS[1:])):
        left=base.LE(rear)+.28
        right=base.LE(next_end)+.28
        x=(left+right)*.5
        y=8.37+(x-40.67)*.293
        u,v,h,r,c=s.patch(x,y,.95,1.86)
        width=right-left
        # Raised shoulders widen as they feather out away from the section.
        station=u+.065*v
        t=station/width+.5
        shoulder=soft(t/.07)*soft((1.-t)/.085)
        weight=shoulder*bell((v-.31*u)/.8)
        # Each bay has a separate family of chordwise handling striations.
        strain=np.zeros_like(h)
        for long,short,amp in ((.30,.29,.000166),(.19,.15,.000064),
                               (.072,.111,.000027),(.051,.078,.000016),
                               (.027,.062,.000008),(.105,.035,.000009)):
            dx,dy,dz,twist=rng.uniform(-math.pi,math.pi,4)
            a=tau*(u+.23*v)/long+dx
            b=tau*(v-.21*u)/short+dy
            strain+=amp*(np.sin(.72*a+.95*np.cos(.17*b+twist)+dz)*
                       np.cos(b+twist*.19*np.cos(a+dy)))
        h += BAY_STRAIN*strain*weight*(1.-.84*bell((x+u-base.THREAD.x)/.24)*
                             bell((y+v-base.THREAD.y)/.26))
        # Pressure changes at the fastened end of each strip. The crown
        # remains a continuous reflection across very different finishes.
        zone=weight*(.67+.33*np.sin(15*v+17*u+i))
        r += (.026,-.007,.015,-.004,.022,-.003,.028)[i]*zone
        c -= (.018,.042,.016,.024,.027,.043,.034)[i]*zone


def edge_returns(s,dab):
    """Long shallow changes of radius where the sheet is taken down onto
    the spar. They change how much of the low sky the lacquer can see,
    leaving a few very narrow, cooler returns beside the main image."""
    # Station, span, length scale, width, skew, camber in mm, dulling
    for i,(x,y,l,w,k,z,d) in enumerate((
            (38.69,7.91,.41,.076,.08, .43,.011),
            (39.43,8.17,.29,.053,.21, .32,.004),
            (39.69,8.23,.54,.12,-.11, .65,.009),
            (40.32,8.34,.34,.069,.18, .44,.014),
            (41.22,8.45,.28,.081,.06,-.51,.006),
            (41.37,8.68,.36,.063,.19, .49,.018),
            (41.98,8.88,.49,.088,.13, .62,.006),
            (42.61,9.04,.54,.064,.26, .51,.019))):
        u,v,h,r,c=s.patch(x,y,2.5*l,.78)
        p=u/l
        t=(v-k*u-.021*np.sin(3.2*p+1.72*i)-.015*p*p)/w
        crown=bell(t)*bell(p)
        pull=bell((t-1.92)*1.53)*bell(p+.27)
        h += z*.001*(crown-.29*pull)
        dry=dab(.45*p+.31*i,.42*t+.11*i)
        r += d*(.4+1.82*dry)*(crown+pull)


def polish_runs(s,dab):
    """Where the long plates were dressed, the last passes of the
    polishing wheel leave changes of gloss at centimetre scale. A pressure
    line sits inside each separate patch. Between them the skin stays clean."""
    rng=np.random.default_rng(SEED+216)
    for i,(x,y,w,len_y,skew) in enumerate((
            (38.86,7.96,.150,.157,-.139),
            (39.37,8.078,.109,.223,.247),
            (39.82,8.17,.135,.189,.115),
            (40.31,8.27,.154,.132,-.058),
            (41.09,8.46,.102,.182,.18),
            (41.67,8.68,.221,.136,.118),
            (42.33,8.89,.164,.272,-.193))):
        u,v,h,r,c=s.patch(x,y,.65,.78)
        t=(u+skew*v)/w
        a=v/len_y
        zone=bell(t)*bell(a)
        grain=dab(.141*t+.214*i,.341*a+.23*i)
        drag=dab(.312*t+.11*a,.19*a+.174*i)
        r+=zone*(.046*grain+.028*drag-.013)
        c-=zone*(.087*grain+.024*drag)
        for j in range(rng.integers(2,5)):
            dx=rng.uniform(-.77,.77)*w
            turn=rng.uniform(-.19,.24)
            width=rng.uniform(.0052,.0156)
            center=dx+turn*v+.0042*np.sin(23.*v+1.2*j+i)
            right=bell((u-center)/width)*bell((a-.18*cos(i*4+j))/.71)
            r+=rng.uniform(.010,.041)*right*(.49+1.34*grain)
            h+=right*rng.uniform(-.000054,.000071)


def lap_polish(s,dab):
    """The last strokes of a cloth on the narrow panels adjoining each
    joint. Most of the chalky residue comes off except near the edge of
    the overlap. Small ridges along the dry side interrupt the reflection."""
    rng=np.random.default_rng(SEED+817)
    # X, Y, angle of sweep, half length and half width, fall of roughness.
    for i,(x,y,theta,l,w,gloss) in enumerate((
        (39.33,7.994,-.45,.17,.057,.014),
        (39.67,8.139,.54,.27,.092,.025),
        (39.893,8.249,.41,.31,.144,.019),
        (40.205,8.222,.77,.31,.108,.028),
        (40.451,8.37,.81,.18,.059,.012),
        (41.354,8.602,-.38,.32,.073,.013),
        (41.756,8.84,.31,.29,.106,.009),
        (42.401,9.033,.34,.41,.074,.014))):
        u,v,h,r,c=s.patch(x,y,2.3*l,2.2*l)
        x0=(u*cos(theta)+v*sin(theta))/l
        y0=(v*cos(theta)-u*sin(theta))/w+(.26*cos(i*4.69))*x0**2
        dust=dab(.53*i+x0*.15-.016*y0,1.76*i+y0*.29+.031*x0)
        rag=bell(x0)*bell(y0)
        r-=gloss*rag*(1.21-.59*dust)
        for j in range(rng.integers(2,6)):
            angle=rng.uniform(-.23,.23)
            side=rng.uniform(-1.12,1.12)
            line=bell((y0-side+angle*x0)*w/rng.uniform(.006,.013))
            line*=bell((x0-rng.uniform(-.44,.44))/.72)
            h+=line*rng.uniform(-.000038,.000064)
            r+=line*rng.uniform(.004,.031)*(.18+dust)


def buffing(s,dab):
    """Break the buffing on the backs of service areas, leaving the
    greater part of the lacquer unmarked. Elongate in the direction of flow."""
    for i,(x,y,w,d,turn,amt) in enumerate(BUFFS):
        u,v,h,r,c=s.patch(x,y,2.35*w,2.45*d)
        t=(v-turn*u)/d
        a=u/w
        mask=bell(a)*bell(t)
        brush=dab(.272*i+v*1.58+u*turn,.325*i+u*.61-v*.14)
        buff=dab(.308*i+.32*v-.076*u,.11*i+.72*u+.44*v)
        weight=mask*(.57*brush+.43*buff-.27)
        c -= 1.16*amt*weight
        r += .069*weight


def panel_edges(s,dab):
    """The joint next to the inspection plates. Most of its fixings
    were faired over before painting. A few rings come through. A thin,
    ragged margin of older paint survives along the lower side."""
    rng=np.random.default_rng(SEED+472)
    x=40.05
    u,v,h,r,c=s.patch(x,5.93,.46,2.31)
    wander=.0014*np.sin(v*41)+.0021*np.sin(22*v+1.51)
    shift=u-wander
    intensity=.42+.24*np.sin(7*v+8*u)+.17*np.sin(11*v-3.1)+.14*np.sin(24*v)
    end=soft((v+2.)/.095)*soft((2.02-v)/.13)
    dry=dab(1.81*u+.12*v,v*.31+.26*u)
    widths=(.010+.004*np.sin(v*13))
    old=bell((shift+.008)/widths)*end
    h -= .000113*old*intensity
    c -= (.06+.25*dry)*old*intensity
    r += .027*old*intensity
    # Slightly different polish either side. Pressure in the sheet rolls
    # off after the first few inches, away from the joint.
    apron=bell((u+.074)/.132)*soft((-u-.007)/.027)*end
    h += .00037*apron*(.59+intensity)
    r += .035*apron*(.31+dry)
    c -= .078*apron*(.28+dry)*(.39+intensity)
    for j in (0,1,3,4,5,6,9,11,12,13,16,19,20,22):
        y=4.08+j*.159
        ox=.032 if j<9 else -.037
        u,v,h,r,c=s.patch(x+ox,y,.125,.154)
        d=np.hypot(u,v)
        reach=rng.uniform(.022,.042)
        tap=bell(d/reach)
        h-=rng.uniform(.000072,.00025)*tap
        defect=dab(.534+j*.17-4.*u,v*4.+.224*j)
        a=np.arctan2(v,u)
        ring=bell((d-.0075)/.0024)*(.6+.4*np.sin(a+rng.uniform(-3.,3.)))
        dark=(.37 if j in (1,5,12,13,20) else .147)
        c -= (ring+.33*tap)*dark*(.56+defect)
        r += .071*ring+.032*tap
        # A dished pull mark on the aft side of a few of the fasteners.
        if j in (0,4,6,12,16,19):
            t=bell((u-.025)/.043)*bell((v-.074*u)/.009)
            c -= t*(.052+defect*.126)
            r += .047*t


def joints(s):
    for y in JOINTS:
        u,v,h,r,c=s.patch(41.,y,5.,.125)
        k=bell(v/.029)
        a=1.+.24*np.sin(u*7)+.22*np.sin(u*19)
        h -= .00005*k*a
        r += .031*k*a
        c -= (.096 if y==3.95 else .064)*k*a
    for x in (40.05,43.28):
        u,v,h,r,c=s.patch(x,6.9,.13,4.15)
        a=bell(u/.032)
        h -= .000088*a
        c -= .094*a
        r += .028*a


def clamp_marks(s,fasteners):
    """Soft pairs of shallow compression dishes at the original rivets.
    Edges of the same long joint respond differently under load."""
    rng=np.random.default_rng(SEED_CLAMP)
    for p in fasteners:
        if len(p.vertices)!=8 or p.normal.z<=0: continue
        x,y,_=p.center
        if not(37.96<x<44.54 and 3.70<y<9.): continue
        width=rng.uniform(.012,.024)
        strength=rng.uniform(.000052,.000121)
        u,v,h,r,c=s.patch(x,y,width*3.5,width*3.2)
        z=bell((u-.002)/width)*bell(v/(.91*width))
        h -= strength*z
        r += (.031 if y>7. else .066)*z
        c -= rng.uniform(.13,.24)*z


def pull_through(s,fasteners,dab):
    """At the two closely spaced seams the sheet pulls up slightly between
    fasteners. Windward and trailing skins have different spring. The worked
    patches run off to the side away from the seam and fade within 12 cm."""
    rng=np.random.default_rng(SEED_SEAM)
    for p in fasteners:
        if p.normal.z<=0 or len(p.vertices)!=8: continue
        x,y,_=p.center
        if not (7.9<y<8.1 and 37.91<x<44.35): continue
        if rng.random()<.31: continue
        side=1 if y>8. else -1
        w=rng.uniform(.015,.04)
        reach=rng.uniform(.047,.092)
        tilt=rng.uniform(-.23,.23)
        u,v,h,r,c=s.patch(x,y,.14,.27)
        t=side*v
        shoulder=bell((u-tilt*t)/w)*bell((t-.032)/reach)
        strength=rng.uniform(.000069,.000288)
        h -= strength*shoulder
        drag=dab(.31+u*2.9+.14*side+v*.23,x*.31+v*1.66+u*.41)
        rub=bell((u-.009)/.018)*bell((t-.008)/.043)
        r += rng.uniform(.017,.057)*rub*(.49+1.53*drag)
        c -= .107*rub*(.54+drag)


def rag_pattern():
    """A single CC0 opacity map, sampled only in the serviced areas. Fold
    the variation into the aircraft data. No external files on the farm."""
    if not RAG:
        return lambda u,v: .5
    import assets
    path=assets.path(RAG,'opacity')
    im=bpy.data.images.load(path,check_existing=False)
    im.name='FOIL_Source rag'
    im.colorspace_settings.name='Non-Color'
    data=np.empty(im.size[0]*im.size[1]*4,dtype='f')
    im.pixels.foreach_get(data)
    w,h=im.size
    bpy.data.images.remove(im)
    # Downsample before reading the opacity into the polish map.
    val=data.reshape(h//4,4,w//4,4,4)[... ,0].mean((1,3))
    val=clip((val-.014)/.244)
    def dab(u,v):
        return val[np.int32(v*(h//4))%(h//4),np.int32(u*(w//4))%(w//4)]
    return dab


def handling(s,dab):
    """Touches fade out beyond the cover rims. Different angles avoid
    stamping the same wipe on two covers."""
    for i,(x,y,radius) in enumerate(HATCHES):
        u,v,h,r,c=s.patch(x,y,.32,.32)
        d=np.sqrt(u*u+v*v)
        rim=bell((d-radius)/.021)
        lid=soft((radius-d)/.016)
        fresh=i==NEW_PLATE
        scuff=dab(.19+i*.183+v*.91+u*.27,.34+i*.39-u*.83+v*.17)
        stain=(.29+.76*scuff)*bell((d-radius)/.077)*(
            .67+.24*np.cos(34.*u+11.*v)+.22*np.sin(6+34.*v-9.*u))
        h -= rim*.000081
        r += rim*.032+lid*(.032,-.008,.03,-.012)[i]
        c += lid*(-.049,.071,-.075,.014)[i]-.108*rim
        c -= (.155 if fresh else .208)*stain
        r += (.008 if i==3 else .038)*stain
        # The unbroken glaze in the newer plate contrasts with a rubbed
        # annulus of old paint on the fixed part of the wing.
        if fresh:
            c += .046*lid-.089*stain*(1.-lid)
            r -= .013*lid
        elif i<3:
            c -= .08*lid*scuff
    for i,(x,y) in enumerate(DULLED):
        u,v,h,r,c=s.patch(x,y,.43,.23)
        m=bell(u/.17)*bell(v/.059)
        drag=dab(v*1.71+.44*i-u*.067,1.07*u+.327)
        r += m*(.058+.091*drag)
        c -= m*(.032+.22*drag)
    for i,(x,y,a,b,angle) in enumerate(WIPES):
        u,v,h,r,c=s.patch(x,y,a*2.4,a*2.)
        p=(u*cos(angle)+v*sin(angle))/a
        q=(v*cos(angle)-u*sin(angle))/b+.34*p*p
        pattern=dab(q*.15+i*.31,p*.24+i*.425)
        wipe=bell(p)*bell(q)*(.31+1.56*pattern+.09*np.cos(27*q-p))
        # Each turn of the rag leaves a dry, broken edge and a narrow
        # polished return. Keep the compound off the open skin.
        turn=1.+.095*np.sin(3.21*p+.61*i)
        edge=bell((q+.69*turn)/.17)*bell((p-.23)/.86)
        dry=dab(.31*i+.24*p-.046*q,.18*i-.84*q+.031*p)
        drag=soft((1.34-abs(p+.17*q))/.49)*bell(q/.85)
        trace=(.57*pattern+.43*dry-.22)*drag
        streak=bell((q-.55*turn)/.116)*bell((p+.13)/.64)
        r += (.008 if y>8. else .051)*(wipe+.7*trace-.96*streak)
        c -= (.104,.139,.105,.151)[i]*(wipe+.74*trace+edge*(.22+dry)-.72*streak)
        if i!=2:
            # Just perceptible facets where a screw has tipped the rag.
            h += .000049*(streak-edge)
    for i,rad,a,b in ARCS:
        x,y,_=HATCHES[i]
        u,v,h,r,c=s.patch(x,y,.23,.23)
        angle=np.arctan2(v,u)%tau
        m=soft((angle-a)*6)*soft((b-angle)*8)*bell((np.sqrt(u*u+v*v)-rad)/.0031)
        m*=.39+.74*dab(angle*.12,rad+u*.35)
        if i==0:
            # The tool just grazed the first cover twice. The thin
            # scratches start together but skip on different sectors.
            m*=.63+.34*np.sin(14.*angle+860*rad)
        # The bare cut is narrow. Its shallow scuffed bank catches
        # light on one side, even where the slot goes out of focus.
        radius=np.sqrt(u*u+v*v)
        bank=soft((angle-a)*5)*soft((b-angle)*9)*bell((radius-rad-.004)/.0046)
        h += bank*.000060
        c += .164*bank-.463*m
        r += .078*m-.032*bank


def streaks(s,dab):
    # +X is aft. Narrow, dry, longest at the leaking centre plug.
    for i,(x,y,length,width) in enumerate(FLOW):
        u,v,h,r,c=s.patch(x+.5*length,y,.53*length,.11)
        t=clip(.5+u/length)
        trail=(v-t*.005*(1 if i else -1))/(width*(.76+1.94*t))
        m=soft(t*14)*(1.-t)**1.2
        oil=dab(1.1*i+v*2.-u*.025,.12+i*.23+u*1.24)
        a=m*(bell(trail)*(.57+.97*oil)+.32*bell((trail-.94)*3.))
        # Dry oil splits into two filaments, picking up a little more
        # dust at the lip of the hole than it carries out over the paint.
        fleck=bell((trail+.71-.38*t)/.24)*m
        c -= .367*a+.155*fleck
        h -= .000042*a
        r += .108*a-.026*fleck
    u,v,h,r,c=s.patch(*RETOUCH,.17,.06)
    m=soft((.109-abs(u))/.022)*bell((v+.014)/.013)
    cuff=dab(2.89*u+.113,4.72*v+.332)
    m*=.664+.68*cuff
    c += .369*m
    r -= .052*m
    h += .000123*m


def footway(s,dab):
    """Old enamel inside the rear edge of the walk zone."""
    x,y,h,r,c=s.patch(38.96,3.95,1.34,.42)
    k=bell((y+.01)/.115)*soft((1.14-abs(x))/.24)
    shoulders=dab(y*.9+.073*x+.293,x*.44+.07)
    scuff=bell((x-.39)/.32)*bell((y+.039)/.101)+.56*bell((x+.31)/.38)*bell(y/.10)
    c -= (.260*shoulders-.034)*k*(.42+scuff)
    # Thin, oblique scuffs where soles cross the outboard stripe.
    for i,(ox,oy,a,b,tilt) in enumerate((
            (-.61,.11,.113,.048,.22),(-.36,.19,.171,.056,.27),
            (.31,-.067,.134,.046,-.39),(.75,.16,.186,.057,-.18))):
        u=(x-ox)/a
        t=(y-oy-tilt*(x-ox))/b+.24*u*u
        rib=dab(.26*i+.18*u,.78*t-.08*u)
        m=bell(u)*bell(t)
        c-=m*(.071+rib*.238)
        r+=m*(.047+rib*.066)
    r += (.041*shoulders+.011)*k*(.36+scuff)


def private(key,name):
    m=bpy.data.materials[base.JET+'.'+key].copy()
    m.name='FOIL_'+name
    p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    return m,p


def spring(load):
    # Minimal residual response at two illustrative bending frequencies.
    # Plain keys, with no modifier to resynchronise at a cut.
    # The fast part is under 1/10 pixel at the access cover.
    for axis in (0,1):
        socket=load.inputs[axis]
        act=base.hkey(socket,'default_value',[(h,t[axis]) for h,*t in LOAD],'BEZIER')
        act.name='FOIL_Reflected sky'
        curve=next(c for c in base._curves(act) if c.data_path==socket.path_from_id('default_value'))
        keys=[]
        for h in range(-20,166):
            t=(h-1)/base.FPS
            ripple=(.000076*sin(tau*FLEX_HZ[0]*t)+.000045*sin(tau*FLEX_HZ[1]*t))
            envelope=max(0.,min(1.,(165-h)/48))
            keys.append((h,curve.evaluate(h)+ripple*envelope*(1. if axis else .38)))
        base.hkey(socket,'default_value',keys,'LINEAR')


def shader_helpers(tree):
    link=tree.links.new
    def node(kind,label,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.name=n.label=label
        n.location=(x,y)
        return n
    def vector(op,inp,val,x,y,label):
        n=node('VectorMath',label,x,y)
        n.operation=op
        link(inp,n.inputs[0])
        if val is not None:
            if hasattr(val,'is_output'): link(val,n.inputs[1])
            else: n.inputs[1].default_value=val
        return n.outputs[0]
    return node,vector


def loaded_surface(p,action=None,pos=None,slope=None):
    """Screw crowns and paint follow the same small change of sheet
    angle. Keep their individual machined profiles and static relief.
    All these meshes and the shared ink use aircraft coordinates."""
    tree=p.id_data
    node,vector=shader_helpers(tree)
    link=tree.links.new
    if pos is None:
        pos=node('TexCoord','Stations',-2470,-1030).outputs['Object']
    split=node('SeparateXYZ','Half span',-2240,-965)
    link(pos,split.inputs[0])
    response=node('MapRange','Fixed inboard',-1750,-765)
    response.interpolation_type='SMOOTHSTEP'
    for i,v in enumerate((3.9,9.14,0.,1.),1):
        response.inputs[i].default_value=v
    link(split.outputs['Y'],response.inputs[0])
    # The aft side lags behind the leading side as the sheet settles.
    twist=node('MapRange','Torsion past the spar',-2000,-1210)
    twist.interpolation_type='SMOOTHSTEP'
    link(split.outputs['X'],twist.inputs[0])
    for i,v in enumerate((38.1,43.25,-1.,1.),1):
        twist.inputs[i].default_value=v
    torsion=node('CombineXYZ','Torsion',-2000,-980)
    load=node('CombineXYZ','Wing loading',-1730,-980)
    if action is None:
        spring(load)
        base.hkey(torsion.inputs['Y'],'default_value',TWIST,'BEZIER')
    else:
        anim=tree.animation_data_create()
        anim.action=action
        anim.action_slot=action.slots[0]
    delta=vector('SCALE',torsion.outputs[0],None,-1730,-1180,'Across the chord')
    link(twist.outputs[0],delta.node.inputs['Scale'])
    load_sum=vector('ADD',load.outputs[0],delta,-1510,-1020,'Bend and twist')
    flex=vector('SCALE',load_sum,None,-1300,-860,'Fixed root')
    link(response.outputs[0],flex.node.inputs['Scale'])
    if slope is not None:
        flex=vector('ADD',slope,flex,-1060,-500,'Spring')
    world=node('VectorTransform','Aircraft to world',-850,-490)
    world.vector_type='VECTOR'
    world.convert_from='OBJECT'
    world.convert_to='WORLD'
    link(flex,world.inputs[0])
    if p.inputs['Normal'].is_linked:
        normal=p.inputs['Normal'].links[0].from_socket
    else:
        normal=node('NewGeometry','Smooth loft',-840,-765).outputs['Normal']
    n=vector('ADD',normal,world.outputs[0],-600,-490,'Crown')
    n=vector('NORMALIZE',n,None,-390,-490,'Outer coat')
    link(n,p.inputs['Coat Normal'])
    link(n,p.inputs['Normal'])


def enamel(im):
    mat,p=private('white','RR58')
    p.inputs['Specular IOR Level'].default_value=.399
    undercoat=p.inputs['Roughness'].links[0].from_node
    undercoat.inputs['To Min'].default_value=.284
    undercoat.inputs['To Max'].default_value=.344
    tree=mat.node_tree
    link=tree.links.new
    node,vector=shader_helpers(tree)
    pos=node('TexCoord','Stations',-2450,-280).outputs['Object']
    xy=vector('ADD',pos,(-X0,-Y0,0.),-2240,-280,'Inboard corner')
    uv=vector('MULTIPLY',xy,(1./(X1-X0),1./(Y1-Y0),0),-2030,-280,'Surface metres')
    tex=node('TexImage','Polished RR58',-1820,-280)
    tex.image=im
    tex.extension='EXTEND'
    link(uv,tex.inputs[0])
    comp=node('SeparateXYZ','Slopes and gloss',-1510,-270)
    link(tex.outputs[0],comp.inputs[0])
    polish=node('Math','Clear coat width',-1210,-100)
    polish.operation='MULTIPLY'
    link(comp.outputs['Z'],polish.inputs[0])
    polish.inputs[1].default_value=ROUGHNESS_SCALE
    width=node('MapRange','Low haze of rubbed lacquer',-790,-130)
    for inp,val in enumerate((.043,.168,.037,WORN_ROUGHNESS),1):
        width.inputs[inp].default_value=val
    link(polish.outputs[0],width.inputs[0])
    link(width.outputs[0],p.inputs['Coat Roughness'])
    glaze=node('MapRange','Broken glaze',-540,60)
    glaze.interpolation_type='SMOOTHSTEP'
    for inp,val in enumerate((.057,.142,CLEAN_COAT,WORN_COAT),1):
        glaze.inputs[inp].default_value=val
    link(polish.outputs[0],glaze.inputs[0])
    link(glaze.outputs[0],p.inputs['Coat Weight'])
    # A warm grey residue collects where the paint is broken. The
    # service plate has a slightly cooler top colour than the old skin.
    tone=node('ValToRGB','Old oxide and fresh enamel',-1370,840)
    link(tex.outputs[1],tone.inputs[0])
    rgb=mat.diffuse_color[:3]
    for i,(amount,ratio) in enumerate((
            (0.,(.065,.041,.029)),(1.,(1.003,1.012,1.056)),
            (.31,(.288,.226,.17)),(.657,(.625,.546,.454)),
            (.817,(.816,.793,.756)),(PLAIN_PAINT,(.92,.92,.92)))):
        el=tone.color_ramp.elements[i] if i<2 else tone.color_ramp.elements.new(amount)
        el.color=(*(v*k for v,k in zip(rgb,ratio)),1.)
    gain=node('VectorMath','Enamel retention',-920,780)
    gain.operation='SCALE'
    gain.inputs['Scale'].default_value=ENAMEL_GAIN
    link(tone.outputs[0],gain.inputs[0])
    link(gain.outputs[0],p.inputs['Base Color'])
    haze=node('MapRange','Scattered through the undercoat',-1300,440)
    for j,v in enumerate((.57,.91,.059,0.),1):
        haze.inputs[j].default_value=v
    link(tex.outputs[1],haze.inputs[0])
    rough=node('Math','Clouded paint',-416,540)
    rough.operation='ADD'
    link(haze.outputs[0],rough.inputs[0])
    link(undercoat.outputs[0],rough.inputs[1])
    link(rough.outputs[0],p.inputs['Roughness'])
    n=vector('ADD',tex.outputs[0],(-.5,-.5,0),-1480,-500,'Zero')
    n=vector('MULTIPLY',n,(2*AMAX,2*AMAX,0),-1270,-500,'Formed skin')
    loaded_surface(p,pos=pos,slope=n)
    return mat


def upper(obj,mat,accept):
    mesh=obj.data
    slot=len(mesh.materials)
    mesh.materials.append(mat)
    for f in mesh.polygons:
        if f.normal.z>0 and obj.location.x+f.center.x>START_X and f.center.y>START_Y and accept(f):
            f.material_index=slot



def registration(coat):
    """Screened over the lacquer at WING_REG. Keep the letter face darker
    and the second pass of the brush very slightly duller in the F."""
    # The film of screened ink retains the camber of the underlying
    # sheet and the same load curves. It catches a wider, fainter image
    # of the horizon, especially in the second pass of black paint.
    m=coat.copy()
    m.name='FOIL_Transfer'
    if m.node_tree.animation_data:
        m.node_tree.animation_data.action=coat.node_tree.animation_data.action
    p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    m.diffuse_color=bpy.data.materials[base.JET+'.ink'].diffuse_color
    m.node_tree.links.remove(p.inputs['Base Color'].links[0])
    p.inputs['Base Color'].default_value=m.diffuse_color
    mat_width=m.node_tree.nodes['Clouded paint'].inputs[1].links[0].from_node
    m.node_tree.links.new(mat_width.outputs[0],p.inputs['Roughness'])
    mat_width.inputs['To Min'].default_value=.312
    mat_width.inputs['To Max'].default_value=.364
    p.inputs['Specular IOR Level'].default_value=.38
    tree=m.node_tree
    link=tree.links.new
    for label in ('Old oxide and fresh enamel','Enamel retention',
                  'Scattered through the undercoat','Clouded paint'):
        tree.nodes.remove(tree.nodes[label])
    coord=tree.nodes['Stations']
    scales=tree.nodes.new('ShaderNodeVectorMath')
    scales.operation='MULTIPLY'
    scales.location=(-1610,705)
    scales.inputs[1].default_value=(3.7,14.,1.)
    link(coord.outputs['Object'],scales.inputs[0])
    brush=tree.nodes.new('ShaderNodeTexNoise')
    brush.location=(-1370,700)
    brush.inputs['Scale'].default_value=1.
    brush.inputs['Roughness'].default_value=.55
    brush.inputs['Detail'].default_value=3.5
    link(scales.outputs[0],brush.inputs[0])
    width=tree.nodes.new('ShaderNodeMapRange')
    width.location=(-1120,660)
    for k,v in enumerate((.24,.77,.019,.055),1):
        width.inputs[k].default_value=v
    link(brush.outputs[0],width.inputs[0])
    spread=tree.nodes.new('ShaderNodeMath')
    spread.location=(-500,465)
    spread.operation='ADD'
    link(tree.nodes['Low haze of rubbed lacquer'].outputs[0],spread.inputs[0])
    link(width.outputs[0],spread.inputs[1])
    link(spread.outputs[0],p.inputs['Coat Roughness'])
    glaze=tree.nodes['Broken glaze']
    glaze.inputs['To Min'].default_value=.228
    glaze.inputs['To Max'].default_value=.037
    # Edge scuffs reveal grey underpaint only on the lettering itself.
    stop=tree.nodes.new('ShaderNodeMapRange')
    stop.location=(-1320,1250)
    stop.name='Exposed paint'
    for k,v in enumerate((.224,.74,.76,0.),1):
        stop.inputs[k].default_value=v
    link(tree.nodes['Polished RR58'].outputs[1],stop.inputs[0])
    fade=tree.nodes.new('ShaderNodeMixRGB')
    fade.location=(-740,1340)
    fade.inputs[1].default_value=m.diffuse_color
    fade.inputs[2].default_value=(.518,.533,.481,1.)
    link(stop.outputs[0],fade.inputs[0])
    link(fade.outputs[0],p.inputs['Base Color'])
    return m


def set_registration_normals(mark):
    """The paint film takes the curve of the wing even where two strokes
    meet. Preserve the original mitres and disjoint polygons of the type."""
    mesh=mark.data
    normals=[]
    x0,y0,w,h=base.WING_REG
    for p in mesh.vertices:
        x,y,z=p.co
        # Analytical coordinates on the original continuous loft.
        dx=base.wing(x+.002,y)-base.wing(x-.002,y)
        dy=base.wing(x,y+.002)-base.wing(x,y-.002)
        n=dx.cross(dy).normalized()
        # Faint brush ridges only where the wide stroke was filled.
        n.y+=.00028*sin((x-x0)*51.+11.*(y-y0)) if y<y0+.69*w/5 else 0.
        normals.append(n.normalized())
    mesh.polygons.foreach_set('use_smooth',[True]*len(mesh.polygons))
    mesh.normals_split_custom_set_from_vertices(normals)
    mesh.update()


def stencil():
    """Pigment, with a little exposed paint where the tape came away."""
    m,p=private('ink','Walkway stops')
    p.inputs['Roughness'].default_value=.405
    p.inputs['Coat Weight'].default_value=.055
    tree=m.node_tree
    attr=tree.nodes.new('ShaderNodeAttribute')
    attr.attribute_name='FOIL_Brush end'
    attr.location=(-812,320)
    mix=tree.nodes.new('ShaderNodeMixRGB')
    mix.location=(-460,310)
    mix.inputs[1].default_value=m.diffuse_color
    mix.inputs[2].default_value=bpy.data.materials[base.JET+'.white'].diffuse_color
    tree.links.new(attr.outputs['Fac'],mix.inputs[0])
    tree.links.new(mix.outputs[0],p.inputs['Base Color'])
    return m


def worn_ends(mark,mat):
    """Refit just the ten original strokes astride the riveted seam. Each
    is still the same length, but the enamel stops at either side of the
    seal. In the worn stops more of the base colour survives at one end."""
    import bmesh
    mesh=mark.data
    slot=len(mesh.materials)
    mesh.materials.append(mat)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    age=bm.verts.layers.float.new('FOIL_Brush end')
    rng=np.random.default_rng(SEED_WALK)
    old=[]
    for face in list(bm.faces):
        x,y,z=face.calc_center_median()
        if abs(y-JOINTS[0])>.001 or not 37.98<x<40.: continue
        old.extend(face.verts)
        left,right=min(v.co.x for v in face.verts),max(v.co.x for v in face.verts)
        w=max(v.co.y for v in face.verts)-y
        faded=face.index in FADED_ENDS
        m=FADED_ENDS.index(face.index) if faded else 0
        wash=rng.uniform(.038,.106)
        bead=rng.uniform(.00053,.00109)
        # Widths measured outwards from the centre of the joint.
        for side in (-1,1):
            prev=[]
            for i in range(STENCIL_STEPS+1):
                t=i/STENCIL_STEPS
                stop=t if m==1 else 1.-t
                run=left+(right-left)*t
                lip=bead+rng.uniform(-.00031,.00032)+(.00025 if faded else 0.)
                row=[]
                for j,d in enumerate((lip,.00193,.0031,.0045,.0068,.0094,.012,.0145,w)):
                    fx=run
                    if i in (0,STENCIL_STEPS):
                        fx+=rng.uniform(-.00057,.00057)
                    v=y+side*(d+(rng.uniform(-.00047,.00047) if j==8 else 0.))
                    # Extra film over the shared rounded shoulders only.
                    dz=(.179,.304,.361,.277,.185,.138,.122,.12,.107)[j]
                    pt=bm.verts.new(base.wing(fx,v,d=.001*dz))
                    nick=rng.random()
                    a=wash+.046*nick+.031*sin(102*run+117*v)
                    if not j: a+=.012+.186*nick**4
                    if j==8: a+=.064+.5*nick**4
                    if faded:
                        length=(.235,.33,.178)[m]*(1.+.38*side)
                        damage=max(0.,1.-stop/length)
                        a+=damage*(.36+.96*nick**1.3)
                        # Adjacent short streaks of pigment lifted by the
                        # same pull of masking tape.
                        if (j+m*4)%6 in (1,2): a+=.46*damage
                        if damage>.68-.23*nick and nick>.42: a+=.48
                        if m==1 and side<0:
                            a+=.59*max(0.,1.-abs(i+2*j-29)*.37)*nick
                    if i==0 or i==STENCIL_STEPS: a+=.33*nick**3
                    pt[age]=min(.985,a)
                    row.append(pt)
                    if prev and j:
                        f=(prev[j-1],row[j-1],row[j],prev[j])
                        bm.faces.new(f if side>0 else f[::-1]).material_index=slot
                prev=row
    # Each original stroke is an independent quad with unique vertices.
    bmesh.ops.delete(bm,geom=old,context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def hardware():
    """Vary the chafe and oxidation around a few disturbed screws."""
    grades={
        # shared parent, linear colour scale, metal, base roughness, seal coat
        'bore': ('gasket', .64, .14, .47, .06),
        'satin': ('alloy', 1., .68, .246, .18),
        'turned': ('steel', 1.33, .86, .106, .052),
        'burnish': ('alloy', 1., .80, .090, .22),
        'dulled': ('alloy', .69, .55, .36, .06),
        'coin': ('steel', 1.04, .64, .28, .11),
        'rolled': ('white', .91, .11, .20, .50),
        'skived': ('alloy', .94, .65, .124, .12),
        'pearl': ('white', 1., .12, .204, .56),
        'filler': ('white', .81, .08, .302, .30),
        'rubbed': ('white', .739, .072, .374, .076),
        'key': ('seam', 1.01, .25, .36, .24),
        'primer': ('white', .71, .12, .38, .15),
    }
    result={}
    for name,(parent,k,metal,r,coat) in grades.items():
        m,p=private(parent,name.title())
        rgb=[v*k for v in m.diffuse_color[:3]]
        if name=='primer':
            rgb[0]*=1.09
            rgb[2]*=.76
        elif name=='pearl':
            rgb[0]*=1.01
            rgb[1]*=.985
            rgb[2]*=.917
        elif name=='skived':
            rgb[2]*=.911
        m.diffuse_color=(*rgb,1.)
        p.inputs['Base Color'].default_value=m.diffuse_color
        p.inputs['Metallic'].default_value=metal
        rough=p.inputs['Roughness']
        if rough.is_linked:
            mp=rough.links[0].from_node
            mp.inputs['To Min'].default_value=r-.058
            mp.inputs['To Max'].default_value=r+.058
        else:
            rough.default_value=r
        p.inputs['Coat Weight'].default_value=coat
        p.inputs['Coat Roughness'].default_value={'rolled':.128,'pearl':.072,'skived':.081}.get(name,.18)
        result[name]=m
    return result


class Machining:
    """Local curved trims. All profile widths and heights are in mm."""
    def __init__(self):
        self.faces=[]
        self.verts=[]
        self.ids=[]
        self.rounded=[]

    def vertex(self,x,y,h):
        self.verts.append(tuple(base.wing(x,y,d=h*.001)))
        return len(self.verts)-1

    def face(self,points,mat,smooth=False):
        self.faces.append(points)
        self.ids.append(mat)
        self.rounded.append(smooth)

    def ring(self,x,y,radius,profile,n=32,roll=0.,nick=None,wear=()):
        last=None
        a=np.arange(n)*tau/n+roll
        # Uneven height of the painted return between the clamping points.
        if radius>.09:
            phase=15.4*x+3.12*y
            seat=1.+.12*np.sin(5*a+phase)+.16*np.cos(2*a+.56*phase)
        else:
            seat=np.ones_like(a)
        for dr,offset,finish in profile:
            rad=radius+dr*.001
            row=[self.vertex(x+rad*cos(t),y+rad*sin(t),offset*k)
                 for t,k in zip(a,seat)]
            if last is not None:
                for j in range(n):
                    k=(j+1)%n
                    # A nick in the enamel exposes primer only on the worked lip.
                    key=finish
                    if nick and finish=='rolled' and nick[0]<=j<nick[1]:
                        key='primer'
                    for start,stop,inner,outer,exposed in wear:
                        if start<=j<stop and inner<dr<=outer:
                            key=exposed
                    self.face((last[j],row[j],row[k],last[k]),key,True)
            last=row

    def object(self,collection,materials,tag):
        name='FOIL_'+tag
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.update()
        slots=list(dict.fromkeys(self.ids))
        for s in slots:
            mesh.materials.append(materials[s])
        mesh.polygons.foreach_set('material_index',[slots.index(k) for k in self.ids])
        mesh.polygons.foreach_set('use_smooth',self.rounded)
        obj=bpy.data.objects.new(name,mesh)
        obj.parent=base.jet()
        collection.objects.link(obj)
        return obj


def seats(col,mats):
    """Radiused paint edges to the two sides of the original dark joint."""
    batch=Machining()
    for i,(x,y,radius) in enumerate(HATCHES):
        # Paint laps over a narrow, dull machined shoulder. No discs on top.
        shoulder='rolled' if i==NEW_PLATE else 'dulled'
        nick=((64,70),(87,89),(103,112),(9,16))[i]
        # A few millimetres of metal show between primer and the
        # rubber seal where repeated removal polished through the edge.
        # Width and height are controlled separately on each side.
        scuff=(((96,109,-8.,-5.,'skived'),(109,117,-8.,-4.,'primer')),
               ((75,82,-8.,-5.,'pearl'),(92,97,-9.,-5.,'skived')),
               ((91,96,-8.,-6.,'primer'),(115,118,-8.,-5.,'skived')),
               ())[i]
        outside=(((12,20,.3,4.8,'skived'),(20,22,.3,2.,'primer')),
                 ((17,23,.3,4.,'pearl'),(41,44,.3,3.1,'skived')),
                 ((34,39,.3,4.8,'skived'),(92,101,.3,3.,'primer')),
                 ())[i]
        basecoat=('filler','pearl','rolled','rolled')[i]
        z=(.432,.344,.387,.246)[i]
        batch.ring(x,y,radius,(
            (-9.,-.08,None),(-7.4,.065,basecoat),(-6.9,.112,basecoat),(-5.7,.22,basecoat),
            (-4.8,.245,'rolled'),(-4.25,.22,shoulder),(-3.94,.16,shoulder),
            (-3.70,.035,'key')),SEAT_STEPS,nick=nick,wear=scuff)
        batch.ring(x,y,radius,(
            (-1.57,.046,None),(-1.33,.197,'key'),(-.94,z*.88,'satin'),
            (-.26,z,'rolled'),(.48,z*.94,basecoat),(1.,z*.843,basecoat),
            (2.83,z*.464,basecoat),(3.80,z*.24,basecoat),
            (5.34,-.028,'rolled'),(6.,-.075,'rolled')),
            SEAT_STEPS,nick=nick,wear=outside)
    batch.object(col,mats,'Access shoulders')


def fixings(alloy):
    """Use exactly the shared positions on apertures that have heads.
    The other two panels had only the painted circle in the shared model."""
    layout=[]
    nc=N_HEADS//len(HATCHES)
    for i,(x,y,r) in enumerate(HATCHES):
        heads=[(p.center.x,p.center.y) for p in alloy
               if p.normal.z>0 and len(p.vertices)==10 and math.hypot(p.center.x-x,p.center.y-y)<r]
        add=not heads
        if add:
            phi=.07 if i==NEW_PLATE else .315
            heads=[(x+(r-.019)*cos(t+phi),y+(r-.019)*sin(t+phi))
                   for t in np.arange(nc)*tau/nc]
        layout.append((heads,add))
    return layout


def seating(s,dab,layout):
    """The lens picks up slopes of a few thousandths of a radian here.
    A shallow crown in the lid, drawn down a little at each fastener.
    An uneven ferrule burnish remains in the paint behind each head."""
    rng=np.random.default_rng(SEED_SCREW)
    for i,((x,y,radius),(heads,_)) in enumerate(zip(HATCHES,layout)):
        u,v,h,r,c=s.patch(x,y,.19,.19)
        d=np.sqrt(u*u+v*v)
        dome=clip(1.-(d/radius)**2)
        h += (.00028,.00009,-.000165,-.000124)[i]*dome*dome
        for j,(cx,cy) in enumerate(heads):
            a,b,h,r,c=s.patch(cx,cy,.119,.119)
            d=np.sqrt((a+cx-x)**2+(b+cy-y)**2)
            inside=soft((radius-.002-d)/.011)
            size=rng.uniform(.022,.046)
            depth=rng.uniform(.000083,.000245)*(1.,.57,.95,.68)[i]
            h -= depth*bell(a/size)*bell(b/size)*inside
            # Local slip marks, predominantly aft of the ferrule.
            rim=bell((np.sqrt(a*a+b*b)-.010)/.0068)
            rag=dab((a-.54*b)*2.31+.053*i,.11*j+(b+.24*a)*1.9)
            touch=bell((a-.012)/.027)*bell(b/.011)*(.22+1.64*rag)
            r += .026*rim+.036*touch
            c -= .103*rim+(.053 if i==NEW_PLATE else .16)*touch


def service_rims(s,dab,layout):
    """The cleaning rag reaches into the dished heads and leaves a thin,
    ragged tide on the back of the ferrule. A few short drag marks survive
    where the tool slipped. Nothing here reaches the main reflection."""
    rng=np.random.default_rng(SEED_TOUCH)
    for i,(x,y,rad) in enumerate(HATCHES[:3]):
        u,v,h,r,c=s.patch(x,y,rad+.11,rad+.11)
        d=np.sqrt(u*u+v*v)-rad
        a=np.arctan2(v,u)
        pigment=dab(u*2.14+v*.12+.421*i,.8-v*3.+u*.13)
        arc=bell((d-.004)/.014)
        residue=soft((pigment+.25*np.sin(6*a+i)+.15*np.cos(11*a)-.26)*2.)
        c -= .106*residue*arc
        r += .032*residue*arc
        # Bright, scattered edges of scuffed enamel around the unreplaced
        # panels. Keep the new centre free of old compound.
        if i!=NEW_PLATE:
            clean=soft(.43+np.cos(4*a+1.28*i+d*22.))
            c += .198*bell((d+.037)/.011)*(.55+.64*clean)*pigment
            c += .124*bell((d+.011)/.006)*clean*(.64+pigment)
            r -= .041*bell((d+.016)/.007)*clean
            c -= .081*bell(d/.046)*pigment
        for j,(px,py) in enumerate(layout[i][0]):
            if (i,j) not in DRESSED: continue
            u,v,h,r,c=s.patch(px,py,.103,.086)
            w=rng.uniform(.016,.034)
            turn=rng.uniform(-.23,.18)
            drag=dab(3.*u+.15*i-.5*v,6.*v+.2*j-2.*u)
            wipe=bell((u-.017)/w)*bell((v-turn*u)/.012)
            c -= .15*wipe*(.4+1.5*drag)
            r += .027*wipe
            for k in range(rng.integers(1,4)):
                along=bell((u-.025)/rng.uniform(.018,.039))
                delta=v-u*turn+rng.uniform(-.012,.012)
                edge=along*bell(delta/.0028)*(.68+.48*drag)
                c += (.27 if k==0 else -.105)*edge
                r -= .019*edge


def screws(col,mats,layout):
    """Keep the central faces of the shared screws. Add the relieved rim
    there, and complete two smaller circles which have only an outline."""
    rng=np.random.default_rng(SEED)
    batch=Machining()
    def slotted(x,y,a,rad,finish,wear):
        # Raised sides of a milled slot with a dark floor. The two segments
        # are wound counter-clockwise looking down on the wing.
        def point(u,v,z):
            return batch.vertex(x+rad*(u*cos(a)-v*sin(a)),y+rad*(v*cos(a)+u*sin(a)),z)
        for side in (-1,1):
            row=[]
            # On a few repeatedly removed screws the driver has taken
            # the hard corner off the slot, exposing a sliver of steel.
            profile=((.889,.125,.154),(.863,.133,.238),(.809,.17,.319))
            if wear:
                profile=(profile[0],(.863,.15,.201),(.807,.181,.244),
                         (.773,.181+wear,.358))
            for ratio,width,z in profile:
                start=math.asin(width/ratio)
                pts=[point(side*ratio*cos(t),side*ratio*sin(t),z)
                     for t in np.linspace(start,math.pi-start,18)]
                if row:
                    for j in range(len(pts)):
                        k=(j+1)%len(pts)
                        material='coin' if k==0 else finish
                        if wear and k==0 and width>.19:
                            material='turned'
                        batch.face((row[j],row[k],pts[k],pts[j]),material,k!=0)
                row=pts
            batch.face(row,finish)
        batch.face([point(u,v,.142) for u,v in
                    ((-.89,-.14),(.89,-.14),(.89,.14),(-.89,.14))],'bore')
    count=0
    for i,(heads,add) in enumerate(layout):
        for j,(u,v) in enumerate(heads):
            count+=1
            rad=.006 if add else .007
            m='satin' if rng.random()<(.75 if i==NEW_PLATE else .33) else 'dulled'
            if i==0 and j==2: m='coin'
            if (i,j) in ((0,6),(1,2),(2,5)): m='pearl'
            if add:
                slotted(u,v,rng.uniform(0,math.pi),rad,m,WORKED_SLOTS.get((i,j)))
            if (i,j) in DRESSED:
                # Shallow polished runout of the countersink. The inner cut
                # is steep, whereas the alloy runs nearly flush at the edge.
                slope=.089+.018*cos(u*34.+v*27.)
                batch.ring(u,v,rad,(
                    (-1.15,.136 if add else .186,None),(-.84,.313,'satin'),
                    (-.42,.255,'burnish'),(-.27,.131,'coin'),(.18,.112,'bore'),
                    (.36,.184,'key'),(.65,.381,'satin'),(1.01,.395,'burnish'),
                    (1.48,.396-.47*slope,'burnish'),(3.20,.395-slope*2.19,'skived'),
                    (3.72,.395-slope*2.71,'skived'),(4.33,.089,'rolled'),
                    (5.14,-.065,'rolled')),n=36)
            else:
                batch.ring(u,v,rad,(
                    (-1.15,.136 if add else .186,None),(-.91,.265,m),
                    (-.59,.198,m),(-.42,.112,'coin'),(.07,.112,'bore'),
                    (.24,.17,'key'),(.65,.331,'rolled'),(1.53,.218,m),
                    (2.5,-.08,'rolled')),n=24)
    obj=batch.object(col,mats,'Slotted retainers')
    obj['selected heads']=count


def plug_seats(col,mats):
    """Keep both the original 30 mm release and its raised centre slot.
    On the two nearer releases turn a low collar around the dark steel."""
    batch=Machining()
    for i,(x,y,_) in enumerate((HATCHES[2], SMALL_PORTS[2])):
        lip=.48 if i==0 else .334
        batch.ring(x,y,.015,(
            (-1.49,.119,None),(-1.03,.28,'turned'),(-.38,.332,'turned'),
            (.24,.235,'coin'),(.55,.085,'bore'),(1.16,.094,'bore'),
            (1.55,.261,'key'),(2.25,lip,'satin'),(3.07,lip,'burnish'),
            (5.32,.243,'burnish'),(6.33,.163,'rolled'),
            (7.89,-.079,'rolled')),n=PLUG_STEPS)
    batch.object(col,mats,'Release collars')


def crown_material(mats):
    """A convex, turned fastener reflects a small arc of distant sky."""
    mat=mats['burnish'].copy()
    mat.name='FOIL_Domed alloy'
    tree=mat.node_tree
    new,link=tree.nodes.new,tree.links.new
    p=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    mp=p.inputs['Roughness'].links[0].from_node
    mp.inputs['To Min'].default_value=.054
    mp.inputs['To Max'].default_value=.105
    stem=new('ShaderNodeAttribute')
    stem.attribute_name='FOIL_Swage'
    stem.location=(-1100,-240)
    axis=new('ShaderNodeVectorTransform')
    axis.vector_type='VECTOR'
    axis.convert_from='OBJECT'
    axis.convert_to='WORLD'
    axis.location=(-880,-240)
    link(stem.outputs['Vector'],axis.inputs[0])
    geom=new('ShaderNodeNewGeometry')
    geom.location=(-880,-530)
    s=new('ShaderNodeVectorMath')
    s.operation='ADD'
    s.location=(-653,-240)
    link(axis.outputs[0],s.inputs[0])
    link(geom.outputs['Normal'],s.inputs[1])
    n=new('ShaderNodeVectorMath')
    n.operation='NORMALIZE'
    n.location=(-437,-240)
    link(s.outputs[0],n.inputs[0])
    link(n.outputs[0],p.inputs['Normal'])
    link(n.outputs[0],p.inputs['Coat Normal'])
    return mat


def crown_heads(marks,layout,mat):
    """The shared disks all have independent vertices. The recess across
    each head remains flat, so it cuts through the returned sky."""
    small=[(*layout[i][0][j],.006,SWAGE[i]) for i,j in DRESSED if i<2]
    large=[(*HATCHES[2][:2],.015,SWAGE[2]),(*SMALL_PORTS[2][:2],.015,.51)]
    for obj,heads,size in ((bpy.data.objects['FOIL_Slotted retainers'],small,18),
                           (marks['steel'],large,12)):
        mesh=obj.data
        field=mesh.attributes.new('FOIL_Swage','FLOAT_VECTOR','POINT')
        ix=len(mesh.materials)
        mesh.materials.append(mat)
        for face in mesh.polygons:
            if len(face.vertices)!=size or face.normal.z<=0: continue
            for x,y,r,h in heads:
                if math.hypot(face.center.x-x,face.center.y-y)>r: continue
                slope=.002*h/(r*r)
                for k in face.vertices:
                    u,v,_=mesh.vertices[k].co
                    ax,ay=(u-x)*slope,(v-y)*slope
                    # A worn side of the slot has a flatter bevel.
                    if size==18 and face.center.y>y:
                        ax=.31*ax+.023+.013*sin(37*x)
                        ay=.205*ay+.067+.016*sin(46*x+7*y)
                    field.data[k].vector=(ax,ay,0.)
                face.material_index=ix
                break


def dimples(col,mats,shared_dots):
    """The paired rows alongside the walk zone share the old outer seats."""
    batch=Machining()
    rng=np.random.default_rng(SEED+237)
    for i,p in enumerate(shared_dots):
        x,y,_=p.center
        if len(p.vertices)!=8 or not 38.02<x<40.26 or abs(y-3.95)>.05: continue
        worn=min(math.hypot(a-x,b-y) for a,b in DULLED)<.17
        finish='coin' if worn else ('satin' if i%7==3 else 'dulled')
        radius=rng.uniform(.00590,.00621)
        lip=rng.uniform(.311,.427) if not worn else rng.uniform(.218,.26)
        turn='filler' if worn else ('skived' if i%4 in (0,3) else 'rolled')
        batch.ring(x,y,radius,(
            (-2.1,.154,None),(-1.39,.256,finish),(-.87,.222,finish),
            (-.44,.118,'coin'),(.14,.125,'bore'),(.48,.192,'rolled'),
            (.98,lip,'satin'),(1.45,lip-.069,turn),
            (2.45,lip-.241,turn),(3.31,-.087,'rolled')),n=24)
    batch.object(col,mats,'Flush stakes')


def sockets(i,x,y):
    phi=SPANNER_ANGLES[i]
    if phi is None:
        return
    for sign in (-1,1):
        yield x+sign*SPANNER_RAD*cos(phi),y+sign*SPANNER_RAD*sin(phi)


def backplates(s,dab):
    """At extreme foreshortening between the lettering and wing root
    the paint laps onto the smaller inspection plates. Select by station."""
    for i,(x,y,radius) in enumerate(SMALL_PORTS):
        u,v,h,r,c=s.patch(x,y,.26,.26)
        rad=np.sqrt(u*u+v*v)
        d=rad-radius
        edge=bell((d+.002)/.018)
        face=soft(-d/.02)
        c += (.07*sin(i*3.99+.6)-.052)*face - .086*edge
        r += .026*edge+.017*face
        h -= (.000059+.000021*sin(i*1.5))*edge
        h += .000056*face*(.4+np.sin(13*u+4*v+i))
        # From this angle the lip is almost as wide as the fittings.
        # The seal is pinched on the side last pried up. A ring of
        # displaced compound falls just short of the line of the paint.
        angle=np.arctan2(v,u)
        residue=dab(.29*i+v*2.37+u*.44,u*2.5-v*.36+.37*i)
        aid=soft(.28+.673*np.cos(3*angle+i)+.27*np.sin(8*angle-.92*i))
        aprons=bell((d-.006)/.023)*aid
        c -= (.08+.255*residue)*aprons
        r += .045*aprons
        h -= .00015*aprons
        h += (.00025,-.00015,.00018,-.00027,.00016)[i]*clip(1.-(rad/radius)**2)**2
        # A narrow sector has been cleaned right back to the base paint.
        wiped=bell((d+.014)/.011)*soft(.2+np.cos(2.*angle+i*2.03))
        c += wiped*(.15-.09*residue)
        r -= .019*wiped
        # The peg key turns about the centre. Only its initial travel
        # cuts through the dirt near the purchase points.
        if SPANNER_ANGLES[i] is not None:
            t=angle-SPANNER_ANGLES[i]
            scuff=bell((d+.018+.002*np.sin(4*angle))/.0041)
            scuff*=bell((np.sin(t)-.31)/.213)*(.34+residue)
            c -= .428*scuff
            h += .00008*scuff
            r += .077*scuff
        for a,b in sockets(i,x,y):
            # The socket carries a little blackened grease on one side.
            dx=u+(x-a)
            dy=v+(y-b)
            bite=bell(dx/.011)*bell(dy/.010)
            spot=bell((dx-.011)/.021)*bell((dy+.003)/.015)
            c -= .215*bite+.136*spot
            r += .026*bite+.056*spot
            h -= .000076*bite
            stain=bell((dx-.039)/.065)*bell((dy+.005*np.sin(i))/.009)
            c -= stain*(.053+.228*residue)
            r += .038*stain
    # The top edge of the next ring just enters frame below the
    # last walkway dash. Keep the rest of that plate untouched.
    u,v,h,r,c=s.patch(39.8,3.47,.214,.195)
    f=bell((np.hypot(u,v)-.110)/.019)*soft(v/.071)
    h-=f*.000136
    r+=f*.05
    c-=f*(.092+.136*dab(4*u,2*v))


def rolled_joints(col,mats):
    """A pressed radius and occasional exposed metal beside the
    existing upper seals. Retain a slot between the two shoulders."""
    batch=Machining()
    for i,(x,y,r) in enumerate(SMALL_PORTS):
        finish=('key','dulled','satin','key','rolled')[i]
        inner=('primer','key','rolled','primer','key')[i]
        outer=('rubbed','rolled','filler','key','dulled')[i]
        # Shallow bends at a few unclipped portions of the rim.
        z=(.217,.258,.311,.243,.176)[i]
        batch.ring(x,y,r,(
            (-9.7,-.114,None),(-8.2,.044,inner),(-6.81,.151,inner),
            (-5.7,.195,inner),(-4.71,.21,finish),(-3.84,.139,'key'),
            (-3.51,.054,'key')),n=144,
            wear=(((96,108,-8.,-5.,'satin'),),(),(),
                  ((88,98,-7.8,-5.5,'pearl'),),())[i])
        nick=((60,81),(12,29),(128,141),None,None)[i]
        edge=(((5,10,.42,3.,'burnish'),(22,27,.42,3.8,'rolled')),
              ((18,23,.42,3.,'skived'),(29,88,.42,4.,'rubbed')),
              ((109,138,.42,4.1,'rubbed'),(29,41,.42,4.,'satin')),
              ((24,29,.42,3.,'skived'),),())[i]
        batch.ring(x,y,r,(
            (-1.64,.06,None),(-1.11,.168,'key'),(-.36,z,outer),
            (.56,z*.956,outer),(2.11,z*.691,outer),(3.54,z*.46,outer),
            (4.63,.028,outer),(6.14,-.081,outer)),n=144,nick=nick,wear=edge)
        # The socket rims have dissimilar wear, as one peg of the key
        # takes up the force before the other.
        for j,(a,b) in enumerate(sockets(i,x,y)):
            mat='skived' if (i,j) in ((0,0),(1,1),(3,0)) else 'dulled'
            batch.ring(a,b,.004,(
                (-3.98,.115,None),(-1.36,.118,'bore'),(-.81,.165,'bore'),
                (-.34,.245,'satin'),(.37,.286,mat),(1.63,.204,mat),
                (2.71,.136,'rolled'),(4.04,-.095,'rolled')),n=28)
    batch.ring(39.8,3.47,.11,(
        (-8.66,-.06,None),(-7.4,.115,'filler'),(-5.77,.264,'rolled'),
        (-4.41,.189,'primer'),(-3.66,.04,'key')),n=112)
    batch.ring(39.8,3.47,.11,(
        (-1.58,.036,None),(-1.01,.28,'key'),(-.19,.322,'satin'),
        (1.48,.18,'filler'),(3.88,-.07,'rolled')),n=112)
    batch.object(col,mats,'Outer seal returns')


def transverse_returns(batch):
    """Rolled lacquer on the two sides of a 4.2 mm shared skin joint.
    Stop either side of each chordwise seam. A few short sections have
    been dressed flush again. All dimensions on the profile are mm."""
    for x,a,b in ((40.05,3.966,7.934),(40.05,8.057,9.496),
                  (43.28,7.401,7.934),(43.28,8.057,10.20)):
        for side in (1,-1):
            prev=None
            for y in np.linspace(a,b,1+math.ceil((b-a)/.013)):
                z=.133+.042*sin(y*33-.73*x)+.034*sin(17*y+x)+.018*cos(76*y-.094*x)
                z*=min(1.,(y-a)/.034,(b-y)/.034)
                finish='rubbed'
                if side==1 and (5.722<y<5.843 or 6.639<y<6.706 or 7.248<y<7.414):
                    finish='filler'
                elif side<0 and 5.175<y<5.41:
                    finish='filler'
                elif side>0 and (6.197<y<6.276 or 7.022<y<7.181):
                    finish='satin'
                elif side<0 and (5.83<y<5.884 or 8.57<y<8.68):
                    finish='primer'
                section=((1.19,.041,None),(1.86,z+.035,'key'),
                         (2.45,z+.072,finish),(3.4,z+.018,finish),
                         (5.46,z-.094,finish),(7.54,-.09,'rolled'))
                row=[batch.vertex(x+.001*side*dx,y,h) for dx,h,_ in section]
                if prev:
                    for j in range(1,len(row)):
                        q=(prev[j-1],prev[j],row[j],row[j-1])
                        batch.face(q if side==1 else q[::-1],section[j][2],True)
                prev=row


def rail_edges(col,mats):
    """Small radius of pressed paint at the joint below the stencil.
    Taper before the corner and never run over the neighbouring panel."""
    batch=Machining()
    for y in JOINTS:
        near=y==JOINTS[0]
        start=37.98
        end=40.035 if near else 44.56
        n=round((end-start)/.015)
        for side in (-1,1):
            prev=[]
            for i in range(n+1):
                x=start+(end-start)*i/n
                offset=.045*sin(x*16.1)+.016*sin(x*82+.42*side)
                height=.186 if near else .155
                k=min(1., i/2,(n-i)/2)
                top=(height+offset)*k
                section=((1.39,.06,'bore'),(1.93,top,'key'),
                     (2.27,top+.028,'rolled'),(3.18,top+.03,'rolled'),
                     (4.91,.12,'rolled'),(8.7,-.085,'rolled'))
                row=[batch.vertex(x,y+.001*side*dy,z) for dy,z,_ in section]
                if prev:
                    for j in range(1,len(row)):
                        q=(prev[j-1],row[j-1],row[j],prev[j])
                        mat=section[j][2]
                        if near and 39.315<x<39.54 and side<0 and j>2:
                            mat='primer'
                        batch.face(q if side==1 else q[::-1],mat,True)
                prev=row
    transverse_returns(batch)
    batch.object(col,mats,'Feathered paint')


def in_view(x,y):
    left,right,root,tip = MARK_WINDOW
    return left<x<right and root<y<tip


def refit_front(obj):
    """Split the long spans of the original seam where the small radius
    would cut through them. The underside is untouched. Each stroke in
    the common mesh is a separate quad, so splits cannot propagate."""
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    edges=[]
    for face in bm.faces:
        if len(face.verts)!=4 or face.normal.z<=0: continue
        x,y,z=face.calc_center_median()
        if not in_view(x,y): continue
        if .01<x-base.LE(y)<2.10:
            edges.extend(e for e in face.edges if e.calc_length()>.055)
    if edges:
        bmesh.ops.subdivide_edges(bm,edges=edges,cuts=7,use_grid_fill=True)
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()


def seat_markings(objects):
    """Keep all outlines and slots. The shared offsets are designed for a
    long lens. In the near view set the paint to real film thicknesses.
    The top strokes have no vertices shared with the underside.
    """
    for tag in FILM_MM:
        mesh=objects[tag].data
        for p in mesh.polygons:
            x,y,z=p.center
            if p.normal.z<=0 or not in_view(x,y): continue
            if x<base.LE(y)+.012 or x>base.TE(y)-.01: continue
            h=FILM_MM[tag]
            if tag=='steel' and len(p.vertices)==12: h=.159
            for idx in p.vertices:
                v=mesh.vertices[idx].co
                v.z=base.wing(v.x,v.y,d=.001*h).z
        mesh.update()


def ink_ledge(s,dab,reg):
    """Fine raised ridges of paint left by the masking tape. Read the
    perimeter of the existing transfer from its mesh, including the ends
    of the successive strokes. Work in the same lacquer map as the wing."""
    rng=np.random.default_rng(SEED+640)
    occurrences={}
    for face in reg.polygons:
        for e in face.edge_keys:
            occurrences[e]=occurrences.get(e,0)+1
    for (i,j),uses in occurrences.items():
        if uses!=1: continue
        a,b,_=reg.vertices[i].co
        x,y,_=reg.vertices[j].co
        dx,dy=x-a,y-b
        length=math.hypot(dx,dy)
        if length<.0005 or b>9.26: continue
        u,v,h,r,c=s.patch(a,b,abs(dx)+.037,abs(dy)+.037)
        along=(u*dx+v*dy)/length
        across=(v*dx-u*dy)/length
        seal=soft((along+.003)/.006)*soft((length-along+.003)/.006)
        dabs=dab(5.5*(u+a)+2.1*(v+b),5.2*(v+b)-1.8*(u+a))
        raised=bell(across/.0058)*seal
        h += .000028*raised*(.54+.93*dabs)
        r += .026*raised*(.33+1.34*dabs)
        if b<7.89 and rng.random()<.186:
            # The first pull of tape lifts a few small chips inside
            # the letter. The colour shows through the ink only.
            chip=bell((along-.53*length)/.015)*bell(across/.0132)
            cut=soft((dabs+.134*np.sin(along*487)+.02)*2.92)*chip
            c -= .811*cut
            r += .058*cut
    x0,y0,w,ht=base.WING_REG
    # Compound left by the brush at the two corners of the F.
    for side,(x,y) in enumerate(((x0-.5*ht,y0+.68*w/5),
                                  (x0+.064*ht,y0+.16*w/5))):
        u,v,h,r,c=s.patch(x,y,.08,.099)
        stain=bell((u-.008)/.021)*bell(v/.033)
        dabbed=dab(5.8*v+1.12*u,3.72*u-.47*v+.25*side)
        c-=stain*(.19+.67*dabbed)
        r+=.023*stain*(.23+dabbed)


def paint_system(fasteners,layout,reg):
    """Bake the four material channels before generating the small fittings."""
    s=Surface()
    sections(s)
    lacquer(s)
    joints(s)
    dab=rag_pattern()
    panel_edges(s,dab)
    handling(s,dab)
    streaks(s,dab)
    footway(s,dab)
    backplates(s,dab)
    buffing(s,dab)
    press_lines(s,dab)
    formed_edges(s)
    edge_returns(s,dab)
    polish_runs(s,dab)
    lap_polish(s,dab)
    clamp_marks(s,fasteners)
    pull_through(s,fasteners,dab)
    seating(s,dab,layout)
    service_rims(s,dab,layout)
    ink_ledge(s,dab,reg)
    return enamel(s.pack())


def hinge_finish():
    """The two upper panels aft of the F have lost much of their glaze."""
    control,p=private('white','Hinged panels')
    p.inputs['Coat Weight'].default_value=.033
    p.inputs['Coat Roughness'].default_value=.14
    p.inputs['Specular IOR Level'].default_value=.341
    scatter=p.inputs['Roughness'].links[0].from_node
    scatter.inputs['To Min'].default_value=.348
    scatter.inputs['To Max'].default_value=.416
    return control


def build():
    col=bpy.data.collections.new('FOIL')
    bpy.context.scene.collection.children.link(col)
    obj=lambda name:bpy.data.objects[SIDE+name]
    marks={name:obj('Skin.'+name) for name in ('ink','alloy','seam','steel')}
    marks['reg']=obj('WingReg')
    layout=fixings(marks['alloy'].data.polygons)
    coat=paint_system(marks['seam'].data.polygons,layout,marks['reg'].data)
    reg=registration(coat)
    control=hinge_finish()
    faded=stencil()
    seam,p=private('seam','Cold joint')
    p.inputs['Base Color'].default_value=(.24,.27,.305,1.)
    mats=hardware()
    turned=crown_material(mats)
    action=coat.node_tree.animation_data.action
    for m in (*mats.values(),turned):
        p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        loaded_surface(p,action=action)
    rolled_joints(col,mats)
    rail_edges(col,mats)
    seats(col,mats)
    screws(col,mats,layout)
    plug_seats(col,mats)
    dimples(col,mats,[p for p in marks['seam'].data.polygons if p.normal.z>0])

    # Apply the shared edits last. The lower skin retains its
    # original vertex positions, normals and material indices.
    refit_front(marks['seam'])
    seat_markings(marks)
    crown_heads(marks,layout,turned)
    set_registration_normals(marks['reg'])
    for name in ('Ogive','Tip'):
        wing=obj(name)
        upper(wing,coat,lambda f: all(wing.data.vertices[i].co.x>=START_X and
                                      wing.data.vertices[i].co.y>=START_Y for i in f.vertices))
    for name in ('Elevon2','Elevon3'):
        panel=obj(name)
        if abs(panel.location.x-base.WING_HINGE)<.01:
            upper(panel,control,lambda f:True)
    upper(marks['seam'],seam,lambda f: any(abs(f.center.y-y)<.002 for y in COOL_SEAMS))
    worn_ends(marks['ink'],faded)
    upper(marks['reg'],reg,lambda f:True)
