"""Flight 376 | Gando, the weight comes off.

The original shared gear carries the load. All dimensions are in metres.
Gear: fixed barrel, gland, upper pin and fairing
Oleo: slider, trunnion, flex hoses and lower pin
Truck > Axle: brake beam and the four non-rotating hub retainers
Axle > Wheel > Tyre: wheel casting, balance weights and rubber witness marks

The shared tyre mesh, Footprint trees, spin, pitch and travel are retained.
The link rods and rear valve blocks are seated by named constraints. Hoses
are native animated shapes with constant-length take-up. The CC0 metal
roughness is embedded on build, with no runtime code or external files.
"""
import math
import random
from math import cos, sin, pi, tau, sqrt, hypot
import bpy
from mathutils import Vector
import base, shared

SEED = 3761973
LUG_COUNT = 12
PIN_STUDS = 6
HUB_STUDS = 6
MAINS = ('S','P')
ENDS = ('F','A')
ROWS = ('O','I')
FLANK = .200025
BEAD = .26670
R = base.RADIUS
SHAFT = R - base.TRUCK_Z
PITCH = base.PITCH
SLIDE = 3.35
# The two links use *different* tracks on their common pin. The long
# lower fork straddles both the upper one and the full lower gland.
LINK_Y = .187
LINK_INNER = .085
KNEE_SLEEVE = .083
SEAL = .615
# Measured off the centre lines of the shared two forged shafts. Move the
# anchor seats to the outside of the trunnion cheeks, retaining those lengths.
L_LO = hypot(.382-.073,.377-.080)
L_HI = hypot(.382-.103,SEAL-.377)
LOW = (-.136, .137)
HIGH = (-.216, SEAL)
WHEEL_SAMPLES = 3
GLAND_PLUGS = 10
BRAKE_CYLINDERS = 9
BRAKE_DISCS = 3
FORK_STEPS = 24
DOOR_STUDS=(-.47,-.35,-.19,-.03,.11,.285,.43,.556)
LOOP_LENGTH = (.925,.841)
LOOP_RES = 42
POSES = 10
MANIFOLD = .111
BRAKE_RUNS = (-1,1)
WEIGHT_EYE = (2.71,4.47)
CLIP_STEPS = 9
X,Y,Z = (1,0,0),(0,1,0),(0,0,1)
ZERO = (0,0,0)
TAG = 'GEAR_'


def attach(name, parent, data=None, p=ZERO):
    obj = bpy.data.objects.new(TAG+name,data)
    collection.objects.link(obj)
    obj.parent = parent
    obj.location = p
    if not data:
        obj.empty_display_size=.024
    return obj


def _plane(axis):
    w=Vector(axis).normalized()
    e=Vector(X if abs(w.x)<.85 else Y)
    e=(e-w*e.dot(w)).normalized()
    return w,e,e.cross(w)


def ring_points(n,phase=0.):
    for i in range(n):
        a=tau*i/n+phase
        yield cos(a), sin(a)

class Part:
    """Batch adjacent small parts sharing the same local frame."""
    def __init__(self):
        self.v=[]; self.f=[]; self.ids=[]; self.soft=[]
        self.mats={}

    def face(self, f, mat, smooth=False):
        self.f.append(f)
        self.ids.append(self.mats.setdefault(mat,len(self.mats)))
        self.soft.append(smooth)

    def join(self,a,b,n,mat,smooth):
        for i in range(n):
            j=(i+1)%n
            self.face((a+i,b+i,b+j,a+j),mat,smooth)

    def turn(self, p, axis, profile, mat, n=36, *, close=False, cap=False, phase=0., flat=False):
        """Profile walks up the outside. Optional per-run finish at station 3."""
        w,x,y=_plane(axis)
        start=len(self.v)
        dirs=[x*c+y*s for c,s in ring_points(n,phase)]
        for k,step in enumerate(profile):
            h,r=step[:2]
            a=Vector(p)+w*h
            self.v.extend(tuple(a+d*r) for d in dirs)
        for k in range(len(profile)-1+int(close)):
            s=profile[k]; j=(k+1)%len(profile)
            self.join(start+k*n,start+j*n,n,s[2] if len(s)>2 else mat,
                      not flat and abs(profile[j][0]-s[0])>1e-6)
        if cap:
            self.face(tuple(range(start,start+n)),mat)
            self.face(tuple(reversed(range(len(self.v)-n,len(self.v)))),mat)

    def bush(self, p, axis, a,b,r,mat,n=32,edge=.0015,phase=0.):
        e=min(edge,.42*(b-a),.45*r)
        profile=[(a,r-e),(a+e,r),(b-e,r),(b,r-e)] if e>0 else [(a,r),(b,r)]
        self.turn(p,axis,profile,mat,n,cap=True,phase=phase,flat=n<=10)

    def rod(self, a,b,r,mat,n=12,edge=.001):
        d=Vector(b)-Vector(a)
        self.bush(a,d,0,d.length,r,mat,n,edge)

    def pipe(self, pts,r,mat,n=10,phase=0.):
        path=list(map(Vector,pts))
        circle=list(ring_points(n,phase))
        for i,p in enumerate(path):
            d=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
            if not i:
                w,e,t=_plane(d)
            else:
                e=(e-d*e.dot(d)).normalized()
                t=e.cross(d)
            b=len(self.v)
            self.v.extend(tuple(p+(e*c+t*s)*r) for c,s in circle)
            if i: self.join(b-n,b,n,mat,True)

    def box(self,p,size,mat,angle=0):
        x,y,z=Vector(size)*.5
        a=len(self.v)
        for h in (-z,z):
            for u,v in ((-x,-y),(x,-y),(x,y),(-x,y)):
                self.v.append((p[0]+u*cos(angle)-h*sin(angle),p[1]+v,p[2]+h*cos(angle)+u*sin(angle)))
        for f in [(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,4+i) for i in range(4)]:
            self.face(tuple(a+i for i in f),mat)

    def make(self,name,parent,p=ZERO,bevel=0.):
        me=bpy.data.meshes.new(TAG+name)
        me.from_pydata(self.v,[],self.f)
        for m in self.mats: me.materials.append(finishes[m])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.soft)
        me.update()
        ob=attach(name,parent,me,p)
        if bevel:
            mod=ob.modifiers.new(TAG+'Edge','BEVEL')
            mod.width=bevel
            mod.segments=2
            mod.harden_normals=True
            mod.limit_method='ANGLE'
        return ob


def metal(name, a, b, rough, metallic, scale=26., relief=.00014, axis=(1.,1.,1.)):
    """Two scales of handling and oxidation. Coordinates stay with the part."""
    m=bpy.data.materials.new(TAG+name)
    m.use_nodes=True
    m.diffuse_color=shared._linear(b)
    tree=m.node_tree
    new,link=tree.nodes.new,tree.links.new
    bs=tree.nodes['Principled BSDF']
    bs.inputs['Metallic'].default_value=metallic
    tc=new('ShaderNodeTexCoord'); tc.location=(-1170,100)
    v=new('ShaderNodeVectorMath'); v.location=(-975,100)
    v.operation='MULTIPLY'
    link(tc.outputs['Object'],v.inputs[0]); v.inputs[1].default_value=axis
    noise=new('ShaderNodeTexNoise'); noise.location=(-750,250)
    noise.inputs['Scale'].default_value=scale
    noise.inputs['Detail'].default_value=4.
    noise.inputs['Roughness'].default_value=.64
    link(v.outputs[0],noise.inputs[0])
    mix=new('ShaderNodeValToRGB'); mix.location=(-480,310)
    for e,t,c in zip(mix.color_ramp.elements,(.29,.72),(a,b)):
        e.color=shared._linear(c); e.position=t
    link(noise.outputs[0],mix.inputs[0]); link(mix.outputs[0],bs.inputs['Base Color'])
    ra=new('ShaderNodeMapRange'); ra.location=(-470,10)
    for i,x in enumerate((.28,.72,*rough)): ra.inputs[i+1].default_value=x
    link(noise.outputs[0],ra.inputs[0]); link(ra.outputs[0],bs.inputs['Roughness'])
    if relief:
        grain=new('ShaderNodeTexNoise'); grain.location=(-740,-290)
        grain.inputs['Scale'].default_value=306.
        grain.inputs['Detail'].default_value=2.
        link(tc.outputs['Object'],grain.inputs[0])
        bump=new('ShaderNodeBump'); bump.location=(-415,-280)
        bump.inputs['Strength'].default_value=.42
        bump.inputs['Distance'].default_value=relief
        link(grain.outputs[0],bump.inputs['Height']); link(bump.outputs[0],bs.inputs['Normal'])
    finishes[name]=m
    return m


def surfaces():
    metal('dural','#777469','#D2D4CC',(.53,.27),.67,21,.00021)
    metal('spun','#76767B','#B3BAC4',(.47,.30),.69,16,.0001)
    metal('cast','#6B6865','#AFB3B8',(.51,.31),.64,30,.00021)
    metal('pewter','#5F646D','#969DA4',(.49,.315),.73,23,.00021)
    metal('bright','#B4A990','#DFE1E2',(.32,.16),.9,45,.00008)
    metal('burnish','#7F7668','#E5E7E4',(.432,.156),.88,108,.000068,(.39,1.46,2.27))
    metal('piston','#C1C7CD','#E6ECF3',(.176,.115),.972,31,.000008,(2,2,.083))
    metal('press','#625E56','#92928D',(.499,.315),.68,32,.00023,(1.3,.83,1.17))
    metal('forged','#504F4C','#84848A',(.535,.33),.68,21,.00029,(.72,1.21,1.42))
    metal('steel','#393938','#797877',(.537,.332),.73,24,.00025,(1.04,.66,1.53))
    metal('stain','#3C3936','#67625E',(.46,.32),.61,28,.0002)
    metal('gun','#232225','#514E4B',(.56,.30),.66)
    metal('zinc','#6C5B4A','#B9A37B',(.5,.245),.79,22,.00013)
    metal('black','#141418','#333539',(.72,.48),.15,34,.0002)
    metal('sleeve','#635D54','#999983',(.5,.42),.12,78,.0003)
    metal('woven','#191921','#484744',(.55,.33),.11,85,.00054)
    metal('sheath','#3B3834','#7D7669',(.58,.39),.18,95,.00049)
    metal('wire','#37373B','#797976',(.39,.23),.69,88,.00011)
    metal('canvas','#998D69','#D4C699',(.65,.44),.08,66,.00031)
    metal('weep','#1A1614','#3E3730',(.36,.165),.25,35,.00006)
    metal('primer','#8F3423','#C25A35',(.61,.39),.09,46,.00025)
    metal('rub','#332F2E','#504942',(.68,.48),.02,39,.00026)
    metal('chalk','#AD9872','#F6E4AA',(.81,.57),0.,96,.0002)
    metal('smear','#6B6760','#ADA99F',(.53,.34),.14,44,.00017)
    metal('oxide','#563A30','#8F5143',(.61,.42),.14,28,.00009)
    metal('hinge','#77746B','#C1BCB0',(.49,.31),.58,29,.00027)
    metal('paint','#BFBCB0',shared.ENAMEL,(.41,.25),.14,25,.00014)


def bolt(m,p,axis,r,finish='dural',phase=.15,stud=False):
    m.bush(p,axis,-.22*r,.125*r,1.28*r,'gun',12,.065*r)
    m.bush(p,axis,.09*r,.25*r,1.16*r,'bright',12,.05*r)
    m.bush(p,axis,.21*r,1.04*r,r,finish,6,.12*r,phase)
    if stud: m.bush(p,axis,r,1.37*r,.48*r,'steel',10,.08*r)


def cotter(m,p,r=.00155,theta=.12):
    """Bent split pin with its clipped tail turned back across the nut."""
    u=Vector((cos(theta),0,sin(theta))); v=Vector((-sin(theta),0,cos(theta)))
    path=[(-.039,.008),(-.032,.004),(-.023,.0016),(.021,.0016)]
    path.extend((.026+.005*cos(a),.005*sin(a)) for a in [2.43,1.8,1.2,.61,0,-.61,-1.2,-1.8,-2.43])
    path.extend([(.021,-.0016),(-.023,-.0016),(-.033,-.004),(-.047,-.011)])
    m.pipe([Vector(p)+a*u+b*v for a,b in path],r,'bright',7)


def crosspin(oleo,sign):
    """Capped trunnion between the wheels. This doesn't turn with the truck."""
    m=Part()
    m.turn(ZERO,Y,[(.134,.121),(.14,.133),(.154,.139),(.192,.139,'bright'),
        (.196,.139),(.201,.134,'gun'),(.205,.133),(.215,.131),(.218,.128),
        (.219,.117,'stain'),(.216,.115),(.215,.107),(.211,.099)],'press',72)
    m.turn(ZERO,Y,[(.212,.115),(.2155,.116),(.222,.115),(.226,.112),
            (.226,.078,'bright'),(.223,.075,'gun'),(.224,.064),(.212,.061)],'Ring.oil',72)
    m.bush(ZERO,Y,.213,.221,.074,'weep',64,.002)
    # The recessed shoulder is not a mirror. A single turned chamfer
    # catches the sun between the dull lock ring and the dark inner land.
    m.turn(ZERO,Y,[(.218,.068),(.229,.065),(.231,.060,'burnish'),
                (.232,.0585,'hinge'),(.232,.049,'stain'),(.228,.046),(.227,.03)],'steel',72)
    for i,(c,s) in enumerate(ring_points(4,.35)):
        # Four blind pin-spanner seats have dark bottoms and struck edges.
        p=(.054*c,0,.054*s)
        m.turn(p,Y,[(.2318,.0046),(.2325,.0044,'steel'),(.2326,.0036),
                     (.2323,.0031)],'burnish' if i==1 else 'press',16)
        m.bush(p,Y,.2319,.23231,.0036,'gun',16,.00009)
    for a,w,d in ((.51,.2,.0017),(2.96,.52,.0011),(4.41,.26,.0019)):
        arc_xz(m,.0554,.2321,a,w,d,'stain')
    # Grease bead under the lowest part of the cap. Slightly heavier at
    # the low point where the excess has run to one side of the cotter.
    for j,(t,h) in enumerate(((3.67,.36),(4.17,.58),(4.76,.64),(5.85,.18))):
        pts=[]
        for k in range(18):
            a=t+h*k/17
            r=.1148+.00038*sin(9*a)
            pts.append((r*cos(a),.2211+.0003*sin(31*a),r*sin(a)))
        m.pipe(pts,.00135 if j!=2 else .0021,'weep',6)
    m.bush(ZERO,Y,.22,.231,.038,'gun',32)
    bolt(m,(0,.229,0),Y,.029,'zinc',.21,True)
    cotter(m,(0,.265,0),theta=-.53)
    for j,(c,s) in enumerate(ring_points(PIN_STUDS,.174)):
        p=(.093*c,.226,.093*s)
        bolt(m,p,Y,.0115,('steel','hinge','gun','press','stain','press')[j],.83*j,True)
        if j in (1,2):
            # A safety check by hand on the upper pair.
            x,z=p[0],p[2]
            line=[(x+d*c,.226+y,z+d*s) for d,y in
                    ((.007,.0121),(.009,.0121),(.0105,.0103),(.0101,.006),
                     (.0115,.003),(.013,.0024),(.015,.0004),(.018,.00025))]
            m.pipe(line,.00142 if j==1 else .00112,'oxide',6)
    # Interrupted washer beneath the split pin.
    m.turn(ZERO,Y,[(.230,.041),(.2319,.041),(.233,.039),(.233,.035),
                    (.232,.033),(.23,.032)],'stain',48)
    for a in (.14,3.12):
        arc_xz(m,.036,.23315,a,.084,.003,'gun',7)
    m.turn(ZERO,Y,[(.156,.139),(.159,.141),(.163,.141),(.165,.139)],'weep',64)
    ob=m.make('Bogie.kingpin',oleo)
    if sign<0: ob.rotation_euler.z=pi


def polished_stroke():
    """The old parked wiper line travels down with the sliding tube.
    Freshly exposed metal above it still carries a film of hydraulic oil."""
    tree=finishes['piston'].node_tree
    new,link=tree.nodes.new,tree.links.new
    bs=tree.nodes['Principled BSDF']
    bs.location=(980,330)
    tree.nodes['Material Output'].location=(1250,330)
    co=next(x for x in tree.nodes if x.type=='TEX_COORD').outputs['Object']
    def add(kind,x,y,*args,op=None):
        n=new('ShaderNode'+kind)
        n.location=(x,y)
        if op: n.operation=op
        for i,a in enumerate(args):
            if isinstance(a,bpy.types.NodeSocket): link(a,n.inputs[i])
            else: n.inputs[i].default_value=a
        return n.outputs[0]
    z=tree.nodes.new('ShaderNodeSeparateXYZ')
    z.location=(-1280,866)
    link(co,z.inputs[0])
    depth=z.outputs[2]
    # Fine jitter of seal height and the residue after a long ground roll.
    scratch=add('VectorMath',-1260,1340,co,(1.,1.,.08),op='MULTIPLY')
    drift=add('TexNoise',-1030,1337,scratch)
    drift.node.inputs['Scale'].default_value=90
    drift.node.inputs['Detail'].default_value=4.
    bias=add('Math',-800,1340,drift,.0046,-.0023,op='MULTIPLY_ADD')
    height=add('Math',-580,1430,depth,bias,op='ADD')
    distance=add('Math',-336,1420,height,SLIDE-2.783-.0015,op='SUBTRACT')
    diff=add('Math',-125,1440,distance,op='ABSOLUTE')
    band=add('MapRange',65,1490,diff,0.,.0037,.64,.0)
    band.node.interpolation_type='SMOOTHSTEP'
    pattern=add('MapRange',64,1194,drift,.39,.625,.0,.875)
    dirty=add('Math',279,1349,band,pattern,op='MULTIPLY')
    # Scratches left by the sliding packing. Break the circle before it
    # becomes another solid band, and reserve a clean length for the glint.
    long=add('VectorMath',-1130,760,co,(1.,1.,.017),op='MULTIPLY')
    score=add('TexNoise',-870,787,long)
    score.node.inputs['Scale'].default_value=341.
    score.node.inputs['Detail'].default_value=2.2
    narrow=add('MapRange',-601,800,score,.651,.746,0.,.25)
    attenuation=add('Math',484,915,dirty,narrow,op='ADD')
    fresh=add('MapRange',-116,808,distance,-.002,.006,0.,.72)
    for i,key in enumerate(('Base Color','Roughness')):
        old=bs.inputs[key].links[0].from_socket
        wet=shared._linear('#D3E1E6') if i==0 else (.089,)*3+(1.,)
        film=add('MixRGB',234,333-i*285,fresh,old,wet)
        dirt=shared._linear('#44382B') if i==0 else (.384,)*3+(1.,)
        aged=add('MixRGB',668,368-i*316,attenuation,film,dirt)
        link(aged,bs.inputs[key])


def packings(leg,oleo):
    """The moving bright stroke and the fixed, dirty cylinder gland."""
    m=Part()
    m.turn(ZERO,Z,[(-.04,.138),(-.03,.144),(.125,.144),(.16,.146),(.185,.147),
                (.208,.15),(.225,.153),(.235,.155),(.245,.156)],'Gland.traces',92)
    m.turn(ZERO,Z,[(.227,.141),(.236,.155),(.242,.163),(.253,.164,'bright'),
          (.256,.164),(.257,.164,'press'),(.289,.164),(.293,.165,'stain'),
          (.298,.165),(.301,.162),(.318,.162),(.324,.151,'gun'),
          (.324,.13),(.326,.126),(.325,.121)],'steel',80)
    m.turn(ZERO,Z,[(.309,.12),(.322,.121),(.334,.1206),(.835,.1206)],'piston',128)
    m.turn(ZERO,Z,[(.324,.125),(.326,.126),(.331,.124),(.332,.120)],'weep',72)
    m.make('Slider',oleo)
    m=Part()
    # Ribbed gland nut. Safety flats, black rubber compression joint,
    # and a narrow cut where the pinned lock collar bears on the threads.
    m.turn(ZERO,Z,[(-2.718,.173),(-2.708,.178),(-2.69,.177),(-2.65,.177,'bright'),
            (-2.648,.178),(-2.643,.177,'weep'),(-2.64,.172),(-2.633,.172),
            (-2.63,.184,'steel'),(-2.625,.192),(-2.615,.194),(-2.524,.194),
            (-2.517,.192),(-2.514,.189)],'press',72)
    m.turn(ZERO,Z,[(-2.783,.119),(-2.782,.131,'weep'),(-2.776,.135),
           (-2.772,.135,'bright'),(-2.771,.145),(-2.768,.155,'gun'),(-2.759,.157),
           (-2.757,.164,'dural'),(-2.755,.171),(-2.749,.178),(-2.735,.178,'stain'),
           (-2.733,.182),(-2.709,.182),(-2.703,.179),(-2.701,.176)],'black',80)
    for h in (-2.597,-2.53):
        m.turn(ZERO,Z,[(h-.009,.189),(h-.008,.195),(h-.005,.198),(h+.006,.198,'bright'),
                     (h+.009,.19)],'press',64)
    for j,(c,s) in enumerate(ring_points(GLAND_PLUGS,.17)):
        # Recessed access plugs in the outside of the upper collar
        p=(.194*c,.194*s,-2.561)
        axis=(c,s,0)
        m.bush(p,axis,-.004,.0024,.0158,'gun',18,.0013)
        m.bush(p,axis,.002,.0036,.0118,'steel',16,.0007)
        m.bush(p,axis,.0034,.004,.006,'black',6,.0002,j*.806)
    # Retaining tab bridges the two flats above the scraper. It is part
    # of the stationary gland, and never follows the chrome as it slides.
    m.turn(ZERO,Z,[(-2.748,.176),(-2.746,.179),(-2.744,.179),
              (-2.742,.178),(-2.741,.177)],'steel',84)
    m.turn(ZERO,Z,[(-2.729,.18),(-2.728,.183),(-2.725,.183),
              (-2.723,.18)],'weep',76)
    m.make('Scraper',leg)
    sign=1 if leg==base.jet('Gear.S') else -1
    key=Part()
    key.box((0,.18*sign,-2.702),(.035,.011,.074),'press')
    key.box((0,.185*sign,-2.681),(.036,.007,.034),'steel')
    key.make('Gland.lock',leg,bevel=.00185)
    m=Part()
    axis=(0,sign,0)
    bolt(m,(0,.187*sign,-2.68),axis,.0093,'dural',.65,True)
    m.bush((0,.183*sign,-2.721),axis,.001,.006,.009,'gun',20)
    m.bush((0,.183*sign,-2.721),axis,.004,.011,.0078,'hinge',6,.0007,.41)
    m.box((.009,.186*sign,-2.729),(.011,.0005,.0028),'oxide',-.87)
    m.make('Gland.screws',leg)


def arc_xz(m,r,y,start,width,depth,mat,n=24):
    a=len(m.v)
    for j in range(n+1):
        t=start+width*j/n
        for q in (r,r+depth):
            m.v.append((q*cos(t),y,q*sin(t)))
        if j:
            i=a+2*j
            m.face((i-2,i,i+1,i-1),mat)


def tyre_child(part,label,tyre,rubber=False):
    ob=part.make(label,tyre)
    ob.cycles.motion_steps=WHEEL_SAMPLES
    if rubber:
        ob.modifiers.new(TAG+'Footprint','NODES').node_group=next(m.node_group for m in tyre.modifiers if m.type=='NODES')
    return ob


def brake_windows(m,front):
    """Deep forged dish round each cooling port. The original wheel recess
    sits down at the throat. Keep the lips softly rolled into the casting."""
    n=32
    middle=.74*BEAD
    web='cast' if front else 'pewter'
    # The shell bridges the original lip and centre clamping ring.
    m.turn(ZERO,Y,[(.129,.239),(.139,.241),(.147,.239,'dural'),(.154,.236),
                   (.155,.232),(.154,.230)],web,144)
    m.turn(ZERO,Y,[(.154,.162),(.154,.159),(.15,.154),(.144,.152),
                   (.142,.147),(.134,.145)],web,144)
    for j,(c,s) in enumerate(ring_points(LUG_COUNT)):
        pos=(middle*c,0,middle*s)
        m.bush(pos,Y,.129,.134,.0264,'black',24,.001)
        t=tau*j/LUG_COUNT
        for i,(width,height,finish) in enumerate((
                 (.023,.131,'black'),(.024,.139,'gun'),(.026,.149,'stain'),
                 (.027,.153,web),(.029,.155,web),(.031,.1555,web),(.033,.1546,web),
                 (0,.154,web))):
            a=len(m.v)
            for u,v in ring_points(n):
                if width:
                    m.v.append(((middle+u*width)*c-v*width*s,height,
                                (middle+u*width)*s+v*width*c))
                else:
                    # Last loop follows the perimeter of this sector.
                    scale=1/max(abs(u),abs(v))
                    r=.196+.036*u*scale
                    ang=t+pi*v*scale/LUG_COUNT
                    m.v.append((r*cos(ang),height,r*sin(ang)))
            if i: m.join(a,a-n,n,finish,True)


def valve(m):
    p=(.76*BEAD*cos(pi/12),0,.76*BEAD*sin(pi/12))
    m.bush(p,Y,.151,.157,.014,'gun',24)
    m.bush(p,Y,.155,.163,.0115,'press',6)
    m.bush(p,Y,.16,.175,.006,'zinc',14)
    m.bush(p,Y,.171,.174,.0074,'bright',14,.0007)
    m.bush(p,Y,.174,.188,.0076,'black',14)
    for i in range(3):
        a=.176+i*.004
        m.bush(p,Y,a,a+.0014,.0082,'gun',14,.00031)


def flange_clip(m,theta):
    # Spring tab turned back behind the lip. Keep its underside clear of the
    # face of the weight until it reaches the two contact points.
    section=((.251,.1803),(.252,.1818),(.259,.182),(.264,.1814),
             (.268,.1821),(.272,.1836),(.283,.1836),(.287,.1828),
             (.291,.1812),(.293,.179),(.2941,.1755),(.2941,.1702),
             (.292,.1699),(.292,.175),(.2895,.1793),(.283,.1817),
             (.273,.1817),(.267,.1804),(.26,.18),(.254,.1787))
    n=len(section)
    for j in range(CLIP_STEPS+1):
        t=theta+(j/CLIP_STEPS-.5)*.046
        start=len(m.v)
        for r,h in section:
            m.v.append((r*cos(t),h,r*sin(t)))
        if j: m.join(start-n,start,n,'press',False)
        if j in (0,CLIP_STEPS):
            seq=tuple(range(start,start+n))
            m.face(seq if j==0 else seq[::-1],'steel')


def creep_mark(m,front,tyre):
    """Two halves of a hand-painted tyre slip indicator. Each follows the
    profile of its own surface. Only the portion on rubber deforms."""
    a=WEIGHT_EYE[0 if front else 1]+1.7
    if tyre:
        profile=[]
        for r in (.2934,.296,.2995,.3038,.3057):
            y=FLANK*(.811+(.9-.811)*(r/R-.483)/(.536-.483))
            profile.append((r,y+.00032))
    else:
        profile=[(.2748,.18232),(.28,.18232),(.285,.18232),
                 (.2875,.18131),(.29,.18032),(.292,.17706)]
    n=len(profile)
    for j in range(11):
        t=a+j*(.0102 if front else .0088)
        start=len(m.v)
        for i,(r,h) in enumerate(profile):
            # Fine breaks at the bristle tips.
            if i in (0,n-1):
                r+=.00038*sin(1.6*i+3.71*j)
            angle=t+.00094*sin(i*5.3+j*.29)
            m.v.append((r*cos(angle),h,r*sin(angle)))
        if j:
            for i in range(n-1):
                if (j,i) in ((2,0),(7,n-2),(9,n-2)): continue
                k=start+i
                m.face((k-n,k,k+1,k-n+1),'primer',True)


def balance(m,front):
    """Two unequal edge weights. A broken streak runs to the flange."""
    a=WEIGHT_EYE[0 if front else 1]
    for phi,length in ((a,.292),(a+.312,.148)) if front else ((a,.20),):
        n=28
        for j in range(n+1):
            t=phi+j*length/n
            start=len(m.v)
            for r,y in ((.265,.169),(.251,.17),(.248,.173),(.248,.179),(.251,.181),
                        (.26,.181),(.263,.179),(.269,.177)):
                m.v.append((r*cos(t),y,r*sin(t)))
            if j:
                m.join(start-8,start,8,'stain',False)
            if j in (0,n):
                seq=tuple(range(start,start+8))
                m.face(seq if j==0 else seq[::-1],'press')
        flange_clip(m,phi+length/2)
    creep_mark(m,front,False)


def deposit_finish(key):
    """Leave a bluish highlight on the exposed face of an old casting.
    Wiped areas keep their own specularity, the brake residue is matte."""
    name='Oxide.'+key
    if name in finishes: return finishes[name]
    m=finishes[key].copy()
    m.name=TAG+name
    nt=m.node_tree
    bs=nt.nodes['Principled BSDF']
    attr=nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name=TAG+'Brake.residue'
    attr.location=(-370,752)
    bs.location=(451,361)
    nt.nodes['Material Output'].location=(772,361)
    for i,(k,value) in enumerate((('Base Color',shared._linear('#301F15')),
                              ('Roughness',(.74,)*3+(1.,)),('Metallic',(.099,)*3+(1.,)))):
        old=bs.inputs[k]
        wash=nt.nodes.new('ShaderNodeMixRGB')
        wash.location=(73,706-310*i)
        nt.links.new(attr.outputs['Fac'],wash.inputs[0])
        if old.is_linked: nt.links.new(old.links[0].from_socket,wash.inputs[1])
        else: wash.inputs[1].default_value=(old.default_value,)*3+(1.,)
        wash.inputs[2].default_value=value
        nt.links.new(wash.outputs[0],old)
    finishes[name]=m
    return m


def rim_wear(m,ob,front):
    """The ports throw grey-brown brake dust radially. Some of it was
    wiped away at the valve. This variation persists over a sixth-turn."""
    import numpy as np
    x,y,z=np.array(m.v).T
    a=np.arctan2(z,x)
    r=np.hypot(x,z)
    def ring(radius,width):
        return np.exp(-((r-radius)/width)**2)
    def arc(angle,width):
        return np.exp(-(((a-angle+pi)%tau-pi)/width)**2)
    j=np.mod(a+pi/LUG_COUNT,tau/LUG_COUNT)-pi/LUG_COUNT
    port=np.hypot(r-.74*BEAD, j*r)
    bolt=np.hypot(r-.47*BEAD, j*r)
    rng=np.random.default_rng(SEED+int(front))
    deposit=(.26*ring(.189,.062)+.15*ring(.128,.045)+.44*ring(.252,.010)
             +.21*ring(.275,.004)+.37*np.exp(-((port-.028)/.005)**2)
             +.29*np.exp(-((bolt-.02)/.006)**2)+.38*ring(.091,.018))
    # Traces fan out from the vent along the centrifugal path.
    trail=np.exp(-((j+.083*(r-.196)/.08)/.116)**2)
    deposit+=.38*trail*ring(.219,.039)
    phase=2.08 if front else 4.07
    film=deposit*((.75 if front else 1.04)+.17*np.cos(a+phase)+.10*np.sin(8*a-.7))
    film+=.59*arc(phase,.82)*ring(.226,.046)+.47*arc(phase+1.2,.55)*ring(.13,.027)
    film+=.28*arc(phase+2.84,.44)*ring(.165,.069)
    film+=.26*arc(phase-.54,.65)*ring(.28,.007)
    # Baked-on brake transfer on a sector of the dish. It accumulates
    # at the step behind the lip. The valve side was wiped during service.
    film+=.81*arc(phase+.25,.92)*ring(.19,.088)
    film+=.48*arc(phase-.65,.48)*ring(.245,.032)
    film+=.52*arc(phase+2.70,.47)*ring(.176,.078)
    film*=1.-.97*arc(pi/12,.621)
    film+=rng.normal(0.,.048,len(a))
    att=ob.data.attributes.new(TAG+'Brake.residue','FLOAT','POINT')
    att.data.foreach_set('value',np.clip(film,0.,.93).astype(np.float32))
    for key,index in m.mats.items():
        if key in ('spun','press','cast','pewter','dural','steel'):
            ob.data.materials[index]=deposit_finish(key)


def rim(tyre,outer,front):
    """Half shells and the clamping circle, all rotating at ground speed."""
    m=Part()
    n=112 if outer else 64
    m.turn(ZERO,Y,[(.165,.29),(.171,.293),(.175,.293,'bright'),(.18,.290),
               (.182,.285,'spun'),(.182,.276),(.181,.273,'bright'),(.182,.271),
               (.18,.267),(.174,.265,'stain'),(.167,.263),(.156,.26)],'press',n)
    m.turn(ZERO,Y,[(.127,.253),(.131,.252),(.143,.248,'bright'),(.144,.241),
         (.142,.239,'gun'),(.138,.237),(.134,.232),(.131,.23)],'spun',n)
    m.turn(ZERO,Y,[(.127,.156),(.135,.154),(.138,.149,'spun'),(.138,.104),
          (.135,.098,'gun'),(.136,.093),(.14,.09)],'steel',n)
    if outer:
        for j,(c,s) in enumerate(ring_points(LUG_COUNT)):
            p=(BEAD*.47*c,.137,BEAD*.47*s)
            bolt(m,p,Y,.0145,'gun' if j==(7 if front else 4) else 'press',.23*j+.38,True)
        brake_windows(m,front)
        valve(m)
        balance(m,front)
        arc_xz(m,.277,.18232,.85 if front else 3.15,.39,.0031,'bright')
        arc_xz(m,.282,.1824,2.64 if front else 4.88,.146,.0021,'stain')
        # Unevenly stripped rim lips where the old weights were knocked off.
        for a,l in ((.83,.56),(2.49,.34)) if front else ((3.08,.64),(4.69,.53)):
            for j in range(7):
                r=.2752+.00133*j
                t=a+.103*sin(j*2.41)
                arc_xz(m,r,.18241+j*.000007,t,l*(.63+.34*cos(j*3.8)),.00115,
                       'stain' if j in (1,4) else 'burnish',21)
    ob=tyre_child(m,'Rim.rolled',tyre)
    if outer: rim_wear(m,ob,front)


def hub_service(m,front):
    """Cold chisel nicks on the greased edge. A mark of fresh torque lacquer
    remains under the upper screw on the most recently attended wheel."""
    rng=random.Random(SEED+(58 if front else 19))
    for j in range(13 if front else 8):
        angle=rng.choice([2.1,3.56,4.35,5.82]) + rng.uniform(-.17,.17)
        radius=rng.uniform(.064,.067)
        depth=rng.uniform(.00046,.0013)
        arc_xz(m,radius,.18219,angle,rng.uniform(.03,.08),depth,
               'bright' if j%4==0 else 'stain',5)
    for a,w in ((3.61,.21),(.46,.063),(4.67,.34)):
        arc_xz(m,.0601,.1812,a+.13*int(front),w,.0015,'weep',12)
    if not front:
        angle=.61+tau/6
        pos=Vector((cos(angle),0,sin(angle)))
        path=[]
        for j,(r,h) in enumerate(((.016,.217),(.02,.216),(.022,.214),(.023,.211),
                                  (.024,.203),(.025,.201),(.029,.201))):
            path.append(pos*r+Vector((.00054*sin(j*4.),h,0)))
        m.pipe(path,.00185,'primer',7)
        m.pipe([p+Vector((.0018,0,.0005)) for p in path[:-2]],.00126,'primer',6)
    else:
        # A thin wet meniscus near the dust seal, interrupted by the register.
        m.turn(ZERO,Y,[(.199,.0343),(.2024,.0332),(.2026,.0325),(.1996,.031)],'weep',48)


def distant_pin(wheel,axle,sign,nose=False):
    # Small in the wide shots. The port pair also appear in soft focus
    # between the near wheels just as the truck begins to pitch.
    m=Part()
    m.turn(ZERO,Y,[(.166,.066),(.179,.063),(.185,.058,'dural'),
               (.187,.048,'gun'),(.187,.038),(.193,.036),(.2,.034)],'steel',32)
    m.bush(ZERO,Y,.196,.201,.035,'steel',32,.002)
    m.bush(ZERO,Y,.2,.214,.022,'press',6,.002,.72)
    if not nose:
        m.turn(ZERO,Y,[(.153,.08),(.158,.082),(.163,.077,'stain'),
             (.173,.074),(.178,.066),(.177,.061)],'steel',36)
        # Keep these retainers low in contrast on the shaded side.
        for j,(c,s) in enumerate(ring_points(HUB_STUDS,.27+wheel.location.x*.28)):
            p=(.045*c,0,.045*s)
            m.bush(p,Y,.185,.188,.0082,'gun',10,.00055)
            m.bush(p,Y,.187,.194,.0063,'forged' if j!=3 else 'steel',6,.00093,.64*j)
        m.bush(ZERO,Y,.213,.218,.012,'gun',14,.0006)
    ob=m.make('Axle.far',axle,wheel.location)
    if sign<0: ob.rotation_euler.z=pi
    if nose: ob.scale=(.667,.6825,.667)


def port_rim(tyre,inner):
    # Shaded edge of the opposite truck seen through the central daylight.
    # Keep its highlights quieter than the two loaded wheels.
    m=Part()
    m.turn(ZERO,Y,[(.166,.289),(.174,.293),(.18,.288),(.181,.284,'pewter'),
           (.1815,.273),(.179,.268),(.17,.264),(.16,.26)],'steel',64)
    m.turn(ZERO,Y,[(.127,.235),(.141,.233),(.146,.229),(.145,.223),
           (.139,.217),(.13,.213)],'steel',64)
    m.turn(ZERO,Y,[(.13,.176),(.143,.169),(.146,.165,'press'),
           (.145,.159),(.14,.154),(.133,.15)],'steel',64)
    m.turn(ZERO,Y,[(.131,.105),(.137,.096),(.15,.092),
           (.152,.086),(.145,.081)],'gun',48)
    ob=m.make('Port.dish',tyre)
    tyre.material_slots[1].link='OBJECT'
    tyre.material_slots[1].material=finishes['steel' if inner else 'pewter']


def port_pivot():
    # Flat blank at the opposite end of the main pivot. Lip, grease and plug.
    m=Part()
    m.turn(ZERO,Y,[(.195,.124),(.203,.135),(.215,.135,'press'),(.22,.131),
                   (.222,.125),(.224,.122,'stain'),(.225,.116),(.224,.108),
                   (.219,.102),(.218,.093)],'steel',48)
    m.bush(ZERO,Y,.214,.2187,.104,'forged',48,.0012)
    m.turn(ZERO,Y,[(.217,.082),(.219,.082),(.220,.079),(.22,.075),
                   (.218,.073)],'gun',48)
    m.bush(ZERO,Y,.218,.224,.03,'steel',8,.0015,.2)
    m.bush(ZERO,Y,.222,.225,.014,'gun',8,.001,.3)
    inner=m.make('Port.blank',base.jet('Oleo.P'))
    back=attach('Starboard.blank',base.jet('Oleo.S'),inner.data)
    back.rotation_euler.z=pi
    axle=base.jet('Axle.P')
    beam=next(o for o in axle.children if o.name.startswith(base.PREFIX+'.Truck.beam'))
    replace_finish(beam,'forged')
    # The inboard face has a plainer cover. Match the positions of the
    # two bushes seen directly above it on the other beam at the cut.
    cover=Part()
    m=Part()
    cover.box((0,.083,-.254),(.67,.012,.112),'Beam.dirt')
    for h in (-.307,-.201):
        cover.box((0,.088,h),(.691,.009,.012),'steel')
    for d in (-1,1):
        p=(.206*d,0,-.251)
        m.turn(p,Y,[(.088,.052),(.096,.052),(.099,.049,'press'),(.099,.043),
               (.096,.04),(.092,.039)],'steel',36)
        m.bush(p,Y,.088,.095,.041,'gun',24)
        m.bush(p,Y,.094,.103,.027,'forged',6,.002,d*.73)
        m.bush(p,Y,.1,.106,.011,'steel',14,.0012)
        cover.box((d*.106,.09,-.255),(.016,.012,.118),'steel',-.11*d)
        for x,z in ((.102,-.293),(.11,-.217)):
            m.bush((x*d,.094,z),Y,-.004,.008,.008,'press',6,.001,d*x)
        axis=(PITCH*.5*d,0,SHAFT)
        m.turn(ZERO,axis,[(.173,.095),(.176,.099),(.193,.099,'stain'),
              (.196,.096),(.198,.093)],'steel',32)
    cover.make('Port.web',axle,bevel=.002)
    m.make('Port.bushes',axle)


def nose_contact():
    """Pitch rotates the steerer's own footprint a fraction of a degree.
    Only finish the rubber that falls below the runway. Read the wheel's
    transform, never its own geometry, and keep the shared modifier first."""
    nt=bpy.data.node_groups.new(TAG+'Nose.plane','GeometryNodeTree')
    nt.is_modifier=True
    for direction in ('INPUT','OUTPUT'):
        nt.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    def node(kind,x,y,*args,op=None):
        n=nt.nodes.new(kind)
        n.location=(186*x,180*y)
        if op: n.operation=op
        for i,a in enumerate(args):
            if isinstance(a,bpy.types.NodeSocket): nt.links.new(a,n.inputs[i])
            elif a is not None: n.inputs[i].default_value=a
        return n
    obj=node('GeometryNodeSelfObject',0,-1)
    xf=node('GeometryNodeObjectInfo',1,-1,obj.outputs[0])
    xf.transform_space='ORIGINAL'
    world=xf.outputs['Transform']
    inv=node('FunctionNodeInvertMatrix',3,-2,world).outputs[0]
    pos=node('GeometryNodeInputPosition',1,0).outputs[0]
    p=node('FunctionNodeTransformPoint',2,0,pos,world).outputs[0]
    z=node('ShaderNodeSeparateXYZ',3,0,p).outputs['Z']
    depth=node('ShaderNodeMath',4,0,0.,z,op='SUBTRACT').outputs[0]
    lift=node('ShaderNodeMath',5,0,depth,0.,op='MAXIMUM').outputs[0]
    vec=node('ShaderNodeCombineXYZ',6,0,0.,0.,lift).outputs[0]
    delta=node('FunctionNodeTransformDirection',7,0,vec,inv).outputs[0]
    src=node('NodeGroupInput',7,1).outputs[0]
    dst=node('GeometryNodeSetPosition',8,1,src,None,None,delta).outputs[0]
    node('NodeGroupOutput',9,1,dst)
    for side in ('P','S'):
        wheel=base.jet('Wheel.N.'+side)
        tyre=next(k for k in wheel.children if k.type=='MESH')
        tyre.modifiers.new(TAG+'Nose.contact','NODES').node_group=nt


def steering():
    shaft=base.jet('Axle.N')
    for key,sign in zip(('P','S'),(-1,1)):
        distant_pin(base.jet('Wheel.N.'+key),shaft,sign,True)
    # On the far nose leg just the two little masks of dark rubber where
    # the bright stroke meets its collar.
    m=Part()
    m.turn(ZERO,Z,[(-2.835,.078),(-2.835,.089),(-2.826,.091),
                        (-2.823,.108,'press'),(-2.817,.118),(-2.804,.117)],'gun',28)
    m.make('Nose.scraper',base.jet('Gear.N'))
    m=Part()
    m.turn(ZERO,Z,[(.788,.105),(.799,.11),(.82,.109,'press'),
                   (.831,.098),(.831,.087),(.836,.078)],'steel',28)
    m.make('Nose.lip',shaft)


def hub(axle,wheel,sign,phase):
    """Grease cover fixed to the axle inside the spinning dish."""
    m=Part()
    m.turn(ZERO,Y,[(.167,.055),(.18,.058),(.181,.058,'bright'),(.182,.057),
           (.183,.048,'gun'),(.184,.043),(.195,.043),(.201,.04),
           (.202,.036,'dural'),(.201,.035),(.20,.027)],'steel',64)
    m.turn(ZERO,Y,[(.147,.084),(.156,.081,'bright'),(.159,.077),
                (.174,.075),(.181,.068,'dural'),(.182,.063,'gun'),(.179,.059)],'steel',72)
    m.turn(ZERO,Y,[(.155,.085),(.158,.085),(.161,.083),(.161,.079)],'weep',72)
    m.bush(ZERO,Y,.19,.20,.031,'stain',32)
    m.bush(ZERO,Y,.199,.216,.023,'zinc',8,.002,phase)
    m.bush(ZERO,Y,.215,.222,.014,'gun',24,.001)
    m.bush(ZERO,Y,.221,.223,.009,'steel',12,.0008)
    for j,(c,s) in enumerate(ring_points(HUB_STUDS,phase)):
        dark=sign>0 and j==(2 if phase<.4 else 5)
        bolt(m,(.048*c,.183,.048*s),Y,.0057,'gun' if dark else
             ('dural' if j%2 else 'press'),.93*j+phase)
    if sign>0:
        # Folded lock tab and its two ears tucked over a flat on the nut.
        m.turn(ZERO,Y,[(.1998,.0263),(.2011,.0263),(.2018,.0257),
                      (.2018,.021),(.199,.020)],'press',40)
        for a in (phase+pi/8,phase+pi/8+2.3562):
            mid=Vector((cos(a),0,sin(a)))
            for d,h,r,w in ((.0239,.203,.0044,.004),(.0216,.207,.0012,.011)):
                m.box(mid*d+Vector((0,h,0)),(r,w,.0123),'dural',a)
        # Old brown grease in the sheltered step between the two castings.
        m.turn(ZERO,Y,[(.179,.062),(.1816,.0618),(.1826,.0606),(.1826,.0593),
                   (.1816,.0582),(.18,.057)],'weep',68)
        # Burnished shoulder at the edge of the rotating wheel.
        m.turn(ZERO,Y,[(.161,.0801),(.164,.079),(.166,.0784),
                       (.167,.0772),(.166,.076)],'burnish',64)
    cotter(m,(0,.2188,0),.0013,phase+.75)
    if sign==1:
        hub_service(m,phase<.4)
        # A safety swipe on one head survives the rotation of the wheel.
        a=phase+tau*(1 if phase<.4 else 3)/6
        u=Vector((cos(a),0,sin(a)))
        path=[u*d+Vector((0,h,0)) for d,h in ((.046,.1892),(.052,.1893),
                       (.0534,.1889),(.0547,.1842),(.0557,.1833),(.0578,.1829))]
        m.pipe(path,.00147,'primer',7)
    ob=m.make('Axle.retainer',axle,wheel.location)
    if sign<0: ob.rotation_euler.z=pi


def chalk(m,front):
    # Grease-pencil check at the bead, stuttering along the tool path.
    rng=random.Random(SEED+25*int(front))
    def stroke(theta,rad,dangle,dr,width):
        steps=18
        for j in range(steps+1):
            t=j/steps
            a=theta+dangle*t
            r0=rad+dr*t+.00055*sin(t*11)
            half=width*.5*(.65+.47*sin(t*pi))*rng.uniform(.77,1.15)
            start=len(m.v)
            for edge in (-1,1):
                r=r0+edge*half
                ratio=r/R
                y=FLANK*(.945+.032*(ratio-.60)/.066 if ratio<=.666 else .977+.01*(ratio-.666)/.06)
                m.v.append((r*cos(a),y+.00039,r*sin(a)))
            if j and rng.random()>.055:
                m.face((start-2,start,start+1,start-1),'chalk' if rng.random()>.13 else 'rub')
    if front:
        stroke(3.105,.368,.158,-.014,.017)
        stroke(3.105,.372,.036,.021,.015)
    else:
        stroke(4.317,.355,.166,.042,.019)
        stroke(4.34,.393,.143,-.031,.016)


def bloom_data(me,buffer):
    """Two old shoes on this truck have different scrub history. Precompute
    the broad dusty arcs in angular coordinates, ahead of the tyre deformation."""
    import numpy as np
    v=np.array(buffer).reshape(-1,3)
    x,y,z=v.T
    a=np.arctan2(z,x)
    r=np.hypot(x,z)
    def smear(theta,rad,length,width,hue,skew=0):
        q=(a-theta+pi)%tau-pi
        v=(r-rad+.0024*np.sin(11*a)+.0011*np.sin(39*a)+q*skew)/width
        factor=np.clip(1.-(q/length)**2,0.,1.)
        return hue*(factor**2)*np.exp(-v*v)
    channels=(smear(.14,.478,1.11,.049,.83,.046)+smear(4.68,.378,.74,.027,.62,-.022),
              smear(3.98,.457,1.19,.056,.8,-.037)+smear(4.21,.476,.57,.011,.51,.023))
    for k,data in zip(ENDS,channels):
        att=me.attributes.new(TAG+'Bloom.'+k,'FLOAT','POINT')
        att.data.foreach_set('value',np.clip(data,0.,1.).astype(np.float32))

    # Centimetre-scale wear on the bead seat and one-sided dust pick-up
    # at the tread edge. Each is locked to the casing through footprint flex.
    for end,phi in zip(ENDS, (1.73,5.33)):
        v=a-phi
        scuff=smear(phi,.520,1.4,.033,.88,-.017)
        scuff+=smear(phi+.32,.493,.84,.025,.70,.007)
        scuff+=smear(phi-2.5,.327,.77,.018,.65,-.012)
        scuff+=smear(phi+1.8,.502,.8,.035,.42,.01)
        # Carbon transfer darkens the radially dragged sector after a landing.
        dark=smear(phi+1.23,.487,1.01,.057,.75,-.033)
        dark+=smear(phi+.7,.36,.69,.047,.57,.022)
        grain=np.sin(19*v+72*r)*.146+np.cos(7*v+51*r)*.193+np.sin(52*v+258*r)*.17
        feather=np.clip((np.abs(y)/FLANK-.64)*4.,0.,1.)
        dust=np.clip((scuff*(.89+grain)+.048*grain)*feather,0.,.94)
        mask=np.column_stack((dust,np.clip(dark*(1.-grain*.5),0.,.87),.5+grain))
        out=me.attributes.new(TAG+'Shoulder.'+end,'FLOAT_VECTOR','POINT')
        out.data.foreach_set('vector',mask.astype(np.float32).ravel())


def sidewall(tyre,outer,front):
    m=Part()
    n=192 if outer else 96
    m.turn(ZERO,Y,[(.178,.313),(.183,.312),(.185,.31),(.185,.308),
                    (.184,.307),(.1784,.305)],'rub',n)
    if outer:
        m.turn(ZERO,Y,[(.1952,.410),(.199,.409),(.199,.408),(.1952,.407)],'rub',n)
        # Faded tyre-creep witness in line with a dab on the flange.
        creep_mark(m,front,True)
        chalk(m,front)
    witness=tyre_child(m,'Bead.witness',tyre,True)
    witness.modifiers.new(TAG+'Side.flex','NODES').node_group=tyre.modifiers[TAG+'Side.flex'].node_group


def brakes(axle,x,sgn):
    m=Part()
    m.turn(ZERO,Y,[(.081,.177),(.088,.196),(.098,.2),(.106,.2,'black'),(.108,.197),
            (.109,.197),(.112,.202),(.114,.201)],'steel',48)
    for i in range(BRAKE_DISCS):
        a=.092+i*.007
        m.turn(ZERO,Y,[(a,.196),(a+.002,.203),(a+.005,.203),(a+.007,.196)],'stain',40)
    for c,s in ring_points(BRAKE_CYLINDERS):
        m.bush((.171*c,0,.171*s),Y,.074,.114,.023,'press',10)
    ob=m.make('Brake.stack',axle,(x,0,SHAFT))
    if sgn<0: ob.rotation_euler.z=pi


def sidewall_flex(side):
    """Additional lateral give in the lower carcass downstream of Footprint.
    Axle load controls width only. No offset to the wheel plane or height.
    Use the same field on the chalk, mould and slip marks as on the casing.
    """
    nt=bpy.data.node_groups.new(TAG+'Casing.'+side,'GeometryNodeTree')
    nt.is_modifier=True
    for direction in ('INPUT','OUTPUT'):
        nt.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    def node(kind,x,y,*args,op=None):
        n=nt.nodes.new(kind)
        n.location=(193*x,218*y)
        if op: n.operation=op
        for i,a in enumerate(args):
            if isinstance(a,bpy.types.NodeSocket): nt.links.new(a,n.inputs[i])
            elif a is not None: n.inputs[i].default_value=a
        return n
    def field(x,y,t,lo,hi):
        step=node('ShaderNodeMapRange',x,y,t,lo,hi,0.,1.)
        step.interpolation_type='SMOOTHSTEP'
        return step.outputs[0]
    def mul(x,y,a,b):
        return node('ShaderNodeMath',x,y,a,b,op='MULTIPLY').outputs[0]
    refs=[]
    for i,name in enumerate(('Truck.','Axle.')):
        io=node('GeometryNodeObjectInfo',0,2-2*i,base.jet(name+side))
        io.transform_space='RELATIVE'
        refs.append(io.outputs)
    load=node('ShaderNodeVectorMath',2,2,refs[0]['Location'],refs[1]['Location'],op='DISTANCE').outputs['Value']
    up=node('FunctionNodeRotateVector',2,.22,(0,0,1),refs[0]['Rotation']).outputs[0]
    p=node('GeometryNodeInputPosition',0,-2).outputs[0]
    xz=node('ShaderNodeVectorMath',1,-1.6,p,(1,0,1),op='MULTIPLY').outputs[0]
    unit=node('ShaderNodeVectorMath',2,-1.3,xz,op='NORMALIZE').outputs[0]
    rad=node('ShaderNodeVectorMath',2,-3,xz,op='LENGTH').outputs['Value']
    below=node('ShaderNodeVectorMath',3,-.3,up,unit,op='DOT_PRODUCT').outputs['Value']
    reach=field(4,-.1,below,-.79,-.994)
    lower=field(3,-2,rad,.316,.418)
    upper=field(3,-3.6,rad,.519,.438)
    profile=mul(4,-2,lower,upper)
    yval=node('ShaderNodeSeparateXYZ',3,-5,p).outputs[1]
    shift=mul(5,1.2,load,reach)
    dy=mul(6,.6,mul(5,-1,profile,yval),shift)
    delta=mul(7,.1,dy,2.59)
    vec=node('ShaderNodeCombineXYZ',8,.1,0.,delta,0.).outputs[0]
    geo=node('NodeGroupInput',8,1).outputs[0]
    modified=node('GeometryNodeSetPosition',9,1,geo,None,None,vec)
    node('NodeGroupOutput',10,1,modified.outputs[0])
    return nt


def wheels():
    for side in MAINS:
        axle=base.jet('Axle.'+side)
        flex=sidewall_flex(side)
        for end in ENDS:
            for row in ROWS:
                leg=base.jet('Wheel.'+'.'.join((side,end,row)))
                tyre=next(k for k in leg.children if k.type=='MESH')
                rest_coordinate(tyre.data)
                tyre.modifiers.new(TAG+'Side.flex','NODES').node_group=flex
                tyre.material_slots[0].link='OBJECT'
                tyre.material_slots[0].material=finishes['rubber.'+end] if row=='O' else finishes['rubber']
                if side!='S':
                    distant_pin(leg,axle,-1 if row=='O' else 1)
                    port_rim(tyre,row=='I')
                    continue
                tyre.cycles.motion_steps=WHEEL_SAMPLES
                tyre.material_slots[1].link='OBJECT'
                tyre.material_slots[1].material=finishes['spun']
                outer=row=='O'
                front=end=='F'
                sgn=1 if outer else -1
                rim(tyre,outer,front)
                sidewall(tyre,outer,front)
                hub(axle,leg,sgn,.11 if front else .61)
                brakes(axle,leg.location.x,sgn)


# Preserve the mould-space coordinate *before* the footprint. Streaks and
# patches must roll WITH the rubber as its section flattens under the axle.
RUBBER_REF = TAG+'Carcass'
TREAD_PROFILE = ((0.,'#565455'),(.067,'#625F5A'),(.122,'#746E62'),(.143,'#514B41'),
                 (.152,'#1B1E21'),(.182,'#1E2024'),(.191,'#59574F'),(.212,'#787367'),
                 (.30,'#635F59'),(.384,'#514D4A'),(.456,'#726C60'),(.488,'#857B69'),
                 (.502,'#4B4644'),(.51,'#1C1E23'),(.542,'#242429'),(.556,'#46413D'),
                 (.576,'#797669'),(.633,'#65615A'),(.726,'#635C53'),(.758,'#796F5D'),
                 (.799,'#595044'),(.846,'#3E3835'),(.91,'#302E2D'),(1.,'#27272B'))
SIDE_PROFILE = ((.473,'#252628'),(.525,'#232429'),(.552,'#454343'),(.573,'#323134'),
                (.585,'#373639'),(.624,'#26272D'),(.637,'#2A2B30'),(.666,'#33343A'),
                (.699,'#2B2B2E'),(.717,'#37363A'),(.728,'#37363B'),(.74,'#292830'),
                (.753,'#363536'),(.764,'#27292C'),(.788,'#3A393C'),(.811,'#313033'),
                (.87,'#1F2023'),(.917,'#302D2A'),(.93,'#302D2B'),(.972,'#332F2A'),(1.,'#2A2825'))


def rest_coordinate(me):
    if RUBBER_REF in me.attributes: return
    buffer=[0.]*(len(me.vertices)*3)
    me.vertices.foreach_get('co',buffer)
    att=me.attributes.new(RUBBER_REF,'FLOAT_VECTOR','POINT')
    att.data.foreach_set('vector',buffer)
    bloom_data(me,buffer)


def rubber():
    """Buff, abraded bands on the four channels. Very fine radial drag on
    the shoulders, untouched mould gloss on the black walls, dullest in dust."""
    m=bpy.data.materials.new(TAG+'Tyre')
    m.diffuse_color=shared._linear('#323337')
    m.use_nodes=True
    finishes['rubber']=m
    nt=m.node_tree
    bs=nt.nodes['Principled BSDF']
    bs.inputs['Specular IOR Level'].default_value=.29
    bs.location=(1420,300); nt.nodes['Material Output'].location=(1750,300)
    new,link=nt.nodes.new,nt.links.new
    def node(kind,x,y,*values,op=None):
        n=new('ShaderNode'+kind)
        n.location=(x*210,y*232)
        if op: n.operation=op
        for k,v in enumerate(values):
            if isinstance(v,bpy.types.NodeSocket): link(v,n.inputs[k])
            elif v is not None: n.inputs[k].default_value=v
        return n
    def maths(operation,x,y,*args):
        return node('Math',x,y,*args,op=operation).outputs[0]
    def bands(x,y,source,profile):
        n=node('ValToRGB',x,y,source)
        r=n.color_ramp
        r.elements.remove(r.elements[1])
        for i,(f,col) in enumerate(profile):
            e=r.elements.new(f) if i else r.elements[0]
            e.position=f; e.color=shared._linear(col)
        return n.outputs[0]
    def noise(x,y,src,scale,detail=3.,rough=.57):
        n=node('TexNoise',x,y,src)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs[0]
    def mix(x,y,f,a,b,op='MIX'):
        n=node('MixRGB',x,y,f,a,b)
        n.blend_type=op
        return n.outputs[0]
    def remap(x,y,f,lo,hi,a,b):
        n=node('MapRange',x,y,f,lo,hi,a,b)
        n.interpolation_type='SMOOTHSTEP'
        return n.outputs[0]

    org=node('Attribute',-8,1)
    org.attribute_name=RUBBER_REF
    p=org.outputs['Vector']
    parts=node('SeparateXYZ',-7,1,p)
    y=maths('ABSOLUTE',-6,2,parts.outputs[1])
    lat=maths('MULTIPLY',-5,2,y,1./FLANK)
    xz=node('VectorMath',-6,.5,p,(1.,0.,1.),op='MULTIPLY')
    r=node('VectorMath',-5,.5,xz.outputs[0],op='LENGTH').outputs['Value']
    rad=maths('MULTIPLY',-4,.5,r,1./R)
    wall=bands(-3,.5,rad,SIDE_PROFILE)
    face=bands(-3,2.4,lat,TREAD_PROFILE)
    shoulder=remap(-3,3.7,rad,.912,.962,0.,1.)
    base_col=mix(-1,2,shoulder,wall,face)
    # A separate index moves the slow, patchy blue bloom around each tyre.
    rng=node('ObjectInfo',-7,-1).outputs['Random']
    shuffled=node('VectorMath',-6,-1,p,rng,op='ADD').outputs[0]
    coarse=noise(-4,-1,shuffled,4.,4)
    bloom=remap(-2,-1,coarse,.395,.64,.0,.195)
    bluish=mix(.5,1.6,bloom,base_col,shared._linear('#49505B'),'SCREEN')
    pigment=remap(-1,-2,noise(-4,-3,p,56.,4),.22,.65,.4,1.38)
    # Noise varies fast ACROSS the tread, slowly around it. The streaks still
    # have contrast when a full sixth-turn is integrated by the shutter.
    bias=node('VectorMath',-5,-5,p,(.01,1.,.01),op='MULTIPLY')
    drag=noise(-4,-5,bias.outputs[0],295,2.4)
    # Dwell of the mould at the side, tracery from buffing out on the crown.
    s=maths('SUBTRACT',-4,-7,y,r)
    radial=node('CombineXYZ',-3,-7,s,parts.outputs[0],parts.outputs[2]).outputs[0]
    tangent=node('VectorMath',-2,-7,radial,(1.,.008,.012),op='MULTIPLY')
    lines=noise(-1,-6,tangent.outputs[0],337,2.9)
    drag_mix=mix(.5,-4,shoulder,lines,drag)
    streak=remap(1.5,-3,drag_mix,.24,.75,.47,1.44)
    printthrough=mix(2,2,.46,bluish,pigment,'MULTIPLY')
    dusty=mix(3,2,.84,printthrough,streak,'MULTIPLY')
    # Rubber transfer on landing. Low frequency variations of sheen and
    # dust survive the angular blur and break the uniform concentric marks.
    broad=noise(-4,-2,shuffled,2.05,2.3)
    smooth=remap(-2,-2.8,broad,.34,.66,.41,1.27)
    tilt=remap(1.54,.18,rng,0.,1.,.81,1.16)
    shift=maths('MULTIPLY',3,.45,tilt,smooth)
    link(mix(4.5,2,1.,dusty,shift,'MULTIPLY'),bs.inputs['Base Color'])
    gloss=remap(3,-1,drag_mix,.216,.77,.398,.62)
    patina=maths('MULTIPLY_ADD',3,-2.1,smooth,.107,.884)
    rough=maths('MULTIPLY',4.5,-2,gloss,patina)
    rgh=maths('MULTIPLY_ADD',4.5,-1,shoulder,.105,rough)
    link(rgh,bs.inputs['Roughness'])
    grain=noise(2,-5,p,365,2.)
    height=mix(3,-4,.4,grain,drag_mix)
    bump=node('Bump',4.5,-3)
    bump.inputs['Strength'].default_value=.37
    bump.inputs['Distance'].default_value=.00063
    link(height,bump.inputs['Height']); link(bump.outputs[0],bs.inputs['Normal'])

    for end in ENDS:
        shell=m.copy()
        shell.name=TAG+'Tyre.'+end
        target=shell.node_tree
        principled=target.nodes['Principled BSDF']
        marks=target.nodes.new('ShaderNodeAttribute')
        marks.attribute_name=TAG+'Bloom.'+end
        marks.location=(1000,940)
        n=target.nodes.new('ShaderNodeMixRGB')
        n.location=(1210,711)
        target.links.new(marks.outputs['Fac'],n.inputs[0])
        target.links.new(principled.inputs[0].links[0].from_socket,n.inputs[1])
        n.inputs[2].default_value=shared._linear('#837E76' if end=='F' else '#75787F')
        bands_mask=target.nodes.new('ShaderNodeAttribute')
        bands_mask.attribute_name=TAG+'Shoulder.'+end
        bands_mask.location=(986,-400)
        sep=target.nodes.new('ShaderNodeSeparateXYZ')
        sep.location=(1210,-393)
        target.links.new(bands_mask.outputs['Vector'],sep.inputs[0])
        def wash(old,k,colour,x,y):
            mixing=target.nodes.new('ShaderNodeMixRGB')
            mixing.location=(x,y)
            target.links.new(sep.outputs[k],mixing.inputs[0])
            target.links.new(old,mixing.inputs[1])
            mixing.inputs[2].default_value=colour
            return mixing.outputs[0]
        wear=wash(n.outputs[0],0,shared._linear('#847867' if end=='F' else '#796D60'),1450,686)
        transfer=wash(wear,1,shared._linear('#14161A'),1680,676)
        polished=wash(principled.inputs['Roughness'].links[0].from_socket,1,(.35,.35,.35,1.),1450,173)
        matt=wash(polished,0,(.738,.738,.738,1.),1680,166)
        target.links.new(transfer,principled.inputs[0])
        target.links.new(matt,principled.inputs['Roughness'])
        principled.location=(1920,460)
        target.nodes['Material Output'].location=(2260,460)
        finishes['rubber.'+end]=shell


def resolve(ext):
    """Exact intersection of two circles through the shared torque links."""
    p=Vector(LOW)
    q=Vector(HIGH)+Vector((0.,ext))
    a,c=L_LO,L_HI
    d=(q-p).length
    w=(q-p)/d
    foot=.5*(d+(a*a-c*c)/d)
    return p+w*foot+Vector((-w.y,w.x))*sqrt(max(0,a*a-foot*foot))


def follow(ob,target):
    con=ob.constraints.new('COPY_LOCATION')
    con.name=TAG+'Pivot'
    con.target=target


def track(ob,target):
    con=ob.constraints.new('DAMPED_TRACK')
    con.name=TAG+'Torque'
    con.target=target
    con.track_axis='TRACK_Z'


def scissors(leg,oleo):
    """Aim the original four forgings and their pin, without altering their meshes,
    transforms or parentage. Top pin is on the gland, bottom rides the oleo."""
    knee=attach('Knee',oleo)
    upper={}; middle={}; outer={}; foot={}
    for s in (1,-1):
        foot[s]=attach('Lug.lo',oleo,p=(LOW[0],s*LINK_Y,LOW[1]))
        outer[s]=attach('Lug.outer',knee,p=(0,s*(LINK_Y-.005),0))
        upper[s]=attach('Lug.hi',leg,p=(HIGH[0],s*LINK_INNER,HIGH[1]-SLIDE))
        middle[s]=attach('Lug.mid',knee,p=(0,s*LINK_INNER,0))
    for item in list(oleo.children):
        if not item.name.startswith(base.PREFIX+'.'): continue
        suffix=item.name[len(base.PREFIX)+1:]
        x,y,z=item.location
        s=1 if y>0 else -1
        if suffix.startswith('Scissor.pin'):
            follow(item,attach('Hex.origin',knee,p=(0,y+s*KNEE_SLEEVE,0)))
        elif suffix.startswith('Crosspin') and x<-.3:
            follow(item,attach('Pin.origin',knee,p=(0,y,0)))
        elif suffix.startswith('Scissor'):
            if x<-.3:
                follow(item,middle[s])
                track(item,upper[s])
            else:
                follow(item,foot[s])
                track(item,outer[s])
    poses=[]
    for pivot,label in ((LOW,'Fork.bottom'),(HIGH,'Fork.top')):
        hp=attach(label,oleo if pivot==LOW else leg,
                p=(pivot[0],0,pivot[1]-(0 if pivot==LOW else SLIDE)))
        poses.append(hp)
        fork(hp,L_LO if pivot==LOW else L_HI,pivot==LOW)
    for b in range(130,int(base.RELEASE)+2):
        ext=base.extension(b)
        x,z=resolve(ext)
        knee.location=(x,0,z)
        knee.keyframe_insert('location',frame=b)
        for hp,(a,h) in zip(poses,(LOW,(HIGH[0],HIGH[1]+ext))):
            hp.rotation_euler.y=-math.atan2(z-h,x-a)
            hp.keyframe_insert('rotation_euler',index=1,frame=b)
    # Outside the stroke, pins must hold still. The boundary keys have zero slope.
    for ob in [knee]+poses:
        base.master(ob,True)
    elbow_hardware(knee)
    anchor_boss(leg,(HIGH[0],0,HIGH[1]-SLIDE),.059,.188)
    # Lower feet are set into the sides of the static trunnion cheek.
    saddle=Part()
    saddle.bush((LOW[0],0,LOW[1]),Y,-.213,.213,.059,'steel',44,.005)
    for sign in (1,-1):
        axis=(0,sign,0)
        saddle.bush((LOW[0],0,LOW[1]),axis,.21,.241,.066,'press',48,.003)
        saddle.bush((LOW[0],0,LOW[1]),axis,.239,.245,.035,'gun',32,.002)
    at=(LOW[0],0.,LOW[1])
    saddle.turn(at,Y,[(.238,.061),(.2411,.061),(.2417,.059,'steel'),
                (.242,.055),(.2417,.053),(.24,.052)],'press',52)
    saddle.turn(at,Y,[(.24,.043),(.242,.042),(.243,.039),
               (.243,.036),(.24,.033)],'stain',48)
    for a in (.52,3.67):
        q=(LOW[0]+.048*cos(a),.241,LOW[1]+.048*sin(a))
        saddle.bush(q,Y,-.0004,.001,.0046,'gun',14,.00023)
        saddle.bush(q,Y,.0007,.0019,.0032,'hinge',6,.0004,a)
    stud_lock(saddle,(LOW[0],.244,LOW[1]),.026,.335)
    safety_wire(saddle,(LOW[0]+.011,.254,LOW[1]-.016),(-.0599,.235,.0713),9)
    saddle.make('Trunnion.lugs',oleo)


def fork(parent,length,lower):
    """The forks are nested. Loft the machined channel and both its rolled
    edges continuously. Width diminishes near the two circular bosses."""
    m=Part()
    y0=LINK_Y if lower else LINK_INNER
    w=.050 if lower else .0405
    h=.050 if lower else .042
    # Section (across axle, depth, finish along following edge)
    # On each face the machined valley in the web stops before the flanges.
    section=[(-.80,-1.),(.80,-1.),(.92,-.976),(.989,-.926),(1.02,-.87),
             (1.02,-.818),(1.,-.763),(.955,-.73),(.923,-.665),(.913,-.59),
             (.913,.59),(.923,.665),(.955,.73),(1.,.763),(1.02,.818),
             (1.02,.87),(.989,.926),(.92,.976),(.80,1.),(-.80,1.),
             (-.926,.924),(-.999,.86),(-1.,-.86),(-.926,-.924)]
    n=len(section)
    rng=random.Random(SEED+int(lower))
    for s in (1,-1):
        y=s*y0
        for j in range(FORK_STEPS+1):
            t=j/FORK_STEPS
            u=.009+(length-.018)*t
            end=abs(2*t-1)
            spread=(.97+.23*end**3) if lower else (1.02+.265*end**4)
            spread*=1.-.118*max(0,1.-t*12)
            ww=w*(1.+.047*end**2)
            center=y-(s*.005*max(0,1.-(1.-t)*6) if lower else 0)
            start=len(m.v)
            for v,k in section:
                m.v.append((u,center+s*v*ww,h*k*spread))
            if not j: continue
            for i in range(n):
                a=start+i; b=start+(i+1)%n
                mat='press' if not lower else 'steel'
                if i==9: mat='Lower.web' if lower else 'Upper.web'
                if i in (1,2,15,16,17): mat='dural'
                if i in (3,4,14,15) and (i>=14 or lower):
                    mat='burnish'
                if i in (7,11): mat='stain'
                q=(a-n,b-n,b,a)
                m.face(q if s>0 else q[::-1],mat,i not in (0,9,18,21))
        # Three short, scuffed shoulders. Terminate before either bearing.
        if s==1:
            for d in ((-1,1) if lower else (1,)):
                for q in range(5):
                    t=.23+rng.random()*.38
                    points=[]
                    for k in range(5):
                        z=t+.018*k
                        lp=(.97+.23*abs(2*z-1)**3) if lower else (1.02+.265*abs(2*z-1)**4)
                        points.append((.009+(length-.018)*z,
                              y+1.015*w*(1.+.047*abs(2*z-1)**2),d*h*lp*(.805+.015*q)))
                    m.pipe(points,.00074,'bright' if q%3 else 'stain',5)
        if lower:
            p=(.096,y,.004)
            m.bush(p,(0,s,0),.041,.048,.0158,'gun',24,.0012)
            m.bush(p,(0,s,0),.046,.055,.012,'zinc',6,.0011,.05)
            m.bush(p,(0,s,0),.053,.058,.006,'steel',14,.0006)
    if lower:
        # Grease nipple interrupting the broad, otherwise unbroken web.
        p=(.096,y0,.004)
        m.turn(p,Y,[(.057,.0055),(.059,.0063),(.06,.005),(.063,.0049),
               (.065,.0061),(.067,.0061),(.069,.0043),(.069,.0026)],'zinc',20)
        m.bush(p,Y,.066,.069,.003,'weep',14,.00063)
    m.make('Torque.flanges',parent)


def stud_lock(m,p,rad,theta):
    """Split collet at the oil end of a hinge bolt, headed with a witness dab."""
    m.bush(p,Y,0,.003,rad,'weep',32,.0006)
    m.bush(p,Y,.002,.012,.89*rad,'zinc',6,.0015,theta)
    m.bush(p,Y,.011,.018,rad*.56,'press',24,.0013)
    m.bush(p,Y,.018,.0185,rad*.31,'gun',12,.0002)
    m.bush(p,Y,.0184,.019,rad*.19,'steel',8,.0001)
    a=theta+.45
    p1=Vector(p)+Vector((rad*.62*cos(a),.0119,rad*.62*sin(a)))
    p2=Vector(p)+Vector((rad*.79*cos(a),.0125,rad*.79*sin(a)))
    p3=Vector(p)+Vector((rad*.97*cos(a),.0022,rad*.97*sin(a)))
    m.pipe((p1,p2,p3),.0015,'primer',7)


def safety_wire(m,a,b,count=14):
    """A double-twist, the cut ends tucked under the next flat."""
    p,q=Vector(a),Vector(b)
    w,x,y=_plane(q-p)
    for s in (-1,1):
        path=[]
        for i in range(count*5+1):
            t=i/(count*5)
            phase=t*count*tau
            mid=p.lerp(q,t)+Vector((.002,.0012,-.003))*sin(pi*t)
            path.append(mid+s*.00085*(x*cos(phase)+y*sin(phase)))
        m.pipe(path,.00079,'bright',6)


def elbow_hardware(knee):
    m=Part()
    m.bush(ZERO,Y,-.078,.078,.079,'press',40,.004)
    for s in (-1,1):
        axis=(0,s,0)
        # Wide outer bearing over the ends of the lower pair. Keep the
        # original hex heads on the outer shoulders.
        m.turn(ZERO,axis,[(.111,.077),(.116,.082),(.122,.082,'weep'),(.129,.08),
            (.135,.081,'steel'),(.139,.082),(.143,.083),(.212,.083),(.217,.082),
            (.222,.08,'bright'),(.224,.078),(.227,.076)],'press',56)
        m.bush(ZERO,axis,.215,KNEE_SLEEVE+.156,.08,'steel',48,.002)
        m.turn(ZERO,axis,[(.059,.072),(.064,.079),(.092,.079,'steel'),
                 (.096,.078),(.108,.077),(.146,.077,'dural'),(.149,.078),
                 (.151,.079),(.156,.079),(.16,.074,'stain'),(.16,.057),
                 (.159,.054),(.154,.052)],'press',52)
        m.turn(ZERO,axis,[(.081,.078),(.083,.081),(.086,.081),(.089,.078)],'weep',40)
        q=(0,KNEE_SLEEVE*s,0)
        m.bush(q,axis,.155,.166,.073,'Knee.grit',48,.002)
        m.bush(q,axis,.165,.168,.058,'weep',36)
        m.bush(q,axis,.165,.182,.054,'Knee.grit',6,.003)
        m.bush(q,axis,.18,.184,.034,'bright',32)
        m.bush(q,axis,.182,.187,.030,'steel',32)
        m.bush(q,axis,.186,.192,.014,'zinc',6,.0015,.51)
        m.bush(q,axis,.191,.193,.008,'gun',10)
    # The outer hex is peened on a flat, safetied against loosening.
    m.pipe([(-.03,.267,-.017),(-.034,.2656,-.02),(-.038,.2654,-.023),
            (-.04,.2631,-.024),(-.041,.257,-.025),(-.041,.253,-.025)],.00163,'primer',7)
    m.bush((.045,0,-.043),Y,.245,.251,.0083,'gun',16,.0005)
    m.bush((.045,0,-.043),Y,.25,.2575,.0069,'zinc',6,.0007)
    m.bush((.045,0,-.043),Y,.257,.260,.0035,'steel',12,.00041)
    safety_wire(m,(.039,.2654,-.012),(.045,.2566,-.043),6)
    # Grease behind the lock shoulder and a countersunk access in the stud.
    m.turn(ZERO,Y,[(.246,.072),(.2495,.071),(.25,.069),(.2488,.067)],'stain',48)
    m.turn(ZERO,Y,[(.27,.027),(.2706,.026),(.2705,.022),(.2695,.021)],'Knee.grit',44)
    m.bush(ZERO,Y,.275,.2766,.0068,'black',6,.00037,.17)
    m.bush(ZERO,Y,.2764,.2768,.0046,'steel',12,.00013)
    for a,u in ((1.12,.18),(2.45,.07),(4.91,.36)):
        arc_xz(m,.0226,.27068,a,u,.002,'weep',9)
    m.make('Knee.collars',knee)


def anchor_boss(parent,p,r,end):
    m=Part()
    m.bush(ZERO,Y,-end,end,r,'press',40,.004)
    # The load goes into a broad central lug between the inner fork arms.
    # Its underside clears the moving chrome, even at full compression.
    m.turn(ZERO,Y,[(-.041,.058),(-.041,.065,'weep'),(-.04,.068),
                    (-.034,.07),(-.032,.077),(-.025,.083),(.026,.083),
                    (.032,.078),(.034,.071),(.039,.068,'weep'),
                    (.041,.066),(.041,.058)],'steel',48)
    for s in (-1,1):
        axis=(0,s,0)
        m.bush(ZERO,axis,end-.028,end-.012,r*1.09,'steel',32)
        m.bush(ZERO,axis,end-.013,end-.008,r*1.06,'weep',32)
        m.bush(ZERO,axis,end-.002,end+.004,r*.81,'stain',32)
        bolt(m,(0,s*(end+.004),0),axis,.026,'dural',.28,True)
    for i in range(3):
        t=end+.025+i*.0032
        m.turn(ZERO,Y,[(t,.012),(t+.0013,.0135),(t+.0024,.0122)],'steel',24)
    m.bush(ZERO,Y,end+.038,end+.0416,.0075,'press',12,.0004)
    m.bush(ZERO,Y,end+.0412,end+.042,.0049,'black',6,.0001,.08)
    m.turn(ZERO,Y,[(end,.044),(end+.004,.044),(end+.005,.043),
           (end+.005,.04),(end+.003,.039)],'steel',48)
    m.make('Bush.ends',parent,p)

# Localised stains in contact with real fasteners and seals. Bake scalar
# coverage in part coordinates once at build time. No image files required.
def grime_print(name,under,box,res,seed,pattern,colour,rough):
    import numpy as np
    rng=np.random.default_rng(seed)
    w,h=res
    x0,z0,x1,z1=box
    u,v=np.linspace(0.,1.,w),np.linspace(0.,1.,h)
    x=(x0+u*(x1-x0))[None,:]
    z=(z0+v*(z1-z0))[:,None]
    def noise(rows,cols):
        # Random field sampled on two separate spacings.
        data=rng.normal(0.,1.,(rows+1,cols+1))
        a=np.array([np.interp(u*cols,np.arange(cols+1),line) for line in data])
        return np.array([np.interp(v*rows,np.arange(rows+1),line) for line in a.T]).T
    fine=noise(h-1,w-1)
    mid=noise(h//8,w//8)
    cloud=noise(h//32,w//32)
    stain=pattern(np,x,z,fine,mid,cloud)
    stain=np.clip(stain*(1.+.22*fine+.23*mid+.14*cloud),0.,.94)
    rgba=np.zeros((h,w,4),dtype=np.float32)
    rgba[:,:,:3]=stain[:,:,None]; rgba[:,:,3]=1.
    img=bpy.data.images.new(TAG+name,width=w,height=h,alpha=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    m=finishes[under].copy()
    m.name=TAG+name
    t=m.node_tree
    def node(s,x,y):
        n=t.nodes.new('ShaderNode'+s)
        n.location=(x,y)
        return n
    link=t.links.new
    tc=node('TexCoord',-1250,915)
    sep=node('SeparateXYZ',-1030,904)
    link(tc.outputs['Object'],sep.inputs[0])
    uv=node('CombineXYZ',-635,920)
    for i,(j,lo,hi) in enumerate(((0,x0,x1),(2,z0,z1))):
        n=node('Math',-819,1070-210*i)
        n.operation='MULTIPLY_ADD'
        link(sep.outputs[j],n.inputs[0])
        n.inputs[1].default_value=1./(hi-lo)
        n.inputs[2].default_value=-lo/(hi-lo)
        link(n.outputs[0],uv.inputs[i])
    mask=node('TexImage',-417,898)
    link(uv.outputs[0],mask.inputs[0])
    mask.image=img
    mask.interpolation='Linear'
    mask.extension='CLIP'
    bs=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    bs.location=(304,250)
    next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL').location=(624,250)
    for i,(k,c) in enumerate((('Base Color',shared._linear(colour)),('Roughness',(rough,)*3+(1.,)))):
        old=bs.inputs[k]
        mix=node('MixRGB',43,694-360*i)
        link(mask.outputs[0],mix.inputs[0])
        if old.is_linked: link(old.links[0].from_socket,mix.inputs[1])
        else: mix.inputs[1].default_value=old.default_value
        mix.inputs[2].default_value=c
        link(mix.outputs[0],old)
    finishes[name]=m


def trailing(np,x,z,fine,mid,cloud):
    # The lower trailing corner is close enough for the pips to read.
    dep=z+1.38
    k=.39*np.exp(-dep/.027)
    # Broad, dirty drag at both the bonded edge and the turned-under lip.
    # The wash behind the drain fans out towards the trailing edge.
    k=k+.31*np.exp(-np.square((np.abs(x)-.555)/.022))*(.75+.23*cloud)
    k+=.25*np.exp(-np.square((dep-.084)/.014))
    k+=.09*np.exp(-np.square((dep-.891)/.023))
    k+=.068*np.exp(-np.square((x+.441)/.041))
    for a,h,length,w,amount in ((-.454,.041,.706,.023,.51),(-.47,.054,.477,.007,.63),
            (.043,.173,.491,.032,.34),(.344,.27,.223,.011,.42),(-.38,.606,.69,.018,.22),
            (-.219,.981,.705,.014,.13),(-.497,1.523,.879,.027,.17)):
        f=(x-a)/length
        onset=f.clip(0.,1.)
        v=(dep-h+.023*f+.005*cloud+.0011*mid)/(w*(.54+1.45*onset))
        k+=amount*np.exp(-v*v)*np.clip(29*f,0.,1.)*(1.-onset)
    # Fastener heads sit in old sealant. Scuffs concentrate at the bottom.
    for a,h in ((.341,.27),(-.39,.605),(-.21,.99)):
        rr=np.hypot(x-a,dep-h)
        k+=.35*np.exp(-np.square(rr/.031))+.19*np.exp(-np.square((rr-.021)/.012))
    k+=.06*np.clip(1.-dep/.81,0,1)*(1.+.64*cloud+.3*mid)
    for i,c in enumerate(DOOR_STUDS):
        dx=x-(c-.04)
        dz=dep-.055
        d=np.hypot(dx,dz)
        k=k+.15*np.exp(-np.square((d-.007)/.004))
        if i in (0,4,6,7):
            a=dx/(.099 if i!=6 else .185)
            stripe=np.exp(-np.square((dz+.037*dx+.0012*cloud+.0005*mid)/(.005*(.93+.55*a.clip(0.,2.)))))
            k+=np.clip(1.-a,0,1)*np.clip(a*31.,0,1)*stripe*(.44 if i==6 else .23)
    for x0,y0,width in ((.217,.029,.244),(-.56,.035,.182),(.385,.021,.199)):
        f=(x-x0)/width
        k+=.19*np.exp(-np.square((dep-y0+.024*(x-x0)+.001*mid)/.0027))*np.clip(4.*f*(1.-f),0.,1.)
    return k


def pin_oil(np,x,z,fine,mid,cloud):
    rr=np.hypot(x,z)
    stain=.81*np.exp(-np.square((rr-.076)/.008))+.63*np.exp(-np.square((rr-.114)/.005))
    stain+=.46*np.exp(-np.square((rr-.101+.001*mid)/.004))*np.clip(-.28+np.sin(x*59.-.71),0.,1.)
    for j,(c,s) in enumerate(ring_points(PIN_STUDS,.174)):
        u=x-.093*c; v=z-.093*s
        d=np.hypot(u,v)
        stain+=.65*np.exp(-np.square((d-.013)/.005))
        if j in (1,3,5):
            u=u+v*.18+.0018*cloud+.0006*mid
            stain+=.78*np.exp(-np.square(u/.007)-np.square((v+.017)/.02))
    return stain


def lower_oil(np,x,z,fine,mid,cloud):
    stain=.65*np.exp(-np.square((z-.232)/.024))
    for i,(a,h) in enumerate(((.117,.087),(.092,.054),(-.092,.058),(.006,.029))):
        v=(.241-z)/(h*1.18)
        u=x-a-.011*v+.002*cloud+.0005*mid
        stain=stain+.81*np.exp(-np.square(u/(.012 if i else .014)))*np.clip(1.-v*.88,0.,1.)
        stain+=.41*np.exp(-np.square((u-.007)/.0027))*np.clip(1.-v*.77,0.,1.)
    return stain


def lap_wear():
    """Wipe marks and fine scoring. Restrict them to stationary alloy and
    the non-spinning links. One roughness map, no photographed base colour."""
    import assets
    surface=bpy.data.images.load(assets.path('acg_metal007','rough'),check_existing=False)
    surface.name=TAG+'Fine.scoring'
    surface.colorspace_settings.name='Non-Color'
    surface.pack()
    for j,key in enumerate(('Ring.oil','Gland.traces','Lower.web','Upper.web','Beam.dirt',
                            'press','steel','forged','dural','Knee.grit')):
        tree=finishes[key].node_tree
        bs=tree.nodes['Principled BSDF']
        def add(node,x,y):
            o=tree.nodes.new('ShaderNode'+node)
            o.location=(x,y)
            return o
        link=tree.links.new
        tc=next(n for n in tree.nodes if n.type=='TEX_COORD')
        scale=add('VectorMath',-974,-787)
        scale.operation='MULTIPLY_ADD'
        scale.inputs[1].default_value=(1.9+.05*j,)*3
        scale.inputs[2].default_value=(.112*j,.527*j,.376*j)
        link(tc.outputs['Object'],scale.inputs[0])
        source=add('TexImage',-726,-790)
        source.image=surface
        source.projection='BOX'
        source.projection_blend=.25
        link(scale.outputs[0],source.inputs[0])
        scratch=add('MapRange',-402,-760)
        for k,v in enumerate((.088,.295,0.,.59)):
            scratch.inputs[1+k].default_value=v
        link(source.outputs[0],scratch.inputs[0])
        for i,(k,value) in enumerate((('Base Color',shared._linear('#312C27')),
                                  ('Roughness',(.61,.61,.61,1.)))):
            old=bs.inputs[k]
            blot=add('MixRGB',416,672-330*i)
            link(scratch.outputs[0],blot.inputs[0])
            link(old.links[0].from_socket,blot.inputs[1])
            blot.inputs[2].default_value=value
            link(blot.outputs[0],old)
        bump=add('Bump',81,-316)
        bump.invert=True
        bump.inputs['Distance'].default_value=.00049
        bump.inputs['Strength'].default_value=.39
        link(source.outputs[0],bump.inputs['Height'])
        link(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
        link(bump.outputs[0],bs.inputs['Normal'])
        bs.location=(745,301)
        tree.nodes['Material Output'].location=(1107,301)


def web_oil(lower):
    # Oil gathers against the fillets at each side of a milled channel.
    # The bearing eye previously ran with a wider washer at one end.
    def pattern(np,x,z,fine,mid,cloud):
        reach=L_LO if lower else L_HI
        hw=.0305 if lower else .027
        width=hw*(1.+.22*(2*x/reach-1.)**4)
        a=np.abs(z+.0004*mid)
        shade=.36*np.exp(-((a-width)/.0033)**2)+.08*np.exp(-((a-width)/.0092)**2)
        for x0,rad in ((0.,.067 if lower else .064),(reach,.081)):
            r=np.hypot(x-x0,z)
            age=.69*np.exp(-((r-rad)/.011)**2)+.23*np.exp(-((r-rad)/.027)**2)
            shade+=age+.33*np.exp(-((r-rad-.016+.0005*mid)/.0019)**2)
        if lower:
            shade+=.68*np.exp(-((np.hypot(x-.096,z-.004)-.015)/.0034)**2)
            shade+=.58*np.exp(-((z-.005-.21*(x-.096)+.001*mid)/.007)**2-((x-.103)/.035)**2)
        return shade
    return pattern


def beam_dirty(np,x,z,fine,mid,cloud):
    h=z+.254
    stain=.59*np.exp(-((np.abs(h)-.05)/.006)**2)
    stain=stain+.32*np.exp(-((np.abs(x-.11*h)-.11)/.009)**2)
    stain+=.53*np.exp(-((np.hypot(np.abs(x)-.206,h)-.05)/.013)**2)
    for i,(x0,z0) in enumerate(((-.046,-.269),(-.012,-.26),(.049,-.251))):
        u=x-x0
        v=z-z0
        stain+=.65*np.exp(-((np.hypot(u,v)-.009)/.0048)**2)
        stain+=.53*np.exp(-((u+.16*v+.0008*cloud+.0004*mid)/.004)**2-((v+.014)/.019)**2)
    stain+=.28*np.exp(-((x+.005)/.006)**2)
    return stain


def knee_grease(np,x,z,fine,mid,cloud):
    radius=np.hypot(x,z)
    shade=.61*np.exp(-((radius-.054)/.006)**2)+.63*np.exp(-((radius-.072)/.004)**2)
    shade+=.51*np.exp(-((radius-.034)/.005)**2)
    u=x+.24*z+.0011*cloud
    return shade+.62*np.exp(-((u-.033)/.015)**2-((z+.035)/.054)**2)


def wear():
    finishes['white']=shared.finish('white',TAG+'Enamel')
    grime_print('Door.streaks','white',(-.576,-1.38,.576,.54),(640,1024),SEED,trailing,'#4C4943',.53)
    for lower in (True,False):
        grime_print('Lower.web' if lower else 'Upper.web','forged' if lower else 'press',
                    (-.002,-.07,.444,.07),(570,182),SEED+7+int(lower),
                    web_oil(lower),'#24211D',.296)
    grime_print('Knee.grit','press',(-.09,-.09,.09,.09),(264,264),SEED+12,knee_grease,'#211F1C',.272)
    grime_print('Beam.dirt','steel',(-.33,-.328,.33,-.18),(780,176),SEED+15,beam_dirty,'#1F1E1C',.332)
    grime_print('Ring.oil','dural',(-.12,-.12,.12,.12),(500,500),SEED+1,pin_oil,'#282624',.28)
    grime_print('Gland.traces','press',(-.17,-.01,.17,.29),(432,384),SEED+2,lower_oil,'#292828',.25)


def replace_finish(ob,key):
    ob.material_slots[0].link='OBJECT'
    ob.material_slots[0].material=finishes[key]


def pressure_stencil(m,sign):
    # Shallow maintenance legend, distressed red oxide on the outer enamel.
    # Vector strokes in a three-by-five grid with the stencil bridges left in.
    glyph={'N':'c0e2','E':'20ce/67','P':'c02/586','A':'c318be/68','S':'2068/bec',
           'O':'9315/8bd9','U':'09db2','R':'c02/586/7e'}
    def stroke(ch,x,h):
        def xy(c):
            k=int(c,16)
            u=(k%3)*.0086+x
            return (u if sign<0 else .324-u,h-(k//3)*.0086)
        for run in glyph[ch].split('/'):
            for first,last in zip(run,run[1:]):
                x0,z0=xy(first)
                x1,z1=xy(last)
                m.box(((x0+x1)*.5,.31583*sign,(z0+z1)*.5),
                    (hypot(x1-x0,z1-z0)+.00089,.00052,.0041),'oxide',math.atan2(z1-z0,x1-x0))
    for word,h in (('NE PAS',-1.996),('POUSSER',-2.051)):
        for j,ch in enumerate(word):
            if ch!=' ':
                x=.066+(.012 if len(word)==6 else 0)+j*.029
                stroke(ch,x,h)
    m.box((.162,sign*.31585,-2.1),(.206,.00037,.004),'oxide')


def fairing_inside(leg,sign):
    # Rolled stringers riveted between the two long rails on the liner.
    # The narrow section leaves the back of the leg and both existing stays free.
    m=Part()
    for j in range(8):
        z=-2.383+.277*j
        for x,w in ((-.436,.056),(.032,.804),(.506,.055)):
            m.box((x,sign*.23,z),(w,.014,.048),'forged')
            m.box((x,sign*.221,z+.011),(w,.008,.009),'pewter')
    # Three hinge knuckles on the aft margin. A dust-dark line behind the seal.
    for z in (-2.29,-1.315,-.462):
        m.box((.51,sign*.226,z),(.066,.028,.166),'press')
        p=(.524,sign*.211,z)
        m.bush(p,Z,-.096,.096,.012,'steel',14,.0017)
        for i in (-1,0,1):
            m.bush(p,Z,.053*i-.024,.053*i+.024,.019,'hinge' if i else 'dural',14)
    m.box((.568,sign*.261,-1.492),(.024,.013,2.011),'gun')
    m.make('Door.channels',leg)


def fairing_joints(leg,sign):
    m=Part()
    axis=(0,sign,0)
    # Slip joint in the cladding, with one thin welt of raised enamel.
    for z in (-2.446,-1.639):
        m.box((.04,sign*.31568,z),(1.104,.00052,.005),'smear')
        m.box((.04,sign*.31583,z+.005),(1.104,.00078,.005),'paint')
    for x in (-.486,.556):
        m.box((x,sign*.31576,-1.57),(.004,.00064,1.747),'smear')
    for x,z in ((.381,-2.26),(-.35,-1.925),(-.17,-1.54)):
        p=(x,.3155*sign,z)
        m.bush(p,axis,-.0004,.0007,.021,'smear',18,.0003)
        m.bush(p,axis,.00046,.0015,.015,'hinge',16,.00061)
        m.box((x,.317*sign,z),(.021,.00041,.003),'gun',.89+1.33*z)
    # A shallow access plug with a dark rubber seating and a retaining screw.
    p=(-.245,.3155*sign,-2.287)
    for depth,r,key in ((.0015,.076,'smear'),(.0022,.071,'steel'),(.0037,.065,'paint')):
        m.bush(p,axis,depth-.0019,depth,r,key,36,.00054)
    for j,(c,s) in enumerate(ring_points(4,.44)):
        m.bush((p[0]+.05*c,p[1],p[2]+.05*s),axis,.0034,.0046,.006,
               'hinge' if j!=2 else 'steel',10,.00035)
    m.bush(p,axis,.0035,.0047,.012,'smear',16)
    for k in range(6):
        x=-.399+.18*k
        m.bush((x,sign*.3155,-1.669),axis,-.0003,.001,.009,'hinge',10,.0005)
    pressure_stencil(m,sign)
    m.make('Door.service',leg)
    fairing_inside(leg,sign)


def fairing(leg,sign):
    panel=next(o for o in leg.children if o.name.startswith(base.PREFIX+'.Leg.fairing'))
    replace_finish(panel,'Door.streaks')
    m=Part()
    axis=(0,sign,0)
    studs=[(x,-2.475) for x in DOOR_STUDS]
    studs.extend((x,h) for h in (-2.39,-2.27,-2.14,-2.02) for x in (-.47,.556))
    for j,(x,h) in enumerate(studs):
        p=(x,sign*.31548,h)
        if j in (1,6,7,8,9):
            m.turn(p,axis,[(-.0005,.0081),(.00032,.0081),(.0006,.0074),
                           (.00057,.0061),(-.0001,.0059)],'smear',16)
            m.bush(p,axis,-.001,.00041,.0064,'paint',16,.0002)
            t=j*2.424
            m.box((x,sign*.31603,h),(.0093,.00032,.0014),'stain',t)
        else:
            m.bush(p,axis,-.001,.00058,.0047,'paint',16,.00047)
    # Lower return strip, punched drain on the aft side.
    m.box((.04,sign*.31561,-2.445), (1.057,.00055,.0013),'smear')
    m.box((.04,sign*.31585,-2.4466), (1.057,.00055,.0014),'paint')
    for t,h in ((.505,-2.495),(-.398,-2.497)):
        m.bush((t,sign*.3156,h),axis,-.002,.0006,.0068,'smear',16,.0003)
        m.bush((t,sign*.3156,h),axis,.00051,.00071,.0046,'gun',16,.00006)
    m.make('Door.lower',leg)
    fairing_joints(leg,sign)

# Flexible pressure lines with a constant neutral fibre length. The curves
# leave the ferrules tangentially. All calculations are at build time.
def bezier(p0,p1,p2,p3,n):
    a,b,c,d=map(Vector,(p0,p1,p2,p3))
    out=[]
    for j in range(n+1):
        t=j/n
        u=1-t
        out.append((u*u*u)*a+(3*t*u*u)*b+(3*t*t*u)*c+(t*t*t)*d)
    return out


def path_length(path):
    return sum((b-a).length for a,b in zip(path,path[1:]))


def line_ends(i,sign):
    a=(.247,sign*(.02+i*.076),-2.668+i*.004)
    b=(.211,sign*(.016+i*.076),.178+.015*i)
    return Vector(a),Vector(b)


def loop_points(i,sign,ext):
    a,b=line_ends(i,sign)
    a.z+=SLIDE+ext
    lo=.02; hi=.72
    for _ in range(16):
        q=(lo+hi)/2
        path=bezier(a,a+Vector((q*1.11,sign*.010,-.006)),
                       b+Vector((q*.88,-sign*.009,-.022)),b,LOOP_RES)
        if path_length(path)<LOOP_LENGTH[i]: lo=q
        else: hi=q
    return path


def ferrules(m,x,axis,drip=False):
    m.bush(x,axis,-.086,-.059,.0235,'stain',22,.0015)
    m.bush(x,axis,-.071,-.066,.024,'weep',22,.0006)
    m.bush(x,axis,-.064,-.039,.026,'press',6,.0023,.21)
    m.bush(x,axis,-.04,-.032,.0185,'gun',18,.0006)
    m.bush(x,axis,-.0325,-.016,.0229,'zinc',6,.0011,.45)
    m.bush(x,axis,-.017,-.012,.0167,'black',24,.001)
    m.bush(x,axis,-.013,.002,.0179,'dural',24,.001)
    m.bush(x,axis,-.011,-.008,.0183,'steel',20,.0008)
    m.bush(x,axis,-.004,-.002,.0183,'steel',20,.00045)
    if drip:
        m.turn(x,axis,[(-.041,.024),(-.04,.024),(-.036,.021),(-.035,.017)],'weep',24)
        m.pipe([Vector(x)+Vector((u,.011,-.016+z)) for u,z in
                ((-.048,0),(-.043,-.002),(-.041,-.004),(-.040,-.006))],.0024,'weep',8)


def guarded_line(path,r,i):
    """Wrap the hose jacket with crimp ferrules and anti-chafe sleeves.
    Distance measured along the hose so each crimp stays on the same fibres."""
    m=Part()
    m.pipe(path,r,'woven',14)
    lengths=[0.]
    for a,b in zip(path,path[1:]):
        lengths.append(lengths[-1]+(b-a).length)
    def at(d):
        for j in range(len(path)-1):
            if lengths[j+1]>=d:
                return path[j].lerp(path[j+1],(d-lengths[j])/(lengths[j+1]-lengths[j]))
        return path[-1]
    def hose_axes(d):
        axis=(at(d+.003)-at(d-.003)).normalized()
        u=(Vector(Y)-axis*axis.y).normalized()
        return u,u.cross(axis)
    def wrap(lo,hi,radius,mat,n=4):
        # Reference the axle direction to keep the jacket's seam down one
        # side. Bent and extended poses use the same circumferential origin.
        for j in range(n+1):
            b=len(m.v)
            d=lo+(hi-lo)*j/n
            center=at(d)
            u,v=hose_axes(d)
            m.v.extend(tuple(center+(u*c+v*s)*radius) for c,s in ring_points(12))
            if j: m.join(b-12,b,12,mat,True)
    for u in (0,1):
        def strip(start,end,radius,mat):
            a,b=(start,end) if u==0 else (lengths[-1]-end,lengths[-1]-start)
            wrap(a,b,radius,mat)
        tip=.056 if u else .067
        strip(.0001,.037,r+.00245,'press')
        strip(.032,tip,r+.0015,'black')
        for j in (0,1,2):
            d=.007+j*.009
            strip(d,d+.0039,r+.00284,'gun' if j!=1 else 'dural')
        strip(tip-.004,tip,r+.002,'stain')
    if i==1:
        # One replacement line carries the remains of a pale inspection wrap.
        wrap(.112,.16,r+.001,'canvas')
        wrap(.123,.128,r+.00165,'oxide')
        wrap(.132,.135,r+.0014,'stain')
        wrap(.150,.156,r+.0016,'rub')
        # Chafing near the rear brace. The thin guard spirals on the outer
        # hose only. All the wraps follow the arc length through extension.
        wrap(.30,.47,r+.0016,'sheath',16)
        for d in (.300,.458):
            wrap(d,d+.012,r+.00245,'gun')
            wrap(d+.002,d+.009,r+.00287,'hinge')
        pts=[]
        for j in range(241):
            d=.311+j*.148/240
            angle=tau*j/12
            u,v=hose_axes(d)
            pts.append(at(d)+(u*cos(angle)+v*sin(angle))*(r+.00152))
        m.pipe(pts,.00121,'wire',6)
        # Remnant of a faded lay stripe on the rubber jacket near the crimp.
        for j in range(24):
            d=.554+j*.0081
            u,v=hose_axes(d)
            theta=.32-.62*sin(5*d)
            a=len(m.v)
            for t in (theta-.123,theta+.123+.03*cos(11*j)):
                m.v.append(tuple(at(d)+(u*cos(t)+v*sin(t))*(r+.00032)))
            if j and j not in (4,5,12,20):
                m.face((a-2,a,a+1,a-1),'sleeve',True)
    else:
        wrap(.222,.315,r+.0014,'black')
        wrap(.224,.234,r+.0022,'steel')
        wrap(.302,.313,r+.0023,'press')
        wrap(.532,.577,r+.00135,'sleeve')
        wrap(.533,.539,r+.00187,'gun')
        wrap(.549,.564,r+.00195,'stain')
        wrap(.569,.575,r+.002,'steel')
    return m


def line_shiver(ob,keys,i,sign):
    """A little lateral flex. Both crimps stay still. Damps as load comes off."""
    # Shape offsets sum independently with the extension poses.
    wave=keys.key_blocks[-1]
    wave.slider_min=-1.
    basis=keys.key_blocks[0]
    a,b=line_ends(i,sign)
    for j,p in enumerate(wave.data):
        v=basis.data[j].co
        # Opposing excursions above and below the bight keep the ends
        # still at both crimps. The tilt is visible in the broadside view.
        t=max(0.,min(1.,(v.z-b.z-.021)/(SLIDE+a.z-b.z-.042)))
        amount=sin(t*pi)**2
        p.co=v+amount*Vector((.010*sin(tau*t),.006*sign,-.0019))
    # The return bend compensates for oscillation. Solve for the small
    # transverse shift that holds the neutral fibre length at each key,
    # using the gradient of the sum of the segment lengths.
    import numpy as np
    ease=ob.shape_key_add(name=TAG+'Takeup',from_mix=False)
    ease.slider_min=-1.
    for j,p in enumerate(ease.data):
        v=basis.data[j].co
        t=max(0.,min(1.,(v.z-b.z-.021)/(SLIDE+a.z-b.z-.042)))
        p.co=v+Vector((.0035*sin(t*pi)**2,0.,0.))
    def segments(key):
        coords=np.empty(3*len(key.data),dtype=np.float32)
        key.data.foreach_get('co',coords)
        path=coords[:3*14*(LOOP_RES+1)].reshape(-1,14,3).mean(axis=1,dtype=np.float64)
        return np.diff(path,axis=0)
    poses=[segments(keys.key_blocks[j]) for j in range(POSES+1)]
    flutter=segments(wave)-poses[0]
    shift=segments(ease)-poses[0]
    seed=.88+2.28*i+.73*sign
    for f in range(-2,284):
        # Several small, incommensurate modes, higher displacement mid-roll.
        amp=(.73+.14*sin(.14*f+seed)+.11*base.smooth(155,188,f))*(1-.61*base.smooth(188,208,f))
        wave.value=amp*(.52*sin(1.32*f+seed)+.31*sin(.627*f+seed*2.)+.17*cos(.213*f))
        wave.keyframe_insert('value',frame=f)
        t=base.extension(f)*POSES/base.STROKE
        j=min(POSES-1,int(t))
        v=poses[j]+(t-j)*(poses[j+1]-poses[j])+wave.value*flutter
        lengths=np.linalg.norm(v,axis=1)
        gradient=np.sum(v*shift/lengths[:,None])
        ease.value=(LOOP_LENGTH[i]-lengths.sum())/gradient
        ease.keyframe_insert('value',frame=f)


def slide_loop(oleo,leg,i,sign):
    a,b=line_ends(i,sign)
    top=Part()
    ferrules(top,a,X)
    top.make('Hose.gland',leg)
    foot=Part()
    ferrules(foot,b,X,True)
    foot.make('Hose.tee',oleo)
    r=.0134 if i==0 else .0128
    def bent(ext):
        path=loop_points(i,sign,ext)
        return guarded_line(path,r,i)
    ob=bent(0.).make('Flex.return' if i else 'Flex.feed',oleo)
    ob.shape_key_add(name='GEAR_Loaded')
    keys=ob.data.shape_keys
    keys.name=TAG+'Pressure.bend'
    for j in range(1,POSES+1):
        k=ob.shape_key_add(name=TAG+'Open.%02d'%j,from_mix=False)
        for p,v in zip(k.data,bent(base.STROKE*j/POSES).v): p.co=v
        for b in range(130,int(base.RELEASE)+2):
            x=base.extension(b)*POSES/base.STROKE
            if abs(j-x)<2. or b in (130,131,int(base.RELEASE),int(base.RELEASE)+1):
                k.value=max(0.,1.-abs(j-x))
                k.keyframe_insert('value',frame=b)
    ob.shape_key_add(name=TAG+'Shiver',from_mix=False)
    line_shiver(ob,keys,i,sign)
    base.master(keys,True)


def clamp_block(oleo,leg,sign):
    top=Part()
    top.box((.144,.107*sign,-2.664),(.078,.071,.071),'press')
    top.make('Union.mount',leg,bevel=.008)
    top=Part()
    top.box((.115,.053*sign,.189),(.082,.159,.084),'steel')
    top.make('Tee.mount',oleo,bevel=.009)
    m=Part()
    # Leave a full washer's seat outside the barrel and inside the bevel.
    for u in (.125,.163):
        bolt(m,(u,.1425*sign,-2.664),(0,sign,0),.0095,'zinc',u*9,True)
    m.make('Mount.studs',leg)
    tee=Part()
    # Bleed screw, concealed return port, and a weathered phosphate elbow.
    for x,h in ((.096,.205),(.139,.169)):
        bolt(tee,(x,.133*sign,h),(0,sign,0),.009,'press',x*17)
    p=(.133,.132*sign,.207)
    tee.bush(p,(0,sign,0),-.002,.007,.0114,'weep',24)
    tee.bush(p,(0,sign,0),.005,.016,.010,'zinc',6,.0014,.43)
    tee.bush(p,(0,sign,0),.015,.021,.005,'steel',18)
    tee.bush(p,(0,sign,0),.019,.024,.0038,'gun',16)
    # A thin lanyard loops back to the block from the dust cap, away
    # from the shaft, on the side away from the working face of the seal.
    axis=(0,sign,0)
    tee.bush(p,axis,.022,.026,.0066,'steel',16,.00044)
    tee.bush(p,axis,.024,.032,.0079,'oxide',18,.001)
    t=(.098,.139*sign,.203)
    tether=bezier(t,(.072,.16*sign,.161),(.158,.172*sign,.148),
                   (.133,.156*sign,.204),18)
    tee.pipe(tether,.00117,'wire',6)
    # Oil caught behind the copper washer. Creep along the bottom of the
    # fitting instead of putting a detached drop in the slipstream.
    for q in (.0,.008):
        line=[(.16+q,.111*sign,.176),(.154+q,.115*sign,.17),
              (.15+q,.121*sign,.167),(.146+q,.128*sign,.163)]
        tee.pipe(line,.0024,'weep',7)
    tee.make('Tee.bleed',oleo)


def manifold(leg,sign):
    """Rigid rear valve box on a fixed drop bracket. On the stock rig the
    inner edge of the box is inside the swept volume of the polished rod."""
    for ob in list(leg.children):
        if ob.name.startswith((base.PREFIX+'.Brake.union',base.PREFIX+'.Line.nut')):
            target=attach('Stand.off',leg,p=ob.location+Vector((0,-sign*MANIFOLD,0)))
            follow(ob,target)
    brace=Part()
    for x in (.0,.056):
        a=(x,-.152*sign,-2.595)
        corner=(x,-.196*sign,-2.739)
        b=(x,-.219*sign,-3.156)
        brace.rod(a,corner,.018,'steel',14)
        brace.rod(corner,b,.016,'steel',14)
        brace.bush(corner,Z,-.027,.013,.019,'press',18)
        brace.bush(b,Z,.009,.051,.019,'gun',18)
    brace.bush((.077,-(.121+MANIFOLD)*sign,-3.168),Y,-.058,.058,.026,'stain',20)
    bolt(brace,(.077,-(.069+MANIFOLD)*sign,-3.168),(0,sign,0),.014,'dural')
    brace.make('Manifold.carrier',leg)


def round_runs(leg,axle,sign):
    """Use copies of the shared line splines for formed bends, keeping their
    stations, mounting ends and parent spaces. Clearance in the tyre throat."""
    for frame in (leg,axle):
        fixed=frame==leg
        for ob in frame.children:
            if not ob.name.startswith(base.PREFIX+('.Hydraulic' if fixed else '.Brake.line')): continue
            pts=[Vector(p.co[:3]) for p in ob.data.splines[0].points]
            if fixed:
                for pt in pts[-2:]: pt.y-=sign*MANIFOLD
                pts[-3].y-=.029*sign
                pts[-4].y-=.008*sign
            else:
                # The tyre bulge extends inboard. Run the middle section
                # of the line closer to the web until past the sidewall.
                p=pts[:]
                side=1 if p[1].y>0 else -1
                d=1 if p[1].x>0 else -1
                pts=[Vector((.126*d,side*.086,-.086)),Vector((.187*d,side*.111,-.100)),Vector((.32*d,side*.107,-.147)),
                     Vector((.455*d,side*.103,-.197)),Vector((.576*d,side*.099,-.242)),
                     Vector((.62*d,side*.103,-.243)),Vector((.686*d,side*.091,-.24))]
            path=[pts[0]]
            for p,q,r in zip(pts,pts[1:],pts[2:]):
                v=p-q; w=r-q
                le=min(.096 if fixed else .060,v.length*.45,w.length*.45)
                path.extend(bezier(q+le*v.normalized(),q+le*.33*v.normalized(),
                                   q+le*.33*w.normalized(),q+le*w.normalized(),6))
            path.append(pts[-1])
            cv=ob.data.copy()
            cv.name=TAG+('Trunk' if fixed else 'Brake.feed')
            spl=cv.splines[0]
            spl.points.add(len(path)-len(spl.points))
            for p,v in zip(spl.points,path): p.co=(*v,1.)
            cv.bevel_resolution=1
            if not fixed: cv.bevel_depth=.0096
            elif abs(pts[0].x-.11)<.005: cv.bevel_depth=.013
            cv.materials[0]=finishes['woven' if fixed and abs(pts[0].x-.11)>.005 else 'steel']
            ob.data=cv


def clamps(leg,sign):
    """Bridge on the return bundle. Clamp shadows and the edge of a service wrap."""
    m=Part()
    for h in (-2.403,-2.328,-2.22):
        m.turn(ZERO,Z,[(h-.017,.162),(h-.016,.1637),(h+.007,.1635),
               (h+.011,.162)],'stain',44)
    for i in (-1,0,1):
        p=Vector((.183+.044*i,-.228*sign,-2.78))
        d=Vector((.027,.009*sign,-.21))
        for f in (.18,.77):
            pt=p+d*f
            m.bush(pt,d,-.013,.013,.0177,'gun',16)
            m.bush(pt,d,-.008,.008,.019,'press' if i!=1 else 'dural',16)
            m.bush(pt,d,-.006,-.004,.0193,'stain',16,.0004)
    for f in (.18,.77):
        # Two crook clamps fasten the three separate lines to each other.
        z=-2.78-.21*f
        y=sign*(-.228+.009*f)
        x=.183+.027*f
        m.box((x,y+.014*sign,z),(.122,.007,.012),'press')
        m.box((x,y-.014*sign,z),(.122,.006,.012),'stain')
        bolt(m,(x+.023,y+.018*sign,z),(0,sign,0),.0057,'zinc',.2,True)
    for h in (-2.465,-2.078):
        for i in (-1,0,1):
            x=.044*i+(.044 if h>-2.1 else .085)
            p=(x,-.182*sign,h)
            m.bush(p,Z,-.018,.018,.019,'steel',14)
            m.bush(p,Z,-.013,.013,.0205,'dural',14)
    for j in (-1,0,1):
        q=(.194+.044*j,-.224*sign,-2.868)
        tangent=(.027,.009*sign,-.21)
        m.bush(q,tangent,-.023,.016,.0156,'stain' if j!=1 else 'sleeve',16)
        m.bush(q,tangent,-.021,-.017,.0159,'wire',16,.0004)
        m.bush(q,tangent,.012,.017,.0162,'gun',16,.00045)
    m.make('Clips.shadow',leg)


def pipe_to_brakes(axle):
    """Flexible anti-skid pipes curve above the torque beam. In axle coordinates."""
    m=Part()
    for d in BRAKE_RUNS:
        a=(.173*d,.111,-.060)
        q=(.328*d,.1,-.069)
        end=(.626*d,.09,-.197)
        road=bezier(a,(.19*d,.122,-.045),(.244*d,.142,-.019),q,15)
        road+=bezier(q,(.407*d,.081,-.102),(.48*d,.097,-.111),(.548*d,.095,-.12),12)[1:]
        road+=bezier(road[-1],(.621*d,.089,-.121),(.62*d,.09,-.171),end,10)[1:]
        m.pipe(road,.0097,'woven',10)
        # Seat the hard pipe in a swivel instead of leaving its squared
        # cut end against the forging. The block and coupling rock together.
        root=(d*.126,.086,-.086)
        axis=(d*.061,.025,-.014)
        m.rod((.118*d,.035,-.076),root,.021,'steel',18,.003)
        m.bush(root,axis,-.012,.007,.022,'stain',18)
        m.bush(root,axis,.002,.014,.019,'press',6,.0011,.27)
        m.bush(root,axis,.012,.017,.0155,'weep',16,.00066)
        m.bush(root,axis,.016,.032,.0175,'hinge' if d==1 else 'zinc',6,.0015,.72)
        m.turn(root,axis,[(.031,.0126),(.033,.0137),(.038,.0137,'bright'),
                         (.039,.0133),(.044,.0121),(.046,.008)],'steel',16)
        for i in (5,21):
            p=road[i]
            tangent=road[i+1]-road[i-1]
            m.bush(p,tangent,-.013,.013,.0134,'black',16)
            m.bush(p,tangent,-.009,.009,.0147,'dural',16)
            m.rod(p,p-Vector((0,.06,0)),.007,'press')
        m.bush(end,Z,-.03,.013,.022,'stain',20)
        m.bush(end,Z,.008,.038,.0175,'zinc',6)
        m.bush(end,Z,.035,.045,.014,'press',16)
        m.rod((.164*d,.04,-.060),a,.023,'press',18)
        m.bush(a,(d,0,0),-.022,.028,.017,'gun',20)
        m.bush(a,(d,0,0),.021,.039,.018,'zinc',6)
        m.bush(a,(d,0,0),.036,.042,.012,'press',16,.0008)
        m.bush(a,(d,0,0),.041,.044,.007,'gun',10,.00046)
        m.bush(road[8],road[9]-road[7],-.006,.004,.0115,
               'stain' if d==1 else 'hinge',14,.00085)
    m.make('Anti.skid',axle)


def brake_beam(axle):
    """Ribs on the load beam, tie covers on the web. Nothing below the
    underside of the shared beam, even between the contact patches."""
    beam=next(o for o in axle.children if o.name.startswith(base.PREFIX+'.Truck.beam'))
    replace_finish(beam,'forged')
    webs=Part()
    metalwork=Part()
    for d in (-1,1):
        webs.box((.203*d,.083,-.254),(.407,.011,.108),'Beam.dirt')
        for h in (-.309,-.198):
            webs.box((.205*d,.083,h),(.417,.015,.011),'press')
        webs.box((.319*d,.091,-.254),(.014,.011,.114),'dural',.19*d)
        webs.box((.109*d,.09,-.254),(.014,.012,.112),'press',-.11*d)
        p=(.206*d,0,-.251)
        metalwork.turn(p,Y,[(.078,.052),(.09,.052),(.095,.046),(.095,.042,'bright'),
             (.096,.041),(.095,.039,'weep'),(.094,.036),(.087,.031)],'press',44)
        metalwork.bush(p,Y,.087,.092,.036,'gun',32)
        metalwork.bush(p,Y,.091,.097,.027,'steel',8,.002,d*.21)
        metalwork.bush(p,Y,.096,.099,.016,'press',24,.001)
        metalwork.bush(p,Y,.098,.1,.009,'gun',6,.0006)
        for u,h in ((.105,-.29),(.113,-.218),(.325,-.283),(.311,-.215)):
            bolt(metalwork,(u*d,.096,h),Y,.0073,'steel' if u>.2 else 'press',u*17)
        # Forged extension, darker than the polished journal above it.
        axis=(PITCH*.5*d,0,SHAFT)
        metalwork.turn(ZERO,axis,[(.187,.092),(.191,.096),(.195,.096),
              (.196,.096),(.199,.098,'press'),(.205,.098),(.211,.096,'steel'),
              (.284,.094),(.302,.093),(.32,.093),(.544,.09),(.558,.087)],'forged',44)
        # Saddle next to the gland, with two narrow lines secured to it.
        metalwork.turn(ZERO,axis,[(.23,.094),(.234,.098),(.239,.099,'stain'),
              (.25,.099),(.26,.097),(.265,.094)],'press',36)
        center=Vector(axis).normalized()*.245
        webs.box(center+Vector((0,.097,-.013)),(.032,.025,.085),'press',-.34*d)
        bolt(metalwork,center+Vector((0,.111,-.008)),Y,.0098,'dural',.416,True)
    for j,x in enumerate((-.046,-.012,.049)):
        bolt(metalwork,(x,.087,-.269+.009*j),Y,.008,'press',x*8)
    webs.make('Brake.beam',axle,bevel=.0027)
    metalwork.make('Brake.caps',axle)


def hydraulics(side,leg,oleo):
    sign=1 if side=='S' else -1
    axle=base.jet('Axle.'+side)
    manifold(leg,sign)
    round_runs(leg,axle,sign)
    for i in range(len(LOOP_LENGTH)):
        slide_loop(oleo,leg,i,sign)
    clamp_block(oleo,leg,sign)
    clamps(leg,sign)
    if sign>0:
        pipe_to_brakes(axle)
        brake_beam(axle)


def build():
    global collection, finishes
    collection=bpy.data.collections.new('GEAR')
    bpy.context.scene.collection.children.link(collection)
    finishes={}
    surfaces()
    polished_stroke()
    wear()
    rubber()
    wheels()
    steering()
    port_pivot()
    nose_contact()
    for side in MAINS:
        leg=base.jet('Gear.'+side)
        oleo=base.jet('Oleo.'+side)
        crosspin(oleo,1 if side=='S' else -1)
        packings(leg,oleo)
        scissors(leg,oleo)
        fairing(leg,1 if side=='S' else -1)
        hydraulics(side,leg,oleo)
    lap_wear()
