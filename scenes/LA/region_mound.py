"""LC-39A ground plant, July 1969. Local coordinates of base.GROUND.

The vehicle, MLP and all the large civil work are there already. Dress the
southeast elevation without cutting the returns, the trench or the fill.
Recess dimensions and services follow shared.hardstand. The fittings,
condition of the pours and individual maintenance histories are inferred
from L01/03/04/08, LOOK 01 and the early frames of the 70 mm coverage.

S1 landmarks from left to right
    guard_wire / pipe_shoes / rack_service        long ramp edge
    observation / poles / wind_head               range stands, wind meter
    pours / deposit_mask                          all inclined concrete
    stair_bearings / pipe_banks                   southern flight
    truss_returns / lagged_turns / return_support elevated return pipes
    arcade / terminal / pressure_rack              east recesses
    stairs / crossovers                           north landing

For the shared civil work, isolate a mesh with _copy_part once. Call
_part thereafter to keep later edits on that copy. Only build() runs scene
code. All web reference materials are for observation only.
"""
import math
from math import sin, cos, pi, tau, atan2
from random import Random
import bpy
from mathutils import Vector
import base
import shared as s

SEED = 390716
WASH_MAP = (28.,-224.,648,3840,12.) # origin, extent in pixels and pixels per metre
Z, G = base.APRON, base.GRADE
TOE, LIP = base.RAMP_Y
PITCH = base.RAMP_GRADE
CREST, FOOT = base.APRON_X[1], 79.
BAY_MIN, BAY_MAX = base.GAS_BAYS
SOUTH, NORTH = BAY_MIN[1], BAY_MAX[1]
NBAYS = 6
BAY = (NORTH-SOUTH)/NBAYS
DEEP = (0, 2, 4)
HEADWALL = (.57,.19,.89,.34,.64,.09)
# Feed clamp elevation, spacing between stems and principal bore per room.
RISERS = ((4.32,.55,.196), (4.1,.56,.22), (5.13,.457,.17),
          (3.52,.61,.244), (4.64,.45,.314), (4.04,.67,.182))
DELIVERIES = (6.28,6.64,7.34)
SIDES = (-1, 1)
STAIR_Y = (-11.9, 47.25)          # west and east, flanking the pipe banks
PIPE_Y = (-9., 49.7)
N_STEPS = 65
N_RETURNS = 5                        # shared pale lines over the return bridge
N_FEEDS = 6                          # shared east riser into the side of ML-1
FLOOD_OFFSETS = (-1.,-.34,.34,1.)
TRESTLE_DROPS = (-1.8,-.9,.0,.8,1.7)
BREATHER_Y = (13.88,16.05,36.25,37.67,39.61)
# Cumulative horizontal distance & step number. Intermediate steel landings.
FLIGHTS = ((0.,0),(6.7,14),(8.49,14),(17.93,38),(20.26,38),(FOOT-CREST,N_STEPS))
HUTS = ((40.2,-39.,3.7,4.,2.56),(42.,-19.,2.1,8.,2.),(33.,47.,5.,7.1,3.7))
STANDS = ((-34.,-34.2),(-32.,-25.2),(32.,-28.6))
GANTRIES = ((26.,33.),(-26.,38.))
# x,y,width,depth,height. Leave 21 m clear on each side of the vehicle axis.
LOCKERS = ((30.46,30.4,1.31,.83,1.72), (30.46,32.02,1.17,.82,1.51),
           (31.7,38.55,1.54,.92,1.86), (25.55,12.22,1.,.71,1.46),
           (-30.33,35.86,1.56,.95,1.86), (-30.35,37.16,1.13,.87,1.6))
# Drain coordinates in each batter's own frame. 'run' is the approach.
DRAINS = (('run',LIP-56.),('run',LIP-112.),('pad',-14.52))
TAR = ((0,.33,.415),(1,.094,.216),(2,.68,.73),(2,.776,.87))
# Existing contraction seams to be opened, resealed and patched.
JOINTS = (('run',2),('run',5),('run',7),('run',11),('run',12),('run',16),
          ('run',19),('pad',1),('pad',3),('pad',6),('pad',10),('north',8))
DAMP = ((0,.48,.78),(1,.04,.38),(4,.25,.54),(5,.09,.29),
        (7,.03,.25),(10,.74,.96),(11,.11,.27))
PATCHES = ((1,.5,1.53,3.2),(3,.14,1.34,2.24),(5,.54,1.35,2.3),
           (7,.42,2.1,4.17),(8,.22,1.14,2.8),(11,.54,2.15,2.7))
SALTS = (('run',LIP-1.), ('run',LIP-56.62), ('run',LIP-112.6),
         ('pad',-14.98), ('pad',-5.6))
SAND = (('run',-70.),('run',-79.),('run',-129.),('run',-152.),
        ('pad',-27.),('pad',-21.),('pad',6.),('north',66.))
OXIDE = (('pad',-12.95),('pad',-9.38),('pad',-6.5),('north',46.17),
         ('north',49.25),('north',52.27))
RENEWED = ((1,0,-1),(1,1,1),(-1,1,-1))
N_SPANS, N_SLEEPERS = 34, 27
CHANGEOVERS = (-82.74,-170.5)
SPLICES = ((-74.18,.99,'old'),(-96.3,2.42,'lag'),(-138.86,.54,'steel'),
           (-161.44,.93,'zinc'),(-190.9,2.07,'cab'),(-192.88,1.84,'cab'))
HEADER_Y = (-39.7,-16.8,8.8,24.,43.6)
HALF_GAUGE = 6.72
AXLES = (-13.,-9.,-4.,0.,4.,9.,13.)
TRACK_X = (11.,18.)                # 2 pairs per lane
UP = Vector((0,0,1))

class Works(s._Steel):
    """Batch components for editing by function, with one mesh per assembly."""
    def __init__(self):
        kit=s._Kit('MOUND_Site')
        kit.collection=base.collection('MOUND')
        super().__init__(kit,base.root(base.GROUND))
        self.rng=Random(SEED)
        self.mat={}
        self.posts=set()
        surfaces(self)

    def box(self,c,size,m):
        x,y,z=c
        a,b,h=size
        self.member((x,y,z-h/2),(x,y,z+h/2),a,m,b)

    def beam(self,a,b,w,m,h=None):
        self.member(a,b,w,m,h)

    def pipe(self,a,b,d,m,n=8):
        self.member(a,b,d,m,sides=n)

    def sheet(self,pts,m):
        pts=[Vector(p) for p in pts]
        if (pts[1]-pts[0]).cross(pts[-1]-pts[0]).z<0:pts.reverse()
        s._ground_face(self,m,*pts)

    def flush(self,name,bevel=0):
        vs,fs,slots=[],[],[]
        for i,(v,f) in enumerate(self.batch.values()):
            n=len(vs)
            vs.extend(v)
            fs.extend(tuple(n+x for x in face) for face in f)
            slots.extend([i]*len(f))
        ob=self.k.mesh('temporary',vs,fs,None,self.parent,bevel=bevel)
        # All these edge breaks subtend less than 0.17 px from the lagoon.
        if bevel:ob.modifiers[-1].segments=1
        ob.name=ob.data.name='MOUND_'+name
        for key in self.batch:
            ob.data.materials.append(self.mat[key])
        ob.data.polygons.foreach_set('material_index',slots)
        self.batch.clear()
        return ob

def surfaces(w):
    M=w.mat
    for key,col,metal,rough in [
        ('zinc','969A97',.65,.46), ('lead','42464B',.38,.56),
        ('steel','535554',.62,.49), ('tin','C4C4B9',.7,.39),
        ('lag','D2CDBF',.19,.49), ('cab','9F9F90',.26,.57),
        ('new','C3BFA6',.36,.43), ('old','5F625E',.48,.54),
        ('line','272628',.05,.72), ('rust','955036',.38,.54),
        ('ochre','C89847',.3,.5), ('slate','303236',.43,.51),
        ('damp','48443D',.04,.33), ('sealer','48433C',0,.73),
        ('grit','908674',0,.9), ('stone','706759',0,.83),
        ('wear','917554',0,.86), ('silt','978369',0,.89)]:
        M[key]=w.k.mat(key,col,metal,rough,noise=2.3)
    for key,light,dark,scale in (
        ('edge','B9B3A2','877F6E',.48), ('curb','A6A292','827A69',.6),
        ('plug','B8B4A7','908C80',.62), ('mix','A7A193','726C63',.31),
        ('soot','7D7462','594F48',.6)):
        M[key]=s._ground_finish(w.k,key,light,dark,scale,4.,.003)

def rail(w,a,b,finish='zinc',height=1.07,spacing=1.93,foot=True):
    a,b=Vector(a),Vector(b)
    n=math.ceil((b-a).length/spacing)
    if foot:w.beam(a+.075*UP,b+.075*UP,.055,'steel',.15)
    for i in range(n+1):
        p=a.lerp(b,i/n)
        # A corner or a landing has one post shared by its adjoining rails.
        pin=tuple(round(x,4) for x in p)+(height,)
        if pin not in w.posts:
            w.beam(p-.04*UP,p+height*UP,.066,finish)
            w.posts.add(pin)
    for v in (.49,1.):
        w.pipe(a+v*height*UP,b+v*height*UP,.06,finish,6)

def arcade(w):
    """Recessed partitions and a continuous load path from coping to column."""
    x=BAY_MAX[0]
    roof=BAY_MAX[2]
    for side in SIDES:
        u=side*x
        w.box((u-side*.3,26.,roof-.45),(1.16,34.75,1.13),'edge')
        w.box((u-side*.21,26.,roof+.09),(1.2,34.94,.26),'plug')
        w.box((u+side*.28,26.,roof-.9),(.26,34.88,.27),'curb')
        for i in range(NBAYS+1):
            y=SOUTH+i*BAY
            w.box((side*62.35,y,G+1.),(.8,.72,2.),'curb')
            w.box((side*62.37,y,roof-1.06),(.93,.85,.81),'edge')
            w.box((side*56.2,y,roof-1.13),(11.94,.48,.88),'mix')
            w.box((side*62.35,y,G+.32),(1.07,.91,.6),'soot')
            if i in (0,NBAYS):
                w.box((side*56.3,y,roof-1.1),(13.5,.42,1.33),'edge')
                w.box((side*62.35,y,G+4.71),(.93,.65,9.5),'curb')
            else:
                reach=(2.1,6.,2.85,5.4,4.6)[i-1]
                w.box((side*(50.46+reach*.5),y,G+4.45),(reach,.42,8.9),'mix')
        # Vary the depth of the headwall, with deep shadows in three bays.
        for i in range(NBAYS):
            y=SOUTH+(i+.5)*BAY
            l=HEADWALL[i]
            w.box((side*61.1,y,roof-1.-l*.5),(.44,BAY-.24,l+.42),
                  'soot' if i in DEEP else 'mix')
            if side<0:continue
            w.box((54.1,y,roof-1.49),(.45,BAY-.42,1.2),'steel')
            w.box((51.,y,G+4.02),(.23,BAY-.48,7.99),
                  'slate' if i in DEEP else 'steel')
            for dz in DELIVERIES:
                w.pipe((51.,y-1.73,G+dz),(57.+l*3,y-1.73,G+dz),.22,'lead')
    w.flush('Vaults',.014)

def stairs(w):
    """One existing flight + a second at the opposite return on each side."""
    for side in SIDES:
        for j,y in enumerate(STAIR_Y):
            if j==0:
                for sign in SIDES:
                    # Tie existing handrails into the head landing.
                    yy=y+sign*1.1
                    rail(w,(side*48.2,yy,Z),(side*CREST,yy,Z),
                         'new' if (side,j,sign) in RENEWED else 'zinc')
                continue
            # More exposed northern run has intermediate landings on outriggers.
            def pt(t,k,v=0.,h=0.):
                return Vector((side*(CREST+t),y+v,Z+.38+(G-Z)*k/N_STEPS+h))
            for i,((a,k),(b,l)) in enumerate(zip(FLIGHTS,FLIGHTS[1:])):
                if k==l:
                    w.box(pt((a+b)*.5,k,0,-.06),(b-a+.03,2.27,.17),'steel')
                    w.box(pt((a+b)*.5,k,0,.04),(b-a+.03,2.25,.055),'old')
                else:
                    dt=(b-a)/(l-k)
                    for n in range(l-k):
                        p=pt(a+(n+.5)*dt,k+n,0,-.022)
                        w.box(p,(dt+.019,2.12,.082),'lead' if side>0 else 'steel')
                        w.box(p+Vector((side*.46*dt,0,.04)),(.04,2.17,.036),'old')
                for sign in SIDES:
                    A,B=pt(a,k,sign*1.02),pt(b,l,sign*1.02)
                    w.beam(A-.109*UP,B-.109*UP,.163,'lead',.279)
                    w.beam(A-.237*UP,B-.237*UP,.192,'steel',.055)
                    finish='new' if i==2 and (side,j,sign) in RENEWED else 'old'
                    rail(w,A,B,finish)
                    for n in range(math.ceil((b-a)/3.12)):
                        p=A.lerp(B,n/math.ceil((b-a)/3.12))
                        t=(abs(p.x)-CREST)/(FOOT-CREST)
                        q=Vector((p.x,p.y,Z+(G-Z)*t))
                        w.box(q,(.32,.345,.224),'curb')
                        w.beam(q,p,.122,'steel')
                        if (p-q).length>.65:
                            w.beam(q,p+Vector((-.61*side,0,-.09)),.091,'lead')
            for p in (pt(0,0),pt(FOOT-CREST,N_STEPS)):
                w.box(p-.07*UP,(1.08,2.3,.2),'lead')
    w.flush('Incline_stairs')

def stair_bearings(w):
    """Weathered upper rail over bright treads on the southern flight.
    The paired channels rest on short concrete stools. The gap is left
    open in between so water can pass freely down the drain side.
    """
    mesh=_part('Services.Galvanized').data
    paint=len(mesh.materials)
    mesh.materials.append(w.mat['slate'])
    mesh.materials.append(w.mat['lead'])
    # The shared flight is continuous. Pick only its posts and its two
    # lengths of grip rail, keeping the zinc along the treads and stringers.
    for face in mesh.polygons:
        x,y,z=face.center
        if not CREST-.06<abs(x)<FOOT+.06:continue
        if abs(abs(y-STAIR_Y[0])-1.1)>.064:continue
        gap=z-Z+(abs(x)-CREST)*(Z-G)/(FOOT-CREST)
        if gap>.59:
            face.material_index=paint+(gap<1.28)
    for side in SIDES:
        slope=Vector((side*(FOOT-CREST),0,G-Z))
        unit=slope.normalized()
        for sign in SIDES:
            y=STAIR_Y[0]+1.1*sign
            for i in range(1,N_STEPS//5):
                a=Vector((side*CREST,y,Z))+slope*i*5/N_STEPS
                ctr=a+.031*UP
                w.beam(ctr-.235*unit,ctr+.235*unit,.37,'curb',.2)
                w.beam(ctr-.21*unit+.097*UP,ctr+.21*unit+.097*UP,
                       .332,'old',.061)
                w.box(a+.404*UP,(.22,.286,.207),'slate')
                # Pinched bands on the posts, and a splice sleeve
                # at the ends of the long stock lengths.
                w.pipe(a+1.225*UP,a+1.34*UP,.107,'steel')
                if i%3==0:
                    p=a+1.481*UP+.18*unit
                    w.pipe(p-.137*unit,p+.137*unit,.102,
                           'tin' if i==6 else 'old')
    w.flush('Stair_bearings')

def cabinets(w):
    for i,(x,y,a,b,h) in enumerate(LOCKERS):
        sign=1 if x>0 else -1
        w.box((x,y,Z+.108),(a+.32,b+.32,.22),'curb')
        w.box((x,y,Z+.21+h*.5),(a,b,h),'old')
        w.box((x,y,Z+.25+h),(a+.14,b+.13,.12),'tin')
        w.box((x,y-b*.5-.028,Z+.22+h*.51),(a-.09,.083,h-.15),
              ('new','cab','old','cab','cab','lead')[i])
        for j in range(4):
            w.box((x,y-b*.5-.09,Z+h-.083*j),(a*.66,.091,.045),'lead')
        w.box((x+a*.34,y-b*.5-.11,Z+.19+h*.45),(.051,.108,.31),'tin')
        for j in range(2):
            q=x+a*sign*(.62+.26*j)
            H=Z+.67+.46*j
            w.pipe((q,y,Z),(q,y,H),.175,'zinc')
            w.pipe((q,y,H),(x,y,H),.175,'zinc')
            w.pipe((q,y,H-.25),(q,y,H-.17),.29,'rust' if i%3 else 'steel')
    w.flush('Valve_lockers',.011)

def gantries(w):
    for x,y in GANTRIES:
        e=1 if x>0 else -1
        for h in (2.5,7.5,10.1):
            yy=y-2.26
            w.box((x,yy,Z+h-.096),(6.31,1.42,.21),'steel')
            rail(w,(x-3.1,yy-.66,Z+h),(x+3.1,yy-.66,Z+h))
            for sign in SIDES:
                rail(w,(x+sign*3.1,yy-.66,Z+h),(x+sign*3.1,yy+.62,Z+h))
                w.beam((x+sign*2.7,yy-1.,Z+h-.1),
                       (x+sign*2.7,yy+.23,Z+h-1.3),.139,'lead')
        # Ladder stiles and rungs along the outboard corner of the truss.
        xx=x+e*3.38
        for t in (-.31,.31):
            w.beam((xx,y-2.16+t,Z),(xx,y-2.16+t,Z+11.14),.079,'lead')
        for j in range(32):
            t=Z+.29+.31*j
            w.pipe((xx,y-2.49,t),(xx,y-1.83,t),.052,'zinc',6)
        for i,offset in enumerate(TRESTLE_DROPS):
            u=x+offset
            z=Z+10.4
            w.pipe((u,y+2.98,z),(u,y+3.,Z+.29),.34,'lag' if i==2 else 'zinc')
            w.pipe((u,y+3.,Z-.002),(u,y+3.,Z+.342),.49,'steel',10)
            w.pipe((u,y+3.,Z+.039),(u,y+3.,Z+.12),.62,'old',10)
            for hh in (3.,8.,9.82):
                w.pipe((u,y+3.,Z+hh),(u,y+3.,Z+hh+.16),.51,'steel')
    w.flush('Trestle_access')

def batter(zone,station,t):
    """Local fall line. Linear across an apron flank, tapered along the ramp."""
    if zone=='run':
        u=(station-LIP)/(TOE-LIP)
        return Vector((29.+(50.-49.88*u)*t,station,G+(.03+(1-u)*(Z-G))*(1-t)))
    return Vector((CREST+(FOOT-CREST)*t,station,Z+(G-Z)*t))

def joint(zone,n,t):
    if zone=='run':
        return batter(zone,LIP+(TOE-LIP)*n/32.,t)
    if zone=='pad':
        return batter(zone,base.APRON_Y[0]+(LIP-base.APRON_Y[0])*t+
                      (SOUTH-base.APRON_Y[0]-(LIP-base.APRON_Y[0])*t)*n/12.,t)
    return batter(zone,NORTH+(base.APRON_Y[1]-NORTH+(99.-base.APRON_Y[1])*t)*n/12.,t)

def strip(w,a,b,width,mat,lift=.008,rag=.17,steps=36):
    """Deposits on the battered surfaces. Keep a sharp edge at cut joints."""
    a,b=Vector(a)+UP*lift,Vector(b)+UP*lift
    for i in range(steps+1):
        p=a.lerp(b,i/steps)
        size=width*(.5+w.rng.uniform(-rag,rag))
        offset=width*w.rng.uniform(-rag,rag)*.47
        l,r=[p+Vector((0,j+offset,0)) for j in (-size,size)]
        if i:w.sheet([ll,rr,r,l],mat)
        ll,rr=l,r

def sealing(w):
    for k,(zone,n) in enumerate(JOINTS):
        strip(w,joint(zone,n,.001),joint(zone,n,.999),.086,'stone',.02)
    for k,a,b in DAMP:
        zone,n=JOINTS[k]
        strip(w,joint(zone,n,a),joint(zone,n,b),.145,'damp',.026,.18,22)
    for i,(k,t,width,span) in enumerate(PATCHES):
        zone,n=JOINTS[k]
        a,b=joint(zone,n,0),joint(zone,n,1)
        l=span/(a-b).length
        d=Vector((0,width*.47,0))
        strip(w,a.lerp(b,t)+d,a.lerp(b,t+l)+d,width,'plug' if i%3 else 'mix',.011,.03,16)
    w.flush('Cold_pours')

def drains(w):
    for i,(zone,y) in enumerate(DRAINS):
        a,b=batter(zone,y,0),batter(zone,y,.997)
        cross=Vector((0,.236,0))
        w.beam(a+.015*UP,b+.015*UP,.42,'stone',.048)
        for sign in SIDES:
            w.beam(a+sign*cross+.073*UP,b+sign*cross+.073*UP,.127,'curb',.17)
        for p in (a,b):
            w.box(p,(1.09,1.18,.36),'mix')
            w.box(p+.19*UP,(.77,.87,.055),'steel')
            for n in range(6):
                w.box(p+Vector((0,.127*(n-2.5),.23)),(.77,.05,.055),'zinc')
        for q,l,h in TAR:
            if q==i:
                strip(w,a.lerp(b,l),a.lerp(b,h),.87,'sealer',.028,.14,12)
    w.flush('Drainage')

def runoff(w):
    # The coloured runs are integrated into the pours, below. Scuppers,
    # projecting seal plates and outlets cast actual shadows at the crest.
    for zone,y in SALTS:
        p=batter(zone,y,0)
        w.box(p+UP*.08,(.51,.43,.24),'mix')
        w.pipe(p+UP*.087,p+Vector((.39,0,.087)),.212,'steel')
        w.pipe(p+Vector((.37,0,.087)),p+Vector((.41,0,.087)),.147,'line')
    for zone,y in OXIDE:
        p=batter(zone,y,.012)
        w.box(p,(.52,.45,.21),'curb')
        w.box(p+.12*UP,(.325,.336,.086),'old')
        w.pipe(p+.13*UP,p+.32*UP,.137,'rust')
    w.flush('Scuppers')

def traffic(w):
    for side in SIDES:
        for x in TRACK_X:
            for off in (-.45,.45):
                a=Vector((side*(x+off),TOE+.6,G+.039+PITCH*.6))
                b=Vector((side*(x+off),LIP-.1,Z+.039-PITCH*.1))
                for i in range(105):
                    p=a.lerp(b,i/105.)
                    v=Vector((w.rng.uniform(.085,.21),0,0))
                    if i:w.sheet([l,r,p+v,p-v],'wear' if i%8 else 'silt')
                    l,r=p-v,p+v
    w.flush('Track_scars')

# shared._Steel gives each beam its own vertices with two polygon end caps.
# Work from the actual cap centres so the repair follows the physical part,
# not a polygon number. Never change a shared material or mesh in place.
def _groups(mesh):
    i=0
    faces=mesh.polygons
    while i<len(faces)-1:
        f=faces[i]
        n=len(f.vertices)
        start=f.vertices[-1]
        if (tuple(f.vertices)==tuple(range(start+n-1,start-1,-1)) and
            tuple(faces[i+1].vertices)==tuple(range(start+n,start+2*n))):
            yield f.center.copy(),faces[i+1].center.copy(),n,start
            i+=n+2
        else:
            i+=1

def _part(suffix):
    return base.root(base.GROUND.rsplit('.',1)[0]+'.'+suffix)

def _copy_part(suffix):
    part=_part(suffix)
    mesh=part.data.copy()
    mesh.name='MOUND_'+suffix
    part.data=mesh
    return mesh

def bank_corrections(w):
    """Raise the air-pipe sleepers and join the top slab at the break in grade.

    In the survey model a pipe is taken directly from x=46 to x=80. It
    passes *through* the upper 14 m of the fill before emerging. Keep the
    same ends but add a knee at each change of pitch. Retain all 16 tubes.
    """
    def move(a,b,key,n):
        sign=1 if a.x>0 else -1
        newa,newb=a.copy(),b.copy()
        if key=='Services.Galvanized':
            if (min(a.y,b.y)<-10.76 and max(a.y,b.y)>-13.05 and
                min(a.y,b.y)>-13.03 and max(a.y,b.y)<-10.77 and
                min(abs(a.x),abs(b.x))>=CREST-.005):
                # southern stair side stringers, steps, uprights and handrails
                if n in (4,6):
                    return .38*UP,.38*UP
        elif key=='Earthworks.Oxidized':
            if abs(a.x-b.x)<.005 and abs(b.y-a.y-2.39)<.005:
                # Existing cross supports, centred under the bank tubes.
                t=(abs(a.x)-49.)/28.
                x=CREST+(FOOT-CREST)*(.015+.97*t)
                newa.x=newb.x=sign*x
                newa.z=newb.z=Z+.41+(G-Z)*(x-CREST)/(FOOT-CREST)
        elif n==10 and abs(abs(a.x)-46.)<.01 and abs(abs(b.x)-80.)<.01:
            newa.x=sign*CREST
            newb.x=sign*FOOT
            newa.z=Z+.72
            newb.z=G+.72
        else:
            return None
        if (newa-a).length+(newb-b).length>.001:
            return newa-a,newb-b
    for key in ('Earthworks.Galvanized','Earthworks.Lagging','Earthworks.Oxidized',
                'Services.Galvanized'):
        mesh=_copy_part(key)
        changes=[]
        for a,b,n,start in _groups(mesh):
            shifts=move(a,b,key,n)
            if shifts:changes.append((start,n,shifts))
        for start,n,shifts in changes:
            for i in range(2*n):
                mesh.vertices[start+i].co+=shifts[i//n]
        mesh.update()

def pipe_banks(w):
    """Sleepers, clips and couplings at the four crossings of the batter."""
    for e in SIDES:
        for bank,y in enumerate(PIPE_Y):
            def pt(t,v=0,h=0):
                return Vector((e*(CREST+(FOOT-CREST)*t),y+v,Z+(G-Z)*t+h))
            # Sleeper legs. Leave the channels beneath the pipes open.
            for k in range(8):
                t=.015+.97*k/7
                for off in (-.09,1.95):
                    w.box(pt(t,off,.054),(.46,.4,.21),'curb')
                    w.beam(pt(t,off),pt(t,off,.42),.155,'steel')
                for i in range(4):
                    h=.72-.5*(.18+.07*i)
                    w.box(pt(t,.62*i,(h+.49)*.5),(.24,.255,h-.46),'zinc')
            for j in range(4):
                v=.62*j
                d=.18+.07*j
                m='zinc' if j!=1 else 'lag'
                a=pt(0,v,.72)
                b=pt(1,v,.72)
                u=(b-a).normalized()
                for x,p,k in ((46.,a,-1.),(80.,b,1.)):
                    end=Vector((e*x,y+v,p.z))
                    w.pipe(p,end,d,m,10)
                    w.pipe(p-u*.12,p+u*.14,d+.132,'steel',10)
                    w.pipe(p+u*.15,p+u*.232,d+.08,'tin',10)
                    if k<0 or bank==0:
                        w.pipe(end,end-.737*UP,d,'old',10)
                        w.pipe(end-.662*UP,end-.52*UP,d+.25,'lead',10)
                for t in (.19+.016*j,.61,.875-.02*j):
                    p=a.lerp(b,t)
                    w.pipe(p,p+.166*u,d+.082,'steel')
                    w.pipe(p+.166*u,p+.227*u,d+.12,'tin')
            # Two cryogen lines from CAPE run down to this elbow on either side.
            if bank==1:
                for off,j in ((-.61,1),(.61,2)):
                    p=Vector((e*80,y+.62*j,G+.72))
                    end=Vector((e*80.+off,50.8,G+1.1))
                    w.pipe(p,end,.58 if j==1 else .32,'lag' if j==1 else 'zinc',10)
                for j in (0,3):
                    p=Vector((e*80,y+.62*j,G+.72))
                    w.pipe(p,p-.72*UP,.18+.07*j,'steel')
    w.flush('Battery_crossings')

def landings(w):
    """Steps to and from the slightly raised industrial stairs."""
    for e in SIDES:
        for j,y in enumerate(STAIR_Y):
            for x,h,d in ((CREST,Z,-1),(FOOT,G,1)):
                width=1.15 if j==0 else 1.08
                if j==0:w.box((e*x,y,h+.31),(width,2.3,.2),'lead')
                w.box((e*(x+d*.795),y,h+.095),(.53,2.21,.206),'curb')
                for st in SIDES:
                    yy=y+st*1.02
                    w.box((e*(x+.33*d),yy,h+.09),(.19,.18,.28),'steel')
                    if j==0 and d<0:continue
                    a=Vector((e*x,yy,h+.38))
                    b=a+Vector((e*d*1.11,0.,-.38))
                    rail(w,a,b,'zinc',foot=False)
    w.flush('Stair_footings')

def cheeks(w):
    """Seal the south and north ends of the cantilever. Short steel scuppers."""
    r=BAY_MAX[2]
    for side in SIDES:
        for sign,y in ((-1,SOUTH),(1,NORTH)):
            x=side*56.15
            w.box((x,y+sign*.287,r-.41),(13.86,.41,1.22),'edge')
            w.box((x,y+sign*.365,r+.178),(13.92,.42,.225),'plug')
            w.box((x,y+sign*.422,r-.93),(13.94,.213,.21),'curb')
        for k in range(NBAYS):
            y=SOUTH+BAY*(k+.5)
            w.box((side*63.312,y,r-.3),(.18,.32,.185),'stone')
            w.box((side*63.397,y,r-.42),(.32,.38,.079),'old')
            w.box((side*63.14,y+BAY*.5,r-.37),(.323,.046,1.),'grit')
    w.flush('Vault_coping',.012)

class Finish:
    """Small material graph helpers. Inputs in world metres, pigments in sRGB."""
    def __init__(self,mat):
        self.mat=mat
        self.nt=mat.node_tree
        self.nd=self.nt.nodes
        self.link=self.nt.links.new
        self.bs=self.nd.get('Principled BSDF')
        self.geo=self.node('NewGeometry')
        self.p=self.geo.outputs['Position']
        self.z=self.node('SeparateXYZ',self.p).outputs[2]

    def node(self,name,*args):
        n=self.nd.new('ShaderNode'+name)
        for arg,target in zip(args,n.inputs):
            if arg is None:continue
            if isinstance(arg,str):target.default_value=s._rgba(arg)
            elif isinstance(arg,(int,float,tuple)):target.default_value=arg
            else:self.link(arg,target)
        return n

    def scalar(self,op,*args):
        n=self.node('Math',*args)
        n.operation=op
        return n.outputs[0]

    def mul(self,a,b):return self.scalar('MULTIPLY',a,b)
    def add(self,a,b):return self.scalar('ADD',a,b)

    def gain(self,a,b,c):
        return self.scalar('MULTIPLY_ADD',a,b,c)

    def scale(self,p,vec):
        n=self.node('VectorMath',p,vec)
        n.operation='MULTIPLY'
        return n.outputs[0]

    def span(self,x,a,b,A=0.,B=1.):
        n=self.node('MapRange',x,a,b,A,B)
        return n.outputs[0]

    def mix(self,factor,a,b,op='MIX'):
        n=self.node('MixRGB',factor,a,b)
        n.blend_type=op
        return n.outputs[0]

    def noise(self,scale,detail=4,rough=.62,vector=None):
        if vector is None:vector=self.p
        if isinstance(scale,tuple):
            vector=self.scale(vector,scale)
            scale=1.
        n=self.node('TexNoise',vector)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs[0]

    def complete(self,color,rough=None,height=None,depth=.005):
        self.link(color,self.bs.inputs['Base Color'])
        if rough is not None:self.link(rough,self.bs.inputs['Roughness'])
        if height is not None:
            n=self.node('Bump')
            n.inputs['Strength'].default_value=.65
            n.inputs['Distance'].default_value=depth
            self.link(height,n.inputs['Height'])
            self.link(n.outputs[0],self.bs.inputs['Normal'])
        # Make the shader readable when a later session opens the file.
        last=next(n for n in self.nd if n.type=='OUTPUT_MATERIAL')
        depth={}
        def visit(n,k):
            if depth.get(n,-1)>=k:return
            depth[n]=k
            for a in n.inputs:
                if a.is_linked:visit(a.links[0].from_node,k+1)
        visit(last,0)
        rows={}
        for n in list(self.nd):
            if n not in depth:
                self.nd.remove(n)
                continue
            k=depth[n]
            n.location=((1-k)*262,rows.get(k,240))
            rows[k]=n.location.y-(530 if n.type in ('TEX_NOISE','VALTORGB','TEX_IMAGE') else 330)
        return self.mat

def pour_finish(original,dark,pale,pic):
    """Three batches of aggregate, a sloping water mark and fines at form edges."""
    m=original.copy()
    m.name='MOUND_Pour_'+pale
    q=Finish(m)
    form=q.node('Attribute')
    form.attribute_name='MOUND_Form'
    # 0 to 1 across a single pour. The corners accumulate fines.
    outside=q.scalar('ABSOLUTE',q.gain(form.outputs['Fac'],2.,-1.))
    grind=q.scalar('POWER',outside,10.)
    cloud=q.noise((.074,.097,.088),5,.63)
    # Water on the twisted shoulder follows each fanned strip. Its flow
    # direction swings round to the long ramp. On returns it falls vertically.
    flow=q.node('Attribute')
    flow.attribute_name='MOUND_Downpour'
    wash=q.noise((.077,1.33,.108),4,.64,flow.outputs['Vector'])
    grit=q.noise((.72,1.15,.6),3,.68)
    salt=q.noise(2.8,2,.59)
    v=q.gain(wash,.34,q.gain(cloud,.31,q.gain(grit,.24,q.mul(salt,.11))))
    v=q.gain(grind,-.048,v)
    shade=q.mix(q.span(v,.365,.634),dark,pale)
    shade=aggregate(q,shade,cloud)
    batch=q.geo.outputs['Random Per Island']
    shade=q.mix(batch,shade,(.86,.85,.84,1.),'MULTIPLY')
    # Vertical extent of sand splash varies along the toe. No puddle sheen.
    amount=q.gain(cloud,5.4,q.gain(grit,2.7,q.gain(wash,1.3,G-3.55)))
    rise=q.scalar('SUBTRACT',q.z,amount)
    shade=q.mix(q.span(rise,-.8,.65,.60,0.),shade,'544D3F')
    # A thin shadow of the steel work above the crests, stained by runoff.
    crest=q.gain(wash,.76,q.gain(grit,.36,q.z))
    shade=q.mix(q.span(crest,Z+.02,Z+.79,0.,.32),shade,'655C50')
    shade=weather(q,shade,salt,wash,pic)
    rough=q.span(salt,.30,.70,.63,.89)
    return q.complete(shade,rough,q.add(q.mul(grind,-.47),salt),.007)

def pours(w):
    """Keep the original asphalt edges and the exact shoulder fan triangulation."""
    pigments=(('796F61','BDB196'),('817664','C5BCA5'),('746B5E','AEA28C'))
    mats=[]
    pic=deposit_mask()
    for i,(dark,pale) in enumerate(pigments):
        m=_part('Earthworks.Beton'+str(i)).data.materials[0]
        mats.append(pour_finish(m,dark,pale,pic))
    def tag(mesh,fan=False):
        mesh.attributes.new('MOUND_Form','FLOAT','POINT')
        mesh.attributes.new('MOUND_Downpour','FLOAT_VECTOR','POINT')
        vals=[.5]*len(mesh.vertices)
        flow=[v.co.copy() for v in mesh.vertices]
        if fan:
            # Two columns of 16 quads per pour. A metre at the crest fans
            # out to 2.4 m at the toe.
            for i,vec in enumerate(flow):
                col,row=divmod(i,17)
                vals[i]=(0.,.5,1.,.5)[col%4]
                vec.x,vec.y=row*1.48,(col/14.-1.)*(CREST-29.)+LIP
        else:
            for face in mesh.polygons:
                vv=face.vertices
                if face.area<21 or len(vv)!=4:continue
                if abs(face.normal.y)>.985:
                    for i in vv:
                        v=flow[i]
                        v.x,v.y=v.z*.51,v.x
                elif abs(face.normal.z)>.5:
                    for v,t in zip(vv,(0,1,1,0)):vals[v]=t
        mesh.attributes['MOUND_Form'].data.foreach_set('value',vals)
        flat=[value for v in flow for value in v]
        mesh.attributes['MOUND_Downpour'].data.foreach_set('vector',flat)
    for i,new in enumerate(mats):
        mesh=_copy_part('Earthworks.Beton'+str(i))
        tag(mesh)
        mesh.materials[0]=new
    for ext in ('Shoulder','Shoulder.001'):
        mesh=_copy_part(ext)
        tag(mesh,True)
        for i,m in enumerate(mats):mesh.materials[i]=m

def aggregate(q,pigment,mask):
    # One five-metre photographed concrete patch, used only as surface wear.
    # Mix two rotated, perturbed lookups per pour to avoid a run of repeats.
    import assets
    name='MOUND_Cast_concrete'
    pic=bpy.data.images.get(name)
    if pic is None:
        pic=bpy.data.images.load(assets.path('concrete_floor_damaged_01','color'),check_existing=False)
        pic.name=name
        pic.pack()
    uv=q.scale(q.p,(.211,.2,.2))
    jitter=q.node('TexNoise',uv)
    jitter.inputs['Scale'].default_value=.66
    jitter.inputs['Detail'].default_value=2.
    warper=q.scale(jitter.outputs['Color'],(.66,.73,.62))
    offset=q.node('VectorMath',uv,warper)
    offset.operation='ADD'
    rot=q.node('VectorRotate')
    rot.rotation_type='Z_AXIS'
    rot.inputs['Angle'].default_value=1.37
    q.link(offset.outputs[0],rot.inputs['Vector'])
    alt=q.scale(rot.outputs[0],(1.27,1.27,1.27))
    a=q.node('TexImage',offset.outputs[0])
    b=q.node('TexImage',alt)
    a.image=b.image=pic
    flake=q.mix(q.span(mask,.384,.62),a.outputs[0],b.outputs[0])
    luma=q.node('RGBToBW',flake).outputs[0]
    return q.mix(.72,pigment,q.span(luma,.017,.14,.6,1.28),'MULTIPLY')

def poles(w):
    """Shade the four lamps on each pole. The glass reflects, never emits."""
    lens=_copy_part('Services.Lamp lens')
    m=lens.materials[0].copy()
    m.name='MOUND_Cold_lenses'
    m.diffuse_color=s._rgba('424B4E')
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=m.diffuse_color
    bs.inputs['Roughness'].default_value=.214
    lens.materials[0]=m
    for i,(x,y) in enumerate(base.POLES):
        t=atan2(-x,y)
        u=Vector((cos(t),sin(t),0))
        v=Vector((-sin(t),cos(t),0))
        f=Vector((x,y,Z))
        h=f+base.POLE_H*UP
        def p(a,b,c):return h+a*u+b*v+c*UP
        # Bellows, fins and wind shields. The long side is across the pole.
        for a in FLOOD_OFFSETS:
            for b in (.19,.26,.33):
                w.beam(p(a-.245,b,.43+.7*(b-.2)),
                       p(a+.245,b,.43+.7*(b-.2)),.103,'steel',.414)
            for side in SIDES:
                q=a+side*.278
                w.beam(p(q,0,0),p(q,.04,.334),.051,'zinc',.06)
                w.pipe(p(q,.058,.29),p(q+.043*side,.058,.29),.102,'tin')
            w.beam(p(a-.3,-.345,.395),p(a+.3,-.345,.395),.244,
                   'old' if i in (0,2,5) else 'zinc',.051)
            w.beam(p(a-.2,.341,.488),p(a+.2,.341,.488),.245,'lead',.336)
            w.beam(p(a-.21,.431,.51),p(a+.21,.431,.51),.074,'steel',.231)
        for sign in SIDES:
            w.beam(p(0,0,-.76),p(sign*.905,0,-.018),.069,'zinc')
        # Sleeved mast with conduit, split bands and a lockable switch box.
        w.pipe(f+.24*UP,f+1.43*UP,.385,'rust' if i in (0,5) else 'steel',12)
        w.pipe(f+1.43*UP,f+1.90*UP,.314,'zinc',12)
        for z in (1.68,4.9,9.16,13.8,17.44):
            w.pipe(f+z*UP,f+(z+.112)*UP,.289,'steel',10)
        w.pipe(f-.136*v+1.4*UP,h-.136*v,.054,'lead',6)
        # Open the two inboard switch boxes along the axis of the service rack.
        if i in (2,3):v=Vector((0,-1,0))
        w.box(f+.98*UP+v*.28,(.36,.46,.655),'old')
        w.box(f+1.313*UP+v*.28,(.41,.505,.061),'tin')
        w.box(f+.14*UP,(1.01,1.01,.3),'curb')
        # The foot of the survey model meets a wider bolted plate.
        w.box(f+.306*UP,(.794,.794,.071),'lead')
        for dx in SIDES:
            for dy in SIDES:
                q=f+Vector((.321*dx,.321*dy,.338))
                w.pipe(q,q+.109*UP,.112,'zinc',6)
    mounts=w.flush('Pole_gear')
    mounts['MOUND_rated_K']=3000
    mounts['MOUND_lamps_on']=False
    wind_head(w)

def wind_head(w):
    """Three-cup meter at the SE wind reading in FACTS. Reuse its exact pivot."""
    import bmesh, craft
    x,y=base.POLES[1]
    az=atan2(-x,y)
    pivot=Vector((x+.69*cos(az),y+.69*sin(az),Z+base.POLE_H+1.27))
    # Only the three static .24 m spokes from shared._pad_services move.
    # This is the local mesh copy already made by bank_corrections.
    mesh=_part('Services.Galvanized').data
    spokes=[k for a,b,n,j in _groups(mesh)
            if n==6 and (a-pivot).length<.01 and abs((b-a).length-.24)<.003
            for k in range(j,j+2*n)]
    if len(spokes)!=36:return
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm,geom=[bm.verts[j] for j in spokes],context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    w.pipe(pivot-.085*UP,pivot+.175*UP,.093,'tin')
    w.pipe(pivot-.063*UP,pivot+.011*UP,.194,'line')
    w.flush('Wind_bearing')
    w.pipe((0,0,-.061),(0,0,.102),.125,'lead')
    for j in range(3):
        phi=tau*j/3
        u=Vector((cos(phi),sin(phi),0))
        v=Vector((sin(phi),-cos(phi),0))
        a=.24*u
        w.pipe(.032*u,a,.045,'tin',6)
        # Reflective outer shell with a dark recessed mouth.
        last=None
        for r,d,m in ((.024,-.080,'zinc'),(.072,-.052,'zinc'),
                      (.104,-.004,'tin'),(.109,.051,'tin'),
                      (.094,.049,'line'),(.066,-.025,'line'),(.025,-.061,'line')):
            ring=[a+v*d+r*(u*cos(k*tau/10)+UP*sin(k*tau/10)) for k in range(10)]
            if last is not None:
                for k in range(10):
                    s._ground_face(w,m,last[k-1],last[k],ring[k],ring[k-1])
            else:s._ground_face(w,'zinc',*reversed(ring))
            last=ring
        s._ground_face(w,'line',*last)
    rotor=w.flush('Wind_cups')
    rotor.location=pivot+.151*UP
    # Integrate from one physical clock for both shots. Cup rim speed
    # ~ 0.31 times the local 3.29 m/s wind, with filtered irregular gusts.
    rng=Random(SEED+41)
    omega=Vector(base.WIND).xy.length*.31/.24
    start=round((base.T0[base.shot_id()]-base.T0['S1'])*base.FPS)
    speed=omega
    angle=.351
    for i in range(-74,start+base.FRAMES[base.shot_id()]+17):
        if (i+74)%13==0:target=omega*rng.uniform(.78,1.24)
        speed+=.092*(target-speed)
        angle+=speed/base.FPS
        f=i-start+1
        if f<-10:continue
        rotor.rotation_euler.z=angle
        rotor.keyframe_insert('rotation_euler',index=2,frame=f)
    rotor.animation_data.action.name='MOUND_Southerly'
    for fc in craft.curves(rotor):
        for key in fc.keyframe_points:key.interpolation='LINEAR'

def jumper(w,name,p,q,sag,diameter,seed):
    """A captive power lead. Both ends land on the stationary stand."""
    import sim
    ob=sim.hang('MOUND_'+name,p,q,sag=sag,radius=diameter*.5,
                seed=seed,material=w.mat['line'],collection=w.k.collection)
    ob.data.bevel_resolution=0
    ob.parent=w.parent

def observation(w):
    """Three raised stands from shared._pad_services, viewed across the ramp."""
    for i,(x,y) in enumerate(STANDS):
        # Curb angles and gussets at foot, rail, diagonal and staircase.
        for side in SIDES:
            u=x+side*1.20
            w.beam((u,y-.94,Z+4.1),(u,y+.94,Z+4.1),.17,'steel',.35)
            w.beam((u,y-.94,Z+4.75),(u,y+.94,Z+4.75),.069,'zinc')
            w.beam((x-1.2,y+side*.9,Z+4.77),(x+1.2,y+side*.9,Z+4.77),.071,'steel')
            w.beam((u,y-.9,Z+4.16),(u,y+.9,Z+1.28),.102,'lead')
            for sign in SIDES:
                w.box((x+side*2.23,y+.9*sign,Z+.18),(.61,.51,.37),'mix')
                w.box((u,y+.9*sign,Z+3.85),(.421,.126,.45),'lead')
            near=Vector((x+side*.42,y-3.,Z))
            top=Vector((x+side*.42,y-.9,Z+4.18))
            rail(w,near,top,'steel',.97,1.57,False)
        # The service cases and tilt mechanisms differ between the stands.
        hand=(1,-1,1)[i]
        ctr=Vector((x,y,Z+6.77))
        u,v=Vector((1,0,0)),Vector((0,1,0))
        w.box(ctr-u*.05+UP*.255,(1.22,.78,.088),'steel')
        w.box(ctr-u*.22-UP*.235,(.71,.57,.13),'zinc')
        w.pipe(ctr-.688*UP,ctr-.26*UP,.49,'steel',10)
        w.pipe(ctr-.727*UP,ctr-.64*UP,.631,'zinc',10)
        w.pipe(ctr+.049*UP-.406*v,ctr+.049*UP+.406*v,.258,'zinc')
        w.pipe(ctr+.047*UP-.442*v,ctr+.047*UP-.404*v,.193,'line')
        w.box(ctr+Vector((hand*.76,.315,-1.96)),(.58,.53,1.04),'old' if i else 'cab')
        w.box(ctr+Vector((hand*.76,.315,-1.43)),(.65,.62,.1),'zinc')
        w.pipe(ctr+.48*v+.78*hand*u-1.45*UP,
               ctr+.48*v+.78*hand*u-1.15*UP,.111,'lead')
        end=ctr+.78*hand*u+.48*v-1.15*UP
        jumper(w,'Stand_flex',ctr+.355*v-.29*UP,end,.30,.072,SEED+i)
        jumper(w,'Stand_joint',ctr+.2*v+.34*u,end,.19,.043,SEED+18+i)
        if i==0:
            # Hinged back shields at park on the more exposed stand.
            for off in (-.44,.44):
                b=ctr+Vector((.81,off,-2.48))
                c=ctr+Vector((1.12,off,.68))
                w.beam(b,c,.21,'lead',.44)
                w.beam(b+.11*u,c+.11*u,.236,'old',.095)
                w.beam(b-.93*u,b+.19*u,.199,'lead',.231)
            w.beam(c,c-.88*v,.136,'zinc')
        elif i==1:
            w.box(ctr-.72*UP-.158*u,(.42,.71,.41),'lead')
            w.pipe(ctr-.72*UP-.36*u,ctr-.72*UP-.671*u,.259,'tin')
        # Flat conduit running down one of the legs.
        w.beam((x+1.23,y-.804,Z+4.11),(x+2.21,y-.804,Z),.142,'steel')
        w.box((x+1.6,y-.988,Z+2.51),(.412,.226,.563),'old')
    w.flush('Observation_stands')

def sweep(w,samples,d,finish,n=10):
    """Transport a ring along (centre, tangent) pairs, including curved joints."""
    v,f=w.batch.setdefault(finish,([],[]))
    last=None
    for p,tangent in samples:
        if last is None:
            across=tangent.cross(UP if abs(tangent.z)<.96 else Vector((0,1,0))).normalized()
        else:
            across=last.rotation_difference(tangent) @ across
        other=tangent.cross(across)
        j=len(v)
        for i in range(n):
            a=tau*i/n
            v.append(p+.5*d*(cos(a)*across+sin(a)*other))
        if last is not None:
            for i in range(n):
                a,b=j+i,j+(i+1)%n
                f.append((a-n,b-n,b,a))
        last=tangent

def bend(p,U,V,r,n):
    """Tangent arc for a 90 degree elbow. p is the intersection of the axes."""
    center=Vector(p)-U*r+V*r
    for i in range(n+1):
        t=pi*i/(2*n)
        yield center+r*(sin(t)*U-cos(t)*V), cos(t)*U+sin(t)*V

def elbow(w,p,U,V,r,d,finish,n=5):
    sweep(w,bend(p,U,V,r,n),d,finish,8)

def truss_returns(w):
    """Sun picks out return lines, cage and outriggers at the north trestle."""
    for x,y in GANTRIES:
        e=1 if x>0 else -1
        # Three return bends sheltered behind the outriggers. L03 and LOOK 01.
        for j in range(3):
            u=x+e*(-1.16+1.1*j)
            q=Vector((u,y+.01,Z+11.47-.32*j))
            p=q+Vector((0,3.62,0))
            d=(.32,.29,.226)[j]
            finish=('lag','zinc','tin')[j]
            r=.40-.045*j
            a=Vector((0,1,0))
            w.pipe(q-1.13*UP,q-r*UP,d,finish)
            elbow(w,q,UP,a,r,d,finish)
            w.pipe(q+r*a,p-r*a,d,finish)
            elbow(w,p,a,-UP,r,d,finish)
            w.pipe(p-r*UP,p-2.46*UP,d,finish)
            elbow(w,p-2.46*UP-r*UP,-UP,-a,r,d,finish)
            w.pipe(p-2.46*UP-r*UP-a*r,p-2.46*UP-r*UP-.68*a,d,finish)
            for k in (.83,2.58):
                w.pipe(q+k*a,q+(k+.132)*a,d+.126,'steel')
                w.pipe(q+(k+.13)*a,q+(k+.182)*a,d+.09,'tin')
            for h in (.8,2.08):
                w.pipe(p-h*UP,p-(h+.125)*UP,d+.083,'old')
        for off in (-1.85,1.85):
            u=x+off
            w.beam((u,y+2.73,Z+10.49),(u,y+.92,Z+12.43),.124,'steel')
            w.beam((u,y-1.09,Z+12.53),(u,y+2.81,Z+12.53),.25,'zinc',.059)
            w.box((u,y+2.7,Z+1.01),(.386,.384,2.04),'steel')
            w.box((u,y+2.7,Z+.127),(.76,.82,.256),'mix')
            w.beam((u,y+2.74,Z+11.03),(u,y+3.53,Z+10.03),.135,'lead')
        for h in (6.29,9.3,11.81):
            w.beam((x-1.94,y+2.71,Z+h),(x+1.94,y+2.71,Z+h),.154,'steel')
        w.beam((x-2.,y+1.54,Z+12.5),(x+2.,y+1.54,Z+12.5),.145,'zinc')
        w.beam((x-1.85,y+2.7,Z+.27),(x+1.85,y+2.7,Z+2.95),.142,'steel')
        # Open guard hoop on the ladder. It projects past the stringer.
        for j in range(7):
            t=Z+3.2+1.24*j
            for k in range(6):
                def loop(k):
                    return (x+e*(3.38+.73*sin(pi*k/6)),y-2.16+.397*cos(pi*k/6),t)
                w.beam(loop(k),loop(k+1),.04,'zinc',.082)
            if j==0:
                for k in (1,3,5):
                    w.beam(loop(k),Vector(loop(k))+1.24*6*UP,.053,'steel')
        # Loops fastened to the side, kept down off the walking surfaces.
        p0=(x+2.34*e,y-3.04,Z+7.52)
        p1=(x+.01,y-3.05,Z+7.49)
        for p in (p0,p1):
            w.box(p,(.21,.32,.33),'lead')
        for i in range(2):
            jumper(w,'Trestle_lead',p0,p1,.29+.12*i,.072+.011*i,SEED+int(x)+i)
    w.flush('Return_pipework')

def east_riser(w):
    """Intermediate landings and the short return platform on the east riser."""
    for i,h in enumerate((4.45,8.96,12.17,15.09)):
        z=Z+h
        x=25.14
        w.box((x,10.2,z-.092),(1.41,3.26,.177),'lead')
        w.box((x+.62,10.2,z+.04),(.13,3.29,.17),'zinc')
        rail(w,(x+.621,8.66,z),(x+.621,11.74,z),'zinc')
        for sign in SIDES:
            y=10.2+sign*1.40
            rail(w,(24.52,y,z),(x+.64,y,z),'steel')
            w.beam((24.48,y,z-1.23),(x+.49,y,z-.143),.128,'steel')
            w.box((24.48,y,z),(.48,.329,.49),'old')
        if i in (1,2):
            w.box((25.27,11.14,z+.48),(.65,.63,.964),'cab')
            w.box((25.27,11.14,z+.957),(.71,.7,.103),'zinc')
    for x in (24.69,25.41):
        w.beam((x,11.94,Z),(x,11.94,Z+16.18),.079,'steel')
        for h in (1.94,4.45,7.51,8.96,12.17,15.09):
            w.beam((x,11.68,Z+h),(x,12.,Z+h),.084,'zinc')
    for k in range(48):
        z=Z+.306*k+.248
        w.beam((24.64,11.94,z),(25.46,11.94,z),.061,'zinc')
    # Pressure stubs at the feed header, dark gap below kept open.
    for k in range(N_FEEDS):
        y=9.15+.41*k
        h=2.-.4*k
        x=21.92+.36*k
        for f in (.41,.83):
            u=20.63+f*(x-20.63)
            w.pipe((u,y,h),(u+.126,y,h),.431,'steel' if f>.8 else 'tin')
        w.box((x,y,Z+.16),(.401,.397,.35),'steel')
    w.flush('East_riser')

def pressure_rack(w,i,y):
    """Branch off the ceiling header into a low frame on two grouted feet."""
    reach=57.+3.*HEADWALL[i]
    ht,space,diam=RISERS[i]
    for j,dz in enumerate(DELIVERIES):
        t=y-1.73+space*j
        u=Vector((reach,t,G))
        z=G+dz
        if j:w.pipe((reach,y-1.73,z),(reach,t,z),.21,'old')
        d=diam if j!=2 else .151
        paint='slate' if i in DEEP or j==0 else 'steel'
        if i==3 and j==1:paint='cab'
        w.pipe(u+dz*UP,u+.17*UP,d,paint)
        w.pipe(u+(dz-.83)*UP,u+(dz-.51)*UP,d+.086,'old')
        sh=.97+.154*j+.085*(i%3)
        w.pipe(u+sh*UP,u+(sh+.27)*UP,d+.144,'rust' if i==j else 'lead')
        w.pipe(u+.064*UP,u+.27*UP,.43,'steel')
        # Short service tees facing into the apron, with blank plates.
        if j==1 or (j==2 and i in (1,4)):
            h=sh+.125
            w.pipe((reach,t,G+h),(reach+.44,t,G+h),.162,'old')
            w.pipe((reach+.41,t,G+h),(reach+.52,t,G+h),.34,'steel',10)
            w.pipe((reach+.519,t,G+h),(reach+.573,t,G+h),.309,'lead',10)
        # Hold-down clips over the bearer and a pair of large split collars.
        w.pipe(u+(ht-.088)*UP,u+(ht+.093)*UP,d+.096,'steel')
        if j==1:
            for k in (ht-1.02,ht-.84):
                w.pipe(u+k*UP,u+(k+.098)*UP,d+.162,'old' if i!=3 else 'zinc')
    x=reach-.191
    t0,t1=y-2.09,y-1.43+2*space
    for t in (t0,t1):
        w.box((x,t,G+.136),(.377,.33,.184),'old')
        w.beam((x,t,G+.18),(x,t,G+ht),.113,'lead')
    w.beam((x,t0-.085,G+ht),(x,t1+.085,G+ht),.167,'steel' if i!=5 else 'old')
    if i in (1,4,5):
        w.beam((x,t0,G+2.07),(x,t1,G+2.07),.172,'old')
        w.beam((x,t0,G+2.11),(x,t1,G+ht),.082,'lead')
        if i!=4:
            w.box((reach+.29,t1-.29,G+2.21),(.38,.67,.89),'steel')
            w.box((reach+.485,t1-.29,G+2.21),(.044,.58,.76),'old')
            w.box((reach+.213,t1-.29,G+2.67),(.62,.77,.073),'lead')
            w.pipe((reach+.23,t1-.54,G+2.69),(reach+.23,t1-.54,G+8.9),.097,'slate')
    for q in (54.82,reach):
        w.beam((q,y-2.05,G+6.106),(q,y-1.45,G+6.106),.14,'steel')
        w.beam((q,y-2.,G+6.07),(q,y-2.,G+8.93),.098,'old')

def terminal(w):
    """Just the frontage of the storage/terminal rooms. No false opening."""
    for e in SIDES:
        w.box((e*55.9,26.,G-.032),(14.9,34.1,.221),'curb')
        for i in range(NBAYS):
            y=SOUTH+(i+.5)*BAY
            # Shutter rails and pressed doors in the terminal and gas header bays.
            shade='slate' if i in DEEP else 'steel'
            x=e*(51.33 if e>0 else 51.04)
            w.box((x,y,G+3.24),(.229,4.51,6.32),'line')
            w.box((x+e*.12,y,G+3.11),(.12,4.09,5.97),shade)
            for j in range(11):
                w.box((x+e*.211,y,G+.5+j*.493),(.066,4.1,.086),'lead')
            for off in (-2.165,2.165):
                w.box((x+e*.192,y+off,G+3.21),(.21,.14,6.28),'steel')
            w.box((x+e*.32,y,G+6.315),(.67,4.55,.45),'old')
            w.box((e*56.74,y-BAY*.479,G+.155),(11.9,.166,.233),'soot')
            w.box((e*60.95,y,G+.096),(.4,BAY-.41,.058),'stone')
            if e<0:continue
            pressure_rack(w,i,y)
            # Local control and conduit. The sun never reaches the back ceiling.
            if i in (1,3,5):
                y1=y+2.09
                w.box((53.34,y1,G+1.68),(.46,.98,1.45),'lead')
                w.box((53.62,y1,G+1.68),(.12,.85,1.3),'old')
                w.pipe((53.42,y1,G+2.39),(53.42,y1,G+8.68),.143,'steel')
            if i in (1,2,4):
                u=y-.5*BAY+.14
                p=Vector((62.73,u,G+.24))
                w.pipe(p,p+UP*8.64,.157,'old')
                for k in (.33,3.4,6.47):
                    w.box((62.65,u,G+k),(.431,.21,.143),'steel')
                w.box((62.65,u,G+1.62),(.374,.37,.547),'lead')
        # Bolt-on vertical fins and door lintels cast actual pockets of shade.
        for j,y in enumerate((SOUTH+.21,NORTH-.21)):
            for i in range(6):
                w.box((e*(55.+i*.953),y,G+4.56),(.133,.22,8.93),'soot')
            if e>0:
                for x in (56.2,59.7):
                    w.box((x,y,G+4.93),(2.08,.36,2.45),'lead')
                    for k in range(9):
                        w.box((x,y+(.21 if j==0 else -.21),G+4.02+k*.238),
                              (1.87,.14,.12),'old' if k<7 else 'steel')
                p=Vector((61.74,y+(.06 if j==0 else -.06),G+2.91))
                w.pipe(p,p+6.*UP,.22,'lead')
                w.pipe(p-.37*UP,p,.39,'old')
                w.pipe(p-.36*UP,p-1.96*UP,.215,'steel')
    w.flush('Room_frontage')

def coping_hardware(w):
    # Bring the weep pans through the face. Old mineral tracks below five of them.
    r=BAY_MAX[2]
    for i in range(NBAYS):
        y=SOUTH+BAY*(i+.5)
        for j in range(3 if i!=1 else 0):
            a=y+w.rng.uniform(-.141,.141)
            for k in range(1,7):
                x=63.287+j*.001
                z=r-.41-(.053+.014*(i%3))*k
                c=a+w.rng.uniform(-.022,.022)
                b=w.rng.uniform(.018,.092)*(1.-k*.081)
                if k>1:
                    s._ground_face(w,'grit' if j else 'mix',
                                   (x,c-b,z),(x,c+b,z),(x,ca+ba,za),(x,ca-ba,za))
                ca,ba,za=c,b,z
    # Capped breather ducts and a service step at the back edge of the roof.
    for i,y in enumerate(BREATHER_Y):
        h=(.57,1.06,.72,.69,.89)[i]
        u=51.12 if i<2 else 50.42
        p=Vector((u,y,Z-(u-CREST)*3./(63.-CREST)))
        w.box(p,(.966,.892,.36),'curb')
        w.pipe(p,p+h*UP,.54,'lead',10)
        w.pipe(p+(h-.23)*UP,p+(h-.13)*UP,.65,'zinc',10)
        w.pipe(p+h*UP,p+(h+.13)*UP,.788,'cab',10)
    w.flush('Vault_breathers')

def trim_members(key,test):
    """Only whole stock pieces in this package's private copy of the mesh."""
    import bmesh
    obj=_part(key)
    m=obj.data if obj.data.name.startswith('MOUND_') else _copy_part(key)
    indices=[k for a,b,n,i in _groups(m) if test(a,b,n) for k in range(i,i+n*2)]
    if not indices:return
    bm=bmesh.new()
    bm.from_mesh(m)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm,geom=[bm.verts[k] for k in indices],context='VERTS')
    bm.to_mesh(m)
    bm.free()
    m.update()

def detour(w,p,d,finish):
    """Form the pipe around a floodlight pedestal with two 30 degree offsets.
    Stitch the rings at the bends. Their XZ sections match the long pipes.
    """
    run=1.53
    dist=.46
    for j in range(2):
        a=p+Vector((0,(-1 if not j else 1)*(run+.04),0))
        w.pipe(a-.06*Vector((0,1,0)),a+.06*Vector((0,1,0)),d+.083,'steel',10)
    path=[]
    # Tangent then a variable-curvature bend, straight between the two bends.
    for j in range(9):
        t=j/8.
        dy=run-.32
        path.append((dist*t*t*(3.-2.*t),dy*t-run,dist*6.*t*(1.-t)/dy))
    path+=[(x,-y,-slope) for x,y,slope in reversed(path)]
    samples=((p+Vector((x,y,0)),Vector((slope,1,0)).normalized()) for x,y,slope in path)
    sweep(w,samples,d,finish)

def crossovers(w):
    """Keep stairs clear. Duct under the southern landing, expansion bends north."""
    def trim_rail(a,b,n):
        return (abs(abs(a.x)-48.)<.003 and abs(a.x-b.x)<.003 and
                -21.01<=a.y<57.01 and abs(a.z-Z)<1.05)
    def cut_pipe(a,b,n):
        if not 45.5<abs(a.x)<47.6 or abs(a.z-Z)>1.7:return False
        # Long tube and run couplings, no changes to nearby transfer lines.
        if n==10 and abs(a.z-Z-1.48)<.003:
            return abs(abs(a.y-b.y)-98.)<.003 or abs(a.y-b.y+.147)<.003
        if n!=4 or not 45.5<abs(b.x)<47.6:return False
        return abs(a.y-b.y)<.003 and abs(a.y-STAIR_Y[0])<1.84
    trim_members('Earthworks.Galvanized',trim_rail)
    for part in ('Oxidized','Galvanized','Lagging'):
        trim_members('Services.'+part,cut_pipe)
    north,south=STAIR_Y[1],STAIR_Y[0]
    Y=Vector((0,1,0))
    for side in SIDES:
        for a,b in ((-21.,south-1.09),(south+1.09,north-1.09),(north+1.09,57.)):
            rail(w,(side*48.,a,Z),(side*48.,b,Z),'zinc',1.04,2.18,False)
        for sign in SIDES:
            y=south+sign*1.68
            w.box((side*46.52,y,Z+.08),(2.233,.83,.18),'mix')
            w.box((side*46.52,y,Z+.182),(2.11,.714,.044),'steel')
            w.box((side*47.96,north+sign*1.09,Z+.15),(.24,.17,.32),'curb')
            y=north+sign*1.97
            w.box((side*46.52,y,Z+.12),(2.3,.556,.26),'curb')
            for off in (-1.,1.):
                w.beam((side*46.52+off,y,Z),(side*46.52+off,y,Z+3.15),.126,'lead')
                w.beam((side*46.52+off,y,Z+2.19),
                       (side*46.52+off*.38,y,Z+2.91),.103,'old')
            w.box((side*46.52,y,Z+2.94),(2.18,.215,.196),'steel')
        # Checker-plate cover over the buried bank between the landing drains.
        w.box((side*46.52,south,Z+.039),(2.26,2.42,.083),'old')
        start=-44. if side>0 else -38.
        px,py=base.POLES[3 if side>0 else 2]
        for j,(d,finish) in enumerate(((.47,'lead'),(.24,'lag'),(.34,'zinc'))):
            x=side*46.52+(j-1)*.63
            z=Z+1.48
            top=Z+3.37+.175*j
            r=.38
            def P(y,h=z):return Vector((x,y,h))
            for sign in SIDES:
                a=P(south+sign*1.68)
                elbow(w,a,-sign*Y,-UP,r,d,finish)
                w.pipe(a-r*UP,a-1.31*UP,d,finish,10)
                w.pipe(a-1.27*UP,a-1.04*UP,d+.125,'lead',10)
                b=P(north+sign*1.61)
                elbow(w,b,-sign*Y,UP,r,d,finish)
                w.pipe(b+r*UP,b+(top-z-r)*UP,d,finish,10)
                elbow(w,b+(top-z)*UP,UP,-sign*Y,r,d,finish)
                w.pipe(b+.612*UP,b+.755*UP,d+.092,'old',10)
            w.pipe(P(north-1.61+r,top),P(north+1.61-r,top),d,finish,10)
            for y0,y1 in ((start,south-1.68-r),(south+1.68+r,north-1.61-r),
                          (north+1.61+r,start+98.)):
                bend=abs(px-x)<.35 and y0<py<y1
                if bend:
                    w.pipe(P(y0),P(py-1.53),d,finish,10)
                    detour(w,P(py),d,finish)
                    w.pipe(P(py+1.53),P(y1),d,finish,10)
                else:w.pipe(P(y0),P(y1),d,finish,10)
                for k in range(12):
                    y=start+8.83*k+.28*j
                    if bend and abs(y-py)<1.86:continue
                    if y0<y<y1-.32:
                        w.pipe(P(y),P(y+.147),d+.116,'steel',10)
                        w.pipe(P(y+.147),P(y+.221),d+.138,'zinc',10)
            w.pipe(P(start+98.),P(start+98.,Z+.08),d,'old',10)
    w.flush('Service_crossovers')

def switchgear(w):
    """Vent louvres, unmarked blast doors, switch panels and ridge details."""
    for i,(x,y,a,b,h) in enumerate(HUTS):
        top=Z+h
        side=x+.5*a
        # Keep clear of the riser clump directly in front of the southern hut.
        q=x-a*.21
        door=min(2.23,h-.21)
        w.box((q,y-.044,Z+door*.5),(.965,.102,door),'line')
        w.box((q,y-.095,Z+door*.5),(.864,.073,door-.16),'old' if i!=1 else 'cab')
        w.box((q,y-.20,Z+door+.02),(1.36,.44,.078),'zinc')
        w.box((q+.313,y-.147,Z+.974),(.078,.103,.321),'tin')
        for t in (.25,.72):
            w.box((q-.392,y-.147,Z+door*t),(.128,.123,.182),'steel')
        if i!=1:
            for n in range(4):
                xx=x+.13*a+.221*n
                w.pipe((xx,y-.104,Z+.22),(xx,y-.104,top-.28-.21*n),.118,'zinc')
                w.pipe((xx,y-.104,top-.28-.21*n),(xx,y+.24,top-.28-.21*n),.12,'old')
                w.pipe((xx,y-.104,Z+.11),(xx,y-.104,Z+.33),.164,'lead')
                if n==3:w.box((xx,y-.152,Z+1.26),(.49,.33,.69),'cab')
        # Smooth panels on the shared hut carry louvres and a high drip flashing.
        for j in range(3):
            yy=y+b*.25*(1+j)
            x1=side+.085
            cy=Z+h*.51
            width=.157*b
            height=h*.62
            w.box((x1,yy,cy),(.095,width,height),'lead')
            w.box((x1+.036,yy,cy+height*.51),(.335,width+.22,.116),'tin')
            w.box((x1+.036,yy,cy-height*.51),(.196,width+.11,.085),'steel')
            for k in range(10):
                t=cy+height*(k-4.5)/10
                mat='cab' if (i,j)==(2,1) else 'zinc' if j==0 else 'old'
                w.box((x1+.068,yy,t),(.137,width-.057,height*.052),mat)
            for sign in SIDES:
                w.box((x1+.028,yy+sign*width*.5,cy),(.156,.065,height),'old')
        w.box((side-.16,y+b-.074,Z+h*.5),(.239,.28,h+.176),'steel')
        w.box((x,y-.012,Z+.132),(a+.16,.25,.276),'curb')
        # Tight bends into the roof slab and bolted exhaust cap.
        p=Vector((x+a*.35,y+.37*b,top+.041))
        z=(.61,.5,.83)[i]
        w.pipe(p,p+UP*z,.282,'old',10)
        w.pipe(p+UP*(z-.24),p+UP*(z-.066),.336,'line',10)
        w.pipe(p+UP*(z-.084),p+UP*(z+.035),.532,'tin',10)
        q=p+Vector((0,.19*b,0))
        w.pipe(q,q+.461*UP,.204,'steel')
        w.pipe(q+.417*UP,q+.511*UP,.341,'old')
        for sign in SIDES:
            w.box((x+.5*sign*a,y+b*.5,top-.03),(.26,b+.27,.108),'cab')
        if i==2:
            for v in (-.34,.34):
                w.pipe((x-.5*a-.147,y+v+2.,Z),(x-.5*a-.147,y+v+2.,top+.87),.082,'zinc')
            for k in range(13):
                t=Z+.23+k*.267
                w.beam((x-.5*a-.147,y+1.67,t),(x-.5*a-.147,y+2.33,t),.059,'old')
    w.flush('Switchgear',.008)

def metal_finish(mat):
    """Galvanized members vary by heat. Local damp collects below the bands."""
    q=Finish(mat)
    r=q.geo.outputs['Random Per Island']
    flow=q.noise((1.73,1.56,.41),4,.62)
    dot=q.noise(4.7,2,.63)
    coarse=q.noise((.23,.17,.63),3,.61)
    aged=q.gain(flow,.29,q.gain(r,.33,q.gain(coarse,.23,q.mul(dot,.15))))
    basecolor=tuple(mat.diffuse_color)
    drift=q.span(aged,.16,.83,.58,1.21)
    coat=q.mix(.91,basecolor,drift,'MULTIPLY')
    # A few ferric flecks on the oldest members.
    old=q.span(q.gain(flow,.7,q.mul(r,.3)),.638,.788,0.,.44)
    coat=q.mix(old,coat,'81563C')
    wet=q.span(q.gain(coarse,.58,q.mul(dot,.42)),.55,.691)
    coat=q.mix(q.mul(wet,.17),coat,'272724')
    rough=q.gain(dot,.41,q.gain(wet,-.193,mat.roughness-.205))
    q.complete(coat,rough,dot,.0014)

def cast_edges(w):
    """Casting marks and grit gather near the foot of the piers and risers."""
    for key in ('curb','edge','plug','mix','soot'):
        m=w.mat[key]
        q=Finish(m)
        original=q.bs.inputs['Base Color'].links[0].from_socket
        grain=q.noise((1.75,2.06,.337),4,.66)
        spores=q.noise((.45,.42,.93),4,.67)
        streak=q.noise((4.13,3.28,.482),3,.64)
        cloudy=q.gain(grain,.48,q.gain(streak,.27,q.mul(spores,.25)))
        trace=q.span(cloudy,.30,.73,.575,1.236)
        pigment=q.mix(.92,original,trace,'MULTIPLY')
        dark=q.span(q.gain(grain,-2.18,q.z),G-1.2,G+.08,.72,0.)
        pigment=q.mix(dark,pigment,'594B3A')
        pigment=q.mix(q.span(grain,.29,.39,.24,0.),pigment,'8A6F52')
        q.complete(pigment,q.span(spores,.28,.72,.58,.9),cloudy,.0045)

def plant_finishes(w):
    """MOUND-only material copies, including the fixed heads and shielded rooms."""
    originals={}
    for name in ('Services.Oxidized','Services.Galvanized','Services.Lagging',
                 'Services.Fittings','Services.Safety','Earthworks.Galvanized',
                 'Earthworks.Oxidized','Earthworks.Lagging','Earthworks.Fittings'):
        mesh=_part(name).data
        if not mesh.name.startswith('MOUND_'):mesh=_copy_part(name)
        m=mesh.materials[0]
        if m not in originals:
            copy=m.copy()
            copy.name='MOUND_Yard_'+m.name.rsplit('.',1)[-1]
            metal_finish(copy)
            originals[m]=copy
        mesh.materials[0]=originals[m]
    for key in ('zinc','steel','tin','lag','cab','old','lead','new','slate'):
        metal_finish(w.mat[key])

def guard_wire(w):
    """Retain the 7 m poles. Reeve two steel catenaries through their eyes."""
    import sim
    def wire_test(a,b,n):
        return (abs(abs(a.x)-28.96)<.002 and abs(b.x-a.x)<.002 and
                abs(b.y-a.y-7.)<.002 and a.y<LIP and n==4)
    for part in ('Galvanized','Oxidized'):
        trim_members('Services.'+part,wire_test)
    rng=Random(SEED+84)
    for side in SIDES:
        for j in range(N_SPANS):
            y=LIP-7.*(j+1)
            h=Z+PITCH*(y-LIP)
            x=side*28.96
            for ht,d,m in ((1.12,.059,'zinc'),(.48,.044,'steel')):
                sag=rng.uniform(.010,.023) if ht>1. else rng.uniform(.016,.027)
                length=math.hypot(7.,7.*PITCH)*(1.+8./3.*sag*sag)
                points=sim._catenary(7.,7.*PITCH,length,7)
                # Pentagonal section, no overlaps or end caps between spans.
                v,f=w.batch.setdefault(m,([],[]))
                for i,(yy,z) in enumerate(points):
                    a=len(v)
                    v.extend((x+.5*d*sin(k*tau/5),y+yy,h+ht+.5*d*cos(k*tau/5))
                             for k in range(5))
                    if i:
                        for k in range(5):
                            f.append((a-5+k,a-5+(k+1)%5,a+(k+1)%5,a+k))
                if j%8==0 or j==N_SPANS-1:
                    w.box((x,y,h+ht),(.145,.273,.126),'old')
            w.box((x,y,h+.092),(.245,.21,.19),'curb')
    w.flush('Ramp_safety_cable')

def handwheel(w,p,d,m='rust'):
    c=Vector(p)
    a=c+Vector((d*.5,0,0))
    for k in range(1,13):
        b=c+Vector((.5*d*cos(tau*k/12),.5*d*sin(tau*k/12),0))
        w.beam(a,b,.053,m)
        if k%4==0:w.beam(c,b,.043,m)
        a=b
    w.pipe(c-.125*UP,c+.045*UP,.116,'steel')

def pipe_shoes(w):
    """Sleeper shoes, insulated bands and two changeovers on the upper approach."""
    rng=Random(SEED+163)
    for e in SIDES:
        for j in range(N_SLEEPERS+6):
            y=LIP-8.5*j if j<N_SLEEPERS else LIP+4.86*(1+j-N_SLEEPERS)
            h=Z+min(0.,y-LIP)*PITCH
            # Existing plate is the stop for the first pipe, higher outer
            # lines need a two-step bearing and a gusset at the cantilever.
            for i in (1,2):
                x=e*(30.+.71*i)
                w.box((x,y,h+.322+.056*(i-1)),(.42,.141,.145+.12*(i-1)),'steel')
            if j<N_SLEEPERS:
                w.beam((e*30.,y,h-.339),(e*31.51,y,h+.223),.092,'old')
                w.box((e*30.,y,h-.194),(.51,.404,.35),'curb')
            else:
                w.box((e*30.71,y,h+.16),(1.96,.21,.34),'old')
            if j%3==1 or j==0 or j==26:
                for i in range(3):
                    x=e*(30.+.71*i)
                    dx=rng.uniform(-.91,-.43)
                    z=h+.34+.12*i+PITCH*dx*(y<LIP)
                    p=Vector((x,y+dx,z))
                    u=Vector((0,.27,PITCH*.27 if y<LIP else 0))
                    w.pipe(p,p+u,.315,'old' if j%4 else 'tin')
                    w.pipe(p+.52*u,p+.7*u,.345,'zinc')
        for y in (-23.,LIP-224.):
            h=Z+min(0.,y-LIP)*PITCH
            for i in range(3):
                x=e*(30.+.71*i)
                p=Vector((x,y,h+.34+.12*i))
                w.pipe(p,p-.41*UP,.264,'steel')
                bottom=h+.068 if y>-40 else h+.03-.2566*(abs(x)-29.)+.068
                w.pipe(p-.33*UP,(x,y,bottom),.21,'old')
                w.box((x,y,bottom),(.61,.536,.198),'mix')
        for ix,y in enumerate(CHANGEOVERS):
            h=Z+(y-LIP)*PITCH
            p=Vector((e*32.33,y,h))
            # Bed the low outboard edge too. The concrete falls 26 cm per metre.
            w.box(p-.815*UP,(1.53,2.43,.79),'curb')
            for j in range(2):
                q=p+Vector((0,.9*j-.46,.57-.28*j))
                w.pipe(q-1.025*UP,q,.322,'steel')
                u=Vector((q.x,q.y,h-.421))
                w.pipe(u,u+.09*UP,.513,'lead',10)
                w.pipe(u+.09*UP,u+.16*UP,.463,'old',10)
                w.pipe(q-.28*UP,q+.06*UP,.462,'zinc')
                w.pipe(q+.03*UP,q+.27*UP,.118,'old')
                handwheel(w,q+.297*UP,.546,'rust' if ix==j else 'old')
                tee=Vector((e*31.42,q.y,q.z))
                w.pipe(q,tee,.18,'old')
                w.pipe(tee-.044*UP,(tee.x,tee.y,h+.58+(q.y-y)*PITCH),.18,'steel')
            w.box((e*31.63,y+.76,h+.13),(.76,.59,1.116),'old')
            w.box((e*32.027,y+.76,h+.159),(.054,.48,.814),'zinc')
            w.box((e*32.07,y+.61,h+.274),(.04,.072,.176),'lead')
            w.box((e*31.63,y+.76,h+.69),(.878,.711,.079),'tin')
    w.flush('Ramp_shoes')

def rack_service(w):
    """Two working positions beside the valve spindles. A short open grate
    with an outboard rail protects the exposed lip and drains to the batter.
    """
    for side in SIDES:
        for y in CHANGEOVERS:
            h=Z+(y-LIP)*PITCH-.42
            def pt(x,dy,dz=0.):return Vector((side*x,y+dy,h+dz))
            for dy in (-1.07,1.07):
                w.beam(pt(32.81,dy,-.081),pt(34.17,dy,-.081),.134,'old',.178)
                w.beam(pt(33.,dy,-.649),pt(34.07,dy,-.101),.112,'steel')
                w.beam(pt(32.985,dy,-.719),pt(32.985,dy,-.03),.121,'lead')
            for j in range(11):
                x=33.17+j*.089
                w.beam(pt(x,-1.12),pt(x,1.12),.057,'steel' if j%3 else 'old',.072)
            rail(w,pt(34.111,-1.12),pt(34.111,1.12),'old',1.048,2.3)
            for sign in SIDES:
                w.beam(pt(34.11,sign*1.12,.995),pt(33.71,sign*1.12,.995),.077,'zinc')
                w.beam(pt(33.71,sign*1.12,.995),pt(33.71,sign*1.12,-.065),.065,'old')
        # Fastening rings on the ends of replacement jackets. The clamp
        # sits clear of the other two, uninsulated tubes.
        for k,(y,L,paint) in enumerate(SPLICES):
            def pipe(t):
                q=y+t
                return Vector((side*31.42,q,Z+.58+(q-LIP)*PITCH))
            w.pipe(pipe(0),pipe(L),.257,paint,10)
            for t in (.012,L-.126):
                w.pipe(pipe(t),pipe(t+.117),.324,'old' if k!=2 else 'tin',10)
                w.box(pipe(t+.061)+.153*UP,(.192,.101,.075),'lead')
    w.flush('Ramp_maintenance')

def attachments(w):
    """Hangers, branch manifolds and isolation spindles grouped at the headers."""
    for e in SIDES:
        for i,y in enumerate(HEADER_Y):
            if e<0 and i==0:y=-36.42
            x=46.52*e
            # Local battery rises above the curb. White lagging cut back at valves.
            h=Z+1.48
            for j in range(2 if i!=1 else 3):
                p=Vector((x+.63*(j-1),y+.66*j,h))
                H=(.46,.83,.65)[j]+(.37 if i==2 else .21)
                w.pipe(p,p+H*UP,.17,'zinc')
                w.pipe(p+.17*UP,p+.37*UP,.34,'steel')
                w.pipe(p+(H-.23)*UP,p+(H-.091)*UP,.318,'old')
                handwheel(w,p+(H+.033)*UP,.45,
                          'ochre' if i==1 and j==1 else 'rust' if j==1 else 'old')
                v=Vector((0,.139,0))
                for sign in SIDES:
                    t=p+.29*sign*Vector((0,1,0))
                    w.pipe(t,t+v*sign,(.58,.338,.448)[j],'old')
            w.box((x+.22*e,y+.41,Z+.57),(.96,.71,1.13),'steel')
            w.box((x+.22*e,y+.41,Z+1.12),(1.06,.83,.077),'zinc')
        # Deep flashings where carrier pipes and service lines enter concrete.
        for y in (-6.,27.):
            w.box((e*48.3,y,Z+.279),(1.75,1.13,.555),'steel')
            w.box((e*48.3,y,Z+.565),(1.78,1.17,.062),'zinc')
            for yy in (y-.32,y,y+.32):
                w.pipe((e*47.01,yy,Z+.39),(e*47.36,yy,Z+.39),.265,'old')
    # Braces holding the short projecting ladder off the north switch room.
    x,y,a,b,h=HUTS[2]
    for t in (.43,2.,3.53):
        for v in (-.34,.34):
            w.beam((x-.5*a-.19,y+2.+v,Z+t),(x-.5*a+.02,y+2.+v,Z+t),.073,'old')
    w.flush('Isolations')

def deposit_mask():
    """Build one light, sparse RGB mask in plan, in metres, for the photographed
    east slopes. Red carries silt, green lime and pale wash, blue iron. This
    is dirt following the constructed fall lines and defects, baked once.
    No alpha planes, duplicated slopes, projection from camera or external file.
    """
    import numpy as np
    rng=Random(SEED+920)
    x0,y0,nx,ny,px=WASH_MAP
    data=np.zeros((ny,nx,4),dtype=np.float32)
    data[:,:,3]=1.
    def brush(a,b,start,end,area,level,fray=.15,tail=1.):
        dx,dy=b.x-a.x,b.y-a.y
        ln=math.hypot(dx,dy)
        dx/=ln
        dy/=ln
        pad=max(start,end)*1.9+.35
        i0=max(0,int((min(a.x,b.x)-pad-x0)*px))
        i1=min(nx,int((max(a.x,b.x)+pad-x0)*px)+1)
        j0=max(0,int((min(a.y,b.y)-pad-y0)*px))
        j1=min(ny,int((max(a.y,b.y)+pad-y0)*px)+1)
        if i1<=i0 or j1<=j0:return
        u=(np.arange(i0,i1,dtype='f')+.5)/px+x0-a.x
        v=(np.arange(j0,j1,dtype='f')[:,None]+.5)/px+y0-a.y
        t=np.clip((u*dx+v*dy)/ln,0.,1.)
        def field(k):
            vals=[rng.uniform(-1.,1.) for i in range(k)]
            return np.interp(t,np.linspace(0.,1.,k),vals)
        # A wandering centre and broken edges across two lengths of deposit.
        slow=field(7)
        fine=field(29)
        r=(start+(end-start)*t)*np.maximum(.15,1.+fray*(slow+fine))
        ds=(u*dx+v*dy)-t*ln
        dt=(v*dx-u*dy)+fray*r*(field(9)+.26*fine)
        feather=np.maximum(0.,1.-(ds*ds+dt*dt)/(r*r))
        density=level*(1.+(tail-1.)*t)*feather**1.55*(1.+.4*slow+.21*fine)
        dest=data[j0:j1,i0:i1,area]
        np.maximum(dest,density,out=dest)

    def run(zone,y,p0,p1,*args):
        brush(batter(zone,y,p0),batter(zone,y,p1),*args)

    # Dust collected at old filled joints, including seven still damp pieces.
    for zone,k in JOINTS:
        a,b=joint(zone,k,0.),joint(zone,k,1.)
        brush(a,b,.13,.35,0,rng.uniform(.13,.23),.27)
    for k,a,b in DAMP:
        zone,n=JOINTS[k]
        brush(joint(zone,n,a),joint(zone,n,b),.33,.53,0,.51,.42)
    for i,(k,t,width,span) in enumerate(PATCHES):
        zone,n=JOINTS[k]
        a,b=joint(zone,n,0),joint(zone,n,1)
        q=a.lerp(b,t)
        u=(b-a).normalized()
        v=Vector((0,width,0))
        brush(q,q+v,.21,.21,0,.34)
        brush(q+u*span,q+u*span+v,.18,.18,0,.22)
        brush(q+v,q+v+u*span,.13,.15,0,.27)
        brush(q+v*.58+u*span,q+v*.59+u*(span+2.54),width*.49,.24,1,.17,.37,.1)
    for k,(zone,y) in enumerate(DRAINS):
        for sign in SIDES:
            run(zone,y+.40*sign,0.,1.,.41,.73,0,.35,.24)
            run(zone,y+.61*sign,0.,rng.uniform(.29,.91),.12,.36,1,.51,.24,.22)
        for q,a,b in TAR:
            if k==q:run(zone,y,a,b,.88,.64,0,.53,.22)
    for i,(zone,y) in enumerate(SALTS):
        run(zone,y,.002,.39,.61,.98,0,.55,.22,.02)
        for k in range(6):
            station=y+rng.uniform(-.31,.31)
            run(zone,station,.003,rng.uniform(.15,.49),rng.uniform(.081,.2),
                rng.uniform(.08,.25),1,rng.uniform(.4,.86),.36,.18)
    for zone,y in OXIDE:
        run(zone,y,0.,.55,.38,.79,0,.53,.34,.23)
        for k in range(4):
            run(zone,y+rng.uniform(-.31,.31),0.,rng.uniform(.17,.57),
                rng.uniform(.12,.28),.094,2,rng.uniform(.42,.76),.32,.05)
    for zone,y in SAND:
        run(zone,y,.87,1.,.8,2.06,0,.38,.37)
        for k in range(5):
            run(zone,y+rng.uniform(-1.27,1.09),rng.uniform(.888,.972),1.,
                rng.uniform(.24,.88),rng.uniform(.6,1.26),1,rng.uniform(.28,.67),.34,1.42)

    for j in range(20):
        y=LIP-j*8.5
        # Water draining through the angle supports of the pipe rack.
        run('run',y,.017,rng.uniform(.06,.49),.21,.66,0,rng.uniform(.2,.43),.3,.05)
    # Little dark fans under weeps, and old lighter repairs in the buttresses.
    for z,y in (('run',-63.),('run',-117.),('run',-148.),
                ('pad',-31.),('pad',-25.),('pad',-3.1),('north',62.)):
        for j in range(rng.randint(4,12)):
            run(z,y+rng.uniform(-1.3,1.3),0.,rng.uniform(.05,.52),
                rng.uniform(.1,.33),rng.uniform(.18,.63),0,rng.uniform(.11,.41),.46,.15)
    # A little grit in the radial joints at the change of grade. Scattered
    # mineral traces below weathered fastenings on the side of the canopy.
    def shoulder(u,t):
        return Vector((29.+u*((CREST-29.)*(1.-t)+50.*t),
                       base.APRON_Y[0]*(1.-t)+LIP*t,0))
    for i in (2,4,5,6):
        c=i/7.
        brush(shoulder(c,.0),shoulder(c,.99),.27,.49,0,
              rng.uniform(.22,.48),.31,.52)
        for j in range(4):
            a=c+rng.uniform(-.017,.029)
            brush(shoulder(a,.008),shoulder(a,rng.uniform(.23,.91)),.135,
                  rng.uniform(.086,.413),1 if j==0 else 0,
                  rng.uniform(.154,.42),.35,.19)
    for i in (1,2,5):
        y=SOUTH+i*BAY
        for j in range(4):
            b=y+rng.uniform(-.45,.39)
            brush(Vector((CREST,b,0)),Vector((rng.uniform(56.,63.),b,0)),
                  .24,.54,0,rng.uniform(.13,.46),.38,.1)
    # Rust around the struts and the occasional heavier spill below the
    # grate, most readily seen low across the water in the opening.
    for i,y in enumerate(CHANGEOVERS):
        for j in range(14):
            yy=y+rng.uniform(-1.3,1.3)
            run('run',yy,.083+.063*i,rng.uniform(.24,.57),.17,
                rng.uniform(.12,.52),j%3 if j<5 else 0,rng.uniform(.17,.65),.37,.04)
    for j in (2,4,5,6,13,17,18):
        y=LIP-8.5*j
        for k in range(3):
            a=y+rng.uniform(-.17,.17)
            run('run',a,.03,rng.uniform(.15,.36),.224,.331,
                0 if k<2 else 2,rng.uniform(.36,.74),.45,.02)
    for zone,n in (('run',4),('run',10),('run',21),('pad',4),('north',9)):
        a=joint(zone,n,.12)
        b=joint(zone,n,.94)
        # Local disturbance, the edge of an older damp patch after drying.
        for j in range(5):
            offset=Vector((0,rng.uniform(-1.34,1.),0))
            brush(a.lerp(b,rng.uniform(.05,.65))+offset,b+offset,.58,
                  rng.uniform(.5,1.07),1 if j==0 else 0,.154,.45,.81)
    np.clip(data,0.,1.,out=data)
    pic=bpy.data.images.new('MOUND_Salt_and_fines',width=nx,height=ny,alpha=False,float_buffer=False)
    pic.colorspace_settings.name='Non-Color'
    pic.pixels.foreach_set(data.reshape(-1))
    pic.update()
    pic.pack()
    return pic

def weather(q,pigment,salt,wash,pic):
    x0,y0,nx,ny,px=WASH_MAP
    p=q.node('VectorMath',q.p,(-x0,-y0,0))
    p.operation='ADD'
    uv=q.scale(p.outputs[0],(px/nx,px/ny,1.))
    tex=q.node('TexImage',uv)
    tex.image=pic
    tex.extension='CLIP'
    mask=q.node('SeparateXYZ',tex.outputs[0]).outputs
    chipped=q.span(q.add(salt,wash),.67,1.33,.39,1.54)
    aged=q.mix(q.mul(chipped,mask[0]),pigment,(.208,.19,.17,1.),'MULTIPLY')
    aged=q.mix(q.mul(chipped,mask[1]),aged,'D2BFA0')
    return q.mix(q.mul(chipped,mask[2]),aged,'855530')

def firebrick(w):
    """Dark fired clay below the lip, three courses per existing recess joint."""
    wall=_copy_part('Lining')
    mat=wall.materials[0].copy()
    mat.name='MOUND_Kiln_brick'
    q=Finish(mat)
    xyz=q.node('SeparateXYZ',q.p)
    v=xyz.outputs[1]
    u=q.add(v,-LIP)
    h=q.add(q.z,-G)
    flat=q.node('CombineXYZ',u,h,0.).outputs[0]
    bond=q.node('TexBrick',flat,'624C3E','352E29','241F1B')
    bond.offset=.5
    bond.offset_frequency=2
    for name,value in (('Scale',1.),('Brick Width',.2492),('Row Height',.325/3),
                       ('Mortar Size',.0045),('Mortar Smooth',.016)):
        bond.inputs[name].default_value=value
    scorch=q.noise((.22,.064,.19),4,.63)
    ash=q.noise((.52,.18,.86),3,.62)
    grit=q.noise(6.,2,.59)
    dist=q.scalar('ABSOLUTE',v)
    through=q.span(dist,1.,56.,.61,.13)
    char=q.add(through,q.gain(scorch,.62,-.31))
    color=q.mix(char,bond.outputs['Color'],'1D1D1E')
    color=q.mix(q.span(ash,.38,.78,0.,.51),color,'48423A')
    uneven=q.gain(bond.outputs['Fac'],-.36,grit)
    q.complete(color,q.span(grit,.28,.68,.56,.87),uneven,.008)
    wall.materials[0]=mat
    _copy_part('Lining.001').materials[0]=mat
    # Dry invert, no water in the throat from this package.
    bottom=_copy_part('Invert')
    m=bottom.materials[0].copy()
    m.name='MOUND_Invert'
    q=Finish(m)
    trace=q.noise((.39,.075,.22),5,.69)
    grit=q.noise(2.6)
    color=q.mix(q.span(trace,.34,.70),'292624','665D51')
    q.complete(color,q.span(trace,.3,.7,.57,.78),grit,.009)
    bottom.materials[0]=m

def stone(w):
    """River gravel, flush compacted tracks and a strip of cropped median."""
    def pebble(m,low,high,depth):
        q=Finish(m)
        base_color=q.noise((.39,.094,.71),5,.62)
        aggregate=q.noise(8.45,2,.66)
        v=q.gain(base_color,.61,q.mul(aggregate,.39))
        q.complete(q.mix(q.span(v,.32,.68),low,high),
                   q.span(aggregate,.30,.71,.66,.92),aggregate,depth)
        return m
    stone=_copy_part('Earthworks.River stone')
    fresh=stone.materials[0].copy()
    fresh.name='MOUND_River_rock'
    stone.materials[0]=pebble(fresh,'886849','C7A479',.020)
    for key,colors in (('wear',('765C43','A48060')),('silt',('896B4C','AE8B66'))):
        pebble(w.mat[key],*colors,.009)
    road=_copy_part('Earthworks.Weathered path')
    m=road.materials[0].copy()
    m.name='MOUND_Compacted_shoes'
    road.materials.append(pebble(m,'7B644D','AC8867',.012))
    for f in road.polygons:
        c=f.center
        if c.y<LIP and f.normal.z>.98 and any(abs(abs(c.x)-x)<.1 for x in TRACK_X):
            f.material_index=len(road.materials)-1
    median=_copy_part('Earthworks.Median')
    m=median.materials[0].copy()
    m.name='MOUND_Median'
    q=Finish(m)
    patch=q.noise((.21,.067,.15),5,.64)
    tufts=q.noise(3.7)
    color=q.mix(q.span(patch,.34,.67),'544D32','878053')
    q.complete(color,q.span(tufts,.31,.66,.75,.95),tufts,.027)
    median.materials[0]=m

def hardstand_top(w):
    """Slabs on top, still at the exact ML footing elevation."""
    m=_part('Apron').data.materials[0].copy()
    m.name='MOUND_Float_finish'
    q=Finish(m)
    xy=q.node('SeparateXYZ',q.p).outputs
    X=q.scalar('ABSOLUTE',xy[0])
    Y=xy[1]
    dust=q.noise((.37,.089,.46),4,.64)
    grit=q.noise(1.9)
    cloud=q.noise(.079)
    pos=q.gain(cloud,.57,q.mul(grit,.43))
    color=q.mix(q.span(pos,.34,.67),'746F62','A59C8B')
    color=aggregate(q,color,dust)
    # Along the cut, heating and dirty equipment leave a narrow band of soot.
    distance=q.gain(dust,2.1,X)
    black=q.span(distance,base.LANE_ABS_X[0]+.16,base.LANE_ABS_X[0]+2.53,.76,0.)
    color=q.mix(black,color,'342E29')
    # Tire marks and compacted fines between the ramp end and the launcher.
    lanes=q.span(Y,base.APRON_Y[0],-13.5,.57,0.)
    marks=q.scalar('MINIMUM',q.scalar('ABSOLUTE',q.add(X,-TRACK_X[0])),
                   q.scalar('ABSOLUTE',q.add(X,-TRACK_X[1])))
    scuff=q.span(q.gain(dust,1.29,marks),.8,2.28)
    color=q.mix(q.mul(lanes,q.gain(scuff,-1.,1.)),color,'4F4337')
    q.complete(color,q.span(grit,.26,.75,.6,.86),grit,.004)
    for part in ('Apron','Apron.001','Lip return','Lip return.001','Lip return.002',
                 'Lip return.003'):
        _copy_part(part).materials[0]=m

def siding(w):
    """Continue the gauge around the quarter turn to the parked spare.
    The stock paths come out of the bend in the opposite order to the
    straight endpoints. Keep the two wheel tracks parallel after the turn.
    """
    spare=_part('Spare')
    along=Vector((1,0,0))
    def rails(a,b,n):
        return (n==4 and abs(a.x-49.)<.002 and abs(b.x-119.)<.002 and
                abs(abs(a.y-b.y)-2.*HALF_GAUGE)<.002)
    trim_members('Earthworks.Oxidized',rails)
    rails_mesh=_part('Earthworks.Oxidized').data
    for a,b,n,k in _groups(rails_mesh):
        if n==4 and abs(a.z-G-.1)<.002 and (a.y>=100.99 or
                (abs(abs(a.x)-HALF_GAUGE)<.002 and abs(b.y-101.)<.002)):
            for j in range(2*n):rails_mesh.vertices[k+j].co.z-=.013
    rails_mesh.update()
    for side in SIDES:
        p=Vector((49.,spare.location.y+side*HALF_GAUGE,G+.087))
        w.beam(p,p+70.*along,.15,'steel',.19)
        # Recessed track flange on each side, leaving a clean rolling face.
        w.beam(p-.01*UP,p+70.*along-.01*UP,.34,'old',.096)
        for k in range(23):
            q=p+along*(1.8+3.*k)
            for d in (-.151,.151):
                u=q+Vector((0,d,.008))
                w.box(u,(.29,.132,.084),'lead')
        # Small stop block beyond each last wheel.
        t=p+68.75*along
        w.box(t+UP*.229,(.51,.35,.49),'ochre')
        w.beam(t+.426*UP,t+.789*along,.16,'old')
    for part in ('Deflector','Spare'):
        target=_part(part)
        rotation=target.rotation_euler.to_matrix()
        def P(x,y,z):return target.location+rotation @ Vector((x,y,z))
        for side in SIDES:
            x=side*HALF_GAUGE
            for y in AXLES:
                # Axle caps, inner flanges and outboard cheek tied to bottom chord.
                w.pipe(P(x-.37*side,y,.5),P(x+.61*side,y,.5),.243,'steel',10)
                w.pipe(P(x-.195*side,y,.5),P(x-.147*side,y,.5),.731,'lead',16)
                w.pipe(P(x+.276*side,y,.5),P(x+.342*side,y,.5),.401,'old',12)
                w.beam(P(x+.38*side,y,.51),P(x+.75*side,y,.71),
                       .346,'ochre' if part=='Spare' else 'steel',.372)
    w.flush('Deflector_tracks')

def refractory(w):
    """Used wedge under the rocket and the uncoated steel spare in L08."""
    for name in ('Spare','Deflector'):
        part=_copy_part(name+'.Facing')
        m=part.materials[0].copy()
        part.materials[0]=m
        m.name='MOUND_'+name+'_face'
        q=Finish(m)
        # Break up the cast surface across and along the direction of flow.
        hot=name=='Deflector'
        streak=q.noise((2.1,.14,.17) if hot else (.12,1.19,.22),4,.67)
        cloud=q.noise(.285,5,.64)
        grains=q.noise(7.,3,.66)
        v=q.gain(streak,.42,q.gain(cloud,.35,q.mul(grains,.23)))
        coat=q.span(v,.351,.65)
        if hot:
            color=q.mix(coat,'121415','3D3935')
            carbon=q.span(q.gain(cloud,3.3,q.z),G+4.,Z+.73,.05,.64)
            color=q.mix(carbon,color,'121312')
        else:
            color=q.mix(coat,'CA9139','EDC34E')
            # The head fades in the sun. Darker seams along the rolled plate.
            color=q.mix(q.span(q.z,G+1.,Z,.01,.19),color,'FFE592')
            pos=q.node('SeparateXYZ',q.p).outputs[1]
            row=q.scalar('FRACT',q.gain(pos,1./1.9,.5/1.9))
            seam=q.span(row,.985,1.,0.,.31)
            color=q.mix(seam,color,'8B591E')
        q.complete(color,q.span(v,.34,.68,.49,.73),grains,.012 if hot else .002)

def single_members():
    """The four-corner loops in _pad_services revisit some members in reverse.
    Cull only identical sets of vertices within the same local mesh/material.
    Overlapping caps otherwise render black on the main pipe towers.
    """
    for part in ('Services.Galvanized','Services.Oxidized'):
        mesh=_part(part).data
        seen=set()
        mask=[]
        for a,b,n,start in _groups(mesh):
            key=tuple(sorted(tuple(round(v,4) for v in mesh.vertices[i].co)
                             for i in range(start,start+2*n)))
            mask.append(key in seen)
            seen.add(key)
        chosen=iter(mask)
        trim_members(part,lambda a,b,n:next(chosen))

def lagged_turns(w):
    """Use the five existing centrelines for radiused return bends. Fan the
    line ends so that the highest line drops furthest from the bridge.
    """
    def replace(a,b,n):
        if n!=10 or a.x<21.99 or min(a.y,b.y)<36.99:return False
        # Exactly the fifteen legs of the bright five-pipe bundle.
        for i in range(N_RETURNS):
            x=27.+.68*i
            z=-3.42-.54*i
            if abs(b.z-z)>.01:continue
            if (abs(a.x-x)<.01 and abs(a.y-42.)<.01 and abs(b.x-x)<.01
                and (abs(b.y-37.)<.01 or abs(b.y-42.)<.01)):return True
            if (abs(a.x-x)<.01 and abs(b.x-22.)<.01 and
                abs(a.y-37.)<.01 and abs(b.y-37.)<.01):return True
        return False
    def collar(a,direction,diameter,length,m):
        axis=.5*length*direction
        w.pipe(a-axis,a+axis,diameter,m,10)
    trim_members('Services.Lagging',replace)
    trim_members('Services.Galvanized',lambda a,b,n:
                 n==10 and abs(a.y-42.)<.002 and abs(b.y-42.)<.002 and
                 26.99<a.x<29.73 and abs(b.z-a.z-.17)<.002)
    X,Y=Vector((1,0,0)),Vector((0,1,0))
    for i in range(N_RETURNS):
        y=33.35+.613*i
        x=27.+.68*i
        z=-3.42-.54*i
        a,b,c,d=[Vector(v) for v in ((22.,y,z),(22.,37.,z),(x,37.,z),(x,42.,z))]
        path=[(Vector((22.,y,Z-.002)),UP)]
        for p,u,v in ((a,UP,Y),(b,Y,X),(c,X,Y),(d,Y,-UP)):
            path.extend(bend(p,u,v,.527,6))
        path.append((Vector((x,42.,Z-.002)),-UP))
        sweep(w,path,.45,'lag',12)
        collar(a-.685*UP,UP,.519,.094,'zinc')
        collar(d-.685*UP,UP,.521,.103,'cab' if i in (0,4) else 'zinc')
        collar(c-.728*X,X,.489,.112,'old' if i==1 else 'cab')
        collar(d-1.757*Y,Y,.473,.097,'cab')
        collar(Vector((22.,y,Z+.127)),UP,.557,.258,'steel')
        collar(Vector((x,42.,Z+.127)),UP,.597,.258,'steel')
    assembly=w.flush('Insulated_bends')
    for f in assembly.data.polygons:
        if f.material_index==0:f.use_smooth=True

def return_support(w):
    """Tie the five pale lagged lines north of the east gantry to a pipe bridge."""
    for y in (37.62,41.06):
        for x in (26.47,30.32):
            w.box((x,y,Z+.21),(.67,.63,.44),'curb')
            w.box((x,y,Z+.44),(.47,.48,.077),'steel')
            w.beam((x,y,Z+.41),(x,y,Z+5.47),.207,'old')
            w.beam((x,y,Z+4.1),(.5*(26.47+30.32),y,Z+5.42),.135,'zinc')
        for h in (.88,3.05,5.44):
            w.beam((26.41,y,Z+h),(30.41,y,Z+h),.216,'zinc',.172)
        # A stepped bearer under the drop and a sleeve on each riser.
        for i in range(N_RETURNS):
            x=27.+i*.68
            h=-3.42-.54*i
            w.beam((x,y,Z+5.41),(x,y,h-.23),.135,'old')
            w.box((x,y,h-.261),(.59,.31,.12),'steel')
            w.pipe((x,y-.139,h),(x,y+.13,h),.499,'tin',10)
    for x in (26.47,30.32):
        for h in (.88,3.05,5.44):
            w.beam((x,37.52,Z+h),(x,41.16,Z+h),.195,'zinc')
        w.beam((x,37.6,Z+.85),(x,41.08,Z+3.05),.118,'old')
        w.beam((x,41.06,Z+3.05),(x,37.62,Z+5.44),.105,'tin')
    for i in range(N_RETURNS):
        x=27.+i*.68
        for t in (1.08,3.48):
            w.pipe((x,42.,Z+t),(x,42.,Z+t+.18),.542,'old',10)
    # Tie the ladder stiles back to each intermediate landing.
    for x,y in GANTRIES:
        side=1 if x>0 else -1
        for h in (1.08,2.51,5.,7.53,10.06):
            for sign in SIDES:
                yy=y-2.16+sign*.31
                w.beam((x+side*3.39,yy,Z+h),(x+side*2.7,y-2.2,Z+h),.087,'steel')
    w.flush('Lagged_return_bridge')

def build():
    """Extend the existing pad once. Leave the camera, light and frame alone."""
    w=Works()
    # Shell, shadow pockets and access. bank_corrections first acquires
    # the service and batter meshes, then seats the existing members.
    arcade(w)
    cheeks(w)
    terminal(w)
    coping_hardware(w)
    bank_corrections(w)
    pipe_banks(w)
    landings(w)
    stairs(w)
    gantries(w)
    cabinets(w)

    # The three forms of concrete share a single immutable runoff map.
    sealing(w)
    drains(w)
    runoff(w)
    traffic(w)
    stone(w)
    firebrick(w)
    hardstand_top(w)
    pours(w)

    # All moving parts are keyed here. The cables are static catenaries.
    poles(w)
    observation(w)
    truss_returns(w)
    east_riser(w)
    crossovers(w)
    switchgear(w)
    plant_finishes(w)
    cast_edges(w)
    guard_wire(w)
    pipe_shoes(w)
    rack_service(w)
    attachments(w)

    # Trim after the routings are in place, before assigning subsets of
    # the stock mesh a different finish. The shared transforms never move.
    single_members()
    siding(w)
    refractory(w)
    stair_bearings(w)
    lagged_turns(w)
    return_support(w)
