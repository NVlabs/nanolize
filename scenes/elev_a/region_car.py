"""Sealed freight 07. All dimensions local to the shared car, in metres.
Build the common machine once. The rest of this module dresses that machine.
In these functions e is the sign of X and s the sign of Y. On the -Y door,
d measures distance south (world y = -d). The common panel front is at 3.173.
Detail.flush joins all static fittings of one material at the local origin.

For S2 start with grip_bank / telltale / telltale_mount. Only the existing
drum pivots get S2 keys expressed in S3 time. For S3, history paints the
service mask, face_paint applies it, strike follows the common nick, and
seal_wire carries both release impulses. For S4 see belly_finish and
belly_harness. Everything is built once and baked into ordinary scene data.
"""
import math
from math import pi, tau, sin, cos
import random
import bpy
from mathutils import Vector
import base, shared

SEED = 310712
RETURN_COUNT = 31
RADIATOR_BAYS = 6
RECEIVER_GRID = 30
CAP_FASTENER_RUNS = (-1,0,1)
GRIP_HEIGHTS = (2.04,2.89,4.54)
INSPECTION_AT = ((-2.357,1.121),(2.562,3.624))
WRENCH_SCARS = ((-2.74,1.889,.066,-1.23),(-.601,.555,.052,-.63),
                (-2.74,3.539,.073,-.73),(2.74,3.264,.068,2.17))
RIM_SCARS = (1.736,2.155,.516)
GASKET_PRINTS = ((-2.54,1.718,.388,.276),(2.68,3.324,-.69,.171),(-1.48,.548,.051,.218))

TAKE_UP = .0065
LEVER_RADIUS = .25
LEVER_SWEEP = .30 / LEVER_RADIUS
LEVER_HUB = (3.389, -3.163, 2.28)
DOGS = ((-1,1.41),(-1,3.97),(1,1.41),(1,3.97))
SEALS = ((-1,1.41),(1,3.97))
SIDES = (-1,1)
DRIVE_Z = tuple(i*shared.DRUM_PITCH for i in range(-2,3))


class Detail(shared._Build):
    """Use the common turned parts, folded sheets and batched fittings."""
    def __init__(self, root, coll):
        self.root, self.collection, self.p = root, coll, 'CAR_'
        self.rand = random.Random(SEED)
        self.m = {k:bpy.data.materials['CAR_'+k] for k in
                  (*shared._FINISHES, 'Titanium forgings', 'Nickel seat')}
        self.m['iron'] = self.m['Titanium forgings']
        self.m['silver'] = self.m['Nickel seat']
        self.f = shared._Fittings(self)

    def flush(self, title):
        for mat,(v,f,s) in self.f.groups.items():
            ob=self.mesh(title,v,f,mat)
            ob.data.polygons.foreach_set('use_smooth',s)
        self.f.groups.clear()


def grip_bank(b):
    # Moving axle centres on north bank only. The pre-existing actions on
    # the rotors are tagged in S3 time, hence the offset on just those keys.
    start,end=base.GRIP_FRAMES
    offset=base.OFFSET['S2']-base.OFFSET['S3']
    for ob in b.root.children:
        rotor=ob.get('roll_sign',0)>0
        journal=ob.name.startswith('CAR_Journal slide') and ob.location.y>0
        if rotor or journal:
            closed=ob.location.y
            for fr,d in ((start,TAKE_UP),(end-3,.0011),(end,0.)):
                ob.location.y=closed+d
                ob.keyframe_insert('location',index=1,frame=fr+(offset if rotor else 0))
            if journal:
                base.cue(ob,'S2')
    m=b.m
    # Followers extend from the slides, along the clear side of the spring
    # packs, offset 151 mm vertically to clear the cupped washers.
    # No added geometry can touch the four running faces.
    shuttle=b.empty('Preload crossheads',(0,0,0))
    for e in SIDES:
        for z in DRIVE_Z:
            b.cyl('Follower sleeve',(e*1.905,.711,z+.151),.065,.222,m['graphite'],'Y',.004,16)
            b.cyl('Follower ram',(e*1.905,.57,z+.151),.045,.146,m['silver'],'Y',.002,16,parent=shuttle)
            b.cyl('Follower collar',(e*1.905,.557,z+.151),.06,.031,m['yellow'],'Y',.002,16,parent=shuttle)
    for fr,d in ((start,TAKE_UP),(end-3,.0011),(end,0.)):
        shuttle.location.y=d
        shuttle.keyframe_insert('location',index=1,frame=fr)
    base.cue(shuttle,'S2')


def telltale(b):
    m,f=b.m,b.f
    x,y,z=LEVER_HUB
    b.box('Travel indicator foot',(3.392,-2.988,z),(.634,.168,.72),m['iron'],.034)
    b.box('Travel indicator dial',(3.473,-3.087,z),(.66,.046,.668),m['ink'],.022)
    b.cyl('Travel indicator bush',(x,-3.128,z),.109,.073,m['iron'],'Y',.008)
    for i in range(-4,5):
        a=i*LEVER_SWEEP/8
        f.block(m['ivory'] if abs(i)==4 else m['alloy'],
                (x+.317*cos(a),-3.112,z-.317*sin(a)),(.041 if abs(i)==4 else .022,.005,.014),(0,a,0))
    for xx in (3.202,3.739):
        for zz in (z-.28,z+.28):
            f.rod(m['alloy'],(xx,-3.109,zz),(xx,-3.127,zz),.022,6)
    hub=b.empty('Grip pressure telltale',LEVER_HUB)
    b.box('Pointer shank',(.082,0,0),(.353,.041,.065),m['yellow'],.009,parent=hub)
    b.box('Balance weight',(-.086,0,0),(.108,.058,.126),m['iron'],.012,parent=hub)
    b.box('Enamel index',(LEVER_RADIUS,0,0),(.101,.064,.136),m['yellow'],.012,parent=hub)
    b.box('Pointer rule',(LEVER_RADIUS,-.033,0),(.096,.003,.016),m['ink'],.001,parent=hub)
    b.cyl('Tell tale spindle',(x,-3.193,z),.061,.084,m['silver'],'Y',.004,24)
    b.cyl('Split pin boss',(x,-3.245,z),.036,.027,m['graphite'],'Y',.003,6)
    start,end=base.GRIP_FRAMES
    for fr,u in ((start,0),(start+3,.115),(end-3,.855),(end-1,1.013),(end,1)):
        hub.rotation_euler.y=LEVER_SWEEP*(u-.5)
        hub.keyframe_insert('rotation_euler',index=1,frame=fr)
    base.cue(hub,'S2')
    b.flush('Indicator and graticule')


def finishes(b):
    # Distinct ages of metal, including the electroplated replacements.
    for key,col,metal,rough in [
        ('blackoxide','#353B3E',.71,.41), ('chafe','#6D685D',.28,.53),
        ('undercoat','#B5A994',.13,.56), ('turned','#BDCBC9',.87,.265),
        ('lapped','#E3E2D6',.86,.21), ('zinc','#848786',.68,.39),
        ('cadmium','#AF996D',.70,.315), ('dielectric','#343537',.09,.49),
        ('tamper','#BA6944',.48,.36), ('stamp','#524E49',.05,.64),
        ('faded','#A5A08F',.12,.51), ('service','#715D48',.1,.59),
        ('dust','#898A81',.12,.58),('bus','#99795B',.72,.375)]:
        mat=b.m[key]=b.mat(key,col,metal,rough)
        if key in ('turned','lapped','cadmium','zinc','blackoxide'):
            shared._finish(mat,(.48,1.5,8),.29)
    b.m['old_bush']=shared._finish(b.mat('Hinge repair','#948362',.74,.33),
                                      (25.,1.,1.),.31)
    b.m['grip']=shared._finish(b.mat('Handled bakelite','#504A40',.16,.48),
                               (3.,1.,1.),.45,'#272B2E',.56)


def studs(b,x,d,z,r,metal='zinc',slot=False):
    """Washer, raised chamfer shoulder, inset hex. d is distance south."""
    m,f=b.m,b.f
    def step(key,a,k,radius,n):
        f.rod(m[key],(x,-d-a*r,z),(x,-d-k*r,z),radius*r,n)
    step('blackoxide',-.25,.10,1.10,16)
    step(metal,.085,.35,.89,12)
    step(metal,.31,.41,.78,12)
    if slot:
        f.block(m['rubber'],(x,-d-.412*r,z),(1.04*r,.042*r,.225*r),
                (0,b.rand.uniform(-1.5,1.5),0))
    else:
        step('ink',.4,.43,.435,6)


def door_levers(b):
    """Four captive handles folded back to the closed stops."""
    m,f=b.m,b.f
    for i,(e,z) in enumerate(DOGS):
        x=e*2.806
        # A polished lock sleeve outside the hex, and a hinged short key.
        for mat,d0,d1,r,n in [('blackoxide',3.317,3.33,.058,20),
                           ('turned',3.329,3.351,.044,20),('iron',3.35,3.362,.036,12)]:
            f.rod(m[mat],(x,-d0,z),(x,-d1,z),r,n)
        handle='grip' if i!=2 else 'graphite'
        b.box('Fold back lever',(x,-3.372,z-.078),(.049,.037,.198),m['iron'],.009)
        b.box('Thumb pad',(x,-3.38,z-.140),(.07,.052,.108),m[handle],.011)
        f.rod(m['silver'],(x-.046,-3.368,z),(x+.046,-3.368,z),.023,12)
        for k in range(4):
            f.block(m['blackoxide'],(x,-3.406,z-.108-k*.018),(.059,.005,.006))
        # Receiver for the folded key at its toe.
        b.box('Key clip',(x,-3.282,z-.202),(.096,.185,.044),m['blackoxide'],.008)
        studs(b,x,3.384,z,.013,'turned',True)
        for dd in (-.18,.18):
            studs(b,2.82*e,3.207,z+dd,.022,'cadmium' if i==1 else 'turned')
        f.block(m['yellow'],(x-e*.124,-3.285,z+.009),(.027,.005,.078))
        # Witness lacquer spans two pieces. The underside pair also has a
        # second stroke past the lower fixing.
        for k in range(2 if i%2==0 else 1):
            a=.73 if not k else -1.22
            u,v=-e*cos(a),sin(a)
            for r,d,L in ((.065,3.322,.032),(.096,3.287,.026),(.12,3.276,.022)):
                f.block(m['red'],(x+r*u,-d,z+r*v),(L,.003,.013+k*.003),
                        (0,math.atan2(-v,u),0))
        # Service number beside each fixed stop. The deck crew reads out
        # the reverse order already stamped above the stencil.
        b.box('Catch serial',(x-e*.27,-3.181,z+.13),(.091,.015,.137),m['graphite'],.004)
        if i==0:
            # Flag and foot on the figure one distinguish it from the
            # slotted head of the tiny screw immediately below.
            f.block(m['ivory'],(x-e*.27-.009,-3.1892,z+.151),(.024,.0014,.009),(0,-.57,0))
            f.block(m['ivory'],(x-e*.27,-3.1893,z+.094),(.037,.0014,.008))
        shared._type(b,str([1,2,4,3][i]),(x-e*.27,-3.189,z+.13),
                     (0,-1,0),(0,0,1),.098,m['ivory'])
        for dz in (-.055,.055):
            f.rod(m['zinc'],(x-e*.27,-3.187,z+.13+dz),(x-e*.27,-3.191,z+.13+dz),.005,8)
    b.flush('Lever fittings')


def seal_wire(b):
    """Both crimps pivot on the line between the fixed eyelets."""
    f,m=b.f,b.m
    for j,(e,z) in enumerate(SEALS):
        x=e*2.806
        fixed=(x-e*.133,-3.308,z-.108)
        key=(x-e*.049,-3.377,z-.169)
        for centre in (key,fixed):
            path=[(centre[0]-e*.018*cos(a*tau/18),centre[1],centre[2]+.018*sin(a*tau/18))
                  for a in range(19)]
            f.tube(m['turned'],path,.0065,8)
        f.rod(m['iron'],(x-e*.133,-3.268,z-.09),(x-e*.133,-3.307,z-.09),.012,10)
        b.flush('Locking eyes')
        old=set(b.collection.objects)
        # The two ends of each loop pass behind and in front of each lug.
        crimp=(x-e*(.135+j*.018),-3.343,z-.309+j*.019)
        for leg in SIDES:
            path=[fixed,(x-e*.135,-3.308+leg*.028,z-.14),
                  (x-e*.167,-3.316+leg*.021,z-.193),(x-e*.166,-3.325+leg*.016,z-.24),
                  (crimp[0]-e*.005,crimp[1]+leg*.004,crimp[2]+.025),
                  (crimp[0]+e*.005,crimp[1]+leg*.004,crimp[2]-.023),
                  (crimp[0]+e*.032,crimp[1]+leg*.009,crimp[2]-.046),
                  (x-e*.059,-3.363+leg*.016,z-.305),(x-e*.052,-3.377+leg*.028,z-.235),
                  (x-e*.049,-3.377+leg*.026,z-.198),key]
            f.tube(m['silver'] if leg<0 else m['cadmium'],path,.0033,7)
        u,d,v=crimp
        b.box('Customs ferrule',crimp,(.056,.032,.075),m['tamper' if j==0 else 'zinc'],.006,(0,-e*.16,0))
        for k in SIDES:
            f.block(m['blackoxide'],(u-e*k*.003,d-.016,v+.021*k),(.051,.003,.005),(0,-e*.16,0))
        shared._type(b,'A3' if j==0 else 'E',(u,d-.0171,v),(0,-1,0),(-e*.16,0,1),.028,m['ivory'])
        for k in SIDES:
            f.tube(m['zinc'],[(u-e*.013,d+k*.006,v-.028),(u-e*.029,d+k*.006,v-.066),
                              (u-e*(.045+k*.007),d+k*.016,v-.079+k*.009)],.0027,7)
        b.flush('Witness wire')
        # A brief, damped twitch as each support lets go. No loop, no pole
        # wandering and no wind loading once travelling in the throat.
        moving=set(b.collection.objects)-old
        pivot=b.empty('Seal kick',fixed)
        for ob in moving:
            ob.parent=pivot
            ob.location-=Vector(fixed)
        axis=(Vector(key)-Vector(fixed)).normalized()
        pivot.rotation_mode='AXIS_ANGLE'
        for fr in range(base.KNOCKS[0],base.KNOCKS[1]+39):
            a=0.
            for k,at in enumerate(base.KNOCKS):
                t=max(0,(fr-at)/base.FPS)
                a+=e*(.178 if k==j else -.063)*sin(t*(14.8+1.63*j))*math.exp(-(3.50+j*.62)*t)
            pivot.rotation_axis_angle=(a,*axis)
            pivot.keyframe_insert('rotation_axis_angle',index=0,frame=fr)
        base.cue(pivot,'S3')


def inspection_marks(b):
    f,m=b.f,b.m
    for j,(x,z) in enumerate(INSPECTION_AT):
        angle=.193 if not j else -.12
        # The broken outer rings land on ivory, a hand-width from the wire.
        for r,w in ((.077,.0045),(.089,.002)):
            for i in range(68):
                if b.rand.random()<.081: continue
                a=angle+i*tau/68
                f.block(m['stamp' if b.rand.random()>.23 else 'faded'],
                        (x+r*cos(a),-3.1737,z+r*sin(a)),(w,.001,r*.096),(0,-a,0))
        for dz,txt,size in ((.022,'Q6' if j==0 else 'Q3',.063),(-.029,'12 MAR',.025)):
            shared._type(b,txt,(x-dz*sin(angle),-3.174,z+dz*cos(angle)),(0,-1,0),
                         (-sin(angle),0,cos(angle)),size,m['stamp'])
        f.block(m['stamp'],(x,-3.1739,z-.007),(.118,.0015,.004),(0,-angle,0))
    b.flush('Survey stamps')


def cable_path(points):
    # Round off intermediate bends but preserve both glands.
    pts=list(map(Vector,points))
    for i in range(2):
        pts=[pts[0]] + [a.lerp(c,t) for a,c in zip(pts,pts[1:]) for t in (.25,.75)] + [pts[-1]]
    return pts


def sockets(b):
    f,m=b.f,b.m
    for e in SIDES:
        z=.106
        for i in SIDES:
            x=e*(1.917+.187*i)
            for r,a,d,mat,n in ((.065,3.112,3.125,'zinc',16),(.069,3.122,3.143,'dielectric',24),
                              (.059,3.14,3.149,'graphite',24)):
                f.rod(m[mat],(x,-a,z),(x,-d,z),r,n)
            b.box('Socket thumb',(x,-3.158,z),(.092,.022,.027),m['blackoxide'],.005,(0,i*.36,0))
            for k in range(16):
                a=k*tau/16
                f.block(m['rubber'],(x+.069*cos(a),-3.132,z+.069*sin(a)),
                        (.006,.022,.011),(0,-a,0))
            f.tube(m['dielectric'],[(x+e*.048,-3.132,z+.03),(x+e*.076,-3.111,z+.07),
                                   (x+e*.066,-3.061,z+.117),(x+e*.05,-3.025,z+.111)],.009,8)
        x=e*1.917
        for i in range(8):
            f.rod(m['dielectric' if i%2 else 'rubber'],
                  (x,-3.11-i*.015,z),(x,-3.126-i*.015,z),.062-i*.003+(i%2)*.007,16)
        f.rod(m['cadmium'],(x,-3.123,z),(x,-3.157,z),.074,8)
        # Clipped to the receiver bracket with enough bend for uncoupling.
        f.tube(m['rubber'],cable_path([(x,-3.225,z),(x,-3.264,z-.009),(x-e*.017,-3.3,z-.04),
                            (x-e*.041,-3.32,z-.105),(x-e*.056,-3.331,z-.253),
                            (x-e*.091,-3.323,z-.50),(x-e*.064,-3.30,z-.681),
                            (x,-3.206,z-.813)]),.031,12)
        for dz in (.014,.041,.092):
            f.rod(m['faded' if dz<.05 else 'iron'],(x-e*.054,-3.33,-dz),
                  (x-e*.055,-3.33,-dz-.017),.034,12)
    b.flush('Dust caps and reliefs')


def cap_fasteners(b):
    f,m=b.f,b.m
    for s in SIDES:
        for t in SIDES:
            # Two side runs and a removable access strip alongside the slot.
            for k in CAP_FASTENER_RUNS:
                for i in range(-3,4):
                    x,y=(k*2.395,s*1.94+i*.262) if k else (i*.261+.11,s*1.01)
                    if not k and t*s>0: x-=.35
                    for a,d,r,mat,n in [(5.96,5.969,.034,'blackoxide',12),
                                       (5.968,5.981,.025,'zinc' if i!=-2 else 'turned',8),
                                       (5.98,5.982,.012,'ink',6)]:
                        f.rod(m[mat],(x,y,t*a),(x,y,t*d),r,n)
                if k:
                    f.block(m['iron'],(k*2.337,s*1.94,t*5.964),(.007,1.925,.0025))
                else:
                    f.block(m['iron'],(0,s*1.063,t*5.964),(2.313,.008,.0025))
    b.flush('Cap seam retainers')


def panel_fasteners(b):
    # On the south face the flush captive studs are close enough for a
    # second bevel, a change of plating and a recess in their centre.
    m,f=b.m,b.f
    for e in SIDES:
        for i in range(15):
            z=1.064+.275*i
            if min(abs(z-t) for _,t in DOGS)<.21: continue
            studs(b,e*2.74,3.181,z,.015,'turned' if i in (1,7) else 'zinc',i==7)
        for j in range(10):
            for z in (.555,5.434):
                studs(b,e*(.145+.228*j),3.1835,z,.017,
                      'cadmium' if e<0 and j in (2,3,4) else 'zinc')
        for z in (.76,5.23):
            # Thrust washers and a split knuckle. Isolate the two ears.
            x=e*1.83
            for u in SIDES:
                for dx,w,r,mat in [(.314,.009,.056,'blackoxide'),(.324,.013,.047,'zinc'),
                                (.337,.007,.035,'turned'),(.346,.003,.019,'rubber'),
                                (.174,.016,.069,'chafe'),(.161,.011,.064,'alloy')]:
                    a=x+u*dx
                    f.rod(m[mat],(a, -3.208,z),(a+u*w,-3.208,z),r,16)
                # Separate the grease groove from the worn turning band.
                # The inner pair was changed at the previous overhaul.
                stripe='old_bush' if (e,u,z) in ((-1,-1,.76),(1,1,5.23)) else 'zinc'
                for dx,w,r,mat in ((.199,.006,.0715,'blackoxide'),
                                    (.226,.019,.0719,stripe),
                                    (.274,.0045,.072,'chafe'),
                                    (.296,.009,.072,'turned')):
                    a=x+u*dx
                    f.rod(m[mat],(a,-3.208,z),(a+u*w,-3.208,z),r,20)
                for v in SIDES:
                    studs(b,x+.136*u,3.216,z+.076*v,.014,'zinc')
            f.rod(m['iron'],(x-.093,-3.208,z),(x+.093,-3.208,z),.061,24)
            f.rod(m['blackoxide'],(x-.084,-3.208,z),(x+.084,-3.208,z),.062,24)
            for i in (-1,1):
                f.rod(m['zinc'],(x+i*.015,-3.208,z),(x+i*.025,-3.208,z),.0625,24)
            f.block(m['faded'],(x-.042,-3.271,z+.012),(.011,.005,.029))
    b.flush('Retained studs and knuckles')


def grip_wear(b):
    f,m=b.f,b.m
    for e in SIDES:
        x=e*3.006
        for i,z in enumerate(GRIP_HEIGHTS):
            for u in SIDES:
                f.rod(m['blackoxide'],(x,-3.186,z+.278*u),(x,-3.208,z+.278*u),.046,16)
                f.rod(m['turned'],(x,-3.206,z+.278*u),(x,-3.231,z+.278*u),.034,12)
            if e<0 and i<2:
                # Enamel abraded from the front of the two lower hand rails.
                # The ragged paint edge wraps the turn of the tube.
                vs,faces=[],[]
                n=58
                for j in range(n+1):
                    t=j/n
                    w=(sin(t*pi)**.46)*(.994+.19*sin(14*t+i*3.5)+.24*sin(49*t)+b.rand.uniform(-.33,.22))
                    # The upper worn bar is reached from below, so the glove
                    # tends to catch one side and the crook of the thumb.
                    if i:
                        w*=.72+.164*cos(t*16)+.127*sin(t*31)
                    for k in range(9):
                        angle=(k-4)*w/4-.21-.19*i+.29*sin(t*10+i*2.87)+.11*cos(55*t+i)
                        vs.append((x+.02555*sin(angle),-3.315-.02555*cos(angle),
                                   z-.166+(.32-.068*i)*t-.013*i+b.rand.uniform(-.001,.001)))
                        if j and k:
                            p=j*9+k
                            faces.append((p-10,p-9,p,p-1))
                f.add(m['zinc' if i else 'turned'],vs,faces,[True]*len(faces))
            elif e>0:
                f.rod(m['dielectric'],(x,-3.315,z-.151),(x,-3.315,z+.147),.029,16)
                for a in (-.139,.138):
                    f.rod(m['blackoxide'],(x,-3.315,z+a-.011),(x,-3.315,z+a+.011),.0315,16)
    b.flush('Grasp and grip seats')


def gasket(b):
    # A compressed twin extrusion. Inner bead pulled down a few mm at each
    # screw, with longer undulations along the unsupported flats.
    f,m=b.f,b.m
    for s in SIDES:
        for j,(dist,d,r,mat) in enumerate(((.012,3.129,.016,'dielectric'),(.029,3.127,.008,'chafe'))):
            a=2.795+dist
            outline=shared._oct(-a,.495-dist,a,5.50+dist,.51+.5858*dist)
            line=[]
            for p,q in zip(outline,outline[1:]+outline[:1]):
                dx,dz=q[0]-p[0],q[1]-p[1]
                length=math.hypot(dx,dz)
                n=math.ceil(length/.038)
                for i in range(n):
                    u=i/n
                    d0=d+.0017*sin(u*length*23)+b.rand.uniform(-.0009,.0009)
                    off=.0019*sin(8*u*length)+.0012*cos(21*u*length+.6)+b.rand.uniform(-.00055,.00055)
                    # Sample the less exposed back seal at a longer pitch.
                    # Preserve corner vertices and the noise sequence.
                    if i % (4 if s>0 else 2): continue
                    line.append((p[0]+dx*u+dz*off/length,s*d0,p[1]+dz*u-dx*off/length))
            f.tube(m[mat],line+[line[0]],r,8 if not j else 6)
    b.flush('Bulb gasket')


def scrape(b,mat,x,z,d,dx,dz,width,n=8,chatter=.26):
    """Tapered, striated flake on an XZ face with irregular width."""
    ll=math.hypot(dx,dz)
    vx,vz=-dz/ll,dx/ll
    vs,fs=[],[]
    for k in range(n+1):
        t=k/n
        for j in SIDES:
            r=width*(.5*j+b.rand.uniform(-chatter,chatter))*(max(.055,sin(t*pi))**.57)
            vs.append((x+dx*t+vx*r,-d,z+dz*t+vz*r))
        if k:
            a=2*k
            fs.append((a-2,a,a+1,a-1))
    b.f.add(b.m[mat],vs,fs)


def paint_depth(b):
    # Keep the shared design, transfer origin and exact contours. Collapse
    # the preview decal air gaps into raised coatings with sealed edges.
    for ob in b.root.children:
        stem=ob.name.split('.')[0]
        if stem not in ('CAR_Broken sash','CAR_Fleet 07','CAR_Handling scar','CAR_End stripe'): continue
        abb=ob.data.vertices[0].co
        is_cap=abs(abb.z)>5.90
        axis=2 if is_cap else 1
        sign=1 if abb[axis]>0 else -1
        thickness=.0009 if stem=='CAR_Fleet 07' else .00072
        position=(5.964 if is_cap else 3.173)+thickness
        if stem=='CAR_Handling scar':
            position=3.17425
            ob.data.materials[0]=b.m['undercoat']
        for v in ob.data.vertices:
            v.co[axis]=sign*position
        ob.data.update()
        if stem!='CAR_Handling scar':
            mod=ob.modifiers.new('CAR_Enamel film','SOLIDIFY')
            mod.thickness=thickness+.00018
            mod.offset=-1
            mod=ob.modifiers.new('CAR_Cut edges','BEVEL')
            mod.width=.00027
            mod.segments=1


def strike(b):
    """The dock handling strike. Original chipped areas on 07 are intact.
    Abraded primer there is crossed by a newer sharp run of bare alloy.
    """
    x,z=-2.03,1.953
    rng=b.rand
    # The fine chips gather at two changes in direction and the point at
    # which the fork first dug through the edge of the stencil.
    for dx,dz,w in [(.022,.006,.046),(.133,.045,.057),(.261,.076,.06),
                    (.392,.132,.056),(.49,.168,.05),(.224,.029,.023)]:
        for i in range(19):
            a=dx+rng.gauss(0,.034)
            h=dz+.343*(a-dx)+rng.gauss(0,.32*w)
            l=rng.uniform(.002,.022)
            mat=rng.choice(('ivory','undercoat','undercoat','zinc','iron'))
            scrape(b,mat,x+a,z+h,3.17437+i*.000009,l,l*rng.uniform(.12,.56),
                   rng.uniform(.0015,.0095),n=3,chatter=.46)
    for i in range(15):
        a=rng.uniform(.014,.5)
        h=a*.354+rng.uniform(-.064,.033)
        l=rng.uniform(.025,.129)
        scrape(b,rng.choice(('faded','zinc','undercoat')),x+a,z+h,3.17454+i*.000009,
               l,l*rng.uniform(.22,.39),rng.uniform(.0009,.0037),n=6)
    # Rolled, broken lip at the bottom of the cut. Long specular land,
    # dark crease, a glint near the bottom and one narrow second tooth.
    for i,(a,h,l,slope,w,mat) in enumerate([
            (-.102,-.034,.147,.351,.011,'undercoat'),
            (-.072,-.025,.218,.358,.005,'chafe'),
            (.014,.003,.39,.331,.017,'faded'),
            (.062,.015,.281,.356,.013,'chafe'),
            (.073,.023,.275,.339,.011,'lapped'),
            (.137,.038,.22,.36,.0033,'ivory'),
            (.21,.069,.253,.356,.011,'turned'),
            (.368,.126,.172,.313,.009,'lapped'),
            (.351,.119,.267,.362,.004,'ivory'),
            (.486,.165,.161,.34,.003,'undercoat'),
            (.191,.018,.089,.45,.005,'silver'),
            (.174,-.022,.188,.366,.004,'ivory')]):
        scrape(b,mat,x+a,z+h,3.17472+i*.000042,l,slope*l,w,n=17)
    b.flush('Handling strike and burr')


def paint_loss(b):
    rng=b.rand
    # The accessible lower right edge of the sash, where a line was dragged.
    for z,n,l in [(1.276,28,.16),(1.415,11,.052),(1.035,5,.036),(3.727,5,.024)]:
        for i in range(n):
            h=z+rng.gauss(0,l*.5)
            x=1.84+.852*(h-.62)/4.34-rng.expovariate(95)
            length=rng.uniform(.003,.053)
            scrape(b,rng.choice(('ivory','ivory','undercoat')),x,h,3.17395+i*.000013,
                   length*rng.uniform(.07,.31),length,rng.uniform(.001,.011),n=4,chatter=.39)
    for i in range(4):
        scrape(b,('ivory','ivory','undercoat','zinc')[i],1.938-i*.007,1.18+.039*i,
               3.17435+.00004*i,.069-.009*i,.333-.038*i,.009-.0012*i,n=25,chatter=.43)
    # Little wrench sweeps on just four sites of the door.
    for x,z,r,a in WRENCH_SCARS:
        for k in range(3):
            radius=r+.005*k
            angle=a+rng.uniform(-.1,.27)
            for j in range(18):
                t=angle+j*.103
                if rng.random()<.16: continue
                u=x+radius*cos(t)
                v=z+radius*sin(t)
                if abs(u)>2.77 or v<.52: continue
                scrape(b,('chafe','undercoat','faded')[k],u,v,3.17341+k*.00011,
                        -radius*.126*sin(t),radius*.126*cos(t),rng.uniform(.002,.006),n=2)
    # Scratches on the corners of the metal weight plate and the class card.
    for x,z,e in ((-2.198,1.041,1),(.151,1.215,-1)):
        for i in range(13):
            u=x+e*rng.uniform(.001,.037)
            v=z+e*rng.uniform(.000,.054)
            l=rng.uniform(.009,.064)
            scrape(b,rng.choice(('turned','silver','chafe')),u,v,3.18845+i*.000016,
                   e*l,e*l*rng.uniform(.06,.45),rng.uniform(.001,.0045),n=6)
    for i in range(12):
        a=rng.uniform(-.073,.05)
        scrape(b,'zinc',-1.716+a,1.208,3.18853+i*.000022,
               rng.uniform(.011,.095),.0018,rng.uniform(.001,.003),n=4)
    b.flush('Chips and tool arcs')


def rim_wear(b):
    for a in RIM_SCARS:
        for i in range(19):
            r=b.rand.uniform(2.442,2.486)
            t=a+b.rand.uniform(-.034,.031)
            l=b.rand.uniform(.006,.116)
            scrape(b,b.rand.choice(('zinc','undercoat','turned','iron')),r*cos(t),-2.67+r*sin(t),
                   3.3603+i*.000022,-l*sin(t),l*cos(t),b.rand.uniform(.002,.012),n=5)
    b.flush('Rim edge abrasions')


class FaceWearMap:
    """One non-repeating service history for the entire south face.

    The three channels are dirt, paint loss and hand polish. Paint in local
    metres so both stencil colours see the same scuffs as the door beneath.
    """
    step = .0025
    origin = (-2.88,.44)
    size = (2304,2048)

    def __init__(self, seed):
        import numpy as np
        self.rng=random.Random(seed)
        self.data=np.zeros((self.size[1],self.size[0],4),dtype=np.float32)
        self.data[:,:,3]=1.

    def brush(self,x,z,a,h,dose,angle=0.,channel=0):
        import numpy as np
        # Finite elliptical falloff, allowing subtractive strokes for wipes.
        s,c=sin(angle),cos(angle)
        w0,w1=abs(c)*a+abs(s)*h,abs(s)*a+abs(c)*h
        i0,j0=round((x-self.origin[0])/self.step),round((z-self.origin[1])/self.step)
        l,r=math.ceil(w0/self.step),math.ceil(w1/self.step)
        x0,x1=max(0,i0-l),min(self.size[0],i0+l+1)
        z0,z1=max(0,j0-r),min(self.size[1],j0+r+1)
        if x1<=x0 or z1<=z0: return
        u=(np.arange(x0,x1,dtype=np.float32)+.5)*self.step+self.origin[0]-x
        v=((np.arange(z0,z1,dtype=np.float32)+.5)*self.step+self.origin[1]-z)[:,None]
        r2=((u*c+v*s)/a)**2 + ((v*c-u*s)/h)**2
        self.data[z0:z1,x0:x1,channel]+=dose*np.maximum(1-r2,0)**2

    def bleed(self,x,z,length,strength,angle=0):
        # Gravity pulls dust carried by a small wash of water below a stud.
        rng=self.rng
        for j in range(6):
            w=rng.uniform(.003,.015)
            h=length*rng.uniform(.34,1.)
            self.brush(x+rng.gauss(0,.011)+sin(angle)*h*.59,z-h*.59,w,h,strength*rng.uniform(.17,.8),angle+rng.gauss(0,.009))

    def rub(self,x,z,angle,length,spread,amount,channel=0):
        rng=self.rng
        for j in range(21):
            shift=rng.gauss(0,spread)
            u=x-shift*sin(angle)+rng.gauss(0,.084*length)
            v=z+shift*cos(angle)+rng.gauss(0,.084*length)
            self.brush(u,v,length*rng.uniform(.07,.74),rng.uniform(.002,.011),amount*rng.uniform(.4,.9),
                       angle+rng.gauss(0,.018),channel)

    def texture(self):
        import numpy as np
        # Soften and break up the paint without tiling or an extra texture.
        grain=np.random.default_rng(SEED+45)
        w,h=self.size
        def field(sx,sy):
            # Bilinear random field with independent scale per direction.
            x,z=np.arange(w,dtype=np.float32)/sx,np.arange(h,dtype=np.float32)/sy
            i,j=x.astype('i'),z.astype('i')
            u,v=x-i.astype('f'),(z-j.astype('f'))[:,None]
            r=grain.uniform(-1,1,size=(j[-1]+2,i[-1]+2)).astype('f')
            strip=r[:,i]*(1-u)+r[:,i+1]*u
            return strip[j,:]*(1-v)+strip[j+1,:]*v
        work=.49*field(17,19)+.39*field(3,8)+.46*field(72,79)+.3*field(2,2)
        self.data[:,:,0]*=np.clip(1.+work,.09,1.78)
        self.data[:,:,0]+=.035+.024*work+.043*field(91,168)+.011*field(4,118)
        self.data[:,:,1]*=np.maximum(0.,1.+1.6*work)
        self.data[:,:,2]*=np.maximum(0.,1.-work)
        np.clip(self.data,0,1,out=self.data)
        img=bpy.data.images.new('CAR_Service witness',width=w,height=h,alpha=False,float_buffer=False,is_data=True)
        img.colorspace_settings.name='Non-Color'
        img.pixels.foreach_set(self.data.ravel())
        img.update()
        img.pack()
        return img


def history(b):
    p=FaceWearMap(SEED+8)
    rng=p.rng
    # Standing dirt in the coaming and the very short runs below the screws.
    for e in SIDES:
        for i in range(15):
            x,z=e*2.74,1.064+i*.275
            p.brush(x,z,.255,.37,rng.uniform(.038,.158))
            p.brush(x,z,.064,.068,rng.uniform(.18,.47))
            p.bleed(x,z,rng.uniform(.04,.24),rng.uniform(.038,.154))
            p.brush(x+e*.045,z,.042,.41,.108)
        for i in range(10):
            x=e*(.145+.228*i)
            for z in (.555,5.434):
                p.brush(x,z,.071,.063,rng.uniform(.14,.47))
                p.brush(x,z,.271,.16,rng.uniform(.058,.193))
                p.bleed(x,z,rng.uniform(.082,.41) if z>5 else .048,.119)
        # Sealant at the chamfers. Covers both sides of the door.
        for z,v in ((.74,-1),(5.244,1)):
            p.brush(e*2.53,z,.54,.126,.26,-e*v*pi/4)
        for z in (.76,5.23):
            x=e*1.83
            p.brush(x,z,.56,.23,.21)
            p.brush(x,z-.092,.42,.042,.37)
            p.brush(x,z+.092,.40,.038,.27)
            for i in SIDES:
                p.brush(x+i*.294,z,.113,.152,.31)
                p.bleed(x+i*.27,z-.099,.22,.11)
        for z in GRIP_HEIGHTS:
            p.brush(e*2.642,z,.22,.321,.079)
            p.brush(e*2.569,z,.18,.316,.45,channel=2)
    for e,z in DOGS:
        p.brush(e*2.651,z,.474,.353,.19)
        p.brush(e*2.611,z-.16,.184,.23,.22)
        p.bleed(e*2.618,z-.166,rng.uniform(.17,.33),.17)
        p.rub(e*2.578,z+.048,e*.402,.279,.058,.135)
        p.rub(e*2.521,z,-e*.072,.46,.053,.42,2)
        for i in SIDES:
            p.brush(e*2.66,z+i*.221,.217,.079,.36)
    # Wiped corners and residue from a failed rubber seal at three stations.
    for x,z,a,l in GASKET_PRINTS:
        p.rub(x,z,a,l,.019,.21)
        p.brush(x,z,l*.64,.048,.18,a)
    for x,z,w,h in ((-1.575,1.129,1.26,.191),(-.336,1.129,.989,.191),(-.61,4.957,1.442,.159)):
        for i in SIDES:
            p.brush(x,z+h*.5*i,w*.78,.043,.289)
            p.brush(x+i*w*.5,z,.053,.17,.28)
            p.bleed(x+i*w*.48,z-.092,.19,.14)
        p.brush(x,z-.07,w*.82,.31,.058)
    # One set of long glancing tracks near the old strike.
    for i in range(13):
        p.brush(-1.85+rng.uniform(-.16,.105),2.012+rng.uniform(-.069,.025),
                rng.uniform(.067,.289),rng.uniform(.004,.021),rng.uniform(.04,.2),.334,2)
    p.rub(-2.081,1.943,.337,.318,.033,.064)
    p.rub(-1.726,2.035,.331,.618,.021,.066,1)
    p.rub(-1.886,2.01,.371,.336,.066,.078,2)
    p.rub(-2.423,1.833,.345,.294,.041,.049,0)
    # A soft contact polish under the trip count, where the mask is taped.
    p.brush(-.767,.838,.951,.145,.322,channel=2)
    p.rub(-.673,.817,.014,.957,.027,.12,2)
    p.rub(.35,.881,.083,.472,.033,.031,0)
    p.rub(1.96,1.344,1.348,.437,.034,.15,1)
    p.rub(1.909,1.31,1.369,.659,.046,.18,2)
    # Sparse handling tracks elsewhere. Keep most of the ivory in reserve.
    for x,z,a,l in ((-.07,1.56,-.104,.241),(-2.206,4.12,.433,.197),
                    (1.692,3.99,.573,.151),(-1.96,.958,.004,.21),(-.773,2.32,.328,.195)):
        p.rub(x,z,a,l,.017,.052,0)
        p.rub(x,z,a,l,.026,.15,2)
    # Thinner patches of rubbed paint alongside the stowage route.
    for x,z,a,w,h in ((-2.084,2.934,-.05,.35,.25),(-1.565,2.064,.42,.78,.284),
                      (-.234,3.627,.913,.756,.193),(-1.823,4.028,.109,.59,.164),
                      (.397,2.833,.78,.592,.243),(1.726,1.327,1.349,.569,.488),
                      (2.345,3.902,-.148,.528,.512),(-1.226,.991,.13,1.,.41),
                      (.862,2.67,-.19,.395,.379)):
        p.brush(x,z,w,h,rng.uniform(.27,.68),a,2)
    wash_down(p)
    return p.texture()

def wash_down(p):
    """The room below the gantry is sheltered. Residue is concentrated
    below the upper hinge and where wash water leaches from screw cups."""
    r=p.rng
    for x,z,h in ((-2.196,5.434,.43),(-1.71,5.14,.49),(-1.983,5.14,.36),
                  (-1.18,5.434,.37),(-.606,5.434,.30),(.373,5.434,.54),
                  (1.59,5.145,.42),(1.83,5.145,.61),(2.739,3.54,.31),
                  (-2.74,2.714,.41),(-2.74,1.886,.23),(-2.74,4.639,.31)):
        skew=r.uniform(-.029,.017)
        p.brush(x,z-.20*h,.051,.86*h,.151,skew)
        for _ in range(7):
            dx=r.gauss(0,.011)
            w=r.uniform(.0019,.009)
            l=h*r.uniform(.27,.85)
            p.brush(x+dx+skew*l*.59,z-.59*l,w,l,r.uniform(.053,.174),skew)
        p.brush(x+skew*h,z-.86*h,.006,.028,.146,skew)
    # A soft grey, oily transfer just below the first hasp. Grey wash
    # picks out small spots along the path where a gloved hand steadies it.
    for x,z,l,a,d in ((-2.49,1.634,.29,.38,.12),(-2.245,1.872,.36,.335,.107),
                      (-1.912,1.13,.68,.0,.086),(-2.40,3.815,.41,-.17,.098),
                      (1.82,.853,.68,.06,.19),(1.70,1.132,.415,.81,.076)):
        p.rub(x,z,a,l,.018,d)
        p.rub(x,z,a,l,.037,.21,2)
    for x,z,a in ((-2.38,1.627,.11),(-2.358,3.847,-.53),(2.294,3.774,.42)):
        for i in range(4):
            dx=(i-1.3)*.026
            u=x+dx*cos(a)
            v=z+dx*sin(a)+.022*cos(i*1.45)
            p.brush(u,v,.015,.037,.23,a)
            p.brush(u,v-.03,.012,.053,.14,a)
            p.brush(u,v,.024,.103,.78,a,2)
    p.rub(-1.675,2.059,.323,.66,.036,.26,2)
    p.rub(-1.847,1.916,.359,.48,.026,.102,1)
    p.rub(-1.848,2.09,.329,.35,.019,.042,1)
    # Long, shallow curves in the wash film left by the corners of a rag.
    for x,z,R,angles in [(-2.49,1.698,.424,(-.87,.28)),(-2.77,3.16,.624,(-.54,.8)),
                           (-.468,1.527,.634,(-2.35,-1.12)),(2.733,3.28,.837,(2.44,3.42))]:
        for _ in range(15):
            rad=R+r.gauss(0,.039)
            w=r.uniform(.002,.014)
            start=r.uniform(angles[0],sum(angles)*.5)
            end=r.uniform(start,angles[1])
            for t in range(13):
                a=start+(end-start)*t/12
                dose=sin(t*pi/12)**.68
                u,v=x+rad*cos(a),z+rad*sin(a)
                p.brush(u,v,w,.089,.124*dose,a,2)
                p.brush(u,v,w,.089,.021*dose,a)

def impressions():
    """Local height, stencil drag and flecks, in register across all
    coats. Height 0.5 is the undistorted sheet. All offsets in metres."""
    import numpy as np
    p=FaceWearMap(SEED+119)
    r=p.rng
    p.data[:,:,0]=.5
    # Shallow pulling round rivets and small ways the door skin is out
    # of true next to the coaming. A blunt dent near the east foot.
    for e in SIDES:
        for i in range(15):
            x,z=e*2.74,1.064+i*.275
            p.brush(x,z,.059,.067,-r.uniform(.072,.142))
            p.brush(x,z,.029,.026,-.123)
        for i in range(10):
            for z in (.555,5.434):
                x=e*(.145+.228*i)
                p.brush(x,z,.096,.069,-r.uniform(.082,.156))
                p.brush(x,z,.032,.031,-.119)
        for z in (1.41,3.97):
            p.brush(e*2.743,z,.288,.306,-.196)
        for z in (.76,5.23):
            p.brush(e*1.83,z,.456,.188,-.238)
    for x,z,a,l,h,d in [(2.283,.899,.693,.345,.159,-.33),(2.298,.868,.704,.212,.053,-.172),
                        (-1.864,2.009,.33,.489,.16,-.19),(-1.827,2.025,.33,.371,.073,-.194),
                        (-1.80,2.026,.33,.33,.022,-.216),(-1.846,1.962,.34,.26,.018,.072),
                        (-2.11,1.921,.35,.267,.038,-.124),(-1.72,2.013,.344,.228,.012,-.093)]:
        p.brush(x,z,l,h,d,a)
    # Draw the wet edge from the actual cut mask. Pigment collects in
    # short runs along the lip and breaks off in clusters at corners.
    for obj in ('CAR_Fleet 07','CAR_Broken sash'):
        mesh=bpy.data.objects[obj].data
        for poly in mesh.polygons:
            ids=list(poly.vertices)
            for a,k in zip(ids,ids[1:]+ids[:1]):
                u=mesh.vertices[a].co
                d=mesh.vertices[k].co-u
                t=math.atan2(d.z,d.x)
                count=math.ceil(d.length/.022)
                for i in range(count+1):
                    v=u+d*(i/count)
                    p.brush(v.x,v.z,.036,.005,r.uniform(.034,.148),t,1)
                    if r.random()<.34:
                        p.brush(v.x,v.z,.026,.011,r.uniform(.029,.108),t,1)
                    if r.random()<(.10 if v.z>3.15 else .154) or i==0:
                        for j in range(r.randrange(2,10)):
                            f=v+d.normalized()*r.gauss(0,.022)
                            w=r.uniform(.0016,.0064)
                            p.brush(f.x+r.gauss(0,.004),f.z+r.gauss(0,.004),
                                    w*r.uniform(.8,4.6),w,r.uniform(.19,1.56),t+r.gauss(0,.2),2)
    # Sand-blasted lip between door and sealing strip.
    for e in SIDES:
        for i in range(62):
            x=e*r.uniform(2.756,2.784)
            z=r.uniform(1.02,4.97)
            for j in range(9):
                p.brush(x+r.gauss(0,.007),z+r.gauss(0,.028),r.uniform(.002,.008),
                        r.uniform(.002,.022),r.uniform(.35,1.34),r.uniform(-.12,.12),2)
        for z in (.522,5.476):
            for i in range(26):
                x=e*r.uniform(.012,2.26)
                for j in range(9):
                    p.brush(x+r.gauss(0,.039),z+r.gauss(0,.007),r.uniform(.006,.021),
                            r.uniform(.002,.006),r.uniform(.28,1.4),r.uniform(-.22,.22),2)
    rng=np.random.default_rng(SEED+83)
    w,h=p.size
    p.data[:,:,2]*=rng.uniform(.12,1.78,(h,w)).astype('f')
    np.clip(p.data,0.,1.,out=p.data)
    im=bpy.data.images.new('CAR_Pressed skin',width=w,height=h,alpha=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(p.data.ravel())
    im.update()
    im.pack()
    return im



def face_paint(b):
    """The raised transfers and enamel share a continuous wear pattern."""
    import assets
    service=history(b)
    pressing=impressions()
    existing_images=set(bpy.data.images)
    opacity=assets.image(assets.path('acg_surfaceimperfections003','opacity'),'Non-Color')
    if opacity not in existing_images: opacity.name='CAR_Wash veil'
    tracks=assets.image(assets.path('acg_paintedmetal004','opacity'),'Non-Color')
    if tracks not in existing_images: tracks.name='CAR_Scuff relief'
    for name,kind in (('Freight door','ivory'),('Fleet 07','ink'),('Broken sash','red')):
        obj=bpy.data.objects['CAR_'+name]
        assert obj.data.vertices[0].co.y<0
        mat=b.m[kind].copy()
        mat.name='CAR_South '+kind
        obj.data.materials[0]=mat
        nt=mat.node_tree
        N,L=nt.nodes,nt.links
        p=N.get('Principled BSDF')
        orig_col=p.inputs['Base Color'].links[0].from_socket
        orig_rough=p.inputs['Roughness'].links[0].from_socket
        orig_bump=p.inputs['Normal'].links[0].from_socket
        p.location=(1620,400)
        next(n for n in N if n.type=='OUTPUT_MATERIAL').location=(1980,370)
        def node(kind,x,y,label):
            n=N.new('ShaderNode'+kind)
            n.location=(x,y)
            n.label=label
            return n
        def calc(op,a,c,x,y):
            n=node('Math',x,y,op)
            n.operation=op
            L.new(a,n.inputs[0])
            if isinstance(c,float): n.inputs[1].default_value=c
            else: L.new(c,n.inputs[1])
            return n.outputs[0]
        def mix(fac,src,paint,x,y,blend='MIX'):
            n=node('MixRGB',x,y,'Enamel')
            n.blend_type=blend
            L.new(fac,n.inputs[0])
            L.new(src,n.inputs[1])
            n.inputs[2].default_value=shared.linear(paint)
            return n.outputs[0]
        def field(img,sx,sy,offx,offy,y):
            m=node('VectorMath',-1430,y,'One image across the surface')
            m.operation='MULTIPLY_ADD'
            m.inputs[1].default_value=(sx,sy,0)
            m.inputs[2].default_value=(offx,offy,0)
            L.new(xz.outputs[0],m.inputs[0])
            tex=node('TexImage',-1190,y,'Service marks')
            L.new(m.outputs[0],tex.inputs[0])
            tex.image=img
            return tex.outputs[0]
        co=node('TexCoord',-2080,-869,'Local')
        split=node('SeparateXYZ',-1870,-800,'Door')
        xz=node('CombineXYZ',-1650,-800,'X Z')
        L.new(co.outputs['Object'],split.inputs[0])
        L.new(split.outputs[0],xz.inputs[0])
        L.new(split.outputs[2],xz.inputs[1])
        W,H=(i*FaceWearMap.step for i in FaceWearMap.size)
        mask=field(service,1./W,1./H,.5,-FaceWearMap.origin[1]/H,-797)
        smear=field(opacity,1./3.17,1./3.751,.533,.211,-1211)
        sep=node('SeparateColor',-850,-854,'Dirt / loss / polish')
        L.new(mask,sep.inputs[0])
        dirt,lost,wiped=sep.outputs[:3]
        scuff=field(tracks,1./2.938,1./2.938,.523,.747,-1710)
        scratch=calc('MULTIPLY',scuff,wiped,-812,-1370)
        profile=field(pressing,1./W,1./H,.5,-FaceWearMap.origin[1]/H,-2160)
        cut=node('SeparateColor',-835,-2125,'Pressed skin / edge / old flake')
        L.new(profile,cut.inputs[0])
        height,edge,chip=cut.outputs[:3]
        gain={'ivory':.47,'ink':.15,'red':.34}[kind]
        lost=calc('ADD',lost,calc('MULTIPLY',scratch,gain,-563,-1319),-306,-1281)
        grey=calc('MULTIPLY',smear,.81,-550,-1098)
        dirt=calc('MULTIPLY',dirt,1.134,-481,-831)
        shade=calc('ADD',dirt,grey,-280,-1028)
        if kind=='ink':
            col=mix(shade,orig_col,'#51504B',202,390)
        else:
            col=mix(shade,orig_col,'#68614C',202,390,'MULTIPLY')
        if kind=='ivory':
            col=mix(edge,col,'#615540',411,302,'MULTIPLY')
            result=mix(chip,col,'#706A5F',608,570)
        else:
            col=mix(edge,col,'#655239',393,339,'MULTIPLY')
            result=mix(chip,col,'#C7BFAE',593,551)
        result=mix(lost,result,'#BAAD94',825,509)
        L.new(result,p.inputs['Base Color'])
        dull=calc('MULTIPLY',dirt,.28,130,-687)
        prints=calc('MULTIPLY',smear,.62,130,-877)
        rough=calc('SUBTRACT',orig_rough,.076 if kind!='ink' else .092,94,-142)
        rough=calc('ADD',rough,dull,368,-184)
        rough=calc('ADD',rough,prints,583,-279)
        rough=calc('ADD',rough,calc('MULTIPLY',scratch,.249,381,-982),596,-763)
        rough=calc('SUBTRACT',rough,calc('MULTIPLY',wiped,.19,348,-579),804,-240)
        L.new(calc('MAXIMUM',rough,.159,1050,-240),p.inputs['Roughness'])
        # Shallow rippling of the pressed sheet underneath the baked paint.
        tex=node('TexNoise',-615,-1554,'Substrate')
        tex.inputs['Scale'].default_value=4.1
        tex.inputs['Detail'].default_value=2.1
        L.new(xz.outputs[0],tex.inputs['Vector'])
        bump=node('Bump',-234,-1568,'Rolled sheet')
        bump.inputs['Strength'].default_value=.56
        bump.inputs['Distance'].default_value=.009
        L.new(tex.outputs['Fac'],bump.inputs['Height'])
        L.new(orig_bump,bump.inputs['Normal'])
        dent=node('Bump',128,-1316,'Flaked coating')
        dent.invert=True
        dent.inputs['Strength'].default_value=.67
        dent.inputs['Distance'].default_value=.00128
        L.new(lost,dent.inputs['Height'])
        form=node('Bump',-43,-1983,'Hinge pressure and indentation')
        form.inputs['Distance'].default_value=.021
        form.inputs['Strength'].default_value=.84
        L.new(height,form.inputs['Height'])
        L.new(bump.outputs['Normal'],form.inputs['Normal'])
        top=node('Bump',278,-1792,'Paint flake edge')
        top.invert=True
        top.inputs['Distance'].default_value=.0015
        top.inputs['Strength'].default_value=.88
        L.new(chip,top.inputs['Height'])
        L.new(form.outputs['Normal'],top.inputs['Normal'])
        L.new(top.outputs['Normal'],dent.inputs['Normal'])
        L.new(dent.outputs['Normal'],p.inputs['Normal'])


class BellyWearMap(FaceWearMap):
    step=.005
    origin=(-2.56,-3.2)
    size=(1024,512)


def belly_finish(b):
    p=BellyWearMap(SEED+34)
    rng=p.rng
    # Paint along the two edge seams gathers road film; flat centre is
    # clear. Two pale tails of carbon / ceramic dust fan from the slot.
    for e in SIDES:
        for i in range(11):
            x=-2.36+i*.468
            y=-1.94+e*1.023
            p.brush(x,y,.116,.107,rng.uniform(.24,.53))
            p.brush(x,y,.55,.199,rng.uniform(.097,.23))
        for i in range(-3,4):
            y=-1.94+i*.262
            p.brush(e*2.395,y,.131,.164,.473)
            p.brush(e*2.418,y,.19,.38,.199)
        for i in range(34):
            a=rng.uniform(-.16,.16)
            dx=rng.uniform(-.121,.133)
            y=-.855+rng.uniform(-.053,.057)
            length=rng.uniform(.15,.41)
            p.brush(e*1.755+dx,y-.108,.039,length,.122,a,0)
            p.brush(e*1.755+dx+.029,y-.095,rng.uniform(.009,.042),length,.148,a,1)
        p.brush(-2.141,-1.94+e*.702,.24,.24,.216)
    p.rub(-.736,-1.113,-.14,.666,.019,.119)
    p.rub(1.943,-2.481,.742,.38,.043,.053,1)
    p.rub(1.857,-2.553,.684,.169,.018,.145,1)
    p.rub(-1.684,-2.326,.62,.41,.023,.077)
    p.rub(-1.701,-2.311,.62,.364,.023,.052,1)
    # Polishing at the exposed edge, discrete pulls on the baked
    # finish and grey dust worked into the rim by the launch crew.
    for e in SIDES:
        for i in range(27):
            x=rng.uniform(-2.348,2.345)
            y=-1.94+e*1.056
            p.brush(x,y,.193,.083,rng.uniform(.12,.42))
            for j in range(8):
                p.brush(x+rng.gauss(0,.051),y+rng.gauss(0,.019),
                        rng.uniform(.011,.094),rng.uniform(.006,.022),rng.uniform(.2,.92),.07,2)
        for i in range(12):
            x=e*2.411
            y=rng.uniform(-2.9,-.97)
            p.brush(x,y,.123,.245,.209)
            p.brush(x,y,.021,.147,.719,.098,2)
    for x,y,a,l in [(-1.25,-2.411,.361,.47),(-1.923,-2.438,.361,.49),
                   (1.429,-1.097,-.364,.49),(.615,-2.264,-1.278,.309),
                   (2.14,-2.838,-.544,.544),(2.257,-2.89,-.685,.628)]:
        p.rub(x,y,a,l,.046,.18,0)
        p.rub(x,y,a,l,.029,.24,1)
    for x in (-2.36,-1.423,-1.001,-.447,.915,1.86,2.324):
        for j in range(6):
            p.brush(x+rng.gauss(0,.036),-2.887,rng.uniform(.005,.035),rng.uniform(.09,.402),
                    rng.uniform(.037,.213),rng.gauss(-.11,.086))
    # Exposed tip above the bent corner, much less polished than centre.
    p.brush(2.268,-2.887,.387,.105,.724,-.65)
    p.brush(2.255,-2.906,.355,.023,.78,-.59,2)
    img=p.texture()
    img.name='CAR_Lower seam and roller dust'
    # Copy only the three finishes on the exposed south belly panel.
    for ob in b.root.children:
        stem=ob.name.split('.')[0]
        if stem not in ('CAR_Cap plate','CAR_End stripe','CAR_Fleet 07'): continue
        pt=ob.data.vertices[0].co+ob.location
        if pt.z>-5.81 or pt.y>0: continue
        mat=ob.data.materials[0].copy()
        mat.name='CAR_Cap '+mat.name[4:].split('.')[0]
        ob.data.materials[0]=mat
        nt=mat.node_tree
        N,L=nt.nodes,nt.links
        bsdf=N.get('Principled BSDF')
        bsdf.location=(1154,248)
        next(n for n in N if n.type=='OUTPUT_MATERIAL').location=(1464,230)
        co=N.new('ShaderNodeTexCoord')
        co.object=b.root
        co.location=(-1150,-721)
        uv=N.new('ShaderNodeVectorMath')
        uv.operation='MULTIPLY_ADD'
        uv.inputs[1].default_value=(1/5.12,1/2.56,0)
        uv.inputs[2].default_value=(.5,3.2/2.56,0)
        L.new(co.outputs['Object'],uv.inputs[0])
        uv.location=(-903,-724)
        tex=N.new('ShaderNodeTexImage')
        tex.image=img
        tex.location=(-669,-703)
        L.new(uv.outputs[0],tex.inputs[0])
        sep=N.new('ShaderNodeSeparateColor')
        sep.location=(-289,-658)
        L.new(tex.outputs[0],sep.inputs[0])
        shade=bsdf.inputs['Base Color'].links[0].from_socket
        for i,(blend,color) in enumerate((('MULTIPLY','#776F63'),('MIX','#BBB9AC'),('MIX','#746B5C'))):
            mix=N.new('ShaderNodeMixRGB')
            mix.blend_type=blend
            mix.location=(257+i*282,-193)
            mix.inputs[2].default_value=shared.linear(color)
            L.new(sep.outputs[i],mix.inputs[0])
            L.new(shade,mix.inputs[1])
            shade=mix.outputs[0]
        L.new(shade,bsdf.inputs['Base Color'])
        gloss=N.new('ShaderNodeMath')
        gloss.operation='MULTIPLY_ADD'
        gloss.location=(573,-479)
        gloss.inputs[1].default_value=.19
        L.new(sep.outputs[0],gloss.inputs[0])
        L.new(bsdf.inputs['Roughness'].links[0].from_socket,gloss.inputs[2])
        L.new(gloss.outputs[0],bsdf.inputs['Roughness'])


def belly_harness(b):
    m,f=b.m,b.f
    for s in SIDES:
        for e in SIDES:
            # Scalloped shields on both roller pickups. The inner edge is
            # deliberately back from the tape. Clear of the optical path.
            x,y=e*1.755,s*.687
            for j in SIDES:
                f.block(m['alloy'],(x+.241*j,y,-5.852),(.087,.287,.069))
                for k in SIDES:
                    f.rod(m['zinc'],(x+.241*j,y+.103*k,-5.876),(x+.241*j,y+.103*k,-5.915),.034,6)
            for r,d,w,mat in ((.101,5.977,.008,'turned'),(.088,5.984,.005,'graphite'),
                              (.073,5.986,.004,'tile')):
                f.rod(m[mat],(x,y,-d),(x,y,-d-w),r,24)
            # Bellows and angled plug at the scanner, riser tucked back
            # alongside the lifting cheek, doubly clamped at the bend.
            f.rod(m['cadmium'],(e*2.022,s*.671,-5.665),(e*2.183,s*.671,-5.665),.077,8)
            pts=[(e*u,s*v,h) for u,v,h in [(2.16,.671,-5.665),(2.299,.659,-5.662),
                (2.442,.705,-5.629),(2.544,.802,-5.517),(2.703,.957,-5.37),
                (2.872,1.102,-5.193),(3.055,1.212,-4.949),(3.153,1.32,-4.692)]]
            f.tube(m['rubber'],pts,.046)
            for j in range(5):
                u=2.189+.022*j
                f.rod(m['blackoxide'],(e*u,s*.666,-5.666),(e*(u+.015),s*.666,-5.666),.058,12)
            f.rod(m['turned'],pts[3],
                Vector(pts[3]).lerp(Vector(pts[4]),.36),.055,12)
            for v in (1.339,2.574):
                # Each three-line harness continues down into the hull;
                # clamp screws span the channel, black isolator pad below.
                f.block(m['rubber'],(e*2.643,s*v,-5.742),(.29,.121,.146))
                for j in SIDES:
                    ux=e*(2.633+.125*j)
                    f.rod(m['lapped'],(ux,s*v,-5.839),(ux,s*v,-5.864),.025,6)
            for i in range(3):
                u=e*(2.547+.086*i)
                for v in (1.056,2.662):
                    f.rod(m['iron'],(u,s*v,-5.797),(u,s*(v+.052),-5.798),.041,8)
            for k in range(2):
                u=e*(2.547+.086*k)
                f.rod(m['cadmium' if k==0 else 'ivory'],(u,s*1.59,-5.8),(u,s*1.68,-5.8),.036,12)
            # Reinforcing strap across each aft mounting lug.
            f.block(m['iron'],(e*3.18,s*2,-4.88),(.374,1.418,.09))
            f.block(m['blackoxide'],(e*3.18,s*2,-4.94),(.27,1.0,.054))
            for v in (1.677,2.323):
                f.rod(m['alloy'],(e*3.18,s*v,-4.95),(e*3.18,s*v,-5.01),.071,6)
                f.rod(m['blackoxide'],(e*3.18,s*v,-5.),(e*3.18,s*v,-5.023),.033,6)
            # Provide the paired receiver hinge with mount fixings and a
            # safety wire between the two yoke heads.
            u=e*.76
            for j in SIDES:
                f.rod(m['iron'],(u+j*.192,s*3.112,-5.51),(u+j*.192,s*3.112,-5.561),.041,6)
            f.tube(m['cadmium'],[(u-.192,s*3.112,-5.55),(u-.094,s*3.11,-5.565),
                (u+.041,s*3.117,-5.568),(u+.192,s*3.112,-5.55)],.007,6)
    b.flush('Scanner glands and cap harness')


def receiver_glass(b):
    # AR coating: slight drift in the deposited film from cell to cell
    # and shallow glass waviness. Do not disturb the separate guide optics.
    import assets
    skins={}
    for s in SIDES:
        obj=bpy.data.objects['CAR_PV '+('+' if s>0 else '-')+' cell field and bezel']
        for i in (0,6,7):
            if i not in skins:
                mat=obj.data.materials[i].copy()
                mat.name='CAR_AR '+str(i)
                nt=mat.node_tree
                N,L=nt.nodes,nt.links
                shader=N.get('Principled BSDF')
                shader.inputs['Coat Weight'].default_value=.44
                shader.inputs['Coat Roughness'].default_value=.136
                shader.inputs['Coat IOR'].default_value=1.41
                shader.inputs['Specular IOR Level'].default_value=.52
                idn=N.new('ShaderNodeNewGeometry')
                idn.location=(-785,493)
                tint=N.new('ShaderNodeValToRGB')
                tint.location=(-408,483)
                c=shader.inputs['Base Color'].default_value
                for stop,factor in zip(tint.color_ramp.elements,(.82,1.33)):
                    stop.color=tuple(v*factor for v in c[:3])+(1.,)
                L.new(idn.outputs['Random Per Island'],tint.inputs['Fac'])
                L.new(tint.outputs[0],shader.inputs['Base Color'])
                coords=N.new('ShaderNodeTexCoord')
                coords.location=(-1277,-440)
                wav=N.new('ShaderNodeTexNoise')
                wav.location=(-1012,-432)
                wav.inputs['Scale'].default_value=4.9
                wav.inputs['Detail'].default_value=2.
                L.new(coords.outputs['Object'],wav.inputs['Vector'])
                curve=N.new('ShaderNodeBump')
                curve.location=(-513,-378)
                curve.inputs['Strength'].default_value=.41
                curve.inputs['Distance'].default_value=.0013
                L.new(wav.outputs['Fac'],curve.inputs['Height'])
                for key in ('Normal','Coat Normal'):
                    L.new(curve.outputs[0],shader.inputs[key])
                assets.imperfect(mat,'acg_surfaceimperfections003',amount=.103,scale_m=2.38,seed=27,darken=.08)
                skins[i]=mat
            obj.data.materials[i]=skins[i]


def collector_fingers(b):
    # Metallised cell tabs. Same 160 mm pitch, cut-off and slight roll as
    # shared._receivers, so these are on the glass, not on an overlay disk.
    f,m=b.f,b.m
    m['fillet']=b.mat('Ag bus metallisation','#65707A',.72,.26)
    m['solder']=b.mat('Ni bond','#88867B',.68,.33)
    for s in SIDES:
        def inset(x,z):
            return (abs(x)+.078)**2+(abs(z)+.078)**2<=2.36**2
        for j in range(-RECEIVER_GRID//2,RECEIVER_GRID//2):
            z=(j+.5)*.16
            for i in range(-RECEIVER_GRID//2,RECEIVER_GRID//2):
                x=(i+.5)*.16
                if not inset(x,z): continue
                slope=.00025*((i*7+j*13+i*j)%19-9)
                for side in SIDES:
                    u=side*.039
                    def link(a,d,h,k,depth,key):
                        face=[(x+q,s*(depth+slope*q),z-2.67+v) for q,v in ((a,h),(d,h),(d,k),(a,k))]
                        f.add(m[key],face,[(0,1,2,3) if s<0 else (3,2,1,0)])
                    link(u-.00092,u+.00092,-.074,.074,3.31621,'fillet')
                    if inset(x,z+.16):
                        link(u-.0037,u+.0037,.065,.092,3.31656,'solder' if j%4==3 else 'fillet')
                    else:
                        link(u-.006,u+.006,.063,.079,3.31645,'bus')
                        if z>0:
                            edge=math.sqrt(2.36**2-(x+u)**2)
                            link(u-.0022,u+.0022,.076,edge-z,3.31505,'bus')
    b.flush('Series links')


def receiver_locks(b):
    f,m=b.f,b.m
    # A cleated strain relief and rubber-edged clamp on each stow stop.
    for e in SIDES:
        x=e*1.9
        for i in SIDES:
            studs(b,x+i*.071,3.358,-.76-i*e*.072,.019,'zinc')
        f.rod(m['blackoxide'],(x,-3.209,-.68),(x,-3.209,-.614),.064,12)
        f.rod(m['iron'],(x,-3.209,-.615),(x,-3.209,-.587),.046,6)
        # Limit cam, bolted insulated pad and small split-pin keeper.
        f.block(m['dielectric'],(e*1.689,-3.37,-.981),(.214,.057,.129),(0,e*pi/4,0))
        f.block(m['blackoxide'],(e*1.708,-3.422,-.962),(.15,.01,.058),(0,e*pi/4,0))
        for i in SIDES:
            studs(b,1.708*e+i*.031,3.428,-.962-i*e*.031,.016,'turned')
        f.rod(m['chafe'],(x,-3.45,-.77),(x,-3.456,-.77),.019,6)
        f.rod(m['rubber'],(x,-3.455,-.77),(x,-3.458,-.77),.012,6)
        f.tube(m['silver'],[(x+e*.017,-3.455,-.754),(x+e*.049,-3.455,-.747),
                       (x+e*.066,-3.435,-.728),(x+e*.068,-3.397,-.712),
                       (x+e*.058,-3.353,-.71)],.0045,7)
    # Recessed clamps bridging rim segment joints, above the glass.
    for i in range(16):
        a=i*tau/16
        if i in (2,6): continue
        x,z=2.403*cos(a),-2.67+2.403*sin(a)
        f.block(m['zinc'],(x,-3.363,z),(.026,.008,.128),(0,-a,0))
        for v in SIDES:
            studs(b,x-v*.043*sin(a),3.366,z+v*.043*cos(a),.01,'blackoxide')
    b.flush('Receiver lock and links')


def fuse_cover(b):
    # Protected breaker rockers at the waist carry one circuit per motor
    # and a separate auxiliary. Low contrast in the bank, marigold main.
    f,m=b.f,b.m
    for j in range(-6,6):
        x=j*.158 if j!=-6 else -.95
        z=.098 if j!=-6 else .083
        f.block(m['rubber'],(x,-3.024,z),(.136,.017,.266))
        f.block(m['iron' if j not in (1,3,-2) else 'graphite'],
                (x,-3.034,z-.113),(.119,.025,.017))
        d=3.044 if j!=-6 else 3.059
        # A newer cover and worn high ridges on the adjacent push pads.
        if j==1:
            b.box('Renewed breaker pad',(x,-3.043,z),(.089,.009,.205),m['iron'],.004)
            d+=.005
        for k in range(4):
            shade='cadmium' if j==-6 else 'blackoxide'
            if j in (-5,-2,4) and k in (0,2): shade='iron'
            if (j,k) in ((-5,2),(-2,3),(2,0),(4,0)): shade='zinc'
            f.block(m[shade],(x,-d,z+.022+.017*k),(.083,.006,.009))
        mark='zinc' if j in (-4,3) else 'alloy'
        f.block(m[mark if j!=-6 else 'graphite'],(x,-d,z-.062),(.042,.004,.007))
        if j in (-5,-2,4):
            scrape(b,'zinc',x-.021,z+.026,d+.0036,.042,.001,.004,n=4)
        if j==-6:
            scrape(b,'undercoat',x-.022,z-.039,d+.0005,.04,.026,.005,n=6)
        if -5<=j<5:
            shared._type(b,'%02d'%(j+6),(x,-3.027,z-.151),(0,-1,0),(0,0,1),.042,m['alloy'])
        for v in SIDES:
            # The two spare guard rails were blackened at replacement.
            rail='blackoxide' if (j,v) in ((1,-1),(1,1),(4,-1),(-4,1)) else 'iron'
            f.block(m[rail],(x+.061*v,-3.045,z+.021),(.009,.041,.188))
            if (j,v) in ((-5,1),(-3,-1),(0,1),(2,-1),(4,1)):
                state=b.rand.getstate()
                scrape(b,'zinc',x+.061*v-.002,z+.034,3.06571,.001,
                       .017+.004*(j+5),.004,n=5)
                b.rand.setstate(state)
    for x in (-1.08,.934,1.057):
        for z in (-.045,.219):
            studs(b,x,3.022,z,.021,'zinc',True)
    for i in range(6):
        f.block(m['blackoxide'],(1.00,-3.022,.005+i*.032),(.105,.012,.013))
    b.flush('Breaker retainers')


def manifold(b):
    """The heat pipe manifolds. A capped tee meets each exposed return,
    with the flexible tails inside the frame clear of both clevis seats."""
    f,m=b.f,b.m
    for e in SIDES:
        for s in SIDES:
            x=e*3.285
            y=s*2.71
            for t,z in ((1,4.07),(-1,-4.202)):
                f.rod(m['blackoxide'],(x,y,z-.066),(x,y,z+.066),.096,8)
                f.rod(m['alloy'],(x,y,z+t*.059),(x,y,z+t*.085),.092,16)
                f.rod(m['zinc'],(x,y,z+t*.085),(x,y,z+t*.157),.081,8)
                f.rod(m['graphite'],(x,y,z+t*.152),(x,y,z+t*.161),.067,12)
                f.rod(m['cadmium'],(x,y,z+t*.151),(x,y,z+t*.177),.033,6)
                f.rod(m['iron'],(x,y,z),(x-e*.165,y,z),.068,12)
                f.rod(m['zinc'],(x-e*.117,y,z),(x-e*.174,y,z),.085,6)
            for z in (-3.744,-1.805,.062,1.916,3.725):
                # Bulkhead clamp bridging riser and frame, retaining head.
                f.block(m['graphite'],(x-e*.112,y,z),(.239,.144,.122))
                f.rod(m['blackoxide'],(x,y,z-.102),(x,y,z-.079),.083,16)
                f.rod(m['alloy'],(x,y,z+.086),(x,y,z+.101),.082,16)
                if s<0:
                    studs(b,x,2.793,z,.032,'zinc')
                    # The second fastening is on the return flange.
                    f.block(m['iron'],(x-e*.156,-2.786,z),(.119,.018,.096))
                    studs(b,x-e*.156,2.795,z,.029,'blackoxide')
                    for dz in SIDES:
                        f.block(m['zinc'],(x-e*.135,-2.786,z+dz*.054),(.105,.008,.007))
            if s<0:
                # Seat the two exposed brace ends into the riser assembly.
                # Under the west oblique angle the cut end would otherwise
                # appear to stop just in front of the tube.
                for z in (-1.25,3.49):
                    b.box('Brace socket',(e*3.148,-2.797,z),
                          (.191,.292,.197),m['graphite'],.018)
                    f.rod(m['iron'],(e*3.156,-2.934,z),(e*3.156,-2.962,z),.073,16)
                    studs(b,e*3.156,2.961,z,.041,'zinc')
                    f.rod(m['zinc'],(e*3.094,-2.826,z-.189),
                          (e*3.129,-2.826,z-.104),.079,16)
            for z in (-3.501,3.46):
                for i in range(3):
                    u=z+i*.032
                    f.rod(m['blackoxide' if i!=1 else 'faded'],(x,y,u),(x,y,u+.022),.066,12)
                f.rod(m['iron'],(x,y,z-.086),(x,y,z-.020),.07,8)
            # Three little projected clips on the spare leaves.
            for j in (0,2,5):
                z=(j-2.5)*1.216
                for k in (3.534,3.621):
                    f.block(m['zinc'],(e*k,s*2.91,z),(.066,.033,.189))
                    for dz in (-.061,.061):
                        f.rod(m['blackoxide'],(e*k,s*2.922,z+dz),(e*k,s*2.94,z+dz),.018,6)
    b.flush('Coolant tees and mount clips')


def leaf_detail(b):
    """Small panel-to-pipe joints and firing lines. Keep ceramic surfaces
    almost blank; the one replacement has a fresh inspection seal."""
    m,f=b.m,b.f
    for name,color in [('groove','#94988F'),('vein','#D4D3C8')]:
        m[name]=b.mat('Fired '+name,color,.17,.50)
    for e in SIDES:
        for s in SIDES:
            for j in range(RADIATOR_BAYS):
                fresh=(s,e,j)==(-1,-1,4)
                z=(j-2.5)*1.216
                for u in (-.65,0.,.65):
                    f.block(m['vein' if fresh else 'groove'],(e*3.77573,s*2+u,z),
                            (.0012,.008,1.061))
                for k in SIDES:
                    # Small clips at the exposed ends, next to folded loops.
                    y=s*2+k*.904
                    for dz in (-.401,.401):
                        for step in SIDES:
                            a=z+dz+step*.047
                            f.rod(m['blackoxide'],(e*3.738,y,a-.007),(e*3.738,y,a+.007),.058,10)
                    if k!=s: continue
                    f.block(m['iron'],(e*3.775,s*2.73,z-.426),(.009,.101,.026))
                    f.block(m['turned'],(e*3.793,s*2.722,z+.546),(.02,.068,.081))
                    f.rod(m['blackoxide'],(e*3.804,s*2.722,z+.546),
                          (e*3.814,s*2.722,z+.546),.023,6)
                if fresh:
                    # Pencil-sized factory index on the serviced blanket.
                    f.block(m['graphite'],(e*3.777,-2.48,z+.4),(.004,.273,.087))
                    shared._type(b,'E  32',(e*3.780,-2.48,z+.4),(e,0,0),(0,0,1),.07,m['ivory'])
                    for u in (-2.668,-2.692):
                        f.block(m['yellow'],(e*3.777,u,z+.398),(.003,.015,.086))
    b.flush('Radiator edge clips and relief')


def worn_castings(b):
    """Protected bright bits and nail-width abrasions around the lock.
    Everything here is on the outside face of the south cheek."""
    import assets
    m,f=b.m,b.f
    for key,scale,amt,dirt in [('yellow',.88,.165,.27),('iron',1.42,.147,.28),
            ('alloy',1.285,.143,.192),('graphite',1.072,.14,.20),('blackoxide',.88,.18,.15),
            ('grip',.435,.235,.43)]:
        assets.imperfect(m[key],'acg_surfaceimperfections003',amount=amt,scale_m=scale,
                          seed=11,darken=dirt)
    for e in SIDES:
        # Deep broach at the nut centre. The black hex from shared stays
        # exposed as an undercut, with a recessed grey floor.
        x=e*3.82
        f.rod(m['blackoxide'],(x,-2.7775,4.4),(x,-2.7791,4.4),.042,6)
        f.rod(m['graphite'],(x,-2.7790,4.4),(x,-2.7796,4.4),.023,6)
        # Small curls of fretting on the washer where the locking tab turns.
        for j in range(28):
            a=b.rand.uniform(1.94,5.29)
            r=b.rand.uniform(.129,.152)
            u,v=x+cos(a)*r,4.4+sin(a)*r
            L=b.rand.uniform(.004,.031)
            scrape(b,b.rand.choice(('chafe','iron','dust')),u,v,2.7134+.00002*j,
                    -sin(a)*L,cos(a)*L,b.rand.uniform(.001,.004),n=4)
        for a,r in ((.48,.110),(2.524,.102),(-1.112,.111)):
            for i in range(9):
                t=a+b.rand.uniform(-.2,.2)
                u,v=x+r*cos(t),4.4+r*sin(t)
                L=b.rand.uniform(.003,.022)
                scrape(b,b.rand.choice(('lapped','zinc','blackoxide')),u,v,
                       2.77529+.00004*i,-sin(t)*L,cos(t)*L,b.rand.uniform(.001,.005),n=3)
        for u,z in ((3.44,4.08),(3.653,4.205),(3.788,4.714),(3.927,4.086)):
            for j in range(9):
                v=z+b.rand.gauss(0,.013)
                a=e*(u+b.rand.gauss(0,.013))
                scrape(b,b.rand.choice(('chafe','iron','undercoat','zinc')),a,v,2.6244+j*.000024,
                       -e*b.rand.uniform(.002,.03),b.rand.uniform(-.008,.01),b.rand.uniform(.001,.006),n=4)
        for z in (4.144,4.705):
            studs(b,e*3.166,2.775,z,.027,'iron')
    b.flush('Clevis wrench marks')


def common_fittings(b,key):
    return next(ob for ob in b.root.children if ob.name.startswith('CAR_Small fittings')
                and ob.data.materials[0]==b.m[key])


def mission_log(b):
    """Strokes are the shared 31, still grouped in fives; a little paint
    bleeds under the steel mask and the most recent group is less faded."""
    rng=random.Random(SEED+22)
    data=common_fittings(b,'iron').data
    strokes=[[] for i in range(RETURN_COUNT)]
    centers=[-1.299+.139*(i//5)+.023*(i%5) for i in range(RETURN_COUNT)]
    for v in data.vertices:
        x,y,z=v.co
        if abs(y+3.1736)<.00079 and .802<z<.892 and -1.317<x<-.44:
            # Recover the stamp centre before inclination of the tool.
            u=x-(z-.847)*math.tan(.14)
            i=min(range(RETURN_COUNT),key=lambda k:abs(u-centers[k]))
            strokes[i].append(v)
    if any(len(strip)!=8 for strip in strokes):
        # A changed shared stamp layout can safely retain its own finish.
        return
    indices={}
    for name in ('chafe','iron','stamp','graphite','zinc','blackoxide','ink'):
        indices[name]=len(data.materials)
        data.materials.append(b.m[name])
    assignments={}
    for i,strip in enumerate(strokes):
        x=centers[i]
        shift=.0035*sin(i*1.911)+.002*sin(i*.72)
        tilt=rng.uniform(-.056,.051)
        stretch=rng.uniform(.86,1.054)
        shade=('chafe','iron','stamp','graphite','iron','blackoxide','ink')[i//5]
        for v in strip:
            v.co.x+=tilt*(v.co.z-.847)
            v.co.z=.847+(v.co.z-.847)*stretch+shift
            assignments[v.index]=indices[shade]
        # Some of the oldest strokes have lost small irregular spots.
        if i<16:
            for j in range(rng.randrange(1,5)):
                h=rng.uniform(-.026,.026)
                scrape(b,'undercoat',x+(.14+tilt)*h-.004,.847+shift+h,3.17462+j*.000051,
                       rng.uniform(.002,.01),rng.uniform(-.002,.007),rng.uniform(.001,.004),n=3)
    for poly in data.polygons:
        k=poly.vertices[0]
        if k in assignments: poly.material_index=assignments[k]
    data.update()
    b.flush('Stencil skips')


def finish_edges(b):
    """Selective machining on close-up fittings. Refine the existing
    flexible elbows in place; their ends stay on the same unions."""
    import bmesh
    for key in ('graphite','iron','rubber','copper','alloy'):
        data=common_fittings(b,key).data
        bm=bmesh.new()
        bm.from_mesh(data)
        edges=[]
        for edge in bm.edges:
            u,v=edge.verts
            x,y,z=(u.co+v.co)*.5
            x=abs(x)
            if key=='rubber':
                if x>3.69 and abs(y)>.98 and edge.calc_length()>.062:
                    edges.append(edge)
            elif key in ('copper','alloy'):
                # Small radii at the two changes of direction on the
                # power rack returns. Skip the long vertical pipe sections.
                if 2.29<x<2.746 and -2.90<y<-2.58 and -.48<z<-.08 and .1<edge.calc_length()<.46:
                    edges.append(edge)
            elif key=='graphite':
                if y< -3.05 and 2.617<x<3.007 and z>.89:
                    edges.append(edge)
            elif key=='iron':
                if 2.928<x<3.086 and y< -2.874 and z>1.646 and edge.calc_length()>.10:
                    edges.append(edge)
        if edges:
            if key in ('rubber','copper','alloy'):
                bmesh.ops.subdivide_edges(bm,edges=edges,cuts=3,use_grid_fill=True,
                                         smooth=.622 if key=='rubber' else .35)
            else:
                bmesh.ops.bevel(bm,geom=edges,offset=.006 if key=='iron' else .009,
                                segments=2,affect='EDGES',clamp_overlap=True)
            bm.normal_update()
            bm.to_mesh(data)
            data.update()
        bm.free()


def riser_tail(b):
    m,f=b.m,b.f
    for e in SIDES:
        for s in SIDES:
            x,y=e*3.285,s*1.29
            for z in (-4.254,4.116):
                f.rod(m['blackoxide'],(x,y,z-.083),(x,y,z+.082),.098,8)
                f.rod(m['iron'],(x,y,z),(x-e*.131,y,z),.059,12)
                t=1 if z>0 else -1
                f.rod(m['turned'],(x,y,z+t*.074),(x,y,z+t*.109),.076,12)
                f.rod(m['zinc'],(x,y,z+t*.105),(x,y,z+t*.138),.046,6)
    for s in SIDES:
        for e in SIDES:
            # Bonded ferrules over the exposed tubes at each U-bend.
            y=s*2.904
            for j in range(5):
                z=(j-2.5)*1.216
                for h in (.454,.785):
                    f.rod(m['zinc'],(e*3.738,y,z+h-.018),(e*3.738,y,z+h+.018),.055,16)
                    f.rod(m['blackoxide'],(e*3.738,y,z+h-.007),(e*3.738,y,z+h+.007),.056,16)
    b.flush('Riser stops and swages')


def telltale_mount(b):
    """The indicator pivots on the fixed south frame with a protected
    pickup, independent of the fold-out heat exchanger."""
    x,y,z=LEVER_HUB
    f,m=b.f,b.m
    for i in SIDES:
        # Offset cleats clear the moving pointer and the radiator header.
        b.box('Telltale cleat',(3.132,-2.931,z+i*.245),(.311,.189,.084),m['iron'],.012)
        f.rod(m['blackoxide'],(3.115,-2.936,z+i*.245),(3.115,-3.048,z+i*.245),.068,16)
        studs(b,3.115,3.045,z+i*.245,.034,'turned')
        for j in SIDES:
            studs(b,x+.08+.22*j,3.112,z+.274*i,.013,'zinc',True)
    # Short arm, eccentric and clevis behind the dial. 6.5 mm from the
    # follower corresponds to 300 mm at the end of the long arm.
    hub=bpy.data.objects['CAR_Grip pressure telltale']
    short=TAKE_UP/(2*sin(LEVER_SWEEP*.5))
    b.cyl('Indicator spindle',(0,.149,0),.023,.244,m['turned'],'Y',.002,16,parent=hub)
    b.cyl('Eccentric',(-short,.282,0),.011,.04,m['cadmium'],'Y',.001,12,parent=hub)
    # Position take-off enters through a sheathed return, clamped to the
    # frame and led back below the cargo cell.
    x0=3.39
    for mat,r,z1,z2,n in [('iron',.061,1.872,1.962,12),('cadmium',.054,1.82,1.893,6),
                          ('rubber',.039,1.736,1.827,12)]:
        f.rod(m[mat],(x0,-2.985,z1),(x0,-2.985,z2),r,n)
    f.tube(m['blackoxide'],[(x0,-2.985,1.776),(x0,-2.985,1.58),
             (3.379,-2.986,1.462),(3.348,-2.988,1.316),(3.301,-2.999,1.203),
             (3.19,-3.,.904),(3.167,-2.995,.781),(3.146,-2.937,.582),
             (3.12,-2.818,.477),(3.096,-2.77,.371),(3.04,-2.694,.231),
             (2.953,-2.655,.155),(2.78,-2.58,.113),(2.421,-2.32,.096),
             (2.309,-2.084,.093),(2.25,-1.781,.12),(2.25,-1.462,.193),
             (2.152,-1.272,.243),(1.927,-.946,.281)],.029,10)
    f.block(m['iron'],(3.173,-2.912,.825),(.128,.222,.089))
    studs(b,3.175,3.024,.825,.028,'turned')
    f.block(m['blackoxide'],(3.336,-2.931,1.313),(.14,.188,.075))
    studs(b,3.348,3.026,1.313,.019,'zinc')
    # Dial edge, stopped shoulders, rivet holes and a turned nut.
    for i in (-1,1):
        a=i*(LEVER_SWEEP*.5+.358)
        u=x+.153*cos(a)
        v=z+.153*sin(a)
        f.rod(m['zinc'],(u,-3.104,v),(u,-3.179,v),.018,12)
        studs(b,u,3.18,v,.011,'iron')
    f.rod(m['blackoxide'],(x,-3.257,z),(x,-3.262,z),.018,16)
    f.rod(m['iron'],(x,-3.26,z),(x,-3.264,z),.012,6)
    shared._type(b,'GRIP',(x-.019,-3.111,z-.232),(0,-1,0),(0,0,1),.059,m['alloy'])
    for i in range(20):
        angle=(i-9.5)*.059
        f.block(m['iron'],(x+.343*cos(angle),-3.1109,z+.343*sin(angle)),
                (.006,.0024,.021),(0,-angle,0))
    b.flush('Take-off and pointer stops')


def stencil_edges(b):
    """Local tape bleeds and edge losses, at a few corners only."""
    rng=random.Random(SEED+73)
    ob=bpy.data.objects['CAR_Fleet 07']
    for poly in ob.data.polygons:
        ids=list(poly.vertices)
        for a,k in zip(ids,ids[1:]+ids[:1]):
            if rng.random()<.42: continue
            start=ob.data.vertices[a].co
            delta=ob.data.vertices[k].co-start
            dx,dz=delta.x/delta.length,delta.z/delta.length
            u=rng.choice((.051,.325,.627,.966))
            for i in range(rng.randrange(4,15)):
                t=max(0,min(.992,rng.gauss(u,.022/delta.length)))
                v=rng.gauss(0,.0048)
                x=start.x+delta.x*t-dz*v
                z=start.z+delta.z*t+dx*v
                length=rng.uniform(.001,.012)
                if v>=0:
                    mat=rng.choice(('zinc','chafe','dust','faded','iron','stamp'))
                else:
                    mat=rng.choice(('undercoat','faded','dust','stamp'))
                scrape(b,mat,x,z,3.17408+i*.000014,dx*length,dz*length,
                       rng.uniform(.001,.005),n=3,chatter=.45)
    b.flush('Old transfer edges')


def grip_details(b):
    """Kept for gloved use. Hollow side pins and two different surface
    treatments for grip, restricted to the near bank of access handles."""
    m,f=b.m,b.f
    rng=random.Random(SEED+105)
    for e in SIDES:
        x=e*3.006
        for j,z in enumerate(GRIP_HEIGHTS):
            for v in SIDES:
                for offset,length,r,mat,n in [(.065,.012,.041,'blackoxide',16),
                              (.074,.017,.031,'zinc',6),(.089,.005,.015,'rubber',6)]:
                    p=e*(3.006+offset)
                    f.rod(m[mat],(p,-3.094,z+.269*v),
                                 (p+e*length,-3.094,z+.269*v),r,n)
                p=z+.269*v
                f.block(m['blackoxide'],(x,-2.966,p),(.141,.023,.119))
                f.block(m['zinc'],(x,-2.975,p),(.142,.009,.117))
            if j==2: continue
            if e>0:
                for k in range(-7,8):
                    a=z+k*.016
                    f.rod(m['dielectric'],(x,-3.315,a),(x,-3.315,a+.007),.0302,14)
            else:
                # Small islands of yellow left in the burnish, and bare
                # metal extending up towards the heel of a glove.
                for k in range(37):
                    u=rng.uniform(-1.14,.43)
                    a=rng.uniform(-.195,.186)*(.81 if j else 1.)-.052*j
                    length=rng.uniform(.003,.026)
                    r=.02604
                    w=rng.uniform(.055,.24)
                    vertices=[]
                    for h,t in ((0,0.),(.42,-w),(1,.03),(.79,w)):
                        vertices.append((x+r*sin(u+t),-3.315-r*cos(u+t),z+a+h*length))
                    mat=rng.choice(('yellow','yellow','cadmium','chafe','iron','silver'))
                    f.add(m[mat],vertices,[(0,3,2,1)])
    b.flush('Hand stop pins and rubs')


def lower_truss(b):
    """Cleats carry the coolant line pair back to the struts. Separate
    upper and lower flange blocks allow removal of a single length."""
    f,m=b.f,b.m
    for e in SIDES:
        # Rear clamp and a front retaining strap over the two original
        # hexagons. The coupling remains visible above and below the strap.
        for z in (-.894,-3.697):
            x=e*2.608
            f.block(m['graphite'],(x,-2.744,z),(.443,.081,.126))
            b.box('Tube saddle',(x,-2.91,z),(.428,.032,.089),m['iron'],.008)
            for j in SIDES:
                u=x+.174*j
                f.rod(m['blackoxide'],(u,-2.718,z),(u,-2.907,z),.022,12)
                studs(b,u,2.925,z,.023,'turned')
            # The original aft span lies inboard of the pipe pair here.
            f.rod(m['iron'],(x,-2.732,z),(e*2.42,-2.427,z),.051,10)
            f.rod(m['alloy'],(e*2.459,-2.487,z),(e*2.418,-2.423,z),.066,8)
        for j in range(2):
            x=e*(2.54+j*.136)
            for z in (-.894,-3.697):
                for dz in SIDES:
                    v=z+dz*.093
                    f.rod(m['blackoxide'],(x,-2.835,v),(x,-2.835,v+dz*.018),.074,12)
                f.rod(m['zinc'],(x,-2.835,z-.114),(x,-2.835,z-.134),.055,12)
            for z in (-2.026,-2.115):
                f.rod(m['iron' if j==0 else 'bus'],(x,-2.835,z),(x,-2.835,z-.039),.052,12)
        for x,z in ((1.895,-.765),(1.82,-4.81)):
            # Small straps on the slanted joint in the accumulator frame.
            f.rod(m['graphite'],(e*x,-2.79,z),(e*x,-3.017,z),.135,12)
            f.rod(m['zinc'],(e*x,-3.013,z),(e*x,-3.039,z),.081,12)
            f.rod(m['rubber'],(e*x,-3.037,z),(e*x,-3.045,z),.038,6)
    b.flush('Coolant line retainers')



def rolled_lip(b):
    """Sections of cold metal rolled into a little curl under the gouge.
    Taper at both ends. The lit flank is nickel-bright, the return is dull
    and the void beneath the lip drops to the colour of the deep primer."""
    r=random.Random(SEED+88)
    for u,length,h,width in ((.042,.118,-.009,.007),(.125,.222,-.009,.013),
                           (.353,.105,-.010,.008),(.201,.119,-.044,.006)):
        n=math.ceil(length/.0042)
        row=None
        keys=('chafe','blackoxide','turned','lapped','zinc')
        for i in range(n+1):
            t=i/n
            fade=max(.023,sin(t*pi)**.47)
            a=u+t*length
            x=-2.03+a
            z=1.953+.345*a+h+.0013*sin(68*a)+r.uniform(-.0014,.0014)
            w=width*(.73+.18*sin(17*t)+r.uniform(-.21,.4))*fade
            lift=(.0037+.0006*sin(t*24)+r.uniform(-.0007,.0007))*fade
            section=[]
            for k,d in ((-.72,-.003),(-.54,.0001),(-.27,.00047),(.08,lift),(.39,.0008),(.64,-.002)):
                section.append((x-.341*w*k,-3.17536-d,z+w*k))
            if row:
                for j,key in enumerate(keys):
                    if r.random()<.093: key=r.choice(('zinc','undercoat','lapped'))
                    b.f.add(b.m[key],(row[j],section[j],section[j+1],row[j+1]),[(0,1,2,3)])
            row=section
    b.flush('Sheared edge')

def test_lead(b):
    """Strain-relieved jumper on the replacement leaf. The two ring
    lugs do not move. Only the hanging length reacts to release."""
    f,m=b.f,b.m
    mat=shared._finish(b.mat('Woven sleeve','#393D3B',.24,.47),(1.5,.8,5.),.31)
    ferrule=shared._finish(b.mat('Braided shield','#908066',.74,.31),(2.,1.,7.),.54)
    # Left end sits under a narrow strap on the fixed root of the radiator.
    # Right end plugs into the coolant sensor at the clamp.
    a=(-3.559,-3.031,2.108)
    c=(-3.325,-3.019,1.753)
    for i,(x,y,z) in enumerate((a,c)):
        u=x+(.011 if not i else .049)
        v=z+(.091 if not i else .155)
        b.box('Jumper terminal',(u,-2.956,v),(.172,.213,.126),m['iron'],.014)
        b.box('Terminal foot',(u,-2.861,v),(.193,.129,.178),m['blackoxide'],.012)
        for j in SIDES:
            studs(b,u+j*.061,3.061,v,.014,'turned' if i else 'zinc',True)
        f.rod(m['graphite'],(u,-3.032,v+.035),(x,y,z+.027),.046,12)
        f.rod(ferrule,(x,y,z+.062),(x,y,z+.028),.039,8)
        f.rod(m['blackoxide'],(x,y,z+.031),(x,y,z-.015),.031,12)
        for k in range(4):
            f.rod(m['rubber'],(x,y,z+.022-k*.011),(x,y,z+.017-k*.011),.033-k*.0015,12)
    b.flush('Jumper stud terminals')

    # Fair both bends and give separate sheaths a single deformation.
    # Keep pressure on those sockets even at the largest displacement.
    path=cable_path([a,(-3.56,-3.031,2.026),(-3.556,-3.035,1.896),
                     (-3.557,-3.051,1.671),(-3.538,-3.08,1.562),
                     (-3.502,-3.074,1.5),(-3.428,-3.048,1.482),
                     (-3.356,-3.025,1.517),(-3.324,-3.018,1.593),
                     (-3.325,-3.019,1.688),c])
    f.tube(mat,path,.018,12)
    f.tube(ferrule,path[3:14],.01865,12)
    for j,n,key in ((4,1,'blackoxide'),(9,2,'faded'),(13,1,'cadmium'),
                    (30,1,'zinc'),(32,1,'faded'),(34,2,'blackoxide')):
        f.tube(m[key],path[j:j+n+1],.02025,12)
    vert,faces,smooth,slots=[],[],[],[]
    mats=[]
    for material,(v,fs,sm) in f.groups.items():
        start=len(vert)
        vert.extend(v)
        faces.extend(tuple(i+start for i in face) for face in fs)
        smooth.extend(sm)
        slots.extend([len(mats)]*len(fs))
        mats.append(material)
    f.groups.clear()
    ob=b.mesh('Leaf test jumper',vert,faces,mats[0])
    for mt in mats[1:]: ob.data.materials.append(mt)
    ob.data.polygons.foreach_set('use_smooth',smooth)
    ob.data.polygons.foreach_set('material_index',slots)
    ob.shape_key_add(name='CAR_At rest')
    for k in range(2):
        mode=ob.shape_key_add(name=('CAR_Kick out','CAR_Second flex')[k])
        mode.slider_min=-1.2
        mode.slider_max=1.2
        for p in mode.data:
            x,y,z=p.co
            w=max(0.,min(1.,(1.742-z)/.25))
            if x< -3.48:
                w=max(w,min(1.,(2.07-z)/.57)*min(1.,(-3.48-x)/.06))
            w=max(0.,w)
            # Smoothly approach the anchors.
            w=w*w*(3.-2.*w)
            p.co+=w*(Vector((-.037,-.024,.003)) if k==0 else Vector((.004,-.032,.009)))
        for fr in range(14,85):
            u=0.
            for j,at in enumerate(base.KNOCKS):
                t=max(0.,(fr-at)/base.FPS)
                u+=(1. if j==k else -.43)*sin(t*(18.1+3.7*k))*math.exp(-2.97*t)
            mode.value=u
            mode.keyframe_insert('value',frame=fr)
    ob.data.shape_keys.name='CAR_Load transfer'
    ob.data.shape_keys.animation_data.action.name='CAR_Jumper flex'
    base.cue(ob.data.shape_keys,'S3')


def service_bank(b):
    """Sheared keys, insulating bushes, identification wraps and
    witness lacquer. All fixed, south side, clear of the car seats."""
    import assets
    rng=random.Random(SEED+401)
    m,f=b.m,b.f
    m['sleeve']=shared._finish(b.mat('Heat shrink','#242529',.22,.39),(1.,1.,4.),.30)
    m['oldtin']=shared._finish(b.mat('Reused clamp','#87765F',.74,.385),(3.,.5,14.),.40)
    # The aged return has a mild spray of grey scale. The changed bay
    # has bright collets and one new braided boot.
    for i in range(4):
        z=(i-.5)*1.216
        for j in SIDES:
            # Last tube terminates under the shoulder. There is no return
            # above it and consequently no second swage.
            if i==3 and j>0: continue
            x,y=-3.738,-2.904
            p=z+.61+j*.167
            mat='oldtin' if (i,j) in ((2,-1),(1,-1)) else 'zinc'
            if (i,j)==(2,1): mat='turned'
            for d,w,r,key,n in ((-.074,.010,.062,'blackoxide',12),
                            (-.063,.012,.064,mat,12),(-.04,.023,.062,mat,8),
                            (-.016,.008,.062,'chafe',12),(-.006,.012,.061,'turned',12),
                            (.012,.016,.056,'dielectric',12),(.027,.008,.057,mat,12)):
                f.rod(m[key],(x,y,p+j*d),(x,y,p+j*(d+w)),r,n)
            if rng.random()>.40:
                f.block(m['faded' if i!=2 else 'red'],(x-.015,y-.059,p-j*.027),
                        (.012,.0037,.072),(0,.17,0))
        if i not in (1,2,3): continue
        h=z+.085
        for a,d,r,mat in ((-.052,.105,.055,'sleeve'),(-.021,.023,.056,'oldtin'),
                           (.045,.014,.056,'zinc')):
            f.rod(m[mat],(-3.738,-2.904,h+a),(-3.738,-2.904,h+a+d),r,16)
    # Three unequal runs of coloured insulating tape on a visible riser.
    for z,n,metal in ((1.052,2,'cadmium'),(2.654,3,'turned'),(3.307,1,'oldtin')):
        for k in range(n):
            u=z+.029*k
            f.rod(m['dielectric'],(-3.285,-2.71,u-.007),(-3.285,-2.71,u+.022),.065,16)
            f.rod(m[metal if k!=1 else 'faded'],(-3.285,-2.71,u),(-3.285,-2.71,u+.019),.066,16)
    # The tiny secondary retainers on the edges of the stacked leaves.
    for j in range(3):
        z=(j+.5)*1.216
        for x in (-3.534,-3.621):
            if j==1:
                f.block(m['oldtin'],(x,-2.912,z),(.061,.036,.141))
            elif j==0:
                f.block(m['iron'],(x,-2.920,z),(.066,.041,.172))
            for d in SIDES:
                zz=z+d*(.061 if j!=1 else .048)
                studs(b,x,2.94 if j!=1 else 2.929,zz,.017,
                      'cadmium' if j==1 else 'zinc',True)
        for d in (-1,1):
            for a in (-1,1):
                h=z+.547*a
                y=-2+d*.723
                f.rod(m['blackoxide'],(-3.795,y,h),(-3.800,y,h),.033,12)
                f.rod(m['turned' if j==1 else 'zinc'],(-3.798,y,h),(-3.811,y,h),.025,6)
                f.rod(m['ink'],(-3.811,y,h),(-3.813,y,h),.011,6)
        for k in (0,1):
            h=z-.478+.032*k
            f.block(m['chafe' if j!=1 else 'iron'],(-3.7763,-1.344,h),(.0015,.192-.073*k,.012))
    # A witness on two working joints is broken, leaving only the mark
    # on the head of the bolt. Rub on the vertical heat-exchanger lips.
    for x,z,d in ((-3.285,1.916,2.805),(-3.285,3.725,2.806),(-3.156,3.49,2.978)):
        for k in range(3):
            length=rng.uniform(.017,.045)
            scrape(b,'undercoat' if k!=1 else 'red',x-.023,z+.014+k*.003,d+.003+k*.0003,
                   -.7*length,.66*length,.005,n=5)
    b.flush('Swage lands and insulators')

    for key in ('graphite','alloy','iron','yellow','oldtin'):
        mat=m[key]
        # Very fine scouring, just enough to interrupt the long returns.
        # A lower amplitude on parts which were recently replaced.
        assets.imperfect(mat,'acg_paintedmetal004',amount=.21,scale_m=1.76,
                         darken=.20 if key=='yellow' else .32,seed=54)
    # The indexing marks are left outboard on clean ceramic. Dirt gathers
    # more at the cold-crimped edge than at the centre of each leaf.
    fresh=bpy.data.materials['CAR_Fresh ceramic']
    shared._finish(fresh,(.58,2.,8.),.082)
    for new,mat in enumerate((bpy.data.materials['CAR_Ceramic leaves'],fresh)):
        assets.imperfect(mat,'acg_surfaceimperfections003',amount=.22 if not new else .09,
                         scale_m=1.32,seed=43,darken=.21 if not new else .075)
        nt=mat.node_tree
        N,L=nt.nodes,nt.links
        def node(typ,x,y):
            n=N.new('ShaderNode'+typ)
            n.location=x,y
            return n
        bs=N.get('Principled BSDF')
        source=bs.inputs['Base Color'].links[0].from_socket
        co=node('TexCoord',-1573,981)
        sep=node('SeparateXYZ',-1350,970)
        L.new(co.outputs['Generated'],sep.inputs[0])
        attr=[]
        for i in (1,2):
            v=node('Math',-1141,1309-i*257)
            v.operation='PINGPONG'
            v.inputs[1].default_value=.5
            L.new(sep.outputs[i],v.inputs[0])
            attr.append(v.outputs[0])
        m1=node('Math',-934,840)
        m1.operation='MINIMUM'
        for i in range(2): L.new(attr[i],m1.inputs[i])
        grim=node('MapRange',-706,852)
        grim.inputs['From Max'].default_value=.105
        grim.inputs['To Min'].default_value=.19 if new else .61
        grim.inputs['To Max'].default_value=0.
        L.new(m1.outputs[0],grim.inputs[0])
        nu=node('TexNoise',-916,580)
        nu.inputs['Scale'].default_value=26.
        nu.inputs['Detail'].default_value=4.
        L.new(co.outputs['Object'],nu.inputs[0])
        mul=node('Math',-431,735)
        mul.operation='MULTIPLY'
        L.new(nu.outputs[0],mul.inputs[0])
        L.new(grim.outputs[0],mul.inputs[1])
        mix=node('MixRGB',-191,738)
        mix.blend_type='MULTIPLY'
        L.new(mul.outputs[0],mix.inputs[0])
        L.new(source,mix.inputs[1])
        mix.inputs[2].default_value=shared.linear('#6C5844')
        L.new(mix.outputs[0],bs.inputs['Base Color'])



def receiver_terminals(b):
    """Conductor straps go over the joins between serviceable receiver
    segments. The warm tin links are insulated from the aluminium bezel.
    Keep the two mechanical catch positions free."""
    m,f=b.m,b.f
    for i in range(16):
        if i in (2,6): continue
        a=i*tau/16
        def frame(radius,angle=0,d=3.36):
            t=a+angle
            return radius*cos(t),-d,-2.67+radius*sin(t)
        # Two-leaf shunt on the cylindrical outer flange, curved at the
        # lip. Two plated contacts on each side of the film joint.
        for j in SIDES:
            x,y,z=frame(2.452,j*.0083,3.369)
            f.block(m['blackoxide'],(x,y,z),(.062,.022,.043),(0,-a,0))
            f.rod(m['oldtin' if i in (0,4,9,11) else 'zinc'],(x,y,z),(x,-3.387,z),.018,8)
            f.rod(m['ink'],(x,-3.386,z),(x,-3.388,z),.007,6)
            p=frame(2.471,j*.007,3.372)
            q=frame(2.503,j*.007,3.344)
            f.tube(m['oldtin' if i%3==2 else 'zinc'],
                   (p,frame(2.499,j*.007,3.369),q,frame(2.503,j*.007,3.304)),.009,8)
        x,y,z=frame(2.431,0,3.37)
        f.block(m['bus' if i%4 else 'zinc'],(x,y,z),(.011,.006,.08),(0,-a,0))
        # Continuity check on replaced segments and witness varnish.
        if i in (1,3,5,8,14):
            x,y,z=frame(2.465,.055,3.3608)
            for j in range(2 if i==5 else 1):
                scrape(b,'chafe' if i!=3 else 'cadmium',x-j*.018*sin(a),z+j*.018*cos(a),-y,
                       .039*cos(a+pi*.69),.039*sin(a+pi*.69),.011,n=5)
    # Paired fine pressure bands, one at each string boundary. Keep the
    # blue face broad and dark, with a lit edge in the steep gallery view.
    for j in range(-12,13,4):
        h=j*.16
        ll=math.sqrt(2.36**2-h*h)-.011
        for axis in (0,1):
            ctr=(0.,-3.3172,-2.67+h) if not axis else (h,-3.3186,-2.67)
            a=axis*pi/2
            f.block(m['graphite'],ctr,(ll*2,.0014,.012),(0,a,0))
            f.block(m['bus' if j%8==0 else 'oldtin'],(ctr[0],ctr[1]-.00082,ctr[2]),
                    (ll*2-.008,.00066,.0047),(0,a,0))
    # Small bent-over tabs where the ends of each row meet the insulator.
    for j in range(-14,14):
        h=(j+.5)*.16
        u=math.sqrt(2.35**2-h*h)
        for e in SIDES:
            x=e*u
            f.block(m['solder' if j%4 else 'bus'],(x,-3.32,-2.67+h),(.042,.009,.016),
                    (0,-math.atan2(h,x),0))
    b.flush('Bonded receiver rim')
    # Anti-reflective coating applied in lots of 16 tiles. Small but
    # visible variation at a glance in the copper grazing reflection.
    for i in (0,6,7):
        nt=bpy.data.materials['CAR_AR '+str(i)].node_tree
        N,L=nt.nodes,nt.links
        bs=N.get('Principled BSDF')
        co=N.new('ShaderNodeTexCoord')
        co.location=(-1602,1064)
        m1=N.new('ShaderNodeVectorMath')
        m1.operation='MULTIPLY_ADD'
        m1.location=(-1350,1029)
        m1.inputs[1].default_value=(1/.64,0.,1/.64)
        m1.inputs[2].default_value=(0.,1.,2.67/.64)
        L.new(co.outputs['Object'],m1.inputs[0])
        region=N.new('ShaderNodeVectorMath')
        region.operation='FLOOR'
        region.location=(-1125,1044)
        L.new(m1.outputs[0],region.inputs[0])
        seed=N.new('ShaderNodeTexWhiteNoise')
        seed.location=(-908,1044)
        L.new(region.outputs[0],seed.inputs[0])
        tone=N.new('ShaderNodeMapRange')
        tone.location=(-676,948)
        tone.inputs['To Min'].default_value=.062
        tone.inputs['To Max'].default_value=.265
        L.new(seed.outputs[0],tone.inputs[0])
        L.new(tone.outputs[0],bs.inputs['Coat Roughness'])
        gain=N.new('ShaderNodeMapRange')
        gain.location=(-676,1260)
        gain.inputs['To Min'].default_value=.21
        gain.inputs['To Max'].default_value=.80
        L.new(seed.outputs[0],gain.inputs[0])
        L.new(gain.outputs[0],bs.inputs['Coat Weight'])
        tint=N.new('ShaderNodeMixRGB')
        tint.blend_type='MULTIPLY'
        tint.location=(-411,1096)
        L.new(seed.outputs[0],tint.inputs[0])
        L.new(bs.inputs['Base Color'].links[0].from_socket,tint.inputs[1])
        tint.inputs[2].default_value=(.54,.69,.78,1.)
        L.new(tint.outputs[0],bs.inputs['Base Color'])

    # The terminal housings tucked below the door bear on metal carriers.
    # Dress the block ends and seat both of the diagonal struts.
    for e in SIDES:
        x,z=e*1.927,.097
        b.box('Terminal lid',(x,-3.052,z),(.626,.045,.365),m['graphite'],.014)
        for k in SIDES:
            for j in SIDES:
                studs(b,x+k*.274,3.075,z+j*.144,.014,'oldtin' if e+k==0 else 'zinc',True)
        x=e*1.997
        b.box('Coupling shoe',(x,-3.012,-.292),(.312,.076,.362),m['iron'],.014)
        b.box('Shoe insulator',(x,-3.05,-.296),(.201,.025,.256),m['blackoxide'],.011)
        f.rod(m['oldtin' if e<0 else 'turned'],(x,-3.061,-.312),(x,-3.084,-.312),.081,8)
        f.rod(m['graphite'],(x,-3.081,-.312),(x,-3.095,-.312),.053,12)
        studs(b,x,3.094,-.312,.032,'zinc')
        for j in SIDES: studs(b,x+.108*j,3.049,-.434,.015,'zinc',True)
        # Brace bearing into the upright inside the accumulator.
        x=e*2.202
        z=-3.62
        b.box('Diagonal cleat',(x,-2.84,z),(.228,.232,.264),m['iron'],.022)
        f.rod(m['graphite'],(x,-2.837,z),(e*2.19,-2.449,z),.111,16)
        f.rod(m['blackoxide'],(x,-2.953,z),(x,-2.982,z),.079,12)
        studs(b,x,2.98,z,.054,'turned')
    # Recessed bar on spare breaker distinguishes it from powered set.
    f.block(m['blackoxide'],(.79,-3.043,.098),(.091,.015,.197))
    for j in (-1,1):
        f.block(m['zinc'],(.79,-3.053,.095),(.008,.003,.091),(0,.51*j,0))
    b.flush('Gland carriers and brace pins')

def keels(b):
    """Two unlike scuff guards below the outer seat frames. Replacement
    cover on the west side with folding bail and safety wire on the latch."""
    m,f=b.m,b.f
    for e in SIDES:
        x=e*3.18
        y=-2.
        b.box('Guard packing',(x,y,-5.056),(.45,1.189,.078),m['blackoxide'],.023)
        skin=m['iron' if e>0 else 'alloy']
        b.box('Lug impact guard',(x,y,-5.142),(.499,1.056,.124),skin,.041)
        for i in SIDES:
            for j in SIDES:
                u,v=x+i*.174,y+j*.411
                f.rod(m['blackoxide'],(u,v,-5.192),(u,v,-5.215),.047,12)
                f.rod(m['zinc' if i<0 else 'turned'],(u,v,-5.211),(u,v,-5.239),.034,6)
                f.rod(m['ink'],(u,v,-5.236),(u,v,-5.241),.014,6)
        if e<0:
            for j in SIDES:
                f.block(m['blackoxide'],(x,y+.266*j,-5.206),(.457,.067,.031))
                f.block(m['iron'],(x,y+.266*j,-5.221),(.444,.046,.018))
            b.box('Drop bail recess',(x,y,-5.217),(.245,.388,.037),m['graphite'],.016)
            f.tube(m['yellow'],[(x-.079,y+.099,-5.227),(x-.079,y+.097,-5.249),
                       (x-.079,y-.113,-5.265),(x-.044,y-.151,-5.265),
                       (x+.053,y-.151,-5.265),(x+.079,y-.103,-5.265),
                       (x+.079,y+.098,-5.248),(x+.079,y+.103,-5.227)],.019,10)
            f.rod(m['zinc'],(x-.13,y+.114,-5.247),(x+.13,y+.114,-5.247),.037,12)
            # Untwisted tails threaded through the centre of the folded bail.
            f.tube(m['bus'],[(x-.017,y-.154,-5.239),(x-.04,y-.147,-5.291),
                    (x+.004,y-.204,-5.267),(x+.081,y-.244,-5.239),
                    (x+.129,y-.314,-5.22),(x+.174,y-.411,-5.221)],.006,6)
            # Bond to frame. The loose return is captured inside the rail.
            path=cable_path([(x-.141,-1.49,-5.089),(-3.34,-1.328,-5.15),
                 (-3.326,-1.175,-5.167),(-3.184,-1.123,-5.195),(-3.022,-1.176,-5.238),
                 (-2.826,-1.334,-5.387),(-2.723,-1.507,-5.49)])
            f.tube(m['sleeve'],path,.039,12)
            for i in (4,11,14):
                f.tube(m['oldtin' if i==4 else 'faded'],path[i:i+2],.044,12)
        else:
            for j in range(-2,3):
                b.box('Guard rib',(x,y+j*.123,-5.212),(.341,.067,.046),
                      m['graphite'],.012,(0,0,-.069))
    b.flush('Load cheek retainers')
    # The fall protection struck the east outboard corner of the cap.
    # The nearest captive fixing is just outside the crumple.
    import bmesh
    for o in b.root.children:
        if not o.name.startswith('CAR_Cap plate') or o.location.y>0 or o.location.z>0: continue
        bm=bmesh.new()
        bm.from_mesh(o.data)
        for setback in (.179,.092):
            bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                 dist=.00003,plane_co=(2.47-setback,-1.105,0.),plane_no=(1.,-1.,0.))
        for v in bm.verts:
            x,y,z=v.co
            t=max(0.,(x-y-3.396)/.179)
            v.co.z+=.027*t**1.6
            v.co.x-=.019*t*t
            v.co.y+=.014*t
        bm.normal_update()
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
        for md in o.modifiers:
            if md.type=='BEVEL': md.width=.023
    # The far stripe has chalked on the upper run. Keep the broken red
    # instantly recognisable through the shadow of the moving head.
    for o in b.root.children:
        if o.name.split('.')[0]!='CAR_End stripe': continue
        pt=o.data.vertices[0].co+o.location
        if pt.z>0 or pt.y<0: continue
        mat=o.data.materials[0].copy()
        mat.name='CAR_North return pigment'
        o.data.materials[0]=mat
        nt=mat.node_tree
        n=nt.nodes.new('ShaderNodeMixRGB')
        n.location=(144,620)
        n.inputs[0].default_value=.26
        n.inputs[2].default_value=shared.linear('#B59B82')
        src=nt.nodes.get('Principled BSDF').inputs['Base Color']
        nt.links.new(src.links[0].from_socket,n.inputs[1])
        nt.links.new(n.outputs[0],src)



def last_inspection(b):
    """Hand-sized detail only on the working side of the door."""
    import assets
    f,m=b.f,b.m
    rnd=random.Random(SEED+57)
    pencil=shared._finish(b.mat('Checking pencil','#4E5759',.15,.51),(1.3,1.,.8),.38)
    m['pencil']=pencil
    # Purser's check through the edge of the morning stamp in wax pencil.
    # Two little hesitations near the start. The last pull tails to a point.
    old=b.rand
    b.rand=rnd
    strokes=[(-2.339,1.066,.022,-.025,.007),(-2.318,1.042,.023,.031,.009),
             (-2.298,1.069,.048,.069,.0072),(-2.252,1.136,.009,.016,.003)]
    for j,(x,z,dx,dz,w) in enumerate(strokes):
        scrape(b,'pencil',x,z,3.1752+j*.00006,dx,dz,w,n=11,chatter=.22)
        scrape(b,'chafe',x+.004,z+.002,3.17508+j*.000015,dx*.97,dz*.94,w*.35,n=9)
    # Metal plate is continuously brushed around and below the punched
    # through type. Most handling is confined to the fixing corners.
    for ob in b.root.children:
        if not ob.name.startswith('CAR_Rating plate') or ob.location.y>0: continue
        mat=ob.data.materials[0].copy()
        mat.name='CAR_Brushed legend'
        ob.data.materials[0]=mat
        assets.imperfect(mat,'acg_surfaceimperfections003',amount=.31,
            scale_m=.502,seed=51,darken=.32)
        x,_,z=ob.location
        w=max(v.co.x for v in ob.data.vertices)
        h=max(v.co.z for v in ob.data.vertices)
        for side in SIDES:
            # Eccentric shadow of the last rivet and parted old sealant.
            for up in SIDES:
                cx=x+side*(w-.021)
                cz=z+up*(h-.021)
                f.rod(m['blackoxide'],(cx,-3.187,cz),(cx,-3.1894,cz),.0124,10)
                for k in range(3):
                    a=rnd.randrange(5)*.5-.7
                    u=cx+.016*cos(a)*-side
                    v=cz+.016*sin(a)*-up
                    scrape(b,rnd.choice(('chafe','turned','zinc')),u,v,
                           3.1884+k*.000037,-side*rnd.uniform(.007,.02),
                           -up*rnd.uniform(.001,.009),rnd.uniform(.001,.0043),n=4)
            for i in range(17):
                u=x+rnd.uniform(-w+.027,w-.112)
                v=z+side*(h-rnd.uniform(.004,.018))
                scrape(b,rnd.choice(('zinc','chafe','iron','faded')),u,v,
                        3.1882+i*.000021,rnd.uniform(.003,.066),rnd.uniform(-.002,.001),
                        rnd.uniform(.001,.0035),n=4)
    # Fine key shoulder, uplift protection, and the narrow sprung fork
    # that retains each dog. Back and hinge bolts catch different lights.
    for j,(e,z) in enumerate(DOGS):
        x=e*2.806
        for side in SIDES:
            u=x+side*.039
            f.block(m['oldtin' if j==1 else 'zinc'],(u,-3.381,z-.169),(.007,.043,.057),
                    (0,.145*side,0))
            f.block(m['blackoxide'],(u,-3.391,z-.141),(.01,.041,.011))
            f.rod(m['turned'],(x+side*.045,-3.368,z),(x+side*.052,-3.368,z),.016,12)
            f.rod(m['iron'],(x+side*.051,-3.368,z),(x+side*.056,-3.368,z),.011,8)
        if j!=2:
            # Worn tops of the knurling on three handles.
            for i in range(30):
                u=rnd.uniform(-.029,.011)
                v=-.108-.018*rnd.randrange(4)
                scrape(b,rnd.choice(('zinc','chafe','grip','service')),
                       x+u,z+v+rnd.uniform(-.003,.003),3.40866+i*.000024,
                       rnd.uniform(.003,.017),rnd.uniform(-.003,.006),
                       rnd.uniform(.0009,.0035),n=3)
    b.rand=old
    b.flush('Dock tally and safety forks')


def build():
    coll=bpy.data.collections.new('CAR')
    bpy.context.scene.collection.children.link(coll)
    # Use the pre-existing split car, never a second drive or proof.
    root=shared.car(base.CAR_START, shared.SEA_ROT, 'CAR_', geo=False, number='07')
    base.collect(root,coll)
    base.animate_car(root)
    b=Detail(root,coll)
    grip_bank(b)
    telltale(b)
    finishes(b)

    # Load and inspection hardware.
    door_levers(b)
    seal_wire(b)
    inspection_marks(b)
    sockets(b)
    cap_fasteners(b)
    panel_fasteners(b)
    grip_wear(b)
    gasket(b)

    # Soft wear masks and physical losses in the top coat.
    paint_depth(b)
    strike(b)
    paint_loss(b)
    rim_wear(b)
    face_paint(b)

    # The lower cap, its optics and the stowed power system.
    belly_finish(b)
    belly_harness(b)
    receiver_glass(b)
    collector_fingers(b)
    receiver_locks(b)
    fuse_cover(b)
    manifold(b)
    leaf_detail(b)

    # Detail the assembled fittings in place.
    worn_castings(b)
    mission_log(b)
    finish_edges(b)
    riser_tail(b)
    telltale_mount(b)
    stencil_edges(b)
    grip_details(b)
    lower_truss(b)
    rolled_lip(b)
    test_lead(b)
    service_bank(b)
    receiver_terminals(b)
    keels(b)
    last_inspection(b)
