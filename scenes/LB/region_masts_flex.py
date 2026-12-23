"""Bake flexible service loops into local coordinates of the rotating boom.
Small implicit mass/spring rods with fixed ends. Project each link back on
its rest-length sphere and solve the coupled bending problem. Use the
accelerations of the actual carrier, including the .215 m throw, gravity
and moving boom, not a lateral oscillation applied to the cable as a unit.
"""
import numpy as np
from math import sin, cos, radians

SEED=82506
LINKS=16
ITERATIONS=7
SUBSTEPS=10                   # per captured 50 Hz frame
# tail coordinates A, B, OD/2, sag (m), stiffness, local bow toward camera
# A terminates on the sliding head. B is clamped to the rotating cylinder.
LINES=(
    ((-1.80,-.264,-.098),(-.636,-.279,-.126),.042,-.129,1.2,-.023),
    ((-1.81, .263,-.081),(-.793, .291,-.104),.033,-.098,1.5, .019),
    ((-1.77,-.030,-.104),(-.998,-.084,-.121),.024,-.162,.39,-.021),
    ((-1.824,-.407,-.078),(-1.024,-.413,-.096),.009,-.106,.1,-.008),
    ((-1.78, .142, .548),(-.806, .166, .392),.014,.092,.62, .011),
)
SETS={(1,0):.029,(1,3):-.017,(2,1):.024,(3,2):-.018}

def ease(t,a,b):
    x=max(0.,min(1.,(t-a)/(b-a)))
    return x*x*(3.-2.*x)

def solve(stations,throw,end,lift,park,stroke,times):
    """Times are strictly increasing range seconds, including the trip."""
    # Solve together. The three masts swing in vertical planes.
    L=LINES*len(stations)
    n=LINKS+1
    a,b=[np.array([line[k] for line in L])[:,None,:] for k in (0,1)]
    q=np.linspace(0,1,n)[None,:,None]
    step=1/(50*SUBSTEPS)
    profile=4*q*(1-q)
    p0=a+(b-a)*q
    for j,(_,_,r,sag,_,bow) in enumerate(L):
        idx=j%len(LINES)
        d=SETS.get((stations[j//len(LINES)],idx),0.)
        p0[j,:,2]+=(profile[0,:,0]*(sag+(q[0,:,0]-.5)*d*3))
        p0[j,:,1]+=profile[0,:,0]*bow
    stretch=32.
    bend=np.array([l[4] for l in L])[:,None,None]
    # D: first differences. K: bend relative to the laid-in shape.
    D=np.diff(np.eye(n),axis=0)
    K=np.diff(D,axis=0)
    BK=bend*(K.T@K)
    H=np.eye(n)+stretch*D.T@D+BK
    inv=np.linalg.inv(H[:,1:-1,1:-1])
    rest=BK@p0
    endpoints=p0[:,[0,-1],:].copy()
    lower=np.array([l[3]<0 for l in L])
    lengths=np.linalg.norm(np.diff(p0,axis=1),axis=-1,keepdims=True)
    p=p0.copy()
    v=np.zeros_like(p)
    ang=0.
    last=times[0]-(.18 if len(times)>1 else 0.)
    # Small aperiodic pressure loads on exposed spans, no movement of
    # the attachments. Lead in with 180 ms held under the same gravity.
    rng=np.random.default_rng(SEED)
    forces=rng.normal(size=(len(times)+1,len(L),1,3))*np.array([1.1,1.7,3.45])
    # Light returns respond more to the turbulent pressure field. Each
    # anchor is still locked to its own ball. A gust traverses the loose
    # section after the carrier kick, before the boom folds into its hood.
    forces[:,:,0,1]*=.81
    # Two masts shelter behind the vehicle. The lighter line on the
    # exposed mast bows furthest, clear of the heavier insulated feed.
    gains={1:(1.7,2.3,2.7,4.3,3.65)}
    forces*=np.array([gains.get(i,(1.,)*5) for i in stations]).reshape(1,-1,1,1)
    wind={1:(.11,-.22,.38,-.92,.21)}
    gust=np.array([wind.get(i,(.04,-.06,.09,-.06,.06)) for i in stations]).reshape(-1,1)
    wave=(q-.48)*2.
    out={}
    for index,time in enumerate(times):
        count=max(0,round((time-last)/step))
        for sub in range(count):
            t=last+(time-last)*(sub+1)/count
            theta=radians(86)*ease(t,lift,park)
            dx=stroke*ease(t,throw,end)
            endpoints[:,0,0]=p0[:,0,0]+dx
            # Carry inertial velocity in the previous boom basis. Rotate
            # free prediction and old position into the new basis together.
            c,s=cos(ang-theta),sin(ang-theta)
            turn=np.array(((c,0.,-s),(0.,1.,0.),(s,0.,c)))
            old=p@turn
            pred=old+(v@turn)*.991
            pred[:,:,2]-=9.81*step**2*cos(theta)
            pred[:,:,0]+=9.81*step**2*sin(theta)
            f=(sub+1)/count
            load=forces[index]*(1-f)+forces[index+1]*f
            pulse=np.exp(-((t-throw-.109-.042*wave)/.047)**2)
            load=load*(1.-.72*ease(t,lift,park))
            pred+=step**2*profile*load
            pred[:,:,1]+=step**2*profile[0,:,0]*pulse[0,:,0]*gust*26.
            ang=theta
            rhs=(pred+rest)[:,1:-1,:]-H[:,1:-1,::n-1]@endpoints
            p=pred
            p[:,::n-1,:]=endpoints
            for it in range(ITERATIONS):
                u=p[:,1:,:]-p[:,:-1,:]
                u*=lengths/np.sqrt((u*u).sum(-1,keepdims=True)+1.e-18)
                p[:,1:-1,:]=inv@(rhs+stretch*(u[:,:-1,:]-u[:,1:,:]))
            # The lower bank passes under the casting. The little pilot
            # loop runs on the opposite side of the crosshead.
            p[lower,:,2]=np.minimum(p[lower,:,2],-.07)
            p[~lower,:,2]=np.maximum(p[~lower,:,2],
                                      np.minimum(.505,.191-.237*p[~lower,:,0]))
            v=p-old
        last=time
        out[time]=p.copy().reshape(len(stations),len(LINES),n,3)
    return out

def interpolate(P,t):
    """Centrally differenced Hermite centerline at fractional link number."""
    t=np.asarray(t).reshape(-1,1)*LINKS
    j=np.clip(t.astype(int)[:,0],0,LINKS-1)
    u=t-j[:,None]
    d=np.empty_like(P)
    d[1:-1]=.5*(P[2:]-P[:-2])
    d[0]=P[1]-P[0]
    d[-1]=P[-1]-P[-2]
    return P[j]+(3.-2*u)*u*u*(P[j+1]-P[j])+u*(1-u)*((1-u)*d[j]-u*d[j+1])

# Ferrule profiles, braid guards and local repairs. These all share one
# moving surface. The two ends are measured *in* from their respective
# swivels so even a collar on the returning end has the right face finish.
REPAIR={(1,0):.617,(3,1):.29}
# Centres, width in fractions of the actual laid-in length and band stock.
# 4,5,6 are polished steel, zinc, and the dark compressed packing beneath it.
# 7 glass cloth, 8 wire, 9 rubber, 10 passivated stock, 11 blue-black wrap.
CINCHES=(
    ((.221,.019,4),(.474,.016,10),(.801,.02,5)),
    ((.182,.019,10),(.519,.018,5),(.773,.017,4)),
    ((.294,.018,5),(.725,.027,10)),
    ((.208,.026,10),(.747,.031,5)),
    ((.179,.024,4),(.713,.015,10)),
)
def sections(i,j,high):
    r=LINES[j][2]
    mat=(0,7,2,9,1)[j]
    n=(45 if high else 24)
    v=[(t,1.,mat) for t in np.linspace(0,1,n)]
    def add(lo,hi,profile):
        v[:]=[p for p in v if p[0]<lo or p[0]>hi]
        v.extend(profile)
    if (i,j) in REPAIR:
        t=REPAIR[i,j]
        # Two passes of tape over the damaged length and a narrow cinch.
        add(t-.073,t+.075,[(t-.073,1.,mat),(t-.061,1.,11),(t-.058,1.073,3),
             (t-.053,1.093,3),(t-.033,1.068,3),(t-.03,1.105,3),(t-.012,1.092,6),
             (t-.009,1.087,4),(t+.002,1.083,4),(t+.005,1.115,3),(t+.023,1.1,3),
             (t+.025,1.065,3),(t+.052,1.071,11),(t+.057,1.,mat),(t+.075,1.,mat)])
    # Mark the ends of the broad chafe sleeve and one field spliced lead.
    if high:
        if j==0:
            v=[(t,r0,7 if .22<t<.475 else m) for t,r0,m in v]
        if j==4:
            add(.553,.644,[(.553,1.,1),(.566,1.,11),(.568,1.09,7),(.612,1.066,7),
                            (.615,1.09,11),(.622,1.05,1),(.628,1.,1),(.644,1.,1)])
        for h,(centre,w,stock) in enumerate(CINCHES[j]):
            a,b=centre-.5*w,centre+.5*w
            before=mat if j!=0 or h!=1 else 7
            after=mat if j!=0 or h!=0 else 7
            pad=1.+min(.13,.0016/r)
            band=pad+min(.115,.0013/r)
            add(a-.014,b+.014,[(a-.014,1.,before),(a-.008,1.,11),(a-.005,pad,11),
                   (a-.001,pad,6),(a+.001,band,stock),(b-.001,band,stock),(b+.001,pad,6),
                   (b+.005,pad,11),(b+.008,1.,after),(b+.014,1.,after)])
    for k in range(2):
        if not high and k and j in (1,2): continue
        scale=(1.,.95,.89,.84,.74)[j]
        parts=[(.0,1.176,5),(.033,1.18,5),(.037,1.211,4),
               (.043,1.211,5),(.046,1.145,5),(.054,1.14,6),
               (.055,1.07,11),(.075,1.066,11),(.078,1.,mat),(.087,1.,mat)]
        if high and j in (0,1,4):
            parts[7:8]=[(.064,1.05,11),(.066,1.11,6),(.07,1.105,11),
                        (.072,1.056,11),(.075,1.066,11)]
        prof=[(x*scale,m,q) for x,m,q in parts]
        if k:
            prof=[(1-x,m,mat if h==0 else prof[h-1][2]) for h,(x,m,q) in enumerate(prof)]
        add(min(x[0] for x in prof),max(x[0] for x in prof),prof)
    t,rad,indices=zip(*sorted(v))
    return np.array(t),r*np.array(rad),np.array(indices,dtype=int)

def woven_section(j,t,r,n):
    """A slight set in the hose and compression of the laid glass braid.
    Dents are registered to the material, independent of recoil or angle.
    The patch on the near hose overlaps at a bias, like a real tape end."""
    phi=np.arange(n)*2*np.pi/n
    u=t[:,None]
    phase=2*phi[None,:]+.37*j
    oval=.014*np.cos(phase+u*5.7)+.009*np.sin(phase*2.-u*16.)
    oval+=.011*np.cos(phase+u*33.)
    bias=.0022*np.cos(phi+1.9*j)*np.sin(np.pi*u)
    if j==0:
        bias+=.008*np.cos(phi-.3)*np.exp(-((u-.62)/.071)**4)
        # Work-hardened shoulders of the replacement fire sleeve.
        section=np.clip(np.minimum(u-.235,.461-u)*60.,0.,1.)
        oval+=section*(.047+.023*np.cos(2*np.pi*31*u+.6*np.sin(phi)))
    elif j==1:
        oval+=.022*np.sin(57*u+np.cos(phi*3))+.009*np.cos(113*u)
    return r[:,None]*(1.+oval),bias

def sweep(P,t,r,n,profile):
    c=interpolate(P,t)
    d=interpolate(P,t+.0002)-interpolate(P,t-.0002)
    def unit(A):return A/np.linalg.norm(A,axis=1,keepdims=True)
    tangent=unit(d)
    radial=unit(np.cross(tangent,[0.,1.,0.]))
    side=np.cross(tangent,radial)
    phi=np.arange(n)*2*np.pi/n
    u=radial[:,None,:]*np.cos(phi)[None,:,None]+side[:,None,:]*np.sin(phi)[None,:,None]
    radius,bias=profile
    return (c[:,None,:]+radius[:,:,None]*u+bias[:,:,None]*tangent[:,None,:]).reshape(-1,3)

def bundle(k,parent,i,paths,base):
    """One mesh for all lines riding a given trunnion. Absolute poses
    stored as successive relative shape keys with linear crossfades."""
    high=i==1
    q=[(*sections(i,j,high), (16 if high else 10) if j<3 else (10 if high else 7)) for j in range(len(LINES))]
    skins=[woven_section(j,t,r,n) for j,(t,r,ix,n) in enumerate(q)]
    faces=[]; slots=[]; m=0; uvs=[]
    for h,(t,rad,ix,n) in enumerate(q):
        length=np.linalg.norm(np.diff(next(iter(paths.values()))[i-1,h],axis=0),axis=1).sum()
        wrap=np.pi*2*LINES[h][2]/n
        for j in range(len(t)-1):
            for a in range(n):
                x=m+n*j+a; y=m+n*j+(a+1)%n
                faces.append((x,y,y+n,x+n))
                slots.append(int(ix[j]))
                s=t[j]*length; e=t[j+1]*length
                u=a*wrap; v=u+wrap
                uvs.extend([(s,u),(s,v),(e,v),(e,u)])
        m+=len(t)*n
    def surface(P):
        return np.concatenate([sweep(p,t,r,n,skin) for p,(t,r,ix,n),skin in zip(P[i-1],q,skins)]).astype('f')
    ob=k.mesh('Service loops '+str(i),surface(next(iter(paths.values()))),faces,k.braided,parent,True)
    uv=ob.data.uv_layers.new(name='MASTS_Woven')
    uv.data.foreach_set('uv',np.array(uvs,dtype='f').ravel())
    for mat in (k.lash,k.wire,k.tape,k.rub,k.zinc,k.oil,k.glass,k.bronze,k.jacket,k.chromate,k.binding):
        ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index',slots)
    if len(paths)<2: return
    ob.shape_key_add(name='Under load')
    keys=ob.data.shape_keys
    keys.name=k._name('Service whip '+str(i))
    times=list(paths)
    for j,t in enumerate(times[1:],1):
        sk=ob.shape_key_add(name='Stroke %05.2f'%base.frame_at(t),from_mix=False)
        sk.data.foreach_set('co',surface(paths[t]).ravel())
        for h,w in ((j-1,0.),(j,1.),(j+1,0.)):
            if h>=len(times): continue
            sk.value=w
            sk.keyframe_insert(data_path='value',frame=base.frame_at(times[h]))
    action=keys.animation_data.action
    action.name=k._name('Inertia '+str(i))
    for f in action.fcurves:
        for p in f.keyframe_points: p.interpolation='LINEAR'
    return ob

def loom_paths(points,base):
    """Seven pinned lengths of flexible lead on the fixed lattice.
    Repeatable pressure disturbances, component weight, and three shocks
    from the jaw, disconnect and return stop. Work in mast coordinates."""
    u=np.linspace(0.,1.,LINKS+1)[None,:,None]
    slack=4*u*(1-u)
    pts=np.array(points)
    p=pts[:-1,None,:]*(1.-u)+pts[1:,None,:]*u
    bows=np.array([.021,.032,.108,.046,.026,.078,.024])[:,None]
    p[:,:,0]-=(slack[0,:,0]*(1.1-.22*u[0,:,0]))*bows
    p[:,:,1]+=slack[0,:,0]*np.array([-.007,.012,-.044,.014,-.004,.036,.008])[:,None]
    p[:,:,2]-=slack[0,:,0]*bows*.22
    if base.SID not in ('S3','S6'): return {1:p}
    p0=p.copy()
    d=np.diff(np.eye(LINKS+1),axis=0)
    bend=np.diff(d,axis=0)
    weight=.74*(bend.T@bend)
    K=22*d.T@d+weight
    cols=K[1:-1]
    inv=np.linalg.inv((np.eye(LINKS+1)+K)[1:-1,1:-1])
    rest=np.linalg.norm(np.diff(p,axis=1),axis=2,keepdims=True)
    const=weight[1:-1]@p0-cols[:,::LINKS]@p0[:,::LINKS]
    v=np.zeros_like(p)
    rng=np.random.default_rng(13976)
    pressure=np.zeros_like(p[:,:1])
    motion={}
    substeps=8
    dt=1./(base.RATE*substeps)
    for f in range(-15,base.N+2):
        rnd=rng.normal(size=pressure.shape)
        target=.38*pressure+np.array([4.1,8.2,5.6])*rnd
        for h in range(1,substeps+1):
            t=base.T(f-1+h/substeps)
            drive=pressure+(h/substeps)*(target-pressure)
            kick=(23.*np.exp(-((t-base.RELEASE-.013)/.024)**2)
                  -34.*np.exp(-((t-base.THROW-.026)/.035)**2)
                  +29.*np.exp(-((t-base.MAST_PARK-.014)/.043)**2))
            if base.SID=='S3':
                drive*=.29+.64*ease(t,-3.72,-3.07)
                kick+=26.*np.exp(-((t+3.08)/.088)**2)
            force=drive+[.1,kick,-9.81]
            old=p.copy()
            rhs=(p+.974*v+dt*dt*force*slack)[:,1:-1]+const
            for _ in range(6):
                q=p[:,1:]-p[:,:-1]
                q*=rest/np.sqrt((q*q).sum(-1,keepdims=True)+1.e-16)
                p[:,1:-1]=inv@(rhs+22.*(q[:,:-1]-q[:,1:]))
            # Stay outside the steel conduit even at the limit of swing.
            p[:,:,0]=np.minimum(p[:,:,0],p0[:,:,0]+.56*slack[0,:,0]*bows)
            v=p-old
        pressure=target
        if f>=0: motion[f]=p.copy()
    return motion

def loom(k,parent,points,base):
    """Split-strand insulated wire following the outside of mast 1-2.
    The clip ends are immobile and sunk in their packing at every pose."""
    lines=loom_paths(points,base)
    n=8
    steps=np.linspace(0,1,25)
    count=len(points)-1
    def coords(paths):
        mid=np.array([interpolate(x,steps) for x in paths])
        tangent=np.gradient(mid,axis=1)
        def unit(a):return a/np.linalg.norm(a,axis=2,keepdims=True)
        tangent=unit(tangent)
        radial=unit(np.cross(tangent,[0,1,0]))
        side=np.cross(tangent,radial)
        phi=(np.arange(n)*2*np.pi/n)[:,None]
        radii=np.full(len(steps),.0076)
        radii[[1,2,22,23]]*=1.15
        v=radii[None,:,None,None]*(radial[:,:,None,:]*np.cos(phi)+side[:,:,None,:]*np.sin(phi))
        return (mid[:,:,None,:]+v).reshape(-1,3).astype('f')
    faces=[]; slots=[]
    for j in range(count):
        for l in range(len(steps)-1):
            mat=2 if l in (0,1,22,23) else 1 if (j,l) in ((2,18),(5,4),(5,5)) else 0
            for a in range(n):
                row=(j*len(steps)+l)*n
                b,c=row+a,row+(a+1)%n
                faces.append((b,c,c+n,b+n))
                slots.append(mat)
    ob=k.mesh('Limit cable',coords(next(iter(lines.values()))),faces,k.flex,parent,True)
    ob.data.materials.append(k.cool)
    ob.data.materials.append(k.oil)
    ob.data.polygons.foreach_set('material_index',slots)
    if len(lines)==1: return
    ob.shape_key_add(name='Packed ends')
    shape=ob.data.shape_keys
    shape.name=k._name('Cable along the rear angle')
    for f,paths in lines.items():
        if not f: continue
        key=ob.shape_key_add(name='Bow %d'%f,from_mix=False)
        key.data.foreach_set('co',coords(paths).ravel())
        for idx,w in ((f-1,0.),(f,1.),(f+1,0.)):
            key.value=w
            key.keyframe_insert(data_path='value',frame=idx)
    action=shape.animation_data.action
    action.name=k._name('Limit cable under load')
    for fc in action.fcurves:
        for key in fc.keyframe_points: key.interpolation='LINEAR'
