"""Queen Mary instrument rack | mounting iron, lamp box and monitor returns.

Shop dimensions in mm, shader coordinates in metres.
(x,z,d) = right, up and proud of the sheet,
looking from the aisle, relative to CLOCK on the PANEL_Y plane. Mesh data are
in real metres with origins on the part. The two UT assemblies belong to base.

build() is the assembly list. module() / mounting() land the socket around
the existing case. The small finish pieces between mounting() and meter()
in the assembly list come off without touching the shared clock or its cues.
former_badge() and seat_wear() dress the visible seams. meter() includes
the pointer keys and our only light. The lower deck of controls finishes
with patch_leads(). Each return path gives both the PVC centreline and a
frame for its wrap. cable_flex() keys the free spans with two shape keys.
"""
from math import sin, cos, acos, pi, tau, radians, exp, sqrt
from random import Random
import bpy
from mathutils import Vector
import base
import shared
import craft

SEED = 376
MOTION_SEED = 1525
# Counts of identical assemblies follow the lengths of the fitting schedules.
PACKING = ((-1,17.3,.043), (1,-18.,-.076))
GASKET_SPOTS = ((-1,32.6), (1,7.8))
BRUISED_HEADS = (3, 4)
SLOT_DIVISIONS = (4,24,4)  # radiused corner, long side, short side
FLANGE_BOLTS = (-339, -207, -117, -69, 73, 132, 214, 307)
GAINS = ((-44, -152, -42), (6, -152, 34), (54, -152, -9))
FUSES = (-41, -9)
SWITCHES = ((-43, -211, 1), (-8, -211, -1))
RETURNS = ((92,-32, -38,-255), (85,-68, -6,-255))
DIAL_MARKS = 50
CORD_STEPS = 24
TAPE_STEPS = 290
TAPE_TURNS = 3.699
TORN_THREADS = 78
CLOCK_FLECKS = 520
LENS_FLECKS = 208
FELT_ENDS = 1020
DIAL_HALF = radians(57)
DIAL_OUTPUT = .38
BULB_OUTPUT = .72
PRINT_OUTPUT = .13
LAMP_WATTS = .14
AMBER = (1.,.336,.082)
MM = .001
PFX = 'PANEL_'
X0,Y0,Z0 = base.CLOCK
PLANE = base.PANEL_Y
LEFT,RIGHT = [(v-X0)*1000 for v in base.PANEL_X]
BOT,TOP = [(v-Z0)*1000 for v in base.PANEL_Z]
BACK = (PLANE-.17)*1000
CF = (PLANE-Y0)*1000
CW, CD, CH = [s*1000 for s in base.CLOCK_SIZE]
CASE_BACK = CF-CD
SHIELD_Z = 1000*(base.DIGITS[2]-Z0)
SHIELD_D = 1000*(Y0-base.DIGITS[1])
SHIELD_FRONT = SHIELD_D+2.09
SHIELD_REAR = SHIELD_D+1.05
SHIELD_ARCH = .54
SHIELD_GRID = (42,22)
MX,MZ,MD = ((base.METER[0]-X0)*1000,(base.METER[2]-Z0)*1000,(PLANE-base.METER[1])*1000)
COL = None
M = {}
RNG = None


def vtx(x,z,d):
    return (x*MM,-d*MM,z*MM)

def world(x,z,d):
    return (X0+x*MM,PLANE-d*MM,Z0+z*MM)

def put(name,data,at):
    ob = bpy.data.objects.new(PFX+name,data)
    COL.objects.link(ob)
    ob.location = world(*at)
    return ob

def finish(name,color,rough=.42,metal=0.,coat=0.,glow=None):
    ma = M[name] = bpy.data.materials.new(PFX+name)
    ma.use_nodes=True
    p=craft.principled(ma)
    ma.diffuse_color=shared._linear(color)
    for k,val in [('Base Color',ma.diffuse_color),('Roughness',rough),
                  ('Metallic',metal),('Coat Weight',coat),('Coat Roughness',.23)]:
        p.inputs[k].default_value=val
    if glow:
        p.inputs['Emission Color'].default_value=(*glow[0],1.)
        p.inputs['Emission Strength'].default_value=glow[1]
        ma.cycles.emission_sampling='NONE'
    return ma

def tooth(name,scale,depth,strength=.26):
    ma=M[name]
    n=ma.node_tree
    grain=craft._noise(n,scale,2.25)
    bump=n.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=depth*MM
    bump.inputs['Strength'].default_value=strength
    n.links.new(grain.outputs[0],bump.inputs['Height'])
    n.links.new(bump.outputs[0],craft.principled(ma).inputs['Normal'])

def materials():
    for key in ('rack','testlead'):
        M[key]=shared.finish(key,PFX+'QM')
    finish('Stove','#808581',.43,.17,.09)
    finish('Seal','#252328',.76)
    finish('Fibre','#3A3531',.83)
    finish('Screen','#202329',.41,.53)
    finish('Bakelite','#292528',.31,.03,.14)
    finish('Knob','#202327',.40,0.,.11)
    finish('Slate','#717471',.37,.02,.11)
    finish('Jack','#CEC4AC',.36,0.,.13)
    finish('Oxide','#842431',.39,.03,.16)
    finish('Alloy','#BABBB7',.36,.80)
    finish('Blued','#47474A',.34,.73)
    finish('Nickel','#C4C4C1',.26,.89)
    finish('Oil','#1C1918',.51)
    finish('Bronze','#AA8354',.426,.82)
    finish('Print','#201C1B',.62)
    finish('White','#D8D4BE',.61)
    finish('Ghost','#747568',.52,.04)
    finish('Dust','#57524A',.69)
    finish('Dull','#706A64',.49,.52)
    finish('Rub','#908B83',.38,.57)
    finish('Lint','#AFA995',.74)
    p=craft.principled(finish('LensDust','#A9A39B',.38,.06))
    p.inputs['Alpha'].default_value=.34
    finish('EMIT_Dial','#D3B991',.66,glow=(AMBER,DIAL_OUTPUT))
    finish('EMIT_Lenses','#C88146',.23,glow=(AMBER,BULB_OUTPUT))
    finish('Glazing','#F8FEFD',.049)
    p=craft.principled(M['Glazing'])
    p.inputs['Transmission Weight'].default_value=1.
    # Effective reflection of the anti-glare coat.
    p.inputs['IOR'].default_value=1.472
    for i,k in enumerate(('rack','Stove','Screen','Jack','Bakelite','Knob','Seal',
                          'Alloy','Blued','Nickel','testlead','Fibre','Bronze','Slate')):
        craft.vary(M[k],hue=.006 if k=='testlead' else .012,value=.13,rough=.11,scale=55+5*i,seed=SEED+i)
    for k,s,h in [('Stove',1900,.024),('Screen',3100,.013),
                  ('Seal',1780,.06),('Bakelite',1800,.017),('Alloy',2250,.009)]:
        tooth(k,s,h)
    for k in ('Dull','Dust','Rub'):
        ma=M[k]
        n=ma.node_tree
        p=craft.principled(ma)
        fleck=craft._noise(n,4650.,2.72)
        n.links.new(remap(n,fleck.outputs[0],.3,.67,.14,1.),p.inputs['Alpha'])
        n.links.new(remap(n,fleck.outputs[0],.3,.67,.64,.34),p.inputs['Roughness'])
    craft.principled(M['Oil']).inputs['Alpha'].default_value=.29

# A set of machined sections can be one mesh while retaining individual finishes.
class Part:
    def __init__(self):
        self.v=[]
        self.f=[]
        self.mats=[]
        self.indices=[]
        self.smooth=[]

    def face(self,inds,mat,smooth=False):
        if mat not in self.mats: self.mats.append(mat)
        self.indices.append(self.mats.index(mat))
        self.smooth.append(smooth)
        self.f.append(tuple(inds))

    def skin(self,loops,mat,close=False,smooth=True,cap=True):
        """CCW outlines, rear to front. Also accepts a closed section (a lip)."""
        start=len(self.v)
        n=len(loops[0])
        m=len(loops)
        for ring in loops:
            self.v.extend(ring)
        if not close and cap:
            self.face(range(start+n-1,start-1,-1),mat if isinstance(mat,str) else mat[0])
        for i in range(m if close else m-1):
            a=start+n*i
            b=start+n*((i+1)%m)
            mi=mat if isinstance(mat,str) else mat[i]
            sm=smooth if isinstance(smooth,bool) else smooth[i]
            for j in range(n):
                k=(j+1)%n
                self.face((a+j,a+k,b+k,b+j),mi,sm)
        if not close and cap:
            self.face(range(start+(m-1)*n,start+m*n),mat if isinstance(mat,str) else mat[-1])

    def turn(self,x,z,profile,mat,n=40,phase=0.,close=False,smooth=True):
        self.skin([[(x+r*cos(tau*j/n+phase),z+r*sin(tau*j/n+phase),d)
                    for j in range(n)] for d,r in profile],mat,close,smooth)

    def rim(self,x,z,section,mat,n=6):
        self.skin([[(x+u,z+v,d) for u,v in outline(w,h,r,n)] for d,w,h,r in section],mat,True)

    def slab(self,x,z,d0,d1,w,h,r,mat,b=.20,n=5):
        b=min(b,.48*(d1-d0),r*.96)
        steps=[(d0,0),(d1-b,0),(d1-.29*b,.29*b),(d1,b)]
        self.skin([[(x+u,z+v,d) for u,v in outline(w-2*t,h-2*t,r-t,n)] for d,t in steps],mat)

    def stripe(self,points,d,mat):
        a=len(self.v)
        self.v.extend((x,z,d) for x,z in points)
        if sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(points,points[1:]+points[:1]))<0:
            self.face(range(a+len(points)-1,a-1,-1),mat)
        else:
            self.face(range(a,a+len(points)),mat)

    def mark(self,x,z,d,l,w,a,mat):
        u,v=sin(a),cos(a)
        self.stripe([(x+i*l*u+j*w*v,z+i*l*v-j*w*u) for i,j in
                  [(-.5,-.5),(-.5,.5),(.5,.5),(.5,-.5)]],d,mat)

    def make(self,name,x=0,z=0,d=0):
        me=bpy.data.meshes.new(PFX+name)
        me.from_pydata([vtx(*v) for v in self.v],[],self.f)
        for k in self.mats: me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.indices)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        return put(name,me,(x,z,d))

def outline(w,h,r,n=6):
    pts=[]
    for k,(sx,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for j in range(n+1):
            a=(k+j/n)*pi*.5
            pts.append((sx*(w*.5-r)+r*cos(a),sz*(h*.5-r)+r*sin(a)))
    return pts

def label(text,x,z,d,size,mat='Print',lean=0):
    cv=bpy.data.curves.new(PFX+'Legend','FONT')
    cv.body=text
    cv.align_x='CENTER'
    cv.align_y='CENTER'
    cv.size=size*MM
    cv.space_character=1.06
    cv.resolution_u=5
    cv.materials.append(M[mat])
    ob=put('Type',cv,(x,z,d))
    ob.rotation_euler=(pi/2,lean,0.)
    return ob

def scaled(n,vec,scale):
    node=n.nodes.new('ShaderNodeVectorMath')
    node.operation='MULTIPLY'
    n.links.new(vec,node.inputs[0])
    node.inputs[1].default_value=scale
    return node.outputs[0]

def distance(n,vec,origin):
    node=n.nodes.new('ShaderNodeVectorMath')
    node.operation='DISTANCE'
    n.links.new(vec,node.inputs[0])
    node.inputs[1].default_value=origin
    return node.outputs['Value']

def remap(n,a,start,end,lo,hi):
    node=n.nodes.new('ShaderNodeMapRange')
    n.links.new(a,node.inputs[0])
    for k,v in enumerate((start,end,lo,hi),1):
        node.inputs[k].default_value=v
    return node.outputs[0]


class FinishMap:
    """Texture helpers. Lengths in metres, referenced to the part, not world."""
    def __init__(self,key):
        self.n=M[key].node_tree
        self.p=craft.principled(M[key])
        self.co=self.n.nodes.new('ShaderNodeTexCoord').outputs['Object']
        axis=self.n.nodes.new('ShaderNodeSeparateXYZ')
        self.n.links.new(self.co,axis.inputs[0])
        self.x,self.y,self.z=axis.outputs[:3]
    def plus(self,x,y): return craft._math(self.n,'ADD',x,y)
    def times(self,x,y): return craft._math(self.n,'MULTIPLY',x,y)
    def mag(self,x): return craft._math(self.n,'ABSOLUTE',x)
    def near(self,x,y): return craft._math(self.n,'MINIMUM',x,y)
    def far(self,x,y): return craft._math(self.n,'MAXIMUM',x,y)
    def lerp(self,u,a,b,c,d): return remap(self.n,u,a,b,c,d)
    def send(self,s,v): self.n.links.new(v,self.p.inputs[s])
    def current(self,s): return craft._source(self.n,self.p.inputs[s],'RGBA' if s=='Base Color' else 'VALUE')
    def noise(self,freq,octaves=2.4,aspect=None):
        uv=self.co if not aspect else scaled(self.n,self.co,aspect)
        return craft._noise(self.n,freq,octaves,coords=uv).outputs[0]
    def mix(self,u,a,b):
        return craft._mix_color(self.n,u,*[shared._linear(c) if isinstance(c,str) else c for c in (a,b)])
    def rad(self,x,z,k=1):
        return distance(self.n,scaled(self.n,self.co,(1,0,k)),(x*MM,0,z*MM*k))
    def height(self,value,mm,strength):
        b=self.n.nodes.new('ShaderNodeBump')
        b.inputs['Distance'].default_value=mm*MM
        b.inputs['Strength'].default_value=strength
        self.n.links.new(value,b.inputs['Height'])
        self.send('Normal',b.outputs[0])
    def blend(self,a,b,f):
        return self.plus(self.times(a,1-f),self.times(b,f))

def arc_strip(a,x,z,r,width,a0,a1,d,mat,n=40):
    start=len(a.v)
    for i in range(n+1):
        ang=a0+(a1-a0)*i/n
        for ri in (r-.5*width,r+.5*width):
            a.v.append((x+ri*sin(ang),z+ri*cos(ang),d))
        if i:
            j=start+2*i
            inds=(j-2,j,j+1,j-1)
            a.face(inds if a1>a0 else inds[::-1],mat)

def flake(a,rng,x,z,d,length,width,angle,mat,n=7):
    # A thin discontinuous scar with tapered ends.
    p,q=[],[]
    ca,sa=cos(angle),sin(angle)
    for i in range(n+1):
        u=i/n
        s=(u-.5)*length
        t=width*rng.uniform(-.19,.19)
        w=width*(.065+sin(u*pi)**.6*rng.uniform(.21,.69))
        for pts,v in ((p,t-w),(q,t+w)):
            pts.append((x+ca*s-sa*v,z+sa*s+ca*v))
    a.stripe(p+q[::-1],d,mat)

# ---- Sheetwork and side rails ------------------------------------------------
def module():
    cx,cz=(RIGHT+LEFT)/2,(TOP+BOT)/2
    w,h=RIGHT-LEFT,TOP-BOT
    a=Part()
    a.slab(cx,cz,BACK,-3.1,w-5,h-5,4,'rack',1.3)
    a.slab(cx,cz,-5,CASE_BACK-.2,w-5.4,h-2,2.1,'Blued',.43)
    a.make('Rack')
    # Punched window behind the raised clock socket. Generous radii on the
    # outside corners. Outer seam falls into shadow behind the flanges.
    a=Part()
    w,h=w-34,h-2.4
    section=[(-2.5,w-.6,h-.6,1.39),(-2.24,w,h,1.72),(-.73,w,h,1.72),
             (-.37,w-.21,h-.21,1.62),(-.09,w-.56,h-.56,1.43),
             (0.,w-1.34,h-1.34,1.),(0.,w-2.12,h-2.12,.84)]
    outer=[[(x+cx,z+cz,d) for x,z in outline(u,v,r,8)] for d,u,v,r in section]
    inner=[[(x,z,d) for x,z in outline(u,u,r,8)] for d,u,r in
           [(0.,113.82,2.74),(-.22,113.12,2.3),(-2.5,113.12,2.3)]]
    a.skin(outer+inner,'Stove',close=True,smooth=[True]*6+[False,True,True,False])
    a.make('Plate')
    # Brake folds. The outer legs form a channel and return into the rack.
    for sign,xx in ((1,LEFT+.03),(-1,RIGHT-.03)):
        a=Part()
        profile=[(.08,-28.),(.08,-16.),(.08,-2.14),(.12,-1.26),(.31,-.38),(.83,.49),
            (1.68,1.07),(2.51,1.33),(3.32,1.35),(15.11,1.35),(15.68,1.18),(15.88,.85),
            (15.88,-.28),(15.64,-.6),(15.1,-.77),(3.43,-.77),(2.65,-.92),
            (2.21,-1.44),(2.11,-2.26),(2.11,-27.89)]
        a.skin([[(sign*x,z,d) for x,d in (profile if sign>0 else profile[::-1])]
                    for z in (-h/2-.61,h/2+.61)],'rack')
        a.slab(8*sign,0,-6.1,-.58,13.2,h-.27,1.,'Blued',.14)
        a.make('Cheek',xx,cz)
    sheet_wear()

def sheet_wear():
    a=Part()
    rng=Random(SEED+426)
    for sign,xx in ((1,LEFT+.03),(-1,RIGHT-.03)):
        for i in range(105):
            z=rng.choice(FLANGE_BOLTS)+rng.gauss(0,12.5)
            if not BOT+3<z<TOP-3: continue
            x=xx+sign*rng.choice([rng.uniform(2.44,3.02),rng.uniform(14.63,15.31)])
            flake(a,rng,x,z,1.379,rng.uniform(.12,2.91),rng.uniform(.051,.28),
                  rng.gauss(pi/2,.046),rng.choice(['Alloy','Dull','Rub','Dust']))
        for i in range(80):
            z=rng.uniform(BOT+4.,TOP-4.)
            x=xx+sign*rng.uniform(17.63,18.72)
            flake(a,rng,x,z,.065,rng.uniform(.24,2.55),rng.uniform(.038,.32),
                  rng.gauss(pi/2,.1),rng.choice(['Alloy','Dull','Rub','Dust']))
        for i in range(55):
            x=sign*(68.56+rng.expovariate(.86))
            z=rng.uniform(-63.,63.)
            flake(a,rng,x,z,.021,rng.uniform(.068,.98),rng.uniform(.062,.28),
                  rng.gauss(pi/2,.57),rng.choice(['Dull','Rub','Ghost','Alloy']))
    # Short scribe lines where a tool slipped while the face was off.
    for x,z,ang in ((-49.,82.,.17),(73.,-58.,-.76),(-76.,-52.,-.23),
                    (-27.,-102.,.03),(49.,-248.,-.82),(-76.,219.,1.38)):
        for i in range(4):
            flake(a,rng,x+.27*i,z+1.1*rng.gauss(0,.25),.052,
                  rng.uniform(1.5,8.),rng.uniform(.051,.143),ang+rng.gauss(0,.062),
                  rng.choice(['Dust','Alloy','Dull']))
    a.make('RailWear')

def slotted_head(a,x,z,d,angle,mat,n=18,chipped=False,scale=1.,rng=None):
    """Pan head with a slot milled through the crown and two bruised lips."""
    rng=rng or RNG
    start=len(a.v)
    c,s=cos(angle),sin(angle)
    def at(u,v):
        return (x+u*c-v*s,z+u*s+v*c)
    a.turn(x,z,[(d-.22,4.01),(d+.18,4.06),(d+.66,4.06)],mat,2*n)
    a.turn(x,z,[(d+.633,4.03),(d+.697,4.01)],'Screen',2*n)
    for sign in (-1,1):
        rows=[]
        profile=((.65,4.05,.531),(1.08,4.,.531),(1.44,3.8,.53),
                 (1.76,3.51,.555),(1.87,3.25,.65),(1.91,3.09,.77))
        for j,(h,r,slot) in enumerate(profile):
            side=sign
            theta=pi/2-acos(slot/r)
            row=[]
            for i in range(n+1):
                t=theta+(pi-2.*theta)*i/n
                row.append((*at(r*side*cos(t),r*side*sin(t)),d+h))
            if chipped:
                # A blade twisted out near one end of each side of the slot.
                for i in range(1,10):
                    u=i/10*2-1
                    r0=sqrt(r*r-slot*slot)
                    bite=max(0,(j-1.)*.36)*exp(-((u-.55)/.209)**2)*.49
                    row.append((*at(side*u*r0,side*(slot+bite)),d+h-bite*.24))
            rows.append(row)
        a.skin(rows,mat,smooth=True)
        for j in range(17 if chipped else 6):
            u=rng.uniform(1.18,2.65)
            v=rng.uniform(.76,1.31) if not chipped else rng.uniform(.81,1.52)
            xx,zz=at(u*sign,v*sign)
            flake(a,rng,xx,zz,d+1.938,rng.uniform(.039,.56),rng.uniform(.05,.26),
                  angle+rng.gauss(.09,.29),rng.choice(['Dull','Nickel','Rub','Blued']),4)
    if scale!=1.:
        for i in range(start,len(a.v)):
            u,v,q=a.v[i]
            a.v[i]=(x+scale*(u-x),z+scale*(v-z),d+scale*(q-d))

def fasteners():
    a=Part()
    for side,x in enumerate((LEFT+8,RIGHT-8)):
        for i,z in enumerate(FLANGE_BOLTS):
            chipped=(not side and i in BRUISED_HEADS)
            xx=x+RNG.uniform(-.34,.34)
            zz=z+RNG.uniform(-.63,.63)
            t=RNG.uniform(0,pi)
            a.turn(xx,zz,[(1.29,5.67),(1.57,5.67),(1.78,5.29)],'Seal',36)
            a.turn(xx,zz,[(1.62,5.24),(1.91,5.26),(2.12,5.07),
                        (2.12,4.32),(2.,4.07),(1.62,4.01)],'Blued',36,close=True)
            slotted_head(a,xx,zz,1.91,t,'Nickel' if i==6 and side else 'Alloy',chipped=chipped)
            for j in range(23):
                q=RNG.uniform(-pi,pi)
                r=RNG.uniform(5.6,6.7)
                flake(a,RNG,xx+r*sin(q),zz+r*cos(q),1.381,RNG.uniform(.14,1.32),
                      RNG.uniform(.07,.25),-q,RNG.choice(['Dust','Dull','Alloy','Rub']),4)
            for j in range(5):
                q=RNG.uniform(-pi,pi)
                arc_strip(a,xx,zz,RNG.uniform(6.,7.11),RNG.uniform(.08,.21),q,q+RNG.uniform(.15,.75),
                          1.383,RNG.choice(['Alloy','Dull','Rub']),7)
    a.make('Retainers')


# ---- Marks left by the first installation ------------------------------------
# The display was mounted lower than the trial badge. Two empty nutplates,
# a small trapped scrap of backing, and a clean patch remain above its lip.
EYES=((-56.4,88.1),(-5.3,87.6))

def sheet_finish():
    # Orange peel in the sprayed film, smoother along the arc swept by a hand.
    # Grime collects where a cloth can't reach round the lip of the socket.
    s=FinishMap('Stove')
    sm=s.noise(62,3.1,(.83,1,1.32))
    daub=s.noise(317,3.4)
    grain=s.noise(1550,2.2)
    grains=s.blend(daub,grain,.81)
    field=s.blend(sm,grains,.47)
    fret=s.lerp(s.blend(daub,sm,.61),.25,.74,-.0019,.0024)
    edge=s.plus(s.far(s.mag(s.x),s.mag(s.z)),fret)
    dust=s.lerp(edge,.068,.075,.59,0)
    holes=s.near(*(s.rad(*pos) for pos in EYES))
    pressure=s.lerp(s.plus(holes,fret),.0038,.009,.43,0.)
    dirty=s.far(dust,pressure)
    # Patches wiped clean when the chassis was changed, pot and socket halos.
    hand=s.lerp(s.plus(s.rad(8,-167,.97),fret),.051,.100,.41,0.)
    jack=s.lerp(s.plus(s.rad(89,-49,.61),fret),.007,.028,.49,0)
    polish=s.times(s.far(jack,hand),s.lerp(sm,.27,.71,.39,1.))
    # Delicate rectangular fade behind the missing badge. No extra legend.
    u=s.plus(s.x,.03085)
    v=s.plus(s.plus(s.z,-.08785),s.times(u,.00978))
    side=s.plus(s.mag(u),-.0315)
    top=s.plus(s.mag(v),-.00715)
    border=s.plus(s.far(side,top),s.times(.18,fret))
    clean=s.lerp(border,-.00068,.0003,.49,0)
    dirty=s.far(dirty,s.lerp(s.mag(border),.00005,.0016,.27,0.))
    tone=s.mix(s.lerp(field,.302,.703,0.,1.),'#717672','#91948F')
    tone=s.mix(clean,tone,'#90928B')
    tone=s.mix(s.far(dirty,polish),tone,'#443F36')
    s.send('Base Color',tone)
    rough=s.plus(s.lerp(field,.29,.68,.58,.29),s.times(.25,dirty))
    s.send('Roughness',s.plus(rough,s.times(-.29,polish)))
    s.height(grains,.102,.51)
    s=FinishMap('rack')
    grain=s.noise(1150,2.2)
    scuff=s.noise(238,3.1,(1.8,1,.64))
    s.send('Base Color',s.mix(s.lerp(scuff,.33,.67,.27,0.),s.current('Base Color'),'#595950'))
    s.height(s.blend(scuff,grain,.73),.083,.51)

def former_badge():
    # Two spent clinch nuts. Dark bottom to the blind bore, concentric taps
    # and different amounts of exposed zinc round their pressed-in rims.
    rng=Random(SEED+1857)
    ma=finish('Zinc','#938B78',.386,.62)
    craft.vary(ma,hue=.006,value=.23,rough=.14,scale=375,seed=18)
    finish('Primer','#5A5144',.61,.08)
    finish('Graphite','#494944',.43,.25)
    a=Part()
    for j,(x,z) in enumerate(EYES):
        a.turn(x,z,[(-.15,1.62),(.053,1.59)],'Seal',32)
        a.turn(x,z,[(-.1,3.04),(.18,3.07),(.49,2.71),(.59,2.49),(.55,2.13),
                    (.42,1.91),(.31,1.73),(.17,1.66),(.1,1.74),(.068,1.62),(-.08,1.57)],
               ['Primer','Dull','Zinc' if j else 'Rub','Dull','Alloy','Blued','Screen',
                'Blued','Screen','Screen','Screen'],42,close=True)
        # Half rings from split washers, chip out to primer, then to alloy.
        for k in range(8):
            t=rng.uniform(.33,3.25)*(-1 if j else 1)
            arc_strip(a,x,z,rng.uniform(3.02,4.12),rng.uniform(.063,.29),t,
                      t+rng.uniform(.16,1.02),.036+.004*k,rng.choice(['Dull','Zinc','Primer']),9)
        for i in range(31):
            q=rng.gauss(2.31-j*3.9,.68)
            r=rng.uniform(2.89,4.15)
            flake(a,rng,x+r*sin(q),z+r*cos(q),.083,rng.uniform(.21,1.57),
                  rng.uniform(.048,.52),-q,rng.choice(['Alloy','Rub','Dust','Dull','Primer']))
        for q in (2.31-j*3.9,3.43-j*4.4):
            flake(a,rng,x+2.48*sin(q),z+2.48*cos(q),.602,.84,.15,-q,'Alloy')
    # Half-erased chinagraph stroke. It follows the lifted edge at one end.
    for i in range(6):
        u=rng.uniform(-.71,2.2)
        flake(a,rng,1.56+u,87.93+.47*u+rng.uniform(-.28,.28),.058,
              rng.uniform(.88,5.5),rng.uniform(.08,.34),.48,'Graphite')
    # Chips concentrated on the two working screws and the folded seam.
    for j,(x,z) in enumerate(((-87.9,72.84),(-87.83,-68.8))):
        for k in range(7):
            ang=rng.gauss(1.42 if j else -.52,1.16)
            d=6.16+rng.uniform(-.33,.56)
            cx=x+d*sin(ang)
            cz=z+d*cos(ang)
            l=rng.uniform(.59,2.96)
            w=rng.uniform(.29,.74)
            if cx<-93.22 or cx>-81.71: continue
            flake(a,rng,cx,cz,1.411,l,w,-ang,'Primer')
            if k%3:
                flake(a,rng,cx+.025,cz-.066,1.439,l*.69,w*.72,-ang,'Alloy')
    for i in range(16):
        x,z=-78.1+rng.uniform(.1,.72),rng.gauss(rng.choice([73.,84.,-61.,39.]),5.7)
        length=rng.uniform(.81,3.4)
        width=rng.uniform(.21,.85)
        flake(a,rng,x,z,.058,length,width,1.62,'Primer')
        flake(a,rng,x,z,.077,length*.82,width*.54,1.59,rng.choice(['Alloy','Rub']))
    # Broken scribe at the top edge, almost wiped away at centre.
    for i in range(65):
        x=rng.gauss(rng.choice([-47.,-41.,4.,40.]),6.7)
        z=68.8+rng.expovariate(.68)
        flake(a,rng,x,z,.042,rng.uniform(.15,2.14),rng.uniform(.05,.45),
              rng.gauss(.034,.29),rng.choice(['Dust','Alloy','Dull','Primer']))
    a.make('Nutplates')
    # A shred of old indexing tape, ripped across the fibres. Most of the
    # face is still blank. A short turned-up corner casts a real penumbra.
    finish('OldTape','#AB9774',.64)
    s=FinishMap('OldTape')
    pulp=s.blend(s.noise(430,3.,(.59,1,2.)),s.noise(2400),.49)
    s.send('Base Color',s.mix(s.lerp(pulp,.30,.69,.0,1.),'#6C604C','#9B8C75'))
    s.height(pulp,.081,.34)
    a=Part()
    nx,nz=22,29
    for j in range(nz+1):
        v=j/nz
        z=9.3*(v-.5)
        left=-12.-.026*z*z+.3*sin(2.*z)+rng.uniform(-.3,.42)
        right=7.9+.78*z+.37*cos(z*2.4)+rng.uniform(-.39,.49)-2.*exp(-((z-2.8)/.46)**2)
        for i in range(nx+1):
            u=i/nx
            x=left+(right-left)*u
            lift=max(0,x-.43*z-5.1)
            d=.164+.018*sin(3*x+v)+.031*cos(.74*x-2*v)+lift**2*.089
            a.v.append((x-.016*lift**2,z+rng.uniform(-.051,.045),d))
            k=len(a.v)-1
            if i and j:
                a.face((k-nx-2,k-nx-1,k,k-1),'OldTape',True)
    # Rolled tear and thickness along both edges.
    ids=[*range(nx)]+[j*(nx+1)+nx for j in range(nz)]+[(nx+1)*(nz+1)-1-j for j in range(nx)]+[(nz-j)*(nx+1) for j in range(nz)]
    offset=len(a.v)
    for k,(x,z,d) in enumerate(a.v[:offset]):
        a.v.append((x+.025,z,d-.158))
        if k>nx and k%(nx+1):
            i=offset+k
            a.face((i-1,i,i-nx-1,i-nx-2),'OldTape',True)
    for i,k in enumerate(ids):
        m=ids[(i+1)%len(ids)]
        a.face((k,offset+k,offset+m,m),'Lint')
    for i in range(51):
        x=rng.uniform(3.,14.)
        z=rng.uniform(-4.77,4.62)
        flake(a,rng,x,z,.05,rng.uniform(.16,1.58),rng.uniform(.085,.52),
              rng.gauss(.41,.18),rng.choice(['OldTape','Dull','Dust']))
    a.make('TornBacking',-35.1,87.4).rotation_euler.y=.041


def seat_wear():
    """Paint lost from laying the clock face down on a workbench. A few deeper pits
    on the two corners a technician actually takes hold of. Work in mm.
    """
    rng=Random(SEED+113)
    finish('Undercoat','#575350',.47,.24)
    finish('Pewter','#ABA99F',.36,.60)
    finish('FeltLint','#8E8877',.78)
    s=FinishMap('Pewter')
    stipple=s.blend(s.noise(739),s.noise(2672),.39)
    s.send('Base Color',s.mix(s.lerp(stipple,.3,.72,0.,1.),'#514E49','#D7D2C5'))
    s.send('Roughness',s.lerp(stipple,.35,.64,.58,.25))
    s.height(stipple,.047,.38)
    # The wide steel carrier at the back, and the sharp front edge of the
    # actual UT plate. Short bites close to the screws, longer rubbed areas.
    a=Part()
    # Follow the machined shoulders of the seat. At steep camera angles
    # the difference between a chip and a mark out in space can be .25 mm.
    def shoulder(r,section):
        if r<=section[0][0]: return section[0][1]
        for (u,h),(v,g) in zip(section,section[1:]):
            if r<=v: return h+(g-h)*(r-u)/(v-u)
        return section[-1][1]
    base_lip=((64.4,4.),(66.5,3.5),(67.5,2.6),(67.75,2.))
    bevel=((61.5,29.3),(62.75,28.),(63.,26.))
    def bed(a,index,d):
        for k in range(index,len(a.v)):
            x,z,h=a.v[k]
            r=max(abs(x),abs(z))
            level=h-d
            if d<4.:
                h=shoulder(r,base_lip)+.042+level
            elif 28.<d<29.:
                h=shoulder(r,bevel)+.057+level
            elif d>35.:
                u=min(.795,max(0.,r-57.1))
                h=CF-.9+sqrt(.81-u*u)+.085+level
            a.v[k]=x,z,h
    def cuts(ax,x,z,d,L,n,angle=0.,size=1.):
        start=len(a.v)
        for i in range(n):
            t=rng.gauss(0,.46)
            l=rng.uniform(.15,min(L*.54,3.91))*(1-.34*min(abs(t),1))
            w=rng.uniform(.047,.52)*size
            bend=rng.gauss(0,.26)*size
            step=max(-1.06,min(1.06,t))*L
            u,v=(x+step,z+bend) if ax else (x+bend,z+step)
            ang=(0 if ax else pi*.5)+angle+rng.gauss(0,.144)
            flake(a,rng,u,v,d,l,w,ang,rng.choice(['Undercoat','Pewter','Undercoat','Dust']))
            if i%3==1:
                flake(a,rng,u-.064,v,d+.014,l*.71,w*.6,ang+.046,'Pewter')
        bed(a,start,d)
    for side in (-1,1):
        cuts(True,side*46.,side*56.69,CF+.079,7.8,18,size=.79)
        cuts(False,side*56.69,side*42.,CF+.079,6.2,12,size=.7)
        cuts(True,side*36.,side*62.22,28.81,12.,19)
        cuts(False,side*62.12,-31.*side,28.86,7.8,20)
        cuts(True,-side*42.5,side*66.67,3.63,14.6,12)
        cuts(False,side*66.8,side*43.5,3.61,13.7,15)
    # Dust collects in two parallel ledges. The rolled rim is cleaner
    # along the centre where the glass is sometimes wiped with a sleeve.
    for j in range(204):
        x=rng.uniform(-50.45,50.5)
        if j%5 in (0,1):
            x=max(-50.4,min(50.4,rng.gauss(rng.choice((-48.,-41.,-18.,30.,43.)),2.23)))
        if j%3==0:
            z,d=SHIELD_Z+11.77-min(.91,rng.expovariate(3.5)),CF+4.598
        elif j%3==1:
            z,d=SHIELD_Z-11.64+min(.81,rng.expovariate(4.41)),CF+4.599
        else:
            z,d=32.57+rng.expovariate(2.5),CF+.088
        L=min(.99,.072+rng.expovariate(4.85))
        if abs(x)<19 and rng.random()<.71: continue
        flake(a,rng,x,z,d,L,rng.uniform(.042,.147),rng.gauss(0,.48),
              rng.choice(['Dust','FeltLint','Dull','Undercoat']),4)
    # Little flakes from the edge of the bakelite dial frame.
    for sign in (-1.,1.):
        cuts(True,MX+sign*51.,MZ+sign*38.37,MD+13.34,8.,15,size=1.26)
        cuts(False,MX+sign*65.1,MZ-sign*24.3,MD+13.34,9.4,18,size=1.34)
    a.make('RebateWear')

def pot_edges():
    a=Part()
    rng=Random(SEED+319)
    # Lobes of polished phenolic on the ridges, broken up by handling.
    # Conform to the original tapered flutes in shared.ut_clock.
    finish('WornKnurl','#535250',.264,.26,.19)
    finish('OldBlack','#3D3A39',.41,.21,.08)
    for i in range(40):
        t=tau*i/40.
        if .83<t<1.19: continue
        x0=rng.uniform(5.7,12.1)
        x1=rng.uniform(13.31,14.08)
        v=[]
        for j in range(6):
            u=j/5
            d=x0*(1.-u)+x1*u
            radius=10.-.60*(d-3)/11.
            width=rng.uniform(.35,.79)*(.42+.56*sin(u*pi)**.49)
            row=[]
            for k in range(-2,3):
                theta=t+width*k*.5
                row.append((radius*cos(t)+.428*cos(theta),radius*sin(t)+.428*sin(theta),d))
            v.append(row)
        mat=rng.choice(['WornKnurl','OldBlack','OldBlack','WornKnurl','Knob'])
        start=len(a.v)
        for row in v: a.v.extend(row)
        for j in range(5):
            for k in range(4):
                b=start+j*5+k
                a.face((b,b+1,b+6,b+5),mat,True)
    # Three long shallow scores share the spindle centre. Short polished
    # crescent on the right, narrower and fainter on the opposite side.
    for side,centre,span in [(1,1.18,.63),(-1,-1.41,.49)]:
        for k in range(16):
            start=centre+rng.uniform(-span,.83*span)
            r=rng.gauss(16.76 if side==1 else 14.69,.65)
            arc_strip(a,0,0,r,rng.uniform(.062,.26),start,start+rng.uniform(.04,.49),
                      .083+.002*k,rng.choice(['Dust','Undercoat','Rub','Dull']),10)
    for k,r in enumerate((17.27,17.54,15.7)):
        arc_strip(a,0,0,r,[.126,.063,.107][k],1.003,1.63-.064*k,.13,
                  ['Undercoat','Dull','Dust'][k],24)
    # Dark voids at the tips where the two silk-screen signs have worn off.
    for sign in (-1.,1.):
        for j in range(11):
            flake(a,rng,sign*17.+rng.gauss(.52,.44),rng.gauss(-11.,.33),.173,
                  rng.uniform(.061,.43),rng.uniform(.075,.19),rng.gauss(-.31,.43),'Knob',5)
    # Close the dropped collet into the smooth insert. A few short shiny
    # arcs survive on its rim where the crimping die bore hardest.
    for k in range(11):
        t=rng.uniform(-2.7,.46)
        arc_strip(a,0.,0.,rng.uniform(7.86,8.02),rng.uniform(.054,.167),
                  t,t+rng.uniform(.033,.26),16.086,rng.choice(['Undercoat','Dull','Rub']),7)
    for j in range(28):
        x,z=rng.gauss(-2.9,.99),rng.gauss(.3,1.21)
        flake(a,rng,x,z,15.968,rng.uniform(.11,.66),rng.uniform(.037,.124),
              rng.gauss(-1.1,.37),rng.choice(['Undercoat','Dull','Screen']),4)
    # The two tabs of the dished washer. The other side is in shadow under
    # the skirt of the knob. Stay short of the white printed scale.
    for angle in (-.58,2.2):
        arc_strip(a,0.,0.,12.08,.35,angle,angle+.058,1.74,'Knob',7)
        arc_strip(a,0.,0.,12.07,.27,angle-.025,angle,1.75,'Zinc',4)
    a.make('HandPolish',0.,-23.,CF)


def inspection_lacquer():
    """Dried instrument seal, run down from one lip of the nickel screw.
    A meniscus across the spring washer with a break at the shoulder.
    """
    rng=Random(SEED+222)
    finish('Lac','#943A29',.374,.09,.17)
    s=FinishMap('Lac')
    n=s.noise(1420.,2.4)
    s.send('Base Color',s.mix(s.lerp(n,.3,.71,0.,1.),'#451B19','#893925'))
    s.height(n,.049,.37)
    # Centre, substrate height, width and crown of the brush stroke.
    path=[(1.04,2.235,.09,.016),(1.21,2.232,.31,.058),(1.48,2.209,.56,.11),
          (1.86,2.183,.62,.098),(2.38,2.127,.59,.09),(2.65,2.098,.55,.093),
          (2.84,2.004,.54,.14),(2.976,1.86,.49,.156),(3.06,1.67,.45,.17),
          (3.18,1.27,.36,.17),(3.38,.839,.43,.204),(3.61,.687,.47,.238),
          (3.78,.72,.51,.185),(3.91,.78,.53,.136),(4.23,.734,.53,.13),
          (4.42,.652,.5,.115),(4.51,.482,.47,.098),(4.68,.256,.48,.113),
          (4.87,.153,.45,.099),(5.16,.142,.31,.083),(5.58,.147,.11,.046)]
    a=Part()
    angle=3.83
    for j,(r,d,w,h) in enumerate(path):
        mid=.11*sin(r*2.33)
        w=w*.82+rng.uniform(-.069,.064)
        for i in range(9):
            u=i*.25-1.
            t=mid+w*u+rng.uniform(-.043,.043)*abs(u)**2
            if j in (9,10): t+=.096*sin(i*.73)
            z=d+.81*h*(1.-u*u)+rng.uniform(-.018,.017)-.118*(abs(u)**4)
            a.v.append((r*cos(angle)-t*sin(angle),r*sin(angle)+t*cos(angle),z))
            k=len(a.v)-1
            if i and j and not (j==10 and i in (1,2,5,6,7,8)):
                a.face((k-10,k-1,k,k-9),'Lac',True)
    for j in range(9):
        flake(a,rng,rng.uniform(-4.71,-3.6),rng.uniform(-3.78,-3.3),.19,
              rng.uniform(.13,.41),rng.uniform(.043,.15),angle+.14,'Lac',5)
    a.make('SetPaint',51.,51.,CF)


# ---- Details which meet the shared UT assembly ------------------------------
def lacquer_marks():
    """Wear that belongs to this mount. Keep the shared plate and type intact."""
    rng=Random(SEED+64)
    a=Part()
    # A bare, thumb-wide crescent from sliding the chassis into the shoe.
    # Abrasion only on the high spot. Follow with two lighter parallel trails.
    for sign,cz,length,amplitude in ((-1,4.6,21,1.38),(1,29.,9.,.71),(-1,-29.,6.,.49)):
        for pass_i in range(4):
            v=.0
            while v<.98:
                reach=rng.uniform(.025,.205)
                t=min(v+.5*reach,1.)
                u=2*t-1
                edge=56.91-amplitude*(.62*(1-u*u)+pass_i*.16)
                width=amplitude*max(.028,(1.-u*u))*(.64,.37,.15,.08)[pass_i]
                if rng.random()>.24:
                    flake(a,rng,sign*edge,cz+length*(t-.5),CF+.054+.008*pass_i,
                          reach*length*1.14,width,pi*.5-sign*.14*u,
                          rng.choice(['Alloy','Undercoat','Pewter','Pewter','Undercoat']))
                v+=reach
        for i in range(int(2.5*length)):
            u=rng.uniform(-1,1)
            x=sign*(56.86-.52*(1-u*u)-rng.uniform(-.3,1.12))
            flake(a,rng,x,cz+u*length*.57,CF+.086,rng.uniform(.07,.72),
                  rng.uniform(.031,.146),rng.uniform(1.15,2.),rng.choice(['Rub','Dull','Dust']))
    # Crescent of polish around the knob, rubbed raw only where it is adjusted.
    for i in range(22):
        t=rng.choice((1.4,-1.26))+rng.gauss(0,.27)
        r=rng.uniform(12.15,17.7)
        arc_strip(a,0,-23,r,rng.uniform(.02,.095),t,t+rng.uniform(.03,.39),
                  CF+.068,rng.choice(['Rub','Dust','Dust','Dust','Dull']),14)
    # A few traces of a slipped screwdriver blade.
    for x,z,angle,L in ((-51,51,-1.89,3.4),(51,-51,1.98,4.),(-51,-51,.14,5.2),
                          (51,51,-.8,1.15)):
        for j in range(3):
            l=rng.uniform(.25,L)
            w=rng.uniform(.023,.1)*(1.6 if j==0 else 1.)
            r=rng.uniform(4.42,4.79)+l*.42
            t=angle+rng.uniform(-.12,.12)
            flake(a,rng,x+cos(t)*r,z+sin(t)*r,CF+.07,l,w,t,
                  rng.choice(['Alloy','Dull','Dust']))
    # The two vertical edges of the filter catch the case on removal.
    for sign in (-1,1):
        for i in range(13):
            z=rng.uniform(10.1,27.3)
            flake(a,rng,sign*rng.uniform(51.25,52.0),z,CF+4.582,
                  rng.uniform(.05,.76),rng.uniform(.025,.102),1.55,rng.choice(['Dull','Rub','Dust']))
    # Dust catches just above the rolled lip and under the knob. Avoid a
    # regular distribution of bright 'stars' on the otherwise clean enamel.
    for i in range(CLOCK_FLECKS):
        if i<.4*CLOCK_FLECKS:
            x,z=rng.uniform(-52.,52.),32.4+min(6.,rng.expovariate(1.7))
        elif i<.66*CLOCK_FLECKS:
            x=rng.uniform(-56.97,56.97)
            z=rng.uniform(-56.,56.)
        else:
            x,z=rng.uniform(-50.,50.),5.2-min(5.,rng.expovariate(.78))
        if abs(x)<54 and 5.61<z<32.4: continue
        if abs(z-36.)<2. and abs(x)<40.: continue
        size=.03+min(.19,rng.expovariate(27))
        flake(a,rng,x,z,CF+.055,size*rng.uniform(1,2.6),size,rng.uniform(-1,1),
              rng.choice(['Lint','Dust','Dust','Dull','Dull']),3)
    for x,z,ang in ((-37.2,33.4,.07),(43.,-7,.45),(31,48,-.55),(-42,-32,-.87),
                    (49.,31,.08),(-36.6,5.,-.03),(-54,41.,.72)):
        flake(a,rng,x,z,CF+.057,rng.uniform(1.6,7.),rng.uniform(.042,.077),
              ang,rng.choice(['Dust','Dull']))
    a.make('BenchWear')

def slot_facing(a,xx,zz,theta,rng):
    """Finish the shoulder of the existing UT screw down to its 4.4 x .8 slot.
    The original dark bottom is exposed. A driver has opened up the lip on
    opposite sides, more on the forward top corner than the other three.
    """
    nc,nl,ns=SLOT_DIVISIONS
    width=4.24
    height=.72
    # Concentric rounded rectangles, with enough steps on the straight
    # portions for the driver marks. Fan the shoulder out into the crown.
    def opening(expand):
        path=outline(width+2*expand,height+2*expand,.113+expand,nc)
        ring=[]
        for k,(x,y) in enumerate(path):
            nx,ny=path[(k+1)%len(path)]
            steps=1 if (k+1)%(nc+1) else (nl if abs(nx-x)>1 else ns)
            ring.extend((x+(nx-x)*j/steps,y+(ny-y)*j/steps) for j in range(steps))
        return ring
    c,s=cos(theta),sin(theta)
    def at(x,y,d):
        return (xx+c*x-s*y,zz+s*x+c*y,d)
    def top(r): return 2.245-.025*r*r
    depth=.37 if xx*zz<0 else rng.uniform(.058,.17)
    strike=rng.uniform(1.43,1.72)
    loop=[]
    for expand,d,wear in ((0,1.72,0),(.003,1.874,.04),(.021,1.992,.25),
                           (.052,2.11,.76),(.104,2.203,1.),(.176,2.245,.78)):
        row=[]
        for u,v in opening(expand):
            dimple=depth*wear*exp(-((u-(strike if v>0 else -strike))/.248)**2)
            v+=dimple if v>0 else -dimple
            row.append((u,v,d-min(.025*(u*u+v*v),max(0,d-1.91))-.34*dimple))
        loop.append(row)
    n=len(loop[-1])
    angles=[tau*(i+.5*ns)/n for i in range(n)]
    for t in (.18,.49,.83,1.):
        row=[]
        for (u,v,_),phi in zip(loop[5],angles):
            x=u*(1-t)+t*2.68*cos(phi)
            y=v*(1-t)+t*2.68*sin(phi)
            row.append((x,y,top(sqrt(x*x+y*y))))
        loop.append(row)
    for d,r in ((1.987,2.845),(1.829,2.966),(1.648,3.026),(1.44,3.029)):
        loop.append([(r*cos(phi),r*sin(phi),d) for phi in angles])
    # Fold back inside the metal. Only the outer side of this relief shows.
    # A later plated screw at top right, the lower one has gone dull.
    cap='Driver' if xx<0 else ('Nickel' if zz>0 else 'Zinc')
    a.skin([[at(*p) for p in row] for row in reversed(loop)],
           ['Alloy']*3+[cap]*5+['Nickel']*2+['Driver','Blued','Screen','Screen'],close=True)
    # A few milling scratches catching on the high, flat part of the crown.
    for i in range(18):
        phi=rng.uniform(-pi,pi)
        r=rng.uniform(1.18,2.59)
        if abs(r*sin(phi))<.96: continue
        arc_strip(a,xx,zz,r,rng.uniform(.022,.066),pi/2-theta-phi,
                  pi/2-theta-phi+rng.uniform(.036,.28),top(r)+.018,
                  rng.choice(['Nickel','Dull','Alloy']),6)
    for sign in (-1,1):
        for i in range(13):
            u=sign*rng.gauss(strike,.153)
            v=sign*rng.uniform(.48,.85)
            x,z,d=at(u,v,top(sqrt(u*u+v*v)))
            flake(a,rng,x,z,d+.018,rng.uniform(.08,.385),rng.uniform(.028,.114),
                  theta+rng.gauss(.63,.48),rng.choice(['Dull','Rub','Blued','Alloy']),5)

def locking_washers():
    # Retain the existing UT bolts. A dished spring rim and the chamfer
    # alongside the machined slot pick up the two slits of cabin light.
    rng=Random(SEED+79)
    plate=finish('Driver','#A9AAA7',.355,.78)
    craft.vary(plate,hue=.007,value=.155,rough=.128,scale=755,seed=SEED+79)
    tooth('Driver',4570,.0065,.31)
    a=Part()
    for xx in (-51.,51.):
        for zz in (-51.,51.):
            theta=-(1.6*xx+.5*zz)*.011
            a.turn(xx,zz,[(.045,4.64),(.26,4.63),(.52,4.54),(.68,4.33),
                     (.76,4.09),(.78,3.91),(.69,3.77),(.54,3.73),(.45,3.74)],
                   ['Screen','Screen','Blued','Blued','Blued','Screen','Screen','Screen','Screen'],
                   n=76,close=True)
            a.turn(xx,zz,[(.57,3.72),(.63,3.69),(.75,3.46),(.72,3.45),(.57,3.46)],
                   'Nickel',n=72,close=True)
            slot_facing(a,xx,zz,theta,rng)
            for i in range(7):
                t=rng.uniform(-pi,pi)
                arc_strip(a,xx,zz,rng.uniform(3.92,4.13),rng.uniform(.029,.084),t,
                          t+rng.uniform(.045,.27),.795,rng.choice(['Dust','Rub','Dull']),6)
    a.make('LockRims',0,0,CF)

def lens_scuffs():
    """Fine debris on the exposed acrylic and the pressed bead."""
    rng=Random(SEED+198)
    a=Part()
    d=CF+SHIELD_FRONT+.028
    dz=SHIELD_Z
    for i in range(LENS_FLECKS):
        x=rng.uniform(-50.8,50.8)
        z=(10.34-min(2.45,rng.expovariate(1.85)))*rng.choice([-1,-1,-1,1]) if i<.71*LENS_FLECKS else rng.uniform(-10.34,10.34)
        r=.03+min(.147,rng.expovariate(25.4))
        flake(a,rng,x,z,d,r*rng.uniform(.78,2.3),r,rng.uniform(0,pi),
              rng.choice(['LensDust','LensDust','LensDust','Dust']),3)
    # One wiped cluster by the seconds and the end of a shallower arc
    # beside the hour. Each mark breaks into separate catches of light.
    for x,z,ang,L,width in [(-44.1,-6.65,-.26,5.62,.038),(-46.9,2.19,-.29,1.61,.026),
                            (38.2,-6.84,.27,3.87,.027),(39.64,-6.67,.24,1.48,.036),
                            (45.9,5.06,.09,2.06,.034)]:
        for i in range(5):
            if rng.random()>.18:
                s=(i-2)*L/5
                flake(a,rng,x+s*cos(ang),z+s*sin(ang)-s*s*.009,d+.008,
                      rng.uniform(.14,.23)*L,width*rng.uniform(.76,1.1),ang-.018*s,'LensDust')
    # Nicks on the lower ridge.
    for centre in (-43,-11,36):
        for i in range(18):
            x=centre+rng.gauss(0,3.5)
            flake(a,rng,x,-rng.uniform(10.95,11.84),CF+4.574,
                  rng.uniform(.056,1.12),rng.uniform(.018,.12),rng.gauss(0,.16),
                  rng.choice(['Dust','Dull','Rub','Screen']))
    a.v=[(x,z,depth+shield_rise(x,z)) for x,z,depth in a.v]
    ob=a.make('LensDust',0,dz)
    ob.visible_shadow=False


def spindle_wear():
    """Locking collar and light handling wear around the fixed UT pot."""
    a=Part()
    a.turn(0,0,[(.15,12.26),(.54,12.49),(1.07,12.55),(1.35,12.36),
                (1.63,12.17),(1.69,11.97),(1.42,11.87),(.12,11.78)],
           ['Screen','Screen','Blued','Blued','Screen','Screen','Screen','Screen'],88,close=True)
    # Spun edging beds the indicator into the crown. The pointer tip on the
    # shared part overhangs the end by .9 mm, so carry it on a narrow land.
    a.turn(0,0,[(14.81,8.85),(15.12,8.91),(15.43,8.76),(15.82,8.33),
                (16.,8.14),(16.06,8.01),(16.06,7.77),(16.017,7.68),
                (15.96,7.61),(15.923,7.51),(15.923,7.22)],
           ['Screen','Screen','Blued','Blued','Screen','Screen',
            'Blued','Blued','Screen','ThumbPolish'],112)
    start=len(a.v)
    a.slab(0,8.45,14.66,15.98,1.46,2.66,.26,'Knob',.117,6)
    for i in range(start,len(a.v)):
        x,z,d=a.v[i]
        a.v[i]=(.828*x+.561*z,.828*z-.561*x,d)
    rng=Random(SEED+706)
    for i in range(55):
        t=rng.uniform(-pi,pi)
        if .4<t<.75: continue
        arc_strip(a,0.,0.,rng.uniform(7.78,7.99),rng.uniform(.021,.14),t,t+rng.uniform(.03,.14),
                  16.076,rng.choice(['Rub','Dull','Dust','Dust','Dust']),6)
    for i in range(18):
        phi=rng.uniform(.0,tau)
        r=rng.uniform(1.2,6.83)
        flake(a,rng,r*cos(phi),r*sin(phi),15.94,rng.uniform(.09,.73),rng.uniform(.031,.061),
              phi-.74,rng.choice(['Dust','Dull']))
    # Dull rubbed ends on just the ridges reached by a thumb.
    for i in (4,6,7,9,12,13,14,15,17,18,19,22,24):
        phi=tau*i/40
        for j in range(rng.randrange(1,4)):
            u=phi+rng.uniform(-.019,.019)
            flake(a,rng,9.41*cos(u),9.41*sin(u),14.014,rng.uniform(.12,.42),
                  rng.uniform(.065,.22),phi+rng.gauss(.3,.63),
                  rng.choice(['Dust','Dull','Screen','Knob']))
    a.make('IntensityCollet',0.,-23,CF)

def polish_material():
    ma=finish('ThumbPolish','#424143',.36,.37,.095)
    n=ma.node_tree
    p=craft.principled(ma)
    uv=scaled(n,n.nodes.new('ShaderNodeTexCoord').outputs['Object'],(1,0,1))
    r=distance(n,uv,(-.00015,0.,0.))
    groove=n.nodes.new('ShaderNodeTexNoise')
    groove.noise_dimensions='1D'
    n.links.new(r,groove.inputs['W'])
    groove.inputs['Scale'].default_value=6770.
    groove.inputs['Detail'].default_value=2.5
    contact=craft._noise(n,372,3.2,coords=uv).outputs['Fac']
    edge=remap(n,r,.0032,.008,.0,.095)
    brushed=craft._math(n,'ADD',craft._math(n,'MULTIPLY',.416,groove.outputs['Fac']),
                        craft._math(n,'MULTIPLY',.584,contact))
    q=craft._math(n,'ADD',brushed,edge)
    n.links.new(remap(n,q,.3,.79,.55,.28),p.inputs['Roughness'])
    n.links.new(craft._mix_color(n,remap(n,q,.3,.76,.05,.98),shared._linear('#272729'),
                               shared._linear('#616160')),p.inputs['Base Color'])
    tooth('ThumbPolish',3270,.005,.22)



def ink_tooth():
    """Optical density of the sealer on the old screen print. A sparse
    distribution of pores allows the face grain to break the even strokes.
    Existing letters are the only source of text on the repeater.
    """
    ma=finish('Sealer','#26262A')
    n=ma.node_tree
    n.nodes.remove(craft.principled(ma))
    uv=scaled(n,n.nodes.new('ShaderNodeTexCoord').outputs['Object'],(1.,0.,1.))
    coarse=craft._noise(n,692.,3.,coords=uv).outputs['Fac']
    micro=craft._noise(n,5450.,2.8,coords=uv).outputs['Fac']
    edge=craft._math(n,'ADD',craft._math(n,'MULTIPLY',.72,micro),
                     craft._math(n,'MULTIPLY',.28,coarse))
    dull=remap(n,edge,.36,.65,1.,.83)
    pores=remap(n,edge,.556,.696,1.,.421)
    # Pinholes in the transfer and tiny chips in the brittle ink. Taper
    # the loss away from the silk-screened lines. Keep the original type.
    axis=n.nodes.new('ShaderNodeSeparateXYZ')
    n.links.new(uv,axis.inputs[0])
    z=axis.outputs[2]
    def band(c):
        dist=craft._math(n,'ABSOLUTE',craft._math(n,'SUBTRACT',z,c))
        return remap(n,dist,.00135,.00278,1.,0.)
    area=craft._math(n,'MAXIMUM',band(.036),band(-.004))
    grain=craft._noise(n,2530.,2.35,coords=uv).outputs[0]
    flaws=craft._math(n,'ADD',craft._math(n,'MULTIPLY',.66,grain),
                             craft._math(n,'MULTIPLY',.34,coarse))
    holes=craft._math(n,'MULTIPLY',area,remap(n,flaws,.596,.669,0.,.93))
    color=craft._math(n,'MULTIPLY',pores,dull)
    seal=n.nodes.new('ShaderNodeBsdfTransparent')
    n.links.new(color,seal.inputs['Color'])
    enamel=n.nodes.new('ShaderNodeBsdfDiffuse')
    enamel.inputs['Color'].default_value=shared._linear('#424550')
    enamel.inputs['Roughness'].default_value=.48
    loss=n.nodes.new('ShaderNodeMixShader')
    n.links.new(holes,loss.inputs[0])
    n.links.new(seal.outputs[0],loss.inputs[1])
    n.links.new(enamel.outputs[0],loss.inputs[2])
    n.links.new(loss.outputs[0],n.nodes['Material Output'].inputs['Surface'])
    # Seal across the whole face so the oblique reflection never finds
    # the outline of a rectangular transfer around either line of type.
    a=Part()
    a.stripe(outline(CW-1.91,CH-1.91,1.32,9),.153,'Sealer')
    a.make('InkTooth',0.,0.,CF).visible_shadow=False

def loose_threads(rings):
    """Cut ends of the felt. Root every strand in the actual compressed lip."""
    a=Part()
    rng=Random(SEED+614)
    ma=finish('Nap','#665F58',.79)
    craft.principled(ma).inputs['Sheen Weight'].default_value=.44
    for i in range(FELT_ENDS):
        j=rng.randrange(len(rings[0]))
        k=rng.choice((3,4,4,5,5))
        u,t=rng.random(),rng.random()
        nxt=(j+1)%len(rings[0])
        def sample(v):
            return Vector(rings[v][j]).lerp(Vector(rings[v][nxt]),u)
        root=sample(k).lerp(sample(k+1),t)
        across=(sample(k+1)-sample(k)).normalized()
        along=(Vector(rings[k][nxt])-Vector(rings[k][j])).normalized()
        out=along.cross(across).normalized()
        angle=rng.gauss(pi*.5,.64) if i%2 else rng.gauss(0,.54)
        direct=along*cos(angle)+across*sin(angle)
        sideways=direct.cross(out)
        length=min(1.48,.132+rng.expovariate(2.83))
        height=rng.uniform(.072,.33)
        radius=rng.uniform(.013,.038)
        flick=rng.uniform(-.34,.34)*length
        mat=rng.choice(['Nap','Fibre','Nap','Fibre','Fibre','Seal'])
        start=len(a.v)
        for q in range(5):
            f=q*.25
            p=root+direct*(length*f)+out*(height*sin(2.8*f)-.023)+sideways*(f*f*flick)
            w=radius*(1.-.67*f)
            a.v.extend([tuple(p-sideways*w),tuple(p+sideways*w)])
            if q:
                h=start+2*q
                a.face((h-2,h-1,h+1,h),mat,True)
    a.make('FeltEnds')


def black_enamel():
    """Sprayed paint under the shared print, wiped in arcs around the pot.
    The relief of a few interrupted oily ridges just catches the window.
    """
    ma=finish('Lacquer','#373B41',.47,.13,.08)
    s=FinishMap('Lacquer')
    blots=s.noise(56,3.4)
    fine=s.noise(2190,2.3)
    stroke=s.noise(239,2.1,(.26,1.,3.75))
    dull=s.noise(274,3.1)
    grit=s.blend(fine,stroke,.33)
    q=s.blend(s.blend(blots,dull,.35),grit,.42)
    # Smudged arcs over the finish, not repeated, whole prints.
    prints=0.
    for x,z,k,off in [(-21.,-25.3,1.2,-2.71),(19.,-18.,.69,-1.61),
                      (43.,2.6,1.47,.33),(-51.8,18.,.54,1.1)]:
        spot=s.rad(x,z,k)
        dist=s.plus(spot,s.lerp(dull,.27,.68,-.00128,.00128))
        mask=s.lerp(dist,.0022,.0095,1.,0.)
        ridge=s.rad(x+off,z+3.41,k*.92)
        angle=s.plus(s.times(ridge,10837.+990*off),s.times(blots,7.32))
        whorl=craft._math(s.n,'SINE',s.plus(angle,s.times(dull,2.37)))
        trace=s.times(mask,s.lerp(whorl,-.64,.82,.43,1.))
        prints=s.far(prints,trace)
    smear=s.times(prints,s.lerp(s.blend(dull,fine,.23),.34,.67,.03,.97))
    # Smooth the pot's most used arc, pick up a little chalk in the paint.
    r=s.rad(0.,-23.)
    wear=s.times(s.lerp(r,.013,.025,1.,0.),s.lerp(s.mag(s.x),.005,.014,.35,1.))
    wear=s.times(wear,s.lerp(q,.3,.67,.19,1.))
    field=s.near(s.plus(smear,s.times(wear,.73)),1.)
    col=s.mix(s.lerp(q,.285,.72,0.,1.),'#272930','#4D4F57')
    col=s.mix(field,col,'#686463')
    s.send('Base Color',col)
    s.send('Roughness',s.plus(s.lerp(q,.28,.72,.59,.36),s.times(field,-.194)))
    s.send('Alpha',s.lerp(q,.22,.72,.59,.91))
    s.height(grit,.043,.46)
    a=Part()
    a.stripe(outline(CW-1.86,CH-1.86,1.32,9),.036,'Lacquer')
    a.make('Clearcoat',0,0,CF)

def shield_rise(x,z):
    """Slight crosswise crown of the moulded window. Flat on the four seats."""
    u,v=x/51.2,z/10.73
    return SHIELD_ARCH*max(0.,1-u**6)*max(0.,1-v*v)*(1-.13*u+.09*v)

def shield_blank():
    # The polished front throws a narrow reflection at grazing incidence.
    # Back surface left flat, with fine diffusing tooth close to the filters.
    a=Part()
    nx,nz=SHIELD_GRID
    for j in range(nz+1):
        z=22.*(j/nz-.5)
        for i in range(nx+1):
            x=103.48*(i/nx-.5)
            a.v.append((x,z,SHIELD_FRONT+shield_rise(x,z)))
            if j and i:
                t=len(a.v)-1
                a.face((t-nx-2,t-nx-1,t,t-1),'Acrylic',True)
    # Outside edges disappear into the pressed bead.
    k=nx+1
    edge=([i for i in range(nx)]+[j*k+nx for j in range(nz)]+
          [k*nz+i for i in range(nx,0,-1)]+[j*k for j in range(nz,0,-1)])
    start=len(a.v)
    for i,t in enumerate(edge):
        x,z,d=a.v[t]
        a.v.append((x,z,SHIELD_REAR))
        j=(i+1)%len(edge)
        a.face((t,start+i,start+j,edge[j]),'Acrylic')
    a.face(reversed(range(start,len(a.v))),'Acrylic')
    return a

def guard_lens():
    # A single protective sheet spanning all three filters. Hold the corners
    # down with a rolled black phosphor bronze surround. No light or extra digits.
    ma=finish('Acrylic','#FFF9F5',.046)
    p=craft.principled(ma)
    p.inputs['Transmission Weight'].default_value=1.
    # Effective reflectance of the coated cover at grazing incidence.
    p.inputs['IOR'].default_value=1.376
    p.inputs['Specular IOR Level'].default_value=.37
    n=ma.node_tree
    v=n.nodes.new('ShaderNodeTexCoord').outputs['Object']
    arc=distance(n,v,(.01,0.,-.086))
    drag=n.nodes.new('ShaderNodeTexNoise')
    drag.noise_dimensions='1D'
    drag.inputs['Scale'].default_value=2300.
    drag.inputs['Detail'].default_value=2.
    n.links.new(arc,drag.inputs['W'])
    smudge=craft._noise(n,140.,2.75,coords=v)
    wipe=craft._math(n,'ADD',craft._math(n,'MULTIPLY',drag.outputs[0],.28),
                          craft._math(n,'MULTIPLY',smudge.outputs[0],.72))
    # Fine diffusing tooth on the rear. A slight tobacco tint rejects sky
    # glare. The luminance still comes entirely from the existing UT segments.
    back=n.nodes.new('ShaderNodeNewGeometry').outputs['Backfacing']
    scatter=craft._math(n,'ADD',remap(n,wipe,.26,.69,.061,.149),
                        craft._math(n,'MULTIPLY',.194,back))
    n.links.new(scatter,p.inputs['Roughness'])
    grit=craft._noise(n,3120,2.25,coords=v).outputs[0]
    shade=craft._math(n,'ADD',craft._math(n,'MULTIPLY',grit,.43),craft._math(n,'MULTIPLY',wipe,.57))
    col=craft._mix_color(n,remap(n,shade,.3,.7,0.,1.),
                         shared._linear('#DB894A'),shared._linear('#FFFCDD'))
    n.links.new(col,p.inputs['Base Color'])
    emboss=n.nodes.new('ShaderNodeBump')
    emboss.inputs['Distance'].default_value=.000014
    emboss.inputs['Strength'].default_value=.25
    n.links.new(grit,emboss.inputs['Height'])
    n.links.new(emboss.outputs[0],p.inputs['Normal'])
    dz=SHIELD_Z
    g=shield_blank()
    pane=g.make('UTShield',0,dz,CF)
    pane.visible_shadow=False
    a=Part()
    a.rim(0,0,[(.04,108.3,26.8,2.45),(.38,108.3,26.8,2.4),(.56,108.,26.55,2.32),
                 (.56,103.1,22.1,1.),(.04,103.1,22.1,1.)],'Seal',8)
    a.rim(0,0,[(.4,107.7,26.1,2.4),(.88,107.7,26.1,2.35),(1.24,107.35,25.95,2.2),
              (4.05,105.7,24.54,1.7),(4.26,105.36,24.36,1.65),
              (4.5,104.76,24.04,1.38),(4.56,104.29,23.73,1.22),
              (4.56,102.15,21.63,.92),(4.48,101.87,21.32,.86),
              (4.34,101.6,21.07,.82),(4.1,101.55,21.,.77),
              (4.1,103.68,22.2,.84),(.4,103.68,22.2,.84)],
          ['Screen','Screen','Screen','Blued','Blued','Screen','Screen','Blued','Blued','Screen','Seal','Seal','Seal'],10)
    # A hairline dark return keeps the bright reflection off the lettering.
    a.rim(0,0,[(1.24,103.45,22.2,.94),(2.65,103.45,22.2,.92),
               (2.65,101.26,20.8,.75),(1.24,101.26,20.8,.75)],'Screen')
    a.make('GlassClips',0,dz,CF)
    filter_rebates()

def filter_density(n,co):
    """The tint sheet is pressed thin over the light pipes. Extra absorption
    at the shoulders and mitres. Passive, with no knowledge of the UT cue.
    Coordinates in mm about the centre of one pair of filters.
    """
    def shift(v,x): return craft._math(n,'SUBTRACT',v,x)
    def mag(v): return craft._math(n,'ABSOLUTE',v)
    def near(a,b): return craft._math(n,'MINIMUM',a,b)
    def sq(v): return craft._math(n,'MULTIPLY',v,v)
    def outside(v): return craft._math(n,'MAXIMUM',v,0.)
    coords=n.nodes.new('ShaderNodeSeparateXYZ')
    n.links.new(scaled(n,co,(1000.,0.,1000.)),coords.inputs[0])
    # A fraction of a millimetre of registration error in a punched gel
    # is visible as a brighter lip on one side of the opal.
    x=mag(shift(mag(shift(coords.outputs[0],-.087)),5.96))
    z=mag(shift(coords.outputs[2],.103))
    dz=near(z,mag(shift(z,6.52)))
    def profile(w,end):
        return craft._math(n,'ADD',sq(w),sq(outside(end)))
    # The dye covers the ends of the light pipes more heavily than
    # the centre of each stroke. No step change at the mitres.
    h=profile(dz,shift(x,2.31))
    v=profile(shift(x,3.62),shift(mag(shift(z,3.26)),2.02))
    return remap(n,near(h,v),.006,.461,0.,1.)

def filter_rebates():
    """Thin rolled lips holding the three dark filters behind the common cover.
    The chamfer returns a little of the actual segment light towards the eye.
    """
    finish('BlackChrome','#574836',.22,.865)
    finish('FilterRim','#726863',.312,.58)
    # A thin tint at each seat, slightly denser where it meets the seal.
    # These just transmit the light. No new source or keys in the insert.
    ma=finish('AmberTint','#CE7937')
    n=ma.node_tree
    n.nodes.remove(craft.principled(ma))
    co=n.nodes.new('ShaderNodeTexCoord').outputs['Object']
    radius=distance(n,scaled(n,co,(.64,0.,1.)),(-.0009,0.,.00084))
    dye=remap(n,radius,.002,.011,.0,1.)
    core=craft._mix_color(n,dye,(1.,1.,.59,1.),(.862,.648,.19,1.))
    density=filter_density(n,co)
    tint=craft._mix_color(n,density,core,(.38,.169,.038,1.))
    gel=n.nodes.new('ShaderNodeBsdfTransparent')
    # Density is a property of each physical slide. The centre filter has
    # yellowed at its lower edge. Transmit the existing light only.
    slide=n.nodes.new('ShaderNodeObjectInfo')
    channels=n.nodes.new('ShaderNodeSeparateColor')
    n.links.new(slide.outputs['Color'],channels.inputs[0])
    axes=n.nodes.new('ShaderNodeSeparateXYZ')
    n.links.new(co,axes.inputs[0])
    left=remap(n,axes.outputs[0],-.0009,.0009,0.,1.)
    fade=craft._mix_color(n,left,channels.outputs[0],channels.outputs[1])
    lower=distance(n,scaled(n,co,(1.,0.,.33)),(.00234,0.,-.00107))
    blush=craft._math(n,'MULTIPLY',remap(n,lower,.00091,.00155,0.278,0.),channels.outputs[2])
    scatter=craft._noise(n,1150.,2.1,coords=co).outputs[0]
    factor=craft._math(n,'SUBTRACT',remap(n,scatter,.272,.733,1.,.89),blush)
    power=craft._math(n,'MULTIPLY',factor,fade)
    darkness=craft._mix_color(n,power,(0,0,0,1.),tint)
    n.links.new(darkness,gel.inputs['Color'])
    # The fine ground finish over each opening scatters a trace of
    # incident cabin light even where the light pipe is dark.
    opal=n.nodes.new('ShaderNodeBsdfDiffuse')
    opal.inputs['Color'].default_value=shared._linear('#FED6AF')
    opal.inputs['Roughness'].default_value=.34
    mix=n.nodes.new('ShaderNodeMixShader')
    tooth=remap(n,scatter,.31,.7,.042,.127)
    grain=craft._math(n,'MULTIPLY',remap(n,density,.60,.99,1.,0.),tooth)
    n.links.new(grain,mix.inputs[0])
    n.links.new(gel.outputs[0],mix.inputs[1])
    n.links.new(opal.outputs[0],mix.inputs[2])
    n.links.new(mix.outputs[0],n.nodes['Material Output'].inputs['Surface'])
    a=Part()
    for x,coefs in [(-33.,(.978,.888,0.)),(0.,(.961,.996,1.)),(33.,(.901,1.,0.))]:
        slide=Part()
        slide.stripe(outline(26.43,18.96,.81,8),2.154,'AmberTint')
        ob=slide.make('Tint',x,SHIELD_Z,CF)
        ob.visible_shadow=False
        ob.color=(*coefs,1.)
        a.rim(x,0,[(1.32,28.61,20.65,1.27),(2.64,28.6,20.65,1.24),
                    (2.79,28.42,20.43,1.18),(2.85,28.21,20.18,1.06),
                    (2.85,26.87,19.33,.91),(2.77,26.69,19.1,.83),
                    (2.56,26.29,18.72,.76),(2.11,25.99,18.55,.64),
                    (1.96,26.01,18.56,.62),(1.96,27.15,19.16,.55),
                    (1.32,27.15,19.16,.55)],
              ['Seal','Screen','Blued','Screen','FilterRim','BlackChrome',
               'Screen','Screen','Seal','Seal','Seal'],10)
    a.make('Rebates',0,SHIELD_Z,CF)


# ---- Pedestal ----------------------------------------------------------------
def gasket():
    """Compressed black cloth over cork. Uneven over the two packing leaves."""
    ma=M['Fibre']
    p=craft.principled(ma)
    p.inputs['Sheen Weight'].default_value=.26
    p.inputs['Sheen Roughness'].default_value=.56
    # A fine tabby in the visible lip, just below the pressure plate.
    n=ma.node_tree
    co=n.nodes.new('ShaderNodeTexCoord').outputs['Object']
    sp=n.nodes.new('ShaderNodeSeparateXYZ')
    n.links.new(co,sp.inputs[0])
    u=craft._math(n,'ADD',sp.outputs[0],craft._math(n,'MULTIPLY',.093,sp.outputs[2]))
    v=craft._math(n,'SUBTRACT',sp.outputs[2],craft._math(n,'MULTIPLY',.093,sp.outputs[0]))
    # Compressed yarn wanders round the rim. Change the lay fractionally
    # at the packings rather than drawing a perfect diagonal grid.
    warp=craft._noise(n,408.,2.3,coords=co).outputs[0]
    fuzz=craft._noise(n,144.,3.01,coords=co).outputs[0]
    u=craft._math(n,'ADD',u,craft._math(n,'MULTIPLY',warp,.00029))
    v=craft._math(n,'ADD',v,craft._math(n,'MULTIPLY',fuzz,.00053))
    u=craft._math(n,'SINE',craft._math(n,'MULTIPLY',u,16900.))
    v=craft._math(n,'SINE',craft._math(n,'MULTIPLY',v,15600.))
    weave=craft._math(n,'MULTIPLY',u,v)
    t=craft._noise(n,2600.,3.,coords=co).outputs[0]
    t=craft._math(n,'ADD',craft._math(n,'MULTIPLY',.74,t),craft._math(n,'MULTIPLY',.26,fuzz))
    bump=n.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00016
    bump.inputs['Strength'].default_value=.23
    n.links.new(craft._math(n,'ADD',t,craft._math(n,'MULTIPLY',.21,weave)),bump.inputs['Height'])
    n.links.new(bump.outputs[0],p.inputs['Normal'])
    yarn=craft._math(n,'ADD',t,craft._math(n,'MULTIPLY',.099,weave))
    n.links.new(craft._mix_color(n,remap(n,yarn,.31,.71,0.,1.),
                      shared._linear('#211F23'),shared._linear('#555051')),p.inputs['Base Color'])
    a=Part()
    # Cloth pinches at each fastener and bulges slightly between them.
    section=[(29.91,121.,3.15),(30.35,122.56,3.43),(31.12,123,3.44),
             (31.88,122.7,3.39),(32.51,121.38,2.94),(32.88,119.73,2.04),
             (33.09,116.7,1.4),(33.08,112.66,1.15),(29.91,112.45,1.1)]
    rings=[]
    for k,(d,w,r) in enumerate(section):
        ring=[]
        shape=outline(w,w,r,8)
        for idx,(x,z) in enumerate(shape):
            xp,zp=shape[(idx+1)%len(shape)]
            nsteps=60 if (idx+1)%9==0 else 1
            for t in range(nsteps):
                xx=x+(xp-x)*t/nsteps
                zz=z+(zp-z)*t/nsteps
                arc=xx+.93*zz
                shim=exp(-((zz+(.31*xx))*.072)**4)*int(abs(xx)>51)
                f=sin(pi*k/(len(section)-1))**.5
                rip=(.092*sin(arc*.96)+.116*cos(arc*.33)+.052*sin(zz*1.62))*f
                bulge=(rip+.18*shim-.19*max(0,(min(abs(xx),abs(zz))-39.)/15.))*f
                ring.append((xx*(1+bulge/59),zz*(1+bulge/59),d+rip*.78+.24*shim*(1.-k/9)))
        rings.append(ring)
    a.skin(rings,'Fibre',close=True)
    a.make('CompressedGasket')
    loose_threads(rings)
    # Two oil-dark spots on the exposed rolled edge, with very few stray fibres.
    a=Part()
    rng=Random(SEED+193)
    for s,z in GASKET_SPOTS:
        for i in range(44):
            x=rng.uniform(58.65,60.7)
            zz=z+rng.gauss(0,1.0)
            flake(a,rng,s*x,zz,32.91-.41*(x-60.),rng.uniform(.08,1.38),rng.uniform(.093,.42),
                  1.74+rng.gauss(0,.48),'Oil',4)
    for i in range(170):
        t=rng.uniform(-52.,52.)
        w=rng.uniform(58.5,61.1)
        s=rng.choice((-1,1))
        x,z,angle=(w*s,t,pi*.5) if i%3!=1 else (t,w*s,0)
        if abs(t+(.31*x))<16: continue
        flake(a,rng,x,z,32.94-.48*(w-60.),rng.uniform(.08,1.25),
              rng.uniform(.023,.062),angle+rng.gauss(0,.36),rng.choice(['Fibre','Dust','Dull']))
    a.make('SeatStains')


def shims():
    # Thin brass. The tab trapped on the port-forward corner has buckled
    # away from the casting. The other is cut square and pushed farther in.
    rng=Random(SEED+51)
    # Rubbed brass with a darker edge on the uncut side.
    finish('PackingFoil','#A67E50',.41,.76)
    s=FinishMap('PackingFoil')
    scuff=s.noise(914,2.5,(2.8,1.,.24))
    oxide=s.noise(510,3.2)
    film=s.blend(scuff,oxide,.54)
    # Stained along the compression line, with short bright scoring from
    # the shears along the bare edge. The two leaves project by different
    # amounts so use the edge appropriate to each side.
    dist=s.far(s.plus(s.x,-.06348),s.plus(s.times(s.x,-1.),-.06498))
    margin=s.plus(dist,s.lerp(oxide,.31,.68,-.00014,.00013))
    blot=s.times(s.lerp(margin,-.00091,-.00021,0.,1.),
                 s.lerp(oxide,.23,.60,.18,.72))
    shear=s.times(s.lerp(dist,-.0002,-.00003,0.,1.),
                  s.lerp(scuff,.23,.63,.36,.96))
    brass=s.mix(s.lerp(film,.363,.645,0.,1.),'#463C2D','#CFA363')
    metal=s.mix(blot,brass,'#36352A')
    s.send('Base Color',s.mix(shear,metal,'#D4C091'))
    s.send('Roughness',s.plus(s.lerp(film,.35,.64,.527,.237),s.times(blot,.115)))
    s.height(scuff,.078,.43)
    for sign,z,tilt in PACKING:
        w,h=(9.8,22.7) if sign<0 else (8.3,19.5)
        def shape(x,t):
            u=max(0,x-.59*w)
            fold=.129*u*u*(.61+.38*sin(.22*t)+.09*cos(1.16*t)) if sign<0 else .08*u
            snip=max(0,abs(t+.81)-(.5*h-2.23))*max(0,x-w+1.44) + max(0,x-w+.7)*(.09*cos(2.6*t)+.37*exp(-((t-2.4)/.92)**2))
            return (sign*(55.18+x-snip*.62), t+tilt*x, 30.+fold+.06*sin(.64*t))
        grid=[]
        for i in range(39):
            t=(i/38-.5)*h
            row=[]
            for x,y in ([(j*w/9,-.16) for j in range(10)]+
                    [(w+.03,-.10),(w+.035,.11)]+[(j*w/9,.17) for j in range(9,-1,-1)]):
                xx,zz,dd=shape(x,t)
                row.append((xx,zz,dd+y))
            grid.append(row if sign<0 else row[::-1])
        a=Part()
        a.skin(grid,'PackingFoil')
        for i in range(58):
            u,t=rng.uniform(.57*w,w-.18),rng.uniform(-.48*h,.47*h)
            xx,zz,dd=shape(u,t)
            flake(a,rng,xx,zz,dd+.22,rng.uniform(.12,.85),rng.uniform(.021,.112),1.49+rng.gauss(0,.22),
                  rng.choice(['Dull','Rub','Bronze','Dust']))
        a.make('Packing',0,z)

def adhesive_ghost():
    # The temporary label was lifted by the upper right. Ragged strip of
    # residue at the other end, a few islands of gum under a torn paper edge.
    rng=Random(SEED+251)
    a=Part()
    ma=M['Ghost']
    n=ma.node_tree
    p=craft.principled(ma)
    co=n.nodes.new('ShaderNodeTexCoord').outputs['Object']
    w=craft._noise(n,420.,4.5,coords=scaled(n,co,(.53,1.,1.57))).outputs[0]
    c=craft._mix_color(n,remap(n,w,.3,.68,.05,.98),
                       shared._linear('#564C36'),shared._linear('#B19D78'))
    n.links.new(c,p.inputs['Base Color'])
    s=FinishMap('Ghost')
    clump=s.blend(w,s.noise(84.,3.3,(.57,1.,1.12)),.72)
    gum=s.lerp(clump,.40,.64,.049,.61)
    tide=s.lerp(s.mag(s.z),.00346,.00452,0.,.18)
    s.send('Alpha',s.near(.96,s.plus(gum,tide)))
    n.links.new(remap(n,w,.24,.78,.36,.61),p.inputs['Roughness'])
    x0,x1=-24,24
    # A quiet tell, only visible when the camera looks away from the digits.
    left=[(x0+rng.uniform(-.44,.44),-.22*i) for i in range(-20,21)]
    right=[(x1+rng.uniform(-.43,.43)-max(0,i-14)*.37,.22*i) for i in range(-20,21)]
    a.stripe(left+right,.027,'Ghost')
    for i in range(195):
        x,z=rng.uniform(-24,24),rng.choice([-4.36,4.36])+rng.gauss(0,.24)
        if i%4==0: x,z=rng.choice((-23.9,23.9))+rng.gauss(0,.43),rng.uniform(-4.25,4.25)
        flake(a,rng,x,z,.059,rng.uniform(.11,1.27),rng.uniform(.056,.39),rng.gauss(.05,.13),
              rng.choice(['Ghost','Dust','Dull','Ghost']),4)
    for i in range(54):
        x,z=rng.gauss(-21.75,1.67),rng.uniform(-4.1,2.7)
        flake(a,rng,x,z,.095,rng.uniform(.22,2.31),rng.uniform(.126,.58),.31,
              rng.choice(['Dust','Ghost','Rub','Lint','Ghost']),4)
    a.make('TapeGhost',-9.7,-85.).rotation_euler.y=-.037

def mounting():
    a=Part()
    # The case itself is 4 mm smaller than its face, reaches one mm behind sheet.
    a.rim(0,0,[(-1.4,137,137,5),(.7,137,137,5),(1.5,136,136,4.5),
                (1.5,112.6,112.6,1.7),(-1.4,112.6,112.6,1.7)],'Seal')
    a.rim(0,0,[(1,135.5,135.5,5.5),(2,135.5,135.5,5.5),(2.6,135,135,5.3),
                (3.5,133,133,4.4),(4,128.8,128.8,4.1),(5,127.5,127.5,4.1),
                (26,126,126,4.),(28,125.5,125.5,4.),(29.3,123,123,3.8),
                (29.3,112.5,112.5,2),(1,112.5,112.5,2)],
                ['Screen','Screen','Blued','Screen','Screen','Screen','Screen','Blued','Screen','Seal','Seal'],10)
    a.rim(0,0,[(29.,123,123,3.5),(29.84,123.4,123.4,3.5),
                (30.,122.7,122.7,3.2),(30,112.5,112.5,2),(29,112.5,112.5,2)],'Blued',8)
    a.make('InstrumentSeat')
    gasket()
    shims()
    adhesive_ghost()

# ---- Moving-coil meter -------------------------------------------------------
def dial_stock():
    """Light diffused by ivory opal sheet, with two screened filaments."""
    ma=M['EMIT_Dial']
    n=ma.node_tree
    p=craft.principled(ma)
    def mul(x,y): return craft._math(n,'MULTIPLY',x,y)
    def add(x,y): return craft._math(n,'ADD',x,y)
    co=n.nodes.new('ShaderNodeTexCoord').outputs['Object']
    uv=scaled(n,co,(1.,0.,1.26))
    point=scaled(n,co,(1.,0.,1.))
    centre=distance(n,point,(0.,0.,.003))
    dark=remap(n,centre,.008,.066,.258,.074)
    spill=0.
    for x,z,strength in ((-.057,.003,.78),(.058,-.002,.57)):
        r=distance(n,uv,(x,0.,z))
        glow=remap(n,r,.001,.058,1.,0.)
        spill=add(spill,mul(strength,mul(glow,glow)))
    # The return on the inner bezel and the cup over the pivot both interrupt
    # the light behind the opal sheet. Fade these shadows out into the scale.
    axis=n.nodes.new('ShaderNodeSeparateXYZ')
    n.links.new(point,axis.inputs[0])
    x,z=axis.outputs[0],axis.outputs[2]
    top=remap(n,z,.017,.029,1.,.41)
    foot=remap(n,z,-.011,-.0295,1.,.33)
    side=remap(n,craft._math(n,'ABSOLUTE',x),.049,.058,1.,.41)
    cup=remap(n,distance(n,point,(0.,0.,-.023)),.009,.019,.33,1.)
    rolloff=mul(mul(top,foot),mul(side,cup))
    for sign in (-1,1):
        x0,z0=stop_position(sign)
        occlusion=remap(n,distance(n,point,(x0*MM,0.,z0*MM)),.00123,.00363,.59,1.)
        rolloff=mul(rolloff,occlusion)
    cloud=craft._noise(n,114.,4.7,coords=co).outputs[0]
    grit=craft._noise(n,2220.,1.7,coords=co).outputs[0]
    variation=mul(rolloff,add(.403,add(mul(.76,cloud),mul(.437,grit))))
    warm=craft._mix_color(n,remap(n,spill,.1,.62,0.,1.),(1.,.361,.094,1.),(1.,.281,.049,1.))
    n.links.new(craft._mix_color(n,rolloff,shared._linear('#775439'),
                shared._linear('#D7C18B')),p.inputs['Base Color'])
    # Leave the strength unlinked for the lighting pass to trim globally.
    spread=n.nodes.new('ShaderNodeVectorMath')
    spread.operation='SCALE'
    spread.label='Opal diffuser'
    n.links.new(warm,spread.inputs[0])
    n.links.new(mul(1/.38,mul(variation,add(dark,spill))),spread.inputs['Scale'])
    n.links.new(spread.outputs[0],p.inputs['Emission Color'])
    tooth('EMIT_Dial',2210,.06,.16)
    finish('EMIT_Carmine','#922E1D',.51,glow=((1.,.075,.011),PRINT_OUTPUT))
    finish('CutSilver','#F1ECE3',.047,.95)
    finish('PivotPlate','#C2B7A6',.35,.52)
    tooth('PivotPlate',1780,.015)
    finish('PenBlack','#191716',.48,.56)
    # A trace of the opal diffuser behind the old silver, softening fastest
    # at the edges of the parallax strip. Keep the central reading line sharp.
    s=FinishMap('CutSilver')
    frost=s.noise(476.,3.1)
    r=s.mag(s.plus(s.rad(0,-23.),-.03275))
    salt=s.lerp(s.plus(r,s.lerp(frost,.32,.69,-.00025,.00032)),.00078,.00162,0.,.91)
    s.send('Roughness',s.plus(s.lerp(frost,.3,.7,.047,.094),s.times(salt,.114)))
    s.send('Metallic',s.lerp(salt,.0,1.,.99,.77))
    # Thin silver deposit over the translucent scale. The backing light
    # shows through first along the exposed edges of the strip.
    tarnish=s.noise(122.,3.1)
    deposit=s.blend(tarnish,frost,.44)
    porous=s.lerp(deposit,.31,.69,.024,.137)
    # The inside edge lost its silver in a short run when cut to radius.
    cut=s.mag(s.plus(s.rad(0.,-23.),-.03152))
    rub=s.lerp(s.plus(cut,s.times(frost,.000094)),.000148,.00031,1.,0.)
    clear=s.times(rub,s.lerp(tarnish,.23,.69,.12,.85))
    margin=s.far(clear,s.lerp(salt,.17,.8,0.,.37))
    rear=s.n.nodes.new('ShaderNodeNewGeometry').outputs['Backfacing']
    s.send('Alpha',s.times(s.plus(1.,s.times(-1.,s.plus(porous,margin))),
                           s.plus(1.,s.times(rear,-1.))))
    # Amber light enters through opal slits. The two halves darken
    # differently behind the screens, especially towards the ends.
    s=FinishMap('EMIT_Lenses')
    d=s.mag(s.plus(s.z,-.001))
    edge=s.lerp(d,.001,.00894,1.,.23)
    age=s.lerp(s.x,-.05,.05,.91,.77)
    s.send('Emission Color',s.mix(s.times(edge,age),(0.,0.,0.),AMBER))
    s=FinishMap('Bakelite')
    patina=s.noise(337,3.7)
    s.send('Roughness',s.lerp(patina,.32,.62,.27,.51))
    s.send('Coat Weight',s.lerp(patina,.33,.67,.12,.039))
    s.send('Coat Roughness',s.lerp(patina,.3,.69,.28,.46))

def meter_window():
    """Formed acrylic, two surfaces, almost flat at the rim, convex in centre."""
    ma=M['Glazing']
    n=ma.node_tree
    p=craft.principled(ma)
    co=n.nodes.new('ShaderNodeTexCoord').outputs['Object']
    uv=scaled(n,co,(1.,0.,1.))
    radius=distance(n,uv,(.054,0.,-.073))
    # A thumb has wiped the lower right quadrant. Scuff arcs in the rub.
    mask=remap(n,distance(n,scaled(n,co,(1.,0.,1.27)),(.039,0.,-.020)),.006,.017,1.,0.)
    arc=n.nodes.new('ShaderNodeTexNoise')
    arc.noise_dimensions='1D'
    n.links.new(radius,arc.inputs['W'])
    arc.inputs['Scale'].default_value=1220.
    arc.inputs['Detail'].default_value=3.
    streak=arc.outputs[0]
    cloud=craft._noise(n,103.,2.75,coords=co).outputs[0]
    rub=craft._math(n,'MULTIPLY',mask,
                    craft._math(n,'ADD',remap(n,streak,.26,.76,.013,.075),
                                     remap(n,cloud,.3,.7,.018,.097)))
    n.links.new(craft._math(n,'ADD',rub,remap(n,cloud,.19,.76,.08,.148)),p.inputs['Roughness'])
    # Thumb oil diminishes the transmitted light just where the crystal
    # was wiped. Leave the reading line clear above and to the left.
    s=FinishMap('Glazing')
    haze=s.times(mask,s.lerp(s.blend(streak,cloud,.52),.26,.72,.016,.224))
    s.send('Base Color',s.mix(haze,'#F8FEFD','#766957'))
    # Harder edge of the wiping arc. Radius changes over about 4 mm.
    s.send('Roughness',s.plus(s.current('Roughness'),s.times(haze,.268)))
    def bulge(x,z):
        # A nearly flat centre and the short rolled shoulder of the mould.
        u=min(1.,abs(x)/60.8)
        v=min(1.,abs(z)/31.)
        return 3.62*(1.-.5*u*u-.5*u**18)*(1.-v**3.45)
    a=Part()
    def point(x,z,front):
        return (x,z,MD+7.29+bulge(x,z)+(1.68 if front else 0))
    nx,nz=96,36
    for face in (0,1):
        for i in range(nz+1):
            z=64.*(i/nz-.5)
            for j in range(nx+1):
                # Put more facets around the tight radius inside the bezel.
                x=61.5*sin((j/nx-.5)*pi)
                a.v.append(point(x,z,face))
                k=len(a.v)-1
                if i and j:
                    f=(k-nx-2,k-nx-1,k,k-1)
                    a.face(f if face else f[::-1],'Glazing',True)
    off=(nx+1)*(nz+1)
    ids=[*range(nx)]+[j*(nx+1)+nx for j in range(nz)]+[off-1-j for j in range(nx)]+[(nz-j)*(nx+1) for j in range(nz)]
    for i,k in enumerate(ids):
        l=ids[(i+1)%len(ids)]
        a.face((k,l,l+off,k+off),'Glazing')
    glass=a.make('MeterCrystal',MX,MZ)
    glass.visible_shadow=False
    rng=Random(SEED+702)
    dirt=Part()
    for i in range(168):
        x=rng.uniform(-57,57)
        if i<118:
            z=-29+min(4.,rng.expovariate(.76))
        else:
            z=rng.uniform(-28,28)
        size=rng.uniform(.075,.315)
        flake(dirt,rng,x,z,point(x,z,1)[2]+.039,size,size*.69,rng.uniform(0,pi),'LensDust',4)
    for i in range(37):
        x,z=rng.gauss(37.,5.),rng.gauss(-13.,4.)
        L=rng.uniform(.25,3.7)
        ang=.3+rng.gauss(0,.21)
        flake(dirt,rng,x,z,point(x,z,1)[2]+.053,L,rng.uniform(.039,.143),ang,'LensDust')
    ob=dirt.make('ThumbSmear',MX,MZ)
    ob.visible_shadow=False

def meter():
    dial_stock()
    a=Part()
    a.slab(0,0,-1.,1.5,146,92,6.1,'Seal',.65)
    a.slab(0,0,1.,MD-1.,144,90,6,'Bakelite',1.34,8)
    a.rim(0,0,[(MD-2,143.5,89.6,6),(MD-1.1,144,90,6.),(MD-.6,144,90,6.),
              (MD-.4,143.66,89.72,5.96),(MD-.4,139,85,5.),(MD-2,139,85,5.)],'Blued',8)
    a.slab(0,0,MD-1.3,MD,124,68,4,'EMIT_Dial',.1)
    a.rim(0,0,[(MD-.5,143.4,89.44,6.2),(MD+2,143.47,89.47,6.2),
             (MD+7.91,142.2,88.2,6),(MD+10.65,141,87,5.8),
             (MD+12.3,139.1,85.1,5.23),(MD+13.1,136,82,4.4),
             (MD+13.29,133.,79.,4.1),(MD+13.29,127.,67.5,4.1),
             (MD+13.2,125.,65.6,4.2),(MD+12.9,124.,64.6,4.0),
             (MD+12.25,122.47,62.79,3.4),(MD+9.87,120.61,61.2,3.3),
             (MD+8.65,120.,60.55,3.2),(MD+8.65,126.,67.,4.4),(MD-.5,126.,67.,4.4)],'Bakelite',9)
    a.rim(0,0,[(MD+.2,121,64,4.),(MD+7.8,121,63.3,4.),
             (MD+8.3,119.3,60.2,3.5),(MD+8.2,118.1,59.1,3.1),
             (MD+7.91,117.3,58.1,2.9),(MD+5.,116.4,57.8,2.7),
             (MD+.1,115.4,57.35,2.5),(MD-.13,115.4,57.35,2.5)],'Screen',8)
    rng=Random(SEED+256)
    # Fine rolled inner lip. Worn edges catch a trace of cabin light.
    a.rim(0,0,[(MD+12.98,127.2,67.8,4.25),(MD+13.31,127.3,67.83,4.32),
                 (MD+13.51,126.86,67.39,4.1),(MD+13.51,126.54,67.07,3.95),
                 (MD+13.36,126.13,66.67,3.74),(MD+12.98,126.18,66.71,3.81)],
          ['Bakelite','Blued','Dull','Blued','Bakelite','Bakelite'],8)
    # The pair of shielded lamps only just peep through the black reveal.
    for side in (-1,1):
        a.slab(57.99*side,1,MD+.073,MD+4.3,3.05,16.4,1.45,'EMIT_Lenses',1.13)
        a.slab(58.93*side,1,MD+3.72,MD+5.54,2.49,18.51,1.,'Blued',.42)
        for j in range(-3,4):
            a.slab(58.1*side,j*2.63+1,MD+3.6,MD+5.32,4.3,.51,.22,'Blued',.11,2)
        for s in (-1,1):
            x,z=side*63.38,s*36.09
            a.turn(x,z,[(MD+12.92,2.82),(MD+13.4,2.76),(MD+13.5,2.51)],'Seal',32)
            slotted_head(a,x,z,MD+13.42,side*.52-s*.94,'Blued',scale=.57,rng=rng)
            # Chips along the screwdriver slot and on one side of the recess.
            for i in range(9):
                t=rng.gauss(-.68,.44)
                arc_strip(a,x,z,rng.uniform(2.88,3.22),rng.uniform(.039,.154),
                          t,t+rng.uniform(.045,.42),MD+13.314,rng.choice(['Dull','Rub']),6)
    a.make('MovingCoil',MX,MZ)
    meter_window()
    meter_scale()
    needle()
    practical()

def meter_mirror(a,pz):
    # The silvered insert has a flat working surface, and rolled, unmasked
    # edges just inside the black keyline. Let the pointer find its own image.
    for r in (31.05,34.45):
        arc_strip(a,0,pz,r,.265,-1.026,1.026,MD+.043,'Print',100)
    profile=[(-1.65,.015),(-1.63,.198),(-1.52,.46),(-1.44,.515),
             (-.89,.634),(.99,.634),(1.31,.595),(1.49,.51),(1.63,.175),(1.65,.015)]
    rows=[]
    for j in range(125):
        t=2.038*(.5-j/124)
        rows.append([((32.75+v)*sin(t),pz+(32.75+v)*cos(t),MD+d)
                     for v,d in profile])
    start=len(a.f)+1
    a.skin(rows,'CutSilver')
    for j in range(len(rows)-1):
        for k in (1,3,4,7):
            a.smooth[start+len(profile)*j+k]=False

def stop_position(sign):
    t=sign*(DIAL_HALF+.149)
    return 45.*sin(t),45.*cos(t)-23.

def end_stops(a):
    # Rubber sleeves over turned pins set just beyond both mechanical stops.
    for sign in (-1,1):
        x,z=stop_position(sign)
        a.turn(x,z,[(MD-.04,1.59),(MD+.17,1.54),(MD+.31,1.27)],'Blued',28)
        a.turn(x,z,[(MD+.26,1.14),(MD+.72,1.22),(MD+3.49,1.18),
                    (MD+3.67,1.13),(MD+3.79,.86)],'Seal',24)
        a.turn(x,z,[(MD+3.68,.91),(MD+3.96,.84),(MD+4.07,.69)],'PivotPlate',24)

def scale_shading(blade):
    # A little of the fill reflected back by the crystal is cut by the blade.
    # Use actual pointer coordinates, so the penumbra stays with it off-axis.
    ma=M['EMIT_Dial']
    n=ma.node_tree
    co=n.nodes.new('ShaderNodeTexCoord')
    co.object=blade
    node=n.nodes.new('ShaderNodeSeparateXYZ')
    n.links.new(co.outputs['Object'],node.inputs[0])
    x,z=node.outputs[0],node.outputs[2]
    offset=craft._math(n,'SUBTRACT',x,.00072)
    across=remap(n,craft._math(n,'ABSOLUTE',offset),.0001,.00258,.28,0.)
    fall=remap(n,z,.036,.051,1.,0.)
    shade=craft._math(n,'SUBTRACT',1.,craft._math(n,'MULTIPLY',across,fall))
    scale=next(q for q in n.nodes if q.label=='Opal diffuser').inputs['Scale']
    n.links.new(craft._math(n,'MULTIPLY',scale.links[0].from_socket,shade),scale)

def meter_scale():
    a=Part()
    pz=-23.
    # Fine antiparallax strip and the nearly dry black calibration arcs.
    meter_mirror(a,pz)
    end_stops(a)
    arc_strip(a,0,pz,48.38,.23,-DIAL_HALF,DIAL_HALF,MD+.07,'Print',120)
    arc_strip(a,0,pz,49.24,1.42,DIAL_HALF*.802,DIAL_HALF+.004,MD+.085,'EMIT_Carmine',27)
    for j in range(DIAL_MARKS+1):
        t=DIAL_HALF*(2*j/DIAL_MARKS-1)
        major=j%5==0
        ink='Print' if j<45 else 'EMIT_Carmine'
        w,l=(.49,5.62) if major else (.265,2.74)
        if j%10==0: w+=.14
        r=48.38-l/2
        a.mark(r*sin(t),pz+r*cos(t),MD+.09,l,w,t,ink)
        if j%10==0:
            label(str(j*2),MX+38.9*sin(t),MZ+pz+38.9*cos(t),MD+.105,6.55,ink,t*.72)
    label('µA',MX,MZ-3.28,MD+.09,8.)
    label('1.5',MX+43.,MZ-20.38,MD+.09,4.29)
    # DC symbol and small index at twenty-five divisions.
    a.mark(-42.,-19.72,MD+.08,6.24,.56,pi/2,'Print')
    for j in (-1,0,1):
        a.mark(-42.+2.35*j,-21.15,MD+.08,1.54,.54,pi/2,'Print')
    a.stripe([(-1.23,27.92),(0.,25.65),(1.23,27.92)],MD+.086,'EMIT_Carmine')
    # Tiny freckles where the warm screen has dried.
    rng=Random(SEED+150)
    for i in range(150):
        x,z=rng.uniform(-57.,57.),rng.uniform(-27.,27.)
        if i%2>0: x=rng.choice((-1,1))*rng.uniform(49.,57.)
        r=min(.283,.07+rng.expovariate(16))
        flake(a,rng,x,z,MD+.051,r*1.35,r,rng.uniform(0,pi),'LensDust',4)
    a.make('DialPrint',MX,MZ)
    a=Part()
    a.turn(0,0,[(MD+.1,9.13),(MD+.78,9.16),(MD+1.5,8.6)],'Blued',56)
    a.turn(0,0,[(MD+.91,4.6),(MD+3.09,4.58),(MD+3.43,4.12)],'PenBlack',44)
    # Lower crescent hides the moving coil, with the screw in the centre.
    arc_strip(a,0,0,7.2,1.54,-1.86,1.86,MD+3.22,'Bakelite',40)
    a.turn(0,0,[(MD+3.24,6.85),(MD+3.39,6.92),(MD+4.29,6.64),(MD+4.74,6.11)],'Bakelite',48)
    a.turn(0,0,[(MD+4.59,3.7),(MD+4.96,3.49),(MD+5.14,3.31)],'Bronze',40)
    a.turn(0,0,[(MD+4.32,5.84),(MD+4.82,5.83),(MD+4.93,5.68),
                (MD+4.92,5.24),(MD+4.68,5.08),(MD+4.37,5.07)],'Blued',56,close=True)
    a.turn(0,0,[(MD+4.46,5.6),(MD+4.93,5.67),(MD+5.04,5.48),
                (MD+4.99,5.23),(MD+4.57,5.21)],'PivotPlate',48,close=True)
    slotted_head(a,0,0,MD+5.02,.81,'PivotPlate',scale=.68,rng=rng)
    # The set paint on the zero adjuster stops at the brass ring.
    for i in range(11):
        flake(a,rng,-2.42+rng.uniform(-.21,.28),2.45+rng.uniform(-.37,.39),
              MD+5.22,rng.uniform(.4,2.6),rng.uniform(.15,.67),-.93,'Oxide',5)
    a.make('Pivot',MX,MZ+pz)

def needle():
    a=Part()
    # A folded edge stiffens the tapered blade. The last fraction of an
    # inch leaves a very fine reading line over the divisions.
    outline=[(-.79,-4.),(.79,-4.),(.72,11.),(.45,36.),(.32,49.53),(-.32,49.53),(-.45,36.),(-.72,11.)]
    a.skin([[(x*m,z,d) for x,z in outline] for m,d in ((.95,0.),(1.,.47),(.75,.64))],
            'PenBlack',smooth=False)
    a.stripe([(-.50,9),(-.35,9),(-.23,38.),(-.317,38.)],.665,'Blued')
    a.stripe([(-.69,37.69),(.69,37.69),(.52,40.63),(-.52,40.63)],.68,'EMIT_Carmine')
    blade=a.make('Needle',MX,MZ-23,MD+2.)
    scale_shading(blade)
    # Damped moving coil, magnet excitation from the drive plus irregular signal.
    rng=Random(MOTION_SEED)
    ang=.125
    vel=u=0.
    for f in range(-60,851):
        u=.78*u+rng.gauss(0,.029)
        target=.099+u+.098*sin(base.scan_phase(f)+.51)+.029*cos(f*.148+.37)
        # Slight ringing when the eccentric reverses its load. Secondary
        # terms stay out of step with the chart pen and transport pair.
        target+=.014*cos(f*.827+.28*sin(f*.115))+.011*sin(1.16*f)
        for i in range(5):
            vel+=.2*(.59*(target-ang)-.89*vel)
            ang+=.2*vel
        if f>=-2:
            blade.rotation_euler.y=ang
            blade.keyframe_insert('rotation_euler',index=1,frame=f)
    base.sequence(blade)

def practical():
    data=bpy.data.lights.new(PFX+'LAMP_Meter','AREA')
    data.shape='RECTANGLE'
    data.size=.104
    data.size_y=.031
    data.energy=LAMP_WATTS
    data.color=AMBER
    data.cycles.max_bounces=1
    data.use_custom_distance=True
    data.cutoff_distance=.29
    ob=put('LAMP_Meter',data,(MX-1,MZ-4,MD+23))
    ob.rotation_euler=Vector((-.058,-.956,-.382)).to_track_quat('-Z','Y').to_euler()


# ---- Controls and patching ---------------------------------------------------
def fluted(a,profile,material,count,depth,phase=.0):
    # Alternating high and hollow sections, with a small flat on the peaks.
    loops=[]
    for d,r,amplitude in profile:
        row=[]
        for i in range(count):
            for p,factor in ((0,.0),(.26,.24),(.39,.92),(.5,1.),(.61,.92),(.74,.24)):
                t=(p+i)*tau/count+phase
                radius=r-depth*factor*amplitude
                row.append((radius*cos(t),radius*sin(t),d))
        loops.append(row)
    a.skin(loops,material)

def fuse_holders():
    for j,x in enumerate(FUSES):
        t=1.1+j*1.4
        a=Part()
        a.turn(0,0,[(-1.,10.87),(.97,10.84),(1.24,10.58)],'Seal')
        a.turn(0,0,[(1.,10.),(3.,10.),(3.2,9.69)],'Blued',6,-.26+t,False,False)
        a.turn(0,0,[(3.,9.4),(5,9.4),(6.,8.6),(6,7.7),(13.,7.2),(14.,6.8)],'Bakelite')
        fluted(a,[(6.,7.74,.35),(6.48,8.,1.),(12.7,8.,1.),(13.38,7.56,.38),(13.64,7.18,0.)],
               'Bakelite',28,.56,t)
        a.turn(0,0,[(13.75,5.16),(14.23,5.09),(14.48,4.93)],'Blued')
        a.mark(0,0,14.52,8.69,1.16,t,'Print')
        a.mark(.66*cos(t),-.66*sin(t),14.53,8.55,.13,t,'Alloy')
        a.make('Fuse',x,261)
    label('2 A',-25,278,.08,4.7)

def witness_mark(a):
    # The setting slipped six degrees after the lacquer dried.
    t=radians(40)
    a.stripe([(12.47,14.69),(13.38,16.13),(13.92,16.23),(14.31,15.94),
              (11.72,12.49),(10.55,12.83)],.14,'Oxide')
    flake(a,RNG,17.51*sin(t),17.51*cos(t),.149,3.85,.73,pi*.5-t,'Oxide')

def gain_controls():
    ma=finish('HandPolish','#A19F99',.245,.29,.071)
    craft.vary(ma,hue=.006,value=.08,rough=.136,scale=207.,seed=SEED+24)
    tooth('HandPolish',1830,.011)
    for j,(x,z,angle) in enumerate(GAINS):
        a=Part()
        t=radians(angle)
        if j<2:
            for ang in [-1.16,1.18]:
                ang+=RNG.gauss(0,.11)
                spread=.87+j*.24
                for i in range(21):
                    q=RNG.uniform(.43,1.)
                    radius=RNG.uniform(15.65,18.41)
                    arc_strip(a,0,0,radius,RNG.uniform(.23,.66),ang-spread*q,ang+spread*RNG.uniform(.2,1),
                              .015+i*.0015,'HandPolish',24)
                for i in range(41):
                    u=RNG.uniform(-.75,.75)+ang
                    arc_strip(a,0,0,RNG.uniform(15.53,18.08),RNG.uniform(.031,.13),u,u+RNG.uniform(.09,.41),
                              .054,RNG.choice(['Alloy','Dull','Rub']),8)
        for i in range(11):
            q=radians(i*25-125)
            a.mark(19*sin(q),19*cos(q),.072,3.84 if i%5==0 else 2.3,.66 if i%5==0 else .46,q,'Print')
        if j==1:
            witness_mark(a)
        a.turn(0,0,[(-1,10.23),(.92,10.34),(1.48,9.7)],'Blued')
        a.turn(0,0,[(.34,8.),(3.,8.)],'Alloy',6,t,False,False)
        height=22.1 if j!=2 else 19.1
        cap='Slate' if j==2 else 'Knob'
        if j==2:
            a.turn(0,0,[(1.57,14.8),(2.21,15.21),(3.34,15.21),(3.64,14.95),
                        (5.51,13.26),(6.12,12.41)],'Blued',64)
            fluted(a,[(4.8,12.2,.2),(5.2,12.64,.73),(6.2,13.,1.),(16.4,12.67,1.),
                      (18.4,12.11,.39),(18.9,11.32,.0)],'Slate',12,1.39,.46+t)
            a.turn(0,0,[(18.65,10.4),(18.98,10.16),(19.11,9.6)],'Slate',56)
        else:
            a.turn(0,0,[(1.72,14.9),(2.35,15.59),(3.09,15.61),(4.43,15.16),(5.,13.6),
                         (7.5,13.21)],cap,64)
            fluted(a,[(4.7,13.45,.0),(5.9,13.61,.39),(6.8,13.73,1.),(19.55,12.71,1.),
                      (20.46,12.25,.65),(21.47,11.33,.0),(21.92,10.49,.0)],cap,38,.714,t)
            a.turn(0,0,[(21.8,9.37),(22.09,9.27),(22.22,8.89)],'Bakelite',56)
            a.turn(0,0,[(21.8,9.95),(22.,9.95),(22.08,9.71),(22.,9.63),(21.8,9.63)],'Blued',56,close=True)
        a.mark(6.7*sin(t),6.7*cos(t),height+.16,8.55,1.41,t,'White')
        if j<2:
            a.mark(14.23*sin(t),14.23*cos(t),5.09,2.3,1.51,t,'Oxide' if j==1 else 'White')
        for i in range(36):
            u=RNG.uniform(0,tau)
            radius=RNG.uniform(9.94,10.68)
            flake(a,RNG,radius*sin(u),radius*cos(u),height+.036,RNG.uniform(.09,.76),
                  RNG.uniform(.04,.19),-u,RNG.choice(['Dust','Rub','Dull']))
        a.make('Gain',x,z)
    label('GAIN',-44,-127.24,.08,5.6)
    label('ZERO',54,-127.24,.08,5.6)

def toggles():
    for x,z,s in SWITCHES:
        a=Part()
        if s==1:
            arc_strip(a,0,0,12.15,1.79,-2.1,-.54,.044,'Rub')
            arc_strip(a,0,0,11.77,1.14,-2.07,-.86,.069,'Alloy')
            for i in range(76):
                t=RNG.uniform(-2.35,-.51)
                arc_strip(a,0,0,RNG.uniform(10.85,12.96),RNG.uniform(.06,.44),
                          t,t+RNG.uniform(.07,.4),.084,RNG.choice(['Dull','Nickel','Alloy']),5)
        a.turn(0,0,[(-1.,11),(1.4,11),(1.7,10.5)],'Blued')
        a.turn(0,0,[(1.5,9.73),(1.84,10.),(4.4,10),(5.2,9.2)],'Alloy',6,.32*s,False,False)
        shaft=[(5.,6.54)]
        for i in range(4):
            d=5.07+i*.725
            shaft.extend([(d,6.36),(d+.25,6.72),(d+.43,6.72),(d+.66,6.36)])
        a.turn(0,0,shaft+[(8.21,6.43),(8.76,6.22),(9.,5.72)],'Nickel',36)
        a.turn(0,0,[(8.9,5.3),(9.2,5.2),(9.6,4.8)],'Seal')
        a.turn(0,0,[(9.4,4.45),(10.06,4.22),(10.21,3.9)],'Blued')
        a.make('BatNut',x,z)
        a=Part()
        a.turn(0,0,[(0.,3.15),(8,2.5),(17.,3.47),(22.,3.81),(23.,3.72),(24.2,3.16),
                    (24.79,2.47),(25.11,1.42),(25.17,.76)],'Nickel',44)
        a.make('Bat',x,z,7.77).rotation_euler.x=-s*.49
    label('RUN',-43,-192,.08,5.)


def jack_sleeves(x,z,j):
    if j:
        ma=finish('OldIvory','#92948E',.382,0.,.09)
        craft.vary(ma,hue=.007,value=.23,rough=.113,scale=245.,seed=13)
    shell='OldIvory' if j else 'Jack'
    a=Part()
    a.turn(0,0,[(-.53,10.23),(1.28,10.26),(1.59,10.02)],'Seal',48)
    a.turn(0,0,[(1.39,9.96),(1.72,9.88),(2.03,9.24),(2.08,8.67)],'Alloy',48)
    a.turn(0,0,[(1.95,8.52),(2.43,9.15),(4.23,9.15),(4.72,8.36)],'Nickel',6,.13+j,False,False)
    a.turn(0,0,[(4.32,7.18),(4.91,7.33),(5.52,7.94),(7.15,7.96),
                 (7.94,7.86),(8.48,7.28),(8.58,6.72)],'Oxide' if not j else 'Seal',56)
    a.turn(0,0,[(8.46,6.17),(9.18,6.21),(9.33,6.02)],'Nickel',48)
    a.turn(0,0,[(9.,5.95),(9.71,6.48),(10.28,6.49),(10.56,6.27),
             (10.94,6.),(16.,6.13),(16.52,6.47),(17.29,6.56),(17.69,6.43),
             (18.96,6.23),(21.62,5.92),(23.55,5.67),(23.93,5.46)],shell,56)
    for i in range(4):
        d=11.38+i*1.29
        r=6.13+i*.034
        a.turn(0,0,[(d-.27,r-.16),(d,r+.32),(d+.33,r+.31),(d+.57,r-.16)],shell,48)
    # The ferrule turns over a tired rubber cord grip. One still shows
    # plating, with a narrow line of brass at its edge.
    a.turn(0,0,[(20.47,5.87),(20.61,6.08),(20.81,6.25),(21.02,6.26),
                (21.95,6.13),(22.24,6.11),(22.43,5.98),(22.48,5.67),
                (20.47,5.6)],'Nickel' if j else 'Bronze',64,close=True)
    a.turn(0,0,[(21.13,6.18),(21.22,6.28),(21.46,6.25),(21.57,6.04),
                (21.16,6.02)],'Bronze' if j else 'Blued',48,close=True)
    # Strain relief behind the jacket and a dark fillet around the wire.
    a.turn(0,0,[(23.46,5.52),(24.11,5.56),(24.4,5.22),(24.49,4.94),
                (25.86,4.93),(26.2,4.81),(26.27,4.57)],'Seal',48)
    # Washer left bright where a box spanner scraped the paint back.
    rng=Random(SEED+885+j)
    for i in range(17):
        t=rng.gauss(-.53 if not j else .94,.45)
        r=rng.gauss(10.95,.47)
        flake(a,rng,r*sin(t),r*cos(t),.076,rng.uniform(.47,2.14),
              rng.uniform(.11,.52),-t,rng.choice(['Zinc','Primer','Rub','Alloy']))
    put_inspection_marks(a,j)
    a.make('Sleeve',x,z)

def put_inspection_marks(a,j):
    # Nicks in the paint by the socket and tooth marks on the washer.
    rng=Random(j+727)
    for i in range(55):
        phi=rng.uniform(0,tau)
        arc_strip(a,0,0,rng.uniform(10.32,11.64),rng.uniform(.036,.23),phi,
                  phi+rng.uniform(.012,.18),.049,rng.choice(['Alloy','Dull','Dust']),6)
    for i in range(8):
        th=rng.gauss(2.5,.04)
        flake(a,rng,11.68*sin(th),11.68*cos(th),.050,rng.uniform(.16,2.36),
              rng.uniform(.069,.31),pi/2-th,rng.choice(['Alloy','Dull']))

def binding_post(u,v,j):
    a=Part()
    a.turn(0,0,[(-.4,10.92),(1.7,10.88),(1.87,10.64)],'Blued')
    mat='Seal' if j else 'Oxide'
    a.turn(0,0,[(1.68,9.5),(3.32,9.5),(3.7,9.17),(5.1,8.43),(7.42,8.),(8,7.46)],mat)
    a.turn(0,0,[(7.4,6.45),(8.27,6.78),(8.65,6.64),(10.4,6.64),(10.7,6.96)],'Bronze')
    a.turn(0,0,[(10.4,8.6),(10.87,9.03),(11.56,9.14),(16.,8.7)],mat)
    fluted(a,[(11.41,9.1,.31),(12.22,9.45,1.),(19.06,9.26,1.),(19.58,9.11,.12),
              (20.73,8.6,0.),(21.14,8.09,0.)],mat,28,.47)
    a.turn(0,0,[(20.91,6.31),(21.36,6.43),(22.48,6.24),(22.57,5.93)],'Bronze')
    a.turn(0,0,[(22.29,5.97),(23.,5.86),(25.,5.56),(25.34,5.12)],'Screen')
    a.make('Patch',u,v)

def return_path(j):
    x,z,u,v=RETURNS[j]
    # Change of curvature at the ferrules, then a slight gravitational droop.
    # The inside lead stays behind the outside one. Tangents match at joins.
    if j==0:
        return [
            ((x,z,21.), (x,z,40.2), (x-1.,z-10.3,50.6), (x+1.,z-28.,50.6)),
            ((x+1.,z-28.,50.6), (x+6.,z-72.25,50.6), (108.,-125.,45.), (105.,-179.,45.)),
            ((105.,-179.,45.), (102.,-233.,45.), (120.,-295.,46.), (35.,-302.7,44.7)),
            ((35.,-302.7,44.7), (-2.,-306.05,44.13), (u,-295.,46.7), (u,-275.,46.7)),
            ((u,-275.,46.7), (u,-262.,46.7), (u,v,35.), (u,v,22.))]
    return [
        ((x,z,21.),(x,z,36.),(x-2.3,z-9.,43.),(x-6.,z-22.,43.)),
        ((x-6.,z-22.,43.),(x-13.4,z-48.,43.),(75.,-127.,36.),(78.,-164.,36.)),
        ((78.,-164.,36.),(81.,-201.,36.),(89.,-269.,37.),(32.,-278.,42.)),
        ((32.,-278.,42.),(21.,-279.74,42.96),(14.,-277.,43.5),(6.,-271.,43.5)),
        ((6.,-271.,43.5),(-2.,-265.,43.5),(u,v,36.),(u,v,22.))]

def jacket_points(j,samples):
    # Parallel transport a frame around each run, including both plugs.
    ref=Vector((1,0,0))
    length=0.
    last=None
    path=return_path(j)
    for i,span in enumerate(path):
        q,r,s,t=map(Vector,span)
        for k in range(samples+(i==len(path)-1)):
            b=k/samples
            c=1.-b
            p=q*(c**3)+r*(3*c*c*b)+s*(3*c*b*b)+t*(b**3)
            axis=((r-q)*c*c+(s-r)*(2*b*c)+(t-s)*b*b).normalized()
            up=axis.cross(ref).normalized()
            ref=up.cross(axis)
            if last is not None: length+=(p-last).length
            last=p
            yield (p,ref,up,length)

def bend_reliefs():
    """The short ends stay seated in the plugs. The damaged lead has
    a moulded sleeve, the other retains its close-wound spring."""
    from bisect import bisect
    finish('Boot','#383436',.39,.04,.16)
    finish('Spring','#AAA69D',.32,.82)
    tooth('Boot',1780,.029)
    craft.vary(M['Spring'],value=.22,rough=.15,scale=460.,seed=294)
    for j in (0,1):
        path=[]
        for p in jacket_points(j,96):
            path.append(p)
            if p[3]>16: break
        lengths=[p[3] for p in path]
        def section(L):
            i=bisect(lengths,L)
            t=(L-lengths[i-1])/(lengths[i]-lengths[i-1])
            return [path[i-1][k].lerp(path[i][k],t) for k in range(3)]
        a=Part()
        if not j:
            rings=[]
            profile=[(3.08,5.12),(3.46,5.46),(4.14,5.74),(5.64,5.68),
                     (5.88,5.39),(6.05,5.03),(6.45,5.03),(6.57,5.4),
                     (6.79,5.47),(7.64,5.36),(7.8,5.02),(7.94,4.91),
                     (8.32,4.91),(8.51,5.19),(8.77,5.24),(9.46,5.16),
                     (9.86,4.96),(9.98,4.79),(9.96,4.25)]
            for L,r in profile:
                p,u,v=section(L)
                rings.append([tuple(p+r*(u*cos(tau*k/48)+v*sin(tau*k/48))) for k in range(48)])
            a.skin(rings,'Boot')
            a.make('CordGrip')
        else:
            turns=[]
            # Relax the pitch beyond the metal crimp. The last turn
            # closes on the PVC before the free span begins to flex.
            for k in range(337):
                t=k/336.
                phi=tau*(.72+7.*t)
                p,u,v=section(3.34+8.24*t+1.37*t*t)
                radial=u*cos(phi)+v*sin(phi)
                axis=u.cross(v)
                centre=p+radial*(5.01+.058*sin(2.16*phi)-.23*t**14)
                turns.append([tuple(centre+.445*(radial*cos(tau*i/10)-axis*sin(tau*i/10)))
                              for i in range(10)])
            a.skin(turns,'Spring')
            a.make('AntiKink')

def cable_code(a,runs):
    # The inner cable has two ink rings on a shrunken piece of linen tube.
    # Describe the ferrule on the centreline, so the two cables and marker
    # still move as two lengths of wire. Distances start inside the plugs.
    from bisect import bisect
    samples=list(jacket_points(1,60))
    lengths=[row[-1] for row in samples]
    finish('Cambric','#988F78',.55)
    finish('Stamp','#424041',.52)
    s=FinishMap('Cambric')
    fibre=s.blend(s.noise(326.,3.7),s.noise(1530.,2.34),.64)
    s.send('Base Color',s.mix(s.lerp(fibre,.26,.64,0.,1.),'#655D51','#ADA38E'))
    s.height(fibre,.097,.47)
    cross=[(44.31,4.31),(44.37,4.71),(44.87,4.92),(45.76,4.87),
           (47.3,4.81),(48.6,4.76),(50.46,4.77),(51.6,4.76),(54.,4.84),
           (56.7,4.89),(58.61,5.01),(59.34,4.96),(59.67,4.72),(59.7,4.39)]
    rings=[]
    for L,r in cross:
        ring=[]
        for k in range(36):
            phi=tau*k/36
            crease=.21*sin(5.*phi)+.36*cos(2.*phi+.16*L)
            along=L+.67*cos(phi+.07*L)+.13*crease
            i=bisect(lengths,along)
            t=(along-lengths[i-1])/(lengths[i]-lengths[i-1])
            p,ref,up=[samples[i-1][k].lerp(samples[i][k],t) for k in range(3)]
            radius=r+.096*crease+.047*cos(3.*phi+.096*L)
            ring.append(tuple(p+radius*(ref*cos(phi)+up*sin(phi))))
            runs.append(-along)
        rings.append(ring)
    mats=['Stamp' if i in (4,6) else 'Cambric' for i in range(len(rings))]
    a.skin(rings,mats,close=True)

def cable_flex(obj,j,runs):
    """Small lateral tremor of two dissimilar PVC loops due to the drive.
    Zero displacement inside the sleeves and on both ends of the splice.
    """
    basis=obj.shape_key_add(name=PFX+'AtRest')
    keys=obj.data.shape_keys
    keys.name=PFX+'Flex'+str(j)
    end=max(abs(v) for v in runs)
    # Half wave across each U with a small torsional component. This is a
    # near-steady aircraft. Peak excursions are only a couple of mm.
    flex=obj.shape_key_add(name=PFX+'Lateral')
    rock=obj.shape_key_add(name=PFX+'Outboard')
    for idx,value in enumerate(runs):
        L=abs(value)
        attach=14. if j else 45.
        t=max(0.,min(1.,(L-attach)/(end-attach-14.)))
        weight=sin(pi*t)**1.16
        width=1.69 if j else 2.11
        p=basis.data[idx].co
        flex.data[idx].co=p+Vector(vtx(width*weight,.27*weight*sin(t*tau),.31*weight))
        rock.data[idx].co=p+Vector(vtx(.43*weight*sin(t*tau),-.11*weight,1.12*weight))
    for k in (flex,rock):
        k.slider_min=-1.
    for f in range(-4,853,2):
        # Small rattle on the first few reversals, then the much slower load
        # after the unseen time cut. The two sides never swing in lockstep.
        phase=base.scan_phase(f)-.97*j-.72
        drive=.46 if f<base.CUT else .096
        ripple=.22+.21*exp(-((f-78.)/16.)**2)
        flex.value=(drive*sin(phase)+ripple*sin(f*(.416+.068*j)+j+1.93)
                    +.085*cos(f*.848+.44*j))
        rock.value=.34*sin(f*(.524+.093*j)+.9)+.19*cos(.175*f-j)+.17*sin(phase+.38)
        flex.keyframe_insert('value',frame=f)
        rock.keyframe_insert('value',frame=f)
    base.sequence(keys)

def lead(j):
    r=base.LEAD_D*500
    a=Part()
    rings=[]
    runs=[]
    for p,ref,up,L in jacket_points(j,CORD_STEPS):
        ring=[]
        for k in range(24):
            phi=tau*k/24
            radius=r*(1.+.009*cos(2.*phi+.036*L)+.004*sin(.16*L))
            ring.append(tuple(p+radius*(ref*cos(phi)+up*sin(phi))))
        rings.append(ring)
        runs.extend([L if not j else -L]*len(ring))
    a.skin(rings,'testlead')
    if j: cable_code(a,runs)
    ob=a.make('Return')
    data=ob.data.attributes.new(PFX+'RunMM','FLOAT','POINT')
    data.data.foreach_set('value',runs)
    cable_flex(ob,j,runs)

def cord_wear():
    # Slight pinching and transfer of adhesive where the cotton has
    # pulled back. The second return carries only the original PVC finish.
    ma=M['testlead']
    n=ma.node_tree
    p=craft.principled(ma)
    dist=n.nodes.new('ShaderNodeAttribute')
    dist.attribute_name=PFX+'RunMM'
    run=dist.outputs['Fac']
    co=n.nodes.new('ShaderNodeTexCoord').outputs['Object']
    grit=craft._noise(n,1770,2.8,coords=co).outputs[0]
    drag=craft._noise(n,770,3.2,coords=scaled(n,co,(1.44,1.2,.43))).outputs[0]
    q=craft._math(n,'ADD',craft._math(n,'MULTIPLY',drag,.59),
                   craft._math(n,'MULTIPLY',grit,.41))
    start=remap(n,run,33.,38.,0.,1.)
    end=remap(n,run,41.,47.5,1.,0.)
    mask=craft._math(n,'MULTIPLY',start,end)
    dirt=craft._math(n,'MULTIPLY',mask,remap(n,q,.47,.71,0.,.92))
    color=craft._source(n,p.inputs['Base Color'])
    n.links.new(craft._mix_color(n,dirt,color,shared._linear('#594637')),p.inputs['Base Color'])
    n.links.new(remap(n,dirt,0.,1.,.19,.015),p.inputs['Coat Weight'])
    bump=n.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.000084
    bump.inputs['Strength'].default_value=.44
    # The inner return was handled less. Matt patches along the outside of
    # the older PVC where it rubbed a cable cleat before the bench test.
    s=FinishMap('testlead')
    dry=s.noise(187,3.,(2.21,1.,.32))
    # Dark transfer at the two exits follows the line of the plugs.
    grip=s.lerp(run,9.55,13.38,1.,0.)
    coil=s.lerp(run,-15.17,-12.38,0.,1.)
    contact=s.times(s.times(grip,coil),s.lerp(q,.35,.68,.37,.87))
    s.send('Base Color',s.mix(contact,s.current('Base Color'),'#472C26'))
    grey=s.lerp(run,-3.2,-.9,.18,.0)
    scuff=s.times(s.lerp(dry,.51,.74,.0,.44),s.lerp(run,28.,77.,.0,1.))
    s.send('Base Color',s.mix(s.plus(grey,scuff),s.current('Base Color'),'#996044'))
    s.send('Roughness',s.lerp(s.blend(q,dry,.62),.29,.71,.28,.56))
    n.links.new(s.plus(dirt,s.times(.27,q)),bump.inputs['Height'])
    n.links.new(bump.outputs['Normal'],p.inputs['Normal'])

def friction_tape():
    """Cotton backing. Fairly polished on the stretched portions, more
    absorbent in the open weave at the edges. Coordinates follow the strip.
    """
    ma=finish('Friction','#585148',.48,.012,.063)
    n=ma.node_tree
    p=craft.principled(ma)
    def add(x,y): return craft._math(n,'ADD',x,y)
    def mul(x,y): return craft._math(n,'MULTIPLY',x,y)
    uv=n.nodes.new('ShaderNodeAttribute')
    uv.attribute_name=PFX+'Cotton'
    co=uv.outputs['Vector']
    xyz=n.nodes.new('ShaderNodeSeparateXYZ')
    n.links.new(co,xyz.inputs[0])
    x,y=xyz.outputs[0],xyz.outputs[1]
    wear=remap(n,craft._math(n,'ABSOLUTE',y),.0037,.0049,0.,1.)
    fleck=craft._noise(n,1020,2.3,coords=co).outputs[0]
    stains=craft._noise(n,272,3.4,coords=scaled(n,co,(.46,1.,1.))).outputs[0]
    # Individual yarns on the outside of the bend have been scuffed flat.
    warp=craft._math(n,'SINE',add(mul(x,15640),mul(fleck,5.1)))
    weft=craft._math(n,'SINE',add(mul(y,18530),mul(stains,7.4)))
    snag=craft._noise(n,1320.,2.6,coords=scaled(n,co,(.19,1.3,1.))).outputs[0]
    depth=remap(n,snag,.30,.69,.066,.203)
    threads=add(add(mul(fleck,.47),mul(stains,.22)),mul(mul(warp,weft),depth))
    tint=add(threads,mul(wear,.077))
    n.links.new(craft._mix_color(n,remap(n,tint,.12,.70,.0,1.),shared._linear('#16171B'),
                                 shared._linear('#796F61')),p.inputs['Base Color'])
    n.links.new(remap(n,tint,.12,.64,.34,.74),p.inputs['Roughness'])
    p.inputs['Sheen Weight'].default_value=.086
    bump=n.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.000155
    bump.inputs['Strength'].default_value=.37
    n.links.new(threads,bump.inputs['Height'])
    n.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    finish('TapeEdge','#82755F',.69)
    finish('Gum','#645038',.54,.02)
    finish('Fray','#AE9F80',.77)

def tape_section():
    # Width and the two faces of the cloth. A turn climbs over the
    # previous one at the left and presses into the PVC at the right.
    profile=[(-4.89,.61,.43),(-4.76,.74,.34),(-4.39,.78,.33),
             (-2.48,.66,.28),(-1.05,.65,.24),(-.75,.59,.15),
             (-.49,.48,.03),(.12,.39,-.085),(3.7,.33,-.09),
             (4.64,.31,-.08),(4.83,.28,-.05),(4.91,.16,.03)]
    row=[]
    for a,b in zip(profile,profile[1:]):
        steps=1+int((b[0]-a[0])/.52)
        for j in range(steps):
            row.append(tuple(x+(y-x)*j/steps for x,y in zip(a,b)))
    row.append(profile[-1])
    return row

def sleeve_repair():
    """Lapped cotton electrical tape follows the first bend. Last edge lifts."""
    from bisect import bisect
    a=Part()
    friction_tape()
    rng=Random(SEED+111)
    r=base.LEAD_D*500.
    path=[]
    for row in jacket_points(0,85):
        path.append(row)
        if row[3]>61: break
    lens=[row[3] for row in path]
    # Resample the spine by length to keep the pitch constant in a bend.
    def pt(L,phi,radius):
        j=bisect(lens,L)
        t=(L-lens[j-1])/(lens[j]-lens[j-1])
        p,u,v=[path[j-1][k].lerp(path[j][k],t) for k in range(3)]
        return tuple(p+radius*(u*cos(phi)+v*sin(phi)))
    # Pressed-in wrap under the exposed trailing edge.
    a.skin([[pt(L,tau*k/36,r+.098) for k in range(36)] for L in range(21,33)],'Gum',cap=False)
    row=tape_section()
    folds=[(y,g) for y,h,g in row]+[(y,h) for y,h,g in reversed(row)]
    loops=[]
    coords=[(0.,0.,0.)]*len(a.v)
    # Start underneath and finish with the torn end on the outside of the
    # elbow. Trace the same puckers across the edges of successive laps.
    def shape(u,y,h):
        phi=4.05+u*tau*TAPE_TURNS
        tail=max(0.,1.-(1.-u)*22.)**2
        tear=-.064*y+.038*sin(4.71*y)+.055*sin(1.13*y)+.022*sin(16.*y)
        phi+=tail*tear
        centre=14.61+u*22.42+.63*sin(7.95*u)-.71*sin(2.23*u)
        fold=sin(phi*2.5+y*.43)
        skew=.6*sin(phi+.41)+.13*fold+.48*sin(phi*.71-.2)
        L=centre+y*(1.+.056*sin(1.63*phi))+.052*sin(14.*phi)+skew
        pinch=(.5+.5*sin(5.3*phi-.29*y))**11
        tuck=.112*pinch+.053*fold+.042*sin(phi*7.+.74*y)
        lift=tail*(.16+.41*((y-3.25)/8.)**2+.09*cos(y*2.1))
        h=.76*h+tuck+lift+.061*sin(3.1*phi+.14*L)
        return pt(L,phi,r+h)
    for j in range(TAPE_STEPS+1):
        u=j/TAPE_STEPS
        loops.append([shape(u,y,h) for y,h in folds])
        coords.extend([(tau*r*TAPE_TURNS*u*MM,y*MM,0.) for y,h in folds])
    # Counterclockwise in (length, radius). The normal follows the wrap.
    first=len(a.f)
    start=len(a.v)
    a.skin(loops,'Friction',cap=False)
    m=len(folds)
    a.mats.append('TapeEdge')
    for i in range(len(loops)-1):
        for j in (m-1,m-2,m//2-1):
            a.indices[first+i*m+j]=a.mats.index('TapeEdge')
        for j in range(m//2-1):
            a.indices[first+i*m+j]=a.mats.index('Gum')
    # Cross-cut each little span so the tear does not bridge a crease.
    for j in range(m//2-1):
        f=(j,j+1,m-2-j,m-1-j)
        a.face([start+k for k in f[::-1]],'Gum')
        a.face([start+TAPE_STEPS*m+k for k in f],'TapeEdge')
    ob=a.make('FieldSplice')
    data=ob.data.attributes.new(PFX+'Cotton','FLOAT_VECTOR','POINT')
    data.data.foreach_set('vector',[v for uvw in coords for v in uvw])
    # The short ends of the backing fibres curl away from the tear. Work
    # from the existing points so the roots follow the buckled cloth.
    loose=Part()
    for j in range(TORN_THREADS):
        i=rng.randint(m//2,m-2)
        u=rng.random()
        def root(row):
            return Vector(row[i]).lerp(Vector(row[i+1]),u)
        p=root(loops[-1])
        direct=(p-root(loops[-3])).normalized()
        across=(Vector(loops[-1][i])-Vector(loops[-1][i+1])).normalized()
        norm=direct.cross(across).normalized()
        length=min(1.69,.154+rng.expovariate(2.17))
        width=rng.uniform(.019,.064)
        bend=rng.uniform(-.83,.84)
        turn=rng.uniform(-.44,.58)
        mat=rng.choice(['Fray','Lint','Fibre','TapeEdge'])
        for k in range(5):
            t=k*.25
            x=p+length*(direct*(t-.1)+norm*bend*t*t+across*turn*t*t)
            w=across*width*(1.-.67*t)
            idx=len(loose.v)
            loose.v.extend((tuple(x-w),tuple(x+w)))
            if k: loose.face((idx-2,idx-1,idx+1,idx),mat,True)
    loose.make('TornEnds')

def patch_leads():
    cord_wear()
    bend_reliefs()
    for j,(x,z,u,v) in enumerate(RETURNS):
        jack_sleeves(x,z,j)
        binding_post(u,v,j)
        lead(j)
    sleeve_repair()

def build():
    global COL,M,RNG
    M={}
    RNG=Random(SEED)
    COL=bpy.data.collections.new('PANEL')
    bpy.context.scene.collection.children.link(COL)
    materials()
    module()
    sheet_finish()
    former_badge()
    fasteners()
    mounting()
    black_enamel()
    ink_tooth()
    guard_lens()
    seat_wear()
    lacquer_marks()
    locking_washers()
    inspection_lacquer()
    polish_material()
    spindle_wear()
    lens_scuffs()
    pot_edges()
    meter()
    fuse_holders()
    gain_controls()
    toggles()
    patch_leads()
