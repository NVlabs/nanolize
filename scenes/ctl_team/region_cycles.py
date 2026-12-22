"""Mender's pavement. Units metres. Vehicle space +X forward, -Y chain side.
Batch each rigid assembly, use shared meshes for wheel pairs. All activity keyed.

Edit RIDES for bicycle location, STEER for fork angles. The first and third
baskets inherit the front fork transform. BENCH and STOCK move the mender's
table and tyre display. Crates and spare wheels are children of these groups.
Batch.loft takes ordered cross-sections. For moving cloth use a separate
Batch with vertices in parent coordinates, then flutter() or custom keys.
The only build entry point sits at the end of the file.
"""
import math, random
from math import pi,sin,cos,radians,sqrt,tau
import bpy
from mathutils import Vector as V, Matrix
import base, craft

SEED=81461
STEER=(20,-27,31,-8)
N_SPOKES=36
N_TYRES=9
N_PACK=6
N_TINS=12
N_HUBS=12
N_HOOKS=9
N_TOOLS=17
N_CARTONS=4
N_CRATES=3
N_PUMPS=2
N_SCALLIONS=8
N_WASHERS=17
TABLE=.673
SEED_RUBBER=1304
SEED_WASHERS=32814
SEED_LABEL=311
SEED_RAIN=13070
SEED_WEAR=976
SEED_RAG=7149
SEED_HANDS=4581
Z0=base.WALK_Z
(LX,LY,_),(RX,RY,_)=base.WEST_APRON
# bicycle center, ground heading, roll, paint
RIDES=[
 (RX-.94, LY+.69, 29, 6,'ink'),
 (-5.19,-2.65,209,-5,'brick'),
 (-6.99,-3.24,8,9,'mint'),
 (-7.664,-1.77,181,0,'marine')]
BENCH=(-5.03,-1.53,9)
STOCK=(-3.54,-1.36,-5)
P='CYCLES_'
M={}
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
D=(-1,1)
def paint(name,rgb,rough=.36,metal=0.0,dirty=False):
    m=M[name]=bpy.data.materials.new(P+name)
    s=craft.principled(m)
    s.inputs['Base Color'].default_value=(*rgb,1)
    s.inputs['Metallic'].default_value=metal
    s.inputs['Roughness'].default_value=rough
    m.diffuse_color=(*rgb,1)
    craft.vary(m,hue=.014,value=.32,rough=.21,scale=14)
    if dirty: craft.grime(m,height=.74,amount=.57)
    return m

def palette():
    for n,col in [('ink',(.025,.033,.034)),('claret',(.208,.038,.028)),('mint',(.16,.334,.235)),('marine',(.046,.103,.127)),('ivory',(.74,.622,.404)),('red',(.53,.034,.018)),('ochre',(.73,.34,.044))]:
        paint(n,col,.235,.35,True)
    paint('nickel',(.64,.658,.644),.184,.85,True)
    paint('tin',(.424,.447,.435),.31,.72,True)
    paint('wire',(.46,.489,.49),.265,.76)
    paint('iron',(.101,.084,.072),.32,.71,True)
    paint('rust',(.204,.069,.025),.49,.45,True)
    paint('brass',(.572,.333,.111),.28,.65)
    paint('gum',(.037,.032,.031),.45,0,True)
    paint('tar',(.023,.019,.016),.29,.08,True)
    paint('hide',(.125,.051,.023),.31)
    paint('cane',(.46,.237,.092),.57)
    paint('rush',(.61,.392,.174),.5)
    paint('oak',(.26,.125,.06),.54,0,True)
    paint('ash',(.345,.209,.127),.49,0,True)
    paint('paper',(.72,.601,.373),.69)
    paint('blue',(.033,.133,.38),.32)
    paint('rag',(.38,.348,.267),.73)
    paint('shadow',(.045,.026,.019),.64)
    paint('opal',(.79,.72,.54),.125,.24)
    paint('ruby',(.58,.013,.006),.142,.12)

def link(name,me=None,pos=(0,0,0),rot=(0,0,0),parent=None):
    o=bpy.data.objects.new(P+name,me)
    C.objects.link(o)
    o.parent=parent
    o.location=pos
    o.rotation_euler=rot
    if me is None:o.empty_display_size=.08
    return o

def group(name,x,y,a,lean=0):
    return link(name,None,(x,y,Z0),(radians(lean),0,radians(a)))

def align(v):
    t=V(v).normalized()
    u=(X if abs(t.x)<.92 else Y).cross(t).normalized()
    return u,t.cross(u),t

def arc(x,y,z,r,a,b,n):
    return [(x+r*cos(t),y,z+r*sin(t)) for t in (radians(a+(b-a)*i/n) for i in range(n+1))]

def lerp(a,b,t):
    return V(a).lerp(V(b),t)

def spline(ps,k=4):
    q=[V(ps[0])]+list(map(V,ps))+[V(ps[-1])]
    out=[]
    for a,b,c,d in zip(q,q[1:],q[2:],q[3:]):
        for j in range(k):
            t=j/k
            out.append(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*b-3*c+d-a))))
    return out+[q[-1]]

class Batch:
    def __init__(s):
        s.v=[]; s.f=[]; s.m=[]; s.s=[]
    def add(s,v,f,m,sm=False):
        off=len(s.v)
        s.v.extend(v)
        s.f.extend(tuple(k+off for k in row) for row in f)
        s.m.extend([m]*len(f))
        s.s.extend([sm]*len(f))
    def loft(s,rows,m,cap=False,sm=True,loop=False,wrap=True):
        n=len(rows[0])
        off=len(s.v)
        s.v.extend(v for row in rows for v in row)
        for j in range(len(rows)-int(not loop)):
            a,b=off+j*n,off+((j+1)%len(rows))*n
            for i in range(n-int(not wrap)):
                h=(i+1)%n
                s.f.append((a+i,a+h,b+h,b+i))
                s.s.append(sm)
                s.m.append(m if isinstance(m,str) else m[j%len(m)])
        if cap:
            s.f.extend([tuple(reversed(range(off,off+n))),tuple(range(len(s.v)-n,len(s.v)))])
            s.m.extend([m if isinstance(m,str) else m[0]]*2)
            s.s.extend([False]*2)
    def rod(s,a,b,r,m,n=8,end=None,cap=True):
        a,b=V(a),V(b)
        u,v,t=align(b-a)
        d=[u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
        s.loft([[a+q*r for q in d],[b+q*(end or r) for q in d]],m,cap,n>6)
    def turn(s,p,axis,profile,m,n=16,cap=True,loop=False):
        u,v,t=align(axis)
        d=[u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
        s.loft([[V(p)+t*h+q*r for q in d] for h,r in profile],m,cap,True,loop)
    def path(s,ps,r,m,n=6,k=1,loop=False,cap=False):
        pts=spline(ps,k) if k>1 else list(map(V,ps))
        rows=[]
        u=align(pts[1]-pts[0])[0]
        for i,p in enumerate(pts):
            t=(pts[(i+1)%len(pts)] if loop or i+1<len(pts) else p)-(pts[i-1] if loop or i else p)
            t.normalize()
            v=t.cross(u).normalized()
            u=v.cross(t)
            rows.append([p+r*(u*cos(tau*j/n)+v*sin(tau*j/n)) for j in range(n)])
        s.loft(rows,m,cap,True,loop)
    def box(s,p,d,m,be=0,a=0):
        x,y,z=[v*.5 for v in d]
        u,v=V((cos(a),sin(a),0)),V((-sin(a),cos(a),0))
        if be:
            w=min(be,x*.7,y*.7,z*.7)
            rows=[]
            for h,r in [(-z,w*.84),(-z+w,0),(z-w,0),(z,w*.84)]:
                rows.append([V(p)+u*i+v*j+Z*h for i,j in [(-x+w,-y+r),(x-w,-y+r),(x-r,-y+w),(x-r,y-w),(x-w,y-r),(-x+w,y-r),(-x+r,y-w),(-x+r,-y+w)]])
            # Tiny residual chamfer at top & bottom avoids collapsed edges
            s.loft(rows,m,True,False)
        else:
            s.loft([[V(p)+u*i+v*j+Z*h for i,j in [(-x,-y),(x,-y),(x,y),(-x,y)]] for h in (-z,z)],m,True,False)
    def ball(s,p,d,m,n=10,k=6):
        s.loft([[(p[0]+d[0]*cos(t)*cos(a),p[1]+d[1]*cos(t)*sin(a),p[2]+d[2]*sin(t)) for a in (tau*i/n for i in range(n))] for t in (pi*(j/k-.5)*.964 for j in range(k+1))],m,True)
    def emit(s,name,parent=None,pos=(0,0,0),rot=(0,0,0)):
        me=bpy.data.meshes.new(P+name)
        me.from_pydata(s.v,[],s.f)
        inds={k:i for i,k in enumerate(dict.fromkeys(s.m))}
        for k in inds:me.materials.append(M[k])
        me.polygons.foreach_set('material_index',[inds[m] for m in s.m])
        me.polygons.foreach_set('use_smooth',s.s)
        me.update()
        return link(name,me,pos,rot,parent)

# Wheels and bicycle frames
# ----------------------------------------------------------------
def hub(b,p,mat='tin'):
    b.turn(p,Y,[(-.082,.005),(-.052,.005),(-.051,.014),(-.034,.016),(-.032,.024),(-.028,.024),(-.025,.013),(-.016,.010),(.016,.010),(.026,.014),(.028,.024),(.032,.024),(.034,.014),(.05,.014),(.052,.005),(.082,.005)],mat,12)
    for i in D:
        b.rod(V(p)+i*Y*.057,V(p)+i*Y*.069,.011,'nickel',6)
        b.rod(V(p)+i*Y*.052,V(p)+i*Y*.057,.015,'iron',10)

def spray(b,x,y,z,front,idx):
    """Dried clay on the turned lip, wet spatters splash upward on the fork."""
    rng=random.Random(SEED_WEAR+idx*10+int(front))
    if idx==0:count=100 if front else 50
    else:count=54 if idx==1 else 26
    for i in range(count):
        a=(radians(210)-1.15*rng.random()**1.84) if front else (radians(192)-.81*rng.random()**1.67)
        d=V((cos(a),0,sin(a)))
        u=V((-sin(a),0,cos(a)))
        sg=rng.choice(D) if idx else -1
        col=rng.choice(['silt','silt','ochre mud','shadow','rust','tobacco','black grease'])
        radius=rng.uniform(.0016,.0067)
        if i%3:
            radial=rng.uniform(.363,.374)
            p=V((x,y+sg*.032,z))+radial*d
            v=d
        else:
            dy=rng.uniform(-.023,.023)
            p=V((x,y+dy,z))+(.3843-abs(dy)*.16)*d
            v=Y
        # irregular worn flecks
        b.add([p+radius*((.74+.48*rng.random())*v*cos(t)+1.75*u*sin(t)) for t in (j*1.0472 for j in range(6))],[(0,1,2,3,4,5)],col)
    if not front or idx>1:return
    # Flecks of dried splash and long scrapes along the fork
    for j in D:
        a=V((.488,j*.05,.443))
        d=V((-.074,-j*.006,.268)).normalized()
        v=V((0,j,0))
        u=v.cross(d).normalized()
        for k in range(46):
            h=rng.uniform(-.012,.19)
            t=rng.uniform(-1.35,1.35)
            p=a+d*h
            n=v*cos(t)+u*sin(t)
            q=p+.012*n
            b.rod(q,q+rng.uniform(.002,.022)*d,rng.uniform(.001,.0031),rng.choice(['ash','rust','silt','tin','tobacco','iron']),4,cap=False)
        for h in [.167,.175,.223]:
            p=a+d*h
            b.rod(p,p+d*.004,.014,'ivory' if idx==0 else 'brass',9,cap=False)

def sidewear(b,r,idx):
    # Sidewall water line, interrupted where the mud has dried on a low tyre
    rng=random.Random(SEED_RUBBER+116+idx)
    for j in D if idx in (1,4) else [-1]:
        dye={0:'silt',1:'canvas',4:'flax',5:'sacking',2:'sole'}.get(idx,'sole')
        for lo,hi in [(9,106),(112,223),(223.7,358)]:
            b.loft([[(d*cos(t),j*h,d*sin(t)) for h,d in [( .0216,r-.024),(.0207,r-.018 if idx==4 else r-.021)]] for t in (radians(lo+(hi-lo)*k/30) for k in range(31))],dye,wrap=False)
        for k in range(86 if idx==0 else 44):
            t=rng.uniform(0,tau)
            d=V((cos(t),0,sin(t)))
            u=V((-sin(t),0,cos(t)))
            radius=rng.uniform(.0011,.0048)
            if k%4:
                h=rng.uniform(.012,.03)
                p=(r-h)*d+Y*j*(.0216-.191*abs(h-.022))
            else:
                p=(r-rng.uniform(.038,.05))*d+.01545*j*Y
            b.add([p+radius*(d*cos(a)+u*sin(a)*rng.uniform(1,4)) for a in [0,1.2,2.36,3.8,5.4]],[(0,1,2,3,4)],rng.choice(['silt','rust','gum','ochre mud','black grease']))
    if idx==4:
        # Mark the high spot with a pair of chalked crosses
        for a in [.19,.285]:
            q=V((cos(a),0,sin(a)))
            v=V((-sin(a),0,cos(a)))
            p=q*(r-.023)-.021*Y
            for j in D:
                u=.009*q+j*.0075*v
                b.rod(p-u,p+u,.0023,'chalk',4,cap=False)

def tie_grip(b):
    # Rewrap the split grip. Faded handlebar tape with tattered finishing turn.
    for j in D:
        d=V((.137,-j*.008,.009)).normalized()
        p=V((.168,.261*j,1.117))
        offset=.015 if j<0 else .032
        for k in range(6):
            h=offset+.011*k
            u=d+V((0,.17*cos(k*.128),.143))
            q=p+h*d
            b.rod(q,q+u*.012,.0194+.0007*cos(k),'sacking' if k%4 else 'madder',11,cap=False)
            b.rod(q,q+u*.0022,.0205,'flax',11,cap=False)
        for k in range(4):
            q=p+d*(offset+.066)-.018*Z
            b.path([q,q+V((.003*k,.005*j,-.005)),q+V((.002*k,-.003,-.011-.006*sin(1.1*k)))],.0013,'canvas',4)

def drips(par,p,zfloor,name,phase):
    """A bead builds between detachments. Short, ballistic keyed fall in parent space."""
    b=Batch()
    b.ball((0,0,-.0022),(.0045,.0045,.0078),'rain',8,5)
    o=b.emit(name,par,p)
    # Local vector for world vertical
    matrix=par.parent.matrix_basis @ par.matrix_basis if par.parent else par.matrix_basis
    delta=matrix.to_3x3().inverted()@Z
    for start in (phase-37,phase,phase+43,phase+76,phase+118):
        for dt,sz in [(-17,0),(-16,.04),(-4,.78),(0,1)]+[(k,1.0) for k in range(1,14)]:
            fall=4.905*(max(0,dt)/24)**2
            o.location=V(p)-fall*delta
            if (matrix@o.location).z<zfloor:
                sz=0
                o.location=V(p)-((matrix@V(p)).z-zfloor)*delta
            stretch=1+max(dt,0)*.175
            # The elongated bottom of a falling bead lands first.
            if sz and dt>0:
                gap=(matrix@o.location).z-zfloor
                o.location+=delta*max(0,.010*stretch-gap)
            o.scale=(sz,sz,sz*stretch)
            o.keyframe_insert('location',frame=start+dt)
            o.keyframe_insert('scale',frame=start+dt)
    for f in o.animation_data.action.fcurves:
        for k in f.keyframe_points:k.interpolation='LINEAR'


def wheel(parent,p,r=.356,variant=0,spinning=False,bare=False):
    key=(r,variant,bare)
    if key in WHEELS:
        ob=link('matched wheel',WHEELS[key],p,(0,R.uniform(0,tau),0),parent)
        return ob
    b=Batch()
    n=100 if variant in (0,4) else 64
    if not bare:
        profile=[(-.012,r-.039),(-.019,r-.034),(-.021,r-.022),(-.019,r-.013),(-.015,r-.006),(-.009,r-.001),(0,r),(.011,r-.003),(.019,r-.012),(.021,r-.027),(.015,r-.039)]
        b.turn((0,0,0),Y,profile,['tar','gum','gum','tar','gum','tar','tar','gum','gum','tar'],n,False,True)
        if variant in (0,4,5,1):tread(b,r,variant)
        if variant in (0,1,2,4,5):sidewear(b,r,variant)
    b.turn((0,0,0),Y,[(-.013,r-.052),(-.015,r-.05),(-.015,r-.038),(-.012,r-.036),(.012,r-.036),(.015,r-.038),(.015,r-.051),(0,r-.056)],['wire','nickel','tin','iron','wire','nickel','tin','tin'],n,False,True)
    hub(b,(0,0,0))
    for i in range(N_SPOKES):
        if variant==6 and i in (6,7,16):continue
        a=tau*(i+.23)/N_SPOKES
        t=a+(-1 if i%4<2 else 1)*.98
        d=V((cos(a),0,sin(a)))
        q=V((.019*cos(t),(-1)**i*.031,.019*sin(t)))
        tarred=(i+variant*3)%16==0
        b.rod(q,d*(r-.052),.00169 if tarred else .00139,'tar' if tarred else 'wire',5,cap=False)
        if (i*7+variant)%19<6 and not tarred:
            t0=.18+.112*cos(i*1.49)
            t1=.688+.218*sin(i*6.03)
            end=d*(r-.052)
            b.rod(lerp(q,end,t0),lerp(q,end,t1),.0019,'flaking oxide' if i%3 else 'rust',4,cap=False)
            b.rod(lerp(q,end,.897),lerp(q,end,.969),.0028,'rust',4,cap=False)
        if tarred:
            b.rod(lerp(q,d*(r-.052),.17),lerp(q,d*(r-.052),.53),.0022,'tar',5,cap=False)
        b.rod(d*(r-.067),d*(r-.053),.00263,'tin' if i%7 else 'brass',6,cap=False)
    b.rod((r-.086,0,0),(r-.05,0,0),.0048,'brass')
    b.rod((r-.098,0,0),(r-.082,0,0),.005,'tar')
    if variant in (0,1,4) and not bare:
        spoke_reflector(b,r,variant)
    if variant==2:
        for j,v in enumerate(b.v):
            if v[2]<-.334:b.v[j]=(v[0],v[1]*1.24,-.332)
    if variant==6:
        for j,v in enumerate(b.v):
            t=math.atan2(v[2],v[0])
            k=math.exp(-((t-2.076)/.277)**2)
            b.v[j]=V(v)+V((.008*k,.021*k,-.019*k))*(V(v).length/r)
    ob=b.emit('freewheel' if spinning else 'wire wheel',parent,p)
    WHEELS[key]=ob.data
    if spinning:
        for f in range(0,125,4):
            ob.rotation_euler.y=2.67+.078*f-.000205*f*f
            ob.keyframe_insert('rotation_euler',index=1,frame=f)
    return ob

def guard(b,x,y,z,m,front):
    start,end=(53,211) if front else (-10,192)
    pts=arc(x,y,z,.379,start,end,47)
    rows=[]
    for p in pts:
        r=(V(p)-V((x,y,z))).normalized()
        rows.append([V(p)+a*Y+d*r for a,d in [(-.033,-.016),(-.031,-.006),(-.024,.001),(0,.005),(.024,.001),(.032,-.007),(.032,-.016),(.028,-.007),(0,.001),(-.028,-.007)]])
    b.loft(rows,m,True)
    for j in D:
        b.path([V(q)+j*.032*Y for q in pts],.002,'nickel',4)
        for idx in ([38] if front else [32,44]):
            b.rod((x,y+j*.056,z),V(pts[idx])+j*.029*Y,.0034,'wire')
    if not front:
        b.box((x-.385,y,z+.042),(.027,.068,.054),'iron',.004)
        b.ball((x-.398,y,z+.042),(.013,.03,.022),'ruby')
    fender_extra(b,x,y,z,m,front)


def fittings(b,steering,seat,crank,fork,head,idx,m):
    # Hand pinstripes inset from the chipped edge of the lug
    accent=('brass','ivory','red','ochre')[idx]
    for start,end,r in [(seat,crank,.0165),(fork,crank,.017)]+([] if idx==2 else [(head,seat,.015)]):
        axis=(end-start).normalized()
        L=(end-start).length
        for pos,length,rad,color in [
                (0,.042,r+.003,m),(.041,.003,r+.0035,accent),(.054,.007,r+.0007,accent),
                (.067,.002,r+.0007,accent),(L-.042,.042,r+.0025,m),(L-.054,.003,r+.0009,accent)]:
            b.rod(start+axis*pos,start+axis*(pos+length),rad,color,12)
        # enamel patch on lower tube
        if start!=seat:
            for t in (.257,.314):
                center=start+axis*(L*t)
                b.rod(center,center+.029*axis,r+.00064,'gum' if idx==0 else 'rust',12)
            for j in D:
                q=start+Y*j*r
                b.path([q+axis*(L*.065),q+axis*(L*.232),q+axis*(L*.24)+.0013*Z],.0012,accent,4)
    for pos in [head,fork]:
        axis=(head-fork).normalized()
        b.turn(pos,axis,[(-.017,.024),(-.015,.026),(-.009,.026),(-.006,.022),(.002,.022),(.003,.026),(.006,.026),(.01,.022),(.012,.018)],['tin','nickel','nickel','tar','tin','nickel','wire','tin'],16)
    steering.ball((.401,0,.749),(.028,.062,.017),'nickel',12,5)
    for j in D:
        steering.rod((.417,.043*j,.697),(.406,.04*j,.743),.0165,'tin',10)
        steering.rod((.43,.044*j,.639),(.419,.043*j,.686),.014,accent,10)
    b.ball((.398,0,.836),(.015,.018,.037),accent,10,6)
    b.ball((.402,0,.833),(.014,.013,.026),m,10,6)
    b.rod((-.246,-.026,.839),(-.246,.026,.839),.009,'nickel',6)
    b.rod((-.248,0,.846),(-.253,0,.866),.02,'tin',14)

def saddle(b,i):
    # rolled leather, recessed spine, riveted skirt, underslung springs
    c=['hide','tar','gum','hide'][i]
    for j in D:
        b.path([(-.152,.014*j,.97),(-.271,.024*j,.933),(-.354,.054*j,.924),(-.356,.059*j,.935)],.005,'wire',7,4)
        p=[(-.354+.018*cos(a),.055*j+.018*sin(a),.926+.043*k/40) for k,a in enumerate(tau*i/10 for i in range(41))]
        b.path(p,.0036,'tin',5)
        b.rod((-.354,.055*j,.919),(-.354,.055*j,.933),.008,'brass',6)
    b.rod((-.283,-.039,.937),(-.283,.039,.937),.012,'iron',10)
    b.rod((-.283,-.046,.937),(-.283,.046,.937),.008,'nickel',6)
    rows=[]
    profile=[(-.418,.008,1.011),(-.414,.049,1.01),(-.397,.081,1.007),(-.368,.094,1.001),(-.324,.092,.993),(-.284,.073,.986),(-.242,.047,.984),(-.204,.031,.984),(-.147,.029,.989),(-.127,.023,.988),(-.121,.009,.983)]
    for x,w,z in profile:
        rows.append([(x,w*cos(t),z+(.022 if sin(t)>0 else .027)*sin(t)) for t in (tau*j/16 for j in range(16))])
    b.loft(rows,c,True)
    for j in D:
        # perished leather, pale edges and two rows of cord repairs
        for a,d in zip(profile[2:6],profile[3:7]):
            start=V((a[0],j*a[1]*.998,a[2]+.002))
            end=V((d[0],j*d[1]*.998,d[2]+.002))
            for k in range(3):
                p=lerp(start,end,.3*k+.12)
                b.rod(p,p+V((.005,-.002*j,.008)),.0017,'sacking' if i!=1 else 'rust',4,cap=False)
    for j in D:
        b.path([(x,j*w,h-.006) for x,w,h in profile],.0027,'oak' if i!=2 else 'ivory',6)
        for x,w,h in profile[1:5]+profile[-2:-1]:
            b.ball((x,w*j*.99,h),(.004,.003,.004),'brass',7,4)
    for x,w,h in profile[3:7]:
        sg=R.choice(D)
        b.path([(x+R.uniform(-.006,.006),w*sg*sin(t),h+.022*cos(t)) for t in (.3,.49,.65,.68,.8,1.19,1.28)],.0013,'shadow',4)

def cockpit(b,fixed,i,m,turn):
    c=('hide','tar','oak','gum')[i]
    b.path([(.355,0,.913),(.328,0,1.029),(.332,0,1.061),(.40,0,1.08)],.013,'nickel',12,4)
    b.rod((.4,-.024,1.08),(.4,.024,1.08),.022,'tin',12)
    b.rod((.334,0,1.052),(.334,0,1.078),.009,'wire',6)
    for j in D:
        b.path([(.40,0,1.08),(.413,.16*j,1.105),(.354,.249*j,1.126),(.173,.26*j,1.117)],.012,'nickel',10,4)
        e=V((.168,.261*j,1.117))
        axis=V((.137,-.008*j,.009)).normalized()
        profile=[(-.004,.014),(0,.019),(.007,.019),(.01,.017),(.108,.016),(.117,.019),(.123,.019),(.126,.014)]
        b.turn(e,axis,profile,c,12)
        for h in (.003,.112,.119):
            b.rod(e+h*axis,e+(h+.003)*axis,.020,'wire' if h==.119 else 'iron',12)
        for k in range(7 if j==-1 else 4):
            h=.016+k*.012
            b.rod(e+h*axis,e+(h+.002)*axis,.0174,c if k%4 else 'gum',10)
        rng=random.Random(SEED_HANDS+i*3+j)
        for k in range(11):
            f=rng.uniform(.011,.099)
            ang=rng.uniform(.18,2.88)
            normal=V((0,cos(ang)*j,sin(ang)))
            q=e+f*axis+normal*.0168
            b.rod(q,q+rng.uniform(.003,.018)*axis,.0013,'oak' if c in ('hide','tar') else 'gum',4)
        b.ball(e-.005*axis,(.004,.011,.011),'tin',10,4)
        b.rod((.294,.254*j,1.124),(.316,.252*j,1.126),.017,'tin',12)
        # Brake lever and pivot
        b.path([(.31,.252*j,1.119),(.338,.244*j,1.065),(.296,.243*j,1.056),(.185,.256*j,1.039)],.0058,'nickel',7,3)
        b.rod((.333,.235*j,1.073),(.333,.259*j,1.073),.008,'iron',6)
        b.ball((.184,.256*j,1.039),(.01,.009,.009),'tin',8,4)
    # Cocked thumb bell
    b.rod((.35,-.247,1.125),(.35,-.247,1.145),.014,'iron')
    b.turn((.35,-.247,1.142),Z,[(0,.03),(.003,.038),(.007,.038),(.008,.035),(.012,.039),(.019,.038),(.027,.035),(.036,.026),(.042,.014),(.043,.005),(.047,.005)],['tin','nickel','iron','brass','nickel','nickel','nickel','nickel','tin','brass'],18)
    b.path([(.35,-.247,1.145),(.327,-.213,1.147),(.30,-.203,1.16)],.005,'iron')
    b.ball((.298,-.203,1.16),(.019,.011,.008),'tar')
    # Front & rear brake cables drop from the inner side of the lever
    b.path([(.34,-.241,1.082),(.458,-.211,.997),(.495,-.121,.887),(.439,-.045,.794),(.427,-.054,.72)],.0039,'tar',6,6)
    start=[turn @ V(p) for p in [(.34,.24,1.082),(.455,.169,1.013)]]
    if i==3:
        fixed.path(start+[(.388,-.026,.928),(.266,-.02,.901),(-.219,-.021,.845),(-.304,-.043,.707),(-.634,-.073,.362),(-.755,-.105,.354)],.0038,'gum',6,5)
    elif i==2:fixed.path(start+[(.388,-.026,.928),(.266,-.02,.742),(-.145,-.021,.555),(-.341,-.043,.746)],.0037,'gum',6,5)
    else:fixed.path(start+[(.388,-.026,.928),(.266,-.02,.901),(-.219,-.021,.845),(-.341,-.043,.746)],.0037,'gum',6,5)
    for x,z in [(.423,.717),(-.343,.73)]:
        if x<0:
            if i==3:continue
            cal=fixed
        else:cal=b
        cal.path([(x,-.026,z-.057),(x,-.051,z-.044),(x,-.05,z+.008),(x,0,z+.023),(x,.05,z+.003),(x,.049,z-.046),(x,.024,z-.057)],.006,'tin',7,3)
        cal.rod((x,-.061,z),(x,-.045,z),.009,'wire',6)
    if i in [0,3]:
        # unlit plunger dynamo lamp
        b.path([(.405,0,.751),(.461,0,.758),(.472,0,.806)],.011,'tin',8,3)
        b.turn((.485,0,.818),X,[(-.071,.014),(-.059,.031),(-.017,.049),(.022,.051),(.026,.053),(.037,.053),(.04,.047),(.041,.042),(.052,.031),(.055,.012)],['wire',m,m,'tin','nickel','nickel','tar','opal','opal'],22)
        b.rod((.466,0,.861),(.466,0,.875),.009,'tar')

def drive(b,crank,rx,h,i,m):
    # Tangent chain runs with discretised link plates seated around sprockets
    mat='rust' if i!=2 else 'iron'
    front=V((crank.x,-.073,crank.z))
    back=V((rx,-.073,h))
    b.rod((crank.x,-.09,crank.z),(crank.x,.09,crank.z),.018,'tin',14)
    b.rod((crank.x,-.043,crank.z),(crank.x,.043,crank.z),.027,m,14)
    for center,r in [(front,.093),(back,.041)]:
        b.turn(center,Y,[(-.005,r-.015),(-.005,r),(.005,r),(.005,r-.015)],['wire','iron','tin','iron'],40,False,True)
        for j in range(5):
            a=j*tau/5
            b.rod(center,center+V((cos(a),0,sin(a)))*(r-.008),.009,'tin',7)
        b.rod(center-.012*Y,center+.025*Y,.021,'iron',16)
    theta=math.atan2(front.z-back.z,front.x-back.x)
    beta=math.acos(-.052/(front-back).length)
    def contact(c,r,t):return c+r*V((cos(t),0,sin(t)))
    chain=[]
    for c,r,a,d,e,s in [(front,.093,theta-beta,theta+beta,back,.041),(back,.041,theta+beta,theta+tau-beta,front,.093)]:
        n=round((d-a)*r/.014)
        chain.extend(contact(c,r,a+(d-a)*j/n) for j in range(n))
        A=contact(c,r,d); B=contact(e,s,d)
        n=round((B-A).length/.014)
        for j in range(n):
            t=j/n
            chain.append(lerp(A,B,t)-Z*(.012*sin(pi*t) if c==back else 0))
    b.path(chain,.0052,mat,5,loop=True)
    for k in range(0,len(chain)-1,2):
        a,d=chain[k:k+2]
        b.rod(a,d,.0062,'iron' if k%6 else mat,6)
        b.rod(a-Y*.004,a-Y*.008,.0025,'tin',5)
    if i in [0,1]:
        q=[back,front]
        b.path([p+Z*r for p,r in zip(q,[.052,.107])],.011,m,9)
        b.path(arc(front.x,front.y,front.z,.106,96,-28,23),.009,m,7)
    if i==0:
        # Nickel rubbing strip and the flecks where trouser clips have hit
        q=back+.052*Z-.011*Y
        p=front+.107*Z-.011*Y
        b.rod(q,p,.0026,'wire',5)
        for k in range(12):
            v=lerp(q,p,.23+.052*k)
            b.rod(v,v+.013*X,.0034,'flaking oxide' if k%3 else 'rust',4)
    a=(.51,-.29,1.02,2.13)[i]
    for j in D:
        f=crank+Y*.092*j
        end=f+j*.173*V((cos(a),0,sin(a)))
        b.rod(f,end,.012,'nickel',10,.009)
        b.rod(f-.013*Y,f+.013*Y,.014,'tin',6)
        b.rod(end-.005*j*Y,end+.129*j*Y,.008,'wire',8)
        for off in D:
            p=end+.031*off*X+.069*j*Y
            b.box(p,(.026,.098,.026),'gum',.004)
        for off in (.015,.12):
            b.box(end+off*j*Y,(.092,.007,.028),'tin',.002)
        b.box(end+.125*j*Y,(.059,.005,.013),'ochre',.001)

def carrier(b,rx,h,idx):
    if idx==3:return
    dz=(.014,-.021,.038)[idx]
    def level(x,y):return V((rx+x,y,.777+x*dz/.41))
    for j in D:
        b.path([(rx,.06*j,h),level(-.185,.071*j),level(-.204,.071*j),level(.179,.071*j),level(.166,.071*j),(rx,.06*j,h)],.007,'iron',7)
        b.rod(level(.175,j*.071),(-.228,j*.016,.792),.006,'tin')
        b.rod(level(-.2,j*.024),level(.175,j*.024),.005,'tin')
    for t in [-.194,-.138,.05,.166]:
        b.rod(level(t,-.073),level(t,.073),.0065,'iron')
    b.path([level(.103,-.058),level(-.113,-.06)+Z*.014,level(-.131,-.049)+Z*.021,level(-.131,.049)+Z*.021,level(-.113,.06)+Z*.014,level(.103,.058)],.0045,'wire',6)
    for j in D:
        b.rod(level(.107,j*.037),level(.107,j*.062),.012,'iron',10)

def tied_bundle(par):
    # Scuffed meal sack on the porter's front carrier, held in by the bent rear stop.
    b=Batch()
    rows=[]
    for k,(z,w,d,x,y) in enumerate([
        (0,.088,.096,.002,0),(.015,.103,.113,.001,0),(.046,.107,.137,.006,-.009),
        (.089,.117,.132,.008,-.01),(.13,.101,.119,.002,-.013),(.154,.09,.104,-.001,-.017),
        (.188,.083,.081,-.013,-.023),(.203,.063,.054,-.027,-.034),(.216,.025,.031,-.036,-.043),
        (.226,.023,.028,-.041,-.046),(.243,.029,.037,-.045,-.046),(.267,.048,.054,-.054,-.043),
        (.277,.051,.059,-.056,-.043),(.272,.044,.052,-.056,-.043),(.244,.025,.028,-.045,-.046)]):
        row=[]
        for l in range(36):
            t=tau*l/36
            a=.0038+.003*(k>5)+.003*(k>10)
            pleat=a*(cos(10*t+3*z)+.47*sin(7*t-z))
            q=rectangle(x,y,z,w+pleat,d+pleat,t,.84)
            q.z+=min(1,k*.35)*(.005*sin(t*4+k*.42)+(.013*sin(t*4) if k>=11 else 0))
            row.append(q)
        rows.append(row)
    b.loft(rows,['sacking','sacking','canvas','canvas','madder','canvas','sacking','canvas','sacking','sacking','canvas','rush','sacking','ash'],True)
    for i in (8,9):
        b.path(rows[i],.0062,'flax' if i==8 else 'gum',6,loop=True)
    for i in (3,6):
        b.path(rows[i],.0031,'madder',4,loop=True)
    for k in (0,18):
        b.path([row[k] for row in rows],.0036,'flax',4)
    # front and rear fastenings
    for j in D:
        rope(b,[(.074,-.143*j,-.008),(.106,-.126*j,.072),(.094,-.069*j,.143),(.025,.021*j,.208),(-.069,.096*j,.154),(-.117,.137*j,.036),(-.124,.143*j,-.008)],.0049,'petrol',2)
    parent=b.emit('tied meal sack',par,(.719,.011,.805),(.013,-.048,.09))
    b=Batch()
    for j in D:
        pts=[]
        for k in range(15):
            t=k/14
            pts.append(V((-.031+.117*t+.021*sin(2.31*t),-.061-.057*t+.016*j*t,.222+.035*sin(4*t)-.055*t)))
        b.path(pts,.0042,'flax',5)
        for k in range(3):
            p=pts[-1]
            b.rod(p,p+V((.011*k,.006*j*k,-.01-.004*k)),.0017,'canvas',4)
    flutter(b.emit('frayed sack strings',parent),.13,.212,-.037,.053,.06,5)

def cable_card(par):
    # Two new rod-brake shoes on old display card. Kinked wire passes through a
    # brass eye; the open end of the peg sticks out to one side.
    b=Batch()
    b.rod((.585,0,1.531),(.585,0,1.562),.028,'rust',10)
    b.path([(.589,-.01,1.544),(.615,-.01,1.544),(.684,-.024,1.543),(.763,-.098,1.539),(.782,-.105,1.561)],.005,'nickel',6,3)
    b.emit('display peg',par)
    b=Batch()
    b.path([(-.013,-.013,-.056),(-.009,-.018,-.016),(0,-.006,.012),(.01,.01,0),(.009,.011,-.062),(0,-.009,-.062),(-.013,-.013,-.056)],.0021,'iron',5,2)
    b.box((0,0,-.137),(.119,.005,.178),'sacking',.001)
    b.box((0,-.003,-.137),(.114,.002,.17),'flax')
    for z in (-.068,-.074,-.198):
        b.box((0,-.0047,z),(.109,.002,.003),'crimson')
    b.rod((-.004,-.007,-.059),(-.004,.004,-.059),.006,'brass',9)
    b.rod((-.004,-.008,-.059),(-.004,-.004,-.059),.003,'shadow',9)
    for j in D:
        x=.026*j
        b.box((x,-.012,-.133),(.028,.018,.088),'tin',.003)
        b.box((x,-.023,-.133),(.024,.018,.082),'tar',.003)
        for k in range(-2,3):
            b.box((x,-.031,-.133+.015*k),(.025,.004,.012),'sole',.001)
        b.path([(x-.017,-.004,-.126),(x-.016,-.034,-.125),(x+.018,-.034,-.127),(x+.017,-.004,-.128)],.0021,'wire',5)
        b.rod((x,-.018,-.173),(x,-.018,-.191),.008,'brass',6)
    text(b,'104',(0,-.006,-.211),.051,.016,'madder',.077)
    o=b.emit('paired brake blocks',par,(.732,-.069,1.543))
    for f in range(-2,127,3):
        gust=math.exp(-((f-36)/10)**2)+.89*math.exp(-((f-97)/11)**2)
        o.rotation_euler=(-.132-.114*sin(f*.186)-.224*gust,.038+.082*cos(f*.212)-.18*gust,.90-.31*cos(f*.16)+.54*gust)
        o.keyframe_insert('rotation_euler',frame=f)

def road_wear(b,steering,crank,fork,i):
    # Rust blooms through the paint at the lower frame lug
    u=(fork-crank).normalized()
    v=u.cross(Y)
    rng=random.Random(SEED_WEAR+161+i)
    sg=1 if i==1 else -1
    for k in range(66):
        h=rng.uniform(.031,.29)
        theta=rng.uniform(-1.25,1.25)
        d=sg*Y*cos(theta)+v*sin(theta)
        q=crank+u*h+d*.017
        b.rod(q,q+u*rng.uniform(.004,.026),rng.uniform(.0009,.0027),rng.choice(['silt','flaking oxide','rust','nickel','ochre mud']),4,cap=False)
    # Hot patches of old inner tube wrapped round the steel down tube
    for h in ([.105,.44] if i==0 else [.326]):
        q=crank+u*h
        for k in range(5):
            a=q+.0075*k*u
            b.rod(a,a+u*.0083,.019+.0004*cos(k),'tobacco' if k==3 else ('gum' if i else 'rust'),10,cap=False)
        b.rod(q+.028*u,q+.031*u,.0207,'wire' if i else 'ivory',11,cap=False)
    if i!=0:return
    # Spun cap, stamped brass washer and the slotted screw on the headlamp
    p=V((.478,-.049,.818))
    steering.turn(p,-Y,[(0,.016),(.003,.017),(.004,.016),(.005,.009),(.008,.008)],['brass','wire','brass','nickel'],14)
    steering.rod(p-.008*Y-.006*X-.002*Z,p-.008*Y+.006*X+.002*Z,.0019,'ink',4)
    for dx in [-.02,.016]:
        steering.turn((.485+dx,0,.818),X,[(0,.0495),(.003,.05),(.004,.051)],'brass',22,False)
    # Capillary drips parked on the stays
    for j in range(14):
        t=rng.uniform(0,1)
        q=lerp((.55,-.05,.354),(.605,-.098,.78),t)
        steering.ball(q-.004*Y,(.0029,.0035,.0058),'rain',6,4)


def bike(i):
    x,y,a,lean,m=RIDES[i]
    par=group(['commuter','fishmonger','bent step through','goods trike'][i],x,y,a,lean)
    if i==2:
        par.location.z+=.0017
        par.scale=(.92,)*3
    trike=i==3
    b=Batch()
    rear=-.74 if trike else -.56
    z=.355 if i==1 else .3546
    h=z-(.020 if i==2 else 0)
    pivot=V((.396,0,.765))
    turn=Matrix.Translation(pivot)@Matrix.Rotation(radians(STEER[i]),4,V((-.041,0,.148)))@Matrix.Translation(-pivot)
    front=link('raked fork',None,parent=par)
    front.matrix_basis=turn
    steering=Batch()
    wheel(front,(.55,0,z),variant=i if i!=2 else 5)
    guard(steering,.55,0,z,'ivory' if i==2 else m,True)
    for yoff in ([-.48,.48] if trike else [0]):
        wheel(par,(rear,yoff,z-.020 if i==2 else z),variant=i)
        if not trike:guard(b,rear,yoff,z,'tin' if i==1 else m,False)
    spray(steering,.55,0,z,True,i)
    if i<3:spray(b,rear,0,z,False,i)
    if i==0:
        tie_grip(steering)
        drips(front,(.794,-.116,.872),.125,'drip from basket',13)
        drips(par,(-.363,-.087,.989),.125,'drip from seat',26)
    seat=V((-.246,0,.849)); crank=V((-.09,0,.297))
    fork=V((.396,0,.765)); head=V((.355,0,.913))
    b.rod(crank,seat,.0165,m,12)
    b.rod(crank,fork,.017,m,12)
    if i==2:
        b.path([(-.17,0,.55),(.05,0,.59),(.27,0,.758),head],.013,m,10,5)
    else:b.rod(seat,head,.015,m,12)
    b.rod(fork,head,.023,m,14)
    for j in D:
        p=(rear,.052*j,h)
        b.rod(crank,p,.012,m,10)
        b.rod(p,seat,.0095,m,9)
        steering.path([(.55,.05*j,z),(.488,.05*j,.443),(.414,.044*j,.711),(.396,0,.765)],.012,m,10,4)
    fittings(b,steering,seat,crank,fork,head,i,m)
    b.rod(seat,(-.28,0,.95),.012,'nickel',12)
    saddle(b,i)
    cockpit(steering,b,i,m,turn)
    cycle_details(b,steering,par,i,m)
    if i<2:road_wear(b,steering,crank,fork,i)
    if i==1:
        porters_bike(b,steering,par)
        tied_bundle(front)
    if i==2:rear_seat(par)
    beads(b,steering,i)
    steering.emit("bars and forks",front)
    drive(b,crank,rear,h,i,m)
    carrier(b,rear,h,i)
    if not trike:
        j=1 if lean<0 else -1
        foot=(-.318,.249*j,(.009 if i==2 else .0105)-.249*j*math.tan(radians(lean)))
        b.rod((-.19,.031*j,.302),foot,.009,'iron')
        b.ball(foot,(.027,.016,.012),'gum')
    b.emit('frame '+m,par)
    return front if i in (0,2) else par


# Woven carriers and delivery bed
# ----------------------------------------------------------------
def rectangle(x,y,z,w,d,t,power=.52):
    def norm(q):return math.copysign(abs(q)**power,q)
    return V((x+w*norm(cos(t)),y+d*norm(sin(t)),z))

def wicker(b,p,d,n=36,layers=14,shade='cane'):
    x,y,z=p
    w,h,H=d
    def pos(t,v,off=0):
        f=.77+.23*v+.033*sin(pi*v)
        return rectangle(x,y,z+H*v+.003*sin(5*t)*v,w*f+off,h*f+off,t)
    # Reed bands travel alternately inside and outside the stakes
    rim=[pos(tau*k/n,1) for k in range(n)]
    b.path(rim,.009,'rush',7,loop=True)
    b.path([v-.017*Z for v in rim],.004,'oak',5,loop=True)
    bottom=[pos(tau*k/n,0) for k in range(n)]
    b.add(bottom,[tuple(reversed(range(n)))],shade)
    b.path(bottom,.008,'oak',6,loop=True)
    for i in range(n):
        a=tau*i/n
        b.path([pos(a,v) for v in [0,.35,.66,1]],.0048,'rush' if i%4 else 'oak',5)
    for j in range(layers):
        rings=[]
        for level in [.03,1.02]:
            rings.append([pos(tau*k/(n*2),(j+level)/layers,.005*cos(pi*k*.5)*(-1)**j+.0008*sin(k*2.1+j)) for k in range(n*2)])
        b.loft(rings,R.choice([shade]*5+['rush','ash']))
        b.path(rings[1],.0018,'cane' if j%6 else 'oak',4,loop=True)
    for k in range(0,n,3):
        v=rim[k]
        normal=(rim[(k+1)%n]-rim[k-1]).cross(Z).normalized()
        b.path([v+normal*.012-Z*.03,v+normal*.012+Z*.006,v+Z*.013,v-normal*.01+Z*.007,v-normal*.012-Z*.03],.0032,'rag',5)

def wirebasket(b):
    x=.681
    def pos(t,u):
        return rectangle(x,0,.875+u*.238,.128+.043*u,.143+.051*u,t,.46)
    n=44
    for i in range(n):
        a=tau*i/n
        for j in D:
            b.rod(pos(a,0),pos(a+j*tau/n,1),.00168,'iron' if i%6 else 'tin',5,cap=False)
    for u in [0,.058,.45,.889,.96,1]:
        b.path([pos(tau*k/n,u) for k in range(n)],.0043 if u in [0,1] else .0026,'ink' if u!=.96 else 'wire',7,loop=True)
    for j in D:
        b.path([(.557,j*.088,.874),(.445,j*.084,.872),(.392,0,.853)],.006,'tin',7)
        b.path([(.55,j*.064,.354),(.604,j*.098,.78),(.657,j*.101,.869),(.748,j*.086,.875)],.005,'ink',6)
    for i in range(-5,6):
        b.rod((.56,i*.02,.877),(.802,i*.02,.877),.0022,'iron',5)
    for z in [.963,.99]:
        b.path([(.531,-.078,z),(.388,-.02,z),(.355,0,z),(.391,.02,z),(.531,.078,z)],.004,'iron',6)

def rope(b,points,r=.005,c='rag',k=4):
    b.path(points,r,c,6,k)
    b.ball(points[-1],(r*1.84,r*1.65,r*1.43),c,8,4)

def flutter(o,lower,upper,dx,dy,dz,phase,axis=2):
    # Two separate bends share a stitched edge. Gusts stagger down the cloth.
    ref=o.shape_key_add(name='Basis')
    o.data.shape_keys.name=P+'folds'
    for mode in (0,1):
        key=o.shape_key_add(name=['gust','shiver'][mode])
        for i,vert in enumerate(ref.data):
            co=vert.co
            v=min(1,max(0,(co[axis]-upper)/(lower-upper)))
            if mode==0:
                delta=V((dx,dy,dz))*(v**1.65)*(1+.16*sin(co.x*22+4*v+phase))
            else:
                delta=V((dx*.19,dy*.33,dz*.34))*v*sin(co.x*25-co.y*16+v*6+phase)
            key.data[i].co=co+delta
        for f in range(-3,127,3):
            t=f-phase
            gust=math.exp(-((t-33)/10)**2)+.92*math.exp(-((t-94)/9)**2)
            key.value=(.10+.64*gust+.14*sin(t*.4)**2) if mode==0 else (.26+.58*gust)*(.5+.5*sin(t*.71))
            key.keyframe_insert('value',frame=f)
    o.data.shape_keys.animation_data.action.name=P+'billow'

def sheet(b,rows,m,trim='rag',r=.0031):
    b.loft(rows,m,wrap=False)
    b.path(rows[-1],r,trim,5)
    for j in (0,-1):
        b.path([v[j] for v in rows],r,m,5)

def panniers(par):
    b=Batch()
    for j in D:
        y=.215*j
        wicker(b,(-.602,y,.483),(.189,.127,.30),40,19)
        # lids and leather hinge straps
        for t in [.785,.796]:
            rim=[rectangle(-.602,y,t,.194,.131,tau*k/40) for k in range(40)]
            b.path(rim,.008,'rush',6,loop=True)
        b.add(rim,[tuple(range(40))],'cane')
        for x in [-.746,-.45]:
            rope(b,[(x,0,.77),(x,y,.818),(x,j*.343,.799),(x,j*.338,.747),(x,j*.315,.621)],.007,'hide')
            b.box((x,.348*j,.746),(.026,.011,.033),'brass',.003)
            b.box((x,.354*j,.746),(.016,.006,.021),'hide',.002)
            rope(b,[(x,j*.32,.65),(x,j*.284,.489),(x,j*.22,.475),(x,j*.114,.49),(x,j*.072,.739),(x,0,.777)],.006,'rag',2)
    b.emit('covered wicker panniers',par)
    # Oilcloth compressed under the two crossing cords.
    # Pin down the span and store two folds for each free skirt.
    b=Batch()
    def surface(u,s):
        v=max(0,(abs(s)-.341)/.19)
        sg=1 if s>0 else -1
        x=-.829+.433*u
        winding=[math.exp(-((x-k)/.021)**2) for k in (-.734,-.49)]
        z=.833+.048*math.exp(-((s+.013)/.171)**2)-max(0,abs(s)-.341)
        pleat=.010*sin(u*31+6*s)+.006*sin(u*57-4*s)+.005*sin(15*u+11*s)
        z+=pleat+.031*v*sin(u*6.3-.4)+.007*cos(13*u+6*s)
        z-=.014*sum(winding)*(1-v)
        y=max(-.349,min(.349,s))+.014*math.tanh(31*s)+sg*v*(.021+pleat+.019*(1-u))
        return V((x+.008*sin(14*s+u*4),y,z))
    s_list=[-.531+.019*j for j in range(10)]+[-.341+.682*k/38 for k in range(39)]+[.341+.019*j for j in range(1,11)]
    rows=[[surface(j/40,s) for j in range(41)] for s in s_list]
    sheet(b,rows,'blue','canvas',.0033)
    b.path(rows[-3],.0021,'indigo',5)
    b.path(rows[0],.004,'blue',6)
    for row in [rows[1],rows[-2]]:
        for i in range(0,40,2):
            b.rod(row[i],row[i+1],.0014,'rag',4)
    # sewn on dark patch
    fix=[[surface(.371+.196*i/10,.397+.098*j/7)+Y*.003 for i in range(11)] for j in range(8)]
    b.loft(fix,'indigo',wrap=False)
    for row in [fix[0],fix[-1]]:
        for i in range(0,10,2):
            b.rod(row[i],row[i+1],.0014,'canvas',4)
    o=b.emit('loose blue oilcloth',par)
    ref=o.shape_key_add(name='Basis')
    o.data.shape_keys.name=P+'paired hems'
    for idx in (0,1):
        key=o.shape_key_add(name=['lift','cross ripple'][idx])
        for k,q in enumerate(ref.data):
            x,y,z=q.co
            if abs(y)<.35 or z>.805:continue
            sg=1 if y>0 else -1
            t=min(1.1,(.805-z)/.204)
            wind=sin(15*x+4*t+.4)
            if idx==0:
                key.data[k].co+=V((-.068*t,sg*(.092+.033*sg)*(.93+.19*wind),.06+.019*wind))*(t**1.45)
            else:
                key.data[k].co+=V((-.021,.029*sg,.039))*sin(23*x+4*t)*t*t
        for f in range(-2,126,3):
            gust=math.exp(-((f-36)/11)**2)+.85*math.exp(-((f-96)/10)**2)
            key.value=.17+.71*gust+.095*sin(f*.27) if idx==0 else (.31+.64*gust)*(.5+.5*sin(.55*f))
            key.keyframe_insert('value',frame=f)
    o.data.shape_keys.animation_data.action.name=P+'oilcloth gusts'
    for j in D:
        b=Batch()
        u=(-.612+.122*j+.829)/.433
        points=[surface(u,s)+Z*.0046 for s in s_list[10:-10]]
        a=points[0]
        e=points[-1]
        rope(b,points,.006,'flax',1)
        for knot,sg in [(a,-1),(e,1)]:
            b.path([knot,knot+V((-.012,.006*sg,.006)),knot+V((-.018,.011*sg,-.007)),knot+V((0,.014*sg,-.013)),knot],.006,'flax',6)
            b.rod(knot,knot+V((-.022,.011*sg,-.018)),.007,'hide')
            b.rod(knot,knot+V((.004,-.026*sg,-.036)),.006,'rag')
        for h in range(4):
            t=tau*h/4
            b.path([e,e+V((.004,.01,.002)),e+V((.024*cos(t),.026,.021*sin(t)))],.0022,'flax',4)
        b.emit('packing rope',par)
        b=Batch()
        rows=[]
        for i in range(21):
            t=i/20
            v=e+V((.041*sin(3.9*t)*t-.006,.013+.065*(1-math.exp(-19*t))+.016*sin(5*t),-t*(.265+.032*j)))
            rows.append([v+.013*h*V((cos(3*t),sin(3*t),0)) for h in D])
        sheet(b,rows,'hide' if j==1 else 'red','oak',.0022)
        o=b.emit('loose strap',par)
        flutter(o,.563,.803,-.079,.183,.073,1+j)

def crate(b,p,w,d,h,c='ash',open_top=True):
    x,y,z=p
    for i in range(4):
        b.box((x+(i-1.5)*w/4,y,z+.011),(w/4-.004,d,.021),c,.002)
    for j in D:
        for i in D:
            b.box((x+i*(w*.5-.032),y+j*(d*.5-.032),z+h*.5),(.034,.034,h),'oak',.003)
        for k in range(3):
            v=z+(k+.5)*h/3
            b.box((x,y+j*(d*.5-.008),v),(w,.016,h*.26),c if k!=1 else 'oak',.002)
            b.box((x+j*(w*.5-.009),y,v),(.018,d-.034,h*.26),c,.002)
            for l in D:
                a=V((x+l*(w*.5-.033),y+j*d*.5,v))
                b.rod(a-Y*.003,a+Y*.003,.004,'iron',6)
    if not open_top:
        b.box((x,y,z+h),(.96*w,.95*d,.022),'oak',.002)

def parcel(b,p,w,d,h,c):
    x,y,z=p
    b.box((x,y,z+h/2),(w,d,h),c,.006)
    b.box((x,y,z+h+.002),(.035,d,.006),'rush',.001)
    for i in D:
        for j in D:
            b.box((x+w*.33*j,y+i*d*.5,z+h/2),(.01,.006,h),'rag',.001)
        b.box((x+w*.33*i,y,z+h+.004),(.011,d+.006,.008),'rag',.001)
        b.box((x,y+i*(d*.5+.001),z+h*.6),(.35*w,.005,.34*h),'paper',.001)
        b.box((x,y+i*(d*.5+.004),z+h*.715),(.29*w,.002,.033*h),'red')
        for k in range(4 if h>.15 else 0):
            b.box((x-.09*w+k*.06*w,y+i*(d*.5+.005),z+h*.54),(.013,.002,.077*h),'iron')

def freight(par):
    b=Batch()
    b.rod((-.74,-.51,.354),(-.74,.51,.354),.029,'iron',12)
    for j in D:
        b.rod((-.74,j*.324,.35),(-1.252,j*.325,.522),.024,'marine')
        b.rod((-.74,j*.324,.35),(-.405,j*.325,.522),.024,'marine')
        b.box((-.854,j*.29,.502),(1.085,.054,.08),'ink',.005)
    crate(b,(-.86,0,.54),1.07,.83,.32,'marine')
    for j in D:
        for k in D:
            b.box((-.86+j*.521,.413*k,.703),(.041,.041,.34),'iron',.004)
    for k in range(N_CARTONS):
        parcel(b,(-1.093+.012*(k//2),.169*(-1)**k,.56+.286*(k//2)),.445,.323,.278,'oak' if k==3 else 'cane')
    for j in D:
        wicker(b,(-.624,.171*j,.562),(.183,.157,.405),24,12,'ash')
    delivery_load(par)
    b.emit('freight bed',par)

# Recent purchases carried home in the front basket
def evening_paper(par):
    # The roll has a hollow core. Rules, groups of lead type and the
    # two brush characters follow the cylinder, including its wavy edge.
    rng=random.Random(309)
    b=Batch()
    def cyl(x,z,d=0):
        t=x/.036-1.4
        r=.036+d+.0015*cos(3*t+5*z)+.001*cos(6*t+12*z)
        return V((r*cos(t),r*sin(t),z+.0025*sin(3*t)*z/.344))
    rows=[]
    for k in range(7):
        t=k/6
        rows.append([cyl(.098-i*.2262/40,.347*t) for i in range(41)])
    b.loft(rows,'paper',wrap=False)
    b.path(rows[-1],.0011,'rag',4)
    for k in range(4):
        radius=.032-k*.0046
        b.turn((0,0,.346-k*.004),Z,[(-.066,radius),(.002,radius),(.002,radius-.002),(-.013,radius-.003)],['rag','dry cotton','sacking'],25,False)
    def bar(u,v,w,h,c,dr=.00085):
        n=max(1,round(w/.011))
        b.loft([[cyl(u+w*j/n,v+z,dr) for z in [0,h]] for j in range(n+1)],c,wrap=False)
    for z in [.337,.302,.297]:bar(-.078,z,.169,.0025,'madder')
    glyph=Batch()
    text(glyph,'\u665a\u62a5',(0,0,.319),.067,.029,'madder',.051)  # Evening newspaper
    b.add([cyl(x,z,.0018) for x,y,z in glyph.v],glyph.f,'madder')
    for j in range(-4,6):
        u=-.002+.016*j
        if j not in [-2,-1,0,1,2]:
            for i in range(6):
                bar(u,.308+.004*i,.012,.0017,'stamp')
        for k in range(18):
            z=.286-k*.0048
            if -2<=j<=-1 and 4<=k<11:continue
            bar(u,z,rng.uniform(.006,.014),rng.uniform(.0016,.0033),'ink' if k>1 else 'stamp')
    bar(-.035,.236,.029,.033,'stamp')
    for i in range(16):
        bar(-.033+.008*(i%3),rng.uniform(.239,.263),.008,.003,'rag',.0019)
    # Old rubber band holds the fold
    for k in range(2):
        b.path([cyl(i*.2262/32,.256+.006*cos(.16*i+k)+.005*k,.0019) for i in range(32)],.002,'tobacco',5,loop=True)
    b.emit('evening paper',par,(.751,-.070,.901),(.059,.064,-.148))

def basket_repairs(b,par):
    # The bottom left has an old lashing, the broken corner is stitched in brass.
    rng=random.Random(4178)
    for j in [26,31,34,38,41]:
        a=tau*j/44
        p0=rectangle(.681,0,1.113,.171,.194,a,.46)
        p1=rectangle(.681,0,1.113,.171,.194,a+.05,.46)
        u=(p1-p0).normalized()
        v=Z.cross(u)
        b.path([p0+.0075*u*(k/8-2)+v*.006*cos(t)+Z*.006*sin(t) for k,t in enumerate([k*tau/8 for k in range(32)])],.00197,'brass' if j>32 else 'cane',5)
        if j==38:
            b.path([p0,p0+.007*u-.013*Z,p0+.019*u-.029*Z,p0+.021*u-.036*Z],.002,'brass',5)
    # Two tangerines in the open canvas bag
    for x,y,z,r in [(.683,-.094,1.099,.04),(.572,-.076,1.108,.039)]:
        b.ball((x,y,z),(r,r,.9*r),'peel',13,8)
        b.ball((x,y,z+.9*r),(.011,.009,.004),'sprout',7,4)
        b.rod((x,y,z+.9*r),(x+.006,y-.003,z+r),.002,'oak',5)
    # Worn oblique patches of red paint and brazing on wire rim
    for k in range(26):
        a=rng.uniform(3.81,6.15)
        u=rng.choice([.058,.45,.889])
        t=rng.uniform(.027,.209)
        b.path([rectangle(.681,0,.875+u*.238,.128+.043*u,.143+.051*u,a+t*j/5,.46) for j in range(6)],.0031,'rust' if k%3 else 'tin',4)
    # Droplet collecting on the basket's edge
    for i in range(6):
        p=rectangle(.681,0,.875,.128,.143,4.68+.166*i,.46)
        b.ball(p-.004*Z,(.0036,.0035,.0067),'rain',6,4)
    # Short tied red lucky cord and aged brass twin keys on the corner
    p=rectangle(.681,0,1.113,.171,.194,3.81,.46)
    b.path([p,p-.016*Y-.017*Z,p+.013*Y-.044*Z,p+.014*Y,p+.005*Z,p-.014*Y-.017*Z],.004,'red',6,3)
    a=Batch()
    a.path([(0,0,0),(-.018,-.006,-.041),(.004,-.012,-.074),(.016,-.007,-.041),(0,0,0)],.0036,'crimson',6,3)
    a.path(arc(.004,-.011,-.084,.014,0,343,21),.002,'nickel',5,loop=True)
    for j in D:
        u=V((.003+j*.003,-.011+j*.004,-.096))
        d=V((j*.327,0,-1))
        a.turn(u,Y,[(-.002,.014),(.002,.014),(.002,.007),(-.002,.007)],'brass' if j<0 else 'tin',12,False,True)
        a.rod(u+d*.012,u+d*.057,.0048,'brass' if j<0 else 'tin',5)
        for t in [.041,.048,.056]:
            e=u+t*d
            a.rod(e,e+X*j*.011,.0039,'brass' if j<0 else 'tin',4)
    o=a.emit('keys on cotton cord',par,p-.016*Y-.017*Z)
    for f in range(-4,126,3):
        g=.7*math.exp(-((f-39)/9)**2)+math.exp(-((f-103)/11)**2)
        o.rotation_euler=(-.139-.064*sin(f*.21)-.18*g,.135+.17*cos(f*.182)-.19*g,.13+.24*sin(f*.095))
        o.keyframe_insert('rotation_euler',frame=f)

def saddlebag(par):
    # A tool pouch sewn from an old school satchel, looped round the frame pump
    b=Batch()
    for i in range(2):
        x=-.091+i*.164
        z=.816+.017*i
        b.path([(x,-.024,.701),(x,-.021,z-.013),(x,-.021,z+.05),(x,.002,z+.064),(x,.02,z+.053),(x,.021,.718)],.009,'hide',7,3)
        b.rod((x,-.024,z+.03),(x,-.033,z+.03),.006,'brass',7)
    rows=[]
    for z,x,w,h in [(.556,-.097,.01,.013),(.571,-.089,.028,.032),(.651,-.055,.08,.043),(.72,-.001,.156,.051),(.76,0,.163,.048),(.774,0,.155,.033)]:
        rows.append([rectangle(x,0,z,w,h,tau*k/24,.44) for k in range(24)])
    b.loft(rows,'hide',True)
    for row in rows[1:-1]:
        b.path(row,.002,'tobacco',4,loop=True)
    flap=[]
    for k in range(12):
        v=k/11
        flap.append([V((.147*u,-.055+.009*abs(u)**4+.008*cos(v*5)*v,.769-.052*v+.027*u*u*v+.013*u)) for u in [j/7 for j in range(-7,8)]])
    sheet(b,flap,'tobacco','sacking',.0022)
    for k in range(0,14,2):
        a,d=flap[-2][k:k+2]
        b.rod(a-.002*Y,d-.002*Y,.0013,'flax',4,cap=False)
    for x in [-.091,.066]:
        b.box((x,-.058,.73),(.022,.008,.097),'hide',.003)
        b.box((x,-.064,.712),(.033,.008,.026),'brass',.002)
        b.box((x,-.069,.713),(.021,.004,.017),'shadow',.001)
        b.rod((x,-.069,.709),(x,-.069,.725),.0025,'brass')
        b.rod((x,-.058,.749),(x,-.067,.749),.005,'wire')
    b.emit('patched frame pouch',par)


def load(par,i):
    if i==1:panniers(par)
    elif i==3:freight(par)
    else:
        b=Batch()
        if i==0:
            wirebasket(b)
            evening_paper(par)
            basket_repairs(b,par)
            saddlebag(par.parent)
            flask(par)
            greens(par)
            shopper(par)
        else:
            wicker(b,(.661,0,.779),(.167,.218,.241),32,14)
            for j in D:
                b.path([(.55,.065*j,.354),(.64,.134*j,.772),(.698,.104*j,.781)],.006,'tin')
                rope(b,[(.53,.118*j,.978),(.37,.079*j,1.069),(.39,.123*j,1.082),(.528,.167*j,.928)],.004,'rag')
        b.emit('front basket',par)


# Independent assemblies on the apron
def truing(par):
    mount=link('stand',None,(-.288,-.013,TABLE),(0,0,.298),par)
    b=Batch()
    b.box((0,0,.024),(.323,.293,.048),'ink',.007)
    b.box((0,0,.057),(.273,.262,.034),'marine',.005)
    for i in D:
        for j in D:
            b.rod((i*.123,j*.109,.061),(i*.123,j*.109,.091),.012,'tin',6)
        b.path([(.094,.083*i,.06),(.052,.085*i,.111),(0,.081*i,.262),(0,.059*i,.507),(0,.054*i,.598)],.0163,'marine',10,4)
        b.rod((-.103,.081*i,.06),(0,.082*i,.313),.008,'tin')
        b.rod((0,.081*i,.223),(0,.052*i,.59),.0085,'wire',10)
        b.box((0,.053*i,.61),(.047,.017,.082),'iron',.004)
        b.rod((0,.075*i,.625),(0,.094*i,.625),.018,'nickel',6)
        b.rod((0,.088*i,.615),(0,.094*i,.676),.006,'iron')
        # Horizontal measuring trammel
        b.box((.01,.08*i,.30),(.137,.024,.033),'tin',.003)
        b.rod((.051,.022*i,.30),(.051,.147*i,.30),.005,'wire')
        b.rod((.051,.126*i,.30),(.051,.159*i,.30),.016,'red',10)
        b.rod((.051,.022*i,.30),(.051,.029*i,.30),.011,'iron')
    b.emit('truing fork',mount)
    o=wheel(mount,(0,0,.625),.357,4,True)
    # An asymmetrical chalk stroke, solder spot and spoke key tag read the spin
    b=Batch()
    for i in D:
        b.path(arc(0,.021*i,0,.336,22,65,16),.0034,'rag',5)
        b.path(arc(0,.021*i,0,.335,70,75,5),.0042,'ivory',5)
        b.path(arc(0,.021*i,0,.332,225,238,6),.0021,'paper',4)
    b.box((-.228,0,0),(.034,.019,.094),'ochre',.005)
    b.box((-.228,-.011,0),(.024,.005,.081),'paper',.002)
    b.box((-.228,-.014,.026),(.025,.002,.009),'red')
    for z in [.018,.005,-.028]:
        b.box((-.228,-.014,z),(.022,.001,.002),'madder')
    # chalk-white tape is the rotation cue, visible through the grille
    for j in D:
        b.path(arc(0,j*.021,0,.337,106,127,11),.005,'chalk',5)
        b.path(arc(0,j*.021,0,.337,130,133,4),.005,'ivory',5)
    text(b,'2',(-.228,-.015,-.01),.016,.019,'stamp',.085)
    b.emit('chalk and tag',o)

def tin(b,p,r,h,c,opened=False):
    x,y,z=p
    b.turn(p,Z,[(0,r-.004),(.002,r+.002),(.006,r+.002),(.009,r),(h-.006,r),(h-.005,r+.002),(h,r+.002),(h+.001,r-.001),(h-.004,r-.004),(.009,r-.004)],['tin','wire','tin',c,'iron','wire','nickel','tin','iron'],18)
    b.turn(p,Z,[(h*.27,r+.0006),(h*.3,r+.0006),(h*.72,r+.0006),(h*.76,r+.0006)],['red','paper','red'],18,False)
    if not opened:
        b.turn(p,Z,[(h,r+.001),(h+.005,r+.002),(h+.013,r+.001),(h+.015,r-.006),(h+.012,r-.007)],['tin',c,'tin','wire'],18)
    else:b.rod((x,y,z+.006),(x,y,z+.013),r-.003,'shadow',16)

def tool(b,a,v,t):
    # tool points from tail to working end
    v=V(v)
    a=V(a)
    p=a+v
    u=v.normalized()
    j=u.cross(Y if abs(u.z)>.62 else Z).normalized()
    k=u.cross(j)
    if t%5==0:
        b.rod(a,p,.007,'tin',7)
        b.rod(a+.008*u,a+.097*u,.015,'oak',10,.013)
        b.rod(p+.048*j,p-.061*j,.017,'iron',8,.012)
        b.rod(p-.056*j,p-.067*j,.015,'tin',8)
    elif t%5==1:
        b.rod(a,p,.008,'nickel',8)
        for q,d in [(p,u),(a,-u)]:
            b.path([q+j*.014+d*.022,q+j*.021+d*.004,q+j*.015-d*.007,q-d*.014,q-j*.017-d*.009,q-j*.02+d*.012,q-j*.015+d*.025],.0058,'tin',6)
    elif t%5==2:
        for side in D:
            b.path([a+.029*side*j,a+.022*j*side+v*.35,a+.009*j*side+v*.62],.01,'red' if t%2 else 'ink',7,3)
            b.path([a+.01*side*j+v*.59,a+v*.76,p-j*.008*side],.007,'iron',7)
        b.rod(a+v*.76+k*.014,a+v*.76-k*.014,.011,'tin',10)
    else:
        b.rod(a,p,.004,'nickel')
        b.turn(a,u,[(0,.01),(.004,.016),(.02,.018),(.073,.014),(.084,.018),(.096,.014),(.10,.007)],R.choice(['ochre','red','hide','marine']),9)
        b.rod(p-.028*u,p,.006,'iron',6,.002)

def oiler(b,p):
    b.turn(p,Z,[(0,.055),(.013,.061),(.078,.056),(.101,.027),(.122,.026),(.124,.011)],['iron','red','red','tin','iron'],15)
    b.path([V(p)+V(v) for v in [(0,0,.115),(.014,0,.179),(.086,0,.228),(.127,0,.232)]],.006,'brass',7,4)
    b.path([V(p)+V(v) for v in [(0,0,.121),(-.07,0,.12),(-.095,0,.058),(-.055,0,.024)]],.007,'iron',6,4)

def patch_kit(b,p):
    x,y,z=p
    b.box((x,y,z+.011),(.19,.114,.021),'red',.003)
    b.box((x,y,z+.023),(.178,.102,.005),'iron',.002)
    b.box((x,y+.114,z+.006),(.188,.111,.012),'red',.003)
    b.box((x,y+.114,z+.012),(.174,.101,.003),'paper')
    for j in range(4):
        a=x-.064+j*.042
        b.rod((a,y-.01,z+.023),(a,y-.01,z+.028),.02,'ochre',11)
        b.rod((a,y-.01,z+.028),(a,y-.01,z+.03),.016,'gum',11)
    b.rod((x-.078,y+.026,z+.038),(x+.027,y+.029,z+.038),.011,'ivory',10,.017)
    b.rod((x+.026,y+.029,z+.038),(x+.045,y+.029,z+.038),.007,'red')
    for j in range(N_PACK):
        q=V((x+R.uniform(-.014,.014),y+.116+R.uniform(-.019,.019),z+.017+j*.006))
        angle=R.uniform(-.42,.35)
        b.box(q,(.105,.068,.006),R.choice(['paper','rag','rush']),.001,angle)
        b.box(q+.0033*Z,(.074,.031,.001),'red',0,angle)
        b.box(q+.004*Z,(.058,.021,.001),'paper',0,angle)

def pump(par,p,a,c):
    mount=link('pump',None,p,(0,0,a),par)
    b=Batch()
    b.box((0,0,.011),(.288,.091,.024),'iron',.004)
    for j in D:
        for k in range(5):
            b.box((j*(.066+k*.017),0,.025),(.007,.087,.004),'gum')
    b.turn((0,0,.02),Z,[(0,.046),(.043,.042),(.057,.031),(.078,.027),(.085,.027),(.484,.025),(.49,.031),(.518,.029),(.523,.011),(.641,.011)],['iron','tin','iron','nickel',c,'tin','iron','tin','nickel'],14)
    for h in [.31,.427,.465,.478]:
        b.rod((0,0,h),(0,0,h+.005),.0268,'ivory',14)
    b.box((0,-.026,.371),(.03,.004,.084),'paper',.002)
    b.box((0,-.029,.371),(.017,.003,.064),'red')
    b.turn((0,0,.676),X,[(-.16,.012),(-.154,.024),(-.121,.024),(-.055,.018),(.055,.018),(.121,.024),(.154,.024),(.16,.012)],'oak',13)
    b.rod((0,0,.644),(0,0,.695),.022,'tin',10)
    b.path([(.03,0,.045),(.079,0,.079),(.114,-.012,.368),(.14,-.041,.569),(.095,0,.703),(.062,.08,.66),(.115,.094,.354),(.18,.064,.211)],.007,'gum',7,4)
    b.rod((.18,.064,.213),(.201,.052,.171),.013,'brass')
    b.emit('floor pump',mount)
    if c=='red':gauge(mount)

def drawers(b):
    b.box((0,.026,.51),(1.40,.426,.228),'shadow',.003)
    for i in range(4):
        x=-.525+.35*i
        off=[.014,.185,.096,.29][i]
        y=-.194-off
        b.box((x,y,.51),(.342,.027,.194),['oak','marine','ash','oak'][i],.004)
        b.box((x,y-.021,.524),(.081,.019,.044),'brass',.003)
        b.box((x,y-.033,.522),(.066,.005,.026),'rag',.001)
        b.path([(x-.053,y-.012,.48),(x-.053,y-.032,.458),(x+.051,y-.032,.458),(x+.051,y-.012,.48)],.007,'iron',7)
        for j in D:
            b.box((x+j*.15,y+off*.5,.481),(.022,off,.126),'oak',.002)
        b.box((x,y+off*.5,.421),(.309,off,.026),'oak',.002)
        for k in range(round(off*30)):
            q=(x+R.uniform(-.103,.103),y+R.uniform(.03,off),.444+k*.014)
            b.box(q,(.102,.055,.037),R.choice(['gum','paper','red','rust','rag']),.004,R.uniform(-.41,.41))

def rag(par,p,w,H,c,a,t):
    b=Batch()
    rows=[]
    for i in range(26):
        v=i/25
        y=max(0,.187-v*.50)
        z=-max(0,(v-.374)/.626)*H
        row=[]
        for k in range(21):
            u=k/20
            pleat=.013*sin((19+1.15*t)*u+v*(2+t*.48)+t)+.006*cos((42+t*1.75)*u+v*7+t)
            u=.5+(u-.5)*(1+.19*v*cos(t+2*v))+.21*sin(t)*v*v
            row.append(V((w*(u-.5)+.015*sin(v*6+u*3),y-.015+min(1,abs(z)*14)*(pleat-.036),z+.018+pleat+.03*v*sin(u*5+t))))
        rows.append(row)
    sheet(b,rows,c,'ash',.0026)
    stitch=['madder','indigo','petrol'][t%3]
    b.path(rows[-3],.0028,stitch,5)
    b.path(rows[-4],.0011,stitch,5)
    rng=random.Random(SEED_RAG+t)
    for i,p0 in enumerate(rows[-1]):
        length=rng.uniform(.003,.023)
        b.path([p0,p0+V((.002,-.002,-length*.52)),p0+V((rng.uniform(-.005,.006),-.003,-length))],.0013,'flax' if i%3 else 'rag',4)
    for i in [2,18]:
        b.path([r[i] for r in rows],.00163,stitch,5)
    for k in (5,9,14):
        b.path([r[k] for r in rows],.00091,'canvas',4)
    obj=b.emit('oily wiping rag',par,p,(0,0,a))
    flutter(obj,-H,0,.065,-.041,.032,t)

def bench():
    par=group('repair bench',*BENCH)
    b=Batch()
    for i in range(4):
        b.box((0,(i-1.5)*.139,TABLE-.026),(1.601+R.random()*.016,.136,.052),['oak','ash','oak','ash'][i],.003)
    for j in D:
        for k in D:
            b.box((j*.666,k*.191,.313),(.08,.078,.63),'oak',.005)
            b.box((j*.666,k*.191,.058),(.084,.083,.083),'iron',.004)
            b.rod((j*.666,k*.234,.556),(j*.666,k*.242,.556),.012,'tin',6)
            b.rod((j*.665,k*.222,TABLE-.004),(j*.665,k*.222,TABLE+.001),.006,'iron',6)
        b.box((j*.672,0,.178),(.043,.473,.06),'marine',.003)
        b.box((0,j*.206,.143),(1.323,.021,.085),'ash',.003)
    b.box((0,0,.206),(1.371,.356,.037),'oak',.003)
    drawers(b)
    for j in range(N_TINS//4):
        for k in range(4):
            q=(-.46+.121*k+.007*sin(2*j+k),-.116+.115*j,.224)
            tin(b,q,.048,.113,R.choice(['marine','red','mint','ink']),True)
    # Rusted tool can and bundle of nut drivers
    for j,(x,y) in enumerate([(-.654,.092),(.551,.141)]):
        tin(b,(x,y,TABLE),.078,.154,'red' if j==0 else 'marine',True)
        for i in range((N_TOOLS-5)//2):
            a=tau*i/6+.32*j
            tool(b,(x+.023*cos(a),y+.023*sin(a),TABLE+.019),(.081*cos(a),.081*sin(a),R.uniform(.246,.343)),i+j*6)
    oiler(b,(.684,-.12,TABLE))
    patch_kit(b,(.413,-.134,TABLE))
    for j in range(3):
        tool(b,(.022+.109*j,.211+.026*sin(4*j),TABLE+.014),[(.073,-.181,.003),(.115,-.196,-.005),(.142,-.115,-.006)][j],j+12)
    tool(b,(.42,-.543,.006),(.223,.055,.002),1)
    tool(b,(.717,-.497,.017),(-.053,.267,0),4)
    for j in range(N_HUBS-6):
        q=(.075+(j%6)*.094,-.052+.03*sin(6*j),.248)
        hub(b,q,'nickel' if j%3 else 'iron')
    table_wear(b)
    b.emit('mender table and tools',par)
    truing(par)
    vise(par)
    rag(par,(-.561,-.275,TABLE),.226,.291,'rag',-.03,2)
    rag(par,(.042,-.28,TABLE),.117,.217,'rag',.01,8)
    for layout in [((.893,-.539,0),.324,'red'),((-1.023,-.389,0),-.23,'marine')][:N_PUMPS]:
        pump(par,*layout)


# Tyre rack
# ----------------------------------------------------------------
def stock_tag(par,p,i):
    b=Batch()
    h=R.uniform(.078,.106)
    color=['paper','red','rag','ochre','paper'][i%5]
    b.path([(-.004,0,0),(-.013,0,-.043),(0,0,-.061),(.014,0,-.041),(.006,0,.001)],.0019,'rag',5)
    b.box((0,0,-.05-h*.5),(.064,.004,h),color,.001)
    b.rod((0,-.003,-.058),(0,.004,-.058),.005,'brass',8)
    b.rod((0,-.005,-.058),(0,.006,-.058),.003,'shadow',8)
    for j in D:
        b.box((0,j*.0024,-.076),(.059,.002,.006),'ivory' if color=='red' else 'red')
        text(b,'28' if i>3 else '26',(0,j*.0039,-.098),.047,.029,'text' if color!='red' else 'paper',.076,-j)
        if h>.095:b.box((0,j*.0023,-.121),(.044,.002,.003),'iron')
    ob=b.emit('stock tag',par,p,(.13,0,R.uniform(.04,1.43)))
    for f in range(-3,127,3):
        gust=math.exp(-((f-34+i*1.2)/12)**2)+math.exp(-((f-101+i*.76)/10)**2)
        ob.rotation_euler.y=-.34*gust+.098*sin(i+f*.29)
        ob.rotation_euler.z=i*.75+.41*sin(f*.142+.36*i)+gust*.85
        ob.rotation_euler.x=-.25-.17*sin(i*.5+f*.17)-.23*gust
        ob.keyframe_insert('rotation_euler',frame=f)

def remnant(b,r,i,angle,j):
    # Printed kraft around the tyre, paper ends left long and roughly torn
    rng=random.Random(207+17*i+j)
    paper=R.choice(['paper','cane','rag','rush'])
    if i==8:paper='flax'
    dye=['madder','ink','petrol','crimson','ink','indigo','madder','ink','madder'][i]
    width=[.594,0,.396,.742,0,.228,.475,0,.665][i]*(1-.28*j)
    def around(u,v,dr=.0):
        a=angle+pi*j+width*u+.022*sin(v+i)
        h=.0269+dr+.00072*cos(3*v+22*u)+.00094*cos(v-5*u)
        return V(((r+h*cos(v))*cos(a),h*sin(v),(r+h*cos(v))*sin(a)))
    rows=[]
    for k in range(15):
        row=[]
        for l in range(14):
            t=k/14
            if k in (0,14):t+=rng.uniform(-.045,.044)
            row.append(around(t,tau*l/14))
        rows.append(row)
    b.loft(rows,paper)
    for k in [1,3,12] if width>.35 else [2,12]:
        b.path(rows[k],.0025,dye,5,loop=True)
    if width>.36:
        # Tiny printed size within two diamond-ended cartouches
        for q in [-pi*.5,0]:
            b.loft([[around(u,v+q,.00165) for v in (-.57,-.29,0,.29,.57)] for u in (.28,.405,.55,.7,.81)],dye,wrap=False)
            ink=Batch()
            text(ink,'26' if i<4 else '28',(0,0,0),.046,.020,'ivory',.083)
            b.add([around(.545+x/(r*width),q-z/.027,.00273) for x,y,z in ink.v],ink.f,'ivory')
            for u in [.335,.746]:
                b.add([around(u+du,q+dv,.0028) for du,dv in ((-.028,0),(0,.174),(.025,0),(0,-.174))],[(0,1,2,3)],'rush')
    return rows

def torn_label(par,edge):
    # Loose corner at the outside of the nearest tyre, clear of the rest
    b=Batch()
    rows=[]
    for k in range(17):
        t=k/16
        row=[]
        for l in range(6):
            q=l/5
            p=V(edge[10+l if l<4 else l-4])
            p+=V((-.079*t-.025*sin(5*t)-.009*q*sin(8*t),-.046*t+.007*sin(10*t+q*4)*t,-.195*t+.034*sin(3*t)+.006*sin(8*q)*t**5))
            row.append(p)
        rows.append(row)
    b.loft(rows,['flax']*3+['madder','flax','flax','flax','flax','flax','flax','flax','flax','madder','flax','madder','flax'],wrap=False)
    for k in [0,5]:
        b.path([row[k] for row in rows],.00114,'paper',4)
    b.path(rows[-1],.0014,'sacking',4)
    o=b.emit('loose tyre wrapping',par)
    flutter(o,rows[-1][2].z, min(p.z for p in rows[0]),.059,-.051,.075,3)

def rack_cables(par):
    # Coil of new outer sheaths, one still with the inner cable
    b=Batch()
    b.turn((.585,0,1.853),Z,[(-.021,.029),(-.016,.032),(.014,.032),(.019,.029)],'tin',12)
    b.path([(.586,0,1.852),(.65,-.021,1.852),(.713,-.068,1.848),(.728,-.167,1.837),(.731,-.187,1.872)],.007,'iron',7,3)
    b.rod((.621,-.012,1.85),(.642,-.019,1.851),.012,'brass',6)
    for j in range(3):
        z=1.808+j*.028
        b.rod((.585,0,z),(.585,0,z+.007),.0267,'red' if j==0 else 'flax',12)
    b.emit('side hook',par)
    for i,(r,m) in enumerate([(.123,'tar'),(.098,'crimson'),(.115,'stamp')]):
        b=Batch()
        start=.45+2.61*i
        pts=[]
        for k in range(103):
            t=start+tau*k/43
            d=r+.005*sin(3*t+i)+.004*sin(t*2)
            pts.append(V((d*cos(t),.009*(k/43-1.15)+.004*sin(4*t),d*sin(t)-r)))
        b.path(pts,.0057,m,6)
        for q,off in [(0,1),(-1,-2)]:
            p=pts[q]
            v=(p-pts[off]).normalized()
            b.rod(p,p+v*.022,.007,'nickel',9)
            b.rod(p+v*.022,p+v*.029,.006,'brass',8)
            if i==1 and q==0:
                b.path([p+v*.021,p+v*.063,p+v*.094-Z*.043,p+v*.103-Z*.118],.0019,'wire',5,4)
                b.rod(p+v*.103-Z*.115,p+v*.103-Z*.131,.0051,'brass',8)
        for angle in [1.574,4.4+i*.31]:
            d=r+.005*sin(3*angle+i)+.004*sin(angle*2)
            p=V((d*cos(angle),.004*sin(4*angle),d*sin(angle)-r))
            v=V((-sin(angle),0,cos(angle)))
            b.rod(p-v*.012,p+v*.012,.017,'paper' if i!=1 else 'gum',10)
            b.rod(p-v*.008,p-v*.003,.018,'red' if i!=1 else 'tin',10)
        o=b.emit('wound brake cable',par,(.718,-.097-.031*i,1.856),(.046,0,.43-.09*i))
        for f in range(-2,126,3):
            gust=math.exp(-((f-35-i)/11)**2)+.84*math.exp(-((f-99-i)/9)**2)
            o.rotation_euler.y=-.068*gust+.045*sin(.178*f+i*.22)
            o.rotation_euler.z=.44-.092*i+.069*cos(.113*f+i*.34)+.12*gust
            o.keyframe_insert('rotation_euler',frame=f)


def spare_tyre(par,p,a,r,i):
    b=Batch()
    def pt(t,y=0,rr=r):return V((rr*cos(t),y,rr*sin(t)))
    n=68
    c=['tar','gum','tar','gum','tar','tar','gum','tar','gum'][i]
    profile=[(-.011,r-.018),(-.021,r-.007),(-.021,r+.005),(-.016,r+.016),(-.009,r+.021),(0,r+.023),(.013,r+.018),(.021,r+.004),(.019,r-.011),(.009,r-.019),(-.009,r-.019)]
    side=['tar','gum','tobacco','sole','gum','tar','oak','gum','sacking'][i]
    b.turn((0,0,0),Y,profile,[side,side,c,'tar','gum',c,c,side,c,'iron',c],n,False,True)
    for j in D:
        b.path([pt(tau*k/n,.02*j,r+.008) for k in range(n)],.0018,'ash' if i in [2,5] else 'gum',4,loop=True)
    # paper wrapped lengths around tyre with rubber showing through
    if i not in [1,4,7]:
        angle=R.uniform(2.87,5.85)
        if i==8:angle=2.38
        if i==6:angle=3.564
        if i==3:angle=2.815
        for j in (0,1):
            rows=remnant(b,r,i,angle,j)
            if i==8 and not j:edge=rows[-1]
    if i in [0,3,4,6,7,8]:tread(b,r+.023,i,True)
    # A little independent torsion and wind around the hook, keeping the tops seated.
    top=link('tyre hook pivot',None,V(p)+Z*r,(0,0,a),par)
    ob=b.emit('spare tyre',top,(0,0,-r))
    if i==8:torn_label(ob,edge)
    for f in range(-4,128,4):
        g=math.exp(-((f-39+.32*i)/12)**2)+.79*math.exp(-((f-101-.17*i)/11)**2)
        top.rotation_euler.z=a+(.024 if i not in (3,8) else .059)*sin(f*.125+.52*i)+.042*g
        top.rotation_euler.y=.013*cos(.152*f+.23*i)+.021*g
        top.rotation_euler.x=-.016*g+.007*sin(f*.17+.17*i)
        top.keyframe_insert('rotation_euler',frame=f)
    stock_tag(ob,pt(-1.571+.129*sin(1.7*i)-(.121 if i==8 else 0),-.018,r-.014),i)

def hook(b,x,z):
    b.path([(x,.01,z-.026),(x,.018,z+.021),(x,-.007,z+.047),(x,-.046,z+.032),(x,-.045,z-.109),(x,-.059,z-.138),(x,-.102,z-.132),(x,-.115,z-.092)],.006,'wire',7,3)

def rack():
    par=group('tyre stock',*STOCK)
    b=Batch()
    for j in D:
        x=j*.585
        b.box((x,0,.022),(.089,.621,.044),'iron',.005)
        b.rod((x,0,.034),(x,0,2.311),.024,'marine',12)
        b.rod((x,0,2.281),(x,0,2.345),.028,'tin',12)
        for k in D:
            b.rod((x,k*.262,.029),(x,0,.462),.012,'iron')
            b.box((x,.237*k,.041),(.091,.062,.015),'gum',.001)
        b.rod((x,0,1.986),(x-j*.224,0,2.248),.014,'iron')
    for z in [.189,.736,1.277,2.234]:
        b.rod((-.646,0,z),(.646,0,z),.021,'tin',12)
        for j in D:
            b.rod((j*.556,0,z),(j*.611,0,z),.029,'iron',10)
            b.rod((j*.584,-.023,z),(j*.584,-.033,z),.009,'wire',6)
    for z in [.211,.759]:
        b.box((0,0,z),(1.124,.442,.03),'oak',.003)
        for j in D:
            b.rod((j*.549,-.21,z-.007),(j*.549,.218,z-.007),.012,'iron',8)
    for i in range(min(N_HOOKS,N_TYRES)):
        x=[-.426,-.333,-.243,-.168,.143,.218,.308,.421,.494][i]
        hook(b,x,2.234)
        r=[.312,.303,.306,.299,.328,.324,.321,.336,.336][i]
        spare_tyre(par,(x,-.079,2.12-r),[1.41,1.39,1.41,1.375,1.16,1.19,1.214,1.25,1.297][i],r,i)
    rack_cables(par)
    cable_card(par)
    # lower shelf with dry patch stock
    wicker(b,(.245,0,.774),(.242,.18,.199),32,11,'ash')
    used_parts(par)
    rack_envelopes(par)
    shelf_packs(par)
    dropped_tubes(par)
    b.emit('rack and supplies',par)
    for i,(x,y,z,w,d,h,a) in enumerate([
       (-.279,-.014,.226,.457,.348,.285,.072),(.227,-.034,.226,.437,.407,.329,-.056),(.39,-.617,0,.44,.326,.269,.323)][:N_CRATES]):
        b=Batch()
        crate(b,(0,0,0),w,d,h,'mint' if i==1 else 'ash')
        crate_age(b,w,d,h,i)
        b.emit('empty crate',par,(x,y,z),(0,0,a))
    rag(par,(-.318,-.227,.772),.217,.238,'rag',.08,5)
    rag(par,(.395,-.779,.271),.169,.216,'rag',.34,7)
    # A used bare wheel leans on the side of the rack
    o=wheel(par,(-.093,-.355,.3139),.356,6,False,True)
    o.rotation_euler=(-.211,0,.041)



# Local surface wear
# ----------------------------------------------------------------
def worn(m,kind):
    """Centimetre irregularities interrupt reflections. Flecked plating and used wood."""
    nt=m.node_tree
    ns=nt.nodes
    ln=nt.links.new
    bs=craft.principled(m)
    coord=ns.new('ShaderNodeTexCoord').outputs['Object']
    ink=bs.inputs['Base Color'].links[0].from_socket
    gloss=bs.inputs['Roughness'].links[0].from_socket
    def noise(scale,stretch=(1,1,1),octaves=3,wobble=0):
        mp=ns.new('ShaderNodeVectorMath')
        mp.operation='MULTIPLY'
        ln(coord,mp.inputs[0])
        mp.inputs[1].default_value=stretch
        nd=ns.new('ShaderNodeTexNoise')
        nd.inputs['Scale'].default_value=scale
        nd.inputs['Detail'].default_value=octaves
        nd.inputs['Roughness'].default_value=.638
        nd.inputs['Distortion'].default_value=wobble
        ln(mp.outputs[0],nd.inputs['Vector'])
        return nd.outputs[0]
    def mask(sock,ramp):
        nd=ns.new('ShaderNodeValToRGB')
        ln(sock,nd.inputs[0])
        el=nd.color_ramp.elements
        for i,(t,col) in enumerate(ramp):
            k=el[i] if i<2 else el.new(t)
            k.position=t
            k.color=(*col,1) if isinstance(col,tuple) else (col,col,col,1)
        return nd.outputs[0]
    def mix(a,b,f,mode='MIX'):
        nd=ns.new('ShaderNodeMixRGB')
        nd.blend_type=mode
        for slot,val in zip(nd.inputs,(f,a,b)):
            if isinstance(val,(tuple,float,int)):slot.default_value=val
            else:ln(val,slot)
        return nd.outputs[0]
    def bump(src,depth,strength=.49):
        nd=ns.new('ShaderNodeBump')
        nd.inputs['Distance'].default_value=depth
        nd.inputs['Strength'].default_value=strength
        ln(src,nd.inputs['Height'])
        ln(nd.outputs[0],bs.inputs['Normal'])
    if kind=='wood':
        grain=noise(31,(.19,2.56,4.6),4,1.39)
        long=noise(8,(.68,3.5,2),4)
        dark=mask(grain,[(.29,.34),(.397,.49),(.459,1.31),(.504,.57),(.598,.97),(.625,.62),(.72,.38)])
        ink=mix(ink,dark,.78,'MULTIPLY')
        bleach=mask(long,[(.23,.1),(.51,0),(.543,.012),(.69,.82)])
        ink=mix(ink,(.56,.436,.31,1),bleach)
        gloss=mix(gloss,dark,.32,'MULTIPLY')
        bump(dark,.00095,.43)
    elif kind in ['paint','metal','rack']:
        mat=kind!='metal'
        scuff=noise(29 if mat else 63,(1.4,1.6,.84),4,.34)
        chips=mask(scuff,[(.37,0),(.571,0),(.606,.056),(.636,.82 if mat else .37),(.688,.99)])
        sel=mask(scuff,[(.58,(.60,.52,.39)),(.63,(.34,.22,.107)),(.67,(.092,.045,.023)),(.73,(.19,.083,.045))])
        ink=mix(ink,sel,chips)
        gloss=mix(gloss,(.63,.63,.63,1),chips)
        slash=noise(55,(1.91,1.37,.18),3)
        streak=mask(slash,[(.264,.47),(.535,.95),(.598,.89),(.677,.41)])
        gloss=mix(gloss,streak,.84,'MULTIPLY')
        bump(mix(streak,chips,.79,'SUBTRACT'),.00052 if mat else .00031,.46)
        bs.inputs['Coat Weight'].default_value=.18 if mat else .078
        bs.inputs['Coat Roughness'].default_value=.119
    elif kind in ['rubber','leather']:
        fine=noise(180,(1,1,1),2)
        streak=noise(21,(1,1,.86),4,.41)
        staining=mask(streak,[(.281,.47),(.379,.12),(.407,.005),(.523,0),(.66,.16)])
        ink=mix(ink,(.197,.135,.084,1),staining)
        gloss=mix(gloss,mask(streak,[(.24,1),(.41,.66),(.5,1),(.58,.51),(.72,.87)]),.83,'MULTIPLY')
        bump(fine,.00076,.55)
        if kind=='leather':
            bs.inputs['Coat Weight'].default_value=.238
            bs.inputs['Coat Roughness'].default_value=.142
    elif kind in ['rag','cloth','tarpaulin']:
        fine=noise(133,(.92,1.35,1.37),2)
        bleed=noise(9,(1.23,.93,1.38),5,.6)
        if kind=='rag':
            soil=mask(bleed,[(.295,1),(.407,.86),(.428,.38),(.447,.62),(.49,.08),(.55,0),(.657,.6)])
            ink=mix(ink,(.044,.028,.016,1),soil)
            gloss=mix(gloss,(.16,.16,.16,1),soil)
        else:
            fade=mask(bleed,[(.25,.008),(.502,.042),(.592,.122),(.63,.4),(.76,.6)])
            ink=mix(ink,(.43,.53,.627,1),fade)
        bump(fine,.00082,.48)
        bs.inputs['Sheen Weight'].default_value=.118
    elif kind=='kraft':
        noise1=noise(14,(2,1,1),4,1)
        noise2=noise(95,(2,1,1),3)
        stain=mask(noise1,[(.28,.76),(.364,.431),(.438,0),(.57,.12),(.642,.5)])
        ink=mix(ink,(.157,.088,.034,1),stain)
        bump(noise2,.00054,.32)
    ln(ink,bs.inputs['Base Color'])
    ln(gloss,bs.inputs['Roughness'])

def age_materials():
    for names,kind in [
        ('oak ash','wood'),('iron tin wire nickel brass','metal'),
        ('ink mint claret marine red ochre ivory','paint'),
        ('hide','leather'),('gum tar','rubber'),('rag','rag'),('blue','tarpaulin'),
        ('cane rush paper','kraft')
    ]:
        for name in names.split():worn(M[name],kind)
    paint('dry cotton',(.64,.602,.44),.68)
    paint('petrol',(.038,.127,.107),.34,.28)
    paint('sacking',(.431,.295,.163),.68)
    paint('sole',(.068,.065,.058),.364)
    paint('tobacco',(.298,.118,.041),.27)
    paint('black grease',(.031,.028,.025),.12,.19)
    paint('crimson',(.476,.031,.034),.49)
    paint('madder',(.289,.054,.032),.5)
    paint('stamp',(.074,.113,.137),.56)
    paint('text',(.036,.032,.027),.68)
    paint('chalk',(.622,.624,.532),.72)
    paint('indigo',(.037,.075,.147),.595)
    paint('canvas',(.512,.45,.351),.567)
    paint('flax',(.674,.524,.298),.583)
    worn(M['sacking'],'kraft')
    worn(M['canvas'],'cloth')
    worn(M['indigo'],'cloth')
    worn(M['petrol'],'paint')
    worn(M['sole'],'rubber')


# Brush lettering laid out on a 10-unit square, y reads downward here
GLYPHS={
 '\u665a': [[(.51,1.25),(.61,8.25)],[(.58,1.15),(2.57,1.02),(2.42,7.52),(.67,7.7)],[(.6,4.39),(2.52,4.22)],[(5.35,.25),(4.65,1.8),(3.18,3.43)],[(4.88,1.3),(8.23,1.15),(6.44,3.22)],[(3.78,3.45),(3.97,6.15)],[(3.85,3.35),(9,3.18),(8.76,5.86),(3.97,6.05)],[(6.34,3.23),(6.03,6.28),(4.69,8.45),(2.98,9.74)],[(6.87,5.99),(6.76,9.24),(9.34,9.19),(9.79,7.66)]],
 '\u62a5': [[(.12,2.79),(3.77,2.54)],[(2.22,.19),(2.01,9.59),(.67,8.84)],[(.17,6.81),(3.66,5.1)],[(4.22,1.08),(4.18,9.94)],[(4.25,1.14),(8.91,.91),(8.48,3.25),(7.03,3.07)],[(4.36,4.53),(9.02,4.34),(7.8,7.11),(5.43,9.84)],[(5.59,4.58),(7.22,7.47),(9.76,9.53)]],
 '\u8865': [[(1.5,.3),(2.7,1.7)],[(.35,2.55),(3.93,2.32),(2.41,4.81),(.11,6.85)],[(2.26,4.75),(2.34,9.94)],[(4.68,4.25),(3.17,5.59)],[(2.47,5.29),(4.57,6.92)],[(6.14,.17),(6.11,10)],[(6.31,3.55),(8.4,4.8),(9.8,6.17)]],
 '\u80ce': [[(1.02,.81),(.91,6.77),(.62,8.69),(.03,9.83)],[(.93,.79),(3.74,.57),(3.75,9.54),(2.49,9.33)],[(.98,3.46),(3.6,3.31)],[(.92,6.19),(3.56,5.97)],[(6.8,.13),(5.84,2.27),(4.76,3.99),(9.17,3.5)],[(7.92,1.75),(9.79,4.25)],[(5.32,5.45),(5.57,9.77)],[(5.35,5.58),(9.13,5.41),(9.01,9.69)],[(5.48,9.14),(8.85,8.99)]],
 '2': [[(.39,2.3),(2.44,.55),(6.75,.43),(8.91,2.04),(8.12,4.34),(.9,9.58),(9.64,9.2)]],
 '6': [[(8.52,.46),(4.88,.55),(1.63,3.99),(.91,6.62),(2.52,9.19),(6.21,9.66),(9.2,7.19),(8.02,4.62),(5.66,4.34),(.95,6.18)]],
 '8': [[(5,4.91),(1.32,2.8),(1.9,.89),(5.65,.12),(8.95,1.63),(8.19,3.78),(1.52,6.63),(1.05,8.8),(4.25,9.88),(8.5,9.16),(9.5,7.56),(8.42,6.32),(5,4.91)]],
 '0': [[(5,.43),(1.38,1.12),(.94,7.92),(4.32,9.72),(8.52,8.36),(9.16,2.25),(5,.43)]],
 '1': [[(1.58,2.45),(5.13,.36),(5.3,9.63)],[(1.38,9.68),(8.7,9.42)]],
 '4': [[(7.35,9.82),(7.42,.23),(.49,6.18),(9.68,6.31)]],
 '7': [[(.41,.72),(9.33,.56),(3.44,9.82)]],
 '3': [[(.25,.73),(9.14,.36),(4.44,4.62),(8.46,5.08),(9.27,7.81),(7.37,9.28),(3.47,9.71),(.44,8.23)]],
}

def text(b,s,p,w,h,m,r=.047,flip=1):
    x,y,z=p
    for i,g in enumerate(s):
        for line in GLYPHS[g]:
            ps=[V((x+flip*w*((i+.1+.08*u)/len(s)-.5),y,z+h*(.46-.092*v))) for u,v in line]
            for a,c in zip(ps,ps[1:]):
                q=(c-a).cross(Y).normalized()*.96*h*r
                # Small dry brush taper, slight overrun at the join
                A=a-(c-a)*.044
                B=c+(c-a)*.053
                b.add([A+q,A-q,B-q*.83,B+q*.72],[(0,1,2,3)],m)
def repair_slat(par):
    b=Batch()
    b.path([(.584,0,1.277),(.584,-.226,1.277),(.544,-.247,1.277),(.105,-.247,1.277),(.016,-.208,1.277),(-.043,0,1.277)],.011,"iron",8)
    b.emit("slat rail",par)
    b=Batch()
    # Freely suspended from an old brass split ring
    for j in D:
        b.path([(0,-.024,.008),(.074*j,-.034,-.045),(.153*j,-.025,-.107)],.0036,'flax',6,4)
        b.rod((.155*j,-.029,-.105),(.155*j,-.002,-.105),.008,'brass',9)
    b.box((0,-.012,-.184),(.408,.021,.201),'oak',.004)
    b.box((0,-.0233,-.184),(.396,.003,.191),'flax',.001)
    for j in D:
        b.box((.191*j,-.026,-.184),(.005,.001,.177),'madder')
        b.box((0,-.026,-.184+j*.086),(.385,.001,.005),'madder')
    for j in range(22):
        b.box((R.uniform(-.174,.174),-.0266,R.uniform(-.268,-.112)),(R.uniform(.004,.034),.0008,R.uniform(.0005,.003)),'cane',0,R.uniform(-.011,.011))
    text(b,'\u8865\u80ce',(0,-.0278,-.185),.352,.144,'madder',.054)  # Tire repair
    # A corner held with folded tin. Old paint is scraped off in the direction
    # of the grain, especially where the board drums against the crossbar.
    b.box((-.177,-.028,-.274),(.054,.004,.016),'iron',.001)
    b.box((-.198,-.028,-.261),(.013,.004,.038),'tin',.001)
    b.box((-.205,-.013,-.261),(.003,.029,.038),'iron',.001)
    for i,(x,z) in enumerate([(-.198,-.249),(-.162,-.275),(.181,-.264),(.156,-.104),(-.156,-.104)]):
        b.rod((x,-.031,z),(x,-.022,z),.005 if i<3 else .006,'tin' if i in [1,3] else 'rust',8)
        b.rod((x-.003,-.031,z-.001),(x+.003,-.031,z+.001),.0012,'shadow',4)
    rng=random.Random(SEED_LABEL)
    for i in range(41):
        x=rng.uniform(-.181,.167)
        z=rng.uniform(-.275,-.101)
        w=rng.uniform(.004,.034)
        b.add([(x,-.0283,z),(x+.31*w,-.0283,z+.002),(x+w,-.0283,z+.0021),(x+.47*w,-.0283,z-.001)],[(0,1,2,3)],rng.choice(['sacking','flax','ash']))
    for j in D:
        q=V((.155*j,-.032,-.104))
        b.path([q,q+V((.012,-.004,-.006)),q+V((.002,-.002,-.013)),q-.008*X,q+Z*.002],.0028,'flax',5)
        for i in range(4):
            p=q-Y*.004-X*.006*j
            b.rod(p,p+V((.008*j*cos(i),-.002,-.013-.003*i)),.0013,'flax',4)
    b.path([(0,-.028,-.014),(0,-.028,.009),(0,0,.036),(0,.027,.024),(0,.025,-.015),(0,0,-.029),(0,-.031,-.014)],.0036,'wire',6,3)
    o=b.emit('repair slat',par,(.255,-.247,1.277))
    for f in range(-2,127,4):
        gust=math.exp(-((f-38)/11)**2)+.86*math.exp(-((f-98)/10)**2)
        o.rotation_euler=(-.124+.046*cos(.21*f)-.21*gust,.047-.187*gust+.061*sin(.24*f),.108+.12*sin(.112*f)+.16*gust)
        o.keyframe_insert('rotation_euler',frame=f)

def shelf_packs(par):
    h=.774
    for j in range(4):
        w,d,H,a,m=[(.325,.216,.085,.096,'sacking'),(.269,.228,.069,-.15,'paper'),(.318,.239,.066,-.037,'madder'),(.23,.196,.075,.273,'rush')][j]
        b=Batch()
        parcel(b,(0,0,0),w,d,H,m)
        for i in D:
            # taped folds on the other pair of faces
            x=i*(w*.5+.0006)
            b.add([(x,y,z) for y,z in [(-d*.5,H),(d*.5,H),(0,H*.3),(-d*.5,0),(d*.5,0)]],[(0,1,2),(3,2,4)],'ash' if j!=2 else 'crimson')
            b.box((x+i*.00075,0,H*.51),(.002,.021,H),'flax')
            b.box((x+i*.0018,-.024,H*.55),(.002,d*.28,H*.57),'canvas')
        text(b,'28' if j%2 else '26',(0,-d*.5-.006,H*.548),.074,H*.31,'text',.063)
        b.emit('inner tubes in kraft',par,(-.286+R.uniform(-.057,.038),-.02+R.uniform(-.054,.043),h),(0,0,a))
        h+=H+.005
    # Open old basket with valve envelopes, loose bundled replacement cables
    b=Batch()
    for i in range(7):
        x=.095+i*.048
        c=['paper','madder','ash','petrol','flax','indigo','sacking'][i]
        high=R.uniform(.948,1.037)
        b.box((x,.075,high-.107),(.042,.071,.214),c,.003,R.uniform(-.2,.27))
        b.box((x,.075,high+.001),(.032,.043,.003),'paper')
    for i in range(6):
        rad=.073+.003*sin(i*2)
        y=-.02-.009*i
        b.path(arc(.151,y,.972,rad,0,355,46),.004,'iron' if i<5 else 'wire',6,loop=True)
        b.path([(.151+rad,y,.971),(.216,y-.002,.905),(.236,y,.876)],.003,'tar',5,3)
    for j in D:
        b.rod((.151+rad*j,-.015,.978),(.151+rad*j,-.08,.978),.011,'madder',9)
    b.emit('valve stock',par)
    repair_slat(par)

def dropped_tubes(par):
    # Loose hanging tube on the outside of the rack
    b=Batch()
    b.path([(.586,0,1.279),(.654,0,1.329),(.682,-.063,1.322),(.689,-.072,1.373)],.007,'wire',6,4)
    b.emit('side peg',par)
    for j in range(2):
        b=Batch()
        pts=[(0,0,0),(.056,0,-.034),(.107,.035,-.221),(.092,.049,-.474),(.075,.018,-.665),(.016,-.03,-.762),(-.076,-.065,-.702),(-.082,-.039,-.433),(-.036,-.015,-.226),(-.026,0,-.042),(0,0,0)]
        if j: pts=[(x*.81,y*.91,z*.74) for x,y,z in pts]
        b.path(spline(pts,5)[:-1],.014 if not j else .011,'gum' if j==0 else 'tar',8,loop=True)
        b.rod(pts[4],V(pts[4])-.038*X,.004,'brass')
        b.ball(pts[3],(.019,.017,.025),'rust')
        o=b.emit('used inner tube',par,(.681,-.044-.032*j,1.338),(0,0,1.15+.231*j))
        for f in range(-2,125,4):
            q=.62*math.exp(-((f-34)/12)**2)+math.exp(-((f-103)/13)**2)
            o.rotation_euler.x=-.026+.047*sin(f*.112+j*.5)-.053*q
            o.rotation_euler.y=-.047-.021*cos(f*.19+j)
            o.keyframe_insert('rotation_euler',frame=f)


# Shopping on the commuter bicycle
# ----------------------------------------------------------------
def market_palette():
    for name,col in [('scallion',(.053,.194,.086)),('sprout',(.231,.392,.097)),('celadon',(.081,.271,.17)),('new growth',(.311,.465,.178)),('straw',(.61,.661,.27)),('shoal',(.22,.371,.314)),('peach',(.791,.27,.15)),('stalk',(.621,.685,.361))]:
        paint(name,col,.29)

def flask(par):
    # Red lacquer vacuum bottle with a fading flower transfer
    b=Batch()
    profile=[(0,.053),(.009,.062),(.019,.062),(.021,.059),(.025,.062),(.033,.062),(.036,.059),(.235,.059),(.24,.062),(.249,.062),(.254,.058),(.26,.058),(.283,.04),(.285,.034),(.296,.034),(.299,.042),(.352,.044),(.358,.042),(.362,.035),(.36,.031)]
    b.turn((0,0,0),Z,profile,['iron','tin','tar','tin','crimson','brass','madder','wire','nickel','brass','madder','red','brass','ink','nickel','tin','nickel','nickel','tin'],28)
    for z in [.227,.056,.053,.271]:
        r=.0596 if z<.25 else .050
        b.rod((0,0,z),(0,0,z+.0026),r,'ivory',28,cap=False)
    for z in [.308,.315,.343]:
        b.rod((0,0,z),(0,0,z+.0022),.0445,'nickel',28,cap=False)
    b.path([(-.056,0,.239),(-.098,0,.241),(-.109,0,.22),(-.105,0,.084),(-.054,0,.084)],.009,'tar',8,4)
    for j in D:
        b.rod((0,.056*j,.243),(0,.067*j,.243),.008,'brass',10)
    b.path([(0,-.065,.243),(.079,-.063,.242),(.104,-.046,.242),(.114,0,.241),(.104,.046,.242),(.079,.063,.242),(0,.065,.243)],.0031,'nickel',6,3)
    # Laid decals on the cylindrical skin
    def dot(u,v,w,h,a,c):
        pts=[]
        for k in range(10):
            t=k*tau/10
            theta=(u+cos(a)*w*cos(t)-sin(a)*h*sin(t))/.059-1.02
            z=v+sin(a)*w*cos(t)+cos(a)*h*sin(t)
            r=.0604 if c!='ochre' else .0611
            pts.append((r*cos(theta),r*sin(theta),z))
        b.add(pts,[(0,i,i+1) for i in range(1,9)],c)
    for i,(x,z,s) in enumerate([(.017,.192,.78),(-.018,.159,1.21),(.033,.119,.66),(-.044,.205,.43)]):
        for k in range(7):
            t=(k+.1*i)*tau/7
            dot(x+.014*s*cos(t),z+.014*s*sin(t),.011*s,.007*s,t,'ivory' if k%3 else 'peach')
        dot(x,z,.007*s,.007*s,0,'ochre')
    for x,z,a in [(.001,.122,1.127),(.033,.165,.44),(-.022,.196,2.49),(.044,.148,-.86),(-.046,.124,-.66),(.056,.188,.73)]:
        dot(x,z,.012,.004,a,'celadon')
    b.emit('lacquer peony vacuum flask',par,(.676,.066,.879),(-.157,-.033,.11))

def greens(par):
    rng=random.Random(SEED+176)
    b=Batch()
    # Leeks tied just above the mouth of the bag, bent under their own weight
    for i in range(N_SCALLIONS):
        a=tau*i/N_SCALLIONS
        x=.653+.027*cos(a)
        y=-.063+.024*sin(a)
        p=V((x,y,.904+rng.uniform(-.015,.029)))
        neck=V((x-.022,y-.017,1.119+.009*cos(a)))
        b.ball(p,(.012,.014,.021),'paper',9,4)
        b.rod(p,lerp(p,neck,.69),.0094,'stalk',9,.0075)
        b.rod(lerp(p,neck,.66),neck,.008,'new growth',9,.0082)
        for j in range(3):
            t=a+rng.uniform(-.83,.83)
            L=rng.uniform(.116,.311)
            bend=rng.uniform(.007,.141)
            dx=.065*cos(t)-.083
            dy=.104*sin(t)-.037
            rows=[]
            for k in range(13):
                v=k/12
                center=neck+V((dx*v*v-.033*v,dy*v*v,.81*L*v-bend*(v**3)))
                w=(.0052+.0025*sin(pi*v))*(1-v**6*.93)
                rows.append([center+V((w*cos(t+q),w*sin(t+q),0)) for q in (tau*k/6 for k in range(6))])
            c=rng.choice(['scallion','celadon','sprout','new growth','shoal'])
            b.loft(rows,['sprout','new growth']+[c]*10,True)
    for z in [1.116,1.126,1.132]:
        b.path([(.631+.039*cos(t),-.082+.035*sin(t),z+.004*sin(t*2)) for t in [k*tau/19 for k in range(19)]],.0031,'red',6,loop=True)
    ob=b.emit('green onion tops',par)
    flutter(ob,1.344,1.125,.069,-.028,-.024,2)
    # short loose end of the tie
    b=Batch()
    rows=[]
    for i in range(17):
        t=i/16
        p=V((.637+.046*sin(4*t),-.119-.094*sin(min(pi*.5,3.1*t)),1.125+.033*sin(4.61*t)-.099*t*t))
        rows.append([p+j*.007*V((cos(t*3),sin(t*3),.35)) for j in D])
    sheet(b,rows,'crimson','red',.0014)
    flutter(b.emit('loose red twill',par),1.005,1.113,.039,-.042,.047,5)

def shopper(par):
    # textile carrier bag, seam stripes woven into the folds
    b=Batch()
    n=52
    rows=[]
    for j in range(19):
        v=j/18
        row=[]
        for k in range(n):
            t=tau*k/n
            ripple=.007*sin(t*9+v*4)+.004*cos(t*13-v*2)
            z=.889+.179*v+v**3*(.014*sin(t*3)+.012*cos(t*6+.3))
            p=rectangle(.672,-.063,z,.088+.031*v+ripple,.055+.02*v+ripple,t,.68)
            row.append(p)
        rows.append(row)
    b.loft(rows,['indigo','indigo','stamp','indigo','canvas','indigo','indigo','indigo','dry cotton','crimson','dry cotton','indigo','indigo','stamp','indigo','indigo','flax','indigo'])
    for k in range(1,n,4):
        b.path([row[k] for row in rows],.0018,'canvas',4)
    b.path(rows[-1],.0041,'canvas',6,loop=True)
    b.emit('striped shopping bag',par)
    for i in D:
        b=Batch()
        ps=[(.672-.056,-.066+i*.074,1.046),(.572,-.161,1.13),(.578,-.204,1.129),(.615,-.211,1.009),(.698,-.197,.954),(.748,-.235,1.01),(.763,-.204,1.144),(.727,-.066+i*.074,1.044)]
        if i==1:ps=[(x+.034*sin(j*.6),y-.018,z-.063*math.exp(-((j-4.1)/1.1)**2)+.016) for j,(x,y,z) in enumerate(ps)]
        pts=spline(ps,4)
        rows=[]
        for j,p in enumerate(pts):
            tangent=(pts[min(len(pts)-1,j+1)]-pts[max(0,j-1)]).normalized()
            normal=tangent.cross(V((.06,1,.17))).normalized()
            rows.append([p+s*normal*.012 for s in D])
        sheet(b,rows,'indigo' if i==1 else 'canvas','dry cotton',.0015)
        b.path(pts,.0026,'madder' if i==1 else 'stamp',5)
        for j in range(5,23,2):
            start,end=rows[j][1],rows[j+1][1]
            b.rod(start,end,.00198,'flax',4,cap=False)
        for k in [11,13]:
            a,d=rows[k]
            b.rod(a,d,.0027,'brass' if i==1 else 'rag',5)
        ob=b.emit('slipped bag strap',par)
        flutter(ob,.901,1.044,.025,-.043,.024,i+7)


# Fine herringbone lugs, worn bald at the crown. Sidewalls have a raised mould seam.
# Axle and mudguard detail
# ----------------------------------------------------------------
def tread(b,r,variant,stock=False):
    n=104 if variant%2 else 128
    sf=1.0 if stock else .73
    rng=random.Random(SEED_RUBBER+variant)
    zoff=.00165 if stock else .0011
    for k in range(n):
        t=tau*k/n
        shift=.015*(1 if variant%3 else (-1)**k)
        pts=[]
        # Three ruled strips along the curve, one cut strip per shoulder
        for j in D:
            pts.clear()
            w=.007*sf*rng.uniform(.82,1.088)
            for dx in (0,w):
                for off,rad,rate in [( .003,r-.001,.0),(.012,r-.003,.48),(.018,r-.010,1.0)]:
                    theta=t+shift*rate+dx/r+(j*.004 if variant%2 else 0)
                    rr=rad+zoff
                    pts.append((rr*cos(theta),j*off,rr*sin(theta)))
            b.add(pts,[(0,1,4,3),(1,2,5,4)],'sole' if k%5 else 'tar',True)
    for j in D:
        color='sacking' if (stock and variant==7) or (not stock and variant==5) else ('oak' if variant==0 else 'sole')
        b.turn((0,0,0),Y,[(j*.0204,r-.027),(j*.0224,r-.024),(j*.0212,r-.0227)],color,72,False)
        if not stock and variant in [0,5]:
            b.turn((0,0,0),Y,[(j*.018,r-.034),(j*.0203,r-.031),(j*.0204,r-.029)],'canvas' if variant==5 else 'sole',80,False)
        # Rubber size panels with worn cream numerals
        if variant in [0,4,5,7,8]:
            theta=[.79,2.93,1.2,1.482,2.12,4.56,2.12,3.85,3.4][variant]
            for angle in (theta,theta+pi):
                rows=[]
                for k in range(7):
                    t=angle+.049*(k-3)
                    rows.append([V((cos(t)*(r-v),.0217*j,sin(t)*(r-v))) for v in (.015,.032)])
                b.loft(rows,'iron' if variant%2 else 'tobacco',wrap=False)
                p=(r-.024)*V((cos(angle),0,sin(angle)))+.0225*j*Y
                for k in range(-2,3):
                    a=angle+k*.048
                    A=V((cos(a),0,sin(a)))
                    v=(r-.024)*A+.0226*j*Y
                    b.rod(v-.004*A,v+.004*A,.0014,'canvas' if k%2 else 'rush',4)

def fender_extra(b,x,y,z,m,front):
    for j in D:
        a,d=(56,197) if front else (7,165)
        if m not in ['ivory','tin']:
            b.path(arc(x,y+j*.018,z,.3825,a,d,38),.00153,'brass' if m=='ink' else 'ivory',4)
        for theta in ([58,131,179,205] if front else [19,124,174]):
            angle=radians(theta)
            v=V((x,y+.032*j,z))+.376*V((cos(angle),0,sin(angle)))
            b.rod(v-.004*Y,v+.004*Y,.0058,'nickel',7)
        if front:
            # Riveted bridge from the steel stay to the rear lip
            b.path([(.55,j*.055,.354),(.436,j*.046,.275),(.239,j*.033,.168)],.0034,'iron',6)
            b.rod((x-.327,j*.024,z-.198),(x-.301,j*.024,z-.194),.0048,'tin',7)
    if front:
        rows=[]
        for i in range(8):
            t=i/7
            rows.append([(x-.333+.054*t*t+.008*v*v,y+v*(.038+.01*t),z-.18-.105*t+.012*t**5*v*v) for v in [-1,-.5,0,.5,1]])
        sheet(b,rows,'gum','tar',.0021)
        for j in D:b.path([(x-.33,j*.024,z-.182),(x-.322,j*.027,z-.207),(x-.319,j*.030,z-.222)],.0036,'iron',5)
    else:
        b.rod((x-.384,0,z+.054),(x-.399,0,z+.054),.031,'wire',12)
        b.rod((x-.401,0,z+.054),(x-.407,0,z+.054),.023,'ruby',12)

def spoke_reflector(b,r,variant):
    m='ochre' if variant!=4 else 'red'
    b.box((0,0,r-.118),(.095,.016,.031),'iron',.005)
    for j in D:
        b.box((0,.009*j,r-.118),(.083,.005,.022),m,.002)
        for i in range(-4,5):
            b.rod((i*.008,.012*j,r-.125),(.002+i*.008,.012*j,r-.111),.0016,'ruby' if variant==4 else 'brass',4)
        for k in D:
            b.rod((k*.031,.012*j,r-.118),(k*.031,.014*j,r-.118),.0033,'wire',6)



# Pavement spill and maintenance
def rimmed_box(b,p,w,d,h,m):
    x,y,z=p
    b.box((x,y,z+.006),(w,d,.013),m,.002)
    for j in D:
        b.box((x,y+j*d*.5,z+h*.5),(w+.01,.008,h),m,.002)
        b.box((x+j*w*.5,y,z+h*.5),(.008,d,h),m,.002)
        b.rod((x-w*.5,y+j*d*.5,z+h),(x+w*.5,y+j*d*.5,z+h),.006,'wire')
        b.rod((x+j*w*.5,y-d*.5,z+h),(x+j*w*.5,y+d*.5,z+h),.006,'wire')

def fallen_stock():
    rng=random.Random(SEED_WASHERS)
    par=group('tray spill',-3.667,-2.296,19)
    b=Batch()
    rimmed_box(b,(0,0,0),.336,.237,.058,'petrol')
    b.box((0,0,.014),(.327,.219,.006),'black grease',.002)
    for j in D:
        b.path([(j*.165,-.055,.048),(j*.197,-.042,.058),(j*.194,.061,.051),(j*.165,.061,.047)],.005,'iron')
    b.box((0,-.124,.036),(.18,.003,.026),'canvas')
    text(b,"107",(0,-.126,.036),.069,.025,'text',.046)
    b.emit('degreasing pan',par)
    for j in range(5):
        b=Batch()
        hub(b,(0,0,0),'nickel' if j%3 else 'iron')
        b.emit('loose hubs',par,(-.127+.063*j,rng.uniform(-.017,.011),.041),(0,0,rng.uniform(-.27,.29)))
    b=Batch()
    hub(b,(0,0,0))
    b.emit('discarded hub',par,(-.103,-.188,.022),(0,0,1.27))
    b=Batch()
    tin(b,(0,0,0),.062,.119,'crimson',True)
    b.emit('fallen patch tin',par,(.219,-.164,.063),(.5*pi,0,.72))
    b=Batch()
    def washer(p,r,m):
        b.turn(p,Z,[(0,r*.952),(.001,r),(.004,r),(.005,r*.93),(.005,r*.53),(0,r*.51)],m,12,False,True)
    # Scatter out from the mouth of the can
    occupied=[]
    for i in range(N_WASHERS):
        r=rng.uniform(.009,.019) if i else .064
        for k in range(100):
            p=V((.25+rng.uniform(.067,.346),-.226+rng.uniform(-.174,.068),-.001)) if i else V((.584,-.21,-.001))
            if all((p-q).length>r+s+.003 for s,q in occupied):break
        occupied.append((r,p))
        if i:washer(p,r,rng.choice(['iron','wire','brass','tin']))
        else:
            b.turn(p,Z,[(0,r-.005),(.002,r),(.016,r),(.017,r-.003),(.007,r-.004)],['red','crimson','nickel','iron'],24)
            for j in range(5):
                q=(.584+.014*(j-2),-.21+.016*(-1)**j,.005)
                b.rod(q,V(q)+Z*.009,.009,'wire',6)
    # Puncture kit, roughened tyre levers
    b.rod((.287,-.081,.009),(.451,-.06,.009),.0098,'tin',6,.006)
    b.path([(.451,-.06,.009),(.467,-.06,.023),(.496,-.06,.026)],.006,'iron')
    tool(b,(.021,-.381,.01),(.179,.097,-.003),1)
    b.rod((.057,-.149,.009),(.177,-.123,.004),.008,'wire',6,.004)
    b.rod((.06,-.153,.011),(.122,-.135,.009),.013,'red',9,.01)
    b.emit('washers and levers',par)

def vise(par):
    b=Batch()
    b.rod((0,0,0),(0,0,.018),.071,'iron',14)
    b.rod((0,0,.016),(0,0,.046),.061,'mint',14,.048)
    b.box((0,0,.063),(.103,.146,.056),'petrol',.006)
    b.box((0,-.06,.067),(.077,.171,.046),'iron',.005)
    for j in D:
        b.box((0,j*.046-.033,.115),(.084,.044,.087),'petrol',.008)
        b.box((0,j*.046-.033,.159),(.122,.048,.037),'iron',.004)
        b.box((0,j*.023-.033,.158),(.116,.008,.03),'tin',.001)
    b.rod((0,.096,.089),(0,-.163,.089),.014,'wire',14)
    b.rod((0,-.15,.089),(0,-.18,.089),.022,'iron',14)
    for j in D:
        b.rod((0,-.165,.089),(.099*j,-.165,.089+.059*j),.006,'nickel')
        b.ball((.099*j,-.165,.089+.059*j),(.012,.012,.012),'tin')
    b.emit('little bench vice',par,(.188,-.204,TABLE),(0,0,.112))

def low_stool():
    par=group('work stool',-4.091,-2.462,-19)
    b=Batch()
    for j in D:
        for k in D:
            foot=V((.142*j,.105*k,.005))
            top=V((.1*j,.081*k,.301))
            b.rod(foot,top,.022,'oak',9,.016)
            b.rod(foot-.003*Z,lerp(foot,top,.16),.023,'iron',10)
            b.rod(lerp(foot,top,.238),lerp(foot,top,.251),.022,'rush',10)
            b.rod((.105*j,.075*k,.315),(.105*j,.075*k,.325),.005,'iron',6)
        b.rod((-.125,.094*j,.12),(.125,.094*j,.12),.013,'ash',9)
        b.rod((.118*j,-.093,.171),(.118*j,.093,.171),.011,'mint',9)
        b.box((0,.063*j,.306),(.337,.123,.036),'oak' if j==-1 else 'ash',.004)
    b.emit('worn bamboo stool',par)
    b=Batch()
    # Small enamel mug with enamel chipped at the foot
    b.turn((0,0,0),Z,[(0,.041),(.007,.045),(.013,.043),(.094,.045),(.097,.048),(.103,.048),(.103,.045),(.099,.043),(.011,.04)],['ink','iron','ivory','indigo','marine','indigo','ink','ivory'],24)
    b.rod((0,0,.013),(0,0,.066),.043,'tobacco',22)
    b.path([(.042,0,.083),(.081,0,.082),(.075,0,.024),(.042,0,.023)],.006,'ivory',8,4)
    b.rod((0,-.044,.05),(0,-.045,.05),.019,'crimson',12)
    b.rod((0,-.045,.05),(0,-.046,.05),.013,'ivory',12)
    b.emit('cold tea',par,(-.085,.04,.324),(0,0,.332))
    b=Batch()
    # folded job sheet under a carpenter's pencil
    rows=[]
    for j in range(14):
        v=j/13
        row=[]
        for i in range(8):
            u=i/7
            row.append(V((.004+u*.134,-.134+v*.206,.33+.019*abs(u-.46)**2+.009*sin(6*v+1.1*u)+.035*v**5*u**3)))
        rows.append(row)
    for row in rows:
        for p in row:p.z=max(.325,p.z)
    sheet(b,rows,'paper','rag',.001)
    for i in (1,2,4,6,8,9,11):
        b.path([q+.001*Z for q in rows[i][1:6]],.0011,'indigo' if i%2 else 'red',4)
    b.emit('job sheet',par)
    b=Batch()
    b.rod((.021,-.161,.337),(.087,-.011,.337),.006,'red',7)
    b.rod((.087,-.011,.337),(.095,.009,.336),.006,'ash',7,.001)
    b.emit('red marking pencil',par)

def crate_age(b,w,d,h,i):
    rng=random.Random(SEED_LABEL+i)
    for j in D:
        for k in D:
            for l in range(3):
                b.rod((j*(w*.5-.029),k*(d*.5-.004),(l+.46)*h/3),(j*(w*.5-.029),k*(d*.5+.002),(l+.46)*h/3),.005,'iron',6)
        for _ in range(18):
            # pale splinters cut out of the oxidised surface
            x=rng.uniform(-w*.41,w*.41)
            z=(rng.choice([0,1,2])+rng.uniform(.146,.86))*h/3
            L=rng.uniform(.008,.08)
            b.add([(x-L*.5,j*(d/2+.0006),z),(x+L*.5,j*(d/2+.0006),z+.002),(x-L*.22,j*(d/2+.0006),z+.003)],[(0,1,2)],'cane' if _%2 else 'shadow')
        for k in D:
            b.rod((j*(w*.5-.014),k*(d*.5-.033),h*.52),(j*(w*.5+.003),k*(d*.5-.033),h*.52),.004,'iron',6)
    if i==2:
        for j in D:
            b.box((j*(w*.5-.048),-d*.5-.001,h*.478),(.013,.005,h*.931),'rust',.001)
            b.box((j*(w*.5-.048),d*.5+.001,h*.478),(.013,.005,h*.931),'iron',.001)
            b.box((j*(w*.5-.048),0,h*.935),(.014,d,.003),'wire')
            for x in D:
                b.rod((j*(w*.5-.048),-d*.5-.008,h*(.481+.321*x)),(j*(w*.5-.048),-d*.5-.013,h*(.481+.321*x)),.005,'wire',6)
        # sun-faded lot stamp encircled in black
        text(b,"407",(.093,-.5*d-.004,h*.475),.117,.049,'stamp',.064)
        for j in D:b.box((.094,-.5*d-.003,h*.49+.028*j),(.134,.002,.004),'stamp')
        b.box((w*.5+.002,-.002,.220),(.004,.125,.055),'paper',.001)
        for j in range(4):
            b.box((w*.5+.005,-.001,.2+.012*j),(.002,.09-.006*j,.004),'red' if j==3 else 'ink')


# Cargo extras
# ----------------------------------------------------------------
def roll(par,p,L,r,a,idx):
    # rush mat -- scalloped rim, rolled reed ends and a strip of cotton binding
    b=Batch()
    c=['flax','ash','rush'][idx]
    n=46
    rows=[]
    for h in [0,.03,.21,L*.56,L-.064,L-.014,L]:
        rows.append([(r*(1+.018*sin(k*13))*cos(t),r*(1+.017*sin(k*17))*sin(t),h+(.006*sin(k*18) if h==L else 0)) for k,t in enumerate(tau*i/n for i in range(n))])
    b.loft(rows,['canvas',c,c,c,'indigo' if idx==0 else 'madder','flax'])
    for j in range(n):
        t=tau*j/n
        b.rod((r*cos(t),r*sin(t),.13),(r*cos(t),r*sin(t),L-.066),.0024,'rush' if j%3 else 'oak',5,cap=False)
    strip=[]
    for j in range(126):
        t=tau*j/26
        R=r*(1-.74*j/125)
        strip.append([(R*cos(t),R*sin(t),L+v) for v in [-.108,.0018*sin(t)]])
    b.loft(strip,c,wrap=False)
    b.path([row[1] for row in strip],.004,'flax',4)
    for h in [.337,.388,.689]:
        b.turn((0,0,h),Z,[(0,r),(.003,r+.005),(.018,r+.005),(.021,r)],'crimson' if idx!=1 else 'indigo',24,False)
    b.emit('rolled reed mat',par,p,a)

def delivery_load(par):
    b=Batch()
    # rear-facing raised bamboo sideboard, stop for the bundles
    for j in D:
        x=-1.364
        b.rod((x,.345*j,.596),(x,.345*j,1.33),.022,'cane',10,.016)
        for h in [.824,1.245,1.276]:
            b.rod((x,j*.345,h),(x,j*.345,h+.018),.024,'ink',10)
        b.rod((x,j*.315,.787),(x,j*.315,1.198),.009,'rust')
    b.box((-1.384,0,1.273),(.038,.78,.092),'marine',.005)
    b.box((-1.384,0,1.049),(.036,.69,.065),'oak',.005)
    for k in range(6):
        y=-.292+.118*k
        b.box((-1.371,y,1.052),(.02,.091,.43),'ash' if k!=2 else 'cane',.002)
        for h in [1.047,1.26]:
            b.rod((-1.409,y,h),(-1.394,y,h),.008,'iron',6)
    for j in D:
        # Dull red prismatic tail reflectors, nothing emissive
        b.rod((-1.403,j*.285,.79),(-1.443,j*.285,.79),.044,'tin',14)
        b.rod((-1.443,j*.285,.79),(-1.449,j*.285,.79),.039,'ruby',14)
        b.rod((-.59,j*.434,.791),(-.59,j*.456,.791),.026,'iron',10)
        b.box((-.88,j*.423,.798),(.309,.007,.079),'ivory',.003)
        text(b,'214',(-.88,j*.428,.798),.172,.058,'stamp',.065,-j)
    # cargo nets pass clear of tyres; short loose ends hang outside the box
    rope(b,[(-1.355,-.423,.734),(-1.365,-.341,1.178),(-1.093,-.272,1.171),(-.853,-.165,1.16),(-.715,-.131,.994),(-.6,-.046,.873)],.009,'rag',1)
    rope(b,[(-1.353,.426,.737),(-1.34,.338,1.161),(-.881,.348,1.148),(-.827,.379,.862)],.008,'tobacco',1)
    # grouped rush mats stand in the two forward baskets
    for i,(pos,L,r,a) in enumerate([((-.61,-.19,.583),.97,.105,(-.012,-.117,0)),((-.644,.143,.576),1.069,.077,(.003,-.084,0)),((-.532,.227,.578),.874,.053,(-.072,-.091,0))]):
        roll(par,pos,L,r,a,i)
    rope(b,[(-.413,-.429,.631),(-.503,-.343,.989),(-.581,-.26,1.257),(-.683,-.244,1.284),(-.74,-.122,1.278),(-.748,.157,1.288),(-.699,.38,1.202),(-.61,.421,.848)],.011,'gum',2)
    # Chalk cargo tally and two old square iron corner plates
    q=Batch()
    q.box((0,.002,0),(.242,.007,.123),'marine',.001)
    text(q,'407',(0,-.002,0),.199,.082,'chalk',.038)
    for j in D:
        q.rod((j*.107,-.006,0),(j*.107,.008,0),.005,'tin',7)
    q.emit('cargo chalk',par,(-1.404,.135,1.05),(0,0,-pi/2))
    for sg in D:
        b.box((-1.408,sg*.328,1.256),(.005,.093,.062),'iron',.001)
        for h in (1.244,1.267):
            b.rod((-1.417,sg*.335,h),(-1.405,sg*.335,h),.007,'wire',6)
    b.emit('bamboo tailgate',par)
    # Folded red-white-blue woven plastic, edge peeking out from under the lashing
    b=Batch()
    rows=[]
    for k in range(33):
        t=k/32
        y=-.09+.788*t
        row=[]
        for j in range(28):
            u=j/27
            x=-1.342+.413*u+.014*sin(t*7+u*4)
            wrinkle=.009*sin(31*u+5*t)+.006*sin(13*u-8*t)+.005*sin(71*u)
            z=1.156+(1-.5*t)*wrinkle+.018*sin(6*t+5*u)-max(0,y-.341)*(.648+.314*u)+.027*t**3*sin(u*12+3)
            v=min(y,.349)+max(0,y-.335)*(.255+.087*sin(5*u))+t**2*wrinkle
            row.append(V((x,v,z)))
        rows.append(row)
    colors=(['indigo']*4+['dry cotton']*3+['crimson']*2+['canvas']*3)*3
    b.loft(rows,colors,wrap=False)
    for k in range(0,28,3):
        b.path([row[k] for row in rows],.0014,'rag',4)
    b.path(rows[-1],.004,'indigo',5)
    b.path([row[0] for row in rows],.003,'indigo',5)
    ob=b.emit('delivery tarpaulin',par)
    flutter(ob,.891,1.123,-.081,.142,.115,4)
    b=Batch()
    for x in [-1.257,-.973]:
        rope(b,[(x,-.419,.632),(x,-.344,1.151),(x,-.122,1.149),(x+.016,.105,1.171),(x+.027,.341,1.158),(x+.029,.392,1.086)],.008,'flax',2)
    b.emit('top cover lashings',par)



# Roadster accessories
# ----------------------------------------------------------------
def bottle_dynamo(b):
    # Sidewall dynamo with knurled roller and a frayed wire up to the head lamp
    a=V((.459,-.06,.576))
    u=V((.07,.123,.98)).normalized()
    b.turn(a,u,[(-.022,.01),(-.02,.019),(.013,.022),(.039,.019),(.052,.012),(.054,.006),(.064,.005),(.068,.013),(.082,.013),(.086,.01)],['iron','tin','wire','nickel','tin','iron','wire','iron','wire'],16)
    b.rod((.432,-.039,.576),(.46,-.059,.588),.009,'iron',9)
    b.rod((.45,-.071,.586),(.45,-.031,.586),.005,'nickel',6)
    for k in range(5):
        b.rod(a+u*(.067+.004*k),a+u*(.069+.004*k),.014,'wire',10,cap=False)
    b.path([(.458,-.061,.56),(.431,-.077,.539),(.423,-.059,.617),(.403,-.061,.693),(.397,-.031,.774),(.427,-.017,.802)],.0026,'gum',6,4)
    for t in (.53,.71):
        q=V((.488,-.05,.443)).lerp(V((.414,-.044,.711)),t)
        b.rod(q,q+.006*Z,.017,'tar',10)
    # Ribbed lens behind the rim
    for i in range(-4,5):
        y=.007*i
        ps=[]
        for k in range(11):
            z=(-1+.2*k)*sqrt(.037**2-y*y)
            x=.541-.009*((y*y+z*z)/.037**2)
            ps.append((x,y,.818+z))
        b.path(ps,.0013,'opal',4)
    b.rod((.509,-.052,.816),(.509,-.057,.816),.004,'nickel',7)

def old_permit(b):
    # A little chipped enamel number, held on by two rusty screws
    b.box((-.583,-.082,.723),(.173,.007,.069),'iron',.003)
    b.box((-.583,-.087,.723),(.163,.004,.06),'mint',.002)
    for j in D:
        b.path([(-.583+j*.068,-.078,.776),(-.583+j*.068,-.089,.751),(-.583+j*.068,-.089,.734)],.003,'tar',6)
        b.rod((-.583+j*.064,-.09,.721),(-.583+j*.064,-.096,.721),.005,'wire',6)
    text(b,'7264',(-.583,-.09,.72),.115,.04,'dry cotton',.048)

def rack_strap(par):
    b=Batch()
    for k in range(4):
        pts=[]
        for j in range(37):
            t=j*tau/37
            pts.append((-.578+.098*cos(t)+.004*sin(6*t),-.004+.069*sin(t)+.002*cos(7*t),.804+k*.009+.005*sin(t*2)))
        b.path(pts,.0052,'gum' if k!=3 else 'tar',6,loop=True)
    # an old cable lock flung under the spring
    b.rod((-.487,-.053,.823),(-.545,-.064,.839),.015,'iron',12)
    b.rod((-.491,-.055,.824),(-.505,-.057,.829),.017,'brass',10)
    b.path([(-.481,-.031,.817),(-.499,-.047,.823),(-.501,-.051,.825)],.006,'tar',6,4)
    b.path([(-.636,.071,.791),(-.613,.056,.839),(-.606,-.05,.841),(-.62,-.083,.78)],.009,'red',8,4)
    b.path([(-.66,.071,.79),(-.664,.047,.83),(-.661,-.07,.83),(-.662,-.081,.78)],.007,'flax',6,4)
    b.ball((-.62,-.083,.778),(.019,.013,.012),'red')
    b.emit('bungee and lock',par)
    for k in range(2):
        b=Batch()
        rows=[]
        for i in range(19):
            t=i/18
            q=V((-.624-.047*sin(5*t)*t+.011*k,-.084-.052*t-.013*k*sin(4*t),.779-(.168+.113*k)*t))
            rows.append([q+.009*j*V((cos(5*t),sin(5*t),0)) for j in D])
        sheet(b,rows,'crimson' if k==0 else 'madder','crimson',.0014)
        o=b.emit('carrier tie ends',par)
        flutter(o,.613-.11*k,.772,.103,-.067,.034,2+2*k)

def tube_decals(b,x,y,z,theta,rg,axis):
    d=V((x,y,z))
    u,v,t=align(axis)
    for shift in [0,pi]:
        rows=[]
        for i in range(15):
            f=i/14
            a=theta+shift
            spread=.21+.55*(1-abs(f-.5)*2)
            rows.append([d+t*(.104*f)+rg*(cos(a+q*spread)*u+sin(a+q*spread)*v) for q in [-1,-.5,0,.5,1]])
        b.loft(rows,['brass','ink','brass','brass','madder','madder','ivory','ivory','madder','madder','brass','brass','ink','brass'],wrap=False)

def cycle_details(b,steering,par,i,m):
    # Lamination on seat tube and pinstriping on the head lugs
    tube_decals(b,-.176,0,.602,1.57,.0174,(-.156,0,.552))
    if i<2:
        for j in D:
            b.rod((-.561,j*.062,.35),(-.561,j*.073,.35),.016,'wire',6)
    # wrap tape under perished grip
    if i in [0,1]:
        a=V((.173,-.261,1.117))
        d=V((.137,.008,.009)).normalized()
        c='ink' if i==0 else 'rag'
        for k in range(5):
            start=.042+.007*k
            steering.rod(a+start*d,a+(start+.0084)*d,.018+.00043*sin(k*1.91),c,12,cap=False)
        b.rod((-.18,-.016,.59),(-.195,-.013,.647),.0026,'wire')
    if i==0:
        bottle_dynamo(steering)
        old_permit(b)
        rack_strap(par)
    if i in [0,1]:
        # long barrel pump clipped just under the top tube
        p=V((-.177,0,.802)); d=V((.601,0,.064)).normalized()
        b.turn(p,d,[(0,.01),(.01,.017),(.021,.017),(.025,.013),(.092,.013),(.096,.015),(.109,.015),(.114,.012),(.36,.012),(.374,.014),(.406,.014),(.414,.008)],['nickel','wire','tin','iron','brass','tin','tin','petrol' if i==0 else 'tin','brass','iron','tin'],12)
        for f in (.067,.35):
            q=p+d*f
            b.rod(q,q+.012*d,.015,'wire',10)
            b.rod(q,q+.055*Z,.005,'ink')
    if i==2:
        # bent dress guard with decorative twine on step-through
        for j in D:
            for k in range(15):
                a=radians(14+8.6*k)
                p=(-.56+.379*cos(a),j*.035,.354+.379*sin(a))
                b.rod((-.56,.054*j,.334),p,.00174,'flax' if k%3 else 'tar',5,cap=False)
            b.path([(-.56+.38*cos(radians(k)),.035*j,.354+.38*sin(radians(k))) for k in range(14,138,5)],.0026,'flax',5)
    # Clevis pins, oiled races and pedal studs
    for j in D:
        for h in (.014,.023):
            b.rod((-.095,.039*j,.3),(-.095,.054*j,.3),h,'iron',10)
        steering.rod((.55,j*.064,.355),(.55,j*.074,.355),.015,'tin',6)
        steering.rod((.55,j*.074,.355),(.55,j*.078,.355),.007,'iron',7)
        for k in range(5):
            a=k*pi*2/5
            p=V((-.09,-.081,.297))+V((.074*cos(a),0,.074*sin(a)))
            if j==-1:b.rod(p,p+.005*Y,.004,'brass',6)

def rainfinish():
    m=paint('rain',(.39,.513,.661),.078,.14)
    bs=craft.principled(m)
    bs.inputs['Transmission Weight'].default_value=.64
    bs.inputs['IOR'].default_value=1.337
    bs.inputs['Coat Weight'].default_value=.43
    bs.inputs['Coat Roughness'].default_value=.071

def beads(b,steering,i):
    # gathered rain on the steel shoulders and the shell of the bell
    rng=random.Random(SEED_RAIN+i)
    def bead(q,p,r):
        q.ball(p,(r,r*.92,r*rng.uniform(.56,1.2)),'rain',7,4)
    for k in range(19 if i==0 else 6):
        t=rng.uniform(0,tau)
        u=rng.uniform(.15,1.395)
        bead(steering,(.35+.039*sin(u)*cos(t),-.247+.039*sin(u)*sin(t),1.16+.026*cos(u)),rng.uniform(.0012,.0034))
    for k in range(30 if i==0 else 8):
        t=rng.uniform(.94,2.32)
        y=rng.uniform(-.026,.022)
        r=.384-.0041*abs(y)/.024
        bead(steering,(.55+r*cos(t),y,.354+r*sin(t)),rng.uniform(.0013,.0037))
    if i!=0:return
    for k in range(24):
        v=rng.uniform(-.12,.145)
        bead(steering,(.406+rng.uniform(-.006,.006),v,1.09+.144*abs(v)),rng.uniform(.0015,.0038))
    for k in range(38):
        t=rng.uniform(pi,tau)
        v=rectangle(.681,0,1.115,.171,.194,t,.46)
        bead(steering,v,rng.uniform(.0016,.0034))
    for k in range(30):
        x=rng.uniform(-.378,-.263)
        y=rng.uniform(-.051,.06)
        bead(b,(x,y,.992-.139*(x+.309)+.021*sqrt(1-(y/.085)**2)),rng.uniform(.0021,.0044))



# Bits recovered from other machines
# Repair shop details
# ----------------------------------------------------------------
def gauge(par):
    b=Batch()
    # Pressure dial taps into the base of the pump
    p=V((-.103,-.008,.127))
    b.path([(-.036,0,.046),(-.084,0,.047),(-.103,-.002,.056),(-.103,-.008,.082)],.01,'brass',8,3)
    b.turn(p,Y,[(-.023,.038),(-.022,.048),(-.017,.051),(.013,.051),(.021,.045)],['nickel','wire','iron','tar'],24)
    b.rod(p-Y*.024,p-Y*.022,.043,'ivory',28)
    for k in range(21):
        a=radians(-48+13.6*k)
        d=V((cos(a),0,sin(a)))
        q=p-.026*Y+.039*d
        b.rod(q,q-d*(.01 if k%4==0 else .0056),.0014,'text' if k>3 else 'red',4)
    b.path([p+V((-.021,-.027,-.024)),p-Y*.027,p+V((.009,-.027,.009))],.0024,'crimson',6)
    b.rod(p-Y*.031,p-Y*.026,.005,'brass',8)
    b.emit('pressure dial',par)

def sprocket(b,p,r,n,m,angle):
    b.turn(p,Y,[(-.004,r-.012),(-.004,r),(.004,r),(.004,r-.012)],['nickel',m,m,'iron'],40,False,True)
    b.turn(p,Y,[(-.006,.014),(-.006,.024),(.006,.024),(.006,.014)],['tin','wire','iron','iron'],14,False,True)
    for k in range(5):
        t=tau*k/5+angle
        d=V((cos(t),0,sin(t)))
        b.rod(p+.017*d,p+(r-.005)*d,.007,m,6,.011)
        b.rod(p+(r-.014)*d-.009*Y,p+(r-.014)*d-.005*Y,.004,'wire',6)
    for j in range(n):
        t=tau*j/n+angle
        d=V((cos(t),0,sin(t)))
        b.rod(p+(r-.002)*d,p+(r+.006)*d,.004,m,5,.0025,False)

def used_parts(par):
    b=Batch()
    # Stop rail behind the spare rim
    b.rod((-.523,-.267,.554),(.523,-.267,.554),.014,'iron',10)
    for j in D:
        b.path([(j*.519,-.267,.554),(j*.566,-.267,.554),(j*.585,-.178,.554),(j*.585,.003,.554)],.011,'iron',7,3)
        b.rod((j*.585,0,.526),(j*.585,0,.588),.03,'tin',10)
    for j,x in enumerate((.287,.464)):
        b.path([(x,-.242,.557),(x,-.267,.58),(x,-.29,.557),(x,-.272,.497),(x,-.311,.483),(x,-.326,.522)],.004,'wire',6,4)
        sprocket(b,V((x,-.303,.411 if j==0 else .44)),.091 if not j else .059,44 if not j else 28,'tin' if j==0 else 'rust',.5*j)
    # Old chain loops and fastening wire
    def c(t):
        return V((.486+.033*cos(t)+.023*cos(2*t),-.308+.009*sin(t*4),.385+.179*sin(t)))
    b.path([c(tau*j/68) for j in range(68)],.006,'iron',5,loop=True)
    for j in range(68):
        q=c(tau*j/68)
        v=c(tau*(j+.77)/68)
        b.rod(q,v,.0067,'rust' if j%2 else 'wire',6)
        b.rod(q-Y*.004,q-Y*.009,.0028,'wire',5)
    b.emit('saved chain wheels',par)
    b=Batch()
    # Faded wire of tyre levers over the right end of the rack
    for k in range(4):
        x=.586
        y=-.213+.014*k
        b.path([(x,y,.795),(x-.035,y,.778),(x-.011,y,.742),(x+.055,y,.71),(x+.05,y,.517)],.006,'iron',6,3)
        b.rod((x+.051,y,.697),(x+.052,y,.58),.0065,'tin',6)
    b.emit('irons',par)

def table_wear(b):
    rng=random.Random(SEED_WEAR)
    # scored edge of the workbench
    for i in range(64):
        x=rng.uniform(-.754,.74)
        y=-.27725
        z=rng.uniform(TABLE-.045,TABLE-.007)
        size=rng.uniform(.012,.092)
        b.add([(x-size*.53,y,z+.001),(x-size*.11,y,z+.005),(x+size*.46,y,z-.004),(x+size*.12,y,z+.001)],[(0,1,2,3)],rng.choice(['tobacco','cane','shadow','ash']))
    for i in range(34):
        x=rng.uniform(-.751,.732)
        y=rng.uniform(-.258,.258)
        z=TABLE+.00064
        l=rng.uniform(.026,.095)
        b.add([(x-l*.4,y,z),(x,y+.003,z),(x+l*.6,y+.002,z)],[(0,1,2)],'shadow')
    # greasy round impressions, wrench smears
    for x,y,r in [(.512,-.156,.076),(-.59,.033,.067),(.34,.14,.051),(.082,-.045,.046)]:
        for arc0 in [0,3.47]:
            b.path([(x+r*cos(t),y+r*sin(t),TABLE+.00025) for t in [arc0+t*.135 for t in range(17)]],.0021,'black grease',4)
    for i in range(12):
        x=rng.uniform(.46,.704)
        y=rng.uniform(-.072,.006)
        r=rng.uniform(.004,.011)
        b.rod((x,y,TABLE-.0002),(x,y,TABLE+.00074),r,'black grease',9)

def rack_envelopes(par):
    # Parts sold by the pair, clipped in printed sleeves on the left upright
    b=Batch()
    b.path([(-.584,0,1.242),(-.555,-.221,1.231),(-.555,-.262,.97),(-.584,0,.891)],.0072,'iron',7)
    for h in [.896,1.242]:
        b.rod((-.584,0,h-.013),(-.584,0,h+.013),.027,'wire',10)
    for j in range(3):
        x=-.556
        y=-.204-.024*j
        z=1.199-.104*j
        b.path([(-.589,-.021,z),(-.562,-.022,z),(x,y-.012,z)],.004,'wire',6)
        b.box((x,y,z-.077),(.092,.009,.159),['paper','sacking','canvas'][j],.002)
        b.box((x,y-.005,z-.021),(.089,.003,.019),'madder',.001)
        b.rod((x,y-.014,z-.011),(x,y+.014,z-.011),.005,'wire',8)
        for k in D:
            a=V((x+.021*k,y-.012,z-.085))
            b.turn(a,Z,[(-.035,.005),(-.03,.008),(-.027,.006),(.011,.006),(.017,.009),(.022,.009),(.025,.004),(.033,.004)],['iron','brass','tin','iron','wire','tin','brass'],7)
            b.rod(a-.012*X-.008*Y,a+.012*X-.008*Y,.002,'wire',5)
        text(b,'26' if j==0 else '28',(x,y-.007,z-.134),.047,.019,'ink',.072)
    b.emit('carded valves',par)



def rear_seat(par):
    # Steam-bent cane on a second-hand wooden carrier board.
    b=Batch()
    b.box((-.618,0,.801),(.311,.255,.029),'oak',.005)
    for j in D:
        y=.114*j
        b.path([(-.762,y,.775),(-.821,y,1.088),(-.829,.085*j,1.139),(-.836,0,1.147)],.012,'rush',9,5)
        b.path([(-.478,y,.79),(-.48,y,.946),(-.514,y,.983),(-.648,y,.989),(-.81,y,.997)],.011,'cane',9,4)
        b.path([(-.456,y,.807),(-.436,y,.731),(-.451,y,.546),(-.424,y,.521),(-.344,y,.523)],.007,'wire',6,4)
        b.box((-.396,y,.526),(.12,.048,.018),'oak',.002)
        for k in range(4):
            x=-.463-.053*k
            b.rod((x,y,.815),(x-.012,y,.976),.0047,'rush',7)
        for k in range(5):
            z=.835+.025*k
            pts=[(-.72+.229*i/16,y+.004*(-1)**(i//2+k),z+.003*cos(i*.72+k)) for i in range(17)]
            b.path(pts,.004,'cane',5)
        rope(b,[(-.69,j*.12,.819),(-.69,j*.133,.795),(-.69,j*.096,.773),(-.69,j*.067,.763),(-.69,j*.068,.796)],.006,'rag')
        b.rod((-.807,y,.97),(-.813,y,1.016),.014,'flax',10)
        for x in [-.74,-.503]:
            for k in range(4):
                b.rod((x+k*.005,y,.98),(x+k*.005+.004,y,.98),.0124,'oak' if k%2 else 'flax',9)
    for k in range(9):
        y=-.089+.022*k
        b.rod((-.765,y,.804),(-.831,y,1.138-.029*abs(y)),.006,'rush',7)
    for k in range(11):
        z=.819+.026*k
        x=-.767-.197*(z-.80)
        b.path([(x+.005*(-1)**(k+i),-.113+.0226*i,z) for i in range(11)],.0064,'cane' if k%4 else 'ash',5)
    # Worn maroon cotton pad with lighter piping
    b.ball((-.608,0,.83),(.154,.112,.036),'madder',20,10)
    b.path([(-.608+.152*cos(t),.11*sin(t),.829+.003*cos(5*t)) for t in [i*tau/36 for i in range(36)]],.002,'flax',5,loop=True)
    b.emit('cane child seat',par)
    b=Batch()
    rows=[]
    for i in range(18):
        t=i/17
        p=V((-.571-.045*cos(t*4),-.126-.035*t,.996-.197*t))
        rows.append([p+.017*V((j*cos(2*t),j*sin(2*t),0)) for j in D])
    sheet(b,rows,'indigo','canvas',.0025)
    o=b.emit('cotton lap strap',par)
    flutter(o,.799,.985,.089,-.052,.058,6)

def porters_bike(b,steering,par):
    # Freight model, second top tube, lower gusset, front platform
    b.rod((-.207,0,.704),(.387,0,.769),.013,'claret',12)
    for x in (-.138,.272):
        z=.704+.109*(x+.207)
        b.rod((x,0,z),(x,0,z+.031),.009,'iron',7)
        b.rod((x,0,z),(x+.029,0,z+.0032),.014,'brass',11)
    for j in D:
        steering.path([(.55,.071*j,.355),(.576,.093*j,.487),(.611,.124*j,.772),(.655,.126*j,.788),(.808,.126*j,.799)],.0064,'ink',7,3)
        steering.path([(.411,.01*j,.76),(.473,.102*j,.777),(.57,.123*j,.78),(.805,.123*j,.798)],.007,'tin',8)
    for k in range(5):
        x=.532+k*.063
        z=.788+.059*(x-.56)
        steering.box((x,0,z),(.048,.287,.014),'ash' if k in [0,1,4] else 'oak',.002)
        for j in D:steering.rod((x,.112*j,z+.005),(x,.112*j,z+.01),.004,'tin',6)
    steering.path([(.565,-.134,.79),(.587,-.161,.817),(.594,-.15,.882),(.594,-.119,.893),(.594,.113,.893),(.6,.152,.876),(.61,.135,.79)],.005,'iron',7,3)


# Repair in progress. These sit in the sliver of pavement in front of the
# porter and in the gap seen through the spokes of the shopper.
def greasy_marks():
    paint('spent oil',(.042,.028,.021),.205,.19)
    paint('rubber dust',(.056,.044,.039),.64)
    b=Batch()
    rng=random.Random(2238)
    # very shallow, branched stains with a dull fringe and splash satellites
    for i,(x,y,w,d) in enumerate([(-4.92,-3.58,.375,.239),(-4.407,-3.863,.117,.109),
            (-5.024,-3.927,.147,.083),(-4.376,-3.617,.103,.095),(-5.35,-3.697,.135,.078),
            (-3.012,-3.479,.109,.071),(-3.611,-2.891,.346,.18),(-3.449,-3.135,.077,.085)]):
        pts=[]
        n=48 if w>.2 else 25
        for k in range(n):
            t=tau*k/n
            r=.794+.184*sin(5*t)+.131*cos(3*t+i)+.19*rng.random()
            pts.append((x+r*w*cos(t),y+r*d*sin(t),.00136))
        inner=[(x+.85*(u-x),y+.81*(v-y),.00183) for u,v,z in pts]
        b.loft([pts,inner],'rubber dust',sm=False)
        b.add(inner+[(x,y,.0021)],[(n,k,(k+1)%n) for k in range(n)],'spent oil')
        for j in range(13):
            a=rng.uniform(0,tau)
            r=rng.uniform(.92,1.59)
            p=(x+w*r*cos(a),y+d*r*sin(a),.00176)
            radius=rng.uniform(.003,.019)
            b.add([(p[0]+cos(t)*radius,p[1]+sin(t)*radius*.66,p[2]) for t in range(7)],[tuple(range(7))],'black grease' if j%2 else 'spent oil')
    b.emit('oil spills and rubber dust',pos=(0,0,Z0))

def puncture_bath(par):
    rng=random.Random(516)
    b=Batch()
    # Shallow enamel dish. Dark rolled rim, foot ring and a chipped red band.
    b.turn((0,0,0),Z,[(0,.147),(.006,.152),(.015,.152),(.024,.17),(.041,.186),(.115,.221),(.126,.225),(.132,.235),(.131,.24),(.124,.238),(.124,.231),(.125,.226),(.119,.218),(.044,.181),(.021,.157),(.016,.147)],
        ['iron','marine','ivory','ivory','ivory','madder','ivory','marine','ink','ink','marine','ivory','ivory','ivory','ivory'],52)
    for z in [.06,.067,.096]:
        b.rod((0,0,z),(0,0,z+.0035),.188+.47*(z-.04),'madder' if z>.064 else 'petrol',50,cap=False)
    for k in range(47):
        t=rng.uniform(0,tau)
        h=rng.uniform(.003,.022)
        r=.2395
        b.add([(r*cos(t),r*sin(t),.125),((r+.001)*cos(t+h),(r+.001)*sin(t+h),.133),((r+.001)*cos(t+3*h),(r+.001)*sin(t+3*h),.129),(r*cos(t+1.5*h),r*sin(t+1.5*h),.125)],[(0,1,2,3)],'rust' if k%3 else 'tin')
    b.turn((0,0,.092),Z,[(-.049,.18),(.002,.205),(0,.2)],'suds',48)
    for k in range(12):
        t=rng.uniform(0,tau)
        r=rng.uniform(.002,.008)
        b.ball((.086+.041*cos(t),-.079+.036*sin(t),.092),(r,r,.72*r),'rain',6,3)
    b.emit('leak test bath',par)
    b=Batch()
    # A partially deflated tube draped over the rim. One end pinned under water.
    ctrl=[(.125,.044,.081),(.079,.118,.097),(-.046,.125,.138),(-.201,.089,.174),
          (-.298,.103,.151),(-.425,.082,.041),(-.51,.001,.022),(-.533,-.11,.019),
          (-.413,-.171,.017),(-.313,-.118,.046),(-.225,-.08,.145),(-.157,-.07,.162),
          (-.089,-.051,.099),(.056,-.073,.054),(.126,-.04,.06)]
    pts=spline(ctrl+[ctrl[0]],6)[:-1]
    b.path(pts,.017,'tar',9,loop=True)
    b.path([q+.015*Z for q in pts],.0019,'sole',4,loop=True)
    q=V(ctrl[4])
    b.rod(q,q+.049*Z,.005,'brass',8)
    b.rod(q+.042*Z,q+.057*Z,.006,'ink',8)
    q=V(ctrl[10])
    b.ball(q-.014*Y,(.019,.004,.016),'tobacco',8,4)
    b.ball(q-.016*Y,(.016,.004,.013),'gum',8,4)
    b.emit('leaking tube',par)
    # Cotton rag thrown over the other side
    b=Batch()
    rows=[]
    for k in range(21):
        t=k/20
        rr=.122+.118*min(1,t*2.22)+.029*t
        z=.087+.064*min(1,t*2.24)-.12*max(0,(t-.465)/.535)
        row=[]
        for l in range(16):
            a=-.49+.631*l/15+.074*sin(3*t)
            v=.009*sin(1.702*l+4*t)+.003*sin(4*l)
            row.append(V(((rr+v)*cos(a),(rr+v)*sin(a),z+v+.018*sin(4*a)*t**3)))
        rows.append(row)
    sheet(b,rows,'rag','sacking',.002)
    for i in [15,17]:
        b.path(rows[i],.0023,'indigo',4)
    flutter(b.emit('damp oily cloth',par),.024,.142,.018,-.017,.014,8)

def pavement_kit():
    greasy_marks()
    water=paint('suds',(.088,.119,.133),.145,.32)
    bs=craft.principled(water)
    bs.inputs['Coat Weight'].default_value=.515
    bs.inputs['Coat Roughness'].default_value=.055
    par=group('puncture repair',-4.92,-3.58,0)
    puncture_bath(par)
    b=Batch()
    # A worn casing left flat, beading and cuts
    b.turn((0,0,0),Z,[(0,.317),(.003,.338),(.011,.351),(.026,.349),(.038,.341),(.04,.33),(.039,.315),(.036,.31),(.031,.317),(.012,.319),(.004,.31)],
        ['gum','gum','tar','gum','tar','sole','gum','iron','tar','ink','gum'],64,False,True)
    b.turn((0,0,0),Z,[(.037,.315),(.04,.317),(.04,.324)],'tobacco',64,False)
    for i in range(2):
        a=2.8+i*.056
        b.rod((.313*cos(a),.313*sin(a),.036),(.342*cos(a),.342*sin(a),.043),.003,'ivory',5)
    # The old casing has set out of round.
    b.v=[(x+.014*sin(18*y),y,.98*z+.017*max(0,sin(8*x+3*y))) for x,y,z in b.v]
    b.emit('takeoff tyre',par,(.536,.463,0))
    b=Batch()
    # Tool roll emptied, a long floor pump laid down with hose trailing
    p=V((.171,-.392,.038))
    axis=V((.974,.226,0)).normalized()
    perp=V((-axis.y,axis.x,0))
    b.turn(p,axis,[(-.013,.033),(0,.036),(.036,.037),(.041,.026),(.047,.023),(.408,.024),(.412,.028),(.428,.028),(.434,.012),(.561,.01)],['ink','tin','tin','ivory','red','brass','wire','ink','nickel'],12)
    for k in [.061,.078,.312,.359,.382]:
        b.rod(p+k*axis,p+(k+.006)*axis,.025,'ivory' if k<.32 else 'brass',9,cap=False)
    end=p+.561*axis
    b.turn(end,perp,[(-.123,.014),(-.116,.023),(-.04,.016),(-.017,.022),(.017,.022),(.043,.016),(.117,.023),(.12,.012)],['ash','oak','oak','tin','oak','ash','oak'],10)
    b.path([p,p-.076*axis+.054*perp,(-.123,-.355,.015),(-.182,-.427,.011),(.127,-.486,.012),(.47,-.425,.009)],.008,'tar',7,5)
    b.rod((.461,-.426,.01),(.519,-.422,.011),.012,'brass')
    tool(b,(-.356,-.244,.009),(.189,-.037,.004),1)
    tool(b,(-.451,-.335,.0156),(.138,.052,-.004),7)
    tool(b,(.397,-.192,.016),(-.118,.113,0),0)
    tool(b,(.434,-.054,.017),(-.059,.143,-.004),9)
    oiler(b,(-.341,.209,0))
    # Spokes pulled from the rim for reuse
    for i in range(7):
        q=V((-.395+.009*i,.334+.005*sin(i),.007+i*.0013))
        e=q+V((.292-.005*i,-.024*i,.0))
        b.rod(q,e,.0026,'wire' if i%3 else 'iron',4)
        b.rod(q,q+.013*Y,.003,'tin',5)
        b.rod(e,e-.017*X,.0048,'brass',5)
    tin(b,(-.236,-.362,.001),.047,.079,'ochre',True)
    b.rod((-.236,-.362,.055),(-.261,-.372,.151),.005,'oak',6)
    b.rod((-.236,-.362,.036),(-.236,-.362,.059),.0477,'canvas',18,cap=False)
    b.rod((-.239,-.361,.041),(-.239,-.361,.048),.048,'madder',18,cap=False)
    for i,(x,y,a) in enumerate([(-.373,-.417,.3),(-.1,-.265,-.41),(.036,-.303,.17),(.24,-.214,-.59),(.3,-.271,-.21),(.542,-.098,.7)]):
        b.box((x,y,.004),(.092,.063,.006),'sacking' if i%3 else 'rust',.001,a)
        if i%3:
            b.rod((x,y,.007),(x,y,.009),.027,'peach',11)
            b.rod((x,y,.009),(x,y,.012),.021,'gum',11)
    b.emit('dropped pump and repair kit',par)
    b=Batch()
    rimmed_box(b,(0,0,0),.223,.149,.056,'marine')
    for j in range(3):
        p=V((-.075+j*.073,-.012+.018*sin(j*2),.015))
        tin(b,p,.034,.055+.009*j,['red','tin','ochre'][j],j==2)
        b.rod(p+Z*.024,p+Z*.039,.035,'flax',16,cap=False)
    for i in range(4):
        p=V((.064+i*.009,.026,.033))
        b.rod(p,p+V((-.079+i*.038,.007,.114+.025*sin(i))),.0047,'wire' if i%2 else 'oak',6)
    b.emit('open cement kit',par,(1.164,.691,0),(0,0,-.326))
    b=Batch()
    # A second scatter right under the wheel in S2
    tool(b,(-3.811,-3.037,.009),(.186,.053,0),1)
    tool(b,(-3.56,-2.878,.011),(.128,-.106,.003),7)
    tool(b,(-3.494,-3.134,.017),(.209,.084,.003),3)
    for i in range(6):
        p=V((-3.793+.052*i,-3.119+.049*sin(i*6.99),.002))
        b.rod(p,p+.003*Z,.022,'ochre' if i%2 else 'rust',11)
        b.rod(p+.003*Z,p+.005*Z,.017,'gum',10)
    b.emit('more patches',pos=(0,0,Z0))
    b=Batch()
    rows=[]
    for k in range(25):
        row=[]
        for l in range(24):
            x=k/24-.5
            y=l/23-.5
            wave=sin(19*x+4*sin(y*3)+9*y)
            z=.005+.035*(1-2*abs(x))+.015*wave+.013*cos(24*y-7*x+1.4*wave)-.024*abs(y)
            row.append(V((x*.253+.026*cos(y*6)+.007*sin(x*19+y*7),y*.18+.024*sin(x*7)+.013*cos(5*y),max(.002,z))))
        rows.append(row)
    sheet(b,rows,'rag','rag',.0023)
    for i in (3,5,21):
        b.path(rows[i],.0017,'madder' if i==3 else 'canvas',4)
    b.path([r[3] for r in rows],.0018,'stamp',4)
    for i in range(3,23,3):
        p=rows[i][0]
        b.rod(p,p-.01*Y+.002*X,.0017,'rag',4)
    b.emit('crumpled oily rag',par,(1.647,.674,0),(0,0,.41))


# Scene entry point
# ----------------------------------------------------------------
def build():
    global C,R,WHEELS
    C=bpy.data.collections.new('CYCLES')
    bpy.context.scene.collection.children.link(C)
    R=random.Random(SEED)
    WHEELS={}
    palette()
    age_materials()
    market_palette()
    paint('peel',(.714,.18,.016),.424)
    rainfinish()
    paint('silt',(.407,.278,.155),.62)
    paint('ochre mud',(.229,.119,.043),.43)
    paint('flaking oxide',(.408,.087,.027),.526,.18)
    paint('brick',(.421,.063,.023),.365,.17,True)
    worn(M['brick'],'paint')
    for i in range(len(RIDES)):load(bike(i),i)
    bench()
    rack()
    fallen_stock()
    low_stool()
    pavement_kit()
