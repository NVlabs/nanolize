"""ML-1, east hold-down and flying shoe. All lengths in metres.
The lock is keyed locally and draw pin strain is baked into their shapes.
All rigid motion other than unlocking comes from the shared pivots.
The clamp and fixed casting are drawn in deck coordinates (Z0 at level 0).
The pin and shoe station is in the shoe empty, Z0 at 710 mm.
"""
from math import cos, sin, pi, tau, radians
import random
import bpy
from mathutils import Vector
import base
import shared as s

SEED = 50601
SIDES = (-1, 1)
RACE_BOLTS = 14       # per side, in shared
TURNS = 8             # lock wire, per side
HOSE_STEPS = 64       # equal arc intervals, before jaw acceleration
N_HOOD_KEEPERS = 9
N_HINGE_SCREWS = 8
PORT_INDEX = (-2,-1,0,1,2)
PIN_INTERVALS = 60    # axial sections across 150 mm of taper
DRAW_STEPS = 44       # half-frames after release
# The 50 fps exposure at f19 sees the striker clear the keeper.
# Pairs are seconds from B422 and withdrawal (m) or opening (deg).
LATCH = ((-.013,0.),(-.008,.006),(0.,.064),(.011,.117),(.015,.119),
         (.021,.116),(.03,.117))
TRIP = ((-.004,0.),(0.,18.),(.007,46.),(.014,56.),(.023,52.),(.035,53.))
N_DIE, N_PIN = 112, 80
LAND = .03110  # radius of the swaging land
PIN_LENGTH = base.PIN_STROKE + .006
DIE_HEIGHT = .1665
PX, PY, PZ = base.DIES
TABLE = PZ - base.DECK_Z - DIE_HEIGHT
Z = PZ - base.DECK_Z
J = base.JAW_PIVOT
LOCK_LOC = (5.540, -.341, 3.454)
LOCK_TILT = -.566
PITS=((5.8254,3.3759,.00355),(5.8337,3.361,.0021),(5.8478,3.3593,.0042))
CHIPS=(((5.314,3.677),(5.348,3.679),.0067),((5.362,3.679),(5.378,3.681),.0049),
       ((5.467,3.674),(5.482,3.678),.0046),((5.692,3.663),(5.721,3.648),.0056),
       ((5.176,3.483),(5.214,3.485),.0074),((5.816,3.559),(5.846,3.516),.0053),
       ((5.953,3.357),(5.963,3.328),.0044))
PEEN=((-.46,.09),(-.608,.035),(-1.41,.056),(-2.012,.073),(-2.243,.028))

class Shop(s._Kit):
    def __init__(self):
        super().__init__('HOLD')
        self.collection = base.package('HOLD')
        self.orig = list(self.collection.objects)
        self.rng = random.Random(SEED)
        self.deck = base.ANCHORS[1]
        self.jaw = bpy.data.objects['HOLD_Claw'].parent
        assert self.jaw.parent == base.ML['Clamp1']
        self.shoe = base.SHOES[1]
        self.sole = base.CONTACT_Z-self.shoe.location.z
        self.m = {}
    def _name(self, name):
        return 'HOLD_' + name
    def part(self, n):
        return [o for o in self.orig if o.name.split('.')[0]=='HOLD_'+n]
    def radii(self, ob, width=.003, seg=3):
        b = next((m for m in ob.modifiers if m.type=='BEVEL'),None)
        if not b:
            self._bevel(ob,width)
            b = ob.modifiers[-1]
        b.width = width
        b.segments = seg
        b.harden_normals = True
        return ob

def stock(k):
    # starting swatches, sRGB. Specular rolls over the radiused edges.
    for n,col,met,rough,b in (
            ('die seat','666563',.82,.338,.000082),('black oxide','37445A',.87,.251,.000062),
            ('draw bronze','997953',.86,.277,.000058),('rolled edge','CDC8B4',.92,.150,.000024),
            ('cast','62635F',.47,.49,.00065),('web','414648',.57,.49,.00047),
            ('seal','262427',.08,.55,.00022),('satin','989891',.76,.34,.000089),
            ('turned','AAA99F',.89,.255,.00006),('lap','C3C1B8',.93,.18,.000016),('pin','C3BBA6',.92,.153,.000021),
            ('tool','606262',.88,.32,.00006),('blue','424858',.77,.285,.00007),
            ('plated','B8B7AB',.74,.35,.000052),('hose','292829',.04,.49,.00015),
            ('ram','435555',.33,.43,.00027),('stripe','BF7927',.18,.38,.00016),
            ('paint','D6D5CA',.22,.4,.00025),('hood','BDBDB5',.24,.52,.00028),('primer','70422D',.46,.53,.00035),('witness','964426',.19,.51,.00025),
            ('grease','2D231C',.19,.25,.000079),('wire','958D7E',.76,.34,.00004)):
        k.m[n] = k.mat(n,col,met,rough,noise=128,bump=b)
    for typ,m in (('Claw','cast'),('Jaw face','cast'),('Jaw fillet','web'),
                  ('Toe','turned'),('Contact face','lap'),('Shoe','paint'),
                  ('Shoe flange','satin'),('Shoe stud','plated'),('Heel lock','tool')):
        for ob in k.part(typ):
            ob.data.materials[0] = k.m[m]
            if ob.modifiers: ob.modifiers[0].segments = 4

def spun(k, name, par, pos, path, n=48, rot=(0,0,0), into=None, warp=None):
    """Section from outside bottom, up and in. Third field finishes next band.
    Consecutive zero radii are omitted, so the same routine makes a blind bore.
    """
    points,faces,finish=[],[],[]
    loops=[]
    for i,(r,h,m) in enumerate(path):
        ring=[]
        for j in range(n if r else 1):
            a=tau*j/n
            rr,zz=warp(i,a,r,h) if warp else (r,h)
            ring.append(len(points))
            points.append((rr*cos(a),rr*sin(a),zz))
        loops.append(ring if r else ring*n)
    for i,row in enumerate(loops):
        top=loops[(i+1)%len(loops)]
        for j in range(n):
            b=(j+1)%n
            f=tuple(dict.fromkeys((row[j],row[b],top[b],top[j])))
            if len(f)>2:
                faces.append(f)
                finish.append(path[i][2])
    if into is None:
        o=k.mesh(name,points,faces,None,par)
    else:
        o=into
        o.modifiers.clear()
        o.data=k._geo(name,points,faces,None,False)
    o.location=pos
    o.rotation_euler=rot
    mats=list(dict.fromkeys(finish))
    for m in mats: o.data.materials.append(k.m[m])
    o.data.polygons.foreach_set('material_index',[mats.index(m) for m in finish])
    o.data.polygons.foreach_set('use_smooth',[True]*len(faces))
    o.data.set_sharp_from_angle(angle=radians(25))
    return o

def dies(k):
    # Distinct seat, locking ring, reliefs, hard blue lip and honed throat.
    # Bearing faces EXACTLY at Z. The first 150 mm draws through the bore.
    path=[
        (.108,-DIE_HEIGHT,'tool'),(.115,-.160,'tool'),(.115,-.156,'satin'),
        (.113,-.154,'tool'),(.113,-.124,'turned'),(.109,-.121,'tool'),
        (.094,-.115,'grease'),(.088,-.115,'grease'),(.088,-.110,'blue'),
        (.092,-.109,'satin'),(.095,-.105,'satin'),(.095,-.100,'tool'),
        (.094,-.099,'die seat'),(.094,-.043,'satin'),(.093,-.042,'blue'),
        (.090,-.041,'grease'),(.090,-.037,'tool'),(.093,-.036,'satin'),
        (.093,-.022,'turned'),(.092,-.020,'black oxide'),(.084,-.009,'turned'),
        (.084,-.005,'rolled edge'),(.0813,-.0018,'rolled edge'),(.078,0,'turned'),
        (.055,0,'rolled edge'),(.0415,0,'rolled edge'),(.035,-.0035,'blue'),
        (LAND,-.006,'tool'),(LAND,-.022,'satin'),(.036,-.028,'tool'),
        (.036,-.156,'blue'),(.04,-DIE_HEIGHT,'tool')]
    for side,o in zip(SIDES,k.part('Draw die')):
        def cut(i,a,r,h):
            if i in (1,2,3,4,5):
                f=(a+pi/8)%(pi/4)-pi/8
                return min(r,(.109 if i in (3,4) else .108 if i==5 else .110)/cos(f)),h
            if i in (20,21,22,23,25,26):
                d=max(0,cos(3*a+side*1.21))**24
                tap=0.
                if i in (21,22,23):
                    cuts=PEEN if side<0 else ((-.58,.124),(-.41,.06),(-1.09,.18))
                    for ang,w in cuts:
                        tap+=max(0.,1-abs((a-ang+pi)%tau-pi)/(1.32*w))
                    tap*=.862+.138*cos(a*31.+i)
                    # Knocked inward and DOWN. No raised burrs in the joint.
                    return r-.0014*d-.00245*tap,h-.00064*d-.00255*tap
                return r+(.0024 if i>24 else -.0009)*d,h-.00063*d
            return r,h
        finish=list(path)
        if side>0:
            finish[12]=(.094,-.099,'black oxide')
            finish[19]=(.092,-.020,'die seat')
            finish[4]=(.113,-.124,'draw bronze')
        spun(k,'Draw die',k.deck,(PX,side*PY,Z),finish,N_DIE,into=o,warp=cut,
             rot=(0,0,radians(19.) if side>0 else 0.))
    die_sleeves(k)
    # The casting used to protrude through the polished table by 0.5 mm.
    for name in ('Anvil','Casting cheek'):
        for ob in k.part(name):
            for v in ob.data.vertices:
                if v.co.x<5.61: v.co.z=min(v.co.z, TABLE-.078)
            # Planing below original Z2.780 otherwise folds the two
            # inboard vertices inside out at the left of the crown.
            for v in ob.data.vertices:
                if abs(v.co.x-5.107)<.001 and abs(v.co.z-(TABLE-.078))<.0001:
                    # Top vertices follow the low-to-high order of the
                    # original extrusion. The one adjacent to the long
                    # diagonal needs a real, radiused vertical face.
                    n=len(ob.data.vertices)//2
                    j=v.index%n
                    if any(ob.data.vertices[(j+s)%n].co.z<2.55 for s in (-1,1)):
                        v.co.z=TABLE-.136
    tab=k.part('Die table')[0]
    tab.location.z=TABLE-.0375
    k.radii(tab,.007,4)

def drawpins(k):
    """A soft taper takes a permanent set passing through the harder die.
    Stock below the throat keeps its taper. Material which has passed the
    land does not spring back. Geometric approximation, no force solver.
    All cross sections follow the shared shoe, at the actual shared rise.
    """
    import numpy as np
    def pin_radius(z):
        return LAND-.00009+max(0.,-z-.018)*.022
    levels=[(.026,-PIN_LENGTH,'turned'),(.031,-.154,'lap'),
            (pin_radius(-.150),-.150,'tool')]
    for j in range(1,PIN_INTERVALS+1):
        h=-.15+j*(.15/PIN_INTERVALS)
        levels.append((pin_radius(h),h,'pin'))
    levels.extend([(.031,.005,'tool'),(0,.005,'tool'),(0,-.149,'blue'),
       (.006,-.149,'blue'),(.009,-.155,'tool'),(.013,-PIN_LENGTH,'tool')])
    def radius(raw,h):
        # Radius of the working die closes smoothly over its entry taper.
        t=min(1.,max(0.,(-.0263-h)/.010))
        return min(raw,LAND-.00009+.0048*t*t)
    for side,o in zip(SIDES,k.part('Hold pin')):
        # Both dies act over the full 150 mm. Leave the extra four
        # millimetres of pilot on the nearer end, below the working taper.
        stock=list(levels)
        pilot=.004 if side<0 else 0.
        stock[0]=(.0252,-PIN_LENGTH-pilot,'turned')
        stock[1]=(.03095,-.154-pilot*.5,'blue')
        stock[-1]=(.013,-PIN_LENGTH-pilot,'tool')
        first=35 if side<0 else 40
        rings=(5,8,53) if side<0 else (4,12,13,51)
        for i in range(3,PIN_INTERVALS+3):
            r,h,mat=stock[i]
            if i in rings:
                mat='black oxide' if i<20 else 'turned'
            elif first<=i<first+6:
                mat='rolled edge'
            stock[i]=(r,h,mat)
        spun(k,'Hold pin',k.shoe,(PX,side*PY,k.sole),stock,N_PIN,into=o,
             warp=lambda i,a,r,h:(radius(r,h),h))
        if base.SID!='S6':continue
        initial=o.shape_key_add(name='HOLD_Stock',from_mix=False)
        keys=o.data.shape_keys
        keys.name='HOLD_Drawn section'
        keys.use_relative=False
        release=base.frame_at(base.RELEASE)
        initial.interpolation='KEY_LINEAR'
        keys.eval_time=initial.frame
        keys.keyframe_insert('eval_time',frame=release)
        rest=np.empty((len(o.data.vertices),3),dtype=np.float32)
        initial.data.foreach_get("co",rest.ravel())
        for step in range(1,DRAW_STEPS+1):
            f=release+.5*step
            lift=s.rise(base.T(f))
            shape=o.shape_key_add(name='HOLD_Draw %05.1f mm'%(lift*1000.),from_mix=False)
            shape.interpolation='KEY_LINEAR'
            coords=rest.copy()
            for j,(r,h,_) in enumerate(stock[:3+PIN_INTERVALS]):
                old=radius(r,h)
                new=radius(r,h+lift)
                if old-new>.0000001:
                    coords[j*N_PIN:(j+1)*N_PIN,:2]*=new/old
            shape.data.foreach_set("co",coords.ravel())
            keys.eval_time=shape.frame
            keys.keyframe_insert('eval_time',frame=f)
        keys.eval_time=initial.frame
    pad=k.part('Contact face')[0]
    pad.location.z=base.TOE_Z-k.shoe.location.z-.016
    toe=k.part('Toe')[0]
    toe.location.z=base.TOE_Z-base.DECK_Z+.023
    k.radii(toe,.0025,3)

def lock(k):
    # Dry-break pilot catch below the toe. Local +Z up the sloping jaw.
    m=k.m
    p=k.empty('Claw lock carrier',LOCK_LOC,(0,LOCK_TILT,0),k.jaw)
    for z in (-.444,-.239):
        k.box('Lock saddle',(0,.064,z),(.136,.057,.068),m['web'],p,bevel=.006)
    k.cyl('Claw cylinder',(0,0,-.351),.061,.238,m['ram'],p,n=52,bevel=.006)
    for r,z,w,mat in ((.069,-.47,.034,'web'),(.068,-.234,.042,'web'),
                      (.053,-.209,.012,'satin'),(.037,-.195,.017,'tool')):
        k.cyl('Gland',(0,0,z),r,w,m[mat],p,n=48,bevel=.002)
    k.box('Claw keeper',(0,.088,.042),(.128,.119,.084),m['web'],p,bevel=.011)
    slide=k.empty('Claw pneumatic catch',parent=p)
    witness(k,slide)
    if base.SID=='S6':
        for dt,d in LATCH:
            slide.location.z=-d
            slide.keyframe_insert('location',index=2,frame=base.frame_at(base.RELEASE+dt))
        slide.location.z=0
    cylinder_details(k,p,slide)

def witness(k,slide):
    """Polished bolt, split colour collar and the service pin eye.
    Section goes through the real pilot chamfer and down its centre mark.
    """
    spun(k,'Claw witness rod',slide,(0,0,0),[
        (.025,-.223,'lap'),(.026,-.221,'lap'),(.026,.0255,'turned'),
        (.02565,.026,'lap'),(.02565,.031,'lap'),(.0219,.0346,'turned'),
        (.021,.035,'satin'),(.008,.035,'lap'),(.005,.033,'tool'),
        (.004,.029,'tool'),(0,.026,'tool'),(0,-.223,'tool')],56)
    spun(k,'Claw collar',slide,(0,0,0),[
        (.042,-.059,'turned'),(.046,-.055,'turned'),(.046,-.039,'stripe'),
        (.04636,-.0385,'stripe'),(.04642,-.014,'stripe'),(.046,-.013,'satin'),
        (.046,-.010,'turned'),(.043,-.007,'satin'),(.028,-.007,'tool'),
        (.0261,-.008,'tool'),(.0261,-.059,'tool')],48)
    # Intersect the profile with the collar.  A blue-grey steel bush
    # catches wear along the oval of the orange snap indicator.
    q=k.empty('Claw service eye',(.062,-.009,-.036),(pi/2,0,0),slide)
    def outline(j,t,r,h):
        # Tangent semicircular tip. Extend the left flat into the collar.
        x,z=cos(t),sin(t)
        if j in (0,1,2,3,4,5,6) and x<0:
            return min(r/max(.0001,abs(z)),r*1.37/-x),h
        return r,h
    spun(k,'Claw witness tab',q,(0,0,0),[
        (.0185,-.0295,'stripe'),(.0205,-.0286,'stripe'),(.0215,-.026,'stripe'),
        (.0215,.026,'stripe'),(.0205,.0286,'stripe'),(.0194,.02935,'stripe'),
        (.0185,.0295,'stripe'),(.0115,.0295,'turned'),(.01135,.0302,'tool'),
        (.00975,.0302,'lap'),(.00825,.0286,'tool'),(.00825,-.028,'satin'),
        (.0102,-.0295,'stripe')],48,warp=outline)

def build():
    k=Shop()
    stock(k)
    dies(k)
    drawpins(k)
    shoe_forging(k)
    shoe_fastenings(k)
    jaw_seat(k)
    reinforce_jaw(k)
    lock(k)
    trunnion(k)
    ram_bore(k)
    table(k)
    hood(k)
    wear(k)
    finishes(k)
    inspection_patch(k)
    hose_skin(k.m['hose'])
    cold_draw(k)
    bed_details(k)
    fitted_finish(k)
    shoe_registers(k)
    pilot_details(k)
    bolt_ties(k)
    hood_lap(k)

# Finishing tools. The same handed local basis (X,Y,Z) is used for the
# nut, stud, hole and cotter. This keeps lock wire attached during travel.
def boss(k,n,pos,r,h,mat,parent,axis=(0,0,1),b=.0007,sides=24):
    return k.cyl(n,pos,r,h,k.m[mat],parent,Vector(axis).to_track_quat('Z','Y'),
                 n=sides,bevel=min(b,h*.24,r*.22))

def profile(k,o,shape,y,w,mat,rad=.006):
    """Re-cut the existing shared part (a radial XZ section)."""
    pts=list(shape)
    if sum(x*pts[(i+1)%len(pts)][1]-z*pts[(i+1)%len(pts)][0] for i,(x,z) in enumerate(pts))<0:
        pts.reverse()
    n=len(pts)
    v=[(x,y+d*w*.5,z) for d in SIDES for x,z in pts]
    f=[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]
    f.extend((j,j+n,(j+1)%n+n,(j+1)%n) for j in range(n))
    o.data=k._geo(o.name[5:],v,f,k.m[mat],False)
    o.location=(0,0,0)
    k.radii(o,rad,4)
    return o

def cord(k,name,p,pts,r,mat,smooth=True,cyclic=False):
    """Cubic path through clips with continuous tangent in the free spans."""
    path=[]
    for i in range(len(pts)-1):
        a,b,c,d=[Vector(pts[max(0,min(j,len(pts)-1))]) for j in (i-1,i,i+1,i+2)]
        for j in range(5 if smooth else 1):
            f=j/5
            path.append(b + .5*f*((c-a) + f*((2*a-5*b+4*c-d)+f*(3*(b-c)+d-a))))
    path.append(Vector(pts[-1]))
    if mat=='hose':
        return k.tube(name,even_spacing(path,HOSE_STEPS),r,k.m[mat],p,cyclic,res=6)
    o=k.tube(name,path,r,k.m[mat],p,cyclic,res=1 if r<.004 else 2)
    return o

def washer(k,p,loc,r,depth,mat='tool',into=None,name='Bearing washer',n=36):
    a=min(depth*.19,r*.049)
    return spun(k,name,p,loc,[(r-a,0,mat),(r,a,mat),(r,depth-a,mat),
               (r-a,depth,mat),(r*.438,depth,'tool'),(r*.438,0,'tool')],n=n,into=into)

def nut(k,p,loc,r,h,mat,phi,into=None,name='Nut',high=True):
    # Lathe-chamfer a hex blank: narrow at the corner, almost untouched
    # halfway along the flat. The exposed end carries a separate stud.
    def hexflat(i,a,R,Z):
        f=(a+pi/6)%(pi/3)-pi/6
        return (min(R,.8660254*r/cos(f)),Z)
    bands=[(.82,0),(.959,.054),(1,.106),(1,.853),(.93,.928),(.836,.988),
           (.787,1),(.557,1),(.516,.966),(.516,0)]
    o=spun(k,name,p,loc,[(x*r,z*h,mat if i<7 else 'tool') for i,(x,z) in enumerate(bands)],
           36 if high else 18,(0,0,phi),into,hexflat)
    o.data.set_sharp_from_angle(angle=radians(21))
    return o

def threads(k,p,r,z,n,pitch,mat):
    points=[]
    for i in range(1+n*20):
        t=i/20
        points.append((r*cos(tau*t),r*sin(tau*t),z+t*pitch))
    cord(k,'Thread crest',p,points,pitch*.265,mat,False)

def fastener(k,p,pos,axis,r,mat='satin',into=None,phi=None,high=True,head='Tapped stud',at=None):
    """r is hex circumradius. A recessed washer, nut and run-out."""
    if phi is None: phi=k.rng.uniform(-.5,.5)
    ref=k.empty(head+' seat',pos,Vector(axis).to_track_quat('Z','Y'),p)
    if at is not None:
        ref.rotation_mode='XYZ'
        ref.rotation_euler=at
    washer(k,ref,(0,0,-.0002),1.183*r,.161*r,'tool',n=36 if high else 20)
    nut(k,ref,(0,0,r*.151),r,.747*r,mat,phi,into=into,name=head,high=high)
    if into is not None:
        into.parent=ref
    # True countersink on the exposed cross-drilled stud. The roll-off
    # of the crest and the narrow patch of blue are distinct on the end.
    if high and (head=='Shoe stud' or head=='Heel lock') and pos[1]<0:
        a=pos[0]<5.20
        b=pos[2]>5.30
        ht=1.335 if a else 1.282 if b else 1.361
        crown='satin' if a else 'tool'
        path=[(.497,-.045,'tool'),(.5,.882,'black oxide'),
              (.509,1.184,'tool'),(.506,ht-.057,'turned'),
              (.47,ht-.008,'turned'),(.421,ht,crown),
              (.257,ht,'satin' if a else 'blue'),
              (.237,ht-.011,crown),(.158,ht-.009,'turned'),
              (.083,ht-.074,'tool'),(.078,ht-.116,'blue'),(0,ht-.143,'blue'),
              (0,-.045,'tool')]
        spun(k,head+' core',ref,(0.,0.,0.),[(x*r,h*r,ma) for x,h,ma in path],36)
        threads(k,ref,r*.518,r*.873,4,.094*r,'turned')
        return ref
    ht=1.32 if high else 1.104
    boss(k,head+' core',(0,0,r*ht*.5),r*.515,r*ht,'satin' if high else 'tool',ref,
         sides=32 if high else 12,b=r*.061)
    if high:
        threads(k,ref,r*.525,r*.864,4,.091*r,'turned')
        # Rolled thread ends have a stamped centre and bright upset rim.
        boss(k,'Centre punch',(0,0,r*ht),r*.091,r*.009,'tool',ref,sides=13)
    return ref

def splitpin(k,p,r,angle,sign=1):
    # A pair of splayed tails, one folded down over the fastener's cheek.
    z=1.123*r
    q=k.empty('Cotter direction',(0,0,z),(0,0,angle),p)
    def leg(a):
        return [(r*x,r*y,r*w*sign) for x,y,w in a]
    pts=[(-.74,.01,-.42),(-.69,.01,-.13),(-.56,.01,-.044),
         (.53,0,-.036),(.676,0,-.102),(.779,0,-.071),(.805,0,.032),
         (.73,0,.114),(.624,0,.088),(.545,0,.035),(-.539,0,.035),
         (-.704,.01,.14),(-.80,.036,.24),(-1.06,.082,.278)]
    if sign==-1 and r==.036 and p.location.y<0:
        # Fold one tail round the upset end. Clock the other two around
        # their actual cross-drill, showing an eye beyond the washer.
        pts[3:10]=[(.54,0,-.038),(.667,.018,-.126),(.814,.022,-.084),
                   (.847,.024,.034),(.74,.016,.132),(.622,.01,.098),(.545,0,.036)]
        pts[0:2]=[(-.192,-.018,-.288),(-.441,.011,-.281),
                  (-.6,.014,-.222),(-.671,.006,-.119)]
        if angle<0:pts[-2:]=[(-.89,-.053,.184),(-1.072,-.04,.207),(-1.186,-.082,.138)]
    cord(k,'Split pin',q,leg(pts),r*.043 if r==.036 else r*.035,'wire')
    for d in SIDES:
        boss(k,'Cotter hole',(d*r*.505,0,0),r*.115,.0015,'tool',q,(1,0,0),.0002,16)

def zerk(k,p,pos,axis):
    o=k.empty('Oil point',pos,Vector(axis).to_track_quat('Z','Y'),p)
    boss(k,'Grease hex',(0,0,.005),.011,.012,'satin',o,sides=6)
    spun(k,'Grease nipple',o,(0,0,0),
         [(.008,.011,'tool'),(.005,.015,'turned'),(.005,.020,'turned'),
          (.008,.022,'turned'),(.008,.025,'turned'),(.004,.029,'turned'),
          (.002,.029,'tool'),(.001,.024,'tool'),(.001,.011,'tool')],20)

def jaw_seat(k):
    """The upper contact is ground level. Its cheeks bury the dovetail."""
    m=k.m
    lower=base.TOE_Z-k.shoe.location.z
    u=k.part('Contact face')[0]
    k.radii(u,.0024,3)
    for side in SIDES:
        k.box('Shoe pressure stop',(5.226,side*.23,lower-.020),(.17,.032,.022),
              m['tool'],k.shoe,bevel=.0035)
    k.box('Shoe shim',(5.223,0,lower-.031),(.232,.48,.0035),m['tool'],k.shoe,bevel=.001)
    for d,ob in zip(SIDES,k.part('Toe knuckle')):
        q=k.empty('Claw oscillating bearing',(5.256,d*.256,3.578),(-d*pi/2,0,0),k.jaw)
        # The section exposes a turned thrust face round the head.
        spun(k,'Toe knuckle',q,(0,0,0),
             [(.094,-.004,'cast'),(.093,.002,'web'),(.085,.017,'web'),
              (.083,.028,'turned'),(.080,.032,'satin'),(.073,.032,'grease'),
              (.072,.030,'grease'),(.072,.026,'tool'),(.068,.025,'blue'),
              (.066,.028,'blue'),(.062,.028,'lap'),(.061,.023,'tool'),
              (.043,.023,'tool'),(.043,-.004,'tool')],n=64,into=ob)
        ob.parent=q
        o=k.part('Toe pin')[int(d>0)]
        o.parent=q
        spun(k,'Toe pin',q,(0,0,0),[
            (.058,.020,'turned'),(.058,.032,'turned'),(.055,.036,'turned'),
            (.050,.036,'blue'),(.048,.035,'satin'),(.023,.035,'tool'),
            (.022,.040,'tool'),(.022,.074,'turned'),(.021,.077,'satin'),
            (.015,.078,'turned'),(.006,.078,'blue'),(.002,.074,'tool'),
            (0,.073,'tool'),(0,.020,'tool')],n=60,into=o)
        h=k.part('Hex')[int(d>0)]
        h.parent=q
        nut(k,q,(0,0,.035),.042,.028,'satin',.14*d,into=h)
        threads(k,q,.022,.061,4,.0032,'tool')
        c=k.empty('Keeper offset',(0,0,.022),parent=q)
        splitpin(k,c,.042,.58*d,-1)
        zerk(k,q,(.048,-d*.044,.026),(.27,-.36*d,.9))

def shoe_fastenings(k):
    for j,ob in enumerate(k.part('Shoe stud')):
        d=SIDES[j//2]
        x=ob.location.x
        q=fastener(k,k.shoe,(x,d*.326,ob.location.z),(0,d,0),.036,
                   'plated' if j in (0,3) else 'satin',ob,head='Shoe stud',
                   at=(-d*pi*.5,0,0))
        splitpin(k,q,.036,(1.16,-.45,.82,-.3)[j],d)
    # The newer left nut is still light. The mate has a darker,
    # phosphate surface, keeping flash off the two end faces.
    k.part('Shoe stud')[1].data.materials[0]=k.m['tool']
    for j,ob in enumerate(k.part('Heel lock')):
        a=(.08,-.36,-.16,.48)[j]
        fastener(k,k.shoe,(5.36,ob.location.y,ob.location.z),(1,0,0),.026,
                   'tool' if j!=2 else 'plated',ob,phi=a,head='Heel lock',at=(0,pi/2,0))
    # Close safety wire turns between the near side lock flats, leaving
    # a short irregular doubled pigtail folded towards the shoulder.
    for d in SIDES:
        for f in SIDES:
            pts=[]
            for i in range(1+TURNS*9):
                t=i/(TURNS*9)
                u=t*(1-t)
                a=(t+d*u*(.042-.058*t))*tau*TURNS
                pts.append((5.378+.042*u+f*.0015*cos(a),
                            d*(.276-.007*t-.029*d*u+f*.00149*sin(a)),5.192+.156*t))
            pts += [(5.378,d*.272,5.357),(5.38,d*.286,5.366),
                    (5.378,d*.311,5.369),(5.372,d*(.322-.002*d),5.349),
                    (5.372-f*.0015,d*(.319+f*.0016),5.331+f*.002-d*.005)]
            if d<0:
                pts[-5:]=[(5.378,-.272,5.357),(5.38,-.286,5.374),
                       (5.382,-.316,5.377+f*.0015),(5.377,-.332,5.361+f*.0014),
                       (5.376-f*.0019,-.329+f*.002,5.338+f*.004)]
            lead=cord(k,'Lock wire turns',k.shoe,pts,.00149,'wire',False)
            safety_spring(lead,.0053,d)

# The photographs are data only. Body colour, amount of polish and wear
# are driven separately so the same tool steel looks different on a land,
# a turned lip, and the oil-dark inside of the die.
def shop_maps():
    import assets
    maps={}
    for key,item,channel in [
            ('grain','acg_metal047b','color'),
            ('brush','acg_metal009','rough'),
            ('rub','acg_surfaceimperfections003','opacity'),
            ('rubthrough','acg_paintedmetal004','metal')]:
        path=assets.path(item,channel)
        im=bpy.data.images.load(path,check_existing=False)
        im.name='HOLD_'+item+'.'+channel
        im.colorspace_settings.name='Non-Color'
        im.pack()
        maps[key]=im
    maps['score']=next(im for im in bpy.data.images if im.name.endswith('acg_metal007.rough'))
    return maps

def finish_metal(mat,maps,kind,edge=False):
    """Three physical scales, in object metres. Never world-locked."""
    nt=mat.node_tree
    nd=nt.nodes
    link=nt.links.new
    bs=nd['Principled BSDF']
    basecol=mat.diffuse_color[:3]
    rough=mat.roughness
    for n in list(nd):
        if n.type not in ('BSDF_PRINCIPLED','OUTPUT_MATERIAL'): nd.remove(n)
    def node(typ,x,y):
        n=nd.new('ShaderNode'+typ)
        n.location=(x,y)
        return n
    def val(a,b):
        if hasattr(a,'node'):link(a,b)
        else:b.default_value=a
    def mix(f,x,y,a,b,blend='MIX'):
        n=node('MixRGB',x,y)
        n.blend_type=blend
        for q,soc in zip((f,a,b),n.inputs):val(q,soc)
        return n.outputs[0]
    def math(op,x,y,a,b):
        n=node('Math',x,y)
        n.operation=op
        val(a,n.inputs[0]);val(b,n.inputs[1])
        return n.outputs[0]
    def rng(v,x,y,f,t,a,b):
        n=node('MapRange',x,y)
        for i,soc in enumerate((v,f,t,a,b)):val(soc,n.inputs[i])
        return n.outputs[0]
    def maptex(m,scale,y):
        n=node('VectorMath',-1510,y)
        n.operation='SCALE'
        n.inputs[3].default_value=1/scale
        link(uv,n.inputs[0])
        i=node('TexImage',-1310,y)
        i.image=maps[m]
        i.projection='BOX'
        i.projection_blend=.27
        link(n.outputs[0],i.inputs[0])
        return i.outputs[0]
    def grain(freq,y,detail):
        n=node('TexNoise',-1300,y)
        n.inputs['Scale'].default_value=freq
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.67
        link(uv,n.inputs[0])
        return n.outputs[0]
    seed=node('ObjectInfo',-2030,120)
    coords=node('TexCoord',-2030,430)
    dis=node('VectorMath',-1770,200)
    dis.operation='ADD'
    link(coords.outputs['Object'],dis.inputs[0])
    link(seed.outputs['Random'],dis.inputs[1])
    uv=dis.outputs[0]
    if kind=='pin':
        # Lengthwise draw tracks instead of circumferential turning marks.
        # Stretch along the pin, then rotate the sampled metal grain.
        rot=node('VectorRotate',-1873,-134)
        rot.rotation_type='EULER_XYZ'
        rot.inputs['Rotation'].default_value=(0,pi/2,0)
        link(uv,rot.inputs[0])
        sc=node('VectorMath',-1716,-301)
        sc.operation='MULTIPLY'
        sc.inputs[1].default_value=(.194,2.02,2.02)
        link(rot.outputs[0],sc.inputs[0])
        uv=sc.outputs[0]
    cast=kind in {'cast','web','ram'}
    paint=kind in {'paint','ram','stripe','hood'}
    machined=not (cast or paint)
    polished=kind in {'lap','turned','blue','pin'}
    # Thin wear over the casting, coarse orange peel on enamel, brushed
    # grain only on the mill-finished parts.
    if machined:
        tooth=maptex('brush',.453 if polished else .618,170)
    else:
        tooth=maptex('grain',.851 if cast else .629,170)
    tide=maptex('rub',1.23 if cast else .697,800)
    marks=maptex('rubthrough' if paint or cast else 'score',.689 if cast else .362,-210)
    dry=grain(11.3 if cast else 19.8,475,5.)
    grit=grain(298 if cast else 383,-593,2.)
    wear=rng(marks,-962,-221,.14 if machined else .11,.49 if machined else .85,0.,1.)
    stain=rng(tide,-992,849,.022,.27,0.,.72 if kind in ('cast','web') else .29 if kind in ('paint','satin','plated') else .53)
    wash=rng(dry,-978,560,.282,.668,0.,1.)
    toothv=rng(tooth,-978,178,.263 if machined else .125,.62 if machined else .536,0.,1.)
    # Weathering in the paint is subtle. Edges expose iron and zinc primer.
    def tint(v,g=1,b=1):
        return (v*basecol[0],v*basecol[1]*g,v*basecol[2]*b,1.)
    dark,light=((.57,1.31) if cast else (.80,1.12) if paint else (.77,1.17))
    c=mix(wash,-756,702,tint(dark,.954,.911),tint(light,.998,1.05))
    c=mix(.26 if cast else .098,-548,523,c,toothv,'OVERLAY')
    c=mix(stain,-354,737,c,(.47,.399,.326,1.) if not polished else (.76,.728,.697,1.),'MULTIPLY')
    if edge:
        c=mix(wear,-123,489,c,s._rgba('AB9783'))
    elif paint or cast:
        c=mix(wear,-123,489,c,(.63,.602,.58,1.) if cast else (.76,.75,.69,1.),'MULTIPLY')
    else:
        c=mix(wear,-123,489,c,(.68,.632,.582,1.),'MULTIPLY')
    val(c,bs.inputs['Base Color'])
    # Variations on a clean face, then dried oil and scratches.
    rv=math('ADD',-733,236,toothv,wash)
    delta=.134 if not polished else .085
    rv=rng(rv,-551,184,.30,1.71,rough-delta,rough+delta*.71)
    rv=math('ADD',-341,161,rv,math('MULTIPLY',-751,423,stain,.19 if not polished else .12))
    rv=math('ADD',-134,148,rv,math('MULTIPLY',-540,-51,wear,-.15 if edge else .128))
    val(rv,bs.inputs['Roughness'])
    if edge: val(rng(wear,-331,-32,0.,1.,mat.metallic,.88),bs.inputs['Metallic'])
    h=math('ADD',-739,-417,toothv,math('MULTIPLY',-991,-565,grit,1.12 if cast else .445))
    h=math('SUBTRACT',-505,-417,h,math('MULTIPLY',-711,-159,wear,.69))
    bump=node('Bump',-197,-339)
    bump.inputs['Distance'].default_value=(.00131 if cast else .00047 if paint else
                                             .00014 if kind=='pin' else .000085 if polished else .000212)
    bump.inputs['Strength'].default_value=.74
    link(h,bump.inputs['Height'])
    link(bump.outputs['Normal'],bs.inputs['Normal'])
    if polished:
        bs.inputs['Anisotropic'].default_value=.17
    bs.location=(177,260)
    nd['Material Output'].location=(485,260)

def finishes(k):
    maps=shop_maps()
    for name in ('cast','web','paint','hood','lap','pin','turned','satin','tool','blue','plated','ram','stripe'):
        finish_metal(k.m[name],maps,name)
    for name in ('die seat','black oxide','draw bronze','rolled edge'):
        finish_metal(k.m[name],maps,'turned')
    for name in ('cast','web','paint'):
        e=k.m[name].copy()
        e.name='HOLD_'+name+' arris'
        k.m[name+' edge']=e
        finish_metal(e,maps,name,True)
    for ob in k.collection.objects:
        if ob.type!='MESH' or not ob.active_material:continue
        n=ob.active_material.name[5:]
        if n+' edge' not in k.m:continue
        for b in ob.modifiers:
            if b.type=='BEVEL':
                if len(ob.data.materials)==1:
                    ob.data.materials.append(k.m[n+' edge'])
                b.material=1

def shoe_forging(k):
    m=k.m
    leg=k.shoe
    sole=k.sole
    # A ground, replaceable slipper carries the load of both dies. Its
    # lower surface IS the shared Shoe object. Keep its Z datum exact.
    foot=k.part('Shoe')[0]
    foot.data=k._geo('Slipper',[ (x,y,z) for z in (0,.018)
         for x,y in ((-.125,-.31),(.108,-.31),(.125,-.293),(.125,.293),
                     (.108,.31),(-.125,.31))],
         [(5,4,3,2,1,0),tuple(range(6,12))]+[(j,(j+1)%6,6+(j+1)%6,j+6) for j in range(6)],
         m['satin'],False)
    foot.location=(5.228,0,sole)
    # The arris is ground around the slipper. The underside is still
    # flat at the gauge plane over both entire pressure annuli.
    foot.data.materials.append(m['rolled edge'])
    k.radii(foot,.0031,4)
    foot.modifiers[0].material=1
    # The load path into the thrust structure. A forged throat at mid-height
    # returns to wide radii just before both machined flanges.
    sec=forging_section()
    core=s._ml_plate(k,leg,'Shoe web',sec,0,.558,m['paint'],b=.008)
    k.radii(core,.0085,5)
    core.data.polygons.foreach_set('use_smooth',[True]*len(core.data.polygons))
    core.data.set_sharp_from_angle(angle=radians(31))
    for d,f in zip(SIDES,k.part('Shoe flange')):
        sec=[(5.082,5.118),(5.341,5.118),(5.362,5.136),
             (5.362,5.214),(5.351,5.239),(5.35,5.282),
             (5.362,5.305),(5.362,5.378),(5.318,5.417),
             (5.181,5.431),(5.112,5.478),(5.082,5.478)]
        profile(k,f,sec,d*.292,.068,'satin',.008)
        # Lapped edges visible from the outer face, no intrusion into slit.
        rib=[(5.295,5.129),(5.345,5.129),(5.347,5.164),(5.333,5.226),
             (5.333,5.331),(5.343,5.395),(5.314,5.415),(5.295,5.415)]
        s._ml_plate(k,leg,'Shoe buttress',rib,d*.157,.029,m['paint'],b=.009)
    heel=k.part('Heel')[0]
    # The fixed receiver for the adjacent mast is at +10 degrees.
    # Leave the near edge wide and relieve its north end to Y +331 mm.
    profile(k,heel,[(5.025,5.105),(5.077,5.105),(5.109,5.119),(5.109,5.485),
                    (5.094,5.52),(5.055,5.559),(5.025,5.559)],-.01575,.6935,'satin',.009)

def cylinder_details(k,p,slide):
    m=k.m
    # Keeper bush is bored out to take the end of the witness rod.
    spun(k,'Keeper seat',p,(0,0,0),[
         (.046,-.003,'turned'),(.050,0,'web'),(.050,.01,'satin'),
         (.051,.014,'tool'),(.051,.051,'tool'),(.046,.054,'web'),
         (.027,.054,'blue'),(.027,.002,'lap'),(.031,-.003,'tool')],44)
    for z in (-.44,-.245):
        k.box('Saddle foot',(.004,.086,z),(.145,.063,.085),m['cast'],p,bevel=.01)
    for x in (-.049,.049):
        for y in (-.047,.047):
            boss(k,'Tie rod',(x,y,-.351),.007,.249,'satin',p)
            for z in (-.231,-.469):
                boss(k,'Tie corner',(x,y,z),.014,.035,'tool',p,b=.0019)
                head=boss(k,'Tie nut',(x,y,z+.023),.011,.014,'satin',p,sides=6,b=.0012)
                head.rotation_mode='XYZ'
                head.rotation_euler.z=(x*36.3+y*12.+z*24.)%1.
                boss(k,'Tie tail',(x,y,z+.031),.006,.007,'tool',p)
    for z,r,w,ma in ((-.225,.0689,.004,'satin'),(-.255,.062,.01,'blue'),
            (-.462,.0691,.006,'tool'),(-.452,.062,.007,'satin'),
            (-.190,.039,.005,'seal'),(-.199,.039,.003,'satin'),
            (-.276,.0612,.006,'web'),(-.424,.0614,.004,'web')):
        boss(k,'Gland ring',(0,0,z),r,w,ma,p,sides=48)
    boss(k,'Witness shoulder',(0,0,-.0585),.042,.0065,'tool',slide,sides=40)
    boss(k,'Witness clip',(0,0,-.077),.02632,.006,'blue',slide,sides=40)
    # A captive pawl can only rock free once the rod has dropped.
    # Viewed from -Y, its bright nose rotates left past a fixed pin.
    k.box('Pawl ear',(-.059,-.016,.042),(.062,.061,.065),m['web'],p,bevel=.009)
    hinge=k.empty('Claw trip',(-.07,-.058,.04),parent=p)
    sec=[(-.024,.008),(-.023,-.041),(-.014,-.095),
         (.004,-.099),(.022,-.082),(.025,-.067),
         (.011,-.062),(.019,-.015),(.02,.009),(.014,.022),(-.011,.022)]
    pr=s._ml_plate(k,hinge,'Claw release dog',sec,0,.022,m['tool'],b=.003)
    k.radii(pr,.0042,3)
    k.box('Pawl strike',(.022,.0245,-.0757),(.014,.027,.028),m['satin'],hinge,bevel=.002)
    k.box('Pawl wear',(-.004,-.011,-.078),(.016,.0019,.027),m['satin'],hinge,bevel=.00085)
    # A through-pin carries both the lever and its spacer into the ear.
    boss(k,'Pawl axle',(-.07,-.033,.04),.0093,.055,'tool',p,(0,1,0))
    boss(k,'Pawl boss',(-.07,-.063,.04),.0165,.028,'satin',p,(0,1,0))
    boss(k,'Pawl nut',(-.07,-.081,.04),.013,.01,'tool',p,(0,1,0),sides=6)
    boss(k,'Pawl centre',(-.07,-.087,.04),.007,.004,'turned',p,(0,1,0))
    k.box('Spring stop',(-.118,.001,.063),(.026,.102,.028),m['cast'],p,bevel=.005)
    k.box('Stop rib',(-.091,-.009,.058),(.058,.038,.024),m['web'],p,bevel=.005)
    if base.SID=='S6':
        for dt,deg in TRIP:
            hinge.rotation_euler.y=radians(deg)
            hinge.keyframe_insert('rotation_euler',index=1,frame=base.frame_at(base.RELEASE+dt))
        hinge.rotation_euler.y=0.
    for x,y in ((.019,-.048),(-.019,.048)):
        axis=Vector((x,y,0)).normalized()
        boss(k,'Witness shank',(x*.875,y*.875,-.034),.00343,.009,'turned',slide,axis,sides=14)
        boss(k,'Witness screw',(x*.997,y*.997,-.034),.006,.008,'tool',slide,axis,sides=6)
    # Two crimped lines run from the cylinder to tapped return ports.
    # The entire assembly rides the moving side of the pivot.
    for i,d in enumerate(SIDES):
        x=.024*d
        dest=.095+.036*d
        zo=-.995-.047*d
        for z,r,w,ma,n in ((-.492,.021,.013,'satin',24),(-.51,.021,.025,'tool',6),
                           (-.535,.016,.026,'satin',24),(-.551,.017,.006,'tool',24)):
            boss(k,'Ferrule' if ma=='satin' and w==.026 else 'Union',(x,-.001,z),r,w,ma,p,sides=n)
        pts=[(x,-.001,-.541),(x,-.001,-.58),(x+.016,-.015,-.65),
             (dest-.004,-.029-.007*d,-.754),
             (dest+.023,-.024,-.829),(dest+.024,-.016,zo+.055),
             (dest+.016,-.01,zo+.021),(dest,0,zo+.002),(dest,.034,zo)]
        lead=cord(k,'Flex lead',p,pts,.0123,'hose')
        hose_response(lead,d)
        k.box('Pressure return',(dest,.091,zo),(.064,.095,.071),m['web'],p,bevel=.008)
        boss(k,'Union lock',(dest,.044,zo),.024,.024,'satin',p,(0,1,0),sides=6)
        boss(k,'Ferrule',(dest,.019,zo),.016,.031,'tool',p,(0,1,0))
        for j in range(3):
            boss(k,'Crimp',(x,-.001,-.527-j*.006),.0164,.002,'tool',p,sides=20)

def reinforce_jaw(k):
    """Thick shoulder, with a foundry relief below the dressed top edge."""
    m=k.m
    core=k.part('Claw')[0]
    prof=[(5.136,3.414),(5.316,3.414),(5.355,3.432),(5.393,3.433),
        (5.459,3.388),(5.538,3.264),(6.239,1.928),(6.486,1.761),
        (6.626,1.755),(6.833,1.964),(6.792,2.293),(5.909,3.652),
        (5.848,3.715),(5.69,3.766),(5.268,3.766),(5.181,3.73),(5.135,3.651)]
    profile(k,core,prof,0,.405,'cast',.019)
    k.radii(core,.022,6)
    def pt(v):
        a,b=v
        return LOCK_LOC[0]+a*cos(LOCK_TILT)+b*sin(LOCK_TILT), LOCK_LOC[2]-a*sin(LOCK_TILT)+b*cos(LOCK_TILT)
    outer=[(-.31,.216),(-.116,.086),(-.088,-.243),(-.055,-1.465),
           (.265,-1.471),(.312,-.046),(.262,.089),(.169,.192),
           (-.137,.373),(-.221,.348)]
    inner=[(.039,-.04),(.021,-.081),(.022,-.199),(.053,-1.237),
           (.134,-1.232),(.172,-.184),(.17,-.092),(.148,-.041),(.118,-.015),(.067,-.019)]
    for d,ob,field in zip(SIDES,k.part('Jaw face'),k.part('Jaw fillet')):
        # Real reveal. Sides are slightly drafted toward the back.
        vv=[]
        for coords,y in ((outer,.19),(outer,.257),(inner,.257),(inner,.19)):
            vv.extend([(x,d*y,z) for x,z in map(pt,coords)])
        n=len(outer)
        ff=[]
        for i in (1,3):
            # Two planar, clean, concave n-gons instead of warped bridge
            # quads across the draft. This keeps bevels out of the heel.
            for islands in ((7,8,9,0,1,2,3),(3,4,5,6,7)):
                f=tuple(n+j for j in islands)+tuple(2*n+j for j in islands[::-1])
                if i==3:
                    f=tuple(j-n if j<2*n else j+n for j in reversed(f))
                ff.append(f if d<0 else tuple(reversed(f)))
        for i in (0,2):
            for j in range(n):
                a,b=i*n,((i+1)%4)*n
                j1=(j+1)%n
                f=(a+j,a+j1,b+j1,b+j)
                ff.append(f if d<0 else tuple(reversed(f)))
        ob.data=k._geo('Cast cheek',vv,ff,m['cast'],False)
        k.radii(ob,.012,4)
        profile(k,field,[pt((.10+1.25*(x-.10),-.60+1.031*(z+.60))) for x,z in inner],
                d*.207,.03,'web',.006)
    # Keep the shared bolt batches but give each fastener an actual fillet,
    # wrench angle and heat-dulled colour. No bright picket up the diagonal.
    a=bpy.data.objects['HOLD_Jaw bolts.Turned steel']
    b=bpy.data.objects['HOLD_Jaw bolts.Casting']
    a.data.materials[0]=m['tool']
    b.data.materials[0]=m['web']
    k.radii(a,.0018,3)
    k.radii(b,.0018,2)
    for j in range(len(a.data.vertices)//12):
        vs=list(a.data.vertices)[j*12:j*12+12]
        mid=sum((q.co for q in vs),Vector())/len(vs)
        th=k.rng.uniform(-.49,.49)
        for v in vs:
            q=v.co-mid
            v.co.x=mid.x+cos(th)*q.x-sin(th)*q.z
            v.co.z=mid.z+sin(th)*q.x+cos(th)*q.z
        if j%11<3:
            side=-1 if mid.y<0 else 1
            boss(k,'Claw seat',(mid.x,side*.257,mid.z),.029,.01,'web',k.jaw,(0,1,0),sides=32)
            q=k.empty('Claw bolt end',(mid.x,side*.279,mid.z),(-side*pi/2,0,0),k.jaw)
            # The centre stud is an older, darkened one. Keep the crown
            # from flashing as a row of three equal highlights.
            steel='tool' if j%11==1 else 'satin'
            boss(k,'Claw thread end',(0,0,.002),.012,.011,steel,q,sides=24)
            threads(k,q,.012,.0014,2,.00245,'turned')
            boss(k,'Claw pilot mark',(0,0,.00746),.0019,.00022,'tool',q,sides=12)

def machine_hole(k,parts,par,axis,pos,bore,height):
    """Bake the bores once. No hidden cutters in the delivered scene."""
    cutter=boss(k,'Temporary boring bar',pos,bore,height,'tool',par,axis,b=.0006,sides=64)
    cutter.modifiers.clear()
    for o in parts:
        b=o.modifiers.new('HOLD_boring','BOOLEAN')
        b.object=cutter
        b.operation='DIFFERENCE'
        b.solver='EXACT'
        b.use_self=True
    dg=bpy.context.evaluated_depsgraph_get()
    replacements=[]
    for o in parts:
        new=bpy.data.meshes.new_from_object(o.evaluated_get(dg),depsgraph=dg)
        if len(new.polygons):
            new.name=o.name+' precision bore'
            replacements.append((o,new))
        else: o.modifiers.remove(o.modifiers[-1])
    for o,new in replacements:
        o.modifiers.clear()
        o.data=new
    bpy.data.objects.remove(cutter,do_unlink=True)

def trunnion(k):
    """Split cast and running parts down to the actual bearing surfaces."""
    x,_,z=base.JAW_PIVOT
    z-=base.DECK_Z
    # Relief machined into the inside of the hood standards to clear the
    # rotating pressure unions at full stroke. Outside profile unchanged.
    for o in k.part('Hinge seat'):
        for v in o.data.vertices:
            if abs(v.co.y)<.425: v.co.y=.39*(-1 if v.co.y<0 else 1)
    spindle=k.part('Trunnion')[0]
    spun(k,'Trunnion',k.jaw,(x,0,z),[
        (.144,-.503,'satin'),(.149,-.498,'satin'),(.149,-.462,'satin'),
        (.181,-.461,'turned'),(.181,-.301,'tool'),(.221,-.299,'cast'),
        (.221,.299,'tool'),(.181,.301,'turned'),(.181,.461,'satin'),
        (.149,.462,'satin'),(.149,.498,'satin'),(.144,.503,'tool'),
        (0,.503,'tool'),(0,-.503,'tool')],n=80,rot=(pi/2,0,0),into=spindle)
    machine_hole(k,k.part('Casting cheek')+k.part('Inset'),k.deck,(0,1,0),(x,0,z),.196,1.0)
    for d,br,rc,hub in zip(SIDES,k.part('Bearing'),k.part('Race'),k.part('Hub')):
        rot=(-d*pi/2,0,0)
        spun(k,'Bearing',k.deck,(x,0,z),[
            (.34,.369,'web'),(.347,.378,'web'),(.347,.435,'cast'),
            (.342,.449,'web'),(.326,.458,'web'),(.256,.458,'tool'),
            (.252,.455,'tool'),(.238,.455,'satin'),(.235,.459,'blue'),
            (.216,.459,'blue'),(.216,.435,'tool'),(.193,.425,'tool'),
            (.193,.369,'tool')],88,rot,into=br)
        spun(k,'Race',k.deck,(x,0,z),[
            (.212,.428,'tool'),(.212,.462,'satin'),(.222,.464,'satin'),
            (.222,.478,'turned'),(.217,.483,'satin'),(.186,.483,'blue'),
            (.18,.478,'blue'),(.18,.468,'tool'),(.183,.465,'turned'),
            (.183,.428,'turned')],80,rot,into=rc)
        hub.location.y=d*.506
        k.radii(hub,.009)
        # Dark relieved keyway, surviving grease line on the static race.
        for r in (.245,.322):
            cord(k,'Race gutter',k.deck,[(x+r*cos(tau*i/64),d*(.455 if r<.25 else .458),z+r*sin(tau*i/64))
                            for i in range(64)],.0014,'grease',False,True)

def ram_bore(k):
    # Avoid capping the moving chromed rod with coincident circular faces.
    p=bpy.data.objects['HOLD_Claw lock carrier']
    for o in list(p.children):
        if o.name.startswith(('HOLD_Gland','HOLD_Claw cylinder')):
            if o.location.z<-.441:continue
            h=max(v.co.z for v in o.data.vertices)
            r=max(v.co.x for v in o.data.vertices)
            mat=o.active_material.name[5:]
            b=min(h*.34,.0029)
            if o.name=='HOLD_Claw cylinder':b=.004
            spun(k,'Bored gland',p,tuple(o.location),[
                (r-b,-h,mat),(r,-h+b,mat),(r,h-b,mat),(r-b,h,mat),
                (.02695,h,'tool'),(.02645,h-b*.25,'tool'),(.02645,-h,'tool')],
                n=48,into=o)

def recessed_socket(k,p,pos,rot,r,mat='satin',name='Socket'):
    """An Allen recess. The floor sits *below* the light-catching rim."""
    seat=k.empty(name+' index',pos,rot,p)
    def allen(i,a,R,h):
        return (R*.866025/cos((a+pi/6)%(pi/3)-pi/6),h) if i in (6,7,8) else (R,h)
    sec=[(r*.956,-r*.39,mat),(r,-r*.31,mat),(r,-r*.05,mat),
         (r*.95,-r*.01,'turned'),(r*.906,0,mat),(r*.67,0,mat),
         (r*.602,0,'blue'),(r*.532,-r*.072,'tool'),(r*.532,-r*.303,'seal'),
         (0,-r*.303,'tool'),(0,-r*.39,'tool')]
    spun(k,name,seat,(0,0,0),sec,36,(0,0,k.rng.random()),warp=allen)
    return seat

def drill_pass(k,tab,tools):
    """Freeze the solid cut after creating all edge fillets."""
    for o in tools:
        b=tab.modifiers.new('HOLD_drain','BOOLEAN')
        b.object=o
        b.operation='DIFFERENCE'
        b.solver='EXACT'
    dg=bpy.context.evaluated_depsgraph_get()
    new=bpy.data.meshes.new_from_object(tab.evaluated_get(dg),depsgraph=dg)
    new.name=tab.name+' machined'
    tab.modifiers.clear()
    tab.data=new
    for o in tools:
        bpy.data.objects.remove(o,do_unlink=True)

def table(k):
    tab=k.part('Die table')[0]
    tab.data.materials[0]=k.m['web']
    p=k.deck
    # Radial dribble cuts and sockets for anvil fixing heads.
    tools=[]
    for d in SIDES:
        tools.append(boss(k,'Slot tool',(5.43,d*PY,TABLE+.002),.009,.219,'tool',p,(1,0,0),sides=28))
        for x,y in ((5.446,.281),(5.151,.305)):
            tools.append(boss(k,'Sink',(x,d*y,TABLE+.003),.032,.024,'tool',p,sides=40))
    drill_pass(k,tab,tools)
    k.radii(tab,.00065,2)
    for d in SIDES:
        x0=PX+.111
        points=[(x0+.0127*j,d*PY+.0011*k.rng.uniform(-1,1),TABLE-.007) for j in range(16)]
        cord(k,'Drain witness',p,points,.0013,'grease')
        for x,y in ((5.446,.281),(5.151,.305)):
            boss(k,'Anvil bolt core',(x,d*y,TABLE-.013),.0125,.016,'tool',p)
            washer(k,p,(x,d*y,TABLE-.009),.029,.0037,'tool',name='Table retainer')
            recessed_socket(k,p,(x,d*y,TABLE+.0029),(0,0,0),.023,'satin','Table Allen')
        # Lamp-black deposits in a wheel spanner mark. Two broken
        # crescents per die where grease extruded at tightening.
        for i,(r,z,a0,a1) in enumerate(((.116,-DIE_HEIGHT,-2.68,-.14),(.093,-.1148,-1.72,.69))):
            a0+=k.rng.uniform(-.4,.4)
            a1+=k.rng.uniform(-.31,.29)
            path=[]
            for j in range(40):
                a=a0+(a1-a0)*j/39
                rad=r+k.rng.uniform(-.0008,.0015)
                path.append((PX+rad*cos(a),d*PY+rad*sin(a),Z+z-.0002))
            c=cord(k,'Grease squeeze',p,path,.0023 if i else .0038,'grease',False)
            for u,pt in enumerate(c.data.splines[0].points):
                pt.radius=k.rng.uniform(.58,1.26)*sin(pi*u/39)**.5
    die_spanner_ports(k)
    # Rounded ledge, squeezed sealing gasket and two accessible end screws.
    k.box('Anvil shim',(5.301,0,TABLE-.076),(.407,.681,.0041),k.m['tool'],p,bevel=.0012)
    for x in (5.128,5.469):
        recessed_socket(k,p,(x,-.357,TABLE-.04),(pi/2,0,0),.012,'tool','Grub screw')
    for name,mat in (('Anvil','cast'),('Casting cheek','cast'),('Load path','web'),
                     ('Reinforcement','cast'),('Pressure box','cast'),('Hatch','web')):
        for o in k.part(name):
            o.data.materials[0]=k.m[mat]
    for o in k.part('Pressure pipe'):
        o.data.materials[0]=k.m['satin']

# One-off handling marks. The press side of each dab is projected against
# the actual beveled parts, breaking at shoulders rather than bridging air.
class Touch:
    def __init__(self,k,parent,parts):
        from mathutils.bvhtree import BVHTree
        dg=bpy.context.evaluated_depsgraph_get()
        self.k=k
        self.parent=parent
        self.rng=random.Random(SEED+74)
        self.tools=[]
        for ob in parts:
            e=ob.evaluated_get(dg)
            trans=parent.matrix_world.inverted()@e.matrix_world
            vv=[trans@v.co for v in e.data.vertices]
            ff=[tuple(f.vertices) for f in e.data.polygons]
            self.tools.append(BVHTree.FromPolygons(vv,ff))
    def hit(self,x,z):
        best=None
        for t in self.tools:
            a,n,i,r=t.ray_cast((x,-1,z),(0,1,0),1)
            if a is None or abs(n.y)<.31: continue
            if best is None or a.y<best.y:best=a
        return best
    def draw(self,name,start,end,width,mat,pressure=.00032,rough=.23,num=25,rows=5):
        rnd=self.rng
        A,B=Vector(start),Vector(end)
        V=(B-A).normalized()
        W=Vector((-V.y,V.x))
        vert,faces,grid=[],[],{}
        kick=0.
        for j in range(num):
            t=j/(num-1)
            kick=kick*.7+rnd.uniform(-.073,.073)
            w=width*(.12+.88*sin(t*pi)**.29)*(.91+rnd.uniform(-rough,rough))
            mid=A.lerp(B,t)+W*kick*width
            for i in range(rows):
                xy=mid+W*(i/(rows-1)-.5)*w
                pt=self.hit(*xy)
                if pt is None:continue
                pt.y-=pressure*(.75+.25*sin(i*pi/(rows-1)))+rnd.random()*.000048
                grid[j,i]=len(vert)
                vert.append(pt)
                if i==0 or j==0:continue
                if rnd.random()<rough*.3 and i in (1,rows-1):continue
                quad=(grid.get((j-1,i-1)),grid.get((j,i-1)),grid[j,i],grid.get((j-1,i)))
                if None in quad:continue
                ys=[vert[u].y for u in quad]
                if max(ys)-min(ys)>.005:continue
                faces.append(quad)
        if faces:
            return self.k.mesh(name,vert,faces,self.k.m[mat],self.parent,smooth=True)

def wear(k):
    different=next(o for o in k.part('Shoe stud') if o.parent.location.x>5.2 and o.parent.location.y<0)
    sides=[o for o in different.parent.children if o.type=='MESH']
    side=Touch(k,k.shoe,sides+k.part('Shoe flange')[:1])
    side.draw('Witness torque stripe',(5.305,5.278),(5.336,5.312),.00594,'witness')
    side.draw('Witness cross dab',(5.333,5.301),(5.319,5.307),.00433,'witness',.00049)
    # Three shallow foundry pits in a small cluster alongside the rib.
    cheek=k.part('Jaw face')[0]
    tools=[]
    for i,(x,z,r) in enumerate(PITS):
        pit=k.ball('Pore tool',(x,-.257-r*.32,z),r,k.m['cast'],k.jaw,
               scale=(.79+.16*i,.85,1.),n=12)
        for v in pit.data.vertices: v.co*=k.rng.uniform(.8,1.12)
        tools.append(pit)
    # Apply the already rounded edge first. No live Boolean at render.
    drill_pass(k,cheek,tools)
    tools=[cheek,k.part('Claw')[0],k.part('Toe knuckle')[0],k.part('Toe pin')[0],k.part('Hex')[0]]
    edge=Touch(k,k.jaw,tools)
    edge.draw('Bearing witness',(5.227,3.611),(5.196,3.650),.008,'witness')
    edge.draw('Bearing cross',(5.196,3.632),(5.214,3.648),.005,'witness',.00055)
    for i,(a,b,w) in enumerate(CHIPS):
        v=Vector(a).lerp(Vector(b),.73)
        edge.draw('Chipped edge',a,b,w*.84,'primer',.00026,.52,19)
        edge.draw('Peel',Vector(a).lerp(Vector(b),.14),v,w*.29,'tool',.00046,.42,15,3)
    # Three bites left by a hook spanner near the machined collar flats.
    c=Touch(k,k.deck,k.part('Draw die')[:1])
    for i in range(3):
        x=PX-.029+i*.0035
        z=Z-.143+.0041*i
        c.draw('Wrench mark',(x,z),(x+(.006,.004,.0073)[i],z+(.0039,.0043,.0051)[i]),
                (.0015,.0022,.00136)[i],'lap' if i!=1 else 'tool',.00018,.27,10,3)
    # A small impact along the hardened leading edge.
    scuff=Touch(k,k.deck,[k.part('Die table')[0]])
    scuff.draw('Anvil edge knock',(5.21,TABLE-.006),(5.243,TABLE-.004),.0045,
            'tool',.00025,.4,18,4)

def inspection_patch(k):
    """Small burnish from feeling the set of the lock. Local to this cheek."""
    o=k.part('Jaw face')[0]
    mat=k.m['cast'].copy()
    mat.name='HOLD_Thumb burnish'
    o.data.materials[0]=mat
    nt=mat.node_tree
    nd=nt.nodes
    bs=nd['Principled BSDF']
    link=nt.links.new
    def node(typ,x,y):
        v=nd.new('ShaderNode'+typ)
        v.location=(x,y)
        return v
    ob=next(n for n in nd if n.type=='TEX_COORD')
    origin=node('VectorMath',-1266,1129)
    origin.operation='SUBTRACT'
    link(ob.outputs['Object'],origin.inputs[0])
    origin.inputs[1].default_value=(5.609,-.257,3.595)
    mult=node('VectorMath',-1010,1129)
    mult.operation='MULTIPLY'
    mult.inputs[1].default_value=(10.,45.,21.)
    link(origin.outputs[0],mult.inputs[0])
    distance=node('VectorMath',-802,1150)
    distance.operation='LENGTH'
    link(mult.outputs[0],distance.inputs[0])
    noisy=node('TexNoise',-866,1444)
    noisy.inputs['Scale'].default_value=6.
    link(mult.outputs[0],noisy.inputs[0])
    add=node('Math',-599,1170)
    add.operation='ADD'
    link(noisy.outputs[0],add.inputs[0])
    link(distance.outputs[1],add.inputs[1])
    mask=node('MapRange',-395,1246)
    for i,v in enumerate((.70,1.61,.42,0.),1):mask.inputs[i].default_value=v
    link(add.outputs[0],mask.inputs[0])
    for j,(socket,clr) in enumerate((('Roughness',(.32,.32,.32,1)),('Base Color',s._rgba('676865')))):
        effect=node('MixRGB',-145,1100+j*218)
        link(mask.outputs[0],effect.inputs[0])
        link(bs.inputs[socket].links[0].from_socket,effect.inputs[1])
        effect.inputs[2].default_value=clr
        link(effect.outputs[0],bs.inputs[socket])
    bump=bs.inputs['Normal'].links[0].from_node
    scale=node('Math',-98,891)
    scale.operation='MULTIPLY_ADD'
    link(mask.outputs[0],scale.inputs[0])
    scale.inputs[1].default_value=-.53
    scale.inputs[2].default_value=.74
    link(scale.outputs[0],bump.inputs['Strength'])

def hood(k):
    """Hood 1 never tips closed. Only the worn outside catches the long lens."""
    x,y,z=base.HOOD_PIVOT
    z-=base.DECK_Z
    p=k.part('Heat hood')[0].parent
    assert p.parent==base.ML['Cover1']
    def arc(a,r=1.698,dy=0.):
        return Vector((x+r*sin(radians(a)),dy,z+r*cos(radians(a))))
    m=k.m
    for typ in ('Heat hood','Shield cheek'):
        for o in k.part(typ):o.data.materials[0]=m['hood']
    # Retaining quadrants, broken dark seam behind the rolled edges.
    steel=s._Steel(k,p)
    for d in SIDES:
        y=.639*d
        c=[arc(36+2*j,1.698,y) for j in range(40)]
        cord(k,'Shield return',p,c,.015,'satin')
        for i in range(N_HOOD_KEEPERS):
            a=40.6+8.42*i
            steel.member(arc(a,1.686,y),arc(a,1.724,y),.047,m['web'],sides=6)
        w=Vector((x,d*.768,z))
        boss(k,'Hood spindle',w,.049,.049,'tool',p,(0,d,0),b=.004,sides=28)
        boss(k,'Hood lock',w+Vector((0,d*.03,0)),.038,.036,'satin',p,(0,d,0),b=.003,sides=6)
        # Inspection cover at the pin boss on the outside of the hood.
        q=k.empty('Hood hinge seat',(x,.682*d,z),(-d*pi/2,0,0),p)
        washer(k,q,(0,0,-.018),.194,.029,'tool',name='Hinge dust seal')
        for j in range(N_HINGE_SCREWS):
            a=tau*(j+.5)/N_HINGE_SCREWS
            a0=Vector((x+.166*cos(a),.691*d,z+.166*sin(a)))
            steel.member(a0,a0+Vector((0,d*.019,0)),.031,m['satin'],sides=6)
    for a in (37,94,113):
        # Overlapping curved panels. The bottom joint faces down.
        k.box('Hood hem',arc(a,1.693),(.014,1.287,.04),m['satin'],p,
              (0,radians(a-90),0),bevel=.003)
    steel.flush('Shield keeper screws')

def hose_response(ob,side):
    """Inertia of a short crimped pressure hose during a 77 degree throw.
    Integrate one damped bending mode across the free length, sampled at
    100 Hz for exposure. Both crimped ends are held in the moving frame.
    Inferred stiffness and damping. No dynamics are left live.
    """
    if base.SID!='S6':return
    points=[Vector(v.co[:3]) for v in ob.data.splines[0].points]
    distances=[0.]
    for a,b in zip(points,points[1:]):distances.append(distances[-1]+(b-a).length)
    # A mode close to the normal to the run. Weight by free arc length.
    tangent=(points[-1]-points[0]).normalized()
    n=Vector((-tangent.z,-.14,tangent.x)).normalized()
    ob.shape_key_add(name='HOLD_Clamped',from_mix=False)
    mode=ob.shape_key_add(name='HOLD_Bow',from_mix=False)
    ob.data.shape_keys.name='HOLD_Hose response'
    mode.slider_min=-1.
    for i,dist in enumerate(distances):
        u=max(0,min(1,(dist-.029)/(distances[-1]-.065)))
        mode.data[i].co=points[i]+.028*n*(16*u*u*(1-u)*(1-u))
    t0,t1=s.ML_TIE_T
    length=t1-t0
    # Resolve local inertial load along the free span's normal.
    v=points[len(points)//2]
    relx=LOCK_LOC[0]-J[0]
    relz=LOCK_LOC[2]+base.DECK_Z-J[2]
    rx=v.x+relx*cos(LOCK_TILT)-relz*sin(LOCK_TILT)
    rz=v.z+relz*cos(LOCK_TILT)+relx*sin(LOCK_TILT)
    w=tau*(19.85-.46*side)
    x,velocity=0.,0.
    dt=.0005
    for j in range(1101):
        t=j*dt
        if j%20==0:
            mode.value=x/.028
            mode.keyframe_insert('value',frame=base.frame_at(t0+t))
        u=min(1.,(t+dt*.5)/length)
        rate=radians(77)*6*u*(1-u)/length
        accel=radians(77)*6*(1.-2*u)/(length*length) if u<1 else 0.
        load=(n.x*(rate*rate*rx-accel*rz)+n.z*(rate*rate*rz+accel*rx))
        velocity+=dt*(load-w*w*x-.45*w*velocity)
        x+=dt*velocity
    mode.value=0.

def hose_skin(mat):
    """Imprint of the reinforcement below the rubber wrap. The bevel's
    intrinsic UV travels with the strained line. U is equal arc steps, V
    is a turn. Both lays close on the seam, without a texture in space.
    """
    nt=mat.node_tree
    nd=nt.nodes
    link=nt.links.new
    bs=nd['Principled BSDF']
    for n in list(nd):
        if n.type not in ('BSDF_PRINCIPLED','OUTPUT_MATERIAL'):nd.remove(n)
    def node(typ,x,y):
        q=nd.new('ShaderNode'+typ)
        q.location=(x,y)
        return q
    def feed(a,b):
        if hasattr(a,'node'):link(a,b)
        else:b.default_value=a
    def op(mode,x,y,*args):
        q=node('Math',x,y)
        q.operation=mode
        for a,b in zip(args,q.inputs):feed(a,b)
        return q.outputs[0]
    origin=node('TexCoord',-1780,182)
    phase=node('ObjectInfo',-1780,-132)
    delta=node('CombineXYZ',-1550,-173)
    link(phase.outputs['Random'],delta.inputs[0])
    uv0=node('VectorMath',-1460,122)
    uv0.operation='ADD'
    link(origin.outputs['UV'],uv0.inputs[0])
    link(delta.outputs[0],uv0.inputs[1])
    uv=uv0.outputs[0]
    def sample(scale,y):
        p=node('VectorMath',-1260,y)
        p.operation='MULTIPLY'
        link(uv,p.inputs[0])
        p.inputs[1].default_value=(6.65,1,1)
        tex=node('TexNoise',-1025,y)
        tex.inputs['Scale'].default_value=scale
        tex.inputs['Roughness'].default_value=.69
        tex.inputs['Detail'].default_value=3.
        link(p.outputs[0],tex.inputs['Vector'])
        return tex.outputs[0]
    rub=sample(4.,665)
    pore=sample(47.,-622)
    lays=[]
    for d in SIDES:
        y=180*d
        dot=node('VectorMath',-1260,y)
        dot.operation='DOT_PRODUCT'
        dot.inputs[1].default_value=(72*tau,12*d*tau,0.)
        link(uv,dot.inputs[0])
        lays.append(op('SINE',-992,y,dot.outputs['Value']))
    cross=op('MAXIMUM',-710,0,*lays)
    depth=op('MULTIPLY_ADD',-432,0,cross,.575,pore)
    b=node('Bump',-204,-108)
    b.inputs['Distance'].default_value=.000565
    b.inputs['Strength'].default_value=.72
    link(depth,b.inputs['Height'])
    link(b.outputs[0],bs.inputs['Normal'])
    tint=node('MixRGB',-436,589)
    tint.inputs[1].default_value=s._rgba('121215')
    tint.inputs[2].default_value=s._rgba('403B35')
    link(rub,tint.inputs[0])
    link(tint.outputs[0],bs.inputs['Base Color'])
    link(op('MULTIPLY_ADD',-225,243,rub,.44,.29),bs.inputs['Roughness'])
    bs.location=(119,345)
    nd['Material Output'].location=(395,345)

def even_spacing(points,N):
    length=[0.]
    for a,b in zip(points,points[1:]):length.append(length[-1]+(b-a).length)
    result=[]
    j=1
    for i in range(N+1):
        d=length[-1]*i/N
        while j<len(points)-1 and length[j]<d:j+=1
        result.append(points[j-1].lerp(points[j],(d-length[j-1])/(length[j]-length[j-1])))
    return result

def die_spanner_ports(k):
    """Short blind holes for the pin spanner. Each pilot sits down
    inside the machined flat, with a thin burnished ring at the mouth.
    """
    for d,die in zip(SIDES,k.part('Draw die')):
        cutters=[]
        for slot in PORT_INDEX:
            a=slot*pi/4+die.rotation_euler.z
            axis=Vector((cos(a),sin(a),0))
            at=Vector((PX,d*PY,Z-.139))+axis*.109
            bit=boss(k,'Spanner drill',at-.0042*axis,.00935,.018,'tool',k.deck,axis,b=.00055,sides=30)
            cutters.append(bit)
            # One-piece turned insert. Stop short of the drill bottom.
            sec=[(.00948,-.01175,'tool'),(.00948,-.00028,'tool'),
                 (.01140,.00004,'tool'),(.01136,.00044,'turned'),
                 (.01025,.00085,'satin'),(.00912,.00085,'turned'),
                 (.00795,-.00060,'blue'),(.00795,-.00935,'tool'),
                 (.00712,-.01010,'seal'),(0,-.01045,'seal'),(0,-.01175,'tool')]
            spun(k,'Collar port',k.deck,at,sec,n=28,rot=axis.to_track_quat('Z','Y').to_euler())
        drill_pass(k,die,cutters)

# Late close work. All masks in the local metal's metre coordinates.  The
# same tooling moves with the part, even while the pin stock is being sized.
class Surface:
    def __init__(self,mat):
        self.nt=mat.node_tree
        self.link=self.nt.links.new
        self.bs=self.nt.nodes['Principled BSDF']
        self.xyz=next(n for n in self.nt.nodes if n.type=='TEX_COORD').outputs['Object']
        self.random=next(n for n in self.nt.nodes if n.type=='OBJECT_INFO').outputs['Random']
        self.step=0
        self.mix=0
    def add(self,kind,*args,op=None):
        n=self.nt.nodes.new('ShaderNode'+kind)
        n.location=(-2160+218*(self.step%8),-1060-365*(self.step//8))
        self.step+=1
        if op:n.operation=op
        for i,v in enumerate(args):
            if hasattr(v,'node'):self.link(v,n.inputs[i])
            elif v is not None:n.inputs[i].default_value=v
        return n
    def m(self,op,*args):
        return self.add('Math',*args,op=op).outputs[0]
    def v(self,op,*args):
        return self.add('VectorMath',*args,op=op).outputs[0]
    def ramp(self,v,a,b,c=0.,d=1.):
        return self.add('MapRange',v,a,b,c,d).outputs[0]
    def noise(self,scale,detail=2.,xyz=None):
        uv=self.v('MULTIPLY',xyz if xyz is not None else self.xyz,scale)
        n=self.add('TexNoise',self.v('ADD',uv,self.m('MULTIPLY',self.random,23.4)))
        n.inputs['Scale'].default_value=1.
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.61
        return n.outputs[0]
    def coat(self,mask,col,rough,metal=None):
        for label,val in [('Base Color',col),('Roughness',rough),('Metallic',metal)]:
            if val is None:continue
            inp=self.bs.inputs[label]
            if isinstance(val,str):val=s._rgba(val)
            if isinstance(val,float):val=(val,val,val,1.)
            old=inp.links[0].from_socket if inp.is_linked else inp.default_value
            if isinstance(old,float):old=(old,old,old,1.)
            n=self.add('MixRGB',mask,old,val)
            n.location=(185+218*(self.mix//3),770-(self.mix%3)*314)
            self.link(n.outputs[0],inp)
            self.mix+=1
        x=625+218*(self.mix//3)
        self.bs.location=(x,325)
        self.nt.nodes['Material Output'].location=(x+320,325)

def cold_draw(k):
    # The quenched tip and fine axial galling come out of the die together.
    # A clean streak, then a ridged, darker edge. Let hot light do the work.
    u=Surface(k.m['pin'])
    z=u.add('SeparateXYZ',u.xyz).outputs[2]
    axial=u.noise((288.,288.,9.),1.4)
    fine=u.noise((459.,459.,6.),1.2)
    dragged=u.m('MULTIPLY_ADD',axial,.019,z)
    u.coat(u.ramp(dragged,-.103,-.119,0.,.76),'876642',.254)
    u.coat(u.ramp(dragged,-.116,-.126,0.,.91),'354660',.226)
    u.coat(u.ramp(axial,.51,.679,0.,.92),'DDD9C9',.127)
    u.coat(u.ramp(fine,.36,.244,0.,.83),'4B3E33',.351)
    # The shipping grease just outside the mandrel holder.
    u.coat(u.ramp(dragged,.001,.011,0.,.81),'493628',.20)
    for name in ('black oxide','draw bronze','die seat'):
        u=Surface(k.m[name])
        # Turning scars under the last uneven wipe of anti-seize.
        turning=u.noise((13.,13.,435.),1.6)
        blot=u.noise((37.,41.,48.),3.8)
        u.coat(u.ramp(turning,.57,.78,0.,.52),'C2BCAD',.176)
        u.coat(u.ramp(blot,.50,.697,0.,.73),'372B23',.258)
        if name=='die seat':
            z=u.add('SeparateXYZ',u.xyz).outputs[2]
            ends=u.m('MULTIPLY_ADD',blot,.012,z)
            u.coat(u.ramp(ends,-.056,-.04,0.,.78),'252D39',.285)
            u.coat(u.ramp(ends,-.079,-.095,0.,.82),'3C2E26',.235)

def die_sleeves(k):
    """The replaceable steel cap catches a thin line on its broken
    chamfer. The pressure annulus and throat remain concentric and true."""
    for d,die in zip(SIDES,k.part('Draw die')):
        # Score behind the heavily used upper shoulder. Keep the far
        # replacement's ring narrow. The sacrificial ring is a push fit.
        origin=(PX,d*PY,Z)
        if d<0:
            shoulder=[(.0937,-.0366,'black oxide'),(.0943,-.0359,'black oxide'),
                (.0944,-.034,'turned'),(.0941,-.0336,'black oxide'),
                (.0941,-.026,'draw bronze'),(.0944,-.0253,'black oxide'),
                (.0944,-.0229,'satin'),(.093,-.021,'tool'),(.092,-.021,'tool'),(.092,-.0364,'tool')]
        else:
            shoulder=[(.093,-.033,'turned'),(.0938,-.0323,'turned'),
                (.0938,-.0305,'blue'),(.0933,-.0299,'tool'),
                (.0933,-.025,'lap'),(.09365,-.0246,'lap'),
                (.09365,-.0237,'tool'),(.092,-.022,'tool'),(.092,-.032,'tool')]
        spun(k,'Bushing lip',k.deck,origin,shoulder,88)
        # A faint line from an earlier set of the quill.
        for j in range(2 if d<0 else 1):
            z=(-.089 if d<0 else -.055)+j*.00274
            spun(k,'Lathe runout',k.deck,origin,[
               (.09375,z-.0008,'tool'),(.09414,z-.00048,'turned'),
               (.09414,z+.00055,'black oxide'),(.09375,z+.001,'tool')],80)

def bed_finish(k):
    """Runoff is dark at the two drain mouths and under the two end screws.
    A streak returns for a few inches on the underside of the rolled edge.
    The rest of the face is dry scale, milled along its long direction."""
    plate=k.part('Die table')[0]
    scale=k.m['web'].copy()
    scale.name='HOLD_Planed scale'
    plate.data.materials[0]=scale
    u=Surface(scale)
    x,y,z=u.add('SeparateXYZ',u.xyz).outputs
    wet=u.noise((33.,33.,14.),4.)
    mill=u.noise((13.,20.,342.),2.)
    u.coat(u.ramp(mill,.40,.70,0.,.23),'666B6E',.329,.78)
    # Filthy graphite oozing out from the two drain cuts. Avoid a broad
    # specular sheen across the whole table.
    across=u.m('ABSOLUTE',u.m('SUBTRACT',u.m('ABSOLUTE',y),PY))
    edge=u.m('MAXIMUM',across,u.m('SUBTRACT',.029,x))
    screw=u.m('MINIMUM',u.m('ABSOLUTE',u.m('ADD',x,.175)),
                               u.m('ABSOLUTE',u.m('SUBTRACT',x,.166)))
    front=u.m('MAXIMUM',u.m('ADD',y,.336),u.m('MAXIMUM',z,screw))
    a=u.m('MULTIPLY_ADD',wet,.046,u.m('MINIMUM',front,edge))
    u.coat(u.ramp(a,.053,.023,0.,.86),'211A17',.197,.35)
    # Pounded arris. Chips follow the cut edge and break at the sockets.
    dist=u.m('MINIMUM',u.m('SUBTRACT',.355,u.m('ABSOLUTE',y)),
                        u.m('SUBTRACT',.2185,u.m('ABSOLUTE',x)))
    depth=u.m('MAXIMUM',dist,u.m('SUBTRACT',.0375,u.m('ABSOLUTE',z)))
    grind=u.m('MULTIPLY_ADD',u.noise((66.,77.,94.),3.),.038,depth)
    u.coat(u.ramp(grind,.022,.014,0.,.97),'AC9781',.293,.83)

def keeper_keys(k):
    # Asymmetric lock tabs on the machined flats. Each stud goes into the
    # bed, leaving four clear spanner holes. Ends folded over the flats.
    for d,angle,r in ((-1,-pi/2,.157),(1,radians(-26),.168)):
        q=k.empty('Collar keeper seat',(PX,d*PY,TABLE),(0,0,angle),k.deck)
        profile=[(.109,.034),(.109,.013),(.1111,.007),(.114,.003),
                 (.12,.0001),(r+.018,0),(r+.018,.0044),(.121,.0044),
                 (.117,.006),(.1135,.012),(.1135,.033)]
        o=s._ml_plate(k,q,'Folded keeper',profile,0,.032 if d<0 else .038,k.m['tool'],b=.0016)
        k.radii(o,.0013,3)
        # Tapped shoulder and short service bolt. A low crown on the blind
        # end gives a glint, even looking nearly edge-on at the bed.
        washer(k,q,(r,0,.0042),.0141,.0028,'blue',n=26)
        nut(k,q,(r,0,.0069),.0127,.0102,'satin' if d<0 else 'tool',.17*d,high=False)
        boss(k,'Keeper stud',(r,0,.0154),.0066,.0088,'turned',q,sides=20)
        boss(k,'Stud dimple',(r,0,.01985),.0017,.00024,'tool',q,sides=12)
        # Witness of the hook wrench across one side of a lock.
        cord(k,'Set dab',q,[(.114,-.007*d,.031),(.1138,-.009*d,.022),
                        (.1141,-.009*d,.012),(.118,-.011*d,.0063)],.00157,'witness')

def bed_details(k):
    p=k.deck
    m=k.m
    # Projecting split shim packs. They sit in a milled step in the top of
    # the casting and end a few mm proud of the end face, at the near edge.
    # They do not lift the load plane.
    for i,(yc,depth) in enumerate(((-.284,.151),(-.099,.20),(.176,.338))):
        k.box('Ground pack',(5.313+i*.001,yc,TABLE-.076),(.413,depth,.0045),
              m['tool'],p,bevel=.00055)
        k.box('Shim folio',(5.311+i*.001,yc+.0011,TABLE-.0746),(.417,depth,.00151),
              m['satin'] if i!=1 else m['draw bronze'],p,bevel=.0004)
    for x in (5.128,5.469):
        # Seated countersinks around the grub screws. Deeper black where
        # the oil has picked up the dust left by a socket driver.
        spun(k,'End screw seat',p,(x,-.355,TABLE-.04),
              [(.0185,-.001,'tool'),(.0181,.00013,'black oxide'),
               (.0169,.00049,'tool'),(.0154,.00052,'turned'),
               (.0142,.00084,'grease'),(.0118,.00032,'grease'),(.0118,-.001,'grease')],
              32,(pi/2,0,0))
    keeper_keys(k)
    bed_finish(k)
    # Grease climbing into the base fillet around the die and a low tide
    # flowing out into the drain. Keep its rim well below the die land.
    rng=random.Random(50612)
    for d in SIDES:
        base_xy=(PX,d*PY,TABLE)
        for j,(a0,a1) in enumerate(((-2.18,-1.735),(-1.37,-.17),(-.16,.32))):
            if d>0 and j==0: continue
            if d>0 and j==1:a1=-.62
            # Ragged outer film, fuller where the seal has been disturbed.
            vv,ff=[],[]
            n=38
            b=0.
            for i in range(n):
                t=i/(n-1)
                a=a0+(a1-a0)*t
                b=b*.77+rng.uniform(-.27,.27)
                f=(.94+b)*sin(pi*t)**.48
                r=.1105
                for dr,h in ((-.004,-.0015),(-.001,.0053),(.003,.0021),
                             (.008,.0012),(.014,.0007),(.028,.00038),(.033,-.00055)):
                    rr=r+dr*f
                    vv.append((rr*cos(a),rr*sin(a),h*f-.00005+rng.uniform(-.00017,.00017)*f))
                if i:
                    for b0 in range(6):
                        z=7*i+b0
                        ff.append((z-7,z-6,z+1,z))
            film=k.mesh('Collar weep',vv,ff,m['grease'],p,smooth=True)
            film.location=base_xy
        # Work down the front of the drain outlet. Water has already left
        # the appliance. Only the viscous dark residue still clings there.
        for j in range(2 if d<0 else 1):
            y=d*PY+.0046*j
            c=cord(k,'Graphite at weir',p,
                 [(5.487,y,TABLE-.006),(5.514,y,TABLE-.0052),
                  (5.5216,y,TABLE-.0086),(5.52172,y-.001,TABLE-.0141),
                  (5.52159,y+.0002,TABLE-.026-j*.012)],.00235,'grease')
            for a,pt in enumerate(c.data.splines[0].points):
                pt.radius=(1.-a*.025)*rng.uniform(.69,1.17)
    # Congealed deposits and flecks of dark scale in two clusters. No loose
    # fasteners or tools on the pad. Slip debris stays outside the die path.
    for i in range(28):
        if i<12:
            x,y=5.379+rng.uniform(-.036,.058),-.172+rng.uniform(-.045,.005)
        elif i<21:
            x,y=5.255+rng.uniform(-.004,.054),-.312+rng.uniform(-.026,.026)
        else:
            x,y=5.398+rng.uniform(.006,.091),.103+rng.uniform(-.038,.031)
        r=rng.uniform(.00105,.0043)
        scale=(rng.uniform(.98,2.3),rng.uniform(.62,1.),rng.uniform(.29,.89))
        dot=k.ball('Oil grit',(x,y,TABLE),r,m['grease' if i%4 else 'web'],p,scale,n=8)
        dot.rotation_euler.z=rng.uniform(-.6,.58)
    sprung_scale(k)

def sprung_scale(k):
    """Loose flakes of mill scale, nothing entering the working joint.
    First a low hop as the load falls off the casting, then the draft
    takes them over the east corner of the table. Bake the short paths."""
    rng=random.Random(222)
    for j in range(15):
        x=rng.uniform(5.34,5.488)
        y=rng.uniform(-.331,-.296) if j%3 else rng.uniform(-.10,-.04)
        if abs(x-5.446)<.046 and y<-.25: x-=.077
        r=rng.uniform(.0022,.0069)
        a=rng.uniform(0,tau)
        w=rng.uniform(.23,.81)
        ring=[(r*cos(a+i*1.0472)*rng.uniform(.61,1.17),
               w*r*sin(a+i*1.0472)*rng.uniform(.82,1.21)) for i in range(6)]
        vv=[(dx,dy,h+rng.uniform(-.00019,.00021)) for h in (-.00025,.00052) for dx,dy in ring]
        ff=[tuple(range(5,-1,-1)),tuple(range(6,12))]
        ff.extend((i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6))
        flake=k.mesh('Shaken scale',vv,ff,k.m[rng.choice(('web','tool','primer','satin','cast'))],k.deck)
        flake.location=(x,y,TABLE+.00026)
        if base.SID!='S6': continue
        delay=rng.uniform(.001,.069) if j<9 else rng.uniform(.103,.242)
        u,v=rng.uniform(.29,1.5),rng.uniform(-1.34,-.13)
        vz=rng.uniform(.86,2.)
        omega=[rng.uniform(-37.,41.) for q in range(3)]
        t0=base.RELEASE+delay
        # Corner is in the blast stream. Lateral drag accelerates loose
        # scale, gravity acts until the chip leaves the field.
        for i in range(50):
            t=.01*i
            flake.location=(x+u*t+6.8*t*t,y+v*t-4.1*t*t,TABLE+.00026+vz*t-3.4*t*t)
            flake.rotation_euler=tuple(q*t for q in omega)
            for path in ('location','rotation_euler'):
                flake.keyframe_insert(path,frame=base.frame_at(t0+t))
        # Disappear only out of view below/right of the shot. A falling
        # chip must not hang motionless at the end of its trajectory.
        flake.hide_render=False
        flake.keyframe_insert('hide_render',frame=base.frame_at(t0+.49))
        flake.hide_render=True
        flake.keyframe_insert('hide_render',frame=base.frame_at(t0+.5))
        flake.hide_render=False

def fitted_finish(k):
    # A pair of old half moons from the wrench. Local stock coordinates
    # make these cuts stay put on the flying cheek through the whole shot.
    plate=k.part('Shoe flange')[0]
    mat=k.m['satin'].copy()
    mat.name='HOLD_Wrought cheek'
    plate.data.materials[0]=mat
    u=Surface(mat)
    x,y,z=u.add('SeparateXYZ',u.xyz).outputs
    rub=u.noise((31.,30.,41.),3.5)
    grain=u.noise((36.,24.,253.),1.5)
    streak=u.noise((149.,72.,13.),2.5)
    radius=u.m('MINIMUM',*[u.add('VectorMath',u.xyz,(cx,-.326,5.267),op='DISTANCE').outputs['Value']
                         for cx in (5.15,5.291)])
    edge=u.m('MINIMUM',u.m('SUBTRACT',z,5.118),u.m('SUBTRACT',x,5.079))
    dark=u.m('MULTIPLY_ADD',rub,.021,u.m('MINIMUM',u.m('SUBTRACT',radius,.041),edge))
    u.coat(u.ramp(dark,.036,.011,0.,.72),'383029',.345,.54)
    polish=u.m('ABSOLUTE',u.m('SUBTRACT',radius,.056))
    wipe=u.m('MULTIPLY_ADD',grain,.007,polish)
    u.coat(u.ramp(wipe,.006,.0023,0.,.47),'ACA696',.221)
    lower=u.m('MAXIMUM',u.m('SUBTRACT',z,5.266),u.m('SUBTRACT',radius,.118))
    runs=u.m('MULTIPLY_ADD',rub,.38,streak)
    u.coat(u.m('MULTIPLY',u.ramp(runs,.76,.985,0.,.67),u.ramp(lower,.004,-.032)),
           '453A31',.333,.59)
    u.coat(u.ramp(grain,.45,.74,0.,.28),'827E78',.359)
    # Tight darkening where the primer runs into a flange, and down
    # either side of a stiffener, not across the belly of the forging.
    web=bpy.data.objects['HOLD_Shoe web']
    pat=k.m['paint'].copy()
    pat.name='HOLD_Foot enamel'
    web.data.materials[0]=pat
    # Keep the intact gasket shadow continuous through the rolled corner.
    if len(web.data.materials)>1:web.data.materials[1]=pat
    u=Surface(pat)
    x,y,z=u.add('SeparateXYZ',u.xyz).outputs
    band=u.m('ABSOLUTE',y)
    arris=u.m('MINIMUM',u.m('SUBTRACT',.259,band),
                     u.m('ABSOLUTE',u.m('SUBTRACT',band,.157)))
    nearest=u.m('MINIMUM',arris,u.m('SUBTRACT',z,5.109))
    crease=u.m('MULTIPLY_ADD',u.noise((68.,112.,41.),3.1),.045,nearest)
    u.coat(u.ramp(crease,.065,.02,0.,.50),'65503C',.375,.36)
    track=u.noise((19.,98.,8.),3.)
    u.coat(u.ramp(track,.588,.795,0.,.27),'73695D',.38)
    # Broken paint at the flanges where bronze primer shows through
    # and the surface was scraped by the gauge before transport.
    corner=u.m('MINIMUM',u.m('SUBTRACT',5.454,z),u.m('SUBTRACT',z,5.118))
    exposed=u.m('MINIMUM',corner,u.m('SUBTRACT',5.351,x))
    loss=u.m('MULTIPLY_ADD',u.noise((148.,86.,114.),3.5),.046,exposed)
    u.coat(u.ramp(loss,.018,.012,0.,.73),'886E59',.49,.49)
    u.coat(u.ramp(loss,.014,.010,0.,.86),'867E73',.305,.78)
    # A rolled edge on the ground slipper. A bit of brushed transfer
    # next to the outer cheek where the foot has been dry fitted.
    sole=k.part('Shoe')[0]
    ma=k.m['tool'].copy()
    ma.name='HOLD_Ground slipper'
    sole.data.materials[0]=ma
    u=Surface(ma)
    a=u.noise((10.,13.,290.),1.2)
    u.coat(u.ramp(a,.33,.66,0.,.56),'AAA395',.237)
    rub=u.noise((31.,39.,27.),2.6)
    u.coat(u.ramp(rub,.518,.739,0.,.77),'402E23',.301,.52)

def shoe_registers(k):
    # Fitted dowels have a centre-drill mark and a barely proud upset
    # rim. One has been stoned almost flush, the other retains the blue.
    p=k.shoe
    for i,(x,z,r) in enumerate(((5.153,5.369,.0154),(5.297,5.164,.0131))):
        q=k.empty('Alignment dowel axis',(x,-.326,z),(pi/2,0,0),p)
        top=.00138 if i==0 else .00235
        rings=[(1.21,-.001,'tool'),(1.193,.00028,'grease'),(1.08,.0006,'tool'),
               (1.023,.00048,'black oxide'),(.99,.00016,'black oxide'),
               (.94,top-.00027,'turned'),(.87,top,'tool' if i else 'satin'),
               (.36,top,'turned'),(.21,top*.41,'blue'),(0,.00010,'tool'),
               (0,-.001,'tool')]
        spun(k,'Dowel seat',q,(0,0,0),[(r*R,h,m) for R,h,m in rings],32)
    for i,d in enumerate(SIDES):
        # The annular brake opening is relieved at the top. A narrowly
        # tapered root fits INSIDE that relief and stays above the land.
        spun(k,'Pin root fillet',p,(PX,d*PY,k.sole),
            [(.03084,-.0029,'tool'),(.03145,-.00268,'rolled edge'),
             (.0329,-.00224,'lap'),(.0343,-.0018,'draw bronze'),
             (.0362,-.00063,'turned'),(.037,.00025,'tool'),(.0306,.00026,'tool')],64)
    cheek=k.part('Shoe flange')[0]
    edge=Touch(k,p,[cheek])
    rng=random.Random(SEED+56)
    # A few shallow silver marks follow the old washer track.
    for x,start,arc in ((5.15,.4,.76),(5.15,2.77,.39),(5.291,-2.23,.61)):
        r=rng.uniform(.048,.052)
        for j in range(4):
            a=start+arc*j*.25
            b=a+arc*rng.uniform(.135,.29)
            edge.draw('Spanner crescent',(x+r*cos(a),5.267+r*sin(a)),
                    (x+r*cos(b),5.267+r*sin(b)),rng.uniform(.00086,.0022),
                    'tool' if j%3==1 else 'turned',.00013,.43,8,3)
    for x,z,width,dz in ((5.123,5.134,.033,.0008),(5.151,5.138,.037,-.002),
                         (5.266,5.396,.029,-.009),(5.302,5.395,.009,-.001)):
        edge.draw('Fixture rub',(x,z),(x+width,z+dz),.00194,'tool',.00016,.4,12,3)

def safety_spring(o,amplitude,phase):
    """A short bowed link of safety wire can flex between its two
    drilled ends. Damped response to release, independently phased pre-roll.
    Both helices share one displacement at each cross section."""
    if base.SID!='S6':return
    pts=o.data.splines[0].points
    o.shape_key_add(name='HOLD_At rest',from_mix=False)
    mode=o.shape_key_add(name='HOLD_Taut',from_mix=False)
    o.data.shape_keys.name='HOLD_Tie response'
    mode.slider_min=-1.
    for j,pt in enumerate(pts):
        u=min(1.,j/(TURNS*9))
        f=16.*u*u*(1.-u)*(1.-u)
        mode.data[j].co=Vector(pt.co[:3])+f*Vector((amplitude,phase*.33*amplitude,0.))
    rng=random.Random(550+phase)
    dt=.001
    w=tau*(17.1+phase*1.31)
    offset=velocity=0.
    for j in range(2071):
        t=j*dt-.64
        forcing=rng.uniform(-1,1)*w*w*(.127 if t<.22 else .045)
        if .000<t<.009:forcing+=w*w*.94
        velocity+=dt*(forcing-w*w*offset-.28*w*velocity)
        offset+=dt*velocity
        if j%5==0:
            mode.value=max(-1,min(1,offset))
            mode.keyframe_insert('value',frame=base.frame_at(base.RELEASE+t))
    mode.value=0.

def trip_spring(k,carrier,lever):
    """The fixed leg is dogged into the stop. The moving leg is trapped
    under the swaged cap on the pawl. As the catch trips, winding reduces
    the helix radius slightly. No physics or callbacks left to evaluate."""
    def coil(deg):
        a0=1.52
        a1=-.222-3*tau
        turn=radians(deg)
        r=.02065*(a0-a1)/(a0-a1+turn)
        steps=99
        pts=[(-.118,-.043,.063),(-.118,-.066,.063),(-.114,-.071,.062),
             (-.092,-.071,.06185)]
        for i in range(steps+1):
            u=i/steps
            ang=a0+u*(a1-turn-a0)
            pts.append((-.070+r*cos(ang),-.0713-u*.0158,.040+r*sin(ang)))
        for x,y,z in ((.017,-.086,-.018),(.013,-.081,-.031),(.010,-.075,-.042),
                      (.0086,-.073,-.048),(.006,-.069,-.049)):
            pts.append((-.070+x*cos(turn)+z*sin(turn),y,.040+z*cos(turn)-x*sin(turn)))
        return pts
    o=k.tube('Pawl spring',coil(0),.00198,k.m['tool'],carrier,res=2)
    boss(k,'Spring stop socket',(-.118,-.047,.063),.0075,.011,'tool',carrier,(0,-1,0),sides=20)
    boss(k,'Swaged dowel',(.004,-.012,-.043),.0047,.011,'tool',lever,(0,-1,0),sides=20)
    boss(k,'Spring button',(.004,-.0192,-.043),.0087,.0042,'turned',lever,(0,-1,0),sides=20)
    boss(k,'Button punch',(.004,-.0215,-.043),.0029,.00068,'blue',lever,(0,-1,0),sides=14)
    if base.SID!='S6':return
    key=o.shape_key_add(name='HOLD_Latched',from_mix=False)
    keys=o.data.shape_keys
    keys.name='HOLD_Trip spring'
    keys.use_relative=False
    key.interpolation='KEY_LINEAR'
    for deg in range(4,57,4):
        shift=o.shape_key_add(name='HOLD_Wind %d'%deg,from_mix=False)
        shift.interpolation='KEY_LINEAR'
        for v,pt in zip(shift.data,coil(deg)):v.co=pt
    # Follow the same subframe curve as the pawl axle.
    for dt,deg in TRIP:
        keys.eval_time=deg*2.5
        keys.keyframe_insert('eval_time',frame=base.frame_at(base.RELEASE+dt))
    keys.eval_time=0.

def pilot_details(k):
    """Pressure-release pilot, retaining wire and the jaw's wear faces."""
    p=bpy.data.objects['HOLD_Claw lock carrier']
    h=bpy.data.objects['HOLD_Claw trip']
    q=bpy.data.objects['HOLD_Claw pneumatic catch']
    trip_spring(k,p,h)
    # Replaceable hardened striker with two peened-in rivets.
    shoe=bpy.data.objects['HOLD_Pawl wear']
    shoe.data.materials[0]=k.m['die seat']
    for z in (-.086,-.070):
        boss(k,'Strike rivet',(-.004,-.0122,z),.00372,.0021,'turned',h,(0,-1,0),sides=18)
        boss(k,'Strike dimple',(-.004,-.01332,z),.00155,.00039,'blue',h,(0,-1,0),sides=12)
    # Ground lip of the keeper. The two shallow grooves pick out the
    # socket after the ram has withdrawn on B422.
    spun(k,'Retaining ring',p,(0,0,0),
         [(.0497,.002,'turned'),(.0506,.00265,'blue'),(.0509,.0063,'tool'),
          (.05025,.007,'turned'),(.0498,.008,'tool')],56)
    spun(k,'Retainer relief',p,(0,0,0),
         [(.0508,.039,'tool'),(.0513,.0397,'black oxide'),(.0514,.041,'tool'),
          (.051,.0415,'blue'),(.0506,.0417,'tool')],56)
    # Staked edge and the bevel where a pin went through the service eye.
    eye=bpy.data.objects['HOLD_Claw service eye']
    spun(k,'Set bush',eye,(0,0,0),
         [(.01365,.028,'blue'),(.0142,.02955,'tool'),(.0136,.03025,'turned'),
          (.0117,.03055,'black oxide'),(.0101,.03061,'satin'),
          (.0093,.0298,'satin'),(.0094,.0293,'tool')],40)
    for a in (.3,3.31):
        boss(k,'Staked spot',(.0126*cos(a),.0126*sin(a),.03023),.00175,.00065,'tool',eye,sides=9)
    # Paint loss at the service eye and the base of the keeper.
    mat=k.m['stripe'].copy()
    mat.name='HOLD_Enamel at pin eye'
    tab=bpy.data.objects['HOLD_Claw witness tab']
    tab.data.materials[0]=mat
    u=Surface(mat)
    r=u.add('VectorMath',u.v('MULTIPLY',u.xyz,(1.,1.,0.)),op='LENGTH').outputs['Value']
    noise=u.noise((186.,154.,192.),2.2)
    arc=u.m('ABSOLUTE',u.m('SUBTRACT',r,.0176))
    rub=u.m('MULTIPLY_ADD',noise,.012,arc)
    u.coat(u.ramp(rub,.0101,.0123,0.,.97),'706958',.346,.89)
    ox=Touch(k,q,[bpy.data.objects['HOLD_Claw collar']])
    for x,z,w in ((-.013,-.016,.0022),(-.024,-.035,.0018),(.002,-.038,.0024)):
        ox.draw('Keeper chip',(x,z),(x+.0084,z+.0017),w,'tool',.00021,.48,16,3)
    # A replacement bleed fitting and crimped edges on both air lines.
    boss(k,'Vent boss',(0,-.061,-.361),.015,.013,'ram',p,(0,-1,0),.002,28)
    boss(k,'Vent seat',(0,-.069,-.361),.011,.0068,'tool',p,(0,-1,0),.00063,6)
    spun(k,'Bleeder',p,(0,-.072,-.361),[
        (.007,-.0003,'turned'),(.0075,.0014,'satin'),(.0074,.0043,'turned'),
        (.0069,.0058,'blue'),(.0035,.0058,'tool'),(.0028,.0044,'grease'),
        (0,.0043,'grease'),(0,-.0003,'tool')],24,(pi/2,0,0))
    for d in SIDES:
        # Strain relief mouldings follow the rigid portion of the crimp.
        spun(k,'Crimp shoulder',p,(d*.024,-.001,-.552),
            [(.012,-.019,'hose'),(.013,-.018,'hose'),(.014,-.012,'tool'),
             (.0145,-.010,'seal'),(.014,-.009,'hose'),(.01495,-.006,'seal'),
             (.015,-.003,'tool'),(.016,-.002,'tool'),(.0165,.001,'tool'),
             (.010,.001,'tool'),(.010,-.018,'tool')],24)
        boss(k,'Seal paint',(d*.024,-.001,-.544),.01619,.0035,
             'witness' if d<0 else 'black oxide',p,sides=26)
    # Short felt-dark line, a polished working edge, and packing at the
    # seated bearing. No intrusion in the load plane.
    z=base.TOE_Z-base.DECK_Z
    k.box('Toe joint',(5.22,-.191,z+.026),(.159,.00065,.0038),k.m['tool'],k.jaw,bevel=.00021)
    for x in (5.159,5.279):
        boss(k,'Toe retainer',(x,-.1918,z+.0124),.0061,.0029,'tool',k.jaw,(0,-1,0),.00062,20)
        boss(k,'Toe retainer head',(x,-.19333,z+.0124),.0035,.0007,'satin',k.jaw,(0,-1,0),sides=6)

def bolt_ties(k):
    """Two short pairs in the diagonal row are drilled for locking wire.
    The return tails are tucked down, clear of the cylinder and casting."""
    bolts=bpy.data.objects['HOLD_Jaw bolts.Turned steel']
    for mat in ('blue','web'):
        bolts.data.materials.append(k.m[mat])
    for polygon in bolts.data.polygons:
        # Head islands in build order. Do not change the reused washers.
        n=polygon.vertices[0]//12
        if n in (1,3,6):polygon.material_index=1
        if n in (5,8):polygon.material_index=2
    v=Vector((.072,0,-.123))
    axis=v.normalized()
    across=Vector((axis.z,0,-axis.x))
    for i,j in enumerate((0,4)):
        c=Vector((5.829,-.2727,3.45))+j*v
        for d in SIDES:
            # One strand locks each head in the tightening direction.
            pts=[]
            for t in range(61):
                u=t/60
                a=pi*(t/5+i)
                loc=c+v*u+across*(.006*(1-2*u)+.00132*d*sin(a))
                loc.y+=d*.00132*cos(a)-.0024*sin(pi*u)
                pts.append(loc)
            if d>0:
                pts.extend([c+1.083*v-.009*across,c+1.094*v-.018*across,
                              c+1.07*v-.024*across+Vector((0,.009,0))])
            cord(k,'Cheek wire',k.jaw,pts,.00129,'wire' if d<0 else 'tool',False)
        for pt in (c,c+v):
            boss(k,'Wire cheek mark',pt+Vector((0,-.0063,0)),.005,.0008,'tool',k.jaw,(0,-1,0),.00015,16)
            boss(k,'Punch',pt+Vector((0,-.00685,0)),.0024,.00064,'blue',k.jaw,(0,-1,0),.00011,12)
    # Two broad hammer blows and a smaller nick on the top working radius.
    contact=Touch(k,k.jaw,[k.part('Jaw face')[0]])
    for x,z,dx,dz in ((5.445,3.672,.027,.003),(5.594,3.658,.009,-.004),
                      (5.592,3.668,.023,-.009)):
        contact.draw('Peel back',(x,z),(x+dx,z+dz),.0034,'tool',.00024,.45,18,4)

def forging_section():
    # Two tangent dies in the forging. Most of the working face stays
    # flat. Round off the entry and return separately rather than turning
    # the entire web into a curved reflector.
    sec=[(5.004,5.118),(5.35,5.118),(5.35,5.136)]
    def blend(a,b,c,d):
        pts=[Vector(p) for p in (a,b,c,d)]
        for i in range(1,13):
            t=i/12
            s=1-t
            sec.append(tuple(s**3*pts[0]+3*s*s*t*pts[1]+3*s*t*t*pts[2]+t**3*pts[3]))
    blend(sec[-1],(5.35,5.154),(5.314,5.151),(5.314,5.190))
    sec.append((5.314,5.351))
    blend(sec[-1],(5.314,5.393),(5.343,5.382),(5.343,5.407))
    sec.extend([(5.343,5.454),(5.004,5.454)])
    return sec

def hood_lap(k):
    """Arm 1 remains open. Edge stains and a narrow longitudinal joint
    between the two weathered curved sheets are all the far lens resolves."""
    p=k.part('Heat hood')[0].parent
    x,_,z=base.HOOD_PIVOT
    z-=base.DECK_Z
    def arc(a,r,y=.119):
        return (x+r*sin(radians(a)),y,z+r*cos(radians(a)))
    s._ml_plate(k,p,'Hood sheet lap',
         [arc(a,1.703)[::2] for a in range(36,115,2)]+
         [arc(a,1.686)[::2] for a in range(114,35,-2)],.119,.063,
         k.m['satin'],b=.0021)
    cord(k,'Hood joint',p,[arc(a,1.696,.147) for a in range(36,115,2)],.009,'web',False)
    steel=s._Steel(k,p)
    for j in range(9):
        a=39.+9.02*j
        steel.member(arc(a,1.696),arc(a,1.722),.040,k.m['web'],sides=6)
    steel.flush('Hood lap rivets')
    # Staining follows the curved cover, strongest at the upturned lip.
    # Keep the area light in the metric view. The direct fire is transient.
    u=Surface(k.m['hood'])
    xx,yy,zz=u.add('SeparateXYZ',u.xyz).outputs
    streak=u.noise((1.7,27.,1.42),3.8)
    soot=u.noise((7.,11.,8.),3.)
    v=u.m('MULTIPLY_ADD',streak,.37,zz)
    v=u.m('MULTIPLY_ADD',soot,.27,v)
    u.coat(u.ramp(v,3.79,4.145,0.,.91),'514B47',.572)
    side=u.m('ABSOLUTE',yy)
    edge=u.m('MULTIPLY_ADD',u.noise((15.,17.,16.),3.),.11,side)
    u.coat(u.ramp(edge,.649,.706,0.,.66),'635A51',.405,.61)
    u.coat(u.ramp(streak,.55,.72,0.,.265),'54473F',.51)
