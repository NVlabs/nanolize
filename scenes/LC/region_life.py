"""C • Free ice. This is a pad-space effect with the same 48 Hz clock as shared.

The foreground plates are selected *launches*, never screen trajectories.
Changing an entry in PEELS changes the path of all the children of that plate.
All times are seconds from 09:32. The only frame conversion is at bake time.
"""
import math, random
from math import pi, tau, sin, cos
from mathutils import Euler, Vector, Quaternion
import bpy
import base as b
import shared as s
import region_life_crystal as ice
import region_life_batch as batch

SEED = b.SEED
PLATE_SEED = 33821
SPALL_SEED = 65123
CHIP_SEED = 97991
G = 9.80665
HZ = 48.
Z = Vector((0.,0.,1.))
# S-IC front: cell of s.ICE_BELTS[0], tick (within the release bin), impulse
# seed, width and height/width. These are the few plates that carry the cut.
PEELS = (
    (76329,-33,1831,1.071,.632), (90714,-35,2373,.76,.59),
    (128750,-34,4674,.96,.41), (131891,-33,1013,.90,.55),
    (83402,-34,673,.93,.34), (97826,17,833,1.05,.55),
    (60551,24,981,.94,.44), (46114,31,636,1.01,.37),
    (75999,120,1627,1.04,.63), (24444,141,4544,.95,.49),
    (92409,188,112,.98,.42), (62348,237,75,.92,.58),
    (50610,263,516,.90,.46), (81033,322,1455,.97,.39),
    # Shredding of the north face at the port. These are much smaller.
    (78805,171,3212,.48,.38), (86927,171,140,.48,.64),
    (87512,172,3294,.33,.62), (46990,188,1843,.38,.36),
    (88143,187,2911,.38,.55), (116247,187,3622,.24,.27),
)
# Long gossamer slivers seen edge-on late in the two close views.
SPLINTERS = (
    (14573,12,1387,.134,.20), (3965,24,104,.181,.36),
    (75745,13,46,.22,.23), (58866,26,2963,.115,.22),
    (94356,188,914,.061,.27), (126245,188,1841,.14,.19),
    (81289,203,3249,.11,.22), (81291,203,191,.312,.33),
)
# Angular impulse at the torn edge of the foreground slabs and one long sliver.
TURN_SEEDS=(2010,3351,772,1728)
SLIVER_TURN={7:1926}
DRY_HOAR=(3,7)
# Plate index and interval between release and break-off in seconds.
LAYERS = ((0,2.12),(1,2.195),(2,2.38),(15,1.44),(16,1.78))
# Children torn from the edges of plates. Counts include chips from joints below.
# Parent, age, duration of crumble, count, half-velocity scatter, largest fragment.
FALL = ((0,1.65,.54,33,1.65,.121), (1,1.89,.47,28,2.1,.084),
        (3,2.25,.42,18,2.81,.103), (14,1.06,.31,22,2.57,.093),
        (16,1.32,.52,21,1.81,.133))
# Cold joints. Downstream, port 4 sheds twice. Times are release, not arrival.
JOINTS = ((0,-1.02,.175,26),(0,-.57,.18,17),
          (4,2.51,.21,17),(4,2.76,.23,14),(5,2.02,.29,16))
IMPACTS = ((0,52),(1,39),(2,47),(3,62))
POWDER = ((0,2.31,95),(2,2.32,64),(3,2.33,53),(15,1.36,118),(16,1.37,89),(18,1.66,43),(19,1.91,24))
# Mesh sizes of the linked castings. LOCAL 0..7 are small and 8..15 broad.
WIDTHS = (.045,.054,.08,.11,.091,.063,.073,.089,.96,.79,1.03,.94,.67,.43,.33,.28)


class Flights:
    def __init__(self,col):
        self.col = col
        self.root = s.ice_shower('LIFE_Rime', count=b.ICE_COUNT, seed=SEED, **b.fx_args())
        self.lo = b.time_at(-.05)
        self.hi = b.time_at(b.N+1.05)
        self.cache = {}
        self.tracks = {}
        self.models = {}
        self.landings = {}
        self.dry = None
        self.packed = None
        self.mat = self.root.children[0].data.materials[0]
        ice.surface(self.mat)
        for mesh in sorted({o.data for o in self.root.children},key=lambda m:m.name):
            # Library meshes are shared by all pieces within a size family.
            index=int(mesh.name.split('.P')[-1].split('.')[0])
            ice.fracture(mesh,index,(.078,.29,.745)[index//6],(.007,.011,.016)[index//6])
        # Broad asymmetric slabs spinning in the slipstream once clear
        # of the lower tower. Start the small additional yaw at separation.
        for ob in self.root.children:
            if '.P15.' in ob.data.name and ob['release_T']>=6.8:
                _yaw(ob)
            # A torn corner makes two of the large near-side sheets roll
            # as well as tumble. Their centres follow the shared solution.
            elif ob.name.endswith('Chip00098'):
                _yaw(ob,-3.70,1.08)
            elif ob.name.endswith('Chip01398'):
                _yaw(ob,2.46,.28)
        self.small = []
        self.num = 0
        self.labels = {}

    def model(self,i):
        if i not in self.models:
            size = WIDTHS[i]
            if i in DRY_HOAR and self.dry is None:
                self.dry = s.rime('LIFE_Hoar')
                ice.surface(self.dry,porous=True)
            material=self.dry if i in DRY_HOAR else self.mat
            ob = s.frost_plate('LIFE_Cast%02d'%i,seed=PLATE_SEED+i,
                    size=(size,size*.58,min(.019,size**.68*.033)),material=material)
            self.models[i] = ob.data
            ice.fracture(ob.data,18+i,size,min(.019,size**.68*.033))
            bpy.data.objects.remove(ob,do_unlink=True)
        return self.models[i]

    def compact(self,ob):
        if self.packed is None:
            self.packed=s.rime('LIFE_Core')
            ice.root_ice(self.packed)
        ob.material_slots[0].link='OBJECT'
        ob.material_slots[0].material=self.packed

    def add(self,label,i,track,death,w,h,depth):
        if not track or track[0][0]>self.hi or (death is not None and death<self.lo): return
        birth = track[0][0]
        track = [a for a in track if self.lo-.055<=a[0]<=self.hi+.055]
        if len(track)<2: return
        data = self.model(i)
        name = 'LIFE_%s.%04d'%(label,self.num)
        self.num+=1
        self.labels[label]=self.labels.get(label,0)+1
        scale=_scale(i,w,h,depth)
        if i<8:
            self.small.append((i,track,birth,death,scale))
            return
        ob = bpy.data.objects.new(name,data)
        self.col.objects.link(ob)
        ob.parent=self.root
        ob.rotation_mode='QUATERNION'
        ob['release_T']=birth
        s._ice_keys(ob,track,death,1,b.N,b.RATE,b.T0,scale)
        if label.startswith('Peel') and death is not None:
            _shatter(ob,b.frame_at(birth),b.frame_at(death),scale)
        return ob


def _shatter(ob,on,off,scale):
    # Keep a slab whole until first contact. Clip to the shot handles AFTER
    # finding the contact time so a late impact cannot displace the end key.
    left,right=1.-.51,b.N+.51
    pulses=[left]+[f for f in (on,on+b.SLOW,off-.25,off) if left<f<right]+[right]
    values=[max(0.,min(1.,(f-on)/b.SLOW,(off-f)*4.)) for f in pulses]
    for fc in ob.animation_data.action.fcurves:
        if fc.data_path!='scale': continue
        keys=fc.keyframe_points
        keys.clear()
        keys.add(len(pulses)+2)
        for k,f,a in zip(keys,[.02]+pulses+[b.N+.98],[0.]+values+[0.]):
            k.co=(f,scale[fc.array_index]*a)
            k.interpolation='LINEAR'
        fc.update()


def _yaw(ob,rate=None,roll=0.):
    # The projecting corner of casting 15 kicks the wide end sideways.
    # Integrate on the common clock so the result is continuous across cuts.
    birth=ob['release_T']
    if rate is None:rate=random.Random(PLATE_SEED+ob['mask_vertex']).uniform(.87,1.04)
    action=ob.animation_data.action
    spin=[action.fcurves.find('rotation_quaternion',index=j) for j in range(4)]
    last=None
    for ks in zip(*(fc.keyframe_points for fc in spin)):
        age=max(0., b.time_at(ks[0].co.x)-birth)
        turn=math.log1p(.19*age)/.19
        q=Quaternion(tuple(k.co.y for k in ks)) @ Quaternion(Z,rate*turn)
        if roll: q=q @ Quaternion((0.,1.,0.),roll*turn)
        if last is not None and last.dot(q)<0.: q.negate()
        for k,u in zip(ks,q): k.co.y=u
        last=q
    for fc in spin: fc.update()


def _point(track,t):
    """Interpolate world position, velocity and rotation along a simulated path."""
    from bisect import bisect_right
    j=max(0,min(len(track)-2,bisect_right(track,t,key=lambda sample:sample[0])-1))
    a,p,q=track[j]
    c,r,s1=track[j+1]
    v=(Vector(r)-Vector(p))/(c-a)
    return Vector(p)+v*(t-a),v,q.slerp(s1,min(1.,max(0.,(t-a)/(c-a))))


def _angular_impulse(track,seed):
    rng=random.Random(seed)
    t0,_,q0=track[0]
    axis=q0 @ Vector((rng.uniform(-1.,1.),rng.uniform(-.3,.3),rng.uniform(-1.,1.))).normalized()
    speed=rng.uniform(6.8,12.3)
    twist=rng.uniform(-3.9,3.9)
    path=[]
    for t,p,q in track:
        spin=math.log1p(.19*(t-t0))/.19
        q=Quaternion(axis,spin*speed) @ q0 @ Quaternion((0.,1.,0.),spin*twist)
        if path and q.dot(path[-1][2])<0: q.negate()
        path.append((t,p,q))
    return path


def _scale(i,w,h,d):
    a=WIDTHS[i]
    return (w/a,d/min(.019,a**.68*.033),h/(a*.58))


def peeling(fx):
    _,n,rows,r,z0,z1=s.ICE_BELTS[0]
    for i,(cell,tick,seed,w,k) in enumerate(PEELS+SPLINTERS):
        if tick/HZ>fx.hi or tick/HZ+5.5<fx.lo: continue
        row,col=divmod(cell,n)
        track,death=s._ice_motion(random.Random(seed),0,tau*col/n,z0+(z1-z0)*row/rows,
                                  tick,w,fx.cache,math.ceil((fx.hi+.15)*HZ))
        if len(track)<2: continue
        if i<len(TURN_SEEDS): track=_angular_impulse(track,TURN_SEEDS[i])
        if i>=len(PEELS):
            j=i-len(PEELS)
            if j in SLIVER_TURN: track=_angular_impulse(track,SLIVER_TURN[j])
            fx.add('Needle',j,track,death,w,w*k,.0042+.01*w)
            continue
        variant=8+i%5 if i<14 else 13+i%3
        if i<len(TURN_SEEDS) and death is not None and death+1.35>=fx.lo:
            tail=track[-1][1]
            if abs(tail[2]-b.DECK_Z)<.55 and max(map(abs,tail[:2]))>=b.LINER:
                contact=_surface_contact(track,fx.model(variant),_scale(variant,w,w*k,.012+.008*w),None)
                if contact:
                    track,fx.landings[i],_=contact
                    death=track[-1][0]
        fx.tracks[i]=(track,death)
        ob=fx.add('Peel%02d'%i,variant,track,death,w,w*k,.012+.008*w)
        if ob:
            ob['mask_vertex']=cell
            ob['tank']='SIC'


def _free(fx,rng,t,p,v,q,w,spin,hull=None,life=6.,cap=None):
    """Spall flight with quadratic drag. Resolve the contact plane at subframes
    for pieces rebounding off the deck, and reject collisions with the rig.
    The rotational velocity loses energy to the air, with a slower precession.
    """
    axis=Vector([rng.uniform(-1.,1.) for i in range(3)]).normalized()
    twist=rng.uniform(-7.5,7.5)
    term=rng.uniform(25.,36.)*min(1.03,(w/.12)**.16)
    drag=G/(term*term)
    wind=Vector(b.WIND)+Vector((rng.uniform(-1.,1.),rng.uniform(-.88,.88),0.))
    death=None
    step=1./96.
    margin=.28*w
    keys=[]
    start=t
    ang=0.
    leaps=0
    def attitude():
        return Quaternion(axis,ang) @ q @ Quaternion((0.,1.,0.),twist*(t-start))

    limit=min(t+life,fx.hi+.1)
    for j in range(2+int((limit-start)/step)):
        ascent,R,inv,arms=s._ice_clock(round(t*HZ),fx.cache)
        c=inv @ (p-Z*ascent)
        r=math.hypot(c.x,c.y)
        h=c.z
        # The bodies, bells and blades move *up* through the falling fragments.
        u=(abs(c.x)+abs(c.y))*.707107
        side=abs(abs(c.x)-abs(c.y))*.707107
        if h>4.:
            safe=5.077-.30*min(5.78,max(0.,h-66.91))+margin
            if r<safe:
                normal=R @ Vector((c.x/r,c.y/r,0.))
                p=p+normal*(safe-r)
                v-=normal*(1.17*min(0.,normal.dot(v)))
        hit=(4.1<h<12.26 and math.hypot(u-4.62,side)<max(.47,2.47-.241*(h-4.1))+margin)
        hit|=(4.79<h<8.73 and side<.136+margin and 6.01-margin<u<9.61+margin)
        hit|=(0.<h<4.1 and math.hypot(u-4.62,side)<max(1.10,1.921-.287*h)+margin)
        hit|=(h< -2.5 and r<6.94+margin)
        # A shard loses energy to steel at its lowest corner. Keep the plane
        # out of the hardware test and never bounce from the open square.
        if hull is not None and p.z<b.DECK_Z+.84*w+.06:
            check=(p.x,p.y,max(p.z,b.DECK_Z+margin+.0001))
            hit|=s._ice_impact(check,margin,t,arms)
            up=attitude().inverted() @ Z
            support=hull @ tuple(up)
            landing=b.DECK_Z-float(support.min())
            if p.z<=landing:
                if not hit and v.z< -1.35 and leaps<2 and max(abs(p.x),abs(p.y))>b.LINER+margin:
                    p.z=landing
                    v.x*=.79
                    v.y*=.78
                    v.z*=-rng.uniform(.24,.44)
                    spin*=-.63
                    leaps+=1
                else:
                    hit=True
        elif cap and p.z>cap[0].z:
            # Locally resolve the cylindrical hood after a glancing impact.
            datum,tube_axis,radius,half=cap
            offset=p-datum
            along=offset.dot(tube_axis)
            if abs(along)<half+margin:
                hit|=(offset-tube_axis*along).length<radius+margin
        else:
            hit|=s._ice_impact(p,margin,t,arms)
        hit|=t>=start+life-step*.5
        if hull is not None or not j%2 or hit:
            turn=attitude()
            if keys and turn.dot(keys[-1][2])<0.: turn.negate()
            keys.append((t,tuple(p),turn))
        if hit:
            death=t
            break
        air=wind.copy()
        draw=min(1.,max(0.,1.-h/36.))*min(1.,max(0.,(15.-r)/8.))
        air.z=-17.*draw
        if p.z<11. and t>b.WATER_T:
            air+=Vector((p.x,p.y,0.)).normalized()*(18.*s._ease((11.-p.z)/8.)*s._ease((t-b.WATER_T)/1.2))
        rel=air-v
        acc=rel*(drag*rel.length)-Z*G
        p=p+v*step+acc*(.5*step*step)
        v=v+acc*step
        ang+=step*spin/(1.+.26*(t-start))
        t+=step
    return keys,death


def _flake(fx,rng,label,t,p,v,q,w,skip=False,layer=False,life=6.,cap=None):
    rng=random.Random(rng.getrandbits(48))
    if t>fx.hi or t+life<fx.lo: return
    k=rng.randrange(8)
    shape=rng.uniform(.18,.73)
    spin=rng.uniform(7.0,22.)*min(1.45,(.09/w)**.31)
    if layer:
        shape=rng.uniform(.31,.56)
        k=13+k%3
        spin*=.75
    hull=None
    if skip:
        import numpy as np
        d=min(.104*w,.007)
        verts=fx.model(k).vertices
        coords=np.empty(len(verts)*3,dtype='f')
        verts.foreach_get('co',coords)
        hull=coords.reshape((-1,3))*_scale(k,w,w*shape,d)
    tr,end=_free(fx,rng,t,p,v,q,w,spin,hull,life,cap)
    if end is not None and end-t<.04: return
    if not skip:
        d=min(w*rng.uniform(.072,.188),rng.uniform(.004,.009)) if not layer else .007
    fx.add(label,k,tr,end,w,w*shape,d)


def layers(fx):
    """Slips of under-ice. Leave the parent plate with most of its velocity."""
    for i,delay in LAYERS:
        if i not in fx.tracks:continue
        tr,end=fx.tracks[i]
        t=tr[0][0]+delay
        if t>=tr[-1][0]: continue
        rng=random.Random(CHIP_SEED+i)
        p,v,q=_point(tr,t)
        w=PEELS[i][3]
        offset=q @ Vector((w*.26,.024,w*.055))
        delta=q @ Vector((1.4,1.35,-.46))
        _flake(fx,rng,'Lamina',t,p+offset,v+delta,q,w*.46,layer=True)


def spall(fx):
    """Ragged bursts from the parent margin. Delays leave holes in the shower."""
    for i,age,span,count,kick,high in FALL:
        if i not in fx.tracks: continue
        tr,death=fx.tracks[i]
        rng=random.Random(SPALL_SEED+i)
        wd=PEELS[i][3]
        for j in range(count):
            # Alternating weak and strong parts of the crust. Three gaps
            # between flurries, each from one area still holding on.
            dt=rng.random()**1.73
            if i in (0,3,16) and dt>.33: dt=.54+.46*(dt-.33)/.67
            t=tr[0][0]+age+span*dt
            if death is not None and t>=death:continue
            p,v,q=_point(tr,min(t,tr[-1][0]))
            theta=rng.gauss(-.84,.55) if j%5 else rng.uniform(-pi,pi)
            off=q @ Vector((wd*.43*cos(theta),-.012,wd*.23*sin(theta)))
            dv=Vector([rng.gauss(0.,kick) for k in range(3)])
            _flake(fx,rng,'Sliver' if i<14 else 'Port',t,p+off,v+dv,q,.018+high*rng.random()**2.1)


def joints(fx):
    """Ice collars at the S-IC oxygen relief and two umbilical receivers."""
    for group,(joint,start,duration,count) in enumerate(JOINTS):
        if start>fx.hi or start+duration+5.5<fx.lo: continue
        rng=random.Random(CHIP_SEED+789*group)
        site=Vector(s.LOX_PORTS[1] if not joint else s.SV_PORTS[joint])
        out=Vector((site.x,site.y,0.)).normalized()
        side=Z.cross(out)
        for j in range(count):
            t=start+duration*rng.random()**1.55
            R=Euler(s.attitude(t)).to_matrix()
            local=site+side*rng.uniform(-.21,.16)+Z*rng.uniform(-.11,.14)+out*.041
            p=R @ local + Z*s.rise(t)
            # Include attitude rate as well as translation at release.
            v=(b.world_at(local,b.frame_at(t+.01))-b.world_at(local,b.frame_at(t-.01)))*50
            shoot=rng.uniform(.57,2.17)
            cross=rng.gauss(1.06 if joint else -1.38,.63)
            v+=R @ (out*shoot+side*cross+Z*rng.gauss(.0,.82))
            q=R.to_quaternion() @ Quaternion(Z,math.atan2(out.y,out.x)+pi/2)
            w=rng.uniform(.012,.078) if j%6 else rng.uniform(.084,.19)
            _flake(fx,rng,'Joint%d'%group,t,p,v,q,w)


def ricochets(fx):
    """Large plates shatter at the deck. Only shards carry through a bounce."""
    for i,count in IMPACTS:
        if i not in fx.tracks:continue
        tr,end=fx.tracks[i]
        t,xyz,q=tr[-1]
        if end is None or abs(xyz[2]-b.DECK_Z)>.55 or max(map(abs,xyz[:2]))<b.LINER: continue
        rng=random.Random(CHIP_SEED*5+i)
        p=Vector(xyz)
        v=(p-Vector(tr[-2][1]))/(t-tr[-2][0])
        corner=fx.landings.get(i,p)
        centre=Vector((corner.x,corner.y,b.DECK_Z+.047))
        for j in range(count):
            a=rng.uniform(-pi,pi)
            spread=Vector((cos(a),sin(a),0.))
            w=.016+rng.random()**2*.083 if j>=2 else rng.uniform(.128,.217)
            up=min(5.3,-v.z*rng.uniform(.069,.217))
            dv=Vector((v.x*.72,v.y*.72,up))+spread*rng.uniform(1.5,7.9)
            pos=centre+spread*rng.uniform(.01,.19)
            pos.z+=max(.0,.54*w-.036)
            _flake(fx,rng,'Skip%d'%i,t,pos,dv,q,w,skip=True,life=1.26)


def powder(fx):
    """A friable corner goes to grains. No vapor or participating media."""
    for i,age,count in POWDER:
        if i not in fx.tracks: continue
        tr,end=fx.tracks[i]
        t0=tr[0][0]+age
        if t0>fx.hi or t0+1.03<fx.lo:continue
        rng=random.Random(SPALL_SEED*2+i)
        for j in range(count):
            t=t0+rng.uniform(-.05,.055)
            if end is not None and t>=end: continue
            p,v,q=_point(tr,min(t,tr[-1][0]))
            dx=q @ Vector((.41*PEELS[i][3],.01,.07))
            noise=Vector([rng.gauss(0.,2.21) for k in range(3)])
            _flake(fx,rng,'Hoar',t,p+dx+noise*.026,v+noise,q,rng.uniform(.005,.025 if i<18 else .018),life=.95)


# Later splintering of the plates in the main fall. Shared particle numbers
# identify specific departures from the rank field, not screen-space cues.
# Sizes are initial width, ratio and thickness before impact.
SPURS = (
    # Second loose patch on the opposite side of the opening check.
    (67637, -35, 71711, .438, .43, .014),
    # North clamp shield and west TSM cap. The exact contact is solved below.
    (24506, 13, 63991, .184, .57, .011),
    (6411, 23, 77088, .322, .41, .014),
    (85642, 19, 80357, .359, .63, .014),
    (36487, 12, 7298, .237, .48, .012),
    (82674, 19, 89491, .229, .57, .013),
    (7156, 18, 37387, .24, .39, .010),
    # North tank fragments at several depths off the optical port.
    (129380, 154, 74744, .201, .29, .008),
    (89394, 172, 48173, .161, .53, .011),
    (83824, 171, 40785, .186, .33, .009),
    (15751, 203, 57591, .212, .55, .013),
    (7039, 204, 16537, .215, .47, .010),
    (63787, 204, 62800, .279, .51, .016),
    (130608, 187, 22126, .265, .35, .009),
    (45712, 203, 25037, .338, .58, .017),
    (70051, 205, 43711, .386, .54, .019),
    # Opaque collar layers passing the near edge of the fire. They
    # cross the viewing axis further from the hot gas than the thin rind.
    (59450, 204, 87130, .353, .52, .019),
    (80666, 204, 66769, .219, .37, .014),
    (10209, 24, 12064, .194, .49, .014),
    (83193, 18, 33103, .384, .55, .018),
)
# Tube centres, axes and radius from the mobile launcher's closed covers.
SHIELD=(Vector((0.,7.22,b.DECK_Z+2.43)), Vector((1.,0.,0.)), 1.69, .665)
_mast=math.radians(155.)
_post=math.radians(s.ML_TSM_DEG[1])
_mast_p=Vector((s.ML_TSM_RZ[0]*cos(_post)+2.27*cos(_mast),
                s.ML_TSM_RZ[0]*sin(_post)+2.27*sin(_mast),b.DECK_Z+5.24))
HOOD=(_mast_p,Vector((-sin(_mast),cos(_mast),0.)),.832,.63)


def _surface_contact(path,mesh,scale,cap):
    """Continue the last ballistic tick up to a contact with deck or rolled
    sheet. Test the actual leading corner. The broad-phase shared contacts
    use a margin that can stop thin ice short of the curved steel."""
    import numpy as np
    tb,pb,qb=path[-1]
    ta,pa,qa=path[-2]
    pts=np.empty(len(mesh.vertices)*3,dtype='f')
    mesh.vertices.foreach_get('co',pts)
    pts=pts.reshape((-1,3))*scale
    v=(Vector(pb)-Vector(pa))/(tb-ta)
    omega=qa.rotation_difference(qb)
    if cap:
        anchor,axis,radius,half=cap
        along=Z.cross(axis)
    def solve(dt):
        p=Vector(pb)+v*dt-Z*(.5*G*dt**2)
        q=qb @ Quaternion(omega.axis,omega.angle*dt/(tb-ta))
        rot=q.inverted()
        height=pts @ tuple(rot @ Z)+p.z
        if cap:
            u=pts @ tuple(rot @ along)+along.dot(p-anchor)
            a=pts @ tuple(rot @ axis)+axis.dot(p-anchor)
            height=height-anchor.z-np.sqrt(np.maximum(0.,radius*radius-u*u))
            height[abs(a)>half]=1.
        else: height-=b.DECK_Z
        k=np.argmin(height)
        return p,q,p+q @ Vector(pts[k]),height[k]
    lo,hi=-.044,.066
    if solve(lo)[3]<0 or solve(hi)[3]>0: return
    for _ in range(15):
        middle=(lo+hi)*.5
        if solve(middle)[3]>0: lo=middle
        else: hi=middle
    p,q,corner,_=solve(hi)
    t=tb+hi
    normal=Z
    if cap:
        normal=corner-anchor
        normal=(normal-axis*normal.dot(axis)).normalized()
    return [key for key in path if key[0]<t-.002]+[(t,tuple(p),q)],corner,normal


def _break(fx,rng,track,hit,normal,count,obstacle=None):
    """Struck corners shed a fast, thin fan and several angular splints.
    The impact normal determines both the ricochet and the plane of scatter."""
    t,xyz,q=track[-1]
    if not fx.lo-1.<t<fx.hi: return
    v=(Vector(xyz)-Vector(track[-2][1]))/(t-track[-2][0])
    up=-normal.dot(v)
    across=(v+normal*up)*.61
    axis=normal.orthogonal().normalized()
    other=normal.cross(axis)
    fan=rng.uniform(-pi,pi)
    for j in range(count):
        a=rng.gauss(fan,.52) if rng.random()<.53 else rng.uniform(-pi,pi)
        spread=axis*cos(a)+other*sin(a)
        w=.009+rng.random()**2.6*.058 if j>4 else rng.uniform(.054,.118)
        impulse=rng.uniform(1.6,8.1)
        outgoing=normal*(up*rng.uniform(.072,.29))+across+spread*impulse
        pos=hit+spread*rng.uniform(.004,.084)+normal*(.55*w+.005)
        _flake(fx,rng,'Flint' if obstacle else 'Crown',t,pos,outgoing,q,w,
               skip=True,life=1.05,cap=obstacle)


def _shed(fx,tr,mesh,scale,seed,count,at,span,dust,large):
    """Two or three small detachments, each from one crumbly edge. Use the
    velocity of that edge, including spin, then vary lift and aerodynamic drag.
    The most friable particles lag the sheet in the decelerating boundary air.
    """
    if at>fx.hi or at+span<fx.lo-.95: return
    rng=random.Random(915169+seed)
    # The last bevel loop contains two vertices per perimeter step. Sample
    # nearby points on the real loop rather than a circumscribed ellipse.
    first=mesh['LIFE_edge']
    n=mesh['LIFE_steps']
    groups=rng.choice((2,2,3,4))
    starts=[(rng.randrange(n),rng.uniform(.0,.76),rng.uniform(1.28,3.9)) for _ in range(groups)]
    for j in range(count):
        index,phase,kick=starts[j%groups]
        t=at+span*(phase+.24*rng.random()**1.51)
        if t>fx.hi or t<tr[0][0] or t>tr[-1][0]-.012: continue
        crumb=j%6
        w=(rng.uniform(.63,1.)*large if not crumb else
           dust*(.50+1.44*rng.random()**1.67))
        k=first+2*(round(rng.gauss(index,n*.033))%n)
        offset=Vector(tuple(x*s for x,s in zip(mesh.vertices[k].co,scale)))
        p,v,q=_point(tr,t)
        windup=_point(tr,t+.009)[2]
        spin=(windup @ offset - q @ offset)/.009
        d=Vector([rng.gauss(0.,kick) for _ in range(3)])
        # Vary the broadside drag as the smaller chip starts to tumble.
        d.z+=min(2.55,.057/w)
        _flake(fx,rng,'Scale' if not crumb else 'Drift',t,p+q @ offset,
               v+spin+d,q,w,life=.96)


def _shared_slips(fx):
    """Take the actual keyed, shared flights as the motion of the parent.
    Only the clumps crossing the near deck and port have resolved children."""
    deck={1398:128,98:149,799:85,749:66,1372:63,393:59,392:55,
          409:70,137:82,209:59,320:60,433:58,1092:56,1185:79,789:56}
    port={80:83,703:55,435:66,91:67}
    if b.SID not in ('S1','S3'): return
    wanted=deck if b.SID=='S1' else port
    for ob in fx.root.children:
        if '.Chip' not in ob.name:continue
        serial=int(ob.name.split('.Chip')[-1])
        if serial not in wanted:continue
        curves=ob.animation_data.action.fcurves
        scale=tuple(max(k.co.y for k in fc.keyframe_points) for fc in curves if fc.data_path=='scale')
        track=[]
        for pts in zip(*(fc.keyframe_points for fc in curves if fc.data_path in ('location','rotation_quaternion'))):
            values=tuple(k.co.y for k in pts)
            track.append((b.time_at(pts[0].co.x),values[:3],Quaternion(values[3:])))
        if len(track)<3: continue
        xyz=track[-1][1]
        z=xyz[2]
        target=6.15 if b.SID=='S1' else 40.65
        near=min(track,key=lambda k:abs(k[1][2]-target))[0]
        start=max(track[0][0],near-.34)
        if b.SID=='S1' and z<3.28 and max(map(abs,xyz[:2]))>b.LINER:
            contact=_surface_contact(track,ob.data,scale,None)
            if contact:
                track,hit,normal=contact
                off=b.frame_at(track[-1][0])
                # Keep the sheet intact to first contact instead of eroding
                # the whole plate over two frames, then burst into the fan.
                for fc in curves:
                    if fc.data_path not in ('location','rotation_quaternion'):continue
                    while fc.keyframe_points[-1].co.x>=off-.01:
                        fc.keyframe_points.remove(fc.keyframe_points[-1])
                    j=fc.array_index
                    val=track[-1][1 if fc.data_path=='location' else 2][j]
                    pt=fc.keyframe_points.insert(off,val)
                    pt.interpolation='LINEAR'
                _shatter(ob,b.frame_at(ob['release_T']),off,scale)
                _break(fx,random.Random(68761+serial),track,hit,normal,37+serial%17)
        span=max(.12,min(near+.065,track[-1][0])-start)
        _shed(fx,track,ob.data,scale,serial,wanted[serial],start,span,
              .034 if b.SID=='S1' else .026, .126 if b.SID=='S1' else .083)


def eddies(fx):
    _shared_slips(fx)
    # Skins that were already separating at the cut.
    for i,count in ((0,91),(1,78),(2,57),(3,108),(14,64),(15,50),(17,84),(18,74),(19,53)):
        if i not in fx.tracks: continue
        tr,_=fx.tracks[i]
        w,k=PEELS[i][3:]
        variant=8+i%5 if i<14 else 13+i%3
        height=6.55 if i<14 else 40.4
        near,pos,_=min(tr,key=lambda p:abs(p[1][2]-height))
        if abs(pos[2]-height)>1.: continue
        _shed(fx,tr,fx.model(variant),_scale(variant,w,w*k,.012+.008*w),
              2000+i,count,near-.33,.37,.037 if i<14 else .025,.138 if i<14 else .092)
    _,n,rows,r,z0,z1=s.ICE_BELTS[0]
    for i,(cell,tick,seed,w,k,d) in enumerate(SPURS):
        if tick/HZ>fx.hi or tick/HZ+4.6<fx.lo:continue
        row,col=divmod(cell,n)
        tr,death=s._ice_motion(random.Random(seed),0,tau*col/n,z0+(z1-z0)*row/rows,
                               tick,w,fx.cache,math.ceil((fx.hi+.15)*HZ))
        if len(tr)<2 or (death and death<fx.lo-.96):continue
        if i==0:tr=_angular_impulse(tr,236)
        variant=13+(i+1)%3
        scale=_scale(variant,w,w*k,d)
        cap=None if i==0 or i>6 else SHIELD if i<4 else HOOD
        if (i<7 or i>=18) and death:
            contact=_surface_contact(tr,fx.model(variant),scale,cap)
            if contact:
                tr,hit,normal=contact
                death=tr[-1][0]
                _break(fx,random.Random(82173+i),tr,hit,normal,44+i%7*3,cap)
        ob=fx.add('PeelEdge%02d'%i,variant,tr,death,w,w*k,d)
        if ob:
            ob['mask_vertex']=cell
            ob['tank']='SIC'
            if i in (2,7,12) or i>=14:
                fx.compact(ob)
        if i>=16:continue
        target=7.15 if i<7 else 40.5
        t0=next((t for t,p,q in tr if p[2]<=target+.4 and t>tick/HZ+.9),None)
        if t0 and (i==0 or i>=7):
            _shed(fx,tr,fx.model(variant),scale,3000+i,65 if i==0 else 39+i%5*7,
                  t0-.29,.33,.035 if i==0 else .024,.117 if i==0 else .077)


def build():
    with b.active('LIFE') as col:
        fx=Flights(col)
        peeling(fx)
        layers(fx)
        spall(fx)
        joints(fx)
        ricochets(fx)
        powder(fx)
        eddies(fx)
        batch.bake(fx)
        meshes={o.data for o in col.objects if o.type=='MESH'}
        print('LIFE',b.SID,len(col.objects),'objects',sum(len(m.polygons) for m in meshes),'unique faces',fx.labels)
