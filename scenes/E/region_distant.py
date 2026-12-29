"""Two banks of congestus over the Adrar, built in metres at C2.

The functions _crowns and _turrets define the profile of each bank.
Use _relief and _gusts to change local formations without re-seeding
the larger updrafts. The last trails of moisture live in _streaks.
Each thermal takes a centre and radius in fractions of the
FAR plan radii and the height above the condensation level. Its power
sets water content, lean tilts the updraft, children break the outline.
The two entries in a pair are always the west and north banks.

Growth creates and erodes a density field. _surface extracts the outer
quads while _integrate bakes optical depth and access to sky and to the
solar quadrant. The shader interpolates these estimates by view angle.
The density grid stays in memory only during the build.
The shared E_Field and the real Sun control the changing light. _airflow
keys a slight roll on top of E_Earth's much larger movement.
"""

from math import cos, sin, tau, sqrt, exp

import bpy
import numpy as np

import base


PREFIX = 'DISTANT_'
SEEDS = (18016, 24692)
DETAIL_SEEDS = (492, 1037)
FLOW_SEEDS = (7703, 957)
FLOW_SECONDS = (79., 60.)
N_ROLLS = 12
STEPS = (71., 39.)                # grid spacing in metres
MAX_FACES = (55000, 204000)
CLOSEST_SHOTS = ('S2', 'S3')
DT = np.float32

# Named forms on each bank, before the generational buds. The three
# cooler turrets have power under .55. Each occluding fold has a lip.
COUNTS = {
    'convergence': (1,1), 'skirt': (1,1), 'rent': (1,1),
    'crown': (2,3), 'turret': (4,5), 'displaced': (1,1),
    'overhang': (0,1), 'parted apex': (0,1),
    'shred': (6,6), 'dissolving': (3,3), 'filament': (2,2),
    'knot': (2,2), 'gully': (1,2), 'lip': (1,2), 'bite': (1,1),
    'return': (2,4), 'scud': (1,3), 'curl': (2,2),
    'wisp': (2,4), 'cleft': (2,4), 'streamer': (2,4)
}

# Optical parameters. For a match to the near head adjust IVORY_GAIN.
# COLOUR_RANGE is a response to E_Field.Crown, never a clock of its own.
IVORY_GAIN = 1.325
COLOUR_RANGE = (.075, .34)
BLUE_GREY = (.65, .744, .858, 1.)
IVORY = (1., .818, .572, 1.)
PATH_SCALE = .56
PATH_STEPS = (36.,73.,112.,155.,203.,259.,326.,407.,504.,631.,788.,990.,1210.)
GAP_LENGTH = 151.                 # optical coupling across shallow folds in m


def _middle(sid):
    return base.seconds(sid,(base.FRAMES[sid]+1)*.5)


def _ramp(a,b,x):
    u=np.clip((x-a)/(b-a),0.,1.)
    return u*u*(3.-2.*u)


def _sample(a,xyz):
    """Trilinear, clamped. Our density array storage order is z y x."""
    x,y,z=xyz
    z0,y0,x0=a.shape
    x=np.clip(x,0.,x0-1.001)
    y=np.clip(y,0.,y0-1.001)
    z=np.clip(z,0.,z0-1.001)
    i=x.astype(np.int32)
    j=y.astype(np.int32)
    k=z.astype(np.int32)
    x=x-i.astype(DT)
    y=y-j.astype(DT)
    z=z-k.astype(DT)
    start=(k*y0+j)*x0+i
    b=a.ravel()
    def row(n): return b[n]*(1.-x)+b[n+1]*x
    def plane(n): return row(n)*(1.-y)+row(n+x0)*y
    return plane(start)*(1.-z)+plane(start+x0*y0)*z


def _turbulence(shape,rng,scale):
    """Separable interpolation of a grid of pressure fluctuations."""
    cells=[int(2+(s-1)/scale)+1 for s in shape]
    f=rng.standard_normal(tuple(cells),dtype=DT)
    for dim,n in enumerate(shape):
        a=np.arange(n,dtype=DT)/scale
        i=a.astype(np.int32)
        w=(a-i.astype(DT)).reshape(tuple(n if k==dim else 1 for k in range(3)))
        w=w*w*(3.-2.*w)
        f=np.take(f,i,axis=dim)*(1.-w)+np.take(f,i+1,axis=dim)*w
    return f


class Growth:
    """Public offsets and radii here are fractions of rx, ry and top-base."""
    def __init__(self,idx):
        self.id=idx
        self.x,self.y,self.b,self.t,rx,ry=base.FAR[idx]
        self.extent=np.array((rx,ry,self.t-self.b),dtype=DT)
        self.step=STEPS[idx]
        self.rng=np.random.default_rng(SEEDS[idx])
        self.corner=-self.extent*(1.045,1.045,.05)
        self.corner=self.corner.astype(DT)
        n=np.ceil((self.extent*(1.05,1.05,1.22)-self.corner)/self.step).astype(int)+1
        self.axis=tuple(np.arange(u,dtype=DT)*self.step+p for u,p in zip(n,self.corner))
        self.sdf=np.full(tuple(n[::-1]),-1200.,DT)
        self.vigour=np.zeros_like(self.sdf)
        self.tags={}
        self.knots=[]

    def thermal(self,name,centre,radius,power=1.,lean=(0.,0.),children=0,cut=False):
        """A rising thermal spreads around the cap and draws up its sides.
        Small buds leave the parent in several *groups*, carried by that flow.
        """
        self.tags[name]=self.tags.get(name,0)+1
        c=np.array(centre,dtype=DT)*self.extent
        r=np.array(radius,dtype=DT)*self.extent
        self._bud(c,r,power,lean,cut)
        if not children: return
        rand=self.rng.uniform
        a0=rand(0,tau)
        for i in range(children):
            a=a0+tau*(i+rand(-.38,.38))/children
            h=rand(-.54,.98)
            vec=np.array([cos(a)*sqrt(1-h*h)+lean[0]*h,
                          sin(a)*sqrt(1-h*h)+lean[1]*h,h])
            p=c+r*vec*rand(.77,1.045)
            size=rand(.22,.50)*r**.62*r.mean()**.38*rand(.75,1.23,3)
            self._bud(p,size,power*rand(.74,1.05),lean,cut)
            for _ in range(self.rng.integers(3,7)):
                rad=size*rand(.28,.64)*rand(.72,1.3,3)
                v=self.rng.normal(0,1,3)
                v[2]+=.45
                v/=np.linalg.norm(v)
                self._bud(p+v*size*rand(.72,1.08),rad,power*rand(.60,1.),lean,cut)

    def _bud(self,c,r,power,lean,cut):
        low,high=np.array(c)-r*1.5-130,np.array(c)+r*1.5+130
        xs,ys,zs=[slice(*np.searchsorted(v,[a,b])) for v,a,b in zip(self.axis,low,high)]
        loc=zs,ys,xs
        x,y,z=[(v[u]-p)/size for v,u,p,size in zip(self.axis,(xs,ys,zs),c,r)]
        if not x.size*y.size*z.size: return
        z=z[:,None,None]
        y=y[None,:,None]
        r2=((x-lean[0]*z)**2+(y-lean[1]*z)**2)/(1.+.21*np.clip(z,-1.,1.))**2+z*z
        d=(1.-np.sqrt(r2))*float(r.min()**.67*r.mean()**.33)
        a=self.sdf[loc]
        v=self.vigour[loc]
        if cut:
            np.minimum(a,-d,out=a)
        else:
            # Small soft join. Keep moisture on both sides of a merger.
            band=min(108.,.34*float(r.min()))
            u=np.clip(.5+.5*(d-a)/band,0.,1.)
            v+=u*(power-v)
            a+=u*(d-a)+band*u*(1.-u)

    def erode(self):
        """Warp the updrafts, then let the small evaporation fronts bite in."""
        t=self.step
        def noise(k): return _turbulence(self.sdf.shape,self.rng,k/t)
        z,y,x=np.ogrid[tuple(slice(n) for n in self.sdf.shape)]
        q=[u.astype(DT)+(noise(774.)*128.+noise(306.)*73.+noise(135.)*38.)/t for u in (x,y,z)]
        d=_sample(self.sdf,q)
        v=_sample(self.vigour,q)
        # Dry intrusions left between each little companion and its parent.
        # Carve in the same warped coordinates as the condensate.
        gap=np.full_like(d,1.e5)
        for centre,radius in self.knots:
            r=np.zeros_like(d)
            for axis in range(3):
                u=((.42*q[axis]+.58*(x,y,z)[axis])*t+self.corner[axis])/self.extent[axis]
                r+=((u-centre[axis])/radius[axis])**2
            channel=(abs(np.sqrt(r)-1.48)*float((self.extent*radius).min())-
                    self.step*2.55)
            np.minimum(gap,channel,out=gap)
        del q
        xx,yy,zz=[u/r for u,r in zip(self.axis,self.extent)]
        xx=xx[None,None,:]
        yy=yy[None,:,None]
        zz=zz[:,None,None]
        # Young caps are full and rounded. Ragged dry edges lose moisture.
        dry=1.-_ramp(.23,.94,v)
        wav=noise(515.)*83.+noise(199.)*58.+noise(94.)*36.+noise(52.)*19.
        d+=wav*(.94+dry*.50)
        d-=dry*62.+42.
        np.minimum(d,gap+.27*wav,out=d)
        # Feather into the condensation level and respect the allotted reach.
        np.minimum(d,(1.-np.sqrt(xx*xx+yy*yy))*self.extent[0]+.48*wav,out=d)
        np.minimum(d,(zz-.012)*self.extent[2]+wav*.36,out=d)
        np.minimum(d,(1.19-zz)*self.extent[2]+wav*.32,out=d)
        d[:,[0,-1],:]=-180.
        d[:,:,[0,-1]]=-180.
        d[[0,-1],:,:]=-180.
        # Roll off sub-cell folds before extracting the contour.
        smooth=d
        for ax in range(3):
            smooth=.25*(np.roll(smooth,1,axis=ax)+np.roll(smooth,-1,axis=ax))+smooth*.50
        self.sdf=d+.23*(smooth-d)
        self.vigour=v*_ramp(.0,.204,zz)
        self.vigour*=.83+.17*_ramp(-130.,90.,wav)


def _stem(g):
    if g.id==0:
        g.thermal('convergence',(-.222,.014,.272),(.416,.49,.301),.86,(-.24,.16),10)
        g.thermal('eastward drift',(.138,.052,.175),(.31,.36,.165),.52,(.26,0),6)
    else:
        g.thermal('convergence',(-.176,.00,.285),(.398,.533,.314),.91,(.2,-.18),9)
        g.thermal('branch',(.265,.07,.241),(.312,.409,.231),.74,(.25,.05),8)


def _crowns(g):
    if g.id==0:
        g.thermal('crown',(-.362,.022,.677),(.207,.228,.245),1.,(-.19,.07),9)
        g.thermal('crown',(-.082,-.094,.484),(.175,.304,.182),.9,(.37,.04),7)
    else:
        # Each cluster is separated in depth. Coolest and highest on the left.
        g.thermal('crown',(-.282,.041,.706),(.228,.27,.248),1.,(-.05,-.25),10)
        g.thermal('crown',(-.012,-.178,.531),(.148,.248,.196),.95,(.24,.16),9)
        g.thermal('crown',(.424,.041,.602),(.220,.241,.197),.98,(.23,-.1),7)


def _turrets(g):
    if g.id==0:
        g.thermal('turret',(-.604,.062,.518),(.132,.23,.214),.76,(-.24,.07),6)
        g.thermal('turret',(-.208,-.339,.404),(.113,.154,.226),.75,(-.24,-.21),6)
        g.thermal('turret',(.305,.144,.275),(.108,.253,.202),.51,(.18,-.06),6)
        g.thermal('turret',(.581,.057,.173),(.133,.238,.142),.42,(-.36,.1),6)
        g.thermal('displaced',(-.411,.042,.911),(.107,.13,.119),1.,(.34,.13),5)
    else:
        g.thermal('turret',(-.506,-.169,.529),(.14,.174,.25),.73,(-.1,.28),7)
        g.thermal('turret',(-.137,-.348,.443),(.193,.184,.203),.71,(-.27,.15),6)
        g.thermal('turret',(.293,.139,.509),(.154,.178,.175),.9,(.38,.08),5)
        g.thermal('turret',(.529,-.082,.335),(.19,.225,.26),.79,(.08,-.15),7)
        g.thermal('turret',(-.679,.03,.219),(.125,.202,.161),.44,(-.12,.04),7)
        g.thermal('displaced',(.546,.078,.736),(.14,.13,.13),.99,(.14,-.22),6)
        g.thermal('overhang',(-.459,-.054,.765),(.17,.177,.137),.8,(-.27,.23),6)
        g.thermal('parted apex',(-.20,.022,.932),(.085,.125,.118),.87,(.36,.07),5)


def _shreds(g):
    rags=(
        ((-.51,-.34,.51),(-.04,-.34,.35),(.18,-.12,.42),(-.67,-.21,.38),(.42,-.19,.19),(-.32,-.34,.715)),
        ((-.487,-.349,.62),(-.23,-.413,.69),(.24,-.31,.31),(.509,-.18,.57),(.595,.064,.474),(-.723,-.239,.221))
    )
    rand=g.rng.uniform
    for i,p in enumerate(rags[g.id]):
        g.thermal('shred',p,rand(.061,.135,3),rand(.28,.59),(rand(-.68,.41),-.29),5)
    tails=(
        (((-.563,-.322,.446),(.183,.089,.059)),((.632,-.157,.164),(.204,.077,.049))),
        (((-.599,-.216,.590),(.155,.075,.043)),((.464,-.244,.431),(.135,.116,.052)))
    )
    for p,r in tails[g.id]:
        g.thermal('filament',p,r,.357,(.72,.24),7)


def _skirt(g):
    g.thermal('skirt',(-.027,.01,.081),(.782,.405,.082),.36,(-.03,.05),13)
    for c,r in (((-.486,-.38,.128),(.266,.191,.102)),
                ((-.005,-.55,.096),(.215,.146,.089)),
                ((.529,-.253,.119),(.192,.178,.089))):
        g.thermal('dissolving',c,r,.42,(-.55,.27),6)
    g.thermal('rent',(-.24,-.539,.117),(.099,.191,.258),cut=True)


def _companions(g):
    for p,r in (
        (((-.816,-.238,.164),(.087,.094,.087)),((.744,.25,.177),(.191,.097,.087))),
        (((-.828,-.298,.163),(.109,.107,.085)),((.761,.18,.15),(.167,.161,.155)))
    )[g.id]:
        g.thermal('knot',p,r,.677 if p[0]>0 else .572,(-.49 if g.id else -.71,.15),7)
        g.knots.append((p,r))


def _channels(g):
    """Shade in the longer rills is from their own roofs."""
    if g.id==0:
        slots=(((-.095,-.306,.563),(.09,.209,.423),(.41,.07)),)
        bite=((-0.519,-.183,.674),(.121,.103,.065))
    else:
        slots=(((-.086,-.324,.621),(.083,.135,.257),(-.51,.1)),
               ((.361,-.103,.582),(.087,.188,.232),(-.12,.21)))
        bite=((.686,-.14,.542),(.152,.138,.084))
    for c,r,lean in slots:
        g.thermal('gully',c,r,lean=lean,cut=True)
        g.thermal('lip',(c[0]-.074,c[1]-.052,c[2]-.204),(.15,.124,.075),.58,(-.4,.05),6)
    g.thermal('bite',*bite,cut=True)


def _relief(g):
    """Small updrafts pinned to the faces, with their own seed so their
    profiles can be adjusted independently of the wide rolls."""
    rng=g.rng
    g.rng=np.random.default_rng(DETAIL_SEEDS[g.id])
    if g.id==0:
        g.thermal('dry tuft',(.707,.234,.218),(.056,.089,.069),.622,(-.51,.16),6)
    else:
        g.thermal('east lift',(.415,.048,.733),(.082,.129,.109),.82,(-.09,.22),7)
        g.thermal('east lift',(.495,-.1,.628),(.101,.127,.096),.82,(.22,-.05),7)
        g.thermal('east lift',(.665,-.021,.448),(.122,.136,.103),.72,(.09,-.16),7)
        g.thermal('slot',(.227,-.089,.647),(.063,.263,.168),1.,(-.65,.08),4,True)
        g.thermal('fringe',(.561,.063,.531),(.078,.15,.18),.78,(-.09,.3),5)
        g.thermal('fringe',(.541,-.103,.813),(.054,.088,.078),.78,(.019,-.12),6)
        # Dry incursions into the shaded summit and the hanging foot
        g.thermal('dry edge',(-.308,-.049,.977),(.047,.34,.117),1.,(-.38,-.16),6,True)
        g.thermal('dry edge',(.167,-.079,.063),(.084,.55,.072),1.,(-.55,-.12),6,True)
        g.thermal('dry edge',(-.481,-.243,.221),(.101,.176,.074),1.,(-.29,.12),4,True)
        g.thermal('spill',(-.448,-.24,.721),(.11,.146,.113),.67,(-.16,.53),7)
        g.thermal('spill',(-.563,-.241,.686),(.121,.107,.092),.61,(-.16,.53),7)
    g.rng=rng


def _gusts(g):
    """Return curls, bits of scud and remnants of sheared-off updraughts.

    Preserve the larger growth's random stream so all the earlier features
    keep their shape and their places relative to the wing and near head.
    """
    old=g.rng
    g.rng=np.random.default_rng((31160,8249)[g.id])
    if g.id:
        # The lower eastern spur turns towards the lens. The last two
        # lobes spill across each other just above the condensation level.
        g.thermal('return',(.596,-.31,.379),(.144,.142,.119),.75,(.46,.12),6)
        g.thermal('return',(.74,-.365,.273),(.167,.156,.131),.716,(-.31,.27),8)
        g.thermal('scud',(.808,-.281,.241),(.136,.112,.089),.638,(.12,-.48),5)
        g.thermal('scud',(.472,-.527,.218),(.096,.124,.097),.57,(-.39,-.29),7)
        # A rising, split tongue and a bite out of its upper fold.
        g.thermal('return',(.121,-.485,.543),(.113,.15,.116),.73,(.32,.36),7)
        g.thermal('cleft',(.162,-.505,.605),(.055,.124,.039),1.,(.33,.25),3,True)
        g.thermal('return',(-.301,-.257,.743),(.112,.119,.086),.779,(-.31,.18),6)
        g.thermal('cleft',(-.29,-.209,.764),(.056,.133,.052),1.,(-.67,.3),3,True)
        # The active tip must hold up as it passes from ivory to grey.
        g.thermal('curl',(.574,-.081,.736),(.108,.122,.09),.91,(-.36,.23),7)
        g.thermal('curl',(.6,-.017,.706),(.088,.097,.074),.832,(.49,.13),5)
        g.thermal('cleft',(.687,-.105,.688),(.053,.065,.038),1.,(-.33,-.11),4,True)
        # Horizontal filaments drawn out from the cooler western folds.
        g.thermal('wisp',(-.594,-.237,.776),(.149,.092,.057),.397,(.58,-.35),8)
        g.thermal('wisp',(-.636,-.228,.74),(.131,.087,.054),.319,(-.72,.2),6)
        g.thermal('wisp',(-.693,-.264,.444),(.138,.076,.068),.38,(-.84,.25),7)
        g.thermal('scud',(-.69,-.452,.283),(.104,.076,.087),.592,(-.53,.36),6)
        g.thermal('wisp',(.484,-.157,.588),(.147,.13,.061),.511,(-.58,.21),7)
        g.thermal('cleft',(-.37,-.413,.169),(.122,.267,.102),1.,(-.4,.27),4,True)
    else:
        # A crest blowing out westwards opposite a long trailing stair of
        # weak thermals, with a dry notch under the uppermost step.
        g.thermal('curl',(-.516,.047,.85),(.129,.137,.081),.646,(-.34,.41),7)
        g.thermal('wisp',(-.588,-.066,.782),(.132,.114,.063),.365,(-.65,-.26),6)
        g.thermal('return',(-.334,-.312,.694),(.109,.127,.123),.873,(.46,.19),8)
        g.thermal('cleft',(-.372,-.355,.649),(.124,.146,.078),1.,(.75,-.21),4,True)
        g.thermal('return',(.193,-.201,.366),(.118,.145,.15),.72,(-.62,.13),6)
        g.thermal('scud',(.539,-.276,.207),(.155,.131,.107),.58,(.62,.24),6)
        g.thermal('wisp',(-.693,-.252,.467),(.116,.098,.07),.37,(-.54,.18),6)
        g.thermal('curl',(-.447,.058,.923),(.089,.098,.078),.845,(.47,.22),7)
        g.thermal('cleft',(-.471,-.166,.843),(.072,.105,.062),1.,(-.49,-.13),4,True)
    g.rng=old


def _streaks(g):
    """Shallow trails of moisture spilling downwind over the drier edge.

    These use the same three-dimensional density and the same sky integral
    as the larger thermals. Avoid shrinking them in the main erosion pass
    by adding the sheared air to the eroded field before integration.
    """
    rng=np.random.default_rng(4613+g.id)
    def trail(start,end,sag,radius,power):
        a,b=np.array([start,end],DT)*g.extent
        # The uncompressed northern updraught is slightly taller.
        if g.id:
            a[2]*=1.1
            b[2]*=1.1
        span=b-a
        box=np.array([radius*1.7,radius*3.,radius*2.2+abs(sag)])
        xyz=[slice(*np.searchsorted(axis,[lo,hi])) for axis,lo,hi in
             zip(g.axis,np.minimum(a,b)-box,np.maximum(a,b)+box)]
        x,y,z=[axis[indices] for axis,indices in zip(g.axis,xyz)]
        t=np.clip((x-a[0])/span[0],0.,1.)
        u=a[1]+t*span[1]+.36*sag*np.sin(5.*t)
        h=a[2]+t*span[2]+4.*sag*t*(1.-t)
        dy=(y[None,:,None]-u)/1.88
        dz=z[:,None,None]-h
        dx=x-(a[0]+span[0]*t)
        region=tuple(xyz[::-1])
        shape=g.sdf[region].shape
        def wind(k): return _turbulence(shape,rng,k/g.step)
        shear=wind(247.)*.28+wind(126.)*.23+wind(69.)*.17
        r=radius*(1.-.415*t+shear)
        d=r-np.sqrt(dy*dy+dz*dz+dx*dx)
        crossed=d>g.sdf[region]
        # Dry air at the end of the filament lets the sand shine through.
        g.vigour[region]=np.where(crossed,power*np.clip(1.-.22*t+.19*shear,0.,1.17),g.vigour[region])
        np.maximum(g.sdf[region],d,out=g.sdf[region])
        g.tags['streamer']=g.tags.get('streamer',0)+1
    if g.id:
        trail((-.513,-.219,.748),(-.857,-.292,.691),-48.,171.,.471)
        trail((-.589,-.26,.693),(-.793,-.351,.642),36.,114.,.439)
        trail((-.505,-.21,.461),(-.834,-.391,.44),-102.,154.,.461)
        trail((.513,-.177,.666),(.171,-.219,.592),-137.,126.,.464)
    else:
        trail((-.391,-.136,.826),(-.784,-.133,.77),-101.,228.,.413)
        trail((-.55,-.19,.535),(-.887,-.18,.487),119.,194.,.394)
    # The dual grid requires an unbroken band of clear air on the boundary.
    g.sdf[:,[0,-1],:]=-180.
    g.sdf[:,:,[0,-1]]=-180.


def _grow(idx):
    g=Growth(idx)
    _stem(g)
    _crowns(g)
    _turrets(g)
    _shreds(g)
    _skirt(g)
    _companions(g)
    _channels(g)
    _relief(g)
    _gusts(g)
    g.erode()
    _streaks(g)
    return g


def _condition(d):
    """Resolve crossing ambiguities before extraction.

    Four crossings on the same grid face make four quads share an edge.
    Two diagonally opposed samples alone inside a cube pinch at a point.
    Flip the sample nearest zero. Work on the outer envelope only,
    leaving the original turbulence grid untouched.
    """
    p=d.ravel()
    _,y,x=d.shape
    stride=(1,x,x*y)
    # A cube intersected by the surface has at least one changing edge.
    mask=p>0.
    cells=np.zeros(mask.shape,bool)
    for n,i in enumerate(stride):
        j,k=stride[(n+1)%3],stride[(n+2)%3]
        q=np.flatnonzero(mask[i:]!=mask[:-i]).astype(np.int32)
        for v in (0,j,k,j+k):
            cells[q-v]=True
    ids=np.flatnonzero(cells).astype(np.int32)
    corners=np.array([0,1,x,x+1,x*y,x*y+1,x*y+x,x*y+x+1],np.int32)
    for _ in range(12):
        changes=0
        for n,i in enumerate(stride):
            j=stride[(n+1)%3]
            a=ids[(mask[ids]!=mask[ids+i]) & (mask[ids]!=mask[ids+j]) &
                  (mask[ids]==mask[ids+i+j])]
            if not len(a): continue
            q=a[:,None]+np.array([0,i,j,i+j],np.int32)
            q=q[np.arange(len(q)),np.argmin(abs(p[q]),axis=1)]
            # Keep a finite distance from zero to avoid collapsed corners.
            p[q]=np.where(mask[q],-.019,.019)
            mask[q]=~mask[q]
            changes+=len(a)
        case=np.zeros(ids.shape,np.uint8)
        for n,c in enumerate(corners):
            case|=mask[ids+c].astype(np.uint8)<<n
        for n in range(4):
            code=(1<<n)|(1<<(7-n))
            a=ids[(case==code)|(case==255-code)]
            if not len(a): continue
            q=a[:,None]+corners[[n,7-n]]
            q=q[np.arange(len(q)),np.argmin(abs(p[q]),axis=1)]
            p[q]=np.where(mask[q],-.019,.019)
            mask[q]=~mask[q]
            changes+=len(a)
        if changes==0: break


def _net(d):
    """Dual grid. One vertex in each active cell, one quad across each crossing.
    Regularization towards the cell centre keeps cusps from pinching.
    """
    _,ny,nx=d.shape
    strides=np.array([1,nx,nx*ny],np.int32)
    p=d.ravel()
    inside=p>0.
    polys=[]
    crossings=[]
    for a,h in enumerate(strides):
        start=np.flatnonzero(inside[h:]!=inside[:-h]).astype(np.int32)
        j,k=strides[(a+1)%3],strides[(a+2)%3]
        order=np.array([0,-j,-j-k,-k],np.int32)
        corners=start[:,None]+order
        # Interior to exterior travels toward positive h.
        corners[~inside[start]]=corners[~inside[start],::-1]
        polys.append(corners)
        q=np.array((start%nx,(start//nx)%ny,start//(nx*ny)),DT).T
        q[:,a]+=p[start]/(p[start]-p[start+h])
        crossings.append(q)
    faces=np.concatenate(polys)
    edge=np.concatenate(crossings)
    active=np.zeros(p.shape,np.int32)
    active[faces]=1
    ids=np.flatnonzero(active)
    active[ids]=np.arange(len(ids),dtype=np.int32)
    faces=active[faces]
    count=np.bincount(faces.ravel())
    xyz=np.array((ids%nx,(ids//nx)%ny,ids//(nx*ny)),DT).T+.5
    for i in range(3):
        q=np.bincount(faces.ravel(),weights=edge[:,i].repeat(4))
        xyz[:,i]=xyz[:,i]*.075+.925*q/count
    return xyz,faces


def _depth(g,moisture,dx,dy):
    """Water path to sky along one direction with slopes dx,dy from vertical.
    Interpolation at each layer gives a gently widening cone of acceptance.
    """
    f=np.empty_like(moisture)
    step=g.step*sqrt(1.+dx*dx+dy*dy)
    total=np.zeros(moisture.shape[1:],DT)
    for k in reversed(range(len(f))):
        sheet=moisture[k]*step
        f[k]=total+.5*sheet
        total+=sheet
        if dx:
            side=np.roll(total,-1 if dx>0 else 1,axis=1)
            side[:,-1 if dx>0 else 0]=0.
            total=total*(1.-abs(dx))+side*abs(dx)
        if dy:
            side=np.roll(total,-1 if dy>0 else 1,axis=0)
            side[-1 if dy>0 else 0]=0.
            total=total*(1.-abs(dy))+side*abs(dy)
    return f


def _bounce(g,fog,key):
    """Part of the direct return opens adjacent folds. Propagate from
    droplets, attenuating in water and much less across the air gaps.
    The sweep stores the incident light, not a new layer for Cycles.
    """
    tau=np.exp((-g.step/151.)*fog)
    source=key*(1.-tau)
    tau*=exp(-g.step/1730.)
    fill=np.zeros_like(fog)
    for axis in (0,1,2):
        passing=np.ascontiguousarray(np.moveaxis(tau,axis,0))
        emit=np.ascontiguousarray(np.moveaxis(source,axis,0))
        irradiance=np.empty_like(passing)
        incoming=np.zeros_like(passing[0])
        for k in range(len(passing)):
            irradiance[k]=incoming
            incoming*=passing[k]
            incoming+=emit[k]
        incoming.fill(0.)
        for k in reversed(range(len(passing))):
            irradiance[k]+=incoming
            incoming*=passing[k]
            incoming+=emit[k]
        fill+=np.moveaxis(irradiance,0,axis)
    return fill*(1./6.)


def _irradiance(g,fog):
    """Short penetration for the first scatter. Wider diffusion at depth.
    Cool sky fill is integrated from the hemisphere, with a brighter east.
    """
    ray=base.SUN_RAY
    sun=_depth(g,fog,ray.x/ray.z,ray.y/ray.z)
    # Short ballistic penetration at the tip of a fresh billow, then
    # a broad return that survives below the next fold.
    scatter=.62*np.exp(-sun/39.)+.30*np.exp(-sun/149.)+.08*np.exp(-sun/446.)
    hemi=.122*np.exp(-sun/446.)+.086*np.exp(-sun/102.)
    for u,v,w in ((.0,.0,.154),(.86,.41,.075),(.68,-.86,.134),
                  (-.14,-.86,.094),(-.88,-.19,.057),(-.43,.75,.054)):
        depth=_depth(g,fog,u,v)
        hemi+=w*np.exp(-depth/175.)
    # Raking light from the large open sky to the east. Sweep from
    # +x instead of +z so the long lateral paths are well resolved.
    side=fog.transpose(2,1,0).copy()
    for elev,slope,w in ((.40,-.54,.147),(.21,.34,.077)):
        depth=_depth(g,side,elev,slope).transpose(2,1,0)
        hemi+=w*np.exp(-depth/186.)
    indirect=_bounce(g,fog,scatter)
    scatter=.86*scatter+.41*indirect
    hemi=.967*hemi+.123*indirect
    return scatter,hemi,sun


def _integrate(g,v,hull):
    """Approximate the escaping path through each parcel over a small
    cone of view directions. Preserve tenuous fringes ahead of dense folds.
    """
    t=g.step
    d=g.sdf
    fog=_ramp(-12.,155.,d)*np.minimum(g.vigour,1.)**1.73
    # Isolated parcels bordering dry air on all sides evaporate first.
    body=fog
    for lag in (1,2):
        for ax in range(3):
            body=.50*body+.25*(np.roll(body,lag,axis=ax)+np.roll(body,-lag,axis=ax))
    # Some of the water at the edge of a convective cell is still
    # mixing. Keep a small diffuse fringe on both sides of the boundary.
    fog+=.158*(body-fog)
    fog*=.52+.48*_ramp(.014,.19,body)
    del body
    scatter,sky,sunpath=_irradiance(g,fog)
    # The aircraft moves ~60 km between the panorama and the final hold.
    # A tuft which is thin end-on can have a very long optical path seen
    # broadside. Bake the escaping light towards the three sectors the
    # aircraft crosses. Runtime interpolation is by viewing angle only.
    pts=v.T
    nearby=np.zeros(len(v),DT)
    for axis in range(3):
        offset=np.zeros((3,1),DT)
        offset[axis]=112./t
        nearby+=_sample(fog,pts+offset)+_sample(fog,pts-offset)
    def sector(sid,width):
        centre=base.at_time(base.geo(g.x,g.y,g.b),_middle(sid))
        view=pts*t+g.corner[:,None]+np.asarray(centre,DT)[:,None]
        view/=np.linalg.norm(view,axis=0)
        # Small acceptance cone about a surface point. At this scale
        # changing azimuth reveals the far sides of decaying thermals.
        tangent=np.stack((view[1],-view[0],view[2]*.29))
        coeff=np.zeros((len(v),3),DT)
        for u,w in ((-width,.25),(width,.25),(0.,.50)):
            direction=view+u*tangent
            c=_march(pts,direction,t,hull,fog,scatter,sky)
            coeff+=w*np.column_stack(c)
        keep=.13+.87*_ramp(.01,.135,coeff[:,0]+.5*nearby)
        coeff*=keep[:,None]
        return coeff,-view[0]
    main,bearing=sector(CLOSEST_SHOTS[g.id],.047)
    early=sector('S2',.053)[0] if g.id else main
    late=sector('S5',.031)[0]
    shadow=np.exp(-_sample(sunpath,pts)/155.)
    return (main,early,late),bearing,shadow


def _march(pts,view,t,hull,fog,scatter,sky):
    tau=np.zeros(pts.shape[1],DT)
    light=tau.copy()
    ambient=tau.copy()
    result=tau.copy()
    escape=np.ones_like(tau)
    last=-.47*t
    for s in PATH_STEPS:
        q=pts+view*((last+s)/2./t)
        # At a glancing angle the optical path can jump between two folds
        # inside one face. Let a little light cross a shallow cleft while
        # attenuating it rapidly in deeper, detached pockets of dry air.
        void=1.-_ramp(-.132,.002,_sample(hull,q))
        escape*=np.exp(-(s-last)*void/GAP_LENGTH)
        dt=_sample(fog,q)*((s-last)/58.)*escape
        w=np.exp(-tau)*(1.-np.exp(-dt))
        light+=w*_sample(scatter,q)
        ambient+=w*_sample(sky,q)
        result+=w
        tau+=dt
        last=s
    # Premultiply outgoing radiance before interpolation. At a tangent the
    # thinner path should not dominate the colour of the adjacent dense one.
    # The thinnest exposed filaments dissipate first.
    tau*=.24+.76*_ramp(.035,.401,tau)
    alpha=1.-np.exp(-tau*PATH_SCALE)
    light*=alpha/np.maximum(result,.00001)
    ambient*=alpha/np.maximum(result,.00001)
    return alpha,light,ambient


def _surface(g):
    # Smooth the boundary of the parcels independently from the interior
    # density. Tiny scallops then contribute to the integrated paths instead
    # of costing a pair of transparent ray bounces apiece.
    hull=_ramp(-7.,94.,g.sdf)
    for ax in (0,1,2,0,1,2):
        hull=.25*(np.roll(hull,1,axis=ax)+np.roll(hull,-1,axis=ax))+hull*.50
    hull-=.123
    hull[:,[0,-1],:]=-.113
    hull[:,:,[0,-1]]=-.113
    hull[[0,-1],:,:]=-.113
    _condition(hull)
    v,f=_net(hull)
    coeff=_integrate(g,v,hull)
    local=v*g.step+g.corner
    # Pull the highest crest to precisely the specified level, without clipping
    # it flat. Keep the geometric bottom inside the C2 box.
    z=local[:,2]
    z-=z.min()
    z*=g.extent[2]/z.max()
    return local, f, coeff


def _airflow(ob,g,v,h):
    """Small rolls in the updraft on a time scale of about a minute.

    A superposition of transverse waves (velocity normal to wave vector)
    avoids inflating and deflating the mass. The two phase components let a
    disturbance travel instead of swinging all the fingers back together.
    The large-scale travel and the light front belong to the scene.
    """
    name=ob.name
    rest=ob.data.attributes.new(PREFIX+'Rest','FLOAT_VECTOR','POINT')
    rest.data.foreach_set('vector',v.ravel())
    ob.shape_key_add(name=PREFIX+'Basis')
    ob.data.shape_keys.name=name+'.Rise'
    rng=np.random.default_rng(FLOW_SEEDS[g.id])
    wave=np.zeros((2,len(v),3),dtype=DT)
    for _ in range(N_ROLLS):
        k=rng.normal(0.,1.,3)
        k[2]*=.65
        k*=tau/rng.uniform(915.,2150.)/np.linalg.norm(k)
        u=np.cross(k,rng.normal(0.,1.,3))
        u/=np.linalg.norm(u)
        phase=v[:,0]*k[0]+v[:,1]*k[1]+v[:,2]*k[2]+rng.uniform(0.,tau)
        wave[0]+=np.cos(phase[:,None])*u
        wave[1]+=np.sin(phase[:,None])*u
    wave*=sqrt(2./N_ROLLS)
    radial=np.linalg.norm(v[:,:2]/g.extent[:2],axis=1)
    reach=(1.-_ramp(.86,.999,radial))*(.40+.6*_ramp(.02,.72,h))
    wave=wave/(1.+np.linalg.norm(wave,axis=2,keepdims=True)*.34)
    wave*=reach[None,:,None]*(37.,33.,51.)
    # Lift the two main plumes independently. The weaker side curls are
    # taken west and down by entrainment. All displacements die out at
    # the prescribed limits and are added to the two existing flow keys.
    x,y=(v[:,:2]/g.extent[:2]).T
    def plume(cx,cy,rx,ry):
        return np.exp(-((x-cx)/rx)**2-((y-cy)/ry)**2)
    if g.id:
        buoyant=plume(-.23,.025,.38,.4)+plume(.535,-.005,.227,.324)
    else:
        buoyant=plume(-.373,.005,.321,.371)+.65*plume(-.061,-.111,.211,.251)
    wave[0,:,2]+=reach*(62.*buoyant-16.)
    wave[0,:,0]-=reach*(49.-23.*buoyant)*_ramp(.12,.92,h)
    wave[1,:,2]-=reach*buoyant*17.
    wave[:,:,2]*=_ramp(0.,.119,h)*(1.-_ramp(.89,.999,h))
    w=tau/FLOW_SECONDS[g.id]
    # Anchor the transport calculation at the midpoint of the closest
    # view. Every cut follows the same absolute weather clock.
    centre=_middle(CLOSEST_SHOTS[g.id])
    def phase(t):
        x=(t-centre)*w
        return x+.143*sin(x*.531)
    for j,weight in enumerate((lambda t: sin(phase(t)),lambda t: 1.-cos(phase(t)))):
        key=ob.shape_key_add(name=name+('.Curl','.Drift')[j],from_mix=False)
        key.slider_min=-1.
        key.slider_max=2.
        key.data.foreach_set('co',(v+wave[j]).ravel())
        base.animate(key,'value',weight,step=12)


def _bank(col,mat,idx):
    g=_grow(idx)
    v,f,(sectors,bearing,shadow)=_surface(g)
    h=v[:,2]/g.extent[2]
    # The small knots near cloud base scatter through dust along a longer
    # path. Reduce the very local contrast between their exposed skins
    # and interiors while retaining the integrated optical thickness.
    mist=.54*(1.-_ramp(.085,.35,h))
    for c in (sectors if idx else sectors[1:]):
        c[:,1]+=mist*(c[:,0]*.29-c[:,1])
        c[:,2]+=mist*(c[:,0]*.434-c[:,2])
    name=PREFIX+('West','North')[idx]
    mesh=bpy.data.meshes.new(name+'.Condensation')
    centre=base.geo(g.x,g.y,g.b)
    # base.geo curvature, vectorized at every vertex
    v[:,2]=g.b+v[:,2]-base.ALT-((v[:,0]+g.x)**2+(v[:,1]+g.y)**2)/(2.*(base.R+g.b+v[:,2]))-centre.z
    mesh.vertices.add(len(v))
    mesh.vertices.foreach_set('co',v.ravel())
    mesh.loops.add(f.size)
    mesh.loops.foreach_set('vertex_index',f.ravel())
    mesh.polygons.add(len(f))
    mesh.polygons.foreach_set('loop_start',np.arange(0,f.size,4,dtype=np.int32))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    mesh.update(calc_edges=True)
    for nm,c in zip(('Path','From West','From East'),sectors):
        a=mesh.attributes.new(PREFIX+nm,'FLOAT_VECTOR','POINT')
        a.data.foreach_set('vector',np.ascontiguousarray(c.ravel()))
    for nm,attr in zip(('Bearing','Shadow','Height'),(bearing,shadow,h)):
        a=mesh.attributes.new(PREFIX+nm,'FLOAT','POINT')
        a.data.foreach_set('value',np.ascontiguousarray(attr))
    mesh.materials.append(mat)
    ob=bpy.data.objects.new(name,mesh)
    col.objects.link(ob)
    ob.parent=base.earth()
    ob.location=centre
    _airflow(ob,g,v,h)
    ob.visible_diffuse=False
    ob.visible_volume_scatter=False
    for k,value in g.tags.items():
        ob[PREFIX+k]=value
    # Report mesh budgets and object counts.
    if len(f)>MAX_FACES[idx]:
        print(name,'above allocation with',len(f),'faces. Increase STEPS.')
    for tag,counts in COUNTS.items():
        if g.tags.get(tag,0)!=counts[idx]:
            print(name,'check inventory for',tag)

    return ob


class _Graph:
    GAP={'TexNoise':520, 'TexVoronoi':500, 'NewGeometry':425,
         'LightPath':510, 'MapRange':345, 'VectorMath':340}

    def __init__(self,tree):
        self.tree=tree
        self.row(0)

    def row(self,y):
        self.heights={}
        self.y=y

    def node(self,tp,depth,*args,**props):
        n=self.tree.nodes.new('ShaderNode'+tp)
        n.name=PREFIX+props.get('label',n.name)
        n.location=(depth*248,self.heights.get(depth,self.y))
        n.width=186
        self.heights[depth]=n.location.y-self.GAP.get(tp,270)
        for key,val in props.items(): setattr(n,key,val)
        for i,s in enumerate(args): self.bind(s,n.inputs[i])
        return n

    def bind(self,a,b):
        if a is None: return
        if isinstance(a,bpy.types.NodeSocket): self.tree.links.new(a,b)
        else: b.default_value=a
    def attr(self,name,depth=0):
        return self.node('Attribute',depth,attribute_name=PREFIX+name,label=name).outputs['Fac']
    def op(self,code,x,*args):
        return self.node('Math',x,*args,operation=code).outputs[0]
    def mul(self,x,a,b):
        return self.op('MULTIPLY',x,a,b)
    def mad(self,x,a,b,c):
        return self.op('MULTIPLY_ADD',x,a,b,c)
    def ramp(self,x,s,l,h,a=0.,b=1.):
        n=self.node('MapRange',x,s,l,h,a,b,interpolation_type='SMOOTHSTEP',clamp=True)
        return n.outputs[0]
    def mix(self,x,fac,a,b):
        return self.node('MixRGB',x,fac,a,b).outputs[0]


def _entrainment(a,p):
    """Below-cell eddies in metres. Same moisture perturbation samples in
    the solar direction for the occluding and illuminated sides of a tuft.
    """
    def add(x,p,q):
        return a.node('VectorMath',x,p,q,operation='ADD').outputs[0]
    def scale(x,p,k):
        return a.node('VectorMath',x,p,None,None,k,operation='SCALE').outputs[0]
    def noise(x,p,length,octaves,rough=.61):
        return a.node('TexNoise',x,p,None,1./length,octaves,rough)
    distort=noise(1,p,297.,4.,.63).outputs['Color']
    flow=add(4,p,scale(3,add(2,distort,(-.5,-.5,-.5)),172.))
    def moisture(q):
        # Unequal bands. Moist cells with sharper dry fissures between them.
        bulk=noise(6,q,132.,3.8,.64).outputs['Fac']
        cell=a.node('TexVoronoi',6,q,feature='SMOOTH_F1')
        cell.inputs['Scale'].default_value=1./88.
        cell.inputs['Smoothness'].default_value=.3
        f=cell.outputs['Distance']
        return a.mad(8,f,-.31,a.mad(7,bulk,1.02,-.361))
    near=moisture(flow)
    ahead=moisture(add(5,flow,tuple(x*51. for x in base.SUN_RAY)))
    crack=a.ramp(9,near,-.22,.20,-1.,1.)
    crescent=a.ramp(10,a.op('SUBTRACT',9,near,ahead),-.31,.31,-1.,1.)
    structure=a.mad(11,crescent,.56,a.mul(10,crack,.44))
    shear=a.node('VectorMath',5,flow,(.00265,.006,.013),operation='MULTIPLY')
    vapour=noise(6,shear.outputs[0],1.,3.7).outputs[0]
    blown=a.ramp(9,vapour,.33,.665,-1.35,1.16)
    return structure,crack,blown


def _material():
    m=bpy.data.materials.new(PREFIX+'EMIT_SeaOfAir')
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    tree=m.node_tree
    tree.nodes.clear()
    a=_Graph(tree)
    field=base.field(tree)
    field.name=PREFIX+'Shared light'
    field.location=(-1680,-1950)
    sky,partial,crown=[field.outputs[k] for k in ('Sky','Partial','Crown')]
    geom=a.node('NewGeometry',-8)
    height=a.attr('Height',-8)
    def column(name):
        return a.node('Attribute',-8,attribute_name=PREFIX+name,label=name).outputs['Vector']
    incident=a.node('SeparateXYZ',-7,geom.outputs['Incoming']).outputs[0]
    delta=a.op('SUBTRACT',-6,incident,a.attr('Bearing',-8))
    west=a.ramp(-5,delta,-.10,-.54)
    east=a.ramp(-5,delta,.084,.247)
    paths=a.mix(-3,east,a.mix(-4,west,column('Path'),column('From West')),column('From East'))
    opacity,solar,skylight=a.node('SeparateXYZ',-2,paths).outputs
    denom=a.op('MAXIMUM',-1,.003,opacity)
    sun=a.op('DIVIDE',0,solar,denom)
    clear=a.op('DIVIDE',0,skylight,denom)
    a.row(3280)
    p=a.node('Attribute',-2,attribute_name=PREFIX+'Rest',label='Local metres').outputs['Vector']
    wind=a.mix(-2,height,(2.04,.27,-.6,1.),(1.56,.67,-2.28,1.))
    velocity=a.node('VectorMath',-1,wind,None,None,field.outputs['Seconds'],operation='SCALE')
    advect=a.node('VectorMath',0,p,velocity.outputs[0],operation='ADD',label='Boiling edges')
    grain,crack,blown=_entrainment(a,advect.outputs[0])
    a.row(-1140)
    # Keep weight in the blue shadow, and let the last light reach into
    # the turrets from the upper east. Sun lamp through E_Umbra as built.
    day=a.ramp(1,partial,0.,.57,0.,1.)
    upper=a.ramp(2,height,.12,.925,.057,1.)
    # Warm light needs more of the bright sky. Cool diffuse scatter
    # outlasts that colour on the same E_Field transition.
    warmth=a.ramp(1,crown,*COLOUR_RANGE)
    solar_weight=a.mad(3,crown,.48,a.ramp(2,crown,.014,.645,0.,.52))
    lobe=a.mad(3,a.op('POWER',2,sun,1.27),.977,.023)
    flash=a.mul(5,solar_weight,a.mul(4,upper,lobe))
    # A fraction of the warm light passes straight through thinner wisps.
    weight=a.ramp(3,opacity,.04,.86,.34,1.)
    flux=a.mul(7,weight,a.mul(6,flash,a.ramp(2,partial,.015,.38,.0,IVORY_GAIN)))
    # A deep fold sees very little of the eastern horizon. The bright
    # parts of this directional fill retain separation even inside totality.
    exposed=a.op('POWER',2,clear,1.27)
    indirect=a.mul(4,a.mad(3,exposed,.966,.034),a.mad(3,upper,.603,.397))
    dull=a.mul(5,a.mad(3,day,.93,.07),indirect)
    # The scattered component is additive to the cool return. A trace of
    # warm haze picked up between lens and cloud remains inside totality.
    cloudlet=a.ramp(4,height,.05,.65,.49,1.)
    value=a.mul(7,cloudlet,a.mad(6,flash,.203,a.mad(3,day,.115,.043)))
    # At a tangent, a long stretch of skin projects to a pixel. Filter
    # the moisture texture there so it cannot turn into fine ink lines.
    a.row(780)
    incidence=a.node('VectorMath',1,geom.outputs['Normal'],geom.outputs['Incoming'],
                     operation='DOT_PRODUCT').outputs['Value']
    face=a.ramp(4,incidence,.07,.72,.14,1.)
    vapour=a.mad(12,grain,a.mul(8,value,face),1.)
    a.row(-3490)
    lift=a.mad(3,clear,.14,.037)
    cool=a.mul(4,lift,a.mad(3,day,.55,.45))
    fade=a.mix(3,day,(.0067,.0063,.0061,1.),(.017,.019,.024,1.))
    sheen=a.node('MixRGB',6,dull,fade,(.155,.172,.212,1.),blend_type='ADD')
    light=a.mix(2,warmth,BLUE_GREY,IVORY)
    tint=a.node('MixRGB',8,flux,sheen.outputs[0],light,blend_type='ADD')
    # A little aerial perspective. The slant range changes and the long
    # sightline to the feet passes through denser air. These are optical
    # coefficients on the cloud surface, without adding a fog layer.
    path=a.ramp(2,field.outputs['Range'],24000.,96000.,.63,1.0)
    low=a.ramp(2,height,.02,.73,1.,.212)
    veil=a.mul(6,a.mul(3,path,low),a.mad(5,day,.51,.115))
    air=a.mix(5,sky,(.062,.073,.092,1.),(.209,.158,.126,1.))
    horizon=a.mix(6,day,(.013,.010,.010,1.),air)
    scatter=a.mix(9,veil,tint.outputs[0],horizon)
    a.row(-1790)
    em=a.node('Emission',13,scatter,vapour,label='Scattered light')
    diffuse=a.node('BsdfDiffuse',13,cool,1.,label='Diffuse return')
    shading=a.node('AddShader',14,diffuse.outputs[0],em.outputs[0])
    # Dilute portions remain transparent, also to light on the terrain.
    a.row(-4900)
    transmission=a.op('MAXIMUM',2,.0002,a.op('SUBTRACT',1,1.,opacity))
    amount=a.op('LOGARITHM',3,transmission,exp(-PATH_SCALE))
    ragged=a.ramp(6,opacity,.08,.89,.55,.0)
    tearing=a.op('ADD',8,ragged,a.mad(6,face,.385,.193))
    detail=a.mad(10,blown,ragged,a.mul(9,crack,tearing))
    jitter=a.op('EXPONENT',11,detail)
    fibre=a.ramp(4,height,.054,.425,.126,1.)
    optical=a.mul(12,jitter,a.mul(5,amount,fibre))
    trans=a.op('EXPONENT',14,a.mul(13,optical,-1.))
    rays=a.node('LightPath',5)
    shadow=rays.outputs['Is Shadow Ray']
    blocking=a.attr("Shadow")
    mask=a.mix(15,shadow,trans,blocking)
    gate=a.op('MAXIMUM',16,mask,geom.outputs['Backfacing'])
    # Extremely long paths through interleaved skirts would terminate in
    # black on the next transparent hit. Finish scattering inside the cloud.
    gate=a.mul(17,gate,a.ramp(6,rays.outputs['Transparent Depth'],12.,15.,1.,0.))
    # Expose useful adjustment points in the node editor.
    for output,label in ((warmth,'Ivory to slate'),(solar_weight,'Crown response'),
                         (flux,'Sky reaching crest'),(veil,'Dust in sightline'),
                         (vapour,'Fine relief'),(trans,'Water transmission')):
        output.node.label=label
        output.node.name=PREFIX+label
    a.row(-2240)
    clear_bsdf=a.node('BsdfTransparent',17)
    shader=a.node('MixShader',18,gate,shading.outputs[0],clear_bsdf.outputs[0])
    a.node('OutputMaterial',19,shader.outputs[0])
    return m


def build():
    col=bpy.data.collections.new('DISTANT')
    bpy.context.scene.collection.children.link(col)
    mat=_material()
    for idx in range(len(base.FAR)):
        _bank(col,mat,idx)
