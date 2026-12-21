"""North Spur 17 • cast-in-place hut, roof fittings and freeze/thaw damage.
World coordinates in metres. Static mesh batches take a group name and a
material key. The frozen facade's two packed surface maps are painted by
region_shell_weather against weather_layout(), shared with the cut geometry.
Weather maps share tie and damage positions with the front mesh. The vent,
anemometer and seven ice beads use local geometry. The loose flashing and
parted heat-trace keeper use absolute shape keys tied to the gusts.
"""
from math import pi,tau,sin,cos,exp
from random import Random
import bpy
from mathutils import Vector,Euler
import base as B
import craft

SEED=171211
N_FASCIA=(8,5,7,5)
N_FLASH=(3,2,2,2)
N_BRACKETS=14
N_CLIPS=6
N_VENTS=3
N_LOUVERS=27
N_ROLLS=29
N_DEPTH_BANDS=9
N_ICICLES=86         # full-sized pendants, including 11 broken ones
N_TWIN_TIPS=11       # shorter, intact secondary tips
N_STUBS=110
N_BROKEN=11
N_SPARES=11
N_SHELVES=3
N_TAPE_LINKS=24
N_FROST_PATCHES=18
N_WIND_SLABS=22
N_PACKED_PATCHES=16
N_COLD_JOINT=61
N_JOINT_RETURN=18
N_SNOW_SAMPLES=(229,43)

# Shorthand for the surveyed station dimensions.
L,R=B.HUT_X
F,D=B.HUT_Y
Z,U,T=B.FLOOR,B.WALL_TOP,B.ROOF_TOP
W=B.WALL
A,C=B.DOOR_X
I,J=B.WIN_X
H=B.DOOR_Z[1]
S,K=B.WIN_Z
O=B.OVERHANG
E=B.EAVE[1]
X0,X1,Y0,Y1=L-O,R+O,E,D+O
V=Vector
P='SHELL_'

VENTS=((-2.49,1.13,.184,.556),(.416,2.96,.313,.814),(1.823,1.31,.232,.55))
ROTOR_VANES=18

DRAINS=(X0+.026,-2.49,-.292,1.127,2.228,X1-.026)
JOINT_Z=((.013,.015),(.019,.014),(.014,.0),(.001,-.009),(-.008,-.017))
N_ROOF_ICE=15
N_RIME=21

# The wall has a 30 mm sacrificial rendering. Recesses in this layer are true
# holes with lateral faces and backfill, cut with a constrained triangulation.
SKIN=.030
N_ANCHOR_FRONT=36
N_ANCHOR_SIDE=50
N_SPALL=14
POURS=(Z,.785,2.186,U)
SPALLS=(
    (-3.334,2.42,.087,.152),(-2.312,2.483,.153,.082),(-2.031,.579,.145,.063),
    (-1.789,1.07,.093,.155),(-1.742,2.768,.055,.087),
    (-.283,.537,.079,.172),(-.026,1.838,.111,.036),(-.146,2.661,.07,.059),
    (.437,.654,.174,.083),(.876,.343,.118,.039),(1.79,.594,.079,.142),
    (2.216,1.004,.093,.056),(2.844,2.77,.077,.053),(3.204,.665,.068,.069))
SIDE_SPALLS=((.308,.547,.132,.078),(.921,2.31,.116,.073),(2.787,.428,.139,.078),(5.028,.631,.109,.083))
ANCHOR_GROUPS=(
    # remnants of older termination cabinets, conduit saddles and a removed board
    (-3.283,1.303,.135,.638),(-2.492,2.423,.504,.184),(-2.03,1.604,.242,.637),
    (-.116,1.418,.219,.314),(-.082,2.736,.278,.215),(.626,.52,.674,.179),
    (1.453,.521,.639,.176),(2.573,.842,.74,.264),(3.172,1.594,.132,.679))

# Static mesh batches, grouped by part and bevel radius. Materials per face.
class Part:
    def __init__(self):
        self.v=[]; self.f=[]; self.indices=[]; self.smooth=[]; self.slots={}
    def add(self,m,vs,fs,smooth=False):
        start=len(self.v)
        self.v.extend(vs)
        self.f.extend(tuple(i+start for i in f) for f in fs)
        self.indices.extend([self.slots.setdefault(m,len(self.slots))]*len(fs))
        self.smooth.extend([smooth]*len(fs))
    def commit(self,name,b):
        mesh=bpy.data.meshes.new(P+name)
        mesh.from_pydata(self.v,[],self.f)
        for m in self.slots: mesh.materials.append(mats[m])
        mesh.polygons.foreach_set('material_index',self.indices)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        mesh.update()
        ob=bpy.data.objects.new(P+name,mesh)
        collection.objects.link(ob)
        if b: craft.bevel(ob,width=b,segments=2 if b>=.004 else 1)
        return ob


def part(g,b=0):
    if (g,b) not in parts: parts[g,b]=Part()
    return parts[g,b]


def box(g,m,c,d,b=0,r=None):
    x,y,z=(v*.5 for v in d)
    vs=[(u,v,w) for w in (-z,z) for u,v in ((-x,-y),(x,-y),(x,y),(-x,y))]
    if r:
        rot=Euler(r).to_matrix()
        vs=[rot@V(p)+V(c) for p in vs]
    else: vs=[(u+c[0],v+c[1],w+c[2]) for u,v,w in vs]
    part(g,b).add(m,vs,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])


def span(g,m,a,b,dx,dy=None,bev=0):
    v=V(b)-V(a)
    box(g,m,(V(a)+V(b))*.5,(dx,dy or dx,v.length),bev,v.to_track_quat('Z','Y').to_euler())


def loft(g,m,rings,smooth=True,caps=True):
    # list of rings oriented counterclockwise about direction of travel
    n=len(rings[0]); k=(len(rings)-1)*n
    fs=[(i,j,j+n,i+n) for i in range(k) for j in (i+1 if i%n!=n-1 else i+1-n,)]
    if caps: fs.extend([tuple(reversed(range(n))),tuple(range(k,k+n))])
    mesh=part(g)
    mesh.add(m,[p for row in rings for p in row],fs,smooth)
    if caps and smooth: mesh.smooth[-2:]=[False,False]


def pipe(g,m,a,b,r,n=12,r2=None,smooth=True,caps=True):
    v=V(b)-V(a)
    q=v.to_track_quat('Z','Y')
    ring=[q@V((cos(tau*i/n),sin(tau*i/n),0)) for i in range(n)]
    loft(g,m,[[V(pt)+p*rad for p in ring] for pt,rad in ((a,r),(b,r if r2 is None else r2))],smooth,caps)


def post(g,m,x,y,low,high,r,n=16,r2=None,caps=True):
    pipe(g,m,(x,y,low),(x,y,high),r,n,r2,caps=caps)


def palette():
    def mat(key,col,rough=.62,metal=0.,grain=None):
        m=bpy.data.materials.new(P+key); m.use_nodes=True
        p=craft.principled(m)
        p.inputs['Base Color'].default_value=(*col,1)
        p.inputs['Metallic'].default_value=metal
        p.inputs['Roughness'].default_value=rough
        m.diffuse_color=(*col,1)
        mats[key]=m
        if grain:
            craft.vary(m,value=.29,rough=.19,scale=grain[0],seed=len(mats))
            nt=m.node_tree; bump=nt.nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value=.6
            bump.inputs['Distance'].default_value=grain[2]
            nt.links.new(craft._noise(nt,grain[1],3).outputs[0],bump.inputs['Height'])
            nt.links.new(bump.outputs[0],p.inputs['Normal'])
        return m
    mat('cast',(.39,.366,.32),.83,0,(3,155,.003))
    craft.grime(mats['cast'],amount=.86,height=.81)
    mat('plinth',(.165,.154,.137),.8)
    exposed_mix(mats['plinth'],(.161,.149,.138),(.042,.034,.029),(.359,.35,.34),.712)
    craft.grime(mats['plinth'],amount=.744,height=.297,seed=9)
    mat('bare',(.31,.252,.204),.81,0,(10,130,.005))
    mat('matrix',(.196,.18,.161),.84)
    mat('split',(.284,.27,.246),.81)
    exposed_mix(mats['matrix'],(.205,.19,.173),(.039,.035,.031),(.419,.413,.394))
    exposed_mix(mats['split'],(.289,.273,.241),(.077,.07,.066),(.563,.525,.456),.944)
    mat('chert',(.51,.49,.43),.84,0,(8,151,.004))
    from region_shell_weather import render_finish
    mats['face']=render_finish(False,weather_layout(False))
    mats['return']=render_finish(True,weather_layout(True))
    mat('reveal',(.046,.040,.034),.87)
    mat('tar',(.04,.043,.051),.56)
    mat('liner',(.45,.46,.39))
    mat('putty',(.31,.286,.254),.75,0,(6,115,.002))
    mat('shale',(.105,.105,.116),.8,0,(10,145,.004))
    mat('oxide',(.24,.077,.027),.76,.14)
    mat('bronze',(.24,.135,.073),.54,.54)
    mat('tin',(.411,.43,.44),.35,.79)
    mat('zinc',(.256,.288,.30),.43,.63)
    mat('old',(.122,.149,.152),.52,.54)
    mat('enamel',(.232,.29,.243),.46,.22)
    mat('crock',(.41,.22,.14),.15)
    mat('box',(.337,.222,.117))
    mat('docket',(.64,.618,.493))
    mat('rubber',(.048,.052,.047),.382,.08,(9.,201.,.00052))
    mat('saffron',(.683,.274,.035),.497,.14,(7.,183.,.00097))
    mat('red',(.32,.065,.039))
    mat('powder',B.SNOW_RGB,.73,0,(5,180,.0025))
    mat('crust',B.CRUST_RGB,.5,0,(6,135,.0035))
    for name,k in [('powder','roof_snow'),('crust','ash')]:
        m=mats[name].copy()
        m.name=P+k
        mats[k]=m
        exhaust_stain(m)
    ice_finish(mat('ice',(.781,.904,.975),.081))
    for k,age in [('enamel',.753),('zinc',.789),('old',1.23),('tin',.43),('bronze',1.5),('oxide',1.8)]:
        oxide_finish(mats[k],age)
    ice_finish(mat('slush',(.613,.723,.788),.177),frothy=True)
    q=craft.principled(mat('clear',(.928,.964,.986),.046))
    q.inputs['IOR'].default_value=B.ICE_IOR
    q.inputs['Transmission Weight'].default_value=.954


def shell():
    def block(g,m,a,b,c,d,z,t,bev=.006):
        box(g,m,((a+b)*.5,(c+d)*.5,(z+t)*.5),(b-a,d-c,t-z),bev)
    block('footings','plinth',L-.038,R+.038,F-.024,D+.036,-.45,Z,.011)
    block('floor','putty',L+W,R-W,F+W,D-W,Z-.025,Z+.003,.002)
    block('ceiling','liner',L+W,R-W,F+W,D-W,U-.031,U+.02,.003)
    block('west','cast',L,L+W,F+W,D,Z,U,.007)
    block('east','cast',R-W,R-SKIN,F+W,D,Z,U,.003)
    block('back','cast',L+W,R-W,D-W,D,Z,U)
    for a,b,lo,hi in [(L,A,Z,U),(C,I,Z,U),(J,R,Z,U),(A,C,H,U),(I,J,Z,S),(I,J,K,U)]:
        block('facade','cast',a,b-(SKIN if b==R else 0),B.FRONT+SKIN,B.FRONT+W,lo,hi,.002)
    concrete_face(False)
    concrete_face(True)
    damaged_slab()
    block('bitumen','tar',X0-.004,X1+.004,E-.006,Y1+.006,T-.042,T+.012,.006)


def interior():
    y=B.RACK_BACK+1.07
    g='service_bench'
    box(g,'box',(1,y,1.01),(3.46,.72,.07),.004)
    for x in (-.61,2.62):
        for v in (y-.26,y+.26):
            box(g,'old',(x,v,.577),(.074,.072,.81),.003)
            box(g,'zinc',(x,v,1.789),(.039,.036,1.51),.002)
    rng=Random(SEED+1)
    for j in range(N_SHELVES):
        z=1.33+.46*j
        box(g,'enamel',(1,y,z),(3.4,.486,.039),.003)
        for i in range(N_SPARES):
            x=-.51+i*.301+rng.uniform(-.018,.021)
            v=y+rng.uniform(-.073,.053)
            w,h=rng.uniform(.173,.255),rng.uniform(.134,.38)
            a=rng.uniform(-.12,.12); m=rng.choice(['old','box','box','liner','enamel','red'])
            shelf_spare((i+4*j)%N_SPARES,x,v,z+.018,w,h,a,m)
    under_bench(y)


def shelf_spare(kind,x,y,z,w,h,a,m):
    # The stock room appears only in the narrow slits around the cabinet bays.
    def place(dx,dy,dz):return (x+dx*cos(a)-dy*sin(a),y+dy*cos(a)+dx*sin(a),z+dz)
    def obj(material,local,size,b=0):
        box('stock',material,place(*local),size,b if kind in (3,4) else 0,(0,0,a))
    if kind in (2,9):
        # A pair of cable reels of different gauges.
        r=.499*w
        for d in (-.114,.114):
            pipe('reels','box',place(0,d-.009,r),place(0,d+.009,r),r,14)
        pipe('reels','tar',place(0,-.124,r),place(0,.124,r),r*.18,10)
        pipe('reels','red' if kind==9 else 'old',place(0,-.112,r),place(0,.112,r),r*.83,14)
        for j in range(4):
            v=-.088+j*.054
            pipe('reels','tar',place(0,v,r),place(0,v+.022,r),r*.849,12)
        return
    obj(m,(0,0,h*.5),(w,.33,h),.002)
    if kind in (0,3,4,8):
        obj('tar',(0,0,h-.022),(w+.011,.337,.015),.001)
        for d in (-.24,.24):
            xx,yy,zz=place(w*d,-.035,h)
            post('connectors','red' if d>0 else 'bronze',xx,yy,zz-.001,zz+.027,.021,9)
            post('connectors','tin',xx,yy,zz+.025,zz+.032,.015,7)
        obj('old',(0,-.171,.34*h),(w*.51,.018,.026),.002)
    elif kind in (1,6,10):
        obj('tar',(0,-.1655,h*.209),(w*.78,.004,.027))
        obj('zinc',(0,.004,h),(.033,.331,.005))
    else:
        obj('liner',(0,.003,h+.001),(w+.005,.361,.02),.002)
        for d in (-.35,.35):
            obj('bronze',(w*d,-.172,h-.016),(.017,.017,.071))
    obj('docket',(.011,-.166,.65*h),(.084,.004,.035))
    obj('old',(-.004,-.169,.65*h),(.035,.002,.009))


def under_bench(y):
    # Out-of-service patch unit, conduits overhead and dry storage at the back.
    g='service_bench'
    box(g,'zinc',(.614,y,1.147),(.607,.412,.213),.004)
    box(g,'tar',(.614,y-.217,1.147),(.571,.028,.158),.002)
    for j in range(8):
        x=.392+j*.064
        pipe(g,'bronze',(x,y-.213,1.173),(x,y-.242,1.173),.018,9)
        box(g,'docket',(x,y-.232,1.115),(.038,.004,.018))
    for j in range(4):
        x=.319+j*.094
        pipe('cable_trough','tar' if j else 'red',(x,B.RACK_BACK+.031,2.836),(x,D-W,2.836),.032)
        post('cable_trough','old',x,B.RACK_BACK+.043,1.851,2.849,.032)
    for yy in (1.183,2.69,4.196):
        box('cable_trough','zinc',(.479,yy,2.795),(.581,.056,.04),.002)
        for xx in (.215,.734):
            post('cable_trough','old',xx,yy,2.786,U-.015,.016)
    for x in (-2.21,2.357):
        box('stores','enamel',(x,D-.614,1.274),(1.131,.815,2.214),.008)
        for j in range(2):
            dx=x-.271+j*.547
            box('stores','old',(dx,D-1.034,1.27),(.531,.042,2.172),.004)
            box('stores','liner',(dx,D-1.062,1.826),(.222,.017,.079),.002)
            box('stores','tar',(dx+.166,D-1.063,1.28),(.044,.046,.161),.002)


def lathe(g,m,x,y,zr,n=16,caps=True,smooth=True):
    loft(g,m,[[(x+cos(tau*i/n)*r,y+sin(tau*i/n)*r,z) for i in range(n)] for z,r in zr],smooth,caps)


def ellipsoid(g,m,xyz,radii,n=10,k=6,seed=0,jag=.08,tilt=0,smooth=True):
    """Low rounded accretions. Distort by level and direction to avoid copying."""
    x,y,z=xyz; a,b,c=radii
    ring=[]
    for j in range(k+1):
        u=pi*((j+.08)/(k+.16)-.5)
        row=[]
        for i in range(n):
            v=tau*i/n
            f=1+jag*(sin(4*v+3*u+seed)*.55+cos(5*u-v*3+.7*seed)*.55+.32*sin(8*v+10*u+seed))
            xx=a*cos(u)*cos(v)*f
            row.append((x+xx,y+b*cos(u)*sin(v)*f,z+c*sin(u)*f+tilt*xx))
        ring.append(row)
    loft(g,m,ring,smooth)


def roof_equipment():
    service()
    flue()
    vents()
    roof_ladder()
    snow_staff()
    cooling()
    flashings()
    gutter()
    downpipes()


def service():
    x,y,z=B.SERVICE; g='service_drop'
    box(g,'tar',(x,y,T+.028),(.396,.45,.09),.008)
    lathe(g,'zinc',x,y,[(T+.02,.143),(T+.096,.142),(T+.26,.069),(T+.27,.069)])
    post(g,'old',x,y,T+.154,z-.064,.044)
    for zz in (T+.322,z-.238,z-.109):
        post(g,'tin',x,y,zz-.016,zz+.016,.055)
    for d in (-1,1):
        pipe(g,'zinc',(x,y,z-.241),(x+.43,y+d*.41,T+.08),.014)
    # Porcelain bell stack with a saddle and split clamp at FENCE's incoming lead.
    lathe(g,'crock',x,y,[(z-.139,.051),(z-.128,.091),(z-.108,.098),(z-.069,.05),(z-.063,.045),
                        (z-.055,.08),(z-.042,.083),(z-.017,.046),(z+.003,.041),(z+.02,.073),(z+.045,.064),(z+.063,.04)],24)
    pipe(g,'tar',(x,y-.052,z),(x,y+.124,z),.028)
    ellipsoid(g,'powder',(x-.012,y+.006,z+.065),(.081,.079,.043),seed=1)
    points=[(x,y+.106,z),(x+.066,y+.18,z+.007),(x+.123,y+.198,z-.075),
            (x+.109,y+.168,z-.202),(x+.038,y+.04,z-.27),(x+.033,y+.01,T+.16)]
    for a,b in zip(points,points[1:]):pipe(g,'tar',a,b,.012)
    box(g,'bronze',(x,y-.045,z),(.079,.051,.057),.003)


def flue():
    x,y,z=B.FLUE; g='stack'
    box(g,'tar',(x,y,T+.032),(.66,.68,.072),.012)
    lathe(g,'old',x,y,[(T+.023,.29),(T+.1,.286),(T+.241,.164),(T+.258,.166)],24)
    lathe(g,'zinc',x,y,[(T+.19,.126),(z-.085,.126),(z-.026,.133),(z,.133),(z,.113),(z-.188,.113)],28,caps=False)
    for h in (T+.26,z-.19,z-.07):
        post(g,'tin',x,y,h-.012,h+.012,.143,24,caps=False)
        box(g,'bronze',(x,y-.144,h),(.064,.032,.031),.002)
    for i in range(4):
        u=i*pi*.5+.62
        a,b=x+.148*cos(u),y+.148*sin(u)
        box(g,'old',(a,b,z+.025),(.022,.026,.207),.002,(0,0,u))
    # Thin pitched cap with open underside. Air leaves a full hand above lip.
    lathe(g,'old',x,y,[(z+.082,.236),(z+.111,.234),(z+.169,.024)],28,caps=False)
    post(g,'tar',x,y,z+.166,z+.173,.027)
    lathe(g,'tin',x,y,[(z+.079,.239),(z+.093,.241),(z+.1,.232)],28,caps=False)
    ellipsoid(g,'crust',(x+.075,y+.021,z+.145),(.135,.113,.032),seed=3,tilt=-.20)


def vents():
    g='ventilators'
    for i,(x,y,r,h) in enumerate(VENTS[:N_VENTS]):
        z=T+h
        box(g,'old',(x,y,T+.135),(2.25*r,2.25*r,.277),.014)
        box(g,'zinc',(x,y,T+.27),(2.35*r,2.35*r,.047),.007)
        post(g,'tar',x,y,T+.257,T+.322,r*.936)
        if i==0:
            intake(x,y,r,h)
        elif i==1:
            turbine(x,y,r)
        else:
            post(g,'old',x,y,T+.21,z-.075,r*.72)
            post(g,'tar',x,y,z-.136,z-.038,r*.74)
            for j in range(3):
                v=z-.129+.034*j
                lathe(g,'zinc',x,y,[(v,r*.877),(v+.009,r*.884),(v+.031,r*.75)],20,caps=False)
            lathe(g,'old',x,y,[(z-.052,r),(z-.025,r),(z+.043,r*.48),(z+.045,.018)],24)
            for j in range(5):
                a=tau*j/5+.4
                post(g,'tin',x+r*.86*cos(a),y+r*.86*sin(a),z-.151,z-.041,.008,6)
            ellipsoid(g,'powder',(x+.016,y+.008,z+.025),(1.06*r,r,.071+i*.012),16,7,i*17,.103,.075)
        ellipsoid(g,'ash',(x+r*.42,y+.05,T+.161),(.54,.36,.118),14,6,41*i,.12)


def intake(x,y,r,h):
    """Insulated intake with a reverse bend to exclude wind-driven snow."""
    g='intake'
    z=T+h-.135
    post(g,'old',x,y,T+.226,z+.02,r*.688,20)
    # Rotate a pipe from +Z over towards the lee. A thin over-seam on each gore.
    def section(a,rad):
        return [(x+.172*(1-cos(a))+rad*cos(tau*j/18)*cos(a),y+rad*sin(tau*j/18),
                 z+.172*sin(a)-rad*cos(tau*j/18)*sin(a)) for j in range(18)]
    rings=[section(pi*j/17,.128) for j in range(14)]
    loft(g,'zinc',rings,True,False)
    for j in (1,4,7,10,13):
        a=pi*j/17
        loft(g,'old',[section(a-.046,.133),section(a+.05,.133)],True,False)
    part(g).add('tar',rings[-1],[tuple(range(18))])
    for j in range(1,9):
        pipe(g,'enamel',rings[-1][j],rings[-1][-j],.008,6)
    ellipsoid(g,'powder',(x+.177,y+.006,z+.297),(.218,.125,.068),16,7,22,.088,.029)


def turbine(x,y,r):
    """Slow, wind-driven attic ventilator. All blades rotate around one bearing."""
    g='rotor'; z=T+.512
    post('duct','old',x,y,T+.259,z-.019,.208,20)
    for v in (T+.352,z-.038):
        post('duct','tin',x,y,v-.009,v+.009,.227,24)
    post('duct','tar',x,y,z-.046,z+.387,.132,18)
    post('duct','bronze',x,y,z+.337,z+.471,.027)
    lathe(g,'old',0,0,[(0,.232),(.026,.237),(.04,.228),(.043,.151)],28)
    lathe(g,'zinc',0,0,[(.371,.203),(.409,.193),(.453,.104),(.463,.031)],32)
    post(g,'tin',0,0,.389,.401,.212,32)
    post(g,'bronze',0,0,.456,.486,.046,12)
    post(g,'old',0,0,.478,.502,.032,6)
    for i in range(ROTOR_VANES):
        angle=tau*i/ROTOR_VANES
        rings=[]
        for j in range(11):
            t=j*.1
            a=angle+.465*t
            rad=.212-.021*t+.115*sin(pi*t)**.867
            row=[]
            for dr,dphi in [(-.068,.054),(-.033,-.012),(-.001,-.041),(.003,-.03),(-.029,.014),(-.063,.079)]:
                row.append(((rad+dr)*cos(a+dphi),(rad+dr)*sin(a+dphi),.016+.375*t))
            rings.append(row)
        loft(g,'old' if i in (3,11,12) else 'enamel' if i==9 else 'tin' if i in (6,16) else 'zinc',rings,True)
    rotor=parts.pop((g,0)).commit(g,0)
    rotor.location=(x,y,z)
    angle=.715
    for f in range(1,122):
        if f%4==1 or f==120:
            rotor.rotation_euler.z=angle
            rotor.keyframe_insert(data_path='rotation_euler',index=2,frame=f)
        angle-=(1.35+.15*sin(.146*f)+sum(v*exp(-((f-g-4)/10.25)**2) for g,v in zip(B.GUSTS,(1.48,2.01,1.35))))/B.FPS
    ac=rotor.animation_data.action
    ac.name=P+'turbine_action'
    for curve in ac.fcurves:
        for pt in curve.keyframe_points:pt.interpolation='LINEAR'


def exhaust_stain(m):
    s=Surface(m);add=s.plus;mul=s.mul
    p=s.p;black=0.
    flecks=s.noise(12.46,4)
    ash=s.noise((3,19,6),4.4)
    for x,y,r,h in VENTS:
        dx=add(s.x,-x)
        dy=add(add(s.y,-y),mul(dx,-B.WIND[1]))
        dist=craft._math(s.nt,'ABSOLUTE',add(dy,s.affine(flecks,.134,-.067)))
        along=mul(s.edge(dx,-r*.34,r*.82),s.edge(dx,r*4.45,r*.87))
        width=add(r*.735,mul(dx,.37))
        width=add(width,s.affine(ash,r*1.18,-r*.59))
        fan=mul(along,s.edge(add(width,mul(dist,-1)),0,.141))
        black=add(black,mul(fan,s.affine(ash,.54,.473)))
    pigment=craft._source(s.nt,p.inputs['Base Color'])
    s.link(s.mix(pigment,(.081,.072,.061),black),p.inputs['Base Color'])


def snow_staff():
    """A plumb snow-load staff read from the access track, in decimetres above slab."""
    g='staff'
    x,y=-.217,.708
    box(g,'tar',(x,y,T+.049),(.332,.288,.114),.006)
    box(g,'old',(x,y,T+.122),(.192,.206,.071),.005)
    post(g,'zinc',x,y,T+.063,T+.939,.019,12)
    pipe(g,'old',(x,y,T+.478),(x+.224,y+.241,T+.054),.011,9)
    box(g,'old',(x+.224,y+.241,T+.055),(.118,.12,.118),.003)
    # Short worn red and ivory runs interrupted by black five-centimetre ticks.
    for j in range(N_DEPTH_BANDS):
        dz=T+j*.1
        box(g,'docket' if j%2==0 else 'red',(x,y-.023,dz+.05),(.082,.016,.099),.001)
        box(g,'tar',(x-.023,y-.0314,dz+.05),(.036,.003,.012))
        if j in (2,5,8):
            pipe(g,'old',(x+.019,y-.014,dz+.074),(x+.019,y-.036,dz+.074),.008,6,smooth=False)
    box(g,'zinc',(x,y-.016,T+.92),(.099,.087,.041),.003,(.14,.07,.031))
    ellipsoid(g,'powder',(x+.009,y-.015,T+.947),(.067,.058,.038),11,6,17,.134,.109)
    ellipsoid(g,'crust',(x-.04,y-.009,T+.452),(.017,.038,.111),9,5,32,.27,.05)
    ellipsoid(g,'powder',(x+.052,y+.024,T+.147),(.287,.149,.072),13,5,71,.11,.039)


def roof_ladder():
    g='access'
    for x in (1.73,2.29):
        pts=[(x,D+.304,.418),(x,D+.304,T+.795)]
        for j in range(1,9):
            u=pi*j/8
            pts.append((x,D+.072+.232*cos(u),T+.795+.232*sin(u)))
        pts.append((x,D-.16,T-.016))
        for p,q in zip(pts,pts[1:]):
            pipe(g,'old',p,q,.026)
        for z in (.63,1.73,2.81):
            pipe(g,'zinc',(x,D-.03,z),(x,D+.315,z),.025)
    for j in range(12):
        z=.57+.292*j
        pipe(g,'zinc',(1.73,D+.304,z),(2.29,D+.304,z),.018)


def cooling():
    g='condenser'
    y=2.06; z=1.64
    box(g,'zinc',(R+.038,y,z),(.123,1.72,1.653),.014)
    box(g,'tar',(R+.107,y,z),(.033,1.628,1.544),.004)
    for j in range(N_LOUVERS):
        w=1.56; zz=z+.055*(j-13)
        box(g,'enamel' if j not in (3,16) else 'zinc',(R+.158,y,zz),(.096,w,.012),.002,
            (0,.48+(.28 if j in (3,17) else .018*cos(j)),0))
    for v in (y-.806,y,y+.806):
        box(g,'old',(R+.139,v,z),(.143,.041,1.564),.003)
        for zz in (z-.738,z-.254,z+.327,z+.735):
            pipe(g,'tin',(R+.2,v,zz),(R+.222,v,zz),.013,6,smooth=False)
    box(g,'zinc',(R+.114,y,z+.858),(.276,1.823,.074),.008,(0,.104,0))
    ellipsoid(g,'powder',(R+.123,y,z+.924),(.143,.928,.094),26,8,24,.182)
    for j in range(6):
        ellipsoid(g,'crust',(R+.198,y+.624*sin(j*14.61),z-.759),(.069,.207,.055),10,4,j*18,.143)
    # Separate weatherproof conduit on the return.
    for zz in (.645,2.536):
        pipe(g,'old',(R+.04,y+.99,zz),(R+.04,D-.42,zz),.034)
    for yy in (y+.99,D-.42):
        post(g,'old',R+.04,yy,.631,2.549,.034)
        for zz in (.72,1.48,2.41):
            box(g,'tin',(R+.031,yy,zz),(.107,.136,.046),.003)
    box(g,'enamel',(R+.071,3.73,1.83),(.175,.592,.714),.014)
    box(g,'tin',(R+.171,3.73,1.83),(.041,.537,.651),.006)


def flashings():
    # Walk roof perimeter CCW, flashing laps slightly over multiple battens.
    corners=[(X0,E,T),(X1,E,T),(X1,Y1,T),(X0,Y1,T)]
    rng=Random(SEED+8)
    for j,(a,b) in enumerate(zip(corners,corners[1:]+corners[:1])):
        length=(V(b)-V(a)).length
        d=(V(b)-V(a)).normalized()
        out=V((d.y,-d.x,0))
        def p(f,u,z):return V(a)+d*f+out*u+V((0,0,z))
        for i in range(N_FASCIA[j]):
            w=length/N_FASCIA[j]
            x=(i+.5)*w
            m=rng.choice(['zinc','old','old','old','enamel'])
            if j==0 and i in (2,6):m='tin' if i==6 else 'bronze'
            box('fascia',m,p(x,.009,-.116),(w-.004,.032,.209),.003,(0,rng.uniform(-.003,.004),j*pi/2))
            span('drip_rail','old',p(x-.5*w,.021,-.215),p(x+.5*w,.022,-.215),.022,.026,.002)
            for t in (-.407,.407):
                for z in (-.186,-.061):
                    pipe('roof_teks',rng.choice(['oxide','tin','tin']),p(x+t*w,.021,z),p(x+t*w,.034,z),.009,7,smooth=False)
        for i in range(N_FLASH[j]):
            w=length/N_FLASH[j]; f=i*w
            u=.032+.004*(i%2)
            bend=j in (0,1) and i==1
            end=f+w+(.024 if i<N_FLASH[j]-1 else .002)
            box('flashings','zinc',p(f+.5*w,-.048,.013),(w+.016,.18,.016),.002,(0,0,j*pi/2))
            x1=end-(.137 if bend else 0)
            box('flashings','tin' if i==1 else 'zinc',p((f+x1)*.5,u,-.014),(x1-f,.012,.083),.002,(0,0,j*pi/2))
            if bend:
                box('bent_ends','tin',p(x1+.065,u+.023,-.022),(.147,.011,.081),.002,(.152,.145,j*pi/2-.33))
            pipe('roll_seams','old',p(f,u+.009,-.049),p(x1,u+.009,-.049),.009,8)


def gutter_point(x,y,z,station=None):
    if station is None:
        station=max(0,min(len(DRAINS)-2,sum(x>b for b in DRAINS)-1))
    a,b=DRAINS[station:station+2]
    za,zb=JOINT_Z[station]
    t=(x-a)/(b-a)
    # Damage is strongest at impact sites, with a few millimetres of catenary sag.
    dent=(.021*exp(-((x+.828)/.167)**2)+.011*exp(-((x-1.62)/.188)**2)
         +.019*exp(-((x+2.857)/.096)**2)+.013*exp(-((x-.593)/.042)**2))
    deflection=.002*sin(4.7*x)+.0014*sin(16.5*x)-dent
    facet=max(0,min(1,(-y-.056)*8.6))
    dz=za+(zb-za)*t+(.0041*sin(x*6.43)-.006)*sin(pi*t)**2
    dy=(.0018*sin(4.41*x)+.0011*sin(x*12.2)-deflection*(.23+z*6))*facet
    return (x,E+y+dy,U+z+dz+deflection*z*4.3)


def gutter():
    g='gutter'
    rng=Random(SEED+28)
    # Rolled lip, two press beads along the visible face, folded zinc apron.
    yz=[(.021,.163),(.015,.057),(-.018,.012),(-.056,-.004),(-.111,.0),(-.148,.021),(-.163,.101),
        (-.17,.121),(-.173,.112),(-.171,.094),(-.167,.087),(-.166,.037),(-.17,.03),
        (-.17,.016),(-.165,.006),(-.117,-.014),(-.057,-.018),(-.013,.0),(.025,.05),(.032,.16)]
    for j,(a,b) in enumerate(zip(DRAINS,DRAINS[1:])):
        def pos(x,y,z):return gutter_point(x,y,z,j)
        x,y=a+.005,b-.005
        n=int((b-a)*16)+1
        xx=[x+(y-x)*k/n for k in range(n+1)]
        loft(g,['old','zinc','old','enamel','zinc'][j],[[pos(v,t,w) for t,w in yz] for v in xx],False)
        for m,dy,dz,r in [('tin',-.162,.12,.014),('old',-.119,-.01,.009)]:
            loft(g,m,[[pos(v,dy+r*cos(tau*i/9),dz+r*sin(tau*i/9)) for i in range(9)] for v in xx])
        if j in (0,4):
            q=x if not j else y
            end=[(-.17,.12),(-.167,.006),(-.117,-.014),(-.057,-.018),(-.013,.0),(.025,.05),(.032,.16)]
            loft('blind_cap','zinc',[[pos(v,t,w) for t,w in end] for v in (q-.007,q+.007)],False)
        if j:
            box('caulking','tar',pos(a,-.074,.049),(.064,.159,.119),.003)
            # Shrunk black rubber insert behind each separated joint.
            box('grommet','tar',pos(a,-.151,.061),(.039,.019,.118),.003)
            for wx in (-.048,.053):
                box('joints','tin' if j!=2 else 'bronze',pos(a+wx,-.168,.056),(.025,.018,.14),.002,(0,.035*j,0))
                for zz in (.027,.093):
                    pipe('rivets','oxide',pos(a+wx,-.175,zz),pos(a+wx,-.186,zz),.0075,8,smooth=False)
                    pipe('rivets','bronze',pos(a+wx,-.185,zz),pos(a+wx,-.187,zz),.004,7,smooth=False)
        # Refrozen overflow in the trough.
        rings=[]
        for i in range(int((b-a)*24)+2):
            t=i/(int((b-a)*24)+1)
            xx=x+(y-x)*t
            f=.82+.12*sin(xx*13)+.075*cos(32*xx)+rng.uniform(-.12,.12)
            rings.append([pos(xx,-.076+.078*cos(v*tau/12)*f,.012+(.033+rng.uniform(-.006,.01))*sin(v*tau/12)*f) for v in range(12)])
        loft('eave_ice','slush',rings[:-1:2]+rings[-1:])
    gutter_straps(rng)
    baling_wire()
    gutter_frost()
    rime_spines()


def gutter_straps(rng):
    for j in range(N_BRACKETS):
        x=X0+.128+(X1-X0-.256)*j/(N_BRACKETS-1)+rng.uniform(-.028,.043)
        z=U+.006-.004*x+.004*sin(x*3)
        if -1.414<x<-.578:z=U+.016
        m='old' if j not in (3,8,12) else 'oxide'
        tilt=.042*cos(j)+(.11 if j==3 else -.121 if j==8 else 0)
        box('strap',m,(x,E-.061,z-.029),(.037,.231,.015),.002,(.025,0,.022*sin(j)))
        box('strap',m,(x,E-.171,z+.038),(.036,.014,.147),.002,(.027,tilt,0))
        box('strap',m,(x,E+.047,z+.065),(.038,.013,.206),.002)
        for k,h in enumerate((.007,.084)):
            u=x+tilt*(h-.038)
            missing=(k==0 and j in (1,4,6,9,11))
            pipe('washer','oxide' if j%3 else 'old',(u,E-.172,z+h),(u,E-.180,z+h),.013,12,smooth=False)
            if missing:
                pipe('sheared','tar',(u,E-.179,z+h),(u,E-.181,z+h),.0063,8,smooth=False)
            else:
                pipe('fixings','tin' if j%4 else 'bronze',(u,E-.179,z+h),(u,E-.187,z+h),.009,6,smooth=False)
                pipe('fixings','old',(u,E-.185,z+h),(u,E-.189,z+h),.0042,8,smooth=False)
    # Different dates, different metals. Lapped straps over split channel.
    for x,m,w in ((-.056,'tin',.227),(2.593,'bronze',.302)):
        box('fishplates','tar',(x,E-.17,U+.05),(w+.013,.01,.124),.002,(0,.038,0))
        box('fishplates',m,(x,E-.176,U+.051),(w,.012,.119),.003,(0,.038,0))
        for u in (-.38,.38):
            for zz in (.019,.088):
                pipe('fixings','oxide',(x+u*w,E-.18,U+zz),(x+u*w,E-.184,U+zz),.011,10,smooth=False)
                pipe('fixings','old',(x+u*w,E-.183,U+zz),(x+u*w,E-.189,U+zz),.008,6,smooth=False)


def gutter_frost():
    # Contiguous frozen fringes follow dents. Discontinuous sections of wet
    # ice below, crust above, with very different widths along the run.
    rng=Random(SEED+733)
    for j in range(N_ROOF_ICE):
        c=X0+.19+.493*j+rng.uniform(-.084,.112)
        w=min(rng.uniform(.076,.321),c-X0-.023,X1-.02-c)
        h=rng.uniform(.021,.089); p=rng.random()*tau
        n=int(w*94)+7
        rings=[]
        for i in range(n+1):
            t=(i/n)*2-1
            x=c+t*w
            f=(1-.985*t*t)**.66
            dy=rng.uniform(-.004,.004)
            dz=h*(.874+.115*sin(t*7+p)+.167*cos(t*4+1.34*p)+rng.uniform(-.072,.068))
            row=[]
            for k in range(10):
                a=tau*k/10
                y=-.105+(.073+dy)*cos(a)*f
                z=.129+dz*sin(a)*f
                row.append(gutter_point(x,y,z))
            rings.append(row)
        loft('packed_lip','powder' if j%4 else 'crust',rings)
    # Local ice bridges only at leaks and icicle roots. A compact, varied
    # cross-section lets the gutter hem catch changing highlights.
    for j,c in enumerate((-3.371,-3.128,-2.891,-2.503,-2.060,-1.794,-1.526,-.536,-.287,-.132,.061,.419,.875,1.141,1.39,1.854,2.209,2.402,2.958,3.151,3.369)[:N_RIME]):
        w=rng.uniform(.055,.165)
        if -1.8<c<-.45:w=min(w,.094)
        h=rng.uniform(.017,.068)
        n=int(w*118)+6
        rings=[]
        for i in range(n+1):
            t=2*i/n-1; f=(1.-.984*t*t)**.728
            x=c+t*w
            dys=rng.uniform(.001,.006); tip=rng.uniform(.018,.047)
            zz=h*(.75+.26*cos(4*t)+rng.uniform(-.18,.13))
            row=[]
            for y,z in [(-.02,.021),(-.061,.008),(-.097,-.002),(-.152,.024),(-.168,zz),
                        (-.173-dys,zz*.85),(-.177-dys,.012),(-.173,-.014),(-.137,-tip*.73),(-.094,-tip),(-.04,-.032),(-.024,-.009)]:
                row.append(gutter_point(x,-.11+(y+.11)*f,.004+(z-.004)*f))
            rings.append(row)
        loft('underflow','slush' if j%5 in (0,2) else 'ice',rings)
        for i in range(3):
            x=c+rng.uniform(-.686,.686)*w
            u,v,z=gutter_point(x,-.164,.003)
            ellipsoid('icebeard','slush' if i==0 else 'ice',(x,v,z),(.013,rng.uniform(.011,.019),rng.uniform(.024,.051)),7,4,j*3+i,.207)


def leader_bend(g,m,points):
    """Tangent fillets and packed seams, projected around the local tangent."""
    ps=[V(a) for a in points];path=[ps[0]]
    collars=[]
    for j in range(1,len(ps)-1):
        p=ps[j]
        l=(ps[j-1]-p).normalized();r=(ps[j+1]-p).normalized()
        dist=min(.104,(ps[j-1]-p).length*.455,(ps[j+1]-p).length*.455)
        start=p+l*dist;end=p+r*dist
        for k in range(6):
            u=k/5
            path.append(start*(1.-u)**2+p*2*u*(1.-u)+end*u*u)
        if j!=2:collars.append((start+l*.031,start))
        if j!=1:collars.append((end,end+r*.023))
    path.append(ps[-1])
    rings=[]
    for j,q in enumerate(path):
        tangent=(path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
        ey=tangent.cross(V((1,0,0))).normalized()
        ex=ey.cross(tangent)
        rings.append([q+.062*(ex*cos(i*tau/15)+ey*sin(i*tau/15)) for i in range(15)])
    loft(g,m,rings,True,False)
    for j,(a,b) in enumerate(collars):
        pipe(g,'old',a,b,.068,18,caps=False)
        pipe(g,'tin',a,a*.75+b*.25,.069,18,caps=False)
        pipe(g,'bronze',a*.12+b*.88,b,.069,18,caps=False)
    axis=(path[-1]-path[-2]).normalized()
    pipe(g,'tin',path[-1]-axis*.021,path[-1]+axis*.003,.064,20,caps=False)
    pipe(g,'tar',path[-1]-axis*.094,path[-1]-axis*.041,.059,20)
    loft(g,'tin',[rings[-1],[path[-1]+(v-path[-1])*.927 for v in rings[-1]]],False,False)


def downpipes():
    rng=Random(SEED+37)
    for sign,wall in ((-1,L),(1,R)):
        x=wall+sign*.114
        g='leaders'
        u=wall+.173*sign
        p=[(u,E-.069,U+.047),(u,E-.069,U-.132),(x,.289,U-.529),
           (x,.36,U-.621),(x,.36,.198),(x,.204,.048)]
        leader_bend(g,'enamel' if sign==-1 else 'zinc',p)
        post(g,'old',u,E-.069,U-.075,U-.021,.071,22,caps=False)
        lathe(g,'zinc',u,E-.069,[(U-.062,.069),(U-.012,.078),(U-.004,.083)],22,caps=False)
        for j in range(N_CLIPS):
            z=.327+j*.391+rng.uniform(-.04,.054)
            box('saddles','old',(wall+sign*.031,.36,z),(.086,.193,.066),.003)
            post('saddles','old' if j%3 else 'tin',x,.36,z-.022,z+.022,.071)
            for d in (-1,1):
                y=.36+d*.078
                pipe('saddles','oxide',(wall,y,z),(wall+.089*sign,y,z),.014,7,smooth=False)
                if j<5:
                    pipe('bleed','oxide',(wall,y,z),(wall-.003*sign,y-.003,z-rng.uniform(.085,.188)),.017,7,.004)
        leader_frost("leader_rime",x,sign)
        for j in range(8):
            t=.116+.108*j
            xx=(1-t)*u+t*x
            y=(1-t)*(E-.069)+.289*t
            z=U-.132-t*.397
            ellipsoid('leader_rime','powder',(xx-.022,y-.005,z+.063),(.048,.073,.041),7,4,j*8,.263)
        for j in range(4):
            ellipsoid('collector_frost','crust',(u+sign*(j-1)*.023,E-.122,U-.036-.007*j),(.032,.027,.038),9,5,j*9,.22)


def snowline(x,y):
    # Broad wind slabs. The leeward cornice is washed out beside the ladder.
    leeward=exp(-((x-X1+.232)/.542)**2)
    sastrugi=.017*sin(7*y-1.26*x+sin(2.45*x+y))+.013*cos(y*13-x*3.1)
    front=exp(-((y-Y0)/.47)**2)
    curl=.033*sin(3.52*x+1.2)+.014*sin(10.3*x+.24)+.006*sin(26.2*x)
    scour=.083*exp(-((x-2.797)/.443)**2)+.026*exp(-((x+2.911)/.518)**2)
    return T+B.ROOF_SNOW+.038*sin(x*1.75+y*.63)+.017*sin(y*2.5-.21*x)+.076*leeward+sastrugi+front*(curl+.034-scour)


def snow():
    # Continuous basal slab. The 29 curled lips are parameterised over this very
    # same mesh, with sagged folds at weak points and scour exposing the drip edge.
    rng=Random(SEED+11)
    nx,ny=N_SNOW_SAMPLES
    rolls=[]
    for j in range(N_ROLLS):
        x=X0+.09+j*(X1-X0-.18)/(N_ROLLS-1)+rng.uniform(-.109,.107)
        slumped=j in (2,8,13,19,27)
        reach=rng.uniform(.053,.108) if slumped else rng.uniform(.004,.063)
        sag=rng.uniform(.123,.185) if slumped else rng.uniform(-.011,.058)
        rolls.append((x,rng.uniform(.061,.212),reach,sag))
    verts=[]; faces=[]
    for j in range(ny+1):
        y=Y0+.065+(Y1-Y0-.147)*j/ny
        for i in range(nx+1):
            x=X0+.074+(X1-X0-.148)*i/nx
            xx=x+.007*sin(j*3.22+i*.85); yy=y+.009*sin(i*.79+j*5.2)
            verts.append((xx,yy,snowline(xx,yy)+rng.uniform(-.005,.005)))
    # Keep all samples of the visible profile, spend fewer quads across
    # the hidden top. Preserve continuous topology along the two returns.
    rows=[0,1,2]+list(range(3,ny-1,3))+[ny-1,ny]
    for j,j1 in zip(rows,rows[1:]):
        for i in range(nx):
            a=j*(nx+1)+i
            b=j1*(nx+1)+i
            right=[k*(nx+1)+nx for k in range(j+1,j1)] if i==nx-1 else []
            left=[k*(nx+1) for k in range(j1-1,j,-1)] if i==0 else []
            faces.append((a,a+1,*right,b+1,b,*left))
    boundary=list(range(nx))+[j*(nx+1)+nx for j in range(ny)]+[ny*(nx+1)+i for i in range(nx,0,-1)]+[j*(nx+1) for j in range(ny,0,-1)]
    last=boundary
    shape=[]
    for k,idx in enumerate(boundary):
        x,y,z=verts[idx]
        a,b=idx%(nx+1),idx//(nx+1)
        dl,dr=max(0,1-a/4)**1.35,max(0,1-(nx-a)/4)**1.35
        df,db=max(0,1-b/1.75)**1.5,max(0,1-(ny-b)/1.75)**1.5
        reach=sag=0.
        for xx,w,r,h in rolls:
            d=(xx-x)/w
            f=exp(-d*d)
            reach+=r*f
            sag+=h*f
        shape.append((x,y,z,dl,dr,df,db,reach,sag))
    profile=((.193,.991,0),(.411,.953,.03),(.619,.899,.087),(.789,.826,.16),(.903,.738,.259),
             (.976,.632,.359),(1,.533,.528),(.986,.419,.715),(.973,.331,.847),(.943,.238,.94),
             (.862,.159,1.),(.789,.112,.86),(.657,.065,.64),(.572,.024,.431),(.413,-.032,.04),(.256,-.086,0))
    rim=[]
    for j,(amount,height,fall) in enumerate(profile):
        rim.append([])
        curr=[]
        for k,(x,y,z,dl,dr,df,db,reach,sag) in enumerate(shape):
            wave=.0051*sin(.147*k+j*.557)+.0043*sin(.581*k+j*.341)+rng.uniform(-.0027,.0027)
            lateral=amount*(1+.117*cos(y*9.13)+.076*sin(2.743*y+.93))+.038*sin(j*1.173+y*3.016)*amount
            xx=x+(.164*dr-.123*dl)*lateral+df*(fall*.011+.003*sin(13*x+j))
            extension=.136+reach+.017*cos(x*2.52)+.011*sin(x*6.28)+.005*sin(x*31)
            yy=y+amount*(db*.151-df*min(.228,extension))+wave
            zz=T+(z-T)*height+wave
            zz-=fall*(df*sag+dr*(.031+.076*(.54+.46*sin(6*y))+.024*sin(11.37*y)))
            if df:
                # Gouged strip at the windward edge. Keep all existing
                # perimeter samples but fracture the soft tangent there.
                notch=exp(-((x+2.798)/.261)**6)
                ledge=exp(-((x-3.114)/.38)**2)
                yy+=df*amount*(.097*notch-.017*ledge+.0081*sin(k*3.42+j*2.135))
                zz+=df*(.079*ledge-.068*notch)*sin(pi*amount*.68)*height
                zz+=df*amount*(.0074*sin(.763*k+j*.88)+.0061*sin(k*4.326+j*2.768))
                yy=max(-.424,yy)
            if k<nx:rim[-1].append((xx,yy,zz))
            curr.append(len(verts));verts.append((xx,yy,zz))
        for k,v in enumerate(last):faces.append((last[k-1],curr[k-1],curr[k],v))
        last=curr
    faces.append(tuple(reversed(last)))
    remap={v:i for i,v in enumerate(sorted({p for f in faces for p in f}))}
    part('drift').add('roof_snow',[verts[v] for v in remap],[tuple(remap[p] for p in face) for face in faces],True)
    cornice(rim)
    for j in range(N_WIND_SLABS):
        x=rng.uniform(X0+.31,X1-.65); y=rng.uniform(Y0+.6,Y1-.28)
        z=snowline(x,y)
        ellipsoid('wind_slabs','roof_snow',(x,y,z-.056),(rng.uniform(.215,.498),rng.uniform(.09,.256),rng.uniform(.06,.103)),11,5,j*.19,.12,.047)
    # Small broken pockets of rougher, older snow on exposed fascia.
    for j in range(N_PACKED_PATCHES):
        x=rng.uniform(X0+.225,X1-.225)
        ellipsoid('windpack','crust',(x,E-.063,T-.065),(.065+.167*rng.random(),.08,.035+.025*rng.random()),13,6,j*.7,.087,.12*sin(x*11))


def blade(rng,x,y,z,top,w,broken=False,thaw=False,short=False,lean=None):
    """A ribbed growth built from the low end, with a wet rounded tip and a wider cloudy root."""
    length=top-z
    phase=rng.random()*tau
    slope=(rng.uniform(-.047,.035) if lean is None else lean)
    bias=rng.uniform(-.008,.011)
    n=7 if short else 11 if length<.28 else 14
    k=5 if short else 11 if length<.25 else 20 if length<.4 else 25
    pwr=rng.uniform(.66,1.27)
    elliptic=rng.uniform(.67,1.045)
    # Seeds and tessellation stay independent of break-off and accretion.
    # West wind gives old growth a definite lean. Only the seven active
    # pendants are built backwards from a surveyed landing point.
    t0=.567 if broken else 0
    if broken and not -3.12<x<-3.04 and not .28<x<.37:
        z=U-.046-.019*sin(phase*3)
    if x==-.263:z=U-.841
    if x==-2.528:z=U-.74
    if x==2.129:z=U-.538
    length=top-z
    wind_angle=.096+.049*sin(x*8.354)+.021*cos(phase)
    if .012<x<.11:wind_angle=min(wind_angle,.071)
    if x>=X1:wind_angle=.065
    if thaw:wind_angle=.063 if x!=-.59 else .035
    wind=length*wind_angle
    w*=1.031+.132*cos(phase+1.836)
    if broken:w*=1.24
    seed=rng.random()*tau
    rows=[]
    for a in range(k+1):
        u=(a/k)**1.24
        cx=x+u*(length*slope+.003*sin(u*7+seed))+.0016*sin(u*17+phase)*u
        cx+=(-u if thaw else 1-u)*wind+.0073*sin(pi*u)*sin(phase+u*4.486)*min(1,length*2.67)
        cy=y+bias*u+.0013*sin(6*u+seed)*u
        t=t0+u*(1-t0)
        r=w*(.12+.92*t**pwr+.181*t**13)
        if a==0 and not broken:r=.00016
        if a==1 and not broken:r=max(.0011,r*.83)
        r*=1+(.077*sin(u*length*228+seed)+.063*sin(u*length*101+phase)+rng.uniform(-.066,.066))
        r*=1.+.123*sin(phase*3)*sin(17.*u+phase)+.155*cos(phase)*cos(u*7)
        row=[]
        for i in range(n):
            v=tau*i/n
            ripple=1+.071*cos(v*4+u*4+phase)+.093*sin(v*3+seed)+.044*sin(v*6+u*8+seed)+rng.uniform(-.039,.038)
            dz=(rng.uniform(-.003,.006) if broken else 0) if a==0 else .0012*sin(2*v+seed+u*7)
            row.append((cx+r*ripple*cos(v),cy+r*ripple*elliptic*sin(v),z+u*length+dz))
        rows.append(row)
    if thaw:
        # A single exact low vertex for the release. The old irregular
        # first ring could extend beneath the nominated position.
        rows[0]=[(u,v,z+.00021) for u,v,_ in rows[0]]
        loft('thawing','ice',rows,True,False)
        part('thawing').add('ice',rows[0]+[(x,y,z)],[(i,n,(i+1)%n) for i in range(n)],True)
        part('thawing').add('ice',rows[-1],[tuple(range(n))])
    else:
        loft('shards' if broken else 'freeze','ice',rows,True)
    if not short:
        ellipsoid('frill','crust' if rng.random()<.121 else 'slush',(cx,cy,top-.023),(w*1.37,w*1.19,w*1.53),8,4,seed,.166)
    if not broken and not short and x<X1 and length>.312:
        edge_ice(rows,x,w,phase)
    if thaw:
        melt_thread((x,y,z),rows)
        # A contracting neck, always tangent to LIFE's first falling droplet.
        ellipsoid('meniscus','clear',(x,y,z+.004),(.0034,.0034,.00398),11,6,phase,.0)


def icicles():
    rng=Random(SEED+2)
    lo=B.SODIUM_CLEAR[0][0]-.057; hi=B.SODIUM_CLEAR[1][0]+.073
    def allowed(x):return not(lo<x<hi)
    spots=[p[0] for p in B.DRIP_TIPS]
    for i,(x,y,z) in enumerate(B.DRIP_TIPS):
        blade(rng,x,y,z,U+.019,.019+.009*(i%3==0),thaw=True,lean=.007)
    # Long pendant clusters grow under failed joints and clear the trim.
    major=[(-3.365,.535),(-3.31,.393),(-2.865,.386),(-2.528,.63),(-2.471,.398),(-2.433,.448),
           (-1.787,.645),(-1.722,.417),(-1.474,.297),(-.515,.391),(-.309,.535),(-.263,.756),
           (-.194,.32),(.016,.497),(.062,.701),(.647,.392),(.991,.303),(1.078,.461),(1.309,.334),
           (1.898,.342),(2.129,.458),(2.225,.386),(2.691,.314),(3.134,.41),(3.384,.537)]
    for j,(x,length) in enumerate(major):
        blade(rng,x,E-rng.uniform(.045,.129),U-length,U+.031,rng.uniform(.019,.039),lean=-.027+.031*sin(j))
        spots.append(x)
    # Leave thaw gaps and concentrate thinner spears around the water paths.
    s=0
    while len(spots)<N_ICICLES-10 and s<1200:
        s+=1
        x=rng.choice(spots)+rng.choice([-1,1])*rng.uniform(.031,.171) if s%4 else rng.uniform(X0+.105,X1-.103)
        if not X0+.065<x<X1-.064 or not allowed(x) or min(abs(x-u) for u in spots)<.029:continue
        length=rng.uniform(.102,.342)
        broken=(len(spots)-len(major)-len(B.DRIP_TIPS))<N_BROKEN
        blade(rng,x,E-rng.uniform(.037,.135),U-length*(.64 if broken else 1),U+.034,
              rng.uniform(.014,.026),broken=broken)
        spots.append(x)
    for i in range(N_ICICLES-len(spots)):
        y=Y0+.034+rng.uniform(.018,2.13)
        blade(rng,X1+.025,y,U-rng.uniform(.066,.407),U+.099,rng.uniform(.018,.031))
    for i in range(N_STUBS):
        x=rng.choice(spots)+rng.uniform(-.089,.094)
        if not allowed(x):x=lo-.052
        x=max(X0+.023,min(X1-.021,x))
        blade(rng,x,E-rng.uniform(.017,.123),U-rng.uniform(.026,.109),U+.026,rng.uniform(.006,.019),short=True)
    # Double-prong growth where a leak branches around a folded seam.
    twin=Random(SEED+204)
    for j,x in enumerate((-3.322,-2.559,-2.214,-1.823,-1.516,-.548,-.287,.093,1.103,1.862,2.193)[:N_TWIN_TIPS]):
        blade(twin,x,E-twin.uniform(.058,.117),U-twin.uniform(.113,.203),U+.031,
              twin.uniform(.008,.014),lean=twin.choice((-.053,.078)))



def face_xyz(side,u,z,depth=0):
    return (R-depth,u,z) if side else (u,F+depth,z)


def weather_layout(side):
    """The same surveyed features drive geometry and the packed staining map."""
    rng=Random(SEED+320+int(side))
    if side:
        xs=[F,1.105,2.35,3.59,4.832,D]
        rects=[(x,x1,z,z1) for x,x1 in zip(xs,xs[1:]) for z,z1 in zip(POURS,POURS[1:])]
    else:
        rects=[(x,x1,z,z1) for x,x1 in [(L,-2.697),(-2.697,A),(C,I),(J,R)] for z,z1 in zip(POURS,POURS[1:])]
        rects+=[(A,C,H,U),(I,1.068,Z,S),(1.068,J,Z,S),(I,1.486,K,U),(1.486,J,K,U)]
    wounds=SIDE_SPALLS if side else SPALLS[:N_SPALL]
    ties=[]
    for i,(x,x1,z,z1) in enumerate(rects):
        for a in [x+.173,x1-.172] if x1-x>.63 else [(x+x1)*.5]:
            for b in ([z+.22,z1-.205] if z1-z>1.13 else [(z+z1)/2]):
                a+=rng.uniform(-.022,.021)
                b+=rng.uniform(-.025,.024)
                if any(abs(a-q)<w*1.44+.046 and abs(b-v)<h*1.44+.046 for q,v,w,h in wounds):continue
                ties.append((a,b,rng.uniform(.021,.028),rng.randrange(7)))
    anchors=[]
    if side:
        for x in (.166,.561,1.159,2.377,3.168,3.618,4.026,4.39,4.713,5.035):
            for z in (.333,.672,1.733,2.562,2.951):
                anchors.append((x+rng.uniform(-.02,.017),z+rng.uniform(-.012,.012),rng.randrange(5)))
    else:
        for x,z,w,h in ANCHOR_GROUPS:
            for i in (-1,1):
                for j in (-1,1):
                    anchors.append((x+w*i*.5+rng.uniform(-.004,.006),z+h*j*.5+rng.uniform(-.004,.006),rng.randrange(6)))
    return rects,wounds,ties,anchors[:N_ANCHOR_SIDE if side else N_ANCHOR_FRONT]


def stone(g,m,side,u,v,d,r,rng):
    # Gravel embedded at depth d. Sheared prisms with fractured corners.
    n=rng.choice((4,5,6))
    a=r*rng.uniform(.71,1.35); b=r*rng.uniform(.56,1.15)
    top=[]; bottom=[]
    theta=rng.random()*tau
    tilt=rng.uniform(-.61,.63)
    for j in range(n):
        phi=tau*j/n+theta
        x=a*cos(phi)*rng.uniform(.72,1.23); z=b*sin(phi)*rng.uniform(.72,1.23)
        top.append(face_xyz(side,u+x*.59,v+z*.59,d-r*.57+tilt*x+r*rng.uniform(-.27,.21)))
        bottom.append(face_xyz(side,u+x,v+z,d+r*1.13))
    loft(g,m,[bottom,top],False)


def thaw_pocket(side,u,z,a,b,rng):
    index=next(i for i,p in enumerate(SIDE_SPALLS if side else SPALLS) if p[0]==u)
    large=side or index in (0,1,2,3,5,8,10)
    repaired=not side and index in (4,6,7,11,12)
    n=39 if side else 78 if large else 49
    depth=rng.uniform(.012,.019) if large else .007
    if repaired:depth=.0035
    if not side and index==8:depth=.023
    phase=rng.random()*tau
    pts=[]; rims=[[],[],[],[]]
    # The break follows weak planes, with small scallops instead of radial spikes.
    shear=rng.uniform(-.53,.53)
    r1=rng.uniform(.034,.161); r2=rng.uniform(.062,.167)
    for i in range(n):
        th=tau*i/n
        r=.847+r1*cos(3*th+phase)+r2*sin(2*th+phase*1.7)+.062*sin(8*th+phase)+rng.uniform(-.082,.075)
        x1,z1=cos(th),sin(th)
        if index%3:
            x1=x1*abs(x1)**(-.31) if x1 else 0.
            z1=z1*abs(z1)**(-.31) if z1 else 0.
        du=a*(r*x1+.24*shear*z1)
        dz=b*(r*z1+shear*x1*(.73 if a>b else .34))
        pts.append((u+du,z+dz))
        for j,(s,dep) in enumerate(((1,0),(.959,.255),(.896,.72),(.778,.974))):
            t=s-rng.random()*(.039 if j else 0)
            d=depth*dep*rng.uniform(.811,1.15)
            rims[j].append(face_xyz(side,u+du*t,z+dz*t,d))
    outer='return' if side else 'face'
    for j,mat in enumerate((outer,'bare' if repaired else 'split','split' if repaired else 'matrix')):
        loft('freeze_pop',mat,[rims[j],rims[j+1]],False,False)
    center=face_xyz(side,u,z,depth)
    part('freeze_pop').add('split' if repaired else 'matrix',rims[-1]+[center],[(i,(i+1)%n,n) for i in range(n)])
    # Small pale stones and dark lithics sit almost flush with mortar. On the newer
    # grout repairs only the torn edges show through.
    for i in range(26 if side else 18 if repaired else int(38+4240*a*b)):
        p=rng.random()**.52*.925
        t=rng.random()*tau
        xx=u+a*p*cos(t); zz=z+b*p*(sin(t)+.43*shear*cos(t))
        rad=.0013+rng.random()**2*min(.0095,b*.175)
        m=rng.choice(('shale','plinth','putty','bare','split','plinth','matrix','matrix','shale','split','chert'))
        stone('aggregate',m,side,xx,zz,depth*rng.uniform(.87,1.07),rad,rng)
    if not side and index in (1,8):
        # Local loss of cover over a deformed steel rod.
        off=1.35
        h=.017 if index==1 else -.011
        d=max(.012,depth-.004)
        pipe('bar','oxide',(u-a*off,d,z+h),(u+a*off,d,z+h+.009),.008,10)
        for j in range(-7,8):
            t=j*.015
            if abs(t)>a*off:continue
            q=z+h+.0045*(1+t/(a*off))
            pipe('bar','bronze',(u+t-.001,d,q),(u+t+.001,d,q),.0096,8)
    return pts


def tie_hole(side,x,z,r,mode,rng):
    n=10 if side else 18
    pts=[(x+r*cos(tau*i/n)*rng.uniform(.92,1.072),z+r*sin(tau*i/n)*rng.uniform(.94,1.065)) for i in range(n)]
    rings=[]
    for scale,d in ((1,0),(.88,.0028),(.797,.009 if mode<=3 else .005),(.728,.018 if mode<=3 else .006)):
        rings.append([face_xyz(side,x+scale*(u-x),z+scale*(v-z),d) for u,v in pts])
    for k,m in enumerate(('bare','plinth','reveal' if mode<=3 else 'putty')):
        loft('tie_cones',m,[rings[k],rings[k+1]],False,False)
    part('tie_cones').add(('tar','reveal','plinth','oxide','bare','putty','matrix')[mode],rings[-1],[tuple(range(n))])
    if mode in (1,3):
        pipe('tie_ends','oxide',face_xyz(side,x,z,.021),face_xyz(side,x,z,.004),r*.443,8,smooth=False)
        pipe('tie_ends','bronze',face_xyz(side,x,z,.007),face_xyz(side,x,z,.002),r*.285,6,smooth=False)
    return pts


def concrete_face(side):
    from mathutils.geometry import delaunay_2d_cdt
    rng=Random(SEED+42+int(side))
    rects,wounds,ties,anchors=weather_layout(side)
    fm='return' if side else 'face'
    for j,(x,x1,z,z1) in enumerate(rects):
        s=rng.uniform(.0011,.0028)
        r=.003 if x in (L,F) else s
        t=.004 if x1 in (R,D) else s
        edges=[(x+r,z+s),(x1-t,z+s),(x1-t,z1-s),(x+r,z1-s)]
        out=[(x+.00017,z+.00017),(x1-.00017,z+.00017),(x1-.00017,z1-.00017),(x+.00017,z1-.00017)]
        # Eroded seam and bent lip. First ring drops to the backup concrete.
        rings=[[face_xyz(side,a,b,d) for a,b in ring] for d,ring in ((SKIN+.002,out),(.0032,out),(0,edges))]
        loft('cast_edges',fm,rings,False,False)
        holes=[]
        for u,v,w,h in wounds:
            if x<u<x1 and z<v<z1:
                holes.append(thaw_pocket(side,u,v,w,h,rng))
        for u,v,r,k in ties:
            if x<u<x1 and z<v<z1:
                holes.append(tie_hole(side,u,v,r,k,rng))
        polys=[(0,1,2,3)]
        vs=edges[:]
        for loop in holes:
            polys.append(tuple(range(len(vs),len(vs)+len(loop))))
            vs.extend(loop)
        pt,_,fs,_,_,origin=delaunay_2d_cdt([V(p) for p in vs],[],polys,1,.000001)
        part('shuttering').add(fm,[face_xyz(side,p.x,p.y) for p in pt],[f for f,src in zip(fs,origin) if len(src)==1 and src[0]==0])
    for j,(x,z,k) in enumerate(anchors):
        m=('oxide','bronze','old','tin','tar','oxide')[k]
        rad=rng.uniform(.0072,.0106)
        offset=rng.uniform(.002,.011) if k!=4 else .001
        pipe('grout', 'reveal',face_xyz(side,x,z,.029),face_xyz(side,x,z,-.00042),rad*1.42,10,smooth=False)
        pipe('anchors',m,face_xyz(side,x,z,.025),face_xyz(side,x,z,-offset),rad,9,smooth=False)
        if j%3!=2 and k!=4:
            pipe('anchor_nuts','oxide' if k<2 else 'zinc',face_xyz(side,x,z,-offset*.87),face_xyz(side,x,z,-offset-.004),rad*1.08,6,smooth=False)
            pipe('anchor_nuts',m,face_xyz(side,x,z,-offset-.0026),face_xyz(side,x,z,-offset-.006),rad*.58,7,smooth=False)


def exposed_mix(m,base,dark,light,scale=1.):
    """Dense fine gravel, local cavities and lighter limestone chips."""
    nt=m.node_tree
    p=craft.principled(m)
    xyz=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    grit=craft._noise(nt,91*scale,2.47,coords=xyz,rough=.636).outputs[0]
    dust=craft._noise(nt,217*scale,1.8,seed=3,coords=xyz).outputs[0]
    cloud=craft._noise(nt,11,4.3,seed=5,coords=xyz).outputs[0]
    def op(a,b,c):
        return craft._math(nt,a,b,c)
    fh=op('ADD',op('MULTIPLY',grit,.62),op('ADD',op('MULTIPLY',dust,.27),op('MULTIPLY',cloud,.11)))
    stops=((.35,dark),(.437,[v*.67 for v in base]),(.498,base),(.573,[v*1.16 for v in base]),(.614,light))
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
    for j,(pos,c) in enumerate(stops):
        e=ramp.color_ramp.elements.new(pos) if j else ramp.color_ramp.elements[0]
        e.position=pos;e.color=(*c,1.)
    nt.links.new(fh,ramp.inputs[0])
    nt.links.new(ramp.outputs[0],p.inputs['Base Color'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.846
    bump.inputs['Distance'].default_value=.009
    nt.links.new(op('ADD',grit,op('MULTIPLY',dust,.473)),bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    nt.links.new(op('ADD',.24,cloud),p.inputs['Roughness'])


def foot_snow():
    # A 24 mm concrete step at the foundation cold joint catches granular ice.
    rng=Random(SEED+791)
    for i in range(N_COLD_JOINT):
        x=rng.uniform(L+.055,R-.067)
        if B.STEP_X[0]-.112 < x < B.STEP_X[1]+.027: continue
        w=min(.025+.154*rng.random()**1.8,x-L+.007,R-x+.018)
        h=.004+.017*rng.random()
        ellipsoid('joint_ice',rng.choice(('crust','slush','crust','powder')),(x,F-.011,Z+.001),(w,.015,h),7,3,21*i,.261,rng.uniform(-.017,.017))
    for i in range(N_JOINT_RETURN):
        y=rng.uniform(.021,D-.14)
        ellipsoid('wall_ice','crust',(R+.018,y,Z-.002),(rng.uniform(.011,.025),rng.uniform(.05,.245),rng.uniform(.009,.039)),7,3,4*i,.22)

# Spatial shader helpers, all lengths and grain frequencies in metres.
class Surface:
    def __init__(self,m):
        self.p=craft.principled(m)
        nt=m.node_tree
        self.nt=nt
        self.new=nt.nodes.new
        self.link=nt.links.new
        self.geometry=self.new('ShaderNodeNewGeometry')
        self.pos=self.geometry.outputs['Position']
        self.random=self.geometry.outputs['Random Per Island']
        xyz=self.new('ShaderNodeSeparateXYZ')
        self.link(self.pos,xyz.inputs[0]);self.x,self.y,self.z=xyz.outputs
    def plus(self,a,b):
        return craft._math(self.nt,'ADD',a,b)
    def mul(self,a,b):
        return craft._math(self.nt,'MULTIPLY',a,b)
    def affine(self,a,scale,bias):
        return self.plus(self.mul(a,scale),bias)
    def edge(self,a,lo,hi):
        return craft._math(self.nt,'MULTIPLY',self.plus(a,-lo),1./(hi-lo),clamp=True)
    def mix(self,a,b,fac):
        return craft._mix_color(self.nt,fac,a,b)
    def noise(self,s,d,k=0,vec=None):
        if isinstance(s,tuple):
            n=self.new('ShaderNodeVectorMath');n.operation='MULTIPLY'
            self.link(self.pos,n.inputs[0])
            n.inputs[1].default_value=s
            s=1; vec=n.outputs[0]
        return craft._noise(self.nt,s,d,k,coords=vec if vec is not None else self.pos,rough=.609).outputs[0]
    def finish(self,color,rough,relief,strength,dist):
        bp=self.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value=strength
        bp.inputs['Distance'].default_value=dist
        self.link(relief,bp.inputs['Height'])
        self.link(bp.outputs[0],self.p.inputs['Normal'])
        self.link(rough,self.p.inputs['Roughness'])
        self.link(color,self.p.inputs['Base Color'])


def ice_finish(m,frothy=False):
    s=Surface(m);p=s.p
    add,mul,mad,edge=s.plus,s.mul,s.affine,s.edge
    needles=s.noise((173.,173.,15.),2.78)
    cloudy=s.noise((58.,58.,17.),3.4)
    specks=s.noise(233.,1.34)
    # Minute rills run along the blade. Circumferential freeze bands cut across
    # them with a variable pitch. A little air is trapped under each lip.
    z=add(s.z,mul(cloudy,.0044))
    wave=craft._math(s.nt,'SINE',add(mul(z,mad(s.random,273,379)),mul(needles,.69)))
    ribs=edge(wave,.56,1.08)
    bubbles=edge(add(specks,mul(needles,.26)),.786,.919)
    throat=edge(s.z,U-.198,U+.031)
    milk=edge(add(add(cloudy,mul(s.random,.21)),mul(throat,.236)),.643,.917)
    # White ice at a leak gives way to a clear wet core, interrupted by
    # narrow growth bands around the shaft and frothy vertical streaks.
    axial=mul(edge(needles,.635,.813),edge(cloudy,.326,.677))
    veil=add(mul(bubbles,.87),add(mul(milk,.685),mul(ribs,.168)))
    veil=add(veil,add(mul(axial,.592),mul(throat,.106)))
    col=s.mix((.936,.979,.988),(.633,.759,.824),veil)
    if frothy:
        veil=add(mul(veil,.43),add(mul(edge(needles,.321,.578),.469),mul(specks,.14)))
    if frothy:
        s.link(mad(veil,-.723,.957),p.inputs['Transmission Weight'])
    if not frothy:
        # Intermittent aerated spindle under a wet clear skin. A face-on
        # view samples the longest chord, against clear grazing edges.
        lw=s.new('ShaderNodeLayerWeight')
        axis=edge(lw.outputs['Facing'],.73,.09)
        frost=mul(mul(axis,edge(s.random,.419,.57)),edge(add(needles,mul(cloudy,.48)),.412,.831))
        s.link(mad(add(veil,mul(frost,.42)),-.714,.963),p.inputs['Transmission Weight'])
    rough=add(mad(needles,.05,.013),mul(veil,.151))
    p.inputs['IOR'].default_value=B.ICE_IOR
    p.inputs['Coat Weight'].default_value=.25
    p.inputs['Coat Roughness'].default_value=.032
    relief=add(mul(ribs,.316),add(mul(needles,.672),mul(specks,.176)))
    s.finish(col,rough,relief,.73,.00241 if frothy else .00144)
    # Caustics are disabled for the farm. Pass part of the light through the
    # ice to avoid wholly opaque shadows on neighbouring growths.
    shadow=s.new('ShaderNodeLightPath')
    clear=s.new('ShaderNodeBsdfTransparent')
    clear.inputs[0].default_value=(.73,.794,.829,1)
    mix=s.new('ShaderNodeMixShader')
    s.link(shadow.outputs['Is Shadow Ray'],mix.inputs[0])
    s.link(p.outputs[0],mix.inputs[1]);s.link(clear.outputs[0],mix.inputs[2])
    out=next(n for n in s.nt.nodes if n.type=='OUTPUT_MATERIAL')
    s.link(mix.outputs[0],out.inputs[0])


def oxide_finish(m,age=1):
    # Grain boundaries of oxidised zinc, water streaks, scales and new scratches.
    s=Surface(m);p=s.p
    add,mul,mad,edge=s.plus,s.mul,s.affine,s.edge
    base=tuple(p.inputs['Base Color'].default_value)
    metal=p.inputs['Metallic'].default_value
    sheen=p.inputs['Roughness'].default_value
    bloom=s.noise(5.71,5.31)
    salt=s.noise(49,3.21)
    spangle=s.noise(166,2.09)
    wash=s.noise((86,93,5.6),3.13)
    scuff=s.noise((3,3,277),2.46)
    exposed=edge(add(scuff,mul(salt,.22)),.842,.937)
    fringe=add(mul(s.random,.154),mul(bloom,.45))
    grain=add(add(mul(wash,.40),mul(salt,.357)),mul(spangle,.277))
    damp=edge(add(mul(grain,.63),fringe),.487,.802)
    agefield=add(fringe,mul(grain,.682))
    rust=edge(agefield,.841-age*.071,.902-age*.049)
    core=edge(agefield,.894-age*.073,.952-age*.062)
    patina=s.mix(tuple(v*.383 for v in base[:3]),tuple(v*1.328 for v in base[:3]),damp)
    chalk=edge(add(salt,mul(wash,.211)),.696,.927)
    patina=s.mix(patina,(.556,.559,.538),mul(chalk,.464))
    red=s.mix((.292,.103,.033),(.088,.033,.019),core)
    patina=s.mix(patina,red,mul(rust,.94))
    patina=s.mix(patina,(.68,.687,.63),mul(exposed,.68))
    rough=add(mad(grain,.72,sheen-.355),mul(rust,.326))
    s.link(mad(rust,-metal*.769,metal),p.inputs['Metallic'])
    s.finish(patina,rough,add(grain,mul(rust,.624)),.72,.00193)

# Rubber-faced aluminium flashing left loose at one of the split gutter joints.
# Integrating a unit tangent preserves length, including on the big gust.


def tape_profile(frame):
    p=V((DRAINS[1]+.053,-.4253,U+.047))
    verts=[]
    for i in range(N_TAPE_LINKS+1):
        f=i/N_TAPE_LINKS
        t=frame-4.3*f
        pressure=.2+.133*sin(.254*t)+.096*cos(.63*t+1.86)
        for g,m in zip(B.GUSTS,(.83,1.,.76)):
            pressure+=m*(exp(-((t-g)/7.03)**2)-.28*exp(-((t-g-9)/4.56)**2))
        # Raised at the bolt, buckled again at the torn lower end.
        theta=(.22+pressure*.986+.17*sin(7*f-.411*t)+.186*sin(14*f-.626*t))*min(1.,f*4.1)
        theta+=.26*exp(-((f-.49)/.113)**2)-.28*exp(-((f-.681)/.072)**2)
        theta+=f*.154*sin(t*.847-f*7)+f*.113*sin(f*28-.48*t)
        tangent=V((sin(theta),0,-cos(theta)))
        if i:
            p+=tangent*(.29/N_TAPE_LINKS)
        p.y=-.4219+f*(.008+.0036*sin(.511*t-8*f))
        phi=min(1.,f*5)*(.34*sin(.51*t-4*f)+.269*sin(.81*t-11*f))
        e=V((cos(theta)*cos(phi),sin(phi),sin(theta)*cos(phi)))
        normal=tangent.cross(e)
        width=.0173*(1.-.285*f-.121*f*cos(i*2.73))
        if i==N_TAPE_LINKS:width*=.65
        for u,depth in ((-1,-.00065),(0,.0009),(1,-.00065),(1,.00072),(0,.00227),(-1,.00072)):
            v=p+(width*u)*e+normal*depth
            v.y=max(v.y,-.4297)
            if i==N_TAPE_LINKS:v+=tangent*(.011*u-.0055*(1-abs(u)))
            verts.append(v)
    return verts


def loose_flashing():
    vs=tape_profile(1)
    n=6
    mesh=Part()
    # Worn foil on the outside, mastic and tape along the folds.
    mesh.slots={key:i for i,key in enumerate(('tar','old','oxide','tin','zinc','bronze'))}
    mesh.v=vs
    for j in range(N_TAPE_LINKS):
        for k in range(n):
            a=j*n+k;b=j*n+(k+1)%n
            mesh.f.append((a,b,b+n,a+n))
            mesh.indices.append(k if j not in (4,5,20) else (1 if k in (3,4) else k))
            mesh.smooth.append(False)
    mesh.f.extend([tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))])
    mesh.indices.extend((0,0));mesh.smooth.extend((False,False))
    ob=mesh.commit('torn_flashing',0)
    flex_keys(ob,tape_profile,'flashing')


def damaged_slab():
    """The four lower arrises have lost unequal triangular pieces of cover."""
    rng=Random(SEED+242)
    bottom=[(X0,Y0),(X1,Y0),(X1,Y1),(X0,Y1)]
    breaks=((.136,.216),(.236,.119),(.115,.142),(.117,.063))
    shape=[]
    for j,(x,y) in enumerate(bottom):
        prev=V(bottom[(j+3)%4])
        nxt=V(bottom[(j+1)%4])
        p=V((x,y))
        a=(prev-p).normalized()
        b=(nxt-p).normalized()
        w,h=breaks[j]
        for i in range(11):
            t=i*.1
            cut=(.98-.22*sin(pi*t)+rng.uniform(-.081,.052))
            shape.append((p,a,b,cut*(1.-t)*w,cut*t*h))
    rings=[]
    for j,(z,bevel,s) in enumerate(((U,.009,1),(U+.01,.001,.88),(U+.028,0,.61),
                                      (U+.055,0,.36),(U+.084,0,.094),(U+.106,0,.035),
                                      (T-.01,0,.035),(T,.01,.035))):
        ring=[]
        for p,a,b,w,h in shape:
            q=p+(a+b)*bevel+(a*w+b*h)*s*rng.uniform(.86,1.08)
            dz=rng.uniform(-.006,.006) if 0<j<5 else 0
            ring.append((q.x,q.y,z+dz))
        rings.append(ring)
    n=len(shape)
    for j,(lower,upper) in enumerate(zip(rings,rings[1:])):
        for i in range(n):
            i1=(i+1)%n
            mat='plinth' if i1%11==0 or j>4 else rng.choice(('matrix','matrix','split','bare'))
            part('soffit').add(mat,(lower[i],lower[i1],upper[i1],upper[i]),[(0,1,2),(0,2,3)])
    part('soffit').add('plinth',rings[0],[tuple(reversed(range(n)))])
    part('soffit').add('plinth',rings[-1],[tuple(range(n))])
    for j in range(4):
        for i in range(10):
            v=rings[rng.choice((1,2,3))][j*11+rng.randrange(2,10)]
            r=rng.uniform(.003,.011)
            ellipsoid('corner_chips',rng.choice(('shale','split','matrix')),v,(r,r,r*.8),6,3,i*47,.322,.12,False)


def melt_thread(tip,rows):
    """Intermittent beads flow down the lamp-facing ribs, staying on the ice.
    The last fixed meniscus and its coordinates belong to the timing contract."""
    number=B.DRIP_TIPS.index(tip)
    g='wick_%02d'%(number+1)
    rng=Random(SEED+923+number)
    root=V(tip)
    # Pick one continuous longitudinal edge towards the camera and lamp.
    ring=rows[len(rows)//2]
    target=-pi*.5+(-.36 if root.x>B.LAMP[0] else .29)
    column=round(len(ring)*target/tau)%len(ring)
    pts=[V(p[column]) for p in rows]
    ellipsoid(g,'clear',(0,0,0),(.00327,.00335,.00684),10,7,number*31,.057)
    ob=parts.pop((g,0)).commit(g,0)
    def key(f,parameter,strength,speed):
        u=min(len(pts)-1.0001,max(0,parameter*(len(pts)-1)))
        p=pts[int(u)].lerp(pts[int(u)+1],u%1.)
        p.y+=.00056
        p.z=max(p.z,root.z+.0048+strength*speed*.0069)
        ob.location=p
        ob.scale=(strength,strength,strength*speed)
        ob.keyframe_insert(data_path='location',frame=f)
        ob.keyframe_insert(data_path='scale',frame=f)
    period=rng.choice((51,57,61,69,78,82))
    start=-rng.randrange(period)
    while start<121:
        # Condensation grows in place, stops twice on a rib, then accelerates.
        steps=[(0,.847,0.,1.),(.07,.833,.61,1.),(.147,.776,.89,1.36),
               (.27,.713,.93,1.),(.34,.698,1.03,.84),(.427,.591,1.,1.61),
               (.534,.51,1.,1.09),(.63,.48,1.02,.98),(.715,.386,.953,1.41),
               (.764,.315,.965,1.73),(.821,.183,.96,1.89),(.881,.092,.96,.73),
               (.921,.072,.72,.72),(.959,.063,.0,.67)]
        for u,b,strength,speed in steps:
            key(start+u*period,b,strength,speed)
        start+=period
    ac=ob.animation_data.action
    ac.name=P+g+'_surface_flow'
    for curve in ac.fcurves:
        for pt in curve.keyframe_points:pt.interpolation='LINEAR'


def rime_spines():
    # Coarse bundles of windward feathers growing along the hem. These catch
    # narrow blue highlights at the cropped top of the door shot.
    starts=(-3.37,-3.24,-2.821,-2.468,-2.117,-1.704,-1.442,-.524,-.317,-.26,
            -.039,.073,.421,.877,1.113,1.818,2.314,3.163)
    rng=Random(SEED+107)
    for i,c in enumerate(starts[:N_FROST_PATCHES]):
        n=9+i%7
        for j in range(n):
            u=rng.uniform(-.064,.044)
            x=c+u
            h=rng.uniform(.006,.029)*(1.-abs(u)*5.7)
            _,y,z=gutter_point(x,-.167,rng.uniform(.008,.021))
            rad=rng.uniform(.0021,.0056)
            a=(x,y,z)
            b=(x-h,y-rng.uniform(.006,.017),z-h*rng.uniform(.21,1.46))
            pipe('hoarfrost','slush' if j%4 else 'crust',a,b,rad,5,rng.uniform(.0004,.0012))
            if j%3==1:
                t=V(a).lerp(V(b),.41)
                pipe('rime_buds','crust',t,t+V((-.009,-.005,-.002)),rad*.61,5,.00054)


def chipped_anchors():
    """Several generations of through-bolts, rusted-off stubs and empty sleeves."""
    rng=Random(SEED+72)
    anchors=weather_layout(False)[3]
    for j,(x,z,k) in enumerate(anchors):
        m='oxide' if k in (0,5) else 'bronze' if k==1 else 'old'
        # The plug split the surrounding cement at installation.
        if j%3!=2:
            for a in range(6):
                u=rng.uniform(0,tau);r=rng.uniform(.011,.018)
                stone('plug_spalls',rng.choice(('matrix','bare','putty','plinth')),False,
                      x+cos(u)*r,z+sin(u)*r,.001,rng.uniform(.0018,.0042),rng)
        if k==4:
            # Stripped green plastic sleeve pushed back inside the bore.
            pipe('rawlplug','enamel',(x,0,z),(x,-.003,z),.0086,11,smooth=False)
            pipe('rawlplug','tar',(x,-.001,z),(x,-.0038,z),.0059,12,smooth=False)
        elif j in (3,5,10,13,16,19,22,25,29,34):
            dz=rng.uniform(-.002,.0007)
            pipe('stud','bronze',(x,-.005,z),(x,-.022,z+dz),.0051,9)
            for i in range(5):
                v=-.009-i*.0027
                pipe('thread','oxide' if k==0 else 'old',(x,v,z-dz*v/.022),(x,v-.001,z-dz*v/.022),.00593,8,smooth=False)
            pipe('thread',m,(x,-.0218,z+dz),(x,-.0228,z+dz),.0036,8,smooth=False)
        if j in (1,3,6,7,8,14,17,20,22,24,26,28,33):
            ellipsoid('salt', 'crust' if z<1.4 else 'slush',(x-.002,-.005,z+.008),(.009,.007,.0049),7,4,j,.313,.12)
    # Salt blooms cluster near capillary leaks, favoring the exposed skirt.
    rng=Random(SEED+73)
    for u,z in ((-.101,.983),(-.088,.219),(.337,.211),(.481,.226),(.565,.178),(1.416,.197),(1.937,.213),(2.171,.182)):
        for i in range(12):
            x=u+rng.uniform(-.042,.047)
            h=z+rng.uniform(-.015,.014)
            if h<Z:h=Z+.008
            stone('efflorescence',rng.choice(('chert','putty','crust')),False,x,h,.001,rng.uniform(.0019,.0057),rng)


def baling_wire():
    """Two improvised cross lashings on the parted seams of the rainwater channel."""
    for j,idx in enumerate((2,3)):
        c=DRAINS[idx]
        def wp(x,y,z):return V(gutter_point(c+x,y,z,idx))
        for d in (-1,1):
            a=d*.029;joint=.052
            path=[wp(-a,-.146,-.004),wp(-a,-.171,.004),wp(-a*.65,-.178,.019),
                  wp(-a*.33,-.18,.042),wp(.003*d,-.181,joint)]
            for q in range(13):
                ang=tau*q/6
                path.append(wp(.0032*d*cos(ang),-.182+.003*d*sin(ang),joint+.002*q))
            path.extend([wp(a,-.179,.108),wp(a,-.177,.123),wp(a,-.163,.141),
                         wp(a,-.141,.143),wp(a,-.113,.124),wp(a,-.10,.072)])
            for p,q in zip(path,path[1:]):
                pipe('binding','bronze' if j==1 else 'old',p,q,.0027,6)
        path=[wp(0,-.183,joint+.011),wp(.033,-.184,.043),wp(.067,-.184,.031),wp(.071,-.181,.026)]
        for p,q in zip(path,path[1:]):
            pipe('binding','bronze',p,q,.0026,6)


def leader_frost(g,x,sign):
    rng=Random(SEED+43+sign)
    # Vary the windward glaze from blue transparent slivers to thick dirty ice.
    for j,(start,end) in enumerate(((.205,.646),(.697,1.59),(1.647,1.871),(1.901,2.434))):
        rings=[]
        n=int((end-start)*19)
        for k in range(n+1):
            t=k/n
            z=start+(end-start)*t
            f=.055+.84*sin(pi*t)**.686
            a=f*(.018+rng.uniform(.001,.014)+.012*sin(16*z))
            row=[]
            for i in range(9):
                u=tau*i/9
                r=.059+a*cos(u)
                dy=sin(u)*(.044+.013*cos(z*24))*f-.025-.012*sin(z*15)
                row.append((x-.109+rng.uniform(-.005,.005)+r,.36+dy,z))
            rings.append(row)
        loft(g,'slush' if j%2 else 'crust',rings,True)



def sweep_wire(g,m,points,r,sides=8):
    """Round cross section normal to the wire, including on bent parts."""
    rings=[]
    for i,p in enumerate(points):
        axis=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        u=axis.cross(V((0,0,1)) if g in ('bent_ties','stitch') else V((0,1,0))).normalized()
        v=axis.cross(u)
        rings.append([p+r*(u*cos(j*tau/sides)+v*sin(j*tau/sides)) for j in range(sides)])
    loft(g,m,rings)


def flex_keys(ob,profile,title):
    basis=ob.shape_key_add(name=P+'fixed')
    keys=ob.data.shape_keys
    keys.name=P+title+'_motion'
    keys.use_relative=False
    basis.interpolation='KEY_LINEAR'
    for frame in range(3,122,2):
        key=ob.shape_key_add(name=P+title+'_%03d'%frame,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',[v for point in profile(frame) for v in point])
    for frame,value in ((1,basis.frame),(121,key.frame)):
        keys.eval_time=value
        keys.keyframe_insert(data_path='eval_time',frame=frame)
    action=keys.animation_data.action
    action.name=P+title+'_action'
    for fc in action.fcurves:
        for pt in fc.keyframe_points:pt.interpolation='LINEAR'


def loop_free(frame):
    """Fallen bight of heat trace. Solve for unstretched length at every
    sample, then space the heat-shrink wraps by distance along the cable."""
    load=.144+.065*sin(frame*.369)+.059*cos(frame*.217+.751)
    for gust,m in zip(B.GUSTS,(.72,.922,.634)):
        load+=m*(exp(-((frame-gust-2)/6.39)**2)-.36*exp(-((frame-gust-11)/4.194)**2))
    loc=[]
    for i in range(61):
        u=i/60
        h=sin(pi*u)
        x=1.343+.369*(.5-.5*cos(pi*u))+.124*load*h+.012*sin(tau*u)
        y=-.4207+.016*h**3*(.43+.39*cos(.33*frame-u*3))+.003*h
        z=-h*(1+.027*sin(7*u-.423*frame))+.048*sin(tau*u)
        loc.append((x,y,z))
    a=.110;b=.267
    for step in range(9):
        mid=(a+b)*.5
        length=[0.]
        for p,q in zip(loc,loc[1:]):
            length.append(length[-1]+((p[0]-q[0])**2+(p[1]-q[1])**2+((p[2]-q[2])*mid)**2)**.5)
        if length[-1]>.651:b=mid
        else:a=mid
    pts=[V((x,y,U+.048+mid*z)) for x,y,z in loc]
    result=[]; j=0
    for i in range(37):
        w=i*length[-1]/36.
        while j<59 and length[j+1]<w:j+=1
        result.append(pts[j].lerp(pts[j+1],(w-length[j])/(length[j+1]-length[j])))
    g='heater_slack'
    sweep_wire(g,'rubber',result,.0059,9)
    for i,n,m,r in ((0,2,'zinc',.0079),(2,2,'saffron',.0068),(12,5,'tar',.0079),
                    (12,1,'saffron',.0082),(15,1,'saffron',.0083),(33,3,'old',.0079)):
        sweep_wire(g,m,result[i:i+n+1],r)
    failed_wrap(g,result[15],frame)
    return parts.pop((g,0))


def deicer():
    """Partially retrofitted trace heating on the east channel.
    One insulated joint is still outside its clamp, free to swing."""
    g='channel_heater'
    p=V
    for xs,ze in [((.464,.511,.554,.621,.755,.941,1.031,1.108,1.169,1.275,1.311,1.335,1.343),
                   (.138,.115,.067,.053,.042,.052,.047,.064,.071,.067,.067,.061,.048)),
                  ((1.712,1.721,1.754,1.796,1.983,2.083,2.141,2.235,2.343,2.371,2.403,2.452,2.471),
                   (.048,.064,.072,.068,.046,.042,.047,.06,.046,.041,.046,.081,.128))]:
        curve=[p((x,-.4208+.002*cos(x*21),U+z)) for x,z in zip(xs,ze)]
        sweep_wire(g,'rubber',curve,.0059,9)
        end=curve[0] if xs[0]<1 else curve[-1]
        sweep_wire(g,'rubber',[end,end+p((0,.011,.011)),end+p((.006,.054,.017)),end+p((.018,.092,-.061))],.0059,9)
        for idx in (3,6,9):
            a=curve[idx-1];b=curve[idx]
            segment=b-a
            pipe(g,'saffron',a+segment*.47,a+segment*.74,.00665,9)
            pipe(g,'tin',a+segment*.76,a+segment*.856,.00668,9)
    for j,(x,h) in enumerate(((.623,.053),(.963,.051),(1.309,.066),(1.752,.071),(2.054,.043),(2.365,.043))):
        # Bent, riveted keeper with a projecting channel over the jacket.
        z=U+h
        m=('old','tin','zinc','tin','oxide','old')[j]
        rings=[]
        for dx in (-.009,.009):
            yz=[(-.410,-.035),(-.415,-.035),(-.415,-.019),(-.428,-.009),(-.428,.01),
                (-.415,.02),(-.415,.037),(-.410,.037),(-.410,.018),(-.424,.007),(-.424,-.007),(-.410,-.016)]
            rings.append([(x+dx+.037*sin(j)*a,y,z+a) for y,a in reversed(yz)])
        loft('keepers',m,rings,False)
        for d in (-1,1):
            x1=x+.001*d*sin(j)
            pipe('keeper_fixings','bronze',(x1,-.405,z+d*.027),(x1,-.416,z+d*.027),.0066,10)
            pipe('keeper_fixings','tin' if j!=4 else 'oxide',(x1,-.416,z+d*.027),(x1,-.420,z+d*.027),.0048,6,smooth=False)
    ob=loop_free(1).commit('heater_slack',0)
    flex_keys(ob,lambda f:loop_free(f).v,'wind_trace')
    # Short ferrules by the intact joint and crack at the free end.
    for x,h in ((.82,.046),(1.846,.062)):
        for a,b,rad,m in ((-.042,.033,.011,'old'),(-.037,.028,.0116,'saffron'),(-.014,-.009,.0119,'tar'),(.012,.016,.0118,'tar')):
            pipe('splices',m,(x+a,-.417,U+h-.094*a),(x+b,-.417,U+h-.094*b),rad,10)



def failed_wrap(g,start,frame):
    """A hanging end of the perished service wrap. Propagate curvature
    along the strip so the tip responds later than the clamped end."""
    p=start.copy()
    count=18
    rows=[]
    for j in range(count+1):
        s=j/count
        t=frame-4.63*s
        blast=sum(strength*exp(-((t-peak)/7.2)**2) for peak,strength in zip(B.GUSTS,(.92,1.086,.87)))
        angle=.22+.91*blast+.181*sin(.361*t+2.81)+.19*cos(.596*t+1.1)
        angle+=s*(.303*cos(s*12-.772*t)+.203*sin(7*s-.469*t))
        angle*=min(1,.27+4*s)
        angle=min(angle,1.389)
        direction=V((sin(angle),.023+.062*sin(s*5-t*.41),-cos(angle))).normalized()
        if j:p+=direction*(.164/count)
        roll=.39*sin(.57*t-s*4)+s*.71*cos(.392*t-s*8)
        u=V((cos(angle),0,sin(angle)))
        v=direction.cross(u).normalized()
        width=.0094*(1.-.27*s-.112*sin(2.64*j)*s)
        w=width*(u*cos(roll)+v*sin(roll))
        normal=.00054*(v*cos(roll)-u*sin(roll))
        row=[p-w-normal,p+w-normal,p+w+normal,p-w+normal]
        if j==count:
            row[0]+=direction*.007
            row[3]+=direction*.007
        rows.append(row)
    for j in range(count):
        m='rubber' if j in (1,11,15) else 'saffron'
        loft(g,m,rows[j:j+2],False,False)
    part(g).add('bronze',rows[-1],[(0,1,2,3)])


def thaw_lines():
    """Thin fans of refrozen overspill, bubbles and protruding secondary
    fingers at failed lap joints. Different from fluffy wind-driven rime."""
    curtains()
    rng=Random(SEED+7001)
    roots=[(-3.083,.117,.038),(-2.588,.117,.083),(-2.234,.074,.067),
           (-1.862,.183,.064),(-1.516,.078,.059),(-.518,.107,.074),(-.197,.139,.044),
           (.074,.071,.037),(.383,.095,.043),(.592,.063,.081),(1.078,.173,.049),
           (1.85,.091,.037),(2.113,.128,.065),(2.677,.099,.048),(3.13,.181,.091)]
    for j,(c,w,h) in enumerate(roots):
        n=round(w*94)+4
        rings=[]; low=[]
        for i in range(n+1):
            u=i/n*2-1
            x=c+u*w
            k=(1-.97*u*u)**.72
            tongue=h*k*(.74+.216*sin(u*7.34+j)+.26*cos(u*12.61+j*3)+.32*rng.random())
            face=k*rng.uniform(.000,.014)
            creep=k*(.011+.055*max(0,cos(10*u+j*4))**3+.027*rng.random())
            # Around the hem and spilling inward under the trough. The
            # ragged underside is softer and more translucent than the lip.
            row=[]
            for y,z in [(-.141,.017),(-.163,.009+creep),(-.169-face,.005+creep*.64),
                        (-.172-face,-.009+.016*abs(cos(u*21+j))),(-.16-face,-.71*tongue),(-.149,-tongue),
                        (-.113,-.808*tongue),(-.069,-.31*tongue),(-.057,.009)]:
                row.append(gutter_point(x,-.134+(y+.134)*min(k*1.94,1),z+rng.uniform(-.004,.003)))
            rings.append(row)
            low.append(row[5])
        loft('runback','slush' if j in (1,3,6,10,14) else 'ice',rings)
        for a in range(2+j%4):
            i=rng.randrange(2,n-1)
            x,y,z=low[i]
            m='slush' if (j+a)%4==1 else 'ice'
            w1=rng.uniform(.0041,.008)
            dz=rng.uniform(.016,.07)*(.68+1.39*(a==1 and j%3==0))
            points=[]
            for h1,scale in ((-dz,.23),(-dz*.63,.39),(.007,1.1),(.018,1.21)):
                points.append([(x+w1*scale*cos(u*tau/6)+h1*.113,y+.004+w1*scale*sin(u*tau/6),z+h1) for u in range(6)])
            loft('drip_frill',m,points)
        # Dirty snow caught on the cold upper shoulder just above the leak.
        if j in (3,5,10,13,14):
            for i in range(7):
                t=rng.uniform(-.59,.62)
                xyz=gutter_point(c+t*w,-.167,.121+rng.uniform(-.005,.014))
                r=rng.uniform(.013,.039)
                ellipsoid('chips','crust' if i%3 else 'powder',xyz,(r,r*.481,r*.536),7,3,17*i+j,.263,.253)
    # Loose snow lifted up from the joint by the prevailing crosswind.
    for j in (1,3,6,8,12,14):
        c,w,h=roots[j]
        for i in range(6):
            x=c+w*rng.uniform(-1.,.83)
            q=V(gutter_point(x,-.167,rng.uniform(.019,.04)))
            r=rng.uniform(.003,.0076)
            pipe('needles','crust' if i%2 else 'slush',q+V((.003,.003,-.006)),q+V((-1.54*r,-r*1.4,.009)),r,5,.00064)


def edge_ice(rows,x,w,phase):
    """Aerated frozen trails along the illuminated flank and small
    coalescing beads. Follow the actual growth, not a perfect cone."""
    rng=Random(int(phase*100000))
    n=len(rows[0]); k=len(rows)-1
    # Each short trail sits half buried. Several merge near the root.
    for i in range(2 if w>.026 else 1):
        col=int((.688+.161*i)*n)%n
        start=int(k*rng.uniform(.21,.63)); end=min(k,start+rng.randrange(4,10))
        pts=[V(row[col]) for row in rows[start:end+1]]
        m='slush' if (i or w>.029) else 'clear'
        sweep_wire('drain_ribs',m,pts,rng.uniform(.0011,.00224),5)
        p=pts[0]
        r=rng.uniform(.0016,.0032)
        ellipsoid('pinned_beads','clear',p,(r,r,r*1.47),6,3,phase,.084)


def curtains():
    """Scalloped skirts of ice connecting groups fed by one lip."""
    r=Random(SEED+3917)
    for j,(left,right,y,reach,dx) in enumerate((
            (-2.567,-2.42,-.331,.157,.081),(-1.85,-1.707,-.331,.195,.071),
            (-.345,-.182,-.329,.249,.128),(.964,1.109,-.312,.135,.103),
            (2.102,2.24,-.322,.166,.094))):
        rings=[]
        n=19
        for i in range(n+1):
            t=i/n
            x=left+(right-left)*t
            w=sin(t*pi)**.531+.069
            length=reach*(.873+.196*sin(16.5*t+j)+.103*cos(t*32)+r.uniform(-.08,.08))*w
            thickness=(.009+.003*sin(27*t+j)+r.uniform(-.003,.006))*w
            u=y+.006*cos(19*t+3*j)+r.uniform(-.002,.002)
            # The sheet becomes progressively thinner and fluted at its
            # hanging margin. Return before climbing the upstream side.
            ring=[]
            for a,b in ((1.,-.061),(.63,-.512),(.28,-.973),(-.04,-1),(-.43,-.735),(-.93,-.19),(-1.24,.38),(1.32,.39)):
                drop=length*max(0,-b)
                ring.append((x+dx*drop,u+a*thickness,U-drop+.034*max(0,b)))
            rings.append(list(reversed(ring)))
        loft('ice_curtains','ice',rings)


def repair_skirt():
    """Recent pointing over the closed cracks. Steel stitches are still
    partly visible in the broken grout. Ice lodged in the old form holes."""
    from region_shell_weather import SNOW_TIES
    rng=Random(SEED+1021)
    for j,(x,z,r,mode) in enumerate(weather_layout(False)[2]):
        if j in SNOW_TIES:
            factor=.62+.183*sin(4.57*j)
            ellipsoid('iced_ties','powder',(x-.004,-.001,z-.011),
                      (r*1.12,r*.599,r*factor),9,4,j*81,.253,-.128)
            ellipsoid('trap','crust',(x-.007,-.004,z-.019),
                      (r*1.249,.008,.009),7,3,j*13,.274,-.292)
        if j in (22,28):
            # Two form rods were bent close to the wall beneath the eave.
            sign=-1 if j==22 else 1
            path=[V((x+sign*u,-v,z+t)) for u,v,t in ((0,-.011,0),(.002,.031,.001),(.013,.047,.001),
                (.028,.053,-.007),(.045,.051,-.024),(.063,.047,-.029))]
            sweep_wire('bent_ties','oxide',path,.0078,9)
            pipe('broken_face','zinc',path[-2].lerp(path[-1],.88),path[-1]+V((.002*sign,0,0)),.0074,7,smooth=False)
            for i in range(4):
                a=path[0].lerp(path[1],.34+.157*i)
                pipe('tie_thread','bronze',a,a+V((0,-.002,0)),.0086,8)
            if j==28:
                ellipsoid('tie_hat','powder',path[3]+V((-.003,0,.011)),(.026,.013,.013),8,4,421,.207,-.437)
    for i,(x,z,width,angle) in enumerate(((1.296,.755,.22,.213),(1.38,.625,.206,.143),(1.459,.527,.15,.389))):
        # Steel dogs set in a ragged bead of injection mortar.
        pts=[]
        for t,d in ((-.5,.014),(-.5,-.0002),(-.487,-.006),(-.445,-.009),(.443,-.008),
                    (.485,-.006),(.5,.001),(.5,.014)):
            pts.append(V((x+t*width*cos(angle),d,z+t*width*sin(angle))))
        sweep_wire('stitch','bronze' if i==0 else 'zinc',pts,.0057,8)
        for p in (pts[1],pts[-2]):
            ellipsoid('grout_pad','split',p,(.026,.011,.018),10,4,i+p.x*3,.223,.088)
        for k in range(7):
            f=k/6
            p=pts[3].lerp(pts[4],f)
            if i==1 and k in (3,4,5):continue
            if i==0 and k in (0,1,2,3,4):continue
            ellipsoid('grout_bead','putty',p+V((0,.005,0)),(.024,.011,.0096),7,3,k*31,.267,angle)
    # Caught in sunken seams between castings. Wind scours some spans
    # almost empty, leaving a dusting visible only in the packed map.
    for z in (.785,2.186):
        for lo,hi in ((L,A),(C,I),(J,R)):
            a=lo+.009
            while a<hi-.05:
                width=min(hi-a-.006,rng.uniform(.146,.514))
                n=int(width*25)+3
                rings=[]
                h=rng.uniform(.007,.018)
                for i in range(n+1):
                    x=a+width*i/n
                    k=(.024+sin(pi*i/n))**.51*rng.uniform(.37,1.29)
                    dz=rng.uniform(-.004,.003)
                    rings.append([(x,y*k,z+dz+h*k*v) for y,v in
                                  ((.003,.81),(-.011,.469),(-.014,-.193),(-.006,-.924),(.002,-.681))])
                loft('cold_joint','powder' if rng.random()>.372 else 'crust',rings)
                a+=width+rng.uniform(.018,.172)
    # Windward islands on top of the patchy coating. These turn the
    # highlight and throw a little broken shadow back on the face.
    for i,(x,z) in enumerate(((-3.14,2.39),(-2.84,2.565),(-2.212,2.76),(-1.74,1.95),
           (-1.713,2.342),(-1.903,.848),(-.214,1.629),(-.116,.768),(.086,1.868),
           (.299,2.625),(.669,2.646),(1.394,2.735),(1.913,2.677),(2.116,1.694),
           (2.182,2.531),(2.607,2.592),(2.781,2.579),(.849,.522),(1.917,.535))):
        for j in range(3):
            radius=rng.uniform(.009,.027)
            ellipsoid('scud','powder' if j!=1 else 'crust',
                      (x+rng.uniform(-.029,.024),.00013,z+rng.uniform(-.034,.03)),
                      (radius*1.13,.0046,radius*rng.uniform(.291,.816)),6,3,j*62+x*41,.324,-.28)


def anemometer():
    """Low winter cup head on the exposed side of the snow gauge. The
    wind loads one concave cup more strongly than the convex returns."""
    g='met_bracket'
    x,y,z=-.708,.708,4.214
    sx=-.217
    post(g,'old',x,y,z-.433,z-.095,.023,12)
    for k,h in enumerate((z-.42,z-.29)):
        post(g,'zinc',sx,y,h-.022,h+.022,.034,12)
        post(g,'tin',x,y,h-.017,h+.017,.034,12)
        pipe(g,'zinc' if k else 'old',(x,y,h),(sx,y,h),.016,9)
        pipe(g,'oxide',(x,y-.025,h),(x,y-.044,h),.011,6,smooth=False)
    pipe(g,'old',(x+.052,y,z-.291),(sx-.029,y,z-.42),.009,7)
    lathe(g,'liner',x,y,[(z-.215,.033),(z-.186,.038),(z-.114,.036),(z-.087,.025)],12)
    post(g,'saffron',x,y,z-.158,z-.13,.038,12)
    post(g,'tar',x,y,z-.112,z-.041,.027,10)
    post(g,'tin',x,y,z-.071,z,.016,12)
    ellipsoid(g,'crust',(x-.029,y,z-.204),(.027,.049,.125),9,5,87,.218,-.234)
    ellipsoid(g,'powder',(x+.23,y,z-.281),(.142,.024,.017),10,4,494,.291,.046)
    # Wire relieves strain at the connector then runs down the post.
    path=[(x+.022,y-.014,z-.179),(x+.059,y-.027,z-.213),(x+.069,y-.042,z-.289),
          (x+.044,y-.043,z-.433),(x+.051,y-.041,z-.479),(x+.097,y-.038,z-.532),
          (x+.161,y-.034,z-.546),(x+.259,y-.035,z-.516),(sx-.058,y-.032,z-.445),
          (sx-.029,y-.015,z-.48),(sx-.025,y,z-.794)]
    sweep_wire('cup_signal','tar',[V(p) for p in path],.0068,7)
    post(g,'red',x+.044,y-.043,z-.432,z-.404,.0098,8)
    post(g,'old',sx,y,z-.57,z-.546,.034,9)
    rotor='cup_head'
    lathe(rotor,'tar',0,0,[(-.053,.028),(-.032,.035),(.024,.035),(.035,.021)],14)
    post(rotor,'tin',0,0,.026,.047,.019,10)
    post(rotor,'bronze',0,0,.046,.053,.013,6)
    for i in range(3):
        t=tau*i/3
        radial=V((cos(t),sin(t),0)); tangent=V((-sin(t),cos(t),0)); up=V((0,0,1))
        center=.187*radial
        pipe(rotor,'tin',radial*.018,radial*.178,.0085,8)
        pipe(rotor,'tar',radial*.087,radial*.133,.012,9)
        # Spun hemispherical aluminium with a folded lip, a painted back
        # and soot-dark interior. Each scoop opens in the same sense.
        def cup_row(h,r):
            return [center+tangent*h+r*(radial*cos(u*tau/14)-up*sin(u*tau/14)) for u in range(14)]
        loft(rotor,('old','red','enamel')[i],[cup_row(h,r) for h,r in
             ((-.058,.009),(-.051,.032),(-.033,.052),(-.009,.065),(.008,.066))],True,False)
        loft(rotor,'tin',[cup_row(h,r) for h,r in ((.006,.067),(.013,.069),(.013,.061))],True,False)
        loft(rotor,'tar',[cup_row(h,r) for h,r in
             ((.013,.061),(-.007,.059),(-.032,.047),(-.05,.017),(-.052,.001))],True,False)
        pipe(rotor,'old',center-tangent*.058,center-tangent*.051,.012,8)
    head=parts.pop((rotor,0)).commit(rotor,0)
    head.location=(x,y,z)
    phase=.19
    for f in range(0,122):
        head.rotation_euler.z=phase
        head.keyframe_insert(data_path='rotation_euler',index=2,frame=f)
        pressure=sum(v*exp(-((f-t-3.2)/8.17)**2) for v,t in zip((.096,.152,.099),B.GUSTS))
        phase-=.123+.018*sin(.209*f)+.011*cos(.117*f)+pressure
    ac=head.animation_data.action
    ac.name=P+'iced_cups'
    for fc in ac.fcurves:
        for point in fc.keyframe_points:point.interpolation='LINEAR'


def surface_trim():
    """Broken stratified edge of an older packed slab under new powder."""
    channel_details()
    m=mats['roof_snow']
    s=Surface(m);p=s.p
    add,mul=s.plus,s.mul
    base=craft._source(s.nt,p.inputs['Base Color'])
    # Falling snow obscures the old layer on top. The fractured edge
    # shows alternate density and a few narrow seams of grit.
    core=s.noise((5.,8.,14.),4.)
    ripple=s.noise((6.13,12.33,68.92),3.36)
    lens=add(add(s.z,mul(core,.063)),mul(ripple,.022))
    slab=mul(s.edge(lens,3.455,3.316),s.edge(s.y,.01,-.256))
    fine=s.noise(94.,2.34)
    strata=mul(s.edge(ripple,.497,.764),slab)
    frost=s.mix(base,(.377,.437,.476),mul(strata,.874))
    dirty=mul(s.edge(add(core,mul(fine,.241)),.615,.845),s.edge(lens,3.434,3.211))
    s.link(s.mix(frost,(.165,.172,.173),dirty),p.inputs['Base Color'])
    bump=s.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.721
    bump.inputs['Distance'].default_value=.014
    s.link(add(mul(ripple,.561),add(mul(core,.39),mul(fine,.194))),bump.inputs['Height'])
    s.link(craft._source(s.nt,p.inputs['Normal']),bump.inputs['Normal'])
    s.link(bump.outputs[0],p.inputs['Normal'])


def cornice(rim):
    """Freeze fragments grow out of actual rim vertices. They are
    concentrated near the collapse and the leeward shelf."""
    r=Random(SEED+9228)
    for j,(x,w) in enumerate(((-3.489,.18),(-3.062,.093),(-2.487,.173),(-1.712,.185),
                    (-1.362,.086),(-.431,.197),(.227,.078),(.799,.157),(1.36,.149),
                    (2.176,.141),(2.742,.133),(3.285,.146))):
        for i in range(6):
            u=x+r.uniform(-w,w)
            pt=min(rim[r.choice((2,4,7,8,9))],key=lambda p:abs(p[0]-u))
            a=r.uniform(.027,.099)
            h=a*r.uniform(.182,.476)
            m='powder' if i%3 else 'crust'
            ellipsoid('crumbled',m,(pt[0],min(-.154,max(-.388,pt[1]+.008)),pt[2]),
                      (a,.022,h),7,4,i*67+j,.179,r.uniform(-.19,.22),True)
    # Spalled off and snagged against the flashing or lying in the channel.
    for j,(x,z) in enumerate(((-3.149,3.194),(-2.737,3.203),(-2.62,3.232),
                                (-.474,3.223),(1.582,3.202),(1.779,3.22),(2.312,3.211))):
        ellipsoid('frozen_clods','crust' if j%2 else 'powder',(x,-.338,z),
                  (r.uniform(.084,.181),.061,r.uniform(.034,.054)),16,7,12*j,.154,.092,True)


def channel_details():
    """Remains of red-lead primer; short, scraped lines running out from
    each washer as the two failed seams work under the weight of ice."""
    r=Random(SEED+4162)
    for j,(x,w) in enumerate(((-.056,.227),(2.593,.302))):
        for d in (-1,1):
            for h in (.019,.088):
                u=x+d*w*.38
                # Dished, mismatched washers behind the head.
                pipe('backup','bronze' if j==0 else 'tin',(u,-.419,U+h),(u,-.4228,U+h),.0147,13)
                pipe('rust_wheel','oxide',(u,-.4228,U+h),(u,-.4241,U+h),.0111,11)
                for k in range(3):
                    dx=r.uniform(-.009,.009)
                    length=r.uniform(.009,.051) if h>.04 else r.uniform(.009,.016)
                    a=V((u+dx,-.4223,U+h-.009))
                    b=V((u+dx+r.uniform(-.005,.004),-.42227,a.z-length))
                    pipe('ferric_loss','oxide' if k!=2 else 'bronze',a,b,r.uniform(.0012,.0024),5,.00031)
        for k in range(8):
            z=U+r.uniform(.013,.103)
            u=x+r.uniform(-.31,.09)*w
            end=u+w*r.uniform(.062,.275)
            span('gouge','zinc' if k%3==0 else 'old',(u,-.42213,z),(end,-.42229,z+r.uniform(-.019,.014)),.00104,.00154)
        # Layered old mastic squeezed from the top lip of the plate.
        n=19; points=[]
        for i in range(n):
            t=w*(i/(n-1)-.5)
            points.append(V((x+t,-.4167+r.uniform(-.001,.0016),U+.109-t*.038+r.uniform(-.0013,.0028))))
        sweep_wire('mastic','tar',points,.0044,6)


def build():
    global parts,collection,mats
    parts={}; mats={}
    collection=bpy.data.collections.new('SHELL')
    bpy.context.scene.collection.children.link(collection)
    palette()
    shell()
    foot_snow()
    chipped_anchors()
    interior()
    roof_equipment()
    snow()
    icicles()
    loose_flashing()
    deicer()
    surface_trim()
    anemometer()
    repair_skirt()
    thaw_lines()
    for (g,b),batch in parts.items():
        batch.commit(g,b)
    parts.clear()
