"""TERN forward observatory. +Y into the light, Z up.
All dimensions in metres. Each Batch bakes one subassembly in world coordinates,
with keyed assemblies pivoting about their mounts. The optical skins belong to GLASS.

Start at build() below. For S4, see crown(), lockwire(), rail(), insulation()
and round_shutter(). The output spindle in shutter_index() tracks the lid.
For S5, check pane_id(), latch(), cabin_tie_downs(), caulking() and dust_cap().
Curves are the built-in font, all motion is keyed.
Surface grain is in object space and follows the moving lid.
"""
import math, random
from math import sin,cos,pi,sqrt,radians,atan2
from mathutils import Vector as V, Matrix
import bpy
import base
import craft

# Pane and corner indexes are zero based. Printed IDs are one based.
SEED=10317
CLOTH_SEED=SEED+800
GRIP_SEED=SEED
CROOKED_TABS={(0,3),(0,2),(2,1),(5,3)}
PUCKERS={(2,1),(5,3)}
RAIL_REPLACEMENT=2
CAP_REPLACEMENT=(2,1)
REPAIRED_PANE=2
HEAT_TINT=3
LID_HINGE_X=.096
SIDE_HINGE_X=.292
LID_RIVETS=72
SILL_PANELS=12
LID_KEYS=((-9,-8.25),(1,-8.0),(27,-5.65),(54,-1.68),(73,.035),(81,-.013),(89,0.))

PANES=6
N_CROWN=384
N_SKIRT=144
SCREWS_TOP=28
SCREWS_SIDE=14
LAPS=4
FOLDS=7
TRACK_COUNT=2
Y0=base.SILL
H=base.CROWN_Y
CLEAR=base.CLEAR_R
LO,HI,Q=base.T_LO,base.T_HI,base.Q_MAX
A,B=base.HEX_A,base.HEX_B
L=math.hypot(A-B,H-Y0)
DEPTH=.103
LID=V(base.SHUTTER_POS)+V((0,.043,0))
AXIS=V((0,H+.078,.717))
X=V((1,0,0)); Y=V((0,1,0)); Z=V((0,0,1))
O=V()
TAU=2*pi
M={}


# Local coordinates and mesh construction

def radial(a):
    return X*cos(a)+Z*sin(a)


def tangent(a):
    return -X*sin(a)+Z*cos(a)


def side(i):
    """Local UV right handed on pane, V increases toward skirt."""
    r=radial(i*pi/3)
    return V(base.side_point(i,0,0)), tangent(i*pi/3), (r*(A-B)-Y*H)/L, (r*H+Y*(A-B))/L


def corner(i,inner=False):
    a=(i+.5)*pi/3
    r=radial(a); u=tangent(a)
    dr=(A-B)/cos(pi/6)
    length=math.hypot(dr,H)
    v=(r*dr-Y*H)/length
    n=u.cross(v)
    return (r*(A-(DEPTH*L/H if inner else 0))/cos(pi/6),u,v,n),length


def at(f,u,v,h=0):
    p,x,y,z=f
    return p+x*u+y*v+z*h


def place(p,x,y):
    return p,x,y,x.cross(y)


def turn(f,u,v,h,a=0):
    p,x,y,z=f
    return at(f,u,v,h),x*cos(a)+y*sin(a),y*cos(a)-x*sin(a),z


def circle(r,n,a=0):
    return [(cos(i*TAU/n+a)*r,sin(i*TAU/n+a)*r) for i in range(n)]


def fillet(poly,r,n=5):
    """Tangent circular rounds, CCW polygon, in-plane coordinates."""
    result=[]
    for j,v in enumerate(poly):
        c=V(v)
        prev=(V(poly[j-1])-c).normalized()
        nxt=(V(poly[(j+1)%len(poly)])-c).normalized()
        bis=(prev+nxt).normalized()
        ang=prev.angle(nxt)
        centre=c+bis*r/sin(.5*ang)
        start=atan2(prev.x,-prev.y)
        for k in range(n+1):
            a=start+(pi-ang)*k/n
            result.append((centre.x+r*cos(a),centre.y+r*sin(a)))
    return result


def rect(w,d,r=0,n=2):
    pts=[(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]
    return fillet(pts,r,n) if r>0 else pts


class Batch:
    """Join fasteners by mechanical part, keep the parent units individually editable."""
    def __init__(self,name):
        self.name='DOME_'+name
        self.xyz=[]; self.faces=[]; self.mi=[]; self.sm=[]; self.slots={}
    def row(self,pts):
        i=len(self.xyz)
        self.xyz.extend(pts)
        return list(range(i,len(self.xyz)))
    def face(self,inds,m,smooth=False):
        self.faces.append(inds)
        self.mi.append(self.slots.setdefault(m,len(self.slots)))
        self.sm.append(smooth)
    def strip(self,a,b,m,smooth=True,closed=True):
        for k in range(0 if closed else 1,len(a)):
            self.face((a[k-1],a[k],b[k],b[k-1]),m,smooth)
    def loft(self,rows,mat,closed=False,cap=False,smooth=True):
        # Increasing height for solids, CCW in (radius, height) for rings.
        rings=[self.row(rr) for rr in rows]
        for j in range(len(rings) if closed else len(rings)-1):
            self.strip(rings[j],rings[(j+1)%len(rings)],mat[j] if isinstance(mat,list) else mat,smooth)
        if cap:
            self.face(rings[0][::-1],mat[0] if isinstance(mat,list) else mat)
            self.face(rings[-1],mat[-1] if isinstance(mat,list) else mat)
    def profile(self,f,outline,coords,mat,solid=False,smooth=True):
        self.loft([[at(f,x,y,h) for x,y in outline(r)] for r,h in coords],mat,not solid,solid,smooth)
    def lathe(self,f,coords,mat,n=24,solid=False,angle=0):
        self.profile(f,lambda r:circle(r,n,angle),coords,mat,solid,n>8)
    def box(self,f,w,d,h,m,b=.001,r=0,n=2):
        b=min(b,w*.22,d*.22,h*.4)
        def outline(e):
            return rect(w+2*e,d+2*e,max(.0001,r+e) if r else 0,n)
        coords=[(-b,-h/2),(0,-h/2+b),(0,h/2-b),(-b,h/2)] if b else [(0,-h/2),(0,h/2)]
        self.profile(f,outline,coords,m,True,bool(r))
    def pin(self,a,b,r,m,n=12,r2=None,bevel=0):
        z=(b-a).normalized()
        x=z.orthogonal().normalized()
        f=(a,x,z.cross(x),z)
        l=(b-a).length
        t=r if r2 is None else r2
        q=bevel
        self.lathe(f,[(r-q,0),(r,q),(t,l-q),(t-q,l)] if q else [(r,0),(t,l)],m,n,True)
    def done(self,pivot=None):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.xyz,[],self.faces)
        for k in self.slots:
            me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.sm)
        if 'cloth' in self.slots or 'patch' in self.slots:
            x,y,z=side(int(self.name[5:7])-1)[1:] if self.name[5:7]!='07' else (X,Z,Y)
            attr=me.attributes.new('DOME_cloth_m','FLOAT_VECTOR','POINT')
            attr.data.foreach_set('vector',[float(v.dot(a)) for v in self.xyz for a in (x,y,z)])
        me.update()
        me.set_sharp_from_angle(angle=radians(32))
        ob=bpy.data.objects.new(self.name,me)
        COL.objects.link(ob)
        if pivot is not None:
            me.transform(Matrix.Translation(-pivot))
            ob.location=pivot
        return ob


# Surface finishes

def palette():
    def make(k,c,metal,rough,grain=0):
        m=bpy.data.materials.new('DOME_'+k)
        m.diffuse_color=(*c,1)
        m.use_nodes=True
        p=craft.principled(m)
        p.inputs['Base Color'].default_value=(*c,1.)
        p.inputs['Metallic'].default_value=metal
        p.inputs['Roughness'].default_value=rough
        if grain and k not in {'silver_ink','primer','chromate','lacquer','checking_blue','residue','vinyl'}:
            craft.vary(m,hue=.007, value=.175, rough=.18, scale=grain, seed=len(M)+1)
        M[k]=m
    make('forging',(.171,.165,.145),.68,.39,7)
    make('band',(.175,.178,.178),.72,.33,14)
    make('turned',(.465,.448,.423),.82,.30,26)
    make('jaws',(.281,.271,.248),.72,.36,16)
    make('nickel',(.52,.524,.522),.64,.28)
    make('parker',(.104,.109,.116),.73,.32)
    make('gunmetal',(.179,.18,.175),.77,.35,8)
    make('seal',(.022,.023,.025),.04,.59,18)
    make('oxide',(.184,.048,.022),.1,.51,19)
    make('dark',(.035,.042,.053),.32,.44,15)
    make('liner',(.034,.045,.058),.18,.71,8)
    make('tired',(.055,.049,.048),.17,.65,10)
    make('cab',(.204,.196,.175),.32,.44,9)
    make('cloth',(.246,.239,.211),.18,.72,8)
    make('patch',(.354,.345,.311),.11,.77,11)
    make('rail',(.33,.215,.087),.79,.29,14)
    make('newrail',(.378,.238,.096),.76,.35,9)
    make('safety',(.698,.156,.019),.08,.55,22)
    make('deep',(.009,.012,.016),.12,.71)
    make('pearl',(.23,.219,.202),.54,.53,5)
    make('satin',(.473,.448,.389),.46,.318,13)
    make('denim',(.034,.094,.184),.19,.62,41)
    make('thread',(.40,.349,.26),.12,.68)
    make('burnish',(.46,.312,.164),.77,.23,23)
    make('label',(.637,.593,.487),.09,.55)
    make('silver_ink',(.366,.333,.271),.38,.47,23)
    make('edge',(.563,.541,.50),.90,.14)
    make('primer',(.073,.062,.052),.39,.63,24)
    make('cab_silver',(.63,.583,.499),.32,.31,21)
    make('head',(.304,.302,.293),.79,.315,20)
    make('chromate',(.19,.146,.086),.69,.42,26)
    make('lacquer',(.308,.091,.03),.35,.43,35)
    make('checking_blue',(.061,.157,.201),.31,.48,41)
    make('residue',(.077,.064,.049),.36,.58,47)
    make('webbing',(.206,.188,.161),.22,.71,39)
    make('vinyl',(.233,.279,.231),.16,.55,17)


class Surface:
    """Small material helper. Distances and texture scales refer to metres."""
    def __init__(self,name):
        self.mat=M[name]
        self.n=self.mat.node_tree
        self.p=craft.principled(self.mat)
        self.c=self.n.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def link(self,n,i,v):
        if isinstance(v,(float,int,tuple,list)):
            n.inputs[i].default_value=v
        else:
            self.n.links.new(v,n.inputs[i])
    def node(self,t,*args,operation=None,output=0):
        n=self.n.nodes.new('ShaderNode'+t)
        if operation is not None:
            n.operation=operation
        for i,a in enumerate(args):
            self.link(n,i,a)
        return n.outputs[output]
    def calc(self,op,*args):
        return self.node('Math',*args,operation=op)
    def scale(self,x,a,b=0):
        return self.calc('MULTIPLY_ADD',x,a,b)
    def vector(self,x,y,z):
        return self.node('CombineXYZ',x,y,z)
    def noise(self,s,d=2.0,c=None):
        n=self.n.nodes.new('ShaderNodeTexNoise')
        self.link(n,'Vector',self.c if c is None else c)
        self.link(n,'Scale',s)
        self.link(n,'Detail',d)
        return n.outputs['Fac']
    def ramp(self,f,stops):
        r=self.n.nodes.new('ShaderNodeValToRGB')
        self.link(r,0,f)
        ramp=r.color_ramp
        for j,(v,c) in enumerate(stops):
            el=ramp.elements[j] if j<2 else ramp.elements.new(v)
            el.position=v
            el.color=(*c,1) if isinstance(c,tuple) else (c,c,c,1)
        return r.outputs[0]
    def multiply(self,t):
        m=self.n.nodes.new('ShaderNodeMixRGB')
        m.blend_type='MULTIPLY'
        self.link(m,0,1.)
        v=self.p.inputs['Base Color']
        self.link(m,1,v.links[0].from_socket if v.is_linked else tuple(v.default_value))
        self.link(m,2,t)
        self.link(self.p,'Base Color',m.outputs[0])
    def bump(self,f,h,strength):
        b=self.n.nodes.new('ShaderNodeBump')
        self.link(b,'Strength',strength)
        self.link(b,'Distance',h)
        self.link(b,'Height',f)
        self.link(self.p,'Normal',b.outputs[0])


def finishes():
    # Light abrasion and the scattered, softening oxide on dissimilar metals.
    for mat,freq,depth,weight in [('forging',360,.00024,.29),('band',410,.00012,.3),
            ('turned',620,.00009,.26),('jaws',400,.000165,.31),('cab',470,.00017,.30),
            ('seal',360,.00018,.35),('liner',210,.00024,.30),('tired',320,.00036,.3)]:
        s=Surface(mat)
        s.bump(s.noise(freq),depth,weight)
        patina=s.noise(39,5)
        s.multiply(s.ramp(patina,[(.26,.78),(.39,.95),(.66,1.04),(.73,1.08)]))
    # The retainer is cut from a single annulus. Change finish around holes
    # by using cutter radius and the actual pitch of the bolt circle.
    s=Surface('gunmetal')
    mathop=s.calc
    split=s.n.nodes.new('ShaderNodeSeparateXYZ')
    s.link(split,0,s.c)
    x,_,z=split.outputs
    r=s.node('VectorMath',s.vector(x,0,z),operation='LENGTH',output=1)
    a=mathop('ARCTAN2',z,x)
    side=s.scale(mathop('COSINE',s.scale(a,SCREWS_TOP/2)),(CLEAR+.051)*2/SCREWS_TOP)
    gap=s.scale(r,1,-(CLEAR+.051))
    radius=s.node('VectorMath',s.vector(gap,side,0),operation='LENGTH',output=1)
    stain=mathop('ADD',radius,s.scale(s.noise(46,5),.014,-.007))
    contact=s.ramp(stain,[(.011,(.29,.27,.26)),(.014,(.66,.58,.51)),(.018,.94),(.024,1.)])
    # A circular cut carries a fine brushed sheen and occasional coarse chatter
    u=s.vector(s.scale(x,16),s.scale(z,16),s.scale(r,387))
    hair=s.noise(1.,1.5,u)
    oxide=s.noise(15,6)
    s.multiply(contact)
    s.multiply(s.ramp(hair,[(.18,.71),(.54,.99),(.82,1.34)]))
    s.multiply(s.ramp(oxide,[(.24,(.61,.55,.49)),(.43,.92),(.64,1.05),(.73,1.11)]))
    s.bump(mathop('ADD',hair,s.scale(s.noise(430),.74)),.000105,.30)
    s.link(s.p,'Roughness',s.scale(mathop('ADD',oxide,hair),.36,-.012))
    # Discoloured primer exposed in patches on the shoulder of the cut.
    # The concentric seat leaves an installation shadow beside the retainer.
    for name,seat in [('forging',CLEAR+.076),('cab',CLEAR+.058)]:
        s=Surface(name)
        split=s.n.nodes.new('ShaderNodeSeparateXYZ')
        s.link(split,0,s.c)
        x,y,z=split.outputs
        r=s.node('VectorMath',s.vector(x,0,z),operation='LENGTH',output=1)
        cut=s.calc('ADD',s.calc('ABSOLUTE',s.scale(r,1,-seat)),s.scale(s.noise(77,4),.008,-.004))
        s.multiply(s.ramp(cut,[(0,(.29,.26,.23)),(.002,.46),(.005,.85),(.01,1.)]))
        abrasion=s.noise(46,4)
        s.multiply(s.ramp(abrasion,[(.24,.73),(.35,.92),(.6,1.04),(.71,1.09),(.81,1.25)]))
        s.link(s.p,'Roughness',s.scale(abrasion,-.35,.57))
    for mat in ['rail','newrail']:
        s=Surface(mat)
        tarnish=s.noise(64,5)
        flecks=s.noise(428,2)
        raised=s.calc('ADD',tarnish,s.scale(flecks,.52,-.26))
        stops=[(.22,(.62,.62,.55)),(.36,.94),(.64,1.07),(.70,(1.12,1.18,1.22)),
               (.774,(1.21,1.64,2.95)),(.85,(1.39,2.01,3.93))]
        if mat=='newrail':
            stops=[(.25,.85),(.66,1.13),(.81,1.4)]
        s.multiply(s.ramp(raised,stops))
        s.bump(raised,.00028,.43)
    # Burnished glove contact breaks through the amber anodising in two bands.
    s=Surface('rail')
    split=s.n.nodes.new('ShaderNodeSeparateXYZ')
    s.link(split,0,s.c)
    x,y,z=split.outputs
    half=s.calc('MINIMUM',s.calc('ABSOLUTE',s.scale(z,1,.084)),s.calc('ABSOLUTE',s.scale(z,1,-.047)))
    palm=s.calc('ADD',s.scale(half,1.,0),s.scale(s.noise(90,4),.095,-.047))
    palm=s.calc('ADD',palm,s.scale(s.calc('ABSOLUTE',s.scale(x,1,-.701)),1.6))
    # Restrict worn metal to the outer face of the main grip.
    u=s.calc('ADD',palm,s.scale(s.calc('ABSOLUTE',s.scale(y,1,-.8435)),3.5))
    s.multiply(s.ramp(u,[(0,(1.39,1.95,4.06)),(.028,(1.32,1.76,3.32)),
                         (.030,(1.24,1.54,2.47)),(.048,(1.085,1.18,1.41)),(.067,1.)]))
    s.link(s.p,'Roughness',s.ramp(u,[(0,.20),(.06,.27),(.09,.35)]))
    for mat in ['cloth','patch']:
        # Woven ceramic cloth, a grid of reinforcement yarns under the seams.
        s=Surface(mat)
        a=s.n.nodes.new('ShaderNodeAttribute')
        a.attribute_name='DOME_cloth_m'
        split=s.n.nodes.new('ShaderNodeSeparateXYZ')
        s.link(split,0,a.outputs['Vector'])
        warp,weft=[s.calc('POWER',s.scale(s.calc('COSINE',s.scale(ax,TAU/.0066)),.5,.5),13)
                   for ax in split.outputs[:2]]
        grid=s.calc('MAXIMUM',warp,weft)
        fine=s.noise(680,2)
        rough=s.noise(66,4)
        weave=s.calc('ADD',s.scale(fine,.42),s.scale(grid,.32))
        s.bump(s.calc('ADD',rough,weave),.00053,.51)
        s.multiply(s.ramp(s.calc('SUBTRACT',rough,s.scale(grid,.051)),[(.28,.85),(.41,.96),(.68,1.06)]))
        s.link(s.p,'Sheen Weight',.12)


# Workshop hardware

def fastener_head(b,f,angle,s,h,metal):
    """Concentric lathe and broach as one shell, blind socket below rim."""
    N=24 if s>.007 else (18 if s>.0059 else 12)
    def hexagon(r):
        points=[]
        vs=circle(r,6,angle)
        for i in range(N):
            j,t=divmod(i,N//6)
            u=t/(N//6)
            points.append(tuple(k*(1-u)+l*u for k,l in zip(vs[j],vs[(j+1)%6])))
        return points
    head=[]
    for r,v,is_hex in ((.98,-.12,0),(1,h-.18,0),(.96,h-.089,0),(.84,h,0),(.46,h,1),
                       (.398,h-.06,1),(.398,h-.32,1)):
        head.append(b.row([at(f,x*s,y*s,v*s) for x,y in (hexagon(r) if is_hex else circle(r,N,angle))]))
    for j,m in enumerate((metal,metal,metal,metal,'band','parker')):
        b.strip(head[j],head[j+1],m,j<3)
    b.face(head[-1],'deep')
    b.face(head[0][::-1],metal)


def screw(b,f,s=.008,metal=None,washer='parker',sunk=False):
    """Turned head, counterbore, and a dark Allen recess. Height in radii."""
    angle=RNG.random()*TAU
    if metal is None:
        metal=RNG.choices(['nickel','turned','jaws','band'],weights=[8,36,4,5])[0]
    if not sunk:
        b.lathe(f,[(1.38*s,-.18*s),(1.38*s,.12*s),(1.26*s,.215*s)],washer,24 if s>.007 else 18,True,angle)
    h=.4 if sunk else .94
    if s==.0088 and metal in ('nickel','turned'):
        metal='head'
    if s==.0073 and metal in ('nickel','turned'):
        metal='satin'
    fastener_head(b,f,angle,s,h,metal)
    if not sunk and RNG.random()<.14:
        b.box(turn(f,1.16*s*cos(angle),1.16*s*sin(angle),.23*s,angle),s*.33,s*.25,.00045,
              RNG.choice(['safety','oxide','label']),0)


def pipe(b,pts,r,m,segments=6):
    first=(pts[1]-pts[0]).normalized()
    across=first.orthogonal().normalized()
    rows=[]
    for i,p in enumerate(pts):
        along=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        across=(across-along*along.dot(across)).normalized()
        t=place(p,across,along.cross(across))
        rows.append([at(t,x,y) for x,y in circle(r,segments)])
    b.loft(rows,m,False,True)


def glyph(f,word,size,mat):
    """Print directly on the tag with the embedded font. No external resources."""
    key='DOME_mark_'+word.replace(' ','_')
    data=bpy.data.curves.new(key,'FONT')
    data.body=word
    data.align_x='CENTER'
    data.align_y='CENTER'
    data.size=size
    data.space_character=1.075
    data.resolution_u=3
    data.materials.append(M[mat])
    label=bpy.data.objects.new(key,data)
    COL.objects.link(label)
    label.location=f[0]
    label.rotation_euler=Matrix((f[1],f[2],f[3])).transposed().to_euler()
    return label


def scuff(b,f,w,l,mat,curl=.004):
    rows=[]
    err=RNG.uniform(0,TAU)
    for k in range(12):
        t=k/11-.5
        width=w*(.5-abs(t))*RNG.uniform(.52,1.4)
        d=curl*(t*t*4)+.0002*sin(err+45*t)
        rows.append(b.row([at(f,t*l,d+max(width,.00003)*s,.00012) for s in (-1,1)]))
    for k in range(1,len(rows)):
        b.strip(rows[k],rows[k-1],mat,False,False)


# Pressure shell and stepped reveals

CROWN=place(Y*H,X,-Z)
AXIAL=place(O,X,-Z)


def hexround(r,n,hexagon):
    pts=[]
    for i in range(n):
        a=TAU*i/n
        t=r/(cos((a+pi/6)%(pi/3)-pi/6) if hexagon else 1)
        pts.append((cos(a)*t,t*sin(a)))
    return pts


def transition(batch,outer,inner,n,mat):
    """Each section specifies radius/apothem, Y and shape (1=hex)."""
    batch.loft([[at(AXIAL,u,v,y) for u,v in hexround(r,n,hexed)]
                for r,y,hexed in outer+inner],mat,True,False,False)


def skirt():
    """Uninterrupted cylindrical pressure shell and annular transition to six flats."""
    b=Batch('01_pressure_skirt')
    w,d=base.WALL_R,base.OUT_R
    b.lathe(AXIAL,[(w,base.CAB_BASE),(d-.015,base.CAB_BASE),(d,base.CAB_BASE+.02),
                    (d,-.068),(d-.007,-.062),(d-.007,-.053),(d,-.047),(d,0),
                    (w,0)],['band','turned','forging','band','seal','band','turned','band','cab'],N_SKIRT)
    # One continuous ring carries the six weld lands just forward of the skirt.
    transition(b,[(d-.002,0,0),(d-.019,.018,0),(A-.004,.018,1)],
               [(A-DEPTH*L/H-.005,.018,1),(A-DEPTH*L/H-.005,0,1),(w-.002,0,0)],N_SKIRT,
               ['turned','cloth','forging','cab','cab','band'])
    b.done()


def landing_ring():
    """Sectioned forward cover over the welded skirt shoulder."""
    b=Batch('01_shoulder_panels')
    R=base.OUT_R
    b.lathe(AXIAL,[(R-.034,.016),(R-.012,.016),(R-.018,.022),(R-.024,.023),
                (R-.025,.021),(R-.028,.021),(R-.029,.023),(R-.033,.022)],
                ['band','turned','band','band','seal','band','forging','band'],N_SKIRT)
    for i in range(SILL_PANELS):
        a=(i-.5)*TAU/SILL_PANELS
        # Cover sectors have expansion gaps, underside is the continuous pressure vessel.
        def arc(t,r,h):
            return radial(a+t)*(R-r)+Y*h
        shell=[]
        for k in range(25):
            t=(k/12-1)*(pi/12-.0015)
            inner=(A+.004)/cos((a+t+pi/6)%(pi/3)-pi/6)
            shell.append(b.row([arc(t,R-inner,.017),arc(t,R-inner,.0196),arc(t,.046,.0196),
                                arc(t,.044,.0189),arc(t,.041,.0189),arc(t,.039,.0196),
                                arc(t,.036,.0196),arc(t,.035,.0186),arc(t,.035,.017)]))
        for j in range(24):
            for k,m in enumerate(('jaws','pearl','forging','band','forging','pearl','jaws','dark')):
                b.face((shell[j][k],shell[j+1][k],shell[j+1][k+1],shell[j][k+1]),m,True)
        b.face(shell[0],'jaws')
        b.face(shell[-1][::-1],'jaws')
        for j in range(17):
            angle=(j-8)*.030
            pt=arc(angle,.052,.019)
            b.pin(pt,pt+.0022*Y,.0034,'jaws',8,r2=.0028)
        for side in [-1,1]:
            ang=side*(pi/12-.009)
            for k in range(3):
                pt=arc(ang,.071+.041*k,.019)
                b.pin(pt,pt+Y*.0025,.0046,'band',10,r2=.0035)
    b.done()


def crown():
    """Machined annulus. 40 microns of radial relief at the bore clears polygon chords."""
    b=Batch('07_cap')
    transition(b,[(B+.024,H-.04,1),(B+.001,H+.003,1),(B-.008,H+.01,1)],
               [(CLEAR+.024,H+.01,0),(CLEAR+.024,H-.119,0),(B-.055,H-.119,1)],N_CROWN,
               ['forging','turned','forging','cab','cab','cab'])
    b.done()
    b=Batch('07_double_seal')
    # Seat profile coordinates are relative to the edge of GLASS.
    def turnring(coords,m):
        b.lathe(CROWN,[(CLEAR+r,h) for r,h in coords],m,N_CROWN)
    turnring([(.00004,-.018),(.028,-.018),(.028,.02),(.006,.02),(.001,.016),(.00004,.013)],'seal')
    turnring([(.006,.015),(.076,.009),(.076,.028),(.073,.032),(.071,.033),(.029,.033),(.027,.0328),(.024,.03),
              (.024,.025),(.018,.025),(.016,.028),(.011,.028),(.006,.023)],
             ['band','band','jaws','turned','gunmetal','edge','turned','band','seal','band','turned','band','dark'])
    turnring([(.005,-.031),(.03,-.031),(.03,-.014),(.005,-.014)],'turned')
    turnring([(.006,-.098),(.039,-.098),(.039,-.029),(.007,-.029),(.007,-.052),
              (.004,-.055),(.004,-.069),(.008,-.073),(.008,-.082),(.006,-.085)],
             ['band','cab','cab','dark','band','seal','jaws','oxide','turned','band'])
    turnring([(.004,-.102),(.034,-.102),(.034,-.093),(.004,-.093)],'oxide')
    turnring([(.009,-.118),(.02,-.127),(.055,-.127),(.058,-.124),(.058,-.114),(.023,-.114),
              (.023,-.096),(.008,-.096),(.007,-.102),(.007,-.114)],
             ['satin','cab','band','dark','cab','band','band','seal','dark','band'])
    turnring([(.017,-.128),(.026,-.128),(.027,-.1278),(.029,-.125),(.018,-.125)],
             ['satin','cab_silver','band','dark','satin'])
    # Fine radiused metal on the cabin side catches transmitted disc light.
    turnring([(.00038,-.139),(.003,-.140),(.006,-.134),(.010,-.116),(.005,-.107),
              (.0032,-.109),(.00047,-.137)],
             ['band','dark','dark','oxide','jaws','edge','parker'])
    b.done()


def trapezoid(extra,lo=LO,hi=HI,q=Q,r=.029,n=FOLDS):
    slope=(A-B)*q/(sqrt(3)*L)
    w=(A-(A-B)*hi)*q/sqrt(3)+extra*(sqrt(1+slope*slope)-slope)
    d=(A-(A-B)*lo)*q/sqrt(3)+extra*(sqrt(1+slope*slope)+slope)
    top=-L*hi-extra; bottom=-L*lo+extra
    pts=[(-w,top),(w,top),(d,bottom),(-d,bottom)]
    return fillet(pts,r+extra,n) if r else pts


def frame(i):
    """Depth measured along the side normal. At h=0 only rubber meets the optics."""
    f=side(i)
    b=Batch('%02d_weldment'%(i+1))
    # Match corner bisectors by computing both hexes from each offset plane.
    def bound(h):
        pts=[]
        for top,q in ((1,-1),(1,1),(0,1),(0,-1)):
            y=H+h if top else Y0
            t=(y-f[3].y*h)/H
            ap=A+(B-A)*t+H*h/L
            pts.append(at(f,q*ap/sqrt(3),-t*L,h))
        return pts
    def opening(h):
        return [at(f,x,y,h) for x,y in trapezoid(.019,r=0)]
    b.loft([bound(-DEPTH),bound(0),opening(0),opening(-DEPTH)],
           ['forging','cloth','band','cab'],True,False,False)
    b.done()
    b=Batch('%02d_window_seat'%(i+1))
    def profile(coords,m):
        b.profile(f,trapezoid,coords,m)
    profile([(0,-.012),(.027,-.012),(.027,.015),(.004,.015),(0,.011)],'seal')
    profile([(.008,.012),(.057,-.002),(.057,.02),(.052,.026),(.022,.026),(.019,.023),
             (.019,.018),(.011,.018),(.008,.015)],
            ['band','jaws','turned','jaws','band','band','seal','turned','dark'])
    profile([(.004,-.1),(.026,-.1),(.026,-.01),(.003,-.01),(.003,-.019),(.006,-.022),
             (.006,-.05),(.003,-.053),(.003,-.06),(.006,-.063),(.006,-.086),(.004,-.089)],
            ['band','band','band','satin','jaws','dark','satin','oxide','satin','band','satin','seal'])
    profile([(.005,-.11),(.011,-.116),(.034,-.116),(.037,-.113),(.037,-.101),
             (.019,-.101),(.019,-.097),(.005,-.097)],['satin','band','satin','dark','cab','band','band','seal'])
    b.done()


def mullion(i):
    c,l=corner(i,True)
    b=Batch('%02d_hat_section'%(i+1))
    # Pair of slotted seat tracks over structural rib
    def width(t):
        return .047-.045*t
    b.profile(c,lambda e:[(-width(.58)-e,-.58*l-e),(width(.58)+e,-.58*l-e),
                          (width(.095)+e,-.095*l+e),(-width(.095)-e,-.095*l+e)],
              [(-.004,-.027),(0,-.023),(0,.005)],'cab',True,False)
    for k in range(TRACK_COUNT):
        a=1 if k else -1
        p=at(c,a*.022,-.125*l,-.027)
        q=at(c,a*.012,-.535*l,-.027)
        v=(q-p).normalized()
        u=v.cross(-c[3])
        t=place((p+q)/2,u,v)
        d=(q-p).length
        b.box(t,.020,d,.011,'band',.002,.004)
        b.box(turn(t,0,0,.0056),.010,d-.016,.001,'deep',.0004)
        for s in (-1,1):
            b.box(turn(t,s*.007,0,.008),.005,d-.01,.006,'turned',.001)
        for j in range(13):
            pt=at(t,0,(j-6)*.025,.0054)
            b.pin(pt,pt+t[3]*.00099,.006,'deep',10)
        for s in (-1,1):
            screw(b,turn(t,0,s*(d*.5-.012),.009),.006)
    b.done()


def retainer_screws(i):
    b=Batch('%02d_retainer_hardware'%(i+1))
    if i==PANES:
        for j in range(SCREWS_TOP):
            a=(j+.5)*TAU/SCREWS_TOP
            r=radial(a); t=tangent(a)
            metal='parker' if j in (0,11,24) else 'satin' if j in (3,25) else None
            screw(b,place((CLEAR+.051)*r+Y*(H+.033),t,r),.0088,metal)
            screw(b,place((CLEAR+.043)*r+Y*(H-.127),-t,r),.0073,'cab_silver' if j in (3,15,24) else None)
    else:
        f=side(i)
        p,u,v,n=f
        sites=[]
        for tt,gap in [(HI,-1),(LO,1)]:
            for x in (-.83,-.33,.33,.83):
                sites.append((x*(A+(B-A)*tt)*Q/sqrt(3),-tt*L,0,gap))
        for j in range((SCREWS_SIDE-8)//2):
            t=LO+(HI-LO)*(j+1)/4.
            for q in (-1,1):
                sites.append((q*(A+(B-A)*t)*Q/sqrt(3),-t*L,.974*q,-.228))
        for x,y,dx,dy in sites:
            screw(b,turn(f,x+.037*dx,y+.037*dy,.026),.0067)
            screw(b,place(at(f,x+.023*dx,y+.023*dy,-.116),-u,v),.0055)
    b.done()


# Insulation and EVA fittings

def rail(i):
    a=i*pi/3
    t,r=tangent(a),radial(a)
    f=place(Y*H+r*(B-(.002 if i in (1,2) else .009)),t,r)
    m='newrail' if i==RAIL_REPLACEMENT else 'rail'
    b=Batch('%02d_EVA_grip'%(i+1))
    x0=-.148 if i==2 else -.228
    x1=.148 if i==1 else .228
    for x in (x0,x1):
        b.box(turn(f,x,0,.012),.068,.076,.020,'parker',.002,.007,3)
        b.box(turn(f,x,0,.018),.065,.073,.016,'band',.002,.005,3)
        b.box(turn(f,x,0,.031),.055,.064,.018,'forging',.002,.005,3)
        b.lathe(turn(f,x,0,.038),[(.025,0),(.025,.004),(.024,.006),(.022,.007),(.012,.026),
                        (.010,.030),(.009,.037),(.009,.070)],m,24,True)
        b.lathe(turn(f,x,0,.069),[(.011,0),(.011,.0035),(.009,.0035)],'turned',18,True)
        b.lathe(turn(f,x,0,.081),[(.009,0),(.010,.004),(.012,.01),(.014,.013),(.014,.023)],m,20,True)
        g=place(at(f,x,0,.114),r,Y)
        # Forged flared end socket with press-fit cap.
        b.lathe(g,[(.014,-.022),(.0165,-.020),(.017,-.017),(.017,.017),(.0165,.02),(.014,.022)],m,28,True)
        end=1 if x>0 else -1
        for h,rad,mat in [(.021,.012,'parker'),(.023,.010,'turned'),(.024,.006,'band')]:
            b.pin(at(g,0,0,end*h),at(g,0,0,end*(h+.002)),rad,mat,20,bevel=.0006)
        screw(b,turn(f,x,0,.1305),.0044,'jaws',sunk=True)
        for sign in (-1,1):
            screw(b,turn(f,x+.018*sign,-.020,.040),.0046,'parker',sunk=True)
            b.pin(at(f,x+.019*sign,.021,.039),at(f,x+.019*sign,.021,.041),.0036,'turned',12)
    # Hand-replaced length of stock at port 03. Extruded thumb flats and relief kerfs.
    g=place(at(f,x0,0,.114),r,Y)
    length=x1-x0
    b.profile(g,lambda e:rect(.032+2*e,.019+2*e,.008+e,5),[(0,.019),(0,length-.019)],m,True)
    for h in (.027,length-.027):
        b.profile(turn(g,0,0,h),lambda e:rect(.035+2*e,.022+2*e,.008+e,4),
                  [(-.001,-.0035),(0,-.0024),(0,.0024),(-.001,.0035)],'jaws',True)
    for y in (-.0072,.0072):
        b.box(turn(f,(x0+x1)/2,y,.1236),length-.069,.0015,.00068,'burnish',.0002)
    for h in (x0+.035,x1-.035):
        for j in [-1,1]:
            b.profile(turn(g,0,0,h-x0+.00165*j),lambda e:rect(.0324,.0195,.0083,4),
                      [(0,-.00055),(0,.00055)],'band',True)
    # Fine wear lines run the way a tether hook travels along the grip.
    rng=random.Random(GRIP_SEED+i*21)
    if i!=RAIL_REPLACEMENT:
        for j in range(18 if i==0 else rng.randint(6,13)):
            pos=(x0+x1)/2+rng.uniform(-.123,.142)
            scuff(b,turn(f,pos,rng.uniform(-.005,.005),.12353,rng.uniform(-.048,.057)),
                  rng.uniform(.00068,.00185),rng.uniform(.014,.054),rng.choice(['burnish','satin','jaws','chromate']),.00045)
    if i in (0,2,3):
        shift=.07 if i==0 else .056
        collar=turn(g,0,0,shift)
        b.profile(collar,lambda e:rect(.0335,.0205,.0087,4),
                  [(0,-.008),(0,.008)],'patch' if i!=0 else 'parker',True)
        b.box(turn(f,x0+shift,.0004,.12465),.011,.003,.00045,'band' if i else 'label',.00015)
    b.done()


def insulation(i):
    """Woven boot wraps onto both flats. Slightly cocked keepers compress it.
    The exposed hem has a tight return, with relief folds at the fasteners."""
    rng=random.Random(CLOTH_SEED+i)
    c,l=corner(i)
    b=Batch('%02d_Beta_laps'%(i+1))
    def width(t):
        return .093-.061*t
    def point(t,u,extra=0):
        w=width(t)
        d=w*u
        over=sin(53*t-3*u+i*5)*sin(37*t+2*u-i)
        relief=sin(142*t+4*u+3*i)*sin(250*t-11*u+i)
        h=.0135-.465*math.hypot(.012,d)+.00128*over+.00061*relief
        h+=.00167*sin(u*10+11*t+i)*(.64+.34*cos(t*38))
        h-=.005*abs(u)**12
        return at(c,d,-l*t,h+extra-.009*max(0,(t-.944)/.042)**2)
    def sheet(fn,cols,fractions,m,thick):
        rr=[]
        for v in fractions:
            rr.append(b.row([fn(j*2/cols-1,v) for j in range(cols+1)]))
        for k in range(1,len(rr)):
            b.strip(rr[k],rr[k-1],m,True,False)
        # Both hems turn under, no need to double the whole blanket.
        for inds in [rr[0][::-1],rr[-1],[row[0] for row in rr],[row[-1] for row in rr[::-1]]]:
            r=b.row([b.xyz[k]-thick*c[3] for k in inds])
            b.strip(inds,r,m,False,False)
    sheet(lambda u,v:point(.018+.968*v,u),24,[j/108 for j in range(109)],'cloth',.009)
    for side in [-1,1]:
        # Slightly irregular flat-felled seam at the edge
        pts=[point(.022+.956*k/79,side*.866,.0002) for k in range(80)]
        pipe(b,pts,.00105,'patch',5)
    for j in range(LAPS):
        t0=.092+j*.221+rng.uniform(-.019,.015)
        span=rng.uniform(.073,.116)
        off=(i,j) in CROOKED_TABS
        skew=rng.choice([-1,1])*(.022 if off else rng.uniform(.001,.005))
        shift=rng.uniform(-.087,.087)
        crease= .0024 if (i,j) in PUCKERS else .001
        color='patch' if (i+j)%4!=1 else 'cloth'
        half=rng.uniform(.64,.83)
        def keeper(u,v):
            t=t0+v*span+skew*u+.002*sin(3*u+i+j)+.0008*sin(12*u+v*3)
            s=u*half+shift+.018*sin(5*v+j)-.011*sin(8*v+u)
            # Compression around each line of stitching
            edge=max(0.,1-min(v,1-v)*9.)
            tuck=.00414+.00044*edge**2-.00049*cos(31*v)
            tuck+=crease*edge*sin(12*u+j)*sin(7*u+i)
            tuck+=.00094*sin(u*7+19*v+j)*sin(4*v+3*u+5*i)
            return point(t,s,tuck)
        sheet(keeper,22,[0,.018,.042,.07,.1,.15,.21,.27,.33,.39,.46,.52,.58,.64,.7,.76,.82,.88,.93,.975,1],color,.0056)
        # Two interrupted rows of cream lockstitch.
        for end in (.064,.933):
            for k in range(12):
                u=-.935+.157*k
                p=keeper(u,end)+c[3]*.00019
                q=keeper(u+.106,end)+c[3]*.00022
                b.pin(p,q,.00047,'thread',5)
        if i in (0,2,5) and j in (1,3):
            p=keeper(.32,.52)
            n=(-keeper(.32,.54)+keeper(.32,.5))
            n=(keeper(.35,.52)-keeper(.29,.52)).cross(n).normalized()
            b.pin(p-.002*n,p+.0018*n,.006,'band',12)
            b.pin(p+.0016*n,p+.0024*n,.004,'jaws',10)
    b.done()


def lockwire():
    """One re-torqued pair carries new safety wire, lockseal and old tool marks."""
    b=Batch('07_retainer_witness')
    a=TAU*2/SCREWS_TOP
    f=place(Y*(H+.033)+radial(a)*(CLEAR+.051),tangent(a),radial(a))
    rr=CLEAR+.051
    da=pi/SCREWS_TOP
    dx=sin(da)*rr
    dy=(cos(da)-1)*rr
    for side in [-1,1]:
        pts=[]
        for j in range(17):
            ang=(.68+.9*j/16)*pi
            pts.append(at(f,-dx+.0092*cos(ang),dy+.0092*sin(ang),.0058+side*.00048))
        for j in range(119):
            t=j/118
            ang=TAU*t*17.5
            x=(t*2-1)*(dx-.003)
            pts.append(at(f,x,dy+.0085*(2*t-1)+side*cos(ang)*.00052,.0058+side*sin(ang)*.00052-.0004*sin(t*pi)))
        for j in range(17):
            ang=(.55+.9*j/16)*pi
            pts.append(at(f,dx+.0092*cos(ang),dy+.0092*sin(ang),.0058-side*.00048))
        pts.append(at(f,dx-.001,dy-.007,.0052))
        b.pin(pts[0],at(f,-dx,dy,.0055),.0005,'nickel',6)
        pipe(b,pts,.00049,'turned' if side>0 else 'nickel')
    b.box(turn(f,.026,dy+.003,.0053,.134),.012,.005,.0044,'parker',.001,.0012)
    b.box(turn(f,.027,dy+.003,.0075,.134),.0036,.0035,.0007,'oxide',.0003)
    for j in range(3):
        f0=turn(f,dx+.009,dy+.007+j*.0023,0,.55-.139*j)
        scuff(b,f0,.00191,.041-.007*j,'parker',.002)
        scuff(b,turn(f0,0,-.00108,0),.00081,.039-.007*j,'nickel',.002)
    # A nearly rubbed-through stripe from the old lock next to one replaced bolt
    a=TAU*24.5/SCREWS_TOP
    f=place(Y*(H+.033)+radial(a)*rr,tangent(a),radial(a))
    for j in range(4):
        f0=turn(f,.006+j*.00084,.014,0,1.04)
        scuff(b,f0,.00143,.013-.0012*j,'oxide' if j<3 else 'safety',.00075)
    b.done()


# Debris covers and mechanisms

def blanket_stud(b,f,large=False):
    """Shallow spun button and washer retaining the debris liner."""
    s=.0062 if large else .0048
    n=16 if large else 9
    x=s*1.36
    b.lathe(f,[(x,-.0007),(x,.0007),(s,.001),(s,.0024),(.7*s,.0036)],
            ['dark','parker','turned','nickel'],n,True)
    if large:
        b.lathe(f,[(.002,.00355),(.0018,.00375)],'band',8,True)


def shield_arms(b,f,i):
    for k in [-1,1]:
        x=k*SIDE_HINGE_X
        g=turn(f,x,-.101,0)
        r=radial(i*pi/3)
        toe=place(V((g[0].x,.020,g[0].z))-r*.036,g[1],r)
        b.box(turn(toe,0,0,.006),.146,.169,.016,'parker',.002,.018,4)
        b.box(turn(toe,0,0,.016),.139,.159,.012,'forging',.002,.016,4)
        for side in [-1,1]:
            for t in (-1,1):
                screw(b,turn(toe,.053*side,.062*t,.022),.007)
            cheek=place(at(toe,side*.04,0,0),r,Y)
            b.profile(cheek,lambda e:fillet([(-.063-e,.021-e),(.069+e,.021-e),
                              (.063+e,.163+e),(.008-e,.163+e)],.014+e,3),
                      [(-.001,-.011),(0,-.01),(0,.01),(-.001,.011)],'band',True)
        b.pin(at(g,-.062,0,0),at(g,.062,0,0),.027,'jaws',18,bevel=.002)
        b.box(turn(g,0,.053,.0),.042,.159,.027,'forging',.004,.012)
        b.box(turn(g,0,.054,.014),.026,.130,.006,'band',.001,.01)
        b.pin(at(g,-.072,0,0),at(g,.072,0,0),.016,'nickel' if (i,k)==CAP_REPLACEMENT else 'parker',12,bevel=.002)
        b.pin(at(g,-.022,0,0),at(g,.022,0,0),.032,'turned',24,bevel=.002)
        for y in (.06,.104):
            screw(b,turn(g,0,y,.016),.0065)


def shield_drive(b,i,f):
    """Sealed drive, gearbox and the short shaft between the side journals."""
    p=turn(f,0,-.101,0)
    b.pin(at(p,-.264,0,0),at(p,.264,0,0),.009,'band',16)
    for side in (-1,1):
        b.pin(at(p,side*.12,0,0),at(p,side*.17,0,0),.011,'jaws',14,bevel=.001)
        b.pin(at(p,side*.185,0,0),at(p,side*.207,0,0),.014,'turned',18,bevel=.002)
        b.pin(at(p,side*.210,0,0),at(p,side*.239,0,0),.017,'parker',12,bevel=.001)
        b.pin(at(p,side*.237,0,0),at(p,side*.241,0,0),.021,'turned',16)
        g=place(at(p,SIDE_HINGE_X*side,0,0),p[2],p[3])
        b.pin(at(g,0,0,.055),at(g,0,0,.058),.029,'band',24,bevel=.0007)
        b.pin(at(g,0,0,-.058),at(g,0,0,-.055),.029,'band',24,bevel=.0007)
    a=radial(i*pi/3)
    pad=place(a*1.264+Y*.019,p[1],a)
    b.box(turn(pad,0,0,.007),.164,.159,.015,'band',.002,.012)
    b.box(turn(pad,0,.017,.056),.083,.097,.09,'forging',.005,.011)
    b.box(turn(pad,0,.036,.112),.061,.059,.083,'band',.004,.008)
    b.pin(at(p,-.095,0,0),at(p,.092,0,0),.033,'parker',24,bevel=.003)
    b.pin(at(p,-.078,0,0),at(p,.044,0,0),.035,'forging',24,bevel=.002)
    b.pin(at(p,.044,0,0),at(p,.081,0,0),.036,'jaws',20,bevel=.002)
    b.box(turn(p,0,.0,.037),.056,.021,.006,'dark',.001,.002)
    for side in (-1,1):
        for end in (-1,1):
            screw(b,turn(pad,side*.063,end*.059,.015),.006,sunk=True)
    # Small service conduit changes direction as it emerges from the base.
    p0=at(pad,-.054,-.046,.018)
    p1=p0+Y*.087
    p3=at(p,-.054,0,0)
    p2=p3-.095*p[1]+.027*p[3]
    b.pin(p0-.005*Y,p0+.016*Y,.013,'parker',10,bevel=.001)
    pts=[]
    for j in range(19):
        t=j/18
        pts.append((1-t)**3*p0+3*t*(1-t)**2*p1+3*t*t*(1-t)*p2+t**3*p3)
    pipe(b,pts,.006,'dark',8)
    b.pin(pts[8],pts[10],.0072,'thread',10)


def side_shutter(i):
    a=i*pi/3
    r=radial(a)
    alpha=radians(34+1.3*cos(i*4))
    f=place(1.401*r+.104*Y,tangent(a),r*cos(alpha)-Y*sin(alpha))
    b=Batch('%02d_shield'%(i+1))
    span=L*(HI-LO)
    def edge(e):
        return [(x,-y-L*LO) for x,y in trapezoid(e+.037,n=4)[::-1]]
    b.profile(f,edge,[(-.008,-.07),(0,-.062),(0,-.032),(.002,-.028),(.002,.012),
                      (-.002,.017),(-.014,.017),(-.017,.014),(-.017,-.004)],
              ['band','jaws','band','cloth','cloth','turned','band','dark'],True)
    b.profile(f,edge,[(-.0175,-.006),(-.0175,.0)],'liner' if i!=HEAT_TINT else 'tired',True)
    b.profile(f,edge,[(-.025,-.001),(-.019,-.001),(-.019,.004),(-.022,.004)],
              ['dark','seal','band','parker'])
    shield_arms(b,f,i)
    shield_drive(b,i,f)
    for j in range(-7,8):
        for x,y in ([(.055*j,span/2)] + ([(0,span/2+.056*j)] if j and abs(j)<=5 else [])):
            blanket_stud(b,turn(f,x,y,0))
    for k in [-1,1]:
        for j in range(11):
            v=(j+.5)/11
            w=Q*(A+(B-A)*(LO+v*(HI-LO)))/sqrt(3)
            if j!=5:
                blanket_stud(b,turn(f,w*k,span*v,0))
        for j in range(12):
            blanket_stud(b,turn(f,(j-5.5)*(.076 if k<0 else .053),.5*span*(1+k),0))
    # Strike on outer rim of the open panel
    g=turn(f,.197,span+.038,.0)
    b.box(g,.052,.019,.046,'band',.002,.004)
    b.box(turn(g,0,.011,.006),.029,.016,.029,'parker',.002,.005)
    b.pin(at(g,-.024,.018,.011),at(g,.024,.018,.011),.007,'jaws',12)
    screw(b,turn(g,0,-.001,.023),.0054,sunk=True)
    b.done()


def journals(cover,f,s):
    """Captive dry-lubricated pivots in a double shear fork, separate stop pins."""
    b=Batch('07_outer_journal')
    for k in (-1,1):
        p=AXIS+X*k*LID_HINGE_X
        q=at(f,k*LID_HINGE_X,s-.056,-.029)
        v=(q-p).normalized()
        v2=X.cross(v)
        g=place(p,X,v)
        length=(q-p).length
        b.box(place(p-.062*Y+.014*Z,X,-Z),.106,.104,.017,'band',.002,.012)
        b.box(place(p-.055*Y+.014*Z,X,-Z),.094,.096,.013,'forging',.002,.011)
        # Axle and trunnion caps, with the washer shoulder inside the rotating hub.
        b.pin(p-X*.055,p+X*.055,.013,'parker',24,bevel=.0012)
        for side in [-1,1]:
            out=side*X
            u=place(p+out*.035,Y,Z)
            shape=[(-.054,-.031),(.013,-.029),(.046,.043),(.043,.069),(-.054,.041)]
            b.profile(u,lambda r:fillet(shape,.011+r,5),[(0,-.009),(0,.009)],'forging',True)
            b.pin(p+out*.043,p+out*.051,.027,'band',32,bevel=.0012)
            b.pin(p+out*.05,p+out*.054,.020,'turned',24,bevel=.0012)
            b.pin(p+out*.053,p+out*.06,.012,'parker',8,bevel=.001)
            screw(b,place(p+out*.059,Y,side*Z),.006,'nickel',sunk=True)
            stop=p+.059*v+.02304*v2
            b.pin(stop+out*.042,stop+out*.047,.009,'jaws',18,bevel=.0009)
        b.pin(stop-X*.045,stop+X*.045,.006,'parker',18,bevel=.0007)
        # Arm is eased onto the pin. Its outer face is 17 mm off centre.
        cover.box(turn(g,0,(length+.037)/2,0),.034,length-.012,.034,'forging',.002,.009)
        cover.box(turn(g,0,(length+.040)/2,-.017),.020,length-.031,.005,'band',.001,.009)
        cover.lathe(place(p,Y,Z),[(.014,-.023),(.031,-.023),(.034,-.020),(.034,.02),
                                (.031,.023),(.014,.023)],'jaws',36)
        for side in (-1,1):
            y=side*.021
            cover.lathe(place(p,Y,Z),[(.014,y),(.026,y),(.026,y+side*.004),(.014,y+side*.004)][::side],'turned',24)
        for distance in (.048,.078):
            screw(cover,place(at(g,0,distance,-.019),-X,v),.004,'parker',sunk=True)
    b.done()


def round_shutter():
    """Arm and lid are one rigid assembly. Keys are in local S4 frames and degrees."""
    b=Batch('07_armoured_lid')
    tilt=radians(5)
    f=place(LID,X,-Z*cos(tilt)-Y*sin(tilt))
    s=CLEAR+.047
    b.lathe(f,[(s-.014,-.05),(s,-.04),(s,-.012),(s+.001,-.009),(s+.001,.042),
               (s-.005,.046),(s-.016,.046),(s-.019,.043),(s-.019,.013)],
            ['forging','jaws','band','cloth','patch','turned','band','dark'],144,True)
    b.lathe(f,[(s-.0195,.009),(s-.0195,.017)],'liner',144,True)
    for i in range(LID_RIVETS):
        a=i*TAU/LID_RIVETS
        blanket_stud(b,turn(f,(s-.036)*cos(a),(s-.036)*sin(a),.017),True)
    for j in range(-8,9):
        for x,y in [(j*.067,0)]+([(0,j*.067)] if j else []):
            blanket_stud(b,turn(f,x,y,.017),True)
    b.lathe(f,[(s-.027,.016),(s-.019,.016),(s-.019,.021),(s-.024,.021)],
            ['dark','parker','band','seal'],144)
    # Rolled cord beneath the liner edge and three independent keeper shoes
    b.lathe(f,[(s-.049,.016),(s-.046,.016),(s-.046,.018),(s-.048,.0187)],'parker',144)
    for i in range(3):
        a=(i/3+.176)*TAU
        x,y=f[1]*cos(a)+f[2]*sin(a),f[2]*cos(a)-f[1]*sin(a)
        g=place(f[0]+x*(s-.011)+f[3]*.046,x,y)
        b.box(g,.025,.038,.005,'band',.001,.002)
        for side in (-1,1):
            screw(b,turn(g,0,side*.010,.002),.0048,'turned',sunk=True)
    journals(b,f,s)
    lid=b.done(AXIS)
    for frame,angle in LID_KEYS:
        lid.rotation_euler.x=radians(angle)
        lid.keyframe_insert('rotation_euler',index=0,frame=frame)
    lid.animation_data.action.name='DOME_07_lid_travel'
    base.sync(lid,'S4')


# Cabin access, labels and witness marks

def plaque(b,g,i,inside=True):
    size=.015 if inside else .017
    h=size*1.25
    w=size*5.5
    if inside and i in (1,3,5):
        g=turn(g,.001,-.0008,.0001,(.016,-.045,.037)[(i-1)//2])
    b.box(turn(g,0,0,.0003),w,h,.0015,
          ('vinyl' if i in (1,3) else 'silver_ink' if i==5 else 'label') if inside else 'dark',.0003,.0017)
    glyph(turn(g,0,0,.00115),'W  %02d'%(i+1),size,'deep' if inside else 'silver_ink')
    for k in (-1,1):
        b.pin(at(g,k*w*.42,0,.0006),at(g,k*w*.42,0,.0016),.0016,'band',10)


def pull_tab(b,f,i):
    """Turned-over tongue with a buried end, held by a small spring plate."""
    v=RNG.uniform(-.04,.04) if i in (0,1,3,5) else 0
    f=turn(f,0,0,.0005,v)
    path=[(.012,-.002),(.005,.001),(-.009,.0015),(-.015,.003),(-.022,.010),
          (-.024,.013),(-.024,.015),(-.023,.017),(-.02,.018),(-.012,.016),(-.005,.011)]
    rows=[]
    for j,(y,z) in enumerate(path):
        rows.append([at(f,k*.011,y+.0009*sin(4*k+j*.4),z+.00075*sin(2*k+j*.7)) for k in (-1,-.7,-.4,0,.4,.7,1)])
    for j,row in enumerate(rows):
        prev=path[max(0,j-1)]; nxt=path[min(len(path)-1,j+1)]
        n=(f[2]*(nxt[1]-prev[1])-f[3]*(nxt[0]-prev[0])).normalized()
        rows[j]=row+[pt-n*.0009 for pt in row[::-1]]
    b.loft(rows,'safety',False,True)
    b.box(turn(f,0,.008,.002),.037,.011,.004,'jaws',.0007,.002)
    for k in [-1,1]:
        screw(b,turn(f,.014*k,.008,.004),.003,'parker',sunk=True)


def pane_id(i):
    b=Batch('%02d_window_key'%(i+1))
    if i==PANES:
        a=TAU*10/SCREWS_TOP
        p=(CLEAR+.043)*radial(a)+Y*(H-.127)
        inside=place(p,-tangent(a),radial(a))
        a=pi/6
        outside=place(.738*radial(a)+Y*(H+.01),tangent(a),radial(a))
        plaque(b,outside,i,False)
        pull_tab(b,turn(inside,0,-.013,0),i)
    else:
        f=side(i)
        # Face both cameras without mirror writing.
        inside=place(at(f,0,-HI*L-.024,-.116),f[1],-f[2])
        outside=turn(f,0,-HI*L-.039,.026,pi if i>=3 else 0)
        plaque(b,outside,i,False)
        if i==REPAIRED_PANE:
            g=turn(inside,.172,0,0,pi-.023)
            b.box(g,.092,.017,.0013,'patch',.0002)
            glyph(turn(g,0,0,.0008),'04.11  /  37',.0115,'deep').data.shear=.14
        pull_tab(b,turn(inside,-.064,.005,0),i)
    if i==PANES:
        a=TAU*11/SCREWS_TOP
        inside=place((CLEAR+.043)*radial(a)+Y*(H-.127),-tangent(a),radial(a))
    plaque(b,turn(inside,0,0,0,pi if i in (1,2,3) else 0),i)
    b.done()


def latch(i):
    """Inboard rotary shoe and paired exterior keep with roller."""
    b=Batch('%02d_lock'%(i+1))
    if i==PANES:
        g=place(-.730*Z+Y*(H+.01),X,-Z)
        a=-TAU/SCREWS_TOP
        f=place(radial(a)*.641+Y*(H-.127),-tangent(a),radial(a))
    else:
        s=side(i)
        g=turn(s,.197,-HI*L-.041,.025)
        f=place(at(s,-.185,-L*HI-.025,-.116),s[1],-s[2])
    b.box(turn(g,0,0,.002),.068,.047,.009,'band',.002,.005)
    for k in (-1,1):
        b.box(turn(g,.015*k,0,.016),.009,.027,.027,'jaws',.001,.004)
        screw(b,turn(g,.026*k,0,.006),.0043,sunk=True)
    b.pin(at(g,-.023,0,.023),at(g,.023,0,.023),.005,'parker',16)
    roller=place(at(g,0,0,.023),g[2],g[3])
    b.lathe(roller,[(.007,-.0109),(.0088,-.010),(.0088,-.008),(.0076,-.0075),
                    (.0076,-.0057),(.0085,-.0043),(.0085,.0043),(.0076,.0057),
                    (.0076,.0075),(.0088,.008),(.0088,.01),(.007,.0109)],
            ['jaws','turned','jaws','parker','turned','satin','turned','parker','jaws','turned','jaws'],24,True)
    b.pin(at(g,-.022,0,.023),at(g,-.021,0,.023),.007,'parker',16)
    b.pin(at(g,.021,0,.023),at(g,.022,0,.023),.007,'parker',16)
    b.box(turn(f,0,0,.001),.083,.027,.006,'parker',.001,.009)
    if i in (0,2,PANES):
        for j in range(11):
            h=turn(f,.020,RNG.uniform(-.007,.006),.004,RNG.uniform(-.13,.1))
            scuff(b,h,RNG.uniform(.0004,.002),RNG.uniform(.016,.029),'turned' if j%2 else 'band',-.003)
    b.lathe(turn(f,-.022,0,.003),[(.012,0),(.012,.008),(.01,.01)],'jaws',20,True)
    b.box(turn(f,.004,0,.013,RNG.uniform(-.055,.02)),.069,.015,.009,'satin',.001,.005)
    screw(b,turn(f,-.022,0,.017),.004,'parker')
    for j in range(4):
        b.box(turn(f,.012+j*.005,0,.018),.002,.011,.002,'silver_ink' if j in (0,2) else 'jaws',.00045)
    b.done()


def cabin_tie_downs():
    """Two folding tool eyes and four unused mounting pads at the crown corners.
    The soft sleeve is pushed aside by a cord on the port 03 eye."""
    for i in range(PANES):
        a=(i+.5)*pi/3
        b=Batch('%02d_cabin_hardpoint'%(i+1))
        f=place((CLEAR+.098)*radial(a)+Y*(H-.119),-tangent(a),radial(a))
        b.box(f,.078,.034,.004,'dark',.0013,.009,4)
        for sign in (-1,1):
            x=.029*sign
            b.lathe(turn(f,x,0,.001),[(.008,0),(.008,.002),(.007,.003)],'band',14,True)
            screw(b,turn(f,x,0,.004),.005,'cab_silver',sunk=True)
        if i in (2,5):
            b.box(turn(f,0,0,.004),.040,.028,.006,'band',.002,.004)
            b.pin(at(f,-.018,0,.010),at(f,.018,0,.010),.007,'jaws',16,bevel=.001)
            # A solid keeper rotated down against the pad, with some spring in the sleeve.
            g=turn(f,0,0,.010)
            pts=[at(g,-.025,0,0),at(g,-.029,-.004,.002),at(g,-.029,-.011,.005),
                 at(g,-.025,-.020,.008),at(g,-.020,-.024,.010),at(g,-.016,-.025,.011),
                 at(g,.016,-.025,.011),at(g,.020,-.024,.010),at(g,.025,-.020,.008),
                 at(g,.029,-.011,.005),at(g,.028,-.004,.002),at(g,.025,0,0),at(g,-.025,0,0)]
            pipe(b,pts,.0039,'nickel',12)
            sleeve=place(pts[5],f[2],f[3])
            length=.024 if i==2 else .032
            b.lathe(sleeve,[(.0045,0),(.0055,.001),(.0055,length-.001),(.0045,length)],
                    'denim' if i==2 else 'dark',20,True)
            if i==2:
                cord=[at(g,.014+.0052*cos(t),-.025+.0056*sin(t),.011+.0056*cos(t)) for t in [j*pi/12 for j in range(25)]]
                cord.extend([at(g,.019,-.018,.016),at(g,.030,-.013,.012),at(g,.032,-.013,.010)])
                pipe(b,cord,.0011,'thread',8)
                b.box(turn(g,.034,-.012,.009,-.26),.011,.009,.004,'thread',.001,.002)
        else:
            for s in [-1,1]:
                b.lathe(turn(f,.009*s,0,.002),[(.006,-.0008),(.006,.001),(.004,.002),
                     (.0035,.0015),(.0035,-.0004)],['band','turned','parker','deep','deep'],12,True)
        b.done()


def bezel_seams():
    """Seat witness pads applied during successive pressure tests."""
    b=Batch('07_witness_lacquer')
    for j in (2,6,9,13,16,22,25):
        a=TAU*j/SCREWS_TOP
        f=place(.639*radial(a)+Y*(H-.1271),-tangent(a),radial(a))
        g=turn(f,0,.002,0,RNG.uniform(-.065,.045))
        b.box(g,.012,.017,.0005,'patch',.00019,.001)
        b.box(turn(g,-.002,.001,.0003),.0016,.011,.00028,'parker',.0001)
    # Strip markers on the retainer carry over the joint onto the stationary ledge.
    for j in (3,13,18,26):
        a=TAU*j/SCREWS_TOP
        f=place(.646*radial(a)+Y*(H+.033),tangent(a),radial(a))
        for k in range(3):
            g=turn(f,-.0007+.00074*k,.012,0,RNG.uniform(.042,.093))
            scuff(b,turn(g,0,0,0,pi/2),.0014,.016+RNG.random()*.002,'silver_ink',.00013)
    b.done()


def service_plug():
    """The space between pressure plies is checked through a capped service port.
    An unbroken witness line and the small spring loop retain the cap."""
    b=Batch('07_test_port')
    a=7*pi/6
    r=radial(a)
    f=place(r*.738+Y*(H+.01),tangent(a),r)
    b.box(turn(f,0,.003,.001),.095,.063,.005,'parker',.001,.013,5)
    b.box(turn(f,0,.003,.004),.091,.059,.006,'band',.001,.011,5)
    b.lathe(turn(f,0,0,.006),[(.025,0),(.025,.003),(.023,.005),(.020,.005),
                   (.020,.007),(.018,.010),(.015,.010),(.015,.012)],'turned',40,True)
    b.lathe(turn(f,0,0,.017),[(.016,-.002),(.018,.001),(.018,.014),(.016,.016)],'parker',6,True,.29)
    b.lathe(turn(f,0,0,.033),[(.011,-.001),(.011,.0002),(.01,.0011)],'jaws',24,True)
    for k in (-1,1):
        screw(b,turn(f,k*.034,0,.007),.0054,'turned',sunk=True)
    # Cross-drilled safety clip, hand bent to clear the sealing land.
    coords=[(.012,.008,.025),(.019,.014,.026),(.014,.020,.028),(.004,.022,.029),
            (-.012,.020,.027),(-.019,.015,.025),(-.022,.006,.024),(-.020,-.006,.023),
            (-.014,-.010,.024)]
    # A spring bends continuously, including where it passes through the hex.
    path=[at(f,.005,.003,.024)]+[at(f,*pt) for pt in coords]+[at(f,-.004,-.003,.024)]
    wire=[]
    for k in range(len(path)-1):
        a,b0=path[k],path[k+1]
        u=.5*(b0-path[max(k-1,0)])
        v=.5*(path[min(k+2,len(path)-1)]-a)
        for j in range(8):
            t=j/8
            wire.append(a.lerp(b0,t*t*(3-2*t)) + u*t*(1-t)**2 - v*t*t*(1-t))
    pipe(b,wire+[path[-1]],.00117,'turned',10)
    for j in range(3):
        scuff(b,turn(f,-.003+j*.00072,-.002,.03414,.94),.0016,.013,'oxide',.00025)
    # The other side of the annulus has two plugged tooling holes.
    a=-pi/6
    g=place(.739*radial(a)+Y*(H+.01),tangent(a),radial(a))
    for x in [-.019,.019]:
        b.lathe(turn(g,x,0,0),[(.01,-.001),(.01,.0011),(.009,.002),(.007,.002),
                                (.006,.00081)],['band','turned','band','dark'],24,True)
        b.lathe(turn(g,x,0,0),[(.005,.00065),(.0047,.0012)],'parker',6,True,x*23)
    b.done()


# Installation and service marks. These sit on machined faces, not on the optics.
def smear(b,f,width,length,mat,rng,curl=.001,height=.00017):
    """Tapered flakes, a tungsten tool dragged in an arc, or a paint stroke."""
    rows=[]
    for k in range(10):
        t=k/9-.5
        d=curl*4*t*t+width*rng.uniform(-.11,.11)
        w=width*(.54-abs(t))**.65*rng.uniform(.48,1.11)
        rows.append(b.row([at(f,t*length,d+w*s,height) for s in [-1,1]]))
    for i in range(1,len(rows)):
        b.strip(rows[i],rows[i-1],mat,False,False)


def witness(b,f,s,angle,mat,rng):
    """Follow the shoulder of the socket, break at the joint, spill on the land."""
    f=turn(f,0,0,0,angle)
    half=rng.uniform(.154,.267)
    path=[(.41,.963),(.65,.977),(.83,.966),(.98,.865),(1.021,.745),
          (1.015,.218),(1.21,.242),(1.31,.219),(1.40,.13),(1.404,.032),
          (1.56,.026),(rng.uniform(1.82,2.18),.023)]
    last=None
    for k,(u,h) in enumerate(path):
        w=half*rng.uniform(.81,1.17)*(.54 if k in (0,11) else 1.)
        d=half*(.19*sin(1.48*k)+.045*k)
        row=b.row([at(f,s*(u+rng.uniform(-.015,.015)),s*(d+w*j),s*h) for j in [-1,1]])
        if last is not None and k!=5:
            b.strip(row,last,mat,True,False)
        last=row


def crown_fittings():
    rng=random.Random(SEED+219)
    b=Batch('07_torque_and_installation')
    for inside in (False,True):
        rad,height,s=(CLEAR+.043,H-.127,.0073) if inside else (CLEAR+.051,H+.033,.0088)
        for j in range(SCREWS_TOP):
            a=(j+.5)*TAU/SCREWS_TOP
            r,t=radial(a),tangent(a)
            f=place(rad*r+Y*height,-t if inside else t,r)
            # Raised flanges of field replacement screws, dark penumbra under washers.
            b.lathe(f,[(s*1.64,-.0006),(s*1.58,.00022),(s*1.32,.00043)],
                    'dark' if inside else 'primer',18,True)
            if j in ((3,15,24) if inside else (3,25)):
                b.lathe(f,[(s*1.24,.001),(s*1.22,s*.4),(s*1.13,s*.45),(s*.96,s*.46)],
                        ['band','turned','chromate','band'],18)
            if j in ((1,3,8,13,16,19,22) if inside else (0,3,4,5,8,9,11,12,13,14,16,18,19,22,25,26,27)):
                tone=(['lacquer','label','silver_ink','chromate'] if inside else
                      ['lacquer','checking_blue','chromate','silver_ink','oxide','lacquer'])
                witness(b,f,s,rng.uniform(0,TAU),tone[(j*7)%len(tone)],rng)
            if j in (0,1,2,9,11,14,15,22,25,26,27):
                # Small crescent of ragged paint lifted with the socket.
                for k in range(2 if j%3 else 3):
                    v=rng.uniform(-pi,pi)
                    q=turn(f,1.84*s*cos(v),1.84*s*sin(v),0,v+pi/2)
                    smear(b,q,rng.uniform(.0009,.0029),rng.uniform(.008,.021),
                          rng.choice(['cab_silver','satin','band'] if inside else ['primer','turned','head']),rng)
    b.done()


def wire_pairs():
    """Lockwire braced in tension, one pair inside, two three-screw spans outside."""
    b=Batch('07_locking_sets')
    for inside,begin,count in ((False,11,2),(False,24,2),(True,11,1)):
        R=.643 if inside else .651
        h=H-.127 if inside else H+.033
        s=.0073 if inside else .0088
        for k in range(count):
            a=TAU*(begin+k+1)/SCREWS_TOP
            d=sin(pi/SCREWS_TOP)*R
            f=place(Y*h+radial(a)*R*cos(pi/SCREWS_TOP),(-1 if inside else 1)*tangent(a),radial(a))
            skew=1 if k%2==0 else -1
            for sign in [-1,1]:
                pts=[]
                for i in range(55):
                    t=i/54
                    ang=9*TAU*t
                    pts.append(at(f,(2*t-1)*(d-s*.44),skew*1.66*s*(t-.5)+sign*cos(ang)*.00067,
                                  .59*s+sign*sin(ang)*.00069-.00065*sin(pi*t)))
                pipe(b,pts,.00071,'cab_silver' if inside else ('jaws' if sign==1 else 'turned'),5)
            if k==0:
                clip=turn(f,-.020,-.002*skew,.61*s,.112*skew)
                b.box(clip,.014,.005,.0047,'band',.0006,.001)
                b.box(turn(clip,.003,0,.00235),.0033,.005,.0006,'oxide' if not inside else 'label',.0002)
    b.done()


def edge_wear():
    """Scars from reaching past handrails and polishing windows."""
    b=Batch('07_trim_wear')
    rng=random.Random(SEED+525)
    for a0 in (.31,.508,-.37,-.472,2.64,3.08,3.65):
        for k in range(5):
            a=a0+rng.uniform(-.063,.063)
            r=rng.uniform(.6785,.687)
            f=place(r*radial(a)+Y*(H+.010),tangent(a),radial(a))
            m=rng.choice(['primer','primer','turned','band'])
            smear(b,turn(f,0,0,0,rng.uniform(-.23,.24)),rng.uniform(.0014,.0049),
                  rng.uniform(.004,.017),m,rng)
    # Cleaning arcs where a knuckle, glove or lens cloth hits the inner trim.
    for a0 in (.33,.59,.745,2.35,2.65,3.64,5.81):
        f=place(.669*radial(a0)+Y*(H-.119),-tangent(a0),radial(a0))
        smear(b,turn(f,0,0,0,.03),.008,rng.uniform(.016,.036),'head',rng)
        for k in range(4):
            q=turn(f,rng.uniform(-.021,.021),rng.uniform(-.005,.005),.00017,rng.uniform(-.22,.18))
            smear(b,q,rng.uniform(.00084,.0026),rng.uniform(.011,.038),
                  rng.choice(['satin','silver_ink','head','silver_ink']),rng)
        f=turn(f,.012,-.0175,.008,.1)
        smear(b,f,.0027,.005,rng.choice(['satin','band','silver_ink']),rng,.00028)
    b.done()


def shutter_index():
    """Output of the shutter drive on the left shoulder of W07.
    The two ports straddle a geared spindle. Only the final eight degrees
    are in shot. The index arm sweeps over the scale and seats at the stop.
    """
    a=-pi/6
    r=radial(a)
    f=place(.719*r+Y*(H+.010),tangent(a),r)
    b=Batch('07_index_plate')
    b.box(turn(f,0,.014,-.00014),.091,.077,.0014,'dark',.0004,.012,4)
    b.box(turn(f,0,.014,.00044),.088,.074,.0007,'band',.00021,.011,4)
    # Keep the existing pair of tooling holes exposed.
    b.lathe(f,[(.016,.0004),(.016,.0032),(.014,.005),(.012,.005),(.011,.011),
               (.010,.012)],['parker','turned','band','chromate','jaws'],28,True)
    b.pin(at(f,0,0,.010),at(f,0,0,.0262),.008,'turned',24,bevel=.001)
    for k in [-1,1]:
        for y in (-.014,.041):
            screw(b,turn(f,.035*k,y,.0007),.0036,'parker',sunk=True)
    def tick(a,d,h):
        return turn(f,-sin(a)*d,cos(a)*d,h,a)
    # Recessed oxide sector. The two end marks are longer than the rundown marks.
    sector=[]
    for j in range(28):
        v=radians(-43+86*j/27)
        sector.append(b.row([tick(v,d,.00095)[0] for d in (.034,.049)]))
    for j in range(1,len(sector)):
        b.strip(sector[j-1],sector[j],'dark',False,False)
    for j in range(-4,5):
        long=abs(j)==4
        g=tick(radians(8*j),.0445,.00116)
        b.box(g,.0029 if long else .0015,.008 if long else .004,.00051,
              ('lacquer' if j<0 else 'label') if long else 'head',.00015)
    # The blade rides on a keyed spindle. Its stand-off casts a real moving shadow.
    b.done()
    b=Batch('07_shutter_index')
    g=turn(f,0,0,.026)
    shape=[(-.011,-.005),(-.004,-.011),(.004,-.011),(.011,-.005),
           (.0051,.037),(0,.043),(-.0051,.037)]
    b.profile(g,lambda e:fillet(shape,.0016+e,3),
              [(-.0007,-.0032),(0,-.0025),(0,.0025),(-.0007,.0032)],'parker',True)
    b.box(turn(g,0,.024,.00303),.005,.022,.0011,'head',.00035,.0015)
    b.box(turn(g,0,.035,.00361),.0092,.008,.0012,'lacquer',.00035,.0015)
    b.box(turn(g,0,.039,.00362),.005,.002,.00098,'silver_ink',.00021)
    screw(b,turn(g,0,0,.0031),.0053,'satin')
    index=b.done(f[0])
    for frame,angle in LID_KEYS:
        index.rotation_euler.y=radians(32+8*angle)
        index.keyframe_insert('rotation_euler',index=1,frame=frame)
    index.animation_data.action.name='DOME_07_index_travel'
    base.sync(index,'S4')


def rail_keeper():
    """Short sewn soft eye on the upper ferrule. No gravity on this loop.
    The folded webbing bears on the clevis pin. Small shoulder movement
    excites a slow torsional rebound in its free end.
    """
    b=Batch('01_upper_stop')
    f=place(Y*(H+.114)+X*(B-.009)+Z*.165,X,Y)
    b.profile(f,lambda e:rect(.034+2*e,.021+2*e,.0085+e,4),
              [(-.0007,-.009),(0,-.0075),(0,.0075),(-.0007,.009)],'band',True)
    b.profile(f,lambda e:rect(.0345,.0215,.0085,4),[(0,-.0054),(0,.0054)],'parker',True)
    b.box(turn(f,.017,0,0),.009,.018,.018,'band',.001,.002)
    # The head catches the light on a turn. Clearance for an oblong glove below.
    g=place(at(f,.027,0,0),X,-Z)
    for side in (-1,1):
        b.box(turn(g,-.004,.008*side,0),.019,.003,.011,'jaws',.0006,.001)
    b.pin(at(g,0,-.0106,0),at(g,0,.0106,0),.0031,'turned',14)
    b.box(turn(g,-.006,0,.005),.004,.018,.0014,'turned',.0003)
    b.done()

    b=Batch('01_soft_eye')
    # Doubled-back tape. Loft all four edges and the two woven selvages.
    rows=[]
    edges=[[],[]]
    for j in range(65):
        t=j/64
        if j<=6 or j>=58:
            u=(j if j<=6 else j-64)*pi/12
            x=-.0043*cos(u)
            y=.0043*sin(u)
            v=0
        else:
            u=(j-6)*TAU/52
            x=.056*sin(u/2)
            y=.0043*cos(u/2)+.012*(1-cos(u))+.0097*sin(u)*(1-cos(u))
            v=(.022*sin(u)+.0043*sin(2*u)+.010)*(1-cos(u))*.62
        rows.append(at(g,x,v,y))
    bands=[]
    for j,p in enumerate(rows):
        t=j/64
        along=(rows[(j+1)%64]-rows[(j-1)%64]).normalized()
        w=Z+Y*(.17*sin(3*pi*t)+.94*sin(2*pi*t))
        w=(w-along.dot(w)*along).normalized()
        n=along.cross(w)
        bands.append(b.row([p+w*x+n*h for x,h in rect(.0104,.0018)]))
        edges[0].append(p+w*.00485)
        edges[1].append(p-w*.00485)
    for j in range(1,len(bands)):
        for k in range(4):
            b.face((bands[j-1][k-1],bands[j-1][k],bands[j][k],bands[j][k-1]),
                   'checking_blue' if 11<j<16 else 'webbing',True)
    for path in edges:
        pipe(b,path,.00053,'thread',5)
    for i in (10,18,19):
        p=rows[i]
        b.pin(p-.0052*Z,p+.0052*Z,.00114,'band',7)
    eye=b.done(g[0])
    for frame,a,d in [(-38,-6,5),(2,-1,9),(41,11,-3),(70,14,-10),(98,5,-6),
                       (148,-5,1),(219,0,2),(279,4,-1)]:
        eye.rotation_euler=(0.,radians(a),radians(d))
        eye.keyframe_insert('rotation_euler',frame=frame)
    eye.animation_data.action.name='DOME_01_soft_eye_flex'
    base.sync(eye,'S4')


def caulking():
    """Two butt joints in the pale liner and intermittent squeeze-out in the rebate."""
    rng=random.Random(SEED+716)
    b=Batch('07_reseal')
    for a in (.425,2.725):
        g=place(.622*radial(a)+Y*(H-.128),-tangent(a),radial(a))
        g=turn(g,0,0,0,rng.uniform(.08,.22))
        b.box(g,.0033,.012,.00073,'dark',.00026)
        b.box(turn(g,.002,0,.0002),.0017,.010,.00078,'cab_silver',.0003)
        b.box(turn(g,0,.0078,-.00078),.007,.005,.0014,'residue',.00042,.001)
    for a,d in [(.11,.60),(2.48,.43),(4.62,.48),(5.45,.39)]:
        pts=[]
        for j in range(58):
            r=.6273+.00044*sin(j*.63+a)+rng.uniform(-.00021,.00021)
            v=a+d*j/57
            h=.12734+.00037*sin(j*.45+a)+.00018*sin(j*1.7)
            pts.append(radial(v)*r+Y*(H-h))
        pipe(b,pts,.00106,'primer',5)
    for k in range(54):
        a=rng.choice([.44,2.74,-.42,4.97])+rng.uniform(-.19,.24)
        r=.628+rng.uniform(-.0016,.0016)
        p=r*radial(a)+Y*(H-.128)
        b.pin(p+.001*Y,p-.00048*Y,rng.uniform(.00022,.00057),rng.choice(['thread','band','residue']),5)
    b.done()


def hem(b,f,w,d,tone,peel=0):
    """Adhesive strip lifting at the right edge with a wrinkle at the fold."""
    bands=[]
    for k in range(18):
        t=k/17
        d0=d*(.5+.022*sin(8*k))
        h=.0006+peel*max(0,(t-.72)/.28)**2+.00032*sin(21*t)*sin(pi*t)
        x=w*(t-.5)-.33*h
        tip=.0006*sin(7*t)+.00026*cos(31*t)
        bands.append(b.row([at(f,x,dy+tip,h+z+sin(t*18)*dy*.053) for dy,z in
                     [(-d0,-.00038),(d0,-.00038),(d0,.00038),(-d0,.00038)]]))
    for k in range(1,len(bands)):
        b.strip(bands[k-1],bands[k],tone,False)
    b.face(bands[-1],tone)
    b.face(bands[0][::-1],tone)


def cabin_repairs():
    """Removable fabric squares, a cable saddle and tape on the worn webs."""
    rng=random.Random(SEED+49)
    b=Batch('07_service_webs')
    for i in (0,2,5):
        a=(i+.5)*pi/3
        f=place(.698*radial(a)+Y*(H-.119),-tangent(a),radial(a))
        pad=turn(f,.056 if i!=2 else -.057,-.005,0,.14 if i==0 else -.086)
        b.box(turn(pad,0,0,.0008),.024,.023,.0022,'primer',.0006,.003)
        b.box(turn(pad,.001,.0002,.0022),.021,.021,.0029,'cloth' if i==0 else 'band',.0007,.001)
        for k in range(7):
            b.box(turn(pad,.003*k-.009,0,.00363),.0015,.020,.00056,'thread' if i==0 else 'jaws',.0002)
        if i==0:
            for j in range(24):
                p=at(pad,rng.uniform(-.009,.01),rng.uniform(-.009,.01),.0036)
                b.pin(p,p+.0016*pad[1]-.0004*pad[2]-.0011*Y,.00039,'label',5)
            # Low-profile anchor at the cable test point with a clipped tail.
            q=turn(f,-.061,-.008,0,.082)
            b.box(turn(q,0,0,.0021),.026,.020,.005,'satin',.0012,.003)
            b.box(turn(q,0,0,.005),.015,.008,.004,'band',.001,.002)
            b.box(turn(q,-.004,0,.0071),.027,.004,.0016,'thread',.00047)
            b.box(turn(q,.002,0,.0075),.006,.006,.003,'cab_silver',.0007,.001)
            hem(b,turn(f,.002,.028,.00004,-.09),.038,.013,'vinyl',.0028)
            for k in [-1,1]:
                b.box(turn(f,.005*k+.002,.028,.00124,.34),.002,.008,.00061,'parker',.00018)
        if i==2:
            hem(b,turn(f,-.005,.028,0,.062),.044,.011,'chromate',.0035)
            hem(b,turn(f,-.026,.027,.0011,-.18),.012,.014,'silver_ink',.0009)
        # A worn outline from the old, wider pad. Small torn corners.
        for k in [-1,1]:
            smear(b,turn(f,k*.040,0,0,pi/2),.0034,.032,'silver_ink',rng)
    b.done()


def dust_cap():
    """Tether for the captive plug on the left eye, in free fall."""
    a=5*pi/6
    f=place(.698*radial(a)+Y*(H-.119),-tangent(a),radial(a))
    g=turn(f,.034,-.012,.019)
    b=Batch('03_eye_lanyard')
    path=[]
    for j in range(53):
        t=j/52
        x=-.110*t+.017*sin(1.82*pi*t)
        y=.029*t+.012*sin(1.74*pi*t)+.012*sin(pi*t)
        h=.098*t+.021*sin(pi*t)+.008*sin(2*pi*t)
        path.append(at(g,x,y,h))
    pipe(b,path,.00175,'thread',8)
    # The braid has a dark service tracer travelling on its outside.
    trace=[]
    for k,p in enumerate(path):
        u=k*TAU/6
        trace.append(p+.00159*(sin(u)*g[2]+cos(u)*g[3]))
    pipe(b,trace,.00046,'chromate',5)
    b.pin(path[0],path[4],.003,'cab_silver',10,bevel=.00055)
    b.pin(path[-8],at(g,-.120,.021,.099),.0032,'checking_blue',10,bevel=.00074)
    b.pin(path[-5],path[-4],.0034,'silver_ink',10)
    # Ribbed plug, softly restrained, stands off the metalwork.
    q=turn(g,-.126,.021,.102,-.4)
    b.lathe(q,[(.010,-.009),(.011,-.008),(.011,.003),(.013,.004),
               (.013,.007),(.011,.009)],['dark','parker','band','silver_ink','band'],24,True)
    b.lathe(q,[(.008,.0088),(.007,.0098)],'checking_blue',16,True)
    b.box(turn(q,0,0,.01),.010,.002,.00066,'thread',.0002)
    for j in range(10):
        t=j*TAU/10
        b.box(turn(q,.011*cos(t),.011*sin(t),-.001,t),.0019,.0023,.008,'band',.0005)
    cap=b.done(g[0])
    for frame,a,c in [(-25,-4,5),(15,-2,7),(68,7,-4),(115,5,-5),
                     (164,-8,2),(198,-4,6),(232,3,3),(286,6,-4)]:
        cap.rotation_euler=(radians(c),radians(a),0)
        cap.keyframe_insert('rotation_euler',frame=frame)
    cap.animation_data.action.name='DOME_03_plug_drift'
    base.sync(cap,'S4')


def hinge_service():
    """01 is the one parked drive seen over the glass. Pickup lead,
    strain relief, locktabs and the last trace of an earlier gauge strip.
    """
    b=Batch('01_position_pickup')
    rng=random.Random(SEED+56)
    p=V((1.401-.101*cos(radians(35.3)),.104+.101*sin(radians(35.3)),0))
    # The stationary brake shaft, its locking collars and two dry seals.
    f=place(p,X,Y)
    for side in (-1,1):
        a,b0=(.044,.081) if side>0 else (.044,.078)
        for t in [a+.003,b0-.005]:
            b.lathe(turn(f,0,0,t*side),[(.0356,-.0028),(.037,-.0019),(.037,.0016),
                      (.036,.0029),(.034,.0029),(.034,-.0028)],
                     ['jaws','parker','turned','jaws','dark','dark'],24)
        for t in (.107,.118,.125,.148):
            b.pin(at(f,0,0,side*t),at(f,0,0,side*(t+.002)),.0118,'chromate' if t==.148 else 'parker',18)
        for k in range(2):
            v=side*(.277+k*.030)
            b.pin(at(f,0,0,v-.0017),at(f,0,0,v+.0017),.0326,'band',22)
    # Witness stroke crosses the collar, barrel and housing.
    q=place(p,Z,X)
    for k in range(3):
        smear(b,turn(q,-.018,.012+.001*k,.0327-k*.00048,.057),.0018,.021,'oxide',rng,.00021)
    b.box(turn(q,0,0,.0402),.048,.014,.001,'band',.00036,.001)
    glyph(turn(q,.007,0,.04086),'01',.011,'silver_ink')
    for j in range(5):
        b.box(turn(q,-.019+.0035*j,0,.04085),.001+rng.random()*.0012,.008,.00044,'silver_ink',0)
    for x in [-.072,.038]:
        for y in [-.013,.013]:
            screw(b,turn(q,x,y,.031),.0046,'jaws',sunk=True)
    # Sensor on bracket and external glands. Coordinates in the local frame of the deck.
    deck=place(V((1.217,.0196,0)),Z,X)
    g=turn(deck,.222,.016,.015,.024)
    b.box(g,.037,.055,.032,'band',.0016,.005)
    b.box(turn(g,0,0,.016),.033,.050,.005,'jaws',.0012,.004)
    for i in [-1,1]:
        screw(b,turn(g,0,i*.017,.018),.0044,'parker',sunk=True)
    lead=[(.041,.051,.064),(.054,.051,.064),(.067,.052,.062),(.077,.053,.059),
          (.086,.050,.053),(.095,.044,.043),(.102,.035,.031),(.106,.026,.021),
          (.111,.016,.014),(.119,.009,.010),(.132,.005,.008),(.159,.003,.008),
          (.176,.004,.008),(.184,.007,.009),(.192,.012,.013),(.200,.015,.015),(.211,.016,.015)]
    cable=[at(deck,*v) for v in lead]
    pipe(b,cable,.0047,'dark',10)
    b.pin(cable[0]-.005*Z,cable[1],.011,'turned',8,bevel=.001)
    b.pin(cable[1]-.002*Z,cable[2],.0087,'parker',16,bevel=.001)
    for k in range(4):
        b.pin(cable[1]+Z*k*.003,cable[1]+Z*(k*.003+.001),.0095,'jaws',14)
    b.pin(cable[-3],cable[-1],.007,'chromate',10,bevel=.001)
    for k in (4,6):
        b.pin(cable[k],cable[k+1],.00517,'thread',10)
    for idx in (10,12):
        g=turn(deck,*lead[idx])
        b.box(turn(g,0,0,-.0068),.012,.039,.004,'parker',.001,.002)
        b.pin(at(g,-.004,0,0),at(g,.004,0,0),.0065,'jaws',12,bevel=.0007)
        b.box(turn(g,0,0,-.0018),.008,.027,.004,'band',.001,.002)
        screw(b,turn(g,0,-.011,0),.0034,'turned',sunk=True)
    # Broken strokes on the cylinder where the spanner bears.
    for side in [-1,1]:
        for j in (-1,1):
            a=side*.292+j*.034
            for k in range(4):
                smear(b,turn(q,a+.003*k-.004,-.004+.002*k,.0264,1.4),.0015,.009,
                      'jaws' if k%2 else 'head',rng,.001)
    # The exposed thermal blanket is locally re-taped over the cable inspection point.
    hem(b,turn(deck,-.151,.001,.00021,.047),.079,.024,'cloth',.0037)
    hem(b,turn(deck,-.127,.003,.0012,-.081),.022,.038,'patch',.0014)
    for i in range(9):
        u=-.179+.007*i
        b.pin(at(deck,u,-.007,.0014),at(deck,u+.005,-.0068,.0014),.00065,'thread',5)
    b.done()


def id_maintenance():
    # Compression rims and two position marks beside the EVA sockets.
    b=Batch('07_rail_stops')
    rng=random.Random(SEED+48)
    f=place(Y*H+X*(B-.009),Z,X)
    for sig in [-1,1]:
        g=turn(f,sig*.228,0,.114)
        # The little keeper is anchored in the bored end of the pin.
        b.lathe(turn(g,0,0,.0158),[(.007,-.002),(.007,.0005),(.006,.0011),
                 (.0046,.0011),(.0046,-.002)],['jaws','turned','head','parker','dark'],18)
        for j in range(3):
            smear(b,turn(g,.005+j*.0014,-.0007,.0168,.31),.00097,.008,'jaws',rng)
        b.box(turn(g,-sig*.013,.0003,.0171,.05*sig),.003,.012,.00061,'band',.00022)
        b.box(turn(g,-sig*.013,.0031,.01751,.05*sig),.003,.004,.00039,
              'oxide' if sig==1 else 'silver_ink',.00014)
        for j in range(4):
            smear(b,turn(f,sig*.228+(.032+.003*rng.random())*sig,.007+j*.004,.01,rng.uniform(-.27,.27)),.00173,.012,
                  rng.choice(['primer','band','turned']),rng)
    g=place(.738*radial(pi/6)+Y*(H+.01),tangent(pi/6),radial(pi/6))
    # Raised edge, scuffed at the ends by the rivet set.
    for k in (-1,1):
        b.box(turn(g,0,k*.01048,.00109),.091,.00113,.00073,'band',.0002)
        b.lathe(turn(g,k*.0393,0,.00106),[(.0031,-.0004),(.0031,.00056),
                (.0024,.0011),(.001,.0011),(.0009,.00055)],['band','head','jaws','parker','dark'],14)
        for j in range(3):
            smear(b,turn(g,.004*j+k*.031,-.0084,.00112,.29*k),.0011,.0071,'jaws',rng,.00031)
    # Short strip of wrinkled amber tape left after a gauge was taken out.
    hem(b,turn(g,-.004,-.030,.00009,-.127),.046,.012,'chromate',.0032)
    hem(b,turn(g,.012,-.029,.00144,.125),.012,.018,'silver_ink',.0019)
    b.done()


# Assembly

def build():
    """Only public entry point. Leaves the world, cameras and illumination unchanged."""
    global COL,RNG
    COL=bpy.data.collections.new('DOME')
    bpy.context.scene.collection.children.link(COL)
    RNG=random.Random(SEED)
    M.clear()
    palette()
    finishes()
    skirt()
    landing_ring()
    crown()
    for i in range(PANES):
        frame(i)
        retainer_screws(i)
        rail(i)
        mullion(i)
        insulation(i)
        side_shutter(i)
    retainer_screws(PANES)
    lockwire()
    round_shutter()
    for i in range(PANES+1):
        pane_id(i)
        latch(i)
    cabin_tie_downs()
    bezel_seams()
    service_plug()
    crown_fittings()
    wire_pairs()
    edge_wear()
    shutter_index()
    rail_keeper()
    caulking()
    cabin_repairs()
    dust_cap()
    hinge_service()
    id_maintenance()
