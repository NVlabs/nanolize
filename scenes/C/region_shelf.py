"""High ice on the east side of C's flight corridor. Built entirely in air space.

Knot lists run SOUTH -> NORTH. Each is (position across patch, centre, radius),
in fractions of the half-length and half-height. Positive centre is UP. Locations
are in air metres. To move an encounter in time change c in the particular patch.
The three parts of the build are a density and sunlight solve (bake),
fitting that response to curved shells (contoured_sheet), then checking
other formations along the solar path and packing the corrected maps
(sunlight_transfer). Red holds opacity, green direct light and blue bounce.

For a different camera move the knobs to try first are the anchor c, the
erosion knots and cuts, and carve_pass(). SUN_GAIN sets warm rim intensity.
OUTPUT_GAIN trims both lit and cool faces. No handlers, external textures,
volumes or light sources.
"""
import numpy as np
import bpy
import base
from math import sin, cos, tanh
from dataclasses import dataclass

# Keep a stable per-formation offset so editing one does not re-roll the rest.
SEED = 376301
NORTH, SOUTH, SPUR, HINGE, RIDGE, ARCH = 1, 2, 3, 4, 5, 7
APRON, POCKET, PLUME, LIP = 10, 20, 30, 40
EAVE, FALL = 46, 50
FLANKS, CRESTS, APRONS, POCKETS, FEATHERS, LIPS = 2, 3, 4, 3, 6, 1
ARCHES = 1
QUALITY = 1.0
SUN_GAIN = 0.615
OUTPUT_GAIN = 1.0
DISTORT_Y, DISTORT_Z = 11., 8.

@dataclass
class Ice:
    name: str
    c: int
    x: float
    y: float  # north of aircraft at C frame c
    z: float  # local to BASE_AIR
    length: float  # half length
    height: float  # half height
    depth: float   # half depth
    tau: float
    tilt: float
    knots: tuple
    seed: int
    shear: float = .38
    dip: float = .23
    erosion: float = 1.
    cuts: tuple = ()
    sheets: int = 2
    fine: float = 1.
    def centre(self):
        p=base.encounter(self.c,(self.x,self.y,0))
        return self.x,p.y,self.z+base.sag(self.x,p.y)


def flanks():
    # Shallow underbelly of the first shelf. Gaps are above the lengthwise
    # troughs. Second rests a little lower and closer to the opposite bank.
    return [
        Ice('North',57,1257,-463,-700,1560,197,200,3.3,0.039,
            ((-1,0,-.24),(-.84,.01,.35),(-.67,.15,.45),(-.54,.27,.31),
             (-.42,.22,.61),(-.25,.13,.59),(-.06,.2,.34),(.09,.19,.52),
             (.32,.06,.18),(.5,.08,.43),(.69,.23,.59),(.82,.23,.32),(1,.16,-.4)),
            NORTH,cuts=((-0.19,.48,.074,.28),(.23,.18,.13,.33))),
        Ice('South',155,1380,-682,-644,1280,229,184,3.8,.037,
            ((-1,-.3,-.11),(-.86,-.15,.26),(-.68,.02,.43),(-.56,.14,.61),
             (-.38,.18,.3),(-.27,-.14,.1),(-.18,-.20,.33),(-.045,.03,.55),
             (.15,.12,.51),(.37,.30,.39),(.45,.25,.19),(.68,.15,.289),(.765,.11,.23),
             (.93,.06,-.17),(1,.04,-.32)),
            SOUTH,shear=.48,dip=.27,cuts=((.119,.15,.16,.389),))]

def crests():
    return [
        Ice('West spur',29,782,23,-528,659,118,96,2.65,-.042,
            ((-1,.1,-.28),(-.86,.07,.19),(-.58,.08,.42),(-.31,.09,.35),
             (-.08,.29,.49),(.11,.1,.5),(.37,-.19,.29),(.59,-.18,.48),(.83,.1,.21),(1,0,-.29)),SPUR),
        Ice('High hinge',92,812,-843,-603,761,127,123,2.52,.071,
            ((-1,0,-.3),(-.78,.07,.25),(-.64,.14,.56),(-.38,.02,.62),
             (-.25,-.08,.38),(-.13,-.09,.19),(.24,.11,.29),(.38,.06,.18),
             (.59,.17,.47),(.73,.12,.27),(.94,.2,.03),(1,0,-.21)),HINGE,cuts=((-0.47,.22,.11,.25),)),
        Ice('Backlit ridge',155,919,-1916,-81,653,108,115,1.15,.018,
            ((-1,0,-.38),(-.80,.12,.21),(-.47,.03,.32),(-.34,.20,.66),
             (-.19,.08,.55),(.19,-.16,.14),(.39,-.18,.36),(.68,-.13,.29),(.91,-.27,.11),(1,0,-.28)),
            RIDGE,shear=.51,dip=.02,erosion=.95)]

def ceiling():
    # A last arch north of the two open passages. Only the shaded, torn
    # underside and its reflection are visible from under the ice.
    return [Ice('Early overhang',47,1595,348,-53,1010,132,146,1.31,.058,
                ((-1,0,-.32),(-.71,.08,.33),(-.49,.03,.41),(-.37,-.01,.26),
                 (-.16,-.14,.46),(-.05,.13,.28),(.08,.01,.47),(.35,.04,.23),
                 (.50,.03,.36),(.64,.05,.22),(.75,.13,.49),(1,.28,-.11)),
                ARCH,dip=.04,erosion=1.05)]

def aprons():
    out=[]
    for i,(c,x,y,z,l,h,d,tau,tilt) in enumerate((
        (27,1014,-514,-541,801,76,68,.85,.096),
        (85,1206,-628,-709,571,72,57,1.15,.064),
        (145,909,-630,-620,873,97,85,1.27,.091),
        (173,836,-1534,-383,487,53,54,.83,-.015))):
        knots=((-1,0,-.13),(-.83,.08,.13),(-.57,.09,.24),(-.25,.1,.43),
               (.22,-.12,.32),(.44,-.07,.12),(.76,-.01,.27),(1,.12,-.32))
        out.append(Ice('Apron '+str(i+1),c,x,y,z,l,h,d,tau,tilt,knots,APRON+i,
                       sheets=1,erosion=1.22))
    return out

def shadows():
    # Recesses under the eaves, one with a fork opening downwards.
    out=[]
    for i,(c,x,y,z,l,h,d) in enumerate(((51,1510,-907,-815,690,118,97),
                                         (137,1570,-1840,-707,806,126,106),
                                         (161,1096,-386,-639,506,108,85))):
        knots=((-1,0,-.2),(-.68,-.1,.27),(-.44,.14,.58),(-.31,.21,.28),
               (.15,.01,.45),(.22,-.17,.31),(.48,-.11,.47),(1,.13,-.25))
        out.append(Ice('Undercut '+str(i+1),c,x,y,z,l,h,d,1.61,-.018,knots,POCKET+i,
                       cuts=((.18,-.34,.14,.55),) if i==1 else (),sheets=1))
    return out

def feathers():
    out=[]
    for i,(c,x,y,z,l,h,tau,tilt) in enumerate((
        (12,737,-63,-493,531,64,.51,-.042),
        (66,708,-403,-455,409,49,.53,.021),
        (108,912,-403,-525,477,60,.59,.067),
        (141,830,-1122,-358,547,58,.58,-.045),
        (155,978,-1815,-143,572,55,.47,.051),
        (222,551,-171,-428,537,72,.37,-.026))):
        knots=((-1,.1,-.24),(-.67,.05,.19),(-.45,.19,.21),(-.22,.05,.36),
               (.11,.13,.13),(.22,.09,.25),(.47,-.08,.26),(.87,-.1,.09),(1,.05,-.19))
        out.append(Ice('Cirrus '+str(i+1),c,x,y,z,l,h,h*.75,tau,tilt,knots,PLUME+i,
                       dip=.55 if i==5 else .22,erosion=1.34,sheets=1))
    return out

def lip():
    return [
        Ice('Trailing ice',225,599,214,-704,731,163,102,1.87,.014,
            ((-1,-.4,-.31),(-.78,-.37,.19),(-.67,-.3,.28),(-.35,-.23,.44),(-.11,-.04,.29),
             (.11,.04,.35),(.21,.04,.47),(.39,.21,.5),(.57,.24,.32),(.81,.23,.21),(1,.28,-.19)),
            LIP,dip=.75,erosion=1.23,
            cuts=((-0.352,-.282,.111,.319),(-.663,.061,.052,.236)))]

def loose_ice():
    # Beneath the exposed end of the high ridge. Sun penetrates the
    # upwind knot, slips through a notch and lights a lower, thinner one.
    return [Ice('Spindrift',323,1370,-62,-153,360,109,71,1.76,.057,
                ((-1,-.31,-.4),(-.80,-.19,.16),(-.62,-.16,.10),
                 (-.44,.077,.33),(-.38,.082,.24),(-.25,-.02,.045),
                 (-.17,-.09,.006),(.06,.064,.30),(.206,.11,.49),
                 (.31,.235,.26),(.52,.062,.139),(.63,.08,.256),
                 (.86,.112,.068),(1,-.21,-.3)),
                EAVE,shear=.26,dip=.08,erosion=.94,
                cuts=((.254,-.21,.073,.19),),sheets=2,fine=1.25)]

def tails():
    # Two threads at the base of each generating cell fall out on the
    # southern side. Northings and levels are on the C323 datum.
    return [Ice('Fall '+str(i+1),323,x,y,z,l,h,32,tau,slope,(),FALL+i,
                sheets=1,dip=.14) for i,(x,y,z,l,h,tau,slope) in enumerate((
                (1064,3380,-766,428,89,.135,.244),
                (1221,2156,-618,402,99,.18,.36),
                (963,822,-181,438,103,.175,.274),
                (1340,-219,-209,459,97,.20,.213)))]

# Numerical preparation of the ice. Integrate the optical density of a sheared
# 3D field toward the high eastern sun, then compress it into shallow curved
# layers. These retain parallax at oblique angles but have surface render cost.
F=np.float32

def ease(v):
    x=np.clip(v,0.,1.)
    return x*x*(3-2*x)

def turbulence(rng,dims,lengths,k0,slope=1.82):
    # Isotropic spectral synthesis in physical space. The depth grid has much
    # coarser pitch than the sky plane, so compensate its high frequency loss.
    d,h,w=dims
    a=rng.standard_normal((d,h,w//2+1,2),dtype=F).view(np.complex64)[...,0]
    fz=np.fft.fftfreq(d,d=lengths[0]/d).astype(F)
    fy=np.fft.fftfreq(h,d=lengths[1]/h).astype(F)
    fx=np.fft.rfftfreq(w,d=lengths[2]/w).astype(F)
    planar=fy[None,:,None]**2+fx[None,None,:]**2
    spectrum=(k0*k0+fz[:,None,None]**2+planar)**(-.5*slope)
    if d>1:
        spectrum*=np.power(1+planar/(np.max(abs(fz))**2),.195)
    a*=spectrum
    a[0,0,0]=0.
    arr=np.fft.irfftn(a,s=dims).astype(F)
    return arr*(1./arr.std())

def warp(a,p,q):
    # A curl in the finer structure. Shared across depth, so the filaments
    # remain legible when the sun penetrates a large distance through ice.
    n,h,w=a.shape
    u=np.clip((p+1)*(.5*(w-1)),0,w-1.001)
    v=np.clip((q+1)*(.5*(h-1)),0,h-1.001)
    i=u.astype('int32')
    j=v.astype('int32')
    x=(u-i).astype(F)
    y=(v-j).astype(F)
    ix=(i+j*w).ravel()
    ar=a.reshape(n,-1)
    b=lambda di:np.take(ar,ix+di,axis=1).reshape(a.shape)
    return (b(0)*(1.-x)+b(1)*x)*(1.-y)+(b(w)*(1.-x)+b(w+1)*x)*y

def fallstreaks(k,rng,p,q,t,bend,ripple,grain):
    """An interrupted comb of sinking ice from a generating cell.
    Upstream end turns sharply into the wind. Falling crystals are
    sorted into sheets below it, with their finest tips most dispersed.
    """
    sign=1 if k.seed in (PLUME,PLUME+1,PLUME+3,PLUME+5) else -1
    x=p*sign
    phase=(k.seed*2.33) % 6.28
    z=q-.115*np.sin(3.21*x+phase)-.06*np.cos(5.11*x-.45*q+phase)
    z=z+.033*bend+.013*ripple
    ribbons=np.zeros_like(z)
    for n in range(3+k.seed%4):
        start=rng.uniform(-.91,.05)
        reach=rng.uniform(.34,1.05)
        u=(x-start)/reach
        a=np.maximum(u,0.)
        z0=rng.uniform(.11,.49)
        trail=z0-.985*np.sqrt(a)+.439*a+.12*np.sin(5*a+phase+n)
        width0=rng.uniform(.031,.084)
        width=width0*(.61+.76*ease(1-a)+.63*a*a)
        arc=(z-trail)/width
        opacity=ease(u/.18)*ease((1.-u)/.52)
        ribbons+=np.exp(-arc*arc)*opacity*rng.uniform(.44,.99)
    strands=(ribbons+.038)**.39-.444
    envelope=np.clip(1.-np.abs(t+.007*grain),0.,1.)
    return (strands+.084*grain)*envelope-.16


def dry_air(k,u,v,t,roll,twist,fine):
    """Scallops at the mixing boundary. Opposite banks of the same dry
    slot overlap from the chase camera. Cut a path through both, letting
    the back edge show through the front one as the angle changes.
    Distances along and across the shelf are fractions of its half axes.
    """
    openings = {
        NORTH: ((-.294,-.104,.139,.419,.108,.614),(-.647,.009,.156,.53,-.112,.62)),
        HINGE: ((.549,-.048,.223,.49,.147,.64),(.066,-.19,.162,.41,-.201,.44),
                (-.219,-.265,.137,.322,.088,.52),(-.524,-.186,.134,.242,-.171,.48)),
        SOUTH: ((.485,.019,.050,.247,-.115,.392),(.39,.367,.058,.28,.071,.31),
                (-.504,.185,.068,.245,.081,.32),(.185,.403,.070,.178,.027,.35)),
        RIDGE: ((-.747,-.067,.046,.34,-.121,.47),(.494,-.162,.081,.381,.161,.36)),
        LIP: ((.717,.516,.119,.208,.006,.26),),
    }
    if k.seed not in openings:
        return 0.
    drift = .049 if k.seed==NORTH else .065
    east = u + (.045*roll+.057*twist+.029*fine)*(k.height/k.length)
    up = v + .043*roll - .036*twist + .022*fine
    # A tilted edge of warm dry air at the foot of a generating cell.
    # Lift a few wisps out of the notch and leave one hooked lower arm.
    loss = 0.
    for px,pz,rx,rz,shear,amount in openings[k.seed]:
        a = (east-px+shear*(up-pz)+t*drift)/rx
        b = (up-pz+.104*t)/rz
        loss += amount*ease(1.32-.72*a*a-.63*b*b)
    return loss


def side_light(density,k,dx):
    """Sky seen from within the shaded layers, rising over the west edge.
    March two upward rays back to front, separately from the high sun.
    Even in the deep umbra one can see sky past a neighbouring fold.
    """
    n,h,w=density.shape
    light=np.zeros_like(density)
    for slope,weight in ((.69,.38),(1.78,.62)):
        rise=max(1,round((slope-k.dip)*dx*(h-1)/(2*k.height)))
        slew=round(-k.shear*dx*(w-1)/(2*k.length))
        optical=np.zeros((h,w),dtype=F)
        scale=(1.+slope*slope)**.5
        for j in range(n):
            if j:
                optical=np.roll(optical+.5*density[j-1],(-rise,-slew),(0,1))
                optical[-rise:]=0.
                if slew<0: optical[:,:-slew]=0.
                optical+=.5*density[j]
            light[j]+=weight*np.exp(-optical*(.81*scale))
    return light


def crystals(k):
    """Optically thin fallout with a steep initial fall and a swept-out
    lower edge. The ribbons spread into the dry air, leaving gaps between
    them. Work in metres across the flow for different sized generating
    cells. At this depth, single scattering dominates.
    """
    rng=np.random.default_rng(SEED+k.seed)
    h,w=192,608
    p=np.linspace(-1.,1.,w,dtype=F)[None,:]
    q=np.linspace(-1.,1.,h,dtype=F)[:,None]
    def sheet(scale,stretch):
        return turbulence(rng,(1,h,w),(1,2.,2*k.length/k.height/stretch),scale,1.92)[0]
    roll=sheet(1.22,1.92)
    billow=sheet(2.43,2.61)
    speck=sheet(6.7,1.76)
    phase=k.seed*2.741
    level=q+.103*roll+.054*billow+.016*speck+.11*np.cos(6.45*p+phase)
    veil=np.zeros_like(roll)
    for index in range(2):
        head=rng.uniform(.651,.865)
        span=rng.uniform(1.42,1.755)
        t=(head-p)/span
        travel=ease(t)
        bend=(np.sqrt(np.maximum(.0,t))-t)*rng.uniform(.72,1.33)
        centre=.20-index*.298-bend+travel*(.172+.15*index)
        breadth=rng.uniform(.106,.178)*(.72+.73*travel+.23*roll)
        # Tiny density variations split the broad veil into fines.
        r=(level-centre)/np.maximum(.056,breadth)
        fibres=.60+.4*np.cos(6.53*r+billow+.17*speck)
        envelope=ease(t/.101)*ease((1.-t)/.655)
        veil+=envelope*np.exp(-.74*r*r)*(.57+.43*fibres)
    # Short fallout from detached parcels at other levels. Separate
    # centres, lengths and widths keep them from becoming a comb.
    for i in range(3):
        y=rng.uniform(-.7,.7)
        z=rng.uniform(.294,.565) if i==1 else rng.uniform(-.66,-.41)
        a=(p-y+.03*roll)/rng.uniform(.082,.29)
        b=(level-z+.114*a)/rng.uniform(.074,.138)
        veil+=rng.uniform(.48,.84)*np.exp(-a*a-b*b)
    opacity=k.tau*veil*ease(.679+.258*roll+.235*billow+.174*speck)
    opacity*=ease((.99-np.abs(p))/.194)*ease((.99-np.abs(q))/.28)
    # The last suspended crystals over the slot get more direct light
    # than those still in shade below the parent formation.
    lit=.68+.17*ease(1.-p)+.073*roll+.047*speck
    fill=.34+.36*ease(.65+.32*q-.21*billow)
    return opacity,np.clip(lit,.0,1.),fill,opacity*(.19*roll),0.


def bake(k):
    if k.seed>=FALL:
        yield crystals(k)
        return
    rng=np.random.default_rng(SEED+k.seed)
    w=32*int(min(1248,k.length*1.22)*k.fine*QUALITY/32.)
    h=16*int(min(320,k.height*1.89)*k.fine*QUALITY/16.)
    n=24 if k.sheets>1 else 12
    p=np.linspace(-1,1,w,dtype=F)[None,None,:]
    q=np.linspace(-1,1,h,dtype=F)[None,:,None]
    t=np.linspace(-1,1,n,dtype=F)[:,None,None]
    knot,centre,r=np.array(k.knots).T
    # shear tears through the cloud on the smaller scales, varying the
    # separation of the two lobes with depth.
    s=(n,h,w)
    l=k.length/k.height
    thickness=k.depth/k.height
    def stream(freq,stretch):
        return turbulence(rng,(1,h,w),(1,2,2*l/stretch),freq,1.90)
    def eddy(freq,stretch,slope=1.9):
        return turbulence(rng,s,(2*thickness,2,2*l/stretch),freq,slope)
    # Larger eddies gather at the shear layer, finer ones turn along the flow.
    # Different parts of the shelf are at different stages of break up.
    main=k.seed in (NORTH,SOUTH)
    crest=k.seed in (SPUR,HINGE,RIDGE,EAVE)
    flat=k.seed in (NORTH,RIDGE,ARCH)
    thin=k.name.startswith('Apron')
    cirrus=k.name.startswith('Cirrus')
    stretch={NORTH:1.9,ARCH:3.9,SOUTH:2.93,SPUR:2.51,HINGE:1.56,RIDGE:2.8,LIP:2.04}.get(
        k.seed,6.6 if cirrus else (4.25 if thin else 2.14))
    roll=stream(1.02,stretch)
    twist=stream(1.9,stretch)
    fine=stream(6.,1.25)
    u=p+(.082*roll+.04*twist+.016*fine)/l
    v=q+(.047*twist-.024*roll+.009*fine)
    # The three trailing folds are drawn across the shorter axes of the
    # northern face. Their windward edges are steeper than their wakes.
    if k.seed==NORTH:
        for position,lean,width,weight in ((-.55,.17,.046,.13),(-.29,-.18,.067,.192),
                                           (.66,.26,.051,.09)):
            v-=weight*np.exp(-((u-position+lean*q)/width)**2)
    if cirrus or thin:
        u=u+v/l*(1.42 if cirrus else -.50)
        v=v+.087*np.sin(4.1*p+k.seed+q*.72)-.05*np.cos(8.2*p-k.seed)
    if k.seed in (SPUR,HINGE,LIP):
        v=v+.065*np.sin(6.34*u+q+k.seed)-.095*np.cos(3.84*u-k.seed)
    r=np.interp(u,knot,r).astype(F)
    centre=np.interp(u,knot,centre).astype(F)
    sway=.116*stream(1.64,stretch)
    shape=r-((v-centre)**2+(.87*t+sway)**2+.014)**.5
    for px,qx,a,b in k.cuts:
        dx=(u-px)/a
        dy=(v-qx)/b
        # The open saddle in the south is cut through the thickest part,
        # above the point where the wing correction dies away.
        strength=.685 if k.seed==SOUTH else .56
        shape-=strength*ease(1.41-.29*(dx+.64*dy)**2-.34*dy**2)
    # The cap shears flat above an overhanging ledge. Below, the lee side
    # becomes scalloped and wisps escape through the hanging veils.
    if k.seed==SOUTH:
        # Lift only the sunny lip of the southern ice, let the rest shear
        # away. Lower where the dust seam clears the elevon.
        edge=.37-.11*u+.071*roll-.105*t+.046*twist
        edge+=.19*np.exp(-((u+.48)/.15)**2)
        # Each of the three small folds breaks differently through the
        # planed cap. The middle one turns back toward the updraft.
        edge+=.165*np.exp(-((u-.526+.035*v)/.046)**2)
        edge+=.264*np.exp(-((u-.442-.024*v)/.035)**2)
        edge+=.123*np.exp(-((u-.319+.084*v)/.032)**2)
        shape=np.minimum(shape,(edge-q)*1.22)
    if k.seed==RIDGE:
        # The outlying end curling over the dust. Two uneven turrets
        # leaning away from a shallow shelf.
        shape+=.238*np.exp(-((u+.841+.041*v)/.070)**2-((v-.29)/.314)**2)
        shape+=.182*np.exp(-((u-.587-.051*v)/.062)**2-((v-.088)/.286)**2)
    if flat:
        top=.61+.09*roll-.18*u-.17*t+.04*fine
        shape=np.minimum(shape,(top-q)*1.27)
    bulk=eddy(.87,stretch,2.31)
    grain=eddy(3.6,stretch,2.03)
    field=(.149*bulk+.078*grain)
    if flat: field*=1.-.59*ease((q-.25)*2.)
    if k.seed==HINGE: field+=.020*bulk
    if main or crest:
        # A low, dense core in the stronger updrafts survives the dry air.
        field+=.072*ease((r-.15)/.28)*(1.-.48*q)
    if thin or cirrus:
        field+=.035*roll
        field+=.077*np.sin((p*2.5+q*10.1+twist*.27)*2)*(1.-ease((p+.7)/1.4))
    if main or crest or k.seed==LIP:
        # Filamentary falls give way to rounded lobes where the last warm
        # cores push the upper edge into drier air. Concentrate the folds
        # of the adjoining cells at the boundary between them.
        cells=eddy(1.96,1.33,2.51)
        field+=.068*(.77-np.abs(cells+.21*roll))*ease(.65+q)

    field=warp(field,p+(twist*.053+fine*.021)/l,q+.031*roll+.014*fine)
    if k.seed in (NORTH,SOUTH,RIDGE,SPUR,HINGE,LIP):
        # The turbulent interface gathers into smaller nearly isotropic
        # tufts where it turns over, and into long fibres in the flatter air.
        tuft=stream(3.22,1.23)
        field+=.042*tuft*ease(.44+.32*roll+.61*q)
    shape+=field*k.erosion
    shape-=dry_air(k,u,v,t,roll,twist,fine)
    if k.seed==SOUTH:
        # Spilt ice from the updraught. A shallow layer of grains blowing
        # over the ragged crenellations, thinnest between the two heads.
        # Shear two streams through different depths of the cloud.
        plume=ease((p-.155)*10.)*ease((.672-p)*11.)
        flow=.031*twist+.021*roll+.011*fine
        bridge=q-.451+.62*(p-.414)+flow
        fold=q-.544+.29*(p-.365)+flow+.028*np.sin(p*27.+1.)
        top=np.maximum(.058-.16*((fold/.075)**2+((t-.16)/.244)**2),
                       .083-.18*((bridge/.117)**2+((t+.26)/.213)**2))
        shape=np.maximum(shape,top+.041*grain+.027*roll-.42*(1.-plume))
        # Dry slot separating the northern end from the first flank.
        # Only drifting fragments persist beyond the eave.
        shape-=.355*ease((p-.604+.032*roll+.024*twist)/.183)
    if cirrus:
        strands=fallstreaks(k,rng,p,q,t,twist,fine,grain)
        # Low-density hooks beneath the parent patch. Keep the bright head.
        if k.seed==PLUME+5:
            # The reverse angle sees this long thin arm against the slate.
            # Open a few holes as the last line of falling ice evaporates.
            strands-=.15*ease(.49+.52*roll+.22*fine)*ease(.57-1.3*q)
        shape=np.maximum(shape*.89-.024,strands-.101)
    if thin:
        strands=fallstreaks(k,rng,p,q,t,twist,fine,grain)
        shape=np.maximum(shape,strands-.21)
    fade=ease((.997-np.abs(p))/.126)*ease((.991-np.abs(q))/.234)*ease((1.-np.abs(t))/.35)
    # Compressed ice on the sunny face and wisps thinning on the lee.
    fringe=ease((shape+.115)/.41)
    dense=ease((shape+.001)/.232)
    density=fade*(.91*dense+.09*fringe)*F((5.75 if k.sheets>1 else 3.1)*k.tau/n)
    # Trace from x-high toward x-low in planes, translating the solar column
    # according to the sheared patch basis. Integrate blue bounce separately.
    sun=base.SUN_VECTOR
    dx=2*k.depth/(n-1)
    shift_y=int(round((sun.y/sun.x+k.shear)*dx*(w-1)/(2*k.length)))
    shift_z=int(round(((sun.z-k.tilt*sun.y)/sun.x+k.dip)*dx*(h-1)/(2*k.height)))
    def shifted(a,mid=False):
        iz,iy=(shift_z//2,shift_y//2) if mid else (shift_z,shift_y)
        shifted=np.roll(a,(-iz,-iy),(0,1))
        if iz: shifted[-iz:]=0.
        if iy: shifted[:,-iy:]=0.
        return shifted
    optical=np.zeros((h,w),dtype=F)
    light=np.zeros_like(density)
    fac=(1./sun.x)/(1.+k.dip**2+k.shear**2)**.5
    skylight=np.zeros_like(density)
    for j in reversed(range(n)):
        # Simpson-like quadrature along the solar ray. Keep a
        # distinct sky term using the upward path, including on the lee side.
        if j<n-1:
            half=.5*shifted(density[j]+density[j+1],True)
            optical=shifted(optical+.25*fac*density[j+1])+fac*(.5*half+.25*density[j])
        vertical=np.cumsum(density[j,::-1,:],axis=0)[::-1] * ((k.height/h)/(k.depth/n))
        skylight[j]=np.exp(-vertical*.68)
        light[j]=.76*np.exp(-optical*1.63-vertical*.35)+.24*np.exp(-optical*.51-vertical*.18)
    sculpt=main or crest or k.seed==LIP
    if sculpt:
        west=side_light(density,k,dx)
    for group in range(k.sheets):
        lo=n*group//k.sheets
        hi=n*(group+1)//k.sheets
        m=np.s_[lo:hi]
        trans=np.exp(-np.cumsum(density[m],axis=0))
        wt=-np.diff(trans,axis=0,prepend=np.ones((1,h,w),dtype=F))
        opacity=1-trans[-1]
        # The last bits of ice outside the bank are usually too thin to
        # hold the same white as their parent. A wider footprint here
        # avoids isolated opaque flecks flashing against slate water.
        if k.seed in (NORTH,HINGE,SOUTH,LIP):
            patch=blur(opacity,(max(2,round(h*8/k.height)),max(2,round(w*11/k.length))))
            dilution=.21+.79*ease(patch/.34)
            if k.seed==SOUTH:
                # The bright distal cap sits over a thin blue hollow.
                # Its lee wall is washed out below the light, drawn into
                # a short fork of shadow above the outboard control.
                lean=p[0]+.55+.074*(q[0]-.5)+.014*twist[0]
                line=q[0]-.481+.055*roll[0]+.028*fine[0]+.021*twist[0]
                pocket=ease(1.24-.54*(lean/.127)**2-.87*(line/.183)**2)
                dilution*=1.-.69*pocket
            opacity*=dilution
            wt*=dilution[None,:,:]
        direct=(wt*light[m]).sum(axis=0)/(opacity+1e-6)
        if main or crest:
            # Small structures on the fainter sidewalls catch light
            # diffused out of the adjacent bright peaks. Their recesses
            # have a cooler response than the direct sunward face.
            pooled=blur(direct*opacity,(9,6))/(.23+blur(opacity,(9,6)))
            direct=.83*direct+.17*pooled
        # Use the first moment of the visible scatter for parallax.
        centre_x=(wt*t[m]).sum(axis=0)
        # Lateral diffusion into thin edges. Use different paths for direct
        # and diffuse light so the shadow pockets retain a blue shoulder.
        skylit=(wt*skylight[m]).sum(axis=0)/(opacity+1e-6)
        ambient=(.45*ease(q[0]*.55+.49)+.24*(1.-blur(opacity,(6,4)))+.31*skylit)
        if sculpt:
            side=(wt*west[m]).sum(axis=0)/(opacity+1e-6)
            ambient=.55*ambient+.41*side+.07*skylit
            # A narrow all-ice rim is most luminous where light has
            # actually made it through the cell. Keep shade off the rim
            # where another cloud occludes it (sunlight_transfer).
            rim=ease((direct-.08)*1.83)*ease((opacity-.036)*4.2)
            direct=np.clip(direct*(1.+.185*rim),0.,1.)
            if k.seed==SOUTH:
                direct*=1.-.53*pocket
                ambient*=1.-.18*pocket
        yield opacity,direct,ambient,centre_x,float(t[m].mean())

def field_image(name,op,lit,fill):
    h,w=op.shape
    buf=np.ones((h,w,4),dtype=F)
    buf[:,:,0]=op
    buf[:,:,1]=lit
    buf[:,:,2]=fill
    image=bpy.data.images.new(name,width=w,height=h,alpha=False,float_buffer=False,is_data=True)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(buf.ravel())
    image.update()
    image.pack()
    return image


def wind(ob,k):
    """Fall speed and vertical wind shear within the fast translating air.

    Use a differential velocity, not a second copy of the aircraft track.
    Falling tails open toward the south. The upwind ends stay tied to
    their generating cells. The thick bases keep their original positions.
    """
    if not (k.seed>=FALL or PLUME<=k.seed<PLUME+6 or k.seed==LIP):
        return
    me=ob.data
    xyz=np.empty((len(me.vertices),3),dtype=F)
    me.vertices.foreach_get('co',xyz.ravel())
    # Follow the very same point in the density field as the mesh bends.
    rest=me.attributes.new('SHELF_Still','FLOAT_VECTOR','POINT')
    rest.data.foreach_set('vector',xyz.ravel())
    cx,cy,cz=k.centre()
    p=(xyz[:,1]-cy)/k.length
    q=(xyz[:,2]-cz-k.tilt*(xyz[:,1]-cy))/k.height
    eddy=np.sin(3.83*p+1.43*q+k.seed*.78)
    second=np.cos(1.28*p-2.75*q+1.74*k.seed)
    if k.seed>=FALL:
        trail=ease(.58-.54*p-.16*q)
        rate=trail*(3.75+.83*eddy+.52*second)
        sink=trail*(.82+.19*second)
        centre=(44,143,174,193)[k.seed-FALL]
    elif k.seed==LIP:
        # Through the shoulder shot only a little of the shredded edge
        # drifts below the dense core.
        trail=ease(.1-.89*q+.24*eddy)
        rate=trail*(1.65+.61*second)
        sink=trail*(.41+.18*eddy)
        centre=k.c
    else:
        trail=ease(.43-.47*q+.16*second)
        rate=.81+trail*(2.67+.73*eddy)
        sink=trail*(.44+.17*second)
        centre=k.c
    duration=24.
    velocity=np.stack((-.28*rate+.18*eddy*trail,-rate,-sink),axis=1)
    low,high=base.AIR_BOX['SHELF']
    margin=np.maximum(0.,np.minimum(xyz-low,high-xyz)-.02)
    delta=np.clip(velocity*duration,-margin,margin)
    ob.shape_key_add(name='SHELF_Rest',from_mix=False)
    shear=ob.shape_key_add(name='SHELF_Slip',from_mix=False)
    shear.slider_min=-1.
    shear.data.foreach_set('co',(xyz+delta).astype(F).ravel())
    keys=me.shape_keys
    keys.name=ob.name+'_shear'
    for c in (-48,552):
        shear.value=(c-centre)/(base.FPS*duration)
        shear.keyframe_insert('value',frame=c)
    base.linear(keys)
    base.flight_keys(keys).name=ob.name+'_drift'


def evaporate(tree,node,depth,k):
    """Loose hooks fade at different rates at the downwind boundary."""
    stages={PLUME+1:(32,66,102,.38), PLUME+3:(132,165,196,.48),
            PLUME+5:(166,205,245,.29)}
    if k.seed not in stages:
        return depth
    start,mid,end,last=stages[k.seed]
    mix=node('Math',118,583,depth,1.,operation='MULTIPLY',
             label='Ice fraction',use_clamp=True)[0]
    frac=mix.node.inputs[1]
    for c,value in ((start,1.),(mid,.56+.44*last),(end,last)):
        frac.default_value=value
        frac.keyframe_insert('default_value',frame=c)
    base.flight_keys(tree).name='SHELF_Evaporation_'+str(k.seed)
    return mix


def ice_material(k,image):
    m=bpy.data.materials.new('SHELF_EMIT_'+image.name[6:])
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    tree=m.node_tree
    tree.nodes.clear()
    def node(kind,x,y,*args,**kw):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        for key,v in kw.items(): setattr(n,key,v)
        for i,v in enumerate(args):
            if v is None:continue
            if hasattr(v,'node'): tree.links.new(v,n.inputs[i])
            else:n.inputs[i].default_value=v
        return n.outputs
    # Fine swirls anchored to the ice. Break the straight interpolation
    # between optical depth samples, especially around the facing edge.
    def vec(op,x,y,a,b):
        return node('VectorMath',x,y,a,b,operation=op)[0]
    def math(op,x,y,a,b):
        return node('Math',x,y,a,b,operation=op)[0]
    tc=node('TexCoord',-2400,100)
    scale=(.91,.46 if k.sheets==2 else .171,1.52)
    point=tc['Object']
    if k.seed>=FALL or PLUME<=k.seed<PLUME+6 or k.seed==LIP:
        point=node('Attribute',-2410,-231,attribute_name='SHELF_Still')['Vector']
    world=vec('MULTIPLY',-2190,10,point,scale)
    small=node('TexNoise',-1980,-90,world,None,.062,5.85,.615,2.05,None,None,.34)
    curl=vec('SUBTRACT',-1720,-44,small['Color'],(.5,.5,.5))
    dp=vec('MULTIPLY',-1530,-41,curl,(DISTORT_Y/k.length,DISTORT_Z/k.height,0.))
    # Even under strong distortion alpha reaches zero before the edge.
    offset=vec('SUBTRACT',-2220,488,tc['UV'],(.5,.5,0.))
    edge=vec('MULTIPLY',-2030,488,offset,offset)
    taper=vec('MULTIPLY',-1830,548,edge,(4.,4.,4.))
    weight=vec('SUBTRACT',-1630,548,(1.,1.,1.),taper)
    dp=vec('MULTIPLY',-1430,478,weight,dp)
    uv=vec('ADD',-1250,314,tc['UV'],dp)
    tex=node('TexImage',-1060,150,uv,image=image,interpolation='Linear',extension='CLIP',
             label='Opacity / Sun / Sky')
    depth,sunlight,ambient=node('SeparateRGB',-790,150,tex[0])
    # Turbulence seen against blue is concentrated at the margin.
    ripple=math('SUBTRACT',-1340,-399,small[0],.5)
    phase=math('MULTIPLY',-1138,-434,ripple,2.75)
    tx=math('MULTIPLY',-730,495,math('SUBTRACT',-925,500,1.,depth),depth)
    depth=math('ADD',-330,608,depth,math('MULTIPLY',-520,505,tx,phase))
    depth=evaporate(tree,node,depth,k)
    glare=math('ADD',-811,-246,1.,math('MULTIPLY',-975,-151,ripple,1.15))
    sunlight=math('MULTIPLY',-536,225,sunlight,glare)
    incoming=node('NewGeometry',-1240,-734)['Incoming']
    sun=node('VectorMath',-978,-734,incoming,tuple(-base.SUN_VECTOR),operation='DOT_PRODUCT')[1]
    forward=node('MapRange',-729,-510,sun,-.35,.66,.82,1.11,interpolation_type='SMOOTHSTEP')[0]
    sunlight=math('MULTIPLY',-263,320,sunlight,forward)
    sunlight.node.use_clamp=True
    gain=SUN_GAIN
    if k.name.startswith('Undercut'): gain*=.52
    if k.dip>.5: gain*=.75
    if k.sheets==1: gain*=.65
    if k.name.startswith('Cirrus'): gain*=1.18
    if k.seed==ARCH: gain*=.91
    # The low side sees warm haze to the east, the deeper undercuts
    # mainly see a reflection of the blue sea.
    return_light={SOUTH:(.165,.216,.312,1),SPUR:(.155,.209,.297,1),
                  RIDGE:(.165,.218,.315,1),HINGE:(.132,.201,.321,1)}
    fill=node('MixRGB',-406,-51,ambient,(.033,.052,.092,1),
              return_light.get(k.seed,(.128,.202,.32,1)))[0]
    direct=node('MixRGB',-20,160,sunlight,fill,(gain*.97,gain,gain*1.09,1),label='Sunlit rim')[0]
    # Atmospheric perspective must not reset at intervening wisps.
    ray_length=node('CameraData',-405,-457)['View Distance']
    veil=node('MapRange',-170,-377,ray_length,580.,3050.,.0,.125)[0]
    cooled=node('MixRGB',190,137,veil,direct,(.24,.331,.49,1))[0]
    ice=node('Emission',402,80,cooled,OUTPUT_GAIN,label='Ice radiance')[0]
    tr=node('BsdfTransparent',402,275)[0]
    mix=node('MixShader',640,351,depth,tr,ice)[0]
    node('OutputMaterial',843,351,mix)
    return m

def blur(a,box):
    for ax,k in enumerate(box):
        if k<1:continue
        a=np.swapaxes(a,ax,0)
        a=np.pad(a,((k+1,k),(0,0)),mode='edge').cumsum(axis=0)
        a=(a[2*k+1:]-a[:-2*k-1])/(2*k+1)
        a=np.swapaxes(a,0,ax)
    return a

def sweep(k,p,q):
    """Bend the flanks into the east. The last lip crosses our path obliquely."""
    if k.seed==NORTH: return -174*p+18*q, 22*cos(3.42*p)
    if k.seed==SOUTH: return -108*p+43*cos(3.6*p)+8*q, -31*cos(5*p)
    if k.seed==SPUR: return -51*p+20*q, -17*cos(p*4.4)
    if k.seed==HINGE: return -45*p+18*q, -24*sin(5*p)
    if k.seed==LIP:return 169*p+28*sin(2.7*p)+(40.+5.*p)*q, 21*sin(4.58*p)
    if k.seed==APRON+2:return 49*p+20*q, 13*sin(3.34*p)
    if k.seed==EAVE:return 74*p+19*q, 11*sin(4.67*p+.18)
    if k.seed>=FALL:
        return 34*p+14*sin(p*3.6+k.seed)+11*q, 8*sin(4.51*p+k.seed)+3.7*cos(6.85*p-q)
    if k.seed==PLUME+3:return -31*sin(4.1*p+.2)-17*p+9*q, -17*cos(p*6+1.7)+11*sin(2*p+.32)
    if k.seed==PLUME+5:
        return 36*p+20*q, 15*sin(4*p)+7.8*sin(7.7*p+.68)-3.7*cos(16*p-1.66)
    return 0.,0.

def carve_pass(k,y,q):
    # Two descending steps. A trough between them opens to the east past
    # the elevon, then turns up again just before the far tip breaks off.
    def smooth(a):
        a=max(0.,min(1.,a))
        return a*a*(3.-2.*a)
    if k.seed==NORTH:
        trough=smooth((y-2030.)/575.)*smooth((3510.-y)/660.)
        return -78.*smooth((3290.-y)/808.)-76.*trough
    if k.seed==SOUTH:
        # Curl the lower fibres back up into the shelf away from the
        # northeast line of sight. Plane the highest points separately.
        tip=151.*smooth((1470.-y)/970.)*smooth((.46-q)/1.07)
        tip+=33.*smooth((1280.-y)/460.)*(.67-.33*q)
        cap=46.*smooth((q-.3)/.6)*smooth((y-1520.)/610.)
        return -32.+49.*smooth((y-1500.)/720.)+tip-cap
    if k.seed==APRON+2:
        return -46.*smooth((y-2140.)/408.)
    # Shear the lower strays up with the tip, leaving the reverse view blue.
    if k.seed==APRON+3:
        return 18.*smooth((655.-y)/395.)
    if k.seed==POCKET+1:
        return 42.*smooth((1030.-y)/395.)
    return 0.

def cropped_faces(k,op,rows,cols):
    """Omit empty space on either side of the fractured lip. Allow the
    entire range of UV motion plus two texels for interpolation at the rim."""
    h,w=op.shape
    area=np.pad((op>0.).astype('int32'),((1,0),(1,0))).cumsum(0).cumsum(1)
    def edges(n,dim,margin):
        a=np.linspace(0,dim,n+1)
        return (np.maximum(0,np.floor(a[:-1]-margin*dim-2)).astype(int),
                np.minimum(dim,np.ceil(a[1:]+margin*dim+2)).astype(int))
    x0,x1=edges(cols,w,.5*DISTORT_Y/k.length)
    y0,y1=edges(rows,h,.5*DISTORT_Z/k.height)
    strips=area[y1,:]-area[y0,:]
    occupied=strips[:,x1]>strips[:,x0]
    j,i=np.nonzero(occupied)
    a=j*(cols+1)+i
    return np.stack((a,a+cols+1,a+cols+2,a+1),axis=-1)

def resample(image,height,width,mid=False):
    """Bilinear resample over a regular grid."""
    for n in (width,height):
        x=np.linspace(0,image.shape[1]-1,n+int(mid),dtype=F)
        if mid: x=(x[1:]+x[:-1])*.5
        i=np.minimum(x.astype(int),image.shape[1]-2)
        a=(x-i).astype(F)
        image=(image[:,i]*(1-a)+image[:,i+1]*a).T
    return image

def sunlight_transfer(patches):
    # The eastern lip of one formation can shade a lower one to the west.
    # Trace backward through other layers at the mesh pitch. A broad kernel
    # approximates the forward lobe from crystals between these patches.
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    sun=base.SUN_VECTOR
    pt,tri,owner,absorption=[],[],[],[]
    for ob,k,rows,cols,verts,faces,op,lit,fill in patches:
        h,w=op.shape
        filt=blur(op,(round(h*6/k.height),round(w*6/k.length)))
        centres=resample(filt,rows,cols,mid=True).ravel()
        addresses=faces[:,0]
        indices=addresses-addresses//(cols+1)
        absorption.extend(centres[indices])
        owner.extend([k.seed]*len(faces))
        tri.extend((faces+len(pt)).tolist())
        pt.extend(verts)
    bvh=BVHTree.FromPolygons(pt,tri,all_triangles=False)
    for ob,k,rows,cols,verts,faces,op,lit,fill in patches:
        grid=np.zeros(len(verts),dtype=F)
        for i,v in enumerate(verts):
            p=Vector(v)
            transmission=1.
            for _ in range(13):
                p,_,idx,_=bvh.ray_cast(p+.12*sun,sun)
                if p is None: break
                if owner[idx]!=k.seed:
                    transmission*=1.-.91*absorption[idx]
            grid[i]=1.-transmission
        occ=resample(blur(grid.reshape(rows+1,cols+1),(1,1)),*op.shape)
        lit*=1.-.68*occ
        fill*=1.-.24*occ
        image=field_image(ob.name,op,lit,fill)
        ob.data.materials.append(ice_material(k,image))

def contoured_sheet(col,k,index,op,lit,fill,moment,x_avg):
    name='SHELF_'+k.name+'.'+str(index)
    h,w=op.shape
    rows,cols=max(6,int(k.height/8)),int(k.length/9)
    rows=min(rows,26)
    xc,yc,zc=k.centre()
    grid=(max(4,int(h/7)),max(8,int(w*34/k.length)))
    d=blur(moment-op*x_avg,grid)/(.22+blur(op,grid))
    lo,hi=base.AIR_BOX['SHELF']
    # Ease the large northern belly up over a wider height interval.
    # A tight turn here folds the most oblique S2 rays back into the ice.
    floor=150. if k.seed==NORTH else 58.
    vertices=[]
    uv=[]
    for j in range(rows+1):
        q=2*j/rows-1
        for i in range(cols+1):
            p=2*i/cols-1
            offset=d[round((h-1)*j/rows),round((w-1)*i/cols)]
            dx=k.depth*(x_avg+.45*offset+.11*sin(3.9*p+.83*k.seed+q*.78))
            reach,lift=sweep(k,p,q)
            x=xc+dx+reach
            y=yc+p*k.length-k.shear*dx
            z=zc+lift+q*k.height+k.tilt*(y-yc)-k.dip*dx
            # Meet the undulation of the adjacent ice along the shelf.
            z+=.043*(base.shelf_phase(x,y)-base.shelf_phase(xc,yc)-(y-yc)-.31*(x-xc))
            z+=carve_pass(k,y,q)
            if z < lo[2]+floor: z=lo[2]+floor+floor*tanh((z-lo[2]-floor)/floor)
            if z > hi[2]-44: z=hi[2]-44+44*tanh((z-hi[2]+44)/44)
            # Seen from the northeast in S4 the underside of the lip
            # recedes rapidly. Keep even its thin shreds facing the camera.
            if k.seed==LIP: x+=.104*(z-zc)
            vertices.append((x,y,z))
            uv.append((i/cols,j/rows))
    faces=cropped_faces(k,op,rows,cols)
    coords=np.asarray(uv,dtype=F)[faces.ravel()]
    keep,indices=np.unique(faces,return_inverse=True)
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([vertices[i] for i in keep],[],indices.reshape(-1,4).tolist())
    mesh.update()
    uv_layer=mesh.uv_layers.new(name='SHELF_Projection')
    uv_layer.data.foreach_set('uv',coords.ravel())
    ob=bpy.data.objects.new(name,mesh)
    col.objects.link(ob)
    ob.parent=base.air()
    ob.visible_shadow=False
    ob.visible_diffuse=False
    ob.visible_volume_scatter=False
    wind(ob,k)
    return ob,k,rows,cols,vertices,faces,op,lit,fill

def build():
    col=bpy.data.collections.new('SHELF')
    bpy.context.scene.collection.children.link(col)
    patches=[]
    for parts,count in ((ceiling,ARCHES),(flanks,FLANKS),(crests,CRESTS),
                        (aprons,APRONS),(shadows,POCKETS),(feathers,FEATHERS),(lip,LIPS),
                        (loose_ice,1),(tails,4)):
        for k in parts()[:count]:
            for i,data in enumerate(bake(k)):
                patches.append(contoured_sheet(col,k,i,*data))
    sunlight_transfer(patches)
