"""The terminal float. All dimensions in metres. Local crane X points down
the jib. The slew ring, the housing and the unloaded fall are independent.
Most batch origins are world coordinates. Machinery origins are local to the
pedestal or bedplate. To move a crane change its base anchor and boom tip.
HOIST_HEIGHTS sets the sheave axle. See fall() for the hook clearance.
Fixed parts are batched by assembly, with no procedural geometry at render.
"""
import math, random
from math import pi, tau, sin, cos, atan2, sqrt
import bpy
from mathutils import Vector as V, Matrix
import base, shared, craft

# Quantities follow the anchor lists. Counts in base are authoritative.
SEED = 31907
SEED_SHELL, SEED_DRAIN, SEED_EDGE = SEED+91, SEED+29, SEED+37
SEED_TARP, SEED_PATH, SEED_REPAIRS = SEED+500, SEED+52, SEED+4
JIB_BAYS = 18
DECK_WATTS, DECK_EMISSION, RED_EMISSION = 400.,3.,8.

Z = base.DECK_Z
X,Y = [n/2 for n in base.FLOAT_SIZE]
A,B = [n/2 for n in base.HALL_SIZE[:2]]
Q = base.QUAY_X
HOOK_SCALE = (1.,.866)
HOIST_HEIGHTS = (18.9,Z+base.BAY_H+2.61)
COLUMNS = (-80,-34,34,80)
PONTOONS = (-50,50)
CARGO = ((-91,-36,.035),(-88,-41,-.045),(-79,-49,.32),(-53,-31,.012),
         (-53,-34.6,.03),(-74,21,-.24),(-57,26,.021))
FENDERS = (-54,-45,-35,-29,-20,-13,-6,3,14,22,31,39)
SCUPPERS = (-89,-70,-37,-29,27,39,76,84)
LAMPS = ((-85,-15,9),(-63,16,7),(-90,44,5),(-20,-46,5),(29,-55,5),
         (84,-41,6),(67,39,5),(12,46,6))
WEST_DRAINS = (58,-48)       # distances south on the quay
RESCUE_BOATS = ((36,-61.74),(-83,61.67))
TYRE_RADII = {1:.97,4:1.37,10:1.13}
FOULED_TAILS = (0,2,11)
DRY_FLATS = (0,2,3)
PALLET_TRUCKS = ((-84,-26,.31),(-61,21,-.748))
DRAFT_SITES = COLUMNS
SHELL_BEDS = ([(x,PONTOONS[0]) for x in COLUMNS] +
              [(x,PONTOONS[-1]) for x in (COLUMNS[0],COLUMNS[-1])])
BOARDING_STEPS = 13
STAIR_FLIGHTS = 2
HATCH_BLANKS = ((-59,-43),(-65,25))
REPAINT = ((-55,16),(-51,-18),(-86,-53),(-92,24))
DECK_PATHS = ((-97,-5,48,-.75),(-92,5.3,37,.09),(-87,-1,45,.8),
              (-94,-13,38,7),(-82,19,38,-9))
RAILS = (((-99.7,-64.64),(-85,-64.64)),((-76,-64.64),(99.62,-64.64)),
         ((99.62,-64.64),(99.62,-5.2)),((99.62,5.2),(99.62,64.62)),
         ((99.62,64.62),(-99.5,64.62)),((-99.5,64.62),(-99.5,54)))
S = (-1,1)
UP=V((0,0,1))
SIGNS=((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
       (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))
CUBE=((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))


# ---- Finishes

def old_coat(mat,c,coords,threshold=.65,strength=.57):
    """Thin runoff and pinholes in enamel. Stick to the object's frame so the
    pattern on the fall follows it during the swing."""
    nt=mat.node_tree
    n=nt.nodes.new
    p=craft.principled(mat)
    def src(socket,kind='RGBA'):
        if socket.is_linked: return socket.links[0].from_socket
        val=n('ShaderNodeValue' if kind=='VALUE' else 'ShaderNodeRGB')
        val.outputs[0].default_value=socket.default_value
        return val.outputs[0]
    pos=n('ShaderNodeTexCoord').outputs['Object']
    scale=n('ShaderNodeVectorMath'); scale.operation='MULTIPLY'
    scale.inputs[1].default_value=coords
    nt.links.new(pos,scale.inputs[0])
    streak=n('ShaderNodeTexNoise')
    nt.links.new(scale.outputs[0],streak.inputs[0])
    streak.inputs['Scale'].default_value=1.
    streak.inputs['Detail'].default_value=5.1
    fine=n('ShaderNodeTexNoise')
    nt.links.new(pos,fine.inputs[0])
    fine.inputs['Scale'].default_value=7.37
    fine.inputs['Detail'].default_value=3.6
    mix=n('ShaderNodeMixRGB')
    mix.inputs[0].default_value=.31
    nt.links.new(streak.outputs[0],mix.inputs[1])
    nt.links.new(fine.outputs[0],mix.inputs[2])
    gain=n('ShaderNodeMapRange')
    gain.inputs[1].default_value=threshold-.083
    gain.inputs[2].default_value=threshold+.011
    gain.inputs[4].default_value=strength
    nt.links.new(mix.outputs[0],gain.inputs[0])
    loss=n('ShaderNodeMixRGB')
    nt.links.new(gain.outputs[0],loss.inputs[0])
    nt.links.new(src(p.inputs['Base Color']),loss.inputs[1])
    loss.inputs[2].default_value=shared.linear(c)
    nt.links.new(loss.outputs[0],p.inputs['Base Color'])
    rough=n('ShaderNodeMixRGB')
    rough.inputs[2].default_value=(.67,.67,.67,1)
    nt.links.new(gain.outputs[0],rough.inputs[0])
    nt.links.new(src(p.inputs['Roughness'],'VALUE'),rough.inputs[1])
    nt.links.new(rough.outputs[0],p.inputs['Roughness'])
    bump=n('ShaderNodeBump')
    bump.invert=True
    bump.inputs['Strength'].default_value=.37
    bump.inputs['Distance'].default_value=.0024
    nt.links.new(gain.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])

def broken_water(mat):
    """The breeze ruffles standing water in the pan of each deck plate.
    Isolate the gloss mask from craft.wet so exposed dry steel stays still."""
    p=craft.principled(mat); nt=mat.node_tree
    make=nt.nodes.new; link=nt.links.new
    wet=p.inputs['Roughness'].links[0].from_node
    wet.inputs[3].default_value=.067
    mask=wet.inputs[0].links[0].from_socket
    normal=p.inputs['Normal'].links[0].from_socket
    uv=make('ShaderNodeMapping')
    uv.inputs['Scale'].default_value=(1.43,.632,1.)
    uv.inputs['Rotation'].default_value[2]=.20944
    link(make('ShaderNodeNewGeometry').outputs['Position'],uv.inputs['Vector'])
    # The pattern moves west, tilted 12 degrees off X. Key the node itself.
    for f in (-4,224):
        uv.inputs['Location'].default_value[0]=.0145*f
        uv.inputs['Location'].keyframe_insert(data_path='default_value',index=0,frame=f)
    for fc in nt.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'
    gust=make('ShaderNodeTexNoise')
    gust.inputs['Scale'].default_value=2.72
    gust.inputs['Detail'].default_value=2.27
    gust.inputs['Roughness'].default_value=.414
    link(uv.outputs[0],gust.inputs['Vector'])
    bump=make('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.0043
    link(mask,bump.inputs['Strength'])
    link(gust.outputs['Fac'],bump.inputs['Height'])
    link(normal,bump.inputs['Normal'])
    link(bump.outputs[0],p.inputs['Normal'])


def materials():
    m={k:shared.material(k,'PORT_') for k in ('ivory','graphite','ink','yellow','alloy','rubber')}
    for key,c,met,r in [
        ('deck','4D6377',.23,.46),('chock','475765',.28,.51),('keel','1E2B36',.19,.37),
        ('water','C76441',.09,.39),('lime','E2DABE',.026,.545),('oyster','B3A68B',.02,.79),('salt','C3BBA7',.14,.4),
        ('slag','734330',.27,.64),('zinc','828880',.45,.39),('shell','959B93',.29,.39),
        ('boom','BF8F43',.18,.41),('hoist','866637',.2,.37),('oxide','924531',.15,.38),
        ('boat','CA602F',.15,.41),('window','203149',.46,.129),('line','2E3337',.45,.32),
        ('scuff','333F4A',.18,.38),('patch','637480',.19,.41),('dry','55636D',.22,.52),
        ('traffic','D2B77C',.07,.43),('chalk','A1ACAC',.08,.43),('casing','4F646C',.20,.36),
        ('porcelain','BCC1B5',.11,.32),('cast','555B5B',.58,.36),('rust','B26E35',.15,.58),
        ('timber','92816C',.024,.61),('dunnage','675446',.045,.62),('paleWood','B7A582',.019,.57),
        ('sea_glass','425868',.326,.207),('smoke','645850',.214,.287),
        ('awning','8A8174',.18,.472),('grey_jib','BFC3B9',.194,.359),
        ('pool','3C5565',.165,.29),('wheel','35424C',.142,.236),
        ('forging','787B7B',.448,.336),('bearing','C6C8C1',.514,.294),
        ('dog','D2A357',.264,.34),('palm','494D42',.03,.52),('seat','B4A999',.583,.302),('oldID','90703E',.11,.54),
        ('EMIT_Lantern','FFB56A',.11,.32),('EMIT_Obstruction','FF1006',.05,.26)]:
        mat=m[key]=bpy.data.materials.new('PORT_'+key)
        mat.use_nodes=True
        p=craft.principled(mat)
        mat.diffuse_color=p.inputs['Base Color'].default_value=shared.linear(c)
        p.inputs['Metallic'].default_value=met
        p.inputs['Roughness'].default_value=r
        if 'EMIT' in key:
            nt=mat.node_tree
            bulb=nt.nodes.new('ShaderNodeBlackbody')
            deck_lamp='Lantern' in key
            bulb.inputs[0].default_value=shared.LAMP_K['deck' if deck_lamp else 'filtered']
            if not deck_lamp:
                lens=nt.nodes.new('ShaderNodeMixRGB')
                lens.blend_type='MULTIPLY'
                lens.inputs[0].default_value=1.
                nt.links.new(bulb.outputs[0],lens.inputs[1])
                lens.inputs[2].default_value=mat.diffuse_color
                bulb=lens
            nt.links.new(bulb.outputs[0],p.inputs['Emission Color'])
            p.inputs['Emission Strength'].default_value=DECK_EMISSION if deck_lamp else RED_EMISSION
            mat.cycles.emission_sampling='NONE'
    for k in ['deck','shell','keel','boom','water','slag','oyster','hoist','boat','salt','zinc',
              'yellow','graphite','casing','dry','chock','cast','oxide']:
        craft.vary(m[k],hue=.013,value=.293,rough=.158,scale=.41)
    for k in ['shell','keel','water','boom','salt']:
        craft.grime(m[k],color=(.09,.047,.024),amount=.34,height=1.15)
    for k,c,s,t,v in [
        ('grey_jib','84705A',(3.,2.6,.59),.626,.56),('pool','3F535B',(.67,1.48,1),.628,.48),('wheel','596976',(.54,3.96,1),.495,.81),
        ('forging','493C36',(7,7,4),.571,.67),('dog','5A473C',(8,9,5),.566,.662),
        ('oldID','563320',(1.34,3.9,.741),.5,.87),('yellow','694328',(5.7,5.7,3.1),.626,.94),('graphite','897B6D',(2,2,1.3),.66,.45),
        ('salt','7D4E2C',(2.4,2.4,.46),.662,.75),('shell','6A5740',(2.17,2.17,.203),.635,.49),
        ('boom','70341F',(2.97,2.97,.69),.655,.81),('hoist','393537',(5.8,5.8,1.48),.661,.71),
        ('keel','6B4534',(1.81,1.81,.41),.619,.47),('water','302D2B',(2.17,2.17,.73),.629,.64),
        ('oyster','554934',(5.,5.,2.),.574,.76),('traffic','465668',(.615,2.13,.75),.54,.91),
        ('chalk','475D69',(.73,2.12,.6),.541,.93),('scuff','526571',(.37,3.25,1),.52,.81),
        ('deck','394348',(.52,1.35,1.1),.595,.46),('oxide','53382C',(1,1,.43),.613,.73)]:
        old_coat(m[k],c,s,t,v)
    for k in ('deck','traffic','chalk','scuff','patch'):
        craft.wet(m[k],puddles=.345 if k=='scuff' else .45,scale=.167,darken=.59,seed=3)
    craft.wet(m['pool'],puddles=.87,scale=.57,darken=.72,seed=17)
    for k in ('deck','pool'):
        broken_water(m[k])
    return m


# ---- Static geometry. Millimetre-scale work stays in the assembly mesh.

class Batch:
    def __init__(self,name,origin=(0,0,0),angle=0):
        self.name='PORT_'+name
        self.origin=origin
        self.angle=angle
        self.v=[]; self.f=[]; self.mi=[]; self.mats={}; self.sm=[]
    def add(self,v,f,m,smooth=False):
        off=len(self.v)
        self.v.extend(v)
        self.f.extend(tuple(off+i for i in face) for face in f)
        self.mi.extend([self.mats.setdefault(m,len(self.mats))]*len(f))
        self.sm.extend([smooth]*len(f))
    def box(self,c,d,m,R=None):
        c=V(c)
        a,b,h=[i*.5 for i in d]
        u,v,w=V((a,0,0)),V((0,b,0)),V((0,0,h))
        if R is not None:
            if isinstance(R,(int,float)): R=Matrix.Rotation(R,3,'Z')
            u,v,w=R@u,R@v,R@w
        self.add([c+x*u+y*v+z*w for x,y,z in SIGNS],CUBE,m)
    def beam(self,a,b,w,h,m):
        a,b=V(a),V(b)
        self.box((a+b)/2,(w,h,(b-a).length),m,(b-a).to_track_quat('Z','Y').to_matrix())
    def rod(self,a,b,r,m,n=8,r2=None):
        a,b=V(a),V(b)
        t=(b-a).normalized(); u=t.orthogonal().normalized(); v=t.cross(u)
        circle=[cos(tau*i/n)*u+sin(tau*i/n)*v for i in range(n)]
        p=[a+r*f for f in circle]+[b*(1.)+(r if r2 is None else r2)*f for f in circle]
        faces=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
        self.add(p,faces+[tuple(reversed(range(n))),tuple(range(n,n*2))],m,n>=7)
        self.sm[-2:]=[False]*2
    def drum(self,x,y,z0,z1,r,m,n=24,r2=None):
        self.rod((x,y,z0),(x,y,z1),r,m,n,r2)
    def wire(self,a,b,sag,r,m='line',count=8):
        a,b=V(a),V(b); prev=a
        for j in range(1,count+1):
            u=j/count
            q=a.lerp(b,u)-4*u*(1-u)*sag*UP
            self.rod(prev,q,r,m,5); prev=q
    def done(self):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        for m in self.mats: mesh.materials.append(MAT[m])
        mesh.polygons.foreach_set('material_index',self.mi)
        mesh.polygons.foreach_set('use_smooth',self.sm)
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh)
        COL.objects.link(ob)
        ob.location=self.origin; ob.rotation_euler.z=self.angle
        return ob

def loft(g,rows,m,smooth=False,ends=True):
    """Stack closed CCW rings along their normal. Caps share no smooth group."""
    n=len(rows[0]); height=len(rows)-1
    f=[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i)
       for k in range(height) for i in range(n)]
    if ends: f.extend([tuple(reversed(range(n))),tuple(range(n*height,n*(height+1)))])
    g.add([pt for row in rows for pt in row],f,m,smooth)
    if ends:g.sm[-2:]=[False,False]

def section(x0,y0,w,d,z,r):
    # clipped square plate, full widths
    a=w*.5; b=d*.5
    return [(x0+u,y0+v,z) for u,v in [(-a+r,-b),(a-r,-b),(a,-b+r),(a,b-r),
                                         (a-r,b),(-a+r,b),(-a,b-r),(-a,-b+r)]]

def soft_box(g,c,size,r,m):
    x,y,z=c; w,d,h=size
    loft(g,[section(x,y,w-2*t,d-2*t,z+e*(h*.5-t),r-.52*t)
            for t,e in [(r*.66,-1),(0,-1),(0,1),(r*.66,1)]],m)

def tube(g,points,radii,m,n=10,wide=1):
    """Smooth bent and tapered section. No closing discs at internal elbows."""
    pts=[V(p) for p in points]
    rings=[]
    for i,p in enumerate(pts):
        t=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        if not i: u=t.orthogonal().normalized()
        v=t.cross(u).normalized()
        u=v.cross(t).normalized()
        r=radii[i] if isinstance(radii,(list,tuple)) else radii
        rings.append([p+r*(cos(j*tau/n)*u+wide*sin(j*tau/n)*v) for j in range(n)])
    loft(g,rings,m,True)

def ring(g,c,ax,ay,r,s,t,m,n=12,k=5):
    """Elliptical link in the ax,ay plane."""
    a,b=V(ax).normalized(),V(ay).normalized()
    w=a.cross(b).normalized()
    verts=[]; faces=[]
    for j in range(n):
        u=tau*j/n
        p=V(c)+a*(r*cos(u))+b*(s*sin(u))
        v=(a*(s*cos(u))+b*(r*sin(u))).normalized()
        for i in range(k):
            v0=j*k+i; v1=j*k+(i+1)%k
            verts.append(p+t*(v*cos(tau*i/k)+w*sin(tau*i/k)))
            faces.append((v0,(v0+k)%(n*k),(v1+k)%(n*k),v1))
    g.add(verts,faces,m,True)

def chain(g,a,b,pitch=.19,w=.031,heavy=False):
    t=V(b)-V(a)
    n=max(2,round(t.length/pitch))
    u=t.normalized()
    v=(u.cross(V((1,0,0)))).normalized()
    for j in range(n):
        c=V(a)+t*((j+.5)/n)
        m=('oyster' if j>n*.68 else 'slag') if heavy else ('slag' if j%7==4 else 'line')
        ring(g,c,u,v if j%2 else u.cross(v),t.length/n*.5+w*1.12,2.46*w,w,m,8,5)

def ladder(g,x,y,z,end,theta=0,cage=True,rail='boom',diameter=.082):
    forward=V((cos(theta),sin(theta),0))
    right=UP.cross(forward)
    p=V((x,y,z))
    n=math.ceil((end-z)/.312)
    for e in S:
        g.rod(p+right*e*.32,p+right*e*.32+(end-z+.88)*UP,.5*diameter,rail,7)
    for j in range(1,n+1):
        c=p+UP*((end-z)*j/n)
        g.rod(c-right*.32,c+right*.32,.025,'zinc',6)
        if j%7==0:
            for e in S:
                a=c+right*e*.32
                g.rod(a,a-forward*((.46+1.225*j/n) if cage else .37),.038,'zinc',6)
    if cage:
        centre=p+forward*.27
        for h in range(2,round(end-z)+1):
            angle=2.21
            points=[centre+UP*h+.474*(forward*cos(angle*u/6)+right*sin(angle*u/6)) for u in range(-6,7)]
            tube(g,points,.024,'boom',5)
        for t in [-1.53,0,1.53]:
            a=centre+.47*(forward*cos(t)+right*sin(t))
            g.rod(a+UP*2,a+UP*(end-z+.75),.028,'zinc',5)

def rails(g,a,b,col='zinc',broken=-1,height=1.12):
    a,b=V(a),V(b); n=math.ceil((b-a).length/2.1)
    v=UP.cross((b-a).normalized())
    for j in range(n+1):
        p=a.lerp(b,j/n)
        g.rod(p-UP*.003,p+UP*height,.036,col,6)
        if j==n: break
        q=a.lerp(b,(j+1)/n)
        if j==broken:
            k=p.lerp(q,.32)+.27*v-.07*UP
            g.beam(p+.085*UP,k+.085*UP,.037,.165,'slag')
            g.beam(k+.085*UP,q+.085*UP,.037,.165,'hoist')
        else:
            g.beam(p+.085*UP,q+.085*UP,.04,.165,'hoist')
    for h,r in ((height,.045),(.54*height,.028)):
        g.rod(a+UP*h,b+UP*h,r,col,8)


# ---- Ballast, welded deck and mezzanine cut-out

def ballast():
    g=Batch('Ballast | reel caisson')
    x,y=[u/2 for u in base.THROAT]
    h=Z-.6; k=base.PIT_Z; d=-base.FLOAT_DRAFT
    g.box((0,0,(d+k)/2),(A*2,B*2,k-d),'keel')
    for e in S:
        g.box((e*(A+x)/2,0,(k+h)/2),(A-x,2*B,h-k),'keel')
        g.box((0,e*(B+y)/2,(k+h)/2),(2*x,B-y,h-k),'keel')
    g.done()
    for y in PONTOONS:
        g=Batch('Float | pontoon %d'%y)
        g.box((0,y,d+4),(180,21,8),'keel')
        for s in S:
            g.drum(90*s,y,d,d+8,10.0,'keel',24)
        for x in COLUMNS:
            g.drum(x,y,d+7,4.9,8.85,'keel',44)
            g.drum(x,y,1.32,2.18,8.89,'water',44)
            g.drum(x,y,2.18,2.46,8.89,'salt',44)
            g.drum(x,y,2.46,4.95,8.9,'shell',44)
            g.drum(x,y,4,5.1,8.95,'shell',44,11)
            g.rod((x,y,-14),(x,0,4),1.25,'graphite',16)
            for e in S:
                if abs(x+e*20)<90: g.rod((x,y,4),(x+e*20,y,-16.5),1.13,'keel',14)
        g.done()

def deck():
    g=Batch('Transfer deck | hatch excluded')
    def slab(x0,x1,y0,y1):
        # Recess the edge below the nosing. Keep the top dimension exact
        # without duplicating the visible shell faces.
        g.box(((x0+x1)/2,(y0+y1)/2,Z-.057),(x1-x0,y1-y0,.114),'deck')
        x0=max(x0,-X+.24); x1=min(x1,X-.24)
        y0=max(y0,-Y+.49); y1=min(y1,Y-.14)
        g.box(((x0+x1)/2,(y0+y1)/2,Z-.677),(x1-x0,y1-y0,1.126),'deck')
    slab(A,X,-Y,Y)
    slab(-X,-A,-61.55,Y)
    slab(-X,-85,-Y,-61.55)
    slab(-76,-A,-Y,-61.55)
    for e in S:
        slab(-A,A,*sorted((e*B,e*Y)))
        for a,b in ([(-X,X)] if e==1 else [(-X,-85),(-76,X)]):
            g.box(((a+b)/2,e*(Y-.533 if e<0 else Y-.187),Z-1.031),(b-a-.07,.326,1.855),'shell')
        g.box((e*(X-.14),0,Z-1.031),(.28,2*Y-.09,1.855),'shell')
        for x in COLUMNS:
            end=60.8 if (e,x)==(-1,-80) else 64.5
            g.box((x,e*end*.5,4.1),(3,end,1.6),'graphite')
        for i in range(-12,13):
            end=60.8 if (e,i)==(-1,-10) else 64.7
            g.box((8*i,e*(end+25)*.5,4.5),(.29,end-25,1.1),'zinc')
        g.box((0,e*50,4.33),(198,3.86,1.33),'graphite')
    g.box((Q+.535,0,2.61),(1.044,128,3.02),'keel')
    g.done()

def weldment():
    # Weathered deck plates. Offset butt seams between courses. Leave bare
    # plate for the tower footings. No line crosses either half of the hall.
    g=Batch('Butt seams and drainage')
    for j in range(-16,16):
        y=j*4.
        spans=[(-99.8,99.8)] if abs(y)>24 else [(-99.8,-42.7),(42.7,99.8)]
        if j==-16: spans=[(-99.8,-85.2),(-75.8,99.8)]
        for a,b in spans:
            g.box(((a+b)/2,y,Z+.001),(b-a,.032,.005),'chock')
            x=a+(6.1 if j%2==1 else 12.2)
            while x<b-.5:
                g.box((x,y+2,Z+.001),(.038,4,.005),'chock')
                x+=12.2
    g.done()

def traffic():
    g=Batch('Transfer lane and landing')
    for side in S:
        # Worn lane margins. A stop line before the two doors.
        for a,b,y in [(Q+.39,-43.,base.BAY_W*.5+.24),(43.,base.SPUR[0][0]-.64,4.1)]:
            g.box(((a+b)/2,y*side,Z+.006),(b-a,.24,.007),'traffic')
            for j in range(9):
                x=a+(b-a)*(j+.5)/9.
                g.box((x,(y+.43)*side,Z+.005),(3.21,.135,.006),'chalk')
            x=b-.51 if a<0 else a+.51
            g.box((x,(y*.54)*side,Z+.006),(.32,y*.85,.006),'traffic')
        for x in (-96,-89,-82,-75,-68,-61,-54,-47):
            g.box((x,side*6.06,Z+.006),(2.76,.095,.007),'chalk')
        # Pier pedestrian markings well clear of the bitts.
        for x in (Q+3.21,Q+5.12):
            for a,b in [(14,32),(35,58)]:
                g.box((x,side*(a+b)/2,Z+.005),(.116,b-a,.005),'chalk')
        for a,b in [(-74.7,-51),(-26,19),(43,93)]:
            g.box(((a+b)*.5,side*(Y-2.52),Z+.004),(b-a,.187,.006),'traffic')
    for x,y,z in base.CRANES:
        for j in range(27):
            if j in (5,6,17):continue
            a=tau*j/27
            g.box((x+6.49*cos(a),y+6.49*sin(a),Z+.007),(.24,1.135,.008),'traffic',a)
    for x,y,z in base.BOLLARDS:
        for s in S:
            g.box((x+.35,y+2.1*s,Z+.006),(2.41,.151,.007),'traffic')
    g.done()

def patchwork():
    rng=random.Random(SEED_REPAIRS)
    g=Batch('Shut blanks | scrubbed patches')
    for x,y in HATCH_BLANKS:
        g.box((x,y,Z+.022),(4.8,3.8,.048),'chock')
        for e in S:
            g.rod((x+e*2.38,y-1.9,Z+.055),(x+e*2.38,y+1.9,Z+.055),.026,'slag')
            g.rod((x-2.4,y+e*1.88,Z+.055),(x+2.4,y+e*1.88,Z+.055),.026,'zinc')
    for x,y in REPAINT:
        g.box((x,y,Z+.003),(6.5,2.61,.005),'patch')
        for j in range(12):
            g.box((x+rng.uniform(-2.1,2.1),y+rng.uniform(-1.2,1.2),Z+.007),
                  (rng.uniform(.3,2.85),rng.uniform(.03,.16),.005),'chock',rng.uniform(-.08,.08))
    g.done()

def runoff():
    rng=random.Random(SEED_PATH+38)
    g=Batch('Gratings and shallow pans')
    def damp(x,y,a,b,z,m):
        # Broken shelter marks and deep water on the depressed side of a weld.
        rows=[(x,y,z)]
        for i in range(37):
            t=tau*i/37
            u=1+.084*sin(7*t+.38)+.102*sin(5*t+x)+rng.uniform(-.124,.094)
            rows.append((x+cos(t)*a*u,y+sin(t)*b*u,z))
        g.add(rows,[(0,i+1,(i+1)%37+1) for i in range(37)],m)
    for k,(x,y) in enumerate(((-46.18,12.482),(-59.1,18.0),(-79.6,-55.56),
                               (-66.14,-53.8),(-35.11,-53.6),(21.65,-56.4))):
        # Outside the wheel paths, grating flush to within a centimetre.
        damp(x-.24,y+.02,1.93,1.088,Z+.0038,'pool')
        g.box((x,y,Z+.006),(.806,1.398,.012),'cast')
        g.box((x,y,Z+.012),(.733,1.327,.006),'ink')
        for j in range(-7,8):
            g.box((x,y+j*.089,Z+.016),(.725,.029,.009),
                  'zinc' if j!=5 or k%2 else 'oxide')
        for s in S:
            g.box((x+.232*s,y,Z+.018),(.043,1.287,.012),'graphite')
            g.box((x+s*.373,y,Z+.013),(.052,1.375,.013),'seat')
    for k,(x,y,a,b) in enumerate(((-61,21,.81,.65),(-72.9,25.38,1.31,.693),
                         (-70.12,28.,1.18,.82),(-66.9,27.85,.38,.232),
                         (-69.4,28.72,.511,.419))):
        damp(x,y,a,b,Z+.0049+.00032*k,'dry')
    for k,(x,y,a,b) in enumerate(((-51.7,13.6,1.65,.702),(-50.16,12.92,.418,.343),
                 (-39.85,8.28,.993,.604),(-40.53,7.64,.52,.101),(-48.1,14.82,.789,.511),
                 (-58.78,22.8,1.96,1.008),(-73.6,-55.45,1.82,.725),(-79.6,-51,1.18,1.73),
                 (-92.2,-46.15,2.026,.54),(-72.6,-43.1,.784,2.075),(-4.9,-46.8,1.72,1.39))):
        damp(x,y,a,b,Z+.0027+.00014*(k%3),'pool')
    g.done()

    # Turning tracks at pallet-truck wheel pitch. On the wet part of the
    # approach the displaced film is still dark to one side of each tread.
    g=Batch('Turning arc at the returns')
    for s in S:
        prev=None
        for j in range(109):
            t=j/108
            theta=-.748+.819*t
            x=-61+17.4*(sin(theta)+sin(.748))
            y=21+17.4*(-cos(theta)+cos(.748))
            u=V((-sin(theta),cos(theta),0))
            a=V((x,y,Z+.0076))+.598*s*u
            w=.074*rng.uniform(.79,1.34)
            row=[a+f*w*u for f in (-1.,-.7,-.44,.833)]
            if prev and rng.random()>.171:
                g.add(prev+row,[(2,6,7,3)],'wheel')
                if rng.random()>.271:g.add(prev+row,[(0,4,5,1)],'scuff')
            prev=row
    g.done()


def tyre_scuffs():
    # Interrupted, polished paths at wheel pitch. Broken shoulders where the
    # tread runs out of oil. Paper-thin paint sits flush in a single layer.
    rng=random.Random(SEED_PATH)
    g=Batch('Worn wheel paths')
    for i,(x,y,gap,bend) in enumerate(DECK_PATHS):
        for s in S:
            prev=None
            for j in range(137):
                u=j/136
                a=x+u*gap
                b=y+s*1.12+bend*u*u+.018*sin(44*u)
                z=Z+.0041+i*.00054
                if rng.random()<.114:
                    prev=None
                    continue
                h=rng.uniform(.091,.162)
                row=[(a,b-h,z),(a,b+h*.387,z),(a,b+h*.593,z),(a,b+h,z)]
                if prev:
                    g.add(prev+row,[(0,4,5,1)],'scuff')
                    if rng.random()<.742:
                        g.add(prev+row,[(2,6,7,3)],'scuff')
                prev=row
    g.done()

def perimeter():
    g=Batch('Deck guard | six welded sections')
    for j,(a,b) in enumerate(RAILS):
        rails(g,(*a,Z),(*b,Z),'zinc',6 if j==1 else -1)
    g.done()

def stairs():
    g=Batch('Two flights | boarding landing')
    # Down over the south column in a notch in the deck edge.
    for j in range(STAIR_FLIGHTS):
        e=1-2*j; y=-64.05+j*1.6
        z=Z-2.31*j
        for s in S:
            a=(-80.5-e*2.09,y+s*.72,z-.09)
            b=(-80.5+e*2.09,y+s*.72,z-2.4)
            g.beam(a,b,.11,.21,'shell')
            for delta in (1.12,.63):
                g.rod(V(a)+UP*delta,V(b)+UP*delta,.053,'boom')
            for r in (0,.5,1):
                c=V(a).lerp(V(b),r)
                g.rod(c,c+UP*1.12,.041,'boom')
        for k in range(BOARDING_STEPS):
            u=(k+.5)/BOARDING_STEPS; x=-80.5+e*(u-.5)*4.18
            g.box((x,y,z-2.31*u),(4.18/BOARDING_STEPS,1.48,.098),'zinc')
            g.box((x+e*.14,y,z-2.31*u+.02),(.07,1.48,.097),'boom')
        x=-80.5+e*3.25
        g.box((x,-63.23,z-2.435),(2.33,3.42,.25),'graphite')
        g.beam((x,-61.56,4.97),(x,-63.19,z-2.48),.22,.27,'shell')
        rails(g,(x-1.14,-64.91,z-2.31),(x+1.14,-64.91,z-2.31),'boom')
    g.box((-83.75,-64.06,5.868),(2.33,1.73,.256),'deck')
    rails(g,(-85,-61.42,6),(-76,-61.42,6),'boom')
    g.done()


# ---- Hull fittings and splash zone


def tide_mark():
    # The old trim is marked on the exposed west end only. Broken course
    # of hard scale on the lip of the rubbing strake. Scraped away in two
    # whole bays where a saddle has just been unshackled.
    rng=random.Random(SEED_SHELL+222)
    g=Batch('Lifted boot paint and salt',(Q,0,0),-pi/2)
    for a,b in ((36.05,46.85),(47.26,50.82),(51.21,63.68),(-63.74,-47.24)):
        prev=None
        n=int((b-a)/.16)
        for j in range(n+1):
            x=a+(b-a)*j/n
            z=1.368+.054*sin(x*1.97)+.036*sin(x*3.491)+rng.uniform(-.045,.085)
            tooth=1+.442*sin(x*2.1)+rng.uniform(-.43,.67)
            rim=[(x,-.022,z+.096*tooth),(x,-.072-.065*tooth,z+.045),
                 (x,-.071-.08*tooth,z-.196*tooth),(x,-.019,z-.275*tooth)]
            if prev and rng.random()<.953:
                for k in range(3):
                    m=rng.choice(('lime','oyster','oyster','salt','slag','zinc','salt'))
                    if k==2:m=rng.choice(('palm','slag','rust'))
                    g.add([prev[k],prev[k+1],rim[k+1],rim[k]],[(0,1,2,3)],m)
                if tooth>1.33:
                    g.rod((x,-.094,z-.117),(x,-.244,z-.079),.118,'oyster',5,.039)
            prev=rim
        # A narrow remnant of the boot top catches the open western sky.
        for j in range(2):
            w=(b-a)*(.39 if j else .512)
            g.box((a+w*.5+j*(b-a)*.564,-.044,2.171),(w,.039,.306 if j==0 else .232),
                  'lime' if j==0 else 'chalk')
    g.done()

def south_work():
    g=Batch('South shear repairs and transits')
    y=-Y+.37
    # Some shell plating dates from the last docking, including two scupper
    # bays. Dark lips to the doubling plates and small tabs for a shore sling.
    for k,(x,w,m) in enumerate(((-71.19,1.023,'patch'),(-69.02,.761,'patch'),
              (-55.1,3.34,'chock'),(-46.616,2.25,'zinc'),(-35.11,1.38,'cast'),
              (-17.7,4.32,'patch'),(-5.95,2.54,'shell'),(11.46,2.763,'oldID'),
              (14.497,2.021,'cast'),(18.478,1.179,'chock'),(43.233,2.715,'chock'),
              (71.809,4.714,'casing'),(83.345,1.826,'casing'),(89.55,1.23,'cast'))):
        z=4.878+.043*cos(x)
        g.box((x,y-.008,z),(w,.057,1.17),m)
        g.box((x,y-.047,z-.531),(w+.04,.065,.088),'graphite' if k!=4 else 'zinc')
        if k%3==2:
            for e in S:
                g.box((x+e*w*.34,y-.102,z-.163),(.245,.204,.62),'cast')
                g.rod((x+e*w*.34,y-.209,z-.17),(x+e*w*.34,y-.242,z-.17),.108,'ink',8)
    # Galvanised saddle plates sandwich the lower return. Oxide follows
    # the stand-offs onto the underside in three irregular lengths.
    for k,(x,d) in enumerate(((-63.93,5.61),(-41.39,7.38),(-24.41,3.68),
                              (29.501,5.188),(50.67,4.42),(86.31,3.16))):
        for e in S:
            q=V((x+e*d*.5,y-.188,4.483))
            g.box(q,(.556,.245,.641),'slag' if e<0 else 'chock')
            g.rod(q,q+V((0,-.141,0)),.158,'cast',8)
            g.rod(q+V((0,-.137,0)),q+V((0,-.168,0)),.081,'seat',6)
        a=(x-d*.5,y-.242,4.362); b=(x+d*.5,y-.242,4.33)
        g.wire(a,b,.679+.256*(k%3),.077,'line',10)
        if k in (0,1,5):
            g.wire(a,b,1.32-.054*k,.045,'hoist',12)
    # Two inspection landings chained under the edge, outboard of the hull.
    # They serve the low valves. Hang a narrow access ladder on the inner web.
    for j,(x,L,z) in enumerate(((-35.41,7.31,1.928),(64.38,5.19,2.37))):
        def pt(u,v,h):
            return V((x+u,-64.1+v,z+h))
        g.box(pt(0,0,-.115),(L,1.56,.213),'graphite')
        rails(g,pt(-L/2,-.736,0),pt(L/2,-.736,0),'boom',height=.984)
        for s in S:
            a=s*(L/2-.162)
            g.box(pt(a,0,-.247),(.32,1.733,.162),'zinc')
            g.beam(pt(a,.66,-.326),pt(a,2.68,4.811-z),.161,.284,'chock')
            g.beam(pt(a,-.662,-.26),pt(a-.533*s,-.41,4.599-z),.123,.158,'zinc')
            rails(g,pt(a,-.729,0),pt(a,.733,0),'hoist',height=.984)
        a=L*.5-.773
        ladder(g,x+a,-63.472,z,4.611,-pi*.5,False)
        # A handwheel, a pair of flanges and a battered cap.
        a=-L*.21
        g.rod(pt(a,.366,.044),pt(a,.366,4.81-z),.194,'cast',12)
        for h in (.192,.574,1.09):
            g.rod(pt(a,.366,h),pt(a,.366,h+.116),.286,'oxide',12)
        g.rod(pt(a,.366,.897),pt(a,-.155,.897),.089,'shell',8)
        ring(g,pt(a,-.155,.897),(1,0,0),UP,.341,.341,.048,'boom',18,6)
        g.rod(pt(a-.34,-.155,.897),pt(a+.34,-.155,.897),.041,'hoist',6)
        if not j:
            g.box(pt(.19,.262,.46),(.92,.583,.95),'patch')
            g.box(pt(.19,.262,.962),(1.033,.625,.141),'cast')
    g.done()


def shell_beds():
    # Low-water colonies. Individual patches stand proud, interrupted on
    # the south where the welded datum and its surrounds are scraped bare.
    rng=random.Random(SEED_SHELL)
    for x,y in SHELL_BEDS:
        g=Batch('Intertidal shell bed',(x,y,0))
        phase=rng.random()*tau
        n=264
        def line(t,r,z):
            return (r*cos(t),r*sin(t),z)
        skirt=[]
        for j in range(n):
            t=tau*j/n
            r=8.893+rng.uniform(-.035,.05)
            cleared=(y<0 and abs(t-1.5*pi)<.045)
            if cleared: r-=.235
            z=.713+.123*sin(5*t+phase)+.109*sin(11*t+phase)+rng.uniform(-.08,.10)
            if 1.232+sin(8*t-phase)<rng.uniform(.38,.828): z*=.495
            skirt.append([line(t,r-.17,-.26),line(t,r+.017,.126+rng.uniform(-.116,.105)),
                          line(t,r+.109,z*.687),line(t,r+.052,z),line(t,8.726,z+.012)])
        for j,strip in enumerate(skirt):
            for k,m in enumerate(('slag','oyster','lime','oyster')):
                other=skirt[(j+1)%n]
                if rng.random()<.27: m=rng.choice(('slag','palm','lime','oyster'))
                g.add([strip[k],other[k],other[k+1],strip[k+1]],[(0,1,2,3)],m)
            t=j*tau/n
            if y<0 and abs(t-1.5*pi)<.055:continue
            if sin(t)<.36 and rng.random()<.46:
                v=V((cos(t),sin(t),0))
                for k in range(1+rng.randrange(3)):
                    c=V(strip[2])+rng.uniform(-.222,.223)*UP+rng.uniform(-.126,.126)*v.cross(UP)
                    g.rod(c-.122*v,c+v*rng.uniform(.054,.145),rng.uniform(.08,.211),
                          rng.choice(('oyster','oyster','slag','palm','salt')),5,.045)
        g.done()

def scale_digits(g,at,text,m,h=.1):
    segs=('abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg')
    strokes=((.31,.931,.565,.131),(.546,.72,.133,.479),(.546,.27,.133,.48),
             (.31,.062,.565,.124),(.069,.27,.133,.48),(.069,.72,.133,.479),(.31,.5,.565,.127))
    x,y,z=at
    for j,d in enumerate(text):
        for k in segs[int(d)]:
            u,v,w,b=strokes[ord(k)-97]
            g.box((x+(u+.8*j)*h,y,z+v*h),(w*h,.018,b*h),m)

def draught():
    for x in DRAFT_SITES:
        g=Batch('Raised draught scale',(x,PONTOONS[0]-8.891,0))
        # Mounted to a welded datum bar outside the rounded shoe.
        g.box((0,.052,1.49),(.57,.161,3.44),'keel')
        g.box((0,-.033,1.75),(.566,.011,.85),'water')
        g.box((0,-.033,2.32),(.566,.011,.285),'salt')
        for j in range(17):
            z=-.2+.2*j
            g.box((-.188,-.048,z+.023),(.205 if j%5==1 else .134,.02,.046),'boom')
            m='oyster' if z<.7 else 'oxide' if 2.15<z<2.4 else 'ivory'
            scale_digits(g,(-.031,-.048,z),str(round((base.FLOAT_DRAFT+z)*10)),m)
        g.done()

def drain(g,x,z,rng):
    # Local -Y is seaward. A slightly cocked downpipe shoe, two tarred
    # repairs and a fan of thinner oxide paths below the corners.
    soft_box(g,(x,-.044,z),(.97,.096,.45),.043,'slag')
    g.box((x,-.093,z),(.72,.047,.27),'ink')
    g.box((x,-.173,z-.174),(.92,.32,.095),'zinc')
    for s in S:
        g.box((x+s*.426,-.173,z),(.064,.311,.33),'zinc')
        g.rod((x+s*.453,-.09,z+.094),(x+s*.453,-.19,z+.094),.043,'alloy',7)
        c=x+s*.369; w=rng.uniform(.22,.48)
        # Primer exposed beneath the corners where the outlet lip has lifted.
        g.add([(c-w,-.006,z-.138),(c+w*.92,-.006,z-.138),
               (c+w*.573,-.006,z-.489),(c-.061,-.006,z-.836),
               (c-w*.632,-.006,z-.506)],[(4,3,2,1,0)],'slag')
        for k in range(6):
            a=c+rng.uniform(-.146,.146)
            w=rng.uniform(.037,.164)
            h=rng.uniform(.69,z-4.125)
            m=rng.choice(['oxide','slag','slag','rust','hoist'])
            last=None
            for j in range(8):
                t=j/7
                v=a+sin(t*5.65+k)*.016
                d=w*(1.-t*.954)*rng.uniform(.74,1.33)
                zt=z-.177-(h-.177)*t
                edge=[(v-d,-.008-.002*k,zt),(v+d,-.008-.002*k,zt)]
                if last:g.add(last+edge,[(0,2,3,1)],m)
                last=edge

def scuppers():
    rng=random.Random(SEED_DRAIN)
    g=Batch('South scuppers',(0,-Y+.37,0))
    for x in SCUPPERS:
        drain(g,x,5.48,rng)
    g.done()
    g=Batch('Quayside scuppers',(Q,0,0),-pi/2)
    for u in WEST_DRAINS: drain(g,u,5.42,rng)
    g.done()

def plate_id(g,x,y,z,old=False):
    # A cast W and the berth index on the aged yellow route board.
    g.box((x,y,z),(2.95,.13,1.41),'graphite')
    g.box((x,y-.067,z),(2.83,.045,1.29),'oldID' if old else 'boom')
    if old:
        for t,w in ((-1.337,.102),(-1.306,.08),(-1.22,.041),(.994,.048),(1.166,.102)):
            g.add([(x+t-w,y-.091,z+.64),(x+t+w,y-.091,z+.64),
                   (x+t+.033,y-.091,z-.31+.21*cos(11*t))],[(0,2,1)],'slag')
        g.box((x,y-.102,z-.585),(2.83,.023,.107),'slag')
    a=[(-1.134,.486),(-.866,-.449),(-.61,.216),(-.367,-.449),(-.085,.486)]
    for (u,h),(v,k) in zip(a[:-1],a[1:]):
        w=atan2(k-h,v-u)
        g.box((x+(u+v)/2,y-.11,z+(h+k)/2),(sqrt((v-u)**2+(k-h)**2)+.069,.043,.154),
              'ink',Matrix.Rotation(-w,3,'Y'))
    scale_digits(g,(x+.235,y-.103,z-.5),'2','ink',1)
    for j in S:
        for e in S:
            g.rod((x+j*1.321,y-.08,z+.51*e),(x+j*1.321,y-.124,z+.51*e),.037,'zinc',6)

def apron():
    rng=random.Random(SEED_EDGE)
    g=Batch('West rubbing strake and shore services',(Q,0,0),-pi/2)
    # Laminate above a replaceable shoe. Keep the ends clear of the bridle.
    for h,w,m in ((1.216,.22,'oxide'),(1.707,.68,'water'),(2.114,.106,'salt'),
                  (3.78,.354,'chock'),(4.7,.127,'hoist')):
        g.box((0,-.013,h),(127.85,.061,w),m)
    for x in range(-61,64,4):
        g.box((x,-.06,3.35),(.153,.15,4.29),'graphite')
        g.box((x,-.133,3.39),(.177,.048,4.23),'zinc' if x in (-5,47) else 'chock')
        for z in (1.46,3.84,5.62):
            g.box((x,-.126,z),(.52,.2,.258),'ink')
            for s in S:
                g.rod((x+s*.162,-.22,z),(x+s*.162,-.26,z),.052,'cast',6)
        if x<60 and rng.random()<.31:
            y=rng.uniform(.38,.92)
            g.box((x+1.654,-.003,2.837),(2.92,.022,y),'patch' if x==47 else 'graphite')
    for x in (-54,59.85):
        plate_id(g,x,-.135,3.14)
    # Service droppers, far enough outboard to clear the saddle rubbers.
    for x in (48.97,-27.62,-59.94):
        for e in S:
            g.drum(x+e*.419,-.24,.08,5.77,.087,'zinc',8)
            for z in (1.51,3.74,5.54):
                g.rod((x+e*.419,.06,z),(x+e*.419,-.311,z),.093,'slag')
        for j in range(17):
            z=.34+j*.332
            g.rod((x-.422,-.246,z),(x+.422,-.246,z),.042,'boom',7)
    g.done()
    g=Batch('Coaming | south')
    y=-Y+.37
    # Rolled channel, spaced shear webs, inset lift and drain pockets.
    for a,b in [(-99.88,-85.05),(-75.94,99.81)]:
        for z,w,m in [(5.945,.098,'zinc'),(5.77,.107,'ink'),(4.14,.225,'graphite')]:
            g.box(((a+b)/2,y-.068,z),(b-a,.224,w),m)
        for x in range(math.ceil(a),math.floor(b),4):
            if min(abs(x-j) for j in SCUPPERS)<.941:continue
            g.box((x,y-.067,4.95),(.119,.142,1.53),'chock')
            g.box((x,y-.146,4.95),(.199,.059,1.504),
                  'salt' if x in (-51,9,13,53,57) else 'slag' if x in (-47,45,49,73) else 'zinc')
            if rng.random()<.25:
                g.box((x+1.68,y-.047,4.88),(1.42,.107,.532),'chock')
                g.box((x+1.68,y-.12,4.88),(1.21,.084,.345),'ink')
            if rng.random()<.31:
                g.box((x-.352,y-.015,5.39),(.404,.044,.68),'slag')
    plate_id(g,-93.42,y-.184,4.946,old=True)
    # Intake and return along the soffit in three short runs. Gaps reveal the
    # underside and water, and let the service catenaries read separately.
    for a,b in [(-73,-47),(-42,17),(61,88)]:
        for i in range(2):
            h=3.867-i*.325; dy=.61+i*.37
            tube(g,[(a-1,y+dy,4.92),(a-1,y+dy,h+.43),(a-.89,y+dy,h+.17),
                    (a-.71,y+dy,h+.048),(a,y+dy,h),(b,y+dy,h),
                    (b+.71,y+dy,h+.048),(b+.89,y+dy,h+.17),(b+1,y+dy,h+.43),
                    (b+1,y+dy,4.92)],.152 if i==0 else .1,'shell' if not i else 'slag')
            for x in range(a+1,b,5):
                g.rod((x-.127,y+dy,h),(x+.127,y+dy,h),.187,'chock',8)
                g.box((x,y+dy,h+.522),(.094,.128,1.16),'zinc')
        for x in (a,b):
            g.rod((x-.24,y+.61,3.867),(x+.24,y+.61,3.867),.28,'hoist',14)
    for a,b,d in [(-70,-54,.98),(-54,-45,1.47),(-17,-4,1.28),(44,61,1.11),(61,67,.5)]:
        g.wire((a,y+.437,4.27),(b,y+.437,4.35),d,.069,'line',14)
        g.wire((a,y+.488,4.27),(b,y+.512,4.35),d*1.14,.039,'zinc',14)
    for x in COLUMNS:
        # Brackets to the supporting column. Leave the boarding notch clear.
        for w in (-5.77,4.48):
            if x==-80 and w<0:continue
            g.beam((x+w,-55.84,.78),(x+w,-63.71,4.32),.451,.64,'chock')
            g.beam((x+w,-55.84,.49),(x+w,-63.71,4.03),.655,.092,'zinc')
    g.done()

def bollards():
    g=Batch('Double bitts | four warps')
    for x,y,z in base.BOLLARDS:
        g.rod((x+.133,y-.61,z),(x+.133,y+.61,z),.133,'alloy',18)
        g.box((x,y,Z+.092),(1.37,2.47,.19),'graphite')
        for s in S:
            g.box((x+s*.703,y+.163*s,Z+.014),(.144,1.97,.019),'slag')
            g.box((x+.18*s,y+s*1.216,Z+.012),(.799,.216,.015),'oxide')
        for e in S:
            u=y+e*.65
            g.drum(x,u,Z+.19,Z+.29,.46,'hoist',16)
            g.drum(x,u,Z+.29,z+.26,.32,'ink',20)
            g.drum(x,u,z+.26,z+.37,.427,'boom',20)
            g.drum(x,u,z+.37,z+.397,.324,'graphite',20)
            for s in S:
                g.rod((x+s*.54,u,Z+.18),(x+.22*s,u,z-.055),.092,'zinc')
    g.done()

def fenders():
    rng=random.Random(SEED)
    for i,y in enumerate(FENDERS):
        r=TYRE_RADII.get(i,1.26)
        z=2.48+rng.uniform(-.33,.21)
        g=Batch('Earthmover tyre %02d'%i,(Q-.69,y,z))
        # Two beads, moulded sidewall, rounded shoulder, flat tread and open bore
        prof=[(-.41,.39),(.41,.39),(.47,.49),(.46,.74),(.38,.931),(.30,.985),
              (-.30,.985),(-.38,.931),(-.46,.74),(-.47,.49)]
        v=[]; f=[]; n=28; k=len(prof)
        for j in range(n):
            t=tau*j/n
            for l,(u,w) in enumerate(prof):
                v.append((u*r,r*w*cos(t),r*w*sin(t)))
                a=j*k+l; b=j*k+(l+1)%k
                f.append((a,b,(b+k)%(n*k),(a+k)%(n*k)))
            rot=Matrix.Rotation(t,3,'X')
            g.box((0,r*.99*cos(t),r*.99*sin(t)),(.66*r,.099,.165),'rubber',rot)
        g.add(v,f,'rubber',True)
        ring(g,(-r*.469,0,0),(0,1,0),UP,r*.54,r*.54,.038,'line',24,5)
        for e in S:
            a=(.54,(1.05+rng.uniform(-.18,.19))*e,5.56-z)
            b=(0,.49*r*e,.81*r)
            g.box((.634,a[1],a[2]),(.24,.39,.59),'slag')
            g.rod((.31,a[1],a[2]),(.7,a[1],a[2]),.124,'zinc')
            chain(g,a,b,.227,.041)
            ring(g,b,UP,(1,0,0),.21,.13,.048,'zinc')
        if y<=-35 or y>=39:
            # Worn shoulders and broken patches of chalk on the outer bead.
            for a,b,m in ((.06,.924,'cast'),(1.47,2.75,'line'),(3.42,4.03,'cast')):
                pts=[(-r*.464,r*.715*cos(a+(b-a)*j/9),r*.715*sin(a+(b-a)*j/9)) for j in range(10)]
                tube(g,pts,.049,m,6)
            for j in range(5 if i!=1 else 2):
                a=.232+j*.14-.532*i
                g.box((-.469*r,.798*r*cos(a),.798*r*sin(a)),(.026,.132,.071),
                      'chalk' if j in (0,3) else 'zinc',Matrix.Rotation(a,3,'X'))
        if i in FOULED_TAILS:
            c=(.05,.61*r,-.74*r); p=(.27,.47,-z-.63)
            chain(g,c,p,.225,.051,True)
            for j in range(72):
                u=rng.uniform(.19,1)
                v=V(c).lerp(V(p),u)
                v.x+=rng.uniform(-.175,.175); v.y+=rng.uniform(-.16,.16)
                g.rod(v,v+UP*rng.uniform(.068,.19),rng.uniform(.049,.116),
                      rng.choice(['oyster','slag','zinc','oyster','shell']),5,.025)
        g.done()


# ---- Pedestal cranes and keyed hanging loads

def warning(g,x,y,h):
    g.drum(x,y,h,h+.31,.115,'ink',10)
    g.drum(x,y,h+.31,h+.58,.132,'EMIT_Obstruction',12)
    g.drum(x,y,h+.58,h+.622,.13,'ink',10)

def jib(g,i,start,end):
    a,b=V(start),V(end)
    t=(b-a).normalized()
    v=V((0,1,0)); u=t.cross(v)
    n=JIB_BAYS
    def pos(j,s,w):
        tap=min(1,.49+.18*j,.37+.165*(n-j))
        return a.lerp(b,j/n)+tap*(v*s*(1.68-.47*j/n)+u*w*1.25)
    for j in range(n):
        col='oxide' if j<2 or j>=n-3 else ('boom' if not i else 'grey_jib')
        for s in S:
            for w in S:
                ap=pos(j,s,w); aq=pos(j+1,s,w)
                g.rod(ap,aq,.137,col,10)
                if j in (2,7,12,15):
                    # Section connections, doubled plate and a row of keeper pins.
                    g.rod(ap-.236*t,ap+.236*t,.183,'hoist' if not i else 'zinc',10)
                    g.rod(ap-.06*t,ap+.06*t,.225,'graphite',10)
                if j in (0,1,3,8,15):
                    g.rod(aq-.154*t,aq+.125*t,.155,col,10)
            e=(-1)**j
            diagonal='oxide' if (i,s,j) in ((0,1,8),(0,1,9),(1,-1,5),(1,-1,12)) else col
            g.rod(pos(j,s,e),pos(j+1,s,-e),.082,diagonal,7)
            g.rod(pos(j,e,s),pos(j+1,-e,s),.068,col,7)
            if j in (0,2,7,12,15,17):
                g.rod(pos(j,s,-1),pos(j,s,1),.106,col,8)
                g.rod(pos(j,-1,s),pos(j,1,s),.106,col,8)
    # Heel snubbers land on a through axle, with paired fresh hoses to the ram heads.
    pivot=pos(2,0,-1)
    g.rod(pivot-v*1.81,pivot+v*1.81,.246,'graphite',16)
    for s in S:
        ball=pivot+s*v*1.41
        g.rod(ball,ball+v*.28*s,.351,'hoist',16)
        x=V((.83,s*1.928,start[2]-2.27))
        g.rod(x,x.lerp(ball,.60),.246,'hoist',14)
        g.rod(x.lerp(ball,.575),x.lerp(ball,.625),.292,'graphite',14)
        g.rod(x.lerp(ball,.62),ball,.139,'alloy',14)
        g.wire(x+v*s*.17+UP*.226,x.lerp(ball,.55)+s*.211*v,.41,.057,'rubber')
        # Wire from the clutch drum over three rollers to the tip block.
        p=pos(2,s,.93)+.285*u
        g.rod((2.22,s*1.236,start[2]),p,.053,'line',7)
        for j in (2,7,12,15):
            w=pos(j,s,1)+.068*u
            g.rod(w-v*.21,w+v*.21,.178,'line',10)
            q=pos(j,s,1)+.269*u
            if j>2: g.wire(p,q,.12,.041,'line',5)
            p=q
        g.wire(p,b+UP*.64+s*.338*v,.088,.04,'line',4)
        g.box(b+v*s*.671,(1.57,.224,1.22),'oxide')
        g.rod(b+v*s*.023,b+v*s*.58,.615,'line',24)
        g.rod(b+v*s*.54,b+v*s*.626,.692,'hoist',24)
        g.rod(b+v*s*.755,b+v*s*.826,.412,'graphite',16)
        g.rod(b+v*s*.817,b+v*s*.921,.294,'alloy',6)
    g.rod(b-v*.99,b+v*.99,.225,'zinc',16)
    g.box(b+UP*.654,(.84,1.53,.164),'graphite')
    warning(g,b.x,0,b.z+.728)
    warning(g,*pos(10,1,1))

def pedestal_services(g,i,h):
    """An older cable trunk makes a detour round the bearing inspection hatch.
    Stripes originate at the brackets. Permit the runoff to fade unevenly
    across each conical course, with the longest leach under the gallery."""
    rng=random.Random(SEED_DRAIN+17*i)
    bearing=-1.52 if i else 1.06
    def unit(a):
        return V((cos(a),sin(a),0))
    def column(a,z,offset=0):
        return unit(a)*(3.65-1.17*(z-Z)/(h-.75-Z)+offset)+UP*z
    levels=[Z+t*(h-.75-Z) for t in (.348,.74)]
    # Uneven oxide fans at a few anchors. Broad orange weathering at the
    # wettest one, narrow dark runs beneath its more sheltered neighbours.
    for j,(a,z,length,width) in enumerate(((bearing-.59,levels[1],2.91,.47),
                        (bearing+.67,levels[0],2.33,.286),
                        (bearing+1.07,levels[1],1.26,.178),
                        (bearing-.89,levels[0],1.62,.195),
                        (bearing+.22,levels[1],2.55 if i else 1.18,.28))):
        offset=.015
        for k in range(7):
            d=(rng.random()-.5)*width/1.93
            w=rng.uniform(.019,.059)*(1.6 if k==0 else 1)
            m=('hoist','oxide','rust','slag','slag','slag','cast')[k]
            height=length if k==1 else length*rng.uniform(.24,.88)
            last=None
            for r in range(9):
                t=r/8
                q=w*(1-.989*t)*rng.uniform(.78,1.47)
                mid=a+d+.004*sin(t*6+k)
                v=[column(mid+e*q,z-height*t,offset+k*.002) for e in S]
                if last:g.add(last+v,[(0,2,3,1)],m)
                last=v
        g.box(column(a,z,.033),(.128,width+.113,.227),'chock',a)
        g.rod(column(a,z,.084),column(a,z,.176),.079,'cast' if j else 'seat',6)
    # A slightly glossier band where the collar was renewed, with one side
    # polished by the bearing inspector's boot.
    g.drum(0,0,Z+1.22,Z+1.39,3.576,'graphite',48,3.562)
    a=bearing+(.87 if not i else -.45)
    u=unit(a); v=UP.cross(u)
    for j in range(3):
        b=a+(j-1)*.079
        start=column(b,Z+1.7,.181)
        end=column(b,h-2.71,.181)
        col=('rubber','chock','zinc')[j]
        tube(g,[column(b,Z+1.58,-.079),start-u*.061,start+UP*.112,end],.101 if j==0 else .072,col,8)
        for z in [Z+2.45,levels[0],levels[1]-.517,h-3.54]:
            c=column(b,z,.179)
            g.rod(c-.065*UP,c+.065*UP,.132 if j==0 else .103,'hoist',7)
            if j==1:
                g.box(column(b,z,.087),(.177,.811,.178),'graphite',b)
    # Conduit bellies below the control box and returns under the lip.
    p=column(a,h-4.16,.317)
    g.box(p,(.454,1.19,1.384),'chock',a)
    g.box(p+u*.219,(.102,1.106,1.31),'shell' if not i else 'patch',a)
    g.box(p+u*.275+UP*.143,(.021,.649,.247),'ink',a)
    g.box(p+u*.296+UP*.15,(.029,.494,.116),'zinc',a)
    for k in range(3):
        c=p+v*(.266-.19*k)
        tgt=column(a-.372-.059*k,h-2.726,.611)
        low=c-UP*(2.726-.42*k)+u*.53-v*.46
        tube(g,[c-.516*UP,c-.83*UP,c-1.41*UP+.14*u,
                low+UP*.144+v*.31,low,low-.386*v+UP*.108,
                low-.57*v+UP*.47,tgt-.38*UP,tgt+.093*UP],
                .068 if k==1 else .057,'line' if k!=2 else 'cast',7)
        g.rod(c-UP*.689,c-UP*.872,.09,'hoist',7)
    # Broad service trunk on the lee side and two battered boxes on the rim.
    angle=bearing+(.61 if i else -.93)
    c=column(angle,Z+2.69,.044)
    g.box(c,(.221,1.76,1.43),'graphite',angle)
    g.box(c+.143*unit(angle),(.103,1.591,1.249),'casing' if i else 'patch',angle)
    for k in range(4):
        g.box(c+.215*unit(angle)+UP*(.3-k*.186),(.083,1.31,.078),'line',angle)
    for k in range(2):
        a=bearing+(-1 if i else 1)*(.519+.172*k)
        p=unit(a)*4.48+UP*(h-2.34)
        g.rod(p-unit(a)*.36,p,.079,'line')
        g.box(p,(.42,.657,.479),'graphite',a)
        g.box(p+unit(a)*.201,(.072,.557,.35),'porcelain' if k==1 else 'zinc',a)
        g.box(p+unit(a)*.11+UP*.267,(.583,.752,.078),'cast',a)

def cab_glass(g,s,h,cx,cy):
    # Different rake and backing on the replacement pane. One old blind
    # stops at half height, with the other cab's blind fully rolled up.
    e=s
    xlo=[-1.528,-1.06,.02,.97,1.83]
    xhi=[-1.493,-.806,.377,1.423,2.141]
    def side(k,t):
        return V((cx+(1-t)*xlo[k]+t*xhi[k],cy+e*(1.474+.15*t),h+2.28+t*2.13))
    def pane(k,t0,t1,m,delta=0):
        v=V((0,e*delta,0))
        row=[side(j,t)+v for j,t in [(k,t0),(k+1,t0),(k+1,t1),(k,t1)]]
        g.add(row,[(0,1,2,3) if e<0 else (3,2,1,0)],m)
    for k,col in enumerate(('window','sea_glass','smoke','window') if s>0
                           else ('smoke','window','window','sea_glass')):
        pane(k,.018,.992,col)
    if s<0:
        pane(1,.528,.987,'awning',.005)
        for j in range(3):pane(1,.54+j*.135,.572+j*.135,'line',.009)
    for j in range(4):
        a=side(j,.064); b=side(j+1,.064)
        g.beam(a,b,.098,.143,'graphite')
    # Across the back screen the open edge of a small kick plate and a
    # diagonal wiper interrupt the broad stripe of dark reflected sea.
    g.rod(side(3,.077)+V((0,.083*s,0)),side(2,.681)+V((0,.083*s,0)),.047,'ink',7)
    g.rod(side(1,.983)+V((0,.173*s,0)),side(4,.983)+V((0,.173*s,0)),.093,'chock')
    for x in (cx-1,cx+.96):
        g.rod((x,cy+s*1.673,h+4.53),(x,cy+s*1.849,h+4.82),.084,'graphite')
        g.box((x,cy+s*1.826,h+4.859),(.607,.334,.416),'line')
        g.box((x,cy+s*1.982,h+4.859),(.503,.067,.314),'chalk' if s<0 else 'zinc')
    # Cab safety bar clears the hydraulic heel assembly.
    for f in (-1,1):
        g.rod((cx+f*1.633,cy+e*1.421,h+1.232),
              (cx+f*1.633,cy+e*1.671,h+1.917),.065,'cast')
    g.rod((cx-1.673,cy+e*1.671,h+1.917),(cx+1.673,cy+e*1.671,h+1.917),.062,'hoist')


def oil_feeds(g,i,h):
    # Flanges on a common supply, clipped pressure and relief lines, reducing
    # valve visible from the hall and one loose hydraulic service loop.
    for k,a in enumerate((-.32,-.238,.12)):
        u=V((cos(a),sin(a),0))
        v=UP.cross(u)
        p=u*3.79+UP*(Z+1.02); q=u*2.86+UP*(h-1.48)
        r=.076 if k!=2 else .119
        g.rod(p,q,r,'line' if k!=1 else 'zinc',10)
        g.rod(p,p-.37*u,r,'cast',10)
        g.rod(q,q-.26*u,r,'cast',10)
        for f in (.05,.31,.58,.74,.815):
            c=p.lerp(q,f)
            g.rod(c,c+UP*.128,r+.048,'hoist',10)
            g.rod(c-.387*u+UP*.064,c+UP*.064,.054,'graphite',7)
            g.box(c-.221*u+UP*.061,(.127,.294,.234),'graphite',a)
            g.rod(c+UP*.076,c+UP*.076+u*(r+.076),.042,'alloy',6)
        if k==2:
            box=p.lerp(q,.114)
            soft_box(g,box,(.48,.87,.64),.056,'chock')
            g.box(box+.24*u,(.06,.782,.563),'salt',a)
            c=p.lerp(q,.561)
            g.rod(c-.286*UP,c+.298*UP,.171,'cast',10)
            for s in S:
                b=c+UP*s*.212
                g.rod(b,b+UP*.055,.226,'zinc',12)
            g.rod(c,c+.413*u,.082,'oxide')
            c+=.413*u
            ring(g,c,UP,v,.227,.227,.026,'hoist',16,7)
            for axis in (v,UP):g.rod(c-axis*.208,c+axis*.208,.018,'cast',6)
            # Bypass hose with a short expansion loop.
            a1=p.lerp(q,.354); b1=p.lerp(q,.733)
            tube(g,[a1,a1+.193*u,a1+.263*u+.134*UP,
                    a1+.252*u+.742*UP,a1+.277*u+.796*UP,b1+.242*u-.61*UP,
                    b1+.196*u-.199*UP,b1+.125*u,b1],.034,'rubber',7)
        if k==1:
            g.rod(p.lerp(q,.428),p.lerp(q,.453),.093,'salt',10)
            g.rod(p.lerp(q,.453),p.lerp(q,.461),.094,'oxide',10)
    # Bearing inspection boxes and a clip-on kit fitted to one gallery.
    if i:
        soft_box(g,(3.41,-1.74,h-2.078),(.591,1.086,.945),.073,'chock')
        g.box((3.703,-1.732,h-2.088),(.081,.963,.728),'shell')
        g.box((3.747,-1.728,h-1.962),(.043,.679,.195),'graphite')
        for j in range(2):
            p=V((3.38,-1.64+j*.21,h-1.612))
            tube(g,[p,p+UP*.216,p+UP*.32+V((-.11,0,0)),
                    p+UP*.354+V((-.44,0,0)),p+UP*.185+V((-.583,0,0)),
                    p+V((-.64,0,-.485))],.044,'line',7)


def slew(g,i,h):
    # Welded foot, tapered column in three plate courses and the slewing bearing.
    g.drum(0,0,Z,h-.75,3.65,'shell',48,2.48)
    for a,b,r,m in [(Z,Z+.36,4.52,'graphite'),(Z+.36,Z+.58,4.28,'hoist'),
                    (Z+.58,Z+.69,4.05,'slag'),(Z+.69,Z+1.23,3.75,'ink'),
                    (h-1.64,h-1.56,2.77,'salt'),(h-1.56,h-1.12,2.79,'oxide'),
                    (h-1.12,h-.87,2.92,'slag'),(h-.87,h-.78,3.04,'alloy'),
                    (h-.78,h-.58,3.07,'ink'),(h-.58,h-.44,3.21,'hoist'),
                    (h-.44,h-.34,3.26,'ink'),(h-.34,h,3.13,'graphite')]:
        g.drum(0,0,a,b,r,m,44)
    for f in [.348,.74]:
        z=Z+f*(h-Z-.75)
        g.drum(0,0,z,z+.078,3.69-1.17*f,'patch',48)
    for j in range(24):
        a=tau*j/24
        u=V((cos(a),sin(a),0))
        p=4.13*u
        g.drum(p.x,p.y,Z+.58,Z+.695,.097,'zinc' if j%3==0 else 'line',6)
        if j%2==0:
            g.beam(p+UP*(Z+.51),u*3.49+UP*(Z+2.06),.135,.28,'chock')
        p=3.15*u
        g.drum(p.x,p.y,h-.5,h-.353,.075,'line',6)
        if j%2: g.rod(u*2.78+UP*(h-.88),u*3.08+UP*(h-.88),.084,'alloy',6)
    oil_feeds(g,i,h)
    pedestal_services(g,i,h)
    z=h-2.57
    a=.433 if i else 1.06
    ladder(g,3.93*cos(a),3.93*sin(a),Z+.56,z,a,rail='traffic' if i else 'boom',diameter=.123)
    # Annular access gallery. Leave one missing section in the floor at the ladder.
    n=24
    for j in range(n):
        t=a+tau*(j-.5)/n; u=V((cos(t),sin(t),0)); v=V((cos(t+tau/n),sin(t+tau/n),0))
        if j:
            top=[r*w+UP*z for r,w in [(2.52,u),(4.32,u),(4.32,v),(2.52,v)]]
            loft(g,[[p-UP*.19 for p in top],top],'graphite')
            g.beam(4.32*u+UP*(z+.046),4.32*v+UP*(z+.046),.094,.194,'hoist')
        if j%2==0:
            g.beam(2.66*u+UP*(z-1.46),4.26*u+UP*(z-.138),.113,.189,'shell')
        g.rod(u*4.32+UP*(z-.032),u*4.32+UP*(z+1.09),.042,'boom',6)
        for dh in (.54,1.09):
            g.rod(4.32*u+UP*(z+dh),4.32*v+UP*(z+dh),.035,'boom',6)
    # Branch boxes and bent steel rail by the foot.
    g.box((-3.47,0,Z+2.02),(.58,1.57,2.28),'ink')
    soft_box(g,(-3.74,0,Z+2.02),(.24,1.32,2.16),.073,'patch')
    g.rod((-3.97,.44,Z+1.97),(-3.97,.44,Z+2.35),.05,'yellow')
    for y in (-.459,.459):
        g.rod((-4.086,y,Z+.084),(-4.086,y,Z+.719),.067,'cast')
    g.box((-4.06,0,Z+.75),(1.18,1.83,.21),'chock')

def pilot(g,s,h):
    # The driver looks down through the lower panes. Broader top to keep rain
    # off the outward slanting glass. Three-piece windscreen with wipers.
    cy=s*4.48; cx=3.23
    soft_box(g,(cx,cy,h+1.21),(4.21,3.23,.34),.12,'graphite')
    for e in S:
        g.beam((cx+1.41*e,s*3.12,h+.02),(cx+1.41*e,cy+s*1.29,h+1.09),.19,.25,'hoist')
    loft(g,[section(cx,cy,3.68,2.86,h+1.32,.29),
            section(cx+.14,cy,4.02,2.91,h+2.28,.33)],'salt')
    bottom=section(cx+.14,cy,4.02,2.91,h+2.28,.33)
    top=section(cx+.34,cy,4.48,3.21,h+4.41,.41)
    loft(g,[bottom,top],'window')
    cab_glass(g,s,h,cx,cy)
    for a,b in zip(bottom,top):
        g.rod(a,b,.078,'salt',8)
    for side in S:
        for u in (-1.06,.02,.97):
            g.beam((cx+.12+u,cy+side*1.459,h+2.26),
                   (cx+.36+1.1*u,cy+side*1.602,h+4.41),.095,.107,'ivory')
        g.beam((cx+2.15,cy+side*.435,h+2.25),
               (cx+2.587,cy+side*.435,h+4.39),.086,.094,'salt')
        g.rod((cx+2.63,cy+side*.73,h+4.27),
              (cx+2.37,cy+side*.348,h+2.818),.027,'ink',6)
    soft_box(g,(cx+.35,cy,h+4.486),(4.79,3.45,.22),.132,'shell')
    g.box((cx+2.52,cy,h+4.569),(1.37,3.42,.154),'salt')
    g.box((cx+.06,cy,h+4.713),(1.51,1.61,.31),'chock')
    g.box((cx+.06,cy,h+4.898),(1.71,1.71,.11),'ivory')
    for i in range(5):
        g.box((cx+.41-i*.193,cy+s*.815,h+4.724),(.083,.06,.252),'graphite')
    for i in range(2):
        x=cx-1.78+i*.26
        g.drum(x,cy,h+4.52,h+4.95,.073,'ink',8)
        g.drum(x,cy,h+4.95,h+6.18+i*.7,.024,'line',6)
    # External sliding runner, inspection mirror and rain gutter.
    g.rod((cx-1.42,cy+s*1.59,h+4.29),(cx+1.67,cy+s*1.59,h+4.29),.052,'graphite')
    g.rod((cx+1.37,cy+s*1.5,h+3.82),(cx+1.37,cy+s*2.15,h+3.94),.04,'zinc')
    g.box((cx+1.37,cy+s*2.16,h+3.77),(.16,.23,.48),'ink',.32)

def house(g,i,h):
    s=-1 if i else 1
    skin='salt' if i else 'boom'
    soft_box(g,(-2,0,h+.59),(13.7,8.3,1.2),.23,'graphite')
    for e in S:
        for dz in (.14,1.05):
            g.box((-2,e*4.126,h+dz),(13.53,.16,.148),'shell')
        for j in range(9):
            g.box((-7.97+j*1.49,e*4.152,h+.594),(.122,.138,.87),'chock')
    soft_box(g,(-3.67,0,h+3.47),(7.62,6.92,4.59),.21,skin)
    soft_box(g,(-3.61,0,h+5.79),(8.1,7.29,.33),.133,'shell')
    # Front headstock flange plates supporting the pivot pins and drum.
    for e in S:
        g.box((4.797,0,h+.578+e*.415),(.199,8.061,.171),'chock')
        g.beam((4.781,e*2.968,h+1.069),(4.878,e*1.409,h+.13),.121,.151,'zinc')
        for j in range(5):
            y=e*(j*.769+.365)
            g.box((4.838,y,h+.61),(.17,.094,.825),'chock')
        for y in (2.74,3.14,3.57):
            g.rod((4.88,e*y,h+.33),(4.987,e*y,h+.33),.081,'zinc',6)
    # High-contrast crush warning at the slew edge. Later repair on the
    # northern machine has left two fasteners bright on the worn plate.
    soft_box(g,(4.947,0,h+.633),(.133,1.45,.584),.041,'graphite')
    g.box((5.021,0,h+.633),(.029,1.327,.486),'ink')
    for k in (-1,0,1):
        g.box((5.038,.329*k,h+.634),(.012,.142,.462),'boom',Matrix.Rotation(-.462,3,'X'))
    for e in S:
        for f in S:
            a=(5.017,.587*e,h+.632+f*.174)
            g.rod(a,(5.077,a[1],a[2]),.044,'alloy' if i==1 and e==1 else 'cast',6)
    g.rod((4.979,-.81,h+.346),(4.979,.802,h+.346),.043,'zinc',8)
    # Individual slabs in a carrier behind the power house.
    for j in range(5):
        w=7.58-.235*j
        soft_box(g,(-8.035,0,h+1.13+j*.816),(2.12,w,.801),.103,
                 'hoist' if j!=2 else 'slag')
    for e in S:
        g.box((-9.063,e*2.484,h+2.93),(.28,.32,4.57),'graphite')
        g.box((-9.05,e*2.484,h+5.26),(.46,.66,.32),'boom')
        g.box((-5.63,e*3.467,h+3.487),(2.38,.218,2.49),'ink')
        for j in range(10):
            g.box((-5.63,e*3.617,h+2.4+j*.241),(2.34,.313,.101),
                  'chock' if i else 'hoist',Matrix.Rotation(-e*.39,3,'X'))
        for j in range(6):
            g.box((-4.27+j*.83,e*3.469,h+3.49),(.096,.127,4.28),skin)
        soft_box(g,(-2.89,e*3.492,h+2.731),(1.47,.246,2.78),.11,'ink')
        soft_box(g,(-2.89,e*3.544,h+2.73),(1.29,.201,2.61),.08,'shell')
        g.box((-2.89,e*3.651,h+3.403),(.79,.054,.67),'window')
        g.rod((-3.39,e*3.688,h+2.58),(-3.39,e*3.688,h+2.99),.034,'alloy')
        g.box((-.882,e*3.554,h+3.86),(1.37,.157,.65),'graphite')
        g.box((-.882,e*3.661,h+3.883),(1.39,.108,.207),'salt')
        # Side walk to the cab. A shorter walk at the blind side.
        end=1.07 if e==s else 4.4
        g.box(((end-8)*.5,4.1*e,h+1.142),(end+8,1.248,.179),'chock')
        rails(g,(-7.985,e*4.709,h+1.231),(end,e*4.709,h+1.231),'boom')
        for t in (-7.4,-4.8,-2.2):
            g.beam((t,3.91*e,h+.36),(t,4.64*e,h+1.111),.112,.139,'zinc')
        # Beacons at both aft corners, trunnion inverted over the counterweight.
        g.drum(-7.46,3.183*e,h+4.433,h+6,.127,'chock',8)
        warning(g,-7.46,3.183*e,h+6)
    ladder(g,-.57,-s*3.76,h+1.25,h+5.93,-s*pi/2,False)
    # Roof break, louvred stack covers, deck cable trays and exhaust heads.
    soft_box(g,(-4.46,0,h+6.03),(3.68,4.19,.42),.193,'chock')
    for t in (1,2):
        m=(-4.38,-s*(1.13-.9*t),h+6.241)
        g.drum(m[0],m[1],m[2],m[2]+.249,.61,'graphite',18)
    for j in range(2 if not i else 1):
        x=-5.66+j*.78; y=-2.03*s
        g.drum(x,y,h+5.93,h+7.36-j*.29,.311,'line',14)
        g.drum(x,y,h+7.36-j*.29,h+7.75-j*.29,.223,'zinc',12)
        g.rod((x,y,h+7.69-j*.29),(x-.37,y,h+8.09-j*.29),.225,'line',12)
    pilot(g,s,h)

def derrick(g,i,h,d,top):
    head=h+16.7+i
    # Luffing tackle. The upper deck's caged escape route follows the aft chord.
    for s in S:
        a=V((-6.05,2.23*s,h+5.93)); b=V((-2.99,1.52*s,head-.884))
        if s==-1:
            a.y-=.36; b.y-=.36
            for e in S: g.rod(a+V((0,.345*e,0)),b+V((0,.345*e,0)),.044,'hoist',7)
            for j in range(1,32):
                r=a.lerp(b,j/32)
                g.rod(r+V((0,-.336,0)),r+V((0,.336,0)),.027,'zinc',6)
            g.rod(a+V((-.39,0,0)),b+V((-.397,0,0)),.041,'chock')
    # Return-line drums, upper crosshead, swivels and a small inspection walk.
    for s in S:
        mid=(-2.66,s*1.41,head)
        for k,fx in enumerate((-7.1,1.8)):
            bottom=V((fx,s*2.5,h+2.5))
            g.rod(bottom,mid,.285,'hoist' if k==1 else 'graphite',12)
            for w in (.246,.803):
                a=bottom.lerp(V(mid),w)
                g.rod(a,a.lerp(V(mid),.037),.385,'graphite',10)
            g.rod(bottom,bottom.lerp(V(mid),.173),.41,'oxide',10)
        g.rod((-2.66,0,head),mid,.56,'line',18)
        g.rod(mid,(-2.66,s*1.68,head),.69,'chock',20)
        g.rod((-2.66,s*1.63,head),(-2.66,s*1.76,head),.38,'salt',18)
        g.wire(mid,(d-.17,s*.53,top+.45),.27,.054)
        g.wire((-2.34,s*1.1,head-.34),(d-1.24,s*.71,top+.4),.49,.045,'zinc')
        g.rod((-2.66,s*1.21,head),(-5.62,s*1.77,h+6.91),.055,'line')
        g.rod((3,s*1.57,h+1),(3,s*1.57,h+3.37),.57,'hoist',12)
        landing=[(-2.66-4.44*t,s*(1.41+1.09*t),head-(head-h-2.5)*t) for t in (.06,.39,.66)]
        for a,b in zip(landing[:-1],landing[1:]):
            g.rod(a,(b[0],-b[1],b[2]),.102,'hoist')
        g.beam((.15,s*1.25,h+1.19),(2.77,s*1.59,h+3.49),.227,.48,'hoist')
        for j in range(6):
            y=s*(1.1+.223*j)
            g.rod((-5.62,y,h+6.668),(-5.62,y+s*.114,h+6.668),.64,'graphite',16)
    for e in S:
        for x in (-4.34,-3.19):
            g.beam((x,1.21*e,head-1.08),(-3.41,e*1.52,head-2.21),.091,.14,'graphite')
        rails(g,(-4.82,1.842*e,head-.952),(-2.65,1.842*e,head-.952),'boom',height=.96)
        g.box((-5.57,e*1.75,h+6.02),(1.26,1.69,.29),'graphite')
    g.box((-3.71,0,head-1.045),(2.39,3.79,.183),'graphite')
    rails(g,(-4.822,-1.845,head-.952),(-4.822,1.845,head-.952),'boom',height=.96)
    g.rod((-2.66,-1.7,head-1.01),(-2.66,1.7,head-1.01),.148,'hoist')
    warning(g,-2.66,0,head+.52)
    pivot=(3,0,h+3.35)
    g.rod((3,-2,h+3.35),(3,2,h+3.35),.75,'graphite',24)
    for s in S:
        a=(3,s*1.925,h+3.35)
        g.rod(a,(3,s*2.16,h+3.35),.65,'hoist',20)
        g.rod(a,(3,s*2.295,h+3.35),.42,'zinc',20)
        g.rod(a,(3,s*2.37,h+3.35),.24,'ink',6)
    jib(g,i,pivot,(d,0,top))

def crane(i):
    x,y,z=base.CRANES[i]; tip=V(base.BOOM_TIPS[i])
    dx=tip.x-x; dy=tip.y-y; angle=atan2(dy,dx)
    d=sqrt(dx*dx+dy*dy)
    h=18.3+i*3.4
    for label,builder,args in [('Slewing column',slew,()),('Power house',house,()),
                               ('Luffing gear',derrick,(d,tip.z))]:
        g=Batch(label+' %d'%(i+1),(x,y,0),angle)
        builder(g,i,h,*args)
        g.done()
    fall(i,tip,angle)

def hook(g,z,i):
    # Turned swivel and the crescent of forged steel below the cheek plates.
    for a,b,r,m in [(.66,.96,.37,'graphite'),(.951,1.03,.314,'alloy'),
                    (1.02,1.24,.278,'line'),(1.23,1.29,.326,'zinc'),
                    (1.29,1.47,.202,'graphite')]:
        g.drum(0,0,z-b,z-a,r,m,24)
    yaw=1.39 if i else -.86
    u=V((cos(yaw),sin(yaw),0)); v=UP.cross(u)
    p=V((0,0,z-1.39))
    points=[(0,.04,.18),(-.02,-.16,.205),(-.133,-.34,.21),(-.27,-.49,.205),
            (-.357,-.65,.20),(-.379,-.795,.202),(-.316,-.98,.19),
            (-.18,-1.113,.19),(0,-1.17,.192),(.181,-1.17,.184),(.35,-1.097,.171),
            (.463,-.96,.143),(.5,-.78,.13),(.51,-.653,.104),(.57,-.485,.068),
            (.622,-.424,.029)]
    # Catmull-Rom interpolation of the section centres and the changing stock.
    pp=[V(x) for x in [points[0],*points,points[-1]]]
    curved=[]
    for j in range(len(points)-1):
        a,b,c,d=pp[j:j+4]
        for t in (0,.25,.5,.75):
            curved.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t*t*t))
    curved.append(pp[-1])
    # The side faces have a shallow, forged rib, with the wear confined to
    # the inner seat. Only the stock below the thrust ring can swivel.
    centres=[p+u*x+UP*y for x,y,r in curved]
    rows=[]
    n=28
    for j,c in enumerate(centres):
        r=curved[j][2]
        t=(centres[min(j+1,len(centres)-1)]-centres[max(j-1,0)]).normalized()
        inner=t.cross(v).normalized()
        falloff=min(1.,j/10,(len(centres)-1-j)/15)
        row=[]
        for k in range(n):
            phi=tau*k/n
            p_side=cos(phi)*(1-.137*falloff)
            depth=sin(phi)*(1+.08*falloff)
            row.append(c+r*(p_side*v+depth*inner))
        rows.append(row)
    start=len(g.mi)
    loft(g,rows,'forging',True)
    for j in range(23,46):
        w=1.267-((j-34)/12)**2
        for k in range(n//2):
            d=abs(tau*(k+.5)/n-pi/2)
            if d<w+.129*sin(3*j+k):
                m='bearing' if d<w*.88 else 'seat'
                g.mi[start+j*n+k]=g.mats.setdefault(m,len(g.mats))
    for e in S:
        tube(g,[centres[j]+e*v*curved[j][2]*.818 for j in range(4,46,2)],
             [.042*min(1,(k+1)/4,(21-k)/6) for k in range(21)],'cast',7)
        a=p+u*.108-UP*.213
        g.rod(a+v*e*.088,a+v*e*.183,.104,'hoist',14)
        g.rod(a+v*e*.176,a+v*e*.211,.076,'bearing',14)
        g.rod(a+v*e*.21,a+v*e*.233,.048,'cast',6)
    # A folded snap latch lands on the inner point. The hinge boss and
    # locknut sit proud of the cheek. A polished lip runs along the nose.
    b=p+u*.514-UP*.544
    g.rod(a-v*.181,a+v*.181,.078,'alloy',12)
    g.beam(a,b,.139,.09,'dog')
    g.beam(a+UP*.041,b+UP*.051,.106,.031,'bearing')
    g.rod(b,b+u*.067+UP*.083,.064,'bearing',10,.04)
    g.rod(p+u*.148-UP*.174,p+u*.308-UP*.32,.061,'dog')
    g.drum(0,0,z-1.337,z-1.292,.301,'bearing',28)
    for j in range(8):
        w=u*cos(j*pi/4)+v*sin(j*pi/4)
        c=UP*(z-1.124)+w*.264
        g.rod(c,c+w*.043,.051,'cast',6)
    g.rod(p-v*.186-UP*.041,p-v*.275-UP*.041,.045,'seat',8)

def sheave_block(g,z,i):
    # Two grooved wheels under a shroud. Fall pairs enter on opposite tangents.
    for s in S:
        y=s*.305
        for u,r,w,m in ((0,.409,.224,'line'),(-.105,.449,.056,'zinc'),(.105,.449,.056,'zinc')):
            g.rod((0,y+u-w/2,z+.02),(0,y+u+w/2,z+.02),r,m,32)
        # Side cheeks with a folded top edge. Protect the journals.
        outline=[(-.37,.736),(.37,.736),(.624,.515),(.642,-.31),(.324,-.861),
                 (-.324,-.861),(-.642,-.31),(-.624,.515)]
        loft(g,[[(x*f,y,z+w*f) for x,w in outline] for y,f in
                sorted([(s*.458,.962),(s*.49,1.),(s*.583,1.),(s*.611,.953)])],'yellow')
        g.rod((0,s*.61,z+.018),(0,s*.66,z+.018),.275,'hoist',24)
        g.rod((0,s*.65,z+.018),(0,s*.699,z+.018),.187,'graphite',24)
        g.rod((0,s*.69,z+.018),(0,s*.761,z+.018),.126,'alloy',6)
        for e in S:
            for a in (.405,-.304):
                g.rod((e*.447,s*.59,z+a),(e*.447,s*.643,z+a),.055,'graphite',8)
        g.box((0,s*.61,z-.447),(.693,.014,.177),'ink')
        for j in range(7):
            g.box((-.261+j*.08,s*.623,z-.44),(.049,.012,.092 if j!=1 else .041),'zinc')
        # The two end shields face the camera through the open west bay.
        soft_box(g,(s*.622,0,z+.06),(.17,1.175,1.056),.056,'yellow')
        for j in (-1,0,1):
            g.box((s*.712,j*.333,z+.055),(.014,.146,.908),'ink',Matrix.Rotation(.261,3,'X'))
        for e in S:
            for w in S:
                g.rod((s*.701,e*.48,z+.06+w*.426),(s*.75,e*.48,z+.06+w*.426),.042,'zinc',6)
        g.rod((s*.621,-.52,z-.489),(s*.621,.52,z-.489),.049,'alloy')
        for e in S:
            g.box((s*.405,e*.312,z+.58),(.177,.185,.065),'graphite')
    soft_box(g,(0,0,z-.644),(.798,1.21,.313),.067,'hoist')
    g.rod((-.29,0,z+.583),(.29,0,z+.583),.114,'line',12)
    # Fixed part of the collar behind the grease seal.
    g.drum(0,0,z-.846,z-.773,.421,'cast',28)
    for k in range(8):
        a=tau*k/8
        g.drum(.345*cos(a),.345*sin(a),z-.886,z-.829,.044,'bearing',6)

def fall(i,tip,angle):
    g=Batch('Loose fall and sheaves %d'%(i+1),tip,angle)
    l=tip.z-HOIST_HEIGHTS[i]
    # The lighter north hook clears the full door height at the edge of the lane.
    f=HOOK_SCALE[i]
    for s in S:
        for x in (-.424,.424):
            g.rod((x,s*.305,0),(x*f,s*.305*f,-l),.035*f,'line',8)
    offset=len(g.v)
    sheave_block(g,-l,i)
    g.v[offset:]=[(x*f,y*f,(z+l)*f-l) for x,y,z in g.v[offset:]]
    ob=g.done()
    stock=Batch('Hook swivel %d'%(i+1),(0,0,-l))
    hook(stock,0,i)
    swivel=stock.done()
    swivel.parent=ob
    swivel.scale=(f,f,f)
    # Period set by rope length. The four falls limit axial spin. Bake past
    # both cut handles for shutter evaluation on a farm with Python disabled.
    for f in range(-4,225,4):
        t=(f/base.FPS)*sqrt(9.81/l)+(1.71 if not i else -.197)
        ob.rotation_euler.x=(.026 if i else .024)*sin(t+.43)+.0029*cos(2.2*t)
        # The north fall is being blown out from its heel. It crosses the
        # line of sight in the opposite direction to the south one.
        cross=.006+.024*cos(t+.49) if i else .029*cos(t-.7)
        ob.rotation_euler.y=cross+.0025*sin(1.7*t+.62)
        # Slow torsion on the thrust bearing, independent of the falls.
        swivel.rotation_euler.z=(.365*sin(.96*t-.41)+.042*sin(2.56*t-.91)
                                 if i else .29*sin(.78*t+2.6)+.06*cos(2.92*t))
        swivel.keyframe_insert(data_path='rotation_euler',index=2,frame=f)
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    for part in (ob,swivel):
        for fc in part.animation_data.action.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'


# ---- Launch stations

def rescue_shell(g):
    # V-bottom, waist and rounded enclosed bonnet. Cross sections share
    # vertices along the boat. Forebody is higher and sharper than aft.
    stations=[(-5.13,.12,.39),(-4.87,.746,.784),(-4.55,1.04,1.03),(-4.04,1.36,1.23),
              (-3.2,1.529,1.366),(-2.1,1.592,1.435),(-.4,1.629,1.496),
              (1.55,1.58,1.48),(2.47,1.54,1.44),(3.24,1.39,1.39),
              (4.05,1.11,1.245),(4.773,.62,.92),(5.27,.064,.45)]
    n=24
    def section_pt(i,k,dist=0.):
        x,b,h=stations[i]
        t=tau*k/n
        return V((x,(b+dist)*cos(t),2.566+(h+dist)*sin(t)+.014*x))
    for j,m in [(0,'boat'),(n//2,'oxide')]:
        pts=[section_pt(i,k) for i in range(len(stations)) for k in range(j,j+n//2+1)]
        stride=n//2+1
        faces=[]
        for i in range(len(stations)-1):
            for k in range(n//2):
                a=i*stride+k
                faces.append((a,a+1,a+1+stride,a+stride))
        g.add(pts,faces,m,True)
    for j in [0,len(stations)-1]:
        g.add([section_pt(j,k) for k in range(n)],[tuple(range(n)) if j else tuple(reversed(range(n)))],'boat')
    for e in S:
        k=0 if e>0 else 12
        tube(g,[section_pt(i,k) for i in range(len(stations))],.091,'ink',8)
        for i in range(2,10):
            a=section_pt(i,k,.09); b=section_pt(i+1,k,.09)
            g.wire(a,b,(b.x-a.x)*.19,.022,'traffic',4)
        for j in (3,6,9):
            g.rod(section_pt(j,k-1,.09),section_pt(j,k+1,.09),.056,'salt')
        # Three closed inspection lights. Small black rubber seam around each.
        for j in (4,6,8):
            def glass(t,r):
                return section_pt(j,k+e*r,.041).lerp(section_pt(j+1,k+e*r,.041),t)
            for r in (1,2):
                corners=[glass(.141,r),glass(.141,r+1),glass(.862,r+1),glass(.862,r)]
                g.add(corners,[(0,1,2,3) if e==1 else (3,2,1,0)],'window')
                for i0,i1 in ((0,1),(2,3),((0,3) if r==1 else (1,2))):
                    g.rod(corners[i0],corners[i1],.039,'rubber',6)
        tube(g,[section_pt(i,k+e*4,.044) for i in range(3,10)],.037,'hoist',7)
    soft_box(g,(-1.56,0,4.038),(1.93,2.021,.598),.171,'boat')
    soft_box(g,(-1.45,0,4.344),(1.49,1.733,.582),.197,'window')
    soft_box(g,(-1.51,0,4.68),(1.84,1.984,.172),.111,'boat')
    g.drum(-1.519,0,4.75,4.861,.513,'salt',16)
    for e in S:
        g.box((-1.43,e*.87,4.452),(.093,.072,.459),'boat')
        g.rod((-2.056,e*.683,4.724),(-2.056,e*.683,5.24),.038,'chock')
    soft_box(g,(1.32,0,4.018),(1.07,1.097,.21),.134,'oxide')
    g.drum(1.32,0,4.091,4.195,.487,'salt',18)
    g.drum(1.32,0,4.19,4.256,.356,'boat',18)
    g.rod((-4.8,0,1.9),(-5.23,0,1.368),.115,'cast',12)
    g.box((-5.15,0,1.63),(.62,.091,.787),'graphite',Matrix.Rotation(.213,3,'Y'))

def davits(g):
    for s in S:
        x=s*3.19
        g.box((x,.296,.236),(1.048,3.983,.481),'graphite')
        g.box((x,0,.72),(.568,3.421,.539),'chock')
        for e in S:
            g.beam((x,e*1.49,.78),(x,e*.648,1.364),.593,.219,'rubber')
            g.beam((x,e*1.473,.56),(x,e*1.243,1.243),.318,.292,'zinc')
            g.box((x,e*1.76,.254),(1.117,.357,.581),'hoist')
        # Pivot pins and broad offset arms. Keep a clear path over the rail.
        g.box((x,2.55,.346),(1.42,1.329,.694),'graphite')
        g.rod((x-.58,2.51,.724),(x+.58,2.51,.724),.289,'cast',16)
        g.beam((x,2.53,.692),(x,2.061,4.54),.481,.497,'salt')
        g.beam((x,2.158,4.316),(x,-.249,5.93),.428,.547,'salt')
        g.beam((x,2.29,3.09),(x,.786,5.112),.189,.228,'zinc')
        g.beam((x,.227,5.227),(x,2.373,3.785),.614,.103,'shell')
        g.rod((x-.363,0,5.693),(x+.363,0,5.693),.259,'graphite',18)
        g.rod((x-.446,0,5.693),(x+.446,0,5.693),.121,'alloy',12)
        for e in S:
            g.rod((x+.269*e,0,5.67),(x+.079*e,0,4.065),.035,'line',7)
        g.box((x,0,4.083),(.445,.32,.466),'hoist')
        # Painted hand pump, strap and oil line.
        a=V((x+.365,2.82,.52)); b=V((x+.311,2.073,3.727))
        g.rod(a,a.lerp(b,.59),.122,'hoist',10)
        g.rod(a.lerp(b,.53),b,.067,'alloy',10)
        g.wire(a,b,.73,.04,'rubber',6)
        g.rod((x,0,3.998),(x,0,3.67),.083,'cast')
    g.box((0,2.632,.57),(2.361,1.086,1.14),'chock')
    g.rod((-1.157,2.63,1.273),(1.157,2.63,1.273),.481,'graphite',16)
    for x in (-1.,-.26,.26,1.):
        g.rod((x-.063,2.63,1.273),(x+.063,2.63,1.273),.54,'hoist',16)
    for s in S: g.wire((s*.569,2.63,1.702),(s*3.19,2.21,4.445),.13,.054,'line',6)

def life_raft(g,x,y):
    # Weatherproof split canister and sacrificial retaining bands.
    g.box((x,y,.134),(1.56,2.09,.27),'graphite')
    a=V((x,y-.89,.893)); b=V((x,y+.89,.893)); w=V((0,.085,0))
    g.rod(a,b,.649,'porcelain',20)
    g.rod(a,a-w,.648,'salt',20,.583)
    g.rod(b,b+w,.648,'salt',20,.583)
    g.rod(b+w,b+1.13*w,.526,'porcelain',20)
    for s in S:
        p=a.lerp(b,.5+.318*s)
        g.rod(p-w*.62,p+w*.62,.669,'line',20)
        g.box((x+.625*s,y,.45),(.131,1.84,.485),'hoist')
    soft_box(g,(x-.61,y,.925),(.15,.804,.436),.05,'chock')

def lifeboat(i,x,y):
    g=Batch('Enclosed rescue %d'%i,(x,y,Z),pi if y>0 else 0)
    rescue_shell(g)
    davits(g)
    for t in (-6.65,-8.51): life_raft(g,t,.317)
    # Recessed cast control lever and release instructions.
    soft_box(g,(5.978,.51,.868),(1.08,1.29,1.733),.116,'oxide')
    g.box((5.978,-.151,1.29),(.76,.067,.498),'salt')
    g.box((5.978,-.186,1.288),(.683,.014,.183),'graphite')
    g.done()


# ---- Transfer equipment

def rolled_canvas(g,i,h):
    """Tension along straps, pooling on the top, loose hem between tie points."""
    rng=random.Random(SEED_TARP+i)
    c=.18
    beams=(-3.01,-1.388,1.618,3.29)
    def hem(x):
        return min(1.,min(abs(x-u) for u in beams)*2.112)
    wave=rng.uniform(.1,tau)
    def profile(x):
        loose=hem(x)
        y=1.188+.041*loose*sin(7.3*x)
        z=h+.457+.036*cos(6.119*x+wave)*loose
        v=[(-y+.073,.511),(y-.073,.511)]
        for e in (1,-1):
            folds=[]
            for j in range(10):
                t=j/10.
                deflect=loose*(1-t*.83)
                dz=.073*cos(3.17*x+e*wave)+.039*sin(e*6.54*x+t*5.17)
                dr=.074*sin(11*x+wave+2.609*t)+.077*cos(23.818*t-e*3*x)+.027*cos(t*13.18-x)
                folds.append((e*(y+.105*loose+deflect*dr),.576+t*(z-.58)+deflect*dz))
            if e==1:
                v+=folds+[(y,z-.073),(y-.086,z)]
                for q in range(-4,5):
                    v.append((-q*.241,z-.015-loose*(.048*sin(x*1.2)**2+.026*cos(q*2+x))))
                v.extend([(-y+.086,z),(-y,z-.073)])
            else:
                v+=list(reversed(folds))
        return [(x,u,vv) for u,vv in v]
    x0=-3.62; x1=3.83
    xx=sorted([x0+j*(x1-x0)/47 for j in range(48)]+list(beams))
    loft(g,[profile(x) for x in xx],'casing' if i==2 else 'palm',True)
    for t in beams:
        g.box((t,0,h*.5+.49),(.117,2.498,h+.047),'line')
        for s in S:
            soft_box(g,(t,1.243*s,.835),(.196,.119,.307),.025,'zinc')
            g.rod((t-.119,s*1.324,.786),(t+.11,s*1.324,.786),.031,'boom',7)
            g.box((t,1.254*s,.607),(.129,.046,.381),'ink')
    for e in S:
        tube(g,[(x,e*abs(profile(x)[2][1]),profile(x)[2][2]) for x in xx],.023,'chock',5)

def duct_load(g):
    # Pipe bundles for the cooling circuit. End plugs in the top three only.
    for j in range(3):
        for k in range(4-j):
            y=(k-(3-j)*.5)*.575; z=.875+.513*j
            g.rod((-4.131,y,z),(4.09,y,z),.273,'zinc' if j!=2 else 'shell',12)
            for e in S:
                g.rod((e*4.054,y,z),(e*4.182,y,z),.299,'cast',12)
                g.rod((e*4.181,y,z),(e*4.213,y,z),.217,'ink' if j<2 else 'traffic',12)
    for x in (-3.08,.14,3.083):
        g.box((x,0,.538),(.18,2.63,.168),'hoist')
        for e in S:
            g.beam((x,e*1.312,.391),(x,e*.481,2.187),.123,.065,'line')
        g.box((x,0,2.189),(.14,.983,.07),'ink')

def pump_spool(g):
    # One coil on a wooden return drum, a second core without its hose.
    for j,(x,r) in enumerate([(-2.149,1.333),(1.663,1.141)]):
        z=r+.499
        for e in S:
            g.box((x+e*r*.845,0,.582),(.323,2.54,.276),'hoist')
            y=e*.997
            g.rod((x,y,z),(x,y+e*.134,z),r,'hoist' if j==0 else 'zinc',28)
            g.rod((x,y+e*.12,z),(x,y+e*.152,z),r*.91,'shell' if j==0 else 'chock',24)
            for k in range(3):
                a=k*pi/3+.23+j
                g.beam((x-r*.882*cos(a),e*1.184,z-r*.882*sin(a)),
                       (x+r*.882*cos(a),e*1.184,z+r*.882*sin(a)),.179,.091,'graphite')
            g.rod((x,e*1.162,z),(x,e*1.218,z),.376,'cast',18)
            g.rod((x,e*1.21,z),(x,e*1.245,z),.22,'ink',18)
        g.rod((x,-1.04,z),(x,1.04,z),.52,'chock',18)
        if j==0:
            for k in range(11):
                y=-1+k*.181
                g.rod((x,y,z),(x,y+.178,z),1.03+.024*sin(k*4),'line' if k!=4 else 'ink',20)
        for e in S:
            for s in S:
                g.beam((x,e*1.27,z),(x+s*.974,e*1.27,.42),.101,.096,'boom')

def racks(g,h,col):
    # Two equipment lockers with different vent spacing.
    for j,x in enumerate((-2,1.812)):
        soft_box(g,(x,0,.449+h/2),(3.637,2.47,h),.069,col if not j else 'chock')
        soft_box(g,(x,0,h+.503),(3.69,2.552,.129),.047,'shell')
        for s in S:
            g.box((x,s*1.23,h*.5+.448),(3.45,.069,h-.253),'graphite')
            for k in range(11+j*6):
                w=3.308/(11+j*6)
                g.box((x-1.652+(k+.5)*w,s*1.283,h*.5+.448),(w*.78,.128,h-.349),col)
            for t in (-1.668,1.668):
                g.box((x+t,s*1.24,h*.5+.42),(.104,.193,h-.066),'zinc')
            g.box((x+.968,s*1.36,h-.033),(.764,.036,.367),'salt')
            g.box((x+.947,s*1.38,h-.033),(.626,.021,.109),'ink')

def freight():
    for i,(x,y,angle) in enumerate(CARGO):
        g=Batch('Cargo flat %02d'%i,(x,y,Z),angle)
        col=('graphite','oxide','patch','zinc','boom','graphite','chock')[i]
        g.box((0,0,.237),(8.92,2.76,.418),col)
        for j in range(13):
            g.box(((j-6)*.656,0,.427),(.643,2.649,.066),'hoist' if i==0 else 'zinc')
        for e in S:
            g.box((0,e*1.39,.23),(9.06,.12,.46),'ink')
            for j in range(9):
                g.box((j-4,e*1.435,.239),(.92,.063,.278),col)
            for j in (-1.09,1.09):
                g.box((j,e*1.472,.223),(.531,.017,.175),'rubber')
                g.box((j,e*1.49,.352),(.407,.03,.042),'traffic')
            h=1.148 if i not in (1,5) else .362
            g.box((e*4.48,0,h),(.21,2.86,2*h),col)
            for s in S:
                g.box((e*4.54,s*1.31,h),(.28,.21,2*h),'hoist')
                for z in (.151,2*h-.149):
                    g.box((e*4.544,s*1.344,z),(.297,.309,.297),'zinc')
                    g.box((e*4.547,s*1.503,z),(.16,.027,.119),'ink')
            for k in range(7):
                g.box((e*4.583,(k-3)*.32,h),(.084,.111,2*h-.119),'chock')
            g.box((e*4.612,0,2*h-.086),(.153,2.794,.193),'graphite')
            g.box((e*4.636,.659,.611 if h<.64 else 1.593),(.031,.565,.214),'traffic')
        if i in DRY_FLATS:
            g.box((0,0,.006),(10.12,3.25,.01),'dry')
        if i in (2,6): rolled_canvas(g,i,1.73 if i==2 else 1.156)
        if i in (3,4): racks(g,2.386 if i==3 else 1.66,'patch' if i==3 else 'oxide')
        if i==0: pump_spool(g)
        if i==5: duct_load(g)
        g.done()

def traction_head(g,i):
    # Crown and cable glands, scuffed paint on the mouth of the lifting
    # carriage. The long forks slope down to a low rolled entrance lip.
    soft_box(g,(.681,0,.568),(.135,1.148,.647),.051,'hoist')
    soft_box(g,(.754,0,.613),(.061,.479,.482),.034,'graphite')
    soft_box(g,(.789,0,.664),(.019,.371,.247),.012,'cast')
    g.box((.803,.014,.697),(.013,.238,.089),'salt')
    g.box((.812,-.049,.708),(.01,.066,.039),'ink')
    for j in range(4):
        g.box((.797,-.069+j*.047,.466),(.037,.022,.063),'ink')
    for s in S:
        y=.418*s
        soft_box(g,(.789,y,.535),(.143,.258,.672),.043,'graphite')
        g.box((.864,y,.538),(.014,.117,.513),'cast')
        g.box((.878,y,.506),(.019,.045,.372),'alloy')
        soft_box(g,(.874,y,.314),(.216,.308,.161),.032,'hoist')
        g.rod((.97,y-.177,.29),(.97,y+.177,.29),.071,'zinc',12)
        for h in (.422,.739):
            g.rod((.87,y,h),(.912,y,h),.054,'line',8)
        g.rod((.814,y,.849),(.872,y,.849),.04,'bearing',6)
        g.box((.728,y,.92),(.032,.211,.078),'traffic' if i or s==1 else 'cast')
        # Taper in plan as well as profile. Paired polyurethane load rollers
        # break the ground line, the axle heads are not the colour of rubber.
        sections=((.61,.146,.094,.265),(1.01,.142,.09,.258),(2.49,.141,.085,.256),
                  (2.656,.132,.083,.208),(2.725,.101,.112,.169))
        rows=[]
        for x,w,a,b in sections:
            rows.append([(x,y+t,h) for t,h in ((-w+.023,a),(w-.023,a),(w,a+.018),
                (w,b-.021),(w-.028,b),(-w+.028,b),(-w,b-.021),(-w,a+.018))])
        k=len(g.mi)
        loft(g,rows,'cast')
        for j in range(len(sections)-1):
            for l,m in ((3,'bearing'),(4,'zinc' if s>0 else 'alloy'),(5,'bearing')):
                g.mi[k+j*8+l]=g.mats.setdefault(m,len(g.mats))
        for x in (2.11,2.348):
            g.rod((x,y-.117,.098),(x,y+.117,.098),.101,'rubber',16)
            g.rod((x,y-.153,.129),(x,y+.153,.129),.044,'line',8)
        for j in range(3):
            g.box((1.49+j*.232,y-s*(.071-.04*j),.262),
                  (.413,.021,.009),'cast',.035*(j-1))
        g.rod((0,s*.686,.24),(0,s*.722,.24),.098,'hoist',12)
        g.rod((0,s*.721,.24),(0,s*.735,.24),.05,'ink',6)
        # Rollover guard and a battered corner protector.
        tube(g,[(.56,s*.461,1.115),(.56,s*.461,1.231),(.541,s*.461,1.287),
                (.457,s*.461,1.321),(.328,s*.461,1.321),(.254,s*.461,1.296),
                (.241,s*.461,1.115)],.026,'cast',7)
        g.box((.626,s*.556,.334),(.069,.247,.176),'ink',s*-.68)
        g.box((.066,s*.648,.898),(.876,.025,.047),'dog')
        g.rod((-.5,.131*s,1.119),(-.56,.131*s,1.264),.061,'cast',10)
    g.rod((-.556,-.198,1.217),(-.556,.198,1.217),.095,'graphite',12)
    g.rod((-.672,0,1.336),(-.794,0,1.531),.081,'cast',10)
    g.rod((-.852,-.149,1.633),(-.852,.149,1.633),.065,'graphite',8)
    g.rod((-.826,0,1.67),(-.763,0,1.67),.074,'oxide',10)
    g.rod((-.763,0,1.67),(-.757,0,1.67),.043,'slag',10)
    tube(g,[(-.786,.05,1.53),(-.693,.117,1.418),(-.632,.128,1.209),
            (-.559,.086,1.112)],.022,'rubber',6)

def skid(g,c,theta,w,d,seed,bank=0.):
    # Three runners with pockets for the pair of forks. One damaged board,
    # grey salt and a recent replacement.
    R=Matrix.Rotation(theta,3,'Z')@Matrix.Rotation(bank,3,'Y')
    rng=random.Random(SEED+seed)
    def plank(pos,dims,m):
        g.box(V(c)+R@V(pos),dims,m,R)
    for s in (-1,0,1):
        x=(w-.161)*s/2
        plank((x,0,.017),(.161,d,.034),'timber')
        for t in (-1,0,1):
            plank((x,t*(d-.12)*.5,.087),(.157,.118,.109),'dunnage')
    for j in range(7):
        a=(j-3)*(d-.141)/6
        m=rng.choice(('timber','dunnage','timber','timber','paleWood'))
        if bank and j==2:continue
        broken=j==seed%7
        plank((-.09 if broken else 0,a,.159),(w-(.18 if broken else 0),.123 if bank else .134,.039),m)
    for j in (0,1):
        plank((w*.5,j*(d-.12)-.5*(d-.12),.079),(.006,.067,.069),'patch')

def steel_drum(g,x,y,z,m,band):
    # Rolled bottom and top rims, raised hoops, pressed lid and bung.
    g.drum(x,y,z,z+.878,.291,m,20)
    for h in (.021,.284,.612,.868):
        g.drum(x,y,z+h-.016,z+h+.016,.307,'line' if h<.1 else 'cast',20)
    g.drum(x,y,z+.631,z+.75,.293,band,20)
    g.drum(x,y,z+.872,z+.881,.282,'zinc',20)
    g.drum(x+.117,y-.138,z+.876,z+.903,.057,'ink',8)

def stow_case(g,x,y,z,w,d,h,m):
    soft_box(g,(x,y,z+h/2),(w,d,h),.044,m)
    soft_box(g,(x,y,z+h-.037),(w+.031,d+.031,.1),.027,'chock')
    for j in S:
        a=x+j*(w/2-.119)
        for t in S:
            g.box((a,y+t*d*.5,z+h*.491),(.056,.034,h+.019),'line')
            g.box((a,y+t*d*.5,z+h-.135),(.094,.059,.086),'zinc')
        g.box((a,y,z+h+.021),(.053,d+.017,.019),'line')
        g.box((x+j*w/2,y,z+h*.57),(.037,.287,.081),'graphite')
    g.box((x-.043,y-d*.5,z+h*.62),(.267,.018,.127),'patch')

def staging():
    # Low dunnage and a return load of struts on the south shoulder. The
    # landing and stair route stay free. Colour on the lifted ends survives
    # in a few short runs, where the bundle hasn't rubbed against the chains.
    g=Batch('South struts in chocks',(-89.54,-51.27,Z),-.176)
    for x in (-2.23,1.98):
        g.box((x,0,.156),(.422,3.29,.312),'timber')
        for e in S:
            g.box((x,1.427*e,.59),(.339,.241,.695),'dunnage')
            g.box((x,1.461*e,.939),(.399,.281,.166),'cast')
    rng=random.Random(SEED+456)
    for j in range(3):
        for k in range(4-j):
            y=.642*(k-(3-j)*.5)
            z=.632+j*.556
            x=rng.uniform(-.177,.216)
            col=('chock','patch','shell','casing','zinc','slag','patch','casing','salt')[(0,4,7)[j]+k]
            g.rod((x-3.52,y,z),(x+3.52,y,z),.318,col,16)
            for e in S:
                g.rod((x+3.404*e,y,z),(x+3.61*e,y,z),.32,'cast' if k!=1 else 'oxide',16)
                g.rod((x+3.602*e,y,z),(x+3.623*e,y,z),.241,'ink' if j<2 else 'hoist',16)
                if j==1 or k==1:
                    g.rod((x+2.995*e,y,z),(x+3.179*e,y,z),.322,'hoist' if e<0 else 'cast',12)
    for x in (-2.23,1.98):
        for e in S:
            g.beam((x,1.417*e,.68),(x,.569*e,2.064),.126,.081,'line')
            g.box((x,1.241*e,1.026),(.271,.198,.218),'zinc')
        g.box((x,0,2.061),(.133,1.195,.051),'line')
    g.done()
    g=Batch('Spare saddles and shoes',(-91.6,-55.62,Z),.105)
    for j in range(3):
        for e in S:
            x=rng.uniform(-.549,.355)
            g.box((x,e*.346,j*.314+.156),(4.4+.267*j,.504,.315),
                  'paleWood' if j==2 and e<0 else 'dunnage',e*.023)
    for s in S:
        g.box((s*1.36,0,.48),(.141,1.412,.955),'line')
        g.box((s*1.36,-.701,.521),(.18,.066,.208),'cast')
    # Square stock blocks on the open side.
    for x,y,a in ((2.09,-1.46,.23),(1.03,-1.51,.052),(-2.42,-1.71,-.48)):
        g.box((x,y,.252),(.861,.625,.507),'timber',a)
        g.rod((x,y,.497),(x,y,.55),.183,'cast',8)
    g.done()
    g=Batch('Transport cages | outboard',(-68.15,-52.76,Z),.149)
    for j,(x,y,h) in enumerate(((-1.525,.28,1.892),(1.849,-.09,1.381))):
        g.box((x,y,.165),(3.01,2.55,.333),'graphite')
        for a in S:
            g.box((x+a*.76,y-1.258,.143),(.488,.094,.207),'ink')
            for b in S:
                p=V((x+a*1.438,y+b*1.195,.313))
                g.rod(p,p+UP*(h+.172),.081,'zinc')
                g.box(p+UP*(h+.196),(.224,.223,.174),'hoist')
                g.beam(p+UP*(h+.064),p+UP*(h+.064)+V((-a*1.45,0,0)),.099,.134,'chock')
                g.beam(p+UP*(h+.064),p+UP*(h+.064)+V((0,-b*1.207,0)),.099,.134,'chock')
                g.beam(p+UP*(h+.055),p+V((-a*.53,0,h-.42)),.088,.114,'cast')
        for a in S:
            g.rod((x+a*1.44,y-1.18,.361),(x+a*1.44,y+1.158,h+.247),.059,'cast')
            g.rod((x-1.44,y+a*1.183,.388),(x+1.44,y+a*1.183,h+.295),.062,'zinc')
        if not j:
            stow_case(g,x,y,.337,2.61,2.189,1.59,'oxide')
        else:
            for k in range(3):
                stow_case(g,x+.84*(k-1),y,.332,.777,2.147,1.17 if k else .73,'palm' if k!=1 else 'patch')
    g.done()

def wind_strip():
    # Frayed commissioning tape held by a band on the end sheave guard.
    # The free hem is cut obliquely. Two unequal travelling folds take up
    # the slack, but the tied end stays fixed. Coordinates of the shape keys
    # are independent of the camera and the render order.
    wind=V((*base.WIND_XY,0)).normalized()
    side=UP.cross(wind)
    g=Batch('West jib | chafe tape',V(base.BOOM_TIPS[0])+wind*.413+UP*.69)
    def pose(a):
        mesh=[]
        for j in range(21):
            t=j/20
            ph=a-7.2*t+.237*sin(2*a+2*t)
            lateral=t*(.239*sin(ph)+.155*cos(2*ph+.793))
            z= -.13*t-.198*sin(pi*t)+t*(.242*cos(ph)+.096*sin(2*ph))
            width=.086+.343*(1-(1-t)**8)
            for k in range(5):
                d=k/4-.5
                l=2.986*t-.126*sin(a-2*t)**2*t*t-.187*(k%2)*t**10
                mesh.append(wind*l+side*(lateral+d*t*.177*sin(ph+1))+
                            UP*(z+d*width+.056*sin(2*pi*d+t*9)*t))
        return mesh
    for j in range(20):
        for k in range(4):
            a=j*5+k
            g.f.append((a,a+1,a+6,a+5))
            col='salt' if j in (7,8,9,16,17) else 'oxide' if j>4 else 'hoist'
            g.mi.append(g.mats.setdefault(col,len(g.mats)))
            g.sm.append(True)
    g.v=pose(0.)
    ob=g.done()
    ob.shape_key_add(name='PORT_Held')
    keys=ob.data.shape_keys
    keys.name='PORT_Wind strip'
    # Relative poses, every third frame. The gust has a changing period.
    for f in range(-6,229,3):
        key=ob.shape_key_add(name='PORT_Fold %03d'%f,from_mix=False)
        vertices=pose(.213*f+.294*sin(.052*f)+.222*cos(.148*f))
        key.data.foreach_set('co',[q for p in vertices for q in p])
        for n in (-3,0,3):
            key.value=float(n==0)
            key.keyframe_insert(data_path='value',frame=f+n)
    for fc in keys.animation_data.action.fcurves:
        for pt in fc.keyframe_points:pt.interpolation='LINEAR'
    mod=ob.modifiers.new('PORT_Woven selvage','SOLIDIFY')
    mod.thickness=.004
    # Strap and tab anchored to the projecting top plate of the solid guard.
    g=Batch('West jib | safety band',base.BOOM_TIPS[0])
    g.rod(wind*.22+UP*.699,wind*.546+UP*.694,.066,'cast',8)
    g.rod(wind*.403+UP*.58,wind*.403+UP*.795,.075,'zinc',8)
    g.done()


def returns():
    # Two low clusters seen through the west doorway. Leave open space behind
    # the tiller and a path between these skids and the head of the truck.
    g=Batch('North returns | chocked oils',(-72.8,25.485,Z),.296)
    skid(g,(0,0,0),0,1.51,1.11,7)
    for s in S:
        steel_drum(g,s*.326,-.08,.179,'oxide' if s>0 else 'casing','patch' if s>0 else 'hoist')
        g.box((.66*s,-.08,.224),(.083,.81,.099),'dunnage')
    for h in (.62,.693):
        # flat belly strap around both drums
        for s in S:
            g.box((0,-.08+s*.302,h),(.667,.021,.038),'ink')
            tube(g,[(s*(.326+.302*cos(t*pi/8)),-.08+.302*sin(t*pi/8),h)
                    for t in range(-4,5)],.018,'line',5)
    g.box((-.125,-.394,.667),(.113,.037,.084),'cast')
    g.done()
    g=Batch('Stack of empties',(-71.4,28.97,Z),.15)
    for j,(x,y,theta,w) in enumerate(((0,0,0,1.39),(-.04,.06,-.12,1.36),
                                          (.013,-.03,.04,1.41),(.097,-.086,-.194,1.36))):
        skid(g,(x,y,j*.178),theta,w,1.12,14+j)
    skid(g,(.885,-.06,.554),-.111,1.18,1.076,18,1.227)
    stow_case(g,-.21,-.04,.715,.733,.886,.421,'casing')
    stow_case(g,.336,.08,.715,.313,.649,.332,'slag')
    g.done()


def pallet_trucks():
    for i,(x,y,angle) in enumerate(PALLET_TRUCKS):
        g=Batch('Electric pallet jack %d'%i,(x,y,Z),angle)
        soft_box(g,(0,0,.546),(1.43,1.28,.811),.19,'boom')
        soft_box(g,(-.2,0,1.012),(.944,1.235,.259),.081,'ink')
        g.box((.425,0,1.046),(.369,1.073,.202),'chock')
        for s in S:
            g.rod((0,s*.51,.24),(0,s*.69,.24),.24,'rubber',16)
            g.rod((0,s*.683,.24),(0,s*.701,.24),.166,'cast',16)
            g.box((-.396,s*.64,.717),(.385,.014,.137),'salt')
            for j in range(4):
                g.box((.046+j*.109,s*.649,.697),(.071,.018,.181),'ink')
        g.rod((-.5,0,1.081),(-.85,0,1.62),.063,'line')
        ring(g,(-.85,0,1.62),(0,1,0),UP,.31,.16,.04,'rubber')
        g.box((-.821,0,1.583),(.133,.239,.113),'oxide')
        traction_head(g,i)
        g.done()


# ---- Side staging and local light

def manifold(g,x,y,e):
    g.box((x,y,.156),(3.217,1.683,.318),'chock')
    # Twin pressure pots with domed heads, a small hardline and an offset rack.
    for i in range(2):
        a=x-.57+i*1.136
        b=y+e*.186
        for z,h,r,r2,m in [(.323,.544,.37,.38,'cast'),(.544,.681,.36,.468,'porcelain'),
                           (.681,2.435,.463,.463,'shell'),(2.435,2.548,.458,.413,'porcelain'),
                           (2.548,2.643,.413,.321,'porcelain'),(2.643,2.7,.321,.13,'porcelain'),
                           (2.7,2.89,.106,.11,'oxide')]:
            g.drum(a,b,z,h,r,m,16,r2)
        for z in (.89,2.07):
            g.drum(a,b,z,z+.112,.481,'graphite',18)
            g.box((a,b-.46*e,z+.083),(1.111,.149,.157),'cast')
        g.rod((a,b-.431*e,1.672),(a,b-.527*e,1.672),.167,'ink',16)
        g.rod((a,b-.524*e,1.672),(a,b-.543*e,1.672),.124,'salt',16)
        tube(g,[(a,b,2.81),(a,b,3.02),(a,b-e*.085,3.149),(a,b-e*.211,3.181),
                (a,b-e*.698,3.181),(a,b-e*.861,3.126),(a,b-e*.908,2.997),(a,b-e*.908,.282)],
                .061,'cast',7)
        g.drum(a,b-e*.908,.837,1.129,.148,'oxide',10)
        g.rod((a,b-e*1.08,1),(a,b-e*.87,1),.053,'zinc')
        ring(g,(a,b-e*1.11,1),(1,0,0),UP,.244,.244,.036,'rust',14,6)
        for t in (.37,1.94):
            w=V((cos(t),0,sin(t)))*.241
            p=V((a,b-e*1.111,1))
            g.rod(p-w,p+w,.019,'slag',5)
    g.rod((x-1.519,y-e*.647,.433),(x+2.581,y-e*.647,.433),.166,'zinc',10)
    for t in (-1.4,.13,1.307,2.011):
        g.rod((x+t-.074,y-e*.647,.433),(x+t+.074,y-e*.647,.433),.272,'graphite',12)
    g.box((x+2.19,y-.25,.988),(1.178,1.48,1.98),'casing')
    g.box((x+2.19,y-.994,1.044),(.928,.081,1.619),'shell')
    g.box((x+2.19,y-1.047,1.471),(.69,.021,.331),'ink')
    for j in range(3): g.box((x+2.19,y-1.037,.413+j*.111),(.57,.046,.042),'chock')

def service_locker(g,x,y,h,e):
    # Gasketed deck enclosure with clipped pipes and a rain break.
    soft_box(g,(x,y,.148),(5.347,2.49,.296),.124,'graphite')
    soft_box(g,(x,y,.227+h/2),(5.043,2.256,h),.184,'casing')
    soft_box(g,(x,y,h+.285),(5.277,2.454,.176),.087,'shell')
    for j in range(4):
        a=x-1.841+1.23*j; b=y-e*1.16
        g.box((a,b,.279+h*.493),(1.174,.094,h-.294),'graphite')
        if j<2:
            for k in range(9):
                g.box((a,b-e*.074,.516+k*(h-.45)/9),(1.074,.165,.081),
                      'zinc',Matrix.Rotation(e*.393,3,'X'))
        else:
            g.box((a,b-e*.055,.279+h*.493),(1.068,.05,h-.392),'shell')
            g.box((a+.356,b-e*.117,.317+h*.511),(.089,.077,.357),'chock')
            g.box((a,b-e*.094,h-.347),(.585,.032,.127),'ink')
    for j in range(2):
        a=x+2.006-j*.82
        tube(g,[(a,y+.51,h+.126),(a,y+.51,h+.844-j*.183),
                (a+.089,y+.51,h+1.041-j*.183),(a+.264,y+.51,h+1.111-j*.183),
                (a+.451,y+.51,h+1.064-j*.183),(a+.521,y+.51,h+.933-j*.183),
                (a+.521,y+.51,h+.839-j*.183)],.141,'zinc',10)
    for k in range(3):
        a=x-2.936+.197*k
        g.drum(a,y-.21,.02,h-.142*k,.093,'chock',8)
        g.rod((a,y-.21,h-.142*k),(x-2.442,y-.21,h-.142*k),.103,'oxide')

def rescue_station(g,x,y):
    soft_box(g,(x,y,1.111),(1.246,.726,2.231),.107,'oxide')
    g.box((x,y-.376,1.16),(1.113,.03,1.921),'graphite')
    g.box((x,y-.403,1.161),(1.042,.042,1.862),'oxide')
    g.box((x,y-.443,1.782),(.563,.025,.277),'salt')
    g.box((x+.34,y-.466,1.286),(.091,.081,.26),'alloy')
    g.drum(x-1.32,y,0,1.98,.084,'zinc',9)
    ring(g,(x-1.32,y-.105,1.498),(1,0,0),UP,.414,.414,.107,'boat',22,8)
    for e in S:
        for s in S:
            g.rod((x-1.32+e*.232,y-.105,1.498+s*.349),
                  (x-1.32+e*.348,y-.105,1.498+s*.232),.121,'salt',8)
    for j in range(2):
        g.wire((x-.986,y-.151,1.344),(x-.505,y-.18,1.09),.562+j*.314,.024,'traffic',10)

def services():
    # Concentrate equipment within the shoulder pockets. Leave most of the
    # south deck empty between the stairs and the boat, and a clear spur.
    g=Batch('South trim valve pocket',(-70,-60,Z))
    service_locker(g,.82,1.337,2.524,1)
    manifold(g,5.71,1.35,1)
    rescue_station(g,-3.329,-2.653)
    g.done()
    g=Batch('Fire main | shelter and branches',(76,-58,Z))
    service_locker(g,-1,.311,2.165,1)
    manifold(g,-6.65,.572,1)
    rescue_station(g,2.49,-4.11)
    g.done()
    g=Batch('Northern trim pocket',(72,55,Z),pi)
    service_locker(g,1.077,1.81,2.857,1)
    manifold(g,6.119,1.677,1)
    g.done()
    g=Batch('Line lockers',(-26,-62.57,Z))
    rescue_station(g,-.53,0)
    # Furled soft hoses leave two unequal low U's beneath the watch box.
    soft_box(g,(2.86,.053,.749),(4.126,1.516,1.494),.115,'patch')
    g.box((2.86,.053,1.56),(4.24,1.588,.153),'chock')
    for j in range(2):
        x=1.712+j*2.08
        g.box((x,-.711,.938),(1.76,.074,.85),'ink')
        for k in range(4):
            g.box((x,-.757,.625+k*.193),(1.732,.109,.078),'zinc')
        g.wire((x-.637,-.845,1.374),(x+.641,-.835,1.385),.89+.295*j,.054,'rubber',14)
    g.done()

def practicals():
    g=Batch('Quay lamps')
    for i,(x,y,h) in enumerate(LAMPS):
        z=Z+h
        s=-1 if y>0 else 1
        g.drum(x,y,Z,Z+.185,.466,'graphite',12)
        g.drum(x,y,Z+.185,Z+.428,.348,'chock',12,.283)
        g.drum(x,y,Z+.428,z,.179,'zinc',12,.091)
        g.drum(x,y,Z+.411,Z+.891,.221,'oxide',12)
        g.drum(x,y,z-.85,z-.65,.133,'ink',12)
        g.drum(x,y,z-.253,z+.093,.132,'chock',10)
        soft_box(g,(x+.174,y,Z+1.486),(.353,.51,.818),.052,'chock')
        g.box((x+.349,y,Z+1.49),(.044,.463,.691),'shell')
        g.box((x+.381,y,Z+1.683),(.035,.287,.113),'traffic')
        g.rod((x,y,z-.721),(x,y+s*1.34,z+.212),.05,'graphite',7)
        g.rod((x,y,z),(x,y+1.63*s,z+.26),.092,'zinc')
        p=V((x,y+s*1.63,z+.004))
        aim=V((-82,-7.8,Z)) if i==0 else V((x+(-1)**i*1.77,y+s*3.07,Z))
        R=(aim-p).to_track_quat('-Z','Y').to_matrix()
        def pt(a,b,c):
            return p+R@V((a,b,c))
        # Hinge, cowl, ballast box and a pair of porcelain strips set into glass.
        g.box(pt(0,0,.124),(.837,1.122,.243),'graphite',R)
        g.box(pt(0,0,.275),(.535,.719,.17),'zinc',R)
        g.box(pt(0,0,.03),(.754,1.004,.101),'alloy',R)
        g.box(pt(0,0,-.024),(.662,.921,.036),'EMIT_Lantern',R)
        g.rod((x,y+s*1.63,z+.278),pt(0,0,.213),.114,'cast',10)
        for t in S:
            g.rod(pt(.438*t,0,.128),pt(.543*t,0,.128),.088,'cast',10)
            g.rod(pt(.468*t,0,.128),pt(.403*t,0,.367),.042,'chock',7)
            g.rod(pt(.409*t,0,.358),pt(.146*t,0,.313),.041,'chock',7)
        if i==0:
            l=bpy.data.lights.new('PORT_LAMP_West transfer','AREA')
            l.shape='RECTANGLE'; l.size=.659; l.size_y=.916
            l.energy=DECK_WATTS; l.color=(1.,.493,.188)
            l.spread=math.radians(119)
            o=bpy.data.objects.new(l.name,l); COL.objects.link(o)
            o.location=pt(0,0,-.057)
            o.rotation_euler=R.to_euler()
    g.done()


# ---- Package entry point

def build():
    global COL,MAT
    COL=bpy.data.collections.new('PORT')
    bpy.context.scene.collection.children.link(COL)
    MAT=materials()
    ballast()
    deck()
    for i in range(len(base.CRANES)): crane(i)
    practicals()
    services()
    bollards()
    fenders()
    perimeter()
    stairs()
    for i,(x,y) in enumerate(RESCUE_BOATS,1): lifeboat(i,x,y)
    freight()
    pallet_trucks()
    returns()
    staging()
    wind_strip()
    shell_beds()
    tide_mark()
    south_work()
    draught()
    scuppers()
    apron()
    patchwork()
    runoff()
    tyre_scuffs()
    weldment()
    traffic()
