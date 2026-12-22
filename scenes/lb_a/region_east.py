"""Still open | EAST, the closing shops and west-facing houses.

All pattern pieces use (u,d,z). On the front u is X, depth d is Y from
WALL_Y. Around the corner u becomes Y and d is measured east from LANE_X.
Work in metres. Static parts batch by trade, frontage and edge radius.
"""
import bpy, math, random
from math import sin, cos, pi, tau
from mathutils import Vector, Euler
import base, shared as s, craft

SEED=18421986
REPAIR_SEED=6137
# Entries for the five houses run south to north. Stored here so their
# bay widths, elevations, window openings and dressings can change together.
STREET=base.EAST_BAYS
LANE=(.31,5.63,9.28,13.79,17.17,base.LANE_END)
DEPTH=(.44,.66,.32,.73,.49)
SLABS=(0,.17,-.21,.35,-.12)
TOPS=(9.2,6.66,8.24,6.92,9.62)
DOORS=((1.56,1.41),(6.61,1.29),(12.45,1.58),(14.91,1.23),(20.54,2.05))
LIGHTS=((4.54,.225,2.49,8.4),(7.039,.158,2.41,9.5))
WARM=(1.,.485,.189)
COOL=(.79,.89,1.)
WINDOWS=((4.19,1.98,.861,2.383,0),(8.33,1.22,1.02,2.39,-1),(10.64,1.67,.79,2.27,1),
         (16.39,1.08,1.32,2.45,-1),(18.52,1.61,.92,2.2,2))
UPPER_BLINDS=(1.224,.92,.73,1.24,.6)
QUILTS=((3.006,.746,.81),(4.238,.54,.637),(8.429,.835,.84),(11.48,.67,.68))
N_RAIL=9                   # bays per balcony
N_LEAF=23                  # leaves per shrub, separate from the runners
N_CLIPS=11                 # along each bundle
N_LOUVRES=6                # per vent
N_PANEL=(13,8)             # accordion boards in street and lane doors
N_TRACES=4                 # conduit lines per bundle
BLIND_CORDS=(-.467,-.263,-.092,.042,.299,.458)
BLIND_PITCH=.019
SHRUB_SEEDS=(28,79)
TRAILING_SEEDS=(44,48)
CORD_SEED=163
HAT_SEED=147
AERIAL_TEETH=7
BLADE_STEPS=(10,5)
MOTION_A=(.12,.36,.18,.29,.97,.81,.22,.05,.38,.62,.29,.19,.71,.37,.21,.16)
MOTION_B=(.34,.91,.41,.11,.4,.78,.21,.59,.97,.11,.37,.61,.28,.93,.53,.17)

def surfaces():
    def m(n,h,r=.54,met=0,g=8,b=.001,st=(1,1,1),wear=None,c=.1,v=.55,emit=None):
        M[n]=s._mat('EAST_'+n,h,r,met,g,b,st,wear,c,v,emit)
        return M[n]
    for i,h in enumerate(('#a68c76','#999680','#c2af90','#9d9e95','#827866')):
        p=s.plaster('EAST_masonry'+str(i),h)
        M['wall'+str(i)]=p
        craft.grime(p,amount=.91,height=.83,seed=SEED%100+i)
    for i,h in enumerate(('#646960','#979588','#777469','#554e40')):
        p=m('cast'+str(i),h,.61,0,4,.0024,(1,1,.67),'#534d43',.15,.65)
        craft.grime(p,amount=.84,height=.61,seed=i)
    for i,h in enumerate(('#634131',s.TEA,'#4f4235','#ab8460','#49372c','#795d47','#554D45')):
        p=m('wood'+str(i),h,.51,0,12,.00089,(3.6,3.6,.27),'#352e29',.12,.63)
        if i!=3: craft.grime(p,amount=.72,height=.42,seed=i)
    for i,h in enumerate(('#365a53','#455452','#697369','#854837','#699893','#384446','#455e66')):
        p=m('paint'+str(i),h,.44,0,6,.00069,(2,2,.42),'#b58c62',.29,.78)
        craft.grime(p,amount=.69,height=.53,seed=i)
    m('grey plank','#978a72',.6,0,9,.0016,(5,5,.27),'#574637',.21,.92)
    m('iron','#655d50',.397,.57,11,.00092,(1,1,1),'#b46740',.35,.72)
    m('rust','#884c30',.58,.39,22,.001,(1,1,.61),'#432922')
    m('zinc','#888679',.41,.57,17,.001,(1,1,.45),'#7c4731',.31,.84)
    m('tin',s.SLATE,.32,.52,9,.0006,(2,1,.54),'#9c5a3b',.39)
    m('soot','#2c2722',.77,0,6)
    m('rubber','#2b2622',.44,0,10)
    m('old brass','#d7b578',.29,.48,18,.00036,(1,1,1),'#664332',.31)
    m('brass','#a88a52',.37,.65,32,.0003,(1,1,1),'#615348')
    m('china','#e0d3b9',.3,0,21,.0002,c=.46)
    m('dirty','#625e51',.63,0,13,.002,(1,1,.8),'#84624a')
    m('cold','#314449',.2,.21,11,.0001,(1,1,.22),c=.67)
    m('replace','#65716b',.26,.12,13,.00032,(1,1,.23),c=.6)
    for i,(col,level) in enumerate(((WARM,.65),(COOL,.28),(WARM,.19),(COOL,.09))):
        m('EMIT_room'+str(i),'#6a6050',.27,.05,13,.0003,(1,1,.21),c=.37,emit=(col,level))
    for i,col in enumerate((WARM,COOL)):
        m('EMIT_opal'+str(i),s.RICE,.38,0,26,.0001,c=.2,emit=(col,2.5))
    M['road']=s.wet_stone('EAST_apron_')

class Batch:
    def __init__(self):
        self.p=[]; self.f=[]; self.idx=[]; self.slots={}; self.smooth=[]
    def add(self,mat,v,f,soft=False):
        k=len(self.p)
        self.p.extend(v)
        self.f.extend(tuple(i+k for i in face) for face in f)
        self.idx.extend([self.slots.setdefault(mat,len(self.slots))]*len(f))
        self.smooth.extend([soft]*len(f))
    def mesh(self,name,edge=0,pivot=(0,0,0)):
        pos=Vector(world(pivot))
        assert all(0<=v<len(self.p) for face in self.f for v in face),name
        me=bpy.data.meshes.new('EAST_'+name)
        me.from_pydata([Vector(world(p))-pos for p in self.p],[],[f[::-1] for f in self.f] if SIDE else self.f)
        for key in self.slots: me.materials.append(M[key])
        me.polygons.foreach_set('material_index',self.idx)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=s._obj(me.name,me,pos,s.ZERO,None,COL)
        if edge:
            mod=ob.modifiers.new('rubbed arris','BEVEL')
            mod.width=edge; mod.segments=1; mod.use_clamp_overlap=False
        return ob

def world(p):
    u,d,z=p
    return (base.LANE_X[1]+d,u,z) if SIDE else (u,d+base.WALL_Y,z)

def part(name,b=0):
    key=name,b
    if key not in GROUP: GROUP[key]=Batch()
    return GROUP[key]

def flush():
    for (n,b),g in GROUP.items():
        ob=g.mesh(('return_' if SIDE else 'street_')+n,b)
        if n=='bulbs': ob.visible_shadow=False
        if n in ('roofing','remnants'):
            ob.modifiers.new('edge','SOLIDIFY').thickness=.0024 if n=='roofing' else .0006
    GROUP.clear()

def box(n,m,u,d,z,w,l,h,b=0,rot=None):
    v=s._cuboid((u,d,z),(w,l,h))
    if rot:
        a=Euler(rot).to_matrix()
        v=[a@Vector(p)+Vector((u,d,z)) for p in s._cuboid(s.ZERO,(w,l,h))]
    part(n,b).add(m,v,s._FACES)

def block(n,m,a,b,d,e,z,t,r=.005):
    if min(b-a,e-d,t-z)>.00001:
        box(n,m,(a+b)/2,(d+e)/2,(z+t)/2,b-a,e-d,t-z,r)

def rod(n,m,p,q,r,N=7):
    a=Vector(p); b=Vector(q)
    vec=(b-a).normalized()
    x=vec.orthogonal().normalized()*r; y=vec.cross(x)
    v=[c+x*cos(tau*i/N)+y*sin(tau*i/N) for c in (a,b) for i in range(N)]
    f=[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)]
    part(n).add(m,v,f,True)
    part(n).add(m,[],[tuple(i-2*N for i in reversed(range(N))),tuple(i-N for i in range(N))])

def pipe(n,m,points,r=.008,N=6):
    for p,q in zip(points,points[1:]): rod(n,m,p,q,r,N)

def masonry(a,b,d,z,t,paint,holes):
    # Leave the reveals open. A dark partition sits inside each room.
    corner=(not SIDE and a==STREET[0])
    u=a+.046 if corner else a
    for x,w,lo,hi in sorted(holes):
        block('piers',paint,u,x-w/2,d,d+.27,z,t,.008)
        block('piers',paint,x-w/2,x+w/2,d,d+.27,z,lo,.007)
        block('piers',paint,x-w/2,x+w/2,d,d+.27,hi,t,.007)
        u=x+w/2
    block('piers',paint,u,b,d,d+.27,z,t,.008)
    block('partition','soot',a+.48 if corner else a,b,d+.71,d+.91,z,t)
    for x in ((b-.058,) if corner else (a+.058,b-.058)):
        box('returns',paint,x,d+.42,(z+t)/2,.114,.64,t-z,.006)

def transom(u,d,z,w,h):
    box('vent','wood4',u,d+.05,z+h/2,w,.046,h,.003)
    for i in range(N_LOUVRES):
        box('vent',R.choice(['wood0','wood2','wood5']),u,d,z+(i+.5)*h/N_LOUVRES,w-.04,.085,.75*h/N_LOUVRES,.002,(-.48,0,0))
    for x in (u-w*.47,u,u+w*.47):
        box('vent','wood2',x,d-.041,z+h/2,.034,.04,h,.002)

def stoop(a,b,y,d,z,t,i):
    # Recast front edge with broken noses, worn hollows and aggregate.
    x0=a+.037+.014*(i%5)
    x1=b-.081+.021*(i%3)
    outline=[(a,y+.077),(a+.013,y+.054),(x0-.011,y+.041),(x0,y+.015),
             (x0+.036,y+.002),(x0+.049,y),(x1-.019,y),(x1,y+.026),
             (b-.014,y+.036),(b,y+.075),(b,d),(a,d)]
    v=[(x,q,k) for k in (z,t) for x,q in outline]
    n=len(outline)
    part('nosing',.004).add('cast2' if not z else 'cast1',v,
              [tuple(reversed(range(n))),tuple(range(n,n+n))]+[(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)])
    for j in range(5):
        x=x0+.034+.013*j
        relief('spalls','dirty',torn(x,t-.015-.003*(j%2),.015,.016,.071,.42,8),y-.002-j*.00018,.012)
    if not z:
        block('mortar','cast3',a+.07,b-.07,y-.004,d,.0,.024,.003)

def chipped_post(x,e,i,paint,sgn):
    # A replacement bead, splintered along one arris down to the wood.
    y=e-.173; lo=.211; h=2.391
    start=5+i%3
    path=[]
    for j in range(32):
        z=lo+h*j/31
        r=.019
        if j in (start,start+1,19,28-i):
            path.extend(((x+r,y-.009,z-.022),(x-.001,y-.006,z-.008),(x+.005,y-.01,z+.023)))
        else: path.append((x+r,y-.009,z))
    verts=[(x-.019,y-.009,lo)]+path+[(x-.019,y-.009,lo+h)]
    n=len(verts)
    part('bead').add('wood5',verts+[(a,y+.015,z) for a,b,z in verts],
                     [tuple(range(n)),tuple(reversed(range(n,2*n)))]+[(j,j+n,(j+1)%n+n,(j+1)%n) for j in range(n)])
    for k in (start,start+1,19,28-i):
        z=lo+h*k/31
        relief('splinter','wood3',torn(x+.022,z,.023,.086,.021,.49,13),y+.009-.0003*k,.008)
    for z in (.462,1.06,1.98):
        box('keeps','iron',x,e-.19,z,.086,.019,.114,.004)
        for zz in (z-.032,z+.032):
            rod('fix','zinc',(x,e-.211,zz),(x,e-.193,zz),.009,6)
    if i<4:
        for z in (.701,1.835):
            xx=x-sgn*.047
            rod('hinge','iron',(xx,e-.192,z-.072),(xx,e-.192,z+.072),.014,10)
            rod('hinge','rust',(xx,e-.192,z+.042),(xx,e-.192,z+.053),.018,8)

def hardware(u,w,e,i):
    # Bolts, dissimilar timber repairs, two pulls and a loose chain or hasp.
    q=(-1)**i
    x=u+q*w*.243; z=[1.136,.514,1.925][i%3]
    box('mend','wood3' if i%3 else 'paint2',x,e-.121,z,w*.209,.024,.069,.003,(0,q*.078,0))
    for k in (-1,1):
        zz=z-.078*q*k*w*.08
        rod('bolts','iron',(x+w*.08*k,e-.141,zz),(x+w*.08*k,e-.119,zz),.008)
    box('mend','zinc',u-q*w*.361,e-.113,1.07,.048,.017,.105,.002,(0,-q*.081,0))
    for z in (1.042,1.098):
        rod('bolts','rust',(u-q*w*.361,e-.134,z),(u-q*w*.361,e-.11,z),.01)
    for k in (-1,1):
        x=u+k*.137
        box('furniture','iron',x,e-.104,1.065,.048,.018,.097,.004)
        rod('furniture','brass',(x,e-.143,1.06),(x,e-.106,1.06),.013,9)
        tube('furniture','brass' if i==0 else 'iron',[(x+.038*cos(j*tau/12),e-.143-.019*(1-sin(j*tau/12)),
                                    1.013+.056*sin(j*tau/12)) for j in range(13)],.0065,6)
    tube('furniture','iron',[(u+.008,e-.155,.995),(u+.008,e-.155,1.033),(u+.018,e-.155,1.044),
                      (u+.04,e-.155,1.044),(u+.052,e-.155,1.034),(u+.052,e-.155,.991)],.007,7)
    rod('furniture','soot',(u+.017,e-.181,.967),(u+.017,e-.167,.967),.009,7)
    if i in (0,3):
        for j in range(13):
            a=j/12
            x=u-.135+.27*a
            y=e-.178-.034*sin(pi*a); z=.969-.116*sin(pi*a)
            points=[]
            for k in range(9):
                dx=.019*cos(k*tau/8); dy=.012*sin(k*tau/8)
                ang=-.937*cos(pi*a)
                points.append((x+dx*cos(ang)-dy*sin(ang)*(j%2),y+dy*((j+1)%2),z+dx*sin(ang)+dy*cos(ang)*(j%2)))
            tube('chain','iron' if j%3 else 'zinc',points,.004,5)

def shutter_leaf(u,d,lo,hi,w,theta,paint,style):
    # Hinge at (u,d), turns out in negative depth. Sign of w controls hand.
    c=cos(theta); s0=sin(theta)
    sign=1 if w>0 else -1
    def leaf(m,x,y,z,a,b,h):
        box('foldback',m,u+x*c-y*s0,d+x*s0+y*c,z,a,b,h,min(.003,b*.15),(0,0,theta))
    h=hi-lo; z=(hi+lo)/2
    for x in (.028*sign,w-.028*sign):
        leaf(paint,x,0,z,.055,.05,h)
    for k in (lo+.051,lo+h*.462,hi-.051):
        leaf(paint,w/2,0,k,abs(w),.054,.103)
    for i in range(4):
        x=(w-.103*sign)*(i+.5)/4+sign*.052
        leaf('wood2' if i==1 and style else paint,x,.009,z,(abs(w)-.11)/4,.023,h-.09)
    for k in (lo+.142,hi-.161):
        leaf('iron',.081*sign,-.034,k,.17,.019,.036)
        rod('pintle','rust',(u,d,k-.056),(u,d,k+.056),.016,8)
        back=DEPTH[next(j for j,end in enumerate(LANE[1:]) if u<end)] if SIDE else 0
        if not (not SIDE and abs(u-7.29)<.01):
            rod('lug','iron',(u,d,k),(u,back+.104,k),.013,7)
    if style==1:
        for i in range(8):
            leaf('wood2',w/2,-.028,z+.053+i*.084,abs(w)-.066,.031,.036)
    if style==2:
        for j in range(5):
            leaf('wood3',w*.33,-.031,lo+.26+j*.226,.018,.018,.112)

def joinery():
    if SIDE:
        shutter_leaf(8.871,.457,1.042,2.361,-.481,.81,'paint2',1)
        shutter_leaf(10.124,.091,.813,2.237,.464,-.091,'wood1',1)
        shutter_leaf(5.466,.232,4.319,5.599,-.319,.412,'wood5',0)
        shutter_leaf(18.991,.285,.948,2.17,-.399,.627,'paint0',1)
        shutter_leaf(7.227,.49,.178,2.192,-.431,.784,'paint1',2)
    else:
        shutter_leaf(7.43,-.146,.182,2.212,-.368,1.18,'paint2',0)
        shutter_leaf(7.29,-.486,.182,2.212,-.361,-1.017,'paint0',2)
        shutter_leaf(6.571,-.209,3.783,5.511,.39,-.75,'paint1',1)
        shutter_leaf(9.474,-.144,.192,2.181,-.426,.788,'wood1',0)
    flush()


def door(u,w,d,i):
    paint=['paint0','wood0','paint6','paint3','wood1','paint2','paint5','wood4'][i]
    e=d+(.141 if SIDE else .071)
    lip=(.019 if SIDE else -.31)
    stoop(u-w/2-.09,u+w/2+.09,lip,e+.13,.0,.106,i)
    stoop(u-w/2-.04,u+w/2+.04,lip+.115,e+.1,.106,.17,i)
    for j in (-1,1):
        x=u+j*(w/2-.051)
        box('jamb',paint,x,e-.07,1.39,.109,.185,2.46,.004)
        chipped_post(x,e,i,paint,j)
    transom(u,e,2.225,w-.15,.4)
    for z in (.204,2.219,2.629):
        box('jamb',paint,u,e-.06,z,w,.183,.085,.004)
    qty=N_PANEL[int(SIDE)]
    pitch=(w-.2)/qty
    for j in range(qty):
        x=u+(j+.5-qty*.5)*pitch
        colour=R.choice([paint]*5+['wood2','paint1']) if j!=2 else 'wood5'
        if i==0 and j in (1,3,6,7,9,10):
            colour={1:'grey plank',3:'wood5',6:'paint6',7:'paint2',9:'grey plank',10:'paint0'}[j]
        ang=R.uniform(-.024,.024)+(.32*(-1)**j if not SIDE else 0.)
        y=e+R.uniform(-.009,.009)
        box('shutters',colour,x,y,1.215,pitch/cos(ang)-.003,.047,1.934,.003,(0,0,ang))
        box('shutters',colour,x-.36*pitch,y-.027-.36*pitch*math.tan(ang),1.215,.019,.017,1.92,.002,(0,0,ang))
    for z in (.45,1.07,1.99):
        box('straps','wood5' if i==0 else 'wood2',u,e-.079,z,w-.14,.053,.083,.003)
        for j in range(qty):
            x=u+(j+.5-qty*.5)*pitch
            rod('rivets','iron',(x,e-.105,z),(x,e-.113,z),.009)
    box('hasp','rust',u,e-.121,1.036,.208,.021,.061,.004)
    box('hasp','old brass',u+.026,e-.155,.961,.074,.039,.082,.006,(0,.19,0))

    hardware(u,w,e,i)

def window(u,w,d,lo,hi,light,style):
    h=hi-lo; z=(hi+lo)*.5
    p=['paint2','wood2','paint0','paint3','paint5'][style%5]
    e=d+.066
    box('sills','cast1',u,d-.043,lo-.041,w+.22,.234,.094,.007)
    box('sills','cast2',u,d-.035,hi+.038,w+.165,.193,.09,.006)
    cols=4 if w>=1.55 else 3
    for j in range(cols+1):
        x=u+(j/cols-.5)*w
        box('frames',p,x,e,z,.059,.102,h,.003)
        if j==cols: break
        for k in range(3):
            m='cold' if light<0 else 'EMIT_room'+str(light)
            if R.random()<.11: m='replace'
            if SIDE and 3.4<u<4.6 and lo<5:
                m='rain glass'
            if not SIDE and 5.2<u<5.7 and lo<5:
                m='rain glass'
            if m=='rain glass' and SIDE and lo<2.:
                m={(0,1):'green',(2,0):'smoke',(3,0):'green',(2,2):'green',(1,2):'smoke'}.get((j,k),m)
            if m=='rain glass' and lo>2 and (j,k) in ((0,0),(2,1)):
                m='green' if SIDE else 'smoke'
            box('glass',m,x+w/(2*cols),e+.009,lo+(k+.5)*h/3,w/cols-.03,.006,h/3-.021,.001)
    for j in range(4):
        box('frames',p,u,e-.008,lo+j*h/3,w,.098,.047,.003)
    for x in (u-w*.5,u+w*.5):
        for zz in (lo+.145,hi-.145):
            box('cages','iron',x,d-.081,zz,.022,.188,.032,.002)
    for zz in (lo+.145,hi-.145,lo+h*.44):
        box('cages','iron',u,d-.17,zz,w+.063,.025,.034,.002)
    bars=int(w/.143)
    for j in range(bars+1):
        x=u+(j/bars-.5)*w+R.uniform(-.004,.004)
        drift=R.uniform(-.012,.012)
        if SIDE and u==4.19 and j in (2,4,6):
            delta=.023 if j!=6 else -.019
            tube('bars','iron',[(x,d-.16,lo+.025),(x,d-.16,1.387),(x+delta,d-.18,1.667),
                    (x+.004,d-.16,1.963),(x+drift,d-.16,hi-.03)],.0104,8)
        elif SIDE and u==4.19 and j==5:
            # Shortened member above the little wicket.
            rod('bars','iron',(x,d-.16,1.535),(x+drift,d-.16,hi-.03),.01)
        else:
            rod('bars','iron',(x,d-.16,lo+.025),(x+drift,d-.16,hi-.03),.01)

def balcony(a,b,d,z,i):
    x=(a+b)/2; w=b-a-.12
    lip=.051 if SIDE else -.904
    block('balconies','cast2',a+.035,b-.035,lip,d+.22,z-.145,z,.008)
    box('trim','cast1',x,lip+.009,z-.038,w+.044,.074,.066,.006)
    y=lip+(.14 if SIDE else .072)
    for zz in (z+.106,z+.837,z+.942):
        box('rail','iron',x,y,zz,w,.041,.042,.003)
    for j in range(N_RAIL+1):
        xx=x+(w-.078)*(j/N_RAIL-.5)
        box('rail','iron',xx,y,z+.466,.035,.035,.94,.002)
        if j<N_RAIL:
            xx+=(w-.078)/N_RAIL*.5
            rod('spindles','iron',(xx,y,z+.1),(xx,y,z+.85),.011)
    for xx in (a+.105,b-.105):
        box('rail','iron',xx,(y+d)/2,z+.941,.041,d-y,.045,.002)
        box('support','cast0',xx,(y+d)/2,z-.206,.162,d-y,.15,.007)

def hood(u,w,d,z,reach):
    n=int(w/.102)*8
    if (SIDE and u<5) or (not SIDE and u<7): roof_fixings(u,w,d,z,reach,n)
    v=[];f=[]
    for j in range(n+1):
        x=u+w*(j/n-.5)
        zz=z+.016*cos(j*tau/8)
        v.extend([(x,d-reach,zz-reach*.228-.023*cos(pi*(j/n-.5))),(x,d+.01,zz)])
        if j: f.append((2*j-2,2*j,2*j+1,2*j-1))
    part('roofing').add('tin',v,f,True)
    for j in (-1,0,1):
        x=u+j*w*.448
        rod('braces','iron',(x,d,z-.38),(x,d-reach*.83,z-.228*reach*.83-.056),.017)
        box('braces','iron',x,d-.025,z-.225,.051,.06,.445,.003)
        box('braces','wood2',x,d-reach*.5,z-.114*reach-.053,.057,reach*1.035,.054,.003,(.225,0,0))
    box('eaves','rust',u,d-reach+.044,z-.228*reach-.045,w,.033,.048,.002)

def practical(i):
    u,d,z,w=LIGHTS[i]
    shade(i)
    data=bpy.data.lights.new('EAST_LAMP_'+('landing5500' if i else 'parlour3200'),'POINT')
    data.energy=w; data.color=COOL if i else WARM; data.shadow_soft_size=.12
    s._obj(data.name,data,world((u,d-.019,z-.061)),s.ZERO,None,COL)

def upper(a,b,d,z,t,i):
    if SIDE and i==2: d+=.202
    m='wall'+str(i%5)
    for k,(lo,hi) in enumerate(((z,min(t,base.UPPER_Z[2]+SLABS[i%5])),(base.UPPER_Z[2]+SLABS[i%5],t))):
        if hi-lo<1.9:
            if hi>lo: block('attic',m,a,b,d,d+.7,lo,hi)
            continue
        n=2 if b-a>3.8 or not SIDE else 1
        holes=[]
        for j in range(n):
            x=a+(j+.5)*(b-a)/n; w=(b-a)/n*(.59 if n==1 else .697)
            holes.append((x,w,lo+.42,lo+min(2.32,hi-lo-.25)))
        masonry(a,b,d,lo,hi,m,holes)
        for j,(x,w,sill,top) in enumerate(holes):
            glow=([[-1,2],[3],[-1,1],[2],[-1,3]][i%5][j] if SIDE else [[2,-1],[-1,3],[-1,-1]][i][j])
            window(x,w,d,sill,top,glow if not k else -1,j+i+k)
        if not k: balcony(a,b,d,lo,i)
        if not k and SIDE: transom((a+b)*.5,d-.027,lo+2.39,min(b-a-1,1.55),.326)
    block('coping','cast0',a+.05 if not SIDE and a==STREET[0] else a,b,d-.11,d+.701,t,t+.137)
    block('coping','cast2',a+.05 if not SIDE and a==STREET[0] else a,b,d-.02,d+.17,t+.137,t+.34)
    if i%2:
        for j in range(9):
            x=a+(j+.5)*(b-a)/9
            box('roofline','cast2',x,d+.071,t+.442,.17,.184,.21,.007)
        box('roofline','cast1',(a+b)*.5,d+.076,t+.564,b-a,.264,.063,.004)
    else:
        for j in range(24):
            x=a+(j+.5)*(b-a)/24
            rod('coping','cast0',(x,d-.057,t+.366),(x,d+.23,t+.364),.059,9)
    if SIDE and i in (1,3):
        service_mast(a,b,d,t,i)
        x=a+1.14
        rod('aerial','zinc',(x,d+.121,t+.38),(x,d+.121,t+2.027),.023)
        rod('aerial','iron',(x-.83,d+.121,t+1.92),(x+.83,d+.121,t+1.92),.019)
        for j in range(AERIAL_TEETH):
            rod('aerial','zinc',(x+.23*(j-3),d-.23,t+1.924),(x+.23*(j-3),d+.44,t+1.924),.01)

def worn_shutter():
    # Repeated contact at the lock leaves bright grain through the oxide.
    a,b=STREET[:2]
    u=(a+b)/2+.074
    pitch=(b-a-.774-.2)/N_PANEL[0]
    for i in range(166):
        j=R.choice((1,3,4,5,6,7,8,9,10))
        off=R.uniform(-.24,.39)*pitch
        x=u+(j-6)*pitch+off
        zz=R.choice((.339,.527,.937,1.163,1.163,1.56,1.835))+R.uniform(-.088,.102)
        h=R.uniform(.016,.146); w=R.uniform(.007,.035)
        if i%3: w*=.43
        # Fit the splinters to the actual tipped face.
        planks=GROUP[('shutters',.003)].p
        end=planks[j*8]; start=planks[j*8+1]
        path=torn(x,zz,w,h,.034,.357,9)
        verts=[(px,end[1]+(px-end[0])*(start[1]-end[1])/(start[0]-end[0])-.0015-i*.00001,pz) for px,pz in path]
        part('scuffs').add(R.choice(('wood5','wood2','wood3','paint2')),verts,[tuple(range(9))])
    for i in range(14):
        x=u+R.uniform(-.3,.28)
        relief('lock scars',R.choice(('wood3','wood5','iron','rust')),torn(x,1.07+R.uniform(-.027,.02),.039,.012,.03,.28,9),-.037-.0001*i,.004)


def street():
    apron()
    for i,(a,b) in enumerate(zip(STREET,STREET[1:])):
        z=base.UPPER_Z[1]+SLABS[i]
        u=(a+b)/2+.074; w=b-a-.774
        masonry(a,b,0,0,z,'wall'+str(i),[(u,w,.17,2.63)])
        door(u,w,0,i)
        hood(u-.05,w+.47,0,2.924,.974)
        upper(a,b,0,z,TOPS[i],i)
    old=R.getstate()
    worn_shutter()
    R.setstate(old)
    flush()

def lane():
    for i,(a,b) in enumerate(zip(LANE,LANE[1:])):
        d=DEPTH[i]; z=base.UPPER_Z[1]+SLABS[i]
        x,w=DOORS[i]
        u,l,lo,hi,lit=WINDOWS[i]
        paint='wall'+str(i)
        block('infill','road',a,b,.001,d+.32,-.05,0)
        if not i:
            block('corner',paint,.269,a+.124,.046,d+.18,.001,TOPS[0])
            block('foot','road',.001,a,.001,d+.32,-.05,0)
        elif d!=DEPTH[i-1]:
            block('corner',paint,a-.057,a+.05,min(d,DEPTH[i-1])+.002,max(d,DEPTH[i-1])+.19,0,min(TOPS[i],TOPS[i-1]))
        masonry(a,b,d,0,z,paint,[(x,w,.17,2.63),(u,l,lo,hi)])
        door(x,w,d,i+3)
        window(u,l,d,lo,hi,lit,i)
        hood(x,w+.372,d,2.8,d-.04)
        if not i: hood(u,l+.315,d,2.766,d-.019)
        upper(a,b,d,z,TOPS[i],i)
    for i in range(2): practical(i)
    flush()


# Flexible furnishings. The two shape keys stand for the heavy part of
# the swing and a travelling kink. All pins are fixed in both poses.
def dyed(m,i):
    # Worn hand-block print under a rough quilt stitch. Rest coordinates in
    # the cloth are interpolated along with the folds even on the solid hem.
    nt=m.node_tree; new=nt.nodes.new; link=nt.links.new
    attr=new('ShaderNodeAttribute'); attr.attribute_name='warp_weft'
    sep=new('ShaderNodeSeparateXYZ'); link(attr.outputs['Vector'],sep.inputs[0])
    def op(o,a,b=None): return craft._math(nt,o,a,b)
    def stitch(x): return op('POWER',op('ABSOLUTE',op('SINE',op('MULTIPLY',x,pi*8.66))),32)
    x,y=sep.outputs['X'],sep.outputs['Y']
    lines=op('MAXIMUM',stitch(op('ADD',x,y)),stitch(op('SUBTRACT',x,y)))
    p=craft.principled(m)
    bump=new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.0039
    bump.inputs['Strength'].default_value=.68
    bump.invert=True
    link(lines,bump.inputs['Height'])
    link(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    link(bump.outputs[0],p.inputs['Normal'])
    base=p.inputs['Base Color']
    src=craft._source(nt,base)
    thread=(.11,.081,.06) if i in (0,4) else (.58,.396,.246)
    weft=craft._mix_color(nt,op('MULTIPLY',lines,.22),src,thread)
    if i in (0,1,4):
        # Five-lobed mustard or madder print, a worn centre and dark eye.
        def fold(t): return op('SUBTRACT',op('FRACT',op('MULTIPLY',t,6.28)),.5)
        fx=fold(op('ADD',x,op('MULTIPLY',.069,op('FLOOR',op('MULTIPLY',y,6.28)))))
        fy=fold(y)
        radius=op('SQRT',op('ADD',op('MULTIPLY',fx,fx),op('MULTIPLY',fy,fy)))
        angle=op('ARCTAN2',fy,fx)
        edge=op('ADD',.137,op('MULTIPLY',.062,op('SINE',op('MULTIPLY',angle,5))))
        flower=op('SUBTRACT',op('LESS_THAN',radius,edge),op('LESS_THAN',radius,.054))
        ink=s.linear(('#7b5534','#a0a7a4','#a34638')[i if i<2 else 2])
        weft=craft._mix_color(nt,op('MULTIPLY',flower,.47),weft,ink)
    link(weft,base)

def tassels(g,pts,nx,ny,idx):
    # Doubled stitch just below the stripes. Water has pulled a few of the
    # cut loops out of the edging. Shared shape keys keep each strand pinned.
    for row in (ny-3,ny-1):
        for i in range(nx):
            k=row*(nx+1)+i
            a=Vector(pts[k])+Vector((0,-.004,0))
            b=Vector(pts[k+1])+Vector((0,-.004,0))
            v=[a.lerp(b,t)+Vector((0,0,h)) for t in (.1,.66) for h in (-.0022,.0022)]
            g.add('stitch',v,[(0,2,3,1)])
    if idx in (0,4):
        for j in range(49):
            k=ny*(nx+1)+int(j/49*nx)
            p=Vector(pts[k]).lerp(Vector(pts[k+1]),(j/49*nx)%1)
            length=.035+.014*sin(j*2.6)+.053*(j in (6,7,21,36))
            v=[p+Vector((.011*t*cos(j*1.6)+offset,-.007*sin(pi*t+j),-length*t)) for t in (0,.54,1) for offset in (-.003,.003)]
            g.add('stitch' if j%4 else 'cloth5',v,[(0,2,3,1),(2,4,5,3)],True)


def fabrics():
    for i,h in enumerate(('#a2784e','#7a5336','#9f683b','#bd9864','#896036','#6f5740')):
        M['reed'+str(i)]=s._mat('EAST_split cane',h,.58,.0,26,.00032,(1,1,8),var=.5)
    for i,h in enumerate(('#b6a689','#3c485e','#804339','#637264','#aea68b','#7a6155')):
        p=s._mat('EAST_faded cotton',h,.83,grain=13,depth=.00033,stretch=(1,1,.63),wear='#938368',var=.38)
        craft.principled(p).inputs['Sheen Weight'].default_value=.21
        M['cloth'+str(i)]=p
        dyed(p,i)
    M['tie']=s._mat('EAST_hemp','#593f29',.75,grain=58,depth=.0003,var=.56)
    M['stitch']=s._mat('EAST_basting','#cab282',.72,grain=26,depth=.0003,var=.64)

def flex(g,title,pivot,pose,amp,phase=0,skin=0):
    ob=g.mesh(title,pivot=pivot)
    if skin:
        m=ob.modifiers.new('turned seam','SOLIDIFY')
        m.thickness=skin; m.offset=0.
    orig=ob.shape_key_add(name='Drape')
    for j in (0,1):
        k=ob.shape_key_add(name=('Lift','Ripple')[j])
        for p,v,q in zip(g.p,k.data,orig.data):
            v.co=q.co+Vector(world(pose(*p,j)))-Vector(world(p))
        for i,val in enumerate((MOTION_A,MOTION_B)[j]):
            k.value=amp*val
            k.keyframe_insert('value',frame=-21+phase+i*(12 if not j else 11)+j*3)
    return ob

def blind(u,d,z,w,h,idx):
    # Bound split bamboo, no loose edge above the fixed rail.
    # First two catch the stronger gust at the opening of the lane.
    g=Batch()
    def pt(x,t,off=0):
        ripple=.018*sin(8*x+3.1*t)+.007*cos(14*x-4*t)
        return (u+w*x,d+t*(.04+ripple)+off,z-h*t+t*(.042*x+.018*x*x+.009*cos(x*6)))
    row=max(12,int(h/BLIND_PITCH))
    div=15 if idx in (7,0,2) else (10 if idx<3 else 5)
    wear=random.Random(2308+idx)
    for j in range(row):
        x0=R.uniform(-.503,-.495)
        x1=R.uniform(.497,.505)
        if j==row-5 and idx%2: x1=.38
        if idx in (0,7) and j in (10,13,row-7): x1-=.085
        t=j/row
        if idx in (0,2,7):
            x0+=wear.uniform(-.009,.009)
            x1+=wear.uniform(-.009,.009)
            if j in (11,13,14): x0+=wear.uniform(.058,.24)
            if j in (row-4,row-6): x1-=wear.uniform(.055,.149)
        v=[]
        for i in range(div+1):
            f=i/div
            angle=.19*sin(2*pi*f+j*.297)+.118*sin(4*pi*f+idx+j*.17)
            split=max(0,.19-f)*.87 if j in (10,12,15) else 0
            for dt in (0,.85+.08*sin(j*17.3)):
                v.append(pt(x0+(x1-x0)*f+wear.uniform(-.002,.002),
                            t+(dt+angle+wear.uniform(-.052,.052))/row+split*.119,
                            wear.uniform(-.002,.002)+dt*.003+split*.061))
        g.add('reed'+str(R.choice((0,0,1,2,3,4,5) if idx%2 else (0,2,3,4,3))),v,
              [(k,k+1,k+3,k+2) for k in range(0,div*2,2)],True)
    # Vertical pairs of binding threads, broken slat, weighted hem.
    for x in BLIND_CORDS:
        for dx in (0,.009):
            v=[pt(x+dx+dw,k/16,-.006+.001*(-1)**k) for k in range(17) for dw in (-.0028/w,.0028/w)]
            g.add('tie' if dx==0 else 'stitch',v,[(i,i+2,i+3,i+1) for i in range(0,32,2)],True)
    for t,rad,m in ((0,.035,'wood2'),(1,.026,'reed2')):
        v=[(x,y+rad*cos(i*tau/9),zz+rad*sin(i*tau/9)) for j in range(11)
            for x,y,zz in [pt((j/10-.5)*1.058,t)] for i in range(9)]
        f=[(j*9+i,j*9+(i+1)%9,j*9+9+(i+1)%9,j*9+9+i) for j in range(10) for i in range(9)]
        g.add(m,v,f,True)
    if idx in (0,2,7):
        # Slips of newer cane lie over the damaged slats. Binding darkens at
        # the rolled foot where the runoff collects.
        for x1,x2,l,m in ((-.48,-.226,11,'reed3'),(-.312,-.044,13,'reed0'),(.179,.482,row-5,'reed3')):
            v=[pt(x1+(x2-x1)*i/6,(l+i*.051+q)/row,-.011) for i in range(7) for q in (-.08,.76)]
            g.add(m,v,[(i,i+1,i+3,i+2) for i in range(0,12,2)],True)
        for x in BLIND_CORDS:
            for dx in (-.003,.004,.009):
                v=[]
                for i in range(13):
                    th=tau*i/12
                    a,b,c=pt(x+dx,1)
                    for q in (-1,1):
                        v.append((a+q*.003+.002*sin(th),b+.028*cos(th),c+.028*sin(th)))
                g.add('tie' if dx!=.004 else 'stitch',v,[(k,k+1,k+3,k+2) for k in range(0,24,2)],True)
        for x,ht in ((-.259,.107),(.299,.406),(.45,.075)):
            for j in range(2):
                v=[]
                for k in range(10):
                    t=k/9
                    xx,y,zz=pt(x+.007*j,1)
                    for q in (-1,1):
                        v.append((xx+.018*sin(t*5+j)*t+q*.0033,y-.026+.008*cos(4*t+j),zz-ht*t*(1-j*.39)))
                g.add('stitch' if not j else 'tie',v,[(k,k+1,k+3,k+2) for k in range(0,18,2)],True)
    hanging_details(u,d,z,w,h,idx)
    for sign in (-1,1):
        x=u+w*sign*.41
        box('pegs','wood3',x,d,z+.043,.029,.055,.11,.003,(0,.16*sign,0))
        rod('pegs','iron',(x,d-.044,z+.043),(x,d+.045,z+.043),.008)
        if z>3:
            rod('outriggers','iron',(x,d,z),(x,DEPTH[idx-2]+(.202 if idx==4 else 0) if SIDE else 0,z+.038),.014)
        else:
            rod('pegs','iron',(x,d,z),(x,d,z+.103),.01)
    def pose(x,y,a,j):
        drop=max(0,z-a-h-.046)
        t=min(1,max(0,(z-a)/h)); q=(x-u)/w
        x+=drop*(.351 if j else -.219)
        y+=drop*(.213 if j else .056)
        a+=drop*.035
        if j==0: return (x+.047*t,y+t*((.328 if idx==7 else .238)+.024*sin(t*pi)+.061*q),a+t*((.092 if idx==7 else .041)+.048*q))
        return (x-.013*t,y+.058*t*sin(3*q+4*t)-.015*t,a+.014*t*sin(2*q+t))
    flex(g,'blind_'+str(idx),(u,d,z),pose,1 if idx<2 else (.94 if idx==7 else .42),idx*3%10,.0024)

def quilt(u,d,z,w,h,idx):
    g=Batch()
    # Short inner return over rail, damp body hanging outside.
    def pt(x,t):
        if t<0:
            # Behind edge, tangent, crown. Keep the inner skirt out of
            # the window grille, especially on the alley balconies.
            drape={-.29:(.043,-.069),-.21:(.04,.006),-.134:(.032,.044),-.07:(-.004,.052)}
            y,zz=drape[t]
            return (u+x*w,d+y+.003*sin(15*x),z+zz-.006*sin(7*x+idx))
        k=max(0,t)
        fall=h*k*(1+.089*x+.038*sin(11*x+idx)+.056*cos(6*x))
        pleat=.024*sin(13*x+idx+1.3*k)+.009*cos(27*x+3*k)+.008*sin(55*x+k)
        pleat+=.004*sin(28*k+21*x)*sin(28*k-21*x)
        # Looser pleats at the two unsupported corners. The top stays pinned.
        pleat+=.028*sin(40*x+1.71*k+.62*cos(x*14)+idx)*(.4+.6*k)
        if not SIDE:
            pleat*=1.27
            fall+=k*(.046*sin(9*x-.6)+.032*cos(x*17))-.14*(2*x)**8*k*k
        else: fall+=.033*k*sin(12*x+idx)
        return (u+x*w+.061*k*k,d-.047-.053*sin(1.55*k)+pleat*(.19+.75*k)-min(0,t)*.47,
                z+.049-fall-.017*sin(7*x+idx)+min(0,t)*.593)
    nx=49 if idx in (0,1,4) else 31; ny=24
    pts=[pt(i/nx-.5,t) for t in [-.29,-.21,-.134,-.07,0]+[j/(ny-4) for j in range(1,ny-3)] for i in range(nx+1)]
    g.p.extend(pts)
    for j in range(ny):
        for i in range(nx):
            k=j*(nx+1)+i
            m=idx
            if j in (ny-1,ny-4) or i in (1,nx-2): m=(idx+1)%5
            if (i+idx*4)%19<5 and 8+idx<=j<12+idx: m=(idx+3)%5
            if idx in (0,2,4) and j in (ny-6,ny-8): m=5
            g.f.append((k,k+nx+1,k+nx+2,k+1))
            g.idx.append(g.slots.setdefault('cloth'+str(m),len(g.slots)))
            g.smooth.append(True)
    tassels(g,pts,nx,ny,idx)
    for q in (-.34,.409):
        x=u+w*q
        box('pegs','wood3',x,d-.035,z+.043,.022,.043,.132,.003,(.21,-.17,0))
        rod('pegs','zinc',(x-.018,d-.043,z+.061),(x+.018,d-.043,z+.061),.008)
        # The clamps straddle the folded crown and the top bar.
        for sign in (-1,1):
            box('peg jaws','wood3' if q<0 else 'paint3',x,d+sign*.059,z+.041,.027,.022,.147,.003,(-sign*.205,-.17,0))
        strand('spring','zinc',[(x-.017,d-.067,z+.026),(x-.017,d-.071,z+.069),(x-.016,d-.017,z+.077),(x-.015,d+.052,z+.069)],.004)
    def pose(x,y,a,j):
        q=(x-u)/w; t=max(0,(z-a)/h) if y<d else 0
        if j==0: return (x+.114*t*t,y+(.033-.026*cos(q*13))*t*t*(1-q),a+.066*t*t*(q+.5))

        return (x-.042*t,y+.043*t*sin(q*14+3*t),a+.031*t*sin(9*q+t))
    ob=flex(g,'coverlet_'+str(idx),(u,d,z),pose,.87,idx*2,.004)
    coords=ob.data.attributes.new('warp_weft','FLOAT_VECTOR','POINT')
    for k,v in enumerate(coords.data):
        v.vector=(w*(k%(nx+1))/nx,h*(k//(nx+1))/ny,0)

def glazing():
    # Thin wet sash, single transparent lobe and bead-smeared sky on the outside.
    m=M['rain glass']=s._mat('EAST_old float glass','#425358',.19,.14,19,.00046,(2,2,.53),coat=.86)
    nt=m.node_tree; new=nt.nodes.new; link=nt.links.new
    p=craft.principled(m)
    clear=new('ShaderNodeBsdfTransparent')
    clear.inputs[0].default_value=(.96,.99,.91,1)
    mix=new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.76
    link(p.outputs[0],mix.inputs[1]); link(clear.outputs[0],mix.inputs[2])
    link(mix.outputs[0],next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
    rain_scars(m)
    for name,tint in (('smoke',(.843,.913,.951,1.)),('green',(.831,.992,.822,1.))):
        glass=M[name]=m.copy()
        glass.name='EAST_replacement '+name
        next(q for q in glass.node_tree.nodes if q.type=='BSDF_TRANSPARENT').inputs[0].default_value=tint

    # Pattern of light and dark threads projected onto folded gauze.
    for i in range(3):
        col=(1,.52,.218) if not i else (.97,.56,.23)
        m=M['gauze'+str(i)]=s._mat('EAST_EMIT_gauze'+str(i),'#ac8767',.81,grain=14,depth=.00034,
                                      stretch=(1.4,1.4,.26),var=.65,emit=(col,.81 if not i else .29))
        nt=m.node_tree; new=nt.nodes.new; link=nt.links.new
        p=craft.principled(m); normal=new('ShaderNodeNewGeometry')
        dot=new('ShaderNodeVectorMath'); dot.operation='DOT_PRODUCT'
        link(normal.outputs['Normal'],dot.inputs[0]); dot.inputs[1].default_value=(-.34,.944,.11) if i<2 else (.885,-.44,.11)
        rem=new('ShaderNodeMapRange')
        link(dot.outputs['Value'],rem.inputs[0])
        rem.inputs[1].default_value=-.51; rem.inputs[2].default_value=.569
        rem.inputs[3].default_value=.064; rem.inputs[4].default_value=1.27
        rgb=new('ShaderNodeVectorMath'); rgb.operation='SCALE'; rgb.inputs[0].default_value=col
        threads=new('ShaderNodeAttribute'); threads.attribute_name='lace'
        tone=new('ShaderNodeMath'); tone.operation='MULTIPLY_ADD'
        link(rem.outputs[0],tone.inputs[0]); link(threads.outputs['Fac'],tone.inputs[1]); tone.inputs[2].default_value=.072
        link(tone.outputs[0],rgb.inputs['Scale'])
        link(rgb.outputs[0],p.inputs['Emission Color'])
        sock=p.inputs['Emission Strength']
        for frame,l in ((-6,.7),(9,.67),(24,.785),(42,.946),(59,.82),(68,.735),(72,.784),(82,.61),(108,.745),(133,.68)):
            change=(l, .73+.87*(l-.71)+.104*sin(.047*frame), .696-.49*(l-.68)+.096*cos(frame*.051))[i]
            sock.default_value=change*(1.46,.92,.772)[i]
            sock.keyframe_insert('default_value',frame=frame+i*4)

def curtain(u,d,lo,hi,w,idx):
    g=Batch(); h=hi-lo
    nx,ny=78,15
    def pt(t,q):
        wave=49*t+.65*sin(13*t)+.61*sin(4.3*q+3*t+idx)
        return (u+w*(t-.5)+q*.021*sin(8*t),d+.047*sin(wave)+.011*cos(wave*2.03)+(.196 if idx<2 else .088)*(max(0,1-6*min(t,1-t))**2),
                hi-q*h+.029*q*sin(21*t+idx))
    v=[pt(i/nx,j/ny) for j in range(ny+1) for i in range(nx+1)]
    f=[(k,k+nx+1,k+nx+2,k+1) for j in range(ny) for i in range(nx) for k in [j*(nx+1)+i]]
    g.add('gauze'+str(idx),v,f,True)
    def pose(x,y,a,j):
        q=max(0,(hi-a)/h); t=(x-u)/w
        if j==0: return (x+.19*q*(.66+t),y+.031*q*cos(5*t+3*q),a+.018*q)
        return (x-.097*q*sin(q*3+t*2),y+.025*q*sin(9*t-q*4),a+.023*q*sin(7*t))
    obj=flex(g,'curtain_'+str(idx),(u,d,hi),pose,1,idx*5)
    attr=obj.data.attributes.new('lace','FLOAT','POINT')
    for k,item in enumerate(attr.data):
        row,col=divmod(k,nx+1)
        t=col/nx; q=row/ny
        phase=49*t+.65*sin(13*t)+.61*sin(4.3*q+3*t+idx)
        item.value=(.34+.57*(.5+.5*sin(phase+1.9))+.173*sin(phase*1.81+.27))*(.48+.56*sin(q*2.82+.384))
        # Tungsten glow stronger towards the table lamp behind the left curtain.
        pool=math.exp(-((t-(.63 if not idx else .36))**2*13+(q-.40)**2*7))
        item.value*=.27+.97*pool+.14*sin(8*t+idx+5*q)**2
        if q>.77 and idx==0: item.value*=.55
        if col%19 in (5,6): item.value*=.71

    box('interior','EMIT_room'+str(0 if idx==0 else 2),u+.42,d+.294,(hi+lo)/2,w+.86,.056,h+.17)

def hangings():
    if SIDE:
        blind(1.657,.099,2.535,1.29,1.07,0)
        blind(6.395,.20,2.516,.82,.64,1)
        for i,(a,b,z) in enumerate(zip(LANE,LANE[1:],SLABS)):
            blind(a+(.97 if i==0 else 1.22),(.086 if i in (0,2) else .108),z+5.581,1.12 if i==0 else 1.46,UPPER_BLINDS[i],i+2)
        for i,(u,w,h) in enumerate(QUILTS):
            z=base.UPPER_Z[1]+SLABS[0 if i<2 else i-1]+.943
            quilt(u,.191,z,w,h,i)
        curtain(4.225,.658,.81,2.434,1.925,0)
        curtain(4.43,.655,3.66,5.706,1.898,1)
    else:
        blind(5.88,-.815,2.595,1.53,.69,7)
        blind(10.22,-.776,2.595,1.762,1.26,8)
        quilt(5.52,-.832,base.UPPER_Z[1]+.943,.98,.83,4)
    flush()



# Pipework and the late additions to the original wiring.
def turn(n,m,p,profile,steps=12,axis=(0,0,1),warp=0):
    if p[0]>(5.7 if SIDE else 7.3):
        steps=max(6,int(steps*.71))
    a=Vector(axis).normalized()
    x=a.orthogonal().normalized()
    y=a.cross(x)
    ring=[x*cos(i*tau/steps)+y*sin(i*tau/steps) for i in range(steps)]
    v=[]; f=[]
    for j,(r,z) in enumerate(profile):
        for i,k in enumerate(ring):
            v.append(Vector(p)+k*(max(r,.0001)*(1+warp*(.45*sin(5*i*tau/steps)+.63*cos(3*i*tau/steps+z*12))))+a*z)
            if j:
                l=(j-1)*steps+i; t=(j-1)*steps+(i+1)%steps
                f.append((l,t,t+steps,l+steps))
    part(n).add(m,v,f,True)

CORDS={}
CLAMPS=[]
def strand(n,m,path,r=.004):
    tag=('return_' if SIDE else 'street_')+n
    key=tag,m
    if key not in CORDS:
        cv=bpy.data.curves.new('EAST_'+tag,'CURVE')
        cv.dimensions='3D'
        cv.resolution_u=1
        cv.bevel_depth=.005
        cv.bevel_resolution=0
        cv.use_fill_caps=True
        cv.materials.append(M[m])
        CORDS[key]=cv
        s._obj(cv.name,cv,s.ZERO,s.ZERO,None,COL)
    sp=CORDS[key].splines.new('POLY')
    sp.points.add(len(path)-1)
    for v,pt in zip(sp.points,path):
        v.co=(*world(pt),1.)
        v.radius=r/.005

def tube(n,m,path,r=.009,N=6):
    if n in ('conduit','drops','loose','hemp','bonds','knots','eyelets','cable','foldback','old braid','crackle','hairline'):
        return strand(n,m,path,r)

    p=[Vector(q) for q in path]; v=[]; f=[]
    prev=None
    for j,q in enumerate(p):
        tangent=(p[min(len(p)-1,j+1)]-p[max(j-1,0)]).normalized()
        x=tangent.orthogonal().normalized() if prev is None else (prev-tangent*prev.dot(tangent)).normalized()
        y=tangent.cross(x); prev=x
        v.extend(q+(x*cos(i*tau/N)+y*sin(i*tau/N))*r for i in range(N))
        if j:
            for i in range(N):
                a=(j-1)*N+i; b=(j-1)*N+(i+1)%N
                f.append((a,b,b+N,a+N))
    part(n).add(m,v,f,True)

def sag(n,m,p,q,r,sag=.06,N=12):
    tube(n,m,[(p[0]+(q[0]-p[0])*i/N,p[1]+(q[1]-p[1])*i/N,
               p[2]+(q[2]-p[2])*i/N-sag*4*(i/N)*(1-i/N)) for i in range(N+1)],r,5)

def drain(u,d,top,i):
    n='downpipes'
    y=d-.091
    r=(.055,.047,.043,.049)[i%4]
    m=['zinc','paint2','tin','paint5'][i%4]
    delta=.083 if SIDE else .198
    tube(n,m,[(u,y-delta,.083),(u,y-.018,.216),(u,y,.26),(u,y,top-.22),(u,d-.063,top-.13),(u,d+.074,top-.04)],r,14)
    for j,z in enumerate((.24,1.516,3.058,4.21,5.891,7.7)):
        if z+.19>top: break
        h=z+R.uniform(-.116,.128) if j else z+.022
        if not SIDE and not i and h<5: CLAMPS.append(h)
        turn(n,'rust' if j%3==0 else m,(u,y,h),[(r,-.036),(r+.011,-.033),(r+.009,.012),(r+.006,.044),(r,.046)],12)
        box(n,'iron',u,y+.029,h+.076,.21,.02,.029,.003,(0,.045,0))
        turn(n,'iron',(u,y,h+.076),[(r,-.016),(r+.005,-.014),(r+.005,.014),(r,.016)],12)
        for q in (-1,1):
            rod(n,'zinc',(u+q*.085,y+.01,h+.076),(u+q*.085,d+.016,h+.076),.008)
    for z in (3.21,):
        if SIDE: continue
        tube(n,m,[(u,y,z-.44),(u,y,z-.37),(u,y-.042,z-.306),(u,-.68,z-.114),(u,-.729,z-.065),(u,-.73,z+.01)],r*.6,10)

def insulators(u,d,z,reach=.12):
    # Common angle-iron stand-off with three spool insulators and a pigtail.
    y=d-reach
    box('cleats','iron',u,d-.016,z-.086,.09,.036,.27,.004)
    box('cleats','rust',u,(y+d)/2,z-.063,.04,reach+.034,.038,.003)
    rod('cleats','iron',(u,d,z-.212),(u,y+.019,z-.063),.011)
    box('cleats','iron',u,y,z-.061,.374,.048,.04,.003)
    for j in (-1,0,1):
        x=u+.131*j
        rod('pins','iron',(x,y,z-.091),(x,y,z+.077),.01)
        turn('porcelain','china' if j<1 else 'cast1',(x,y,z),[(.01,-.04),(.038,-.038),(.038,-.023),
                (.024,-.015),(.024,.013),(.038,.022),(.037,.034),(.025,.039),(.011,.039)],10)
        sag('drops','rubber',(x,y,z),(x-.072,d+.006,z-.314-j*.041),.007,.081)
    for zz in (z-.192,z+.021): rod('bolts','zinc',(u,d-.044,zz),(u,d-.028,zz),.012)

def switchboard(u,d,z,i):
    y=d-.131; w=.291 if i%2 else .232
    old=R.getstate()
    meter_fixings(u,d,z,i)
    R.setstate(old)
    r=.083*(-1)**i
    box('wiring','wood4',u,d-.026,z,w+.066,.056,.442,.006,(0,.014,0))
    box('meters','paint5',u,d-.091,z,w,.122,.379,.007)
    box('meters','tin' if i%2 else 'paint2',u,y-.031,z,w+.005,.024,.387,.004,(0,r,0))
    box('meters','iron',u+.009,y-.05,z+.061,w-.077,.019,.12,.003,(0,r,0))
    box('meters','cold',u+.01,y-.061,z+.063,w-.094,.012,.099,.003,(0,r,0))
    box('meters','china',u+.009,y-.069,z+.067,.089,.006,.041,.001,(0,r,0))
    for j in range(5):
        box('meters','soot',u-.021+.014*j,y-.073,z+.068-j*.0005,.006,.003,.024,0,(0,r,0))
    for j in range(3):
        box('meters','iron',u-.02,y-.051,z-.108+.023*j,.114,.016,.009,.002,(0,r,0))
    box('meters','rust',u+w/2-.018,y-.061,z-.089,.025,.031,.063,.002)
    box('meters','tin',u,d-.102,z+.234,w+.087,.26,.018,.003,(.184,.021,0))
    for q in (-1,1):
        rod('bolts','zinc',(u+q*.074,y-.061,z-.158),(u+q*.074,y-.039,z-.158),.01)
        tube('cable','rubber',[(u+q*.045,y+.067,z-.16),(u+q*.045,y+.067,z-.282),(u+.016+q*.045,y+.06,z-.332),
                            (u+.118+q*.017,y+.036,z-.43),(u+.167+q*.017,d-.043,z-.46),(u+.197+q*.017,d-.038,z-.39),
                            (u+.197+q*.017,d-.038,z+.782)],.01)
    if i<3:
        tube('dead end','rubber',[(u-.079,y+.02,z-.145),(u-.081,y+.024,z-.32),(u-.098,y-.022,z-.466),
                         (u-.188,y-.032,z-.58),(u-.174,y-.051,z-.654)],.008)
        rod('dead end','brass',(u-.174,y-.051,z-.654),(u-.167,y-.052,z-.677),.004)

def conduit(a,b,d,z,i):
    n='conduit'
    for j in range(N_TRACES):
        y=d-.041-.012*(j==3)
        x0=a+.034+(j*.016)
        x1=b-.034-(j*.016)
        h=z+.021*j
        p=[(x0,y,h-.43),(x0,y,h-.053),(x0+.009,y,h-.021),(x0+.05,y,h)]
        p.extend([(x0+(x1-x0)*k/16,y-.005*sin(k*2),h+.012*cos(k*.85+j*.3)) for k in range(1,16)])
        p.extend([(x1-.053,y,h),(x1-.022,y,h-.012),(x1,y,h-.064),(x1,y,h-.27)])
        tube(n,['iron','rubber','tin','rubber'][j],p,.0095 if j!=2 else .012)
    for k in range(N_CLIPS):
        x=a+.153+(b-a-.306)*k/(N_CLIPS-1)
        box('clips','zinc' if (k+i)%5 else 'rust',x,d-.064,z+.028,.023,.016,.159,.002,(0,R.uniform(-.115,.127),0))
        for zz in (z-.034,z+.089):
            rod('clips','iron',(x,d-.081,zz),(x,d,zz),.007,6)
    sag('loose','rubber',(a+.06,d-.076,z+.051),(b-.06,d-.07,z-.117),.009,.185)
    sag('loose','rubber',(a+.07,d-.08,z-.046),(b-.075,d-.077,z-.202),.006,.26)

def wiring():
    if SIDE:
        for i,(u,d) in enumerate(zip((.653,8.993,9.614,16.98,19.292),DEPTH)):
            drain(u,d,TOPS[i],i)
        for a,b,d,z,i in ((.51,5.468,.44,3.008,0),(5.83,9.12,.66,2.94,1),(9.4,13.6,.32,2.88,2),(14.19,17.02,.73,2.907,3)):
            conduit(a,b,d,z,i)
        for a,(_,u,z) in base.WIRE_ANCHORS:
            d=DEPTH[int(u>LANE[1])]
            insulators(u,d,z,d-.061)
            rod("pins","iron",(u,.001,z),(u,.065,z),.009)
        for i,(x,d,z) in enumerate(((2.752,.44,1.87),(7.55,.66,1.56),(11.73,.32,2.062))):
            switchboard(x,d,z,i)
        insulators(2.824,.44,2.576,.12)
        insulators(7.517,.66,2.572,.15)
        for u,d,z in ((2.87,.301,2.576),(7.51,.487,2.578)):
            for j in range(2):
                sag('leads','rubber',(u-.093*j,d,z),(u-.11-j*.044,d+.043,z-.49),.007,.026)
    else:
        for i,(a,b) in enumerate(zip(STREET,STREET[1:])):
            drain(a+.109,0,TOPS[i],i)
            conduit(a+.215,b-.137,0,3.04+SLABS[i],i+4)
            insulators(a+.332,0,2.479,.177)
            if i<2: switchboard(a+.325,0,1.755-i*.37,3+i)
    flush()


# Domestic clutter. The street bay holds old water jars, vegetable hampers
# and a bamboo trellis. Plants are rooted with a separate sway per pot.
def pottery():
    for i,h in enumerate(('#613526','#b86339','#807258','#a7875d','#3f604d','#845432','#5e4436')):
        M['clay'+str(i)]=s._mat('EAST_salt fired',h,.32+.225*(i%2),grain=7.1,depth=.0014,
                             stretch=(1,1,4),wear='#a68262',var=.66,coat=.56 if i%2==0 else .21)
    for i,h in enumerate(('#48613d','#6d803a','#68754e','#253d27','#324e31','#92a351')):
        M['leaf'+str(i)]=s._mat('EAST_wax',h,.35,grain=26,depth=.00027,var=.78,coat=.65)
    M['bead']=s._mat('EAST_static beads','#718588',.072,.31,grain=22,depth=.00004,coat=.91)
    craft.principled(M['bead']).inputs['Transmission Weight'].default_value=.59
    craft.principled(M['bead']).inputs['IOR'].default_value=1.333
    M['tea']=s._mat('EAST_rain barrel','#354439',.085,grain=14,depth=.00004,coat=.86)
    M['jade']=s._mat('EAST_bottle','#2d6143',.16,grain=11,depth=.00024,coat=.66)
    M['plum']=s._mat('EAST_brown glass','#5c321f',.19,grain=28,depth=.00006,coat=.74)

def jar(u,d,z,r,h,i,cap=True):
    p=(u,d,z-.001)
    m='clay'+str(i%7)
    w=[.58,.823,.55,.71][i%4]
    profile=[(.57,.0),(.67,.0),(.67,.04),(.73,.073),(.93,.36),(1,.67),(.98,.74),(.92,.797),
             (w,.893),(w,.97),(w+.065,.978),(w+.065,1.01),(w,1.019),(w-.05,.99),(w-.06,.932),(.84,.745),(.79,.62)]
    turn('jars',m,p,[(r*a,h*b) for a,b in profile],24 if u<=7 else 14,warp=.019)
    for k in (.647,.736):
        turn('jars','clay3' if i%2 else 'clay0',p,[(.981*r,k*h),(r*1.009,k*h+.003),(.987*r,k*h+.009)],20,warp=.019)
    rod('jars','tea' if i%2 else 'soot',(u,d,z+h*.675),(u,d,z+h*.699),r*.863,18)
    if cap:
        turn('lids','wood5',(u+.024,d-.013,z+h*.998),[(.001,0),(r*.917,0),(.92*r,.016),(.88*r,.03),(.001,.03)],17,axis=(.081,.044,1))
        box('lids','wood2',u+.023,d-.018,z+h+.038,.092,.027,.034,.003,(0,.071,.272))

def foliage(u,d,z,h,n,idx):
    g=Batch()
    for j in range(n):
        a=tau*j*.381967+.74*idx+R.uniform(-.25,.25)
        p=Vector((u,d,z))
        across=Vector((cos(a),sin(a),0)); side=Vector((-sin(a),cos(a),0))
        up=Vector((0,0,1))
        t=R.uniform(.29,1.0)
        reach=R.uniform(.124,.278)
        height=h*(1-t*.723)*R.uniform(.77,1.21)
        q=p+across*(t*reach*.53)+up*(height*.72)
        blade=R.uniform(.136,.276)
        half=blade*R.uniform(.12,.242)
        mid=p.lerp(q,.4)+Vector((.008,0,.03))
        v=[r+side*b+across*c for r in (p,mid,q) for b,c in ((.004,0),(-.002,.003),(-.002,-.003))]
        f=[(k+i,k+(i+1)%3,k+(i+1)%3+3,k+i+3) for k in (0,3) for i in range(3)]
        g.add('leaf2',v,f,True)
        rise=R.uniform(.5,1.14)-t*.67
        twist=R.uniform(-.87,.73)
        if idx in (9,0) and j in (1,7,10,13,15):
            rise-=.404
            twist-=.39

        v=[]
        fine=idx in (0,2,3,9)
        steps=BLADE_STEPS[int(not fine)]
        for l in range(steps+1):
            x=l/steps; ww=half*(.019+sin(x*pi)**(.59 if fine else .77))
            if idx==0: ww*=.86+.08*sin(l*3+j)
            if idx==2: ww*=.68
            if idx in (0,9,2) and j%4==1 and l in (4,7): ww*=.55

            center=q+across*(x*blade*.82)+side*(.061*twist*x*x)+up*(blade*(rise*x+.22*sin(pi*x)-.59*x*x))
            if fine:
                v.extend(center+side*(r*ww)+up*(ww*(.19*r*r+twist*r*x+.125*sin(j+x*11)*r+.061*sin(l*4)*abs(r))) for r in (-1,-.31,0,.31,1))
            else:
                v.extend(center+side*(r*ww)+up*(ww*(.41*abs(r)+twist*r*x)) for r in (-1,0,1))
        m='leaf'+str(R.choice([0,1,2,2,3,4,4,5]))
        if fine:
            if idx in (9,0) and j%5 in (0,3): m=('leaf5' if j%2 else 'leaf1')
            sick=idx in (9,0) and j%4==1
            g.add(m,v,[(k,k+5,k+6,k+1) for k in range(45 if sick else 50) if k%5!=4],True)
            if sick:
                g.add('reed4',v[45:55],[(i,i+5,i+6,i+1) for i in range(4)],True)
            vein=[v[5*i+2]+side*dx+Vector((0,0,.0017)) for i in range(10) for dx in (-.0017,.0017)]
            g.add('leaf1',vein,[(k,k+2,k+3,k+1) for k in range(0,18,2)],True)
        else:
            g.add(m,v,[(k,k+3,k+4,k+1) for k in range(14) if k%3!=2],True)
    if idx in (7,9):
        for q in g.p:
            q.y=d+(q.y-d)*(.54 if idx==7 else .254)
    ob=g.mesh('fronds_'+str(idx),pivot=(u,d,z))
    craft.sway(ob,index=0,amplitude=.091,frames_per_swing=19+idx%3,seed=SHRUB_SEEDS[0]+idx)
    craft.sway(ob,index=1,amplitude=.197,frames_per_swing=12+idx%8,seed=SHRUB_SEEDS[1]+idx)

    if idx in (0,2,9):
        rest=ob.shape_key_add(name='Branch')
        key=ob.shape_key_add(name='Tips')
        for k,v in enumerate(key.data):
            q=rest.data[k].co
            free=min(1,q.length/.44)**2
            v.co=q+Vector((free*.027,free*.012,free*.017*sin(17*q.x+q.z*4)))
        for f in range(-8,147,8):
            key.value=.41+.19*sin(f*.23+idx)+.34*sin(f*.117-idx)
            key.keyframe_insert('value',frame=f)

def shrub(u,d,z,r,h,idx):
    m='clay'+str((1+idx*2)%7)
    turn('planters',m,(u,d,z-.001),[(r*a,r*b) for a,b in
                    [(.61,0),(.69,.02),(.68,.12),(.92,1.08),(1,1.099),(1.02,1.314),(.97,1.354),
                     (.88,1.35),(.85,1.18),(.79,.8)]],18,warp=.014)
    rod('soil','soot',(u,d,z+.88*r),(u,d,z+1.17*r),r*.879,16)
    foliage(u,d,z+1.16*r,h,N_LEAF,idx)

def crate(u,d,z,w,l,h,rot,i):
    # Timber slats on corner posts, some split and re-nailed.
    def slat(a,b,c,x,y,t,m,tilt=0):
        box('produce',m,u+a*cos(rot)-b*sin(rot),d+a*sin(rot)+b*cos(rot),z+c,x,y,t,.002,(0,tilt,rot))
    for dx in (-1,1):
        for dy in (-1,1): slat((w*.5-.033)*dx,(l*.5-.033)*dy,h/2,.041,.041,h,'wood2')
    slat(0,0,.017,w-.022,l-.022,.027,'wood4')
    for j in range(4):
        for k in (-1,1):
            mat=R.choice(['wood5','wood1','wood3','wood0','wood3','wood2'])
            slat(0,k*(l-.014)*.5,h*(j+.5)/4,w,.014,h*.196,mat,R.uniform(-.026,.026))
            slat((w-.016)*k/2,0,h*(j+.5)/4,.016,l-.021,h*.193,mat)
        for sgn in (1,-1):
            a=sgn*(w/2-.036); b=-l/2
            x=u+a*cos(rot)-b*sin(rot); y=d+a*sin(rot)+b*cos(rot)
            zz=z+h*(j+.5)/4
            rod('nails','iron',(x,y+.009,zz),(x,y-.007,zz),.005,5)
    slat(-.14*w,-l/2-.012,h/2,.05,.012,h*1.01,'paint3' if i==0 else 'wood2',.153)
    if not i%2: slat(w*.14,0,h+.007,.19,l+.041,.018,'wood5',.031)

def basket(u,d,z,r,h,idx):
    # Split bamboo market baskets. Woven strips change sides at each stake.
    n=32; rows=14 if idx<2 else 10
    def point(x,t,dr=0):
        a=x*tau/n
        rad=r*(.705+t*.277+.066*sin(pi*t)+.018*sin(5*a+idx)*t+.022*cos(3*a+3*t))+dr
        if idx==4:
            return (u+rad*cos(a)+.041*t,d+rad*sin(a)+.008*t,z+h*t+.011*t*sin(3*a+2)-.204*rad*cos(a))
        return (u+rad*cos(a),d+rad*sin(a),z+h*t+.011*t*sin(3*a+.5*idx))
    for j in range(rows):
        m='reed'+str(R.choice([0,1,2,3,3,4]))
        v=[point(i,(j+dt)/rows,.003*(-1)**(i+j)) for i in range(n+1) for dt in (0,.85)]
        part('hamper').add(m,v,[(k,k+2,k+3,k+1) for k in range(0,2*n,2)],True)
    for i in range(n):
        v=[point(i+dx,j/rows,-.003*(-1)**(i+j)) for j in range(rows+1) for dx in (-.204,.204)]
        part('hamper').add('reed'+str(i%6),v,[(k,k+1,k+3,k+2) for k in range(0,rows*2,2)],True)
    tube('rim','reed5',[point(i,.992) for i in range(n+1)],.011,6)
    gap=19+idx
    tube('rim','reed3',[point((gap+i)%n,1.018+.107*max(0,1-i*.25)) for i in range(n)],.006,5)
    for i in (1,17):
        tube('ears','reed1',[point(i+j,.902+.38*sin(pi*j/6)) for j in range(7)],.009,6)
    rod('wicker','wood2',(u,d,z+.003),(u,d,z+.024),r*.735,18)

def bamboo(p,q,r,idx):
    tube('poles','reed'+str(idx%5),[p,q],r,8)
    for i in range(1,7):
        t=i/7+R.uniform(-.029,.029)
        a=Vector(p).lerp(Vector(q),t)
        b=a+(Vector(q)-Vector(p)).normalized()*.019
        rod('nodes','wood2',a,b,r+.003,7)

def household():
    if not SIDE:
        def spin(angle,fn,*args):
            # Rotate around each base, including its lid and fittings.
            before={k:len(g.p) for k,g in GROUP.items()}
            fn(*args)
            pivot=Vector(args[:3])
            m=Euler((0,0,angle)).to_matrix()
            tipped=fn==basket and args[-1]==0
            dest=pivot.copy()
            if tipped:
                direction=Vector((-.56,-.82,.16)).normalized()
                m=Vector((0,0,1)).rotation_difference(direction).to_matrix() @ m
                dest+=Vector((.083,.09,0))
            for k,g in GROUP.items():
                a=before.get(k,0)
                g.p[a:]=[dest+m@(Vector(q)-pivot) for q in g.p[a:]]
            if tipped:
                shift=min(pt.z for k,g in GROUP.items() for pt in g.p[before.get(k,0):])+.001
                for k,g in GROUP.items():
                    for pt in g.p[before.get(k,0):]: pt.z-=shift
        spin(.214,jar,5.02,-.591,0,.219,.61,0,False)
        spin(-0.31,jar,5.313,-.759,0,.129,.324,3)
        spin(0.46,jar,7.433,-.689,0,.148,.472,2)
        spin(0.12,jar,9.457,-.574,0,.163,.415,5)
        spin(0.26,basket,5.817,-.614,0,.222,.301,0)
        spin(0.185,basket,5.918,-1.089,0,.196,.274,1)
        spin(-0.16,basket,5.986,-1.099,.201,.165,.226,4)
        crate(6.485,-.62,0,.551,.39,.337,-.122,0)
        crate(6.556,-.651,.336,.476,.353,.288,.089,1)
        crate(7.108,-1.164,0,.61,.434,.343,-.35,2)
        crate(8.451,-.734,0,.647,.41,.526,.246,3)
        spin(-0.44,shrub,4.976,-1.326,0,.202,.955,0)
        spin(0.39,shrub,7.651,-1.02,0,.142,.74,1)
        spin(0.17,shrub,4.932,-.474,base.UPPER_Z[1],.147,.791,2)
        spin(0.3,shrub,6.615,-.411,base.UPPER_Z[1],.151,.715,3)
        for i in range(4):
            bamboo((5.413+i*.057,-.348-.019*i,0),((5.212,5.347,5.394,5.528)[i],-.047-.017*i,(2.28,2.012,2.103,1.79)[i]),.018,i)
    else:
        jar(2.673,.222,0,.155,.427,1)
        jar(7.647,.311,0,.196,.62,6)
        jar(14.058,.374,0,.103,.385,4)
        jar(18.86,.31,0,.131,.379,3,False)
        basket(1.824,.302,.17,.143,.221,2)
        basket(8.628,.304,0,.213,.424,3)
        crate(4.397,.221,0,.511,.29,.314,.134,4)
        crate(4.409,.189,.313,.432,.276,.264,-.071,5)
        crate(6.182,.418,.17,.423,.341,.257,.132,6)
        crate(9.931,.165,0,.398,.252,.268,.046,7)
        shrub(6.241,.418,.425,.145,.682,4)
        shrub(7.174,.362,base.UPPER_Z[1]+SLABS[1],.156,.714,5)
        shrub(12.447,.529,.17,.211,1.093,6)
        shrub(13.357,.218,0,.134,.524,7)
        shrub(16.584,.399,0,.191,.816,8)
        for i in range(4):
            bamboo((5.318+i*.067,.152+.05*i,0),(5.262+.077*i,.405,2.30-.198*i),.019,4+i)
    flush()


# Patches, old lime, tile and earthen brick. No lettering on these facades.
def slipware():
    for i,h in enumerate(('#aba487','#b3b191','#918e79','#dad2b6','#54736a','#3f6e66','#565d55','#ad997e')):
        m=s._mat('EAST_crackle',h,.337,grain=9,depth=.00054,stretch=(1,1,.74),wear='#797463',coat=.48,var=.53)
        if i<=3: craft.grime(m,amount=.86,height=.64,seed=i)
        M['tile'+str(i)]=m
    for i,h in enumerate(('#7a4630','#a96649','#784e3c','#914932','#614439')):
        M['brick'+str(i)]=s._mat('EAST_clinker',h,.72,grain=18,depth=.0028,wear='#94816d',var=.74)
    for i,h in enumerate(('#4b4035','#877466','#bbb192','#605e51','#746755','#565340')):
        M['stain'+str(i)]=s._mat('EAST_salt and soot',h,.72,grain=14,depth=.0018,stretch=(1,1,.21),wear='#726753',var=.83)
    for i,h in enumerate(('#beb08b','#9b4837','#dfc895','#b2bfb1','#9c8770')):
        M['paper'+str(i)]=s._mat('EAST_pulp',h,.738,grain=12,depth=.00031,wear='#786251',var=.71)

def relief(n,m,path,d,thick):
    # CCW polygon on front plane. Small real thickness lets chips cast a shadow.
    count=len(path)
    verts=[(u,y,z) for y in (d,d+thick) for u,z in path]
    faces=[tuple(range(count)),tuple(reversed(range(count,2*count)))]
    faces.extend((i,i+count,(i+1)%count+count,(i+1)%count) for i in range(count))
    part(n).add(m,verts,faces)

def torn(u,z,w,h,theta=0,rough=.11,steps=18):
    a=cos(theta); b=sin(theta)
    ans=[]
    for i in range(steps):
        t=i*tau/steps
        x=.5*w*cos(t)*R.uniform(1-rough,1+rough)
        y=.5*h*sin(t)*R.uniform(1-rough,1+rough)
        ans.append((u+a*x-b*y,z+b*x+a*y))
    return ans

def chip(u,z,w,h,amount):
    profile=[]
    for x,y in ((-1,-1),(1,-1),(1,1),(-1,1)):
        dw=R.uniform(.012,amount)*w; dh=R.uniform(.012,amount)*h
        if R.random()<.17: dw*=2.4; dh*=2.6
        px=u+w*.5*x; py=z+h*.5*y
        a=(px-dw*x,py); b=(px,py-dh*y)
        if x==y: a,b=b,a
        profile.extend((a,((a[0]+b[0])/2-dw*x*R.uniform(.08,.44),(a[1]+b[1])/2-dh*y*R.uniform(.08,.44)),b))
    return profile

def tiles(a,b,d,nx,nz,missing):
    pitch=(b-a)/nx
    z0=.067; ph=.1134
    block('pointing','dirty',a,b,d-.017,d+.004,.001,z0+nz*ph+.01,.003)
    block('base','cast0',a,b,d-.036,d-.01,.001,z0,.004)
    for j in range(nz):
        for i in range(nx):
            u=a+pitch*(i+.5)
            z=z0+ph*(j+.5)
            if (i,j) in missing:
                for k in range(3):
                    relief('adhesive','stain1',torn(u+R.uniform(-.024,.024),z+R.uniform(-.033,.033),.042,.014,.21,.32,10),d-.018-k*.0004,.002)
                continue
            y=d-.03+R.uniform(-.0029,.0017)
            m=R.choice((0,0,1,1,2,3,7)) if j not in (0,nz-1,nz-3) else R.choice((4,4,5,6))
            crack=R.random()<.124
            if crack or i in (0,nx-1):
                profile=chip(u,z,pitch-.005,ph-.004,.177 if crack else .082)
                relief('spalled tile','tile'+str(m),profile,y,.017)
            else:
                box('glaze','tile'+str(m),u,y+.008,z,pitch-.004,.016,ph-.004,.0018,(R.uniform(-.018,.019),R.uniform(-.018,.018),0))
            if j==nz-2 and i%2==0:
                relief('inlaid lozenge','tile5',[(u-.023,z),(u,z-.031),(u+.023,z),(u,z+.031)],y-.002,.004)
            if crack and i%3==0:
                tube('crackle','dirty',[(u+.023*sin(k*1.25),y-.001,z+.018*(k-3)) for k in range(7)],.0017,4)
    box('coping','tile6',(a+b)/2,d-.019,z0+nz*ph+.014,b-a,.046,.033,.004)

def brickscar(u,d,z,w,h,idx):
    relief('spall','stain1',torn(u,z,w*1.13,h*1.16,.17,.24,31),d-.002,.005)
    relief('spall','dirty',torn(u,z,w,h,.16,.17,26),d-.004,.007)
    count=max(2,int(h/.077)); rh=.88*h/count
    for j in range(count):
        length=.86*w*math.sqrt(1-((j+.5)/count*2-1)**2)
        lo=u-length*.5+R.uniform(-.03,.044)
        hi=u+length*.5
        zz=z+rh*(j+.5-count*.5)
        while hi-lo>.049:
            wb=min(hi-lo,R.uniform(.124,.253))
            if hi-lo-wb<.058: wb=hi-lo
            profile=chip(lo+wb/2,zz,wb-.01,rh-.008,.149)
            relief('brick','brick'+str(R.randrange(5)),profile,d-R.uniform(.006,.011),.012)
            lo+=wb
    # Narrow fall of bleached mortar, with split ends.
    for j in range(7):
        a=u+R.uniform(-.42,.42)*w; b=z+h*R.uniform(-.57,.51)
        relief('spall','stain'+str(R.choice([1,3,4])),torn(a,b,R.uniform(.009,.038),R.uniform(.004,.031),.14,.46,7),d-.012-j*.00017,.011)

def leaching():
    # Per-island shade variation for the batched pieces. Vertical salt bloom
    # uses a painted falloff on each small area directly under its source.
    for key,m in M.items():
        if not key.startswith(('cast','paint','wood','reed','tile','leaf','iron','tin','zinc','brick','clay')): continue
        nt=m.node_tree; n=nt.nodes.new; link=nt.links.new
        p=craft.principled(m)
        island=n('ShaderNodeNewGeometry').outputs['Random Per Island']
        base=p.inputs['Base Color']
        v=craft._source(nt,base)
        hs=n('ShaderNodeHueSaturation')
        link(v,hs.inputs['Color'])
        link(craft._math(nt,'ADD',.485,craft._math(nt,'MULTIPLY',island,.034)),hs.inputs['Hue'])
        link(craft._math(nt,'ADD',.78,craft._math(nt,'MULTIPLY',island,.46)),hs.inputs['Value'])
        link(hs.outputs['Color'],base)
        r=p.inputs['Roughness']
        link(craft._math(nt,'ADD',craft._source(nt,r,'VALUE'),craft._math(nt,'SUBTRACT',craft._math(nt,'MULTIPLY',island,.18),.095),True),r)
    m=M['lime trail']=s._mat('EAST_runoff','#777463',.47,grain=8,depth=.002,stretch=(3,3,.54),var=.74,coat=.24)
    nt=m.node_tree; n=nt.nodes.new; link=nt.links.new
    p=craft.principled(m)
    attr=n('ShaderNodeAttribute'); attr.attribute_name='leak'
    v=n('ShaderNodeVectorMath'); v.operation='MULTIPLY'
    v.inputs[1].default_value=(31,31,1.63)
    link(n('ShaderNodeNewGeometry').outputs['Position'],v.inputs[0])
    wash=craft._noise(nt,1.0,4,coords=v.outputs[0])
    det=craft._noise(nt,5.5,3,coords=v.outputs[0])
    mix=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',wash.outputs['Fac'],.73),craft._math(nt,'MULTIPLY',det.outputs['Fac'],.27))
    edge=n('ShaderNodeMapRange')
    link(mix,edge.inputs[0])
    edge.inputs[1].default_value=.338
    edge.inputs[2].default_value=.624
    edge.inputs[3].default_value=.012
    edge.inputs[4].default_value=.924
    link(craft._math(nt,'MULTIPLY',edge.outputs[0],attr.outputs['Fac']),p.inputs['Alpha'])
    col=n('ShaderNodeValToRGB')
    link(wash.outputs[0],col.inputs[0])
    els=col.color_ramp.elements
    els[0].position=.29; els[0].color=(*s.linear('#d6c9ae'),1)
    els[1].position=.59; els[1].color=(*s.linear('#47473c'),1)
    els.new(.705).color=(*s.linear('#b7a284'),1)
    link(col.outputs[0],p.inputs['Base Color'])

def mineral(u,d,z,w,h,idx):
    strip=Batch()
    nx,ny=13,9
    weights=[]
    for j in range(ny+1):
        for i in range(nx+1):
            t=j/ny
            x=i/nx-.5
            strip.p.append((u+w*x*(.96-.31*t),d-.0019-idx*.00011,z-t*h*(.97+.053*cos(21*x+idx))))
            weights.append(max(0,(1-4*x*x)*(1-t)**.61*R.uniform(.49,1.24)*(1 if j else .213)))
            if i*j:
                strip.add('lime trail',[],[(-nx-3,-2,-1,-nx-2)],True)
    ob=strip.mesh('tide_'+str(idx))
    ob.visible_shadow=False
    layer=ob.data.attributes.new('leak','FLOAT','POINT')
    layer.data.foreach_set('value',weights)

def paper(u,d,z,w,h,theta,i):
    a=cos(theta); b=sin(theta)
    # Folded-up bottom corner with ragged edge, grease staining and drawing pin.
    verts=[]; f=[]; size=12
    for j in range(7):
        for k in range(size+1):
            x=(k/size-.5)*w; t=j/6
            y=(.5-t)*h+R.uniform(-.003,.002)
            if j==6: y+=R.uniform(0,.027)
            if not k or k==size: x+=R.uniform(-.005,.005)
            depth=.0018+.002*sin(26*x+1.1*t)**2+.034*(k/size)**5*t**5
            verts.append((u+a*x-b*y,d-depth,z+b*x+a*y))
            if k*j:
                l=len(verts)-1
                f.append((l-14,l-13,l,l-1))
    if SIDE and i in (0,3,5):
        # Loose corners lift under the same soft gust, with delayed recovery.
        leaf=Batch()
        leaf.add('paper'+str(i%5),verts,f,True)
        def peel(x,y,q,j):
            t=max(0,min(1,.5-(q-z)/h))
            a=max(0,min(1,.5+(x-u)/w))
            if not j:
                ds=t**3*(1-a)**2
                return (x+.01*ds,y-.031*ds,q+.013*ds)
            ds=t*t*a**3
            return (x-.005*ds,min(d-.002,y+.019*ds),q+.005*ds)
        flex(leaf,'scrap_'+str(i),(u,d,z),peel,.93,2*i,.00071)
    else:
        part('remnants').add('paper'+str(i%5),verts,f,True)
    rod('tacks','rust',(u-.023,d-.009,z+h*.34),(u-.023,d+.007,z+h*.34),.008)
    for j in range(4):
        relief('flecks','paper'+str(i%5),torn(u+R.uniform(-.061,.061),z-h*.57-R.uniform(0,.029),.017,.012,.13,.44,9),d-.002-j*.0002,.004)

def weather():
    if SIDE:
        tiles(.005,.431,.046,4,13,{(0,2),(1,4),(3,11),(2,7)})
        tiles(.449,.84,.44,4,11,{(2,4),(1,1)})
        tiles(2.281,3.201,.44,8,11,{(0,7),(2,5),(7,0),(6,8)})
        tiles(3.202,5.239,.44,18,6,{(6,1),(11,2),(12,2),(15,4)})
        tiles(5.242,5.623,.44,3,11,{(0,0)})
        for i,(x,d,z,w,h) in enumerate(((.224,.046,1.742,.341,.318),(.146,.046,3.281,.215,.193),
                                  (.645,.44,1.622,.292,.388),(2.651,.44,2.282,.62,.324),(2.47,.44,1.554,.212,.348),
                                  (5.392,.44,1.932,.299,.62),(1.72,.44,2.921,.79,.218),(2.735,.44,3.585,.469,.221),
                                  (5.366,.44,4.409,.32,.81),(7.482,.66,.983,.382,.419),(8.12,.66,2.721,.539,.203),
                                  (6.467,.66,3.751,.461,.441),(11.92,.32,2.931,.61,.326))):
            brickscar(x,d,z,w,h,i)
        for i,(x,d,z,w,h) in enumerate(((.199,.046,2.914,.262,.932),(.241,.046,5.219,.218,1.573),
                            (2.683,.44,3.151,.617,1.021),(3.254,.44,.811,.153,.436),(5.426,.44,3.181,.231,1.42),
                            (.642,.44,3.181,.174,1.05),(7.311,.66,3.291,.281,.735),(3.067,.44,3.691,.427,.387))):
            mineral(x,d,z,w,h,i)
        for i,(x,d,z,w,h,a) in enumerate(((.193,.046,2.061,.189,.266,.114),(.251,.046,1.84,.128,.096,-.208),
                                      (.119,.046,1.617,.076,.09,.162),(2.478,.44,1.824,.182,.263,-.085),
                                      (2.509,.44,1.598,.124,.125,.234),(3.057,.44,2.196,.158,.174,.111),
                                      (5.391,.44,1.658,.133,.116,-.271),(7.329,.66,1.11,.095,.17,.061))):
            paper(x,d,z,w,h,a,i)
    else:
        tiles(4.638,5.062,0,4,13,{(2,3),(1,7),(3,11)})
        tiles(7.459,7.839,0,4,13,{(1,1),(2,2),(1,3)})
        for i,(x,z,w,h) in enumerate(((4.911,2.14,.282,.291),(4.862,2.83,.311,.417),
                                    (4.892,4.038,.341,.628),(6.214,2.763,.85,.217),(7.701,1.268,.193,.437))):
            brickscar(x,0,z,w,h,i)
        for i,(x,z,w,h) in enumerate(((4.766,3.15,.222,1.076),(4.839,5.381,.194,.991),(7.701,3.159,.233,1.022))):
            mineral(x,0,z,w,h,i)
        paper(4.91,0,1.249,.167,.194,.076,1)
        paper(4.923,0,2.133,.124,.173,-.18,3)
        paper(4.803,0,2.321,.113,.122,-.104,0)
    flush()



def rain_scars(m):
    # Anisotropic tracks and interrupted rivulets. The soot on the window
    # varies transmission, and the higher frequency beads catch the street.
    nt=m.node_tree; new=nt.nodes.new; link=nt.links.new
    geom=new('ShaderNodeNewGeometry')
    p=craft.principled(m)
    offset=new('ShaderNodeVectorMath'); offset.operation='ADD'
    link(geom.outputs['Position'],offset.inputs[0])
    craft.drift(offset.inputs[1],'default_value',2,.00241)
    n=[]
    for i,(scale,lo,hi) in enumerate((((36,36,2.8),.31,.676),((148,148,38),.556,.753))):
        vec=new('ShaderNodeVectorMath'); vec.operation='MULTIPLY'
        vec.inputs[1].default_value=scale
        link(offset.outputs[0] if i else geom.outputs['Position'],vec.inputs[0])
        tex=new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value=1
        tex.inputs['Detail'].default_value=3
        link(vec.outputs[0],tex.inputs['Vector'])
        t=new('ShaderNodeMapRange')
        link(tex.outputs['Fac'],t.inputs[0])
        t.inputs[1].default_value=lo; t.inputs[2].default_value=hi
        t.inputs[3].default_value=.641 if not i else 1.
        t.inputs[4].default_value=1. if not i else .32
        n.append(t.outputs[0])
    val=new('ShaderNodeMath'); val.operation='MULTIPLY'
    link(n[0],val.inputs[0]); link(n[1],val.inputs[1])
    link(val.outputs[0],next(q for q in nt.nodes if q.type=='MIX_SHADER').inputs[0])
    b=new('ShaderNodeBump')
    b.inputs['Distance'].default_value=.0032; b.inputs['Strength'].default_value=.81
    link(val.outputs[0],b.inputs['Height']); link(b.outputs[0],p.inputs['Normal']); link(b.outputs[0],p.inputs['Coat Normal'])

def shade(i):
    # Spun reflector fixed under the roof lath and an old wire bulb guard.
    if i==2: u,d,z=8.071,.478,2.586
    else: u,d,z,_=LIGHTS[i]
    n='pendant'
    y=.44 if i==0 else .66
    box(n,'paint5',u,y-.019,z+.029,.069,.042,.148,.004)
    tube(n,'rubber',[(u,y,z+.072),(u,d+.06,z+.148),(u,d+.009,z+.138),(u,d,z+.094)],.009)
    rod(n,'iron',(u,d,z+.134),(u,y,z+.061),.012)
    turn(n,'china',(u,d,z),[(.018,.038),(.035,.042),(.035,.071),(.03,.075),(.03,.093),(.025,.099),(.023,.127),(.001,.13)],16)
    turn(n,'zinc' if i!=1 else 'paint0',(u,d,z),[(.037,.089),(.057,.079),(.068,.073),(.121,.042),(.13,.038),(.13,.033),(.122,.033),(.066,.069),(.035,.074)],24)
    turn(n,'china',(u,d,z),[(.039,.069),(.063,.066),(.12,.032)],24)
    turn('bulbs','EMIT_opal'+str(i) if i<2 else 'replace',(u,d,z),
                [(.001,-.047),(.018,-.043),(.03,-.035),(.037,-.02),(.038,-.005),(.035,.009),(.021,.023),(.017,.047)],18)
    for j in range(6):
        a=tau*(j+.03)/6
        tube(n,'iron',[(u+rad*cos(a),d+rad*sin(a),z+h) for rad,h in ((.079,.055),(.074,-.034),(.051,-.067),(.0,-.074))],.0029,5)
    for r,h in ((.074,-.029),(.078,.021)):
        tube(n,'iron',[(u+r*cos(i*tau/18),d+r*sin(i*tau/18),z+h) for i in range(19)],.003,5)

def ornament(u,d,z,w,h,idx):
    # Hammered flat bar. Bent corners leave a small kick near the rivets.
    count=int(w/.143)
    for j in range(count):
        x=u+((j+.5)/count-.5)*w
        t=w/count*.49
        if j%2 and idx: continue
        if idx==1 and z<2 and j==4: continue
        if idx==0:
            h=.144+.012*sin(j*2.47)
            x+=.008*cos(j*3.6)
            if j in (3,6): t*=.88

        y=d-.178
        if idx==1:
            tube('wickets','iron',[(x+t*.96*cos(a*tau/14),y,z+.075*sin(a*tau/14)) for a in range(15)],.006,5)
        else:
            tube('wickets','iron',[(x-t,y,z),(x-.008,y,z+h),(x+.008,y,z+h),(x+t,y,z),(x+.009,y,z-h),(x-.009,y,z-h),(x-t,y,z)],.007,5)
        if j!=5 or idx:
            rod('rosettes','zinc' if j%4 else 'rust',(x+t,y+.013,z),(x+t,y-.012,z),.014,8)
    box('wickets','iron',u,d-.163,z+h,w,.019,.021,.002)
    box('wickets','iron',u,d-.163,z-h,w,.019,.021,.002)

def bottle(u,d,z,r,h,idx):
    top=['china','brass','paint3','paint5','tin'][idx%5]
    p=(u,d,z)
    turn('bottles',['jade','plum','clay4','clay3','clay1'][idx%5],p,[(a*r,b*h) for a,b in
            [(.014,0),(.9,0),(1,.036),(.964,.627),(.832,.68),(.527,.744),(.342,.806),(.317,.926),(.423,.944),(.419,.976),(.29,.976),(.269,.901)]],12)
    if idx%3!=1: rod('caps',top,(u,d,z+h*.967),(u,d,z+h),r*.413,12)
    if idx%2==0:
        turn('wrappers','paper'+str(idx%5),p,[(r*1.01,h*.195),(r*.99,h*.508)],12,warp=.009)

def parlour():
    ornament(4.19,.44,2.087,1.98,.154,0)
    ornament(4.19,.44,1.126,1.98,.118,1)
    ornament(4.30,.44,4.651,1.854,.178,1)
    # Pin rails, a little rusty cage, ledge and reused oil bottles seen against the light.
    for x in (3.217,5.167):
        for z in (.9,1.507,2.37):
            box('lugs','rust',x,.436,z,.088,.028,.142,.005)
            rod('lugs','iron',(x,.277,z),(x,.452,z),.013)
            for q in (-1,1):
                rod('lugs','zinc',(x,.395,z+q*.047),(x,.425,z+q*.047),.01,6)
    box('ledge','wood5',4.19,.367,.891,2.01,.163,.046,.003)
    for i,(x,h) in enumerate(((3.403,.217),(3.505,.168),(3.611,.262),(3.83,.31),(4.264,.256),(4.391,.299),(4.476,.192),(4.859,.162))):
        bottle(x,.354,.913,.036+(i%3)*.004,h,i)
    # Short secondary perch on a pair of clinched steel tabs.
    for x in (3.336,3.899):
        tube('tabs','iron',[(x,.281,1.327),(x,.392,1.467),(x,.285,1.467)],.009)
    box('perch','wood2',3.603,.354,1.477,.701,.15,.031,.003)
    shrub(3.609,.363,1.492,.076,.353,9)
    bottle(3.393,.356,1.492,.041,.217,5)
    # Rotated casement stops, old putty, rubbed catches and hinge knuckles.
    for x in (3.212,3.695,4.19,4.685,5.172):
        for z in (1.437,2.133):
            rod('hinges','rust',(x,.45,z-.063),(x,.45,z+.062),.014)
            rod('hinges','brass',(x,.45,z+.061),(x,.45,z+.069),.018)
            box('hinges','rust',x,.449,z,.054,.019,.088,.002)
        box('putty','wood3',x-.024,.467,1.623,.013,.013,1.45,.002)
    for x in (3.695,4.685):
        rod('locks','brass',(x,.407,1.674),(x,.468,1.674),.019)
        rod('locks','brass',(x,.411,1.674),(x+.074,.412,1.646),.012)
    for j in (1,2):
        z=.861+j*1.522/3
        box('putty','wood3',4.19,.454,z-.026,1.985,.014,.011,.002)
    shade(2)
    flush()


def trellis(u,d,z,w,h,idx):
    # Lash a slightly skewed grid of split bamboo to the original rail.
    for j in range(3):
        x=u+(.5*j-.5)*w
        bamboo((x,d,z),(x+.067*j-.044,d-.052,z+h+.033*j),.014,idx+j)
    for j in range(6):
        zz=z+.23+(h-.28)*j/5
        a=(u-.07-w*.5,d-.02-.052*(zz-z)/h,zz)
        b=(u+.134+w*.5,d-.02-.052*(zz-z)/h,zz+.062)
        rod('lattice','reed'+str((j+3)%6),a,b,.009)
        for k in range(3):
            x=u+(.5*k-.5)*w+(.067*k-.044)*(zz-z)/h
            tube('knots','tie',[(x+.02*cos(t*.81),a[1]+.01+.03*sin(t*.81),zz+.03*k+.003*(t-7)) for t in range(15)],.0045,4)
    rod('lattice','reed3',(u-w/2,d-.025,z+.19),(u+w/2+.08,d-.064,z+h-.104),.011)
    for j in (-1,1):
        x=u+j*w/2
        pipe('trellis mount','iron',[(x,d,z+.1),(x,d-.014,z+.964),(x,.19 if SIDE else -.831,z+.964)],.011)

def runner(path,idx,count):
    # Trailing heart-shaped leaves in pairs, fixed petioles, loose ends.
    g=Batch()
    for j in range(count):
        t=(j+.5)/count*(len(path)-1)
        k=int(t)
        p=Vector(path[k]).lerp(Vector(path[k+1]),t-k)
        flip=(-1)**j
        length=R.uniform(.068,.145)*(1-.25*t/len(path))
        a=R.uniform(.214,1.28)*flip
        direction=Vector((sin(a),R.uniform(-.56,.394),-cos(a))).normalized()
        cross=Vector((cos(a),R.uniform(-.57,.6),sin(a))).normalized()
        norm=direction.cross(cross).normalized()
        v=[]
        for t,b in ((0,.004),(.07,.318),(.314,.407),(.61,.278),(.81,.157),(1,.005)):
            mid=p+direction*(t*length)+norm*(.23*length*sin(3.25*t))
            for s0 in (-1,0,1):
                v.append(mid+cross*(length*b*s0)-norm*(length*b*abs(s0)*.419))
        g.add('leaf'+str(R.choice((0,1,3,4,4,2,5))),v,[(i,i+3,i+4,i+1) for i in range(15) if i%3!=2],True)
        if j%4==0 and idx>=3:
            tube('midrib','leaf1',[v[m] for m in (1,4,7,10,13)],.0017,4)
    tube('creeper','leaf2',path,.004,5)
    stem=GROUP.pop(('creeper',0))
    g.add('leaf2',stem.p,stem.f,True)
    ob=g.mesh('runner_'+str(idx),pivot=path[0])
    if idx<3:
        craft.sway(ob,index=0,amplitude=.084,frames_per_swing=16+idx,seed=TRAILING_SEEDS[0]+idx)
        craft.sway(ob,index=1,amplitude=.091,frames_per_swing=12+idx,seed=TRAILING_SEEDS[1]+idx)
        # A tug carries down the trailing vine from the rail.
        orig=ob.shape_key_add(name='Leaves')
        tap=ob.shape_key_add(name='Shower')
        for v,q in zip(tap.data,orig.data):
            t=min(1.,max(0.,-q.co.z/.81))
            v.co=q.co+Vector((.033*t*t,-.023*t,-.048*t))
        for frame in (-6,29,81,117):
            for dt,val in ((0,0),(3,.99),(7,.19),(11,.47),(17,.0)):
                tap.value=val
                tap.keyframe_insert('value',frame=frame+dt+idx*5)

def terrace():
    if not SIDE:
        floor=base.UPPER_Z[1]
        trellis(6.471,-.619,floor,.709,1.816,0)
        for j in range(3):
            x=4.77+j*.146
            # Anchor at the edge of the flower pot. Drooping off the front slab.
            path=[(4.945,-.56,floor+.17),(x,-.716,3.483),(x-.03,-.917,3.462),
                  (x+.025,-.968,3.39),(x-.024,-.984,3.124),(x-.078,-1.005,2.839+.081*j),
                  (x+.056,-1.042,2.572+.226*j)]
            runner(path,j,14-j)
        for j in range(4):
            x=6.16+.197*j
            path=[(6.6,-.441,3.479),(6.564-.042*j,-.639,3.84),(x+.065,-.663,4.239),
                  (x-.017,-.671,4.462),(x+.024,-.658,4.713+.116*(j%3)),(x-.121,-.707,5.194-.137*j)]
            runner(path,j+3,17)
        curtain(5.51,.219,3.685,5.668,1.142,2)
        for j,x in enumerate((5.071,5.219,5.322,5.735,5.81)):
            bottle(x,-.072,3.725,.03+.009*(j%3),.153+.048*(j%3),j+4)
    else:
        z=base.UPPER_Z[1]+SLABS[1]
        trellis(7.08,.326,z,.638,1.96,2)
        for j in range(2):
            runner([(7.1,.328,z+.183),(6.902+j*.315,.319,z+.694),(6.937+j*.315,.306,z+.967),
                    (6.831+j*.32,.269,z+1.334),(6.941+j*.322,.251,z+1.592)],8+j,14)
    flush()


# A round rice sieve left to drain on the top step. Splits bow over one
# another and wrap over the hoop where old lashings have given way.
def sieve(x,y,z,r):
    p=Vector((x,y,z))
    axis=Vector((.09,-1,.219)).normalized()
    vx=Vector((1,.09,0)).normalized(); vy=axis.cross(vx)
    def pos(u,v,h):
        return p+u*vx+v*vy+axis*h
    turn('hoops','reed4',p,[(r-.03,-.006),(r,-.004),(r+.009,.038),(r+.004,.042),(r-.009,.041),(r-.015,.003),(r-.03,.001)],64,axis,warp=.012)
    for i in range(2):
        turn('hoops','reed3' if not i else 'wood2',p,
             [(r+i*.005,.032*i),(r+.01,.032*i+.002),(r+.011,.032*i+.008),(r,.032*i+.012)],58,axis)
    pitch=(r-.021)/20
    for sign in (-1,1):
        for k in range(-19,20):
            u=k*pitch
            limit=math.sqrt((r-.016)**2-u*u)
            steps=math.ceil(2*limit/pitch)
            v=[]
            for j in range(steps+1):
                t=(j/steps*2-1)*limit
                h=.0037*sign*(-1)**k*cos(pi*t/pitch)+.016*((u*u+t*t)/(r*r)-1)
                for offset in (-.397,.397):
                    a=u+offset*pitch
                    v.append(pos(a,t,h) if sign>0 else pos(t,-a,h))
            part('basketweave').add('reed'+str(R.choice((0,1,2,3,4,0,3))),v,
                          [(i,i+1,i+3,i+2) for i in range(0,len(v)-2,2)],True)
    for j in range(21):
        a=j*tau/21
        for q in range(3 if j in (0,5,10,15) else 1):
            b=a+q*.024
            path=[pos((r+u)*cos(b+v),(r+u)*sin(b+v),h) for u,v,h in
                  ((-.041,0,.0),(-.015,.013,.021),(-.013,.026,.048),(.014,.042,.044),(.013,.049,-.011),(-.04,.057,-.011))]
            tube('bindings','tie' if j%5==0 else 'stitch',path,.004,5)

def basin(u,d,z,r,up,colour):
    # Rolled lip of an inverted enamel washbasin.
    p=(u,d,z)
    turn('emaille',colour,p,[(a*r,h*r) for a,h in ((.025,.007),(.62,0),(.68,.032),(.756,.101),(.971,.429),
          (1.02,.45),(1.036,.477),(1.023,.491),(.97,.482),(.946,.455),(.746,.116),(.662,.051),(.02,.029))],28,up,warp=.009)
    turn('emaille','paint0',p,[(a*r,h*r) for a,h in ((.96,.42),(1.033,.448),(1.043,.479),(1.031,.497),
          (.972,.488),(.956,.459))],32,up,warp=.01)

def brush(u,d,z,i):
    # Broom head bound to the shaft with strips of salvaged inner tube.
    def pos(h,x=0,y=0):
        return Vector((u+.061*h+x,d+.252*h+y,z+h))
    bamboo(pos(.242),pos(1.58),.022,4)
    for k in range(73):
        x=R.uniform(-.156,.146)
        y=R.uniform(-.038,.036)
        t=R.uniform(0,.036)
        path=[pos(t,x,y),pos(.099,x*.766,y*.91),pos(.274,x*.285,y*.875),pos(.419,x*.114,y*.432)]
        tube('hemp',R.choice(('reed0','reed4','reed2','reed3','reed3','wood2')),path,.0048+R.uniform(.001,.0032),5)
    for rad,h in ((.054,.249),(.043,.303),(.028,.404),(.026,.454)):
        for a in (0,.012):
            tube('bonds','rubber' if a else 'tie',[pos(h+a,rad*cos(i*tau/15),.866*rad*sin(i*tau/15)) for i in range(16)],.007,5)
    tube('loop','tie',[pos(1.568,.012,.02),pos(1.653,.035),pos(1.678,.0),pos(1.66,-.027),pos(1.53,-.01,.016)],.005)

def odds():
    if not SIDE:
        douli(5.99,-.16,1.483)
        sieve(5.939,-.212,.453,.339)
        # Distinct nested basin rims near the right jamb.
        basin(6.563,-.659,.627,.196,(.035,.018,1),'tile3')
        basin(6.572,-.654,.678,.17,(.026,.15,1),'paint4')
        brush(6.98,-.491,0,0)
        for j,(x,y) in enumerate(((7.153,-1.207),(7.25,-1.308),(7.076,-1.272),(7.144,-1.087),(6.983,-1.194))):
            bottle(x,y,.368,.049,.258+.025*j,j)
    else:
        basin(8.091,.397,.006,.208,(0,0,1),'tile3')
        basin(8.124,.416,.058,.185,(.04,.111,1),'paint4')
        for i,(x,h) in enumerate(((4.286,.29),(4.354,.25),(4.436,.214),(4.51,.279))):
            bottle(x,.122,.348,.031,h,i+1)
    flush()


def douli(u,d,z):
    # Shallow field hat on a bent peg. Waxed leaves overlap under a thin
    # bamboo skeleton, its binding broken and re-lashed at the lower rim.
    fixed=set(COL.objects)
    p=Vector((u,d,z))
    n=Vector((.217,-1,.183)).normalized()
    a=Vector((1,.217,0)).normalized()
    b=n.cross(a)
    def point(q,t,off=0):
        x=q*.318*(1+.019*sin(5*t)+.011*sin(9*t+.46))
        h=.19*(1-q)+off+.005*q*sin(6*t+q)+q*q*.008*sin(2*t)
        return p+n*h+x*(a*cos(t)+b*sin(t))
    strips=64
    for j in range(strips):
        t=tau*j/strips
        v=[point(q/8,t+tau*k/strips,.001*abs(k)) for q in range(9) for k in (0,.5,1)]
        m=R.choice(('reed0','reed0','reed4','reed2','reed5','reed1','reed4'))
        part('hat').add(m,v,[(i,i+3,i+4,i+1) for i in range(24) if i%3!=2],True)
        if j%2==1:
            tube('ribs','reed3' if j%4==1 else 'reed5',[point(q/8,t,.003) for q in range(1,9)],.0029,5)
    for i,q in enumerate((.106,.318,.576,.808,.97,1.0)):
        tube('rim','reed4' if i%2==0 else 'tie',[point(q,tau*j/48,.004) for j in range(49)],.008 if i==5 else .0033,6)
    for i in range(36):
        t=tau*i/36
        tube('stays','stitch' if i%4 else 'tie',[point(q,t+r,h) for q,r,h in
                     ((.956,0,.009),(1.01,.014,.011),(1.023,.021,.003),(.98,.035,-.011))],.0035,4)
    turn('cap','tie',point(0,0),[(.039,-.021),(.031,-.007),(.018,.005),(.001,.007)],18,n)
    top=point(.934,pi*.5)
    peg=Vector((top.x-.013,top.y-.031,top.z+.046))
    rod('hat hook','wood3',(peg.x,.074,peg.z),peg,.016,8)
    rod('hat hook','rust',peg,peg+Vector((-.016,-.016,.059)),.008,7)
    tube('hat ties','tie',[point(.981,1.35),peg+Vector((0,0,.018)),point(.981,1.878)],.006)
    loop=point(.979,pi*1.47,.011)
    g=Batch()
    for i in range(2):
        v=[]
        for j in range(16):
            t=j/15
            center=loop+Vector((.03*sin(6*t+i)-.01+.062*t*i,-.016+.035*cos(7*t+i),-t*(.399-i*.108)))
            v.extend([center+Vector((r*.011*cos(4*t),r*.011*sin(4*t),0)) for r in (-1,1)])
        g.add('cloth2' if i==0 else 'cloth1',v,[(j,j+1,j+3,j+2) for j in range(0,30,2)],True)
    ob=g.mesh('chin tapes',pivot=loop)
    ob.modifiers.new('hems','SOLIDIFY').thickness=.002
    craft.sway(ob,index=1,amplitude=.36,frames_per_swing=13,seed=HAT_SEED)
    # The chin strap follows the motion of the brim plus its own delayed twist.
    hook=GROUP.pop(('hat hook',0))
    flush()
    pivot=s._obj('EAST_wicker pivot',None,world(peg),s.ZERO,None,COL)
    for o in set(COL.objects)-fixed-{pivot}:
        o.parent=pivot
        o.location-=pivot.location
    hook.mesh('street_hat hook')
    for frame,angle in ((-7,.033),(8,-.047),(17,.036),(28,-.118),(37,.064),(49,-.041),
                        (59,.023),(72,-.012),(86,.043),(97,-.099),(106,.051),(116,-.029),(127,.012)):
        pivot.rotation_euler=(min(0.,angle)*.44,angle,-.22*angle)
        pivot.keyframe_insert('rotation_euler',frame=frame)

def hanging_details(u,d,z,w,h,idx):
    # The weight rod stops at a knot. A separate free length swings from
    # the pulley and its red cotton tracer makes the loose end visible.
    for j in (-1,1):
        x=u+j*(w*.411)
        ring=[(x,d+.043*cos(tau*k/14),z+.043*sin(tau*k/14)) for k in range(15)]
        tube('eyelets','rust',ring,.006)
        if idx<2 or idx>6:
            underside=(2.8-(DEPTH[idx]-d)*.228 if SIDE else 2.924+d*.228)-.024
            rod('links','iron',(x,d,z+.048),(x,d,underside),.009)
            box('links','wood5',x,d,underside,.059,.064,.059,.005)
    if idx in (0,2,7):
        x=u-w*.525
        p=Vector((x,d,z)); g=Batch()
        for i in range(2):
            path=[]
            for j in range(32):
                t=j/31
                center=p+Vector((-.017*sin(t*pi)+.016*i+.007*sin(6*t+i),.004*sin(18*t+i)-.014*t,-(h+.214)*t))
                path.extend([center+Vector((r*.004,.002*cos(t*9),0)) for r in (-1,1)])
            g.add('stitch' if not i else 'tie',path,[(i,i+1,i+3,i+2) for i in range(0,62,2)],True)
        a=path[-1]
        g.add('wood3',s._cuboid(a,(.022,.019,.066)),s._FACES)
        ob=g.mesh('pull cord',pivot=p)
        craft.sway(ob,index=0 if SIDE else 1,amplitude=.127,frames_per_swing=14.5,seed=CORD_SEED+idx)


def apron():
    # Continue the slate flags and gutter over the last three metres.
    x0,x1,y0,y1=base.EAST_APRON
    za=base.ROAD_Z
    block('bed','dirty',x0,x1,y0,y1,za-.06,za-.032)
    block('gutter','tea',x0,x1,base.GUTTER_Y-.067,base.GUTTER_Y+.067,za-.038,base.GUTTER_Z,.002)
    for j in range(7):
        a=max(y0,-.32*(j+1)+.003+(.06 if j==4 else 0))
        b=min(y1,-.32*j-.003-(.06 if j==5 else 0))
        for k in range(6):
            x=x0+k*.60-.3*(j%2)
            block('flags','road',max(x0,x)+.003,min(x1,x+.6)-.003,a,b,za-.04,za+.0014*sin(k*11+j*.7),.005)

def roof_fixings(u,w,d,z,reach,n):
    def lip(j):
        t=j/n
        return (u+w*(t-.5),d-reach,z+.016*cos(j*tau/8)-reach*.228-.023*cos(pi*(t-.5)))
    for j in range(0,n+1,16):
        x,y,h=lip(j)
        box('roof clips','zinc' if j%3 else 'rust',x,y+.024,h-.032,.022,.05,.079,.002,(.178,0,0))
        rod('washer','iron',(x,y+.03,h+.002),(x,y+.03,h+.016),.014,7)
        rod('bolts','rust',(x,y+.03,h+.016),(x,y+.03,h+.026),.008,6)
    # A turned under edge, an overlapping strip where a rusted sheet was renewed.
    v=[]; f=[]
    for j in range(n+1):
        x,y,h=lip(j)
        v.extend(((x,y,h+.001),(x,y-.002,h-.009),(x,y+.026,h-.006)))
        if j:
            i=j*3
            f.extend(((i-3,i-2,i+1,i),(i-2,i-1,i+2,i+1)))
    part('fold').add('tin',v,f,True)
    v=[];f=[]
    for j in range(25):
        x,y,h=lip(n-40+j)
        v.extend(((x,y-.007,h-.004),(x,d,h+.228*reach+.019)))
        if j: f.append((2*j-2,2*j,2*j+1,2*j-1))
    part('repair').add('zinc',v,f,True)
    for j in range(4,n,8):
        if j%24==12: continue
        x,y,h=lip(j)
        radius=.0048+.0022*(1+sin(1.01*x))
        # Bound drops only. Falling water belongs to LIFE.
        turn('lip water','bead',(x,y+.001,h-.009),
            [(.001,-radius*1.38),(radius*.82,-radius*.87),(radius,-radius*.19),(radius*.34,radius*.87),(.001,radius*1.19)],7)
    for j in (-1,0,1):
        x=u+j*w*.448
        for h in (z-.42,z-.101):
            rod('bracket bolts','zinc',(x,d-.061,h),(x,d-.043,h),.014,6)
        # Sleeve where the stay meets the angle.
        p=Vector((x,d,z-.38)); q=Vector((x,d-reach*.83,z-.228*reach*.83-.056))
        rod('sleeve','rust',p.lerp(q,.89),q,.024,8)

def meter_fixings(u,d,z,i):
    a=u+.197
    box('bushing','wood2',a,d-.027,z+.726,.116,.054,.162,.005)
    for sign in (-1,1):
        x=a+sign*.022
        turn('bushing','china',(x,d-.061,z+.681),[(.012,-.054),(.022,-.048),(.018,-.021),(.019,.027),(.027,.039),(.023,.053)],9)
        rod('wiring','rubber',(x,d-.038,z+.534),(x,d-.063,z+.672),.009)
        tube('wiring','rubber',[(x,d-.06,z+.759),(x+.007,d-.066,z+.815),(x+.012,d+.017,z+.824)],.009)
    for j in range(3):
        rod('terminals','brass',(u-.064+.066*j,d-.071,z-.23),(u-.064+.066*j,d-.071,z-.126),.016,9)
    for k in (-1,1):
        x=u+k*.052
        rod('screws','zinc',(x,d-.208,z+.065),(x,d-.191,z+.065),.008)
    relief('plates','paper4',torn(u-.031,z-.144,.073,.019,.032,.18,8),d-.185,.008)
    for zz in (z-.244,z+.321,z+.538):
        box('cable clamp','iron',a,d-.048,zz,.087,.034,.021,.003)
        rod('cable clamp','zinc',(a,d-.079,zz),(a,d+.016,zz),.007)
    if i==0:
        # Old lacquer line to the landing lamp around the door bracket.
        sag('leads','rubber',(2.97,.407,2.658),(4.511,.342,2.636),.008,.094)
        tube('leads','rubber',[(4.511,.342,2.636),(4.527,.293,2.674),(4.54,.251,2.622)],.008)




def service_mast(a,b,d,z,i):
    # The coax follows the mast past a chipped terminal back to the
    # sitting room. Two short guy wires remain entirely inside the plot.
    x=a+1.14
    for j in (-1,1):
        end=x+j*.884
        box('shoes','cast2',end,d+.076,z+.65,.125,.137,.128,.006)
        rod('stay eyes','rust',(end,d+.076,z+.686),(end,d+.076,z+.781),.011,8)
        sag('guy','iron',(end,d+.076,z+.764),(x,d+.119,z+1.713),.005,.017)
    for y in (.611,1.24,1.639,1.868):
        rod('mast collar','iron',(x,d+.121,z+y),(x,d+.121,z+y+.046),.033,8)
    box('aerial','paint5',x-.078,d+.126,z+1.903,.141,.099,.09,.005)
    tube('coax','rubber',[(x-.11,d+.141,z+1.897),(x-.164,d+.113,z+1.808),(x-.091,d+.114,z+1.732),
                      (x-.029,d+.094,z+1.612),(x-.049,d+.094,z+1.198),(x-.036,d+.111,z+.72),
                      (x+.113,d-.107,z+.667),(x+.18,d-.149,z+.599),(x+.197,d-.131,z+.535),
                      (x+.168,d-.117,z+.021),(x+.194,d-.044,z-.14),(x+.23,d+.018,z-.217)],.008)
    if i==1:
        u=b-.568
        rod('vent','cast2',(u,d+.541,z+.112),(u,d+.541,z+.95),.102,14)
        turn('vent','tin',(u,d+.541,z),[(.095,.844),(.111,.866),(.111,.947),(.106,.963),(.081,.972)],16)
        for q in (-1,1):
            rod('staple','iron',(u+.094*q,d+.541,z+.917),(u+.094*q,d+.541,z+1.101),.011)
        turn('vent','zinc',(u,d+.541,z),[(.173,1.03),(.184,1.047),(.181,1.076),(.035,1.178),(.002,1.18)],17)
        sag('coax','rubber',(x,d+.126,z+1.231),(u,d+.469,z+.846),.006,.106,19)

def rail_age():
    # Old straps where the cantilevered slab has been shored, soot and
    # rust in a local patch directly below the old splice.
    for j,x in enumerate((.52,2.483,5.303) if SIDE else (4.893,6.244,7.632)):
        z=base.UPPER_Z[1]-.146
        d=.051 if SIDE else -.904
        y=DEPTH[0] if SIDE else 0
        if j!=1:
            box('fishplate','iron',x,d-.009,z+.092,.147,.014,.082,.003,(0,.071,0))
            for q in (-1,1):
                rod('hex','zinc',(x+.048*q,d-.029,z+.092),(x+.048*q,d-.004,z+.092),.011,6)
        for k in range(12):
            dx=R.uniform(-.168,.16)
            h=R.uniform(.007,.034); w=R.uniform(.017,.059)
            relief('pitting','stain'+str(R.choice([0,1,4,4,5])),torn(x+dx,z+.037+.018*sin(k),w,h,.09,.369,8),
                   d-.003-k*.00015,.005)
        if j==1:
            box('channel','iron',x,(d+y)*.5,z-.019,.074,y-d,.047,.003)
            for q in (-1,1):
                box('channel','tin',x+.033*q,(d+y)*.5,z-.023,.012,y-d,.061,.002)
            box('plate','rust',x,y-.007,z-.083,.189,.021,.159,.003)
            rod('brace','iron',(x,y-.022,z-.141),(x,d+.088,z-.037),.017)
            for q in (-1,1):
                rod('hex','zinc',(x+.047*q,y-.025,z-.097),(x+.047*q,y,z-.097),.012,6)
    flush()


def abandoned_fitting():
    # A removed iron cleat left a rust shadow high on the lime pier. A few
    # turns of cotton-covered lead hang from the one remaining screw.
    x=.207
    relief('paint ghost','stain4',chip(x,2.851,.251,.142,.151),.043,.006)
    box('backplate','rust',x,.035,2.862,.202,.019,.083,.003,(0,-.047,0))
    for q in (-1,1):
        rod('fixing','iron',(x+q*.072,.013,2.862+.004*q),(x+q*.072,.036,2.862+.004*q),.014,6)
        rod('washer','zinc',(x+q*.072,.021,2.862+.004*q),(x+q*.072,.027,2.862+.004*q),.019,12)
    tube('hanger','iron',[(x,.041,2.861),(x,.014,2.852),(x,.011,2.861),(x-.003,.012,2.886)],.007,6)
    for j in range(3):
        pts=[]
        for i in range(36):
            t=tau*i/35
            pts.append((x+(.132+.009*j)*sin(t)*(.74-.208*cos(t))+.039*sin(t*.5),
                        .022+.005*j+.003*cos(2*t),2.86-(.16+.013*j)*(1-cos(t))-.01*sin(3*t)))
        tube('old braid','rubber' if j<2 else 'tie',pts,.0045,5)
    tube('old braid','tie',[(.205,.023,2.865),(.167,.025,2.671),(.11,.016,2.432),(.142,.019,2.368)],.004,5)
    for j in range(46):
        z=R.choice((1.643,1.91,2.104,2.89,3.064))+R.uniform(-.078,.082)
        u=R.uniform(.034,.386)
        w,h=R.uniform(.006,.041),R.uniform(.006,.044)
        relief('lime chips',R.choice(('stain3','stain1','stain4','stain2')),torn(u,z,w,h,.044,.46,9),
               .044-j*.000057,.006)
    for u,z,sgn in ((.137,2.89,-1),(.089,1.856,1),(.376,3.096,-1),(.334,2.165,-1)):
        path=[(u,.043,z)]
        for j in range(7):
            path.append((path[-1][0]+sgn*R.uniform(-.018,.027),.043,z+j*.039))
        tube('hairline','dirty',path,.00184,4)
    flush()

def drain_shoe():
    u=STREET[0]+.109
    v=Vector((0,-.18,-.133)).normalized()
    turn('spout','zinc',(u,-.289,.083),[(.053,-.043),(.062,-.034),(.061,-.025),(.057,-.018),
                                          (.058,.003),(.052,.009),(.049,.003),(.049,-.068)],19,v)
    for j in range(6):
        x=u+.017*(j-2.5)
        y=-.283+.023*(1-cos(.77*j))
        z=.034+.008*cos(.83*j)
        turn('cling','bead',(x,y,z),[(.001,-.009),(.006,-.006),(.006,0),(.003,.008)],7)
    # Thin lap seams down the exposed side, clipped under each pipe collar.
    tube('lap','tin',[(u-.039,-.13,.28),(u-.042,-.128,1.12),(u-.041,-.129,1.99),(u-.039,-.128,3.07)],.0045)
    flush()



def build():
    global COL,M,GROUP,SIDE,R
    with base.package('EAST') as COL:
        M={}; GROUP={}; CLAMPS.clear(); CORDS.clear(); R=random.Random(SEED)
        surfaces()
        fabrics()
        glazing()
        pottery()
        slipware()
        leaching()
        SIDE=False
        street()
        hangings()
        wiring()
        household()
        weather()
        joinery()
        terrace()
        odds()
        SIDE=True
        lane()
        parlour()
        hangings()
        wiring()
        household()
        weather()
        joinery()
        terrace()
        odds()
        # Surface repairs get their own stream so the room layouts stay stable.
        R=random.Random(REPAIR_SEED)
        rail_age()
        abandoned_fitting()
        SIDE=False
        rail_age()
        drain_shoe()

        R=random.Random(3186)
        after_market()
        yard()
        weather_band()
        shoulder()
        upstairs()
        rustwork()
        SIDE=True
        casement()
        garland()
        trailing_leads()
        flower_box()
        SIDE=False
        overflow()



def greens(x,y,z,a,sz,idx):
    # Drooping leaves, midrib and frilled ends on a bunch brought in from the market.
    dx,dy=cos(a),sin(a)
    arc=R.uniform(.019,.068)
    drop=R.uniform(.12,.243)
    def point(t,j):
        f=t*sz
        width=(.003+.031*sin(t*3.127)**.68)*(1+.43*sin(t*27+idx))*(.12+.88*min(1,t*2.1))
        w=width*j+.024*t*t*sin(t*6+idx)
        return (x+dx*f-dy*w,y+dy*f+dx*w,z+.126*t+arc*sin(pi*t)-drop*t*t+
                width*(.63*abs(j)+.27*sin(29*t+j)*j+.43*j*sin(t*6)))
    v=[point(i/15,j) for i in range(16) for j in (-1,-.35,0,.35,1)]
    part('tops').add('leaf'+str(idx%6),v,[(j,j+5,j+6,j+1) for j in range(75) if j%5!=4],True)
    strand('stalks','leaf5',[point(i/15,0) for i in range(15)],.0021)

def after_market():
    # Root vegetables and their discarded peelings. Different tilt on each shoulder.
    M['radish']=s._mat('EAST_daikon','#ddd2ac',.49,grain=19,depth=.00061,stretch=(1,1,5),wear='#9f9761',var=.48,coat=.29)
    M['shoot']=s._mat('EAST_shoot','#b5b463',.47,grain=18,depth=.00046,wear='#927c43',var=.61)
    M['indigo']=s._mat('EAST_indigo','#46678d',.72,grain=46,depth=.00055,stretch=(1,1,4),wear='#8197a2',var=.61)
    M['selvedge']=s._mat('EAST_selvedge','#d5cbb2',.62,grain=27,depth=.00049,var=.6)
    M['seal']=s._mat('EAST_faded seal','#ac4430',.59,grain=18,depth=.00064,wear='#cba070',var=.51)
    M['aluminium']=s._mat('EAST_oxidized','#b0b2a4',.32,.56,grain=15,depth=.00054,wear='#685848',var=.6,coat=.44)
    for j,(x,y,l,a) in enumerate(((5.988,-1.127,.287,-.5),(6.047,-1.135,.263,-1.83),(5.961,-1.116,.251,-2.55),(5.976,-1.059,.254,1.41),(6.049,-1.066,.256,.3))):
        p=Vector((x,y,.289))
        axis=Vector((.398*cos(a),.41*sin(a),1.)).normalized()
        f=R.uniform(.8,1.13)
        turn('daikon','radish',p,[(r*f,h*l) for r,h in ((.008,-.191),(.03,.29),(.039,.67),(.035,.883),(.029,.98),(.009,1))],10,axis,.05)
        turn('daikon','shoot',p,[(.034*f,.913*l),(.026*f,.989*l),(.008,1.028*l)],10,axis,.07)
        for k in range(1+j%3):
            greens(*(p+l*axis),a+(k-1)*.49,R.uniform(.107,.18),k+j+1)
    # Dipped cloth tucked over the basket behind the plant.
    g=Batch()
    for i in range(14):
        t=i/13
        for j in range(14):
            q=(j/13-.5)
            x=5.845+.284*q+.022*t*t
            y=-.793+.047*q*q-.025*sin(13*q+t*4)-.084*t+.112*max(0,1-3*t)**2
            z=.436+.023*sin(pi*t*2)-.225*t*t+.043*q+.017*sin(10*q+t)
            g.p.append((x,y,z))
            if i*j:
                g.add('selvedge' if i in (10,12) or j in (2,4) else 'indigo',[],[(-16,-15,-1,-2)],True)
    def flutter(x,y,z,k):
        t=max(0,.40-z)*5
        return (x+.019*t,y-.044*t*(1 if k else .25),z+.021*t*sin(x*24+k))
    flex(g,'indigo wipe',(5.828,-.823,.31),flutter,1.,4,.0024)
    # Aluminium dipper across the jar and a salvage wire cinched around the neck.
    turn('dipper','aluminium',(5.068,-.605,.556),[(.012,.0),(.054,.011),(.074,.042),(.078,.079),(.083,.085),(.078,.088),(.071,.041),(.052,.019),(.012,.008)],18,(.1,-.4,1))
    rod('dipper','wood3',(5.004,-.608,.61),(4.82,-.52,.858),.014)
    rod('dipper','aluminium',(4.991,-.601,.622),(5.03,-.618,.577),.017)
    for k in range(3):
        strand('jar repair','tie' if k==0 else 'stitch',[(5.02+.129*cos(a),-.591+.129*sin(a),.553+.009*k+.003*sin(2*a+k)) for a in [tau*i/28 for i in range(29)]],.0039)
    for k in range(2):
        strand('jar repair','stitch',[(4.93,-.682,.569),(4.92,-.735,.519),(4.895-.011*k,-.758,.452),(4.883-.027*k,-.773,.354+k*.041)],.004)
    # Repairs on the poles and a loose length of twine.
    for z in (1.078,1.122,1.142,1.169):
        strand('pole ties','stitch' if z<1.16 else 'tie',[(5.418+.148*cos(a),-.228+.063*sin(a),z+.021*cos(a)+.014*sin(a+z*54)) for a in [tau*i/18 for i in range(19)]],.007)
    strand('pole ties','stitch',[(5.36,-.289,1.164),(5.33,-.341,1.106),(5.31,-.357,.987),(5.318,-.343,.898)],.004)
    # Tea-stained repair and red paper remnants stuck to a split panel.
    box('mender','wood2',6.56,.012,1.456,.184,.051,.529,.002,(0,-.019,0))
    for u,z,w,h,a,i in ((6.56,1.467,.146,.251,-.12,1),(6.626,1.324,.083,.079,.21,2),(6.512,1.298,.085,.055,.33,1)):
        paper(u,-.014,z,w,h,a,i)
    box('mender','wood3',6.526,-.021,1.712,.15,.021,.043,.002,(0,-.064,0))
    for x in (6.47,6.583):
        rod('mender','iron',(x,-.037,1.712),(x,.021,1.712),.008)
    # Old cloth on the inner handle keeps the iron quiet.
    for i in range(4):
        x=6.417+.009*i
        strand('key wrap','seal' if i!=2 else 'stitch',[(x+.003*sin(a),-.109+.01*cos(a),.963+.008*sin(a)) for a in [k*tau/10 for k in range(11)]],.0041)
    for i in range(3):
        box('key collar','old brass',6.317,-.104,.931+.009*i,.067,.004,.003,.0008,(0,.19,0))
    # Broken bindings left tied to the new cane.
    for x,y,z,r in ((5.918,-1.089,.265,.196),(6.027,-1.091,.425,.161)):
        for a in (3.71,4.09,5.02):
            for k in range(R.randint(2,4)):
                t=a+k*.049
                strand('rim ties','stitch' if a!=4.09 else 'seal',[(x+(r+dr)*cos(t),y+(r+dr)*sin(t),z+h+.01*sin(t*3)-(.03*cos(t) if z>.4 else 0)) for dr,h in ((-.019,-.033),(-.017,.015),(.009,.024),(.013,-.013),(-.012,-.028))],.0042)
    flush()

def weather_band():
    # Damp retreats irregularly from the foot of the wall, leaving a soft
    # band of earth and green at the grout. Lower roughness below this line.
    for name,m in M.items():
        if not name.startswith(('clay','tile','reed','cast','paint','grey plank','wall','wood')): continue
        nt=m.node_tree; link=nt.links.new; new=nt.nodes.new; p=craft.principled(m)
        pos=new('ShaderNodeNewGeometry').outputs['Position']
        xyz=new('ShaderNodeSeparateXYZ'); link(pos,xyz.inputs[0])
        mask=craft._noise(nt,6.5,4,coords=pos).outputs['Fac']
        level=.28 if name.startswith(('tile','wall','paint','cast','wood')) else .154
        height=craft._math(nt,'MULTIPLY',mask,level*1.33)
        delta=craft._math(nt,'SUBTRACT',height,xyz.outputs['Z'])
        band=craft._math(nt,'MULTIPLY',delta,12.1,clamp=True)
        band=craft._math(nt,'MULTIPLY',band,.74)
        col=p.inputs['Base Color']
        link(craft._mix_color(nt,band,craft._source(nt,col),s.linear('#232a1a' if name.startswith('tile') else '#281e16')),col)
        r=p.inputs['Roughness']
        link(craft._math(nt,'MULTIPLY',craft._source(nt,r,'VALUE'),craft._math(nt,'SUBTRACT',1.,craft._math(nt,'MULTIPLY',band,.66))),r)

def yard():
    M['hose']=s._mat('EAST_rubber hose','#426452',.37,grain=22,depth=.0005,wear='#797159',var=.71,coat=.42)
    M['silt']=s._mat('EAST_silt','#27241e',.36,grain=23,depth=.0007,wear='#57523d',var=.6,coat=.3)
    # Wobbly loops left on a pile of pavers by the drain.
    for j,(dx,dy,ang) in enumerate(((0.,.021,.14),(-.014,-.005,-.19),(.013,-.014,.36))):
        box('salvage','brick'+str(j),4.789+dx,-.874+dy,.032+j*.064,.231,.117,.065,.008,(0,.009*j,ang))
    path=[(4.715,-.363,.015),(4.68,-.493,.013),(4.661,-.706,.016),(4.676,-.829,.086),(4.687,-.878,.206)]
    for i in range(96):
        a=i*tau/29+pi
        path.append((4.79+.116*cos(a)+.019*sin(a*.31),-.884+.088*sin(a)+.008*cos(a*.49),.209+.00083*i+.009*sin(2*a)))
    path.extend([(4.787,-1.016,.223),(4.771,-1.047,.189),(4.74,-1.042,.102),(4.718,-1.044,.08)])
    tube('hose','hose',path,.0116,7)
    rod('hose end','brass',path[-1],(4.688,-1.047,.053),.015)
    # A tin of brushes on the other side of the plant and a fallen lid.
    x,y=5.378,-1.168
    turn('tin can','aluminium',(x,y,.001),[(.049,0),(.056,.003),(.055,.143),(.058,.144),(.057,.151),(.052,.151),(.051,.05)],20,warp=.016)
    rod('tin can','soot',(x,y,.043),(x,y,.06),.052,14)
    for z in (.019,.055,.064,.115,.13):
        turn('bead rim','paint3' if z<.06 else 'aluminium',(x,y,z),[(.055,0),(.057,.002),(.055,.005)],18)
    for j in range(4):
        a=2.4*j
        v=Vector((.33*cos(a),.32*sin(a),1))
        p=Vector((x,y,.058))+v*(.174+R.random()*.117)
        rod('brushes','wood'+str(j),p,(x,y,.058),.008+j*.0006)
        rod('brushes','zinc',p,p+v*.021,.0117)
        rod('brushes','reed3' if j%2 else 'soot',p+v*.02,p+v*.055,.011)
    turn('lid','tin',(5.292,-1.287,.003),[(0,0),(.061,0),(.062,.016),(.058,.016),(.058,.004),(.001,.004)],19)
    # The old crate holds returnable glass, a loose cork, and glazed shards.
    for i,(x,y) in enumerate(((6.418,-.804),(6.379,-.714),(6.411,-.636),(6.419,-.539))):
        bottle(x,y,.361,.037,.298+.024*i,i)
    for j in range(6):
        x=R.uniform(5.41,5.67); y=R.uniform(-1.47,-1.132)
        m=R.choice(('clay1','clay3','tile3','paint4'))
        box('potsherd',m,x,y,.005,.029+.034*R.random(),.028,.009,.0016,(.08,.09,j*2.47))
    for x,y in ((4.731,-.579),(4.671,-.614),(5.174,-.953),(5.531,-1.441),(5.174,-1.53),(5.663,-1.283),(5.815,-1.358)):
        angle=R.uniform(0,tau)
        v=[]
        for j in range(8):
            t=j/7; w=.027*sin(pi*t)**.67
            l=t*.154
            for q in (-1,0,1):
                v.append((x+l*cos(angle)-q*w*sin(angle),y+l*sin(angle)+q*w*cos(angle),.0033+.009*(1-t)**3+.0037*sin(t*12)**2+.011*q*q*sin(t*5)**2))
        part('leaf litter').add(R.choice(('leaf1','leaf2','reed3','shoot','reed4')),v,[(k,k+3,k+4,k+1) for k in range(21) if k%3!=2],True)
    for x,y,r in ((5.02,-.591,.154),(5.313,-.759,.098),(4.976,-1.326,.148),(5.378,-1.168,.06),(5.918,-1.089,.143)):
        # Mud squeezed out from under the foot. The skirt fades into gaps.
        v=[(x+cos(a)*r*k,y+sin(a)*r*k,.0018+.0019*cos(7*a)*sin(11*a)) for a in [tau*i/44 for i in range(45)] for k in (.7,1.09+.04*sin(5*a)+.09*sin(9*a))]
        part('tidemark').add('silt',v,[(i,i+1,i+3,i+2) for i in range(0,88,2)],True)
    flush()

def shoulder():
    # Corroded flashing nailed on over the old letter slot, flattened edges.
    u,d,z=6.994,-.026,1.539
    box('patch','tin',u,d+.026,z,.292,.061,.369,.004,(0,-.052,0))
    relief('flashing','zinc',chip(u,z,.31,.398,.043),d-.01,.012)
    for j in range(4):
        x=u+(-1)**j*.123
        zz=z+(-1)**(j//2)*.167+R.uniform(-.014,.014)
        rod('square nail','rust',(x,d-.024,zz),(x,d+.092,zz),.011)
        relief('runs','rust',torn(x,zz-.041,.012,.084,.013,.51,12),d-.011,.002)
    for z in (1.554,1.58,1.606):
        box('vents','iron',u,d-.016,z,.172,.019,.012,.002,(.24,.012,0))
    for i,(x,z,a) in enumerate(((5.353,1.479,.18),(5.372,1.397,-.162),(6.94,1.409,-.101))):
        paper(x,-.013 if i<2 else d-.011,z,.106+.026*i,.151,a,2+i)
    wire=[(4.903,-.186,2.204),(5.17,-.049,2.19),(5.775,-.057,2.185),(6.348,-.043,2.187),(6.873,-.045,2.18),(7.404,-.071,2.166)]
    for j,p in enumerate(wire[1:]):
        sag('bell wire','rubber',wire[j],p,.006,.038+.026*(j%2),9)
        x,y,z=p
        box('bell clip','zinc',x,y,z,.027,.03,.063,.003,(0,.134*j,0))
        rod('bell clip','rust',(x,y-.025,z+.016),(x,.071,z+.016),.0065)
    flush()

def upstairs():
    # Cement and old oxide bleeding under the rail uprights.
    global SIDE
    for side in (True,False):
        SIDE=side
        y=.051 if side else -.904
        a,b=(.31,5.63) if side else (4.6,7.84)
        pitch=(b-a-.198)/9.
        for j in range(10 if side else 6):
            u=a+.099+pitch*j
            d=.191 if side else -.832
            box('shoe','rust' if j%3 else 'zinc',u,d,3.322,.079,.079,.049,.004,(0,0,.127*j))
            for k in range(3):
                zz=3.24+R.uniform(-.012,.03)
                x=u+R.uniform(-.047,.061)
                path=torn(x,zz,.045*R.random()+.016,.012+k*.009,.07,.61,11)
                depth=y-.029-.00031*k
                part('corrosion').add(R.choice(('cast0','stain4','dirty')),[(x,depth,z) for x,z in path],[tuple(range(11))])
            if j%2==0:
                box('splice','rust',u,d-.022,4.19,.048,.017,.156,.002,(0,.053,0))
                for z in (4.143,4.236):
                    rod('bolt','aluminium',(u,d-.033,z),(u,d-.049,z),.011,6)
            for k in range(5 if j!=1 else 14):
                x=u+R.uniform(-.15,.135); zz=3.212+R.uniform(-.038,.022)
                path=torn(x,zz,.018+.096*R.random(),R.uniform(.014,.043),.14,.51,11)
                part('bloom').add(R.choice(('cast2','stain4','cast0','cast3')),[(x,y-.0011-.00022*k,z) for x,z in path],[tuple(range(11))])
        # Second coat flaked off in long strips, interrupted by cement repairs.
        for j in range(8):
            x=a+.113+j*(b-a-.256)/8
            paint='cast'+str(R.choice((0,1,2,3)))
            w=(.237,.126,.36,.166,.219,.041,.302,.156)[j]+R.uniform(-.024,.009)
            ang=R.uniform(-.024,.017)
            if j in (1,4,5): continue
            box('segmented drip edge',paint,x+.09,y-.022,3.284,w,.027,.014,.002,(0,ang,0))
        flush()
    # A short plugged drain and a fresh tear at the corner of the slab.
    x=5.782
    turn('scupper','zinc',(x,-.965,3.222),[(.026,-.079),(.027,.055),(.03,.059),(.031,.066),(.023,.066),(.023,-.071)],18,(.021,-1,-.129))
    rod('hole','soot',(x,-.923,3.232),(x,-.931,3.232),.023,12)
    for j in range(4):
        h=.007+j*.002
        turn('bead','bead',(x-.015+j*.009,-1.027,3.19),[(.001,-h),(.005,-.004),(.003,.006)],7)
    for i in range(107):
        y=R.uniform(-.881,-.053)
        z=R.uniform(3.174,3.291)
        path=torn(y,z,R.uniform(.009,.073),R.uniform(.003,.016),-.22,.54,9)
        part('eroded corner').add(R.choice(('cast2','stain4','cast1','cast3','stain1','cast0')),[(4.6346-.000014*i,v,w) for v,w in path],[tuple(reversed(range(9)))])
    # Lead up the column. Straps seat the cable against the cast lip.
    for k in range(3):
        strand('service leads','rubber' if k else 'iron',[(4.829+.022*k,-.067,3.298),(4.831+.015*k,-.076,3.478),(4.808+.018*k,-.07,3.972),(4.791+.018*k,-.043,4.36),(4.793+.018*k,.015,4.648)],.007)
    for zz in (3.62,4.169):
        xx=4.834 if zz<4 else 4.81
        box('clip','zinc',xx,-.077,zz,.125,.021,.026,.004,(0,-.05,0))
        for u in (xx-.049,xx+.049):
            rod('bolts','rust',(u,-.101,zz),(u,.017,zz),.007)
    # A tea tin reused as a hanging planter on the front rail. Long arching
    # spider plant blades, pale centres and occasional brown tips.
    x,y,z=6.258,-.997,3.511
    turn('flower tin','paint4',(x,y,z),[(.086,0),(.097,.015),(.101,.179),(.109,.18),(.109,.196),(.098,.197),(.096,.156)],22,warp=.015)
    rod('earth','soot',(x,y,z+.139),(x,y,z+.177),.098,17)
    for q in (.013,.026,.16,.19):
        turn('turned rim','aluminium',(x,y,z+q),[(.099,-.004),(.105,0),(.103,.006)],20)
    for side in (-1,1):
        strand('halter','tie',[(x+side*.089,y-.014,z+.177),(x+side*.035,-.91,4.216),(x,-.854,4.269),(x,-.806,4.253),(x+side*.065,-.881,3.94),(x+side*.074,y+.055,z+.169)],.005)
    g=Batch()
    for i in range(27):
        a=i*2.399
        length=R.uniform(.125,.25)
        reach=R.uniform(.11,.223)
        droop=R.uniform(.014,.324)
        w=R.uniform(.011,.026)
        verts=[]
        for k in range(11):
            t=k/10
            r=.026+reach*t
            ww=w*(1-t**3)
            for q in (-1,-.29,.29,1):
                verts.append((x+r*cos(a)-q*ww*sin(a),min(-.865,y+r*sin(a)+q*ww*cos(a)),
                    z+.167+length*sin(2.9*t)-droop*t*t+.008*q*sin(5*t+i)+ww*.32*abs(q)))
        for j in range(3):
            g.add('leaf5' if j==1 else 'leaf'+str(i%5),verts,[(k+j,k+j+4,k+j+5,k+j+1) for k in range(0,40,4)],True)
    def pose(u,d,a,k):
        t=min(1.,math.hypot(u-x,d-y)/.25)
        return (u+.033*t*t,d-.019*t if k else d,a-.052*t*t if k else a+.018*sin(22*u)*t)
    flex(g,'spider',(x,y,z+.17),pose,1.,8)
    flush()

def rustwork():
    # A fan of rust below every retaining strap. Green drip paths on the lower glaze.
    for key,h in (('algae','#506031'),('oxide','#8a4527')):
        m=M[key]=s._mat('EAST_'+key,h,.63,grain=19,depth=.00131,stretch=(1.9,1.9,.36),wear='#514530',var=.89)
        nt=m.node_tree; link=nt.links.new; new=nt.nodes.new
        attr=new('ShaderNodeAttribute'); attr.attribute_name='depth'
        n=craft._noise(nt,54,4,coords=new('ShaderNodeNewGeometry').outputs['Position']).outputs['Fac']
        factor=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',n,.32,clamp=True),4,clamp=True)
        link(craft._math(nt,'MULTIPLY',factor,attr.outputs['Fac']),craft.principled(m).inputs['Alpha'])
    def trail(key,u,d,z,w,h,lean):
        g=Batch()
        weights=[]
        for j in range(11):
            t=j/10
            x=u+lean*math.sqrt(t)+R.uniform(-.005,.005)
            width=w*(1-t*.9)*R.uniform(.6,1.47)
            for q in (-1,-.37,.24,1):
                g.p.append((x+width*q,d,z-t*h))
                weights.append(.035 if abs(q)==1 else (1-t*t)*R.uniform(.73,1.45))
        g.add(key,[],[(i-44,i-40,i-39,i-43) for i in range(40) if i%4!=3])
        ob=g.mesh(key+' fall')
        ob.visible_shadow=False
        ob.data.attributes.new('depth','FLOAT','POINT').data.foreach_set('value',weights)
    for j,z in enumerate(CLAMPS):
        for k in range(6):
            x=4.709+R.uniform(-.044,.074)
            d=-.0345 if z<1.87 else -.0024
            if z<1.45: continue
            trail('oxide',x,d-k*.00036,z+.049,.044,.35+.135*R.random(),R.uniform(-.031,.134))
    for i in range(9):
        trail('algae',4.739+R.uniform(-.072,.192),-.0344-.00026*i,R.uniform(.59,1.522),.033,R.uniform(.21,.557),R.uniform(-.023,.048))

def casement():
    # Little access flap in the lower row. The loose gate is ajar and a lock
    # has been left through the staple rather than fastening both leaves.
    hinge=4.114
    def gate(f,h):
        return (hinge-.299*f,.246-.093*f,h)
    for i in (0,1):
        rod('wicket','paint2',gate(i,1.01),gate(i,1.518),.014,8)
        rod('wicket','iron',gate(0,1.015+.505*i),gate(1,1.015+.505*i),.014,8)
        rod('joint','rust',gate(0,1.066+.338*i),gate(0,1.133+.338*i),.022,10)
        rod('joint','brass',gate(0,1.126+.338*i),gate(0,1.144+.338*i),.022,10)
    for i in range(3):
        x=.225+.252*i
        v=[gate(x+.187*cos(a),1.27+.181*sin(a)) for a in [j*tau/17 for j in range(18)]]
        tube('spring cage','iron',v,.0065,6)
    box('staple','rust',3.812,.153,1.294,.041,.043,.132,.003,(0,.047,.151))
    box('padlock','old brass',3.809,.119,1.198,.087,.031,.074,.006,(.162,.18,.1))
    tube('shackle','aluminium',[(3.79,.12,1.234),(3.789,.12,1.27),(3.801,.123,1.287),(3.825,.13,1.286),(3.836,.129,1.27),(3.831,.126,1.218)],.006)
    rod('keyway','iron',(3.807,.096,1.195),(3.807,.106,1.195),.007)
    # Rust and paint blisters on the lower rail, flattened end of the track.
    for j in (0,1,2,3,4,6,7,8):
        u=3.2+j*1.98/13
        z=1.532
        turn('sleeves','rust',(u,.28,z),[(.014,-.04),(.017,-.033),(.016,.031),(.011,.038)],7)
        for k in range(2):
            x=u+.005*(-1)**k
            end=z-R.uniform(.09,.211)
            strand('iron tears','rust' if k else 'stain0',[(x,.269,z-.01),(x+.004,.271,z-.064),(x-.003,.275,end)],.0035)
        for k in range(4):
            x=u+R.uniform(-.077,.077)
            path=torn(x,z+R.uniform(-.012,.012),R.uniform(.019,.053),R.uniform(.006,.017),.05,.45,9)
            part('spalled rails').add('rust' if k%2 else 'paint4',[(x,.257-.00025*k,h) for x,h in path],[tuple(range(9))])
    # A roll of salvaged copper below the corner of the bright grille.
    for j in range(4):
        strand('winding','rust' if j<2 else 'iron',[(3.369+.008*j+.083*cos(t),.221+.009*sin(2*t+j),1.99+.115*sin(t)) for t in [tau*i/25 for i in range(26)]],.005)
    strand('twist','tie',[(3.382,.284,2.124),(3.39,.217,2.129),(3.406,.213,2.073),(3.418,.272,2.093)],.006)
    # Chipped lime ring on the pot, badly curled older leaves and dry litter.
    for u,d,z,r in ((3.609,.363,1.492,.076),):
        for k in range(24):
            a=R.uniform(pi,2*pi)
            za=z+r*1.253
            v=[(u+r*1.026*cos(a+q),d+r*1.026*sin(a+q),za+h) for q,h in ((0,.005),(.01,-R.uniform(.005,.013)),(.11,-.006),(.21,.005),(.13,.008))]
            part('salt flakes').add('stain2',v,[(0,1,2,3,4)])
        for k in range(4):
            a=k*2.397
            v=[(u+.026*cos(a)+cos(a)*x-sin(a)*y,d+.026*sin(a)+sin(a)*x+cos(a)*y,z+.09+h)
                   for x,y,h in ((-.016,0,0),(.013,-.013,.009),(.044,0,.003),(.023,.012,.005))]
            part('litter').add('reed4',v,[(0,1,2),(0,2,3)])
    # Extra shoots growing towards the light through the opening.
    g=Batch()
    p=Vector((3.609,.357,1.574))
    for i in range(9):
        a=i*2.399
        v=Vector((cos(a),.33*sin(a),0))
        side=Vector((-sin(a),.67*cos(a),0))
        h=R.uniform(.125,.326)
        up=Vector((0,0,1))
        blade=R.uniform(.111,.178)
        q=p+up*h+v*.066
        g.add('leaf1',[p-.002*side,p+.002*side,q+.002*side,q-.002*side],[(0,1,2,3)])
        vs=[]
        for j in range(9):
            t=j/8
            for k in (-1,0,1):
                width=.037*sin(t*3.1)**.7
                if j==4 and k==-1 and i%2: width*=.32
                vs.append(q+v*(t*blade)+side*k*width+up*(.054*sin(t*pi)+.016*sin(k*4+t*4)*t-t*t*blade*(1 if i%2 else .5)))
        g.add(('leaf1','leaf5','reed4','leaf2','leaf0','leaf3')[i%6],vs,[(j,j+3,j+4,j+1) for j in range(24) if j%3!=2],True)
    def nod(x,y,z,k):
        w=max(0,min(1,(z-p.z)*3.31))
        return (x+.029*w*sin(x*24+k),y-.021*w,z-.047*w*w*(1 if k else -.26))
    flex(g,'shoots',p,nod,1,6,.0009)
    # One replacement is old wired glass, with a small shattered corner.
    for i in range(12):
        u=4.708+.041*i
        z=.874+.044*i
        rod('wired glass','iron',(u,.510,.88),(u,.510,1.354),.00134,4)
        rod('wired glass','iron',(4.708,.509,z),(5.155,.509,z+.008),.00131,4)
    for j in range(4):
        a=j*1.247
        strand('crack','iron',[(4.815+t*cos(a)+.008*sin(t*110),.507,1.157+t*sin(a)) for t in (.0,.014,.056,.073,.121)],.002)
    # Thin rivulets held at the glass. Millimetre round beads at the foot.
    for j in range(39):
        u=R.uniform(3.254,4.935)
        if min(abs(u-x) for x in (3.2,3.695,4.19,4.685,5.18))<.045: continue
        z=R.choice((1.366,1.876,2.383))-R.uniform(.051,.215)
        d=.5107
        length=R.uniform(.027,.24)
        path=[(u+R.uniform(-.003,.003),d,z-length*k/6) for k in range(7)]
        strand('glass trails','bead',path,R.uniform(.0011,.0027))
        turn('dew','bead',path[-1],[(.001,-.008),(.005,-.004),(.004,0),(.001,.016)],6)
    flush()

def garland():
    # A dozen peppers under the roof in the moving air. The pod and calyx
    # share the motion of the string, bending more towards their free ends.
    for i,h in enumerate(('#a6391b','#762319','#bf4925','#84341f')):
        M['pepper'+str(i)]=s._mat('EAST_drying pepper',h,.41,grain=27,depth=.00072,stretch=(2,2,.21),wear='#69421f',coat=.43,var=.74)
    pin=Vector((4.003,.247,2.238))
    tube('hook','iron',[(4.003,.279,2.214),pin,(4.003,.223,2.252),(4.003,.211,2.232),(4.003,.214,2.187)],.006)
    g=Batch()
    def axis(t): return pin+Vector((.035*t+.006*sin(t*15),-.038*t-.006*sin(t*7),-.451*t))
    tube('braid','stitch',[axis(t/15) for t in range(16)],.005)
    cord=GROUP.pop(('braid',0)); g.add('stitch',cord.p,cord.f,True)
    for i in range(15):
        t=.17+i*.058
        p=axis(t); a=i*2.399
        length=R.uniform(.078,.143)
        v=Vector((cos(a),sin(a),0))
        across=Vector((-sin(a),cos(a),0))
        up=Vector((0,0,1))
        q=p+v*R.uniform(.012,.037)-up*.021
        g.add('reed3',[p+.003*across,p-.003*across,q-.003*across,q+.003*across],[(0,1,2,3)])
        vs=[]
        for j,r in enumerate((.004,.013,.016,.014,.012,.009,.006,.003,.0002)):
            st=j/8
            c=q+v*(.047*sin(st*2.15))+across*(.011*sin(st*5))+up*(-st*length)
            for k in range(7):
                b=k*tau/7
                vs.append(c+r*(1+.16*sin(b*3+j))*(across*cos(b)+v*sin(b)))
        g.add('pepper'+str(i%4),vs,[(j*7+k,j*7+(k+1)%7,j*7+7+(k+1)%7,j*7+7+k) for j in range(1,8) for k in range(7)],True)
        g.add('leaf2',vs[:14],[(k,(k+1)%7,(k+1)%7+7,k+7) for k in range(7)],True)
    def swing(x,y,z,k):
        t=max(0,(pin.z-z)/.55)
        if not k: return (x+.104*t,y-.049*t,z+.013*t)
        return (x-.051*t,y-.022*t*sin(t*3),z+.005*t)
    flex(g,'drying string',pin,swing,1.,8)
    flush()

def trailing_leads():
    # Small brown bakelite junction and loops of cotton flex at the meter.
    for i,(x,z) in enumerate(((3.056,2.414),(2.518,2.297))):
        box('switch','wood2',x,.421,z,.149,.04,.199,.004,(0,.072,0))
        box('switch','rust' if i else 'paint2',x,.36,z,.116,.088,.142,.008,(0,-.016,0))
        box('switch','iron',x,.312,z,.086,.014,.116,.004,(0,.104,0))
        for h in (-.044,.044): rod('screw','zinc',(x,.299,z+h),(x,.317,z+h),.0075,7)
        for j in range(3):
            v=[]
            off=.029*(j-1)
            for k in range(17):
                t=k/16
                p=Vector((x+off+(2.752-x)*t,.366-.046*t-.11*sin(t*pi),z-.06+(2.07-z)*t-(.063+.046*j)*sin(pi*t)))
                for l in range(5):
                    v.append(p+Vector((.005*sin(l*tau/5),.005*cos(l*tau/5),.002*sin(l*tau/5))))
            g=Batch()
            g.add('rubber' if j!=1 else 'tin',v,[(k*5+l,k*5+(l+1)%5,k*5+5+(l+1)%5,k*5+5+l) for k in range(16) for l in range(5)],True)
            def swing(u,d,h,k):
                free=sin(pi*max(0,min(1,(u-x-off)/(2.752-x))))
                return (u+.012*free,d+(.024 if k else -.021)*free,h-.016*k*free)
            flex(g,'loop',(x,.357,z),swing,1,j*6+i*8)
    flush()

def flower_box():
    # Lined packing case rescued as a window box. It sits on the slab in
    # the blue reflection, against the uprights below the blind.
    u=1.948
    for z in (3.336,3.415,3.489):
        box('case','wood5' if z<3.4 else 'paint2',u,.231,z,.968,.023,.067,.002,(0,(z-3.4)*.14,0))
    for q in (-1,1):
        box('case','wood4',u+.461*q,.319,3.406,.021,.189,.215,.003)
        box('case','rust',u+.423*q,.217,3.397,.037,.014,.221,.002,(0,q*.038,0))
    box('soil','soot',u,.324,3.482,.92,.173,.027,.002)
    for j in range(5):
        x=u-.35+.178*j
        path=[(x,.305,3.484),(x+.061,.277,3.624+j%2*.116),
              (x+.032,.221,3.811+j%2*.109),(x-.014,.246,3.921+j*.053)]
        runner(path,j+11,12+j)
    # White porcelain cable guides and a cord strung between the uprights.
    for x in (.409,2.116,2.683):
        box('old bracket','rust',x,.156,4.187,.061,.046,.184,.003,(0,.064,0))
        turn('guide','china',(x,.128,4.209),[(.032,-.018),(.033,-.009),(.021,-.004),(.021,.011),(.029,.022),(.017,.03)],11,(0,-1,0))
        rod('pin','rust',(x,.086,4.209),(x,.214,4.209),.007)
    sag('line','tie',(.409,.127,4.209),(2.116,.127,4.209),.005,.128)
    for j,x in enumerate((.584,.68,1.176,1.341,1.925)):
        t=(x-.409)/1.707
        z=4.209-.512*t*(1-t)
        box('clothespin','wood3' if j!=1 else 'paint3',x,.118,z+.015,.015,.024,.087,.002,(0,.333*sin(j*4.+1),0))
    # A lime scab beside the spigot, old tin guard tied through the rail.
    brickscar(.268,.046,3.715,.157,.287,6)
    mineral(.178,.046,4.671,.234,1.362,7)
    for x,z in ((3.009,1.158),(2.938,1.102),(.213,.728)):
        d=.012 if x<.4 else .406
        strand('hairline','soot',[(x+.019*sin(2.44*i+.31),d,z+i*.014) for i in range(8)],.00196)
    # Narrow torn rag marking the loose end of the cage.
    pin=Vector((4.56,.258,1.544))
    g=Batch()
    for i in range(17):
        t=i/16
        for j in range(8):
            v=j/7-.5
            g.p.append((pin.x+.124*v+.013*t*sin(8*t),pin.y-.018-.024*t+.012*cos(11*v+2*t)+.01*t*cos(9*t),
                        pin.z+.013-t*(.277+.045*sin(5*v)+.026*sin(18*v))))
            if i*j:
                g.add('stitch' if i in (12,14) else 'indigo',[],[(-10,-9,-1,-2)],True)
    def motion(x,y,z,k):
        t=max(0,(pin.z-z)/.34)
        return (x+t*(.056 if k else -.043),y-.033*t,z+.013*t)
    flex(g,'tie cloth',pin,motion,.86,11,.002)
    strand('wire loop','tie',[(4.521,.279,1.51),(4.518,.238,1.542),(4.552,.226,1.514),(4.612,.269,1.521)],.006)
    flush()

def overflow():
    # A little water at the lower pipe shoe. Narrow strings change in width
    # and reach as each pulse dies back. Stop just at the flagstone.
    M['stream']=s._mat('EAST_flowing water','#91adad',.093,.27,grain=33,depth=.0004,stretch=(1,1,.52),coat=.95,var=.71)
    for j in range(3):
        x=4.695+.012*j
        y=-.287-.002*j
        origin=Vector((x,y,.057))
        g=Batch()
        for i in range(10):
            t=i/9
            c=origin+Vector((.005*cos(6*t+j),-.066*t+.009*t*sin(j*4+t*2),.002-.029*t-.03*t*t))
            for k in range(7):
                a=k*tau/7
                r=(.0068+.007*(j==1))*(1-.41*t+.22*sin(t*16+j))
                g.p.append(c+Vector((r*cos(a),-.57*r*sin(a),.71*r*sin(a))))
        g.add('stream',[],[(i*7+k-70,i*7+(k+1)%7-70,i*7+(k+1)%7-63,i*7+k-63) for k in range(7) for i in range(9)],True)
        ob=g.mesh('drain pulse',pivot=origin)
        for f in range(-5,137,3):
            k=.5+.5*sin(.126*f+j*.17+sin(f*.22))
            ob.scale=(.12+1.13*k,.39+k*.85+.061*sin(f+j),.985)
            ob.keyframe_insert('scale',frame=f+j)
    # A fallen radish, fine taproot and one folded leaf by the tipped basket.
    axis=Vector((.855,-.476,.066)).normalized()
    u=Vector((5.323,-1.367,.027))
    turn('lost radish','radish',u,[(.002,0),(.019,.042),(.036,.141),(.033,.191),(.022,.208)],15,axis,.052)
    turn('lost radish','shoot',u,[(.034,.191),(.025,.209),(.007,.22)],15,axis,.07)
    strand('root','stitch',[u,u-Vector((.025,-.008,.016)),u-Vector((.048,-.009,.024)),u-Vector((.061,-.002,.024))],.003)
    for j in range(3):
        v=[]
        for k in range(11):
            t=k/10
            x,y,z=u+axis*.219
            for q in (-1,0,1):
                w=.031*sin(t*3.14)**.68*(1+.257*sin(t*26+j))
                v.append((x+.123*t+q*w*(j-1),y+.076*(1-j)*t+q*w,z*(1-t)+.009*t+.034*sin(t*pi)+w*.43*abs(q)))
        part('greens').add('leaf'+str(j+1),v,[(k,k+3,k+4,k+1) for k in range(30) if k%3!=2],True)
    flush()
