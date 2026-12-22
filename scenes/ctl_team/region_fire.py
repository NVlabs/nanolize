"""FIRE  |  The last drops  |  Hot station

build() and layout() dispatch independent seeded passes. Each Batch stores a related
assembly as one mesh. Batch.space() changes the working frame inside that mesh.
Batch.done() places it in world space, with a local pivot ready for animation.
All dimensions are metres. Pot details are relative to the upper edge of the lip.
Basket, kettle, board and counter details are relative to their supporting surfaces.

To extend a pass, use its palette keys in M, or add a material() in the pass.
Append new passes to layout() to preserve random sequences for existing parts.
Motion uses actions on objects, shape keys, or animated material sockets.
The plume, bar, countertop, lamps and camera are supplied by the other packages.
"""
import bpy, random, math
from math import pi, tau, sin, cos, sqrt, exp
from mathutils import Vector, Matrix
import base, craft

SEED=7536
BANDS=5
BASKETS=3
DUMPLINGS=6
GREENS=55
BUBBLES=86
BEADS=164
BOWLS=8
# Heights to first interior contact, measured after tilt, allowing 0.4 mm of seating
BOWL_STEPS=(.0322,.0307,.0327,.0305,.0321,.0287,.0317)
TINS=6
CUPS=3
RIBS=26
STICKS=10
CRUMBS=115
SCRAPS=21
BURNERS=63
RUNS=[(-1.685,4,-.043,.122),(-.476,16,-.019,.16),(-.818,45,-.025,.16),
      (-1.229,62,-.048,.17),(-1.54,82,-.074,.138),(-.352,97,-.043,.17),
      (-1.93,107,-.017,.12)]
CHILLIES=13
STEMS=12
# Clearances are tight. The brass clips and contents sit entirely below the steam.
LEVEL=-.009
BASKET_ANGLES=(.54,2.72,4.71)
BREAKS=24

# Rail: hook x from left, tool head, centre below pivot, radius, handle,
# typical heading around the hook, torsion excursion, swing response, phase.
RAIL=[
    (.086,'ladle',.421,.051,'toast',-.38,.61,.68,1.7),
    (.21,'nested_spider',.301,.092,'cane',1.13,.77,1.06,1.3),
    (.338,'tongs',.404,.021,'iron',.48,.54,.8,2.4),
    (.417,'paddle',.216,.048,'jade',.18,.74,1.24,1.7),
    (.547,'nested_ladle',.379,.066,'henna',.36,.82,.87,1.72),
    (.664,'grater',.215,.047,'sugar',1.15,.68,1.,2.9),
    (.756,'ladle',.439,.046,'black',2.68,.7,.82,2.2),
    (.854,'slice',.305,.052,'tea',.98,.734,.76,1.98),
    (1.045,'spider',.382,.112,'russet',-.008,.98,1.08,1.51),
    (1.222,'ladle',.251,.06,'bakelite',1.26,.62,.82,1.84),
]

# Shared survey and local station anchors
T=base.TOP_Z
X,Y,Z=base.POT
R=base.POT_R
L,H=base.FIRE_X
F,B=base.COUNTER_Y
STACK=(L+.367,F+.365,T)
KETTLE=(X-.404,F+.167,T)
CHOP=(H-.192,F+.205,T)
P=Vector
O=(0,0,0)


def build():
    global COL,M,U,rng
    COL=bpy.data.collections.new('FIRE')
    bpy.context.scene.collection.children.link(COL)
    M={}; rng=random.Random(SEED); U=rng.uniform
    palette(); heat_palette(); surface_deposits()
    for salt,fn in enumerate((pot,stove,bamboo,rail,pepper_string)):
        rng.seed(SEED+salt)
        fn()
    layout()


def layout():
    for salt,fn in enumerate((kettle,resting_lid,porcelain,utensils,spices,board,
                                 cloths,scatter,blanch,simmer,choy,aromatics,lunch_debris,grip_rag,spill_vapour,snared_noodles,serving_tongs,pierced_spoon),10):
        rng.seed(SEED+salt)
        fn()


# Construction helpers


def polar(r,a,z=0):
    return P((r*cos(a),r*sin(a),z))


def turn(a): return Matrix.Rotation(a,3,'Z')


def pitch(a): return Matrix.Rotation(a,3,'X')


def roll(a): return Matrix.Rotation(a,3,'Y')


def at(o,v): return P(o)+P(v)


def ang(n): return (i*tau/n for i in range(n))


class Batch:
    """Small related parts share a mesh, a pivot, and a material palette."""
    def __init__(self,name):
        self.name='FIRE_'+name
        self.v=[]; self.f=[]; self.m=[]; self.s=[]; self.slots=[]
        self.rot=Matrix.Identity(3); self.off=P(O)
    def space(self,loc=O,rot=None):
        self.off=P(loc); self.rot=Matrix.Identity(3) if rot is None else rot
    def geom(self,vs,fs,m,smooth=True):
        off=len(self.v)
        self.v.extend(self.rot @ P(p)+self.off for p in vs)
        if m not in self.slots: self.slots.append(m)
        self.m.extend([self.slots.index(m)]*len(fs)); self.s.extend([smooth]*len(fs))
        self.f.extend(tuple(off+i for i in face) for face in fs)
    def grid(self,rows,m,loop=True,close=False,cap=False,smooth=True):
        n=len(rows[0]); h=len(rows)
        fs=[]
        for j in range(h if close else h-1):
            a=n*j; b=n*((j+1)%h)
            fs.extend((a+i,a+(i+1)%n,b+(i+1)%n,b+i) for i in range(n if loop else n-1))
        if cap: fs.extend([tuple(reversed(range(n))),tuple(range((h-1)*n,h*n))])
        self.geom([v for row in rows for v in row],fs,m,smooth)
        if cap: self.s[-2:]=[False]*2
    def lathe(self,profile,m,n=48,c=O,cap=False,close=False,warp=None):
        self.grid([[P(c)+polar(r if warp is None else warp(r,a,z),a,z) for a in ang(n)] for r,z in profile],m,cap=cap,close=close)
    def ring(self,r,z,w,m,n=48,k=6,c=O):
        self.lathe([(r+w*cos(a),z+w*sin(a)) for a in ang(k)],m,n,c,close=True)
    def ball(self,c,r,m,n=8,k=4):
        if isinstance(r,(int,float)): r=(r,r,r)
        self.grid([[P(c)+P((r[0]*cos(a)*sin(b),r[1]*sin(a)*sin(b),-r[2]*cos(b))) for a in ang(n)]
             for b in [(.065+(pi-.13)*i/k) for i in range(k+1)]],m,cap=True)
    def path(self,points,r,m,n=7,closed=False,cap=True,smooth=True):
        ps=list(map(P,points)); rows=[]; u=None
        for i,v in enumerate(ps):
            d=(ps[(i+1)%len(ps)]-ps[i-1]) if closed or 0<i<len(ps)-1 else (ps[1]-ps[0] if not i else ps[-1]-ps[-2])
            d.normalize()
            if u is None: u=d.orthogonal().normalized()
            else: u=(u-d*d.dot(u)).normalized()
            w=d.cross(u)
            rad=r[i] if isinstance(r,(list,tuple)) else r
            rows.append([v+rad*(u*cos(a)+w*sin(a)) for a in ang(n)])
        self.grid(rows,m,cap=cap and not closed,close=closed,smooth=smooth)
    def rod(self,a,b,r,m,n=10):
        self.path([a,b],r,m,n)
    def box(self,c,size,m,rot=None):
        x,y,z=(v*.5 for v in size)
        vs=[P((i*x,j*y,k*z)) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        self.grid([[P(c)+(rot@v if rot else v) for v in vs[i:i+4]] for i in [0,4]],m,cap=True,smooth=False)
    def done(self,loc=O,rot=None,bevel=0):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.slots: me.materials.append(M[m])
        me.polygons.foreach_set('material_index',self.m)
        me.polygons.foreach_set('use_smooth',self.s)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        COL.objects.link(ob)
        ob.location=loc
        if rot is not None: ob.rotation_euler=rot.to_euler()
        if bevel: craft.bevel(ob,bevel,segments=2)
        return ob


# Surface library


def material(name,c,r,metal=0):
    m=M[name]=bpy.data.materials.new('FIRE_'+name)
    m.use_nodes=True
    bs=craft.principled(m)
    bs.inputs['Base Color'].default_value=(*c,1)
    bs.inputs['Roughness'].default_value=r
    bs.inputs['Metallic'].default_value=metal
    return bs


def palette():
    for name,c,r,met in [
        ('silver',(.57,.57,.53),.23,.94),('polish',(.72,.73,.72),.16,.97),
        ('ali',(.40,.40,.37),.37,.80),('brass',(.46,.25,.073),.3,.81),
        ('iron',(.085,.071,.062),.46,.68),('coal',(.035,.027,.022),.61,.27),
        ('bronze',(.26,.095,.037),.36,.78),('black',(.029,.024,.022),.3,0),
        ('cane',(.55,.31,.12),.46,0),('toast',(.335,.142,.046),.5,0),
        ('reed',(.69,.47,.225),.49,0),('tea',(.132,.049,.022),.43,0),
        ('henna',(.46,.046,.023),.34,0),('jade',(.064,.275,.204),.28,0),
        ('china',(.72,.755,.66),.21,0),('navy',(.021,.061,.183),.24,0),
        ('linen',(.65,.564,.407),.74,0),('green',(.081,.271,.028),.3,0),
        ('lime',(.401,.567,.116),.36,0),
        ('foam',(.83,.62,.324),.24,0),('water',(.65,.79,.79),.085,0)
    ]:
        bs=material(name,c,r,met)
        if name=='water': bs.inputs['Transmission Weight'].default_value=.88; bs.inputs['IOR'].default_value=1.334
        else: craft.vary(M[name],hue=.009,value=.31,rough=.22,scale=22)
    bs=material('EMIT_gas',(.008,.08,.32),.4)
    bs.inputs['Emission Color'].default_value=(.012,.33,1,1)
    bs.inputs['Emission Strength'].default_value=2
    M['EMIT_gas'].cycles.emission_sampling='NONE'


def noise(nt,coord,scale,detail=3,stretch=None):
    if stretch:
        coord=vector_scale(nt,coord,stretch)
    return craft._noise(nt,scale,detail,coords=coord).outputs['Fac']


def vector_scale(nt,coord,stretch):
    mp=nt.nodes.new('ShaderNodeVectorMath')
    mp.operation='MULTIPLY'
    nt.links.new(coord,mp.inputs[0])
    mp.inputs[1].default_value=stretch
    return mp.outputs[0]


def fit(nt,a,lo,hi,v0=0,v1=1):
    n=nt.nodes.new('ShaderNodeMapRange')
    nt.links.new(a,n.inputs[0])
    for k,v in enumerate((lo,hi,v0,v1)): n.inputs[k+1].default_value=v
    return n.outputs[0]


def bump(nt,bs,factor,strength,distance,previous=None):
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=strength
    b.inputs['Distance'].default_value=distance
    nt.links.new(factor,b.inputs['Height'])
    if previous: nt.links.new(previous,b.inputs['Normal'])
    nt.links.new(b.outputs[0],bs.inputs['Normal'])
    return b.outputs[0]


def spun(name,color,rough,metal=.9,hot=None):
    """Orient machining and scrubbing about axis. hot=(bottom, flame char zone height).
    Scratches, uneven oxide wash, and broader wet vertical trails."""
    bs=material(name,color,rough,metal)
    nt=M[name].node_tree
    nodes=nt.nodes; link=nt.links.new
    coord=nodes.new('ShaderNodeTexCoord').outputs['Object']
    mul=lambda x,y: craft._math(nt,'MULTIPLY',x,y)
    add=lambda x,y: craft._math(nt,'ADD',x,y)
    mix=lambda f,a,b: craft._mix_color(nt,f,a,b)
    coarse=noise(nt,coord,13,5)
    tarnish=noise(nt,coord,95,3)
    scratches=noise(nt,coord,14,2,(1.9,1.9,53))
    tarn=add(mul(.68,coarse),mul(.32,tarnish))
    shade=mix(fit(nt,tarn,.33,.67),[c*.55 for c in color],[c*1.22 for c in color])
    gloss=add(fit(nt,tarn,.32,.64,rough+.105,rough-.081),fit(nt,scratches,.29,.70,-.065,.065))
    normal=bump(nt,bs,scratches,.16,.00023)
    normal=bump(nt,bs,tarnish,.13,.00062,normal)
    next(i for i in bs.inputs if i.name.startswith('Anisotropic')).default_value=.39
    tang=nodes.new('ShaderNodeTangent')
    tang.direction_type='RADIAL'; tang.axis='Z'
    link(tang.outputs[0],bs.inputs['Tangent'])
    if hot:
        low,height=hot
        sep=nodes.new('ShaderNodeSeparateXYZ')
        link(coord,sep.inputs[0])
        z=sep.outputs[2]
        drips=noise(nt,coord,10,4,(7,7,.7))
        drip=mul(fit(nt,drips,.565,.626),fit(nt,coarse,.3,.6))
        shade=mix(mul(.47,drip),shade,(.185,.135,.097))
        gloss=add(gloss,mul(-.083,drip))
        stains=add(tarn,mul(.55,drips))
        edge=add(z,mul(height*1.69,add(stains,-.775)))
        oxide=fit(nt,edge,low+height*1.65,low+height*.43)
        burnt=fit(nt,edge,low+height*.85,low+height*.12)
        if name=='hammered':
            # Carbonized near the flame, blue-purple tempering along the oxide edge.
            burnt=fit(nt,edge,low+.094,low+.042)
            oxide=fit(nt,edge,low+.129,low+.046)
            spread=fit(nt,edge,low+.151,low+.105)
            shade=mix(mul(.57,spread),shade,mix(fit(nt,tarn,.32,.6),(.117,.079,.088),(.156,.153,.198)))
        tint=mix(fit(nt,tarnish,.23,.74),(.067,.051,.036),(.39,.225,.089))
        shade=mix(oxide,shade,tint)
        shade=mix(burnt,shade,mix(fit(nt,tarnish,.37,.64),(.017,.014,.015),(.048,.038,.027)))
        gloss=add(gloss,add(mul(oxide,.11),mul(.18,burnt)))
        link(add(metal,mul(-.59,burnt)),bs.inputs['Metallic'])
        bump(nt,bs,stains,.17,.00125,normal)
    link(shade,bs.inputs['Base Color']); link(gloss,bs.inputs['Roughness'])


def heat_palette():
    spun('hammered',(.575,.57,.54),.205,.89,(-.297,.092))
    spun('boiler',(.47,.45,.418),.274,.82,(0,.035))
    spun('solder',(.39,.36,.326),.32,.72)
    spun('nickel',(.652,.647,.63),.18,.92)
    spun('oxidised',(.175,.143,.121),.43,.66,(0,.029))
    for name,c,r,metal in [
        ('patina',(.152,.096,.047),.45,.5),('tea_stain',(.28,.152,.063),.31,.57),
        ('limescale',(.59,.52,.39),.57,.2),('heatmark',(.185,.13,.097),.37,.79),
        ('bakelite',(.118,.032,.015),.25,.15),('rubber',(.034,.033,.031),.53,.0)]:
        bs=material(name,c,r,metal)
        craft.vary(M[name],hue=.014,value=.5,rough=.24,scale=29)
# Radius depression fields, centred at angle, elevation, angular and vertical spread.
DENTS=[
    (-.32,-.163,.147,.029,.0061),(-.185,-.189,.081,.021,.0037),
    (-.972,-.228,.18,.014,.0033),(-.84,-.079,.075,.027,.0038),
    (-1.61,-.157,.114,.023,.0048),(-1.85,-.196,.13,.047,.0040),
    (-2.13,-.056,.102,.014,.004),(.84,-.222,.154,.028,.0037),
    (1.61,-.109,.118,.024,.0029),(2.73,-.167,.075,.057,.0051),
    (-1.11,-.14,.19,.056,.0019),
    (-1.224,-.085,.104,.017,.0051),(-.88,-.175,.129,.022,.0067),
    (-.47,-.128,.116,.014,.0054),(-1.46,-.208,.161,.022,.0068)]

# Stockpot and its hardware


def pot_radius(a,z):
    r=.254+.005*(z+.155)
    d=.00062*sin(5*a+z*8)+.00047*sin(13*a-z*6)+.00024*sin(26*a+z*14)
    for b,h,w,s,depth in DENTS:
        k=(((a-b+pi)%tau-pi)/w)**2+((z-h)/s)**2
        if k<9: d+=depth*(.32*exp(-k*.44)-1.32*exp(-k*1.7))
    return r+d*min(1,max(0,(-z-.006)*25))


def pot():
    p=Batch('stockpot')
    rows=[(.214,-.297),(.231,-.297),(.242,-.295),(.248,-.29),(.252,-.28)]
    rows+=[(.254,-.269+.006*i) for i in range(42)]
    rows+=[(.254,-.018),(.254,-.012),(.257,-.009),(.255,-.006),(.251,-.006),(.25,-.013),(.25,-.050),(.248,-.267),(.241,-.282),(.226,-.29)]
    p.lathe(rows,'hammered',156,cap=True,warp=lambda r,a,z:pot_radius(a,z) if r==.254 else r)
    p.ring(R-.006,-.006,.006,'nickel',128,12)
    p.ring(.255,-.011,.0013,'heatmark',112,5)
    # pressed, hand-trued lower shoulder
    for z,w,mat in [(-.035,.0026,'nickel'),(-.041,.00085,'solder'),(-.258,.0021,'heatmark')]:
        p.path([polar(pot_radius(a,z)-.0005,a,z) for a in ang(104)],w,mat,6,closed=True)
    p.done(base.POT)
    pot_ears()
    patina()
    boilover()
    capacity()
    condensate_runs()


def capacity():
    """A shallow rolled stamp marking a capacity of 50 liters."""
    g=Batch('capacity')
    def pt(x,y,off):
        a=-1.022+x*.00414
        z=-.122+.00108*y+.000033*x
        return polar(pot_radius(a,z)+off,a,z)
    # two slightly mismatched oval die impressions
    for u,w,mat in [(1,.00132,'solder'),(.882,.00088,'nickel')]:
        g.path([pt(u*46*cos(a),u*24*sin(a),.0001) for a in ang(48)],w,mat,6,closed=True)
    lines=[[(-11,9),(-22,9),(-23,1),(-15,2),(-12,-1),(-12,-6),(-16,-9),(-21,-9),(-24,-7)],
           [(5*cos(a),9*sin(a)) for a in [j*tau/14 for j in range(15)]],
           [(22,10),(17,8),(10,7)],[(16,7),(16,0),(15,-6),(11,-10)],
           [(25,10),(25,-10)],[(9,1),(30,1.5)]]
    for stroke in lines:
        g.path([pt(x-2,y,.00035) for x,y in stroke],.00143,'heatmark',6)
        g.path([pt(x-2,y-.72,.00092) for x,y in stroke],.00083,'nickel',5)
    g.done(base.POT)


def pot_ears():
    g=Batch('boiler_grips')
    for side,a in enumerate((.17,pi+.17)):
        inner='bakelite' if side else 'black'
        for s in (-1,1):
            b=a+.245*s
            z=-.103+.002*s
            g.space(polar(pot_radius(b,z),b,z),turn(b))
            # convex stamped mounting tabs
            outline=[(-.015,-.037),(.01,-.037),(.019,-.034),(.023,-.028),(.023,.026),(.016,.034),
                     (.007,.037),(-.015,.036),(-.021,.032),(-.024,.024),(-.023,-.031)]
            g.grid([[(x,u*scale,v*scale) for u,v in outline] for x,scale in
                    [(-.004,1),(.003,1),(.005,.97),(.006,.89)]],'solder',cap=True)
            for dz in [-.023,.023]:
                g.rod((.005,0,dz),(.008,0,dz),.0102,'heatmark',14)
                g.ball((.008,0,dz),(.0047,.008,.008),'nickel',12,5)
            # flared collars
            g.rod((.005,0,0),(.018,0,0),[.016,.013],'iron',16)
            g.rod((.016,0,0),(.021,0,0),.014,'nickel',16)
        g.space(polar(.247,a,-.103),turn(a))
        g.path([(.012,-.065,0),(.026,-.069,0),(.037,-.07,.002),(.051,-.07,.009),(.069,-.069,.023),
                (.078,-.067,.028),(.083,-.062,.031),(.085,-.053,.032),(.085,.053,.032),
                (.083,.062,.031),(.078,.067,.028),(.069,.069,.023),(.051,.07,.009),(.037,.07,.002),
                (.026,.069,0),(.012,.065,0)],.009,'nickel',10)
        g.space(polar(.332,a,-.071),turn(a)@pitch(-pi/2))
        g.lathe([(.011,-.055),(.015,-.053),(.016,-.048),(.014,-.044),(.013,-.031),(.014,.025),
            (.016,.045),(.016,.051),(.013,.055)],inner,18,cap=True)
        for y in [-.052,.052]: g.ring(.014,y,.0022,'brass',16,5)
        if side==1:
            for j in range(15):
                g.ring(.014,U(-.001,.001)-.043+j*.0045,.0023,'tea' if j%5 else 'toast',14,5)
            g.path([(.013,0,.016),(.017,.008,-.003),(.018,.019,-.017),(.011,.03,-.023)],.002,'toast',5)
    g.done(base.POT)


def patina():
    g=Batch('solder_and_splash')
    for a in (-1.338,pi-1.338):
        for j in [-1,0,1]:
            spine=[]
            for i in range(34):
                z=-.274+.0079*i
                b=a+j*.012+.0018*sin(i*.42)+U(-.0013,.0013)
                spine.append(polar(pot_radius(b,z)-.00054,b,z))
            g.path(spine,[U(.0018,.0029) if not j else U(.0006,.0014) for i in spine],'solder' if j else 'nickel',6)
        for z in [-.24,-.19,-.063]:
            g.ball(polar(pot_radius(a,z),a,z),(.004,.004,.005),'nickel',10,4)
    # spill marks group below the lip, with darker beads at their ends
    for i,a in enumerate([-2.24,-1.52,-1.47,-1.28,-.677,-.62,-.55,-.385,.018,.093,.22]):
        b=a
        trail=[]
        length=U(.036,.176)
        thick=U(.00089,.0031)
        for k in range(14):
            z=-.012-length*k/13
            b+=U(-.006,.006)
            w=thick*U(.63,1.18)*(.7+1.4*exp(-k)+.5*(k==12))
            trail.append([polar(pot_radius(c,z)+.00026,c,z) for c in [b-w*4,b,b+w*4]])
        g.grid(trail,'heatmark' if i%3 else 'tea_stain',loop=False)
        g.ball(polar(pot_radius(b,z),b,z),(thick,thick,thick*1.88),'tea_stain',7,3)
    # circumferential scour arcs, most worn off below where lifted
    for i in range(84):
        z=U(-.246,-.022)
        a=U(-2.19,.55)
        w=U(.025,.28)
        dz=U(-.006,.006)
        points=[]
        for j in range(9):
            u=z+dz*j/8+.00026*sin(j*.52)
            b=a+w*j/8
            points.append(polar(pot_radius(b,u),b,u))
        g.path(points,U(.00019,.00056),rng.choice(['polish','solder','heatmark']),4,cap=False)
    g.done(base.POT)
    g=Batch('condensate')
    for j in range(BEADS):
        z=-.016-.207*U(0,1)**1.9
        a=U(-2.45,.61)
        s=.0011+U(0,1)**2*.00326
        g.ball(polar(pot_radius(a,z)+s*.2,a,z),(s,s,s*U(1,1.95)),'water',7,4)
    g.done(base.POT)


def condensate_runs():
    # Small irregular beads pause below the lip, grow, slip down along a
    # previously wet path, catch again, then run out in the hotter zone.
    material('drop',(.91,.924,.87),.063)
    bs=craft.principled(M['drop'])
    bs.inputs['Transmission Weight'].default_value=.955
    bs.inputs['IOR'].default_value=1.336
    for i,(angle,release,start,travel) in enumerate(RUNS):
        g=Batch('trickle_%02d'%i)
        r=U(.00333,.0049)
        profile=[(.21,-1.19),(.71,-.93),(.97,-.51),(1,0),(.82,.57),(.43,1.24),(.21,2.18),(.03,3.4)]
        g.grid([[(r*u*cos(t)*.88-r*.14*max(h,0),r*u*sin(t),h*r) for t in ang(12)]
                for u,h in profile],'drop',cap=True)
        ob=g.done(base.POT,turn(angle))
        for dt,s,u,stretch in [(-20,.24,0,.39),(-7,.57,.02,.67),(-1,.97,.03,.94),
                 (1,.94,.048,1.41),(4,.89,.17,1.61),(7,.94,.35,1.24),(10,.89,.41,1.09),
                 (16,.97,.46,.92),(19,.9,.49,1.33),(22,.84,.64,1.61),(24,.79,.79,1.82),
                 (26,.61,.93,1.17),(28,.32,.985,.74),(32,.039,1,.069)]:
            z=start-travel*u
            a=angle+.008*sin(u*9)+.0017*cos(u*21)
            ob.location=at(base.POT,polar(pot_radius(a,z)+r*.23*s,a,z))
            ob.scale=(s,s,stretch)
            for path in ('location','scale'): ob.keyframe_insert(path,frame=release+dt)
        for fc in ob.animation_data.action.fcurves:
            for key in fc.keyframe_points: key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'


# Hob and gas jets


def stove():
    g=Batch('cast_hob')
    g.lathe([(.205,0),(.234,0),(.245,.004),(.247,.011),(.246,.016),(.241,.019),
             (.232,.021),(.221,.022),(.214,.037),(.188,.041),(.132,.042)],'oxidised',80,cap=True)
    g.ring(.243,.009,.0032,'solder',72)
    g.ring(.23,.019,.002,'bronze',72)
    for a in ang(26):
        g.space(polar(.229,a,.034),turn(a))
        g.box(O,(.019,.019,.032),'iron',roll(-.23))
        g.box((.008,0,0),(.005,.009,.029),'heatmark',roll(-.23))
    g.space()
    g.lathe([(.227,.044),(.237,.046),(.241,.048),(.241,.056),(.238,.059),(.21,.06),(.201,.058),(.204,.045)],'iron',80,close=True)
    g.ring(.239,.055,.0025,'solder',72,6)
    g.lathe([(.182,.038),(.201,.052),(.207,.061),(.202,.067),(.185,.068),(.172,.062),(.168,.041)],'coal',72,close=True)
    g.ring(.196,.067,.0042,'brass',72,6)
    g.ring(.203,.062,.0038,'bronze',72,5)
    g.ring(.12,.059,.016,'iron',48,7)
    for a in ang(6):
        g.space(polar(.203,a,.055),turn(a))
        # radial grate feet
        outline=[(-.068,.003),(.046,-.011),(.048,.012),(.039,.04),(.024,.053),(-.042,.053),(-.062,.047)]
        g.grid([[(x*s,y,z*s) for x,z in reversed(outline)] for s,y in [(.94,-.015),(1,-.013),(1,.013),(.94,.015)]],'coal',cap=True)
        g.box((.027,0,.003),(.045,.046,.015),'iron')
        g.rod((.045,0,.016),(.047,0,.019),.007,'solder',6)
    g.done((X,Y,T),turn(-.12))
    valve()
    gas()


def valve():
    g=Batch('gas_valve')
    g.rod((0,0,0),(.097,0,0),.018,'brass',18)
    g.rod((.016,0,0),(.047,0,0),.026,'heatmark',6)
    g.rod((.053,0,0),(.068,0,0),.023,'brass',8)
    g.rod((.083,0,0),(.092,0,0),.028,'iron',24)
    g.space((.088,0,0),roll(pi/2)@turn(.74))
    g.lathe([(.028,0),(.032,.003),(.032,.021),(.029,.024),(.014,.026),(.009,.027)],'bakelite',32,cap=True)
    g.ring(.03,.022,.0014,'henna',28,5)
    g.box((0,0,.03),(.058,.013,.013),'henna')
    g.ball((0,0,.035),(.006,.006,.004),'brass',10,4)
    g.box((-.021,0,.036),(.009,.003,.001),'linen')
    for a in ang(12): g.rod(polar(.031,a,.005),polar(.031,a,.019),.0015,'henna',5)
    a=-1.435
    g.done(at((X,Y,T+.036),polar(.207,a)),turn(a))
    g=Batch('feed')
    g.rod((-.151,.135,.032),(-.252,.228,.032),.017,'brass',12)
    g.rod((-.194,.177,.032),(-.224,.205,.032),.024,'iron',6)
    g.path([(-.245,.22,.032),(-.26,.24,.029),(-.278,.267,.022),(-.282,.295,.013),(-.281,.32,.012),(-.267,.356,.012),(-.254,.383,.014),(-.251,.397,.016)],.012,'rubber',10)
    g.rod((-.25,.401,.00),(-.25,.401,.023),.021,'brass',6)
    g.ring(.021,.003,.002,'iron',20,5,(-.25,.401,0))
    g.rod((-.252,.392,.016),(-.252,.412,.016),.014,'iron',10)
    g.done((X,Y,T))


def gas():
    bs=material('EMIT_jet',(.017,.13,.37),.5)
    bs.inputs['Emission Color'].default_value=(.021,.36,1,1)
    bs.inputs['Emission Strength'].default_value=2.12
    M['EMIT_jet'].cycles.emission_sampling='NONE'
    nt=M['EMIT_jet'].node_tree
    coord=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(coord,sep.inputs[0])
    nt.links.new(fit(nt,sep.outputs[2],.002,.017,.76,.046),bs.inputs['Alpha'])
    g=Batch('gas_ports')
    for a in ang(BURNERS):
        g.rod(polar(.195,a,.062),polar(.201,a,.068),.0051,'bronze',7)
    g.done((X,Y,T))
    # Unequal nozzle pressures. Anchor every jet root, even when a gust
    # makes the tips fold over against the pan.
    for bank in range(7):
        g=Batch('blue_cones_%d'%bank)
        for j in range(bank,BURNERS,7):
            a=tau*j/BURNERS
            pressure=(.83+.18*sin(7*a)+.13*cos(13*a))*U(.89,1.14)
            if j in (3,15,25,36,46,47,53,57): pressure*=.35
            h=min(.041,U(.030,.05)*pressure)
            lean=.043*sin(6*a)+U(-.047,.044)
            w=.0073*sqrt(pressure)*U(.82,1.24)
            g.path([polar(.199,a,.001),polar(.204,a+.002,.005),
                    polar(.211,a+lean*.23,h*.54+.002),polar(.220,a+lean*.68,h*.81),
                    polar(.228,a+lean,h)],[.0034,w,w*.927,w*.73,.00098],'EMIT_gas',7)
            g.path([polar(.201,a,.002),polar(.207,a+lean*.11,h*.23),
                    polar(.217,a+lean*.45,h*U(.39,.68))],[.0038,w*.49,.00045],'EMIT_jet',6)
            if j%3 and pressure>.54:
                # overlapping, faint violet skirt near the outer shoulder
                g.path([polar(.21,a,.006),polar(.222,a+.014,h*.73),
                        polar(.239,a+.02+lean,.032),polar(.25,a+lean+.04,.043)],
                       [.004,w*.93,w*.62,.0011],'EMIT_gas',6)
        ob=g.done((X,Y,T+.066))
        ob.shape_key_add(name='FIRE_root')
        key=ob.data.shape_keys
        key.name='FIRE_gas_motion_%d'%bank
        for k in range(2):
            bend=ob.shape_key_add(name='FIRE_jet_lift_%d'%k)
            bend.slider_min=-1
            for p in bend.data:
                x,y,z=p.co
                q=max(0,min((z-.002)/.027,1.18))
                if k:
                    p.co+=P((.012,-.004,.002))*q*q
                else:
                    p.co+=P((-.031*x,-.031*y,.34*(z-.002)))*q**.6
            for f in range(-3,125):
                wind=sum(exp(-((f-t)/7)**2) for t in (31,92))
                bend.value=(.65*wind if k else -.17*wind)+.6*sin(f*(1.71+bank*.14)+bank*3+k)+.32*cos(f*.79+2.8*bank+k)+U(-.26,.26)
                bend.keyframe_insert('value',frame=f)
        key.animation_data.action.name='FIRE_flutter_%d'%bank
    m=M['EMIT_gas']
    nt=m.node_tree
    bs=craft.principled(m)
    coord=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(coord,sep.inputs[0])
    h=sep.outputs[2]
    fac=fit(nt,h,.01,.040)
    nt.links.new(craft._mix_color(nt,fac,(.009,.149,.91),(.145,.064,.594)),bs.inputs['Emission Color'])
    fade=fit(nt,h,.004,.044,.403,.012)
    flicker=craft._noise(nt,102,2,coords=coord,dims='4D')
    craft.drift(flicker.inputs['W'],'default_value',None,.236)
    fade=craft._math(nt,'MULTIPLY',fade,fit(nt,flicker.outputs['Fac'],.307,.682,.21,1.38))
    facing=nt.nodes.new('ShaderNodeLayerWeight').outputs['Facing']
    nt.links.new(craft._math(nt,'MULTIPLY',fade,fit(nt,facing,.1,.86,.91,.115)),bs.inputs['Alpha'])
    craft.flicker_socket(nt,bs.inputs['Emission Strength'],.51,2.3,SEED)
    nt.animation_data.action.name='FIRE_combustion'


# Stacked bamboo steamers


def cane_palette():
    """Thin shaved bamboo wraps around the trays. Fibres run along the hoop.
    The damp colour darkens where condensed water pools against the bottom cord."""
    for name,c in [('honey',(.56,.315,.144)),('sugar',(.67,.411,.194)),
                   ('russet',(.427,.211,.075)),('old',(.34,.156,.055)),
                   ('raw',(.74,.534,.295)),('split',(.41,.226,.12))]:
        bs=material(name,c,.5)
        nt=M[name].node_tree
        link=nt.links.new
        coord=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        sep=nt.nodes.new('ShaderNodeSeparateXYZ');link(coord,sep.inputs[0])
        z=sep.outputs[2]
        grain=noise(nt,coord,12,3,(1,1,37))
        hair=noise(nt,coord,26,2,(.95,.95,42))
        broad=noise(nt,coord,7,5,(1,1,3.4))
        blotches=noise(nt,coord,29,4,(1,1,.53))
        mul=lambda x,y:craft._math(nt,'MULTIPLY',x,y)
        add=lambda x,y:craft._math(nt,'ADD',x,y)
        mix=lambda f,a,b:craft._mix_color(nt,f,a,b)
        shade=add(mul(.42,grain),mul(.58,broad))
        col=mix(fit(nt,shade,.27,.68),[v*.41 for v in c],[min(.92,v*1.37) for v in c])
        col=mix(mul(.64,fit(nt,hair,.535,.69)),col,(.16,.062,.018))
        tide=fit(nt,add(z,mul(.078,add(blotches,-.52))),.034,-.004)
        spots=mul(.78,fit(nt,blotches,.511,.632))
        pat=add(mul(.66,tide),spots)
        col=mix(pat,col,[v*.24 for v in c])
        link(col,bs.inputs['Base Color'])
        link(add(fit(nt,shade,.29,.67,.59,.42),mul(-.24,pat)),bs.inputs['Roughness'])
        b=bump(nt,bs,hair,.19,.00042)
        bump(nt,bs,grain,.3,.00086,b)


def bamboo():
    cane_palette()
    g=Batch('steamer_bath')
    g.lathe([(.215,0),(.234,0),(.242,.003),(.248,.014),(.253,.041),(.254,.052),(.249,.055),(.243,.05),(.241,.023),(.226,.017)],'boiler',76,cap=True)
    g.ring(.252,.048,.004,'nickel',72)
    g.ring(.24,.006,.002,'iron',64,5)
    g.done(STACK)
    # slightly unequal tiers and a replaced blonde stave
    specs=[(-.002,.001,.095,.247,'old',-.62),(.005,-.002,.109,.247,'honey',-1.98),
           (.002,.006,.099,.249,'russet',-.21),(-.007,.005,.111,.244,'sugar',-1.05),
           (.009,.002,.102,.248,'honey',-1.56)]
    z=.036
    for i,(dx,dy,h,r,m,join) in enumerate(specs[:BANDS]):
        g=Batch('steamer_%d'%i)
        warp=lambda rad,a,v:rad+.0012*sin(3*a+i)+.0013*cos(6*a-.6*i+v*10)+.0004*cos(13*a+5*i)
        g.lathe([(r-.006,0),(r-.001,.001),(r,.004),(r,.009),(r,.017),(r-.0003,h*.5),
                (r,h-.017),(r,h-.006),(r-.001,h-.001),(r-.003,h),(r-.011,h),
                (r-.013,h-.003),(r-.014,.023),(r-.018,.021),(r-.018,.014),(r-.011,.004)],m,70,close=True,warp=warp)
        # inside slatted base. exposed over the rim when the cap is ajar.
        for j in range(RIBS):
            y=(j+.5-RIBS*.5)*2*(r-.016)/RIBS
            half=sqrt((r-.012)**2-y*y)
            g.box((0,y,.022),(2*half,.015,.005),rng.choice(['cane','tea','toast']))
        # inner hoop protrudes between tiers
        g.lathe([(r-.015,h-.027),(r-.01,h-.022),(r-.009,h+.009),(r-.016,h+.009)],'toast',64,close=True,warp=warp)
        for v,thick,width,mat in [
            (.005,.003,.004,'tea'),(.013,.0025,.005,'split' if i%2 else 'old'),
            (h-.013,.0016,.004,'sugar' if i in [1,2] else 'russet'),(h-.003,.002,.0035,'tea')]:
            g.lathe([(r-.002,v-width),(r+thick*.67,v-width),(r+thick,v-width+.0015),
                (r+thick,v+width-.001),(r+.001,v+width),(r-.002,v+width)],mat,62,warp=warp)
        # flat overlapping tongue of outer ply with pins and narrow cane stitches
        tongue=.23 if i in (0,3) else .15
        g.grid([[polar(warp(r+.0018,a,v),a,v) for a in [join+tongue*j/8 for j in range(-8,9)]]
                for v in [.011,.024,h-.021,h-.008]],'old' if i%2 else 'russet',loop=False)
        for s in [-1,1]:
            a=join+s*tongue
            g.path([polar(warp(r+.002,a,v),a,v) for v in [.011,h/2,h-.009]],.0011,'tea',4)
            for b in [.023,h*.5,h-.024]:
                a=join+s*(tongue-.032)
                g.ball(polar(warp(r+.002,a,b),a,b),.0035,'iron' if i in (0,1,4) else 'brass',8,3)
        # asymmetric sets of stitches cinch around upper and lower hoops
        for a in ang(7+i%2):
            a+=join+U(.02,.21)
            for level in [.013,h-.012]:
                b=a+U(-.02,.02)
                for j in range(3 if i%2 else 2):
                    k=b+.018*j
                    g.path([polar(warp(r+off,k+shift,level+v),k+shift,level+v)
                        for v,off,shift in [(-.010,-.001,-.009),(-.008,.003,-.007),
                        (-.004,.004,0),(.006,.004,.005),(.009,-.002,.007)]],
                        .00195,'raw' if i!=3 else 'toast',5)
        if i!=2:
            repair(g,r,h,warp,[-1.55,-.23,0,-1.69,-.53][i],i)
        # splinters, scoring and rubbed straw fibres
        for j in range(16):
            a=U(-2.4,.5)
            b=U(.052,.48)
            v=U(.015,h-.011)
            c=U(-.004,.004)
            g.path([polar(warp(r,a+b*k/9,v+c*k/9),a+b*k/9,v+c*k/9) for k in range(10)],
                   U(.00035,.00093),rng.choice(['old','tea','sugar','reed']),4,cap=False)
        steamer_trim(i,r,h,warp,at(STACK,(dx,dy,z)))
        g.done(at(STACK,(dx,dy,z)))
        z+=h+.0027
    liner_and_buns(at(STACK,(.009,.002,z)))
    lid(at(STACK,(.031,-.008,z+.017)),.251,turn(.28)@pitch(-.081)@turn(.32),'cap',True)
    lid((L+.369,F+.086,T+.113),.118,turn(-.046)@pitch(1.25)@turn(-.73),'resting',False)


def liner_and_buns(pos):
    # The corner of the basket liner has caught under the lid. Folds die
    # down into the tray, wind can only get to the free end.
    material('voile',(.661,.603,.451),.71)
    m=M['voile']
    craft.vary(m,hue=.012,value=.43,rough=.22,scale=47)
    bs=craft.principled(m)
    bs.inputs['Sheen Weight'].default_value=.34
    nt=m.node_tree
    v=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    bump(nt,bs,noise(nt,v,372,2),.49,.00074)
    g=Batch('linen_tab')
    def fold(u,t):
        w=.246*(1-.241*t)+.02*sin(t*5+2*u)
        a=-1.98+w*u+.06*t
        length=.109-.045*abs(u+.23)-.0065*sin(9*u)
        # radius and drop along the free part
        b=.47*sin(8*u-.86*t)+.31*sin(16*u+.83*t)+.24*cos(22*u-2*t)
        r=.269+.006*t+.011*b+.005*sin(7*t+.3*u)
        return polar(r,a,.008-t*length)
    rows=[]
    for j in range(4):
        rows.append([polar([.174,.221,.237,.254][j],-1.98+.246*u,
            [-.074,-.048,.007,.011][j]+.004*sin(8*u)+.001*cos(13*u)) for u in [i/22 for i in range(-22,23)]])
    for j in range(25): rows.append([fold(i/22,j/24) for i in range(-22,23)])
    g.grid(rows,'voile',loop=False)
    for j,w in [(-1,.00184),(-4,.00107),(-6,.00065)]:
        g.path(rows[j],w,'voile' if j==-1 else 'henna',6)
    for j in (0,-1): g.path([row[j] for row in rows],.0012,'voile',5)
    for i in range(18):
        p=fold(U(-1,1),1)
        g.path([p,p+P((.0004,-.002,-.003)),p+P((U(0,.005),-.003,U(-.012,-.006)))],[.00074,.00057,.00034],'voile',4)
    ob=g.done(pos)
    ob.shape_key_add(name='FIRE_trapped')
    key=ob.data.shape_keys;key.name='FIRE_muslin'
    for i in range(2):
        arc=ob.shape_key_add(name='FIRE_billowing_%d'%i)
        for p in arc.data:
            x,y,z=p.co
            if x*x+y*y<.251**2: continue
            k=max(0,-z/.092)**1.57
            if i:
                p.co+=P((.004,-.009,.006))*k*(.79+.21*cos(126*x))
            else:
                p.co+=P((.018,-.027,.013))*k*(.83+.17*cos(52*x-44*z))
        for f in range(0,125,4):
            wind=sum(exp(-((f-t)/10.8)**2) for t in (30,93))
            arc.value=(.17+.7*wind)*(.68+.32*sin(f*(.36+.22*i)+i))
            arc.keyframe_insert('value',frame=f)
    key.animation_data.action.name='FIRE_hem_lift'
    # Just visible in the slit, under the raised lip
    M['bun']=craft.dough('FIRE_bun',(.818,.728,.522),wet_coat=.087,see_through=0,wrinkles=.19,seed=7)
    g=Batch('bao')
    for i,b in enumerate([-1.292,-.651,-.003,1.08,1.83,2.55,3.22,3.89,0]):
        g.space(polar(.174 if i<8 else .022,b,-.085),turn(U(0,tau)))
        rings=[]
        for h,r in [(0,.024),(.006,.038),(.025,.047),(.047,.047),(.059,.044),(.072,.038),
                   (.082,.032),(.09,.022),(.096,.012),(.091,.007),(.084,.003)]:
            rings.append([polar(r*(1+.15*(h/.10)**1.6*sin(11*a+h*21+i)+.038*sin(3*a+i)),a,h*([1.205,1.175,1.1,1,1,1,1,1.135,1.06][i])+.0017*sin(6*a)) for a in ang(32 if i<3 or i==7 else 20)])
        g.grid(rings,'bun',cap=True)
    g.done(pos)


def repair(g,r,h,warp,a,i):
    # Split fibre, pinned back with a bent, slightly rusting U
    v=h*U(.36,.62)
    g.path([polar(warp(r+.0005,b,z),b,z) for b,z in [(a-.26,v-.013),(a-.16,v-.01),
        (a-.135,v-.007),(a-.084,v-.007),(a-.02,v),(a+.11,v+.001),(a+.19,v+.005)]],
        [.0004,.0009,.0013,.00155,.0014,.001,.0002],'tea',5)
    for b in [a-.067,a+.061]:
        g.path([polar(warp(r+d,b+u,v+t),b+u,v+t) for t,d,u in [(-.021,-.003,-.006),(-.019,.003,-.005),
            (-.006,.004,-.001),(.017,.003,.007),(.019,-.002,.008)]],.00165,'bronze' if i%2 else 'iron',6)
    for s in [-1,1]:
        g.path([polar(warp(r+d,a+b,v+t*s),a+b,v+t*s) for b,t,d in
            [(-.06,.016,.001),(-.04,.012,.004),(.0,.001,.0045),(.045,-.012,.004),(.065,-.014,.001)]],.00135,'toast',5)


def lid(c,r,mat,name,main):
    g=Batch('woven_'+name)
    h=.057 if main else .022
    d=.014 if main else .01
    g.lathe([(r-.004,0),(r,.003),(r,h-.003),(r-.003,h),
             (r-d+.002,h),(r-d,h-.003),(r-d,.003),(r-.009,0)],'honey' if main else 'old',72,close=True)
    for z,m,w in [(.004,'tea',.003),(h-.004,'russet',.0024)]:
        g.ring(r,z,w,m,68,5)
    g.ring(r-d+.0008,h-.003,.003,'raw',64,5)
    # Split splints share one grid in both directions. Opposite phase puts
    # the weft above and below successive crossings. Return on the underside
    # to leave a real exposed edge and a dark line between the reeds.
    n=11
    rad=r-d+.003
    step=rad/(n+.2)
    for direction in (0,1):
        for j in range(-n,n+1):
            y=j*step
            outside=min(rad-.0003,abs(y)+step*.468)
            m=int((sqrt(rad**2-outside**2)-.00012)/step)
            rows=[]
            for k in range(-m-1,m+2):
                row=[]
                for s,dz in ((-1,-.00045),(1,-.00045),(1,.00045),(-1,.00045)):
                    v=max(-rad+.0003,min(rad-.0003,y+s*step*.468))
                    limit=sqrt(rad**2-v*v)
                    # Clip at the outer binding. Extend the very last segment under it.
                    u=math.copysign(limit,k) if abs(k)>m else k*step
                    corr=.00154 if main else .00123
                    z=h-.005+(1-(u*u+v*v)/(rad*rad))*(.016 if main else .007)
                    z+=(-1 if direction else 1)*corr*cos(pi*j)*cos(pi*u/step)
                    row.append((u,v,z+dz) if direction else (v,u,z+dz))
                if direction==0: row.reverse()
                rows.append(row)
            g.grid(rows,rng.choice(['cane','toast','cane','reed','split']),cap=True,smooth=False)
    for a in ang(13):
        for j in range(3):
            b=a+j*.019
            g.path([polar(u,b,v) for u,v in [(r-.003,h*.37),(r+.002,h*.5),(r+.002,h-.002),
                (r,h+.002),(r-d,h+.002),(r-d-.003,h-.007)]],.002,'toast' if j==0 else 'reed',5)
    # arched grip and twine
    scale=r/.25
    for side in [-1,1]:
        g.path([(scale*.063*cos(a*pi/16),side*.008*scale,h+scale*(.061*sin(a*pi/16)-.005)) for a in range(17)],
            .008*scale,'russet',8)
    for i in range(11):
        a=(.353+i*.029)*pi
        center=P((scale*.063*cos(a),0,h+scale*(.061*sin(a)-.005)))
        g.path([center+scale*P((cos(a)*.01*cos(v),.017*sin(v),sin(a)*.01*cos(v))) for v in ang(10)],
               .0027*scale,'tea' if i in (1,2,9) else 'cane',5,closed=True)
    g.done(c,mat)


# Suspended utensils and dried chillies


def swing(ob,i,mid,yaw,response,phase):
    # Rough pendulum periods depend on which implement weighs down an eyelet.
    freq=sqrt(9.81/(RAIL[i][2]*.84))/24
    for f in range(-4,127,3):
        wind=sum(exp(-((f-t-.52*i)/9.0)**2) for t in (29,88))
        swell=sin(freq*f+phase)
        forward=(.035*cos(.83*freq*f+phase*2)-.036*wind)*response
        sideways=response*(.048*swell-.104*wind+.022*cos(.109*f-.67))
        torsion=mid+yaw*(.68*sin((.066+.00765*(i%5))*f+phase*2.7)+.3*cos(.054*f+phase)+.55*wind)
        ob.rotation_euler=(pitch(forward)@roll(sideways)@turn(torsion)).to_euler('XYZ')
        if i==6 and ob.rotation_euler.z<0: ob.rotation_euler.z+=tau
        ob.keyframe_insert('rotation_euler',frame=f)
    for fc in ob.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'


def rail():
    hooks=Batch('hook_row')
    for i,(x,k,h,r,m,mid,yaw,response,phase) in enumerate(RAIL):
        pivot=P(base.HOOK_A)+P((x,-.013,-.069))
        hooks.space(pivot,turn(U(-.4,.43)))
        # Upper curl seated through the underside of FRAME's bar.
        hooks.path([(0,.006,.056),(0,.012,.062),(0,.022,.061),(0,.029,.055),
                    (0,.031,.047),(0,.027,.039),(0,-.002,.023),(0,-.008,.018),
                    (0,-.012,.011),(0,-.011,.004),(0,-.006,-.002),(0,.002,-.003),
                    (0,.009,-.001),(0,.014,.006),(0,.014,.012)],.0032,
                    'iron' if i in (0,4,9) else 'nickel',8)
        hooks.ball((0,.014,.012),.0035,'brass' if i%4 else 'solder',7,3)
        g=Batch('hanging_%02d_%s'%(i,k))
        g.path([(.011*sin(a),0,-.01+.0108*cos(a)) for a in ang(16)],.00295,'solder' if i%3 else 'nickel',7,closed=True)
        if k=='tongs':
            tongs(g,h)
        else:
            if 'nested' in k:
                grip(g,i,h,r,m,.012)
                grip(g,i,h-.003,r*.74,'iron' if i==4 else 'tea',-.013,slim=True)
            else: grip(g,i,h,r,m,0)
            if k=='nested_spider':
                spider(g,h,r,.012,'silver')
                spider(g,h-.003,r*.74,-.013,'brass',small=True)
            if k=='spider': spider(g,h,r,0,'nickel')
            if 'ladle' in k:
                ladle(g,h,r,.012 if i==4 else 0,i)
                if i==4: ladle(g,h-.003,r*.74,-.013,11)
            if k in ('slice','grater','paddle'): turner(g,k,h,r)
        ob=g.done(pivot)
        swing(ob,i,mid,yaw,response,phase)
    hooks.done()


def grip(g,i,h,r,m,y,slim=False):
    # Blade end of the wood stops short of a swaged ferrule.
    g.space()
    bottom=-h+r*(1.46 if i==3 else 1.12 if i in (5,7) else .985)
    length=min([.149,.169,.105,.082,.128,.103,.20,.14,.202,.089][i],h-r-.075)
    width=[.014,.014,.01,.018,.015,.012,.012,.014,.017,.015][i]*(.775 if slim else 1)
    metal='nickel' if i not in (3,8) else 'solder'
    g.rod((0,0,-.014),(0,y,-.046),.0053,'silver',9)
    g.space((0,y,0))
    if slim: length*=.71
    g.lathe([(width*.53,-.037-length),(width*.9,-.03-length),
          (width,-.022-length),(width*1.01,-.009-length),
          (width*.816,-.041),(width,-.037),(width,-.026),(width*.86,-.021),(width*.39,-.018)],
          m,14,cap=True)
    if i in [0,1,4,6,7,8,9]:
        # waxed cord binding, rubbed through near the knuckles
        count=10 if i in (0,8) else (4 if slim else 6)
        for j in range(count):
            z=-.029-length+.0035*j
            g.ring(width*.996,z,.00215,['tea','toast','iron','black','tea','cane',
                'brass','russet','henna','iron'][i] if j!=count-2 else 'raw',14,5)
        if i in (0,1,7,8):
            a=U(-2.4,-1)
            start=polar(width,a,z)
            g.ball(start,(.003,.003,.006),'toast')
            g.path([start,polar(.017,a-.01,z-.006),polar(.022,a-.28,z-.022),
                polar(.024,a-.52,z-.044)],[.002,.002,.0019,.0006],'raw',6)
    for z in [-.027,-.035-length]:
        g.rod((0,0,z-.0035),(0,0,z+.0035),width*.91,'brass' if i in (1,4,7) else 'nickel',14)
    for z in [-.052,-length+.008]:
        g.rod((0,-width*.95,z),(0,width*.95,z),.0034,'polish' if i%2 else 'brass',8)
    if i in [1,8]:
        for s in [-1,1]:
            g.path([(0,0,-length),(.008*s,0,-length-.031),(.009*s,0,bottom+.016),
                    (.012*s,0,bottom),(.032*s,.015,bottom-.021)],.0036,'silver',7)
    else:
        g.path([(0,0,-length),(0,0,-length-.037),(0,0,bottom+.035),(0,.003,bottom),
                (.002,.012,bottom-.015)],[.006,.006,.0065,.009,.008],metal,10)
    g.space()


def ladle(g,h,r,y,i):
    # deep drawn bowls with rolled and rubbed edges, backs turned on some
    g.space((0,y,-h),pitch(pi/2+.12*(i%3-1)))
    mat={0:'brass',4:'nickel',6:'ali',9:'silver',11:'silver'}[i]
    d=r*(.77 if i!=9 else .54)
    profile=[(r*sin(a),-d*cos(a)) for a in [.16,.35,.57,.76,.94,1.11,1.28,1.43,1.57]]
    profile+=[(u-.0023,v+.0022) for u,v in profile[::-1]]
    g.lathe(profile,mat,36,cap=True)
    g.ring(r-.0005,0,.0024,'nickel',40,6)
    g.ring(r*.94,-d*.362,.001,'solder',32,5)
    for s in [-1,1]:
        g.ball((s*.006,r*.91,-.327*d),.0042,'polish')
    if i==9:
        g.ring(r*.35,-d*.94,.0018,'brass',20,6)
    # Oxidised line behind the rim, scuffs and damp beads on each bowl.
    rs=random.Random(SEED*10+i)
    for j in range(16):
        a=rs.uniform(0,tau)
        b=rs.uniform(.58,1.47)
        v=polar(r*sin(b),a,-d*cos(b))
        if j%3:
            g.ball(v,rs.uniform(.0008,.0022),'water',7,3)
        else:
            g.path([polar((r+.00015)*sin(b),a+k*.055,-d*cos(b)) for k in range(7)],
                   .00042,'solder' if i==0 else 'polish',4,cap=False)
    g.space()


def spider(g,h,r,y,mat,small=False):
    g.space((0,y,-h),pitch(pi/2))
    d=r*(.47 if r<.105 else .425)
    g.ring(r,0,.0028,'iron' if small else 'nickel',48,7)
    g.ring(r-.003,-.0056,.00155,'solder',44,5)
    # A long double-loop spiral held with spokes and a twisted finish
    loops=8 if small else (16 if r>.10 else 13)
    points=[]
    for j in range(loops*32+1):
        u=j/(loops*32)
        a=tau*j/32
        shift=.0015*sin(6*a+u*11)+.0008*sin(12*a-u*32)
        points.append(polar((.058+.942*u)*r+shift*u,a,-d*(1-u*u)+.0019*sin(7*a+u*24)*u))
    g.path(points,.00125 if small else .00155,mat,5)
    for a in ang(8 if small else 12):
        g.path([polar(r*j/9,a,-d*(1-(j/9)**2)-.0023) for j in range(10)],.00147,'silver',5)
        g.path([polar(r-.006,a,-.008),polar(r+.001,a,-.004),polar(r+.003,a,.002),
                polar(r-.003,a+.021,.003),polar(r-.009,a+.04,-.005)],.00155,mat,5)
    strainer_mends(g,r,d,small)
    g.ring(.006,-d,.0019,'brass',12,5)
    for a in (.037,2.5,4.7):
        g.path([polar(r-.01,a,-.01),polar(r,a,-.002),polar(r+.006,a+.05,-.002),polar(r+.005,a+.094,-.007)],.0011,'silver',5)
    g.space()


def tongs(g,h):
    g.space()
    for s in [-1,1]:
        g.path([(0,0,-.016),(.009*s,0,-.022),(.012*s,0,-.035),(.011*s,0,-.18),
                (.015*s,0,-h+.057),(.021*s,0,-h),(.018*s,0,-h-.027)],.0046,'nickel',8)
        g.rod((.01*s,0,-.064),(.012*s,0,-.209),.0073,'tea',9)
        g.box((s*.018,0,-h-.011),(.006,.031,.052),'solder',roll(s*.052))
        for y in [-.015,.015]:
            g.rod((s*.018,y,-h+.014),(s*.018,y,-h-.037),.0023,'silver',6)
        for z in [-h+.006,-h-.024]:
            g.ball((s*.021,0,z),(.002,.004,.004),'brass',8,4)
        for j in range(5):
            g.rod((.011*s,-.016,-h+.01-j*.01),(.011*s,.016,-h+.01-j*.01),.0028,'silver',6)
    g.path([(.018*cos(a),.009*sin(a),-.19) for a in ang(12)],.0033,'brass',6,closed=True)


def turner(g,k,h,r):
    g.space((0,0,-h),pitch(pi/2))
    if k=='paddle':
        # rice spoon
        g.grid([[(r*cos(a)*u,r*sin(a)*1.26*u,.013*(u*u-1)-v) for a in ang(32)] for u,v in
           [(u,.004) for u in [.12,.4,.68,.91,1]]+[(u,0) for u in [1,.91,.68,.4,.12]]],'china',cap=True)
        g.path([(r*cos(a),r*sin(a)*1.26,-.002) for a in ang(32)],.0031,'jade',6,closed=True)
        g.path([(0,.051,-.003),(0,.062,-.005),(0,.078,-.005)],.0095,'jade',8)
        for a in (.17,.2,.237,3.81,3.92,4.57,4.61,5.99):
            g.ball((r*cos(a),1.26*r*sin(a),-.002),.00336,'iron',7,3)
        g.path([(.039*cos(a),.049*sin(a),-.0084) for a in ang(32)],.00149,'jade',5,closed=True)
    elif k=='slice':
        # wide wok shovel, rolled shoulders and sharpened toe
        def row(width,v):
            return [(r*x*width,r*v-.004*(1-x*x),.014*width*width*x*x+.012*(v+.4)**2)
                     for x in [j/8 for j in range(-8,9)]]
        rows=[row(w,v) for w,v in [(.86,-1),(.98,-.94),(1,-.76),(.99,-.53),(.95,-.17),
            (.93,.24),(.83,.46),(.67,.64),(.26,.9),(.18,1.08)]]
        g.grid(rows,'nickel',loop=False)
        inner=[[(x,y,z-.0025) for x,y,z in row] for row in rows]
        g.grid(inner[::-1],'solder',loop=False)
        for j in [0,-1]:
            g.grid([[row[j] for row in rows],[row[j] for row in inner]],'solder',loop=False)
            g.grid([rows[j],inner[j]],'solder',loop=False)
            g.path(rows[j],.0016,'polish',6)
            g.path([row[j] for row in rows],.00124,'silver',5)
        g.path([(0,.026,.008),(0,.042,.017),(0,.057,.025),(0,.067,.013),(0,.075,.0)],.0066,'nickel',8)
        for y in [.035,.049]: g.ball((0,y,.012*(.4+y/r)**2),.004,'brass')
    else:
        # Each tooth is a hole with a lifted cutting edge. The four curved
        # rail beads seal the envelope of the punched steel sheet.
        b=r*1.21
        for side in (-1,1):
            g.rod((r*side,-b,0),(r*side,b,0),.0025,'nickel',8)
            g.rod((-r,b*side,0),(r,b*side,0),.0024,'silver',8)
        for j in range(-3,4):
            for u in range(-2,3):
                x=u*2*r/5
                y=j*2*b/7
                outline=[];lower=[];upper=[]
                for n,a in enumerate(ang(12)):
                    q=cos(a);v=sin(a)
                    # 12 points around a rectangular grid cell
                    sx,sy=((1,0),(1,.5),(1,1),(0,1),(-1,1),(-1,.5),
                           (-1,0),(-1,-.5),(-1,-1),(0,-1),(1,-1),(1,-.5))[n]
                    outline.append((x+sx*r/5,y+sy*b/7,0))
                    lower.append((x+.0062*q,y+.0045*v,.0011*max(0,v)))
                    upper.append((x+.00585*q,y+.0034*v,.00335*max(0,v)))
                def offset(seq,dz): return [(a,b,c+dz) for a,b,c in seq]
                g.grid([offset(outline,-.0009),offset(lower,-.0009),offset(upper,-.0009),
                    offset(upper,.0009),offset(lower,.0009),offset(outline,.0009)],'silver')
                g.path(offset(upper[:7],.00096),.00053,'polish',5)
        for side in (-1,1):
            g.ball((side*.009,b-.002,.0015),.0031,'brass',7,3)
    g.space()


def pepper_string():
    """A short ristra hung up out of splash range, threaded through the stems.
    Tied to the clear part of the rail between the shovel and the last spider."""
    for name,col in [('sichuan',(.42,.029,.009)),('lacquer',(.63,.053,.018)),('clove',(.224,.058,.018))]:
        bs=material(name,col,.386)
        bs.inputs['Coat Weight'].default_value=.21
        bs.inputs['Coat Roughness'].default_value=.265
        nt=M[name].node_tree
        v=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        fold=noise(nt,v,122,3,(1,1,.34))
        bump(nt,bs,fold,.49,.00112)
        nt.links.new(craft._mix_color(nt,fit(nt,fold,.25,.73),[n*.46 for n in col],[n*1.39 for n in col]),bs.inputs['Base Color'])
        nt.links.new(fit(nt,fold,.28,.64,.55,.30),bs.inputs['Roughness'])
    pivot=at(base.HOOK_A,(.95,-.006,-.019))
    g=Batch('braid_loop')
    for j in range(4):
        g.path([(.004*j-.006,.014,.012),(.004*j-.006,.013,.005),(.003*j-.004,.006,0),
            (.002*j-.003,-.005,.002),(.003*j-.005,-.008,.013)],.00225,'cane' if j%2 else 'tea',5)
    g.ball((0,0,-.004),(.008,.007,.009),'toast')
    g.done(pivot)
    g=Batch('chillies')
    for i,b in enumerate(ang(3)):
        g.path([polar(.0032,b+j*1.11,-.0035*j) for j in range(57)],.00199,'toast' if i else 'cane',5)
    for j in range(4):
        g.ring(.007,-.043-.0032*j,.002,'henna',10,5)
        g.ring(.006,-.183-.0025*j,.002,'tea',10,5)
    for i in range(CHILLIES):
        a=2.4*i+.16*sin(i)
        z=-.053-.011*i
        g.space((0,0,z),turn(a))
        r=U(.008,.012);h=U(.059,.082)
        g.path([(0,0,0),(.009,.004,-.003),(.017,0,-.006),(.021,0,-.011)],.00196,'old',6)
        g.path([(.016,0,-.007),(.022,0,-.013),(.023,0,-.018)],[.003,.006,.008],'tea',7)
        # crooked point, sunken ribs, crinkled skin
        bend=U(-.015,.017)
        radial=U(.009,.021)
        rows=[]
        for j,scale in enumerate([.39,.92,1,1.05,.92,.845,.76,.64,.57,.54,.43,.24,.11,.036]):
            u=j/13
            center=P((.022+radial*sin(2.6*u)+.007*u,bend*u**1.5+.003*sin(6*u),-.014-u*h))
            rows.append([center+polar(r*scale*(1+.13*sin(4*b+u*2)+.082*sin(5*b-11*u)+U(-.064,.064)),b,.00143*sin(b*3+u*8)) for b in ang(13)])
        g.grid(rows[::-1],rng.choice(['sichuan','sichuan','lacquer','clove']),cap=True)
    g.space()
    for i in range(8):
        a=U(0,tau)
        g.path([polar(.001,a,-.178),polar(.006,a,-.193),polar(.008,a+.39,-.214),polar(.011,a+.9,U(-.239,-.216))],
                [.0018,.0014,.00096,.00047],'toast' if i%2 else 'raw',4)
    ob=g.done(pivot)
    for f in range(-4,128,3):
        wind=sum(exp(-((f-t)/10)**2) for t in (32,96))
        ob.rotation_euler=(.053*sin(.226*f)-.086*wind,.047*sin(.307*f)-.061*wind,.75*sin(.075*f)+wind*.86)
        ob.keyframe_insert('rotation_euler',frame=f)


# Kettle and pot lid


def kettle():
    g=Batch('tea_kettle')
    def panel(r,a,z):
        return r-(.0024*exp(-((sin(a+1.047)*5)**2+((z-.09)*57)**2))
            +.0017*exp(-((sin(a+2)*7)**2+((z-.047)*72)**2)))+.00047*sin(7*a+z*25)
    g.lathe([(.086,0),(.099,.002),(.112,.009),(.12,.026),(.123,.037),(.124,.049),(.124,.061),(.124,.077),(.124,.089),
             (.123,.103),(.117,.129),(.109,.141),(.095,.15),(.08,.156),(.074,.161),(.074,.17),(.069,.172),(.063,.163)],
             'boiler',72,cap=True,warp=panel)
    for r,z,w,m in [(.111,.013,.0032,'coal'),(.124,.069,.0016,'nickel'),(.121,.113,.0017,'nickel'),(.073,.167,.004,'solder')]:
        g.path([polar(panel(r,a,z),a,z) for a in ang(64)],w,m,6,closed=True)
    vessel=g; g=Batch("kettle_lid")
    g.lathe([(.07,.168),(.074,.176),(.05,.183),(.018,.185),(.012,.19),(.012,.2),(.018,.205),(.017,.21)],'silver',48,cap=True)
    g.ring(.069,.174,.0016,'iron',48)
    g.ring(.026,.185,.0018,'brass',32)
    g.ball((0,0,.206),(.023,.023,.017),'black',18,6)
    g.ball((0,0,.222),(.006,.006,.002),'nickel',10)
    for j in range(3):
        p=polar(.054,-.9+.14*j,.182)
        g.ball(p,(.003,.003,.0018),'iron',8,3)
    rattle(g.done(KETTLE,turn(.41)))
    g=vessel
    # swan-neck spout with rolled mouth, hollow bore and a hard water line
    g.path([(-.097,0,.067),(-.125,0,.069),(-.149,0,.079),(-.163,0,.093),
            (-.17,0,.112),(-.18,0,.15),(-.189,0,.165),(-.205,0,.175),(-.218,0,.181)],
            [.046,.04,.034,.028,.023,.019,.019,.022,.022],'solder',24,cap=False)
    g.space((-.218,0,.181),roll(-1.129))
    g.lathe([(.022,-.004),(.024,-.002),(.024,.001),(.022,.002),(.02,.001),(.0197,-.001),(.0197,-.017)],'nickel',24)
    g.rod((0,0,-.018),(0,0,-.016),.0205,'coal',22)
    for j in range(14):
        a=U(-pi,0)
        g.ball(polar(.0228,a,.001),U(.00063,.0017),'limescale',6,2)
    g.ring(.023,-.003,.00094,'heatmark',24,5)
    g.ball((-.022,0,-.002),(.003,.003,.005),'water',9,4)
    g.space((-.117,0,.068),roll(-pi/2))
    g.ring(.041,0,.004,'solder',28,6)
    for b in ang(6):
        g.ball(polar(.041,b,0),(.004,.004,.005),'nickel',7,3)
    g.space()
    for s in (-1,1):
        g.box((s*.094,0,.154),(.009,.032,.05),'iron')
        g.rod((s*.084,0,.17),(s*.117,0,.17),.009,'brass')
        g.ball((s*.117,0,.17),(.005,.012,.012),'silver',12)
        g.rod((s*.119,0,.17),(s*.124,0,.17),.006,'iron',6)
        g.rod((s*.106,0,.17),(s*.115,0,.17),.013,'solder',14)
    g.path([(.109*cos(a*pi/24),.03*sin(a*pi/24),.17+.143*sin(a*pi/24)) for a in range(25)],.008,'iron',10)
    g.path([(.109*cos(a*pi/24),.03*sin(a*pi/24),.17+.143*sin(a*pi/24)) for a in range(7,18)],.0145,'black',12)
    # repair binding on the split end of the handle
    for a in [7,17]+[13.65+i*.269 for i in range(12)]:
        t=a*pi/24
        g.space((.109*cos(t),.03*sin(t),.17+.143*sin(t)),roll(-math.atan2(.109*sin(t),.143*cos(t))))
        g.ring(.014,0,.00236,'brass' if a==7 or a==17 else 'toast' if a<15 else 'tea',16,5)
    g.space()
    # improvised keeper on the lid, small tarnished links under load
    begin=P((-.014,0,.19));end=P((-.102,-.003,.166))
    for k in range(18):
        u=k/17
        p=begin.lerp(end,u)+P((0,-.022*sin(u*pi),.004*sin(u*pi)))
        g.path([p+P((.0043*cos(a),.0025*sin(a)*(k%2),.0025*sin(a)*(1-k%2))) for a in ang(10)],
               .00093,'brass' if k%4 else 'solder',4,closed=True)
    for j in range(46):
        a=U(-2.59,.05)
        z=U(.042,.106)
        r=U(.00053,.00184)
        g.ball(polar(panel(.124,a,z),a,z),(r,r,r*1.5),'water',6,3)
    for j in range(33):
        a=U(-2.94,.1)
        z=U(.041,.102)
        span=U(.02,.35)
        g.path([polar(panel(.124,b,z),b,z) for b in [a+span*k/7 for k in range(8)]],
               U(.00031,.00064),rng.choice(['nickel','solder','heatmark']),4,cap=False)
    g.done(KETTLE,turn(.41))


def resting_lid():
    g=Batch('resting_lid')
    g.lathe([(.182,-.006),(.187,.003),(.185,.009),(.171,.01),(.164,.018),(.139,.023),(.131,.031),(.091,.042),(.043,.046),(.02,.048)],'ali',64,cap=True)
    for r,z in [(.183,.007),(.151,.022),(.132,.03),(.033,.047)]: g.ring(r,z,.0028,'silver')
    g.path([(-.05,0,.044),(-.038,0,.079),(.038,0,.079),(.05,0,.044)],.008,'iron')
    g.rod((-.034,0,.079),(.036,0,.079),.012,'tea')
    g.done((X-.504,B-.091,T+.1775),pitch(1.278)@turn(-.44))
    g=Batch('lid_cradle')
    for s in (-1,1):
        g.path([(s*.071,-.034,.058),(s*.071,-.051,.042),(s*.074,-.056,.016),(s*.074,-.052,.005),
                (s*.074,.044,.005),(s*.074,.048,.011),(s*.071,.028,.132),(s*.07,.016,.153)],
                .005,'iron',9)
    g.rod((-.07,.016,.153),(.07,.016,.153),.007,'tea')
    g.rod((-.07,-.051,.042),(.07,-.051,.042),.005,'silver')
    g.done((X-.504,B-.091,T))


# Ceramics and tools


def enamel_palette():
    for name,c in [('spearmint',(.193,.534,.394)),('milk',(.785,.773,.622)),('willow',(.083,.214,.364)),
                   ('rose',(.69,.087,.043)),('bean',(.255,.137,.062)),('indigo',(.036,.127,.258))]:
        bs=material(name,c,.263)
        bs.inputs['Coat Weight'].default_value=.38
        bs.inputs['Coat Roughness'].default_value=.182
        craft.vary(M[name],hue=.022,value=.26,rough=.192,scale=34)
        nt=M[name].node_tree
        v=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        bump(nt,bs,noise(nt,v,153,3),.051,.00024)


def brush_flower(g,a,r,z,size,bud,leaf):
    # Enamel transfer remnants, applied as curved brush strokes
    def outline(coords,w,m):
        pts=[]
        for x,y in coords:
            offset=z+size*y
            b=a+x*size/r
            pts.append(polar(r+size*y*.022,b,offset))
        g.path(pts,[size*f for f in w],m,5)
    outline([(-1.24,-.83),(-.76,-.60),(-.43,-.29),(-.08,-.21),(.56,-.33),(1.32,.08)],
           [.014,.046,.035,.04,.029,.014],leaf)
    for s in [-1,1]:
        outline([(.48*s,-.32),(.77*s,-.09),(1.10*s,.21),(1.19*s,.33)],
               [.015,.141,.086,.01],leaf)
        outline([(.62*s,-.27),(.87*s,-.46),(1.14*s,-.48),(1.26*s,-.43)],
               [.041,.125,.071,.011],leaf)
    for j,b in enumerate(ang(7)):
        b+=.16
        k=U(.76,1.1)
        outline([(x*cos(b+w),x*sin(b+w)+.15) for x,w in [(.09,.06),(.31*k,.074),(.52*k,.0),(.55*k,-.2)]],
                [.061,.168,.151,.026],bud)
    for b in ang(6):
        g.ball(polar(r+.00073,a+size*.16*cos(b)/r,z+size*(.15+.16*sin(b))),size*.062,'raw',6,2)


def porcelain():
    enamel_palette()
    # Stack nested by their unglazed feet. Contact plane determined by the
    # slope on the inside and the slight change in radius near the foot.
    x,y=H-.151,B-.151
    for i in range(BOWLS):
        g=Batch('rice_bowl_%02d'%i)
        m=['china','milk','china','china','milk','china','milk','china'][i]
        r=.0975+.0007*sin(i*3)
        g.lathe([(.036,.006),(.036,.001),(.038,0),(.04,.001),(.041,.008),(.058,.018),(.075,.032),
            (.089,.053),(r-.001,.072),(r,.078),(r,.08),(r-.002,.081),(r-.0045,.08),
            (.09,.065),(.085,.055),(.074,.041),(.061,.029),(.041,.018),(.029,.016)],m,56,cap=True)
        ink=['navy','henna','navy','jade','indigo','navy','willow','indigo'][i]
        g.ring(r-.0004,.072,.00146,ink,48,5)
        g.ring(.0917,.058,.0011,ink,48,5)
        if i in (1,4,7):
            g.ring(r-.0014,.069,.00082,ink,48,4)
            g.ring(.088,.052,.0011,ink,42,4)
            for a in ang(15):
                s=U(.85,1)
                g.path([polar(.092+.002*j,a+.08*j,.059+.004*j) for j in range(3)],
                       [.00055,.0022*s,.00074],ink,5)
                g.path([polar(.0962-.002*j,a+.16+.077*j,.067-.004*j) for j in range(3)],
                       [.00065,.00182*s,.00066],ink,5)
                g.ball(polar(.094,a+.148,.062),.0014,'rose' if i==4 else ink,5,2)
        g.ring(.039,.0014,.0013,'bean',28,5)
        g.ring(.0931,.076,.0009,ink,44,4)
        if not i:
            for a in ang(5):
                for b in ang(5):
                    g.path([polar(.072+t*.006*sin(b),a+t*.085*cos(b),.029+t*.008*sin(b)) for t in (.15,.66,1)],
                          [.002,.003,.0013],ink,5)
        # fine rim chips
        for j in range(3):
            a=U(-2.45,.52)
            g.ball(polar(r-.0012,a,.08),(.0016,.0016,.0013),'bean' if j==0 else 'linen',6,2)
        if i:
            x+=.0049*sin(i*1.7)
            y+=.0052*cos(i*1.7)
        # slightly deeper than a foot ring, terminating in tangent contact
        phi=.029*sin(i*1.17)
        g.done((x,y,T+sum(BOWL_STEPS[:i])),turn(.35+.9*sin(i*1.46))@pitch(phi))
    # Pair of porcelain tasting spoons left in the top bowl
    for i in range(2):
        g=Batch('sample_spoon_%d'%i)
        ink='indigo' if i==0 else 'willow'
        for z in (0,-.0027):
            g.grid([[(.025*u*cos(a),.042*u*sin(a),z+.017*u*u) for a in ang(22)]
                    for u in (.23,.46,.7,.89,1)],'milk')
        g.path([(.025*cos(a),.042*sin(a),.016) for a in ang(24)],.0024,ink,6,closed=True)
        g.ball((0,0,-.001),(.008,.012,.002),'milk')
        g.path([(0,.032,.01),(0,.045,.022),(0,.071,.05),(0,.10,.077),(0,.121,.093),(0,.126,.094)],
               [.009,.008,.007,.008,.010,.006],'china',12)
        g.path([(0,.051,.033),(0,.076,.059),(0,.105,.084),(0,.12,.095)],.0018,ink,5)
        g.done((x+(i-.5)*.071,y-.013,T+sum(BOWL_STEPS[:BOWLS-1])+(.0205 if i==0 else .0221)),turn([.458,-.281][i])@pitch(.122))


def utensils():
    sites=[(L+.093,F+.147,2.45),(L+.175,F+.065,1.71),(X+.022,B-.096,.44)]
    for i,(x,y,a) in enumerate(sites[:CUPS]):
        g=Batch('enamel_%d'%i)
        m=['milk','spearmint','china'][i]
        ink=['indigo','jade','rose'][i]
        g.lathe([(.039,.002),(.044,0),(.048,.001),(.051,.003),(.052,.009),(.054,.103),
                (.055,.114),(.051,.114),(.05,.01)],m,46,cap=True)
        g.ring(.054,.114,.0036,ink)
        g.ring(.0528,.101,.0012,ink,42,5)
        g.ring(.051,.008,.00145,'heatmark',36,5)
        g.path([(.051,0,.022),(.075,0,.026),(.089,0,.037),(.093,0,.066),(.089,0,.085),(.073,0,.093),(.05,0,.094)],.006,m,10)
        for u in [.023,.092]:
            g.ball((.053,0,u),(.004,.011,.012),m,10,4)
        for j in range(10):
            b=U(-pi,pi);u=.114 if j<6 else .007
            ds=U(.0013,.005)
            g.ball(polar(.055 if j<6 else .051,b,u),(.003,.003,ds),'iron')
            g.ball(polar(.056 if j<6 else .052,b+.023,u-.001),.0027,'heatmark',6,2)
        brush_flower(g,-1.04-a,.05364,.055,.032,'rose' if i!=2 else 'indigo','jade' if i!=1 else 'willow')
        for j,b in enumerate([-.62-a,-1.39-a,-.25-a]):
            for k in range(4 if j==0 else 2):
                shift=.048*k
                g.ball(polar(.0553,b+shift,.113+.0009*cos(k)),(.0036,.0036,.004 if k==2 else .0033),
                       'iron' if k!=1 else 'heatmark',7,3)
            g.ball(polar(.054,b+.041,.109),(.0027,.0027,.0047),'patina',6,3)
        if i==0:
            for j in range(STICKS):
                b=U(-1,.4) if j<6 else U(1,2.89)
                p=polar(U(.009,.024),b,.008)
                q=polar(U(.047,.073),b,U(.236,.296))
                g.rod(p,q,[.0026,.0042],rng.choice(['tea','henna','cane','reed']),8)
                g.rod(p.lerp(q,.81),q,.0045,'bakelite' if j%2 else 'henna',8)
                for d in [.918,.948]: g.rod(p.lerp(q,d),p.lerp(q,d+.008),.00481,'raw',8)
        if i==1:
            g.lathe([(.05,.021),(.051,.071),(.046,.070)],'tea',32,cap=True)
            g.rod((-.017,.006,.03),(.044,-.018,.219),.0039,'nickel',8)
            g.ball((.044,-.018,.218),(.005,.009,.019),'silver',9,4)
        if i==2:
            for b in (-1,.2,1.4):
                g.rod((0,0,.025),polar(.08,b,.215),.0047,'silver')
                g.ball(polar(.08,b,.224),(.017,.006,.029),'polish')
        g.done((x,y,T),turn(a))
    cook_crock()


def cook_crock():
    # Bamboo pot scrubber and kitchen shears behind the kettle
    c=(X-.421,Y+.05,T)
    g=Batch('crock')
    g.lathe([(.051,0),(.063,.004),(.069,.032),(.067,.139),(.06,.169),(.062,.179),
             (.068,.19),(.065,.198),(.057,.20),(.054,.197),(.054,.17),(.059,.026)],'jade',42,cap=True)
    g.ring(.065,.193,.004,'tea',38,6)
    g.ring(.067,.148,.0022,'black',36,5)
    g.ring(.068,.061,.0023,'tea',36,5)
    g.done(c)
    g=Batch('wok_brush')
    # Uneven bamboo bristles bound with twine
    for j in range(49):
        b=j*2.4; t=sqrt((j+.5)/49)
        h=U(.371,.428)
        g.path([polar(.011*t,b,.025),polar(.013*t,b,.206),polar(.022*t,b+.32,.278),
                polar(.031*t,b+.44,.31),polar(t*U(.034,.051),b+.49,h)],
               [.0029,.00291,.003,.0028,.002],rng.choice(['tea','toast','cane','old','honey']),5)
    for j in range(10):
        g.ring(.0225+.00085*j,.269+.00365*j,.00253,'henna' if j not in (1,4,9) else 'toast',20,5)
    g.done(at(c,(-.015,-.006,0)),roll(-.068)@pitch(.089))
    g=Batch('kitchen_shears')
    for s in [-1,1]:
        # blades meet at pin, bows above
        g.path([(s*.013,.003*s,.025),(-s*.004,.003*s,.267),(-s*.018,.003*s,.322)],
                [.003,.008,.006],'nickel',9)
        g.path([(.021*s+.016*cos(b),.003*s,.355+.036*sin(b)) for b in ang(22)],.0063,'henna' if s>0 else 'bakelite',8,closed=True)
    g.rod((0,-.011,.267),(0,.011,.267),.01,'brass',12)
    g.ball((0,-.012,.267),(.006,.003,.006),'iron',10,3)
    g.done(at(c,(.017,.009,0)),turn(.69)@roll(.072))

# Letter strokes (grid from top left, 10 x 10), warped with the labels.
BRUSH={
 '\u6cb9':[[(1,.9),(2.4,2.3)],[(.5,3.7),(2,4.7)],[(.8,8.2),(1.7,8.8),(2.85,5.98)],
       [(3.96,3.15),(4.18,9.4)],[(4.08,3.35),(9.2,3.0),(9.13,9.25)],
       [(6.47,.35),(6.56,8.95)],[(4.34,6.08),(8.87,5.91)],[(4.1,9),(9,8.83)]],
 '\u76d0':[[(.94,2.41),(5,2.14)],[(3.04,.62),(2.98,4.85)],[(.5,5.38),(5,4.22)],
       [(6.19,.43),(6.25,5.15)],[(6.34,2.24),(9.55,4.03)],[(1.9,5.97),(2.09,8.88)],
       [(1.98,6.02),(8.34,5.72),(8.22,8.8)],[(4.02,6.11),(4.06,8.9)],[(6.22,6.04),(6.19,8.84)],
       [(.47,9.13),(9.58,8.98)]],
 '\u7c73':[[(1.45,1.4),(3.18,3.56)],[(8.36,1.03),(6.53,3.55)],[(.57,4.63),(9.49,4.36)],
       [(4.99,.37),(5.07,9.44)],[(4.76,4.59),(2.89,7.12),(.63,8.72)],[(5.23,4.6),(7.33,7.27),(9.46,8.64)]],
 '\u8336':[[(.54,1.92),(9.22,1.76)],[(3.18,.46),(3.32,3.11)],[(6.86,.35),(6.72,3)],
       [(5.06,2.69),(3.12,4.24),(.58,5.27)],[(5.1,2.77),(7.46,4.15),(9.55,4.7)],
       [(2.04,6.09),(8.24,5.95)],[(4.87,4.51),(5,9.22),(3.87,9.16)],[(3.2,7.07),(1.06,8.78)],[(6.66,6.97),(8.91,8.72)]],
 '\u59dc':[[(2.63,.34),(3.68,1.38)],[(6.92,.26),(6.05,1.5)],[(1.06,1.94),(8.98,1.7)],
       [(1.76,3.15),(8.04,3.03)],[(4.89,1.91),(5,4.57)],[(.7,4.82),(9.27,4.48)],
       [(4.37,4.91),(2.92,7.48),(6.07,8.09),(8.61,9.54)],[(.6,6.21),(9.36,6.02)],
       [(7.34,6.12),(5.86,8.04),(3.91,9.01),(.96,9.48)]],
 '\u767d':[[(4.38,.34),(3.63,2.26)],[(1.74,2.08),(1.98,9.33)],[(1.99,2.29),(8.47,1.98),(8.32,9.31)],
       [(2.11,5.67),(8.09,5.46)],[(2.13,8.86),(8.22,8.72)]]
}

# Tins and brush lettering


def label(g,i,r,h):
    # hand torn rice paper, stains from the kitchen, a double rule on two of the tins
    ink=['henna','black','navy','black','china','tea'][i]
    paper=['straw','linen','straw','straw','henna','straw'][i]
    text=['\u7c73','\u8336','\u76d0','\u6cb9','\u767d','\u59dc'][i]  # Rice, tea, salt, oil, white and ginger
    side=min(.064,h*.648)
    slant=[.032,-.11,.047,-.117,.051,-.069][i]
    def p(x,y,delta=.00087):
        a=-pi/2+side*((x-5)+.2*slant*(y-5))/(10*r)
        return polar(r+delta,a,h*.46+side*((5-y)+slant*(x-5))/10)
    # curled edge
    rows=[]
    for j in range(9):
        row=[]
        for k in range(17):
            x=-.44+10.88*k/16
            y=10-1.25*j
            if j in (0,8): y+=U(-.135,.135)
            if k in (0,16): x+=U(-.19,.19)
            if k==0 and j<2: x+=.43*(2-j)
            row.append(p(x,y,.00056+U(-.0001,.0001)+(.00073 if j==8 else 0)))
        rows.append(row)
    g.grid(rows,paper,loop=False)
    for j in [0,8]: g.path(rows[j],.00053,paper,4)
    for j in [0,16]: g.path([row[j] for row in rows],.0005,paper,4)
    for stroke in BRUSH[text]:
        seq=[];width=[]
        for (x,y),(u,v) in zip(stroke,stroke[1:]):
            for t in (0,.27,.66):
                ax=x+(u-x)*t;ay=y+(v-y)*t
                seq.append(p(.88+.826*ax,.86+.824*ay,.00111))
                width.append((.026 if t==0 else .034)*side*U(.82,1.28))
        seq.append(p(.88+.826*u,.86+.824*v,.00111))
        width.append(.022*side)
        g.path(seq,width,ink,5)
    if i in (1,2,4):
        for y in (.57,9.52):
            g.path([p(x,y) for x in range(11)],.00063,ink,4)
    for j in range(10):
        x=U(.1,10)
        y=U(7.64,9.8) if j%2 else U(.1,2.8)
        g.ball(p(x,y,.00075),U(.0004,.0013),'tea_stain' if i!=4 else 'heatmark',5,2)


def spices():
    material('straw',(.734,.596,.344),.67)
    craft.vary(M['straw'],hue=.013,value=.53,rough=.22,scale=57)
    bs=material('chilli',(.231,.024,.007),.187)
    bs.inputs['Coat Weight'].default_value=.52
    nt=M['chilli'].node_tree
    bump(nt,bs,noise(nt,nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],184),.38,.002)
    coords=[(L+.049,F+.343,.041,.111),(L+.091,F+.525,.058,.155),
            (X-.217,F+.079,.048,.101),(X+.276,F+.058,.044,.089),
            (H-.093,B-.331,.052,.147),(H-.221,B-.305,.062,.166)]
    for i,(x,y,r,h) in enumerate(coords[:TINS]):
        g=Batch('seasoning_%d'%i)
        m=['henna','tea','jade','henna','navy','tea'][i]
        g.lathe([(r-.006,0),(r-.002,0),(r,.003),(r,.01),(r,h-.018),(r-.0018,h-.013),
                 (r-.002,h-.005),(r-.001,h-.002),(r-.003,h),(r-.005,h),(r-.004,h-.012),
                 (r-.005,.012)],m,42,cap=True)
        for z in [.0035,.009,h-.016,h-.002]: g.ring(r-.0003,z,.00178,'brass' if i%3==0 else 'nickel',36,5)
        label(g,i,r,h)
        for j in range(25):
            a=U(-3.1,0)
            z=rng.choice([U(.005,.012),U(h-.024,h-.016)])
            g.ball(polar(r-.00031,a,z),(.0016,.0016,U(.00094,.00365)),rng.choice(['patina','iron','solder']),6,2)
        if i==3:
            # open house chilli, spoon against inner edge
            g.lathe([(r-.003,.008),(r-.003,h-.008),(r-.01,h-.009)],'chilli',36,cap=True)
            for j in range(37):
                g.ball(polar(U(.001,r-.005),U(0,tau),h-.009),(.002,.0028,.0018),rng.choice(['henna','tea','chilli','foam']),6,3)
            g.path([(-.006,.003,.022),(.021,.009,.072),(.035,.012,.093),(.057,.014,.127),
                    (.069,.018,.167)],[.006,.0039,.0036,.0047,.0051],'nickel',8)
            g.ball((.068,.018,.168),(.008,.0036,.011),'silver',10,4)
            for b in [-2.32,-2.19,-2.09,-.78]:
                g.path([polar(r-.006,b,h-.009),polar(r-.002,b,h),polar(r+.001,b,h-.002),
                        polar(r+.001,b-.006,h-U(.015,.042))],[.002,.0026,.0013,.0009],'chilli',6)
        else:
            mat='brass' if i%2 else 'solder'
            g.lathe([(r+.0005,h-.011),(r+.002,h-.008),(r+.002,h+.001),(r,h+.003),
                    (r-.007,h+.004),(r-.009,h+.002),(r-.014,h+.002)],mat,36,cap=True)
            for a in ang(26):
                g.rod(polar(r+.002,a,h-.008),polar(r+.002,a,h),.00086,mat,4)
            g.ring(r-.005,h+.004,.0014,'polish',32,5)
            if i==2:
                for a in ang(7): g.ball(polar(.012,a,h+.0024),(.0026,.0026,.00061),'coal',6,2)
                g.ball((0,0,h+.0023),(.0026,.0026,.0007),'coal',6,2)
            if i in (1,5):
                g.lathe([(.014,h),(.009,h+.01),(.013,h+.013),(.014,h+.019),(.009,h+.022)],'black',16,cap=True)
        g.done((x,y,T),turn([-.6,.29,.84,.54,1.3,.47][i]))
    g=Batch('oily_cap')
    g.lathe([(.041,0),(.046,.002),(.047,.011),(.045,.012),(.043,.011),(.042,.003),(.035,.002)],'brass',32,cap=True)
    g.ring(.044,.01,.0019,'henna',32,5)
    g.ring(.038,.003,.002,'chilli',32,5)
    g.done((X+.201,F+.151,T),turn(-.84))


# Chopping block, blades and herbs


def board():
    # Axed wood block with a recessed steel hoop, a retaining tab and end checks
    bs=material('endgrain',(.313,.115,.047),.48)
    nt=M['endgrain'].node_tree; link=nt.links.new
    v=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    broad=noise(nt,v,9,4,(1,1,.31))
    grain=noise(nt,v,73,3,(1,1,.07))
    wave=nt.nodes.new('ShaderNodeTexWave')
    wave.wave_type='RINGS'; wave.rings_direction='Z'
    wave.inputs['Scale'].default_value=17
    wave.inputs['Distortion'].default_value=7
    wave.inputs['Detail Scale'].default_value=3
    wave.inputs['Detail'].default_value=4
    link(v,wave.inputs[0])
    rings=wave.outputs[0]
    col=craft._mix_color(nt,fit(nt,broad,.3,.68),(.128,.046,.022),(.434,.232,.116))
    col=craft._mix_color(nt,craft._math(nt,'MULTIPLY',.27,rings),col,(.074,.028,.014))
    link(col,bs.inputs['Base Color'])
    link(fit(nt,grain,.24,.76,.34,.6),bs.inputs['Roughness'])
    normal=bump(nt,bs,grain,.51,.0011)
    bump(nt,bs,rings,.19,.0004,normal)
    g=Batch('chopping_round')
    def radius(r,a,v):
        return r+.0015*sin(a*7)+.0008*sin(a*16)+.00066*cos(a*27)+.00034*cos(a*38+v*83)
    g.lathe([(.142,0),(.151,0),(.155,.003),(.157,.009),(.156,.016),(.155,.046),(.154,.051),
        (.151,.0545),(.144,.056),(.118,.056)],'endgrain',88,cap=True,warp=radius)
    g.lathe([(.154,.013),(.157,.013),(.158,.015),(.157,.032),(.155,.035),(.152,.035)],'solder',72,warp=radius)
    for a in ang(12):
        g.ball(polar(radius(.157,a,.025),a,.025),.004,'brass')
    for a in (-.94,-.27,1.7,2.8,-2.1):
        g.path([polar(radius(r,a+da,z),a+da,z) for r,da,z in [(.155,.011,.032),(.156,0,.045),
            (.152,.009,.054),(.145,0,.056),(.13,.005,.056),(.117,-.014,.056),(.094,-.034,.056)]],
            [.00091,.0012,.00142,.0013,.0014,.00062,.00013],'tea',5)
    for i in range(80):
        a=U(-.43,.37) if i<33 else U(-1,2.7)
        start=polar(U(.007,.09),U(0,tau),.05587)
        d=polar(U(.022,.128),a)
        g.rod(start-d*.37,start+d*.5,[.00053,.00024],rng.choice(['tea','old','split']),4)
    g.space(polar(.159,-1.43,.022),turn(-1.43))
    g.box(O,(.005,.043,.023),'iron')
    for s in [-1,1]: g.rod((0,.013*s,0),(.008,.013*s,0),.004,'silver',6)
    g.done(CHOP)
    cleaver()
    knife()
    scallion_heap()


def cleaver():
    """Heel up, toe buried slightly in the block. Rectangular blade with punched hole."""
    g=Batch('butcher')
    # plane of blade is X,Z. Work in X,Y before rotating into place.
    g.space(O,pitch(pi/2))
    edge=[(-.139,.013),(-.138,.005),(-.133,.001),(-.081,-.001),(-.034,-.001),
          (.009,.001),(.026,.003),(.028,.008),(.029,.056),(.036,.065),(.049,.067),(.054,.082),
          (.046,.086),(-.028,.088),(-.119,.088),(-.134,.087),(-.138,.082)]
    outline=edge
    center=P((-.116,.068,0))
    def loop(z,t=1):
        return [(x*t-.048*(1-t),y*t+.046*(1-t),z) for x,y in outline]
    g.grid([loop(-.00185,.986),loop(-.0011),loop(.0011),loop(.00185,.986)],'polish')
    # use tessellator for flat sides with a real through-hole
    from mathutils.geometry import tessellate_polygon
    hole=[center+polar(.0062,-a) for a in ang(18)]
    for z in [-.00185,.00185]:
        outer=list(map(P,loop(z,.986)))
        inner=[at(x,(0,0,z)) for x in hole]
        tris=tessellate_polygon([outer,inner])
        fs=[tuple(tri) if z>0 else tuple(reversed(tri)) for tri in tris]
        g.geom(outer+inner,fs,'solder',False)
    g.grid([[at(x,(0,0,z)) for x in hole] for z in [-.00185,.00185]],'iron')
    for sign in (-1,1):
        g.ring(.0061,sign*.00181,.00055,'nickel',18,5,center)
        g.grid([[(x,y+v,sign*.00198) for x,y in edge[2:7]] for v in (.0008,.006)],'nickel',loop=False)
        for i in range(33):
            x=U(-.124,.016)
            y=U(.011,.069)
            g.rod((x,y,sign*.00182),(x+U(-.008,.002),y+U(.003,.017),sign*.0018),.00021,'polish',4)
    # a stamped batch number, small punch marks
    for i in range(3):
        g.ring(.0027,.00186,.00067,'iron',10,4,(.003+i*.008,.071,0))
    g.space((.036,0,.076),roll(pi/2))
    g.lathe([(.009,0),(.014,.009),(.015,.022),(.013,.04),(.014,.096),(.017,.113),(.016,.119),
        (.012,.122)],'tea',18,cap=True)
    g.lathe([(.014,.002),(.016,.005),(.016,.019),(.014,.02)],'brass',18,cap=True)
    for u in [.033,.066,.101]:
        g.rod((0,-.015,u),(0,.015,u),.0038,'brass',10)
    g.ring(.015,.118,.0014,'silver',18,5)
    g.done(at(CHOP,(.004,.031,.067)),turn(.48)@roll(-.132))


def knife():
    g=Batch('utility')
    ps=[(-.116,-.015),(-.099,-.022),(-.074,-.024),(-.011,-.022),(.006,-.018),
        (.013,-.004),(.028,-.003),(.028,.004),(-.051,.004),(-.092,-.001)]
    g.grid([[(x,y,z) for x,y in ps] for z in [-.0012,.0012]],'nickel',cap=True)
    g.path([(x,y,.0013) for x,y in ps[:5]],.00075,'polish',5)
    g.rod((.01,0,0),(.127,0,.006),[.01,.012],'black',14)
    g.rod((.008,0,0),(.029,0,.001),.011,'silver',14)
    for x in [.048,.102]: g.rod((x,0,-.005),(x,0,.016),.0037,'brass',9)
    g.done(at(CHOP,(-.026,-.078,.062)),turn(.196)@roll(-.041)@pitch(.15))


def scallion_heap():
    """Cut ends, scuffed white bulbs, bruised green tubes, split tips and scraps."""
    for j,(name,c) in enumerate([('leek',(.067,.21,.031)),('spring',(.279,.49,.086)),('bulb',(.75,.742,.46))]):
        bs=material(name,c,.385)
        bs.inputs['Subsurface Weight'].default_value=.23
        bs.inputs['Subsurface Scale'].default_value=.0014
        bs.inputs['Coat Weight'].default_value=.29
        craft.vary(M[name],hue=.019,value=.42,rough=.13,scale=110)
    g=Batch('scallion_ends')
    for i in range(7):
        # stems cut at different lengths just behind the blade
        sx=-.083+U(-.015,.014)+.017*i
        g.space((sx,.087+.014*(i%2),.063+(i%2)*.009),turn(.55+U(-.22,.31)))
        g.path([(-.059,0,0),(-.045,0,.002),(-.024,.001,0),(.002,-.002,0)],
                [.005,.007,.0064,.0049],'bulb' if i%3 else 'spring',9)
        g.path([(-.004,0,0),(.022,-.002,.003),(.041,-.002,.003),(.067,-.003,.012)],[.006,.0062,.005,.004],'spring',8)
        for j in [-1,1]:
            g.path([(.021,0,.003),(.035,j*.003,.004),(.055,j*.005,.009),(.082,j*.012,U(.009,.019)),
               (U(.09,.143),j*.024,U(-.012,.033))],[.005,.005,.005,.0042,.0026],'leek' if j==1 else 'green',7)
        for j in range(3):
            g.path([(-.059,0,0),(-.065,-.004,.003),(-.072,U(-.017,.014),-.003)],.00069,'bulb',4)
    for i in range(28):
        g.space((U(-.056,.055),U(-.047,-.027),.059+U(0,.012)),turn(U(0,tau))@pitch(U(-.45,.65)))
        r=U(.003,.0061)
        g.lathe([(r-.0017,-.002),(r,-.002),(r,.002),(r-.0017,.002)],rng.choice(['green','spring','leek']),8,close=True)
    g.done(CHOP)


# Wipes and spillage


def cloth_palette():
    for name,c,dark in [('terry',(.622,.54,.369),(.051,.037,.025)),
                        ('selvedge',(.106,.287,.28),(.026,.082,.077)),
                        ('oldrose',(.492,.201,.151),(.168,.049,.031))]:
        bs=material(name,c,.73)
        bs.inputs['Sheen Weight'].default_value=.225
        nt=M[name].node_tree
        link=nt.links.new
        v=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        rough=noise(nt,v,361,3)
        coarse=noise(nt,v,26,5,(1,1,1.5))
        pat=fit(nt,coarse,.39,.573)
        col=craft._mix_color(nt,pat,c,dark)
        link(col,bs.inputs['Base Color'])
        link(fit(nt,coarse,.29,.68,.79,.46),bs.inputs['Roughness'])
        b=bump(nt,bs,rough,.79,.00126)
        bump(nt,bs,noise(nt,v,80,4),.35,.0019,b)


def cloths():
    cloth_palette()
    for i,(x,y,a) in enumerate([(X-.045,F+.055,-.051),(L+.187,B-.121,.22)]):
        g=Batch('wet_wipe_%d'%i)
        # fold up and back twice along its length, with wavy ridge, pulled corners,
        # and damp creases compressed against the steel
        phase=i*2.31
        color='terry' if i==0 else 'selvedge'
        stripe='oldrose' if i else 'selvedge'
        def point(u,v,k):
            twist=.84*sin(4.9*u+phase)+.44*sin(7.7*u+.75)
            width=.034+.005*sin(6*u+.91+phase)+.0036*cos(10*u+phase)
            dx=.096*(2*u-1)+.008*sin(4.6*v+u*10+k*.9+phase)+.004*cos(v*8+phase)
            dy=width*v+.006*sin(6*u+.7+phase)+.002*k*twist
            fold=((.5+.5*cos(u*10.8+v*3.3+phase))**3)*(.5+.5*v*v)
            z=.0012+.0014*(sin(v*5+u*21+phase)+cos(u*13.5-4*v))
            z+=.002*cos(u*41+v*5.8)+.001*sin(u*81+3*v)
            z+=.012*k+.004*(1+k)*twist*v
            z+=fold*(.006+.002*k)+.005*sin(9*v-6.7*u+k*.22+phase)
            z-=.007*k*(2*u-1)**4
            if k==2: z+=.006*(.45+.55*cos(4*v+5*u))+.002*sin(19*v+16*u)
            return P((dx,dy,max(.00078+.004*k,z*.89)))
        count=45 if i==0 else 20
        rows=[]
        for k in range(3):
            for j in range(19):
                v=(-1+2*j/18)*(-1 if k==1 else 1)
                rows.append([point(u/count,v,k) for u in range(count+1)])
        g.grid(rows,color,loop=False)
        # woven stripes, folded hem and ravelled loops
        for s in (-1,1):
            for u,w in [(.019,.003),(.074,.0027),(.103,.00154)]:
                section=[]
                for j in range(17):
                    p=point(.5+(.5-u)*s,j/8-1,2)
                    section.append(p+P((0,0,.00075)))
                g.path(section,w,stripe if u!=.019 else color,5)
            for k in range(3):
                edge=[point(.5+.5*s,j/11-1,k) for j in range(23)]
                g.path(edge,.00173,color,6)
                for j in range(0,22,2):
                    p=edge[j]
                    g.path([p,p+P((s*.003,U(-.003,.003),.002)),p+P((s*U(.003,.009),U(-.004,.004),max(-p.z+.001,-.006)))],
                           [.00066,.00052,.00024],color,4)
            g.path([point(u/count,s,2) for u in range(count+1)],.002,color,6)
        for j in range(36):
            p=point(U(.03,.95),U(-1,1),2)
            g.path([p,p+P((.001,0,.00155)),p+P((.0015,.001,.001)),p+P((.001,.0015,-.001))],
                   .00039,'linen',4)
        g.done((x,y,T),turn(a))


def wet_marks():
    """Surface deposits. Very thin clear arcs with a tide line, under the used
    station, and oily streaks dying away from the last pass with a dish cloth."""
    g=Batch('wet_rings')
    prints=[(X-.232,F+.068,.048),(X+.274,F+.069,.058),
        (X-.422,F+.183,.123),(X-.574,F+.139,.067),(X+.237,F+.231,.073),
        (L+.089,F+.135,.052),(L+.167,F+.223,.043),(H-.167,B-.152,.097),
        (H-.121,F+.43,.065),(X+.112,F+.10,.044),(X-.106,F+.081,.05),
        (X-.288,B-.123,.075),(X+.284,B-.142,.104),(L+.29,B-.174,.065)]
    for x,y,r in prints:
        a=U(-pi,pi)
        for j in range(4):
            width=U(.00068,.00232)
            span=U(.45,1.71)
            seq=[]
            for k in range(15):
                b=a+k*span/14
                seq.append(P((x,y,.00029))+polar(r+U(-.00065,.00065),b))
            g.grid([[p+polar(scale*width*U(.67,1.43),a+k*span/14) for k,p in enumerate(seq)]
                for scale in (-1,1)],rng.choice(['film','grease','grease']),loop=False)
            g.path(seq,.00042,'water',4,cap=False)
            a+=span+U(.042,.48)
        for j in range(5):
            b=U(0,tau)
            p=P((x,y,.00027))+polar(U(.63,1)*r,b)
            rad=U(.0012,.0048)
            g.ball(p,(rad,rad*.83,rad*.346),'water',6,3)
    for j in range(22):
        y=F+U(.003,.039)
        x=X+U(-.287,.04)
        length=U(.061,.185)
        g.path([(x+k*length/9,y+.005*(k/8)**2+.001*sin(k*.73+j*.04),.00042) for k in range(10)],
           [U(.0002,.0009)*sin(.25+k*.292) for k in range(10)],rng.choice(['film','grease','water']),4,cap=False)
    for j in range(30):
        x,y= rng.choice([(X-.18,F+.091),(X+.241,F+.123),(H-.165,F+.051),(L+.147,F+.101)])
        v=P((x,y,.00052))+polar(U(.005,.049),U(0,tau))
        r=U(.0018,.009)
        g.ball(v,(r,U(.4,1)*r,.00068),rng.choice(['grease','film','chilli' if j%7==0 else 'film']),7,2)
    for p in g.v: p.z=max(.000024,p.z)
    g.done((0,0,T))


def scatter():
    g=Batch('mince')
    for i in range(CRUMBS+SCRAPS):
        v=polar(.143*sqrt(U(0,1)),U(0,tau),.0572) if i%4 else P((U(-.21,.17),U(-.19,-.154),.0012))
        if i<SCRAPS:
            g.space(v,turn(U(0,tau)))
            r=U(.003,.0058)
            m=rng.choice(['green','lime','spring','leek'])
            if i%2==0:
                g.lathe([(r-.001,-.001),(r,-.001),(r,.0024),(r-.001,.002)],m,8,close=True)
            else:
                g.path([(-.008,-.001,.0007),(-.004,0,.0012),(.002,.0008,.0012),(.01,.001,.0025)],
                       [.002,.0024,.0021,.0011],m,6)
            g.space()
        else:
            g.ball(v,(U(.001,.004),U(.001,.004),.00165),rng.choice(['green','lime','foam','toast','henna']),5,2)
    g.done(CHOP)
    wet_marks()


# Blanching baskets and simmering stock


def blanch():
    for i,a in enumerate(BASKET_ANGLES[:BASKETS]):
        g=Batch('blanch_%d'%i)
        for j in range(9):
            g.ring(.068+.002*j,-.113+.0131*j,.00115,'silver',16,4)
        for k,b in enumerate(ang(24)):
            g.path([polar(.084,b,-.008),polar(.068,b-.17,-.113),polar(.004,b-.17,-.118)],.00087,'solder',5)
        g.ring(.084,-.0064,.0029,'nickel',44)
        g.ring(.083,-.010,.0016,'brass',36,5)
        g.ring(.069,-.112,.0021,'solder',24,5)
        # folded-over wire and heat-proof composite sleeve
        for s in [-1,1]:
            g.path([(.079,s*.024,-.022),(.084,s*.019,-.0063),
                (.111,s*.014,-.004),(.128,s*.012,-.0033),(.136,s*.009,-.0055),
                (.155,s*.004,-.017)],.00275,'nickel',7)
            g.rod((.081,s*.021,-.015),(.086,s*.021,-.015),.0037,'brass',8)
        span=[.272,.239,.258][i]
        g.space((.146,0,-.0165),roll(pi/2+.145))
        g.lathe([(.006,0),(.011,.004),(.011,.016),(.009,.028),(.011,span-.161),
            (.013,span-.153),(.011,span-.147),(.007,span-.145)],['henna','tea','toast'][i],14,cap=True)
        for t in (.006,.014,span-.151): g.ring(.011,t,.0019,'brass' if i!=1 else 'nickel',14,5)
        if i==0:
            # A split in this basket's handpiece was lashed with scrap brass.
            for j in range(5):
                g.ring(.011,.04+j*.0038,.00214,'brass' if j in (0,4) else 'tea',14,5)
            g.rod((-.0,-.012,.082),(.0,.012,.082),.0034,'brass',9)
            g.path([(.008*cos(u),.003,.012*sin(u)+span-.137) for u in ang(14)],.0021,'solder',6,closed=True)
        g.done(at(base.POT,polar(.132,a)),turn(a))
    dumplings()
    spring_onion()


def dumplings():
    """Gathered dough sheet: crimp around a dark core and trail the four corners.
    Small enough for S2, one solid skin instead of a subdivision per wrinkle."""
    M['wheat']=craft.dough('FIRE_wheat',(.88,.763,.47),wet_coat=.49,thickness_mm=.8,seed=8,wrinkles=.78,see_through=.22,inside=(.85,.585,.281))
    M['minced']=craft.dough('FIRE_minced',(.586,.207,.108),wet_coat=.12,see_through=0,thickness_mm=1.1,seed=9)
    for i in range(DUMPLINGS):
        a=BASKET_ANGLES[i%3]
        g=Batch('wonton_%d'%i)
        size=U(.0141,.01591)
        offset=U(0,tau)
        pleats=rng.randint(7,10)
        twist=U(-.57,.57)
        rows=[]
        n=30
        # axial distance, radius, amplitude of pinches
        profile=[(-.99,.13,0),(-.91,.43,.005),(-.67,.76,.03),(-.32,.96,.025),(.01,1,.04),
                 (.34,.958,.089),(.58,.84,.134),(.79,.68,.156),(.96,.429,.14),(1.1,.304,.12),
                 (1.22,.419,.159),(1.42,.68,.26),(1.65,.98,.286),(1.93,1.22,.36),(2.25,1.45,.43)]
        under=[]
        for k,(x,r,w) in enumerate(profile):
            row=[]
            extra=max(0,(x-1)/1.25)
            for b in ang(n):
                u=b+offset+twist*(.8+extra)
                waves=.71*sin(pleats*u)+.22*cos(u*(pleats+3))+.11*sin(3*u)
                corners=extra**2*(.45+.45*cos(4*u))
                rho=r+w*waves+corners*.37
                xx=x+corners*.76+.114*extra*cos(6*b)
                yy=rho*cos(b)*(1+extra*.21)+extra*extra*.45
                zz=rho*sin(b)*(.81-extra*.54)+.23*extra*sin(7*b)+.082*extra
                row.append((size*xx,size*yy,min(.01213,size*(zz+.21*extra))))
                under.append(max(0,min(1,1.43-x)))
            rows.append(row)
        g.grid(rows,'wheat',cap=False)
        g.ball(O,(size*.9,size*.91,size*.73),'minced',14,7)
        loc=at(base.POT,polar(.132,a,-.01358-.00033*(i%2)))
        loc+=polar(.024,a+pi*(i//3)+.93)
        ob=g.done(loc,turn(a+pi*(i//3)+U(-1.6,-.63)))
        attr=ob.data.attributes.new('under','FLOAT','POINT')
        attr.data.foreach_set('value',under+[0.]*(len(g.v)-len(under)))
        so=ob.modifiers.new('FIRE_skin','SOLIDIFY')
        so.thickness=.00063; so.offset=-1
        # slow wobble in the boiling stock
        craft.sway(ob,'rotation_euler',2,.51,10.9+i,231+i)
        craft.sway(ob,'location',2,.00153,4+i*.62,251+i)


def spring_onion():
    for j in range(3):
        g=Batch('scallions_%d'%j)
        # blanched mustard leaves with a raised central vein
        for k in range(2 if j==0 else 1):
            g.space(polar(.027,k*2.6),turn(U(0,tau)))
            rows=[]
            for u in [a/18 for a in range(19)]:
                width=(.001+.015*sin(pi*u)**.62)*(.91+.096*sin(27*u))
                rows.append([(.065*u-.036,v*width+.007*sin(3*u),
                    LEVEL+.00327+.0021*sin(u*12+v*.8)+.0016*v*v*cos(u*39)) for v in (-1,-.67,-.4,0,.4,.67,1)])
            g.grid(rows,'green',loop=False)
            g.path([row[3] for row in rows],[.0015-.001*k/18 for k in range(19)],'lime',5)
        for i in range(j,GREENS,3):
            c=polar(U(.009,.075),U(0,tau),LEVEL+.00126)
            r=U(.0028,.0059)
            g.space(c,turn(U(0,tau))@pitch(U(-.57,.55)))
            squash=U(.46,1)
            rows=[]
            for radius,z in [(r-.0015,-.001),(r,-.001),(r,.0013),(r-.0015,.0013)]:
                rows.append([(radius*cos(a),squash*radius*sin(a),z+.0006*cos(a*2)) for a in ang(8)])
            g.grid(rows,rng.choice(['green','green','lime']),close=True)
        for i in range(6):
            c=polar(U(.026,.053),U(0,tau),LEVEL)
            g.space(c,turn(U(0,tau)))
            # torn sprigs
            g.grid([[(.003*k,.004*sin(k*1.35)+j*.006*sin(k*.38),.003*cos(.62*k)+.0005*j)
                for j in [-1,0,1]] for k in range(9)],'green',loop=False)
        ob=g.done(at(base.POT,polar(.132,BASKET_ANGLES[j])))
        craft.sway(ob,'rotation_euler',2,1.21,19.3+j,603+j)
        craft.sway(ob,'location',2,.0025,4.3+j,614+j)


def simmer():
    broth=craft.broth('FIRE_stock',(.87,.72,.4),depth_tint=0,oil=.44,ripple=1.7,drift_mm_s=16,seed=7)
    M['stock']=broth
    nt=broth.node_tree
    nt.animation_data.action.name='FIRE_boiling'
    bs=craft.principled(broth)
    bs.inputs['Transmission Weight'].default_value=.8
    color=bs.inputs['Base Color']
    nt.links.new(craft._mix_color(nt,.53,craft._source(nt,color),(.883,.616,.222)),color)
    for node in nt.nodes:
        if node.type=='TEX_NOISE' and node.noise_dimensions=='4D':
            # increase fine ripple frequency independently of the oil
            node.inputs['Scale'].default_value=52
    g=Batch('stock')
    # keep the normal discontinuity off the rim with a wet meniscus
    rows=[]
    for r,z in [(.209,-.266),(.247,-.261),(.2506,LEVEL+.0024),(.249,LEVEL+.001),(.246,LEVEL)]+[(.244*(30-i)/30,LEVEL) for i in range(30)]:
        rows.append([polar(r,a,z) for a in ang(88)])
    g.grid(rows,'stock',cap=True)
    ob=g.done(base.POT)
    ob.shape_key_add(name='FIRE_still')
    key=ob.data.shape_keys
    key.name='FIRE_rolling_stock'
    for i in range(3):
        arc=ob.shape_key_add(name='FIRE_swell_%d'%i)
        arc.slider_min=-1
        for p in arc.data:
            x,y,z=p.co
            if z<LEVEL-1e-4: continue
            r=sqrt(x*x+y*y)
            d1=sqrt((x-.13*cos(2.1*i))**2+(y-.15*sin(2.1*i))**2)
            p.co.z+=max(0,min(1,(.25-r)*55))*.00175*(.72*cos(d1*140)+.31*cos(99*x+89*y+i*2))
        for f,val in [(0,-1),(5+i*.9,1),(10+i*1.8,-1)]:
            arc.value=val
            arc.keyframe_insert('value',frame=f+i*3)
    key.animation_data.action.name='FIRE_soup_swell'
    for fc in key.animation_data.action.fcurves: fc.modifiers.new('CYCLES')
    g=Batch('scum')
    # ringlets of foam washed to the lee side of the baskets
    for i in range(26):
        a=U(0,tau)
        d=U(.231,.241)
        for j in range(6):
            r=U(.0008,.0027)
            g.ball(polar(d+U(-.004,.004),a+.0118*j,LEVEL+.00049),(r,r,.66*r),
                   'water' if j%2 else 'foam',6,2)
    for i in range(BUBBLES):
        r=U(.0019,.0044)
        a=U(-.3,.47)+i%5*tau/5
        g.ball(polar(U(.228,.248),a,LEVEL+.0003),(r,r,.79*r),'foam' if i%4 else 'water',7,3)
    g.done(base.POT)
    for i in range(BREAKS):
        loc=at(base.POT,polar(U(.04,.22),U(0,tau),LEVEL+.00003))
        g=Batch('blip_%d'%i)
        r=U(.0074,.0138)
        g.ball(O,(r,r,min(.00865,.72*r)),'water',10,5)
        g.ring(.92*r,0,.00127,'foam',10,4)
        ob=g.done(loc)
        f=U(-24,0); period=U(10,26)
        for t,s,q in [(0,.01,.01),(.21,.04,.02),(.41,.88,.71),(.62,1,1),(.71,1.37,.087),(.90,1.6,.013),(1,.01,.01)]:
            ob.scale=(s,s,q)
            ob.keyframe_insert('scale',frame=f+t*period)
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'
            fc.modifiers.new('CYCLES')


# Fresh produce


def choy():
    # Blanching greens stand cut-end down in a chipped crock of water.
    for name,c,pale in [('shoot',(.128,.289,.05),(.399,.502,.104)),
                        ('gai',(.029,.115,.025),(.173,.294,.052)),
                        ('leaf',(.016,.068,.014),(.086,.202,.032)),
                        ('gold',(.62,.32,.012),(.936,.827,.08))]:
        bs=material(name,c,.39)
        bs.inputs['Subsurface Weight'].default_value=.29
        bs.inputs['Subsurface Scale'].default_value=.00115
        bs.inputs['Coat Weight'].default_value=.31
        bs.inputs['Coat Roughness'].default_value=.15
        nt=M[name].node_tree
        v=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        col=noise(nt,v,34,4)
        nt.links.new(craft._mix_color(nt,fit(nt,col,.32,.72),c,pale),bs.inputs['Base Color'])
        bump(nt,bs,noise(nt,v,183,4),.36,.00093)
    pos=(X+.289,B-.119,T)
    g=Batch('greens_jar')
    g.lathe([(.046,0),(.054,.001),(.058,.011),(.06,.047),(.058,.136),(.054,.15),(.057,.157),
             (.056,.163),(.05,.165),(.046,.161),(.048,.145),(.053,.023),(.044,.015)],'bean',36,cap=True)
    for z in (.019,.116,.126,.156):g.ring(.056 if z>.15 else .058,z,.0026,'old',36,5)
    g.lathe([(.053,.017),(.054,.105),(.05,.104)],'water',24,cap=True)
    g.done(pos)
    g=Batch('choy_sum')
    for i in range(STEMS):
        a=i*2.4
        hollow=U(.015,.033)
        start=polar(hollow,a,.014)
        h=U(.261,.329)
        g.path([start,polar(hollow*.78,a,.15),polar(hollow,a+.135,.193),
                polar(hollow+.013,a+.179,h*.81),polar(hollow+.029,a+.21,h)],
               [.0073,.007,.0055,.0045,.003],'shoot',8)
        for j in range(2):
            z=h*(.765 if j else .641)
            r=hollow+.008 if j else hollow+.001
            b=a+.152
            length=U(.066,.112)
            spread=U(.015,.032)
            tilt=U(-.013,.043) if j else U(.021,.046)
            shift=U(-.037,.037)
            sag=U(.006,.071)
            g.space(polar(r,b,z),turn(a+(.72 if j else -.612)))
            rows=[]
            for k in range(15):
                u=k/14
                w=spread*(sin(pi*u**1.35)**.62+.025)*(.86+.107*sin(26*u+i))
                row=[]
                for t in [-1,-.68,-.28,0,.28,.68,1]:
                    x=tilt*u+.02*sin(2.4*u)+.004*t*t*sin(21*u+i)
                    y=shift*u*u+w*t
                    v=length*u-sag*u*u*u-.007*t*t+(.002*sin(24*u+i)+.004*cos(32*u+i))*t
                    row.append(P((x,y,v)))
                rows.append(row)
            g.grid(rows,rng.choice(['gai','leaf']),loop=False)
            g.path([row[3] for row in rows],[.0027-.0025*k/14 for k in range(15)],'shoot',5)
            for k in [3,6,9]:
                for side in [-1,1]:
                    g.path([rows[k][3],rows[k+1][3+side],rows[k+3][3+2*side]],[.00074,.00057,.00018],'shoot',4)
            if i%2 and j:
                for k in [4,9,12]:
                    g.ball(rows[k][2],U(.001,.0021),'water',6,2)
        g.space()
        if i%3!=0:
            top=polar(hollow+.029,a+.21,h)
            for j in range(7):
                v=top+polar(U(.002,.011),j*2.4,.003+j*.0028)
                g.rod(top-P((0,0,.007)),v,.00115,'shoot',5)
                g.ball(v,(.0025,.0025,.0042),'shoot' if j>3 else 'gold',7,3)
                if j==2:
                    for b in ang(4):
                        g.ball(v+polar(.003,b,.004),(.0038,.0038,.0016),'gold',6,2)
    ob=g.done(pos)
    # Deform the free upper stems and leaves in the breeze
    ob.shape_key_add(name='FIRE_rest')
    key=ob.data.shape_keys;key.name='FIRE_greens'
    for i in (0,1):
        arc=ob.shape_key_add(name='FIRE_breeze_%d'%i)
        arc.slider_min=-1
        for p in arc.data:
            x,y,z=p.co
            factor=max(0,(z-.165)/.187)**2
            p.co+=P((.0142,.0015,-.002) if not i else (.003,-.006,.0022))*factor*(.84+.22*cos(68*x+32*y+z*34*i))
        for frame in range(0,129,4):
            wind=sum(exp(-((frame-t)/11.8)**2) for t in (32,95))
            arc.value=(.68*wind+.24*sin(.25*frame)) if not i else (.48*wind+.52*sin(.36*frame))
            arc.keyframe_insert('value',frame=frame)
    key.animation_data.action.name='FIRE_leaf_movement'


def aromatics():
    # Thumb of fresh ginger, three slices, a head of garlic and torn paper skin.
    for name,c,r in [('skin',(.527,.345,.147),.58),('ginger',(.767,.596,.233),.394),
                     ('garlic',(.763,.703,.569),.49),('lilac',(.484,.285,.238),.53)]:
        bs=material(name,c,r)
        bs.inputs['Subsurface Weight'].default_value=.24
        bs.inputs['Subsurface Scale'].default_value=.00165
        craft.vary(M[name],hue=.015,value=.41,rough=.147,scale=75)
        nt=M[name].node_tree
        v=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        bump(nt,bs,noise(nt,v,250,3),.47,.0012)
    g=Batch('ginger')
    for x,y,z,b,s in [(0,0,.022,.115,1),(-.011,.003,.021,1.95,.66),(.022,.002,.021,.927,.67)]:
        g.space((x,y,z),roll(pi/2-b)@pitch(.19))
        g.lathe([(u*s,k*s) for u,k in [(.008,-.045),(.017,-.038),(.022,-.021),(.018,-.004),
            (.019,.009),(.022,.02),(.021,.029),(.016,.037),(.017,.045),(.015,.049)]],
            'skin',24,cap=True,warp=lambda r,a,z:r*(1+.11*sin(3*a+25*z)+.04*sin(a*9+z*33)))
        for k,r in [(-.012,.020),(-.004,.018),(.001,.019),(.033,.018)]:
            g.ring(r*s,k*s,.00066,'old',18,4)
        g.lathe([(.015*s,.048*s),(.0145*s,.0492*s),(.011*s,.0495*s)],'ginger',18,cap=True)
    for j in range(3):
        g.space((.025+.005*j,-.026-.006*j,.002+j*.003),turn(.35*j)@pitch(.077*j))
        g.lathe([(.015,0),(.018,.001),(.017,.004),(.016,.005)],'ginger',18,cap=True,
                warp=lambda r,a,z:r*(1-.27*sin(a)**2+.072*sin(3*a)))
    for p in g.v:
        p.z=max(-.00055,p.z)
    g.done((X+.143,F+.082,T),turn(-.23))
    g=Batch('garlic')
    for j in range(9):
        a=tau*j/9
        g.space(polar(.018,a,.02),turn(a)@roll(-.343))
        rows=[]
        for r,z in [(.004,-.018),(.009,-.014),(.011,-.008),(.012,.002),(.009,.01),(.003,.022),(.001,.028)]:
            rows.append([(r*1.12*cos(b)-.003*z*z/.0005,r*.755*sin(b),z) for b in ang(13)])
        g.grid(rows,'garlic',cap=True)
        g.path([(.006,0,-.012),(.0131,0,.001),(.01,0,.009),(.004,0,.016)],[.001,.00071,.00086,.0004],
               'lilac',5)
    g.space()
    g.lathe([(.012,0),(.016,.004),(.017,.021),(.01,.039),(.006,.045),(.003,.059)],'garlic',14,cap=True)
    for b in ang(15):
        p=polar(U(.002,.014),b,.006)
        g.path([p,polar(.015,b,.004),polar(U(.016,.024),b+.19,.0013)],.00082,'cane',4)
    # curving fragments from the split papery outer layer
    for j in range(3):
        b=-.73*j-.15
        g.space(polar(.017,b,.013),turn(b))
        g.grid([[(.015*sin(u*2.37)+.016-.003*v*v,.007*v,.023*u+.002*sin(5*u+v)-.006)
            for v in (-1,-.52,0,.46,1)] for u in (0,.17,.32,.49,.65,.83,1)],'garlic',loop=False)
    # cracked-off clove, shaved end and violet papery edge
    g.space((-.036,-.023,.008),turn(-.45)@roll(pi*.48))
    g.lathe([(.005,-.017),(.008,-.013),(.009,-.004),(.007,.005),(.003,.014),(.001,.018)],'garlic',13,cap=True)
    g.path([(.006,0,-.012),(.009,-.002,-.001),(.004,-.002,.012)],.00064,'lilac',5)
    for p in g.v:
        p.x+=p.z*p.z*2.6
        p.z=max(-.0006,p.z)
    g.done((X-.551,F+.069,T),turn(.263))


def surface_deposits():
    bs=material('grease',(.183,.102,.045),.22)
    bs.inputs['Alpha'].default_value=.29
    bs.inputs['Coat Weight'].default_value=.51
    bs=material('film',(.348,.33,.283),.168,.49)
    bs.inputs['Alpha'].default_value=.47
    craft.vary(M['film'],hue=.018,value=.49,rough=.32,scale=45)

def steamer_trim(i,r,h,warp,pos):
    """Hand laced cane, a bound lift and the little order ticket tacked to a hoop."""
    g=Batch('cane_lacing_%d'%i)
    rs=random.Random(3039+i)
    rand=rs.uniform
    def pt(b,z,d=0):
        return polar(warp(r+d,b,z),b,z)
    # Raised, delaminating strips under the circumferential bindings and
    # dark scalds. Draw these along the actual grain of the tray.
    for j in range([6,10,14,12,14][i]):
        z=rand(.011,h*.33) if j%3 else rand(h*.52,h-.015)
        a=rand(-2.16,.074)
        span=rand(.03,.57)
        dz=rand(-.0032,.0015)
        w=rand(.0006,.0028)
        g.grid([[pt(a+span*t,z+dz*t+s*w*sin(.15+t*2.89)*rand(.56,1.22),
                    .00041+(.0005 if s else 0)) for t in [k/9 for k in range(10)]]
                    for s in (0,1)],rs.choice(['raw','toast','tea','old','tea']),loop=False)
    for j,b in enumerate([[-.11],[-1.31,-.53],[-1.89,-.76,.35],[-.61,-.55,-2.0],[-.055,-1.68]][i]):
        # Split slats tied from rim to rim with flat cane
        skew=rand(-.045,.028)
        for k in range(2 if j!=1 else 1):
            a=b+.027*k
            g.path([pt(a+skew*zz+dd,h*zz+offset,u) for zz,dd,offset,u in [
                (0,.004,.001,-.001),(0,.003,.003,.005),(0,-.003,.014,.005),
                (.21,0,0,.0019),(.56,.002,0,.0015),(.81,.003,0,.002),
                (1,.001,-.013,.005),(1,0,-.003,.004),(1,0,-.001,-.002)]],
                .00262 if k==0 else .0021,'raw' if k==1 else 'toast',5)
        for f in (.25,.78):
            g.ball(pt(b+skew*f,h*f,.003),.0033,'bronze' if i%2 else 'iron',6,3)
    if i in (2,4):
        a=-.27 if i==2 else -1.145
        z=h*.65
        # Hoop-mounted folded brass ears and a recessed rivet
        for s in [-1,1]:
            b=a+.201*s
            g.space(pt(b,z,.002),turn(b))
            g.path([(0,0,.017),(.0025,0,.011),(.009,0,.004),(.01,0,-.002),
                    (.003,0,-.011),(-.001,0,-.017)],.005,'bronze',7)
            for v in (-.014,.013):
                g.ball((.004,0,v),(.0035,.004,.004),'solder',7,3)
        g.space()
        z1=z-.034 if i==4 else z-.024
        g.path([pt(a+db,v,d) for db,v,d in [
            (-.168,z-.006,.009),(-.178,z+.002,.009),(-.218,z,.009),
            (-.226,z-.009,.018),(-.2,z1+.009,.029),(-.157,z1,.037),
            (-.122,z1,.038),(.13,z1,.038),(.171,z1+.001,.035),
            (.21,z1+.011,.025),(.224,z-.006,.012),(.209,z+.001,.009),
            (.175,z+.001,.009),(.163,z-.005,.009)]],.0043,'solder',7)
        g.space(pt(a,z1,.035),turn(a)@pitch(-pi*.5))
        g.lathe([(.006,-.038),(.01,-.036),(.011,-.031),(.009,.011),
                 (.011,.031),(.01,.036),(.006,.038)],'cane' if i==2 else 'tea',12,cap=True)
        for k in [-.033,-.028,.022,.026,.031]:
            g.ring(.010,k,.0019,'brass' if i==4 else 'henna',12,5)
        g.space()
    if i==3:
        a=-1.19
        for j in range(3):
            g.path([pt(b,.103-.0039*j-.003*cos(b*6)+.001*sin(b*9+j),.005)
                     for b in ang(92)],.00248,'tea' if j==2 else 'henna',5,closed=True)
        p=pt(a,h-.013,.012)
        g.space(p,turn(a))
        # bent pin curled round the cord to hold the menu
        g.path([(-.009,.014,.002),(-.004,.013,.007),(.002,.006,.009),(.004,0,.002),(.003,0,-.006)],
               .0022,'brass',7)
        g.rod((-.013,0,0),(.006,0,0),.003,'iron')
        g.ball((.005,0,0),.0054,'brass')
        bao_tag(P(pos)+p,a)
    g.done(pos)


def bao_tag(pos,a):
    # A curling piece of card hangs from a single brass fastener. Brush ink
    # follows the curvature. Coordinates are across and down the ticket in mm.
    material('rice_paper',(.82,.63,.31),.71)
    craft.vary(M['rice_paper'],hue=.016,value=.38,rough=.24,scale=68)
    g=Batch('bao_ticket')
    def card(x,y,d=0):
        curl=.0033*sin(y*.048+x*.008)+.003*cos(.097*x+.022*y)*y/152+.007*(y/146)**5
        return P((curl+.0001*y+d,.001*x,-.001*y))
    rs=random.Random(2)
    front=[]
    for j in range(22):
        row=[]
        for k in range(13):
            y=-9+154*j/21
            x=-36+k*6
            if k==0 or k==12: x+=rs.uniform(-.94,.96)
            if j in (0,21): y+=rs.uniform(-1,1.8)
            if j==21 and k<3: y-=(3-k)*3.1
            row.append(card(x,y))
        front.append(row)
    g.grid(front[::-1],'rice_paper',loop=False)
    for edge in (front[0],front[-1],[r[0] for r in front],[r[-1] for r in front]):
        g.path(edge,.00072,'rice_paper',4)
    for x in (-32,32):
        g.path([card(x,y,.00039) for y in range(-6,140,6)],.00094,'henna',4)
    for y in (-4,134,137):
        g.path([card(x,y,.00051) for x in range(-32,33,4)],.00086,'henna',4)
    meat=[[(1,2.4),(1,9.6)],[(1,2.55),(5,2.3),(9,2),(9.2,8.6),(8.9,9.6),(7.5,8.9)],
          [(5.2,.1),(4.9,2.65),(4,4.2),(2.3,5.6)],[(5,3.2),(7.6,5.1)],
          [(5,5.2),(4.4,6.9),(2.1,8.65)],[(4.8,6.7),(7.6,8.24)]]
    bun=[[(3.8,.1),(2.6,2.4),(.3,4.52)],[(3,2.03),(8.95,1.6),(8.69,5.15),(8.23,7.01),(6.97,6.28)],
         [(2.75,3.87),(6.25,3.66),(6.03,5.82),(2.83,6.1)],
         [(2.42,3.75),(2.36,8.4),(2.95,9.09),(5,9.32),(8.95,9.09),(9.6,8.4),(9.51,7.5)]]
    for j,letter in enumerate((meat,bun)):
        for stroke in letter:
            points=[];widths=[]
            for (x,y),(u,v) in zip(stroke,stroke[1:]):
                for k in [0,.33,.66]:
                    t=x+(u-x)*k
                    points.append(card((t-5)*5.73,11+61*j+(y+k*(v-y))*5.41-.25*t,.00079))
                    widths.append(.00216*rs.uniform(.75,1.25))
            points.append(card((u-5)*5.73,11+61*j+v*5.41-.25*u,.00079))
            widths.append(.00123)
            g.path(points,widths,'black',5)
    for i in range(18):
        y=rs.uniform(118,140)
        x=rs.uniform(-27,28)
        g.ball(card(x,y,.0004),(.00028,rs.uniform(.0004,.0019),rs.uniform(.0009,.0027)),'grease',5,2)
    ob=g.done(pos)
    for f in range(-5,130,3):
        gust=sum(exp(-((f-t)/9)**2) for t in (31,94))
        bob=.069*sin(f*.195)+.033*cos(f*.37)+gust*.31
        tilt=.123+.047*sin(.24*f)+gust*(.28+.11*cos(f*.71))
        ob.rotation_euler=(turn(a)@pitch(-.093+bob)@roll(-tilt)).to_euler()
        ob.keyframe_insert('rotation_euler',frame=f)

def boilover():
    """Tide lines around the starch residue. Each large stain has dried several
    times. The inner surface stays oily while the edges acquire a chalky crust."""
    rs=random.Random(26262)
    rand=rs.uniform
    g=Batch('starch_crust')
    for name,color,opacity in [('starch',(.55,.352,.145),.48),('boiled_dry',(.165,.089,.032),.64)]:
        bs=material(name,color,.48,.205)
        bs.inputs['Alpha'].default_value=opacity
        craft.vary(M[name],hue=.014,value=.65,rough=.43,scale=98)
    def surface(a,z,d=.00055):
        return polar(pot_radius(a,z)+d,a,z)
    # a half-wiped fan of overlapping trails, atomised splash and dried solids
    for j,(a,length,w) in enumerate([(-1.974,.058,.067),(-1.835,.186,.072),(-1.779,.096,.022),
              (-1.707,.075,.024),(-1.595,.036,.061),(-.741,.162,.033),(-.486,.085,.066),(-.44,.235,.027)]):
        rows=[]
        for k in range(28):
            u=k/27
            z=-.011-length*u
            b=a+.014*sin(8*u+j)+.006*sin(15*u-j)
            width=w*(.24+.66*exp(-13*u)+.33*exp(-((u-.965)*23)**2))*(1+.29*cos(16*u+j))
            width*=rand(.69,1.34)*(.29 if k==27 else 1)
            rows.append([surface(b+f*width,z,.00041+j*.000018) for f in (1,.5,0,-.5,-1)])
        g.grid(rows,'starch' if j in [0,1,2,6] else 'boiled_dry',loop=False)
        g.path([row[0] for row in rows],[rand(.00021,.00087) for row in rows],
               'tea_stain' if j%2==0 else 'patina',4,cap=False)
        g.path([row[-1] for row in rows],[rand(.00026,.00082) for row in rows],
               'limescale' if j in (1,3,6,7) else 'bronze',4,cap=False)
        for k in range(17):
            t=rand(.004,1)**1.78
            z=-.013-length*t
            b=a+rand(-1.6,1.6)*w
            r=rand(.00061,.00244)
            c=surface(b,z,.00019)
            g.space(c,turn(b))
            g.ball(O,(.00053,r,r*rand(.72,1.63)),rs.choice(['starch','boiled_dry','limescale','tea_stain']),6,2)
        g.space()
    g.done(base.POT)

def matches():
    # The drawer is out. A line of red heads peeks over the outer sleeve.
    g=Batch('safety_matches')
    g.box(O,(.036,.015,.054),'rice_paper')
    for sign in [-1,1]:
        g.box((.018*sign,0,0),(.00094,.013,.051),'tea')
        g.path([(.018*sign,-.0074,-.026),(.018*sign,-.0075,.026)],.00088,'old',5)
    g.box((0,-.00768,0),(.032,.0005,.05),'henna')
    for z in [-.022,.022]:
        g.rod((-.014,-.0081,z),(.014,-.0081,z),.0008,'linen',4)
    # Two little lateen sails against a disk of sun, an unlettered woodcut
    g.grid([[(.011*r*cos(a),-.0081,.003+.011*r*sin(a)) for a in ang(18)]
        for r in (.08,1)],'straw')
    for triangle in [[(-.006,-.005),(-.002,.01),(-.003,-.005)],[(0,-.005),(0,.014),(.006,-.004)]]:
        g.geom([(x,-.00839,z) for x,z in triangle],[(0,1,2)],'navy',False)
    g.path([(-.011,-.0083,-.005),(-.007,-.0083,-.008),(.007,-.0083,-.008),(.011,-.0083,-.005)],
           [.00051,.002,.002,.0004],'black',5)
    for z in [-.013,-.016]:
        g.path([(-.013+i*.002,-.0084,z+.001*sin(1.15*i)) for i in range(14)],.00068,'linen',4)
    for s in [-1,1]:
        g.box((s*.016,0,.03),(.001,.012,.009),'old')
    g.box((0,.006,.031),(.033,.001,.01),'split')
    for i in range(9):
        h=U(.031,.036)
        p=(-.012+.003*(i%5)*2,-.003+.006*(i//5),h)
        g.rod((p[0]+.001,p[1],.024),p,.00138,'raw',5)
        g.ball(p,(.0021,.0021,.0032),'henna' if i%3 else 'bakelite',6,3)
    g.done((X-.2866,F+.061,T+.03055),turn(.29)@roll(.247))
    g=Batch('burnt_splints')
    for i,(x,y,a) in enumerate([(-.305,.032,-.24),(-.298,.023,.28),(-.255,.016,.037),(-.376,.028,-2.89),(-.135,.112,1.7)]):
        g.space((X+x,F+y,T+.00139),turn(a))
        g.box((-.004,0,0),(.031,.0024,.00252),'raw' if i%2 else 'cane')
        p=(.021,.003 if i%2 else -.001,.0014)
        g.path([(.011,0,0),(.015,0,0),(.018,0,.0007),p],.00136,'coal',5)
        g.ball(p,(.0028,.0023,.0024),'iron' if i%2 else 'coal',6,3)
    g.done()


def snippings():
    # A wet strip clings to the knife, others have fallen over the steel hoop.
    g=Batch('chopped_chilli')
    for x,y,z,a,L0,m in [(.057,-.112,.065,.314,.059,'lacquer'),(.099,-.029,.064,.22,.037,'sichuan'),
                             (-.096,-.174,.008,.386,.042,'lacquer')]:
        g.space((x,y,z),turn(a))
        def tip(u):
            return P((u*L0,.014*(u**2-u*.35),.0016*sin(u*10)+.002*u*u))
        rows=[]
        for j in range(13):
            u=j/12
            radius=.0081*(1-.98*u**2.4)*(.97+.1*sin(14*u))
            rows.append([tip(u)+P((.0015*sin(b)*cos(u*pi/2),radius*cos(b),radius*sin(b))) for b in ang(12)])
        g.grid(rows,m,cap=True)
        if y==-.112:
            g.path([(-.022,.005,-.004),(-.009,0,-.001),(-.004,0,0),(.002,0,0)],
                   [.001,.002,.0069,.0074],'leek',7)
        else:
            g.path([(-.001,.007*cos(a),.007*sin(a)) for a in ang(13)],.0015,'henna',6,closed=True)
            for i in range(4):
                g.ball((-.001,.003*cos(1.7*i),.003*sin(1.7*i)),(.0011,.002,.0017),'ginger',6,2)
    for i in range(17):
        x=U(-.046,.032)
        g.space((x,U(-.136,-.105),.05673),turn(U(0,tau)))
        g.ball(O,(.0022,.00164,.00084),'ginger' if i%3 else 'lacquer',6,2)
    g.done(CHOP)
    g=Batch('onion_skins')
    for i in range(9):
        a=U(-1.93,-1.27) if i<6 else U(-.76,-.5)
        g.space(O,turn(a+.043*sin(i*4)))
        length=U(.017,.043)
        end=U(.165,.18)
        spread=U(-.038,.055)
        rows=[]
        for j,(r,z) in enumerate([(.118,.0568),(.129,.0576),(.141,.057),(.15,.0566),(.157,.054),
                 (.16,.049),(.162,.045-length*.27),(.163,.044-length*.44),(end-.003,.047-length*.8),(end,.053-length)]):
            width=U(.0022,.0048)
            q=j/9
            rows.append([(r+q*.00091*abs(t),.004*sin(q*6)+q*q*spread+t*width,
                      z+.0042*(1-q)*sin(i+q*11)**2+.0025*(t*t)*sin(i+q*6)**2) for t in (-1,0,1)])
        g.grid(rows,'shoot' if i%3 else 'spring',loop=False)
        g.path([row[1] for row in rows],.00123,'bulb' if i%3==1 else 'leek',5)
    # half-rings, fallen greens and a bruised end with roots
    for i in range(19):
        x=U(-.054,.137)
        y=U(-.19,-.169)
        r=U(.0043,.0078)
        g.space((x,y,.0032),turn(U(0,tau))@pitch(U(-.23,.38)))
        g.lathe([(r-.002,-.003),(r,-.003),(r,.003),(r-.0023,.003)],
                rng.choice(['spring','bulb','shoot','leek']),9,close=True)
    g.space((.07,-.174,.0067),turn(.294))
    g.path([(-.04,0,.002),(-.034,0,0),(-.022,.001,0),(.007,0,0)],
           [.004,.0075,.007,.005],'bulb',8)
    for i in range(8):
        g.path([(-.037,0,.001),(-.049,U(-.004,.005),-.003),
            (U(-.07,-.05),U(-.009,.011),-.005)],.00095,'raw',4)
    g.path([(.005,0,0),(.024,0,.001),(.062,.004,.002),(.076,.01,.001)],
           [.0056,.0049,.004,.0014],'shoot',8)
    for p in g.v:
        p.z=max(0,p.z)
    g.done(CHOP)
    g=Batch('stuck_to_blade')
    for i in range(11):
        x=U(-.088,.014)
        g.space((x,-.0029,U(.012,.047) if i%4==1 else U(.004,.012)),pitch(pi*.5)@turn(U(0,tau)))
        r=U(.0024,.0056)
        g.lathe([(r-.00143,-.001),(r,-.001),(r,.001),(r-.0015,.001)],
            rng.choice(['spring','shoot','green','bulb']),8,close=True)
    g.done(at(CHOP,(.004,.031,.067)),turn(.48)@roll(-.132))


def puddles():
    bs=material('broth_residue',(.358,.188,.049),.134,.13)
    bs.inputs['Alpha'].default_value=.72
    bs.inputs['Coat Weight'].default_value=.85
    nt=M['broth_residue'].node_tree
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    bump(nt,bs,noise(nt,uv,92,2),.19,.00059)
    g=Batch('pools')
    # clear oiled stock alternating with greasy splashes, gathering over a wipe mark
    for i,(x,y,rx,ry,t) in enumerate([(.153,.042,.085,.029,-.07),(-.171,.057,.058,.032,.44),
                         (-.457,.097,.063,.031,.35),(.376,.039,.054,.027,-.074),
                         (.071,.164,.103,.05,.09),(-.624,.033,.069,.02,-.046)]):
        g.space((x,y,0),turn(t))
        border=[]
        for a in ang(34):
            r=(1+.086*cos(5*a+i)+.17*sin(3*a-i)+U(-.094,.094))
            border.append(P((rx*r*cos(a),ry*r*sin(a),.00046)))
        g.grid([[(v.x*q,v.y*q,h) for v in border] for q,h in [(1,.00017),(.996,.0008),(.92,.0013),(.4,.00136)]],
            'broth_residue' if i%2==0 else 'film',cap=True)
        g.path(border,.00087,'water',4,closed=True)
        for k in range(9):
            v=rng.choice(border)
            r=U(.0013,.0041)
            g.ball(v,(r,r*.8,r*.42),rng.choice(['broth_residue','foam','grease','water']),6,2)
    for p in g.v:
        p.z=max(.00006,p.z)
        p.y=max(.005,p.y)
    g.done((X,F,T))


def lunch_debris():
    matches()
    snippings()
    puddles()

def grip_rag():
    # A folded, scorched strip protects the vendor's fingers on the hot ear.
    # Arc length is measured from the crown of the handle. Free corners twist
    # in different directions but the portion resting on metal never shifts.
    g=Batch('hot_grip_cloth')
    bs=material('rag',(.235,.252,.235),.76)
    bs.inputs['Sheen Weight'].default_value=.36
    nt=M['rag'].node_tree
    coord=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    mask=noise(nt,coord,36,4,(1,1,.67))
    nt.links.new(craft._mix_color(nt,fit(nt,mask,.37,.653),(.59,.52,.358),(.109,.082,.065)),bs.inputs['Base Color'])
    bump(nt,bs,noise(nt,coord,459,3),.61,.0012)
    rows=[]
    for j in range(49):
        t=(j-24)/24
        v=(abs(j-24)-6)/18
        s=-1 if j<24 else 1
        row=[]
        for k in range(27):
            u=(k-13)/13
            ripple=.63*sin(9*u+.52+t*1.56)+.27*cos(15*u+t*.73)+.22*sin(23*u-t*1.333)
            y=u*.0415-.004+.0033*cos(u*7.31+1.6*t)
            r=.0182+.0024*ripple
            if v<0:
                x=s*r*cos(-v*pi/2)
                z=r*sin(-v*pi/2)
            else:
                length=(.133 if s>0 else .089)+.022*sin(1.9*u+.92*s)+.004*cos(9*u)
                z=-v*length
                x=s*(r+.009*v*ripple+.012*v**2+.01*v*sin(v*7+u*3))
                y+=.008*v*cos(2*u+1.4*v)-.018*v*v
            row.append(P((x,y,z)))
        rows.append(row)
    for j in range(48):
        m=['rag','selvedge','rag','navy','rag','rag','oldrose'][j] if j<7 else {
            40:'navy',42:'selvedge',43:'selvedge',45:'oldrose',46:'navy'}.get(j,'rag')
        g.grid([rows[j+1],rows[j]],m,loop=False)
    for k in (0,-1,2,23):
        g.path([row[k] for row in rows],.00147 if k in (0,-1) else .00086,
               'rag' if k in (0,-1) else 'selvedge',5)
    for j in [0,-1]:
        g.path(rows[j],.00191,'rag',6)
        for p in rows[j]:
            d=U(.002,.013)
            g.path([p,p+P((.001,U(-.002,.002),-d*.63)),
                    p+P((U(-.004,.002),U(-.003,.003),-d))],[.00099,.00074,.00039],
                    'linen' if j==0 or U(0,1)<.7 else 'rag',4)
    ob=g.done(at(base.POT,polar(.332,.17,-.071)),turn(.17))
    ob.shape_key_add(name='FIRE_grip_fixed')
    keys=ob.data.shape_keys
    keys.name='FIRE_cloth_corners'
    for i in range(2):
        key=ob.shape_key_add(name='FIRE_cloth_lift_%d'%i)
        for p in key.data:
            x,y,z=p.co
            m=max(0,(-z-.02)/.126)**1.58
            p.co+=P((.028 if x>0 else .011,-.022,.021) if not i else (.012,.007,.012))*m*(.68+.28*cos(88*y-49*z+i))
        for f in range(-4,128,3):
            gust=sum(exp(-((f-t)/9.4)**2) for t in (32,93))
            key.value=(.12+.81*gust)*(.76+.24*sin(f*.67+i))
            key.keyframe_insert('value',frame=f)
    keys.animation_data.action.name='FIRE_cloth_gust'


def spill_vapour():
    """Short, thin threads escaping the seams and the mouth of the kettle.
    Keep the major plume, volumes, and the area over the stock entirely to LIFE.
    Each wisp is an undulating, translucent strip with a drifting opacity field.
    Local dimensions are normalized so the strip's edges dissolve completely.
    """
    for i,(source,width,height,tilt,amount) in enumerate([
            (at(KETTLE,turn(.41)@P((-.217,0,.181))),.086,.267,-.38,.52),
            (at(STACK,polar(.261,-.85,.568)),.157,.184,.23,.53),
            (at(STACK,polar(.254,-1.76,.449)),.112,.274,-.18,.46),
            (at(STACK,polar(.253,-.21,.347)),.109,.252,.19,.4)]):
        name='breath_%d'%i
        m=M[name]=bpy.data.materials.new('FIRE_'+name)
        m.use_nodes=True
        nt=m.node_tree; nt.nodes.clear()
        make=lambda k:nt.nodes.new('ShaderNode'+k)
        link=nt.links.new
        mathop=lambda op,a,b:craft._math(nt,op,a,b)
        add=lambda a,b:mathop('ADD',a,b)
        mul=lambda a,b:mathop('MULTIPLY',a,b)
        clear=make('BsdfTransparent')
        haze=make('BsdfDiffuse')
        haze.inputs[0].default_value=(.82,.87,.91,1)
        back=make('BsdfTranslucent')
        back.inputs[0].default_value=(.73,.79,.821,1)
        combined=make('AddShader')
        link(haze.outputs[0],combined.inputs[0])
        link(back.outputs[0],combined.inputs[1])
        mix=make('MixShader')
        link(clear.outputs[0],mix.inputs[1]);link(combined.outputs[0],mix.inputs[2])
        link(mix.outputs[0],make('OutputMaterial').inputs['Surface'])
        coord=make('TexCoord').outputs['Object']
        sep=make('SeparateXYZ')
        link(coord,sep.inputs[0])
        x,_,z=sep.outputs
        drift=make('Mapping')
        drift.inputs['Scale'].default_value=(1.,1.,height/(width*1.52))
        link(coord,drift.inputs[0])
        craft.drift(drift.inputs['Location'],'default_value',2,-(.16+.024*i)/24/width)
        flow=craft._noise(nt,2.91,detail=3.41,seed=i+1,coords=drift.outputs[0],dims='4D')
        flow.inputs['Distortion'].default_value=.43
        craft.drift(flow.inputs['W'],'default_value',None,.018+i*.003)
        n=flow.outputs[0]
        col=make('SeparateXYZ')
        link(flow.outputs[1],col.inputs[0])
        wobble=mul(add(col.outputs[1],-.5),add(.16,mul(z,.91)))
        r=mathop('ABSOLUTE',add(x,wobble),0)
        dist=mathop('DIVIDE',r,add(.063 if i==0 else .143,mul(z,.28)))
        shape=mul(fit(nt,dist,.057,1),fit(nt,z,0,.043))
        body=mul(fit(nt,n,.329,.662),fit(nt,z,.99,.082))
        alpha=mul(amount,mul(shape,mul(body,fit(nt,mathop('ABSOLUTE',x,0),.49,.29))))
        link(alpha,mix.inputs[0])
        nt.animation_data.action.name='FIRE_rising_%d'%i
        g=Batch(name)
        g.grid([[(v,-(.07*v*v+.28*t+.23*sin(5*t)*(.21+t)),t)
               for v in [k/10 for k in range(-5,6)]] for t in [j/14 for j in range(15)]],name,loop=False)
        ob=g.done(source)
        ob.scale=(width,width,height)
        ob.visible_shadow=False
        for f in range(-5,128,4):
            gust=sum(exp(-((f-t)/10.6)**2) for t in (33,94))
            angle=tilt+.095*sin(f*.17+i*2)+gust*.26
            ob.rotation_euler=(turn((.30,.72,.06,1.21)[i])@roll(angle)).to_euler()
            ob.keyframe_insert('rotation_euler',frame=f)


def rattle(ob):
    # The loose cover catches the pressure every now and then. Pivot on the
    # spout side. The short safety chain is anchored over the same side.
    for f in range(-3,125):
        k=sum(exp(-((f-t)/w)**2) for t,w in [(7,5),(38,9),(71,3),(99,6)])
        angle=-.027*k*(.54+.46*cos(f*2.55))-.0021
        pivot=P((-.068,0,.169))
        rs=roll(angle)@pitch(.0027*sin(f*1.7)*k)
        ob.location=P(KETTLE)+turn(.41)@(pivot-rs@pivot)
        ob.rotation_euler=(turn(.41)@rs).to_euler()
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_euler',frame=f)

def snared_noodles():
    """Two thin strands missed the last bowl. One end adheres to the grip
    while the damp loops hanging below it twist slightly under their weight."""
    M['egg']=craft.dough('FIRE_egg',(.834,.583,.194),wet_coat=.39,thickness_mm=.61,
                         see_through=0,wrinkles=.43,seed=63)
    g=Batch('noodles')
    for j in range(2):
        r=.00152 if j else .00177
        dx=.019*j
        # Start on the underside, follow the cylinder over and down.
        h=-.0205-.145*dx
        q=[(.308+dx+.005*cos(t),.0106*sin(t),h+.01073*cos(t)) for t in [-2.26+i*.21 for i in range(21)]]
        q.extend([(.305+dx+.004*sin(t*10+j),.011+.004*sin(t*13)+.002*cos(21*t+j),
                   h-.005-(.084-.036*j)*t) for t in [i/19 for i in range(1,20)]])
        if j==0:
            q.extend([(.302+.009*(1-cos(t)),.011-.009*sin(.8*t),h-.089-.012*sin(t)) for t in [i*pi/11 for i in range(1,12)]])
            q.extend([(.32-.002*sin(t*9),.006-.008*t+.004*cos(9*t),h-.089+.033*t) for t in [i/11 for i in range(1,12)]])
        g.path(q,[r*(1+.083*sin(i*2.43)) for i in range(len(q))],'egg',7)
        g.ball(q[-1],(.0021,.0022,.0035),'water',8,4)
    ob=g.done(base.POT,turn(BASKET_ANGLES[-1]))
    ob.shape_key_add(name='FIRE_grip_rest')
    key=ob.shape_key_add(name='FIRE_strands')
    key.slider_min=-1
    for p in key.data:
        x,y,z=p.co
        p.co+=P((.0035,.017,.0013))*max(0,(-z-.031)/.092)**1.4*(.88+.12*cos(131*x))
    for f in range(-4,127,2):
        wind=sum(exp(-((f-t)/8.2)**2) for t in (34,98))
        key.value=.48*wind+.35*sin(.41*f-.28)*(.65+wind)+.158*sin(.32*f)
        key.keyframe_insert('value',frame=f)
    keys=ob.data.shape_keys
    keys.name='FIRE_steam_draft'
    keys.animation_data.action.name='FIRE_noodle_twitch'


def strainer_mends(g,r,d,small):
    # Turned-over binding wire, followed by a dark patch where broken spokes
    # are doubled up. Repaired places differ on each sieve.
    a={.092:.16,.112:3.76}.get(r,2.23)
    for j in range(6 if not small else 3):
        b=a+j*.039
        g.path([polar(r+.0044*cos(t),b+.033*t/tau,.0045*sin(t)) for t in ang(9)],
               .0018,'bronze' if j!=2 else 'brass',5,closed=True)
    for j in (-1,1):
        c=a+.053*j
        g.path([polar(r-.007,c,-.01),polar(r+.002,c-.005,.004),polar(r+.004,c+.048,.003),
                polar(r+.006,c+.077,-.004),polar(r+.004,c+.13,-.006),
                polar(r-.002,c+.151,-.002)],.00179,'polish',5)
    points=[]
    for j in range(15):
        s=1-j/32
        points.append(polar(r*s,a+.13+.05*sin(4.6*s),-d*(1-s*s)+.0024*(-1)**j))
    g.path(points,.00176,'bronze',5)
    for b in (a+.13,4.1,4.84,5.13,5.4):
        g.ball(polar(r-.002,b,.001),(.00275,.0036,.0031),'water',7,3)

def serving_tongs():
    # Slim bamboo tongs squeezed under the displaced lid. The working end
    # curves into the space between buns, the bound end projects past the rim.
    g=Batch('bun_tongs')
    for s in [-1,1]:
        rows=[]
        for x,h,d,w in [(-.128,-.027,.011,.007),(-.123,-.024,.014,.010),(-.102,-.016,.014,.012),
                        (-.068,.000,.009,.010),(-.034,.010,.006,.009),(-.016,.013,.005,.009),
                        (0,.014,.005,.009),(.017,.015,.005,.009),(.059,.018,.0057,.011),
                        (.097,.023,.005,.011),(.114,.025,.004,.011),(.139,.029,.003,.011),
                        (.145,.03,.003,.01),(.147,.03,.003,.008)]:
            rows.append([(x,u*w,h+s*d+v*.0031) for u,v in
                        [(-.9,-1),(.9,-1),(1,-.64),(1,.64),(.91,1),(-.91,1),(-1,.61),(-1,-.61)]])
        g.grid(rows,'sugar' if s==1 else 'raw',cap=True)
        for j in [1,5]:g.path([row[j] for row in rows],.00098,'toast',5)
        for j in range(5):
            g.rod((-.12+.0039*j,-.009,-.022+s*.011+.0015*j),
                  (-.12+.0039*j,.009,-.022+s*.011+.0015*j),.00148,'tea',6)
    for j in range(9):
        x=.096+.00465*j
        z=.0227+.00071*j
        g.path([(x+.0014*sin(a),.012*math.copysign(abs(cos(a))**.55,cos(a)),
                 z+.0082*math.copysign(abs(sin(a))**.55,sin(a))) for a in ang(16)],
                 .00255,'henna' if j not in (1,6,8) else 'tea',5,closed=True)
    g.rod((.141,0,.022),(.141,0,.037),.0039,'brass',10)
    g.path([(.117,.007,.018),(.119,.015,.009),(.142,.017,-.011),(.155,.019,-.025),
            (.15,.018,-.033),(.131,.015,-.031),(.117,.012,-.008),(.11,.009,.021)],.0021,'toast',6)
    g.done(at(STACK,P((.009,.002,.5655))+polar(.235,-2.56)),turn(-2.24))

def pierced_spoon():
    # An old punched and dished aluminium skimmer left in the brush pot.
    g=Batch('punched_spoon')
    bowl=P((-.054,.068,.512))
    rot=turn(.49)@pitch(pi/2+.22)@turn(.205)
    a=P((-.012,.016,.026))
    b=P((-.024,.0432,.248))
    g.path([b-P((0,0,.046)),b,(-.04,.059,.368),(-.048,.071,.429),
            bowl+rot@P((0,-.061,-.006)),bowl+rot@P((0,-.05,-.005))],
            [.007,.006,.005,.005,.006,.008],'silver',9)
    g.rod(a,b,[.012,.011],'black',12)
    for j in range(5):
        g.rod(a.lerp(b,.82+.031*j),a.lerp(b,.839+.031*j),.0126,'solder' if j%3 else 'brass',9)
    g.space(bowl,rot)
    # Ring of punched perforations in hammered metal with bright swaged edges.
    outline=[P((.049*cos(t),.059*sin(t),0)) for t in ang(42)]
    loops=[outline]
    for i in range(-2,3):
        for j in range(-2,3):
            if i*i+j*j>5:continue
            loops.append([P((i*.015+.00382*cos(t),j*.018-.0048*sin(t),0)) for t in ang(10)])
    def dish(p,thick):
        return P((p.x,p.y,thick+.012*((p.x/.049)**2+(p.y/.059)**2-1)))
    # Triangulate between adjacent holes so the shallow dish catches a soft
    # highlight. Drop the triangles inside each punched disk.
    from mathutils.geometry import delaunay_2d_cdt
    verts=[p.xy for row in loops for p in row]
    pts,edges,faces,indices,_,_=delaunay_2d_cdt(verts,[],[],0,.0000001)
    tris=[]
    for face in faces:
        tri=tuple(indices[x][0] for x in face)
        if min(tri)>=42 and (min(tri)-42)//10==(max(tri)-42)//10: continue
        tris.append(tri)
    for side in [-1,1]:
        g.geom([dish(p,side*.001) for row in loops for p in row],
               [tuple(q[::side]) for q in tris],'ali' if side<0 else 'solder')
    for row in loops:
        g.grid([[dish(p,t) for p in row] for t in [-.001,.001]],'silver')
        g.path([dish(p,.001) for p in row],.00073 if row!=outline else .00274,
               'polish' if row!=outline else 'nickel',4,closed=True)
    for j in [-1,1]:
        g.ball((j*.006,-.05,-.001),.004,'brass',8,3)
    g.done((X-.421,Y+.05,T))
