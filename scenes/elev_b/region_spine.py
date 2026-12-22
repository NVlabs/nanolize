"""SPINE | EAST BEAM AND EXTERNAL THERMAL LOOPS
World coordinates for the girder. Local x is down a radiator, z across its face.
Small static fittings are batched by assembly so the rig stays light.
"""
import math
import random
import bpy
from mathutils import Vector, Matrix
import base
import shared

PREFIX = 'SPINE_'
SEED = 203042
BAYS = 16
LEAVES = 8
STRIPS = (-1, 0, 1)
ROLL_DEG = ((-2.35, -3.92, -6.08), (5.15, 2.95, 4.25))
TRIM_STRIP = (0,-1)
TRIM_KEYS = ((-12,-5.35),(44,-2.51),(96,-.65))
REPLACED = {(0, 0, 4), (1, 1, 2)}
SCORCHED = (0, -1, 7)
DISHED = (0, 1, 6)
OFF_ANGLE = {(0,1,5): .102, (0,-1,3): -.116, (1,1,6): -.108}
FRAME_FEET = (-8.5, -5.6, 5.6, 8.5)
TRAYS = (-18.1, -10.72, -6.73, 9.98, 18.64)
ROUTES = ((-25.37,-18.76),(-17.44,-11.38),(-10.06,-7.39),(4.65,9.32),(10.64,17.98),(19.30,25.37))
OPEN_RUN = 2
WRAP_REPAIRS = (1, 3)
HANDHOLDS = (-11.46,-10.15,-6.72,9.90)
# side, top, start and end Y, outer finish. The centre stays open.
JACKETS = ((0,1,-14.13,-13.22,'wrap'), (0,1,-10.726,-9.842,'mli'),
           (0,1,-6.92,-6.39,'foils'), (0,1,1.11,2.063,'wrap'),
           (0,1,6.182,6.847,'foils'), (0,0,-6.93,-5.82,'wrap'),
           (0,0,8.788,9.517,'mli'), (1,0,-25.839,-25.04,'wrap'),
           (0,0,28.44,29.81,'foils'), (1,0,-18.83,-17.43,'foils'))
BONDS = (3,4,5,7,9,11,14)
LUGS = ((-13.23,-1),(-5.07,1),(6.84,1),(11.19,1))
CODES = (-24,-16,-12,-4,4,8,12,24)
FADED = (-16,-4,12)
X, Z = base.SPINE_X, base.SPINE_Z
W, L, H = base.SPINE_SIZE
WEST, EAST, BOT, TOP = X-W/2, X+W/2, Z-H/2, Z+H/2
XS = (WEST+.174,EAST-.174)
ZS = (BOT+.177,TOP-.177)
V = Vector
I = Matrix.Identity(3)
AX, AY, AZ = (V(a) for a in I)
TAU = math.tau

def finishes():
    m = {k:shared.material(k,PREFIX) for k in ('graphite','ink','ivory','alloy','yellow','rubber')}
    for k,col,metal,gloss in (
        ('guard','#3C464E',.065,.67),('brushed','#92A0AC',.66,.46),('steel','#A1ACB2',.57,.39),('weld','#5B666D',.74,.43),
        ('frost','#BBBFBD',.4,.43),('socket','#66717B',.55,.41),('dull','#9A988C',.66,.42),
        ('chalk','#F0F0E9',.025,.48),('ceramic','#D6D7D4',.06,.54),
        ('porcelain','#AFBCC1',.09,.58),('old','#B5B1A4',.12,.59),('baked','#928473',.11,.65),
        ('aged silver','#938B7C',.46,.49),('bonded edge','#7D858B',.35,.57),
        ('foils','#B8A383',.52,.37),('mli','#D6D2C6',.31,.44),('wrap','#716B60',.41,.45),
        ('ochre','#D39836',.24,.43),('bleached','#A2A698',.22,.51)):
        m[k] = shared._surface(PREFIX+k,col,metal,gloss)
    for k in ('alloy','steel','weld','graphite','socket','dull','frost'):
        # The hard polished low lips and the pale welded stock weather differently.
        if k in ('frost','steel'):
            shared._finish(m[k],(3.2,.48,2.4),.31,'#6E766E',.667)
        else:
            shared._finish(m[k],(2.1,.54,2.4),.27)
    for k in ('ceramic','old','baked','chalk','porcelain'):
        shared._finish(m[k],(.48,.9,.34),.065 if k=='chalk' else .21)
    shared._finish(m['aged silver'],(1.8,3.6,2.1),.39)
    shared._finish(m['bonded edge'],(2.1,1.,3.2),.31)
    shared._finish(m['bleached'],(.8,4.4,2.7),.43,'#504F4A',.557)
    shared._finish(m['ochre'],(1.3,1,1.7),.20,'#817966',.655)
    shared._finish(m['foils'],(1,3,1),.29)
    shared._finish(m['mli'],(3.4,4.8,3.4),.28)
    shared._finish(m['guard'],(4.8,.45,3.4),.33,'#7B786D',.686)
    shared._finish(m['brushed'],(4.1,.35,3.5),.38)
    shared._finish(m['wrap'],(1.7,2.1,1.8),.29)
    return m


def axes(x,y,z):
    return Matrix((x,y,z)).transposed()


class Parts:
    """All vertices in metres. At most one mesh per kit or subassembly."""
    def __init__(self,kit,name,centre=(0,0,0),orient=I):
        self.kit,self.name = kit,PREFIX+name
        self.c,self.R = V(centre),orient
        self.v,self.f,self.index,self.smooth = [],[],[],[]
        self.slots = {}

    def face(self,indices,m,s=False):
        self.f.append(tuple(indices))
        self.index.append(self.slots.setdefault(m,len(self.slots)))
        self.smooth.append(s)

    def rings(self,m,rings,n,s=False):
        b=len(self.v)
        self.face(reversed(range(b,b+n)),m)
        for k,row in enumerate(rings):
            self.v.extend(row)
            if k:
                a=b+(k-1)*n
                for i in range(n):
                    j=(i+1)%n
                    self.face((a+i,a+j,a+j+n,a+i+n),m,s)
        a=len(self.v)-n
        self.face(range(a,a+n),m)

    def box(self,m,c,size,bevel=0,rot=I):
        c=V(c)
        if not bevel:
            b=len(self.v)
            self.v.extend(c+rot@V((x*size[0]*.5,y*size[1]*.5,z*size[2]*.5)) for x,y,z in shared._SIGNS)
            for f in shared._BOX_FACES:
                self.face((i+b for i in f),m)
            return
        # Eight bevel facets along the long axis. Ends are socketed or lapped.
        k=size.index(max(size))
        a,b,d=(size[i%3]/2 for i in (k+1,k+2,k))
        t=min(bevel,.9*a,.9*b)
        rim=((-a+t,-b),(a-t,-b),(a,-b+t),(a,b-t),(a-t,b),(-a+t,b),(-a,b-t),(-a,-b+t))
        r=rot@axes(I[(k+1)%3],I[(k+2)%3],I[k])
        self.rings(m,([c+r@V((x,y,z)) for x,y in rim] for z in (-d,d)),8)

    def beam(self,m,a,b,w,d=None,bevel=.012):
        a,b=V(a),V(b)
        delta=b-a
        z=delta.normalized()
        x=(AZ if abs(z.z)<.99 else AX).cross(z).normalized()
        self.box(m,(a+b)*.5,(w,d or w,delta.length),bevel,axes(x,z.cross(x),z))

    def rod(self,m,a,b,r,n=10,s=True):
        a,b=V(a),V(b)
        z=(b-a).normalized()
        x=z.orthogonal().normalized()*r
        y=z.cross(x)
        rim=[math.cos(TAU*i/n)*x+math.sin(TAU*i/n)*y for i in range(n)]
        self.rings(m,([p+h for h in rim] for p in (a,b)),n,s and n>6)

    def hose(self,m,pts,r,n=7):
        pts=[V(p) for p in pts]
        rings=[]
        for i,p in enumerate(pts):
            z=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            if i==0: x=z.orthogonal().normalized()
            y=z.cross(x).normalized()
            x=y.cross(z).normalized()
            rings.append([p+r*(math.cos(TAU*j/n)*x+math.sin(TAU*j/n)*y) for j in range(n)])
        self.rings(m,rings,n,True)

    def done(self):
        col,materials=self.kit
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for key in self.slots: me.materials.append(materials[key])
        me.polygons.foreach_set('material_index',self.index)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        o=bpy.data.objects.new(self.name,me)
        col.objects.link(o)
        o.location,o.rotation_euler=self.c,self.R.to_euler()
        return o


def fastener(p,c,n,r=.026,bright='alloy',washer=True):
    c,n=V(c),V(n)
    if washer:
        p.rod('socket',c-.003*n,c+.006*n,r*1.4,10)
    p.rod(bright,c-.002*n,c+.48*r*n,r,6)


def node_y(i):
    return (i-BAYS/2)*(L-.42)/BAYS


def cover_run(p,x,z,i,sign,side):
    """Rolled, replaceable cap strips on the outward surfaces of each chord."""
    a,b=node_y(i)+.205,node_y(i+1)-.205
    rng=random.Random(SEED+side*71+i+sign*19)
    # One heat treated strap in every few sections, not a continuous highlight.
    f='dull' if rng.random()<.22 else 'frost' if i in (4,5,10,11,12) else 'steel'
    if side and sign<0 and i%5!=0: f='brushed'
    xoff=.105 if not side else -.105
    y=(a+b)/2
    p.box(f,(x,y,z+sign*.118),(.253,b-a,.038),.009)
    p.box('weld',(x+xoff,y,z+sign*.138),(.026,b-a-.017,.012),.0035)
    if not side:
        # The lips alongside the hook see a low-gloss insulating finish.
        if i==7:
            p.box('guard',(x-.119,y,z),(.033,b-a-.011,.222),.008)
            p.box('wrap',(x-.136,y,z+.035),(.007,b-a-.018,.014))
        else:
            p.box('dull' if i%5 else 'steel',(x-.108,y,z),(.018,b-a-.011,.129),.005)
            p.box('socket',(x-.12,y,z+.035),(.007,b-a-.018,.014))
    for d in (-1,1):
        at=y+d*((b-a)*.5-.137)
        if not side or abs(y)<10:
            for w in [-.062,.058]:
                fastener(p,(x+w,at,z+sign*.137),AZ*sign,.019,'alloy',False)
    # The crown and the scars are protected from the next slip joint.
    if i in (3,5,6,9,10,12) and not side:
        q=y+rng.uniform(-1.04,1.1)
        p.box('alloy',(x,q,z+sign*.138),(.22,.119,.011),.004)
        p.box('graphite',(x-.121,q,z),(.024,.112,.209),.006)
        fastener(p,(x-.133,q,z),-AX,.027)
        for j in range(3):
            u=q+.12+j*.061
            p.box('dull' if sign<0 else 'steel',(x-.119,u,z-.008),(.006,.032,.095))


def joint(p,x,y,z,i,up,side):
    """Saddles clamp both faces of a splice. Pins go through the cheeks."""
    n=1 if up else -1
    p.box('socket',(x,y,z),(.305,.374 if i in (0,BAYS) else .414,.302),.031)
    for q in (-.166,.166):
        p.box('dull' if i%3 else 'steel',(x,y+q,z),(.319,.044,.317),.008)
    if i in (0,BAYS):return
    p.box('steel',(x,y,z+n*.153),(.204,.271,.022),.007)
    if (not side and 2<=i<=13) or i in (4,8,12):
        # Short inspection cover, hex drive and offset pair of retainers
        p.rod('graphite',(x,y,z+n*.159),(x,y,z+n*.169),.066,12)
        p.rod('weld' if i%4 else 'dull',(x,y,z+n*.166),(x,y,z+n*.175),.048,6)
        for d in [-1,1]:
            fastener(p,(x+.056*d,y+.095*d,z+n*.164),n*AZ,.020,'alloy',False)
    if not side:
        p.box('weld',(x-.152,y,z),(.012,.283,.215),.005)
        for d in (-1,1):
            fastener(p,(x-.158,y+.094*d,z),-AX,.027,'dull')


def chords(kit):
    for side,x in enumerate(XS):
        for up,z in enumerate(ZS):
            p=Parts(kit,'Longeron %d%d'%(side,up))
            p.box('steel',(x,0,z),(.214,L-.062,.216),.026)
            n=1 if up else -1
            p.box('socket' if not side else 'weld',(x,0,z-n*.105),(.24,L,.039),.011)
            for i in range(BAYS):
                cover_run(p,x,z,i,n,side)
            for i in range(BAYS+1):
                joint(p,x,node_y(i),z,i,up,side)
            for d in (-1,1):
                # Recessed end plug behind the perimeter of the splice.
                q=V((x,d*(L/2-.009),z))
                p.rod('graphite',q-d*.046*AY,q+.0005*d*AY,.103,12)
                p.rod('steel',q-d*.011*AY,q+d*.005*AY,.065,10)
                p.rod('socket',q+d*.003*AY,q+d*.007*AY,.049,6)
            p.done()


def pierced(p,m,c,u,v,outline,hole,radius,t):
    """Cut a circular lightening hole through a rounded polygonal gusset.
    The inner loop follows the outer loop in polar order."""
    c,u,v=V(c),V(u),V(v)
    n=u.cross(v)
    a,b=hole
    count=len(outline)
    first=len(p.v)
    for h in (-t*.5,t*.5):
        for x,y in outline:
            p.v.append(c+x*u+y*v+h*n)
            angle=math.atan2(y-b,x-a)
            p.v.append(c+(a+radius*math.cos(angle))*u+(b+radius*math.sin(angle))*v+h*n)
    for i in range(count):
        j=(i+1)%count
        lo,hi=first+i*2,first+j*2
        a,b=lo+count*2,hi+count*2
        p.face((a,b,b+1,a+1),m)
        p.face((lo,lo+1,hi+1,hi),m)
        p.face((lo,hi,b,a),m)
        p.face((lo+1,a+1,b+1,hi+1),'weld',True)


def gusset(p,origin,u,v,size,repair=False):
    # The toe lies over the web. One pair has wider triangular doublers.
    outline=[(-.066,.023),(-.009,-.04),(.205,-.04),(.41,-.04),
             (.66,-.04),(.726,.03),(.726,.11),(.612,.192),
             (.451,.313),(.313,.413),(.121,.54),(.01,.54),(-.066,.47),(-.066,.27)]
    outline=[(a*size,b*size) for a,b in outline]
    pierced(p,'frost' if repair else 'steel',origin,u,v,outline,(.228*size,.175*size),.129*size,.034)
    n=u.cross(v)
    for a,b in ((.048,.34),(.43,.04),(.585,.04)):
        fastener(p,origin+size*(u*a+v*b)+n*.016,n,.022 if not repair else .026,'weld',False)


def strut(p,a,b,w,finish,style):
    """Extrusion with swaged ends. Plan ties are lighter than the load webs."""
    a,b=V(a),V(b)
    dir=(b-a).normalized()
    p.beam(finish,a,b,w,w*.95,.015)
    for e,t in ((a,dir),(b,-dir)):
        q=.46 if style=='main' else .34
        p.beam('socket',e+.078*t,e+q*t,w*1.23,w*1.15,.016)
        p.beam('alloy' if style=='main' else 'steel',e+(q-.057)*t,e+(q+.006)*t,w*1.30,w*1.21,.022)
        if style=='main':
            p.beam('weld',e+(q+.044)*t,e+(q+.076)*t,w*1.065,w*1.035,.012)
            fastener(p,e+.275*t-.59*w*AX,-AX,.039,'alloy',False)


def bays(kit):
    for i in range(BAYS):
        p=Parts(kit,'Bay %02d'%(i+1))
        a,b=node_y(i),node_y(i+1)
        loaded=abs((a+b)*.5)<8.
        w=.145 if loaded else (.096 if abs(a+b)>47 else .121)
        for side,x in enumerate(XS):
            l,h=ZS if (i+side)%2 else ZS[::-1]
            # On the east two webs terminate at the thermal pedestal.
            if side and i in (1,BAYS-2):
                y=base.RAD_ROOTS[int(i>1)][1]
                for d,h0 in ((a,l),(b,h)):
                    strut(p,(x,d,h0),(x,y+math.copysign(.59,d-y),Z),w,'steel','tie')
            else:
                strut(p,(x,a,l),(x,b,h),w,NEW_METAL.get((i,side),'steel' if side else 'frost'),'back' if side else 'main')
            if loaded:
                t=x+(.125 if not side else -.125)
                strut(p,(t,a,h),(t,b,l),.089,'weld','tie')
            if not side:
                for y,z,d in ((a,l,1),(b,h,-1)):
                    if not (1<i<14) and d<0: continue
                    v=AZ if z<Z else -AZ
                    repair=(i==5 and d==1) or (i==9 and d==-1)
                    gusset(p,V((x-.117,y,z)),d*AY,v,1.21 if repair else .94 if loaded else .7,repair)
        for up,z in enumerate(ZS):
            l,h=XS if (i+up)%2 else XS[::-1]
            strut(p,(l,a,z),(h,b,z),w*.735,'steel' if up else 'weld','plan')
            if abs(a+b)<31:
                for x,y,d in ((l,a,1),(h,b,-1)):
                    gusset(p,V((x,y,z+(.095 if up else -.095))),d*AY,AX if x<X else -AX,.83)
        for y in ([a,b] if i==BAYS-1 else [a]):
            for z in ZS:
                p.box('socket',(X,y,z),(XS[1]-XS[0],w,w),.013)
            for x in XS:
                p.box('steel' if x<X else 'socket',(x,y,Z),(w,w,ZS[1]-ZS[0]),.012)
        p.done()


def frame_feet(kit):
    """Transfer the four frame loads through paired knees to the lower nodes."""
    for j,y in enumerate(FRAME_FEET):
        p=Parts(kit,'Capture bearing %d'%(j+1))
        post_y=node_y(round(y*BAYS/L)+BAYS//2)
        # Split web and dark laminated shim below the milled contact face
        p.box('weld',(X,y,TOP-.211),(W-.18,.421,.24),.041)
        for sign in (-1,1):
            p.box('steel',(X,y+sign*.223,TOP-.22),(W-.19,.065,.241),.011)
            p.box('socket',(X,y+sign*.241,TOP-.106),(W-.09,.119,.074),.016)
        p.box('graphite',(X,y,TOP-.089),(W-.15,.557,.065),.01)
        p.box('steel',(X,y,TOP-.042),(W-.03,.737,.058),.012)
        p.box('dull',(X-.194,y,TOP-.0095),(1.01,.728,.021),.005)
        for side,x in enumerate(XS):
            s=1 if not side else -1
            u=x+s*.201
            a,b=V((u,y,TOP-.219)),V((u,post_y,ZS[0]))
            p.beam('steel',a,b,.148,.161)
            p.box('socket',b,(.323,.313,.229),.018)
            p.box('socket',a,(.263,.34,.38),.032)
            for q in (a,b):
                p.rod('weld',q-.146*AX,q+.146*AX,.107,12)
                fastener(p,q-s*.146*AX,-s*AX,.061)
            for d in (-1,1):
                fastener(p,(u,y+d*.28,TOP-.0175),AZ,.035,'dull')
                # Buttress on the underside of the wing of the plate
                p.beam('weld',(x,y+.292*d,TOP-.086),(u,y+.225*d,TOP-.385),.078)
        # Keyed seat, bolt heads and insulating strips visible from below
        p.box('socket',(X-.12,y,TOP-.345),(.698,.391,.09),.019)
        for a in (-.247,.247):
            for d in (-.121,.121):
                fastener(p,(X-.12+a,y+d,TOP-.386),-AZ,.042,'steel')
        p.done()


def siding_flange(kit):
    p=Parts(kit,'East fork soleplate')
    a=base.FRAME_SIZE[1]/2
    b=26.
    x=base.TRACK_X[1]
    # Shoulders sit along the western top chord and lap the rail by 1 mm.
    p.box('steel',(x+.228,(a+b)*.5,TOP-.054),(.336,b-a,.11),.011)
    p.box('dull',(x+.046,(a+b)*.5,TOP-.012),(.092,b-a,.025),.004)
    for y in (10.2,base.PARK[1]-3.82,base.PARK[1],base.PARK[1]+3.82,25.52):
        p.box('weld',(x+.43,y,TOP-.15),(.85,.52,.20),.025)
        p.box('steel',(x+.449,y,TOP-.029),(.888,.647,.051),.009)
        for d in (-1,1):
            p.box('socket',(x+.38,y+.221*d,TOP-.244),(.621,.085,.15),.018)
            fastener(p,(x+.678,y+d*.212,TOP-.073),-AZ,.039,'alloy')
        p.beam('weld',(x+.719,y,TOP-.207),(XS[0],y,TOP-.621),.087,.116)
        p.box('socket',(XS[0],y,TOP-.446),(.202,.189,.611),.022)
    p.done()


def solar_pads(kit):
    for j,(x,y,z) in enumerate(base.SOLAR_LANDS):
        p=Parts(kit,'Solar foundation %d'%(j+1))
        p.box('steel',(x,y,z+.21),(W-.18,.57,.231),.026)
        for s in (-1,1):
            p.box('socket',(x,y+.313*s,z+.215),(W-.14,.117,.241),.018)
            p.beam('weld',(x+.481*s,y,z+.114),(x+.898*s,y,z+.373),.222,.144)
            for d in (-1,1):
                fastener(p,(x+.76*s,y+d*.209,z+.097),-AZ,.048,'dull')
        p.rod('weld',(x,y,z+.041),(x,y,z+.222),.672,16,False)
        p.rod('graphite',(x,y,z+.03),(x,y,z+.059),.627,18)
        p.rod('steel',(x,y,z-.001),(x,y,z+.037),.574,24)
        for i in range(12):
            a=(i+.5)*TAU/12
            fastener(p,(x+.61*math.sin(a),y+.61*math.cos(a),z+.033),-AZ,.028,'dull',False)
        p.done()


def barrel_pads(kit):
    for j,(x,y,z) in enumerate(base.HAB_MOUNTS):
        p=Parts(kit,'Pressure vessel yoke %d'%(j+1))
        for s in (-1,1):
            p.box('steel',(x+.19,y+.374*s,z),(.203,.144,H-.23),.027)
            p.box('weld',(x+.19,y+.374*s,z),(.27,.191,1.207),.028)
            for d in (-1,1):
                p.beam('weld',(x+.165,y+.371*s,z+d*.369),(x+.165,y+s*.997,z+d*.987),.107,.096)
                fastener(p,(x+.058,y+.374*s,z+d*.547),-AX,.039)
        p.box('socket',(x+.131,y,z),(.17,1.173,.827),.045)
        p.box('steel',(x+.047,y,z),(.096,1.264,.97),.034)
        for d in (-1,1):
            p.box('dull',(x+.21,y,z+.431*d),(.345,1.274,.061),.016)
        p.done()


def cartridge(p,c,w,depth,skin,rng,dual):
    # A plug-in drawer with a captive lid. In local axes the service door
    # looks up the line, towards the approach flood.
    c=V(c)
    a,b,h=w,depth,.432 if dual else .387
    p.box('weld',c,(a,b,h),.024)
    p.box('ink',c+AZ*(h*.5-.003),(a+.007,b+.009,.032),.006)
    p.box(skin,c+AZ*(h*.5+.024),(a+.018,b+.017,.036),.012)
    p.box('socket',c+AZ*(h*.5+.042),(a-.075,b-.079,.012),.004)
    p.box(skin,c+AZ*(h*.5+.051),(a-.103,b-.103,.018),.007)
    top=c+AZ*(h*.5+.059)
    for sx in (-1,1):
        for sy in (-1,1):
            q=top+AX*sx*(a*.5-.052)+AY*sy*(b*.5-.047)
            fastener(p,q-.02*AZ,AZ,.019,'alloy',False)
    if dual:
        p.box('weld',top-AX*.117,(.206,b*.5,.016),.004)
        p.box('bleached',top-AX*.117,(.172,b*.42,.018))
        for i in range(3):
            p.box('socket',top+AX*(.124+i*.048),(.024,b*.392,.028),.007)
    else:
        for s in (-1,1):
            pos=top+s*AY*(.31*b)
            p.rod('socket',pos-.01*AZ,pos+.017*AZ,.064,10)
            p.rod('steel',pos+.014*AZ,pos+.031*AZ,.04,6)
        if rng.random()>.4: p.box('weld',top,(.027,b*.4,.013),.003)
    # Folded cover lips and cleats on the side visible through the web
    for sy in (-1,1):
        p.box('socket',c+AY*sy*(b/2-.039),(.034+a,.052,h+.006),.01)


def tray(kit,i,y):
    p=Parts(kit,'Service raft %02d'%(i+1))
    rng=random.Random(SEED+i*14)
    x=XS[0]+.571
    z=ZS[0]
    for d in (-1,1):
        p.box('weld',(X,y+.532*d,z+.059),(W-.25,.132,.137),.012)
    p.box('socket',(x,y,z+.136),(1.186,1.251,.088),.022)
    p.box('steel',(x,y,z-.005),(.948,1.06,.106),.014)
    p.box('graphite',(x,y,z-.066),(.881,.938,.034),.009)
    p.box('dull' if i%3 else 'steel',(x,y,z-.094),(.803,.872,.04),.013)
    baseplate(p,(x,y,z-.114),i)
    for d in (-1,1):
        p.box('socket',(x,y+d*.39,z-.113),(.791,.049,.053),.011)
        for s in (-1,1):
            fastener(p,(x+.292*s,y+d*.39,z-.139),-AZ,.028,'alloy',False)
        p.box('weld',(x+d*.512,y,z+.207),(.061,1.236,.132),.009)
    if i in (0,1,3):
        for j in (-1,1):
            cartridge(p,(x,y+.258*j,z+.384),.78-.035*i,.455,
                      ('steel','foils','dull','frost','steel')[(i+j)%5],rng,True)
    else:
        for j in (-1,0,1):
            cartridge(p,(x+j*.302,y+.065*j,z+.351),.269,.93-abs(j)*.129,
                      rng.choice(('steel','dull','frost')),rng,False)
    # Real connector nose on each end of the raft
    for d in (-1,1):
        p.box('socket',(x-.021,y+d*.531,z+.386),(.529,.152,.332),.017)
        for k in (-1,0,1):
            at=V((x-.074+k*.123,y+.596*d,z+.391))
            p.rod('alloy',at,at+AY*.068*d,.061,6)
            p.rod('ink',at+AY*.052*d,at+AY*.104*d,.049,10)
    p.done()


def baseplate(p,c,i):
    """An access port on the irradiated side, with keeper and torque witness."""
    c=V(c)
    s=-1 if i%2 else 1
    if i in (2,0):
        q=c+V((.032,-.107,0))
        p.rod('weld',q+.006*AZ,q-.023*AZ,.196,20)
        p.rod('graphite',q-.021*AZ,q-.029*AZ,.144,18)
        p.rod('steel',q-.026*AZ,q-.045*AZ,.12,8,False)
        p.rod('socket',q-.044*AZ,q-.055*AZ,.055,6)
        for a in (.27,1.844,3.41,4.982):
            fastener(p,q+V((.167*math.cos(a),.167*math.sin(a),-.023)),-AZ,.021,'alloy',False)
        p.box('ochre',q+V((.103,0,-.047)),(.083,.029,.006))
    else:
        q=c+V((-.046,-.068*s,0))
        p.box('weld',q,(.459,.368,.038),.017)
        p.box('graphite',q-.017*AZ,(.38,.316,.018),.008)
        p.box('dull' if i==3 else 'steel',q-.027*AZ,(.34,.291,.021),.009)
        p.box('socket',q-.039*AZ,(.171,.061,.022),.006)
        for a in (-1,1):
            for b in (-1,1):
                fastener(p,q+V((a*.197,.129*b,-.019)),-AZ,.024,'steel',False)
    p.box('socket',c+V((.10,.226*s,-.004)),(.442,.117,.016),.005)
    p.box('bleached',c+V((.191,.226*s,-.012)),(.186,.079,.004))
    p.box('dull',c+V((-.04,.226*s,-.012)),(.046,.074,.005))


def cap_band(p,x,y,z,colour,style):
    # Strip ends crimp against the dark phenolic isolator, never cross a land.
    p.box('graphite',(x,y,z),(.295,.118,.302),.024)
    p.box(colour,(x,y,z),(.307,.072,.315),.026)
    p.box('weld',(x-.133,y,z),(.037,.136,.146),.012)
    fastener(p,(x-.15,y,z),-AX,.029,'alloy',False)
    if style:
        p.box('weld',(x,y,z-.154),(.166,.194,.026),.009)
        for d in (-.054,.054):
            fastener(p,(x,y+d,z-.165),-AZ,.018,'steel',False)


def clamping_strips(kit):
    """Tie the cross saddles around the outer cap. Only the loaded hardpoints
    carry doubles. Leave long stretches near both ends without straps.
    """
    p=Parts(kit,'Supplementary strap sets')
    x,z=XS[1],ZS[0]
    for i,y in enumerate(TRAYS):
        for d in (-1,1):
            u=y+d*.522
            cap_band(p,x,u,z,'socket' if i%2 else 'dull',i in (1,2,3))
            p.box('weld',(x-.152,u,z+.048),(.143,.19,.133),.021)
    for y in (-28.7,-21.6,-14.5,-5.6,5.6,22.82):
        u=y+.294
        cap_band(p,x,u,z,'socket',False)
        cap_band(p,x,u+.391,z,'weld',False)
        p.box('socket',(x,u+.195,z-.144),(.186,.38,.028),.009)
        p.box('steel',(x,u+.195,z-.157),(.063,.247,.014),.005)
    p.done()


def collar_joint(p,x,y,z,wide,alloy):
    # Extra load sleeves on selected joints of the capture cross rails.
    p.box('socket',(x,y,z),(.274,wide,.291),.027)
    p.box(alloy,(x-.007,y,z+.145),(.244,wide-.05,.027),.01)
    for a in (-.079,.079):
        for b in (-1,1):
            q=V((x+a,y+b*(wide/2-.074),z+.157))
            fastener(p,q,AZ,.024,'weld')
            p.rod('dull',q+.01*AZ,q+.015*AZ,.012,6)
    at=V((x,y,z+.157))
    if wide>.38:
        p.box('graphite',at,(.118,wide-.186,.012),.005)
        p.box('steel',at+.007*AZ,(.061,wide-.212,.008),.003)
        p.box('ochre' if y>0 else 'dull',at+.012*AZ+.044*AY,(.055,.036,.004))
    else:
        p.rod('weld',at-.005*AZ,at+.007*AZ,.058,12)
        p.rod('dull',at+.005*AZ,at+.016*AZ,.039,6)
        p.box('graphite',at+.016*AZ,(.046,.012,.003))

    # Bent tab beside the seam line
    p.box('dull',(x-.138,y,z),(.013,.162,.164),.005)
    fastener(p,(x-.144,y,z),-AX,.042,'weld',False)


def bearing_caps(kit):
    p=Parts(kit,'Cross rail splice sleeves')
    x,z=XS[0],ZS[1]
    for y,width in ((-15.55,.294),(-9.39,.376),(-7.39,.431),(-4.895,.419),
                    (2.566,.309),(4.738,.334),(7.29,.421)):
        collar_joint(p,x,y,z,width,'steel' if y<-5 else 'dull')
    p.done()


def wrapped_section(p,centre,length,radius,key,seed):
    """Puckered multi-layer sleeve running along Y. Local ties pinch the foil."""
    rng=random.Random(seed)
    c=V(centre)
    pieces=max(12,int(length*24))
    n=12
    rings=[]
    for i in range(pieces+1):
        f=i/pieces
        gather=1-.09*math.exp(-min(f,1-f)*23.)
        row=[]
        for j in range(n):
            t=TAU*j/n
            q=radius*gather*(1+rng.uniform(-.047,.047)+.03*math.sin(3*t+5*f))
            offset=0 if i in (0,pieces) else rng.uniform(-.008,.008)
            row.append(c+V((q*math.cos(t),length*(f-.5)+offset,-q*math.sin(t))))
        rings.append(row)
    p.rings(key,rings,n,False)
    for sign in (-1,1):
        q=c+AY*sign*(length*.5-.038)
        p.rod('graphite',q-.019*AY,q+.019*AY,radius*1.052,12)
        p.rod('steel',q-.008*AY,q+.008*AY,radius*1.066,12)


def conduit(kit,i,span):
    """A protected three-line run, interrupted at every switch box.
    Neither end dangles. Both free lengths curve out of a connector into a clip.
    """
    p=Parts(kit,'Utility run %02d'%(i+1))
    rng=random.Random(SEED+i*61)
    a,b=span
    x=XS[0]+.351
    z=ZS[0]+.398
    mid=(a+b)*.5
    for k in (-1,0,1):
        # Split the plugs horizontally, re-form into one vertical bundle.
        pts=[]
        for start,direction in ((a,1),(b,-1)):
            q=V((XS[0]+.497+.123*k,start,z-.007))
            v=AY*direction
            route=[q,q+.105*v,q+.214*v+V((.052,.0,.031*k)),
                q+.308*v+V((.039,0,.072*k+.039)),
                V((x+.053,start+.453*direction,z+.082*k+.024)),
                V((x,start+.604*direction,z+.084*k))]
            pts.extend(route if direction==1 else route[::-1])
            p.rod('steel' if k else 'dull',q+.056*v,q+.118*v,.041,8)
            p.rod('ink',q+.136*v,q+.156*v,.035,8)
        pts.insert(6,V((x+rng.uniform(.004,.027),mid,z+.084*k+rng.uniform(-.014,.012))))
        grade=('wrap','frost','dull') if i!=OPEN_RUN else ('guard','dull','mli')
        p.hose(grade[k+1],pts,.029 if k else .036,8)
    # Where no raft is present the run plugs into a distribution block.
    for end,direction in ((a,1),(b,-1)):
        if all(abs(y-end)>.76 for y in TRAYS):
            q=V((XS[0]+.497,end,z-.007))
            p.box('weld',q-.139*direction*AY,(.589,.363,.418),.044)
            p.box('socket',q-.17*direction*AY-.214*AZ,(1.,.293,.168),.017)
            for k in (-1,0,1):
                plug=q+AX*.123*k
                p.rod('dull',plug,plug+.074*direction*AY,.056,6)
    for j,pos in enumerate([a+.58,mid,b-.58]):
        # At the missing lid the underlying U-channel and empty cleats remain.
        p.box('weld',(x,pos,z-.198),(.143,.108,.268),.012)
        p.box('steel',(x,pos,z),(.169,.069,.295),.015)
        p.box('socket',(x-.078,pos,z),(.031,.119,.322),.009)
        fastener(p,(x-.094,pos,z+.088),-AX,.024,'alloy',False)
    p.box('socket',(x+.078,mid,z),(.042,b-a-1.06,.277),.009)
    if i!=OPEN_RUN:
        for lo,hi in ((a+.652,mid-.043),(mid+.043,b-.652)):
            if hi<=lo:continue
            skin=rng.choice(('steel','dull','wrap'))
            p.box(skin,(x-.067,(lo+hi)*.5,z),(.05,hi-lo,.27),.016)
            p.box('weld',(x,(lo+hi)*.5,z+.128),(.148,hi-lo,.018),.005)
    if i in WRAP_REPAIRS:
        # The west-side fix clears the pressure-vessel yoke. The other is
        # short and close to the drive-end turn, under an access position.
        q=V((x,-12.83 if i==1 else 6.48,z))
        length=.637 if i==1 else .481
        wrapped_section(p,q,length,.169,'mli' if i==1 else 'foils',SEED+i)
        p.rod('guard',q-.042*AY,q+.033*AY,.182,12)
        p.rod('dull',q-.023*AY,q+.012*AY,.187,12)
        v=q-.154*AX+.083*AZ
        p.box('weld',v,(.056,.124,.085),.01)
        p.box('frost',v-.026*AX,(.014,.087,.055),.004)
        # The free corner of the patch is folded over the crimp band.
        p.beam('aged silver',v-.023*AY+.022*AZ,q-.108*AX-.148*AY+.143*AZ,.081,.018,.005)
    p.done()


def services(kit):
    for j,y in enumerate(TRAYS): tray(kit,j,y)
    for j,span in enumerate(ROUTES): conduit(kit,j,span)


def stamp(p,code,c,right,up,h,ink):
    """Condensed, stencil-cut maintenance numerals in the batch mesh."""
    # A short transfer made from bevel-ended strokes. All bridges are negative.
    segments=[((.114,.931),(.47,.931)),((.536,.902),(.536,.544)),
              ((.536,.457),(.536,.09)),((.47,.068),(.114,.068)),
              ((.061,.09),(.061,.457)),((.061,.544),(.061,.902)),
              ((.114,.5),(.47,.5))]
    masks=('012345','12','01643','01623','5612','05623','056234','012','0123456','012356')
    c=V(c)
    for j,d in enumerate(code):
        origin=c+h*((j*.777-.777*(len(code)-1)*.5-.30)*right-up*.5)
        for idx in masks[int(d)]:
            (a,b),(x,y)=segments[int(idx)]
            u,v=x-a,y-b
            r=(u*right+v*up).normalized()
            q=(-v*right+u*up).normalized()
            start=origin+h*(a*right+b*up)
            end=origin+h*(x*right+y*up)
            w=.065*h
            k=len(p.v)
            p.v.extend([start-.48*w*r,start-q*w+.36*w*r,end-q*w-.36*w*r,
                        end+.48*w*r,end+q*w-.36*w*r,start+q*w+.36*w*r])
            p.face(range(k,k+6),ink)


def node_plates(kit):
    # L-folded bay markers at the ends of the field-replaceable covers.
    # Fold returns are oriented for someone above the beam.
    for j,d in enumerate(CODES):
        p=Parts(kit,'Node plate %02d'%(j+1))
        x=XS[0]
        y=node_y(BAYS//2+d//4)
        z=ZS[1] if d in (-12,-4,4,12) else ZS[0]
        n=1 if z>Z else -1
        at=y+(.579 if d<0 else -.579)
        tone='bleached' if d in FADED else 'frost'
        back='wrap' if d in FADED else 'graphite'
        p.box('weld',(x-.126,at,z),(.03,.612,.216),.008)
        p.box(back,(x-.145,at,z),(.018,.577,.188),.005)
        p.box(back,(x-.018,at,z+n*.146),(.232,.581,.026),.006)
        p.box('weld',(x-.125,at,z+n*.109),(.03,.573,.086),.008)
        # Stamped plate on its two readable sides with different size marks.
        code='%02d'%(BAYS//2+d//4+1)
        stamp(p,code,(x-.155,at+.058,z),-AY,AZ,.119,tone)
        stamp(p,code,(x-.008,at+.064*n,z+n*.160),-n*AY,AX,.137,tone)
        for slot in range(1+(d<0)):
            p.box('ochre' if d not in FADED else 'dull',(x-.155,at-.126-.053*slot,z),(.004,.025,.107))
            p.box(tone,(x-.018,at-n*(.129+.046*slot),z+n*.159),(.146,.021,.004))
        for side in (-1,1):
            fastener(p,(x-.154,at+.248*side,z),-AX,.014,'alloy',False)
            fastener(p,(x,at+.248*side,z+n*.159),n*AZ,.018,'alloy',False)
        p.done()


def tether_eye(p,centre,finish):
    c=V(centre)
    r=.011
    rings=[]
    n=7
    for i in range(17):
        a=TAU*i/16
        ring=AY*math.cos(a)+AZ*math.sin(a)
        rings.append([c+ring*(.052+r*math.cos(j*TAU/n))-AX*(r*math.sin(j*TAU/n)) for j in range(n)])
    # Build a closed loop, no coincident cap discs.
    offset=len(p.v)
    for row in rings[:-1]: p.v.extend(row)
    for i in range(16):
        a=offset+i*n
        b=offset+((i+1)%16)*n
        for j in range(n):
            k=(j+1)%n
            p.face((a+j,a+k,b+k,b+j),finish,True)


def rubbed_rail(p,q,half,i):
    """Flattened 35 mm rail. An uneven patch of plating is bare under each boot."""
    rng=random.Random(SEED+51*i)
    profile=[(-.011,-.011),(-.006,-.0175),(.005,-.0175),(.012,-.011),
             (.009,-.003),(.009,.003),(.012,.011),(.005,.0175),
             (-.006,.0175),(-.011,.011),(-.008,.002),(-.008,-.002)]
    # Looking along +Y reverses the winding of the XZ section.
    rings=[]
    for y in (-half,half):
        rings.append([q+V((x,y,z)) for x,z in reversed(profile)])
    p.rings('yellow' if i==2 else 'ochre',rings,len(profile))
    y=rng.uniform(-.27,.24)
    r=rng.uniform(.071,.141)
    for z,x in ((.0179,0),(-.0179,0)):
        start=len(p.v)
        for sign in (-1,1):
            for u in range(13):
                a=u/12
                t=rng.uniform(.002,.0055)*min(1.,5*a,5-5*a)
                p.v.append(q+V((x+sign*t,y+r*(2*a-1)+rng.uniform(-.004,.004),z)))
        for j in range(12):
            b=start+j
            points=(b,b+13,b+14,b+1)
            p.face(points if z>0 else points[::-1],'alloy' if j!=1 else 'dull')
    p.box('dull',q+V((-.0091,y+.015,0)),(.002,r*1.33,.012),.0006)
    # The worn face continues around the pinched edge of the extrusion.
    # Break the bare metal at the points where the boot lug left a mark.
    for side in (-1,1):
        pos=q+V((-.008,y+.021,side*.013))
        p.box('brushed',pos,(.006,.94*r,.006),.001)
        p.box('dull',pos+.66*r*AY,(.006,.18*r,.008),.001)


def handhold(kit,i,y):
    p=Parts(kit,'Foot rail %04d'%(3218+i))
    q=V((WEST+.046,y,ZS[0]+.326))
    half=(.493,.532,.46,.471)[i]
    rubbed_rail(p,q,half,i)
    for s in (-1,1):
        pos=q+s*half*AY
        p.box('ochre',pos,(.044,.069,.049),.009)
        p.beam('ochre',pos+.026*s*AY,pos+.096*AX+.052*s*AY-.221*AZ,.044,.042,.007)
        p.beam('dull',pos+.092*AX+.045*s*AY-.201*AZ,pos+.141*AX+.052*s*AY-.289*AZ,.067,.061,.009)
        p.box('steel',pos+.129*AX+.05*s*AY-.213*AZ,(.147,.151,.046),.009)
        for v in (-1,1):
            fastener(p,pos+.074*AX+(.05*s+.049*v)*AY-.19*AZ,AZ,.018,'socket',False)
        if s==(-1 if i%2==0 else 1):
            tether_eye(p,pos+.063*AX+s*.112*AY-.148*AZ,'ochre')
        p.rod('weld',pos-.029*AX,pos+.028*AX,.016,6)
    # Small maker-independent four-digit field ID
    pos=q+AY*(half-.082)
    p.box('dull',pos,(.031,.06,.039),.004)
    p.box('alloy',pos-.016*AX,(.002,.038,.014))
    stamp(p,str(3218+i),pos-.01725*AX,-AY,AZ,.010,'ink')
    p.done()


def access(kit):
    for j,y in enumerate(HANDHOLDS): handhold(kit,j,y)
    node_plates(kit)


def cover_boot(kit,i,side,end,y0,y1,foil):
    """Padded ice-white or silver protection where a loom enters a crossmember.
    Ruched edges gathered against flat binding tapes, fastened in vacuum.
    """
    p=Parts(kit,'Insulation jacket %02d'%(i+1))
    rng=random.Random(SEED+317*i)
    x,z=XS[side],ZS[end]
    mid=(y0+y1)/2
    length=y1-y0
    sections=max(12,round(length*22))
    # Clockwise in XZ, hence outward along Y. More samples on the broad flats.
    outline=[(-.15,-.117),(-.15,-.047),(-.15,.007),(-.15,.061),(-.15,.112),
             (-.138,.138),(-.111,.151),(-.057,.152),(.003,.152),(.073,.152),
             (.119,.152),(.141,.14),(.15,.116),(.15,.064),(.15,.004),(.15,-.053),
             (.15,-.115),(.135,-.139),(.11,-.152),(.051,-.152),(-.019,-.152),
             (-.083,-.152),(-.119,-.151),(-.142,-.14)]
    rings=[]
    n=len(outline)
    for j in range(sections+1):
        v=j/sections
        fray=math.sin(v*math.pi)**.42
        row=[]
        for h,(a,b) in enumerate(outline):
            # Two scales of folds. Coarser diagonal creases across the seam.
            ph=TAU*h/n
            strain=.043*math.sin(ph*3+v*length*19)+.021*math.sin(ph+v*length*32)
            r=1.-.106*(1-fray)+fray*(rng.uniform(-.042,.042)+strain)
            u=v*length+fray*rng.uniform(-.014,.014)
            row.append((x+a*r,y0+u,z+b*r))
        rings.append(row)
    p.rings(foil,rings,n,False)
    # Short ties driven into the padding, with a rolled hem on one side
    for s in (-1,1):
        pos=mid+s*(length*.5-.049)
        p.box('socket',(x,pos,z),(.318,.061,.324),.035)
        p.box('dull' if i%2 else 'steel',(x,pos,z),(.321,.038,.328),.034)
        p.box('weld',(x-.146,pos,z+.031),(.033,.094,.079),.011)
    if end:
        # The wrapped side is down over an existing harness, never over a land.
        p.box('weld',(x+.154,mid,z-.037),(.036,length-.02,.109),.012)
    if i in (1,3,5):
        pos=mid+rng.uniform(-.088,.088)
        p.box('graphite',(x,pos,z),(.318,.076,.332),.032)
        p.box('alloy',(x,pos,z),(.319,.047,.334),.029)
        p.box('steel',(x-.144,pos,z),(.036,.089,.121),.008)
    p.done()


def chafe_strip(p,x,y,z,up,rng):
    """Broken drag scratches on the slip cover, in the direction of travel."""
    n=1 if up else -1
    for i in range(9):
        a=rng.uniform(-.027,.034)
        b=rng.uniform(-.123,.155)
        w=rng.uniform(.0007,.0068)
        length=rng.uniform(.04,.32)
        k=len(p.v)
        for d in (-1,1):
            for j in range(7):
                q=j/6
                width=w*(.95-abs(q-.5))*rng.uniform(.31,1.)
                p.v.append((x+a+q*.026+d*width,y+b+q*length,z+n*(.13728+i*.000041)))
        for j in range(6):
            b0=k+j
            verts=(b0,b0+7,b0+8,b0+1)
            p.face(verts if up else verts[::-1],'alloy' if i%3 else 'socket')


def protective_covers(kit):
    for i,spec in enumerate(JACKETS): cover_boot(kit,i,*spec)
    p=Parts(kit,'Burnished slip covers')
    rng=random.Random(SEED+51)
    for up,centres in enumerate(((-7.03,-6.23,-5.02,5.87,9.44,10.51,-28.6),
                                (-15.48,-12.62,-9.44,-6.84,-4.83,-2.76,2.36,5.14,7.1))):
        for y in centres: chafe_strip(p,XS[0]-.04,y,ZS[up],up,rng)
    p.done()


def smooth_path(waypoints,n=3):
    """Chordal cubic interpolation without a gravity direction."""
    pts=[V(p) for p in waypoints]
    path=[]
    for i,(a,b) in enumerate(zip(pts,pts[1:])):
        before=pts[max(0,i-1)]
        after=pts[min(i+2,len(pts)-1)]
        delta=(b-a).length
        u=delta*(b-before).normalized()
        v=delta*(after-a).normalized()
        for s in range(n):
            f=s/n
            path.append(a.lerp(b,f*f*(3.-2*f))+f*((1-f)**2)*u-f*f*(1-f)*v)
    path.append(pts[-1])
    return path


def pickup(kit,j):
    """Dressed leads to the service drawers, clipped at both glands.
    Leave the middle of the bay open, and keep inside the west cap strip.
    """
    y=TRAYS[j]
    x=XS[0]
    sign=1 if j in (1,3) else -1
    yc=y+.432*sign
    p=Parts(kit,'Drawer remote leads %d'%(j+1))
    z=ZS[1]-.025
    p.box('socket',(x+.218,yc,z),(.208,.39,.245),.031)
    p.box('weld',(x+.301,yc,z),(.064,.446,.259),.013)
    p.box('steel',(x+.335,yc,z),(.026,.399,.241),.008)
    p.box('dull',(x+.213,yc,z+.119),(.166,.305,.031),.006)
    for s in (-1,1):
        fastener(p,(x+.214,yc+s*.101,z+.135),AZ,.022,'weld')
    count=(2,3,2,3,1)[j]
    offset=(-.12,.082,-.155,.11,.017)[j]
    for k in range(count):
        w=k-(count-1)*.5
        jacket=('wrap','frost','weld')[(j+k)%3]
        if j==1:
            jacket=('mli','wrap','porcelain')[k]
        a=V((x+.337,yc+w*.119,z))
        b=V((x+.892,y+offset+w*.091,1.092 if j not in (2,4) else 1.048))
        p.rod('graphite',a,a+AX*.096,.057,10)
        p.rod('alloy',a+.038*AX,a+.077*AX,.064,6)
        p.rod('dull',a+.075*AX,a+.134*AX,.039,9)
        p.rod('socket',b-.067*AZ,b+.065*AZ,.046,9)
        p.rod('steel',b+.042*AZ,b+.097*AZ,.041,6)
        pts=[a+.101*AX,a+.174*AX,
             a+V((.289+.014*k,.03*sign,-.084)),
             a+V((.321+.052*k,-.069*sign,-.241)),
             V((x+.722+.075*k,y+.207*sign+w*.091,2.028)),
             V((x+.992+.073*k,y+offset-.064*sign+w*.105,1.745)),
             V((x+1.006+.038*k,y+offset-.069*sign+w*.089,1.467)),
             b+V((.011,0,.214)),b+.074*AZ]
        p.hose(jacket,smooth_path(pts),(.029 if k!=1 else .021) if j==1 else .021 if k else .025,8)
        p.rod('ink',a+.142*AX,a+.166*AX,.029,8)
        p.rod('ochre' if k==0 else 'dull',b+.119*AZ,b+.158*AZ,.028,8)
    # One kink where the bundle is pinched into a reusable strap
    p.box('socket',(x+.536,yc,z-.014),(.043,.118*count,.078),.015)
    p.done()


def pull_lug(p,x,y,z,d):
    """Upright tie-down eyes at a bolted flange. Hole and keeper pin."""
    p.box('weld',(x,y,z),(.161,.26,.161),.017)
    c=V((x,y,z))
    p.rod('dull',c-.09*AY,c+.09*AY,.103,12)
    for e in (-1,1):
        p.rod('socket',c+.074*e*AY,c+.111*e*AY,.122,10)
        p.rod('alloy',c+.101*e*AY,c+.136*e*AY,.069,8)
    p.hose('dull',smooth_path([c+V((0,t,h*d)) for t,h in
             ((0.,0.),(.009,.116),(.119,.229),(.202,.381),(.173,.468),
              (.026,.518),(-.046,.511),(-.173,.444),(-.211,.369),(-.08,.141),(0,0))]),.026,8)


def diagonal_bond(p,x,y,z,i):
    """Short bare bonding links at replaceable bays, with varied fixed bends."""
    side=1 if i in (3,4,7,11) else -1
    rng=random.Random(SEED+46*i)
    off=rng.uniform(.33,.72)
    extent=rng.uniform(.482,.79)
    bow=rng.uniform(-.16,.095)
    for k in range(1 if i in (3,5,14) else 2):
        a=V((x+.034,y-off*side,z-.037-k*.076))
        b=V((x+extent,y,z-.042-k*.075))
        p.box('weld',a,(.26,.148,.105),.016)
        p.box('socket',b,(.157,.16,.093),.012)
        bend=bow+.026*k
        path=[a,a+AX*.174,a+V((.28+bend,.044*side,-.09)),
              b+V((-.14+bend,-.54*off*side,-.144+bend)),
              b+V((.032+bend*.46,-.159*side,-.052)),b]
        p.hose('frost' if (i+k)%3==1 else 'dull',smooth_path(path,4),.021 if not k else .016,8)
        p.rod('graphite',a+.108*AX,a+.174*AX,.043,6)
        p.rod('steel',b-.114*side*AY,b-.056*side*AY,.039,6)
        if k==0:
            fastener(p,b+.046*AZ,AZ,.035,'steel')
            p.rod('steel',a+.162*AX,a+.20*AX,.034,9)


def local_connections(kit):
    for j in range(len(TRAYS)): pickup(kit,j)
    p=Parts(kit,'Bond straps and tie downs')
    for i in BONDS:
        diagonal_bond(p,XS[0],node_y(i),ZS[1],i)
    for y,d in LUGS:
        z=ZS[0] if d==1 else ZS[1]
        pull_lug(p,XS[0]+.036,y,z,d)
    p.done()


def spring_bridge(p,c,t,hand,entry,exit,grade):
    """Out-of-plane expansion loop at a hinge. The tails enter swaged sockets."""
    a=c-.214*entry
    b=c+.214*exit
    bend=AY*hand
    crown=c+(.21+.021*(grade-1))*bend+.023*t*AZ
    p.hose(('weld','aged silver','dull')[grade], [a,a+.067*entry,a+.106*entry+.03*bend,
                    crown-.082*AX-.058*bend,crown-.055*AX-.013*bend,crown,
                    crown+.055*AX-.013*bend,crown+.082*AX-.058*bend,
                    b-.106*exit+.03*bend,b-.066*exit,b],.026,7)
    for q,d in ((a,-entry),(b,exit)):
        p.rod('socket',q-.067*d,q+.068*d,.048,8)
        p.rod('alloy',q-.074*d,q-.022*d,.052,6)


def hinge_line(p,q,i,entry,exit,rng):
    """Two hinge barrels, deployment pawls, a clear break through the panel."""
    hand=1 if i%2 else -1
    for t in (-1,1):
        h=q+t*1.19*AZ+hand*.044*AY
        p.rod('graphite',h-.21*AZ,h+.21*AZ,.047,8)
        for d in (-1,1):
            cap=h+d*.184*AZ
            p.rod('steel',cap-.041*AZ,cap+.041*AZ,.059,8)
            # Leaves on either side of the axis grip separate knuckles.
            p.box('socket',h+d*.091*AX+d*.078*AZ,(.198,.065,.116),.014)
        p.rod('dull',h-.036*AZ,h+.037*AZ,.055,9)
        spring_bridge(p,q+t*(base.RAD_SIZE[1]/2-.05)*AZ,t,-hand,entry,exit,rng.randrange(3))


def edge_header(p,a,b,t,first,last,rev,rng):
    """Supply and return lines, each with a folded cap rail. No exposed tube grid."""
    z=base.RAD_SIZE[1]/2-.05
    e=(b-a).normalized()
    n=AZ.cross(e)
    length=(b-a).length
    R=axes(e,n,AZ)
    a=a+t*z*AZ
    b=b+t*z*AZ
    sleeve='steel' if rev else rng.choice(('dull','dull','aged silver','weld','brushed'))
    p.rod(sleeve,a+(.071 if first else .204)*e,
            b-(.076 if last else .204)*e,.044,10)
    p.box('frost' if rev else 'aged silver',(a+b)*.5-.053*t*AZ,(length-.155,.087,.042),.009,R)
    # Adhesive seal runs under the crimp. Its short loose ends dull unevenly.
    p.box('ceramic' if rev else 'bonded edge',(a+b)*.5-.098*t*AZ,(length-.201,.073,.069),.007,R)
    # Split clamps stay confined to the edge and the corner reinforcements.
    for d in (-.71+rng.uniform(-.065,.065),.71+rng.uniform(-.044,.044)):
        c=(a+b)*.5+d*e
        p.box('socket',c-t*.033*AZ,(.063,.106,.159),.013,R)
        if rev or rng.random()<.41:
            p.box('mli' if rev else 'dull',c-t*.047*AZ,(.036,.116,.192),.011,R)
    if first or last:
        c=(a+.078*e) if first else (b-.08*e)
        p.box('socket',c-t*.042*AZ,(.133,.139,.175),.022,R)
        p.rod('steel',c-.081*n,c+.081*n,.037,6)



def sandwich(p,c,R,length,width,skin,rng,ding):
    """Thermal bow in a bonded panel, tangent to the rigid edge strips.

    Slightly different preload on each leaf. Even a few millimetres of set
    turn the diffuse return gently at this grazing angle. Keep the two
    faces parallel, the hardpoints planar and all the plumbing external.
    """
    a,b=length*.5-.0515,width*.5-.0725
    nx,nz=(26,28) if ding else (8,11)
    sets=rng.uniform(-.011,.012) if skin!='chalk' else .001
    skew=rng.uniform(-.005,.005)
    phase=rng.uniform(-1.3,1.3)
    grid=[]
    for side in (-1,1):
        start=len(p.v)
        for j in range(nz+1):
            # Closely spaced support rows at the rolled edge prevent smoothing
            # from turning the whole last 30 cm into a soft highlight.
            v=j/nz if j in (0,nz) else .016+.968*(j-1)/(nz-2)
            for i in range(nx+1):
                u=i/nx if i in (0,nx) else .021+.958*(i-1)/(nx-2)
                # Edges of the spring field are captured by the bonded seal.
                lift=math.sin(math.pi*u)*math.sin(math.pi*v)
                bow=lift*(sets+skew*math.sin(TAU*(u+v*.7)+phase))
                if ding:
                    # Local dishing in the face sheet only, inside an old
                    # folded corner. A shallow annulus remains in compression.
                    rr=((u-.619)*a/.092)**2+((v-.266)*b/.073)**2
                    if side>0:
                        bow+=.0041*math.exp(-.49*rr)-.014*math.exp(-1.35*rr)
                p.v.append(c+R@V(((2*u-1)*a,bow+.034*side,(2*v-1)*b)))
                if i and j:
                    k=len(p.v)-1
                    face=(k-nx-2,k-nx-1,k,k-1)
                    p.face(face if side<0 else face[::-1],skin,True)
        # Loop clockwise as seen from behind the leaf.
        grid.append([start+i for i in range(nx)]
                    +[start+nx+j*(nx+1) for j in range(nz)]
                    +[start+nz*(nx+1)+i for i in range(nx,0,-1)]
                    +[start+j*(nx+1) for j in range(nz,0,-1)])
    lo,hi=grid
    for i in range(len(lo)):
        p.face((lo[i],lo[i-1],hi[i-1],hi[i]),'bonded edge')


def return_line(p,b,e,n,R,hand,skin):
    """Bent turnaround with two saddle clips at the free end of each strip."""
    finish='aged silver' if skin=='baked' else 'brushed'
    end=b-.077*e
    arch=[end-1.645*AZ,end+.109*e-1.645*AZ,end+.173*e-1.601*AZ,
          end+.201*e-1.517*AZ,end+.201*e+1.517*AZ,end+.173*e+1.601*AZ,
          end+.109*e+1.645*AZ,end+1.645*AZ]
    p.hose(finish,arch,.032,9)
    for side in (-1,1):
        q=end+.201*e+side*.793*AZ
        p.box('socket',q-.098*e,(.272,.093,.082),.016,R)
        p.rod('steel',q-.053*AZ,q+.054*AZ,.051,8)
        fastener(p,q-.161*e+hand*.045*n,hand*n,.036,'dull',False)
    q=end+.201*e+(hand*.332)*AZ
    p.rod('graphite',q-.083*AZ,q+.083*AZ,.053,8)
    p.rod('steel',q-.061*AZ,q+.024*AZ,.065,6)


def radiator_leaf(p,a,b,idx,skin,hand,rng,ding):
    e=(b-a).normalized()
    c=(a+b)*.5
    n=AZ.cross(e)
    R=axes(e,n,AZ)
    width=base.RAD_SIZE[1]
    length=(b-a).length
    # Face sheets occupy almost the whole sandwich. The dark caps stop
    # short of the channels, leaving the bent bridge free at every fold.
    sandwich(p,c,R,length,width,skin,rng,ding)
    if idx==LEAVES-1:
        return_line(p,b,e,n,R,hand,skin)
    for t in (-1,1):
        edge_header(p,a,b,t,idx==0,idx==LEAVES-1,skin=='chalk',rng)
        end=c+t*(length*.5-.058)*e
        p.box('socket',end,(.031,.077,width-.244),.008,R)
        p.box('old' if skin!='chalk' else 'chalk',end-t*.036*e,(.054,.071,width-.282),.006,R)
        # Folded flight restraints over the outer two hinge lines. Each foot
        # returns onto a fitting that ties the two face sheets together.
        if idx in (1,6) or (idx==4 and skin=='chalk'):
            q=end-t*.087*e-1.397*AZ
            p.box('aged silver' if skin!='chalk' else 'frost',q,(.206,.084,.179),.009,R)
            p.rod('socket',q+hand*.04*n,q+hand*.071*n,.055,10)
            p.rod('alloy',q+hand*.068*n,q+hand*.083*n,.032,6)
        if skin=='chalk':
            # Fresh short reinforcing straps over the new clevis pins
            for s in (-1,1):
                q=end-t*.109*e+s*1.20*AZ
                p.box('frost',q,(.257,.092,.14),.016,R)
                fastener(p,q-.094*t*e+hand*.044*n,hand*n,.032,'weld',False)
        if idx==0:
            for s in (-1,1):
                p.box('weld',c+.032*hand*n+t*.82*AZ+s*.384*e,(.144,.024,.102),.003,R)
        if idx==LEAVES-1:
            p.box('socket',b-.101*e+t*.793*AZ,(.098,.124,.216),.015,R)


def mounting_fork(p):
    """Boot tied into the transverse torque tube, with both flow circuits."""
    p.rod('steel',(0.,0,0),(.378,0,0),.197,16)
    p.box('socket',(.31,0,0),(.198,.233,base.RAD_SIZE[1]-.148),.026)
    p.box('weld',(.199,0,0),(.051,.315,2.243),.011)
    for t in (-1,1):
        p.box('steel',(.289,0,t*1.529),(.264,.289,.209),.041)
        for s in (-1,1):
            p.beam('steel',(.079,s*.191,t*.058),(.31,s*.103,t*1.231),.063,.078)
            p.rod('dull',(.303,.118*s,.12*t),(.303,.118*s,1.47*t),.042)
            p.rod('graphite',(.305,.119*s,t*.597),(.305,.119*s,t*.742),.057,8)


def strip(kit,k,j,root):
    # Rotate the edge almost exactly towards the Sun. Opposite banks show
    # opposite faces to the west camera. Local +X follows the solar plane.
    angle=math.radians(ROLL_DEG[k][j+1])
    rot=Matrix.Rotation(-base.WING_ANGLE,3,'Y') @ Matrix.Rotation(angle,3,'X')
    p=Parts(kit,'Radiator %s%d'%('SN'[k],j+2),V(root)+AY*j*base.RAD_PITCH,rot)
    rng=random.Random(SEED+k*100+11*j)
    step=base.RAD_SIZE[0]/LEAVES
    # The fold centres lie in a very shallow concertina. Three hinges have
    # distinct stops. Everything, including the hose ends, uses the same axes.
    centres=[]
    for i in range(LEAVES+1):
        y=(.188 if i%2 else 0.)+OFF_ANGLE.get((k,j,i),0.)
        if 0<i<LEAVES: y+=rng.uniform(-.015,.015)
        centres.append(V((.35+step*i,y,0)))
    mounting_fork(p)
    stock=random.Random(SEED+271*k+41*j)
    for i,(a,b) in enumerate(zip(centres,centres[1:])):
        skin=rng.choice(('ceramic','ceramic','ceramic','old','porcelain'))
        if (k,j,i) in REPLACED: skin='chalk'
        if k==0 and j==1 and i in (3,6): skin='ceramic'
        if (k,j,i)==SCORCHED: skin='baked'
        radiator_leaf(p,a,b,i,skin,1 if k==0 else -1,stock,(k,j,i)==DISHED)
        if i: hinge_line(p,a,i,(a-centres[i-1]).normalized(),(b-a).normalized(),stock)
    strip_object=p.done()
    if (k,j)==TRIM_STRIP: trim(strip_object)


def trim(o):
    """Thermal trim from eclipse to daylight. The torque beam stays parked.
    Only the outer strip freewheels about its supply/return swivel, leaving
    local X aligned exactly to the blanket mast. Paired circuits route through
    the hub instead of twisting the four flex loops.
    """
    with base.timeline():
        for g,angle in TRIM_KEYS:
            o.rotation_euler.x=math.radians(angle)
            o.keyframe_insert('rotation_euler',index=0,frame=g)
        act=o.animation_data.action
        act.name=PREFIX+'Daylight trim'
        for fc in act.fcurves:
            for key in fc.keyframe_points:
                key.interpolation='BEZIER'
                key.handle_left_type='AUTO_CLAMPED'
                key.handle_right_type='AUTO_CLAMPED'


def exchanger(p,k):
    # Two maintenance vintages. The newer enclosure's lid is chalkier,
    # with one unpatched, darker centreline band.
    shell='mli' if k==1 else 'dull'
    p.box('weld',(-1.218,0,0),(1.178,1.855,1.49),.097)
    p.box('socket',(-1.79,0,0),(.08,1.66,1.3),.024)
    p.box(shell,(-1.844,0,0),(.063,1.594,1.234),.02)
    # Thin swaged returns catch broken slivers of light over the older
    # exchanger plate. Leave the service ports and the hinge sector clear.
    for hand in (-1,1):
        at=V((-1.885,hand*.456,-.292))
        p.box('aged silver' if not k else 'frost',at,(.032,.267,.547),.011)
        for dz in (-.215,.158):
            c=at+AZ*dz
            p.beam('brushed',c+AY*.113,c-AY*.113-.061*AX+.009*AZ,.048,.041,.007)
            p.rod('socket',c-.094*AY-.046*AX,c-.094*AY-.073*AX,.034,6)
    for s in (-1,1):
        # Mount to both transverse ledgers. Outboard pivot bearing sits in the fork.
        p.box('steel',(-1.362,0,.864*s),(2.162,1.134,.179),.021)
        p.box('socket',(-1.352,0,.947*s),(2.222,.877,.174),.026)
        p.box(shell,(-1.258,0,1.025*s),(1.729,.784,.047),.013)
        p.box('weld',(-.307,s*.59,0),(.199,.156,2.193),.024)
        p.box('socket',(-.196,s*.59,0),(.306,.254,.802),.044)
        p.rod('steel',(0,s*.528,0),(0,s*.709,0),.338,20)
        p.rod('graphite',(0,s*.613,0),(0,s*.676,0),.353,20)
        p.box('socket',(-.893,s*.899,0),(.462,.172,1.49),.029)
        p.box('dull',(-1.438,s*.911,0),(.493,.094,1.34),.019)
        p.box('weld',(-1.879,.637*s,0),(.053,.072,1.24),.014)
        for z in (-.494,.494):
            fastener(p,(-1.903,.637*s,z),-AX,.041)
        for x in (-.844,-1.48):
            p.box('weld' if k==0 else 'steel',(x,0,1.044*s),(.118,.818,.067),.013)
            for y in (-.314,.314):
                fastener(p,(x,y,1.078*s),s*AZ,.024,'dull')
    p.box('weld' if k else 'wrap',(-1.887,.012,.027),(.046,.61,1.202),.014)
    for j,z in enumerate((-.315,.295)):
        p.rod('graphite',(-1.902,.012,z),(-1.934,.012,z),.176,18)
        p.rod('steel',(-1.93,.012,z),(-1.959,.012,z),.131,12)
        p.rod('socket',(-1.95,.012,z),(-1.972,.012,z),.081,6)
        p.box('ochre',(-1.96,.162,z),(.036,.109,.046),.008)
    if k:
        # Straight untarnished closure on the younger exchanger.
        p.box('frost',(-1.912,-.47,.025),(.068,.213,1.132),.014)
        p.box('brushed',(-1.947,-.472,.029),(.017,.077,.843),.006)
        for s in (-1,1):
            fastener(p,(-1.95,-.469,s*.435),-AX,.042,'socket')
    else:
        p.box('foils',(-1.878,-.457,.352),(.033,.182,.416),.013,Matrix.Rotation(.08,3,'X'))


def root_hose(p,side,slot,k):
    # Two feeds, two returns. Broad curved bends between flares take up
    # bearing travel. The full set of take-offs is fixed to the stationary case.
    s,t=side,slot
    q=V((-.883,.97*s,.431*t))
    end=V((-.025,(1.46+.18*slot)*s,.145*t))
    spring=.032*(k+s*t)
    pts=[q,q+.177*AY*s,q+(.344+spring)*AY*s+.04*t*AZ,
         V((-.818,1.579*s,.568*t)),V((-.682,1.745*s,.621*t)),
         V((-.503,1.82*s,.634*t)),V((-.297,1.839*s,.616*t)),
         V((-.143,1.812*s,.566*t)),V((-.058,1.729*s,.477*t)),
         end+V((-.007,.134*s,t*.257)),end+.125*t*AZ,end]
    p.hose('wrap' if t==1 else 'weld',smooth_path(pts),.054,11)
    p.rod('socket',q-.047*AY*s,q+.111*AY*s,.102,12)
    p.rod('dull',q+.093*AY*s,q+.167*AY*s,.08,6)
    p.rod('frost' if t==1 else 'graphite',q+.16*AY*s,q+.219*AY*s,.062,10)
    p.rod('socket',end-.054*AZ*t,end+.065*AZ*t,.087,10)
    p.rod('steel',end+.04*AZ*t,end+.127*AZ*t,.067,6)
    for a,b in ((pts[4],pts[5]),(pts[6],pts[7])):
        p.rod('dull',a.lerp(b,.343),a.lerp(b,.571),.059,10)


def swivel(p,j):
    """Concentric trim bearing, annular retaining plate and rotary union."""
    y=base.RAD_PITCH*j
    c=V((0,y,0))
    R=Matrix.Rotation(-base.WING_ANGLE,3,'Y')
    axis=R@AX
    p.rod('socket',c-AY*.303,c+AY*.303,.238,16)
    for s in (-1,1):
        p.rod('steel',c+s*.229*AY,c+s*.28*AY,.266,18)
    p.rod('weld',c-.102*axis,c+.121*axis,.284,18)
    p.rod('alloy',c+.086*axis,c+.142*axis,.304,20)
    p.rod('ink',c+.141*axis,c+.169*axis,.253,20)
    p.rod('dull',c+.166*axis,c+.183*axis,.244,20)
    # Bolts on the fixed ring stand clear of the turning fork.
    for h in range(8):
        a=TAU*(h+.5)/8
        q=c+R@V((.141,.27*math.cos(a),.27*math.sin(a)))
        fastener(p,q,axis,.022,'weld',False)


def roots(kit):
    for k,origin in enumerate(base.RAD_ROOTS):
        p=Parts(kit,'Heat exchanger '+str(k+1),origin)
        exchanger(p,k)
        length=base.RAD_PITCH+.381
        p.rod('steel',(0,-length,0),(0,length,0),.153,18)
        p.rod('graphite',(0,-.731,0),(0,.731,0),.289,20)
        for side in (-1,1):
            for slot in (-1,1): root_hose(p,side,slot,k)
            p.rod('socket',(0,side*1.12,0),(0,side*1.75,0),.183,14)
            p.rod('weld',(0,side*(length-.082),0),(0,side*(length+.062),0),.172,12)
            p.rod('dull',(0,side*2.92,0),(0,side*3.058,0),.164,12)
        for j in STRIPS: swivel(p,j)
        p.done()
        for j in STRIPS: strip(kit,k,j,origin)


def keeper_tail(kit,pivot,basis):
    """Short loose end of a crimped strap. It responds to transmitted knocks
    with a diminishing flex about the crimp. No continuous oscillation.
    """
    p=Parts(kit,'Strap tail',pivot,basis)
    # A thin folded tongue, rolled up a little at the clipped end.
    rows=[]
    for i,(x,y,z) in enumerate(((0.,0.,0.),(-.012,.016,.003),(-.019,.034,.01),
                            (-.023,.059,.015),(-.028,.081,.016),(-.035,.104,.009),
                            (-.041,.114,0.))):
        w=.012 if i<6 else .009
        rows.append([(x-d*.002,y,z+r*w+d*.001*i) for d,r in ((-1,-1),(1,-1),(1,1),(-1,1))])
    p.rings('mli',rows,4)
    p.box('socket',(-.001,.003,0),(.017,.037,.038),.004)
    p.box('brushed',(-.011,.003,0),(.006,.022,.028),.002)
    ob=p.done()
    # Align the local hinge with the fitted strap, then rotate the tail in
    # the YZ plane of the brace. Basis is only a turn about world Z.
    with base.timeline():
        for frame,deg in ((base.STOP-1,0.),(base.STOP+3,1.6),(base.STOP+8,-.72),
                          (base.STOP+13,.31),(base.STOP+19,0.),
                          (base.CATCH_N+1,0.),(base.CATCH_N+3,-2.9),(base.CATCH_N+7,1.8),
                          (base.CATCH_S+1,-.7),(base.CATCH_S+3,3.4),(base.CATCH_S+7,-2.4),
                          (base.CATCH_S+12,1.15),(base.CATCH_S+16,-.45),(base.CATCH_S+21,0.)):
            ob.rotation_euler.x=math.radians(deg)
            ob.keyframe_insert('rotation_euler',index=0,frame=frame)
        act=ob.animation_data.action
        act.name=PREFIX+'Crimp settling'
        for fc in act.fcurves:
            for key in fc.keyframe_points:
                key.interpolation='BEZIER'
                key.handle_left_type='AUTO_CLAMPED'
                key.handle_right_type='AUTO_CLAMPED'


def sense_pair(kit):
    """Two instrument leads around the aft side of the southwest upper node.
    The same node is glimpsed behind the capture casting in the close view.
    Leads stay on the inside face of the plan tie, clear of the gusset.
    """
    a=V((XS[1],node_y(7),ZS[1]))
    b=V((XS[0],node_y(8),ZS[1]))
    along=(b-a).normalized()
    right=along.cross(AZ)
    basis=axes(right,along,AZ)
    p=Parts(kit,'Bearing sense pair')
    def pt(x,y,z): return a+basis@V((x,y,z))
    # Rigid taps at the joint and an in-line terminal above the harness
    spans=(.344,.547,.883,1.299,1.769,1.994)
    for j,t in enumerate((spans[0],spans[-1])):
        d=1 if not j else -1
        p.box('socket',pt(-.071,t,0),(.092,.181,.122),.017,basis)
        p.box('guard',pt(-.119,t,0),(.024,.144,.115),.01,basis)
        p.box('mli' if not j else 'brushed',pt(-.132,t,.013),(.009,.111,.066),.003,basis)
        for s in (-1,1):
            q=pt(-.097,t+d*.075,.018*s)
            p.rod('graphite',q,q+.059*d*along,.018,9)
            p.rod('dull',q+.032*d*along,q+.057*d*along,.020,6)
            fastener(p,pt(-.133,t-.047*s,-.027),-right,.012,'dull',False)
    for k in (-1,1):
        route=[]
        for j,(t,u) in enumerate(zip(spans,spans[1:])):
            if not j: route.append(pt(-.097,t+.112,.018*k))
            elif j<4:
                route.append(pt(-.097,t,.018*k))
                bow=(.020,.037,.026)[j-1]
                route.append(pt(-.097-bow*(1-.27*k),t+.42*(u-t),.019*k-.013+.004*j))
            else:
                route.extend((pt(-.097,t,.018*k),pt(-.097,u-.112,.018*k)))
        p.hose('mli' if k>0 else 'guard',smooth_path(route,5),.011 if k>0 else .014,9)
    for i,t in enumerate(spans[1:-1]):
        # Rubber-lined saddles with a fastener across each clamp ear
        q=pt(-.071,t,0)
        p.box('weld',q,(.048,.067,.132),.009,basis)
        p.box('graphite',q-.031*right,(.033,.054,.084),.011,basis)
        p.box('foils' if i==1 else 'mli',q-.046*right,(.016,.045,.131),.005,basis)
        for s in (-1,1):
            p.box('socket',pt(-.096,t,s*.049),(.041,.043,.033),.007,basis)
            fastener(p,pt(-.125,t,s*.048),-right,.014,'steel')
        if i==1:
            keeper_tail(kit,pt(-.127,t,.002),basis)
    # A low contrast run number applied after replacement.
    p.box('wrap',pt(-.054,1.106,-.003),(.004,.167,.067),.0015,basis)
    stamp(p,'08',pt(-.0566,1.106,-.003),-along,AZ,.042,'bleached')
    p.done()


def thrust_joint(kit):
    """Dull thermal break on the underside of the rear upper flange.
    Individual welds, disturbed heat tint, and witness paint at a bolted repair.
    """
    p=Parts(kit,'Heat break and splice')
    x,z=XS[1],ZS[1]
    rng=random.Random(SEED+27)
    for j,y in enumerate((-4.694,-4.242,-3.681,-3.198,-2.755)):
        # Heat-affected halo spreads alongside the bead, with the top edge
        # polished through in patches during successive inspections.
        q=V((x-.108,y,z-.004))
        h=.074 if j!=2 else .039
        p.box('aged silver',q,(.004,.034,h*2),.001)
        weld=[q+V((-.002,rng.uniform(-.004,.003),h*(k-5)/5)) for k in range(11)]
        p.hose('brushed' if j%2 else 'weld',weld,.0065,7)
        p.box('steel',q-.004*AX+.66*h*AZ,(.003,.061,.013),.001,Matrix.Rotation(.085,3,'X'))
    # Carry the south pad right up to the shoulder. A gap here exposes
    # the skimmed corner of the rail to direct sunlight from below.
    for y,w in ((-4.54,.723),(-3.28,.942)):
        p.box('guard',(x-.083,y,z-.126),(.085,w,.015),.005)
        p.box('wrap',(x-.121,y,z-.105),(.012,w,.043),.004)
        for d in (-1,1):
            q=V((x-.119,y+d*(w/2-.052),z-.109))
            p.box('brushed',q,(.029,.057,.065),.006)
            fastener(p,q-.014*AX,-AX,.014,'weld',False)
    p.box('guard',(x-.109,-3.08,z+.046),(.009,.18,.068),.003)
    stamp(p,'08',(x-.114,-3.08,z+.046),-AY,AZ,.056,'mli')
    # Two formed retaining tabs sit over the edges of the rail. Different
    # lengths keep the skim of light from following a straight line.
    for j,y in enumerate((-4.387,-3.357)):
        w=.098 if j else .149
        at=V((x-.118,y,z+.104))
        p.box('wrap',at,(.043,w,.083),.008)
        p.box('brushed',at-.019*AX,(.012,w-.023,.069),.004)
        p.box('weld',at+.067*AX+.036*AZ,(.176,w,.021),.006)
        fastener(p,at-.025*AX,-AX,.019,'socket',False)
    # Diagonal stiffener behind the cross rail. The replacement is secured
    # to both sides of the tie. Its short dowel travels with neither jaw.
    a=V((XS[1],node_y(7),ZS[1]))
    d=V((XS[0]-XS[1],node_y(6)-node_y(7),0.)).normalized()
    n=AZ.cross(d)
    orient=axes(n,-d,AZ)
    for t in (.44,.746):
        c=a+t*d
        p.box('guard',c,(.133,.122,.134),.018,orient)
        p.box('aged silver',c,(.143,.075,.141),.015,orient)
        p.box('socket',c-.072*n,(.031,.085,.094),.008,orient)
        fastener(p,c-.086*n,-n,.021,'alloy')
    c=a+.593*d-.065*n
    p.box('frost',c,(.017,.35,.057),.006,orient)
    p.box('wrap',c-.01*n,(.008,.176,.034),.003,orient)
    # One flexible grounding shunt bows around the mismatched clamp.
    # Folded lugs are pinned below the heads, with the braid tucked in.
    ends=[]
    for t,sign in ((.44,1),(.746,-1)):
        foot=a+t*d-.091*n
        p.box('aged silver',foot+.026*d*sign,(.012,.118,.056),.005,orient)
        p.rod('socket',foot-.001*n,foot-.014*n,.024,10)
        p.rod('brushed',foot-.011*n,foot-.019*n,.018,6)
        p.rod('guard',foot-.018*n,foot-.021*n,.008,6)
        ends.append(foot+.069*d*sign)
    lo,hi=ends
    bend=[lo,lo+.019*d-.028*n,lo+.061*d-.069*n-.013*AZ,
          hi-.04*d-.072*n-.024*AZ,hi-.019*d-.036*n-.01*AZ,hi]
    p.hose('mli',smooth_path(bend,4),.014,8)
    for e,q in ((lo,1),(hi,-1)):
        p.rod('brushed',e-.005*n-.002*d*q,e-.029*n+.018*d*q,.018,8)
    # Thin shim on the nearest cap, just inboard of the slip strip.
    q=V((XS[0]-.019,-4.464,z+.139))
    p.box('socket',q,(.19,.334,.009),.003)
    p.box('brushed',q+.004*AZ,(.177,.318,.009),.003)
    for y in (-.112,.108):
        for x in (-.056,.059):
            fastener(p,q+V((x,y,.009)),AZ,.018,'weld')
    p.done()


# Field cladding mostly stays with the work positions under the barrels
# and just before the transfer fork. Clear between the stations.
SLEEVES=(
    # bay, west/east, start and end along member, blanket skin
    (0,0,.153,.497,'aged silver'),
    (2,1,.30,.736,'wrap'),
    (3,0,.177,.826,'mli'),
    (4,0,.62,.844,'foils'),
    (5,1,.228,.691,'aged silver'),
    (6,0,.328,.586,'mli'),
    (9,1,.203,.419,'foils'),
    (10,0,.385,.77,'aged silver'),
    (11,1,.178,.824,'mli'),
    (15,0,.374,.852,'foils'),
)
# Six bare service replacements, by bay and position in the box section.
NEW_METAL={(1,0):'brushed',(3,1):'alloy',(5,0):'alloy',
           (9,0):'brushed',(11,0):'alloy',(15,1):'frost'}


def sleeve(p,i,side,lo,hi,mat):
    """Quilted insulation on a loaded web. Shape the cloth around the flat
    stock, with a folded closure along one corner and bands compressing it.
    """
    rng=random.Random(SEED+129*i+side)
    a,b=node_y(i),node_y(i+1)
    l,h=ZS if (i+side)%2 else ZS[::-1]
    w=.145 if abs((a+b)*.5)<8. else .096 if abs(a+b)>47 else .121
    start=V((XS[side],a,l))
    end=V((XS[side],b,h))
    d=(end-start).normalized()
    u=AX if not side else -AX
    v=d.cross(u)
    origin=start.lerp(end,lo)
    length=(end-start).length*(hi-lo)
    # Bent strip along the upper outboard fold
    shape=((-1.,-.71),(-.71,-1.),(-.05,-1.),(.69,-1.),(1.,-.68),(1.,.068),
           (1.,.72),(.67,1.),(-.22,1.),(-.72,1.),(-1.,.70),(-1.,-.1))
    r=w*.5+.030
    bands=[.057]
    while length-bands[-1]>.83:
        bands.append(bands[-1]+rng.uniform(.431,.69))
    bands.append(length-.058)
    count=round(length*14)+1
    rings=[]
    for j in range(count):
        t=length*j/(count-1)
        fade=math.sin(math.pi*j/(count-1))**.5
        compression=.011*math.exp(-min(abs(t-m) for m in bands)*36)
        row=[]
        for k,(aa,bb) in enumerate(shape):
            ang=math.atan2(bb,aa)
            wave=math.sin(29*t+ang*2.53)+.72*math.sin(13*t-ang*3.27)
            offset=fade*(.006*wave+rng.uniform(-.005,.004))
            radius=r+offset-compression
            pt=origin+d*(t+fade*rng.uniform(-.012,.012))+(aa*u+bb*v)*radius
            row.append(pt)
        rings.append(row)
    p.rings(mat,rings,len(shape))
    p.hose('aged silver' if mat=='wrap' else 'wrap',[row[10] for row in rings],.009,5)
    for j,t in enumerate(bands):
        # Short closures sit off-centre, with the end of the tape folded over.
        at=origin+d*t
        across=2*r+.014
        R=axes(u,v,d)@Matrix.Rotation(rng.uniform(-.038,.038),3,'X')
        p.box('guard',at,(across,across,.062),.012,R)
        p.box('frost' if j!=1 else 'aged silver',at,(across+.004,across+.004,.035),.011,R)
        if not side:
            p.box('socket',at-u*(r+.011)+v*.022,(.019,.065,.069),.006,R)
            if j==0 or j==len(bands)-1:
                fastener(p,at-u*(r+.019)+v*.022,-u,.017,'steel',False)


def strap_plate(p,i,z,repair):
    """Recessed four-point strap on the service side of a chord splice."""
    x,y=XS[0],node_y(i)
    n=-AX
    q=V((x-.155,y,z))
    w=.38 if repair else .282
    height=.249 if repair else .205
    p.box('guard',q,(.015,w+.014,height+.014),.006)
    p.box('mli' if repair else 'dull',q+.007*n,(.007,w,height),.003)
    for sign in (-1,1):
        for e in (-1,1):
            at=q+.01*n+AY*(w/2-.047)*sign+AZ*(height/2-.046)*e
            p.rod('weld' if sign<0 else 'socket',at-.002*n,at+.008*n,.024,6)
    if repair:
        p.box('weld',q+.013*n,(.004,.116,.095))
        p.box('bleached',q+.015*n+.011*AZ,(.003,.077,.021))
    else:
        p.box('weld',q+.012*n,(.006,.043,.167),.002)


def web_insulation(kit):
    p=Parts(kit,'Web insulation and anchor bands')
    for spec in SLEEVES: sleeve(p,*spec)
    p.done()
    p=Parts(kit,'Field splices')
    for i,j in ((1,0),(2,1),(3,0),(3,1),(4,1),(5,0),(6,1),
                (9,0),(10,0),(10,1),(11,1),(12,0),(15,1)):
        strap_plate(p,i,ZS[j],(i,j) in ((3,0),(6,1),(10,1),(15,1)))
    p.done()

def relay(kit,i,y,length,height,exit_side,skin):
    """Three sealed branch boxes alongside the upper chord, one for a pair of
    temperature links and two at service stations. Retained, tool-free lids.
    """
    p=Parts(kit,'Branch tap '+str(i+1))
    x=XS[0]+.141
    z=ZS[1]-.136-height*.5
    c=V((x,y,z))
    d=exit_side
    for h in (-1,1):
        q=c+h*AY*(length*.5-.101)+AZ*(height*.5)
        p.box('weld',q,(.412,.106,.126),.016)
        p.box('brushed',q-.171*AX,(.098,.167,.175),.018)
        fastener(p,q-.22*AX,-AX,.036,'dull',False)
    p.box('socket',c,(.341,length,height),.036)
    p.box('guard',c-.163*AX,(.067,length+.009,height+.012),.023)
    p.box(skin,c-.191*AX,(.061,length-.021,height-.012),.015)
    # Stamped recess and captive closures. Vary repair and material history.
    p.box('weld',c-.222*AX,(.018,length-.175,height-.132),.006)
    p.box(skin,c-.231*AX,(.016,length-.214,height-.164),.005)
    for sign in (-1,1):
        q=c-.222*AX+sign*(length*.5-.054)*AY
        p.box('graphite',q,(.041,.059,height*.55),.009)
        fastener(p,q-.02*AX,-AX,.022,'steel',True)
    if i==1:
        p.box('wrap',c-.24*AX-.036*AZ,(.022,.305,.103),.005)
        p.box('bleached',c-.253*AX-.069*AY-.036*AZ,(.005,.108,.069),.002)
    else:
        q=c-.24*AX+AY*.078*d
        p.rod('graphite',q+.006*AX,q-.018*AX,.064,9)
        p.rod('steel',q-.013*AX,q-.036*AX,.042,6)
        p.box('dull',c-.24*AX-AY*.064*d,(.014,.034,height*.5),.004)
    # Woven feed loop between cabinet and inboard take-off. The curvature
    # is from excess length at the quick releases and retained by the clips.
    j=(.23,.285,.18)[i]
    bank=V((x+.053,y+d*(length*.5+.456),ZS[1]-.157))
    p.box('weld',bank,(.268,.229,.24),.031)
    p.box('dull',bank-.124*AX,(.068,.18,.211),.01)
    for k in range(2):
        a=c+AY*d*(length*.5-.071)+AX*(.057-k*.127)-AZ*(height/2-.009)
        b=bank+AX*(.042-k*.105)
        p.rod('socket',a+.006*AZ,a-.046*AZ,.062,9)
        p.rod('dull',a-.036*AZ,a-.097*AZ,.047,6)
        p.rod('dull',b-.11*AZ,b-.168*AZ,.041,6)
        slack=j+k*.069
        route=[a-.07*AZ,a-.129*AZ,a+V((0,d*.068,-slack*.866)),
               a+V((.02,d*.222,-slack)),a+V((.017,d*.414,-slack*.847)),
               b+V((.034,.027*d,-.469)),b-.248*AZ,b-.132*AZ]
        p.hose(('mli','guard','foils')[(i+k)%3],smooth_path(route,3),.027 if k==0 else .021,8)
        p.rod('weld' if k else 'aged silver',b-.193*AZ,b-.259*AZ,.035,7)
    p.box('socket',bank-.241*AZ-.007*AX,(.221,.069,.052),.012)
    p.done()


def open_channel(p):
    """Returned cover clips at the uncovered portion of the west utility tray."""
    x,z=XS[0]+.351,ZS[0]+.398
    a,b=ROUTES[OPEN_RUN]
    # No more lid. A pair of folded, unlatched safety clips remain.
    for d,y in ((1,a+.58),(-1,b-.58)):
        c=V((x-.078,y,z+.154))
        p.box('steel',c,(.092,.131,.067),.008)
        p.rod('weld',c-.069*AX,c+.042*AX,.044,9)
        p.rod('frost',c-.076*AX,c-.041*AX,.031,6)
        h=c-.047*AX
        t=h+(.207 if d==1 else -.159)*AY+(.038 if d==1 else .103)*AZ
        p.beam('aged silver',h,t,.056,.038,.008)
        p.box('weld',t,(.116,.059,.066),.012)
    # One loose-bent line extends above the cleat, still held by both saddles.
    for d,y in ((1,a+.728),(-1,b-.728)):
        q=V((x-.023,y,z+.102))
        p.rod('socket',q-.031*AY,q+.031*AY,.049,8)
        p.rod('steel',q-.016*AY,q+.013*AY,.052,8)
    # Lid seal remnant, with patches of baked compound along the outer edge.
    p.box('aged silver',(x+.048,(a+b)/2,z+.137),(.056,b-a-1.078,.022),.004)
    for y in (a+.941,b-.874):
        p.box('guard',(x+.047,y,z+.149),(.061,.088,.011),.003)


def boot_stop(p,i,y):
    """Boot guide against the access rail mounting foot. A glove and toe
    both hit the forward lip, abrading the hard coat along the same arc.
    """
    hand=(-1,1,-1,1)[i]
    half=(.493,.532,.46,.471)[i]
    at=y+hand*(half+.052)
    c=V((XS[0]-.01,at,ZS[0]+.149))
    p.box('socket',c,(.214,.203,.039),.012)
    p.box('dull' if i%2 else 'brushed',c+.022*AZ,(.197,.177,.024),.008)
    # Short scuff guard on the outward side. Bolts clear the grip.
    q=c-.113*AX-.079*AZ
    p.box('wrap',q,(.035,.267,.188),.011)
    p.box('guard',q-.016*AX,(.014,.232,.158),.005)
    for s in (-1,1):
        fastener(p,q-.023*AX+.091*s*AY-.032*AZ,-AX,.024,'steel',False)
    # Worn oblong pressure patch with a feathered margin.
    rng=random.Random(SEED+i*15)
    angle=rng.uniform(-.48,.48)
    for j in range(6):
        centre=q-.0236*AX+AZ*(.014+j*.009)+AY*rng.uniform(-.038,.029)
        size=rng.uniform(.064,.129)
        p.box('weld' if j in (1,4) else 'alloy',centre,(.0011,.95*size,.0091),
              0,Matrix.Rotation(angle+rng.uniform(-.057,.057),3,'X'))


def service_details(kit):
    for i,spec in enumerate(((-19.22,.561,.374,1,'mli'),
                             (-9.79,.652,.421,-1,'frost'),
                             (12.81,.513,.337,1,'aged silver'))):
        relay(kit,i,*spec)
    p=Parts(kit,'Open channel and restraints')
    open_channel(p)
    for i,y in enumerate(HANDHOLDS): boot_stop(p,i,y)
    p.done()

def build():
    col=bpy.data.collections.new('SPINE')
    bpy.context.scene.collection.children.link(col)
    kit=col,finishes()
    chords(kit)
    bays(kit)
    frame_feet(kit)
    siding_flange(kit)
    solar_pads(kit)
    barrel_pads(kit)
    services(kit)
    access(kit)
    roots(kit)
    protective_covers(kit)
    local_connections(kit)
    clamping_strips(kit)
    bearing_caps(kit)
    sense_pair(kit)
    thrust_joint(kit)
    web_insulation(kit)
    service_details(kit)
