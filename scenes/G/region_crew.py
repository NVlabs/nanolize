"""G · The yellow square | Crew at the two standing stations in S2.

One assembly per mark in base.STATIONS. Position is relative to the boots,
tailoring relative to the belt. The wearer's left is +X (s = +1). The CDR is
on screen left. No faces, reflections of faces or EVA gear.

Adjust performance() for posing, then the cut of arm_skin() and body_skin().
Station keeps the shared hierarchy, fabrics, factory equipment and insignia.
Tailoring replaces the visible fabric on those bones. The grip frames live in
cabin coordinates. Shape keys absorb changes in wrist, belt and line length.
All motion is built here in G frames. base.setup_shot handles the shot offset.
"""
from math import sin, cos, pi, tau, exp, radians
import numpy as np
import bpy
from mathutils import Vector as V, Euler
import shared, base
from closeup import perform

# One deterministic seed per station. The surnames select the proper 1969
# factory patches and stamped tapes, all on the far side of the figures.
STATIONS=(('CDR','ARMSTRONG',19690720), ('LMP','ALDRIN',19690721))
ARMS=(-1,1)
WAIST=.95
NECK=.529
RANGE=range(64,151)  # Include eight frames on either side of S2.
ZERO=(0.,0.,0.)

# Sample counts. The factory breathing hose has 337 stations of 18 verts.
N_TETHER=26
N_HOSE=337
N_ARM=(230,128)
N_BLIND_ARM=(115,56)
N_BODY=(156,148)
N_PAD=(122,40)
N_SHELL=(85,184)
N_CAP=(83,144)
N_DART=16
N_RETAINERS=9
LATCH_COUNT=4
RING_SAMPLES=180
PUSH_SPRING=7
WITNESS_NICKS=16

# Metric cloth patterns, mesh and clear dome.
THREAD=.00043
STITCH_PITCH=.0037
WEAVE_MAP='rough_linen'
WEAVE_SIZE=.331
SHELL_WALL=.0024
SHELL_EQUATOR=.135
SHELL_H=shared.IVA_HELMET_D/2
SHELL_Z=.303
WIPE=.113
SHELL_ROUGH=.023


def ramp(g,a,b):
    return base.smooth((g-a)/(b-a))


def kick(g):
    return sum(sin((g-f)*2.02)*exp(-(g-f)*.45) for f in base.CORRECTIONS if f<=g)


def key(o,g,loc,rot=None):
    o.location=loc
    o.keyframe_insert('location',frame=g)
    if rot is not None:
        o.rotation_euler=rot
        o.keyframe_insert('rotation_euler',frame=g)


def pulse(o,coords,weight,label,negative=True):
    """Bake a small flex in mesh or tube. Values are indexed by RANGE."""
    if not o.data.shape_keys: o.shape_key_add(name='Basis')
    target=o.shape_key_add(name=label,from_mix=False)
    if negative: target.slider_min=-2.
    target.slider_max=2.
    target.data.foreach_set('co',np.asarray(coords,dtype='f').ravel())
    for g,v in zip(RANGE,weight):
        target.value=float(v)
        target.keyframe_insert('value',frame=g)


def flex(o,xyz,delta,label):
    """Compact, absolute sampled deformations. Pin the two ends independently.
    Decompose the motion into a few additive shape keys instead of storing
    one copy of a whole garment per frame. No dependencies or drivers.
    """
    arr=np.asarray(delta).reshape((len(RANGE),-1))
    val,axes=np.linalg.eigh(arr @ arr.T)
    for j in np.where(val>2.e-9)[0][::-1]:
        w=axes[:,j]/max(abs(axes[:,j]))
        mode=(w@arr)/(w@w)
        pulse(o,xyz+mode.reshape(xyz.shape),w,label)


class Station:
    def __init__(self,i):
        label,name,self.seed=STATIONS[i]
        self.i=i
        self.pos=V(base.STATIONS[i])
        self.name=name
        self.pre='CREW_'+label
        self.k=shared._Kit(self.pre)
        self.root=shared.iva_suit(self.pre,self.pos,surname=name,hands=False)
        self.torso=self.get('Torso')
        self.dome=self.get('Helmet')
        self.head=self.get('Headset')
        self.cloth=self.mat('Beta cloth')
        self.tape=self.mat('Cotton tape')
        self.web=self.mat('Webbing')
        self.steel=self.mat('Chrome')
        self.shadow=self.mat('Shadow')
        self.thread=self.mat('Topstitch')
        self.sewing=self.k.mat('Glazed sewing thread','F1EFDC',.16,.36)
        self.welt=self.k.mat('Worn bias binding','AC9F87' if not i else 'B5AE9D',.02,.66,noise=312,bump=.00021)
        self.dark=self.k.mat('Parkerised','4C4841',.68,.38,noise=142,bump=.00002)
        self.nickel=self.k.mat('Worn nickel','BFBDB3',.78,.32,noise=191,bump=.000024)
        self.wrists={}
        self.R,self.T=performance(self)

    def get(self,s):
        return bpy.data.objects[self.pre+'.'+s]

    def mat(self,s):
        return bpy.data.materials[self.pre+'.'+s]

    def all(self,s):
        tag=self.pre+'.'+s
        return sorted([o for o in self.root.children_recursive if o.name==tag or o.name.startswith(tag+'.')],key=lambda x:x.name)

    def remove(self,labels):
        # Only our factory parts. Don't leave any unused mesh copies in the scene.
        tags=tuple(self.pre+'.'+s for s in labels)
        objects=[o for o in self.root.children_recursive if any(o.name==t or o.name.startswith(t+'.') for t in tags)]
        data={o.data for o in objects if o.data}
        bpy.data.batch_remove(ids=objects)
        bpy.data.batch_remove(ids=[d for d in data if not d.users])


def performance(a):
    """Engine loading, pressure check and two separate sightlines.
    A downward tug forward/right at the belt. A response with mass at the
    shoulder. The skull moves inside its bearing a couple frames later.
    """
    i=a.i
    breath=perform.breathing(len(RANGE),per_minute=19+4*i,seed=a.seed,hold=[(20,28)] if i else [(39,49)])
    travel=[]; angles=[]; cap=[]; tilt=[]
    for g,b in zip(RANGE,breath):
        f=g-base.FULL
        n=g-base.MASK_PASS
        roll=ramp(g,base.ROLL_START-5,base.ROLL_START+18)
        j=kick(g-i*.54)
        if i:
            check=ramp(f,-5.4,0)-.285*ramp(f,0,5)+.025*ramp(f,5,10)
            brace=ramp(f,-1.32,9)-.22*ramp(f,9,15.35)+.05*ramp(f,15.35,22)
            read=ramp(n,-18,-3)-.71*ramp(n,1,15)
            # First pulled ahead under the right shoulder. He leans back left,
            # and then keeps looking down and in while the load steadies.
            t=(-.007*check+.012*brace,-.014*check+.012*brace,.0018*b-.016*check+.003*brace-.0018*j)
            rot=(.014+.018*check-.091*brace+.018*read-.028*roll+.004*b,
                 .012-.020*check+.077*brace+.017*read+.022*roll+.002*j,
                 .029+.047*brace+.042*read+.004*b)
            # He is still looking down and in when the reel takes.
            # Settle the jaw against the initial pull, find the tape,
            # then read a little further to the left as the bank starts.
            scan=ramp(f,6,12)-.87*ramp(f,15,20)
            arrest=ramp(f,-2,2)-1.18*ramp(f,2,7)+.18*ramp(f,7,13)
            glance=ramp(n,7,12)-.71*ramp(n,15,26)
            cap.append((.112+.089*read-.049*roll+.042*scan+.041*arrest+.056*glance,
                        .053+.03*read-.023*arrest+.022*roll,
                        .198+.211*read+.126*roll+.063*scan-.027*arrest-.042*glance))
            tilt.append((.019-.022*brace+.012*read+.0061*arrest,.013*brace-.009*arrest,.0))
        else:
            load=ramp(f,0,5)-.44*ramp(f,5,10)+.13*ramp(f,11,16)
            nod=ramp(n,-11,0)-.74*ramp(n,1,14)
            peer=ramp(n,-18,-2)-.96*ramp(n,2,21)
            t=(.003*load+.004*peer,-.002*load-.006*peer,.0025*b-.008*load-.011*nod-.001*j)
            rot=(.018+.015*load+.045*nod+.005*b,
                 .003+.022*peer-.021*roll+.001*j,
                 -.024-.029*peer+.037*roll)
            # Brief correction against the sight before the early
            # crossing. Lift his gaze before the rolling field leaves.
            mark=ramp(n,-5,-1)-.83*ramp(n,1,6)-.17*ramp(n,8,12)
            settle=ramp(f,1,6)-.63*ramp(f,6,10)
            ahead=ramp(g,119,127)-.57*ramp(g,129,138)
            cap.append((.041+.144*nod-.018*roll+.043*mark-.041*ahead+.024*settle,
                        -.054-.027*nod+.035*ahead-.022*mark,
                        -.063-.126*peer+.044*roll-.042*mark+.026*settle+.047*ahead))
            tilt.append((.014+.058*nod+.005*b+.003*mark,-.009+.01*nod,.0))
        # Damped impulses enter through the floor and wrists, a
        # fraction of a frame apart, with the stiffer reactions at right.
        chatter=kick(g-.31-.61*i)
        lift=kick(g-1.09+.37*i)
        t=V(t)+V((.00136*chatter,-.00183*lift,.00104*lift))
        rot=V(rot)+V((.00263*chatter,.00216*lift,-.0022*chatter))
        travel.append(t[:])
        angles.append(rot[:])
    # Spread the return after the G89 check over the next nine frames.
    # The belt follows the quick floor impulse. The body filters it
    # before it reaches the bearing and the working shoulder.
    angles=perform.gauss(angles,.81 if i else .52)
    a.nudge=perform.gauss(travel,.81 if i else .52)
    T=a.nudge+(0,0,WAIST)
    R=np.array([Euler(rot).to_matrix() for rot in angles])
    # Small differential response to suit motion, no movement of the bearing about Z.
    cap=np.asarray(cap)+perform.follow_through(np.asarray(cap),.83,hz=3.35)
    cap+=perform.follow_through(np.asarray(angles),.8,hz=2.68,damping=.47)
    neck=perform.spring(tilt,hz=4.8,damping=.64)
    centre=V((0,.01,.122))
    # A little give between the head and the rigid collar. The head
    # carries on as the shoulder checks, then settles on the rear pad.
    position=np.einsum('ijk,k->ij',R,np.array((0,-.034,NECK+.122)))+T
    follow=perform.follow_through(position,.46,hz=3.01+.26*i,damping=.53)
    follow=.005*np.tanh(follow/.005)
    for g,t,rot,h,c,delay in zip(RANGE,T,angles,neck,cap,follow):
        key(a.torso,g,t,rot)
        key(a.dome,g,(0,-.044,NECK),h)
        key(a.head,g,centre-Euler(c).to_matrix()@centre+V(delay),c)
    return R,T


def gloves(a):
    """The palm frames stay on the three fixed columns throughout. The
    fourth hand rests low by the outboard wall. No flight control input.
    """
    for s in ARMS:
        yaw=radians(-s*(9 if (s>0)==bool(a.i) else 7))
        if a.i:
            target=base.LMP_GRIP if s==1 else (-.832,-1.603,4.539)
        else:
            target=base.TTCA_POS if s==1 else base.ACA_POS
        point=V(shared.IVA_GRIP)
        point.x*=-s
        rot=Euler((0,0,yaw))
        pos=V(target)-rot.to_matrix()@point
        w=shared.iva_glove(a.pre+('.Left' if s>0 else '.Right'),pos,rot,right=s<0,grip=True,surname=a.name)
        a.wrists[s]=w
        w['grip']=point
        w['post']=V(target)
        w['station hand']=True


def restraints(a):
    """Belt yoke, guides, spring drums. Roller is the upper pin. Cable
    comes off a fixed drum at the feet, tension taken up by G89.
    """
    k=a.k
    a.remove(['Waist tether'])
    # The back of the web is pulled into the two flat side plates.
    v=[]
    for j in range(49):
        u=pi*j/48
        x=.218*cos(u)
        y=.169*sin(u)+.01*cos(2*u)
        z=.016+.018*sin(u)**2+.004*sin(4*u)
        for off in (-.019,.019):
            v.append((x,y,z+off))
    belt=k.mesh('Restraint yoke',v,[(2*j,2*j+2,2*j+3,2*j+1) for j in range(48)],a.web,a.torso,smooth=True)
    belt.modifiers.new('Folded web','SOLIDIFY').thickness=.0035
    for t in (0,1):
        k.tube('Belt selvage',v[t::2],.00155,a.tape,a.torso)
    for s,drum in zip(ARMS,a.all('Reel')):
        foot=V((s*(.32 if a.i else .316),-.088-.023*a.i+.012*s,.025))
        foot.z+=base.FLOOR-a.pos.z
        drum.location=foot
        k.cyl('Constant force reel',foot+V((0,0,.025)),.031,.052,a.dark,a.root,(0,pi/2,0),bevel=.001)
        for t in ARMS:
            k.cyl('Cheek plate',foot+V((.024*t,0,.025)),.033,.005,a.nickel,a.root,(0,pi/2,0),bevel=.0012)
            k.cyl('Axle',foot+V((.028*t,0,.025)),.008,.006,a.dark,a.root,(0,pi/2,0),n=6)
        # Anodised roller box, short keeper and the scrape where the buckle travels.
        keeper=.054 if a.i and s<0 else .072
        k.box('Tail of belt',(s*.205,.043,.048),(.019,.033,keeper),a.web,a.torso,(0,.15*s,0),.003)
        for j in range(3):
            k.rod('Buckle abrasion',(s*.222,-.012,.031+j*.0016),(s*.222,.012+j*.007,.028+j*.0018),.00041,a.nickel,a.torso,6)
        start=np.array(foot)+(0,.012,.047)
        end=a.R@np.array((s*.223,.003,.015))+a.T
        u=np.linspace(0,1,N_TETHER)[None,:,None]
        path=start+u*(end[:,None,:]-start)
        catch=base.FULL+(0 if a.i else 5)
        slack=np.array([1-ramp(g,catch-(6 if a.i else 8),catch) for g in RANGE])
        bow=.0019+slack*(.014+.003*s if (a.i or s>0) else .001)
        path+=np.sin(pi*u)*bow[:,None,None]*np.array((s,.51,-.036))
        line=k.tube('Waist tether',path[0],.00338,a.nickel,a.root,res=2)
        flex(line,path[0],path-path[0],'Reel out')


def front_setback(a,z):
    """Clear the projecting 4/5 racks by easing the front panels toward
    the wearer at the belly. The belt datum and rear cut are unchanged.
    """
    if a.i:
        return .021*squash((.46-z)/.176)*squash((z-.085)/.16)
    return np.interp(z,[-.185,-.077,.08,.17,.264,.356,.476],[0,.040,.053,.05,.037,.022,0])


def suit_fit(a):
    # Shift the rigid fittings with their panel. The lower CDR couplings
    # sit inboard of the projecting rate lever. Leave space for the TTCA
    # box just above the outside thigh.
    tags=('Center strap','Web cover','Web piping','Harness keeper','Keeper band',
          'Sewn patch','Name tape','Surname','Snap','Connector')
    for name in tags:
        for o in a.all(name):
            if o.parent!=a.torso: continue
            o.location.y+=float(front_setback(a,o.location.z))
            if not a.i and name=='Connector' and o.location.x>0 and o.location.z<.2:
                o.location.x=.059
                o.rotation_euler.z=.105
    if not a.i:
        for o in a.all('Leg'):
            xyz=np.array([v.co for v in o.data.vertices])
            x,y,z=xyz.T
            y+=.061*squash((z-.655)/.103)*squash((x-.055)/.095)*squash(-y/.082)
            o.data.vertices.foreach_set('co',xyz.astype('f').ravel())
            o.data.update()


def hose_seating(s,q):
    # The throttle case projects under the left side valve. Bring that
    # line down the front, turn outboard below the throttle pivot. The
    # inboard line has space to leave the chest at a shallower angle.
    if s>0:
        ctl=[(.065,-.167,.078),(.066,-.177,.035),(.071,-.163,-.051),
             (.086,-.145,-.134),(.129,-.131,-.208),(.243,-.11,-.265),
             (.28,-.072,-.26),q[240].mean(axis=0)]
    else:
        ctl=[(-.11,-.165,.078),(-.112,-.172,.039),(-.137,-.163,-.04),
             (-.169,-.156,-.147),(-.207,-.148,-.218),(-.252,-.132,-.266),
             (-.293,-.068,-.262),q[240].mean(axis=0)]
    trace=spline(ctl,np.linspace(0,len(ctl)-1,241))
    tangents=unit(np.gradient(trace,axis=0))
    axis=unit(q[240,0]-q[240].mean(axis=0))
    theta=np.arange(18)*tau/18
    for j in range(240,-1,-1):
        axis=unit(axis-np.dot(axis,tangents[j])*tangents[j])
        other=np.cross(tangents[j],axis)
        r=.021+.00215*np.cos(j*tau/4)
        row=trace[j]+r*(np.outer(np.cos(theta),axis)+np.outer(np.sin(theta),other))
        q[j]+=squash((240-j)/14)*(row-q[j])


def hoses(a):
    """Pin a loose S of breathing hose at both the suit valve and clip.
    The run is sprung, the aft edge goes into a strain relief.
    """
    k=a.k
    for s,o in zip(ARMS,a.all('Ventilation hose')):
        mesh=o.data
        xyz=np.empty(len(mesh.vertices)*3,np.float32)
        mesh.vertices.foreach_get('co',xyz)
        p=xyz.reshape((-1,3))
        # Anchor the aft clamp to the cabin, progressively lose body motion.
        u=np.repeat(np.linspace(0,1,N_HOSE),18)
        # Turn clear of the restraint cable before the return path.
        # Rebuild the tail of the hose about the new tangent.
        q=p.reshape((N_HOSE,18,3))
        if not a.i: hose_seating(s,q)
        cut=247
        ctl=[q[cut].mean(axis=0),(.301*s,.091,-.208),(.278*s,.159,-.178),
             (.246*s,.217,-.164),(.239*s,.257,-.186)]
        t=np.linspace(0,len(ctl)-1,N_HOSE-cut)
        trace=spline(ctl,t)
        tangents=unit(np.gradient(trace,axis=0))
        axis=unit(q[cut,0]-q[cut].mean(axis=0))
        for j,centre in enumerate(trace):
            axis=unit(axis-np.dot(axis,tangents[j])*tangents[j])
            other=np.cross(tangents[j],axis)
            theta=np.arange(18)*tau/18
            radial=.021+.00215*np.cos((cut+j)*tau/4)
            row=centre+radial*(np.outer(np.cos(theta),axis)+np.outer(np.sin(theta),other))
            q[cut+j]+=squash(j/12)*(row-q[cut+j])
        end=trace[-1]
        o.parent=a.root
        p+=np.array((0,0,WAIST))
        mesh.vertices.foreach_set('co',p.ravel())
        w=np.clip((1-u)/.41,0,1)
        w=w*w*(3-2*w)
        # The end bends more than the two stiff terminal portions.
        lag=perform.follow_through(a.nudge,.85,hz=2.19+.19*s,damping=.32)
        lag[:,0]+=.004*a.i*np.array([kick(g-1) for g in RANGE])
        delt=((p-(0,0,WAIST))@np.swapaxes(a.R,1,2)+a.T[:,None,:]-p)*w[None,:,None]
        delt+=lag[:,None,:]*np.sin(pi*u)[None,:,None]
        flex(o,p,delt,'Hose response')
        clamp=V(end)+V((0,0,WAIST))
        returns(a,s,clamp,V(tangents[-1]))


# ---------- cloth pattern work ----------
# All lengths in metres. Grids are [row, column, XYZ], advancing along
# the cut then around the body. Keep warp and patch edges on the same skin.


def spline(controls,t):
    rows=np.array(controls)
    v=np.clip(t,0,len(rows)-1)
    i=np.minimum(v.astype('i'),len(rows)-2)
    a,b,c,d=rows[np.maximum(0,i-1)],rows[i],rows[i+1],rows[np.minimum(len(rows)-1,i+2)]
    v=(v-i)[...,None]
    return b+.5*v*((c-a)+v*(2*a-5*b+4*c-d+v*(3*(b-c)+d-a)))


def surface(k,name,p,m,par,loop=False,flip=False):
    nr,nc,_=p.shape
    idx=np.arange((nr-1)*nc).reshape((nr-1,nc))
    nxt=np.roll(idx,-1,axis=1)
    f=np.stack((idx,nxt,nxt+nc,idx+nc),axis=-1)
    if not loop: f=f[:,:-1]
    if flip: f=f[...,::-1]
    o=k.mesh(name,p.reshape((-1,3)).tolist(),f.reshape((-1,4)).tolist(),m,par,True)
    if WEAVE_MAP: fabric_coordinates(o,p,loop,flip)
    if name in ('Pressure garment','Sleeve','Zip flap','Abrasion pad','Armhole binding','Gathered neck flange','Yoke stay'):
        rubbed(o,p,loop,flip,name)
    return o


def unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1.e-9)


def normals(p,loop=True,flip=False):
    n=np.cross(np.roll(p,-1,axis=1)-np.roll(p,1,axis=1) if loop else np.gradient(p,axis=1),np.gradient(p,axis=0))
    return unit(-n if flip else n)


def at(p,r,c):
    """Bilinear on a tube, implicit seam wrap around c."""
    r=np.clip(r,0,p.shape[0]-1.0001)
    i=r.astype(int)
    j=np.floor(c).astype(int)%p.shape[1]; h=(j+1)%p.shape[1]
    x,y=(r-i)[...,None],(c-np.floor(c))[...,None]
    return (1-x)*((1-y)*p[i,j]+y*p[i,h])+x*((1-y)*p[i+1,j]+y*p[i+1,h])


def path_length(v):
    return np.r_[0,np.cumsum(np.linalg.norm(np.diff(v,axis=0),axis=-1))]


def tube(a,label,path,r,mat,par=None,loop=False):
    return a.k.tube(label,path,r,mat,par or a.torso,cyclic=loop,res=0)


def thread_runs(a,runs,mat=None,par=None,label='Lock stitch',radius=THREAD,pitch=STITCH_PITCH):
    """Short, discontinuous stitches. Batch an entire group into one curve."""
    points=[]
    for run in runs:
        L=path_length(run)
        n=int(L[-1]/pitch)
        if n<=0: continue
        # Below the arm and inside the zip the stitch turns away from
        # the light. Represent a pair of stitches in one length here.
        if label=='Lock stitch' and np.max(run[:,2])<.31: n=max(1,n//2)
        d=(np.arange(n)[:,None]+np.array((.04,.80)))*L[-1]/n
        line=np.stack([np.interp(d,L,v) for v in run.T],axis=-1)
        if label=='Lock stitch':
            below=line[:,0,2]<.288
            line=line[(np.arange(n)%2==0)|~below]
        points.extend(line)
    if points:
        o=tube(a,label,points[0],radius,mat or a.thread,par)
        o.data.bevel_resolution=0
        for seg in points[1:]:
            sp=o.data.splines.new('POLY')
            sp.points.add(1)
            sp.points.foreach_set('co',np.column_stack((seg,np.ones(2))).astype('f').ravel())
        return o


def squash(x):
    v=np.clip(x,0,1)
    return v*v*(3-2*v)


def ridge(z):
    # Eased, slightly undercut roll, crease on the loaded side.
    return np.exp(-z*z)-.66*np.exp(-((z-.91)/.51)**2)-.19*np.exp(-((z+1.45)/.8)**2)


def gather(z,u,seed,mag=1):
    """Break up large laid pleats with biased crinkles and bias-cut dimples."""
    x=u*11+z*76+seed
    v=np.sin(x*.65+np.cos(u*3+x*.14))
    return mag*(.00155*np.sin(x+1.29*np.cos(x*.68-4*u)+z*17)+
                .00148*np.cos(18*u-36*z+.85*v)+
                .00078*np.sin(27*u+z*149+seed+2*v)*np.cos(9*u-45*z)+
                .00058*np.sin(9*u-z*320+2*v-2*np.cos(u*6+91*z)))


def curvepts(o):
    return np.concatenate([np.array([p.co[:3] for p in sp.points]) for sp in o.data.splines])


def sleeve_weight(p):
    """Reaches unity at the start of the disconnect. Upper edge rotates
    wholly with the shoulder, wrist edge is stationary on the column."""
    x,y,z=p.T
    return squash((.366-z)/.212)*(.86+.14*squash((.145-y)/.09))


def glove_lock(a,items,s):
    """Inverse action of the belt on the sleeve material at the wrist.
    Use a small linear basis for a whole arm including its stitching.
    """
    A=a.R-np.eye(3)
    B=-np.einsum('ij,ijk->ik',a.nudge,a.R)
    # Fit in metric so we can reject modes smaller than a few microns.
    U,S,W=np.linalg.svd(np.hstack((.28*A.reshape(len(A),-1),B)),full_matrices=False)
    for o in items:
        if o.type=='MESH':
            x=np.empty(len(o.data.vertices)*3,dtype='f')
            o.data.vertices.foreach_get('co',x)
            p=x.reshape((-1,3)).astype(float)
        else:
            p=curvepts(o)
        alpha=sleeve_weight(p)
        if not np.any(alpha): continue
        for j in np.where(S>.000024)[0]:
            w=U[:,j]
            mag=max(abs(w))
            v=W[j,:]*S[j]*mag
            d=(p@(v[:9].reshape(3,3)/.28)+v[9:])*alpha[:,None]
            if abs(d).max()>.000004: pulse(o,p+d,w/mag,'Cuff lock')


def puckers(t,u,phase,rng):
    """Uneven take-up along the bias. Start at both rows on the eased
    sleeve cap, dissipate into the softer hanging folds either side.
    A few longer darts enter from the pocket and elbow seams.
    """
    top=2.05+.94*np.sin(u)-.15*np.cos(u)+.052*np.cos(u*5.)
    v=t-top-.074
    # Two bars pressed in by the foot of the sewing machine.
    d=-.00112*ridge(v/.136)
    d+=.00049*np.cos(23*u+1.72*np.sin(u*4+phase)+3.4*v)*np.exp(-(v/.258)**2)
    # Wander across the warp as the sleeve goes around the shoulder.
    for angle in np.linspace(-.61,1.61,N_DART)+rng.uniform(-.086,.086,N_DART):
        w=rng.uniform(.048,.133)
        length=rng.uniform(.4,1.7)
        skew=rng.uniform(-.276,.28)
        dist=u-angle+skew*v+.026*np.sin(v*3.+angle*6)
        onset=rng.uniform(-.61,1.21)
        peak=rng.uniform(.00071,.0026)
        d+=peak*np.exp(-((v-onset)/length)**2)*ridge(dist/w)
    # Shallow folds from the reinforced pocket corner, terminating well
    # before the seam. There is no free cloth over the patch itself.
    for center,dip,yaw in ((.023,4.93,-.62),(.927,5.09,.51),(1.08,5.02,.23),(.13,7.37,.36),(.94,7.46,-.27)):
        path=u-center+(t-dip)*yaw+.047*np.cos(t*4.27+phase)
        d-=.00264*np.exp(-((t-dip)/.685)**2)*ridge(path/.087)
    for q,b,j in ((6.76,.46,1),(12.03,.12,2)):
        line=q+b*np.sin(u+.27*j)+.066*np.cos(4*u)+.058*np.cos(2*u+q)
        k=t-line-.078
        d+=.0014*np.sin(19*u+.94*np.sin(4*u+phase)+k*4.)*np.exp(-(k/.44)**2)
        d-=.00162*ridge(k/.129)
    return d


def arm_skin(a,s):
    # The elbow sits back. Forearm returns forward to actual wrist ring.
    # The elbows aren't mirror images. Limited room on the throttle side.
    rng=np.random.default_rng(a.seed+31*s)
    local=a.wrists[s].location-a.pos-V((0,0,WAIST))
    yw=a.wrists[s].rotation_euler.z
    L=V((sin(yw),-cos(yw),0))
    inward=s==(1 if a.i else -1)
    rear=(.097+.021*a.i if inward else .146-.033*a.i)
    side=(.268+.009*a.i if inward else .288+.012*a.i)
    end=local-L*.012
    xmid=(s*end.x+side)*.5
    bend=rear-.095
    ctl=[   # half widths, section tilt, twist
        (.118,-.022,.495,.023,.029,0,0),
        (.139,-.020,.483,.063,.061,0,0),
        (.171,-.013,.459,.086,.087,-3,0),
        (.204,-.014,.409,.106,.107,-9,0),
        (.226,.001,.367,.105,.104,-12,0),
        (.237,rear*.30,.312,.101,.101,-10,0),
        (.254,rear*.57,.269,.096,.096,-12,0),
        (side-.008,rear*.79,.221,.089,.095,-10,0),
        (side,rear*.96,.181,.085,.094,0,0),
        (side+.004,rear,.152,.087,.092,19,0),
        (side+.005,rear-.026,.118,.086,.085,42,0),
        (xmid,rear-.061,.098,.085,.083,70,yw*.15),
        (xmid,bend,.090,.085,.078,84,yw*.37),
        (xmid,.74*bend+.26*end.y,.088,.078,.078,88,yw*.53),
        (.48*xmid+.52*s*end.x,.44*bend+.56*end.y,.087,.073,.074,90,yw*.72),
        (.16*xmid+.84*s*end.x,.15*bend+.85*end.y,.086,.068,.067,90,yw*.91),
        (s*end.x,end.y,end.z,.056,.056,90,yw)]
    nr,nc=N_ARM if inward else N_BLIND_ARM
    if inward:
        # Put the small cells at the heavily gathered shoulder.
        t=np.interp(np.linspace(0,1,nr),[0,.065,.50,.73,1],[0,1.35,4.96,10,16])[:,None]
    else: t=np.linspace(0,len(ctl)-1,nr)[:,None]
    u=np.linspace(0,tau,nc,endpoint=False)[None,:]
    x,y,z,r,h,ang,yaw=np.moveaxis(spline(ctl,t),-1,0)
    ang*=pi/180
    # Sling arm panels in slightly different positions under the underarm.
    phi=rng.uniform(0,tau)
    azimuth=u
    u=u+.045*np.sin(t*.89+phi)-.011*t
    up=np.cos(u); back=np.sin(u)
    core=np.stack((x*s,y,z),axis=-1)
    E=np.stack((s*np.cos(yaw),s*np.sin(yaw),yaw*0),axis=-1)
    F=np.stack((-np.sin(yaw)*np.cos(ang),np.cos(yaw)*np.cos(ang),-np.sin(ang)),axis=-1)
    # Moderate compression ridges. Some die out before crossing the arm.
    pleat=.0031*np.sin(3*u+t+phi)+.0019*np.cos(5*u-2*t)
    for j,q in enumerate((1.35,2.1,3.1,4.26,5.3,6.7,7.5,8.18,8.8,9.42,10.39,11.6,12.86,14.38,15.2)):
        az=rng.uniform(-pi,pi)
        slope=rng.uniform(-.58,.61)
        width=rng.uniform(.23,.49)*(.8 if j<=3 or 6<j<11 else 1)
        crest=q+slope*np.sin(u+az)+.14*np.cos(3*u+phi+j*.42)+.058*np.cos(7*u+az*2)
        amp=(.003 if j<2 else .006 if j<5 else .009)*rng.uniform(.75,1.24)
        pleat+=amp*(.21+.79*(.5+.5*np.cos(u-az))**1.4)*ridge((t-crest)/width)
    # Lengthwise folds radiate out from pinned armhole and sleeve pocket.
    folds=((1.5,3.65,.13,.009),(.90,5.01,-.25,.007),(-.48,5.16,.21,.009),
           (1.04,6.3,.37,.009),(.34,6.5,-.12,.006),(.72,8.4,-.22,.005),(1.9,8.0,.34,.009))
    for j,(u0,t0,q,b) in enumerate(folds):
        a0=u0+.26*np.sin(phi*j+1)
        d=(u-a0+pi)%tau-pi+q*(t-t0)+.069*np.cos(1.7*t+phi)
        pleat+=b*np.exp(-((t-t0)/(1.5+.28*np.sin(j)))**2)*ridge(d/(.14+.032*np.sin(t+j)))
    pleat+=gather(.036*t,u,phi,.44)
    # Shoulder gathers follow the curvature of a set-in sleeve. The long
    # valleys fall off steeply towards the rear armpit, not straight rings.
    cut=2.05+.94*back-.15*up+.052*np.cos(u*5)
    pleat-=.0069*ridge((t-cut)/.23)
    for depth,v,w in ((.006,.45,.21),(.003,.96,.14),(.005,1.39,.21)):
        pleat+=depth*(.52+.48*np.sin(u+.3+v))*ridge((t-cut-v-v*.18*np.cos(3*u+phi)-.07*np.sin(6*u+v)) / w)
    pleat-=.0075*ridge((t-6.69-.65*np.sin(u+phi)-.08*np.cos(u*4))/.17)
    pleat+=.0029*np.cos(13*u+phi)*np.exp(-((t-cut)/.39)**2)
    pleat+=puckers(t,azimuth,phi,rng)
    if inward:
        # Oblique scallops at the cap of the sleeve give way to the
        # rounder elbow pleats. Short troughs fork out of long ones.
        bias=t-cut
        corr=.012*np.cos(3*u+phi)+.041*np.cos(7*u-1.96*t)
        pleat+=.00197*np.sin(27*u+phi+np.sin(8*u-1.7*t))*np.exp(-((bias-.1)/.28)**2)
        for j in range(11):
            root=rng.uniform(.31,1.62)
            skew=rng.uniform(-.52,.13)
            width=rng.uniform(.081,.177)
            span=rng.uniform(.28,.81)
            amp=rng.uniform(.0035,.007)
            t0=rng.uniform(1.96,3.87)
            dist=(u-root+pi)%tau-pi+skew*(t-t0)+corr
            pleat+=amp*np.exp(-((t-t0)/span)**2)*ridge(dist/width)
        arc=t-2.64-.29*np.sin(3*u+phi)-.19*np.cos(2*u-phi)
        pleat-=.0049*np.exp(-((u-.77)/.64)**2)*ridge(arc/.123)
    if s>0:
        # The embroidered left arm patch presses a flatter field under it.
        da=(azimuth-.36+pi)%tau-pi
        upper=squash((.919-abs(da))/.324)*squash((1.167-abs(t-4.02))/.481)
        pleat=pleat*(1-.84*upper)+upper*(.00165*np.cos(6.7*u+phi+t)+.00112*np.sin(3.78*t+.93*u))
    pleat*=squash(t/.8)*squash((16-t)/1.05)
    # Tuck the arm under the seam where it meets the body. Relax shoulders.
    p=core+(r+pleat)[...,None]*up[...,None]*E+(h+pleat)[...,None]*back[...,None]*F
    p[...,2]-=.018*np.maximum(0,np.cos(u))**2*np.exp(-((t-3.2)/2.4)**2)
    return p


def shirt_sleeve(a,s):
    p=arm_skin(a,s)
    n=normals(p,flip=s>0)
    nr,nc=p.shape[:2]
    items=[surface(a.k,'Sleeve',p,a.cloth,a.torso,True,s>0)]
    # Arc of the eased-in seam. Rolled bias bindings at upper arm & elbow.
    def sample(t,u,h=.00084):
        if s==(1 if a.i else -1):
            t=np.interp(t,[0,1.35,4.96,10,16],[0,.065,.50,.73,1])*(nr-1)
        else: t=np.asarray(t)*(nr-1)/16
        u=np.asarray(u)*nc/tau
        return at(p,t,u)+h*at(n,t,u)
    stitch=[]
    for j,(q,b) in enumerate(((2.05,.94),(6.76,.46),(12.03,.12),(15.25,.04))):
        u=np.arange(nc)*tau/nc
        path=q+b*np.sin(u+.27*j)+.066*np.cos(4*u)+.058*np.cos(2*u+q)
        if not j: path=q+b*np.sin(u)-.15*np.cos(u)+.052*np.cos(u*5)
        for off in (0,.14):
            items.append(tube(a,'Sleeve piping',sample(path+off,u,.00046),.0011 if off==0 else .00078,a.tape,loop=True))
        line=sample(path+.078,u,.00074)
        stitch.append(np.vstack((line,line[0])))
    t=np.linspace(.94,15.99,172)
    for az in (1.66,4.73):
        phase=az+.29*np.sin(t*.47-.58)+.039*np.sin(t*1.86+a.i)
        items.append(tube(a,'Sleeve inseam',sample(t,phase,.00064),.00135,a.tape))
        stitch.extend([sample(t,phase+off,.00063) for off in (-.034,.041)])
    if s==(1 if a.i else -1):
        items.append(thread_runs(a,stitch))

    glove_lock(a,items,s)
    if s==(1 if a.i else -1): armhole(a,s,items[0])
    sleeve_pocket(a,s,sample)


def pattern_piece(a,label,skin,mat,flip=False,thick=.001,edge=.00115,par=None):
    par=par or a.torso
    o=surface(a.k,label,skin,mat,par,flip=flip)

    bound=np.concatenate([skin[0],skin[1:,-1],skin[-1,-2::-1],skin[-2:0:-1,0]])
    if thick:
        normal=normals(skin,False,flip)
        rim=np.concatenate([normal[0],normal[1:,-1],normal[-1,-2::-1],normal[-2:0:-1,0]])
        surface(a.k,label+' hem',np.stack((bound,bound-rim*thick)),mat,par,True,flip)
    if edge: tube(a,'Rolled '+label,bound,edge,a.tape,par,loop=True)
    return o


def sleeve_pocket(a,s,sample):
    # Gusset under a three-sided fold with two parallel lines of stitching.
    k=a.k
    flip=s>0
    j=a.i+.51*s
    row=np.linspace(0,1,36)[:,None]; col=np.linspace(-1,1,35)[None,:]
    q=5.01+.11*j
    def flap(x,y,h):
        u=.54+.52*x+.029*y+.023*np.sin(y*4+j)
        t=q+y*2.29+.11*x+.16*np.cos(x*2.2)*y
        return sample(t,u,h[...,None] if isinstance(h,np.ndarray) else h)
    h=(.004+.0031*np.cos(1.52*col)+.00114*np.sin(row*7+col*4+j)+.0008*np.cos(col*9-row*2))
    h*=.23+.77*squash(row/.125)
    h*=1-.78*np.maximum(squash((abs(col)-.8)/.2),squash((row-.89)/.11))
    main=flap(col,row,h)
    pattern_piece(a,'Sleeve pocket',main,a.tape,flip,.002,.00155)
    ht=.009+.003*np.cos(col*1.5)+.00085*np.sin(row*8+col*4+j)
    ht*=.10+.90*squash(row/.43)
    top=flap(1.006*col,.43*row-.081-.047*col*col,ht)
    pattern_piece(a,'Pocket flap',top,a.cloth,flip,.002,.0018)
    if s==(1 if a.i else -1): thread_runs(a,[top[-4],top[-7],top[:,1],top[:,-2],main[:,2],main[:,-3]],radius=.00039)
    pin=top[-10,16]
    vec=normals(top,False,flip)[-10,16]
    rot=V(vec).to_track_quat('Z','Y')
    for r,d,l,m in ((.008,-.0005,.0024,a.tape),(.0068,.001,.002,a.nickel),(.004,.0021,.001,a.dark),(.0021,.0026,.001,a.steel)):
        k.cyl('Pocket stud',pin+d*vec,r,l,m,a.torso,rot,24,.0005)
    if s==1:
        shoulder_flag(a,sample)


def shoulder_flag(a,sample):
    k=a.k
    # Put the shared 50 stars onto a thin backing lying against the uninflated cloth.
    # Positive local X of the decal runs to the rear of the sleeve.
    # A stiffer patch bridges the little gathers in the underlayer.
    # Measure arc lengths on the sleeve so folding the cloth does not
    # stretch the shared artwork. The knots are in metric pattern space.
    half_x,half_y=.054,.0315
    t=np.linspace(4.97,3.07,93)[:,None]
    u=np.linspace(-.36,1.08,119)[None,:]
    def recut(v,stations):
        q=np.concatenate([np.zeros((1,v.shape[1])),
                          np.cumsum(np.linalg.norm(np.diff(v,axis=0),axis=-1),axis=0)])
        q-=q[len(q)//2:len(q)//2+1].copy()
        return np.array([np.interp(stations,s,np.arange(len(v))) for s in q.T]).T
    # Release the bias on the return toward the pocket.
    raw=sample(t+.067*np.sin(2.34*u),u-.019*(t-4),.00348)
    x=np.linspace(-half_x,half_x,79)
    r=recut(raw.transpose(1,0,2),x).T
    tline=at(raw,np.arange(len(raw))[:,None],r)
    z=np.linspace(-half_y,half_y,53)
    i=recut(tline,z)
    ground=at(tline,i,np.arange(len(x))[None,:])
    outward=normals(ground,loop=False)
    def panel(x,z,h):
        i=(z+half_y)*(len(ground)-1)/(2*half_y)
        j=(x+half_x)*(ground.shape[1]-1)/(2*half_x)
        return at(ground,i,j)+at(outward,i,j)*(h-.00348)
    z=np.linspace(.0315,-.0315,25)[:,None]
    x=np.linspace(-.054,.054,42)[None,:]
    # The foot of the outer binding is pinched into the fabric.
    press=np.maximum(squash((abs(x)-.048)/.006),squash((abs(z)-.026)/.0055))
    plate=panel(x,z,(.00211-.00104*press)[...,None])
    pattern_piece(a,'Flag backing',plate,a.tape,True,.00158,.00084)
    # Wrap the long stripes onto the same mesh. Star points come from the
    # factory insignia, whose winding and canton are preserved here.
    flag=a.get('Left arm')
    flag.location=ZERO; flag.rotation_euler=ZERO
    old=flag.data
    mats=list(old.materials)
    # A continuous lattice so neighbouring bands share the same boundary.
    height=shared.IVA_FLAG_H
    m=51; n=13*3+1
    xx,zz=np.meshgrid(np.linspace(-.95*height,.95*height,m),np.linspace(-.5*height,.5*height,n))
    q=panel(xx,zz,.00284)
    pattern_uv=np.stack((xx,zz),axis=-1).reshape((-1,2)).tolist()
    v=q.reshape((-1,3)).tolist(); f=[]; ix=[]
    for r in range(n-1):
        for col in range(m-1):
            b=r*m+col
            f.append((b,b+1,b+m+1,b+m))
            stripe=12-r//3
            ix.append(2 if stripe<7 and col<20 else old.polygons[stripe].material_index)
    for poly in list(old.polygons)[14:]:
        pts=np.array([old.vertices[j].co[:] for j in poly.vertices])
        q=panel(pts[:,0],pts[:,1],.00315)
        pattern_uv.extend(pts[:,:2].tolist())
        f.append(tuple(range(len(v),len(v)+len(q)))); ix.append(poly.material_index)
        v.extend(q.tolist())
    flag.data=k._geo('Folded flag',v,f,mats[0],True)
    for mat in mats[1:]: flag.data.materials.append(mat)
    flag.data.polygons.foreach_set('material_index',ix)
    uv=flag.data.uv_layers.new(name='Pattern')
    corners=np.array([loop.vertex_index for loop in flag.data.loops])
    uv.data.foreach_set('uv',np.asarray(pattern_uv,dtype='f')[corners].ravel())
    bpy.data.meshes.remove(old)
    thread_runs(a,[plate[i] for i in (1,-2)]+[plate[:,i] for i in (1,-2)])

# The rear of a cabin suit isn't hard. The seam swells near the zip and
# tapers into the underside of a rigid bearing. Coordinates for appliqués
# run in the pattern plane, z is actual height above the harness pivot.


def back_azimuth(a):
    # Extra resolution on the shoulder facing into the aisle. Stay
    # periodic across the centre seam, coarser over the hidden breast.
    p=np.arange(N_BODY[1])/N_BODY[1]
    count=.42 if a.i else .58
    return np.interp(p,[0,count-.38,count-.26,count+.26,count+.38,1],
                      [0,.49,1.18,tau-1.18,tau-.49,tau])


def body_skin(a):
    nr,nc=N_BODY
    rng=np.random.default_rng(a.seed+132)
    ctl=[ # depth offset, height, width radius, depth radius
        (0,-.118,.178,.117),(.0,-.066,.205,.145),(.0,.013,.205,.155),
        (-.005,.094,.201,.162),(-.010,.158,.211,.163),
        (-.014,.213,.216,.169),(-.020,.262,.228,.171),
        (-.021,.318,.234,.172),(-.024,.363,.240,.17),
        (-.027,.409,.234,.164),(-.028,.444,.214,.16),
        (-.033,.469,.198,.156),(-.039,.488,.173,.158),
        (-.044,.502,.154,.152),(-.044,.513,.139,.136)]
    t=np.interp(np.linspace(0,1,nr),[0,.40,.63,1],[0,7,10,len(ctl)-1])[:,None]
    u=back_azimuth(a)[None,:]
    c,z,rx,ry=np.moveaxis(spline(ctl,t),-1,0)
    x=-rx*np.sin(u)
    # Start at the spine. Each pull is localised: some reach across a blade,
    # others peter out in the flat field of the sewn abrasion mesh.
    phi=rng.uniform(-pi,pi)
    y=c+ry*np.cos(u)
    d=np.zeros_like(x)
    for j,z0 in enumerate((-.036,.052,.088,.147,.175,.218,.247,.285,.311,.354,.400,.419,.459,.481)):
        az=rng.uniform(-1.7,1.7)
        amp=rng.uniform(.004,.011)
        if z0>.4: amp*=.60
        phase=rng.uniform(0,tau)
        centre=z0+rng.uniform(.009,.032)*np.sin(2*u+phase)+.0041*np.cos(5*u+phase)+.0029*np.sin(9*u+phi)
        env=.15+.85*np.exp(2.3*(np.cos(u-az)-1))
        d+=amp*env*ridge((z-centre)/rng.uniform(.008,.028))
    for s in ARMS:
        for j in range(6):
            z0=.403+.083*rng.random()
            x0=rng.uniform(.072,.199)
            slope=rng.uniform(-1.5,.21)
            valley=x0+(z-z0)*slope+.0035*np.sin(z*70+j+phi)
            d+=rng.uniform(.0026,.0065)*ridge((s*x-valley)/rng.uniform(.008,.022))*np.exp(-((z-z0)/.066)**2)
        d+=.0032*ridge((x*s-.040+.0035*np.sin(z*47))/ .008)
    d+=gather(z,u,phi,.81)
    # Horns of cloth compressed under the tilted neck seal.
    w=squash((z+.118)/.139)*squash((.507-z)/.049)
    d=w*d
    # Bias folds pinched between the neck seal and the set-in sleeve.
    # Strong at the topstitch, dissipating on the broader back.
    rng=np.random.default_rng(a.seed+910)
    behind=squash((np.cos(u)-.33)/.37)
    use=behind*squash((.512-z)/.016)*squash((z-.343)/.056)
    side=(1 if a.i else -1)
    dart=np.zeros_like(x)
    for j in range(16):
        top=rng.uniform(.446,.491)
        root=rng.uniform(.031,.153)
        rake=rng.uniform(.18,1.32)*(-1 if j in (4,7,11) else 1)
        q=side*x-root+rake*(z-top)+.0028*np.sin(76*z+j*.78)
        span=rng.uniform(.017,.043)
        dart+=rng.uniform(.0025,.0057)*np.exp(-((z-top)/span)**2)*ridge(q/rng.uniform(.007,.015))
    for z0 in (.451,.472):
        q=x/(-side*.17)
        seam=z0-.012*np.cos(q*1.60)**4+.00148*np.sin(q*8+a.i)
        dart-=.00189*ridge((z-seam-.0025)/.0046)
        dart+=.00148*np.exp(-((z-seam)/.009)**2)*np.cos(247*x+37*z+.95*np.sin(77*x+phi))
    d+=use*dart*.59
    x-=d*np.sin(u)
    y+=d*np.cos(u)
    y+=front_setback(a,z)*squash(-y/.117)
    zz=z+w*(.0041*np.cos(5*u+17*z+phi)+.0016*np.sin(9*u-z*79))
    zz=zz+use*dart*.27
    p=np.stack((x,y,zz),axis=-1)
    # A little more room across the left shoulder in each back.
    p[...,2]+=.006*np.exp(-((z-.417)/.067)**2)*np.sin(u+phi)
    return p


class Back:
    def __init__(self,a):
        self.a=a
        p=body_skin(a)
        self.p=p
        self.n=normals(p)
        self.surf=surface(a.k,'Pressure garment',p,a.cloth,a.torso,True)
        self.z=np.mean(p[:,:,2],axis=1)
        self.chart=np.r_[back_azimuth(a),tau]

    def coords(self,x,z,h=0):
        z=np.asarray(z)
        row=np.interp(z,self.z,np.arange(len(self.z)))
        # The template stretches a little as it climbs the back.
        rad=np.interp(z,[.008,.148,.311,.4,.449,.469,.488,.512],[.205,.213,.232,.235,.21,.19,.174,.145])
        q=-np.arcsin(np.clip(np.asarray(x)/rad,-1,1))
        col=np.interp(q%tau,self.chart,np.arange(len(self.chart)))
        skin=at(self.p,row,col)
        n=at(self.n,row,col)
        # Use a gently biased offset to keep bindings smooth in tight pinches.
        n=unit(.56*n+.44*np.array([0,1,0]))
        return skin+np.asarray(h)[...,None]*n


def binding(a,b):
    # Irregular joins running into a thin rolled neck seal.
    for z0 in (.227,.451,.472):
        az=back_azimuth(a)
        z=z0+.0018*np.cos(5*az+z0)+.002*np.cos(3*az+a.i)
        if z0>.45:
            z-=.015*np.cos(az)**4
        c=np.arange(N_BODY[1])
        runs=[]
        if z0>.4:
            # End the two rear arcs *under* the armhole reinforcement.
            arcs=np.linspace(-1,1,116)
            zz=z0-.012*np.cos(arcs*pi*.51)**4+.00148*np.sin(arcs*8+a.i)
            xx=arcs*((.174 if a.i else .166) if z0<.47 else (.173 if a.i else .158))
            for dz in (0,.0050):
                # Ease each course under the set-in seam before its edge.
                tuck=.913 if a.i else (.896 if z0>.47 else .874)
                if not dz: tuck+=.012
                h=.0006-.0048*squash((abs(arcs)-tuck)/.042)
                h+=.00059*np.sin(37*arcs+1.9*np.cos(arcs*7+a.i)+dz*60)
                line=b.coords(xx,zz+dz,h+.00026)
                tube(a,'Topstitched yoke',line,.00116 if dz else .00113,a.tape)
                runs.append(line)
            # Distinct pale thread on the two slightly yellowed seam rolls.
            line=np.mean(runs,axis=0)
            thread_runs(a,[r*.84+line*.16+V3(0,.001,.00045) for r in runs],
                        a.sewing,label='Yoke running stitch',radius=.00051,pitch=.00331)
        else:
            row=np.interp(z,b.z,np.arange(len(b.z)))
            line=at(b.p,row,c)+.0007*at(b.n,row,c)
            tube(a,'Topstitched yoke',line,.0011,a.tape,loop=True)
    for s in ARMS:
        z=np.linspace(.064,.233,48)
        x=s*(.162+.014*np.sin(18*z+1.4*a.i)+.0026*np.sin(64*z+s))
        for dx in (0,.0055):
            tube(a,'Side gore',b.coords(x+dx,z,.0008),.0011,a.tape)
        if s==(1 if a.i else -1): thread_runs(a,[b.coords(x+.0025,z,.001)])
    # Gathered cloth flange contacting the crown of the garment.
    u=np.linspace(0,tau,N_BODY[1],endpoint=False)[None,:]
    t=np.linspace(0,1,21)[:,None]
    compress= (.00155*np.sin(28*u+2*a.i+3*t)+.0011*np.cos(41*u-2*t)+.00141*np.cos(16*u+3*t))*(1-.74*t)
    R=.1538+.0072*(1-t)+.0026*np.sin(t*3*pi)+compress
    R+=.00274*ridge((t-.42+.12*np.sin(11*u+a.i))/.18)*(1-.57*t)
    R+=.0017*np.sin(36*u+np.cos(3*u+2*t))*np.sin(pi*t)
    z=.478+.031*t+(.004*np.sin(15*u+t)+.0026*np.cos(8*u-t))*(1-t)
    p=np.stack((-R*np.sin(u),-.044+R*np.cos(u),z),axis=-1)
    seal=surface(a.k,'Gathered neck flange',p,a.tape,a.torso,True)
    seal.data.materials.append(a.welt)
    ids=np.zeros((len(p)-1,p.shape[1]),'i')
    ids[13:15]=1
    ids[18:]=1
    seal.data.polygons.foreach_set('material_index',ids.ravel())
    for j in (5,8,14):
        tube(a,'Roll at flange',p[j],.00137,a.cloth if j==8 else a.tape,loop=True)


def snap(a,centre,n,par,name='Rear fastener',r=.008):
    k=a.k
    rot=V(n).to_track_quat('Z','Y')
    # Pressed rim, recess and dull centre, flush to the fabric.
    for rad,depth,z,mat in ((1.21,.21,.02,a.tape),(1,.215,.10,a.dark),(.89,.221,.24,a.nickel),(.59,.118,.31,a.dark),(.46,.13,.328,a.steel)):
        k.cyl(name,centre+n*r*z,rad*r,depth*r,mat,par,rot,30,r*.058)


def zipper(a,b):
    # Broad shaped flap with a softly turned edge and offset zip tapes.
    y=np.interp(np.linspace(0,1,113),[0,.48,1],[.032,.352,.499])[:,None]
    u=np.linspace(-1,1,21)[None,:]
    phase=a.i*1.33
    mid=.0042*np.sin(26*y+phase)+.0022*np.sin(59*y+phase)+.004*a.i
    for j in range(2):
        x=mid+(.036 if not j else .030)*u+.0048*(j-1)
        lift=.0031+.0015*np.cos(u*1.9)+j*(.004+.0012*np.sin(66*y+u*1.7+phase)+.0023*np.sin(u*4.1+27*y))
        relief=.0016*np.sin(5*u+34*y+phase)*np.sin(y*53)+.0007*np.cos(14*u+22*y+phase)
        p=b.coords(x,y,(lift+relief)*(.68+.32*squash((.498-y)/.042)))
        # Stitched at one edge. The other edge billows away from the zipper.
        p[:,:,1]+=j*(.0039+.0023*np.sin(y*76+phase))*squash((u-.35)/.65)
        pattern_piece(a,'Zip flap' if j else 'Pressure zipper',p,a.cloth if j else a.web,True,.002,.0015)
        if not j:
            n=normals(p,False,True)
            thread_runs(a,[(p+n*.00051)[:,i] for i in (1,2)],radius=.00036)
        if j:
            for off in (2,4,-4):
                tube(a,'Felled zipper seam',p[:,off],.00089,a.tape)
            thread_runs(a,[p[:,3],p[:,-3]])
    # Bound ends and crushed keepers. No thick hard blocks over the soft back.
    for j,z0 in enumerate((.098,.207,.457)):
        t=np.linspace(-1,1,14)[:,None]; x=np.linspace(-1,1,25)[None,:]
        z=z0+.013*t+.0025*np.sin(x*1.5+phase+j)
        px=.003*np.sin(z0*31)+.030*x
        off=.014+.002*np.cos(x*1.4)+.00082*np.sin(t*4+x+phase)+.0007*np.sin(7*x+t)
        tab=b.coords(px,z,off)
        tab[...,1]-=.0038*squash((abs(x)-.76)/.24)
        pattern_piece(a,'Keeper tab',tab,a.tape,True,.0036,.00121)
        thread_runs(a,[tab[k] for k in (1,-2)],radius=.00041)
        n=unit(.24*normals(tab,False,True)[5:10,10:16].mean(axis=(0,1))+np.array([0,.75,.16]))
        snap(a,tab[7,13]+.00122*n,n,a.torso,r=.0066)


def guard(a,b):
    """Silver abrasion mesh over the rear entry. Stagger the two halves
    and bind their edges. Wavy welt, pinched at seams, broad hand creases.
    """
    mesh=a.mat('Abrasion mesh')
    for s in ARMS:
        rng=np.random.default_rng(a.seed+s*72)
        u=np.linspace(0,1,58)[None,:]
        v=np.linspace(0,1,67)[:,None]
        phase=rng.uniform(0,tau)
        x=s*((.147+.005*np.sin(v*5+a.i)-.019*squash((v-.72)/.28))*u+.0042+.0022*np.sin(v*7+a.i))
        z=.249+.173*v+.0053*np.sin(u*4+1.8*v+phase)-.006*u+.003*np.cos(u*6)
        z+=s*(.0038 if a.i else .0019)
        d=.0128-.009*squash(u/.46)+.0012*np.sin(v*23+u*5)
        # Several isolated high lips in foil weave, with much calmer flats.
        d+=.0017*np.sin(v*10+phase+u*4)+.0011*np.sin(u*13+np.sin(v*9)+phase)
        for j in range(9):
            centre=rng.uniform(-.03,1.02)
            g=rng.uniform(0,1)
            tilt=rng.uniform(-.63,.58)
            w=rng.uniform(.026,.078)
            dx=v-centre-(u-g)*tilt+.031*np.cos(6*u+phase+j*.51)
            d+=rng.uniform(.0015,.0039)*np.exp(-((u-g)/.37)**2)*ridge(dx/w)
        d+=.00068*np.sin(31*u+2*np.sin(8*v)+phase)*np.cos(18*v+u*6)
        d+=.00081*np.cos(18*u+14*v+np.sin(12*u)+phase)
        d+=.00105*(np.sin(65*u+v*13+phase)+.5*np.cos(99*u))*(np.exp(-v*13)+np.exp((v-1)*15))
        for j in range(8):
            centre=rng.uniform(.08,1)
            q=u-centre+(v-1)*rng.uniform(-1.32,1.09)+.017*np.sin(v*38+phase)
            d+=rng.uniform(.0019,.0047)*ridge(q/.049)*np.exp(-((v-.90)/.22)**2)
        p=b.coords(x,z,.0028+np.maximum(.0008,d))
        # Let one join ride over the other's turned-in lip.
        p[...,1]+=.0026*(1-u)**9
        flip=s>0
        pattern_piece(a,'Abrasion pad',p,mesh,flip,.00132,.00172)
        n=normals(p,False,flip)
        q=p+n*.00074
        # Sew *around* each mitre, easing away at the four corners.
        def contour(i):
            sub=q[i:-i,i:-i]
            return np.concatenate([sub[0,1:-1],sub[1:-1,-1],sub[-1,-2:0:-1],sub[-2:0:-1,0]])
        tube(a,'Silver binding',contour(2),.00113,mesh,loop=True)
        thread_runs(a,[contour(1)],a.thread,radius=.00037,pitch=.00365)
    # Slider pull, tucked flat into the protective fly
    y=np.linspace(.388,.415,11)
    x=.0031*np.sin(31*y)+.0037
    l=b.coords(x,y,.010)
    tube(a,'Lanyard in flap',l,.00124,a.tape)


def yoke_keep(a,b):
    """Short zip pull stowed flat on the high yoke. The detailed cut of
    this keeper, stud and pull cord is reconstructed. It never carries
    the waist restraint. Side and amount of slack differ between suits.
    """
    s=1 if a.i else -1
    k=a.k
    x0=.114 if a.i else .089
    z0=.471 if a.i else .457
    angle=.141 if a.i else -.084
    flip=s>0
    # The top of the box stitching holds a patch of flattened hook pile.
    # One corner is turned up. Roll an edge back over itself.
    pile=k.mat('Loop pile','988E79' if a.i else '9C957E',.03,.81,noise=740,bump=.00054)
    pile.node_tree.nodes['Principled BSDF'].inputs['Sheen Weight'].default_value=.29
    u=np.linspace(-1,1,31)[None,:]
    v=np.linspace(-1,1,19)[:,None]
    x=s*(x0+.027*u+.0012*np.cos(3*v-.53)+.00076*np.sin(u*9+v))
    z=z0+.0155*v+angle*(s*x-x0)+.00093*np.sin(2*u+a.i)
    h=.0039+.00102*np.sin(5*v+.7*u+2*a.i)+.00132*np.sin(4*u+2*v)
    h+=.0022*squash((u+v-1.42)/.58)
    p=b.coords(x,z,h)
    pattern_piece(a,'Yoke stay',p,pile,flip,.00267,.0011)
    n=normals(p,False,flip)
    P=p+.00065*n
    thread_runs(a,[P[1],P[-2],P[:,2],P[:,-3]],a.thread,label='Yoke hem stitch',radius=.00055,pitch=.00315)
    # The doubled pull leaves the top of the closed zipper. Catch both
    # legs under the stay. The return is a little looser than the lead.
    braid=k.mat('Cord under tab','656353' if a.i else '82795D',.065,.57,noise=770,bump=.00022)
    braid.node_tree.nodes['Principled BSDF'].inputs['Sheen Weight'].default_value=.26
    line=np.linspace(0,1,65)
    for i in (0,1):
        d=.013+.002*i+line*(x0-.011)
        j=i+a.i*2.6
        z=.457+(z0-.457)*line+(.0047-.0069*i)+(.011-.018*i)*np.sin(pi*line)
        z+=.00152*np.cos(6*line+j)
        h=.004+.0079*np.exp(-((d-.027)/.019)**2)
        h+=np.sin(pi*line)*(.0094+.0028*np.sin(7.1*line+j)+.001*i)
        h+=.0025*squash((line-.6)/.26)
        q=b.coords(s*d,z,h)
        path=tube(a,'Stowed zip cord',q,.00235,braid)
        lay=tube(a,'Double twist',q+V3(.00032*s,.00176,.00074),.00061,a.thread)
        # A tiny spring delay as the soft bow touches the binding.
        release=perform.follow_through(a.nudge,1.,hz=4.04-.48*i,damping=.37)
        amp=.0026*np.tanh(86*release[:,2])-.0014*np.tanh(139*release[:,1])
        for ob in (path,lay):
            pts=curvepts(ob)
            pulse(ob,pts+(np.sin(pi*line)**2)[:,None]*V3(.00074*s,.0017,.0032),amp/.0032,'Pull lag')
    # A broad tongue of folded Beta cloth holds the soft line flat.
    # Bell it over the two strands. The outer end locks with a press stud.
    x=s*(x0+.022*u-.0019*v+.00064*np.cos(4*v+a.i))
    z=z0+angle*(s*x-x0)+.0117*v-.00089*np.cos(4*u+2*v)
    h=.0068+.0078*np.exp(-((u+.51)/.41)**2)+.0011*np.cos(6*v+2*u)
    h+=.00146*np.sin(5*u+v+2*a.i)+.0028*squash((u-.59)/.41)
    p=b.coords(x,z,h)
    # Lessen the small wrinkles under the actual stud.
    fix=22
    q=perform.gauss(p.reshape(len(p),-1),1.6).reshape(p.shape).transpose(1,0,2)
    q=perform.gauss(q.reshape(len(q),-1),2.4).reshape(q.shape).transpose(1,0,2)
    p=.42*p+.58*q
    p+=.00134*normals(p,False,flip)
    pattern_piece(a,'Retaining tongue',p,a.web,flip,.0028,.0012)
    n=normals(p,False,flip)
    q=p+n*.00064
    thread_runs(a,[q[2],q[-3],q[:,2],q[:,4]],a.sewing,label='Double tack',radius=.00055,pitch=.00331)
    tube(a,'Pressed in hem',q[:,6],.00077,a.welt)
    # Swaged snap with a dark nut, pressed rim and dimple at centre.
    # One rigid datum moves with the cloth rather than bending the metal.
    normal=unit(n[6:13,fix-3:fix+4].mean(axis=(0,1)))
    socket=k.empty('Press stud seat',p[9,fix],V(normal).to_track_quat('Z','Y'),a.torso)
    socket['rigid on cloth']=True
    dim=k.mat('Pressed black steel','44403D',.66,.268,noise=184,bump=.00004)
    shape=[(.009,-.002,a.welt),(.009,.00091,a.welt),(.0079,.00178,a.nickel),
           (.0075,.003,dim),(.0068,.00377,a.nickel),(.00642,.00405,a.nickel),
           (.00583,.00395,a.dark),(.00553,.00329,dim),(.004,.00374,dim),
           (.002,.00425,a.dark),(.00001,.00387,a.dark)]
    t=np.arange(32)*tau/32
    pts=np.array([np.stack([r*np.cos(t),r*np.sin(t),z+0*t],axis=1) for r,z,m in shape])
    stud=surface(k,'Stud',pts,a.welt,socket,True)
    pal=list(dict.fromkeys([x[2] for x in shape]))
    for m in pal[1:]:stud.data.materials.append(m)
    stud.data.polygons.foreach_set('material_index',[pal.index(m) for _,_,m in shape[:-1] for j in t])
    # A few raised thread loops where the cut end works against the tab.
    rng=np.random.default_rng(a.seed+813)
    for _ in range(8):
        j=rng.integers(1,len(P)-2)
        start=P[j,-1]
        far=P[j+1,-1]
        tube(a,'Unpicked hook',[start,(start+far)*.5+V3(s*rng.uniform(.0014,.0043),.00086,.0015),far],
             rng.uniform(.00027,.00061),a.thread)


def tailoring(a):
    a.remove(['Pressure garment','Body seam','Body panel','Pressure zipper',
              'Zip flap','Bound edge','Abrasion pad','Pull tab','Back snap',
              'Neck cloth','Neck seam'])
    back=Back(a)
    binding(a,back)
    zipper(a,back)
    guard(a,back)
    yoke_keep(a,back)

# ---------- pressure helmet ----------
# The shell has two real optical surfaces and an open neck with a seal.
# Use a slightly longer lower meridian to get to the neck diameter, keep
# a spherical crown, and ease the curvature change across the equator.


def shell_r(z):
    seam=squash((z-SHELL_EQUATOR+.021)/.042)
    a=.225*(1-seam)+(SHELL_Z-SHELL_EQUATOR)*seam
    return SHELL_H*np.sqrt(np.maximum(0,1-((z-SHELL_EQUATOR)/a)**2))


def shell_y(x,z):
    return 1.014*np.sqrt(np.maximum(0,shell_r(z)**2-x**2))


def optical_polymer(a):
    import assets
    m=a.mat('Pressure bubble')
    nd=m.node_tree.nodes
    lk=m.node_tree.links.new
    for node in list(nd):
        if node.type in ('FRESNEL','MIX_SHADER'): nd.remove(node)
    clear=next(n for n in nd if n.type=='BSDF_TRANSPARENT')
    clear.inputs[0].default_value=(.984,.989,.994,1)
    bs=nd.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(.987,.995,.999,1)
    bs.inputs['Metallic'].default_value=0
    bs.inputs['Transmission Weight'].default_value=1
    bs.inputs['IOR'].default_value=1.586
    bs.inputs['Roughness'].default_value=SHELL_ROUGH
    # True transmission to the camera and instruments, undistorted paths
    # on diffuse bounces. Avoid having to sample a caustic to light the cap.
    typ=nd.new('ShaderNodeLightPath')
    typ.location=(-630,340)
    gate=nd.new('ShaderNodeMath'); gate.operation='MAXIMUM'
    gate.location=(0,360)
    lk(typ.outputs['Is Diffuse Ray'],gate.inputs[0]); lk(typ.outputs['Is Shadow Ray'],gate.inputs[1])
    mix=nd.new('ShaderNodeMixShader'); mix.location=(461,130)
    clear.location=(155,310)
    lk(gate.outputs[0],mix.inputs[0]); lk(bs.outputs[0],mix.inputs[1]); lk(clear.outputs[0],mix.inputs[2])
    lk(mix.outputs[0],nd['Material Output'].inputs[0]); nd['Material Output'].location=(710,150)
    if WIPE: assets.imperfect(m,'acg_surfaceimperfections003',amount=WIPE,scale_m=.326,seed=a.seed%16)
    return m


def stock(a,shell,mat,ncols,off):
    """A few fine arcs from cleaning the polycarbonate and traces from
    handling the back of the helmet. Unwrapped around the OUTSIDE only.
    Scratch and polish masks are generated in shell coordinates at build
    time. They change the glass response, with no extra optical surface.
    """
    w,h=2048,768
    rng=np.random.default_rng(a.seed+4533)
    layer=np.zeros((h,w,4),np.float32)
    layer[:,:,3]=1.
    def mark(q,z,length,width,phi,sweep,amp,smear=False):
        # Coordinates in mm along the wall. Approximate its meridional
        # stretch over the (small) extent of each mark.
        rad=shell_r(z)
        u_step=tau*rad/w
        v_step=.31/h*min(2.,SHELL_H/rad)
        cx=w*(.5+q/tau)-.5
        cy=h*z/.31-.5
        margin=.68*length+1.3*width
        x0,x1=max(0,int(cx-margin/u_step)),min(w,int(cx+margin/u_step)+2)
        y0,y1=max(0,int(cy-margin/v_step)),min(h,int(cy+margin/v_step)+2)
        x=(np.arange(x0,x1)[None,:]-cx)*u_step
        y=(np.arange(y0,y1)[:,None]-cy)*v_step
        u=(x*cos(phi)+y*sin(phi))*(2/length)
        v=y*cos(phi)-x*sin(phi)-sweep*u**2
        if smear:
            # Broken ends of wiped pads. The film stays a polish, not
            # an opaque fingerprint or a source of light.
            a0=rng.uniform(-pi,pi)
            profile=np.exp(-1.83*(u*u+(v/width)**2)**1.65)
            stream=(.7+.16*np.sin(2261*v+2*u+2.7*np.sin(817*v+a0))
                    +.16*np.cos(678*v-1.8*u+a0)+.12*np.sin(9600*v+u))
            layer[y0:y1,x0:x1,1]+=amp*profile*stream
        else:
            v+=.000061*np.sin(14*u+q*3)
            layer[y0:y1,x0:x1,0]+=amp*np.exp(-(v/width)**2)*squash((1-abs(u))/.36)
    side=-1 if a.i else 1
    places=[(.53,.191,.94),(.42,.203,-.44),(.741,.181,.36),(.176,.143,-1.71),
            (1.12,.114,-.89),(1.56,.166,.39),(1.37,.24,-.74),(.16,.244,.51),(.82,.063,-.16)]
    for q,z,tilt in places:
        q=q*side+rng.uniform(-.109,.109)
        z=z+rng.uniform(-.008,.008)
        for j in range(rng.integers(3,7)):
            mark(q+rng.normal(0,.032),z+rng.uniform(-.0047,.005),
                 rng.uniform(.006,.04),rng.uniform(.00017,.00048),side*tilt+rng.normal(0,.083),
                 rng.uniform(-.002,.0013),rng.uniform(.39,.89))
    for q,z,ang in ((.673,.171,.91),(.814,.160,1.17),(1.11,.069,-.86),(.387,.082,.27)):
        mark(side*q,z+rng.uniform(-.008,.008),rng.uniform(.027,.042),rng.uniform(.008,.012),
             side*ang,.0019,.88,True)
    np.clip(layer,0,1,out=layer)
    im=bpy.data.images.new(a.pre+'.Exterior polish',w,h,alpha=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(layer.ravel())
    im.update()
    im.pack()
    # Keep the seam against the cut-off front of the cap. The second
    # side of the shell (and the rim) samples the clear bottom margin.
    mesh=shell.data
    pos=np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',pos.ravel())
    uv=np.zeros((len(pos),2),'f')
    uv[:off,0]=(np.arange(off)%ncols/ncols+.5)%1
    uv[:off,1]=pos[:off,2]/.31
    loops=np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index',loops)
    on=uv[loops]
    on[-10*ncols:]=0.
    cols=on[:-10*ncols,0].reshape(-1,4)
    cols[(np.ptp(cols,axis=1)>.5)[:,None]&(cols<.1)]+=1.
    pat=mesh.uv_layers.new(name='Polycarbonate')
    pat.data.foreach_set('uv',on.ravel())
    tree=mat.node_tree
    nd=tree.nodes; lk=tree.links.new
    prop=nd['Principled BSDF']
    mask=nd.new('ShaderNodeTexImage')
    mask.location=(-1370,-1220)
    mask.image=im
    ch=nd.new('ShaderNodeSeparateColor');ch.location=(-1020,-1220)
    lk(mask.outputs[0],ch.inputs[0])
    r=prop.inputs['Roughness'].links[0].from_socket
    for i,val in enumerate((.362,.194)):
        add=nd.new('ShaderNodeMath');add.operation='MULTIPLY_ADD'
        add.location=(-810+210*i,-1220)
        lk(ch.outputs[i],add.inputs[0])
        add.inputs[1].default_value=val
        lk(r,add.inputs[2])
        r=add.outputs[0]
    lk(r,prop.inputs['Roughness'])
    # Light scattered by the cut walls of a scratch.
    trans=nd.new('ShaderNodeMath');trans.operation='MULTIPLY_ADD'
    trans.location=(-400,-1390)
    lk(ch.outputs[0],trans.inputs[0])
    trans.inputs[1].default_value=-.148
    trans.inputs[2].default_value=1.
    lk(trans.outputs[0],prop.inputs['Transmission Weight'])


def bubble(a):
    a.remove(['Pressure bubble'])
    k=a.k
    m=optical_polymer(a)
    nr,nc=N_SHELL
    # Rings tighten up across the crown to give a continuous return.
    z=np.r_[np.linspace(.009,SHELL_EQUATOR,nr//3,endpoint=False),
            SHELL_EQUATOR+(SHELL_Z-SHELL_EQUATOR)*np.sin(np.linspace(0,pi*.5,nr-nr//3,endpoint=False))][:,None]
    u=np.arange(nc)[None,:]*tau/nc
    x=-shell_r(z)*np.sin(u); y=shell_r(z)*1.014*np.cos(u)
    p=np.stack((x,y,np.broadcast_to(z,x.shape)),axis=-1)
    # Use a smooth normal at the pole on both sides. Rim is let into
    # the gasket below. A small bevel is hidden by the locking band.
    # Faint flow lines where the clear stock was formed. The waviness
    # goes through the wall. Keep both the seal and pole undisturbed.
    fade=squash((z-.046)/.085)*squash((SHELL_Z-z)/.081)
    wave=np.sin(7*u+.91*np.sin(96*z+a.i)+a.i)+.44*np.cos(13*u+101*z+1.16*a.i)
    wave+=.20*np.sin(19*u-136*z+.93*np.sin(10*u+43*z+a.i))
    p+=normals(p)*(.000070*wave*fade)[...,None]
    n=normals(p)
    n[-1]=unit(p[-1]-np.array((0,0,SHELL_EQUATOR)))
    inn=p-SHELL_WALL*n
    v=p.reshape((-1,3)).tolist()+[(0,0,SHELL_Z)]
    off=len(v)
    v+=inn.reshape((-1,3)).tolist()+[(0,0,SHELL_Z-SHELL_WALL)]
    f=[]
    for r in range(nr-1):
        for j in range(nc):
            b=r*nc+j; c=r*nc+(j+1)%nc
            f.append((b,c,c+nc,b+nc))
            f.append((b+off,b+off+nc,c+off+nc,c+off))
    for j in range(nc):
        h=(j+1)%nc
        b=(nr-1)*nc+j; c=(nr-1)*nc+h
        f.extend([(b,c,off-1),(b+off,2*off-1,c+off),(h,j,j+off,h+off)])
    shell=k.mesh('Pressure bubble',v,f,m,a.dome,True)
    stock(a,shell,m,nc,off)


def headset(a):
    """Cloth communications carrier inside the helmet. Divided crown,
    filled ear pouches, soft grommeted wiring. Closed black hood throughout.
    """
    a.remove(['Hood','Occlusion','Center cloth','Cap seam','Ear cup','Communication lead','Mic boom','Microphone'])
    k=a.k; par=a.head
    crown=k.mat('Chamois skullcap','EFECD7' if a.i else 'E8E5D9',.026,.67,noise=590,bump=.00014)
    twill=k.mat('Black twill','3A3838' if a.i else '323136',.023,.72,noise=715,bump=.00018)
    boot=k.mat('Audio covers','303033' if a.i else '29282B',.032,.49,noise=570,bump=.00012)
    edging=k.mat('Folded binding','706962' if a.i else '534F4A',.046,.59,noise=280,bump=.00019)
    yarn=k.mat('Cable braid','978D81' if a.i else '78756B',.072,.58,noise=720,bump=.00013)
    vinyl=k.mat('Audio lead','282828',.031,.24,noise=112,bump=.00004)
    cer=k.mat('Phenolic isolator','D3CEB9',.105,.38,noise=313,bump=.00006)
    collar=k.mat('Joint insulation','6A6259' if a.i else '514F4E',.14,.351,noise=222,bump=.000063)
    fibre_thread=k.mat('Bound cap seam','DBD2C3' if a.i else 'C1BCAC',.062,.48,noise=517,bump=.000074)
    for mat in (twill,crown,boot,edging):
        bs=mat.node_tree.nodes['Principled BSDF']
        bs.inputs['Sheen Weight'].default_value=.24 if mat==crown else .263
        if a.i and mat in (twill,boot):
            bs.inputs['Sheen Weight'].default_value=.33 if mat==twill else .306
        bs.inputs['Sheen Roughness'].default_value=.407 if mat==crown else .37
        bs.inputs['Specular IOR Level'].default_value=.388
    # Asymmetric sagittal outline from nape to brow. The forward volume
    # is a light trap with no facial modelling.
    rows=[(.031,.026),(.055,.043),(.077,.073),(.096,.103),
          (.104,.145),(.101,.176),(.089,.208),(.064,.237),
          (.027,.253),(-.015,.257),(-.053,.25),(-.085,.233),
          (-.104,.211),(-.109,.182),(-.104,.135),(-.098,.095),
          (-.085,.064),(-.067,.035),(-.029,.023)]
    ctr=.136
    nr,nc=N_CAP
    t=np.linspace(0,len(rows),nc,endpoint=False)[None,:]
    yy,zz=np.moveaxis(spline(rows[-1:]+rows+rows[:2],t+1),-1,0)
    v=np.linspace(-pi*.499,pi*.499,nr)[:,None]
    c=np.cos(v)
    z=ctr+(zz-ctr)*c
    y=(yy+.004)*c-.004
    phase=2.9*a.i
    x=(.093-.012*squash((.112-z)/.078)-.004*squash((.057-y)/.18))*np.sin(v)
    ring=np.sqrt(((z-.135)/.061)**2+((y-.002)/.051)**2)
    # Snug spring-back and a crease where the radio cups are sewn in.
    stretch=.17*(y-.024)*np.sin(v*3)+.005*np.sin(2.4*t+phase)*np.sin(v)
    x+=stretch*c*squash((ring-.23)/.6)
    x+=np.sin(v)*(.017*(1-squash((ring-.28)/.87))+.0016*np.exp(-((ring-1.)*18)**2))
    p=np.stack((x,y,z),axis=-1)
    N=normals(p)
    crease=.00105*(np.sin(9*v+1.73*t+phase)+.45*np.cos(2.39*t-12*v))*np.sin(v*11+np.cos(2*t))
    crease+=.00043*np.sin(23*v+t*6.71+np.cos(t*2.03))
    # Ease and pucker where the twill section is gathered into the crown.
    crease+=.00154*np.sin(7.1*t+v*5+phase)*np.exp(-((abs(v)-.61)/.142)**2)
    crease+=.00097*np.sin(t*3.74+np.sin(5*v)+phase)*np.exp(-((t-8.71)/2.92)**2)
    for s in ARMS:
        for j in range(5):
            w=.039+.009*sin(3*j+.34)
            vein=s*v-.56-(t-5-j)*(.14+.047*s)+.09*np.cos(t*1.73+j)
            crease+=.0024*np.exp(-((t-6-j*.62)/2)**2)*ridge(vein/w)
        crease-=.00153*ridge((v*s-.498)/.047)
    crease*=squash((ring-.54)/.71)*squash(c/.28)
    # Broad lapped seam puckers radiate away from the cup. A little
    # character in the chamois where it is eased over the crown.
    crease+=.0027*np.exp(-((ring-1.033)/.27)**2)*np.cos(5.61*t+phase+v*17+np.cos(t*.76))
    crease+=.00084*np.exp(-((t-8.)/2.2)**2)*ridge((v-.042*np.sin(t+phase))/.088)
    crease+=.00074*np.exp(-((t-5.38)/1.91)**2)*ridge((v+.078*np.sin(t*1.29+phase)+.237)/.074)
    p+=crease[...,None]*N
    N=normals(p)
    hood=surface(k,'Hood',p,twill,par,True)
    for i in (0,-1):
        k.mesh('Reinforced centre',p[i].tolist(),[tuple(range(nc))],boot,par)
    hood.data.materials.append(crown)
    hood.data.materials.append(boot)
    hood.data.materials.append(a.shadow)
    left,right=28,54
    # White front-to-back strip, dark flanks and the headphone pockets.
    color=np.zeros((nr-1,nc),dtype='i')
    color[np.where(ring[:-1,:]<1.038)]=2
    color[left:right,5:97]=1
    color[:,101:140]=3
    hood.data.polygons.foreach_set('material_index',color.ravel())
    # The ends of the polar chart meet inset circular microphone sockets.
    for s,row in ((-1,left),(1,right)):
        slot=p[row,4:98]+.00072*N[row,4:98]
        tube(a,'Joint at crown',slot,.00192,edging,par)
        line=p[row+s,4:98]+.00079*N[row+s,4:98]
        thread_runs(a,[line],fibre_thread,par,'Crown topstitch',.00065,.00342)
        line=p[row-s,5:98]+.00066*N[row-s,5:98]
        thread_runs(a,[line],a.thread,par,'On chamois',.00046,.0032)
    # Narrow light topstitch around the reinforcement above the ear
    # pocket, following the cut seen in the simulator suit reference.
    for s in ARMS:
        rr=np.linspace(-1,1,11)[:,None]
        cc=np.linspace(-1,1,22)[None,:]
        row=41+s*(19.0+1.86*rr+.39*np.sin(1.7*cc+.43*a.i))
        col=(8.96+.104*a.i+.73*cc+.038*rr)*nc/len(rows)
        v=at(p,row,col)
        n=at(N,row,col)
        q=v+n*(.00084+.00029*np.sin(2*cc+rr+phase))[...,None]
        patch=surface(k,'Crown reinforcement',q,boot,par,False,s<0)
        hem=np.concatenate((q[0],q[1:,-1],q[-1,-2::-1],q[-2:0:-1,0]))
        tube(a,'Black reinforcement piping',hem,.00127,twill,par,True)
        q+=.00073*n
        r=q[1:-1,1:-1]
        run=np.concatenate((r[0],r[1:,-1],r[-1,-2::-1],r[-2:0:-1,0]))
        thread_runs(a,[np.vstack((run,run[0]))],fibre_thread,par,'Audio bar tack',.00076,.00323)
    # The crown panel keeps its shape as the head turns. A little pinch
    # over a short dart is visible against the dark woollen cloth.
    for row in (20,62):
        i=np.arange(42,74)
        x0=1 if row==20 else -1
        q=row+.67*np.sin(.106*i+a.i)+.88*np.sin(i*.086)
        # Back the dart into the ear pocket at each end.
        tuck=1-squash(np.minimum(i-i[0],i[-1]-i)/5.)
        q=q-1.43*x0*tuck
        t=at(p,q,i)+at(N,q,i)*(.00051-.00236*tuck[:,None])
        tube(a,'Gather at crown',t,.00056,edging,par)
        qt=q+.65*x0
        line=at(p,qt,i)+at(N,qt,i)*(.00042-.0016*tuck[:,None])
        thread_runs(a,[line],yarn,par,'Dart',.00038)
    for j in (5,96):
        tube(a,'Edge at nape',p[left:right+1,j]+.00062*N[left:right+1,j],.00154,edging,par)
    for s in ARMS:
        # Offset around the ear: the ear cup is INSIDE its textile sleeve.
        rr=strip_at_radius(p,N,ring,s,1.035)
        under=strip_at_radius(p,N,ring,s,1.125)
        tube(a,'Grosgrain surround',rr,.00211,edging,par,True)
        lip=strip_at_radius(p,N,ring,s,.893)
        tube(a,'Edge of receiver',lip,.00166,collar,par,True)
        thread_runs(a,[np.vstack([under,under[:1]])],yarn,par,'Sewn earcup',.00072,.00327)
        # A second seam turns down to the base of each microphone.
        tag=rr[30:84]
        tube(a,'Baffle edge',tag+V3(.001*s,0,0),.00078,yarn,par)
        side=V((s*.106,-.018,.102))
        for dx,r,dep,mat in ((-.004,.011,.01,boot),(.002,.007,.004,a.dark),(.0046,.0048,.002,a.nickel),(.0059,.0035,.0016,a.dark)):
            k.cyl('Flexible hinge',side+V((s*dx,0,0)),r,dep,mat,par,(0,pi/2,0),n=18,bevel=.0006)
        # The pale triangular insulator just above the microphone pivot
        # lies on the black ear pocket. Lean it in toward the head.
        corners=[(-.0118,.0097),(-.0094,.0159),(.0178,.0198),(.0204,.0172),
                 (.0058,-.0016),(-.0042,-.0042)]
        verts=[(s*(.1093+d+.132*w-.16*z),w-.018,z+.102)
               for d in (-.0028,.00113) for w,z in corners]
        faces=[tuple(reversed(range(6))),tuple(range(6,12))]+[
            (l,(l+1)%6,6+(l+1)%6,l+6) for l in range(6)]
        k.mesh('Microphone cheek',verts,faces if s<0 else [f[::-1] for f in faces],cer,par,bevel=.00101)
        tube(a,'Mic backing',[(s*.105,-.031,.105),(s*.107,-.027,.12),
                              (s*.11,.0,.124),(s*.106,.007,.122)],.00251,vinyl,par)
        k.cyl('Mic pivot stud',(s*.111,-.02,.103),.0043,.00345,collar,par,(0,pi/2,0),n=18,bevel=.0005)
        k.cyl('Pivot centre',(s*.113,-.02,.103),.00221,.00097,a.nickel,par,(0,pi/2,0),n=16,bevel=.00029)
        # Pressed black neck shroud meets the dark interior of the ring.
        start=(s*.105,-.019,.1)
        pts=[start,(s*.10,-.039,.086),(s*.083,-.071,.069),(s*.046,-.108,.069),(s*.025,-.112,.072)]
        boom=spline(pts,np.linspace(0,4,40))
        tube(a,'Mic boom',boom,.00321,vinyl,par)
        for ix,m in ((2,collar),(7,a.nickel),(24,collar),(32,edging)):
            k.rod('Boom ferrule',boom[ix],boom[ix+1],.00391,m,par,12)
        # A small rib in the soft rubber wind guard.
        k.rod('Mic end',boom[-4],boom[-1],.00648,vinyl,par,16)
        k.ball('Microphone',pts[-1],.0102,boot,par,(1.27,.73,.88),n=18)
    # This lead comes off the rear of the right cup and enters under the bib.
    k.ball('Cable exit',(-.103,.023,.113),.0083,edging,par,(.71,1.29,1.),n=20)
    k.rod('Wire protector',(-.104,.023,.113),(-.099,.044,.107),.00555,boot,par,12)
    cable=[(-.104,.024,.113),(-.096,.051,.105),(-.078,.08,.094),(-.068,.084,.079),
           (-.067,.08,.051),(-.044,.085,.029),(-.014,.068,-.017)]
    route=spline(cable,np.linspace(0,len(cable)-1,67))
    tube(a,'Communication lead',route,.00424,vinyl,par)
    k.rod('Audio jack',route[4],route[11],.00616,collar,par,16)
    for j in (9,12):
        k.rod('Jack ring',route[j],route[j+1],.00651,a.nickel,par,16)
    for j in (20,23,26,29):
        k.rod('Lead sleeve',route[j],route[j+1],.00495,edging,par,12)
    # Cloth gathered behind the bearing under the nape.
    u=np.arange(74)[None,:]*tau/74
    t=np.linspace(0,1,25)[:,None]
    r=.081+.004*np.cos(7*t+np.cos(u*5))+.009*squash((t-.3)/.41)
    r=r+.0018*np.cos(13*u+np.cos(2*pi*t)+a.i)+.0014*np.cos(22*u-3*t)
    z=-.016+t*.103+.00271*np.cos(7*u+t)
    p=np.stack((r*np.cos(u),-.001+r*1.016*np.sin(u),z),axis=-1)
    surface(k,'Pressure hood',p,twill,par,True)
    for kr in (6,8,20): tube(a,'Neck edge',p[kr],.00121,edging,par,True)
    k.ball('Acoustic lining',(0,-.004,.049),.075,boot,par,(.984,1.086,.93),n=34)
    k.cyl('Inside the seal',(0,0,.0004),.139,.013,boot,a.dome,n=80,bevel=.0035)
    u=np.arange(80)[None,:]*tau/80
    t=np.linspace(0,1,19)[:,None]
    r=.136-.072*t+.004*np.sin(t*9+np.cos(u*7+t))+.0042*np.sin(u*9+3*t)
    p=np.stack((r*np.cos(u),r*np.sin(u),.001+.032*t+.0025*np.sin(6*u+8*t)),axis=-1)
    surface(k,'Inner cloth',p,edging,a.dome,True)


def strip_at_radius(p,n,rad,s,r):
    # Trace the measured cup outline in parameter space.
    col=np.arange(p.shape[1])
    ix=np.arange(p.shape[0]//2,len(p) if s>0 else -1,s)
    idx=np.array([np.interp(r,rad[ix,j][::-1],ix[::-1]) for j in col])
    return at(p,idx,col)+.00085*at(n,idx,col)


def V3(x,y,z):
    return np.array((x,y,z))


def rear_pad(a):
    """A flattened horseshoe seat moulded to the back half of the bubble.
    Rounded welt and a cloth tape against the blue foam edge.
    """
    a.remove(['Blue rear pad','Pad trim','Retainer tab'])
    k=a.k
    par=a.dome
    blue=a.mat('Head pad')
    facing=k.mat('Blue pad sleeve','769EC0' if a.i else '466D99',.03,.55,noise=576,bump=.00029)
    piping=k.mat('Rear pad piping','D1DBD9' if a.i else 'AEBACA',.022,.52,noise=763,bump=.00032)
    dye=k.mat('Deep blue fold','395F8A' if a.i else '244466',.05,.54,noise=402,bump=.00011)
    for m in (blue,facing,dye):
        velvet=m.node_tree.nodes['Principled BSDF']
        velvet.inputs['Sheen Weight'].default_value=.22
        if a.i and m!=blue:
            velvet.inputs['Sheen Weight'].default_value=.34 if m==facing else .275
        velvet.inputs['Sheen Roughness'].default_value=.42
    # Arc follows the shell profile. The open end reaches close to the
    # earphones, pinched under the retainers. Blue side is visible through the wall.
    nr,nc=N_PAD
    theta=np.linspace(-.226,pi+.226,nr)[:,None]
    phi=np.linspace(-pi,pi,nc,endpoint=False)[None,:]
    w=np.sign(np.cos(phi))*np.abs(np.cos(phi))**.55
    h=np.sign(np.sin(phi))*np.abs(np.sin(phi))**.64
    t=squash(np.minimum(theta+.226,pi+.226-theta)/.127)
    radius=(.011+.006*t+.0011*np.cos(theta*7+a.i))*(w+.024*np.cos(theta*13+phi))
    radius+=w*(.00062*np.cos(22*theta+.79*np.sin(7*theta)+a.i)+.00041*np.sin(38*theta+phi+a.i))
    radius-=w*.00196*(np.exp(-((theta+.095)/.046)**2)+np.exp(-((theta-pi-.076)/.049)**2))
    x=(.093+radius)*np.cos(theta)
    z=.086+(.118+radius)*np.sin(theta)
    # Thicker through the occiput, crescent tapers at the two ends.
    y=shell_y(x,z)-.0067-(.0135+.003*np.sin(theta))*((1-h)*(.53+.47*t))
    y-=.00055*np.cos(theta*32+np.cos(theta*14)+phi)*(.5+.5*t)
    p=np.stack((x,y,z),axis=-1)
    pad=surface(k,'Blue rear pad',p,blue,par,True,False)
    pad.data.materials.append(facing)
    mask=np.zeros((nr-1,nc),'i'); mask[:,22:38]=1
    pad.data.polygons.foreach_set('material_index',mask.ravel())
    # Close both moulded ends without any squared-off retaining blocks.
    for j in (0,-1):
        cap=k.mesh('End of cushion',p[j].tolist(),[tuple(range(nc))],dye,par)
        tube(a,'Pad binding',p[j],.00129,piping,par,True)
    for j,mat in ((19,dye),(23,piping),(36,dye),(38,piping)):
        tube(a,'Pad selvage',p[:,j],.00142 if j!=23 else .00096,mat,par)
    n=normals(p,True,False)
    thread_runs(a,[p[:,j]+n[:,j]*.0007 for j in (24,35)],piping,par,'Blue lock stitches',.00053,.0043)
    for j in (4,6,nr-7,nr-5):
        tube(a,'Pad end seam',p[j],.00123,dye,par,True)
    for start in (0,nr-12):
        # The blue cover rolls around a small reinforcement, finished
        # with two transverse bands. Short lighter stitches at the pinch.
        index=start+np.array([1,3,6,8,11])
        rows=p[index,23:38]+.00094*n[index,23:38]
        s=surface(k,'Cushion gusset',rows,facing,par)
        tube(a,'Seat cross tape',rows[0],.00103,piping,par)
        tube(a,'Seat tuck',rows[-2],.00104,dye,par)
        thread_runs(a,[rows[2]],a.sewing,par,'Cover bar tack',.00055,.0034)
    backing=k.mat('Binding off white','C4BAA9',.045,.6,noise=574,bump=.0001)
    # A length of darker pile tape holds the pad. It is flush against the
    # inside of the shell at its back, buried in the foam at its front.
    # Specify depth normal to the curved wall, not distance in Y.
    U=np.linspace(0,tau,16,endpoint=False)[None,:]
    rad=.0064*np.cos(U)
    xx=(.093+rad)*np.cos(theta)
    zz=.086+(.118+rad)*np.sin(theta)
    yy=shell_y(xx,zz)
    slope=np.hypot(xx,yy)/np.maximum(yy,.035)
    slip=.00272*slope*(1+.24*squash((zz-.145)/.07))
    yy-=slip+.0037*(1+np.sin(U))
    foot=np.stack((xx,yy,zz),axis=-1)
    surface(k,'Pad mounting',foot,dye,par,True,True)
    for j in (0,-1):
        k.mesh('Closure',foot[j].tolist(),[tuple(range(16))],dye,par)
    # Edge tape at the ends of the cushion folds back on itself.
    for i0 in (4,nr-7):
        patch=p[i0:i0+3]+n[i0:i0+3]*.00085
        surface(k,'Tucked end',patch,dye,par,True)
    # Short, radiused retainers inside the bottom of the shell. Their
    # lower ends disappear behind the gasket. The turned hems retain
    # some of the bend left by each operation of the lock.
    rng=np.random.default_rng(a.seed+301)
    worn=k.mat('Darkened tape','908474',.03,.69,noise=431,bump=.00033)
    light=k.mat('New tab','E7E1D2',.016,.59,noise=312,bump=.00015)
    for j in range(N_RETAINERS):
        angle=radians(90+8.33*(j-(N_RETAINERS-1)*.5)+rng.uniform(-1.15,1.15)+.51*a.i)
        ht=.0251+rng.uniform(-.0014,.0012)
        dist=shell_r(ht)+.00205*np.sin(angle)**2-.00565
        twist=rng.normal(0,.046)
        if j==(6 if not a.i else 2): twist+=.173
        pivot=k.empty('Retainer',(dist*cos(angle),dist*sin(angle),ht),
                      (-.357+rng.uniform(-.024,.025),twist,angle-pi/2),par)
        k.box('Retainer seat',(0,-.0019,-.0038),(.0126,.0033,.0209),dye,pivot,bevel=.0012)
        width=rng.uniform(.0042,.00527)
        high=rng.uniform(.006,.0103)-(.0048 if j==(5 if not a.i else 1) else 0)
        shade=worn if (j+a.i)%4==1 else light if j==7-5*a.i else backing
        z=np.linspace(-.0108,high,9)[:,None]
        u=np.linspace(-1,1,7)[None,:]
        x=width*u+.00037*np.cos(4*u-z*208+j)
        y=.00022+.00049*np.cos(4*u+89*z+j)+.00024*np.cos(z*197+j)
        y+=.00117*squash((z-high+.0046)/.0046)
        p=np.stack((x,y,z-.00063*u*u+.00048*np.sin(2*u+j)),axis=2)
        pattern_piece(a,'Retainer tab',p,shade,True,.00197,.00044,pivot)
        for b in (1,-2):
            tube(a,'Folded edge',p[:,b],.00054,a.tape,pivot)
        hook=p[-1]
        tube(a,'Retaining lip',hook,.00117,backing if j%3 else worn,pivot)
        if j in (2,4,7):
            tube(a,'Folded lip',p[-3],.00071,worn,pivot)


def trim_loft(k,o,n,stepx,stepy):
    """Subsample only regular factory sweeps on the blind side of the suit.
    Keep the cross sections at the cuff seal, tip and instep."""
    old=o.data
    val=np.empty(len(old.vertices)*3,'f')
    old.vertices.foreach_get('co',val)
    q=val.reshape((-1,n,3))
    ids=np.unique(np.r_[np.arange(0,len(q),stepy),len(q)-1])
    q=q[ids,::stepx]
    nr,nc,_=q.shape
    f=[(r*nc+j,r*nc+(j+1)%nc,(r+1)*nc+(j+1)%nc,(r+1)*nc+j) for r in range(nr-1) for j in range(nc)]
    f.extend((tuple(reversed(range(nc))),tuple(range((nr-1)*nc,nr*nc))))
    o.data=k._geo('Cut '+o.name.split('.')[-1],q.reshape((-1,3)).tolist(),f,o.active_material,True)
    if not old.users: bpy.data.meshes.remove(old)


def lighter(a):
    """None of these pieces is visible as a hero. Preserve the factory
    gloves' grips and edge profiles, cut the blind-side subdivisions."""
    a.remove(['Leg panel','Taped seam'])
    for o in a.all('Leg'): trim_loft(a.k,o,50,2,1)
    for s,w in a.wrists.items():
        for o in w.children_recursive:
            tag=o.name.split('.')[2]
            if tag=='Moulded finger':
                trim_loft(a.k,o,22,2,2)
            elif tag=='Palm':
                trim_loft(a.k,o,44,2,2)
            elif tag=='Cuff' and (a.i or s>0):
                trim_loft(a.k,o,60,2,1)
            elif tag=='Thumb bladder':
                trim_loft(a.k,o,28,2,2)
            elif o.type=='CURVE':
                o.data.bevel_resolution=0
                if tag=='French seam' and (a.i or s>0):
                    sp=o.data.splines[0]
                    pts=curvepts(o)
                    n=len(pts)
                    o.data.splines.remove(sp)
                    sp=o.data.splines.new('POLY')
                    q=pts[np.unique(np.r_[np.arange(0,n,3),n-1])]
                    sp.points.add(len(q)-1)
                    sp.points.foreach_set('co',np.column_stack((q,np.ones(len(q)))).astype('f').ravel())
    for o in a.all('Rear fastener'):
        if o.location.z<.30:
            for mod in o.modifiers:
                if mod.type=='BEVEL': mod.segments=1
    for o in a.all('Valve'):
        for mod in o.modifiers:
            if mod.type=='BEVEL': mod.segments=1

# ---------- anodised locking collar ----------


def locking_ring(a):
    """The clear dome seats inside a black gasket. Two spun red lips,
    a shallow running gap and silver edges worn through the anodising.
    Splits, fastener placement and release details are reconstructions.
    """
    k=a.k; par=a.dome
    a.remove(['Neck bearing','Catch','Keeper'])
    red=a.mat('Neck ring')
    crimson=k.mat('Shadow red','791422',.59,.34,noise=168,bump=.000029)
    lip=k.mat('Lip anodising','A11B2A',.72,.248,noise=216,bump=.000016)
    seat=k.mat('Seal compound','1F2125',.04,.48,noise=337,bump=.000038)
    scuff=k.mat('Worn anodising','A27F6F',.66,.392,noise=483,bump=.00002)
    brass=k.mat('Latch key','BB9564',.75,.284,noise=286,bump=.000011)
    # Two shades of spun alloy show through where the enamel wears.
    for m,rough in ((lip,.146),(red,.197),(brass,.169)):
        bs=m.node_tree.nodes['Principled BSDF']
        mp=bs.inputs['Roughness'].links[0].from_socket.node
        mp.inputs['To Min'].default_value=rough-.07
        mp.inputs['To Max'].default_value=rough+.17
        bs.inputs['Coat Weight'].default_value=.19 if m!=brass else .053
        bs.inputs['Coat Roughness'].default_value=.183
    # Segmented cross-section in millimetres, retaining a narrow annular shadow
    # without coplanar overlays. Each change of radius catches a different light.
    profile=[
        (135,-35,a.tape),(151,-35,a.tape),(154,-34,a.tape),
        (155,-32,a.tape),(155,-23,a.tape),(154.5,-21,a.tape),
        (153.9,-20,seat),(151.5,-19.5,a.nickel),(151.5,-18.1,a.nickel),
        (151,-17.7,seat),(149,-17.6,seat),(149,-16.7,crimson),
        (150.6,-16.3,lip),(151.2,-15.55,red),(151.3,-14.6,red),
        (151.3,-4.4,lip),(151.2,-3.65,lip),(150.6,-3.15,crimson),
        (148.6,-3.0,a.dark),(148.6,-2.28,crimson),
        (149.1,-2.2,lip),(149.66,-1.5,red),(149.66,3.31,lip),
        (149.1,4.65,lip),(148.5,4.98,a.nickel),(147.1,5.1,a.nickel),
        (146.9,6.5,a.steel),(146.32,7.4,seat),(145.4,7.66,seat),
        (145.2,10.,seat),(144.15,14.1,seat),(143.8,14.5,seat),
        (141.56,14.5,seat),(138,11,a.dark),(132,7,a.dark),
        (130,-10,seat),(135,-35,a.tape)]
    n=RING_SAMPLES; theta=np.arange(n)*tau/n
    xyz=np.array([np.stack([-r*np.sin(theta),r*np.cos(theta),0*theta+z],axis=-1) for r,z,m in profile])*.001
    ring=surface(k,'Neck bearing',xyz,profile[0][-1],par,True)
    pal=list(dict.fromkeys([row[2] for row in profile]))
    for m in pal[1:]: ring.data.materials.append(m)
    ids=[pal.index(pr[2]) for pr in profile[:-1] for _ in range(n)]
    ring.data.polygons.foreach_set('material_index',ids)
    # Grain from removal and installation. Minute polished bits on exposed lip.
    rng=np.random.default_rng(a.seed+7741)
    for j in range(WITNESS_NICKS):
        angle=pi+rng.uniform(-1.74,1.74)
        h=rng.choice([-.0152,-.0146,-.0042,-.005])
        u=np.linspace(angle,angle+rng.uniform(.008,.047),7)
        qr=.15127+rng.uniform(-.000012,.000042)
        path=np.stack((qr*np.sin(u),-qr*np.cos(u),h+.000083*rng.normal(size=len(u))+.00027*(u-angle)),axis=-1)
        tube(a,'Wiped corner',path,rng.uniform(.00009,.00031),scuff,par)
    index=k.mat('Index paint','DECFAD',.16,.36,noise=343,bump=.00002)
    polished=k.mat('Bright aluminum','D1CCBD',.61,.248,noise=411,bump=.000016)
    pin=k.mat('Washed latch','AC2630' if not a.i else 'B13039',.64,.31,noise=261,bump=.000051)
    for s in ARMS:
        # Splice in the bottom lip at the stay. Shoulder screws and
        # two enamel witnesses let a gloved hand verify the ring is home.
        # Position is relative to the two side catches on this collar.
        theta=pi+s*(.90 if s==1 else .697)
        foot=k.empty('Lock splice',(.151*sin(theta),-.151*cos(theta),-.0087),(0,0,theta),par)
        k.box('Seam in ferrule',(0,-.00059,-.001),(.027,.00245,.0128),seat,foot,bevel=.0011)
        k.box('Rolled splice',(0,-.00151,-.00089),(.025,.00365,.0126),pin,foot,bevel=.00125)
        k.box('Recessed cut',(-.002,-.00332,-.001),(.0023,.00034,.0118),crimson,foot,bevel=.00014)
        for d in ARMS:
            screw(a,foot,(.008*d,-.00353,-.00127),.00259,1.83*d+a.i,polished if d==1 else a.nickel,seat)
        # Just offset enough to catch the thin specular running round the lip.
        k.box('Lower witness',(.01863,.00078,-.00061),(.00268,.00039,.00945),index,foot,(0,.031,.121),.00013)
        k.box('Top witness',(.01825,.00235,.00964),(.00232,.00037,.00571),index,foot,(0,.014,.12),.00012)
        k.box('Stop scribe',(-.008,.00123,.01025),(.0012,.00057,.00436),seat,foot,(0,0,-.053),.00016)
        for j in range(6):
            # Lengthwise nicks accumulate on the two edges gripping
            # the lock. A few deep cuts expose the parent metal.
            ang=theta+s*rng.choice([-.49,-.20,.20,.42])+rng.uniform(-.103,.102)
            h=rng.choice([-.015,-.00439,-.01426,-.00531])
            u=np.linspace(ang,ang+rng.uniform(.009,.034),6)
            rad=.151345
            path=np.stack([rad*np.sin(u),-rad*np.cos(u),h+rng.normal(0,.00021,len(u))],axis=1)
            o=tube(a,'Contact nick',path,rng.uniform(.00027,.00065),polished if j%2 else scuff,par)
            for q,b in zip(o.data.splines[0].points,(.1,.67,.96,1.,.62,.15)): q.radius=b
    for j in range(LATCH_COUNT):
        angle=j*tau/LATCH_COUNT
        holder=k.empty('Clasp',(.15*sin(angle),-.15*cos(angle),-.006),(.0,0,angle),par)
        latch(a,holder,j,red,lip,crimson,brass,seat)
        for off in (-.22,.22):
            u=angle+off
            plug=k.empty('Lock pin',(.151*sin(u),-.151*cos(u),-.0093),(.0,0,u),par)
            screw(a,plug,(0,0,0),.00241,1.71*j+5*off,scuff if off>0 else crimson,a.dark)


def screw(a,par,pos,r,phi,m,cut):
    k=a.k
    x,y,z=pos
    k.cyl('Staked pin',(x,y-.00008,z),r,.00129,m,par,(pi/2,0,0),n=14,bevel=.00031)
    k.box('Coin slot',(x,y-.00076,z),(1.5*r,.00019,.00072),cut,par,(0,phi,0),.00008)


def latch(a,par,j,red,lip,crimson,brass,seat):
    k=a.k
    # Returns from the four blocks break up at the relieved corners.
    k.box('Catch',(0,-.001,0),(.038,.0145,.0216),red,par,bevel=.0031)
    for s in ARMS:
        k.box('Shoulder',(s*.019,-.00063,-.0022),(.007,.008,.012),crimson,par,(0,.0,-.22*s),.00168)
    k.box('Recess',(0,-.00813,.00097),(.022,.00175,.0094),crimson,par,bevel=.00064)
    k.box('Slot',(0,-.009,.00091),(.019,.00106,.00734),seat,par,bevel=.00041)
    k.box('Keeper',(.00068,-.0098,.0012),(.0143,.00203,.0061),brass if j in (0,2) else a.nickel,par,bevel=.00069)
    for f in range(PUSH_SPRING):
        x=(f-(PUSH_SPRING-1)*.5)*.00161+.00068
        k.rod('Rib',(x,-.01089,-.0009),(x,-.01089,.00317),.00041,brass if j in (0,2) else a.nickel,par,8)
    for s in ARMS:
        screw(a,par,(s*.01445,-.00831,-.0028),.00239,1.573*s*(j+a.i+.95),a.dark,a.shadow)
    # Witness line and a little wear where a thumb lifted the catch.
    tube(a,'Worn catch shoulder',[(x,-.00833,.00738+.00021*cos(1197*x+j)) for x in np.linspace(-.0127,-.005,7)],
         .00044,a.nickel,par)
    k.box('Cam stop',(-.001,-.0047,.01058),(.014,.003,.0015),lip,par,bevel=.00052)

# ---------- the taped set-in shoulder seam ----------


def armhole(a,s,arm):
    """Bind the two cut pieces where they actually meet. Cast in section
    first from behind the back, then over the shoulder toward the chest.
    Follow the fold with the needle, bridge the sharpest clefts with tape.
    """
    from mathutils.bvhtree import BVHTree
    def tree(ob):
        return BVHTree.FromPolygons([v.co for v in ob.data.vertices],[q.vertices[:] for q in ob.data.polygons])
    garment=tree(a.get('Pressure garment'))
    sleeve=tree(arm)
    def depth(root,x,n,y,z):
        p=root.ray_cast((s*x,y+.37*n[0],z+.37*n[1]),(0,-n[0],-n[1]))[0]
        return (p.y-y)*n[0]+(p.z-z)*n[1] if p is not None else -.08
    def section(d):
        az=np.maximum(0,d/.135)
        return np.stack((np.cos(az),np.sin(az)),axis=-1),-.025,.36+np.minimum(0,d)
    axial=np.linspace(-.149,.417,261)
    n,y,z=section(axial)
    xs=np.linspace(.115,.225,94)
    raw=[]
    for ni,zi in zip(n,z):
        pick=raw[-1] if raw else .168
        torso_seen=False
        for x in xs:
            v=depth(sleeve,x,ni,y,zi)
            body=depth(garment,x,ni,y,zi)
            # Exclude the opening for the collar. Cross from yoke to sleeve.
            if torso_seen and v>.051 and v>body:
                pick=x
                break
            torso_seen=(body>v and body>.051)
        raw.append(pick)
    center=perform.gauss(np.array(raw),3.01)
    u=np.linspace(-1,1,17)[None,:]
    d=axial[:,None]+.0026*u*np.cos(axial[:,None]*49+s)
    n,y,z=section(d)
    x=center[:,None]+u*(.0103+.00165*np.cos(d*34+a.i))
    hit=np.empty_like(x)
    for i,j in np.ndindex(x.shape):
        section_args=(x[i,j],n[i,j],y,z[i,j])
        hit[i,j]=max(depth(garment,*section_args),depth(sleeve,*section_args))
    h=np.maximum(perform.gauss(hit,1.08),perform.gauss(hit.T,2.6).T)
    h+=.0031+.0016*np.cos(u*pi*1.04)+.00083*np.cos(d*225+u)
    h+=.00073*np.sin(421*d+u+1.57*np.cos(109*d)+a.i)
    h-=.00131*ridge((abs(u)-.6)/.15)
    h-=.0021*squash((abs(u)-.78)/.22)
    gap=h-hit-.00039
    h+=.5*(np.sqrt(gap*gap+.00064**2)-gap)
    h-=.008*squash((d-.394)/.018)+.012*squash((-.124-d)/.025)
    p=np.stack((s*x,y+n[...,0]*h,z+n[...,1]*h),axis=-1)
    bind=pattern_piece(a,'Armhole binding',p,a.tape,s>0,.0024,.00118)
    bind.data.materials.append(a.welt)
    trim=np.zeros((len(p)-1,p.shape[1]-1),dtype='i')
    trim[:,[2,3,-4,-3]]=1
    bind.data.polygons.foreach_set('material_index',trim.ravel())
    N=normals(p,False,s>0)
    lines=[p[:,j]+N[:,j]*.00055 for j in (3,-4)]
    thread_runs(a,lines,a.sewing,label='Armhole topstitch',radius=.00055,pitch=.00324)
    tube(a,'Rolled join',p[:,7],.00132,a.cloth)


def take_load(a):
    """A short compression wave, earlier in the lower seam than in the
    shoulder. Keep stitched, piped and flag panels married to the folds.
    The helmet, wrists and hard snaps are all outside this influence.
    """
    s=1 if a.i else -1
    def strain(g):
        t=g-base.FULL-(0 if a.i else 2.7)
        out=ramp(t,-3.8,0)-.85*ramp(t,0,3.2)+.24*ramp(t,3.2,7)-.18*ramp(t,7,17)
        return out+.06*kick(g-.27)+(.11 if a.i else .36)*ramp(g,101,111)*(1-ramp(g,112,127))
    lower=[strain(g+1.1) for g in RANGE]
    upper=perform.spring([strain(g+.64) for g in RANGE],hz=5.29,damping=.52)
    # A loose zone of the sleeve lags the rotating shoulder in the
    # rebound. No displacement at the wrist, ring or zipper endpoints.
    lift=perform.follow_through(a.R[:,1,2],.68,hz=3.77,damping=.45)
    breath=perform.breathing(len(RANGE),per_minute=19+4*a.i,seed=a.seed,
            hold=[(20,28)] if a.i else [(39,49)])
    sleeve=.72*np.tanh(48*lift)+.28*breath+.134*np.array([kick(g-.9*a.i) for g in RANGE])
    for o in a.torso.children:
        rigid=o.get('rigid on cloth',False)
        if rigid:
            p=np.asarray([o.location])
        elif o.type not in ('MESH','CURVE') or o.location.length>1.e-6: continue
        elif o.type=='MESH':
            pts=np.empty(len(o.data.vertices)*3,np.float32)
            o.data.vertices.foreach_get('co',pts)
            p=pts.reshape((-1,3)).astype(float)
        else:
            p=curvepts(o)
        x,y,z=p.T
        w=squash((x*s-.079)/.098)*squash((z-.288)/.087)*squash((.497-z)/.049)
        w*=1.0 if a.i else .48
        if np.max(w)<1e-4: continue
        # Flatten and pull toward the loaded restraint, broaden on release.
        b=squash((z-.355)/.068)
        dx=-s*.0058+.0022*np.sin(z*116+19*y)
        dy=-.0058+.0027*np.cos(x*57-z*69)
        dz=-.0113+.00261*np.cos(36*y+83*z)
        # Draw a bias fold from the stiffer shoulder patch towards
        # the neck. Use the very same displacement on the stitching.
        twist=z-.416-(.248 if a.i else .36)*(s*x-.194)-.051*y
        delta=.00391*ridge(twist/.016)
        dy=dy+delta
        dz=dz+.52*delta
        motion=np.stack((dx,dy,dz),axis=-1)*w[:,None]
        if rigid:
            for g,l,h in zip(RANGE,lower,upper):
                key(o,g,p[0]+motion[0]*(l*(1-b[0])+h*b[0]))
            continue
        if np.max(w*(1-b))>.001: pulse(o,p+motion*(1-b[:,None]),lower,'Take up')
        if np.max(w*b)>.001: pulse(o,p+motion*b[:,None],upper,'Check')
        flutter=squash((s*x-.162)/.068)*squash((z-.299)/.089)*squash((.497-z)/.054)
        if np.max(flutter)>.001:
            sway=flutter[:,None]*np.stack((s*(.00223+.00156*np.cos(79*z+24*y)),
                    .00239+.00144*np.sin(23*x-108*z),.00317+.00118*np.cos(13*y+83*z)),axis=-1)
            pulse(o,p+sway,sleeve,'Ease into armhole')

# ---------- woven finish ----------
# Surface relief from an unprinted CC0 weave. Palette from the film.


def rubbed(o,p,loop,flip,name):
    # Signed curvature measured at the actual folds. A pressed-out hump
    # collects light and a little polish, exposed stitching darkens.
    n=normals(p,loop,flip)
    wear=0.
    for step,power in ((1,.25),(3,.15)):
        r=np.arange(len(p))
        v=(p[np.minimum(len(p)-1,r+step)]+p[np.maximum(0,r-step)])*.5-p
        h=(np.roll(p,step,1)+np.roll(p,-step,1))*.5-p
        if not loop: h[:,:step]=h[:,-step:]=0
        dent=np.sum((h+v)*n,axis=-1)
        wear=wear+power*np.tanh(dent/(.00085*step))
    x,y,z=p.transpose(2,0,1)
    near_seal=squash((z-.449)/.042)*squash((.203-abs(x))/.05)
    shoulder=squash((abs(x)-.112)/.089)*squash((z-.318)/.12)
    mark=np.exp(-((abs(x)-.081)/.04)**2-((z-.481)/.031)**2)
    wear=.73*wear+.118*near_seal+.062*shoulder+.107*mark
    if name in ('Armhole binding','Yoke stay'): wear=wear+.04
    val=np.clip(wear,-.13,.42)
    layer=o.data.attributes.new('Handling','FLOAT','POINT')
    layer.data.foreach_set('value',val.astype('f').ravel())


def contour_shading(mat):
    nt=mat.node_tree
    nd=nt.nodes
    lk=nt.links.new
    attr=nd.new('ShaderNodeAttribute')
    attr.attribute_name='Handling'
    attr.location=(-640,772)
    scale=nd.new('ShaderNodeMath')
    scale.operation='SUBTRACT'
    scale.inputs[0].default_value=1.044
    lk(attr.outputs['Fac'],scale.inputs[1])
    scale.location=(-388,782)
    bs=nd['Principled BSDF']
    bc=bs.inputs['Base Color']
    mix=nd.new('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=1
    mix.location=(-172,602)
    lk(scale.outputs[0],mix.inputs[2])
    lk(bc.links[0].from_socket,mix.inputs[1])
    lk(mix.outputs[0],bc)


def fabric_coordinates(o,p,loop,flip,capped=False):
    """Metric warp/weft coordinates, from mean lengths on the unflexed
    pattern. The print follows the pleats and stays put during the load.
    """
    n,m,_=p.shape
    dx=np.diff(np.concatenate((p,p[:,:1]),axis=1) if loop else p,axis=1)
    dy=np.diff(p,axis=0)
    spacing_x=np.linalg.norm(dx,axis=2).mean(axis=0)
    spacing_y=np.linalg.norm(dy,axis=2).mean(axis=1)
    xx,yy=np.meshgrid(np.r_[0,np.cumsum(spacing_x)],np.r_[0,np.cumsum(spacing_y)])
    uv=np.stack([xx,yy],axis=-1)
    uvs=np.stack((uv[:-1,:-1],uv[:-1,1:],uv[1:,1:],uv[1:,:-1]),axis=2)
    if flip: uvs=uvs[:,:,::-1]
    layer=o.data.uv_layers.new(name='Pattern')
    uv=uvs.reshape((-1,2))
    if capped:
        # Two extra hidden end polygons on the factory cuff.
        uv=np.concatenate((uv,p[0,::-1,::2],p[-1,:,::2]))
    layer.data.foreach_set('uv',uv.astype('f').ravel())


def fibre(a,mat,im,pattern_scale,depth,contrast,angle):
    nt=mat.node_tree; nd=nt.nodes; lk=nt.links.new
    bs=nd['Principled BSDF']
    if not im: return
    uv=nd.new('ShaderNodeUVMap'); uv.uv_map='Pattern'
    uv.location=(-1420,-960)
    coords=nd.new('ShaderNodeMapping')
    coords.location=(-1250,-960)
    coords.inputs['Scale'].default_value=(1./pattern_scale,1./pattern_scale,1.)
    coords.inputs['Rotation'].default_value[2]=angle
    coords.inputs['Location'].default_value=(a.i*.149+angle,.113+a.i*.31,0)
    lk(uv.outputs[0],coords.inputs[0])
    tex=nd.new('ShaderNodeTexImage')
    tex.image=im
    tex.location=(-1030,-940)
    lk(coords.outputs[0],tex.inputs[0])
    bump=nd.new('ShaderNodeBump'); bump.location=(-225,-930)
    bump.inputs['Distance'].default_value=depth
    bump.inputs['Strength'].default_value=.73
    lk(tex.outputs[0],bump.inputs['Height'])
    if bs.inputs['Normal'].is_linked:
        lk(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    lk(bump.outputs[0],bs.inputs['Normal'])
    val=nd.new('ShaderNodeMapRange')
    val.inputs['To Min'].default_value=1-contrast
    val.inputs['To Max'].default_value=1+contrast
    val.location=(-632,-920)
    lk(tex.outputs[0],val.inputs['Value'])
    mix=nd.new('ShaderNodeMixRGB')
    mix.location=(-20,-250)
    mix.blend_type='MULTIPLY'; mix.inputs[0].default_value=1
    bc=bs.inputs['Base Color']
    if bc.is_linked: lk(bc.links[0].from_socket,mix.inputs[1])
    else: mix.inputs[1].default_value=bc.default_value
    lk(val.outputs[0],mix.inputs[2])
    lk(mix.outputs[0],bc)


def textiles(a):
    import assets
    im=assets.image(assets.path(WEAVE_MAP,'disp'),'Non-Color') if WEAVE_MAP else None
    for i,mat in enumerate((a.cloth,a.tape)):
        nt=mat.node_tree
        bs=nt.nodes['Principled BSDF']
        bs.inputs['Specular IOR Level'].default_value=.409+.052*i
        bs.inputs['Sheen Weight'].default_value=.318+.037*i
        bs.inputs['Sheen Roughness'].default_value=.371
        bs.inputs['Metallic'].default_value=.027
        mix=bs.inputs['Base Color'].links[0].from_socket.node
        mix.inputs[1].default_value=shared._rgba(('ADA798' if i else 'BDBEB7') if a.i else ('B2AB96' if i else 'C9C5BD'))
        mix.inputs[2].default_value=shared._rgba(('E6E2D0' if i else 'F5FAFF') if a.i else ('EDE4CE' if i else 'FFFDF8'))
        nap=nt.nodes['Weave']
        nap.inputs['Scale'].default_value=51+6*i
        nap.inputs['Detail'].default_value=3.2
        # Bundles of fibres take the sleeve edge more readily than the flats.
        crush=nt.nodes.new('ShaderNodeMapRange')
        crush.location=(-646,711)
        crush.inputs['From Min'].default_value=.19
        crush.inputs['From Max'].default_value=.835
        nt.links.new(nap.outputs[0],crush.inputs[0])
        nt.links.new(crush.outputs[0],mix.inputs[0])
        creases=bs.inputs['Normal'].links[0].from_socket.node
        creases.inputs['Distance'].default_value=.00136
        fibre(a,mat,im,WEAVE_SIZE-.041*i,.00044,.63,.154*i-.061)
        contour_shading(mat)
    # Preserve the exact wrist and roll of the factory seam over the wrist
    # clearest to the lens. Lay a cut on the cuff before applying the weave.
    if not a.i:
        hand=a.wrists[-1]
        for ob in hand.children:
            tag=ob.name.split('.')[2]
            if tag=='Cuff':
                p=np.array([v.co for v in ob.data.vertices]).reshape(-1,60,3)
                fabric_coordinates(ob,p,True,False,True)
                fibre(a,ob.active_material,im,.281,.00026,.36,.031)
            if tag=='French seam':
                # Expose the cord on the two raised folds of cloth.
                for pt in ob.data.splines[0].points:
                    pt.co.x*=1.0061
                    pt.co.z*=1.0061
    fibre(a,a.web,im,.226,.00039,.57,.019)
    m=a.mat('Abrasion mesh')
    bs=m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=shared._rgba('D2D4CF')
    polish=bs.inputs['Roughness'].links[0].from_socket.node
    polish.inputs['To Min'].default_value=.20
    polish.inputs['To Max'].default_value=.52
    bs.inputs['Metallic'].default_value=.484
    bs.inputs['Sheen Weight'].default_value=.193
    bs.inputs['Sheen Roughness'].default_value=.43
    fibre(a,m,im,.342,.00039,.61,.73)
    contour_shading(m)
    for m,scale,angle in ((a.mat('Black twill'),.26,.11),(a.mat('Chamois skullcap'),.319,.18),
                          (a.mat('Audio covers'),.248,.08),(a.mat('Blue pad sleeve'),.264,-.05)):
        fibre(a,m,im,scale,.00025,.28,angle)
    fibre(a,a.mat('Head pad'),im,.271,.00024,.26,.14)
    for m in a.get('Left arm').data.materials:
        fibre(a,m,im,.252,.00034,.51,.027)


def close_fingers(a,s,w):
    """Shape the rubber inserts to the 40 mm post with its broad lever
    head and the four asymmetric scallops on the flight article. Keep
    the shared wrist and grip datum, fold from the metacarpal joints.
    No reliance on another package having loaded yet.
    """
    if a.i and s==-1:
        return # low outboard hand, no control or switch here
    R=np.array(w.rotation_euler.to_matrix())
    grip=np.array(w['grip'])
    def envelope(p):
        x,y,z=p.T
        radius=np.maximum(1.e-8,np.hypot(x,y))
        post=.021-.0024*np.clip((z+.089)/.124,0,1)
        # Projection of the four rounded rests onto a ray to the shaft.
        along=(s*.009*x-.008*y)/radius
        for j in range(4):
            rr=.014**2-((z+.068-.026*j)/.69)**2
            D=rr-.009**2-.008**2+along**2
            post=np.maximum(post,along+np.sqrt(np.maximum(D,0)))
        return radius,post

    def cloth(p,part):
        reaches=-p[:,1]
        if part=='Thumb bladder':
            u=squash((reaches-.104)/.053)
            p[:,2]+=.0084*u
            p[:,0]+=s*.0039*u
        else:
            u=squash((reaches-.121)/.068)
            p[:,2]-=.0295*u
        local=(p-grip)@R.T
        # From the little finger up to the guard, compress the soft pads
        # at their inner edges and let the rest of the knuckle keep its loft.
        if part=='Moulded finger':
            radius,post=envelope(local)
            k=np.minimum(.00064, .000255+.000055*squash((-local[:,2]-.025)/.05))
            dist=post-radius-k
            adjust=.5*(dist+np.sqrt(dist**2+.0011**2))
            local[:,:2]*=(1+adjust/radius)[:,None]
            # underside of the head, inclined slightly over the fingers
            mask=squash((.031-abs(local[:,0]))/.009)*squash((.029-local[:,1])/.012)
            top=.0205+.13*(local[:,1]+.011)
            local[:,2]-=mask*np.maximum(0,local[:,2]-top)
        if part=='Thumb bladder':
            mask=squash((.034-abs(local[:,0]))/.009)*squash((.033-local[:,1])/.011)
            top=.05325+.13*(local[:,1]+.011)
            local[:,2]+=mask*np.maximum(0,top-local[:,2])
        return local@R+grip

    for o in w.children_recursive:
        part=o.name.split('.')[2]
        if part=='Buckle':
            o.location.x-=s*.0015
            o.location.z-=.0059
            continue
        if part not in ('Palm','Moulded finger','Thumb bladder','Finger web','Webbing','Box tack','Strap edge'): continue
        m=o.matrix_basis.copy()
        p=o.parent
        while p and p!=w:
            m=p.matrix_basis@m
            p=p.parent
        if o.type=='MESH':
            if o.data.users>1: o.data=o.data.copy()
            xyz=np.empty(len(o.data.vertices)*3,np.float32)
            o.data.vertices.foreach_get('co',xyz)
            points=xyz.reshape((-1,3))
        elif o.type=='CURVE':
            points=curvepts(o)
        else: continue
        orig=np.array(m.translation)
        rot=np.array(m.to_3x3())
        xyz=cloth(points@rot.T+orig,part)
        xyz=(xyz-orig)@rot
        if o.type=='MESH':
            o.data.vertices.foreach_set('co',xyz.astype('f').ravel())
            o.data.update()
        else:
            sp=o.data.splines[0]
            sp.points.foreach_set('co',np.column_stack((xyz,np.ones(len(xyz)))).astype('f').ravel())

# ---------- fittings below the lower matte ----------


def returns(a,s,clamp,axis):
    """Reconstructed low coupling and hose guides, behind each heel. Turn
    the ribbed run down before it reaches the cutaway at the engine cover.
    """
    k=a.k
    u=axis.normalized()
    def loc(amount): return clamp+u*amount
    k.rod('Strain relief',loc(-.012),loc(.014),.026,a.dark,a.root,20)
    k.rod('Union',loc(.012),loc(.036),.023,a.nickel,a.root,14)
    k.rod('Collar',loc(.029),loc(.037),.024,a.dark,a.root,18)
    ex=V((0,0,1)).cross(u).normalized()
    ey=u.cross(ex)
    def bent(t):
        return loc(.007)+.027*(cos(t)*ex+sin(t)*ey)+u*(.0017*sin(3*t+1.32*a.i+s))
    guide=[bent(t) for t in np.arange(0,tau,.21)]
    k.tube('Bent hose guide',guide,.0028,a.nickel,a.root,True)
    # The shared flexible section is clipped above the calf. A woven
    # keeper between guide and rear thigh seam prevents the lead snagging.
    hook=clamp+V((-.108*s,-.183,.04))
    b=clamp+V((-.032*s,-.049,.018))
    k.rod('Hose keeper',b,hook,.007,a.web,a.root,10)
    k.rod('Web clip',b,clamp,.006,a.dark,a.root,12)
    # Ribbed sleeve through the service return on the aft side of each boot.
    zfloor=base.FLOOR-a.pos.z
    port=V((s*.249,.273+.026*s,zfloor))
    controls=[loc(.032),loc(.055),V((s*.259,.316,.675)),
              V((s*.246,.318,.555)),V((s*.228,.291,.432)),V((s*.24,.279,.28)),
              port+V((0,0,.147)),port+V((0,0,.061))]
    rows=[(*p,.0202,.0202) for p in controls]
    shared._iva_loft(k,'Covered return',a.root,a.tape,rows,n=14,steps=21,ribs=.00184)
    # Aft deck shoe terminates at the pressure floor, completely outside the
    # boot / reel envelope. This is an off-camera routing reconstruction.
    k.box('Aft service shoe',port+V((0,0,.014)),(.099,.113,.028),a.dark,a.root,bevel=.007)
    for z,r,dep,mat,n in ((.033,.036,.017,a.nickel,12),(.046,.031,.011,a.dark,18),(.056,.029,.018,a.nickel,14),(.073,.023,.018,a.dark,22)):
        k.cyl('Lower fitting',port+V((0,0,z)),r,dep,mat,a.root,n=n,bevel=.0012)
    for side in ARMS:
        k.cyl('Seat nut',port+V((.032*side,.039*side,.03)),.005,.006,a.steel,a.root,n=6)


def footwear(a):
    k=a.k
    grey=a.mat('Boot sole')
    grip=k.mat('Hook pile','3F4140',.018,.8,noise=920,bump=.00031)
    for s in ARMS:
        c=V((.132*s,.022*s-.045,0))
        # A slightly battered rubber heel ran under the fabric boots.
        for j in range(3):
            q=[c+V((.077*cos(t),.136*sin(t),.021+.0048*j+.0008*sin(7*t+j))) for t in np.arange(0,tau,.13)]
            k.tube('Heel binding',q,.002,grey,a.root,True)
        for i in (-1,1):
            k.box('Hook strip',c+V((0,.075*i,.004)),(.141,.088,.008),grip,a.root,bevel=.0022)
        cuff=[c+V((.083*cos(t),.042+.092*sin(t),.142+.0051*cos(5*t+s))) for t in np.arange(0,tau,.14)]
        k.tube('Ankle cuff',cuff,.0032,a.tape,a.root,True)
        k.box('Heel pull',c+V((0,.138,.118)),(.026,.006,.078),a.web,a.root,(-.032,0,.03*s),.002)
    # Very soft overhanging gusset at the crotch under the webbing.
    u=np.arange(56)[None,:]*tau/56
    t=np.linspace(0,1,21)[:,None]
    r=.139+.066*np.sin(t*1.67)+.0047*np.cos(7*u+2*t)
    d=.091+.054*np.sin(t*1.67)+.0052*np.cos(6*u+10*t)
    z=.77+.163*t+.019*np.cos(2*u)+.0044*np.sin(4*u+2*t)
    y=d*np.sin(u)
    if not a.i: y+=.048*squash(-y/.12)
    skirt=np.stack((r*np.cos(u),y,z),axis=-1)
    surface(k,'Seat gusset',skirt,a.cloth,a.root,True)
    k.tube('Seat seam',skirt[7],.0016,a.tape,a.root,True)


def belt_adjuster(a):
    k=a.k
    # A little web threaded out of true through a double bar buckle.
    x=.077 if a.i else -.077
    belt=k.empty('Slider',(x,.155,.03),(-.04,.048,x*2.92),a.torso)
    for dx in (-.022,.004,.022):
        k.rod('Slider bar',(dx,0,-.024),(dx,0,.024),.00335,a.nickel,belt,14)
    for side in ARMS:
        z=.022*side
        k.rod('Cross bar',(-.022,0,z),(.022,0,z),.003,a.steel,belt,12)
    k.box('Belt return',(-.038,.004,0),(.089,.0045,.035),a.web,belt,(.0,.05,-.097),.0018)
    k.box('Elastic keeper',(-.06,.006,0),(.017,.009,.039),a.tape,belt,(.0,.11,-.08),.0027)
    for j in range(4):
        k.rod('Scrape on slider',(.021+.0004*j,.0032,.006-.006*j),(.021+.0004*j,.0031,.012-.006*j),.00027,a.dark,belt,6)


def station(i):
    a=Station(i)
    gloves(a)
    restraints(a)
    hoses(a)
    tailoring(a)
    bubble(a)
    headset(a)
    rear_pad(a)
    locking_ring(a)
    a.remove(['Sleeve','Sleeve seam','Sleeve band','Pocket flap','Sleeve pocket','Flag backing'])
    for ob in a.all('Snap'):
        if abs(ob.location.x)>.32: bpy.data.objects.remove(ob,do_unlink=True)
    for sign in ARMS:
        shirt_sleeve(a,sign)
    lighter(a)
    suit_fit(a)
    footwear(a)
    belt_adjuster(a)
    for s,w in a.wrists.items(): close_fingers(a,s,w)
    take_load(a)
    textiles(a)


def build():
    with base.package('CREW'):
        for i in range(len(STATIONS)):
            station(i)
