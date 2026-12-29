"""001 • upper port leading-edge return, two removable sections.

The shared Ogive supplies both enamel fields. The image of E_Air moves
across them with the lens. All additions are registered to the same shell.

For another camera pass, check the highlight on the INBOARD section. Move
RUB_S and RUB_U to reposition the rub while leaving the roll in place.
rub_data() packs coverage and slopes from the wear profile. wiped_joint()
packs the pressure at the fasteners and handling marks along the seal.

Positions are given as station s and chordwise distance u in metres unless
specified. Small values in the wear maps and profile tables are millimetres.
"""
from bisect import bisect_right
from math import cos, sin, tau, exp, atan2
import bpy
from mathutils import Vector
import numpy as np
import base

# ----- Location, count and sampling controls ---------------------------------
SEED = 730376
N_SMEARS, N_TURNS = 11, 13
N_DRIVE_BLEND, N_PIT = 8, 22
ROLL_ORIGIN = (5.644, .228)
RUB_S, RUB_U = ROLL_ORIGIN
MAP_MM = (232., 148.)
MAP_SIZE = (1664, 1152)
TOUCH_SIZE = (3840, 512)
TOUCH_MM, TOUCH_U = (640.,80.), 289.
SEAT_SLOPE = .011
RUB_LENGTH = 83.
N_TRAILS, N_SCORES, N_FIBRES = 7, 5, 138
# (s offset in mm, u in mm, visible proportion of the rim)
# First two groups are on either side of the break, the others at the ends.
HEADS = (
    ((-18.7, 89., .46), (-19.4, 174., .69), (-19., 264., .93),
     (-19.1, 354., .40), (-19.3, 527., .70)),
    ((19., 107., .54), (18.8, 193., .67), (19.2, 282., .49),
     (19.1, 371., .76), (19.3, 459., .57)),
    ((17.9, 145., .66), (18.2, 237., .38)),
    ((-18.4, 211., .74), (-18.4, 301., .62)))
# Smaller filled heads between the principal fittings. The backing strip
# along the aft lap is drilled on an independent pitch along the sweep.
BETWEEN = ((-18.3,132.6,.46), (-18.9,218.9,.68), (-19.4,308.1,.59),
           (-18.4,399.6,.35), (18.1,151.1,.51), (19.4,239.0,.36))
LAP = ((5.438,.522,.68), (5.458,.521,.93), (5.478,.5218,.42),
       (5.497,.5214,.79), (5.517,.5207,.34), (5.537,.5211,.80),
       (5.5563,.5218,.95), (5.577,.522,.39), (5.597,.521,.55))
LAP0 = sum(map(len,HEADS)) + len(BETWEEN)
# Index in head_positions(). Angles measured around the head in radians.
FILLED = {LAP0+3: (1.38,.68), LAP0+5: (.29,.37)}
OPEN = {1: -.14, 2: 1.77, 8: 2.75, LAP0+6: 2.91}
OPEN_RADIUS = {1: 5.67, 2: 6.24, 8: 5.78, LAP0+6: 5.32} # mm, centre head has a broader seat
TOOL = {1: 3.04, 2: 1.71, 7: .94, 8: 3.65}
SCOURS = ((161., 7.1, -1), (243., 10.2, 1), (277., 5.2, -1))
BRIDGES = ((193.2, 3.65), (289.5, 4.8))
SQUEEZE = ((228., 6., -1), (360., 9., -1))
SAND = ((-.016, .062, .44), (.026, .125, .69), (.039, .103, .47))
PRIMER = ((-8.4, 4.5, .69), (16.3, 1.4, .47))
WHITE = (.815,.815,.752)
WARM = (.823,.788,.684)
ALLOY = (.565,.59,.618)
SEAL = (.233,.223,.204)
MM = .001
# local orthogonal axes in plan, following the sweep at the rub
SWEEP = (.916, -.401, 0.)
AFT = (.401, .916, 0.)
# Forming radius changes where the die lets go, along the sweep. Optical
# relief in metres, measured perpendicular to the edge in plan.
SET_SLOPE, SET_WIDTH, SET_EASE = .024, .0064, .041

# Distance from meeting line, elevation, proportion of seal, worn edge.
PROFILE=(
    (0.,.028,1.,0.),(.34,.031,1.,0.),(.62,.039,.94,0.),
    (.77,.054,.83,.14),(.87,.085,.45,.40),(1.01,.110,.11,.24),
    (1.20,.115,.024,.08),(1.61,.102,.0,.03),(2.27,.075,.0,.0),
    (3.25,.041,.0,.0),(4.56,.012,.0,.0),(4.95,-.016,.0,.0))
LIP=tuple((-r,h,q,w) for r,h,q,w in PROFILE[:0:-1])+PROFILE

# Width factors for three stations and the return. One-sided profiles at the
# perimeter keep the dark bed exactly on the joins. The aft return and all
# three transverse profiles share the same row coordinates at their corners.
JOINT_SCALE = (1.36,1.17,1.36)
AFT_SCALE = 1.84
CROSS_STEPS = (268,1050,268)
AFT_STEPS = 348
END_MM = base.STRIP/MM

# Radius relative to a 10.9 mm painted head, elevation, compression and
# revealed metal. The first few rings are replaced by a cut slot on the two
# imperfectly filled heads. Everything is seated in the paint thickness.
RINGS=((.18,.044,0.,0.),(.54,.045,.01,0.),(.81,.060,.018,.0),
       (.863,.076,.040,.08),(.908,.080,.135,.21),(.935,.074,.35,.24),
       (.951,.058,.52,.18),(.972,.035,.73,.07),(.995,.028,.67,.04),
       (1.016,.047,.23,.14),(1.039,.073,.09,.13),(1.061,.084,.042,.104),
       (1.09,.079,0.,.067),(1.12,.074,0.,.044),(1.18,.063,0.,.025),
       (1.27,.044,0.,0.),(1.45,.017,0.,0.),(1.56,-.017,0.,0.))
DRAG=((1.21,.056),(1.25,.049),(1.29,.044),(1.33,.043),(1.37,.041),
      (1.41,.039),(1.45,.038),(1.49,.036),(1.53,.034),(1.57,.033),
      (1.61,.032),(1.66,.031),(1.73,.030),(1.82,.023),(1.90,.013),(2.,-.012))
# Rounded V with a flat floor. Half length, half width, z, exposed metal.
DRIVE=((3.25,.28,.023,0.),(3.44,.39,.023,.03),(3.54,.46,.033,.14),
       (3.62,.51,.054,.36),(3.69,.541,.079,.64),(3.76,.602,.094,.97),
       (3.85,.698,.095,.99),(3.93,.85,.089,.96),(4.,1.11,.087,.91))
DRIVE_N, PAINT_N, TOOL_N = 156,80,128


def mix(a,b,w):
    return tuple(x+(y-x)*w for x,y in zip(a,b))

def sat(a):
    return max(0.,min(1.,a))

def smooth(x):
    x = np.clip(x,0.,1.)
    return x*x*(3.-2.*x)

# ----- Physical wear, in the plane of the sheet ------------------------------

def noise2(rng,x,y,dx,dy):
    """Smooth, zero-centred value noise in the plane of the polish."""
    xx,yy = x/dx,y/dy
    a,b = np.floor(xx).astype('int32'),np.floor(yy).astype('int32')
    tx,ty = smooth(xx-a.astype('float32')),smooth(yy-b.astype('float32'))
    a,b = a-a.min(),b-b.min()
    p = rng.normal(size=(b.max()+2,a.max()+2)).astype('float32')
    return ((1.-ty)*((1.-tx)*p[b,a]+tx*p[b,a+1])+
            ty*((1.-tx)*p[b+1,a]+tx*p[b+1,a+1])).astype('float32')

def wipe_trails(x,y,rng):
    # A faint broad hand sweep partly polished out, seven finer cloth edges.
    arc = y+7.4-.122*x+.00155*x*x
    mask = .114*np.exp(-(arc/3.7)**2-(x/72.)**4)
    for i in range(N_TRAILS):
        d = rng.uniform(-.225,-.084)*x + rng.uniform(.0006,.0017)*x*x
        d = d + y-rng.uniform(-17.,18.)+.14*np.sin(x*.09+i*2.)
        L = rng.uniform(28.,80.)
        taper = np.exp(-((x-rng.uniform(-32.,32.))/L)**4)
        mask += taper*rng.uniform(.26,.51)*np.exp(-(d/rng.uniform(.19,.60))**2)
    return mask

def cut_slopes(wear,strokes,scores,trail,falloff,core,fray):
    """Slopes of the worn layer over a few tenths of a mm on either side
    of a fibre. Profile depths in mm. A longer cut meets a shorter land.
    Pre-filter here, before the lens sees the grooves almost edge-on.
    """
    depth=(.017*wear+.008*strokes+.015*scores+.006*trail+.016*core+.011*fray)*falloff
    for _ in range(3):
        for axis in (0,1):
            depth=.5*depth+.25*(np.roll(depth,1,axis)+np.roll(depth,-1,axis))
    w,h=MAP_SIZE
    sy,sx=np.gradient(depth,MAP_MM[1]/h,MAP_MM[0]/w)
    # Zero is in channel centre. Extend the unmarked edges by clamping.
    packed=np.ones((h,w,4),dtype='float32')
    packed[:,:,0]=np.clip(128./255.+sx*12.,0.,1.)
    packed[:,:,1]=np.clip(128./255.+sy*12.,0.,1.)
    packed[:,:,2]=np.clip(core*falloff,0.,1.)
    packed[:,:,3]=np.clip(fray*falloff,0.,1.)
    return packed_masks('RIB_Worn profile',packed)

def rub_data():
    """Channels hold hazed lacquer, thin spots exposing RR58, two primer breaks.
    The last mask is for smooth strands in the exposed alloy.
    No colour or light baked into the texture.
    """
    rng = np.random.default_rng(SEED)
    w,h = MAP_SIZE
    x,y = [((np.arange(n,dtype='float32')+.5)/n-.5)*extent
           for n,extent in zip((w,h),MAP_MM)]
    x = x[None,:]
    y = y[:,None]
    grain = noise2(rng,x,y,.48,.35)
    broad = noise2(rng,x,y,7.,3.9)
    # The fibres make a shallow crescent. Pressure breaks at the end of
    # the stroke, and the outer cloth edges run quite a way beyond it.
    path = 5.0+.081*x-.0021*x*x
    d = y-path + .7*broad + .19*grain
    a = x/(RUB_LENGTH*.50)
    brush = noise2(rng,x,d,8.,.36)
    grit = noise2(rng,x,d,1.6,.25)
    pressure = 1.-(a+.07*broad)**2-(d/7.5)**2
    worn = smooth((pressure+.23*brush+.19*grit+.16*grain-.12)*1.15)
    haze = smooth(.98-(a*.78)**2-(d/12.8)**2+.085*brush+.072*grain)
    strokes = np.zeros_like(worn)
    for i in range(N_FIBRES):
        # Each bristle changes depth and width along its short path.
        x0 = rng.normal(-1.,16.)
        l = rng.uniform(2.,20.)
        y0 = rng.normal(0.,5.1)
        width = rng.uniform(.095,.69)
        ix = np.where(abs(x.ravel()-x0) < l)[0]
        if not ix.size: continue
        j = slice(ix[0],ix[-1]+1)
        z = (x[:,j]-x0)/l
        mid = path[:,j]+y0+rng.normal()*.45*z
        valid = np.where((y.ravel()>mid.min()-2.) & (y.ravel()<mid.max()+2.))[0]
        if not valid.size: continue
        k = slice(valid[0],valid[-1]+1)
        off = (y[k,:]-mid+.08*grain[k,j])/width
        p = smooth(1.1-z*z-off*off)*rng.uniform(.16,.80)
        strokes[k,j] = np.maximum(strokes[k,j],p)
    scratches = np.zeros_like(worn)
    for i in range(N_SCORES):
        # Five scores, squeezed together at one end under the pad.
        t = (x+5.+i*.65)/(33.-i*.71)
        r = (y-path-2.8+.059*x-(.0,.68,1.68,3.32,4.6)[i]*(1.-.008*x)
             +.126*grain+.103*broad+.14*np.sin(.181*x+i*.49))
        scratches += smooth(1.13-t**4-(r/(.31,.17,.31,.235,.26)[i])**2)*smooth(.88+.39*grit)
    primer = np.zeros_like(worn)
    for xc,yc,r in PRIMER:
        primer += smooth(1.32-((x-xc-.22*grain)/r)**2
                         -((y-yc+.124*grit)/(1.22*r))**2+.31*grain)
    trail = wipe_trails(x,y,rng)*np.clip(.69+.42*grit+.24*broad,.01,1.)
    # Gaps between bundles of cloth fibres. The leading face of a score
    # burnishes the exposed alloy. The trailing face stays hazy with burrs.
    along = y-path+.092*grain
    rag = noise2(rng,x,along,9.,1.83)
    torn = smooth(.88+.45*rag+.17*grit)
    bright = smooth(.32-.55*rag+.53*brush+.22*grain)*haze
    edge = np.exp(-((along+3.5-.092*x+.21*broad)/1.28)**2)*smooth(1.-((x+6.)/36.)**4)
    split = np.exp(-((along-.93+.17*x+.17*broad)/.76)**2)*smooth(1.-((x-9.)/25.)**4)
    silver = (1.04*scratches+.86*bright+1.24*edge+.83*split+1.08*strokes)*smooth(.83+.22*grit+.18*broad)
    # The high-pressure patch between the two polished edges is satin.
    satin = smooth(.96-((x-4.)/22.)**2-(along/4.8)**2+.17*rag)
    silver *= 1.-.43*satin
    alloy = worn*(.16+.26*torn) + .65*strokes + .70*scratches+.61*silver
    wear = (.53*haze+.34*worn)*(.49+.54*torn)+.62*strokes+trail+.58*scratches+.14*satin
    # A pad has cut the high point down to satin alloy. The join between
    # the two pressures is lobed, not the outline of the pad. At each end
    # broken strands of hard enamel survive, with compound at the heel.
    pressure=along+.4*rag-.49*broad-.036*x
    hard=smooth(1.50-((x+5.)/21.)**2-((pressure-.8)/4.65)**2
                +.28*brush+.21*grit+.19*grain)
    heel=smooth(1.31-((x-16.)/15.)**2-((pressure+.56)/3.18)**2
                +.26*brush+.22*grain)
    core=np.maximum(hard,.89*heel)*smooth(.81+.34*rag+.17*grain+.14*grit)
    core*=np.clip(.74+.17*brush+.13*broad+.05*grain,.25,.975)
    fray=smooth(.63+.49*grit+.31*brush)*smooth(.5+.76*grain-.21*rag)
    fray*=smooth(1.32-((x-4.)/33.)**2-(pressure/7.)**2)*(1.-.74*core)
    indent=smooth(.98-((x+3.)/29.)**2-((pressure-.22)/6.)**2+.25*grit)
    # Burnished edges left between the fibres are small enough that
    # only one or two return the horizon at any given angle.
    fibre=noise2(rng,x,along+.025*x,3.8,.18)
    flashes=smooth((fibre+.44*grit+.73*brush-1.45)*1.67)*indent
    silver=np.maximum(silver*(1.-.73*core),np.maximum(.79*fray,.87*scratches))
    silver=np.clip(silver+.87*flashes,0.,1.)
    alloy=np.maximum(alloy+.08*indent,core*(.94+.10*rag))*(1.-.92*primer)
    wear=np.maximum(wear,core+.52*fray+.37*primer)
    # Feather all strokes out well inside the mask border.
    falloff = smooth((.5-abs(x)/MAP_MM[0])*14.)*smooth((.5-abs(y)/MAP_MM[1])*14.)
    pixels = np.ones((h,w,4), dtype='float32')
    for k,ch in enumerate((wear,alloy,primer,silver)):
        pixels[:,:,k] = np.clip(ch*falloff,0.,1.)
    slope=cut_slopes(worn,strokes,scratches,trail,falloff,core,fray)
    return packed_masks('RIB_Buff coverage',pixels),slope

def packed_masks(name,pixels):
    h,w,_=pixels.shape
    img=bpy.data.images.new(name,width=w,height=h,alpha=True)
    img.alpha_mode='CHANNEL_PACKED'
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(pixels.ravel())
    img.update()
    img.pack()
    return img

def wiped_joint():
    """Subtle work traces at the seal and the drives, on the same surface.
    Projected in x and station so the witnesses stay with their screws.
    """
    rng=np.random.default_rng(SEED+32)
    w,h=TOUCH_SIZE
    x,y=[((np.arange(n,dtype='float32')+.5)/n-.5)*extent
         for n,extent in zip((w,h),TOUCH_MM)]
    x=x[None,:]+TOUCH_U
    y=y[:,None]
    pixels=np.zeros((h,w,4),dtype='float32')
    pixels[:,:,1:3]=128./255.
    # The cloth catches on the edge at three places, picking up a trace of
    # grey sealant from the bed. Shorter, fading streaks at the pressure end.
    for j,(u,d,side) in enumerate(SCOURS):
        left=slice(*np.searchsorted(x.ravel(),(u-44.,u+44.)))
        xx=x[:,left]-u
        yy=y*side
        g=noise2(rng,xx,yy,.42,.38)
        drag=noise2(rng,xx,yy,3.,.47)
        smudge=np.zeros_like(g)
        for i in range(N_SMEARS):
            slope=rng.uniform(-.8,.5)+(-.36,.04,.37)[j]
            v=(yy-rng.uniform(1.2,5.2))/rng.uniform(3.5,10.)
            r=xx-slope*yy-rng.uniform(-.7*d,.8*d)-.011*yy**2+.08*g
            smudge+=smooth(1.-v*v-(r/rng.uniform(.14,.9))**2)*rng.uniform(.12,.44)
        veil=smooth(1.-(xx/d)**2-(yy/10.)**2+.23*g)
        p=smooth((yy-1.)*.62)*smooth(.76+.17*g+.19*drag)
        pixels[:,left,0]+=(1.89*smudge+.49*veil)*p
        pixels[:,left,3]+=(smudge*.45+.14*veil)*p
    # A partial, slightly eccentric twist in the old coating, ending at the
    # nick where the driver came out. Keep most of each circle under paint.
    for k,(s,u,hold) in enumerate(head_positions()):
        ds=(s-base.HERO[1])/MM
        if abs(ds)>TOUCH_MM[1]/2.: continue
        xc=(base.LE(s)+u-base.LE(base.HERO[1]))/MM
        # Draw down the sheet where the joint is fastened. The backing
        # is stiffer across the seal. Store the derivatives in aircraft X,Y.
        zone=slice(*np.searchsorted(x.ravel(),(xc-62.,xc+62.)))
        a,b=x[:,zone]-xc,ds-y
        sx,sy=14.4+1.61*cos(k*3.8),8.2+1.22*sin(k*5.7)
        depth=.128*hold*(.84+.22*sin(k*3.2))
        seat=depth*np.exp(-.5*((a/sx)**2+(b/sy)**2))
        seat*=smooth((.5-abs(y)/TOUCH_MM[1])*10.)
        pixels[:,zone,1]-=seat*a/(sx*sx*2.*SEAT_SLOPE)
        pixels[:,zone,2]-=seat*b/(sy*sy*2.*SEAT_SLOPE)
        if k not in TOOL: continue
        angle=TOOL[k]
        left=slice(*np.searchsorted(x.ravel(),(xc-23.,xc+23.)))
        xx=x[:,left]-xc
        yy=ds-y
        wav=noise2(rng,xx,yy,.43,.35)
        cloud=noise2(rng,xx,yy,2.4,1.5)
        r=np.sqrt((xx+.47)**2+(yy+.36)**2)
        a=np.arctan2(yy,xx)
        strength=1. if k in OPEN else .53
        polish=np.zeros_like(r)
        for i in range(N_TURNS):
            centre=angle+rng.uniform(-1.,1.)
            l=rng.uniform(.12,.94)
            delta=2.*(1.-np.cos(a-centre))/l**2
            rr=r-rng.uniform(5.9,11.4)-.34*np.cos(3.*a+k)+.05*wav
            polish+=smooth(1.-delta-(rr/rng.uniform(.13,.43))**2)*rng.uniform(.18,.53)
        haze=smooth(1.-((r-6.8)/5.1)**2+.16*cloud)*(.07+.06*np.cos(a-angle))
        knife=xx*cos(angle)+yy*sin(angle)
        off=-xx*sin(angle)+yy*cos(angle)-(.21+.15*sin(k))*(knife-6.8)+.058*wav
        slip=smooth(1.-((knife-7.9)/(3.8+1.2*sin(k)))**4-((off-.6)/.268)**2)
        f=strength*smooth(.88+.25*cloud+.28*wav)
        pixels[:,left,0]+=(polish+haze+.68*slip)*f
        pixels[:,left,3]+=(polish*.79+.4*slip)*f
    return packed_masks('RIB_Cloth at fastenings',np.clip(pixels,0.,1.))


# ----- Coating and the material on the milled profiles ------------------------

class Graph:
    """Compact builder. Put new sockets in separate columns for inspection."""
    def __init__(self,mat=None):
        self.rows={}
        if mat is None:
            self.tree=bpy.data.node_groups.new('RIB_Rolled enamel','ShaderNodeTree')
            for name,typ in (('Base Color','Color'),('Metallic','Float'),('Roughness','Float'),
                             ('Coat Weight','Float'),('Coat Roughness','Float'),('Normal','Vector'),
                             ('Tangent','Vector'),('Anisotropic','Float')):
                self.tree.interface.new_socket(name=name, in_out='OUTPUT',socket_type='NodeSocket'+typ)
            self.p=self.tree.nodes.new('NodeGroupOutput')
            self.p.location=(865,320)
        else:
            self.tree=mat.node_tree
            self.tree.nodes.clear()
            self.p=self.make('BsdfPrincipled',14)
            self.link(self.p.outputs[0],self.make('OutputMaterial',16).inputs[0])
    def link(self,a,b):
        if isinstance(a,bpy.types.NodeSocket): self.tree.links.new(a,b)
        else: b.default_value=a
    def make(self,kind,col,label=''):
        n=self.tree.nodes.new('ShaderNode'+kind)
        n.location=(col*235-2890,self.rows.get(col,420))
        self.rows[col]=n.location.y-({'TexNoise':500,'BsdfPrincipled':800,
                                      'TexImage':430,'Group':380,'TexCoord':400,
                                      'VectorMath':325,'NewGeometry':390}.get(kind,265))
        if label: n.label=label
        return n
    def calc(self,op,a,b,c=None,k=3,vec=False):
        n=self.make('VectorMath' if vec else 'Math',k)
        n.operation=op
        self.link(a,n.inputs[0])
        if b is not None: self.link(b,n.inputs[3 if op=='SCALE' else 1])
        if c is not None: self.link(c,n.inputs[2])
        return n.outputs[1 if op=='DOT_PRODUCT' else 0]
    def factor(self,s,f,m,k):
        return self.calc('MULTIPLY_ADD',s,f,m,k)
    def product(self,a,b,k):
        return self.calc('MULTIPLY',a,b,k=k)
    def add(self,a,b,k):
        return self.calc('ADD',a,b,k=k)
    def v(self,op,a,b,k):
        return self.calc(op,a,b,k=k,vec=True)
    def noise(self,v,scale,detail,k,label):
        n=self.make('TexNoise',k,label)
        n.noise_dimensions='3D'
        for key,s in (('Vector',v),('Scale',scale),('Detail',detail),
                      ('Roughness',.58)): self.link(s,n.inputs[key])
        return n.outputs['Fac']
    def blend(self,w,a,b,k,label=''):
        n=self.make('MixRGB',k,label)
        for i,x in enumerate((w,a,b)):
            if isinstance(x,tuple) and len(x)==3: x=(*x,1.)
            self.link(x,n.inputs[i])
        return n.outputs[0]
    def set(self,**kw):
        for key,x in kw.items():
            if isinstance(x,tuple) and len(x)==3: x=(*x,1.)
            self.link(x,self.p.inputs[key.replace('_',' ')])
    def split(self,v,k):
        n=self.make('SeparateXYZ',k)
        self.link(v,n.inputs[0])
        return n.outputs

# The larger surface map describes the finishing operations in the plane of
# the RR58 sheet. R is a trace of compound in the tooth, G the residual haze,
# BA the two small slopes of the rolled sheet. No lighting baked into it.
FINISH_MM = (780., 318.)
FINISH_SIZE = (3000, 1280)
FINISH_CENTER = (12., 26.)
SHEET_SLOPE = .024

def sheet_finish():
    rng=np.random.default_rng(SEED+76)
    w,h=FINISH_SIZE
    x,y=[((np.arange(n,dtype='float32')+.5)/n-.5)*extent+c
         for n,extent,c in zip((w,h),FINISH_MM,FINISH_CENTER)]
    x=x[None,:]
    y=y[:,None]
    # Waviness between the lands, a little memory of the forming process.
    # Use the derivative of smooth heights, rather than uncorrelated bumps.
    roll=noise2(rng,x,y,78.,36.)
    swage=noise2(rng,x,y,33.,18.)
    fine=noise2(rng,x,y,6.3,3.1)
    fleck=noise2(rng,x,y,.62,.49)
    # Bake the fine lacquer tooth with the mill marks. Both are slopes
    # of one continuous relief field, filtered before grazing projection.
    tooth=np.clip(.00110+.00024*swage-.00015*roll,.00079,.0018)
    press=.083*roll+.031*swage+.0037*fine+tooth*fleck
    haze=.38*swage+.31*fine+.17*fleck
    ash=.31*swage+.27*fine+.30*fleck
    # Very faint raking lines where the die contacted the skin. The longer
    # ones follow the sweep but wander through the thickness of the polish.
    d=y+.78*roll+.23*swage
    grain=noise2(rng,x,d,28.,1.35)
    hair=noise2(rng,x,d,7.8,.41)
    patch=smooth(.55+.34*swage+.14*roll+.25*grain)
    press+=(.0018*grain+.00053*hair)*(.42+.91*patch)
    ash+=(.54*grain+.39*hair)*(.29+.71*patch)
    haze+=.46*grain+.4*hair
    # Two wide, overlapping arcs from a wiping rag, the first at the
    # attachment strip and the return closer to the apex of the roll.
    for px,py,r,arc,turn in ((18.,82.,151.,112.,.22),(-63.,31.,193.,98.,-.15)):
        dx=x-px
        dy=y-py
        rad=np.sqrt((dx+turn*r)**2+(dy+r)**2)-r
        stop=smooth(1.-(dx/arc)**4+.16*swage)
        near=rad+.47*fine+.068*fleck
        mark=np.exp(-(near/8.8)**2)*stop
        ribs=noise2(rng,x,near,18.,.74)
        haze+=mark*(.85+.59*ribs)
        ash+=mark*(.84+.27*ribs)
        # Only evaluate the filaments over the narrow wiped strip.
        j,i=np.nonzero((stop>0.) & (abs(rad)<32.))
        run=dx[0,i]
        fray=.116*fine[j,i]+.049*fleck[j,i]
        length=stop[j,i]*smooth(.66+.21*hair[j,i]+.27*ribs[j,i])
        glint,dry,drag=haze[j,i],ash[j,i],press[j,i]
        line=rad[j,i]+fray
        for _ in range(8):
            y0=rng.normal() * 6.
            t=smooth(1.-((run-rng.uniform(-40.,44.))/rng.uniform(44.,120.))**2)
            m=(line-y0)/rng.uniform(.29,1.23)
            stroke=smooth(1.-m*m)*length*t
            amount=rng.uniform(.58,2.45)
            glint+=amount*stroke
            dry+=.96*amount*stroke
            drag-=.0035*stroke
        haze[j,i],ash[j,i],press[j,i]=glint,dry,drag
    # A little compound in the rolled impressions. It gathers at the low
    # edge and leaves in thin fans toward the rear of the sheet.
    anchor=base.port(*ROLL_ORIGIN)
    for j,(s,u,hold) in enumerate(head_positions()):
        q=(base.port(s,u)-anchor)*1000.
        xh,yh=q.dot(Vector(SWEEP)),q.dot(Vector(AFT))
        if abs(xh)>FINISH_MM[0]*.52: continue
        i=slice(*np.searchsorted(x.ravel(),(xh-32.,xh+110.)))
        k=slice(*np.searchsorted(y.ravel(),(yh-26.,yh+55.)))
        a,b=x[:,i]-xh,y[k,:]-yh
        if not (a.size and b.size): continue
        # Pressure flattens toward the aft edge. On the leading seam the
        # wider depression is already described by the seating map.
        F,G=fleck[k,i],fine[k,i]
        if j>=LAP0:
            press[k,i]+=hold*.115*np.exp(-((a/13.)**2+(b/9.)**2))
        ang=np.arctan2(b,a)
        radius=np.sqrt((a*.98-.58)**2+(b+.23)**2)+.65*G+.18*F
        annulus=np.exp(-((radius-7.)/2.8)**2)*smooth(.58+.21*G-.17*F+.29*np.sin(ang-j))
        haze[k,i]+=1.74*hold*annulus
        ash[k,i]+=2.23*hold*annulus
        if j in (LAP0+6,LAP0+3,1,2):
            # A circular wipe swinging around the rim of the seat.
            # Unequal pressure on two adjacent heads leaves compound
            # on one side of the ring, a burnished arc on the other.
            off=np.sqrt((a-.77)**2+(b+.4)**2)+.12*F+.076*G
            turn=ang-.84*j
            around=smooth(.29+.54*np.sin(turn)+.34*np.sin(3.*turn+.73)+.19*F)
            edges=np.zeros_like(off)
            for delta,span in ((6.7,.35),(7.91,.68),(9.63,.28),(10.18,.13)):
                edges+=smooth(1.-((off-delta-.16*np.cos(3.*ang)) / span)**2)
            film=around*edges*smooth(.93+.31*F-.08*G)
            press[k,i]-=.018*film
            haze[k,i]+=1.75*film
            ash[k,i]+=2.39*film
        if j in (1,2,3,6,8,14,16,LAP0+1,LAP0+3,LAP0+5,LAP0+6,LAP0+7):
            length=rng.uniform(48.,104.)
            slope=rng.uniform(.31,.48)
            for a0,thick,weight in ((4.8,1.9,1.85),(-3.1,.64,1.1),(3.4,.38,1.4)):
                cross=b-slope*a-a0+.19*G+.13*F
                end=smooth((a-3.)*.29)*smooth(1.-(a/length))
                stripe=smooth(1.-(cross/(thick+.009*a))**2)
                tail=stripe*end*weight*smooth(.78+.21*G+.24*F+.22*hair[k,i])
                haze[k,i]+=1.43*tail
                ash[k,i]+=1.81*tail
    # Both edges of the map finish on unmarked lacquer. Keep roll gradients
    # independent of this fade so there is no border in the reflection.
    fade=smooth((.5-abs(x-FINISH_CENTER[0])/FINISH_MM[0])*8.)*smooth(
                (.5-abs(y-FINISH_CENTER[1])/FINISH_MM[1])*12.)
    py,px=np.gradient(press,FINISH_MM[1]/h,FINISH_MM[0]/w)
    pixels=np.empty((h,w,4),dtype='float32')
    for i,v in enumerate((ash*.126,haze*.124,py/(2*SHEET_SLOPE),px/(2*SHEET_SLOPE))):
        pixels[:,:,i]=np.clip(128./255.+v*fade,0.,1.)
    return packed_masks('RIB_Stoned and wiped return',pixels)


def bind_port_load(socket):
    """Bake the slope on the return from the one existing flex animation.

    At a typical change in load of 0.25 the crown settles by about 0.1 mm
    over 41 mm. A change of viewing direction alone would lose this small
    second movement. Follow the port track after it has been set per shot.
    """
    def copy_flex(sid):
        keys=bpy.data.objects['E_Flex'].data.shape_keys
        source=keys.key_blocks['Port'].path_from_id('value')
        port=next((f for f in keys.animation_data.action.fcurves
                   if f.data_path==source),None)
        if port is None:
            return
        for frame in range(218):
            socket.default_value=10.4*port.evaluate(frame)
            socket.keyframe_insert(data_path='default_value',frame=frame)
        target=socket.id_data.animation_data.action
        target.name='RIB_Reflection on the roll'
        for curve in target.fcurves:
            if curve.data_path==socket.path_from_id('default_value'):
                for p in curve.keyframe_points:
                    p.interpolation='LINEAR'
    base.on_shot(copy_flex)


def lacquer():
    # Use the lead's values at the two outside joints to meet the next
    # piece of the rolled edge. The centre joint gets full polish.
    shared_paint=base.skin('RIB')
    reference=shared_paint.node_tree.nodes.get('Principled BSDF')
    base_coat=reference.inputs['Coat Weight'].default_value
    base_gloss=reference.inputs['Coat Roughness'].default_value
    base_rough=reference.inputs['Roughness'].default_value
    g=Graph()
    tc=g.make('TexCoord',0)
    tc.object=base.jet()
    co=tc.outputs['Object']
    # Station (increasing outboard) relative to the main seal.
    station=g.factor(g.split(co,1)[1],-1.,-base.HERO[1],2)
    repl=g.calc('GREATER_THAN',station,0.,k=3)
    anchor=base.port(*ROLL_ORIGIN)
    P=g.v('SUBTRACT',co,anchor,1)
    axes=g.make('CombineXYZ',3,'Along and across the rolled lip')
    for j,axis in enumerate((SWEEP,AFT)):
        g.link(g.v('DOT_PRODUCT',P,axis,2),axes.inputs[j])
    uv=axes.outputs[0]
    finish=g.make('TexImage',5,'Draw lines • wiped enamel • set of the sheet')
    finish.image=sheet_finish()
    finish.extension='EXTEND'
    coords=g.v('MULTIPLY',uv,tuple(1000./a for a in FINISH_MM)+(0.,),4)
    offset=tuple(.5-c/a for c,a in zip(FINISH_CENTER,FINISH_MM))+(0.,)
    g.link(g.v('ADD',coords,offset,4),finish.inputs['Vector'])
    tint,gloss,press_y=g.split(finish.outputs['Color'],6)
    press_x=finish.outputs['Alpha']
    v=g.v('MULTIPLY',uv,tuple(1000./d for d in MAP_MM)+(0.,),4)
    img=g.make('TexImage',6,'Local abrasion in aircraft coordinates')
    rake=g.make('TexImage',6,'Sides of the worn tracks')
    img.image,rake.image=rub_data()
    img.extension='CLIP'
    rake.extension='EXTEND'
    off=anchor-base.port(RUB_S,RUB_U)
    shift=tuple(.5+1000.*off.dot(Vector(axis))/size
                for axis,size in zip((SWEEP,AFT),MAP_MM))
    map_uv=g.v('ADD',v,(*shift,0.),5)
    for source in (img,rake):
        g.link(map_uv,source.inputs['Vector'])
    cuts=g.split(rake.outputs['Color'],7)
    wear,metal,primer=g.split(img.outputs['Color'],7)
    silver=img.outputs['Alpha']
    origin=base.port(base.HERO[1],TOUCH_U*MM)
    local=g.v('SUBTRACT',co,origin,1)
    plane=g.v('MULTIPLY',local,(1000./TOUCH_MM[0],-1000./TOUCH_MM[1],0.),2)
    trace=g.make('TexImage',4,'Driver and joint polish')
    trace.image=wiped_joint()
    trace.extension='EXTEND'
    g.link(g.v('ADD',plane,(.5,.5,0.),3),trace.inputs['Vector'])
    scuff,pull_x,pull_y=g.split(trace.outputs['Color'],5)
    wear=g.calc('MAXIMUM',wear,scuff,k=8)
    metal=g.calc('MAXIMUM',metal,g.product(scuff,.45,6),k=8)
    silver=g.calc('MAXIMUM',silver,trace.outputs['Alpha'],k=8)
    # The skin is drawn down to its backing next to each machined lip.
    # The enamel lies slightly proud next to the eased edges, then turns
    # down to meet the painted flats at the screws. The draw-down slopes
    # vary slowly along the joint with an occasional tighter ripple.
    t=g.product(station,202.,3)
    w=g.calc('EXPONENT',g.product(t,g.product(t,-.5,4),5),None,k=6)
    pressure=g.noise(P,15.,1,4,'Compression variations')
    ripple=g.noise(g.v('MULTIPLY',P,(1.,.34,.24),3),69.,2,4,'Polished shoulder')
    slope=g.add(g.factor(pressure,.142,-.041,5),g.factor(ripple,.162,-.081,5),6)
    slope=g.calc('MAXIMUM',slope,.009,k=7)
    stress=g.product(g.product(t,w,7),slope,8)
    span=g.calc('ABSOLUTE',station,None,k=3)
    reach=min(base.HERO[1]-base.HERO[0],base.HERO[2]-base.HERO[1])
    fade=g.factor(span,-2./reach,1.98,4)
    fade.node.use_clamp=True
    def match(value,original,k):
        return g.factor(fade,g.add(value,-original,k),original,k+1)
    spring=g.product(fade,g.factor(repl,-.44,1.,5),6)
    mottled=pressure
    strokes=g.noise(g.v('MULTIPLY',uv,(.14,1.,1.),4),26.,3,5,'Satin areas')
    bloom=g.calc('MAXIMUM',g.factor(strokes,.227,-.12,6),0.,k=7)
    coat=g.factor(repl,.009,.001+.065*128./255.,6)
    # Small islands of dry polish broaden and pale the reflected rim.
    veil=g.add(gloss,-128./255.,7)
    coat=g.add(coat,bloom,8)
    coat=g.calc('MAXIMUM',.029,g.factor(veil,.234,coat,9),k=10)
    # Keep the undercoat diffuse as the lacquer changes gloss. The earlier
    # low spots in the primer finish gave a grainy fringe in grazing paths.
    under=g.factor(veil,.076,g.factor(mottled,.092,.258,4),7)
    under=g.calc('MAXIMUM',under,.268,k=8)
    under=match(g.factor(veil,.214,under,9),base_rough,10)
    coat=match(coat,base_gloss,9)
    enamel=g.blend(repl,WHITE,WARM,4,'Replacement paint')
    enamel=g.v('SCALE',enamel,g.factor(mottled,.125,.9375,5),6)
    residue=g.add(tint,-128./255.,7)
    enamel=g.v('SCALE',enamel,g.factor(residue,-.72,.966,8),9)
    enamel=g.blend(fade,WHITE,enamel,7,'Blend at both outside joints')
    pigment=g.blend(metal,enamel,ALLOY,8,'Under the lacquer')
    pigment=g.blend(cuts[2],pigment,(.546,.583,.615),9,'Oxide on the flat of the rub')
    pigment=g.blend(rake.outputs['Alpha'],pigment,(.66,.71,.72),9,'Facets at worn edges')
    pigment=g.blend(primer,pigment,(.366,.222,.074),9,'Straw primer')
    satin_alloy=g.add(under,g.product(wear,.161,8),10)
    burnish=g.factor(silver,g.calc('SUBTRACT',.046,satin_alloy,k=11),satin_alloy,12)
    grain=base.world((Vector(SWEEP)+.081*Vector(AFT)).normalized())
    # Buffing is strongest on the crown and eases off towards the aft
    # gasket. Match the surrounding clear coat at both panel ends.
    polish=g.factor(fade,.889-base_coat,base_coat,6)
    # Thin peel over the slow spring of the formed sheet. Perturb the real
    # normal in two tangent directions, avoiding unstable pixel derivatives.
    normal=g.make('NewGeometry',7).outputs['Normal']
    for axis,pull in (((1.,0.,0.),pull_x),((0.,1.,0.),pull_y)):
        amount=g.factor(pull,2.*SEAT_SLOPE,-256./255.*SEAT_SLOPE,6)
        normal=g.v('ADD',normal,g.v('SCALE',tuple(base.world(axis)),amount,7),8)
    normal=g.v('ADD',normal,g.v('SCALE',tuple(base.world((0.,-1.,0.))),stress,9),10)
    # Vary the camber by the slope of the last pass in the forming die.
    # Keep it fixed on the metal. A narrower part of the sky should cross
    # the shoulder and broaden into the unworked paint either side.
    transverse=g.add(g.split(uv,4)[1],.0012,5)
    roll=g.product(transverse,1./SET_WIDTH,6)
    inv=g.calc('INVERSE_SQRT',g.factor(roll,roll,1.,7),None,k=8)
    lean=g.product(roll,inv,9)
    fall=g.product(transverse,1./SET_EASE,6)
    roundoff=g.calc('EXPONENT',g.product(fall,g.product(fall,-1.,6),7),None,k=8)
    curve=g.product(g.product(roundoff,lean,10),SET_SLOPE,11)
    # The common wing-flex track also inclines the reflected slit a
    # fraction on the rolled band. Only the optical normal changes.
    load=g.make('Value',8,'Port load • milliradians on the rolled band')
    load.outputs[0].default_value=0.
    bind_port_load(load.outputs[0])
    curve=g.factor(roundoff,g.product(load.outputs[0],.001,10),curve,11)
    polish=g.factor(g.product(fade,roundoff,9),.087,polish,10)
    polish=g.factor(veil,-.44,polish,11)
    polish=g.calc('MINIMUM',1.,polish,k=12)
    g.set(Base_Color=pigment,Metallic=g.factor(metal,.842,.055,8),
          Tangent=grain,Anisotropic=g.factor(metal,.43,.26,8),
          Coat_Weight=g.calc('MAXIMUM',.025,g.factor(wear,-.93,polish,11),k=12),
          Roughness=burnish,
          Coat_Roughness=g.add(coat,g.product(wear,.270,8),11))
    for i,axis in enumerate((SWEEP,AFT)):
        zero=-(128./255.)*(2.*SHEET_SLOPE+1./12.)
        roll_gradient=g.factor((press_x,press_y)[i],2.*SHEET_SLOPE,zero,8)
        slope=g.product(spring,g.factor(cuts[i],1./12.,roll_gradient,9),10)
        if i==1:
            slope=g.add(slope,g.product(curve,fade,11),12)
        tangent=g.v('SCALE',tuple(base.world(axis)),slope,11+i)
        normal=g.v('ADD',normal,tangent,12+i)
    normal=g.v('NORMALIZE',normal,None,14)
    g.set(Normal=normal)
    # Use the same optical slopes on the paint over a buried fitting.
    base_graph=Graph(shared_paint)
    coat=base_graph.make('Group',12,'RR58 return')
    coat.node_tree=g.tree
    for output in coat.outputs:
        if output.enabled and output.name in base_graph.p.inputs:
            base_graph.link(output,base_graph.p.inputs[output.name])
    base_graph.set(Coat_Normal=coat.outputs['Normal'])
    return g.tree

def fittings(surface):
    m=bpy.data.materials.new('RIB_Seal and buried countersinks')
    m.use_nodes=True
    g=Graph(m)
    field=g.make('Group',8,'Lacquer over the seal and fasteners')
    field.node_tree=surface
    def attr(name):
        a=g.make('Attribute',8)
        a.attribute_name=name
        return a.outputs
    patch=attr('RIB_Colour')
    rou,met,coat=g.split(attr('RIB_Response')['Color'],9)
    w=patch['Alpha']
    common=field.outputs
    def blend(k,target):
        diff=g.calc('SUBTRACT',target,common[k],k=11)
        return g.factor(diff,w,common[k],12)
    g.set(Base_Color=g.blend(w,common['Base Color'],patch['Color'],11),
          Roughness=blend('Roughness',rou),Metallic=blend('Metallic',met),
          Coat_Weight=blend('Coat Weight',coat),Normal=common['Normal'],
          Coat_Normal=common['Normal'],
          Coat_Roughness=blend('Coat Roughness',g.factor(rou,.31,-.032,10)))
    return m

# ----- Attachment to the common aerofoil -------------------------------------

class Return:
    """Sample the tessellated shared shell. The analytic camber can depart
    appreciably from it at the very first interval of the rolled edge."""
    def __init__(self):
        ob=bpy.data.objects[base.OGIVE]
        slot=ob.data.materials.find(base.skin('RIB').name)
        indices={j for p in ob.data.polygons if p.material_index==slot for j in p.vertices}
        rows={}
        for i in sorted(indices):
            v=ob.data.vertices[i]
            rows.setdefault(-v.co.y,[]).append((v.co.copy(),v.normal.copy()))
        self.s=sorted(rows)
        self.grid=[rows[s] for s in self.s]
        self.n=len(self.grid[0])-1
        self.us=[base.STRIP*(j/self.n)**2 for j in range(self.n+1)]
        self.mat=fittings(lacquer())
        self.col=bpy.data.collections.new('RIB')
        bpy.context.scene.collection.children.link(self.col)
    def at(self,s,u,h):
        j=min(self.n-1,max(0,bisect_right(self.us,u)-1))
        i=min(len(self.s)-2,max(0,bisect_right(self.s,s)-1))
        a=sat((s-self.s[i])/(self.s[i+1]-self.s[i]))
        b=sat((u-self.us[j])/(self.us[j+1]-self.us[j]))
        low,high=self.grid[i:i+2]
        p,n=(low[j][k].lerp(low[j+1][k],b).lerp(high[j][k].lerp(high[j+1][k],b),a) for k in (0,1))
        p.z+=h*MM
        return p,n.normalized()

class Part:
    """Tint and response are point fields. The alpha of RIB_Colour blends
    between those data and the shared lacquer beyond the machine cut.
    The bend factor eases detail normals back to the shell at the margins.
    """
    def __init__(self,shell):
        self.shell=shell
        self.verts=[]
        self.normals=[]
        self.faces=[]
        self.colour=[]
        self.response=[]
    def pt(self,s,u,h,c,rough=.27,met=.055,coat=.81,bend=1.,coverage=1.):
        p,n=self.shell.at(s,u,h)
        self.verts.append(p)
        self.normals.append((n,bend))
        self.colour.extend((*c,coverage))
        self.response.extend((rough,met,coat,1.))
        return len(self.verts)-1
    def grid(self,rows,closed=False,reverse=False):
        for A,B in zip(rows,rows[1:]):
            n=len(A)
            for i in range(n if closed else n-1):
                j=(i+1)%n
                f=(A[i],B[i],B[j],A[j])
                self.faces.append(f[::-1] if reverse else f)
    def finish(self,label):
        name='RIB_'+label
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.verts,[],self.faces)
        me.materials.append(self.shell.mat)
        me.polygons.foreach_set('use_smooth',[True]*len(self.faces))
        for key,d in [('RIB_Colour',self.colour),('RIB_Response',self.response)]:
            a=me.color_attributes.new(name=key,type='FLOAT_COLOR',domain='POINT')
            a.data.foreach_set('color',np.asarray(d,dtype='float32'))
        me.update()
        me.normals_split_custom_set_from_vertices([
            n.lerp(v.normal,w).normalized() for (n,w),v in zip(self.normals,me.vertices)])
        o=bpy.data.objects.new(name,me)
        self.shell.col.objects.link(o)
        o.parent=base.jet()
        base.flex(o)
        return o

# ----- Seals, shoulders and filled countersinks -------------------------------

def seal_values(u,r,h,q,w,center):
    side=1 if r>0 else -1
    wave=.47*sin(2.44*u+.394*side)+.19*sin(8.51*u)+.77*sin(.41*u+side)
    r *= (JOINT_SCALE[1] if center else 1.)*(1.+.052*wave+.022*cos(.064*u))
    h += .007*wave*sat(h*9.)
    # Small variations in the radius of the tool and in how flush the
    # section sits. Smooth out over the run between attachments.
    h *= 1.+side*.13+.14*sin(.052*u+side*.65)+.058*sin(.108*u)
    if center:
        # A hand-stoned shoulder broadens between the fastenings, with
        # finer flat spots at the termination of each stroke.
        seating = (.48*sin(.118*u+1.9*side)+.36*cos(.375*u+side*.82)
                   +.40*sin(.045*u)+.15*sin(1.20*u))
        ease = sat((abs(r)-.65)*1.28)*sat((4.2-abs(r))*.51)
        h += (.018*seating + .004*wave)*ease
        h *= 1.+.20*seating+.051*wave
        r *= 1.+.14*seating*sat(1.45-.21*abs(r))
        # Soft return over the seal bed. The outboard edge sits higher
        # than the inboard one. Retain the rolled highlight on the shoulder.
        edge = sat((abs(r)-.66)/.48)
        edge = edge*edge*(3.-2.*edge)
        h += (.085+.058*side)*edge*sat((5.0-abs(r))*.344)*(.91+.13*seating)
        for x,d,k in SQUEEZE:
            if k==side:
                pulse=exp(-((u-x)/d)**2)*(.96+.18*wave+.08*sin(u*1.83))
                bead=pulse*sat(1.83-abs(r)*.49)
                q = sat(q+bead*(1.-q))
                w*=1.-sat(bead)
                h += .163*pulse*exp(-((abs(r)-1.23)/.91)**2)
        for x,d in BRIDGES:
            # Thin, partly detached paint film stretched across the seam.
            # The tape pulled away obliquely and left a narrow fracture.
            slip = (u-x+.25*wave+.77*r)/d
            pulse = exp(-slip**4)*sat((4.8-abs(r))*.61)
            chip = sat(1.24-abs(r+.21-.78*slip+.33*wave)*3.57)*sat(1.-1.22*slip)
            q *= 1.-pulse*(1.-chip)
            w *= 1.-pulse
            tilt = .026 if x<240. else -.018
            h += pulse*(.227+.009*slip+tilt*r-.099*chip+.011*wave-h)
        for x,d,k in SCOURS:
            if k==side:
                pulse=exp(-((u-x)/d)**2)*sat(1.69-abs(r-1.65*side+.14*wave)*.88)
                w=sat(w+pulse*(1.14+.38*wave))
                h-=.028*pulse
    enamel=WARM if center and side>0 else WHITE
    tint=mix(enamel,SEAL,q*(.96+.061*wave))
    if center:
        # Intermittent contact on the crown of the lip.
        stone=sat(.37+.81*seating+.23*wave)*sat((3.9-abs(r))*.61)*sat((abs(r)-.72)*1.53)
        w=sat(w+.62*stone)
        return r,h,mix(tint,ALLOY,w),.273+.123*q-.195*w,.055+.085*q+.82*w,.97*(1.-q)*(1.-w)
    return r,h,mix(tint,ALLOY,w),.227+.148*q-.069*w,.055+.085*q+.75*w,.88*(1.-q)*(1.-w)

def aft_profile(s,r):
    """One-sided gasket, ending at u=.575. Read from aft to forward."""
    _,h,col,rough,met,coat=seal_values(2200.*s,*r,False)
    if s>base.HERO[1]:
        col=mix(col,WARM,.026*(1.-r[2]))
    # The blade left an uneven shoulder beside the old, compressed bead.
    # A small flat at each landing lightens where the edge was dressed.
    a = r[0]
    burnish = (.41+.25*cos(237.*s)+.21*sin(386.*s)+.1*cos(1794.*s))
    crest = sat((a-.47)*1.65)*sat((4.52-a)*.41)
    high=exp(-((s-5.464)/.066)**4)
    # Two stretches of the aft lip were stoned down nearly flat beside
    # filled heads. A much shorter bright part remains between them.
    done=.53*exp(-((s-5.467)/.0063)**2)+.27*exp(-((s-5.442)/.009)**2)
    blade=high*(.94+.38*burnish+.044*sin(s*802.))*(1.-done)
    land=exp(-((a-1.134)/.506)**2)
    h += crest*(.103+.073*burnish)*(1.-high)
    h += .255*blade*land
    cut=crest*sat((1.86-a)*2.2+.19)*(.36+.66*burnish)
    col=mix(col, ALLOY, cut)
    return (h,*col,max(.078,rough-.137*cut),met+.65*cut,coat*(1.-.84*cut),
            sat(1.76-.41*a),sat(2.05-.51*a))

def section(shell,s,index):
    part=Part(shell)
    center=index==1
    # Resolve small breaks in the paint across the centre seal.
    n=CROSS_STEPS[index]
    stations=set(END_MM*(j/n)**2 for j in range(n+1))
    if center:
        for x,d,*_ in SCOURS+BRIDGES+SQUEEZE:
            stations.update(x+.235*k for k in range(-38,39))
    shoulder=END_MM-PROFILE[-1][0]*AFT_SCALE
    stations=sorted(x for x in stations if x<shoulder-.12)
    stations=[x for i,x in enumerate(stations) if not i or x-stations[i-1]>.06]
    row_u=[(x,None) for x in stations]
    row_u.extend((END_MM-p[0]*AFT_SCALE,p) for p in reversed(PROFILE))
    across=(PROFILE,LIP,LIP[:len(PROFILE)])[index]
    rows=[]
    for u,p in row_u:
        row=[]
        for r,h,q,w in across:
            a,z,tint,rough,metal,coat=seal_values(u,r,h,q,w,center)
            a*=1. if center else JOINT_SCALE[index]
            # Taper out variations in width at the aft mitre.
            a+=(r*JOINT_SCALE[index]-a)*sat(1.-(shoulder-u)/8.)
            ss=s+a*MM
            # Ease the relief to zero as the lacquer rolls under.
            z*=min(1.,u/14.)*(1. if center else .68)
            bend=sat(1.92-.46*abs(r))*(.92+.075*sin(.064*u+.8))
            coverage=max(metal,sat(2.05-.51*abs(r))) if abs(r)<3.75 else 0.
            if center:
                # Set the cut angle in the paint at the edges of the breaks.
                for x,d in BRIDGES:
                    level=exp(-((u-x+.72*r)/d)**4)*sat(3.8-abs(r))
                    bend*=1.-.39*level
            if p is not None:
                # One sheet at the T. Continue the transverse seal through
                # the shoulder of the return. Meet its bed at the last row.
                cross=max(sat((abs(r)-1.1)*.35),sat((p[2]-.22)*1.54))
                section_data=(z,*tint,rough,metal,coat,bend,coverage)
                z,red,green,blue,rough,metal,coat,bend,coverage=mix(
                    section_data,aft_profile(ss,p),cross)
                tint=(red,green,blue)
            row.append(part.pt(ss,u*MM,z,tint,rough,metal,coat,bend,coverage))
        rows.append(row)
    part.grid(rows,reverse=True)
    part.finish(('Inboard joint','Two eased lips and compressed gasket','Outboard joint')[index])

def aft_joint(shell):
    part=Part(shell)
    r=PROFILE[-1][0]*MM
    for j in range(2):
        a=base.HERO[j]+JOINT_SCALE[j]*r
        b=base.HERO[j+1]-JOINT_SCALE[j+1]*r
        rows=[]
        for i in range(AFT_STEPS+1):
            s=a+(b-a)*i/AFT_STEPS
            row=[]
            for p in reversed(PROFILE):
                u=base.STRIP-AFT_SCALE*p[0]*MM
                z,red,green,blue,rough,met,coat,bend,coverage=aft_profile(s,p)
                row.append(part.pt(s,u,z,(red,green,blue),rough,met,coat,bend,coverage))
            rows.append(row)
        part.grid(rows)
    part.finish('Aft return')

def seat_wear(num,t):
    return .32*sin(t*2.+num*.72)+.16*sin(t*5.-num)+.085*cos(11*t+num)+.14*cos(7*t-num)

def seat_radius(num,t,rad):
    return rad*(1.+.035*seat_wear(num,t)+.007*sin(3*t+num))

def drive(part,uv,angles,angle,num):
    """Machined slot cut into the head with an eased, locally burred lip.
    Polar loops run from rounded rectangle to circle without a decal seam.
    """
    rows=[]
    for length,width,h,w in DRIVE:
        row=[]
        rim=[]
        for t in angles:
            a=t-angle
            c,q=cos(a),sin(a)
            r=((c/length)**6+(q/width)**6)**(-1/6)
            bite=exp(-((r*c-2.58)/.53)**2)*sat(q*10.)
            grain=.45*sin(14.7*r*c)+.32*sin(41*t)+.17*sin(75*t+num)
            r*=1.+.009*grain+.068*bite+.018*c
            if num>=LAP0:
                r*=.971
            rim.append(r)
            u,v=uv(sin(t)*r,cos(t)*r)
            z=h+(.009*grain+.022*bite)*w*(1.-.6*w)
            col=mix((.084,.086,.085),ALLOY,sat(w+.04*grain))
            z+=(.085+.017*sin(t*2.+num))*w
            row.append(part.pt(u,v,z,col,.439-.262*w+.017*grain-.06*bite,
                               .42+.45*w,.068,.84))
        rows.append(row)
    # Gently dome the middle of the exposed screw. Keep the two polished
    # ends of the slot but lap the high paint down on the opposite quadrant.
    for k in range(1,N_DRIVE_BLEND+1):
        w=k/(N_DRIVE_BLEND+1.)
        row=[]
        for t,edge in zip(angles,rim):
            # Interpolate to the actual oval seat. This prevents the last
            # land folding back at the narrow side of a smaller fitting.
            r=edge*(1.-w)+RINGS[2][0]*seat_radius(num,t,OPEN_RADIUS[num])*w
            u,v=uv(sin(t)*r,cos(t)*r)
            swirl=.55*sin(16*r+.5*cos(4*t))+.28*sin(21*t+2*r)
            coat=sat(.049+.32*w+.22*cos(t+num)+.063*swirl)
            if num>=LAP0: coat=sat(.63+.32*coat+.12*swirl)
            # Flat burnished lands either side of the slot. The inner
            # end retains a little overspray from the milled shoulder.
            sheen=sat(.60-.41*cos(t+num)+.17*swirl)
            # Thin asymmetric polished flat where a driver lifted out.
            # One third of the slot rim survives under enamel.
            wear=sat(.39+.56*cos(t*2.-angle)+.41*swirl)
            bevel=sat(1.-w*1.13)
            coat=sat(coat-wear*bevel*.62)
            col=mix((.682,.702,.726),WHITE,coat)
            h=.163-w*.084+.002*swirl+(.034+.014*cos(3.*t+num))*bevel*wear
            k_edge=.43+.27*wear
            if num>=LAP0:
                # A broad chamfer on the replacement screw. Let light
                # catch the flat between the drive and the head's rim.
                flat=exp(2.1*(cos(t-.07)-1.))
                h+=.096*flat*(.5-w)+.0037*swirl*flat
                coat=sat(coat-.31*flat+.085)
                col=mix((.683,.72,.747),WHITE,coat)
                k_edge=.62+.25*flat
                sheen=sat(sheen+.35*flat)
            row.append(part.pt(u,v,h,col,
                               .182+.051*coat-.114*sheen+.012*swirl,
                               .86-.74*coat,.17+.71*coat,k_edge))
        rows.append(row)
    centre=part.pt(*uv(0.,0.),.024,(.090,.096,.098),.43,.46,.05,.25)
    for i,a in enumerate(rows[0]):
        part.faces.append((centre,a,rows[0][(i+1)%len(angles)]))
    return rows

def filled_drive(part,uv,angles,rad,angle,hold,num):
    """Trace of the old slot under two unequal thicknesses of overspray."""
    rows=[]
    for length,width,z,p in ((.49,.057,.025,.95),(.58,.081,.035,.87),
                              (.63,.112,.061,.39),(.664,.133,.073,.215),
                              (.68,.172,.071,.12),(.707,.318,.062,.015)):
        row=[]
        for t in angles:
            x,y=cos(t-angle),sin(t-angle)
            r=((x/length)**6+(y/width)**6)**(-1./6.)
            run=sat(.69+.52*sin(2.3*r*x+.8)+.19*cos(t*7.))
            r*=rad*(1.+.025*sin(4.*t)+.019*cos(13.*t))
            # The brush left one rounded end full and the other distinct.
            c=mix(WHITE,SEAL,.16+hold*p*run)
            v=.059+(z-.059)*(.17+.84*hold*run)
            row.append(part.pt(*uv(r*sin(t),r*cos(t)),v,c,
                               .23+.13*p*run,.062+.19*p,.86-.47*p,.51*hold))
        rows.append(row)
    # Finish the painted land with an oval concentric with the seat.
    # A squared-off slot approaches the seat fastest on the diagonals.
    row=[]
    for t in angles:
        r=.792*seat_radius(num,t,rad)
        row.append(part.pt(*uv(r*sin(t),r*cos(t)),.058,mix(WHITE,SEAL,.16),
                           .231,.065,.85,.51*hold))
    rows.append(row)
    centre=part.pt(*uv(0.,0.),.036,mix(WHITE,SEAL,.32+hold*.59),.32,.18,.58,.36)
    for i,a in enumerate(rows[0]):
        part.faces.append((centre,a,rows[0][(i+1)%len(angles)]))
    return rows


def witness(num,t,r):
    """Four short off-centre tool slips. A cut and a finer return beside it."""
    if num not in TOOL:
        return 0.
    a=t-TOOL[num]
    curve=.72*(r-.98)+.13*sin(6*(r-.99))
    q=a-curve*(1. if num%2 else -1.)
    end=1.51+.13*cos(num*3.6)
    scratch=exp(-350*(1.-cos(q))-.5*((r-1.23)/.39)**2)
    twin=exp(-540*(1.-cos(q-.135))-((r-1.15)/.24)**2)
    nick=exp(-((r-1.043-.04*sin(9*a))/.143)**2-45*(1.-cos(a)))
    return sat(.70*nick+sat(1.-(r-end)*4.)*(.84*scratch+.43*twin))

def fastener(shell,s,u,pressure,num):
    part=Part(shell)
    x0=base.LE(s)+u
    coat=WARM if s>base.HERO[1] else WHITE
    exposed=num in OPEN
    small = num >= LAP0-len(BETWEEN)
    n=DRIVE_N if exposed else (TOOL_N if num in TOOL else (60 if small else PAINT_N))
    if num in FILLED: n=96
    radius=(3.93 if num<LAP0 else 4.85) if small else 5.43
    rad=OPEN_RADIUS.get(num,radius+.26*sin(42.1*num))
    if num==LAP0+3: rad=5.51
    if num==LAP0+4: rad=4.31
    def uv(a,b):
        ss=s-a*MM
        return ss,x0+b*MM-base.LE(ss)
    profile=RINGS
    angles=[tau*j/n for j in range(n)]
    if exposed:
        angles=[OPEN[num]+atan2(.446*sin(t),cos(t)) for t in angles]
        rows=drive(part,uv,angles,OPEN[num],num)
        profile=profile[2:]
    elif num in FILLED:
        angle,hold=FILLED[num]
        angles=[angle+atan2(.51*sin(t),cos(t)) for t in angles]
        rows=filled_drive(part,uv,angles,rad,angle,hold,num)
        profile=profile[2:]
    else:
        rows=[]
    if num in TOOL:
        profile=profile[:-3]+tuple((r,h,0.,0.) for r,h in DRAG)
    for r,h,d,w in profile:
        row=[]
        for t in angles:
            f=seat_wear(num,t)
            nick=witness(num,t,r)
            press=sat(pressure+.67*f+.13*sin(3*t-num*1.3))
            # Asymmetric paint meniscus round each seat. Weathered on the
            # side where a blade has caught it, flooded on the other.
            lateral=r*seat_radius(num,t,rad)
            a,b=uv(sin(t)*lateral,cos(t)*lateral)
            paint=sat((.953-r)*7.2+.37*f)
            bare=sat(.41*w+(.69+.21*f)*paint+.59*nick) if exposed else sat(.39*w*press+.58*nick)
            ring=exp(-((r-.965)/.094)**2)
            breadth=.27+.74*press
            shade=sat((d+.53*ring)*breadth*(.94+.21*f))
            # Dried seal and a sliver of undercoat at the countersink.
            bed=mix(SEAL,(.123,.119,.107),sat(.56*f+.54*ring))
            seated=mix(coat,bed,shade)
            # Pressure on a filled head turns the enamel slightly grey.
            inside=sat((1.-r)*8.)
            shadow=(.032+.23*pressure**2+.12*f)*inside
            if num>=LAP0: shadow*=1.36
            if not exposed:
                seated=mix(seated,SEAL,shadow)
            abraded=0.
            if num in (0,3,LAP0+3):
                abraded=sat((f+.14)*2.5)*exp(-((r-1.053)/.149)**2)
                bare=sat(bare+.87*abraded)
            # The high, turned-in lip takes the polish unevenly. Keep
            # a trace of seal deep in the narrow outside radius.
            raised=exp(-((r-.91)/.082)**2)
            if exposed:
                dressed=sat(.54+.53*cos(3.*t+.5*num)+.51*f)
                if num>=LAP0:
                    dressed=sat(dressed+.82*exp(6.*(cos(t-.02)-1.)))
                bare=sat(bare+.93*raised*dressed)
            else:
                dressed=.47*press*press
            col=mix(seated,ALLOY,bare*(1.-.43*ring))
            z=h*(.74+.20*pressure+.28*f)-.013*nick
            falloff=sat((1.43-r)*3.5)
            if exposed:
                bend=(.66+.18*dressed)*falloff
                z+=.025*paint+.047*raised*(.63+.4*dressed)
            else:
                z=.037+(z-.037)*(.44+.92*press)
                bend=sat(.36+.78*press**2+.53*nick)*falloff
            z+=.048*exp(-((r-1.077)/.088)**2)*breadth-.012*abraded
            if r>1.30: z=h-.012*nick
            cover=sat(5.6-3.98*r)
            metal_polish=sat(bare+.56*nick)*sat(1.-.78*ring)
            rough=max(.066,.256+.136*shade-.187*metal_polish+.027*f)
            row.append(part.pt(a,b,z,col,rough,
                               .055+.82*bare+.11*shade,sat(.812-.69*bare-.71*shade),
                               max(bend,.60*nick),max(cover,nick)))
        rows.append(row)
    part.grid(rows,closed=True)
    if not exposed and num not in FILLED:
        part.faces.append(tuple(rows[0]))
    part.finish(('Worn recess ' if exposed else 'Under paint ')+str(num+1).zfill(2))

def head_positions():
    for s,group in zip((base.HERO[1],base.HERO[1],base.HERO[0],base.HERO[2]),HEADS):
        for delta,u,p in group:
            yield s+delta*MM,u*MM,p
    for delta,u,p in BETWEEN:
        yield base.HERO[1]+delta*MM,u*MM,p
    yield from LAP

def heads(shell):
    for i,(s,u,pressure) in enumerate(head_positions()):
        fastener(shell,s,u,pressure,i)

def crown(shell):
    # Sand impacts are peened almost flat. Only a few show the primer under
    # the aluminium and an occasional broken edge reflects the blue sky.
    part=Part(shell)
    rng=np.random.default_rng(SEED+894)
    impacts=list(SAND)
    # Three little showers below the visible tangent of the crown. Keep
    # the leading one largest. The smaller pits trail in the slipstream.
    for s0,u0,count in ((5.6514,.155,11),(5.6667,.191,7),(5.6378,.1834,9)):
        x=base.LE(s0)+u0
        accepted=[]
        for n in range(count):
            r=float(rng.uniform(.48,.70) if n==0 else rng.uniform(.115,.36))
            for _ in range(10):
                a=float(rng.normal(0.,5.1)) if n else 0.
                b=float(rng.normal(4.,9.3)) if n else 0.
                ss=s0+MM*a
                u=x+MM*b-base.LE(ss)
                if (.128<u<.218 and ss<5.678 and
                    all((a-da)**2+(b-db)**2>(1.92*(r+p))**2 for da,db,p in accepted)):
                    impacts.append((ss-base.HERO[1],u,r))
                    accepted.append((a,b,r))
                    break
    for i,(ds,u,r) in enumerate(impacts):
        s=base.HERO[1]+ds
        x0=base.LE(s)+u
        rows=[]
        rod=float(rng.uniform(.78,1.37))
        scar=float(rng.uniform(.36,1.))
        # Pressed centre, struck lip, then uneventful enamel.
        for a,h,w in ((.17,.014,.91),(.59,.019,.81),(.83,.036,.58),
                      (1.,.061,.13),(1.24,.034,.03),(1.62,-.011,.0)):
            row=[]
            for j in range(N_PIT):
                t=tau*j/N_PIT
                b=r*a*(1.+.15*sin(3*t+i)-.12*sin(5*t+i)+.037*cos(8*t+i*.6))
                ss=s-MM*b*sin(t)*.88
                z=h*(.73+.41*r+.21*cos(t+i)+.12*sin(3*t+i))
                polished=sat((1.54-abs(a-.88)*5.)*(.42+.57*sin(t+i)))*scar
                c=mix(WHITE,(.232,.22,.204),w*scar)
                coverage=sat(4.17-a*2.79)
                row.append(part.pt(ss,x0+MM*b*cos(t)*rod-base.LE(ss),z,
                          mix(c,ALLOY,polished),.23+w*.23-.154*polished,
                          .06+.24*w+.56*polished,sat(.82-.75*w-.71*polished),
                          coverage,coverage))
            rows.append(row)
        part.grid(rows,closed=True)
        part.faces.append(tuple(rows[0]))
    part.finish('Peened enamel')


def build():
    """Install a single shared coating group and the seated detail meshes."""
    shell=Return()
    for i,s in enumerate(base.HERO):
        section(shell,s,i)
    aft_joint(shell)
    heads(shell)
    crown(shell)
    base.clear_marks('RIB')
