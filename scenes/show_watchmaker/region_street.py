"""Rue des Ormes | STREET. All dimensions in metres. X right, +Y behind the shops.
Static batches in world coordinates. Animated transforms and shape keys are stored in the file.
No render-time scripts. Build order and random sequence boundaries are in build() at the end.

S1 crop .56 .02 .78 .55 includes the whole casement at both ends of the move.
At the house line the clear span left of the mullion slides from x 4.07–4.94 to 3.68–4.58.
The ray through the lamp crosses the houses near x 5.80 and z 2.43. The visible bays are
10 (warm, over the florist) and 13 (cool, over the bookseller, dims near the end).
The base of the road and most roofs contribute to reflections only.
"""
import math, random
from math import sin, cos, tau, pi, sqrt
import bpy
from mathutils import Vector, Euler
import base, craft

SEED = 19641108
RAIN_COUNT = 336
LAMP_RAIN = 92
RIBS, FLUTES = 6, 14
SETT_ROWS, SETT_COLS = 28, 52
PUDDLES, LEAVES = 12, 74
X0,X1,Y0,Y1 = base.STREET_XY
LX,LY,LZ = base.STREET_BULB
Z = base.STREET_Z
WALK = Z+.125
FRONTS = base.HOUSE_FRONTS
# Upper-storey bays. Bay 10 framed in the left pane. Bay 13 behind the cap.
BAYS = ((-2.06,-.43,1.18),(2.87,4.32),(6.18,8.04))
LEVELS = ((3.27,5.77,8.06),(3.31,5.92),(3.42,5.85,8.26))
LIT = {0:0,2:1,4:2,6:3,10:4,11:5,13:6,16:7,17:8}
# Practical, glass and rain
LANTERN_WATTS,LANTERN_RADIUS = 65.,.18
OPAL_STRENGTHS = (7.85,6.12,4.3)
PANE_ANGLE = -2.347
PANE_BEADS,RIM_BEADS = 35,18
LEDGE_DROPS = (81,71,48,39)
WIRE_DROPS = 3                 # per overhead line
FALLING_LEAVES = ((29,4.391,2.803,.097),(58,4.673,2.682,.073),(65,4.215,3.024,.047))
PARAPETS = (9.58,7.51,9.58)
KERBS_PER_ROW, SLABS_PER_ROW = 19,21

HEAD_DROPS=8
PANE_STREAMS=8

WIND_MAX=65.0
RAIN_BANKS=9

# Apertures, balconies and moving fabric
WIDTHS = (.936,1.012,1.074)
HEIGHTS = (1.625,1.686,1.654)
WINDOW_SHUTTERS = ((0,-1),(0,1),(2,1),(4,-1),(6,1),(9,-1),(10,1),(11,1),(12,-1),
                    (13,-1),(13,1),(14,1),(16,1),(17,1),(18,1))
SLIPPED = (0,2,5,6,8,9,11,12,14)
BALCONIES = (1,10,14,15)
PLANTERS = (0,1,4,6,9,10,11,12,13,14,15,16,18)
PANE_REPAIRS = (1,5,9,10,13,14,16)
MOVING_FABRIC = (4,10,13,17)
ROOM_DEPTH=.697

# Ground floor fronts and sign positions
TITLES = ('CAFÉ DES ARTS','FLEURS','LIVRES')
TRADE = ((-2.29,0,1.882,.494),(.971,0,1.753,.446),(5.023,1,1.955,.471),
         (6.874,2,1.858,.438),(8.789,2,1.64,.419))
PAPER_NOTICES = ((-.12,0,1.36),(.035,0,1.09),(4.866,1,.798),(5.669,2,1.184),(6.094,2,.606))
BUNCHES = ((3.562,.537),(3.856,.286),(4.112,.431),(4.48,.21),(4.736,.452),(4.963,.189))
# Paving, castings and street furniture
NEAR_KERB,FAR_KERB=3.44,6.95
POSTS = ((-2.68,-.434,1.612,3.951,5.733,8.431),(-2.192,-.584,1.22,3.405,5.601,7.774))
PARKED_BIKES = ((-1.738,7.381,.206),(3.834,7.351,.163),(7.282,7.428,-.265))
MOSS_CLUMPS = 41

# Weathering and overhead services
DRAIN_X = ((-2.879,.345,1.995),(2.247,5.143),(5.437,8.879))
BARE = ((0,.648,4.612,.249,.391),(0,1.89,1.768,.091,.301),(1,3.613,4.169,.128,.233),
        (1,3.705,2.326,.149,.101),(1,5.107,3.056,.108,.304),(2,5.452,2.418,.127,.213),
        (2,6.704,4.17,.104,.146),(2,7.056,2.424,.202,.106))
WIRE_ROUTES = ((-2.88,2.017,8.31,2.337,2.331),(2.125,5.216,8.113,2.317,2.224),
             (5.247,8.897,8.16,2.203,2.437),(-2.798,2.006,8.352,4.541,4.632),
             (2.133,5.181,8.046,4.683,4.427),(5.395,8.898,8.23,4.426,4.744),
             (1.963,7.255,7.298,3.994,3.07),(2.168,7.236,7.298,4.092,3.094),
             (-2.687,3.235,8.03,7.17,7.441),(3.33,8.829,8.12,7.4,7.511),
             (5.167,8.488,8.177,2.285,2.421))
REPAIRS={1:.158,4:.238,6:.622,10:.588}
SOOT_FANS=21
SILL_STAINS=22

r = random.Random(SEED)
u = r.uniform
M = {}
PREFIX='STREET_'


def obj(tag,data):
    o=bpy.data.objects.new(PREFIX+tag,data)
    col.objects.link(o)
    return o

# Flat, single-cut bevels batched directly into the visible joinery and stone.
# Each corner has one vertex on each of its incident edges. The lists below
# index the six face polygons, twelve edge chamfers, then the eight corners.
def chamfer_topology():
    pts=[(i,j,k) for i in (-1,1) for j in (-1,1) for k in (-1,1)]
    ids={(v,a):3*k+a for k,v in enumerate(pts) for a in range(3)}
    faces=[]
    def flip(v,a):
        return tuple(-q if i==a else q for i,q in enumerate(v))
    for a in range(3):
        b,c=(a+1)%3,(a+2)%3
        for s in (-1,1):
            v=tuple(s if i==a else -1 for i in range(3))
            q=[v,flip(v,b),flip(flip(v,b),c),flip(v,c)]
            face=[ids[t,a] for t in q]
            faces.append(face if s==1 else face[::-1])
        for v in pts:
            if v[a]!=-1:continue
            t=flip(v,a)
            edge=[ids[v,b],ids[v,c],ids[t,c],ids[t,b]]
            faces.append(edge if v[b]*v[c]>0 else edge[::-1])
    for v in pts:
        tri=[ids[v,i] for i in range(3)]
        faces.append(tri if v[0]*v[1]*v[2]>0 else tri[::-1])
    return pts,faces
CORNERS,CHAMFERS=chamfer_topology()

class Batch:
    """Small disconnected solids joined by type, with a shared material table."""
    def __init__(self):
        self.v=[]; self.f=[]; self.ids=[]; self.sm=[]
        self.slots={}
    def add(self,verts,faces,mat,smooth=False):
        k=len(self.v)
        self.v.extend(verts)
        self.f.extend(tuple(i+k for i in face) for face in faces)
        self.ids.extend([self.slots.setdefault(mat,len(self.slots))]*len(faces))
        self.sm.extend([smooth]*len(faces))
    def face(self,v,m):
        self.add(v,[tuple(range(len(v)))],m)
    def box(self,x,y,z,w,d,h,m,rot=None):
        if 3.29<x<6.957 and 7.01<y<9.347 and -.049<z<4.529 and min(w,d,h)>.012 and max(w,d,h)<2.387:
            a=min(min(w,d,h)*.172,.0069 if m in ('chalk','ashlar') else .0039)
            corners=[(sx*(w*.5-(i!=0)*a),sy*(d*.5-(i!=1)*a),sz*(h*.5-(i!=2)*a))
                    for sx,sy,sz in CORNERS for i in range(3)]
            if rot:
                t=Euler(rot).to_matrix()
                corners=[t@Vector(p) for p in corners]
            self.add([(x+dx,y+dy,z+dz) for dx,dy,dz in corners],CHAMFERS,m)
            return
        w*=.5; d*=.5; h*=.5
        v=[(a,b,c) for c in (-h,h) for a,b in ((-w,-d),(w,-d),(w,d),(-w,d))]
        if rot:
            t=Euler(rot).to_matrix()
            v=[t@Vector(p) for p in v]
        self.add([(x+a,y+b,z+c) for a,b,c in v],[(3,2,1,0),(4,5,6,7),(0,1,5,4),
                 (1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
    def rings(self,loops,m,smooth=False,caps=True):
        n=len(loops[0]); k=(len(loops)-1)*n
        faces=[(s+i,s+(i+1)%n,s+n+(i+1)%n,s+n+i) for s in range(0,k,n) for i in range(n)]
        if caps: faces.extend([tuple(range(n-1,-1,-1)),tuple(range(k,k+n))])
        self.add([p for vs in loops for p in vs],faces,m,smooth)
        if caps and smooth: self.sm[-2:]=[False,False]
    def turn(self,x,y,profile,m,n=16,angle=0,smooth=True):
        ang=[angle+tau*i/n for i in range(n)]
        self.rings([[(x+rad*cos(a),y+rad*sin(a),z) for a in ang] for z,rad in profile],m,smooth)
    def rod(self,a,b,rad,m,n=8,r2=None):
        a=Vector(a); b=Vector(b); v=(b-a).normalized()
        i=v.orthogonal().normalized(); j=v.cross(i)
        ring=[i*cos(tau*k/n)+j*sin(tau*k/n) for k in range(n)]
        self.rings([[p+d*e for e in ring] for p,d in ((a,rad),(b,r2 or rad))],m,True)
    def pipe(self,path,rad,m,n=6,closed=False):
        pts=list(map(Vector,path))
        loops=[]; side=None
        for i,p in enumerate(pts):
            v=(pts[(i+1)%len(pts) if closed else min(i+1,len(pts)-1)]-
               pts[i-1 if closed else max(0,i-1)]).normalized()
            side=v.orthogonal().normalized() if side is None else (side-v*side.dot(v)).normalized()
            up=v.cross(side)
            loops.append([p+rad*(side*cos(tau*k/n)+up*sin(tau*k/n)) for k in range(n)])
        if closed: loops.append(loops[0])
        self.rings(loops,m,True,not closed)
    def bead(self,x,y,z,rx,ry,rz,m,n=8):
        self.rings([[(x+rx*cos(a)*cos(tau*i/n),y+ry*cos(a)*sin(tau*i/n),z+rz*sin(a))
                    for i in range(n)] for a in (-1.43,-.78,0,.78,1.43)],m,True)
    def finish(self,tag,bevel=0):
        me=bpy.data.meshes.new(PREFIX+tag)
        me.from_pydata(self.v,[],self.f)
        for code in self.slots: me.materials.append(M[code])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.sm)
        me.update()
        o=obj(tag,me)
        if bevel: craft.bevel(o,bevel,1)
        return o


def paint(key,rgb,rough=.52,metal=0,weather=0,bump=0,glow=0):
    mat=bpy.data.materials.new(PREFIX+('EMIT_' if glow else '')+key)
    M[key]=mat
    mat.diffuse_color=(*rgb,1)
    p=craft.principled(mat)
    p.inputs['Base Color'].default_value=(*rgb,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if glow:
        p.inputs['Emission Strength'].default_value=glow
        p.inputs['Emission Color'].default_value=(*rgb,1)
    if weather:
        craft.vary(mat,hue=.013,value=.37,rough=.185,scale=weather)
    if bump:
        nt=mat.node_tree
        n=craft._noise(nt,weather*9 if weather else 60,3)
        b=nt.nodes.new('ShaderNodeBump')
        b.inputs['Distance'].default_value=bump
        b.inputs['Strength'].default_value=.46
        nt.links.new(n.outputs['Fac'],b.inputs['Height'])
        nt.links.new(b.outputs[0],p.inputs['Normal'])
    return p


def palette():
    paint('iron',(.024,.033,.032),.198,.65,12,.0011)
    paint('coping',(.074,.108,.116),.196,.68,8,.0013)
    paint('bronze',(.31,.16,.052),.24,.78,14,.0009)
    paint('tin',(.29,.314,.30),.22,.74,8,.001)
    paint('rust',(.191,.062,.022),.65,.38,6,.002)
    paint('charcoal',(.021,.023,.026),.68)
    paint('ashlar',(.398,.339,.266),.66,.02,3,.007)
    paint('chalk',(.605,.541,.398),.49,0,5,.003)
    for i,c in enumerate([(.318,.174,.117),(.319,.223,.162),(.147,.182,.217)]):
        paint('lime'+str(i),c,.79,0,1.9,.013)
        craft.grime(M['lime'+str(i)],amount=.87,height=.44,seed=i)
    for i,c in enumerate([(.155,.048,.032),(.033,.083,.063),(.039,.053,.075)]):
        paint('wood'+str(i),c,.39,0,4,.0024)
    paint('pane',(.044,.066,.087),.21,.45,2,.0008)
    paint('grant',(.147,.142,.152),.34,.06,3,.008)
    craft.wet(M['grant'])
    for i,(c,a) in enumerate([((1,.48,.17),.47),((1,.68,.4),.32),((.51,.70,1),.18),
                ((1,.39,.13),.63),((1,.57,.264),1.306),((1,.37,.18),.49),((.59,.721,.839),.73),
                ((.76,.61,.52),.43),((1,.53,.33),.71)]):
        paint('apartment'+str(i),c,.75,0,0,0,a)
    paint('boutique',(.74,.47,.28),.64,glow=.685)
    paint('veilleuse',(.89,.32,.115),.64,glow=.472)
    for i,s in enumerate(OPAL_STRENGTHS):
        p=paint('opal'+str(i),(.148,.078,.039),.242,.01,12,.0019,s)
        frost('opal'+str(i),p)



def opal_wear(nt,source,uv,runs,fine,key):
    """Soot along the putty, streaked dried water, and a ring of scale in
    the lower channel. All three vary independently of the mantle's glow."""
    def op(a,b,c=0):return craft._math(nt,a,b,c)
    def sat(a):return craft._math(nt,'MULTIPLY',a,1.,clamp=True)
    x,v=uv.outputs[:2]
    edge=op('ABSOLUTE',op('SUBTRACT',x,.5))
    scrim=op('ADD',op('MULTIPLY',fine,.32),op('MULTIPLY',runs,.68))
    stain=op('SUBTRACT',scrim,.48)
    fall=op('ADD',v,op('MULTIPLY',stain,.326))
    top=sat(op('MULTIPLY',op('SUBTRACT',fall,.802),6.53))
    side=sat(op('MULTIPLY',op('SUBTRACT',op('ADD',edge,op('MULTIPLY',stain,.39)),.351),8.31))
    rim=op('SUBTRACT',op('MULTIPLY',runs,.119),v)
    salt=sat(op('MULTIPLY',op('ADD',rim,.064),8.6))
    m=op('MAXIMUM',op('MULTIPLY',side,.756),op('MAXIMUM',top,salt))
    # Grain coalesces close to the putty. A few darker droplets away from it.
    grain=sat(op('MULTIPLY',op('SUBTRACT',fine,.653),14.37))
    m=op('ADD',m,op('MULTIPLY',grain,op('ADD',.158,op('MULTIPLY',m,.77))))
    amber=craft._mix_color(nt,op('MULTIPLY',m,.87),source,(.042,.008,.002))
    # Diffuse silhouette of the inner chimney under the opal at the foot.
    seat=sat(op('MULTIPLY',op('SUBTRACT',.22,op('ADD',v,op('MULTIPLY',edge,.224))),6.3))
    amber=craft._mix_color(nt,op('MULTIPLY',seat,.82),amber,(.049,.015,.005))
    # Soft longitudinal flutes on one panel of older pressed glass.
    if key=='opal1':
        ridge=op('SINE',op('ADD',op('MULTIPLY',x,96.4),runs))
        amber=craft._mix_color(nt,op('ADD',.117,op('MULTIPLY',ridge,.114)),amber,(.168,.048,.01))
    return amber


def lamp_skirt(pt,a0):
    # Narrow reflected warmth in the punched drain slots of the base.
    b=Batch()
    for i in (5,0,1):
        a=a0+pi/3*i
        def point(t,r,h):
            return Vector(pt(a,r,h)).lerp(Vector(pt(a+pi/3,r,h)),t)
        for k in range(5):
            t=(k+.5)/5
            b.face([point(t+x,r,h) for x,r,h in ((-.061,.151,-.222),(.052,.151,-.222),
                (.056,.154,-.218),(-.067,.154,-.218))],'mantle vents')
        # Fluted bezels and a reinforcement plate under the gasket.
        b.rod(point(.05,.147,-.226),point(.95,.147,-.226),.003,'verdigris',6)
        for q in (.086,.5,.912):
            b.bead(*point(q,.148,-.227),.006,.006,.005,'zinc',5)
        b.pipe([pt(a,d,h) for d,h in ((.062,-.392),(.101,-.347),(.149,-.316),
               (.169,-.281),(.149,-.247),(.121,-.238))],.0038,'zinc',6)
        for d,h in ((.107,-.336),(.161,-.288),(.126,-.24)):
            b.bead(*pt(a,d,h),.008,.008,.007,'verdigris',6)
    b.finish('Jupe et trous d eau')


def frost(key,p):
    """Halo of the mantle through opaline glass, shadowed around the glazing bars."""
    nt=M[key].node_tree
    pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos,xyz.inputs[0])
    def mathnode(op,a,b): return craft._math(nt,op,a,b)
    def offset(k,value): return mathnode('SUBTRACT',xyz.outputs[k],value)
    h=mathnode('MULTIPLY',offset(2,LZ+.016),5.206)
    v=mathnode('SUBTRACT',mathnode('MULTIPLY',offset(0,LX),6.17),mathnode('MULTIPLY',offset(1,LY),3.66))
    mask=mathnode('ADD',mathnode('MULTIPLY',h,h),mathnode('MULTIPLY',v,v))
    mp=nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value=(83,83,10)
    nt.links.new(pos,mp.inputs['Vector'])
    runs=craft._noise(nt,1,3,coords=mp.outputs[0]).outputs[0]
    fine=craft._noise(nt,204,3).outputs[0]
    mask=mathnode('ADD',mask,mathnode('MULTIPLY',mathnode('SUBTRACT',runs,.5),.372))
    grad=nt.nodes.new('ShaderNodeValToRGB')
    grad.color_ramp.elements[0].color=(1,.856,.588,1)
    grad.color_ramp.elements[1].color=(.142,.036,.009,1)
    grad.color_ramp.interpolation='B_SPLINE'
    for val,c in ((.076,(1,.668,.318)),(.29,(.574,.242,.063)),(.654,(.215,.064,.016))):
        grad.color_ramp.elements.new(val).color=(*c,1)
    nt.links.new(mathnode('MULTIPLY',mask,.539),grad.inputs[0])
    # Cooler at the very edge, where the putty and glazing channel shield the light.
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['UV']
    uvw=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uv,uvw.inputs[0])
    tx=mathnode('ABSOLUTE',mathnode('SUBTRACT',uvw.outputs[0],.5),0)
    ty=mathnode('ABSOLUTE',mathnode('SUBTRACT',uvw.outputs[1],.5),0)
    border=mathnode('MAXIMUM',tx,ty)
    shadow=craft._math(nt,'MULTIPLY',mathnode('SUBTRACT',border,.389),5.91,clamp=True)
    ramp=craft._mix_color(nt,shadow,grad.outputs[0],(.071,.021,.007))

    n=nt.nodes.new('ShaderNodeMixRGB'); n.blend_type='MULTIPLY'; n.inputs[0].default_value=.28
    nt.links.new(ramp,n.inputs[1]); nt.links.new(fine,n.inputs[2])
    nt.links.new(opal_wear(nt,n.outputs[0],uvw,runs,fine,key),p.inputs['Emission Color'])
    p.inputs['Specular IOR Level'].default_value=.16
    p.inputs['Base Color'].default_value=(.18,.073,.022,1)


def ironwork(pt,a0):
    """Folded sheet zinc, punched vents, cast acanthus collars and water beads."""
    x,y,z=LX,LY,LZ
    b=Batch()
    def band(h,rad,thick,metal):
        b.turn(x,y,[(z+h+thick*sin(pi*k/10),rad+thick*cos(pi*k/10)) for k in range(-5,6)],metal,36)
    for h,rad,thick,metal in ((.368,.077,.005,'tin'),(.296,.081,.004,'bronze'),
          (.357,.078,.005,'iron'),(.404,.021,.005,'coping'),(.42,.026,.004,'coping'),
          (-.257,.080,.009,'coping'),(-.274,.058,.008,'iron'),(-.29,.055,.004,'bronze'),
          (-.594,.061,.004,'tin'),(-.525,.058,.005,'iron'),(-.311,.053,.005,'coping')):
        band(h,rad,thick,metal)
    for i in range(RIBS):
        a=a0+i*tau/RIBS
        b.pipe([pt(a,d,h) for h,d in ((.198,.209),(.207,.205),(.219,.186),(.229,.165),(.298,.076))],.0053,'coping',8)
        a+=pi/6
        for q in (-1,0,1):
            def onwall(rad,h,offset=0):
                return tuple(Vector(pt(a,rad,h))+Vector((-sin(a),cos(a),0))*(q*.019+offset))
            b.box(*onwall(.0577,.33),.004,.011,.034,'charcoal',(0,0,a))
            for k in [-1,1]:
                b.rod(onwall(.059,.311,.0066*k),onwall(.059,.348,.0066*k),.0017,'iron')
            b.rod(onwall(.061,.34,-.006),onwall(.061,.34,.006),.002,'coping')
            b.rod(onwall(.061,.327,-.006),onwall(.061,.327,.006),.002,'coping')
        for q in [-1,1]:
            p=pt(a,.174,.177)
            d=Vector((-sin(a),cos(a),0))
            b.rod(Vector(p)+d*q*.077,Vector(p)+d*q*.064,.0062,'bronze')
        # Raised lozenge rivets and nuts in the eave seam.
        for j in range(5):
            t=(j-2)*.037
            b.bead(*tuple(Vector(pt(a,.180,.2))+d*t),.004,.004,.004,'tin' if j==4 and i==0 else 'bronze')

    for i in range(FLUTES):
        a=i*tau/FLUTES+.13
        b.pipe([pt(a,d,h) for h,d in ((-.524,.047),(-.498,.045),(-.463,.047),(-.448,.053),(-.454,.062))],.005,'coping')
        b.bead(*pt(a,.061,-.45),.006,.006,.008,'bronze')
        b.bead(*pt(a,.061,-.283),.006,.006,.016,'iron')
        b.bead(*pt(a,.067,-.551),.004,.004,.005,'iron')
    for a in (a0,a0+pi):
        b.rod(pt(a,.051,-.55),pt(a,.082,-.55),.01,'bronze',6)
    for i in range(4):
        a=a0+i*pi/2
        b.rod(pt(a,.061,-.363),pt(a,.074,-.363),.008,'rust',6)
    b.finish('Pressed vents and casting')
    b=Batch()
    for i in range(RIBS):
        a=a0+i*pi/3
        for k in range(PANE_BEADS):
            t=u(.02,.98)
            h=-.195+.36*t; rad=.134+t*.047
            p=Vector(pt(a,rad,h)).lerp(Vector(pt(a+pi/3,rad,h)),u(.04,.96))
            size=.0014+.0043*(r.random()**3.5)
            b.bead(*p,size,size,size*u(1.04,1.86),'water',6)
        for k in range(RIM_BEADS):
            h,rad=r.choice([(.191,.209),(-.22,.15),(.173,.19)])
            p=Vector(pt(a,rad,h)).lerp(Vector(pt(a+pi/3,rad,h)),r.random())
            size=u(.0017,.0046)
            b.bead(*p,size,size,size*u(.9,2.1),'water',6)
    wet=b.finish('Sweat on glass')
    wet.visible_shadow=False

# Additional lantern fittings and their moving drops.
def lamp_detail(pt,a0):
    b=Batch()
    rng=random.Random(SEED+109)
    # Glazing clips, acute corner fillets and a small piano hinge on the access panel.
    for i in range(RIBS):
        a=a0+i*tau/RIBS
        n=a+tau/RIBS
        def along(h,t,extra=0):
            radius=.131+.049*(h+.207)/.392+extra
            return Vector(pt(a,radius,h)).lerp(Vector(pt(n,radius,h)),t)
        for t in (.057,.943):
            b.rod(along(-.206,t,.002),along(.176,t,.002),.0024,'coping',6)
            for high in (True,False):
                h=.174 if high else -.201
                sign=-1 if high else 1
                off=1 if t<.5 else -1
                # Rounded triangular pressure clips with dissimilar rivets.
                P=[along(h,t,.008),along(h,t+off*.162,.008),
                   along(h+sign*.006,t+off*.101,.008),along(h+sign*.015,t+off*.059,.008),
                   along(h+sign*.029,t+off*.023,.008),along(h+sign*.035,t,.008)]
                b.face(P,'iron')
                b.pipe(P[1:],.0017,'bronze',5)
                b.bead(*along(h+sign*.008,t+.024*off,.009),.0038,.0038,.0038,'tin' if rng.random()<.31 else 'bronze',6)
        for start,stop in ((-.193,-.157),(.122,.158)) if i==0 else ():
            for k in range(3):
                h=start+(stop-start)*k/3; h1=h+(stop-start)/3
                b.rod(along(h,.015,.016),along(h1-.001,.015,.016),.0069,'bronze' if k==1 else 'coping',9)
                b.rod(along(h,.055,.009),along(h+.004,.124,.008),.0031,'iron',6)
            b.rod(along(start-.004,.015,.016),along(stop+.003,.015,.016),.0025,'tin',6)
        if i==0:
            for m in (-.017,.017):
                b.rod(along(m,.938,.014),along(m,.848,.008),.004,'iron')
                b.bead(*along(m,.848,.008),.0058,.0058,.0058,'bronze')
            b.pipe([along(h,t,d) for h,t,d in ((-.02,1,.015),(-.03,.978,.026),(-.023,.923,.032),(-.004,.933,.03),(.021,.969,.016))],.0037,'bronze')
        # Seams in the folded metal, drip trough under the glazing.
        for rad,h,th,metal in ((.19,.175,.004,'coping'),(.152,-.213,.003,'bronze'),(.136,-.232,.003,'tin')):
            b.rod(pt(a,rad,h),pt(n,rad,h),th,metal,7)
        # Red oxide peeking through a flaked turned edge.
        for k in range(11):
            t=rng.uniform(.05,.935)
            h=rng.choice([.191,-.22])
            rad=.209 if h>0 else .152
            pt1=Vector(pt(a,rad,h)).lerp(Vector(pt(n,rad,h)),t)
            pt2=Vector(pt(a,rad,h)).lerp(Vector(pt(n,rad,h)),t+rng.uniform(.022,.067))
            b.face([pt1,pt2,pt2+Vector((0,0,rng.uniform(.002,.008))),pt1+Vector((0,0,.001))],
                    'rust' if k%3 else 'coping')
        # Palm leaves as short raised flutes on the finial.
        b.pipe([pt(a,rad,h) for rad,h in ((.023,.417),(.032,.43),(.031,.447),(.022,.463),(.008,.474))],.0029,'bronze',5)
        # Inner scrolls tucked against the arched outer brackets.
        p=[pt(a,d,h) for d,h in ((.043,-.42),(.055,-.389),(.064,-.344),(.08,-.321),(.096,-.316),(.107,-.322),(.108,-.335),(.1,-.34),(.094,-.332))]
        b.pipe(through_points(p,3),.005,'coping',7)
        b.bead(*p[-1],.008,.008,.009,'bronze',6)
        b.rod(pt(a,.107,-.276),pt(a,.077,-.232),.006,'iron',7)
        for s in (-1,1):
            vec=Vector((-sin(a),cos(a),0))
            b.rod(Vector(pt(a,.113,-.28))+vec*.011*s,Vector(pt(a,.113,-.28))+vec*.004*s,.004,'bronze')
    b.finish('Pattes et charnieres')

    # Painted inventory cartouche and service catch. Face back towards the pavement.
    b=Batch()
    nose=-2.08
    side=Vector((-sin(nose),cos(nose),0)); front=Vector((cos(nose),sin(nose),0))
    c=Vector(pt(nose,.061,-.803))
    def plate(x,y,z):return c+side*x+front*y+Vector((0,0,z))
    shape=[(-.033,.049),(.033,.049),(.046,.036),(.046,-.036),(.033,-.049),(-.033,-.049),(-.046,-.036),(-.046,.036)]
    b.rings([[plate(q,d,h) for q,h in shape] for d in (0,-.015)],'iron')
    b.face([plate(q*.926,.001,h*.926) for q,h in shape],'petrol')
    b.pipe([plate(q*.92,.002,h*.92) for q,h in shape],.0022,'bronze',6,True)
    for h in [-.036,.036]:
        b.rod(plate(0,.001,h),plate(0,.006,h),.004,'tin',6)
    for hh in [-.026,.026]:
        b.rod(plate(-.014,.004,hh),plate(.014,.004,hh),.001,'bronze',5)
    b.finish('Numero')
    txt=letters('17',*plate(0,.004,.001),.058,'flax',.875,1.04)
    txt.rotation_euler.z=nose+pi/2


def runnels(pt,a0):
    rng=random.Random(SEED+43)
    for i in range(PANE_STREAMS):
        b=Batch()
        a=a0+tau/RIBS*rng.choice([0,0,0,-1,-1,1])
        t=(.166,.25,.718,.326,.478,.813,.743,.514)[i]
        def glass(h,s):
            radius=.132+.049*(h+.207)/.392
            return Vector(pt(a,radius,h)).lerp(Vector(pt(a+pi/3,radius,h)),s)
        start=rng.uniform(.047,.161)
        bottom=start-rng.uniform(.093,.213)
        v=[glass(start+(bottom-start)*l/15,t+.009*sin(l*.91+i)+.012*sin(l*.59+i)) for l in range(16)]
        b.pipe(v,.00139,'stream',6)
        b.bead(*v[-1],.0032,.0032,.0049,'stream')
        o=b.finish('Lamp runnel')
        o.visible_shadow=False
        bead=Batch()
        bead.bead(0,0,0,.0043,.0043,.0087,'stream',8)
        o=bead.finish('Sliding bead')
        o.visible_shadow=False
        for l in range(16):
            o.location=v[l]
            o.keyframe_insert('location',frame=-16+i*13+(3.136+.91*sin(i))*l)
    for i in range(HEAD_DROPS):
        b=Batch()
        a=a0+pi/3*rng.choice([-1,0,0,1])
        p=Vector(pt(a,.21,.189)).lerp(Vector(pt(a+pi/3,.21,.189)),rng.random())
        b.turn(0,0,[(-.012,.001),(-.009,.0045),(-.005,.0051),(-.002,.003),(.003,.0015)],'stream',7)
        o=b.finish('Goutte')
        o.visible_shadow=False
        t=rng.uniform(-36,0)
        for f,h,s,sz in ((0,0,.11,.17),(19,0,.94,.83),(22,-.001,1,1.44),(23,-.012,.91,2.21),
                           (26,-.151,.79,3.042),(30,-.695,.62,4.041),(34,-1.28,0,0),(39,-1.46,0,0)):
            o.location=p+Vector((-.13*h,0,h))
            o.scale=(s,s,sz)
            o.keyframe_insert('location',frame=t+f*(1+.034*i))
            o.keyframe_insert('scale',frame=t+f*(1+.034*i))
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
            fc.modifiers.new('CYCLES')


def wind(frame):
    return .33+.625*math.exp(-((frame-WIND_MAX)/20)**2)+.196*math.exp(-((frame-16)/9)**2)


def crosswind():
    parts=[]
    for i in range(RAIN_BANKS):
        o=obj('Bourrasque %d'%i,None)
        o.empty_display_type='PLAIN_AXES'
        o.empty_display_size=.05
        for f in range(-9,143,5):
            g=wind(f)
            o.location.x=.091*sin(f*.081+.321*i)+.217*g*(.66+.34*sin(.186*f+.77*i))-.08
            o.keyframe_insert('location',index=0,frame=f)
        parts.append(o)
    return parts


def swing_shutter(ob,l,x,y,z,w,side,angle):
    # Pivot around the hinge instead of spinning a whole shutter about its centre.
    tip=side*w*.5
    for v in ob.data.vertices:v.co.x+=tip
    ob.location=(x,y,z)
    for f in range(-8,139,4):
        push=wind(f)*(sin(.154*f+1.773*l)+.31*sin(.287*f+l))
        ob.rotation_euler.z=angle+(.154 if l==9 else .088)*push
        ob.keyframe_insert('rotation_euler',index=2,frame=f)


def flutter(ob,x0,y,z,w,d,drop):
    ob.shape_key_add(name='Natural fall')
    ob.data.shape_keys.name=PREFIX+'Canvas hem'
    for n in (0,1):
        key=ob.shape_key_add(name='Puff %d'%n)
        for v in key.data:
            x,py,h=v.co
            corner=math.exp(-((x-x0-.229)/.322)**2)
            cloth=min(1.,max((y-py)/d,0.))**3
            edge=cloth*min(1,max((z-drop-h)*6.04,0.))
            amt=sin((x-x0)*11+2.64*n)*(.49+corner)*edge
            v.co.y+=.077*amt
            v.co.z+=.048*abs(amt)
            v.co.x+=.014*amt
        for f in range(-6,136,3):
            key.value=wind(f)*(.527+.32*sin(.379*f+2.7*n)+.136*cos(.724*f+n))
            key.keyframe_insert('value',frame=f)
    ob.data.shape_keys.animation_data.action.name=PREFIX+'Lifted valance'


def rain():
    """Several depths, longer and fainter streaks away from the lantern.
    Linear cyclic keys reset well outside the projected window."""
    rng=random.Random(SEED+9); rr=rng.uniform
    paint('water',(.134,.168,.16),.061,.44)
    stream=paint('stream',(.613,.714,.698),.076,.15)
    stream.inputs['Transmission Weight'].default_value=.76
    stream.inputs['IOR'].default_value=1.337
    # Tapered streaks catch the actual light from either side.
    wind_banks=crosswind()
    for i,alpha in enumerate((.266,.482,.71)):
        p=paint('rain'+str(i),(.767,.804,.845),.142,.077)
        p.inputs['Alpha'].default_value=alpha
        nt=M['rain'+str(i)].node_tree
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.435 if i==2 else .269
        diff=nt.nodes.new('ShaderNodeBsdfTranslucent')
        diff.inputs[0].default_value=(.875,.918,.964,1)
        nt.links.new(p.outputs[0],mix.inputs[1]); nt.links.new(diff.outputs[0],mix.inputs[2])
        # Taper opacity along the flight path, preserving a glint at the leading end.
        coords=nt.nodes.new('ShaderNodeTexCoord').outputs['Generated']
        xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(coords,xyz.inputs[0])
        fade=nt.nodes.new('ShaderNodeValToRGB')
        fade.color_ramp.elements[0].color=(.19,.19,.19,1)
        fade.color_ramp.elements[1].color=(0,0,0,1)
        fade.color_ramp.elements.new(.142).color=(1,1,1,1)
        nt.links.new(xyz.outputs[2],fade.inputs[0])
        clear=nt.nodes.new('ShaderNodeBsdfTransparent')
        fall=nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(fade.outputs[0],fall.inputs[0])
        nt.links.new(clear.outputs[0],fall.inputs[1]);nt.links.new(mix.outputs[0],fall.inputs[2])
        nt.links.new(fall.outputs[0],nt.nodes.get('Material Output').inputs[0])
    for i in range(RAIN_COUNT+LAMP_RAIN):
        b=Batch()
        y=rr(Y0+.105,LY-.269) if i%5<3 else rr(LY+.28,5.94)
        if i>=RAIN_COUNT*.81:y=rr(LY-.83,LY-.28)
        center=1.43+.518*(y-base.GLASS_Y)
        x=center+rr(-.659,.635)*(1+(y-Y0)*.243)
        h=rr(3.32,3.57)+.243*(y-Y0)
        end=rr(-.32,.03)
        drift=rr(.134,.277)
        speed=rr(.107,.215)
        span=speed*rr(.24,.72)
        w=rr(.00098,.00267)
        grey=rng.choices([0,1,2],weights=[4,3,1])[0]
        if i>=RAIN_COUNT:
            # Larger rain caught in front of the chimney. Distribute on both
            # sides of the silhouette and let the real light pick them out.
            y=LY-rr(.24,.82)
            x=LX+(y-LY)*.551+(-1 if i%2 else 1)*rr(.121,.552)
            drift=rr(.174,.336)
            speed=rr(.137,.234)
            span=speed*rr(.227,.518)
            w=rr(.00145,.00331)
            grey=rng.choice([1,2,2])
        a='rain'+str(grey)
        b.face([(-span*drift*t+side*w,-.543*side*w,span*t)
                for t,side in ((1,0),(.472,-.723),(.139,-1),(0,0),(.139,1),(.473,.723))],a)
        o=b.finish('Pluie %03d'%i)
        o.visible_shadow=False
        o.visible_diffuse=False; o.visible_glossy=False
        o.parent=wind_banks[i%RAIN_BANKS]
        t0=-rr(0,(h-end)/speed)
        t1=t0+(h-end)/speed
        for f,z in [(t0,h),(t1,end)]:
            o.location=(x+drift*(1.93-z),y,z)
            o.keyframe_insert('location',frame=f)
        # Guard the cyclic jump on both sides of the shutter interval. The drop
        # shrinks beyond the casement and remains tiny until reset is complete.
        for f,size in ((t0,.0001),(t0+1.02,.0001),(t0+1.47,1.),
                       (t1-1.47,1.),(t1-1.02,.0001),(t1,.0001)):
            o.scale=(size,)*3
            o.keyframe_insert('scale',frame=f)
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
            fc.modifiers.new('CYCLES')



def chimney(pt,a0):
    """The gas vent retains its old pieced zinc flashing. Light from the
    converted lantern leaks through two sets of perforations in the stove."""
    paint('verdigris',(.207,.366,.31),.274,.48,23,.0009)
    paint('wiped brass',(.631,.397,.17),.248,.62,33,.00037)
    paint('zinc',(.447,.505,.469),.193,.58,17,.00046)
    patina('verdigris',(.057,.138,.123),(.26,.156,.064),26,.546,(1,1,.52),.52)
    patina('wiped brass',(.106,.042,.011),(.41,.224,.098),33,.554,(2,1,1),.426)
    patina('zinc',(.172,.163,.142),(.236,.312,.218),41,.552,(2,1,.7),.735)
    paint('mantle apertures',(.925,.379,.093),.57,glow=1.72)
    paint('mantle vents',(.675,.219,.042),.6,glow=.912)
    rng=random.Random(SEED+578)
    b=Batch()
    # Rolled rim, worn through where the cap is lifted. Visible faces of
    # the vent have three short, open slots crossed by the existing ribs.
    for i in range(RIBS):
        a=a0+i*pi/3
        mid=a+pi/6
        perp=Vector((-sin(mid),cos(mid),0))
        def P(t,r,h):
            return Vector(pt(a,r,h)).lerp(Vector(pt(a+pi/3,r,h)),t)
        def chimneywall(t,h,off=0):
            return Vector(pt(mid,.0601+off,h))+perp*t
        for k in (-1,0,1):
            x0=.019*k
            b.face([chimneywall(x0+dx,h) for dx,h in
                    ((-.0045,.312),(.0045,.312),(.0045,.34),(.003,.346),(-.003,.346),(-.0045,.34))],
                    'mantle apertures' if k or i in (2,3) else 'mantle vents')
        # Zinc crown with a folded turned edge, brass fastener.
        b.rod(P(0,.086,.361),P(1,.086,.361),.0038,'zinc',6)
        b.rod(P(0,.087,.298),P(1,.087,.298),.0041,'verdigris',6)
        b.rod(P(0,.207,.202),P(1,.207,.202),.0047,'zinc',6)
        # Stepped flashing on the cap, an older green patch on one side.
        b.face([P(t,r,h) for t,r,h in ((.01,.163,.229),(.99,.163,.229),(.99,.077,.295),(.01,.077,.295))],
               'verdigris' if i!=5 else 'coping')
        b.pipe([pt(a,r,h) for h,r in ((.198,.21),(.212,.202),(.231,.169),(.273,.116),(.3,.08))],.0051,'zinc',7)
        b.rod(P(.019,.169,.227),P(.981,.169,.227),.003,'verdigris',6)
        # A pierced skirt just above the eaves, each stamped slot
        # completely rimmed by the opaque pressing.
        count=7
        for k in range(count):
            t=(k+.5)/count
            rr=rng.uniform(.97,1.033)
            def cut(dx,dz):
                return P(t+dx,.205-.021*dz,.205+.0145*dz*rr)
            b.face([cut(dx,h) for dx,h in ((-.037,0),(.037,0),(.026,.65),(0,.92),(-.029,.65))],
                   'mantle vents' if rng.random()>.31 else 'charcoal')
        # Rim of the drip trough and a high side of each corner post.
        b.rod(P(0,.15,-.214),P(1,.15,-.214),.0031,'wiped brass',6)
        b.rod(pt(a,.144,-.201),pt(a,.196,.184),.0039,'wiped brass',6)
        b.rod(pt(a,.15,-.212),pt(a,.158,-.212),.007,'zinc',6)
        # Cast corner fans span the glass where it is clamped to the roof.
        if i not in (0,1,5):continue
        for end in (0,1):
            def F(t,v,off=0):
                return P(1-t if end else t,.139+.049*(v+.207)/.392+off,v)
            curve=[(.038,.107),(.077,.109),(.072,.125),(.11,.143),(.19,.147),
                   (.213,.157),(.256,.157),(.288,.169),(.305,.181),(.038,.181)]
            b.face([F(t,h) for t,h in curve],'iron')
            b.pipe([F(t,h,.005) for t,h in curve[:8]],.0027,'wiped brass',5)
            b.bead(*F(.112,.164,.006),.0058,.0058,.0058,'wiped brass',6)
        # Palm rib cast into the sloping lid.
        for k in range(3):
            c=.5+(k-1)*.234
            b.pipe([P(c+(k-1)*.045*sin(pi*t),.164-.078*t+.012*sin(pi*t),
                      .229+.061*t+.003*sin(pi*t)) for t in (0,.25,.5,.75,1)],.0033,'wiped brass',5)
    b.turn(LX,LY,[(LZ+h,r) for h,r in ((.391,.026),(.396,.033),(.404,.031),(.407,.021))],'wiped brass',18)
    b.turn(LX,LY,[(LZ+h,r) for h,r in ((.416,.025),(.424,.032),(.43,.031))],'zinc',18)
    b.finish('Vents et coiffe')

    # A short ladder rest. By now the right acorn is a new casting.
    b=Batch()
    outward=Vector((-.487,-.873,.0))
    v=Vector((.873,-.487,0))
    origin=Vector((LX,LY,1.507))
    def B(q,h=0,d=0):
        return origin+q*v+h*Vector((0,0,1))+d*outward
    b.rod(B(-.261),B(.261),.014,'coping',12)
    for sign in [-1,1]:
        def end(q,h=0,d=0):
            return B(q*sign,h,d)
        for q0,q1,r,m in ((.064,.089,.022,'iron'),(.077,.086,.024,'wiped brass'),(.218,.226,.018,'zinc'),
                          (.229,.246,.022,'verdigris'),(.242,.256,.019,'wiped brass')):
            b.rod(end(q0),end(q1),r,m,10)
        b.bead(*end(.266),.025,.026,.026,'wiped brass' if sign>0 else 'verdigris',9)
        b.rod(end(.28),end(.304),.013,'wiped brass',9,.002)
        b.rod(end(.095,0,.013),end(.219,0,.013),.0027,'zinc',5)
        arc=[(.048,-.155),(.069,-.124),(.101,-.070),(.159,-.021),(.195,-.016),
             (.208,-.043),(.188,-.06),(.174,-.041),(.181,-.036)]
        b.pipe(through_points([end(q,h) for q,h in arc],3),.0075,'iron',7)
        b.pipe(through_points([end(q,h,.006) for q,h in arc[:-1]],2),.0027,'verdigris',5)
        b.bead(*end(.181,-.036),.011,.011,.011,'wiped brass',6)
        b.pipe(through_points([end(q,h) for q,h in ((.083,-.09),(.098,-.056),(.079,-.037),
            (.058,-.043),(.065,-.062))],3),.0054,'coping',6)
    for h in (-.164,-.143,.015):
        b.turn(LX,LY,[(origin.z+h+t,r) for t,r in ((-.005,.056),(.001,.064),(.006,.06))],
               'zinc' if h==-.143 else 'wiped brass',24)
    b.finish('Appui de l echelle')


def lantern():
    x,y,z=LX,LY,LZ
    lamp=bpy.data.lights.new(PREFIX+'LAMP_Lantern','POINT')
    lamp.energy=LANTERN_WATTS
    lamp.color=(1,.60,.301)
    lamp.shadow_soft_size=LANTERN_RADIUS
    obj('LAMP_Lantern',lamp).location=base.STREET_BULB
    b=Batch()
    b.turn(x,y,[(WALK-.012,.172),(WALK+.032,.172),(WALK+.043,.145),(WALK+.124,.134),
                (WALK+.166,.118),(.094,.094),(.147,.078),(.18,.062),(1.44,.044),
                (1.49,.061),(1.53,.061),(1.56,.041),(z-.264,.038),(z-.246,.088),
                (z-.227,.111),(z-.212,.133)],'iron',48)
    for i in range(FLUTES):
        a=i*tau/FLUTES
        b.rod((x+.060*cos(a),y+.060*sin(a),.19),(x+.043*cos(a),y+.043*sin(a),1.475),.010,'coping',8,.006)
    for h,rad in [(.15,.087),(.193,.075),(1.457,.063),(1.503,.071),(1.535,.053),(1.739,.054),(1.78,.063)]:
        b.turn(x,y,[(h-.012,rad-.006),(h-.006,rad),(h+.006,rad),(h+.012,rad-.006)],'bronze' if h in (1.503,1.739) else 'coping',32)
    a0=PANE_ANGLE
    def pt(a,rad,h):return (x+cos(a)*rad,y+sin(a)*rad,z+h)
    glass=Batch()
    for i in range(RIBS):
        a=a0+i*tau/RIBS; a2=a+tau/RIBS
        glass.face([pt(a,.131,-.207),pt(a2,.131,-.207),pt(a2,.18,.185),pt(a,.18,.185)],
                   'opal'+str((0,1,2,2,2,1)[i]))
        b.rod(pt(a,.133,-.216),pt(a,.184,.201),.0098,'iron',10,.012)
        b.rod(pt(a,.143,-.212),pt(a,.194,.19),.0023,'bronze')
        b.bead(*pt(a,.177,.185),.018,.018,.021,'coping')
        b.bead(*pt(a,.135,-.21),.015,.015,.019,'iron')
        b.pipe(through_points([pt(a,d,h) for d,h in ((.032,-.47),(.047,-.411),(.092,-.346),(.14,-.321),(.16,-.286),(.15,-.254),(.118,-.244),(.102,-.263),(.114,-.283))]),.008,'iron',8)
    panes=glass.finish('Frosted hexagon')
    uv=panes.data.uv_layers.new(name=PREFIX+'Glazing')
    for l in range(24):uv.data[l].uv=((0,0),(1,0),(1,1),(0,1))[l%4]
    panes.visible_shadow=False
    sol=panes.modifiers.new('STREET_pane lip','SOLIDIFY'); sol.thickness=.0038
    craft.bevel(panes,.0016,2)
    for profile,m in [
        ([(-.236,.114),(-.224,.146),(-.214,.15),(-.206,.148),(-.201,.136)],'coping'),
        ([(.174,.186),(.187,.19),(.191,.206),(.201,.208),(.218,.185),(.227,.162),(.295,.073)],'iron'),
        ([(.183,.195),(.189,.201)],'bronze'),
        ([(.294,.085),(.303,.085),(.305,.046),(.355,.046),(.358,.085),(.37,.076),(.392,.023)],'coping')]:
        b.turn(x,y,[(z+h,w) for h,w in profile],m,6,a0,False)
    b.turn(x,y,[(z+h,w) for h,w in ((.388,.029),(.396,.031),(.4,.028),(.405,.023),(.412,.019),(.421,.027),(.432,.032),(.447,.031),(.456,.027),(.464,.021),(.471,.008),(.485,.006),(.492,.001))],'iron',24)
    b.finish('Gas standard')
    chimney(pt,a0)
    lamp_skirt(pt,a0)
    ironwork(pt,a0)
    lamp_detail(pt,a0)
    retainer(pt,a0)
    runnels(pt,a0)

# Apartments occupy y..y+.70, except the projecting sills, iron and shutters.


def town_palette():
    for key,rgb in [('old rose',(.344,.102,.083)),('sage',(.098,.149,.115)),
                    ('flax',(.46,.359,.258)),('bottle',(.041,.09,.071)),
                    ('cabernet',(.133,.021,.026)),('denim',(.056,.134,.19)),
                    ('ochre',(.483,.245,.068)),('linen',(.707,.614,.452)),
                    ('cafe',(.118,.051,.028)),('ceramic',(.68,.66,.58)),
                    ('velvet',(.054,.038,.037)),('petrol',(.042,.097,.116)),
                    ('lilac',(.257,.182,.228)),('sienna',(.327,.095,.04)),
                    ('moss',(.133,.158,.039)),('boxwood',(.032,.084,.033)),
                    ('pistache',(.136,.226,.079)),('pink',(.633,.139,.227)),
                    ('poppy',(.518,.032,.017)),('daisy',(.781,.664,.464))]:
        paint(key,rgb,.44,.07,5.1,.002)
    paint('letter',(.819,.518,.141),.355,.12,12,.00063)
    paint('nickel',(.329,.342,.34),.196,.81)
    paint('slate',(.086,.095,.101),.334,.31,4,.002)
    paint('terracotta',(.372,.121,.072),.61,.0,4,.0034)
    paint('burnt',(.062,.047,.046),.694,.01,4,.001)
    paint('mirror',(.082,.122,.158),.135,.54,1.8,.002)
    paint('shaded',(.021,.033,.041),.26,.51,2.0,.003)
    paint('glaze',(.16,.237,.29),.153,.56,4,.002).inputs['Alpha'].default_value=.104
    paint('blown',(.25,.22,.167),.232,.31,3,.003).inputs['Alpha'].default_value=.246
    paint('shade',(.98,.65,.286),.71,glow=1.23)
    paint('under',(.96,.736,.466),.67,glow=1.61)
    paint('screens',(.45,.266,.144),.74,glow=.235)
    paint('satin',(.648,.32,.112),.76,glow=.728)
    paint('blue satin',(.136,.162,.184),.78,glow=.164)
    paint('henna',(.465,.147,.042),.81,glow=.49)
    paint('lastlight',(.78,.447,.276),.77,glow=.612)
    paint('lastsilk',(.269,.356,.435),.78,glow=.777)
    for key in ('lastlight','lastsilk','apartment6'):
        socket=craft.principled(M[key]).inputs['Emission Strength']
        val=socket.default_value
        for frame,ratio in [(1,1),(60,1),(64,.84),(70,.91),(77,.48),(82,.12),(93,.042),(120,.042)]:
            socket.default_value=val*ratio
            socket.keyframe_insert('default_value',frame=frame)
        nt=M[key].node_tree
        nt.animation_data.action.name=PREFIX+'Dimming '+key


def shade_gradient(mat,x,z,scale=1):
    nt=M[mat].node_tree
    p=craft.principled(M[mat])
    pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    node=nt.nodes.new('ShaderNodeVectorMath'); node.operation='SUBTRACT'
    node.inputs[1].default_value=(x,0,z); nt.links.new(pos,node.inputs[0])
    project=nt.nodes.new('ShaderNodeVectorMath'); project.operation='MULTIPLY'
    project.inputs[1].default_value=(scale,0,.853*scale)
    nt.links.new(node.outputs[0],project.inputs[0])
    dist=nt.nodes.new('ShaderNodeVectorMath'); dist.operation='LENGTH'
    nt.links.new(project.outputs[0],dist.inputs[0])
    cold=tuple(.052*c for c in p.inputs['Emission Color'].default_value[:3])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=p.inputs['Emission Color'].default_value
    ramp.color_ramp.elements[1].color=(*cold,1)
    ramp.color_ramp.interpolation='EASE'
    nt.links.new(dist.outputs['Value'],ramp.inputs[0])
    tint=craft._mix_color(nt,craft._math(nt,'MULTIPLY',craft._noise(nt,14,4).outputs[0],.31),
                          ramp.outputs[0],cold)
    nt.links.new(tint,p.inputs['Emission Color'])
    p.inputs['Base Color'].default_value=(.083,.049,.02,1)
    p.inputs['Specular IOR Level'].default_value=.21


def curtain(x,y,z,w,h,i,side):
    """Raised folds with a gathered waist and weighted hem. Two independent billow shapes."""
    b=Batch()
    nx,ny=(21,14) if i in MOVING_FABRIC else (11,7)
    start=u(.155,.40)*w
    if i==10:start=.323 if side==-1 else .193
    if i==13:start=.297 if side==-1 else .316
    phase=u(0,tau)
    silk=('satin','screens','blue satin','henna')[i%4]
    if i==10:silk='satin'
    if i==13:silk='lastsilk'
    v=[]; f=[]; dist=[]
    for j in range(ny+1):
        t=j/ny
        gather=1-.355*math.exp(-(t-.71)**2/.028)
        width=start*(.85+t*.58)*gather
        for k in range(nx+1):
            s=k/nx
            fold=cos(s*18.6+phase+.52*sin(5*t+s*4))
            v.append((x+side*(w*.5+.016-width*s+.009*fold),
                      y+.247+(.031*fold+.014*sin(s*37+phase+t))*(.62+t)-.058*sin(t*pi),
                      z+h*(.501-t)+(.023*fold+.016*cos(9*s))*t**6))
            if j<ny and k<nx:
                q=j*(nx+1)+k
                f.append((q,q+1,q+nx+2,q+nx+1))
            dist.append((s,t,fold))
    b.add(v,f,silk,True)
    ob=b.finish('Voilage %02d %s'%(i,'G' if side<0 else 'D'))
    uv=ob.data.uv_layers.new(name=PREFIX+'Courtine')
    for loop in ob.data.loops:
        uv.data[loop.index].uv=dist[loop.vertex_index][:2]
    if i in MOVING_FABRIC:
        ob.shape_key_add(name='Hanging')
        ob.data.shape_keys.name=PREFIX+'Pleats %d %d'%(i,side)
        for p in range(2):
            key=ob.shape_key_add(name='Draft %d'%p)
            for l,(s,t,fold) in enumerate(dist):
                f=(.19+.81*s)*t**.641
                key.data[l].co.x+=side*(.15 if p==0 else -.099)*f*(.76+.24*sin(t*7+phase+s*4))
                key.data[l].co.y+=f*(.026*fold+.06*sin(4*t+s+phase+3*p))
                key.data[l].co.z+=.04*t*f
            for frame in range(-8,145,6):
                q=frame*(.117 if i==10 else .086)+phase*.75+p*2.9
                key.value=max(0,.59*sin(q)+.22*cos(2.42*q+phase)+.17)
                key.keyframe_insert('value',frame=frame)
        ob.data.shape_keys.animation_data.action.name=PREFIX+'Open window %d %d'%(i,side)


def room(b,x,y,z,w,h,i):
    # The rooms have physical depth. A shallow cone and shade break up the light on the back wall.
    mat='apartment'+str(LIT[i])
    xx=x+(.319 if i==10 else u(-.061,.282))
    zz=z+(-.036 if i==10 else u(-.32,.267))
    shade_gradient(mat,xx+.113,zz-(.179 if i==10 else 0),.935 if i==10 else 1.24 if i!=13 else 1.019)
    b.box(x,y+.668,z,w+.12,.038,h+.13,mat)
    for side in (-1,1):curtain(x,y,z,w,h,i,side)
    dep=y+.464
    light='lastlight' if i==13 else 'shade'
    if i==10:
        for k in range(23):
            a=k*tau/23; a2=a+tau/23
            b.face([(xx+.16*cos(a),dep+.16*sin(a),zz+.014),
                   (xx+.16*cos(a2),dep+.16*sin(a2),zz+.014),
                   (xx+.16*cos(a2-.024),dep+.16*sin(a2-.024),zz-.026),
                   (xx+.16*cos(a+.135),dep+.16*sin(a+.135),zz-.039),
                   (xx+.16*cos(a+.018),dep+.16*sin(a+.018),zz-.022)],'satin')
            b.rod((xx+.16*cos(a),dep+.16*sin(a),zz+.005),
                  (xx+.085*cos(a),dep+.085*sin(a),zz+.146),.0024,'screens',5)
    if i in (0,4,10,13,17):
        b.rod((xx,dep,zz+.147),(xx,dep,z+h/2),.007,'charcoal',6)
        b.turn(xx,dep,[(zz+.143,.024),(zz+.194,.024),(zz+.209,.013)],'bronze',10)
        b.turn(xx,dep,[(zz-.015,.16),(zz+.01,.162),(zz+.147,.081)],light,20)
        for top,rad in ((zz-.009,.16),(zz+.147,.08)):
            b.turn(xx,dep,[(top-.005,rad+.004),(top+.004,rad+.004)],'bronze',20)
        b.bead(xx,dep,zz-.012,.048,.048,.05,light if i==13 else 'under')
        for q in range(0,10):
            a=q*tau/10
            b.rod((xx+.16*cos(a),dep+.16*sin(a),zz),(xx+.081*cos(a),dep+.081*sin(a),zz+.143),.0027,'cafe',4)
    else:
        b.turn(xx,dep,[(zz-.076,.11),(zz+.107,.077)],light)
        b.rod((xx,dep,z-h*.5),(xx,dep,zz),.017,'bronze')
    b.box(x,y+.478,z-.598,w,.265,.083,'cafe')
    for k in range(5):
        xx=x-w*.37+k*w*.103
        height=u(.179,.394)
        b.box(xx,y+.419,z-.565+height*.5,w*.093,.165,height,
              ('denim','cabernet','cafe','ochre','sage')[k],(0,u(-.065,.065),0))
    b.turn(x+w*.33,y+.373,[(z-.55,.085),(z-.52,.11),(z-.393,.109),(z-.354,.043),(z-.287,.038)],'bottle',10)
    if i in (10,13):
        plant_window(b,x+w*.361,y+.372,z-.287,i)
        return
    for k in range(8):
        a=u(-.236,.128); hh=u(.112,.349)
        p=(x+w*.33+a,y+.365+u(-.062,.077),z-.285+hh)
        b.rod((x+w*.33,y+.373,z-.29),p,.004,'bottle',5)
        b.bead(*p,.041,.032,.048,('moss','boxwood','sienna')[k%3],5)


def apartment(b,x,y,z,w,h,i,j):
    wood=('chalk','sage','wood2')[j]
    dark=('wood0','wood1','petrol')[j]
    if i in (10,13):folded_blind(b,x,y,z,w,h,i)
    if i==13: bistro_blind(x,y,z,w,h)
    if i in LIT: room(b,x,y,z,w,h,i)
    else:
        b.box(x,y+.124,z,w,.03,h,'shaded')
    # Six panes, occasionally re-glazed in different stock.
    levels=(-.5,-.194,.194,.5)
    for side in [-1,1]:
        for k in range(3):
            glass='glaze' if i in LIT else ('mirror','pane','shaded')[(i+k)%3]
            if i in PANE_REPAIRS and k==i%3 and side==(-1 if i%2 else 1):
                glass='blown' if i in LIT or glass=='mirror' else 'mirror'
            b.face([(x+w*(side+q)*.25,y+.093,z+levels[k+l]*h) for q,l in [(-1,0),(1,0),(1,1),(-1,1)]],glass)
        b.box(x+side*(w*.5+.046),y-.012,z,.119,.117,h+.126,'ashlar')
        b.box(x+side*(w*.5+.004),y-.025,z,.027,.12,h,'chalk')
        b.box(x+side*(w*.5-.035),y+.046,z,.07,.089,h,wood)
        b.box(x+side*(w*.5-.072),y+.063,z,.025,.037,h,dark)
        b.box(x,y-.034,z+side*(h*.5+.04),w+.292,.202,.105,'ashlar')
        b.box(x,y+.041,z+side*(h*.5-.033),w,.092,.068,wood)
    for s in [-.0175,.0175]:
        b.box(x+s,y+.049,z,.033,.096,h,dark)
        b.box(x+s,y-.003,z,.012,.018,h,wood)
    for k in levels[1:-1]:
        b.box(x,y+.053,z+k*h,w,.067,.037,wood)
        b.box(x,y+.026,z+k*h-.012,w,.027,.011,dark)
    zz=z-h*.5
    b.box(x,y-.079,zz-.04,w+.33,.28,.077,'ashlar')
    b.box(x,y-.083,zz+.001,w+.302,.297,.018,'coping',(.085,0,0))
    b.box(x,y-.225,zz-.021,w+.295,.021,.027,'tin')
    b.box(x,y-.089,z+h*.5+.103,w+.302,.144,.044,'chalk')
    if j!=2:
        b.box(x,y-.044,z+h*.5+.055,.177,.24,.156,'chalk')
    if i in BALCONIES: balcony(x,y,zz,w,i)
    if i in PLANTERS: planter(x+(.14 if i==10 else u(-.197,.184)),y-.112,zz+.002,i)
    for l,(number,side) in enumerate(WINDOW_SHUTTERS):
        if i==number: shutter(x,y,z,w,h,i,j,side,l)


def shutter(x,y,z,w,h,i,j,side,l):
    b=Batch()
    width=w*.492
    m=('wood0','bottle','denim','lilac','sage')[l%5]
    severity=l in SLIPPED
    for a in (1,-1):
        b.box(a*(width*.5-.029),0,0,.057,.046,h-.025,m)
        b.box(0,0,a*(h*.5-.052),width-.066,.044,.075,m)
        b.box(0,-.029,a*(h*.5-.105),width,.014,.03,'iron')
        b.rod((-side*width*.5,.022,a*h*.38-.042),(-side*width*.5,.022,a*h*.38+.06),.011,'bronze')
    b.box(0,0,.016,width-.055,.05,.066,m)
    nn=23
    for k in range(nn):
        if k==nn//2 or severity and k in [3+l%5,17-l%5]: continue
        material=('wood1' if k==l+4 and i%3==0 else m)
        b.box(0,0,(k-11)*(h-.21)/nn,width-.084,.024,(h-.21)/nn*.978,material,(-.582,u(-.013,.013),0))
    shutter_ironwork(b,side,width,h,l)
    ob=b.finish('Volet %02d %d'%(i,side))
    if l in (6,9,10):craft.bevel(ob,.0029,1)
    angle=({0:.953,6:1.155,9:1.334,10:.431,11:1.113,12:1.202,14:1.031}.get(l,u(.187,.63)))*-side
    ob.location=(x+side*(w*.5+.037+cos(angle)*width*.5),y-.121+sin(angle)*width*.5*side,
                 z-(.049 if severity else 0))
    ob.rotation_euler=(0,side*(.078 if severity else .016),angle)
    if l in (6,9,11):
        swing_shutter(ob,l,x+side*(w*.5+.037),y-.121,z-.033,width,side,angle)


def balcony(x,y,z,w,i):
    b=Batch()
    width=w+(.316 if i==10 else .235)
    d=.433 if i==10 else .315
    H=.592 if i==10 else .724
    b.box(x,y-.5*d,z-.104,width+.098,d+.11,.158,'ashlar')
    b.box(x,y-.5*d,z-.179,width+.063,d+.08,.056,'lime0')
    for g in (1,-1):
        xx=x+g*.5*width
        b.rod((xx,y-d,z-.061),(xx,y-d,z+H+.051),.017,'iron')
        b.bead(xx,y-d,z+H+.067,.026,.026,.037,'bronze')
        b.rod((xx,y-d+.02,z+H),(xx,y,z+H),.019,'iron')
        b.rod((xx,y-d+.02,z+.049),(xx,y,z+.049),.014,'iron')
        for k in (.25,.5,.75):
            b.rod((xx,y-d*k,z+.049),(xx,y-d*k,z+H),.01,'iron',5)
        b.pipe([(xx-.098*g,y-.028-d*t,z-.476+.245*sqrt(t)) for t in (0,.04,.115,.243,.41,.643,.827,.98)],.022,'iron')
    for a in (.047,H-.106,H):
        b.box(x,y-d,z+a,width+.039,.036,.025,'iron')
    b.rod((x-.5*width,y-d,z+H+.019),(x+.5*width,y-d,z+H+.019),.014,'coping')
    for k in range(9):
        xx=x+width*(k/8-.5)
        b.rod((xx,y-d,z+.041),(xx,y-d,z+H-.031),.009,'iron',6)
        if k==8:continue
        cx=xx+width/16
        b.bead(cx,y-d,z+H-.05,.017,.017,.023,'bronze',6)
        for side in (1,-1):
            b.pipe([(cx+.026*sin(tau*j/12)+side*.037,y-d,z+.254+.175*cos(tau*j/12))
                    for j in range(12)],.0065,'iron',5,True)
    b.finish('Garde corps %d'%i)
    if i==10:balcony_ornament(x,y,z,width,d,H)


def leaf(b,stem,d,length,width,mat,curvature=-.22,rib=False):
    """Paired surfaces along a folded midrib. d sets the axis of the leaf."""
    d=Vector(d).normalized()
    tangent=d.cross(Vector((0,-1,.149))).normalized()
    bone=[];v=[];f=[]
    for i,c in enumerate((0.061,.644,.97,.682,.033)):
        t=i*.25
        ctr=Vector(stem)+d*(t*length)+Vector((0,-.017,curvature*length))*t**2
        bone.append(ctr)
        v.extend((ctr-tangent*(width*c)+Vector((0,.315*c*width,0)),ctr,
                  ctr+tangent*(width*c)+Vector((0,.317*c*width,.004*c))))
        if i:
            q=i*3
            f.extend([(q-3,q-2,q+1,q),(q-2,q-1,q+2,q+1)])
    b.add(v,f,mat,True)
    if rib:b.pipe(bone,.0017,'moss',3)


def floret(b,c,size,tint,rng,rich=False):
    # A cluster of overlapping, asymmetric cups in different stages of opening.
    phase=rng.random()*tau
    c=Vector(c); tangent=Vector((0,rng.uniform(.14,.823),1)).normalized()
    for i in range(8 if rich else 5):
        angle=phase+i*(2.39 if rich else 1.257)
        radius=size*rng.uniform(.74,1.16)*(.671 if i>=5 else 1.)
        d=Vector((cos(angle),0,0))+sin(angle)*tangent
        h=Vector((-sin(angle),0,0))+cos(angle)*tangent
        tip=c+radius*d+Vector((0,-(.61 if i<5 else .93)*radius,.109*radius))
        center=c+radius*(.724*d+Vector((0,-.358,.023)))
        m=tint if i%5!=3 else {'pink':'old rose','poppy':'cabernet','ochre':'daisy','daisy':'flax'}.get(tint,'pink')
        b.face([c,center-h*.456*radius,tip-h*.23*radius,tip+h*.27*radius,center+h*.44*radius],m)
    if rich:b.bead(*(c+Vector((0,-.63*size,.074*size))),.009,.007,.008,'ochre',5)


def plant_window(b,x,y,z,i):
    rng=random.Random(SEED+377*i)
    start=Vector((x,y,z))
    for k in range(7):
        a=tau*k/7
        d=Vector((.186*cos(a),.064*sin(a),rng.uniform(.109,.301)))
        q=start+d
        t=start+d*.471+Vector((.018,0,.034))
        b.pipe([start,t,q],.0041,'boxwood',5)
        for j in range(4):
            leaf(b,t.lerp(q,j*.25),(sin(6.7*j+k),rng.uniform(-.62,.39),rng.uniform(-.07,.83)),
                 rng.uniform(.055,.13),rng.uniform(.012,.023),'pistache' if (k+j)%3==0 else 'bottle',-.45)
        if k in (2,3,5):floret(b,q,.041,'daisy',rng)
    # A loose sprig reaching over the rim.
    for j in range(8):
        leaf(b,start,(sin(j+.97),-.396,rng.uniform(-.61,1)),.157,.032,'bottle',-.274)


def geraniums(b,x,y,z,i,dx):
    rng=random.Random(SEED*i+39)
    for k in range(17):
        root=Vector((x+rng.uniform(-dx*.88,dx*.88),y+rng.uniform(-.076,.013),z+.178))
        q=root+Vector((rng.uniform(-.158,.128),rng.uniform(-.084,.023),rng.uniform(.092,.284)))
        t=root.lerp(q,.48)+Vector((.021,0,.033))
        b.pipe([root,t,q],.0038,'boxwood',4)
        for l in range(4):
            a=tau*l/4+k
            leaf(b,root.lerp(q,.26*l),(.822*cos(a),.736*sin(a),rng.uniform(-.138,.97)),
                 rng.uniform(.052,.115),rng.uniform(.022,.041),rng.choice(('pistache','sage','boxwood','bottle')),-.347,l==0)
        if k%3!=2:
            for n in range(4):
                p=q+Vector((.027*cos(n*1.882),-.019*rng.random(),.034*sin(n*1.793)))
                m='daisy' if k==7 else 'pink' if i==10 and n>0 else 'poppy'
                floret(b,p,rng.uniform(.023,.039),m,rng,n==2)
    for k in range(4):
        xx=x+dx*(k*.5-.73)
        fall=rng.uniform(.172,.422)
        path=[(xx,y,z+.18)]
        for j in range(10):
            a=j/9
            t=Vector((xx+.041*sin(a*pi*2.5+k),y-.152-.053*a,z+.236-fall*a**1.427))
            path.append(t)
            leaf(b,t,(-1 if j%2 else 1,-.369,-.26),rng.uniform(.048,.104),.028,'pistache' if j in (3,9) else 'boxwood')
        b.pipe(path,.0036,'boxwood',4)
    # Raised lips, chipped paint and wrought supports slung under the box.
    if i%3==1:
        for s in (-1,1):
            xx=x+s*.158
            b.pipe([(xx,y-.055,z+.124),(xx,y-.111,z+.154),(xx,y-.126,z+.137),
                   (xx,y-.126,z+.014),(xx,y-.089,z-.005),(xx,y+.108,z-.005)],.009,'coping',6)
            b.rod((xx,y-.133,z+.116),(xx,y-.12,z+.116),.012,'rust',6)
        for k in range(13):
            xx=x+rng.uniform(-.25,.25)
            h=z+rng.uniform(.027,.131)
            b.face([(xx,y-.094,h),(xx+.014,y-.094,h-.011),(xx+.031,y-.094,h-.009)],'terracotta')


def sash_garden_motion(o,z,i):
    o.shape_key_add(name='Still air')
    o.data.shape_keys.name=PREFIX+'Wind %d'%i
    for n in (0,1):
        key=o.shape_key_add(name='Gust %d'%n)
        for v in key.data:
            x,y,h=v.co
            growth=max(0.,h-z-.179)
            trail=max(0.,z-h-.019)
            bend=(.62+sin(16*x+7*y+1.14*n)*.29)*(.613*growth**1.66+.176*trail)
            v.co.x+=bend*(1.06 if n==0 else -.59)
            v.co.y+=bend*.234*cos(n+13*x)
            v.co.z-=bend*.296
        for f in range(-6,136,5):
            g=wind(f)
            key.value=g*(.48+.32*sin(.242*f+i+pi*n)+.196*cos(.473*f+i+n))
            key.keyframe_insert('value',frame=f)
    o.data.shape_keys.animation_data.action.name=PREFIX+'Balcony breeze %d'%i


def planter(x,y,z,i):
    b=Batch()
    terr=('terracotta','sage','sienna','flax')[i%4]
    if i%3==1:
        b.box(x,y,z+.076,.51,.185,.153,terr)
        b.box(x,y,z+.16,.557,.22,.042,'terracotta')
        b.box(x,y,z+.18,.502,.188,.014,'burnt')
        dx=.25
    else:
        b.turn(x,y,[(z,.071),(z+.136,.096),(z+.143,.11),(z+.177,.11)],terr,11)
        b.turn(x,y,[(z+.174,.104),(z+.181,.101)],'burnt',11)
        dx=.084
    if i in (10,13):
        geraniums(b,x,y,z,i,dx)
        o=b.finish('Geraniums %d'%i)
        sash_garden_motion(o,z,i)
        return
    for k in range(15):
        sx=x+u(-dx,dx); sy=y+u(-.069,.055)
        ex=sx+u(-.144,.148);ey=sy+u(-.114,.066);ez=z+u(.197,.439)
        if k%6==4:
            ey=y-.18;ez=z+u(.036,.173)
        middle=((ex+sx)*.5,ey,ez*.46+(z+.31)*.54)
        b.pipe([(sx,sy,z+.176),middle,(ex,ey,ez)],.004,'boxwood',4)
        for l in range(4):
            angle=k+l*tau/4
            q=u(.031,.093)
            p=Vector((ex,ey,ez))
            d=Vector((q*cos(angle),q*sin(angle),u(-.05,.045)))
            v=Vector((.021*sin(angle),-.021*cos(angle),0))
            b.face([p,p+d*.5+v,p+d,p+d*.5-v],r.choice(['moss','boxwood','pistache']))
        if k%3==0:
            tint=('daisy','poppy','pink','old rose')[i%4]
            b.bead(ex,ey,ez+.038,.032,.028,.032,tint,6)
            if i in (10,13):b.bead(ex-.018,ey-.008,ez+.03,.021,.025,.024,'poppy',5)
    b.finish('Jardiniere %d'%i)

# The florist is centred in the thin left casement, not on the centre line of its facade.


def letters(body,x,y,z,size,m,aspect=1,spacing=1.0,lean=0):
    c=bpy.data.curves.new(PREFIX+body,'FONT')
    c.body=body
    c.align_x='CENTER'; c.align_y='CENTER'
    c.resolution_u=3; c.size=size; c.space_character=spacing
    c.shear=lean
    c.materials.append(M[m])
    o=obj('Enseigne '+body,c); o.location=(x,y,z)
    o.rotation_euler.x=pi*.5; o.scale.x=aspect
    return o


def casing(b,x,y,z,w,h,d,m,t=.024):
    for s in (-1,1):
        b.box(x+s*(w-t)*.5,y,z,t,d,h,m)
        b.box(x,y,z+s*(h-t)*.5,w-t*2,d,t,m)


def balcony_ornament(x,y,z,w,d,H):
    """Cast iron hearts, a cast zinc drip, damaged stone and drainage stains."""
    b=Batch()
    for i in range(8):
        cx=x+w*((i+.5)/8-.5)
        # Split curves terminate in small cast leaves.
        for s in (-1,1):
            b.pipe([(cx+s*dx,y-d-.008,z+dz) for dx,dz in
                    [(0,.136),(.011,.198),(.046,.233),(.054,.26),(.04,.287),(.019,.292),(.016,.277),(.023,.272)]],.0054,'iron',5)
        b.bead(cx,y-d-.012,z+.153,.009,.012,.019,'bronze',6)
        for k in (1,-1):
            b.rod((cx,y-d,z+H-.045),(cx+w*.061*k,y-d,z+H-.047),.006,'iron',5)
    for s in (-1,1):
        xx=x+s*w*.401
        for k in range(4):
            b.box(xx,y-.206+.022*k,z-.213-.043*k,.168-.023*k,.449-.043*k,.058,'ashlar')
        b.box(xx,y-.319,z-.286,.085,.118,.141,'chalk')
    for t,depth,width,m in [(.015,.098,.043,'ashlar'),(.049,.124,.029,'chalk'),(.162,.118,.021,'lime1')]:
        b.box(x,y-d-.019,z-t,w+depth,.163,width,m)
    b.box(x,y-d-.106,z-.012,w+.114,.026,.034,'coping')
    b.box(x,y-d-.119,z-.027,w+.132,.021,.011,'tin')
    rng=random.Random(SEED+425)
    for k in range(8):
        xx=x+(.51 if k%3 else -.51)*rng.uniform(.28,1.28)
        zz=z-.066; yy=y-d-.0565
        for g in range(5):
            width=rng.uniform(.006,.034); h=rng.uniform(.029,.092)
            xx+=rng.uniform(-.016,.021); yy-=.00085
            b.face([(xx-width,yy,zz),(xx,yy,zz-h),(xx+.016,yy,zz-.041),(xx+width,yy,zz)],'wash')
    b.finish('Ferronnerie')


def folded_blind(b,x,y,z,w,h,i):
    """Cotton roller blind and fittings above the sash."""
    depth=y+.117
    top=z+h*.493
    c='screens' if i==10 else 'blue satin'
    b.rod((x-w*.49,depth,top-.038),(x+w*.49,depth,top-.038),.046,c,12)
    fall=.208 if i==10 else .333
    b.box(x,depth,top-fall*.5,w-.09,.008,fall,c,(0,-.012,0))
    for a in (-1,1):
        b.rod((x+a*(w*.5-.015),depth,top),(x+a*(w*.5-.015),depth,top-.099),.016,'iron')
    b.rod((x-w*.458,depth,top-fall-.008),(x+w*.458,depth,top-fall+.005),.013,'cafe',7)
    for j in range(15):
        dx=w*.906/15
        xx=x+(j-7)*dx
        b.face([(xx+dx*(k*.125-.5),depth-.002,top-fall-.017-.032*sin(k*pi/8)) for k in range(9)],c)
    xx=x+.22*w
    b.pipe([(xx,depth,top-fall),(xx-.009,depth-.009,top-fall-.117),
            (xx-.013,depth-.012,top-fall-.265)],.003,'cafe',5)
    b.turn(xx-.013,depth-.012,[(top-fall-.311,.019),(top-fall-.281,.011),(top-fall-.265,.015)],'bronze',8)
    for j in range(9):
        x1=xx-.013+.013*cos(j*tau/9)
        b.rod((x1,depth-.012,top-fall-.308),(x1+.006*sin(j),depth-.013,top-fall-.359),.0027,'flax',4)


def fleur_lettering(x,y,z):
    """Six hand-laid capitals with split serifs and a worn, slightly offset ground."""
    b=Batch()
    strokes={
        'F':[(0,0,0,1),(0,1,.63,1),(0,.536,.458,.536),(.617,1,.642,.842),(.452,.638,.452,.444),(-.096,0,.114,0)],
        'L':[(0,0,0,1),(0,0,.604,0),(.604,0,.63,.16),(-.106,1,.108,1)],
        'E':[(0,0,0,1),(0,1,.605,1),(.593,1,.609,.848),(0,.515,.435,.515),
             (.435,.596,.435,.404),(0,0,.612,0),(.621,0,.637,.162)],
        'U':[(0,1,0,.276),(.621,1,.621,.276),(-.081,1,.113,1),(.518,1,.718,1)],
        'R':[(0,0,0,1),(0,1,.298,1),(0,.51,.298,.51),(.241,.51,.625,0),(-.088,0,.104,0),(.554,0,.682,0)],
        'S':[(.534,.923,.552,.791),(.064,.114,.058,.245)]
    }
    def arc(cx,cz,rx,rz,a,e,n=11):
        return [(cx+rx*cos(a+(e-a)*k/n),cz+rz*sin(a+(e-a)*k/n)) for k in range(n+1)]
    curls={'U':[arc(.31,.276,.311,.278,pi,2*pi)],
           'R':[arc(.298,.755,.284,.245,pi*.5,-.5*pi)],
           'S':[arc(.307,.769,.259,.237,.199*pi,1.392*pi)+[(.4,.474)]+arc(.294,.248,.284,.247,.394*pi,-.818*pi)]}
    for layer,mat in enumerate(('cafe','letter')):
        for i,l in enumerate('FLEURS'):
            left=x+(i-2.835)*.103+.005*(1-layer)
            baseline=z-.079+.0027*sin(7.533*i)-.005*(1-layer)
            def point(q,s):
                return (left+.108*q+.0013*s*cos(i),y-.008*layer,baseline+.159*s)
            for q,s,t,v in strokes[l]:
                radius=.0096 if abs(s-v)>.29 else .0071 if abs(q-t)>.24 else .0046
                b.rod(point(q,s),point(t,v),radius*(1.14 if not layer else 1),mat,6)
            for path in curls.get(l,[]):b.pipe([point(q,s) for q,s in path],.00941 if not layer else .0088,mat,6)
    for side in (-1,1):
        xx=x+side*.368
        b.bead(xx,y-.003,z,.016,.007,.016,'letter',6)
        for k in (-1,1):
            b.pipe([(xx+.038*side,y,z+.005*k),(xx+.061*side,y,z+.008*k),
                    (xx+.132*side,y,z+.053*k)],.004,'letter',5)
            b.bead(xx+.132*side,y,z+.053*k,.007,.006,.008,'letter',6)
        b.rod((xx+.063*side,y,z),(xx+.164*side,y,z),.005,'letter',5,.001)
    b.finish('Lettres dorees')


def chipped_paint(a,e,y):
    b=Batch();rng=random.Random(SEED+212)
    # Leaf, red bole, older coat, exposed wood in networks spreading from joints.
    for k in range(97):
        x=rng.uniform(a+.093,e-.123)
        z=rng.choice([1.802,1.82,2.063,2.117])+rng.uniform(-.014,.009)
        m=rng.choice(['ochre','cafe','burnt','ashlar','wood0'])
        for j in range(rng.randint(1,4)):
            dx=rng.uniform(.009,.034);dz=rng.uniform(.002,.015)
            xx=x+rng.uniform(-.038,.037);zz=z+rng.uniform(-.018,.019)
            dep=y-.292-rng.uniform(.0001,.0015)
            b.face([(xx,dep,zz),(xx+dx,dep,zz+dz*.48),(xx+.73*dx,dep,zz+dz),(xx+.46*dx,dep,zz+dz*.72)],m)
    for t in range(13):
        x=a+.14+t*(e-a-.28)/12
        for z in (1.823,2.068):
            b.rod((x,y-.303,z),(x,y-.269,z),.007,'bronze',7)
    b.finish('Gilding loss')


def door(b,x,y,j):
    wood='wood'+str(j)
    b.box(x,y+.074,.782,.899,.184,2.553,wood)
    b.box(x,y-.025,.97,.711,.023,1.245,'mirror' if j!=2 else 'pane')
    casing(b,x,y-.056,.97,.753,1.296,.067,'cafe',.042)
    for s in (1,-1):
        b.box(x+.124*s,y-.056,.97,.024,.036,1.233,wood)
        b.box(x,y-.056,.97+.23*s,.703,.036,.038,wood)
        b.box(x+s*.194,y-.031,-.031,.333,.058,.565,wood)
        casing(b,x+s*.194,y-.062,-.031,.298,.532,.031,'cafe',.018)
        casing(b,x+s*.194,y-.084,-.031,.242,.471,.017,wood,.019)
    b.box(x,y-.047,-.394,.821,.058,.138,'bronze')
    b.box(x,y-.065,.204,.279,.024,.078,'bronze')
    b.box(x,y-.086,.208,.225,.022,.035,'charcoal')
    b.box(x-.336,y-.084,.595,.06,.021,.219,'bronze')
    b.rod((x-.336,y-.086,.64),(x-.336,y-.171,.64),.016,'bronze')
    b.bead(x-.336,y-.169,.64,.039,.034,.039,'letter')
    b.box(x,y+.021,1.704,.718,.028,.13,'shaded')
    b.box(x,y-.091,1.744,.219,.037,.105,'denim')
    letters(str((3,5,7)[j]),x,y-.114,1.744,.104,'linen')
    b.box(x,y-.058,WALK+.016,.98,.398,.071,'ashlar')


def fanlight(b,xa,xe,y):
    x=(xa+xe)*.5; w=xe-xa
    for z in (1.319,1.728):
        b.box(x,y,z,w,.111,.064,'wood1')
        b.box(x,y-.063,z+.022,w,.028,.009,'letter')
    for s in (-1,1):
        xx=x+s*w*.25
        for radius,m in ((.151,'bronze'),(.329,'wood1'),(.353,'bronze')):
            b.pipe([(xx+1.22*radius*cos(t*pi/24),y,1.33+radius*sin(t*pi/24)) for t in range(25)],.012,m)
        for t in range(1,8):
            a=t*pi/8
            b.rod((xx+.18*cos(a),y,1.33+.15*sin(a)),(xx+.414*cos(a),y,1.33+.342*sin(a)),.009,'wood1')
        b.bead(xx,y,1.325,.072,.026,.07,'letter')
    b.box(x,y,1.53,.049,.087,.419,'wood1')


def bouquet(b,x,y,z,k):
    """Paper wrapped bunches of cut stock and geraniums."""
    material=('tin','sage','nickel','terracotta','ochre','tin')[k]
    h=u(.207,.362)
    b.turn(x,y,[(z,.072),(z+.014,.079),(z+h-.015,.109),(z+h,.119),(z+h+.018,.118)],material,11)
    b.turn(x,y,[(z+h+.012,.109),(z+h+.019,.107)],'velvet',11)
    tint=('pink','poppy','daisy','lilac','old rose','ochre')[k]
    for i in range(14):
        n=Vector((u(-.23,.23),u(-.127,.142),u(.105,.427)))
        root=Vector((x,y,z+h+.01))
        sprout=root+n; leaf=root+.57*n
        b.rod(root,sprout,.004,'boxwood',4)
        for j in range(2):
            a=i*8+j*3.455
            d=Vector((.132*cos(a),.086*sin(a),u(-.109,.149)))
            v=Vector((.026*sin(a),-.026*cos(a),.017))
            b.face([leaf,leaf+d*.5-v,leaf+d,leaf+d*.5+v],('sage','pistache','boxwood')[(j+i)%3])
        if i%4:
            # Slightly cupped five-petal florets.
            c=tint if i!=1 else 'flax'
            a=u(0,pi); scale=u(.73,1.21)
            for p in range(5):
                a+=tau/5
                d=Vector((cos(a),-.31,sin(a)))*.042*scale
                t=Vector((sin(a),-.061,-cos(a)))*.016*scale
                b.face([sprout,sprout+.76*d-t,sprout+d,sprout+.76*d+t],c)
            if i%2: b.bead(*sprout,.013,.012,.012,'ochre',5)
    if k in (1,2,4):
        b.box(x,y-.115,z+.164,.123,.007,.073,'flax',(0,u(-.15,.15),0))
        b.box(x,y-.12,z+.164,.087,.005,.01,'cafe')


def flowers(b,a,e,y):
    x=(a+e)*.5
    shade_gradient('boutique',4.191,1.137,.845)
    for i,(xx,z) in enumerate(BUNCHES):
        dep=y+(.277 if i%2==0 else .084)
        b.box(xx,dep,(z-.149)*.5,.254,.274,z+.149,('cafe','wood0','sage')[i%3])
        bouquet(b,xx,dep,z,i)
    for k in range(13):
        h=u(.065,.345)
        xx=a+.127*k
        b.rod((xx,y+.571,1.7),(xx,y+.569,1.7-h),.003,'bottle',4)
        for s in range(6):
            b.face([(xx,y+.55,1.72-h+.054*s),(xx+.048*(-1)**s,y+.526,1.668-h+.049*s),
                    (xx-.019,y+.515,1.684-h+.054*s)],'bottle' if k%2 else 'moss')
    b.rod((x+.08,y+.437,1.93),(x+.08,y+.437,1.361),.009,'iron')
    b.turn(x+.08,y+.437,[(1.271,.14),(1.292,.14),(1.348,.046),(1.384,.03)],'coping')
    b.bead(x+.08,y+.437,1.276,.055,.052,.066,'shade')
    fanlight(b,a,e,y-.175)


def bindings(b,a,e,y):
    shade_gradient('veilleuse',5.93,.829,.786)
    spines=('denim','sienna','wood0','lilac','bottle','ochre','cabernet','flax','cafe','linen','petrol')
    for i in range(4):
        bot=i*.415-.038
        b.box((a+e)*.5,y+.263,bot-.024,e-a,.461,.052,'cafe')
        b.box((a+e)*.5,y+.019,bot-.024,e-a,.054,.019,'bronze')
        xx=a+.039
        while xx<e-.137:
            w=u(.032,.083)
            h=u(.171,.368)
            yy=y+u(.058,.132)
            if r.random()<.128:
                xx+=u(.079,.127)
                continue
            mat=r.choice(spines)
            angle=u(-.046,.034)
            if r.random()<.103:
                xx+=.051
                angle=-.251
            b.box(xx+w*.5,yy+.105,bot+h*.5,w-.002,.214,h,mat,(0,angle,0))
            for k in (.099,.834):
                b.box(xx+w*.5+sin(angle)*(k-.5)*h,yy-.004,bot+h*k,w-.003,.006,.011,'letter' if mat!='flax' else 'cafe',(0,angle,0))
            if r.random()<.35:
                b.box(xx+w*.5,yy-.005,bot+.571*h,w*.684,.007,.058,'flax',(0,angle,0))
            xx+=w
    # Illustrated books propped against the spines.
    for xx,z,yaw in [(5.62,.388,-.171),(5.811,.388,-.041),(6.164,.804,.063),(6.793,-.034,-.032)]:
        b.box(xx,y-.042,z+.161,.199,.03,.306,'flax',(-.119,yaw,0))
        b.box(xx,y-.072,z+.133,.167,.018,.173,'wood0',(0,yaw,0))
        b.box(xx,y-.065,z+.247,.14,.032,.02,'cafe',(0,yaw,0))
        b.bead(xx,y-.09,z+.122,.05,.011,.059,'ochre')


def canopy(x,y,z,w,kind):
    """One continuous cloth edge, apart from a single rip in the bookshop valance."""
    b=Batch()
    n=25 if kind==2 else 19
    d=.773 if kind==2 else .889
    drop=.326 if kind==2 else .259
    x0=x-w*.5
    def cloth(q,t):
        a=q/n
        belly=.049*sin(t*pi)+.037*t*sin(a*pi)
        seam=.0097*t*sin(q*pi)**2
        return Vector((x0+a*w,y-d*t,z-drop*t-belly+seam+.006*sin(q*3.477)*t))
    def edge(q,flap=False):
        p=cloth(q,1)
        hem=.13+.039*sin(pi*q%pi)+.009*sin(1.634*q)
        p.y-=.024+.016*sin(q*2.434)
        if kind==2 and 1.5<=q<=3.5:
            if q<=2.5:hem*=1-(q-1.5)*.8
            else:hem*=.85+.15*(q-2.5)
            p.y-=.041*sin(pi*(q-1.5)*.5)
            if flap:
                hem=.204
                p.y-=.079
                p.x+=.02
        p.z-=hem
        return p
    for j in range(n):
        mat=(('cabernet','flax') if kind==2 else ('wood1','sage'))[j%2]
        if j==8:mat='old rose' if kind==2 else 'bottle'
        for a in range(6):
            t0=j+a/6; t1=t0+1/6
            for l in range(5):
                b.face([cloth(t0,l*.2),cloth(t0,(l+1)*.2),cloth(t1,(l+1)*.2),cloth(t1,l*.2)],mat)
            lo=edge(t0,kind==2 and j==2 and a==3)
            hi=edge(t1)
            b.face([cloth(t0,1),lo,hi,cloth(t1,1)],mat)
            b.rod(lo,hi,.0044,'ochre' if kind==2 else 'flax',4)
            if kind==2 and j<=5:
                b.rod(lo+Vector((0,-.002,.016)),hi+Vector((0,-.002,.016)),.0021,'linen',4)
        if j%2==0:
            b.pipe([cloth(j,t/6) for t in range(7)],.0032,'cafe' if kind==2 else 'bottle',4)
    if kind==2:
        for k in range(8):
            p=edge(2.5,True)
            b.pipe([p,p+Vector((.008*k,-.011,-.031)),p+Vector((.008*k,-.023,-.039-.027*sin(k)))],.0017,'flax',3)
    ob=b.finish('Marquise %d'%kind)
    if kind==2: flutter(ob,x0,y,z,w,d,drop)
    b=Batch()
    b.rod((x0,y,z),(x0+w,y,z),.038,'iron')
    b.pipe([cloth(j,1)+Vector((0,.022,-.024)) for j in range(n+1)],.018,'coping',7)
    for side in [-1,1]:
        xx=x+side*(.5*w-.082)
        b.rod((xx,y,z-drop-.565),(xx,y-d,z-drop-.027),.017,'coping')
        b.rod((xx,y,z-drop-.164),(xx,y-d+.244,z-drop-.204),.009,'iron')
        b.box(xx,y+.047,z-drop-.389,.062,.137,.517,'iron')
        b.rod((xx-.034,y,z-drop-.565),(xx+.034,y,z-drop-.565),.024,'bronze',8)
        b.rod((xx-.032,y-d+.017,z-drop-.027),(xx+.032,y-d+.017,z-drop-.027),.024,'rust',8)
        b.rod((xx-.046,y,z),(xx+.046,y,z),.06,'coping',10)
        for k in (-1,1):
            b.pipe([(xx+.047*k,y+.057*cos(tau*j/12),z+.057*sin(tau*j/12)) for j in range(12)],.007,'bronze',4,True)
    if kind==2:
        xx=x-w*.5+.058
        b.pipe([(xx,y,z-.065),(xx-.024,y-.022,z-.221),(xx-.112,y-.026,.668),
                (xx-.11,y-.044,.594),(xx-.108,y-.144,.576),(xx-.104,y-.172,.565)],.008,'nickel')
        b.rod((xx-.104,y-.172,.565),(xx-.227,y-.172,.565),.017,'cafe')
        b.rod((xx-.236,y-.172,.565),(xx-.218,y-.172,.565),.018,'bronze')
    b.finish('Bannes et manivelle %d'%kind)


def shop(b,a,e,y,j):
    x=(a+e)*.5; w=e-a
    wood='wood'+str(j)
    trim=('bronze','letter','flax')[j]
    left=j!=2
    doorx=a+.573 if left else e-.573
    aa=a+(1.127 if left else .148); ee=e-(.148 if left else 1.127)
    width=ee-aa; midx=(aa+ee)*.5
    b.box(x,y+.301,1.959,w-.016,.764,.409,wood)
    b.box(x,y+.25,-.291,w-.012,.869,.411,wood)
    b.box(midx,y+.647,.834,width+.09,.079,1.938,('pane','boutique','veilleuse')[j])
    b.box(midx,y+.228,-.079,width,.811,.108,wood)
    for xx in (a+.078,e-.078,doorx+(.483 if left else -.483)):
        b.box(xx,y+.191,.774,.139,.764,2.552,wood)
        for t in (-1,1):b.box(xx+t*.047,y-.208,.825,.016,.045,1.837,'cafe')
        for h,s in [(-.394,.179),(-.139,.074),(1.614,.051),(1.686,.092)]:
            b.box(xx,y-.168,h,.151,.179,s,wood)
        b.box(xx,y-.211,1.515,.098,.036,.123,trim)
        b.bead(xx,y-.238,1.512,.032,.021,.036,'bronze')
    door(b,doorx,y,j)
    b.face([(xx,y-.144,zz) for xx,zz in [(aa,-.071),(ee,-.071),(ee,1.764),(aa,1.764)]],'glaze')
    for k in range(1,(4,2,3)[j]):
        xx=aa+k*width/(4,2,3)[j]
        b.box(xx,y-.167,.819,.049,.083,1.841,wood)
        b.box(xx,y-.212,.819,.013,.014,1.841,trim)
    for h,d,t,mat in [(1.746,.298,.086,wood),(1.787,.314,.013,trim),
               (2.107,.364,.034,wood),(2.148,.451,.063,wood),(2.185,.482,.013,'tin')]:
        b.box(x,y-.096,h,w-.029,d,t,mat)
    b.box(x,y-.153,1.956,w-.08,.233,.361,wood)
    casing(b,x,y-.275,1.944,w-.193,.302,.03,trim,.012)
    if j==1:
        fleur_lettering(4.236,y-.281,1.94)
        chipped_paint(a,e,y)
    else:
        letters(TITLES[j],(x-.321,4.184,6.775)[j],y-.296,1.94,(.241,.221,.254)[j],trim,
                (.876,.894,1)[j],1.12)
    if j==1:
        letters('5',doorx,y-.292,1.935,.174,'flax')
        flowers(b,aa,ee,y)
    elif j==2:
        bindings(b,aa,ee,y)
        canopy(midx,y-.287,1.716,width-.026,j)
    else:
        canopy(midx,y-.287,1.723,width-.039,j)
        for h in (.117,.67,1.16):
            b.box(midx,y+.223,h-.026,width,.319,.048,'wood0')
            for k in range(15):
                xx=aa+.142+k*width/16
                scale=u(.206,.35)
                b.turn(xx,y+.166,[(h,.055),(h+.64*scale,.055),(h+.743*scale,.024),(h+scale,.024)],('bottle','bronze','wood1')[k%3],7)
    for k in range(4):
        casing(b,aa+width*(.125+.25*k),y-.212,-.29,width*.25-.061,.271,.051,'cafe',.021)
    b.box(midx,y-.206,-.114,width+.052,.134,.053,'ashlar')


def enamel_daisy(b,d):
    """Repousse petals under weathered pale enamel, seed head and decorative beading."""
    rng=random.Random(SEED+91)
    for i in range(14):
        a=tau*i/14+.093
        h=rng.uniform(.107,.138)
        v=Vector((0,cos(a),sin(a)))
        n=Vector((0,-sin(a),cos(a)))
        center=Vector((-.037,0,-.318))
        loops=[]
        for t,w in ((0,.004),(.36,.014),(.73,.022),(.933,.014),(1,.002)):
            q=center+v*(.026+t*h)+n*.01*sin(t*5.21)
            q.x-=.011*sin(t*pi)
            loops.append([q+n*(w*cos(tau*k/6))+Vector((.0074*sin(tau*k/6),0,0)) for k in range(6)])
        b.rings(loops,'linen' if i%5 else 'flax',True)
        b.rod(center+v*.036+Vector((-.013,0,0)),center+v*.093+Vector((-.019,0,0)),.0026,'ochre',4,.001)
    b.bead(-.047,0,-.318,.019,.048,.048,'bronze',14)
    for k in range(16):
        a=k*2.39; rr=.011*sqrt(k)
        b.bead(-.063,rr*cos(a),-.318+rr*sin(a),.004,.007,.007,'ochre' if k%3 else 'letter',5)
    for k in range(38):
        a=k*tau/38
        b.bead(-.04,d*.459*cos(a),-.327+d*.459*sin(a),.004,.005,.005,'bronze' if k%5 else 'letter',5)
    for k in range(20):
        a=rng.uniform(0,tau);rr=d*rng.uniform(.45,.485)
        b.face([(-.033,rr*cos(a+j*.047),-.327+(rr+h)*sin(a+j*.047)) for j,h in ((0,.004),(1,-.005),(2,.007))],'rust')
    b.pipe([(-.033,.228*cos(tau*k/32),-.327+.228*sin(tau*k/32)) for k in range(32)],.0058,'bronze',6,True)


def flower_extras():
    b=Batch()
    y=FRONTS[1][2]
    # Finished order wrapped in butcher's paper on the end of the shelf.
    x=4.298
    b.box(x,y+.331,.013,.278,.354,.142,'cafe')
    corsage=Vector((x,y+.27,.136))
    for j in range(18):
        a=j*tau/18; c=(j+1)*tau/18
        def point(h,t):
            d=.056+.178*h
            return corsage+Vector((cos(t)*d-.074*h,sin(t)*d*.72,h+.038*sin(t*6)*h))
        b.face([point(0,a),point(0,c),point(.463+.078*cos(4*c),c),point(.463+.078*cos(4*a),a)],'flax' if j%4 else 'linen')
    b.turn(x-.018,y+.27,[(.273,.091),(.294,.09)],'cabernet',13)
    rng=random.Random(SEED+795)
    for i in range(14):
        q=corsage+Vector((rng.uniform(-.246,.067),rng.uniform(-.061,.084),rng.uniform(.491,.723)))
        b.rod(corsage,q,.0039,'bottle',4)
        floret(b,q,.046,'poppy' if i%3 else 'daisy',rng,True)
        leaf(b,q+Vector((0,0,-.062)),(rng.uniform(-1,1),-.293,.476),.102,.019,'pistache')
    # Hanging ivy and filigree in the two arched transoms.
    for x0 in (3.761,4.644):
        for side in (-1,1):
            path=[(x0+side*(.179+.009*t)*cos(.178*t),y-.216,1.338+(.15+.009*t)*sin(.178*t)) for t in range(10)]
            b.pipe(path,.0065,'bronze',6)
            for t in (1,5,8):
                q=Vector(path[t])
                leaf(b,q,(side*.166,-.026,.109),.047,.014,'letter',-.28)
    # A glass shelf with small price slips painted in black.
    for i,(xx,zz,cost) in enumerate(((3.857,.491,'3 F'),(4.042,.624,'5 F'),(4.542,.442,'4 F'))):
        yy=y-.036
        b.rod((xx,yy+.067,zz-.151),(xx,yy,zz),.0039,'iron',5)
        b.box(xx,yy,zz,.113,.006,.064,'linen')
        letters(cost,xx,yy-.006,zz,.051,'cafe',.85,1.046,.161)
    # Worn upper lock and a knotted strand on the glazing.
    b.box(4.211,y-.217,1.046,.036,.052,.298,'bronze')
    b.rod((4.212,y-.251,1.02),(4.212,y-.245,1.124),.016,'coping')
    b.rod((4.212,y-.224,1.072),(4.212,y-.246,1.072),.008,'tin')
    b.finish('Commandes et prix')


def broadsheets():
    """Hand-printed notices pasted to the outside, small for the shot but bold in silhouette."""
    for i,(x,j,z) in enumerate(PAPER_NOTICES):
        b=Batch()
        y=FRONTS[j][2]-.145
        w=(.16,.21,.151,.206,.266)[i]
        h=w*1.345
        rng=random.Random(SEED+i)
        tilt=rng.uniform(-.107,.149)
        def q(dx,dz,dep=0):
            return (x+dx*w-tilt*dz*h,y-dep,z+dz*h+tilt*dx*w)
        pts=[q(-.5,.5),q(-.5,-.462)]
        for k in range(11):pts.append(q((k+1)/12-.5,-.49+rng.uniform(-.062,.115),rng.uniform(.003,.019)))
        pts.extend([q(.5,-.4),q(.5,.492)])
        b.face(pts,('linen','flax','ochre','flax','chalk')[i])
        for s in [-1,1]:
            b.box(*q(s*.315,.47,.009),.043,.007,.029,'flax',(0,-tilt+rng.uniform(-.229,.203),0))
            b.pipe([q(s*.444,a,.008) for a in (.38,.127,-.208,-.334)],.002,'wood0',4)
        for k in range(7):
            dx=.361 if k in (0,4) else rng.uniform(.201,.352)
            lvl=-.142-.029*k
            b.rod(q(-dx,lvl,.014),q(dx,lvl,.014),.0021,'burnt',4)
        for k in range(3):
            d=.197-.039*k
            q0=q(.0,.067,.009+k*.0007)
            b.rod(q0,(q0[0],q0[1]-.001,q0[2]),w*d,('cabernet','ochre','denim')[k],12)
        for s in (-1,1):
            b.rod(q(s*.282,-.037,.009),q(s*.343,.169,.009),.0061,'old rose',4)
        sign=letters(('AVIS','CINÉ','BAL','AVIS','EXPO')[i],*q(0,.297,.014),w*.272,'cafe',.88,1.04)
        sign.rotation_euler.y=-tilt
        b.finish('Affiche %d'%i)


def illustrated_books():
    b=Batch()
    y=FRONTS[2][2]
    for i,(x,z,shade,trim) in enumerate(((5.612,.388,'denim','flax'),(5.821,.388,'cabernet','letter'),
             (6.159,.804,'flax','bottle'),(6.776,-.034,'sage','flax'))):
        yy=y-.102
        b.box(x,yy,z+.153,.189,.029,.301,shade)
        casing(b,x,yy-.016,z+.151,.173,.285,.005,trim,.0045)
        for t in (-1,1):
            b.box(x,yy-.019,z+.154+.104*t,.092,.003,.006,trim)
        b.rod((x,yy-.017,z+.126),(x,yy-.019,z+.126),.062,trim,21)
        # Foreground trees against a printed moon.
        for s in (-1,1):
            xx=x+s*.031
            b.face([(xx-.018,yy-.023,z+.089),(xx+.021,yy-.023,z+.089),(xx-.003,yy-.023,z+.163)],shade)
            b.box(xx,yy-.023,z+.087,.007,.003,.026,shade)
        b.rod((x,yy-.023,z+.163),(x,yy-.026,z+.163),.011,shade,12)
        letters(('OISEAUX','PARIS','ALPES','AN 1814')[i],x,yy-.027,z+.231,.034,trim,.94)
    for x,z in [(5.736,.812),(6.118,.399)]:
        for k in range(4):
            xx=x+.016*cos(46.78*k);zz=z+.039*k
            a=.091*sin(k*5.026)
            m=('wood0','bottle','denim','ochre')[k]
            b.box(xx,y-.052,zz+.019,.274,.107,.034,'flax',(0,0,a))
            for s in (-1,1):
                b.box(xx,y-.051,zz+.019+.017*s,.287,.124,.005,m,(0,0,a))
            b.box(xx+.127,y-.053,zz+.019,.018,.113,.034,m)
    b.finish('Petits livres')


def trade_signs():
    for i,(x,j,z,d) in enumerate(TRADE):
        y=FRONTS[j][2]-.194
        b=Batch()
        b.box(x,y+.038,z-.118,.085,.086,.409,'iron')
        b.rod((x,y,z),(x,y-.858,z),.019,'iron')
        b.bead(x,y-.874,z,.041,.046,.05,'bronze')
        b.pipe([(x,y-.415*(t/14)**1.62,z-.242+.242*sqrt(t/14)) for t in range(15)],.017,'iron')
        b.pipe([(x,y-.477+.007*k*cos(.4*k),z-.072+.005*k*sin(.4*k)) for k in range(15)],.012,'iron')
        b.rod((x,y-.374,z-.052),(x,y-.374,z),.009,'iron')
        b.rod((x,y-.588,z-.065),(x,y-.588,z),.009,'iron')
        b.finish('Potence %d'%i)
        b=Batch()
        for s in (-1,1):
            for k in range(3):
                b.pipe([(.011*cos(t*pi/4),.123*s,-.031-.036*k+.027*sin(t*pi/4)) for t in range(8)],.004,'bronze',4,True)
        m=('cabernet','wood1','bottle','wood0','denim')[i]
        if i%2==0:
            b.rod((-.032,0,-.327),(.032,0,-.327),d*.5,m,32)
            for side in (-1,1):
                b.rod((0,side*.123,-.116),(0,side*.123,-.206),.0081,'iron')
            for rad in (.45,.412):
                b.pipe([(-.033,d*rad*cos(k*tau/32),-.327+d*rad*sin(k*tau/32)) for k in range(32)],.009,'letter',5,True)
            if i==2:
                enamel_daisy(b,d)
            else:
                for k in range(3):b.box(-.036,0,-.31-k*.035,.011,d*(.48 if k==0 else .367),.021,'flax')
        else:
            b.box(0,0,-.277,.071,d,.315,m)
            for s in (-1,1):
                b.box(-.04,0,-.277+.13*s,.018,d-.03,.018,'letter')
                b.box(-.04,(d*.5-.031)*s,-.277,.018,.018,.254,'letter')
            b.box(-.046,0,-.244,.011,.249,.057,'linen')
        o=b.finish('Metier %d'%i)
        o.location=(x,y-.569,z)
        o.rotation_euler.x=.144 if i==2 else u(-.041,.031)
        o.rotation_euler.z=.186 if i==2 else u(-.029,.016)
        for f in range(-7,135,4):
            o.rotation_euler.y=wind(f)*(.146*sin(f*.158+i*2.19)+.055*sin(f*.231+1.91*i))
            o.keyframe_insert('rotation_euler',index=1,frame=f)


def facades():
    i=0
    for j,(a,e,y) in enumerate(FRONTS):
        r.seed(SEED+38*j)
        b=Batch()
        top=PARAPETS[j]
        w,h=WIDTHS[j],HEIGHTS[j]
        plaster='lime'+str(j)
        b.box((a+e)*.5,(y+ROOM_DEPTH+Y1)*.5,(Z+top)*.5,e-a,Y1-y-ROOM_DEPTH,top-Z,plaster)
        # Fill between true apertures to avoid millimetre workarounds at grazing angles.
        def wall(lo,hi,bot,t):
            b.box((lo+hi)*.5,y+ROOM_DEPTH*.5,(bot+t)*.5,hi-lo,ROOM_DEPTH,t-bot,plaster)
        bot=2.135
        for k,z in enumerate(LEVELS[j]):
            wall(a,e,bot,z-h*.5)
            left=a
            for x in BAYS[j]:
                wall(left,x-w*.5,z-h*.5,z+h*.5)
                r.seed(SEED+192*i)
                apartment(b,x,y,z,w,h,i,j)
                left=x+w*.5
                i+=1
            wall(left,e,z-h*.5,z+h*.5)
            bot=z+h*.5
        wall(a,e,bot,top)
        r.seed(SEED+174*j)
        shop(b,a,e,y,j)
        b.finish('Maison %d'%j)


def paving_materials():
    for name,color in [('porphyry',(.17,.118,.095)),('quartz',(.244,.228,.214)),('basalt',(.094,.105,.135)),
                       ('calcite',(.17,.158,.125)),('seal',(.083,.087,.089)),('grit',(.083,.061,.039))]:
        paint(name,color,.349,.024,4.3,.0092)
        craft.wet(M[name],puddles=.269)
    paint('rubber',(.025,.029,.032),.39,.042,9,.0015)
    paint('puddle',(.036,.049,.057),.043,.47,1.3,.0029)
    paint('eddies',(.093,.12,.156),.081,.56)


def stone(b,x,y,z,w,d,thick,m,chipped=False):
    """A battered octagonal top chamfer, uneven in plan and pitched to drain."""
    p=[]; bevel=min(w,d)*u(.032,.054)
    for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        chip=.039 if i==1 and chipped else 0
        ax=(w*.5-u(.001,.004))*sx; ay=(d*.5-u(.001,.004))*sy
        dx=sx*u(.009,.018)+chip*sx; dy=sy*u(.009,.019)+chip*sy*.55
        pair=[(ax,ay-dy),(ax-dx,ay)]
        p.extend(reversed(pair) if i%2 else pair)
    roll=u(-.013,.013);pitch=u(-.017,.019)
    basepoints=[(x+a,y+c,z-thick) for a,c in p]
    rim=[(x+a,y+c,z-bevel+roll*a+pitch*c) for a,c in p]
    crown=[(x+a*(1-2*bevel/w),y+c*(1-2*bevel/d),z+roll*a+pitch*c) for a,c in p]
    b.rings([basepoints,rim,crown],m)


def pavement():
    b=Batch()
    for i in range(SETT_ROWS):
        y=NEAR_KERB+(FAR_KERB-NEAR_KERB)*(i+.5)/SETT_ROWS
        d=(FAR_KERB-NEAR_KERB)/SETT_ROWS
        x=X0
        for j in range(SETT_COLS+i%2):
            step=(X1-X0)/SETT_COLS
            x2=min(X1,X0+(j+1-(i%2)*.5)*step+u(-.022,.022))
            if j==SETT_COLS+i%2-1:x2=X1
            m=r.choices(['grant','porphyry','quartz','basalt','calcite','seal'],[7,3,1,5,4,3])[0]
            stone(b,(x+x2)/2,y,Z+u(-.004,.005),x2-x,d,.049,m,(i*SETT_COLS+j)%22==4)
            x=x2
    b.finish('Paves de la rue')
    b=Batch()
    for a,e in ((Y0,NEAR_KERB-.226),(FAR_KERB+.226,FRONTS[0][2])):
        rows=4 if a==Y0 else 3
        for i in range(rows):
            y=a+(i+.5)*(e-a)/rows
            x=X0
            for j in range(SLABS_PER_ROW+i%2):
                x2=X0+(j+1-(i%2)*.5)*(X1-X0)/SLABS_PER_ROW+u(-.031,.031)
                if j>=SLABS_PER_ROW-1+i%2:x2=X1
                stone(b,(x+x2)*.5,y,WALK+u(-.003,.003),x2-x,(e-a)/rows,.152,
                    r.choice(['calcite','quartz','grant','grant']),j in (4,11,15))
                x=x2
    for y in (NEAR_KERB-.113,FAR_KERB+.113):
        for k in range(KERBS_PER_ROW):
            w=(X1-X0)/KERBS_PER_ROW
            stone(b,X0+w*(k+.5),y,WALK+.001,w,.226,.153,'calcite' if k%4!=0 else 'quartz',k%5==2)
    b.finish('Trottoirs')
    b=Batch()
    b.box((X0+X1)*.5,(Y0+Y1)*.5,Z-.109,X1-X0,Y1-Y0,.18,'grit')
    for a,e in ((Y0,NEAR_KERB-.18),(FAR_KERB+.18,FRONTS[0][2])):
        b.box((X0+X1)*.5,(a+e)*.5,Z+.045,X1-X0,e-a,.126,'seal')
    for k in range(MOSS_CLUMPS):
        y=r.choice([NEAR_KERB-.226,FAR_KERB+.226,FAR_KERB+.226+(FRONTS[0][2]-FAR_KERB-.226)/3])
        x=u(X0+.22,X1-.22)
        for j in range(12):
            xx=x+u(-.164,.156)
            b.face([(xx-.018,y-.008,WALK-.002),(xx+.018,y-.006,WALK-.002),
                    (xx+.011,y+.006,WALK+u(.005,.026))],r.choice(['moss','grit','boxwood']))
    b.finish('Mortier')


def puddles():
    b=Batch()
    for k in range(PUDDLES):
        x=u(X0+.791,X1-.791)
        y=NEAR_KERB+u(.316,.749) if k%2 else FAR_KERB-u(.341,1.33)
        w=u(.374,.639); d=u(.124,.289)
        z=Z+.003+u(0,.002)
        pts=[]
        for i in range(48):
            a=i*tau/48; f=u(.75,1.17)
            pts.append((x+w*f*cos(a),y+d*f*sin(a),z))
        b.face(pts,'puddle')
        water_ring(x,y,z,k)
        for j in range(3):
            xx=x+u(-.241,.241);yy=y+u(-.051,.051)
            rad=u(.023,.119)
            b.pipe([(xx+rad*cos(tau*i/16),yy+rad*sin(tau*i/16),z+.0007) for i in range(16)],.0012,'eddies',3,True)
    b.finish('Flaques')
    b=Batch()
    for i in range(LEAVES):
        x=u(X0+.112,X1-.112)
        y=r.choice([u(NEAR_KERB+.08,NEAR_KERB+.51),u(FAR_KERB-.38,FAR_KERB-.078),
                    u(FAR_KERB+.104,FAR_KERB+.324),u(Y0+.166,NEAR_KERB-.131)])
        z=(Z if NEAR_KERB<y<FAR_KERB else WALK)+.004
        a=u(0,tau); w=u(.032,.068)
        m=r.choices(['flax','ochre','moss','sienna','cafe','linen'],[2,4,4,3,3,1])[0]
        points=[(x+cos(a)*w*s-sin(a)*w*t,y+sin(a)*w*s+cos(a)*w*t,z+h)
            for s,t,h in ((1,0,.003),(.46,.32,.007),(.33,.23,.01),(-.14,.45,.011),(-.7,.18,.009),(-.86,0,0),(-.51,-.22,.01),(-.11,-.44,.009),(.46,-.24,0))]
        b.face(points,m)
        b.rod((x-w*cos(a),y-w*sin(a),z+.003),(x+.84*w*cos(a),y+.84*w*sin(a),z+.007),.0016,'grit',3)
    b.finish('Feuilles')


def bollards():
    b=Batch()
    for i,row in enumerate(POSTS):
        for k,x in enumerate(row):
            y=FAR_KERB+.194+u(-.034,.034) if i else NEAR_KERB-.197+u(-.052,.052)
            top=WALK+u(.481,.64)
            b.turn(x,y,[(WALK-.012,.088),(WALK+.023,.088),(WALK+.081,.061),(top-.133,.042),
                (top-.115,.057),(top-.081,.041),(top-.051,.068),(top-.029,.066),(top,.026)],'iron',10)
            b.turn(x,y,[(top-.156,.051),(top-.127,.051)],'rust' if k%3 else 'flax',10)
    for x in [-.41,1.27,4.18,7.44]:
        b.box(x,FAR_KERB-.118,Z+.008,.498,.219,.022,'iron')
        for k in range(13):
            b.box(x-.22+.036*k,FAR_KERB-.118,Z+.022,.014,.203,.009,'coping')
    b.finish('Bouteroues et egouts')


def roadster_fittings(b,i,axle):
    """Braided cables, brake levers, bell, lamp bracket and the rack supports."""
    for s in (-1,1):
        a=Vector((.163,s*.269,1.031 if s<0 else 1.074))
        c=Vector((.245,s*.249,1.061 if s<0 else 1.082))
        b.rod(a,c,.021,'rubber')
        for k in range(3):
            b.rod(a.lerp(c,.1+.2*k),a.lerp(c,.16+.2*k),.023,'cafe',8)
        b.rod(c,c+Vector((.012,0,-.037)),.011,'tin')
        b.pipe([c,c+Vector((.012,0,-.037)),a+Vector((.005,0,-.063)),a+Vector((-.018,0,-.058))],.006,'nickel')
        b.pipe([c,(.292,s*.236,1.041),(.364,s*.184,.998),(.404,s*.104,.962),
             (.419,s*.078,.92),(.416,s*.039,.847),(.394,s*.029,.789)],.004,'iron',4)
        b.rod((.331,0,.858),(.419,0,.891),.014,'iron')
        b.rod((.525,s*.043,axle),(.455,s*.024,.665),.009,'coping',5)
        b.rod((-.524,s*.051,axle),(-.629,s*.079,.762),.008,'tin',4)
        b.rod((-.524,s*.051,axle),(-.396,s*.079,.762),.008,'tin',4)
        b.rod((-.383,s*.074,.766),(-.218,s*.019,.823),.009,'iron',4)
        for x0 in (-.523,.523):
            b.rod((x0,s*.058,axle),(x0,s*.076,axle),.019,'tin',6)
    b.turn(.305,-.119,[(1.04,.013),(1.082,.017),(1.099,.041),(1.119,.041),(1.133,.033),(1.143,.019)],'tin',10)
    b.rod((.306,-.143,1.097),(.273,-.192,1.114),.007,'iron')
    b.bead(.278,-.191,1.114,.012,.009,.011,'bronze',6)
    b.rod((.481,0,.891),(.49,0,.891),.054,'nickel',14)
    b.bead(.49,0,.891,.024,.044,.044,'mirror',10)
    b.box(-.776,0,.724,.041,.078,.056,'iron')
    b.bead(-.801,0,.724,.012,.031,.021,'poppy',6)
    b.rod((-.753,0,.768),(-.777,0,.724),.008,'tin')
    b.pipe([(-.14,-.045,.346),(-.293,-.03,.204),(-.377,-.056,.209),(-.481,-.082,.344)],.007,'rubber',4)
    b.pipe([(-.064,0,.311),(-.112,-.125,.168),(-.145,-.207,-.021)],.011,'tin',5)
    b.box(-.146,-.206,-.021,.046,.039,.014,'rubber')
    for k in range(6):
        a=k*tau/6
        b.rod((-.064,-.063,.316),(-.064+.098*cos(a),-.063,.316+.098*sin(a)),.008,'coping',5)
    if i==1:
        for h in (0,.18):
            b.box(-.556,0,.792+h,.31,.233,.017,'wood0')
        for s in (-1,1):
            b.box(-.558+.122*s,-.124,.887,.024,.019,.201,'wood0')
            b.rod((-.55+s*.103,-.133,.823),(-.55+s*.103,-.148,.823),.008,'nickel',6)
        for k in range(6):
            b.box(-.574+.019*sin(k*1.234),.014*cos(3*k),.986+k*.009,.234,.179,.011,'linen' if k%2 else 'flax',(0,0,sin(2.12*k)*.163))
        b.pipe([(-.564,-.126,.821),(-.564,-.126,1.042),(-.564,.126,1.042),(-.564,.126,.793)],.007,'cafe')
        # Leather pouch under the sprung saddle.
        b.box(-.292,0,.88,.091,.157,.082,'cafe')
        b.box(-.295,-.079,.881,.026,.016,.091,'bronze')
        b.rod((-.276,-.053,.878),(-.267,-.064,.941),.009,'iron')


def cycles():
    """Roadsters chained on the far pavement, alternating step-through and diamond frames."""
    for i,(x,y,rz) in enumerate(PARKED_BIKES):
        b=Batch()
        m=('wood0','bottle','petrol')[i]
        rad=(.331,.352,.34)[i]
        axle=rad+.018
        for side in [-1,1]:
            xx=.524*side
            def rim(d,a,offset=0): return (xx+d*cos(a),offset,axle+d*sin(a))
            b.pipe([rim(rad,tau*k/36) for k in range(36)],.022,'rubber',6,True)
            b.pipe([rim(rad-.024,tau*k/32) for k in range(32)],.012,'tin',5,True)
            b.pipe([rim(rad+.054,k*pi/18) for k in range(-1,17)],.017,m,6)
            for j in range(24):
                b.rod(rim(.018,tau*(j+2)/24,-.037 if j%2 else .037),rim(rad-.023,tau*j/24),.0014,'nickel',3)
            b.rod((xx,-.066,axle),(xx,.066,axle),.024,'iron')
        seat=(-.228,0,.827);neck=(.328,0,.843);fork=(.38,0,.704)
        pedal=(-.064,0,.316);rear=(-.524,0,axle)
        for p,q in [(pedal,rear),(rear,seat),(seat,pedal),(pedal,fork),(fork,neck),
                (seat if i!=1 else (-.143,0,.559),neck),(fork,(.524,0,axle))]:
            b.rod(p,q,.017,m)
        b.rod(seat,(-.249,0,.938),.013,'tin')
        b.bead(-.236,0,.943,.138,.077,.036,'cafe')
        b.pipe([neck,(.299,0,.933),(.279,0,1.028),(.323,0,1.073)],.014,'tin')
        b.pipe([(.145,-.262,1.026),(.276,-.227,1.064),(.325,0,1.071),(.262,.244,1.088),(.156,.277,1.073)],.014,'nickel')
        for s in (-1,1):
            b.rod((.141,s*.27,1.052),(.23,s*.25,1.063),.02,'rubber')
        b.rod((.37,0,.891),(.487,0,.891),.059,'coping',10,.051)
        b.rod((.487,0,.891),(.5,0,.891),.042,'ceramic')
        b.pipe([(-.064+.103*cos(tau*k/16),-.058,.316+.103*sin(tau*k/16)) for k in range(16)],.009,'tin',5,True)
        for side in [-1,1]:
            b.rod((-.064,-.061,.316+side*.101),(-.524,-.061,axle+side*.033),.008,'iron',4)
            b.rod((-.064,side*.06,.316),(-.064+.147*side,.097*side,.316+.079*side),.009,'tin')
            b.box(-.064+.147*side,.111*side,.316+.079*side,.079,.097,.021,'rubber')
        roadster_fittings(b,i,axle)
        b.box(-.571,0,.768,.363,.18,.031,'iron')
        b.rod((-.681,0,.768),rear,.009,'tin')
        if i==1:
            b.box(-.55,0,.88,.281,.213,.206,'cafe')
            for k in range(4):b.box(-.55,-.108,.828+.041*k,.283,.022,.026,'flax')
        o=b.finish('Velocipede %d'%i); o.location=(x,y,WALK)
        o.rotation_euler=(-.089-.012*i,0,rz)


def roadway():
    paving_materials()
    pavement()
    puddles()
    bollards()
    cycles()


def guttering():
    for j,(a,e,y) in enumerate(FRONTS):
        b=Batch(); w=e-a; x=(e+a)*.5
        top=PARAPETS[j]
        for t,d,h,m in [(top-.283,.127,.126,'ashlar'),(top-.194,.241,.056,'chalk'),
                      (top-.12,.177,.12,'lime'+str(j)),(top-.034,.248,.081,'coping')]:
            b.box(x,y-d*.37,t,w-.009,d,h,m)
        # Drip edges and standing seam zinc cap on each parapet.
        b.box(x,(y+Y1)*.5,top+.037,w-.023,Y1-y,.114,'slate')
        b.box(x,y-.13,top+.087,w-.027,.327,.061,'coping')
        b.rod((a+.021,y-.304,top-.039),(e-.021,y-.304,top-.039),.071,'tin',12)
        for xx in range(14):
            px=a+.104+(w-.208)*xx/13
            b.box(px,(y+Y1-.45)*.5,top+.097,.012,Y1-y+.441,.036,'tin')
        for zz in (2.234,4.536):
            b.box(x,y-.034,zz,w-.003,.142,.083,'ashlar')
            b.box(x,y-.102,zz+.063,w-.009,.161,.035,'coping',(.087,0,0))
        for k,px in enumerate(DRAIN_X[j]):
            py=y-.177
            dent=j==1 and k==1
            m='coping' if k%2 else 'tin'
            radius=.057 if j==1 else .049
            low=[(px,py-.25,WALK+.059),(px,py-.23,WALK+.068),(px,py-.155,WALK+.157),
                (px,py-.155,2.148),(px,py-.143,2.239),(px,py-.021,2.353),(px,py,2.46)]
            high=[(px,py,top-.501),(px,y-.304,top-.286),(px,y-.304,top-.063)]
            if dent:
                b.pipe(low+[(px,py,2.57)],radius,m,10)
                b.pipe([(px,py,2.702)]+high,radius,m,10)
            else:
                b.pipe(low+high,radius,m,10)
            for l in range(7):
                z=.141+l*(top-.631)/7
                dy=py-.155 if z<2.26 else py
                b.turn(px,dy,[(z-.058,radius),(z-.047,radius+.011),(z+.025,radius+.009),(z+.034,radius)],'rust' if k==1 and l==3 else m,10)
                b.turn(px,dy,[(z+.067,radius+.007),(z+.103,radius+.007)],'iron',10)
                b.box(px,y-.074,z+.08,.071,.182,.025,'iron')
                b.rod((px-.077,dy,z+.08),(px+.077,dy,z+.08),.009,'rust',6)
            if dent:
                # Inward fold in the soft zinc outlet and a repair sleeve with a dark stain.
                links=[]
                for pz,offset in ((2.542,0),(2.59,.018),(2.624,.031),(2.669,.006),(2.697,-.013),(2.724,0)):
                    links.append([(px+.063*cos(tau*f/16),py+.063*sin(tau*f/16)+offset*(1 if f>9 else 0),pz) for f in range(16)])
                b.rings(links,'tin')
                b.box(px-.034,py-.062,2.64,.041,.024,.014,'rust',(.034,.436,0))
            b.turn(px,y-.304,[(top-.209,.069),(top-.113,.099),(top-.087,.079)],m,12)
        b.finish('Zinguerie %d'%j)


def phone_lines():
    """Two overhead wires sag between the brackets. Other runs follow string courses."""
    b=Batch()
    for i,(x1,x2,y,z1,z2) in enumerate(WIRE_ROUTES):
        sag=(.202 if i==6 else .136 if i==7 else u(.052,.157))
        def P(t):
            return Vector((x1+(x2-x1)*t,y-.067*sin(pi*t),z1*(1-t)+z2*t-4*t*(1-t)*sag))
        path=[P(k/28) for k in range(29)]
        if i in REPAIRS:
            n=int(REPAIRS[i]*28)
            s=path[n]
            path[n:n+1]=[s+Vector(a) for a in ((-.069,.012,0),(-.037,0,.061),(.013,-.041,-.026),(.049,0,.029),(.078,0,.009))]
            b.rod(path[n],path[n+1],.013,'rust',6)
            b.rod(path[n+1],path[n+2],.015,'rubber',6)
            b.rod(path[n+2],path[n+3],.014,'flax',6)
        b.pipe(path,.0082 if i!=7 else .0048,'rubber',5)
        for t in (0,1):
            x,yy,z=P(t)
            dep=next((front for a,e,front in FRONTS if a<x<=e),base.HOUSE_Y)
            b.box(x,dep-.018,z-.024,.079,.047,.194,'iron')
            b.rod((x,dep,z-.083),(x,yy,z-.083),.018,'iron')
            b.turn(x,yy,[(z-.084,.017),(z-.04,.021),(z-.027,.037),(z-.014,.036),(z,.021),(z+.011,.033),(z+.027,.036),(z+.036,.019)],'ceramic' if i%3 else 'sage',8)
            if dep-yy>.427:
                b.rod((x,dep,z-.432),(x,yy+.091,z-.081),.015,'coping')
        if i in (1,2,4):
            x,yy,z=P(.892)
            b.box(x,yy+.037,z-.078,.139,.097,.189,'iron')
            b.box(x,yy-.017,z-.092,.104,.024,.137,'slate')
            for t in (-.03,0,.03):
                b.box(x,yy-.032,z-.091+t,.073,.012,.009,'charcoal')
            b.pipe([(x-.026,yy,z-.153),(x-.043,yy-.014,z-.242),(x-.105,yy-.043,z-.27),(x-.131,yy,z-.257),(x-.203,yy,z+.02)],.009,'rubber')
    b.finish('Telephone')


def water_damage():
    """Local losses of lime render, water fans on plaster, broken runs of soot."""
    b=Batch()
    for j,x,z,w,h in BARE:
        y=FRONTS[j][2]-.003
        outline=[]
        for k in range(85):
            a=tau*k/85
            mult=.737+.142*cos(3*a+x)+.072*sin(8*a+z)+.055*sin(13*a-x)+u(-.055,.056)
            outline.append((w*mult*cos(a),h*mult*sin(a)))
        for n,(f,m) in enumerate(((1.081,'ashlar'),(1.0,'burnt'),(.96,'terracotta'))):
            b.face([(x+dx*f,y-.002*n,z+dz*f) for dx,dz in outline],m)
        for k in range(-3,4):
            length=.515*w*sqrt(1-.09*k*k)
            b.box(x,y-.007,z+.178*h*k,length*2,.003,.007,'lime1')
            b.box(x+w*(.25 if k%2 else -.24),y-.007,z+h*.178*(k+.5),.007,.003,h*.176,'lime1')
        for k in range(5):
            s=1 if k%2==1 else -1
            px=x+s*w*.78; pz=z+u(-h,h)
            for l in range(3):
                dx=s*u(.012,.06);dz=u(-.027,.026)
                b.face([(px,y,pz),(px+dx,y,pz+dz),(px,y,pz+.007)],'burnt')
                px+=dx;pz+=dz
    b.finish('Exposed brick')
    for name,c,alpha in [('wash',(.057,.043,.027),.205),('damp',(.062,.079,.058),.302),('soot',(.03,.034,.032),.139)]:
        paint(name,c,.684,0,3,.007).inputs['Alpha'].default_value=alpha
    b=Batch()
    for k in range(SOOT_FANS):
        j=k%3
        a,e,y=FRONTS[j]
        x=DRAIN_X[j][k%len(DRAIN_X[j])] if k<9 else u(a+.271,e-.271)
        z=(2.26,4.514,6.994,4.585,2.24)[k%5]
        for l in range(7):
            w=u(.036,.226);h=u(.15,.673)
            v=y-.0009-.00024*l
            b.face([(x-.026,v,z),(x+.028,v,z),(min(e-.006,x+w),v,z+h*.843),(x,v,z+h),
                    (max(a+.008,x-w*.81),v,z+h*.74)],'soot')
    b.finish('Soot')
    b=Batch()
    for k in range(SILL_STAINS):
        j=k%3; bay=BAYS[j][(k//3)%len(BAYS[j])]
        x=bay+(-1 if (k//3)%2 else 1)*(.5*WIDTHS[j]+.052)
        y=FRONTS[j][2]; z=LEVELS[j][(k//9)%len(LEVELS[j])]-.5*HEIGHTS[j]-.061
        for n in range(10):
            w=u(.006,.061); h=u(.118,.369)
            xx=x+u(-.074,.074); v=y-.001-.00017*n
            b.face([(xx-.5*w,v,z),(xx+.007,v,z-h),(xx+.5*w,v,z)],'wash' if n%3 else 'damp')
    b.finish('Water stains')

# Old paint wears through to a ground of another colour. Rust pools beneath the coping joints.
def patina(key,base_color,top_color,scale,cut=.57,skew=(1,1,1),gloss=.22):
    mat=M[key];nt=mat.node_tree;ps=craft.principled(mat)
    pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    world=nt.nodes.new('ShaderNodeVectorMath')
    world.operation='MULTIPLY';world.inputs[1].default_value=skew
    nt.links.new(pos,world.inputs[0])
    coarse=craft._noise(nt,scale,4,coords=world.outputs[0],rough=.697).outputs[0]
    chips=craft._noise(nt,scale*11,3,coords=pos,rough=.571).outputs[0]
    def mathop(op,a,b):return craft._math(nt,op,a,b)
    mask=mathop('ADD',mathop('MULTIPLY',coarse,.733),mathop('MULTIPLY',chips,.267))
    old=craft._math(nt,'MULTIPLY',mathop('SUBTRACT',mask,cut),26.,clamp=True)
    color=craft._source(nt,ps.inputs['Base Color'])
    color=craft._mix_color(nt,craft._math(nt,'MULTIPLY',mathop('SUBTRACT',coarse,.411),1.25,clamp=True),color,base_color)
    stain=craft._mix_color(nt,mathop('MULTIPLY',chips,.612),base_color,top_color)
    nt.links.new(craft._mix_color(nt,old,color,stain),ps.inputs['Base Color'])
    ps.inputs['Coat Weight'].default_value=gloss
    ps.inputs['Coat Roughness'].default_value=.095
    r0=craft._source(nt,ps.inputs['Roughness'],'VALUE')
    nt.links.new(mathop('ADD',r0,mathop('MULTIPLY',old,.247)),ps.inputs['Roughness'])
    if ps.inputs['Normal'].is_linked:
        rough=ps.inputs['Normal'].links[0].from_node
        if rough.type=='BUMP':
            f=craft._source(nt,rough.inputs['Height'],'VALUE')
            nt.links.new(mathop('ADD',f,mathop('MULTIPLY',old,.422)),rough.inputs['Height'])
            nt.links.new(rough.outputs[0],ps.inputs['Coat Normal'])


def wet_finishes():
    patina('iron',(.068,.036,.019),(.168,.057,.026),21,.604,(2.1,1,.62),.625)
    patina('coping',(.028,.044,.046),(.119,.168,.143),13,.59,(1.6,1,.83),.733)
    patina('bronze',(.023,.062,.043),(.117,.188,.111),18,.538,(1,1,1),.43)
    patina('tin',(.103,.126,.115),(.135,.06,.03),6,.553,(2,1,.59),.528)
    for name in ('wood0','wood1','wood2','denim','bottle','sage'):
        patina(name,(.082,.052,.026),(.332,.211,.103),4.83,.591,(.77,1,4.25),.135)
    for name in ('flax','cabernet'):
        patina(name,(.082,.068,.036),(.268,.17,.141),6.14,.594,(2,.87,.71),.036)
    for name in ('chalk','ashlar','lime1','lime2'):
        patina(name,(.127,.118,.096),(.231,.176,.113),2.21,.6,(3.71,1,.705),.012)
    patina('letter',(.135,.078,.038),(.34,.197,.088),7.6,.543,(1,1,2.54),.245)
    dew=craft.principled(M['water'])
    dew.inputs['Base Color'].default_value=(.962,.989,1.,1)
    dew.inputs['Metallic'].default_value=0.
    dew.inputs['IOR'].default_value=1.336
    dew.inputs['Transmission Weight'].default_value=.823
    dew.inputs['Roughness'].default_value=.087
    for key in ('wood1','wood2','iron','coping','glaze'):
        ps=craft.principled(M[key])
        ps.inputs['Coat IOR'].default_value=1.338


def brocade(key):
    """A subdued jacquard repeat in UV space follows the folds of the curtain."""
    nt=M[key].node_tree;ps=craft.principled(M[key])
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['UV']
    split=nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(uv,split.inputs[0])
    def op(name,a,b=0):return craft._math(nt,name,a,b)
    x,z=split.outputs[0],split.outputs[1]
    a=op('SINE',op('MULTIPLY',x,6*pi))
    b=op('SINE',op('MULTIPLY',z,21*pi))
    lattice=op('POWER',op('ABSOLUTE',op('MULTIPLY',a,b)),2.535)
    band=op('ABSOLUTE',op('SUBTRACT',x,.939))
    line=op('MAXIMUM',op('LESS_THAN',band,.019),op('GREATER_THAN',x,.99))
    woven=op('MAXIMUM',line,lattice)
    facing=nt.nodes.new('ShaderNodeLayerWeight').outputs['Facing']
    dim=op('ADD',op('MULTIPLY',facing,.405),op('MULTIPLY',woven,.44))
    base=ps.inputs['Emission Color'].default_value[:3]
    c=craft._mix_color(nt,dim,base,tuple(v*.094 for v in base))
    nt.links.new(c,ps.inputs['Emission Color'])
    tint=craft._mix_color(nt,dim,tuple(v*.411 for v in base),tuple(v*.041 for v in base))
    nt.links.new(tint,ps.inputs['Base Color'])
    ps.inputs['Sheen Weight'].default_value=.268
    ps.inputs['Sheen Roughness'].default_value=.54


def shutter_ironwork(b,side,w,h,l):
    for s in (-1,1):
        for i in range(3):
            x=w*(i-1)*.363
            z=(h*.5-.105)*s
            b.rod((x,-.033,z),(x,-.048,z),.011,'rust' if (i+s+l)%3==0 else 'bronze',6)
        px=-side*(w*.5-.009)
        b.box(px,-.022,z-.013*s,.049,.053,.088,'iron')
        b.rod((px,-.037,z-.064),(px,-.037,z+.064),.014,'coping',8)
        b.bead(px,-.037,z+.069,.018,.018,.012,'tin',6)
    for k in range(4):
        b.rod((side*.427*w,-.029,.016-.097*k),(side*.427*w,-.039,.016-.097*k),.009,'iron',6)
    b.box(side*.422*w,-.032,-.119,.037,.012,.324,'coping')
    b.rod((side*.422*w,-.049,-.101),(side*.422*w,-.081,-.101),.008,'bronze',7)
    b.pipe([(side*.422*w+.025*cos(k*tau/14),-.072,-.13+.035*sin(k*tau/14)) for k in range(14)],.0058,'iron',5,True)
    rng=random.Random(SEED+l)
    for i in range(29):
        x=w*.496*rng.choice([-1,1]);z=rng.uniform(-.46*h,.46*h)
        end=z+rng.uniform(.01,.089)
        b.face([(x,-.024,z),(x-.035*x,-.025,z+.008),(x-.026*x,-.024,end),(x,-.024,end)],rng.choice(['ashlar','cafe','ochre']))
    if l in (6,9):
        k=3+l%5
        bot=(k-11)*(h-.21)/23
        b.box(w*.152,.017,bot-.014,w*.513,.021,.049,'bottle' if l==6 else 'sage',(-.331,.243,0))
        for j in range(6):
            xx=rng.uniform(-.068,-.033)
            b.face([(xx,0,bot+.005),(xx-.062,.002,bot+rng.uniform(-.034,.028)),(xx,.009,bot+.018)],'cafe')


def gust_leaves():
    """A little debris snagged on the rail comes loose and flutters towards the kerb."""
    y0=FRONTS[1][2]-.433
    for i,(f0,xx,zz,size) in enumerate(FALLING_LEAVES):
        b=Batch()
        color=('ochre','moss','old rose')[i]
        leaf(b,(0,0,0),(-.211,.042,-1),size,.296*size,color,.439,True)
        b.rod((0,0,0),(.007,.021,.012),.0019,'cafe',4)
        ob=b.finish('Detached leaf %d'%i)
        # Inertia on release, then a low terminal velocity and side-to-side lift.
        for k in range(0,106,2):
            t=k/base.FPS
            dist=t-(1-math.exp(-8*t))*.125
            fade=1-math.exp(-3*t)
            droop=1.096*dist+.046*fade*sin(8.82*t+1.74*i)
            axx=.395*dist+.118*sin(6*t+i*2)*fade
            ay=-.283*dist-.129*fade*(1+.483*sin(5.61*t))
            level=zz-droop
            if level<Z+.034:break
            ob.location=(xx+axx,y0-.026+ay,level)
            ob.rotation_euler=(.378*sin(8*t+i),.32+.847*sin(6.718*t+i*1.795),t*4.33)
            ob.keyframe_insert('location',frame=f0+k)
            ob.keyframe_insert('rotation_euler',frame=f0+k)
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:kp.interpolation='LINEAR'


def water_ring(x,y,z,k):
    b=Batch()
    b.pipe([(.123*cos(tau*j/24),.123*sin(tau*j/24),0) for j in range(24)],.0022,'eddies',4,True)
    o=b.finish('Ondes %02d'%k)
    o.location=(x,y,z+.001)
    period=11+(k*7)%13;offset=-(k*13)%period-period
    for phase,size,raised in ((0,.016,.5),(.216,.39,1.21),(.92,1,.098),(1,1,.006)):
        o.scale=(size,size,raised)
        o.keyframe_insert('scale',frame=offset+period*phase)
    for fc in o.animation_data.action.fcurves:
        for p in fc.keyframe_points:p.interpolation='LINEAR'
        fc.modifiers.new('CYCLES')


def retainer(pt,a0):
    """Wet seams, struck rings and a small mended fastening on the collar."""
    b=Batch()
    rng=random.Random(SEED+443)
    for i in range(RIBS):
        a=a0+i*tau/RIBS
        d=a+tau/RIBS
        def between(t,r,h):return Vector(pt(a,r,h)).lerp(Vector(pt(d,r,h)),t)
        # Rolled edges on the six zinc triangles, slight tarnish and rain stipple.
        for rad,h,metal in ((.169,.223,'coping'),(.114,.263,'iron'),(.084,.297,'bronze')):
            b.rod(between(0,rad,h),between(1,rad,h),.0024,metal,6)
        for k in range(4):
            t=(k+.5)*.25
            b.pipe([between(t+.097*cos(j*pi/9),.199,.191-.012*sin(j*pi/9)) for j in range(10)],.0029,'coping',5)
        for k in range(17):
            t=rng.uniform(.048,.951)
            f=rng.uniform(.002,.971)
            p=between(t,.162-.089*f,.228+.068*f)
            w=rng.uniform(.0016,.0041)
            b.bead(*p,w,w,w*.709,'water',5)
        # Folded seam over the rain lip and a fastening with a small round head.
        b.rod(pt(a,.201,.21),pt(a,.084,.294),.0027,'tin' if i==3 else 'iron',6)
        for r0,z0 in ((.191,.218),(.113,.271)):
            b.bead(*pt(a,r0,z0),.0046,.0046,.0046,'bronze',6)
        # Slim flutes and shadow cuts in the lower collar.
        b.rod(between(.08,.121,-.23),between(.92,.121,-.23),.004,'iron',6)
        for k in range(3):
            b.bead(*between((k+1)/4,.147,-.222),.004,.004,.005,'coping',6)
    for i in range(22):
        a0=i*tau/22
        b.pipe([pt(a0+.047*sin(t*pi/6),.047+.011*sin(t*pi/6),-.467-.041*t/6) for t in range(7)],.0034,'iron',5)
    for i in range(14):
        a=i*tau/14
        for k in range(3):
            h=rng.uniform(-1.161,-.597)
            w=.044+(-.59-h)*.012
            b.bead(*pt(a,w+.006,h),.0023,.0023,rng.uniform(.003,.016),'water',5)
    # Exposed hex heads over the split iron ring.
    for i in range(6):
        a=i*tau/6+.13
        b.rod(pt(a,.047,-.646),pt(a,.057,-.646),.007,'bronze',6)
        b.rod(pt(a,.055,-.646),pt(a,.063,-.646),.0047,'tin',6)
    for h,rad in ((-.646,.052),(-.656,.051),(-.636,.05)):
        b.turn(LX,LY,[(LZ+h-.004,rad-.002),(LZ+h,rad+.002),(LZ+h+.004,rad-.002)],'iron',32)
    b.finish('Seams and ferrules')


def wet_ledge(x1,x2,y,z,count,key):
    b=Batch(); rng=random.Random(SEED+key*43)
    for k in range(count):
        x=rng.uniform(x1,x2)
        w=rng.uniform(.0019,.0067)
        b.bead(x,y,z,w,w,w*rng.uniform(.91,1.858),'water',5)
    o=b.finish('Eau de pluie %d'%key)
    o.visible_shadow=False


def wet_edges():
    # Droplets hanging from the sills and freely rolling into the two low wire loops.
    wet_ledge(3.62,4.974,FRONTS[1][2]-.552,LEVELS[1][0]-HEIGHTS[1]*.5-.029,LEDGE_DROPS[0],1)
    wet_ledge(3.434,5.18,FRONTS[1][2]-.338,2.182,LEDGE_DROPS[1],2)
    wet_ledge(5.416,6.734,FRONTS[2][2]-.337,2.181,LEDGE_DROPS[2],3)
    wet_ledge(5.548,6.827,FRONTS[2][2]-.236,LEVELS[2][0]-HEIGHTS[2]*.5-.028,LEDGE_DROPS[3],4)
    rng=random.Random(SEED+761)
    for i in (6,7):
        x1,x2,y,z1,z2=WIRE_ROUTES[i]
        sag=.202 if i==6 else .136
        def wire(t):
            return Vector((x1+(x2-x1)*t,y-.067*sin(pi*t),z1*(1-t)+z2*t-4*t*(1-t)*sag))
        b=Batch()
        for k in range(28):
            t=rng.uniform(.206,.817)
            p=wire(t)
            p.z-=.008
            w=rng.uniform(.0023,.0056)
            b.bead(*p,w,w,w*1.463,'stream',5)
        b.finish('Fil humide %d'%i)
        for k in range(WIRE_DROPS):
            t=rng.uniform(.235,.735)
            d=Batch()
            d.turn(0,0,[(-.012,.001),(-.01,.006),(-.004,.006),(.004,.002)],'stream',7)
            o=d.finish('Filet')
            o.visible_shadow=False
            start=rng.uniform(-42,0)
            for f,h,s,l in ((0,0,.24,.3),(21,.001,.89,1.),(24,.007,.93,1.72),
                  (27,.102,.893,2.945),(30,.366,.86,3.86),(34,.95,.661,4.862),
                  (39,1.919,.371,4.662),(43,2.988,0,0)):
                o.location=wire(t+min(1,f/21)*.025)+Vector((.093*h,0,-h-.007))
                o.scale=(s,s,l)
                o.keyframe_insert('location',frame=f+start)
                o.keyframe_insert('scale',frame=f+start)
            for fc in o.animation_data.action.fcurves:
                for p in fc.keyframe_points:p.interpolation='LINEAR'
                fc.modifiers.new('CYCLES')


def through_points(path,divisions=4):
    """Catmull-Rom interpolation for rolled iron bends."""
    pts=list(map(Vector,path))
    pts=[pts[0]]+pts+[pts[-1]]
    curve=[]
    for a,b,c,d in zip(pts,pts[1:],pts[2:],pts[3:]):
        for k in range(divisions):
            t=k/divisions
            curve.append((2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t)*.5)
    return curve+[pts[-1]]


def service_door():
    b=Batch()
    x,y=LX,LY
    for i in range(6):
        a=tau*i/6+.148
        xx=x+.15*cos(a);yy=y+.15*sin(a)
        b.turn(xx,yy,[(WALK+.028,.022),(WALK+.036,.022)],'tin',12)
        b.turn(xx,yy,[(WALK+.036,.017),(WALK+.052,.017)],'iron',6)
        b.turn(xx,yy,[(WALK+.051,.011),(WALK+.059,.011)],'rust' if i==3 else 'bronze',8)
    for h,rad in ((.065,.143),(.097,.141),(.156,.127),(.516,.102),(.564,.097)):
        b.turn(x,y,[(WALK+h-.011,rad-.008),(WALK+h-.002,rad),(WALK+h+.007,rad-.004)],'coping',32)
    b.box(x,y-.121,WALK+.347,.142,.022,.263,'iron',(-.091,0,0))
    b.box(x,y-.134,WALK+.347,.125,.016,.243,'coping',(-.091,0,0))
    for s in (-1,1):
        for t in (-1,1):
            h=WALK+.347+t*.097
            b.rod((x+s*.049,y-.147+.009*t,h),(x+s*.049,y-.118+.009*t,h),.009,'bronze',6)
    for k in range(4):
        b.box(x,y-.145,WALK+.316+.023*k,.075,.011,.007,'charcoal',(-.104,0,0))
    b.finish('Regard et scellement')


def hanging_fern():
    """An indoor hanging fern beyond the left balcony, silhouetted against the lit room."""
    b=Batch()
    rng=random.Random(SEED+5863)
    for i in range(3):
        a=tau*i/3
        b.rod((0,0,0),(.083*cos(a),.083*sin(a),-.353),.003,'cafe',4)
    b.turn(0,0,[(-.446,.041),(-.425,.062),(-.371,.084),(-.352,.085)],'terracotta',12)
    for k in range(4):
        b.turn(0,0,[(-.42+k*.019,.069+.006*k),(-.412+k*.019,.073+.006*k)],'cafe' if k!=2 else 'ochre',12)
    b.bead(0,0,-.457,.013,.012,.023,'cafe',6)
    for k in range(11):
        a=tau*k/11
        radius=rng.uniform(.093,.169)
        arch=rng.uniform(.128,.22)
        extension=rng.uniform(-.059,.171)
        def P(t):
            dist=radius*(1-(1-t)**2)
            return Vector((dist*cos(a),dist*sin(a),-.361+arch*sin(t*pi)-extension*t))
        b.pipe([P(j/10) for j in range(11)],.0029,'bottle',4)
        for j in range(8):
            t=.24+j*.096
            for side in (-1,1):
                v=Vector((-sin(a)*side,cos(a)*side,.294-.64*t))*.047*(1.14-.66*t)
                leafpoint=P(t)+v
                b.face([P(t-.035),leafpoint,leafpoint+Vector((0,0,.011)),P(t+.05)],'bottle' if (k+j)%4 else 'moss')
    o=b.finish('Fougere')
    o.location=(4.278,FRONTS[1][2]+.391,LEVELS[1][0]+HEIGHTS[1]*.5)
    for f in range(-6,136,6):
        o.rotation_euler.y=.062*sin(.119*f+.36)+.043*sin(.19*f)*wind(f)
        o.keyframe_insert('rotation_euler',index=1,frame=f)


def spine_labels():
    b=Batch()
    # Brass clips and irregularly spaced ivory price tabs at the ends of the shelves.
    y=FRONTS[2][2]-.006
    for i,(x,z) in enumerate(((5.517,.767),(5.832,.767),(6.074,.353),(6.32,1.182),(5.604,1.182))):
        b.box(x,y,z,.106,.019,.044,'bronze')
        b.box(x,y-.011,z,.086,.009,.031,'linen')
        for j in range(3):
            b.box(x-.024+j*.023,y-.018,z,.013,.003,.009,'cafe',(0,.176*j,0))
    b.finish('Prix des livres')



def leaded_lights():
    """The florist's two Art Nouveau sunbursts. Old rippled glass, a broken
    segment replaced with plain honey and one soldered diagonal repair."""
    rng=random.Random(SEED+91)
    for k,c,a in [('amber light',(.89,.43,.103),.86),('jade light',(.148,.493,.38),.64),
                  ('ruby light',(.79,.104,.046),.62),('lemon light',(.974,.724,.32),1.05),
                  ('peach light',(.76,.325,.215),.67)]:
        p=paint(k,c,.192,.08,16,.002,a)
        nt=M[k].node_tree
        pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
        skew=nt.nodes.new('ShaderNodeVectorMath')
        skew.operation='MULTIPLY'
        skew.inputs[1].default_value=(3,1,.71)
        nt.links.new(pos,skew.inputs[0])
        n=craft._noise(nt,14.,4,coords=skew.outputs[0]).outputs[0]
        col=craft._mix_color(nt,n,tuple(x*.13 for x in c),c)
        nt.links.new(col,p.inputs['Emission Color'])
        p.inputs['Base Color'].default_value=tuple(x*.26 for x in c)+(1.,)
    b=Batch()
    y=FRONTS[1][2]-.154
    a,e=FRONTS[1][0]+1.127,FRONTS[1][1]-.148
    for j in range(2):
        x=a+(.25+.5*j)*(e-a)
        def sector(angle,r,d=0):
            return (x+1.22*r*cos(angle),y+d,1.33+r*sin(angle))
        seq=('jade light','amber light','lemon light','ruby light',
             'peach light','lemon light','amber light','jade light')
        for l in range(8):
            r0=l*pi/8
            for inner,outer,code in ((.149,.284,seq[l]),(.284,.331,seq[(l+3*j+2)%8])):
                t=[r0+p*pi/48 for p in range(7)]
                b.face([sector(g,inner) for g in t]+[sector(g,outer) for g in reversed(t)],code)
            b.pipe([sector(r0+p*pi/48,.284,-.006) for p in range(7)],.0045,'iron',5)
            if (j,l) in [(1,6),(0,1)]:
                b.pipe([sector(r0+p*pi/32,s,-.009) for p,s in enumerate((.22,.238,.196,.203,.178))],.006,'coping',5)
        for k in (0,2,5,7):
            mid=(k+.5)*pi/8
            pts=[sector(mid+q,r,-.005) for q,r in ((0,.169),(.104,.235),(0,.276),(-.104,.235))]
            b.face(pts,'ruby light' if k in (2,5) else 'amber light')
            b.pipe(pts,.0047,'iron',5,True)
        b.face([sector(p*pi/24,.15) for p in range(25)],'lemon light')
        b.pipe([sector(p*pi/24,.109,-.014) for p in range(25)],.005,'bronze',5)
    o=b.finish('Verre americain')
    o.visible_shadow=False

    # Tall flowering branches from the prepared bunches, reaching up into
    # the otherwise bare strip below the two fans.
    b=Batch()
    for j,(xx,yy,z) in enumerate(((4.106,.207,.733),(4.477,.064,.566),(4.69,.22,.75))):
        v=Vector((xx,FRONTS[1][2]+yy,z))
        for k in range(4):
            tip=v+Vector((rng.uniform(-.217,.189),rng.uniform(-.072,.055),rng.uniform(1.041,1.302)-z))
            mid=v.lerp(tip,.61)+Vector((-.025,.019,.023))
            b.pipe([v,mid,tip],.0053,'bottle',5)
            for step in (.5,.73,.9):
                u1=v.lerp(tip,step)
                leaf(b,u1,((-1)**(j+k+int(step*10)),.41,1),.105,.017,'sage')
            shade=('daisy','old rose','flax')[j]
            floret(b,tip,.054 if j else .042,shade,rng)
            b.bead(*tip,.014,.012,.017,'ochre',5)
    b.finish('Branches de cognassier')


def bistro_blind(x,y,z,w,h):
    """Half-height shirred voile hung inside the draughty upstairs casement.
    A narrow band and small scallops run across the two gathered panels."""
    for j in range(2):
        b=Batch()
        dep=y+.351
        top=z+.063 if j==0 else z+.04
        xx=x+(-.248 if not j else .249)*w
        b.rod((xx-w*.251,dep,top),(xx+w*.251,dep,top-.011),.009,'bronze',6)
        bottom=z-h*.47
        b.finish('Tringle de la chambre')
        b=Batch()
        v=[];f=[];weights=[]
        for n,t in enumerate([0,.036,.051,.105,.134,.154,.24,.41,.58,.8,1.]):
            for k in range(42):
                s=k/41
                pleat=s*35.73+1.96*j+.34*sin(t*5+k*.31)
                fold=sin(pleat)
                v.append((xx+(.481+.055*t)*w*(s-.5)+.004*cos(pleat),
                          dep+.019*fold-.029*t*t,
                          top+(bottom-top)*t-.011*s+.024*abs(sin(5*pi*s))*t**4))
                weights.append((s,t))
                if n and k:
                    l=len(v)-1
                    f.append((l-43,l-42,l,l-1))
        b.add(v,f,'lamplit muslin',True)
        o=b.finish('Brise bise %d'%j)
        uv=o.data.uv_layers.new(name=PREFIX+'Muslin')
        for loop in o.data.loops:uv.data[loop.index].uv=weights[loop.vertex_index]
        o.shape_key_add(name='Straight')
        o.data.shape_keys.name=PREFIX+'Muslin fall %d'%j
        for k in range(2):
            key=o.shape_key_add(name='Air %d'%k)
            for pt,(s,t) in zip(key.data,weights):
                q=sin(7*s+2*t+j+pi*k)
                pt.co.x+=t*(.028*q+.09*(-1 if k else 1))
                pt.co.y+=.043*t*q
                pt.co.z+=t*t*(.039+.029*q)
            for a in range(-7,140,4):
                key.value=max(0,.18+(.41+.33*wind(a))*cos(.16*a+1.79*j+pi*k))
                key.keyframe_insert('value',frame=a)
        o.data.shape_keys.animation_data.action.name=PREFIX+'Half curtains %d'%j


def bistro_light():
    c=(.84,.638,.42)
    p=paint('lamplit muslin',c,.755,glow=1.28)
    nt=M['lamplit muslin'].node_tree
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['UV']
    sep=nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(uv,sep.inputs[0])
    def op(a,b,c=0): return craft._math(nt,a,b,c)
    u,v=sep.outputs[:2]
    ridge=op('SINE',op('MULTIPLY',u,35.73))
    ribbon=op('ABSOLUTE',op('SUBTRACT',v,.076))
    edge=op('GREATER_THAN',op('ABSOLUTE',op('SUBTRACT',u,.5)),.466)
    dim=op('ADD',.31,op('MULTIPLY',ridge,.21))
    dim=op('ADD',dim,op('MULTIPLY',op('MAXIMUM',edge,op('LESS_THAN',ribbon,.039)),.405))
    dim=op('ADD',dim,op('MULTIPLY',op('POWER',v,1.27),.34))
    nt.links.new(craft._mix_color(nt,dim,c,(.089,.061,.038)),p.inputs['Emission Color'])
    p.inputs['Base Color'].default_value=(.145,.126,.09,1)
    sock=p.inputs['Emission Strength']
    for a,t in [(1,1),(60,1),(64,.89),(70,.94),(77,.46),(82,.08),(93,.014),(120,.014)]:
        sock.default_value=1.28*t
        sock.keyframe_insert('default_value',frame=a)
    nt.animation_data.action.name=PREFIX+'The bookseller retires'



def dance_notice():
    """A second copy of the BAL handbill across the street. One wet end has
    torn at the string, lifted and curled. The old layers follow the post."""
    rng=random.Random(SEED+394)
    paint('paste',(.799,.688,.466),.573,0,49,.0014)
    paint('print',(.192,.023,.031),.666,0,18,.0011)
    paint('pulp',(.345,.445,.388),.634,0,67,.0009)
    patina('paste',(.617,.431,.247),(.246,.174,.084),29,.548,(2,1,.83),.173)
    b=Batch()
    front=Vector((-.465,-.885,0)); right=Vector((.885,-.465,0))
    up=Vector((0,0,1))
    origin=Vector((LX,LY,1.398))
    def sheet(x,z,d=0):
        t=x/.084-.108
        a=abs(t)
        rise=max(0.,(.023-z)/.102)**2
        lift=.005*sin(38*x+6*z)+.034*rise*max(0,t)+.012*max(0,.75-a)*rise
        out=.067-.027*(1-cos(t*1.615))+lift
        return origin+up*(z-.067*x)+right*(x*.924+.002*sin(40*z))+front*(out+d)
    # Remnants in two different stocks left underneath the latest bill.
    for k in range(2):
        for j in range(19):
            angle=-1.96+j*.1914
            def curl(a,z):
                return origin+(.058+k*.002)*(right*sin(a)+front*cos(a))+up*z
            bot=rng.uniform(-.103,-.057) if j<8 else rng.uniform(-.067,-.029)
            if j>12:bot+=.017
            top=rng.uniform(.039,.078)
            b.face([curl(angle,top),curl(angle,bot),curl(angle+.1914,bot+.016),
                    curl(angle+.1914,top-.008)],'ochre' if not k else 'pulp')
    b.finish('Collage')
    b=Batch()
    v=[];f=[]
    for j in range(12):
        for i in range(25):
            x=(i/24-.5)*.194
            z=.071-j*.0124
            if j==11:
                z+=rng.uniform(-.011,.009)+(.032 if i in (16,17) else .018 if i in (10,15,18) else 0)
            if not j:z+=rng.uniform(-.003,.003)
            if i in (0,24): x+=rng.uniform(-.006,.004)
            v.append(sheet(x,z))
            if j and i:
                k=len(v)-1
                f.append((k-26,k-1,k,k-25))
    b.add(v,f,'paste',True)
    # Old woodtype printed on the paper. Segments carry the curvature
    # of the card so the ink moves with the corners.
    def line(x,z,x1,z1,w,ink='print'):
        v=Vector((x1-x,z1-z)).normalized()
        dz=v.x*w; dx=-v.y*w
        count=1+int(abs(x1-x)*106)
        for j in range(count):
            b.face([sheet(x+(x1-x)*t+a*dx,z+(z1-z)*t+a*dz,.0017)
                    for t,a in ((j/count,-1),((j+1)/count,-1),((j+1)/count,1),(j/count,1))],ink)
    for q,z,p,h in ((0,0,0,1),(0,1,.55,1),(.55,1,.69,.85),(.69,.85,.69,.69),(.69,.69,.55,.543),
                    (.55,.543,0,.543),(.55,.543,.74,.402),(.74,.402,.74,.141),(.74,.141,.56,0),(.56,0,0,0),
                    (.989,0,1.31,1),(1.31,1,1.43,1),(1.43,1,1.766,0),(1.109,.296,1.609,.296),
                    (2.,1,2.,0),(2.,0,2.64,0),(2.64,0,2.64,.237)):
        line((q-1.32)*.04,.001+.038*z,(p-1.32)*.04,.001+.038*h,.00375)
    for side in (-1,1):
        line(.064*side,.05,.064*side,-.035,.0017)
    for h in (.048,-.009):
        line(-.058,h,.058,h,.0016,'burnt')
    for i in range(4):
        w=rng.uniform(.023,.04)
        line(-w,-.016-i*.006,w,-.016-i*.006,rng.uniform(.0008,.0019),'burnt')
    for i in range(35):
        x=rng.uniform(-.083,.074)
        z=rng.uniform(-.044,.034)
        b.face([sheet(x,z,.002),sheet(x+.003,z-.003,.002),sheet(x+.005,z+.004,.002)],'pulp')
    o=b.finish('Bal du samedi')
    o.shape_key_add(name='Pasted')
    o.data.shape_keys.name=PREFIX+'Damp paper'
    for k in range(2):
        key=o.shape_key_add(name='Loose corner %d'%k)
        for p in key.data:
            dx=right.dot(p.co-origin)
            t=max(0,(1.446-p.co.z)/.128)**1.8
            flap=t*(.43+.54*sin(dx*22+.119)+.126*sin(dx*41))
            p.co+=front*((.081 if not k else -.036)*flap)+up*((.035 if not k else -.02)*flap)
            p.co+=right*(.023*flap)
        for f in range(-5,130,2):
            key.value=max(0,wind(f)*(.419+.418*sin(.38*f+3.31*k)+.185*cos(.69*f+2*k)))
            key.keyframe_insert('value',frame=f)
    o.data.shape_keys.animation_data.action.name=PREFIX+'Paper in the rain'
    # The twine is wrapped twice at slightly different heights.
    b=Batch()
    for k in range(2):
        path=[sheet(-.098+.196*j/20,.057+.003*k-.003*sin(j*.33*k),.0031) for j in range(21)]
        path+=[origin+(.063+.016*cos(j*pi/14)**2)*(right*cos(j*pi/14)-front*sin(j*pi/14))
               +up*(.056+.006*k-.005*cos(j*pi/14)) for j in range(15)]
        b.pipe(path,.002,'cafe' if k else 'flax',4,True)
    b.bead(*sheet(.029,.058,.006),.007,.006,.005,'flax',6)
    b.finish('Ficelle')




def vine_weather(o,j,tips):
    """Sample the animated support once at build time. The detached objects
    have their own world-space keys, including the instant of separation."""
    keys=o.data.shape_keys
    curves=list(keys.animation_data.action.fcurves)
    def at(i,f):
        basis=keys.key_blocks[0].data[i].co
        return basis+sum(((key.data[i].co-basis)*fc.evaluate(f)
                         for key,fc in zip(list(keys.key_blocks)[1:],curves)),Vector())
    for l,i in enumerate(tips):
        b=Batch()
        b.turn(0,0,[(-.015,.0009),(-.013,.004),(-.01,.0051),(-.005,.0038),(.001,.0008)],'stream',7)
        drop=b.finish('Pluie de la vigne')
        drop.visible_shadow=False
        release=10+((17*j+11*l)%35)
        while release<146:
            for frame in range(release-22,release,2):
                drop.location=at(i,frame)
                r=(frame-release+22)/22
                drop.scale=(.915*r,.915*r,1.24*r**1.31)
                drop.keyframe_insert('location',frame=frame)
                drop.keyframe_insert('scale',frame=frame)
            # Gravity pulls down a short tail before the bead breaks away.
            p=at(i,release)
            for t in (0,1,2,4,7,10,13,15,16):
                drop.location=p+Vector((.00065*t*t,.003*t,-.00822*t*t))
                w=.84-.017*t if t!=16 else .0001
                drop.scale=w,w,(1.43+.196*t) if t!=16 else .0001
                drop.keyframe_insert('location',frame=release+t)
                drop.keyframe_insert('scale',frame=release+t)
            release+=41+3*l
        for fc in drop.animation_data.action.fcurves:
            for p in fc.keyframe_points:p.interpolation='LINEAR'
    if j:return
    # A single curling leaf comes off just before the gust peaks.
    b=Batch()
    b.pipe([(0,0,0),(-.007,.004,-.012),(-.002,.004,-.026),(.003,.001,-.048),
            (.004,.005,-.079)],.0014,'ochre',5)
    C=Vector((-.002,.004,-.026))
    for side in (1,-1):
        contour=[(.0,0),(.014,-.009),(.023,-.006),(.015,.005),(.032,.018),(.024,.021),
                 (.027,.026),(.012,.026),(.009,.044),(.004,.063)]
        for k in range(len(contour)-1):
            def point(a):
                x,v=contour[a]
                return C+Vector((x*side+.09*v,.46*x+.004*sin(a*3.6+side),-v))
            mid=C+Vector((.004,-.001,-.023))
            b.face([mid,point(k),point(k+1)],'russet' if k not in (1,6) else 'ochre')
            if k in (2,4,6):b.rod(C+Vector((.002,0,-.003*k)),point(k),.00086,'ochre',4,.00028)
    obj_leaf=b.finish('Derniere feuille')
    root=tips[0]
    for f in range(-1,58,2):
        obj_leaf.location=at(root,f)
        obj_leaf.rotation_euler=(.114*sin(.397*f),-.481+.19*sin(.274*f),.461*cos(.172*f))
        obj_leaf.keyframe_insert('location',frame=f)
        obj_leaf.keyframe_insert('rotation_euler',frame=f)
    # A broadside phase slows the descent, edge-on phases let it plummet.
    p=at(root,57)
    for f,dx,dy,z,rx,ry,rz in [
        (59,.038,.009,2.491,.272,-.672,.107),(62,.058,.015,2.364,1.07,-.37,1.42),
        (65,.007,.108,2.123,2.16,.006,1.75),(69,.114,.16,1.934,2.592,.522,2.081),
        (72,.232,.141,1.681,3.628,.94,3.27),(76,.204,.168,1.439,4.617,.22,3.02),
        (79,.257,.201,1.229,5.194,.413,2.128),(83,.407,.273,.942,6.73,-.855,3.11),
        (90,.503,.289,.354,8.16,-.376,4.18),(98,.584,.259,-.287,9.54,.214,4.71),
        (102,.678,.29,WALK+.06,10.77,.342,5.531),(105,.736,.313,WALK+.011,11.07,.022,5.77),
        (109,.739,.318,WALK+.008,10.99,.006,5.86)]:
        obj_leaf.location=(p.x+dx,p.y+dy,z)
        obj_leaf.rotation_euler=(rx,ry,rz)
        obj_leaf.keyframe_insert('location',frame=f)
        obj_leaf.keyframe_insert('rotation_euler',frame=f)


def winter_vines():
    """Old creeper at the outside edge of the lintel. The woody growth is
    fixed to the wall, with more travel in the thin ends and leaf stalks."""
    paint('vine',(.15,.065,.026),.556,.02,53,.0018)
    paint('russet',(.491,.124,.028),.392,.05,43,.00071)
    paint('oxblood',(.292,.048,.034),.332,.03,46,.00092)
    paint('lichen',(.225,.236,.099),.422,.02,48,.00074)
    for m in ('vine','russet','oxblood','lichen'):
        p=craft.principled(M[m])
        p.inputs['Coat Weight'].default_value=.15 if m=='vine' else .436
        p.inputs['Coat Roughness'].default_value=.13
    rng=random.Random(SEED+132)
    for j,(origin,branches) in enumerate((
        ((2.188,1.231,2.821),[
            [(0,0,0),(.02,.085,-.122),(-.061,.142,-.175),(-.101,.135,-.21),(-.208,.183,-.217),
             (-.276,.192,-.263),(-.422,.256,-.304),(-.518,.259,-.286)],
            [(-.101,.135,-.21),(-.134,.156,-.291),(-.206,.131,-.324),(-.224,.117,-.397)],
            [(-.276,.192,-.263),(-.288,.219,-.168),(-.374,.221,-.123)],
            [(-.061,.142,-.175),(-.021,.151,-.309),(-.096,.184,-.392),(-.128,.196,-.494)],
            [(-.422,.256,-.304),(-.48,.237,-.215),(-.568,.201,-.191)]
        ]),
        ((.819,1.235,2.753),[
            [(0,0,0),(.089,.067,-.12),(.191,.115,-.143),(.263,.163,-.173),(.365,.194,-.149),(.477,.192,-.225)],
            [(.263,.163,-.173),(.309,.145,-.237),(.281,.158,-.312),(.313,.201,-.354)],
            [(.365,.194,-.149),(.436,.205,-.112),(.483,.198,-.103)]
        ])
    )):
        a=Vector(origin); b=Batch(); tips=[]
        for l,path in enumerate(branches):
            path=through_points([a+Vector(q) for q in path],3)
            for i,(p,q) in enumerate(zip(path,path[1:])):
                radius=(.00195+(.007 if not l else .0032)*(1-i/len(path)))
                b.rod(p,q,radius,'vine',5,radius*.92)
            p=path[-1]
            tips.append(len(b.v)-1)
            if l in (0,2):
                tangent=(p-path[-2]).normalized()
                alt=tangent.cross(Vector((0,1,0)))
                b.pipe([p+(.038-.00125*k)*(tangent*sin(k*.595)-alt*cos(k*.595))
                       +.038*alt for k in range(16)],.0019,'vine',4)
            for k in range(2 if l else 4):
                ix=-1-k*(len(path)//(2 if l else 6))
                p=path[ix]
                d=Vector((rng.uniform(-.72,.72),rng.uniform(-.47,.86),rng.uniform(-1.2,-.41))).normalized()
                if k==1 and l==0:d.z*=-1
                q=p+.039*d
                b.rod(p,q,.0021,'vine',4)
                # Lobed ivy leaves along a central vein. An occasional lost lobe.
                for leafnum in range(1 if k or l%2 else 2):
                    length=rng.uniform(.047,.082)
                    v=d.copy()
                    v.x+=.87*leafnum
                    v.normalize()
                    w=v.cross(Vector((0,-1,.19))).normalized()
                    tex=rng.choice(['russet','oxblood','lichen','boxwood','sage'])
                    bend=rng.uniform(-.026,.02)
                    def blade(t,side):
                        return (q+v*(length*t)+w*(length*side)+
                               Vector((0,bend*t*t+.023*abs(side),-.011*t**2)))
                    for g in (-1,1):
                        tip=rng.uniform(.14,.307)
                        b.face([blade(0,0),blade(-.063,.32*g),blade(.287,.239*g),
                                blade(.479,.431*g),blade(.45,tip*g),blade(.57,0)],tex)
                        b.face([blade(.57,0),blade(.45,tip*g),blade(.619,.195*g),
                                blade(1,0)],tex)
                    b.rod(q,blade(.57,0),.0015,'vine',4,.00065)
                    if (k+l)%2==0:
                        t=blade(1,0)
                        b.bead(*t,.004,.004,.007,'water',5)
            # Little pools gathered underneath the knuckles.
            for pt in path[3::5]:
                b.bead(pt.x,pt.y,pt.z-.006,.0048,.0047,.0079,'stream',5)
        o=b.finish('Vigne vierge %d'%j)
        o.shape_key_add(name='Still')
        o.data.shape_keys.name=PREFIX+'Creeper %d'%j
        for k in range(2):
            key=o.shape_key_add(name='Wind %d'%k)
            for pt in key.data:
                x,y,z=pt.co-a
                flex=min(1,(x*x+z*z)*2.43)*min(1,y*9)
                dx=.128 if k==0 else -.064
                pt.co.x+=dx*flex*(.72+.27*sin(8*x+7*z))
                pt.co.y+=.044*flex*sin(x*7-6*z+2*k)
                pt.co.z+=.054*flex*sin(6*x+3*k-z*6)
            for f in range(-8,135,3):
                q=.219*f+j*2+k*2.88
                key.value=wind(f)*max(0,.46+.37*cos(q)+.15*sin(.317*f+.96*j+k))
                key.keyframe_insert('value',frame=f)
        o.data.shape_keys.animation_data.action.name=PREFIX+'Cold wind %d'%j
        vine_weather(o,j,tips)



def shop_repairs():
    """Erosion and spall where the paint and the limework under the florist's
    balcony have let go. Fragments of ochre ground and moss caught at joints."""
    b=Batch()
    rng=random.Random(SEED+743)
    y=FRONTS[1][2]-.534
    zz=LEVELS[1][0]-HEIGHTS[1]*.5
    for i in range(19):
        x=rng.uniform(3.68,4.967)
        z=zz-(.054 if i%2 else .063)
        r1=rng.uniform(.015,.054)
        r2=rng.uniform(.007,.027)
        for j,m in enumerate(('chalk','burnt','ashlar')):
            yy=y-.0017*j
            fac=1.08-.25*j
            poly=[(x+r1*fac*q,yy,z+r2*fac*h) for q,h in
                  [(-1,.11),(-.22,.41),(.12,.78),(.81,.41),(.68,-.34),(.07,-.25),(-.33,-.59)]]
            b.face(poly,m)
        b.face([(x-r1,y-.004,z),(x-.7*r1,y-.002,z-.011),
                (x+.5*r1,y-.002,z-.011),(x+.4*r1,y-.007,z-.005)],'burnt')
    for i in range(10):
        xx=rng.uniform(3.73,4.94)
        for k in range(9):
            x=xx+rng.uniform(-.054,.052)
            z=zz-.046+rng.uniform(-.013,.004)
            h=rng.uniform(.007,.048)
            w=rng.uniform(.003,.021)
            b.face([(x-w,y-.008,z),(x,y-.007,z-h),(x+w,y-.008,z-.006)],
                   'damp' if k%3 else 'bottle')
        for k in range(3):
            p=xx+rng.uniform(-.054,.052)
            b.bead(p,y-.009,zz-.042,.014,.008,rng.uniform(.008,.017),'moss' if k else 'lichen',5)
    b.finish('Eclats et lichen')
    # A low-voltage line added after the fact. Two badly spliced joints,
    # mismatched tape, one fastening missing and a hanging service loop.
    b=Batch()
    a=3.67; stop=5.028
    y=FRONTS[1][2]-.497
    for j,(x,dx) in enumerate(((a,.319),(a+.319,.643),(a+.962,.396))):
        def point(t):
            return Vector((x+t*dx,y-(.029+.019*j)*sin(t*pi),zz-.107-(.025+.054*(j==1))*sin(t*pi)))
        route=[point(i/12) for i in range(13)]
        if j:
            u0=route[7]
            splice=[u0+Vector(v) for v in ((-.028,0,.006),(-.013,-.021,-.033),(.009,-.033,.013),(.037,-.01,.007))]
            route[7:8]=splice
            for l in range(3):
                b.rod(splice[l],splice[l+1],.012,'flax' if l==1 else 'rust' if l==2 else 'rubber',6)
        b.pipe(route,.007,'rubber',5)
    for x in (a,a+.319,a+.962,stop):
        b.rod((x,y+.035,zz-.107),(x,y-.022,zz-.107),.016,'zinc',7)
        b.rod((x,y-.021,zz-.107),(x,y-.032,zz-.107),.009,'rust',5)
    b.pipe([(a+.336+.035*cos(i*.39),y-.034,zz-.158+.064*sin(i*.39)) for i in range(22)],.006,'rubber',5)
    b.finish('Epissures')
    # Raised wire binding on the battered downspout to the right of the sign.
    b=Batch()
    x=DRAIN_X[1][1]
    y=FRONTS[1][2]-.177
    for z in (2.543,2.647,2.703):
        b.pipe([(x+.065*cos(q*tau/17),y+.065*sin(q*tau/17),z+.014*cos(q*tau/17))
                for q in range(17)],.006,'rust' if z==2.647 else 'zinc',5,True)
    b.pipe([(x-.049,y-.043,2.64),(x-.067,y-.072,2.56),(x-.047,y-.071,2.534),
            (x-.023,y-.065,2.546)],.008,'wiped brass',6)
    b.finish('Reparation de fortune')


def build():
    global col
    M.clear()
    r.seed(SEED)
    col=bpy.data.collections.new('STREET')
    bpy.context.scene.collection.children.link(col)
    palette()
    town_palette()
    rain()
    lantern()
    water_damage()  # Makes the wash and soot materials used on the balcony.
    bistro_light()
    facades()
    leaded_lights()
    r.seed(SEED+96)
    trade_signs()
    broadsheets()
    flower_extras()
    illustrated_books()
    roadway()
    guttering()
    phone_lines()
    service_door()
    hanging_fern()
    spine_labels()
    dance_notice()
    winter_vines()
    shop_repairs()
    wet_edges()
    gust_leaves()
    wet_finishes()
    for cloth in ('satin','lastsilk','screens','henna','blue satin'):
        brocade(cloth)
