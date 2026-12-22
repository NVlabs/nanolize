"""Still open | the side lane. Local metres. Geometry grouped by assembly.
Cameras are south-west of the lane. The tiny sliver left of the service pole
is the only glimpse of the handcart. Keep loads low against EAST's window.

The survey and random seeds are below. build() at bottom is the assembly list.
Motion is stored on shape keys (joined shoots, laundry, basket leeks), keyed
transforms (floaters and umbrella), noise modifiers and water node trees.
Parts batches small pieces with their real dimensions and bevel widths.
All geometries and shaders are self-contained after saving.

"""
import math, random
from math import sin, cos, pi, tau
import bpy
from mathutils import Vector, Euler
import base as B, shared as S, craft

SEED = 91886
N_FLAGS_ROWS = math.ceil(B.LANE_END / S.PITCH[1])
N_BROKEN = 12
N_WET = 18
N_SCRAPS = 96
N_TRACKS = 6
N_HOUSES = 4
N_CRATES = 8
N_BASKETS = 11
X0,X1=B.LANE_X
END=B.LANE_END
Z=B.ROAD_Z
O=S.ZERO
V=Vector
P='LANE_'
rng=random.Random(SEED)
u=rng.uniform
pick=rng.choice
M={}

# Placement tables. B.LANE_PLANT is the tall one at the corner. The second
# visible plant (index 2) projects into the far-right strip of S2.
DRAINS=(X0+.119,X1-.119)
GRATES=((0,.256),(1,.39),(1,1.62),(0,2.85),(1,3.48),(0,6.93),(1,7.9),(0,11.8),(1,17.4))
COVERS=((0,1.2),(1,2.75),(0,5.35),(1,5.16),(1,6.42))

# Small gradients at the margins only. Grazing angles reveal as little as a
# fraction of a millimetre of vertical noise across the middle as dark facets.
NEAR_SKINS=((2.73,.608,.447,.519),(3.448,1.538,.471,.946),(4.094,.822,.206,.631),
    (3.657,3.36,.47,.883),(2.678,1.97,.31,.427),(3.16,4.894,.579,.861),
    (3.133,.177,.347,.139),(3.745,.28,.235,.212),(2.715,3.205,.363,.625))

# Pot centres, height, top radius, approximate spread, shoot length, habit.
# The principal clump is pulled out over the light, clear of the glass behind it.
POTS=(
    (*B.LANE_PLANT[:2], .444,.224,.49,1.51,'canna'),
    (4.391,1.163, .273,.145,.254,.43,'palm'),
    (4.223,2.355, .351,.179,.37,.85,'shrub'),
    (2.164,1.215, .245,.141,.192,.58,'shrub'),
    (2.216,2.42, .312,.166,.227,.80,'palm'),
    (4.351,5.79, .395,.209,.338,.92,'shrub'),
    (4.188,6.27, .239,.150,.336,.53,'palm'),
    (2.184,7.93, .382,.155,.214,.68,'shrub'),
    (4.30,9.576, .287,.19,.352,1.25,'canna'),
    (2.214,14.00,.32,.18,.26,.78,'palm'))
SHOOTS=(6,3,6,4,4,5,4,3,4,3)
FOLIAGE=(26,24,66,36,32,40,24,24,16,36)
# Low frequencies are common to all leaves, higher ones staggered by shoot.
GUST=((-18,.38),(0,.21),(10,.39),(21,.92),(29,.42),(38,.55),(49,.19),
      (56,.09),(63,.29),(72,.74),(76,.61),(83,.97),(93,.36),(102,.56),
      (111,.29),(121,.14),(134,.57),(145,.46))

# The earthen pickle jars retain hairline cracks darkened by their contents.
JARS=((2.186,.24,.169,.484,'pickle'),(2.145,3.477,.13,.357,'umber'),
      (2.146,4.711,.134,.426,'terracotta'),(4.283,8.326,.273,.661,'umber'),
      (2.269,10.338,.246,.534,'pickle'))

BROOMS=((2.173,.517,1.443,.127),(2.245,2.879,1.184,-.099),(4.317,6.798,1.34,.186))

# Short clumps growing out of silt where the slabs meet the gully.
JOINT_GROWTH=((4.364,.139),(4.396,.198),(4.41,.744),(4.394,1.293),
              (4.382,1.989),(4.392,2.659),(2.214,.329),(2.209,1.582),
              (4.396,3.17),(2.21,2.149),(4.396,5.369),(4.391,6.558))

N_JARS, N_BROOMS, N_POTS = len(JARS), len(BROOMS), len(POTS)
N_GRATES, N_COVERS = len(GRATES), len(COVERS)
N_BRANCHES, N_LEAVES = sum(SHOOTS), sum(FOLIAGE)
N_INLETS = len(DRAINS)
N_SPANS = len(B.WIRE_ANCHORS)*3
BULB_WATTS = 12.
SERVICE_5500 = (1.,.91,.818)
# All random streams are local. Offsets keep changes in one group from
# changing the shapes of the others.
FLAGS_SEED, PLANT_SEED, HOUSES_SEED = SEED+1, SEED+2, SEED+9
JARS_SEED, BROOM_SEED, SCRAP_SEED = SEED+11, SEED+12, SEED+13
BASKETS_SEED, SKIN_SEED, RAIN_SEED, RUNOFF_SEED = SEED+15, SEED+16, SEED+17, SEED+18

# MESH, CURVE AND MATERIAL HELPERS

def empty(name,pt=O,rot=O,parent=None):
    return S._obj(P+name,None,pt,rot,parent,col)

class Parts:
    """Faceted metalwork, sawn boards etc. One batch per bevel size."""
    def __init__(self):
        self.v=[]; self.f=[]; self.m=[]; self.idx=[]; self.smooth=[]; self.lamina={}
    def add(self,v,f,m,smooth=False):
        k=len(self.v)
        self.v.extend(v)
        if isinstance(m,str): m=M[m]
        if m not in self.m: self.m.append(m)
        i=self.m.index(m)
        for face in f:
            self.f.append(tuple(k+j for j in face))
            self.idx.append(i)
            self.smooth.append(smooth)
    def panels(self,v,panels):
        """Keep normal interpolation and a continuous edge at the colour changes."""
        start=len(self.v)
        self.v.extend(v)
        for face,material in panels:
            m=M[material]
            if m not in self.m:self.m.append(m)
            self.f.append(tuple(start+i for i in face))
            self.idx.append(self.m.index(m)); self.smooth.append(True)
    def box(self,p,d,m,rot=None):
        if rot:
            a=Euler(rot).to_matrix()
            v=[a@V(q)+V(p) for q in S._cuboid(O,d)]
        else: v=S._cuboid(p,d)
        self.add(v,S._FACES,m)
    def rod(self,a,b,r,m,n=8,r2=None):
        a,b=V(a),V(b)
        axis=(b-a).normalized()
        e=axis.orthogonal().normalized()
        t=axis.cross(e)
        ring=[e*cos(i*tau/n)+t*sin(i*tau/n) for i in range(n)]
        v=[a+r*q for q in ring]+[b+(r if r2 is None else r2)*q for q in ring]
        f=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
        f.extend((tuple(reversed(range(n))),tuple(range(n,n*2))))
        self.add(v,f,m)
    def done(self,name,bevel=0,parent=None,pt=O,rot=O):
        ob=S._mesh(P+name,self.v,self.f,self.m[0],pt,rot,parent,col)
        for m in self.m[1:]: ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',self.idx)
        ob.data.polygons.foreach_set('use_smooth',self.smooth)
        if self.lamina:
            attr=ob.data.attributes.new(P+'lamina','FLOAT_VECTOR','POINT')
            attr.data.foreach_set('vector',[v for i in range(len(self.v)) for v in self.lamina.get(i,O)])
        if bevel:
            mod=ob.modifiers.new(P+'soften','BEVEL')
            mod.width=bevel
            mod.segments=1 if bevel<=.002 or name in ('board door','warped casement','gable and cornice','court laundry and leaks') else 2
            mod.harden_normals=True
            mod.use_clamp_overlap=False; mod.limit_method='ANGLE'
        return ob

def wire(name,parent,pts,r,m,loop=False,res=0):
    o=S._wire(P+name,parent,M[m],pts,r,loop)
    o.data.bevel_resolution=res
    return o

def lathe(name,parent,prof,mats,pt=O,n=24,rot=O,warp=None):
    return S._turn(P+name,prof,[M[m] for m in mats.split()],pt,rot,parent,col,n,warp)

def hoop(parent,pt,r,w,m,n=32,rot=O):
    return lathe('hoop',parent,[(r+w*cos(i*pi/3),w*sin(i*pi/3)) for i in range(7)],m,pt,n,rot)

def paint():
    def mat(key,h,rough=.51,met=0,grain=15,depth=.0005,stretch=(1,1,1),wear=None,coat=.12,var=.49):
        M[key]=S._mat(P+key,h,rough,met,grain,depth,stretch,wear,coat,var)
    for i,h in enumerate((S.SLATE,'#485052','#565D60','#64645E','#484949')):
        M['flag'+str(i)]=S.wet_stone(P+str(i)+'_',h)
    mat('patch','#938973',.39,0,31,.00137,(1,1.7,1),'#625B4A',.54)
    mat('joint','#332D25',.63,grain=39,depth=.0023)
    mat('mud','#72533A',.56,grain=37,depth=.0006)
    mat('grit','#98836B',.62)
    mat('moss','#41452E',.68)
    mat('iron','#3C3931',.44,.67,23,.00072,wear='#964E2B',coat=.24)
    mat('zinc','#958E7B',.36,.62,18,.0006,wear='#574335',coat=.22)
    mat('rust','#644236',.52,.42,12,.001,wear='#342C28')
    mat('cable','#262729',.4,.08,17,.00021)
    mat('glaze',S.RICE,.29,0,27,.0001,wear='#976C48',coat=.42,var=.22)
    mat('teal',S.BOTTLE,.37,.28,11,.0007,wear='#6A452F',coat=.32)
    mat('blue','#405A75',.34,.19,15,.0004,wear='#604434',coat=.3)
    mat('brass','#AD8049',.38,.68,30,.00026,wear='#4F5243')
    mat('reed','#E1BD74',.53,0,32,.0005,(1,1,4),'#97743D')
    mat('fibre','#AB7646',.51,0,24,.00045,(1,1,5),'#6E4529')
    mat('sisal','#A48A60',.64,grain=63)
    mat('string','#803A22',.6,grain=35)
    mat('rose','#AA4832',.35,.15,15,.00042,wear='#66482E')
    mat('terracotta','#97583D',.56,0,10,.00063,(1,1,5),'#614539',.26)
    mat('umber','#553021',.31,.03,7,.00046,(1,1,4),'#976E4A',.56)
    mat('pickle','#5B6344',.26,0,8,.00055,(1,1,4),'#7F5637',.48)
    mat('trunk','#767143',.52,0,17,.0007,(2,2,.24),'#A08C62')
    mat('petiole','#91A546',.39,grain=12,coat=.29)
    for i,h in enumerate(('#3C662D','#4E7D36','#799339','#284D2C','#688F42',S.SHOOT,'#97702E')):
        mat('leaf'+str(i),h,.38,0,11,.00011,wear='#63512B',coat=.42,var=.37)
    for i,h in enumerate((S.TEA,'#A7754A','#654333','#99765C','#785C48')):
        mat('wood'+str(i),h,.54,0,14,.00068,(.22,2,3),'#AC8562',.18)
    mat('post','#65473A',.5,0,11,.0008,(2,2,.23),'#977E62')
    mat('pane','#405052',.24,.18,8,.00026,(2,1,.25),coat=.53)
    for i,h in enumerate(('#A6947B','#A09B88','#947465','#877D6A','#AA9076')):
        M['lime'+str(i)]=craft.grime(S.plaster(P+str(i)+'_',h),height=1.5,amount=.87,seed=i+6)
    for key,h in zip(['canvas','oilcloth','linen'],['#797456','#375363','#BBAD8D']):
        mat(key,h,.55,0,9,.00071,wear='#625444',coat=.23)
    for k in ('terracotta','umber','iron','post','teal','pickle'):
        craft.grime(M[k],amount=.67,height=.39,seed=4)
    water_material('stream',.012)
    water_material('pool',.0012)
    M['glint']=S._mat(P+'bubble film','#A1B3AD',.14,0,42,.00022,coat=.68)
    M['swirl']=S._mat(P+'crest','#536269',.077,0,12,.00022,coat=.72)

def water_material(key,speed):
    m=M[key]=S._mat(P+key,'#343E42',.095,0,0,coat=.84)
    nt=m.node_tree; p=craft.principled(m)
    p.inputs['Coat IOR'].default_value=1.333
    p.inputs['Coat Roughness'].default_value=.049
    c=nt.nodes.new('ShaderNodeTexCoord')
    mp=nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value=(1.85,.54,1) if key=='stream' else (1,1,1)
    nt.links.new(c.outputs['Object'],mp.inputs['Vector'])
    craft.drift(mp.inputs['Location'],'default_value',1,speed)
    n=nt.nodes.new('ShaderNodeTexNoise')
    n.noise_dimensions='4D'
    n.inputs['Scale'].default_value=17 if key=='stream' else 6.8
    n.inputs['Detail'].default_value=3.
    craft.drift(n.inputs['W'],'default_value',None,.036 if key=='stream' else .014)
    nt.links.new(mp.outputs[0],n.inputs[0])
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=.55
    b.inputs['Distance'].default_value=.0021 if key=='stream' else .0016
    nt.links.new(n.outputs['Fac'],b.inputs['Height'])
    for s in ('Normal','Coat Normal'): nt.links.new(b.outputs[0],p.inputs[s])
    for i,node in enumerate((c,mp,n,b)): node.location=(-1170+210*i,-120)


# PRACTICAL AND CROSS WIRES
def lamp():
    x,y,z=B.LANE_POLE
    a,b,h=B.LANE_BULB
    pole=empty('service pole',B.LANE_POLE)
    q=Parts()
    q.rod(O,(0,0,2.83),.047,'standard',24,.033)
    for zz,w,d,m in ((0,.078,.18,'iron'),(.17,.085,.042,'rust'),(.21,.063,.16,'zinc'),(.36,.065,.028,'rust'),(1.24,.045,.043,'zinc'),(2.48,.042,.045,'zinc'),(2.765,.046,.043,'iron')):
        q.rod((0,0,zz),(0,0,zz+d),w,m,16)
    q.rod((0,0,2.49),(-.226,0,2.782),.014,'zinc',10)
    q.rod((0,0,2.784),(a-x,0,2.784),.022,'standard',14)
    q.rod((a-x,0,2.79),(a-x,0,2.69),.029,'iron',14)
    q.done('iron standard',.0018,pole)
    wire('supply',pole,[(.01,-.05,.18),(-.027,-.045,1.2),(-.015,-.052,1.92),(.035,-.03,2.6),(.021,-.02,2.84),(-.045,0,2.87),(-.245,.024,2.815),(a-x,0,2.779)],.008,'cable')
    lathe('fluted socket',pole,[(0,.029),(.021,.029),(.027,.055),(.034,.06),(.034,.083),(.026,.086),(.029,.117),(0,.118)],'glaze',(a-x,0,h))
    lathe('tin shield',pole,[(.025,.092),(.052,.088),(.076,.056),(.155,.006),(.161,.001),(.161,-.008),(.157,-.012,1),(.153,-.009),(.154,.001),(.07,.05),(.025,.086)],'blue glaze',(a-x,0,h),40)
    hoop(pole,(a-x,0,h-.008),.159,.003,'iron')
    M['opal']=S._mat(P+'EMIT_service',S.RICE,.31,emit=(SERVICE_5500,6.8))
    S._hot_core(M['opal'],SERVICE_5500,5.4,True)
    bulb=lathe('opal',pole,[(0,-.049),(.019,-.044),(.032,-.03),(.037,-.01),(.035,.012),(.021,.037),(0,.04)],'opal',(a-x,0,h))
    bulb.visible_shadow=False
    ld=bpy.data.lights.new(P+'LAMP_service','POINT')
    ld.energy=BULB_WATTS; ld.color=SERVICE_5500; ld.shadow_soft_size=.041
    S._obj(ld.name,ld,(a,b,h),O,None,col)

def wires():
    anchors=empty('service runs')
    parts=Parts()
    for j,(p1,p2) in enumerate(B.WIRE_ANCHORS):
        if j in (0,2): weather_cap(parts,p2)
        for x,y,z in (p1,p2):
            sign=1 if x==X0 else -1
            parts.box((x+sign*.018,y,z+.087),(.036,.25,.405),'iron')
            for v in (-.064,.24):
                parts.rod((x,y,z+v),(x+.056*sign,y,z+v),.02,'zinc',6)
        for i,(dz,dy) in enumerate(((0,0),(.08,.048),(.205,-.077))):
            pts=[]
            for x,y,z in (p1,p2):
                sign=1 if x==X0 else -1
                p=(x+sign*.146,y+dy,z+dz)
                pts.append(V(p))
                parts.rod((x+sign*.034,p[1],p[2]),p,.012,'rust')
                for d,r in ((.081,.034),(.099,.027),(.123,.034)):
                    parts.rod((x+sign*d,p[1],p[2]),(x+sign*(d+.021),p[1],p[2]),r,'glaze',12)
            sag=u(.08,.235)
            sweep=u(-.105,.079)
            line=[pts[0].lerp(pts[1],t)+V((0,sweep,-sag))*4*t*(1-t) for t in (k/28 for k in range(29))]
            cable_ends(parts,anchors,line,j*3+i)
            wire('crossing',anchors,line,[.011,.006,.008][i],'cable',res=1)
    parts.done('spool porcelain',.0015,anchors)


# LANE SURFACES AND FLOW
def paving():
    rng.seed(FLAGS_SEED)
    p=Parts()
    a,b=X0+.204,X1-.204
    dx,dy=S.PITCH
    flags=['flag'+str(i) for i in range(5)]
    chipped=set(rng.sample(range(15),N_BROKEN-3)+[17,27,46])
    for j in range(N_FLAGS_ROWS):
        y=j*dy
        xs=[a]+[x for x in (dx*(i+.5*(j%2)) for i in range(4,8)) if a+.104<x<b-.104]+[b]
        split=rng.randrange(len(xs)-1)
        for i,(l,r) in enumerate(zip(xs,xs[1:])):
            x0,x1=l+.005,r-.005
            y0,y1=y+.005,min(END,y+dy)-.005
            z=u(-.0019,.0018)+Z
            v=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
            if j in chipped and split==i:
                v=v[i%4:]+v[:i%4]
                x,t=v[0]
                def edge(k):
                    dx,dt=v[k][0]-x,v[k][1]-t
                    return (x+math.copysign(u(.048,.119),dx) if dx else x,
                            t+math.copysign(u(.04,.109),dt) if dt else t)
                c,d=edge(-1),edge(1)
                p.add([(x,t,z-.004),(d[0],d[1],z-.005),(c[0],c[1],z-.008)],[(0,1,2)],pick(flags))
                v=[c,d]+v[1:]
            k=len(v)
            verts=[(x+u(-.002,.002),t+u(-.002,.002),z) for x,t in v]
            verts.extend((x,t,z-.061) for x,t in v)
            f=[tuple(range(k)),tuple(reversed(range(k,k*2)))]
            f.extend((i,i+k,k+(i+1)%k,(i+1)%k) for i in range(k))
            hue=pick(flags)
            if j==1 and i==2: hue='patch'
            p.add(verts,f,hue)
    p.done('slate flags',.0053)
    bed=Parts()
    bed.box(((a+b)/2,END/2,Z-.059),(b-a,END,.081),'joint')
    for x in DRAINS:
        bed.box((x,END/2,Z-.083),(.234,END,.03),'joint')
    for x in (X0+.008,X1-.008):
        bed.box((x,END*.5,Z-.023),(.016,END,.071),'joint')
    bed.done('silt bed')
    kerb=Parts()
    for x in (X0+.022,X1-.022):
        for j in range(35):
            kerb.box((x,(j+.5)*END/35,Z-.037),(.044,END/35-.006,.078+u(-.006,.006)),pick(flags))
    kerb.done('gully brick',.004)
    drains()
    pools()

def drains():
    p=Parts(); q=Parts(); bars=Parts()
    for x in DRAINS: p.box((x,END/2,Z-.024),(.173,END,.027),'stream')
    p.done('current')
    for i,y in COVERS:
        x=DRAINS[i]
        q.box((x,y,Z-.021),(.17,.56,.048),'flag2')
        q.box((x,y+.18,Z+.003),(.067,.015,.002),'iron')
    q.done('drain covers',.003)
    for k,(i,y) in enumerate(GRATES):
        x=DRAINS[i]
        for s in [-1,1]:
            bars.box((x+.076*s,y,Z-.009),(.017,.38,.022),'rust')
            bars.box((x,y+.183*s,Z-.01),(.15,.014,.023),'iron')
            bars.rod((x+s*.074,y+.162,Z-.002),(x+s*.074,y+.162,Z+.005),.006,'zinc',6)
        for j in range(9):
            bars.box((x,y+(j-4)*.041,Z-.007+u(-.001,.001)),(.144,.012,.017),pick(['iron','iron','rust']),(0,u(-.03,.03),u(-.08,.08)))
    bars.done('grates',.0016)

def pools():
    p=Parts()
    rr=random.Random(SKIN_SEED)
    for i in range(N_WET):
        x,y,w,d=(NEAR_SKINS[i] if i<len(NEAR_SKINS) else (u(2.8,3.79),5.2+(i-8)*1.57,u(.19,.47),u(.46,1.04)))
        z=B.WATER_SKIN_Z-.000088*i
        for j in range(4 if i<9 else 1):
            if j:
                a=rr.uniform(0,tau)
                cx=x+w*cos(a); cy=y+d*sin(a)
                rw=w*rr.uniform(.055,.19); rd=d*rr.uniform(.061,.15)
                if not X0+.215+rw<cx<X1-.215-rw or cy<.005+rd:continue
            else: cx=x; cy=y; rw=w; rd=d
            m=72 if not j and i<9 else 23
            v=[(cx,cy,z-j*.00014)]
            phase=rr.uniform(0,tau)
            for k in range(m):
                a=k*tau/m
                tooth=rr.uniform(-.107,.086)
                wave=1+.127*sin(5*a+phase)+.107*cos(3*a)+.056*sin(11*a+phase)
                margin=wave+tooth
                for t,dz in ((.57,-.000025),(.86,-.00012),(.956,-.00049),(1.,-.0032)):
                    rad=margin*t
                    xx=min(X1-.206,max(X0+.206,cx+rw*cos(a)*rad))
                    yy=max(.002,cy+rd*sin(a)*rad)
                    v.append((xx,yy,z+dz-j*.00014))
            f=[]
            for k in range(m):
                a=1+k*4; b=1+((k+1)%m)*4
                f.append((0,a,b))
                f.extend((a+j,a+j+1,b+j+1,b+j) for j in range(3))
            p.add(v,f,'pool',True)
    p.done('shallow skins')
    ripples()
    runoff()

def ripples():
    """Double capillary waves only in the alley puddles north of ROAD."""
    rr=random.Random(RAIN_SEED)
    for i,(x,y,w,d) in enumerate(NEAR_SKINS):
        for j in range(2 if i<4 else 1):
            radius=min(.177,w*.49,d*.45)
            p=Parts()
            v=[]
            n=35
            for k in range(n):
                a=k*tau/n
                r=radius*(1+.024*cos(a*4+i)+.016*sin(a*7+j))
                for width,h in ((.701,-.0011),(.793,.0023),(.88,-.0007),(.94,.00389),(.996,-.0011)):
                    v.append((r*cos(a)*width,r*sin(a)*width,h))
            p.add(v,[(5*k+s,5*k+s+1,5*((k+1)%n)+s+1,5*((k+1)%n)+s) for k in range(n) for s in range(4)],'swirl',True)
            # Bubbles skim just ahead of the wave, swept into small strings.
            for k in range(n):
                a=k*tau/n
                if sin(a*3+2*i)<-.36 or cos(a*9+j)<-.49: continue
                pt=V(v[5*k+3])
                along=V((-sin(a),cos(a),0))
                out=V((cos(a),sin(a),0))
                bead_width=.003+.002*cos(k*3)
                p.add([pt-along*.009,pt-out*bead_width,pt+along*.014,pt+out*bead_width,pt+V((0,0,.0013))],
                      [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],'glint',True)
            z=B.WATER_SKIN_Z-.000088*i
            ob=p.done('rain wave',pt=(x+rr.uniform(-w*.244,w*.244),y+rr.uniform(-d*.28,d*.28),z))
            period=rr.randrange(24,39)
            duration=rr.randint(14,23)
            start=rr.randrange(0,period)
            if i in (0,1,2,3,5,7):
                splash(V(ob.location),start,period,RAIN_SEED+24*i+j)
            for t,k,amp in ((0,.07,.013),(1,.106,.92),(duration*.31,.42,.78),(duration*.77,.855,.52),(duration,1,.015),(duration+1,1,.001),(period-1,.07,.001),(period,.07,.013)):
                ob.scale=(k,k,amp)
                ob.location.z=z+(.000093 if amp>.02 else -.00069)
                ob.keyframe_insert('scale',frame=t+start)
                ob.keyframe_insert('location',index=2,frame=t+start)
            for fc in ob.animation_data.action.fcurves:
                fc.modifiers.new('CYCLES')
                for key in fc.keyframe_points:key.interpolation='LINEAR'

def runoff():
    # Small jets leaving the grates, broken arcs pinned against the blockage,
    # and plant fragments drifting into the next crossbar.
    r=random.Random(RUNOFF_SEED)
    q=Parts()
    for i,y in GRATES[:6]:
        x=DRAINS[i]
        for j in range(11):
            a=r.uniform(-.068,.068)
            b=y-.186+r.uniform(-.024,.007)
            t=min(b-.003,r.uniform(.06,.184))
            v=[]
            for k in range(6):
                u0=k/5
                xx=x+a+.006*sin(4*u0+j)
                v.extend([(xx+s*.0047,b-u0*t,Z-.0107+(.0019 if s==0 else -.0002)*(1-u0)) for s in (-1,0,1)])
            q.add(v,[(k,k+3,k+4,k+1) for k in range(15) if k%3!=2],'stream',True)
    q.done('grate eddies')
    for k,(side,start,drift) in enumerate(((1,1.31,.56),(1,1.072,.42),(0,2.486,.851),(1,4.67,.88),(0,.817,.34))):
        x=DRAINS[side]+r.uniform(-.026,.026)
        p=Parts()
        blade(p,V(O),-pi/2+r.uniform(-.49,.32),r.uniform(.037,.068),.014,.17,.188,.048,
              'leaf6' if k%2 else 'fibre')
        ob=p.done('drifting leaf')
        for f in (-14,8,28,54,68,93,124,146):
            t=(f+14)/160
            ob.location=(x+.013*sin(k+9*t),start-drift*(t-.031*sin(t*9)),Z-.0101+.00037*cos(t*8))
            ob.rotation_euler.z=.51*cos(t*8+k)
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',index=2,frame=f)


# REAR ROW AND END COURT
def sash(parent,pt,w,h,tilt):
    q=Parts()
    q.box((0,-.027,0),(w,.065,h),'post')
    q.box((0,-.068,0),(w-.13,.025,h-.12),'pane')
    for s in (-1,1):
        q.box((s*(w/2-.036),-.095,0),(.078,.07,h),'teal')
        q.box((0,-.108,s*(h/2-.04)),(w+.015,.087,.08),'wood3')
    q.box((0,-.156,-h/2-.034),(w+.26,.32,.085),'flag2')
    for i in range(-1,2):
        q.box((i*w/4,-.094,0),(.034,.045,h-.12),'post')
    q.box((0,-.102,h*.13),(w,.044,.049),'wood2',(0,-tilt*.7,0))
    # A real rack of the frame in addition to the out-of-level sill.
    # One brace and the lock plate on each side of the stile.
    shear=math.copysign(.011+abs(tilt)*.47,tilt)
    q.v=[(x+z*shear,y+shear*.45*(x/w)*z,z+shear*x*.24) for x,y,z in q.v]
    for s in (-1,1):
        q.box((s*(w*.5-.05),-.137,h*.216),(.071,.021,.144),'rust',(0,tilt*.74,0))
        q.box((s*w*.248,-.139,h*.124),(.113,.029,.025),'brass',(0,-tilt,0))
    if tilt<0:
        for i in range(6):
            q.box((0,-.135,h*(.194+i*.05)),(w-.156,.055,.038),'wood4' if i!=2 else 'post',(.44,tilt,0))
    q.done('warped casement',.004,parent,pt,(0,tilt,0))

def door(parent,pt,w):
    q=Parts()
    for i in range(8):
        q.box(((i-3.5)*w/8,-.043,1.113),(w/8-.006,.088,2.22),pick(['post','post','wood2','wood0']))
    for s in (-1,1):
        q.box((s*w*.54,-.06,1.142),(.105,.175,2.29),'teal')
        q.box((s*.087,-.108,1.1),(.054,.057,.152),'brass')
        q.box((0,-.108,1.12+s*.793),(w,.056,.115),'wood2')
    q.box((0,-.092,2.27),(w+.31,.21,.134),'teal')
    q.done('board door',.006,parent,pt)

def downpipe(parent,x,h,i):
    q=Parts()
    wire('downpipe',parent,[(x,-.17,.07),(x,-.076,.19),(x,-.076,h-.32),(x,-.231,h-.12),(x,-.231,h)],.051,'zinc',res=2)
    for k in range(7 if i<4 else 6):
        z=.38+k*(h-.85)/6
        q.rod((x,-.076,z),(x,-.076,z+.048),.061,'iron',10)
        q.box((x,-.044,z),(.168,.084,.028),'rust')
    if i:
        # Two flared halves of a socket split obliquely above the outlet.
        n=16
        for s in (-1,1):
            v=[]
            for k in range(n):
                a=tau*k/n
                edge=1.387+.024*cos(a)+.003*cos(4*a+i)
                for radius,z in ((.052,edge+s*.006),(.065,edge+s*.006),
                                 (.058,edge+s*.022),(.054,1.386+s*.083)):
                    v.append((x+radius*cos(a),-.076+radius*sin(a),z))
            for k in range(n):
                j=4*k; l=4*((k+1)%n)
                for a in range(3):
                    face=(j+a,l+a,l+a+1,j+a+1)
                    q.add([v[t] for t in face],[(0,1,2,3) if s>0 else (3,2,1,0)],
                          'rust' if a==0 or k in (11,12) else 'zinc',True)
    q.done('pipe bands',.002,parent)

def distance():
    rng.seed(HOUSES_SEED)
    y0,y1=B.LANE_REAR_Y
    for j in range(N_HOUSES+1):
        end=(j==N_HOUSES)
        if not end:
            l,r=[y0,9.38,13.71,17.32,y1][j:j+2]
            w,d=r-l,B.SHOP_X[1]-B.SHOP_X[0]
            ob=empty('back house',(X0,(l+r)*.5,0),(0,0,pi/2))
        else:
            l,r=B.LANE_STOP_X; w=r-l; d=B.LANE_STOP_Y[1]-B.LANE_STOP_Y[0]-.985
            ob=empty('end court',((l+r)*.5,B.LANE_STOP_Y[0]+.985,0))
        h=[7.92,8.41,6.49,8.24,9.95][j]
        q=Parts()
        q.box((0,d*.5,h*.5),(w,d,h),'lime'+str(j))
        dx=-2.79 if end else u(-.72,.73)
        door(ob,(dx,0,.086),1.23)
        q.box((dx,-.09,.044),(1.491,.18,.088),'flag4')
        if end:
            q.box((0,-.4925,-.04),(w,.985,.079),'flag1')
            q.box((0,-.052,.146),(w,.102,.29),'flag4')
            for x in (-7.22,-5.016,-.119,2.41,5.09):
                q.box((x,-.297,2.787),(.262,.598,5.575),'lime3')
                q.box((x,-.309,.433),(.313,.613,.865),'flag3')
                q.box((x,-.315,5.512),(.41,.635,.168),'teal')
        if j in (0,2):
            q.box((dx,-.29,.043),(1.58,.225,.086),'flag3')
        for i in range(2 if not end else 6):
            x=(i-.5)*1.69 if not end else (i-2.5)*2.48
            sash(ob,(x,0,4.45+u(-.087,.08)),u(.95,1.51),u(1.22,1.54),u(-.026,.026))
        for z in (h,h-.25,3.08,2.81):
            q.box((0,-.143,z),(w-.014,.294,.115),'flag3' if z<h else 'iron')
        q.done('gable and cornice',.008,ob)
        court_detail(ob,h,w,dx,end)
        downpipe(ob,-w/2+.24,h,j)
        if end:
            for n in range(2): downpipe(ob,4.94-6.287*n,h,n+5)


def court_detail(parent,h,w,offset,end):
    p=Parts()
    # Further out the rain hammers black traces below the coping.
    for i in range(4):
        x=u(-.38,.38)*w
        for k in range(6):
            length=u(.39,2.16)
            width=u(.018,.082)
            c=x+.059*k
            p.add([(c,-.002,h-.08),(c+width,-.002,h-.08),(c+.42*width,-.002,h-length),
                   (c-.007,-.002,h-length*.65)],[(0,1,2,3)],pick(['flag4','wood4','trunk']))
    for i in range(12):
        p.box((offset-.74+i*.134,-.218,2.922),(.053,.417,.084),'post',(.16,0,0))
    for k in range(2):
        p.box((offset,-.275,2.994+.057*k),(1.878,.599-.105*k,.039),'iron',(.166,0,0))
    for i in range(10):
        x=-w*.46+i*w*.097
        p.box((x,-.135,h-.255),(.046,.272,.286),pick(['flag2','flag3','post']))
    if end:
        # End court is displaced west. Shutters, an open upper drying gallery
        # and a masonry screen break the return, without adding any light.
        for k in range(4):
            x=(k-1.5)*3.26
            sash(parent,(x,0,7.38),1.61,1.84,u(-.034,.034))
        p.box((offset,-.425,6.14),(5.34,.89,.168),'flag2')
        p.box((offset,-.854,7.04),(5.39,.064,.065),'post')
        for i in range(26):
            p.box((offset-2.6+i*.207,-.854,6.615),(.038,.034,.857),'post')
        for k in range(5):
            p.box((offset-1.97+.87*k,-.88,6.867),(u(.35,.72),.09,u(.56,.89)),
                pick(['linen','oilcloth','canvas','teal']),(.07,u(-.12,.11),0))
        for k in range(5):
            for i in range(7):
                x=offset+1.31+i*.215
                z=1.38+k*.177
                p.box((x,-.034,z),(.21,.048,.17),'flag4')
                p.box((x,-.06,z),(.15,.021,.11),'joint')
                p.box((x,-.078,z),(.028,.022,.16),'flag4',(0,(-1)**i*.67,0))
    p.done('court laundry and leaks',parent=parent)


# EXPOSED PAINT AND WEATHERED COTTON
def salvage():
    # Layered paint. Large scales decide where the primer is still attached.
    # Small ones break up each edge and the exposed zinc beneath.
    m=M['standard']=S._mat(P+'weathered pipe','#9DA796',.455,.23,13,.0008,(1.1,1.4,.61),'#804531',.38,.45)
    nt=m.node_tree
    p=craft.principled(m)
    base=p.inputs['Base Color'].links[0].from_socket
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    geo.location=(-1290,675)
    scale=nt.nodes.new('ShaderNodeVectorMath')
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(12,15,4.4)
    nt.links.new(geo.outputs['Position'],scale.inputs[0])
    scale.location=(-1000,710)
    blot=nt.nodes.new('ShaderNodeTexNoise');blot.location=(-790,680)
    blot.inputs['Scale'].default_value=1.7
    blot.inputs['Detail'].default_value=6
    blot.inputs['Roughness'].default_value=.725
    nt.links.new(scale.outputs[0],blot.inputs['Vector'])
    r=nt.nodes.new('ShaderNodeValToRGB');r.location=(-510,730)
    r.color_ramp.elements[0].position=.385
    r.color_ramp.elements[1].position=.449
    nt.links.new(blot.outputs['Fac'],r.inputs['Fac'])
    mix=nt.nodes.new('ShaderNodeMixRGB')
    mix.location=(-208,610);mix.inputs[1].default_value=(*S.linear('#563426'),1)
    nt.links.new(base,mix.inputs[2])
    nt.links.new(r.outputs['Color'],mix.inputs[0])
    nt.links.new(mix.outputs[0],p.inputs['Base Color'])
    craft.grime(m,height=.85,amount=.49,seed=8)
    # small scale dyed patterns in the folded cotton umbrella
    m=M['plaid']=S._mat(P+'waxed cotton','#999978',.48,0,21,.00027,(2,2,.34),'#846343',.31,.39)
    nt=m.node_tree
    p=craft.principled(m)
    tc=next(a for a in nt.nodes if a.type=='TEX_COORD')
    sb=nt.nodes.new('ShaderNodeSeparateXYZ')
    sb.location=(-870,820)
    nt.links.new(tc.outputs['Object'],sb.inputs[0])
    c=p.inputs['Base Color'].links[0].from_socket
    for i,axis in enumerate(('X','Z')):
        def op(code,a,b,x):
            nd=nt.nodes.new('ShaderNodeMath');nd.operation=code;nd.location=(x,940-i*173)
            nt.links.new(a,nd.inputs[0]); nd.inputs[1].default_value=b
            return nd.outputs[0]
        v=op('MULTIPLY',sb.outputs[axis],29 if not i else 18,-641)
        v=op('FRACT',v,0,-438)
        ramp=nt.nodes.new('ShaderNodeValToRGB')
        ramp.location=(-232,1107-i*322)
        colors=ramp.color_ramp
        colors.interpolation='CONSTANT'
        colors.elements[0].color=(.09,.18,.36,1)
        for pos,h in ((.125,'#FFFEF2'),(.189,'#7890AE'),(.242,'#FFFFF4'),(.734,'#C0633C'),(.772,'#FFFCF4')):
            colors.elements.new(pos).color=(*S.linear(h),1)
        nt.links.new(v,ramp.inputs['Fac'])
        tint=nt.nodes.new('ShaderNodeMixRGB')
        tint.blend_type='MULTIPLY';tint.inputs[0].default_value=.91
        tint.location=(90,992-i*184)
        nt.links.new(c,tint.inputs[1]); nt.links.new(ramp.outputs[0],tint.inputs[2]);c=tint.outputs[0]
    nt.links.new(c,p.inputs['Base Color'])
    M['chalk']=S._mat(P+'old primer','#C8B585',.51,0,14,.00036,(2,2,.79),'#774B35',.19,.53)
    M['washed']=S._mat(P+'washed indigo','#7791AC',.48,0,10,.00049,(1,1,.51),'#7C6D5F',.32,.30)
    M['gilt']=S._mat(P+'cane wax','#DCB570',.38,0,16,.00027,(2.6,2.3,1.17),'#8E5936',.23,.52)

def cable_ends(parts,root,path,index):
    # Ceramic cleats are behind this hardware, anchored on the lot lines.
    # Only the cut, spliced and weather-bound end of each span goes here.
    p0,p1=path[-1],path[-2]
    d=(p1-p0).normalized()
    up=V((0,0,1))
    side=d.cross(up).normalized()
    rr=random.Random(SEED+77+index)
    for j in range(3):
        parts.rod(p0+d*(.01+j*.011),p0+d*(.02+j*.011),.018 if j!=1 else .02,
                  'zinc' if j==1 else 'iron',9)
    parts.rod(p0-d*.028,p0-d*.014,.036,'glaze',16,.04)
    parts.rod(p0-d*.056,p0-d*.042,.041,'glaze',16,.035)
    if index in (0,1,4):
        wire('slack lead',root,[p0-d*.029+up*.016,p0+d*.038+up*.03,
             p0+d*.085+up*.028,p0+d*.106+side*.023,
             p0+d*.113-up*.055,p0+d*.149-up*.084,p0+d*.195-up*.078,
             p0+d*.234-up*.041,p0+d*.233+side*.013,p0+d*.208+up*.009],
             .0047,'cable',res=1)
    if index in (1,2,5):
        a=path[-4]
        for j in range(8):
            start=a+d*(j*.014)
            parts.rod(start,start+d*.016,rr.uniform(.012,.015),'iron' if j in (0,6,7) else 'sisal',8)
        wire('twisted ends',root,[a+d*.036,a+d*.056-up*.023,a+d*.046-up*.063,
             a+d*.083-up*.081],.0037,'string')
    for j in range(4):
        i=rr.randint(4,13)
        pos=path[-i]-up*.009
        drop(parts,pos,rr.uniform(.0026,.0048),aspect=1.44)

def weather_cap(parts,p2):
    # A sheet of zinc with a folded rain lip and short bent ears.
    x,y,z=p2
    parts.box((x-.107,y,z+.317),(.21,.366,.014),'zinc',(0,-.168,.009))
    parts.box((x-.209,y,z+.278),(.011,.366,.053),'iron')
    for s in (-1,1):
        parts.box((x-.117,y+s*.18,z+.293),(.187,.009,.047),'zinc',(0,-.159,0))
        parts.rod((x-.033,y+s*.148,z+.145),(x-.158,y+s*.148,z+.289),.0078,'iron',7)
    parts.box((x-.015,y,z+.166),(.03,.329,.048),'rust')


# PLANTING AND WIND
def bend(ob,height,phase,scale):
    # Smooth displacement field on the joined leaf/vein/stalk geometry.
    basis=ob.shape_key_add(name=P+'rest')
    wind=ob.shape_key_add(name=P+'gust')
    tremor=ob.shape_key_add(name=P+'flutter')
    tremor.slider_min=-1
    for i,v in enumerate(basis.data):
        x,y,z=v.co
        t=max(0,z/height)
        gain=scale*t**1.55
        wind.data[i].co=v.co+V((.118,.052,.024-.049*x))*gain
        tremor.data[i].co=v.co+V((.025*t,.026*x,.045*sin(6*y+phase)*(.15+abs(x)*2)))*gain
    for f,a in GUST:
        wind.value=min(1,max(0,a+sin(f*.35+phase)*.072))
        wind.keyframe_insert('value',frame=f+phase)
    for f in range(-12,142,4):
        tremor.value=.58*sin(f*.26+phase)+.34*sin(f*.43+phase*1.8)
        tremor.keyframe_insert('value',frame=f)
    ob.data.shape_keys.animation_data.action.name=ob.name+' wind'

def planter(j,pt,h,r):
    pot=empty('yard pot',pt)
    glaze=['terracotta','pickle','blue','terracotta','umber','pickle','blue','terracotta','umber','terracotta'][j]
    base=u(.54,.73)
    def wobble(rad,z,a,k):
        return rad*(1+.009*sin(a*3+j)+.006*cos(a*5)),z+.002*sin(a*2+j)
    profile=[(0,0,2),(base,0,2),(base+.038,.026,2),(base+.038,.072,0),(base,.085),
             (.91,.80),(.926,.823),(.995,.833),(1,.957),(.985,.994,1),(.913,1,1),
             (.881,.975),(.878,.886),(.85,.82,2),(base*.85,.12),(0,.12)]
    lathe('salted clay',pot,[(r*a,h*z,*m) for a,z,*m in profile],glaze+' fibre joint',n=36 if not j else 20,warp=wobble)
    p=Parts()
    p.rod((0,0,h*.74),(0,0,h*.89),r*.85,'joint',22)
    for k in range(24 if not j else 8):
        a=u(0,tau); rr=r*u(.25,.77)
        x,y=rr*cos(a),rr*sin(a)
        p.rod((x,y,h*.877),(x+.014,y-.007,h*.89+u(.002,.012)),u(.007,.018),pick(('joint','grit','moss','mud')),5,.006)
    p.done('soil',parent=pot)
    if not j or j==2:
        pot_marks(pot,j,h,r,base)
        for d in (.713,.744,.926):
            hoop(pot,(0,0,h*d),r*(.886 if d<.8 else 1),.005,'umber' if j==0 else 'glaze')
        for i in range(5):
            a=u(-2.65,-.85)
            wire('trailing root',pot,[(r*d*cos(a+.024*k),r*d*sin(a+.024*k),h*z) for k,(d,z) in enumerate(
                [(.54,.89),(.87,1.014),(1,1.005),(1.025,.87),(.95,.708),(.87,.573),(.91,u(.18,.51))])],u(.0015,.004),'trunk')
    return pot

def blade(batch,origin,heading,l,w,lift,droop,bank,shade,large=False,medium=False):
    """Tapered, twisted blade with a centre fold and ridged margins."""
    a=V((cos(heading),sin(heading),0))
    b=V((-sin(heading),cos(heading),0))
    z=V((0,0,1))
    n,m=(21,8) if large else ((10,4) if medium else (5,2))
    phase=u(0,tau)
    twist=u(-.56,.56)
    arc=u(-.18,.18)
    cut=rng.randrange(4,14)
    damaged=large and rng.random()<.52
    dry=shade=='leaf6'
    v=[]
    for i in range(n+1):
        t=i/n
        mid=origin+l*(a*t+b*arc*t*t+z*(lift*t-droop*t*t))
        width=w*(.015+sin(pi*t)**.61*(1.11-.23*t))
        roll=bank+twist*t+(.31*sin(t*6+phase) if large else .32*sin(t*7+phase) if medium else 0)
        out=b*cos(roll)+z*sin(roll)
        normal=z*cos(roll)-b*sin(roll)
        for j in range(m+1):
            f=2*j/m-1
            k=width*(1+.055*sin(i*2.34+j+phase))
            if damaged and i==cut and j==m: k*=.807
            if medium and i==cut and j==m: k*=.68
            v.append(mid+out*f*k+normal*width*(abs(f)*.34-f*f*.48*t+.065*sin(10*t+phase)*f*f))
    def at(i,j): return i*(m+1)+j
    if damaged:
        # Rips track the ribs outwards and sag at the edge.
        for row in (cut,cut+5) if cut%2 else (cut,):
            for step in range(3):
                j=(step if row%2 else m-step)
                v[at(row,j)]+=a*(.004+.007*step)+z*(.011-.004*step)
                v[at(row+1,j)]-=z*(.027-.009*step)
    faces=[]
    for i in range(n):
        for j in range(m):
            f=(at(i,j),at(i+1,j),at(i+1,j+1),at(i,j+1))
            if damaged and (i==cut or cut%2 and i==cut+5) and ((j<3 and i%2) or (j>=m-3 and not i%2)): continue
            if large and ((dry and i>n-5) or (damaged and i==cut and j==m-1)):
                batch.add([v[k] for k in f],[(0,1,2,3)],'leaf6',True)
            else: faces.append(f)
    if large or medium:
        first=len(batch.v)
        for i in range(n+1):
            for j in range(m+1):
                batch.lamina[first+at(i,j)]=(i/n,2*j/m-1,1.)
    batch.add(v,faces,shade,True)
    if medium:
        if phase<1.86:
            drop(batch,v[at(n,m//2)],.0042,aspect=1.43)
        if phase<3.:
            i=5
            normal=(v[at(i+1,1)]-v[at(i-1,1)]).cross(v[at(i,2)]-v[at(i,0)])
            drop(batch,v[at(i,1)],.0046,normal,.83)
    if large:
        rib=[]
        for i in range(n+1):
            mid=v[at(i,m//2)]
            for s in (-1,1):
                rib.append(mid+b*s*.0032*(1-.91*i/n)+z*.0019)
        batch.add(rib,[(i,i+2,i+3,i+1) for i in range(0,2*n,2)],'petiole',True)
        vein_detail(batch,v,n,m,int(phase*1706))
    return v

def greenery():
    rng.seed(PLANT_SEED)
    for j,(x,y,h,r,spread,length,habit) in enumerate(POTS):
        pot=planter(j,(x-(.041 if j in (5,8) else 0),y,Z-.002),h,r)
        if not j: creeper(pot,h,r)
        if j in (0,2): support(pot,h,r,j)
        for k in range(SHOOTS[j]):
            p=Parts()
            az=k*2.4+j
            a=V((cos(az),sin(az),0))
            height=length*u(.59,.94)
            if not j:
                height=length*(.97,.62,.823,.635,.48,.72)[k]
                side=V((-.16 if k!=4 else -.029,-.018,0))+a*.101
            else: side=a*spread*.42
            if j==2:
                # A longer spray reaching into the gap between switch and cart.
                height*= (1.11,1.18,1.06,1.01,1.24,1.08)[k]
                if k==4: height=1.122
            def stem(t):
                wav=V((.019*sin(t*4+k),.031*cos(3*t+k),0))*sin(t*pi) if not j else V(O)
                if j==2:
                    wav+=V((-.108 if k==4 else -.035,.013*cos(k+5*t),0))*t**2
                    wav+=V((.026*sin(5*t+k),.029*cos(4*t+k),0))*sin(t*pi)
                return a*r*.28+V((0,0,height*t))+side*(t*.65+.35*t*t)+wav
            radius=.020 if habit=='canna' else .011
            if not j: culm(p,stem,radius,k)
            for m in range(5 if j else 0):
                p.rod(stem(m/5),stem((m+1)/5),radius*(1-m*.134),'trunk' if m<3 else 'petiole',8,radius*(.866-m*.134))
            count=FOLIAGE[j]//SHOOTS[j]+int(k<FOLIAGE[j]%SHOOTS[j])
            for i in range(count):
                f=i/(count-1)
                t=.36+.64*f if habit=='canna' else .20+.8*f
                if j==2 and 0<i<count-1:
                    t+=.026*sin(i*4.3+k)
                pt=stem(t)
                ang=az+i*2.37+u(-.45,.45)
                if habit=='canna':
                    l=spread*u(.64,1.)
                    w=l*u(.203,.34)
                    lift=u(.28,.73)+f*.58
                    drop=u(.73,1.22)-.19*f
                elif habit=='shrub':
                    l=spread*u(.22,.56); w=l*u(.176,.318)
                    lift=u(.41,1.18); drop=u(.39,1.03)
                else:
                    l=spread*u(.44,.91); w=l*u(.1,.16)
                    lift=u(.33,1.05); drop=u(.48,1.13)
                # Preserve the walking corridor and keep out of the wall.
                dx,dy=cos(ang),sin(ang)
                lo,hi=(3.774,4.54) if x>3 else (2.046,2.346 if y<2 else 2.45)
                ref=pt.x-(.019*sin(t*4+k)*sin(t*pi) if not j else 0)
                if j==2: ref-=(-.108 if k==4 else -.035)*t**2+.026*sin(5*t+k)*sin(t*pi)
                if not lo<x+ref+dx*l<hi:
                    ang=math.copysign(1,dy)*u(1.2,1.94)
                    dx,dy=cos(ang),sin(ang)
                if y+pt.y+l*dy<.075: l=(y+pt.y-.075)/abs(dy)
                shade='leaf'+str(pick((0,1,1,3,4,0,2,3,4))) if f<.98 else pick(('leaf2','leaf4','leaf5'))
                if i==0 and k%3==1: shade='leaf6'
                if j==2 and i in (1,2,5,8,9):
                    shade=('leaf4','leaf5','leaf1','leaf2','leaf6','leaf4')[(k+i)%6]
                bank=u(-.73,.78)
                if not j and i==count-1:
                    if k==0: ang=8.96; bank=.37; lift=1.12; drop=1.29; l=.375; w=.097
                    if k==1: ang=12.11; bank=-.72
                    if k==5: ang=2.55; bank=.26; drop=1.1; l=.325
                if not j and k==2 and i==2:
                    bank=.15
                tip=pt+V((cos(ang),sin(ang),.49 if j else .64+lift*.72))*l*.117
                if j: p.rod(pt,tip,radius*.37,'petiole',6,.003)
                else: petiole(p,pt,tip,ang,lift,radius*.43)
                blade(p,tip,ang,l*.88,w,lift,drop,bank,shade,habit=='canna',j==2)
            if not j and k in (1,2):
                furled(p,stem(.74 if k==1 else .82),.53 if k==1 else .61,1.79 if k==1 else -.53)
            if j==2 and k in (0,1,3,4):
                head=stem(1)+V(((-.047,-.061,0,.012,-.106)[k],-.029,.057))
                fork=stem(1)+V((-.017,-.002,.047))
                p.rod(stem(.99),fork,.0043,'vein',7,.0035)
                p.rod(fork,head,.0035,'vein',7,.0029)
                ixora(p,head,SEED+30+k)
            ob=p.done('wind '+habit+' %02d.%02d'%(j,k),parent=pot,pt=(-.024 if not j and not k else 0,0,h*.84))
            bend(ob,length,u(0,5.3),1.39 if j==0 else .97 if j==2 else min(1,length*.96))

def leaf_shaders():
    # Backlit lamina with a yellow-green transmission lobe. Unequal pigment
    # density by shoot and a colour change on the underside. No emission.
    for i,h in enumerate(('#86AC48','#9ABC49','#B7C250','#789759','#9BBC54','#C2D968','#AB8448')):
        m=M['leaf'+str(i)]
        nt=m.node_tree; p=craft.principled(m)
        p.inputs['Coat Roughness'].default_value=.197
        t=nt.nodes.new('ShaderNodeBsdfTranslucent')
        t.inputs['Color'].default_value=(*S.linear(h),1)
        t.location=(80,-380)
        ribbed(m,p,t)
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.39 if i<6 else .27
        mix.location=(390,140)
        nt.links.new(p.outputs[0],mix.inputs[1])
        nt.links.new(t.outputs[0],mix.inputs[2])
        out=nt.nodes.get('Material Output');out.location=(650,160)
        nt.links.new(mix.outputs[0],out.inputs[0])
    M['vein']=S._mat(P+'sap','#8DA652',.47,grain=17,depth=.0001,coat=.41)
    M['rain']=S._mat(P+'rain','#BBC6CA',.083,coat=.18)
    p=craft.principled(M['rain'])
    p.inputs['Transmission Weight'].default_value=.92
    p.inputs['IOR'].default_value=1.333
    for i,h in enumerate(('#F38C5C','#F7CC84','#AF472B','#F3C13C')):
        M['ixora'+str(i)]=S._mat(P+'ixora'+str(i),h,.44,grain=47,depth=.00004,coat=.21)

        m=M['ixora'+str(i)]
        nt=m.node_tree
        glow=nt.nodes.new('ShaderNodeBsdfTranslucent')
        glow.location=(115,-364)
        glow.inputs['Color'].default_value=(*S.linear(h),1)
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.43
        mix.location=(362,58)
        nt.links.new(glow.outputs[0],mix.inputs[2])
        nt.links.new(craft.principled(m).outputs[0],mix.inputs[1])
        nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
        nt.nodes.get('Material Output').location=(623,92)

def drop(batch,pt,r,normal=None,aspect=1.28):
    # Low spina on a substrate or a full pendant bead.
    if normal is None: axis=V((0,0,-1)); start=-.92
    else: axis=normal.normalized(); start=-.27
    u0=axis.orthogonal().normalized(); v0=axis.cross(u0)
    pts=[]
    n=7
    for j,z in enumerate((start,.27,.81)):
        for k in range(n):
            a=tau*k/n
            pts.append(pt+r*((u0*cos(a)+v0*sin(a))*math.sqrt(1-z*z)+z*axis*aspect))
    pts.append(pt+r*axis*aspect)
    faces=[(n*j+k,n*j+(k+1)%n,n*(j+1)+(k+1)%n,n*(j+1)+k) for k in range(n) for j in range(2)]
    faces.extend((2*n+k,2*n+(k+1)%n,n*3) for k in range(n))
    faces.append(tuple(reversed(range(n))))
    batch.add(pts,faces,'rain',True)

def vein_detail(batch,v,n,m,seed):
    # Only the large paddles need incised lateral veins. Their angle changes
    # towards the tip. Beads and veins share the shoot's deformations.
    rr=random.Random(seed)
    def pt(i,j): return v[i*(m+1)+j]
    centre=m//2
    for i in range(2,n-2,2):
        for s in (-1,1):
            vv=[]
            for j in range(centre+1):
                t=i+j//2
                k=centre+j*s
                d=(pt(t+1,k)-pt(t-1,k)).normalized()
                p=pt(t,k)+V((0,0,.00065))
                vv.extend((p-d*.00087,p+d*.00087))
            batch.add(vv,[(k,k+1,k+3,k+2) for k in range(0,2*centre,2)],'vein',True)
    for j in range(rr.randint(2,5)):
        i=rr.randrange(2,n-1)
        k=rr.randrange(1,m)
        normal=(pt(i+1,k)-pt(i-1,k)).cross(pt(i,k+1)-pt(i,k-1))
        drop(batch,pt(i,k),rr.uniform(.0019,.0051),normal,.86)
    if rr.random()<.43:
        drop(batch,pt(n,centre),.0043)

def ixora(batch,pt,seed):
    """Small cluster of four-petal stars at the ends of the woody branches."""
    rr=random.Random(seed)
    for j in range(19):
        lat=math.acos(1-(j+.26)/20)
        a=j*2.4+.37*seed
        axis=V((cos(a)*sin(lat),sin(a)*sin(lat),cos(lat)))
        axis.rotate(Euler((.65+.31*sin(seed),-.37,.21)))
        bud=pt+axis*rr.uniform(.044,.062)*(1+.22*sin(seed*1.7))
        batch.rod(pt,bud,.0019,'ixora2',5,.0026)
        up=axis.orthogonal().normalized()
        side=axis.cross(up)
        m='ixora'+str(rr.choice([0,1,0,2,0]))
        if j%3!=0:
            batch.rod(bud,bud+axis*.005,.0041,'ixora3' if j%4 else 'glaze',5,.0022)
        for i in range(4):
            t=i*pi/2+1.34*j
            e=up*cos(t)+side*sin(t); f=axis.cross(e)
            l=rr.uniform(.013,.022)
            mid=bud+e*l*.69+axis*.0025
            batch.add([bud,mid-f*l*.431,bud+e*l-axis*.002,mid+f*l*.431,mid+axis*.003],
                    [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],m,True)

def culm(batch,stem,radius,k):
    """Swept stem with lighter clasping leaf sheaths at the old joints."""
    v=[]; n=9; height=24
    a0=k*.72
    for row in range(height+1):
        t=row/height
        p=stem(t)
        r=radius*(1-.65*t)*(1+.064*sin(4*t+.23*k))
        for i in range(n):
            a=i*tau/n+a0
            v.append(p+V((r*cos(a),r*sin(a),0)))
    panels=[]
    for i in range(n):
        for row in range(height):
            m='trunk' if row<6 else ('petiole' if i%4 else 'vein')
            a=row*n+i
            b=row*n+(i+1)%n
            panels.append(((a,b,b+n,a+n),m))
    batch.panels(v,panels)
    # Curled, fibrous outer layer, cut back at real leaf joints.
    for j in range(5):
        v=[]
        base=.035+j*.18
        for step in range(8):
            f=step/7
            for i in range(8):
                off=(i-3.5)/3.5
                a=a0+j*2.4+off*(2.95-1.44*f)
                t=base+.185*f*(1-.61*off*off)
                p=stem(t)
                r=radius*(1-.65*t)*(1.167+.11*off+.735*f**4)
                v.append(p+V((r*cos(a),r*sin(a),0)))
        batch.add(v,[(i,i+1,i+9,i+8) for i in range(56) if i%8!=7],
                    'vein' if j>1 else 'trunk' if j else 'fibre',True)

def petiole(batch,base,tip,heading,lift,r):
    axis=V((cos(heading),sin(heading),lift)).normalized()
    length=(tip-base).length
    p1=base+V((0,0,.43*length))
    p2=tip-.45*length*axis
    def point(t):
        return base*(1-t)**3+3*t*(1-t)**2*p1+3*t*t*(1-t)*p2+tip*t**3
    for i in range(5):
        batch.rod(point(i/5),point((i+1)/5),r*(1-i*.087),'petiole',7,r*(.913-i*.087))

def creeper(root,h,r):
    """Heart-shaped pothos spilling from the southern edge of the jar."""
    rr=random.Random(SEED+42)
    for j,(a,d) in enumerate(((-2.51,.364),(-1.76,.187),(-.83,.285))):
        ob=empty('pothos',(0,0,h),parent=root)
        p=Parts()
        rad=V((cos(a),sin(a),0)); side=V((-sin(a),cos(a),0))
        def runner(t):
            return rad*(r*(.71+.364*min(t*8,1))+.009*sin(18*t))+side*(.031*sin(6*t+j)+.068*t)+V((0,0,.071-.067*(max(0,1-8*t))**2-d*t))
        for i in range(18):
            p.rod(runner(i/18),runner((i+1)/18),.0034,'trunk',6)
        for i in range(8):
            t=(i+.23)/8
            shoot=runner(t)
            sign=(-1)**i
            base=shoot+rad*.028+side*(.019*sign)
            p.rod(shoot,base,.0026,'petiole',6)
            theta=.37*sign+rr.uniform(-.15,.15)
            stem=side*sin(theta)+V((0,0,-cos(theta)))
            width=side*cos(theta)+V((0,0,sin(theta)))
            length=rr.uniform(.068,.128)*(1-t*.44)
            v=[]
            for n in range(9):
                f=n/8
                centre=base+stem*f*length+rad*length*(.44*sin(f*pi)-.085*f)
                for k in range(5):
                    u0=(k-2)/2
                    w=(.007+.356*sin(pi*f)**.61*(1.29-.66*f))
                    v.append(centre+width*w*length*u0-rad*length*.122*abs(u0)-stem*length*.18*(1-f)**3*abs(u0))
            tint=rr.choice(('leaf2','leaf4','leaf1','leaf5','leaf0'))
            p.add(v,[(k,k+1,k+6,k+5) for k in range(40) if k%5!=4],tint,True)
            for k in range(2,37,5):p.rod(v[k]+rad*.001,v[k+5]+rad*.001,.00087,'vein',4)
            if rr.random()<.48: drop(p,v[42],.0033)
        p.done('trailing vines',parent=ob)
        craft.sway(ob,index=0,amplitude=.081,frames_per_swing=34,seed=110+j)
        craft.sway(ob,index=1,amplitude=.097,frames_per_swing=27,seed=32+j)

def ribbed(m,p,translucent):
    """Blade coordinates deform with the shoot. Fine striations fan away from
    the midrib, breaking a lamp reflection into narrow, moving strips."""
    nt=m.node_tree
    n=nt.nodes.new
    link=nt.links.new
    att=n('ShaderNodeAttribute')
    att.attribute_name=P+'lamina'
    att.location=(-1750,-645)
    xyz=n('ShaderNodeSeparateXYZ')
    xyz.location=(-1550,-631)
    link(att.outputs['Vector'],xyz.inputs[0])
    def calc(op,a,b,x,y):
        k=n('ShaderNodeMath'); k.location=(x,y); k.operation=op
        for i,s in enumerate((a,b)):
            if isinstance(s,(float,int)): k.inputs[i].default_value=s
            else: link(s,k.inputs[i])
        return k.outputs[0]
    d=calc('ABSOLUTE',xyz.outputs[1],0,-1320,-794)
    phi=calc('MULTIPLY',d,.183,-1140,-782)
    v=calc('SUBTRACT',xyz.outputs[0],phi,-933,-628)
    w=calc('MULTIPLY',v,111,-724,-683)
    band=calc('SINE',w,0,-525,-717)
    h=calc('MULTIPLY',band,xyz.outputs[2],-331,-708)
    norm=n('ShaderNodeBump'); norm.location=(-105,-649)
    norm.inputs['Distance'].default_value=.00043
    norm.inputs['Strength'].default_value=.62
    link(h,norm.inputs['Height'])
    link(p.inputs['Normal'].links[0].from_socket,norm.inputs['Normal'])
    for key in ('Coat Normal','Normal'):link(norm.outputs[0],p.inputs[key])
    rr=n('ShaderNodeValToRGB');rr.location=(-982,-1041)
    rr.color_ramp.elements[0].position=.028
    rr.color_ramp.elements[0].color=(1,1,1,1)
    rr.color_ramp.elements[1].position=.071
    rr.color_ramp.elements[1].color=(0,0,0,1)
    link(d,rr.inputs[0])
    mask=calc('MULTIPLY',rr.outputs[0],xyz.outputs[2],-681,-1082)
    pigment=calc('MULTIPLY',h,.126,-489,-1013)
    strength=calc('ADD',mask,pigment,-285,-960)
    for i,sock in enumerate((p.inputs['Base Color'],translucent.inputs['Color'])):
        mix=n('ShaderNodeMixRGB')
        mix.location=(150*i,-862-i*209)
        link(strength,mix.inputs[0])
        if sock.is_linked:link(sock.links[0].from_socket,mix.inputs[1])
        else:mix.inputs[1].default_value=sock.default_value
        mix.inputs[2].default_value=(*S.linear('#BDD379'),1)
        # Sunburn gathers at the tip and edge. Pigment damage is attached to
        # the lamina, so it remains in register as the wind bends the mesh.
        if not i:
            noise=next(t for t in nt.nodes if t.type=='TEX_NOISE').outputs['Fac']
            fringe=calc('MULTIPLY',d,.23,-1200,-1470)
            tip=calc('POWER',xyz.outputs[0],5,-1200,-1640)
            tip=calc('MULTIPLY',tip,.28,-998,-1630)
            risk=calc('ADD',noise,fringe,-756,-1440)
            risk=calc('ADD',risk,tip,-552,-1477)
            fade=calc('SUBTRACT',risk,.838,-355,-1373)
            fade=calc('MULTIPLY',fade,8,-189,-1476)
            fade=calc('MULTIPLY',fade,xyz.outputs[2],4,-1457)
        edge=n('ShaderNodeMixRGB')
        edge.location=(252+i*161,-974-i*229)
        link(fade,edge.inputs[0])
        link(mix.outputs[0],edge.inputs[1])
        edge.inputs[2].default_value=(*S.linear('#B18B45' if i else '#94713C'),1)
        link(edge.outputs[0],sock)

def pot_marks(root,j,h,r,base):
    """Ghosts of old lime deposits under the lip, and a wire-bound repair."""
    rr=random.Random(SEED+210+j)
    def radius(z):
        return r*(base+(.91-base)*(z-.085)/.715)
    def location(a,z,dr=.0016):
        d=radius(z)*(1+.009*sin(a*3+j)+.006*cos(a*5))+dr
        return V((d*cos(a),d*sin(a),h*z+.002*sin(2*a+j)))
    p=Parts()
    for k in range(38):
        a=rr.uniform(-pi-.42,.25)
        width=rr.uniform(.009,.073)
        z=rr.choice([.75,.77,.245,.271])+rr.uniform(-.038,.011)
        ht=rr.uniform(.009,.051)
        if k%7==2:ht*=2.52
        hue=rr.choice(('fibre','moss','wood4','wood2','mud','grit'))
        v=[]
        for i in range(5):
            t=i/4
            for s in (-1,1):
                v.append(location(a+width*s*(1.09-t*t)*rr.uniform(.24,.68),
                             z-ht*t+rr.uniform(-.004,.004),.00098))
        p.add(v,[(k,k+1,k+3,k+2) for k in range(0,8,2)],hue,True)
    # Hairline zigzag lower than the pot rim.
    a=-2.48 if not j else -1.47
    stroke=[location(a+.176*t+.021*sin(t*39)+rr.uniform(-.018,.018),.795-.45*t)
            for t in [n/22 for n in range(23)]]
    wire('clay join',root,stroke,.00183,'umber')
    for i in (4,8,13,17):
        mid=stroke[i]; tang=V((-mid.y,mid.x,0)).normalized()
        rad=V((mid.x,mid.y,0)).normalized()
        p.rod(mid-tang*.018+rad*.001,mid+tang*.018+rad*.001,.0028,'iron',6)
        for s in (-1,1):
            end=mid+tang*.018*s
            p.rod(end-rad*.005,end+rad*.003,.0044,'rust',7)
    # Water caught in the undercut.
    for i in range(16):
        a=rr.uniform(-3.09,.204)
        drop(p,V((r*.976*cos(a),r*.976*sin(a),h*.835)),rr.uniform(.0014,.0049),aspect=1.44)
    p.done('scale streaks and staples',parent=root)
    if not j:
        for k in range(2):
            wire('repair stay',root,[location(i*tau/52,.615+.018*cos(i*tau/52)+k*.017,.003)
                 for i in range(52)],.0027,'iron',True)
        mid=location(-2.14,.615,.004)
        wire('twisted stay',root,[mid+V((-.009*i,.0045*cos(i*pi*.61),.004*sin(i*pi*.61))) for i in range(6)],.0027,'zinc')

def furled(p,base,height,direction):
    """Unopened leaf blade coiled lengthwise against a mature stalk."""
    axis=V((cos(direction),sin(direction),0))
    side=V((-axis.y,axis.x,0))
    def centre(t):
        return base+V((0,0,height*t))+axis*(.116*t*t)+side*.028*t
    for j in range(6):
        p.rod(centre(.068*j),centre(.068*(j+1)),.0097,'trunk' if j<3 else 'petiole',8)
    v=[]; f=[]
    n=22
    for i in range(n+1):
        t=i/n
        for j in range(14):
            s=j/13
            a=s*1.96*tau+1.18*t
            r=(.012+.016*s)*(.065+sin(t*pi)**.55)
            loc=centre(.35+.65*t)+r*(axis*cos(a)+side*sin(a))-V((0,0,.11*t*s**3))
            v.append(loc)
            if i*j>0:
                k=len(v)-1
                f.append(((k-15,k-14,k,k-1),'leaf5' if j not in (1,13) else 'vein'))
    p.panels(v,f)

# Crates are outer width, depth and height. Build open-topped with rough
# reconstructed corners, one replacement batten and nail heads on the outside.

# HANDCART AND HOUSEHOLD GOODS
def crate(parent,p,w,d,h,yaw,i):
    frame=empty('produce crate',p,(0,0,yaw),parent)
    slats=Parts(); nails=Parts()
    wood=pick(('wood1','wood3','wood4','wood0'))
    for s in (-1,1):
        for t in (-1,1):
            slats.box((s*(w/2-.033),t*(d/2-.033),h*.5),(.039,.039,h),'post')
        for j in range(3):
            level=h*(j+.5)/3
            tone=pick([wood,wood,'wood1','teal' if i in (1,4) else 'wood0'])
            slats.box((0,s*(d/2-.008),level),(w-.004,.016,h*.27),tone,(0,u(-.009,.009),0))
            slats.box((s*(w/2-.008),0,level),(.016,d-.035,h*.273),pick([wood,'wood2','wood3']))
            for t in (-1,1):
                nails.rod((t*(w/2-.036),s*d/2,level),(t*(w/2-.036),s*(d/2+.004),level),.005,'iron',7)
                nails.rod((s*w/2,t*(d/2-.039),level),(s*(w/2+.004),t*(d/2-.039),level),.005,'rust',7)
        for t in (0,h-.022):
            slats.box((s*(w/2-.046),0,t+.011),(.042,d-.035,.022),'wood2')
        slats.box((0,s*(d/2+.005),h-.037),(.121,.01,.023),'wood2')
    for k in range(4):
        slats.box((0,(k-1.5)*(d-.037)/4,.018),(w-.036,(d-.058)/4,.021),wood)
    if i%3==0:
        slats.box((0,-d/2-.006,h*.51),(.014,.012,w*.91),'teal',(0,math.atan(w/h),0))
    slats.done('knocked boards',.0022,frame)
    nails.done('tacks',parent=frame)
    return frame

def wheel(root,side,z):
    ob=empty('wheel',(side*.321,.113,z),(0,pi/2,0),root)
    # Axle now local Z. Continuous worn rubber tread and turned steel rim.
    hoop(ob,O,z-.025,.026,'cable',52)
    lathe('rim',ob,[(z-.062,-.013),(z-.047,-.021),(z-.041,-.018),(z-.041,.018),(z-.047,.021),(z-.062,.013),(z-.062,-.013)],'zinc',n=52)
    lathe('oiled hub',ob,[(0,-.042),(.057,-.042),(.057,-.034),(.039,-.031),(.039,.031),(.057,.034),(.057,.042),(0,.042)],'iron',n=24)
    p=Parts()
    p.rod((0,0,-.045),(0,0,.045),.023,'rust',6)
    for i in range(32):
        s=(-1)**i
        a=i*tau/32+.353
        start=V((.047*cos(a+s*.44),.047*sin(a+s*.44),s*.035))
        end=V(((z-.06)*cos(a),(z-.06)*sin(a),.002*s))
        if i==9+side*6:
            p.rod(start,start.lerp(end,.35),.003,'zinc',5)
            p.rod(end,end.lerp(start,.31)+V((.024,-.02,.005)),.003,'zinc',5)
        else:
            p.rod(start,end,.0028,'glaze' if i%6 else 'rust',5)
        p.rod(end,end.lerp(start,.053),.005,'brass',6)
    p.done('laced spokes',parent=ob)
    tyre_finish(ob,side,z)

def patch(parent,a,b,r,m):
    q=Parts()
    for i in range(8):
        q.rod(V(a).lerp(V(b),i/8),V(a).lerp(V(b),(i+1.07)/8),r*u(.99,1.09),m if i not in (1,6) else 'sisal',12)
    q.done('mended grip',parent=parent)

def cart():
    x0,x1,y0,y1=B.CART_RECT
    root=empty('handcart',((x0+x1)/2,(y0+y1)/2,Z),(0,0,.079))
    q=Parts()
    q.rod((-.368,.113,.33),(.368,.113,.33),.026,'iron',14)
    for s in (-1,1):
        wheel(root,s,.33)
        x=.214*s
        q.box((x,.225,.395),(.065,1.32,.083),'wood2')
        q.box((x,.11,.348),(.083,.184,.047),'iron')
        q.box((x,-.326,.195),(.044,.063,.404),'post',(.148,0,0))
        q.box((x,-.3,.022),(.051,.088,.046),'iron')
        q.rod((x,-.28,.394),(x,-.955,.672),.027,'gilt',14,.022)
        q.rod((x,-.376,.422),(x,-.376,.557),.023,'iron',12)
        patch(root,(x,-.781,.599),(x,-.941,.667),.025,'string' if s>0 else 'gilt')
        for t in (-.34,.808):
            q.box((s*.26,t,.636),(.041,.047,.505),'teal')
            q.rod((s*.237,t,.56),(s*.286,t,.56),.011,'zinc',6)
        for t in (.546,.783):
            q.box((s*.268,.231,t),(.031,1.255,.063),'reed' if t<.6 else 'wood3')
        wire('stake lash',root,[(s*.263,-.41,.65),(s*.266,-.257,.857),(s*.267,-.08,.867),(s*.266,.283,.671),(s*.268,.835,.498)],.007,'sisal')
    for i in range(10):
        q.box((0,-.374+i*.131,.451),(.56,.128,.038),pick(['wood0','wood3','wood2']),(0,u(-.007,.007),0))
    q.box((0,-.288,.172),(.435,.032,.047),'wood0')
    q.done('shafts and flatbed',.0028,root)
    for i,(x,y,z,w,d,h,r) in enumerate(((0,-.157,.468,.459,.374,.28,.06),
            (.005,.234,.468,.44,.371,.254,-.017),(-.007,.651,.468,.441,.406,.28,.038),
            (-.012,.229,.721,.432,.37,.232,-.051))):
        crate(root,(x,y,z),w,d,h,r,i)
    return root

def basket(parent,pt,r,h,rot,detail,seed):
    # Two families of splints. They weave through one another by alternating
    # radial lifts at each vertex. Narrow gaps stay transparent.
    basket=empty('market pannier',pt,rot,parent)
    body=Parts()
    n,bands=(36,13) if detail else (22,8)
    k=u(.62,.81)
    def weave(t,j,offset=0):
        a=t*tau/n
        f=j/bands
        rad=r*(k+(1-k)*(f+.48*f*(1-f))+.018*sin(3*a+seed)+.02*cos(2*a)) + offset
        return (rad*cos(a),rad*sin(a),h*(f+.018*sin(a*4+seed)*f))
    for i in range(n):
        v=[weave(i+s,j,.00245*(-1)**(i+j)) for j in range(bands+1) for s in (-.36,.36)]
        body.add(v,[(j,j+1,j+3,j+2) for j in range(0,2*bands,2)],pick(['reed','fibre','fibre']),True)
    for j in range(bands):
        v=[weave(i,j+s+.5,-.003*(-1)**(i+j)) for i in range(n+1) for s in (-.446,.446)]
        body.add(v,[(i,i+2,i+3,i+1) for i in range(0,n*2,2)],pick(['reed','reed','fibre','wood1']),True)
    body.rod((0,0,.002),(0,0,.014),r*k,'fibre',n)
    body.done('basket weave',parent=basket)
    for level,tint in ((.2,'wood2'),(bands-.57,'fibre'),(bands,'reed')):
        wire('woven lip',basket,[weave(i,level) for i in range(n)],.006 if detail else .005,tint,True,1)
    for s in (-1,1):
        a=u(-.03,.03)
        wire('cane handle',basket,[(s*r*(1.012+.054*sin(pi*i/12)),r*.38*cos(pi*i/12)+a,h*(.86+.51*sin(pi*i/12))) for i in range(13)],.007,'fibre',res=1)
        if seed in (3,7,27,28,29) and s==(-1 if seed!=29 else 1): rebind(basket,r,h,s,a,seed)
    if detail and seed in (3,7,27,28,29):
        rim_detail(basket,weave,n,bands,seed)
        worn_splints(basket,weave,n,bands,seed)
    return basket

def roll(parent,pt,r,length,rot,tint):
    canvas=empty('bundled tarpaulin',pt,rot,parent)
    p=Parts()
    n=34
    v=[]
    for k in range(20):
        t=k/19
        for i in range(n):
            a=i*tau/n
            y=r*(1+.063*cos(5*a+1.52*t)+.047*sin(11*a-3*t)+.078*sin(14*t))
            if k in (3,16): y*=.91
            v.append((length*(t-.5)+.007*cos(a*3+t),y*cos(a),y*sin(a)))
    p.add(v,[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for i in range(n) for j in range(19)],tint,True)
    for s in (-1,1):
        p.rod((s*length*.455,0,0),(s*length*.494,0,0),r*.987,tint,28)
        wire('layers',canvas,[(s*length*.499,r*(.08+i*.009)*cos(i*.3),r*(.08+i*.009)*sin(i*.3)) for i in range(99)],.004,'wood4')
        for shift in (-.008,.001):
            hoop(canvas,(s*length*.343+shift,0,0),r*.976,.005,'sisal',24,(0,pi/2,0))
        wire('loose tie',canvas,[(s*length*.343,-r,.009),(s*length*.338,-r-.024,-.04),(s*length*.351,-r-.018,-.126)],.004,'sisal')
    p.done('creased tarp',parent=canvas)

def cargo(root):
    hanging(root)
    cart_greens(root)
    cart_hardware(root)
    cart_towel(root)
    market_gear(root)
    rng.seed(BASKETS_SEED)
    roll(root,(0,.21,1.058),.105,.64,(0,.02,.16),'oilcloth')
    roll(root,(-.018,.632,.878),.133,.62,(0,-.04,-.175),'canvas')
    roll(root,(-.016,.506,1.099),.117,.59,(0,.08,-.062),'linen')
    for side in (-1,1):
        x=side*.169
        wire('roped down',root,[(x,-.015,.47),(x,.078,1.07),(x,.166,1.168),(x,.442,1.222),(x,.55,1.21),(x,.756,.948),(x,.84,.572),(x,.842,.427),(x,.168,.411)],.008,'sisal',True,1)
    basket(root,(.009,-.152,.742),.19,.238,(0,.04,-.15),True,3)
    basket(root,(-.018,-.156,.847),.202,.223,(.11,-.134,.238),True,7)
    for i,(x,y,z,w,d,h,a) in enumerate(((2.211,1.756,-.001,.36,.55,.26,.036),
            (2.206,1.793,.257,.348,.476,.265,-.094),
            (4.251,7.248,-.001,.44,.56,.31,.185),(4.22,7.26,.305,.466,.514,.24,-.239))):
        crate(None,(x,y,z),w,d,h,a,i+4)
    for j,(x,y,z,r,h,count) in enumerate(((4.286,1.698,0,.214,.251,3),
            (2.18,.866,0,.136,.164,2),(2.212,1.773,.518,.165,.215,2),
            (4.242,7.225,.542,.186,.27,2))):
        for i in range(count):
            obj=basket(None,(x+i*.009,y+i*.017,z+i*h*.38-.002),r*(1+.026*i),h*(1+.044*i),
                   (.103*i,-.105*i,u(-1.4,.87)),j<2,27+i+3*j)
            if j==0 and i==count-1: washday(obj,h*(1+.044*i))

def jars():
    rng.seed(JARS_SEED)
    for i,(x,y,r,h,m) in enumerate(JARS):
        root=empty('rain jar',(x,y,Z-.001))
        profile=[(0,0,1),(.572,0,1),(.615,.033),(.614,.096),(.756,.171),
                 (.942,.405),(1,.69),(.984,.749),(.972,.782),(.846,.895),
                 (.752,.919),(.712,.939),(.717,.95),(.804,.957),(.812,.98),(.778,.999),
                 (.702,.999,1),(.649,.969),(.65,.92),(.879,.745),(.873,.651),(0,.28)]
        lathe('stoneware',root,[(a*r,b*h,*ms) for a,b,*ms in profile],m+' terracotta',n=48 if i==0 else 24)
        a=u(-2.51,-1.91)
        crack=[]
        for rad,t,*_ in profile[5:15]:
            a+=u(-.13,.13)
            crack.append(((r*rad+.0011)*cos(a),(r*rad+.0011)*sin(a),h*t))
        wire('hairline',root,crack,.0019,'cable')
        for z,width,r0,ma in ((.785,.006,.969,'umber'),(.801,.003,.955,'fibre'),(.107,.004,.634,'umber')):
            hoop(root,(0,0,z*h),r*r0,width,ma,40 if i==0 else 22)
        p=Parts()
        p.rod((0,0,h*.741),(0,0,h*.888),r*.684,'pool',32)
        if i==0:
            for side in (-1,1):
                wire('clay ear',root,[(side*r*(.85+.18*sin(pi*k/14)),.048*cos(pi*k/14),h*(.888+.027*sin(pi*k/14))) for k in range(15)],.011,m,res=1)
            # A chipped ladle on the lip
            p.rod((-.075,-.015,h-.054),(.154,-.053,h+.051),.0104,'wood1',12,.014)
            lathe('dipper',root,[(0,-.029),(.035,-.026),(.057,-.011),(.069,.023),(.069,.039,1),(.065,.04,1),(.063,.034),(.054,-.009),(.033,-.02),(0,-.023)],'blue glaze',(-.029,-.021,h-.047),28,(.14,-.28,.1))
        else:
            p.rod((.013,0,h-.002),(.013,0,h+.029),r*.827,'wood2',18)
            p.box((0,0,h+.038),(r,.049,.024),'wood4',(0,0,u(-.85,.85)))
        p.done('water and cover',.0013,root)

def brooms():
    rng.seed(BROOM_SEED)
    for j,(x,y,h,tilt) in enumerate(BROOMS):
        dx=X0+.022-x if x<3 else X1-.022-x
        root=empty('twig broom',(x,y,Z))
        p=Parts()
        def centre(t): return V((dx*t,tilt*t,h*t))
        p.rod(centre(.116),centre(1),.015,'reed',10,.018)
        for i in range(6):
            p.rod(centre(.223+.125*i),centre(.231+.125*i),.018,'wood4',10)
        for i in range(94 if j==0 else 47):
            f=u(-1,1)
            w=u(-.058,.058)
            tip=V((w+f*.053,f*.119,u(-.001,.013)+.011*f*f))
            b=centre(.097)+V((w*.71+f*.024,.058*f,0))
            m=pick(['reed','trunk','fibre','fibre','wood2'])
            p.rod(tip,b,u(.002,.0048),m,5,.0042)
            p.rod(b,centre(.217)+V((w*.36,.024*f,u(-.016,.036))),.0044,m,5,.0028)
        for i,t in enumerate((.134,.156,.191)):
            p.rod(centre(t),centre(t+.014),.061-i*.011,'string' if i!=1 else 'sisal',14)
        patch(root,centre(.817),centre(.925),.017,'string' if j==0 else 'wood4')
        p.done('switched bamboo',parent=root)
        wire('broom loop',root,[centre(.976)+V((.006,.035*cos(t*pi/16),.107*sin(t*pi/16))) for t in range(17)],.004,'sisal')

def debris():
    rng.seed(SCRAP_SEED)
    q=Parts()
    for j in range(N_SCRAPS):
        if j<26:
            # mats of autumn leaves clogging two inlets
            i,y=GRATES[1 if j%2 else 2]
            x=DRAINS[i]+u(-.071,.071)
            y=y+u(-.113,.116)
        else:
            x=pick([u(2.204,2.52),u(2.4,4.39),u(4.114,4.394)])
            y=u(.018,6.75)
        a=u(0,tau); length=u(.032,.101)
        z=u(.001,.004) if j>=26 else u(.004,.014)
        if j%5==3:
            q.rod((x,y,z),(x+.047*cos(a),y+.047*sin(a),z+.007),.003,'reed',5)
        elif j%9==0:
            q.box((x,y,z+.002),(length*.661,.021,.002),pick(['linen','rose','canvas']),(u(-.27,.27),.085,a))
        else:
            blade(q,V((x,y,z)),a,length,.23*length,u(.12,.38),.27,u(-.37,.36),pick(['leaf6','trunk','mud','moss','fibre']))
    for j in range(190):
        y=u(.029,5.78)
        x=pick([u(2.23,2.72),u(3.85,4.39),u(2.34,4.31)])
        q.rod((x,y,-.002),(x+.003,y+.004,u(.0026,.011)),u(.002,.016),pick(['joint','grit','mud','rust']),5,.003)
    q.v=[(max(X0+.003,min(X1-.003,x)),max(.002,y),max(-.003,min(.018,z))) for x,y,z in q.v]
    q.done('drain snags')
    p=Parts()
    for j in range(N_TRACKS):
        start=2.735+j*.216
        offset=u(-.56,.48)
        for k in range(49):
            y=.056+k*.065+u(-.024,.036)
            x=start+.074*y+offset*sin(y*.644)*.42
            if rng.random()>.51: continue
            p.box((x+u(-.008,.01),y,Z+u(.0006,.0015)),(u(.012,.034),u(.01,.057),.001),pick(['mud','joint','moss']),(0,0,u(-.28,.25)))
    p.done('cart tracks')


# ELECTRICAL FITTINGS AND UMBRELLA
def pole_details():
    """The pole carries a ceramic fuse box, a tied lead, and a drip hood.
    Positive y runs along the alley. The camera sees west and south faces."""
    x,y,_=B.LANE_POLE
    a,b,h=B.LANE_BULB
    post=empty('pole fittings',B.LANE_POLE)
    q=Parts(); small=Parts()
    # Bolted split sleeves
    for j,(z,r) in enumerate(((.218,.07),(1.26,.05),(1.91,.051),(2.158,.05),(2.49,.046),(2.783,.05))):
        q.rod((0,0,z-.016),(0,0,z+.016),r,'zinc',20)
        q.box((-.006,-r-.006,z),(.033,.043,.028),'iron')
        q.rod((-.033,-r-.015,z),(.03,-r-.015,z),.0061,'rust')
        q.rod((-.029,-r-.015,z),(-.017,-r-.015,z),.01,'zinc',6)
        if j>1:
            small.box((-.006,r-.004,z),(.009,.027,.03),'rust')
    # A cream and brown ceramic cutout in an old olive box.
    z=2.023
    box=empty('cutout',(-.08,-.055,z),(0,.024,-.813),post)
    can=Parts()
    can.box((0,0,0),(.142,.084,.229),'teal')
    can.box((0,-.045,0),(.112,.013,.203),'iron')
    can.box((0,-.064,-.004),(.074,.026,.148),'glaze')
    can.box((.001,-.085,-.005),(.032,.034,.084),'umber')
    for s in (-1,1):
        can.rod((0,-.077,.054*s),(0,-.102,.054*s),.018,'brass',10)
        can.rod((0,-.103,.054*s),(0,-.108,.054*s),.011,'zinc',6)
        can.rod((.034*s,0,-.102),(.034*s,0,-.143),.017,'umber',12)
        can.box((.061*s,-.055,0),(.012,.038,.209),'zinc')
        can.box((.042*s,-.078,-.023),(.007,.012,.072),'brass')
    can.box((0,-.014,.127),(.175,.146,.013),'zinc',(.142,0,0))
    can.box((0,-.085,.102),(.175,.012,.024),'rust')
    can.box((0,-.063,-.109),(.144,.064,.014),'teal')
    can.done('knife switch',.002,box)
    cutout_finish(box)
    for i in (-1,1):
        wire('power tail',box,[(i*.034,0,-.133),(i*.036,-.016,-.21),(i*.051,-.017,-.256),
                               (i*.066,.028,-.265),(.05+i*.04,.066,-.194),(.036+i*.012,.084,.14)],.006,'cable',res=1)
    # Leads stay against the pole outside the central passage.
    az=V(B.WIRE_ANCHORS[0][1])-V(B.LANE_POLE)
    for k in range(2):
        pts=[az+V((-.146,k*.048,k*.08)),
             V((-.056+k*.041,-.355,3.903)),V((-.085+k*.031,-.263,3.678)),
             V((-.079+k*.027,-.169,3.433)),V((-.062+k*.039,-.124,3.166)),
             V((-.051+k*.019,-.052,2.93)),V((-.051+k*.015,-.025,2.789)),
             V((-.065+k*.019,.013,2.529)),V((-.058+k*.018,.026,2.123))]
        wire('rubber drop',post,pts,.008 if k==0 else .006,'cable',res=1)
    # Slack turn, tied above the socket
    for j in range(3):
        wire('service loop',post,[(-.069-.049*sin(t),.042+(j*.011+.105)*sin(t),2.925+.115*cos(t)+j*.016) for t in [i*tau/26 for i in range(26)]],.006,'cable',True,1)
    for z0 in [2.791,2.81,2.825,2.833]:
        hoop(post,(0,0,z0),.049,.004,'sisal',17)
    for k in range(4):
        q.rod((a-x,0,h+.047+k*.014),(a-x,0,h+.055+k*.014),.036,'umber',18)
    q.done('pole collars',.001,post)
    guard=empty('guard',(a,b,h))
    for z0,r in ((-.024,.063),(-.062,.048),(.009,.068)):
        hoop(guard,(0,0,z0),r,.0024,'zinc',40)
    for j in range(4):
        a0=j*pi/4+.2
        wire('cage',guard,[(cos(a0)*d,sin(a0)*d,z) for d,z in
               ((.07,.047),(.064,-.022),(.048,-.062),(.035,-.073),(0,-.075),(-.035,-.073),(-.048,-.062),(-.063,-.022),(-.07,.047))],.0023,'iron',res=1)
    for j in range(9):
        a0=j*tau/9+.192
        dx,dy=.145*cos(a0),.145*sin(a0)
        small.rod((dx+a-x,dy,h+.007),(dx+a-x,dy,h+.016),.0055,'zinc',6)
    small.done('lamp fasteners',parent=post)

def umbrella():
    # Folded rain umbrella, black lacquer crook at the loop on the pole.
    x,y,z=B.LANE_POLE
    root=empty('peg',(x,y,1.826))
    q=Parts()
    q.rod(O,(.002,-.257,0),.009,'iron')
    q.rod((0,-.257,0),(0,-.257,.037),.009,'iron')
    q.rod((0,-.254,.028),(0,-.254,.04),.014,'zinc')
    q.rod((0,0,-.116),(0,-.154,-.002),.008,'rust')
    q.rod((0,0,-.017),(0,0,.017),.052,'zinc',18)
    q.done('crooked peg',.001,root)
    crook=empty('hung umbrella',(0,-.214,.016),(0,.059,-.92),root)
    wire('crook',crook,[(.044*cos(i*pi/21),0,.044*sin(i*pi/21)-.044) for i in range(22)]+[(-.044,0,-.162)],.011,'umber',res=2)
    p=Parts()
    p.rod((-.044,0,-.157),(-.044,0,-.938),.008,'iron',12)
    p.rod((-.044,0,-.94),(-.044,0,-.897),.011,'zinc',12)
    p.rod((-.044,0,-.179),(-.044,0,-.136),.014,'brass',14)
    p.rod((-.044,0,-.19),(-.044,0,-.171),.011,'glaze',14)
    p.done('umbrella shaft',parent=crook)
    cloth=Parts()
    for k in range(9):
        v=[]
        for j in range(18):
            t=j/17
            for i in range(6):
                f=i/5
                a=(k+f)*tau/9+1.04*t+.096*sin(5*t+k*.83)
                rr=(.052+.012*sin(k*36.7+3*t)+.013*sin(f*pi*2+t*.2))*(1-t**3*.89)
                rr*=1-.36*math.exp(-((t-.36)/.079)**2)
                v.append((-.044+rr*cos(a),rr*sin(a),-.202-.666*t+(.016*cos(3.6*k)-.046*sin(f*pi))*(1-t)**6))
        cloth.add(v,[(j*6+i,j*6+6+i,j*6+7+i,j*6+1+i) for j in range(17) for i in range(5)],'plaid' if k!=2 else 'washed',True)
        wire('spine',crook,[v[j*6] for j in range(18)],.0017,'cable')
        wire('hem',crook,v[:6],.002,'linen')
    cloth.done('oilskin',parent=crook)
    for i in range(3):
        hoop(crook,(-.044,0,-.431-.01*i),.04,.006,'string',20)
    wire('ravel',crook,[(-.057,-.036,-.432),(-.073,-.059,-.464),(-.095,-.068,-.517)],.004,'string')
    umbrella_wear(crook)
    for f,g in GUST:
        crook.rotation_euler.y=.083-.147*g
        crook.rotation_euler.x=-.017-.037*g
        crook.keyframe_insert('rotation_euler',index=1,frame=f+4)
        crook.keyframe_insert('rotation_euler',index=0,frame=f+4)
    craft.sway(crook,index=2,amplitude=.21,frames_per_swing=54,seed=46)

def hanging(root):
    # A stopped delivery cart. Two tin pails hanging by the wire bails.
    for j,(x,y,r,z,m) in enumerate(((-.265,-.347,.095,.87,'glaze'),(.252,.814,.077,.864,'teal'))):
        item=empty('lunch pail',(x,y,z),(.026,0,.27*j-.137),root)
        sign=1 if j else -1
        wire('bail',item,[(r*cos(a),sign*r*(.94-.94*sin(a)),.112*(sin(a)-1)-.007) for a in (k*pi/18 for k in range(19))],.004,'zinc',res=1)
        lathe('enamel pail',item,[(0,-.264),(r*.82,-.264),(r*.86,-.257),(r,-.126),
            (r+.004,-.112,1),(r+.003,-.105),(r-.004,-.105),(r-.004,-.127),
            (r*.77,-.247),(0,-.25)],m+' blue',(0,sign*r*.94,0))
        hoop(item,(0,sign*r*.94,-.226),r*.9,.005,'rose',22)
        hoop(item,(0,sign*r*.94,-.194),r*.954,.003,'rose',22)
        craft.sway(item,index=0,amplitude=.073,frames_per_swing=32,seed=81+j)
    # Bamboo rail on the west margin, slotted into the crate uprights.
    stand=empty('drying rack',(2.094,1.79,0))
    p=Parts()
    for s in (-1,1):
        p.rod((0,s*.232,0),(0,s*.257,1.628),.018,'trunk',10,.013)
        p.rod((-.051,s*.218,.282),(.237,s*.218,.445),.013,'fibre')
        for z in (.577,1.22,1.536):
            p.rod((0,s*.255,z),(0,s*.255,z+.018),.019,'wood1')
    p.rod((0,-.554,1.586),(0,.457,1.604),.017,'reed')
    p.done('split bamboo stand',parent=stand)
    for k in range(5):
        y=(-.456,-.254,-.047,.126,.339)[k]
        item=empty('hanging tool',(0,y,1.608+.015*y),(0,0,u(-.27,.26)),stand)
        wire('loop',item,[(-.018,0,-.026),(-.019,0,0),(0,0,.004),(.017,0,-.006),(.026,0,-.096),(.019,0,-.173)],.004,'sisal')
        p=Parts()
        if k in (1,3):
            p.rod((.019,0,-.125),(.019,0,-.481),.013,'reed')
            lathe('gourd spoon',item,[(0,-.055),(.032,-.051),(.071,-.011),(.073,.02),(.065,.018),(0,-.042)],
                  'fibre' if k==1 else 'blue',(.027,0,-.477),18,(0,1.38,0))
        else:
            p.rod((.019,0,-.091),(.019,0,-.261),.011,'teal')
            material=('glaze','zinc','umber')[k//2]
            p.rod((.008,0,-.325),(.038,0,-.325),.084,material,20)
            hoop(item,(.039,0,-.325),.081,.006,'iron',22,(0,pi/2,0))
        p.done('hung utensils',.002,item)
        craft.sway(item,index=0,amplitude=.062,frames_per_swing=52,seed=55+k)


# MARKET LOAD
def cart_greens(root):
    # Tied young leeks from the wet market. The pale shanks lean together
    # under the lash and the blades splay, then kink under the rain.
    rr=random.Random(SEED+102)
    p=Parts()
    for j in range(33):
        a=2.4*j
        rad=.108*math.sqrt(j/33)
        axis=V((cos(a),sin(a),0))
        st=axis*rad
        def stalk(t):
            return st*(.72+.28*(t-.71)**2)+V((.037*t,-.041*t,.243*t))
        p.rod(stalk(0),stalk(.56),.014,'glaze',8,.011)
        p.rod(stalk(.56),stalk(1),.011,'vein',8,.009)
        l=rr.uniform(.093,.32)
        bend=axis*rr.uniform(.032,.122)
        sideways=V((-sin(a),cos(a),0))
        height=V((0,0,l))
        kink=rr.uniform(.54,.85)
        color=rr.choice(['leaf4','leaf1','leaf2','petiole','leaf5','leaf0'])
        for k in (-1,1):
            v=[]
            for i in range(9):
                t=i/8
                t1=max(0,t-kink)
                mid=stalk(1)+height*(t-1.36*t1)+bend*(t*t+1.09*t1)+sideways*k*t*.039
                width=(1-.59*t)*.011
                v.extend([mid+sideways*width*f+axis*(.005 if f==0 else .001) for f in (-1,0,1)])
            p.add(v,[(i*3+j,i*3+j+1,i*3+j+4,i*3+j+3) for i in range(8) for j in range(2)],color,True)
    anchor=(-.051,-.157,.892)
    ob=p.done('wet leeks',parent=root,pt=anchor)
    bend_load(ob)
    for i in range(3):
        hoop(root,(-.017,-.195,1.092+i*.008),.088,.0047,'string' if i else 'fibre',25,(0,.04,0))
    for j in range(7):
        x=-.154+j*.044
        z=1.054+rr.uniform(-.01,.065)
        q=Parts()
        for i in range(4):
            a=i*2.399+j
            blade(q,V((0,0,0)),a,rr.uniform(.053,.113),.039,rr.uniform(.8,1.3),.84,rr.uniform(-.78,.63),rr.choice(['leaf0','leaf1','leaf5','leaf4']))
        q.done('cabbage tips',parent=root,pt=(x,-.295,z))

def bend_load(ob):
    basis=ob.shape_key_add(name=P+'still')
    fan=ob.shape_key_add(name=P+'leek tips')
    for i,v in enumerate(basis.data):
        x,y,z=v.co
        t=min(1,max(0,(z-.218)/.255))**1.72
        fan.data[i].co=v.co+V((.062,.024,.021*sin(x*39)))*t
    for f,g in GUST:
        fan.value=g
        fan.keyframe_insert('value',frame=f+5)

def cart_hardware(root):
    p=Parts()
    for s in (-1,1):
        x=.215*s
        for y in (-.46,-.745,-.94):
            z=.394-(y+.28)*.412
            p.rod((x,y,z),(x,y-.028,z+.01154),.0286,'zinc',14)
            p.rod((x,y-.013,z+.005),(x,y-.02,z+.008),.03,'brass',14)
        p.rod((x,-.953,.671),(x,-.974,.681),.021,'wood1',16)
        p.rod((x,-.973,.68),(x,-.977,.684),.008,'iron',6)
        for z in (.498,.763):
            p.box((.258*s,-.368,z),(.054,.016,.047),'zinc')
            p.rod((.258*s,-.367,z),(.258*s,-.383,z),.0115,'rust',6)
        p.box((.261*s,-.344,.855),(.055,.06,.046),'chalk')
        # Worn stencil once pasted on the crate. No lettering remains.
        p.box((s*.151,-.361,.581),(.084,.003,.041),'chalk' if s<0 else 'washed',(0,.103,.066))
        for j in range(3):
            p.box((s*(.125+j*.023),-.363,.578+j*.003),(.009,.002,.035),'wood4',(0,.17,.066))
        p.rod((s*.225,-.322,.205),(s*.225,-.058,.403),.011,'zinc')
    p.done('delivery repairs',.00086,root)
    wire('haul strap',root,[(-.213+.426*t,-.67+.037*sin(pi*t),.563-.163*sin(pi*t)) for t in (i/24 for i in range(25))],.009,'sisal',res=1)
    for s in (-1,1):
        for k in range(3):
            hoop(root,(s*.215,-.68-.012*k,.559+.005*k),.031,.005,'sisal',16,(1.18,0,0))

def cart_towel(root):
    # Bar towel slung over the left shaft. Warp threads pick up at the fringe.
    p=Parts()
    w,n=20,16
    v=[]
    for i in range(n+1):
        t=i/n
        # The short flap hangs inwards, the longer loose end to the west.
        x=.037 if i<4 else .037*cos((i-4)*pi/4) if i<=8 else -.037
        z=-.026*(4-i) if i<4 else .037*sin((i-4)*pi/4) if i<=8 else -.031*(i-8)
        for j in range(w+1):
            s=j/w
            y=(s-.5)*.175
            v.append((x+(.003+.007*t)*sin(s*19+t*2)+.016*t*t*sin(6*s),
                      y+.012*t*sin(11*s),z-y*.411+.008*cos(14*s+t*2)+.004*sin(23*s)))
    panels=[]
    for i in range(n):
        for j in range(w):
            idx=i*(w+1)+j
            m='washed' if j in (1,3,4,15,16,18) else ('wood4' if i in (0,15) else 'linen')
            panels.append(((idx,idx+1,idx+2+w,idx+1+w),m))
    p.panels(v,panels)
    for j in range(16):
        x,y,z=v[-1-j]
        p.rod((x,y,z),(x+.005*sin(j),y-.003,z-.012-.008*cos(j*2.14)),.0012,'linen',4)
    ob=p.done('damp towel',parent=root,pt=(-.214,-.54,.505))
    thick=ob.modifiers.new(P+'wet hem','SOLIDIFY'); thick.thickness=.0016
    basis=ob.shape_key_add(name=P+'hang')
    flap=ob.shape_key_add(name=P+'buffet')
    for i,v in enumerate(basis.data):
        x,y,z=v.co
        t=min(1,max(0,(-z-.048)/.196))
        flap.data[i].co=v.co+V((.038+.012*cos(y*29),.021,.018*sin(y*19)))*t
    for f,g in GUST:
        flap.value=g
        flap.keyframe_insert('value',frame=f+4)


# SHADE FINISH AND SPLICES
def lamp_finish():
    rr=random.Random(SEED+21)
    # Small slips of exposed primer, punctures, and a ring of water under
    # the double folded edge. Everything is local to the service shade.
    shade=empty('shade details',B.LANE_BULB)
    q=Parts(); beads=Parts()
    for i in range(17):
        a=rr.uniform(0,tau)
        w=rr.uniform(.011,.109)
        n=8
        v=[]
        for j in range(n):
            angle=a+w*j/(n-1)
            z=rr.uniform(-.009,-.006)
            v.extend([(.1614*cos(angle),.1614*sin(angle),z),
                      (.1614*cos(angle),.1614*sin(angle),z+rr.uniform(.001,.0073))])
        q.add(v,[(k,k+2,k+3,k+1) for k in range(0,2*n-2,2)],'rust' if i%2 else 'chalk')
    for i in range(27):
        a=rr.uniform(0,tau)
        radius=rr.uniform(.00145,.0049)
        drop(beads,V((.158*cos(a),.158*sin(a),-.0108)),radius,aspect=rr.uniform(.94,1.61))
    for i in range(6):
        a=i*tau/6+.18
        q.rod((.052*cos(a),.052*sin(a),.08),(.059*cos(a),.059*sin(a),.086),.0048,'brass',8)
    # Thin stepped pressing, rust at the screw line and a split pin guard.
    for z,r,m in ((.078,.056,'blue'),(.059,.073,'zinc'),(.028,.122,'blue'),(.005,.157,'blue')):
        hoop(shade,(0,0,z),r,.0029,m,48)
    hoop(shade,(0,0,-.010),.159,.0019,'zinc',54)
    q.done('worn corners',parent=shade)
    # A loose split pin and retaining wires, looped back over the lip.
    for a in (-2.73,-1.71,-.87):
        d=V((cos(a),sin(a),0))
        cross=V((-d.y,d.x,0))
        wire('retaining clip',shade,[d*r+cross*y+V((0,0,z)) for r,y,z in (
              (.122,-.003,.03),(.151,-.003,.012),(.164,-.005,.002),(.165,-.004,-.014),
              (.152,.004,-.014),(.15,.005,.0),(.164,.004,.006),(.143,.002,.021))],.0023,'brass')

    beads.done('caught water',parent=shade)
    # The bakelite pull hangs from a guide eye beyond the shade, and clears
    # the cutout below it. Small oval links in a braided cotton cord.
    p=Parts()
    p.rod((.138,0,.16),(.146,-.119,.133),.007,'zinc',10)
    p.rod((.146,-.119,.133),(.171,-.127,.135),.009,'iron')
    p.done('pull guide',parent=shade)
    hoop(shade,(.153,-.124,.121),.013,.0032,'brass',14,(pi/2,0,.26))
    cord=empty('pull cord',(.153,-.125,.117),(.019,.022,-.27),shade)
    wire('dry cotton',cord,[(0,0,.008),(.002,-.003,-.119),(-.002,-.004,-.297),(.002,-.004,-.385)],.0028,'sisal',res=1)
    for i in range(3):
        hoop(cord,(.002,-.004,-.367+i*.01),.006,.0026,'string',12)
    lathe('bakelite pull',cord,[(0,-.048),(.012,-.047),(.016,-.041),(.016,-.034),(.01,-.011),
          (.014,-.008,1),(.014,-.001),(.01,.003),(0,.004)],'umber glaze',(.002,-.004,-.384),18)
    wire('pull ring',cord,[(.026*cos(i*tau/24),-.002,-.451+.024*sin(i*tau/24)) for i in range(24)],.0032,'brass',True,1)
    craft.sway(cord,index=1,amplitude=.16,frames_per_swing=35,seed=19)
    craft.sway(cord,index=0,amplitude=.068,frames_per_swing=32,seed=13)

def wire_repairs():
    # The rubber jacket has two hand-taped repairs and a wedged batten
    # carrying the lower loop. One loose ragged end catches gusts.
    rr=random.Random(SEED+22)
    q=Parts()
    pole=empty('wire details',B.LANE_POLE)
    for i,(p0,p1,r) in enumerate((((-.079,-.169,3.433),(-.062,-.124,3.166),.018),
            ((-.051,-.052,2.93),(-.051,-.025,2.789),.014))):
        p0,p1=V(p0),V(p1)
        for k in range(7):
            f=.43+k*.047
            p=p0.lerp(p1,f); m='string' if k in (0,6) else 'sisal'
            q.rod(p,p0.lerp(p1,f+.048),r*rr.uniform(.99,1.14),m,11)
        if i==0:
            wire('tape tail',pole,[p,p+V((-.017,-.019,-.025)),p+V((-.056,-.029,-.033)),p+V((-.063,-.034,-.092))],.004,'cable',res=1)
    for s in (-1,1):
        # Match the elliptical service-loop coordinates at t = +/- pi/2.
        for j in range(3):
            x=-.069-.049*s
            y=.042+s*.116
            q.rod((x,y,2.909+j*.018),(x,y,2.929+j*.018),.019,'string' if j!=1 else 'sisal',11)
    wire('service loop tie',pole,[(-.069,.042,2.849),(-.011,.039,2.829),(.021,0,2.812),(-.027,-.049,2.815),(-.068,.017,2.811),(-.069,.042,2.849)],.006,'sisal')
    for i in range(16):
        z=rr.uniform(2.224,2.451)
        a=rr.uniform(-2.98,-1.069)
        rad=.047-.014*z/2.83
        drop(q,V((rad*cos(a),rad*sin(a),z)),rr.uniform(.001,.0045),V((cos(a),sin(a),-.53)),.81)
    # A peened doubler plate where the diagonal brace meets the standard.
    q.box((-.049,-.012,2.523),(.018,.061,.103),'rust',(0,-.102,0))
    for z in (2.495,2.55):
        q.rod((-.043,-.022,z),(-.068,-.022,z),.009,'zinc',6)
    q.done('service splice',parent=pole)

def cutout_finish(box):
    q=Parts()
    # Raised beads around the little porcelain insert.
    for s in (-1,1):
        q.box((s*.032,-.082,-.005),(.006,.011,.136),'glaze')
        q.box((0,-.082,-.005+s*.066),(.061,.01,.007),'glaze')
        for t in (-1,1):
            q.rod((s*.061,-.073,t*.086),(s*.061,-.086,t*.086),.0065,'zinc',8)
            q.box((s*.061,-.0867,t*.086),(.008,.002,.0018),'iron',(0,.56*s,0))
        for i in range(3):
            q.rod((s*.034,0,-.119-i*.011),(s*.034,0,-.125-i*.011),.018,'glaze',10)
        q.box((s*.061,-.076,.011),(.021,.012,.022),'iron')
        q.box((s*.061,-.082,.011),(.016,.005,.013),'brass')
    for i in range(3):
        q.box((0,-.106,-.022+i*.014),(.04,.009,.006),'brass')
    q.done('cutout contacts',.0009,box)

def umbrella_wear(crook):
    p=Parts()
    for i in range(19):
        t=i*pi/21
        p.rod((.044*cos(t),0,.044*sin(t)-.044),(.044*cos(t+pi/21),0,.044*sin(t+pi/21)-.044),
              .0113,'gilt' if i%4 else 'wood4',9)
    p.rod((.044,0,-.034),(.044,0,-.068),.011,'brass',12)
    p.rod((-.044,0,-.091),(-.044,0,-.136),.013,'chalk',12)
    p.box((-.058,-.041,-.442),(.034,.012,.032),'umber')
    p.rod((-.058,-.043,-.442),(-.058,-.054,-.442),.009,'brass',10)
    p.done('rattan crook',parent=crook)
    # A thin water trail really moves down the folds.
    for j,a in enumerate((3.54,4.46,3.86)):
        q=Parts()
        drop(q,V(O),.004,aspect=1.52)
        bead=q.done('umbrella bead',parent=crook)
        for i in range(15):
            t=i/14
            r=.056*(1-t**3*.89)*(1-.36*math.exp(-((t-.36)/.079)**2))
            bead.location=(-.044+r*cos(a+t),r*sin(a+t),-.23-.642*t)
            bead.scale=(.2,.2,.2) if i in (0,14) else (1,1,1)
            bead.keyframe_insert('location',frame=i*5+16*j)
            bead.keyframe_insert('scale',frame=i*5+16*j)
        for fc in bead.animation_data.action.fcurves: fc.modifiers.new('CYCLES')


# WASHDAY BASKET AT THE MOUTH
def washday(pannier,h):
    """An old two-handled wash basin, nested askew inside the cane."""
    root=empty('washday',(.008,.001,h-.062),(-.074,.1,-.206),pannier)
    m='glaze blue iron'
    shape=[(0,0),(.112,0),(.118,.003),(.126,.019),(.154,.062),(.181,.098),
           (.187,.125),(.193,.132,1),(.202,.135),(.206,.14),(.206,.145),
           (.203,.15),(.194,.152),(.191,.149,0),(.185,.137),(.18,.127),(.175,.1),
           (.15,.064),(.115,.015),(.109,.008),(0,.008)]
    lathe('enamel basin',root,shape,m,n=56)
    for z,r in ((.081,.169),(.091,.176),(.124,.187)):
        hoop(root,(0,0,z),r,.002,'blue',48)
    q=Parts()
    for s in (-1,1):
        for t in (-1,1):
            q.rod((s*.162,t*.038,.11),(s*.182,t*.038,.11),.009,'zinc',10)
        wire('tin bail',root,[(s*(.177+.051*sin(pi*i/14)),.04*cos(pi*i/14),.11+.024*sin(pi*i/14)) for i in range(15)],.005,'iron',res=1)
    rr=random.Random(SEED+39)
    for i in range(23):
        a=rr.uniform(-pi,pi)
        z=rr.uniform(.139,.145)
        r=rr.uniform(.0028,.0086)
        pt=V((.206*cos(a),.206*sin(a),z))
        q.rod(pt- V((.001*cos(a),.001*sin(a),0)),pt+V((.0006*cos(a),.0006*sin(a),0)),r,'rust' if i%3 else 'iron',6,r*.65)
    q.done('enamel losses',parent=root)
    damp_rim(root)
    # A slanted ridged bamboo scrub board propped against the rim
    board=empty('scrub board',(0,.026,.022),(-.586,-.199,.252),root)
    q=Parts(); nails=Parts()
    q.box((0,0,.205),(.208,.022,.407),'wood2')
    for s in (-1,1):
        q.box((s*.075,0,.442),(.045,.022,.073),'wood2')
        q.box((s*.05,-.002,.446),(.008,.022,.044),'wood3',(0,s*.081,0))
    for k in range(21):
        z=.061+k*.016
        if k==3:
            q.box((-.037,-.014,z),(.11,.019,.011),'wood4',(.25,-.019,0))
            q.box((.076,-.014,z+.001),(.03,.018,.009),'wood1',(.28,.026,0))
        else:
            q.box((0,-.014,z+rr.uniform(-.001,.001)),(.183,.019,.011),rr.choice(['gilt','wood1','wood3','gilt']),(.32,rr.uniform(-.011,.011),.012))
        for j in range(4):
            x=rr.uniform(-.083,.065)
            nails.box((x,-.025,z+rr.uniform(-.003,.003)),(rr.uniform(.004,.025),.001,rr.uniform(.00067,.0024)),rr.choice(['wood3','gilt','wood4']),(0,.032,0))
    for side in (-1,1):
        q.box((side*.104,-.006,.244),(.021,.036,.484),'wood4')
        for z in (.032,.414,.47):
            nails.rod((side*.103,-.024,z),(side*.103,-.028,z),.005,'zinc',6)
    q.box((0,-.02,.409),(.212,.029,.025),'wood1')
    q.box((0,-.005,.478),(.223,.039,.03),'wood0')
    for j in range(4):
        wire('scrub repair',board,[(x,yy,.294+j*.007) for x,yy in [(.096,.012),(.087,-.021),(.092,-.025),(.116,-.025),(.118,.012)]],.0021,'rust',True)
    # Abandoned cotton hanging loop
    wire('cloth loop',board,[(.031,0,.444),(.014,-.035,.473),(.033,-.052,.535),(.056,-.044,.522),(.019,-.021,.458),(.034,.006,.451),(.043,.021,.475),(.04,.017,.491),(.043,-.018,.492),(.014,-.035,.473)],.0038,'sisal',res=1)
    q.done('wash ridges',.0027,board)
    nails.done('copper tacks',parent=board)
    # Damp, darned blue cotton draped over the near rim.
    washcloth(root)

def washcloth(root):
    row=((.11,.044),(.154,.106),(.172,.146),(.185,.156),(.2,.16),(.212,.154),(.238,.128),
         (.253,.102),(.265,.054),(.267,.015),(.266,-.022),(.265,-.056),(.268,-.097),(.261,-.135))
    n=26
    p=Parts();v=[]
    for j,(r,z) in enumerate(row):
        for i in range(n+1):
            t=i/n-.5; f=j/(len(row)-1)
            a=t*.768-pi*.671+.033*sin(f*7)+f*.119
            d=.009*sin(t*21+f*4)+.007*cos(t*37-f)
            rr=r+d*min(1,abs(j-4)*.23)
            v.append((rr*cos(a),rr*sin(a),z+.005+d*(.4+f)+f**4*(.05*t+.011*sin(12*t))))
    panels=[]
    for j in range(len(row)-1):
        for i in range(n):
            a=j*(n+1)+i
            m='washed' if j not in (9,11,12) else ('linen' if j==11 else 'oilcloth')
            if i==1 or i==24:m='linen'
            panels.append(((a,a+1,a+n+2,a+n+1),m))
    p.panels(v,panels)
    for i in range(n):
        a=12*(n+1)+i
        v0=V(v[a]);v1=V(v[a+1])
        p.rod(v0+V((-.002,-.002,0)),v0.lerp(v1,.67)+V((-.002,-.002,0)),.0013,'sisal',4)
    for i in range(n+1):
        x,y,z=v[-i-1]
        p.rod((x,y,z),(x+.003*sin(i*2),y+.004*cos(i),z-.012-.01*sin(i*1.85)),.0017,'washed',4)
    cloth=p.done('rinse cloth',parent=root)
    thick=cloth.modifiers.new(P+'rolled edges','SOLIDIFY');thick.thickness=.0014
    basis=cloth.shape_key_add(name=P+'hang'); flap=cloth.shape_key_add(name=P+'flap')
    for i,v in enumerate(basis.data):
        x,y,z=v.co
        t=(max(0,.07-z)/.22)**2
        flap.data[i].co=v.co+t*V((.034,-.029-.019*sin(20*x),.021))
    for f,g in GUST:
        flap.value=g;flap.keyframe_insert('value',frame=f+3.5)

def rim_detail(root,weave,n,bands,seed):
    """Folded ends of upright splints clinch the paired top hoops."""
    rr=random.Random(SEED+521+seed)
    p=Parts()
    for k in range(0,n,2):
        v=[]
        material=rr.choice(['gilt','sisal','fibre','reed','wood1'])
        for lift,b in ((.001,-1.78),(.009,-.82),(.008,-.25),(.006,.243),(0,.47),
                (-.007,.18),(-.01,-.51),(-.012,-1.41)):
            for u0 in (-.117,.117):
                v.append(weave(k+u0+b*.093,bands+b,lift))
        p.add(v,[(j,j+1,j+3,j+2) for j in range(0,14,2)],material,True)
        if k%8==0:
            a=V(weave(k,bands-.31,.008))
            b=V(weave(k-.16,bands-1.46,.011))
            c=V(weave(k-.33,bands-2.04,.024))
            p.rod(a,b,.0025,'gilt',5)
            p.rod(b,c,.0022,'sisal',5,.0007)
    # One darkened reinforcing round running discontinuously through it.
    for j in range(n):
        if j%11==1:continue
        a=V(weave(j,bands*.46,.003))
        b=V(weave(j+1,bands*.46,.003))
        p.rod(a,b,.0035,'wood2',5)
    p.done('basket lashings',parent=root)

def damp_rim(root):
    rr=random.Random(SEED+65)
    beads=Parts()
    for k in range(19):
        a=rr.uniform(-2.72,.13)
        drop(beads,V((.2*cos(a),.2*sin(a),.151)),rr.uniform(.0021,.0047),V((0,0,1)),.86)
    beads.done('basin water beads',parent=root)

def tyre_finish(ob,side,z):
    # Canvas tyre shoulders abraded to a thin off-white line. The tread and
    # occasional mud pellets interrupt the strip of wet reflected sky.
    rr=random.Random(SEED+213+side)
    q=Parts()
    for s in (-1,1):
        hoop(ob,(0,0,.024*s),z-.032,.0061,'glaze',48)
        hoop(ob,(0,0,.02*s),z-.046,.0038,'chalk',48)
        hoop(ob,(0,0,.035*s),.052,.005,'brass',24)
    for k in range(58):
        a=tau*(k+.12)/58
        def circle(t,r,d):
            return (r*cos(t),r*sin(t),d)
        s=(-1)**k
        if cos(a)<.993:
            q.rod(circle(a-.026,z-.0042,.012*s),circle(a+.033,z-.002,-.005*s),
                  .0037,'cable' if k%7 else 'joint',6)
        if k in (1,2,22,28,29,45,46,47,50):
            q.rod(circle(a,z-.011,.017*side),circle(a+.028,z-.01,.021*side),rr.uniform(.005,.008),'mud',6,.004)
        if k%2 and k!=31:
            q.rod(circle(a,z-.059,side*.011),circle(a+.007,z-.058,side*.017),.0047,'zinc',6)
    q.rod((0,0,.036*side),(0,0,.05*side),.034,'zinc',6)
    q.rod((0,0,.049*side),(0,0,.058*side),.021,'rust',8)
    q.rod((-.031,.011,.053*side),(.026,-.011,.053*side),.0035,'brass',6)
    q.rod((-.22,-.109,0),(-.24,-.12,0),.005,'brass',8)
    q.rod((-.24,-.12,0),(-.247,-.1235,0),.008,'cable',8)
    q.done('road grit and cotters',parent=ob)

def drain_plants():
    rr=random.Random(SEED+121)
    for k,(x,y) in enumerate(JOINT_GROWTH):
        plant=empty('silt clump',(x,y,Z-.005))
        q=Parts()
        for j in range(rr.randint(7,14)):
            a=rr.random()*tau
            length=rr.uniform(.038,.128)
            anchor=V((rr.uniform(-.016,.016),rr.uniform(-.032,.032),0))
            fan=V((cos(a),sin(a),0))
            v=[]
            for i in range(7):
                t=i/6
                mid=anchor+fan*(length*t*t*.71)+V((0,0,length*t*(1.32-.56*t)))
                width=rr.uniform(.005,.01)*(1-.992*t)
                side=V((-sin(a+t),cos(a+t),.14))
                v.extend((mid-width*side,mid+width*side))
            q.add(v,[(i,i+1,i+3,i+2) for i in range(0,12,2)],rr.choice(['leaf1','leaf0','leaf3','leaf4','trunk']),True)
            if j<3:
                q.rod(anchor,anchor+V((.009,.004,length)),.0016,'vein',5)
                q.rod(anchor+V((.009,.004,length)),anchor+V((.014,.005,length+.018)),.003,'gilt',5,.0011)
        q.done('drain shoots',parent=plant)
        if k<6:
            craft.sway(plant,index=1,amplitude=.25,frames_per_swing=29,seed=k+75)
    # Damp foot rings, lime chips, split brick shims wedged level on the grates.
    q=Parts()
    for j,(x,y,h,r,_,_,_) in enumerate(POTS[:5]):
        for k in range(13):
            a=rr.uniform(0,tau)
            rad=r*rr.uniform(.62,.94)
            q.rod((x+rad*cos(a),y+rad*sin(a),-.002),(x+rad*cos(a)+.003,y+rad*sin(a),rr.uniform(.0025,.009)),
                rr.uniform(.003,.016),rr.choice(['moss','joint','mud','umber']),5,.003)
        if j in (1,3,4):
            q.box((x+.016,y,-.007),(r*1.39,r*1.455,.013),'rust',(0,0,.117))
    for x,y,w,d in ((2.176,.866,.242,.271),(2.145,3.477,.24,.257),
            (2.146,4.711,.255,.254),(4.286,1.698,.295,.337),(2.18,1.754,.25,.48)):
        for i in (-1,1):
            q.box((x,y+d*.231*i,-.016),(w,d*.39,.033),'wood2' if i==1 else 'wood4',(0,0,rr.uniform(-.03,.03)))
    q.done('shims and silt')


def market_gear(cart):
    """A rain hat wedged up on the tarp rolls, and the last string of garlic."""
    rr=random.Random(SEED+710)
    # Palm leaves under a cage of bamboo strips. The cap and rings have
    # the same slightly misshapen edge as the reed panels.
    hat=empty('field hat',(-.026,.348,1.302),( .57,-.46,-.26),cart)
    def cone(t,a,d=0):
        rad=.303*t*(1+.025*sin(3*a+1)+.014*cos(5*a))
        return V((rad*cos(a),rad*sin(a),.155*(1-t**1.11)+t**2*(.013*sin(2*a)+.007*cos(a*5))+d))
    p=Parts()
    bands=14
    sectors=50
    for j in range(sectors):
        tone=rr.choice(('reed','gilt','chalk','reed','sisal'))
        v=[]
        for i in range(bands+1):
            for k in (0,1):
                t=.05+.95*i/bands
                a=(j+k)*tau/sectors+.13*t
                v.append(cone(t,a,.0014*(-1)**(i+j+k)))
        p.add(v,[(i,i+2,i+3,i+1) for i in range(0,2*bands,2)],tone,True)
        if not j%2:
            wire('hat reed',hat,[cone(t,j*tau/sectors+.13*t,.003) for t in [i/12 for i in range(1,13)]],
                 .0023,'wood1' if j%6 else 'fibre')
        if j%3==0:
            a=j*tau/sectors+.13
            wire('brim stitches',hat,[cone(t,a+k,d) for t,k,d in
                 ((.928,-.015,-.009),(1.012,0,-.008),(1.017,.008,.003),(.98,.014,.009),(.941,.025,.004))],
                 .0023,'linen')
    palm=p.done('palm leaf lining',parent=hat)
    palm.modifiers.new(P+'double layer','SOLIDIFY').thickness=.003
    for i,t in enumerate((.11,.26,.48,.687,.83,.96,1)):
        wire('split bamboo',hat,[cone(t,j*tau/55,.003 if i<6 else -.001) for j in range(55)],
            .003 if i<5 else .0058,'fibre' if i<6 else 'wood2',True,1)
    lathe('oiled crown',hat,[(0,.15),(.039,.135),(.04,.146,1),(.031,.15),(.018,.163),(0,.164)],'string umber',n=16)
    # A doubled cotton tie on the handle of the lower pannier.
    for s in (-1,1):
        wire('chin strap',hat,[(s*.169,-.138,.027),(s*.19,-.229,-.01),(s*.196,-.266,-.031),
            (s*.182,-.282,-.078),(s*.146,-.248,-.135),(s*.133,-.226,-.142)],.0054,'rose',res=1)
    wire('braid carrier',cart,[(-.264,-.36,.871),(-.201,-.417,.846),(-.054,-.449,.818),
         (.07,-.447,.814),(.232,-.399,.858),(.267,-.347,.877)],.0056,'reed',res=1)
    string=empty('garlic plait',(.139,-.433,.833),(.07,.085,-.26),cart)
    for i in range(3):
        wire('braided straw',string,[(.01*sin(i*2.094+j*.79),-.011+.01*cos(i*2.094+j*.79),.028-.0125*j)
             for j in range(25)],.0064,'gilt' if i else 'sisal')
    for j in range(9):
        s=(-1)**j
        root=empty('bulb',(.035*s+.009*sin(j),rr.uniform(-.058,-.038),-.057-.027*j),
                   (rr.uniform(-1.28,-.61),-.68*s,rr.uniform(-.35,.35)),string)
        size=rr.uniform(.032,.043)
        def flutes(r,z,a,k):
            return r*(1+.104*cos(7*a+j)),z+.001*sin(a*3+j)
        lathe('garlic skin',root,[(0,-.69*size),(.49*size,-.68*size,1),(.92*size,-.33*size),
            (size,.19*size),(.55*size,.73*size),(.175*size,size),(.113*size,1.68*size)],
              'sisal '+('glaze' if j%3 else 'chalk'),n=14,warp=flutes)
        for k in range(5):
            a=k*2.4
            wire('dry root',root,[(.01*cos(a),.01*sin(a),-.66*size),(.012*cos(a),.014*sin(a),-.98*size),
                (.019*cos(a+.2),.016*sin(a),-rr.uniform(1.12,1.48)*size)],.0017,'sisal')
    craft.sway(string,index=1,amplitude=.101,frames_per_swing=34,seed=334)
    craft.sway(string,index=0,amplitude=.045,frames_per_swing=39,seed=765)
    # Long pale slats and a worn iron edging catch the sky under the cart.
    p=Parts()
    for j in range(3):
        p.box((.008,-.374,.488+j*.081),(.465,.013,.047),'chalk' if j==1 else 'reed',(0,.017*j,.006))
    for s in (-1,1):
        for z in (.455,.716):
            p.box((.238*s,-.39,z),(.074,.016,.021),'zinc',(0,-s*.035,.016))
            p.rod((s*.244,-.398,z),(s*.244,-.407,z),.0083,'brass',6)
        wire('rope splice',cart,[(s*.215+.029*cos(i*.52),-.767-.00255*i+.014*sin(i*.52),
             .591+.00105*i+.029*sin(i*.52)) for i in range(45)],.0043,'chalk' if s<0 else 'sisal',res=1)
    p.done('replacement battens',.0019,cart)

def support(pot,h,r,j):
    # A battered bamboo stake, one sun-whitened splint still tied across a
    # longitudinal split. Uneven cotton hitches retain the low stems.
    rr=random.Random(SEED+1100+j)
    p=Parts()
    def post(t):
        return V((-.125 if not j else -.096,-.055 if not j else -.04,h*.87))+V((-.088,.032,1.114) if not j else (-.073,-.016,.561))*t
    for i in range(5):
        a,b=post(i/5),post((i+1)/5)
        rad=(.013 if not j else .009)*(1.27-i*.069)
        p.rod(a,b,rad,'gilt' if i%3 else 'fibre',8,rad*.943)
        p.rod(b,b.lerp(a,.076),rad*1.061,'reed',9,rad*1.21)
        p.rod(b,b.lerp(a,.029),rad*1.11,'trunk',9)
    p.rod(post(1),post(1.002),rad*.69,'wood2',9)
    p.rod(post(.586)+V((-.003,-rad,0)),post(1.045)+V((-.003,-rad,0)),.0033,'reed',5,.001)
    p.done('cane stake',.0007,pot)
    for i,t in enumerate((.29,.66)):
        a=post(t)
        for k in range(3):
            wire('twine',pot,[a+V((.013+(.124 if not j else .096)*(1+cos(u)),.146*sin(u)+.025,
                            .009*k+.014*cos(u+.34*k))) for u in [tau*l/29 for l in range(29)]],
                 .0042,'sisal' if i else 'string',True,1)
        wire('lashing',pot,[a+V((.021*cos(u),.021*sin(u),.0012*u-.009)) for u in [l*.56 for l in range(32)]],
             .0041,'sisal' if i else 'string')
        for s in (-1,1):
            wire('end of knot',pot,[a+V((-.012,-.009,.003)),a+V((-.034,-.022,.014)),a+V((-.052,-.018*s,-.009)),
                 a+V((-.057,-.031*s,-.057+.019*s))],.0036,'reed')
    if j==2:
        # Lower leafy forks lean over the lip of the pot. Do not perturb
        # the layout seed of the six older stems.
        state=rng.getstate()
        rng.seed(SEED+182)
        for k in range(3):
            p=Parts()
            az=-2.63+1.08*k
            axis=V((cos(az),sin(az),0))
            def branch(t):
                return axis*(.062+.145*t)+V((-.005,-.046,.35*t-.212*t*t))
            for i in range(6):
                p.rod(branch(i/6),branch((i+1)/6),.0053-.00053*i,'trunk',6)
            for i in range(7):
                blade(p,branch(.31+i*.112),az+(-1)**i*rr.uniform(.48,1.37),
                     rr.uniform(.072,.137),rr.uniform(.018,.044),rr.uniform(.27,.95),
                     rr.uniform(.513,1.07),rr.uniform(-.68,.72),rr.choice(('leaf5','leaf1','leaf4','leaf6','leaf2')))
            ob=p.done('new shoots',parent=pot,pt=(0,0,h*.88))
            bend(ob,.219,.83+1.67*k,.213)
        rng.setstate(state)

def wash_hook():
    """A small work cloth aired out on a twisted hanger by the basins."""
    post=empty('wash peg',B.LANE_POLE)
    # Wall-facing bracket doglegs forward clear of the fuse tails.
    p=Parts()
    p.rod((-.024,.013,1.746),(-.355,.013,1.764),.011,'zinc',10)
    p.rod((-.342,.013,1.761),(-.342,.013,1.796),.01,'iron',10)
    p.rod((-.322,.013,1.759),(-.322,.013,1.784),.007,'iron',8)
    p.rod((-.027,.018,1.603),(-.266,.013,1.76),.008,'iron',7)
    for h in (1.744,1.611):
        p.rod((0,0,h-.011),(0,0,h+.011),.049,'zinc',17)
        p.box((-.046,.006,h),(.024,.036,.039),'rust')
        p.rod((-.046,-.018,h),(-.046,-.006,h),.0083,'brass',6)
    p.done('clothes rod',.001,post)
    h=empty('hanger',(-.332,.013,1.776),parent=post)
    # The hook plane is perpendicular to the rod. Its neck joins both
    # shoulders in a tight twist. The bar bows a little under the weight.
    wire('slipped hook',h,[(.002,.031,-.031),(.002,.031,-.017),(0,.018,-.003),
        (.001,.004,0),(-.001,-.013,-.003),(-.002,-.023,-.015),(-.005,-.023,-.033),
        (-.004,-.012,-.046),(0,0,-.06),(0,0,-.092)],.0038,'zinc',res=1)
    wire('bent hanger',h,[(.003,0,-.066),(.013,0,-.092),(.162,.002,-.147),(.181,0,-.161),(.18,0,-.172),
        (.168,0,-.181),(.108,0,-.182),(-.068,.001,-.186),(-.173,0,-.181),(-.19,0,-.175),(-.19,0,-.159),
        (-.162,0,-.145),(-.012,0,-.091),(-.003,0,-.068)],.0031,'zinc',res=1)
    wire('twisted coat hook',h,[(.0067*cos(t),.0067*sin(t),-.093+.0014*t)
        for t in [i*.679 for i in range(34)]],.0026,'rust')
    M['cotton']=S._mat(P+'faded madder','#C98670',.62,0,11,.00071,(1.24,1,.57),'#927466',.057,.45)
    M['thread']=S._mat(P+'bleached warp','#EDD1A3',.62,0,13,.00057,(1,1,.72),'#A88C6B',.036,.39)
    # A faded checked hem against the brighter return.
    v=[]; panels=[]; w=24
    rows=[(.031,-.169),(.026,-.119),(.028,-.081),(.022,-.038),(.014,-.013),(.008,.003),
          (0,.008),(-.01,.002),(-.014,-.012),(-.017,-.035),(-.018,-.062),(-.021,-.086),
          (-.027,-.111),(-.025,-.142),(-.036,-.168),(-.033,-.191),(-.036,-.212),(-.035,-.224),
          (-.031,-.237),(-.038,-.246),(-.041,-.253),(-.041,-.269),(-.039,-.276)]
    for i,(y,z) in enumerate(rows):
        for j in range(w+1):
            t=j/w-.5
            fall=max(0,-z)/.276
            y0=.014*sin(t*23+fall*3)+.007*sin(t*37+fall*2.7)+.004*cos(53*t-fall*1.7)
            crease=.014*fall*sin(7*t)+.008*fall*sin(t*19)
            v.append((t*(.196+.022*fall)-.023+.024*fall**1.61,y+fall*y0,
                z-.184+crease+.061*t*fall+.003*t))
            if i*j:
                a=i*(w+1)+j
                m='cotton'
                if i in (17,19,20) or j in (2,4,22,23):m='thread'
                if i in (18,21) or j in (3,21):m='string'
                if i==22:m='linen'
                panels.append(((a-w-2,a-w-1,a,a-1),m))
    q=Parts()
    q.panels(v,panels)
    for i in range(0,w+1):
        p0=V(v[-i-1])
        q.rod(p0,p0+V((.004*sin(2*i),.004*sin(i),-.009-.005*cos(3*i))),.0016,'thread',4)
    ob=q.done('flannel',parent=h)
    ob.modifiers.new(P+'turned edges','SOLIDIFY').thickness=.00151
    basis=ob.shape_key_add(name=P+'fold')
    flap=ob.shape_key_add(name=P+'snap')
    for k,b in enumerate(basis.data):
        x,y,z=b.co
        flap.data[k].co=b.co+V((.043+.019*sin(26*x+10*z),.047+.021*cos(32*x),.024-.141*x))*max(0,-z-.199)**1.54*7.3
    for f,g in GUST:
        flap.value=g
        flap.keyframe_insert('value',frame=f+1)
        h.rotation_euler=(.128*g,-.178*g,-.51+.34*g+.051*sin(f*.15))
        h.keyframe_insert('rotation_euler',frame=f+4)
    for i,(x,r) in enumerate(((-.096,.127),(.054,-.072),(.135,.36))):
        peg=empty('clothes pin',(x,0,-.178),(-.18,r,.08),h)
        p=Parts()
        for s in (-1,1):
            p.box((0,.012*s,.007),(.014,.008,.076),'reed' if i<2 else 'wood1',(-.12*s,0,0))
        p.rod((-.01,0,.011),(.011,0,.011),.008,'zinc',8)
        p.done('wooden spring peg',.0009,peg)
        wire('peg spring',peg,[(-.01, .014,-.003),(-.01,.004,.013),(-.007,-.015,.024),
             (.007,-.015,.024),(.008,-.015,.004),(.01,.013,-.006)],.0017,'iron')

def post_cap():
    post=empty('cable saddles',B.LANE_POLE)
    q=Parts()
    # Porcelain spools on the far side of the arm with a short rubber
    # service loop between each one and the taped junction.
    q.box((-.145,.031,2.826),(.34,.047,.019),'zinc',(0,-.023,.03))
    q.box((-.148,.049,2.839),(.327,.01,.029),'iron',(0,-.023,.03))
    for j,x in enumerate((-.197,-.282)):
        q.rod((x,.03,2.801),(x,.03,2.938),.0084,'rust',9)
        q.rod((x,.03,2.926),(x,.03,2.944),.014,'zinc',6)
        lathe('cleat',post,[(.008,0),(.019,.005),(.027,.012),(.031,.016),(.03,.027),(.021,.034),
              (.02,.054),(.03,.06),(.03,.072),(.021,.078),(.011,.082)],
              'glaze' if j else 'chalk',(x,.03,2.847),14)
        pts=[(-.065-j*.003,-.133-j*.006,3.214+j*.036),(-.104-j*.027,-.067,3.076+j*.009),
              (x-.013,-.016,2.989),(x-.026,.008,2.915),(x-.023,.031,2.89),
              (x,.054,2.889),(x+.021,.042,2.884),(x+.039,-.016,2.838),
              (x+.065,-.025,2.802),(-.111,-.03,2.792),(-.023,-.033,2.784)]
        wire('doubled lead',post,pts,.0057,'cable' if j else 'wood2',res=1)
    # A peeling stripe and the trace of a removed notice curled around
    # the pole below the arm. No lettering.
    rr=random.Random(SEED+427)
    for i in range(4):
        z=2.217+i*.031
        v=[]
        for j in range(17):
            a=-3.27+.153*j
            t=rr.uniform(-.006,.003)
            r=.047-.014*z/2.83+.0011
            v.extend([(r*cos(a),r*sin(a),z+dz+.006*sin(a*2)+.003*a) for dz in (t,.023-t)])
        q.add(v,[(j,j+2,j+3,j+1) for j in range(0,32,2) if rr.random()>.19],
              ('chalk','rose','chalk','linen')[i],True)
    for z in (2.211,2.343):
        wire('pole strap',post,[(.0388*cos(a),.0388*sin(a),z+.0021*cos(2*a))
             for a in [i*tau/30 for i in range(30)]],.0031,'rust',True)
    q.done('pole strap and splice',.00068,post)

def splash(position,frame,period,seed):
    """Rain crowns concentrated in the strips of water at the mouth."""
    rr=random.Random(seed)
    q=Parts()
    verts=[]
    n=19
    for i in range(n):
        a=tau*i/n
        r=rr.uniform(.014,.019)
        height=rr.uniform(.006,.014)*(.55 if i%2 else 1.81)
        for rad,z in ((r*.44,-.001),(r,height),(r*1.32,-.001)):
            verts.append((rad*cos(a),rad*sin(a),z))
    q.add(verts,[(3*i+j,3*i+j+1,3*((i+1)%n)+j+1,3*((i+1)%n)+j)
                 for j in range(2) for i in range(n)],'pool',True)
    for k in range(4):
        a=tau*(k+rr.random())/4
        r=rr.uniform(.016,.026)
        p=V((r*cos(a),r*sin(a),rr.uniform(.021,.046)))
        dirs=(V((.0032,0,0)),V((0,.0032,0)),V((0,0,.0048)))
        q.add([p+d for d in dirs]+[p-d for d in dirs],
              [(0,1,2),(1,3,2),(3,4,2),(4,0,2),(0,5,1),(1,5,3),(3,5,4),(4,5,0)],'rain',True)
    ob=q.done('crowns',pt=position)
    for f,xy,z in ((0,.04,.01),(.82,.61,.81),(1.52,.92,1),(2.66,1.7,.53),(3.58,2,.017),(4,.001,.001),(period-1,.001,.001),(period,.04,.01)):
        ob.scale=(xy,xy,z)
        ob.keyframe_insert('scale',frame=f+frame)
    for fc in ob.animation_data.action.fcurves:
        fc.modifiers.new('CYCLES')
        for k in fc.keyframe_points:k.interpolation='LINEAR'

def windfall():
    """Wet market litter left as obstructions divert the surface water."""
    rr=random.Random(SEED+612)
    mesh=Parts()
    anchor=empty('windfalls')
    # Broken tea-coloured crocks have slick insides and a powdery fracture.
    for i in range(7):
        x=rr.uniform(3.73,3.989)
        y=rr.uniform(.287,.427)+(.201 if i%3 else 0)
        a=rr.uniform(0,tau)
        verts=[]
        for k in range(5):
            s=a+tau*k/5
            r=rr.uniform(.014,.049)
            z=.001+.023*(.5+.5*sin(s+a))**2
            verts.append((x+r*cos(s),y+r*sin(s),z-.004))
        mesh.add(verts+[(x1,y1,z+.006) for x1,y1,z in verts],
             [(k,(k+1)%5,(k+1)%5+5,k+5) for k in range(5)],'fibre')
        mesh.add([(x1,y1,z+.006) for x1,y1,z in verts],[(0,1,2,3,4)],'umber' if i not in (2,4) else 'terracotta')
    for i in range(3):
        pt=(3.104+.127*i,.115+.105*i,.005)
        cap=empty('bottle crown',pt,(.063,-.136,.7*i),anchor)
        def flute(r,z,a,k):
            return r+.00165*cos(a*13)*(k<2),z
        lathe('crimped edge',cap,[(.016,-.004),(.014,.001),(.013,.003,1),(0,.003)],
              'zinc '+('rose' if i else 'blue'),n=26,warp=flute)
    for x,y in ((3.52,.071),(3.56,.131),(3.512,.187),(3.343,.29),(2.96,.316)):
        a=rr.uniform(-pi,pi)
        p=V((x,y,.0051));t=V((cos(a),sin(a),.023))
        mesh.rod(p,p+.017*t,.0047,'fibre',6)
        mesh.rod(p+.016*t,p+t*rr.uniform(.022,.039),.0048,'linen',6,.0041)
    # Paper wrappers crease into the contact plane, with one corner still dry.
    for x,y,a,w in ((4.48,.227,-.73,.129),(3.817,.941,-.42,.164),(3.284,.345,.41,.074)):
        v=[]
        for i in range(8):
            for j in range(6):
                u=(i/7-.5)*w;t=(j/5-.5)*w*.619
                z=.0026+.004*abs(sin(i*1.78+j))+.031*(j/5)**4*(1-i/7)**3
                v.append((x+cos(a)*u-sin(a)*t,y+sin(a)*u+cos(a)*t,z))
        q=Parts()
        for k in range(42):
            if k%6<5:q.add([v[k],v[k+6],v[k+7],v[k+1]],[(0,1,2,3)],'wood4' if k%6==3 else 'linen')
        ob=q.done('crumpled wrapper',parent=anchor)
        ob.modifiers.new(P+'soaked paper','SOLIDIFY').thickness=.0015
    # Split flags. Dark wet fractures, with a few loose flakes at the hollow.
    for j,(x,y,yaw) in enumerate(((3.004,.109,.17),(3.59,.309,-2.66),(3.332,.643,-.221),
                           (3.584,.972,.487),(3.891,.354,1.691),(3.494,1.273,.69))):
        v=[]
        for k in range(13):
            t=k/12
            d=.013*sin(t*14)+rr.uniform(-.013,.013)
            rad=.227*t
            px=x+rad*cos(yaw)-d*sin(yaw)
            py=y+rad*sin(yaw)+d*cos(yaw)
            v.append((px,py,.00083))
        wire('water in splits',anchor,v,.00225,'joint')
        wire('open edge',anchor,[(x1-.004,y1-.004,z-.0004) for x1,y1,z in v[:7]],.0021,'grit')
    mesh.done('shards and matches',.00075,anchor)
    # A southbound train of wet leaves. Brown fragments and a torn flower
    # wiggle as the film of water finds the sunken stones.
    rng.seed(SEED+604)
    for i,(x,y,length) in enumerate(((3.38,2.21,.145),(3.527,1.875,.091),(3.436,1.553,.117),
                                (3.74,.429,.095),(3.067,.864,.106),(3.89,1.403,.096))):
        q=Parts()
        blade(q,V(O),rr.uniform(-2.5,-.46),length,.196*length,.133,.13,.173,('gilt','leaf6','leaf4','leaf2','fibre','reed')[i])
        q.rod((0,0,0),(-.018,.029,.014),.0026,'trunk',5)
        ob=q.done('floating petal')
        for f in range(-10,141,10):
            t=(f+10)/150
            ob.location=(x+.026*sin(i+8*t),y-(.52 if i<3 else .236)*t+.019*sin(t*12+i),.0037)
            ob.rotation_euler.z=.42*cos(9*t+i)+.156*sin(t*19)
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',index=2,frame=f)

def shade_runoff():
    rr=random.Random(SEED+58)
    for j in range(5):
        q=Parts()
        a=(-2.73,-2.63,-2.27,-1.64,-.34)[j]
        pt=V(B.LANE_BULB)+V((.158*cos(a),.158*sin(a),-.0115))
        drop(q,V(O),.00342,aspect=1.28)
        ob=q.done('rim drip',pt=pt)
        start=(14,19,37,44,71)[j]
        period=rr.randrange(46,98)
        # Small drops gather under the lip, then detach and accelerate.
        for t in (-14,-4,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,period-18,period-14):
            dt=min(17,max(0,t))/24
            ob.location=pt+V((.18*dt,.04*dt,-4.905*dt**2))
            gain=.002 if t<=-14 or t>=17 else .713 if t<0 else 1
            ob.scale=(gain,gain,gain*(1.5+min(1.47,dt*5)))
            ob.keyframe_insert('location',frame=start+t)
            ob.keyframe_insert('scale',frame=start+t)
        for fc in ob.animation_data.action.fcurves:
            fc.modifiers.new('CYCLES')
            for k in fc.keyframe_points:k.interpolation='LINEAR'

def drying_lines():
    """Pulley lines drawn back over the alley above the drop wires.
    The socks left on the line are bunched up near the east balcony."""
    root=empty('drying lines')
    rr=random.Random(SEED+685)
    q=Parts()
    for j in range(2):
        p1,p2=map(V,B.WIRE_ANCHORS[j])
        lift=(1.65,1.32)[j]
        cross=[]
        for s,p in ((1,p1),(-1,p2)):
            a=p+V((s*.057,.007,.147))
            b=p+V((s*.064,.016,lift))
            q.rod(a,b,.022,'rust',8,.017)
            for t in (.05,.73,.94):
                pt=a.lerp(b,t)
                q.rod(pt-V((s*.056,0,0)),pt+V((s*.024,0,0)),.024,'zinc',8)
            pulley=b+V((s*.132,-.091,.022))
            q.rod(b,pulley,.015,'iron')
            q.rod(b-V((0,0,.293)),pulley,.008,'rust',6)
            q.rod(pulley-V((0,.013,0)),pulley+V((0,.015,0)),.066,'wood3',16)
            q.rod(pulley-V((0,.031,0)),pulley+V((0,.031,0)),.018,'zinc',7)
            cross.append(pulley)
        def cord(t,top=False):
            sag=(.083 if top else (.229 if not j else .182))*4*t*(1-t)
            return cross[0].lerp(cross[1],t)+V((0,.057*sin(pi*t),(.064 if top else -.063)-sag))
        for top in (False,True):
            wire('pulley line',root,[cord(i/39,top) for i in range(40)],.005 if top else .007,'sisal' if not j else 'cable',res=1)
        for k,t in enumerate((.15,.402,.486,.519,.587,.745,.807,.835,.902) if not j else (.52,.67,.709,.81,.878,.92)):
            pin=empty('pin',cord(t),(rr.uniform(-.19,.15),rr.uniform(-.32,.18),rr.uniform(-.673,.363)),root)
            p=Parts()
            for s in (-1,1):
                p.box((0,s*.009,.016),(.015,.009,.081),('fibre','reed','wood1','chalk')[k%4],(-s*.06,0,0))
            p.rod((-.01,0,.013),(.01,0,.013),.009,'iron',6)
            p.done('pin jaws',.001,pin)
            if j or k not in (4,5): continue
            sock=Parts()
            # Elliptic cuff, a worn heel and a sagging, rounded toe.
            n=12
            rows=[(0,.05,.021,.005),(0,.052,.02,-.012),(0,.049,.017,-.025),(0,.047,.016,-.039),
                (0,.047,.014,-.048),(.004,.047,.012,-.09),(.003,.044,.014,-.145),
                (-.006,.043,.016,-.191),(-.008,.052,.016,-.213),(.019,.078,.014,-.235),
                (.047,.091,.018,-.255),(.074,.082,.018,-.279),(.116,.06,.017,-.3),
                (.144,.035,.011,-.315),(.15,.017,.006,-.322),(.152,.004,.003,-.324)]
            v=[]; faces=[]
            for i,(x,w,d,z) in enumerate(rows):
                for b in range(n):
                    a=tau*b/n
                    v.append(((x+w*cos(a))*(.85 if k==4 else .99),
                        (d+.0037*sin(3*a+i*.89))*sin(a)+.021*sin(i*.51+k)*min(1,i*.34),
                        z+.006*sin(a*2+i*.65)))
                    if i:
                        m='washed' if i in (1,3) or i>12 or i in (9,10) and cos(a)<-.48 else ('linen' if k==4 else 'chalk')
                        faces.append((((i-1)*n+b,i*n+b,i*n+(b+1)%n,(i-1)*n+(b+1)%n),m))
            sock.panels(v,faces)
            ob=sock.done('work sock',parent=root,pt=cord(t))
            ob.modifiers.new(P+'cuff','SOLIDIFY').thickness=.0018
            for f,g in GUST:
                ob.rotation_euler=(.056+.217*g,-.041-.295*g,.67*(k-4)-.421+.28*sin(f*.119+k))
                ob.keyframe_insert('rotation_euler',frame=f-k)
    q.done('reel brackets',.0013,root)

def rebind(parent,r,h,s,off,seed):
    """Wound cloth on the broken bend. Leave a frayed knot on one end."""
    rr=random.Random(seed+228)
    def bend(t):
        return V((s*r*(1.012+.054*sin(t)),r*.38*cos(t)+off,h*(.86+.51*sin(t))))
    start=.75+rr.uniform(-.15,.28)
    end=2.13+rr.uniform(-.18,.14)
    v=[]
    for i in range(79):
        t=start+(end-start)*i/78
        d=(bend(t+.002)-bend(t-.002)).normalized()
        b=d.cross(V((1,0,0))).normalized()
        v.append(bend(t)+(V((1,0,0))*cos(i*.924)+b*sin(i*.924))*(.009+.001*sin(i*1.127)))
    wire('pannier repair',parent,v,.0057,'linen' if seed in (7,28) else 'gilt',res=1)
    for k in (0,1):
        p=v[-1-k*6]
        wire('loose strands',parent,[p,p+V((.01*s,-.009,.004)),p+V((.021*s,-.018,-.014)),
             p+V((s*(.037-.014*k),-.027,-.057+.022*k))],.0037,'sisal' if k else 'reed')
    wire('wire binding',parent,v[8:16]+v[16:19],.0063,'string',res=1)

def worn_splints(basket,weave,n,bands,seed):
    r=random.Random(2875+seed)
    # Short exposed strips of new bamboo, repaired from underneath.
    p=Parts()
    for i in range(8):
        k=r.randint(n//4,n-2)
        start=r.randint(1,6)
        end=r.randint(max(7,start+1),bands-1)
        verts=[]
        for j in range(start,end+1):
            a=k+.17*sin(j*.91)
            shift=.004+.0035*(-1)**j
            if i%3==2 and j==end:shift+=.029
            for s in (-.16,.16):
                verts.append(weave(a+s,j+.55,shift))
        p.add(verts,[(x,x+1,x+3,x+2) for x in range(0,len(verts)-2,2)],r.choice(('chalk','reed','gilt','wood3')),True)
    for k in range(4):
        b=n*.48+k*3.5
        v=[weave(b+i*.35,bands-.62,.006+.003*sin(i*2)) for i in range(9)]
        wire('fresh binding',basket,v,.0047,'chalk' if k%2 else 'gilt')
    p.done('new splints',parent=basket)

# ENTRY POINT
def build():
    global col
    with B.package('LANE') as col:
        M.clear()
        paint()
        leaf_shaders()
        salvage()
        paving()
        lamp()
        wires()
        distance()
        greenery()
        cargo(cart())
        jars()
        brooms()
        debris()
        pole_details()
        umbrella()
        lamp_finish()
        wire_repairs()
        drain_plants()
        wash_hook()
        post_cap()
        windfall()
        shade_runoff()
        drying_lines()
