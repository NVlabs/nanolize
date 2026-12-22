"""Tools for The watch left running. Dimensions in millimetres above TOP.
The layout follows TOOLS_XY, with the tweezers registered on BALANCE.
Keep HEART_XY empty and the 40 mm guard band below 16 mm above the mat.
A Part batches all fixed components for one portable item into a mesh,
X for horizontal shafts (tips first), Z for upright turned work. Text is
a separate built-in font object. S2's main detail runs from y=-300 to y=0.
Two moving corners use tracing() and lift_tissue(), including the paper return.
The seeds below are per prop family so edits don't move other clusters.
"""
import math, random
from math import sin, cos, pi, tau, radians as rad
import bpy, base
from mathutils import Vector, Matrix

SEED=317644
LOUPES=2
TWEEZERS=3
DRIVERS=9
OILERS=4
POTS=3
BROACHES=7
BRUSHES=2
PEGS=6
WRAPS=3
DIVIDER_ARMS=4
BLADES=9
SPARES=27
SWARF=18
LINT=13
PRINTS=3
SPILLS=4
CHIPS=5
CURLS=2
STAND_DRIVERS=6
LOOSE_DRIVERS=[(239,-67,2.27,-64),(305,-78,31.270,-57),(274,-117,14.38,-98)]
PAPER_GUST=[(0,.08),(14,.26),(22,.15),(32,.38),(38,.32),(53,1),
            (59,.68),(65,.77),(78,.25),(82,.3),(97,.012),(111,.18),(122,.08)]

PFX='TOOLS_'
MM=.001
M={}
C=None
R=random.Random(SEED)
U=R.uniform
# all layout offsets measured relative to this survey datum
ORIGIN=(base.TOOLS_XY[0]+.135,base.TOOLS_XY[3]-.005,base.TOP)
def pos(x,y,z):
    return tuple(t+v*MM for t,v in zip(ORIGIN,(x,y,z)))

def finish(name, c, metal=0, rough=.48, dark=None, scale=170, tooth=.13, grain=1,coat=0, trans=0, alpha=1):
    m=bpy.data.materials.new(PFX+name)
    M[name]=m
    m.use_nodes=True
    m.diffuse_color=(*c,1)
    t=m.node_tree
    node=t.nodes.new
    wire=t.links.new
    p=t.nodes.get('Principled BSDF')
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    p.inputs['Coat Weight'].default_value=coat
    p.inputs['Coat Roughness'].default_value=.17
    p.inputs['Base Color'].default_value=(*c,1)
    p.inputs['Transmission Weight'].default_value=trans
    p.inputs['Alpha'].default_value=alpha
    if dark is None: return
    coord=node('ShaderNodeTexCoord').outputs['Object']
    def noise(freq,stretch,detail):
        tex=node('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value=freq
        tex.inputs['Detail'].default_value=detail
        tex.inputs['Roughness'].default_value=.59
        mul=node('ShaderNodeVectorMath')
        mul.operation='MULTIPLY'
        mul.inputs[1].default_value=stretch
        wire(coord,mul.inputs[0])
        wire(mul.outputs[0],tex.inputs[0])
        return tex.outputs[0]
    age=noise(scale,(1,1,1),5)
    micro=noise(2450,(1/grain,1,1),2)
    def ramp(src,a,b,lo,hi):
        v=node('ShaderNodeValToRGB')
        wire(src,v.inputs[0])
        for k,f,col in zip(v.color_ramp.elements,(lo,hi),(a,b)):
            k.position=f
            k.color=(*col,1)
        return v.outputs[0]
    if name in {'silver','steel','honed','brass','gilt','blue','gun'}:
        dark=tuple(.54*b+.46*a for a,b in zip(dark,c))
    pigment=ramp(age,dark,c,.265,.685)
    mix=node('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=.48
    wire(pigment,mix.inputs[1])
    wire(ramp(micro,(.53,)*3,(1.07,)*3,.27,.66),mix.inputs[2])
    wire(mix.outputs[0],p.inputs['Base Color'])
    wire(ramp(age,(min(.95,rough+(.10 if metal>.78 else .158)),)*3,(max(.06,rough-.092),)*3,.34,.63),p.inputs['Roughness'])
    bump=node('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.000065
    bump.inputs['Strength'].default_value=tooth
    wire(micro,bump.inputs['Height'])
    wire(bump.outputs[0],p.inputs['Normal'])

def palette():
    finish('silver',(.81,.84,.84),.89,.245,(.31,.30,.265),260,.1,15)
    finish('steel',(.62,.637,.68),.87,.27,(.135,.12,.114),170,.16,21)
    finish('honed',(.79,.82,.84),.945,.174,(.44,.44,.42),490,.055,4)
    finish('blue',(.075,.137,.29),.88,.24,(.022,.031,.063))
    finish('gun',(.145,.136,.138),.87,.31,(.032,.033,.031))
    finish('brass',(.795,.485,.162),.85,.259,(.23,.096,.031),200,.13,9)
    finish('bronze',(.48,.245,.067),.76,.36,(.063,.065,.048),370,.22,3)
    finish('gilt',(.84,.61,.262),.93,.195,(.55,.294,.058))
    finish('ebonite',(.068,.054,.046),.09,.29,(.009,.009,.013),251,.23,3,.225)
    finish('horn',(.464,.159,.036),.09,.3,(.027,.012,.009),214,.21,7,.29)
    finish('walnut',(.24,.089,.034),0,.39,(.044,.015,.009),96,.27,24,.15)
    finish('hide',(.25,.074,.034),0,.52,(.065,.013,.009),145,.48)
    finish('oak',(.53,.304,.124),0,.43,(.218,.09,.028),105,.38,18)
    finish('peg',(.8,.617,.382),0,.53,(.44,.212,.066),224,.23,12)
    finish('red',(.79,.041,.018),0,.195,(.39,.014,.009),225,.105,3,.35)
    finish('oxide',(.43,.108,.058),0,.53,(.172,.034,.019))
    finish('jade',(.074,.33,.254),.09,.28,(.022,.116,.094))
    finish('cream',(.78,.68,.47),.03,.31,(.442,.325,.157),345,.17,5,.21)
    finish('lapis',(.062,.169,.452),.11,.27,(.032,.058,.19))
    finish('lacquer',(.713,.395,.053),0,.29,(.281,.102,.028),172,.27,9,.17)
    finish('ochre',(.74,.405,.044),0,.34,(.49,.206,.017))
    finish('wine',(.37,.046,.088),0,.36,(.116,.012,.021))
    finish('agate',(.57,.384,.27),0,.19,(.258,.105,.057),100,.07,7,.39)
    finish('bottle',(.063,.187,.117),.04,.129,(.014,.062,.026),112,.078,1,.52,.39)
    finish('medicine',(.209,.086,.021),.06,.11,coat=.34)
    finish('cork',(.56,.315,.125),0,.61,(.176,.071,.016),660,.68,2)
    finish('lens',(.875,.969,.983),0,.052,trans=.98)
    finish('smudge',(.615,.556,.441),0,.48,alpha=.265)
    finish('oil',(.097,.071,.029),.05,.214,coat=.19,alpha=.56)
    finish('ruby',(.66,.014,.051),.15,.186,(.152,.003,.03),500,.037,1,.56,.21)
    finish('amber',(.33,.104,.015),.08,.15,(.063,.018,.003),140,.04,1,.5)
    finish('pitch',(.011,.008,.006),.04,.55)
    finish('crumb',(.256,.134,.062),0,.65)
    finish('stamp',(.201,.133,.245),.03,.67,alpha=.63)
    finish('ink',(.062,.051,.048),.09,.67)
    finish('rule',(.236,.282,.286),0,.71)
    finish('label',(.725,.599,.409),0,.69,(.52,.388,.26),88,.45)
    finish('tissue',(.68,.651,.519),0,.61,(.37,.331,.245),65,.35,1,0,0,.635)
    finish('chamois',(.67,.424,.193),0,.73,(.258,.132,.05),57,.59)
    finish('nap',(.74,.529,.259),0,.76)
    finish('wax',(.385,.475,.453),0,.68,(.063,.105,.137),246,.72)

class Part:
    """Mesh batching in the object's own frame. No render-time Python."""
    def __init__(self,name,x,y,z=0,yaw=0,pitch=0,roll=0):
        self.name=PFX+name
        self.p=pos(x,y,z)
        self.rot=tuple(map(rad,(roll,pitch,yaw)))
        self.v=[]; self.f=[]; self.idx=[]; self.sm=[]
        self.slots={}
        self.A=Matrix.Identity(4)
    def add(self,m,v,f,smooth=False):
        k=len(self.v)
        self.v.extend(tuple(self.A @ Vector(pt)) for pt in v)
        self.f.extend(tuple(k+i for i in face) for face in f)
        self.idx.extend([self.slots.setdefault(m,len(self.slots))]*len(f))
        self.sm.extend([smooth]*len(f))
    def done(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata([(x*MM,y*MM,z*MM) for x,y,z in self.v],[],self.f)
        for m in self.slots: me.materials.append(M[m])
        me.polygons.foreach_set('material_index',self.idx)
        me.polygons.foreach_set('use_smooth',self.sm)
        me.update()
        me.set_sharp_from_angle(angle=rad(38))
        o=bpy.data.objects.new(self.name,me)
        C.objects.link(o)
        o.location=self.p
        o.rotation_euler=self.rot
        return o
    def frame(self,x=0,y=0,z=0,yaw=0,pitch=0,roll=0):
        self.A=Matrix.Translation((x,y,z)) @ Matrix.Rotation(rad(yaw),4,'Z') @ Matrix.Rotation(rad(pitch),4,'Y') @ Matrix.Rotation(rad(roll),4,'X')
    def loft(self,m,rings,cap=True,smooth=True,closed=False):
        n=len(rings[0]); h=len(rings)
        faces=[(j*n+i,j*n+(i+1)%n,((j+1)%h)*n+(i+1)%n,((j+1)%h)*n+i) for j in range(h-1+int(closed)) for i in range(n)]
        if cap: faces += [tuple(range(n-1,-1,-1)),tuple(range((h-1)*n,h*n))]
        self.add(m,[p for row in rings for p in row],faces,smooth)
    def turn(self,m,prof,x=0,y=0,z=0,n=32,X=False,ring=False,flat=False,phase=0):
        rings=[]
        for d,r in prof:
            a=[(cos(i*tau/n+phase)*r,sin(i*tau/n+phase)*r) for i in range(n)]
            rings.append([(x+d,y+u,z+v) if X else (x+u,y+v,z+d) for u,v in a])
        self.loft(m,rings,not ring,not flat,ring)
    def rod(self,m,prof,y=0,z=0,n=24,**kw):
        self.turn(m,prof,0,y,z,n,True,**kw)
    def cyl(self,m,x,y,z,r,h,b=.12,n=28,X=False):
        b=min(r*.35,h*.4,b)
        self.turn(m,[(0,r-b),(b,r),(h-b,r),(h,r-b)] if b else [(0,r),(h,r)],x,y,z,n,X)
    def ring(self,m,x,y,z,r,a,h,n=32,X=False):
        b=min(.2,(r-a)*.33,h*.32)
        self.turn(m,[(0,r-b),(b,r),(h-b,r),(h,r-b),(h,a+b),(h-b,a),(b,a),(0,a+b)],x,y,z,n,X,True)
    def box(self,m,x,y,z,w,d,h,b=.16):
        b=min(b,w*.42,d*.42,h*.42)
        def row(t,e):
            a=w/2-e; c=d/2-e; k=max(.001,b-e*.65)
            return [(x+i,y+j,z+t) for i,j in [(-a+k,-c),(a-k,-c),(a,-c+k),(a,c-k),(a-k,c),(-a+k,c),(-a,c-k),(-a,-c+k)]]
        if b: self.loft(m,[row(-h/2,b),row(-h/2+b,0),row(h/2-b,0),row(h/2,b)])
        else: self.loft(m,[[(x+i*w*.5,y+j*d*.5,z+t) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]] for t in (-h*.5,h*.5)],smooth=False)
    def plate(self,m,xy,z,h,b=.12):
        # counterclockwise outline. Offset each adjacent edge inwards for a small chamfer
        vv=[Vector(p) for p in xy]
        if sum(p.x*q.y-q.x*p.y for p,q in zip(vv,vv[1:]+vv[:1]))<0: vv.reverse()
        b=min(h*.4,b)
        rows=[]
        for e,t in ([(b,z),(0,z+b),(0,z+h-b),(b,z+h)] if b else [(0,z),(0,z+h)]):
            row=[]
            for i,p in enumerate(vv):
                v=(p-vv[i-1]).normalized()+(vv[(i+1)%len(vv)]-p).normalized()
                q=p+Vector((-v.y,v.x))*e*2/max(.65,v.length_squared)
                row.append((*q,t))
            rows.append(row)
        self.loft(m,rows)
    def wire(self,m,path,r=.12,n=6):
        pts=list(map(Vector,path))
        rings=[]
        u=None
        for i,p in enumerate(pts):
            t=(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized()
            if u is None: u=Vector((0,0,1)) if abs(t.z)<.85 else Vector((0,1,0))
            v=t.cross(u).normalized()
            u=v.cross(t).normalized()
            w=r[i] if isinstance(r,list) else r
            rings.append([p+w*(u*cos(tau*j/n)+v*sin(tau*j/n)) for j in range(n)])
        self.loft(m,rings)
    def blob(self,m,x,y,z,a,b,c,n=12,fuzz=.08,l=6):
        rings=[]
        for j in range(l+1):
            p=(j/l-.5)*3.05
            row=[]
            for i in range(n):
                t=i*tau/n; s=U(1-fuzz,1+fuzz)
                row.append((x+a*cos(t)*cos(p)*s,y+b*sin(t)*cos(p)*s,z+c*sin(p)*(1+(s-1)*.24)))
            rings.append(row)
        self.loft(m,rings)

def arc(x,y,z,r,a,b,n):
    return [(x+r*cos(t),y+r*sin(t),z) for t in [a+(b-a)*i/n for i in range(n+1)]]

def loupe(i):
    R.seed(SEED+100+i)
    side=i==1
    a=Part('Loupe couchée' if side else 'Loupe de travail',374 if side else 102,-104 if side else -106,0,12 if side else -13,0,98.12 if side else 0)
    m='horn' if side else 'ebonite'
    a.turn(m,[(0,19.4),(.3,20.3),(1.1,20.8),(2.6,20.6),(3.3,20),(4.4,18.2),(6,18),(8,18.1),(9,18.45),(10,18.4),(11,18.1),(30,14.4),(31.8,14.25),(32.3,14.7),(33.1,15.2),(35.8,15.2),(36.4,14.7),(36.4,12.8),(35,12.4),(29,12.8),(4,16.5),(1,16.8),(0,17.6)],n=80,ring=True)
    a.ring('bronze' if not side else 'silver',0,0,35.8,15,12,1,72)
    a.turn(m,[(36.6,14.9),(37,15.3),(41,15.3),(42,14.8),(42.45,14.1),(42.45,12.5),(42,12.1),(41.2,11.95),(40,12),(40,12.9),(36.6,12.9)],n=80,ring=True)
    a.ring('gun',0,0,39.4,13,11.8,1.2,72)
    a.turn('lens',[(36.4,1),(36.55,5),(37.1,9),(37.9,12.7),(39.6,12.8),(40.49,11),(41.31,8),(41.83,5),(42.04,2),(42.06,.4)],n=72)
    if not side:
        a.wire('steel',arc(0,0,6.7,18.8,-1.25,4.85,64),.79,9)
        for j in (-1,1):
            a.wire('silver',[(4+j*1.4,-18,6.7),(6+j*1.4,-22,6),(11+j*1.5,-25,4),(19+j*.9,-25,1.1),(24+j*.9,-22,1)],.75,8)
        a.wire('steel',arc(24,-19,1.1,3.25,-pi*.5,1.52*pi,26),.68,8)
    optics(a,i)
    thumbprints(a,i)
    loupe_repair(a,i)
    ob=a.done()
    if side:
        zrow=ob.rotation_euler.to_matrix()[2]
        ob.location.z=base.TOP-min(zrow.dot(v.co) for v in ob.data.vertices)

def tweezers(i):
    R.seed(SEED+200+i)
    bx,by=base.BALANCE[:2]
    tip=(1000*bx+25,1000*by-66)
    x,y,ang,L=[(*tip,-49,133),(-127,-224,-22,107),(265,-88,-47,125)][i]
    a=Part('Brucelles '+['fines','coudées','laiton'][i],x,y,0,ang)
    m=['silver','steel','brass'][i]
    grain=['steel','honed','bronze'][i]
    # edge facets on each limb, ground flat on the inner gripping faces
    for k in [-1,1]:
        rings=[]
        for f,d,t,h in [(0,.84,.212,.35),(.012,.933,.29,.53),(.054,1.6,.56,1.4),(.19,3.4,1.1,3.2),(.34,4,1.4,4.4),(.64,2.92,1.55,5),(.82,1.41,1.67,4.98),(.89,.9,1.78,4.84),(.97,.89,1.78,4.35),(.989,.81,1.61,3.15),(.997,.75,1.47,1.93),(1,.71,1.41,.76)]:
            off=(1-f/.19)**2*5 if i==1 and f<.19 else 0
            if i==1 and k==1 and f==.19: d+=1.46
            if i==2 and f<=.19: h+=.86
            b=min(.29,t*.32)
            v=t/2
            rings.append([(f*L,k*d+off+u,5+w) for u,w in [(-v+b,-h),(v-b,-h),(v,-h+b),(v,h-b),(v-b,h),(-v+b,h),(-v,h-b),(-v,-h+b)]])
        a.loft(m,rings)
        # grooves cut by a fine file. Include a bright shoulder next to each slot
        N=[29,18,23][i]
        for j in range(N):
            f=.347+.254*j/N
            d=4-(f-.34)*3.6
            t=.7+(f-.34)*.25
            for off,c,r in [(0,'gun' if i!=2 else 'bronze',.107),(.19,'honed' if i!=2 else 'gilt',.057)]:
                x0=f*L+off
                a.wire(c,[(x0,k*(d+t),1.56),(x0,k*(d+t),8.41)],r,5)
        # light band from the tip grinding wheel, and a curled wire edge
        for j in range(3):
            f=.026+.01*j
            d=1.16+(f-.026)*13
            off=5*(1-f/.19)**2 if i==1 else 0
            a.wire('gun',[(f*L,k*(d+.205)+off,4.48),(f*L,k*(d+.205)+off,5.58)],.074,4)
        if k==-1 and i!=1:
            a.wire('honed',[(.62,-.91,5.32),(.08,-.88,5.38),(-.27,-1.03,5.62),(-.42,-1.26,5.48)],[.086,.084,.043,.017],5)
        for j in range(31):
            f=U(.357,.84)
            x=f*L
            def edge(X):
                t=X/L
                return (4-(t-.34)*3.6,9.4+(t-.34)*2) if t<.64 else (2.92-(t-.64)*8.3889,10-.111*(t-.64))
            d,h=edge(x)
            dx=U(1.4,5.1)
            d1,h1=edge(x+dx)
            off=U(-.39,.39)
            a.wire(R.choice([grain,'honed','gun']),[(x,k*(d+off),h),(x+dx*.5,k*((d+d1)*.5+off),(h+h1)*.5),(x+dx,k*(d1+off)+U(-.16,.16),h1)],[.005,U(.019,.065),.008],4)
    # Pressed pivot heads and a through pin at the heel
    for X in ([.912,.954] if i!=1 else [.923]):
        for s in (-1,1):
            a.frame(X*L,s*1.75,5,roll=-90*s)
            a.ring('gun',0,0,0,1.64,.99,.29,20)
            a.cyl('bronze' if not i else 'silver',0,0,0,1.19,.47,.23,24)
            a.cyl('silver' if not i else 'bronze',0,0,.46,.54,.12,.061,16)
    a.frame()
    if i==1:
        a.frame(.49*L,0,5,roll=90)
        a.cyl('bronze',0,0,-5.81,.87,11.62,.17,14)
        a.cyl('brass',0,0,-4.65,1.43,1.41,.19,18)
        screw(a,0,0,4.84,1.54)
        a.frame()
    else:
        # shallow line stamp on taper
        vertical_print(a,['N° 3   FIN','','LAITON'][i],L*.736,-2.953,5,2.89,'ink',math.degrees(math.atan(8.06/L)))
    prints_on_steel(a,i,L)
    a.done()

def knurl(a,x0,x1,r,n,rows,m='silver',patina='bronze',dz=0):
    """Two opposite cuts around a grip leave raised diamond lands."""
    pitch=(x1-x0)/rows
    dt=tau/n
    for j in range(2*rows-1):
        x=x0+pitch*(j+1)*.5
        for k in range(n):
            t=(k+(j%2)*.5)*dt
            top=r+U(.088,.126)
            v=[]
            for q,h in [(1,r-.117),(.4,top)]:
                for dx,d in [(-1,0),(0,-1),(1,0),(0,1)]:
                    u=t+d*q*dt*.5
                    v.append((x+dx*pitch*.5*q,h*cos(u),dz+h*sin(u)))
            stain=sin(5*t+x*.41)+cos(x*.72+.3*t)
            material=('tarnish' if m=='brass' else 'gun') if stain>1.42 else (patina if R.random()<.103 else m)
            a.add(material,v,[(i+4,(i+1)%4+4,(i+1)%4,i) for i in range(4)]+[(7,6,5,4)])
    for x in (x0-.5,x1):
        a.cyl('honed' if m=='silver' else 'gilt',x,0,dz,r+.065,.5,.105,28,True)

def chipped_band(a,m,x0,x1,r,t,depth=1.3,n=42):
    rings=[]
    for k in range(4):
        row=[]
        for j in range(n):
            u=tau*j/n
            d=abs(math.atan2(sin(u-t),cos(u-t)))
            nick=depth*max(0,1-d/.424)*(.92+.24*cos(21*u))
            x=[x0,x0+.18,x1-.18,x1][k]
            h=r-[.21,0,0,.21][k]
            if k<2: x+=nick
            row.append((x,h*cos(u),h*sin(u)))
        rings.append(row)
    a.loft(m,rings)

def driver(x,y,z,ang,i,up=False):
    R.seed(SEED+400+i)
    tilt={0:4.45,1:7.26,2:4.41,6:6.44,7:7.53,8:6.41}
    if up:
        ang+={0:146,1:-174,2:61,6:111,7:-174,8:163}[i]
        pitch=-90+tilt[i]
        x-=1.17*cos(rad(ang)); y-=1.17*sin(rad(ang))
    else:
        pitch={3:-2.1,4:17.314,5:5.948}[i]
    a=Part('Tournevis %02d'%i,x,y,z,ang,pitch)
    color=['lapis','ochre','jade','wine','ebonite','red','cream','oxide','jade'][i]
    r=2.43+.155*i
    if i>=6:r=[2.32,2.68,3.01][i-6]
    # Driver 3 has a broken replaceable blade. The other broken tip belongs to oiler 3.
    thick=.126+i*.045
    b=.43+i*.128
    profile=[(0,b,thick),(1.32,b,thick*1.92),(4.9,b,.63*b),(5.91,b,b)]
    rings=[]
    for d,f,h in profile:
        row=[]
        for j in range(12):
            t=j*tau/12
            off=(1.52+U(-.31,.27)+cos(t)*.71) if i==3 and d<=1.32 else 0
            x0=(off+.55*d if off else d)
            row.append((x0,f*cos(t),h*sin(t)))
        rings.append(row)
    a.loft('honed' if i!=3 else 'steel',rings)
    a.rod('blue' if i in (1,4) else 'gun',[(5.9,b),(7.3,1.04),(17.38,1.14)])
    if i>=6:
        replacement(a,i,r,color)
        return
    a.rod('nickel' if i!=1 else 'tarnish',[(16.4,1.58),(16.88,1.95),(19.5,2.01),(20,1.88),(26,2.43),(27,r),(42,r),(43,r-.14),(51,r-.14),(52,r),(78,r),(79,r-.35),(81,1.75),(87,1.75)])
    a.frame(21.3,0,1.8,roll=24)
    screw(a,0,0,0,.95,'blue',i)
    a.frame()
    for x0 in (17.35,24.91,43.07,49.7,72.8,74,75.2,79):
        rr=(2.03 if x0<18 else 2.41) if x0<26 else (r+.055 if x0<79 else r-.22)
        a.cyl('bronze' if i==1 else 'gun',x0,0,0,rr,.32,.077,21,True)
    knurl(a,28,42,r+.12,15,10,['nickel','brass','silver','nickel','silver','steel'][i],'tarnish')
    knurl(a,52,71,r+.12,16,14,['silver','brass','nickel','steel','brass','nickel'][i],'tarnish')
    chipped_band(a,color,44,49.41,r+.21,[.28,.98,-.12,1.73,1.65,2.12][i],3.31 if i<CHIPS else 1.72)
    a.rod('bronze',[(80.35,1.92),(80.56,2.39),(81.54,2.39),(81.78,2.05)],n=22)
    # pivot with separate spinning rest, enamel and a stepped cap
    a.rod('gun',[(82,3),(83,4.8),(84,5.3),(88,5.3),(89,4.8),(90,3),(90.5,1)],n=10,flat=True)
    a.cyl('silver',83.6,0,0,5.28,.54,.14,30,True)
    a.cyl('bronze',87.8,0,0,5.27,.45,.094,32,True)
    chipped_band(a,color,88.94,90.57,4.35,(i*1.34)%tau,1.27 if i%2==0 else .54,32)
    a.rod('silver',[(90.49,2.71),(90.8,2.64),(91,1.77),(91.08,.57)])
    a.done()

def socket(a,x,y,w,d,r):
    n=32
    a.cyl('pitch',x,y,7,r,1,.08,n)
    c0=arc(x,y,30,r+.33,0,tau*(n-1)/n,n-1)
    c1=arc(x,y,29.69,r,0,tau*(n-1)/n,n-1)
    c2=arc(x,y,8,r,0,tau*(n-1)/n,n-1)
    sq=[]
    for j in range(n):
        t=tau*j/n
        scale=max(abs(cos(t)),abs(sin(t)))
        sq.append((x+w/2*cos(t)/scale,y+d/2*sin(t)/scale,30))
    a.loft('oak',[sq,c0,c1],False)
    a.loft('walnut',[c1,c2],False)
    a.ring('bronze' if R.random()<.39 else 'brass',x,y,29.89,5.31,r,.69)

def vertical_print(a,body,x,y,z,size,col,rot=0):
    ob=type_on(a,body,x,y,z,size,col,rot)
    ob.rotation_euler.rotate_axis('X',pi/2)
    return ob

def stand():
    R.seed(SEED+300)
    x,y,ang=347,-46,13
    a=Part('Porte tournevis',x,y,0,ang)
    a.box('walnut',0,0,5.62,110,49,4.76,1.49)
    a.box('bronze',0,0,4.5,114,52,3,.55)
    for j in (-1,1):
        a.box('walnut',0,j*23.25,18.3,109.6,2.5,21.4,.51)
        a.box('walnut',j*52.45,0,18.3,4.7,44,21.4,.56)
        a.box('oak',0,j*23,29,108,2,2,.31)
        a.box('oak',j*52.05,0,29,3.9,44,2,.24)
        a.box('brass',0,j*24.5,27.3,108,.62,.65,.17)
        a.box('bronze',0,j*24.5,8.4,108,.57,.89,.16)
        for k in (-1,1):
            if (j,k)==(-1,-1):
                for l in range(6):
                    a.frame(-44+U(-.9,.9),-20+U(-1,1),.25+l*.5,U(-14,-4))
                    a.box('label',0,0,0,21,23,.5,.08)
                    a.box('oxide',1,-9,.251,17,.47,.03,0)
                a.frame()
            else: a.cyl('ebonite',j*45,k*17,0,5.2,3.5)
            screw(a,j*51.95,k*20.2,29.84,1.56,'brass')
    for j in (-1,1):
        for i in range(6):
            dx,dy=16.7*(i-2.5),j*11
            socket(a,dx,dy,16.7,22,4.18)
            type_on(a,['0,50','0,65','0,80','1,00','1,20','1,40','1,60','1,80','2,00','2,20','2,40','2,60'][i+3*(1-j)],dx,dy-8,30.035,2.46,'ink')
            if (j,i) in [(1,0),(-1,1),(1,4),(1,2),(-1,3),(-1,5)]:
                w=rad(ang)
                slot={0:0,1:1,4:2,2:6,3:7,5:8}[i]
                stop=(10.,16.,8.31,0,0,0,12,18,14)[slot]
                a.cyl('pitch',dx,dy,7.97,4.12,stop-7.97,.09,32)
                driver(x+dx*cos(w)-dy*sin(w),y+dx*sin(w)+dy*cos(w),stop,ang,slot,True)
    # engraved service plate, little mismatched fixing and a split veneer on the corner
    a.box('bronze',-7,-24.9,17.7,49,1,13,.33)
    a.box('gilt',-7,-25.4,17.7,47,.39,11.1,.13)
    vertical_print(a,'TOURNEVIS',-7,-25.62,18.63,4.25,'nap')
    vertical_print(a,'0,50    —    2,60',-7,-25.62,14.92,2.09,'label')
    for k in [-1,1]:
        a.frame(-7+20*k,-25.5,17.74,roll=90)
        screw(a,0,0,0,1.42,'blue' if k<0 else 'steel')
    a.frame()
    for k in range(31):
        u=U(-53,36); v=R.choice([U(7,9.4),U(24,27)])
        a.wire(R.choice(['oak','crumb','pitch']),[(u,-24.52,v),(u+U(3,9),-24.52,v+U(-.3,.3)),(u+U(10,17),-24.52,v+U(-.37,.41))],[.018,U(.065,.25),.02],4)
    veneer(a)
    a.done()

def oiler(i):
    R.seed(SEED+500+i)
    # The green one has rolled round, and the fine tip of the black oiler broke.
    x,y,z,w=[(43,-140,3.977,-21),(149,-77,4.18,-70),(210,-127,4.16,125),(220,-65,3.977,-82)][i]
    a=Part('Pique huile '+str(i),x,y,z,w)
    m=['red','cream','jade','ebonite'][i]
    length=[95,85,82,76][i]
    if i==3:
        a.rod('steel',[(6,.24),(7,.29),(13,.36),(21,.83),(23,1.26),(30,1.34)])
        a.wire('silver',[(5.66,.12,.17),(6.37,-.04,.17),(6.42,-.26,.19)],.09,4)
    else:
        a.rod('blue' if i==2 else 'honed',[(0,.106),(.5,.25),(1,.104),(13,.42),(21,.83),(23,1.26),(30,1.34)])
        a.blob('oil',.31,0,0,.66,.32,.31,9,.06,4)
    fm=['brass','silver','bronze','silver'][i]
    a.rod(fm,[(20.5,.81),(21,1.44),(22.7,1.49),(23.2,1.69),(26,2.06),(28,2.06),(30,2.46),(31,3.38),(35.56,3.55),(36,3.28)])
    for j in range(3):
        a.cyl('gun',24+j*1.42,0,0,1.91+j*.12,.29,.079,25,True)
    knurl(a,31,35,3.55,18,4,fm,'bronze')
    d=length
    a.rod(m,[(35,3.3),(36,3.77),(39.4,3.73),(46,3.27),(d-14,3.12),(d-9,3.4),(d-6,3.97),(d-3,3.95),(d-1,3.3),(d,1.5),(d+.1,.5)],n=32)
    a.cyl('gun',36.4,0,0,3.795,.44,.081,32,True)
    for j in range(i+1):
        a.cyl('gilt' if i!=1 else 'steel',d-11-j*1.35,0,0,3.39-j*.08,.62,.12,32,True)
    a.rod('gun',[(d-3,3.92),(d-2.51,3.975),(d-2.12,3.82),(d-.66,3.23),(d+.33,2.39),(d+.54,.62)])
    a.cyl(fm,d+.22,0,0,2.37,.54,.18,28,True)
    a.cyl(m,d+.68,0,0,1.61,.29,.086,24,True)
    # The inner material shows along the torn rubber sleeve.
    if i!=2:
        rows=[]
        mid=[2.47,1.66,0,1.9][i]
        for j in range(5):
            row=[]
            for k in range(41):
                t=mid+.09+(tau-.18)*k/40
                split=(abs(2*k/40-1))**22
                f=U(-.25,.25)
                x0=39.5+split*3.1+f
                x1=min(58+i*1.5,d-17)-split*5.71+f*1.5
                x=[x0,x0+.47,x0*.5+x1*.5,x1-.47,x1][j]
                r=(3.7-.069*(x-39.4) if x<46 else 3.27-.15*(x-46)/(d-60))
                r+=([.03,.18,.19,.162,.02][j]+split*U(.08,.29))
                row.append((x,cos(t)*r,sin(t)*r))
            rows.append(row)
        a.add(['red','cream','jade','gun'][i],[p for row in rows for p in row],[(j*41+k,j*41+k+1,j*41+k+42,j*41+k+41) for j in range(4) for k in range(40)],True)
        for j in range(3):
            t=mid+U(-.12,.12)
            a.wire(R.choice(['crumb','peg','ink']),[(41,3.81*cos(t),3.81*sin(t)),(43,3.66*cos(t),3.66*sin(t)),(45+U(1,4),3.43*cos(t-.05),3.43*sin(t-.05))],[.14,.068,.02],5)
        for k in range(3):
            a.cyl(m,42.7+3*k,0,0,3.786-.165*k,.56,.087,32,True)
    handle_repair(a,i,d)
    a.done()

def optics(a,i):
    # Lens retaining ring, index scales, rubbed gilt pinstripe and spanner slots
    for z,r,h,m in [(4.14,18.82,.48,'bronze'),(8.93,18.49,.42,'brass'),(11.55,18.08,.37,'gun'),(29.32,14.61,.42,'bronze'),(30.01,14.51,.28,'bronze'),(33.62,15.34,.35,'gun'),(35,15.31,.41,'bronze')]:
        # Bands are set into the solid loupe shell. Only the outer face
        # and its two shoulders stand proud of it.
        a.loft(m,[arc(0,0,t,rr,0,tau*59/60,59) for rr,t in
                  [(r-.38,z),(r,z+.052),(r,z+h-.054),(r-.38,z+h)]],cap=False)
    a.ring('brass' if not i else 'silver',0,0,42.45,13.37,12.34,.19,72)
    for j in range(2):
        a.frame(yaw=68+j*180)
        a.box('pitch',13.43,0,42.648,2.27,.9,.07,.02)
    a.frame()
    for j in range(84 if not i else 63):
        t=tau*j/(84 if not i else 63)
        r=15.31
        a.wire('gun' if not i else 'bronze',[(r*cos(t),r*sin(t),37.48),(r*cos(t),r*sin(t),40.88)],.107,4)
    if not i:
        # etched 4x and its key line, conform to the tapered ebonite
        def wrap(p):
            x,z=p
            t=x/16.0+.73
            r=18.113-(z-11)*3.7/19
            return (r*sin(t),-r*cos(t),z)
        for stroke in [
             [(-4.48,25.51),(-7.62,20.07),(-2.91,20.07)],
             [(-4.24,25.56),(-4.24,18.37)],
             [(-5.44,18.37),(-3.49,18.37)],
             [(-2.14,22.34),(1.92,18.31)],[(-1.95,18.34),(1.93,22.31)]]:
            pts=[]
            for s,t in zip(stroke,stroke[1:]):
                pts.extend(wrap(Vector(s).lerp(Vector(t),j/5)) for j in range(5))
            a.wire('gilt',pts+[wrap(stroke[-1])],.185,6)
        for z,r in [(16.8,2.17),(24.8,1.39),(13.9,1.05)]:
            angle=1.325+(.095 if z==24.8 else 0)
            rr=18.09-(z-11)*3.7/19
            a.frame(rr*sin(angle),-rr*cos(angle),z,yaw=math.degrees(angle),roll=79.3)
            a.cyl('pitch',0,0,-.33,r,.41,.08,28)
            a.ring('bronze' if z>20 else 'gun',0,0,-.21,r+.32,r-.15,.39,28)
        a.frame()
        for j in range(45):
            t=U(-2.62,.37)
            z=U(1.3,2.34) if j%3 else U(37.6,41.45)
            r=(20.77-.123*(z-1.1)) if z<10 else 15.31
            a.wire(R.choice(['crumb','bronze','gun']),arc(0,0,z,r,t,t+U(.02,.27),4),[.018,.067,U(.093,.172),.079,.018],4)
    else:
        a.ring('bronze',0,0,15,17.39,16.13,1.47,56)
        a.ring('brass',0,0,17,17.04,16.13,.62,56)
        for j in range(3):
            t=tau*j/3
            a.frame(17.18*cos(t),17.18*sin(t),15.78,yaw=math.degrees(t),pitch=81)
            screw(a,0,0,0,1.31,'blue')
        a.frame()

def worn_fabric(ob,spots):
    # Stains in actual millimetres. Ragged boundary comes from wicking and
    # fine grain in the shader. Several press marks have a dark tide line.
    mask=ob.data.attributes.new(PFX+'suint','FLOAT','POINT')
    values=[]
    for v in ob.data.vertices:
        x,y,z=v.co*1000
        wet=0
        for u,w,a,b,t,d,ring in spots:
            dx=x-u; dy=y-w
            r=math.hypot((dx*cos(t)-dy*sin(t))/a,(dx*sin(t)+dy*cos(t))/b)
            r*=1+.125*sin(dx*.941+dy*.25)+.089*cos(.611*dy+.822*dx)
            wet+=d*(math.exp(-r*r*2)+ring*math.exp(-((r-.81)/.18)**2))
        values.append(min(.991,wet))
    mask.data.foreach_set('value',values)

def oily_shader():
    for mat in ('chamois','tissue'):
        t=M[mat].node_tree
        p=t.nodes['Principled BSDF']
        node=t.nodes.new; link=t.links.new
        text=node('ShaderNodeAttribute')
        text.attribute_name=PFX+'suint'
        n=node('ShaderNodeTexNoise')
        link(node('ShaderNodeTexCoord').outputs['Object'],n.inputs[0])
        n.inputs['Scale'].default_value=712
        n.inputs['Detail'].default_value=4
        mult=node('ShaderNodeMath');mult.operation='MULTIPLY'
        link(n.outputs[0],mult.inputs[0]); link(text.outputs['Fac'],mult.inputs[1])
        strength=node('ShaderNodeMath'); strength.operation='MULTIPLY'; strength.use_clamp=True
        link(mult.outputs[0],strength.inputs[0]); strength.inputs[1].default_value=1.86
        for sock,col in [('Base Color',(.072,.041,.02,1)),('Roughness',(.36,.36,.36,1))]:
            m=node('ShaderNodeMixRGB')
            link(p.inputs[sock].links[0].from_socket,m.inputs[1])
            m.inputs[2].default_value=col
            link(strength.outputs[0],m.inputs[0])
            link(m.outputs[0],p.inputs[sock])
        if mat=='chamois':
            p.inputs['Sheen Weight'].default_value=.22
            p.inputs['Sheen Roughness'].default_value=.67

def build():
    global C
    M.clear()
    R.seed(SEED)
    C=bpy.data.collections.new('TOOLS')
    bpy.context.scene.collection.children.link(C)
    palette()
    finish("slate",(.417,.531,.584),0,.73,(.148,.213,.273),147,.46)
    finish('nickel',(.549,.556,.532),.865,.326,(.122,.097,.067),199,.21,15)
    finish('tarnish',(.215,.157,.09),.67,.49,(.037,.053,.027),410,.31,4)
    finish('copper',(.734,.245,.083),.81,.275,(.171,.052,.026),175,.14,7)
    finish('tape',(.497,.413,.234),.01,.62,(.11,.081,.046),304,.62,1.2)
    finish('skin oil',(.082,.051,.023),.28,.357,alpha=.51)
    finish('dry film',(.075,.041,.016),.11,.26,alpha=.476)
    finish('scrape',(.339,.295,.112),0,.66,alpha=.36)
    oily_shader()
    # Optics, tools in use, and storage
    for i in range(LOUPES): loupe(i)
    for i in range(TWEEZERS): tweezers(i)
    stand()
    for i,(x,y,z,w) in enumerate(LOOSE_DRIVERS[:DRIVERS-STAND_DRIVERS]):
        driver(x,y,z,w,i+3)
    for i in range(OILERS): oiler(i)
    holder()
    stone()
    ticket()
    for i in range(POTS): oilpot(i)
    for i in range(WRAPS): tracing(i)
    for i in range(BRUSHES): brush(i)
    putty()
    pegs()
    wood_chips()
    screw_drift()
    tarnish_marks()
    bridge_on_hide()
    split_spring()
    # The next three components share SKIN, the folded pad under the spare wheel.
    chamois()
    train_wheel()
    blades()
    dividers()
    wallet()
    knife()
    gauge()
    scatter()
    clipped()
    spill()
    spring_collets()
    winding_key()
    oilbottle()
    watch_chain()
    jewel_vials()
    spool()
    hands_packet()
    mainspring()
    escapement()

def screw(a,x,y,z,r=1,m='blue',ang=None):
    # slit cut across a pair of chamfered half-round lands
    if ang is None: ang=U(0,tau)
    a.cyl('gun',x,y,z,r,.36*r,.07*r,16)
    for k in (0,pi):
        points=[(x+r*cos(t),y+r*sin(t)) for t in [ang+k+.116+(pi-.232)*j/9 for j in range(10)]]
        a.plate(m,points,z+.33*r,.29*r,.076*r)

def holder():
    R.seed(SEED+600)
    a=Part('Porte mouvement à vis',-45,-27,0,14)
    # sliding brass jaws, stepped inwards to catch the recess of the plate
    for s in (-1,1):
        a.frame(s*20,0,0,90*(1-s))
        a.plate('brass',[(-4,-17),(7.5,-17),(10,-14),(10,14),(7,17),(-4,17),(-5,12),(-2,6),(-2,-6),(-5,-12)],0,10.8,.44)
        a.box('bronze',5,0,10.95,6,29,.41,.16)
        for k in (-1,1):
            a.frame(s*20,k*12,0,90*(1-s)+k*s*26)
            a.box('brass',-3,0,11.87,10,7,2.8,.31)
            a.box('honed',-4,.12,13.63,6.7,6.4,.9,.21)
            a.box('bronze',-6.73,.12,14.59,1.3,6.4,1.25,.16)
            screw(a,0,0,13.35,1.32)
    a.frame()
    for y in (-11,11):
        a.cyl('steel',-35,y,5.5,2.2,67,.21,24,True)
        a.cyl('silver',29.9,y,5.5,2.8,1.25,.2,24,True)
    a.rod('bronze',[(-36,1.4),(-35,2.08),(33,2.08),(34,2.6),(37,2.6)],0,5.3)
    for j in range(47):
        a.rod('silver',[(j*.75-18,2.02),(j*.75-17.7,2.41),(j*.75-17.45,2.06)],0,5.3,14)
    a.rod('brass',[(34,2.5),(36,3.2),(36.5,4.7),(37.2,5.23),(45.6,5.23),(46.1,4.9),(46.5,3.2)],0,5.3,36)
    for j in range(38):
        t=tau*j/38
        a.wire('bronze',[(37.35,5.22*cos(t),5.39+5.22*sin(t)),(45.6,5.22*cos(t),5.39+5.22*sin(t))],.158,5)
    holder_marks(a)
    hold_down(a)
    a.done()

def stone():
    R.seed(SEED+700)
    a=Part('Godet en agate',96,-34,0,20)
    a.box('ebonite',0,0,2,77,30,4,.72)
    a.box('brass',0,0,3.82,75,27,.8,.36)
    a.box('agate',0,0,5.32,72,24,2.6,.31)
    for i,r in enumerate((7.7,6.6,5.1)):
        x=24*(i-1); n=48
        # concave pools smoothly changing from round to square at the perimeter
        def square(h,z):
            return [(x+h*cos(t)/max(abs(cos(t)),abs(sin(t))),h*sin(t)/max(abs(cos(t)),abs(sin(t))),z) for t in [tau*j/n for j in range(n)]]
        rings=[square(12,6.4),square(12,9.45),square(11.7,9.8),
            *[arc(x,0,z,w,0,tau*(n-1)/n,n-1) for z,w in [(9.8,r+.64),(9.6,r),(8.31,.88*r),(6.66,.66*r),(6.57,.43*r)]]]
        a.loft('agate',rings)
        a.cyl('amber' if i==0 else 'oil',x,0,6.98,.725*r,.68,.15,n)
        a.ring('oil',x,0,7.52,.8*r,.645*r,.32)
        a.blob('cream',x-2,-1,7.65,.42,.28,.044,10)
    a.done()

def oilpot(i):
    R.seed(SEED+1000+i)
    x,y,r=[(153,-30,13.4),(192,-43,15.5),(217,-15,12.9)][i]
    a=Part('Réserve huile '+str(i),x,y,0,U(-16,18))
    a.turn(['amber','cream','ebonite'][i],[(0,r-2),(.5,r-.65),(1.6,r),(4.6,r),(5.1,r-.55),(5.8,r-.4),(6.2,r),(15+i,r),(16+i,r-.4),(19+i,r-3),(22+i,r-3)],n=48)
    a.cyl('bronze',0,0,20+i,r-2.3,1.65,.32,40)
    a.turn(['brass','silver','bronze'][i],[(21.6+i,r-1),(22.4+i,r-.4),(26+i,r-.4),(26.6+i,r-1),(27+i,r-2)],n=48)
    a.cyl(['red','ebonite','cream'][i],0,0,26.97+i,r-3.6,.6,.2,40)
    a.cyl('brass',0,0,27.35+i,4.27,1.1,.25,36)
    a.turn('gun',[(28+i,2.7),(29+i,2),(30+i,2.5),(31+i,3.4),(32+i,3.38),(33+i,2.38),(33.44+i,.9)])
    for j in range(25):
        t=U(-2.69,-.19)
        a.blob(R.choice(['amber','crumb','pitch']),cos(t)*(r-2.48),sin(t)*(r-2.48),U(19.3,21.82)+i,U(.19,.74),U(.16,.81),U(.25,1),6,.19,3)
    pot_trim(a,i,r)
    aged_lids(a,i,r)
    a.done()

def type_on(a,body,x,y,z,size,color='ink',yaw=0,center=True):
    name=PFX+body
    d=bpy.data.curves.new(name,'FONT')
    d.body=body
    d.size=MM*size
    d.resolution_u=3
    d.align_x='CENTER' if center else 'LEFT'
    d.align_y='CENTER'
    d.space_character=1.09
    d.materials.append(M[color])
    ob=bpy.data.objects.new(name,d)
    C.objects.link(ob)
    from mathutils import Euler
    rot=Euler(a.rot).to_matrix()
    ob.location=Vector(a.p)+rot @ (Vector((x,y,z))*MM)
    ob.rotation_euler=(rot @ Matrix.Rotation(rad(yaw),3,'Z')).to_euler()
    return ob

def spline(points,steps=4):
    p=[Vector(q) for q in [points[0]]+points+[points[-1]]]
    out=[]
    for i in range(1,len(p)-2):
        u,v,w,t=p[i-1:i+3]
        for j in range(steps):
            s=j/steps
            out.append(v+((w-u)+(2*u-5*v+4*w-t)*s+(3*v-3*w+t-u)*(s*s))*(s*.5))
    return out+[p[-1]]

def write(a,x,y,z,s,paths,rotation=0):
    # Pressure-modulated strokes, ruled off at the nib rather than a font.
    c,d=cos(rad(rotation)),sin(rad(rotation))
    for line in paths:
        q=spline(line,4)
        r=U(.173,.246)*s
        rr=[r*(.57+.48*sin(pi*i/len(q)))*U(.86,1.2) for i in range(len(q))]
        a.wire('ink',[(x+s*(c*(u+.235*v)-d*v),y+s*(c*v+d*u),z) for u,v in q],rr,5)

def ticket():
    R.seed(SEED+800)
    a=Part('Billet de réparation 317',106,-224,0,12)
    job_card(a)
    for j in range(3):
        a.box('rule',2,-17.5+10*j,.39,81,.167,.027,0)
    for y in (13.8,14.6,-23):
        a.box('oxide',1,y,.394,82,.25,.031,0)
    for x in (-40,42):
        a.box('oxide',x,-4.5,.396,.19,37.2,.03,0)
    for j in range(10): a.box('rule',-42.72,-26+j*5.6,.39,.19,3.6,.02,0)
    a.ring('oxide',-36,21,.36,5.65,2.61,.15)
    a.ring('label',-36,21,.51,2.91,2.61,.043)
    type_on(a,'FICHE   DE   RÉPARATION',-5.5,20.8,.41,3.72,'oxide')
    type_on(a,'HORLOGERIE',31,20.85,.41,2.66,'oxide')
    type_on(a,'NOM',-35,9.4,.414,2.47,'rule')
    type_on(a,'N°',19,9.42,.414,2.68,'rule')
    type_on(a,'REÇU LE',-33,-1.45,.41,2.13,'rule')
    type_on(a,'TRAVAUX',-32,-11.4,.41,2.15,'rule')
    type_on(a,'PRIX',20.5,-11.4,.41,2.18,'rule')
    write(a,-28.9,3.26,.446,1.08,[
      [(-2,-.1),(-.4,.44),(.4,6.97),(.78,8.03),(1.35,6),(2.48,1.13),(3.18,1.14),(6.25,7.29),(6.98,7.85),(6.83,5.81),(6.69,.02),(8.05,.58)],
      [(9.6,.4),(9.76,.11),(10,.43)],
      [(11.9,-1.23),(13.36,-.06),(14.04,7.96)],
      [(11.65,5.46),(13.21,7.86),(17.45,8.66),(19.12,7.12),(18.33,4.84),(15.83,3.6),(13.99,3.39)],
      [(17,1.38),(19.45,2.2),(21.07,3.78),(20.24,4.34),(18.57,3.02),(18.52,1.08),(20.2,.25),(22.15,1.53),(23.52,4.18),(23.87,3.18),(23.75,.14),(24.65,3.48),(25.59,4.35),(26.74,3.77),(27.65,4.46),(27.65,.26),(28.5,3.68),(30,4.3),(30.95,3.45),(31.74,3.32),(31.86,4.11),(31.69,.8),(32.41,.19),(34.57,3.9),(34.43,.3),(36.66,4.08),(37.62,3.85),(37.5,1.31),(38.31,.46),(40.5,1.7)],
      [(31.57,6.18),(31.94,6.61)]],1.8)
    write(a,23.45,3.88,.465,.945,[
        [(0,7.81),(4.29,8.6),(4.6,7.24),(2.37,4.87),(4.16,4.76),(5.04,3.33),(3.62,.45),(.94,-.1),(-.24,.54)],
        [(6.85,5.9),(9.68,8.45),(9.52,.15)],
        [(12.17,8.05),(16.99,8.03),(15,4.36),(13.43,-.67)],[(12.54,3.81),(16.59,4.28)]],-2.5)
    write(a,-21,-6.77,.437,.69,[[(0,6),(2,7.4),(1.9,.22)],[(4.6,7),(6.3,7.6),(8,6),(6,2),(4,0),(8,.4)],[(9,-1),(13,8)],[(15,7.5),(15.55,3.4),(16.55,.3),(18,2.5),(19.75,8)],[(21,7.5),(21,.2)],[(23,7.9),(23.2,.1)],[(25,7.44),(25,.1)],[(28,3),(30,2.75)],[(37,7.16),(34,4),(33.4,.85),(35,0),(37,1.79),(36,3.8),(33.5,2.56)],[(42,7.61),(39,2.22),(44,2.22)],[(42.8,5.56),(42.8,.04)]],1.6)
    write(a,-20,-16,.45,.87,[[(-1,1),(1,4),(1,0),(2,3),(3,3),(4,2),(5,.7),(7,1.99),(6,3),(5,.2),(6.72,-.25),(9,3),(10,.11),(12,3.7),(11.8,.22),(14,3.6),(14,.19),(16,1),(18,3),(17,3.43),(16,.38),(18,0),(20,2),(21,3.3),(21,.16),(23,3),(24,.4),(25,0),(28,2)]])
    a.done()
    pencil()

def pencil():
    R.seed(SEED+900)
    a=Part('Crayon taillé au couteau',64,-254,3.81,6)
    a.rod('ink',[(0,.11),(2,.78),(9,.86)],n=9)
    a.rod('peg',[(2,.77),(4,1.21),(9,2.63),(14,3.39),(18,3.39)],n=12,flat=True)
    rows=[]
    for j,d in enumerate([13.9,16,67,67.55]):
        r=3.96 if j!=3 else 3.57
        ring=[]
        for k in range(6):
            x=d+(U(-3.6,1.78) if not j else 0)
            for step in [-.052,.052]:
                ring.append((x,r*.973*cos(k*tau/6+step),r*.973*sin(k*tau/6+step)))
        rows.append(ring)
    a.loft('lacquer',rows,smooth=False)
    a.cyl('peg',67.54,0,0,3.36,.14,.061,12,True)
    a.cyl('ink',67.61,0,0,.89,.12,.03,12,True)
    for j in range(2):
        a.cyl('wine',61+j*2,0,0,4.01,.8,0,6,True)
    type_on(a,'N° 2      H B',44,.04,3.46,2.1,'wine')
    # little facets of exposed cedar where a knife cut through the paint
    for j in range(21):
        x=U(14.6,60); y=R.choice([-1,1])*U(1.58,1.89)
        a.plate(R.choice(['peg','crumb','oak']),[(x,y-.113),(x+U(.67,3.26),y+.09),(x+.36,y+.21)],3.414,.038,.003)
    # Dents at the blunt end, cedar showing under flaked edge lacquer
    rng=random.Random(SEED+902)
    for j in range(13):
        x=rng.uniform(49,66)
        y=rng.choice([-1,1])*rng.uniform(.97,1.85)
        l=rng.uniform(.76,2.67)
        a.wire(rng.choice(['crumb','peg','wine','oak']),[(x,y,3.412),(x+l*.47,y*.86,3.438),(x+l,y*.78,3.418)],[.028,rng.uniform(.074,.24),.013],4)
    for j in range(16):
        x=rng.uniform(15.2,57)
        t=rng.uniform(.17,.86)
        y=-3.851+t*1.71
        z=.22+3.02*t
        a.wire(rng.choice(['peg','ochre','crumb','oak']),[(x,y,z),(x+1.46,y-.06,z+.038),(x+rng.uniform(2.6,7),y-.07,z+.03)],[.028,rng.uniform(.049,.146),.016],3)
    a.cyl('ink',12.57,0,0,2.74,.21,.06,6,True)
    a.done()
    pencil_curls()

def job_card(a):
    # Thin pasteboard. Turned front corner, torn stub, and a punched eyelet.
    cols=[-47,-46.1,-45,-44]+list(range(-43,-28))+list(range(-27,42,7))+[42,43,44,45,46,47]
    rows=list(range(-29,11,3))+list(range(11,30))
    n=len(cols)
    def curl(x,y):
        return .013+.10*max(0,x-43)**1.8*(.8-.48*sin(.14*y))+.012*max(0,x-y-62)**2+.053*max(0,y-25)**2*min(1,max(0,(x+27)*.11))
    def point(x,y):
        if x==-47: x+=U(-.48,.54)
        return (x,y,curl(x,y))
    # Avoid coincident corners on the clipped ear
    pts=[]
    for y in rows:
        for x in cols:
            q=point(x,y)
            if x+y>70:
                q=(x-(x+y-70)*.479,y-(x+y-70)*.479,q[2]+.074*(x+y-70)**2)
            pts.append(q)
    fs=[]
    for j,y in enumerate(rows[:-1]):
        for k,x in enumerate(cols[:-1]):
            if -43<=x<-29 and 14<=y<28: continue
            f=j*n+k
            fs.append((f,f+1,f+n+1,f+n))
    # The opening is centered on the cloth reinforcing patch.
    boundary=[]
    for j,y in enumerate(rows):
        for k,x in enumerate(cols):
            if max(abs(x+36),abs(y-21))==7:
                boundary.append((math.atan2(y-21,x+36),j*n+k))
    boundary.sort()
    start=len(pts)
    for t,k in boundary:
        pts.append((-36+2.61*cos(t),21+2.61*sin(t),.013))
    for j,(t,k) in enumerate(boundary):
        h=(j+1)%len(boundary)
        fs.append((k,boundary[h][1],start+h,start+j))
    # Thicken the sheet to 0.35 mm, including each exposed torn edge.
    num=len(pts)
    ff=[tuple(reversed(f)) for f in fs]+[tuple(v+num for v in f) for f in fs]
    edge=set()
    for f in fs:
        for p,q in zip(f,f[1:]+f[:1]):
            if (q,p) in edge: edge.remove((q,p))
            else: edge.add((p,q))
    ff.extend((p,q,q+num,p+num) for p,q in edge)
    a.add('label',pts+[(x,y,z+.35) for x,y,z in pts],ff,True)
    for j in range(53):
        y=U(-28.9,28.8)
        a.wire(R.choice(['label','peg','cream']),[(-46.6,y,.25),(-47.1,y+.06,.24),(-47-U(.15,1.2),y+U(-.56,.46),U(.14,.51))],[.078,.063,.019],4)
    # faint old rubber stamp with broken double rule
    a.frame(31,-9.5,.386,yaw=-15)
    for r in (6.83,7.88):
        for j in range(14):
            if R.random()>.12:
                a.wire('stamp',arc(0,0,0,r,tau*j/14,tau*(j+1)/14-U(.003,.047),5),.104,4)
    for j in [-1,1]: a.box('stamp',0,2.04*j,0,12,.24,.024,0)
    a.frame()
    # graphite rubs and the small dark impressions of oily fingertips
    rng=random.Random(SEED+4123)
    for k in range(18):
        x=rng.uniform(-39,-29); y=rng.uniform(-24,-14)
        a.wire('stamp',[(x,y,.387),(x+1.79,y+.31,.389),(x+rng.uniform(3,6),y+.85,.382)],[.008,rng.uniform(.036,.113),.007],3)
    for k in range(10):
        trail=arc(44,-18,.383,2.44+k*.438,1.94+rng.random()*.74,3.24+rng.random()*.94,11)
        a.wire('dry film',[(x+.45*sin(.86*y)+rng.uniform(-.081,.1),y+.22*cos(x*.76),z) for x,y,z in trail],
             [rng.uniform(.014,.077) for j in trail],3)
    type_on(a,'ATELIER',31,-9.54,.44,2.64,'stamp',-15)
    type_on(a,'12',32.06,-5.54,.44,2.56,'stamp',-15)

def pencil_curls():
    for i in range(CURLS):
        a=Part('Copeau de cèdre',50-i*11,-239-i*16,0,[76,-47][i])
        v=[]
        N=66
        for j in range(N+1):
            f=j/N
            t=f*(4.34+i*3.28)
            s=4.95-.47*t-i*1.02
            width=(.13+.87*sin(f*pi)**.45)*5
            w=width*(.91+.116*cos(7*t)+U(-.04,.05))
            pts=[]
            for u in [0,.12,.38,.72,.91,1]:
                rad0=s+u*w*(.67 if not i else .7)
                pts.append((rad0*sin(t),rad0*cos(t),.071+t*.08+(w*u)*(.64 if not i else .81)+.12*sin(t*8)*u))
            v.append(pts)
        for k,m in enumerate(['crumb','peg','peg','peg','ochre']):
            a.add(m,[p for row in v for p in row[k:k+2]],[(j*2,j*2+1,j*2+3,j*2+2) for j in range(N)],True)
        for j in range(6,N-3,4):
            a.wire('crumb',[v[j][k] for k in (0,2,3,4)],[.017,.036,.023,.008],3)
        ob=a.done()
        solid=ob.modifiers.new('cedar','SOLIDIFY')
        solid.thickness=.00007
    a=Part('Mine et copeaux',0,0)
    for j in range(39):
        x,y=R.choice([(35,-243),(54,-254),(39,-251),(46,-248)])
        a.frame(x+U(-4,4),y+U(-4,4),.025,U(-175,173))
        h=U(.066,.27); w=U(.29,1.51)
        a.plate(R.choice(['ink','peg','peg','crumb','ochre']),[(0,0),(w,-h),(.7*w,h)],0,h,.013)
    a.done()

def tracing(i):
    R.seed(SEED+1100+i)
    # Wrapped spares, one partly opened. Curl along a bias fold through
    # upper left quadrant. Two other creased papers have a permanent twist.
    x,y,z,ang,w,h=[(29,-31,0,-8,43,51),(174,-105,0,-13,66,80),(379,-209,0,19,88,65)][i]
    a=Part('Papier de soie '+str(i+1),x,y,z,ang)
    nx,ny=27,25
    rows=[]; raised=[]
    for j in range(ny+1):
        row=[]
        for k in range(nx+1):
            u,v=k/nx-.5,j/ny-.5
            px=u*w+U(-.24,.24); py=v*h+U(-.22,.22)
            # Gentle old folds hold the centre close to the bench
            lift=(max(0,abs(u)-.31)**2*31+max(0,abs(v)-.39)**2*62)
            pz=.115+U(0,.064)+.07*sin(px*.77+py*.27)+lift*(.91+.36*sin(.25*px+.2*py))
            if i:
                edge=max(0,(abs(u)-.32)/.18)
                px+=edge*(sin(v*9)+1.56*v)
                pz+=edge**2*(2.4+4.45*(.5+u*v*2)*sin(4*v+1)**2)
                py+=1.75*u+1.51*edge*cos(v*9)
            # map the rising paper corner round an arc, conserving arc length
            def corner(amp):
                d=max(0,(v-u-.196)*33.1)
                if i or d==0: return (px,py,pz)
                r=26/amp
                offset=(d-r*sin(d/r))*.707
                return (px+offset,py-offset,pz+r*(1-cos(d/r)))
            if i==1:
                px2=px*cos(rad(ang))-py*sin(rad(ang))+x
                py2=px*sin(rad(ang))+py*cos(rad(ang))+y
                # press the two grooves down
                for xx,yy,ww in [(149,-77,-70),(210,-127,125)]:
                    dd=abs((px2-xx)*sin(rad(ww))-(py2-yy)*cos(rad(ww)))
                    pz=.075+(pz-.075)*min(1,max(0,(dd-6)/4))
            if i==2:
                dd=abs((px-3)*sin(rad(-11))-(py+3)*cos(rad(-11)))
                pz=.162+(pz-.162)*min(1,max(0,(dd-12)/8))
            if i==1:
                # shallow wrinkles at each end of the diagonal press mark
                q=max(0,min(1,(-.82*px-.57*py-26.5)/9))
                pz+=q*(.31+.48*sin(py*.71+px*.12)+.23*sin(.83*px))
                pz=max(.072,pz)
            row.append(corner(.115))
            raised.append(corner(2.04))
        rows.append(row)
    a.add('tissue',[p for row in rows for p in row],[(j*(nx+1)+k,j*(nx+1)+k+1,(j+1)*(nx+1)+k+1,(j+1)*(nx+1)+k) for j in range(ny) for k in range(nx)],True)
    ob=a.done()
    worn_fabric(ob,[[(1,0,13,13,.1,.21,.71),(6,1,4,3,.81,.09,.17)],[(-8,13,21,6,-.7,.69,.31),(12,-8,15,4,.27,.48,.41),(16,30,1.6,2.4,0,.57,.26),(12,26,6,7,0,.57,.46),(-2,-6,14,13,.48,.35,.92),(-28,-18,5.46,4.72,.64,.67,.63),(-17,-27,2.31,2.08,0,.74,.58),(8,1,3.1,3.9,.2,.77,.89)],[(-21,0,28,14,.5,.33,.25)]][i])
    mod=ob.modifiers.new('tissue','SOLIDIFY'); mod.thickness=.000087; mod.offset=1
    if i==1: lift_tissue(ob)
    if i==0:
        ob.shape_key_add(name='Rest')
        ob.data.shape_keys.name='TOOLS_Papier'
        key=ob.shape_key_add(name='Draught')
        for p,v in zip(key.data,raised): p.co=Vector(v)*MM
        for f,v in PAPER_GUST:
            key.value=v; key.keyframe_insert(data_path='value',frame=f)
        # The outer edge responds a few frames after the main fold.
        ripple=ob.shape_key_add(name='Edge',from_mix=False)
        for j,p in enumerate(ripple.data):
            u=(j%(nx+1))/nx-.5
            v=(j//(nx+1))/ny-.5
            f=max(0,v-u-.33)**2
            p.co.z+=MM*f*(2.15+2*sin(9*u+7*v))
        for fr,val in [(0,.02),(16,.28),(29,.03),(40,.51),(46,.14),(55,.84),
                       (61,.29),(68,.93),(82,.36),(91,.19),(101,0),(116,.42),(122,.19)]:
            ripple.value=val
            ripple.keyframe_insert(data_path='value',frame=fr)
        ob.data.shape_keys.animation_data.action.name='TOOLS_Courant'
    else:
        # Narrow turned-under flap
        a=Part('Ourlet de papier',x,y,0,ang)
        v=[]
        for j,(u,v0,pz) in enumerate(rows[0]):
            v.extend([(u,v0,pz),(u*.98,v0+1.7,max(.055,pz*.76)),(u*.89,v0+4.42,.055)])
        a.add('tissue',v,[(j+k,j+k+1,j+k+4,j+k+3) for j in range(0,nx*3,3) for k in (0,1)],True)
        hem=a.done()
        if i==1: lift_tissue(hem,True)

def brush(i):
    R.seed(SEED+1200+i)
    x,y,ang,l=[(-125,-69,6.2,121),(147,-290,21,126)][i]
    a=Part('Pinceau '+str(i),x,y,1.337+.07*i,ang,1.47)
    h=4.08
    a.rod(['walnut','ochre'][i],[(19,2.41),(32,3.09),(39,4.08),(52,4.08),(l-12,2.53),(l-3,2.22),(l-1,1.72),(l,.34)],z=h)
    a.rod(['silver','brass'][i],[(14,2.42),(15,2.78),(24,2.75),(25,2.96),(29,2.96),(30,3.28),(34,3.33),(35,3.05)],z=h)
    for x in (27,29.5,31.4,33): a.cyl('bronze',x,0,h,3.42,.36,.095,24,True)
    a.cyl('ebonite',36,0,h,3.89,.52,.083,26,True)
    a.cyl('brass',37.31,0,h,4.02,.66,.095,26,True)
    a.cyl('gilt',44,0,h,4.11,.36,.06,26,True)
    a.cyl('gun',45.11,0,h,4.116,.42,.072,26,True)
    for j in range(26):
        t=U(.69,2.78)
        x=U(47,82)
        r=4.09-max(0,x-52)*1.55/(l-64)
        dx=U(2,12)
        r1=4.09-max(0,x+dx-52)*1.55/(l-64)
        a.wire(R.choice(['oak','crumb','walnut']),[(x,cos(t)*r,h+sin(t)*r),(x+dx*.54,cos(t)*(r+.54*(r1-r)),h+sin(t)*(r+.54*(r1-r))),(x+dx,cos(t)*r1,h+sin(t)*r1)],[.009,.094,.013],4)
    for j in range(132):
        t=j*2.39996; d=(j/132)**.5*2.47
        dy=d*cos(t); dz=d*sin(t)
        tip=U(-2.6,2.3)+d*.65
        a.wire(R.choice(['peg','nap','crumb','walnut','peg','peg'] if not i else ['walnut','ebonite','crumb']),[(15.2,dy,h+dz),(9,dy*1.11,h+dz*1.06),(4,dy*1.3,h+dz*1.24),(tip,dy*1.55+U(-.63,.63),max(-1.14,h+dz*1.53+U(-1.52,.6)))],[.28,.254,.181,.05],4)
    if not i: old_brush(a)
    a.done()

def putty():
    R.seed(SEED+1300)
    # A mark from the gear just cleaned, embedded swarf, thumb dents,
    # and its crumpled waxed-paper sleeve folded underneath.
    a=Part('Pâte de nettoyage',-113,-26,.41,-34)
    rows=[]
    n,l=88,37
    for j in range(l+1):
        q=j/l
        row=[]
        for k in range(n):
            t=k*tau/n
            f=(1+.056*sin(t*5)+.071*cos(t*3+q))*(.968+.14*sin(6*q)-max(0,q-.53)**1.33*2.36)
            x,y=16.34*cos(t)*f,12.6*sin(t)*f
            d=math.hypot(x-1,y+3)
            angle=math.atan2(y+3,x-1)
            impression=1.2*math.exp(-((d-5.23)/.56)**2)*(.7+.28*cos(angle*19))
            impression+=1.41*math.exp(-((x+7)**2+(y-6)**2)/28)
            z=max(0,10*(1-(1-q)**2.21)+q*(1.23*cos(t*3+q)+.73*sin(2*t+q)+U(-.24,.24))-q*(3.42*math.exp(-d*d/18)+impression))
            row.append((x,y,z))
        rows.append(row)
    a.loft('wax',rows)
    for j in range(63):
        x,y,z=R.choice(R.choice(rows[14:33])[:-1])
        a.blob(R.choice(['gun','crumb','ink','bronze']),x,y,z,.349,.23,.168,5,.26,3)
    a.done()
    a=Part('Papier de pâte',-112,-25,0,9)
    pts=[]
    nx,ny=32,24
    for j in range(ny+1):
        for k in range(nx+1):
            u,v=k/nx,j/ny
            x=35*(u-.49)+U(-.34,.34);y=36*(v-.5)+U(-.32,.32)
            # pleated irregular edge behind the clay
            z=.13+U(.019,.16)+.031*sin(4*x)
            z+=max(0,.13-u)**2*123*(1+.4*sin(.81*y))
            z+=max(0,v-.83)**2*145*(1+.38*cos(.64*x)+.18*sin(x*1.27))
            z+=max(0,u-.85)**2*98*(1+.41*sin(.75*y))
            x-=max(0,u-.84)**2*56*cos(y*.27)
            pts.append((x,y,z))
    for j in range(ny):
        m='lapis' if j in (1,3,21) else 'tissue'
        a.add(m,pts[j*(nx+1):(j+2)*(nx+1)],[(k,k+1,nx+2+k,nx+1+k) for k in range(nx)],True)
    ob=a.done()
    mod=ob.modifiers.new('Waxed paper','SOLIDIFY');mod.thickness=.000088

def holder_marks(a):
    for s in (-1,1):
        a.frame(yaw=90*(1-s))
        for k in (-1,1):
            a.cyl('bronze',29.84,k*11,5.5,3.04,1.16,.32,24,True)
            a.cyl('silver',30.87,k*11,5.5,2.38,.68,.25,24,True)
            a.cyl('gun',29.8,k*6.35,5.44,1.61,.41,.12,20,True)
        for j in range(9):
            a.box('gun',24.8,(j-4)*1.18,11.17,3.52 if j%4==0 else 2.1,.167,.046,0)
        for j in range(19):
            x=U(19,28)
            y=U(-14,12)
            a.wire(R.choice(['gilt','bronze']),[(x,y,10.83),(x+U(-.35,.35),y+U(1,3),10.83)],[.066,.016],3)
        # V-shaped registration hidden under the watch while it is clamped
        a.box('gun',20.34,0,10.83,1.4,4.47,.16,.078)
        a.box('gilt',20.34,0,10.92,.233,4,.06,.024)
    a.frame()
    a.cyl('bronze',29.91,0,5.3,3.12,2.55,.27,24,True)
    a.cyl('gilt',32.27,0,5.3,2.83,.85,.16,24,True)
    a.box('bronze',-20,-17.02,5.36,11.5,.35,4.82,.1)
    vertical_print(a,'N° 4',-20,-17.23,5.34,3.26,'gilt')
    for k in (-1,1):
        a.box('bronze',20*k,-17.02,8.67,11,.21,.54,.077)

def pegs():
    R.seed(SEED+1400)
    # Broken boxwood for burnishing pivots. Two of the longer ones
    # straddle other sticks and rest on their unsharpened heels.
    pts=[(34,-166,-36,35,1.53,0,0),(51,-190,17,43,1.76,3.6,5.42),
         (141,-166,-66,47,1.18,0,0),(157,-158,-42,44,1.36,0,0),
         (180,-209,75,54,1.64,0,-7.61),(319,-267,19,39,1.48,0,0)]
    for j,(x,y,w,l,r,z,pitch) in enumerate(pts):
        a=Part('Cheville bois '+str(j+1),x,y,z,w,pitch)
        m=['peg','oak','peg','peg','cream','peg'][j]
        color='tarnish' if j in [0,4] else m
        # rough splintered end grain and the knife planes
        n=9
        rings=[]
        ll=U(4.3,9.2)
        for d,v in [(0,.18),(1.72,.54),(ll,r),(l-3,r),(l-.57,r),(l,r*.92)]:
            row=[]
            for k in range(n):
                t=tau*k/n-.17
                h=U(.78,1.12) if d<ll else 1
                u=U(-.4,.4) if d==l else U(-1.2,1.2) if d==ll else 0
                row.append((d+u,cos(t)*v*h,r+sin(t)*v*h))
            rings.append(row)
        if j in (0,3,4):
            split=[Vector(u).lerp(Vector(v),.52+.22*sin(3.1*k+j)) for k,(u,v) in enumerate(zip(rings[1],rings[2]))]
            a.loft('tarnish' if j!=3 else 'gun',rings[:2]+[split],smooth=False)
            a.loft(m,[split]+rings[2:],smooth=False)
        else:
            a.loft(color,rings[:2],smooth=False)
            a.loft(m,rings[1:],smooth=False)
        for k in range(10):
            i=R.randrange(5)
            path=[]
            for row in [1,2,3,5]:
                pt=Vector(rings[row][i]).lerp(Vector(rings[row][i+1]),U(.16,.81))
                path.append(pt)
            path[-1]=path[-2].lerp(path[-1],U(.06,1))
            a.wire(R.choice(['crumb','nap','peg','oak']),path,[.019,U(.047,.121),U(.022,.073),.01],3)
            if color!=m and k%2:
                p,q=map(Vector,path[:2])
                a.wire(R.choice(['ink','tarnish','gun']),[p,q,p.lerp(q,1.2)],[.138,.096,.012],3)
        if j in [1,4]:
            for k in (0,1):
                a.cyl('oxide' if j==1 else 'blue',l-7+1.33*k,0,r,r+.021,.71,0,12,True)
        if j==4:
            a.rod('gun',[(0,.33),(1,.53),(3,.74)],z=r,n=9)
        ob=a.done()
        if pitch:
            rot=ob.rotation_euler.to_matrix()[2]
            ob.location.z=base.TOP-min(rot.dot(v.co) for v in ob.data.vertices)+.000003

def wood_chips():
    # Short curled slivers sliced off in sharpening the pegwood. The
    # shavings are paler at the broken edge; a few still carry graphite.
    R.seed(SEED+3400)
    a=Part('Tailles de buis',0,0)
    for j in range(25):
        x,y,dx,dy=R.choice([(164,-182,6,6),(182,-166,4,5),(114,-181,5,3),(51,-168,6,4),(75,-187,7,4)])
        r=U(.53,1.37)
        a.frame(x+U(-dx,dx),y+U(-dy,dy),r+.101,U(0,355))
        phi=U(1.2,4.14)
        w=U(.39,1.73)
        v=[]
        for k in range(8):
            t=k/7
            theta=-.63+t*phi
            for s in (-1,1):
                v.append((r*sin(theta),s*w*.5*(.46+.6*sin(pi*t))+sin(theta)*w*.73+U(-.13,.13),-r*cos(theta)+.086*s*t))
        a.add(R.choice(['peg','nap','oak','peg']),v,[(k,k+2,k+3,k+1) for k in range(0,14,2)],True)
        a.wire(R.choice(['crumb','oak','peg']),v[::2],.057,3)
    a.done()

def screw_drift():
    R.seed(SEED+3300)
    # A small brass parts saucer and two loose clusters on the mat.
    a=Part('Coupelle à vis',293,-154,0,-17)
    a.turn('nickel',[(0,7.17),(.33,7.73),(.79,8.56),(2.7,10.38),(3.09,10.48),
                   (3.28,10.31),(3.22,9.95),(2.9,9.8),(.88,7.69),(.52,6.77)],n=38)
    a.ring('gilt',0,0,3.07,10.38,9.89,.23,32)
    a.cyl('tarnish',0,0,.49,6.84,.15,.06,25)
    a.done()
    for g,(x,y,w,h,z) in enumerate([(293,-154,6.1,6.19,.642),(77,-75,9.4,6.32,.02),(-49,-243,10,4.7,.016)]):
        a=Part('Lot de vis '+str(g+1),x,y,z,-8+6*g)
        used=[]
        for j in range([17,12,16][g]):
            for k in range(99):
                theta=U(-pi,pi); rad0=R.random()**.57
                u=w*rad0*cos(theta); v=h*rad0*sin(theta)
                if all(math.hypot(u-uu,v-vv)>1.56 for uu,vv in used): break
            used.append((u,v))
            m=R.choice(['blue','steel','honed','brass','bronze','silver'])
            r=U(.32,.498)
            if j%3:
                a.frame(u,v,r*1.128,U(0,360),math.degrees(math.atan(.35*r)))
                a.rod(m,[(0,r*.8),(.13,r),(.37,r),(.42,r*.51),(1.47,r*.48)],n=8)
                a.cyl('gun',.67,0,0,r*.56,.19,0,7,True)
            else:
                a.frame(u,v,0,U(-180,180))
                a.cyl(m,0,0,0,r,.57,.087,10)
                a.box('pitch',0,0,.57,r*1.9,.166,.07,0)
        a.done()
    a=Part('Clavettes et pivots',0,0)
    for x,y in [(305,-152),(311,-156),(310,-161),(269,-58),(282,-66),(274,-55),
                (225,-57),(233,-66),(253,-73),(-63,-235),(-70,-246),(-34,-273)]:
        a.frame(x,y,.411,U(-170,155))
        a.rod(R.choice(['blue','steel','brass','nickel']),[(0,.21),(.26,.41),(1,.41),(1.24,.32),(U(2.3,4.43),.23)],n=7)
    a.done()

SKIN=(-60,-339,0,-11)
def chamois():
    R.seed(SEED+1500)
    # Double layer, with a rounded return. The sharp bits rest on the
    # compressed central area. The two cut edges lift separately.
    a=Part('Peau de chamois',*SKIN)
    w,h=125,98
    cols,rows=79,45
    rim=[]
    for layer in range(2):
        points=[]
        for j in range(rows+1):
            v=j/rows
            for k in range(cols+1):
                u=k/cols
                ex=abs(2*u-1)**4; ey=abs(2*v-1)**4
                px=(u-.5)*w+(1-u)*((5.25*layer+1)+(2.6*sin(8*v)+1.2*sin(27*v))*(1-u)**2+.46*(-1)**j*(1-u)**16)
                py=(v-.5)*h+(1-u)*(4*layer+1.8*sin(6*u+layer)+3.7*cos(9*u+1.3*layer)+1.17*sin(32*u)+.54*(-1)**k*abs(2*v-1)**15)
                if layer: py+=u*(1-u)*15*cos(3*u+1)
                crease=(.5+.5*sin(19*v+7*u))**3
                back=.68+.52*cos(14*u+7*v)+.39*sin(22*v+31*u)
                pz=.52+(.34+.65*crease)*ey+.15*ex
                if layer:
                    # folds die out where the steel has flattened the nap
                    kx=max(0,(abs(px)-39)/21); ky=max(0,(abs(py)-31)/21)
                    f=math.exp(-((py-43+7*sin(5*u))/4.8)**2)
                    g=math.exp(-((px-53+4*sin(5*v))/6.3)**2)
                    pz=3.73+ky**1.5*back*4+kx**1.7*(8*crease+1.38*sin(v*14))+.051*U(-1,1)
                    pz+=max(0,.26-u)*max(0,v-.51)*61
                    pz+=5.3*f*(.52+.48*sin(9*u))+g*(.41+3.66*ey)
                    pz+=max(0,v-.87)**2*113*sin(u*11)
                    pz+=max(0,.13-v)**2*79*(1+sin(u*16+3*v))
                    pressure=max(0,min(1,(math.hypot(px+25,py-16)-14)/6))
                    pz=3.73+(max(2.55,pz)-3.73)*pressure
                # bowed lengthwise crease
                dz=2.21+.55*sin(3*pi*v)+1.81*v**6
                pz=pz*(1-u**15)+(.6+dz*2 if layer else .6)*u**15
                px+=u**7*(3.55*sin(v*8)-3.1*v)
                points.append((px,py,pz))
        fs=[(j*(cols+1)+k,j*(cols+1)+k+1,(j+1)*(cols+1)+k+1,(j+1)*(cols+1)+k) for j in range(rows) for k in range(cols)]
        a.add('chamois',points,fs if layer else [f[::-1] for f in fs],True)
        rim.append(points)
    fold=[]
    for j in range(rows+1):
        x,y,z=rim[0][j*(cols+1)+cols]
        dz=(rim[1][j*(cols+1)+cols][2]-z)/2
        fold.extend([(x+dz*sin(pi*k/12),y,z+dz*(1-cos(pi*k/12))) for k in range(13)])
    a.add('chamois',fold,[(j*13+k,j*13+k+1,j*13+k+14,j*13+k+13) for j in range(rows) for k in range(12)],True)
    ob=a.done()
    worn_fabric(ob,[(-13,11,21,13,.61,.48,.26),(-15,8,14,3,.27,.68,0),(-20,17,19,17,.31,.76,.69),(17,10,19,17,.75,.43,.99),(-29,-15,11,8,.51,.63,.93),(-39,28,5,7,.4,.76,.64),(27,23,9,8,.16,.61,.62),(-41,-3,4,4,.1,.66,.32),(-4,-26,17,4,-.4,.7,.19),(2,-28,18,3,-.33,.86,.2),(16,-17,8,12,.53,.63,.71),(-41,-22,8,3,.16,.73,.25)])
    mod=ob.modifiers.new('hide','SOLIDIFY'); mod.thickness=.00095;mod.offset=0
    b=Part('Bords effilochés',*SKIN)
    for edge in [rim[1][:cols],rim[1][::cols+1],rim[1][-cols:]]:
        for j in range(133):
            x,y,z=R.choice(edge)
            b.wire(R.choice(['nap','nap','chamois','crumb']),[(x,y,z+.22),(x+U(-.56,.56),y+U(-1,1),z+U(-.3,1)),(x+U(-2.6,2.6),y+U(-3.51,3.08),z+U(-1.68,2.08))],[.18,.122,.046],4)
    # loose surface nap along the rim
    for k in range(620):
        p=R.choice(rim[1])
        x,y,z=p
        if abs(x)<38 and abs(y)<32: continue
        b.wire(R.choice(['nap','nap','chamois','crumb']),[(x,y,z+.29),(x+.42,y+U(-.59,.47),z+U(.55,.94))],[.089,.021],4)
    b.done()

def blades():
    R.seed(SEED+1600)
    a=Part('Lames de rechange',*SKIN)
    for j in range(BLADES):
        x,y,w=[(-3,25,-14),(-6,19,-35),(-7,14,-46),(-39,-13,-22),(-32,-6,14),(-9,-2,-33),(16,2,122),(20,-8,40),(19,-19,16)][j]
        r=U(.68,1); l=U(15.5,20.4)
        a.frame(x,y,4.27+r,w)
        a.rod(R.choice(['blue','steel','honed']),[(0,r-.16),(.15,r),(l-6,r),(l-4,.72*r),(l-2,.68*r)],n=12)
        a.cyl('gun',3,0,0,r+.018,.39,.032,12,True)
        a.box('silver',l-1,0,0,3,r*1.54,.43,.091)
    a.done()

def train_wheel():
    # Loose third wheel with a chipped tooth and pinion, protected by the skin.
    R.seed(SEED+2700)
    a=Part('Roue de moyenne déposée',*SKIN)
    x,y=-25,16
    a.frame(x,y,4.28)
    a.ring('brass',0,0,0,12.59,11.37,1.17,72)
    a.ring('gilt',0,0,1.1,12.46,12.09,.13,72)
    for j in range(66):
        if j==32: continue
        a.frame(x,y,4.28,j*360/66)
        a.plate('brass',[(12.39,-.41),(13.26,-.32),(13.58,-.18),(13.58,.18),(13.26,.32),(12.39,.41)],0,1.17,.066)
    for j in range(5):
        a.frame(x,y,4.28,j*72+13)
        a.plate('brass',[(1.43,-1.07),(3,-.63),(10.72,-.54),(11.7,-1.38),(11.71,1.38),(10.7,.54),(3,.64),(1.43,1.07)],0,1.17,.126)
    a.frame(x,y,4.28)
    a.cyl('brass',0,0,0,2.55,1.26,.24,32)
    a.cyl('silver',0,0,1.15,1.48,.81,.16,28)
    a.cyl('blue',0,0,1.85,1.31,2.94,.21,24)
    for j in range(11):
        a.frame(x,y,4.28,j*360/11)
        a.box('steel',1.47,0,3.13,.81,.51,2.31,.103)
    a.frame(x,y,4.28)
    a.cyl('honed',0,0,4.62,.56,1.8,.08,16)
    a.frame()
    for j in range(17):
        px,py=R.choice([(-10,30),(-36,-3),(7,-4)])
        a.blob('crumb',px+U(-4,3),py+U(-3,3),4.23,U(.16,.45),U(.21,.58),.18,7,.16,3)
    a.done()

def dividers():
    R.seed(SEED+1700)
    for i,(x,y,z,w,l) in enumerate([(61,-383,0,92,96),(220,-226,0,98,72)][:DIVIDER_ARMS//2]):
        a=Part('Compas '+str(i),x,y,z,w)
        angle=10+i*4
        for s in [-1,1]:
            a.frame(yaw=s*angle)
            pts=[(-6,-2),(-4,-5),(9,-4),(13,-2.6),(l*.61,-1.82),(l-14,-1.13),(l-12,.75),(l*.61,1.56),(10,3.55),(-3,5),(-6,2)]
            h=1.48 if s<0 else 4.59
            a.plate('brass' if not i else 'bronze',pts,h-1.47,2.94,.34)
            a.plate('bronze' if not i else 'brass',[(11,-1.32),(l-22,-.54),(l-19,.03),(l-22,.45),(11,1.33),(10,0)],h+1.46,.16,.04)
            a.wire('gilt',[(12,-1.33,h+1.61),(l-22,-.51,h+1.61)],.075,4)
            a.rod('honed',[(l-16,1.12),(l-8,1.04),(l,.08)],z=h,n=14)
            a.cyl('steel',l-16,0,h,1.48,4,.25,16,True)
            for j in range(3): a.cyl('bronze',l-11.8+j*.69,0,h,1.13,.27,.05,16,True)
            a.cyl('brass',l-17,0,h+1.23,1.26,.51,.163,20)
            screw(a,l-17,0,h+1.67,.78)
            for j in range(9):
                a.box('ink',15+1.42*j,.12,h+1.641,.135,1.13 if j%4 else 2,.054,0)
            dx=31.21
            a.cyl('brass',dx,0,.1,3.1,6.76,.39,26)
            screw(a,dx,0,6.83,1.71,'gun' if i else 'blue')
        a.frame(dx*cos(rad(angle)),-17.9,3.57,90)
        a.rod('steel',[(0,1),(.68,1.28),(33,1.25),(33.42,1.12)],n=16)
        for j in range(39):
            d=1+j*.8
            a.rod('silver',[(d,1.26),(d+.31,1.49),(d+.66,1.26)],n=10)
        a.cyl('brass',1.51,0,0,3.39,4,.29,24,True)
        knurl(a,2.1,5.1,3.41,13,3,'brass')
        a.cyl('bronze',30,0,0,2.42,2,.27,24,True)
        a.frame()
        a.cyl('bronze',0,0,0,5.46,6.56)
        a.cyl('gilt',0,0,6.5,5.08,.68)
        a.ring('gun',0,0,7.17,4.31,3.94,.12,32)
        screw(a,0,0,7,3.41)
        a.wire('steel',arc(0,0,3.18,8.2,.97,5.31,34),.74,8)
        for s in (-1,1):
            a.wire('steel',[(4.63,s*6.75,3.18),(5.31,5.31*s,3.18),(6.41,s*3.54,3.18)],.74,8)
            a.cyl('bronze',6.41,s*3.54,.66,1.28,5.09,.31,14)
            a.cyl('silver',6.41,s*3.54,5.67,.87,.42,.17,16)
        a.done()

def wallet():
    R.seed(SEED+1800)
    a=Part('Trousse à équarrissoirs',358,-328,0,12)
    a.box('hide',0,0,1.3,118,92,2.6,1.2)
    a.box('walnut',0,0,2.45,116,90,.56,.21)
    for i in range(BROACHES):
        y=(i-3)*10.7
        a.frame((i-3)*.66,y,4.64,U(-1.51,1.44))
        a.rod('steel' if i%3 else 'blue',[(-52,.12),(-43,.46),(-11,1.18),(34,1.71),(45,1.7),(46,1.36)],n=6,flat=True)
        a.cyl('brass',34,0,0,2.02,4,.19,16,True)
        a.cyl('ebonite' if i!=2 else 'horn',37,0,0,2.13,U(9,17),.46,18,True)
        a.cyl('silver',40,0,0,2.21,.71,.18,18,True)
    a.frame()
    # pressed leather over each broach, stitched in the hollows
    lx=14
    count=BROACHES*10
    v=[]
    for k in range(count+1):
        y=(k-35)*1.07
        h=3.25+3.83*sin(pi*k/10)**2
        for j in range(11):
            x=lx-19+3.8*j
            v.append((x+.21*cos(.39*y)+.28*sin(.23*x),y,h+.13*sin(y*.31+x*.57)))
    a.add('hide',v,[(k*11+j,k*11+j+1,k*11+j+12,k*11+j+11) for k in range(count) for j in range(10)],True)
    for j in range(BROACHES+1):
        y=(j-3.5)*10.7
        for k in range(12):
            x=-4+k*3.1
            a.wire('nap' if (j+k)%6 else 'crumb',[(x,y,3.27),(x+1.29,y,3.72),(x+2.25,y,3.33)],.21,4)
    for j in range(48):
        for s in [-1,1]: a.box('nap',-54+j*2.28,s*42,2.78,1.65,.42,.24,.083)
    for s in (-1,1):
        for t in (-1,1):
            a.cyl('bronze',s*54,t*42,2.4,2.42,.98,.33,20)
            a.cyl('gilt',s*54,t*42,3.27,1.2,.46,.2,16)
    a.done()

def knife():
    R.seed(SEED+1900)
    a=Part('Couteau ouvre boîte',311,-217,0,8)
    a.plate('honed',[(0,-3),(4,-6),(32,-6),(38,-3),(37,3),(24,6),(10,7),(1,4)],3,2,.48)
    a.plate('steel',[(4,-2),(5,-4),(29,-5),(33,3),(8,4)],4.97,.15,.034)
    for i in (-1,1):
        a.plate('horn',[(33,-5),(36,-8),(65,-7),(86,-9),(97,-8),(103,-4),(104,2),(101,6),(92,9),(81,8),(62,6),(35,8),(32,6)],.315 if i<0 else 4.56,3.71,1.31)
    a.box('steel',68,0,4.1,69,12,1.41,.51)
    a.box('brass',34,0,4.5,6.41,16.7,8.2,1.81)
    a.box('bronze',35.6,0,4.5,.73,16.89,8.31,.25)
    for x in (41,91):
        a.cyl('brass',x,0,8,2.36,.75,.3)
        screw(a,x,0,8.69,1.59,'silver')
    a.plate('silver',[(58,-3),(71,-3),(75,0),(71,3),(58,3),(55,0)],8.23,.36,.1)
    type_on(a,'ACIER',65.4,0,8.64,3.52,'gun')
    for j in range(35):
        y=U(-3,3)
        a.wire(R.choice(['steel','silver','gun']),[(U(6,13),y,5.14),(U(14,21),y+U(-.36,.34),5.14),(U(22,30),y,5.14)],[.012,U(.021,.084),.01],4)
    a.done()

def gauge():
    R.seed(SEED+2000)
    a=Part('Pied à coulisse',95,-357,0,14)
    a.box('silver',81,0,2.3,162,14,3,.38)
    for i in range(151):
        d=6 if not i%10 else (4 if not i%5 else 2.1)
        a.box('gun',5+i,6.7-d/2,3.83,.17,d,.07,0)
        if i%10==0: type_on(a,str(i//10),5+i,-3.1,3.9,3.68)
    for s,x in [(-1,3),(1,48)]:
        pts=[(x,7),(x+6*s,7),(x+6*s,-16),(x+4*s,-24),(x+s,-37),(x,-37)]
        a.plate('steel',pts,.8,4.21,.42)
        a.plate('honed',[(x,6),(x-6*s,6),(x-3*s,15),(x,21)],.81,4.12,.36)
        a.box('honed',x+s*.47,-20,2.91,.97,32,4.33,.23)
    a.box('steel',62,0,3.22,32,19,6.44,.47)
    a.box('silver',62,2,6.47,29,8,.42,.18)
    for k in range(25): a.box('gun',49+k*1.06,4,6.69,.155,2 if k%5 else 3.5,.07,0)
    type_on(a,'1/20 mm',61.8,.54,6.76,2.48,'gun')
    screw(a,74,-5,6.45,1.84); screw(a,50,-5,6.45,1.84)
    a.frame(62,9,3.51,90)
    a.cyl('gun',0,0,0,1.41,3.6,.31,16,True)
    a.cyl('bronze',2.4,0,0,3.17,4.2,.31,20,True)
    knurl(a,3,6.1,3.24,14,3,'brass')
    a.frame()
    a.box('gun',62,-11,3.11,16.1,4.7,5.61,.69)
    a.cyl('silver',62,-15,1.04,5.46,4.27,.54,24)
    for j in range(35):
        t=tau*j/35
        a.cyl('gun',62+5.42*cos(t),-15+5.42*sin(t),1.48,.177,3.54,.052,6)
    screw(a,62,-15,5.15,2.28,'blue')
    a.done()

# Small handwork clustered at the working ends. Positions follow the
# inferred repair order: disassembly, spring, oiling, writing the job card.
def scatter():
    R.seed(SEED+2100)
    screws=[
      (-65,-221),(-79,-215),(-75,-224),(-71,-232),(-58,-233),
      (30,-49),(40,-48),(17,-44),(24,-43),
      (45,-107),(54,-102),(55,-93),
      (-87,-43),(-94,-48),(-105,-47),
      (252,-42),(274,-46),(266,-49),
      (17,-249),(13,-237),(21,-244),
      (151,-112),(153,-108),(156,-126),
      (-95,-270),(-111,-265),(-105,-269)]
    for j,(x,y) in enumerate(screws[:SPARES]):
        m=R.choice(['brass','silver','blue','steel','bronze','honed'])
        z=.31 if 5<=j<9 else (.27 if 21<=j<24 else .008)
        a=Part('Petite fourniture %02d'%j,x,y,z,U(-179,180))
        r=U(.92,1.84)
        if j%4==0:
            a.ring(m,0,0,0,r*1.44,r*U(.52,1),U(.33,.8),22)
        elif j%4==1:
            a.rod(m,[(0,.08),(.86,.3),(U(3,6),.32),(6.8,.54),(7.4,.45)],z=.54,n=11)
            a.cyl('bronze',5,0,.51,.51,1,.13,13,True)
        elif j%4==2:
            a.cyl('steel',0,0,0,.51*r,.71*r,.13,14)
            screw(a,0,0,r*.62,r,m)
        else:
            # fallen across its milled head, threaded shank pitched to touch
            a.frame(z=r*.58,pitch=-13)
            a.cyl('gun',0,0,0,.51*r,2.42*r,.21,12,True)
            for thread in range(5):
                a.cyl('silver',thread*.33*r,0,0,.58*r,.16*r,.07,10,True)
            a.frame(2.26*r,0,r*1.07,pitch=80)
            screw(a,0,0,0,r,m)
        a.done()

def clipped():
    R.seed(SEED+2200)
    a=Part('Limaille de laiton',0,0)
    for j in range(SWARF):
        x,y=R.choice([(-95,-246),(-42,-217),(-84,-37),(58,-82),(261,-60),(137,-156)])
        w=U(.42,1.36); th=U(.07,.18)
        a.frame(x+U(-6,6),y+U(-5,5),w+th,U(-180,180))
        n=R.randint(9,19)
        a.wire(R.choice(['brass','gilt','bronze']),[(k*.22,w*cos(k*.57),w*sin(k*.57)) for k in range(n)],th,4)
    a.done()
    a=Part('Fibres coupées',0,0)
    for j in range(LINT):
        x,y=R.choice([(-101,-73),(-83,-276),(76,-143),(127,-66),(118,-185),(279,-79),(-27,-246)])
        a.frame(x+U(-7,7),y+U(-3,3),.09,U(-180,180))
        for k in range(R.randint(3,7)):
            a.wire(R.choice(['peg','crumb','chamois','cream']),[(0,0,0),(1,U(-.3,.3),.02),(2.1,U(-.6,.6),.14),(U(2.5,5.4),U(-1.18,1.18),U(.06,.46))],[.087,.071,.045,.017],4)
    a.done()

def spill():
    R.seed(SEED+2300)
    for i,(x,y,r) in enumerate([(136,-48,6.5),(87,-63,5.52),(63,-138,4.08),(203,-13,2.7)][:SPILLS]):
        a=Part('Trace grasse '+str(i),x,y,0,U(0,170))
        # uneven thin-film margins left after wiping
        q=[(cos(t)*r*(1+.26*cos(3*t)+.08*sin(8*t)),sin(t)*r*.61*(1+.26*cos(3*t)+.08*sin(8*t))) for t in [tau*j/31 for j in range(31)]]
        a.plate('oil',q,.007,.055,.021)
        for j in range(9):
            rad2=U(.167,.735)
            a.blob('oil',r*U(.62,1.72),r*U(-.55,.86),rad2*.258,rad2,rad2*.8,rad2*.25,10,.1,4)
        a.done()

def thumbprints(a,i):
    # Residual skin oil on the positive glass lens. Follow its curved face.
    def sag(r):
        q=[(0,42.06),(.4,42.06),(2,42.04),(5,41.83),(8,41.31),(11,40.49),(12.7,39.6)]
        for (x,h),(xx,hh) in zip(q,q[1:]):
            if x<=r<=xx: return h+(hh-h)*(r-x)/(xx-x)+.029
        return 39.6
    for j in range(1 if i else PRINTS-1):
        for k in range(20):
            r=1.8+.366*k
            t0=U(-1.63,-.4); t1=U(.63,1.65)
            v=[]
            for l in range(17):
                t=t0+(t1-t0)*l/16
                for e in [0,.188*U(.83,1.18)]:
                    x=-9.41+(r+e)*cos(t)+.21*sin(5*t)
                    y=1.01+(r+e)*sin(t)*.74+.33*cos(4*t)
                    if j: x,y=-y+2,-x
                    v.append((x,y,sag(math.hypot(x,y))))
            a.add('smudge',v,[(l*2,l*2+1,l*2+3,l*2+2) for l in range(16) if R.random()>.16],True)

def spring_collets():
    R.seed(SEED+2400)
    a=Part('Spiral en attente',31,-32,.38,-21)
    a.ring('brass',0,0,0,1.96,1.04,.86,24)
    a.wire('blue',[(cos(j*.146)*(2+j*.018),sin(j*.146)*(2+j*.018),.217) for j in range(386)],.116,4)
    a.box('bronze',7.64,-2.37,.47,2.34,1.99,.93,.12)
    screw(a,7.43,-2.39,.91,.726)
    a.done()

def winding_key():
    """Old No. 6 with a square socket and a red/undyed cotton service cord."""
    R.seed(SEED+2500)
    a=Part('Clé de remontoir',-3,-226,0,-174)
    a.ring('brass',0,0,.005,8.25,5.91,2.78,44)
    a.ring('bronze',0,0,2.69,7.79,7.32,.15,44)
    a.ring('gilt',0,0,2.74,6.51,6.18,.12,44)
    a.plate('brass',[(6,-3.85),(9,-4.47),(13,-3.34),(15,-2.08),(19,-1.59),(19,1.59),(15,2.08),(13,3.34),(9,4.47),(6,3.85)],.01,3.46,.38)
    a.rod('bronze',[(14,1.34),(16,1.66),(18.31,1.67),(19,1.43),(24,1.39),(25,1.58),(33.2,1.63),(33.6,1.55)],z=1.735,n=28)
    a.rod('brass',[(14.8,1.78),(15.5,2.02),(16.5,2.05),(16.8,1.85),(18,1.91),(18.47,2.09),(20.5,2.14),(21,1.71)],z=2.16,n=24)
    for d in (24.8,25.81,32.6):
        a.cyl('silver',d,0,1.74,1.73,.55,.103,24,True)
    a.cyl('pitch',33.58,0,1.73,1.05,.07,0,4,True)
    type_on(a,'6',10.68,0,3.51,4.68,'gun',180)
    for j in range(13):
        t=U(-1.6,1.4)
        a.wire('bronze',arc(0,0,2.8,U(6.36,7.54),t,t+U(.06,.31),3),[.012,.093,.056,.016],4)
    a.done()

    a=Part('Cordon de la clé',0,0)
    def strand(pts):
        axis=spline(pts,9)
        core=[];spiral=[]
        dist=0
        for j,p in enumerate(axis):
            if j: dist+=(p-axis[j-1]).length
            t=axis[min(len(axis)-1,j+1)]-axis[max(0,j-1)]
            side=Vector((-t.y,t.x,0)).normalized()
            normal=t.normalized().cross(side)
            v=(side*cos(dist*2.42)+normal*sin(dist*2.42))*.219
            core.append(p+v); spiral.append(p-v)
        a.wire('wine',core,.354,5)
        a.wire('label',spiral,.329,5)
    strand([(66.43,-210.92,.64),(66,-212.3,1.81),(61,-214.4,1.28),(56,-214.23,1.68),(51,-213.48,.82),(42,-213.54,.65),(29,-218.2,.67),(15,-227,.64),(9,-228.45,.69),(6.11,-227.72,3.05),(4,-226.46,3.45),(2.26,-225,3.1),(1.33,-224.3,1.32),(3.46,-223.17,.84),(6.44,-222.93,2.96),(9,-223.24,1.41),(17,-222.77,.64),(25.41,-220.5,1.82),(36,-224,.73),(43.22,-224.33,.77),(50,-220.57,.75),(55,-214.7,2.76),(56,-213.09,2.94),(61,-211.08,1.62),(65.55,-209.72,1.94),(66.47,-211,.74)])
    strand([(45,-227,.79),(50.9,-223.55,.88),(52.61,-218.44,.93),(55.14,-217.71,2.13),(58.04,-214.84,2.54),(57.4,-212.18,1.37),(54.55,-212.17,1.36),(53.07,-214,2.09),(58.68,-218.52,2.63),(61.72,-220.44,1.04)])
    for x,y in [(45,-227),(61.7,-220.4)]:
        for j in range(12):
            a.wire(R.choice(['wine','peg','label']),[(x,y,.82),(x+U(-.7,.76),y-.44,U(.55,1.18)),(x+U(-1.4,1.41),y-U(1.17,3.05),U(.64,1.46))],[.11,.09,.02],4)
    a.done()

def oilbottle():
    """Small refilling bottle. Pressed flutes in green glass around a flat
    label panel. The cork has a loop of old thread knotted under its rim."""
    R.seed(SEED+2600)
    a=Part('Flacon de réserve',258,-20,0,18)
    def shape(w,d,b,z):
        return [(-w+b,-d,z),(w-b,-d,z),(w,-d+b,z),(w,d-b,z),(w-b,d,z),(-w+b,d,z),(-w,d-b,z),(-w,-d+b,z)]
    profile=[(12,8,3.31,0),(14,10.5,3.75,.57),(15,11.5,4,2.6),(15,11.5,4,4.8),(14.55,11,3.38,5.6),(14.51,11,3.3,36.4),(15,11.42,4.22,37.5),(15,11.41,4.2,39.43),(14.16,10.82,4.85,41.67),(12.59,9.81,4.8,43.2),(9.42,8.36,4.79,44.61),(7.9,7.8,4.33,46.31)]
    a.loft('bottle',[shape(*q) for q in profile])
    a.loft('medicine',[shape(w-1.16,d-1.16,b,z+1.45) for w,d,b,z in profile[:5]]+[shape(13.32,9.82,3.16,30)])
    a.turn('bottle',[(43.7,8.52),(45.98,8.21),(47,7.41),(50.92,7.2),(51.38,8.34),(52.3,8.72),(55.78,8.72),(56.23,8.23),(56.25,5.6),(55.9,5.21),(49,5.13),(44.25,6.59)],n=38,ring=True)
    a.turn('cork',[(49,5.07),(55.97,5.36),(56.62,6.29),(64.3,6.85),(65,6.09)],n=27)
    for t in [-1,1]:
        for k in range(6):
            a.wire('bottle',[(t*14.36,-6.4+2.51*k,j) for j in (7.93,34.93)],.84,8)
    for j in range(31):
        t=U(-pi,pi); z=U(57,64.21); r=6.29+.071*(z-56.6)
        a.wire(R.choice(['crumb','ink','peg']),arc(0,0,z,r,t,t+U(.04,.34),3),[.015,U(.08,.24),.117,.017],4)
    for j in range(5):
        a.wire('nap' if j==2 else 'wine',[(7.87*cos(t),7.87*sin(t),47.13+.9*j+.26*cos(t+j*.74)) for t in [k*tau/42 for k in range(43)]],.48,6)
    for s in (-1,1):
        a.wire('wine',spline([(1,-7.8,48),(4,-7.54,48.4),(6,-7.01,47.1),(5.3,-7.8,48.8),(9,-8.01,47+s),(12.47,-8.82,43),(14.84,-8.88,38.63+s*3)],4),.45,6)
    a.frame(0,-11.21,21.5,roll=90)
    # torn lower corner and two-colour box rule
    a.plate('label',[(-11,-12),(-8,-13.6),(6,-13.6),(6.8,-12.2),(8.53,-12.6),(8.91,-11.2),(10,-11.74),(11,-10),(11,12.4),(8.9,13.2),(-10,13.2),(-11,11.44)],-.36,.73,.08)
    for s in (-1,1):
        a.box('oxide',0,11*s,.391,18.57,.37,.049,0)
        a.box('oxide',9.33*s,0,.391,.32,22.18,.05,0)
    for j in (-1,1): a.box('rule',0,1.92+4.5*j,.391,16,.29,.06,0)
    a.ring('oxide',0,-6.72,.4,3.48,3.17,.046,28)
    a.frame()
    vertical_print(a,'HUILE',0,-11.69,25.48,4.43,'ink')
    vertical_print(a,'F I N E',0,-11.7,22.24,2.8,'ink')
    vertical_print(a,'3',0,-11.69,14.84,6.48,'oxide')
    vertical_print(a,'HORLOGERIE',0,-11.72,30.2,2.14,'oxide')
    a.done()

def pot_trim(a,i,r):
    m=['brass','silver','bronze'][i]
    # Gasket, narrow turned pinstripes and machined flutes on each cap
    a.ring('bronze',0,0,4.38,r+.084,r-.44,.53,42)
    a.ring(m,0,0,6.22,r+.056,r-.42,.25,44)
    a.ring('gilt',0,0,27.46+i,r-4.36,r-4.71,.19,48)
    for j in range(54+i*4):
        t=j*tau/(54+i*4)
        a.wire(m if j%3 else 'bronze',[((r-.386)*cos(t),(r-.386)*sin(t),z+i) for z in (22.63,25.72)],.179,5)
    a.cyl('brass' if i!=1 else 'blue',0,0,33.35+i,1.35,.21,.092,18)
    # slightly crooked, differently aged and glazed enamel cartouches
    if i==1:
        a.ring('lapis',0,0,7.2,r+.071,r-.36,.64,42)
        a.ring('lapis',0,0,14.23,r+.071,r-.36,.61,42)
        a.box('cream',0,-r,11.1,12.7,1.04,8.52,.51)
        a.box('lapis',0,-r-.58,11.1,10.81,.21,7.45,.09)
        vertical_print(a,'II',0,-r-.732,11.1,7.24,'cream')
    if i==0:
        a.box('label',0,-r,10.88,13,1.1,8,.31)
        a.box('oxide',0,-r-.592,10.87,11.56,.16,6.57,.035)
        vertical_print(a,'N° 1',0,-r-.729,10.85,4.41,'label')
    if i==2:
        for t in [-.21,.01,.23]:
            a.wire('gilt',[(r*sin(t),-r*cos(t),7.86),(r*sin(t),-r*cos(t),14.27)],.38)
    for j in range(9):
        t=U(-pi,-.2)
        r0=r-2.61
        h=U(14.7,19.45)+i
        if j%3==1:
            a.wire('oil',[(r0*cos(t),r0*sin(t),19+i),((r-.42)*cos(t),(r-.42)*sin(t),16+i),(r*cos(t),r*sin(t),min(h,15.72+i))],[.26,.18,.087],5)
            a.blob('amber',r*cos(t),r*sin(t),min(h,15.71+i),.27,.26,.53,8,.17,4)

FOB_PATH=[(-7,-249),(-1,-257),(14,-263),(25,-273),(43,-272),(56,-277),
          (70,-273),(83,-271),(97,-273),(104,-283),(101,-295),(109,-307),(132,-309)]
def watch_chain():
    """A detached Albert chain, alternating rolled joints with longer links.
    The centreline is sampled at physical link pitch, not spline parameter."""
    R.seed(SEED+2800)
    a=Part('Chaînette de gousset',0,0)
    path=spline(FOB_PATH,22)
    distance=[0]
    for p,q in zip(path[1:],path[:-1]):
        distance.append(distance[-1]+(p-q).length)
    def at(d):
        for i in range(1,len(path)):
            if distance[i]>=d:
                u=(d-distance[i-1])/(distance[i]-distance[i-1])
                return path[i-1].lerp(path[i],u)
        return path[-1]
    def link(x,y,ang,roll,m,l,w,r):
        a.frame(x,y,r+.028+w*abs(sin(roll)),ang,roll=math.degrees(roll))
        # ellipse with flattened long sides
        pts=[(l*cos(t),w*sin(t),0) for t in [tau*k/20 for k in range(21)]]
        a.wire(m,pts,r,7)
    d=0; n=0;prev=0
    while d<distance[-1]:
        long=n%6==1
        l=4.74 if long else 2.28
        w=1.435 if long else 1.58
        r=.494 if long else .427
        if n: d+=prev+l-.97
        prev=l
        p=at(d); v=at(d+l)-at(max(0,d-l))
        angle=math.degrees(math.atan2(v.y,v.x))
        roll=rad(U(36,52) if n%2 else U(-51,-31))
        link(p.x,p.y,angle,roll,'brass' if long else R.choice(['silver','steel','silver','honed']),l,w,r)
        n+=1
    end=at(d)
    # Vest T-bar
    a.frame(-6,-243,1.53,yaw=18)
    a.rod('silver',[(-14,.69),(-13.36,1.36),(-12,1.4),(-11,1.15),(-4,1.01),(-3,1.17),(-1,1.4),(1,1.4),(3,1.17),(11,1.15),(12,1.4),(13.36,1.36),(14,.69)],n=23)
    for j in (-1,1):
        a.cyl('brass',j*11.5-.5,0,0,1.52,1,.2,20,True)
        a.cyl('bronze',j*9.9-.45,0,0,1.26,.9,.16,20,True)
    a.frame(-6,-243,0)
    a.ring('brass',-.54,-3.46,.36,3.14,1.86,1.84)
    a.frame(end.x,end.y,0,-9)
    a.ring('silver',3,0,.32,3.08,1.68,2.54,28)
    a.rod('brass',[(5.41,.95),(6.46,1.59),(7.22,1.53),(8.22,1.09),(8.81,1.69),(11.12,1.67),(11.73,1.1)],z=1.74,n=18)
    a.wire('silver',spline([(10.81,0,1.51),(14.12,-1.47,1.51),(18.72,-2.18,1.16),(21.41,-.96,1.18),(21.74,1.37,1.07),(19.43,3.02,1.16),(17.34,2.66,1.05)]),1.01,8)
    a.wire('brass',[(10.54,.85,1.4),(13,1.82,1.36),(17.6,2.61,1.21)],.757,8)
    screw(a,11.5,.09,2.27,.86,'blue')
    a.done()

JEWEL_VIALS=[(241,-179,-75,True),(266,-222,21,False)]
def jewel_vials():
    # Two stock tubes. One short cork has been removed and a setting rolled out.
    R.seed(SEED+2900)
    for j,(x,y,t,capped) in enumerate(JEWEL_VIALS):
        a=Part('Tube de rubis '+str(j+1),x,y,0,t)
        a.rod('lens',[(0,1.15),(.64,3.28),(1.26,3.93),(2,4),(26.64,4),(27,3.82),(27.47,3.83),(27.8,4.11),(28.52,4.11),(28.91,3.86),(28.91,3.47),(28.64,3.21),(2.71,3.21),(1.56,2.96),(1.11,.68)],z=4.22,n=36,ring=True)
        a.cyl('label',8.5,0,4.22,4.14,9.81,.16,36,True)
        for d in [9.3,17.16]:
            a.cyl('wine' if capped else 'blue',d,0,4.22,4.18,.37,.073,32,True)
        type_on(a,'12' if capped else '8',13.36,0,8.4,3.19,'ink')
        for k in range(6 if capped else 3):
            a.frame(1.62+(k%3)*2.24,-.8+(k//3)*1.56,2.22+(k//3)*.86, U(-20,20),65+U(-9,13))
            a.ring('ruby' if k%3 else 'brass',0,0,0,1.12,.28,.77,14)
        if capped:
            a.frame()
            a.rod('cork',[(24.67,2.63),(25,3),(28.87,3.23),(29.3,3.81),(34,4.21),(34.38,3.89)],z=4.22,n=16)
        a.done()
    a=Part('Bouchon et contre pivots',0,0)
    a.frame(305,-211,4.04,111)
    a.rod('cork',[(0,3.16),(3.67,3.39),(6.13,4.04),(8.55,4.04),(8.87,3.58)],n=16)
    for j,(x,y,r) in enumerate([(294,-196,1.38),(300,-197,1.14),(292,-202,1.02),(304,-189,1.74),(302,-181,1.2),(285,-220,1.4),(297,-176,1.76)]):
        a.frame(x,y,.004)
        a.ring('ruby',0,0,0,r,.32,.87,24)
        if j in (1,3,6): a.ring('brass',0,0,0,r+.54,r-.071,.91,24)
    a.done()

def spool():
    """Bobbin of the red and cream ticket cord. Flax end unravelling."""
    R.seed(SEED+3000)
    a=Part('Bobine de fil de lin',176,-234,0,-32)
    a.turn('oak',[(0,12.42),(.47,13.27),(2.33,13.31),(3.16,12.61),(3.31,6.87),(22.66,6.87),(22.69,12.69),(23.11,13.17),(25.19,13.26),(26.14,12.37),(26.14,3.34),(25.72,2.91),(.46,2.91),(0,3.28)],n=48,ring=True)
    a.ring('horn',0,0,23.91,13.33,12.77,.39,48)
    a.ring('label',0,0,26.14,11.36,3.24,.18,48)
    a.ring('oxide',0,0,26.28,10.31,9.91,.07,48)
    a.ring('oxide',0,0,26.28,9.65,9.39,.07,48)
    a.ring('wine',0,0,26.31,4.71,3.68,.044,40)
    type_on(a,'LIN',0,6.86,26.385,4.18,'oxide')
    type_on(a,'50  m',0,-6.4,26.385,2.59,'oxide')
    a.ring('wine',0,0,3.19,9.65,6.61,19.71,40)
    # Only the exposed final winding needs individual plies
    for j in range(19):
        r=U(9.85,10.31)
        wave=U(.03,.26)
        for s in (-1,1):
            pts=[]
            for k in range(77):
                t=k*tau/76
                p=14*t+j*2.51
                d=r+s*.21*cos(p)+.095*sin(t*2)
                pts.append((d*cos(t),d*sin(t),3.81+j*.994+s*.21*sin(p)+wave*cos(t+j*.75)))
            a.wire('label' if s>0 else 'wine',pts,.34,4)
    a.done()
    a=Part('Brin de fil',0,0,.057)
    line=spline([(176,-244,12.1),(170,-243,10.5),(164,-241.85,7.75),(162,-242,3.95),(159,-244,.73),(148,-250,.66),(137,-259,.76),(132,-270,.6),(139,-274,.73),(147,-267,.74),(142,-263,1.53),(127,-269,.82),(122,-267,.54)],8)
    for k in (-1,1):
        points=[];d=0
        for j,p in enumerate(line):
            if j: d+=(line[j]-line[j-1]).length
            v=line[min(len(line)-1,j+1)]-line[max(0,j-1)]
            axis=Vector((-v.y,v.x,0)).normalized()
            points.append(p+k*.217*(axis*cos(d*2.71)+axis.cross(v.normalized())*sin(d*2.71)))
        a.wire('label' if k>0 else 'wine',points,.326,5)
    for j in range(12):
        a.wire(R.choice(['wine','label']),[(122,-267,.54),(120,-267+U(-.51,.68),.43),(U(116,119),-267+U(-1.12,1.34),.32)],[.095,.081,.035],4)
    a.done()

# Dismounted parts at the bench. The open paper holds a matching pair,
# both long enough for the Perrin dial. Their heat blued rims have worn
# back to bright steel at the collets and along the hand-polished ridges.
def hands_packet():
    R.seed(SEED+3100)
    a=Part('Pochette ouverte',60,-118.5,0,32)
    a.plate('slate',[(-17,-9.7),(-16.1,-10.2),(17.5,-10.3),(17.8,9.5),
                   (14.1,9.4),(-16,10),(-17.1,9.1)],.007,.26,.062)
    a.plate('label',[(-16.5,-8.4),(15.9,-8.4),(16,9.4),(-16,9.1)],.268,.211,.06)
    # thin folded lips and a top flap pushed back
    a.plate('slate',[(-17,-10),(17.51,-10.13),(17.27,-7.2),(11.1,-7.33),
         (9.9,-7.09),(9.62,-7.39),(7.4,-7.33),(1,-7.51),(-17,-7.08)],.455,.19,.032)
    a.plate('slate',[(-17,4.2),(17.4,4.16),(17.7,9.6),(-16.94,9.78)],.448,.19,.043)
    for y in [-9.2,4.86,8.94]:
        a.box('lapis',0,y,.65,33.2,.22,.046,0)
    type_on(a,'A I G U I L L E S',-3,6.86,.675,2.86,'ink')
    type_on(a,'18 L',12,6.84,.677,2.87,'oxide')
    for j in [-1,1]:
        a.box('oxide',j*15.5,-1.6,.504,.21,11.55,.05,0)
    for j in range(12):
        x=U(-16.8,15)
        y=R.choice([-7.35,4.3,9.41])
        a.wire(R.choice(['rule','nap','label']),[(x,y,.631),(x+.8,y+U(-.23,.18),.65),(x+1.8,y,.62)],[.016,.089,.021],3)
    a.done()
    for j,(x,y,ang,L) in enumerate([(-11.45,-4.5,6.9,24),(9.12,1.94,179.73,18.4)]):
        a=Part('Aiguille pomme '+str(j),60,-118.5,0,32)
        a.frame(x,y,.491,ang)
        a.ring('blue',0,0,0,1.98,.91,.45,23)
        a.ring('gilt',0,0,.21,1.24,.83,.55,21)
        d=L-4.4
        a.plate('blue',[(1.43,-.94),(3.8,-.64),(d-2.2,-.37),(d-1.4,-.93),
                       (d-1.45,1.01),(d-2.2,.44),(4,.64),(1.43,.9)],0,.42,.118)
        a.wire('honed',[(2,.04,.416),(d*.5,0,.44),(d-1.8,0,.414)],[.078,.067,.024],4)
        a.ring('blue',d,0,0,1.91,1.27,.41,23)
        a.ring('steel',d,0,.37,1.52,1.28,.064,19)
        a.plate('blue',[(d+1.61,-.74),(L+.48,0),(d+1.61,.74)],0,.39,.092)
        a.done()

def mainspring():
    R.seed(SEED+3200)
    a=Part('Barillet ouvert',244,-152,0,21)
    a.turn('brass',[(.008,9.4),(.18,9.86),(.62,9.91),(.84,9.6),(4.12,9.6),
             (4.42,9.49),(4.62,9.33),(4.62,8.83),(4.41,8.67),(.76,8.67),(.65,8.48)],n=48)
    a.cyl('gun',0,0,.64,8.54,.28,.026,32)
    for j in range(54):
        a.frame(yaw=360*j/54)
        a.plate('brass',[(9.74,-.41),(10.68,-.22),(10.75,.2),(9.74,.43)],.09,.66,.058)
    a.frame()
    a.rod('gun',[(0,.3),(.3,.4)],z=.61,n=9)
    a.turn('bronze',[(.89,2.44),(1.41,2.49),(1.61,2.07),(3.81,2.17),(4.32,1.87),(5,1.44)],n=26)
    a.cyl('steel',0,0,4.91,1.31,1.71,.17,4)
    a.cyl('silver',0,0,6.59,.82,.49,.1,12)
    # tightly coiled blue tempered spring, burnished thin edges
    for k in range(2):
        ribbon=[]
        for j in range(327):
            t=j*.201+.14
            r=2.14+.097*t+.181*cos(t+.74)
            z=3.8+.22*sin(t*.41)+max(0,j-310)*.051
            ribbon.append([(r*cos(t),r*sin(t),z),((r+.31)*cos(t),(r+.31)*sin(t),z-.012)])
        if k==0:
            a.add('steel',[p for row in ribbon for p in row],[(2*j,2*j+1,2*j+3,2*j+2) for j in range(len(ribbon)-1)],True)
        else:
            a.add('blue',[p for row in ribbon for x,y,z in row[0:1] for p in ((x,y,z),(x,y,1.06))],[(2*j+1,2*j,2*j+2,2*j+3) for j in range(len(ribbon)-1)],True)
    for j in range(6):
        t=U(-3,3)
        a.wire('gilt',arc(0,0,4.626,U(8.86,9.3),t,t+U(.22,1.11),6),.043,3)
    a.done()
    a=Part('Rochet carré déposé',212,-164,0,-18)
    a.ring('steel',0,0,0,8.87,1.87,.93,48)
    for j in range(36):
        a.frame(yaw=j*10)
        a.plate('honed',[(8.61,-.59),(9.71,-.09),(9.89,.41),(8.67,.49)],.07,.81,.09)
        a.wire(R.choice(['honed','gun','silver']),[(2.9,0,.933),(7.36,.36,.934),(8.3,.41,.921)],[.015,U(.039,.11),.01],3)
    a.frame()
    a.ring('honed',0,0,.83,8.3,7.93,.17,36)
    a.ring('bronze',0,0,.84,3.08,1.84,.55,25)
    a.ring('silver',0,0,.32,2.71,1.31,1.18,4)
    a.done()
    a=Part('Rondelles de barillet',0,0)
    a.ring('bronze',228.9,-147.9,.004,2.65,1.48,.52,21)
    a.ring('silver',238.6,-168,.018,1.81,.91,.28,16)
    screw(a,231,-174,.018,1.63,'blue')
    a.wire('honed',arc(233,-165,.17,2.58,-1.06,4.23,20),.169,5)
    a.done()

def escapement():
    # A lever set aside in the trough between the two oilers.
    a=Part('Ancre à palettes déposée',174,-105,0,-13)
    a.frame(.5,-2.4,.42,61)
    a.ring('blue',0,0,0,1.49,.55,.64,22)
    a.plate('blue',[(1,-.84),(7,-.56),(9,-1.81),(11,-1.42),(9.3,-.99),
        (8.18,.01),(9.41,1.07),(11,1.38),(9.34,1.86),(7.13,.69),(1,.8)],.074,.58,.083)
    a.wire('silver',[(1.3,.54,.662),(7,.46,.661),(9.39,1.55,.663)],.073,4)
    a.cyl('brass',0,0,0,.74,1.17,.09,14)
    a.cyl('silver',0,0,1.1,.32,1.57,.1,11)
    for k in (-1,1):
        a.plate('brass',[(-.46,k*1.06),(-1.61,k*3.42),(-3.63,k*4.76),
            (-2.86,k*5.72),(-.94,k*4.81),(.92,k*1.02)],.02,.59,.134)
        a.box('ruby',-3.92,k*4.86,.49,2.6,1.1,1,.17)
    a.frame(7.4,-11.5,.34,21)
    a.ring('gilt',0,0,0,2.33,1.36,.74,18)
    a.ring('ruby',0,0,.11,1.47,.27,.71,16)
    a.frame(-2,-14,.37)
    screw(a,0,0,0,1.23,'silver')
    a.done()
# A few of the original drivers have been replaced by an older pattern.
# The fluting on these is cut lengthwise. The hand-rest turns independently.
def replacement(a,i,r,color):
    alloy=['nickel','bronze','steel'][i-6]
    end=[77,87,72][i-6]
    a.rod('gun',[(17,1.48),(18,2.25),(22,2.25),(23,r),(end-4,r),(end-2,1.84),(end+1,1.82)],n=19)
    for start,finish0 in [(23,38),(45,end-5)]:
        for j in range(17):
            t=j*tau/17
            h=U(.04,.25)
            a.wire(R.choice([alloy,alloy,alloy,'steel','bronze'] if i==7 else [alloy,alloy,'silver',alloy]),
                [(start,(r-.21)*cos(t),(r-.21)*sin(t)),
                (start+.79,(r+h)*cos(t),(r+h)*sin(t)),
                (finish0-.43,(r+h)*cos(t),(r+h)*sin(t)),
                (finish0,(r-.11)*cos(t),(r-.11)*sin(t))],[.21,.49,.48,.19],5)
        a.cyl('brass' if i==6 else 'silver',finish0-.6,0,0,r+.51,1.12,.16,21,True)
    chipped_band(a,color,38.94,44.61,r+.32,1.11 if i==6 else 2.44,2.5,22)
    for x in [43.88,end-4.14]:
        a.cyl('bronze',x,0,0,r+.48,.68,.14,21,True)
    a.cyl('brass',end-.86,0,0,2.33,2.12,.22,16,True)
    a.rod('ebonite' if i!=7 else 'horn',[(end,2.47),(end+1,4.72),(end+3,5.81),(end+5,5.76),(end+6.5,4.61),(end+7,2)],n=26)
    a.rod(alloy,[(end+1.4,5.28),(end+1.7,5.49),(end+2,5.49)],n=26)
    # topcoat chipped out of the palm rest above the black core
    chipped_band(a,color,end+5.1,end+7.42,4.62,1.97,1.88,28)
    a.cyl('gun',end+7.37,0,0,2.72,.57,.17,19,True)
    a.frame(end+7.82,0,0,pitch=90)
    screw(a,0,0,0,1.86,'brass' if i==7 else 'silver')
    a.done()

def veneer(a):
    R.seed(SEED+395)
    # Polished crescent round the most-used hole and tooth marks on oak
    for k in range(30):
        i=R.choice([0,0,1,3,5])
        x=16.7*(i-2.5); y=-11
        t=U(0,tau)
        a.wire(R.choice(['crumb','crumb','peg','oak','ink']),arc(x,y,30.023,U(5.35,7.2),t,t+U(.3,1.36),4),[.013,.071,U(.12,.22),.065,.015],3)
    for j in range(25):
        x=U(-51,45)
        y=R.choice([U(-2.9,2.64),U(-23,-20)])
        a.wire(R.choice(['crumb','walnut','peg']),[(x,y,30.024),(x+2.43,y+.01,30.025),(x+U(3,8),y+U(-.41,.41),30.021)],[.005,U(.13,.28),.011],3)
    # old split in facing, exposed end grain and the small repair stitch
    a.frame(0,-24.589,0,roll=90)
    a.plate('oak',[(33,29),(38,28.92),(38.5,26.46),(42.7,23.86),(40,24.33),
                   (38,22.35),(34.31,23.17),(34.06,25.1),(32.5,26.31)],0,.28,.041)
    a.wire('ink',[(42,24,.17),(38,22,.43),(37,19,.37),(34.5,17,.23),(34,12,.12),(32,11,0)],[.21,.35,.22,.36,.24,.021],4)
    for i in [-1,1]:
        a.cyl('gun',35+4*i,17.45,.11,.94,.42,.13,11)
    a.wire('nickel',[(31,17.5,.13),(31.3,17.45,1.05),(38.76,17.45,.79),(39,17.45,.13)],.48,6)
    a.frame()
    for j in range(23):
        x=U(-29,13); z=R.choice([U(12.48,13.62),U(20.38,23.1)])
        a.wire(R.choice(['gilt','ink','bronze']),[(x,-25.612,z),(x+U(1.6,3),-25.61,z+.1),(x+U(3.5,7.6),-25.61,z+U(-.29,.28))],[.011,U(.063,.19),.015],3)
    # An old index card shim, sticking out from under the bronze plinth
    a.frame(-44,-28,2.43,-12)
    a.plate('label',[(-10,-11),(12,-10.6),(11.7,5),(-10,5)],0,.31,.06)
    for j in (-1,1): a.box('oxide',0,-8.3+j*.57,.32,18,.34,.036,0)
    a.frame()

def handle_repair(a,i,d):
    # Tape, wire and an exposed undercoat on worn oilers. Work in a
    # cylindrical frame so a flake can catch light along its torn edge.
    rng=random.Random(SEED+5100+i)
    b=[2.47,1.66,1.12,1.9][i]
    def surf(x,v,dr):
        t=b+v
        r=(3.73-.46*(x-39.4)/6.6 if x<46 else 3.27-.15*(x-46)/(d-60))+dr
        return (x,r*cos(t),r*sin(t))
    if i!=2:
        if i==1:
            # cloth tape wrapping diagonally with an overlap and a loose fibre
            for k in range(3):
                v=[]
                for j in range(24):
                    t=tau*j/23
                    x=51+3.47*k+.71*sin(t+.5)+.6*sin(.41*t)+rng.uniform(-.11,.11)
                    v.extend([surf(min(65,x+dx),t,h+k*.032) for dx,h in [(0,.16),(.21,.36),(3.84,.36),(4,.12)]])
                a.add('tape',v,[(4*j+l,4*j+l+4,4*j+l+5,4*j+l+1) for j in range(23) for l in range(3)],True)
            for k in range(8):
                x=rng.uniform(51.4,60.42)
                a.wire(rng.choice(['nap','label','crumb']),[surf(x,-1,.38),surf(x+.6,.21,.46),
                    surf(x+1,.96,.42),surf(x+1.21,1.41,.3)],[.028,.096,.053,.018],3)
            a.wire('label',[surf(62.5,.47,.29),surf(62.7,.31,1.16),surf(63.7,.37,1.63),surf(65,.46,.72)],[.23,.17,.133,.043],4)
        if i==3:
            for j in range(5):
                a.wire('copper' if j!=2 else 'tarnish',[surf(48.7+j*.9+.51*sin(t+.71)+.071*t,t,.35) for t in [tau*n/18 for n in range(19)]],.35,5)
            a.wire('copper',[surf(52.7,.11,.28),surf(53,.06,1.16),surf(56,.31,.37)],.29,4)
        # split sleeve: dark gash, liner, curled-up lip
        q=[(40.7,0),(42,.142),(43.6,.132),(44.91,.29),(45.3,.14),(47.2,.19),(48.1,.25),
           (49.12,.053),(51.12,.08),(54,.03),(55.7,0)]
        v=[]
        for x,y in q:
            w=1 if i!=1 or x<50 else .18
            v.extend([surf(x,-.06-y*w,.298),surf(x,y*w+.038,.29)])
        a.add('ink' if i!=3 else 'oak',v,[(j,j+1,j+3,j+2) for j in range(0,len(v)-2,2)],True)
        a.wire('bronze' if i==0 else 'crumb',[surf(x,y,.32) for x,y in q],[.04,.09,.18,.25,.12,.21,.11,.1,.12,.098,.03],4)
        a.wire('peg' if i==0 else 'horn',[surf(42,.02,.32),surf(44.1,.11,.34),surf(46.45,.03,.4),surf(49.11,.04,.32)],[.01,.17,.116,.02],4)
    for j in range(18):
        x=rng.uniform(39,d-20)
        dx=rng.uniform(2.0,6.9)
        u=rng.uniform(-1.43,1.02)
        h=.039+(.166 if i!=2 and x<57 else 0)
        a.wire(rng.choice([['oxide','peg','red'],['crumb','tarnish','cream'],['nickel','brass','tarnish'],['nickel','steel','crumb']][i]),
                [surf(x,u,h),surf(x+.4*dx,u+.04,h+.014),surf(x+dx,u+.031,h)],[.008,rng.uniform(.057,.166),.016],3)

def loupe_repair(a,i):
    rng=random.Random(SEED+3880+i)
    # Cylindrical lathe marks go round the shell. The black cup has
    # split along the grain and been drawn back together with staples.
    def shell(t,z,w=.04):
        r=18.1-(z-11)*3.7/19+w
        return (r*cos(t),r*sin(t),z)
    start=-1.52 if not i else 1.77
    if not i:
        crack=[(-1.38,11.18),(-1.42,14.2),(-1.39,15.91),(-1.46,16.9),(-1.445,19.3),(-1.52,21.6),(-1.53,24.66),(-1.5,26.7)]
        a.wire('pitch',[shell(t,z,.034) for t,z in crack],[.29,.26,.19,.21,.12,.15,.124,.032],4)
        a.wire('crumb',[shell(t+.021,z,.06) for t,z in crack],[.14,.19,.1,.081,.046,.07,.09,.012],3)
        for t,z in [(-1.42,14.6),(-1.47,19.88)]:
            for k in [-.142,.142]:
                x,y,h=shell(t+k,z+k,.08)
                a.blob('gun',x,y,h,.79,.34,.73,8,.09,3)
            a.wire('copper',[shell(t+u,z+u,w) for u,w in [(-.14,0),(-.137,.51),(-.121,.73),(0,.71),(.114,.68),(.14,.49),(.14,0)]],.34,6)
    # Four shallow turning lines and wear from years of handling
    for z in ([12.84,27.04,27.63,28.27] if not i else [12.41,13.2,23.11,24.21]):
        for k in range(3):
            u=start-.61+.61*k+rng.uniform(0,.12)
            a.wire(rng.choice(['bronze','gun','tarnish','crumb']),[shell(u+j*.06,z,.014) for j in range(11)],[.009]+[rng.uniform(.046,.114) for j in range(9)]+[.018],3)
    for j in range(53):
        u=start+rng.uniform(-.74,1.27)
        z=rng.uniform(12,26.8)
        if not i and -.33>u>-1.26 and 16<z<25.5:continue
        du=rng.uniform(-.12,.15)
        dz=rng.uniform(.54,3.52)
        a.wire(rng.choice(['gun','bronze','crumb','tarnish']),[shell(u,z,.03),shell(u+.36*du,z+.42*dz),shell(u+du,z+dz)],[.016,rng.uniform(.058,.159),.012],3)

def prints_on_steel(a,i,L):
    # Broken fingerprint whorls rubbed onto the accessible outside faces.
    rng=random.Random(SEED+5400+i)
    x0=[.71,.725,.27][i]
    def metal_face(x,z):
        f=x/L
        d=(3.95+(f-.19)*(.75/.15) if f<.34 else
            4.7-(f-.34)*3.35 if f<.64 else 3.695-(f-.64)*8.05556)
        return (x,-d-.018,z)
    for j in range(12):
        q=[]
        for k in range(12):
            t=-1.11+1.91*k/11
            for s in (0,.194):
                r=2.66+j*.388+s
                x=L*x0-3+(r+.09*cos(4*t))*cos(t)
                z=5+r*sin(t)*.566+.14*sin(4*t)
                q.append(metal_face(x,z))
        a.add('skin oil',q,[(2*k,2*k+1,2*k+3,2*k+2) for k in range(11) if rng.random()>.154],True)
    # visible stroke wear near the ends of the serrations
    for k in range(21):
        x=L*rng.uniform(.613,.778); z=rng.uniform(1.3,8.31)
        dx=rng.uniform(1.33,4.28)
        a.wire(rng.choice(['gilt','tarnish','nickel','ink'] if i==2 else ['steel','honed','nickel','gun']),
          [metal_face(x,z),metal_face(x+.21*dx,z+.14),metal_face(x+dx,z+rng.uniform(-.26,.51))],[.02,rng.uniform(.048,.132),.012],3)

def lift_tissue(ob,hem=False):
    """The lower corner of sheet two stays free. A bias crease stops short
    of the loose parts. The curled-under edge travels with the top sheet."""
    ob.shape_key_add(name='Rest')
    ob.data.shape_keys.name=PFX+'Papier huilé'+(' revers' if hem else '')
    for second in (False,True):
        key=ob.shape_key_add(name='Retombée' if second else 'Bourrasque',from_mix=False)
        for p in key.data:
            x,y,z=p.co*1000
            nx,ny=.820,.57236
            distance=max(0,-nx*x-ny*y-27.36)
            if not distance: continue
            if second:
                p.co.z+=MM*2.61*(distance/22)**1.71*(.72+.28*sin(y*.41))
                continue
            radius=14.55
            t=distance/radius
            delta=(distance-radius*sin(t))+z*sin(t)*.63
            p.co=Vector((x+nx*delta,y+ny*delta,z*cos(t)+radius*(1-cos(t))))*MM
        for f,value in ([(0,.19),(14,.07),(20,.51),(31,.14),(45,.23),(58,.9),(63,.38),
                           (70,.75),(78,.32),(97,.01),(112,.47),(122,.07)] if second else
                          [(0,.03),(11,.23),(15,.2),(28,.055),(39,.34),(46,.23),(54,.86),
                           (60,.66),(68,1),(75,.49),(83,.18),(90,.24),(100,.01),(114,.22),(122,.09)]):
            key.value=value
            key.keyframe_insert(data_path='value',frame=f)
    ob.data.shape_keys.animation_data.action.name=PFX+'Écho du courant'+(' revers' if hem else '')

def tarnish_marks():
    R.seed(SEED+3500)
    # The mat is BENCH's. Only deposit the oil, knife trails and swarf
    # generated by this job, within our share of the work surface.
    a=Part('Débordements et coups de lame',0,0)
    for cx,cy,r in [(152,-33,15),(114,-121,11.8),(238,-144,9.4),(257,-24,14.5),(206,-44,13.6)]:
        a.frame(cx,cy,.023,U(0,320))
        for k in range(6):
            v=[]
            t0=U(-.28,.11)+k*tau/6
            t1=t0+U(.23,.94)
            for j in range(14):
                t=t0+j*(t1-t0)/13
                d=r+.19*cos(8*t)+U(-.22,.2)
                w=U(.51,2.18)*(.12+.87*sin(pi*j/13))
                v.extend([((d+u)*cos(t),(d+u)*sin(t),.008) for u in (-w*.4,w*.6)])
            a.add('dry film',v,[(j,j+1,j+3,j+2) for j in range(0,26,2)])
        for k in range(6):
            u=U(-pi,pi); d=r+U(.27,6.7)
            a.blob('oil',d*cos(u),d*sin(u),.066,U(.29,1.39),U(.24,.87),.07,7,.21,3)
    for j in range(26):
        x,y,t=R.choice([(76,-175,-17),(239,-84,59),(279,-177,-41),(163,-205,-45),(-83,-262,7),(-11,-287,-57)])
        a.frame(x+U(-11,11),y+U(-11,11),.027,t+U(-18,17))
        l=U(4.51,21)
        for k,m in enumerate(['dry film','scrape']):
            w=U(.15,.41)
            a.add(m,[(0,.09*k,0),(l*.56,.18*k+.11,w*.43),(l,0,.04),(l*.34,.23*k+.14-w,.02)],[(0,3,2,1)])
    a.done()

def bridge_on_hide():
    # Small, curved bridge, a second pair of jewelled bearings and a
    # loose cap jewel on the soiled hide, beside the removed wheel.
    a=Part('Pont déposé',*SKIN)
    a.frame(27,18,4.24,-23)
    rim=[(-10,-1),(-10.33,-3.8),(-9.3,-5.8),(-7.5,-6),(-6,-5.51),(-3,-2.1),(1,-1.03),
          (4.23,-1.34),(7.5,-2.86),(9,-2.41),(10.28,-.44),(9.78,1.86),(7.3,4.36),(4,5.56),
          (-1.3,5.37),(-4.7,4.56),(-8,2.64)]
    a.plate('bronze',rim,0,.96,.24)
    a.plate('brass',rim,.71,.94,.17)
    a.wire('gilt',[(x*.97,y*.96,1.634) for x,y in rim+rim[:1]],.11,5)
    for x,y in [(-5,.32),(3.37,2.14)]:
        a.ring('gun',x,y,1.62,2.24,1.66,.18,22)
        a.ring('gilt',x,y,1.59,1.99,1.25,.48,22)
        a.ring('ruby',x,y,1.6,1.32,.39,.536,21)
        a.cyl('pitch',x,y,1.61,.38,.25,0,10)
    screw(a,-8,-3.64,1.59,1.41,'blue')
    screw(a,7.8,.63,1.57,1.33,'steel')
    for j in range(4):
        a.wire('bronze',arc(.2,-7,1.66,9.72+j*.62,1.53,1.79,8),.093,4)
    a.frame()
    a.ring('ruby',12.32,26.24,4.31,1.38,.24,.67,18)
    a.ring('honed',12.32,26.24,4.31,1.76,1.29,.42,18)
    screw(a,17.28,24.13,4.27,1.11,'blue')
    a.done()

def old_brush(a):
    # The lacquer is worn almost through under the thumb. Fine whipping
    # secures a cracked ferrule and carries a few grey hairs.
    rng=random.Random(SEED+4100)
    def surface(x,t,h):
        r=4.08-max(0,x-52)*1.55/57+h
        return (x,r*cos(t),4.08+r*sin(t))
    for j in range(22):
        x=rng.uniform(51,87)
        t=rng.uniform(1.09,3.01)
        l=rng.uniform(3,10)
        a.wire(rng.choice(['oak','crumb','walnut','peg','tarnish']),[surface(x,t,.01),surface(x+l*.4,t+.035,.034),surface(x+l,t+.022,.01)],[.02,rng.uniform(.064,.184),.013],4)
    for j in range(3):
        t0=tau*j/6
        a.wire('gilt' if j%2 else 'bronze',[surface(88.1,t0+.091*k,.06) for k in range(12)],.21,4)
    for x in (49.22,50.03):
        a.cyl('wine',x,0,4.08,4.11,.54,.08,21,True)
    for j in range(4):
        a.wire('copper' if j in [1,3] else 'tarnish',
            [(20.7+j*.71+.13*sin(t*2.0+j*.87),2.87*cos(t),4.08+2.87*sin(t)) for t in [tau*k/19 for k in range(20)]],.262,4)
    for k in range(14):
        t=rng.uniform(1.26,3)
        a.wire('gun' if k%3==0 else 'bronze',[(14.7,2.66*cos(t),4.08+2.66*sin(t)),
              (17.2,2.74*cos(t),4.08+2.74*sin(t)),(20,2.71*cos(t+.03),4.08+2.71*sin(t+.03))],[.16,.101,.021],3)
    for k in range(23):
        u=rng.uniform(-2,1.93)
        q=rng.uniform(.73,5.22)
        a.wire(rng.choice(['tarnish','crumb','gun','ink','oak']),[(8,u,4+q*.49),
            (1,u*1.54,1.83+q),(rng.uniform(-2.48,-.56),u*1.69,1.62+q)],[.076,.197,.063],4)
    # Hot-stamped size marking on the flattened face of the handle
    for s,t in [((60,-1),(60,1)),((60,1),(61.65,-1)),((61.65,-1),(61.65,1)),
             ((64.58,.91),(65.64,.98)),((65.64,1),(65.63,-1)),((64.93,-1),(66.44,-1))]:
        a.wire('gilt',[surface(s[0]+(t[0]-s[0])*j/4,2.24-(s[1]+(t[1]-s[1])*j/4)*.298,.038) for j in range(5)],.134,4)
    a.wire('gilt',[surface(62.9+.45*cos(k*.62),2.062+.121*sin(k*.62),.025) for k in range(11)],.11,3)

def aged_lids(a,i,r):
    rng=random.Random(SEED+5000+i)
    for k in range(9):
        t=rng.uniform(-2.6,-.31)
        a.wire(rng.choice(['amber','tarnish','crumb']),
              arc(0,0,21.93+i,r-1.1,t,t+rng.uniform(.12,.42),5),
              [.07,.31,rng.uniform(.28,.72),.47,.25,.08],4)
    for j in range(10):
        t=rng.uniform(-3,.24)
        a.wire(rng.choice(['tarnish','amber','bronze','crumb']),
              [(rr*cos(t),rr*sin(t),z+i) for rr,z in [(r-.41,24.65),(r-.39,23.54),(r-.47,22.69),(r-1.16,21.71)]],
              [.043,.175,rng.uniform(.24,.54),.16],4)
    for k in range(8):
        t=rng.uniform(-pi,pi)
        a.wire(rng.choice(['bronze','gilt','tarnish']),
              arc(0,0,27.566+i,rng.uniform(4.37,r-4),t,t+rng.uniform(.1,.63),5),
              [.022,.064,.09,rng.uniform(.048,.173),.061,.017],3)
    for j in range(3):
        t=[-2.45,-1.03,-.57][j]+i*.15
        x,y=r*cos(t),r*sin(t)
        z=[11.36,15.06,9.31][j]+i
        a.wire('amber' if not j else 'oil',[(x*.81,y*.81,20+i),(x*.974,y*.974,16+i),(x,y,14.8+i),(x,y,z)],[.43,.39,.34,.12],5)
        a.blob('amber',x,y,z,.39,.31,.72,7,.24,4)

def hold_down(a):
    # Divider marks on the brass and an old thumb-polished spot
    a.frame()
    for s in [-1,1]:
        a.frame(yaw=90*(1-s))
        for k in range(16):
            x=U(23,27); y=U(-12,9)
            a.wire(R.choice(['tarnish','gilt','bronze','brass']),[(x,y,11.169),(x+.26,y+1,11.184),
                   (x+U(.24,1.73),y+U(1.8,4.12),11.157)],[.02,U(.05,.17),.018],3)
    a.frame()

def split_spring():
    a=Part('Ressort cassé sur peau',*SKIN)
    a.frame(-20,-16,4.32,23)
    a.plate('steel',[(-1,-1.09),(-.44,-1.85),(2,-2.16),(3,-1.37),(2.81,.81),(.54,1.64),(-1.17,.61)],0,.56,.086)
    screw(a,1,0,.54,.94,'blue')
    a.wire('blue',[(1,-.8,.36),(4.3,-2.42,.39),(7.16,-2.82,.43),(11.5,-2.27,.44),
          (15.61,-.33,.43),(17.1,.97,.43),(17.33,1.81,.39)],[.72,.61,.45,.4,.33,.31,.187],6)
    a.wire('honed',[(2,-1.29,1),(4,-2.42,.89),(7.16,-2.88,.82),(11.5,-2.27,.78),(15.61,-.33,.73)],[.03,.09,.11,.07,.03],4)
    a.frame(2,-18,4.31,63)
    a.plate('blue',[(0,0),(1.39,-.59),(4.2,-.77),(5.83,-1.69),(5.1,-.19),(1.4,.21),(.16,.32)],0,.72,.09)
    a.done()
