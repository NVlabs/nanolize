"""TERN / line handler. Metres in local ship axes with DRUM at the origin.
+X is the cheek towards the camera. +Y is deployment. All moving parts use
the S3 clock, including the bends in the tensioned line through the head.
"""
import math
from math import sin, cos, pi, tau, radians, atan2, asin, exp
from random import Random
import bpy
from mathutils import Vector as V, Quaternion as Q
import base, craft

SEED=178013
BAYS=24
MAST_HALF=.23
INDEX_COUNT=64
RIM_STATIONS=48
SPLITS=3
CHEEK_BOLTS=8
LOOMS=4
INSPECTION_W=1150.
SERVICE_W=15.
ORIGIN=V(base.DRUM)
EXIT=V(base.EXIT)-ORIGIN
ROOT=V(base.REEL_ROOT)-ORIGIN
HOOP=V(base.REEL_HOOP)-ORIGIN
R=base.HOOP_R
D=base.LINE_D
DR=base.DRUM_R
SPEED=base.PAYOUT
F1,F2=-362,364
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
O=V((0,0,0))
# Radii are measured to the line centre, signs give the sense of the wrap.
WHEELS=(
    ('Traverse',.237,DR+.044,.044),
    ('Encoder',.388,.309,-.066),
    ('Strain',.505,.105,.052),
    ('Fairlead',.641,.109,-.042),
    ('Straightener',.716,.032,.032),
)
PIVOT=V((0,.391,.105))
YOKE=Y*.829
SPLIT_ZERO=1.13
KICK=((1,0.),(14,.035),(24,.99),(28,1.),(43,-.49),(59,.22),(75,-.081),(90,.029),(110,0.))
DEFLECT=.085
WINDINGS=12


LEAD_TURNS=28
LIVE_STEPS=96
RESERVE_TURNS=34
PULLEY_STEPS=16
MOTOR_BOLTS=10
ROOT_BOLTS=8
ENCODER_COUNT=24
YOKE_R=.158
RETRACTOR_FEED=.028  # tangential feed offset from the spring axis

col=None
mats={}
def rad(a): return V((cos(a),0,sin(a)))
def yz(a): return V((0,cos(a),sin(a)))

def palette():
    def mat(n,c,metal=.0,r=.36,emit=0):
        m=bpy.data.materials.new('REEL_'+('EMIT_' if emit else '')+n)
        m.diffuse_color=(*c,1)
        b=craft.principled(m)
        b.inputs['Base Color'].default_value=(*c,1)
        b.inputs['Metallic'].default_value=metal
        b.inputs['Roughness'].default_value=r
        if emit:
            b.inputs['Emission Color'].default_value=(*c,1)
            b.inputs['Emission Strength'].default_value=emit
            m.cycles.emission_sampling='NONE'
        else:
            craft.vary(m,hue=.008,value=.175,rough=.14,scale=12.,seed=len(mats)*.73)
        mats[n]=m
    mat('nickel',(.46,.46,.441),.75,.29)
    mat('rim',(.66,.647,.604),.92,.182)
    mat('invar',(.24,.233,.225),.74,.34)
    mat('black',(.025,.029,.035),.29,.38)
    mat('basalt',(.076,.085,.103),.56,.31)
    mat('ivory',(.66,.589,.45),.13,.41)
    mat('witness',(.81,.77,.63),.05,.43)
    mat('primer',(.159,.050,.026),.32,.447)
    mat('kapton',(.65,.288,.064),.66,.235)
    mat('foil',(.38,.35,.385),.83,.253)
    mat('strand',(.41,.436,.458),.18,.49)
    mat('weave',(.73,.685,.565),.07,.525)
    mat('bushing',(.37,.205,.08),.68,.25)
    mat('sleeve',(.082,.07,.069),.03,.48)
    mat('guide',(.34,.405,.433),.34,.31)
    mat('tool_steel',(.087,.103,.127),.55,.355)
    mat('burnished',(.465,.456,.438),.755,.268)
    for name in ('tool_steel','burnished'):turned_finish(mats[name])
    mat('Inspection',(1.,.925,.82),emit=6)
    mat('Bench',(1.,.42,.116),emit=6)
    mat('brass_tape',(.454,.374,.204),.55,.343)
    mat('old_enamel',(.394,.39,.343),.18,.43)
    mat('cold_plate',(.617,.684,.716),.25,.36)
    mat('oxide',(.055,.075,.135),.72,.33)
    mat('sealant',(.024,.021,.020),.14,.315)
    mat('jacket',(.802,.766,.635),.05,.431)
    mat('Index_OK',(.152,.675,.4),.11,.256,1.)
    craft.principled(mats['Index_OK']).inputs['Base Color'].default_value=(.018,.064,.042,1)
    mat('tin_braid',(.639,.643,.658),.82,.249)
    mat('jacket_grey',(.4,.418,.445),.35,.375)
    craft.principled(mats['jacket_grey']).inputs['Coat Weight'].default_value=.23

def turned_finish(m):
    """Narrow changes of gloss left by the facing tool on axis-X parts."""
    b=craft.principled(m)
    nt=m.node_tree
    new,wire=nt.nodes.new,nt.links.new
    tangent=new('ShaderNodeTangent')
    tangent.direction_type='RADIAL'
    tangent.axis='X'
    wire(tangent.outputs[0],b.inputs['Tangent'])
    b.inputs['Anisotropic'].default_value=.39
    mask=new('ShaderNodeVectorMath')
    mask.operation='MULTIPLY'
    mask.inputs[1].default_value=(0,1,1)
    wire(new('ShaderNodeTexCoord').outputs['Object'],mask.inputs[0])
    length=new('ShaderNodeVectorMath')
    length.operation='LENGTH'
    wire(mask.outputs[0],length.inputs[0])
    n=new('ShaderNodeTexNoise')
    n.noise_dimensions='1D'
    n.inputs['Scale'].default_value=314
    n.inputs['Detail'].default_value=1.2
    wire(length.outputs['Value'],n.inputs['W'])
    rough=b.inputs['Roughness']
    offset=new('ShaderNodeMath')
    offset.operation='MULTIPLY_ADD'
    wire(n.outputs['Fac'],offset.inputs[0])
    offset.inputs[1].default_value=.26
    offset.inputs[2].default_value=-.13
    mix=new('ShaderNodeMath')
    mix.operation='ADD'
    wire(rough.links[0].from_socket,mix.inputs[0])
    wire(offset.outputs[0],mix.inputs[1])
    wire(mix.outputs[0],rough)


def link(name,data,p):
    ob=bpy.data.objects.new('REEL_'+name,data)
    col.objects.link(ob)
    ob.location=ORIGIN+V(p)
    return ob

def basis(d):
    n=V(d).normalized()
    u=n.orthogonal().normalized() if abs(n.x)<.99999 else Y.copy()
    if n.x==1: u=Y.copy()
    elif n.y==1: u=Z.copy()
    elif n.z==1: u=X.copy()
    else: u=(u-n*n.dot(u)).normalized()
    return u,n.cross(u),n

class Part:
    """Merge rigid details by mechanical assembly. No scene operators or modifiers."""
    def __init__(self,name):
        self.name=name
        self.v=[]; self.f=[]; self.material=[]; self.smooth=[]; self.keys=[]
    def face(self,f,m,s=False):
        self.f.append(f)
        if m not in self.keys:self.keys.append(m)
        self.material.append(self.keys.index(m))
        self.smooth.append(s)
    def finish(self,p=O,parent=None,parent_p=O):
        p=V(p)
        me=bpy.data.meshes.new('REEL_'+self.name)
        me.from_pydata([v-p for v in self.v],[],self.f)
        for key in self.keys: me.materials.append(mats[key])
        me.polygons.foreach_set('material_index',self.material)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=link(self.name,me,p)
        if parent:
            ob.parent=parent
            ob.location=p-V(parent_p)
        return ob
    def strip(self,n,j,k,m,smooth,closed=True):
        for i in range(n if closed else n-1):
            h=(i+1)%n
            self.face((j+i,j+h,k+h,k+i),m,smooth)
    def turn(self,p,d,profile,m,n=48,closed=True,ang=(0,tau),smooth=True):
        # Profile is a list of (axial distance, radius) from back to front.
        p=V(p); u,v,w=basis(d)
        j=len(self.v)
        full=ang[1]-ang[0]>=tau-.00001
        size=n if full else n+1
        dirs=[cos(a)*u+sin(a)*v for a in (ang[0]+(ang[1]-ang[0])*i/n for i in range(size))]
        for z,r in profile:
            c=p+w*z
            self.v.extend(c+b*r for b in dirs)
        for t in range(len(profile) if closed else len(profile)-1):
            h=(t+1)%len(profile)
            self.strip(size,j+size*t,j+size*h,m,smooth and abs(profile[h][0]-profile[t][0])>1e-6,full)
        if not closed:
            self.face(tuple(range(j+size-1,j-1,-1)),m)
            self.face(tuple(range(len(self.v)-size,len(self.v))),m)
        if not full:
            self.face(tuple(j+size*k for k in range(len(profile))),m)
            self.face(tuple(j+size*k+size-1 for k in reversed(range(len(profile)))),m)
    def rod(self,p,q,r,m,n=12,r2=None,be=0):
        p,q=V(p),V(q); l=(q-p).length
        r2=r if r2 is None else r2
        h=[(0,r),(l,r2)] if not be else [(0,r-be),(be,r),(l-be,r2),(l,r2-be)]
        self.turn(p,q-p,h,m,n,False,smooth=n>8)
    def ring(self,p,d,ri,ro,w,m,n=48,be=0,ang=(0,tau)):
        a=w/2
        pr=[(-a,ro),(a,ro),(a,ri),(-a,ri)] if not be else [
            (-a,ro-be),(-a+be,ro),(a-be,ro),(a,ro-be),(a,ri+be),(a-be,ri),(-a+be,ri),(-a,ri+be)]
        self.turn(p,d,pr,m,n,True,ang)
    def prism(self,p,u,v,poly,t,m,be=0):
        p,u,v=V(p),V(u),V(v)
        w=u.cross(v).normalized()
        n=len(poly); j=len(self.v)
        rows=[(-t/2,0),(t/2,0)] if not be else [(-t/2,be),(-t/2+be,0),(t/2-be,0),(t/2,be)]
        for h,b in rows:
            for i,(x,y) in enumerate(poly):
                if b:
                    a=V(poly[i])-V(poly[i-1]); c=V(poly[(i+1)%n])-V(poly[i])
                    a.normalize(); c.normalize()
                    k=b/(1+a.dot(c))
                    x-=(a.y+c.y)*k; y+=(a.x+c.x)*k
                self.v.append(p+u*x+v*y+w*h)
        for k in range(len(rows)-1):self.strip(n,j+n*k,j+n*(k+1),m,False)
        self.face(tuple(range(j+n-1,j-1,-1)),m)
        self.face(tuple(range(len(self.v)-n,len(self.v))),m)
    def box(self,p,sz,m,b=0,rot=None,ch=0):
        a,c,t=sz[0]/2,sz[1]/2,sz[2]
        u,v=(rot@X,rot@Y) if rot else (X,Y)
        h=min(max(ch,b*1.4),.88*min(a,c))
        poly=[(-a,-c),(a,-c),(a,c),(-a,c)] if not h else [
             (-a+h,-c),(a-h,-c),(a,-c+h),(a,c-h),(a-h,c),(-a+h,c),(-a,c-h),(-a,-c+h)]
        self.prism(p,u,v,poly,t,m,b)
    def bar(self,p,q,width,depth,m,b=.001,up=Z):
        p,q=V(p),V(q); w=(q-p).normalized()
        u=V(up).cross(w).normalized()
        if u.length<.001:u=w.orthogonal().normalized()
        v=w.cross(u)
        a,c=width/2,depth/2
        self.prism((p+q)/2,u,v,[(-a,-c),(a,-c),(a,c),(-a,c)],(q-p).length,m,b)
    def tube(self,points,r,m,n=8):
        pts=[V(p) for p in points]
        first=len(self.v)
        for i,p in enumerate(pts):
            d=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            if i==0:u=d.orthogonal().normalized()
            v=d.cross(u).normalized();u=v.cross(d)
            self.v.extend(p+r*(u*cos(tau*k/n)+v*sin(tau*k/n)) for k in range(n))
            if i:self.strip(n,first+(i-1)*n,first+i*n,m,True)
    def wire(self,pts,r,m,steps=6,n=8):
        p=[V(v) for v in pts];path=[]
        for i in range(len(p)-1):
            a,b,c,d=p[max(i-1,0)],p[i],p[i+1],p[min(i+2,len(p)-1)]
            for k in range(steps):
                t=k/steps
                path.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3))
        self.tube(path+[p[-1]],r,m,n)
    def bolt(self,p,d,r=.009,worn=False):
        p=V(p); d=V(d).normalized()
        self.rod(p-.0015*d,p+.18*r*d,1.27*r,'invar',12)
        self.rod(p+.14*r*d,p+.91*r*d,r,'rim' if worn else 'nickel',6,be=r*.14)
        self.rod(p+.91*r*d,p+.93*r*d,r*.48,'black',6)

def keys(block,linear=False):
    ac=block.animation_data.action
    ac.name='REEL_'+block.name.removeprefix('REEL_')+'_Travel'
    if linear:
        for fc in ac.fcurves:
            fc.extrapolation='LINEAR'
            for k in fc.keyframe_points:k.interpolation='LINEAR'
    base.sync(block,'S3')
    return block

def spin(ob,rate,offset=0):
    for f in (F1,F2):
        ob.rotation_euler.x=offset+(f-1)*rate/base.FPS
        ob.keyframe_insert('rotation_euler',index=0,frame=f)
    return keys(ob,True)
def traverse(f):
    return (f-54)*SPEED*D/(tau*DR*base.FPS)
def slide(ob):
    start=ob.location.x
    for f in (F1,F2):
        ob.location.x=start+traverse(f)
        ob.keyframe_insert('location',index=0,frame=f)
    return keys(ob,True)

def mast():
    m=Part('Base_lug')
    y=ROOT.y
    m.box((0,y+.052,0),(.85,.104,.85),'invar',.005,ch=.1)
    m.rod((0,y+.1,0),(0,y+.28,0),.382,'ivory',32,.345,.006)
    for i in range(ROOT_BOLTS):
        m.bolt(ROOT+.102*Y+.411*rad(i*tau/ROOT_BOLTS+.32),Y,.024)
    m.finish()
    m=Part('Lattice')
    start,end=y+.257,-.441
    corner=[V((dx*MAST_HALF,0,dz*MAST_HALF)) for dx,dz in [(1,1),(-1,1),(-1,-1),(1,-1)]]
    for p in corner:m.rod(p+start*Y,p+end*Y,.019,'nickel',10)
    for k in range(BAYS+1):
        step=(end-start)/BAYS
        h=start+k*step
        for i,p in enumerate(corner):
            q=corner[i-1]
            m.rod(p+h*Y,q+h*Y,.012,'ivory',8)
            m.rod(p+(h-.023)*Y,p+(h+.023)*Y,.026,'invar',8)
            if k<BAYS:
                a,b=(p,q) if (k+i)%2 else (q,p)
                m.rod(a+h*Y,b+(h+step)*Y,.009,'ivory' if i%2==0 else 'nickel',8)
                m.rod(b+h*Y,a+(h+step)*Y,.0035,'bushing',6)
    m.finish()
    lattice_hinges(corner,start,step)
    service_feed(start,step)
    m=Part('Power_conduit')
    m.rod(Y*start,Y*(end+.02),.043,'basalt',16)
    for k in range(BAYS+1):
        h=start+step*k
        if not k%3:
            m.rod((h-.026)*Y,(h+.026)*Y,.052,'nickel',12)
            m.rod(h*Y,corner[(k//3)%4]+h*Y,.009,'invar',8)
    m.finish()

def gear():
    m=Part('Cradle')
    m.box((0,-.43,0),(.674,.078,.586),'invar',.008,ch=.08)
    m.box((-.29,-.085,0),(.066,.718,.505),'basalt',.006,ch=.07)
    m.box((-.13,.323,-.093),(.49,.054,.307),'basalt',.004)
    drive_board()
    for s in [-1,1]:
        m.bar((.262,-.418,s*.232),(.264,-.054,s*.03),.059,.04,'ivory',.003,X)
        m.bar((-.28,-.408,s*.23),(-.271,.25,s*.238),.047,.038,'nickel',.002,X)
    m.ring(-.285*X,X,.051,.074,.084,'invar',32,.002)
    m.finish()

def root_hardware():
    m=Part('Base_interlock')
    root=ROOT+.235*Y
    m.ring(root,Y,.333,.392,.049,'basalt',64,.003)
    m.ring(root+.027*Y,Y,.336,.377,.024,'nickel',64,.002)
    m.ring(root-.047*Y,Y,.358,.389,.03,'invar',64,.002)
    for j in range(4):
        a=j*pi/2
        c=root+.353*rad(a)
        d=rad(a+pi/2)
        m.box(c,(.088,.154,.148),'ivory',.006,Q(Y,-a))
        m.rod(c-.041*d+.085*Y,c+.041*d+.085*Y,.029,'basalt',12,be=.002)
        for k in (-1,1):
            m.bolt(c+.043*rad(a)+d*.038,rad(a),.011)
        m.bar(ROOT+.104*Y+.28*rad(a),ROOT+.19*Y+.349*rad(a),.077,.045,'nickel',.002,d)
    m.finish(ROOT)

def lattice_hinges(corners,start,step):
    m=Part('Hinge_pins')
    for k in range(1,BAYS):
        y=start+step*k
        for i,p in enumerate(corners):
            c=p+y*Y
            d=p.normalized()
            a=(corners[i-1]-p).normalized()
            m.rod(c-.027*d,c+.033*d,.022,'ivory',8)
            m.rod(c+.031*d,c+.043*d,.016,'nickel',8)
            if k>BAYS-4:
                m.bolt(c+.043*d,d,.009)
                m.rod(c-.026*Y,c-.04*Y,.024,'bushing',12)
                m.rod(c+.026*Y,c+.042*Y,.024,'basalt',12)
                m.rod(c+.02*a,c+.055*a,.013,'basalt',10)
                m.rod(c+.046*a,c+.061*a,.014,'nickel',10)
            # At each crossing a captured eye keeps the fine diagonal from chafing.
            mid=(corners[i-1]+p)*.5+(y+.5*step)*Y
            m.rod(mid-.011*d,mid+.011*d,.014,'invar',6)
            if k==BAYS-1:
                d2=(corners[i-1]+p).normalized()
                m.bolt(mid+.011*d2,d2,.007)
                brace=((corners[i-1]-p)*(1 if (k+i)%2 else -1)+Y*step).normalized()
                m.rod(mid-.066*brace,mid-.036*brace,.0102,'bushing',12)
                m.rod(mid+.036*brace,mid+.056*brace,.0102,'invar',12)
    m.finish()

def service_feed(start,step):
    m=Part('Conduit_tails')
    for j in range(2):
        a=1.12-.47*j
        m.wire([V((0,start+k*step,0))+rad(a+.042*sin(.71*k))*(.054+.009*sin(2*k)) for k in range(BAYS+1)],
               .0065,'sleeve' if j else 'guide',3,7)
    for k in range(2,BAYS,3):
        p=(start+step*k)*Y
        m.ring(p,Y,.041,.066,.02,'invar',12)
        m.ring(p-.018*Y,Y,.042,.056,.006,'kapton',12)
    m.finish()

def generator():
    # A corrugated thermal blanket pulled over a cylindrical motor, held
    # down at seam and belt positions, with broad axial folds between them.
    m=Part('Generator_blanket')
    m.rod(-.625*X,-.317*X,.169,'basalt',44,be=.007)
    m.rod(-.383*X,-.319*X,.192,'invar',40,be=.005)
    m.ring(-.324*X,X,.183,.217,.031,'nickel',48,.002)
    for j in range(MOTOR_BOLTS):
        m.bolt(-.339*X+.202*yz((j+.5)*tau/MOTOR_BOLTS),-X,.009)
    nx,ny=46,84
    first=len(m.v)
    for i in range(nx+1):
        t=i/nx
        x=-.618+.249*t
        for j in range(ny):
            u=j*tau/ny
            h=sin(pi*t)**.61
            r=.175+h*(.007+.003*sin(8*u+4*sin(t*3.48))+.0038*sin(17*u-12*t+cos(25*t+3*u))
                       +.001*sin(36*u+23*t+sin(18*t))+.002*sin(6*u+27*t))
            r-=.006*exp(-((t-.66+.009*cos(4*u))/.06)**2)
            m.v.append(x*X+r*yz(u))
        if i:
            a=first+(i-1)*ny
            m.strip(ny,a,a+ny,'kapton' if i<5 or i>41 or i in (29,30,31) else 'foil',True)
    for x in [-.609,-.454,-.374]:
        m.ring(x*X,X,.17,.182,.015,'bushing',64,.0015)
        m.ring((x+.007)*X,X,.175,.184,.004,'invar',64,.0008)
    m.rod(-.629*X,-.614*X,.164,'foil',40,be=.003)
    m.ring(-.625*X,X,.113,.131,.018,'invar',44,.003)
    m.rod(-.644*X,-.621*X,.084,'basalt',24,be=.004)
    m.box((-.645,-.001,-.021),(.031,.102,.092),'nickel',.004,ch=.01)
    for i in (-1,1):
        c=V((-.663,i*.026,-.025))
        m.rod(c+.009*X,c-.026*X,.017,'invar',12,be=.001)
        m.wire([c-.022*X,c-.05*X,(-.735,-.052,-.014+i*.024),(-.689,-.196,-.023+i*.021),
                (-.412,-.247,-.133+i*.027),(-.291,-.236,-.125+i*.024)],.009,'sleeve' if i>0 else 'guide')
    m.finish()


# Small engraved dial figures. Points are in a 6 by 10 unit grid.
GLYPHS={
 '0':[(1,0),(0,1),(0,9),(1,10),(5,10),(6,9),(6,1),(5,0),(1,0)],
 '1':[(0,7),(3,10),(3,0)],'2':[(0,8),(1,10),(5,10),(6,9),(6,7),(0,1),(0,0),(6,0)],
 '3':[(0,10),(6,10),(3,6),(5,6),(6,5),(6,1),(5,0),(0,0)],
 '4':[(5,0),(5,10),(0,4),(0,3),(6,3)],'5':[(6,10),(0,10),(0,6),(5,6),(6,5),(6,1),(5,0),(0,0)],
 '6':[(6,10),(2,10),(0,8),(0,1),(1,0),(5,0),(6,1),(6,4),(5,5),(0,5)],
 '7':[(0,10),(6,10),(2,0)],'8':[(1,5),(0,6),(0,9),(1,10),(5,10),(6,9),(6,6),(5,5),(1,5),(0,4),(0,1),(1,0),(5,0),(6,1),(6,4),(5,5)],
 '9':[(0,0),(4,0),(6,2),(6,9),(5,10),(1,10),(0,9),(0,6),(1,5),(6,5)],
 'A':[(0,0),(0,7),(3,10),(6,7),(6,0),None,(0,4),(6,4)],
 'B':[(0,0),(0,10),(4,10),(6,8),(6,7),(4,5),(0,5),(4,5),(6,3),(6,2),(4,0),(0,0)],
 'R':[(0,0),(0,10),(5,10),(6,9),(6,6),(5,5),(0,5),(2,5),(6,0)],
 'P':[(0,0),(0,10),(5,10),(6,9),(6,5),(5,4),(0,4)],'L':[(0,10),(0,0),(6,0)],
 'K':[(0,10),(0,0),None,(0,4),(6,10),None,(2,6),(6,0)],'E':[(6,10),(0,10),(0,0),(6,0),None,(0,5),(5,5)],
 '-':[(1,5),(5,5)]
}

def etch(m,p,u,v,s,text,mat):
    j=0
    for symbol in text:
        last=None
        for pt in GLYPHS[symbol]:
            if pt is None:
                last=None
                continue
            a=p+u*s*((pt[0]-3)/10+(j-(len(text)-1)*.5)*.91)+v*s*(pt[1]/10-.5)
            if last is not None:
                m.bar(last,a,.119*s,.00065,mat,0,u.cross(v))
            last=a
        j+=1

def annulus_mark(m,x,inner,outer,a,b,mat,count,wobble=0):
    """Thin oxide, lap marks and dry lubricant on an X-facing machined flat.
    Wobble affects the ragged film edges only. Machined channels stay true."""
    first=len(m.v)
    for i in range(count+1):
        t=i/count
        k=a+(b-a)*t
        if wobble:
            alpha=sin(pi*t)**.42*(.75+.14*cos(51*k)+.10*sin(17*k+1.4))
            r1=inner+wobble*.25*sin(k*22)
            r2=r1+(outer-inner)*alpha
        else:r1,r2=inner,outer
        m.v.extend((x*X+r1*yz(k),x*X+r2*yz(k)))
        if i:
            j=first+i*2
            m.face((j-2,j-1,j+1,j),mat)

def brake_tracks(m):
    """Differential blueing beyond the index, score marks and pickup.
    The paint witness at zero stays readable across all three bands."""
    annulus_mark(m,.34659,.257,.269,.092,tau-.08,'oxide',144)
    annulus_mark(m,.34661,.296,.3023,.076,tau-.08,'oxide',144)
    # Interrupted where the tool lifted out of the cut.
    for i,(r,width,a,b,finish) in enumerate((
            (.219,.0015,.41,5.82,'sealant'),(.222,.00092,1.23,6.1,'rim'),
            (.225,.0018,.20,4.41,'invar'),(.252,.0013,.39,5.63,'sealant'),
            (.255,.0008,.935,6.15,'nickel'),(.260,.0017,.09,4.84,'burnished'),
            (.268,.0011,.618,5.36,'sealant'),(.297,.00125,.076,5.9,'rim'),
            (.300,.00155,.87,5.19,'invar'))):
        annulus_mark(m,.34678,r,r+width,a,b,finish,round((b-a)*25))
    # Shallow, closely spaced chatter marks at the two rubs, visible in glints.
    for a,b in ((.28,1.32),(2.68,3.97)):
        for i in range(3):
            r=.299+.0012*i
            annulus_mark(m,.34735,r,r+.00071,a+.081*i,b-.04*i,
                         'invar' if i==1 else 'nickel',24)
    # Torque lacquer fragments and bright corners pick out the serviced heads.
    for i in (1,3,4,6):
        u=yz(i*tau/8)
        v=yz(i*tau/8+pi*.5)
        p=.35925*X+.244*u
        m.bar(p+.004*v,p+.0095*v-.003*u,.0032,.00055,'old_enamel',0,X)
        m.bar(p-.0035*X+.009*v-.003*u,p-.011*X+.013*v-.004*u,.003,.001,'brass_tape',0,X)
        m.bar(p-.0123*X+.013*v-.004*u,p-.0123*X+.024*v-.007*u,.0036,.00065,'brass_tape',0,X)
        m.rod(p-.0001*X,p+.00046*X,.0042,'sealant',6)
        m.bar(p+.0005*X+.003*u,p+.0005*X+.006*u+.006*v,.0019,.0006,'rim',0,X)
    # Tool slips cross the original turning marks.
    rng=Random(SEED+122)
    for a in (.72,2.013,4.096,5.623):
        for j in range(6):
            k=a+.078*rng.random()
            p=.34699*X+rng.uniform(.224,.244)*yz(k)
            m.bar(p,p+yz(k+.45+rng.uniform(-.4,.3))*rng.uniform(.007,.021),
                  rng.uniform(.0007,.0021),.00041,'nickel' if j%2 else 'sealant',0,X)

def worn_casting(m,first,n):
    """Rub away the paint at the brake's lower lip, bolt shoulders and corners.
    Fit the chips to the actual bevel and continue on to the inset casting."""
    rng=Random(SEED+28)
    for i,offset,L in ((0,.19,.64),(1,.04,.28),(1,.72,.13),(2,.38,.49),
                       (3,.09,.18),(4,.17,.13),(4,.30,.035),(4,.59,.20),
                       (5,.33,.32),(7,.14,.11),(8,.45,.37),(9,.55,.22)):
        corners=[m.v[first+2*n+i],m.v[first+2*n+(i+1)%n],
                 m.v[first+3*n+i],m.v[first+3*n+(i+1)%n]]
        a,b,c,d=corners
        along=(d-c).normalized()
        inside=X.cross(along)
        start=len(m.v)
        steps=max(4,int((b-a).length*L/.0016))
        for j in range(steps+1):
            t=j/steps
            k=offset+L*t
            ba=a.lerp(b,k)
            lip=c.lerp(d,k)
            h=(.0026+.006*rng.random()**2)*sin(pi*t)**.53
            lift=.00028*X-.00011*inside
            m.v.extend((ba.lerp(lip,.32*rng.random())+lift,lip+lift,lip+inside*h+lift))
            if j:
                p=start+3*j
                m.face((p-3,p,p+1,p-2),'invar' if j%4 else 'nickel')
                m.face((p-2,p+1,p+2,p-1),'invar' if j%5 else 'burnished')

def hub_residue(m):
    # Seal compound has squeezed unevenly from the machined shoulders.
    for x,r,w,a,b in ((.36925,.095,.004,.23,1.01),(.36927,.094,.006,2.25,3.12),
                      (.36922,.094,.006,4.1,5.6),(.37164,.077,.009,1.46,2.22),
                      (.37163,.077,.008,3.32,4.21),(.38865,.051,.006,3.31,4.33)):
        annulus_mark(m,x,r,r+w,a,b,'sealant',28,.0018)
    # Broken raw aluminium edges on the original die-cast hub nut.
    for k in (1,2,4):
        a=k*pi/6
        p=.39775*X+.039*yz(a)
        m.bar(p,p+.005*yz(a+pi/2)-.001*yz(a),.003,.00075,'nickel',0,X)


def witness(m):
    # A hand-dragged paint mark crosses the lip. The nickel shows through
    # two sets of tool slips and the leading corner of the mark is missing.
    rng=Random(SEED+17)
    for x,lo,hi in [(.3421,.101,.209),(.3467,.211,.270),(.34865,.27,.296)]:
        n=round((hi-lo)/.002)
        base_index=len(m.v)
        for i in range(n+1):
            r=lo+(hi-lo)*i/n
            z=-.0035+(r-.1)*.024+.00085*sin(r*100)
            for sign in (-1,1):
                chip=.002*rng.random()
                if sign==1:
                    chip+=.011*exp(-((r-.255)/.005)**2)
                else:
                    chip+=.004*exp(-((r-.13)/.002)**2)+.006*exp(-((r-.287)/.004)**2)
                m.v.append(V((x,r,z+sign*(.0174-chip))))
            j=base_index+i*2
            if i:m.face((j-2,j,j+1,j-1),'ivory')
    for y,z in [(.265,.017),(.159,.014)]:
        for k in range(3):
            a=y-.004*k
            p=(.3474 if a>.21 else .34255)*X+a*Y+(z+rng.uniform(-.002,.002))*Z
            q=p-(.009+.004*k)*Y-rng.uniform(.013,.029)*Z
            m.bar(p,q,.0024 if not k else .00155,.00063,'sealant' if k==0 else 'invar',0,X)
    for i in range(13):
        t=rng.uniform(.11,.206)
        p=.3426*X+t*Y+rng.uniform(-.015,.013)*Z
        m.bar(p,p+rng.uniform(.004,.012)*Y+.001*Z,rng.uniform(.001,.003),.0004,'basalt',0,X)

def hub(m):
    m.rod(.302*X,.369*X,.102,'burnished',88,be=.006)
    m.ring(.368*X,X,.076,.094,.007,'invar',88,.0015)
    m.ring(.371*X,X,.059,.076,.011,'black',88,.0015)
    m.ring(.377*X,X,.049,.061,.023,'rim',88,.002)
    m.rod(.368*X,.382*X,.0495,'basalt',64,be=.003)
    m.ring(.389*X,X,.019,.043,.017,'bushing',12,.002)
    m.ring(.396*X,X,.013,.0195,.009,'nickel',40,.001)
    m.rod(.38*X,.391*X,.0137,'black',32)
    for i in range(6):
        a=(i+.45)*tau/6
        m.bolt(.3714*X+.085*yz(a),X,.0066)
        m.box(.388*X+.057*yz(a),(.002,.009,.006),'invar',0,Q(X,a))
        if i%2==0:
            p=.397*X+.039*yz(a)
            m.rod(p-.002*X,p+.004*X,.0038,'black',12)
    # Lockwire through the drilled hub nut, secured to one of the outer screws.
    m.wire([(.397,.031,.016),(.404,.04,.025),(.397,.058,.03),(.386,.071,.037),(.375,.077,.039)],.00142,'rim',6)
    m.wire([(.398,.031,.017),(.402,.039,.024),(.395,.057,.029),(.384,.071,.036),(.375,.077,.039)],.0013,'nickel',6)

def index_plate(m):
    m.ring(.325*X,X,.209,.306,.043,'tool_steel',144,.0035)
    m.ring(.33*X,X,.295,.31,.027,'rim',144,.002)
    m.ring(.347*X,X,.27,.296,.003,'oxide',144,.0006)
    m.ring(.3465*X,X,.213,.218,.003,'nickel',144,.0006)
    m.ring(.347*X,X,.263,.267,.003,'invar',144)
    m.ring(.337*X,X,.307,.311,.004,'invar',144,.0008)
    m.ring(.319*X,X,.307,.311,.006,'invar',144,.001)
    for i in range(CHEEK_BOLTS):
        a=i*tau/CHEEK_BOLTS
        u,v=yz(a),yz(a+pi/2)
        # Flared cast spokes and raised flanges.
        points=[(.086,-.037),(.118,-.024),(.185,-.018),(.221,-.032),(.221,.032),(.185,.018),(.118,.024),(.086,.037)]
        m.prism(.326*X,u,v,points,.032,'invar',.0026)
        if i:
            m.bar(.342*X+.1*u,.342*X+.209*u,.012,.007,'nickel',.0018,X)
        m.ring(.347*X+.244*u,X,.008,.0175,.004,'black',20,.0007)
        m.bolt(.349*X+.244*u,X,.011,i in (1,3,4,6))
        for s in [-1,1]:
            p=.3465*X+.241*yz(a+s*.245)
            m.ring(p,X,.006,.008,.0014,'invar',16)
            m.rod(p-.0006*X,p+.0008*X,.0064,'black',16)
        if i!=0:
            etch(m,.34663*X+.237*yz(a+.3927),-yz(a+.3927+pi/2),yz(a+.3927),.0145,f'{i*8+4:02}','guide')
    for i in range(1,INDEX_COUNT):
        a=i*tau/INDEX_COUNT
        m.box(.34885*X+(.283 if i%4==0 else .288)*yz(a),(.0011,.021 if i%4==0 else (.013 if i%2==0 else .008),.0047 if i%4==0 else .0039),
              'old_enamel' if i%4==0 else ('invar' if i in (5,23,29,30,35,36,45,57) else 'guide'),0,Q(X,a))
    # Two polished arcs on the outer running track, broken at the brake side.
    for a,b in [(.18,1.77),(2.51,4.08)]:
        m.ring(.3466*X,X,.298,.302,.0013,'rim',40,ang=(a,b))
    brake_tracks(m)
    witness(m)
    hub(m)
    hub_residue(m)

def reel():
    m=Part('Drum_and_index')
    m.rod(-.224*X,.224*X,DR-D*1.21,'invar',80)
    for s in [-1,1]:
        m.rod(.21*s*X,.23*s*X,.265,'basalt',96,be=.003)
        m.ring(.22*s*X,X,.248,.273,.026,'nickel',96,.002)
        m.ring(.22*s*X,X,.272,.275,.008,'invar',96,.001)
    m.rod(-.253*X,.345*X,.049,'invar',48,be=.004)
    m.rod(.294*X,.31*X,.083,'basalt',64,be=.003)
    index_plate(m)
    spin(m.finish(),-SPEED/DR,.31)
    m=Part('Bearing_case')
    m.ring(.266*X,X,.050,.078,.043,'guide',56,.003)
    m.ring(.289*X,X,.052,.069,.006,'black',48,.0015)
    m.finish()

def pointer():
    """Fixed datum for the moving index. No part enters the swept annulus."""
    m=Part('Zero_pickoff')
    a=2.61
    u,v=yz(a),yz(a+pi/2)
    def at(x,r,k=0):
        return X*x+u*r+v*k
    m.bar(at(.264,.39),at(.264,.31),.05,.052,'invar',.003,X)
    m.box(at(.321,.346),(.118,.048,.05),'basalt',.003,Q(X,a))
    m.box(at(.324,.342),(.08,.052,.039),'guide',.003,Q(X,a))
    tongue=[(.271,0),(.313,-.016),(.357,-.016),(.365,-.008),(.365,.008),(.357,.016),(.313,.016)]
    m.prism(at(.375,0),u,v,tongue,.014,'black',.001)
    m.prism(at(.3823,0),u,v,[(.274,0),(.305,-.006),(.318,-.004),(.318,.004),(.305,.006)],.001,'ivory')
    m.bolt(at(.382,.344),X,.008)
    m.box(at(.337,.372),(.033,.012,.018),'invar',.001,Q(X,a))
    m.wire([at(.334,.373),at(.332,.395),(.324,-.361,.239),(.292,-.386,.246),(.292,-.413,.243)],.0046,'sleeve',5)
    m.finish()

def cast_details(m,u,v,a):
    # The joint keeper is narrower at one end. A bent safety wire runs
    # from it around the two bleed ports without crossing the brake label.
    p=.3969*X+.281*u
    m.bar(p-.034*u,p+.029*u,.007,.003,'basalt',.0007,X)
    m.wire([p+.005*X-.038*v-.025*u,p+.009*X-.025*v-.042*u,p+.009*X+.033*v-.04*u,
            p+.005*X+.07*v-.018*u,p+.002*X+.076*v+.004*u,p+.003*X+.059*v+.049*u],
           .0018,'invar',5)
    for j,s in enumerate([-1,1]):
        q=p-.025*u+s*.069*v
        m.rod(q-.002*X,q+.005*X,.007,'nickel',12,be=.001)
        m.rod(q+.004*X,q+.009*X,.004,'invar',6,be=.0008)
        # Small torque seal stripes, one broken on the side of the cap.
        q=.419*X+.274*u+s*.044*v
        m.bar(q-.023*u+s*.006*v,q-.013*u+s*.003*v,.004,.001,'ivory',.0001,X)
    # Contact scars around the release pin.
    rng=Random(SEED+13)
    for j in range(18):
        k=rng.uniform(-.049,.049)
        q=.3968*X+(.23+rng.uniform(.001,.007))*u+k*v
        m.bar(q,q+rng.uniform(.001,.004)*u+.002*v,.0018,.0005,'invar',0,X)

def rim_fittings(m,h,u,v,a,i):
    # Adjustable latch foot with a brushed shim showing on the replaced side.
    m.box(h-.051*Y,(.037,.003,.052),'invar',.0007,Q(Y,-a))
    m.box(h-.053*Y,(.019,.003,.034),'black',.0005,Q(Y,-a))
    m.rod(h-.056*Y-.015*v,h-.056*Y+.015*v,.006,'nickel',16,be=.001)
    for s in [-1,1]:
        p=h-.054*Y+s*.014*v
        m.box(p,(.022,.012,.0065),'bushing' if i else 'guide',.001,Q(Y,-a))
    if i==2:
        m.box(h+.014*Y+.041*u,(.008,.086,.073),'foil',.001,Q(Y,-a))
        for s in [-1,1]:
            m.bolt(h+.045*u+.026*s*v,u,.0048)
    # Deliberately uneven tape tabs on the outboard sensor cable.
    if not i:
        c=h+.041*u
        m.box(c,(.012,.026,.041),'kapton',.001,Q(Y,-a-.034))


def brake():
    """A fixed saddle, two pads on the rolling track and a pair of pistons."""
    pointer()
    m=Part('Brake_saddle')
    a=3.66
    u,v=yz(a),yz(a+pi/2)
    # Radial view of two scalloped jaws above the swept volume of the fasteners.
    outline=[(.226,-.06),(.236,-.079),(.291,-.093),(.334,-.093),(.35,-.064),(.35,.064),(.334,.093),(.291,.093),(.236,.079),(.226,.06)]
    m.prism(.276*X,u,v,outline,.036,'invar',.003)
    first=len(m.v)
    m.prism(.38*X,u,v,outline,.033,'primer',.004)
    worn_casting(m,first,len(outline))
    m.box(.325*X+.333*u,(.091,.037,.174),'invar',.003,Q(X,a),.007)
    for s in (-1,1):
        # Pad running clearance on either side of the flange.
        m.box(.356*X+.299*u+s*.037*v,(.014,.012,.061),'black',.0016,Q(X,a))
        m.box(.299*X+.297*u+s*.037*v,(.008,.019,.061),'black',.0016,Q(X,a))
        p=.395*X+.274*u+s*.044*v
        m.rod(p,p+.016*X,.031,'invar',32,be=.002)
        m.rod(p+.015*X,p+.023*X,.027,'basalt',24,be=.002)
        m.bolt(p+.023*X,X,.012,True)
        # Recessed black rubber seals with a pushed out bead of graphite.
        m.ring(p+.0147*X,X,.025,.03,.0038,'sealant',32,.0006)
        for j in range(2):
            phase=(1.63 if s<0 else .33)+j*3
            start=len(m.v)
            annulus_mark(m,.39685,.030,.038,phase,phase+1.12,'sealant',16,.003)
            for k in range(start,len(m.v)):
                m.v[k]+=p-.395*X
        m.ring(p+.0233*X,X,.017,.021,.001,'invar',24)
        m.bolt(.396*X+.334*u+s*.059*v,X,.008)
        m.box(.324*X+.352*u+s*.057*v,(.13,.012,.029),'nickel',.002,Q(X,a))
    p=.3965*X+.329*u
    m.prism(p,u,v,[(-.012,-.042),(.012,-.042),(.012,.042),(-.012,.042)],.003,'basalt',.0005)
    etch(m,p+.0016*X,v,-u,.012,'BRAKE','ivory')
    cast_details(m,u,v,a)
    m.bar((.206,-.411,-.196),(.255,-.27,-.14),.071,.065,'basalt',.004)
    m.bar((.266,-.41,-.196),(.262,-.273,-.17),.036,.031,'invar',.003)
    m.wire([(.26,-.379,-.254),(.271,-.361,-.286),(.289,-.315,-.298),(.318,-.282,-.289),
            (.322,-.25,-.272),(.319,-.231,-.223)],.007,'sleeve')
    m.rod((.26,-.418,-.254),(.26,-.37,-.254),.016,'bushing',12,be=.002)
    m.finish()


def wear_strip():
    # Polished high points of the retaining edge are just proud of the
    # carbon channel. The bevel is turned to catch the grazing disc.
    m=Part('Lip_wear_strip')
    for i in range(SPLITS):
        a=pi/2-SPLIT_ZERO-i*tau/SPLITS
        start=a+.087
        stop=a+tau/SPLITS-.091
        m.turn(HOOP,Y,[(.017,R+.016),(.021,R+.028),(.026,R+.032),
                       (.033,R+.0335),(.041,R+.0315),(.042,R+.023),(.036,R+.02)],
               'guide',68,True,(start,stop))
        for j in (0,1):
            v=a+.13+.16*j
            m.ring(HOOP+.032*Y,Y,R+.032,R+.034,.006,'rim',4,ang=(v,v+.094))
    m.finish(HOOP)


def rim_services():
    """Power and return leads sit on the camera side of the capture track.
    Leave most of the near edge bare between groups. Radial clearance on
    the inner face is reserved for the departing vehicle."""
    m=Part('Hoop_terminals')
    def at(a,r=0,back=.042):
        return HOOP+(R+r)*rad(a)-back*Y
    # Potted terminal covers. A short saddle holds each clear of the bolt heads.
    for j,(a,L) in enumerate(((.307,.104),(2.146,.141))):
        u,v=rad(a),rad(a+pi/2)
        rot=Q(Y,-a)
        m.box(at(a,.003,.047),(.056,.014,L+.024),'invar',.002,rot,.004)
        m.box(at(a,.006,.065),(.068,.032,L),'basalt',.003,rot,.006)
        m.box(at(a,.006,.082),(.063,.004,L-.004),'black',.0008,rot)
        m.box(at(a,.006,.085),(.058,.004,L-.009),'cold_plate' if j else 'guide',.00145,rot)
        for s in [-1,1]:
            m.bolt(at(a,.006+s*.018,.086)+s*(L*.5-.017)*v,-Y,.0053,not j)
            p=at(a,.012,.066)+s*(L*.5-.002)*v
            m.rod(p,p+.019*s*v,.015,'invar',6,be=.001)
            m.rod(p+.016*s*v,p+.033*s*v,.011,'sleeve',10,.008,.001)
        # The small ID is on the lid, parallel to the run.
        mark=a+(.019 if j else -.047)
        plate=at(a,.004 if j else .007,.0875)+v*(.006 if j else -.003)
        m.box(plate,(.025,.0017,.053),'basalt',.00039,Q(Y,-mark),.0048)
        etch(m,plate-.001*Y,-rad(mark+pi/2),rad(mark),.0125,
             'P2' if j else 'L1','witness' if j else 'old_enamel')
        if j:
            for flip in (-1,1):
                p=at(a,.01,.066)+flip*v*(L*.5+.028)
                m.wire([p,p+.023*flip*v,p+.055*flip*v+.021*u+.003*Y,
                        p+.077*flip*v+.026*u+.044*Y,p+.085*flip*v+.008*u+.056*Y],.006,'guide',4)
                h=p+.084*flip*v+.008*u+.056*Y
                m.rod(h-.01*u,h+.017*u,.012,'basalt',10,be=.0018)
                m.rod(h+.013*u,h+.019*u,.009,'invar',6,be=.001)
    # Make the meter leads take a slight set between saddles. No gravity.
    clamps=(.437,.501,.699,.868,1.016)
    stations=(.398,)+clamps+(1.074,)
    for j,finish in enumerate(('sleeve','strand','old_enamel')):
        path=[at(.394,.011+(j-1)*.003,.066)]
        for k,(a,b) in enumerate(zip(stations,stations[1:])):
            for step in range(7):
                t=step/7
                bow=sin(pi*t)**2
                r=.021+(j-1)*.0072
                r+=bow*(.003+.002*cos(2*k+j))+.001*sin(k+t+j*1.5)
                r-=.009*((1-t) if k==0 else 0)
                y=.062+bow*(.005+.005*((j+k)%3)*.5)
                path.append(at(a+(b-a)*t,r,y))
        path.append(at(stations[-1],.019+.006*(j-1),.06))
        m.tube(path,.0035 if j!=1 else .0031,finish,8)
    # Braided sleeve under the cable fanout.
    v=rad(.402+pi/2)
    h=at(.403,.013,.064)
    m.rod(h-.009*v,h+.014*v,.010,'basalt',12,.013,.001)
    m.rod(h+.009*v,h+.015*v,.014,'invar',12,be=.001)
    # Bridge the feed gland on the back of the lamp.
    m.wire([at(.218,.012,.066),at(.193,.014,.07),at(.174,.022,.086),
            at(.152,.02,.103),at(.143,.004,.114)],.008,'sleeve',5)
    for i,a in enumerate(clamps):
        rot=Q(Y,-a)
        m.box(at(a,.016,.052),(.04,.021,.012),'black',.001,rot)
        m.box(at(a,.014,.064),(.046,.007,.014 if i!=1 else .021),
              ('invar','brass_tape','guide','invar','nickel')[i],.001,rot)
        m.bolt(at(a,.0005,.067),-Y,.0045)
    m.finish(HOOP)

    m=Part('Hoop_repairs')
    # A narrow field splice with a different finish, clamped just inside
    # the clipped wiring. Tangential mill lines interrupted at its lap.
    a=.761
    for back,lo,hi,thick,finish in ((.044,-.024,.009,.005,'black'),(.048,-.023,.008,.005,'guide'),
                                     (.051,-.021,-.015,.003,'nickel')):
        m.ring(HOOP-back*Y,Y,R+lo,R+hi,thick,finish,8,ang=(pi/2-a-.064,pi/2-a+.064))
    for t in (-.049,-.022,.034,.051):
        m.bolt(at(a+t,-.006,.05),-Y,.0058,t==-.049)
    # Two pairs of drilled heads are lockwired. The ends turn back on themselves.
    for i in (-2,4):
        a=i*tau/RIM_STATIONS
        b=(i+1)*tau/RIM_STATIONS
        for j in (-1,1):
            path=[]
            for k in range(23):
                t=k/22
                r=.004*cos(pi*t)+.00117*j*cos(8*pi*t)
                path.append(at(a+(b-a)*t,r,.0475+.003*sin(t*pi)+.00117*j*sin(8*pi*t)))
            m.tube(path,.0011,'nickel' if j==1 else 'invar',6)
        m.wire([at(b,-.004,.0475),at(b+.008,-.006,.051),at(b+.013,.003,.048),at(b+.009,.007,.044)],.00145,'rim',3,6)
    # The bare stretches carry only the small paired channel IDs.
    for a,tag in ((-.325,'B1'),(1.504,'R3')):
        m.box(at(a,0,.0429),(.024,.0014,.058),'black',.0004,Q(Y,-a))
        etch(m,at(a,0,.0438),-rad(a+pi/2),rad(a),.015,tag,'old_enamel')
    # Broken polished sections where the shoes have dragged on the ring.
    rng=Random(SEED+23)
    for a,b in ((-.478,-.382),(-.261,-.126),(.006,.082),(.449,.493),(.904,1.028),
                (1.238,1.495),(1.811,1.90),(2.25,2.66)):
        for k in range(3):
            lo=a+rng.uniform(0,.3)*(b-a)
            hi=b-rng.uniform(0,.25)*(b-a)
            r=R-.0265+k*.0027
            m.ring(HOOP-.0413*Y,Y,r,r+rng.uniform(.0012,.0026),.0013,
                   ('rim','nickel','invar')[k],max(4,int((hi-lo)*46)),ang=(pi/2-hi,pi/2-lo))
    m.finish(HOOP)


def capture():
    # Stiff carbon channel with a smooth inward-facing capture shoe.
    m=Part('Capture_lip')
    m.turn(HOOP,Y,[(-.041,R+.025),(-.039,R+.03),(-.03,R+.03),(-.026,R+.017),
                   (.022,R+.017),(.029,R+.025),(.035,R+.025),(.038,R+.021),
                   (.038,R-.019),(.032,R-.024),(-.028,R-.024),(-.032,R-.03),
                   (-.039,R-.03),(-.041,R-.028)],'black',192)
    m.ring(HOOP-Y*.04,Y,R-.016,R+.015,.005,'basalt',176,.0009)
    m.ring(HOOP-Y*.037,Y,R-.031,R-.027,.009,'invar',192,.0015)
    m.ring(HOOP+Y*.028,Y,R+.016,R+.026,.006,'invar',192,.0015)
    m.ring(HOOP+Y*.034,Y,R-.024,R-.017,.028,'sleeve',176,.002)
    # Backset of the tiny silver dots follows the reel housings.
    for i in range(RIM_STATIONS):
        a=tau*i/RIM_STATIONS
        if min(abs(math.remainder(a-SPLIT_ZERO,tau/SPLITS)),abs(math.remainder(a-.145,tau)))<.103:continue
        # One original head under the splice and three under the covers.
        if i in (2,6,16,17):continue
        r=.0062*(1.0+.063*sin(i*2.73))
        if i in (3,7,46):r=.0075
        m.bolt(HOOP+(R+.00083*sin(i*1.72))*rad(a)-Y*.042,-Y,r,i%7==2 or i in (3,7))
    for a in (.48,3.42):
        m.ring(HOOP-Y*.0412,Y,R+.017,R+.024,.0017,'rim',20,ang=(a,a+.394))
        m.ring(HOOP-Y*.041,Y,R-.022,R-.02,.001,'invar',17,ang=(a+.074,a+.417))
    # A couple of bright rubs where the spring catches fold out.
    rng=Random(SEED+19)
    for a in [.67,1.67,4.752]:
        for j in range(8):
            r=R+rng.uniform(.016,.023)
            v=HOOP-.0415*Y+r*rad(a+rng.uniform(-.04,.04))
            m.bar(v,v+rng.uniform(.003,.017)*rad(a+pi/2),.0013,.0006,'nickel',0,-Y)
    m.finish(HOOP)
    for j in range(SPLITS):
        angle=SPLIT_ZERO+j*tau/SPLITS
        retractor(angle,j)
        dog(angle+.625,j)

def dog(a,j):
    # Low profile retractable rests on the disc-side lip, all stowed.
    h=HOOP+R*rad(a)
    u,v=rad(a),rad(a+pi/2)
    m=Part('Latch_'+str(j+1))
    rim_fittings(m,h,u,v,a,j)
    m.box(h-.041*Y,(.063,.018,.093),'guide',.002,Q(Y,-a))
    m.box(h+.021*Y+.033*u,(.018,.126,.081),'invar',.002,Q(Y,-a))
    m.rod(h+.066*Y-.049*v+.027*u,h+.066*Y+.049*v+.027*u,.013,'nickel',16,be=.002)
    m.box(h+.074*Y-.004*u,(.071,.021,.066),'ivory',.002,Q(Y,-a))
    m.box(h+.088*Y-.018*u,(.037,.008,.046),'black',.001,Q(Y,-a))
    for s in [-1,1]:
        m.bolt(h-.0497*Y+s*.028*v,-Y,.006)
    m.finish(h)

def stay_service(m,p,q,cross,front,u,s):
    # Only the pair above the fairlead is seen broadside in S3.
    w=q-p
    d=w.normalized()
    c=cross
    rng=Random(SEED+s*100)
    # Polishing and small nicks on the two raised folds. Remove the polish
    # where a clamp bridges the gap.
    for side in (-1,1):
        off=front*.01172+side*.014*c
        for t,span in ((.23,.089),(.37,.042),(.483,.156),(.656,.084)):
            a=p+w*(t+rng.uniform(-.021,.024))+off
            b=a+w*(span*rng.uniform(.79,1.12))
            m.bar(a,b,.0036,.00077,'rim' if side==1 else 'invar',.00018,u)
            for k in range(3):
                at=a.lerp(b,rng.random())+.0005*front
                m.bar(at-.0015*side*c,at+w*rng.uniform(.004,.023)+.0017*side*c,
                      rng.uniform(.001,.0027),.00049,'invar' if k!=1 else 'nickel',0,u)
    if s>0:
        # New cold-side doubler. The lower corner has been trimmed to fit.
        center=p+.65*w
        m.bar(center-d*.09,center+d*.088,.042,.026,'cold_plate',.0026,u)
        m.bar(center-d*.078,center+d*.072,.028,.027,'old_enamel',.001,u)
        m.bar(center-d*.049+front*.0135,center+d*.049+front*.0135,.006,.004,'guide',.001,u)
        for i,(h,r,finish) in enumerate(((-.075,.0054,'rim'),(-.059,.0052,'bushing'),
                                       (.058,.0058,'invar'),(.073,.0053,'rim'))):
            a=center+d*h+front*.013+c*(.004 if i in (1,3) else -.004)
            m.rod(a-.001*front,a+.0018*front,r*1.33,'basalt',12)
            m.rod(a+.001*front,a+.005*front,r,finish,6,be=.001)
            m.rod(a+.005*front,a+.0053*front,r*.49,'black',6)
    else:
        # The harness on the old leg has been secured a second time with
        # two mismatched bands. A short trimmed end stands off the rail.
        for t,finish in ((.324,'brass_tape'),(.354,'invar'),(.721,'basalt')):
            h=p+t*w-.0058*c
            m.bar(h-.0065*d,h+.0065*d,.047,.028,finish,.00085,u)
            m.bar(h+.014*front-.006*d,h+.014*front+.006*d,.022,.004,'invar',.0007,u)
        h=p+.326*w-.02*c+.014*front
        m.bar(h,h-.023*c+.011*front+.003*d,.009,.0015,'brass_tape',.00032,front)
        for t in (.24,.43,.61,.655):
            a=p+t*w+front*.01035
            m.bar(a,a+d*rng.uniform(.008,.025),.0045,.00061,'basalt',0,u)


def stays():
    m=Part('Spider')
    m.ring(.337*Y,Y,.169,.217,.039,'basalt',88,.003)
    m.ring(.319*Y,Y,.191,.222,.008,'nickel',88,.001)
    m.ring(.356*Y,Y,.182,.21,.009,'invar',88,.002)
    for s in (-1,1):
        m.bar((s*.19,.323,.228),(s*.19,.326,.043),.026,.027,'guide',.002,X)
        m.box((s*.19,.323,.216),(.037,.047,.066),'basalt',.003)
        m.bolt((s*.19,.301,.204),-Y,.008)
    m.finish()
    for i in range(SPLITS):
        a=SPLIT_ZERO+i*tau/SPLITS
        h=HOOP+rad(a)*R
        m=Part('Split_stay_'+str(i+1))
        for s in (-1,1):
            u,v=rad(a),rad(a+pi/2)
            alpha=a+s*.571 if i else (.46 if s<0 else 1.23)
            p=.341*Y+.196*rad(alpha)
            q=h-.061*Y+s*.046*v
            w=q-p;d=w.normalized()
            cross=u.cross(d).normalized()
            front=d.cross(cross)
            if front.dot(-Y)<0:front=-front
            m.box(p,(.048,.047,.049),'invar',.004,Q(Y,-alpha))
            m.bolt(p-.022*Y,-Y,.008)
            # Pressed channels, end doublers and open metal beside the hinge.
            renewed=i==0 and s==1
            m.bar(p,q,.033,.018,'cold_plate' if renewed else ('old_enamel' if i==2 and s>0 else 'ivory'),.00165,u)
            m.bar(p+.064*d+front*.009,q-.079*d+front*.009,.015,.0016,'cold_plate' if renewed else ('invar' if i==0 else 'guide'),.0003,u)
            for side in (-1,1):
                off=front*.009+side*.014*cross
                m.bar(p+.056*d+off,q-.068*d+off,.004,.005,'nickel',.0007,u)
            for t,length,mat in [(.08,.072,'invar'),(.91,.123,'nickel')]:
                c=p+t*w
                m.bar(c-d*length*.5,c+d*length*.5,.038,.025,'old_enamel' if renewed and t>.5 else mat,.0019,u)
                m.bolt(c+.012*front,front,.006)
            for t in [.19,.786]:
                c=p+t*w
                m.bar(c-.006*d,c+.006*d,.036,.024,'black' if t<.5 else ('invar' if renewed else 'bushing'),.0008,u)
            if i==0:stay_service(m,p,q,cross,front,u,s)
            if i==0 and s==-1:
                # Inspection power taped against the lower rail.
                f=-.019*cross+.006*front
                m.wire([(.177,.317,.17),p+f,p+.17*w+f,p+.52*w+f-.008*cross,
                        p+.956*w+f,q],.0044,'sleeve',4)
        m.finish()

def retractor(a,i):
    h=HOOP+rad(a)*R
    u,v=rad(a),rad(a+pi/2)
    m=Part('Negator_'+str(i+1))
    m.box(h-.049*Y,(.117,.077,.146),'basalt',.004,Q(Y,-a),.012)
    for s in [-1,1]:
        m.box(h-.019*Y+s*.061*v,(.094,.132,.018),'nickel',.002,Q(Y,-a))
        m.bolt(h-.084*Y+s*.061*v,-Y,.0065,True)
    m.rod(h-.094*Y,h-.027*Y,.054,'invar',44,be=.003)
    m.ring(h-.092*Y,Y,.041,.055,.015,'nickel',48,.0018)
    m.rod(h-.099*Y,h-.091*Y,.041,'black',48)
    for s in (-1,1):
        p=h-.099*Y+.048*rad(a+s*1.57)
        m.bolt(p,-Y,.005)
    if not i:
        # The tension scale is on the fixed portion of the negator, clear
        # of the drum. One bar is wider at the spring's neutral position.
        for k in range(-4,5):
            angle=a+.34+.235*k
            s1=.041 if k==0 else .044
            m.bar(h-.09991*Y+s1*rad(angle),h-.09991*Y+.054*rad(angle),
                  .0045 if k==0 else .0025,.0011,'brass_tape' if k==0 else 'basalt',0,-Y)
        for k in (2.78,4.27):
            m.ring(h-.09975*Y,Y,.046,.052,.00097,'sealant',9,ang=(k,k+.525))
    # Tangential feed slot and guide bush, at the true cable anchor.
    end=h-.033*u-RETRACTOR_FEED*v
    d=(YOKE+YOKE_R*u-end).normalized()
    m.rod(end-.014*d,end+.044*d,.019,'basalt',16,.014,.002)
    m.ring(end+.045*d,d,.003,.012,.012,'bushing',20,.001)
    m.finish(h)
    m=Part('Takeup_'+str(i+1))
    p=h-.099*Y
    m.rod(p+.001*Y,p-.004*Y,.038,'invar',36,be=.001)
    m.rod(p-.003*Y,p-.011*Y,.017,'bushing',12,be=.001)
    m.bolt(p-.011*Y,-Y,.0085)
    for j in range(6):
        a1=tau*j/6
        c=p-.004*Y+.028*rad(a1)
        m.rod(c,c-.001*Y,.0045,'black',12)
    if not i:
        m.prism(p-.0052*Y,X,Z,[(-.009,.016),(.008,.016),(.006,.029),
                 (.001,.037),(-.004,.037),(-.008,.028)],.0016,'ivory')
        m.ring(p-.005*Y,Y,.029,.036,.0019,'bushing',10,ang=(2.71,3.73))
    else:
        m.box(p-.005*Y+.025*Z,(.008,.0017,.018),'ivory')
    ob=m.finish(h)
    for f,t in KICK:
        c,q=yoke_points(t)
        delta=(c+q@(YOKE_R*u)-end).length-(YOKE+YOKE_R*u-end).length
        ob.rotation_euler.y=(pi/2-a-.34 if i==0 else a+.34)-delta/.038
        ob.keyframe_insert('rotation_euler',index=1,frame=f)
    keys(ob)

def survey_head(p,d,m):
    # Recessed fins around the flood head, aim trunnions and a dust cap plug.
    u,v,w=basis(d)
    m.ring(p-.106*d,d,.074,.086,.028,'black',40,.002)
    for j in range(6):
        a=p-(.139+.01*j)*d
        m.ring(a,d,.065,.079-j*.0007,.004,'invar',40,.0008)
    h=p-.198*d
    m.rod(h+.003*d,h-.012*d,.061,'guide',48,.056,.003)
    m.ring(h-.012*d,d,.037,.053,.005,'nickel',48,.001)
    m.rod(h-.012*d,h-.018*d,.037,'black',48,be=.0015)
    m.rod(h-.017*d,h-.035*d,.024,'invar',8,be=.002)
    m.rod(h-.034*d,h-.045*d,.015,'rim',16,be=.002)
    for j in range(6):
        a=tau*j/6
        m.bolt(h-.014*d+.045*(u*cos(a)+v*sin(a)),-d,.0052)
    # The feed follows the outside of the hoop up to the nearest split stay.
    points=[h-.043*d,h-.07*d,h-.104*d+Z*.031,h-.088*d+Z*.085,h-.023*d+Z*.108]
    points.extend([HOOP-.019*Y+.865*rad(.305+i*.05) for i in range(18)])
    points.append(HOOP-.05*Y+R*rad(SPLIT_ZERO))
    m.wire(points,.006,'sleeve',5)
    # Crimped ferrule, heat shrink and three ribs where the power lead bends.
    m.rod(h-.042*d,h-.071*d,.013,'black',16,.009,.0012)
    for i in range(3):
        c=h-(.048+.006*i)*d
        m.rod(c-.0017*d,c+.0016*d,.0137-.00065*i,'invar' if i==0 else 'basalt',12)
    direction=(points[3]-points[2]).normalized()
    c=points[2].lerp(points[3],.58)
    m.rod(c-.011*direction,c+.011*direction,.009,'brass_tape',12,be=.0012)
    m.rod(c+.004*direction,c+.008*direction,.0094,'invar',12)
    for i,a in enumerate([.32,.45,.812,1.007]):
        m.box(HOOP-.016*Y+.859*rad(a),(.029,.049,.013),'brass_tape' if i in (0,2) else 'bushing',.002,Q(Y,-a))
    m.box(HOOP+R*rad(.146),(.153,.071,.143),'basalt',.006,Q(Y,-.146))
    for s in [-1,1]:
        k=p-.108*d
        side=Z*s
        m.rod(k+side*.067,k+side*.102,.031,'guide',24,be=.003)
        m.rod(k+side*.099,k+side*.11,.024,'invar',12,be=.002)
        m.bolt(k+side*.11,side,.01)
        m.bar(k+side*.091,k+side*.091-Y*.081,.026,.014,'invar',.0015,side)
    m.ring(p-.054*d,d,.076,.087,.012,'ivory',48,.002)

def bench_head(p,d,m):
    q=p-.09*d
    m.rod(p-.119*d,p-.14*d,.042,'guide',20,.028,.003)
    m.rod(p-.14*d,p-.157*d,.018,'black',12)
    for i in range(4):
        m.ring(p-(.073+.009*i)*d,d,.043,.068-.004*i,.004,'invar',28,.0008)
    m.ring(p-.048*d,d,.068,.074,.013,'bushing',36,.001)
    m.bar((.167,-.415,-.272),q,.023,.026,'basalt',.002)
    m.box((.253,-.445,-.255),(.102,.078,.096),'basalt',.003)
    m.wire([(.146,-.453,-.27),(.144,-.459,-.347),(.317,-.501,-.371),(.662,-.538,-.572),q-.117*Z,p-.195*d,p-.152*d],.006,'sleeve')


def lights():
    def lamp(name,p,aim,power,color,angle=0,size=.036):
        d=bpy.data.lights.new('REEL_LAMP_'+name,'SPOT' if angle else 'AREA')
        d.energy=power;d.color=color
        if angle:d.shadow_soft_size=size
        else: d.size=.102;d.shape='DISK';d.spread=radians(146)
        if angle:d.spot_size=radians(angle);d.spot_blend=.65
        ob=link('LAMP_'+name,d,p)
        ob.rotation_euler=(aim-p).to_track_quat('-Z','Y').to_euler()
    p=HOOP+V((.813,.12,.12))
    aim=V((base.EXIT[0],14,base.EXIT[2]))-ORIGIN
    d=(aim-p).normalized()
    m=Part('P01_searchlight')
    m.rod(p-.198*d,p-.052*d,.068,'invar',40,.082,.003)
    m.rod(p-.053*d,p-.048*d,.064,'Inspection',40)
    m.ring(p-.025*d,d,.068,.082,.069,'black',40,.003)
    survey_head(p,d,m)
    m.finish(p)
    lamp('P01',p,aim,INSPECTION_W,(1,.925,.833),22)
    p=V((.943,-.488,-.706))
    d=(.34*X-p).normalized()
    m=Part('Bench_hood')
    m.rod(p-.127*d,p-.059*d,.04,'basalt',36,.067,.003)
    m.rod(p-.06*d,p-.044*d,.056,'Bench',36)
    m.ring(p-.042*d,d,.06,.069,.066,'black',36,.003)
    m.bar((.267,-.456,-.21),p-.087*d,.034,.038,'invar',.002)
    bench_head(p,d,m)
    m.finish(p)
    lamp('Service',p,.34*X,SERVICE_W,(1,.545,.255),size=.044)


def pulse(ob,path,index,amount):
    for f,v in KICK:
        getattr(ob,path)[index]=v*amount
        ob.keyframe_insert(path,index=index,frame=f)
    return keys(ob)

def sheave_centres(wind,pressure):
    p=[V((0,y,z)) for _,y,z,r in WHEELS]
    p[0].x=wind
    p[2]=PIVOT+Q(X,pressure*DEFLECT)@(p[2]-PIVOT)
    return p

def tangent_path(wind,pressure):
    """Straight runs are common tangents to signed pitch circles in the YZ plane."""
    c=sheave_centres(wind,pressure)
    theta=[0.]
    for i in range(len(c)-1):
        delta=c[i+1]-c[i]
        theta.append(atan2(delta.z,delta.y)-asin((WHEELS[i+1][3]-WHEELS[i][3])/math.hypot(delta.z,delta.y)))
    theta.append(0.)
    path=[V((wind,0,DR))]
    for i,(_,y,z,r) in enumerate(WHEELS):
        for j in range(PULLEY_STEPS+1):
            t=theta[i]+(theta[i+1]-theta[i])*j/PULLEY_STEPS
            path.append(c[i]+r*V((0,sin(t),-cos(t))))
    path.append(EXIT.copy())
    return path

def morph(m,variants,origin=O):
    ob=m.finish(origin)
    ob.shape_key_add(name='Basis')
    kb=ob.data.shape_keys
    kb.name='REEL_'+m.name+'_Bends'
    for name,vertices,timing in variants:
        k=ob.shape_key_add(name=name)
        k.slider_min=-1
        for point,v in zip(k.data,vertices):point.co=v-origin
        for f,val in timing:
            k.value=val
            k.keyframe_insert('value',frame=f)
    keys(kb)
    for fc in kb.animation_data.action.fcurves:
        if 'Takeoff' in fc.data_path:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
    return ob

def yarn_finish():
    """Two crossed lays over the pale sheath with one contrasting tracer.
    UV.v counts metres back from EXIT. Moving that coordinate with the paid
    length gives actual material travel on both the helix and the straight run."""
    mat=mats['jacket']
    b=craft.principled(mat)
    b.inputs['Sheen Weight'].default_value=.42
    b.inputs['Sheen Roughness'].default_value=.38
    b.inputs['Anisotropic'].default_value=.24
    nt=mat.node_tree
    new,wire=nt.nodes.new,nt.links.new
    uv=new('ShaderNodeSeparateXYZ')
    wire(new('ShaderNodeTexCoord').outputs['UV'],uv.inputs[0])
    meter=new('ShaderNodeValue')
    meter.name='REEL_Paid_metres'
    feed=meter.outputs[0]
    for f in (F1,F2):
        feed.default_value=base.free_length(f)
        feed.keyframe_insert('default_value',frame=f)
    keys(nt,True)
    nt.animation_data.action.name='REEL_Tracer_yarn_travel'
    def op(k,a,b=None):
        return craft._math(nt,k,a,b)
    distance=op('ADD',feed,uv.outputs[1])
    az=op('MULTIPLY',tau,uv.outputs[0])
    twist=op('MULTIPLY',az,4.)
    pitch=op('MULTIPLY',tau/.017,distance)
    over=op('SINE',op('ADD',twist,pitch))
    under=op('SINE',op('SUBTRACT',twist,pitch))
    strand=op('SINE',op('ADD',az,op('MULTIPLY',tau/.092,distance)))
    tracer=op('MULTIPLY',op('MAXIMUM',op('SUBTRACT',strand,.42),0),1.67)
    tint=craft._mix_color(nt,tracer,b.inputs['Base Color'].links[0].from_socket,(.22,.136,.061))
    wire(tint,b.inputs['Base Color'])
    bump=new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.33
    bump.inputs['Distance'].default_value=.00014
    wire(op('MAXIMUM',over,under),bump.inputs['Height'])
    wire(bump.outputs[0],b.inputs['Normal'])
    # A little forward scatter on the back-lit fibre, not on the packed core.
    cloth=new('ShaderNodeBsdfTranslucent')
    wire(tint,cloth.inputs['Color'])
    mix=new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.24
    wire(b.outputs[0],mix.inputs[1])
    wire(cloth.outputs[0],mix.inputs[2])
    shadow=new('ShaderNodeLightPath')
    transmit=new('ShaderNodeBsdfTransparent')
    transmit.inputs[0].default_value=(.69,.64,.565,1.)
    split=new('ShaderNodeMixShader')
    wire(shadow.outputs['Is Shadow Ray'],split.inputs[0])
    wire(mix.outputs[0],split.inputs[1])
    wire(transmit.outputs[0],split.inputs[2])
    wire(split.outputs[0],nt.nodes['Material Output'].inputs[0])

def yarn_uv(ob,rest,turn=0.):
    """Unroll the travelling strand along the generated 12-sided guide tube."""
    mesh=ob.data
    layer=mesh.uv_layers.new(name='REEL_Back_to_spool')
    coords=[]
    for j in range(len(rest)-1):
        for i in range(12):
            u=i/12+turn
            v=u+1/12
            coords.extend([u,rest[j],v,rest[j],v,rest[j+1],u,rest[j+1]])
    layer.data.foreach_set('uv',coords)

def brake_status():
    # Recessed green signal in the fixed rail. An index pickup emits one
    # short acknowledgement per second. It does not light the housing.
    m=Part('Brake_monitor')
    p=V((.355,-.434,-.016))
    m.rod(p-.001*X,p+.0045*X,.011,'black',20,be=.001)
    m.ring(p+.005*X,X,.005,.0088,.0045,'invar',16,.0008)
    m.rod(p+.004*X,p+.008*X,.0055,'Index_OK',20,.0049,.0011)
    m.finish(p)
    tree=mats['Index_OK'].node_tree
    ctl=tree.nodes.new('ShaderNodeValue')
    ctl.name='REEL_Acknowledge'
    value=ctl.outputs[0]
    tree.links.new(value,craft.principled(mats['Index_OK']).inputs['Emission Strength'])
    for k in range(-16,17):
        for offset,power in ((2,.028),(5,1.48),(8,1.27),(12,.028)):
            value.default_value=power
            value.keyframe_insert('default_value',frame=24*k+offset)
    keys(tree)
    tree.animation_data.action.name='REEL_Brake_acknowledge'


def braid():
    # The moving contact is at x = traverse(f). A helix translated by one
    # pitch is geometrically identical to a revolution below the takeoff.
    m=Part('Live_outer_layer')
    pts=[]
    for j in range(WINDINGS*LIVE_STEPS,-1,-1):
        a=tau*j/LIVE_STEPS
        r=DR-D*max(0,(j/LIVE_STEPS-WINDINGS+.77)/.77)
        pts.append(V((a*D/tau,-sin(a)*r,cos(a)*r)))
    yarn_finish()
    course=tangent_path(0.,0.)
    rest=[0.]
    for a,b in zip(reversed(course[:-1]),reversed(course[1:])):
        rest.append(rest[-1]+(b-a).length)
    m.tube(pts,D*.5,'jacket',12)
    wire=slide(m.finish())
    yarn_uv(wire,[rest[-1]+tau*DR*j/LIVE_STEPS for j in range(len(pts)-1,-1,-1)])
    m=Part('Reserve_turns')
    for j in range(RESERVE_TURNS):
        x=(j-(RESERVE_TURNS-1)/2)*D
        m.ring(x*X,X,DR-D*1.28,DR-D*.52,D*.995,'weave',60,.0035)
    spin(m.finish(),-SPEED/DR)
    def flight(wind=0,pressure=0):
        m=Part('Internal_braid')
        m.tube(tangent_path(wind,pressure),D*.5,'jacket',12)
        return m
    inside=morph(flight(),[('Takeoff',flight(.08).v,((f,traverse(f)/.08) for f in (F1,F2))),
                    ('Load',flight(pressure=1).v,KICK)])
    yarn_uv(inside,rest[::-1])

def level_drive():
    """One start thread. At fixed angle, displacement = -pitch * rotation / tau.
    A right-hand lead and a negative angular rate give travel towards +X.
    """
    m=Part('Leadscrew')
    p=V((0,.237,.375))
    m.rod(p-.192*X,p+.193*X,.009,'invar',22,be=.001)
    n=LEAD_TURNS*24
    m.tube([p+X*D*(j/24-LEAD_TURNS/2)+.009*yz(tau*j/24) for j in range(n+1)],.00235,'rim',6)
    spin(m.finish(p),-SPEED/DR)
    m=Part('Bronze_nut')
    m.ring(p,X,.0119,.024,.067,'bushing',24,.0015)
    m.ring(p+.024*X,X,.023,.027,.009,'invar',20,.001)
    m.bar(p-.018*Z,p-.03*Z,.032,.049,'nickel',.0015,X)
    slide(m.finish())
    m=Part('Screw_journals')
    for s in (-1,1):
        c=p+.19*s*X
        m.ring(c,X,.0097,.026,.026,'invar',24,.002)
        m.rod(c+s*.013*X,c+s*.019*X,.016,'guide',12,be=.0015)
        for b in (-1,1):
            m.bar(c-.014*Z+b*.013*Y,c-.049*Z+b*.037*Y,.02,.018,'invar',.0015,X)
            m.bolt(c+s*.009*X-.043*Z+b*.033*Y,X*s,.005)
    # Magnetic pickup hovering over the engraved sectors on the encoder.
    c=V((0,WHEELS[1][1],WHEELS[1][2]))
    q=c+.058*Y+.044*X
    m.box(q,(.022,.032,.035),'basalt',.002)
    m.box(q-.013*X,(.005,.017,.02),'bushing',.0008)
    m.bar(q,c+.096*Y+.044*X,.023,.012,'guide',.0015,X)
    m.bar(c+.093*Y+.044*X,c+.093*Y-.085*X,.019,.016,'invar',.0015,Y)
    m.bar(c+.093*Y-.085*X,c+.033*Y-.085*X,.019,.016,'invar',.0015,X)
    m.bolt(c+.092*Y+.051*X,X,.006)
    m.wire([q,q+.017*X+.016*Z,(.049,.485,.369),(-.044,.48,.369),(-.077,.436,.354)],.0035,'sleeve')
    m.finish()


def level_wind():
    m=Part('Carriage_rails')
    for y,z in [(.2,.319),(.277,.32)]:
        m.rod((-.207,y,z),(.193,y,z),.011,'rim',20)
        for s in (-1,1):
            m.box((s*.19,y,z),(.022,.038,.043),'basalt',.002)
            m.bar((s*.19,y,z),(s*.19,.32,.23),.024,.021,'invar',.002)
    m.finish()
    m=Part('Crosshead')
    for y,z in [(.2,.319),(.277,.32)]:
        m.ring((0,y,z),X,.0115,.019,.087,'bushing',24,.0015)
        m.box((0,y,z+.021),(.082,.026,.014),'nickel',.002)
    for s in [-1,1]:
        m.bar((s*.034,.237,.244),(s*.034,.237,.341),.037,.012,'guide',.0015,X)
    m.box((0,.237,.344),(.09,.113,.015),'basalt',.002)
    m.rod((-.045,.237,.244),(.045,.237,.244),.009,'rim',16)
    slide(m.finish())

def rollers():
    m=Part('Tensiometer')
    c=sheave_centres(0,0)
    for s in (-1,1):
        m.bar(PIVOT+s*.033*X,c[2]+s*.033*X,.042,.011,'ivory',.0017,X)
        for q in [PIVOT,c[2]]:
            m.rod(q+s*.027*X,q+s*.041*X,.026,'invar',24,be=.002)
            m.bolt(q+s*.041*X,X*s,.01)
    m.rod(c[2]-.041*X,c[2]+.04*X,.011,'invar',20)
    pivot=pulse(m.finish(PIVOT),'rotation_euler',0,DEFLECT)
    m=Part('Bearing_tree')
    m.rod(PIVOT-X*.087,PIVOT-X*.042,.016,'bushing',24)
    m.rod(PIVOT-X*.041,PIVOT+X*.042,.014,'invar',24)
    m.box((-.085,.682,.029),(.045,.134,.073),'basalt',.004,ch=.012)
    m.bolt((-.064,.687,.013),X,.009)
    for i,(name,y,z,pitch) in enumerate(WHEELS):
        r=abs(pitch);p=c[i]
        if i not in (0,2):
            m.rod(p-X*.09,p+X*.032,.011,'invar',20)
            m.rod(p-X*.075,p-X*.023,r*.62,'bushing',24,be=.002)
            m.bolt(p+X*.031,X,.009)
        w=Part(name+'_roller')
        w.ring(p,X,.0114,r-.0056,.038,'rim',40,be=.002)
        for s in [-1,1]:
            w.ring(p+s*.014*X,X,.012,r+.007,.011,'cold_plate' if i==3 else 'nickel',40,.0015)
        w.ring(p+.02*X,X,.012,r*.84,.005,'basalt',40,.001)
        w.ring(p+.022*X,X,.0114,.018,.007,'bushing',24,.001)
        if i==1:
            for j in range(ENCODER_COUNT):
                a=tau*j/ENCODER_COUNT
                w.box(p+.023*X+.042*yz(a),(.002,.019 if j%4==0 else .009,.004),'witness',rot=Q(X,a))
        w.box(p+.02295*X+Y*r*.67,(.0011,r*.294,.0075),'primer' if i==3 else 'ivory')
        if i==3:
            # Brilliant replacement fairlead. Dark inner race with a broad
            # enamel index on the near lip to carry the speed through shadow.
            w.ring(p+.0197*X,X,r-.002,r+.004,.0014,'oxide',36,ang=(.29,5.9))
            w.ring(p+.0201*X,X,r-.003,r+.004,.0014,'ivory',6,ang=(-.365,.30))
        if i in (0,1):
            w.ring(p+.0208*X,X,r-.001,r+.005,.0031,'guide',40,.0006)
            w.ring(p+.0227*X,X,r-.001,r+.005,.0011,'ivory',4,ang=(-.26,.24))
        rotor=w.finish(p,pivot if i==2 else None,PIVOT)
        if i==0:
            for f in (F1,F2):
                rotor.location.x=ORIGIN.x+traverse(f)
                rotor.keyframe_insert('location',index=0,frame=f)
        spin(rotor,SPEED/pitch)
    m.finish()

def cutter():
    m=Part('Guillotine')
    p=.791*Y
    m.ring(p,Y,.011,.039,.05,'invar',32,.002)
    m.box(p-.068*Z,(.058,.044,.08),'primer',.003)
    m.rod(p-.148*Z,p-.086*Z,.018,'basalt',24,be=.002)
    m.bar((-.085,.611,-.063),p-.085*Z,.027,.024,'nickel',.001)
    m.finish()
    m=Part('Porcelain_throat')
    m.turn(EXIT,Y,[(-.112,.019),(-.089,.026),(-.06,.026),(-.043,.03),(-.032,.036),(-.024,.046),(-.015,.061),(-.012,.065),(-.007,.068),(-.004,.067),
                   (-.001,.063),(0,.054),(-.003,.049),(-.019,.026),(-.034,.015),(-.056,.009),(-.112,.009)],'witness',72)
    m.ring(EXIT-.073*Y,Y,.024,.033,.015,'bushing',40,.002)
    m.finish(EXIT)

def yoke_points(s):
    return YOKE+V((.019*s,0,.018*s)),Q(X,.058*s)@Q(Z,-.073*s)

def bellows():
    """An annular rolling diaphragm between the fixed ceramic throat and the
    compliant triangle. The innermost bead and the handoff to P01 never move."""
    def skin(pressure):
        m=Part('Roll_seal')
        pos,q=yoke_points(pressure)
        n=56
        for k,(r,y,t) in enumerate([(.025,.011,0),(.029,.008,0),(.032,.004,.05),
                                  (.036,.009,.13),(.039,.012,.22),(.042,.011,.34),
                                  (.046,.002,.5),(.049,.002,.6),(.053,.009,.74),
                                  (.057,.01,.885),(.062,.006,1),(.065,0,1)]):
            for i in range(n):
                u=rad(i*tau/n)*r+Y*y
                m.v.append((YOKE+u).lerp(pos+q@u,t))
            if k:m.strip(n,(k-1)*n,k*n,'sleeve',True)
        return m
    morph(skin(0),[('Load',skin(1).v,KICK)])

def tension_fittings(m,a,p):
    u=rad(a);v=rad(a+pi*.5)
    m.ring(p-.017*Y,Y,.011,.021,.007,'bushing',24,.001)
    m.ring(p+.016*Y,Y,.009,.019,.007,'invar',24,.001)
    m.ring(p-.021*Y,Y,.009,.017,.003,'black',24,.0007)
    m.bolt(p-.022*Y,-Y,.009)
    m.box(p-.038*u,(.04,.017,.018),'guide',.0018,Q(Y,-a))
    m.bar(p-.045*u-.011*Y,p-.022*u-.011*Y,.011,.005,'rim',.0008,Y)
    q=YOKE+YOKE_R*rad(a+tau/SPLITS)
    d=(q-p).normalized()
    k=d.cross(Y)
    m.bar(p+.033*d-.01*Y,q-.03*d-.01*Y,.007,.004,'nickel',.0007,Y)
    for c in (p+.037*d,q-.034*d):
        m.bar(c-.006*d,c+.006*d,.022,.023,'invar',.001,Y)
        m.bolt(c-.0113*Y,-Y,.0042)
    # Back of the triangular yoke carries two jam nuts on each draw link.
    m.ring(YOKE-.011*Y,Y,.065,.075,.008,'nickel',44,.001,(pi/2-a-.44,pi/2-a+.44))
    m.bolt(YOKE+.069*u-.014*Y,-Y,.0048)

def release_leads():
    m=Part('Cable_release')
    p=.791*Y
    m.ring(p-.008*Y,Y,.037,.045,.011,'bushing',36,.001)
    m.ring(p+.009*Y,Y,.036,.045,.013,'invar',36,.0015)
    for s in (-1,1):
        h=p+s*.029*X-.065*Z
        m.box(h,(.006,.037,.064),'invar',.0017)
        for k in [-1,1]:
            m.bolt(h+.021*k*Z+.003*s*X,X*s,.0054)
    m.rod(p-.105*Z,p-.121*Z,.024,'invar',12,be=.002)
    m.rod(p-.12*Z,p-.128*Z,.02,'nickel',20,be=.001)
    m.rod(p-.147*Z,p-.162*Z,.012,'bushing',12,.009,.001)
    # A slack pair from the bridge terminal to the shear cartridge.
    for i in range(2):
        off=i*.008
        m.wire([(-.083+off,.416,-.126),(-.083+off,.48,-.164),(-.091+off,.603,-.139),
                (-.06+off,.723,-.173),(-.016+off,.777,-.184),(-.003+off,.79,-.17),
                (-.003+off,.791,-.154)],.0036,'sleeve' if i else 'guide',5)
    m.box((-.083,.605,-.14),(.037,.013,.056),'nickel',.002)
    m.bolt((-.065,.604,-.133),X,.0045)
    m.finish()

def drive_board():
    m=Part('Load_cell')
    # Backbone of the sheave tree, relieved for the full crosshead travel.
    corners=[(.318,-.105),(.35,-.13),(.642,-.13),(.678,-.082),(.678,.122),
             (.609,.183),(.453,.204),(.453,.338),(.431,.36),(.344,.36),(.315,.327)]
    m.prism(-.085*X,Y,Z,corners,.048,'invar',.004)
    p=V((-.12,.391,.105))
    m.rod(p-.058*X,p+.026*X,.07,'basalt',32,be=.006)
    m.rod(p-.064*X,p-.054*X,.048,'foil',28,be=.002)
    for i in range(6):
        m.bolt(p-.057*X+.06*yz(i*tau/6),-X,.006)
    m.box((-.161,.505,.079),(.134,.075,.074),'guide',.005)
    m.box((-.091,.499,-.039),(.077,.234,.091),'basalt',.004)
    m.box((-.05,.499,-.039),(.012,.205,.067),'nickel',.002)
    for y in [.413,.579]:
        m.bolt((-.043,y,-.04),X,.008)
    m.bar((-.084,.617,.007),(-.085,.714,.033),.042,.036,'nickel',.003,X)
    m.finish()

def damper():
    m=Part('Damping_triangle')
    r=YOKE_R
    m.ring(YOKE,Y,.061,.077,.027,'invar',56,.003)
    for i in range(SPLITS):
        a=SPLIT_ZERO+i*tau/SPLITS
        u=rad(a)
        p=YOKE+r*u
        q=YOKE+r*rad(a+tau/SPLITS)
        m.bar(p,q,.018,.019,'ivory',.0014,Y)
        if i==2:
            # The telescopic tie is braced between two split bronze collars.
            direction=(q-p).normalized()
            h1=p.lerp(q,.24)
            h2=p.lerp(q,.68)
            m.bar(h1,h2,.022,.022,'guide',.0017,Y)
            m.bar(h1-.0117*Y,h2-.0117*Y,.008,.002,'old_enamel',.0006,Y)
            for g,h in enumerate((h1,h2)):
                m.bar(h-.008*direction,h+.008*direction,.026,.026,
                      'bushing' if g else 'invar',.0013,Y)
                m.bolt(h-.013*Y,-Y,.0048)
            m.bar(h1-.011*Y+.018*direction,h1-.011*Y+.026*direction,.021,.003,'black',.0005,Y)
        m.rod(p-.019*Y,p+.017*Y,.02,'nickel',24,be=.002)
        tension_fittings(m,a,p)
        m.bar(YOKE+.075*u,p,.018,.012,'basalt',.001,Y)
        def line(s):
            c,q=yoke_points(s)
            h=c+q@(r*u)
            w=Part('Draw_cord_'+str(i))
            end=HOOP+(R-.033)*u-RETRACTOR_FEED*rad(a+pi/2)
            v=(end-h).normalized()
            w.tube([h,h+.05*v,end],.0027,'strand',10)
            w.rod(h+.012*v,h+.051*v,.006,'invar',12,.004,.001)
            w.rod(h+.026*v,h+.033*v,.006,'bushing',12,be=.0006)
            if i!=1:
                w.rod(h+.047*v,h+.074*v,.0049,'nickel',10,.0033,.0006)
                w.rod(h+.053*v,h+.063*v,.005,'brass_tape',10,be=.0006)
            return w
        morph(line(0),[('Recoil',line(1).v,KICK)])
    ob=m.finish(YOKE)
    for f,v in KICK:
        c,q=yoke_points(v)
        ob.location=ORIGIN+c
        ob.rotation_euler=q.to_euler()
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_euler',frame=f)
    keys(ob)

def blanket_point(u,v):
    # A partly evacuated blanket, gathered between the centre gland and
    # four frame edges. Long creases pull towards the screw tabs.
    a=pi*.25+tau*u
    c,s=cos(a),sin(a)
    f=(4*u)%1
    span=.233/max(abs(c),abs(s))
    r=.068+v*(span-.068)
    x,z=c*r,s*r
    strain=sin(pi*v)**.58
    folded=.008*sin(6*x-25*z)+.0036*sin(52*x+39*z+sin(63*z))
    folded+=.002*sin(31*a-1.9*v+.65*cos(22*a+5*v))
    folded+=.0014*sin(132*x-80*z+sin(48*z))*cos(12*a)
    folded+=.0014*sin(217*z+107*x+.48*sin(142*x))*cos(41*z)
    # Four offset pinch points at the hold-downs.
    k=f-.54+.27*v-.13*sin(3*a)
    folded+=.007*exp(-((k-.13)/.038)**2)-.005*exp(-((k-.205)/.037)**2)
    folded+=.00094*sin(279*x+233*z+sin(50*a))*sin(31*a+14*v)
    return V((x,-.478-strain*(.017+folded),z))

def blanket():
    m=Part('Crimped_MLI')
    nx,ny=176,34
    for j in range(ny+1):
        for i in range(nx):
            m.v.append(blanket_point(i/nx,j/ny))
            if j and i==nx-1:
                row=(j-1)*nx
                for k in range(nx):
                    h=(k+1)%nx
                    # Parametric radial then angular for normals towards camera.
                    m.face((row+k,row+k+nx,row+h+nx,row+h),
                           'kapton' if j in (1,2,33,34) else 'foil',True)
    m.ring(-.481*Y,Y,.041,.075,.036,'black',40,.003)
    m.ring(-.495*Y,Y,.045,.064,.015,'nickel',40,.002)
    # Three skewed repair tapes laid onto the membrane.
    for n,(u,v,skew) in enumerate([(.83,.681,.014),(.912,.741,-.024),(.967,.653,.032)]):
        begin=len(m.v)
        for j in range(13):
            for i in range(6):
                q=(i/5-.5)
                f=(j/12-.5)
                lift=.0026+.0011*sin(1.19*j+n+.52*i)+.0016*(2*q)**4
                m.v.append(blanket_point(u+(.026,.032,.019)[n]*q+skew*f,v+(.318,.27,.216)[n]*f+.026*q)-lift*Y)
                if i and j:
                    k=begin+j*6+i
                    finish=('kapton','brass_tape','cold_plate')[n]
                    m.face((k-7,k-1,k,k-6),'bushing' if i==1 else finish,True)
    # Hand-applied outer seam meanders with the folded edge.
    for k in range(4):
        pts=[blanket_point((k+t/46)/4,.967+.021*sin(.71*t+k)+.007*sin(2.43*t))-.002*Y for t in range(47)]
        m.tube(pts,.0043,'bushing',6)
        if k==3:
            for j in (16,29,32,39):
                c=pts[j]
                d=(pts[j+1]-pts[j-1]).normalized()
                m.rod(c-.008*d,c+.006*d,.0058,'brass_tape' if j!=29 else 'invar',9,be=.001)
    m.finish()

def earth_bond():
    """Flat tin-plated bond from the cold plate to the vibration isolator.
    It has enough length for the service loop and a stiff set at both lugs."""
    m=Part('Cold_plate_bond')
    top=V((.292,-.469,.101))
    bottom=V((.296,-.4875,-.23))
    for i,p in enumerate((top,bottom)):
        depth=.002 if i else .004
        if not i:
            m.box(p-.002*Y,(.056,.006,.064),'basalt',.0016,ch=.008)
        p=p-depth*Y
        d=(2*i-1)*Z
        m.rod(p+.001*Y,p-.006*Y,.018,'invar',24,be=.0014)
        m.bar(p-.003*Y,p-.003*Y+.043*d,.024,.0055,'guide',.001,-Y)
        m.bolt(p-.006*Y,-Y,.0088,not i)
        for t in (.021,.037):
            c=p-.004*Y+d*t
            m.bar(c-.005*d,c+.005*d,.027,.008,
                  'brass_tape' if i or t>.03 else 'basalt',.001,-Y)
    start=len(m.v)
    # Crimped mesh tape with a twisted edge between its two swages.
    for j in range(49):
        t=j/48
        envelope=sin(t*pi)**1.26
        p=(top-.007*Y-.035*Z).lerp(bottom-.005*Y+.035*Z,t)
        p+=envelope*(X*(-.018+.006*cos(t*tau))-(.024+.011*cos(t*tau-.2))*Y)
        twist=envelope*(.46*sin(7*t+.1)-.18)
        u=cos(twist)*X+sin(twist)*Y
        v=cos(twist)*Y-sin(twist)*X
        for k in range(7):
            phase=2.07*k+pi*.62*j
            m.v.append(p+u*(k-3)*.0034+v*(.00054*sin(phase)+.00012*(k-3)**2))
        if j:
            idx=start+(j-1)*7
            for k in range(6):
                vtx=idx+k
                m.face((vtx,vtx+7,vtx+8,vtx+1),'invar' if k in (0,5) else 'guide',True)
    for side in (0,6):
        m.tube([m.v[start+j*7+side] for j in range(49)],.00132,'invar',6)
    m.finish()


def frame_foot():
    m=Part('Isolation_feet')
    for dx in (-1,1):
        for dz in (-1,1):
            c=V((dx*MAST_HALF,-.453,dz*MAST_HALF))
            m.box(c-.018*Y,(.092,.038,.086),'basalt',.004,ch=.01)
            m.rod(c-.021*Y,c-.056*Y,.046,'nickel',12,.037,.003)
            m.rod(c-.05*Y,c-.108*Y,.028,'guide',16,.022,.002)
            m.rod(c-.092*Y,c-.104*Y,.027,'black',16,be=.001)
            for s in (-1,1):
                p=c-.02*Y+s*.066*X
                m.box(p,(.066,.029,.037),'invar',.003)
                # The near lower shoe uses the bond's captive fastener.
                if (dx,dz,s)!=(1,-1,1):
                    m.bolt(p-.014*Y,-Y,.01)
            if dx==1:
                # Gusset plates on the two near corners, with transverse pins.
                p=c+X*.054-Y*.032
                m.prism(p,Y,Z,[(-.093,-.014),(-.013,-.03),(.081,-.03),(.081,.03),(-.013,.03),(-.093,.014)],.019,'invar',.002)
                m.bolt(p+X*.009-.069*Y,X,.012)
                m.rod(p-.069*Y-.05*X,p-.069*Y+.009*X,.014,'bushing',14)
    # Separation lines, keeper and four witness fasteners on the edge of the cold plate.
    m.box((.328,-.435,0),(.029,.062,.513),'black',.002)
    m.box((.348,-.431,-.017),(.014,.059,.438),'invar',.002)
    for z in [-.238,-.182,.163,.223]:
        p=.352*X-.431*Y+z*Z
        m.box(p,(.018,.071,.033),'nickel',.0018)
        m.bolt(p+.009*X,X,.008,True)
    m.box((.355,-.43,.064),(.004,.046,.129),'basalt',.001)
    etch(m,V((.3572,-.43,.064)),-Z,Y,.020,'P-01','old_enamel')
    # The outer corner bears a chipped yellow caution stripe.
    rng=Random(SEED+5)
    for row in range(3):
        z=-.048-row*.04
        idx=len(m.v)
        for i in range(31):
            y=-.457+i*.00172
            for t in (-1,1):
                chip=.004*rng.random()**3
                spot=(8,18,28)[row]
                if abs(i-spot)<5 and t==(-1)**row:
                    chip+=.012*exp(-((i-spot)/3.2)**2)
                if row==0 and t==-1 and i>26:chip+=.004
                m.v.append(V((.35535,y,z+(i-15)*.00078+t*(.012-chip))))
            if i:
                j=idx+2*i
                m.face((j-2,j,j+1,j-1),'brass_tape' if row==0 else 'bushing')
        for i in range(9 if row==1 else 4):
            y=rng.uniform(-.456,-.417)
            p=.35568*X+y*Y+(z+(y+.431)*.46+rng.uniform(-.009,.009))*Z
            m.bar(p,p+.004*Y+rng.uniform(-.002,.013)*Z,rng.uniform(.001,.0045),.00046,
                  'invar' if i%3 else 'nickel',0,X)
    for h in [-.419,-.447]:
        m.box((.321,h,.292),(.03,.005,.005),'basalt',.0007)
    m.finish()

def connector(m,p,d,i):
    d=V(d); p=V(p)
    m.rod(p-.003*d,p+.012*d,.025,'black',16,be=.001)
    m.rod(p+.009*d,p+.031*d,.022,'bushing' if i==1 else 'invar',6,be=.002)
    m.rod(p+.028*d,p+.053*d,.017,'nickel',20,be=.002)
    m.rod(p+.046*d,p+.064*d,.014,'sleeve',14,.011,.001)
    for j in range(3):
        v=p+d*(.033+.005*j)
        m.rod(v,v+.002*d,.0185,'invar',16)
    if i%2:
        m.rod(p+.052*d,p+.059*d,.0143,'kapton',16)

def flexible_loom(i,path):
    """Flex the unsupported length only. Each sheath and its own tags share
    a mesh and deformation, so terminations stay in their glands."""
    m=Part('Flex_lead_'+str(i+1))
    pts=[V(p) for p in path]
    r=(.0102,.0091,.0107,.0075)[i]
    m.wire(pts,r,('jacket_grey','sleeve','tin_braid','invar')[i],8,12)
    # Sample arclength and cross-sections of the Catmull-Rom tube for the
    # sheathing labels. All rings on the tags are concentric with the run.
    rings=(len(pts)-1)*8+1
    p=[sum(m.v[12*j:12*j+12],V())/12 for j in range(rings)]
    tags=(((19,22,'invar'),(47,50,'old_enamel'),(52,53,'brass_tape')),
          ((15,20,'guide'),(56,58,'brass_tape')),
          ((24,27,'basalt'),(29,32,'old_enamel'),(54,56,'bushing')),
          ((41,46,'cold_plate'),))[i]
    for j,k,finish in tags:
        m.tube(p[j:k+1],r+.001,finish,12)
        for t in (j,k):
            d=(p[t+1]-p[t-1]).normalized()
            m.rod(p[t]-.0017*d,p[t]+.0017*d,r+.00165,'sleeve',12,be=.00065)
    if i==2:
        # A spiral guard is wrapped across the long return bend between
        # ferrules. Lay a folded edge into each turn of the overlapping tape.
        lengths=[0.]
        for a,b in zip(p,p[1:]):lengths.append(lengths[-1]+(b-a).length)
        def skin(t,theta,extra):
            j=next(h for h in range(1,rings) if lengths[h]>=t)
            q=(t-lengths[j-1])/(lengths[j]-lengths[j-1])
            def offset(k):
                u=m.v[k*12]-p[k]
                v=m.v[k*12+3]-p[k]
                return p[k]+(1+extra/r)*(u*cos(theta)+v*sin(theta))
            return offset(j-1).lerp(offset(j),q)
        for lo,hi,n in ((10,22,4),(33,48,7)):
            start=len(m.v)
            span=lengths[hi]-lengths[lo]
            pitch=span/(n+.84)
            for k in range(n*20+1):
                t=k/20
                a=t*tau
                for dist,h in ((0.,-.0003),(.071,.0011),(.74,.00091),(.84,-.0003)):
                    m.v.append(skin(lengths[lo]+(t+dist)*pitch,a,h))
                if k:
                    j=start+4*k
                    for o,finish in enumerate(('guide','foil','invar')):
                        m.face((j+o-4,j+o,j+o+1,j+o-3),finish,True)
    if i==0:
        # A small bonding lead tucked against the armoured cable. The old
        # tie between the two labels is still there under a new fastening.
        route=[]
        for j,c in enumerate(p):
            t=j/(len(p)-1)
            side=m.v[12*j+3]-c
            route.append(c+1.34*side*min(1.,t*15,(1-t)*15))
        m.tube(route,.0036,'brass_tape',7)
        for j in (11,37,60,68):
            d=(p[j+1]-p[j-1]).normalized()
            c=.76*p[j]+.24*route[j]
            m.rod(c-.0035*d,c+.0035*d,.0142,'black' if j!=60 else 'guide',12,be=.001)
            m.rod(c-.002*d,c+.002*d,.0145,'basalt',12)
    if i==3:
        m.finish()
        return
    # The same load event excites slightly different modes in the three
    # loose runs. The free part moves 5–9 mm transverse to its length.
    drift=(X*.88+Z*.49,-X*.48+Z*.85,X*.97-Z*.19)[i]
    def displacement(q):
        t=max(0.,min(1.,(q.y+.382)/.448))
        return q+drift*((.0088,.0067,.0093)[i]*sin(pi*t)**2)
    times=[(1,0.),(14+i,0.)]
    period=(11,14,17)[i]
    for k,v in enumerate((.99,-.72,.49,-.318,.174,-.089,.043,-.018,.0)):
        times.append((25+i*2+k*period,v))
    morph(m,[('Release',[displacement(q) for q in m.v],times)])


def service_runs():
    # All four runs terminate on the fixed cross rail, above the traverse.
    m=Part('Service_loops')
    m.box((.009,.125,.342),(.408,.085,.055),'basalt',.005,ch=.014)
    m.box((.003,.12,.369),(.411,.082,.01),'guide',.001)
    for s in (-1,1):
        p=V((s*.193,.121,.343))
        m.box(p,(.04,.099,.071),'invar',.003)
        m.bar(p,(s*.19,.204,.314),.027,.025,'ivory',.001)
        m.bolt(p+.035*Z,Z,.007)
    # Asymmetric service allowance and two loops with set in the jacket.
    for i in range(LOOMS):
        p=V((.208-.069*i,-.434,.293))
        q=V((.139-.072*i,.124,.374))
        connector(m,p,Z,i)
        m.rod(q-.006*Z,q+.021*Z,.021,'basalt',6,be=.002)
        m.rod(q+.018*Z,q+.036*Z,.015,'rim',16,.011,.001)
        path=[p+.055*Z,p+V((.006,-.01,.106+i*.008))]
        if i==0:
            path += [(.231,-.424,.458),(.243,-.343,.491),(.213,-.288,.467),(.195,-.279,.443),(.181,-.193,.426)]
        elif i==1:
            path += [(.114,-.388,.449),(.106,-.318,.45),(.119,-.239,.481),(.111,-.168,.484)]
        elif i==2:
            path += [(.026,-.408,.439),(-.009,-.375,.521),(-.023,-.244,.525),(.005,-.163,.48)]
        else:
            path += [(-.043,-.397,.427),(-.091,-.362,.447),(-.121,-.246,.463),(-.084,-.142,.464)]
        path += [q+V((.03,-.16,.07+i*.014)),q+V((.009,-.035,.094+i*.017)),q+.066*Z,q+.031*Z]
        flexible_loom(i,path)
        for j in (0,-3):
            a=path[j]
            d=(path[j+1]-a).normalized()
            m.rod(a+.013*d,a+.029*d,.0119,'kapton' if i in (0,3) else 'invar',16)
    m.finish()



def build():
    global col
    col=bpy.data.collections.new('REEL')
    bpy.context.scene.collection.children.link(col)
    mats.clear()
    palette()
    mast()
    root_hardware()
    generator()
    gear()
    blanket()
    frame_foot()
    earth_bond()
    reel()
    brake()
    brake_status()
    capture()
    wear_strip()
    rim_services()
    stays()
    level_wind()
    level_drive()
    braid()
    rollers()
    cutter()
    damper()
    bellows()
    release_leads()
    service_runs()
    lights()
