"""D | Fixed lower SLA. All dimensions in metres.

The shell and its ribs run in SIVB.Datum station coordinates. Each spring
pack works in its own radial frame: x is radius, y tangent, z relative to
the underside of the folded lander shoe. Piston faces use Release1..4 and
are therefore local in all three axes. The split cable is on the -X knee.

Start with build() at the bottom. The follower stop and cartridge arrangement
are a reconstruction around the supplied cap and shoe transforms. Seat motion
is baked in S2. Spring and cutter motion are in S6 pre-roll. Set
BATCH_HARDWARE to False only to inspect the separate stationary components.
"""
import math
from math import pi, tau, cos, sin, radians
from random import Random
from types import SimpleNamespace

import bpy
from mathutils import Vector
import base
import shared
import sim

BATCH_HARDWARE = True
SEED = 110416
ENAMEL_SEED, LINER_SEED, CAST_SEED = 11, 5, 7
STATIONS = 4
RIBS = 72
HINGES = (-.24, .24)
HEAD_POSITIONS = ((0,-.188),(-.064,-.114),(.064,-.114))
STRAP_SIDES = (-1,1)
JOINT_DEPTHS = (.015,.011,.012,.018,.013,.019,.014,.016)
BRIDGE_ANGLES = (15,105,165,195,285)
FIRING_BANDS = 5
WORN_LUGS = (0,4,7)
WIRED_LUGS = (0,2,5,6)
WITNESS_PINS = (1,2)
COOL_COVERS = (0,2)
CABLE_RISERS = (147.5,-32.5)
CLEARANCE = .00035
LOOP_SAG = (.175, .118, .156, .21)
CUTTER_AT = 2  # zero based
LINER_R = 3.269
SEAT_R = 3.247
WALL = base.R_STAGE
Z0 = base.ADAPTER
Z1 = base.HINGE
X = base.SHOE_R
Z = base.SHOE_Z
T = base.TRUNNION_R
A = pi/2
SHOE_W = .154
HELICES = 7
STEPS = 18
RING_RES = 384
AXLE_R = 3.354
AXLE_DROP = .064
ROLLER = .018
LADDER = 3
TALL_TABS = ((0,-1),(1,1),(2,1))
# Azimuth in degrees, axial position above collar base, width, height, tilt
ACCESS_COVERS = ((-24,.480,.296,.237,-.024),(-106,.362,.165,.154,.014),
                 (161,.760,.276,.221,.007),(74,.390,.158,.148,-.009))
HINGED_COVERS = (0,2)
# Rates for the compliant sleeve returning into its clip after cutting
FLEX_KEYS = 30
MAX_FLEX = 1.28  # includes the first overshoot
LEAD_STEPS = 40
GLAND = (3.09,.640,.089)


def palette(k):
    paint = base.part('Collar').data.materials[0]
    alloy = base.part('Hinge').data.materials[0]
    return SimpleNamespace(
        paint=paint, alloy=alloy,
        caulk=k.mat("Bonded seam","B5B2A6",.21,.50,noise=25,bump=.00024),
        sealing=k.mat('Seam compound','908B7F',.16,.53,noise=31,bump=.00057),
        primer=k.mat('Undercoat','A59977',.33,.45,noise=21,bump=.00067),
        warm=k.mat('Baked enamel','DEDACB',.12,.45,noise=12,bump=.0004),
        cool=k.mat('Touch up','DCDFDB',.11,.42,noise=15,bump=.00032),
        casting=k.mat('Sand cast','ACAEA5',.54,.39,noise=21,bump=.00085),
        cut=k.mat('Milled','DFDFD4',.73,.29,noise=18,bump=.0003),
        steel=k.mat('Burnished','CFD0CF',.92,.21,noise=20,bump=.00017),
        anod=k.mat('Conversion coat','9D896E',.69,.35,noise=12,bump=.0008),
        tin=k.mat('Tin','7B7A76',.75,.33,noise=17,bump=.00038),
        dark=k.mat('Phosphate','343235',.57,.39,noise=8,bump=.00025),
        gasket=k.mat('Seal',shared.CARBON,.09,.57),
        liner=k.mat('Inner web','43403D',.59,.49,noise=6,bump=.0014),
        web=k.mat("Heavy flange","605950",.62,.43,noise=8,bump=.00064),
        channel=k.mat('Formed channel','595048',.64,.44,noise=10,bump=.00058),
        shadow=k.mat('Primed fold','464142',.62,.46,noise=9,bump=.00072),
        brushed=k.mat('Dressed face','6D675F',.67,.39,noise=13,bump=.00085),
        oxide=k.mat('Edge conversion coat','766853',.76,.39,noise=15,bump=.00056),
        foil=k.mat('Amber film','92663B',.76,.37,noise=18,bump=.003),
        braid=k.mat('Harness','C5BAA1',.18,.56,noise=36,bump=.00062),
        screen=k.mat('Tinned overbraid','9F998C',.47,.48,noise=34,bump=.00084),
        sleeve=k.mat('Cuff','5F4031',.27,.43),
        hot=k.mat('Temper stain','604638',.67,.42),
    )


def radial(k, parent, name, a, r=0., z=0.):
    return k.empty(name,(r*cos(a),r*sin(a),z),(0,0,a),parent)


def turned(k, parent, name, center, profile, mats, n=24, rot=(0,0,0), cap=True, phase=0.):
    """Stack of (radius, height) stations, material per interval or one.
    Increasing heights for outside; return on inside for an open bore."""
    if not isinstance(mats,(tuple,list)):
        mats=[mats]*(len(profile)-1)
    vv=[(r*cos(tau*i/n+phase),r*sin(tau*i/n+phase),z) for r,z in profile for i in range(n)]
    ff=[]; idx=[]; smooth=[]
    slots=list(dict.fromkeys(mats))
    for j,(p,q) in enumerate(zip(profile,profile[1:])):
        lo=n*j
        for i in range(n):
            a,b=lo+i,lo+(i+1)%n
            ff.append((a,b,b+n,a+n))
        idx.extend([slots.index(mats[j])]*n)
        smooth.extend([n>8 and abs(q[1]-p[1])>abs(q[0]-p[0])*1.1]*n)
    if cap:
        ff.extend((tuple(reversed(range(n))),tuple(range(len(vv)-n,len(vv)))))
        idx.extend([idx[0],idx[-1]]); smooth.extend([False,False])
    ob=k.mesh(name,vv,ff,slots[0],parent)
    for mat in slots[1:]: ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index',idx)
    ob.data.polygons.foreach_set('use_smooth',smooth)
    ob.location=center
    ob.rotation_euler=rot
    return ob


def line_geo(points, radius, n=8):
    """Parallel transported frames; identical topology across deformations."""
    pts=[Vector(p) for p in points]
    vv=[]; ff=[]
    u=Vector((1,0,0))
    for i,p in enumerate(pts):
        t=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        if abs(t.dot(u))>.98: u=Vector((0,1,0))
        v=t.cross(u).normalized()
        u=v.cross(t).normalized()
        vv.extend(tuple(p+radius*(cos(tau*j/n)*u+sin(tau*j/n)*v)) for j in range(n))
        if i:
            for j in range(n):
                a,b=(i-1)*n+j,(i-1)*n+(j+1)%n
                ff.append((a,b,b+n,a+n))
    ff.extend((tuple(reversed(range(n))),tuple(range(len(vv)-n,len(vv)))))
    return vv,ff


def cable(k,parent,name,points,radius,mat,n=8):
    vv,ff=line_geo(points,radius,n)
    ob=k.mesh(name,vv,ff,mat,parent,True)
    for p in ob.data.polygons[-2:]: p.use_smooth=False
    return ob


def collar(k,p,m):
    # Shared strakes, transverse channels and stud belts belong to STAGE.
    # Close the skin over its top channel, just behind the departing panel.
    base.part('Dark liner').data.materials[0]=m.liner
    lip=turned(k,p,'Shear lip',(0,0,Z1),
           [(3.299,-.038),(3.318,-.037),(3.318,-.022),
            (3.326,-.018),(3.326,-.010),(3.321,-.003),
            (3.302,-.003),(3.299,-.006),(3.294,-.006),
            (3.292,-.002),(3.264,-.002),(3.258,-.005),
            (3.253,-.005),(3.252,-.012),(3.257,-.022)],
           [m.warm,m.warm,m.tin,m.anod,m.cut,m.paint,m.dark,m.gasket,
            m.steel,m.cut,m.alloy,m.cut,m.anod,m.tin],RING_RES,cap=False)
    # Pick up the exposed phenolic beneath the latch and the four knees.
    # Keep the original bearing planes under the plate roots.
    lip.data.materials.append(m.shadow)
    lip.data.materials.append(m.oxide)
    for j in range(RING_RES):
        a=tau*(j+.5)/RING_RES
        corner=abs(a%A-A/2)*WALL
        station=abs((a+A/2)%A-A/2)*WALL
        if corner<.154 or station<.18:
            for n in (5,9,10,11):
                lip.data.polygons[n*RING_RES+j].material_index=len(lip.data.materials)-(1 if n==10 else 2)
    wear_on_rim(k,p,m)
    turned(k,p,'Liner toe',(0,0,base.IU-.393),
           [(3.298,.008),(3.291,.015),(3.259,.015),(3.243,0),(3.243,-.012),
            (3.249,-.027),(3.265,-.028)],m.channel,192,cap=False)


def wear_on_rim(k,p,m):
    """Broken primer and dragged metal around the eight loaded seats.
    The scraped flats end in a feather. They sit within the cut clearance."""
    rng=Random(SEED+61)
    vv=[]; ff=[]; ids=[]
    for i in range(8):
        seat=(i//2)*A+HINGES[i%2]
        for side in (-1,1):
            width=rng.uniform(.124,.235)
            a=seat+side*rng.uniform(.031,.042)
            material=0 if rng.random()<.66 else 2
            for j in range(14):
                u=j/13
                th=a+(u-.5)*width/3.27
                lift=(.08+.92*sin(pi*u))**.6
                mid=3.277+rng.uniform(-.001,.001)
                span=lift*rng.uniform(.005,.012)
                for r in (mid-span,mid-.56*span,mid+span):
                    vv.append((r*cos(th),r*sin(th),Z1-.00151+rng.uniform(-.00018,.00018)))
                if not j: continue
                n=len(vv)-6
                ff.extend(((n,n+1,n+4,n+3),(n+1,n+2,n+5,n+4)))
                ids.extend((1,material))
    ob=k.mesh('Shear witnesses',vv,ff,m.brushed,p)
    for mat in (m.steel,m.primer): ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index',ids)


def split_returns(k,p,m):
    """The clamped foil at a sector seam lifts when its wall swings clear.
    Each little lip starts flat inboard of the seal. The wire hem and the
    trapped side share the bend, including one decaying rebound."""
    rng=Random(SEED+112)
    keys=[]
    for i in range(4):
        for s in (-1,1):
            wide=(i,s) in ((1,-1),(2,1),(3,1))
            w=rng.uniform(.134,.185) if wide else rng.uniform(.076,.114)
            length=rng.uniform(.093,.125) if wide else rng.uniform(.066,.087)
            a=(i+.5)*A+s*(.119+.5*w)/3.26
            phase=rng.uniform(0,tau)
            width_steps=12
            rows=8
            rips=[rng.uniform(-.008,.006) for j in range(width_steps+1)]
            tear=rng.uniform(.19,.81)
            bias=rng.uniform(-.022,.022)
            def tab(bend):
                vv=[]; ff=[]; ids=[]
                for j in range(width_steps+1):
                    v=j/width_steps
                    # The split runs farther into the edge at the corner.
                    l=length+rips[j]-.032*math.exp(-((v-tear)/.089)**2)
                    l=max(.037,l-.020*v**6-.011*(1-v)**6+bias*(v-.5))
                    x=3.281
                    z=Z1-.00129
                    for h in range(rows+1):
                        u=h/rows
                        # Small folds leave one edge lagging the others.
                        wa=.95+.20*(v-.5)*s+.068*cos(9*v+phase)
                        angle=(-.003-u*(.030+.022*sin(16*v+phase)))+bend*wa*base.ease((u-.20)/.64)
                        angle+=u**3*bend*(.36*sin(v*19+phase)+.32*s*(v-.5))
                        if h:
                            x-=l/rows*cos(angle)
                            z+=l/rows*sin(angle)
                        theta=a+((v-.5)*w+u*u*(.005*sin(4*v+phase)+.018*s))/3.26
                        vv.append((x*cos(theta),x*sin(theta),z))
                        if j*h:
                            n=len(vv)-1
                            ff.append((n-rows-2,n-1,n,n-rows-1))
                            ids.append(1 if h==rows else (2 if (j==2 or h==2) else 0))
                return vv,ff,ids
            vv,ff,ids=tab(0.)
            ob=k.mesh('Split lip %d%s'%(i+1,'a' if s<0 else 'b'),vv,ff,
                      m.shadow if wide else m.oxide,p)
            ob.data.materials.append(m.cut)
            ob.data.materials.append(m.anod)
            ob.data.polygons.foreach_set('material_index',ids)
            mod=ob.modifiers.new('MOUNTS_Fold gauge','SOLIDIFY')
            mod.thickness=.00049
            mod.offset=0.
            angle=radians(rng.uniform(31,44) if wide else rng.uniform(15,29))
            ob.shape_key_add(name='Captured')
            key=ob.data.shape_keys
            key.name=ob.name+' turnover'
            key.use_relative=False
            for step in range(1,6):
                block=ob.shape_key_add(name='Released %d'%step,from_mix=False)
                block.data.foreach_set('co',[x for v in tab(angle*step*.25)[0] for x in v])
            keys.append((key,rng.uniform(0.,.74),rng.uniform(.78,1.14)))
    @base.on_shot
    def untuck(sid):
        for key,lag,speed in keys:
            key.animation_data_clear()
            key.eval_time=0. if sid in ('S1','S2') else 40.
            if sid!='S2': continue
            for f in range(base.SEPARATE+1,base.THROW+3):
                t=max(0.,(f-base.SEPARATE-2.-lag)*speed)
                key.eval_time=40.*(1.-math.exp(-.41*t)*(cos(.72*t)+.41/.72*sin(.72*t)))
                key.keyframe_insert('eval_time',frame=f)
            base.linear(key)


def hinge(k,p,m,i,side):
    """A continuous axle under two open clips, outside the release line."""
    a=A*i+HINGES[side]
    idx=2*i+side
    r=AXLE_R
    q=radial(k,p,'Axle carrier %d'%(idx+1),a,r,Z1-AXLE_DROP)
    axle=base.part('Hinge'+('.%03d'%idx if idx else ''))
    axle.location=(r*cos(a),r*sin(a),Z1-AXLE_DROP)
    axle.scale=(.48,.48,1.05)
    axle.data.materials[0]=m.steel
    # Dark seating gap behind each barrel, with an extraction notch.
    d=JOINT_DEPTHS[idx]
    k.box('Seat relief',(-.033,0,-.022),(.021,.236,.104),m.dark,q,bevel=.007)
    k.box('Seat web',(-.012,0,-.115),(.024,.148,.206),
          m.cool if idx==0 else m.warm,q,bevel=.009)
    for sign in STRAP_SIDES:
        y=sign*(.095+d*.23)
        bare=idx in WORN_LUGS and sign==-1
        k.box('Keeper heel',(-.010,sign*.069,-.091),(.058,.039,.156),
              m.brushed if bare else m.casting,q,bevel=.008)
        k.box('Keeper strap',(-.004,y,-.026),(.081,.047,.063),m.casting,q,bevel=.009)
        turned(k,q,'Knuckle',(0,y,0),
               [(.039,-.026),(.046,-.022),(.046,.022),(.039,.026)],
               [m.cut,m.casting,m.cut],16,(A,0,0))
        k.cyl('Joint gap',(0,y-sign*(.026+d/2),0),.031,d,m.dark,q,(A,0,0),n=16)
        k.cyl('Axle shoulder',(0,.127*sign,0),.034,.011,m.oxide if bare else m.anod,q,(A,0,0),n=16)
        k.cyl('Axle key',(0,.136*sign,0),.023,.013,m.cut,q,(A,0,0),n=6)
    for j,(y,z) in enumerate(HEAD_POSITIONS):
        x=.002 if j==0 else .019
        k.cyl('Seat washer',(x,y,z),.018,.005,m.tin,q,(0,A,0),n=12)
        # Clear anodized washer, bevel and torque flat. Flats turn separately.
        turned(k,q,'Exposed head',(x+.007,y,z),[(.013,-.006),(.013,.004),(.011,.006)],
                    (m.casting,m.cut),6,(0,A,0),phase=.914*idx+.85*j)
    if idx in WIRED_LUGS:
        # Retaining line through the two outboard lock tabs.
        pts=[(.028,-.070,-.108),(.030,-.048,-.092),(.028,-.019,-.103),
             (.029,.008,-.098),(.029,.040,-.108),(.029,.058,-.116)]
        cable(k,q,'Lock wire',pts,.0024,m.tin,6)
    if idx in WORN_LUGS:
        wear(k,q,'Scraped lug',.01915,-.069,-.077,.034,.086,m.cut,SEED+idx)
        k.box('Rubbed heel',(.0193,-.074,-.081),(.0014,.011,.054),m.steel,q,(.079,0,0))
    # A trapped pair of phenolic pads against each hinge foot. On the
    # inboard side the release exposes the dark shoulders of both pads.
    for s in STRAP_SIDES:
        k.box('Keeper shim',(-.025,.071*s,-.122),
              (.012,.056,.131+d),m.dark,q,(s*.045,0,0),bevel=.004)
    if idx in (0,3,6):
        sign=1 if idx==6 else -1
        # Short safety return. Both ends remain on the fixed casting.
        path=[(.006,.14,-.002),(.013,.157,-.021),(.002,.171,-.052),
              (-.004,.170,-.084),(-.009,.143,-.115),(-.012,.095,-.132)]
        pts=[(x,y*sign,z) for x,y,z in path]
        cable(k,q,'Cotter loop',pts,.0045,m.steel if idx==0 else m.oxide,7)
        k.rod('Loop crimp',pts[-1],pts[-2],.009,m.tin,q,n=8)

    return follower(k,q,m,idx)


def follower(k,q,m,idx):
    """A retained spring follower bears against each departing spring cap.
    The door has a single tangent axis. Each of the two seats lies off that
    line, so the follower swings and takes up a short change in length.
    """
    arm=k.empty('Ejector rocker %02d'%(idx+1),parent=q)
    tip=k.empty('Sliding roller %02d'%(idx+1),parent=arm)
    # Two small webs straddle the exposed centre of the shaft.
    k.cyl('Bearing journal',(0,0,0),.032,.078,m.tin,arm,(A,0,0),n=18)
    for side in (-1,1):
        k.box('Rocker side',(0,.028*side,.029),(.030,.012,.077),m.casting,arm,
              (side*.18,0,0),bevel=.004)
        k.cyl('Journal bearing',(0,.044*side,0),.032,.009,m.anod,arm,(A,0,0),n=18)
    turned(k,arm,'Ram socket',(0,0,0),
           [(.025,.018),(.022,.030),(.022,.066),(.024,.070),(.024,.079),(.020,.083)],
           [m.casting,m.tin,m.dark,m.cut,m.anod],16)
    k.cyl('Ram stem',(0,0,-.042),.013,.070,m.steel,tip,n=14)
    k.cyl('Rebound washer',(0,0,-.019),.018,.008,m.dark,tip,n=14)
    k.ball('Crowned roller',(0,0,0),ROLLER,m.cut,tip,n=16)
    return arm,tip


def seat_motion(pairs):
    # Use the actual sloping end plane of the shared tapered spring covers.
    # All four doors articulate the same way up to separation.
    ref=[]
    for idx,(arm,tip) in enumerate(pairs):
        cap=base.part('Spring cap'+('.%03d'%idx if idx else ''))
        axis=cap.rotation_quaternion@Vector((0,0,1))
        origin=cap.location+Vector((0,base.R_STAGE,0))
        half=max(v.co.z for v in cap.data.vertices)
        ref.append((origin-axis*half,axis))
    def position(idx,f):
        sector=idx//2
        a=A*sector+HINGES[idx%2]
        low,axis=ref[idx]
        root,rot=base.door_pose('S2',sector,min(f,base.THROW))
        undo=base.rz(-math.degrees(a))
        center=undo@(root+rot@low)-Vector((AXLE_R,0,-AXLE_DROP))
        normal=undo@(rot@axis)
        t=max(0,min(1,(f-base.SEPARATE)/(base.THROW-base.SEPARATE)))
        x=.024+.045*t
        z=(normal.dot(center)-x*normal.x-ROLLER-CLEARANCE)/normal.z
        angle=math.atan2(x,z)
        length=math.hypot(x,z)
        if f>base.THROW:
            # Arm follows through into its stop, then a single rebound.
            u=(f-base.THROW)/base.FPS
            w=1-math.exp(-16*u)*(cos(20*u)+.8*sin(20*u))
            angle+=(radians(70)-angle)*w
            length+=(.115-length)*w
        return angle,length
    @base.on_shot
    def drive(sid):
        for i,(arm,tip) in enumerate(pairs):
            arm.animation_data_clear()
            tip.animation_data_clear()
            if sid!='S2':
                arm.rotation_euler.y,tip.location.z=position(i,0 if sid=='S1' else 216)
                continue
            for f in (0,*range(base.SEPARATE,base.THROW+16),217):
                arm.rotation_euler.y,tip.location.z=position(i,f)
                arm.keyframe_insert('rotation_euler',index=1,frame=f)
                tip.keyframe_insert('location',index=2,frame=f)
            base.linear(arm)
            base.linear(tip)


def latch(k,p,m,i):
    q=radial(k,p,'Shear latch %d'%(i+1),i*A+A/2,3.3555,Z1-.116)
    k.box('Strike plate',(.003,0,-.009),(.017,.178,.157),m.casting,q,bevel=.007)
    k.box('Latch mouth',(.013,0,.029),(.011,.106,.072),m.dark,q,bevel=.005)
    for sign in (-1,1):
        k.box('Guide',(.026,.058*sign,.024),(.041,.026,.116),m.alloy,q,bevel=.005)
        k.cyl('Stud',(.017,.054*sign,-.052),.011,.013,m.cut,q,(0,A,0),n=6)
    k.cyl('Latch cross pin',(.032,0,.040),.014,.156,m.steel,q,(A,0,0),n=16)
    k.box('Latch toe',(.019,0,-.056),(.023,.037,.036),m.anod,q,bevel=.003)


def wear(k,parent,name,x,y,z,w,h,mat,seed):
    """Broken flats left by a tool, long in the direction of insertion."""
    rng=Random(seed)
    vv=[]; ff=[]
    for i in range(8):
        mid=y+w*rng.uniform(-.42,.42)
        t=z+rng.uniform(-.16,.16)*h
        height=h*rng.uniform(.18,.82)
        width=w*rng.uniform(.014,.09)
        dy=height*rng.uniform(-.13,.13)
        for j in range(6):
            u=j/5
            v=t+height*(u-.5)
            c=mid+u*dy+width*rng.uniform(-.2,.2)
            d=width*rng.uniform(.57,1.2)*(.12+sin(u*pi))
            if j:
                o=len(vv)
                ff.append((o-2,o,o+1,o-1))
            vv.extend(((x,c-d,v),(x,c+d,v)))
    return k.mesh(name,vv,ff,mat,parent)


def arc(k,p,name,r,theta,span,z,h,mat):
    vv=[]; ff=[]
    for j in range(19):
        a=theta+span*(j/18-.5)
        b=z+.0009*sin(2*a)
        c=h*(.15+.85*sin(pi*j/18))
        vv.extend(((r*cos(a),r*sin(a),b-c),(r*cos(a),r*sin(a),b+c)))
        if j:
            i=j*2
            ff.append((i-2,i,i+1,i-1))
    k.mesh(name,vv,ff,mat,p,True)


def clevis_detail(k,q,m,i,edge):
    # Face of the milled casting has shallow relieved sockets. Nothing
    # projects toward the ring bore past the ladder's 3.213 m envelope.
    for s in (-1,1):
        y=.096*s
        for z in (-.084,.055+(.026 if (i,s) in TALL_TABS else 0)):
            turned(k,q,'Ear countersink',(edge+.001,y,z),[(.010,-.002),(.013,0),(.010,.003),
                   (.006,.003),(.005,.002)],[m.tin,m.cut,m.tin,m.dark],12,(0,-A,0))
        k.box('Raised bead',(edge-.0005,y,-.012),(.003,.010,.078),m.alloy,q,bevel=.001)
        k.cyl('Hardened rail',(edge+.012,y-s*.013,-.012),.004,.144,m.steel,q,n=12)
        # Join clevis heel to the spine with a tapered casting.
        x0=3.223 if i==LADDER else 3.191
        yz=[(x0,-.114),(3.25,-.104),(3.251,-.282),(3.24,-.265)]
        v=[(x,y+d,z) for d in (-.006,.006) for x,z in yz]
        ff=[(0,3,2,1),(4,5,6,7)]+[(u,(u+1)%4,4+(u+1)%4,4+u) for u in range(4)]
        k.mesh('Clevis taper',v,ff,m.alloy,q,bevel=.002)


def barrel_detail(k,q,m,i,r,scale):
    # Strap and the split lock around the smooth spring canister.
    compact=i==LADDER
    for z,mat in ((-.337,m.anod),(-.206,m.tin)):
        turned(k,q,'Barrel clamp',(r,0,z),[(.039*scale,-.012),(.045*scale,-.009),
               (.045*scale,.009),(.039*scale,.012)],[m.cut,mat,m.cut],16)
        for s in (-1,1):
            y=s*.047*scale
            k.box('Saddle flange',(r+.014,y,z),(.029,.023,.021),mat,q,bevel=.003)
            k.cyl('Lug screw',(r,y,z),.008,.009,m.steel,q,(0,A,0),n=6)
    # Retained end cap and cable gland next to the harness.
    k.cyl('Can nut',(r,0,-.452),.024*scale,.012,m.tin,q,n=6)
    k.cyl('Can end',(r,0,-.458),.013*scale,.007,m.steel,q,n=16)
    k.box('Loom backing',(3.248,-.342,-.175) if compact else (3.245,-.114,-.218),
          (.019,.095,.123),m.tin,q,(0,0,-.11 if compact else 0),bevel=.005)


def shear_detail(k,m,q,y):
    # Breech with a sliding blade. Positive local X looks into the wall.
    k.box('Cutter bracket',(3.238,y,.005),(.044,.106,.282),m.channel,q,bevel=.006)
    k.box('Blade aperture',(3.188,y,.089),(.005,.017,.048),m.gasket,q,bevel=.002)
    for sign in (-1,1):
        yy=y+.024*sign
        k.box('Anvil cheek',(3.192,yy,.089),(.009,.014,.059),m.tin,q,bevel=.002)
        for h in (.07,.11):
            k.cyl('Anvil screw',(3.186,yy,h),.005,.004,m.cut,q,(0,-A,0),n=6)
        k.cyl('Breech socket',(3.189,yy,.022),.008,.008,m.dark,q,(0,-A,0),n=12)
    turned(k,q,'Firing plug',(3.218,y,0),
           [(.013,-.159),(.018,-.149),(.018,-.145),(.029,-.140),(.029,-.129),(.024,-.126)],
           [m.dark,m.cut,m.casting,m.tin,m.cut],18)
    # Fixed side of the severed cable. The overbraid stops at the gland.
    k.box('Socket flange',(3.097,.603,.089),(.061,.018,.063),m.tin,q,bevel=.005)
    k.cyl('Crimp sleeve',(3.09,.589,.089),.024,.037,m.dark,q,(A,0,0),n=16)
    k.cyl('Sleeve end',(3.09,.573,.089),.0245,.009,m.cut,q,(A,0,0),n=12)
    for s in (-1,1):
        k.cyl('Flange bolt',(3.076,.638,.052+s*.041),.009,.012,m.casting,q,(0,A,0),n=6)
    pts=[(3.218,y,-.157),(3.218,y,-.173),(3.214,.206,-.192),
         (3.207,.242,-.206),(3.202,.303,-.190),(3.198,.393,-.152),
         (3.197,.428,-.138),(3.175,.516,-.149),(3.155,.602,-.190)]
    cable(k,q,'Ignition lead',pts,.008,m.sleeve)
    # Spring return into the open throat leaves the moving half clear.
    blade=k.box('Guillotine',(3.205,y-.0011,.089),(.040,.0016,.037),m.steel,q,bevel=.00045)
    @base.on_shot
    def fire(sid):
        blade.animation_data_clear()
        blade.location.x=3.205
        if sid!='S6': return
        for offset,x in ((-1.,3.205),(-.55,3.205),(0.,3.176),(.17,3.176),(1.4,3.205)):
            blade.location.x=x
            blade.keyframe_insert('location',index=0,frame=base.EJECT+offset)
        base.linear(blade)


def saddle(k,q,m,i):
    # Running faces are 4 mm outside the knee's sides. The back of the
    # receiver is the shared Ejection spring block buried in the wall.
    k.box('Reinforcing plate',(3.257,0,-.128),(.014,.334,.530),m.channel,q,bevel=.004)
    k.box('Trunnion saddle',(3.253,0,.035),(.011,.182,.107),m.brushed,q,bevel=.004)
    k.box('Bearing strip',(SEAT_R+.00088,0,.047),(.0014,.121,.053),m.steel,q)
    wear(k,q,'Rubbed bearing',SEAT_R+.000065,.003,.046,.105,.054,m.dark,i+SEED)
    edge=3.218 if i==LADDER else 3.186
    for sign in (-1,1):
        h=.026 if (i,sign) in TALL_TABS else 0.
        y=sign*(SHOE_W*.5+.004+.015)
        k.box('Clevis ear',((3.256+edge)/2,y,-.021+h*.5),(3.256-edge,.030,.205+h),
              m.alloy if h else m.casting,q,bevel=.007)
        k.box('Gusset',(3.240,y,-.179),(.028,.018,.155),m.tin,q,(0,-.13,0),bevel=.006)
        k.cyl('Guide roller',(edge+.018,y,.055+h),.018,.031,m.cut,q,(A,0,0),n=16)
        k.cyl('Clevis lock',(edge+.018,y+sign*.019,.055+h),.014,.010,m.dark,q,(A,0,0),n=6)
    clevis_detail(k,q,m,i,edge)
    pin=base.part('Pin%d'%(i+1))
    pin.data.materials[0]=m.steel
    # Pin stroke is keyed in base. Its narrow bore opens to the well.
    k.cyl('Draw bush',(3.264,0,.115),.0165,.033,m.anod,q,n=20)
    k.cyl('Draw pin cap',(0,0,.056),.016,.008,m.cut,pin,n=16)
    if i in WITNESS_PINS:
        arc(k,pin,'Pin witness',.01525,A*i+pi,3.55,.041,.0055,m.hot)
    seat_back(k,q,m,i)


def seat_back(k,q,m,i):
    """A shallow stamped channel under the saddle. Return the two legs
    beside the guide rails and taper the reinforcement into the shell."""
    vv=[]; ff=[]; ids=[]
    # Recess below split thrust plate, two lock tabs alongside the guides.
    k.box('Jack recess',(3.249,0,-.096),(.005,.157,.153),m.gasket,q,bevel=.002)
    for s in STRAP_SIDES:
        # The heel of the electrical box sits on the port side.
        z0=-.194 if s==-1 and i!=LADDER else -.39
        edge=.165 if s<0 or i!=CUTTER_AT else .14
        f=m.brushed if (i+s)%3 else m.anod
        k.box('Rail seat',(3.245,s*(edge-.017),(.12+z0)*.5),
              (.018,.049,.12-z0),f,q,bevel=.005)
        for z in (.086,z0+.04):
            u=s*(edge-.015)
            k.cyl('Seat bolt land',(3.234,u,z),.019,.006,m.dark,q,(0,-A,0),n=10)
            k.cyl('Seat bolt',(3.227,u,z),.013,.013,m.cut,q,(0,-A,0),n=6)
        # Blank is bent from one strip, with a wider foot at the clamp.
        if s<0 and i!=LADDER: continue
        for j,(z,dx,outer) in enumerate(((-.104,.013,.122),(-.147,.028,.126),
                                        (-.241,.027,.130),(-.331,.024,.125),
                                        (-.411,.018,.094),(-.470,.008,.074),
                                        (-.485,.003,.058))):
            offset=len(vv)
            for y,d in ((.048,-.004),(.058,dx-.005),(.062,dx),(.071,dx),
                        (outer-.011,.012),(outer,.010),(outer,-.009)):
                vv.append((3.254-d,y*s,z))
            if j:
                for n,mi in enumerate((2,0,1,3,1,0)):
                    a=offset+n
                    face=(a-7,a,a+1,a-6)
                    ff.append(face if s<0 else face[::-1])
                    ids.append(mi)
    ob=k.mesh('Jack web',vv,ff,m.tin,q)
    for mat in (m.anod,m.dark,m.casting if i==1 else m.brushed): ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index',ids)
    # At the far end the bent return lands in the liner, behind the case.
    k.box('Jack foot',(3.255,0,-.437),(.034,.189,.118),m.web,q,bevel=.012)
    k.box('Rod stop',(3.247,0,-.470),(.024,.122,.035),m.alloy,q,bevel=.006)


def spring(k,q,m,i):
    cap=(m.alloy,m.brushed,m.casting,m.tin)[i]
    k.box('Case spine',(3.248,0,-.293),(.032,.130,.217),m.tin,q,bevel=.008)
    # The top ladder rung sweeps to radius 3.213. The forward cartridge
    # uses a narrow guide, offset from the centre of the two pressure pads.
    compact=i==LADDER
    scale=.51 if compact else 1.
    dx=.020 if compact else 0.
    barrel=turned(k,q,'Spring barrel',(X+dx,0,0),
           [(.029,-.449),(.043,-.424),(.044,-.405),(.044,-.399),(.041,-.394),
            (.041,-.158),(.045,-.152),(.045,-.138),(.041,-.135),(.041,-.119),
            (.045,-.114),(.045,-.105),(.039,-.100)],
           [m.tin,m.casting,m.cut,m.dark,cap,m.cut,m.anod,m.tin,m.dark,m.casting,m.alloy,m.cut])
    barrel.scale=(scale,scale,1)
    barrel_detail(k,q,m,i,X+dx,scale)
    head=base.part('Release%d'%(i+1))
    k.cyl('Guided piston',(dx,0,-.124),.018*scale,.210,m.dark,head,n=20)
    k.cyl('Spring crown',(dx,0,-.025),.036*scale,.012,m.oxide,head,n=20)
    k.box('Thrust yoke',(.012 if compact else -.001,0,-.018),(.031 if compact else .051,.116,.015),m.alloy,head,bevel=.004)
    for sign in (-1,1):
        k.box('Split shoe',(.007 if compact else -.004,sign*.035,-.006),(.019 if compact else .041,.043,.012),m.cut,head,bevel=.002)
    def helix(lift):
        points=[]
        for j in range(HELICES*STEPS+1):
            u=j/(HELICES*STEPS)
            a=tau*u*HELICES+i*.7
            points.append((X+dx+.0275*scale*cos(a),.0275*scale*sin(a),-.099+u*(.068+lift)))
        return line_geo(points,.0042*math.sqrt(scale),7)
    vv,ff=helix(0)
    ob=k.mesh('Captive spring %d'%(i+1),vv,ff,m.cut,q,True)
    return morph(ob,helix(base.SPRING_STROKE)[0],'Full lift')


def morph(ob,points,label):
    ob.shape_key_add(name='Rest')
    keys=ob.data.shape_keys
    keys.name=ob.name+' deformation'
    shape=ob.shape_key_add(name=label)
    for p,v in zip(shape.data,points): p.co=v
    return keys,shape


def loom(k,q,m,i):
    # Clipped insulation retains the small service loop formed on the pad.
    y=-.52-i*.043
    x=math.sqrt(3.215**2-y*y)
    k.box('Terminal strip',(x,y,-.402),(.076,.146,.095),m.casting,q,(0,0,-.17),bevel=.009)
    k.box('Terminal foot',(x+.038,y-.006,-.4),(.041,.178,.138),m.channel,q,(0,0,-.17),bevel=.006)
    # Separate dark seal and stamped lid on the exposed face of the box.
    k.box('Terminal lip',(x-.039,y+.007,-.402),(.006,.122,.079),m.dark,q,(0,0,-.17),bevel=.002)
    k.box('Loom lid',(x-.044,y+.008,-.402),(.008,.112,.068),
          m.brushed if i==1 else m.tin,q,(0,0,-.17),bevel=.002)
    for s in STRAP_SIDES:
        k.cyl('Lid bolt',(x-.049+s*.007,y+.008+.039*s,-.402),.009,.009,
              m.cut,q,(0,A,-.17),n=6)
    # Insulating boot on the incoming side of the terminal block.
    k.box('Cable boot',(x-.020,y-.073,-.390),(.044,.020,.068),
          m.gasket,q,(0,0,-.17),bevel=.006)
    for j in (-1,0,1):
        k.cyl('Cable gland',(x-.021,y-.085,-.390+j*.021),.0105,.016,
              m.anod,q,(A,0,-.17),n=10)
    compact=i==LADDER
    if compact:
        # Run through the shallow race behind the rail, then outboard of it.
        k.box('Harness block',(3.229,-.350,-.172),(.039,.061,.094),m.dark,q,(0,0,-.11),bevel=.006)
    else:
        k.box('Harness block',(3.220,-.119,-.218),(.064,.065,.094),m.dark,q,bevel=.008)
    for j,mat in enumerate((m.braid,m.sleeve)):
        start=(3.202,-.143,-.207-j*.023)
        if compact: start=(3.217,-.373,-.145-j*.022)
        end=(x-.021,y+.053,-.383-j*.021)
        cable1=sim.hang('MOUNTS_Signal loom %d.%d'%(i+1,j+1),start,end,
                        sag=LOOP_SAG[i]+j*.016,radius=.009-j*.002,
                        seed=SEED+3*i+j,kink=.011,material=mat,collection=k.collection)
        cable1.parent=q
        cable1.data.bevel_resolution=1
        for point in (start,end):
            k.cyl('Ferrule',point,.016,.039,m.anod,q,(A,0,0),n=12)


def cutter(k,q,m):
    # Shear throat is open inboard. Short upper end goes with Eagle.
    y=.199
    k.box('Cable cutter',(3.218,y,.064),(.057,.079,.130),m.casting,q,bevel=.009)
    k.box('Cutter anvil',(3.196,y,.089),(.015,.067,.067),m.dark,q,bevel=.004)
    k.cyl('Cartridge',(3.218,y,-.058),.027,.155,m.anod,q,n=20,bevel=.003)
    # Heat tint crosses the crimp lands in five uneven arcs.
    sleeve=k.empty('Sleeve datum',(3.218,y,0),parent=q)
    rng=Random(SEED+41)
    for j in range(FIRING_BANDS):
        z=-.004-.023*j
        k.cyl('Crimp land',(3.218,y,z),.0276,.003+j*.0008,m.anod,q,n=20)
        arc(k,sleeve,'Heat tint',.02795,pi+rng.uniform(-.7,.7),rng.uniform(2.8,4.7),z,
            rng.uniform(.005,.009),m.hot if j%3 else m.dark)
    k.box('Lead foot',(3.141,.638,.051),(.123,.074,.137),m.anod,q,bevel=.008)
    shear_detail(k,m,q,y)
    lm=radial(k,base.part('LM.Eagle'),'Flying disconnect',A*CUTTER_AT,0,Z-base.LM)
    k.box('Disconnect lug',(T-.016,.076,.054),(.024,.028,.047),m.tin,lm,bevel=.005)
    path=[(T-.016,.075,.050),(T-.014,.1,.065),(T-.011,.124,.082),
          (T-.009,.147,.089),(T-.009,y-.00002,.089)]
    flight=cable(k,lm,'Flying stub',path,.012,m.braid)
    flight.data.materials.append(m.anod)
    flight.data.polygons[-1].material_index=1
    k.cyl('Cut ferrule',(T-.009,.169,.089),.014,.027,m.tin,lm,(A,0,0),n=16)
    # Flush faces until the blade enters. The insulation draws back 2.28 mm
    # at the cut. Leave room for the width of the blade on the return stroke.
    path[-1]=(T-.009,y-.0023,.089)
    pinch,shape=morph(flight,line_geo(path,.012)[0],'Sleeve draw')
    @base.on_shot
    def pinch_sleeve(sid):
        pinch.animation_data_clear()
        shape.value=0.
        if sid!='S6': return
        for df,w in ((-1,0.),(-.55,0.),(-.25,1.),(1,1.)):
            shape.value=w
            shape.keyframe_insert('value',frame=base.EJECT+df)
        base.linear(pinch)
    return umbilical(k,q,m,y)


def umbilical(k,q,m,y):
    """A tinned overbraid, binding rings and seven insulated conductors.
    Bend the tangent of each segment. This keeps the neutral axis length
    fixed through recoil even though the flying end nearly doubles back."""
    from mathutils import Quaternion
    n=LEAD_STEPS
    sheath=n-5
    gland=Vector(GLAND)
    origin=[]
    for step in range(n+1):
        u=step/n
        # Straight run at both crimps, a touch of built-in slack in between.
        a=base.ease((u-.12)/.76)
        origin.append(Vector((gland.x+(T-.009-gland.x)*a,
                              gland.y+(y-gland.y)*u,.089+.027*sin(pi*a)**2)))
    axis=Vector((cos(.59),0,-sin(.59)))
    spans=[b-a for a,b in zip(origin,origin[1:])]
    def bend(w):
        path=[gland]
        for i,d in enumerate(spans):
            rot=Quaternion(axis,w*2.64*(i+.5)/n)
            path.append(path[-1]+rot@d)
        return path
    # Compression braid relieved in front of the shear plane, tinned ends
    # peel apart slightly when released from their sleeve.
    slots=[m.braid,m.sleeve,m.cut,m.oxide,m.dark,m.alloy,m.hot,m.warm]
    def surface(w):
        path=bend(w)
        vv,ff=line_geo(path[:sheath+1],.0168,10)
        bands=[0]*sheath
        for i in (3,4,13,14,24,25,sheath-4): bands[i]=1
        for i in (1,2,12,26,sheath-3,sheath-2): bands[i]=5
        bands[-1]=3
        ids=[v for v in bands for _ in range(10)]+[4,4]
        # Raised swage at the end of the overbraid.
        for i in range(sheath-3,sheath+1):
            for j in range(10*i,10*i+10):
                vv[j]=path[i]+(Vector(vv[j])-path[i])*(1.18 if i<sheath else .91)
        for core in range(7):
            angle=(core-1)*tau/6
            curve=[]
            for seg in range(sheath-1,n+1):
                t=max(0,(seg-sheath)/(n-sheath))
                rot=Quaternion(axis,w*2.64*seg/n)
                # Fan is carried by the end tangent, not aligned to world axes.
                radius=0 if not core else .008+t*t*base.ease(w/.90)*(.024+.009*sin(2.1*core))
                az=angle+.32*t*w*sin(core)
                shift=rot@Vector((cos(az)*radius,0,sin(az)*radius))
                curl=rot@Vector((0,base.ease(w)*t*t*.006*(core%3),0))
                curve.append(path[seg]+shift+curl)
            v,f=line_geo(curve,.00385,6)
            offset=len(vv)
            ff.extend(tuple(offset+j for j in face) for face in f)
            vv.extend(v)
            ids.extend([(0,7,4,1,5,7,3)[core]]*(len(f)-2)+[4,2])
        return vv,ff,ids
    vv,faces,ids=surface(0)
    ob=k.mesh('Severed lead',vv,faces,slots[0],q,True)
    for mat in slots[1:]: ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index',ids)
    ob.shape_key_add(name='Before cut')
    keys=ob.data.shape_keys
    keys.name=ob.name+' recoil'
    keys.use_relative=False
    for step in range(1,FLEX_KEYS+1):
        block=ob.shape_key_add(name='Flex %02d'%step,from_mix=False)
        vv=surface(step*MAX_FLEX/FLEX_KEYS)[0]
        block.data.foreach_set('co',[x for v in vv for x in v])
    return keys


def motion(coils,lead):
    @base.on_shot
    def release(sid):
        for keys,shape in coils:
            keys.animation_data_clear()
            shape.value=0
        lead.animation_data_clear()
        lead.eval_time=0
        if sid!='S6': return
        for df in range(-1,17):
            f=base.EJECT+df
            u=min(1.,base.extract(f)/base.SPRING_STROKE)
            for keys,shape in coils:
                shape.value=u
                shape.keyframe_insert('value',frame=f)
        # First the hard spring return, followed by the much softer flex
        # of the unsupported braid. Continue across the edit, 31 s later.
        for f in range(base.EJECT-1,218):
            t=max(0,f-base.EJECT)/base.FPS
            w=1-math.exp(-5*t)*(cos(9*t)+5/9*sin(9*t))
            w+=.129*base.ease(t/.67)*math.exp(-.034*t)*sin(4.68*t+.71)
            lead.eval_time=lead.key_blocks[-1].frame*w/MAX_FLEX
            lead.keyframe_insert('eval_time',frame=f)
        base.linear(lead)
        for keys,shape in coils:
            base.linear(keys)


def skin_plate(k,p,name,material,a,z,width,height,depth,corner=.025,*,base_r=WALL-.001,
               bevel=.002,skew=0.,bank=0.):
    """Light-gauge doubler curved to the skin, clipped corners and one
    small return. Thickness is radial. Distances along the hoop in metres."""
    # Transverse stations, including the ends of the chamfered corners.
    c=min(corner,.36*min(width,height))
    n=max(1,int((width-2*c)/.078)+1)
    outer=[-.5*width]+[-.5*width+c+(width-2*c)*i/n for i in range(n+1)]+[.5*width]
    vv=[]; ff=[]
    def point(s,t,r):
        th=a+(s+skew*t)/WALL
        return (r*cos(th),r*sin(th),z+t+bank*s)
    for j,s in enumerate(outer):
        end=j in (0,len(outer)-1)
        for r,b in ((base_r,0.),(depth-bevel,0.),(depth,bevel)):
            w=s if not end else s-math.copysign(b,s)
            h=height*.5-b-(c if end else 0.)
            vv.extend((point(w,-h,r),point(w,h,r)))
        if j:
            for h in (0,2):
                i=6*(j-1)+h
                ff.extend(((i,i+6,i+8,i+2),(i+1,i+3,i+9,i+7)))
            i=6*(j-1)
            ff.extend(((i+4,i+10,i+11,i+5),(i+1,i+7,i+6,i)))
    for j in (0,2):
        ff.append((j,j+2,j+3,j+1))
        i=len(vv)-6+j
        ff.append((i,i+1,i+3,i+2))
    return k.mesh(name,vv,ff,material,p)


def rivets(k,p,name,positions,mat,n=8):
    """Batch low-profile lockbolt collars about radial axes."""
    vv=[]; ff=[]
    for a,z,r,w,h in positions:
        off=len(vv)
        for x,y in ((r-.001,w),(r+h,.79*w)):
            for j in range(n):
                tangent=y*cos(tau*j/n)
                vv.append((x*cos(a)-tangent*sin(a),x*sin(a)+tangent*cos(a),z+y*sin(tau*j/n)))
        for j in range(n):
            u=off+j; v=off+(j+1)%n
            ff.append((u,v,v+n,u+n))
        ff.append(tuple(range(off+n,off+2*n)))
        ff.append(tuple(reversed(range(off,off+n))))
    return k.mesh(name,vv,ff,mat,p)


def outer_seams(k,p,m,rng):
    # The four sector joints fade into their own paint at normal incidence.
    # Avoid a second band of bright metal competing with the IU hardware.
    fasteners=[]; screws=[]
    for i in range(STATIONS):
        a=A*(i+.5)
        zc=(Z0+Z1)/2
        skew=rng.uniform(-.001,.001)
        skin_plate(k,p,'Sector lap',m.warm if i!=3 else m.cool,a,zc-.018,.089,
                   Z1-Z0-.127,3.305,.014,skew=skew)
        skin_plate(k,p,'Bond line',m.sealing,a-.0115,zc-.018,.012,Z1-Z0-.136,
                   3.306,.003,base_r=3.303,bevel=.00065,skew=skew)
        # Intermittent end screws, not a full-height row.
        for y in (-.024,.025):
            for z in (Z0+.137,Z0+.218,Z1-.265,Z1-.351):
                fasteners.append((a+y/WALL,z,3.305,.009,.0025))
        for side,s in enumerate(HINGES):
            h=i*A+s
            n=2*i+side
            skin_plate(k,p,'Seat bedding',m.sealing,h,Z1-.239,.241,.355,3.304,.053,
                       bank=(-.014,.011,.006,-.009)[i])
            skin_plate(k,p,'Hinge spreader',m.cool if n in (1,6) else m.warm,
                       h,Z1-.231,.223,.344,3.310,.05)
            skin_plate(k,p,'Reinforcement',m.paint,h,Z1-.265,.172,.185,3.313,.023,
                       base_r=3.309)
            for y in (-.071,.071):
                screws.append((h+y/WALL,Z1-.347,3.313,.010,.004))
        # Longitudinal load path behind each ejection station.
        a=i*A
        skin_plate(k,p,'Pin cover land',m.warm,a,Z1-.259,.349,.377,3.306,.059)
        skin_plate(k,p,'Pin cover',m.cool if i in COOL_COVERS else m.paint,
                   a,Z1-.237,.291,.310,3.312,.044,base_r=3.305,bevel=.004)
        for s in (-1,1):
            for z in (Z1-.161,Z1-.322):
                fasteners.append((a+.119*s/WALL,z,3.312,.011,.004))
        # Small spring access plug, with an offset split socket.
        seat=radial(k,p,'Flush plug %d'%(i+1),a,3.311,Z1-.238)
        k.cyl('Plug land',(0,0,0),.052,.005,m.caulk,seat,(0,A,0),n=24)
        k.cyl('Plug',( .006,0,0),.043,.009,m.warm,seat,(0,A,0),n=24)
        k.box('Keyway',(.011,.003,0),(.002,.037,.008),m.tin,seat,(.241*i,0,0))
        if i in (0,3):
            # Key left a short wipe around the perimeter of the insert.
            vv=[]; ff=[]
            for j in range(20):
                t=j/19
                angle=.9*i-.32+2.18*t
                r=.031+.002*sin(3*angle)
                w=(.0016+.0013*sin(16*angle))*(.12+.88*sin(t*pi))
                for radius in (r-w,r+w):
                    vv.append((.01076,radius*cos(angle),radius*sin(angle)))
                if j: ff.append((2*j-2,2*j-1,2*j+1,2*j))
            k.mesh('Socket wipe',vv,ff,m.tin,seat)
            k.box('Lacquer',(.011,.043,-.008),(.0018,.015,.008),m.sleeve,seat,(-.23,0,0))
    rivets(k,p,'Painted collars',fasteners,m.caulk)
    rivets(k,p,'Hinge fasteners',screws,m.tin)


def sector_finish(p,m):
    """Adjacent skin quadrants saw the paint booth at different times.
    Keep the joints under their real lap strips, the rest uninterrupted."""
    shell=base.part('Collar').data
    for label,color in (('Axial enamel','DFDFD7'),('Cream enamel','E4DECF')):
        mat=m.paint.copy()
        mat.name='MOUNTS_'+label
        for node in mat.node_tree.nodes:
            if node.type=='RGB':
                node.outputs[0].default_value=shared._rgba(color)
        shell.materials.append(mat)
    for f in shell.polygons:
        a=math.atan2(f.center.y,f.center.x)
        f.material_index=(1,0,0,2)[math.floor(a/A+.5)%4]


def shear_seats(k,p,m):
    """Short doublers carry the cord releases. Two are cross-bonded to
    outboard terminals. The free span of each jumper retains its pad bend."""
    anchors=[]; heads=[]
    for i in range(STATIONS):
        a=A*(i+.5)
        z=Z1-.209
        skin_plate(k,p,'Fuse seal',m.sealing,a,z,.258,.304,3.309,.054)
        skin_plate(k,p,'Fuse backing',m.cool if i==3 else m.warm,
                   a,z+.003,.238,.291,3.314,.048)
        for s in STRAP_SIDES:
            anchors.append((a+.077*s/WALL,z-.102,3.314,.014,.005))
        if i not in (1,3): continue
        d=1 if i==3 else -1
        off=.217*d
        # Grounding lug with a locking collar and a pliable tinned strap.
        b=a+off/WALL
        skin_plate(k,p,'Terminal bedding',m.sealing,b,z-.202,.112,.197,
                   3.304,.033,bank=.021*d)
        skin_plate(k,p,'Terminal foot',m.warm,b,z-.202,.103,.186,
                   3.313,.03,bank=.021*d)
        heads.append((b,z-.258,3.313,.012,.004))
        q=radial(k,p,'Earth bond',a,WALL,z)
        turned(k,q,'Bond post',(.004,off,-.168),
               [(.035,0),(.036,.012),(.031,.015),(.019,.016),(.019,.035),(.012,.038)],
               [m.tin,m.alloy,m.dark,m.oxide,m.cut],14,(0,A,0))
        k.cyl('Bond nut',(.046,off,-.168),.019,.012,m.alloy,q,(0,A,0),n=6)
        pts=[(.052,.13*d,.062),(.065,.159*d,.034),(.069,.168*d,-.019),
             (.058,.174*d,-.064),(.044,.189*d,-.119),(.033,off,-.168)]
        cable(k,q,'Bond wire',pts,.009,m.tin)
        k.rod('Bond swage',pts[0],pts[1],.016,m.oxide,q)
        k.rod('End sleeve',pts[-2],pts[-1],.013,m.cut,q)
    rivets(k,p,'Doubler heads',anchors,m.tin)
    rivets(k,p,'Terminal screws',heads,m.sealing)


def paint_land(k,p,m):
    """Masked return along the release band. Vary the land under the
    seam instead of altering the common S-IVB row of fasteners."""
    rng=Random(SEED+33)
    heads=[]
    for i in range(STATIONS):
        a=A*i
        # Keep the small gaps behind both hinge beds and the pin covers.
        for sign in STRAP_SIDES:
            for start,stop in ((.059,.198),(.281,.728)):
                width=(stop-start)*WALL
                mid=a+sign*(start+stop)*.5
                h=rng.uniform(.057,.076)
                skin_plate(k,p,'Return undercoat',m.caulk,mid,Z1-.104-h/2,
                           width,h,3.3028,.013,bevel=.0009,bank=rng.uniform(-.002,.002))
                skin_plate(k,p,'Rolled paint',m.warm if (sign>0 or i==1) else m.cool,
                           mid,Z1-.099-h/2,width-.009,h-.004,3.3045,.009,
                           base_r=3.302,bevel=.0008)
                for u in (-1,1):
                    heads.append((mid+u*(width/2-.037)/WALL,Z1-.123,3.304,.011,.0025))
    rivets(k,p,'Seal fasteners',heads,m.sealing)
    # A pair of small instrument access plates tucked below the load path.
    for i,(deg,height,w,h,bank) in enumerate(((-69, .672,.194,.222,-.019),
                                             (-13.75,.95,.182,.148,.015))):
        a=radians(deg)
        z=Z1-height
        skin_plate(k,p,'Service seal',m.sealing,a,z,w+.016,h+.013,3.3026,.036,bank=bank)
        skin_plate(k,p,'Service cover',m.cool if i else m.warm,a,z,w,h,3.308,.033,bank=bank)
        seat=radial(k,p,'Cover insert',a,3.307,z)
        turned(k,seat,'Recessed catch',(0,0,.011),
               [(.046,-.002),(.045,.003),(.033,.004),(.031,.001),(.024,.002),(.021,.007)],
               [m.warm,m.caulk,m.tin,m.sealing,m.alloy],18,(0,A,0))
        k.box('Turn catch',(.007,0,.011),(.003,.032,.008),m.dark,seat,(.63-1.06*i,0,0))
        screws=[(a+u*(w/2-.032)/WALL,z+v*(h/2-.033),3.307,.009,.003)
                for u in STRAP_SIDES for v in STRAP_SIDES]
        rivets(k,p,'Captive screws',screws,m.tin)
        if not i:
            skin_plate(k,p,'Touch up',m.cool,a+.023,z-.102,.082,.039,
                       3.309,.004,bank=-.14,bevel=.0008)


def rim_clips(k,p,m):
    """Local keepers bridging the seal and skin. Fit the gaps in the stud
    belt on the shared transverse flange, leaving its fasteners exposed."""
    pitch=tau/184
    rng=Random(SEED+409)
    for i in range(4):
        for step in ((-3,3,4) if i in (0,3) else (-4,-3,3)):
            a=(i+.5)*A+step*pitch
            q=radial(k,p,'Seal clip',a,WALL,Z1)
            width=rng.uniform(.021,.031)
            tail=rng.uniform(.153,.192)
            # Folded sheet in radial section, toe seated against the shell.
            path=[(.003,-tail),(.004,-.124),(.012,-.107),(.031,-.087),
                  (.032,-.050),(.026,-.039),(.020,-.037)]
            vv=[]; ff=[]; ids=[]
            for j,(x,z) in enumerate(path):
                w=width*(.69 if j==0 else 1.)
                vv.extend((x+u,s*w,z) for u in (-.003,.002) for s in STRAP_SIDES)
                if j:
                    v=j*4
                    for l,h in ((0,2),(2,3),(3,1),(1,0)):
                        ff.append((v-4+l,v-4+h,v+h,v+l))
                        ids.append(0 if l==2 else 1)
            ff.extend(((0,1,3,2),(24,26,27,25))); ids.extend((1,1))
            ob=k.mesh('Clip return',vv,ff,m.cool if abs(step)==3 else m.tin,q)
            ob.data.materials.append(m.anod)
            ob.data.polygons.foreach_set('material_index',ids)
            k.cyl('Clamp screw',(.008,0,-tail+.023),.010,.011,m.tin,q,(0,A,0),n=6)
            k.box('Clip recess',(.034,0,-.068),(.002,.021,.018),m.dark,q,bevel=.00065)


def access_hardware(k,p,m,i,a,z,w,h,bank):
    """Large closeouts have a retained hinge and two captive slotted catches."""
    y=-w*.5
    q=radial(k,p,'Cover hinge %d'%i,a+y/WALL,3.307,z+y*bank)
    k.cyl('Hinge wire',(.003,0,0),.004,.133,m.tin,q,n=10)
    for j in range(5):
        u=(j-2)*.025
        s=1 if j%2 else -1
        k.cyl('Hinge leaf',(.004,0,u),.007,.023,m.warm if s>0 else m.caulk,q,n=10)
        k.box('Lip',(.001-.003*(s<0),s*.011,u),(.004+.004*(s<0),.018,.023),
              m.paint,q,bevel=.001)
    for s in (-1,1):
        y=w*.5-.036
        q=radial(k,p,'Cover lock %d'%i,a+y/WALL,3.307,z+(h*.5-.032)*s+bank*y)
        turned(k,q,'Turn fastener',(0,0,0),
               [(.018,-.001),(.017,.001),(.013,.002),(.011,.001),(.010,.0035),(.008,.0045)],
               [m.caulk,m.casting,m.tin,m.dark,m.cut],16,(0,A,0))
        k.box('Turn slot',(.0045,0,0),(.001,.015,.0032),m.dark,q,(.16*i-.73*s,0,0))
    if i==0:
        # A touch of witness lacquer where the slot meets the rim.
        k.box('Torque mark',(.0033,.009,-.008),(.002,.009,.0035),m.sleeve,q,(-.73,0,0))


def inspection(k,p,m):
    # A local closeout and a smaller companion on the service side.
    # Only a small temperature shift between paint batches.
    screws=[]
    for i,(angle,z,w,h,bank) in enumerate(ACCESS_COVERS):
        a=radians(angle)
        skin_plate(k,p,'Closeout gasket',m.caulk,a,Z0+z,w+.018,h+.018,3.303,.039,bank=bank)
        skin_plate(k,p,'Inspection cover',m.cool if i==2 else m.warm,a,Z0+z,w,h,
                   3.307,.036,base_r=3.302,bank=bank)
        for sy in (-1,1):
            if sy==1 and i in HINGED_COVERS: continue
            for sz in (-1,1):
                y=(w*.5-.036)*sy
                screws.append((a+y/WALL,Z0+z+(h*.5-.032)*sz+y*bank,3.307,.009,.0027))
        if i in HINGED_COVERS:
            access_hardware(k,p,m,i,a,Z0+z,w,h,bank)
        if i==0:
            skin_plate(k,p,'Edge sealer',m.paint,a+.014,Z0+z-h*.5,.092,.039,
                       3.308,.005,bevel=.0006,bank=-.091)
    rivets(k,p,'Cover screws',screws,m.anod)


def latch_wings(k,p,m,i):
    """Broken seal at the four sector corners, with an open-backed cam."""
    a=A*(i+.5)
    # A low dark vee and two short faceted lips. Nothing above HINGE.
    skin_plate(k,p,'Detonator bedding',m.dark,a,Z1-.115,.39,.174,3.337,.059)
    q=radial(k,p,'Latch shield %d'%(i+1),a,3.334,Z1)
    for sign in (-1,1):
        k.box('Folded flange',(.008,sign*.131,-.108),(.023,.059,.128),m.tin,q,
              (sign*.19,0,0),bevel=.009)
        k.cyl('Pocket',(.022,sign*.134,-.098),.018,.008,m.dark,q,(0,A,0),n=16)
        k.cyl('Lock bolt',(.029,sign*.134,-.098),.012,.009,m.cut,q,(0,A,0),n=6)
        k.box('Lift tab',(.024,sign*.104,-.031),(.053,.052,.041),
              m.casting,q,(0,0,sign*.14),bevel=.006)
    # Sheared end of the cord loop and a small strain relief.
    if i in (1,3):
        d=1 if i==3 else -1
        pts=[(.014,.142*d,-.132),(.037,.182*d,-.112),(.061,.199*d,-.078),
             (.072,.203*d,-.054),(.083,.198*d,-.040),(.084,.167*d,-.024),
             (.072,.139*d,-.026),(.041,.109*d,-.039)]
        cable(k,q,'Shear loop',pts,.006,m.sleeve)
        k.cyl('Loop gland',(.024,.143*d,-.122),.015,.031,m.cut,q,(0,A,0),n=12)


def back_of_latch(k,p,m,i):
    """A shallow capture recess and a lead from the inboard firing harness."""
    a=A*(i+.5)
    q=radial(k,p,'Seam release %d'%(i+1),a,3.25,Z1)
    k.box('Backing flange',(.003,0,-.167),(.036,.222,.199),m.web,q,bevel=.011)
    k.box('Latch back',(-.019,0,-.163),(.016,.191,.148),m.alloy,q,bevel=.006)
    k.box('Recess',(-.028,0,-.142),(.005,.134,.071),m.dark,q,bevel=.002)
    for side in (-1,1):
        z=-.139
        k.cyl('Inboard tie',(-.035,side*.044,z),.019,.015,m.tin,q,(0,-A,0),n=14)
        k.cyl('Inboard head',(-.043,side*.044,z),.013,.010,m.cut,q,(0,-A,0),n=6)
    k.box('Kick plate',(-.041,0,-.199),(.039,.176,.026),m.anod,q,(0,-.16,0),bevel=.004)
    k.cyl('Squib gland',(-.048,-.039,-.223),.021,.051,m.dark,q,n=18)
    k.cyl('Crimp terminal',(-.048,-.039,-.245),.017,.019,m.cut,q,n=12)
    # Leads turn under the loom as it goes past.
    end=-.051-.008*(i%2)
    pts=[(-.048,-.039,-.246),(-.049,-.041,-.273),(-.051,-.034,-.300),
         (-.052,-.016,-.322),(-.054,.013,-.339),(-.055,.056,-.351),
         (end,.094,-.37),(-.045,.114,-.389),(-.044,.121,-.430)]
    cable(k,q,'Latch jumper',pts,.008,m.sleeve)
    # Remnants of the folded cover of the severance channel. Still trapped
    # under the outboard clips. The leading edge stays aft of the cut.
    rng=Random(SEED+3*i)
    for side in (-1,1):
        h=rng.uniform(.148,.226)
        w=.026 if side==1 else .018
        v=[]; faces=[]
        for j in range(15):
            s=j/14.
            y=side*(.028+h*s)
            dr=rng.uniform(-.0015,.0015)
            t=-.0017-rng.uniform(.0,.0028)
            for b in range(3):
                x=.038+w*b/2+dr-y*y/(2*WALL)
                z=t-.002*(1+sin(5*s+1.14*b))
                if b==1: z=t
                v.append((x,y,z))
                if j and b:
                    k1=j*3+b
                    quad=(k1-4,k1-3,k1,k1-1)
                    faces.append(quad if side>0 else quad[::-1])
        k.mesh('Crushed seal',v,faces,m.anod if i in (1,2) else m.dark,q)


def paint_rolloff(mat):
    """Gentle longitudinal spray overlap and a slight waviness in the skin."""
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    bs=nodes.get('Principled BSDF')
    tex=nodes.new('ShaderNodeTexCoord')
    scale=nodes.new('ShaderNodeVectorMath')
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(4.6,4.6,1.17)
    link(tex.outputs['Object'],scale.inputs[0])
    noise=nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=1.
    noise.inputs['Detail'].default_value=3.3
    noise.inputs['Roughness'].default_value=.54
    link(scale.outputs[0],noise.inputs['Vector'])
    level=nodes.new('ShaderNodeMapRange')
    for j,x in enumerate((.22,.78,.815,1.094),1): level.inputs[j].default_value=x
    link(noise.outputs[0],level.inputs[0])
    multiply=nodes.new('ShaderNodeVectorMath')
    multiply.operation='SCALE'
    link(bs.inputs['Base Color'].links[0].from_socket,multiply.inputs[0])
    link(level.outputs[0],multiply.inputs['Scale'])
    link(multiply.outputs[0],bs.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.47
    bump.inputs['Distance'].default_value=.0036
    link(noise.outputs[0],bump.inputs['Height'])
    link(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    link(bump.outputs[0],bs.inputs['Normal'])
    for j,nd in enumerate((tex,scale,noise,level,multiply,bump)):
        nd.location=(-1380+j*200,-730)


def paint_skin(m):
    """Keep the flight enamel smooth, with slight spray and handling variation."""
    import craft
    craft.vary(m.paint,hue=.004,value=.088,rough=.092,scale=3.4,seed=ENAMEL_SEED)
    craft.vary(m.liner,hue=.012,value=.19,rough=.12,scale=2.4,seed=LINER_SEED)
    craft.vary(m.casting,hue=.008,value=.085,rough=.08,scale=14,seed=CAST_SEED)
    craft.vary(m.channel,hue=.009,value=.21,rough=.13,scale=5.6,seed=18)
    craft.vary(m.cut,hue=.006,value=.12,rough=.15,scale=7.,seed=29)


def ribs(k,p,m):
    """Seventy-two pressed stringers, returned flanges against the liner.
    A formed crown tapers into each hoop; shorten the exposed run there."""
    old=base.part('Longerons')
    old.hide_render=True
    vv=[]; ff=[]; idx=[]; locks=[]
    R=LINER_R
    cap=base.HINGE-.077
    z0=base.IU-.393
    rng=Random(SEED+27)
    for j in range(RIBS):
        a=tau*(j+.5)/RIBS
        load=j%9 in (0,8)
        w=(.019 if load else .0135)+rng.uniform(-.001,.001)
        crown=3 if load else rng.choice((1,1,1,1,4,4,5))
        shoulder=2 if load else rng.choice((1,2,3,6,6,6))
        land=rng.uniform(-.0013,.0013)
        offset=rng.uniform(-.0015,.0015)
        foot=cap+rng.uniform(-.004,.001)
        # y, inward offset from contact face. Chamfers catch grazing Sun.
        profile=[(-w-.027,-.001),(-w-.027,.004),(-w-.012,.004),
                 (-w-.009,.006),(-w-.003,.024),(-w,.027),
                 (w,.027),(w+.003,.024),(w+.009,.006),
                 (w+.012,.004),(w+.027,.004),(w+.027,-.001)]
        n=len(profile)
        for h,(z,t) in enumerate(((z0,.58),(z0+.069,1.),(cap-.086,1.),(foot,.70))):
            off=len(vv)
            for y,d in profile:
                r=R-(d+land*max(0,d)/.027)*t
                y+=offset*((z-z0)/(foot-z0)-.5)
                vv.append((r*cos(a)-y*sin(a),r*sin(a)+y*cos(a),z))
            if h:
                for u in range(n-1):
                    lo=off+u-n
                    ff.append((lo,lo+n,lo+n+1,lo+1))
                    idx.append((0,0,0,4,shoulder,crown,shoulder,1,0,0,0)[u])
        # Heads sit on the crown, facing inward.
        for z in (cap-.109,base.ADAPTER+.862):
            locks.append((a,z,R-.031-land,.010,.005))
    ob=k.mesh('Formed longerons',vv,ff,m.liner,p)
    for mat in (m.channel,m.anod,m.web,m.shadow,m.brushed,m.oxide): ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index',idx)
    rivets(k,p,'Web collars',locks,m.tin,6)


def hoop_lining(k,p,m):
    """Segmented slip covers where the liner meets the load hoop.
    A narrow strip of the shared bare flange shows beside each folded edge.
    Leave the saddle faces and the risers free of the overlaps."""
    vv=[]; ff=[]; ids=[]
    rng=Random(SEED+34)
    for run in range(8):
        # Ends land under the heavy pair of longitudinal ribs.
        z=86.52+rng.uniform(.002,.007)
        h=rng.uniform(.055,.063)
        cover=(0,1,2,0,0,1,0,2)[run]
        section=((3.257,0),(3.250,0),(3.249,.004),(3.249,h-.006),
                 (3.250,h-.002),(3.256,h))
        for j in range(37):
            a=(run+(j/36.))*tau/8
            wave=.00086*sin(19*a)+.00056*cos(31*a)
            for r,dz in section:
                vv.append((r*cos(a),r*sin(a),z+wave+dz))
            if not j: continue
            for n,mi in enumerate((3,4,cover,1,3)):
                v=len(vv)-12+n
                ff.append((v,v+1,v+7,v+6))
                ids.append(mi)
    ob=k.mesh('Inboard hoop overlaps',vv,ff,m.channel,p)
    for mat in (m.web,m.shadow,m.dark,m.brushed): ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index',ids)


def rim_returns(k,p,m):
    # Short inboard return over the transverse channel. Scallop around
    # each seat so a folded knee can rise without catching the lip.
    profile=[(3.257,-.069),(3.251,-.078),(3.226,-.078),
             (3.224,-.072),(3.224,-.031),(3.228,-.027),(3.242,-.027),
             (3.244,-.020),(3.256,-.019),(3.259,-.029)]
    vv=[]; ff=[]; mm=[]
    n=len(profile)
    for sector in range(STATIONS):
        first=len(vv)
        for j in range(97):
            a=sector*A+A*j/96
            w=base.ease((min(j,96-j)-3)/3.)
            for r,z in profile:
                r=r if r>=3.251 else 3.251+(r-3.251)*(.10+.90*w)
                vv.append((cos(a)*r,sin(a)*r,Z1+z))
            if j:
                t=first+(j-1)*n
                for u in range(n-1):
                    i=t+u
                    ff.append((i,i+1,i+1+n,i+n))
                    mm.append((0,1,2,3,2,4,5,2,0)[u])
    ob=k.mesh('Rim return',vv,ff,m.tin,p)
    for mat in (m.dark,m.cut,m.anod,m.warm,m.gasket): ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index',mm)


def perforated_tray(k,p,m,a,j):
    # Small three-hole bridge visible just inside the lip in AS11-36-5313.
    q=radial(k,p,'Web bridge %02d'%j,a,3.186,Z1-.112)
    vv=[]; ff=[]; idx=[]
    cells=3
    w=.045
    seg=24
    # Top, bottom, counterbore and wall for each of the three cells.
    for cell in range(cells):
        y=(cell-1)*2*w
        for i in range(seg):
            t=tau*i/seg
            c,s=cos(t),sin(t)
            hi=w/max(abs(c),abs(s))
            for r,z in ((hi,.007),(.030,.007),(.026,.003),(.026,-.012),(hi,-.012)):
                vv.append((r*c,y+r*s,z))
        for i in range(seg):
            u=(cell*seg+i)*5
            v=(cell*seg+(i+1)%seg)*5
            for d in range(4):
                ff.append((u+d,v+d,v+d+1,u+d+1))
                idx.append((0,1,2,2)[d])
            b=(i+.5)*tau/seg
            if abs(cos(b))>abs(sin(b)) or (sin(b)<0 and cell==0) or (sin(b)>0 and cell==2):
                ff.append((u+4,v+4,v,u));idx.append(1)
    ob=k.mesh('Lightened ledge',vv,ff,m.warm if j%3 else m.alloy,q)
    ob.data.materials.append(m.cut)
    ob.data.materials.append(m.dark)
    ob.data.polygons.foreach_set('material_index',idx)
    k.box('Ledge bracket',(.052,0,-.027),(.028,.27,.094),m.channel,q,bevel=.005)
    for side in (-1,1):
        k.box('Tray angle',(.008,side*.125,-.039),(.086,.016,.025),m.tin,q,
              (0,.60,0),bevel=.004)


def foil_materials():
    # Copy the two vehicle film shaders. Reuse the packed height image only.
    def material(src,name):
        m=base.part(src).data.materials[0].copy()
        m.name='MOUNTS_'+name
        # The narrow guards are folded over glass tape. Preserve broad
        # reflections on their ridges, keeping the sharper flecks on Eagle.
        nodes=m.node_tree.nodes
        bs=nodes.get('Principled BSDF')
        for nd in nodes:
            if nd.type=='BUMP': nd.inputs['Strength'].default_value*=.52
            if nd.type=='MAP_RANGE' and nd.outputs[0].is_linked:
                nd.inputs[3].default_value=.27
                nd.inputs[4].default_value=.48
        bs.inputs['Base Color'].default_value=shared._rgba(
            '956038' if name=='Bronze facing' else '888780')
        return m
    return material('LM.Diagonal','Bronze facing'),material('LM.Thermal sleeve.002','Nickel facing')


def wrinkled_guard(k,p,m,mat,a,z,length,h,seed,corner):
    """Film across neighbouring bays, tape pressed into the return.
    A pinched seam and an inturned free edge at one end of the sheet."""
    rng=Random(seed)
    nu,nv=int(length*39),13
    phi=rng.random()*2*pi
    vv=[]; ff=[]; idx=[]
    # Corner is -1 for the left end, +1 for the right.
    for i in range(nu+1):
        for j in range(nv+1):
            edge=i in (0,nu) or j in (0,nv)
            u=(i if edge else i+rng.uniform(-.34,.34))/nu
            v=(j if edge else j+rng.uniform(-.34,.34))/nv
            # A taped corner pulls diagonally towards the lower fastener.
            pull=.032*corner*v**2*(1-u if corner<0 else u)**5
            theta=a+(length*(u-.5)-pull)/3.22
            field=sin(v*pi)**.48
            r=3.227+.012*abs(cos(u*pi*length/.28+.43))**9
            r-=field*(.012+.006*sin(u*13+phi-v*5))
            r+=.006*cos(u*17+v*3+phi)*sin(v*9-u*24)
            r+=.003*sin(u*87+13*v)+rng.uniform(-.003,.003)
            tip=base.ease((v-.42)/.58)*base.ease(((u if corner>0 else 1-u)-.72)/.28)
            r-=.061*tip+.009*field*sin(6*u+4.5*v+phi)
            r-=.009*field*math.exp(-((u-.28*v-.36)/.061)**2)
            zz=z+(v-.5)*h+.008*sin(phi+u*9)-.052*tip+.006*sin(u*21+v*3.1)
            zz+=corner*.025*(u-.5)
            vv.append((cos(theta)*r,sin(theta)*r,zz))
            if i*j:
                t=(i-1)*(nv+1)+j-1
                if (j%3 or i%5):
                    ff.append((t,t+1,t+nv+2,t+nv+1))
                    idx.append(int(j==1 or i==1 or (j==nv and tip<.08)))
                else:
                    ff.extend(((t,t+1,t+nv+1),(t+nv+1,t+1,t+nv+2)))
                    idx.extend((0,0))
    ob=k.mesh('Heat shield lap',vv,ff,mat,p,True)
    ob.data.materials.append(m.foil)
    ob.data.polygons.foreach_set('material_index',idx)
    # The visible rolled edge has a foil/wire hem.
    cable(k,p,'Lifted hem',[vv[i*(nv+1)+nv] for i in range(nu+1)],.0035,m.anod,6)
    for i in (2,nu//2,nu-3):
        x,y,zz=vv[i*(nv+1)+1]
        t=math.atan2(y,x)
        q=radial(k,p,'Foil clip',t,3.236,zz)
        k.box('Fold at clip',(0,0,0),(.049,.047,.026),m.tin,q,(.1,0,0),bevel=.003)


def harness_ring(k,p,m):
    """Insulated squib lines in the first bay, clipped on the stringers.
    Individual looms return to the terminal at the far end of each run."""
    rng=Random(SEED+9)
    for station in range(STATIONS):
        a=A*station
        # Start at a cable tray beside a release assembly, finish in
        # the actual terminal at the following one.
        y=-.52-(station+1)%STATIONS*.043
        end=A+math.asin(y/3.215)-.018
        start=.186 if station==CUTTER_AT else (.138 if station==LADDER else .082)
        zbase=Z-.402
        center=Z-.093
        def harness_point(d,j):
            u=(d-start)/(end-start)
            s=base.ease((d-start)/.135)
            t=base.ease((d-end+.145)/.145)
            # Route around each fitting; sag slightly between saddles.
            z=center-.012*sin(17*d-.5*station)-.037*(1-s)-.016*u
            z-=.059*base.ease((u-.25)/.087)
            z-=.026*(1-cos(d*18))*.5
            z+=.006*sin(d*23+1.36*j)*sin(pi*u)**2
            z+=(j-1)*.022
            z=z*(1-t)+(zbase+.012+(j-1)*.021)*t
            r=3.211+.005*cos(17*d)+.0015*sin(31*d+2*j)+.003*cos(d*6+j*4)
            if station==1:
                for center_d,half in ((radians(10),.075),(radians(71.5),.122)):
                    r-=.059*base.ease((half+.065-abs(d-center_d))/.085)
            # After passing inboard of the shields, bend back into the boot.
            r+=(3.211-r)*base.ease((d-end+.056)/.051)
            return r,z
        angles=[start+(end-start)*u/128 for u in range(129)]
        for j,(radius,mat) in enumerate(((.009,m.sleeve),(.010,m.dark),(.006,m.anod))):
            pts=[]
            for d in angles:
                r,z=harness_point(d,j)
                pts.append((r*cos(a+d),r*sin(a+d),z))
            # Ease the change of plane at the stand-offs, keeping the ends
            # seated and both conductors routed together around the guards.
            v=[Vector(x) for x in pts]
            pts=[v[0]]+[b*.60+(a0+c)*.20 for a0,b,c in zip(v,v[1:],v[2:])]+[v[-1]]
            cable(k,p,'Firing circuit %d.%d'%(station+1,j+1),pts,radius,mat,6)
        # Woven bands go around the bundle between the fixed supports.
        for j,d in enumerate((.284,.376,.544,.766,.811,1.197)):
            d+=rng.uniform(-.015,.016)
            r,z=harness_point(d,1)
            q=radial(k,p,'Loom support',a+d,r,z)
            # Oval in section. A slight slant follows the hand wrap.
            cuff=k.cyl('Binding',(.0,0,0),.036,rng.uniform(.021,.033),
                       m.braid if j in (0,3) else m.oxide,q,
                       (A+rng.uniform(-.13,.13),0,0),n=12)
            cuff.scale.x=.48
        for idx,d in enumerate((start,.218,.4799,.6545,.9163,1.091,1.2654)):
            r,z=harness_point(d,1)
            q=radial(k,p,'Loom support',a+d,r,z)
            if idx==0:
                k.box('Bus socket',((3.264-r-.020)*.5,0,0),(3.264-r+.020,.121,.110),m.channel,q,bevel=.008)
                k.box('Insulator',(-.023,0,0),(.011,.099,.073),m.dark,q,bevel=.004)
                k.cyl('Harness ferrule',(.001,.049,0),.042,.056,m.anod,q,(A,0,0),n=16)
                continue
            # Deep enough to stand clear of the flange and meet the skin.
            k.box('Bond strap seat',((3.27-r+.010)*.5,0,0),(3.27-r-.010,.038,.137),m.web,q,bevel=.004)
            shift=rng.uniform(-.068,.068)
            k.box('Bond strap',(-.012,0,0),(.014,.024,.080),m.alloy if idx%3 else m.tin,
                  q,(shift,0,0),bevel=.005)
            for s in (-1,1):
                k.box('Bent ear',(.004,0,.041*s),(.038,.023,.008),m.tin,q,(shift,0,0))
                k.cyl('Strap rivet',(.011,0,s*.053),.008,.008,m.anod,q,(0,A,0),n=8)


def web_ties(k,p,m):
    """Pressed saddles cross the bright flange behind the spring bay."""
    # Inboard folded straps; the intervening bays have only two lockbolts.
    for j in range(RIBS):
        if j%9 not in (0,3,5,8): continue
        a=(j+.5)*tau/RIBS
        q=radial(k,p,'Formed tie',a,3.242,base.ADAPTER+.859)
        w=.103 if j%9 in (0,8) else .081
        k.box('Overlap',(.004,0,0),(.023,w,.082),m.channel,q,bevel=.006)
        k.box('Strap rib',(-.006,0,0),(.009,.034,.144),m.web,q,bevel=.003)
        for s in (-1,1):
            k.cyl('Shoulder',(-.009,.34*w*s,0),.009,.007,m.tin,q,(0,A,0),n=8)


def side_conduit(k,p,m):
    """Two shielded feeds descend from the trunk to the fixed instrument unit."""
    for a in map(radians,CABLE_RISERS):
        q=radial(k,p,'Fixed cable riser',a,3.213,Z)
        for j,mat in enumerate((m.dark,m.sleeve)):
            v=-.009+j*.021
            points=[(.002,.090+v,-.175),(.001,.041+v,-.179-j*.012),
                    (.000,.016+v,-.194-j*.012),(-.005,v,-.233),(-.002,v,-.346),
                    (.004,v,-.616),(-.004,v,-.926),(.003,v,-1.349),
                    (.002,v,-1.876),(.005,v,-2.33),(-.002,v,-2.831),(.002,v,-3.063)]
            cable(k,q,'Down lead',points,.011-j*.003,mat,7)
        k.box('Riser splice',(.022,.094,-.169),(.076,.093,.102),m.channel,q,bevel=.009)
        k.box('Bulkhead connector',(.016,.002,-3.074),(.076,.101,.069),m.tin,q,bevel=.008)
        for z in (-.33,-.625,-.959,-1.399,-1.812,-2.394,-2.933):
            k.box('Conduit stand',(.024,0,z),(.026,.096,.037),m.web,q,bevel=.005)
            k.box('Cable retainer',(-.010,0,z),(.018,.069,.025),m.tin,q,bevel=.006)
            for y in (-.034,.034):
                k.box('Folded return',(.004,y,z),(.031,.009,.026),m.channel,q,bevel=.002)


def separation_harness(k,p,m):
    """Shielded pair to the aft instrumentation connector. The forward
    plug is underneath the existing jumper from the anti-rotation latch.
    Strips of overbraid stop at the glands, retaining a small service loop."""
    for i in (1,2):
        a=(i+.5)*A+.037
        q=radial(k,p,'Separation pickup',a,3.198,Z)
        # Heavy contact plate sunk into the stringer, with an insulated
        # socket, dark lip and a tapered strain relief on its aft edge.
        k.box('Interconnect heel',(.046,0,-.189),(.053,.185,.180),m.channel,q,bevel=.009)
        k.box('Squib takeoff',(.004,0,-.194),(.069,.124,.122),m.shadow,q,bevel=.011)
        k.box('Splice lid',(-.031,0,-.187),(.013,.112,.092),m.brushed if i==1 else m.oxide,q,bevel=.005)
        for y in (-.036,.036):
            k.cyl('Keeper screw',(-.038,y,-.170),.010,.009,m.cut,q,(0,-A,0),n=8)
        turned(k,q,'Return throat',(-.006,0,-.305),
               [(.024,0),(.027,.013),(.032,.016),(.031,.028),(.042,.031),(.042,.063)],
               [m.gasket,m.alloy,m.anod,m.cut,m.tin],14)
        # Aft service access set astride the second transverse channel.
        side=1 if i==1 else -1
        x=-.008
        y=-.138*side
        z=-1.964
        k.box('Terminal doubler',(.04,y,z),(.054,.316,.267),m.web,q,bevel=.010)
        k.box('Junction gasket',(.014,y,z),(.026,.278,.231),m.dark,q,bevel=.009)
        k.box('Coupler box',(-.013,y,z),(.064,.258,.214),m.tin,q,bevel=.011)
        k.box('Stamped lid',(-.049,y,z),(.017,.227,.183),m.casting,q,bevel=.007)
        k.box('Cover channel',(-.058,y+.04*side,z),(.006,.064,.139),m.tin,q,bevel=.003)
        for s in STRAP_SIDES:
            for t in STRAP_SIDES:
                k.cyl('Flange screw',(-.059,y+s*.089,z+t*.067),.010,.008,m.dark,q,(0,-A,0),n=8)
            turned(k,q,'Bulkhead plug',(x,y+s*.058,z+.095),
                   [(.038,0),(.038,.025),(.034,.029),(.033,.052),(.021,.068),(.019,.080)],
                   [m.brushed,m.cut,m.anod,m.tin,m.dark],12)
        # Follow the wall loosely, changing the route at the hoop. Short
        # spans are clipped, the last two part to enter separate boots.
        for j,s in enumerate(STRAP_SIDES):
            lower=y+s*.058
            v=s*.014
            pts=[(-.006,v*.65,-.302),(-.005,v,-.34),(-.012,v,-.405),(-.010,v,-.478),
                 (-.001,v,-.588),(-.015,v-.004,-.727),(-.014,v-.005,-.822),(-.006,v,-.946),
                 (-.015,v,-1.078),(-.021,v-side*.011,-1.182),(-.029,v-side*.042,-1.276),
                 (-.019,v-side*.091,-1.369),(-.012,y+v,-1.476),
                 (-.016,y+v,-1.545),(-.044-.013*j,y+v*1.8,-1.625),
                 (-.048-.009*j,lower,-1.687),(-.030,lower,-1.734),(-.011,lower,-1.771),
                 (x,lower,z+.168)]
            cable(k,q,'Screened pair',pts,.011 if j==0 else .012,
                  m.screen if j and i==1 else m.dark,8)
            for u in (2,9,16):
                d=Vector(pts[u+1])-Vector(pts[u])
                k.rod('Banding',pts[u],Vector(pts[u])+d.normalized()*.025,.014,m.tin,q,n=8)
        for d,u in ((-.558,0),(-.951,0),(-1.49,y)):
            k.box('Clip foot',(.046,u,d),(.060,.123,.049),m.web,q,bevel=.004)
            k.box('Saddle',(-.026,u,d),(.013,.092,.031),m.anod,q,bevel=.005)
            for s in STRAP_SIDES:
                k.box('Ear',(.0,u+s*.038,d),(.054,.016,.026),m.brushed,q,bevel=.003)
        # Short folded return disappears into the feed-through.
        turned(k,q,'Feedthrough',(-.013,y+.05,z-.108),
               [(.029,-.052),(.038,-.043),(.038,-.018),(.032,-.007),(.036,.016)],
               [m.dark,m.anod,m.cut,m.brushed],12)
        cable(k,q,'Pigtail',[(-.013,y+.05,z-.15),(-.013,y+.05,z-.204),
              (-.008,y+.063,z-.250),(.006,y+.093,z-.280),(.041,y+.119,z-.296),
              (.059,y+.124,z-.296)],.018,m.oxide)
        k.cyl('Grommet',(.058,y+.124,z-.296),.038,.029,m.dark,q,(0,-A,0),n=14)


def liner_detail(k,p,m):
    ribs(k,p,m)
    hoop_lining(k,p,m)
    web_ties(k,p,m)
    harness_ring(k,p,m)
    side_conduit(k,p,m)
    separation_harness(k,p,m)
    rim_returns(k,p,m)
    for j,a in enumerate(BRIDGE_ANGLES):
        perforated_tray(k,p,m,radians(a),j+1)
    gold,nickel=foil_materials()
    wrinkled_guard(k,p,m,gold,radians(161.5),Z1-.353,.757,.302,SEED,-1)
    wrinkled_guard(k,p,m,nickel,radians(100),Z1-.365,.47,.276,SEED+1,1)


def grouped_hardware(k,p):
    """Bake bevels and join small fittings *within* each stationary assembly.
    No shared vehicle parts, animated objects, flexible lines or datums are
    collected. Set BATCH_HARDWARE=False for editing individual machined parts.
    """
    from collections import defaultdict
    batches=defaultdict(list)
    remove=set()
    base_groups={'Loom support':'Loom clips', 'Formed tie':'Transverse ties',
                 'Earth bond':'Bond jumpers','Cover insert':'Inspection locks',
                 'Separation pickup':'Separation monitors','Seal clip':'Seal retention',
                 'Foil clip':'Guard clips',
                 **{label+' '+str(i):'Access hardware' for label in ('Cover lock','Cover hinge')
                    for i in HINGED_COVERS}}
    receiver={
        'Clevis':('Clevis ear','Gusset','Guide roller','Clevis lock','Ear countersink',
                  'Raised bead','Hardened rail','Clevis taper','Draw bush'),
        'Case':('Barrel clamp','Saddle flange','Lug screw','Can nut','Can end','Case spine'),
        'Web':('Jack recess','Rail seat','Seat bolt land','Seat bolt','Jack foot','Rod stop','Jack web'),
        'Terminal':('Terminal strip','Terminal foot','Terminal lip','Loom lid','Lid bolt',
                    'Harness block','Loom backing','Ferrule',
                    'Cable boot','Cable gland'),
        'Cutter':('Anvil cheek','Anvil screw','Cutter bracket','Cutter anvil','Blade aperture',
                  'Breech socket','Firing plug','Cartridge','Crimp land'),
        'Gland':('Lead foot','Socket flange','Crimp sleeve','Sleeve end','Flange bolt')
    }
    prefix=k.prefix+'.'
    for ob in tuple(k.collection.objects):
        if ob.type!='MESH' or ob.data.shape_keys or ob.animation_data: continue
        if not ob.name.startswith(prefix) or not ob.parent: continue
        name=ob.name[len(prefix):].split('.')[0]
        q=ob.parent
        if q==p:
            if name in ('Hinge spreader','Reinforcement','Inspection cover','Closeout gasket',
                        'Fuse seal','Fuse backing','Seat bedding','Rolled paint','Return undercoat',
                        'Sector lap','Bond line','Detonator bedding','Pin cover land','Pin cover'):
                batches[(p,name+'s')].append(ob)
            continue
        if not q.name.startswith(prefix): continue
        assembly=q.name[len(prefix):]
        # The little support axes are construction aids only.
        label=assembly.split('.')[0]
        if label in base_groups:
            batches[(p,base_groups[label])].append(ob)
            remove.add(q)
        elif label.startswith('Receiver '):
            for group,parts in receiver.items():
                if name in parts:
                    batches[(q,group+' '+label[-1])].append(ob)
                    break
        elif label.startswith(('Axle carrier','Shear latch','Latch shield','Web bridge','Seam release',
                               'Flush plug','Fixed cable riser','Sleeve datum','Ejector rocker','Sliding roller')):
            batches[(q,assembly+' fittings')].append(ob)
    graph=bpy.context.evaluated_depsgraph_get()
    merged=[]
    for (parent,name),items in batches.items():
        if len(items)<2 and items[0].parent==parent: continue
        verts=[]; faces=[]; normals=[]; mats=[]; ids=[]
        for ob in items:
            ev=ob.evaluated_get(graph)
            me=ev.data
            matrix=ev.matrix_local.copy()
            if ob.parent!=parent: matrix=ob.parent.matrix_local@matrix
            nm=matrix.to_3x3().inverted().transposed()
            off=len(verts)
            verts.extend(matrix@v.co for v in me.vertices)
            slots=[]
            # Materials on evaluated meshes are temporary IDs. Link the database originals.
            for mat in ob.data.materials:
                if mat not in mats: mats.append(mat)
                slots.append(mats.index(mat))
            for poly in me.polygons:
                faces.append(tuple(u+off for u in poly.vertices))
                ids.append(slots[poly.material_index])
            normals.extend((nm@v.vector).normalized() for v in me.corner_normals)
        merged.append((parent,name,verts,faces,normals,mats,ids))
        remove.update(items)
    meshes={ob.data for ob in remove if ob.type=='MESH'}
    for parent,name,verts,faces,normals,mats,ids in merged:
        ob=k.mesh(name,verts,faces,mats[0],parent,True)
        for m in mats[1:]: ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',ids)
        ob.data.normals_split_custom_set(normals)
    bpy.data.batch_remove(ids=list(remove))
    bpy.data.batch_remove(ids=[me for me in meshes if not me.users])


def build():
    k=shared._Kit('MOUNTS_SLA')
    k.collection=base.collection('MOUNTS')
    p=base.part('SIVB.Datum')
    m=palette(k)
    collar(k,p,m)
    split_returns(k,p,m)
    paint_skin(m)
    paint_rolloff(m.paint)
    sector_finish(p,m)
    outer_seams(k,p,m,Random(SEED))
    shear_seats(k,p,m)
    paint_land(k,p,m)
    rim_clips(k,p,m)
    inspection(k,p,m)
    liner_detail(k,p,m)
    coils=[]
    followers=[]
    for i in range(STATIONS):
        q=radial(k,p,'Receiver %d'%(i+1),A*i,z=Z)
        for side in range(len(HINGES)):
            followers.append(hinge(k,p,m,i,side))
        latch(k,p,m,i)
        latch_wings(k,p,m,i)
        back_of_latch(k,p,m,i)
        saddle(k,q,m,i)
        coils.append(spring(k,q,m,i))
        loom(k,q,m,i)
        if i==CUTTER_AT: lead=cutter(k,q,m)
    motion(coils,lead)
    seat_motion(followers)
    if BATCH_HARDWARE:
        grouped_hardware(k,p)
