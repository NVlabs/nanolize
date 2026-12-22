"""CHINA | The wash end of the elm bench.
World metres, +Y into the room. Bench-relative dimensions in mm in this file.
No external assets or handlers. S2, especially frames 94-120, looks almost level.
"""
import math, random
from math import sin, cos, pi, tau, sqrt
import bpy
from mathutils import Vector, Euler
import numpy as np
import base, shared as s

P = 'CHINA_'
SEED = 180945
SAUCERS, CUPS, STICKS, SPOONS = 5, 3, 23, 6
PEGS, TURNS, TACKS, BRISTLES = 14, 17, 8, 37
BEADS, SPECKS, GRAINS, LEAVES = 63, 37, 13, 4
STAINED = {(0,0), (0,4), (1,0), (1,1)}
CHIPS = {(0,1): -1.08, (0,5): -2.48, (1,2): -1.96}
ZERO = s.ZERO
Z = base.BENCH_TOP
X0, Y0 = base.BENCH_X[0], base.PREP_END
WIDTH = (base.BENCH_X[1] - X0)*1000
DEPTH = (base.DRY_END - Y0)*1000

# Loose goods are measured in mm from the SW corner of CHINA. Radians.
RACK_POS=(WIDTH-112,DEPTH-148,0)
RACK_ANGLE=.204
PEG_X=(-75,-48,-21,5,31,57,75)
POT_POS=(WIDTH-80,87,0)
DARK_ENDS=(0,2,7,16,22)
CADDY_POS=(61,389,0)
# Each tuple gives centre x, y, radius, height and whether inverted.
CUP_LAYOUT=((69,63,29,47,True),(50,144,25.8,52,False),(36,264,26,43,False))
BRUSH_START=(CUP_LAYOUT[2][0]+3, CUP_LAYOUT[2][1]-2.16, 7.89)
BRUSH_LEAN=(-.155,.485)
RAG_POS=(216,57,0)
# The hook position is relative to the rack. Drop times are detachment frames.
DROP_TIMES=(35,105)
HOOK=(-83,66,145)
# Gusts for the two ends of the little cotton tie.
CORD_KEYS=((1,.03),(14,-.04),(23,.051),(39,.19),(46,.009),(52,.085),
           (66,-.024),(82,.015),(92,.11),(97,.072),(102,.22),
           (107,.153),(113,.018),(119,.046),(123,.033))

FRAYS=9
PLATE_DEW=(17,8,12,6,4)
SPOON_DEW=(3,7,6,3,4,3)
TRAY_BEADS=24


# Geometry helpers convert once from local mm to scene metres.
def mm(p):
    return tuple(v*.001 for v in p)
def xyz(x,y,z=0):
    return (X0+.001*x, Y0+.001*y, Z+.001*z)
def empty(name,p,rot=ZERO,root=None):
    return s._obj(P+name,None,mm(p) if root else xyz(*p),rot,root,C)
def turned(name,section,mats,pos=ZERO,rot=ZERO,root=None,n=56,warp=None):
    return s._turn(P+name,[(.001*r,.001*z,*k) for r,z,*k in section],mats,
                   mm(pos) if root else xyz(*pos),rot,root,C,n,warp)
def surface(name,col,*args,**kw):
    return s._mat(P+name,col,*args,**kw)

def palette():
    global clay,stain
    stain=surface('tea stained biscuit','#705B4F',.74,grain=111,depth=.00018,wear='#664638',var=.5)
    clay=surface('stoneware crumb','#AD8767',.64,grain=244,depth=.00017,var=.64)

def simplify_bowl(ob):
    """Keep every ring, 128 radial steps, and the full extent of the brushwork.
    Sample the supplied geometry directly, including its throwing irregularities.
    """
    leaf=ob.children[0]
    def read(me):
        arr=np.empty(len(me.vertices)*3,dtype='f')
        me.vertices.foreach_get('co',arr)
        return arr.reshape(-1,3)
    me=ob.data
    v=read(me)
    rings=(len(v)-2)//256
    v2=np.vstack((v[:1],v[1:-1:2],v[-1:]))
    n=128
    f=[]
    # The two poles have only one vertex each.
    for j in range(rings+1):
        for i in range(n):
            k=(i+1)%n
            b=j*n+1
            if j==0: f.append((0,b+k,b+i))
            elif j==rings: f.append((b+i-n,b+k-n,b))
            else: f.append((b+i-n,b+k-n,b+k,b+i))
    indices=np.empty(len(me.polygons),dtype='i')
    me.polygons.foreach_get('material_index',indices)
    me.clear_geometry()
    me.from_pydata(v2.tolist(),[],f)
    me.polygons.foreach_set('material_index',indices[::2].copy())
    me.polygons.foreach_set('use_smooth',[True]*len(f))
    me.update()
    paint=leaf.data
    vv=read(paint).reshape(-1,37,7,3)[:,::2,::2,:].reshape(-1,3)
    faces=[]
    for k in range(0,len(vv),76):
        for j in range(18):
            for i in range(3):
                a=k+4*j+i
                faces.append((a,a+4,a+5,a+1))
    paint.clear_geometry()
    paint.from_pydata(vv.tolist(),[],faces)
    paint.polygons.foreach_set('use_smooth',[True]*len(faces))
    paint.update()
    return leaf

def edge_chip(o,angle):
    # A short crescent knocked out of the lip, with a dry granular core.
    me=o.data
    me.materials.append(clay)
    for v in me.vertices:
        x,y,z=v.co
        if z<.054: continue
        a=math.atan2(y,x)-angle
        t=math.atan2(sin(a),cos(a))/.099
        if abs(t)>=1: continue
        f=(1-t*t)*min(1,(z-.054)/.006)
        v.co.z-=.00415*f
        v.co.x-=cos(angle)*.00085*f
        v.co.y-=sin(angle)*.00085*f
    me.update()
    for face in me.polygons:
        x,y,z=face.center
        if z<.055: continue
        a=math.atan2(y,x)-angle
        if abs(math.atan2(sin(a),cos(a)))<.066 and math.hypot(x,y)>.0774:
            face.material_index=3
            face.use_smooth=False

def ceramic_rings(me):
    v=np.empty(len(me.vertices)*3,dtype='f')
    me.vertices.foreach_get('co',v)
    return v.reshape(-1,3)*1000

def set_rings(me,v):
    me.vertices.foreach_set('co',np.asarray(v*.001,dtype='f').ravel())
    me.update()

def wheel_marks(ob,j,i):
    """The brush rides up and down on the wheel. Vary the stripe width and
    let the clay at the mouth slump slightly, leaving the spray area intact.
    All dimensions here in mm relative to the shared profile.
    """
    p=ceramic_rings(ob.data)
    ring=p[1:-1].reshape(-1,128,3)
    a=np.arange(128)*tau/128
    phase=i*2.49+j*3.73
    # Preserve both blue bands: slightly thinner, wider, higher or lower.
    lift=((-1.33,.83,-.05,-1.19,.49,-.51),(.60,-1.55,.86,-.78))[j][i]
    swell=((.37,-.38,.64,-.52,.24,-.23),(-.28,.2,-.37,.65))[j][i]
    for k,w in [(21,-.42),(22,-.73),(23,-1),(24,1)]:
        dr=lift+.41*sin(phase)+w*(swell+.34*np.sin(2*a+phase)+.23*np.sin(a*6+3*phase))
        if k<23: dr*=.46
        dr+=.37*np.cos(3*a+phase*2)
        ring[k-1,:,0]+=.282*dr*np.cos(a)
        ring[k-1,:,1]+=.282*dr*np.sin(a)
        ring[k-1,:,2]+=dr
    # Keep the seat profile beneath the flare unchanged on the uppermost bowls.
    top=i==(5 if not j else 3)
    dip=(1.88 if top else .68)*np.cos(a+ob.rotation_euler.z+.38*j+.31*i+(pi if i%2 else 0))
    dip+=.31*np.sin(4*a+phase)+.13*np.sin(7*a+phase)
    z=ring[:,:,2]
    z+=np.clip((z-(49.5 if top else 42))/(11 if top else 18),0,1)*dip
    set_rings(ob.data,p)

def fit_above(lower,upper):
    # Fit each inner shoulder to the actual pot above. Sample each upper ring
    # along the lower pot's spokes, then interpolate radially at the seat height.
    p=ceramic_rings(lower.data)
    r=p[1:-1].reshape(-1,128,3)
    u=ceramic_rings(upper.data)[1:-1].reshape(-1,128,3)[10:25].copy()
    a=np.arange(128)*tau/128
    angle=upper.rotation_euler.z-lower.rotation_euler.z
    offset=(lower.rotation_euler.to_matrix().transposed()@(upper.location-lower.location))*1000
    xx=u[:,:,0]*cos(angle)-u[:,:,1]*sin(angle)+offset.x
    yy=u[:,:,0]*sin(angle)+u[:,:,1]*cos(angle)+offset.y
    phi=np.arctan2(yy,xx)
    def spoke(values):
        return np.array([np.interp(a,q,row,period=tau) for q,row in zip(phi,values)])
    rr=spoke(np.hypot(xx,yy))
    zz=spoke(u[:,:,2]+offset.z)
    for k in range(30,43):
        row=r[k-1]
        z=row[:,2]
        h=np.maximum(0,(zz<=z).sum(axis=0)-1)
        idx=np.arange(128)
        t=(z-zz[h,idx])/(zz[h+1,idx]-zz[h,idx])
        target=rr[h,idx]*(1-t)+rr[h+1,idx]*t
        dr=np.maximum(0,target+.072-np.hypot(row[:,0],row[:,1]))
        row[:,0]+=dr*np.cos(a)
        row[:,1]+=dr*np.sin(a)
    set_rings(lower.data,p)

def kiln_finish(ob,j,i):
    # Two older replacements with different hand decoration between bands.
    if (j,i) in ((0,2),(1,1)):
        p=Paint(ob,'bowl',[blue,wash,copper,ochre])
        rng=random.Random(SEED+903+j)
        for k in range(23 if j==0 else 17):
            x=tau*78*k/(23 if j==0 else 17)+rng.uniform(-1,1)
            if j==0:
                # Pairs of little cobalt commas on a cool glaze.
                p.stroke(x-5,56.6,x+.7,59.7,1.41,.64,0,.12,6)
                p.stroke(x+1,56.6,x+6,59.5,1.15,.34,1,.13,6)
            else:
                # Iron red berries and curling leaves on an old buff pot.
                p.stroke(x-8,58,x-2,56,1.46,.20,0,.11,6)
                p.stroke(x+2,56,x+8,58,1.65,-.16,0,.11,6)
                p.stroke(x-.47,55,x+.79,59.1,2.18,-.24,2,.15,6,.38)
        p.finish('paired commas' if j==0 else 'row of berries')
    if i==0:
        p=Paint(ob,'bowl',[stain,clay])
        # A faint old split in one body, iron pinpricks on both.
        if j==0:
            path=[(-38,61),(-38.6,58.4),(-37.3,56),(-37.6,51),(-39,49.3),(-39.7,45.4),
                  (-43,40),(-43,36.2),(-41.2,34.1),(-40,30),(-40.2,27),(-38.2,23)]
            for k,((x,y),(u,v)) in enumerate(zip(path,path[1:])):
                p.stroke(x,y,u,v,.49-.028*k,.13*cos(k),0,.118,4,.11)
        rng=random.Random(SEED+1103+j)
        for k in range(24):
            x=rng.uniform(-206,210)
            z=rng.uniform(21,55)
            p.stroke(x,z,x+rng.uniform(.56,1.81),z+.81,rng.uniform(.29,.84),0,k%2,.136,4)
        p.finish('kiln flecks and old craze')

def stacks():
    global white,blue
    # Fractional millimetre eccentricity. Keep bottom foot at survey exactly.
    phases=((-0.24,.27,.42,-.98,-.25,.65),(.36,-.18,-.29,.46))
    offsets=(((0,0),(-.24,.13),(-.42,.12),(-.79,.24),(-.54,.01),(-.88,-.06)),
             ((0,0),(.25,-.09),(.54,-.01),(.83,.15)))
    warm=surface('ochre tinted rice','#E1C294',.23,grain=71,depth=.000071,coat=.45,var=.22)
    cool=surface('rice ash glaze','#CFDCD3',.21,grain=52,depth=.00005,coat=.55,var=.19)
    iron=surface('faint ink','#557BA8',.25,grain=64,depth=.00004,coat=.5,var=.63)
    dark=surface('pooled ink','#193569',.19,grain=76,depth=.000057,coat=.6,var=.53)
    tea_crazing(warm,.31)
    tea_crazing(cool,.22)
    master=paint=None
    for j,(x,y,count) in enumerate(base.STACKS):
        row=[]
        for i in range(count):
            dx,dy=mm(offsets[j][i])
            a=phases[j][i]
            name=P+'stack%d_%d_'%(j+1,i+1)
            ob=s.bowl((x+dx,y+dy,Z+i*base.STACK_RISE),(0,0,a),name,C)
            if master is None:
                sprig=simplify_bowl(ob)
                master=ob.data.copy()
                paint=sprig.data
                white,blue,_=master.materials
            else:
                sprig=ob.children[0]
                old=ob.data
                oldpaint=sprig.data
                discard=list(old.materials)
                ob.data=master.copy()
                sprig.data=paint
                for m in (old,oldpaint): bpy.data.meshes.remove(m)
                for m in discard:
                    if not m.users: bpy.data.materials.remove(m)
            ob.data.name=name+'turned bowl'
            ob.data.materials[0]={(1,1):warm,(0,2):cool}.get((j,i),white)
            ob.data.materials[1]=((blue,iron,dark,blue,iron,blue),(blue,dark,iron,dark))[j][i]
            if (j,i) in STAINED: ob.data.materials[2]=stain
            wheel_marks(ob,j,i)
            if (j,i) in CHIPS: edge_chip(ob,CHIPS[j,i]-a)
            if row: fit_above(row[-1],ob)
            row.append(ob)
        for i,ob in enumerate(row):
            kiln_finish(ob,j,i)
    bpy.data.meshes.remove(master)

# Companion glazes are fired a little greener, greyer or warmer than the landmark bowls.
def equipment_materials():
    global elm,bamboo,honey,fibre,lacquer,tin,rust,wire,celadon,copper,aubergine,cream,teal,water,soak
    elm=surface('dark oil wood','#74422C',.47,grain=32,depth=.00033,stretch=(.32,5,5),wear='#A06636',var=.53,coat=.19)
    bamboo=surface('split bamboo','#A67741',.46,grain=55,depth=.00019,stretch=(4,4,.17),wear='#774024',var=.48)
    honey=surface('gold cane','#C99454',.42,grain=41,depth=.00023,stretch=(5,5,.18),wear='#965E37',var=.44)
    fibre=surface('twine','#CEAB6D',.61,grain=83,depth=.00025,var=.52)
    lacquer=surface('sienna shellac','#923728',.35,grain=83,depth=.00012,wear='#A0673E',coat=.5)
    tin=surface('pewter','#999893',.31,.78,44,.00021,wear='#69503A')
    rust=surface('exposed iron','#684738',.56,.44,89,.0004,wear='#472E26')
    wire=surface('plated wire','#959388',.26,.91,18,.00019,wear='#6C4A39',var=.45)
    celadon=surface('longquan grey green','#A6BFAD',.23,grain=46,depth=.000044,coat=.54,var=.17)
    teal=surface('deep green enamel','#345D58',.29,.06,72,.00012,wear='#6D736F',coat=.48)
    copper=surface('iron red','#A7462C',.27,grain=96,depth=.00005,coat=.4,var=.44)
    aubergine=surface('dark oxide','#4F332F',.26,grain=111,depth=.00006,coat=.5,var=.41)
    cream=surface('old ivory','#E4D2B6',.28,grain=46,depth=.000034,coat=.47,var=.16)
    water=surface('rinse water','#E8F4EE',.063,coat=.2)
    glass=water.node_tree.nodes.get('Principled BSDF')
    glass.inputs['Transmission Weight'].default_value=.92
    glass.inputs['IOR'].default_value=1.333
    glass.inputs['Coat IOR'].default_value=1.333
    soak=surface('cold tea stain','#573626',.14,grain=55,depth=.000064,coat=.58,var=.38)

def box(name,root,m,pos,size,bevel=1,rot=ZERO):
    return s._box(P+name,root,m,mm(pos),mm(size),.001*bevel,rot)

def mesh(name,root,mats,verts,faces,idx=None,smooth=True):
    o=s._mesh(P+name,[mm(v) for v in verts],faces,mats[0],parent=root,col=C,smooth=smooth)
    for m in mats[1:]: o.data.materials.append(m)
    if idx is not None: o.data.polygons.foreach_set('material_index',idx)
    return o

class Wires:
    """Round or tapered sweeps, stored as one static mesh per assembly."""
    def __init__(self,name,root,mats):
        self.name,self.root,self.mats=name,root,mats
        self.v,self.f,self.idx=[],[],[]
    def add(self,pts,r,mat=0,sides=7,loop=False):
        points=[Vector(p) for p in pts]
        f=self.f
        start=len(self.v)
        n=len(points)
        u=None
        for j,p in enumerate(points):
            a=points[j-1] if j or loop else p
            b=points[(j+1)%n] if (j+1<n or loop) else p
            t=(b-a).normalized()
            if u is None: u=t.orthogonal().normalized()
            else: u=(u-t.dot(u)*t).normalized()
            v=t.cross(u)
            rad=r[j] if isinstance(r,(tuple,list)) else r
            for k in range(sides):
                angle=k*tau/sides
                self.v.append(p+rad*(cos(angle)*u+sin(angle)*v))
        for j in range(n if loop else n-1):
            for k in range(sides):
                a=start+sides*j
                b=start+sides*((j+1)%n)
                m=(k+1)%sides
                f.append((a+k,a+m,b+m,b+k))
                self.idx.append(mat)
        if not loop:
            f.append(tuple(start+i for i in reversed(range(sides))))
            f.append(tuple(len(self.v)-sides+i for i in range(sides)))
            self.idx.extend([mat,mat])
    def finish(self):
        return mesh(self.name,self.root,self.mats,self.v,self.f,self.idx)

# Rolled enamel tray and the two bowed rails above it.
def tray(root):
    v,f,idx=[],[],[]
    profile=[(-10,0,0),(-7,0,0),(-4,.6,0),(-3,2,0),(-1,9,1),(.5,10,1),
             (1.6,11.4,1),(1.1,12.7,1),(0,13,1),(-1.5,12.5,1),(-2.3,10.5,0),
             (-4.2,2.7,0),(-5.5,1.7,0),(-10,1.7,0)]
    for j,(d,h,mat) in enumerate(profile):
        for a in range(4):
            for i in range(7):
                t=(a+i/6)*pi/2
                v.append(((72 if a in (0,3) else -61.3)+(12+d)*cos(t),
                          (67 if a<2 else -67)+(12+d)*sin(t),h+.28*sin(3*t)*h/13))
        if j:
            for k in range(28):
                a=(j-1)*28+k
                b=(j-1)*28+(k+1)%28
                f.append((a,b,b+28,a+28))
                idx.append(profile[j-1][2])
    f.append(tuple(range(27,-1,-1)))
    f.append(tuple(range(len(v)-28,len(v))))
    idx.extend([0,0])
    mesh('shallow enamel drip tray',root,[teal,tin],v,f,idx)
    for x in (-57.8,61):
        box('drip tray cross skid',root,elm,(x,0,8.4),(17.5,128,13.6),1.7)
    for side in (-1,1):
        ob=box('bowed rack bearer',root,elm,(0,side*39,23),(160,15,16),1.4)
        # Add longitudinal sections before the bevel for a wet, sagging rail.
        v,f=[],[]
        for k in range(17):
            x=k/8-1
            for y,z in ((-7.5,-8),(7.5,-8),(7.5,8),(-7.5,8)):
                v.append((80*x,y+1.1*sin(4*x+side),z+1.5*side*(x*x-.6)+.47*sin(8*x+side)))
            if k:
                for j in range(4):
                    a=4*(k-1)+j
                    b=4*(k-1)+(j+1)%4
                    f.append((a,b,b+4,a+4))
        f.extend([(3,2,1,0),(64,65,66,67)])
        me=ob.data
        me.clear_geometry()
        me.from_pydata([mm(a) for a in v],[],f)
        me.update()
    for i in range(TACKS):
        x=(-64,-57,57,64)[i%4]
        y=(-1 if i<4 else 1)*39
        h=31+1.5*(1 if y>0 else -1)*((x/80)**2-.6)+.47*sin(x/10+(1 if y>0 else -1))
        turned('battered tin tack',[(0,-1),(1.55,-1),(1.76,.18),(1.16,.7),(0,.85)],
               [tin if i not in (2,7) else rust],(x,y,h),root=root,n=12)

def pegs(root):
    rng=random.Random(SEED+10)
    for i in range(PEGS):
        x=PEG_X[i%7]
        side=-1 if i<7 else 1
        y=39*side+rng.uniform(-1.2,1.2)
        if i==5:
            # Old front socket, missing dowel, then a replacement mounted to the side.
            turned('vacant socket',[(0,0),(3.4,0),(3.8,1.7),(3.5,2.1),(2.9,2,1),(2.7,.95,1),(0,.95)],
                   [elm,aubergine],(x,y,30.2),root=root,n=18)
            x+=7.6
            y+=2.6
        h=rng.uniform(56,77)
        # Short sawn pegs let adjacent lips tip almost together.
        if i in (1,8): h=32 if i==1 else 42
        if i in (3,10): h=42
        if i in (5,12): h=33
        if i==6: h=39
        if i==0: h=69
        turned('rack pin',[(0,-7),(3.7,-7),(3.7,4),(3.55,h-5),(3.5,h-1),(3,h-.3),
                           (2.2,h,1),(0,h+.1)],[honey if i in (5,7,9) else bamboo,fibre],
               (x,y,30),(rng.uniform(-.043,.043),rng.uniform(-.016,.011),0),root,16)

def saucers(root):
    # Shallow plates banked towards camera left; stand the rims on both rails.
    for j in range(SAUCERS):
        glaze=(cream,white,celadon,white,cream)[j]
        band=(blue,copper,aubergine,blue,teal)[j]
        r=(71,74,68,72,69)[j]
        section=[(0,2.4),(21,2.4),(23,1.9),(23.6,.35,2),(24,0,2),(26.3,0,2),(27,.45),
                 (27.8,2.7),(30,3),(39,3.5),(48,4.8),(56,7.2),(r-6,10.9),(r-3,11.8,1),
                 (r-1.3,12.2,1 if j in (1,3,4) else 0),(r-.4,12.6,1 if j in (0,3,4) else 0),(r,13.6,1),(r-.28,14.6,1),(r-1.2,15.3,1),
                 (r-2.1,15.4),(r-3.8,15.15,1),(r-5.3,14.83),(r-8,14.15),(52,10.6),
                 (44,8.8),(40,8,1),(38.5,7.82),(35,7.3),(31,7),(21,6.7),(0,6.6)]
        # Local Z toward -X; slight change of lean as the plates were put away.
        tilt=(-.052,-.037,.103,.004,.188)[j]
        t=math.sqrt(r*r-33.2**2)
        cx=PEG_X[j]+(10,12,7,8,8)[j]+13.8+t*sin(tilt)
        cz=30.55+t*cos(tilt)-13.65*sin(tilt)+(.934,.788,-.012,.362,.622)[j]
        cy=(-.826,1.188,2.139,1.806,2.422)[j]  # settle on the bowed rails
        def warp(rad,z,a,k):
            return rad+.00029*sin(3*a+j)*min(1,rad/.055),z+.00034*sin(a*4+j*2)*min(1,rad/.065)
        dish=turned('standing saucer',section,[glaze,band,clay],(cx,cy,cz),
                    (0,-pi/2+tilt,(.035,-.03,.03,-.01,.03)[j]),root,80,warp)
        # Rotation about the potter's wheel axis, independent of the rack lean.
        dish.rotation_euler.rotate_axis('Z',(-.29,-1.24,1.88,.44,-2.5)[j])
        plate_paint(dish,j,r)
        if j==0: saucer_repair(dish,r)
    return root

def saucer_repair(dish,r):
    # A short hairline and three traditional dark metal staples over the break.
    w=Wires('riveted repair',dish,[aubergine,rust])
    w.add([(22,-16,7),(27,-20,7.38),(32,-21.6,7.86),(32,-24,8.15),
           (37,-27,9.31),(40,-29,10.05),(41,-32,10.68),(46,-36,12.72),
           (49,-39.1,14.3),(51.2,-39,14.67),(54,-43,15.63),(55,-44,15.3),
           (55.4,-44.4,13.55)],.66,0,6)
    for x,y,z in ((34,-25,8.5),(42,-33,11.1),(49,-39,14.1)):
        w.add([(x-3,y-4,z-.7),(x-3,y-4,z+.9),(x-2.7,y-3.7,z+1.3),
               (x+2.67,y+3.7,z+1.43),(x+3,y+4,z+.9),(x+3,y+4,z-.8)],1.13,1)
    w.finish()

def plate_rack():
    rack=empty('rack',RACK_POS,(0,0,RACK_ANGLE))
    tray(rack)
    pegs(rack)
    saucers(rack)
    return rack


def holder():
    root=empty('pierced brush pot',POT_POS)
    # Bottom and collar are continuous with the openwork tube.
    turned('drain foot',[(0,4),(35,4),(37,3),(37,.4,1),(38,0,1),(41.3,0,1),(42,1,1),
        (42.6,6,1),(43.15,7.8),(43.15,9),(42.6,10),(42.5,27,1),(42.5,28),
        (37.5,28),(37.5,10),(36,8.5),(0,8.5)],[bamboo,elm],root=root,n=64)
    turned('hand cut collar',[(37.5,113),(42.5,113),(42.5,129),(43,132,2),(43.45,134,2),
        (43.32,136.7),(42.67,137.6,1),(38.45,137.66,1),(37.84,137.1),(37.5,135),(37.5,113)],
        [bamboo,honey,elm],root=root,n=64)
    v,f,idx=[],[],[]
    # Each port has its own bevel and interior. Alternating sloped rows.
    seg=16
    for k,(z0,z1) in enumerate(((28,50),(50,92),(92,113))):
        for j in range(seg):
            mid=(z1+z0)/2
            height=z1-mid
            for ring in range(6):
                scale=(1,.78,.685,.675,.745,1)[ring]
                r=(42.5,42.5,41.65,38.15,37.5,37.5)[ring]
                n=12
                baseidx=len(v)
                for i in range(n):
                    a=i*tau/n
                    u,w=cos(a),sin(a)
                    if ring in (0,5):
                        # Map circular sample sequence to perimeter including corners.
                        u,w=((1,0),(1,.5),(1,1),(0,1),(-1,1),(-1,.5),
                             (-1,0),(-1,-.5),(-1,-1),(0,-1),(1,-1),(1,-.5))[i]
                    elif k==1:
                        u=.80*u+.23*w
                        w=math.copysign(abs(w)**.63,w)*1.086
                    else:
                        d=abs(u)+abs(w)
                        u,w=u/d,w/d
                    angle=.13+tau/seg*(j+.5*u*scale)
                    v.append((r*cos(angle),r*sin(angle),mid+w*height*scale))
                if ring:
                    for i in range(n):
                        a=baseidx+i
                        b=baseidx+(i+1)%n
                        f.append((a-n,b-n,b,a))
                        idx.append((0,0 if (j+2*k)%7 else 1,1,2,2,0)[ring])
    mesh('carved lozenges and ports',root,[bamboo,honey,elm],v,f,idx)
    pot_ties(root)
    return root

def pot_ties(root):
    w=Wires('slipping pot lash',root,[fibre,lacquer,aubergine,honey])
    for i in range(10):
        pts=[]
        for j in range(56):
            a=j*tau/56
            h=(12.5 if i<5 else 119)+(i%5)*2.21+.4*cos(2*a+.1*i)
            r=43.37+.19*sin(7*a+.33*i)
            if i==5:
                # One loosened loop below the barrel knot.
                slip=(.5+.5*cos(a+1.7))**2
                h-=12*slip
                r+=1.6*slip
            pts.append((r*cos(a),r*sin(a),h))
        w.add(pts,1.14,(2,1,1,1,3,0,0,2,0,0)[i],6,True)
    for z in (16,123):
        a=-2.16 if z>50 else -.52
        for dx in (-.045,0,.045):
            w.add([(r*cos(a+dx+b),r*sin(a+dx+b),z+dz)
                   for r,b,dz in ((42,-.025,-6),(44,-.023,-5.4),(45.4,0,-4),
                                   (45,.025,4),(44,.025,6),(42,.04,7))],1.26,0)
    w.add([(-25,-38,122),(-26,-39,117),(-28,-38,110),(-27,-40,104),(-25,-42,101)],
          [1.1,1.04,1.1,.82,.36],0)
    w.finish()

def stick_distribution():
    # For each candidate, compare cross-sections at equal heights, including the
    # mouth of the cylinder. Fan the ends, but keep them within the surveyed box.
    rng=random.Random(SEED+32)
    placed=[]
    for i in range(STICKS):
        h=rng.uniform(207,265)-(15 if i in (4,12) else 0)
        best=-1e6
        for trial in range(2500):
            if i<2:
                # First pair laid askew against opposite sides of the cut collar.
                a=(-3.04 if not i else .29)+rng.uniform(-.09,.14)
                foot_r=rng.uniform(-17,-3)
            else:
                a=rng.uniform(-pi,pi)
                foot_r=rng.uniform(-9,18)
            r=rng.uniform(30.5,32.45) if i<15 else rng.uniform(9,24.7)
            phase=rng.uniform(-11,11)
            bx,by=foot_r*cos(a)-phase*sin(a),foot_r*sin(a)+phase*cos(a)
            dx,dy=(r*cos(a)-bx)/129.2,(r*sin(a)-by)/129.2
            tx,ty=bx+h*dx,by+h*dy
            if tx>64 or tx< -89 or ty < -79: continue
            score=100
            for x,y,u,v,k in placed:
                rx,ry=x-bx,y-by
                ux,uy=u-dx,v-dy
                z=max(0,min(min(h,k),-(rx*ux+ry*uy)/max(.0000001,ux*ux+uy*uy)))
                gap=math.hypot(rx+ux*z,ry+uy*z)-(4.39+min(1,z/192)*4.7)
                score=min(score,gap)
                if score<best: break
            if score>best:
                best=score
                new=(bx,by,dx,dy,h)
            if best>.04: break
        if i==STICKS-1:
            # Last stick leans almost upright against the southern lip.
            new=(.955,-26.104,.07434,-.02714,259)
        placed.append(new)
    return [(Vector((x,y)),h,Vector((x+h*dx,y+h*dy))) for x,y,dx,dy,h in placed]

def chopsticks(root):
    rng=random.Random(SEED+72)
    ebony=surface('dark bamboo','#734527',.37,grain=82,stretch=(4,4,.27),depth=.00013,coat=.24,var=.34)
    tea=surface('scorched chopstick butt','#48271C',.49,grain=66,depth=.00016,
                stretch=(3,4,.41),wear='#7D5231',var=.63)
    ends=surface('split cane endgrain','#D2B376',.54,grain=233,depth=.00015,var=.35)
    for i,(foot,h,t) in enumerate(stick_distribution()):
        axis=Vector((t.x-foot.x,t.y-foot.y,h))
        l=axis.length
        rot=axis.to_track_quat('Z','Y') @ Euler((0,0,rng.uniform(0,pi/2))).to_quaternion()
        dark=i in DARK_ENDS
        tint=rng.choice((bamboo,honey,honey,ebony))
        band=lacquer if i in (3,4,9,11,14) else (aubergine if i%4==0 else tint)
        top=tea if dark else (teal if i in (5,11,15) else (lacquer if i in (3,9) else tint))
        mats=[tint,band,top,ends]
        if i in (0,7,22):
            mats[1]=(bamboo,elm,lacquer)[(0,7,22).index(i)]
        # Planed square tops with eased corners, thinning into the round tips.
        section=[(.00,1.43,0),(.75,1.93,0),(l*.119,2.24,0),(l*.52,3.03,0),
                 (l-33,3.43,2),(l-24,3.49,1),(l-22.5,3.51,2),(l-21,3.50,1),
                 (l-15,3.53,2),(l-1.4,3.61,2),(l-.4,3.37,2),(l,2.98,2 if dark else 3)]
        v,f,idx=[],[],[]
        for j,(z,r,c) in enumerate(section):
            for k in range(12):
                a=(k+.5)*tau/12
                e=1-.61*min(1,z/(l*.76))
                x=math.copysign(abs(cos(a))**e,cos(a))
                y=math.copysign(abs(sin(a))**e,sin(a))
                # Off-square knife cuts on the butt, rubbed bevels, wavering
                # bands. A few old sticks have a deeper split at the end.
                rise=.0
                width=r
                if 4<=j<=8:
                    rise=.35*sin(a*2+i)+.14*sin(a*4+2*i)
                    if dark and j==4:
                        rise+=3.65*cos(a+i)+2.24*sin(5*a+i)+1.24*sin(3*a-.7*i)
                    if i in (1,7,10,13,21) and j in (5,6,7,8):
                        rise+=1.88*sin(i*3.18)
                if j>=9:
                    wear=max(0,cos(a-2.37*i))**6
                    rise=.73*sin(a+.9*i)+.15*sin(3*a+i*.5)
                    if i in (0,5,6,9,18,21):
                        rise-=(1.7+.58*sin(5*i))*wear
                        width-=.45*wear
                v.append((width*x,width*y,z+rise))
            if j:
                for k in range(12):
                    a=12*(j-1)+k
                    b=12*(j-1)+(k+1)%12
                    f.append((a,b,b+12,a+12))
                    mat=section[j-1][2]
                    if j in (10,11) and (i+2*k)%7<2: mat=3
                    if j==7 and i in (0,1,3,11,15,21,22): mat=3
                    if j==9 and i in (0,4,16,22) and k in (0,7): mat=0
                    idx.append(mat)
        f.extend([tuple(range(11,-1,-1)),tuple(range(len(v)-12,len(v)))])
        idx.extend([2,section[-1][2]])
        stick=mesh('bamboo chopstick %02d'%(i+1),root,mats,v,f,idx)
        stick.location=mm((foot.x,foot.y,8.38))
        stick.rotation_euler=rot.to_euler()


# A short wire caddy at the aisle edge. Drip feet bunched just above its mesh.
def drying_hoop():
    root=empty('cutlery drain',CADDY_POS,(0,0,-.436))
    w=Wires('coiled wire drying hoop',root,[wire,tin,rust])
    for r,z,t in ((40,5.9,1.9),(40.4,11,1.1),(44.2,47,1.3),(46.2,68,2.13),(45.7,64,1.06)):
        w.add([(r*cos(a),r*sin(a),z+.76*sin(a*3)) for a in (i*tau/48 for i in range(48))],t,0,8,True)
    for i in range(12):
        a=i*tau/12
        w.add([(r*cos(a+d),r*sin(a+d),z) for r,z,d in
               ((40,6,-.16),(41,6.7,-.13),(42,9,-.12),(46.1,64,0),(46,68,0),
                (46,70,.04),(45.6,70,.08),(44,69,.09),(43.1,64,.1))],1.26,1 if i%5 else 2)
        if i%4==0:
            w.add([(r*cos(a+d),r*sin(a+d),z) for r,z,d in
                   ((40,9,-.17),(41,3,-.16),(41,1.5,-.13),(41,1.5,.10),(41,3,.12),(40,9,.14))],1.55,2)
    for off in range(-36,37,6):
        d=sqrt(40**2-off**2)
        w.add([(-d,off,6),(0,off,5.5),(d,off,6)],.83,1,6)
        w.add([(off,-d,4.6),(off,0,4.2),(off,d,4.6)],.8,0,6)
    # Dividers nip the handles just below the neck, with a little sag.
    for span in (
        [(-38.9,-24.5,68),(-38.4,-19,68),(-38.1,-10,68),(-38,9,68),(-38.65,25.3,68)],
        [(35,-30.1,68),(34.57,-11,68),(34.46,0,68),(36.9,16,68),(37.5,26.6,68)],
        [(-33.5,31.6,67),(-12,30.7,67.5),(0,30,68),(16,30.7,68),(33.6,31.7,68)],
        [(-46,.2,66),(-25,-1.7,66.4),(-4,-.85,65),(21,3.7,65),(45.5,4.8,66)],
        [(-12,-44.4,66),(-11.5,-23,65.4),(-12.4,0,64),(-11.5,19,64.8),(-12,30.8,67)],
        [(14,-44.1,66),(14.5,-23,65),(13.3,0,63.9),(13.5,19,64.9),(14,30.3,67)]
        ):
        w.add(span,1.29,1,8)
    w.finish()
    # Dark solder menisci where the galv wire has been patched at the rim.
    joints=BeadBatch('solder spots', [tin,rust],root)
    for i in (2,3,7,8,9,11):
        a=i*tau/12
        joints.add((46.35*cos(a),46.35*sin(a),67.8+.65*sin(a*3)),(2.44,2.9,2.78),i%2,(0,0,a),9,5,.11)
    joints.finish()
    return root

def spoons(root):
    # Handle to scoop. At each station the cross-section is a closed glazed
    # channel with a rounded rim. Local -Y looks into its concavity.
    guide=[(0,3,0,.8),(1,6,.2,1.7),(3,7.6,.6,2.3),(7,8.1,1.2,2.55),
           (16,7.7,2.3,2.7),(35,6.55,4,3.3),(54,6.8,6,3.7),(61,7.5,6.7,4.3),
           (67,9,7.3,5.1),(72,11.2,8.3,6),(76,14,9.6,8.3),(82,17.7,11.9,10.2),
           (89,20.3,14.3,12),(97,21.6,16.6,13.2),(105,21.3,17.6,13.7),
           (112,20.2,18.3,13.6),(118,18.3,17.9,12.8),(124,15,16.5,11.4),
           (129,10.5,13.4,8.7),(132,7.1,10.2,5.5),(133.8,4.5,7.8,3),
           (134.6,2.3,6.4,1),(135.15,.45,5.5,.2)]
    places=[(-9,-10,-.299,.14,-.33,.96),(-2,-21,-.002,.309,-.35,.89),(12,-6,.261,.047,.56,1.027),
            (-13,3,-.215,-.04,-.27,.912),(-1,13,.008,-.109,.04,1.09),(14,5,.218,-.06,.40,.967)]
    for i in range(SPOONS):
        x,y,lean,pitch,yaw,scale=places[i]
        v,f,idx=[],[],[]
        # Outward normals on the front face point towards -Y.
        for j,(z,width,back,d) in enumerate(guide):
            cross=[]
            for k in range(13):
                t=k/6-1
                cross.append(((width-.41)*t,back-(d-.15)*abs(t)**2.7,0))
            cross.extend([(width+.28,back-d+.45,1),(width+.82,back-d+1.35,1)])
            for k in range(13):
                t=1-k/6
                cross.append(((width+.61)*t,back+2.72-(d+.21)*abs(t)**2.64,0))
            cross.extend([(-width-.82,back-d+1.35,1),(-width-.28,back-d+.45,1)])
            n=len(cross)
            for k,(u,w,m) in enumerate(cross):
                v.append((u,w,z*scale))
                if j:
                    a=(j-1)*n+k
                    b=(j-1)*n+(k+1)%n
                    f.append((a,b,b+n,a+n))
                    idx.append(1 if k in (11,12,13,14,27,28,29,0) or j==3 or j==22 else 0)
        f.extend((tuple(range(n-1,-1,-1)),tuple(range(len(v)-n,len(v)))))
        idx.extend((1,1))
        mats=[(celadon,teal),(cream,blue),(white,blue),(white,blue),(cream,copper),(white,blue)][i]
        ob=mesh('hollow porcelain spoon %d'%i,root,mats,v,f,idx)
        rotation=Euler((pitch,lean,yaw),'ZYX')
        ob.rotation_euler=rotation.to_matrix().to_euler()
        low=min((ob.rotation_euler.to_matrix()@Vector(p)).z for p in v)
        ob.location=mm((x,y,6.25-low-(.49,.16,.36,.03,.42,.035)[i]))
        spoon_paint(ob,i,scale)

def cups():
    for j,(x,y,r,h,invert) in enumerate(CUP_LAYOUT[:CUPS]):
        body=(white,celadon,aubergine)[j]
        edge=(blue,teal,cream)[j]
        belly=(.82,.86,.96)[j]
        profile=[(0,3),(r*.48,3),(r*.51,2),(r*.512,.45,2),(r*.53,0,2),(r*.61,0,2),
                 (r*.635,.62),(r*.65,3),(r*.68,4,1),(r*.70,5),(r*.71,6,1),(r*.72,7.1),
                 (r*belly,h*.35),(r*(belly+.042),h*.57),(r*.958,h-9,1),(r*.966,h-7.5),
                 (r*.99,h-4,1),(r,h-2.1,1),(r-.33,h-.82),(r-1.1,h-.14),(r-1.87,h),
                 (r-2.7,h-.45),(r-3.2,h-1.4),(r-3.36,h-3,1),(r-3.63,h-4.5),
                 (r*(belly+.042)-3,h*.57),(r*belly-3,h*.35),(r*.71-3,8),(r*.54,6.7),(0,6.25)]
        def wobble(r,z,a,k):
            return r+.00034*cos(7*a+j)*min(1,z/.01),z+.00016*cos(4*a+j)*min(1,z/.012)
        cup=turned('inverted tea cup' if invert else 'tea cup',profile,[body,edge,stain if j==0 else clay],
               (x,y,h+.045 if invert else 0),(pi if invert else 0,0,.65*j),n=64,warp=wobble)
        cup_paint(cup,j)


# Small goods in the wet strip in front of the china.

def tea_brush():
    ux,uy=BRUSH_LEAN
    axis=Vector((ux,uy,sqrt(1-ux*ux-uy*uy)))
    root=empty('little tea brush',Vector(BRUSH_START)+124*axis,axis.to_track_quat('Z','Y').to_euler())
    # The little brush is drying in the old brown cup, its heel on the bottom.
    turned('brush at rest',[(0,-124),(3.1,-124),(4.8,-122),(6.9,-120),
        (7.5,-117),(7.56,-110,1),(7.45,-107),(6.87,-105),(5.48,-83),
        (5.67,-61),(7.87,-36),(8.5,-29,1),(8.5,-26),(8.7,-17),(9.1,-4),(9,-.65),(8.45,0),(0,0)],
        [elm,lacquer],root=root,n=30)
    w=Wires('tea brush whipping',root,[fibre,lacquer,aubergine])
    for j in range(TURNS-10):
        z=-16+j*1.86
        w.add([(9.29*cos(a),9.29*sin(a),z+.33*sin(a+.3*j))
               for a in (tau*i/26 for i in range(26))],.99,1 if j in (1,5) else 0,6,True)
    w.finish()
    stiff=surface('horsehair','#B38559',.58,grain=208,depth=.000074,stretch=(5,5,.6),var=.66)
    dark=surface('wet bristle','#80512E',.44,grain=135,depth=.000084,stretch=(5,5,.42),var=.58)
    glint=surface('bleached bristle','#D7BC88',.61,grain=229,depth=.000043,stretch=(3,3,.47),var=.42)
    w=Wires('horsehair bundles',root,[stiff,dark,glint,fibre])
    hair=Wires('loose horsehair',root,[stiff,dark,glint])
    detail=random.Random(SEED+10)
    rng=random.Random(SEED+8)
    for j in range(BRISTLES):
        a=j*2.39996
        r=7.32*sqrt(j/BRISTLES)
        h=rng.uniform(29,36)-r*.2+sin(1.4*a)*2.1
        x,y=r*cos(a),r*sin(a)
        pts=[]
        for t in (0,.28,.73,1):
            pts.append((min(8.63+.74*t,x+.31*x*t*t+1.14*t*t),
                         y+.68*y*t*t+rng.uniform(-.45,.45)*t,
                         h*t-1.18))
        w.add(pts,[1.58,1.76,1.87,rng.uniform(.74,1.36)],rng.choice((0,0,0,1,2,3)),7)
        for k in range(5):
            theta=k*tau/5+detail.uniform(-.24,.24)
            drift=detail.uniform(1.41,2.79)
            extra=detail.uniform(-1,4)
            hair.add([Vector(p)+Vector((q*cos(theta),q*sin(theta),l))
                      for p,q,l in zip(pts,(1.23,1.72,1.75,drift),(0,0,.5*extra,extra))],
                     [.35,.44,.41,.24],detail.choice((0,0,1,2)),5)
    w.finish()
    hair.finish()

def muslin():
    # Wrung scrap of woven cotton. Rolled, twisted in the middle, crumpled
    # outward at each end. Damp lower edge flattens onto the elm.
    cloth=surface('unbleached muslin','#B7A589',.82,grain=96,depth=.00031,wear='#917560',var=.21)
    bluegrey=surface('woven selvedge','#63767A',.79,grain=85,depth=.00024,wear='#757061')
    root=empty('cotton rag',RAG_POS,(0,0,-.074))
    v,f,idx=[],[],[]
    n,m=84,53
    for j in range(n+1):
        u=j/n
        x=220*(u-.5)
        middle=11*sin(u*6.25)+5*cos(11*u)
        w=12+10*(2*u-1)**2+3*sin(15*u)
        h=12+3.4*cos(u*9)
        for k in range(m+1):
            t=k/m
            a=t*9.63+8*u+1.04*sin(u*7)+.44*sin(12*t+4*u)
            r=.47+.58*t+.17*sin(11*pi*t+19*u)+.09*sin(t*68+.38*sin(x*.14))
            z=1+h*(1+r*sin(a))+.6*sin(t*21+u*55)
            v.append((x+3*sin(15*t+u*21)+1.5*cos(31*t+u*27),
                      middle+w*r*cos(a),max(.14,z)+.15*cos(k*.4)))
            if k and j:
                a=j*(m+1)+k
                f.append((a-m-2,a-1,a,a-m-1))
                idx.append(int(k in (2,4,m-2) or j in (2,4,5,n-2)))
    o=mesh('twisted damp cloth',root,[cloth,bluegrey],v,f,idx)
    mod=o.modifiers.new(P+'selvedge thickness','SOLIDIFY')
    mod.thickness=.00041
    mod.offset=0
    return root

class BeadBatch:
    """Ellipsoid scatter, optionally a flatter, irregular footprint on a surface."""
    def __init__(self,name,mats,root=None):
        self.name,self.mats,self.root=name,mats,root
        self.v,self.f,self.idx=[],[],[]
    def add(self,p,r,mat=0,rot=ZERO,n=10,k=6,lump=0,cap=False):
        mx=Euler(rot).to_matrix()
        phase=p[0]*.91+p[1]*.05
        q=len(self.v)
        for j in range(k+1):
            a=(j/k-.5)*pi if not cap else (j/k)*pi/2
            for i in range(n):
                b=tau*i/n
                d=max(.014,cos(a))*(1+lump*(sin(3*b+phase)+.64*cos(5*b-3*phase)+.45*cos(8*b)))
                v=mx@Vector((r[0]*d*cos(b),r[1]*d*sin(b),r[2]*sin(a)))
                self.v.append(Vector(p)+v)
                if j:
                    a0=q+(j-1)*n+i
                    b0=q+(j-1)*n+(i+1)%n
                    self.f.append((a0,b0,b0+n,a0+n))
                    self.idx.append(mat)
        self.f.extend([tuple(range(q+n-1,q-1,-1)),tuple(range(q+k*n,q+(k+1)*n))])
        self.idx.extend([mat,mat])
    def finish(self):
        return mesh(self.name,self.root,self.mats,self.v,self.f,self.idx)

def tea_debris(bench):
    tea=surface('soaked Oolong','#52442C',.41,grain=138,depth=.00032,wear='#2F251E',coat=.36)
    bits=BeadBatch('spilled tea and caught leaves',[tea,aubergine,soak],bench)
    rng=random.Random(SEED+16)
    for i in range(GRAINS):
        x,y=(88,146) if i>4 else (77,220)
        r=rng.uniform(.65,1.81)
        bits.add((x+rng.gauss(0,9),y+rng.gauss(0,11),r*.53),(r,r*1.45,r*.56),rng.randrange(3),
                 (.15,rng.uniform(-.33,.33),rng.uniform(0,pi)),8,4,.18)
    for i in range(LEAVES):
        x,y=((36,239),(83,143),(94,130),(51,245))[i]
        wet_leaf(bench,(x,y,0),rng.uniform(-1.3,1.3),rng.uniform(11.5,17.8),i,tea)
    bits.finish()

def droplets(bench):
    rng=random.Random(SEED+24)
    beads=BeadBatch('capillary beads on ink lips',[tube_reflection('rim pinlights',.91)],bench)
    for i in range(BEADS):
        j=i%2
        x,y,count=base.STACKS[j]
        level=rng.randrange(count)
        a=rng.uniform(-2.98,.07)
        r=rng.uniform(.65,1.82)
        h=rng.uniform(54,60.6)
        rr=78.2+(h-54)*.282+.18*r
        beads.add(((x-X0)*1000+rr*cos(a),(y-Y0)*1000+rr*sin(a),h+level*base.STACK_RISE*1000),
                  (r*.76,r,r*rng.uniform(1,2.28)),0,(0,.23,a),10,6,.046)
    beads.finish()
    specks=BeadBatch('wet specks',[water],bench)
    films=BeadBatch('tea and water wicked into elm',[soak],bench)
    centres=((130,165),(495,237),(69,261),(513,115),(125,317))
    for i in range(SPECKS):
        x,y=centres[i%len(centres)]
        h=rng.uniform(.42,1.13)
        r=rng.uniform(.87,3.7)
        x+=rng.gauss(0,13)
        y+=rng.gauss(0,16)
        specks.add((x,y,.018),(r,r*1.18,h),n=10,k=4,lump=.09,cap=True)
        films.add((x,y,.001),(r*1.28,r*1.81,.078),n=13,k=3,lump=.17,cap=True)
    for x,y,count in base.STACKS:
        films.add(((x-X0)*1000,(y-Y0)*1000,.005),(39,44,.117),n=42,k=3,lump=.16,cap=True)
    films.add((514,355,.008),(10.1,17.8,.12),n=28,k=4,lump=.16,cap=True)
    films.finish()
    specks.finish()


def linear_keys(ob,label):
    action=ob.animation_data.action
    action.name=P+label
    # Blender 4.5 may combine object and shape animation into two slots of
    # the same action. action.fcurves only exposes the first slot.
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points:
                        key.interpolation='LINEAR'

def key_transform(o,f,p,size):
    o.location=mm(p)
    o.scale=size
    o.keyframe_insert('location',frame=f)
    o.keyframe_insert('scale',frame=f)


def tube_reflection(name,gain):
    """Subpixel reflection of the overhead tube in water. The moving droplet
    only covers a few pixels in S2. Integrate a widened specular lobe along
    the tube axis so it survives the shutter. No light on secondary paths.
    """
    m=water.copy()
    m.name=P+'EMIT_'+name
    m.cycles.emission_sampling='NONE'
    nt=m.node_tree
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    geo=node('NewGeometry',-1600,-420)
    def op(kind,fn,x,y,*args):
        o=node(kind,x,y)
        o.operation=fn
        for socket,arg in zip(o.inputs,args):
            if isinstance(arg,(int,float,tuple)): socket.default_value=arg
            else: nt.links.new(arg,socket)
        return o.outputs[1 if fn=='DOT_PRODUCT' else 0]
    def vec(fn,x,y,*args): return op('VectorMath',fn,x,y,*args)
    def calc(fn,x,y,*args):return op('Math',fn,x,y,*args)
    # A reflection vector from the surface pointing back towards the light.
    view=vec('MULTIPLY',-1380,-515,geo.outputs['Incoming'],(-1.,-1.,-1.))
    refl=vec('REFLECT',-1180,-545,view,geo.outputs['Normal'])
    delta=vec('SUBTRACT',-1410,-160,base.TUBE_POS,geo.outputs['Position'])
    source=vec('NORMALIZE',-1180,-160,delta)
    diff=vec('SUBTRACT',-951,-304,refl,source)
    stretch=vec('MULTIPLY',-773,-360,diff,(1.,.48,1.))
    dist=vec('DOT_PRODUCT',-593,-376,stretch,stretch)
    exponent=calc('MULTIPLY',-406,-376,dist,-3.85)
    spec=calc('EXPONENT',-206,-372,exponent)
    primary=node('LightPath',-331,-772).outputs['Is Camera Ray']
    gate=calc('MULTIPLY',-12,-450,primary,spec)
    energy=calc('MULTIPLY',198,-450,gate,gain)
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Emission Color'].default_value=(.79,.947,1.,1.)
    nt.links.new(energy,bs.inputs['Emission Strength'])
    return m


def animated_drop(rack):
    # Bent wire loop on the end of the rack. Rain-dark wire and a few
    # turns of rattan. The bent free end at the back sheds water onto elm.
    w=Wires('bent bail and drip edge',rack,[wire,rust])
    w.add([(-75,-35,85),(-71,-37,85),(-70,-40,85),(-73,-43,86),(-77,-43,88),
           (-85,-39,91),(-94,-36,98),(-101,-33,124),(-96,-35,165),
           (-93,-34,174),(-89,-32,180),(-84,-28,184),(-79,-22,186),
           (-79,16,187),(-79,30,183),(-79,41,177),(-79,48,169),
           (-80,52,159),(-81,56,151),(-82,61,146.5),HOOK,
           (-83,70,146.5),(-83,73,151),(-83,73,155)],1.96,0,10)
    w.add([(-75,34,89),(-71,36,89),(-70,39,90),(-72,43,91),(-75,44,93),
           (-79,43,97),(-80,45,109),(-79,48,157),(-79,48,168)],2.16,0,9)
    w.finish()
    binding=Wires('wrapped bail ends',rack,[fibre,rust,honey])
    for i in range(12):
        binding.add([(-79+3.17*cos(a),-21+i*2.76+.33*sin(a),
                      186+.07*i+3.17*sin(a))
                     for a in (q*tau/16 for q in range(16))],1.54,2 if i%5 else 0,6,True)
    for i in range(5):
        binding.add([(-79.5+3.53*cos(a),49.1+5.23*sin(a),
                      161.4+i*1.62+.57*sin(a))
                     for a in (q*tau/16 for q in range(16))],1.08,1,6,True)
    binding.finish()
    film=BeadBatch('bail meniscus',[water],rack)
    for xyz0,r in [((-82,61,145.5),1.75),((-83,66,143.8),2.55),((-102,-34,127),1.6),
                   ((-100,-35,117),1.31),((-99,-36,154),1.94)]:
        film.add(xyz0,(r,.91*r,r*1.22),n=12,k=7,lump=.06)
    film.finish()
    x,y,h=HOOK
    section=[(0,-1),(.59,-.87),(.88,-.66),(1,-.36),(.96,-.07),(.77,.15),
             (.46,.31),(.21,.48),(.15,.59),(.16,.74),(.24,.92),(.34,1),(0,1.08)]
    dr=turned('rack drop',section,[tube_reflection('draining tube glint',3.85)],HOOK,root=rack,n=20)
    # Meniscus pinches in tension and rounds into a slightly oblate free bead.
    dr.shape_key_add(name=P+'suspended')
    free=dr.shape_key_add(name=P+'surface tension')
    keys=dr.data.shape_keys
    keys.name=P+'bead shapes'
    for i,v in enumerate(free.data):
        x0,y0,z0=v.co
        r=math.hypot(x0,y0)
        a=(round((i-1)//20)+1)*pi/(len(section)-1)
        if not r: v.co.z=math.copysign(.001,z0)
        else:
            v.co=(x0/r*.001*sin(a),y0/r*.001*sin(a),-.001*cos(a))
    # Subframe trajectory under gravity. A thin neck retracts just as the drop
    # separates. Reposition only at vanishing scale after the pinned footprint.
    for t in DROP_TIMES:
        for dt,k in [(-3,.45),(-.55,.24),(0,0),(.28,.95),(.5,1),(4.59,1),(5.6,.52)]:
            free.value=k
            free.keyframe_insert('value',frame=t+dt)
        for dt,r,l in [(-29,.62,1.13),(-12,2.02,2.98),(-4,2.68,4.66),(-2,3.04,5.14),
                       (-1,3.19,5.58),(-.45,3.24,6.52),(0,3.19,7.19)]:
            key_transform(dr,t+dt,(x,y,h-l-.23),(r,r,l))
        for dt in (.28,.5,.75,1,1.25,1.5,1.75,2,2.25,2.5,2.75,3,3.25,3.5,3.65,3.75):
            z=h-9.28-9810*.5*(dt/24)**2-1.65*dt
            # Moderately stretch the fast fall for the 24 fps shutter.
            l=min(z-.02,3.59+1.09*dt+.3*cos(4*dt))
            key_transform(dr,t+dt,(x+.18*dt,y-.10*dt,z),(3.17,3.17,l))
        for dt,r,z in [(2.83,3,3.6),(2.95,4.1,1.9),(3.08,5.4,.92),(3.35,7,.53),
                       (4.1,6.8,.21),(4.5,.012,.03)]:
            key_transform(dr,t+dt+1,(x+.68,y-.37,z),(r,.92*r,z))
        key_transform(dr,t+5.55,(x,y,h-1.6),(.012,.012,.019))
    key_transform(dr,121,(x,y,h-2.48),(1.31,1.31,2.13))
    linear_keys(dr,'gravity from bail')
    if keys.animation_data.action != dr.animation_data.action:
        linear_keys(keys,'pinch and detach')
    impact(rack)

def impact(rack):
    x,y,_=HOOK
    p=(x+.68,y-.37,.09)
    # A growing joint between two water films. Most of the impact is over
    # within two frames. The new footprint remains on the board afterwards.
    v,f=[],[]
    n=36
    for j,(r,z) in enumerate(((.12,0),(.67,.15),(.91,.29),(.97,.76),(1,1),(1.02,.76),
                              (1.03,.31),(1.16,.04),(1.18,.01))):
        for i in range(n):
            a=i*tau/n
            w=r*(1+.078*sin(a*4)+.034*cos(a*7))
            v.append((w*cos(a),w*sin(a),z*(1+.29*sin(5*a)+.21*cos(11*a))))
            if j:
                a0=(j-1)*n+i
                b0=(j-1)*n+(i+1)%n
                f.append((a0,a0+n,b0+n,b0))
    wave=mesh('drip splash',rack,[water],v,f)
    for t in DROP_TIMES:
        for dt,r,z in [(2.7,.015,.014),(2.84,2.4,.18),(3.14,5.8,3.4),(3.38,7.2,2.17),
                       (3.87,9.4,.64),(4.6,10.8,.21),(6.5,11.4,.08),(8.1,.015,.009)]:
            key_transform(wave,t+dt+1,p,(r,.92*r,z))
    linear_keys(wave,'wet splash at foot')
    # A couple of wayward drops kick up out of the small crown.
    for i,a in enumerate((2.86,4.9,.79)):
        drop=turned('satellite',[(0,-1),(.77,-.68),(1,0),(.77,.72),(0,1)],[water],p,root=rack,n=9)
        for t in DROP_TIMES:
            a+=.28
            for dt,r,z,size in [(2.84,2,.37,.01),(3.03,4.75,2.51,.58),(3.4,7.5,4.9,.85),
                                (3.72,9.4,4.22,.8),(4.14,11,.86,.62),(4.26,11.2,.31,.42),(5,11.2,.22,.01)]:
                key_transform(drop,t+dt+1,(p[0]+r*cos(a),p[1]+r*sin(a),z),(size,size,1.12*size))
        linear_keys(drop,'splash fleck %d'%i)
    wet=turned('spreading wet patch',[(0,0),(.83,0),(1,.012),(.92,.53),(.67,.74),(.02,.89),(0,.92)],
               [water],p,root=rack,n=36,
               warp=lambda r,z,a,j:(r*(1+.118*sin(a*6)+.06*cos(9*a)),z))
    for f,r,h in [(1,3,.19),(38.5,3,.19),(39.8,7.2,.51),(44,8.42,.41),(108.5,8.9,.38),
                  (109,10.7,.53),(114,10.92,.47),(121,11,.45)]:
        key_transform(wet,f,p,(r,1.22*r,h))
    linear_keys(wet,'water spreading along grain')


# Underglaze painting. Project tapering strokes back onto the turned/lofted
# surface, following the original dish normals even at the curved shoulder.
class Paint:
    def __init__(self,ob,face,mats):
        from mathutils.bvhtree import BVHTree
        self.ob,self.face,self.mats=ob,face,mats
        self.tree=BVHTree.FromPolygons([v.co.copy() for v in ob.data.vertices],
                                      [p.vertices[:] for p in ob.data.polygons])
        self.v,self.f,self.idx=[],[],[]
    def project(self,u,v,depth):
        if self.face=='dish':
            origin,direction=Vector((v,-u,40)),Vector((0,0,-1))
        elif self.face=='bowl':
            origin=Vector((89*sin(u/78),-89*cos(u/78),v))
            direction=Vector((-sin(u/78),cos(u/78),0))
        elif self.face=='spoon':
            origin,direction=Vector((u,-36,v)),Vector((0,1,0))
        else:
            origin=Vector((48*sin(u/24),-48*cos(u/24),v))
            direction=Vector((-sin(u/24),cos(u/24),0))
        p,normal,index,d=self.tree.ray_cast(origin*.001,direction)
        if p is None: return None
        return p*1000-direction*depth
    def stroke(self,x,y,a,b,width,bend=0,mat=0,depth=.063,count=9,power=.69):
        dx,dy=a-x,b-y
        l=math.hypot(dx,dy)
        u,w=-dy/l,dx/l
        first=len(self.v)
        for k in range(count+1):
            t=k/count
            q=.074+width*sin(pi*t)**power*(1.08-.27*t)
            for lane in range(3):
                f=bend*4*t*(1-t)+(lane-1)*q
                pt=self.project(x+dx*t+u*f,y+dy*t+w*f,depth)
                if pt is None:
                    del self.v[first:]
                    return
                self.v.append(pt)
        for j in range(first,len(self.v)-3,3):
            for k in (j,j+1):
                self.f.append((k,k+3,k+4,k+1))
                self.idx.append(mat)
    def flower(self,x,y,r,a,mat=1,petals=5):
        for k in range(petals):
            angle=a+tau*k/petals+.07*sin(k*7)
            u,w=cos(angle),sin(angle)
            size=r*(.94+.09*sin(k*2+1))
            self.stroke(x+.1*r*u,y+.1*r*w,x+size*u,y+size*w,r*(.40 if petals<6 else .255),
                        .08*r,mat,.14,7,.46)
        self.stroke(x-.26*r,y+.12*r,x+.22*r,y-.05*r,r*.24,0,2,.23,6,.53)
    def finish(self,label):
        return mesh(label,self.ob,self.mats,self.v,self.f,self.idx)

def china_paint():
    global jade,wash,ochre
    jade=surface('moss glaze','#476855',.24,grain=182,depth=.000027,coat=.55,var=.53)
    wash=surface('pale cobalt wash','#507BA2',.23,grain=267,depth=.000031,coat=.52,var=.47)
    ochre=surface('honey stain','#C09044',.28,grain=132,depth=.000042,coat=.49,var=.37)

def plate_paint(dish,index,radius):
    # A broken plum branch on one side of the well. Two dishes from the
    # replacement set with an iron-red chrysanthemum are mixed in.
    p=Paint(dish,'dish',[blue,copper,ochre,wash,jade,aubergine])
    if index in (0,3,4):
        p.stroke(-24,-30,6,9,2.17,3.38,5,.043,18)
        p.stroke(-16,-17,28,-13,1.57,-3.55,5,.055,16)
        p.stroke(-5,-2,-21,18,1.12,.24,5,.069,12)
        p.stroke(-5,-1,11,31,1.16,3.5,5,.067,14)
        for x,y,a,b,r,d,col in [(-15,-16,-30,-9,3.24,-2.1,0),(-12,-14,-27,1,3.7,2.6,3),
                (-10,-8,-19,5,2.69,-.8,0),(-5,-7,9,-3,3.56,2,4),(2,8,16,15,3.43,-1.5,0),
                (3,12,6,27,2.94,1.36,3),(-12,7,-27,7,2.86,1.16,0),(-12,9,-6,24,3.29,-1.4,3),
                (3,-16,15,-25,3.02,-.85,0),(6,-15,22,-17,2.23,.55,3),(11,-15,22,-5,2.6,.63,4)]:
            p.stroke(x,y,a,b,r,d,col,.085,10)
        p.flower(-18,18,9.6,.6)
        p.flower(14,18,12.4,.24,1 if index==0 else 0)
        p.flower(3,-11,7.4,.98,1 if index==0 else 3)
        p.flower(26,-11,4.7,1.3)
        p.stroke(9.8,28,14,34,2.89,.16,1,.12)
    else:
        p.flower(-1,-1,23,.34,1,10)
        p.flower(-1,-1,13,.1,2,7)
        for k in range(6):
            a=k*tau/6
            x,y=28*cos(a),28*sin(a)
            p.stroke(x-8*sin(a),y+8*cos(a),x+12*sin(a),y-12*cos(a),2.69,3,4,.08)
    # Loose, unequal rim dabs, two strokes then a gap.
    for k in range(8):
        a=k*tau/8+.065*index
        r=radius-16+.99*sin(3*a)
        x,y=r*cos(a),r*sin(a)
        for d in (-1,1):
            t=a+d*.31
            p.stroke(x,y,(r+4)*cos(t),(r+4)*sin(t),2.1,2*d,0 if index!=1 else 4,.135,9)
        p.stroke(x-3*cos(a),y-3*sin(a),x+3*cos(a),y+3*sin(a),2.5,.27,1 if index==0 else 3,.21,6,.5)
    p.finish('underglaze blossoms')
    dew(p,index)

def spoon_paint(spoon,i,scale):
    p=Paint(spoon,'spoon',[blue,copper,ochre,wash,jade,aubergine])
    def dab(x,y,u,v,r,d,k):
        p.stroke(x,scale*y,u,scale*v,r,d,k,.127,10)
    if i in (0,1,3,4):
        dab(-7,81,3,106,1.26,-1.56,4)
        dab(-4,90,11,95,2.5,1.51,4 if not i else 0)
        dab(-3,91,-12,104,2.51,1,4 if not i else 3)
        p.flower(3,109*scale,9,.58,1 if i in (0,4) else 0)
    else:
        dab(-13,94,11,111,1.1,2,0)
        dab(-9,98,-9,112,2,-2,3)
        dab(-5,101,4,96,2.16,-2,0)
        dab(-3,103,3,117,2.37,2,0)
        dab(1,106,13,103,2.12,-1,3)
    p.finish('painted spoon')
    dew(p,i)

def cup_paint(cup,j):
    p=Paint(cup,'cup',[blue,copper,ochre,wash,jade,cream])
    if j==2:
        # Ochre slips combed through the darker glaze.
        for k in range(12):
            x=k*tau*2
            h=22+4*sin(4.3*k)
            p.stroke(x-2,11,x+2,h,1.7,1,2,.097,9)
            p.stroke(x+2,28,x+4,31,1.47,.17,5,.099,5)
    else:
        for k in range(4):
            x=k*tau*6
            p.stroke(x-11,13,x+9,32,1.1,1.8,4 if j else 0,.12,10)
            p.stroke(x-5,20,x+10,18,2.24,1.28,4 if j else 0,.136,9)
            p.stroke(x-5,21,x-11,33,2.18,-.79,4 if j else 3,.13,9)
            p.flower(x+7,31,6.94,.44,1 if j else 0)
    p.finish('painted tea cups')


# Material finishing. Keep the shared bowls and underglaze recognisable; the
# cheaper old tea service has the more obvious iron specks and crazed glaze.
def waterline(mat,height,strength):
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    def node(what,j,k):
        n=nt.nodes.new('ShaderNode'+what)
        n.location=(j,k)
        return n
    def op(kind,a,b,j,k,clamp=False):
        m=node('Math',j,k)
        m.operation=kind
        m.use_clamp=clamp
        nt.links.new(a,m.inputs[0])
        if isinstance(b,(float,int)): m.inputs[1].default_value=b
        else: nt.links.new(b,m.inputs[1])
        return m.outputs[0]
    xyz=node('NewGeometry',-1810,-550).outputs['Position']
    ax=node('SeparateXYZ',-1510,-660)
    nt.links.new(xyz,ax.inputs[0])
    h=op('SUBTRACT',ax.outputs['Z'],Z,-1280,-720)
    n=node('TexNoise',-1510,-990)
    n.inputs['Scale'].default_value=43
    n.inputs['Roughness'].default_value=.69
    n.inputs['Detail'].default_value=5
    nt.links.new(xyz,n.inputs['Vector'])
    s1=op('MULTIPLY',n.outputs['Fac'],height*1.47,-1280,-963)
    s2=op('SUBTRACT',s1,h,-1080,-863)
    mask=op('MULTIPLY',s2,2.65/height,-890,-850,True)
    amount=op('MULTIPLY',mask,strength,-700,-830)
    m=node('MixRGB',-468,-803)
    m.blend_type='MULTIPLY'
    nt.links.new(bs.inputs['Base Color'].links[0].from_socket,m.inputs[1])
    m.inputs[2].default_value=(.35,.205,.115,1)
    nt.links.new(amount,m.inputs[0])
    nt.links.new(m.outputs[0],bs.inputs['Base Color'])
    rr=op('MULTIPLY',amount,.25,-481,-1007)
    r=op('SUBTRACT',bs.inputs['Roughness'].links[0].from_socket,rr,-246,-943,True)
    nt.links.new(r,bs.inputs['Roughness'])

def tea_crazing(mat,age):
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    def node(what,j,k):
        n=nt.nodes.new('ShaderNode'+what)
        n.location=(j,k)
        return n
    # Tiny brown lines where the tannin has got into older glaze.
    source=node('TexCoord',-1650,1040).outputs['Object']
    jitter=node('TexNoise',-1440,1250)
    nt.links.new(source,jitter.inputs['Vector'])
    jitter.inputs['Scale'].default_value=92
    jitter.inputs['Detail'].default_value=2.5
    vec=node('VectorMath',-1220,1270)
    vec.operation='SCALE'
    nt.links.new(jitter.outputs['Color'],vec.inputs[0])
    vec.inputs['Scale'].default_value=.00375
    plus=node('VectorMath',-1000,1070)
    plus.operation='ADD'
    nt.links.new(vec.outputs[0],plus.inputs[0])
    nt.links.new(source,plus.inputs[1])
    cracks=node('TexVoronoi',-810,1060)
    cracks.feature='DISTANCE_TO_EDGE'
    cracks.inputs['Scale'].default_value=102
    nt.links.new(plus.outputs[0],cracks.inputs['Vector'])
    weight=node('MapRange',-570,1080)
    weight.inputs['From Min'].default_value=.003
    weight.inputs['From Max'].default_value=.039
    weight.inputs['To Min'].default_value=age
    weight.inputs['To Max'].default_value=0
    nt.links.new(cracks.outputs['Distance'],weight.inputs['Value'])
    mix=node('MixRGB',-330,960)
    mix.blend_type='MULTIPLY'
    nt.links.new(bs.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    nt.links.new(weight.outputs[0],mix.inputs[0])
    mix.inputs[2].default_value=(.44,.294,.15,1)
    nt.links.new(mix.outputs[0],bs.inputs['Base Color'])

def patina():
    import craft
    # A small random firing difference on otherwise shared painted porcelain.
    craft.vary(white,hue=.008,value=.101,rough=.068,scale=26,seed=5)
    craft.vary(blue,hue=.012,value=.27,rough=.077,scale=32,seed=2)
    for i,m in enumerate((bamboo,honey,elm)):
        craft.vary(m,hue=.013,value=.23,rough=.14,scale=21,seed=i+6)
        waterline(m,.066,.82)
    for m,h,k in [(wire,.035,.7),(fibre,.056,.65),(tin,.029,.57),(cream,.031,.22),
                  (celadon,.03,.28),(white,.016,.29),(teal,.018,.78),(clay,.013,.82)]:
        waterline(m,h,k)
    tea_crazing(cream,.32)
    tea_crazing(celadon,.54)

def split_cane(pot):
    # Seasoning crack beside one of the vertical slits. A local repair under
    # the cord, irregular dark cuts and a few fresh scrapes exposing cane.
    w=Wires('seasoning checks and staples',pot,[elm,honey,wire,rust])
    def point(a,h,r=42.54):
        return (r*cos(a),r*sin(a),h)
    a0=.13-4.5*tau/16
    w.add([point(a0+delta,h,42.05 if h<112 else (43.34 if h>=134 else 42.49))
           for delta,h in ((-.012,62),(-.022,75),(-.01,82),(.012,88),(.008,96),(-.006,111),
                           (.005,116),(.013,127),(.022,131),(.038,134),(.033,136.9))],
          [.27,.53,.4,.64,.7,.94,1.01,1.23,.93,.98,1.08],0,6)
    for h,a in [(93,a0+.003),(106,a0-.009),(114,a0+.006)]:
        w.add([point(a+x,h+z,r) for x,z,r in
               [(-.106,-.9,40.7),(-.106,-.9,43),(-.092,-.71,43.9),(0,.11,44.17),
                (.09,.75,43.97),(.11,1,43),(.11,1,40)]],.71,2,6)
    rng=random.Random(SEED+22)
    for i in range(21):
        a=.13+(i%16+.5)*tau/16
        h=rng.uniform(36,95)
        d=rng.uniform(-.025,.026)
        w.add([point(a+d,h,42.10),point(a+.001,h+5,42.24),point(a-d,h+rng.uniform(6,13),42.24)],
              [.089,rng.uniform(.36,.75),.13],rng.choice((0,0,1)),5)
    w.finish()


def basket_handle():
    # A bent galvanised bail, swung forward and stopped by the rim wire.
    # The hand grip is a short sleeve cut from a broken bamboo culm.
    root=empty('caddy bail',CADDY_POS,(0,0,-.09))
    w=Wires('bent galvanised handle',root,[wire,tin,rust])
    for side in (-1,1):
        w.add([(side*x,y,z-side*x*.075*max(0,min(1,(z-105)/57))) for x,y,z in
               [(45,-2,83),(43,-2,75),(41,-1,68),(42.6,0,64),(46,0,62.9),
                (49,0,63.5),(51,0,67),(52,-1,73),(52.9,-7,84),
                (54.35,-24,109),(54.8,-40,138),(54.2,-48,155),(52.3,-52,164),
                (49,-55,169),(44,-57.5,173),(37,-59.2,175),
                (29,-59.3,175),(18,-59.4,175)]],1.79,0,9)
        for j in range(3):
            w.add([(side*(47.7+5*cos(b)),-2-j*2.01+1.82*sin(b),75+5.55*sin(b))
                   for b in (tau*k/18 for k in range(18))],1.03,2 if j==2 else 1,6,True)
    w.finish()
    turned('hollow carrying sleeve',[(2.08,-29,2),(5.36,-29,2),(6.03,-28,1),
        (6.47,-26.5,1),(6.49,-25),(5.57,-24),(5.73,-22,1),(5.91,-20,1),
        (5.72,-19),(6.34,-8),(6.35,5),(5.9,19,1),(6.02,21),(5.7,22),(5.75,24,1),
        (6.3,25,1),(6.3,27),(5.56,28.5,2),(2.08,28.5,2),(2.08,-29)],
        [bamboo,elm,fibre],(0,-59.4,175),(.0,pi/2-.075,.0017),root,n=24)
    return root


# The slipped binding has been repaired with a scrap of bias-cut tape.
# Only the two dry frayed ends catch the passing draught.
def loose_tie(pot):
    red=surface('faded oxblood cotton','#AF4235',.78,grain=98,depth=.00028,wear='#BB795D',var=.49)
    pale=surface('sun faded tape','#D4A677',.69,grain=102,depth=.00024,var=.52)
    w=Wires('square knot under lashing',pot,[red,pale])
    for side in [-1,1]:
        w.add([(-24+x,-39+y,122+z*side)
               for x,y,z in [(-4,3,0),(-4,-1,2),(-2,-3,2.46),(2,-3.2,2),
                             (4,-1,0),(3,0,-2),(0,-.5,-2.5),(-3,-1.75,-2)]],1.98,0,8,True)
    w.finish()
    for j in range(2):
        pivot=empty('waving cotton end',(-23+j*2,-42.2,120-j),(0,0,.03),pot)
        v,f,idx=[],[],[]
        n=26
        def point(t,u):
            twist=.94*t+.16*sin(t*6)+.22*j-.12
            tip=t**3
            dx=(-11+19*j)*t+.92*sin(t*10+j)+1.8*tip
            dy=-8*t-2.1*sin(t*pi)+.68*sin(t*14+j)-1.32*tip
            width=(6.51 if j==0 else 4.71)*(.63+.56*sin(pi*t*.8))
            dz=-(58-12*j)*t+.44*u*sin(t*8)+1.27*u*tip
            return Vector((dx+width*u*cos(twist),dy+width*u*sin(twist)+.28*cos(5*u+t*8),dz))
        for k in range(n+1):
            for m in range(9):
                v.append(point(k/n,m/4-1))
                if k and m:
                    a=k*9+m
                    f.append((a-10,a-9,a,a-1))
                    idx.append(1 if m in (1,7) else 0)
        cloth=mesh('torn binding tail',pivot,[red,pale],v,f,idx)
        cloth.modifiers.new(P+'twill thickness','SOLIDIFY').thickness=.00047
        rng=random.Random(SEED+106+j)
        w=Wires('ravelled binding fibres',pivot,[red,pale])
        for i in range(FRAYS):
            p=point(.993,i/(FRAYS-1)*2-1)
            lean=rng.uniform(-2.9,3.1)
            h=rng.uniform(4.5,10.3)
            w.add([p+Vector((lean*t+.39*sin(8*t+i),-.34*t+i*.014+.45*sin(i+5*t),-h*t))
                   for t in [0,.21,.44,.63,.84,1]],[.48,.52,.47,.36,.3,.12],int(i in (1,7)),5)
        w.finish()
        for k,(f,swing) in enumerate(CORD_KEYS):
            pivot.rotation_euler=(.045*(sin(k*2.47+j)-1.0),-swing*(1.97-.47*j)+.027*sin(k*3.4+j),
                                  .066*sin(1.6*k+j)+.071*j)
            pivot.keyframe_insert('rotation_euler',frame=f+2*j)
        action=pivot.animation_data.action
        action.name=P+'twill in draught '+str(j+1)
        for fc in action.fcurves:
            for k in fc.keyframe_points:
                k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'


def dew(paint,i):
    # Local projection keeps the beads on the actual eccentric glaze.
    saucer=paint.face=='dish'
    rng=random.Random(SEED+310+(71 if saucer else 0)+i)
    marks=BeadBatch('water on '+('saucer' if saucer else 'spoon'),[water],paint.ob)
    for k in range((PLATE_DEW if saucer else SPOON_DEW)[i]):
        if saucer:
            a=rng.uniform(-pi,pi)
            r=rng.uniform(19,60)
            p=paint.project(r*cos(a),r*sin(a),.22)
            rad=rng.uniform(.64,1.75)
            if p is None: continue
            angle=paint.ob.rotation_euler.to_matrix().transposed()@Vector((0,0,1))
            az=math.atan2(angle.y,angle.x)
            marks.add(p,(rad*rng.uniform(1.03,2.16),rad,.83*rad),rot=(0,.07,az),n=9,k=5,lump=.062)
        else:
            p=paint.project(rng.uniform(-10,10),rng.uniform(81,108),.18)
            if p is None: continue
            r=rng.uniform(.53,1.43)
            marks.add(p,(r,.82*r,r*rng.uniform(1.07,1.8)),rot=(0,.05,-.16),n=9,k=5,lump=.066)
    marks.finish()

def tray_water(rack):
    rng=random.Random(SEED+312)
    b=BeadBatch('puddles between skids',[water],rack)
    # The bench is slightly out of level; water gathers at its front left end.
    b.add((-5,-41,1.69),(41,26,1.19),n=42,k=5,lump=.12,cap=True)
    b.add((6,31,1.69),(29,16,.73),n=37,k=5,lump=.124,cap=True)
    for k in range(TRAY_BEADS):
        x,y=rng.uniform(-41,42),rng.uniform(-69,57)
        r=rng.uniform(.82,3.2)
        b.add((x,y,1.71),(r,.79*r,.52*r),n=9,k=4,lump=.075,cap=True)
    b.finish()
    d=BeadBatch('under rail menisci',[water],rack)
    for x in (-72,-21,-19,-8,7,16,19,24,36,48,71):
        r=rng.uniform(.69,1.86)
        z=15-1.5*((x/80)**2-.6)+.47*sin(x/10-1)
        d.add((x,-44.5,z-.19),(r*1.26,r,r*1.64),n=10,k=6,lump=.05)
    d.finish()

def muslin_edges(root):
    # Exposed cut edges of bias cloth and a few frayed warp threads.
    rng=random.Random(SEED+72)
    edge=surface('beaten cotton hem','#D3C2A1',.79,grain=176,depth=.00015,var=.29)
    seam=surface('indigo basting','#64737A',.79,grain=140,depth=.00017,var=.44)
    w=Wires('worn cotton stitches',root,[edge,seam])
    points=[v.co*1000 for v in root.children[0].data.vertices]
    for j in (0,84):
        line=points[j*54:(j+1)*54]
        for i in range(0,51,2):
            w.add([p+Vector((0,0,.42)) for p in line[i:i+2]],.42,1 if i%3 else 0,5)
            p=line[i]
            if p.z<2:continue
            d=rng.uniform(1.6,5.1)*(-1 if j==0 else 1)
            w.add([(p.x+d*t,p.y+sin(t*5+i)*t,max(.14,p.z+1.1*sin(t*3+i)*t-1.25*t))
                   for t in (0,.32,.65,1)],[.4,.33,.28,.14],0,5)
    for j in (0,53):
        w.add([Vector((p.x,p.y,p.z+.38)) for p in points[j::54]],.36,0,5)
    w.finish()

def wet_leaf(bench,position,yaw,length,index,m):
    # Puckered half-open tea leaf, soft central rib, curling ends.
    rng=random.Random(SEED+95+index)
    v,f=[],[]
    for i in range(13):
        t=i/12
        w=.09+2.9*sin(t*pi)**.63
        for k in range(5):
            u=k/2-1
            x=(t-.5)*length
            y=sin(5*t)+u*(w+rng.uniform(-.22,.22))
            z=.21+.49*(1+cos(7*t+.9))+.19*(1+cos(13*t+2))*u*u+.61*abs(u)
            z+=u*sin(13*t)*.58+.22*t*t
            v.append(Vector(position)+Euler((0,0,yaw)).to_matrix()@Vector((x,y,z)))
            if k and i:
                n=len(v)
                f.append((n-7,n-2,n-1,n-6))
    ob=mesh('caught Oolong leaf',bench,[m],v,f)
    ob.modifiers.new(P+'soaked edge','SOLIDIFY').thickness=.00031
    w=Wires('tea veins',bench,[elm])
    w.add(v[2::5],.22,0,5)
    w.finish()



def scourer(bench):
    """A bound split-cane wok brush airing in a salt-glazed jar.
    The exposed section fits in the slot between the two towers in S2.
    """
    root=empty('brush crock',(314,398,0),(0,0,.21),bench)
    glaze=surface('olive storage slip','#49695A',.21,grain=54,depth=.00014,
                  stretch=(1,1,.33),wear='#875E3D',var=.48,coat=.65)
    rim=surface('foamy glaze','#ADAC78',.27,grain=72,depth=.00009,wear='#74633C',var=.34,coat=.54)
    section=[(0,2),(23,2),(24,.3,2),(25,0,2),(29,0,2),(30.4,2),(31,6),(33,10),
         (34,15),(34.7,29),(34.1,43),(33.7,49,1),(34.6,51),(33.5,53),
         (33.9,55),(32,57),(31,61,1),(31.4,62,1),(33.4,63,1),(34,65,1),
         (33.7,67,1),(32.6,68,1),(29.1,68,1),(27.8,66.6),(27.6,62),(29,52),
         (30.5,29),(29,12),(26,8),(20,7),(0,7)]
    def wobble(r,z,a,j):
        return r+.00065*sin(3*a+3*z)+.00029*cos(9*a+12*z),z+.00067*sin(3*a)*min(1,z/.06)
    turned('fluted brush well',section,[glaze,rim,clay],root=root,n=80,warp=wobble)
    ribs=Wires('combed throwing ribs',root,[glaze,rim])
    for i in range(24):
        a=i*tau/24
        ribs.add([((r+.63*sin(3*a)+.27*cos(9*a+z*.012))*cos(a+.0013*z),
                   (r+.63*sin(3*a)+.27*cos(9*a+z*.012))*sin(a+.0013*z),z)
                  for z,r in [(11,32.9),(16,34),(29,34.43),(42,33.92),(47,33.6)]],
                  [.42,1.36,1.61,1.2,.28],0,6)
    ribs.finish()
    brush=empty('scouring bamboo',(1.7,2,10.25),(.046,-.149,.13),root)
    rng=random.Random(SEED+927)
    split=surface('wet split straw','#B5884B',.54,grain=83,depth=.00014,
                  stretch=(2,3,.11),wear='#8F5736',var=.45)
    core=surface('light pith','#E2BE7E',.56,grain=108,depth=.00012,stretch=(4,4,.27),var=.33)
    cord=surface('faded cotton maroon','#A44330',.65,grain=90,depth=.00021,wear='#623329')
    # Cut facets retain the pale pith, the broken tips go dark as they wick up water.
    v,f,idx=[],[],[]
    for i in range(134):
        r=17.3*sqrt((i+.5)/134)
        a=2.399963*i+.057*sin(i)
        b=a+rng.uniform(-.71,.71)
        h=rng.uniform(149,169)-.44*r-(17 if i%11==8 else 0)
        split_out=rng.uniform(.28,.97)+(.43 if i%17==13 else 0)
        w=rng.uniform(1.19,1.97)
        d=rng.uniform(.63,1.07)
        color=rng.choice([0,0,0,1,2,3])
        for j,z in enumerate((0,61,73,93,116,h-10,h-2,h)):
            t=max(0,(z-85)/(h-85))
            drift=.15*sin(i*13+z*.051)+.31*t*t*sin(i)
            x=r*cos(a)+r*split_out*t*t*cos(a+drift)
            y=r*sin(a)+r*split_out*t*t*sin(a+drift)
            k=len(v)
            for u,m in ((-1,-1),(1,-1),(1,1),(-1,1)):
                e=b+.24*t
                v.append((x+w*u*cos(e)-d*m*sin(e),y+d*m*cos(e)+w*u*sin(e),
                          z+(t**5)*(.79*u+.38*m)*cos(i*7)))
            if j:
                for l in range(4):
                    p,q=k+l,k+(l+1)%4
                    f.append((p-4,q-4,q,p))
                    idx.append((3 if j>=6 and i%7<2 else color) if l!=0 else 1)
            if j in (0,7):
                f.append((k,k+1,k+2,k+3) if j else (k+3,k+2,k+1,k))
                idx.append(1 if i%4 else 3)
    mesh('134 hand split slivers',brush,[split,core,bamboo,elm],v,f,idx,False)
    w=Wires('scourer bindings',brush,[cord,fibre,lacquer])
    for i in range(8):
        w.add([((18.75+.22*sin(a*7))*cos(a),(18.75+.22*cos(a*5))*sin(a),
                69+2.55*i+1.2*sin(a+.06*i)+.63*cos(3*a))
                for a in (k*tau/32 for k in range(32))],1.49,1 if i in (1,2,6) else 0,7,True)
    w.add([(-15,-12,91),(-10,-17,88),(-4,-20,82),(6,-19,73),(13,-13,67)],1.45,0)
    w.add([(-5,-18,69),(-4,-20,77),(-4,-21,84),(-5,-19,90)],1.58,2)
    w.finish()
    return brush

def tea_lid(bench):
    # The owner has propped a lid a little askew on a spent leaf.
    root=empty('slipped cover',(55,143.2,52.22),(.012,.018,-.26),bench)
    turned('tea lid',[(0,6),(11,4.8),(18,2.4),(22,.19,1),(24,-.04,1),(28,0,1),
          (29.5,.58,1),(30.22,1.45,1),(30,2.21),(29.5,2.88),(26.6,3.22),
          (25.1,4.3),(24,4.5,1),(23,5.34),(18,7.18),(11,8.4),(5,9),(0,9.13)],
           [celadon,teal],root=root,n=48)
    turned('tea lid button',[(0,8.4),(7.34,8.4),(7.3,9),(5.4,9.7),(4.4,11),
           (4.9,13),(6.7,14.4,1),(6.9,15,1),(6.5,16.8),(4,17.75),(0,17.9)],
           [celadon,copper],root=root,n=32)
    m=surface('brewed leaf','#574122',.28,grain=127,depth=.00018,wear='#343622',coat=.52)
    w=Wires('leaf in lid',root,[m])
    w.add([(-4,-18,1.68),(-4,-22,.04),(-5,-26,.12),(-6,-31,-.61),
           (-6,-32,-3),(-5,-32,-6),(-2,-31,-9)],[.6,1.05,1.44,2.24,2,1,.12],0,7)
    w.finish()


def running_beads():
    """A full bead creeps along the rounded underside and picks up smaller
    beads. Sample the actual wall rather than translating along a straight line.
    """
    glass=tube_reflection('moving rinse glints',1.45)
    for j in (0,1):
        ob=C.objects.get(P+'stack%d_1_bowl'%(j+1))
        proj=Paint(ob,'bowl',[water])
        marks=BeadBatch('broken rinse trail',[water],ob)
        rng=random.Random(SEED+j*4)
        phase=ob.rotation_euler.z
        def sample(h):
            u=((-2.38 if not j else -1.56)+pi*.5-phase)*78+1.32*sin(.21*h+2*j)
            p=proj.project(u,h,0)
            q=proj.project(u,h+.25,0)
            dr=(math.hypot(q.x,q.y)-math.hypot(p.x,p.y))/.25
            return p,(0,-math.atan(dr),math.atan2(p.y,p.x))
        for k in range(9):
            p,rot=sample(57-3.67*k)
            r=rng.uniform(.54,1.46)
            rot=(0,-rot[1],rot[2])
            marks.add(p,(.58*r,r,1.51*r),rot=rot,n=9,k=6,lump=.074)
        marks.finish()
        drop=turned('rolling bead',[(0,-1.13),(.54,-1),(.89,-.73),(1,-.43),(.94,-.06),
             (.78,.38),(.45,.79),(.25,1.07),(0,1.38)],[glass],root=ob,n=18)
        for f,h,r,l in [(1,57,1.03,1.81),(16,54,1.56,2.13),(24,53,1.67,2.36),
                 (50,49,1.74,2.44),(69,48.3,1.75,2.44),(79,47.7,1.86,2.6),
                 (87,47.1,2.17,3.08),(90,46.4,2.36,3.61),(92,45.2,2.46,4.38),
                 (93,43.2,2.59,4.67),(94,40,2.54,5.24),(95,36,2.51,5.62),
                 (96,31,2.62,5.24),(97,27.5,2.69,4.72),(98,25.4,2.8,4.12),
                 (100,24,2.95,3.81),(105,23,2.84,3.57),(121,21.9,2.76,3.49)]:
            if j: h=h*.84+7.6
            p,rot=sample(h)
            rot=(0,-rot[1],rot[2])
            p+=Euler(rot).to_matrix()@Vector((.32*r,0,0))
            t=f+13.35*j
            drop.rotation_euler=rot
            key_transform(drop,t,p,(.89*r,r,l))
            drop.keyframe_insert('rotation_euler',frame=t)
        linear_keys(drop,'bead on shoulder '+str(j))

def pooling(bench):
    # Thin meniscus against the elm. A broken outer edge wetting the grain.
    wet=BeadBatch('rinse pooling at the wet feet',[water],bench)
    for x,y,a,b,o in [(162,210,38,43,.74),(390,292,42,34,-.25),(494,338,28,40,-.87)]:
        wet.add((x,y,.06),(a,b,.52),rot=(0,0,o),n=44,k=5,lump=.114,cap=True)
    rng=random.Random(SEED+772)
    for i in range(14):
        x,y=(110,100) if i<6 else (28,108)
        r=rng.uniform(1.43,4.47)
        wet.add((x+rng.gauss(0,8.5),y+rng.gauss(0,14.3),.072),(r,1.18*r,.47*r),
                n=12,k=5,lump=.072,cap=True)
    wet.finish()



def filling_tools(hoop):
    """The back slot behind the spoons takes two flat filling paddles,
    one piece of cane and an old steel one with riveted rosewood scales.
    """
    tang=surface('steel paddle','#AAA8A1',.31,.91,79,.000078,(1,2,.12),wear='#705544',var=.26)
    rivet=surface('nickel pin','#E8DAB8',.24,.85,146,.000065,wear='#A98D67',var=.26)
    brown=surface('rosewood scales','#8D3C20',.36,grain=61,depth=.00014,stretch=(7,4,.27),
                  wear='#B26B36',coat=.4,var=.64)
    straw=surface('pale paddle','#DFA866',.42,grain=83,depth=.00014,stretch=(7,3,.19),
                  wear='#A16A3E',coat=.29,var=.28)
    def blade(name,root,mat,path):
        v,f=[],[]
        for j,(h,w,d,off) in enumerate(path):
            for i in range(16):
                a=(i+.5)*tau/16
                x=math.copysign(abs(cos(a))**.39,cos(a))
                y=math.copysign(abs(sin(a))**.57,sin(a))
                v.append((w*x,off+d*y,h+.35*x*cos(.08*h)))
                if j:
                    a=(j-1)*16+i
                    b=(j-1)*16+(i+1)%16
                    f.append((a,b,b+16,a+16))
        f.extend([tuple(reversed(range(16))),tuple(range(len(v)-16,len(v)))])
        return mesh(name,root,[mat],v,f)
    a=empty('bamboo spreader',(-8.444,34.7964,6.82),(-.061149,-.104529,.175221),hoop)
    shaft=blade('worn filling paddle',a,straw,[(0,3,1.18,0),(1,5.4,1.44,0),(4,6.8,1.78,0),
            (20,7,2.07,0),(66,4.31,1.43,0),(88,6.73,2.41,.6),(122,7.21,3.48,4),
            (156,8.71,3.76,4.6),(174,10.65,3.37,3.4),(192,11.99,2.51,3),
            (198,11.17,2.02,3),(202,9.8,1.79,2.9),(204,6.8,1.45,2.9),
            (205,3.42,1.31,2.9),(205.4,1.53,.66,2.9)])
    paddle_loop(a,shaft)
    a=empty('steel spreader',(7.964,35.9875,6.62),(-.031809,.122289,-.174515),hoop)
    blade('old steel tang',a,tang,[(0,3.7,.77,0),(1.6,6.7,.91,0),(3.1,7.48,.94,0),
            (37,7.62,1,0),(65,6.41,1.08,0),(102,7.63,1.1,2.3),(144,6.55,1.24,4.51),
            (151,6.7,1.25,4.51),(176,7.29,1.23,4.51),(224,8.36,1.2,4.51),
            (231,8.1,1.21,4.51),(234,5.5,1.22,4.51),(235,1,1.12,4.51)])
    for side in [-1,1]:
        blade('knife scale',a,brown,[(152,5.34,1.1,4.51+1.97*side),(153,6.36,1.72,4.51+2.6*side),
            (157,6.57,1.9,4.51+2.8*side),(174,7.18,2.2,4.51+3.06*side),
            (196,7.39,2.13,4.51+3.1*side),(220,8.09,2.23,4.51+3.21*side),
            (229,7.97,2.24,4.51+3.21*side),(232,6.44,2.17,4.51+3.14*side),
            (233,3.89,1.83,4.51+2.91*side),(233.3,1.2,.88,4.51+2.01*side)])
    for k,h in enumerate((162,189,222)):
        turned('peened rivet',[(0,-5.9),(1.96,-5.7),(2.46,-5.29),(2.54,-4.3),
                    (2.42,5.39),(1.9,5.7),(0,5.89)],[rivet],(.51*sin(3*k),4.51,h),
               (pi/2,0,0),a,n=15)



def paddle_loop(paddle,shaft):
    # Bored hanging hole, the worn edge darker than freshly split cane.
    bore=turned('bit',[(0,-14),(3.23,-14),(3.23,14),(0,14)],[elm],(0,3,192),
                (pi/2,0,0),paddle,n=24)
    shaft.data.materials.append(elm)
    cut=shaft.modifiers.new(P+'hanging hole','BOOLEAN')
    cut.operation='DIFFERENCE'
    cut.solver='EXACT'
    cut.object=bore
    dg=bpy.context.evaluated_depsgraph_get()
    new=bpy.data.meshes.new_from_object(shaft.evaluated_get(dg))
    old=shaft.data
    shaft.modifiers.remove(cut)
    if len(new.polygons)>len(old.polygons):
        shaft.data=new
        bpy.data.meshes.remove(old)
    else:
        bpy.data.meshes.remove(new)
    bit=bore.data
    bpy.data.objects.remove(bore,do_unlink=True)
    bpy.data.meshes.remove(bit)
    s._bevel(shaft,.00024)
    cord=surface('faded hemp string','#AB603C',.58,grain=122,depth=.0002,wear='#644038',var=.54)
    w=Wires('corded paddle',paddle,[cord,fibre])
    w.add([(0,7,191.1),(0,4,190.55),(0,.5,190.83),(-1.8,-1,190.6),(-5,-1.3,190.6),
           (-11,-1.54,190.47),(-15,-1.15,190.21),(-16,.55,189.9),(-16,2.1,190),
           (-15,4.7,190.4),(-12,6.7,191),(-7,7.1,191.46),(-3,7.19,191.64),
           (-1,7.5,191.5),(0,6,190.97)],1.32,0,8)
    for z in (187.4,189.6,191.8):
        w.add([(-15+2.45*cos(a),.36+3*sin(a),z+.62*sin(a)) for a in
               (i*tau/16 for i in range(16))],1.26,1,6,True)
    w.finish()
    pivot=empty('swinging loop',(-15.2,.15,187.81),root=paddle)
    w=Wires('frayed paddle loop',pivot,[cord,fibre])
    w.add([(-.7,1,1),(-4,-1,-5),(-7.5,-4,-14),(-8.61,-7,-24),(-8,-9,-33),
           (-5.7,-10,-40),(-1.3,-11,-45),(2.7,-12,-46),(5.8,-12.3,-44),
           (7.43,-12.14,-37),(6.7,-11.7,-29),(4.27,-9,-19),(2.7,-6,-10),
           (1.7,-3.8,-5),(.68,-1.5,1)],1.51,0,8)
    w.add([(-1,0,1),(-2.5,-2,-5),(-7.7,-6,-11),(-14,-10,-13.4)],
          [1.59,1.44,1.5,.41],1,7)
    for i in range(5):
        w.add([(-9,-7,-12),(-13,-9-i*.53,-12.6-i*.5),(-16+cos(4*i),-10,-11.5-i)],
              [.39,.46,.11],1,5)
    w.finish()
    for k,(f,angle) in enumerate([(1,.04),(11,.21),(19,.03),(25,-.14),(38,.29),(51,-.08),
             (59,.09),(66,-.04),(76,.06),(87,.18),(94,-.12),(101,.33),(107,.11),
             (112,-.16),(118,.021),(122,.09)]):
        pivot.rotation_euler=(-.081+.047*cos(2*k),angle,.09*sin(.83*k))
        pivot.keyframe_insert('rotation_euler',frame=f)
    pivot.animation_data.action.name=P+'hemp loop in air'


def last_tea(bench):
    # Spill at the front edge of the inverted cup. A strand of leaf is
    # still plastered to the damp wall under the edge of the green lid.
    leaf=surface('brewed leaf brown','#67562D',.36,grain=83,depth=.00018,
                 wear='#413B23',var=.57,coat=.52)
    rib=surface('brewed stalk','#99723E',.39,grain=151,depth=.0001,coat=.25)
    wet_leaf(bench,(41,38,0),-.27,19,7,leaf)
    wet_leaf(bench,(29,49,0),-.97,11.4,8,leaf)
    w=Wires('drenched tea stalks',bench,[leaf,rib])
    w.add([(25,38,.71),(37,38,.91),(45,36.3,1.12),(54,33.6,.46)], [.39,.81,.75,.14],1,6)
    w.add([(58,117,53.2),(60,115.2,52.9),(61,113,51.8),(61.8,112.6,50),
           (62,113.8,47.8),(61,117,46.1),(60.6,120,43),(61,121,41.7)],
          [.26,.96,1.39,1.78,1.59,1.27,.86,.12],0,7)
    w.finish()
    b=BeadBatch('drops below the tea lid',[water],bench)
    for x,y,h,a in [(62,114,48.3,1.81),(50,33,.21,2.11),(55,36,.28,1.33),
                    (41,32,.29,1.78),(38,42,.61,2.3),(19,55,.28,1.75)]:
        b.add((x,y,h),(a,a,.62*a if h<1 else 1.33*a),n=14,k=6,lump=.047,cap=h<1)
    b.finish()

def build():
    """Build once, after base.build_base(). No changes to other collections."""
    global C
    C=bpy.data.collections.new('CHINA')
    bpy.context.scene.collection.children.link(C)

    # The first shared bowl supplies our ivory and underglaze materials.
    palette()
    equipment_materials()
    china_paint()
    stacks()

    rack=plate_rack()
    tray_water(rack)
    animated_drop(rack)

    pot=holder()
    chopsticks(pot)
    split_cane(pot)
    loose_tie(pot)

    hoop=drying_hoop()
    spoons(hoop)
    filling_tools(hoop)
    basket_handle()
    cups()
    tea_brush()

    bench=empty('wet strip',(0,0,0))
    scourer(bench)
    tea_lid(bench)
    rag=muslin()
    muslin_edges(rag)
    tea_debris(bench)
    last_tea(bench)
    droplets(bench)
    pooling(bench)
    running_beads()
    patina()
