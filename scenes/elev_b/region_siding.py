"""Quiet track, north face. All hardware is parked in world coordinates.

The longitudinal track datum is the mid-depth of the girder. An outboard
toothed strip sits alongside a flat bearing surface for the trolley wheels.
The moving beams are set OUTSIDE the two rows of pins, clear of both halves
of the car. The white car is the unkeyed shared build, with local repairs.

S1 sees the west roller lips, both registrations below the car, and the
cable against the gap south of the door. S2 sees the first 2.8 m of the
rails at the far left. Frame penetration is zero at the Y=9 mating plane.
Part batches each assembly independently. Its vectors X, Y, U are the
world east, north and up unit vectors. Section width is measured on the
first direction of a local frame. All distances are in metres.
"""
import math
from math import pi, sin, cos, tau
from random import Random
import bpy
from mathutils import Vector
import base
import shared

PREFIX = 'SIDING_'
SEED = 20312
PARK = Vector(base.PARK)
X,Y,U = Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))

# Fixed structure, flanged to FRAME at SOUTH and to SPINE at FLANGE.
RAILS = base.TRACK_X
Z = base.TRACK_Z
SOUTH = base.FRAME_SIZE[1] / 2
NORTH = 26.
FLANGE = base.SPINE_Z + .5 * base.SPINE_SIZE[2]
EAST_LAND = base.SPINE_X - base.SPINE_SIZE[0]/2 + .12
TIE_Y = (12.22,25.86)
TIE_CELLS = 10
BUFFER_STATIONS = ((12.89,1),(25.11,-1))
PEDESTAL_Y = (10.36,18.78,25.60)
RIB_COUNT = 174
RACK_START, RACK_END = SOUTH+.248, NORTH-.241
RACK_PITCH = (RACK_END-RACK_START)/(RIB_COUNT-1)

# Two transverse yokes take four pins. Indexing follows base.PINS.
PINS = tuple(PARK+Vector(pin) for pin in base.PINS)
YOKE_STANDOFF = .82
BRAKED_BOGIES = (0,1)
INDEX_BOGIE = 2
PINION_TEETH = 12
WHEEL_STATIONS = (-.60,.60)
WORN_RIMS = {(0,0),(2,1),(3,0)}
COILS = 8

# Station service box and plugged lead.
CABINET_Y = 12.18
SADDLES = (.14,.49,.84)
COVER_WIDTHS = (.79,.46)

# Localised loss of gloss, referenced to the stationary car, in metres.
UV_SPOTS = (
    ((-3.174, 1.94,4.445),(.031,.59,.393)),
    ((-3.175,-1.87,2.767),(.029,.55,.648)),
    ((-2.177,-1.66,-5.965),(.486,.795,.039)),
)

# Tiny groups of contacts at the outer ends of the receiver strings.
PAD_STRINGS = ((-3,1),(-3,-1),(-2,-2),(0,-3),(1,3),(3,0))
FIELD_PITCH = .64


# --- Surface finishes and mesh helpers ---

def palette():
    recipes = {
        'rub':('#625D54',.247,.522),
        'flag':('#A13826',.06,.613),
        'enamel spare':('#C3C4BE',.184,.442),
        'screen':('#A6A59C',.447,.381),
        'silver cloth':('#ADB1B0',.615,.267),
        'rib tape':('#74716A',.195,.558),
        'seam':('#ACA79A',.21,.52),
        'binding':('#626461',.12,.57),
        'sling':('#282F38',.07,.675),
        'satin':('#909BA2',.43,.40),
        'old tape':('#A39D88',.09,.66),
        'casting':('#4C545E',.52,.39),
        'frame':('#646F76',.66,.42),
        'steel':('#90989D',.74,.36),
        'bright':('#C3C8C6',.79,.27),
        'liner':('#2A3037',.23,.46),
        'seal':('#13181B',.06,.64),
        'rack':('#67695F',.56,.57),
        'rolled':('#A8ABAC',.42,.46),
        'tread':('#818482',.64,.53),
        'ochre':('#B5873E',.25,.47),
        'henna':('#78533D',.41,.47),
        'bone':('#BEB8A1',.13,.51),
        'chalk':('#C3BFB2',.12,.62),
        'lagging':('#78756B',.15,.60),
    }
    mats = {}
    for key,(color,metal,rough) in recipes.items():
        mat = shared._surface(PREFIX+key,color,metal,rough)
        grain = (1,.25,2.6) if key in ('rack','frame','tread') else (1.4,1.,1.)
        if key=='rolled':
            shared._finish(mat,(19.,.98,.5),.62,'#8D897F',.626)
            mats[key]=mat
            continue
        shared._finish(mat, grain, .26 if key!='ochre' else .32,
                       '#736954' if key=='ochre' else None,.645)
        mats[key] = mat
    return mats


def frame(w):
    w = Vector(w).normalized()
    u = w.cross(U if abs(w.z)<.9 else X).normalized()
    return u,w.cross(u),w


class Part:
    """A single assembly, multiple finishes. Dimensions and bevels in metres."""
    def __init__(self,name):
        self.name = PREFIX+name
        self.v,self.f,self.i,self.s,self.keys = [],[],[],[],[]
        self.milled=[]
        self.rng=Random(f"{SEED}.{name}")
    def face(self,ids,mat,smooth=False):
        if mat not in self.keys: self.keys.append(mat)
        self.f.append(tuple(ids))
        self.i.append(self.keys.index(mat))
        self.s.append(smooth)
    def mesh(self,col,mats):
        m = bpy.data.meshes.new(self.name)
        m.from_pydata(self.v,[],self.f)
        for k in self.keys: m.materials.append(mats[k])
        m.polygons.foreach_set('material_index',self.i)
        m.polygons.foreach_set('use_smooth',self.s)
        m.update()
        obj = bpy.data.objects.new(self.name,m)
        col.objects.link(obj)
        if self.milled:
            group=obj.vertex_groups.new(name='SIDING_Exposed')
            group.add(self.milled,1.,'REPLACE')
            mod=obj.modifiers.new('SIDING_Edge break','BEVEL')
            mod.width=.0046
            mod.segments=1
            mod.harden_normals=True
            mod.limit_method='VGROUP'
            mod.vertex_group=group.name
        return obj
    def sweep(self,rows,mat,smooth=False,caps=True):
        n = len(rows[0])
        start = len(self.v)
        self.v.extend(rows[0])
        if caps: self.face(range(start+n-1,start-1,-1),mat)
        for row in rows[1:]:
            p=len(self.v)-n
            self.v.extend(row)
            for i in range(n):
                a,b = p+i,p+(i+1)%n
                self.face((a,b,b+n,a+n),mat,smooth)
        if caps: self.face(range(len(self.v)-n,len(self.v)),mat)
    def plate(self,p,uv,thick,mat,u=Y,v=U):
        """Extruded profile in an arbitrary plane."""
        if sum(a*d-b*c for (a,b),(c,d) in zip(uv,uv[1:]+uv[:1]))<0:
            uv = uv[::-1]
        w = u.cross(v)
        if thick>.042 and 4<len(uv)<=10 and max(abs(d) for xy in uv for d in xy)>.176:
            self.milled.extend(range(len(self.v),len(self.v)+len(uv)*2))
        self.sweep([[Vector(p)+u*a+v*b+w*t for a,b in uv] for t in (-thick/2,thick/2)],mat)
    def block(self,p,size,mat,c=0.,basis=(X,Y,U)):
        x,y,z=(d*.5 for d in size)
        u,v,w=basis
        if c:
            c=min(c,x*.96,y*.96)
            profile=[(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),
                     (x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]
        else:
            profile=[(-x,-y),(x,-y),(x,y),(-x,y)]
        if min(size)>.047 and max(size)>.205:
            self.milled.extend(range(len(self.v),len(self.v)+len(profile)*2))
        self.sweep([[Vector(p)+u*a+v*b+w*t for a,b in profile] for t in (-z,z)],mat)
    def beam(self,a,b,width,depth,mat,c=.01):
        w = Vector(b)-Vector(a)
        self.block((Vector(b)+Vector(a))*.5,(width,depth,w.length),mat,c,frame(w))
    def rod(self,a,b,r,mat,n=12):
        u,v,w=frame(Vector(b)-Vector(a))
        if r>.234 and (Vector(b)-Vector(a)).length>.06 and n>=16:
            self.milled.extend(range(len(self.v),len(self.v)+n*2))
        phase=self.rng.uniform(0,pi/3) if n==6 else 0.
        ring=[r*(u*cos(tau*i/n+phase)+v*sin(tau*i/n+phase)) for i in range(n)]
        self.sweep([[Vector(p)+d for d in ring] for p in (a,b)],mat,n>8)
    def disk(self,p,axis,r,length,mat,n=20):
        d=axis*(length*.5)
        self.rod(Vector(p)-d,Vector(p)+d,r,mat,n)
    def hose(self,pts,r,mat,n=9):
        pts=[Vector(p) for p in pts]
        rows=[]
        u=frame(pts[1]-pts[0])[0]
        for j,p in enumerate(pts):
            w=(pts[min(len(pts)-1,j+1)]-pts[max(0,j-1)]).normalized()
            v=w.cross(u).normalized()
            u=v.cross(w)
            rows.append([p+r*(cos(i*tau/n)*u+sin(i*tau/n)*v) for i in range(n)])
        self.sweep(rows,mat,True)
    def fastener(self,p,axis,r=.032):
        self.disk(Vector(p)+axis*.0045,axis,r*1.35,.018,'liner',12)
        finish='bright' if self.rng.random()<.083 else 'steel'
        self.disk(Vector(p)+axis*.021,axis,r,.024,finish,6)


# --- Fixed ways and ties ---

def branch(part,x):
    s=1 if x>0 else -1
    # Gliding surface and ligament stay continuous across the expansion joints.
    for dz,width,height,finish in [(-.218,.426,.079,'casting' if s<0 else 'frame'),
                                   (0,.136,.4,'casting'),
                                   (.194,.435,.082,'frame'),(.247,.157,.030,'rack'),
                                   (.268,.12,.016,'rolled')]:
        part.beam((x,SOUTH,Z+dz),(x,NORTH,Z+dz),width,height,finish,.009)
    for w,d in ((.006,.042),(.012,-.038)):
        part.block((x+d,17.5,Z+.276), (w,NORTH-SOUTH-.018,.001),'steel')
    for y,w in ((12.16,.18),(17.36,.094),(21.04,.118),(25.82,.21)):
        part.block((x,y,Z-.046),(.435,w,.439),'casting',.014)
        for side in (-1,1):
            part.fastener((x+.219*side,y,Z-.058),X*side,.026)
    # Gusseted undersides are in direct sunlight in the wide shot.
    for k,y in enumerate((10.27,10.57,11.93,12.46,13.42,16.85,17.83,19.03,20.4,21.59,24.79,25.46)):
        for f in (-1,1):
            part.plate((x,y,Z),[(f*.055,-.19),(f*.193,-.19),(f*.075,.16),(f*.055,.16)],
                       .041,'frame',X,U)
        if k in (0,1,2,3,7,11):
            for d in (-.152,.152):
                part.fastener((x+d,y,Z-.258),-U,.032)
    contact_track(part,x,s)
    flange_joint(part,x,s)
    for end,sign in BUFFER_STATIONS:
        bumper(part,x,end,sign)
    rail_feeder(part,x,s)
    underside(part,x,s)
    entrance_service(part,x,s)


def underside(part,x,s):
    # Captive under-rollers run on a much narrower track on the lower flange.
    # Keep the load path continuous. Hand ground oxide pick-up at the splices.
    y0=SOUTH+.175
    for a,b in zip((y0,12.27,17.42,21.16),(12.266,17.416,21.156,NORTH-.164)):
        part.block((x,(a+b)/2,Z-.257),(.142,b-a,.008),'casting')
        finish='rack' if s<0 and a==17.42 else 'tread'
        part.block((x,(a+b)/2,Z-.262),(.098,b-a,.004),finish)
    for d in (10.545,12.27,17.42,21.16):
        part.block((x+s*.149,d,Z-.258),(.076,.144,.005),'steel')
        for j in (-.052,.052):
            part.disk((x+s*.151,d+j,Z-.262),U,.017,.007,'liner',8)
    for y,w in ((15.57,.13),(15.68,.052),(23.86,.175)):
        part.block((x-s*.157,y,Z-.26),(.076,w,.006),'ochre')


def entrance_service(part,x,s):
    # Short braids across the thermal break of the receiver-frame coupling.
    # One pair bends over a darker, re-machined lug. All points north of Y=9.
    r=Random(SEED+7*s)
    for sign in (-1,1):
        p=Vector((x+sign*.313,SOUTH+.061,Z+.256))
        q=Vector((x+sign*.307,SOUTH+.489,Z+.283))
        for j in (-1,1):
            a=p+X*j*.018
            b=q+X*j*.018
            height=.108+r.uniform(-.003,.003)
            cable=[cubic(a,a+U*height+Y*.021,
                         b+U*.169+X*sign*.045,b,k/18) for k in range(19)]
            part.hose(cable,.016,'henna' if s>0 or sign<0 else 'steel',8)
        part.block(p+U*.014,(.133,.095,.039),'frame',.008)
        part.disk(p+U*.04,U,.026,.022,'steel',6)
        part.block(q,(.128,.127,.017),'lagging',.008)
        part.disk(q+U*.016,U,.043,.034,'casting',6)
    # Contrasting seat on the first metre of the rack, elongated end slots.
    x0=x-s*.156
    for a,b in ((.792,1.027),(1.21,1.572),(1.675,2.082)):
        part.block((x0,SOUTH+(a+b)/2,Z+.237),(.088,b-a,.007),
                   'bone' if s<0 and a<1 else 'steel',.027)
        part.block((x0,SOUTH+a+.057,Z+.241),(.021,.068,.005),'liner',.008)
    # Two burnishes in the old finish, different strokes of a whetstone.
    for d,span in ((.46,.587),(1.97,.34)):
        for i in range(5):
            x0=x+r.uniform(-.039,.039)
            y=SOUTH+d+r.uniform(-.097,.122)
            w=r.uniform(.006,.016)
            l=span*r.uniform(.37,1.22)
            part.plate((x0,y,Z+.2768+i*.00024),[(0.,0.),(w,.042),(w*.51,l*.841),
                       (-w*.34,l),(-w*.149,.095)],.00032,'frame' if i%2 else 'bright',X,Y)


def contact_track(part,x,s):
    # A dull fixed rack beside the narrower rolled centre strip. A gap at
    # every splice picks up the pinion tooth pitch again on the other side.
    start,end=RACK_START,RACK_END
    x+=s*.163
    pitch=RACK_PITCH
    part.block((x,(start+end)/2,Z+.242),(.105,end-start+.124,.03),'rack')
    for j in range(RIB_COUNT):
        y=start+j*pitch
        if j in (31,85,127,171):
            part.disk((x,y,Z+.258),U,.032,.016,'liner',12)
            part.disk((x,y,Z+.266),U,.02,.012,'steel',6)
        else:
            # Top lands of teeth at the start of the rail have been serviced.
            mat='tread'
            if j in (0,1,2,3,7,12,13,14,109,110,111): mat='steel'
            elif j in (4,16,17,18,58,84,86,87,106,137,142): mat='rack'
            elif j in (9,26,95,158): mat='rolled'
            part.plate((x,y,Z+.255),[(-.032,0),(.031,0),(.019,.028),(-.019,.028)],.105,mat)
    for y in (10.3,10.76,11.16,12.93,16.08,17.81,19.75,20.9,21.15,25.81):
        part.disk((x-s*.304,y,Z+.236),U,.042,.009,'liner',12)
        part.disk((x-s*.304,y,Z+.244),U,.029,.018,'steel',6)


def rake_service(part,x):
    """Witness marks at the west expansion joint visible end-on in S2."""
    # Bonding braid ferrules, paired shoulders over pressed terminals.
    for side in (-1,1):
        p=Vector((x+side*.313,SOUTH+.061,Z+.256))
        q=Vector((x+side*.307,SOUTH+.489,Z+.283))
        for a,normal,h in ((p,Y*.021+U*.108,.053),(q,X*.045*side+U*.169,.049)):
            d=normal.normalized()
            w=d.cross(X).normalized()
            part.block(a+d*h,(.085,.043,.046),'tread',.011,(w.cross(d),w,d))
            part.block(a+d*(h+.022),(.087,.045,.014),'satin',.01,(w.cross(d),w,d))
        stud=Vector((x+side*.308,SOUTH+.664,Z+.277))
        part.disk(stud,U,.019,.008,'liner',8)
        part.plate(stud,[(.005,.008),(.016,.003),(.053,.026),(.05,.032),
                   (.041,.032)],.004,'ochre' if side>0 else 'old tape',X,Y)
    # Split shims at the edge of the flange and the countersunk holes.
    for j,y in enumerate((9.823,10.191,10.39,10.732)):
        p=Vector((x+.149,y,Z+.2416))
        if j in (1,2):
            part.disk(p,U,.024,.006,'liner',10)
            part.disk(p+U*.005,U,.016,.005,'steel',6)
        if j in (0,3):
            part.plate(p,[(.018,-.063),(.028,-.061),(.026,.089),
                       (.015,.151),(.012,.113)],.0016,'frame',X,Y)
    # Tool slip and shallow interrupted scar along the roller path.
    rng=Random(SEED+23)
    for j in range(17):
        p=Vector((x+rng.uniform(-.046,.043),SOUTH+rng.uniform(.22,1.71),Z+.2773+.00013*j))
        v=rng.uniform(.065,.291)
        d=rng.uniform(.002,.009)
        part.plate(p,[(.0,0),(.9*d,.03),(d,.72*v),(.3*d,v),(-.12*d,v*.84),
                   (-.4*d,.43*v)],.00035,('satin','rack','casting','tread')[j%4],X,Y)
    for j in (0,6,9,12,14,19):
        p=Vector((x-.163,RACK_START+j*RACK_PITCH,Z+.2834))
        part.plate(p,[(-.048,-.016),(.021,-.012),(.039,-.003),
                   (.008,.007),(-.048,.012)],.001,'rack' if j in (0,12) else 'rolled',X,Y)


def flange_joint(part,x,s):
    # The south mounting face is flush to the receiver frame at exactly Y=9.
    # Two laminated plates, dark thermal break and four preloaded studs.
    for y in (SOUTH,NORTH-.152):
        for d,w,h,mat in ((.04,.08,.653,'frame'),(.091,.022,.617,'seal'),(.127,.05,.641,'steel')):
            part.plate((x,y+d,Z-.048),shared._oct(-.457,-h*.5,.457,h*.5,.084),w,mat,X,U)
        for f in (-1,1):
            for dz in (-.223,.119):
                part.fastener((x+f*.333,y+.152,Z+dz),Y,.054)
        for f in (-1,1):
            part.disk((x+f*.25,y+.049,Z+.272),U,.047,.022,'liner',12)
    # Top web bolted down only on the inboard side. No intrusion into
    # trolley path. Rounded lands and a bare inspection key on the flange.
    for sign in (-1,1):
        dz=Z+.14
        part.plate((x+sign*.236,SOUTH+.55,dz),[(-.39,-.185),(.15,-.177),(.36,.035),
                   (.33,.082),(-.397,.097)],.043,'frame')
        part.block((x+sign*.299,SOUTH+.455,Z+.213),(.169,.599,.064),'steel',.045)
        for k in (.236,.491,.664):
            part.fastener((x+sign*.308,SOUTH+k,Z+.245),U,.037)
    # Roll marks and a contrasting strap on one replacement splice.
    for k,d in enumerate((.45,.57,1.103,1.42)):
        part.block((x-s*.134,SOUTH+d,Z+.237),(.092,.046 if k!=1 else .023,.005),
                   'ochre' if s<0 and k<2 else 'lagging')
    for k in range(2):
        p=Vector((x-s*.291,SOUTH+.784+k*.26,Z-.098))
        part.block(p,(.21,.124,.28),'casting',.026)
        part.disk(p+U*.151,U,.075,.048,'steel',12)
        part.disk(p+U*.18,U,.051,.019,'seal',8)


def rail_feeder(part,x,s):
    # Protected pairs feed holding brakes and the service locker.
    # Each is anchored into the mounting flange rather than crossing Y=9.
    for i in range(2):
        x0=x+s*(.321+.116*i)
        x1=x+s*(.29+.076*i)
        start=Vector((x0,SOUTH+.165,Z-.15+.057*i))
        end=Vector((x1,11.58 if s<0 else 12.89,Z-.287))
        part.disk(start+Y*.081,Y,.066,.206,'liner',12)
        part.disk(start+Y*.163,Y,.065,.089,'steel',8)
        part.disk(start+Y*.223,Y,.051,.044,'ochre' if i==0 else 'lagging',12)
        a=start+Y*.227
        def lead(t):
            q=t*t*(3-2*t)
            return Vector((a.x+(end.x-a.x)*q+s*(.116+.047*i)*sin(pi*t)**2,
                           a.y+t*(end.y-a.y),
                           a.z+(end.z-a.z)*q+.158*sin(t*pi)**2+.018*sin(3*pi*t)))
        part.hose([lead(j/28) for j in range(29)],.038 if i==0 else .028,'liner' if i==0 else 'lagging')
        for t in ((.34,.7) if s<0 else (.25,.51,.86)):
            p=lead(t)
            part.disk(p,Y,.056,.097,'frame',12)
            part.disk(p,Y,.057,.033,'steel',12)
            if i==1:
                part.beam((x+s*.151,p.y,Z-.22),p-U*.04,.091,.058,'frame',.006)
        if s<0:
            # Strain relief behind the bonding braids. Each collar follows
            # its own lead, including the steeper rise of the outside wire.
            t0=.106+.046*i
            for k,(length,r,mat) in enumerate((
                (.066,.056,'casting'),(.043,.061,'steel'),
                (.119,.058,'liner' if not i else 'tread'),(.051,.055,'frame'),
                (.051,.047,'old tape' if i else 'tread'))):
                t1=t0+length/(end.y-a.y)
                part.rod(lead(t0-.0003),lead(t1+.0003),r-.006*i,mat,12)
                t0=t1
            if i:
                p=lead(.34)
                q=p+X*.079+U*.055
                part.block(q,(.308,.095,.049),'tread',.016)
                for sign in (-1,1):
                    part.disk(q+X*.104*sign+U*.029,U,.038,.021,'liner',8)
                    part.disk(q+X*.104*sign+U*.048,U,.026,.023,'steel' if sign>0 else 'bright',6)
                part.block(q+U*.029,(.087,.048,.016),'casting',.009)
        if s<0 and i==1:
            part.hose([lead(.416+k*.019) for k in range(10)],.037,'lagging',10)
            for t in (.438,.469,.554):
                part.disk(lead(t), (lead(t+.002)-lead(t-.002)).normalized(),.041,.045,'bone',12)
        part.disk(end,Y,.068,.191,'casting',10)
        part.beam((x,end.y,Z-.191),end,.141,.091,'frame',.012)
    if s<0:
        part.beam((x,11.605,Z-.185),(x,11.605,Z-.56),.21,.22,'frame',.021)


def bumper(part,x,y,s):
    part.block((x,y,Z+.43),(.456,.337,.52),'casting',.045)
    part.block((x,y,Z+.70),(.478,.292,.061),'steel',.021)
    for d,r,l,mat in ((.19,.194,.074,'frame'),(.299,.098,.186,'bright'),
                      (.41,.183,.081,'liner'),(.472,.167,.059,'seal')):
        part.disk((x,y+s*d,Z+.56),Y,r,l,mat)
    for d in (-1,1):
        part.plate((x+d*.233,y,Z),[(-.433*s,.158),(.124*s,.158),
                  (.101*s,.567),(-.139*s,.654),(-.414*s,.224)],.053,'frame')
        part.fastener((x+d*.26,y-.115*s,Z+.425),X*d,.052)
        part.block((x+d*.236,y-.275*s,Z+.068),(.084,.34,.192),'casting',.018)
        part.disk((x+d*.282,y-.268*s,Z+.056),X,.072,.032,'steel',12)
        part.disk((x+d*.301,y-.268*s,Z+.056),X,.042,.035,'liner',6)
    part.block((x,y-.145*s,Z+.731),(.283,.049,.007),'ochre')
    # Scallops torn through the oxidised underside by repositioning the dogs.
    if x<0:
        for j in range(3):
            a=(x-.183+j*.047,y+.249*s,Z-.259)
            b=(x-.176+j*.044,y-(.24+j*.058)*s,Z-.259)
            part.beam(a,b,.031,.005,'liner',0)
            part.beam(Vector(a)-U*.001,Vector(b)-U*.002,.015,.006,'bright',0)


def pedestal(part,y):
    # Each bearing leans onto the outside of the rail web. The lower
    # return shoe can run between it and the inboard face of the beam.
    x=EAST_LAND
    q=RAILS[1]+.382
    part.block((x+.128,y,FLANGE+.045),(.576,1.462,.092),'frame',.078)
    part.block((x+.128,y,FLANGE+.104),(.527,1.31,.041),'liner',.062)
    for d in (-1,1):
        foot=Vector((x+.085,y+d*.514,FLANGE+.125))
        head=Vector((q,y+d*.061,Z-.389))
        part.block(foot,(.312,.267,.139),'casting',.046)
        part.beam(foot,head,.163,.191,'frame',.023)
        part.disk(foot,X,.09,.436,'steel')
        part.disk(foot,X,.05,.494,'liner',6)
        for i in (-1,1): part.fastener((x+.13+i*.194,y+d*.628,FLANGE+.126),U,.042)
    part.block((q,y,Z-.243),(.222,.65,.522),'casting',.043)
    part.block((RAILS[1]+.238,y,Z-.119),(.296,.559,.27),'frame',.029)
    axle=Vector((q+.031,y,Z-.441))
    part.disk(axle,X,.175,.303,'steel')
    part.disk(axle,X,.127,.35,'liner')
    part.disk(axle,X,.091,.384,'frame',8)
    if y==PEDESTAL_Y[0]:
        part.plate((x+.145,y,FLANGE+.119),[(-.473,0),(.475,0),(.094,.749),(-.093,.749)],.045,
                   'frame')
        for j in (-1,1):
            part.fastener((x+.125,y+j*.291,FLANGE+.228),-X,.032)
        part.fastener((x+.125,y,FLANGE+.719),-X,.032)


def tie(part,y):
    # Outboard elbows return UNDER the bottom flange. A bit more than
    # six metres clear in the middle, more than the 5.98 m stowed roof.
    width=6.161
    z=6.115
    for x in RAILS:
        s=1 if x>0 else -1
        # Split knee below the wheel path and a stiff edge flange.
        for d in (-1,1):
            part.plate((x,y+d*.108,Z),[(s*.633,-.51),(-s*.122,-.369),(-s*.122,-.258),
                       (s*.515,-.258),(s*.628,-.104),(s*.782,-.104),(s*.782,-.421)],.051,'frame',X,U)
            part.fastener((x+s*.69,y+d*.13,Z-.326),d*Y,.048)
        part.block((x,y,Z-.324),(.408,.313,.137),'casting',.051)
        part.beam((s*width,y,Z-.33),(s*width,y,z),.179,.166,'satin',.022)
        for t in (-.277,1.295,1.581):
            part.block((s*width,y,Z+t),(.231,.231,.109),'steel',.027)
        part.block((s*width,y,z),(.243,.844,.149),'tread',.048)
        part.beam((s*width,y,5.643),(s*5.723,y,z-.006),.107,.084,'frame')
        for j in (-1,1):
            part.disk((s*(width+.119),y+j*.301,z),X,.057,.024,'steel',12)
    for d in (-1,1):
        part.beam((-width,y+.305*d,z),(width,y+.305*d,z),.087,.107,'casting')
    for j in range(TIE_CELLS):
        a=-width+2*width*j/TIE_CELLS
        d=(-1)**j
        part.beam((a,y+d*.302,z),(a+2*width/TIE_CELLS,y-d*.302,z),.063,.072,'frame')
        if j in (1,3,6,9):
            part.block((a,y+d*.287,z),(.247,.162,.127),'casting',.041)
            part.fastener((a,y+d*.29,z-.064),-U,.032)


# --- Parked transfer mechanism ---

def yoke(part,y):
    for dz in (-.197,.197):
        part.beam((-5.12,y,Z+dz),(5.12,y,Z+dz),.341,.087,'casting',.014)
    for j in range(-5,5):
        part.beam((j,y,Z+(-1)**j*.191),(j+1,y,Z-(-1)**j*.191),.184,.088,'frame')
    for sign in (-1,1):
        part.block((sign*4.89,y,Z),(.575,.395,.547),'casting',.053)
        part.block((sign*4.705,y,Z),(.082,.473,.58),'frame',.017)
        part.beam((sign*4.711,y,Z-.32),(sign*5.047,y,Z-.417),.381,.11,'casting')
        # A rolling cassette under the bottom flange retains the beam in
        # either direction in microgravity.
        part.block((sign*5.227,y,Z-.408),(.638,.378,.168),'frame',.034)
        part.block((sign*5.443,y,Z-.355),(.199,.362,.097),'liner',.021)
        for d in (-1,1):
            part.disk((sign*5.426,y+d*.104,Z-.3436),X,.08,.387,'steel',16)
            part.disk((sign*5.426,y+d*.104,Z-.3436),X,.042,.412,'liner',6)
            part.fastener((sign*4.879,y+d*.099,Z-.273),-U,.042)
        for xx in (1.59,2.451,4.532):
            part.block((xx*sign,y,Z),(.088,.386,.513),'frame',.019)
            part.fastener((xx*sign,y,Z-.256),-U,.031)


def jaw(part,p):
    x,y,z=p
    sign=1 if y>PARK.y else -1
    out=Y*sign
    r0=base.SEAT_D/2-.00042
    # Split forging, 320 mm wide inside the 340 mm working seat. Lower
    # half carries the load, top half parks above the shoulder of the pin.
    for side in (-1,1):
        for r,ro,mat in ((r0,.20,'steel'),(.20,.292 if side==1 else .314,'frame' if side>0 else 'casting')):
            angles=[.016+(2.62 if side>0 else 2.412)*i/31 for i in range(32)]
            arc=[(sign*a*cos(t),side*a*sin(t)) for a,tt in ((r,angles),(ro,angles[::-1])) for t in tt]
            part.plate(p,arc,.32,mat)
        part.plate(p,[(sign*d,side*h) for d,h in ((.249,.039),(.628,.049),(.70,.262),
                       (.433,.247),(.03,.275),(.183,.199))],.292,'casting')
        lip=p+out*.433+U*.146*side
        part.disk(lip,X,.114,.473,'frame')
        part.disk(lip,X,.082,.54,'steel')
        part.disk(lip,X,.056,.567,'liner',6)
        for d in (-1,1):
            part.disk(lip+X*d*.278,X,.037,.027,'bright',6)
        # A short lock tag at the upper knee only.
        if side>0:
            part.plate(p-X*.167,[(.015*sign,.225),(.283*sign,.165),(.25*sign,.266),
                                   (.055*sign,.313)],.022,'ochre')
    # Layered jaw housing with a return link, locking ram and anchor pins.
    face=p+out*YOKE_STANDOFF
    part.block(face,(.763,.446,.642),'casting',.058)
    for d in (-1,1):
        part.block(face+U*.323*d,(.716,.37,.078),'frame',.051)
        for j in (-1,1): part.fastener(face+U*d*.361+X*.279*j,d*U,.039)
        q=face+X*d*.228
        part.plate(q,[(-sign*.139,-.268),(-sign*.512,-.221),(-sign*.516,.124),
                      (-sign*.302,.329),(.135*sign,.229),(.102*sign,-.269)],.061,'frame')
        part.beam(q+U*.261,q-out*.412+U*.16,.068,.108,'steel',.011)
        part.block(q+out*.245,(.16,.115,.533),'liner',.021)
    part.disk(face+out*.24,out,.129,.143,'liner')
    part.disk(face+out*.315,out,.084,.056,'steel',8)
    part.disk(face+out*.35,out,.057,.026,'casting',6)
    # Visible inspection edge and the pressure ring around the shoe.
    part.disk(face+X*.371,X,.18,.093,'steel',16)
    part.disk(face+X*.415,X,.129,.073,'casting',12)
    part.disk(face+X*.46,X,.081,.056,'liner',6)
    part.disk(face-X*.38,X,.129,.088,'frame',12)
    part.disk(face-X*.441,X,.076,.064,'steel',6)
    part.block(face-X*.475+U*.045,(.009,.037,.109),'ochre')


def roller(part,x,y,worn):
    """Stepped silver disc and thinner pressed hub. Rolled flange on the
    OUTSIDE of the rail, with its lower rim in direct sun."""
    s=1 if x>0 else -1
    p=Vector((x,y,Z+.611))
    part.disk(p+X*s*.008,X,.3355,.18,'tread' if worn else 'steel',36)
    part.disk(p+X*s*.119,X,.31,.057,'steel',36)
    # Pin, grease recess and bearing bosses at either side of the wheel.
    for d in (-1,1):
        face = p+X*(.118*d+.036)*s
        for offset,r,depth,mat in ((.012,.271,.044,'casting'),(.04,.219,.048,'steel'),
                                   (.07,.165,.034,'liner'),(.101,.137,.064,'frame')):
            part.disk(face+X*d*s*offset,X,r,depth,mat,24)
    # Free side flare, lathed profile. The back of the skirt steps out
    # *above* the rib tips then curls down to retain the car in both axes.
    radial = [( .129,.278),(.146,.321),(.188,.318),(.228,.33),
              (.255,.357),(.275,.353),(.281,.332),(.273,.299),
              (.244,.276),(.206,.266),(.160,.267)]
    n=40
    k=len(part.v)
    for d,h in radial:
        part.v.extend([p+X*d*s+Y*(cos(i*tau/n)*h)+U*(sin(i*tau/n)*h) for i in range(n)])
    for j in range(len(radial)):
        mat='bright' if j in (4,5,6,8) else 'steel'
        if worn and j in (3,4,6,7): mat='tread'
        if worn and j==5: mat='rolled'
        row=k+j*n
        following=k+((j+1)%len(radial))*n
        for i in range(n):
            nxt=(i+1)%n
            ix=(row+i,row+nxt,following+nxt,following+i)
            stock=mat
            if worn and j in (4,5,6,7):
                phase=(i+int(y*17))%n
                if phase<7 or phase in (14,15,29): stock='satin'
                if phase in (22,23,24): stock='casting'
            part.face(ix if s>0 else ix[::-1],stock,True)
    part.disk(p,X,.074,.78,'liner',16)
    for d in range(6):
        a=d*tau/6 + (1.04 if worn else .36)
        point=p+X*s*.222+(Y*cos(a)+U*sin(a))*.18
        part.disk(point,X,.031,.025,'liner',10)
    # The narrow outer strip that has actually tracked the guide.
    if worn:
        arc=[p+X*s*.263+(Y*cos(t)+U*sin(t))*.356 for t in [i*pi/19-.39 for i in range(26)]]
        part.hose(arc,.009,'bright',6)


def drive_pinion(part,x,y,s):
    """Index the 12-tooth drive gear to the flat rack between the rollers.
    Pitch radius set by the rack. Teeth point down into actual interstices."""
    pitch=RACK_PITCH
    rad=pitch*PINION_TEETH/tau
    angle=tau/PINION_TEETH
    phi=(.50-((y-RACK_START)/pitch)%1)*angle
    profile=[]
    for i in range(PINION_TEETH):
        for da,radius in ((-.313,rad-.023),(-.104,rad+.009),
                          (.104,rad+.009),(.313,rad-.023)):
            a=phi+(i+da)*angle
            profile.append((sin(a)*radius,-cos(a)*radius))
    p=Vector((x+s*.163,y,Z+.451))
    part.plate(p,profile,.073,'tread')
    part.disk(p,X,.135,.096,'liner',24)


def pressure_spring(part,a,b):
    u,v,w=frame(b-a)
    part.rod(a,b,.043,'bright')
    part.rod(a,a.lerp(b,.41),.066,'casting')
    for p in (a,b):
        part.disk(p,w,.13,.084,'frame',16)
        part.disk(p+w*.004,w,.134,.029,'steel',16)
    pts=[a.lerp(b,k/(16*COILS))+.097*(u*cos(k*tau/16)+v*sin(k*tau/16)) for k in range(16*COILS+1)]
    part.hose(pts,.024,'steel',8)


def bogie(part,x,y,index):
    s=1 if x>0 else -1
    for j,delta in enumerate(WHEEL_STATIONS):
        roller(part,x,y+delta,(index,j) in WORN_RIMS)
    part.block((x-s*.352,y,Z+.29),(.175,.36,.759),'casting',.024)
    for side in (-1,1):
        off=.326 if side==s else .259
        part.plate((x+side*off,y,Z+.61),
                   [(-.754,.004),(-.68,.099),(-.583,.124),(0,-.006),(.554,.125),
                    (.69,.103),(.752,.015),(.717,-.087),(.086,-.281),
                    (-.108,-.278),(-.695,-.094)],.081,'frame')
        for d in WHEEL_STATIONS:
            p=Vector((x+side*off,y+d,Z+.611))
            part.disk(p+X*side*.049,X,.094,.037,'bright')
            part.disk(p+X*side*.076,X,.068,.038,'liner',6)
            part.disk(p+X*side*.098,X,.039,.019,'steel',8)
    drive_pinion(part,x,y,s)
    part.disk((x,y,Z+.451),X,.122,.853,'frame')
    part.disk((x+s*.406,y,Z+.451),X,.088,.063,'steel')
    part.disk((x+s*.448,y,Z+.451),X,.054,.046,'liner',6)
    a=Vector((x+s*.422,y-.233,Z+.493))
    top_y=y+(.334 if index==INDEX_BOGIE else .19)
    b=Vector((x+s*.422,top_y,Z+1.113))
    pressure_spring(part,a,b)
    part.beam((x-s*.32,y,Z+.39),(x-s*.32,top_y,Z+1.113),.13,.159,'casting')
    part.beam((x-s*.38,b.y,b.z),(x+s*.469,b.y,b.z),.147,.13,'frame')
    for point in (a,b):
        part.disk(point,X,.088,.252,'casting')
        part.disk(point+X*s*.121,X,.065,.046,'steel',12)
        part.disk(point+X*s*.146,X,.044,.029,'liner',6)
    if index in BRAKED_BOGIES: brake_housing(part,x,y,s)
    if index==INDEX_BOGIE:
        # Moving pointer lines up with the repainted chevron below.
        part.plate((x-.359,y,Z+.387),[(-.042,0),(.042,0),(.011,-.122),(-.009,-.122)],.016,'ochre')


def brake_housing(part,x,y,s):
    # Only the leading pair carry a rail brake. Sectioned cylinder taking
    # load from a spring stack, dark elastomer face and a small release port.
    part.block((x+s*.117,y,Z-.012),(.11,.35,.221),'tread',.017)
    part.block((x+s*.388,y,Z+.097),(.247,.555,.394),'casting',.048)
    part.block((x+s*.222,y,Z-.012),(.101,.381,.319),'liner',.015)
    part.plate((x+s*.512,y,Z+.097),shared._oct(-.274,-.207,.274,.207,.078),.073,'frame')
    for d,r,l,m in ((.557,.171,.054,'steel'),(.592,.135,.033,'liner'),(.607,.113,.037,'frame')):
        part.disk((x+s*d,y,Z+.097),X,r,l,m)
    part.disk((x+s*.637,y,Z+.097),X,.05,.039,'steel',6)
    for j in (-1,1):
        for k in (-1,1):
            part.fastener((x+s*.55,y+j*.198,Z+.097+k*.122),s*X,.027)
    part.beam((x+s*.38,y,Z+.225),(x+s*.38,y,Z+.486),.165,.106,'frame')
    part.rod((x+s*.252,y-.2,Z+.194),(x+s*.586,y-.2,Z+.335),.035,'ochre')


def wheel_keys(part):
    """Two removable chocks keyed to the flange inside the bogies.
    The pressed toe follows the wheel tangent, clear of its outer skirt."""
    x=RAILS[0]
    for i,d in ((0,1),(2,-1)):
        y=PINS[i].y-d*(YOKE_STANDOFF-.6)
        p=Vector((x,y,Z))
        tooth=[(.109,.276),(.164,.316),(.229,.361),(.287,.435),
               (.324,.518),(.344,.614),(.572,.481),(.646,.276)]
        part.plate(p,[(d*w,h) for w,h in tooth],.154,'tread')
        part.plate(p-X*.176,[(d*w,max(.282,h)) for w,h in tooth],.207,'frame')
        # Triangular cheeks grip the top flange at both edges.
        for side in (-1,1):
            part.plate(p+X*side*.265,[(d*w,h) for w,h in
                       ((.351,.071),(.63,.071),(.63,.297),(.542,.443),(.351,.559))],
                       .057,'casting')
            part.block(p+X*side*.187+Y*d*.492+U*.132,(.137,.27,.063),'steel',.009)
            part.disk(p+X*side*.299+Y*d*.492+U*.165,X,.069,.026,'liner',10)
            part.disk(p+X*side*.325+Y*d*.492+U*.165,X,.047,.033,'satin',6)
        part.plate(p-X*.297,[(d*w,h) for w,h in
                   ((.376,.287),(.572,.287),(.522,.413),(.376,.479))],
                   .009,'ochre' if d<0 else 'old tape')
        grip=p+Y*d*.439+U*.54
        part.hose([grip-X*.18,grip-X*.18+U*.142,grip-X*.13+U*.172,
                   grip+X*.043+U*.152,grip+X*.062+U*.114,grip+X*.062],.023,'steel',8)
    # Refit witness diagonals on both cast stops.
    for y,d in BUFFER_STATIONS:
        p=Vector((x-.261,y,Z))
        for j in range(3):
            b=-.309+j*.105
            part.plate(p,[(d*w,h) for w,h in ((b,.237),(b+.067,.237),
                       (b+.141,.373),(b+.081,.373))],.007,
                       'old tape' if j==2 and d==1 else 'ochre')
        # Old wear also shows on the narrow west bevel under the stop.
        for k in range(3):
            p=Vector((x-.214,y-.19*d+k*.113*d,Z-.23))
            part.plate(p,[(0,-.024),(.197,-.02),(.326,-.013),(.187,.004),
                       (-.079,-.011)],.01,'tread' if k==0 else 'steel')


def tool_return(part):
    """Retracting tool restraint held in three saddle clips on the
    maintenance side. A free half-turn remains around the drum."""
    x=RAILS[0]
    p=Vector((x-.45,15.984,Z+.535))
    part.plate(p+X*.143,[(-.117,-.513),(.177,-.513),(.227,-.084),
               (.073,.148),(-.114,.137),(-.19,-.119)],.085,'frame')
    part.block((x-.191,p.y,Z),(.309,.386,.225),'casting',.034)
    # Wound fibre drum, alloy cheeks and a recessed pawl.
    for d,r,l,mat in ((.102,.299,.049,'steel'),(0,.247,.187,'liner'),
                      (-.107,.295,.056,'frame'),(-.135,.226,.021,'liner'),
                      (-.149,.181,.027,'tread'),(-.178,.123,.053,'casting'),
                      (-.203,.067,.042,'steel')):
        part.disk(p+X*d,X,r,l,mat,28 if r>.15 else 12)
    for j in range(5):
        a=1.05+j*tau/5
        part.disk(p-X*.166+(Y*cos(a)+U*sin(a))*.144,X,.029,.012,'liner',8)
    for j in range(3):
        part.disk(p+X*(j-1)*.061,X,.251,.041,'henna' if j==1 else 'lagging',24)
    part.beam(p-X*.222,p-X*.239-Y*.212-U*.126,.047,.05,'frame',.009)
    part.disk(p-X*.252-Y*.212-U*.126,X,.048,.128,'liner',10)
    # The first span leaves tangent to the drum. Allow service loops to
    # change direction at the clips rather than following a straight ruler.
    a=p+U*.244
    pts=[a,Vector((x-.394,17.02,Z+.316)),Vector((x-.343,18.36,Z+.46)),
         Vector((x-.423,19.53,Z+.27)),Vector((x-.337,20.325,Z+.037))]
    tangents=[Y*.514,Y*.409-U*.203,Y*.38+U*.146,Y*.291-U*.143,-U*.201]
    cord=[]
    for j,(q,r) in enumerate(zip(pts,pts[1:])):
        for i in range(12):
            t=i/12
            u=cubic(q,q+tangents[j],r-tangents[j+1],r,t)
            u+=sin(t*pi)**2*(U*(.052,-.098,.151,.066)[j]-.051*X)
            cord.append(u)
    cord.append(pts[-1])
    part.hose(cord,.029,'lagging',8)
    for j,p in enumerate(pts[1:4]):
        q=Vector((x-.267,p.y,Z+.008))
        part.block(q+X*.106,(.244,.097,.188),'casting',.014)
        part.beam(q,p,.068,.064,'frame',.005)
        part.disk(q-X*.013,X,.049,.047,'steel',6)
        w=tangents[j+1].normalized()
        part.disk(p,w,.068,.13,'liner',12)
        part.disk(p,w,.071,.051,'satin' if j!=1 else 'ochre',12)
    for j in (5,6,30,32,42):
        part.disk(cord[j],(cord[j+1]-cord[j-1]).normalized(),.033,.055,
                  'bone' if j!=42 else 'ochre',9)
    p=pts[-1]
    part.block(p+X*.118-U*.062,(.326,.286,.146),'casting',.023)
    part.disk(p+U*.046,U,.073,.134,'liner',12)
    part.disk(p+U*.115,U,.064,.057,'steel',8)


def bay_plates(part):
    """Small punched rail-position indices. Old two still on the web.
    The replacement tags went on the outer faces of the stiffeners."""
    x=RAILS[0]
    # Engraved using the straight cutters in the carriage overhaul set.
    segments=[((-.039,.089),(.039,.089)),((.039,.089),(.039,.004)),
              ((.039,0),(.039,-.084)),((.039,-.084),(-.039,-.084)),
              ((-.039,-.084),(-.039,0)),((-.039,.004),(-.039,.089)),
              ((-.039,.001),(.039,.001))]
    for j,(y,digit) in enumerate(((13.672,'12'),(16.818,'01643'),
                                  (19.104,'01236'),(21.075,'1256'))):
        p=Vector((x-.234,y,Z-.009))
        part.block(p+X*.082,(.166,.436,.206),'liner',.019)
        part.plate(p,shared._oct(-.244,-.139,.241,.137,.032),.019,
                   ('frame','steel','lagging','frame')[j])
        for d in (-1,1):
            part.disk(p+Y*.182*d-X*.011,X,.021,.02,'casting',6)
        for off,seq in ((.065,'012345'),(-.074,digit)):
            for ix in seq:
                (a,b),(c,h)=segments[int(ix)]
                origin=p-X*(.0108+.00012*int(ix))+Y*off
                part.block(origin-Y*(a+c)*.5+U*(b+h)*.5,
                           (.003,abs(a-c)+.018,abs(b-h)+.017),'seal')


def parking_index(part,x,y):
    for d in (-.46,.46):
        part.block((x-.144,y+d,Z-.019),(.177,.09,.218),'frame',.011)
    part.block((x-.237,y,Z-.017),(.064,1.135,.342),'liner',.016)
    for off,mat in ((.162,'frame'),(0,'enamel spare')):
        part.plate((x-.27-(.002 if not off else 0),y+off,Z),
                   [(-.101,-.133),(-.04,-.133),(0,.032),(.04,-.133),(.101,-.133),(0,.138)],.003,mat)
    for j in range(-4,5):
        if abs(j)>=2:
            part.block((x-.27,y+j*.108,Z+.081),(.008,.021,.076 if j%2 else .12),'lagging')
    for d in (-.499,.499):
        part.fastener((x-.269,y+d,Z-.091),-X,.025)


# --- Shoulder lead and jumpers ---

def service_box(part):
    """Vacuum-rated two-door switch box. Dry heat sink on the lower face."""
    x,y,z=RAILS[0],CABINET_Y,Z-1.047
    part.block((x,y,z),(.742,1.489,1.098),'casting',.079)
    for off in (-.56,.56):
        part.block((x,y+off,z+.684),(.347,.214,.295),'frame',.023)
        part.block((x,y+off,z+.558),(.561,.306,.072),'steel',.049)
        for d in (-.213,.213):
            part.fastener((x+d,y+off,z+.593),U,.032)
    # Dissimilar skins on the two hatches. Rebuilt small hatch has
    # countersunk dogs instead of the older external latch bar.
    for k,w in enumerate(COVER_WIDTHS):
        cy=y+(.436 if k else -.242)
        part.block((x-.387,cy,z),(.052,w+.041,.924),'seal',.008)
        part.plate((x-.427,cy,z),shared._oct(-w/2,-.438,w/2,.438,.06),.048,'enamel spare' if k else 'lagging')
        part.plate((x-.452,cy,z+.033),shared._oct(-w*.31,-.282,w*.31,.282,.041),.016,
                   'satin' if k else 'tread')
        for dz in (-.372,.372):
            for dy in (w/2-.066,-w/2+.066):
                part.fastener((x-.451,cy+dy,z+dz),-X,.027)
        for dz in (-.247,.225):
            part.disk((x-.449,cy+(1 if k else -1)*w*.506,z+dz),U,.039,.176,'steel')
        part.block((x-.468,cy,z+.174),(.021,.266 if not k else .186,.099),'liner',.006)
        for j in range(4-k):
            part.block((x-.48,cy+.062-.047*j,z+.168),(.006,.02,.036),'bone')
    # A remachined keyway and the remains of its painted ring.
    q=Vector((x-.469,y+.436,z-.091))
    part.disk(q,X,.086,.026,'casting',16)
    part.disk(q-X*.013,X,.061,.028,'bone',12)
    part.disk(q-X*.034,X,.04,.016,'liner',6)
    part.beam(q-X*.023+U*.045+Y*.033,q-X*.01+U*.097+Y*.094,.021,.019,'ochre',0)
    # Recessed lift and two ochre brackets. Offset from the skin for gloves.
    for d in (-.188,.188):
        part.block((x-.512,y-.241+d,z-.204),(.153,.054,.085),'frame',.015)
    part.disk((x-.588,y-.241,z-.204),Y,.026,.418,'ochre')
    part.block((x+.062,y-.276,z-.57),(.561,.768,.054),'liner',.027)
    for i in range(7):
        part.block((x+.069,y-.58+i*.097,z-.618),(.534,.038,.09),'frame',.012)
    for side in (-1,1):
        p=Vector((x-.115,y+side*.756,z+.106))
        part.disk(p,Y,.106,.052,'liner',12)
        part.disk(p+Y*side*.044,Y,.082,.061,'steel',8)
        part.disk(p+Y*side*.08,Y,.058,.018,'seal',12)
    return Vector((x-.049,y+.36,z-.548))


def plug(part,p,axis):
    u,v,w=frame(axis)
    part.block(p+axis*.019,(.422,.399,.049),'frame',.061,(u,v,w))
    for j in range(4):
        vec=(u*cos(pi/4+j*pi/2)+v*sin(pi/4+j*pi/2))
        part.fastener(p+axis*.042+vec*.212,axis,.023)
    for d,r,l,mat,n in [(.066,.184,.066,'steel',20),(.114,.174,.038,'liner',20),
                        (.169,.169,.09,'ochre',12),(.216,.17,.031,'frame',24),
                        (.26,.136,.067,'bright',20),(.305,.126,.051,'liner',12),
                        (.366,.109,.097,'seal',16),(.425,.113,.055,'steel',16)]:
        part.disk(p+axis*d,axis,r,l,mat,n)
    for j in range(8):
        a=j*pi/4
        r=(u*cos(a)+v*sin(a))
        part.rod(p+axis*.127+r*.167,p+axis*.216+r*.167,.016,'frame',6)
    # Captive lever runs from locking ring all the way to the casing.
    a=p+w*.075+u*.19
    b=p+w*.257+u*.165
    part.beam(a,b,.042,.049,'steel',.008)
    part.disk(a,v,.036,.099,'liner',12)
    part.disk(b,v,.031,.088,'liner',12)
    # Fold-over bails on the two locking rings. The short legs disappear
    # into the ferrule and a knurled grip runs across the thumb end.
    radial=-v if w.z<-.5 else u
    hoop=w.cross(radial)
    q=p+w*.181
    for d in (-1,1):
        pivot=q+hoop*d*.138+radial*.086
        part.disk(pivot,hoop,.043,.076,'steel',10)
        part.rod(pivot,pivot+w*.127+radial*.126,.021,'frame',8)
    end=q+w*.127+radial*.212
    part.disk(end,hoop,.031,.301,'steel',12)
    part.disk(end,hoop,.036,.193,'ochre' if w.z<-.5 else 'old tape',12)
    return p+axis*.429


def shoulder_port(part):
    # Landing on the outside of the south-west shoe, behind the handrail.
    p=Vector((PINS[0].x-.714,PINS[0].y+.481,Z-.399))
    part.block(p-X*.077-Y*.071,(.258,.091,.236),'casting',.014)
    part.block(p-X*.187,(.143,.315,.293),'casting',.052)
    for j in (-.094,.094):
        part.beam(p+Y*j-X*.211,p+Y*j-X*.444-U*.619,.081,.126,'frame')
    part.block(p-X*.379-U*.549,(.238,.438,.489),'liner',.031)
    part.disk(p-X*.296,X,.094,.099,'steel',12)
    part.disk(p-X*.357,X,.058,.04,'liner',6)
    return p-X*.498-U*.559


def cubic(a,b,c,d,t):
    h=1-t
    return a*h**3+b*3*h*h*t+c*3*t*t*h+d*t**3


def umbilical(part,box):
    """Stored bend in microgravity. Match the exit tangent at BOTH plugs.
    Three abrasion saddles strap a small pilot line alongside the main loom."""
    a=plug(part,box,-U)
    b=plug(part,shoulder_port(part),-X)
    joint=Vector((-5.383,PARK.y-5.366,1.327))
    tangent=Vector((.064,.828,.334))
    def path(t):
        if t<.43:
            return cubic(a,a-U*.893,joint-tangent*.825,joint,t/.43)
        return cubic(joint,joint+tangent*1.096,b-X*1.242,b,(t-.43)/.57)
    def triad(t):
        w=(path(t+.001)-path(t-.001)).normalized()
        # Prefer a fixed bias to avoid the frame twisting at the gland.
        u=w.cross(Vector((.23,.742,-.707))).normalized()
        return u,w.cross(u),w
    def offset(t,d,angle):
        u,v,w=triad(t)
        return path(t)+d*(u*cos(angle)+v*sin(angle))
    def pilot(t):
        # Reserve length for replacing the scuffed guard sleeve. The pilot
        # leaves and returns to each clamp before its own protective boot.
        bias=0.
        for left,right,rise in ((.14,.49,.088),(.49,.84,.133)):
            if left<t<right:
                bias=rise*sin(pi*(t-left)/(right-left))**2
        return offset(t,(.116+bias)*min(1,t*13,(1-t)*13),1.23)
    part.hose([path(j/84) for j in range(85)],.077,'lagging',12)
    part.hose([pilot(j/84) for j in range(85)],.024,'casting',8)
    for k in (18,22,51,52,61):
        t=k/84
        axis=(pilot(t+.0004)-pilot(t-.0004)).normalized()
        part.disk(pilot(t),axis,.03,.045,'bone' if k in (18,52) else 'steel',9)
    for t in SADDLES:
        u,v,w=triad(t)
        p=offset(t,.027,1.23)
        part.disk(p,w,.121,.146,'liner',16)
        part.disk(p,w,.124,.062,'steel',16)
        part.block(p-u*.104,(.064,.094,.092),'casting',.014,(u,v,w))
    for t in (.038,.062,.921,.944,.965):
        part.disk(path(t),triad(t)[2],.096,.037,'liner',12)
    chafed_wrap(part,offset)
    # Worn stencil bands at opposite ends of the loom.
    for t in (.216,.239,.766):
        part.disk(path(t),triad(t)[2],.088,.062,'ochre' if t==.216 else 'old tape',16)


def chafed_wrap(part,offset):
    """Overlap of cloth tape, ragged edge lifting just by the centre saddle."""
    rng=Random(SEED+1)
    rows=[]
    for j in range(32):
        ring=[]
        for i in range(16):
            a=tau*i/16
            t=.301+j*.004+.006*sin(a-.31*j)
            if j==31: t+=rng.uniform(-.012,.016)
            r=.091+.0086*sin(1.47*j-a)+rng.uniform(-.002,.002)
            ring.append(offset(t,r,a))
        rows.append(ring)
    first=len(part.f)
    part.sweep(rows,'chalk',True)
    # The folded return of the binding exposes the darker underside.
    for j in (3,9,21,30):
        for k in range(16):
            part.i[first+1+j*16+k]=part.keys.index('lagging')
    for j in range(8):
        a=j*.31+3.21
        length=rng.uniform(.029,.071)
        part.hose([offset(.407+t*length/5,.078+.022*t+.015*sin(t),a+.14*cos(t))
                   for t in range(6)],.008+.005*rng.random(),'old tape' if j%3 else 'bone',5)


# --- Car 12 finishes and repairs ---

def old_lacquer(obj,label,tint,spots,blend=.32):
    """Retain shared's chip, grain and roughness nodes. A low-frequency
    exposure mask acts across the raised stripe AND the underlying enamel."""
    mat=obj.active_material.copy()
    mat.name=PREFIX+'12_'+label
    obj.active_material=mat
    tree=mat.node_tree
    bs=tree.nodes.get('Principled BSDF')
    color=bs.inputs['Base Color'].links[0].from_socket
    rough=bs.inputs['Roughness'].links[0].from_socket
    link=tree.links.new
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def op(kind,a,b,x,y):
        n=node('Math',x,y)
        n.operation=kind
        for i,data in enumerate((a,b)):
            if isinstance(data,(int,float)): n.inputs[i].default_value=data
            else: link(data,n.inputs[i])
        return n.outputs[0]
    tinting=node('MixRGB',32,357)
    tinting.blend_type='MULTIPLY'
    tinting.inputs[0].default_value=1.
    tinting.inputs[2].default_value=(*tint,1.)
    link(color,tinting.inputs[1])
    painted=tinting.outputs[0]
    if spots:
        world=node('NewGeometry',-1600,-1092).outputs['Position']
        patch=None
        for j,i in enumerate(spots):
            p,d=UV_SPOTS[i]
            y=-754-j*300
            sub=node('VectorMath',-1370,y)
            sub.operation='SUBTRACT'
            link(world,sub.inputs[0])
            sub.inputs[1].default_value=PARK+Vector(p)
            div=node('VectorMath',-1185,y)
            div.operation='DIVIDE'
            link(sub.outputs[0],div.inputs[0])
            div.inputs[1].default_value=d
            norm=node('VectorMath',-988,y)
            norm.operation='LENGTH'
            link(div.outputs[0],norm.inputs[0])
            metric=norm.outputs['Value']
            patch=metric if patch is None else op('MINIMUM',metric,patch,-790,-787)
        grain=node('TexNoise',-1148,-1406)
        grain.inputs['Scale'].default_value=7.6
        grain.inputs['Detail'].default_value=5.
        grain.inputs['Roughness'].default_value=.68
        link(world,grain.inputs['Vector'])
        broken=op('MULTIPLY',grain.outputs['Fac'],4.9,-840,-1223)
        edge=op('SUBTRACT',broken,patch,-562,-990)
        fade=node('MapRange',-352,-954)
        link(edge,fade.inputs['Value'])
        for name,value in (('From Min',1.39),('From Max',2.39),('To Min',0.),('To Max',blend)):
            fade.inputs[name].default_value=value
        n=node('MixRGB',303,342)
        link(fade.outputs[0],n.inputs[0])
        link(painted,n.inputs[1])
        n.inputs[2].default_value=shared.linear('#DBCEB2' if 'Belly' not in label else '#B6AE9D')
        painted=n.outputs[0]
        rough=op('ADD',rough,op('MULTIPLY',.59,fade.outputs[0],-70,-688),258,-467)
    link(rough,bs.inputs['Roughness'])
    link(painted,bs.inputs['Base Color'])
    bs.location=(573,297)
    tree.nodes.get('Material Output').location=(916,292)


def handling_wear(mat, abrasions, belly, ink=False, stripe=False):
    """Project one wear field in metres across enamel and both stencil colours.
    The marks follow the dogs and lift pads. Received end plates lose more
    of their carbon print than the shaded door, particularly on the old half.
    """
    tree=mat.node_tree
    bs=tree.nodes.get('Principled BSDF')
    link=tree.links.new
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y-1900)
        return n
    def feed(value,socket):
        if isinstance(value,bpy.types.NodeSocket):
            link(value,socket)
        else:
            socket.default_value=value
    def math2(op,a,b,x,y):
        n=node('Math',x,y)
        n.operation=op
        feed(a,n.inputs[0])
        feed(b,n.inputs[1])
        return n.outputs[0]
    def fade(value,a,b,lo,hi,x,y):
        n=node('MapRange',x,y)
        for k,v in enumerate((value,a,b,lo,hi)):
            feed(v,n.inputs[k])
        return n.outputs[0]
    def mix(value,a,b,x,y,mode='MIX'):
        n=node('MixRGB',x,y)
        n.blend_type=mode
        for k,v in enumerate((value,a,b)):
            feed(v,n.inputs[k])
        return n.outputs[0]
    p=node('NewGeometry',-3020,-140)
    coord=node('SeparateXYZ',-2820,-140)
    link(p.outputs['Position'],coord.inputs[0])
    east,north,z=coord.outputs
    u=math2('SUBTRACT',PARK.y,north,-2640,-200)
    v=east if belly else math2('SUBTRACT',z,2.9975,-2640,-370)
    planar=node('CombineXYZ',-2440,-290)
    link(u,planar.inputs[0])
    link(v,planar.inputs[1])
    zoom=node('VectorMath',-2220,-270)
    zoom.operation='MULTIPLY'
    zoom.inputs[1].default_value=(.163,.163,1) if not belly else (.144,.144,1)
    link(planar.outputs[0],zoom.inputs[0])
    move=node('VectorMath',-2030,-270)
    move.operation='ADD'
    move.inputs[1].default_value=(.60,.477,.0) if not belly else (.23,.53,.0)
    link(zoom.outputs[0],move.inputs[0])
    photo=node('TexImage',-1830,-210)
    photo.image=abrasions
    link(move.outputs[0],photo.inputs['Vector'])
    rubbed=fade(photo.outputs[0],.127,.405,0.,1.,-1470,-285)
    # Narrow seal shadow and broad handling marks never run down in vacuum.
    a=math2('ABSOLUTE',u,0,-2300,-720)
    b=math2('ABSOLUTE',v,0,-2300,-910)
    if belly:
        b=math2('ABSOLUTE',math2('SUBTRACT',b,1.94,-2100,-910),0,-1920,-910)
        edge=math2('MAXIMUM',fade(a,2.21,2.46,0,.71,-1640,-740),
                    fade(b,.843,1.095,0,.86,-1640,-1020),-1430,-785)
    else:
        edge=math2('MAXIMUM',fade(a,2.52,2.789,0,.93,-1840,-720),
                    fade(b,2.155,2.48,.0,1.,-1840,-975),-1620,-750)
        bevel=math2('ADD',a,b,-2100,-1220)
        edge=math2('MAXIMUM',edge,fade(bevel,4.5,4.78,0.,1.,-1840,-1230),-1420,-775)
    field=node('TexNoise',-2070,112)
    field.inputs['Scale'].default_value=1.17
    field.inputs['Detail'].default_value=5.
    field.inputs['Roughness'].default_value=.6
    link(planar.outputs[0],field.inputs[0])
    r=field.outputs['Fac']
    vs=fade(r,.263,.716,.77,1.08,-1460,130)
    color=bs.inputs['Base Color'].links[0].from_socket
    rough=bs.inputs['Roughness'].links[0].from_socket
    color=mix(1.,color,vs,-1240,165,'MULTIPLY')
    if not ink:
        edgefilm=math2('MULTIPLY',fade(r,.24,.7,.12,.63,-1200,-580),edge,-971,-486)
        color=mix(edgefilm,color,shared.linear('#514B41' if belly else '#827869'),-813,163)
    exposed=fade(edge,0.,1.,.235 if ink else .238,.707,-1165,-817)
    loss=math2('MULTIPLY',rubbed,exposed,-919,-257)
    ground='#887F70' if belly else '#A79A86' if ink or stripe else '#655E53'
    if belly and ink:
        # One half of the rear 2 was abraded before the panel was recoated.
        aft=fade(east,.91,1.3,0,1,-2064,-1523)
        strip=fade(u,-.52,-.288,0,1,-2064,-1795)
        band=fade(b,.028,.486,.821,0,-2064,-2023)
        torn=fade(r,.255,.611,.19,.99,-1867,-2139)
        worn=math2('MULTIPLY',band,torn,-1570,-2080)
        aftDigit=math2('MULTIPLY',aft,strip,-1570,-1559)
        erase=math2('MULTIPLY',worn,aftDigit,-1331,-1807)
        loss=math2('MAXIMUM',loss,erase,-755,-260)
        ground='#665D51'
    link(mix(loss,color,shared.linear(ground),-533,102),bs.inputs['Base Color'])
    link(math2('ADD',rough,math2('MULTIPLY',rubbed,.17,-799,-702),-481,-591),
         bs.inputs['Roughness'])


def patina(car):
    import assets
    abrasion=bpy.data.images.load(assets.path('acg_paintedmetal004','rough'),check_existing=False)
    abrasion.name=PREFIX+'Enamel abrasion'
    abrasion.colorspace_settings.name='Non-Color'
    for ob in car.children:
        tag=ob.name.removeprefix(PREFIX+'12_')
        if tag.startswith('PV - cell field'):
            receiver_glass(ob)
        elif tag.startswith('Freight door') and ob.data.vertices[0].co.y<0:
            old_lacquer(ob,'Long stay enamel',(.994,.996,.959),(0,1),.67)
            handling_wear(ob.active_material,abrasion,False)
        elif tag.startswith('Broken sash') and ob.data.vertices[0].co.y<0:
            old_lacquer(ob,'Faded shoulder',(.93,1.177,1.34),(1,),.259)
            handling_wear(ob.active_material,abrasion,False,stripe=True)
        elif tag.startswith('Fleet 12'):
            p=ob.data.vertices[0].co
            if p.z<0 or (p.y<0 and p.z<5.5):
                # Chalking in the carbon pigment. Leave both silhouettes intact.
                if p.z<0 and p.y>0:
                    # The old panel still fits its recess. Only the re-cut mask
                    # was applied off centre, turned three degrees at the shop.
                    ang=math.radians(3)
                    for v in ob.data.vertices:
                        dx,dy=v.co.x+.42,v.co.y-1.94
                        v.co.x=-.36+dx*cos(ang)-dy*sin(ang)
                        v.co.y=1.94+dx*sin(ang)+dy*cos(ang)
                    ob.data.update()
                tint=(2.4,2.13,1.75) if p.z<0 else (1.6,1.42,1.36)
                old_lacquer(ob,'Return stencil',tint,())
                handling_wear(ob.active_material,abrasion,p.z<0,ink=True)
        elif tag.startswith(('Folded radiator','Radiator back')) and ob.location.x>0:
            leaf_age(ob,tag)
        elif tag.startswith('Cap plate') and ob.location.z<0:
            west=ob.location.y<0
            tint=(.325,.330,.341) if west else (.185,.213,.249)
            old_lacquer(ob,'Belly enamel',tint,(2,) if west else (),.22)
            handling_wear(ob.active_material,abrasion,True)
        elif tag.startswith('End stripe') and ob.data.vertices[0].co.z<0:
            west=ob.data.vertices[0].co.y<0
            tint=(.391,.444,.469) if west else (.25,.335,.394)
            old_lacquer(ob,'Belly stripe',tint,(2,) if west else (),.107)
            handling_wear(ob.active_material,abrasion,True,stripe=True)


# Two slim replacements are set 30 mm below the old heat spreaders.
SLIM={(-1,1),(1,4)}


def leaf_age(ob,tag):
    half=-1 if ob.location.y<0 else 1
    j=round(ob.location.z/1.216+2.5)
    key=half,j
    if tag.startswith('Radiator back'):
        if key in SLIM:
            # Plane the carrier seat while retaining the inner mounting face.
            ob.scale.x=.062/.092
            ob.location.x-=.015
        return
    if key in SLIM:
        ob.location.x-=.030
    if key==(-1,2):
        spare=shared._surface(PREFIX+'12_Service cassette','#9CA4A6',.68,.34)
        ob.active_material=shared._finish(spare,(.9,.67,8.),.43)
        return
    tint={(-1,1):(.607,.567,.513),(-1,3):(.836,.845,.866),
          (1,0):(.596,.626,.635),(1,4):(.72,.683,.596),
          (1,3):(.88,.882,.94),(-1,5):(.857,.759,.65)}.get(key)
    if tint: old_lacquer(ob,'Exposed ceramic',tint,())


def radiator_service(part):
    """Folding handles live on the manifold rails. The replacement
    cassette's small test lid is propped open, clear of the adjacent pack."""
    for half,j in sorted(SLIM):
        for s in (-1,1):
            # Two landing channels carry the original fasteners and tongues
            # over the shallower skin. Keep the interface to the hinge flush.
            part.block((2*half+s*.723,PARK.y-3.759,(j-2.5)*1.216),
                       (.121,.037,1.057),'tread' if j==4 else 'casting',.011)
    for k,(half,edge,z,length) in enumerate(((-1,-1,2.967,.59),(-1,-1,1.885,.548),
                                        (-1,1,1.858,.469),(-1,-1,-.623,.685),
                                        (-1,1,-2.911,.458),(1,-1,.662,.559),
                                        (1,-1,-1.848,.595))):
        p=Vector((2*half+.904*edge,PARK.y-3.738,z))
        start,end=p-U*length*.5,p+U*length*.5
        reach=.207 if edge<0 else .18
        for q in (start,end):
            part.block(q-Y*.041,(.129,.108,.083),'frame',.017)
            part.disk(q-Y*.103,Y,.047,.044,'steel',8)
        part.hose([start-Y*.091,start-Y*(reach-.044),start-Y*reach+U*.035,
                   end-Y*reach-U*.039,end-Y*(reach-.041),end-Y*.099],
                   .027 if k!=3 else .034,'ochre' if k in (0,1,3,6) else 'satin',8)
        if k in (1,3):
            part.disk(start-Y*reach+U*.131,U,.034,.068,'liner',10)
    p=Vector((-2.034,PARK.y-3.778,-.608))
    part.plate(p,shared._oct(-.563,-.448,.563,.448,.068),.029,'liner',X,U)
    part.plate(p-Y*.03,shared._oct(-.536,-.403,.542,.404,.04),.04,'frame',X,U)
    part.plate(p-Y*.053,shared._oct(-.463,-.326,.463,.326,.047),.016,'seal',X,U)
    # Two shut-off nipples and a jumper lead, secured at both ends.
    for d in (-1,1):
        q=p-Y*.081+X*.222*d
        part.disk(q,Y,.123,.091,'steel',12)
        part.disk(q-Y*.068,Y,.097,.056,'liner',8)
        part.disk(q-Y*.117,Y,.065,.064,'ochre' if d<0 else 'tread',10)
    a=p-Y*.225-X*.222
    b=p-Y*.225+X*.222
    part.hose([cubic(a,a-Y*.234+U*.218,b-Y*.223+U*.109,b,j/12) for j in range(13)],
              .035,'lagging',8)
    hinge=p-Y*.078+X*.539
    turn=math.radians(40)
    along=-X*cos(turn)-Y*sin(turn)
    inside=-X*sin(turn)+Y*cos(turn)
    # The crease and riveted skin catch the underside light at different angles.
    part.plate(hinge,shared._oct(-.014,-.426,1.091,.426,.059),.042,'steel',along,U)
    part.plate(hinge+inside*.02,shared._oct(.084,-.348,1.024,.362,.055),.019,'casting',along,U)
    for j in (-1,1):
        part.disk(hinge+U*.263*j,U,.064,.238,'frame',12)
        part.disk(hinge+U*.396*j,U,.04,.041,'bright',8)
        part.block(hinge+along*.52+U*j*.221+inside*.042,(.825,.026,.057),
                   'tread',.008,(along,U,inside))
    part.beam(hinge-X*.54+U*.367,hinge+along*.635+U*.358,.047,.04,'steel',.003)
    part.disk(hinge+along*.914+inside*.041,inside,.081,.043,'steel',12)
    part.disk(hinge+along*.914+inside*.067,inside,.049,.035,'liner',8)


def keeper_repair(part):
    # Shear doubler slipped beneath one door dog and a handful of long
    # irregular handling strikes. Keep the number's mask intact.
    j=PARK.y+2.566
    z=1.407
    part.plate((-3.176,j,z),[(-.223,-.16),(-.172,-.255),(.192,-.263),(.192,.246),
               (-.12,.252),(-.223,.147)],.011,'tread')
    for dz in (-.193,.188):
        for dy in (-.115,.115):
            part.disk((-3.185,j+dy,z+dz),X,.026,.014,'liner',10)
    part.block((-3.189,j-.117,z-.043),(.014,.056,.168),'ochre',.004)
    # Paint polished to primer between the frequently gripped latch and seal.
    rng=Random(SEED+8)
    for i in range(9):
        y=j-rng.uniform(.22,.39)
        dz=rng.uniform(-.13,.163)
        h=rng.uniform(.003,.017)
        d=rng.uniform(.053,.265)
        part.plate((-3.1733-i*.00008,y,z+dz),[(0,0),(-d*.13,h*.79),(-d*.71,h*.39),
                   (-d,-h*.33),(-d*.818,-h*.76),(-d*.219,-h)],.002,
                   'lagging' if i%3 else 'chalk')


def refit(part):
    """Field patch over a cracked skin at the north lift. Keep clear of
    the hinge knuckle and run the two new edges under the coaming bolts."""
    anchor=Vector((-3.174,PARK.y,0))
    outline=[(2.698,4.269),(2.698,4.951),(2.268,5.381),
             (2.214,5.381),(2.213,5.106),(1.977,5.066),
             (1.977,4.506),(2.121,4.268)]
    part.plate(anchor-X*.003,outline,.009,'binding')
    inset=[(2.681,4.286),(2.681,4.944),(2.262,5.364),
           (2.226,5.364),(2.226,5.095),(1.996,5.052),(1.996,4.514),
           (2.129,4.286)]
    part.plate(anchor-X*.012,inset,.014,'enamel spare')
    for i,(d,z) in enumerate(((2.632,4.351),(2.627,4.935),(2.302,5.249),
                              (2.056,4.976),(2.058,4.558),(2.149,4.35))):
        p=anchor-X*.019+Y*d+U*z
        part.disk(p,X,.029,.009,'tread' if i!=2 else 'frame',8)
        part.disk(p-X*.007,X,.017,.009,'bright' if i==3 else 'steel',6)
    # Flecks of spalled paint around tiny impacts. Dark core, bright torn lip.
    rng=Random(SEED+73)
    for yc,zc,count in ((.674,4.572,7),(2.462,2.293,4),(-1.059,1.543,5),
                        (-2.375,1.224,3),(.802,.827,5)):
        for i in range(count):
            y=yc+rng.uniform(-.225,.233)
            z=zc+rng.uniform(-.164,.19)
            x=-3.176 if y<-.81-.196*(z-.62) and y>-1.86-.196*(z-.62) else -3.174
            r=rng.uniform(.008,.021)
            p=Vector((x,PARK.y+y,z))
            part.disk(p,X,r,.0028,'tread' if i%3 else 'casting',6)
            if i%3:
                part.disk(p-X*.0013+U*r*.44,X,r*.58,.0017,'steel',6)
    # Two patches of transfer foil beneath a removed load ticket.
    p=Vector((-3.174,PARK.y-.42,1.047))
    for off in (0.,.174):
        part.plate(p+U*off,[(0,0),(.114,.001),(.268,.006),(.268,.025),
                           (.127,.027),(.085,.021),(.0,.024)],.003,'bone')
    part.block((-3.183,PARK.y-2.38,1.483),(.017,.13,.068),'tread',.006)


def rear_end(part):
    """Oxide over the old rub on the aft stencil, and a stiff red
    inspection flag fastened to the last clamp on the service cheek."""
    # Marks on the old number bleed across a re-lacquered area.
    rng=Random(SEED+32)
    for j in range(10):
        x=rng.uniform(1.667,2.042)
        y=PARK.y+rng.uniform(-.152,.41)
        length=rng.uniform(.193,.616)
        w=rng.uniform(.006,.038)
        part.plate((x,y,-5.9696-.00019*j),[(0,0),(-w*.75,-.054),(-.044,-length),
                   (-.037,-length*.71),(w,-.083)],.00067,
                   'rub' if j%4 else 'casting',X,Y)
    # Clamp at the end of the bundled leads grips the return loop.
    p=Vector((1.339,PARK.y-2.633,-5.818))
    part.block(p,(.127,.371,.087),'frame',.026)
    part.disk(p-Y*.189,Y,.071,.053,'steel',12)
    part.disk(p-Y*.222,Y,.042,.028,'liner',6)
    q=p-Y*.24-U*.015
    part.hose([p-Y*.205+X*.062,q+X*.082-U*.048,q-U*.075,
               q-X*.061-U*.046,p-Y*.211-X*.045],.012,'steel',7)
    # Stiff woven streamer, permanently folded back from the eyelet.
    # The free end sits above Z=-6 in the parked envelope.
    start=q-U*.053
    rows=[]
    for j in range(19):
        t=j/18
        p=start+Vector((-.122*t+.058*sin(3.5*t),-.419*t,
                        -.044*sin(5.9*t)+.054*t*t))
        a=-.45+.46*t+.39*sin(4.5*t)
        u=(X*cos(a)+U*sin(a))
        v=(X*sin(a)-U*cos(a))
        d=.074-.011*(j in (0,18))
        rows.append([p+u*d+v*.004,p-u*d+v*.004,p-u*d-v*.004,p+u*d-v*.004])
    startface=len(part.f)
    part.sweep(rows,'flag',True)
    for j in (3,12,14):
        for k in range(4):
            part.i[startface+1+j*4+k]=part.keys.index('rub')
    part.disk(start,Y,.033,.032,'bright',8)


def receiver_glass(field):
    """Weathered antireflection film. A few groups have been re-strung.
    Retain shared pitch, chamfers and the thin conducting lands."""
    mesh=field.data
    for ix,lo,hi,rough in ((0,'#16283C','#293952',.282),
                           (6,'#1F253B','#313755',.308),
                           (7,'#203049','#33445A',.273)):
        mat=mesh.materials[ix].copy()
        mat.name=PREFIX+'12_Batch %d'%ix
        mesh.materials[ix]=mat
        t=mat.node_tree
        bs=t.nodes.get('Principled BSDF')
        n=t.nodes.new('ShaderNodeNewGeometry')
        n.location=(-800,100)
        mix=t.nodes.new('ShaderNodeMixRGB')
        mix.location=(-454,210)
        mix.inputs[1].default_value=shared.linear(lo)
        mix.inputs[2].default_value=shared.linear(hi)
        t.links.new(n.outputs['Random Per Island'],mix.inputs[0])
        t.links.new(mix.outputs[0],bs.inputs['Base Color'])
        ramp=t.nodes.new('ShaderNodeMapRange')
        ramp.location=(-457,-96)
        ramp.inputs[3].default_value=rough-.065
        ramp.inputs[4].default_value=rough+.107
        t.links.new(n.outputs['Random Per Island'],ramp.inputs[0])
        t.links.new(ramp.outputs[0],bs.inputs['Roughness'])
    # Maintenance groups of four by four, one half-row still from the first batch.
    for face in mesh.polygons:
        if face.material_index not in (0,6,7): continue
        center=face.center
        cell=(math.floor(center.x/.64),math.floor((center.z+2.67)/.64))
        if cell in ((0,-2),(1,-2),(1,-3),(-1,2)):
            face.material_index=7
        elif cell in ((2,1),(2,0)):
            face.material_index=6


def screen_cover(part):
    """A soft guard laced over the north edge of the folded collector.
    Four straps hold the pleats flat at the bezel, the long hem is in
    tension. No weight-driven sag. s runs round the lip, u across the pad.
    """
    c=PARK-X*3.317-U*2.67
    angle=-.45
    n=Y*cos(angle)+U*sin(angle)
    t=-Y*sin(angle)+U*cos(angle)
    radius=2.313
    span=1.103
    ties=(.029,.331,.719,.969)
    def point(u,s):
        a=(2*s-1)*span
        # A straight hem with two shortened corners and an arced outer edge.
        y=radius*sin(a)
        w=radius*cos(a)
        lip=.857+.026*sin(8*s+.2)+.019*sin(19*s-.87)
        x=lip+u*(w-lip)
        y-=.016*(1-u)*sin(11*u+.33)*cos(3*s)
        slack=sin(pi*u)*sin(pi*s)
        # Toward the two central keepers the fabric gathers in little fans.
        h=.105+.025*sin(pi*s)+.069*slack
        h+=.024*sin(x*11+y*9+.75*sin(6*y))+.013*sin(22*x-6*y+1.5*sin(5*y))
        h+=.017*cos(y*13+x*5+.88*sin(8*y))*sin(13*s+3.4*u)
        h+=.009*sin(35*y-7*x+.86*sin(9*x))+.006*cos(39*x+14*y)
        for v in ties:
            dst=s-v
            h+=.035*sin(66*dst/(1.4-.9*u)+.77)*math.exp(-abs(dst)*14)*(.3+.7*u)
            h-=.048*math.exp(-520*dst*dst)*(.21+.79*u)
        h+=.012*sin(23*s+2*u)*cos(11*s-3*u)
        h-=.024*math.exp(-380*(u-.064)**2)
        # Between the stiff sewn seams the sheathing springs out. A diagonal
        # pinch at the patch and small fans at the tie bands follow the load.
        h+=.031*(.62+.38*sin(7*u))*math.sin(pi*(s-.042)*4.4)**2
        h-=.057*math.exp(-1650*(s-.5)**2)*sin(pi*u)
        h-=.044*math.exp(-915*(s-.55-.12*u)**2)*sin(pi*u)
        h+=.021*math.exp(-31*(s-.721)**2)*sin(32*u-28*s+2*sin(17*s))
        h+=.022*math.exp(-58*(s-.236)**2)*cos(25*u+56*s)
        return c+n*x+t*y-X*max(.046,h)
    # The same surface samples carry the sewn edge, the fabric and the tapes.
    cols,rows=20,70
    start=len(part.v)
    for j in range(rows+1):
        for i in range(cols+1):
            part.v.append(point(i/cols,j/rows))
            if not i or not j: continue
            k=len(part.v)-1
            edge=i in (1,cols) or j in (1,rows)
            mat='binding' if edge else 'screen'
            if not edge and j<35: mat='silver cloth'
            if i==1: mat='seam'
            if j==35: mat='rib tape'
            if j==36: mat='seam'
            part.face((k-cols-2,k-1,k,k-cols-1),mat,True)
    # Return the padded selvedge to the glass. The perimeter has real thickness.
    border=[start+j*(cols+1) for j in range(rows)]
    border+=[start+rows*(cols+1)+i for i in range(cols)]
    border+=[start+j*(cols+1)+cols for j in range(rows,0,-1)]
    border+=[start+i for i in range(cols,0,-1)]
    bottom=len(part.v)
    for idx in border:
        p=part.v[idx].copy()
        p.x=-3.322
        part.v.append(p)
    for i,idx in enumerate(border):
        j=(i+1)%len(border)
        part.face((idx,bottom+i,bottom+j,border[j]),'binding',True)
    # Turned-back hem. A doubled, conductive bias tape follows the cord.
    # It is bound more tightly near the two end buckles.
    bead=[]
    for j in range(rows+1):
        s=j/rows
        a=(.014+.019*sin(pi*s))*(.90+.12*sin(25*s))
        p=point(0,s)
        bead.append([p-X*.011+n*(2*a),p-X*.017+n*.009,p-n*.018-X*.005,
                     p-n*.024+X*.016,p+X*.031-n*.006,p+X*.018+n*a])
    first=len(part.f)
    part.sweep(bead,'binding',True)
    if 'steel' not in part.keys: part.keys.append('steel')
    for j in range(rows):
        part.i[first+j*6+1]=part.keys.index('seam' if j in (18,19,55,56,57,58) else 'binding')
        part.i[first+j*6+2]=part.keys.index('steel' if 44<j<58 else 'seam')
    # Creased reinforcement pads sewn down beneath the centre straps.
    for j in (1,2):
        low=(.0,.04,.256,.0)[j]
        for side in (-1,1):
            fold=[]
            for k in range(12):
                u=low+.39*k/11
                s=ties[j]+(-.047 if j==1 else .036)*(1-u)
                v=side*(.012+.008*(1-k/11))
                p=point(u,s+v)-X*.004
                fold.append(p)
            part.hose(fold,.013,'seam' if j==1 else 'binding',6)
    # Narrow webbing with folded ends. Vary the run-in and clamp width.
    for j,v in enumerate(ties):
        a=(2*v-1)*span
        radial=n*cos(a)+t*sin(a)
        along=-n*sin(a)+t*cos(a)
        low=(.03,.06,.203,.11)[j]
        color='sling' if j!=2 else 'bone'
        band=(.042,.052,.058,.042)[j]
        path=[]
        for k in range(22):
            u=low+(1-low)*k/21
            s=v+(.007,-.047,.036,-.005)[j]*(1-u)
            p=point(u,s)-X*.011
            transverse=(point(u,s+.001)-point(u,s-.001)).normalized()
            # Keep the width at the two end gussets even as the pad narrows.
            axis=(along if j in (0,3) else t).lerp(transverse,.35).normalized()
            path.append([p-axis*band+X*.007,p+axis*band+X*.007,
                         p+axis*band-X*.007,p-axis*band-X*.007])
        bolt=c+radial*2.436-X*.069
        path.append([bolt-along*band+X*.005,bolt+along*band+X*.005,
                     bolt+along*band-X*.005,bolt-along*band-X*.005])
        part.sweep(path,color,True)
        part.block(bolt+X*.017,(.108,.181,.026),'liner',.018,(radial,along,X))
        part.block(bolt-X*.009,(.094,.153,.017),'satin',.015,(radial,along,X))
        part.disk(bolt-X*.028,X,.038,.025,'casting',8)
        part.disk(bolt-X*.043,X,.022,.016,'satin',6)
        if j==1 or j==2:
            # Slipping loops rest on the web rather than floating over the pad.
            p=sum(path[13],Vector())*.25
            part.block(p-X*.01,(.112,.171,.028),'chalk' if j==1 else 'casting',.014,(n,t,X))
            part.block(p-X*.024,(.047,.102,.008),color,.004,(n,t,X))
    # A stitched repair near one pull. Its corners follow the wrinkles.
    start=len(part.v)
    for j in range(6):
        for i in range(6):
            p=point(.12+i*.042,.554+j*.011+i*.0014)
            part.v.append(p-X*.004)
            if i*j:
                k=len(part.v)-1
                part.face((k-7,k-1,k,k-6),'old tape' if j<5 else 'sling',True)


def receiver_service(part):
    """West receiver. Exposed conductor ends, strain relief and inspection
    tabs at the edges of the black glass. Preserve all the underlying tiles."""
    c=PARK-X*3.317-U*2.67
    # Flat foil solder tails, very dark between the exposed test lands.
    for k in range(-3,4):
        d=k*FIELD_PITCH
        h=math.sqrt(2.36**2-d*d)
        if k in (-3,-2,0,3):
            part.block(c+Y*d,(.0024,.012,h*1.994),'tread')
        else:
            part.block(c+Y*d,(.0024,.009,h*1.994),'henna')
        part.block(c+U*d-X*.0019,(.002,.995*h*2,.009),'henna' if k%2 else 'frame')
    for i,(j,k) in enumerate(PAD_STRINGS):
        p=c+Y*j*FIELD_PITCH+U*k*FIELD_PITCH
        part.plate(p-X*.006,shared._oct(-.123,-.081,.123,.081,.022),.015,'liner')
        for u in (-1,0,1):
            q=p+Y*.069*u-X*.016
            part.block(q,(.009,.04,.103),'henna')
            part.block(q-X*.008+U*.014,(.012,.039,.046),'ochre' if i!=2 else 'steel')
    # Two repair straps across isolated rim joint pairs. One dull washer.
    for a in (pi/8,pi*.875):
        v=Y*cos(a)+U*sin(a)
        t=Y*sin(a)-U*cos(a)
        p=c+v*2.438-X*.052
        part.block(p,(.108,.256,.022),'frame',.026,(v,t,-X))
        for sign in (-1,1):
            q=p+t*sign*.089
            part.disk(q-X*.012,X,.034,.014,'liner',12)
            part.disk(q-X*.026,X,.025,.02,'steel' if sign==1 else 'tread',6)
    # Marked stow-lock tabs edge-on in the wide. Narrow dim accents
    # near the lower hinges carry scale without lighting the parked car.
    for f in (-1,1):
        q=Vector((-3.251,PARK.y+f*.76,-5.33))
        part.block(q-X*.131,(.058,.087,.151),'liner',.016)
        part.block(q-X*.164,(.012,.048,.098),'ochre')
        for d in (-1,1):
            part.disk(q-X*.178+U*.032*d,X,.013,.017,'steel',8)


def old_car(col,mats):
    car = base.collect(shared.car(base.PARK,base.GEO_ROT,'SIDING_12_',geo=True,number='12'),col)
    patina(car)
    part=Part('12_Cam doubler')
    keeper_repair(part)
    refit(part)
    rear_end(part)
    part.mesh(col,mats)
    part=Part('12_Manifold inspection')
    radiator_service(part)
    part.mesh(col,mats)
    part=Part('12_Receiver terminations')
    receiver_service(part)
    part.mesh(col,mats)
    part=Part('12_Receiver service blanket')
    screen_cover(part)
    part.mesh(col,mats)
    return car


# --- Assembly ---

def build():
    """The package entry point. Leaves frames, lights and camera untouched."""
    col=bpy.data.collections.new('SIDING')
    bpy.context.scene.collection.children.link(col)
    mats=palette()
    old_car(col,mats)
    for x,name in zip(RAILS,('West','East')):
        part=Part(name+' branch')
        branch(part,x)
        if x<0:
            parking_index(part,x,PINS[INDEX_BOGIE].y+YOKE_STANDOFF)
            rake_service(part,x)
        part.mesh(col,mats)
    part=Part('Park dogs and rail gauges')
    wheel_keys(part)
    bay_plates(part)
    part.mesh(col,mats)
    part=Part('Service takeup')
    tool_return(part)
    part.mesh(col,mats)
    for j,y in enumerate(PEDESTAL_Y):
        part=Part('Bearing pedestal %d'%j)
        pedestal(part,y)
        part.mesh(col,mats)
    for j,y in enumerate(TIE_Y):
        part=Part('Head tie %d'%j)
        tie(part,y)
        part.mesh(col,mats)
    for i,p in enumerate(PINS):
        y=p.y+math.copysign(YOKE_STANDOFF,p.y-PARK.y)
        if i%2==0:
            part=Part('Travelling yoke %d'%(1+i//2))
            yoke(part,y)
            part.mesh(col,mats)
        part=Part('Clamp %d'%i)
        jaw(part,p)
        part.mesh(col,mats)
        part=Part('Guide bogie %d'%i)
        bogie(part,RAILS[i%2],y,i)
        part.mesh(col,mats)
    part=Part('Junction unit')
    port=service_box(part)
    part.mesh(col,mats)
    part=Part('Park harness')
    umbilical(part,port)
    part.mesh(col,mats)
