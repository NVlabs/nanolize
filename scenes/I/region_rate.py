"""I423 / the commander's left hand.

TTCA local frame: handle vertical, blue wrist toward +Y, inboard -X.
Use metres externally. Hand section tables and fitting work in millimetres.
All movement is baked into actions and relative shapes during build.
The beat lives at PULSE in scene time. ROLL controls reach, POSES the free
pad, SPRING the lever. fit_thumb bakes its shape once the pivot and crown
are installed. Run out/build.py -- --only RATE --shot S4 --frame 53.
The RATE_C prefix is the shared controller. RATE_G is the left sleeve,
glove and coupling. Keep the contact marker and the Rate tip names.
"""
import math
from math import sin, cos, pi, tau, radians, exp
import bpy
import numpy as np
from mathutils import Vector as V, Matrix
import base, shared
from closeup import contact

SEED=19690720
FINGERS=('Index','Middle','Ring','Little')
N_THUMB=72
NDIGIT=32
NGRIP=72
N_WEB_POSES=6
FLICK_STEPS=12
N_CUFF=192
FELL=(1.907,3.18,4.71)
N_BAND=104
N_SLEEVE=112
SLEEVE_SEAMS=(22,23,66,67)
N_SLEEVE_ROWS=117
N_LATCHES=3
N_KNURL=16
N_THREAD_TURNS=5
SCREW_Y=-43.5   # mm along LM local Y from switch axis
PULSE=base.P66
# Scene time relative to 66. Slight roll across the post, load, overtravel, release.
ROLL=[(-64,0),(-47,.019),(-36,.015),(-29,.074),(-22,.347),(-15,.729),
      (-10,.908),(-6,.968),(-3,.988),(-1,.997),(1,1),(5,.982),
      (10,.875),(19,.47),(29,.187),(36,.148),(53,.19)]
SPRING=[(-6,0),(-4,0),(-3,.012),(-2,.046),(-1,.153),
        (0,.45),(1,.446),(2,.312),(3,.065),(4,-.041),(5,.012),(7,0)]
# Relative frame, offset of distal pad along switch normal and lift (mm).
POSES=[(-64,0,0),(-32,0,0),(-22,24,5),(-15,15,6),(-10,10,4),(-6,4,2),
       (-5,2,1),(-4,1.25,0),(-3,.65,0),(-2,0,0),(-1,0,0),(0,0,0),
       (1,0,0),(2,.32,0),(3,1.9,1),(4,5,2),(7,11,5),
       (12,16,7),(22,25,1),(35,24,0),(53,25,1)]
GRIP=V((-base.IVA_GRIP[0],*base.IVA_GRIP[1:]))
T=V(base.TTCA_POS)
ROD=V(base.LM_ROD_POS)
AZ=radians(30)
BIAS=radians(4.1)
TRAVEL=V((-.017,.004,.003))
NORMAL=V((.58, .8146,0)).normalized()
HIT=8*NORMAL+V((0,0,5.2))
Z=V((0,0,1))
def Zrot(a):return Matrix.Rotation(a,3,'Z')
def Xrot(a):return Matrix.Rotation(a,3,'X')
def sat(x):return min(1,max(0,x))
def smooth(x):
    u=sat(x)
    return u*u*(3-2*u)
def bell(x):return exp(-x*x)
def obj(label):return bpy.data.objects['RATE_'+label]
def mat(label):return bpy.data.materials['RATE_'+label]
def clock(o):
    base.clock(o)
    if o.animation_data and o.animation_data.action and not o.animation_data.action.name.startswith('RATE_'):
        o.animation_data.action.name='RATE_'+o.animation_data.action.name

def timeline(ob,path,keys,axis=None):
    for df,value in keys:
        if axis is None:setattr(ob,path,value)
        else:getattr(ob,path)[axis]=value
        ob.keyframe_insert(path,frame=PULSE+df,index=-1 if axis is None else axis)
    clock(ob)
def get_value(ob,path,i,df):
    return ob.animation_data.action.fcurves.find(path,index=i).evaluate(PULSE+df)

def surface(ob,rows,mm=True):
    """Fit a shared mesh in place so it retains its material / rig."""
    n=len(rows[0])
    vs=[tuple(.001*v if mm else v) for row in rows for v in row]
    quads=[(a+j,a+(j+1)%n,a+(j+1)%n+n,a+j+n)
        for a in range(0,len(vs)-n,n) for j in range(n)]
    quads.extend((tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))))
    if ob.data.users>1:
        # Stock rests share one sphere. Each one has its own height and
        # casting radius here. Separate them before fitting their surfaces.
        ob.data=ob.data.copy()
        ob.data.name=ob.name+'.form'
    m=ob.data
    m.clear_geometry()
    m.from_pydata(vs,[],quads)
    m.polygons.foreach_set('use_smooth',np.ones(len(quads),dtype='?'))
    m.update()
def setup_shapes(o):
    o.shape_key_add(name='Rest',from_mix=False)
    sk=o.data.shape_keys
    sk.name=o.name+'.gather'
    return sk
def shape(o,name,xyz,values):
    b=o.shape_key_add(name=name,from_mix=False)
    b.data.foreach_set('co',np.asarray(xyz,dtype='f').ravel())
    for t,w in values:
        b.value=w
        b.keyframe_insert('value',frame=t+PULSE)
    clock(o.data.shape_keys)
def spline(knots,steps):
    src=np.asarray(knots,dtype=float)
    rows=[]
    for i in range(len(src)-1):
        a,b,c,d=src[[max(i-1,0),i,i+1,min(i+2,len(src)-1)]]
        for j in range(steps):
            t=j/steps
            rows.append(b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a))))
    return np.array(rows+[src[-1]])

def sweep(sections,n,fine=None,axis=Z):
    """Loft fitted sections with parallel transport along a finger."""
    cent=[V(q[:3]) for q in sections]
    rows=[]
    # Average tangent over the breadth of a proximal joint, independent of
    # the longitudinal sampling (the short little finger has a tight curl).
    distance=np.r_[0,np.linalg.norm(np.diff(cent,axis=0),axis=1).cumsum()]
    mat=np.exp(-((distance[None,:]-distance[:,None])/10.6)**2)
    dirs=np.gradient(np.array(cent),distance,axis=0)
    tang=mat@(dirs*np.gradient(distance)[:,None])
    for i,(point,q) in enumerate(zip(cent,sections)):
        d=V(tang[i]).normalized()
        v=d.cross(axis).normalized()
        axis=v.cross(d).normalized()
        row=[]
        for j in range(n):
            a=tau*j/n
            r=0 if fine is None else fine(i,a)
            row.append(point+axis*((q[3]+r)*cos(a))+v*((q[4]+r)*sin(a)))
        rows.append(row)
    return rows

def hand_offset(t):
    return np.array((-GRIP+TRAVEL*t)*1000.)
def hand_motion(pivot):
    # Neutral first. The blue wrist traces the radius of the moulded grip.
    assert (V(base.GRIP_BLUE)+GRIP-T).length<.00001
    k=shared._Kit('RATE_G')
    carrier=k.empty('Inboard roll',(0,0,base.GRIP_DROP),parent=pivot)
    hand=shared.iva_glove('RATE_G',-GRIP,right=False,grip=True)
    hand.parent=carrier
    timeline(carrier,'rotation_euler',[(df,AZ*w) for df,w in ROLL],2)
    timeline(hand,'location',[(df,-GRIP+TRAVEL*w) for df,w in ROLL])
    return hand

def join_palm():
    """Start with the shared palm. Open an oval in the thenar region
    and use its actual boundary for the web. No hidden thumb cap inside."""
    palm=obj('G.Palm')
    stock=np.array([v.co[:] for v in palm.data.vertices]).reshape(-1,44,3)*1000
    # 20 x 16 face patch. Walk CCW starting on top, toward the wrist.
    loop=[(i,9) for i in range(15,5,-1)]+[(5,j) for j in range(9,25)]
    loop+=[(i,25) for i in range(5,25)]+[(25,j) for j in range(25,9,-1)]
    loop+=[(i,9) for i in range(25,15,-1)]
    pairs=[(i,j) for i in range(len(stock)) for j in range(44)
           if not(5<i<25 and 9<j<25)]
    ids={q:i for i,q in enumerate(pairs)}
    border=[ids[q] for q in loop]
    fs=[tuple(ids[(x,y%44)] for x,y in [(i,j),(i,j+1),(i+1,j+1),(i+1,j)])
         for i,j in pairs if i+1<len(stock) and not(5<=i<25 and 9<=j<25)]
    fs+=[tuple(ids[0,i] for i in reversed(range(44))),
         tuple(ids[len(stock)-1,i] for i in range(44))]
    # Convert square perimeter into the elliptical opening just inside it.
    angles=np.array([math.atan2((15-i)*.1,(17-j)*.125) for i,j in loop])
    co,si=np.cos(angles),np.sin(angles)
    def shell(t):
        p=stock.copy()
        x,y,z=stock.transpose(2,0,1)
        phase=.21*y+.029*x+.073*z
        dr=t*np.sin(phase)*(.48+.48*np.cos(.038*z))
        dr-=t*1.57*np.exp(-((y+142)/7)**2)
        p[:,:,0]+=dr*x/44
        p[:,:,2]+=dr*z/55
        # Retract stock palm edge into the roots of the closing fingers
        w=np.clip((-y-146)/34,0,1)**1.42
        p[:,:,1]+=w*(6.25-1.5*t)
        p[:,:,0]+=w*(.8+4.4*t)
        p[:,:,2]-=w*(1.55+4*t)
        # Soften the hidden return behind the four finger roots.
        p[25:,:,1]=.42*p[25:,:,1]+.58*p[25:,:,1].mean(1)[:,None]
        for l in range(4):
            p[26:-1]=.22*p[25:-2]+.56*p[26:-1]+.22*p[27:]
        return p
    def skin(t,tube):
        p=shell(t)
        def oval(u):
            a=15-10*si*u
            b=17-8*co*u
            m,l=np.floor(a).astype(int),np.floor(b).astype(int)
            da,db=(a-m)[:,None],(b-l)[:,None]
            return ((1-da)*((1-db)*p[m,l]+db*p[m,l+1])+
                     da*((1-db)*p[m+1,l]+db*p[m+1,l+1]))
        ov=oval(.896)
        exitdir=oval(.70)-ov
        # Bezier fillet. Shallow at the palm, almost axial at the thumb.
        q=tube[0]
        C=q.mean(0)
        H=tube[4].mean(0)-C
        H/=np.linalg.norm(H)
        spans=np.linalg.norm(q-ov,axis=1)[:,None]
        p1=ov+exitdir*1.37
        p2=q-H*spans*.38+(q-C)*.065
        between=[]
        for w in np.arange(11)/11:
            ring=(1-w)**3*ov+3*w*(1-w)**2*p1+3*w*w*(1-w)*p2+w**3*q
            v=ring-ring.mean(0)
            # Tension lines run into the index web on opposition.
            fold=.93*np.exp(-((w-.49)/.3)**2)*np.sin(11*w+4*si+.81*t)
            ring+=v*(fold*np.exp(-((si+.81)/.43)**2))[:,None]*.053
            between.append(ring)
        return .001*np.concatenate((np.array([p[i,j] for i,j in pairs]),
                                    np.array(between+tube).reshape(-1,3)))
    def fit(ob,points):
        prev=border
        assert len(border)==N_THUMB
        for i in range(len(pairs),len(points),N_THUMB):
            verts=list(range(i,i+N_THUMB))
            fs.extend((prev[j-1],prev[j],verts[j],verts[j-1]) for j in range(N_THUMB))
            prev=verts
        fs.append(tuple(prev))
        mesh=ob.data
        mesh.clear_geometry()
        mesh.from_pydata(points.tolist(),[],fs)
        mesh.polygons.foreach_set('use_smooth',np.ones(len(fs),dtype='?'))
        mesh.update()
        mesh['thumb_rows_begin']=len(pairs)+11*N_THUMB
        old=palm.data
        bpy.data.objects.remove(palm,do_unlink=True)
        if not old.users:bpy.data.meshes.remove(old)
    return skin,fit,angles

def phalanges(t,pad,angles,load):
    # Palmar bell and MCP, proximal wall, IP roll, terminal pad.
    # Use a broad bend radius so rings on the inside cannot turn inside out.
    reach=smooth(t)
    root=V((-38,-132,45)).lerp(V((-42,-132,46)),reach)
    tip=pad
    # A firm brace. The palm draws tight and the ball rolls round the
    # grip a few mm, keeping the free length of the thumb constant.
    # Close the last few millimetres partly by rotation about the IP
    # joint. The web advances more slowly than the distal pad.
    root=root.lerp(tip-(tip-root).normalized()*(64+1.6*load),.90)
    root+=V((1.40,0,-1.03))*load
    crease=V((8.5+12*reach,18.7-11.5*reach,9-3.6*reach))
    joint=tip+crease+V((-1.6,3.,-2.05))*load
    mcp=root.lerp(joint,.465)+V((-2.2,1.7,3.65))
    flex=bell((pad.z-58)/7)*reach
    mcp.z+=1.8*flex-1.25*load
    knots=[root,mcp,joint,pad]
    dense=spline(knots,64)
    arc=np.r_[0,np.linalg.norm(np.diff(dense,axis=0),axis=1).cumsum()]
    s=np.linspace(0,arc[-1],77)
    points=np.array([np.interp(s,arc,dense[:,i]) for i in range(3)]).T
    # Smooth the curvature over a whole joint, retaining the two end centres.
    def blurred(P,window):
        dirs=np.diff(P,axis=0)
        dirs/=np.linalg.norm(dirs,axis=1)[:,None]
        half=window//2
        kernel=np.hanning(window)
        kernel/=kernel.sum()
        return np.stack([np.convolve(np.pad(axis,half,mode='edge'),kernel,'valid')
                         for axis in dirs.T],axis=1)
    dirs=blurred(points,45)
    dirs/=np.linalg.norm(dirs,axis=1)[:,None]
    new=np.concatenate(([points[0]],points[0]+(s[1]-s[0])*dirs.cumsum(axis=0)))
    points=new+np.outer(s/s[-1],points[-1]-new[-1])
    tang=np.gradient(points,axis=0)
    tang/=np.linalg.norm(tang,axis=1)[:,None]
    # Angle zero across the upper web. Transport that radial line to the pad.
    prev=V((.68,.0,.75))
    A=[]
    for d in tang:
        prev=(prev-V(d)*prev.dot(V(d))).normalized()
        A.append(prev)
    A=np.array(A)
    B=np.cross(tang,A)
    ca,sa=np.cos(angles),np.sin(angles)
    ip=arc[128]
    pm=arc[64]
    x=(s-s[-1])/s[-1]
    rad=13.7+(23.35-13.7)*x*x
    # Radiused mould rolls have a deeper valley on the inner side.
    zrad=rad+1.21*x*x
    yrad=rad-.39*x+.22
    roll=2.34*np.exp(-((s-ip)/5.47)**2)+1.03*np.exp(-((s-pm)/6.16)**2)
    for center in [ip+6.15,ip-7.2,pm+7.6]:
        roll-=.48*np.exp(-((s-center)/1.65)**2)
    texture=.043*np.sin(s[:,None]*3.2+.77*sa)+.12*np.sin(3*angles+.17*s[:,None])
    texture*=np.minimum(1,(s[-1]-s[:,None])/7)
    side=roll[:,None]*(1+.115*ca)+texture
    # A rubber convolute is fuller on the back of the joint. Its two
    # lips roll towards one another as the pad takes the load. Limit
    # these changes to the proximal part, clear of the fitted fingertip.
    along=s[:,None]
    lateral=np.sin(angles+.54)
    width=1.0-.16*load
    v=(along-ip+.92*lateral+.47*np.sin(3*angles+.5)+.61*load)/width
    local=smooth_np((s[-1]-along-13.)/6.)*smooth_np(along/9.)
    fold=(.68+.37*load)*np.exp(-((v+.52)/3.83)**2)
    fold-=(.56+.18*load)*np.exp(-((v+6.7)/1.32)**2)
    fold-=.52*np.exp(-((v-5.91)/1.39)**2)
    # The fold breaking diagonally across the first joint and the
    # slack gathered on either side of the web are less symmetrical.
    primary=along-pm-3.95*lateral+1.21*load
    fold+=.59*np.exp(-((primary+.35)/4.2)**2)
    fold-=(.41+.47*load)*np.exp(-((primary+5.3)/1.58)**2)
    fold+=.21*np.sin(.72*primary+sa)*np.exp(-((primary+6.)/6.1)**2)
    side+=fold*local*(.88+.14*ca+.19*lateral)
    wall=(points[:,None]+(ca*(zrad[:,None]+side))[:,:,None]*A[:,None]
           +(sa*(yrad[:,None]+side))[:,:,None]*B[:,None])
    rows=list(wall)
    for a in np.linspace(.088,pi/2-.03,18):
        rows.append(points[-1]+tang[-1]*13.72*sin(a)+cos(a)*(
            ca[:,None]*zrad[-1]*A[-1]+sa[:,None]*yrad[-1]*B[-1]))
    return rows

def fit_thumb(k,hand,rod,profiles):
    """Pin the pad centreline against the moving cylindrical cap, then
    form the soft end of the bladder around it. No live constraints."""
    tip=obj('C.Rate tip')
    ctrl=k.empty('Contact patch',parent=hand)
    ctrl.empty_display_size=.003
    thumb=obj('G.Thumb bladder')
    def state(df):
        rz=Zrot(get_value(hand.parent,'rotation_euler',2,df))
        h=V([get_value(hand,'location',i,df) for i in range(3)])
        a=Xrot(get_value(rod,'rotation_euler',0,df))
        rot=rz.transposed()@a
        origin=1000*(rz.transposed()@(ROD+a@tip.location-T)-h)
        return get_value(hand.parent,'rotation_euler',2,df)/AZ,origin,rot
    def pose(df,gap,lift):
        t,O,A=state(df)
        rest=V((-73.39,-180.95,43.5))
        hitpos=O+A@HIT
        blend=smooth((t-.04)/.85)
        n=A@NORMAL
        pad=rest.lerp(hitpos+n*(12.15+gap)+Z*lift,blend)
        return (pad-12.15*n)*.001
    timeline(ctrl,'location',[(df,pose(df,gap,lift)) for df,gap,lift in POSES])
    # Before locking the pad, sample the free Bézier curve on approach
    # and withdrawal. This keeps velocity continuous through the knuckles.
    loose=[-64,-55,-49,-44,-40,*range(-37,-4),3,4,5,6,7,8,9,
           *range(10,31,2),35,40,46,53]
    def pickup(df):
        p=1000*V([get_value(ctrl,'location',i,df) for i in range(3)])
        return p+12.15*(state(df)[2]@NORMAL)
    free={df:pickup(df) for df in loose}
    contact.pin(ctrl,target=tip,target_point=.001*HIT,frames=(PULSE-4,PULSE+2))
    clock(ctrl)
    skin,fit,angles=join_palm()
    def geo(df):
        t,O,A=state(df)
        if df in free:pad=free[df]
        else:
            gap=float(np.interp(df,[-4,-3,-2,1,2,3],[1.25,.65,0,0,.32,1.9]))
            if int(df)==df:
                pad=pickup(df)+gap*(A@NORMAL)
            else:
                pad=O+A@(HIT+(12.15+gap)*NORMAL)+Z*max(0,df-2.)
        load=max(0,get_value(rod,'rotation_euler',0,df)/.45)
        rows=phalanges(t,pad,angles,load)
        # Palm side supported on the cream crown until it starts to lift.
        if t<.27:
            h=hand_offset(t)
            points=np.asarray(rows).reshape(-1,3)
            fixed=cast_pad(rotate(points+h,AZ*t),profiles)
            rows=list((rotate(fixed,-AZ*t)-h).reshape(-1,N_THUMB,3))
        # Compress the elastomer over a real patch on the exact cap profile.
        if t>.45:
            pts=np.asarray(rows[-32:])
            co=(pts-np.asarray(O))@np.asarray(A)
            d=np.linalg.norm(co[:,:,:2],axis=2)
            h=np.maximum(0,np.abs(co[:,:,2])-9)
            bound=5.936+np.sqrt(np.maximum(0,4-h*h))
            co[:,:,:2]*=np.where(h<2,np.maximum(1,bound/d),1)[:,:,None]
            rows[-32:]=list(co@np.asarray(A).T+np.asarray(O))
        return skin(t,rows)
    # Keep within a tenth of a millimetre through the shutter, including
    # the short period of peak acceleration between frames 52 and 53.
    press=[-4,-3.5,-3,-2.5]+[j/FLICK_STEPS for j in range(-2*FLICK_STEPS,FLICK_STEPS+1)]
    release=[1.25,1.5,1.75,2,2.25,2.5,2.75]
    keys=sorted(loose+press+release)
    fit(thumb,geo(keys[0]))
    setup_shapes(thumb)
    for i,df in enumerate(keys[1:],1):
        rows=geo(df)
        times=[(keys[i-1],0),(df,1)]
        if i+1<len(keys):times.append((keys[i+1],0))
        shape(thumb,'Pressure %.2f'%(df+PULSE),rows,times)
    # Linear crossfades between neighbouring shapes.
    base.linear(thumb.data.shape_keys)

# Cross-sections of the cream casting. Relative to the shared TTCA datum.
# Height, transverse radius, fore-aft radius, fore-aft shift in mm.
POST=[(-89,18,18,0),(-88,21,21,0),(-84,23,23,0),(-77,23.4,23.4,0),
      (-70,22.6,22.3,0),(-60,20.7,21,0),(-51,20.3,20.7,0),(-33,20.1,20.4,0),
      (-21,19.6,20.1,0),(-8,19.4,20,0),(5,19,19.8,0),(17,18.8,19.4,0),
      (21,19,19.7,0),(23,19.2,19.9,0)]
CROWN=[(16.1,18.65,19,0),(18.3,18.95,19.6,-.1),(20,19.12,19.95,-.31),
       (24,19.45,20.1,-.55),(28,20,20.8,-1.1),(32,20.6,22,-2.4),
       (35,21.4,23.9,-4.15),(38,21.9,26.9,-7.45),(41,22.25,28.65,-9.7),
       (44,22.35,29.4,-11),(47,21.75,28.8,-11.8),(50,20.4,27.5,-12),
       (52,18.05,24.5,-12.6),(53.8,13.5,18,-13.25),(55,6,9,-14),(55.3,1,1,-14)]
REST_Z=(-64,-39,-13,12)
def child(p,name):
    return next(o for o in p.children if o.name.startswith('RATE_C.'+name))
def grip_radius(a,z,profiles):
    # Positive intersection of a ray with a shifted ellipse.
    c,s=np.cos(a),np.sin(a)
    def rad(table):
        rx,ry,y=[np.interp(z,table[:,0],table[:,i]) for i in (1,2,3)]
        A=(c/rx)**2+(s/ry)**2
        B=s*y/ry**2
        return (B+np.sqrt(np.maximum(B*B+A*(1-(y/ry)**2),0)))/A
    return np.where(z<18.3,rad(profiles[0]),rad(profiles[1]))
def bump_rest(a,z,j):
    u=1-np.cos(a+1.04+.035*j)
    g=(z-REST_Z[j]-.86*np.sin(a+.27*j))
    return smooth_np((1.47-u)/.60)*np.exp(-u*1.28)*(4.53-.23*j)*np.exp(-(g/5.1)**2)-.28
def grip_shape(k,pivot):
    """Stock grip and head become a single contoured silhouette, meeting
    at the shoulder. Keep the four distinct raised finger rests."""
    profiles=[spline(table,4) for table in (POST,CROWN)]
    for label,table in zip(('Grip','Head'),profiles):
        o=child(pivot,label)
        o.modifiers.clear()
        o.location=(0,0,base.GRIP_DROP)
        o.rotation_euler=(0,0,0)
        rows=[]
        for z,rx,ry,y in table:
            rows.append([V((rx*cos(a),y+ry*sin(a),z)) for a in np.arange(NGRIP)*tau/NGRIP])
        surface(o,rows)
    for j,o in enumerate(sorted([o for o in pivot.children if '.Rest' in o.name],key=lambda o:o.location.z)):
        o.location=(0,0,base.GRIP_DROP)
        rows=[]
        a=np.arange(NGRIP)*tau/NGRIP
        for z in REST_Z[j]+np.linspace(-10,10,20):
            r=grip_radius(a,z,profiles)+bump_rest(a,z,j)
            rows.append([V(v) for v in np.stack((r*np.cos(a),r*np.sin(a),np.full(NGRIP,z)),axis=1)])
        surface(o,rows)
    # Inset black trigger, untouched.
    trigger=child(pivot,'Trigger')
    trigger.location=(0,-.0368,base.GRIP_DROP+.044)
    trigger.scale=(1,.67,.72)
    trigger.rotation_euler.x=1.76
    trigger.modifiers.new('RATE_C.corner','BEVEL').width=.0013
    trigger.modifiers[-1].segments=4
    return profiles
def cast_pad(xyz,profiles):
    x,y,z=xyz.T
    a=np.arctan2(y,x)
    d=np.hypot(x,y)
    envelope=grip_radius(a,z,profiles)+np.maximum(0,np.max([bump_rest(a,z,j) for j in range(4)],axis=0))
    # The inner pad compresses as it slips across the raised lands.
    q=d-envelope
    b=np.clip((.8-q)/1.6,0,1)
    correction=np.where(q< -.8,-q,.8*b*b)+.047*b
    xyz[:,:2]*=(1+correction/d)[:,None]
    return xyz
def follow_roll(o,sets):
    """Bake several fitted poses. Interpolate between neighbours only."""
    sk=setup_shapes(o)
    for j in range(1,len(sets)):
        b=o.shape_key_add(name='Roll %i'%j,from_mix=False)
        b.data.foreach_set('co',np.asarray(sets[j],dtype='f').ravel())
        for df in (-64,-54,*range(-47,41),46,53):
            w=get_value(obj('G.Inboard roll'),'rotation_euler',2,df)/AZ
            b.value=max(0,1-abs(j-w*(len(sets)-1)))
            b.keyframe_insert('value',frame=df+PULSE)
    base.linear(sk)
    clock(sk)
def rotate(values,angle):
    c,s=cos(angle),sin(angle)
    return np.asarray(values)@np.array([[c,s,0],[-s,c,0],[0,0,1]])
def finger_points(j,t,profiles,finger):
    # In the rotating hand frame. Shoulders narrow as the fingertips roll
    # against the upright. Ridges occur at different stations on each digit.
    h=hand_offset(t)
    r=(12.32,12.53,12.26,11.08)[j]
    base_z=(35,10,-15,-37.5)[j]+h[2]
    last_z=(23,-1.4,-26.8,-50.35)[j]
    a,b=h[:2]
    knots=[(a+7,b-149,base_z,1.05*r,1.19*r),
           (a+7+.6*j,b-163,base_z-1.3,1.015*r,1.1*r),
           (38+2.2*j/3-5*t,10+1.4*j,base_z-4, .98*r,1.03*r),
           (35.85-1.6*t,-2.2+1.7*j,last_z+4.8, .98*r,1.01*r),
           (30.2-1.3*t,-15+1.6*j,last_z+2.4,.96*r,.98*r),
           (19.35+j*1.45-1*t,-27.8+1.2*j,last_z+.5,.92*r,1*r),
           ((7+1.45*j if j<3 else 17.3),-31.9+.3*j+4.0*(j==3),last_z,.91*r,.93*r),
           ((-7.3,-13,-6,9.6)[j]+.4*t,(-29.8,-27.8,-30.4,-29.2)[j],last_z+.62,.875*r,.92*r)]
    sec=spline(knots,11)
    cent=sec[:,:3]
    dist=np.r_[0,np.linalg.norm(cent[1:]-cent[:-1],axis=1).cumsum()]
    for pos,w,d in ((3,4.9,2.81),(5,4.05,2.12)):
        x=dist-dist[pos*11]
        ridge=np.exp(-((x-.12*j)/w)**2)
        sec[:,4]+=d*ridge-.51*np.exp(-((x-5.4)/2.3)**2)
        sec[:,3]+=.66*ridge
    vec=V(cent[-1]-cent[-2]).normalized()
    cap=np.array([[*(V(cent[-1])+r*.88*sin(a)*vec),sec[-1,3]*cos(a),sec[-1,4]*cos(a)]
                  for a in np.linspace(.12,pi/2-.024,12)])
    sec=np.concatenate((sec,cap))
    def fine(i,a):
        # Fine ridges on the rubber, shallower on the palm side.
        return (.094*cos(2.33*i+.5*sin(a))+.085*sin(3*a+.17*i))*smooth((85-i)/16)
    rows=sweep(sec,NDIGIT,fine)
    pts=np.asarray([p for row in rows for p in row])-h
    # Pad sides press flat against the adjacent digit past the webs.
    z=pts[:,2]+h[2]
    u=np.repeat(np.arange(len(rows)),NDIGIT)
    # A common slightly sloping plane gives each neighbouring pair a
    # distinct silhouette without a sharp-edge cut through the fingertips.
    height=smooth_np((pts[:,1]+h[1]+25)/61.)
    x0=np.array([99,10.66,-14.22,-38.72,-98])
    x1=np.array([99,22.51,-2.44,-26.4,-98])+h[2]
    lower=x0[j+1]+(x1[j+1]-x0[j+1])*height+.18
    upper=x0[j]+(x1[j]-x0[j])*height-.18
    off=(np.logaddexp(0,1.82*(lower-z))-np.logaddexp(0,1.82*(z-upper)))/1.82
    pts[:,2]+=smooth_np((u-2)/12)*off
    pts=rotate(cast_pad(rotate(pts+h,AZ*t),profiles),-AZ*t)-h
    pts*=.001
    return (pts-np.array(finger.location)).reshape(-1,NDIGIT,3)
def finger_web(k,hand,j,upper,lower,glue):
    """A buckled, pinched gusset between finger roots, pressed in at its
    stitched centre. The outer roll runs down both sides of the stitch line."""
    n=16
    def gusset(a,b,t):
        A=a.mean(1)[:27]
        B=b.mean(1)[:27]
        points=(A+B)*.5
        points[:,1]-=.0029
        D=np.gradient(points,axis=0)
        out=unit(np.cross((0,0,1),D))
        u=np.arange(len(points))/26.
        edge=np.sin(pi*u)**.53
        phase=(4+j*.45)*pi*u-j+t*1.1
        buckle=(.00107*np.sin(phase)+.00031*np.sin(phase*3.25))*edge
        w=.0107+.00233*edge+buckle-.005*u**4
        q=.00324+.0029*edge-.00182*u**3
        rows=[]
        for angle in np.arange(n)*(tau/n):
            x=cos(angle)
            rows.append(points+(w*x)[:,None]*out+
                        np.outer(q*sin(angle)+buckle*.37,(0,0,1)))
        return np.stack(rows,axis=1)
    rows=[gusset(aa,bb,t) for aa,bb,t in zip(upper,lower,np.linspace(0,1,len(upper)))]
    ob=k.mesh('Buckled gusset',[],[],glue,hand)
    surface(ob,rows[0],False)
    follow_roll(ob,rows)
    for q in (1,-1):
        def line(row):
            p=row[:,q,:]
            n=unit(row[:,q,:]-row[:,8+q,:])
            f=unit(np.gradient(p,axis=0))
            a=unit(np.cross(f,n))
            return np.stack([p+.00052*(a*cos(v)-n*sin(v)) for v in np.arange(6)*tau/6],axis=1)
        stitches=[line(row) for row in rows]
        seam=k.mesh('Web stitch',[],[],mat('G.Seal'),hand)
        surface(seam,stitches[0],False)
        follow_roll(seam,stitches)
def fit_fingers(hand,profiles):
    web=shared._Kit('RATE_G')
    glue=web.mat('Vulcanised seam','252627',.057,.279,noise=784,bump=.000128)
    for j,name in enumerate(FINGERS):
        finger=obj('G.'+name)
        m=next(o for o in finger.children if o.type=='MESH')
        sets=[finger_points(j,t,profiles,finger) for t in np.linspace(0,1,N_WEB_POSES)]
        surface(m,sets[0],False)
        follow_roll(m,sets)
        fitted=[p+np.array(finger.location) for p in sets]
        if j:
            cord=next(o for o in finger.children if o.type=='CURVE')
            bpy.data.objects.remove(cord,do_unlink=True)
            finger_web(web,hand,j,prev,fitted,glue)
        prev=fitted

def webbing(k,hand):
    buckle=obj('G.Buckle')
    # The dorsal keeper sits just over the index knuckle. Roller knurl and
    # a crooked tongue where the short black tab doubles back on itself.
    angle=radians(59.7)
    bevel=math.atan2(36.8*sin(angle),56*cos(angle))
    buckle.rotation_euler=(-bevel,0,pi/2)
    returnstrap=k.mat('Return weave','1C1E20',.02,.52,noise=1361,bump=.0001)
    k.box('Doubled end',(0,-.00076,0),(.0163,.0024,.01841),returnstrap,buckle,bevel=.00107)
    k.box('Binding',(0,-.001,.00942),(.0149,.00171,.00149),
          k.mat('Worn backing','526267',.03,.538,noise=873,bump=.000073),buckle,bevel=.00047)
    k.rod('Tongue',(-.002,-.00305,.002),(.0002,-.004,.009),.00086,mat('G.Chrome'),buckle)
    for x in (-.00891,.00891):
        k.cyl('Cheek',(x,-.00192,-.00064),.00224,.0184,metal(k),buckle,n=20,bevel=.000412)
        k.cyl('Keeper pin',(x,-.00197,.0084),.0011,.00084,mat('G.Chrome'),buckle,n=18,bevel=.00018)
    for i in range(N_KNURL):
        k.cyl('Milled roller',((i-(N_KNURL-1)/2)*.00091,-.002,-.00698),.00157,.00053,
              metal(k),buckle,(0,pi/2,0),n=16,bevel=.00019)
    damask=mat('G.Woven strap')
    strap=obj('G.Webbing')
    drop=[o for o in hand.children if o.name.startswith(('RATE_G.Strap edge','RATE_G.Box tack'))]
    bpy.data.batch_remove(ids=drop)
    n=88
    def band(t):
        a=np.arange(n)*tau/n
        w0=.61*np.cos(2*a+1.4*t)+.31*np.sin(4*a+.76)
        shape=[]
        for y,r in ((131.8,-.4),(132.2,.13),(132.95,.55),(133.51,.12),(134,0),
                    (137,-.1),(141,-.23),(145,-.24),(148,-.12),(149.25,.15),(150,.62),
                    (150.6,.19),(150.92,-.44),(150.29,-1.93),(132.55,-1.98)):
            bend=t*(1.47*np.cos(a+1.4)+.74*np.sin(a*5+.14*y))
            rad=r+.34*np.sin(a*4+.6)+.42*np.sin(a*7+.041*y)-t*.43
            shape.append(.001*np.stack((8+(37.6-.112*(y-133)+rad)*np.cos(a),
                                        -y+w0+bend,(56.25+rad)*np.sin(a)),axis=1))
        return np.array(shape)
    shapes=[band(t) for t in (0,.5,1)]
    def roller(t):
        i=angle*n/tau
        l=int(i)
        p=band(t)[6]
        return V(p[l]+(p[l+1]-p[l])*(i-l))
    timeline(buckle,'location',[(df,roller(t)) for df,t in ROLL])
    faces=[(i*n+j,i*n+(j+1)%n,(i+1)%len(shapes[0])*n+(j+1)%n,(i+1)%len(shapes[0])*n+j)
           for i in range(len(shapes[0])) for j in range(n)]
    me=strap.data
    me.clear_geometry()
    me.from_pydata(shapes[0].reshape(-1,3).tolist(),[],faces)
    me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype='?'))
    me.update()
    roll_sets(strap,*shapes)
    # Warp follows the strap rather than the fingers.
    X,Y=np.meshgrid(np.arange(n)*tau/n,np.array([131.8,132.2,132.95,133.51,134,137,141,145,148,149.25,150,150.6,150.92,150.29,132.55]))
    attr(strap,'Loom',np.stack((X*418,Y*6.95,0*X),axis=2))
    g=Finish(damask)
    g.fix()
    a,b,c=g.vector('Loom',-1340,636)
    sx=g.math('SINE',a,0,-1090,694)
    sy=g.math('SINE',b,0,-1090,494)
    woven=g.math('MULTIPLY',sx,sy,-845,568)
    g.bump(woven,.000069,-311,-398)
    g.set('Sheen Weight',.139)
    # Transverse bar tacks at the heel of the web.
    for j in (8,9,10):
        def tack(p):
            pts=p[3:10,j,:]+.000157*unit(p[3:10,j,:]-p[3:10,j+n//2,:])
            return np.stack([pts+.00027*np.array((cos(a),0,sin(a))) for a in np.arange(6)*tau/6],axis=1)
        xyz=[tack(p) for p in shapes]
        o=k.mesh('Box tack',[],[],mat('G.Seal'),hand)
        surface(o,xyz[0],False)
        roll_sets(o,*xyz)

# The wrist bearing follows the forearm. The fabric between the bearing
# and the black palm takes up the change in angle across its 80 mm length.
def smooth_np(a):
    l=np.clip(a,0,1)
    return l*l*(3-2*l)
def roll_sets(o,v0,vh,v1,lag=0):
    # Two overlapping support functions with a slight delay in loose material.
    setup_shapes(o)
    shape(o,'Reach',v1,[(df+lag,w) for df,w in ROLL])
    shape(o,'Ease',2*vh-.5*(v0+v1),
          [(df+lag,2*w*(1-w)) for df,w in ROLL])

def cuff_cut(t):
    """Inextensible binding at either end, three major diagonal folds
    between them. The gather moves most just under the thumb."""
    d,a=np.meshgrid(np.arange(13.,99.),np.arange(N_CUFF)*tau/N_CUFF,indexing='ij')
    u=(d-18)/79
    x,z=np.cos(a),np.sin(a)
    pressure=smooth_np((d-27)/12)*smooth_np((91-d)/13)
    bias=(BIAS-AZ*t)*smooth_np((99-d)/79)
    # Cuff edge follows the metal without intruding onto the blue barrel.
    knots=(13,17,18,19,20,22,28,31,32,33,34,36,43,55,65,78,84,85,86,87,93,95,96,97,98)
    r=np.interp(d,knots,[52,53,53.8,55.9,56.48,57.4,58.3,58.34,58.19,57.50,57.49,58,
                    57.4,55.6,54.2,52.2,50.2,50.3,51.2,51.35,50.6,50.58,50.2,49.4,47.1])
    # The cotton name strip stiffens the outside of the wrist.
    under_label=smooth_np((x-.932)/.05)
    pressure*=1-.83*under_label
    # Coherent darts and long wrinkles stretched over the padding.
    for i,(y,width,scale) in enumerate(((39.8,4.8,4.2),(56,7.2,5.1),(76,4.,3.8))):
        fold=y+4.8*np.sin(2*a+i)+2.9*np.cos(3*a-i*2)+1.32*np.cos(7*a-1.1*i)
        fold+=(2.31*t)*np.cos(a+1.87*i)
        v=(d-fold)/width
        amp=scale*(.76+.30*np.sin(a-i)+.32*np.cos(5*a+i*1.44)+.18*x*t)
        r+=pressure*amp*(.91*np.exp(-v*v)-.87*np.exp(-4.7*(v+.89)**2))
    r+=pressure*(1.24*np.sin(6*a+u*5+x*2)+1.0*np.sin(10*a-d*.105+.37*t)
               +.48*np.sin(17*a+.19*d)+.36*np.cos(13*a+.46*d+2*z))
    # Short ridges run into the near flat-felled seam on the compressed
    # side of the wrist. The opposite panel is pulled smooth by the roll.
    for i,(u0,centre,lean) in enumerate(((47.,2.77,14.),(65.,2.49,-21.),(72.,3.39,13.))):
        w=a-centre
        v=d-u0-lean*w-3.*np.sin(4.*w+.7*i)-t*(2.37-i)
        l=np.exp(-(w/.42)**2-(v/7.8)**2)
        r+=pressure*l*(1.58+.85*t)*(.78*np.cos(.53*v)-.78*np.exp(-((v+3.6)/1.55)**2))
    # Round the one sharp fabric peak above the latch, clear of both
    # binding courses. The stitch meshes are sampled after this pass.
    high=pressure*np.exp(-((a-1.61)/.69)**2-((d-44)/18.)**2)
    broad=sum(np.roll(r,i,axis=0)*w for i,w in
              [(-4,.09),(-2,.24),(0,.34),(2,.24),(4,.09)])
    r+=.86*high*(broad-r)
    # Raised selvedge, slightly sunken at the topstitch.
    s=smooth_np((d-17)/6)*smooth_np((98-d)/4)*(1-.77*under_label)
    r+=s*(.68+.32*pressure)*(.25*np.sin(24*a+.14*d)+.19*np.sin(11*a-d*.27)+.105*np.sin(43*a-d*.24))
    for q in FELL:
        l=57*np.arcsin(np.sin(a-q-.044*np.sin(u*2.1)))
        r+=s*(.32+.68*pressure)*(.94*np.exp(-(l/3.9)**2)-.63*np.exp(-((np.abs(l)-3.52)/1.55)**2))
    # Very small local puckers near the sewing holes. Bindings gather
    # to slightly different diameters on the two ends.
    for j,d0 in enumerate((21,30,88,94)):
        stitch=(N_BAND-j*3)*a-1.07*j
        r-=(.27+.087*np.cos(stitch-1.4))*np.exp(-((d-d0)/.93)**2)
        r+=.072*np.sin(29*a+.44*d+j+.6*t)*np.exp(-((d-d0)/2.54)**2)

    h=-(d+s*(.47*np.cos(8*a-u)+.41*np.cos(11*a+2*u)+1.25*np.sin(3*a+u*3.4)))
    # The near seam creeps under fingertip load.
    h+=pressure*(np.sin(3*a-u*8+t*.83)*1.3+.56*np.sin(6*a+.36*d))
    X=r*x
    Z=(r+s*(1.6+1.5*u))*z
    c,st=np.cos(bias),np.sin(bias)
    return .001*np.stack((c*X-st*h,st*X+c*h,Z),axis=2)

def along(mesh,d,a):
    """Bilinear attachment to garment rings, including the name stamp."""
    y=np.clip(np.array(d)-13.,.01,len(mesh)-1.01)
    x=np.array(a)*(N_CUFF/tau)%N_CUFF
    i,j=y.astype(int),x.astype(int)
    g,h=(y-i)[...,None],(x-j)[...,None]
    j2=(j+1)%N_CUFF
    return ((1-g)*((1-h)*mesh[i,j]+h*mesh[i,j2])
           +g*((1-h)*mesh[i+1,j]+h*mesh[i+1,j2]))
def unit(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-10)
def fabric_frame(mesh,d,a):
    p=along(mesh,d,a)
    cross=along(mesh,d,a+.018)-along(mesh,d,a-.018)
    down=along(mesh,d+.95,a)-along(mesh,d-.95,a)
    n=unit(np.cross(cross,down))
    return p,n

def threadwork(k,hand,cuts):
    # Four staggered courses and paired longitudinal stitches in three seams.
    rng=np.random.default_rng(SEED)
    curves=[]
    for j,d in enumerate((21.,30.,88.,94.)):
        for i in range(N_BAND-j*3):
            a=(i+.17*j+rng.normal(0,.029))*tau/(N_BAND-j*3)
            off=d+rng.uniform(-.14,.14)
            curves.append((off,a,0,rng.uniform(.019,.0235)))
    for a in FELL:
        for side in (-1,1):
            for d in np.arange(33.,86.,3.26):
                l=a+.044*sin((d-18)*2.1/79)+.055*side
                curves.append((d,l,rng.uniform(1.12,1.49),0))
    D,A,dD,dA=np.array(curves).T
    def thread(cut):
        p,n=fabric_frame(cut,D,A)
        x=along(cut,D-dD,A-dA)
        y=along(cut,D+dD,A+dA)
        b=.000213*unit(np.cross(y-x,n))
        pts=[x-n*.000112]
        for c in (.42*(x-p),.42*(y-p)):
            pts.extend([p+c+n*.000427,p+c+b+n*.00019,p+c-n*.000076,p+c-b+n*.00019])
        pts.append(y-n*.000118)
        return np.stack(pts,axis=1).reshape(-1,3)
    topstitch(k,hand,'Twin topstitch',[thread(cut) for cut in cuts])

def topstitch(k,parent,label,values,lag=0):
    fs=[]
    for ix in range(0,len(values[0]),10):
        for j in range(4):
            u,v=ix+1+j,ix+1+(j+1)%4
            fs.extend(((ix,v,u),(u,v,v+4,u+4),(u+4,v+4,ix+9)))
    ob=k.mesh(label,values[0].tolist(),fs,mat('G.Topstitch'),parent,smooth=True)
    roll_sets(ob,*values,lag=lag)


def folded_seams(k,hand,cuts):
    # Folded returns either side of each double-stitched seam. A tuck
    # disappears into the binding at both ends, widest in the middle.
    d=np.arange(30.,89.)
    fov=smooth_np((d-30)/4)*smooth_np((88-d)/4)
    def welt(cut,centre,side):
        a=centre+.044*np.sin((d-18)*2.1/79)
        a+=side*(.079+.0026*np.cos(.35*d+centre)+.002*np.sin(.733*d))
        p,n=fabric_frame(cut,d,a)
        v=unit(along(cut,d,a+.018)-along(cut,d,a-.018))
        r=.0004*(1+.15*np.sin(.66*d+centre)+.1*np.cos(1.4*d+side))
        return np.stack([p+(r*np.cos(q)+.000055-.00065*(1-fov))[:,None]*n+
                         (.00052*sin(q))*v for q in np.arange(8)*tau/8],axis=1)
    for centre in FELL:
        for side in (-1,1):
            forms=[welt(c,centre,side) for c in cuts]
            seam=k.mesh('Flat fell',[],[],mat('G.Cotton tape'),hand)
            surface(seam,forms[0],False)
            roll_sets(seam,*forms)
            a,b=np.meshgrid(np.arange(8)*tau/8,d)
            attr(seam,'Loom',np.stack((a*2,b*7.5,0*a),axis=2))
    # A short pull in the binding interrupts each regular course.
    def binding(cut,d0):
        a=np.arange(N_CUFF)*tau/N_CUFF
        d=d0+.21*np.cos(7*a+.167*d0)+.087*np.sin(18*a-1.65)
        p,n=fabric_frame(cut,d,a)
        v=unit(along(cut,d-1,a)-along(cut,d+1,a))
        r=.00049+.000071*np.sin(13*a+d)+.00006*np.cos(34*a)
        return np.stack([p+(r*cos(q)-.000025)[:,None]*n+.00065*sin(q)*v
                         for q in np.arange(8)*tau/8],axis=1)
    for d0 in (32.3,86.15):
        forms=[binding(c,d0) for c in cuts]
        f=[(i*8+j,i*8+(j+1)%8,(i+1)%N_CUFF*8+(j+1)%8,(i+1)%N_CUFF*8+j)
           for i in range(N_CUFF) for j in range(8)]
        seam=k.mesh('Binding return',forms[0].reshape(-1,3).tolist(),f,mat('G.Cotton tape'),hand,smooth=True)
        roll_sets(seam,*forms)
        x,y=np.meshgrid(np.arange(8)*tau/8,np.arange(N_CUFF)*tau/N_CUFF)
        attr(seam,'Loom',np.stack((x*3,y*425,x*0),axis=2))

def cuff(k,hand):
    # Keep the printed ARMSTRONG strokes from the shared glove. Project
    # the cotton label and each stroke onto the new folds for every pose.
    ob=obj('G.Cuff')
    cuts=[cuff_cut(t) for t in (0,.5,1)]
    surface(ob,cuts[0],False)
    ob.data.materials.append(mat('G.Cotton tape'))
    for p in ob.data.polygons:
        if p.index//N_CUFF in (*range(6,20),*range(73,84)):p.material_index=1
    roll_sets(ob,*cuts)
    remove=[]
    for part in list(hand.children):
        label=part.name.split('.')[1]
        if label in ('Seam tape','Folded hem','French seam') or (label=='Stitch' and part.type=='MESH'):
            remove.append(part)
            continue
        if label!='Name tape' and not label.startswith('Stamped ') and label!='Stitch':continue
        verts=part.data.vertices if part.type=='MESH' else part.data.splines[0].points
        q=np.array([v.co[:3] for v in verts])
        ds=-q[:,1]*1000.
        angles=np.arctan2(q[:,2],q[:,0])
        depth=.00059 if label=='Name tape' else .000855
        def fit(cut):
            p=along(cut,ds,angles)
            # Follow the outside warp even where the seam binding steps.
            return p+depth*unit(p-along(cut,ds,angles+pi))
        points=[fit(cut) for cut in cuts]
        for v,p in zip(verts,points[0]):v.co=p if part.type=='MESH' else (*p,1.)
        roll_sets(part,*points)
        if label=='Name tape':
            mod=part.modifiers.new('Folded cotton','SOLIDIFY')
            mod.thickness=.00046
            mod.offset=-1
    bpy.data.batch_remove(ids=remove)
    threadwork(k,hand,cuts)
    folded_seams(k,hand,cuts)

def bearing(k,hand):
    socket=k.empty('Bearing bias',parent=hand)
    for o in list(hand.children):
        if o.name.startswith(('RATE_G.Wrist bearing','RATE_G.Spring')):
            o.parent=socket
    timeline(socket,'rotation_euler',[(df,BIAS-AZ*t) for df,t in ROLL],2)
    steel=mat('G.Chrome')
    blue=mat('G.Anodized wrist')
    seat=mat('G.Seal')
    for y,r,h,m in [(-.012,.05638,.00068,seat),(-.0092,.05792,.00115,blue),
                    (-.0013,.05774,.00091,blue),(.0016,.05686,.0008,steel),
                    (.006,.05681,.00068,seat),(.0156,.0558,.00283,seat)]:
        k.cyl('Race',(0,y,0),r,h,m,socket,(pi/2,0,0),n=88,bevel=.00021)
    # Spring latches. A countersunk screw, spring slot and shoulder.
    for j in range(N_LATCHES):
        a=j*tau/N_LATCHES
        col=k.empty('Keyway',(0,-.005,0),(0,-a,0),socket)
        k.box('Pawl seat',(.056,0,0),(.004,.021,.0174),seat,col,bevel=.00129)
        k.cyl('Ferrule',(.05955,0,0),.00331,.00058,seat,col,(0,pi/2,0),n=24,bevel=.00016)
        k.cyl('Cap screw',(.06059,0,0),.00271,.00147,metal(k),col,(0,pi/2,0),n=24,bevel=.00031)
        k.cyl('Socket',(.061297,0,0),.00139,.000187,seat,col,(0,pi/2,0),n=6,bevel=.000052)
        k.box('Catch',(.05942,.007,0),(.00073,.0015,.0105),seat,col,bevel=.00028)
    # Short, irregular bare-aluminium scar on the upper lip.
    points=[(2.549,-.00955),(2.567,-.00936),(2.592,-.00962),(2.623,-.00929)]
    k.tube('Wear through',[(.05792*cos(a),y,.05792*sin(a)) for a,y in points],
           .000294,metal(k),socket)
    return socket

def sleeve_cut(t):
    a,d=np.meshgrid(np.arange(N_SLEEVE)*tau/N_SLEEVE,
                    np.r_[np.linspace(11,86,38),np.linspace(89,435,N_SLEEVE_ROWS-38)])
    u=(d-11)/424
    # Arm passes to frame left and below the lens. The elbow lags on the
    # way in. Only a short section at the disconnect is in useful focus.
    v=smooth_np((d-19)/150)
    x=v*((d-12)*(-.135+.395*t))+t*10*smooth_np((d-23)/62)
    z=-.365*(d-11)*smooth_np((d-9)/100)+99*smooth_np((d-254)/205)
    r=np.interp(d,(11,16,18,20,23,26,33,56,92,115,175,245,300,371,435),
                (49,52,54,55.9,55.6,57,57.4,60,63,66,69,74,81,84,86))
    # Soft backfolds, alternating between pulled and buckled areas.
    mask=smooth_np((d-21)/38)
    wave=.161*d+2.81*np.sin(2*a+d*.034)+.69*np.sin(6*a-u*7.91)+1.24*np.cos(a-u*16+t*.5)
    fold=mask*(3.96*np.sin(wave)+1.87*np.cos(wave*2+.78)
           +1.83*np.cos(a*3+u*21.3)+1.48*np.sin(a*7-d*.021)
           +.94*np.cos(a*11+u*12.43)+.32*np.sin(18*a+d*.091))
    fold*=1+.32*np.sin(2*a+.06*d)
    # A raised bound edge at the disconnect, then a soft settling fold.
    r+=fold+.46*np.exp(-((d-21.1)/1.24)**2)+.85*np.exp(-((d-30.6)/1.76)**2)
    r+=np.exp(-((d-39-3.6*np.cos(a*3))/3.88)**2)*(.88+1.13*np.sin(5*a+.3*t))
    # Roll the seam allowances into the clamp. Short, uneven puckers
    # where the wider upper arm is gathered to the diameter of the bearing.
    side=smooth_np((d-15)/15.)*smooth_np((73-d)/27.)
    r+=side*(.88*np.sin(12*a-.095*d+.4*t)+.28*np.cos(21*a+.12*d)+.46*np.cos(7*a-.27*d))
    r+=.59*np.exp(-((d-33.1)/1.77)**2)-.42*np.exp(-((d-35.3)/1.9)**2)
    for j in SLEEVE_SEAMS:
        phi=a-tau*j/N_SLEEVE
        w=np.arctan2(np.sin(phi),np.cos(phi))*r
        r+=side*(.68*np.exp(-((w/2.8)**2))-.51*np.exp(-((w-2.1)/1.4)**2))
    q=x+r*np.cos(a)
    # The inner forearm rests against the limit of its articulation.
    clearance=q*cos(BIAS)-d*sin(BIAS)
    q+=smooth_np(t)*np.logaddexp(0,(-61.6-clearance)*.75)/.75
    h=d+mask*(2.75*np.sin(3*a-.04*d)+1.58*np.sin(7*a+u*8))
    h+=side*(.54*np.sin(7*a+.17*d)+.68*np.cos(16*a+.016*d+.36*t))
    return .001*np.stack((q,h,z-(r+.9*mask)*np.sin(a)),axis=2)
def sleeve_hem(k,socket,cuts):
    # A low, pale line at the visible end of the clamp. Move and pucker
    # with the sleeve. Every third stitch catches a little more canvas.
    def stitches(cut):
        pieces=[]
        for ix,sgn in ((6,-1),(10,1)):
            p=cut[ix]
            d=cut[ix+1]-cut[ix-1]
            e=np.roll(p,-1,axis=0)-np.roll(p,1,axis=0)
            n=unit(np.cross(e,d))
            w=.327+.036*np.cos(np.arange(N_SLEEVE)*2.08+sgn)
            x=p+w[:,None]*(np.roll(p,1,axis=0)-p)
            y=p+w[:,None]*(np.roll(p,-1,axis=0)-p)
            b=.00016*unit(np.cross(e,n))
            pts=[x-n*.00015]
            for c in (.42*(x-p),.42*(y-p)):
                pts.extend([p+c+n*.00032,p+c+b+n*.00011,p+c-n*.000065,p+c-b+n*.00011])
            pts.append(y-n*.00015)
            pieces.append(np.stack(pts,axis=1).reshape(-1,3))
        return np.vstack(pieces)
    topstitch(k,socket,'Gather stitch',[stitches(c) for c in cuts],lag=1)

def sleeve(k,hand):
    socket=bearing(k,hand)
    cuff(k,hand)
    cuts=[sleeve_cut(t) for t in (0,.5,1)]
    sl=k.mesh('Sleeve',[],[],mat('G.Beta cloth'),socket)
    surface(sl,cuts[0],False)
    roll_sets(sl,*cuts,lag=1)
    sl.data.materials.append(mat('G.Cotton tape'))
    for f in sl.data.polygons:
        if 4<=f.index//N_SLEEVE<11:f.material_index=1
    sleeve_hem(k,socket,cuts)
    for j in SLEEVE_SEAMS:
        rows=[c[:,j,:].copy() for c in cuts]
        sides=[c[:,j+1,:]-c[:,j-1,:] for c in cuts]
        def seam(p,dx):
            tan=unit(np.gradient(p,axis=0))
            normal=unit(np.cross(dx,tan))
            u=smooth_np((np.arange(len(p))-8.32)/3.24)
            p=p-.00108*normal*(1-u)[:,None]
            w=.00051*(1+.13*np.sin(np.arange(len(p))*.673+j))
            return [p+w[:,None]*(normal*cos(a)+unit(dx)*sin(a)) for a in np.arange(5)*tau/5]
        xyz=[np.stack(seam(q,d),axis=1) for q,d in zip(rows,sides)]
        ob=k.mesh('Bound seam',[],[],mat('G.Cotton tape'),socket)
        surface(ob,xyz[0],False)
        roll_sets(ob,*xyz,lag=1)

def metal(k):
    return k.mat('Burnished dural','C2C5BF',.71,.295,noise=259,bump=.000019)
def lathe_table(prof,n=48):
    return [np.array([(r*cos(a),r*sin(a),z) for a in np.arange(n)*(tau/n)])
            for z,r in prof]
def turned(k,label,prof,m,parent,pos=(0,0,0),n=48):
    o=k.mesh(label,[],[],m,parent)
    surface(o,lathe_table(prof,n))
    o.location=pos
    return o
def thread(k,parent,m):
    """Fine machine thread visible between the nut and the rubber."""
    n=48
    prof=[(0,5.75),(.22,6.09),(.36,6.12),(.46,6.09),(.73,5.75)]
    # One closed helical ridge. The return flank disappears into
    # the barrel. Both cut ends are under the lip or inside the nut.
    rows=[]
    for t in np.arange(n*N_THREAD_TURNS+1)/n:
        a=t*tau
        rows.append([V((r*cos(a),r*sin(a),-12.08+.82*t+z)) for z,r in reversed(prof)])
    o=k.mesh('Bushing thread',[],[],m,parent)
    surface(o,rows)
    k.cyl('Barrel',(0,0,-.0097),.00578,.0055,mat('C.Fastener'),parent,n=48)
def fasteners(k,root,steel,dark):
    heads=sorted([q for q in root.children if q.name.startswith('RATE_C.Screw')],key=lambda q:q.location.x)
    slots=sorted([q for q in root.children if q.name.startswith('RATE_C.Driver')],key=lambda q:q.location.x)
    # The pair closer to the crew has independent slots and no lock wire.
    for i in range(2):
        for seq in (heads,slots):
            o=seq[i].copy()
            k.collection.objects.link(o)
            seq.append(o)
    for j,(cap,slot) in enumerate(zip(heads,slots)):
        # Recessed slot between two radiused cheeks. Flat floor under both.
        a=(-.233,1.948,.677,-.948)[j]
        cap.location.y=ROD.y+(SCREW_Y if j<2 else 12.4)*.001
        if j>=2:cap.location.x=ROD.x+(.0173 if j==3 else -.0173)
        cap.location.z=ROD.z-.01655
        cap.scale.z=.46
        cap.active_material=steel
        cap.modifiers[0].width=.00019
        slot.location=cap.location+V((0,0,.00046))
        slot.rotation_euler.z=a
        slot.scale=(1.398,1.35+.19*(j%2),.384)
        k.cyl('Seat',cap.location-V((0,0,.000703)),.00417,.000686,dark,root,n=32,bevel=.00016)
        for sign in (-1,1):
            prof=[(.36,3.51,.46),(.58,3.58,.46),(.94,3.57,.46),
                  (1.21,3.38,.48),(1.49,2.82,.52),(1.64,1.96,.61)]
            rows=[]
            for z,r,h in prof:
                # The aft slot has been opened slightly by a driver.
                h+=.098*(j%2)
                b=math.asin(h/r)
                row=[]
                nc=23 if j<2 else 14
                for theta in np.linspace(b,pi-b,nc):
                    nick=.11*bell((theta-.306)/.142) if j==0 and sign==1 else 0
                    row.append(V((sign*r*cos(theta),sign*r*sin(theta),z-nick)))
                rows.append(row)
            o=k.mesh('Slotted dome',[],[],steel,root)
            surface(o,rows)
            o.data.polygons[-1].use_smooth=False
            for poly in list(o.data.polygons)[nc-1:-2:nc]:poly.use_smooth=False
            o.location=cap.location
            o.rotation_euler.z=a
            if j<2:k._bevel(o,.000064)
def lever_boot(k,parent,dark):
    # The clamped rim stays on the stem. The mouth rocks with the pivot,
    # folding deeper on the side toward which the steel shaft swings.
    o=child(parent.parent,'Retainer')
    o.parent=parent
    o.location=(0,0,0)
    o.modifiers.clear()
    o.active_material=dark
    n=52
    profile=[(-7.44,6.05),(-7.15,6.41),(-6.54,6.49),(-6.08,6.16),
             (-5.72,5.63),(-5.31,5.45),(-4.86,5.67),(-4.52,6.20),
             (-4.11,6.42),(-3.56,6.15),(-3.18,5.65),(-2.7,4.91),
             (-2.05,4.24),(-1.47,4.02),(-1.04,4.02),(-.78,4.28),
             (-.41,4.3),(-.14,4.14),(-.06,3.7)]
    def fold(s):
        rows=[]
        for z,r in profile:
            row=[]
            b=smooth((z+6.1)/6.05)
            for th in np.arange(n)*tau/n:
                c=bell((z+3.38+sin(2*th)*.37)/1.28)
                wrinkle=c*(.29*sin(4*th+.5)+.11*sin(8*th+2.4)+.28*s)
                # The compressed lip lifts beside the mould line.
                pinch=bell((th-2.63-.28*s)/.42)
                wrinkle+=pinch*(.14+.49*s)*c
                p=V(((r+wrinkle)*cos(th),(r+wrinkle)*sin(th),
                     z+(.34*sin(th*3+1.1)-pinch*.37*s)*c))
                row.append(p.lerp(Xrot(s*.45)@p,b))
            rows.append(row)
        return rows
    surface(o,fold(0))
    setup_shapes(o)
    shape(o,'Fold',[.001*p for row in fold(1) for p in row],[(df,max(0,a/.45)) for df,a in SPRING])
    shape(o,'Kick',[.001*p for row in fold(-.10) for p in row],[(df,max(0,-a/.045)) for df,a in SPRING])

def cap_material(m):
    # Stain concentrated on the upper flank. Contact polish also breaks
    # up the satin highlight. Retain the pale green toggle pigment.
    nt=m.node_tree
    shader=nt.nodes['Principled BSDF']
    shader.inputs['Coat Weight'].default_value=.19
    shader.inputs['Coat Roughness'].default_value=.28
    coord=next(n for n in nt.nodes if n.type=='TEX_COORD')
    noise=next(n for n in nt.nodes if n.type=='TEX_NOISE')
    distance=nt.nodes.new('ShaderNodeVectorMath')
    distance.operation='DISTANCE'
    # The previous strokes wipe across the near shoulder before
    # coming to rest on the thumb side. Carry the rub over the radius.
    distance.inputs[1].default_value=(-.0017,.00767,.00575)
    nt.links.new(coord.outputs['Object'],distance.inputs[0])
    rng=nt.nodes.new('ShaderNodeMapRange')
    rng.inputs[1].default_value=.0022
    rng.inputs[2].default_value=.0096
    rng.inputs[3].default_value=1
    rng.inputs[4].default_value=0
    nt.links.new(distance.outputs['Value'],rng.inputs[0])
    mask=nt.nodes.new('ShaderNodeMath')
    mask.operation='MULTIPLY'
    nt.links.new(rng.outputs[0],mask.inputs[0])
    nt.links.new(noise.outputs[0],mask.inputs[1])
    mix=nt.nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value=shared._rgba('DEE8D0')
    mix.inputs[2].default_value=shared._rgba('B5834A')
    nt.links.new(mask.outputs[0],mix.inputs[0])
    nt.links.new(mix.outputs[0],shader.inputs['Base Color'])
    for i,node in enumerate((distance,rng,mask,mix)):node.location=(-1020+210*i,490)
    finish=Finish(m)
    finish.wear(mask.outputs[0],.208)
    # Variation of the gloss in the moulded phenolic, most apparent in
    # the vertical streak of window light down the length of the cap.
    fine=finish.node('TexNoise',-824,-751)
    fine.inputs['Scale'].default_value=785.
    fine.inputs['Detail'].default_value=2.5
    finish.link(coord.outputs['Object'],fine.inputs[0])
    finish.bump(fine.outputs[0],.000022,-199,-809)
    coat=finish.math('MULTIPLY',noise.outputs[0],.34,-533,-751)
    finish.set('Coat Roughness',finish.math('ADD',coat,.044,-321,-689))
    finish.set('Coat Weight',.265)

def switch(root,k):
    rod=obj('C.ROD')
    timeline(rod,'rotation_euler',SPRING,0)
    tip=obj('C.Rate tip')
    assert (V(base.RATE_TIP)-ROD-tip.location).length<1e-6
    tip.modifiers.clear()
    # Maintain r8 over the contact band, touch point and reference pivot.
    # Rounded edge rolls tangentially up to a very slightly domed top.
    cap=[(-11,5.05),(-10.95,6.8),(-10.72,7.28),(-10.35,7.65),
         (-9.84,7.86),(-9.36,7.96),(-8.74,7.98),(-7.94,7.98),
         (-7.81,7.9),(-7.52,7.9),(-7.38,8),(-6.77,8),(7.7,8),(9.,8)]
    cap.extend((9+2*sin(a),6+2*cos(a)) for a in np.arange(1,9)*pi/16)
    cap.extend([(11.16,4.65),(11.27,2.77),(11.32,1.07),(11.33,.21)])
    surface(tip,lathe_table(cap,72))
    cap_material(tip.active_material)
    steel=metal(k)
    dark=k.mat('Bellows','3D3C39',.035,.363,noise=338,bump=.000036)
    dry=Finish(dark)
    dry.set('Sheen Weight',.18)
    dry.set('Sheen Roughness',.42)
    dry.set('Coat Weight',.31)
    dry.set('Coat Roughness',.203)
    seat=k.empty('Switch bearing',ROD,parent=root)
    lever=obj('C.Rate lever')
    lever.location=(0,0,0)
    lever.active_material=steel
    surface(lever,lathe_table([(-2,3.68),(-.16,3.88),(.13,3.96),(.56,4.48),
                             (.81,4.58),(1.23,4.64),(1.38,5.24),(1.82,5.33),
                             (1.98,5.23),(2.11,5.05),(2.46,4.70)]))
    k.cyl('Crimp',(0,0,.00127),.00469,.00022,mat('C.Fastener'),rod,n=48,bevel=.00008)
    lever_boot(k,seat,dark)
    thread(k,seat,steel)
    turned(k,'Retaining lip',[(-8.12,6.13),(-8,6.7),(-7.8,6.83),(-7.3,6.79),
                              (-7.13,6.53),(-7.05,6.23)],steel,seat)
    k.cyl('Seat',(0,0,-.01714),.01336,.00094,mat('C.Black'),seat,n=64,bevel=.00023)
    k.cyl('Washer',(0,0,-.01637),.01267,.00084,steel,seat,n=64,bevel=.00019)
    nut=child(root,'Nut')
    nut.location.z=ROD.z-.01386
    nut.rotation_euler.z=.392
    nut.scale.z=.865
    nut.modifiers[0].segments=4
    nut.active_material=steel
    k.cyl('Shoulder',(0,0,-.01187),.0082,.00068,mat('C.Fastener'),seat,n=48,bevel=.00019)
    fasteners(k,root,steel,mat('C.Black'))
    # Support clears the angled panel inboard. Thin gasket under the switch box.
    support=child(root,'Rate support')
    support.location.x=.722
    support.scale.x=.81
    support.location.y+=.006
    baseplate=child(root,'Switch mount')
    baseplate.modifiers[0].segments=5
    body=k.mat('Switch casting','626965',.31,.431,noise=324,bump=.000089)
    baseplate.active_material=body
    rounded_edge(k,'Shadow line',seat,(0,-.017,-.024),56,81,6,
               [(-.75,-.23),(-.48,.22),(.34,.22),(.62,-.24)],mat('C.Black'))
    rounded_edge(k,'Cast shoulder',seat,(0,-.017,-.026),56,81,6,
                [(-1.47,-.14),(-1.29,.56),(-1.01,.84),(.84,.84),(1.2,.61),(1.42,-.19)],body)
    k.box('Saddle',(.729,-1.582,4.490),(.047,.083,.093),mat('C.Frame'),root,bevel=.006)
    for x in (-.013,.013):
        k.cyl('Anchor',(x,.02345,-.0476),.00369,.00284,steel,seat,(pi/2,0,0),n=6,bevel=.00034)
        k.cyl('Recess',(x,.02481,-.0476),.00156,.00038,mat('C.Black'),seat,(pi/2,0,.08),n=6)
    return rod

# Finish in rest coordinates. The rubber grain and Beta cloth weave have
# to move WITH the creases. They must not swim on an animated shape.
class Finish:
    def __init__(self,m):
        self.nt=m.node_tree
        self.bs=self.nt.nodes['Principled BSDF']
        self.inputs=self.bs.inputs
        self.link=self.nt.links.new
    def node(self,name,x,y):
        nd=self.nt.nodes.new('ShaderNode'+name)
        nd.location=(x,y)
        return nd
    def set(self,s,value):
        key=self.inputs[s]
        if hasattr(value,'is_output'):self.link(value,key)
        else:
            for e in list(key.links):self.nt.links.remove(e)
            key.default_value=value
    def math(self,op,a,b,x,y):
        m=self.node('Math',x,y)
        m.operation=op
        for i,p in enumerate((a,b)):
            if hasattr(p,'is_output'):self.link(p,m.inputs[i])
            else:m.inputs[i].default_value=p
        return m.outputs[0]
    def colors(self,value,c1,c2,x,y):
        nd=self.node('MixRGB',x,y)
        self.link(value,nd.inputs[0])
        for j,c in enumerate((c1,c2),1):
            if hasattr(c,'is_output'):self.link(c,nd.inputs[j])
            else:nd.inputs[j].default_value=shared._rgba(c)
        return nd.outputs[0]
    def vector(self,label,x,y):
        a=self.node('Attribute',x-211,y)
        a.attribute_name='RATE_G.'+label
        xyz=self.node('SeparateXYZ',x,y)
        self.link(a.outputs['Vector'],xyz.inputs[0])
        return list(xyz.outputs)
    def bump(self,height,depth,x,y):
        mb=self.node('Bump',x,y)
        mb.inputs['Distance'].default_value=depth
        mb.inputs['Strength'].default_value=.66
        if self.inputs['Normal'].links:
            self.link(self.inputs['Normal'].links[0].from_socket,mb.inputs['Normal'])
        self.link(height,mb.inputs['Height'])
        self.set('Normal',mb.outputs[0])
    def fix(self):
        # Supply a deformation-invariant coordinate to existing noises.
        old=next((n for n in self.nt.nodes if n.type=='TEX_COORD'),None)
        if not old:return
        rest=self.node('Attribute',-1230,-70)
        rest.attribute_name='RATE_G.Rest'
        for link in list(old.outputs['Object'].links):
            self.link(rest.outputs['Vector'],link.to_socket)
    def wear(self,mask,amount):
        # Wipe the high spots smooth. Preserve small-scale roughness.
        reduction=self.math('MULTIPLY',mask,amount,-517,-475)
        v=self.math('SUBTRACT',self.rough(),reduction,-287,-513)
        self.set('Roughness',self.math('MAXIMUM',v,.127,-102,-497))
    def rough(self):
        return self.inputs['Roughness'].links[0].from_socket
def attr(o,label,values):
    a=o.data.attributes.new('RATE_G.'+label,'FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',np.array(values,dtype='f').ravel())
def rest_positions(o):
    xyz=np.zeros(len(o.data.vertices)*3,dtype='f')
    o.data.vertices.foreach_get('co',xyz)
    return xyz.reshape(-1,3)
def polished(o,thumb):
    # Longitudinal distance on the stationary mesh. Approx. 1 mm moulded
    # ribs merge into smooth raised knuckles and a rubbed fingertip.
    pts=rest_positions(o)
    n=N_THUMB if thumb else NDIGIT
    index=o.data['thumb_rows_begin'] if thumb else 0
    G=pts[index:].reshape(-1,n,3)
    C=G.mean(1)
    s=np.r_[0,np.linalg.norm(np.diff(C,axis=0),axis=1).cumsum()]*1000
    x,a=np.meshgrid(s,np.arange(n)*(tau/n),indexing='ij')
    h=x/s[-1]
    phase=x*tau/(1.14 if thumb else 1.07)+.64*np.sin(2*a+.10*x)+.38*np.cos(3*a-.21*x)
    bends=(.205,.572) if thumb else (.388,.66)
    visibility=smooth_np(h/.118)*smooth_np((.925-h)/.174)
    for j in bends:visibility*=1-.88*np.exp(-((h-j)/.055)**2)
    polish=smooth_np((h-.61)/.27)*(.89+.1*np.sin(a+.49*x))
    values=np.zeros((len(pts),3))
    values[index:]=np.stack((phase,visibility,polish),axis=2).reshape(-1,3)
    attr(o,'Cure',values)
def latex(m,thumb):
    g=Finish(m)
    g.fix()
    phase,amp,polish=g.vector('Cure',-1310,786)
    sine=g.math('SINE',phase,0,-1110,789)
    rib=g.math('MULTIPLY',amp,sine,-919,750)
    # Smooth the crown of each rib under the grazing window reflection.
    for bump in (node for node in g.nt.nodes if node.type=='BUMP'):
        bump.inputs['Distance'].default_value=.000021
    g.bump(rib,.000026,-121,-455)
    tex=next(n for n in g.nt.nodes if n.type=='TEX_NOISE')
    tex.inputs['Scale'].default_value=524
    grain=g.math('MULTIPLY',rib,.206 if thumb else .154,-732,747)
    val=g.math('ADD',tex.outputs[0],grain,-542,674)
    g.set('Base Color',g.colors(val,'2D3033' if thumb else '2A2D30',
             '3A3E42' if thumb else '373B3E',-299,672))
    # The broad hand polish is independent of the grain scale. Keep
    # the fine variation within a narrow band across the black bladder.
    grain_map=next(node for node in g.nt.nodes if node.type=='MAP_RANGE')
    grain_map.inputs[3].default_value=.269
    grain_map.inputs[4].default_value=.33
    r=g.rough()
    smear=g.math('MULTIPLY',polish,.036,-714,972)
    g.set('Roughness',g.math('SUBTRACT',g.math('ADD',r,.017,-553,921),smear,-335,920))
    g.set('IOR',1.51)
    g.set('Coat Weight',.25)
    g.set('Coat Roughness',.208)
    g.set('Sheen Weight',.113 if thumb else .076)
    g.set('Sheen Roughness',.41)
    g.set('Sheen Tint',shared._rgba('D9DADA'))

def twill(m):
    g=Finish(m)
    g.fix()
    u,v,w=g.vector('Loom',-1560,938)
    warp=g.math('SINE',u,0,-1370,928)
    fill=g.math('SINE',v,0,-1370,748)
    grid=g.math('MULTIPLY',warp,fill,-1178,916)
    amp=g.math('MULTIPLY',grid,.062,-984,932)
    sample=next(n for n in g.nt.nodes if n.name=='Weave')
    col=g.math('ADD',amp,sample.outputs[0],-765,920)
    shades=('B2A691','FFF9EC') if m==mat('G.Cotton tape') else ('ABA596','FFFEF6')
    g.set('Base Color',g.colors(col,*shades,-481,924))
    g.bump(grid,.000039,-84,-877)
    g.set('Sheen Weight',.217)
    g.set('Sheen Roughness',.498)
    for n in g.nt.nodes:
        if n.type=='BUMP' and n.inputs['Distance'].default_value>.00068:
            n.inputs['Distance'].default_value=.00048

def cloth_finish(col):
    for o in col.objects:
        if o.type!='MESH' or o.active_material is None:continue
        if o.active_material.name in ['RATE_G.'+s for s in ('Beta cloth','Cotton tape','Hand bladder','Ribbed rubber','Woven strap')]:
            attr(o,'Rest',rest_positions(o))
    for o,n,r in [(obj('G.Cuff'),N_CUFF,55.),(obj('G.Sleeve'),N_SLEEVE,69.)]:
        g=rest_positions(o).reshape(-1,n,3)*1000
        s=np.linalg.norm(g[1:]-g[:-1],axis=2).mean(1).cumsum()
        u,v=np.meshgrid(np.arange(n)*tau/n*r,np.r_[0,s])
        # Diagonal weave, about three screen pixels per float in the insert.
        attr(o,'Loom',np.stack(((u*.88+v*.475)*8.24,(u*.475-v*.88)*8.11,0*u),axis=2))
    for m in (mat('G.Beta cloth'),mat('G.Cotton tape')):twill(m)
    polished(obj('G.Thumb bladder'),True)
    for name in FINGERS:
        o=next(o for o in obj('G.'+name).children if o.type=='MESH')
        polished(o,False)
    latex(mat('G.Hand bladder'),True)
    latex(mat('G.Ribbed rubber'),False)
    g=Finish(mat('G.Anodized wrist'))
    g.set('Coat Weight',.26)
    g.set('Coat Roughness',.158)
    g.set('Metallic',.493)
    noise=g.node('TexNoise',-695,20)
    noise.inputs['Scale'].default_value=185.
    uv=g.node('TexCoord',-1000,50)
    g.link(uv.outputs['Object'],noise.inputs[0])
    g.set('Base Color',g.colors(noise.outputs[0],'0D356C','1C5EA5',-400,180))
    g.bump(noise.outputs[0],.000012,-357,-102)

def cream(k,pivot):
    ivory=mat('C.Handgrip')
    thumb=k.mat('Ivory burnish','CDBFA4',.03,.27,noise=220,bump=.000038)
    for i,o in enumerate(sorted([o for o in pivot.children if '.Rest' in o.name],key=lambda o:o.location.z)):
        if i in (1,3):o.active_material=thumb
    for m in (ivory,thumb):
        g=Finish(m)
        g.set('Coat Weight',.21 if m==ivory else .36)
        g.set('Coat Roughness',.225)
        g.set('Metallic',.014)
        n=next(n for n in g.nt.nodes if n.type=='TEX_NOISE')
        old=next(n for n in g.nt.nodes if n.type=='TEX_COORD')
        grain=g.node('TexNoise',-856,559)
        grain.inputs['Scale'].default_value=43.9
        grain.inputs['Detail'].default_value=4.8
        g.link(old.outputs['Object'],grain.inputs[0])
        g.set('Base Color',g.colors(grain.outputs[0],'C6B591' if m==ivory else 'BCA979','E6DAC0',-466,583))
        n.inputs['Roughness'].default_value=.60
        if m==ivory:
            # Right at the spot where the thumb rests on the crown.
            dist=g.node('VectorMath',-922,-643)
            dist.operation='DISTANCE'
            dist.inputs[1].default_value=(-.0183,.0054,.0451)
            g.link(old.outputs['Object'],dist.inputs[0])
            falloff=g.node('MapRange',-708,-644)
            falloff.interpolation_type='SMOOTHERSTEP'
            falloff.inputs[1].default_value=.003
            falloff.inputs[2].default_value=.016
            falloff.inputs[3].default_value=1
            falloff.inputs[4].default_value=0
            g.link(dist.outputs['Value'],falloff.inputs[0])
            g.wear(falloff.outputs[0],.137)
            color=g.inputs['Base Color'].links[0].from_socket
            warm=g.math('MULTIPLY',falloff.outputs[0],.219,-555,876)
            g.set('Base Color',g.colors(warm,color,'BD9F71',-270,832))

def rounded_edge(k,label,parent,pos,w,l,corner,section,m):
    # A single, rolled perimeter. Rounded plan as well as elevation.
    rows=[]
    for z,proud in section:
        r=corner+proud
        row=[]
        for j,(x,y) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for theta in np.linspace(j*pi/2,(j+1)*pi/2,9):
                row.append(V((x*(w*.5-corner)+r*cos(theta),
                              y*(l*.5-corner)+r*sin(theta),z)))
        rows.append(row)
    o=k.mesh(label,[],[],m,parent)
    surface(o,rows)
    o.data.polygons[-1].use_smooth=False
    o.data.polygons[-2].use_smooth=False
    o.location=pos
    return o
def mounting(k,pivot,root):
    """A compression joint behind the switch, through-bolts, and a
    shallow accordion seal around the unmoved throttle post."""
    stand=pivot.parent
    steel=metal(k)
    black=mat('C.Black')
    enamel=mat('C.Frame')
    cover=child(stand,'Controller')
    cover.modifiers[0].segments=6
    child(root,'Throttle support').location.y=-1.656
    rounded_edge(k,'Joint line',stand,(0,0,-.029),149.,152.,13.,
                 [(-2,-.32),(-1.8,.37),(-.2,.37),(.0,-.32)],black)
    rounded_edge(k,'Lid flange',stand,(0,0,-.029),149.,152.,13.,
                 [(-.3,-.15),(.0,.72),(.42,1.06),(2.35,1.06),(2.78,.65),(3,-.3)],enamel)
    for x in (-.052,.052):
        for y in (-.054,.054):
            k.cyl('Counterbore',(x,y,-.0144),.00567,.00084,black,stand,n=20,bevel=.00031)
            k.cyl('Hold down',(x,y,-.01339),.00495,.0018,steel,stand,n=24,bevel=.00039)
            k.cyl('Hex recess',(x,y,-.01246),.00257,.00026,black,stand,(0,0,y*17+x*18),n=6)
    # A single nested rubber seal. Every fold dips into the next. The five
    # original pleats are fitted to each other and to the collar on the post.
    seal=k.mat('Neoprene','222527',.018,.366,noise=395,bump=.000037)
    k.cyl('Clamp rim',(0,0,-.013),.0656,.0042,enamel,stand,n=88,bevel=.001)
    k.cyl('Seal ring',(0,0,-.01096),.0628,.0015,steel,stand,n=88,bevel=.00046)
    pleats=sorted([o for o in stand.children if '.Pleat' in o.name],key=lambda p:p.location.z)
    # Differences in pitch accumulate along the compressed folds, then
    # return to zero at the seals. The post itself remains stationary.
    for j,o in enumerate(pleats):
        d=-11.2+6.15*j
        r=59-4.78*j
        a=np.arange(76)*tau/76
        def folded(t):
            rows=[]
            for z,w in [(-.16,-.22),(.29,1.36),(.87,2.21),(1.59,2.28),(2.32,1.93),
                        (2.91,.92),(3.38,-.31),(4.59,-4.63),(5.37,-5.12),(6.18,-4.86)]:
                q=j+z/6.15
                phase=sin(pi*q/5)
                # One side buckles under a resting hand and the opposite
                # side opens a little. The two joint lips share the drift.
                lean=phase*(1.94+.69*t)
                shift=np.interp(q,[0,1,2,3,4,5],[0,-.59,.21,.53,-.29,0])
                dz=phase*(.39*np.sin(3*a-.23*q)+.21*np.sin(5*a+.46*q)
                    +(.84+.48*t)*np.cos(a-2.31)+.47*np.sin(2*a+2.53*q))
                radius=r+w+phase*(.41*np.sin(4*a+.78*q)+.31*np.cos(2*a-q*.77))
                radius+=t*phase*(.43*np.cos(a+1.07*q)-.12*np.sin(3*a))
                rows.append(np.stack((radius*np.cos(a)-lean,radius*np.sin(a)+.39*lean,
                                     z+d+dz+shift),axis=1))
            return np.asarray(rows)
        o.location=(0,0,0)
        o.modifiers.clear()
        v0=folded(0)
        surface(o,v0)
        o.active_material=seal
        attr(o,'Rest',v0*.001)
        valley=np.array([0,0,.02,.04,.12,.36,.88,1.,.94,.56])
        drag=valley[:,None]*np.maximum(0,.41+.37*np.cos(4*a-.44*j)+.15*np.sin(11*a+.29*j))
        attr(o,'Valley',np.stack((drag,0*drag,0*drag),axis=2))
        setup_shapes(o)
        shape(o,'Side load',folded(1)*.001,[(f+.26*j,v) for f,v in
              [(-37,0),(-18,.18),(-9,.54),(-5,.66),(-1,.79),(.5,1),
               (2,.82),(4,.72),(9,.63),(18,.15),(33,0)]])
    # Darkened matte flanks, a thin dull trace in the folds and a
    # polished crest. Leave the flight cabin clean of surface dust.
    g=Finish(seal)
    g.fix()
    trace=g.vector('Valley',-1265,575)[0]
    grain=next(n for n in g.nt.nodes if n.type=='TEX_NOISE')
    mix=g.math('MULTIPLY',trace,grain.outputs[0],-1014,711)
    g.set('Base Color',g.colors(mix,'272A2C','615E55',-410,700))
    g.set('Roughness',g.math('ADD',g.rough(),g.math('MULTIPLY',trace,.18,-840,493),-474,436))
    # Raised dust cap, swivel and retaining band.
    swivel=turned(k,'Swivel seal',[(17,36.4),(18.7,35.98),(19.5,35),(20.67,31.28),
             (21.55,29),(22.86,27.55),(24.42,27.11),(25,26.32)],seal,stand,n=72)
    attr(swivel,'Rest',rest_positions(swivel))
    lower=child(pivot,'Lower')
    lower.modifiers.clear()
    lower.location=(0,0,0)
    surface(lower,lathe_table([(21,24.2),(24,25.5),(24.27,26.2),(25.9,26.23),
        (27,25.91),(27.32,25.14),(27.6,22.62),(28,22.14),(29.4,21.95),
        (35.4,21.95),(36.24,22.22),(36.72,23.12),(38.14,23.27),(39.02,22.8),
        (40.5,21.73),(41.42,20.95),(43,20.91)],n=72))
    k.cyl('Spacer',(0,0,.02992),.02224,.00109,black,pivot,n=64,bevel=.00022)
    k.cyl('Collar',(0,0,.03124),.02251,.0016,steel,pivot,n=64,bevel=.00021)
    k.cyl('Rub lip',(0,0,.04258),.02197,.00135,black,pivot,n=64,bevel=.00036)
    # Flush fastener through the grip heel. Set on the thumb side,
    # below the pinky. Small separation at the mould parting line.
    q=k.empty('Grip pin',(-.02185,.004,base.GRIP_DROP-.071),
              V((-.974,.204,-.13)).to_track_quat('Z','Y'),pivot)
    k.cyl('Socket recess',(0,0,.0001),.0039,.00118,black,q,n=38,bevel=.00046)
    k.cyl('Pin',(0,0,.00060),.00335,.00054,steel,q,n=32,bevel=.00022)
    k.cyl('Tool slot',(0,0,.00091),.00168,.00015,black,q,(0,0,.43),n=6)
    # Rocker screws and dark gasket at the rate support.
    k.box('Setback',(.722,-1.596,4.519),(.0364,.078,.0047),black,root,bevel=.0022)
    k.box('Bracket',(.724,-1.597,4.513),(.038,.080,.0108),enamel,root,bevel=.00247)
    for y in (-1.618,-1.577):
        k.cyl('Bracket screw',(.7058,y,4.535),.00417,.00353,steel,root,(0,-pi/2,0),n=6,bevel=.00037)
        k.cyl('Bracket well',(.70393,y,4.535),.00157,.00023,black,root,(0,-pi/2,0),n=6)

def brace(hand):
    """Short isometric squeeze. The thumb root bears the force, the
    distal contact rings are exempt. Tension takes longer to leave the cuff."""
    keys=[(-14,0),(-9,.12),(-6,.18),(-3,.39),(-1,.69),(0,1),(1,.96),
          (3,.53),(5,.21),(9,.1),(15,.026),(22,0)]
    def bulge(p):
        x,y,z=p.T*1000
        a=np.arctan2(z,x)
        u=np.maximum(0,np.cos(a-2.1))
        v=smooth_np((-y-28)/38)*smooth_np((y+162)/39)
        # Root moves into the press. The rubber bladder rolls
        # along the cuff binding. Deeper diagonal wrinkle over the radius.
        drive=v*(.13+.87*u)
        wave=1.13*np.exp(-((y+71-5*np.sin(3*a))/17)**2)*np.cos(.397*y+a*2+1.65*u)
        wave+=1.12*np.exp(-((y+111+8*np.cos(3*a))/7.6)**2)*np.sin(.431*y-2*a)
        wave+=1.37*np.exp(-((y+121)/15.8)**2)
        # A short pressure ridge just proximal to the cuff binding.
        vfold=y+60+12*np.sin(2*a+.62)
        wave+=2.42*np.cos(.314*vfold)*np.exp(-(vfold/12.6)**2)
        return .001*np.stack((drive*(-1.2+wave*np.cos(a)),
                 drive*(-1.85-.47*wave),drive*(.37+wave*np.sin(a))),axis=1)
    def full(o,name):
        b=o.data.shape_keys.key_blocks[name]
        data=np.zeros(len(b.data)*3,dtype='f')
        b.data.foreach_get('co',data)
        return data.reshape(-1,3)
    for name,target,lag in [('Thumb bladder','Pressure %.2f'%PULSE,0),
                            ('Cuff','Reach',.53),('Twin topstitch','Reach',.53),
                            ('Webbing','Reach',.12)]:
        o=obj('G.'+name)
        delta=bulge(full(o,target))
        if name=='Thumb bladder':
            ind=o.data['thumb_rows_begin']
            ring=np.arange(len(delta)-ind)/N_THUMB
            delta[ind:]*=smooth_np((45-ring)/29)[:,None]
        shape(o,'Brace',rest_positions(o)+delta,[(f+lag,w) for f,w in keys])
    for o in hand.children:
        if o.name.startswith('RATE_G.Box tack'):lag=.12
        elif o.name.startswith(('RATE_G.Flat fell','RATE_G.Binding return')):lag=.53
        else:continue
        shape(o,'Brace',rest_positions(o)+bulge(full(o,'Reach')),
              [(f+lag,w) for f,w in keys])

    buckle=obj('G.Buckle')
    delta=bulge(np.array([[get_value(buckle,'location',i,0) for i in range(3)]]))[0]
    timeline(buckle,'delta_location',[(f+.12,w*delta) for f,w in keys])

def machine_finish(k,root,pivot):
    """Turned bushing, crossed tool traces and one small torque mark.
    Keep the top of the box quiet behind the greenish switch tip."""
    machined=k.mat('Turned stock','C0C4C0',.72,.28,noise=123,bump=.000013)
    g=Finish(machined)
    tex=next(n for n in g.nt.nodes if n.type=='TEX_COORD')
    vector=g.node('VectorMath',-935,563)
    vector.operation='MULTIPLY'
    vector.inputs[1].default_value=(108.,108.,2425.)
    g.link(tex.outputs['Object'],vector.inputs[0])
    marks=g.node('TexNoise',-691,554)
    marks.inputs['Scale'].default_value=1
    marks.inputs['Detail'].default_value=2.2
    g.link(vector.outputs[0],marks.inputs[0])
    g.bump(marks.outputs[0],.000029,-108,-416)
    g.set('Base Color',g.colors(marks.outputs[0],'A6ACA9','D7D8CD',-400,516))
    g.set('Anisotropic',.29)
    g.set('Metallic',.58)
    seat=child(root,'Switch bearing')
    for o in (child(root,'Nut'),child(seat,'Washer'),child(seat,'Retaining lip'),
              child(seat,'Bushing thread'),obj('C.Rate lever'),child(pivot,'Collar')):
        o.active_material=machined
    # A lacquer dab runs down one facet onto the washer and breaks at
    # the hex chamfer.
    angle=.392+pi/2+.103
    outside=12*cos(pi/6)/cos(.103)
    q=k.empty('Torque witness',rot=(0,0,angle),parent=seat)
    varnish=k.mat('Seal lacquer','B96031',.11,.36,noise=765,bump=.000084)
    def stroke(path):
        rows=[]
        for i,(d,z,w) in enumerate(path):
            cy=.09*sin(i*1.56)+.154*(z+13.)
            rows.append([V((d+.078*sin(a),cy+w*cos(a),z+.084*sin(a)))
                          for a in np.arange(10)*tau/10])
        o=k.mesh('Lacquer dab',[],[],varnish,q)
        surface(o,rows)
    stroke([(8.52,-11.66,.13),(8.95,-11.67,.49),(9.3,-11.68,.64),
            (outside-.38,-11.68,.78),(outside-.13,-11.77,.73),
            (outside,-11.98,.81),(outside,-12.52,.86),(outside,-13.26,.66),
            (outside,-14.47,.68),(outside,-14.96,.6),(outside,-15.36,.37),
            (outside-.12,-15.79,.38),(outside-.18,-15.94,.34)])
    stroke([(outside-.12,-15.96,.36),(11.2,-15.92,.54),(11.77,-15.93,.34),(11.99,-15.93,.09)])
    # Two faint arcs where a driver slipped. In the enamel, below a full
    # scratch through to the alloy. A dull nick on the outer shoulder.
    scuff=k.mat('Glazed enamel','858981',.51,.316)
    for r,a,b in [(4.86,1.08,2.03),(4.58,1.42,2.06)]:
        k.tube('Screw scuff',[(.001*(-20+r*cos(t)),.001*(SCREW_Y+r*sin(t)),-.017486)
                             for t in np.linspace(a,b,15)],.000079,scuff,seat)
    k.tube('Edge scuff',[(-.02883,.012+y*.001,-.02554+.000052*sin(y*3))
                         for y in np.linspace(-1.4,1.06,11)],.000092,machined,seat)
    # Muted stipple of the grey castings, with a slight shift between
    # removable cover and support. Base shades are the shared panel enamel.
    for name,c,d in [('Switch casting','525954','737873'),('Frame','4F5654','646862')]:
        g=Finish(mat('C.'+name))
        t=next(n for n in g.nt.nodes if n.type=='TEX_NOISE')
        g.set('Base Color',g.colors(t.outputs[0],c,d,-366,529))
        g.set('Coat Weight',.082)
        g.set('Coat Roughness',.32)

def polish_handle(k,profiles,pivot):
    # The heel pin is flush on a tapered wall. Follow the slope of the
    # moulding at the drill line. A few pale rubs rather than deep gouges.
    a=pi-.196
    r=grip_radius(a,-71,profiles)
    z=-(grip_radius(a,-70.5,profiles)-grip_radius(a,-71.5,profiles))
    q=child(pivot,'Grip pin')
    q.location=(.001*r*cos(a),.001*r*sin(a),base.GRIP_DROP-.071)
    q.rotation_quaternion=V((cos(a),sin(a),z)).to_track_quat('Z','Y')
    scuff=k.mat('Casein','C6B694',.024,.247,noise=809,bump=.000022)
    rng=np.random.default_rng(SEED+1)
    for i in range(6):
        line=[]
        z0=rng.uniform(-60,-53)
        a0=rng.uniform(2.46,2.8)
        travel=rng.uniform(2.1,5.6)
        for t in np.linspace(0,1,12):
            u=a0+.046*t+.005*sin(4*t+i)
            h=z0+travel*t
            r=grip_radius(u,h,profiles)-.046
            line.append((.001*r*cos(u),.001*r*sin(u),base.GRIP_DROP+.001*h))
        k.tube('Heel rub',line,rng.uniform(.000064,.00011),scuff,pivot)

def rub_patch(g,centre,radius,amount,colour):
    """Patch on an exposed land of the moulding, in object coordinates."""
    tex=next(n for n in g.nt.nodes if n.type=='TEX_COORD')
    noise=next(n for n in g.nt.nodes if n.type=='TEX_NOISE')
    dist=g.node('VectorMath',-1065,938)
    dist.operation='DISTANCE'
    dist.inputs[1].default_value=centre
    g.link(tex.outputs['Object'],dist.inputs[0])
    fade=g.node('MapRange',-847,923)
    fade.interpolation_type='SMOOTHERSTEP'
    fade.inputs[1].default_value=.001
    fade.inputs[2].default_value=radius
    fade.inputs[3].default_value=1.
    fade.inputs[4].default_value=0.
    g.link(dist.outputs['Value'],fade.inputs[0])
    value=g.math('MULTIPLY',fade.outputs[0],noise.outputs[0],-627,986)
    original=g.inputs['Base Color'].links[0].from_socket
    g.set('Base Color',g.colors(value,original,colour,-262,973))
    g.wear(value,amount)

def switch_fittings(k,root):
    """Lid hardware and restrained wear in the light from the port."""
    seat=child(root,'Switch bearing')
    plate=child(root,'Switch mount')
    steel=metal(k)
    enamel=mat('C.Switch casting')
    rub_patch(Finish(enamel),(-.0137,.0183,.0305),.0167,.24,'878778')
    # Painted identification on the inboard face of the control.
    # This is an assembly marking, below the edge of the bright lid.
    dull=k.mat('Anodised tablet','343938',.30,.445,noise=357,bump=.000031)
    paint=k.mat('Filled engraving','DDD9C4',.05,.524,noise=450,bump=.000012)
    tab=k.empty('Tablet',(-.02792,-.01635,-.0438),(pi/2,-.005,-pi/2),seat)
    rounded_edge(k,'Tag',tab,(0,0,0),55.7,12.8,1.72,
                 [(-.17,-.08),(.25,0),(.46,-.06),(.56,-.22)],dull)
    legend=k.text('Switch legend','RATE OF DESCENT',(0,.00012,.000574),
                  .00337,paint,tab,(0,0,0),width=.0432)
    legend.data.resolution_u=3
    for i,x in enumerate((-.02419,.02434)):
        y=.00027 if i else -.00014
        k.cyl('Plate eye',(x,y,.00059),.00186,.00019,mat('C.Black'),tab,n=18)
        turned(k,'Hammer rivet',[(.54,1.49),(.79,1.51),(1.12,1.17),(1.23,.67),
               (1.21,.39),(1.08,.23)],steel,tab,(x,y,0),n=16)
    # On the two rear caps a short pair of lock wires winds clockwise
    # into the head, then doubles back under the second screw.
    alloy=k.mat('Tie wire','9C9B8E',.68,.33,noise=338,bump=.000018)
    x=np.linspace(-17.18,17.18,105)
    u=(x-x[0])/(x[-1]-x[0])
    a=2*pi*8*u+.61
    for sign in (-1,1):
        y=SCREW_Y+3.55*(u-.5)+.37*np.sin(pi*u)+sign*.28*np.cos(a)
        z=-15.77-.69*np.sin(pi*u)+sign*.28*np.sin(a)
        pts=np.array([x,y,z]).T*.001
        cable=k.tube('Safety twist',pts.tolist(),.000297,alloy,seat,res=0)
        # Flex the free section a fraction at the snap. Both ends stay set.
        setup_shapes(cable)
        def flex(pts):
            v=pts.copy()
            v[:,2]+=.00041*np.sin(pi*u)**2
            v[:,1]+=.00018*np.sin(pi*u)
            return v
        shape(cable,'Take up',flex(pts),[(-2,0),(-.5,.14),(.51,1),(1.3,.04),
                   (2.08,.43),(2.96,0),(3.9,.32),(4.55,.03),(5.46,.16),(7,0)])
    for sign in (-1,1):
        arc=np.linspace(-1.04,2.19,23)
        path=[(.001*sign*(20+(3.46+.27*sin(t+1.04))*sin(t)),.001*(SCREW_Y+sign*(3.46+.27*sin(t+1.04))*cos(t)),
               -.01596+.000048*cos(2*t)) for t in arc]
        k.tube('Tucked end',path,.000282,alloy,seat,res=0)

    # Exposed metal glints on a few short patches of the inboard rim.
    # Sample the actual five bevel chords so each rub stays on the paint.
    shade=k.mat('Dull alloy','AFB2A4',.57,.404,noise=513,bump=.000028)
    blend=k.mat('Rubbed finish','797B72',.44,.364,noise=821,bump=.000041)
    rng=np.random.default_rng(SEED+211)
    def facet(angle):
        pos=angle*10/pi
        j=int(pos)
        return tuple((j+1-pos)*f(j*pi/10)+(pos-j)*f((j+1)*pi/10) for f in (cos,sin))
    def chord(u,a,is_x):
        co,si=facet(a)
        return (-22-6.028*co,u,24.5+6.028*si) if is_x else (u,34.5+6.028*co,24.5+6.028*si)
    def film(name,rows,m):
        verts=np.array(rows).reshape(-1,3)*.001
        fs=[(j,j+1,j+3,j+2) for j in range(0,len(verts)-2,2)]
        k.mesh(name,verts.tolist(),fs,m,plate,smooth=True)
    for start,span,mid,w,is_x in [(23,5.9,1.01,.078,True),(29.9,1.3,1.04,.063,True),
                 (20.8,1.41,.99,.037,True),(-19,2.49,.79,.051,True),
                 (-17,3.68,1.24,.056,False),(-9,2.23,.62,.049,False)]:
        rows=[]
        for u in np.linspace(0,1,17):
            a=mid+.07*(u-.5)+rng.uniform(-.022,.022)
            v=w*sin(pi*u)**.56*rng.uniform(.42,1.26)
            rows.append([chord(start+span*u,a+side*(v+.001),is_x) for side in (1,-1)])
        film('Edge fleck',rows,shade)
    # A driver has dragged lightly across the enamel out of its slot,
    # interrupted by the washer and by the front corner radius.
    for i in range(17):
        x,y,theta,maximum=[(-18.,29.,-1.1,9.0),(-20.,-27.,.63,10.),
                 (-8.,33.,-1.89,4.7),(-10.,5.,-2.1,6.2)][i%4]
        theta+=rng.uniform(-.48,.48)
        length=rng.uniform(1.42,maximum)
        w=rng.uniform(.041,.133)
        x+=rng.uniform(-1.71,1.2)
        y+=rng.uniform(-1.16,1.28)
        # Keep the scratch inside the flat footprint of this casting.
        length=min(length, max(.4,(x+21.64)/max(.001,-cos(theta))))
        rows=[]
        for u in np.linspace(0,1,10):
            v=.15*sin(pi*u)+rng.uniform(-.038,.038)
            rows.append([(x+length*u*cos(theta)-sin(theta)*(v+s),
                          y+length*u*sin(theta)+cos(theta)*(v+s),30.521+.00051*i)
                          for s in (0.,.006+2*w*sin(pi*u)**.56)])
        film('Lid abrasion',rows,blend if i%5 else shade)



def handle_marks(k,profiles,pivot):
    """A thumb-polished band, two short mould nicks and a parting seam."""
    ivory=mat('C.Handgrip')
    rub_patch(Finish(ivory),(-.018,.009,-.032),.032,.16,'AF906D')
    dark=k.mat('Worn casting seam','AF956A',.02,.415,noise=610,bump=.000029)
    bright=k.mat('Bare ivory','E9DFC7',.03,.328,noise=352,bump=.000029)
    # Seen across the handle at a grazing angle, the step between the
    # mould halves terminates under the shoulder of the crown.
    for m,w,ex,angle in [(dark,.000153,.042,2.08),(bright,.00016,.057,2.1)]:
        path=[]
        for h in np.linspace(-78,18,40):
            a=angle+.007*sin(.1*h)+.003*sin(.48*h)
            r=grip_radius(a,h,profiles)+ex-.37*(1-smooth((h+78)/14))
            path.append((.001*r*cos(a),.001*r*sin(a),base.GRIP_DROP+.001*h))
        k.tube('Parting line',path,w,m,pivot,res=0)
    for a,h in [(2.68,-49.7),(2.35,-24.3)]:
        for off,m in [(-.17,bright),(.12,dark)]:
            path=[]
            for v in np.linspace(-1,1,9):
                angle=a+.042*v
                z=h+v*.37+.061*sin(5*v)+off
                r=grip_radius(angle,z,profiles)-.014
                path.append((.001*r*cos(angle),.001*r*sin(angle),base.GRIP_DROP+.001*z))
            k.tube('Contact pull',path,.000217,m,pivot,res=0)


def return_lead(k,root):
    """A short, anchored electrical lead tucked behind the box.
    Keep the run outboard of the cut edge of panel 5 throughout."""
    rubber=k.mat('Cable jacket','343632',.016,.414,noise=904,bump=.000075)
    barrel=k.mat('Passivated fitting','938E7D',.65,.36,noise=491,bump=.000036)
    gland=k.empty('Strain relief',(.715,-1.6355,4.599),(pi/2,0,0),root)
    turned(k,'Boot flange',[(-.31,7.42),(.81,7.62),(1.24,7.4),(1.28,6.13)],
           rubber,gland,n=24)
    k.cyl('Gland flats',(0,0,.00327),.00714,.00421,barrel,gland,(0,0,.142),n=6,bevel=.0004)
    turned(k,'Cord grip',[(4.98,5.31),(5.41,5.59),(6.64,5.54),(7.04,5.08),
           (8.26,4.99),(8.44,4.39),(8.64,4.29),(9.08,4.19)],barrel,gland,n=24)
    turned(k,'Tail sleeve',[(8.3,3.95),(9.7,4.31),(14.25,3.96),(14.74,4.01),
           (15.15,3.71),(15.4,3.17)],rubber,gland,n=20)
    ferrule=k.empty('Return grommet',(.7315,-1.673,4.456),(0,-pi/2,0),root)
    turned(k,'Cable seal',[(-1.5,6.34),(.94,6.51),(1.76,6.22),(2.54,5.11),(3.01,3.69)],
           rubber,ferrule,n=20)
    # The coiled-in memory of the jacket bows out of plane. Both
    # tangents enter straight into their ferrules. The impulse dies away.
    points=spline([(715,-1648,4599),(715,-1654,4599),(714,-1664,4596),
                   (712.6,-1671,4587),(711.8,-1674,4571),(712.1,-1674,4545),
                   (710.6,-1672,4504),(709.2,-1672,4479),(710.7,-1672.2,4466),
                   (717.4,-1672.7,4458.6),(724,-1673,4456),(732,-1673,4456)],5)*.001
    cord=k.tube('Rate lead',points.tolist(),.00305,rubber,root,res=2)
    setup_shapes(cord)
    u=np.linspace(0,1,len(points))
    v=points+np.outer(np.sin(pi*u)**3,(-.00043,-.00024,-.00008))
    amplitudes=[(-2,0),(0,.24),(1.5,1),(3,.04),(4.8,.42),(6.1,.02),(7.4,.16),(9.2,.0)]
    shape(cord,'Cable deflection',v,amplitudes)
    # Faint cloth binding at the bend, tight against the jacket.
    wrap=k.mat('Binding cord','897F6C',.02,.59,noise=863,bump=.000069)
    for i in (9,10):
        centre=(points[i]+points[i+1])*.5
        ob=k.rod('Chafe wrap',centre+(points[i]-centre)*.49,centre+
                 (points[i+1]-centre)*.49,.00323,wrap,root,n=16)
        timeline(ob,'delta_location',[(df,tuple(w*(v[i]-points[i]))) for df,w in amplitudes])

def cuff_response(hand):
    """The sleeve snugs against the rear lip just after wrist extension."""
    key=[(-31,0),(-22,.16),(-12,.51),(-4,.62),(-1,.71),(1.16,1.),
         (3.75,.8),(5.44,.73),(8.5,.71),(16,.32),(29,.19),(38,.10)]
    socket=next(q for q in hand.children if q.name=='RATE_G.Bearing bias')
    for o in socket.children:
        if not o.name.startswith(('RATE_G.Sleeve','RATE_G.Gather stitch','RATE_G.Bound seam')):continue
        v=rest_positions(o)
        x,d,z=v.T*1000
        a=np.arctan2(z,x)
        mask=smooth_np((d-21)/20)*smooth_np((104-d)/55)*(.62-.38*np.cos(a))
        wave=d+4.2*np.sin(3*a)+2.6*np.cos(5*a-.5)
        src=1.77*np.sin(.233*wave+1.41)+.72*np.sin(.46*wave)
        delta=np.stack((src*np.cos(a),-1.91+.31*src,src*np.sin(a)),axis=1)*mask[:,None]
        shape(o,'Bunch',v+.001*delta,key)
    # Small paired marks where the latch is dragged under the detent.
    k=shared._Kit('RATE_G')
    stock=k.mat('Latch witness','ACAFAC',.68,.41,noise=672,bump=.000067)
    for a0,a1,y in ((2.31,2.42,-.0013),(2.438,2.46,-.00132),(2.84,2.914,-.00944)):
        path=[]
        for i,a in enumerate(np.linspace(a0,a1,9)):
            r=(.05774 if y>-.005 else .05792)-.00021*(1-sin(pi*i/8))
            path.append((r*cos(a),y+.00012*sin(i*.53+a),r*sin(a)))
        k.tube('Detent rub',path,.000181,stock,socket,res=0)

def build():
    with base.collection('RATE') as col:
        root=base.section('RATE')
        k=shared._Kit('RATE_G')
        c=shared._Kit('RATE_C')
        rod=switch(root,c)
        pivot=obj('C.TTCA')
        hand=hand_motion(pivot)
        profiles=grip_shape(c,pivot)
        fit_thumb(k,hand,rod,profiles)
        fit_fingers(hand,profiles)
        webbing(k,hand)
        sleeve(k,hand)
        brace(hand)
        cloth_finish(col)
        cream(c,pivot)
        mounting(c,pivot,root)
        polish_handle(c,profiles,pivot)
        machine_finish(c,root,pivot)
        switch_fittings(c,root)
        handle_marks(c,profiles,pivot)
        cuff_response(hand)
        return_lead(c,root)
