"""Receiving yoke, fixed components only. World metres, no render-time dependencies.

The two light seats are at the *underside* and top of the SW outrigger.
Each pocket starts at a split flange. Only the REAR face bridges that gap.
Static hardware is batched by location and use. All edges are made at build
time. The 22 small built-in type labels are separate curve objects.
"""
import math
import random
from math import pi, sin, cos, tau
import bpy
from mathutils import Vector as V, Matrix
import base
import shared
import craft

SEED = 12357
N_GIRDERS = N_RAILS = N_TIES = N_TRACK = 2
N_CORNERS = N_PADS = N_FEET = N_HATCHES = 4
N_POCKETS = 4
N_MAST = 1
N_LIGHT_LANDS = 2
N_GUSSETS = N_WITNESS = 12
N_LOOMS = N_BUS = N_TARGETS = 8
N_SADDLES = 18
N_GRIPS, N_EYES = 14, 10
N_WELDS, N_PLATES = 6, 4
BOLTS_PER_PAD = 8
SIDES = (-1,1)
X,Y,Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
R = base.FRAME_Z
HALF_X,HALF_Y = (v/2 for v in base.FRAME_SIZE[:2])
LAND = abs(base.ROOTS[0][1])
CROSS = LAND + .25
BACK = abs(base.REAR[0][1])
PIN = abs(base.PINS[0][0])
IN,OUT = PIN-base.HOOK_DX, PIN+base.HOOK_DX
GX = abs(base.MAST[0])
HIGH, LOW = base.MAST[2]-.16, 3.13
END = HALF_Y - .435
DECK = base.SPINE_Z+base.SPINE_SIZE[2]/2
POST = CROSS+.03
# Selected interventions are kept independent of the random seed.
REPLACEMENT_GRIP = 5
CHIPPED_GRIPS = (1,4,7,12)
UNTETHERED_GRIPS = (3,6,10,13)
SCUFFED_LANDS = ((-1,1),(1,1),(1,-1))
RELIEF_TWIST_DEG = 11.5

def burnished():
    """Graphite hardcoat cut through locally at the outer rim of the shoe.
    Real scales in world metres. The sporadic wear follows the gloved edge.
    Narrow lines parallel to the rail affect roughness before they affect colour.
    """
    m=shared._surface('FRAME_Hardcoat','#58626B',.55,.406)
    nt=m.node_tree
    P=craft.principled(m)
    pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    y=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos,y.inputs[0])
    def mathnode(op,a,b,clamp=False):
        nd=nt.nodes.new('ShaderNodeMath')
        nd.operation=op
        nd.use_clamp=clamp
        for s,v in zip(nd.inputs,(a,b)):
            if hasattr(v,'node'): nt.links.new(v,s)
            else: s.default_value=v
        return nd.outputs[0]
    def noise(vec,scale,detail):
        n=nt.nodes.new('ShaderNodeTexNoise')
        nt.links.new(vec,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Roughness'].default_value=.574
        n.inputs['Detail'].default_value=detail
        return n.outputs[0]
    def gradient(f,lo,hi,start=.25,stop=.75):
        n=nt.nodes.new('ShaderNodeValToRGB')
        for el,x,c in zip(n.color_ramp.elements,(start,stop),(lo,hi)):
            el.position=x
            el.color=shared.linear(c)
        nt.links.new(f,n.inputs[0])
        return n.outputs[0]
    aniso=nt.nodes.new('ShaderNodeVectorMath')
    aniso.operation='MULTIPLY'
    nt.links.new(pos,aniso.inputs[0])
    aniso.inputs[1].default_value=(.155,3.8,2.2)
    grain=noise(aniso.outputs[0],97.,2.)
    patches=noise(pos,26.2,4.)
    # Abrasion rolls irregularly over the bevel to the plate.
    band=mathnode('MULTIPLY',mathnode('ADD',y.outputs[1],LAND+.034),22.,True)
    wear=mathnode('ADD',mathnode('ADD',mathnode('MULTIPLY',grain,.26),
                     mathnode('MULTIPLY',patches,.59)),mathnode('MULTIPLY',band,.46))
    color=gradient(wear,'#3E4549','#8D9698',.271,.769)
    rough=mathnode('SUBTRACT',mathnode('ADD',.342,mathnode('MULTIPLY',grain,.468)),
                   mathnode('MULTIPLY',wear,.323),True)
    nt.links.new(color,P.inputs['Base Color'])
    nt.links.new(rough,P.inputs['Roughness'])
    micro=nt.nodes.new('ShaderNodeBump')
    nt.links.new(grain,micro.inputs['Height'])
    micro.inputs['Strength'].default_value=.24
    micro.inputs['Distance'].default_value=.000061
    nt.links.new(micro.outputs['Normal'],P.inputs['Normal'])
    return m

def fretting(q,i,depth):
    """Crescent marks made across the pocket by slipping extraction tools."""
    for k in range(6):
        start=rng.uniform(.14,2.83) if i%2 else rng.uniform(1.74,4.8)
        extent=rng.uniform(.178,.99)
        r=.0323+rng.uniform(.0006,.008)
        w=rng.uniform(.00037,.00157)
        a=[]
        b=[]
        for j in range(14):
            theta=start+extent*(j/13)
            u=cos(theta)*X+sin(theta)*Y
            a.append(q+u*r+Z*(.000064+k*.000013))
            b.append(a[-1]-u*w*(.1+sin(pi*j/13))*rng.uniform(.77,1.1))
        ids=loop(a+b[::-1])
        for j in range(13):
            face((ids[j],ids[j+1],ids[-j-2],ids[-j-1]),'aged' if k%3==0 else 'Ti')
    # Three turned rings along the edge of the hex washer
    for j in range(3):
        rad=.0171+j*.00105
        flange(q-Z*(depth*.22-.00006),Z,rad,rad-.00034,.00014,'aged',40)

def scuffed_lip(p,dx):
    """Interrupted rubbed crest, scraped back almost to the parent metal."""
    # Polishing occurs in separate runs of different lengths along the crest
    polish=((.042,.018),(.172,.011),(.237,.027),(.324,.012),(.409,.043),(.566,.022))
    for j in range(128):
        x=.003+j*.00505
        amount=max(max(0,1-abs(x-c)/half) for c,half in polish)
        bb=.0034*(amount-.26)+.00046*sin(j*.235+sin(j*.057))
        q=p+X*(dx*(.003+j*.00505))
        h=.00025+.00066*amount+rng.uniform(-.00034,.00042)
        b=loop([q+Y*w+Z*z for w,z in ((-.0021,-.0011),(.0024,-.0011),(.0024,.00032),(.0007+bb*.31,h+.00054),(-.0026,h-.00002))])
        if j:
            skin(b,a,('nickel' if bb>.00138 else 'aged' if bb<-.00119 else 'extrusion'))
        else: face(b,'aged')
        a=b
    face(a[::-1],'aged')
    for j in range(55):
        d=rng.uniform(.02,.571)
        a=rng.uniform(-.34,.26)
        u=cos(a)*X+sin(a)*Y
        scrape(p+X*dx*d-Y*rng.uniform(.0072,.023)+Z*(.00011+.000003*j),u,Z.cross(u),
               rng.uniform(.002,.033),rng.uniform(.0007,.003),rng.choice(('Ti','aged','gunmetal','primer')))

def finishes():
    """Brighter, machined edges between darker, anodised members."""
    m = {key:shared.material(key,'FRAME_') for key in
         ('alloy','ivory','graphite','ink','rubber','yellow')}
    for name,c,me,rough in (
        ('satin','#B9C4C9',.31,.379),
        ('blanket','#BEBEB5',.43,.375),('linen','#918F87',.23,.52),
        ('binding','#696861',.18,.54),
        ('extrusion','#939FA5',.48,.37),('primer','#686D6C',.39,.47),
        ('aged','#6A747C',.45,.39),('Ti','#B5B3AA',.86,.26),
        ('nickel','#C4CFD1',.85,.23),('grease','#212328',.48,.28),
        ('tarnish','#706155',.67,.41),('braid','#62594B',.41,.53),
        ('sleeve','#373332',.12,.6),('gold','#CD9131',.29,.43),
        ('wrap','#C9C3B5',.16,.53),('gunmetal','#474B4E',.69,.39)):
        m[name]=shared._surface('FRAME_'+name,c,me,rough)
    for i,k in enumerate(('extrusion','graphite','alloy','aged','primer','Ti','gunmetal','tarnish')):
        # These are batched meshes. Treat a press fitting, a clip and its
        # parent bar as different lots, even where they share one object.
        craft.vary(m[k],hue=.012,value=.249,rough=.173,scale=3+i*.651,seed=i+.24)
        nt=m[k].node_tree
        shade=nt.nodes.new('ShaderNodeNewGeometry').outputs['Random Per Island']
        oi=next(n for n in nt.nodes if n.type=='OBJECT_INFO')
        for link in list(oi.outputs['Random'].links):
            nt.links.new(shade,link.to_socket)
        nt.nodes.remove(oi)
    for i,k in enumerate(('blanket','linen')):
        craft.vary(m[k],hue=.01,value=.22,rough=.16,scale=17,seed=.28+i)
    m['hardcoat']=burnished()
    return m

# ---- Small static mesh kit. All coordinates in metres, no operator context.
def group(name):
    global label, verts, faces, mids, smooth, keys
    if label: flush()
    label='FRAME_'+name
    verts,faces,mids,smooth,keys=[],[],[],[],{}

def flush():
    global label
    if not faces: return
    me=bpy.data.meshes.new(label)
    me.from_pydata(verts,[],faces)
    for k in keys: me.materials.append(mats[k])
    me.polygons.foreach_set('material_index',mids)
    me.polygons.foreach_set('use_smooth',smooth)
    me.update()
    o=bpy.data.objects.new(label,me)
    col.objects.link(o)
    label=None
    return o

def face(indices,mat,sm=False):
    faces.append(tuple(indices))
    mids.append(keys.setdefault(mat,len(keys)))
    smooth.append(sm)

def loop(points):
    a=len(verts)
    verts.extend(points)
    return list(range(a,len(verts)))

def skin(a,b,m,sm=False):
    for j in range(len(a)):
        face((a[j-1],a[j],b[j],b[j-1]),m,sm)

def box(p,d,m='graphite',b=.004,axes=(X,Y,Z),edge=None):
    """True three-face mitres with separate metal on rubbed bevels."""
    p=V(p)
    e=edge or m
    b=min(b,min(d)*.4)
    if b<.00001:
        h=[u*(w*.5) for u,w in zip(axes,d)]
        a=len(verts)
        for i,j,k in shared._SIGNS:
            verts.append(p+i*h[0]+j*h[1]+k*h[2])
        for f in shared._BOX_FACES: face([a+i for i in f],m)
        return
    rings=[]
    for s in SIDES:
        center=p+axes[2]*s*(d[2]*.5-b)
        h,w=d[0]*.5,d[1]*.5
        ring=loop([center+axes[0]*u+axes[1]*v for u,v in (
            (-h+b,-w),(h-b,-w),(h,-w+b),(h,w-b),
            (h-b,w),(-h+b,w),(-h,w-b),(-h,-w+b))])
        cap=loop([center+axes[0]*u*(h-b)+axes[1]*v*(w-b)+axes[2]*(s*b)
                  for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))])
        face(cap[::s],m)
        for j in range(4):
            face([ring[2*j],ring[2*j+1],cap[(j+1)%4],cap[j]][::s],e)
            face([ring[2*j-1],ring[2*j],cap[j]][::s],e)
        rings.append(ring)
    a,c=rings
    for j in range(8):
        face((a[j-1],a[j],c[j],c[j-1]),m if j%2 else e)

def basis(w):
    u=(Z if abs(w.z)<.91 else X).cross(w).normalized()
    return u,w.cross(u),w

def bar(a,b,w,m='extrusion',h=None,ch=.005,edge=None):
    a,b=V(a),V(b)
    box((a+b)/2,(w,h or w,(b-a).length),m,ch,basis((b-a).normalized()),edge)

def circle(p,r,u,v,n,phase):
    return loop([p+r*(cos(j*tau/n+phase)*u+sin(j*tau/n+phase)*v) for j in range(n)])

def turned(p,w,profiles,n=16,phase=0,closed=False,soft=True):
    """Lathe. profiles=(height, radius, finish on segment ending here)."""
    u,v,w=basis(V(w).normalized())
    p=V(p)
    rings=[circle(p+w*h,r,u,v,n,phase) for h,r,m in profiles]
    if not closed:
        face(rings[0][::-1],profiles[0][2])
        face(rings[-1],profiles[-1][2])
    for i in range(0 if closed else 1,len(rings)):
        h,r,m=profiles[i]
        skin(rings[i-1],rings[i],m,soft and abs(h-profiles[i-1][0])>1e-5)

def cyl(p,w,r,l,m='alloy',n=12,phase=0):
    turned(p,w,[(-l/2,r,m),(l/2,r,m)],n,phase,soft=n>8)

def flange(p,w,rad,bore,h,m='alloy',n=20):
    turned(p,w,[(-h/2,rad,m),(h/2,rad,m),(h/2,bore,m),(-h/2,bore,'aged')],n,closed=True)

def pierced(p,u,v,outline,bore,thick,m='extrusion',inner='aged',lip=None):
    """Extrude a web with a genuine opening, matching winding either hand."""
    p,u,v=V(p),V(u),V(v)
    w=u.cross(v).normalized()
    def ring(poly,h):
        return loop([p+u*x+v*y+w*h for x,y in poly])
    a,b=ring(outline,-thick/2),ring(outline,thick/2)
    d,c=ring(bore,-thick/2),ring(bore,thick/2)
    skin(a,b,m)
    skin(c,d,inner)
    skin(b,c,lip or m)
    skin(d,a,lip or m)

def octagon(h,w,c):
    return [(-h+c,-w),(h-c,-w),(h,-w+c),(h,w-c),
            (h-c,w),(-h+c,w),(-h,w-c),(-h,-w+c)]

def window(p,u,v,h,w,t,border,m='extrusion'):
    pierced(p,u,v,octagon(h,w,min(h,w)*.32),
            octagon(h-border,w-border,min(h,w)*.35),t,m)

# ---- Major load paths.
# Thin roll-formed booms in the middle of the west girder. They flare at
# the actual plate joints, leaving a narrow clear view of the night coast.
WEST_STATIONS=(
    (-END,.100,0.),(-POST,.100,0.),(-5.16,.061,.024),
    (-3.44,.047,.079),(-2.67,.044,.103),(-.10,.043,.126),
    (.58,.044,.127),(2.891,.047,.035),(3.44,.062,.00),
    (3.625,.099,.00),(base.MAST[1],.100,.00),(END,.100,.00))

def anchor(s,y,z):
    if s>0: return (GX,y,z)
    for (a,h,l),(b,k,r) in zip(WEST_STATIONS,WEST_STATIONS[1:]):
        if a<=y<=b:
            shift=l+(r-l)*(y-a)/(b-a)
            return (-GX+(shift if z==HIGH else -shift),y,z)
    return (-GX,y,z)

def light_chord(z):
    for i,(y,b,shift) in enumerate(WEST_STATIONS):
        a=V(anchor(-1,y,z))
        profile=[(-1,.084),(-.85,.102),(-.27,.102),(-.22,.098),
                 (.45,.098),(.51,.102),(.88,.102),(1,.088),
                 (1,.073),(.69,.067),(.69,-.069),(1,-.077),
                 (1,-.093),(.83,-.102),(-.84,-.102),(-1,-.09),
                 (-1,-.071),(-.69,-.066),(-.69,.065),(-1,.072)]
        r=loop([a+X*x*b+Z*h for x,h in profile])
        if i:
            for j in range(len(r)):
                m='aged'
                if j in (0,1,6,7,13,15,16,19): m='alloy'
                if j in (4,8,9,12,14,18):m='extrusion'
                if j==2: m='satin' if i in (3,4,6,7,9) else 'extrusion'
                if j==5 and i in (2,5,8,11): m='satin'
                face((last[j-1],last[j],r[j],r[j-1]),m)
        else: face(r[::-1],'primer')
        last=r
    face(last,'aged')
    # Small splice keys stop just short of the underslung grip route.
    for y in ((-4.873,-1.86,1.62,2.838) if z==HIGH else (-3.44,-.616,2.45)):
        p=V(anchor(-1,y,z))
        box(p,(.14,.084,.224),'primer',.008,edge='extrusion')
        for j in SIDES:
            box(p+Y*j*.056,(.137,.018,.222),'Ti',.003)
        cyl(p+Z*.119,Z,.032,.022,'alloy',8)
        cyl(p+Z*.135,Z,.018,.011,'gunmetal',6)

def girder(s):
    """Thin Warren diagonals, heavy collars only at the four lift points."""
    x=GX*s
    group('West_chords' if s<0 else 'East_chords')
    # projected width is only a few pixels in the establishing shot
    for z in (HIGH,LOW):
        if s<0:
            light_chord(z)
            continue
        box((x,0,z),(.167,END*2,.19),'aged',.014,edge='extrusion')
        box((x+.012*s,0,z+.092),(.198,END*2,.019),'extrusion',.004)
        box((x,0,z-.09),(.196,END*2,.023),'primer',.005)
    ys=(-END,-POST,-2.67,.58,base.MAST[1],POST,END)
    for i,(a,b) in enumerate(zip(ys,ys[1:])):
        za,zb=(HIGH,LOW) if i%2 else (LOW,HIGH)
        bar(anchor(s,a,za),anchor(s,b,zb),.079 if s<0 else .098,'extrusion' if i in (0,3,4) else 'aged',.121,.012)
        for y,z in ((a,za),(b,zb)):
            if y==a and i>0: continue
            box(anchor(s,y,z),(.245,.305,.245),'graphite',.026,(X,Y,Z),'aged')
    for y in (-END,-POST,POST,END):
        box((x,y,(HIGH+LOW)*.5),(.29,.23,HIGH-LOW+.11),'aged',.015,edge='alloy')
        for z in (HIGH,LOW):
            box((x,y,z),(.36,.36,.32),'aged',.04)
    # triangulate in plan, especially on the load-bearing spine side
    for y in (-POST,POST):
        for z in (LOW,HIGH):
            if s<0 and y<0 and z==LOW:
                # dog-leg under the tracker sweep across to the aft member
                bar((x,y,z),(s*5.468,-(BACK+.23),z+.03),.155,'aged',.162,.012)
                bar((s*5.468,-(BACK+.23),z+.03),(s*4.83,-(BACK+.23),R),.135,'aged',.154,.011)
                bar((s*5.468,-(BACK+.23),z+.03),(x,-(BACK+.23),z),.151,'extrusion')
            elif s<0 and y<0: bar((x,y,z),(-5.132,-5.41,R+.295),.135,'aged',.154,.011)
            else: bar((x,y,z),(s*4.83,y,R),.135,'aged',.154,.011)
            bar((x,y,z),(s*7.78,y,R),.14,'extrusion',.14,.012)
        box(((HALF_X-.224)*s,y,R),(.322,.45,.43),'graphite',.046,edge='extrusion')
        for d in SIDES:
            bar((7.81*s,y,R),(x,y+d*2.19,R),.103,'aged',.121,.009)
            box((x,y+d*2.19,R),(.24,.22,.275),'extrusion',.022)
            bar((x,y+d*2.19,R),anchor(s,y+d*2.19,HIGH if y*d>0 else LOW),.11,'aged')
    for y in (-END,END):
        bar((x,y,LOW),(s*4.395,y,HIGH),.103,'extrusion',.104,.007)
        bar((x,y,HIGH),(s*4.395,y,LOW),.078,'aged')
        bar((x,y,LOW),(s*7.83,math.copysign(POST,y),R),.09,'aged')
        bar((x,y,HIGH),(s*7.83,math.copysign(POST,y),R),.09,'aged')

def outer_tie(s):
    group('End_tie_'+str(s))
    y=s*END
    for z in (LOW,HIGH):
        # small cap flanges catch a thin broken highlight above the sea
        box((0,y,z),(GX*2,.123,.145),'aged',.008)
        box((0,y,z-.071),(GX*2,.146,.018),'extrusion',.004)
        for x in (-4.39,-1.35,1.35,4.39):
            box((x,y,z),(.17,.164,.174),'extrusion',.015)
    for k in SIDES:
        bar((k*4.4,y,HIGH),(k*1.35,y,LOW),.064,'aged',.085,.006)
        bar((k*4.4,y,LOW),(k*4.4,y,HIGH),.104,'extrusion')
        for z in (LOW,HIGH):
            bar((k*4.4,y,z),(k*3.16,s*(BACK+.21),R),.095,'aged',.106,.009)
        # shallow depth between the lighter end tie and reaction beam
        bar((k*4.4,y,LOW),(k*6.45,s*POST,LOW),.088,'aged')
    # leave an uninterrupted opening over the watch glass
    bar((-1.35,y,LOW),(0,y,HIGH),.058,'aged')
    bar((1.35,y,LOW),(0,y,HIGH),.058,'aged')

def corner(s,t):
    group('Corner_'+str(s)+'_'+str(t))
    x,y=GX*s,END*t
    for z,b in ((HIGH,-1),(LOW,1)):
        window((x-.37*s,y-.36*t,z),s*X,t*Y,.64,.61,.079,.146,
               'tarnish' if s==t and b==1 else 'extrusion')
    # two upright triangular web stiffeners per corner
    for b,z in ((1,LOW),(-1,HIGH)):
        stiffener((x+.153*s,y,z),-t*Y,Z*b,1.16,.94,
                  'alloy' if (s,t,b)==(-1,-1,-1) else 'aged')
    stiffener((x,y+.15*t,LOW),-s*X,Z,1.14,1.03,'extrusion')

def stiffener(p,u,v,h,w,m):
    outer=[(0,0),(.95,0),(1,.06),(1,.15),(.17,1),(.06,1),(0,.94)]
    hole=[(.158,.166),(.651,.166),(.688,.201),(.68,.253),(.246,.696),(.19,.69),(.158,.635)]
    pierced(p,u*h,v*w,outer,hole,.058,m)
    bar(V(p)+u*h+v*.126*w,V(p)+u*.149*h+v*w,.078,'extrusion',.056,.007)

def feet():
    group('Spine_trunnions')
    for s in SIDES:
        for x in (base.SPINE_X-1.08,base.SPINE_X+1.08):
            y=POST*s
            box((x,y,DECK+.044),(.494,.724,.088),'graphite',.014)
            box((x,y,DECK+.105),(.425,.625,.056),'alloy',.01)
            cyl((x,y,DECK+.194),Z,.175,.147,'gunmetal')
            bar((x,y,DECK+.22),(x,y,R),.248,'aged',.279,.017)
            bar((x,y,DECK+.22),(GX,y,LOW),.186,'extrusion',.189,.011)
            for d in SIDES:
                bar((x,y+.26*d,DECK+.13),(x,y,R-.54),.079,'extrusion')

def track(x):
    group('Fork_land_'+str(x))
    z=base.TRACK_Z
    box((x,(HALF_Y+CROSS)/2,z),(.303,HALF_Y-CROSS-.042,.356),'graphite',.022)
    for i in SIDES:
        box((x,(HALF_Y+CROSS)/2,z+i*.177),(.377,HALF_Y-CROSS-.04,.045),'extrusion',.006)
        box((x+i*.138,(HALF_Y+CROSS)/2,z+.204),(.052,HALF_Y-CROSS-.04,.02),'Ti',.003)
    box((x,HALF_Y-.065,z),(.515,.13,.568),'aged',.016,edge='alloy')
    for d in SIDES:
        bar((x,END,z),(math.copysign(GX,x),END,z+d*.72),.14,'extrusion')

def slot_flange(p,u,v,h,k,side,finish):
    """Relieved section with a milled aperture and a bright 5 mm corner chamfer."""
    p=V(p)
    w=u.cross(v)
    def ring(x,y,b,z):
        pts=[]
        for j in range(4):
            a=j*pi/2
            sx,sy=(1 if j in (3,0) else -1),(1 if j<2 else -1)
            for i in range(5):
                theta=a+i*pi/8
                pts.append(p+u*((x-b)*sx+b*cos(theta))+v*((y-b)*sy+b*sin(theta))+w*z)
        return loop(pts)
    h,k=h*.5,k*.5
    hx,ky=h-.087,k-.036
    a=ring(h,k,.018,-.026)
    b=ring(h,k,.018,.022)
    c=ring(h-.004,k-.004,.015,.026)
    d=ring(hx,ky,.086,.026)
    e=ring(hx-.006,ky-.006,.080,.020)
    f=ring(hx-.006,ky-.006,.080,-.026)
    skin(a,b,'aged')
    skin(b,c,'extrusion')
    skin(c,d,finish)
    skin(d,e,'alloy' if side<0 else 'extrusion')
    skin(e,f,'gunmetal')
    skin(f,a,'aged')

def pierced_rail(a,b,s):
    """Machine the outer plate both sides. The bracket at INSPECT needs a
    shallow inverted channel and a clearance cut under the west rail."""
    x,w,y=(a+b)/2,b-a,s*CROSS
    west=a<-7 and s<0
    if west:
        spans=((a,-6.108),(-4.656,b))
    else:
        spans=((a,b),)
    for left,right in spans:
        mid=(left+right)/2
        box((mid,y,R),(right-left,.087,.342),'graphite',.009)
        box((mid,s*(LAND+.027),R),(right-left,.054,.386),'gunmetal',.009,edge='extrusion')
        for i in (left+.33,right-.33):
            box((i,y,R),(.048,.42,.35),'extrusion',.005)
    for u in (a+.059,b-.059):
        box((u,y,R),(.118,.423,.381),'aged',.009)
    for i in SIDES:
        z=R+i*.184
        flange_spans=spans
        for left,right in flange_spans:
            mid=(left+right)*.5
            for d in SIDES:
                box((mid,y+d*.19,z),(right-left,.077,.052),'aged',.005,edge='extrusion')
        if w>3:
            sign=1 if x>0 else -1
            ends=(OUT,OUT+.681,4.420,4.656 if west else 4.96,6.108,6.77,7.61,7.81)
            relieved=(1,3,5)
        else:
            sign=1
            ends=(a,a+.32,-.146,.146,b-.32,b)
            relieved=(1,3)
        for j,(l,r) in enumerate(zip(ends,ends[1:])):
            if west and j==3: continue
            center=(sign*(r+l)*.5,y,z)
            if j in relieved and not (west and j==3):
                slot_flange(center,i*X,Y,r-l-.006,.307,i,'aged' if s<0 else 'extrusion')
                box((center[0],y,R),(r-l-.118,.082,.331),'ink',.006)
                if j==1 and w>3:
                    # Local tabs on one side of each aperture for gear pinning
                    for dz in SIDES:
                        bolt(V(center)+Z*(i*.025)+X*(dz*.414),Z*i,.024,'extrusion','aged',10)
            else:
                box(center,(r-l,.305,.052),'aged' if j!=2 else 'primer',.006)
        # dark seals divide the front face from the depressed main web
        for left,right in flange_spans:
            mid=(left+right)*.5
            box((mid,s*(LAND+.039),z-i*.014),(right-left-.022,.046,.054),'primer',.006,edge='aged')
            box((mid,s*(LAND+.448),z-i*.012),(right-left-.02,.038,.044),'extrusion',.003)
    # Pins retain lower replaceable wear plates
    for d in SIDES:
        p=V((x+d*(w*.5-.17),y,R-.209))
        box(p-Z*.017,(.294,.471,.038),'graphite',.009,edge='aged')
        for k in SIDES: bolt(p+Y*k*.154-Z*.034,-Z,.034,'extrusion','gunmetal')

def reaction_detail(s):
    """Intermittent wear liners, two central tension stays and shear tabs."""
    y=s*(BACK+.231)
    group('Reactions_%d'%s)
    for t in SIDES:
        for x in (-PIN,PIN):
            for d in SIDES:
                p=V((x+d*(base.HOOK_DX+.073),s*6.104,R+t*.206))
                box(p,(.098,.516,.017),'extrusion',.004)
                for q in (-.176,.176):
                    bolt(p+Y*q+Z*.008*t,t*Z,.021,'Ti','gunmetal',8)
            p=V((x,y,R+t*.17))
            box(p,(1.736,.218,.031),'aged',.004)
        p=V((0,y,R+t*.17))
        box(p,(.41,.324,.064),'extrusion',.009)
        for d in SIDES:
            bolt(p+X*d*.115+Z*t*.03,t*Z,.032,'Ti','gunmetal')
            bar((d*.114,y,R+t*.095),(d*.68,s*CROSS,R+t*.095),.048,'aged',.072,.004)
    # Compression rib through the midpoint
    box((0,s*(CROSS+BACK+.23)*.5,R),(.11,BACK+.23-CROSS,.19),'aged',.012)
    box((0,s*CROSS,R+.227),(.251,.47,.041),'extrusion',.008)
    for t in SIDES:
        cyl((0,s*CROSS+t*.152,R+.257),Z,.057,.036,'graphite')
        cyl((0,s*CROSS+t*.152,R+.273),Z,.039,.014,'Ti',8)
        cyl((0,s*CROSS+t*.152,R+.283),Z,.021,.007,'gunmetal',6)

def carriage(s):
    group('North_rail' if s==1 else 'South_rail')
    y=s*CROSS
    for a,b in ((-7.81,-OUT),(-IN,IN),(OUT,7.81)):
        pierced_rail(a,b,s)
    box((0,s*(BACK+.231),R),(GX*2,.269,.285),'graphite',.017)
    for i in SIDES:
        box((0,s*(BACK+.231),R+i*.149),(GX*2,.301,.044),'aged',.005)
        if s==i==-1:
            bar((-GX,-6.32,R),(-4.39,-(BACK+.228),R),.136,'aged',.162,.011)
        else: bar((i*GX,s*POST,R),(i*4.39,s*(BACK+.228),R),.137,'aged',.142,.011)
        bar((i*GX,s*(BACK+.24),R),(i*GX,s*POST,R),.14,'aged')
    for i in SIDES:
        x=i*PIN
        for d in SIDES:
            q=x+(base.HOOK_DX+.073)*d
            box((q,s*(LAND+BACK+.25)/2,R),(.146,BACK-LAND+.23,.387),'graphite',.015,edge='aged')
            for dz in SIDES:
                box((q,s*(LAND+BACK+.25)/2,R+dz*.19),(.146,BACK-LAND+.18,.026),'aged',.005)
            bar((q,s*(BACK+.19),R),(q+.81*d,s*CROSS,R),.092,'aged',.122,.006)

def bolt(p,w,r=.023,finish='Ti',seat='aged',n=12,angle=None):
    """Washer bears at p. Turned recess around a darker socket."""
    p=V(p)
    if angle is None: angle=rng.uniform(0,pi/3)
    cyl(p+w*(.09*r),w,r*1.31,.21*r,seat,n)
    cyl(p+w*(.44*r),w,r,.54*r,finish,6,angle)
    cyl(p+w*(.715*r),w,r*.481,.026*r,'grease',6,angle)
    cyl(p+w*(.735*r),w,r*.315,.032*r,'gunmetal',6,angle)

def sink(p,u,v,h,k,r,t,m,edge='extrusion',near=False):
    """A rectangular block milled through, with inner wall and turned screw.
    p lies on the outside surface. h,k are half extents. Depth t is inward.
    """
    w=u.cross(v)
    p=V(p)
    n=36 if near else 16
    def point(a):
        x,y=cos(a),sin(a)
        return (max(-1,min(1,x/max(.0001,abs(y))))*h,
                max(-1,min(1,y/max(.0001,abs(x))))*k)
    outer=[point((i/n+.125)*tau) for i in range(n)]
    if near:
        # heads sit 12 mm closer to the front than the centre of the plate
        outer=[(x,y-.012) for x,y in outer]
    hole=[(r*cos((i/n+.125)*tau),r*sin((i/n+.125)*tau)) for i in range(n)]
    pierced(p-w*t*.5,u,v,outer,hole,t,m,'grease')
    # turned collet with a black annulus around the head
    turned(p,w,[(-.94*t,r,edge),(-.026*t,r,edge),(-.129*t,.893*r,edge),
                (-.854*t,.893*r,'gunmetal'),(-.854*t,.57*r,'grease'),
                (-.94*t,.57*r,'grease')],n,closed=True)
    ang=rng.random()*pi
    if near:
        # broached hex bore with relieved corners
        turned(p,w,[(-.91*t,.704*r,'gunmetal'),(-.304*t,.704*r,'Ti'),
                    (-.22*t,.644*r,'nickel'),(-.22*t,.396*r,'Ti'),
                    (-.91*t,.396*r,'grease')],36,closed=True)
        turned(p,w,[(-.871*t,.417*r,'grease'),(-.211*t,.482*r,'Ti'),
                    (-.211*t,.352*r,'Ti'),(-.31*t,.311*r,'aged'),
                    (-.85*t,.311*r,'grease')],6,ang,True,False)
        cyl(p-w*t*.84,w,r*.32,t*.035,'rubber',6,ang)
    else:
        bolt(p-w*t*.901,w,min(.599*r,.956*t),'Ti','gunmetal',12,ang)

def paint_mark(p,u,v,length,direction,width=.006,m='gold',depth=.0007):
    """Hand-dabbed inspection paint, with a dry edge over the earlier mark."""
    a=cos(direction)*u+sin(direction)*v
    w=u.cross(v)
    b=w.cross(a)
    seed=int(abs(p.x)*2000+abs(p.y)*1400)
    r=random.Random(seed)
    center=V(p)
    # Width and skew vary independently of socket rotation.
    width*=r.uniform(.85,1.24)
    if m=='tarnish': width*=.81
    rows=(0,.062,.18,.35,.53,.68,.782,.89,.951,1)
    for j,t in enumerate(rows):
        g=(.48,.79,1.14,1.05,1,.92,.861,.74,.49,.17)[j]
        mid=center+a*t*length+b*(t*t*width*.215+r.uniform(-.042,.042)*width)
        d=r.uniform(.34,.54)*width*g
        e=r.uniform(.42,.667)*width*g
        h=depth*(.63+.31*sin(t*pi))
        q=loop([mid+b*dv+w*dz for dv,dz in (
            (-d,-depth*.54),(e,-depth*.54),(e,.15*h),(.53*e,.42*h),
            (-.29*d,h*.54),(-d,h*.08))])
        if j: skin(last,q,m)
        else: face(q[::-1],m)
        last=q
    face(last,m)
    if m not in ('tarnish','wrap') and length>.008:
        face(loop([p+a*length*t+b*width*y+w*depth*z for t,y,z in
                   ((.06,-.29,.27),(.39,-.69,.31),(.73,-.62,.22),(.48,-.53,.34))]),m)

def ground_plug(q,j):
    """Flush repair plugs with a heat stain and a bright, interrupted grinding flat."""
    rng2=random.Random(451+j)
    phase=rng2.uniform(0,tau)
    rings=[(.0119,.000031),(.0102,.00014),(.00944,.00035),
           (.00878,.00021),(.0083,.00071),(.00733,.00078),
           (.00511,.00080),(.00283,.000819)]
    cut=('gunmetal','tarnish','aged','grease','extrusion','extrusion','aged','primer')
    n=30
    for i,(radius,h) in enumerate(rings):
        pts=[]
        for k in range(n):
            a=tau*k/n
            radial=radius*(1+.022*cos(5*a+phase)+.014*sin(2*a+1.44)+rng2.uniform(-.014,.014))
            relief=h*(1+rng2.uniform(-.112,.11))
            pts.append(q+(cos(a)*X+sin(a)*Y)*radial+Z*relief)
        b=loop(pts)
        if i:
            for k in range(n):
                m=cut[i]
                if i==4 and cos(tau*k/n+phase)>.31: m='gunmetal'
                if i==6 and j!=1: m='extrusion'
                face((a0[k-1],a0[k],b[k],b[k-1]),m)
        a0=b
    face(a0,'primer' if j==1 else 'extrusion')
    a=.36+j*.22
    u=X*cos(a)+Y*sin(a)
    v=Z.cross(u)
    for k in range(8):
        p=q+v*((k-4)*.00136)+Z*(.00097+.000005*k)
        start=rng2.uniform(-.008,-.003)
        end=rng2.uniform(.003,.009)
        w=rng2.uniform(.00022,.00067)
        face(loop((p+u*start,p-u*.002-v*w,p+u*end,p+u*.001+v*w)),
             ('primer','nickel','aged')[k%3])

def scrape(p,u,v,L,w,m='Ti'):
    """Torn narrow rub strip with a single ragged, hooked end."""
    a,b,c=rng.uniform(.16,.35),rng.uniform(.44,.71),rng.uniform(.8,.932)
    poly=((0,0),(a,-.3),(b,-.48),(c,-.53),(1,-.18),(c-.041,.12),
          (c-.136,.09),(b-.05,.49),(a+.054,.32),(.082,.31))
    face(loop([V(p)+u*(x*L)+v*(y*w) for x,y in poly]),m)

def tool_marks(p,u,v,scale):
    # Wheel of fine turning lines broken by crossed spanner scars
    w=u.cross(v)
    for j in range(13):
        a=rng.uniform(-.7,.4)
        t=rng.uniform(-.71,.74)
        direction=(u+.05*v*rng.uniform(-1,1)).normalized()
        if j>9: direction=(u+v*rng.uniform(-.9,-.2)).normalized()
        scrape(p+u*a*scale+v*t*scale+w*(.00016+j*.00001),direction,w.cross(direction),
               rng.uniform(.07,.6)*scale,rng.uniform(.0005,.0024),rng.choice(('nickel','primer','Ti')))

def pad(i):
    group('Rear_plate_%d'%i)
    x,y,z=base.REAR[i]
    s=math.copysign(1,y)
    p=V((x,y,z))
    # backing is solid where the drive of the travelling pack bears
    box(p+Y*s*.109,(1.53,.142,1.02),'aged',.027,edge='extrusion')
    box(p+Y*s*.020,(1.403,.040,.576),'gunmetal',.008,edge='Ti')
    for k in SIDES:
        for j in range(BOLTS_PER_PAD//2):
            q=p+X*(.35*(j-1.5))+Z*(k*.379)
            sink(q,s*X,Z,.175,.087,.049,.039,'extrusion')
        bar((x+k*.43,y+s*.111,z+.39),(x+k*.73,y+s*.24,z),.108,'aged')
        bar((x+k*.43,y+s*.111,z-.39),(x+k*.73,y+s*.24,z),.108,'aged')
        # crowned rib carries the outside end into the reaction beam
        box((x+k*.661,y+s*.102,z),(.089,.185,.958),'aged',.013,edge='extrusion')
        for d in SIDES:
            box((x+k*.767,y+s*.191,z+.053*d),(.115,.24,.089),'Ti',.007)

def heel_plate(s,x,dx,hero):
    """Carriage flange doubler. 1.55 mm fit-up shims beneath the first plate."""
    group(('SW' if hero else 'Plate')+'_doubler')
    w=.119
    front=LAND+.006
    end=x+dx*.012
    p=V((end,s*(front+w*.5),R+.21))
    colour='gunmetal' if s<0 else 'aged'
    if hero:
        colour='hardcoat'
        # stepped edge pack, a handful of deliberately mismatched ends
        for j,(oy,size,finish) in enumerate(((.001,.676,'primer'),(-.001,.623,'Ti'),(.002,.644,'aged'))):
            box(p+X*dx*(size*.5)+Y*oy+Z*(.00075+j*.00155),(size,.118,.00156),finish,.00026)
    else: box(p+X*dx*.326+Z*.002,(.652,.119,.004),colour,.001)
    t=.0215 if hero else .019
    p.z+=t+(.00455 if hero else .004)
    lens=(.207,.224,.217) if hero else (.170,.232,.246)
    for j,L in enumerate(lens):
        q=p+X*dx*(sum(lens[:j])+L/2)
        if hero: q+=Y*.012
        sink(q,X,Y,L*.5,w*.5,.031,t,colour,'Ti',hero)
        if hero:
            fretting(q,j,t)
            # torque paint only reaches pin and witness land, not the hole
            a=(1.29,.66,-.62)[j]
            for da,m in ((.271,'tarnish'),(0,'gold')) if j!=2 else ((0,'wrap'),):
                u=X*cos(a+da)+Y*sin(a+da)
                paint_mark(q+u*.013-Z*.0045,X,Y,.0067,a+da,.004,m)
                paint_mark(q+u*.032+Z*(.00021+da*.00015),X,Y,.0124 if j==0 else .016,a+da,.0046,m)
            tool_marks(q+X*.045+Y*.006,X,Y,.029)
    # Dressed lead edge of the strip. Uneven appearance of exposed alloy.
    if not hero:
        box(p+X*dx*.324-Y*s*(w/2-.002)-Z*.0006,(.644,.006,.0036),colour,.001,edge='extrusion')
    if hero:
        scuffed_lip(p-Y*s*(w/2-.0025),dx)
        for i in range(21):
            d=rng.uniform(.01,.588)
            scrape(p+X*dx*d-Y*s*(w/2-.0023)+Z*(.00124+.000005*i),X*dx,Y*dx,
                   rng.uniform(.003,.048),rng.uniform(.0003,.0031),rng.choice(('Ti','primer','nickel')))
        for j in range(3):
            q=p-X*(.417,.462,.527)[j]-Y*(.022,.029,.021)[j]
            ground_plug(q,j)

def rail_finish():
    for s in SIDES:
        for x in (-PIN,PIN):
            for dx in SIDES:
                heel_plate(s,x+dx*base.HOOK_DX,dx, s<0 and x<0 and dx<0)

def tracker_bridge():
    """Keep the sweep below the inspection lamp bridge clear."""
    group('Tracker_bridge')
    x0,x1=-6.108,-4.656
    xc=(x0+x1)*.5
    k=base.TASK_LAND[0]
    for x,sign in ((x0,-1),(x1,1)):
        box((x+sign*.054,-CROSS,R+.056),(.148,.445,.529),'extrusion',.017)
        box((x+sign*.051,-CROSS,R+.297),(.208,.464,.053),'primer',.008)
    # Machined bridge and ribs clear the envelope of the work light
    box((xc,-CROSS,R+.216),(x1-x0,.454,.026),'graphite',.009)
    for y in (-5.403,-5.793):
        end=x1 if y>-5.6 else k-.164
        box(((x0+end)*.5,y,R+.283),(end-x0,.107,.161),'aged',.015,edge='extrusion')
        box(((x0+end)*.5,y,R+.354),(end-x0,.134,.034),'extrusion',.007)
        for x in (x0+.209,end-.063):
            bolt(V((x,y,R+.371)),Z,.031,'Ti','aged')
    box((k,-CROSS,R+.211),(.428,.451,.03),'primer',.006)
    box((k,-5.544,R+.301),(.409,.106,.146),'aged',.019)
    # Pick up the back of the lens yoke in the corner instead of cross-bracing
    # directly underneath the tracking body.
    q=V(base.INSPECT_LAND)
    bar(q-X*.075+Z*.056,(-6.19,-5.623,R-.038),.092,'aged',.092,.009)
    bar((-6.21,-5.623,R-.08),(-GX,-POST,LOW+.15),.14,'extrusion',.146,.011)
    box((-6.054,-5.596,R-.12),(.148,.211,.237),'primer',.014)

def optics():
    group('Flood_socket')
    p=V(base.MAST)
    box(p-Z*.131,(.685,.736,.156),'aged',.025)
    flange(p-Z*.062,Z,.327,.153,.074,'extrusion',32)
    for k in SIDES:
        bar(p+k*Y*.36-Z*.13,(p.x,p.y+k*.70,LOW),.127,'aged',.14,.014)
    group('Lamp_seats')
    p=V(base.INSPECT_LAND)
    box(p+Z*.031,(.272,.218,.062),'aged',.01)
    for i in SIDES:
        for j in SIDES:
            bolt(p+X*i*.099+Y*j*.073,-Z,.019,'Ti','gunmetal')
    p=V(base.TASK_LAND)
    box(p-Z*.024,(.30,.274,.048),'extrusion',.006)

# ---- Gloved access along the nadir chord
def lettering(text,p,u,v,size,m='ink',tilt=0):
    data=bpy.data.curves.new('FRAME_ID_'+text,'FONT')
    data.body=text
    data.align_x='CENTER'
    data.align_y='CENTER'
    data.resolution_u=3
    data.size=size
    data.offset=size*.012
    data.materials.append(mats[m])
    ob=bpy.data.objects.new(data.name,data)
    col.objects.link(ob)
    ob.location=p
    ob.rotation_euler=(Matrix((u,v,u.cross(v))).transposed() @
                       Matrix.Rotation(tilt,3,'Z')).to_euler()

def grip_span(p,u,v,L,newer):
    """Grip section is pinched on each side, 35 mm across the glove."""
    w=u.cross(v)
    profile=[(-6.8,-17.5),(6.8,-17.5),(7.95,-16.1),(7.95,-9.1),(4.75,-6.2),
             (4.75,6.2),(7.95,9.1),(7.95,16.1),(6.8,17.5),(-6.8,17.5),
             (-7.95,16.1),(-7.95,9.1),(-4.75,6.2),(-4.75,-6.2),(-7.95,-9.1),(-7.95,-16.1)]
    a,b=(loop([p+s*L*u*.5+w*.001*x-v*.001*y for x,y in profile]) for s in SIDES)
    face(a[::-1],'aged')
    face(b,'aged')
    skin(a,b,'yellow' if newer else 'gold')
    for s in SIDES:
        q=p+u*s*(L/2-.035)
        box(q,(.045,.054,.043),'gold' if not newer else 'yellow',.005,(u,v,w))
        bar(q-w*.012,q-w*.125+u*s*.012,.028,'gold',.036,.004)
        box(q-w*.137+u*s*.012,(.096,.088,.048),'primer',.004,(u,v,w))
        for i in SIDES:
            bolt(q-w*.114+u*(s*.012+i*.034),w,.0085,'Ti','aged',8)

def eye(p,u,v):
    w=u.cross(v)
    box(p-w*.007,(.104,.06,.042),'gold',.003,(u,v,w))
    q=p+w*.045
    flange(q,v,.043,.027,.021,'gold',14)
    # bare alloy from dragging the line
    flange(q+v*.010,v,.034,.026,.004,'Ti',12)

def access_route():
    n=0
    for s in SIDES:
        u,v,w=s*Y,Z,s*X
        for t in SIDES:
            group('EVA_%s_%s'%(s,t))
            spacings=([3.88,4.926,6.22,7.108,7.966] if s<0 and t>0
                      else [6.21,7.129,7.985])
            for k,y in enumerate(spacings):
                n+=1
                L=(.65,.714,.585,.752,.607)[n%5]
                p=V((s*(GX+.215),y*t,LOW))
                grip_span(p,u,v,L,n==REPLACEMENT_GRIP)
                q=p-u*(L/2-.035)+w*.022
                box(q,(.038,.014,.0012),'alloy',.0004,(u,v,w))
                lettering(str(2160+n),q+w*.00073,u,v,.0133)
                if n in CHIPPED_GRIPS:
                    for j in range(5):
                        scrape(p+w*(.008+.00005*j)+v*.012+u*(L*.5-.074-.004*j),
                               u,v,.0075+.004*j,.001+.00046*j,'Ti')
                if n not in UNTETHERED_GRIPS:
                    eye(p+u*(L/2-.119)-w*.13,u,v)
    assert n==N_GRIPS

def target(p,u,v,diam=.183):
    """Four-quadrant optical target on a projecting tab."""
    w=u.cross(v)
    p=V(p)
    r=diam*.5
    box(p-w*.018,(diam+.06,diam+.06,.036),'aged',.009,(u,v,w))
    cyl(p+w*.006,w,r*1.085,.017,'Ti',24)
    cyl(p+w*.015,w,r,.005,'ink',24)
    for ang in (0,pi):
        f=[p+w*.0176]
        f+=[p+w*.0176+r*.923*(u*cos(ang+j*pi/16)+v*sin(ang+j*pi/16)) for j in range(9)]
        face(loop(f),'ivory')
    cyl(p+w*.018,w,r*.125,.002,'ink',12)
    for d in SIDES:
        bolt(p+d*(u+v)*(r+.002),w,.01,'Ti','aged',8)

def witness(p,u,v,i):
    w=u.cross(v)
    box(p,(.081,.135,.011),'gunmetal',.002,(u,v,w))
    box(p+w*.004+v*.018,(.062,.089,.009),'gold' if i%3 else 'wrap',.0017,(u,v,w))
    for d in range(i%3+1):
        box(p+w*.009+v*(.045-d*.019),(.037,.007,.0015),'ink',0,(u,v,w))
    cyl(p+w*.005-v*.043,w,.012,.008,'Ti',8)

def references():
    for t in SIDES:
        for s in SIDES:
            group('Reflectors_%s_%s'%(s,t))
            # one downfacing pair, another on the upper flange by the rear pad
            target(V((s*3.28,t*CROSS,R-.241)),s*Y,s*X,.194)
            q=V((s*3.30,t*(BACK+.551),R+.293))
            target(q,-Y,X,.183)
            bar(q-Z*.083,(s*3.30,t*(BACK+.29),R+.082),.104,'extrusion',.127,.009)
            box(q-Z*.098,(.177,.131,.15),'aged',.007)
            box((s*3.951,t*CROSS,R+.184),(.499,.088,.052),'primer',.004)
            for i,q in enumerate((s*3.81,s*3.953,s*4.114)):
                witness(V((q,t*CROSS,R+.213)),X,Y,i+int(s==t))

# ---- Flexible heating looms. Stiff bends in vacuum between positive clamps.
def route(controls,steps):
    qs=list(map(V,controls))
    a=[qs[0]]+qs+[qs[-1]]
    pts=[]
    for i in range(len(a)-3):
        p,q,r,s=a[i:i+4]
        for j in range(steps):
            t=j/steps
            pts.append(q+.5*t*(r-p+t*(2*p-5*q+4*r-s+t*(3*q-p-3*r+s))))
    return pts+[a[-1]]

def cable(pts,r,m='sleeve',n=9,flat=-1):
    u=basis((pts[1]-pts[0]).normalized())[0]
    for i,p in enumerate(pts):
        w=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        v=w.cross(u).normalized()
        u=v.cross(w)
        h=max(0,1-abs(i-flat)/4) if flat!=-1 else 0
        b=loop([p+r*((1-.29*h)*cos(k*tau/n)*u+(1+.19*h)*sin(k*tau/n)*v) for k in range(n)])
        if i==0: face(b[::-1],m)
        else: skin(a,b,m,True)
        a=b
    face(b,m)

def collar(pts,i,r,L,m,n=10):
    w=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
    cyl(pts[i],w,r,L,m,n)

def gland(p,w,r):
    turned(p,w,[(-.12*r,1.66*r,'aged'),(.39*r,1.66*r,'extrusion'),
                (.42*r,1.31*r,'extrusion'),(1.39*r,1.31*r,'Ti'),
                (1.45*r,1.13*r,'aged'),(2.11*r,1.13*r,'rubber'),
                (2.31*r,.97*r,'graphite')],12)
    cyl(p+.816*r*w,w,r*1.48,r*.54,'primer',8)
    cyl(p+1.94*r*w,w,r*1.19,r*.197,'alloy',12)

def saddle(pts,i,r,foot):
    q=pts[i]
    w=(pts[i+1]-pts[i-1]).normalized()
    bar(q,foot,.043,'aged',.042,.003)
    cyl(q,w,r+.006,.071,'rubber',10)
    cyl(q,w,r+.01,.051,'extrusion',10)
    bolt(q+Z*(r+.006),Z,.011,'Ti','gunmetal',8)

def access_lid(p,s,t):
    u,v=-Y,X
    box(p+Z*.009,(.56,.718,.018),'rubber',.008)
    window(p+Z*.023,X,Y,.285,.362,.022,.031,'extrusion')
    box(p+Z*.016,(.493,.646,.023),'primer' if s==t else 'aged',.009)
    for k in SIDES:
        for j in SIDES: bolt(p+Z*.027+X*.21*k+Y*.281*j,Z,.014,'Ti','aged',8)
    for j in SIDES:
        cyl(p+Z*.032-X*.25*s+Y*.156*j,Y,.024,.122,'Ti')
        box(p+Z*.038+X*.23*s+Y*.106*j,(.081,.051,.026),'gunmetal',.005)
    # black-on-metal local isolator legend and plug/jack code
    q=p+Z*.030+X*.07
    box(q,(.137,.312,.006),'alloy',.002)
    lettering('ISOLATE',q+Z*.0033+X*.026,u,v,.047)
    lettering('P%d / J%d'%(203+(s+2*t),103+(s+2*t)),q+Z*.0033-X*.025,u,v,.033)

def junctions(s,t):
    group('Junction_%s_%s'%(s,t))
    upper=V((s*(GX+.156),t*7.342,HIGH+.26))
    lower=V((s*4.065,t*(BACK+.298),R+.332))
    # Cast housings, stand-off brackets and a recessed bolted panel
    box(upper,(.668,.91,.389),'aged',.04)
    for d in SIDES:
        bar(upper+s*X*.213+Y*d*.3-Z*.162,upper-s*X*.17+Y*d*.3-Z*.48,.086,'extrusion',.07)
        box(upper+Z*.116+Y*.44*d,(.628,.073,.094),'extrusion',.013)
    access_lid(upper+Z*.194,s,t)
    box(lower,(.645,.586,.36),'gunmetal',.032,edge='aged')
    box(lower+Z*.179,(.667,.595,.051),'extrusion',.01)
    box(lower+Z*.207,(.588,.52,.006),'primer' if s<0 else 'aged',.002)
    for d in SIDES:
        box(lower+X*.245*d-Z*.148,(.08,.623,.092),'Ti',.008)
        for g in SIDES: bolt(lower+X*.259*d+Y*.226*g+Z*.209,Z,.017,'Ti','gunmetal',8)
    # three ordinary and one replaced umbilical connector, mounted on the outside
    for j in range(4):
        p=upper+X*s*.334+Y*(j-1.5)*.168
        cyl(p+s*X*.012,X,.071,.033,'graphite',8)
        cyl(p+s*X*.035,X,.053,.044,'Ti',12)
        cyl(p+s*X*.056,X,.039,.024,'ink' if j else 'gold',12)
    return upper,lower

def loom(s,t,upper,lower):
    group('Loom_%d_%d'%(s,t))
    p=upper-X*s*.334-Y*t*.172
    q=lower+X*s*.322
    steps=5
    # Main run follows an outrigger back to the splitter
    controls=[p,p-s*X*.20,V((s*5.90,t*6.857,5.34)),
              V((s*5.524,t*(6.618 if s<0 and t>0 else 6.793),5.198)),
              V((s*4.916,t*6.79,4.819)),q+s*X*.235,q]
    if s<0 and t>0: # re-routed outside the fork coupling
        controls[3]+=V((.012,-.26,.173))
    pts=route(controls,steps)
    cable(pts,.046,'braid' if s<0 and t>0 else 'sleeve',12,steps*4 if s!=t else -1)
    gland(p,-s*X,.046)
    gland(q,s*X,.046)
    saddle(pts,2*steps,.046,V((s*GX,t*6.857,HIGH)))
    saddle(pts,4*steps,.046,V((s*4.916,t*6.79,R)))
    for j in (6,7,17,23):
        collar(pts,j,.049,.042,'wrap' if j!=17 else 'tarnish')
    # Flexible return and one off-white heat trace on the main sleeve
    for k in SIDES:
        aux=[a+Z*(k*.069)+t*Y*(.026+.024*sin(pi*i/(len(pts)-1))) for i,a in enumerate(pts)]
        cable(aux,.014 if k<0 else .018,'graphite' if k<0 else 'wrap',7)
        gland(aux[0],-s*X,.017)
        gland(aux[-1],s*X,.017)
    # short run from the splitter to the fixed lower casting
    p=lower-X*s*.322
    q=V((s*(PIN+.352),t*(BACK+.127),R+.499))
    pts=route([p,p-X*s*.199,V((s*3.19,t*6.846,4.727)),
               V((s*2.767,t*6.783,4.983)),q+Z*.237,q+Z*.108,q],steps)
    cable(pts,.038,'braid' if t==1 else 'sleeve',10)
    gland(p,-s*X,.038)
    gland(q,Z,.038)
    saddle(pts,2*steps,.038,V((s*3.19,t*6.82,R+.145)))
    saddle(pts,3*steps,.038,V((s*2.767,t*6.783,R+.144)))
    for j in (5,11,12,21):
        collar(pts,j,.041,.033,'Ti' if j==5 else 'wrap')
    if s==-1:
        # two extra straps capture the south service loop and fork bypass
        saddle(pts,6,.038,V((s*3.55,t*6.79,R+.125)))

def weld(a,b,r,m='Ti'):
    a,b=V(a),V(b)
    d=b-a
    w=d.normalized()
    u,v,w=basis(w)
    # overlapping scallops, with a slight change in lay and independent crown
    count=min(63,int(d.length/(r*.86)))
    for j in range(count+1):
        p=a+d*(j/count)+u*r*rng.uniform(-.084,.084)
        ang=tau*.07*sin(j*.43)
        c=cos(ang)*u+sin(ang)*v
        ring=loop([p+r*rng.uniform(.922,1.1)*(cos(k*pi/4)*c+sin(k*pi/4)*w.cross(c))
                   +w*r*.34*sin(k*pi/4) for k in range(8)])
        if j: skin(last,ring,m,True)
        else: face(ring[::-1],m)
        last=ring
    face(last,m)

def seams():
    group('Dressed_welds')
    for s in SIDES:
        for t in SIDES:
            q=V((s*(GX+.18),t*END,LOW+.16))
            weld(q-Y*.169,q+Y*.169,.014,'tarnish' if s==t else 'Ti')
    # Two field welds on the outer ends of the southern cross carriage
    for s in SIDES:
        q=V((s*(OUT+.012),-(LAND+.126),R+.21))
        weld(q,q-Y*.275,.0075,'extrusion')
    for s,t in SCUFFED_LANDS:
        tool_marks(V((s*3.32,t*CROSS,R+.21)),X,Y,.14)

# ---- Clevises and assembly fittings: larger than the loom fasteners
def knuckle(p,u,v,trunnion=False):
    w=u.cross(v)
    p=V(p)
    side='tarnish' if trunnion else 'extrusion'
    box(p+.006*w,(.269,.268,.037),'aged',.015,(u,v,w),side)
    turned(p,w,[(.021,.11,'graphite'),(.047,.11,'aged'),(.054,.102,side),
                (.054,.081,side),(.047,.073,'Ti'),(.035,.073,'rubber'),
                (.035,.057,'grease'),(.043,.057,'aged')],16)
    if trunnion:
        cyl(p+w*.055,w,.043,.027,'extrusion',8)
        cyl(p+w*.071,w,.024,.007,'aged',6)
    for i in SIDES:
        for j in SIDES:
            q=p+u*i*.093+v*j*.093+w*.024
            cyl(q+w*.005,w,.02,.014,'graphite',8)
            cyl(q+w*.013,w,.014,.017,'Ti',6)

def aft_terminal(s,t):
    """Service blanks at Y +/-9. Southern pair stays outboard of WATCH."""
    group('Terminal_%s_%s'%(s,t))
    p=V((s*GX,t*END,R))
    u,v,w=-t*X,Z,t*Y
    box(p+w*.176,(.354,.368,.147),'aged',.027,(u,v,w),'extrusion')
    turned(p,w,[(.213,.154,'graphite'),(.29,.154,'aged'),(.321,.141,'Ti'),
                (.37,.141,'graphite'),(.38,.176,'extrusion'),(.413,.176,'extrusion'),
                (.423,.154,'Ti'),(.423,.114,'aged'),(.409,.106,'gunmetal'),
                (.389,.106,'ink')],20)
    cyl(p+w*.403,w,.082,.037,'primer',8)
    cyl(p+w*.424,w,.043,.022,'gunmetal',8)
    for d in SIDES:
        box(p+w*.198+Z*d*.176,(.24,.041,.161),'Ti',.006,(u,v,w))
    # One pair of these bosses has been exposed to prolonged torch heat
    for j in range(8):
        a=tau*(j+.5)/8
        q=p+w*.423+u*cos(a)*.133+v*sin(a)*.133
        cyl(q+w*.004,w,.012,.011,'tarnish' if s==t else 'Ti',8)

def corner_details(s,t):
    group('Shear_lugs_%s_%s'%(s,t))
    x,y=GX*s,END*t
    for z,h in ((LOW,1),(HIGH,-1)):
        p=V((x,y,z))
        knuckle(p+s*.182*X,s*Y,Z,z==HIGH)
        knuckle(V((x,t*POST,z))+s*.179*X,s*Y,Z,h==1)
        q=p+X*s*.182
        for j in (.31,.59,.89):
            bolt(q-Y*t*j+Z*h*.068,s*X,.024,'extrusion','gunmetal',8)
        for j in (.32,.72):
            bolt(q-Y*t*.071+Z*h*j,s*X,.026,'Ti','aged',10)
        # Welded lip around the horizontal opening of the corner fitting
        center=p-X*.37*s-Y*.36*t
        pierced(center-h*Z*.048,X,Y,octagon(.515,.485,.225),
                octagon(.493,.463,.21),.018,'primer' if s==t else 'extrusion','aged')
        for k in SIDES:
            for j in SIDES:
                bolt(center+X*.536*k+Y*.489*j-Z*h*.039,-h*Z,.026,'Ti','aged',10)
    # End flange doubles as a pull point during frame assembly.
    q=V((s*(HALF_X-.0745),POST*t,R))
    knuckle(q,s*Y,Z,s!=t)
    for h in SIDES:
        box(q-X*s*.126+Z*h*.216,(.22,.371,.053),'aged',.009)
        for j in SIDES:
            bolt(q-X*s*.133+Z*h*.241+Y*.131*j,h*Z,.029,'Ti','gunmetal',8)
    # Protect the projection of the inspection lamp under the SW splice.
    if s==1 or t==1:
        q=V((s*GX,t*POST,HIGH+.162))
        box(q+Z*.018,(.31,.41,.062),'extrusion',.018)
        cyl(q+Z*.055,Z,.126,.019,'gunmetal',12)
        cyl(q+Z*.066,Z,.093,.016,'primer',8)
        cyl(q+Z*.079,Z,.064,.015,'Ti',8)
        cyl(q+Z*.086,Z,.042,.012,'grease',6)
    aft_terminal(s,t)

def splice(s):
    """A few bright fishplates divide the long spans. The braces are deepest
    at the contact rail and thin out to tension rods at the quieter ends."""
    group('Splices_%s'%s)
    x=s*GX
    for y,z in ((-2.67,LOW),(.58,HIGH),(base.MAST[1],LOW)):
        p=V(anchor(s,y,z))
        for d in SIDES:
            u=d*X
            box(p+u*.093,(.03,.568,.13),'aged',.006)
            for k in SIDES:
                cyl(p+u*.114+Y*k*.225,X,.034,.028,'gunmetal',10)
                cyl(p+u*.128+Y*k*.225,X,.024,.019,'Ti',6)
        box(p+Z*.108,(.174,.544,.03),'extrusion' if y<0 else 'primer',.004)
        for j in SIDES:
            bolt(p+Z*.121+Y*j*.217,Z,.021,'Ti','gunmetal',8)
    # Rail end caps, bands and dowel pins
    for t in SIDES:
        for y in (POST*t,END*t):
            for z in (HIGH,LOW):
                q=V((x,y,z))
                for d in SIDES:
                    if abs(y+d*.223)>END+.01: continue
                    box(q+Y*d*.211,(.245,.057,.251),'extrusion',.012)
                    box(q+Y*d*.263,(.209,.025,.215),'graphite',.007)

def end_detail(t):
    group('Tie_shoes_%d'%t)
    y=t*END
    for z in (LOW,HIGH):
        for s in SIDES:
            for station in (1.35,4.4):
                p=V((s*station,y,z))
                box(p,(.252,.181,.184),'aged',.013)
                box(p+Z*.096,(.281,.203,.039),'extrusion',.007)
                for d in SIDES: bolt(p+Z*.113+d*X*.085,Z,.021,'Ti','gunmetal',8)
            # short sacrificial cap strips on pressure side only
            p=V((s*2.83,y,z))
            box(p+Z*.078+Y*.037*t,(2.646,.041,.022),'extrusion' if z==HIGH else 'primer',.004)
            for i in range(3):
                q=p+X*(i-1)*1.232
                box(q,(.065,.16,.19),'aged',.007)
                cyl(q+Z*.104,Z,.019,.023,'Ti',6)
            # Cross strap braces the point at which both vertical webs meet.
            q=V((s*4.4,y,z))
            bar(q-s*X*.52,q+Z*(.41 if z==LOW else -.41),.051,'aged',.075,.004)
            box(q+Y*t*.094,(.183,.035,.223),'extrusion',.008)
            cyl(q+Y*t*.121,Y,.057,.034,'gunmetal',12)
            cyl(q+Y*t*.145,Y,.034,.024,'Ti',6)

def dowels():
    """Shaft end locks and isolated hard points on the SPINE attachment bars."""
    group('Hardpoints')
    for s in SIDES:
        for x in (base.SPINE_X-1.08,base.SPINE_X+1.08):
            y=s*POST
            p=V((x,y,DECK))
            for d in SIDES:
                for j in SIDES: bolt(p+X*d*.152+Y*j*.237+Z*.131,Z,.031,'Ti','gunmetal',10)
            box(p+Z*.279,(.288,.334,.058),'aged',.011)
            cyl(p+Z*.218,Z,.182,.052,'Ti',16)
            cyl(p+Z*.171,Z,.183,.026,'rubber',16)
            knuckle(p+X*(-.124 if x<base.SPINE_X else .124)+Z*.649,Y if x>base.SPINE_X else -Y,Z)
    for x in base.TRACK_X:
        q=V((x,HALF_Y-.13,R))
        for d in SIDES:
            for h in SIDES: bolt(q+X*d*.21+Z*h*.225,-Y,.026,'Ti','gunmetal',10)
            box(q+Z*.196*d-Y*.035,(.463,.226,.116),'aged',.018)
            for j in SIDES: bolt(q+X*.156*j+Z*.253*d-Y*.063,d*Z,.022,'Ti','gunmetal',8)
        for j in (1.01,2.75):
            p=V((x,HALF_Y-j,R))
            box(p,(.376,.082,.37),'extrusion',.017)
            for h in SIDES:
                cyl(p+X*h*.207,X,.074,.062,'aged',12)
                cyl(p+X*h*.241,X,.041,.022,'Ti',6)
    # attaching bolts and a dust lip on the floodlight socket
    p=V(base.MAST)
    for j in range(10):
        a=(j+.5)*tau/10
        q=V((cos(a),sin(a),0))
        bolt(p+.274*q-Z*.026,Z,.026,'Ti','aged',10)
    flange(p-Z*.014,Z,.235,.153,.028,'gunmetal',32)

def joints():
    for s in SIDES:
        splice(s)
        end_detail(s)
        for t in SIDES:
            corner_details(s,t)
    dowels()

# ---- Local details on the crew side. A thin, crimped thermal sleeve at bends
# and a padded dust shield on each of two field-serviced connector boxes.
def boot(p,w,length,r,finish='blanket',rings=18,n=16):
    """Loose silver cuff, pinched in under two woven cinch bands."""
    w=V(w).normalized()
    p=V(p)
    u,v,w=basis(w)
    phase=rng.uniform(0,tau)
    for j in range(rings+1):
        t=j/rings
        neck=max(0,1-min(abs(t-.13),abs(t-.87))*10)
        bell=min(1,7*t,7*(1-t))
        pts=[]
        for i in range(n):
            a=tau*i/n
            g=sin(phase+3*a+3*t)*.027+sin(7*a-3*t+1.1)*.024
            g+=sin(a*2+phase*.5+15*pi*t)*.026+rng.uniform(-.027,.027)
            d=(1+g*bell+.127*bell-.143*neck)*r
            offset=rng.uniform(-.031,.031)*r
            pts.append(p+u*(d*cos(a))+v*(d*sin(a))+w*(length*t+offset))
        b=loop(pts)
        if j:
            # alternating bias to the creases of the thin outer foil
            for i in range(n):
                if rng.random()<.58:
                    face((a0[i-1],a0[i],b[i]),finish)
                    face((a0[i-1],b[i],b[i-1]),finish)
                else: face((a0[i-1],a0[i],b[i],b[i-1]),finish)
        else: face(b[::-1],'primer')
        a0=b
    face(b,'primer')
    for t in (.131,.871):
        cyl(p+w*length*t,w,r*1.063,.044,'primer',n)
        cyl(p+w*length*t,w,r*1.08,.029,'braid',n)
        box(p+w*length*t+u*r,(.032,.067,.049),'alloy',.006,(u,v,w))

def lagging(s,t,lower):
    """Rounded corners, loft between stitches and the compressed bound rim.
    Fabric is pulled taut across the top panel, crinkled over the closure."""
    group('Quilt_%d_%d'%(s,t))
    p=lower
    n=6
    # nonlinear radial profile with exposed irregular corners
    sections=[(.325,.286,.056,.015),(.343,.302,.063,.084),
              (.346,.308,.067,.139),(.341,.306,.062,.175),
              (.347,.309,.067,.205),(.339,.307,.069,.226),
              (.328,.291,.06,.245),(.291,.255,.054,.255),
              (.277,.239,.052,.251),(.248,.21,.047,.254),
              (.174,.139,.04,.258),(.094,.076,.018,.260)]
    for k,(h,d,b,z) in enumerate(sections):
        pts=[]
        for j in range(4):
            signx=1 if j<2 else -1
            signy=1 if j in (1,2) else -1
            for i in range(n):
                a=(j-1)*pi/2+i*pi/(2*n)
                pts.append(((h-b)*signx+b*cos(a),(d-b)*signy+b*sin(a)))
            for i in range(n*2):
                f=i/n-1
                pts.append(((h if j==0 else -h),(d-b)*f) if j%2==0 else (-(h-b)*f,d if j==1 else -d))
                if j==2: pts[-1]=(-h,-(d-b)*f)
                if j==3: pts[-1]=((h-b)*f,-d)
        q=[]
        for i,(x,y) in enumerate(pts):
            r= .0047 if k<7 else .0019
            dx=r*(.8*sin(i*2.6+k*.85)+rng.uniform(-1,1))
            dy=r*(.8*sin(i*3.15-k*.31)+rng.uniform(-1,1))
            dz=r*(1.5*sin(i*1.97+k*.37)+rng.uniform(-1,1))
            q.append(p+V((x+dx,y+dy,z+dz)))
        b=loop(q)
        if k: skin(a0,b,('binding' if k in (4,8) else 'blanket' if s<0 else 'wrap'),k>6)
        a0=b
    face(a0,'blanket' if s<0 else 'wrap')
    # Thermal quilt retained with staggered bronze snaps
    for dx in SIDES:
        for dy in SIDES:
            a=p+V((.248*dx,.208*dy,.255))
            cyl(a,Z,.031,.011,'gunmetal',12)
            cyl(a+Z*.009,Z,.023,.014,'Ti')
            cyl(a+Z*.016,Z,.012,.005,'braid')
    for i in (0,1):
        a=p+V((.068-.116*i,-.017,.263))
        box(a,(.072,.202,.009),'binding',.004)
        box(a+Z*.004,(.063,.193,.005),'primer',.002)
        for d in SIDES: cyl(a+Y*d*.073+Z*.009,Z,.011,.007,'Ti',8)

def service_box(s,t,p):
    group('Splitter_%d_%d'%(s,t))
    top=p+Z*.211
    # dissimilar latch covers and a thermal break
    for d in SIDES:
        q=top+X*.146*d
        box(q,(.189,.4,.017),'aged',.007)
        box(q+Z*.009,(.154,.374,.006),'extrusion' if t>0 else 'primer',.002)
        for i in range(3):
            c=q+Y*(i-1)*.105
            cyl(c+Z*.014,Z,.044,.012,'gunmetal')
            cyl(c+Z*.021,Z,.028,.012,'Ti',10)
            cyl(c+Z*.029,Z,.013,.006,'ink',6)
    box(top+Z*.021,(.044,.489,.047),'Ti',.005)
    for k in SIDES: bolt(top+Z*.044+Y*k*.192,Z,.016,'gunmetal','aged')
    # a plug and screw-on closure on the aft side
    p=p+Y*t*.292
    for i in range(3):
        q=p+X*(i-1)*.166
        cyl(q+Y*t*.022,Y,.07,.051,'aged',10)
        cyl(q+Y*t*.064,Y,.054,.055,'Ti',12)
        cyl(q+Y*t*.091,Y,.051,.021,'gold' if i==1 and s<0 else 'ink',10)

def light_feeders():
    """Low, stiff runs from the electrical service corners to the two landing
    brackets. The tracking cable attached to the lamp belongs to OPTICS."""
    group('West_feed')
    # avoid the mast boom and the handrail on the earthward chord
    a=V((-(GX+.22),7.342-.455,HIGH+.302))
    b=V(base.MAST)+V((-.214,.365,-.142))
    pts=route([a,a-Y*.186,V((-6.818,6.231,5.481)),V((-6.75,5.781,5.267)),
               V((-6.698,5.282,5.233)),b+Y*.243,b],6)
    for d in SIDES:
        qs=[p+d*X*.042 for p in pts]
        gland(qs[0],-Y,.029)
        gland(qs[-1],Y,.03)
        cable(qs,.028,'ink' if d<0 else 'extrusion',9)
    for j in (9,21,28):
        collar(pts,j,.083,.052,'aged',12)
        box(pts[j]-Z*.077,(.172,.061,.081),'primer',.007)
        bar(pts[j]-Z*.093,(-GX,pts[j].y,HIGH),.052,'aged')
    for j in (4,12,18,24):
        collar(pts,j,.077,.033,'wrap' if j==12 else 'gunmetal',12)
    # SW loom is clipped to the back, where the lamp can swing clear
    a=V((-GX-.201,-7.342+.455,HIGH+.3))
    b=V((-5.592,-(CROSS+.203),R+.331))
    pts=route([a,a+Y*.166,V((-6.634,-6.148,5.435)),V((-6.36,-5.985,5.222)),
               V((-5.927,-5.971,4.876)),b-Y*.123,b],6)
    cable(pts,.027,'braid',10)
    gland(a,Y,.03)
    gland(b,-Y,.03)
    for j in (8,23,24):
        collar(pts,j,.031,.035,'wrap')
    for j in (12,25):
        collar(pts,j,.039,.053,'Ti',10)
        bar(pts[j],(-GX if j==12 else -6.08,pts[j].y if j==12 else -5.79,HIGH if j==12 else R+.331),.032,'aged')
    # return drops alongside the west post to the handle-height connector
    a=V((-6.27,-5.808,R+.135))
    b=V((-6.48,-5.339,LOW+.021))
    pts=route([a,a-Y*.185,V((-6.65,-6.093,4.33)),V((-6.844,-5.819,4.08)),
               V((-6.827,-5.491,3.547)),b-X*.21,b],5)
    cable(pts,.025,'gunmetal',10)
    gland(a,-Y,.029)
    box(b,(.157,.146,.224),'extrusion',.011)
    gland(b-X*.075,-X,.029)
    for k in (4,9,17,18,24): collar(pts,k,.031,.027,'wrap' if k==9 else 'primer')

def heat_protection():
    for s in SIDES:
        for t in SIDES:
            p=V((s*4.065,t*(BACK+.298),R+.332))
            if (s,t) in ((-1,1),(1,-1)):
                lagging(s,t,p)
            else: service_box(s,t,p)
            group('Sleeve_%d_%d'%(s,t))
            z=HIGH if s<0 else LOW
            length=.365 if s*t>0 else .432
            boot((s*GX,t*(END-.287),z),-Y*t,length,.151,
                 'blanket' if s*t>0 else 'linen')
            if s<0:
                a=V((-GX,t*POST,HIGH-.25))
                boot(a,-Z,.472,.19,'blanket' if t>0 else 'linen')
            # cable oversleeve at the upper junction
            if s==t:
                q=V((s*(GX+.156-.334),t*(7.342-.172),HIGH+.26))
                boot(q-X*s*.032,-s*X,.155,.089,'linen',11,11)
    light_feeders()

def return_line():
    """Protected bypass for the south carriage, entirely aft of REAR.
    Both terminals are fixed. Incoming pressure takes a little twist out
    of the free bight. The anchored ends do not translate with the slide."""
    group('Relief_ports')
    a=V((base.SW[0]-.31,-(BACK+.394),R+.013))
    b=V((base.SW[0]-.978,-(BACK+.394),R+.013))
    for p in (a,b):
        box(p+Y*.048,(.186,.11,.24),'aged',.025)
        gland(p,-Y,.046)
        for d in SIDES:
            bolt(p+Y*.001+Z*.092*d,-Y,.014,'Ti','gunmetal',10)
    group('Return_loop')
    c=(a+b)*.5
    # A pre-formed loop, with the terminations straight under the strain relief.
    pts=route([a,a-Y*.113,a-Y*.254+Z*.072,a-X*.06-Y*.402+Z*.203,
               c+X*.103-Y*.499+Z*.286,c-X*.097-Y*.511+Z*.295,
               b+X*.055-Y*.425+Z*.215,b-Y*.247+Z*.071,b-Y*.113,b],6)
    cable(pts,.034,'braid',12)
    for j in (8,9,10,11,12,42,43,44,45,46):
        collar(pts,j,.039,.014,'aged' if j%2==1 else 'extrusion',12)
    for j in (23,24,25,32):
        collar(pts,j,.035,.035,'linen' if j!=32 else 'tarnish',12)
    # Parallel woven tape in the same key block as the hose
    wrap=[p+V((0,.034,.021)) for p in pts]
    cable(wrap,.008,'extrusion',7)
    ob=flush()
    with base.timeline():
        ob.shape_key_add(name='Basis',from_mix=False)
        key=ob.shape_key_add(name='Service pressure',from_mix=False)
        ob.data.shape_keys.name='FRAME_Relief'
        key.slider_min=-.25
        key.slider_max=1.2
        for v in key.data:
            dist=(v.co-a).dot(-Y)
            t=max(0,min(1,(dist-.11)/.29))
            angle=-math.radians(RELIEF_TWIST_DEG)*t*t*(3-2*t)
            v.co=c+Matrix.Rotation(angle,3,'X') @ (v.co-c)
        start,end=base.SLIDE_START,base.SLIDE_END
        for g,value in ((start-3,0),(start+13,1.035),(start+27,.86),(start+47,.93),
                        (end-24,.94),(end+7,-.066),(end+17,.034),(end+25,0),
                        (base.CATCH_S-1,0),(base.CATCH_S+3,.061),
                        (base.CATCH_S+7,-.022),(base.CATCH_S+13,0)):
            key.value=value
            key.keyframe_insert('value',frame=g)
        ob.data.shape_keys.animation_data.action.name='FRAME_Return_pressure'

def back_rail(i):
    """Shear keys underneath the fixed anvil and lighting-safe shadow joints.
    Nothing on the thrust face projects into the sliding carriage envelope."""
    group('Shear_keys_%02d'%i)
    p=V(base.REAR[i])
    t=1 if p.y>0 else -1
    s=1 if p.x>0 else -1
    # Interrupted stainless backing at top and bottom of the anvil. Leave
    # the outside upper corner clear for the feedthrough and its collar.
    for h in SIDES:
        for j in SIDES:
            if j==s and h==1: continue
            q=p+X*j*.357+Y*t*.089+Z*h*.509
            box(q+Z*h*.008,(.678,.133,.021),'aged',.006,edge='extrusion')
            for dx in (-.261,.261):
                bolt(q+X*dx+Z*h*.016,Z*h,.029,'Ti','gunmetal')
            box(q+Z*h*.019,(.323,.064,.008),'primer' if i!=2 else 'extrusion',.002)
            for k in SIDES:
                box(q+Z*h*.021+Y*.025*k,(.22,.005,.005),'gunmetal',.001)
            if j!=s:
                # matching hardpoint in the second flange
                a=p+X*j*.869+Y*t*.235+Z*h*.168
                box(a+Z*h*.008,(.242,.267,.025),'extrusion',.006)
                for d in SIDES:
                    bolt(a+X*.069*d+Z*h*.018,Z*h,.026,'aged','Ti',8)
        for j in SIDES:
            q=p+X*j*.642+Y*t*.204+Z*h*.274
            # diamond section load links tapered to each end
            bar(q-(Z*h)*.136+Y*t*.128,q+(Z*h)*.166-Y*t*.083,.063,'extrusion',.087,.007)
    for d in SIDES:
        # shoulder carry-through from the pads to the rear flange
        q=p+Y*t*.338+Z*d*.143
        box(q,(1.486,.065,.067),'primer',.012)
        for j in SIDES:
            box(q+X*j*.61,(.116,.086,.109),'aged',.009)
            bolt(q+X*j*.61+Z*d*.052,d*Z,.026,'Ti','gunmetal',8)
    # Retained faces on two service points. Vary alloy, spacing and angles
    # rather than misaligning the working datums.
    if i in (1,2):
        a=p-X*s*.276+Y*t*.365
        box(a,(.35,.078,.221),'graphite',.017)
        for k in (-1,0,1):
            c=a+X*k*.099+Y*t*.042
            cyl(c,t*Y,.044,.043,'extrusion',10)
            cyl(c+t*Y*.023,t*Y,.032,.039,'gunmetal',8)
            cyl(c+t*Y*.048,t*Y,.024,.024,'braid' if k==0 else 'Ti',8)

def corner_lips():
    """Pressings folded around the perimeter of the exposed openings."""
    for s in SIDES:
        group('Edge_returns_%d'%s)
        for t in SIDES:
            q=V((s*(GX+.153),t*END,0))
            for z,h in ((LOW,1),(HIGH,-1)):
                # the half-height pressed flanges are visible from below
                c=q+Z*z
                hdir=-Y*t
                vdir=Z*h
                outline=[(.158,.166),(.651,.166),(.688,.201),(.68,.253),(.246,.696),(.19,.69),(.158,.635)]
                edge=[(x-.04*(x-.326),y-.04*(y-.328)) for x,y in outline]
                pierced(c,hdir*1.16,vdir*.94,outline,edge,.099,
                        'extrusion' if (s,t,h)!=(-1,-1,-1) else 'satin','aged')
                # fasten the land to the brace lip
                for u in (.25,.57,.87):
                    p=c+vdir*(.94*(1.15-u))+hdir*(u*1.16)+X*s*.034
                    cyl(p,s*X,.029,.026,'primer',10)
                    cyl(p+s*X*.016,s*X,.023,.023,'Ti',6)
        # Recessed stainless keeper clips for both transfer rail tangs
        x=base.TRACK_X[0 if s<0 else 1]
        for j,y in enumerate((6.08,7.08,8.19)):
            p=V((x,y,base.TRACK_Z))
            for k in SIDES:
                box(p+X*k*.184,(.069,.229,.194),'primer',.008)
                for d in SIDES:
                    bolt(p+X*k*.216+Y*d*.066,k*X,.023,'extrusion','gunmetal',10)
                if j==2:
                    box(p+X*k*.14+Z*.215,(.071,.391,.017),'Ti',.004)
            # shallow engraved stop next to the wheel path
            box(p+Z*.204,(.146,.288,.016),'aged',.004)
            for d in SIDES:
                box(p+Z*.213+Y*d*.101,(.112,.014,.006),'extrusion',.002)

def finish_service():
    # A spare socket keeper with a curved safety lacing. Clasped, at rest.
    group('Keeper')
    p=V((-GX-.49,-7.342,HIGH+.26))
    q=p-X*.058-Y*.084
    r=q+Y*.336
    pts=route([q,q-X*.088-Y*.016,q-X*.145+Y*.069+Z*.158,
               r-X*.09-Y*.083+Z*.18,r-X*.057+Z*.037,r],7)
    cable(pts,.009,'braid',8)
    for j in (2,3,30,31): collar(pts,j,.013,.023,'Ti')
    for a in (q,r):
        cyl(a,X,.035,.039,'ink',12)
        flange(a-X*.018,X,.032,.017,.015,'Ti',12)

def fittings():
    rail_finish()
    access_route()
    references()
    for s in SIDES:
        for t in SIDES:
            loom(s,t,*junctions(s,t))
    seams()
    joints()
    heat_protection()
    for i in range(N_PADS): back_rail(i)
    corner_lips()
    finish_service()

def build():
    """Construct fixed framing around the HOOK_Z keep-outs, then key the return."""
    global col,label,mats,rng
    col=bpy.data.collections.new('FRAME')
    bpy.context.scene.collection.children.link(col)
    label=None
    rng=random.Random(SEED)
    mats=finishes()
    for s in SIDES:
        girder(s)
        outer_tie(s)
        carriage(s)
        reaction_detail(s)
        for t in SIDES: corner(s,t)
    for x in base.TRACK_X: track(x)
    for i in range(N_PADS): pad(i)
    feet()
    optics()
    tracker_bridge()
    fittings()
    flush()
    return_line()
