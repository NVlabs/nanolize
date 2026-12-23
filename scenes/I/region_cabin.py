"""Eagle I • pressure shell lining and controls below the FDAIs.
LM coordinates, metres. Local panels face -Y, +X to the reader's right.
The two windows, upper panel, DSKY and flying controls are separate inserts.
"""
from math import sin, cos, pi, tau, sqrt, exp, atan2
from mathutils import Vector, Matrix
from types import SimpleNamespace
import bpy
import random
import base
import shared as sh

SEED = 90420
HINGES = (-.088, .088)
RETAINERS = 12
DETENT = ((-3,0.),(-1,.156),(0,.658),(1,.626),(2,.637))
LACING = 3                       # per loom
LOOM_SWING = .188                # bend at the peak, radians about the tie chord
LOOM_SEGMENTS = 12
LOOM_SIDES = 22
LEAVES = 3
ROOF_CREASES = 2
SHELF_TILT = -.487                # rotation of fold-down leaf around LM X
SHELF_WIDTH = .219
SHELF_DEPTH = .159
P3_BOTTOM = -.086
CLIPS = (.054,.171,.286,.427,.574)
LACQUER_NICKS = 6
YFACE = (pi/2, 0, 0)
XAXIS = (0, pi/2, 0)
V = Vector


# Panel coordinates estimated on LM-6 (LOOK 28) and the flown lamp photo (26).
PANEL3_SWITCHES = (
    (-.352,.043,'PWR',1),(-.316,.043,'TEST',0),(-.278,.043,'RADAR',0),
    (-.217,.001,'SLEW RATE',1),(-.217,-.039,'SLEW',0),
    (-.086,.060,'GUID CONT',1),(-.034,.060,'PITCH',1),(.018,.060,'YAW',1),
    (-.086,-.0006,'ROLL',1),(-.034,-.0006,'PITCH',1),(.018,-.0006,'YAW',1),
    (-.084,-.052,'PGNS',1),(-.034,-.052,'AGS',0),(.018,-.052,'IMU CAGE',0),
    (.153,.045,'REG 1',1),(.197,.045,'REG 2',1),(.186,-.031,'AUTO',1),(.344,-.013,'PWR',0))
PANEL3_KNOBS = (
    (-.315,-.041,-.35,.95),(-.225,.051,0.,1.),(-.154,-.039,.44,1.12),
    (.083,-.043,-.47,1.05),(.269,.037,-.12,.93),(.27,-.046,.93,.92))


def part(name):
    return bpy.data.objects['CABIN_C.'+name]


def original(name):
    return bpy.data.materials['CABIN_C.'+name]


def finish_materials(k):
    m = SimpleNamespace()
    m.panel = original('Enamel')
    m.frame = original('Frame')
    m.black = original('Black')
    m.toggle = original('Toggle')
    m.liner = original('Liner')
    m.fast = original('Fastener')
    m.ink = original('Legend')
    m.ink.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=sh._rgba('E0E4D7')
    for name, value in [('Legend', .068),('Contact',0.),('Stop',0.)]:
        mat = original(name)
        p = mat.node_tree.nodes['Principled BSDF']
        p.inputs['Emission Strength'].default_value = value
        mat.name = 'CABIN_EMIT_'+name
    m.dark = k.mat('Shadow baffle','232629',.12,.68,noise=110,bump=.00007)
    m.mask = k.mat('Flocked well','2D302F',.09,.69,noise=440,bump=.00012)
    m.matt = k.mat('Black epoxy','212323',.03,.47,noise=220,bump=.000063)
    m.alloy = k.mat('Satin Al','949993',.65,.4,noise=315,bump=.000041)
    m.fresh = k.mat('Bright fastener',sh.DURAL,.8,.245,noise=391,bump=.000029)
    m.dull = k.mat('Cadmium','757774',.62,.47,noise=72,bump=.00005)
    m.bronze = k.mat('Pin','A88C61',.7,.38,noise=345,bump=.000021)
    m.seal = k.mat('Grommet','221F1D',.01,.49,noise=167,bump=.000049)
    m.red = k.mat('Silicone','8A472E',.06,.44,noise=400,bump=.000043)
    m.cord = k.mat('Waxed lacing','A59C80',.03,.64,noise=740,bump=.000081)
    m.braid = k.mat('Braided loom','393A36',.16,.57,noise=865,bump=.000151)
    m.tape = k.mat('Binding','81735C',.06,.39,noise=333,bump=.000132)
    m.yellow = k.mat('Safety lacquer','B98901',.04,.38,noise=396,bump=.000057)
    m.type = k.mat('Print','B7B8AA',.04,.56,noise=260,bump=.000032)
    return m


def pressure_return(k, root, m):
    """Keep the back of the knee housings below the lower sight tangent.
    No slab crossing behind glass even on the oblique through the 60 mark.
    """
    B = k.box
    deck = base.LM_FLOOR_Z
    p = V(base.SWITCH_BOX)
    # Fold the upper rear corners inward. Keep the mount points fixed.
    for o in root.children:
        label = o.name.split('.')[1]
        if label == 'Knee panel':
            o.data = o.data.copy()
            for v in o.data.vertices:
                x,y,z = o.location + v.co
                if v.co.z>0:
                    v.co.y = max(v.co.y, -1.678+(z-4.74-.648*(abs(x)-.48))/1.94-o.location.y)
        elif label == 'Gusset':
            o.scale.x = .114
            o.scale.z = .535
            o.location.z = 4.901
            o.location.x *= 1.176
            k._bevel(o,.0024)
        elif label == 'Head liner':
            o.scale.y = .98
        elif label == 'Wall behind fascia':
            o.scale.x = .89
            o.scale.z = .566
            o.location.z = 5.104
        elif label == 'Trim':
            o.scale.z = .411
        elif label == 'Mask':
            o.data.materials[0] = m.mask
            # Join g on the rear bridge and roof. Keep the return channel clear.
            for v in o.data.vertices:
                if abs(v.co.z-5.547)<.0001:v.co.y=-2.114
            # Return behind the oblique rim. A nonplanar quad made a black
            # needle through the window casting on the approach to West.
            if len(o.data.vertices)==4 and abs(o.data.vertices[0].co.z-5.28)<.0001:
                a,b,d,g=[v.co.copy() for v in o.data.vertices]
                sign=1 if a.x>0 else -1
                i=V((.399*sign,-2.106,5.315))
                j=V((.398*sign,-1.714,4.704))
                o.data=k._geo('Inner reveal',[a,b,d,g,i,j],[(0,1,5,4),(4,5,2),(2,3,4),(0,4,3),(5,1,2)],m.mask,False)
            solid = o.modifiers.new('CABIN_Trim depth','SOLIDIFY')
            solid.thickness = .003
            solid.offset = 0.
    B('Pan',(0,-1.845,3.82),(2.15,.066,.641),m.dark,root,bevel=.015)
    B('Deck return',(0,-1.804,deck-.034),(2.25,.235,.064),m.dark,root,bevel=.008)
    B('Recess',(0,-1.998,4.81),(.766,.012,.315),m.dark,root,bevel=.005)
    # This narrow strip seals the joint between the top and bottom plates.
    # Taking it further into the well obstructs the last few degrees of S5.
    B('Uphill seam',(0,-1.972,4.813),(.762,.017,.043),m.dark,root,bevel=.0015)
    B('Instrument bucket',(0,-2.022,4.290),(.548,.027,.785),m.mask,root,bevel=.012)
    B('Hatch reveal',(0,-1.80,4.372),(.807,.023,.045),m.dark,root,bevel=.004)
    B('Dust guard',(0,-1.84,4.338),(.478,.053,.026),m.mask,root,bevel=.006)

    B('Aft liner',(0,-.692,4.57),(2.27,.051,2.073),m.dark,root,bevel=.018)
    B('Aft deck',(0,-.765,deck-.04),(2.246,.2,.065),m.dark,root,bevel=.007)
    for s in (-1,1):
        B('Foot well',(s*1.103,-1.173,4.107),(.074,.982,1.173),m.dark,root,bevel=.012)
        B('Upper well',(s*1.117,-1.113,5.083),(.046,.91,1.075),m.frame,root,bevel=.01)
        B('Inner sill',(s*.572,p.y-.010,p.z-.105),(.309,.036,.307),m.dark,root,bevel=.009)
        B('Outer sill',(s*.956,p.y+.044,p.z-.105),(.19,.042,.304),m.dark,root,bevel=.008)
        B('Cantrail',(s*1.094,-1.713,4.094),(.054,.194,.977),m.dark,root,bevel=.011)
        B('Coaming return',(s*.271,-1.853,4.613),(.216,.025,.079),m.mask,root,bevel=.004)
        B('Splice plate',(s*.378,-1.863,4.589),(.048,.024,.121),m.mask,root,bevel=.006)
        B('Rail',(s*.445,-1.785,4.235),(.051,.089,.224),m.mask,root,bevel=.01)
        B('Coaming',(s*.285,-1.831,4.485),(.237,.036,.28),m.mask,root,bevel=.007)
        # Return the lower and outer edges of the shared pressure mask.
        a,b,c=[V((s*x,y+.013,z)) for x,y,z in base.LM_WINDOW]
        d,e,f,g=[V((s*x,y,z)) for x,y,z in
                 ((.399,-1.82,4.388),(1.15,-1.762,4.467),(1.14,-1.54,5.538),(.369,-2.114,5.547))]
        for name, verts in (
                ('Sill fold',[d,e,V((s*1.15,-1.69,3.64)),V((s*.399,-1.801,3.64))]),
                ('Side fold',[e,f,V((s*1.13,-1.36,5.56)),V((s*1.13,-1.39,4.106))]),
                ('Roof fold',[f,g,V((s*.352,-1.76,5.59)),V((s*1.14,-1.50,5.56))]),
                ('Bridge fold',[g,d,V((s*.366,-1.878,4.358)),V((s*.375,-2.116,5.55))])):
            k.mesh(name,verts,[(0,1,2),(0,2,3)],m.dark,root)
    B('Recess behind stop',p+V((0,.030,-.043)),(.283,.05,.221),m.dark,root,bevel=.007)


def response(key, rate=1., amplitude=1., arc=None):
    """A little preload during powered flight, damped response on change of thrust."""
    key.slider_min = -1.5
    key.slider_max = 1.5
    if arc is not None:arc.slider_max=2.25
    for f in range(-3,851,1 if arc is not None else 2):
        v = (.081 if f<base.THROTTLE else .035)*(sin(f*rate*.82)+.49*sin(f*rate*1.23+.9))
        for cue,amount in ((base.THROTTLE,1.),(base.P64,.26),(base.P66,.49),(542,.25),(base.TWENTY,.12)):
            t = f-cue
            if 0<=t<45: v += 1.38*amount*exp(-t/8.7)*sin(t*.607*rate)
        key.value = amplitude*v
        key.keyframe_insert(data_path='value',frame=f)
        if arc is not None:
            arc.value=key.value**2
            arc.keyframe_insert(data_path='value',frame=f)
    base.clock(key.id_data)


def flyleaf(k,paper,mat):
    """The lower sheet extends a few mm below the stack and catches the
    edge of the flood on S5. Ease a second, smaller curl onto that hem.
    """
    paper.modifiers.clear()
    paper.location.z+=.00495
    verts=[]; faces=[];weights=[]
    nx,nz=22,12
    for j in range(nz+1):
        for i in range(nx+1):
            u=i/nx
            v=(j/nz)**2
            w=max(0,1-v*8.)**2
            tip=max(0.,1-(1-u)*7.-v*15.)
            rise=.00069*sin(17*u+.64)+.00069
            # The greater deflection is below the edge of the clamping plate.
            curl=(-.00084+.00047*cos(10*u))*w-.0022*tip**2
            pt=((u-.5)*.121-tip**2*.0021, curl,
                (v-.5)*.13+w*rise+tip**2*.00115)
            q=len(verts)
            verts.append(pt);weights.append((.35+.65*u)*w)
            if i*j:faces.append((q-nx-2,q-nx-1,q,q-1))
    paper.data=k._geo('Lower leaf',verts,faces,mat,True)
    stock=paper.modifiers.new('CABIN_Buff stock','SOLIDIFY')
    stock.thickness=.00046
    stock.offset=1
    paper.shape_key_add(name='Basis')
    free=paper.shape_key_add(name='CABIN_Hem')
    free.id_data.name='CABIN_Underleaf'
    for v,w in zip(free.data,weights):
        v.co.y-=w*.00108
        v.co.z+=w*.00021
    response(free,1.18)


def checklist(k,root,m):
    card = part('Cue card')
    papers = sorted([o for o in card.children if '.Paper' in o.name],key=lambda o:o.location.y)
    assert len(papers)==LEAVES
    k.box('Card back',(0,.005,.0075),(.132,.003,.143),m.frame,card,bevel=.0014)
    k.box('Hanger',(0,.006,.091),(.055,.01,.087),m.alloy,card,bevel=.003)
    k.box('Hanger support',(0,.016,.094),(.05,.022,.018),m.dull,card,bevel=.0023)
    for x in (-.017,.017):
        k._obj('Hanger screw',slotted(k,m.alloy,m.seal,10,.00326),
               (x,.00089,.108),YFACE,card)
    for i,x in enumerate((-.041,.041)):
        k.cyl('Hinge ferrule',(x,.001,.075),.0039,.027,m.bronze,card,XAXIS,n=16)
    buff=k.mat('Buff stock','A79C81',.01,.83,noise=747,bump=.000049)
    papers[1].data.materials[0]=buff
    papers[1].location.z+=.0026
    flyleaf(k,papers[2],buff)
    # Rules fall between lines of type. The bottom quarter can flex freely.
    for i,o in enumerate(controls(card,'Rule')):
        o.location.z=.0456-i*.0108 if i<8 else (-.04,-.044)[i-8]
    # Replace the foremost sheet with a soft turned corner. The top and print stay registered.
    leaf = papers[0]
    leaf.modifiers.clear()
    verts, quads, weights = [],[],[]
    nx,nz=20,20
    for j in range(nz+1):
        for i in range(nx+1):
            u,v=i/nx,j/nz
            fold = max(0,1-((1-u)*4.7+v*4.5))
            t = max(0,1-v*6.46)
            verts.append(((u-.5)*.121-.0033*fold*fold,
                          -.0095*fold**2-.00053*t*t*(1.8+sin(7*u)),
                          (v-.5)*.13+.0038*fold*fold))
            weights.append((.4+.6*u)*t*t)
            q = j*(nx+1)+i
            if i and j: quads.append((q-nx-2,q-nx-1,q,q-1))
    leaf.data = k._geo('Folded paper',verts,quads,k.mat('Cotton paper','C7BFA8',0,.82,noise=615,bump=.000038),True)
    thick=leaf.modifiers.new('CABIN_Card stock','SOLIDIFY')
    thick.thickness=.00041
    thick.offset=1
    leaf.shape_key_add(name='Basis')
    flutter=leaf.shape_key_add(name='CABIN_Free corner')
    flutter.id_data.name='CABIN_Card response'
    for pt,w in zip(flutter.data,weights):
        pt.co.y -= w*.00185
    response(flutter,1.3)
    for i,o in enumerate([o for o in card.children if '.Tape' in o.name]):
        o.scale.z=(.93,1.14)[i]
        o.rotation_euler.y+=(.035,.024)[i]
        k._bevel(o,.00021)


def profile(k,p,name,mat,loc,rows,n=24,rot=(0,0,0),smooth=True):
    """Turn a profile on Z. Each row is (distance along axis, radius)."""
    v=[(r*cos(i*tau/n),r*sin(i*tau/n),h) for h,r in rows for i in range(n)]
    faces=[]
    for j in range(len(rows)-1):
        for i in range(n):
            a,b=j*n+i,j*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
    faces.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
    ob=k.mesh(name,v,faces,mat,p,smooth)
    ob.data.polygons[-1].use_smooth=ob.data.polygons[-2].use_smooth=False
    ob.location=loc
    ob.rotation_euler=rot
    return ob


def handhold(k,root,m):
    # Chipped handle just outboard of the unused LMP grip, below the sill.
    h=k.empty('Release',(-base.ACA_POS[0]-.109,base.ACA_POS[1]-.008,base.ACA_POS[2]-.112),(.09,.052,.03),root)
    k.box('Locking foot',(0,0,-.043),(.063,.077,.071),m.frame,h,bevel=.005)
    stand=controls(root,'Stand')[0]
    k.box('Foot flange',(-.082,-.008,-.058),(.028,.077,.069),m.frame,stand,bevel=.003)
    for z in (-.078,-.038):
        k.cyl('Flange boss',(-.081,.033,z),.006,.008,m.dull,stand,YFACE,n=6,bevel=.00072)
        k.cyl('End',(-.081,.037,z),.00369,.002,m.alloy,stand,YFACE,n=16,bevel=.00052)
    for o in stand.children_recursive:
        if o.name.split('.')[1] in ('Head','Grip','Lower','Controller','Pleat') and o.modifiers:
            o.modifiers[0].segments=4
    k.cyl('Pivot',(0,0,-.012),.018,.045,m.alloy,h,XAXIS,n=24,bevel=.002)
    k.cyl('Pivot cap',(.0235,0,-.012),.008,.007,m.bronze,h,XAXIS,n=6,bevel=.0006)
    profile(k,h,'Ferrule',m.dull,(0,0,0),[(-.009,.014),(.003,.014),(.004,.011),(.024,.011)],n=8,smooth=False)
    rows=[(.018,.014),(.019,.015),(.021,.015),(.024,.0129),(.027,.012),(.138,.0115)]
    rows+=[(.138+.0115*sin(i*pi/16),.0115*cos(i*pi/16)) for i in range(1,8)]
    profile(k,h,'Painted handle',m.yellow,(0,0,0),rows,n=32)
    rng=random.Random(SEED)
    for j in range(LACQUER_NICKS):
        hgt=rng.uniform(.057,.087) if j<5 else .117
        a=.91+rng.random()*.72
        v=[]
        for i in range(11):
            t=tau*i/11
            z=hgt+(.0009+.0017*rng.random())*sin(t)
            r=.012-(z-.027)*.004505+.00013
            b=a+(.039+.13*rng.random())*cos(t)
            v.append((cos(b)*r,sin(b)*r,z))
        k.mesh('Lacquer nick',v,[tuple(range(len(v)))],m.alloy,h)


def barrel(k,p,m,x):
    """Two rolled leaves pinned at a shared axis. Small signs of folding
    along the central knuckle and screwdriver scars on the mounting ear.
    """
    s=1 if x>0 else -1
    for j in (-1,0,1):
        xx=x+j*.00802
        k.box('Hinge leaf',(xx,-.0047 if j else .009,-.0024),(.0074,.0144 if j else .022,.00469),m.alloy,p,bevel=.00064)
        knuckle=m.dull if j else m.bronze
        profile(k,p,'Knuckle',knuckle,(xx,0,0),
                [(-.00385,.00409),(-.0036,.00458),(-.00341,.00466),
                 (.00323,.00466),(.00367,.00451),(.00385,.00413)],n=28,rot=XAXIS)
        if j:
            k.cyl('Shim',(x+j*.004,0,0),.00402,.00036,m.dark,p,XAXIS,n=22)
    k.cyl('Axle',(x,0,0),.00215,.0285,m.fresh,p,XAXIS,n=20)
    k.cyl('End washer',(x-s*.01225,0,0),.00378,.00091,m.bronze,p,XAXIS,n=18,bevel=.00018)
    k.cyl('Rolled head',(x-s*.01304,0,0),.00296,.00111,m.alloy,p,XAXIS,n=18,bevel=.00037)
    k.cyl('Swage',(x-s*.0136,0,0),.00111,.00024,m.mask,p,XAXIS,n=16)
    k.cyl('Thrust washer',(x+s*.0123,0,0),.00398,.00086,m.dark,p,XAXIS,n=20,bevel=.00022)
    k.cyl('Pin nut',(x+s*.01384,0,0),.00348,.00255,m.alloy,p,(.31*s,pi/2,0),n=6,bevel=.00036)
    k.cyl('Stud',(x+s*.01531,0,0),.00203,.00087,m.bronze,p,XAXIS,n=12,bevel=.00021)
    mount=k.box('Flange',(x,-.007,.003),(.025,.007,.0144),m.dull,p,(.25,0,0),.00103)
    for j in (-1,1):
        loc=(j*.0079,0,.00737)
        k.cyl('Mount cup',loc,.00305,.00069,m.mask,mount,n=22)
        k._obj('Leaf screw',slotted(k,m.alloy,m.seal,10,.00277),loc,(0,0,s*(.41+1.4*j)),mount)
    # A handful of narrow arcs, confined to the swept part of the barrel.
    rng=random.Random(SEED+53*s)
    for j in range(9 if x>0 else 4):
        xx=rng.uniform(-.00307,.00275)
        a=rng.uniform(-.79,-.05)
        t=rng.uniform(.32,1.45)
        w=rng.uniform(.000065,.00031)
        verts=[];faces=[]
        for i in range(13):
            f=i/12
            b=a+f*t
            mid=x+xx+.000033*sin(26*b)
            verts.extend([(mid+u*w*sin(pi*f),.004669*sin(b),.004669*cos(b)) for u in (-1,1)])
            if i:faces.append((i*2-2,i*2-1,i*2+1,i*2))
        k.mesh('Hinge wear',verts,faces,m.fresh if j%3 and x>0 else m.alloy,p,True)
    # Small mounting pad riveted to the moving tray at each hinge.
    k.box('Tray bracket',(x,.0087,-.00092),(.015,.0063,.0019),m.dull,p,bevel=.00058)
    for u in (-.00468,.00468):
        k.cyl('Peened rivet',(x+u,.0087,.00024),.0018,.00068,m.alloy,p,n=18,bevel=.00024)


def tray(k,p,m):
    """Edge scallops and small locking compound dabs as seen on LOOK 28.
    The turned bead is continuous around each rivet ear.
    """
    alloy=k.mat('Tray aluminium','A3A49C',.41,.47,noise=230,bump=.000065)
    lacquer=k.mat('Seal paint','813C28',.07,.34,noise=431,bump=.000048)
    x=SHELF_WIDTH*.5
    y0=.009
    y1=y0+SHELF_DEPTH
    mounts=[];rim=[]
    def arc(cx,cy,r,start,end,count):
        for i in range(count+1):
            a=start+(end-start)*i/count
            rim.append((cx+r*cos(a),cy+r*sin(a)))
    def ear(cx,cy,a):
        mounts.append((cx,cy))
        arc(cx,cy,.00605,a-1.09,a+1.09,10)
    for u in (-.0625,-.021,.021,.0625):ear(u,.01012,-pi/2)
    arc(x-.008,y0+.008,.008,-pi/2,0,7)
    for y in [.027,.066,.108,.148]:ear(x-.0028,y,0.)
    arc(x-.012,y1-.012,.012,0,pi/2,8)
    arc(-x+.012,y1-.012,.012,pi/2,pi,8)
    for y in [.148,.108,.066,.027]:ear(-x+.0028,y,pi)
    arc(-x+.008,y0+.008,.008,pi,1.5*pi,7)
    n=len(rim)
    verts=[(u,v,z) for z in (-.00631,-.00009) for u,v in rim]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces+=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    k.mesh('Tray',verts,faces,alloy,p,bevel=.00068)
    rng=random.Random(SEED+44)
    assert len(mounts)==RETAINERS
    for j,(x,y) in enumerate(mounts):
        k.cyl('Rivet seat',(x,y,.00004),.00288,.0005,m.mask,p,n=20)
        mat=m.dull if j%4 else m.alloy
        k._obj('Retaining screw',slotted(k,mat,m.seal,9,.00258),(x,y,.00029),
               (0,0,rng.uniform(-pi,pi)),p)
        if j not in (1,8,11):
            # Oxblood dabs on selected fixing heads. A little metal shows through.
            v=[];f=[]
            dx=rng.uniform(-.00044,.00036)
            dy=rng.uniform(-.00039,.00043)
            for i in range(17):
                a=tau*i/17
                r=rng.uniform(.00206,.00257)
                for u,z in [(1,.00051),(.79,.00119),(.425,.00144)]:
                    v.append((x+dx+r*u*cos(a),y+dy+r*u*sin(a),z+rng.uniform(-.000048,.000048)))
                a=i*3;b=(a+3)%51
                f.extend([(a,b,b+1,a+1),(a+1,b+1,b+2,a+2)])
            f.append(tuple(range(2,51,3)))
            k.mesh('Witness lacquer',v,f,lacquer,p,True)


def shelf(k,root,m):
    import region_cabin_card as index
    axis=base.guide_pt((0,.004,-.117))
    p=k.empty('Reference card',axis,(SHELF_TILT,0,0),root)
    for x in HINGES: barrel(k,p,m,x)
    w,d=SHELF_WIDTH,SHELF_DEPTH
    tray(k,p,m)
    k.box('Black card',(0,.00977+d*.5,.00013),(w-.012,d-.01054,.00255),index.print_transfer(k),p,bevel=.00111)
    for s in [-1,1]:
        k.box('Rolled lip',(s*(.5*w-.003),.091,-.008),(.005,.143,.011),m.dull,p,bevel=.0015)
    for x in (-.049,0,.049):
        k.box('Divider',(x,.089,.00144),(.00048,.141,.00008),m.type,p)
    for i,tag in enumerate(('VERBS','NOUNS','ALARMS','OPTIONS')):
        x=.0735-i*.049
        k.text('Index',tag,(x,.022,.00148),.00265,m.type,p,(0,0,pi))


def path(nodes,sub=6):
    a=[V(v) for v in nodes]
    a=[a[0].lerp(a[1],-1)]+a+[a[-1].lerp(a[-2],-1)]
    out=[]
    for p,q,r,s in zip(a,a[1:],a[2:],a[3:]):
        for i in range(sub):
            u=i/sub
            out.append(q+(r-p)*(.5*u)+(p-2.5*q+2*r-.5*s)*u*u+(-.5*p+1.5*q-1.5*r+.5*s)*u*u*u)
    return out+[a[-2]]


def braid_material(mat):
    """Alternating over and under strands and a finer thread in the braid.
    One small periodic height map, authored here in cable UV coordinates."""
    import numpy as np
    r=256
    y,x=np.mgrid[:r,:r].astype(np.float32)/r
    a=(x+y)*3
    b=(x-y)*3
    cross=(np.floor(a)+np.floor(b))%4 < 2
    major=np.where(cross,a,b)
    minor=np.where(cross,b,a)
    height=(.28+.565*np.sin(np.pi*(major%1))**.6+
            .038*np.cos(tau*major*5+.07*np.cos(minor*tau))-.062*np.cos(minor*pi))
    rgba=np.ones((r,r,4),dtype=np.float32)
    rgba[:,:,:3]=height[:,:,None]
    im=bpy.data.images.new('CABIN_Braid',width=r,height=r,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    t=mat.node_tree
    bs=t.nodes['Principled BSDF']
    image=t.nodes.new('ShaderNodeTexImage')
    image.image=im
    image.location=(-940,-1050)
    link=t.links.new
    bump=t.nodes.new('ShaderNodeBump')
    bump.location=(-461,-846)
    bump.inputs['Distance'].default_value=.00044
    bump.inputs['Strength'].default_value=.64
    link(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    link(image.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    ramp=t.nodes.new('ShaderNodeValToRGB')
    ramp.location=(-352,-1033)
    ramp.color_ramp.elements[0].color=sh._rgba('1F2324')
    ramp.color_ramp.elements[1].color=sh._rgba('525957')
    link(image.outputs[0],ramp.inputs[0])
    link(ramp.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Sheen Weight'].default_value=.118


def collar(k,root,m,p,direction,side):
    """Cast gland with swivel nut and a ring of flex relief."""
    along=direction.normalized()
    front=p+along*.018
    angle=along.to_track_quat('Z','Y').to_euler()
    k.cyl('Socket',p+.0034*along,.01483,.00898,m.dull,root,angle,n=6,bevel=.00076)
    k.cyl('Seat',p+.00532*along,.01271,.00273,m.mask,root,angle,n=24)
    k.cyl('Lug',p+.00789*along,.01192,.0029,m.bronze,root,angle,n=24,bevel=.00048)
    k.rod('Strain relief',p+.0083*along,front,.0114,m.seal,root,22,r2=.0087)
    for i in range(3):
        v=front-along*(.00093+i*.00266)
        k.cyl('Boot ring',v,.00946+.0007*i,.00144,m.mask,root,angle,n=24,bevel=.00039)
    # The gland sits against the padded recess.
    k.box('Socket plate',p+V((side*.002,-.0023,0)),(.036,.016,.043),m.frame,root,bevel=.002)
    k.cyl('Washer',p+V((0,.0063,0)),.01545,.00165,m.matt,root,YFACE,n=24,bevel=.00047)
    for s in [-1,1]:
        k._obj('Gland screw',slotted(k,m.dull,m.seal,9,.0022),p+V((.013*side,.00581,.016*s)),
               (-pi/2,.45+1.2*s,0),root)


def lace(k,root,m,pt,u,v,w,index):
    """Waxed lacing cord, wound three times and knotted on the crew side."""
    start=atan2(v.y,u.y)+.47*index
    points=[]
    for i in range(57):
        t=i/56
        a=start+tau*3*t
        axis=u*cos(a)+v*sin(a)
        points.append(pt+(.00828+.000078*sin(a*3))*axis+(.00315*(t-.5))*w)
    k.tube('Cotton tie',points,.000571,m.cord,root,res=0)
    q=points[-1]
    k.ball('Knot',(points[0]+q)*.5,.00151,m.cord,root,scale=(1,.91,1.17),n=10)
    norm=(q-pt).normalized()
    tangent=w.cross(norm).normalized()
    k.tube('Tie tail',[q,q+w*.0005+tangent*.0013,q+w*.001+tangent*.0024-.00048*norm],.00048,m.cord,root)


def binding(k,root,m,name,frames,start,end,radius,mat):
    n=24
    verts=[];faces=[]
    for j,(pt,u,v,w) in enumerate(frames[start:end+1]):
        for i in range(n):
            a=tau*i/n
            taper=radius+sin(j*.93+cos(a*2))*.00014
            verts.append(pt+taper*(u*cos(a)+v*sin(a))+w*sin(2*a+j*.3)*.00048)
            if j:
                x=j*n+i
                y=j*n+(i+1)%n
                faces.append((x-n,y-n,y,x))
    wrap=k.mesh(name,verts,faces,mat,root,True)
    solid=wrap.modifiers.new('CABIN_Band stock','SOLIDIFY')
    solid.thickness=.00061
    solid.offset=-.78


def cable_pulse(ob,frames,sub,n):
    """Swing the service loop about the chord between the two fixed ties.
    Solve both extremes for the same arc length at build time, then store
    the odd and even parts of the bend as two ordinary shape keys.
    """
    a,b=sub,4*sub
    start=frames[a][0]
    axis=(frames[b][0]-start).normalized()
    original=[pt-start for pt,u,v,w in frames]
    axial=[axis*axis.dot(v) for v in original]
    def travel(q):return sum((q[i+1]-q[i]).length for i in range(a,b))
    base_length=travel(original)
    def release(angle):
        d=[];f=[]
        for i in range(len(original)):
            # Ease the angle to zero a few mm before each cotton binding.
            t=max(0.,min(1.,(min(i-a,b-i)-1)/(sub*.53)))
            wt=t*t*(3.-2.*t)
            d.append(Matrix.Rotation(angle*wt,3,axis)@(original[i]-axial[i]))
            f.append(wt)
        lo,hi=.91,1.09
        for _ in range(18):
            scale=.5*(lo+hi)
            q=[x+r*(1+(scale-1)*wt) for x,r,wt in zip(axial,d,f)]
            if travel(q)>base_length:hi=scale
            else:lo=scale
        # Restore uniform pitch along the free arc to keep the weave from sliding.
        arc=[0.]
        for i in range(a,b):arc.append(arc[-1]+(q[i+1]-q[i]).length)
        curve=q[:]
        j=0;dist=0
        for i in range(a+1,b):
            dist+=(original[i]-original[i-1]).length
            while j<b-a-1 and arc[j+1]<dist:j+=1
            curve[i]=q[a+j].lerp(q[a+j+1],(dist-arc[j])/(arc[j+1]-arc[j]))
        bent={}
        for i in range(a+1,b):
            pt,u,v,w=frames[i]
            tan=(curve[i+1]-curve[i-1]).normalized()
            tilt=w.rotation_difference(tan)
            for j in range(i*n,(i+1)*n):
                bent[j]=start+curve[i]+tilt@(ob.data.vertices[j].co-pt)
        return bent
    p=release(-LOOM_SWING)
    q=release(LOOM_SWING)
    ob.shape_key_add(name='Basis')
    flex=ob.shape_key_add(name='CABIN_Relax')
    arc=ob.shape_key_add(name='CABIN_Maintain bend')
    flex.id_data.name='CABIN_Harness response'
    for i,v in p.items():
        flex.data[i].co+=(v-q[i])*.5
        arc.data[i].co=(v+q[i])*.5
    response(flex,.84,arc=arc)


def wires(k,root,m):
    """Bend service loops in the shade on either side of the keyboard.
    Parallel transport along each centreline keeps the overbraid continuous.
    """
    for s in (1,-1):
        sub=LOOM_SEGMENTS
        pts=path([(s*x,y,z+.013*(s<0)) for x,y,z in [
                (.189,-1.818,4.539),(.198,-1.795,4.561),(.217,-1.788,4.579),
                (.240,-1.790,4.568),(.246,-1.792,4.533),(.264,-1.802,4.514),
                (.282,-1.818,4.494)]],sub)
        for pt,pt2 in ((pts[0],pts[5]),(pts[-1],pts[-5])):
            collar(k,root,m,pt,pt2-pt,s)
        u=V((0,0,1))
        n=LOOM_SIDES
        verts=[];faces=[];frames=[];coords=[]
        dist=0
        for j,pt in enumerate(pts):
            tangent=(pts[min(len(pts)-1,j+1)]-pts[max(0,j-1)]).normalized()
            v=tangent.cross(u).normalized()
            u=v.cross(tangent).normalized()
            frames.append((pt,u,v,tangent))
            if j:
                prev=dist
                dist+=(pt-pts[j-1]).length/.00827
            for i in range(n):
                a=tau*i/n
                verts.append(pt+.00791*(u*cos(a)+v*sin(a)))
                if j:
                    x=j*n+i
                    y=j*n+(i+1)%n
                    faces.append((x-n,y-n,y,x))
                    coords.extend([(6*i/n,prev),(6*(i+1)/n,prev),(6*(i+1)/n,dist),(6*i/n,dist)])
        ob=k.mesh('Laced cable',verts,faces,m.braid,root,True)
        layer=ob.data.uv_layers.new(name='CABIN_Warp')
        layer.data.foreach_set('uv',[c for st in coords for c in st])
        if s>0:cable_pulse(ob,frames,sub,n)
        for i,a in enumerate((1,4,5)[:LACING]):
            j=a*sub
            lace(k,root,m,*frames[j],i)
        j=4*sub
        k.box('Clip foot',pts[j]+V((0,-.016,-.007)),(.02,.014,.036),m.dull,root,bevel=.002)
        binding(k,root,m,'Loom clip',frames,j+1,j+5,.00867,m.dull)
        if s<0:
            binding(k,root,m,'Taped tail',frames,sub+2,sub*2+1,.00827,m.tape)
            binding(k,root,m,'Tape overlap',frames,sub*2-4,sub*2-2,.00866,m.tape)


def skirt(k,p,m,s):
    """Cross-section of the keyboard seal in mm. A compressed pair of
    rubber lips, taking up the slight unevenness along the cast opening."""
    shape=[(103.37,1.2),(103.37,-7.72),(103.55,-8.21),(103.79,-8.38),
           (104.02,-8.31),(104.29,-8.02),(104.49,-7.78),(104.71,-7.83),
           (104.88,-8.14),(105.08,-8.26),(105.44,-8.21),(105.74,-7.82),
           (106.26,-7.12),(106.26,1.2)]
    if s<0:shape.reverse()
    n=len(shape)
    v=[];f=[]
    for i in range(43):
        z=i*.2023/42-.10115
        squeeze=.18*cos(127*z+.24*s)+.079*sin(224*z-1.3*s)
        for j,(x,y) in enumerate(shape):
            v.append((s*.001*(x+.054*sin(z*112+s)),
                      .001*(y+squeeze*max(0,-y/8.4)),z))
            if i:
                a=i*n+j;b=i*n+(j+1)%n
                f.append((a-n,b-n,b,a))
    f.extend((tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))))
    body=k.mesh('Skirt',v,f,m.seal,p,True)
    for q in body.data.polygons[-2:]:q.use_smooth=False


def fit_panel4(k,root,m):
    """Opening for the full 175 mm deep chassis. The centres of the
    six toggle pivots are fixed in P4, the instrument face sits 8.6 mm proud.
    """
    p = part('Panel4')
    q = part('Panel3')
    for o in p.children:
        label=o.name.split('.')[1]
        if label in ('Backplate','Enclosure'):
            w,h=(.1665,.1115) if label=='Backplate' else (.1655,.1105)
            depth=.048 if label=='Backplate' else .006
            o.data=frame_mesh(k,label,o.active_material,w,h,depth,.104,.10255)
            o.modifiers[0].width=.0012
        if label in ('Driver','Screw') and abs(o.location.x)<.105:
            o.location.z= .1067 if o.location.z>0 else -.1067
    for o in q.children:
        name=o.name.split('.')[1]
        if name in ('Enclosure','Backplate'):
            o.data=o.data.copy()
            for v in o.data.vertices:
                if v.co.z<0:v.co.z=P3_BOTTOM+(.0008 if name=='Enclosure' else 0)
            o.modifiers[0].width=.0020 if name=='Enclosure' else .003
        if name in ('Driver','Screw') and o.location.z<-.080:
            o.location.z=P3_BOTTOM+.0068
    for x in [-1,1]:
        k.box('Panel return',(x*.109,.0002,.0002),(.0095,.0097,.208),m.frame,p,bevel=.0013)
        skirt(k,p,m,x)
        k.box('Edge bead',(x*.10734,-.0045,.0002),(.0031,.0058,.2019),m.alloy,p,bevel=.0015)
        k.box('Frame return',(0,.001,x*.1067),(.2072,.0054,.006),m.frame,p,bevel=.00112)
    k.box('Compression bead',(0,-.0021,.10335),(.209,.005,.0027),m.seal,p,bevel=.001)
    k.box('Compression bead',(0,-.0021,-.10367),(.209,.005,.0027),m.seal,p,bevel=.001)


def frame_mesh(k,label,material,w,h,depth,gx,gz):
    # Square ring, closed at both ends, no rear faces through the electronics.
    v=[];f=[]
    for y in (-depth*.5,depth*.5):
        for a,b in ((w,h),(gx,gz)):
            v.extend([(a*x,y,b*z) for x,z in [(-1,-1),(1,-1),(1,1),(-1,1)]])
    for i in range(4):
        j=(i+1)%4
        f.extend([(i,j,4+j,4+i),(j+8,i+8,i+12,j+12),
                  (i,i+8,j+8,j),(i+4,j+4,j+12,i+12)])
    return k._geo(label,v,f,material,False)


def clear_mounts(k,root,m):
    """The upper cabin projects above the lower corners at the RATE stand.
    Allow the box flanges to touch the wells but leave free travel on both grips.
    """
    for o in root.children:
        name=o.name.split('.')[1]
        if name in ('Hatch gasket','Forward hatch'):
            o.data=o.data.copy()
            for v in o.data.vertices:
                if v.co.z>0:
                    v.co.z = (4.350 if name=='Hatch gasket' else 4.347)-o.location.z
        if name=='Crown':
            o.location.z+=.022
            o.scale.x=.764
            if o.location.x>0:
                # The binder sits on the face of the padding. Recess the
                # foam behind it and retain the hanger at the head liner.
                o.data=o.data.copy()
                lip=base.CARD_POS[1]-o.location.y-.022
                for v in o.data.vertices:
                    if v.co.y>0:v.co.y=lip
                o.modifiers[0].segments=5
        if name=='Switch console':o.scale.x*=.952
        if name=='Mask':
            for v in o.data.vertices:
                if v.co.z<4.47 and abs(v.co.x)>1.: v.co.y=-1.762
        if name=='Knee panel' and o.location.x>0:
            for v in o.data.vertices:
                if v.co.y>0:v.co.y-=.016
    p5=part('Panel5')
    for o in p5.children:
        if o.name.split('.')[1]=='Backplate':
            o.scale.x=.96


def controls(p,name):
    return [o for o in p.children if o.name.split('.')[1]==name]


def restock(ob, replacement):
    """Keep the shared object, its mounting datum and names used by the film."""
    ob.modifiers.clear()
    ob.data=replacement.data
    ob.matrix_basis=replacement.matrix_basis
    bpy.data.objects.remove(replacement,do_unlink=True)


def plate(k,p,label,points,depth,y,mat,radius=.0004):
    """Sheet with clipped corners in the X,Z panel plane, y at front."""
    n=len(points)
    verts=[(x,t,z) for t in (y,y+depth) for x,z in points]
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    faces.extend((j,j+n,n+(j+1)%n,(j+1)%n) for j in range(n))
    return k.mesh(label,verts,faces,mat,p,bevel=radius)


def chamfer(x,z,w,h,r):
    a,b=x-.5*w,x+.5*w
    c,d=z-.5*h,z+.5*h
    return [(a+r,c),(b-r,c),(b,c+r),(b,d-r),(b-r,d),(a+r,d),(a,d-r),(a,c+r)]


def slotted(k,metal,well,n=12,r=1.):
    """Rolled screw head, the bit slot milled open across the crown.
    The underside of the slot is dark, with a broken edge on both lips.
    """
    verts=[];faces=[];slot=[]
    rows=((.95,-.054,.096),(.999,.078,.096),(.988,.192,.096),
          (.875,.295,.108),(.717,.352,.124),(.53,.386,.146))
    for sign in (-1,1):
        start=len(verts)
        for radius,height,gap in rows:
            a=atan2(gap,sqrt(radius*radius-gap**2))
            for i in range(n+1):
                t=a+(pi-2*a)*i/n
                verts.append((r*radius*cos(t)*sign,r*radius*sin(t)*sign,r*height))
            q=len(verts)-(n+1)
            if q>start:
                for j in range(n):faces.append((q-n-1+j,q-n+j,q+j+1,q+j))
        faces.append(tuple(range(q,q+n+1)))
        ends=[start+j*(n+1) for j in range(len(rows))]
        slot.append(ends+[i+n for i in reversed(ends)])
    # Form a shallow chamfer on each of the two slot cuts.
    for side,sign in zip(slot,(-1,1)):
        lip=[]
        for j in range(1,len(side)-1):
            x,y,z=verts[side[j]]
            if j==1 or j==len(side)-2:
                lip.append(side[j])
            else:
                lip.append(len(verts))
                verts.append((x*.992,sign*r*.091,z-r*.040))
        for j in range(len(lip)-1):
            poly=[side[j+1],side[j+2],lip[j+1],lip[j]]
            faces.append(tuple(dict.fromkeys(poly)))
        faces.append(tuple(lip))
    faces.append((slot[0][1],slot[0][-2],slot[1][1],slot[1][-2]))
    me=k._geo('Recessed screw',verts,faces,metal,True)
    me.materials.append(well)
    for poly in me.polygons[-21:]:poly.use_smooth=False
    me.polygons[-1].material_index=1
    return me


def rim(k,p,name,mat,loc,r,rot=YFACE,n=24):
    """A dished retaining washer with a very narrow rolled outer edge."""
    rows=[(r*1.18,-.00021),(r*1.15,.00021),(r*1.081,.00036),
          (r*1.038,.00032),(r*1.007,.000035)]
    faces=[];verts=[]
    for rad,z in rows:
        for i in range(n):
            verts.append((rad*cos(tau*i/n),rad*sin(tau*i/n),z))
    for j in range(len(rows)-1):
        for i in range(n):
            a=j*n+i; b=j*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
    ob=k.mesh(name,verts,faces,mat,p,True)
    ob.location=loc
    ob.rotation_euler=rot
    return ob


def screws(k,root,m):
    """Uneven wrench angles on panel hardware and a single bright replacement."""
    rng=random.Random(SEED+31)
    cache={}
    for p in [part('Panel3'),part('Panel4'),part('Panel5')]:
        for driver in controls(p,'Driver'):bpy.data.objects.remove(driver,do_unlink=True)
        for i,ob in enumerate(controls(p,'Screw')):
            x,y,z=ob.location
            if p==part('Panel4') and abs(x)<.105:y=-.00215
            r=round(max(v.co.x for v in ob.data.vertices),7)
            detail=p==part('Panel4')
            new=detail and i==7
            mat=m.fresh if new else rng.choice([m.dull,m.alloy,m.alloy,m.alloy])
            count=16 if detail else 10
            token=(mat,count,r)
            if token not in cache:cache[token]=slotted(k,mat,m.seal,count,r)
            ob.modifiers.clear()
            ob.data=cache[token]
            ob.scale=(1,1,1)
            ob.rotation_euler=(pi/2,rng.uniform(-pi,pi),0)
            ob.location.y=y-.00002
            k.cyl('Cup',(x,y+.000353,z),1.197*r,.00096,m.dark,p,YFACE,n=count*2)
            if detail or i%3:
                rim(k,p,'Turned seat',m.alloy if new else m.dull,(x,y,z),r,n=count*2)
            if new:ob['replacement']=True


def gaiter(k,p,boot,mat,loc,angle,n,animate):
    """Compress the silicone ring under the lever and pull up its far edge."""
    rows=[(.00001,.00546),(.00061,.00574),(.00107,.00551),
          (.00146,.00465),(.00171,.00424),(.00231,.00504),(.00321,.00468),
          (.00386,.00392),(.00408,.00323)]
    ring=profile(k,p,'Bellows',mat,loc,rows,n=n,rot=YFACE)
    restock(boot,ring)
    def warp(points,angle):
        for i,v in enumerate(points):
            level=i//n
            d,r=rows[level]
            u=d/.00408
            t=(.44*angle)*max(0,u-.17)/.83
            y=r*sin(tau*(i%n)/n)
            v.co.y=y*cos(t)+.00207*sin(angle)*u**1.7
            v.co.z=d-y*sin(t)
            if n==48:
                # Silicone rolls into a tighter crease on the loaded side of the gland.
                a=tau*(i%n)/n
                puck=sin(a*3+loc[2]*107)+.6*sin(a*5-.47)
                v.co.z+=.000083*puck*sin(pi*u)
                v.co.x*=1+.019*puck*sin(pi*u)
                v.co.y+=.00015*cos(a*2+loc[0]*100)*sin(pi*u)
    warp(boot.data.vertices,angle)
    if animate:
        boot.shape_key_add(name='Basis')
        key=boot.shape_key_add(name='CABIN_Unseated fold')
        key.id_data.name='CABIN_Selector seal'
        warp(key.data,0.)
        for f,t in DETENT:
            key.value=t/.637
            key.keyframe_insert(data_path='value',frame=base.ATT_HOLD+f)
        base.clock(key.id_data)


def toggle_bank(k,p,m,rng):
    """Locking hex, shrouded red silicone boot and a moulded toggle sleeve.
    Shorter bats on panel four leave ENTR room for the pilot's second finger.
    """
    near=p==part('Panel4')
    spare=k.mat('Toggle oxide','7F442E',.02,.5,noise=516,bump=.000061)
    pearly=k.mat('Greenish acetal','BCC1AB',.095,.31,noise=412,bump=.000028)
    nickel=k.mat('Nickel','A3A79F',.70,.275,noise=316,bump=.000029)
    m.paddle=k.mat('Lock lever','C5C2A5',.26,.28,noise=287,bump=.000043)
    for j,(nut,boot,stem,tip) in enumerate(zip(*(controls(p,t) for t in ['Nut','Boot','Stem','Tip']))):
        x,y,z=nut.location
        sign=1 if tip.location.z>z else -1
        base_y=-.00125 if near else -.00008
        # Place the indexed washer and shadows into the paint.
        a=rng.uniform(-.49,.49)
        n=48 if near else 20
        k.cyl('Cup shadow',(x,base_y-.00038,z),.0101,.00091,m.mask,p,YFACE,n=64 if near else n)
        k.cyl('Lock washer',(x,base_y-.001,z),.00965,.00056,m.dull,p,YFACE,n=n,bevel=.000145 if near else 0.)
        nut.location.y=base_y-.00295
        nut.rotation_euler.y=a
        nut.material_slots[0].link='OBJECT'
        nut.material_slots[0].material=nickel
        nut.scale=(.97,.97,.57)
        # Rolled collar and the rubber boot. The warm band is narrow, as in LOOK 28.
        k.cyl('Switch neck',(x,base_y-.00467,z),.00717,.00071,m.seal,p,YFACE,n=n)
        k.cyl('Peened edge',(x,base_y-.00499,z),.00671,.00051,m.fresh,p,YFACE,n=n,bevel=.000158 if near else 0.)
        rubber=spare if rng.random()<.3 else m.red
        angle=(.59 if near else .637)*sign+rng.uniform(-.008,.009)
        angle+=(.034,-.044,.012,.025,-.032,.017)[j%6] if near else .021*sin(j*7.1)
        if near:
            nut.modifiers[0].width=.00053
            nut.modifiers[0].segments=3
            if j==1: rubber=k.mat('Compressed boot','6B3829',.016,.51,noise=750,bump=.000085)
            if j==3: nut.rotation_euler.y+=.328
        gaiter(k,p,boot,rubber,(x,base_y-.00481,z),angle,n,p==part('Panel3') and j==11)
        axis=V((0,-cos(angle),sin(angle)))
        pivot=V((x,base_y-.00684,z))
        rot=(pi/2-angle,rng.uniform(-.012,.012),0)
        length=(.0149 if near else .0227)+rng.uniform(-.00024,.00016)
        collar=.0052 if near else .00755
        if near and x>0 and z<-.04:
            length=.01325
            collar=.0048
        restock(stem,profile(k,p,'Toggle stem',nickel,pivot,
                     [(-.00091,.00279),(.00240,.00277),(collar-.0014,.00236),(collar+.0012,.00264)],n=n,rot=rot))
        ferrule=k.cyl('Crimp',pivot+axis*collar,.00368,.00168,m.alloy,p,rot,n=n)
        if near:
            k.cyl('Binding ring',pivot+axis*(collar-.00116),.00289,.00075,m.fresh,p,rot,n=n)
        sleeve=length-collar
        paddle=(p==part('Panel3') and j in (3,4,8,9,10,11,12)) or (near and j in (2,3))
        if paddle:
            new=flat_bat(k,p,m,axis,rot,pivot+axis*collar,sleeve,near)
            inserts=[ob for ob in k.collection.objects if ob.parent==new]
            for ob in inserts:ob.parent=tip
            restock(tip,new)
            if p==part('Panel3') and j==11:
                detent(k,p.parent,p,pivot,[tip,stem,ferrule])
            continue
        rows=[(.00062,.00355),(.00111,.00393),(sleeve-.0036,.00419),
              (sleeve-.00221,.00393),(sleeve-.00104,.00308),(sleeve-.00022,.00186),(sleeve,.00042)]
        cap=profile(k,p,'Lever cap',pearly if j%3 else m.toggle,pivot+axis*collar,
                    rows,n=n,rot=rot)
        # Slight D section flatted along the mould parting line.
        if (near and j==1) or (not near and j in (1,7,14)):
            cap.data.materials[0]=k.mat('Thumb contact','BEB594',.09,.31,noise=720,bump=.000048)
        for v in cap.data.vertices:
            v.co.x*=.94 if near else (.89 if j%4 else 1.03)
        restock(tip,cap)


def switch_wings(k,root,m):
    p=part('Panel4')
    grey=k.mat('Plate pearl','94978E',.32,.43,noise=294,bump=.00005)
    for s in [-1,1]:
        x=.133*s
        plate(k,p,'Switch plate',chamfer(x,.001,.0384,.191,.0046),.00162,-.00144,grey,.0004)
        # Lacquered edges are machined before the switch plates are fitted.
        for t in (-1,1):
            k.box('Rebate',(x+t*.01939,-.000095,0),(.00032,.00026,.176),m.mask,p)
        for zz in (-.089,.092):
            k.cyl('Plate eyelet',(x,-.00153,zz),.0022,.0009,m.bronze,p,YFACE,n=18,bevel=.00031)
            k.cyl('Socket hole',(x,-.00203,zz),.00088,.00015,m.mask,p,YFACE,n=6)
        plate(k,p,'Mode badge',chamfer(x,.0806,.0236,.0136,.00154),.00062,-.00203,m.matt,.00024)
        k.text('Hard over','HARD\nOVER',(x,-.00211,.0806),.00343,m.type,p)
        for z in (.022,-.033):
            k.box('Plate rule',(x,-.00151,z),(.026,.000082,.00034),m.type,p)
    plate(k,p,'Panel tab',chamfer(-.115,-.085,.0116,.0142,.0017),.00045,-.00048,m.black,.00017)
    k.text('Panel number','4',(-.115,-.00055,-.085),.0089,m.type,p)
    for label in controls(p,'Label'):
        label.location.y=-.00154
        label.location.z-=.0034
        label.scale.x=.924


def dress_controls(k,root,m):
    screws(k,root,m)
    rng=random.Random(SEED+22)
    for o in controls(part('Panel5'),'Label'):o.location.y=-.000163
    switch_wings(k,root,m)
    panel3(k,root,m)
    for j in range(3,6):
        toggle_bank(k,part('Panel%d'%j),m,rng)


def letter(k,p,m,x,z,line,height=.0031,width=None,y=-.000127,mat=None):
    o=k.text('Engraving',line,(x,y,z),height,mat or m.ink,p,width=width)
    o.data.resolution_u=3
    if not width:o.scale.x=.91
    return o


def ribbon(k,p,name,points,mat,width=.00057,y=-.000131):
    v=[];f=[]
    for i,(x,z) in enumerate(points):
        a=V(points[max(i-1,0)])
        b=V(points[min(i+1,len(points)-1)])
        dx,dz=(b-a).normalized()*width*.5
        v.extend(((x+dz,y,z-dx),(x-dz,y,z+dx)))
        if i:f.append((2*i-2,2*i,2*i+1,2*i-1))
    return k.mesh(name,v,f,mat,p)


def group(k,p,m,x1,x2,z,low,caption,width=None,th=.00063):
    """Open-ended white silkscreen return with radius corners."""
    w=width or min((x2-x1)-.021,.00328*len(caption))
    mid=(x1+x2)*.5
    if caption:letter(k,p,m,mid,z,caption,.00374,width=w*.918)
    for s,x in [(-1,x1),(1,x2)]:
        r=.0045
        arc=[(x-s*r*(1-sin(i*pi/12)),z-r*(1-cos(i*pi/12))) for i in range(7)]
        ribbon(k,p,'Group line',[(mid+s*(w/2+.002),z)]+arc+[(x,low)],m.type,th)


def tag(k,p,m,x,z,t,w,h=.008):
    plate(k,p,'Legend plaque',chamfer(x,z,w,h,min(.0017,h*.15)),.00033,-.00041,m.matt,.00011)
    return letter(k,p,m,x,z,t,min(.00312,h*.53),width=w-.0042,y=-.00051,mat=m.type)


def dial_case(k,p,m,x,z):
    """Small black signal meter. Dial, needle and scale on separate depths."""
    k.cyl('Dial gasket',(x,-.00121,z),.02167,.00265,m.seal,p,YFACE,n=48)
    profile(k,p,'Rim',m.alloy,(x,0,z),[(.00062,.021),(.0038,.021),(.0049,.01995),
                                    (.0049,.0184),(.00349,.018)],n=48,rot=YFACE)
    k.cyl('Black dial',(x,-.00356,z),.01865,.001,m.black,p,YFACE,n=48)
    # Recess the needle below the scale ring, resting just at the left stop.
    points=[(x+.0133*sin(t),z+.0133*cos(t)) for t in (-2.24+4.48*i/50 for i in range(51))]
    ribbon(k,p,'Ivory scale',points,m.type,.00138,-.004131)
    for i in range(41):
        a=-2.24+4.48*i/40
        l=.00346 if i%10==0 else .00249 if i%5==0 else .00157
        r=.01387+l/2
        k.box('Meter mark',(x+r*sin(a),-.00414,z+r*cos(a)),
              (.00079 if i%5==0 else .00048,.000088,l),m.type,p,(0,a,0))
    k.cyl('Pivot cap',(x,-.00484,z),.00293,.0018,m.frame,p,YFACE,n=22)
    k.cyl('Needle nut',(x,-.00572,z),.00136,.00043,m.dull,p,YFACE,n=6,bevel=.00019)
    a=-2.203
    k.box('Pointer',(x+.0064*sin(a),-.00447,z+.0064*cos(a)),(.00064,.00042,.0181),m.type,p,(0,a,0))
    for name,dz,width in [('SIGNAL',-.0087,.0102),('STRENGTH',-.01165,.0147)]:
        letter(k,p,m,x,z+dz,name,.00179,width,-.00422,m.type)
    k.cyl('Glass',(x,-.0066,z),.01875,.001,m.lens,p,YFACE,n=48)


def glass(k):
    lens=k.mat('Instrument mica','627077',.23,.19,noise=310,bump=.000008)
    nt=lens.node_tree
    tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.048
    nt.links.new(tr.outputs[0],mix.inputs[1])
    nt.links.new(nt.nodes['Principled BSDF'].outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
    return lens


def temperature_scale(k,p,m):
    """Narrow, recessed RADAR/RCS temperature meter adjacent to the selector."""
    x,z=.088,.0485
    plate(k,p,'Meter bed',chamfer(x,z,.0485,.079,.0043),.0021,-.00205,m.frame,.00065)
    k.box('Meter edge',(x,-.00258,z),(.041,.0014,.073),m.alloy,p,bevel=.00063)
    k.box('Meter box',(x,-.00333,z),(.036,.00094,.068),m.matt,p,bevel=.00043)
    k.box('Scale backing',(x+.0105,-.0039,z),(.0075,.00024,.064),m.type,p)
    for i in range(21):
        dz=.0028*(i-10)
        w=.0033 if i%5 else .0057
        k.box('Minor division',(x+.0065-w*.5,-.003981,z+dz),(w,.00022,.00044 if i%5 else .00076),m.type,p)
        if i%5==0:
            letter(k,p,m,x-.0068,z+dz,str(i*10-100),.00257,None,-.00408,m.type)
    for u in [-1,1]:
        k.box('Caution band',(x+.0115,-.00406,z+u*.026),(.00261,.00013,.0079),m.red,p)
        k.box('Limit band',(x+.0115,-.00406,z+u*.0196),(.00231,.00013,.0049),m.yellow,p)
    k.box('Gauge index',(x+.009,-.00453,z+.0066),(.0098,.00062,.00071),m.black,p)
    k.box('Gauge glass',(x,-.0055,z),(.037,.00062,.068),m.lens,p,bevel=.00026)
    letter(k,p,m,x,.00436,'TEMP MONITOR',.0031,.036)
    for s,t in [(-1,'RADAR'),(1,'RCS')]:
        letter(k,p,m,x+s*.024,-.0012,t,.00276)
    for i in range(4):
        letter(k,p,m,.1255,-.0136-.0105*i,'QUAD '+str(i+1),.00263,width=.016)
    for dx,dw in ((-.023,.018),(.030,.025)):
        group(k,p,m,x+dx-dw,x+dx+dw,-.0063,-.0228,'',.00012,th=.00049)


def rotary(k,p,m,items,x,z,a0,size):
    """LM hand tab, broad on one end. The line and set screw turn with the tab."""
    bezel,knob,tab=items
    for ob in items:ob.location.x=x;ob.location.z=z
    bezel.scale=(size,size,1)
    bezel.location.y=-.00205
    bezel.material_slots[0].link='OBJECT'
    bezel.material_slots[0].material=m.mask
    for j in range(7):
        t=-pi*.63+j*pi*.21
        ribbon(k,p,'Selector index',[(x+sin(t)*r*size,z+cos(t)*r*size) for r in (.0238,.0269)],m.type,.00069)
    poly=profile(k,p,'Moulding',m.knob,(x,0,z),[(.00245,.0208),(.005,.0218),
          (.011,.0206),(.0127,.0195),(.0135,.0178)],n=38,rot=YFACE)
    restock(knob,poly)
    knob.scale=(size,size,1)
    outline=[(-.0072,-.019),(.0072,-.019),(.0088,-.016),(.0079,-.005),
             (.0049,.016),(.001,.0214),(-.001,.0214),(-.0049,.016),(-.0079,-.005),(-.0088,-.016)]
    # Rounded draw on the moulded edges, the inlay set flush in a flat face.
    pts=[]
    for i,co in enumerate(outline):
        centre=V(co)
        start=centre.lerp(V(outline[i-1]),.19)
        end=centre.lerp(V(outline[(i+1)%len(outline)]),.19)
        pts.extend(start.lerp(centre,t).lerp(centre.lerp(end,t),t) for t in (0.,.5,1.))
    n=len(pts)
    faces=[];verts=[]
    rows=[(1,-.0105),(1,-.0168),(.92,-.02435),(.877,-.02578),(.796,-.0264),(.73,-.02654)]
    for j,(u,y) in enumerate(rows):
        for i,(ix,iz) in enumerate(pts):
            h=iz*size*(.75+u*.25)
            verts.append((ix*size*u,y+h*.066,h))
            if j:
                a=j*n+i;b=j*n+(i+1)%n
                faces.append((a-n,b-n,b,a))
    end=len(verts)
    faces+=[tuple(reversed(range(n))),tuple(range(end-n,end))]
    body=k.mesh('Hand tab',verts,faces,m.knob,p,True)
    body.location=(x,0,z)
    body.rotation_euler=(0,a0,0)
    restock(tab,body)
    t=.01205*size
    line=-.02654+t*.066
    k.box('Inset',(0,line-.00003,t),(.00208,.00016,.01072*size),m.mask,tab,(-.06591,0,0),.000072)
    k.box('Pointer inlay',(0,line-.000109,t),(.00163,.00016,.01047*size),m.type,tab,(-.06591,0,0),.000077)
    t=-.0101*size
    line=-.02654+t*.066
    k.cyl('Set recess',(0,line+.00023,t),.00222,.00055,m.mask,tab,(pi/2-.066,0,0),n=20)
    k.cyl('Set screw',(0,line-.00009,t),.00186,.00047,m.dull,tab,(pi/2-.066,0,0),n=20,bevel=.00018)
    k.cyl('Keyway',(0,line-.00034,t),.00091,.00015,m.black,tab,(pi/2-.066,.41,0),n=6)


def panel3(k,root,m):
    """Register the shared controls to the groupings of LOOK 26/28, using
    the shared face, bezel, switch, lamp and fixing dimensions. No second
    contact lamp or annunciation. The centre cluster is the attitude group.
    """
    p=part('Panel3')
    m.knob=k.mat('Grey urea','7E837C',.14,.397,noise=216,bump=.000091)
    m.lens=glass(k)
    switches=list(zip(*(controls(p,t) for t in ('Nut','Boot','Stem','Tip'))))
    for o in controls(p,'Label'):
        if o.data.body!='LUNAR CONTACT':bpy.data.objects.remove(o,do_unlink=True)
    for i,(x,z,txt,high) in enumerate(PANEL3_SWITCHES):
        nut,boot,stem,tip=switches[i]
        x0,_,z0=nut.location
        for o in (nut,boot,stem,tip):
            o.location.x+=x-x0
            o.location.z+=z-z0
        tip.location.z=z+(.01 if high else -.01)
        dx=.0053 if high else 0
        if i in (5,6,7):dx=.0084
        letter(k,p,m,x+dx,z+(.0175 if high else .0152),txt,.00308)
    selectors=list(zip(*(controls(p,t) for t in ('Bezel','Selector','Pointer'))))
    for j,(x,z,a,s) in enumerate(PANEL3_KNOBS):
        if j==1:
            # Dark dial with the same outer casting, glass and central axle.
            for o in selectors[j]:bpy.data.objects.remove(o,do_unlink=True)
            dial_case(k,p,m,x,z)
        else:rotary(k,p,m,selectors[j],x,z,a,s)
    # Group legends and inset monitor cells. Keep these about one stop below the electronics.
    group(k,p,m,-.366,-.258,.080,.014,'RADAR TEST',.037)
    for x in (-.352,-.316,-.278):
        letter(k,p,m,x,.026,'OFF',.00267)
    group(k,p,m,-.366,-.267,.008,-.06,'TEST MONITOR',.043)
    letter(k,p,m,-.313,-.0018,'RNDZ RADAR',.0026)
    for i,t in enumerate(('ALT','VEL','PWR','TEMP')):
        letter(k,p,m,-.28,-.012-.0108*i,t,.00267)
    group(k,p,m,-.192,-.115,.08,.004,'RENDEZVOUS RADAR',.055)
    letter(k,p,m,-.1535,.0605,'NO TRACK',.00322)
    k.cyl('Ring',(-.153,-.00168,.042),.0093,.00347,m.dull,p,YFACE,n=12,bevel=.00066)
    k.cyl('Lens rim',(-.153,-.00432,.042),.0081,.0035,m.seal,p,YFACE,n=24)
    profile(k,p,'Screen',m.dull,(-.153,-.00619,.042),
            [(-.00057,.00738),(.00052,.00753),(.00093,.00704),(.00103,.00632)],n=28,rot=YFACE)
    k.cyl('Dark button',(-.153,-.00721,.042),.00622,.00091,m.frame,p,YFACE,n=28,bevel=.00036)
    letter(k,p,m,-.154,-.006,'SLEW',.00304)
    letter(k,p,m,-.182,-.0148,'AUTO',.00281)
    letter(k,p,m,-.182,-.019,'TRK',.00261)
    letter(k,p,m,-.124,-.0175,'LGC',.00293)
    # Nomenclature on the lower apron of the slew switch.
    letter(k,p,m,-.205,.0129,'HI',.00265)
    letter(k,p,m,-.216,-.0168,'LO',.00265)
    letter(k,p,m,-.204,-.0306,'UP',.00265)
    letter(k,p,m,-.216,-.054,'DOWN',.00256)
    ribbon(k,p,'Section',[(-.109,-.075),(-.109,.078)],m.type,.00066)
    group(k,p,m,-.103,.0418,.030,-.016,'ATTITUDE CONTROL',.061)
    group(k,p,m,-.102,-.013,-.025,-.042,'MODE CONTROL',.046)
    for x in [-.086,-.034,.018]:
        letter(k,p,m,x+.0161,.000,'PULSE',.00265,.0105)
        letter(k,p,m,x,-.013,'DIR',.00262)
        letter(k,p,m,x+.008,-.0675,'OFF',.00259)
        letter(k,p,m,x+.0116,.0116,'MODE CONT',.00251,.0164)
    for x in [-.084,-.034]:
        letter(k,p,m,x+.0205,-.052,'ATT HOLD',.00245,.0164)
        letter(k,p,m,x+.0104,-.041,'AUTO',.00255,.0099)
    letter(k,p,m,.026,-.041,'ON',.00263)
    for x,t in ((-.086,'AGS'),(-.034,'YAW'),(.018,'ROLL')):
        letter(k,p,m,x,.043,t,.00259)
    tag(k,p,m,-.005,.041,'FDAI  1-2',.0252,.0086)
    ribbon(k,p,'Divider',[(.045,.086),(.045,-.074)],m.type,.00067)
    temperature_scale(k,p,m)
    badge=tag(k,p,m,.15,-.009,'3',.014,.015)
    badge.data.size=.012
    badge.scale.x=.91
    group(k,p,m,.13,.22,.079,.024,'RCS',.014)
    group(k,p,m,.23,.313,.079,.009,'S-BAND',.025)
    for x,z,t in ((.239,.005,'PWR'),(.302,.004,'STBY'),(.27,-.013,'RANGE'),(.344,-.032,'OFF')):
        letter(k,p,m,x,z,t,.00302)
    ribbon(k,p,'Section',[(.226,.076),(.226,-.072)],m.type,.00065)
    for z in (-.038,.004,.046):
        k.box('Foil seal',(.226,-.00025,z),(.0073,.00039,.0091),m.tape,p,(0,z*1.05,0),.00014)
    # Rolled metal at the join between the sloped and vertical panels.
    k.box('Brow plate',(0,.021,.1),(.725,.014,.0046),m.frame,p,bevel=.0016)
    k.box('Panel lip',(0,.003,P3_BOTTOM+.00011),(.754,.0052,.0025),m.dull,p,bevel=.0011)
    k.box('Hinge line',(0,.016,P3_BOTTOM-.0031),(.744,.011,.0066),m.black,p,bevel=.00135)


def flat_bat(k,p,m,axis,rot,origin,sleeve,near):
    """The slotted, flat-sided lever type among the round locking bats."""
    poly=[(-1,-.45),(-.805,-1),(.805,-1),(1,-.45),(1,.45),(.805,1),(-.805,1),(-1,.45)]
    size=.91 if near else 1.
    n=len(poly)
    verts=[];faces=[]
    for j,(h,a,b) in enumerate([(0.,.0029,.00281),(.18,.00404,.00246),(.78,.0048,.00204),
                               (.936,.00421,.00196),(1.,.00346,.00165)]):
        for i,(u,v) in enumerate(poly):
            verts.append((u*a*size,v*b,h*sleeve))
            if j:
                q=j*n+i;r=j*n+(i+1)%n
                faces.append((q-n,r-n,r,q))
    faces.extend([tuple(reversed(range(n))),tuple(range(4*n,5*n))])
    o=k.mesh('Paddle',verts,faces,m.paddle,p,True)
    o.location=origin
    o.rotation_euler=rot
    # The dark cut follows the taper. Stop short of the rolled nose.
    for j in (-1,1):
        if near:
            # Moulded, eased ends to the dark index, slightly proud of the cap.
            a=plate(k,o,'Index inset',chamfer(0,0,.00166,sleeve*.609,.000355),
                    .00031,-.000182,m.mask,.000078)
            a.location=(0,j*.002154,sleeve*.548)
            a.rotation_euler=(j*.00072/sleeve,0,0 if j<0 else pi)
            if j>0:a.rotation_euler.x*=-1
        else:
            k.box('Index inset',(0,j*.002138,sleeve*.55),(.00165,.00031,sleeve*.63),m.mask,o,
                  (j*.00072/sleeve,0,0),.000145)
    return o


def detent(k,root,p,pivot,moving):
    """The P3 PGNS switch is out of frame during the call at I388.
    Record the detent for continuity on the return to the panel at I458.
    """
    hinge=k.empty('PGNS selector',pivot,parent=p)
    for ob in moving:
        ob.location-=pivot
        ob.parent=hinge
    for offset,u in DETENT:
        f=base.ATT_HOLD+offset
        hinge.rotation_euler.x=u
        hinge.keyframe_insert(data_path='rotation_euler',index=0,frame=f)
    base.clock(hinge)


def packed_mask(name,filename):
    im=bpy.data.images.load(__import__('os').environ['C2V_ASSETS']+'/pbr/'+filename+'.jpg',check_existing=False)
    im.name='CABIN_'+name
    im.colorspace_settings.name='Non-Color'
    im.pack()
    return im


def surface(mat,*,swatch=None,scale=.3,turn=.22,tint=None,coarse=.08,
            strength=.19,edge=.09,finish=.42,grain=960,depth=.000047,metal=None):
    """Baked enamel and satin parts under the floods. The photo is only
    an opacity/roughness field. Object coordinates follow every moving part.
    Dimensions of the powder stipple and broad wipe are independent.
    """
    t=mat.node_tree
    def node(kind,x,y):
        o=t.nodes.new('ShaderNode'+kind)
        o.location=(x,y)
        return o
    def math(op,a,b,x,y,c=None):
        o=node('Math',x,y)
        o.operation=op
        for j,v in enumerate((a,b,c)):
            if v is None:continue
            if isinstance(v,(float,int)):o.inputs[j].default_value=v
            else:link(v,o.inputs[j])
        return o.outputs[0]
    link=t.links.new
    bs=t.nodes['Principled BSDF']
    # Replace the factory isotropic bump with a fine finish and a broad wipe.
    for o in list(t.nodes):
        if o.type not in ('BSDF_PRINCIPLED','OUTPUT_MATERIAL'):t.nodes.remove(o)
    bs.location=(0,140)
    t.nodes['Material Output'].location=(320,140)
    base_color=sh._rgba(tint) if tint else tuple(bs.inputs['Base Color'].default_value)
    if metal is not None:bs.inputs['Metallic'].default_value=metal
    # Offset both the broad handling marks and the powder grain per part.
    tex=node('TexCoord',-2170,-120)
    seed=node('ObjectInfo',-2170,-448)
    shift=node('VectorMath',-1850,-84)
    shift.operation='ADD'
    link(tex.outputs['Object'],shift.inputs[0])
    link(seed.outputs['Random'],shift.inputs[1])
    uv=shift.outputs[0]
    fine=node('TexNoise',-1275,-554)
    fine.inputs['Scale'].default_value=grain
    fine.inputs['Detail'].default_value=2.6
    fine.inputs['Roughness'].default_value=.63
    link(uv,fine.inputs['Vector'])
    slow=node('TexNoise',-1510,350)
    slow.inputs['Scale'].default_value=24/scale
    slow.inputs['Detail'].default_value=4.1
    link(uv,slow.inputs['Vector'])
    # Satin on the screwdriver lip, less in the pores. Independent plane offset.
    if swatch:
        co=node('Mapping',-1540,33)
        co.inputs['Scale'].default_value=(1/scale,)*3
        co.inputs['Rotation'].default_value=(0.,turn,0.)
        co.inputs['Location'].default_value=(.237,.071,.617)
        link(uv,co.inputs['Vector'])
        img=node('TexImage',-1300,33)
        img.image=swatch
        img.projection='BOX'
        img.projection_blend=.31
        link(co.outputs[0],img.inputs['Vector'])
        wipe=math('SUBTRACT',img.outputs[0],.146,-980,96)
    else:
        wipe=math('SUBTRACT',slow.outputs[0],.502,-980,96)
    rough=math('MULTIPLY_ADD',slow.outputs[0],.48,-960,375,finish-.24)
    rough=math('MULTIPLY_ADD',wipe,strength,-714,378,rough)
    link(rough,bs.inputs['Roughness'])
    value=math('MULTIPLY_ADD',fine.outputs[0],coarse,-763,-380,1.-coarse*.5)
    value=math('MULTIPLY_ADD',wipe,-strength,-570,-113,value)
    geo=node('NewGeometry',-706,719)
    sat=math('SUBTRACT',geo.outputs['Pointiness'],.5,-491,643)
    sat=math('MULTIPLY_ADD',sat,edge,-286,514,value)
    tintnode=node('VectorMath',-271,125)
    tintnode.operation='SCALE'
    tintnode.inputs[0].default_value=base_color[:3]
    link(sat,tintnode.inputs['Scale'])
    link(tintnode.outputs[0],bs.inputs['Base Color'])
    bump=node('Bump',-395,-390)
    bump.inputs['Distance'].default_value=depth
    bump.inputs['Strength'].default_value=.55
    link(fine.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])


def paint(k,root,m):
    wipe=packed_mask('Wiped enamel','acg_surfaceimperfections003/opacity')
    scuff=packed_mask('Lacquer rub','acg_paintedmetal004/rough')
    surface(m.panel,swatch=wipe,tint='7B807C',scale=.55,coarse=.31,strength=.32,finish=.41,edge=.38,grain=1035,depth=.000103)
    surface(m.frame,swatch=wipe,tint='585E5F',scale=.38,turn=-.38,coarse=.25,strength=.29,finish=.47,edge=.68,grain=875,depth=.000097)
    surface(m.knob,swatch=wipe,tint='818881',scale=.094,turn=.35,coarse=.24,strength=.29,finish=.334,edge=.29,grain=1513,depth=.000053)
    surface(m.fast,swatch=scuff,tint='C2C6C2',scale=.087,coarse=.2,strength=.26,metal=.71,finish=.258,edge=.48,grain=1353,depth=.000045)
    surface(m.fresh,tint='DCE1DA',metal=.71,finish=.21,edge=.56,grain=741,depth=.000035)
    surface(m.alloy,swatch=scuff,tint='A7ACA9',scale=.073,coarse=.22,strength=.26,metal=.61,finish=.34,edge=.49,grain=1157,depth=.000049)
    surface(m.dull,tint='8A8F8A',metal=.52,finish=.43,coarse=.34,grain=1455,depth=.000065)
    surface(m.braid,swatch=wipe,tint='3D4241',scale=.19,coarse=.31,finish=.51,strength=.27,grain=1421,depth=.00026)
    surface(m.paddle,swatch=scuff,scale=.034,coarse=.2,strength=.39,metal=.145,finish=.333,edge=.38,grain=1621,depth=.000047)
    surface(m.toggle,swatch=wipe,tint='C5CFB9',scale=.064,finish=.314,strength=.29,edge=.28,grain=740,depth=.000051)
    surface(m.yellow,swatch=scuff,scale=.095,finish=.39,strength=.28,edge=.35,grain=860,depth=.00007)
    surface(m.seal,tint='322F29',scale=.049,finish=.48,coarse=.29,grain=934,depth=.000095)
    surface(m.red,tint='7A412E',scale=.058,finish=.409,coarse=.23,edge=.29,grain=1132,depth=.000089)
    surface(bpy.data.materials['CABIN_LM.Plate pearl'],swatch=wipe,tint='878D88',scale=.217,turn=-.29,coarse=.34,strength=.278,finish=.402,edge=.36,grain=1205,depth=.000098)
    surface(bpy.data.materials['CABIN_LM.Nickel'],swatch=scuff,tint='CED2D1',scale=.065,turn=.72,coarse=.17,strength=.26,finish=.25,edge=.48,grain=1325,depth=.000028,metal=.57)
    surface(bpy.data.materials['CABIN_LM.Thumb contact'],swatch=scuff,tint='C6C3A7',scale=.055,turn=-.68,coarse=.27,strength=.227,finish=.278,grain=1421,depth=.000068)
    surface(bpy.data.materials['CABIN_LM.Greenish acetal'],swatch=wipe,tint='BAC3AD',scale=.063,turn=.32,coarse=.2,strength=.29,finish=.32,edge=.21,grain=1325,depth=.000057)


def stop_wear(k,m):
    """A polished thumb-length patch across the centre of the nearest lip.
    The edges of the machined guard stay dull. No changes to lamp strength.
    """
    mat=m.fast.copy()
    mat.name='CABIN_Guard wear'
    tree=mat.node_tree
    link=tree.links.new
    p=tree.nodes['Principled BSDF']
    tc=next(o for o in tree.nodes if o.type=='TEX_COORD')
    separate=tree.nodes.new('ShaderNodeSeparateXYZ')
    separate.location=(-1280,-900)
    link(tc.outputs['Generated'],separate.inputs[0])
    patch=tree.nodes.new('ShaderNodeValToRGB')
    patch.location=(-963,-980)
    link(separate.outputs[2],patch.inputs[0])
    ramp=patch.color_ramp
    ramp.interpolation='EASE'
    ramp.elements[0].position=.13
    ramp.elements[1].position=.49
    ramp.elements[1].color=(.89,.89,.89,1)
    ramp.elements.new(.936).color=(0.,0.,0.,1)
    rough=p.inputs['Roughness']
    base_rough=rough.links[0].from_socket
    value=tree.nodes.new('ShaderNodeMath')
    value.location=(-605,-869)
    value.operation='MULTIPLY_ADD'
    value.inputs[1].default_value=-.109
    link(patch.outputs[0],value.inputs[0])
    link(base_rough,value.inputs[2])
    link(value.outputs[0],rough)
    return mat


def stop(k,p,m):
    polish=stop_wear(k,m)
    metal=k.mat('Rolled aluminium','AFB3AF',.54,.324,noise=340,bump=.000052)
    red=bpy.data.materials['CABIN_EMIT_Stop']
    bs=red.node_tree.nodes['Principled BSDF']
    bs.inputs['Coat Weight'].default_value=.36
    bs.inputs['Coat Roughness'].default_value=.17
    surface(red,tint='602221',scale=.087,coarse=.087,finish=.295,strength=.16,
            edge=.48,grain=1174,depth=.000039)
    surface(metal,tint='B7BAB5',scale=.051,finish=.354,metal=.5,
            coarse=.21,strength=.27,edge=.39,grain=945,depth=.000039)
    # Two guard leaves fixed to the flange, an unlit cap with a softer rolled lip.
    switch=part('Engine stop')
    x,y,z=switch.location
    switch.modifiers[0].segments=4
    for ob in controls(p,'Guard')+controls(p,'Guard lip'):
        ob.modifiers[0].segments=4
        ob.material_slots[0].link='OBJECT'
        ob.material_slots[0].material=metal if '.Guard lip' not in ob.name else polish
    for s in (-1,1):
        u=x+s*.0285
        k.box('Guard heel',(u,-.0065,z),(.0058,.0067,.053),m.dull,p,bevel=.00155)
        for sign in [-1,1]:
            h=z+sign*.0169
            k.cyl('Guard rivet',(u,-.0129,h),.00277,.00148,metal,p,XAXIS,n=18,bevel=.00051)
            k.cyl('Pierce',(u+.00079*s,-.0129,h),.00097,.00031,m.mask,p,XAXIS,n=10)
        k.box('Folded flange',(x+s*.0241,-.0226,z),(.00157,.021,.051),m.dull,p,bevel=.00062)
    # Rabbeted shoulders and a formed rim around the dark pushbutton cap.
    for s in [-1,1]:
        k.box('Cell trim',(x+s*.02082,-.02569,z),(.00121,.0021,.038),metal,p,bevel=.000514)
        k.box('Cell trim',(x,-.02569,z+s*.02082),(.039,.0021,.00121),metal,p,bevel=.000514)
        k.box('Spigot',(x+s*.02571,-.0052,z),(.0069,.0035,.058),m.frame,p,bevel=.0014)
    # Extremely shallow witness marks from glove contact, following the rolled edge.
    rng=random.Random(SEED+29)
    for i in range(8):
        z0=rng.uniform(-.017,.018)
        a=rng.uniform(-.8,.7)
        size=rng.uniform(.00093,.00389)
        v=[]
        for j in range(8):
            t=j/7
            b=a+.095*sin(pi*t)
            v.extend([(x+.026+.00294*sin(b)+dx,-.0475-.00304*cos(b),z+z0+t*size)
                       for dx in [0,.000115*sin(t*pi)]])
        k.mesh('Thumb scratches',v,[(j,j+1,j+3,j+2) for j in range(0,14,2)],m.fresh if i%3 else m.dull,p)
    # Recessed edge around the actual filter cap rather than any active light.
    cell=k.mat('Cell edge','421B1D',.09,.237,noise=407,bump=.000024)
    for s in [-1,1]:
        k.box('Lens edge',(x+s*.0142,y-.00643,z),(.00051,.00021,.026),cell,p,bevel=.000099)
        k.box('Lens edge',(x,y-.00643,z+s*.0142),(.027,.00021,.00057),cell,p,bevel=.000099)
    part('Stop bezel').material_slots[0].link='OBJECT'
    part('Stop bezel').material_slots[0].material=m.alloy


def panel5(k,root,m):
    """The stop button is inert. Leave the wide space between the two hands
    quiet, with a small laminated label field and the dark reveal below.
    """
    p=part('Panel5')
    stop(k,p,m)
    tag5=tag(k,p,m,-.1185,-.088,'5',.0134,.016)
    tag5.data.size=.0125
    tag5.scale.x=.9
    # Relieved join. Trim the shared sheet to the cut, leave a dark
    # half-millimetre gasket under the second piece of pressed metal.
    shell=controls(p,'Enclosure')[0]
    shell.data=shell.data.copy()
    for v in shell.data.vertices:
        if v.co.x>0:v.co.x=.03353
    shell.modifiers[0].width=.00108
    shell.modifiers[0].segments=3
    k.box('Joint backing',(.034,.003,0),(.017,.0051,.226),m.seal,p,bevel=.001)
    overlay=k.box('Switch strip',(.0894,.00303,0),(.1102,.006,.2287),m.panel,p,bevel=.00093)
    overlay.modifiers[0].segments=3
    # A clipped cover at the top of the strip takes both spare screw seats.
    plate(k,p,'Doubler',chamfer(.0855,.049,.0935,.026,.0035),.0005,-.000465,m.panel,.000204)
    ribbon(k,p,'Stop legend left',[(-.069,-.027),(-.069,.051),(-.068,.054),(-.065,.056),(-.059,.056)],m.type,.00069)
    ribbon(k,p,'Stop legend right',[(.004,.056),(.009,.056),(.012,.054),(.013,.051),(.013,-.027)],m.type,.00069)
    for j,x in enumerate((.046,.125)):
        k.cyl('Switch cover seat',(x,-.00044,.049),.00382,.00098,m.mask,p,YFACE,n=20)
        stud=k._obj('Cover screw',slotted(k,m.alloy,m.seal,15,.00324), (x,-.001,.049),(pi/2,.9-j*.76,0),p)
    for x in (.065,.092,.119):
        letter(k,p,m,x,-.053,'OFF',.00287)
    group(k,p,m,.0465,.132,.002,-.041,'ENGINE',.022,.00063)
    # Aluminium return and gasket under the sloping plate.
    k.box('Lower fold',(0,.019,-.1169),(.279,.025,.0062),m.frame,p,bevel=.0021)
    k.box('Pressure bead',(0,.035,-.119),(.271,.006,.0053),m.seal,p,bevel=.0023)
    for j in range(3):
        k.box('Clip block',(-.107+.102*j,.009,-.1188),(.024,.014,.0039),m.dull,p,bevel=.0012)
    # Corner dummy plug and edge fasteners, never an indicator.
    for x,z in [(-.109,.048),(-.108,-.047)]:
        k.cyl('Blanking screw',(x,-.001,z),.00471,.0022,m.frame,p,YFACE,n=6,bevel=.00045)
        k.cyl('Key',(x,-.0021,z),.00201,.00021,m.seal,p,YFACE,n=6)
    # Keep clear of the rate support, with a dark bridge to the switch box.
    p0=V(base.SWITCH_BOX)
    k.box('Switch back',p0+V((0,.052,-.047)),(.269,.055,.235),m.dark,root,bevel=.009)
    k.box('Switch skirt',p0+V((0,.044,-.146)),(.25,.084,.175),m.mask,root,bevel=.014)
    for j in (-1,1):
        u=p0.x+.111*j
        k.box('Foot bracket',(u,p0.y+.073,4.287),(.021,.051,.079),m.frame,root,bevel=.003)


def perforations(k):
    """Perforated ivory fabric over the foam crown. Closely spaced rows
    folded with the cover, following LOOK 27. The binding stays plain."""
    cloth=k.mat('Perforated ivory','BFB59D',.025,.73,noise=602,bump=.000134)
    t=cloth.node_tree
    link=t.links.new
    bs=t.nodes['Principled BSDF']
    def node(name,x,y):
        a=t.nodes.new('ShaderNode'+name)
        a.location=(x,y)
        return a
    tex=node('TexCoord',-1510,-390)
    pitch=node('Mapping',-1260,-399)
    pitch.inputs['Scale'].default_value=(.764/.0072,1/.0072,1.)
    pitch.inputs['Rotation'].default_value=(0,0,.0127)
    link(tex.outputs['Object'],pitch.inputs[0])
    dist=node('TexVoronoi',-978,-432)
    dist.voronoi_dimensions='2D'
    dist.inputs['Scale'].default_value=1.
    dist.inputs['Randomness'].default_value=.034
    link(pitch.outputs[0],dist.inputs['Vector'])
    dye=node('ValToRGB',-636,-442)
    dye.color_ramp.elements[0].position=.125
    dye.color_ramp.elements[0].color=sh._rgba('51493A')
    dye.color_ramp.elements[1].position=.197
    dye.color_ramp.elements[1].color=sh._rgba('BFB59D')
    dye.color_ramp.elements.new(.164).color=sh._rgba('A3947D')
    link(dist.outputs['Distance'],dye.inputs[0])
    link(dye.outputs[0],bs.inputs['Base Color'])
    dent=node('Bump',-290,-387)
    dent.inputs['Distance'].default_value=.00053
    dent.inputs['Strength'].default_value=.59
    link(bs.inputs['Normal'].links[0].from_socket,dent.inputs['Normal'])
    link(dye.outputs[0],dent.inputs['Height'])
    link(dent.outputs[0],bs.inputs['Normal'])
    return cloth


def overhead(k,root,m):
    """Quilted binding folded against the painted roof. Two compressed
    wrinkles where the taped backing meets the curved roof edge."""
    fabric=perforations(k)
    inner=k.mat('Bound edge','968C7A',.025,.71,noise=670,bump=.000171)
    stitch=k.mat('Ivory twill','C1B69F',0,.82,noise=875,bump=.00018)
    for i,o in enumerate(controls(root,'Crown')[:ROOF_CREASES]):
        s=1 if o.location.x>0 else -1
        # Panel-local underside of the crown. A folded lip extends around the return.
        verts=[];faces=[]
        nu,nv=56,9
        def point(u,v):
            x=-.216+.432*u
            y=-.188+.21*v
            centre=-.095*s+.015*sin(v*2.3+s)+.026*(v-.56)
            delta=x-centre
            crease=exp(-(delta/.009)**2)*.0038
            bulk=exp(-((delta-.015)/.011)**2)*.0024+exp(-((delta+.022)/.016)**2)*.0018
            under=-.0845+(.7+.25*cos(4.6*v))*(crease-bulk)-.004*sin(v*pi)**2
            z=under+.0007*sin(113*x+2*v)*sin(pi*u)
            return (x,y,z)
        for j in range(nv+1):
            for a in range(nu+1):
                q=len(verts)
                verts.append(point(a/nu,j/nv))
                if a and j:faces.append((q-1,q,q-nu-1,q-nu-2))
        cover=k.mesh('Compressed liner',verts,faces,fabric,o,True)
        lining=cover.modifiers.new('CABIN_Twill thickness','SOLIDIFY')
        lining.thickness=.0011
        for v in [0.,1.]:
            line=[point(a/nu,v) for a in range(nu+1)]
            k.tube('Bound seam',line,.00254,inner,o,res=0)
            k.tube('Welt',[V(q)+V((0,.0039*(1-2*v),-.00088)) for q in line],.00061,stitch,o,res=0)
        # Clamping strip on the inner face.
        k.box('Header',(-s*.156,-.158,-.082),(.103,.087,.013),inner,o,bevel=.005)
        for x in [-.195*s,-.119*s]:
            k.cyl('Rivet',(x,-.17,-.089),.0031,.0026,m.dull,o,n=12,bevel=.00039)
    # Buckle and short pieces of dull tape hold the raised checklist overhead.
    card=part('Cue card')
    k.box('Pinch clip',(0,-.003,.065),(.026,.005,.016),m.frame,card,bevel=.00145)
    k.cyl('Checklist axle',(0,-.0043,.074),.0029,.037,m.dull,card,XAXIS,n=16)
    for j,z in enumerate((-.0641,-.0605,-.0613)):
        k.box('Index tab',(-.037+.038*j,.0028-j*.0011,z),(.0198,.00058,.013),
              (m.cord,m.liner,inner)[j],card,(0,.017*(j-1),0),.00019)


def wall_joint(k,root,m):
    """Outer station return, in soft focus at the top of the blue wrist.
    Continue the grey paint down from the breaker panel. No light in the well.
    """
    mat=k.mat('Joint rubber','2D2C2A',.09,.58,noise=271,bump=.000076)
    plate_m=m.frame
    stud=slotted(k,m.dull,m.seal,9,.00398)
    for wall in controls(root,'Sidewall'):
        s=1 if wall.location.x>0 else -1
        x=wall.location.x-s*max(v.co.x for v in wall.data.vertices)
        p=k.empty('Well joint',(x,-1.55,4.561),(0,0,-s*pi/2),root)
        # Two interleaved plates. Upper return with three shouldered fixings.
        plate(k,p,'Seam seal',chamfer(.004,.046,.244,.337,.009),.006,-.0049,mat,.00183)
        plate(k,p,'Flanged cover',chamfer(-.006,.046,.22,.333,.012),.0048,-.0074,plate_m,.00136)
        k.box('Crimp',(.111,-.0045,.041),(.0067,.0081,.308),m.frame,p,bevel=.00251)
        k.box('Seam',(.119,-.0022,.041),(.009,.006,.307),mat,p,bevel=.00165)
        k.box('Right angle',(-.004,-.0067,.155),(.208,.0052,.019),m.frame,p,bevel=.00148)
        k.box('Overlap',(-.004,-.00749,.165),(.192,.00051,.00067),m.seal,p)
        for i,(u,h) in enumerate(((.093,-.093),(.093,-.002),(.093,.088),(.078,.155),
                                  (.015,.155),(-.047,.155),(-.092,.064),(-.092,-.087))):
            y=-.00945 if h==.155 else -.00765
            k.cyl('Backing bushing',(u,y,h),.00464,.0006,mat,p,YFACE,n=24)
            k._obj('Side screw',stud,(u,y-.00023,h),(pi/2,(.87+i*1.739)*s,0),p)
        # Broad shallow pressed feature in the lower cover.
        plate(k,p,'Fold recess',chamfer(.013,.021,.106,.129,.014),.00155,-.00779,mat,.00066)
        plate(k,p,'Pocket cover',chamfer(.013,.021,.103,.125,.012),.0023,-.00969,m.frame,.00105)
        k.box('Lip',(.013,-.00997,.072),(.078,.0029,.008),m.frame,p,bevel=.00137)


def saddle(k,run,m,steel,metal,s,t,index):
    """Fold a thin strip over the pair. Keep the washer clear of both bends."""
    path=[(-.0131,-.00681),(-.0047,-.00681),(-.0040,-.00705),
          (-.0031,-.00859),(-.00218,-.00926),(-.00061,-.00958),
          (.0037,-.00958),(.0051,-.00931),(.00616,-.00863),
          (.00731,-.00678),(.0081,-.00626),(.01145,-.00626),
          (.01216,-.00658),(.0126,-.00708)]
    ring=path+[(u,v+.00129) for u,v in reversed(path)]
    if s<0:ring.reverse()
    verts=[(s*u,v,t+h) for h in (-.005,.005) for u,v in ring]
    n=len(ring)
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    strap=k.mesh('Wire staple',verts,faces,steel,run,bevel=.000306)
    strap.modifiers[0].angle_limit=1.21
    strap.modifiers[0].segments=2
    for i,face in enumerate(strap.data.polygons[2:]):
        if i not in (len(path)-1,n-1):face.use_smooth=True
    k.cyl('Truss seat',(-s*.0089,-.00693,t),.00352,.00062,m.mask,run,YFACE,n=24)
    k._obj('Fastener',slotted(k,metal,m.dark,10,.00301),
           (-s*.0089,-.00736,t),(pi/2,1.46*index+.677*s,0),run)


def reveal(k,root,m):
    """A narrow return flange between the glare fence and the removable
    window insert. Keep the entire velvet aperture, bus and marking to LEFT/RIGHT.
    """
    steel=k.mat('Passivated bracket','565C5D',.44,.54,noise=360,bump=.0001)
    felt=k.mat('Baffle flock','2D3132',.018,.82,noise=772,bump=.00017)
    web=k.mat('Loom rubber','37332E',.13,.445,noise=433,bump=.000118)
    metal=k.mat('Shadow fittings','737872',.52,.4,noise=259,bump=.000096)
    for s in (-1,1):
        # Work in panel-like axes, -Y towards the crew, X across the opening.
        a,b,c=[V((s*x,y,z)) for x,y,z in base.LM_WINDOW]
        mount=b+V((-s*.09,-.006,.015))
        tilt=atan2(b.y-a.y,a.z-b.z)
        run=k.empty('Glare return',mount,(-tilt,0,pi),root)
        span=(a-b).length
        k.box('Backing',(.0,.021,span*.495),(.0388,.047,span),felt,run,bevel=.004)
        k.box('Turned edge',(-s*.0127,-.0022,.316),(.021,.0069,.612),steel,run,bevel=.0026)
        k.box('Felt edging',(-s*.0186,-.005,.316),(.0084,.0051,.608),felt,run,bevel=.0022)
        k.box('Folded web',(s*.012,-.003,.319),(.009,.0043,.626),web,run,bevel=.0019)
        # Short tucked loom, two leads coalesce into a bound run.
        for h in [-1,1]:
            wire=path([(s*(.0014+h*.0018+.00054*sin(i*1.9)), -.0057-.00092*sin(i*.95),.018+.0487*i) for i in range(13)],4)
            k.tube('Return wire',wire,.00164,web if h>0 else m.mask,run)
        for j,t in enumerate(CLIPS):
            saddle(k,run,m,steel,metal,s,t,j)
        # The upper and lower ends disappear behind solid folds.
        k.box('Corner return',(0,.005,.618),(.038,.044,.047),m.mask,run,bevel=.005)
        k.box('Toe return',(0,.027,.021),(.041,.059,.036),m.mask,run,bevel=.004)


def build():
    with base.collection('CABIN'):
        root=base.section('CABIN')
        k=sh._Kit('CABIN_LM')
        m=finish_materials(k)
        pressure_return(k,root,m)
        clear_mounts(k,root,m)
        fit_panel4(k,root,m)
        checklist(k,root,m)
        handhold(k,root,m)
        shelf(k,root,m)
        wires(k,root,m)
        dress_controls(k,root,m)
        paint(k,root,m)
        braid_material(m.braid)
        panel5(k,root,m)
        wall_joint(k,root,m)
        overhead(k,root,m)
        reveal(k,root,m)
        import region_cabin_use as use
        use.refine(k,root,m)
        # Release superseded shared shapes. Never touch another package.
        unused=[d for items in (bpy.data.meshes,bpy.data.curves) for d in items
                if d.name.startswith("CABIN_") and d.users==0]
        if unused:bpy.data.batch_remove(ids=unused)
