"""Still Open. Back kitchen.
Wall local frame: X along run, Y into wall, Z up from road. Negative y projects out.
All dimensions in metres. No handlers or external files.
"""
import math, random
from math import pi, tau, sin, cos, sqrt
from mathutils import Vector
import base as B
import shared as S
import craft

SEED = 86184
FAN_RATE = .1435
FAN_BLADES = 4
FLOOR = B.FLOOR_Z
TOP = .859
EAST = B.ROOM_X[1]
BACK = B.ROOM_Y[1]
Z = S.ZERO
FRONT = (pi/2,0,0)
P = 'KITCHEN_'
R = random.Random(SEED)
u = R.uniform
pick = R.choice

# Wall centre (x at rear or y on east), top, length, depth, bracket count, sag
RUNS = [
    (-1.042,1.473,1.334,.282,3,.009),
    (0,2.411,3.44,.322,6,.014),
    (1.223,1.434,.918,.261,3,.005),
    (1.568,1.528,2.318,.254,5,.011),
    (1.408,2.092,2.104,.283,4,.007)]
# Shelf-local positions and contents from left to right
STOCK = [
    [(-.58,'tin'),(-.454,'tin'),(-.271,'flask'),(-.191,'flask'),(.009,'jar'),(.17,'fallen'),(.307,'stack'),(.498,'open')],
    [(-1.55,'pot'),(-1.328,'pot'),(-1.061,'open'),(-.944,'tin'),(-.795,'tin'),(-.667,'tin'),(-.274,'stack'),
     (-.09,'jar'),(.062,'jar'),(.211,'jug'),(.383,'jug'),(.615,'pot'),(.812,'open'),(1.06,'flask'),(1.15,'flask'),
     (1.26,'flask'),(1.406,'tin'),(1.58,'jar')],
    [(-.373,'flask'),(-.303,'flask'),(-.209,'flask'),(.006,'stack'),(.243,'jar'),(.366,'open')],
    [(-1.054,'jar'),(-.913,'open'),(-.764,'tin'),(-.61,'jug'),(-.434,'tin'),(-.319,'flask'),(-.245,'flask'),
     (.005,'fallen'),(.19,'stack'),(.41,'stack'),(.663,'jar'),(.805,'tin'),(.959,'jug')],
    [(-.916,'jug'),(-.757,'jar'),(-.607,'tin'),(-.48,'flask'),(-.38,'flask'),(-.248,'jar'),(-.046,'pot'),
     (.175,'pot'),(.395,'jug'),(.584,'jar'),(.736,'open'),(.91,'tin')]]
SHELF_STOCK_SEED = SEED+21
BOWL_GROUPS = (5,4,7,3,6,5,4)
SINK_X = -.036
TILE_PITCH = .137
TILE_COUNT = (9,4)
RACK_SEED = SEED+137

# Wall (0 rear, 1 east), height, offset from wall, local x and hung item
RAILS = [
    (0,2.306,.353,[(-1.545,'sieve'),(-1.208,'lid'),(-.963,'ladle'),(-.744,'greens'),(-.559,'spider'),(-.19,'greens'),(-.013,'tongs')]),
    (0,2.309,.342,[(.868,'greens'),(1.149,'sieve'),(1.446,'lid'),(1.645,'wire')]),
    (0,1.391,.191,[(-1.592,'scoop'),(-1.421,'cloth'),(-1.188,'lid'),(-.835,'ladle')]),
    (1,2.008,.313,[(-2.33,'greens'),(-2.11,'wire'),(-1.92,'spatula'),(-1.63,'lid'),(-1.345,'greens'),(-1.13,'tongs'),(-.843,'sieve'),(-.54,'brush')]),
    (1,1.447,.299,[(-2.549,'cloth'),(-2.337,'scoop'),(-2.188,'tongs'),(-1.97,'spider'),(-1.753,'ladle'),(-1.568,'spatula'),(-1.323,'lid'),(-.985,'cloth'),(-.736,'ladle'),(-.54,'brush')])]
CANES = (32,14)
SIEVE_RADIUS=(.146,.129,.132)
HANGING_CLOTH = [('calico','bottle',.266),('indigo','enamel',.336),('linen','seal',.355)]
FOLDED = [('flax','cobalt'),('indigo','china'),('calico','rust')]
INSULATORS = ((-1.675,-1.118,-.396,.09,.704,1.433,1.69),(-4.52,-3.59,-2.81,-2.05,-1.14,-.427))
LOOSE_SEED = SEED+30
RIND_FLAKES = [(-1.215,-.532,20),(-.67,-.17,15),(.458,-.513,16),(.985,-.185,13)]
PEELS = [(-1.97,-.513,13),(-1.337,-.282,22),(-2.85,-.126,10)]
WEAR_SEED = SEED+87
CUPBOARD_SEED=SEED+316
RACK_ANGLE=-.28
PLATES=(('pool','treacle',.136),('china','bottle',.105),('china','seal',.091),('enamel','cobalt',.119))
BRAID_SEED=SEED+964
BULBS=11
PODS=19

# Gust frame, relative strength, duration in frames
GUSTS = ((4,.56,5.72),(25,1.,4.33),(38,-.19,5.64),(62,.64,4.9),
         (71,.55,2.93),(89,-.22,3.54),(106,.92,4.99),(123,.22,4.2))
TRIM_SEED=SEED+398
LOW_SEED=SEED+410
WARP_COUNT=40
WEFT_COUNT=26

STORAGE_SEED = SEED + 661
WATER_SEED = SEED + 824
WIRE_SEED = SEED + 900
EXTRA_SEED = SEED + 47
ODD_CAPS = {3:'reed',21:'seal',27:'wood',37:'print'}
STICKS = 17
CHILLIES = 22
SHALLOTS = 28
LEAVES = 19
HARDWARE = {}  # Per-build cache of identical turned and milled parts



# Construction helpers and shared motion
# --------------------------------------------------------------------


def group(name,pos=Z,parent=None,rot=Z):
    return S._obj(P+name,None,pos,rot,parent,C)


def mesh(name,parent,m,v,f,smooth=False):
    return S._mesh(P+name,v,f,M[m],parent=parent,col=C,smooth=smooth)


def box(name,p,m,pos,dims,b=.002,rot=Z):
    key=('box',m,dims)
    if key in HARDWARE:
        o=S._obj(P+name,HARDWARE[key],pos,rot,p,C)
        S._bevel(o,b)
    else:
        o=S._box(P+name,p,M[m],pos,dims,b,rot)
        HARDWARE[key]=o.data
    if b: o.modifiers[0].segments=2
    return o


def disc(name,p,m,pos,r,h,rot=Z,n=16):
    key=('disc',m,r,h,n)
    if key in HARDWARE:
        return S._obj(P+name,HARDWARE[key],pos,rot,p,C)
    o=S._disc(P+name,p,M[m],pos,r,h,rot,n)
    HARDWARE[key]=o.data
    return o


def spin(name,p,ms,pos,profile,n=24,rot=Z,warp=None):
    return S._turn(P+name,profile,[M[m] for m in ms.split()],pos,rot,p,N=n,warp=warp)


def wire(name,p,m,pts,r,loop=False,res=0):
    o=S._wire(P+name,p,M[m],pts,r,loop)
    o.data.bevel_resolution=res
    return o


def ring(name,p,m,pos,r,w,n=32,rot=Z):
    key=('ring',m,r,w,n)
    if key in HARDWARE:
        return S._obj(P+name,HARDWARE[key],pos,rot,p,C)
    o=wire(name,p,m,[(cos(a*tau/n)*r,sin(a*tau/n)*r,0) for a in range(n)],w,True,1)
    HARDWARE[key]=o.data
    o.location=pos
    o.rotation_euler=rot
    return o


def sheet(o,t):
    o.modifiers.new('thickness','SOLIDIFY').thickness=t
    return o


def strands(name,p,m,lines,width,res=0,loop=False):
    """A single curve object with many separate paths."""
    if not lines: return
    o=wire(name,p,m,lines[0],width,loop,res)
    for pts in lines[1:]:
        a=o.data.splines.new('POLY')
        a.points.add(len(pts)-1)
        for v,b in zip(a.points,pts):v.co=(*b,1)
        a.use_cyclic_u=loop
    return o


def pack(name,p,m,pieces,bevel=0):
    v=[]; f=[]
    for center,size in pieces:
        k=len(v)
        v+=S._cuboid(center,size)
        f.extend(tuple(k+j for j in face) for face in S._FACES)
    if not f:return
    o=mesh(name,p,m,v,f)
    if bevel:
        S._bevel(o,bevel)
        o.modifiers[0].segments=2
    return o


def slack(name,p,m,posts,diam,sag=.048):
    pts=[]
    for a,b in zip(posts,posts[1:]):
        length=(Vector(a)-Vector(b)).length
        for j in range(12):
            t=j/12
            c=Vector(a).lerp(Vector(b),t)
            c.z-=sag*length*(4*t*(1-t))
            pts.append(tuple(c))
    pts.append(posts[-1])
    return wire(name,p,m,pts,diam/2,False,1)


def curved(name,p,m,knots,radius):
    # Piecewise cubic Hermite curve for large slopes in loose wires
    pts=[]
    ids=[Vector(knots[0])]+[Vector(a) for a in knots]+[Vector(knots[-1])]
    for a,b,c,d in zip(ids,ids[1:],ids[2:],ids[3:]):
        for i in range(7):
            t=i/7
            pts.append(b.lerp(c,t*t*(3-2*t))+.5*t*(1-t)*((c-a)*(1-t)-(d-b)*t))
    pts.append(knots[-1])
    return wire(name,p,m,pts,radius,False,1)


def draft(obj,axis,arm,drive,phase,lag=0,damping=.41):
    """Bake a driven damped pendulum to sparse, absolute rotation keys.
    All gusts come from the serving hatch, lagged across the room."""
    rest=obj.rotation_euler[axis]
    speed=0
    theta=0
    omega=sqrt(9.81/arm)
    for frame in range(-72,139):
        for sub in range(3):
            t=frame+sub/3-lag
            wind=sum(amp*math.exp(-.5*((t-at)/dur)**2) for at,amp,dur in GUSTS)
            wind+=.228*sin(.3*t+phase)+.175*sin(.567*t+phase*.7)+.104*sin(.119*t+.78*phase)
            speed+=(omega*omega*(drive*wind-theta)-damping*2*omega*speed)/72
            theta+=speed/72
        if frame>=-9 and frame%3==0:
            obj.rotation_euler[axis]=rest+theta
            obj.keyframe_insert('rotation_euler',index=axis,frame=frame)


# Surface library
# --------------------------------------------------------------------


def palette():
    def mat(key,h,rough=.5,metal=0,f=18,d=.0004,wear=None,stretch=(1,1,1),coat=0,var=.43):
        M[key]=S._mat(P+key,h,rough,metal,f,d,stretch,wear,coat,var)
    mat('iron','423D39',.52,.66,28,.00065,'985429')
    mat('nickel','BCB9A6',.315,.79,39,.00014,'675041')
    mat('zinc','888E8D',.43,.65,26,.00055,'67402A')
    mat('brass','BC914F',.38,.68,36,.00024,'41675E')
    mat('enamel','EAE2CC',.29,.12,21,.00022,'8C6951',coat=.26,var=.21)
    mat('sage','708977',.37,.37,22,.00042,'744735')
    mat('bottle',S.BOTTLE,.35,.33,29,.00024,'7E4A2B',coat=.2)
    mat('rubber','272226',.62,0,24)
    mat('pitch','19191A',.78,0,10)
    mat('oak','72452C',.49,0,13,.00084,'B6895E',(.29,3.6,4))
    mat('wood','543728',.62,0,12,.00075,'896347',(3.3,2,.3))
    mat('elm','A9784B',.54,0,15,.00052,'5D4033',(.28,2,4))
    for key in ['wood','zinc','iron']: craft.grime(M[key],amount=.68,height=.46)


def provisions():
    for key,h,r,coat,w in [('china','D7DEC9',.28,.46,'A98A66'),('pool','819F9B',.26,.28,'645036'),
                ('clay','9E6540',.5,.08,'543222'),('treacle','583225',.24,.48,'A9754C'),
                ('olive','353A1B',.19,.64,'786434'),('umber','613116',.21,.55,'3C2016'),('cobalt',S.INK,.26,.4,None),
                ('pitcher','A69B6F',.37,.32,'553D31'),('soy','38231A',.225,.55,None),
                ('ochre','C2893D',.48,.08,'744B2E'),('seal','A73924',.44,.1,'653219'),('print','D0B78C',.65,0,'85512C')]:
        M[key]=S._mat(P+key,h,r,0,34,.00024,wear=w,coat=coat,var=.28)
    for k in ('print','china','pool','clay','treacle','pitcher','zinc','brass','enamel','seal'):
        craft.vary(M[k],.015,.2,.13,11,SEED%50+len(k))


def cane_materials():
    for k,h in [('honey','B18850'),('reed','D2B176'),('rind','8D613A'),('hemp','AF9670'),
                ('oliveLeaf','6D722F'),('chive','59622D'),('dry','AC863D'),('celery','8A963C'),('rust','A14A21'),
                ('calico','D4C8AB'),('indigo','58697A'),('flax','9D8B62'),('linen','B39572')]:
        M[k]=S._mat(P+k,h,.61 if k not in ['indigo','flax','linen','calico'] else .83,0,
                    39 if k in ['oliveLeaf','chive','dry','celery','rust'] else 21,.00046,
                    stretch=(1.5,1.5,.6),var=.51)
        if k in ['flax','linen','indigo','calico']:craft.grime(M[k],color=(.087,.035,.01),amount=.9,height=1.52,seed=3.78)


def deposits():
    """Soft dirt patches. Vertex weights feather the edges of streaks and spots."""
    for key,h,rough,stretch in [('grease','3C2114',.46,(1.5,1.5,.33)),('scald','695640',.8,(2,2,.31)),
                           ('splash','7A581F',.3,(1,1,1)),('scuffed','CAA67C',.66,(2,2,.21)),
                           ('burn','2C221F',.81,(1,1,1))]:
        m=M[key]=S._mat(P+key,h,rough,0,35,.00017,stretch,var=.66)
        n=m.node_tree.nodes
        link=m.node_tree.links.new
        attr=n.new('ShaderNodeAttribute')
        attr.attribute_name='deposit'
        attr.location=(-800,-600)
        noise=next(t for t in n if t.type=='TEX_NOISE')
        p=craft.principled(m)
        a=n.new('ShaderNodeMapRange')
        a.location=(-565,-590)
        for socket,val in [('From Min',.27),('From Max',.64),('To Min',0),('To Max',1)]:a.inputs[socket].default_value=val
        link(noise.outputs['Fac'],a.inputs[0])
        b=n.new('ShaderNodeMath')
        b.operation='MULTIPLY'
        b.location=(-275,-500)
        link(a.outputs[0],b.inputs[0]);link(attr.outputs['Fac'],b.inputs[1])
        if key in ('burn','grease'):
            # Attenuation alone on these very thin dark films. Avoid the
            # variance from a second diffuse lobe over already textured lime.
            mix=n.new('ShaderNodeMixRGB')
            mix.inputs[1].default_value=(1,1,1,1)
            mix.inputs[2].default_value=(.27,.155,.077,1) if key=='grease' else (.159,.14,.129,1)
            link(b.outputs[0],mix.inputs[0])
            film=n.new('ShaderNodeBsdfTransparent')
            link(mix.outputs[0],film.inputs['Color'])
            link(film.outputs[0],next(o for o in n if o.type=='OUTPUT_MATERIAL').inputs['Surface'])
        else:
            link(b.outputs[0],p.inputs['Alpha'])


def bloom(p,m,x,y,z,rx,rz,strength=.83,angle=0,n=21):
    # elliptic stain projected onto local vertical XZ plane
    v=[(x,y,z)]; w=[strength]; f=[]
    phase=u(-pi,pi)
    for i in range(n):
        t=tau*i/n
        radius=u(.87,1.085)+.078*sin(phase+4*t)
        for j in range(2):
            factor=radius*(.57 if not j else 1.)
            a=rx*cos(t)*factor
            b=rz*sin(t)*factor
            v.append((x+a*cos(angle)-b*sin(angle),y,z+a*sin(angle)+b*cos(angle)))
            w.append(strength*u(.63,1) if not j else 0.)
        a=1+i*2
        b=1+(i+1)%n*2
        f.extend([(0,a,b),(a,a+1,b+1,b)])
    o=mesh('residue',p,m,v,f)
    attr=o.data.attributes.new('deposit','FLOAT','POINT')
    attr.data.foreach_set('value',w)
    o.visible_shadow=False
    return o


def trails(parent,m,sources):
    # from several individual contact points. Local y is the wall normal.
    v=[];f=[];w=[]
    for x,y,z,length,rad,number in sources:
        for j in range(number):
            xc=x+u(-rad,rad)
            width=rad*u(.032,.337)
            h=u(.27,1.01)*length
            value=u(.29,.719)
            for k in range(9):
                t=k/8
                xc+=u(-.006,.005)*rad*5
                size=width*(1.07-.76*t)*u(.82,1.17)
                for i in [-1,0,1]:
                    a=len(v)
                    v.append((xc+i*size,y-.000045*j,z-h*t))
                    w.append((1-t**4)*value if not i else 0.)
                    if k and i!=-1:f.append((a-4,a-1,a,a-3))
    if len(v):
        ob=mesh('runoff',parent,m,v,f)
        attr=ob.data.attributes.new('deposit','FLOAT','POINT')
        attr.data.foreach_set('value',w)
        ob.visible_shadow=False


def dabs(parent,m,spots,hor=False):
    # batch chips, flattened nailheads and drops
    v=[];f=[]
    for x,y,z,rx,rz in spots:
        a=len(v)
        for i in range(8):
            t=tau*i/8
            d=u(.66,1.28)
            v.append((x+d*rx*cos(t),y+d*rz*sin(t) if hor else y,z if hor else z+d*rz*sin(t)))
        f.append(tuple(range(a,a+8)))
    if v:return mesh('chips',parent,m,v,f)


# Continuity pieces and the cupboard
# --------------------------------------------------------------------


def fixed():
    for f,pos,prefix in [(S.bench,B.BENCH_POS,'prep'),(S.cupboard,B.CUPBOARD_POS,'cabinet'),
                         (S.radio,B.RADIO_POS,'radio'),(S.task_light,B.TUBE_POS,'tube')]:
        f(position=pos,prefix=P+prefix+'_',collection=C)
    cal=S.calendar(position=B.CALENDAR_POS,prefix=P+'almanac_',collection=C)
    flap=next(o for o in cal.children if o.name.endswith('flap'))
    for f,a in [(-9,0),(6,6),(15,1),(28,18),(33,15),(39,2),(44,5),(51,0),
                (64,12),(67,8),(72,15),(81,0),(98,2),(109,17),(117,0),(128,5)]:
        flap.rotation_euler.x=-math.radians(a)
        flap.keyframe_insert('rotation_euler',index=0,frame=f)
    # The ten shared bowls use linked copies of the profile and painted sprays.
    master=None
    for k,(x,y,count) in enumerate(B.STACKS):
        for i in range(count):
            if master is None:
                ob=master=S.bowl(prefix=P+'stack_',collection=C)
                leaves=tuple(master.children)
            else:
                ob=master.copy()
                C.objects.link(ob)
                for a in leaves:
                    child=a.copy()
                    C.objects.link(child)
                    child.parent=ob
            # Slight yaw and offset between nested foot rings. Preserve the two
            # stack anchors, shared spacing and number of bowls.
            ob.location=(x+(-1)**k*(.0023*i+.00145*sin(i*2.3)),y+.0017*i+.0018*sin(i*1.2),B.BENCH_Z+i*S.STACK_RISE)
            ob.rotation_euler=(.021*sin(1.28*i),(-1)**k*.0108*i,1.3*k+.47*i+.15*sin(i*3.5))
            if i in (2,count-1):
                ob.data=ob.data.copy()
                phase=ob.rotation_euler.z+1.91+.45*sin(2*i+k)
                for v in ob.data.vertices:
                    if v.co.z<.057:continue
                    a=math.atan2(v.co.y,v.co.x)+phase
                    v.co.z-=.0038*max(0,1-(1-cos(a))*123)*min(1,(v.co.z-.057)*310)


def ballast_details():
    p=group('fitting screws',B.TUBE_POS)
    # gasket seam and nuts stand slightly proud of the factory end plate.
    for side in [-1,1]:
        box('socket cover',p,'enamel',(0,side*.624,.056),(.089,.003,.049),.0015)
        for x in [-.032,.032]:
            disc('nut',p,'iron',(x,side*.627,.059),.0056,.004,FRONT,8)
            box('slot',p,'brass',(x,side*.629,.059),(.006,.001,.0019),.00038,(0,.47,0))
        disc('socket gasket',p,'zinc',(0,side*.592,.0),.021,.008,FRONT,24)
        disc('washer',p,'iron',(0,side*.49,.09),.017,.006,n=16)
        disc('tensioner',p,'brass',(0,side*.49,.108),.008,.031,n=8)
    for x in [-.098,.098]:
        wire('rolled return',p,'zinc',[(x,-.604,.014),(x,.604,.014)],.0019)
    for d in [-.427,.061,.469]:
        box('side tab',p,'iron',(-.052,d,.06),(.004,.049,.022),.001)
        box('edge',p,'enamel',(-.055,d,.065),(.006,.043,.013),.001)
    disc('starter',p,'enamel',(-.062,-.51,.061),.015,.026,(0,-pi/2,0),16)
    disc('starter button',p,'rubber',(-.076,-.51,.061),.006,.004,(0,-pi/2,0),12)


def thermos(parent,pos):
    # Pressed steel vacuum flask, folded bail, striped stopper cup.
    a=group('hot water flask',pos,parent,(0,0,-.29))
    spin('flask shell',a,'bottle iron brass nickel',Z,[(0,.006,1),(.072,.001,1),(.079,.003,1),(.081,.012,3),(.08,.019),
         (.078,.022),(.077,.231,2),(.079,.233,2),(.079,.24),(.077,.243),(.076,.258),(.069,.271),(.038,.293,1),
         (.031,.297,1),(.033,.304,3),(.04,.305,3),(.04,.352,3),(.036,.358,3),(0,.358)],38)
    for z in [.037,.048,.218]:
        ring('pinstripe',a,'brass',(0,0,z),.0785,.0018)
    for i in [-1,1]:
        disc('hinge',a,'brass',(.078*i,0,.214),.016,.018,(0,pi/2,0))
        disc('stud',a,'iron',(.09*i,0,.214),.008,.009,(0,pi/2,0),8)
    pts=[(.087*cos(t*pi/24),-.031*sin(t*pi/24),.214+.216*sin(t*pi/24)) for t in range(25)]
    wire('bail',a,'nickel',pts,.004,False,1)
    wire('bail grip',a,'wood',pts[9:16],.01,False,1)
    # painted bamboo leaves on one patch of the shell
    v=[];f=[]
    for j in range(13):
        t=j/12
        z=.068+.126*t
        x=-.029+.047*t+.005*sin(t*4)
        d=.006+.027*sin(pi*t)**.77
        s=(-1)**j
        for k in range(8):
            t=k/7
            for side in [-1,1]:
                xx=x+s*t*d
                zz=z+.023*t+.003*sin(pi*t)*side+.006*sin(pi*t)
                v.append((.0786*sin(xx/.078),-.0786*cos(xx/.078),zz))
            b=len(v)-2
            if k:f.append((b-2,b,b+1,b-1))
    mesh('leaf pattern',a,'pitcher',v,f)
    wire('twig',a,'pitcher',[(.0786*sin(x/.078),-.0786*cos(x/.078),.068+.126*t)
        for t in [j/17 for j in range(18)] for x in [-.029+.047*t+.005*sin(t*4)]],.0012)


def parcel(parent,pos,dims,angle,material='print'):
    # Soft bundles of rice paper or wrapping with folded ends and hemp twine.
    p=group('parcel',pos,parent,(0,0,angle))
    x,y,z=[d/2 for d in dims]
    box('bundle',p,material,(0,0,z),(2*x,2*y,2*z),.009)
    for s in [-1,1]:
        v=[(s*x,0,z),(s*(x+.001),-y+.007,.007),(s*(x+.001),y-.007,.007),
            (s*(x+.001),y-.007,2*z-.007),(s*(x+.001),-y+.007,2*z-.007)]
        sheet(mesh('tuck',p,'flax',v,[(0,1,2),(0,3,4)]),.001)
        wire('paper seam',p,'rind',[(s*(x+.001),d,h) for d,h in [(-y+.006,.009),(0,z),(y-.006,.009)]],.001)
        wire('twine',p,'rind',[(s*x*.52+j,d,h) for j,d,h in [(0,-y+.004,.002),(.002,-y-.001,.009),(.003,-y,2*z-.006),
            (0,-y+.005,2*z+.002),(-.003,y-.005,2*z+.002),(-.004,y,2*z-.006),(0,y,.004)]],.0021,True,1)
    wire('crossing',p,'hemp',[(d,0,h) for d,h in [(-x,.009),(-x,2*z-.006),(-x+.007,2*z+.002),
         (x-.007,2*z+.002),(x,2*z-.006),(x,.009)]],.0024,True,1)
    curved('knot',p,'hemp',[(x*.54,0,2*z+.003),(.031,.031,2*z+.012),(.051,.04,2*z+.017),
            (x*.53,.005,2*z+.005),(x*.72,-.024,2*z+.012),(.05,-.035,2*z+.006),(x*.53,0,2*z+.004)],.002)


def paper_stub(p,x,z,w,h,ang,m):
    a=group('torn note',(x,-.0013,z),p,(0,ang,0))
    v=[];f=[]
    for i in range(13):
        t=i/12
        k=len(v)
        dx=(t-.5)*w
        v.extend([(dx,-.0003*t,0),(dx,-.0021-.003*t**3,-.011),
                  (dx,-.004-.003*sin(8*t)-.01*t**6,-h*u(.67,1.18))])
        if i:f.extend([(k-3,k,k+1,k-2),(k-2,k+1,k+2,k-1)])
    sheet(mesh('paper fragment',a,m,v,f,True),.00051)
    disc('pin',a,'brass',(0,-.004,-.008),.0046,.009,FRONT,10)


def cupboard_age():
    R.seed(CUPBOARD_SEED)
    x,y,z=B.CUPBOARD_POS
    p=group('press wear',(x,y-S.CUPBOARD_SIZE[1]*.5,z))
    # repairs confined to the face of the cupboard, proud of the elm
    for dx in [-.303,.305]:
        for dz in [-.48,.476]:
            disc('sunk screw',p,'iron',(dx,-.001,dz),.007,.004,FRONT,12)
            box('slot',p,'pitch',(dx,-.0035,dz),(.01,.002,.0024),.00045,(0,u(-.7,.6),0))
    for dx,w,h in [(-.18,.012,.153),(.173,.017,.105),(.066,.014,.056),(.24,.023,.14)]:
        bloom(p,'scuffed',dx,-.0008,.412,w*.71,h*.78,.37)
    for dx,dz,w,h in [(-.211,.329,.063,.097),(.15,-.182,.061,.111),(-.265,-.059,.078,.11),(.239,.008,.08,.125),(.047,-.378,.222,.15)]:
        bloom(p,'grease',dx,-.0012,dz,w,h,.83)
    for dx in [-.20,.181]:
        wire('open joint',p,'wood',[(dx+u(-.001,.001),-.0001,-.539+j*.0543) for j in range(21)],.00084)
    trails(p,'burn',[(-.294,-.002,.531,.418,.026,9),(.249,-.0018,.521,.277,.047,11),
                     (.221,-.0016,-.318,.239,.033,9),(-.254,-.0018,-.313,.27,.021,12)])
    dabs(p,'wood',[(u(-.246,.24),-.0015,u(.363,.425),u(.001,.0035),u(.0015,.006)) for i in range(17)])
    dabs(p,'rind',[(u(-.278,.278),-.1688,u(-.348,-.33),u(.002,.01),u(.0005,.0033)) for i in range(21)])
    # brass corner shoes held on with round headed pins
    for dx,dz in [(-.301,.558),(.301,-.555)]:
        box('repair strap',p,'iron',(dx,-.0109,dz),(.086,.007,.034))
        for j in [-1,1]:
            disc('nail',p,'brass',(dx+.029*j,-.015,dz),.0045,.004,FRONT,8)
    # Last staples from a longer sheet are still stuck to the cabinet.
    paper_stub(p,-.108,.371,.094,.039,.103,'flax')
    paper_stub(p,-.095,.366,.071,.029,-.087,'print')
    paper_stub(p,.171,.344,.058,.042,-.048,'calico')
    paper_stub(p,.201,-.091,.075,.093,-.136,'print')
    # spare string and thin key ring
    hook=group('key peg',(-.211,-.022,.287),p,(0,0,-.46))
    disc('cup hook',hook,'iron',(0,.011,0),.0045,.034,FRONT,8)
    ring('ring',hook,'brass',(0,0,-.019),.023,.0028,22,FRONT)
    for j in range(2):
        a=group('cabinet key',(0,-.005*j,-.05),hook,(0,-.16+j*.48,u(-.52,.34)))
        ring('bit',a,'nickel',(0,0,0),.011,.003,14,FRONT)
        disc('shank',a,'brass',(0,0,-.035),.0038,.052,n=10)
        box('tooth',a,'nickel',(.006,0,-.054),(.012,.005,.012),.001)
        box('tooth',a,'brass',(.007,0,-.043),(.014,.005,.005),.001)
    # Detail on shelf below radio, old enamel spare fuse tin, worn corners
    box('spare fuse tin',p,'bottle',(.216,-.101,-.305),(.081,.09,.039),.006,(0,0,-.09))
    box('tin cap',p,'zinc',(.216,-.101,-.284),(.084,.093,.009),.003,(0,0,-.09))
    # At the very top, a vacuum flask and the remaining wrapped bundles.
    thermos(p,(.199,.16,S.CUPBOARD_SIZE[2]/2-.0009))
    parcel(p,(-.082,.147,.585),(.266,.186,.117),-.136,'flax')
    parcel(p,(-.127,.158,.704),(.283,.177,.073),.174,'print')


# Ventilation, insulators and wall wiring
# --------------------------------------------------------------------


def fan():
    p=group('extract',B.FAN_POS)
    r=B.FAN_D/2
    box('wall plate',p,'bottle',(0,.055,0),(.649,.09,.65),.018)
    disc('black throat',p,'pitch',(0,0,0),r,.027,FRONT,64)
    spin('pressed flange',p,'bottle iron zinc',Z,
         [(r+.019,-.014),(r+.019,.063),(r+.017,.071,2),(r+.01,.074),(r+.002,.069,1),(r,.061),(r,-.012)],64,FRONT)
    for a in [-1,1]:
        for b in [-1,1]:
            disc('coach bolt',p,'brass',(.29*a,.006,.29*b),.012,.014,FRONT,6)
            ring('washer',p,'iron',(.29*a,.004,.29*b),.015,.003,16,FRONT)
    rotor=group('four vane rotor',(0,-.043,0),p)
    craft.drift(rotor,'rotation_euler',1,FAN_RATE)
    flutter=rotor.animation_data.action.fcurves[0].modifiers.new('NOISE')
    flutter.scale=11.5
    flutter.strength=.079
    flutter.depth=1
    # Twisted paddles rolled over at their outside corners.
    for i in range(FAN_BLADES):
        v=[]; faces=[]
        for j in range(15):
            t=j/14
            for k in range(9):
                b=k/4-1
                a=tau*i/FAN_BLADES+.57*t+b*(.34+.151*sin(t*pi)-.21*t**8)
                rad=.033+(r-.042)*t-.018*t**4*b*b
                v.append((rad*cos(a),b*(.019-.006*t)+.006*b*b,rad*sin(a)))
                h=len(v)-1
                if j and k: faces.append((h-10,h-1,h,h-9))
        sheet(mesh('twisted paddle',rotor,'sage' if i==3 else 'zinc',v,faces,True),.002)
    spin('oil cup',rotor,'iron sage brass',Z,[(0,-.026),(.056,-.026,1),(.058,.014),(.046,.036),(.023,.046,2),(.012,.047),(0,.047)],36,FRONT)
    for i in range(1,10):
        ring('guard',p,'iron' if i<9 else 'zinc',(0,-.105+.03*(i/9)**2,0),.031*i,.00165 if i<9 else .0045,52,FRONT)
    for i in range(12):
        a=tau*i/12+.2
        wire('guard radial',p,'zinc',[(d*cos(a),-.109+.03*(d/r)**2,d*sin(a)) for d in (.028,.13,.22,r)],.002)
    disc('cap',p,'brass',(0,-.108,0),.034,.012,FRONT,32)
    age_fan(p,rotor)


def age_fan(p,rotor):
    R.seed(WEAR_SEED)
    # worn lower-right guard. compressed threaded steel clips.
    for i in range(8):
        t=i*pi/4+.07
        x=.287*cos(t); z=.287*sin(t)
        box('guard strap',p,'iron',(x,-.075,z),(.042,.008,.016),.002,(0,-t,0))
        disc('pan screw',p,'nickel',(x,-.081,z),.005,.005,FRONT,8)
    for i in range(4):
        t=tau*i/4+.31
        disc('hub screw',rotor,'nickel',(.044*cos(t),-.029,.044*sin(t)),.0056,.013,FRONT,8)
    ring('badge',p,'brass',(0,-.116,0),.032,.0028,28,FRONT)
    disc('badge',p,'bottle',(0,-.117,0),.028,.006,FRONT,28)
    # manufacture plate, no marks
    box('riveted plate',p,'brass',(-.233,.008,-.263),(.098,.008,.041),.004,(0,-.045,0))
    box('paint',p,'iron',(-.233,.003,-.263),(.061,.003,.022),.001,(0,-.045,0))
    for x in [-.273,-.193]:disc('rivet',p,'nickel',(x,.001,-.263),.004,.004,FRONT,8)
    d=[]
    for sx,sz in [(-1,1),(1,1),(-1,-1),(1,-1)]:
        for j in range(22):
            d.append((sx*.29+u(-.027,.02),.0092,sz*.288+u(-.027,.023),u(.001,.005),u(.001,.009)))
        bloom(p,'grease',sx*.268,.009,sz*.27,.074,.063,.89)
    dabs(p,'rust',d)
    trails(p,'grease',[(x,.0089,.302,.159,.021,8) for x in [-.285,.29]])
    # pull cord terminal
    disc('ferrule',p,'zinc',(.27,-.009,-.31),.014,.034)
    pull=group('fan pull',(.27,-.009,-.321),p)
    wire('line',pull,'flax',[(0,0,0),(.001,0,-.18),(0,0,-.332)],.0022,False,1)
    spin('tassel',pull,'wood brass',(0,0,-.35),[(0,0),(.014,0),(.015,.006),
        (.012,.021),(.007,.034,1),(.007,.043,1),(0,.043)],14)
    draft(pull,1,.335,-.123,3.47,lag=8,damping=.27)


def toggles(p,x,z,n):
    a=group('porcelain switch strip',(x,0,z),p,(0,.034,0))
    box('backplate',a,'wood',(0,-.015,0),(.099,.03,.107*n),.006)
    for j in range(n):
        z1=.096*(j-(n-1)/2)
        spin('rotary cutout',a,'china rubber', (0,-.026,z1),[(0,0),(.039,0),(.041,.011),
            (.034,.023,1),(.03,.028,1),(.026,.041,1),(.017,.044,1),(0,.044)],24,FRONT)
        box('toggle',a,'iron',(0,-.076,z1),(.016,.016,.056),.006,(0,.47+j*1.67,0))
        disc('switch post',a,'brass',(0,-.086,z1),.005,.008,FRONT,8)
    for s in [-1,1]:
        disc('screw',a,'zinc',(.036*s,-.03,s*(.0535*n-.017)),.004,.006,FRONT,8)


def electrics(back,east):
    # surface twin supply on porcelain spools, knot and repair in one run
    R.seed(WIRE_SEED)
    for i,posts in enumerate(INSULATORS):
        parent=(back,east)[i]
        for j in range(2):
            pts=[]
            for x in posts:
                z=2.955-.063*j+.014*cos(x*5+i)
                pts.append((x,-.033,z))
                spin('spool insulator',parent,'china brass',(x,0,z),[(0,0),(.019,0),(.02,.012),
                     (.014,.017),(.014,.032),(.02,.035),(.02,.042),(.013,.044,1),(0,.047)],12,FRONT)
            if i:pts.insert(0,(-BACK+.033,-.033,2.955-.063*j))
            else:pts.append((EAST-.033,-.033,2.955-.063*j))
            slack('braided supply',parent,['rubber','wood'][j],pts,.008,.025+.027*j)
    # Bakelite block on the wall right of the fan. Surface route, avoiding shelf spans.
    box('switch cleat',back,'oak',(.738,-.012,1.77),(.105,.024,.314))
    toggles(back,.741,1.782,1)
    curved('motor cable',back,'rubber',[(.643,-.08,1.944),(.721,-.08,1.932),(.762,-.05,1.867),(.751,-.034,1.793)],.006)
    curved('drop splice',back,'rubber',[(.702,-.035,2.947),(.747,-.043,2.781),(.752,-.046,2.469),(.746,-.04,2.274),(.696,-.05,2.037),(.705,-.028,1.802)],.0055)
    toggles(east,-2.992,1.551,2)
    curved('wall drop',east,'rubber',[(-2.81,-.032,2.942),(-2.837,-.043,2.665),
        (-2.91,-.018,2.471),(-2.969,-.028,2.157),(-2.97,-.028,1.65)],.0057)
    for z in (2.416,2.11,1.916):
        box('cable clip',east,'sage',(-2.976 if z<2.4 else -2.929,-.021,z),(.046,.043,.014))
    # Lighting flex doubles back to a ceiling terminal
    x,y,z=B.TUBE_POS
    curved('fixture flex',east,'rubber',[(-2.992,-.021,1.62),(-2.992,-.088,2.268),(-2.91,-.234,2.417),
         (-2.795,-.443,2.471),(-2.73,x-EAST,z+.078)],.0058)
    for d in (-.49,.49):
        spin('ceiling rose',east,'enamel brass',(-y-d,x-EAST,B.CEILING_Z),[(0,0),(.05,0),(.05,.015),(.028,.03,1),(.016,.047,1),(0,.047)],18,(pi,0,0))
    # radio shelf return
    xp,yp,zp=B.CUPBOARD_POS
    p=group('cabinet end',(xp,yp-S.CUPBOARD_SIZE[1]*.5,zp))
    box('socket',p,'wood',(-.25,-.014,-.052),(.104,.029,.14),.004,(0,-.041,0))
    disc('ceramic outlet',p,'china',(-.25,-.036,-.05),.04,.019,FRONT)
    disc('plug',p,'rubber',(-.25,-.052,-.05),.024,.032,FRONT)
    box('cord clamp',p,'iron',(-.25,-.069,-.06),(.023,.011,.017))
    curved('wireless cord',p,'rubber',[(-.25,-.075,-.06),(-.258,-.089,-.144),(-.281,-.134,-.246),
        (-.267,-.153,-.301),(-.21,-.146,-.314),(-.209,-.073,-.286),(-.19,-.044,-.241)],.0037)
    curved('aerial',p,'iron',[(.126,-.082,-.199),(.237,-.047,-.112),(.27,-.028,.065),
                (.263,-.012,.22),(.219,-.014,.338),(.234,-.009,.531),(.215,-.012,.575)],.0024)
    for a,b in [(.234,.526),(.264,.164),(.264,-.005)]:
        box('aerial tack',p,'zinc',(a,-.011,b),(.02,.018,.007),.001)
    # Supply from top of cupboard, pinned along end grain
    wire('lamp cord',p,'rubber',[(-.268,-.017,-.002),(-.27,-.011,.155),(-.266,-.015,.411),(-.269,-.013,.579),
                                  (-.28,-.013,.59),(-.293,.087,.591),(-.296,.28,.591)],.0045,False,1)
    for z in [.087,.312,.467]:
        box('staple',p,'brass',(-.268,-.01,z),(.021,.021,.009),.002)
    # brass fixing over the paper pad. Several old pinholes nearby.
    for s in [-1,1]:
        disc('calendar tack',p,'brass',(.115*s,-.041,.301),.006,.009,FRONT,12)
    for j in range(10):
        disc('pin hole',p,'wood',(u(-.136,.165),-.0004,u(.347,.39)),u(.0017,.003),.001,FRONT,6)


# Rack layout and shelf goods
# --------------------------------------------------------------------


def bracket(p,x,d,level=0):
    m=pick(['iron','iron','zinc','sage'])
    box('strap',p,m,(x,-.011,level-.117),(.036,.018,.181))
    box('return',p,m,(x,-d*.49,level-.038),(.036,d*.94,.013))
    wire('brace',p,m,[(x,-.017,level-.197),(x,-d*.75,level-.044)],.011)
    for z in (-.067,-.176):
        disc('lag screw',p,'nickel',(x,-.022,level+z),.008,.008,FRONT,6)


def plank(p,w,d,sag):
    # separated batten and bullnose, cut bundle with planes following the sag
    for y0,y1,h,m in [(-d+.027,-.005,.031,'elm'),(-d,-d+.0275,.042,'oak')]:
        v=[]; f=[]
        for i in range(19):
            x=(i/18-.5)*w
            z=sag*(2*x/w)**2-sag
            k=len(v)
            v.extend([(x,y0,z-h),(x,y1,z-h),(x,y1,z),(x,y0,z)])
            if i:
                for j in range(4):
                    l=(j+1)%4
                    f.append((k+j-4,k+l-4,k+l,k+j))
        f.extend([(3,2,1,0),(72,73,74,75)])
        S._bevel(mesh('bowed ledge',p,m,v,f),.002)
    for x in [-w*.47,w*.47]:
        disc('pin',p,'brass',(x,-d-.001,-.023),.005,.004,FRONT,10)


def shelf_edges(runs):
    R.seed(TRIM_SEED)
    for p,(x,z,w,d,n,sag) in zip(runs,RUNS):
        def top(x):return sag*((2*x/w)**2-1)
        holes=[]
        for j in range(n):
            x=(j/(n-1)-.5)*(w-.17)
            holes.append(((x,-d-.0006,top(x)-.019),(.017,.0034,.028)))
            disc('slotted head',p,'brass',(x,-d-.003,top(x)-.017),.0046,.004,FRONT,10)
        pack('iron nail straps',p,'iron',holes,.001)
        tracks=[]
        nicks=[]
        for j in range(int(14*w)):
            x=u(-.47*w,.47*w)
            if j%4==0: tracks.append((x,-d-.00066,top(x)-.004,u(.021,.043),u(.012,.041),4))
            for k in range(3):
                a=x+u(-.024,.024)
                nicks.append((a,-d-.00011,top(a)-u(.004,.01),u(.001,.018),u(.001,.004)))
        trails(p,'grease',tracks)
        dabs(p,'honey',nicks)
        dabs(p,'wood',[(x+u(-.006,.004),y-.00018,z-u(.001,.007),r*.6,h*.53) for x,y,z,r,h in nicks])
        for side in [-1,1]:
            x=side*(w*.5-.022)
            box('end patch',p,'zinc',(x,-d-.0014,top(x)-.021),(.021,.0036,.035),.001)
            for zz in [.009,.031]:
                disc('nailhead',p,'iron',(x,-d-.0035,top(x)-zz),.0035,.004,FRONT,10)


def crockery_stack(p,pos,i):
    a,b,c=pos
    rad=u(.077,.09)
    m=pick(['china','china','pool','enamel'])
    band=pick(['cobalt','bottle','iron'])
    for j in range(BOWL_GROUPS[i]):
        r=rad*u(.988,1.014)
        last=j==BOWL_GROUPS[i]-1
        prof=[(0,0),(.034,0),(.038,.006),(.058,.014),(r-.004,.033,1),(r-.003,.037),(r,.045)]
        if last: prof.extend([(r-.003,.046),(r-.009,.033),(.056,.018),(0,.009)])
        # A chip takes a bite out of both faces of the lip
        def warp(rr,z,t,k):
            bite=max(0,cos(t+1.68)-.962)*.22 if last and z>.04 else 0
            return rr-bite*.4,z-bite
        ob=spin('tea saucers',p,m+' '+band,(a,b,c+j*.014),prof,24,warp=warp)
        ob.rotation_euler=(u(-.024,.024),u(-.02,.02),u(-.8,.6))
        a+=u(-.004,.005)+.0022*(-1)**i; b+=u(-.003,.003)
        ob.rotation_euler.y+=.012*j*(-1)**i


def scrap_label(p,r,z,h,angle,m='print',span=2.51):
    v=[]; f=[]
    for j in range(19):
        t=(j/18-.5)*span+angle
        late=j>15
        rr=r+(.001+(.004*(j-15)/3 if late else 0))
        for d in [-1,1]:
            v.append((rr*sin(t),-rr*cos(t),z+d*h*.5+u(-.003,.003)+(u(-.009,.009) if late else .002*j/18)))
        a=2*j
        if j:f.append((a-2,a,a+1,a-1))
    sheet(mesh('torn wrapper',p,m,v,f,True),.00027)


def leak(p,r,z,h,angle):
    # oily break in the mouth gasket and streaks on the glaze
    for i in range(3):
        a=angle+u(-.18,.18)
        points=[]
        for j in range(7):
            dist=(j/6)**1.6
            a+=u(-.036,.036)
            points.append(((r+.001)*sin(a),-(r+.001)*cos(a),z-dist*h))
        wire('old drip',p,'soy',points,u(.0016,.0036))
        h*=u(.39,.82)


def stopper(root,h,i):
    # Salvaged plugs whittled to fit, one upside down brass cup.
    m=ODD_CAPS[i]
    if i==21:
        spin('spare cap',root,'brass seal',(0,0,h-.006),[(0,0),(.024,0),(.023,.004,1),(.021,.018),(.019,.023),(0,.023)],18)
    else:
        a=group('plug',(0,0,h-.006),root,(.069,.072 if i==3 else -.076,.12*i))
        spin('cork',a,m,Z,[(0,0),(.012,0),(.016,.015),(.015,.026),(.014,.028),(0,.027)],13)
        for z in [.004,.009]:
            ring('twine',a,'rind',(0,0,z),.015,.0025,14)
        if i==37:
            wire('pouring tube',a,'nickel',[(0,0,.025),(0,0,.042),(.011,0,.046),(.019,0,.046)],.003,False,1)


def jar(p,pos,kind,i):
    r=u(.05,.061)
    h=u(.119,.189)
    if kind=='flask':
        r=u(.032,.039); h=u(.196,.295)
    elif kind=='pot':
        r=u(.087,.101); h=u(.153,.247)
    elif kind=='jug': r=u(.062,.076); h=u(.167,.235)
    elif kind=='fallen': r=.046; h=.138
    root=group(kind,pos,p,(0,0,u(-.66,.33)))
    if kind=='fallen':
        root.rotation_euler=(pi*.5,0,u(-.46,-.11))
        root.location+=Vector((-.014,.047,r))
    if kind=='tin':
        m=pick(['ochre','bottle','seal','zinc','pool'])
        spin('oil canister',root,m+' nickel',Z,[(0,0,1),(r,0,1),(r,.004),(r-.002,.005),(r-.002,h-.005,1),(r,h-.004,1),(r,h,1),(0,h)],22)
        for z in [.017,h-.018]:
            ring('crimp seam',root,'nickel',(0,0,z),r-.002,.0019,24)
        if i%3!=0:
            scrap_label(root,r-.001,h*.48,h*.34,u(-.55,.71))
        if i%2:
            leak(root,r-.001,h-.003,h*.67,-.59)
    elif kind=='flask':
        m=pick(['olive','umber','soy'])
        spin('sauce',root,m,Z,[(0,0),(r-.005,0),(r,.005),(r,h*.6),(r*.96,h*.683),(.019,h*.779),(.014,h-.027),(.017,h-.021),(.017,h-.018),(.014,h-.015),(.014,h),(0,h)],24)
        if i in ODD_CAPS:
            stopper(root,h,i)
        else:
            disc('stopper',root,['brass','seal','wood','china','iron'][i%5],(0,0,h-.006),.017,.022,n=16)
        if i%4!=3:
            scrap_label(root,r,h*.369,h*.272,u(-.6,.7),'print' if i%3 else 'seal',3.75)
            ring('neck seal',root,pick(['seal','print','brass']),(0,0,h-.025),.014,.003,20)
    else:
        m=pick(['clay','treacle','pitcher','pool','china'])
        if kind=='pot': m=pick(['treacle','treacle','clay'])
        if kind=='jug': m=pick(['china','treacle','pool'])
        cap=pick(['wood','zinc','seal','brass','iron'])
        lip=r*(.47 if kind=='jug' else .79)
        prof=[(0,0,1),(.73*r,0),(.82*r,.006),(r,h*.27),(r,h*.735),(r*.957,h*.806),
              (lip*.96,h*.9),(lip,.935*h),(lip*1.08,h-.006),(lip*1.04,h)]
        if kind in ['open','fallen']:
            prof.extend([(lip-.004,h),(lip-.006,h*.9),(r-.005,h*.73,2),(r-.005,h*.4,2),(0,h*.4)])
        else:
            prof.extend([(lip,h,1),(lip*1.1,h+.002,1),(lip*1.09,h+.012,1),(lip,h+.014,1),(0,h+.014)])
        spin('stoneware',root,m+' '+cap+' pitch',Z,prof,24)
        if kind=='jug':
            wire('ear',root,m,[(.55*r,0,h*.84),(1.15*r,0,h*.91),(1.43*r,0,h*.8),(1.38*r,0,h*.6),(.92*r,0,h*.48)],.008,False,1)
        if kind=='jar' and i%3==0: leak(root,r,h*.75,h*.44,-.13)
        if kind=='jar' or kind=='pot':
            scrap_label(root,r,h*.5,h*.26,u(-.9,.8),'seal' if i%3==2 else 'print',1.47)
        if kind in ['jug','open','pot']:
            for z in [.33,.69]: ring('hand painted band',root,'cobalt' if m=='china' else 'treacle',(0,0,h*z),r-.001,.003)
    jars_trim(root,kind,i,r,h,m)
    return root


def jars_trim(root,kind,i,r,h,m):
    if kind=='fallen':return
    if kind in ('pot','jar') and i%3!=0:
        # re-used oiled paper tied down with two loops. The fine creases
        # gather at the thread and flare below it.
        def gather(rad,z,a,j):
            ease=.22 if j in (3,4) else 1.
            return (rad+ease*(.0024*cos(a*13)+.0018*sin(a*20+i)),
                    z+ease*(.002*sin(a*7+i)+(.006*sin(a*5) if j>4 else 0)))
        spin('paper hood',root,('flax','print','seal','linen')[i%4],Z,[(0,h+.017),
           (r*.87,h+.016),(r*.91,h+.01),(r*.9,h*.987),(r*.851,h*.934),(r*1.035,h*.814)],46,warp=gather)
        for z in [.95,.977]:ring('tie',root,'hemp',(0,0,h*z),r*(.873+.023*(z>.96)),.0023,20)
        wire('tail',root,'hemp',[(0,-r*.868,h*.945),(-.017,-r*1.033,h*.804),(-.028,-r*1.04,h*.7)],.00175)
    elif kind in ('jug','open') and i%3:
        # flower sprays under the glaze
        v=[];f=[]
        for j in range(3):
            for k in range(7):
                t=k*tau/7
                for l in range(6):
                    s=l/5
                    for side in [-1,1]:
                        a=(j-1)*tau/3+.17*i+.23*s*cos(t)+.059*side*sin(pi*s)*sin(t)
                        z=h*(.52+.107*s*sin(t)-.027*side*cos(t)*sin(pi*s))
                        v.append(((r+.00042)*sin(a),-(r+.00042)*cos(a),z))
                    q=len(v)-2
                    if l:f.append((q-2,q,q+1,q-1))
        mesh('painted petals',root,'cobalt' if m in ('china','pool','pitcher') else 'ochre',v,f)
    elif kind=='flask' and i%3 and i not in ODD_CAPS:
        # Machine-rolled ribs on a re-used crown top
        v=[];f=[]
        for j in range(37):
            t=tau*j/36
            rr=.0176+.00076*(j%2)
            v.extend([(rr*cos(t),rr*sin(t),h-.013),(.017*cos(t),.017*sin(t),h-.003)])
            a=2*j
            if j:f.append((a-2,a,a+1,a-1))
        mesh('crimp',root,'brass' if i%2==0 else 'zinc',v,f)
    if kind=='tin':
        # pressed top with a thumb-sized pouring neck offset to one side
        ring('rolled bead',root,'iron',(0,0,h),r*.81,.0019,18)
        if i%2==1:
            disc('lid',root,'brass',(-.021,0,h+.006),.018,.015,n=10)
            ring('gasket',root,'rubber',(-.021,0,h+.002),.018,.0017,12)
    if kind in ('tin','flask','jar','pot'):
        if kind=='tin' and i%3==0 or kind=='flask' and i%4==3:return
        # thin decorative rule across the torn wrapper. No type or trade marks.
        z,th,rr={'tin':(.48,.11,r-.0003),'flask':(.369,.085,r+.0016),
                 'jar':(.5,.071,r+.0016),'pot':(.5,.064,r+.0016)}[kind]
        band=('treacle','iron','seal','ochre')[i%4]
        if i%2:
            v=[];f=[]
            for j in [-1,1]:
                for k in range(9):
                    t=k/8
                    a=-.42+.69*t
                    for sign in [-1,1]:
                        v.append((rr*sin(a),-rr*cos(a),h*(z+j*th)+sign*.0013+t*.002))
                    q=len(v)-2
                    if k:f.append((q-2,q,q+1,q-1))
            mesh('paper rules',root,band,v,f)


def shelves(back,east):
    R.seed(SHELF_STOCK_SEED)
    out=[]
    count=0
    j=0
    for i,(x,z,w,d,n,sag) in enumerate(RUNS):
        p=group('larder %d'%i,(x if i<3 else -x,0,z),back if i<3 else east)
        plank(p,w,d,sag)
        out.append(p)
        for k in range(n):
            pos=(k/(n-1)-.5)*(w-.17)+u(-.024,.021)
            bracket(p,pos,d,sag*((2*pos/w)**2-1))
        for slot,(x,kind) in enumerate(STOCK[i]):
            y=-d*u(.358,.671)
            if kind in ('jug','pot','stack'):y=max(-d+.103,min(y,-.127))
            if i==2 and kind=='flask':y=[-.115,-.18,-.087][slot%3]
            if i==3 and kind=='flask':y=-.078 if x<-.28 else -.169
            if i==0 and kind=='tin':y=-.142 if x<-.5 else -.184
            if i==1 and kind=='tin':y=min(y,-.20) if j%2==1 else -.099
            a=(x,y,sag*((2*x/w)**2-1)-.0007)
            if kind=='stack':
                crockery_stack(p,a,count);count+=1
            else:
                ob=jar(p,a,kind,j)
                if kind!='fallen':
                    ob.scale.z *= (.86,1.35,.91,1.19,.82,1.05,.943,1.25,1.01)[j%9]
                if i==1 and j in (8,9):
                    ob.scale.z *= 1.35
                if i==2 and kind=='flask':
                    ob.scale.z = (1.15,.73,.916)[slot%3]
                    ob.location.x=(-.377,-.301,-.235)[slot]
                    ob.location.y=(-.146,-.165,-.115)[slot]
                    ob.rotation_euler.y=(.082,0,-.098)[slot]
                    if slot!=1:ob.location.z+=.0022
                if i==1 and kind=='flask':
                    ob.location.x=(1.053,1.115,1.204)[slot-13]
                    ob.location.y=(-.148,-.195,-.147)[slot-13]
                    ob.scale.z*=(1.13,.758,.92)[slot-13]
                    if slot==15:
                        ob.rotation_euler.y=-.086
                        ob.location.z+=.002
            j+=1
    return out


def squat_flask(parent,pos,angle,i):
    # Corked wine jugs with a clay luted paper rain cap
    a=group('wine crock',pos,parent,(0,0,angle))
    m=pick(['treacle','olive','soy'])
    spin('wine',a,m+' clay',Z,[(0,0,1),(.044,.001),(.053,.007),(.059,.02),(.061,.087),(.058,.114),
          (.051,.132),(.028,.148),(.025,.159),(.031,.162),(.031,.175),(.028,.181),(0,.181)],24)
    def bunch(r,z,t,j):
        return r+.0033*sin(t*10)*max(0,(.18-z)/.031),z+.0018*cos(t*11)+.003*sin(t*4+i)
    spin('paper cap',a,'seal',Z,[(0,.189),(.029,.19),(.034,.187),(.034,.168),(.029,.159),(.043,.137)],34,warp=bunch)
    ring('tie',a,'hemp',(0,0,.159),.031,.0028)
    scrap_label(a,.061,.064,.041,.16,'print',1.15)
    for x in [-.026,.026]:wire('paper tie',a,'hemp',[(x,-.014,.159),(x*1.27,-.045,.116),(x*1.37,-.044,.087)],.0015)


def extra_stock(runs):
    R.seed(EXTRA_SEED)
    # Bundles of supplies in the gap at the top of the larder.
    p=runs[1]
    parcel(p,(-.469,-.16,-.013),(.193,.184,.099),.071,'flax')
    parcel(p,(-.482,-.174,.087),(.181,.173,.118),-.128,'linen')
    squat_flask(p,(.937,-.201,-.011),-.62,1)
    for k in (-1,1):
        box('bamboo stirrer',p,'honey',(-.179,-.276+k*.006,-.0108),(.278,.007,.007),.001,(0,0,.083))
    # Roll of wrapping paper stashed on the shelf behind the bottles
    for i in [0,1]:
        x,y,z=(1.069,-.061,.019+i*.063)
        spin('wrapper roll',p,'print rind',(x,y,z),[(.009,-.188),(.031,-.188),(.031,.188),(.009,.188,1),(.009,-.188)],18,(0,pi/2,0))
        for sign in [-1,1]:
            ring('tie',p,'hemp',(x+sign*.124,y,z),.031,.0024,16,(0,pi/2,0))


# Counter, water and porcelain
# --------------------------------------------------------------------


def counter():
    p=group('washstand',(0,BACK,0))
    for i in range(4):
        box('damp top',p,'oak',(0,-.09-.163*i,TOP-.024),(3.41,.162,.048),.003)
    box('drip edge',p,'zinc',(0,-.663,TOP-.029),(3.408,.012,.056),.004)
    for x in (-1.61,-.64,.79,1.61):
        for y in (-.084,-.594):
            box('post',p,'wood',(x,y,(FLOOR+TOP-.046)/2),(.075,.077,TOP-FLOOR-.044),.0055,(0,0,.026*sin(x*4)))
        box('brace',p,'oak',(x,-.344,FLOOR+.132),(.059,.53,.074))
    box('front apron',p,'oak',(0,-.611,TOP-.108),(3.375,.064,.117))
    for i in range(4):
        box('lower slats',p,'wood',(0,-.16-.115*i,FLOOR+.18),(3.14,.101,.025))
    return p


def crock_tiles(p):
    # Shop-built tile splash board, held off plaster by angle irons
    M['grout']=S._mat(P+'cement','73634D',.81,0,28,.00074,wear='352F27')
    for i,h in enumerate(['9BABA4','B9C4A9','B0B89F','CDC5AC','668D87']):
        m=M['tile%d'%i]=S._mat(P+'celadon',h,.31,0,11,.0002,wear='76664B',coat=.32,var=.28)
        craft.grime(m,amount=.86,height=1.72,seed=.51)
    n,k=TILE_COUNT
    w=TILE_PITCH
    center=-.114
    box('splashback',p,'grout',(center,-.027,TOP+k*w/2),(n*w+.01,.052,k*w+.012),.006)
    for i in [-1,1]:
        box('end angle',p,'zinc',(center+i*(n*w+.007)*.5,-.042,TOP+k*w*.5),(.012,.053,k*w+.01))
    box('top angle',p,'iron',(center,-.046,TOP+k*w+.004),(n*w+.019,.052,.012))
    cracks=[]
    for i in range(n):
        for j in range(k):
            x=center+(i-(n-1)*.5)*w
            z=TOP+(j+.5)*w
            key='tile%d'%(4 if (i,j) in [(2,3),(6,1),(7,1)] else pick([0,1,1,1,2,2,3]))
            box('tile',p,key,(x+u(-.0009,.0009),-.057,z+u(-.0007,.0007)),(w-.004,.014,w-.004),.0032,
                (u(-.012,.012),u(-.013,.013),u(-.016,.016)))
            if (i,j) in [(2,2),(7,3),(8,2)]:
                f=pick([-1,1])
                cracks.append([(x+f*(t*.034-.065),-.0653,z+f*(.028*t-.05)+u(-.012,.01)) for t in range(5)])
    strands('craze',p,'iron',cracks,.0014)



def rinse_detail(back,p):
    """Fresh wash beads follow the outward flare of the bowl. Traces on
    the enamel and pitting along the edge remain after the splash."""
    rng=random.Random(WATER_SEED)
    m=M['rinseGlass']=S._mat(P+'rinse water','B2BDAC',.122,0,47,.000046,coat=.47)
    node=craft.principled(m)
    node.inputs['IOR'].default_value=1.334
    node.inputs['Transmission Weight'].default_value=.71
    v=[];f=[]
    def bead(point,norm,w,length,depth):
        normal=Vector(norm).normalized()
        anchor=Vector(point)
        right=Vector((1,0,0)) if abs(normal.z)>.925 else Vector((-normal.y,normal.x,0)).normalized()
        tangent=normal.cross(right)
        first=len(v)
        for row,(height,spread) in enumerate([(0,.88),(.26,1),(.76,.79),(1,.05)]):
            for i in range(8):
                phi=i*tau/8
                x=cos(phi)
                y=sin(phi)
                v.append(anchor+normal*(depth*height)+spread*(right*w*x*(1-y*.23)+tangent*length*y))
                q=len(v)-1
                a=q+1 if i<7 else q-7
                if row:f.append((q-8,a-8,a,q))
        f.append(tuple(range(first+24,first+32)))
    for mid,z0 in [(-2.36,.144),(-1.32,.147),(-.62,.101),(-1.87,.087)]:
        for j in range(13):
            phi=mid+rng.uniform(-.28,.33)
            z=z0+rng.uniform(-.024,.014)
            r=.206+.026*(z-.057)/.109+.0013*cos(5*phi-.8)+.0007*sin(9*phi)
            r-=.00044
            w=rng.uniform(.0014,.0041)
            bead((r*cos(phi),r*sin(phi),z),(cos(phi),sin(phi),-.238),w,w*rng.uniform(1.01,1.92),w*.71)
    for j in range(37):
        x=rng.uniform(-.31,.316)
        y=rng.uniform(-.276,-.215)
        bead((x,y,.00022),(0,0,1),rng.uniform(.001,.006),rng.uniform(.002,.007),rng.uniform(.001,.0025))
    mesh('splash beads',p,'rinseGlass',v,f,True)
    # Old repair washers punctuate the worn strip of the sink counter.
    for x in (-1.609,-.64,.79,1.609):
        for off in [-.019,.019]:
            disc('sink tack',back,'iron',(x+off,-.6695,TOP-.032),.005,.003,FRONT,8)
        disc('counter bolt',back,'iron',(x,-.646,TOP-.112),.013,.009,FRONT,6)
        ring('plate washer',back,'zinc',(x,-.644,TOP-.112),.018,.003,16,FRONT)
    for x in (-.599,.126,.735):
        wire('scratches',back,'nickel',[(x,-.6696,TOP-.015),(x+.041,-.6696,TOP-.027),(x+.067,-.6696,TOP-.026)],.00077)


def basin(back):
    p=group('rinse',(SINK_X,-.37,TOP),back)
    # enamelled pressed-steel washbowl, two lugs, rolled line of contrasting rim
    def dent(r,z,a,j):
        return r+(.0013*cos(5*a-.8)+.0007*sin(9*a))*min(1,z*13),z+.0013*sin(4*a)*min(1,z*12)
    spin('wash bowl',p,'pool enamel cobalt zinc',Z,
         [(0,.008),(.119,.007),(.131,.004,3),(.137,0,3),(.144,0),(.148,.005),(.17,.011),(.19,.027),
          (.206,.057),(.232,.166,2),(.24,.172,2),(.247,.171,2),(.248,.165,2),(.244,.163,2),
          (.25,.162,2),(.252,.17,2),(.248,.176,2),(.242,.177,2),(.233,.175,1),(.228,.169,1),
          (.202,.057,1),(.18,.022,1),(.147,.009,1),(0,.01)],60,warp=dent)
    for d in [-1,1]:
        wire('grip',p,'bottle',[(d*x,y,.137+abs(y)*.1) for x,y in [(.211,-.055),(.256,-.052),(.274,-.04),(.274,.037),(.26,.05),(.212,.054)]],.007,False,1)
    M['water']=S._mat(P+'grey water','626446',.115,0,33,.00008,coat=.6)
    disc('soak',p,'water',(0,0,.107),.217,.004,n=56)
    rinse_detail(back,p)
    splash=group('leaky valve',(.033,.078,.109),p)
    # Shallow water, a highlight leaving the faucet on a gravity curve
    for i in range(2):
        ripple=ring('tap ripple',splash,'water',(0,0,.0002),.063,.0024,44)
        for f,scale,h in [(-9+i*3,.02,0.001),(-7+i*3,.28,1),(4+i*3,1.57,.001),(5+i*3,.02,.001),(38+i*3,.02,.001)]:
            ripple.location.z=.00067*h-.00043
            ripple.keyframe_insert('location',index=2,frame=f)
            ripple.scale=(scale,scale,h)
            ripple.keyframe_insert('scale',frame=f)
        for fc in ripple.animation_data.action.fcurves: fc.modifiers.new('CYCLES')
    drop=spin('drop',splash,'rinseGlass',Z,[(0,-.007),(.005,-.004),(.0055,0),(.002,.008),(0,.012)],12)
    for f,h,l in [(-13,.177,.83),(-12,.168,1.12),(-11,.141,1.16),(-10,.098,1.31),
                  (-9,.038,1.36),(-8,-.034,.001),(-6,.184,.001),(20,.182,.34),(30,.179,.63),(34,.177,.83)]:
        drop.location.z=h
        drop.scale=(min(1,l*3.5),min(1,l*3.5),l)
        drop.keyframe_insert('location',index=2,frame=f)
        drop.keyframe_insert('scale',frame=f)
    for fc in drop.animation_data.action.fcurves: fc.modifiers.new('CYCLES')


def faucet(back):
    # supply enters tiled panel, old brass stopcock and bent bib
    p=group('cold water',(SINK_X+.033,-.064,TOP+.345),back)
    spin('boss',p,'zinc brass iron',Z,[(0,-.007),(.053,-.007),(.054,.005),(.048,.012),
         (.032,.016,2),(.024,.017,1),(.024,.055),(.022,.058),(0,.058)],26,FRONT)
    disc('union',p,'iron',(0,-.057,0),.029,.021,FRONT,6)
    disc('ferrule',p,'brass',(0,-.114,0),.019,.099,FRONT)
    disc('valve',p,'brass',(0,-.118,.02),.027,.071)
    disc('gland nut',p,'zinc',(0,-.118,.053),.022,.018,n=6)
    disc('spindle',p,'nickel',(0,-.118,.082),.009,.065)
    ring('gate wheel',p,'seal',(0,-.118,.102),.054,.007,24,(.17,.11,0))
    for a in (0,pi/2):
        box('cross',p,'seal',(0,-.118,.102),(.11,.011,.013),.003,(.17,.11,a))
    disc('nut',p,'brass',(0,-.118,.113),.014,.016,n=6)
    wire('bib',p,'brass',[(0,-.139,0),(0,-.194,0)]+[(0,-.194-.034*sin(a*.1),-.034+.034*cos(a*.1)) for a in range(1,17)]+[(0,-.228,-.052)],.015,False,2)
    disc('nozzle',p,'zinc',(0,-.228,-.043),.018,.027)
    disc('bore',p,'pitch',(0,-.228,-.057),.012,.002)
    for y in [-.072,-.079,-.158]: ring('union thread',p,'nickel',(0,y,0),.019,.0023,18,FRONT)
    # ex-distribution line, drain, upper gas line, and vertical riser
    paths=[
        [(-1.75,-.091,1.18),(-1.72,-.091,1.226),(-1.681,-.091,1.236),(-.011,-.091,1.236),(-.003,-.091,1.205)],
        [(-1.56,-.055,FLOOR),(-1.56,-.055,.475),(-1.52,-.055,.526),(-.08,-.055,.526),(-.023,-.055,.538),(-.023,-.055,.815)],
        [(-1.795,-.055,2.799),(-1.20,-.05,2.79),(.5,-.05,2.78),(1.73,-.05,2.78),(1.751,-.09,2.78)],
        [(-1.75,-.089,FLOOR),(-1.75,-.089,1.18),(-1.754,-.099,2.805),(-1.754,-.086,B.CEILING_Z)]]
    for i,path in enumerate(paths):wire('plumbing',back,['zinc','iron','iron','zinc'][i],path,[.016,.032,.019,.021][i],False,2)
    for x in [-1.43,-.79,-.24]:
        disc('coupling',back,'brass',(x,-.091,1.236),.021,.05,(0,pi/2,0))
        box('pipe shoe',back,'iron',(x,-.055 if x<-.74 else -.078,1.236),(.028,.073 if x<-.74 else .028,.055))
    for z in [.45,1.05,1.255,1.84,2.54,2.88]:
        disc('union',back,'brass',(-1.75,-.089,z),.027,.04,n=10)
        if z in [.45,1.84,2.54]:box('saddle',back,'iron',(-1.75,-.045,z),(.045,.089,.026))
    for x in [-1.32,-.72,.38,1.48]:
        disc('collar',back,'zinc',(x,-.051,2.78),.023,.048,(0,pi/2,0))
        box('saddle',back,'iron',(x,-.021,2.78),(.031,.042,.039))


def draining(back):
    # Drain on a canted wire stand with a pressed tin drip tray.
    a=group('drainer',(.94,-.348,TOP+.008),back,(0,0,RACK_ANGLE))
    for x in [-.075,.075]:
        wire('runner',a,'iron',[(x,.146,0),(x,.142,.045),(x,-.155,.045),(x,-.158,0)],.004,False,1)
    for i in range(6):
        y=.146-i*.061
        points=[(-.074,y,.041),(-.119,y+.014,.111),(-.118,y+.025,.144),(-.104,y+.022,.153),
             (-.088,y+.019,.149),(-.055,y,.053),(.052,y,.053),(.091,y+.018,.148),(.111,y+.02,.152),
             (.121,y+.012,.138),(.115,y+.01,.112),(.075,y,.041)]
        wire('partition',a,'nickel',points,.0034,False,1)
    for j,(m,band,r) in enumerate(PLATES):
        y=.133-j*.061-(.061 if j==3 else 0)
        def chip(rad,z,t,k):
            factor=max(0,cos(t-(1.36+j))-.964) if rad>r*.92 else 0.
            return rad-factor*.19,z-factor*.08
        plate=spin('dinner plate',a,m+' '+band+' clay',(0,y,.048+r),
          [(0,.002,2),(.47*r,0,2),(.52*r,.006),(.64*r,.008),(.95*r,.025),(r,.032,1),(r,.035,1),
           (r*.951,.035),(r*.923,.032,1),(r*.91,.031),(r*.696,.019),(r*.597,.015),(0,.014)],40,
           (pi/2-.182+.024*j,.12*j,-.018*j),chip)
        if j==3:
            v=[]; f=[]
            # Clusters of brush leaves on the rim. A few cobalt sprays wash
            # around a clear central patch so the plate still catches a highlight.
            for k in range(5):
                for leaf in range(3):
                    d=k*tau/5+.235*leaf
                    for t in range(9):
                        a1=t/8
                        r0=r*(.698+.157*a1)
                        for side in [-1,1]:
                            angle=d+(.218*leaf-.129)*a1+side*.085*sin(pi*a1)
                            v.append((r0*sin(angle),r0*cos(angle),.0194+.00886*a1))
                        h=len(v)-2
                        if t:f.append((h-2,h,h+1,h-1))
            mesh('rim sprays',plate,'cobalt',v,f)
            for rad,z in [(r*.598,.015),(r*.628,.0163)]:
                ring('cobalt well',plate,'cobalt',(0,0,z),rad,.00152,40)
            strokes=[]
            for x,y in [(-.022,.002),(-.019,.035),(.008,.014)]:
                for k in range(5):
                    d=k*tau/5+.6*x
                    strokes.append([(x+.0048*sin(d),y+.0048*cos(d),.0147),
                                    (x+.012*sin(d),y+.012*cos(d),.0147)])
            strands('porcelain blooms',plate,'cobalt',strokes,.00326,1)
            curved('stem',plate,'bottle',[(.047,-.031,.0149),(.014,-.019,.0149),(-.014,.015,.0149),(-.016,.037,.0149)],.0021)
    # Chipped soap plate on backsplash and lime-scoured bar
    b=group('scrub shelf',(-.335,-.068,TOP+.226),back,(0,-.04,0))
    box('ledger',b,'iron',(0,-.002,.018),(.17,.01,.039))
    for s in [-1,1]:
        disc('anchor',b,'zinc',(s*.071,-.009,.021),.006,.007,FRONT,8)
    wire('soap dish',b,'zinc',[(-.083,0,0),(-.087,-.109,0),(-.073,-.12,0),(.07,-.12,0),(.083,-.108,0),(.082,0,0)],.005)
    strands('soap dish bars',b,'nickel',[[(x,-.011,0),(x,-.021,-.01),(x,-.109,-.01),(x,-.12,0)] for x in [-.07,-.05,-.03,-.01,.01,.03,.05,.07]],.0023)
    box('cake of soap',b,'ochre',(-.014,-.069,.008),(.108,.062,.035),.011,(0,-.035,.135))


def wet_rag(back):
    """Held by gravity on the drain board. Two hand authored modes for the free end."""
    p=group('edge cloth',(.343,-.667,TOP),back)
    coords=[-1+i/16 for i in range(33)]
    us=[.0,.039,.069,.084,.124,.141,.151,.185,.242,.311,.366,.41,.458,.481,.50,.512,.53,.551,.589,.648,.698,.75,.793,.839,.866,.89,.91,.958,.976,1.]
    def point(t,s,vibe=0):
        x=s*.114+.048*t+.012*t*sin(6*s)+.011*(t-.58)*cos(9*s)
        corr=.023*sin(11*s+.8*t)+.007*sin(19*s-2*t)+.008*cos(9*s+5*t)
        if t<=.5:
            y=.424*(.5-t)+.016*sin(5*s)*(.5-t)
            z=.006+abs(corr)*.24+.001*sin(17*t+6*s)
        else:
            v=(t-.5)*2
            falloff=v**1.56
            y=-.009-.023*(1-(1-v)**4)+corr*v+.006*sin(t*12)*v
            z=-v*(.246+.026*sin(s*4)+.017*s)+.005*cos(s*13)*v
            if vibe:
                y+=falloff*(.012*sin(5*s+2*vibe)+.009*sin(8*s+2*v))
                x+=falloff*vibe*.0048
                z+=falloff*.0031*cos(s*11-vibe)
        return (x,y,z)
    v=[point(t,s) for t in us for s in coords]
    f=[];idx=[]
    for j in range(1,len(us)):
        for i in range(1,33):
            h=j*33+i
            f.append((h-34,h-33,h,h-1))
            idx.append(1 if i in [2,4,29,31] or j in [3,5,25,27] else 2 if i in [3,30] else 0)
    o=mesh('tea cloth overrun',p,'calico',v,f,True)
    o.data.materials.append(M['indigo'])
    o.data.materials.append(M['rust'])
    o.data.polygons.foreach_set('material_index',idx)
    o.shape_key_add(name='Basis')
    for i in [-1,1]:
        key=o.shape_key_add(name='flutter %d'%i)
        for a,c in zip(key.data,[point(t,s,i) for t in us for s in coords]):a.co=c
        for t in range(-15,146,5):
            key.value=max(0,i*(.56*sin(t*.13)+.35*sin(t*.3+.94)))
            key.keyframe_insert('value',frame=t)
    sheet(o,.003)


def water_stains(back,east):
    R.seed(WEAR_SEED+8)
    x,y,z=B.FAN_POS
    # narrow greasy trails from the motor housing, splatter halos on the guard
    trails(back,'grease',[(x+.231,-.0021,z-.313,.157,.073,5),(x-.211,-.0023,z-.31,.185,.084,4),
                           (x-.031,-.0025,z-.299,.098,.084,7),(-1.38,-.0016,1.43,.354,.19,4)])
    bloom(back,'burn',x,-.001,z,.489,.437,.72)
    # Keep this film to a single layer under the translucent steam.
    for x,y,z,r in [(-.01,-.066,1.203,.155),(-.235,-.0661,1.237,.09),(-.51,-.0662,1.234,.084),
                   (-.12,-.0665,.897,.29),(.292,-.066,.901,.185)]:
        bloom(back,'scald',x,y,z,r,r*.87,.75)
    trails(back,'splash',[(-.01,-.067,1.205,.362,.073,9),(-.245,-.0671,1.253,.19,.026,5),
                         (-.565,-.0671,1.233,.29,.052,6),(.32,-.0673,1.407,.171,.026,5)])
    # oxide and lint gathering in the corners
    dabs(back,'grout',[(u(-.719,.488),-.0669,u(.875,1.19),u(.0009,.006),u(.002,.008)) for j in range(96)])
    trails(east,'grease',[(-2.46,-.002,1.51,.598,.147,9),(-1.55,-.002,1.524,.511,.135,10),
                           (-1.04,-.002,2.083,.367,.292,14),(-2.07,-.002,2.06,.493,.158,12)])
    trails(east,'burn',[(-2.139,-.0026,1.507,.285,.124,7),(-1.16,-.0023,1.51,.496,.217,8)])
    trails(back,'scald',[(-.175,-.6694,TOP-.019,.046,.263,14),(.462,-.6693,TOP-.01,.053,.097,11)])
    for j in range(3):
        dabs(back,'iron',[(u(-1.65,1.65),-.66935,TOP-u(.009,.05),u(.001,.005),u(.002,.005)) for i in range(32)])
    # Thin dark splash film on the washstand and cutter shelf
    glaze=group('dirty film',(0,0,TOP+.0006),back,(pi/2,0,0))
    bloom(glaze,'splash',-.04,-.0002,.36,.388,.276,.74)
    bloom(glaze,'grease',-.807,-.0003,.412,.251,.144,.8,-.08)
    glaze=group('tea stains',(0,0,B.BENCH_Z),east,(pi/2,0,0))
    for x,z in [(-1.35,.404),(-1.518,.563),(-2.938,.512),(-1.854,.291),(-2.164,.528)]:
        bloom(glaze,'scald',x,u(-.0013,-.00055),z,.128,.09,.78,u(-.67,.72))


# Hanging implements and air-dried stores
# --------------------------------------------------------------------


def hook(p,x,d,z):
    a=group('bent hook',(x,-d,z),p,(0,u(-.06,.065),u(-.41,.34)))
    wire('hook',a,pick(['zinc','iron','brass']),[(0,.024,-.014),(0,.017,.013),(0,.008,.019),
        (0,-.01,.019),(0,-.021,.006),(0,-.018,-.011),(0,.01,-.043),(0,.009,-.055),
        (0,0,-.061),(0,-.016,-.059),(0,-.024,-.047)],.0037,False,1)
    return group('hanger',(0,-.006,-.059),a,(0,u(-.14,.14),u(-.42,.08)))


def cord(p,height,m='hemp',width=.019,r=.002):
    wire('noose',p,m,[(-width,0,-height),(-.009,-.002,-.021),(-.007,0,.003),(.001,0,.007),
                      (.006,.001,.005),(.009,0,-.013),(width,0,-height)],r)


def lid(p,r,i):
    # Handled convex pressed covers, cane grain on one replacement
    m=['zinc','iron','oak','zinc','enamel','zinc','iron'][i%7]
    h=.31*r
    cord(p,.054)
    body=group('cover',(0,0,-r-.047),p,(pi/2-u(.05,.24),u(-.3,.32),0))
    spin('pressed lid',body,m+' nickel',Z,[(0,h-.004),(.42*r,h-.008),(.9*r,h*.43),
          (.99*r,.012),(.992*r,.002,1),(r,.001,1),(r,.01),(r*.97,.015),
          (r*.944,.024),(r*.39,h),(r*.22,h+.003),(0,h+.003)],32)
    ring('rim',body,pick(['iron','enamel','zinc']), (0,0,.008),r,.0032)
    if i%2:
        spin('handle',body,'iron wood',(.006,0,h),[(0,0),(.016,0),(.013,.013,1),(.024,.019,1),(.023,.029,1),(0,.032)],16)
    else:
        wire('handle',body,'wood',[(-.041,0,h-.003),(-.037,0,h+.026),(.037,0,h+.026),(.041,0,h-.003)],.008,False,1)
    for x in [-.017,.017]:
        disc('rivet',body,'brass',(x,r-.011,.014),.004,.008,n=10)
    ring('rib',body,m,(0,0,h*.95),.45*r,.0028)


def utensil(p,kind,i):
    m=pick(['zinc','nickel','nickel','iron'])
    L=u(.176,.238)
    # A hole through the top collar, kitchen cord and a burnt ferrule
    cord(p,.058,'hemp',.008)
    if kind=='tongs':
        wire('spring',p,'zinc',[(-.022,0,-L-.074),(-.01,0,-.057),(0,0,-.045),(.011,0,-.058),(.032,0,-L-.074)],.005,False,1)
        for s in [-1,1]:
            box('jaw',p,'nickel',(s*.026,0,-L-.075),(.005,.026,.052),.001,(0,s*.12,0))
            for j in range(4):
                box('teeth',p,'iron',(s*.022,0,-L-.09+j*.008),(.006,.027,.003),.0008)
        return
    if kind=='wire':
        loops=[]
        for j in range(7):
            x=u(-.012,.008)
            loops.append([(x+.055*sin(k*tau/24+j*.04),j*.003,-.157+.15*cos(k*tau/24)) for k in range(25)])
        strands('wire coil',p,'brass',loops,.0022)
        return
    if kind=='brush':
        v=[]
        for j in range(48):
            a=tau*j/48
            d=u(.026,.051)
            v.append([(.012*sin(a),.012*cos(a),-.05),(.019*sin(a),.019*cos(a),-.166),
                      (d*sin(a),d*cos(a),-.34+u(-.016,.014))])
        strands('bamboo scrubber',p,'reed',v,.0027)
        for z in [-.063,-.077,-.161,-.17]:ring('tie',p,'rust',(0,0,z),.018,.0034,14)
        return
    toolhead=-L-.106
    spin('haft',p,pick(['wood','rind','honey','iron'])+' brass',(0,0,-.194),
         [(0,0,1),(.015,0,1),(.015,.013),(.012,.019),(.018,.095),(.016,.131),(.013,.139),(0,.139)],12)
    disc('pin',p,'nickel',(0,-.016,-.071),.004,.005,FRONT,8)
    wire('stem',p,m,[(0,0,-.171),(.003,.003,toolhead+.067),(0,-.009,toolhead+.031)],.007,False,1)
    body=group('head',(0,-.009,toolhead),p,(pi/2+u(-.23,.45),0,u(-.52,.28)))
    if kind=='spider':
        r=.085
        for j in range(1,10):
            ring('cane strainer',body,'brass' if j%2 else m,(0,0,.032*(j/9)**2),r*j/9,.002 if j==9 else .0012,24)
        strands('radials',body,m,[[(r*t*.25*sin(a),r*t*.25*cos(a),.032*(t/4)**2) for t in range(5)] for a in [j*tau/16 for j in range(16)]],.0013)
    elif kind=='spatula':
        ob=mesh('turner',body,m,[(-.012,.059,0),(.012,.059,0),(.043,.009,0),(.05,-.065,.014),(.042,-.078,.016),(-.042,-.078,.016),(-.05,-.065,.014),(-.043,.009,0)],[(0,1,2,3,4,5,6,7)])
        sheet(ob,.0025)
        for j in range(-1,2):box('slit',body,'iron',(j*.019,-.027,.008),(.006,.054,.002),.0008,(-.18,0,0))
    elif kind in ['ladle','scoop']:
        # hollow metal bowl, tips differ in depth
        r=.056 if kind=='ladle' else .072
        h=.046 if kind=='ladle' else .027
        spin('scoop',body,m,Z,[(0,-h),(r*.45,-h*.865),(r*.82,-h*.55),(r,.002),
             (r-.003,.003),(r*.78,-h*.49),(r*.42,-h*.812),(0,-h+.002)],26)
        ring('rolled edge',body,'nickel',(0,0,.002),r,.0018,26)
    if i%3==1: craft.sway(p,index=1,amplitude=.045,frames_per_swing=16,seed=i+6)


def greens(p,i):
    cord(p,.076,'rust',.015)
    a=group('dried mustard stalks',(0,0,-.061),p,(.058,u(-.082,.086),0))
    # A bundle of papery, folded ribbons with ribs and spindly roots
    draft(a,1,.204+.013*i,-.148 if i<3 else .15,i*2.28,lag=8-1.33*i)
    draft(a,0,.208+.011*i,.128,.57+i*3.21,lag=6-i*.93)
    for z in [0,-.008,-.013,-.017]:
        ring('knot',a,'hemp',(0,0,z),.021,.0031,15)
    roots=[]; ribs=[]
    colors=['oliveLeaf','chive','dry','celery']
    for l in range(LEAVES):
        d=tau*l/LEAVES
        stem=u(.008,.021)
        length=u(.192,.366) if i!=3 else u(.195,.302)
        w=u(.011,.027)
        phase=u(0,6.28)
        lean=u(.022,.089)
        v=[];faces=[];mid=[]
        roots.append([(stem*sin(d)*mult,stem*cos(d)*mult,t) for t,mult in [(0,.82),(.021,1.21),(u(.031,.056),u(.35,1.62))]])
        for k in range(13):
            t=k/12
            twist=d+.47*sin(9*t+phase)
            spread=stem+lean*t+.018*sin(11*t+phase)*t
            x=spread*cos(twist)
            y=spread*sin(twist)
            z=-length*t
            mid.append((x,y,z))
            width=.0018+w*(sin(pi*t)**.73)*(.67+.36*sin(18*t+phase)**2)
            for j in (-1,0,1):
                s=width*j
                buckle=abs(s)*(.47+.65*sin(15*t+phase))
                v.append((x+s*cos(d+1)+buckle*sin(d+1),y+s*sin(d+1)-buckle*cos(d+1),z+.004*j*sin(14*t+phase)))
                idx=len(v)-1
                if k and j!=-1: faces.append((idx-4,idx-1,idx,idx-3))
        leaf=mesh('curled leaf',a,pick(colors),v,faces,True)
        sheet(leaf,.00056)
        if l%4==0:
            # isolating the outer blades gives faster tip flutter
            craft.sway(leaf,index=2,amplitude=.483,frames_per_swing=9+l%5,seed=2*i+l)
            wire('moving rib',leaf,'dry',mid,.00146)
            # Stems, blade and rib share the attachment and move together
            draft(leaf,1,.129+.029*sin(l+2*i),.123*cos(l+i),.722*l+i*1.69,lag=7.7+2.3*cos(l+i),damping=.28)
        else:ribs.append(mid)
    strands('stems',a,'dry',ribs,.0015)
    strands('roots',a,'hemp',roots,.0023)


def winter_stores(back):
    R.seed(BRAID_SEED)
    # A twist of sun-cured garlic in its dry purple husks and strings of dried chilli.
    p=hook(back,-.373,.353,2.299)
    p.rotation_euler.y=-.061
    draft(p,1,.374,-.058,2.713,lag=8,damping=.33)
    craft.sway(p,index=2,amplitude=.295,frames_per_swing=11,seed=832)
    cord(p,.075,'hemp')
    lines=[]
    for i in range(4):
        lines.append([(.012*cos(t*.86+i*pi/2),.012*sin(t*.86+i*pi/2),-.05-.014*t) for t in range(38)])
    strands('braid',p,'rind',lines,.004,1)
    for j in range(4):
        ring('whipping',p,'rust',(0,0,-.047-.007*j),.018,.0036,14)
    for m,h in [('pink husk','A17A6C'),('pearl husk','DAC4A6'),('paper husk','DBAB72')]:
        M[m]=S._mat(P+m,h,.61,0,89,.00038,stretch=(1.1,1,.22),wear='88533B',var=.28)
    tuft=[]
    for j in range(BULBS):
        t=j*2.4
        d=u(.027,.035)
        z=-.112-j*.041
        radius=u(.027,.036)
        a=group('garlic',(d*cos(t),d*sin(t),z),p,(0,-.81,t))
        def crinkle(r,h,A,k):
            return r*(1-.119*abs(cos(3*A+t*.5))**14+.029*sin(5*A+2*t)),h+.0012*sin(6*A+t)
        m=pick(['pink husk','pearl husk','paper husk','pearl husk'])
        # mix of flattened ends and loose, shrivelled stem husks
        S._turn(P+'cured bulb',[(0,-.022),(radius*.42,-.023),(radius*.83,-.019),(radius,-.009),
            (radius,.004),(.67*radius,.017),(.31*radius,.027),(.22*radius,.046),(0,.049)],
             [M[m]],Z,Z,a,N=26,warp=crinkle)
        for i in range(6):
            x=u(-.008,.008)
            y=u(-.008,.008)
            tuft.append((a,[(x,y,-.022),(1.4*x,1.34*y,-.03),(x+u(-.009,.009),y+u(-.005,.005),u(-.031,-.041))]))
        strands('stubble',a,'flax',[l for b,l in tuft if b==a],.001)
    for i in range(PODS):
        t=i*2.4
        z=-.122-i*.025
        r=u(.047,.061)
        q=group('chilli',(r*.23*cos(t),r*.23*sin(t),z),p,(0,u(-.87,-.37),t))
        m=pick(['seal','seal','rust','umber'])
        def wrinkle(r,h,a,k):
            return r*(1+.11*sin(3*a+h*65)+.06*sin(6*a)),h+.0009*cos(a*5)
        ob=spin('pepper',q,m+' oliveLeaf',Z,[(0,0,1),(.003,-.018,1),(.008,-.023,1),(.01,-.03),(.014,-.038),
            (.011,-.056),(.009,-.069),(.005,-.08),(0,-.097)],12,warp=wrinkle)
        ob.scale.z=u(.8,1.21)
        for v in ob.data.vertices:v.co.y+=.018*(v.co.z/.089)**2
        if i%4==0:craft.sway(q,index=1,amplitude=.19,frames_per_swing=8,seed=i+330)
    for j in range(8):
        wire('braid end',p,'reed',[(.011*cos(j),.011*sin(j),-.524),(u(-.013,.013),u(-.015,.015),-.563),
            (u(-.029,.032),u(-.024,.03),u(-.606,-.568))],u(.0011,.0023))


def rails(back,east):
    R.seed(RACK_SEED)
    nlid=0;nb=0;ng=0;nt=0
    for j,(side,z,d,hooks) in enumerate(RAILS):
        p=back if not side else east
        x0,x1=hooks[0][0]-.081,hooks[-1][0]+.067
        def height(x):return z-.008*sin(pi*(x-x0)/(x1-x0))
        wire('cup rail',p,'iron',[(x,-d,height(x)) for x in (x0+t*(x1-x0)/16 for t in range(17))],.0105,False,2)
        # Two twisted centre straps take the weight of the longest rails.
        braces=[x0+.017,x1-.017]
        if j==0:braces.append(-.836)
        if j==4:braces.append(-1.642)
        for x in braces:
            wire('rail bracket',p,'iron',[(x,-d,height(x)),(x,-d+.03,z+.027),(x,-d+.061,z+.046),(x,-d+.1,z+(.077 if j<=1 else .055))],.009,False,1)
            disc('pin',p,'brass',(x,-d,height(x)),.015,.039,(0,pi/2,0),12)
        for x,kind in hooks:
            g=hook(p,x,d,height(x))
            if j==0:
                if kind=='lid':g.rotation_euler.z=.59
                if kind=='spider':g.rotation_euler.z=.24
                if kind=='ladle':g.rotation_euler.y=.082
            if j==3 and kind=='greens':g.scale.z=.88
            if kind=='lid':
                lid(g,[.168,.118,.131,.112,.136][nlid],nlid)
                nlid+=1
            elif kind=='greens':
                greens(g,ng)
                ng+=1
            elif kind=='sieve':
                sieve(g,nb)
                nb+=1
            elif kind=='cloth':
                cloth(g,nt)
                nt+=1
            else:
                utensil(g,kind,nt+ng+j+nlid)


# Canework, laundry and dry storage
# --------------------------------------------------------------------


def basket(parent,pos,r,h,rotation=Z,dense=False):
    """Bound lip, darker warp supports and split cane running in and out."""
    p=group('winnower',pos,parent,rotation)
    n,k=CANES if dense else (24,10)
    def surface(a,t,offset=0):
        radius=r*t*(1+.008*sin(a*5)+.013*sin(a*3))
        z=h*t**(2.75 if h>r*.65 else 1.97)+offset
        return (radius*cos(a),radius*sin(a),z+.003*sin(4*a)*t)
    # Sparse inner plait
    spokes=[]
    for i in range(n):
        a=tau*i/n
        spokes.append([surface(a,j/k) for j in range(k+1)])
    strands('ribs',p,'rind',spokes,.003 if dense else .004,1)
    vals={m:([],[]) for m in ['reed','honey','rind']}
    for j in range(1,k+1):
        m=pick(['reed','honey','honey','rind'])
        v,f=vals[m]
        for i in range(n+1):
            a=tau*i/n
            for side in [-.465,.465]:
                v.append(surface(a,(j+side-.5)/k,.0036*(-1)**(i+j)))
            ix=len(v)-2
            if i:f.append((ix-2,ix-1,ix+1,ix))
    for m,(v,f) in vals.items():
        if f: sheet(mesh('over under',p,m,v,f,True),.00125)
    strands('cane hoop',p,'honey',[[surface(j*tau/48,t,z) for j in range(48)] for t,z in [(1,0),(.99,-.008),(.984,.004)]],.0048,1,True)
    bindings=[]
    for k in range(12 if dense else 8):
        t=k*tau/(12 if dense else 8)
        for j in range(3):
            a=t+j*.028
            bindings.append([surface(a,1+.009*cos(b*tau/9)/r,-.003+.014*sin(b*tau/9)) for b in range(9)])
    strands('bindings',p,'reed',bindings,.0019,0,True)
    return p


def sieve(p,i):
    r=SIEVE_RADIUS[i]
    h=.036 if i!=2 else .053
    cord(p,.052,'rind')
    basket(p,(0,h-.007,-r-.049),r,h,(1.52,u(-.16,.19),0),True)
    craft.sway(p,index=2,amplitude=.125,frames_per_swing=18+i*6,seed=36+i)


def deep_basket(parent,pos,r,h,i):
    """Under-table baskets. The curved underside crosses the S3 background.
    Generate both sets of split strips along equal intervals of arc length."""
    rng=random.Random(LOW_SEED+i)
    a=group('hamper',pos,parent,(0,0,rng.uniform(-.42,.23)))
    m,n=WEFT_COUNT,WARP_COUNT
    def surface(t,u,shift=0):
        # base to flared shoulder, lip lashing
        angle=t*tau
        phi=1.29*u
        dr=r*1.29*cos(phi)/sin(1.29)
        dz=h*1.29*sin(phi)/(1-cos(1.29))
        scale=math.hypot(dr,dz)
        offset=(1+.019*sin(angle*3+.78)+.008*cos(angle*7+.9*u))
        rad=r*sin(phi)/sin(1.29)*offset+shift*dz/scale
        z=h*(1-cos(phi))/(1-cos(1.29))-shift*dr/scale
        z+=.0048*u*sin(3*angle+.93*i)+.0013*u*sin(11*angle-7*u)
        return (rad*cos(angle),rad*sin(angle),z)
    names=['split cane','cane shadow','rind','reed grey']
    for x,color in zip(names,['AF8551','725634','725334','A5967A']):
        if x not in M:M[x]=S._mat(P+x,color,.55,0,57,.00031,stretch=(1.75,1.75,.89),wear='554A41',var=.52)
    bins={k:([],[]) for k in names}
    for k in range(n):
        tang=rng.uniform(-.05,.05)
        thick=rng.uniform(.223,.319)
        v,f=bins[rng.choice(['cane shadow','cane shadow','rind','split cane'])]
        for j in range(m+1):
            u=j/m
            for d in (-1,0,1):
                idx=len(v)
                t=(k+tang+d*thick)/n
                shift=(.0019+.00032*cos(j*.83))*(-1)**(k+j)*min(1,u*7)
                v.append(surface(t,u,shift+.00048*(1-abs(d))))
                if d!=-1 and j:f.append((idx-4,idx-3,idx,idx-1))
    frays=[]
    for j in range(1,m+1):
        key=rng.choice(['split cane','split cane','split cane','reed grey','cane shadow'])
        v,f=bins[key]
        wd=rng.uniform(.389,.47)
        for k in range(n+1):
            for d in (-1,0,1):
                idx=len(v)
                t=k/n
                u=(j+wd*d-.21)/m
                shift=-.00235*(-1)**(k+j)
                v.append(surface(t,u,shift+.00053*(1-abs(d))))
                if d!=-1 and k:f.append((idx-4,idx-3,idx,idx-1))
            if rng.random()<.022:
                frays.append([surface(t+.004*s,u+.0009*cos(5*s),shift+.002+.00056*s**2) for s in range(5)])
    for key,(v,f) in bins.items():
        if f:sheet(mesh('plaited willow',a,key,v,f,True),.00143)
    strands('spalls',a,'reed grey',frays,.00054)
    strands('rim cane',a,'split cane',[[surface(t/50,u) for t in range(50)] for u in [.97,1]],.005,1,True)
    for j in range(2):
        ring('runner',a,'cane shadow',(0,0,.005+j*.005),.046-j*.008,.0056,26)
    pts=[]
    for k in range(11):
        for j in range(4):
            t=k/11+.003*j
            pts.append([surface(t,.984+.037*sin(tau*l/9),.008*cos(tau*l/9)) for l in range(9)])
    strands('rim binding',a,'reed grey',pts,.00165,0,True)


def cloth(p,i):
    m,band,L=HANGING_CLOTH[i]
    cord(p,.027,'hemp',.012)
    v=[];f=[];idx=[]
    def point(s,t,q=0):
        ph=pi*(s+1)*2.87+1.3*i+.82*t+.34*sin(7*t+2*s)
        w=.017+.064*(1-(1-t)**2.7)
        x=s*w+.008*sin(7*t+i)-.007*t
        y=(.018*sin(ph)+.007*sin(2*ph+.84))*(.6+t*.58)-.009*t+.009*s
        z=-.02-t*(L+.034*s-.018*sin(4*s-i)+.006*cos(5*s+i))-.003*abs(s)
        return (x,y-q,z)
    coords=[j/16 for j in range(14)]+[.84,.85,.891,.9,.915,.92,.964,.977,1]
    for j,t in enumerate(coords):
        for k in range(25):
            ix=len(v)
            v.append(point(k/12-1,t))
            if j and k:
                f.append((ix-26,ix-1,ix,ix-25))
                idx.append(int(j in (15,17,19,21) or k in (3,22)))
    o=sheet(mesh('tea towel',p,m,v,f,True),.0018)
    o.data.materials.append(M[band])
    o.data.polygons.foreach_set('material_index',idx)
    lines=[[point(s,t,.0007) for t in coords] for s in (-1,1)]
    lines.append([point(k/12-1,1,.0008) for k in range(25)])
    strands('hem',p,m,lines,.00175)
    loose=[]
    for j in range(19):
        s=u(-.96,.96); x,y,z=point(s,1)
        loose.append([(x,y,z),(x+.001,y-.003,z-.004),(x+u(-.007,.007),y,z-u(.006,.016))])
    strands('frayed hem',p,'flax',loose,.0007)
    draft(p,1,.186+.008*i,.038*(1 if i else -1),2*i+1.73,lag=5-i)
    craft.sway(p,index=0,amplitude=.052,frames_per_swing=13,seed=18+i)


def folded(parent,pos,i,angle,length=.244):
    p=group('folded tea cloth',pos,parent,(0,0,angle))
    m,band=FOLDED[i]
    for j in range(3):
        v=[];f=[];idx=[]
        for k in range(23):
            s=k/11-1
            x=length*s*.5
            phase=12*s+j
            for l in range(15):
                t=l/7-1
                y=t*.078+.009*j+.002*sin(phase)+.003*cos(5*s+1.7*j)
                z=.002+j*.009+.0021*sin(6*s+1.3*j+4*t)+.0021*cos(8*t+phase)+.002*j*abs(s)
                v.append((x+.003*sin(4*t+j),y,z))
                a=len(v)-1
                if k and l:
                    f.append((a-16,a-1,a,a-15))
                    idx.append(int(k in [3,5,20]))
        o=sheet(mesh('rumpled cotton',p,m,v,f,True),.008)
        o.modifiers[0].offset=1.
        o.data.materials.append(M[band])
        o.data.polygons.foreach_set('material_index',idx)
        S._bevel(o,.002)


def supply_sack(p,pos,r,h,number):
    a=group('flour sack',pos,p,(0,0,u(-.99,.3)))
    def crinkle(rad,z,t,k):
        s=z/h
        a=sin(8*t+1.6*s+number)
        b=sin(11*t-3.8*s)
        w=.025*sin(t*4+number)+.017*b+.046*a+.11*s**2*cos(t*4)+.05*s*cos(12*s+4*t+number)
        return rad*(1+w),z+min(1,s*4)*h*(.019*sin(t*3+3*s)+.043*sin(t+2+number)*s)
    m=pick(['calico','flax','linen'])
    spin('hessian',a,m+' rind',Z,
        [(r*x,h*y,i) for x,y,i in [(0,0,0),(.77,0,0),(.95,.066,0),(1,.14,0),(.978,.20,0),
                   (1,.31,0),(.96,.49,0),(.92,.66,0),(.78,.73,0),(.69,.77,0),(.42,.82,0),
                   (.205,.859,1),(.193,.88,0),(.32,.94,0),(.4,1,0),(.24,.97,0),(0,.89,0)]],26,warp=crinkle)
    a.scale.y=u(.72,.86)
    for j in range(2):
        ring('cord',a,'rind',(0,0,h*(.86+j*.017)),r*.217,.0045,14)
    wire('tail',a,'hemp',[(0,-r*.2,h*.87),(.06,-r*.42,h*.844),(.116,-r*.45,h*.77),(.119,-r*.48,h*.64)],.003)


def pail(parent,pos,r,h):
    p=group('water bucket',pos,parent,(0,0,u(-.44,.28)))
    def dent(rad,z,a,j):
        return rad*(1+.015*sin(3*a)+.031*sin(6*a)*sin(z*10)),z+.003*sin(a*2)*z/h
    spin('bucket',p,'zinc iron',Z,[(0,0),(.78*r,0,1),(.8*r,.009),(.82*r,h*.22),(.94*r,h*.76),(r,h,1),(r-.004,h),(.90*r,h*.76,1),(.78*r,h*.22),(.75*r,.009),(0,.009)],30,warp=dent)
    ring('rim',p,'iron',(0,0,h),r,.0054)
    ring('base',p,'iron',(0,0,.01),r*.8,.005)
    for s in [-1,1]:box('ear',p,'zinc',(s*r*.96,0,h*.92),(.009,.036,.058))
    wire('bail',p,'iron',[(r*1.02*cos(j*pi/20),-r*sin(j*pi/20),h*.949-r*.33*sin(j*pi/20)) for j in range(21)],.0048,False,1)
    disc('grip',p,'wood',(0,-r,h*.949-r*.33),.011,.082,(0,pi/2,0))


def brine_crock(p,pos,r,h,i):
    m=('treacle','clay','olive')[i]
    a=group('pickle vat',pos,p,(0,0,u(-.33,.28)))
    spin('earthenware',a,m+' clay pitch',Z,
        [(0,0,1),(.68*r,0,1),(.73*r,.018),(.91*r,.227*h),(r,h*.61),(.967*r,.78*h),(.89*r,h*.853),(.72*r,h*.91),(.718*r,h*.988),(.757*r,h),(.647*r,h),(.631*r,.91*h,2),(.78*r,.72*h,2),(0,.72*h)],36)
    for z in [.51,.58,.632]:
        ring('throwing groove',a,m,(0,0,z*h),r*(.977+.22*(z-.51)),.004,36)
    if i<2:
        disc('pot lid',a,'oak',(.004,.003,h+.009),r*.795,.02,n=32)
        box('batten',a,'elm',(0,0,h+.029),(r*1.355,.048,.023))
    for s in [-1,1]:
        wire('ear',a,m,[(s*r*x,0,h*z) for x,z in [(.8,.846),(1.06,.94),(1.11,.859),(.956,.69)]],.014,False,1)
    scrap_label(a,r+.001,.58*h,h*.178,-.36,'seal',.79)


def tray(p,pos,angle):
    a=group('tin tray',pos,p,(0,0,angle))
    box('base',a,'zinc',(0,0,.003),(.343,.229,.008),.0039)
    for d in [-1,1]:
        box('lip',a,'nickel',(d*.172,0,.016),(.005,.229,.03),.002,(0,d*.147,0))
        box('fold',a,'zinc',(0,d*.114,.016),(.343,.005,.03),.002,(-d*.11,0,0))
    return a


def storage(back,east):
    R.seed(STORAGE_SEED)
    z=FLOOR+.192
    for i,(x,y,r,h) in enumerate([(-1.334,-.342,.173,.32),(-.857,-.383,.147,.36),(.402,-.33,.205,.39)]):
        brine_crock(back,(x,y,z),r,h,i)
    for i,(x,y,r,h) in enumerate([(-.402,-.37,.17,.404),(-.035,-.328,.166,.441),(1.058,-.321,.184,.419),
                                   (1.42,-.361,.141,.347)]):
        supply_sack(back,(x,y,z),r,h,i)
    supply_sack(east,(-3.76,-.376,FLOOR+.208),.158,.364,4)
    pail(east,(-.622,-.563,FLOOR),.167,.322)
    pail(east,(-.955,-.251,FLOOR),.153,.28)
    # Tossed onto the slatted shelf of the elm table
    t=FLOOR+.208
    deep_basket(east,(-1.745,-.386,t+.003),.193,.212,0)
    deep_basket(east,(-3.127,-.344,t+.003),.189,.176,1)
    basket(back,(-1.342,-.436,TOP),.188,.121,dense=True)
    for i in range(2):
        tray(east,(-2.285+.019*i,-.349-.022*i,t+.032*i),-.077+.063*i)
    tray(back,(.94,-.348,TOP),pi/2+RACK_ANGLE)
    folded(back,(-.56,-.254,TOP),0,.112)
    folded(back,(1.554,-.331,TOP),1,-.319,.218)
    folded(east,(-1.873,-.31,B.BENCH_Z),2,-.211,.239)
    crockery_stack(back,(.576,-.356,TOP),5)
    crockery_stack(back,(.715,-.194,TOP),6)


def foot_details(back):
    R.seed(LOW_SEED)
    M['patina']=S._mat(P+'floor oxide','496673',.49,.58,13,.00067,(1.8,2.8,1),'4D3729',var=.56)
    craft.grime(M['patina'],amount=.41,height=.33)
    for j,x in enumerate((-1.61,-.64,.79,1.61)):
        p=group('foot sleeve',(x,-.594,FLOOR),back,(0,0,u(-.022,.022)))
        h=[.08,.094,.131,.096][j]
        p.rotation_euler.z=[.022,-.031,.037,-.025][j]
        box('wet shoe',p,'zinc' if j==1 else 'patina',(0,0,h*.5),(.081,.085,h),.003)
        box('bottom',p,'zinc',(0,0,.011),(.081,.085,.021),.002)
        box('upper lip',p,'iron',(0,0,h),(.083,.087,.009))
        for s in [-1,1]:
            if j==2 and s==1:
                disc('missing screw',p,'pitch',(.024,-.0425,h-.02),.004,.002,FRONT,9)
            else:
                disc('lag',p,'brass' if j==1 else 'nickel',(.024*s,-.045,h-.02),.006,.008,FRONT,6)
                ring('washer',p,'iron',(.024*s,-.045,h-.02),.008,.0016,12,FRONT)
        dabs(p,'rust' if j==2 else 'iron',[(u(-.032,.033),-.0428,u(.017,h-.005),u(.001,.006),u(.0005,.0035)) for i in range(8+j*7)])
        for k in range(2):
            bloom(p,'burn',u(-.02,.02),-.0397-k*.0001,h+.012,.022,.069,.77)
        if j==1:
            for k in range(5):
                wire('lash',p,'rind' if k%2 else 'hemp',[(.04,-.038,h+.014+.004*k),(-.038,-.039,h+.021+.004*k),
                     (-.041,.041,h+.016+.004*k),(.037,.041,h+.018+.004*k)],.00236,True,1)
        trails(p,'grease',[(.024,-.043,h-.021,.043,.009,3),(-.023,-.043,h-.021,.067,.008,3)])
        dabs(p,'rind',[(u(-.035,.035),-.0429,u(.021,h-.005),u(.001,.003),u(.001,.004)) for j in range(12)])
        for z in (h+.047,.62):
            disc('mortise',p,'elm',(.008,-.039,z),.011,.004,FRONT,12)
    # Scuffed steel strap wrapping two repaired tenons
    for j,yy in enumerate((0,1.428,-1.428)):
        x,y,z=B.BENCH_POS
        p=group('shoe repair',(x-.29,y+yy,z))
        rise=[.01,-.026,-.04][j]
        box('steel wrap',p,'patina',(0,-.04,.151+rise),(.08,.004,.048))
        box('steel wrap',p,'patina',(-.04,.026,.151+rise),(.004,.13,.048))
        for side in [-1,1]:
            disc('coach',p,'zinc',(.022*side,-.045,.151+rise),.008,.008,FRONT,8)
            disc('washer',p,'brass',(.022*side,-.045,.151+rise),.011,.003,FRONT,16)
            disc('side pin',p,'iron',(-.043,.01+.028*side,.15+rise),.008,.01,(0,pi/2,0),8)
        box('sole',p,'iron',(0,0,.006),(.079,.079,.013))
        dabs(p,'patina',[(u(-.034,.034),-.0397,u(.02,.06),u(.001,.003),u(.001,.0044)) for i in range(12)])
        trails(p,'grease',[(.021,-.0422,.152+rise,.026,.011,3),(-.022,-.0422,.151+rise,.023,.009,3)])


# Worktop dressing
# --------------------------------------------------------------------


def scatter(p,pos,n):
    # Papery crescents. small contact debris around places being used
    x,y,z=pos
    groups={key:([],[]) for key in ['reed','rust','celery','print','rind']}
    for i in range(n):
        m=pick(list(groups))
        v,f=groups[m]
        a=u(-pi,pi)
        xx=x+u(-.102,.096)
        yy=y+u(-.083,.079)
        bend=u(-.7,.83)
        l=u(.004,.018)
        w=u(.002,.0075)
        for j in range(5):
            s=j/4
            k=len(v)
            for sign in (-1,1):
                side=sign*w*(.3+.74*sin(s*pi))+bend*sin(s*pi)*l
                v.append((xx+s*l*cos(a)-side*sin(a),yy+side*cos(a)+s*l*sin(a),z+.0006+.002*s*s+.001*(sign+1)*sin(pi*s)))
            if j:f.append((k-2,k,k+1,k-1))
    for m,(v,f) in groups.items():
        if f:sheet(mesh('husk confetti',p,m,v,f,True),.00048)


def seasonings(p,pos):
    a=group('chilli dish',pos,p,(0,0,-.3))
    spin('fluted bowl',a,'pitcher cobalt china',Z,[(0,0),(.045,0),(.055,.008),
         (.081,.028,1),(.088,.037,2),(.091,.043,2),(.085,.041,2),(.076,.029,2),(.052,.012,2),(0,.01)],32)
    # dried whole chilies, wrinkled dark red with contrasting yellow stalks
    for j in range(CHILLIES):
        d=tau*j/CHILLIES
        m=pick(['seal','rust','rust','umber'])
        f=sqrt(j/CHILLIES)
        x=f*.051*cos(d)
        y=f*.051*sin(d)
        z=.022+u(0,.031)*(1-f)+.009*f
        phi=d+pi*.46+u(-.46,.36)
        def tip(r,z,a,k):return (r*(1+.06*sin(4*a+z*72)+.07*cos(6*a)),z)
        ob=spin('dried pod',a,m+' oliveLeaf',(x,y,z),
            [(0,-.037),(.005,-.024),(.009,.006),(.011,.024),(.007,.031,1),(.004,.034,1),(.002,.042,1),(0,.045)],9,(0,u(.9,1.82),phi),tip)
        for v in ob.data.vertices:
            v.co.y+=.011*(v.co.z/.039)**2
    wire('scoop handle',a,'rind',[(0,0,.025),(.041,-.015,.045),(.129,-.033,.12)],.005)


def holder(p,pos,m,side=1):
    a=group('cutlery drainer',pos,p,(0,0,u(-.3,.45)))
    spin('cylinder',a,m+' iron zinc',Z,[(0,0,1),(.061,0),(.063,.004),(.061,.009),(.061,.138,2),(.064,.139,2),
         (.064,.144,2),(.059,.143),(.058,.141),(.058,.013),(0,.012)],32)
    ring('toe',a,'zinc',(0,0,.012),.061,.002)
    rng=[]
    for k in range(12):
        t=k*tau/12
        rng.append([(.0615*cos(t),.0615*sin(t),h) for h in (.025,.054)])
    strands('slots',a,'pitch',rng,.003)
    # packed low ends flare at different heights. keep tips within local work area
    for j in range(STICKS):
        t=j*2.4
        r=.042*sqrt((j+1)/STICKS)
        h=u(.223,.34)
        v=Vector((r*cos(t),r*sin(t),0))
        ob=box('long chopstick',a,pick(['rind','honey','reed','wood']),v+Vector((0,0,h/2+.016)),(.006,.006,h),.0007,
            (-v.y*6,v.x*6+side*.042,t))
    for s in [-1,1]:
        wire('spoon shaft',a,'nickel',[(.025*s,.014,.03),(.032*s,.012,.145),(.072*s,.023,.251)],.0044,False,1)
        ob=spin('spoon bowl',a,'nickel',(.08*s,.024,.278),[(0,-.015),(.016,-.012),(.024,0),(.022,.001),(.014,-.01),(0,-.013)],18,(1.5,.27*s,u(-.55,.44)))
        ob.scale.y=1.54


def kettle(p,pos,yaw=0):
    a=group('tea kettle',pos,p,(0,0,yaw))
    # short gooseneck, domed lid and a wire bail with a charred grip
    spin('kettle',a,'zinc nickel iron',Z,[(0,.008,2),(.099,0,2),(.11,.003),(.12,.024),(.129,.055),
        (.127,.098),(.122,.123),(.114,.139),(.097,.154),(.079,.158,1),(.074,.169,1),(.072,.17,2),(0,.17)],36)
    spin('cover',a,'nickel wood',(0,0,.169),[(0,0),(.079,0),(.08,.006),(.073,.007),(.046,.016),(.02,.018,1),(.012,.028,1),
                      (.022,.032,1),(.022,.043,1),(.015,.045,1),(0,.045)],28)
    for sign in [-1,1]:
        box('pivot plate',a,'iron',(sign*.099,0,.151),(.018,.032,.044))
        disc('stud',a,'brass',(sign*.099,-.015,.157),.008,.021,FRONT)
    line=[(.103*cos(t*pi/18),-.023-.013*sin(t*pi/18),.159+.134*sin(t*pi/18)) for t in range(19)]
    wire('kettle handle',a,'iron',line,.006,False,1)
    wire('insulator',a,'wood',line[6:13],.012,False,2)
    # loft a flaring lip onto a tapered spout
    path=[(-.098,.065,.041),(-.129,.074,.035),(-.159,.094,.027),(-.171,.117,.023),(-.182,.154,.017),(-.193,.172,.017),(-.205,.186,.023)]
    v=[];f=[]
    for j,(x,z,r) in enumerate(path):
        a0=path[max(0,j-1)]
        a1=path[min(len(path)-1,j+1)]
        ang=math.atan2(a1[1]-a0[1],a1[0]-a0[0])
        for i in range(18):
            t=i*tau/18
            k=len(v)
            v.append((x-r*sin(t)*sin(ang),r*cos(t),z+r*sin(t)*cos(ang)))
            l=k+1 if i<17 else k-17
            if j:f.append((k-18,l-18,l,k))
    sheet(mesh('beak',a,'nickel',v,f,True),.002)
    f=[tuple(range(len(v)-36,len(v)-18))]
    mesh('spout well',a,'pitch',v,f)
    for z in [.053,.059]:
        ring('spun seam',a,'nickel',(0,0,z),.129,.0024,36)


def peel_clusters(p,pos,r):
    # small pink shallot skins collected in the bottom of a sieve
    mats=['rust','clay','print','ochre','linen']
    for j in range(SHALLOTS):
        d=tau*j*.382
        dist=sqrt((j+.4)/SHALLOTS)
        x=dist*r*cos(d)
        y=dist*r*sin(d)
        z=.025+.038*dist**2+(.023 if j%5==0 else 0)
        ob=spin('shallot',p,pick(mats)+' hemp',(pos[0]+x,pos[1]+y,pos[2]+z),[(0,-.026),
            (.014,-.019),(.021,-.009),(.019,.006),(.009,.024,1),(.005,.036,1),(0,.041)],9,(u(-.9,1.2),u(-.95,.63),d))
        ob.scale.x=u(.78,1.13)


def worktops(back,east):
    R.seed(LOOSE_SEED)
    kettle(back,(1.295,-.355,TOP),.34)
    holder(back,(-.55,-.448,TOP),'bottle')
    holder(east,(-1.532,-.56,B.BENCH_Z),'zinc',-1)
    seasonings(east,(-1.316,-.401,B.BENCH_Z))
    for i,(x,y) in enumerate([(-.927,-.443),(-.834,-.476),(-.99,-.256)]):
        jar(back,(x,y,TOP),'flask',i+404)
    jar(back,(-1.067,-.483,TOP),'open',3)
    jar(east,(-1.609,-.188,B.BENCH_Z),'jar',101)
    jar(east,(-1.493,-.141,B.BENCH_Z),'tin',102)
    jar(east,(-2.882,-.114,B.BENCH_Z),'flask',103)
    peel_clusters(back,(-1.342,-.436,TOP),.128)
    for x,y,n in RIND_FLAKES:scatter(back,(x,y,TOP),n)
    for x,y,n in PEELS:scatter(east,(x,y,B.BENCH_Z),n)


# Objects in the narrow openings between the steam, cupboard and pass.
# Work in shelf coordinates for the rear, world coordinates for the prep table.
def blossom(p,r,z,scale,m,twig,heading):
    # Fired decoration wrapped round the cylinder, with imperfect registration.
    def pt(x,h,off=0):
        a=x*scale/r+heading
        return ((r+off)*sin(a),-(r+off)*cos(a),z+h*scale)
    lines=[[(.65,-.42),(.39,-.28),(.18,-.22),(-.08,.12),(-.35,.19),(-.61,.43)],
           [(.24,-.28),(.08,-.21),(-.38,-.28),(-.58,-.17)],
           [(.18,-.22),(.34,.07),(.25,.25),(.38,.41)]]
    strands('painted branch',p,twig,[[pt(x,h) for x,h in row] for row in lines],scale*.024,1)
    v=[];f=[]
    for x,h,d in [(-.43,.26,.19),(-.1,.10,.097),(.29,.21,.169),(-.38,-.24,.116),(.54,-.34,.077),(-.62,.42,.08)]:
        for i in range(5):
            a=i*tau/5+x
            k=len(v)
            for j in range(9):
                b=j*tau/9
                u1=(.66+.56*sin(b))*d
                v1=.48*cos(b)*d
                v.append(pt(x+u1*cos(a)-v1*sin(a),h+u1*sin(a)+v1*cos(a),.0007))
            f.append(tuple(range(k,k+9)))
    sheet(mesh('plum transfer',p,m,v,f,True),.00026)


def tea_mug(parent,pos,turn,colour,edge,pattern,hang=False):
    a=group('enamel mug',pos,parent,turn)
    spin('drawn steel cup',a,colour+' '+edge+' enamel',Z,[(0,.002),(.036,0),(.042,.003),(.045,.009),
         (.045,.089,1),(.047,.09,1),(.048,.094,1),(.044,.096,1),(.043,.093,2),(.042,.011,2),(.036,.006,2),(0,.006)],32)
    ring('painted stripe',a,edge,(0,0,.018),.045,.00175)
    curved('folded handle',a,colour,[(.043,0,.078),(.067,0,.081),(.078,0,.073),
           (.077,0,.044),(.066,0,.03),(.044,0,.022)],.0062)
    blossom(a,.0455,.052,.048,pattern,'bottle',.04)
    for t in (-1.81,-.71,.39,1.43):
        wire('rim fleck',a,'iron',[(.0473*sin(t+i*.05),-.0473*cos(t+i*.05),.093+.001*cos(i)) for i in range(4)],.00155)
    if not hang:
        disc('tea',a,'soy',(0,0,.065),.042,.002)
        spoon=group('teaspoon',(.005,0,.02),a,(.17,.42,.18))
        box('spoon stem',spoon,'nickel',(0,0,.073),(.009,.003,.138),.0013)
        box('spoon tip',spoon,'nickel',(0,0,.14),(.014,.004,.035),.0018)
    return a


def wash_rail(back):
    # Hook ends fold up beyond the handles. Pick up an isolated strip of side light.
    p=group('peg strip',(.304,-.076,1.396),back,(0,.023,0))
    box('scrub rail',p,'bottle',(.017,0,0),(.355,.017,.027),.003)
    for i,x in enumerate([-.133,.027,.167]):
        disc('strip fixing',p,'brass',(x,-.01,0),.005,.006,FRONT,10)
        box('slot',p,'rubber',(x,-.0131,0),(.006,.001,.0017),.0003,(0,u(-1,1),0))
    for x,L in [(-.073,.094),(.109,.054)]:
        curved('bent hook',p,'nickel',[(x,0,0),(x,-L+.014,-.016),(x,-L,-.01),(x,-L-.004,.01)],.0047)
    a=group('cup at peg',(-.073,-.078,-.02),p)
    draft(a,1,.136,.077,1.208,lag=7,damping=.31)
    draft(a,2,.17,.133,4.89,lag=7,damping=.45)
    tea_mug(a,(.065,.030,-.063),(0,-1.77,.44),'enamel','cobalt','seal',True)
    b=group('wok scrub',(.109,-.042,-.019),p,(0,-.093,.25))
    draft(b,1,.172,.128,2.9,lag=7,damping=.39)
    wire('hanging loop',b,'hemp',[(-.018,0,-.056),(-.007,0,-.004),(0,0,.009),(.006,0,.009),(.013,0,-.051)],.0026,True)
    for j,m in enumerate(['rind','honey','reed','flax']):
        sticks=[]
        for k in range(24):
            t=(4*k+j)*2.4
            r=.025*sqrt((4*k+j+1)/96)
            h=u(.237,.271)
            sticks.append([(r*w*cos(t)+.003*sin(t*3)*w,r*w*sin(t),-z)
                          for w,z in [(1.22,u(.038,.058)),(.89,.077),(.88,.138),(1.12,.18),(u(1.35,2.31),h)]])
        strands('split bamboo',b,m,sticks,.00265)
    for j in range(7):
        ring('brush binding',b,'rust' if j in (0,1,6) else 'hemp',(0,0,-.071-.004*j-(.041 if j>3 else 0)),.025,.003,16)
    # Slipped side of an old cloth soaking in the blue basin.
    basin_rag(back)
    # Put a worn scoop on the drainboard, its mouth towards the wall.
    a=group('scoop',(.334,-.272,TOP),back,(0,0,-.41))
    spin('inverted dipper',a,'zinc iron',Z,[(.08,0,1),(.081,.005),(.075,.01),(.068,.068),
        (.059,.074),(.053,.075,1),(.051,.073),(0,.073)],27)
    ring('ridge',a,'nickel',(0,0,.057),.07,.0028)
    box('dipper handle',a,'oak',(.113,0,.045),(.105,.032,.021),.004,(0,-.13,0))
    for x in [.086,.138]: disc('dipper rivet',a,'brass',(x,0,.056+(x-.113)*.13),.005,.004,n=9)
    # Rivets and old white oxide around the throttling wheel.
    dabs(back,'grout',[(u(-.11,.08),-.068,u(1.014,1.24),u(.001,.0045),u(.002,.005)) for _ in range(32)])
    for x,z in [(-.24,1.235),(-.004,1.223),(.433,1.37)]:
        trails(back,'grease',[(x,-.0687,z,.197,.024,5)])
    for x in [.091,.124,.27,.289,.452]:
        bloom(back,'scald',x,-.0664,1.289,.023,u(.04,.115),.72)


def basin_rag(back):
    p=group('wrung cloth',(SINK_X,-.37,TOP),back,(0,0,-.792))
    profile=[(.088,.108),(.136,.107),(.182,.122),(.214,.161),(.226,.177),(.237,.183),(.249,.182),
             (.257,.173),(.256,.161),(.246,.135),(.243,.117),(.241,.099),(.235,.077),(.234,.049),(.229,.036)]
    v=[];f=[];idx=[]
    for j,(r,z) in enumerate(profile):
        for k in range(26):
            s=k/12.5-1
            t=j/14
            corr=.007*sin(9*s+4*t)+.004*sin(18*s+t*3)+.003*cos(7*s-t*7)
            phi=s*.302+.037*sin(5*t)+.059*t
            d=r+.002+min(0.9,abs(t-.4)*2.3)*corr
            v.append((d*sin(phi),-d*cos(phi),z+abs(corr)+(.012*s+.013*sin(5*s))*t**6))
            q=len(v)-1
            if j and k:
                f.append((q-27,q-26,q,q-1))
                idx.append(1 if k in (3,5,23) or j in (11,13) else 2 if k==4 else 0)
    o=sheet(mesh('wet scrub cloth',p,'linen',v,f,True),.003)
    o.data.materials.append(M['calico'])
    o.data.materials.append(M['seal'])
    o.data.polygons.foreach_set('material_index',idx)
    strands('short fringe',p,'flax',[[pt,(pt[0]+u(-.004,.003),pt[1]-.002,pt[2]-u(.004,.015))] for pt in v[-26:]],.00097)
    for s in [1,-1]:
        wire('enamel line',p,'bottle',[(.229*sin(t*.063),-.229*cos(t*.063),.149+s*.003) for t in range(101)],.00144)


def bench_tea():
    # A pressed tea caddy. Tiny folded seam, brass thumb loop, old printed enamel.
    a=group('tea caddy',(1.186,3.236,B.BENCH_Z),None,(0,0,-.342))
    spin('lacquer',a,'seal brass iron',Z,[(0,0,2),(.073,0,2),(.074,.005,1),(.071,.008),(.071,.169,2),
         (.073,.172,1),(.073,.176,2),(.071,.177),(.072,.179),(.072,.194,1),(.07,.197,1),(.062,.197),(.062,.194),(0,.194)],32)
    for h in [.018,.024,.153,.16,.187]:
        ring('gilt rule',a,'ochre' if h<.18 else 'nickel',(0,0,h),.0715,.0019)
    ring('finger loop',a,'brass',(0,0,.203),.018,.0033,18,(1.09,0,0))
    for x in [-.014,.014]:
        box('staple',a,'brass',(x,0,.2),(.009,.009,.011),.0014)
    blossom(a,.0715,.089,.093,'print','soy',.007)
    scrap_label(a,.072,.089,.073,1.98,'ochre',.72)
    leak(a,.072,.175,.089,-1.125)
    # A mug of tea going cold away from the serving bowls.
    tea_mug(None,(1.195,2.167,B.BENCH_Z),(0,0,-.75),'pool','iron','china')
    # Recently counted change and a detached cap.
    loose=group('small change')
    for j,(x,y) in enumerate([(1.143,2.337),(1.166,2.349),(1.158,2.328),(1.181,2.308)]):
        z=B.BENCH_Z+.0013+(.002 if j==2 else 0)
        disc('coin',loose,'brass' if j==3 else 'nickel',(x,y,z),.012,.002,n=20)
        ring('rim',loose,'iron',(x,y,z+.001),.011,.00072,18)
    spin('orphan cap',loose,'seal nickel',(1.138,3.104,B.BENCH_Z),[(0,0),(.019,0),(.021,.003),
         (.021,.015,1),(.019,.015,1),(.018,.003,1),(0,.003)],20)
    # rag hangs into the light just beyond the drawer pull
    p=group('bench edge',(1.08,2.732,B.BENCH_Z),rot=(0,0,-pi/2))
    v=[];f=[];idx=[]
    profile=[(.228,.004),(.189,.006),(.152,.005),(.135,.003),(.081,.005),(.048,.004),(.025,.007),
             (.01,.007),(-.004,.003),(-.008,-.007),(-.007,-.024),(-.009,-.051),(-.016,-.077),(-.021,-.096),
             (-.032,-.124),(-.037,-.144),(-.034,-.151),(-.034,-.16),(-.035,-.169),(-.033,-.19)]
    for j,(y,z) in enumerate(profile):
        t=j/(len(profile)-1)
        for k in range(29):
            s=k/14-1
            wave=.009*sin(s*13+t*6)+.005*cos(9*s-2*t)+.004*cos(s*21-3*t)
            x=.086*s+.036*t-.009*cos(8*t+s)
            v.append((x,y+wave*t*t-.009*s,z+abs(wave)*.71+(.013*s+.008*sin(s*5))*t**4))
            q=len(v)-1
            if j and k:
                f.append((q-30,q-29,q,q-1))
                idx.append(1 if j in (15,17,18) or k in (3,25) else 2 if k in (5,23) else 0)
    o=sheet(mesh('bench rag',p,'indigo',v,f,True),.0035)
    o.data.materials.append(M['calico']);o.data.materials.append(M['rust'])
    o.data.polygons.foreach_set('material_index',idx)
    o.shape_key_add(name='Basis')
    key=o.shape_key_add(name='drag')
    for i,vert in enumerate(key.data):
        weight=max(0,(i//29-10)/9)**1.6
        vert.co.y-=weight*(.022+.009*sin(i%29*.49))
        vert.co.x+=weight*.012
    for frame in range(-4,132,4):
        key.value=.38+.24*sin(.16*frame+2.3)+.17*cos(.29*frame)
        key.keyframe_insert('value',frame=frame)
    scatter(p,(.205,.133,.001),13)
    for h in [-.049,-.011]:
        dabs(p,'elm',[(u(-1.21,.87),-.0006,u(h-.005,h+.005),u(.002,.027),u(.0006,.0031)) for j in range(65)])
    for x in [-.697,-.121,.55,.771]:
        trails(p,'grease',[(x,-.0011,-.004,.052,.049,6)])


def rinsing_tub(g):
    # Old, flaked blue enamel pan pushed under the drain to catch the slow leak.
    p=group('floor pan',(-.18,4.754,FLOOR),g,(0,0,-.249))
    def buckle(r,z,a,j):
        return (r+.0032*sin(a*3+.6)*z/.122,z+.0024*cos(4*a)*z/.122)
    spin('chipped pan',p,'slateblue patina iron',Z,[(0,.003),(.127,0),(.134,.001,2),(.136,.006),
        (.138,.012),(.157,.02),(.174,.038),(.198,.104,2),(.208,.109,2),(.209,.114,1),
        (.205,.117,1),(.195,.111),(.17,.039),(.146,.019),(0,.013)],48,warp=buckle)
    for j in [0,1]:
        wire('rim pinstripe',p,'pool' if j else 'iron',[((.188+.003*cos(a*3)+.002*j)*cos(a),
             (.188+.003*cos(a*3)+.002*j)*sin(a),.073+.006*j+.002*cos(4*a))
             for a in [k*tau/54 for k in range(54)]],.00165,True)
    for s in [-1,1]:
        wire('ear',p,'patina',[(s*.19,-.057,.089),(s*.222,-.047,.09),(s*.226,-.042,.096),
                (s*.226,.04,.096),(s*.213,.05,.09),(s*.19,.051,.088)],.006,False,1)
    chips=[]
    for j in range(17):
        a=u(-2.98,-.1)
        rr=.208+.0032*sin(a*3+.6)
        chips.append([(rr*cos(a+.009*i),rr*sin(a+.009*i),.113+.0024*cos(a*4)+u(-.001,.001)) for i in range(R.randint(3,10))])
    strands('missing glaze',p,'rust',chips,.0029)
    disc('dirty water',p,'puddle',(0,0,.074),.184,.004,n=38)
    # Seaweed-coloured jute mop fringe over the near left rim.
    filaments=[[],[],[]]
    for i in range(52):
        phi=-.382+u(-.26,.28)
        depth=u(.003,.016)
        phase=u(-pi,pi)
        h=u(.012,.053)
        filaments[i%3].append([((r+depth)*sin(phi+(.009+.007*j)*cos(j*.82+phase)), -(r+depth)*cos(phi+(.009+.007*j)*cos(j*.82+phase)),z+depth*.59)
            for j,(r,z) in enumerate([(.103,.066),(.157,.096),(.186,.118),(.2,.118),(.211,.112),(.214,.092),
                                       (.213,.077),(.209,.055),(.203,h)])])
    for k,m in enumerate(['indigo','flax','linen']):
        strands('grey cotton mop',p,m,filaments[k],.00363,1)
    # Wet splash at floor level, a remnant drop on the underside of the first slat.
    a=group('seep',(-.08,4.786,.196),g)
    drop=spin('seep drop',a,'rinseGlass',Z,[(0,-.007),(.005,-.003),(.005,.001),(.003,.007),(0,.013)],10)
    for f,h,s in [(2,.079,.53),(18,.078,.77),(23,.076,.96),(24,.069,1.1),(25,.047,1.3),
                  (26,.009,1.53),(27,-.025,.01),(28,.082,.01),(64,.079,.53)]:
        drop.location.z=h
        drop.scale=(min(1,s*2),)*2+(s,)
        drop.keyframe_insert('location',index=2,frame=f)
        drop.keyframe_insert('scale',frame=f)
    for fc in drop.animation_data.action.fcurves:fc.modifiers.new('CYCLES')
    for i in range(2):
        o=ring('ripple',a,'puddle',(0,0,0),.054,.0023,32)
        for f,w,z in [(26,.02,.001),(29,.31,.7),(39,1,.001),(40,.01,.001),(88,.02,.001)]:
            o.scale=(w,w,z)
            o.keyframe_insert('scale',frame=f+i*2)
        for fc in o.animation_data.action.fcurves:fc.modifiers.new('CYCLES')


def crate(g):
    # Return bottles kept together in an old open slat crate. Clear of the walkway.
    p=group('returns',(.489,4.443,FLOOR),g,(0,0,-.166))
    box('bed',p,'wood',(0,0,.013),(.342,.229,.022),.004)
    for s in [-1,1]:
        for x in [-.157,.157]:
            box('end grain',p,'wood',(x,s*.098,.086),(.028,.027,.17),.0025)
            for k in (0,1):
                disc('tack',p,'zinc' if x>0 else 'iron',(x,s*.128,.05+.08*k),.004,.006,FRONT,8)
        for k in (0,1):
            box('ends',p,'elm',(.178*s,0,.046+.079*k),(.016,.239,.052),.0026,(.018*s,0,0))
            box('slats',p,'river' if k else 'oak',(0,.119*s,.049+k*.078),
                (.344,.014,.053),.0027,(0,.02*s if k else -.012,0))
    for j in range(2):
        dabs(p,'rind' if j else 'wood',[(u(-.164,.16),-.1265,.104+.041*j+u(-.003,.004),
             u(.001,.009),u(.00065,.004)) for k in range(28)])
    trails(p,'grease',[(.153,-.1266,.148,.047,.021,4),(-.12,-.1269,.144,.043,.032,5)])
    for i in range(5):
        x=[-.113,-.036,.049,.113,-.068][i]
        y=[-.043,-.058,-.031,.033,.044][i]
        q=group('empties',(x,y,.026),p,(.039,u(-.09,.035),u(-1.1,.78)))
        h=[.213,.182,.224,.197,.166][i]
        spin('pressed bottle',q,['olive','treacle','bottle','olive','soy'][i],Z,
             [(0,0),(.033,0),(.037,.007),(.037,h*.64),(.034,h*.71),(.018,h*.79),
              (.013,h-.022),(.016,h-.012),(.016,h),(.011,h),(.009,h-.023),(0,h-.023)],16)
        if i!=1:
            scrap_label(q,.037,.087,.061,-.12,['linen','hemp','indigo','seal','print'][i],2.98)
        if i in [1,4]:disc('plug',q,'wood',(0,0,h-.002),.012,.023,n=10)
    # Strap across a split and irregular scraped lower board.
    box('mending plate',p,'patina',(.124,-.127,.048),(.061,.003,.041),.0013,(0,.05,0))
    for xx in [.105,.14]:
        disc('rivet',p,'zinc',(xx,-.13,.049),.0036,.004,FRONT,9)
    wire('split',p,'pitch',[(x,-.1264,.046+u(-.002,.002)) for x in [.171,.163,.134,.091,.061,.042]],.00091)
    for m in ['wood','rind','iron']:
        dabs(p,m,[(u(-.164,.16),u(-.12638,-.12612),u(.024,.069),u(.001,.01),u(.0003,.0014)) for j in range(23)])
    # Loose end of the old packing string.
    a=group('twine tag',(-.12,-.131,.145),p)
    curved('sisal',a,'flax',[(0,.017,.003),(0,0,.006),(.002,-.014,-.015),(.014,-.02,-.05),
            (.007,-.027,-.073),(.022,-.034,-.108)],.0027)
    strands('unravel',a,'hemp',[[ (.022,-.034,-.108),(.022+u(-.007,.007),-.035,-.122),(.023+u(-.01,.014),-.038,u(-.136,-.127))] for i in range(7)],.00076)
    draft(a,1,.103,.154,1.2,damping=.3)


def worn_floor(g):
    R.seed(22675)
    for key,h,rough,metal in [('puddle','393C3B',.137,.07),('river','526C68',.66,.03),
                             ('slateblue','4F6773',.33,.21),('slip','383534',.6,0)]:
        M[key]=S._mat(P+key,h,rough,metal,56,.000083 if key=='puddle' else .000473,
                    wear='473328' if key!='puddle' else None,var=.33)
    crate(g)
    rinsing_tub(g)
    # A turned over crock, lid and corks off the side of the crate.
    p=group('spares',(.171,4.597,FLOOR),g,(0,0,-.062))
    a=jar(p,(-.012,-.067,.001),'fallen',112)
    a.rotation_euler.z=.55
    next(ob for ob in a.children if ob.name.startswith(P+'stoneware')).data.materials[0]=M['river']
    a.rotation_euler.x+=.085
    a.location.z+=.003
    disc('dropped lid',p,'patina',(.078,-.181,.006),.044,.011,n=26)
    ring('edge',p,'zinc',(.078,-.181,.013),.042,.002,22)
    for i,(x,y) in enumerate([(.013,-.214),(.071,-.083),(-.079,-.261)]):
        disc('cork',p,'flax' if i else 'rind',(x,y,.012),.012,.029,(pi/2,0,1.7*i),11)
    # Short pail for ash tucked beneath the western edge.
    pail(g,(-.905,4.551,FLOOR),.134,.19)
    # A low dark stack of bamboo hoops to the right of the crate
    a=group('sieve rims',(.977,4.685,FLOOR),g,(0,0,-.247))
    for i in range(3):
        b=group('cane hoop',(.008*sin(i*4),-.019*i,i*.045),a,(.02*i,-.019*i,.722*i))
        spin('bent wood',b,'wood rind',Z,[(.116,0),(.124,0),(.124,.004),(.125,.041,1),
            (.125,.044),(.119,.045),(.118,0)],28)
        for dz in [.006,.038]:
            ring('rim',b,'hemp',(0,0,dz),.125,.00245,30)
        for t in [-1.02,-.931,-.899,.851,.897,.925]:
            wire('splice',b,'river',[(r*sin(t),-r*cos(t),z) for r,z in [(.117,.009),(.117,.044),(.126,.045),(.127,.008),(.117,.006)]],.0019)
    # Contact stains between each foot and its surroundings.
    l=group('floorshadow',(0,0,FLOOR+.00045),g,(-pi/2,0,0))
    for j,(x,y) in enumerate([(-.64,4.706),(.79,4.706),(1.15,4.128),(-.18,4.71),(.51,4.48),(.97,4.57),(-.905,4.55)]):
        bloom(l,'burn',x,-.00009*j,y,.185 if j<3 else .28,.16,.95,u(-.41,.45))
        bloom(l,'grease',x-.023,-.00012*j-.00004,y,.095,.089,.79)
    for j,(x,y,rx,ry) in enumerate([(-.449,4.57,.147,.073),(.834,4.353,.103,.069),(-.08,4.387,.072,.04)]):
        n=57
        v=[(x,y,FLOOR+.0013)]
        f=[]
        for k in range(n):
            t=k*tau/n
            r=1+.18*sin(5*t+j)+.104*sin(9*t+.032)+u(-.07,.058)
            v.append((x+rx*r*cos(t),y+ry*r*sin(t),FLOOR+.00131))
            f.append((0,k+1,1+(k+1)%n))
        mesh('water underfoot',g,'puddle',v,f,True)
        dabs(g,'puddle',[(x+u(-1.5,1.5)*rx,y+u(-1.8,1.8)*ry,FLOOR+.0014,u(.002,.011),u(.003,.008)) for _ in range(22)],True)
    # Dirt sweeps gather along the edges, a broken piece of binding remains.
    for x,y in [(.717,4.331),(-.54,4.382),(1.043,4.194),(-.765,4.15)]:
        scatter(g,(x,y,FLOOR+.00005),12)
        for m in ['slip','iron']:
            dabs(g,m,[(x+u(-.17,.17),y+u(-.092,.119),FLOOR+.00065,u(.001,.005),u(.001,.005)) for i in range(32)],True)
    for x,y,rot in [(.638,4.222,-.35),(-.812,4.302,1.203)]:
        p=group('lash tail',(x,y,FLOOR+.002),g,(0,0,rot))
        curved('binding',p,'rind',[(-.081,0,0),(-.046,.009,.001),(-.029,-.021,0),(.021,-.012,.004),
            (.028,.009,.006),(-.015,.026,.002),(-.04,-.007,.006),(-.056,-.056,.001)],.00184)


# Household accounting tools at the washstand, with a thinner duplicate
# of the hand-written order folded under each old bill.
def tally_frame(back):
    p=group('suanpan',(1.164,-.033,1.76),back,(0,.106,0))
    for s in (-1,1):
        box('rosewood frame',p,'treacle',(s*.079,0,0),(.012,.025,.311),.0021)
        box('crossbar',p,'wood',(0,0,.162*s),(.17,.026,.014),.002)
        for sign in (-1,1):
            box('brass shoe',p,'brass',(s*.075,-.0132,sign*.157),(.019,.002,.022),.001)
            disc('pin',p,'iron',(s*.075,-.015,sign*.158),.003,.003,FRONT,8)
    box('reckoning bar',p,'oak',(-.026,0,0),(.009,.024,.316),.0025)
    rods=[]; beads=[[],[],[]]
    for j in range(13):
        z=(j-6)*.0237
        rods.append([(-.076,0,z),(.076,0,z)])
        for i in range(7):
            x=(-.065+i*.014 if i<2 else -.011+(i-2)*.014)
            if i<2:x+=.012 if j%3==1 else 0
            elif i-2>(j*7)%5:x+=.021
            x+=u(-.00073,.00073)
            beads[pick([0,0,0,1,1,1,1,2])].append([(x,.00565*cos(k*tau/9),z+.00565*sin(k*tau/9)) for k in range(9)])
    strands('skewers',p,'reed',rods,.00184)
    for m,lines in zip(['rind','oak','ochre'],beads):strands('counting beads',p,m,lines,.00586,1,True)
    wire('handle',p,'hemp',[(-.066,0,.164),(-.018,.009,.216),(-.024,.017,.219),(.057,0,.164)],.003)
    disc('peg',p,'iron',(-.021,.017,.214),.005,.037,FRONT,8)


def little_can(p,x,y,z,r,h,i):
    a=group('tin of tea',(x,y,z),p,(0,0,u(-.84,.17)))
    m=['river','ochre','seal','pool'][i%4]
    spin('cannister',a,m+' iron nickel',Z,[(0,0,1),(r,0,2),(r,.006),(r-.002,.008),(r-.002,h-.009,1),
         (r,h-.007,2),(r,h-.003),(r-.004,h),(0,h)],17)
    scrap_label(a,r-.001,h*.51,h*.44,.23,'seal' if i==3 else 'print',2.63)
    if i in (0,2,3):
        leak(a,r,h-.008,h*.68,-.82)
    for j in range(3):
        z0=h*(.381+j*.108)
        wire('faded ink',a,'treacle',[(r*1.024*sin(t),-r*1.024*cos(t),z0+.0017*t)
            for t in [k*.125-.517 for k in range(10-j*2)]],.0014)


def shelf_refill(back,runs):
    R.seed(864)
    tally_frame(back)
    # Two rows of tea and lard cans, unevenly nested with the larger pots
    for j,x,y,z,r,h,i in [(2,-.133,-.186,-.005,.046,.101,1),(1,.39,-.256,-.014,.046,.094,0),
        (1,1.538,-.267,-.005,.039,.11,2),(4,-.565,-.229,-.006,.037,.099,3),
        (3,-.161,-.166,-.011,.042,.117,0),(1,.746,-.257,-.011,.042,.076,3)]:
        little_can(runs[j],x,y,z,r,h,i)
    # One empty bottle resting on its belly, and its paper collar coming loose.
    a=jar(runs[1],(1.185,-.258,.03),'flask',204)
    a.rotation_euler=(0,pi/2+.017,.042)
    a.scale=(.95,.95,.89)
    # Sugar wrapped in paper. Folded packets stacked toward the back.
    for j in range(2):
        parcel(runs[1],(.164+j*.008,-.052,-.014+j*.082),(.168,.083,.08),-.047+.062*j,
               'print' if j else 'linen')
    # Two spoons to the right of the rear bowls
    for i in range(2):
        a=group('boxwood scoop',(-.261,-.246+i*.023,-.001),runs[2],(0,0,.061*i))
        wire('stem',a,'rind',[(0,0,0),(.112,0,-.001),(.124,0,.003)],.005)
        spin('spoon',a,'honey',(-.02,0,.003),[(0,-.006),(.017,-.003),(.019,.006),(.015,.003),(0,-.003)],14).scale.x=1.42
    # Twilled wrapper hanging from a nail below the rack. Dusty paper rasp.
    peg=group('order hook',(.793,-.266,1.406),back)
    disc('spike',peg,'iron',(0,0,0),.005,.065,FRONT,10)
    bills(peg,.113,.149,3)
    # Pan lid beneath ledge, turned out from the wall
    a=group('lid nail',(1.17,-.269,1.411),back,(-.062,-.046,.151))
    disc('nail',a,'zinc',(0,0,.003),.004,.054,FRONT,9)
    b=group('swinging cover',(0,-.018,0),a)
    draft(b,1,.151,-.075,.19,lag=7)
    wire('thong',b,'hemp',[(-.009,0,-.053),(-.008,0,-.003),(0,0,.007),(.009,0,-.001),(.014,0,-.053)],.0024)
    spin('pot cover',b,'patina zinc brass',(0,0,-.115),[(0,-.002),(.089,-.002),(.095,.002,1),
        (.096,.007),(.091,.008),(.089,.012),(.067,.029,2),(.064,.031),(.05,.034),(0,.034)],28,FRONT)
    disc('wood knob',b,'wood',(0,-.048,-.115),.018,.027,FRONT)
    ring('lid line',b,'iron',(0,-.018,-.115),.084,.0021,30,FRONT)
    # Extra turned corks and labels. Keep the curved pour spouts clear.
    for j in (1,2):
        bottles=sorted([ob for ob in runs[j].children if ob.name.startswith(P+'flask') and abs(ob.rotation_euler.y)<1],key=lambda o:o.location.x)
        for k,b in enumerate(bottles):
            h=max(v.co.z for o in b.children if o.name.startswith(P+'sauce') for v in o.data.vertices)
            if (j,k) in [(1,0),(2,2)]:
                spin('paper shroud',b,'seal' if j==1 else 'linen',Z,[(0,h+.012),(.02,h+.012),(.022,h),
                      (.017,h-.019),(.026,h-.044)],24,warp=lambda r,z,t,i:(r+.002*cos(9*t),z+.003*sin(7*t)))
                ring('thread',b,'rind',(0,0,h-.02),.019,.0027,18)
                wire('twist',b,'hemp',[(0,-.018,h-.018),(-.013,-.029,h-.053),(-.006,-.036,h-.073)],.0017)
            if j==2 and k==1:
                disc('whittled cork',b,'reed',(0,0,h+.013),.014,.033,(.11,.09,0),10)
    # Spare ring hooks left in the top beam
    p=group('cup rack',(0,0,0),runs[1])
    for x in [-.077,.251,.589,1.251]:
        ring('hook eye',p,'brass',(x,-.325,-.038),.016,.0027,17,FRONT)
        disc('shaft',p,'iron',(x,-.324,-.024),.005,.015,FRONT,8)


def bills(peg,w,h,count):
    # Spike through a sheaf of curling chits. Ruled lines and old brush marks.
    for j in range(count):
        a=group('tally',(0,-.004-.0025*j,0),peg,(-.025-j*.046,u(-.145,.132),.016*j))
        draft(a,0,h*.64,-.14-j*.032,j*2.4,lag=6.5+j*.5,damping=.34)
        W=w*u(.83,1.12)
        H=h*u(.84,1.15)
        def xy(s,t,d=0):
            return (W*s,H*(-.17*t**4-.015*sin(7*t+s)-.18*t*t*s*s)-d,H*(.062-t+.036*t*t*sin(s*6+j)))
        v=[];f=[]
        for k in range(11):
            for l in range(8):
                q=len(v)
                v.append(xy(l/7-.5,k/10))
                if k and l:f.append((q-9,q-8,q,q-1))
        sheet(mesh('curl',a,['linen','flax','print','calico'][j%4],v,f,True),.00068)
        if j==count-1:
            rules=[[xy(t,b,.001) for t in (-.44,-.27,0,.22,.43)] for b in (.14,.182,.833)]
            rules.extend([[xy(s,k*.087+.186,.001) for k in range(8)] for s in [-.395,.206,.389]])
            strands('printed rule',a,'seal',rules,.00093)
            ink=[]
            for k in range(5):
                for m in range(R.randint(2,4)):
                    s0=-.296+m*.144
                    ink.append([xy(s0+u(-.058,.061),.25+.114*k+u(-.035,.034),.0014) for i in range(7)])
            strands('old ink',a,'wood',ink,.00141)
            ring('ink seal',a,'seal',xy(.217,.718,.0019),.011,.00184,16,(1.27,0,0))
    disc('pin head',peg,'brass',(0,-.016,0),.006,.006,FRONT,12)


def cupboard_pass():
    R.seed(8752)
    def item(stem):
        return next(o for o in C.objects if o.name.startswith(P+stem))
    # The late pages are handled by a wet thumb. Bind the fringe and let
    # one worn corner respond slightly ahead of the rest of the sheet.
    a=item('almanac_day block')
    flap=item('almanac_flap')
    o=item('almanac_loose page')
    o.shape_key_add(name='Basis')
    corner=o.shape_key_add(name='Dog ear')
    for j in range(33):
        t=j/32
        v=corner.data[2*j+1].co
        v.y-=.017*t**3+.003*cos(t*11)
        v.z+=.015*t**5+.002*sin(7*t)
    for f,d in [(1,.11),(11,.28),(17,.03),(23,.92),(28,.63),(31,.97),(38,.07),(42,.38),(48,.01),
              (55,.23),(61,.84),(66,.21),(70,1),(74,.5),(79,.06),(92,.02),(100,.48),(105,.93),(113,.1),(124,.22)]:
        corner.value=d
        corner.keyframe_insert('value',frame=f)
    # Paper edge and staple holes, sparse flecks outside printed region.
    page=o.data.materials[0]
    ramp=next(n for n in page.node_tree.nodes if n.type=='VALTORGB')
    for e in ramp.color_ramp.elements:
        for i,f in enumerate((.946,.875,.738)):e.color[i]*=f
    for s in (-1,1):
        for j in range(5):
            wire('paper edge',a,'print' if j%2 else 'linen',[(s*(.1402+.00027*sin(j+k)),-.014+.0053*j,.15-k*.052)
                  for k in range(7)],.00076)
        ring('binding tear',a,'wood',(s*.115,-.0247,.171),.0067,.00081,15,FRONT)
    bloom(a,'splash',-.121,-.01732,-.111,.023,.046,.66,-.121,15)
    dabs(a,'linen',[(u(-.134,-.113),-.0174,u(-.136,.13),u(.0005,.0018),u(.0006,.002)) for j in range(19)])
    # Supplies and a carpenter's pencil at the cabinet. No lettering.
    p=group('accounts',(1.44,3.36,1.64))
    peg=group('spike',(.19,-.017,.244),p,(0,-.062,0))
    disc('pin',peg,'iron',(0,0,0),.004,.038,FRONT,9)
    bills(peg,.08,.134,4)
    peg=group('pencil nail',(-.182,-.016,.137),p)
    disc('pin',peg,'iron',(0,0,0),.004,.041,FRONT,10)
    a=group('string pencil',(0,-.006,0),peg,(0,-.04,.14))
    draft(a,1,.143,.083,2,lag=5.2,damping=.25)
    wire('loop',a,'hemp',[(0,0,.005),(-.008,0,-.013),(-.012,-.003,-.068),(.003,-.007,-.069),(.006,0,-.011)],.00155,True)
    b=group('pencil',(-.004,-.005,-.049),a,(0,.046,0))
    spin('lead',b,'seal wood pitch',Z,[(0,0),(.0055,0),(.0055,-.112,1),(.0015,-.127,2),(0,-.131)],6)
    for k in range(3):ring('tie',b,'flax',(0,0,-.017-.003*k),.006,.00186,11)
    # Two generations of torn manifests above the calendar.
    paper_stub(p,-.056,.503,.149,.056,.029,'linen')
    paper_stub(p,-.071,.502,.095,.028,-.094,'flax')
    for x in [-.118,-.023]:
        wire('staple',p,'zinc',[(x,-.001,.488),(x,-.008,.488),(x+.014,-.008,.489),(x+.014,-.001,.489)],.00169)
    # Grain splits branch off from nail holes.
    for x,z in [(-.304,.47),(-.255,.297),(.14,.413),(.294,.387),(.255,-.14),(-.208,-.357)]:
        strands('checks',p,'wood',[[(x,-.0017,z),(x+u(-.008,.006),-.0017,z-.024),
             (x+u(-.015,.012),-.0017,z-u(.035,.11))] for k in range(4)],.00104)
    # Receiver pops of light at the tuning scale, a darker speaker behind
    # the mesh and a few bright little scratches at the loudest knob.
    a=item('radio_wireless')
    disc('speaker shadow',a,'pitch',(-.061,-.0586,.09),.063,.00071,FRONT,32)
    for x in [-.138,.03]:
        for z in [.031,.149]:disc('case rivet',a,'brass',(x,-.061,z),.0035,.003,FRONT,10)
    for z in (.039,.066,.094,.122,.143):
        box('grille rib',a,'iron',(-.054,-.0609,z),(.18,.0024,.0036),.00079)
    box('dial pointer',a,'seal',(.1069,-.0604,.126),(.0025,.0007,.051),.00027)
    pack('scale divisions',a,'wood',[((.055+k*.008,-.0603,.143),(.0016,.0008,.006 if k%2 else .012)) for k in range(11)])
    box('frequency rule',a,'treacle',(.094,-.0603,.115),(.082,.0006,.0016),.00024)
    for x,r in [(.064,.012),(.116,.026)]:
        ring('rim',a,'brass',(x,-.075,.056),r*.76,.00133,24,FRONT)
    angles=[k*.169 for k in range(33)]
    strands('milled edge',a,'zinc',[[(.116+.026*cos(t),y,.056+.026*sin(t)) for y in [-.065,-.071]] for t in angles],.00079)
    dabs(a,'oak',[(u(-.146,.141),-.0531,u(.014,.02),u(.00078,.003),u(.00055,.0026)) for k in range(34)])
    # Bent wire clasp on edge of the radio shelf and an old receipt fan below
    for s in [-1,1]:
        box('bracket lip',p,'iron',(s*.267,-.17,-.339),(.031,.005,.024),.002)
        disc('screw',p,'zinc',(s*.267,-.175,-.339),.004,.003,FRONT,9)
    a=group('spike',(-.119,-.169,-.334),p,(0,.103,-.06))
    disc('pin',a,'iron',(0,0,0),.004,.039,FRONT,10)
    bills(a,.082,.134,2)


def patina_pass(back):
    R.seed(187)
    # Deposit on lime behind the running vent. Use several low-frequency
    # shapes and let the darker runs originate at real contact points.
    for j,(x,z,w,h,m,angle) in enumerate([
        (.34,1.899,.535,.506,'grease',-.51),(.084,1.943,.252,.389,'burn',-.24),
        (.56,1.582,.229,.176,'scald',-.27),(.923,2.319,.234,.25,'grease',.2),
        (-.663,2.171,.558,.745,'burn',.55),(-.89,2.786,.66,.33,'burn',.2),
        (.022,2.86,.85,.241,'scald',-.02),(.98,2.818,.661,.217,'grease',-.08),
        (1.116,1.412,.315,.25,'grease',.18)]):
        if j>=3: bloom(back,m,x,-.0034-j*.00021,z,w,h,.36,angle,22)
    for x,z,length,w in [(.64,1.58,.308,.014),(.103,1.601,.171,.021),(.22,1.596,.129,.018),
        (1.05,1.413,.336,.071),(.81,1.412,.296,.024),(-.419,2.4,.294,.09),(.74,2.396,.6,.047)]:
        trails(back,'grease',[(x,-.0058,z,length,w,3)])
    # Black crescent where the enamel has been worn by the cup hook.
    for x,z in [(.197,1.28),(.414,1.172),(-.044,1.118)]:
        bloom(back,'burn',x,-.0696,z,.064,.053,.47,.12,15)
    # Steady working fan. Fine lint accumulates on the lower arc of the cage.
    a=next(ob for ob in C.objects if ob.name==P+'extract')
    rotor=next(ob for ob in a.children if ob.name==P+'four vane rotor')
    for axis in [0,2]:
        for j in range(-6,136,3):
            rotor.rotation_euler[axis]=.015*sin(j*FAN_RATE+axis)
            rotor.keyframe_insert('rotation_euler',index=axis,frame=j)
    for m in ['wood','flax','iron']:
        bits=[]
        for i in range(64):
            t=u(0,tau)
            if m=='flax':t=u(-2.78,-.203)
            k=pick([3,5,6,7,8,8,9])
            r=k*.031
            y=-.105+.03*(k/9)**2
            bits.append([(r*cos(t),y-.001,r*sin(t)),((r+.003)*cos(t+.028),y-.003,(r+.003)*sin(t+.028)),
                         ((r+.001)*cos(t+.05),y-.001,(r+.001)*sin(t+.05)-u(.001,.006))])
        strands('trapped lint',a,m,bits,.00083 if m=='flax' else .00158)
    for ob in list(rotor.children):
        if not ob.name.startswith(P+'twisted paddle'):continue
        v=ob.data.vertices
        lines=[]
        for k in [0,1,7]:
            start=R.randint(3,9)
            lines.append([tuple(v[j*9+k].co+Vector((0,-.0009,0))) for j in range(start,15)])
        strands('vane dust',ob,'iron',lines,.00143)
        strands('edge glint',ob,'nickel',[[tuple(v[j*9+8].co+Vector((0,-.0015,0))) for j in range(7,14)]],.00119)
    # Dark tape on motor cable and terminals against the plaster
    for i in range(5):
        ring('cotton tape',back,'iron' if i%2 else 'indigo',(.692+.0033*i,-.075,1.938-.0009*i),.007,.0028,13,(0,1.02,0))
    for x,z in [(.748,2.804),(.696,2.042)]:
        box('clip',back,'iron',(x,-.047,z),(.045,.025,.017),.002)
        disc('stud',back,'zinc',(x-.013,-.061,z),.004,.005,FRONT,9)


def last_repairs(back):
    # Old packing tally hanging by the left corner of the crate. The bottom
    # points have been torn off. It flutters with the loose sisal knot.
    R.seed(7852)
    p=next(ob for ob in C.objects if ob.name==P+'twine tag')
    a=group('return label',(.005,-.018,-.034),p,(-.149,.21,-.165))
    draft(a,1,.097,-.164,2.78,lag=7,damping=.38)
    draft(a,0,.136,-.126,1.733,lag=7,damping=.44)
    v=[];f=[]
    for j in range(10):
        for i in range(15):
            x=(i/14-.5)*.056*(1 if j else .62)
            t=j/9
            q=len(v)
            v.append((x,-.0015*sin(i*.52+2*t)-.005*t**4,(.006-.088*t)+(u(-.006,.007) if j==9 else 0)))
            if i and j:f.append((q-16,q-15,q,q-1))
    sheet(mesh('torn card',a,'flax',v,f,True),.00083)
    ring('grommet',a,'brass',(0,-.002,-.002),.0036,.0013,13,FRONT)
    wire('tie',a,'hemp',[(0,-.004,-.002),(.001,-.004,.008),(.002,.004,.011),(.001,.006,-.002)],.00123)
    for z in [-.014,-.063]:
        wire('print line',a,'river',[(-.022,-.003,z),(-.012,-.003,z+.0006),(.022,-.003,z+.00078)],.00113)
    for x in [-.014,-.007,0,.007,.014]:
        wire('tally',a,'wood',[(x-.002,-.002,-.036),(x,-.002,-.032),(x+.002,-.003,-.021)],.00136)
    wire('tally',a,'wood',[(-.019,-.003,-.025),(.016,-.003,-.037)],.00113)
    for k in range(8):
        x=u(-.019,.018)
        wire('ink',a,'oak',[(x,-.003,-.046),(x+.004,-.003,-.049),(x-.003,-.003,-.055)],.00111)
    # A long split in the elm where the heavy drawer bears on the near
    # middle leg. Hand-spliced with a pair of nails and improvised lashing.
    p=group('knee repair',(1.15,2.7,.446))
    for sign in [-1,1]:
        wire('check',p,'pitch',[(sign*.009+.002*cos(k*3.81),-.03942,k*.018-.081) for k in range(12)],.00154)
        wire('check edge',p,'rind',[(sign*.009+.002*cos(k*3.81)+.0014,-.03935,k*.018-.081) for k in range(10)],.00052)
    for i in range(8):
        z=.0035*i
        wire('wrapped wire',p,'patina' if i in (2,5,6) else 'iron',[
             (-.038,-.038,z+.001),(-.041,-.034,z+.002),(-.041,.033,z+.004),(-.035,.041,z+.004),
             (.034,.041,z+.004),(.04,.035,z+.003),(.04,-.034,z+.001),(.034,-.04,z),(-.034,-.04,z)],.00184,True,1)
    box('repair strip',p,'river',(-.006,-.041,.014),(.028,.005,.079),.002,(0,-.079,0))
    for z in [-.014,.042]:
        disc('lag',p,'iron',(-.006,-.046,z),.006,.007,FRONT,6)
        ring('washer',p,'zinc',(-.006,-.046,z),.008,.00175,14,FRONT)
    dabs(p,'rind',[(u(-.033,.033),-.03944,u(-.076,.108),u(.00041,.0016),u(.0012,.012)) for j in range(27)])
    for x in [-.029,.013]:
        bloom(p,'burn',x,-.03925,.026,.014,.093,.81)
    # Overlap the soft bamboo ends. The worn bands get their own splinters.
    for index,b in enumerate(o for o in list(C.objects) if o.name.startswith(P+'cane hoop')):
        for m in ['rind','hemp','cane shadow']:
            lines=[]
            for j in range(8):
                a=u(-2.47,-.36)
                h=u(.005,.041)
                width=u(.046,.33)
                lines.append([(.1252*cos(a+width*t/7),.1252*sin(a+width*t/7),h+.0013*sin(t*.78)+.002*t/7) for t in range(8)])
            strands('cane fray',b,m,lines,.00053)
        # Old cloth tape, wrinkled at each folded edge.
        if index!=1:continue
        v=[];f=[]
        for j in range(10):
            t=-2.85+.039*j
            for k,z in enumerate([.003,.009,.028,.041]):
                r=.1276+.00065*sin(j+k*.81)
                q=len(v)
                v.append((r*cos(t),r*sin(t),z+.0018*cos(j+k*.41)))
                if j and k:f.append((q-5,q-1,q,q-4))
        sheet(mesh('cloth repair',b,'flax',v,f,True),.00076)
    # Fine fraying, cloth filaments and pinches of wet silt
    a=next(o for o in C.objects if o.name==P+'floor pan')
    tails=[]
    for j in range(48):
        phi=u(-.632,-.159)
        r=u(.213,.226)
        tails.append([(r*sin(phi+.034*sin(t*.8)), -r*cos(phi+.034*sin(t*.8)),.088-.013*t+u(-.004,.004))
                      for t in range(R.randint(5,7))])
    strands('mop yarn',a,'flax',tails,.00069)
    # Tea speckles across the splashback.
    for x,z in [(-.09,1.04),(.363,1.362),(-.199,1.237)]:
        dabs(back,'ochre',[(x+u(-.033,.031),-.069,u(z-.055,z),u(.0009,.003),u(.001,.005)) for j in range(13)])


# Package entry point
# --------------------------------------------------------------------


def build():
    """One deterministic package. All motion is evaluated by Blender after export."""
    global C,M
    R.seed(SEED)
    with B.package('KITCHEN') as C:
        M={}
        HARDWARE.clear()
        palette()
        fixed()
        provisions()
        cane_materials()
        deposits()
        fan()
        back=counter()
        east=group("east wall",(EAST,0,0),rot=(0,0,-pi/2))
        runs=shelves(back,east)
        crock_tiles(back)
        basin(back)
        faucet(back)
        rails(back,east)
        storage(back,east)
        electrics(back,east)
        worktops(back,east)
        water_stains(back,east)
        cupboard_age()
        draining(back)
        wet_rag(back)
        winter_stores(back)
        extra_stock(runs)
        shelf_edges(runs)
        ballast_details()
        foot_details(back)
        R.seed(SEED+2313)
        wash_rail(back)
        bench_tea()
        worn_floor(group('floor storage'))
        shelf_refill(back,runs)
        cupboard_pass()
        patina_pass(back)
        last_repairs(back)
