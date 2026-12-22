"""Cold stores quay. Survey in base. All dimensions in metres, all colour linear.
Extend this module by adding a Batch to build() below. Slab construction
and water use the survey at the head of the file. Field paints wear on
a packed data image. Water uses this same bed under a moving coat, plus
explicit geometry on the runnels. Only the sockets and the loose parts
are animated. Every animated property survives an out-of-order seek.

Static batches have their local origin on the datum. Material animation is
keyed on sockets. No handlers or external maps required.
"""
from math import sin, cos, pi, tau, sqrt, atan2, hypot, exp
from random import Random
import bpy
import base
import craft
import numpy as np

SEED=761105
FEATHER_SEED=SEED+89
N_STAPLES,N_WASHERS=32,13
STONE_SEED, WATER_SEED, SCUFF_SEED, LITTER_SEED, GRIT_SEED = range(SEED+1,SEED+6)
ROWS_SOUTH, ROWS_NORTH = 4,11
COPING_ROWS=(42,47,14,14)
WALL_COURSE=(46,17)
N_BARS, N_SLOTS, N_SECTIONS=18,252,42
BENDS={1,4,6,7,12,16}
SNAPPED={3,14,26,43,110,143}
N_PATCHES,N_POOLS,N_RUNS=63,51,26
N_BOOTS,N_TYRES,N_SALT=80,18,42
N_TAR,N_OIL,N_WEED=22,8,15
N_CHIPS,N_SCALES,N_PINE,N_SHELL=2550,172,87,83
N_BUTTS,N_STRING,N_PAPER,N_CAPS,N_LABEL=27,24,31,15,13
EDGE_SEED=SEED+64
N_CHALK,N_GUANO,N_CRAMP=43,39,31
PRINT_SEED=SEED+58
FLOW_SEED=SEED+309
N_FRONTS=(4,2,3,2,3,1,3,1,2,1,1,1,2,1,2,1,2,2,1,2,3)
FIX_SEED=SEED+82
N_FRACTURES,N_INFILL=64,10
N_LIP_FLECKS,N_CORNER_GROUPS,N_MARGIN_GROUPS=417,44,52
N_MIRROR_EDGE=564
N_WALL_ROWS=3
MINERAL_SEED=SEED+497

# Survey, in world metres
X0,X1,Y0,Y1 = base.QUAY_RECT
DX,DY,_=base.DRAIN
CX=base.CHANNEL_X
LEFT,RIGHT,SOUTH,NORTH=DX-.25,DX+.25,DY-.32,DY+.32
CL,CR=CX-.09,CX+.09
LIP=X1-.74
HEAD=Y1-.74
PX,PY,PZ=base.PUDDLE
RX,RY=base.PUDDLE_RADII
M={}
PFX='QUAY_'


# Batched geometry -------------------------------------------------
class Batch:
    def __init__(self,name):
        self.name=PFX+name
        self.v=[]; self.f=[]; self.m=[]; self.slots={}; self.uv=[]
    def add(self,verts):
        i=len(self.v)
        self.v.extend(verts)
        return list(range(i,len(self.v)))
    def face(self,indices,mat):
        self.f.append(indices)
        self.m.append(self.slots.setdefault(mat,len(self.slots)))
    def plate(self,verts,mat): self.face(self.add(verts),mat)
    def join(self,a,b,m,closed=True):
        for j in range(0 if closed else 1,len(a)):
            self.face((a[j-1],a[j],b[j],b[j-1]),m)
    def box(self,rect,z0,z1,m,b=0,side=None,off=0):
        x,X,y,Y=rect
        a=self.add([(x,y,z0),(X,y,z0),(X,Y,z0),(x,Y,z0)])
        c=self.add([(x+off,y,z1-b),(X+off,y,z1-b),(X+off,Y,z1-b),(x+off,Y,z1-b)])
        self.face(a[::-1],side or m)
        self.join(a,c,side or m)
        if b:
            t=self.add([(x+b+off,y+b,z1),(X-b+off,y+b,z1),(X-b+off,Y-b,z1),(x+b+off,Y-b,z1)])
            self.join(c,t,m); c=t
        self.face(c,m)
    def disc(self,x,y,z,r,h,n,m,b=.0,mt=None):
        last=None
        for dz,rad in ((-h,r),(-b,r),(0,r-b)) if b else ((-h,r),(0,r)):
            a=self.add([(x+rad*cos(tau*i/n),y+rad*sin(tau*i/n),z+dz) for i in range(n)])
            if last:self.join(last,a,m)
            else:self.face(a[::-1],m)
            last=a
        self.face(a,mt or m)
    def emit(self):
        if not self.v:return
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.slots:me.materials.append(M[m])
        me.polygons.foreach_set("material_index",np.array(self.m,dtype=np.int32))
        if self.uv:
            uv=me.uv_layers.new(name=PFX+'Current')
            idx=np.empty(len(me.loops),dtype=np.int32)
            me.loops.foreach_get('vertex_index',idx)
            uv.data.foreach_set('uv',np.asarray(self.uv,dtype=np.float32)[idx].ravel())
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        col.objects.link(ob); ob.location.z=base.FLOOR_Z
        return ob

# Material helpers, in physical coordinates

# Cycles surfaces --------------------------------------------------
class Paint:
    def __init__(self,name,c,r=.5,metal=0.):
        m=bpy.data.materials.new(PFX+name); m.use_nodes=True
        M[name]=m
        self.m=m; self.t=m.node_tree; self.p=self.t.nodes.get("Principled BSDF")
        self.p.location=(420,120); self.t.nodes.get('Material Output').location=(820,120)
        self.row=0
        self.set("Base Color",c); self.set("Roughness",r); self.set("Metallic",metal)
        self._geo=None
    def node(self,k):
        n=self.t.nodes.new('ShaderNode'+k)
        n.location=(-1840+235*(self.row%9),600-490*(self.row//9))
        self.row+=1
        return n
    def geo(self,s='Position'):
        if self._geo is None:self._geo=self.node('NewGeometry')
        return self._geo.outputs[s]
    def connect(self,s,v):
        if isinstance(v,bpy.types.NodeSocket):self.t.links.new(v,s)
        elif isinstance(v,(list,tuple)) and s.type=='RGBA':s.default_value=(*v[:3],1.)
        else:s.default_value=v
    def set(self,key,v):self.connect(self.p.inputs[key],v)
    def math(self,op,a,b,clamp=False):
        n=self.node('Math'); n.operation=op;n.use_clamp=clamp
        self.connect(n.inputs[0],a);self.connect(n.inputs[1],b)
        return n.outputs[0]
    def mul(self,a,b):return self.math('MULTIPLY',a,b)
    def add(self,a,b):return self.math('ADD',a,b)
    def lin(self,a,k,b,clamp=False):
        n=self.node('Math');n.operation='MULTIPLY_ADD';n.use_clamp=clamp
        for i,v in enumerate([a,k,b]):self.connect(n.inputs[i],v)
        return n.outputs[0]
    def map(self,a,lo,hi):return self.lin(a,1/(hi-lo),-lo/(hi-lo),True)
    def mix(self,f,a,b,mode="MIX"):
        n=self.node('MixRGB');n.blend_type=mode
        for i,v in enumerate([f,a,b]):self.connect(n.inputs[i],v)
        return n.outputs[0]
    def vec(self,op,a,b):
        n=self.node('VectorMath');n.operation=op
        self.connect(n.inputs[0],a);self.connect(n.inputs[1],b)
        return n.outputs[0]
    def noise(self,scale,d=3,v=None,w=0,rough=.58):
        n=self.node('TexNoise')
        if w:
            n.noise_dimensions='4D';craft.drift(n.inputs['W'],'default_value',None,w)
        self.connect(n.inputs['Vector'],self.geo() if v is None else v)
        n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=d;n.inputs['Roughness'].default_value=rough
        return n.outputs[0]
    def relief(self,h,dist,strength=1.,normal=None):
        n=self.node('Bump')
        self.connect(n.inputs['Height'],h);self.connect(n.inputs['Strength'],strength)
        if normal is not None:self.connect(n.inputs['Normal'],normal)
        n.inputs['Distance'].default_value=dist
        return n.outputs[0]
    def move(self,v,speed):
        n=self.node("VectorMath");n.operation="ADD";self.connect(n.inputs[0],v)
        for k,s in enumerate(speed):
            if s:craft.drift(n.inputs[1],'default_value',k,s)
        return n.outputs[0]
    def animate(self):
        if self.t.animation_data:self.t.animation_data.action.name=self.m.name+'_Swell'

def wind(s):
    uv=s.move(s.geo(),(.0077,-.0021,0))
    swell=s.noise(6.6,1.3,s.vec('MULTIPLY',uv,(.67,1.,1.)),.018)
    chop=s.noise(24,1.65,s.vec('MULTIPLY',uv,(1.01,1.17,1)),.031)
    gust=s.map(s.noise(2.9,2.35,uv,.008),.354,.703)
    envelope=s.node('Value')
    envelope.label='Offshore gusts'
    value=envelope.outputs[0]
    for f in range(-2,127,3):
        value.default_value=.803+.086*cos(f*.112)+sum(.337*exp(-((f-k-2.)/9.81)**2) for k in base.GUSTS)
        value.keyframe_insert('default_value',frame=f)
    return s.mul(value,s.add(swell,s.mul(s.lin(gust,.435,.052),chop)))


# History is delimited in world space. One packed RGB data image. Channels
# hold dampness, ground value/wear and a signed rust / fuel film. The middle
# nine metres use ~2.2 mm texels. The ends are sampled more coarsely.
TW,TH=3072,4480
TEXELS=448
TL,TF,TB=-3.,-4.5,4.
IL=TW-(X1-TL)*TEXELS
IF=128
IB=IF+(TB-TF)*TEXELS
XCOEF=IL/(TL-X0); YCOEF=IF/(TF-Y0); NCOEF=(TH-IB)/(Y1-TB)
def field(s):
    n=s.node('SeparateXYZ');s.connect(n.inputs[0],s.geo())
    x,y=n.outputs[:2]
    X=s.add(s.lin(x,XCOEF,IL-TL*XCOEF),s.mul(TEXELS-XCOEF,s.math('MAXIMUM',s.add(x,-TL),0.)))
    Y=s.add(s.lin(y,YCOEF,IF-TF*YCOEF),s.mul(TEXELS-YCOEF,s.math('MAXIMUM',s.add(y,-TF),0.)))
    Y=s.add(Y,s.mul(NCOEF-TEXELS,s.math('MAXIMUM',s.add(y,-TB),0.)))
    u=s.node('CombineXYZ')
    s.connect(u.inputs[0],s.mul(X,1/TW));s.connect(u.inputs[1],s.mul(Y,1/TH))
    tex=s.node('TexImage');tex.image=bpy.data.images[PFX+'Footfall'];tex.extension='EXTEND'
    s.connect(tex.inputs[0],u.outputs[0])
    sep=s.node('SeparateXYZ');s.connect(sep.inputs[0],tex.outputs[0])
    return sep.outputs[:3]

class Field:
    def __init__(self):
        x=np.arange(TW,dtype=np.float32)+.5
        y=np.arange(TH,dtype=np.float32)+.5
        self.x=TL+(x-IL)/np.where(x<IL,np.float32(XCOEF),np.float32(TEXELS))
        self.y=np.where(y>IB,TB+(y-IB)/NCOEF,TF+(y-IF)/np.where(y<IF,np.float32(YCOEF),np.float32(TEXELS)))
        self.data=np.empty((TH,TW,4),dtype=np.float32);self.data[:]=(.325,.50,.50,1.)
    def local(self,x,y,dx,dy,a=0):
        c=cos(a);s=sin(a)
        wx=abs(dx*c)+abs(dy*s);wy=abs(dx*s)+abs(dy*c)
        l,h=self.x.searchsorted((x-wx,x+wx)); f,t=self.y.searchsorted((y-wy,y+wy))
        X=self.x[None,l:h]-x;Y=self.y[f:t,None]-y
        return self.data[f:t,l:h],X*c+Y*s,Y*c-X*s
    def apply(self,area,alpha,c):
        for i,val in enumerate(c):
            if val is None:continue
            area[:,:,i]+=(val-area[:,:,i])*alpha
    def oval(self,x,y,rad,ry,c,amount=.75,angle=0.,k=1.5,irregular=0.):
        area,u,v=self.local(x,y,rad*(1+irregular),ry*(1+irregular),angle)
        if area.size==0:return
        d=(u/rad)**2+(v/ry)**2
        if irregular:
            d+=irregular*(np.sin(18*u+52*v)+np.cos(87*u-14*v)*.7+.46*np.sin(161*u+201*v)+.3*np.cos(463*u-325*v))
        alpha=np.clip((1-d)*k,0,1)*amount
        self.apply(area,alpha,c)
    def line(self,x,y,X,Y,w,c,amount=.9,k=3.):
        length=hypot(X-x,Y-y)/2
        area,u,v=self.local((x+X)/2,(y+Y)/2,length+w,w,atan2(Y-y,X-x))
        if area.size==0:return
        alpha=np.clip((1-(np.maximum(0.,abs(u)-length)**2+v**2)/(w*w))*k,0.,1.)*amount
        self.apply(area,alpha,c)
    def bake(self):
        im=bpy.data.images.new(PFX+'Footfall',width=TW,height=TH,alpha=False,float_buffer=False)
        im.colorspace_settings.name='Non-Color'
        im.pixels.foreach_set(self.data.ravel())
        im.update();im.pack()
        del self.data


# Traffic, stains and tide lines -----------------------------------
def fractures(f,r):
    # Thermal cracks, fine forks and battered repairs off the main pour lines.
    for j in range(N_PATCHES):
        x=r.uniform(-2.93,2.39); y=r.uniform(-4.13,5.6)
        if j<7:
            x,y=[(1.92,-1.54),(-.67,-1.38),(1.82,.47),(-1.17,-2.07),(2.07,-2.55),(-1.77,.23),(.19,-1.72)][j]
        a=r.random()*tau;w=r.uniform(.052,.275);h=w*r.uniform(.31,.99)
        c=(.31,r.uniform(.625,.77),.491) if j<N_INFILL else (r.uniform(.24,.56),r.uniform(.19,.45),None)
        f.oval(x,y,w*1.1,h*1.13,(.69,.15,None),.9,a,7,.213)
        f.oval(x,y,w,h,c,.93,a,10,.181)
        for i in range(r.randint(3,9)):
            s=r.random()*tau
            xx=x+cos(a)*w*cos(s)-sin(a)*h*sin(s); yy=y+sin(a)*w*cos(s)+cos(a)*h*sin(s)
            f.oval(xx,yy,.012,.006,(.42,.2,None),.76,s,6,.14)
    for i in range(N_FRACTURES):
        x=r.uniform(-3.4,2.45);y=r.uniform(-3.95,6.75);a=tau*r.random()
        if i<16:
            x,y,a=r.choice([(LEFT,SOUTH,-2.72),(RIGHT,NORTH,.55),(1.75,-.83,-2.24),(CL,-.33,2.63),(1.68,-.61,1.46),
                            (CR,.32,.26),(RIGHT,SOUTH,-.89),(-1.69,NORTH,-1.21),(LIP,-2.69,3.06)])
            a+=r.uniform(-.55,.55)
        length=r.uniform(.16,1.22);t=0.;w=r.uniform(.0023,.0071);d=a
        while t<length:
            s=r.uniform(.019,.059)
            d=.69*d+.31*a+r.uniform(-.57,.57);b=w*(1.-.77*t/length)
            X=x+s*cos(d);Y=y+s*sin(d)
            f.line(x,y,X,Y,b*3.7,(.38,.31,None),.54,1.)
            f.line(x,y,X,Y,b,(.78,.026,None),.98,3.7)
            if r.random()<.175:
                z=d+r.choice([-1,1])*r.uniform(.55,1.38);u,v=x,y
                for k in range(r.randint(1,8)):
                    z+=r.uniform(-.62,.62)
                    U=u+s*.7*cos(z);V=v+s*.7*sin(z)
                    f.line(u,v,U,V,b*.61,(.59,.084,None),.83)
                    u,v=U,V
            x,y=X,Y;t+=s

def cart_tracks(f,r):
    for lane in range(N_TYRES//2):
        x,y,a,b,space=[(1.61,-3.56,.095,-.003,.61),(-1.51,-3.84,.56,-.093,.58),
            (1.49,-2.51,-.063,.035,.56),(-.365,-3.5,.24,.007,.63),
            (-2.55,-4.1,.076,-.005,.67),(1.48,-1.15,.072,-.008,.604),
            (1.38,-3.12,-.56,.013,.51),(-3.32,-2.4,1.18,-.11,.57),(-1.99,-2.51,-.08,-.032,.52)][lane]
        wd=r.uniform(.025,.047);length=r.uniform(4.6,8.1)
        for sign in [-1,1]:
            X=x+sign*space*.5
            amp=r.uniform(.21,.66)
            # Only evaluate the thin band swept by each wheel.
            lo,hi=f.y.searchsorted((y,y+length))
            for row in range(lo,hi,72):
                st=min(hi,row+72)
                v=f.y[row:st,None]-y
                center=X+a*v+b*v*v+.023*np.sin(4*v+lane)
                l,k=f.x.searchsorted((center.min()-wd*3.,center.max()+wd*3.))
                u=f.x[None,l:k]-center
                area=f.data[row:st,l:k]
                tread=np.abs(u)/wd
                bars=np.cos(151*v+92*np.abs(u))
                wear=np.clip(.76+.32*np.sin(6.12*v)+.13*np.sin(18.94*v)+.23*np.cos(58*v+u*13),0,1)
                wear*=np.clip(np.minimum(v,length-v)*2,0,1)
                f.apply(area,amp*np.maximum(0,1.-tread*.36)*wear,(.58,.29,None))
                tyre=(1.-tread+.09*bars)*8.
                score=np.clip(np.sin(260*u+1.3)+.05,0,1)
                f.apply(area,amp*wear*np.clip(tyre,0,1)*(.95-.31*score-.23*np.maximum(0,bars)),(.79 if lane%2 else .20,.085,None))

def boot(f,r,x,y,angle,side,variant,amount):
    size=r.uniform(.93,1.1)
    area,u,v=f.local(x,y,.095,.229,angle)
    u*=side/size;v/=size
    u+=.006*np.sin(30*v)
    toe=np.maximum((u/.054)**2+np.maximum(0.,(v-.077)/.077)**2,(-v-.006)*46+1.)
    heel=np.maximum((u/.044)**2+np.minimum(0.,(v+.098)/.051)**2,(v+.048)*62+1.)
    sole=np.minimum(toe,heel)
    edge=np.clip((1.-sole)*9.,0.,1.)
    if variant%2:
        grip=np.cos((v-abs(u)*.51)*292)
        grip=np.where(abs(u)>.035,np.sin(v*291+1.),grip)
    else:
        grip=np.cos(254*v+.72*np.sign(u))-.66*np.cos(243*u+1.4)
    stamp=np.maximum(np.clip((grip+.36)*2.,0.,1.),np.clip((sole-.7)*6.,0.,1.))*edge
    fade=np.clip(.64+.22*np.cos(32*u+18*v)+.32*np.sin(66*v+1.2)+.21*np.cos(363*u-172*v),0.,1.)
    f.apply(area,edge*amount*.36,(.51,.26,None))
    f.apply(area,stamp*fade*amount,(.78 if variant%3 else .08,.09 if variant%4 else .71,None))
    if variant%3==1:
        xx=x+.108*sin(angle);yy=y-.108*cos(angle)
        f.oval(xx+.011,yy-.019,.045,.067,(.64,.068,None),.7,angle-.34,1.45,.12)
        for i in range(6):
            s=r.uniform(-.042,.042)
            f.line(xx+s,yy,xx+s+r.uniform(-.01,.01),yy-r.uniform(.043,.118),r.uniform(.001,.005),(.74,.124,None),.54)
def footfalls(f,r):
    # Stopping and pivoting at the counter, heels kicked back into the lane.
    starts=[(1.42,.01,.14),(-1.5,-1.,1.22),(2.24,-2.95,.16),(-1.99,-3.75,-.42),
            (1.35,-3.29,-.012),(.02,-.76,2.76),(1.77,2.12,2.97),(-1.48,.18,-.32),
            (1.9,-.91,-.21),(-1.45,-.74,-1.57)]
    for j,(x,y,a) in enumerate(starts):
        for i in range(N_BOOTS//len(starts)):
            side=(-1)**i
            u=x+side*.119*cos(a);v=y+side*.119*sin(a)
            boot(f,r,u,v,a-side*.148+r.uniform(-.15,.15),side,j,r.uniform(.32,.91))
            step=r.uniform(.27,.56)
            x-=sin(a)*step;y+=cos(a)*step
            a+=r.uniform(-.15,.15)
            if not -3.4<x<2.312 or not -4.24<y<5.1:
                x=r.uniform(-1.67,2.08);y=r.uniform(-2.21,3.22);a=r.uniform(-1.01,1.01)

def tides(f,r,paths,rim):
    # Fines carried by the water leave ochre rims outside the present flow.
    centres=[(x,y) for x,y,z in base.WEEPS+base.GUTTER_LEAKS]
    centres += [(DX,DY),(1.41,-.29),(1.64,-2.91),(-1.44,-1.08),(1.48,.69),(.73,-1.63),
               (.12,-2.57),(1.38,-1.94),(1.22,-3.23),(2.02,-2.17),(-.58,-2.47),(-.71,-.74)]
    centres += [(r.uniform(-3.8,2.3),r.uniform(-3.98,17.)) for _ in range(N_POOLS-len(centres))]
    for j,(x,y) in enumerate(centres):
        w=r.uniform(.19,.58);h=r.uniform(.12,.49);a=r.random()*pi
        if j in (8,13,14):w*=1.47;h*=1.56
        f.oval(x,y,w*1.58,h*1.57,(.51,.392,None),.85,a,1.65,.145)
        f.oval(x,y,w,h,(.88,.447,None),.9,a,1.5,.115)
        s=r.uniform(.46,.69)
        f.oval(x+.78*w*cos(a),y+.78*w*sin(a),w*s,h*s,(.769,.49,None),.87,a-.41,1.82,.16)
    for j in range(0,len(rim),3):
        x,y=rim[j]
        f.oval(PX+x,PY+y,.148,.116,(.672,.39,None),.73,0.,1.08,.21)
    for x,y,z in base.WEEPS:
        f.oval(x-.105,y-.345,.289,.311,(.241,.446,None),.71,-.43,1.4,.17)
        f.oval(x,y,.132,.126,(.811,.414,None),.87,0,1.2,.141)
    for run in paths:
        for i,(x,y,nx,ny,rad,z,t) in enumerate(run):
            if i%3==0:
                f.oval(x,y,rad*2.22+.031,rad*2.36+.019,(.397,.422,None),.7,0.,1.35,.16)
    for i in range(N_SALT):
        x,y=r.choice(centres[:18]);s=r.random()*tau
        x+=.39*cos(s);y+=.43*sin(s)
        for j in range(r.randint(7,27)):
            a=s+pi*.5+r.uniform(-.42,.42)
            w=r.uniform(.016,.064)
            X=x+cos(a)*w;Y=y+sin(a)*w
            f.line(x,y,X,Y,r.uniform(.003,.015),(.19,.762,None),r.uniform(.091,.25),1.63)
            f.line(x,y,X,Y,r.uniform(.001,.0046),(.27,.84,None),r.uniform(.09,.4))
            x,y=X,Y;s+=w*1.726
    for x,y in [(1.42,.44),(1.67,-1.479),(-.68,-1.203),(.59,.65),(-.53,-2.76),(1.19,-3.28),
                (2.34,1.47),(1.88,-2.93)][:N_OIL]:
        f.oval(x,y,r.uniform(.13,.36),r.uniform(.065,.158),(.75,.387,.038),.94,r.random()*tau,1.38,.22)

def corrosion(f,r):
    for x,y,z in base.POSTS+base.BOLLARDS+((base.TAP_NOSE[0],.14,0.),):
        w=.305 if x<2. else .28
        if (x,y)==(base.TAP_NOSE[0],.14):w=.146
        f.oval(x,y,w*1.49,w*1.4,(.55,.35,.74),.73,0,1.46,.156)
        f.oval(x,y,w,w,(.37,.148,.98),.98,0,2.84,.13)
        for j in range(7):
            a=r.uniform(-pi,pi);s=r.uniform(.2,.51)
            f.oval(x+cos(a)*s*.61,y+sin(a)*s*.61,s*.5,r.uniform(.01,.045),(.36,.32,.995),r.uniform(.43,.82),a,1.57,.133)
    for x,y,X,Y in [(CL,NORTH,CL,Y1),(CR,NORTH,CR,Y1),(LEFT,NORTH,RIGHT,NORTH),(LEFT,SOUTH,RIGHT,SOUTH),
                    (LEFT,SOUTH,LEFT,NORTH),(RIGHT,SOUTH,RIGHT,NORTH)]:
        f.line(x,y,X,Y,.14,(.57,.306,.69),.68,1.2)
        f.line(x,y,X,Y,.041,(.56,.187,.91),.85,1.41)
    # Round bottom mark from the pail being moved.
    for i in range(2):
        x,y,z=base.PAIL_WATER
        x+=i*.242;y+=i*.216
        area,u,v=f.local(x,y,.209,.209)
        d=np.sqrt(u*u+v*v)
        f.apply(area,np.clip(1.-abs(d-.159)*26.,0.,1.)*.73,(.71,.31,None))
        f.apply(area,np.clip(1.-abs(d-.168)*147.,0.,1.)*.87,(.41,.18,.78))


def edge_mask(f):
    """Old lime edge marking, abraded by lines. Salt spray, lichen patches,
    guano and ferric shadows from the bollards and old rings."""
    r=Random(EDGE_SEED)
    for i in range(N_CHALK):
        y=Y0+i*(Y1-Y0)/N_CHALK
        w=r.uniform(.023,.046)
        x=X1-r.uniform(.061,.071)
        for j in range(r.randint(6,12)):
            s=r.uniform(.029,.141)
            f.line(x,y,x,y+s,w,(.268,.995,None),r.uniform(.26,.81),5.)
            x+=r.uniform(-.002,.003);y+=s+r.uniform(-.025,.071)
    for i in range(122):
        x=r.uniform(LIP+.04,X1-.007);y=r.uniform(-3.31,13.45)
        f.oval(x,y,r.uniform(.036,.18),r.uniform(.026,.11),(r.uniform(.15,.61),r.uniform(.227,.623),None),.68,r.random()*tau,2.73,.21)
    for j in range(N_GUANO):
        x=r.uniform(LIP-.126,X1-.028);y=r.uniform(-3.47,9.53)
        a=r.random()*tau
        u,v=cos(a),sin(a)
        f.oval(x,y,.038,.026,(.21,.94,None),r.uniform(.26,.81),a,5.,.21)
        f.oval(x-.004,y,.021,.009,(.25,.227,None),.71,a,2.83,.19)
        for k in range(9):
            t=r.uniform(-.07,.10)
            X=x+u*t+r.gauss(0,.016); Y=y+v*t+r.gauss(0,.016)
            f.oval(X,Y,r.uniform(.005,.021),r.uniform(.0025,.011),(.2,.964,None),r.uniform(.51,.92),a,2.24,.19)
    for x,y,z in base.BOLLARDS:
        for j in range(13):
            t=r.uniform(-.221,.212)
            u=r.uniform(-.563,.631)
            d=r.uniform(.003,.019)
            f.line(x+.025,y+t,X1,y+t+u,d*1.68,(.375,.14,.603),.65,1.55)
            f.line(x+.025,y+t,X1,y+t+u,d,(.277,.673,.512),r.uniform(.27,.71),2.16)

def coping_finish():
    s=Paint('Granite',(.13,.127,.122))
    wet,wear,oxide=field(s)
    blocks=s.geo('Random Per Island')
    base=s.mix(blocks,(.076,.091,.103),(.239,.205,.163))
    cloud=s.noise(4.1,4)
    colour=s.mix(.52,base,s.lin(cloud,1.67,-.15,True),'MULTIPLY')
    crystal=s.noise(101,2.2);pepper=s.noise(308,1.83)
    bright=s.map(s.add(crystal,s.mul(pepper,.52)),.842,1.031)
    colour=s.mix(bright,colour,(.36,.349,.326))
    dark=s.map(pepper,.423,.205)
    colour=s.mix(dark,colour,(.042,.034,.028))
    lime=s.map(s.add(wear,s.mul(crystal,.495)),.911,1.164)
    colour=s.mix(s.mul(lime,s.map(pepper,.284,.528)),colour,(.534,.508,.391))
    weather=s.noise(19,3)
    rust=s.map(s.add(oxide,s.mul(weather,.374)),.82,1.157)
    colour=s.mix(rust,colour,s.mix(.76,(.289,.116,.038),(.086,.027,.012)))
    damp=s.map(s.add(wet,s.mul(cloud,.47)),.45,.91)
    colour=s.mix(damp,colour,(.412,.418,.412),'MULTIPLY')
    colour=s.mix(.67,colour,s.lin(wear,1.76,.126,True),'MULTIPLY')
    s.set('Base Color',colour)
    s.set('Roughness',s.lin(weather,.477,.113))
    s.set('Coat Weight',s.lin(damp,.73,.13))
    s.set('Coat Roughness',s.lin(damp,-.162,.281))
    relief=s.relief(s.add(weather,s.mul(s.add(crystal,s.mul(pepper,.38)),.344)),.0031)
    s.set('Normal',relief)
    s.set('Coat Normal',s.relief(cloud,.00192,.59,relief))

def cramps(v,r,x,y):
    # Lead caulking around the broad heads, shiny where boots have worn the top.
    b=r.uniform(.081,.115)
    w=r.uniform(.014,.023)
    p=basis(x,y,r.uniform(-.061,.061))
    outline=[(-1,-1),(1,-1),(1,-.636),(.52,-.429),(.52,.424),(1,.696),(1,1),
             (-1,1),(-1,.603),(-.532,.476),(-.542,-.481),(-1,-.643)]
    ring=None
    for k,z,m in ((1.21,-.0015,'Sump'),(1.165,.00025,'Pitch'),(1.05,.0003,'Mortar'),(.954,.00118,'Oxide')):
        row=v.add([p(u*w*k,t*b*k,z) for u,t in outline])
        if ring:v.join(ring,row,m)
        ring=row
    v.face(ring,r.choice(('Oxide','Cast','Oxide')))
    for side in [-1.,1.]:
        xx,yy,_=p(0.,side*b*.767,0.)
        bolt(v,r,xx,yy,.00118,w*.44)

def shore_fragments():
    r=Random(EDGE_SEED+2)
    v=Batch('CopingGrit')
    # Chips and orange rust flakes in the joints.
    for i in range(N_LIP_FLECKS):
        x=r.choice([LIP+.016,X1-.485,X1-.071])+r.gauss(0,.042);y=r.uniform(-3.2,8.71)
        x=min(x,X1-.017)
        p=basis(x,y,r.random()*tau)
        m=r.choice(('Ochre','Shale','Quartz','Cockle','Mortar','Pitch','Oxide'))
        w=r.uniform(.0027,.0124)
        edge=v.add([p(w*cos(j*tau/5),.69*w*sin(j*tau/5),-.0019) for j in range(5)])
        tip=v.add([p(.27*w,.15*w,r.uniform(.0013,.0052))])[0]
        for j in range(5):v.face((edge[j-1],edge[j],tip),m)
    v.emit()

# The lane has been repeatedly dug up for the water main. The colour and
# normal of each section are baked together with the wheel and foot marks.
# The top remains level under the shoes, the ground height never floats.
def repairs(f):
    r=Random(9471189)
    def joint(x,y,X,Y,w):
        d=hypot(X-x,Y-y)
        if d<.012:return
        nx=(y-Y)/d;ny=(X-x)/d
        n=max(2,int(d/.063))
        a,b=x,y
        for i in range(n):
            offset=r.uniform(-.0021,.0021) if i<n-1 else 0.
            u=x+(X-x)*(i+1)/n+offset*nx
            v=y+(Y-y)*(i+1)/n+offset*ny
            h=w*r.uniform(.725,1.25)
            f.line(a,b,u,v,h*3.,(.522,.207,None),.51,1.06)
            if r.random()<.723:
                k=h*r.uniform(1.24,1.92)
                f.line(a+nx*k,b+ny*k,u+nx*k,v+ny*k,h*.53,(.21,.701,None),r.uniform(.32,.78))
            f.line(a,b,u,v,h,(.697,.026,None),r.uniform(.82,1),3.28)
            if r.random()<.21:
                X1=a+nx*r.uniform(-.012,.011);Y1=b+ny*r.uniform(-.012,.011)
                f.oval(X1,Y1,r.uniform(.005,.022),r.uniform(.004,.013),(.647,.126,None),.82,atan2(v-b,u-a),3.4,.208)
            a,b=u,v
    # Sawn repair seams, staggered end joints and three paler infills.
    lines=[]
    for j,(a,b) in enumerate(pairs((-2.79,-2.271,-1.69,-1.023,-.207,.412,.733,.95,1.13,1.364,1.954,LIP))):
        drain_side=j in (5,6,8)
        if j==7:continue
        lo=-1.158 if j in (6,8) else -2.91
        hi=3.72 if a<.95 else 4.58
        if j in (6,8):
            h=r.uniform(.242,.305)
        elif drain_side:h=.429
        else:h=r.uniform(.683,.944)
        if j in (9,10):
            ys=[.672]
            for side in (-1,1):
                t=ys[0]
                while lo<t<hi:
                    t+=side*r.uniform(.59,.848)
                    ys.append(t)
            ys=sorted(ys)
        else:ys=edges(lo,hi,round((hi-lo)/h),r,.10)
        lines.append((a,ys[0],a,ys[-1],.0061 if drain_side else .0056))
        for i,(c,d) in enumerate(pairs(ys)):
            x=(a+b)*.5;y=(c+d)*.5
            area,u,v=f.local(x,y,(b-a)/2,(d-c)/2)
            bright=(j==10 and .79<y<1.3) or (j==4 and -1.7<y<-.98) or (j==2 and -.69<y<.022)
            # Mineral bloom on new cement, rub and broken corners on the old.
            tone=(.714 if bright else r.uniform(.327,.513) if drain_side else r.uniform(.397,.551))
            moisture=r.uniform(.226,.455)
            area[:,:,1]*=.47
            area[:,:,1]+=.53*tone
            area[:,:,0]=moisture
            if j==6 or j==8:
                f.oval(x,y,.091,.112,(.511,.177,.614),.54,.14,1.63,.11)
            if r.random()<.29:
                f.oval(a,d,.031,.026,(.56,.058,None),.93,.17,4.7,.14)
            lines.append((a,c,b,c+r.uniform(-.006,.006),r.uniform(.004,.0072)))
    for row in lines:joint(*row)
    for x,y in ((2.941,3.602),(2.65,.635)):
        f.oval(x,y,.209,.153,(.539,.214,.987),.915,.59,1.47,.191)
        for j in range(15):
            a=r.uniform(-pi,pi)
            f.oval(x+.115*cos(a),y+.115*sin(a),r.uniform(.029,.089),r.uniform(.006,.021),(.649,.199,.968),.84,a,1.26,.21)
    # Four shallow abrasions from hauling lines across the coping.
    for x,y,slope in ((2.465,3.475,-.24),(2.431,3.567,-.28),(2.484,2.78,.34),(2.47,.565,-.57)):
        for d,w,col,alpha in ((0,.051,(.4,.21,None),.5),(0,.022,(.39,.105,None),.86),(-.018,.007,(.21,.768,None),.88)):
            f.line(x,y+d,3.241,y+d+slope,w,col,alpha,1.66)
        for k in range(8):
            d=r.uniform(-.02,.015)
            f.line(x,y+d,3.23,y+slope+d+r.uniform(-.012,.012),r.uniform(.001,.004),(.346,.658,None),r.uniform(.12,.58))

def last_wash(f,paths):
    r=Random(551239)
    # Lighter old concrete in the wash corner, and salt efflorescence in
    # the damp joins. The pale islands also catch the cool light from port.
    f.oval(-1.926,-.118,.716,.556,(.369,.692,None),.577,.12,1.63,.124)
    f.oval(-1.276,-.174,.411,.597,(.386,.686,None),.48,.56,1.57,.139)
    for i,wash in enumerate(WASH):
        x,y,a,b,bearing,lo,hi=wash
        f.oval(x,y,a*1.08,b*1.09,(.457,.277,None),.667,bearing,3.71,.097)
        f.oval(x,y,a,b,(.91,.634 if i<4 else .514,None),.82,bearing,5.32,.068)
        for j in range(63):
            u,v=rimpoint(wash,lo+(hi-lo)*j/63)
            f.oval(u,v,r.uniform(.0031,.015),r.uniform(.003,.01),(.581,.879,None),r.uniform(.225,.838),bearing,1.57,.19)
        for j in range(47):
            t=r.uniform(lo,hi)
            u,v=rimpoint(wash,t)
            a0=r.gauss(0.,.037)
            f.oval(u+cos(t+bearing)*a0,v+sin(t+bearing)*a0,r.uniform(.002,.008),r.uniform(.0017,.006),
                   (.927,r.choice((.32,.748,.622)),None),r.uniform(.3,.86),bearing,3.)
    # Thin, very wet depressions. A bright crescent of evaporated brine
    # breaks away from the current front of each pool.
    hollows=[(1.733,1.673,.331,.196,.72),(1.543,1.247,.178,.089,.66),
       (1.911,.735,.386,.166,-.23),(2.218,2.918,.244,.142,1.12),
       (1.566,-.553,.204,.282,-.36),(-.761,-.96,.37,.203,-.6),
       (-1.494,-.632,.176,.153,.49),(-.35,-1.617,.298,.139,-.154),
       (.287,-1.076,.237,.148,.686),(1.662,-1.371,.227,.142,.332),
       (1.855,-2.215,.211,.104,.93),(-1.572,.176,.244,.147,.616)]
    for i,(x,y,w,h,angle) in enumerate(hollows):
        f.oval(x,y,w*1.18,h*1.12,(.42,.601,None),.56,angle,3.17,.188)
        f.oval(x,y,w*1.06,h*1.036,(.61,.23,None),.732,angle,5.47,.101)
        f.oval(x,y,w,h,(.992,.452,None),.966,angle,7.17,.098)
        if i in (0,2,3,7,8,10):
            f.oval(x+.073,y-.023,w*.54,h*.56,(.931,.446,.063),.69+(.057*i)%.19,angle-.35-i*.261,1.704,.364)
    # Dirt washed from the gill trays. Follow actual bend of the channels
    # in the first quarter metre before it dilutes.
    for i in (0,2,4):
        for j,(x,y,nx,ny,w,z,d) in enumerate(paths[i][:28]):
            t=j/28.
            f.oval(x,y,.076*(1.12-t*.3),.061,(.94,.357,.991),.37*(1-t),.4,2.55,.34)
            for k in range(3):
                off=r.gauss(0.,.087)
                f.oval(x+nx*off,y+ny*off,r.uniform(.003,.014),r.uniform(.002,.008),(.84,.29,.996),r.uniform(.31,.98),atan2(-nx,ny),3.74,.266)
    # Rust leaking out underneath the grating. No evenly painted border.
    for k in range(44):
        y=r.uniform(-1.62,1.629)
        x=r.choice((LEFT,RIGHT) if y<NORTH else (CL,CR))
        spread=r.uniform(.066,.286)
        side=-1 if x<CX else 1
        t=r.uniform(-.64,.83)
        f.oval(x+side*spread*.451,y+.08*t,spread*.53,r.uniform(.012,.063),(.54,.343,.952),r.uniform(.338,.828),side*t,1.662,.23)
    # A pair of sweeping wheel arcs followed by two people crossing the lane.
    for sign in (-1.,1.):
        for i in range(97):
            def lane(t):
                return (-1.12+3.566*t,-1.623+.989*t+.71*t*t+sign*(.314+.058*t))
            x,y=lane(i/97);X,Y=lane((i+1)/97)
            fade=.723+.174*cos(i*.357+sign)+.096*sin(i*.742)
            f.line(x,y,X,Y,.036,(.618,.263,None),fade*.71,1.69)
            for k in (-1.,1.):
                d=.019*k
                f.line(x,y+d,X,Y+d,.006,(.77,.141,None),fade*.72)
    for i,(x,y,angle) in enumerate([
        (1.573,2.576,.33),(1.815,2.299,.407),(1.665,1.947,.187),
        (1.884,1.572,.14),(1.695,1.266,.246),(1.739,.921,.178),
        (1.498,.692,.662),(1.522,.31,.171),(1.75,.617,-.526),
        (2.149,.738,-.913),(2.298,.999,-.35),(.286,-.788,-1.527),
        (.564,-.944,-1.321),(.939,-.754,-1.129),(1.292,-.85,-1.482),
        (1.647,-.948,-1.615),(1.901,-1.142,-2.025),(.41,-1.659,2.02),
        (-.034,-1.604,1.513),(-.373,-1.302,1.03),(-.646,-1.387,1.23),
        (-.889,-1.103,1.285),(-1.24,-1.167,1.099),(-1.404,-.813,.472)]):
        boot(f,r,x,y,angle,(-1)**i,(4 if i in (1,4,6,10,13,16,20,23) else 7 if i%3 else 10),r.uniform(.69,.987))


def make_field(paths,rim):
    f=Field();r=Random(SCUFF_SEED)
    repairs(f)
    fractures(f,r);tides(f,r,paths,rim);corrosion(f,r)
    cart_tracks(f,r);footfalls(f,r)
    edge_mask(f)
    iron_shadows(f)
    sledge_marks(f)
    last_wash(f,paths)
    f.bake()

def asphalt(name='Apron',pool=False,flow=False):
    s=Paint(name,(.12,.115,.10))
    large=s.noise(1.53,5.5)
    middle=s.noise(8,4)
    grain=s.noise(42,3.2)
    dust=s.noise(237,1.2)
    damp,wear,petrol=field(s)
    # Angular crushed flint peeping through worn binder. The same detail
    # pushes the specular relief, except under standing water.
    v=s.node('TexVoronoi')
    v.voronoi_dimensions='2D'
    v.inputs['Scale'].default_value=108.
    s.connect(v.inputs['Vector'],s.geo())
    pebs=s.map(s.add(v.outputs[0],s.mul(dust,.35)),.662,.512)
    fleck=s.mul(pebs,s.lin(v.outputs['Color'],1.5,-.72))
    albedo=s.mix(s.map(s.add(large,s.mul(middle,.53)),.554,.99),(.122,.132,.139),(.261,.223,.176))
    albedo=s.mix(.79,albedo,s.lin(grain,1.82,-.114,True),'MULTIPLY')
    albedo=s.mix(.69,albedo,s.lin(s.add(dust,s.mul(fleck,.467)),2.48,-.569,True),'MULTIPLY')
    albedo=s.mix(.32,albedo,s.lin(s.geo('Random Per Island'),.63,.37),'MULTIPLY')
    rust=s.mul(s.map(petrol,.534,.88),s.map(s.add(middle,s.mul(grain,.485)),.542,.885))
    albedo=s.mix(rust,albedo,s.mix(grain,(.124,.012,.009),(.399,.105,.024)))
    pores=s.map(dust,.302,.185)
    mult=s.lin(wear,1.943,.024)
    albedo=s.mix(1.,albedo,mult,'MULTIPLY')
    salt=s.map(wear,.57,.92)
    albedo=s.mix(salt,albedo,(.487,.457,.37))
    # Wind catching wet patches. Vary the thickness of the dry tide fringe.
    level=s.add(s.add(s.mul(large,.67),s.mul(middle,.27)),s.add(s.mul(grain,.182),s.mul(damp,.71)))
    wet=1. if pool else s.map(s.add(level,s.mul(grain,.32)),.968,1.139)
    albedo=s.mix(wet,albedo,(.413,.466,.491),'MULTIPLY')
    film=s.map(petrol,.462,.138)
    oil=s.node("ValToRGB")
    ramp=oil.color_ramp
    ramp.elements[0].color=(.139,.093,.034,1.)
    ramp.elements[1].color=(.083,.23,.136,1.)
    for t,c in [(.34,(.095,.148,.138)),(.45,(.049,.071,.145)),(.61,(.156,.062,.11)),(.704,(.208,.16,.037))]:
        el=ramp.elements.new(t);el.color=(*c,1.)
    s.connect(oil.inputs[0],s.add(s.mul(middle,.717),s.mul(grain,.356)))
    albedo=s.mix(s.mul(film,s.lin(grain,.836,.089)),albedo,oil.outputs[0])
    s.set('Base Color',s.mix(s.mul(pores,.72),albedo,(.017,.012,.009)))
    s.set('Roughness',s.lin(grain,.29,.378))
    s.set('Specular IOR Level',.175)
    s.set("Coat Weight",s.lin(wet,.857,.143))
    s.set("Coat Roughness",s.add(s.lin(wet,-.277,.288),s.mul(grain,.071)))
    s.set("Coat IOR",1.478 if pool else 1.421)
    detail=s.add(s.add(grain,s.mul(dust,.23)),s.add(s.mul(fleck,.176),s.mul(wear,1.163)))
    top=s.relief(detail,.00289,s.lin(wet,-.754,.767))
    s.set('Normal',top)
    if flow:
        uv=s.node("TexCoord").outputs["UV"]
        uv=s.move(uv,(-.0087,.00012,0))
        crest=s.noise(23,1.22,s.vec("MULTIPLY",uv,(1.,.52,1)),.016)
        eddy=s.noise(53,1.3,s.vec("MULTIPLY",uv,(.33,1.,1)),.021)
        section=s.node('Attribute');section.attribute_name=PFX+'Section'
        abs_y=s.math('ABSOLUTE',section.outputs['Fac'],0.)
        margin=s.map(s.add(abs_y,s.mul(eddy,.306)),.621,.971)
        thread=s.noise(157,1.2,s.vec('MULTIPLY',uv,(.197,1.,1.)),.026)
        # Capillary wavelets advect down the bend. Aerated patches join and
        # separate against the rough kerb rather than drawing continuous lines.
        breaker=s.map(s.add(crest,s.mul(eddy,.49)),.794,1.063)
        foam=s.map(s.add(thread,s.mul(eddy,.82)),.811,1.167)
        froth=s.mul(foam,s.add(s.mul(margin,.84),s.mul(breaker,.53)))
        pearl=s.mix(.51,s.mix(grain,(.237,.249,.206),(.643,.628,.514)),thread,'MULTIPLY')
        s.set('Base Color',s.mix(froth,albedo,pearl))
        s.set('Coat IOR',1.467)
        n=s.relief(s.add(crest,s.mul(eddy,.542)),.01507)
        s.set('Coat Roughness',s.lin(eddy,.113,.009))
    else:
        n=s.relief(wind(s),.0211 if pool else .0129,wet,top)
    s.set('Coat Normal',n);s.animate()

def stone(name,c,t,rough=.47,metal=.0,scale=13,depth=.0025):
    s=Paint(name,c,rough,metal)
    a=s.noise(scale,4);b=s.noise(scale*6.5,2)
    u=s.add(s.mul(a,.72),s.mul(b,.28))
    m=s.mix(s.map(u,.34,.68),c,t)
    s.set('Base Color',s.mix(.48,m,s.lin(s.geo('Random Per Island'),.72,.28),'MULTIPLY'))
    s.set('Roughness',s.lin(s.map(a,.31,.65),.29,max(.075,rough-.17)))
    s.set('Normal',s.relief(s.add(s.mul(a,.65),b),depth))
    s.set('Coat Weight',.41);s.set('Coat Roughness',s.lin(a,.23,.035))

def materials():
    asphalt()
    water_finish()
    coping_finish()
    stone('Mortar',(.024,.029,.023),(.13,.12,.086),.65,0,8)
    stone('Oxide',(.037,.043,.038),(.20,.066,.014),.46,.3,32,.0017)
    stone('Galvanised',(.04,.051,.049),(.31,.34,.32),.29,.73,35,.0011)
    stone('Cast',(.029,.032,.029),(.147,.164,.151),.36,.68,21,.0011)
    stone('BrokenStone',(.084,.077,.062),(.246,.223,.189),.47,.0,38,.0034)
    stone('SaltStone',(.025,.045,.036),(.129,.143,.121),.47,.0,6,.0035)
    flushed_water()
    stone('Pitch',(.011,.012,.013),(.062,.061,.049),.398,0,31,.0012)
    Paint('Sump',(.009,.012,.012),.59)

def edges(a,b,n,r,amt=.18):
    return [a]+[a+(b-a)*(i+r.uniform(-amt,amt))/n for i in range(1,n)]+[b]
def pairs(a):return zip(a,a[1:])


# Concrete and stonework -------------------------------------------
def slab(v,r,rect,z0,z,mat,b,g,steps,spall=False):
    """Broken arris. Three rings, planed top and individually bruised corners."""
    x,X,y,Y=rect
    points=[]
    corners=[(x+g,y+g,1.,1.),(X-g,y+g,-1.,1.),(X-g,Y-g,-1.,-1.),(x+g,Y-g,1.,-1.)]
    for k,(u,w,nx,ny) in enumerate(corners):
        U,W,mx,my=corners[(k+1)%4]
        notch=r.randint(2,steps-2)
        chipped=spall and r.random()<.61
        for j in range(steps):
            f=(j+r.uniform(-.32,.32))/steps if j else 0.
            dx=nx if not j else .5*(nx+mx)
            dy=ny if not j else .5*(ny+my)
            h=r.uniform(-.25*g,.57*g)
            chip=0.
            if chipped and abs(notch-j)<2:
                chip=r.uniform(.009,.035)*(1 if j==notch else .26)
            foul=b*r.uniform(.54,1.42)+chip
            points.append((u+(U-u)*f+dx*h,w+(W-w)*f+dy*h,dx,dy,foul))
    # Repeated light blows have left two different faces on the arris. Cut
    # the silhouette locally without changing the poured level or the bed.
    worked=spall and ((mat=='Granite' and -2.8<y<5.6) or
                  (mat=='Apron' and X>-2.4 and -.9<Y<4.2))
    if worked:
        rr=Random(17009+int(664254*x)+int(y*9924))
        mod=[]
        for k,(u,w,dx,dy,h) in enumerate(points):
            U,W,nx,ny,H=points[(k+1)%len(points)]
            if mat=='Granite':h=min(h,.026)
            mod.append((u,w,dx,dy,h))
            dist=hypot(U-u,W-w)
            if dist<.047 or not (h>.009 or H>.009 or rr.random()<.35):continue
            # Only add samples on the visible long sides of the apron.
            if mat=='Apron' and not (-2.35<u<2.6 and -1.99<w<3.78):continue
            a,b0=(dx,dy) if (k+1)%steps==0 else (nx,ny)
            for i in range(2 if dist>.105 else 1):
                t=rr.uniform(.35,.67) if dist<=.105 else .31+.386*i+rr.uniform(-.116,.116)
                inset=rr.uniform(-.0014,.0022)
                amt=min(.028,max(.0013,((1.-t)*h+t*H)*rr.uniform(.33,1.43)))
                mod.append((u+(U-u)*t+a*inset,w+(W-w)*t+b0*inset,a,b0,amt))
        points=mod
    start=v.add([(u,w,z0) for u,w,dx,dy,h in points])
    ridge=v.add([(u,w,z-h*.72) for u,w,dx,dy,h in points])
    top=v.add([(u+dx*h,w+dy*h,z) for u,w,dx,dy,h in points])
    v.join(start,ridge,'Mortar' if mat=='Apron' else mat)
    if worked:
        mid=[]
        for u,w,dx,dy,h in points:
            d=h*rr.uniform(.24,.63)
            mid.append((u+dx*d,w+dy*d,z-rr.uniform(.068,.37)*h))
        shoulder=v.add(mid)
        for k,p in enumerate(points):
            m=mat if p[4]<b*1.32 else 'BrokenStone'
            v.face((ridge[k-1],ridge[k],shoulder[k],shoulder[k-1]),m if rr.random()>.33 else 'SaltStone')
            v.face((shoulder[k-1],shoulder[k],top[k],top[k-1]),m if rr.random()>.24 else 'BrokenStone')
    else:
        for k,p in enumerate(points):
            m=mat if p[4]<b*1.35 else 'BrokenStone'
            v.face((ridge[k-1],ridge[k],top[k],top[k-1]),m)
    v.face(top,mat)
    v.face(start[::-1],'Mortar')

def seam_tar(r,lines):
    v=Batch('HotPitch')
    r.shuffle(lines)
    for i,(x,y,X,Y) in enumerate(lines[:N_TAR]):
        last=None;d=hypot(X-x,Y-y)
        sx,sy=(y-Y)/d,(X-x)/d
        offset=r.uniform(.08,.38);run=r.uniform(.26,.57)
        for j in range(28):
            f=offset+run*j/27
            w=r.uniform(.009,.023)*max(.27,min(1.,j*.55,(27-j)*.53))
            drift=.004*sin(f*41)+r.uniform(-.003,.003)
            z=r.uniform(.00033,.00139)
            row=v.add([(x+f*(X-x)+sx*(w*a+drift),y+f*(Y-y)+sy*(w*a+drift),h)
                       for a,h in ((-1.,-.001),(-.67,z*.66),(.03,z),(.71,z*.85),(1.,-.001))])
            if last:v.join(row,last,'Pitch',False)
            last=row
    v.emit()

def apron(r):
    v=Batch('Subbase')
    v.box((X0,X1-.077,Y0,Y1-.077),base.SEA_Z-.18,-.188,'Mortar')
    v.emit()
    v=Batch('Rafts')
    seams=[]
    def pour(x,X,y,Y):
        g=r.uniform(.003,.006)
        visible=X>-4.2 and Y>-4.9 and y<7.6
        slab(v,r,(x,X,y,Y),-.195,r.uniform(-.00056,.00016),'Apron',r.uniform(.003,.008),g,13 if visible else 5,visible)
        # Pitch and sand behind expansion gaps, below the wet surface.
        v.box((x,X,y,Y),-.044,-.0066,'Pitch')
        if visible:
            if X!=CL and X!=LEFT:seams.append((X,y,X,Y))
            seams.append((x,y,X,y))
    for i,(x,X) in enumerate(pairs([X0,-6.12,-3.97,-1.69,CL,CR,LIP])):
        if x==CL:continue
        south=edges(Y0,SOUTH,ROWS_SOUTH,r,.095)
        north=edges(NORTH,HEAD,ROWS_NORTH,r,.13)
        for y,Y in pairs(south):pour(x, X if X!=CL else CR, y,Y)
        for y,Y in pairs(north):pour(x,X,y,Y)
        if X==CL:pour(x,LEFT,SOUTH,NORTH)
        elif x==CR:pour(RIGHT,X,SOUTH,NORTH)
        else:pour(x,X,SOUTH,NORTH)
    v.emit()
    seam_tar(r,seams)

def masonry(r):
    v=Batch('Whinstone')
    dogs=Batch('CrampIrons');dr=Random(EDGE_SEED+1)
    for side,(a,b) in enumerate(((Y0,Y1),(X0,LIP))):
        for i in range(2):
            w=X1 if not side else Y1
            l,h=((w-.74,w-.485),(w-.485,w))[i]
            n=COPING_ROWS[side*2+(1-i)]
            cuts=edges(a,b,n,r,.23)
            if side==0 and i==1:
                at=sorted(cuts[1:-1],key=lambda q: abs(q-1.1))[:N_CRAMP]
                for aj,t in enumerate(at):
                    x=X1-dr.choice((.128,.284,.372))
                    if all(hypot(x-xx,t-yy)>.266 for xx,yy,z in base.BOLLARDS):cramps(dogs,dr,x,t)
            if side: cuts=sorted([p for p in cuts if p<CL-.14 or p>CR+.14]+[CL,CR])
            for f,t in pairs(cuts):
                if side and f==CL:continue
                rect=(l,h,f,t) if not side else (f,t,l,h)
                near=not side and -4.<f<8.
                slab(v,r,rect,-.202,r.uniform(-.00165,.0003),'Granite',r.uniform(.006,.014),
                     r.uniform(.002,.006),10 if near else 4,True)
    v.emit();dogs.emit()
    v=Batch('TidalWall')
    for i in range(N_WALL_ROWS):
        z=.19+i*.36
        for side,(a,b) in enumerate(((Y0,Y1),(X0,X1-.303))):
            for f,t in pairs(edges(a,b,WALL_COURSE[side],r,.23)):
                w=X1 if not side else Y1
                l,h=w-.302,w-r.uniform(0,.019)
                rect=(l,h,f+.004,t-.003) if not side else (f+.005,t-.005,l,h)
                v.box(rect,-z-.356,-z,'SaltStone',r.uniform(.007,.021))
    v.emit()


# Gratings ---------------------------------------------------------
def bolt(v,r,x,y,z,w):
    """Countersunk flange and slotted head."""
    v.disc(x,y,z+.00018,w,.00185,10,'Oxide',0,'Sump')
    v.disc(x,y,z+.00055,w*.687,.00071,7,'Galvanised')
    a=r.random()*pi;u=cos(a)*w;h=sin(a)*w
    v.plate([(x+p*u-q*h,y+p*h+q*u,z+.00064) for p,q in [(-.5,-.112),(.5,-.112),(.5,.112),(-.5,.112)]],'Sump')

def bowed_bar(v,r,i,y):
    last=None
    w=.00734+r.uniform(-.0009,.00082)
    deflection=r.uniform(-.016,-.007) if i in BENDS else r.uniform(-.001,.0002)
    lean=r.uniform(-.009,.009) if i in BENDS else r.uniform(-.001,.001)
    count=13
    for j in range(count+1):
        t=j/count
        x=LEFT+.028+t*.444
        amp=max(0,sin(pi*t))**1.4
        z=.00037+deflection*amp+r.uniform(-.00041,.00009)
        yy=y+lean*amp
        edge=r.uniform(.0012,.0028)
        section=[(-w,-.036),(w,-.036),(w,-edge),(w-edge,0.),(-w+edge,0.),(-w,-edge)]
        row=v.add([(x,yy+dw,z+dz) for dw,dz in section])
        if not last:v.face(row[::-1],'Oxide')
        else:
            for k in range(len(section)):
                m=('Tread' if i not in (1,4,9,10,14,17) else 'OldCast') if k==4 else ('KnifeEdge' if k in (3,5) and r.random()<.83 else 'Oxide')
                if k in (1,2,0):m='Sump'
                v.face((last[k-1],last[k],row[k],row[k-1]),m)
        last=row
    v.face(row,'Oxide')

def slot(v,r,y,Y,busted,near):
    x,X=CL+.03,CR-.03
    count=round((y-NORTH)*N_SLOTS/(Y1-NORTH))
    changed=count%7 in (2,4)
    if changed:
        y+=.0086 if count%2 else -.00136
        Y-=.0075 if count%3 else -.004
    z=r.uniform(-.0012,.00024)-(.0028 if changed else 0.)
    if busted:
        e=CX+r.uniform(-.016,.027)
        for l,h,o in ((x,e-.018,-.0031),(e+.016,X,-.0065)):
            v.box((l,h,y,Y),-.042,z+o,'Oxide',.0028)
            t=e-.018 if l==x else e+.016
            d=.012 if l==x else -.012
            v.plate([(t,y,z+o-.0001),(t+d,.5*(y+Y),z+o-.0043),(t,Y,z+o-.00026)],'BrokenStone')
        return
    v.box((x,X,y,Y),-.026,z,'OldCast' if not near else 'Tread',.0036,'Oxide')
    if not near:return
    for i in range(3):
        # Three anti-skid lozenges. Polished high spots, missing ridges.
        if r.random()<.105:continue
        a=CX+(i-1)*.034;c=(y+Y)*.5; h=r.uniform(.010,.014)
        if changed:
            if i==1:continue
            h*=.74;c+=(i-1)*.0036
        diamond=[(a-.014,c),(a,c-h),(a+.014,c),(a,c+h)]
        low=v.add([(u,w,z-.00013) for u,w in diamond])
        top=v.add([(a+.77*(u-a),c+.69*(w-c),z+.0016) for u,w in diamond])
        v.join(low,top,'Cast')
        v.face(top,'KnifeEdge' if r.random()<.56 else 'Cast')

def drain(r):
    v=Batch('SiltBox');fix=Batch('Countersinks')
    v.box((LEFT,RIGHT,SOUTH,NORTH),-.188,-.143,'Sump')
    for sign in (-1,1):
        x=DX+sign*.23
        v.box((x-.02,x+.02,SOUTH,NORTH),-.182,-.00012,'Oxide',.003)
        y=DY+sign*.305
        v.box((LEFT+.04,RIGHT-.04,y-.015,y+.015),-.182,.0001,'Oxide',.002)
        v.box((x-.013,x+.013,SOUTH+.003,NORTH-.003),-.009,.0007,'Cast',.0017)
        for f in [.042,.299,.586]:bolt(fix,r,x,SOUTH+f,.0007,.0102)
        v.box((LEFT+.044,RIGHT-.044,y-.009,y+.009),-.008,.00083,'Cast',.0015)
        for xx in [LEFT+.089,RIGHT-.089]:bolt(fix,r,xx,y,.00083,.0079)
    for x in [DX-.074,DX+.074]:v.box((x-.009,x+.009,SOUTH,NORTH),-.061,-.008,'Cast',.002)
    for i in range(N_BARS):bowed_bar(v,r,i,SOUTH+.045+i*(.55/(N_BARS-1)))
    # Catch basket, trapped stems and a black level just below the iron
    for j in range(19):
        x=DX+.021*(j-9)
        v.box((x-.003,x+.003,SOUTH,NORTH),-.108,-.082,'Oxide')
    v.plate([(LEFT,SOUTH,-.0126),(RIGHT,SOUTH,-.0126),(RIGHT,NORTH,-.0126),(LEFT,NORTH,-.0126)],'InkWater')
    v.emit()
    v=Batch('RunoffChannel')
    v.box((CL,CR,NORTH,Y1),-.184,-.081,'Sump')
    v.box((CL+.016,CR-.016,NORTH,Y1),-.072,-.0096,'InkWater')
    for i,(a,b) in enumerate(pairs(edges(NORTH,Y1,N_SECTIONS,r,.045))):
        for sign in (-1,1):
            x=CX+sign*.074
            v.box((x-.016,x+.016,a+.001,b-.001),-.15,-.0003,'Cast',.0023,'Oxide')
            xx=x+.011*sign
            v.box((xx-.002,xx+.002,a+.004,b-.004),-.007,.00049,'Oxide',.00095)
            for yy in (a+.029,b-.029):bolt(fix,r,x-.002*sign,yy,-.00027,.0081)
        n=N_SLOTS//N_SECTIONS
        for j in range(n):
            y=a+j*(b-a)/n; Y=a+(j+1)*(b-a)/n
            slot(v,r,y+.002,Y-.028,n*i+j in SNAPPED,a<5.)
    v.emit();fix.emit()

# The solid apron is the bed of the water. The upper interface shades as
# saturated stone under a textured dielectric. Ribbons carry distance
# downstream in UV.x (metres), letting normals travel round the bends.

# Standing water and the meltwater channels ------------------------
def water_finish():
    asphalt('Sheet',pool=True)
    asphalt('Rill',pool=True,flow=True)

def mirror_outline(r):
    n=N_MIRROR_EDGE
    # Quartered longshore puddle, beyond the untouched LIFE impact oval.
    rim=[]; perturb=0.
    for i in range(n):
        a=tau*i/n; x,y=cos(a),sin(a)
        perturb=.73*perturb+r.uniform(-.033,.033)
        q=max(1.05,1.179+.127*cos(3*a+.83)+.074*sin(7*a)+.057*sin(13*a+1.)+.042*cos(31*a)+perturb)
        k=1.02+.20*max(0,x)+.16*cos(4*a+.55)+.045*sin(17*a)
        u,w=RX*x*q*max(1.02,k),RY*y*q
        if PX+u>LEFT-.036 and PY+w>SOUTH-.027:
            if x>0 and y>0:
                d=max((LEFT-.035-PX)/u,(SOUTH-.024-PY)/w)
                u*=d; w*=d
        rim.append((u,w))
    return rim

def rain_pool(rim):
    n=len(rim)
    v=Batch('Mirror')
    t=v.add([(PX+x*.978,PY+y*.978,PZ) for x,y in rim])
    # A triangle fan preserves the flat plane even through concave bites.
    pivot=v.add([(PX,PY,PZ)])[0]
    for j in range(n):v.face((pivot,t[j-1],t[j]),'Sheet')
    b=v.add([(PX+x,PY+y,-.0018) for x,y in rim])
    m=v.add([(PX+x*.989,PY+y*.989,PZ-.0011) for x,y in rim])
    v.join(b,m,'Sheet'); v.join(m,t,'Sheet')
    v.emit()
    return rim

def runoff_paths():
    r=Random(WATER_SEED)
    paths=[]
    for i,(x,y,z) in enumerate(base.WEEPS):
        paths.append(((x,y),(x+.104+i*.034,-1.03),(LEFT+.008,-1.654+.156*i),(.054,.042,.039)[i]))
        paths.append(((x-.012,y),(x-.11,-1.43),(LEFT+.005,-1.742+.129*i),(.016,.023,.017)[i]))
    for i,(x,y,z) in enumerate(base.GUTTER_LEAKS):
        end=(RIGHT-.008,-1.603) if not i else (CR-.005,y+.38)
        paths.append(((x,y),(x-.46,y-.06),end,.041))
        paths.append(((x,y),(x-.14,y+.51),(end[0],end[1]+.11),.018))
    x,y,z=base.PAIL_WATER
    paths.extend([((x-.05,y-.02),(1.29,-.62),(CR-.003,-.655),.034),
                  ((x,y+.06),(1.505,-.55),(CR-.003,-1.097),.017),
                  ((1.76,-2.96),(1.67,-1.94),(RIGHT-.005,-1.698),.081),
                  ((1.075,-1.925),(1.064,-1.858),(.938,SOUTH+.005),.055)])
    for j in range(N_RUNS-len(paths)):
        y=r.uniform(.35,10.4)
        right=(j%2)==1
        x=2.25 if right else -.74
        xe=CR-.004 if right else CL+.004
        paths.append(((x,y),((x+xe)/2,y-.68),(xe,y-.507),r.uniform(.023,.072)))
    paths.extend([((-1.157,-.588),(-1.343,-1.176),(LEFT+.004,-1.727),.011),
                  ((-.36,-.541),(-.162,-1.215),(LEFT+.005,-1.521),.0093),
                  ((.57,-.543),(.443,-1.077),(LEFT+.008,-1.242),.012),
                  ((2.008,1.57),(1.775,1.383),(CR-.006,.37),.032),
                  ((1.859,.876),(1.613,.524),(CR-.006,.276),.024)])
    rows=[]
    for j,((x,y),(xx,yy),(ex,ey),width) in enumerate(paths):
        prev=None; length=0; run=[]
        count=72 if j<16 else 54 if j>=N_RUNS else 32
        a=r.uniform(0,tau);b=r.uniform(0,tau)
        for i in range(count+1):
            t=i/count;u=1-t
            tx,ty=(xx-x)*u+(ex-xx)*t,(yy-y)*u+(ey-yy)*t
            d=max(.0001,hypot(tx,ty))
            nx,ny=-ty/d,tx/d
            h=(sin(17*t+a)*.018+cos(39*t+b)*.006+cos(58*t)*.0025)*sin(t*pi)
            px=x*u*u+2*t*u*xx+t*t*ex+h*nx
            py=y*u*u+2*t*u*yy+t*t*ey+h*ny
            if prev:length+=hypot(px-prev[0],py-prev[1])
            prev=px,py
            rad=width*(.72+.44*t+.18*cos(24*t+a)+.13*sin(43*t+b)+r.uniform(-.088,.088))
            z=(.0025+.0007*sin(j*1.58)+.00024*cos(t*21+j))*(1-max(0,t-.92)*9)
            if j==15:
                # Leave LIFE's full rain oval level and free of moving foam.
                z+=.00158*u
            else:
                # Keep the splash point itself close to the floor datum.
                gate=min(1.,length/.071)
                z*= (.058+.942*gate)*(.48+.52*min(1.,length/.84))
                rad*=.054+.946*sqrt(gate)
                if j%2:rad*=.792+.243*sin(63*t+a)
            run.append((px,py,nx,ny,rad,z,length+j*.624))
        rows.append(run)
    return rows

def rivulets(paths):
    v=Batch('Melt');section=[]
    for run in paths:
        last=None
        for x,y,nx,ny,rad,z,travel in run:
            row=[]
            for a,b in [(-1,-.00072),(-.873,z*.76),(-.66,z),(.08,z*1.067),(.69,z),(.866,z*.72),(1,-.00072)]:
                section.append(a)
                row.extend(v.add([(x+rad*nx*a,y+rad*ny*a,b)]))
                v.uv.append((travel,rad*a))
            if last:v.join(row,last,'Rill',False)
            last=row
    ob=v.emit()
    for p in ob.data.polygons:p.use_smooth=True
    strip=ob.data.attributes.new(PFX+'Section','FLOAT','POINT')
    strip.data.foreach_set('value',np.asarray(section,dtype=np.float32))


# Small salvage and organic fragments ------------------------------
def debris_finishes():
    # Small parts are laid into the paving, never a surface decal stack.
    for n,c,t,rough,metal,scale,depth in [
          ('Shale',(.035,.042,.044),(.125,.117,.104),.42,0,179,.00036),
          ('Quartz',(.11,.127,.139),(.317,.29,.244),.35,0,176,.00034),
          ('Ochre',(.072,.05,.029),(.218,.136,.072),.39,0,158,.00029),
          ('Pine',(.177,.089,.026),(.42,.265,.102),.43,0,66,.00051),
          ('Deal',(.208,.146,.066),(.595,.463,.31),.39,0,126,.00052),
          ('Bark',(.061,.031,.012),(.234,.108,.039),.48,0,134,.00059),
          ('Cockle',(.387,.27,.153),(.813,.735,.57),.28,0,112,.00031),
          ('Mussel',(.009,.011,.019),(.053,.066,.127),.25,.09,101,.00024),
          ('Pearl',(.204,.186,.233),(.584,.634,.511),.25,.23,198,.00016),
          ('Claw',(.213,.041,.018),(.56,.163,.042),.34,.05,80,.00032),
          ('Scale',(.22,.26,.31),(.69,.746,.7),.231,.44,171,.00013),
          ('Herring',(.079,.128,.167),(.355,.381,.355),.17,.62,201,.00009),
          ('Cork',(.35,.124,.028),(.74,.417,.142),.57,.0,560,.00018),
          ('Ash',(.023,.015,.011),(.14,.102,.094),.72,0,480,.00031),
          ('Jute',(.17,.103,.039),(.39,.272,.165),.55,0,236,.00051),
          ('Hemp',(.24,.189,.117),(.613,.535,.408),.43,0,301,.00034),
          ('Twine',(.013,.098,.105),(.067,.269,.219),.47,0,217,.00045),
          ('Dulse',(.066,.015,.008),(.154,.052,.023),.223,0,119,.00022),
          ('Wrack',(.023,.027,.008),(.117,.124,.022),.193,0,86,.00022),
          ('Kelp',(.014,.027,.013),(.034,.102,.049),.184,0,111,.00028),
          ('Kraft',(.178,.078,.029),(.387,.243,.101),.55,0,61,.00031),
          ('Chit',(.354,.285,.172),(.715,.622,.399),.42,0,49,.00036),
          ('News',(.23,.228,.19),(.54,.52,.432),.54,0,43,.00032),
          ('Ticket',(.218,.404,.389),(.544,.648,.516),.451,0,63,.00029)]:
        stone(n,c,t,rough,metal,scale,depth)
    for n,c,rough,metal in [
          ('OldGold',(.389,.221,.044),.26,.71),('Band',(.604,.14,.037),.32,.16),
          ('Dot',(.5,.345,.174),.38,0),('Ink',(.026,.043,.054),.56,0),
          ('BottleRed',(.46,.044,.026),.31,.322),('MilkBlue',(.029,.151,.353),.327,.45),
          ('Stamp',(.287,.041,.025),.453,.092),('CapCream',(.59,.489,.302),.41,.45),
          ('Nickel',(.397,.417,.399),.229,.793)]:
        Paint(n,c,rough,metal)

def sheltered(x,y,pad=.02,metal=False):
    if not X0+.15<x<X1-.1 or not Y0+.18<y<Y1-.1:return False
    if ((x-PX)/(RX+.23+pad))**2+((y-PY)/(RY+.18+pad))**2 < 1.05:return False
    if abs(x-DX)<.247+pad and abs(y-DY)<.317+pad:return False
    if y>NORTH and abs(x-CX)<.093+pad:return False
    if not metal:
        for xx,yy,zz in base.POSTS:
            if max(abs(x-xx),abs(y-yy))<.151+pad:return False
        for xx,yy,zz in base.GUTTER_LEAKS+base.WEEPS+(base.PAIL_WATER,):
            if hypot(x-xx,y-yy)<(.183 if xx==base.PAIL_WATER[0] else .06)+pad:return False
    return True

def pick(r,i,pad=.014):
    # Concentrations at the foot of the counter, either side of the grating,
    # the tyre track, the barrow's tail and in the lee of the posts.
    for j in range(90):
        cluster=r.randrange(24)
        if cluster<4:
            x,y=r.uniform(-1.69,1.77),r.gauss(-.559,.328)
        elif cluster<7:
            x,y=r.gauss(1.74,.37),r.gauss(.45,.55)
        elif cluster<11:
            x,y=r.uniform(-2.42,2.72),r.uniform(-2.513,.83)
        elif cluster==11:
            x,y=r.gauss(.47,.39),r.gauss(-1.41,.22)
        elif cluster<14:
            x,y=r.gauss(2.05,.32),r.gauss(-2.03,.54)
        elif cluster<16:
            x,y=r.gauss(-.54,.35),r.gauss(-2.31,.57)
        elif cluster<18:
            xx,yy,z=r.choice(base.POSTS[7:12])
            x,y=r.gauss(xx,.24),r.gauss(yy,.242)
        elif cluster<20:
            x,y=r.uniform(-3.92,2.89),r.uniform(2.,16.7)
        else:
            x,y=r.uniform(-4.92,2.8),r.uniform(-4.52,4.78)
        if sheltered(x,y,pad):return x,y,r.random()*tau
    return -.701,-1.607,r.random()*tau

def basis(x,y,a,z=0.):
    ca,sa=cos(a),sin(a)
    return lambda u,v,h:(x+u*ca-v*sa,y+u*sa+v*ca,z+h)

def aggregate():
    r=Random(GRIT_SEED)
    v=Batch('Fines')
    clouds=[(1.44,-.73),(1.234,.07),(1.78,.43),(2.01,-1.51),(-.429,-1.764),(-1.11,-.617),
            (1.83,-2.07),(.423,-1.312),(-1.76,.02),(-.052,-1.899),(-.63,-.754),(1.669,-.49)]
    clouds+=[pick(r,i)[:2] for i in range(47)]
    for i in range(N_CHIPS):
        if i%5<3:
            xx,yy=r.choice(clouds)
            x,y=r.gauss(xx,.152),r.gauss(yy,.096)
            if not sheltered(x,y,.0,True):x,y,a=pick(r,i,.0)
        else:x,y,a=pick(r,i,.0)
        x,y,_=swept(x,y,0.,i)
        a=r.random()*tau; w=r.triangular(.0023,.011,.00368)
        n=r.choice([4,5,5,6])
        h=r.uniform(.00051,.00293)
        p=basis(x,y,a); k=r.uniform(.42,1.04)
        edge=[p(cos(tau*j/n)*w*r.uniform(.67,1.21),sin(tau*j/n)*w*k*r.uniform(.7,1.28),-.0009) for j in range(n)]
        b=v.add(edge)
        q=v.add([p(w*.202,k*w*.15,h),p(-.37*w,-.106*w,h*r.uniform(.62,1.2))])
        m=r.choice(['Shale','Quartz','Shale','Ochre','Shale','Quartz','Pitch','Mortar'])
        for j in range(n):
            v.face([b[j-1],b[j],q[int(n*.275<j<=n*.785)]],m)
        # Cap the two facets along the high ridge.
        j=int(n*.275);k=int(n*.785)
        v.face((b[j],q[1],q[0]),m);v.face((b[k],q[0],q[1]),m)
    v.emit()

def splinters(r):
    v=Batch('BoxSplinters')
    for i in range(N_PINE):
        x,y,a=pick(r,i)
        if i<4:x,y,a=[(1.68,.248,.487),(1.724,.285,.513),(-.467,-2.487,.71),(.467,-1.584,2.34)][i]
        if i>4:x,y,a=swept(x,y,a,i,37301,.038)
        p=basis(x,y,a)
        L=r.uniform(.021,.099);w=r.uniform(.0017,.0081);h=r.uniform(.0017,.0064)
        outline=[(-.47,-.645),(-.34,-1.),(.42,-.37),(.561,.09),(.218,.07),(.39,.43),(-.422,.876),
                 (-.26,.48),(-.56,.38)]
        ring=[p(t*L,j*w,-.001) for t,j in outline]
        cap=[p(t*L,j*w*.88,h*(.737-.467*t+.125*j)) for t,j in outline]
        low=v.add(ring);top=v.add(cap)
        m=r.choice(('Bark','Pine','Deal','Pine'))
        v.join(low,top,'Bark' if m=='Pine' else 'Pine');v.face(top,m)
        v.plate([p(-.311*L,.26*w,h*.957),p(.27*L,.028*w,h*.65),p(-.26*L,.078*w,h*.949)],'Bark')
    v.emit()

def scales(r):
    v=Batch('LooseSilver')
    for i in range(N_SCALES):
        if i%3:
            x,y,a=pick(r,i,.005)
        else:
            x,y,a=r.uniform(-1.336,.907),r.uniform(-1.029,-.49),r.random()*tau
            if not sheltered(x,y,.004):x,y,a=pick(r,i)
        p=basis(*swept(x,y,a,i,3721))
        w=r.uniform(.00228,.00789); h=w*r.uniform(.86,1.57); neck=r.uniform(.00062,.0026)
        ring=v.add([p(w*sin(tau*j/8)*(1.-.24*cos(tau*j/8)),-h*cos(tau*j/8),
                      .00039+neck*(.5+.5*sin(tau*j/8))**2) for j in range(8)])
        tip=v.add([p(0.,-.15*h,neck*.238)])[0]
        m='Scale' if i%3==0 else 'Herring'
        for j in range(8):v.face((ring[j-1],ring[j],tip),m if j!=5 else 'Pearl')
    v.emit()

def valves(r):
    v=Batch('SmashedShell')
    for i in range(N_SHELL):
        x,y,a=pick(r,i)
        if i<5:x,y,a=[(1.791,.157,2.1),(-1.579,-.397,.49),(-.425,-1.961,2.62),(1.81,-2.19,2.5),(1.254,-.203,-.43)][i]
        p=basis(x,y,a)
        L=r.uniform(.011,.044);w=L*r.uniform(.31,.611);h=L*r.uniform(.123,.341)
        m=r.choice(['Cockle','Mussel','Mussel','Claw','Pearl'])
        n=r.randint(5,9);last=None
        broken=r.uniform(.49,.85)
        for j in range(n):
            k=2*j/(n-1)-1
            l=L*(.56-.24*k*k+r.uniform(-.064,.09))
            u=-L*r.uniform(.118,.326)
            z=h*(.355+.63*k*k);off=.001 if j%2 else 0
            row=v.add([p(u,w*k*broken,.55*z),p(.1*L,w*k,.29*z-off),p(l,w*k*.9,z-off),
                       p(l,w*k*.9,z-.0016-off),p(.1*L,w*k,.26*z-.0013-off),p(u,w*k*broken,.55*z-.0015)])
            if last:
                for t in range(6):
                    v.face((last[t-1],last[t],row[t],row[t-1]),m if t in (1,2) else ('Mussel' if m=='Pearl' else 'Cockle'))
            else:v.face(row[::-1],m)
            last=row
        v.face(last,m)
    v.emit()

def butts(r):
    v=Batch('Filters')
    for i in range(N_BUTTS):
        x,y,a=pick(r,i)
        if i<5:x,y,a=[(1.897,-.39,2.5),(-.468,-2.143,.19),(-.99,-1.236,.94),(1.754,-1.944,1.3),(1.532,.32,-.19)][i]
        if i>=5:x,y,a=swept(x,y,a,i,9932,.034)
        p=basis(x,y,a,.0034)
        k=r.uniform(.81,1.17)
        length=r.uniform(.013,.035)
        last=None
        for u,m,w in [(0.,'Dot',.0038),(.0078,'Cork',.0037),(.009,'OldGold',.0038),(.0116,'Cork',.00379),
                      (length,'Chit',.00356),(length+.0023,'Ash',.00346),(length+.0049,'Mortar',.00282)]:
            n=10
            row=v.add([p(u+(.0 if u<length else r.uniform(-.001,.001)),w*cos(tau*t/n),w*k*sin(tau*t/n)+.00061*sin(u*233)) for t in range(n)])
            if last:v.join(last,row,m)
            else:v.face(row[::-1],m)
            last=row
        v.face(row,'Ash')
    v.emit()

def crowns(r):
    v=Batch('BottleTops')
    for i in range(N_CAPS):
        x,y,a=pick(r,i)
        if i<5:x,y,a=[(1.912,.299,2.5),(1.629,-2.17,.73),(-.536,-1.889,.51),(.727,-.611,-1.7),(-1.514,-.573,2.)][i]
        p=basis(x,y,a)
        last=None;flip=i%3==1
        primary=r.choice(['BottleRed','MilkBlue','CapCream','OldGold'])
        if i==0:primary='BottleRed'
        for w,h,rib,m in [(.0142,.0002,.00126,'Nickel'),(.0141,.0019,.00116,'Nickel'),(.0133,.0048,.00061,primary),
                           (.0122,.0059,.0001,primary),(.0119,.00632,.0,primary),(.0101,.0066,.0,'OldGold'),(.0096,.00664,0,'CapCream')]:
            n=42;ring=[]
            for j in range(n):
                t=tau*j/n
                f=w+rib*(-1)**j
                if i%4==3:f*=1.-.164*max(0,sin(t*2+2))
                z=.00671-h if flip else h
                ring.append(p(f*cos(t),f*sin(t),z+.00034*cos(t)))
            row=v.add(ring)
            if last:v.join(last,row,m)
            last=row
        v.face(row,'Cork' if flip else primary)
        if not flip:
            v.plate([p((.0063 if j%2==0 else .003)*cos(tau*j/10),(.0063 if j%2==0 else .003)*sin(tau*j/10),.006982) for j in range(10)],'CapCream')
    v.emit()

def strand(v,pts,d,m,n=5):
    last=None
    for i,(x,y,z) in enumerate(pts):
        u=pts[max(0,i-1)];w=pts[min(i+1,len(pts)-1)]
        a=atan2(w[1]-u[1],w[0]-u[0])+pi*.5
        row=v.add([(x+d*cos(a)*cos(tau*j/n),y+d*sin(a)*cos(tau*j/n),z+d*sin(tau*j/n)) for j in range(n)])
        if last:v.join(last,row,m)
        else:v.face(row[::-1],m)
        last=row
    v.face(row,m)

def string(r):
    v=Batch('PackingCord')
    for i in range(N_STRING):
        x,y,a=pick(r,i,.092)
        if i<4:x,y,a=[(1.782,.257,.22),(.454,-1.296,1.483),(-.411,-1.82,1.083),(1.87,-1.843,-.446)][i]
        p=basis(x,y,a)
        L=r.uniform(.077,.278)
        d=r.uniform(.0011,.0025)
        m=r.choice(['Jute','Twine','Hemp'])
        b=r.uniform(.022,.087);wave=r.uniform(4.32,9.428)
        pts=[]
        n=44
        for j in range(n):
            t=j/(n-1)
            u=L*(t-.5)+.043*sin(9*t+i)
            w=b*sin(wave*t)+.017*cos(12*t)
            h=d*(.98+.42*sin(17*t+1)+1.41*max(0,cos(t*20+1))**8)
            pts.append(p(u,w,h))
        strand(v,pts,d,m,6)
        for t in [0,n-1]:
            xx,yy,z=pts[t]
            for k in range(3):
                a=r.random()*tau
                strand(v,[(xx,yy,z),(xx+.006*cos(a),yy+.006*sin(a),.00077),
                          (xx+.012*cos(a+.26),yy+.013*sin(a+.25),.00054)],d*.36,m,3)
    v.emit()

# Rag paper. Build a single small press sheet for all the partial receipts,
# landing slips, and the torn off corners of a fish sales newspaper.
PRESS={
'0':'7888887','1':'2622227','2':'781248F','3':'E16111E','4':'993F222','5':'F88E11E','6':'788E997',
'7':'F112244','8':'6996996','9':'699711E','A':'699F999','B':'E99E99E','C':'7888887','D':'E99999E',
'E':'F88E88F','F':'F88E888','G':'788B997','H':'999F999','I':'7222227','J':'3111196','K':'99ACA99',
'L':'888888F','M':'9FF9999','N':'9DDBB99','O':'6999996','P':'E99E888','Q':'69999B7','R':'E99EA99',
'S':'788611E','T':'F222222','U':'9999996','V':'9999966','W':'9999FF9','X':'9966699','Y':'9962222',
'Z':'F11248F', '.':'0000022','-':'000F000','/':'0112248',' ':'0000000'}
PRESS.update({'0':'6999996','2':'691248F','3':'E11611E','4':'226AF22'})


# Printed papers ---------------------------------------------------
def press_sheet():
    r=Random(PRINT_SEED)
    W,H=1024,1024
    page=np.zeros((H,W,4),dtype=np.float32);page[:,:,3]=1.
    black=(.026,.029,.024);red=(.338,.043,.023);blue=(.029,.067,.109)
    paper=[(.641,.511,.335),(.577,.456,.231),(.481,.546,.446),(.573,.402,.226),
           (.537,.481,.381),(.487,.464,.403),(.331,.203,.116),(.508,.466,.318)]
    for k in range(8):
        block=page[256*(k//2):256*(k//2+1),512*(k%2):512*(k%2+1),:3]
        block[:]=paper[k]
        def rect(x,y,w,h,c):
            block[y:y+h,x:x+w]=c
        def text(x,y,s,t,c=black):
            for i,ch in enumerate(t):
                for j,row in enumerate(PRESS[ch]):
                    for b in range(4):
                        if int(row,16)&(8>>b):rect(x+(i*5+b)*s,y+j*s,s,s,c)
        if k<4:
            ink=[blue,red,blue,black][k]
            for y in (15,21,232,238):rect(53,y,437,3,ink)
            for x in (52,487):rect(x,15,3,225,ink)
            for i in range(14):rect(44,5+i*18,3,10,black)
            text(69,33,4,['MORNING SALE','LANDING NOTE','HARBOUR  FISH','MARKET LOT'][k],ink)
            text(358,33,3,'NO. '+str(3184+130*k),red)
            rect(53,72,437,3,ink)
            text(71,102,6,'LOT',ink)
            text(207,83,14,['47','32','68','16'][k],black)
            text(377,102,4,'LB.',ink)
            for x in (176,367):rect(x,76,3,117,ink)
            for x in range(386,477,10):rect(x,166,6,2,ink)
            rect(53,194,437,3,ink)
            text(69,205,3,'BOX',ink);text(191,205,3,'11 NOV 76',red);text(409,205,3,'NET',ink)
            # Brass reinforcement, ink-stained punched hole
            yy,xx=np.mgrid[:256,:512]
            radius=np.hypot(yy-126,xx-25)
            block[radius<19.]=(.373,.249,.101)
            block[radius<12.5]=(.055,.044,.036)
        else:
            for i in range(4):
                x=i*126+7
                rect(x-4,4,1,244,black)
                for j in range(29):
                    d=x
                    while d<x+107:
                        w=r.randint(7,25)
                        for q in range(d,min(x+117,d+w),3):rect(q,7+j*8,r.randint(1,3),r.randint(3,6),black)
                        d+=w+r.randint(3,7)
            rect(98,47,317,69,paper[k])
            rect(98,49,317,3,black);rect(98,110,317,3,black)
            text(105,61,5,['COASTAL NEWS','SAILINGS','AUCTION','TIDE TIMES'][k-4],black if k!=6 else red)
            if k==6:
                for i in range(64):rect(i*8,138,5,14,red)
    im=bpy.data.images.new(PFX+'PressSheet',width=W,height=H,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(page.ravel());im.update();im.pack()
    s=Paint('SoakedNews',(.355,.311,.276),.47)
    n=s.node('TexImage');n.image=im
    s.connect(n.inputs[0],s.node('TexCoord').outputs['UV'])
    a=s.noise(36,4);b=s.noise(438,2)
    fade=s.map(s.add(a,s.mul(b,.43)),.536,.972)
    ink=s.mix(.68,n.outputs[0],s.lin(fade,.823,.104),'MULTIPLY')
    ink=s.mix(.197,ink,s.mix(b,(.32,.18,.094),(.069,.065,.05)))
    s.set('Base Color',ink);s.set('Roughness',s.lin(a,.29,.268));s.set('Coat Weight',.59)
    s.set('Coat Roughness',s.lin(fade,.231,.049));s.set('Normal',s.relief(s.add(a,s.mul(b,.39)),.00063))

def flick(ob,x,y,z,a,length,phase,amount=1.):
    """Wind lifts the free edge, about the corner stuck in the slots."""
    ob.location=(x,y,z+base.FLOOR_Z)
    for f in range(0,125,2):
        gust=sum(exp(-((f-k-phase)/7.8)**2) for k in base.GUSTS)
        trem=.5+.29*sin(f*.72+phase)+.21*sin(f*.31+phase*1.74)
        lift=.16+.24*trem+gust*(.24+.26*trem)
        ob.rotation_euler=(.018*sin(f*.61+phase),-.015*amount*lift/length,
                           a+amount*(.036*sin(.25*f+phase)+.092*gust*cos(f*.184)))
        ob.keyframe_insert('rotation_euler',frame=f)
    ob.animation_data.action.name=ob.name+'_Gust'

def paper():
    r=Random(PRINT_SEED+1);press_sheet()
    v=Batch('Wrapping')
    # Keys give the location of the *pinned* end on animated slivers.
    pinned=[(LEFT+.067,DY+.172,2.84,.113,.048),(RIGHT-.057,DY-.156,2.49,.089,.038),
            (CR-.037,-.098,2.86,.073,.028),(CL+.079,.893,2.68,.083,.039)]
    hero=[(1.862,.622,-.274,.124,.068),(-1.23,-.85,.393,.126,.064),(-.514,-1.807,-.379,.124,.062),
          (1.711,-1.745,.449,.115,.061),(1.244,.263,-.794,.087,.044)]
    strips=[(-.194,-1.553,.418,.107,.046),(2.135,-.857,-.676,.152,.066),(-1.858,-.592,-.636,.174,.089),
            (1.765,-2.51,-.31,.102,.047),(1.303,-.056,.783,.057,.034),(.297,-.668,.767,.095,.037)]
    for i in range(N_LABEL+N_PAPER):
        label=i<N_LABEL
        pin=N_LABEL<=i<N_LABEL+len(pinned)
        if i<len(hero):
            x,y,a,L,w=hero[i]
        elif pin:
            x,y,a,L,w=pinned[i-N_LABEL]
        elif N_LABEL+len(pinned)<=i<N_LABEL+len(pinned)+len(strips):
            x,y,a,L,w=strips[i-N_LABEL-len(pinned)]
        else:
            x,y,a=pick(r,i,.085)
            L=r.uniform(.063,.12) if label else r.uniform(.022,.085)
            w=L*r.uniform(.31,.59)
        if i==6: x,y,a,L,w=-1.49,-1.582,-1.234,.084,.043
        if i==9: a+=1.15
        if i==10: x,y,a=.418,.821,2.47
        mesh=Batch('Pinned_%02d'%i) if pin else v
        p=basis(0,0,0) if pin else basis(x,y,a)
        k=i%4 if label else r.randint(4,7)
        span=r.uniform(.86,.984) if label else r.uniform(.34,.93)
        us=r.uniform(.005,.995-span);vs=r.uniform(.004,.995-span)
        phase=r.random()*tau;amplitude=r.uniform(.0018,.0051)
        prev=None
        nu,nv=(16,8) if label or pin or L>.08 else (9,5)
        for j in range(nu+1):
            f=j/nu;row=[];tear=r.uniform(-.077,.025)
            for l in range(nv+1):
                g=l/nv;u=f;h=g
                if l in (0,nv):h+=tear*(.39 if label else 1.11)
                if j in (0,nu):
                    u+=r.uniform(-.039,.018) if label else r.uniform(-.061,.046)
                    if g>.589 and j==nu:u-=max(0,g-.52)*(.249 if label else .51)
                z=.00047+amplitude*(.26+.24*cos(10*f-6*h+phase)+.163*sin(12*h+f*7)+.213*sin(26*u+3*g))
                z+=amplitude*.43*abs(sin(13*f+phase*.39-3*g))
                z+=amplitude*(max(0,u-.79)*4)**1.9*(.29+1.35*g) if not pin else .003*f
                z=max(.00019,z)
                if pin:z*=max(0,f)*.76
                uu,vv=(u if pin else u-.5)*L,(h-.5)*w
                row.extend(mesh.add([p(uu,vv,z)]))
                mesh.uv.append(((k%2+us+span*u)*.5,(k//2+vs+span*(1-h))*.25))
            if prev:mesh.join(row,prev,'SoakedNews',False)
            prev=row
        if pin:
            ob=mesh.emit()
            mod=ob.modifiers.new(PFX+'PaperStock','SOLIDIFY');mod.thickness=.00046
            flick(ob,x,y,.001 if i-N_LABEL<2 else .00145,a,L,r.uniform(-3,4),.91)
    ob=v.emit()
    mod=ob.modifiers.new(PFX+'NewsStock','SOLIDIFY');mod.thickness=.00051

def weed():
    r=Random(WATER_SEED+52)
    v=Batch('SieveWrack')
    places=[(LEFT+.053,DY+.052),(LEFT+.074,DY-.217),(DX+.141,DY+.204),
            (RIGHT-.057,DY-.19),(CX-.067,-.347),(CX+.018,.067),(CX+.05,1.412),
            (CX+.048,3.611),(CX-.051,4.114),(CX-.049,6.89),(CX-.012,10.025),
            (CX+.071,11.93),(CX-.01,12.11),(CX-.03,13.49),(CX+.01,15.482),
            (1.79,-.538),(-.688,-1.052),(-1.59,-.555),(1.972,-1.841),(1.946,.174)]
    for i,(x,y) in enumerate(places):
        z=.00044 if i<4 else .0015 if i<N_WEED else -.0003
        a=r.uniform(-.93,.86)+pi
        if i==1:a=2.84
        m=r.choice(('Dulse','Kelp','Wrack','Wrack'))
        for j in range(r.randint(3,6)):
            pin=i in (0,2,4,5,6) and j==0
            mesh=Batch('LooseKelp_%02d'%i) if pin else v
            L=r.uniform(.054,.177)
            w=r.uniform(.002,.0082)
            angle=a+r.uniform(-1.05,1.45)
            amp=r.uniform(.006,.025)
            phase=r.uniform(0,tau)
            p=basis(0.,0.,0.) if pin else basis(x+r.uniform(-.018,.018),y+r.uniform(-.014,.014),angle,z)
            last=None
            for k in range(17):
                t=k/16
                u=L*t;off=amp*sin(7*t+phase)*t
                q=w*max(.06,sin(t*pi)**.33)*(.88+.21*sin(33*t))
                height=.00067+(.004+.0029*sin(23*t+phase))*sin(pi*t)**1.54+.00151*t
                if pin:height*=.61
                row=mesh.add([p(u,off-q,height+.0014*cos(19*t)),p(u,off,height+.00117),
                              p(u,off+q,height+.0014*sin(19*t))])
                if last:mesh.join(row,last,m,False)
                last=row
            if pin:
                ob=mesh.emit()
                mod=ob.modifiers.new(PFX+'Blade','SOLIDIFY');mod.thickness=.00059
                flick(ob,x,y,z,angle,L,r.uniform(-4,5),.94)
            elif i<7 or i>=N_WEED:
                for u in (.12,.46):
                    xx,yy,zz=p(u*L,amp*sin(7*u+phase)*u,.0045)
                    v.disc(xx,yy,zz+.0036,.00374,.00682,7,m,.0018)
    ob=v.emit()
    mod=ob.modifiers.new(PFX+'Weed','SOLIDIFY');mod.thickness=.00051


# A thin intermittent front, fragments of aerated water and the odd bubble.
# Distances are keyframed along each actual ribbon. The base UV deformation
# above moves continuously between these more widely spaced fronts.

# Animated foam and fixed droplets ---------------------------------
def surface_mats():
    for name,colr,rough,metal in [
            ('Air',(.26,.277,.223),.107,.122),
            ('Froth',(.618,.613,.546),.19,.11),
            ('Skin',(.052,.061,.058),.084,.15),
            ('Bead',(.087,.098,.102),.142,.15)]:
        s=Paint(name,colr,rough,metal)
        s.set('Coat Weight',.96);s.set('Coat Roughness',.05)
        s.set('Coat IOR',1.365)
        s.set('IOR',1.381)

def lens(v,x,y,z,rad,h,m,n=6):
    ring=v.add([(x+rad*cos(tau*k/n),y+rad*sin(tau*k/n),z-.00019) for k in range(n)])
    dome=v.add([(x+rad*.767*cos(tau*k/n),y+rad*.767*sin(tau*k/n),z+h*.717) for k in range(n)])
    centre=v.add([(x+rad*.11,y-rad*.07,z+h)])[0]
    v.join(ring,dome,m)
    for j in range(n):v.face((dome[j-1],dome[j],centre),m)

def front_mesh(r,i):
    v=Batch('Spill_%02d'%i)
    w=r.uniform(.012,.037)
    last=None
    sign=r.choice((-1.,1.))
    for j in range(13):
        a=(j-6)/6
        x=-.0089*a*a+.0014*sin(6*a+sign)
        y=a*w
        h=max(.0001,(1.-a*a)*.00185*(.868+.24*cos(a*10)))
        row=v.add([(x+u,y,z) for u,z in [(-.012,-.00064),(-.005,.18*h),(-.001,h),(.0013,.82*h),(.005,-.00144)]])
        if last:v.join(last,row,'Skin',False)
        last=row
    for j in range(r.randint(3,8)):
        a=r.uniform(-.85,.85)
        x=-.009*a*a-r.uniform(.0038,.037)
        y=a*w
        q=r.uniform(.00257,.00683)
        lens(v,x,y,-.00021,q,q*.89,r.choice(('Air','Bead','Froth','Air')))
    return v.emit()

def advect(paths):
    r=Random(FLOW_SEED)
    surface_mats()
    serial=0
    # The ten long runs beyond the stall use the travelling material alone.
    for run,packets in zip(paths[:16]+paths[N_RUNS:],N_FRONTS):
        for j in range(packets):
            serial+=1
            ob=front_mesh(r,serial)
            step=r.uniform(.0074,.0113)
            start=r.uniform(.04,.13)
            final=r.uniform(.926,.991)
            s0=run[0][6]+(run[-1][6]-run[0][6])*start
            span=(final-start)*(run[-1][6]-run[0][6])
            onset=-span/step*(j+r.uniform(.078,.89))/packets
            angle=None;side=r.uniform(-.509,.509)
            for ix,(x,y,nx,ny,w,z,d) in enumerate(run):
                if d<=s0 or d>s0+span:continue
                t=(d-s0)/span
                frame=onset+(d-s0)/step
                off=(side+.126*sin(t*18+serial))*w
                ob.location=(x+nx*off,y+ny*off,z+base.FLOOR_Z+.00008)
                a=atan2(-nx,ny)
                if angle is not None:
                    while a-angle>pi:a-=tau
                    while a-angle<-pi:a+=tau
                angle=a
                ob.rotation_euler.z=a
                fade=max(.001,min(1.,t*13,(1.-t)*11))
                k=fade*(1.135+.212*sin(19*t+ix*.1))
                ob.scale=(k,k*min(1.68,w/.031),k)
                if (ix and run[ix-1][6]<=s0) or ix+1==len(run) or run[ix+1][6]>s0+span:
                    ob.scale=(.001,.001,.001)
                ob.keyframe_insert("scale",frame=frame)
                ob.keyframe_insert("location",frame=frame)
                ob.keyframe_insert("rotation_euler",index=2,frame=frame)
            ac=ob.animation_data.action
            ac.name=ob.name+'_Travel'
            for fc in ac.fcurves:
                for k in fc.keyframe_points:k.interpolation='LINEAR'
                fc.modifiers.new('CYCLES')

# Short scale clusters. The drop kit is also used for the existing individual
# beads around the big sheet. Local mesh coordinates give exact dome profiles,
# the point attribute sets each radius and the height of the meniscus.
class Beads:
    def __init__(self,name):
        self.name=name
        self.parts={}
    def drop(self,x,y,z,rad,h,m):
        self.parts.setdefault(m,[]).append(((x,y,z),(rad*125,rad*125,h*125)))
    def emit(self):
        for m,data in self.parts.items():
            src=Batch(self.name+'Dome'+m)
            lens(src,0,0,0,.008,.008,m,9)
            obj=src.emit()
            for p in obj.data.polygons:p.use_smooth=True
            obj.hide_render=True
            obj.hide_set(True)
            name=PFX+self.name+m
            me=bpy.data.meshes.new(name)
            me.from_pydata([v for v,sz in data],[],[])
            attr=me.attributes.new(PFX+'Radius','FLOAT_VECTOR','POINT')
            attr.data.foreach_set('vector',np.array([sz for v,sz in data],dtype=np.float32).ravel())
            ob=bpy.data.objects.new(name,me);col.objects.link(ob)
            ob.location.z=base.FLOOR_Z
            ng=bpy.data.node_groups.new(name,'GeometryNodeTree')
            for io in ('INPUT','OUTPUT'):
                ng.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
            g=ng.nodes.new('NodeGroupInput');e=ng.nodes.new('NodeGroupOutput')
            info=ng.nodes.new('GeometryNodeObjectInfo')
            info.inputs['Object'].default_value=obj
            info.inputs['As Instance'].default_value=True
            scale=ng.nodes.new('GeometryNodeInputNamedAttribute')
            scale.data_type='FLOAT_VECTOR';scale.inputs['Name'].default_value=attr.name
            inst=ng.nodes.new('GeometryNodeInstanceOnPoints')
            g.location=(-450,220);info.location=(-450,70);scale.location=(-450,-300)
            inst.location=(10,230);e.location=(300,230)
            ng.links.new(g.outputs[0],inst.inputs['Points'])
            ng.links.new(info.outputs['Geometry'],inst.inputs['Instance'])
            ng.links.new(scale.outputs['Attribute'],inst.inputs['Scale'])
            ng.links.new(inst.outputs[0],e.inputs[0])
            ob.modifiers.new(name,'NODES').node_group=ng

# Centre, radii, bearing, start and end angles of the last wash.
WASH=((-2.017,.121,.197,.158,-.17,-2.94,-.39),
      (-1.921,-.063,.208,.12,-.51,-2.82,-.29),
      (-1.572,-.182,.22,.104,-.37,-1.94,.11),
      (-1.238,-.562,.188,.102,-.86,-2.42,-.85),
      (1.469,.05,.201,.188,.56,-.67,1.62),
      (1.959,1.464,.214,.092,-.52,-3.2,-.81),
      (.296,-1.055,.237,.144,.38,-1.88,-.23),
      (1.578,-1.182,.195,.133,-.91,-.84,.67))

def rimpoint(wash,t):
    x,y,a,b,bearing,lo,hi=wash
    q=1.+.063*sin(7*t+x)+.022*sin(21*t)-.018*cos(33*t+y)
    return basis(x,y,bearing)(a*cos(t)*q,b*sin(t)*q,0.)[:2]

def suds(v):
    r=Random(GRIT_SEED+900)
    for i,wash in enumerate(WASH):
        for j in range(17 if i<4 else 10):
            t=r.uniform(*wash[-2:])
            x,y=rimpoint(wash,t)
            for k in range(r.randint(3,11)):
                dx,dy=rimpoint(wash,t+r.gauss(0,.083))
                q=r.triangular(.00094,.0069,.0023) if k else r.uniform(.004,.0097)
                X,Y=dx+r.gauss(0,.0047),dy+r.gauss(0,.0047)
                if not sheltered(X,Y,.004):continue
                m=r.choice(('Skin','Air','Froth','Air','Bead','Bead')) if k else 'Skin'
                v.drop(X,Y,-.00048,q,q*r.uniform(.43,.94),m)
                if not k:
                    v.drop(X-.58*q,Y-.23*q,.46*q,q*.32,q*.216,'Air')

def shell_heap():
    """Ribbed shell fans chipped by the edge of a box, flushed into groups."""
    stone('RoseLime',(.317,.105,.049),(.823,.469,.263),.295,0,143,.0003)
    stone('ChalkLip',(.558,.398,.306),(.862,.81,.69),.226,.04,118,.00016)
    stone('OchreLip',(.16,.076,.033),(.676,.434,.266),.34,0,142,.00032)
    r=Random(GRIT_SEED+342)
    v=Batch('FanShells')
    # Hinge position, direction of growth, length, width of unbroken sector.
    hinges=[(-1.885,-.179,-2.58,.097,1.72),(-1.946,-.157,1.91,.072,.84),
        (-1.55,-.213,-.81,.071,1.27),(-1.264,-.62,-2.93,.084,.78),
        (1.945,1.153,.27,.088,1.61),(1.907,1.12,-2.77,.051,.81),
        (.624,-1.472,-.86,.099,1.18),(-.372,-1.684,2.58,.088,1.83),
        (1.962,-2.325,-2.13,.074,1.07)]
    bits=Batch('TrampledLime')
    for i,(x,y,a,L,w) in enumerate(hinges):
        p=basis(x,y,a)
        tint=r.choice(('OchreLip','RoseLime','Cockle'))
        n=round(w*7)*2
        broken=r.uniform(.11,.85)
        flip=i in (1,2,3,7)
        outer=[]
        for j in range(n+1):
            u=j/n
            ang=(u-.5)*w
            edge=1.+.021*(j%2)-.24*ang**2+r.uniform(-.02,.019)
            if abs(u-broken)<.09:edge-=r.uniform(.04,.24)
            outer.append((ang,edge))
        prev=None
        borders=[[],[]]
        for k,t in enumerate((.046,.201,.419,.593,.73,.753,.878,.98,1.)):
            row=[]
            for j,(ang,edge) in enumerate(outer):
                radius=L*edge*t
                along=.048+.123*sin(t*pi)**.8
                arch=along*(1.-.73*((2*j/n)-1.)**2)
                h=(.174-arch if flip else arch-.037*t**5)
                h+=.019*(j%2)*t**.37+.006*(k%2)
                row.append(p(radius*cos(ang),radius*sin(ang),L*h))
            ids=v.add(row)
            for edge,k0 in zip(borders,(0,-1)):
                u,b,height=row[k0]
                edge.append((ids[k0],v.add([(u,b,height-.0018)])[0]))
            if prev:
                for j in range(n):
                    m=tint if not flip else 'Pearl'
                    if k in (4,8) or (j//2+i)%5==0:m='ChalkLip'
                    elif k==2 or j%2 and not flip:m='Cockle' if k>3 else 'OchreLip'
                    v.face((prev[j],ids[j],ids[j+1],prev[j+1]),m)
            else:
                low=v.add([(u,b,-.00061) for u,b,h in row]);v.join(ids,low,'OchreLip',False)
            prev=ids
        for idx,edge in enumerate(borders):
            for (u,b),(U,B) in pairs(edge):
                v.face((u,b,B,U) if not idx else (u,U,B,b),'ChalkLip')
        low=v.add([(u,b,h-.00174) for u,b,h in row])
        v.join(low,prev,'ChalkLip',False)
        # Splinters from the missing lip. The dull underside touches the slab.
        for j in range(r.randint(8,16)):
            dx=r.gauss(.057,.069);dy=r.gauss(0,.04)
            X,Y,_=p(dx,dy,0)
            if not sheltered(X,Y,.017):continue
            b=basis(X,Y,r.random()*tau)
            w0=r.triangular(.0023,.015,.0041)
            pts=[(-.78,-.26),(.31,-.56),(.95,.21),(-.32,.59)]
            low=bits.add([b(w0*u,w0*v0,-.0008) for u,v0 in pts])
            top=bits.add([b(w0*u,w0*v0,w0*(.261+.126*u+.18*v0)) for u,v0 in pts])
            bits.join(low,top,r.choice(('OchreLip','Mussel','ChalkLip','Claw')))
            bits.face(top,r.choice((tint,'ChalkLip','Pearl','Cockle')))
    v.emit();bits.emit()

def pincer_fragments():
    # Brown crab pincers with the black enamel still on the tips. Sections
    # have a flattened underside and an irregular tooth on the inner edge.
    r=Random(GRIT_SEED+344)
    stone('Boiled',(.223,.031,.007),(.749,.194,.038),.32,0,94,.00048)
    stone('Nipper',(.015,.012,.014),(.136,.047,.018),.17,.07,87,.00032)
    v=Batch('Pincers')
    for i,(x,y,a,L) in enumerate([(-1.73,-.265,2.87,.109),(-1.519,-.551,-1.11,.081),
                    (1.941,1.288,-2.61,.105),(-.551,-1.479,.217,.117),
                    (1.537,-1.992,-.918,.086),(.674,-.622,2.47,.092)]):
        point=basis(x,y,a)
        for side in [0,1,-1]:
            prev=None
            if side==0:
                sections=[(-.018,.087,.069),(.044,.136,.103),(.21,.212,.136),(.318,.21,.14),(.48,.146,.105),(.51,.106,.098)]
            else:
                sections=[(.338,.09,.086),(.5,.083,.073),(.61,.061,.064),(.714,.053,.052),(.83,.052,.041),(.945,.022,.029),(.99,.012,.017),(1,.004,.006)]
            for j,(t,w,h) in enumerate(sections):
                arc=.09+.074*sin((t-.5)*pi*1.69)+.073*(t-.5)
                if side and t>.79:arc-=.59*(t-.79)
                row=[]
                for k in range(10):
                    phi=k*tau/10; z=h*(1.035+sin(phi))
                    u=cos(phi)*w*(1.0+r.uniform(-.055,.061))
                    row.append(point(t*L,L*(u+arc*side),min(.024,z*L)))
                ids=v.add(row)
                if prev:
                    for k in range(10):
                        m='Boiled' if k<3 or k>7 else 'RoseLime'
                        if j==1 and not side:m='Cockle'
                        if side and j>=3:m='Nipper'
                        if side and k==(5 if side==1 else 1) and j<5:m='OchreLip'
                        v.face((prev[k-1],prev[k],ids[k],ids[k-1]),m)
                else:v.face(ids[::-1],'OchreLip')
                prev=ids
            v.face(prev,'Nipper' if side else 'Claw')
    ob=v.emit()
    for p in ob.data.polygons:p.use_smooth=True


def sprats():
    """Bait shaken out of a tray. The split caudal fin folds onto the slab.
    Keep the fish flat on one wet flank, the lower eye hidden."""
    r=Random(GRIT_SEED+71)
    for name,c,d,metal,rough in (
        ('SpratBack',(.016,.033,.043),(.106,.172,.148),.43,.235),
        ('SpratStripe',(.096,.184,.213),(.416,.533,.485),.64,.21),
        ('SpratSide',(.257,.316,.363),(.681,.705,.678),.48,.25),
        ('SpratBelly',(.429,.373,.285),(.759,.716,.601),.22,.25),
        ('SpratRay',(.092,.072,.034),(.349,.321,.232),.36,.278),
        ('SpratGills',(.065,.026,.029),(.263,.085,.047),.19,.32)):
        stone(name,c,d,rough,metal,144,.000093)
    s=Paint('GlassEye',(.008,.012,.014),.07,.14)
    s.set('Coat Weight',.96);s.set('Coat Roughness',.032)
    v=Batch('DroppedBait')
    trim=Batch('FinRays')
    for i,(x,y,ang,L,bend) in enumerate(((-1.448,-.144,2.63,.163,.056),
                         (2.067,1.641,-2.01,.148,-.049),
                         (.454,-1.063,-.735,.157,-.071),
                         (.129,-1.674,-.432,.144,.084))):
        p=basis(x,y,ang)
        def point(t,d,h):
            return p(L*t,L*(bend*(sin(pi*t)-.46)+d),L*h)
        # Snout, operculum, flank, tail peduncle. Ellipse flattened on the left.
        sections=((0,.008,.006),(.023,.027,.017),(.065,.053,.033),(.13,.072,.043),
            (.192,.084,.05),(.207,.082,.049),(.224,.089,.053),(.35,.098,.056),
            (.46,.091,.055),(.586,.072,.043),(.71,.046,.031),(.81,.021,.016),(.87,.017,.009))
        last=None
        for j,(t,w,h) in enumerate(sections):
            ring=[]
            for k in range(20):
                q=tau*k/20
                sy=w*cos(q)
                tx=t
                if j in (4,5,6):tx=t-.027*cos(q*2)
                z=h*(.81+sin(q))
                ring.append(point(tx,sy,max(-.004,z)))
            row=v.add(ring)
            if last:
                for k in range(20):
                    m='SpratBack' if k<=3 else 'SpratStripe' if k==4 else 'SpratSide' if k<=7 else 'SpratBelly'
                    if j==5 and 3<k<10:m='SpratGills'
                    if j==6 and 3<k<9:m='Pearl'
                    v.face((last[k-1],last[k],row[k],row[k-1]),m)
            else:v.face(row[::-1],'SpratRay')
            last=row
        v.face(row,'SpratBack')
        eyeX,eyeY,eyeZ=point(.09,.019,.064)
        trim.disc(eyeX,eyeY,eyeZ+.00032,L*.031,.003,15,'SpratBack',.00049,'Dot')
        lens(trim,eyeX,eyeY,eyeZ+.00033,L*.018,.00093,'GlassEye',15)
        x0,y0,z0=point(.084,.024,.071)
        lens(trim,x0,y0,z0,.00068,.00035,'Pearl',6)
        strand(trim,[point(.001,-.005,.009),point(.031,-.028,.024),point(.065,-.046,.044)],.000732,'SpratGills')
        # Tails and fins show individual stiff rays and a ragged trailing edge.
        for t0,y0,z0,w,span,sweep,z1,n in ((.813,0,.016,.016,.098,.19,.003,18),
                   (.227,-.014,.096,.019,.049,.154,.081,7),(.411,.075,.051,.021,.099,.106,.004,7)):
            prev=None
            for j in range(n+1):
                u=2*j/n-1
                t=t0+sweep*(.518+.477*abs(u)+r.uniform(-.036,.036))
                e=point(t,u*span+y0,z1+r.uniform(-.003,.003))
                if n==7:e=point(t0+sweep*(1.18-.41*abs(u)),y0+span+u*.013,z1+.006*cos(3*u))
                a=point(t0,y0+u*w,z0)
                row=trim.add((a,e))
                if prev:trim.join(prev,row,'SpratRay' if j%3 else 'Herring',False)
                prev=row
                if j%3==1:strand(trim,[a,e],.00036,'SpratStripe' if j%2 else 'SpratRay',3)
        for k in range(29):
            t=r.uniform(.28,.583);u=r.uniform(-.043,.036)
            h=.056-.0123*((t-.38)/.22)**2
            z=h*(.83+sqrt(max(0,1.-(u/(1.7*h))**2)))
            trim.plate([point(t+dx,u+dy,z+dh) for dx,dy,dh in ((-.012,.002,-.003),(.003,-.011,.002),(.012,.002,.001),(.001,.008,-.001))],
                r.choice(('Pearl','Scale','Herring')))
    ob=v.emit();trim.emit()
    for p in ob.data.polygons:p.use_smooth=True

def mendings():
    """Ends cut from a creel lashing. Darkened crimp, old split cork and whipping."""
    stone('Scorched',(.073,.028,.012),(.357,.173,.079),.49,0.,168,.00042)
    stone('Selvedge',(.237,.089,.014),(.669,.366,.097),.431,0.,217,.00032)
    r=Random(PRINT_SEED+310)
    v=Batch('CorkTails')
    for i,(x,y,a,L) in enumerate(((2.013,1.335,-.49,.161),(1.809,-2.408,.55,.192),(-.482,-1.539,-.532,.141))):
        p=basis(x,y,a)
        for j in range(3):
            d=0.0019
            pts=[]
            for k in range(44):
                u=k/43
                s=tau*j/3+u*47
                t=u*L-.047
                drift=1.+max(0,u-.71)*11
                off=.032*u*u*sin(5.81*u)
                h=.0085-.005*u
                pts.append(p(t,d*drift*cos(s)+off,h+d*sin(s)+.0021*cos(u*11)))
            strand(v,pts,.00194,'Hemp' if j else 'Selvedge',5)
            for k in range(4):
                xx,yy,z=pts[-1]
                u=r.uniform(-.013,.017);w=r.uniform(-.013,.013)
                strand(v,[(xx,yy,z),(xx+.008,yy+.003,.0023),(xx+u,yy+w,.00058)],.00081,'Hemp',3)
        for t in range(5):
            u=L*.624-.047+.0023*t
            strand(v,[p(u,.032*.624**2*sin(5.81*.624)+.00421*cos(j*tau/10),
                        .0053+.00437*sin(j*tau/10)) for j in range(11)],.00119,'Twine' if i!=2 else 'BottleRed',4)
        # Cork scuffed down to the pale interior at one end, split on the bias.
        prev=None
        for h,w,m in ((-.041,.008,'Scorched'),(-.038,.011,'Cork'),(-.019,.011,'Scorched'),(-.016,.012,'CapCream'),(.008,.011,'Scorched'),(.011,.008,'Cork')):
            ring=[]
            for j in range(15):
                q=tau*j/15
                d=w*(.64 if j==2 else r.uniform(.94,1.03))
                ring.append(p(h+.0013*cos(q),d*cos(q),.0113+d*sin(q)))
            row=v.add(ring)
            if prev:v.join(prev,row,m)
            else:v.face(row[::-1],'Cork')
            prev=row
        v.face(row,'Scorched')
    v.emit()


# Worn wet tops on the grating. Thin silvery lands and old red lead under
# the foundry black break up the bars in the glancing view.
def steel_mats():
    for name,c,t,m in [
          ('Tread',(.061,.047,.036),(.301,.286,.212),.66),
          ('KnifeEdge',(.143,.123,.083),(.423,.469,.467),.78),
          ('OldCast',(.027,.031,.028),(.167,.097,.046),.49)]:
        s=Paint(name,c,.32,m)
        oxide=s.noise(24.,3);pit=s.noise(214.,1.56)
        stria=s.noise(184,1.,s.vec('MULTIPLY',s.geo(),(.081,1.,.8)))
        u=s.add(oxide,s.mul(pit,.379))
        colour=s.mix(s.map(u,.504,.876),c,t)
        stain=s.map(s.add(oxide,s.mul(stria,.31)),.586,.42)
        colour=s.mix(stain,colour,s.mix(pit,(.037,.015,.009),(.351,.09,.022)))
        s.set('Base Color',colour)
        s.set('Roughness',s.add(s.lin(stria,.24,.113),s.mul(stain,.159)))
        s.set('Normal',s.relief(s.add(pit,s.mul(stria,.53)),.00052))
        s.set('Coat Weight',.704);s.set('Coat Roughness',s.lin(oxide,.166,.039))

def caulk():
    # Compressed lime mortar below the coping gaps. Silt and chips collect in
    # the broken bedding and salt has eaten away the edge towards the harbour.
    v=Batch('HarbourJoint')
    r=Random(MINERAL_SEED+33)
    v.box((LIP+.002,X1-.025,-2.98,5.97),-.103,-.0098,'Mortar')
    for i,x in enumerate((LIP,X1-.485)):
        y=-2.62
        while y<5.54:
            n=r.randint(10,27);m=r.choice(('Pitch','Mortar','BrokenStone','Mortar'))
            last=None
            for j in range(n):
                w=r.uniform(.005,.017)
                z=r.uniform(-.0046,-.0027)
                row=v.add([(x+u,y,h) for u,h in ((-w,-.009),(-.004,z),(.003,z+.00049),(w,-.008))])
                if last:v.join(last,row,m,False)
                last=row
                y+=r.uniform(.014,.045)
                if r.random()<.282:
                    lens(v,x+r.uniform(-.004,.004),y,-.005,r.uniform(.002,.006),r.uniform(.003,.006),
                         r.choice(('Mortar','Pitch','Oxide','BrokenStone')),4)
            y+=r.uniform(.034,.24)
    v.emit()


# The last sweep leaves short windrows in the lee of feet and at the lip.
DRIFTS=((-1.517,-.212,-.49),(-1.297,-.528,-.25),(.717,-1.322,-1.54),
        (1.674,-.654,-1.17),(1.907,1.21,.315),(1.96,.667,.041),
        (1.185,-.425,-1.342),(-.487,-1.541,.82),(1.949,-2.295,.412))
def swept(x,y,a,i,seed=0,pad=.006):
    r=Random(50741+i+seed)
    if r.random()>.69:return x,y,a
    xx,yy,ang=r.choice(DRIFTS)
    p=basis(xx,yy,ang)
    for t in range(5):
        X,Y,_=p(r.gauss(0,.073),r.gauss(0,.032),0.)
        if sheltered(X,Y,pad) and not (X>2.065 and Y>1.):return X,Y,a
    return x,y,a

def sweepings():
    r=Random(98115)
    # Last of the crushed ice pushed up against two legs and by the grating.
    for name,c in (('Rind',(.268,.351,.387)),('Crazing',(.588,.634,.597))):
        s=Paint(name,c,.165)
        s.set('Transmission Weight',.36 if name=='Rind' else .11)
        s.set('IOR',1.328)
        s.set('Coat Weight',.81);s.set('Coat Roughness',.072)
        frost=s.noise(230,1.6)
        s.set('Roughness',s.lin(frost,.314,.026))
        s.set('Normal',s.relief(frost,.00047))
    v=Batch('Remainder')
    for i in range(26):
        xx,yy,a=DRIFTS[r.choice((0,1,1,2,3,4,5,6,6))]
        x,y,_=basis(xx,yy,a)(r.gauss(0,.039),r.gauss(0,.024),.0)
        if not sheltered(x,y,.024):x,y=xx,yy
        p=basis(x,y,r.uniform(-pi,pi))
        w=r.uniform(.005,.018);h=r.uniform(.004,.018)
        n=r.randint(5,8)
        ring=[(w*cos(tau*j/n)*r.uniform(.78,1.21),w*sin(tau*j/n)*r.uniform(.61,.99)) for j in range(n)]
        prev=None
        for scale,z in ((.88,-.0006),(1.,h*.51),(.683,h*.86),(.344,h)):
            row=v.add([p(scale*u,scale*b,z*r.uniform(.768,1.08)) for u,b in ring])
            if prev:
                for j in range(n):
                    v.face((prev[j-1],prev[j],row[j],row[j-1]),'Rind' if r.random()<.79 else 'Crazing')
            else:v.face(row[::-1],'Crazing')
            prev=row
        v.face(prev,'Crazing')
    v.emit()
    # Six cigarette ends. Preserve the original scatter seed for fixed
    # objects that the assembly pass adjusts around the bench.
    v=Batch('Stubs')
    for x,y,theta in ((1.767,.709,.243),(2.279,2.59,-1.78),(-1.61,-.061,-.41),
                      (1.345,-1.62,-.683),(.705,-1.247,1.86),(1.977,-2.239,.591)):
        p=basis(x,y,theta)
        end=r.uniform(.022,.046)
        prev=None
        for u,m,size in ((0,'Chit',.0036),(.008,'Cork',.0039),(.009,'Band',.0038),
                       (.012,'Cork',.00372),(end-.005,'Chit',.0036),(end,'Ash',.0034),(end+.003,'Sump',.00276)):
            row=v.add([p(u+r.uniform(-.00028,.00048),size*cos(tau*t/7),.0027+size*sin(tau*t/7)*.74) for t in range(7)])
            if prev:v.join(prev,row,m)
            else:v.face(row[::-1],'Chit')
            prev=row
        v.face(row,'Ash')
    v.emit()
    v=Batch('DriftScales')
    for xx,yy,a in DRIFTS:
        q=basis(xx,yy,a)
        for i in range(20):
            x,y,_=q(r.gauss(0,.071),r.gauss(0,.024),0.)
            if not sheltered(x,y,.005):x,y=xx,yy
            p=basis(x,y,r.uniform(0,tau),r.uniform(.00016,.00103))
            w=r.uniform(.0027,.00721)
            row=v.add([p(w*sin(tau*j/7),w*1.34*cos(tau*j/7),w*.37*(.6+.49*sin(tau*j/7))) for j in range(7)])
            z=v.add([p(0.,.22*w,-.00043)])[0]
            m=r.choice(('Pearl','SpratSide','SpratStripe','Herring','Scale'))
            for j in range(7):v.face((z,row[j],row[j-1]),m if j!=5 else 'SpratBelly')
    v.emit()

def eye_irons():
    # Two old line rings set back in recesses between coping stones.
    r=Random(9021832)
    v=Batch('RingDogs')
    for x,y,angle in ((2.941,3.602,.697),(2.65,.635,2.47)):
        v.disc(x,y,.00073,.109,.007,44,'Oxide',.0011,'Pitch')
        v.disc(x,y,.00089,.093,.002,44,'OldCast',.00078,'Sump')
        p=basis(x,y,angle)
        pts=[p(.068*cos(tau*j/34),.066*sin(tau*j/34),.0091+.0013*cos(tau*j/34)) for j in range(35)]
        strand(v,pts,.00872,'Tread',8)
        for side in (-1,1):
            X,Y,_=p(.075,.026*side,0)
            v.disc(X,Y,.0047,.016,.006,8,'OldCast',.0014)
            bolt(v,r,X,Y,.0047,.009)
        strand(v,[p(.067,t,z) for t,z in ((-.028,.001),(-.019,.012),(-.012,.019),
                    (0,.021),(.011,.02),(.02,.012),(.025,.002))],.0036,'KnifeEdge',6)
    v.emit()


def flushed_water():
    # The catch basin is almost full, wind and current both acting on its skin.
    s=Paint('InkWater',(.037,.043,.038),.095)
    uv=s.move(s.geo(),(0.,-.0122,0.))
    tap=s.noise(24,1.27,s.vec('MULTIPLY',uv,(1.,.46,1.)),.023)
    skin=s.noise(53,1.44,s.vec('MULTIPLY',uv,(1.,.57,1.)),.021)
    cap=s.map(s.add(tap,s.mul(skin,.487)),.872,1.062)
    s.set('Base Color',s.mix(cap,(.011,.017,.016),(.244,.278,.258)))
    s.set('Normal',s.relief(s.add(tap,s.mul(skin,.27)),.0088))
    s.set('Coat Weight',.823)
    s.set('Coat Roughness',.072)
    s.animate()

def rafts():
    # Flat floating fragments ride the wider currents and hesitate at the lip.
    # Build a short arc around each centre so they yaw in the local eddies.
    r=Random(FLOW_SEED+451)
    for i in range(7):
        v=Batch('Spindrift_%d'%i)
        m=('Ticket','Dulse','Kelp','Chit','Pine','Wrack','Herring')[i]
        w=r.uniform(.004,.012)
        L=r.uniform(.021,.057)
        last=None
        for j in range(8):
            t=j/7
            d=w*max(.23,sin(t*pi)**.42)*r.uniform(.63,1.21)
            h=.00061+.00192*sin(t*5+i)**4
            row=v.add([(t*L-L*.5,d*side+w*.44*cos(i+4*t),h+.00054*side) for side in (-1,0,1)])
            if last:v.join(row,last,m,False)
            last=row
        for j in range(4):
            lens(v,r.gauss(0.,.017),r.gauss(0.,.005),-.00039,r.uniform(.0019,.00486),r.uniform(.0012,.0027),'Air',6)
        ob=v.emit()
        mod=ob.modifiers.new(PFX+'WetEdge','SOLIDIFY');mod.thickness=.00056
        x=CX+r.uniform(-.033,.037)
        speed=r.uniform(.0104,.0139)
        offset=r.uniform(-123,-.55)
        for j in range(57):
            t=j/56
            fade=max(.001,min(t*19.,1.,(1-t)*16.))
            ob.scale=(fade,fade,fade)
            ob.location=(x+.013*sin(17*t+i),NORTH+.016+t*1.976,-.0094+.00053*cos(41*t+i))
            ob.rotation_euler.z=1.58+.65*cos(i+19*t)+sin(t*8+i)
            for channel in ('location','scale','rotation_euler'):
                ob.keyframe_insert(channel,frame=offset+1.976*t/speed)
        ac=ob.animation_data.action;ac.name=ob.name+'_Tide'
        for fc in ac.fcurves:
            fc.modifiers.new('CYCLES')
            for k in fc.keyframe_points:k.interpolation='LINEAR'

def flaps():
    # Packing bands and three soft tails snagged across the slots.
    r=Random(FLOW_SEED+441)
    for i,(x,y,angle,L,w) in enumerate(((1.074,-.694,2.69,.125,.016),
                            (1.027,-.951,.61,.081,.019),(1.11,.613,2.218,.114,.012),
                            (.822,-1.64,2.774,.15,.008),(1.216,-1.418,3.68,.134,.012),
                            (1.933,1.162,3.436,.128,.009),(-1.57,-.22,-1.295,.105,.007))):
        v=Batch('Snag_%d'%i)
        last=None
        for j in range(24):
            t=j/23
            u=t*L
            curve=.017*sin(t*5.2+i)*t
            h=-.00106 if j==0 else .00131+.0037*sin(9*t+i)**4
            b=w*r.uniform(.84,1.14)
            if j==23:b*=.618
            row=v.add([(u,curve+b*side,h+.00176*cos(11*t+.84*side)*min(1.,t*11)) for side in (-1.,-.629,.2,.81,1.)])
            if last:
                m=('Chit','Wrack','Ticket','Dulse','Kelp','Selvedge','Hemp')[i]
                for k in range(1,5):
                    top=m
                    if i in (0,2) and k==2 and j in (2,4,7,8,11,14,16,17,19):top='Ink'
                    if i==5 and k==3:top='Stamp'
                    if i==0 and k==4:top='BottleRed'
                    if k==1 and j in (18,19,21):continue
                    v.face((last[k-1],row[k-1],row[k],last[k]),top)
            last=row
        ob=v.emit();mod=ob.modifiers.new(PFX+'PaperEdge','SOLIDIFY');mod.thickness=.00067
        flick(ob,x,y,.00087,angle,L,r.uniform(-2.,4.),1.06 if i<5 else .76)


def water_margins(paths,rim):
    r=Random(FLOW_SEED+2)
    v=Beads('MineralFringe')
    # A scattering of stationary groups, discontinuous even at full resolution.
    for j,run in enumerate(paths[:16]):
        for k in range(r.randint(4,11)):
            x,y,nx,ny,w,z,d=r.choice(run[6:-3])
            sign=r.choice((-1,1))
            x+=nx*w*sign;y+=ny*w*sign
            if not sheltered(x,y,0.,True):continue
            for i in range(r.randint(3,9)):
                q=r.uniform(.0009,.00381)
                xx=x+r.gauss(0,.009);yy=y+r.gauss(0,.006)
                v.drop(xx,yy,-.00034,q,q*.81,r.choice(('Bead','Bead','Skin','Air')))
    for i in range(N_MARGIN_GROUPS):
        x,y=r.choice(rim)
        t=r.uniform(1.015,1.067)
        x=PX+x*t;y=PY+y*t
        if abs(x-DX)<.29 and abs(y-DY)<.345:continue
        for j in range(r.randint(2,9)):
            rad=r.uniform(.0011,.0061)
            xx=x+r.gauss(0,.014);yy=y+r.gauss(0,.0083)
            v.drop(xx,yy,-.00034,rad,.68*rad,r.choice(('Bead','Skin','Skin')))
    suds(v)
    v.emit()

# The tap has been renewed since the water main was laid. The old stop
# valve is still accessible through an inset iron cover off to one side.
STOP=(base.PAIL_WATER[0]+.642,base.PAIL_WATER[1]+.657)
STUDS=((-1.50,-1.126),(-1.312,-1.114),(-1.484,-1.319),(-1.293,-1.312),
       (1.737,-1.181),(1.953,-1.198),(1.724,-1.387),(1.942,-1.402))

# Pipework scars, inlet hardware and detail passes -----------------
def iron_shadows(f):
    r=Random(FIX_SEED)
    x,y=STOP
    f.oval(x,y,.23,.25,(.438,.347,.769),.84,.078,1.712,.15)
    for u,v in ((-1,-1),(-1,1),(1,1),(1,-1)):
        X=x+u*.104;Y=y+v*.122
        f.oval(X,Y,.071,.066,(.54,.169,.872),.8,0.,1.64,.207)
        a=atan2(v,u)
        for j in range(9):
            d=r.uniform(.009,.031)
            a+=r.uniform(-.67,.67)
            xx=X+d*cos(a);yy=Y+d*sin(a)
            f.line(X,Y,xx,yy,.0039-j*.00031,(.527,.037,.594),.93)
            X,Y=xx,yy
    for X,Y in STUDS:
        f.oval(X,Y,.065,.057,(.412,.184,.873),.76,0.,1.81,.197)
        f.oval(X,Y,.024,.028,(.327,.093,.904),.91,0.,2.41,.15)
        a=r.uniform(-.94,.41)
        f.oval(X-.042,Y+.016,.076,.014,(.456,.242,.85),.66,a,1.61,.186)

def shutoff():
    v=Batch('StopCock')
    x,y=STOP
    r=Random(FIX_SEED+1)
    stone('Verdigris',(.015,.034,.021),(.065,.143,.111),.33,.38,34.,.00086)
    stone('Burnish',(.104,.056,.017),(.21,.198,.123),.31,.63,121.,.00054)
    def rect(dx,dy,z,m,b=.0014,ch=.014):
        outline=[(-dx+ch,-dy),(dx-ch,-dy),(dx,-dy+ch),(dx,dy-ch),(dx-ch,dy),(-dx+ch,dy),(-dx,dy-ch),(-dx,-dy+ch)]
        low=v.add([(x+u,y+w,-.003) for u,w in outline])
        mid=v.add([(x+u,y+w,z-.00063) for u,w in outline])
        top=v.add([(x+u*(1.-b/dx),y+w*(1.-b/dy),z) for u,w in outline])
        v.join(low,mid,m);v.join(mid,top,m);v.face(top,m)
    rect(.105,.124,.00034,'Pitch',.003,.018)
    rect(.099,.117,.00067,'Oxide',.002,.016)
    rect(.095,.113,.00087,'Cast',.0018,.014)
    for u in (-1,1):
        for w in (-1,1):bolt(v,r,x+u*.072,y+w*.091,.00087,.009)
    for i,(diam,z,m) in enumerate(((.164,.00105,'Oxide'),(.153,.00118,'Sump'),(.142,.00137,'Verdigris'),(.121,.00143,'Cast'),(.112,.00148,'Verdigris'))):
        v.disc(x,y,z,diam*.5,.00267,36,m,.00082)
    # Narrow raised pattern in the casting and a 'W' planished by boots.
    def stroke(x1,y1,x2,y2,w,z,m):
        p=basis(x+x1,y+y1,atan2(y2-y1,x2-x1));d=hypot(x2-x1,y2-y1)
        ring=v.add([p(a,b,.00126) for a,b in ((0,-w),(d,-w),(d,w),(0,w))])
        high=v.add([p(a,b,z) for a,b in ((.0004,-.75*w),(d,-.75*w),(d,.75*w),(.0004,.75*w))])
        v.join(ring,high,'Cast');v.face(high,'KnifeEdge' if m=='Burnish' else m)
    W=[(-.032,.026),(-.019,-.022),(.0,.014),(.019,-.022),(.032,.026)]
    for (a,b),(c,d) in pairs(W):stroke(a,b,c,d,.0053,.00194,'Burnish')
    for d in (-1,1):
        for i in range(5):
            k=(i-2)*.019
            stroke(k-.008,.084*d,k+.009,.10*d,.00317,.0017,'Galvanised')
    for a in range(22):
        t=tau*a/22
        stroke(.063*cos(t),.063*sin(t),.069*cos(t),.069*sin(t),.0018,.00176,'Galvanised')
    v.box((x-.013,x+.013,y-.05,y-.037),.00112,.00162,'Sump',.00019)
    v.emit()
    v=Batch('CutStuds')
    for i,(u,w) in enumerate(STUDS):
        width=r.uniform(.009,.015)
        v.disc(u,w,.00047,width*1.57,.0022,11,'Oxide',.00057,'Sump')
        if i in (1,5,6):
            v.disc(u,w,.00068,width*1.265,.002,12,'Oxide',.00049,'Pitch')
            continue
        v.disc(u,w,.00072,width*1.18,.00166,13,'Oxide',.00049,'Cast')
        v.disc(u,w,.00168,width*.826,.00153,8,'Oxide',.00051,'Burnish')
        p=basis(u,w,r.uniform(-1.,1.))
        for j in (-.45,-.11,.37):
            v.plate([p(t*width,(j+k)*width,.001762) for t,k in ((-.467,-.027),(.612,0),(.52,.073),(-.57,.06))],'Cast')
    v.emit()

def cast_marks():
    """Worn owner's mark at the narrow end of the inlet."""
    v=Batch('Foundry')
    y=SOUTH+.015
    s=.00165
    t='1952'
    for i,ch in enumerate(t):
        for j,row in enumerate(PRESS[ch]):
            for k in range(4):
                if int(row,16)&(8>>k):
                    x=DX+(i*6+k-11)*s*1.29
                    f=y+(2.5-j)*s
                    v.box((x,x+s*1.29,f,f+s),.00072,.001561,'Burnish',.000095)
    for sign in [-1,1]:
        x=DX+sign*.089
        v.box((x-.047,x+.047,y-.0014,y+.0014),-.001,.00143,'Galvanised',.00045)
    v.emit()


def inlet_repairs():
    r=Random(FIX_SEED+2)
    v=Batch('PackedJoints')
    # Sand and trowelled bitumen pushed into the chipped bedding at the inlet.
    edges=[(LEFT,SOUTH,RIGHT,SOUTH),(RIGHT,SOUTH,RIGHT,NORTH),(RIGHT,NORTH,CR,NORTH),
           (CL,NORTH,LEFT,NORTH),(LEFT,NORTH,LEFT,SOUTH)]
    for x,y,X,Y in edges:
        angle=atan2(Y-y,X-x)
        p=basis(x,y,angle)
        d=hypot(X-x,Y-y)
        n=int(d/.009)
        last=None
        for j in range(n+1):
            t=d*j/n
            w=r.uniform(.009,.021)*(.82+.35*cos(t*45))
            z=r.uniform(.00013,.00088)
            row=v.add([p(t,u,h) for u,h in ((-w,-.0007),(-w*.66,z-.0004),(-.005,z),(-.001,-.00059))])
            if last:
                for k,m in enumerate(('BrokenStone','Mortar','Pitch'),1):
                    v.face((row[k-1],row[k],last[k],last[k-1]),m)
            last=row
            if j%2:
                a,b,z=p(t,-w*.81,.00013)
                lens(v,a,b,z,r.uniform(.0016,.0045),r.uniform(.00067,.0027),r.choice(['BrokenStone','Shale','Mortar','Ochre']),5)
    v.emit()
    # Lift keys, flange seams, trolley polish and an improvised wire latch.
    v=Batch('Keepers')
    for sign in (-1,1):
        x=DX+sign*.229
        for side in (-1,1):
            y=DY+side*.186
            v.box((x-.01,x+.01,y-.031,y+.031),.00049,.00099,'Oxide',.00033)
            v.box((x-.0064,x+.0064,y-.022,y+.022),.00091,.00121,'Sump',.00024)
            v.box((x-.008,x+.008,y-.0038,y+.0038),.00084,.00179,'Burnish',.00037)
        for j in range(16):
            u=x+r.uniform(-.009,.009);t=r.uniform(SOUTH+.031,NORTH-.082)
            v.plate([(u-.00084,t,.00078),(u+.00091,t-.008,.00078),
                     (u+.00127,t+.027,.00078),(u+.00032,t+r.uniform(.037,.078),.00078)],'Burnish')
    for j in (0,1):
        x=RIGHT-.067-j*.006
        pts=[]
        for k in range(24):
            t=k/23
            pts.append((x+.019*sin(t*5.+.32),NORTH-.081-.089*t,-.008+.0156*sin(pi*t)+.0026*sin(t*13)))
        strand(v,pts,.00229,'Galvanised' if j else 'Oxide',7)
    v.emit()
    v=Beads('Scum')
    # Tiny clusters in the corners of the grate and at the foot of runoff.
    for i in range(N_CORNER_GROUPS):
        if i<28:
            y=SOUTH+.0612+r.randint(0,N_BARS-2)*(.55/(N_BARS-1))
            x=DX+r.choice((-1.,1.))*r.uniform(.147,.203)
            angle=0.
        else:
            x=CX+r.choice((-.053,.053));y=r.uniform(-1.13,.963)
            angle=pi*.5
        p=basis(x,y,angle)
        for j in range(r.randint(4,12)):
            rad=r.triangular(.00096,.0045,.00197)
            u,t,z=p(r.gauss(0.,.009),r.gauss(0,.003),r.uniform(-.0013,-.00026))
            v.drop(u,t,z,rad,rad*r.uniform(.58,.99),r.choice(['Air','Skin','Air','Bead','Froth']))
    v.emit()

def split_valves():
    # A few emptied mussel valves. The lip is intentionally chipped back on
    # one flank. Concentric ridges pick up the loom of the water and sky.
    r=Random(GRIT_SEED+6)
    v=Batch('BlueShells')
    spots=[(-.445,-2.307,.636,.083),(-.422,-2.274,-.356,.062),
           (1.851,-2.031,-.516,.074),(-1.367,-.666,.448,.068),
           (-1.68,-.957,1.912,.076),(1.17,-.154,-1.4,.061),
           (1.231,-.188,-1.902,.045),(1.126,.385,.513,.084),
           (-.236,-.723,3.26,.058),(.544,-1.396,1.413,.046),
           (-.792,-1.216,-1.76,.049),(-1.49,.797,-1.2,.067),
           (1.94,.854,.631,.079),(1.925,.812,-.26,.052)]
    for j,(x,y,angle,L) in enumerate(spots):
        up=j%3!=1
        p=basis(x,y,angle,-.00046)
        loops=[];n=32
        width=r.uniform(.189,.253)
        radius=L*.144
        nibble=r.uniform(-pi,pi)
        ring=[]
        for k in range(n):
            a=tau*k/n
            edge=.997+r.uniform(-.015,.015)-.24*max(0,cos(a-nibble))**24*r.uniform(.28,1.15)
            X=.5*L*cos(a)*edge
            Y=width*L*sin(a)*(.92+.31*cos(a))*edge+.042*L*cos(2*a)
            ring.append((X,Y,r.uniform(-.0007,.0006)))
        for i,f in enumerate((.24,.43,.513,.574,.662,.714,.829,.892,.967,1.,1.012)):
            points=[]
            for k,(u,w,e) in enumerate(ring):
                h=radius*(1-sqrt(max(.0,1.-f*f)))+.000126*(i%2)+e*f**6
                z=(h+.00108 if up else radius-h)+.00068
                if i==10:z+=-.00132 if up else -.00058
                points.append(p(f*u-.115*L*(1.-f),f*w,z))
            row=v.add(points)
            m=('Pearl' if i<7 else 'Mussel') if up else ('Mussel' if i!=7 else 'Herring')
            if loops:v.join(row,loops[-1],m)
            else:v.face(row,m)
            loops.append(row)
        if up:
            # Dark sides behind the nacre.
            lower=v.add([p(.56*u,.56*w,-.00084) for u,w,e in ring])
            v.join(lower,loops[-1],'Mussel')
    v.emit()

def tied_fibres():
    # Unravelled hemp strands caught around the shell and seen by the drain.
    r=Random(LITTER_SEED+28)
    v=Batch('Tow')
    for x,y,a,m in [(-.416,-2.22,.48,'Hemp'),(-1.58,-.83,-.2,'Jute'),(1.67,-2.09,2.87,'Jute'),
                    (1.76,.381,-1.56,'Twine'),(1.331,-1.62,-.69,'Jute'),(.584,-1.272,-.7,'Hemp')]:
        p=basis(x,y,a)
        for i in range(8):
            length=r.uniform(.041,.109)
            h=r.uniform(.006,.019);phase=r.uniform(-.92,.92)
            pts=[]
            for j in range(13):
                f=j/12
                yy=h*sin(f*6+phase)*f+phase*f*f*.026
                z=.00068+.00129*(1.+sin(f*16+phase))+.00215*(1-f)
                pts.append(p(f*length-.033,yy,z))
            strand(v,pts,r.uniform(.00041,.00092),m,4)
    v.emit()


def feathers():
    # Waterlogged gull primaries and tufts of down. One loose, pinned
    # under a severed iron at the seaward step.
    r=Random(FEATHER_SEED)
    stone('Quill',(.216,.192,.136),(.592,.53,.399),.52,0.,188,.00015)
    stone('Vane',(.137,.142,.136),(.393,.38,.32),.54,0.,166,.00019)
    stone('GullGrey',(.036,.042,.052),(.124,.129,.138),.48,0.,218,.00013)
    locations=[(1.724,-1.387,2.871,.161),(-.344,-2.072,-1.815,.128),
               (-.806,-.701,.351,.090),(1.562,.076,.487,.093),
               (2.272,-2.462,.44,.092),(-1.733,-1.13,1.57,.082),
               (2.319,2.219,-.513,.114),(1.975,1.44,2.99,.133)]
    v=Batch('Primaries')
    for i,(x,y,a,L) in enumerate(locations):
        moving=i==0
        mesh=Batch('LooseQuill') if moving else v
        p=basis(0.,0.,0.) if moving else basis(x,y,a)
        h=r.uniform(.0021,.0045)
        curve=r.choice((-.11,.06,.14))
        def line(t,d,z):
            return p(t*L,L*curve*(2*t-1)**2*.46+d,.00068+h*sin(pi*t)**2+z)
        shaft=[line(k/18,0,.00069) for k in range(19)]
        strand(mesh,shaft,.00077,'Quill',5)
        for sgn in [-1,1]:
            last=None
            for k in range(33):
                t=.141+.85*k/32
                dist=sgn*L*max(.016,sin(k*pi/32))**.564*(.098 if sgn==-1 else .069)
                if r.random()<.104:dist*=.26
                m='Vane'
                if .59<t<.886 and i in (0,1,5,7):m='GullGrey'
                if t>.89:m='Quill'
                q=t+.059*sin(t*pi)
                row=mesh.add([line(t,0.,.00038),line(q,.72*dist,.00012*sin(t*13)),line(q,dist,r.uniform(-.00056,.00075))])
                if last:
                    if sgn==1:mesh.join(row,last,m,False)
                    else:mesh.join(last,row,m,False)
                last=row
                if k<8:
                    mesh.plate([line(t,.44*dist,.00028),line(q-.068,dist*1.57,.0019),line(t+.04,dist*.88,.00011)],'Quill')
        if moving:
            ob=mesh.emit()
            flick(ob,x,y,.00042,a,L,2.43,.779)
    v.emit()

def wire_bits():
    r=Random(FEATHER_SEED+1)
    v=Batch('BoxStaples')
    for i in range(N_STAPLES):
        x,y,a=pick(r,i,.022)
        if i<5:x,y,a=[(1.811,.497,-.714),(1.812,.464,2.19),(-1.423,-.676,1.74),(-.55,-2.167,1.29),(.547,-1.529,4.28)][i]
        p=basis(x,y,a)
        L=r.uniform(.023,.041)
        staple=[p(-.39*L,.346*L,.00173),p(-.5*L,.109*L,.00114),p(-.366*L,.026*L,.00084),
                p(.38*L,-.012*L,.0012),p(.491*L,.07*L,.00127),p(.518*L,.344*L,.0023),
                p(r.uniform(.39,.74)*L,.573*L,.0031)]
        strand(v,staple,.00126,'Oxide' if i%4 else 'Galvanised',6)
    for i in range(N_WASHERS):
        x,y,a=pick(r,i,.023)
        if i<3:x,y,a=[(-1.34,-.918,1.641),(.80,-.703,-1.48),(1.704,-1.069,.32)][i]
        p=basis(x,y,a)
        w=r.uniform(.0075,.014)
        rings=[]
        m=r.choice(('Galvanised','Oxide','Burnish'))
        for radius,z in [(1,-.00021),(1,.00116),(.906,.00174),(.508,.00174),(.448,.00121),(.448,-.0002)]:
            row=v.add([p(w*radius*cos(tau*j/15),w*radius*sin(tau*j/15),z) for j in range(15)])
            if rings:v.join(rings[-1],row,m)
            rings.append(row)
    v.emit()

def cut_mesh():
    # Torn piece of seine. Thin half hitches in sea-green nylon.
    r=Random(FEATHER_SEED+2)
    v=Batch('TwistedNet')
    for i,(x,y,a) in enumerate(((-.756,-1.142,.473),(1.965,-.962,-.314),(-.284,-3.018,.619))):
        p=basis(x,y,a)
        pts={}
        for u in range(6):
            for w in range(5):
                if u==5 and w in (1,2):continue
                if u==0 and w>2:continue
                t=(u-2.5)*.025;h=(w-2)*.021
                z=.00143+.0048*cos(41*t+.74)*sin(.89*w)+.0026*sin(2*u)
                pts[u,w]=p(t+.49*h+.009*sin(32*t+w*.63),h+.017*cos(22*t+1.8)+r.uniform(-.003,.003),max(.00115,z+.0023))
        for (u,w),(x,y,z) in pts.items():
            m='Twine' if i!=2 else 'Hemp'
            for dst in [(u+1,w),(u,w+1)]:
                if dst not in pts:continue
                X,Y,Z=pts[dst]
                strand(v,[(x,y,z),((x+X)*.5+.0016,(y+Y)*.5-.0011,(z+Z)*.47),(X,Y,Z)],.00087,m,4)
            v.disc(x,y,z+.00165,.00167,.0032,5,m)
    v.emit()


def sledge_marks(f):
    """Thin, paired striations where crates have been dragged crosswise."""
    r=Random(MINERAL_SEED)
    for x,y,a in [(-1.88,-1.25,.154),(-1.32,-2.016,.446),(.414,-.766,-.802),
                  (1.242,-1.123,.197),(1.476,.799,-.556),(2.161,-3.414,1.426),
                  (-1.55,.213,.63),(1.308,1.484,.796),(-.325,-1.141,.089),
                  (1.671,-1.972,.312),(-.902,-2.242,-.542)]:
        p=basis(x,y,a)
        length=r.uniform(.266,.882)
        for j in range(r.randint(4,11)):
            offset=r.uniform(-.062,.045);at=r.uniform(.0,.201)
            for k in range(r.randint(2,6)):
                dx=r.uniform(.051,.156)
                u,w,_=p(at,offset,.0)
                X,Y,_=p(at+dx,offset+r.uniform(-.0011,.0011),0.)
                f.line(u,w,X,Y,r.uniform(.00123,.0037),(.214,.783,None),r.uniform(.16,.48),1.84)
                at+=dx+r.uniform(.0,.042)
                if at>length:break

def salt_grit():
    r=Random(MINERAL_SEED+1)
    v=Batch('BrineCrust')
    centres=[(-1.37,-.914),(-1.27,-.877),(-.594,-.631),(-.553,-.657),(-.126,-.727),
             (.666,-1.245),(.614,-1.286),(.671,-1.51),(-.363,-1.992),(-.42,-2.066),
             (1.314,-1.514),(1.686,-.586),(1.823,.229),(1.847,.251),(1.926,.558),
             (1.186,.203),(1.179,.25),(1.593,-1.912),(2.072,-.672),(1.727,-.831),
             (2.063,-2.283),(-1.758,-.667),(-1.692,-.848),(1.425,.927)]
    for x,y in centres:
        theta=r.random()*tau
        for i in range(r.randint(14,32)):
            s=r.gauss(.0,.039)
            u=x+s*cos(theta)+r.gauss(.0,.011)
            h=y+s*sin(theta)+r.gauss(.0,.011)
            if not sheltered(u,h,0.,True):continue
            p=basis(u,h,r.uniform(0,tau))
            q=r.triangular(.00098,.00471,.00148)
            m=r.choice(('Quartz','Quartz','Vane','Cockle','Shale','Shale','Pearl','Mortar'))
            d=q*r.uniform(.41,.86)
            ring=v.add([p(q*du,q*dw,-.00095) for du,dw in [(-1.,-.316),(.43,-.77),(.87,.25),(-.534,.624)]])
            high=v.add([p(q*du,q*dw,d*z) for du,dw,z in [(-.63,-.26,.71),(.242,-.483,.92),(.43,.172,.63),(-.353,.461,1.)]])
            v.join(ring,high,m);v.face(high,m)
    v.emit()

# Assembly ---------------------------------------------------------
def build():
    global col
    M.clear()
    col=bpy.data.collections.new('QUAY')
    bpy.context.scene.collection.children.link(col)
    r=Random(STONE_SEED)
    paths=runoff_paths(); rim=mirror_outline(Random(WATER_SEED))
    make_field(paths,rim)
    materials()
    apron(r)
    masonry(r)
    steel_mats()
    caulk()
    drain(r)
    rain_pool(rim)
    rivulets(paths)
    debris_finishes()
    aggregate()
    r=Random(LITTER_SEED)
    splinters(r)
    scales(r)
    valves(r)
    butts(r)
    crowns(r)
    string(r)
    paper()
    weed()
    advect(paths)
    water_margins(paths,rim)
    shore_fragments()
    shutoff()
    cast_marks()
    inlet_repairs()
    split_valves()
    tied_fibres()
    feathers()
    wire_bits()
    cut_mesh()
    salt_grit()
    shell_heap()
    pincer_fragments()
    sprats()
    mendings()
    sweepings()
    eye_irons()
    rafts()
    flaps()
