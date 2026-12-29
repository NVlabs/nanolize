"""S1 and S3 right hand. Re-loft the five rays on the existing continuous skin.
All measurements are mm in the frame of HAND_Station. The skin keeps
its topology. Nails, cuticles and fine down follow the reshaped hand.
"""
import bpy
import numpy as np
import base
import region_hand as hand
from mathutils import bvhtree

# The first four sockets follow the metacarpal row. From each socket,
# locate PIP, DIP, pad and tip. For the thumb include its basal joint,
# followed by MCP, IP, pad and tip.
FINGERS = [
    [(-21.2,-41.7,-19.7),(-13.1,-23.0,-31.7),(-9.,-10.4,-34.6),(-7.3,-4.7,-34.9)],
    [(-34.5,-49.,-41.7),(-30.1,-29.,-54.6),(-29.8,-16.,-55.7),(-30,-9.9,-55)],
    [(-54.7,-51.2,-50),(-52,-30,-57),(-53,-17.7,-54.7),(-53.6,-12.2,-52.7)],
    [(-76.4,-48.6,-48.5),(-74.2,-33,-48.2),(-74.4,-23.6,-42.6),(-74.7,-20,-39)]]
THUMB = [(-96,-72,48),(-49,-34,51),(-21.5,-15.0,47.1),(-7.4,-6.1,36.),(-2,-2.5,29.7)]
# Radial/dorsal frame for the interosseous and the web.
PALM = np.array([[.72957712,-.22708696,.64509594],[.68389857,.24225441,-.68818277],
                 [0.,.94326258,.3320477]])
HEEL = 9.0 * PALM[:, 0]
N = hand.DIGIT_ROWS
S = np.array(hand.STEPS)
WIDTH = (56,56,56,56,88)
OFF = np.r_[0,np.cumsum(WIDTH)]*N
R = base.GRIP_R*1000.
# Start two knurls ahead so the thumb base clears the web on the return.
GRIP_OFFSET = 2*np.pi*2/hand.N_KNURL if hand.REVERSE else 0.

def ss(x):
    t=np.clip(x,0.,1.)
    return t*t*(3.-2.*t)

def bell(x):
    return np.exp(-np.square(x))

def unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-8)

def curve(seq,t):
    # Cardinal spline in joint number.
    v=np.asarray(seq)
    k=np.clip(t.astype(int),0,len(v)-2)
    u=(t-k)[...,None]
    a,b,c,d=v[np.maximum(k-1,0)],v[k],v[k+1],v[np.minimum(k+2,len(v)-1)]
    return b+(.5*u)*((c-a)+u*(2*a-5*b+4*c-d+u*(-a+3*b-3*c+d)))

def get(k):
    a=np.empty(3*len(k.data),'f')
    k.data.foreach_get('co',a)
    return a.reshape(-1,3).astype(float)*1000.

def set_co(data,points):
    data.foreach_set('co',np.ascontiguousarray(points*.001,'f').ravel())

def pivot(v):
    n=np.array(hand.MN)
    angle=-.33
    return np.cos(angle)*v+np.cross(n,v)*np.sin(angle)+n*(v@n)[...,None]*(1-np.cos(angle))

def bend(p):
    index=np.array(hand.RAYS[0][0])
    return pivot(p-index)+index+[5,4,-3]

def basis(i,knots,t,opposed=False):
    # Ease the direction change over the round bony part of each joint.
    # The dorsal normal follows the finger through the crook.
    width=.285 if i==4 else .355
    ctr=curve(knots,t)
    tangent=unit(curve(knots,np.minimum(t+width,4.))-curve(knots,np.maximum(t-width,0.)))
    if i<4:
        m=ss(t/.43)[...,None]
        tangent=unit((1-m)*pivot(np.array(hand.MT))+m*tangent)
    if i==4:
        if opposed:
            # Keep the thumbnail visible from local frame 82 through 145.
            m=ss((t-.22)/2.15)[...,None]
            normal=(1.-m)*[.31,-.61,.73]+m*[.23,-.66,.72]
        else:
            # The thumbnail turns towards the observer over the crown.
            m=ss((t-.26)/2.18)[...,None]
            normal=(1.-m)*[.35,-.71,.66]+m*[.26,-.83,.73]
        b=unit(np.cross(normal,tangent))
    else:
        hinge=unit(np.cross(knots[1]-knots[0],knots[2]-knots[1]))
        side=pivot(np.array(hand.MB))
        mix=(.87 if i==0 else .90)*ss(t/1.45)[...,None]
        w=side+(hinge-side)*mix
        b=unit(w-tangent*(w*tangent).sum(-1,keepdims=True))
    n=np.cross(tangent,b)
    return ctr,np.stack((n,b,tangent),axis=-2)

def original(i,s):
    c,n,b=np.array([hand.digit_basis(i,float(t)) for t in s]).transpose(1,0,2)
    return c,np.stack((n,b,np.cross(b,n)),axis=1)

def skin_section(i,p):
    """Keep the existing asymmetric shaft, extensor folds and cuticles.
    Recover pulp flattened against the old rim before bending the finger."""
    m=WIDTH[i]
    c,b=original(i,S)
    q=p.copy().reshape(N,m,3)
    r=np.hypot(q[:,:,0],q[:,:,2])
    restore=(r<28.4)&(q[:,:,1]>-18.2)&(S[:,None]>1.65)
    angle=(np.arange(m)/m-.125+(.118 if i==4 else 0.))*np.pi*2
    saved=hand.R
    try:
        hand.R=-1.   # sample the package's unloaded profile
        for j,k in zip(*np.where(restore)):
            q[j,k]=hand.digit(i,S[j],float(angle[k]))[0]
    finally:
        hand.R=saved
    # The old pose sheared the index pulp almost in half along the axis.
    if i==0:
        shear=.476*ss((S[:,None]-2.35)/.696)*ss(-np.cos(angle)/.44)
        q[:,:,1]=c[:,1:2]+(q[:,:,1]-c[:,1:2])/(1-shear)
    return np.einsum('ijk,ilk->ijl',q-c[:,None,:],b)

def scale(i,t):
    width=[.965,.952,.943,.92,1.119][i]
    r=1+(width-1)*ss(t*2.)
    return np.stack([r,r,np.ones_like(t)],axis=-1)

def reshape(i,knots,p,section,opposed=False):
    ctr,b=basis(i,knots,S,opposed=opposed)
    q=ctr[:,None,:]+np.einsum('ijk,ikl->ijl',section*scale(i,S)[:,None,:],b)
    # Keep the barrel clear of the shaft while allowing a soft pad to
    # press against it. Leave .23 mm for the high points of the knurls.
    if i in (0,4):
        mask=(S[:,None]>2.45)&(q[:,:,1]>-14)&(q[:,:,1]<15)
        radius=np.hypot(q[:,:,0],q[:,:,2])
        j,k=np.unravel_index(np.argmin(np.where(mask,radius,1.e3)),mask.shape)
        radial=unit(q[j,k]*[1,0,1])
        shift=(R-(1.4 if i==0 else 1.41)-radius[j,k])*radial
        knots[3:]+=shift
        ctr,b=basis(i,knots,S,opposed=opposed)
        q=ctr[:,None,:]+np.einsum('ijk,ikl->ijl',section*scale(i,S)[:,None,:],b)
        radius=np.hypot(q[:,:,0],q[:,:,2])
        on=ss((q[:,:,1]+25.)/2.9)*ss((21-q[:,:,1])/4.)
        clearance=.4*(1.-ss((q[:,:,1]+16.)/2.5))
        press=on*np.maximum(R-.23+clearance-radius,0.)
        q+=unit(q*[1,0,1])*press[:,:,None]
        print('Hand grip',i,'shift',np.round(shift,2),'pressed',round(press.max(),3),'mm',
              'patch',q[press>.01].mean(0).round(2) if np.any(press>.01) else 'empty')
    if i<4:
        # Preserve the four shared sockets, rolling each root gradually
        # into its new direction.
        c0,b0=original(i,S)
        p=p.reshape(N,WIDTH[i],3)
        m=ss(S/.16)[:,None,None]
        q+=((bend(p)+(ctr-bend(c0))[:,None,:])-q)*(1-m)
    return q

def nail_parameters(i,fold):
    if not fold:
        a=np.tile(np.linspace(-1,1,hand.NAIL_U),hand.NAIL_V*2)
        v=np.tile(np.repeat(np.linspace(0,1,hand.NAIL_V),hand.NAIL_U),2)
    else:
        # The package's cuticle has ten bevel samples at each station.
        n=34 if i in (0,4) else 18
        x=np.arange(n,0,-1)/n
        edge=np.array([(-1+.105*(1-u)**12,.906*u) for u in x]+
                      [(1.790*j/n-.895,0.) for j in range(n)]+
                      [(1-.105*(1-u)**12,.906*u) for u in np.arange(n+1)/n])
        a,v=np.repeat(edge,10,axis=0).T
    angle=.8*a*(.986+.035*np.sin(np.pi*v)-.096*abs(2*v-1)**4)
    t0,t1=np.array([hand.nailshape(i,u) for u in angle/.807]).T
    return t0+(t1-t0)*v

def plate(i,knots,p,fold,opposed=False):
    t=nail_parameters(i,fold)
    c0,b0=original(i,t)
    c,b=basis(i,knots,t,opposed=opposed)
    section=np.einsum('ij,ikj->ik',p-c0,b0)
    if 0 < i < 4:
        # Settle the eponychium against the bed on the unladen digits.
        if fold:
            section[:,0] -= .48
        else:
            v = np.tile(np.repeat(np.linspace(0,1,hand.NAIL_V),hand.NAIL_U),2)
            section[:,0] -= .23*(1-ss(v/.48))
    return c+np.einsum('ik,ikj->ij',section*scale(i,t),b)

def saddle(q,thumb):
    """Reshape the base as a mound from the wrist with a saddle
    dipping into the index root. Cross sections run over its free edge."""
    grid=np.ones((hand.WRIST_ROWS+hand.NP+1,hand.QS),bool)
    grid[hand.WRIST_ROWS+9:hand.WRIST_ROWS+30,63:84]=False
    ids=np.zeros_like(grid,int)
    ids[grid]=np.arange(grid.sum())
    ids=ids[hand.WRIST_ROWS:]
    edge=np.r_[ids[8,62:84],ids[8:30,84],ids[30,84:62:-1],ids[30:8:-1,62]]
    # Lift the dorsal side of the thumb from the radius, then let
    # the hollow at the base of the first metacarpal taper into it.
    t,j=np.indices(ids.shape)
    lump=bell((t-22)/12.)*bell((j-61)/7.)
    delta=lump[:,:,None]*[-1.5,3.,4.6]
    used=grid[hand.WRIST_ROWS:]
    q[ids[used]]+=delta[used]@PALM.T
    # Dorsum and volar leaf meet around the round free edge.
    # Across the palm, along the thumb, around the web between them.
    width=np.arange(62,85)
    cut=np.array([[-94.,30.,19.],[-82.,30.,20.],[-71.,30.,19.],
                  [-61.,31.,17.],[-51.,31.,12.],[-61.,34.,3.],[-74.,38.,-4.]])
    seam=curve(cut,np.interp(width,[62,66,70,74,78,81,84],np.arange(len(cut))))
    for k in range(30,42):
        row=ids[k,width]
        m=(k-30)/12.
        q[row]=(1-m)*seam@PALM.T+m*q[ids[42,width]]
        q[row]+=np.sin(np.pi*m)*(bell((width-78)/6.)[:,None]*[.6,.4,1.2])@PALM.T
    shell=q[edge]@PALM
    target=thumb@PALM
    jj=np.arange(88)
    angle=np.remainder((jj+44),88)-44
    mound=bell(((angle-2)/18.)**2)
    # Fan cross sections from the wrist through the dorsal fold.
    stations=[36,40,44,48,52,56,60,64,68,72,76,80]
    fan=np.array([[-90,54,-8],[-80,48,-6],[-69,43,-5],[-61,38,1],
                  [-50,34,8],[-53,33.6,14],[-65,35,19],[-76,36,22],
                  [-88,39,24],[-96,44,25],[-104,49,24],[-112,54,23]])
    crest=np.array([[-73,56,-6],[-69,51,-5],[-64,46,-4],[-59,42,-1],
                    [-54,39,4],[-47,37,9],[-52,36.4,15],[-63,38,20],
                    [-73,41,23],[-80,45,24],[-82,49,25],[-83,54,25]])
    shaft=np.array([[-62,54,-4],[-61,50,-3],[-60,47,-2],[-58,44,-1],
                    [-54,42,2],[-52,40,5],[-51,38,10],[-54,39,16],
                    [-59,40,19],[-62,43,21],[-63,46,22],[-64,50,23]])
    u=np.interp(jj,stations,np.arange(len(fan)))
    mcp=target[np.abs(S-1).argmin()].copy()
    web=ss((jj-33)/11)*ss((83-jj)/9)
    ctrl=np.array([shell,curve(fan,u),curve(crest,u),curve(shaft,u),
                   target[np.abs(S-1.83).argmin()]])
    for k,s in enumerate(S):
        if s>1.83:break
        if s<1.:
            target[k]=shell*(1-s)+mcp*s
            target[k]+=np.sin(np.pi*s)*(mound[:,None]*[0.,4.6,4.5]+[0.,.6,.4])
        m=np.interp(s,[0,.48,1.,1.38,1.83],[0,1,2,3,4])
        h=curve(ctrl.transpose(0,2,1).reshape(5,-1),np.array(m)).reshape(3,-1).T
        target[k]+=web[:,None]*(h-target[k])
    # Gently swell the ball between the radius and the first MCP.
    u,v,d=target.transpose(2,0,1)
    belly=bell((u+102.)/25.)*ss(S[:,None]/.34)*ss((v-32.)/21.)
    target[:,:,1]+=6.4*belly
    target[:,:,2]+=7.4*belly*ss((d+2)/14.)
    thumb[:]=target@PALM.T
    smooth=np.zeros(len(q))
    smooth[ids[used]]=(ss((j-48)/14)*ss((103-j)/15)*ss((t-6)/12))[used]
    smooth[-N*88:]=np.repeat(ss((1.80-S)/.49),88)*np.tile(.49+.51*web,N)
    return smooth

def relax(me,q,factor,steps=55):
    # Fair the transitions on the existing manifold. The fine hinge
    # creases are already sculpted and stay out of the smoothing mask.
    idx=np.empty(len(me.edges)*2,'i')
    me.edges.foreach_get('vertices',idx)
    u,v=idx.reshape(-1,2).T
    sel=factor>1.e-4
    a=np.r_[u[sel[u]],v[sel[v]]]
    b=np.r_[v[sel[u]],u[sel[v]]]
    sub,rev=np.unique(a,return_inverse=True)
    cost=.75*factor[sub]/np.bincount(rev)
    for _ in range(steps):
        d=q[b]-q[a]
        q[sub]+=np.array([np.bincount(rev,x) for x in d.T]).T*cost[:,None]

PALE = (1.2, 1.75, 1.7, 1.)   # delivered (1.075, 1.251, 1.22): the pressed skin loses more of its red


def _paler(ob):
    """The blanching tint of the skin (not of the nail beds) reads at film size."""
    for mat in ob.data.materials:
        if not mat or not mat.node_tree:
            continue
        for nd in mat.node_tree.nodes:
            if nd.bl_idname != 'ShaderNodeMixRGB' or nd.blend_type != 'MULTIPLY' or nd.inputs[2].is_linked:
                continue
            c = nd.inputs[2].default_value
            if abs(c[0]-1.075) < .003 and abs(c[1]-1.251) < .003:
                nd.inputs[2].default_value = PALE
                print('HAND pale tint raised in', mat.name)


def roll_curve(keys):
    return next(f for f in base.action_curves(keys.animation_data.action)
                if f.data_path=='key_blocks["Roll"].value')

def pre_load(keys):
    # Retain the preparatory rotation of the hand before the stroke.
    fc=roll_curve(keys)
    frames=list(range(-4,30,2))
    vals=[fc.evaluate(f)+.19*(1.-ss((f-5.)/22.)) for f in frames]
    for f,v in zip(frames,vals):
        fc.keyframe_points.insert(f,float(v))
    # Match the palm's partial Roll to the angular bias of the two pads.
    for pt in fc.keyframe_points:
        pt.co_ui.y+=GRIP_OFFSET/hand.TURN
    fc.update()

def animate(o,p,q,lock,rigid,flex,corrections,preload,size):
    """On loaded distal segments use the wheel's sine and cosine,
    leaving the forearm, wrist, quiver and take-up on the delivered keys."""
    me=o.data
    keys=me.shape_keys
    blocks=keys.key_blocks
    if preload: pre_load(keys)
    if 'Gather' not in blocks and np.any(flex):
        gather=o.shape_key_add(name='Gather',from_mix=False)
        set_co(gather.data,p)
        # setup_shot has already shifted the hand from sequence time
        # to shot time. Match its actual curve, including the S3 offset.
        hand_keys=bpy.data.objects['HAND_Operator'].data.shape_keys
        action=hand_keys.animation_data.action
        source=next(c for c in base.action_curves(action)
                    if c.data_path=='key_blocks["Gather"].value')
        for point in source.keyframe_points:
            f,v=point.co
            gather.value=v
            gather.keyframe_insert('value',frame=f)
    if size!=1.:
        # Re-open the pinch to the unchanged barrel diameter before
        # generating both rotation keys, tapering back to the scaled wrist.
        radius=np.hypot(q[:,0],q[:,2])
        move=q*((1.-ss((radius-30.)/104.))*(1./size-1.))[:,None]
        move[:,(0,2)]*=np.minimum(1.,29.5/np.maximum(1.,radius))[:,None]
        move[:,1]*=1.-ss((-q[:,1]-16.)/17.)
        q=q+move
        # Carry the carpus toward the roots of the fingers, tapering
        # across the palm. All loaded pads and both nails stay pinned.
        along = -(q @ PALM[:, 0])
        q += ss((along-76.)/76.)[:, None] * (HEEL/size)
    r=q*np.array([1,0,1])
    tangent=np.cross([0,1,0],r)
    for k in blocks[1:]:
        d=get(k)-p
        d*=1-rigid[:,None]
        if k.name=='Gather':
            d+=flex
        set_co(k.data,q+d)
    set_co(blocks[0].data,q)
    set_co(me.vertices,q)
    if np.max(lock)>0:
        # Two shape targets are sufficient for every angle. They also
        # pin the nail bed and its cuticle, without moving the wrist.
        for name,offset,values in zip(('Knurl tangent','Knurl inward'),
                        (tangent*.30,-r*.04),corrections):
            key=o.shape_key_add(name=name,from_mix=False)
            key.slider_min=-1.
            key.slider_max=1.2
            set_co(key.data,q+offset*lock[:,None])
            for f,v in values:
                key.value=v
                key.keyframe_insert('value',frame=f)
    me.update()

def cup_hand(rays, cascade=False):
    # The three free fingers flex at the MCPs. Rotate each whole chain
    # about its own hinge so segment lengths and the IP bends stay fixed.
    if cascade:
        # Flex the ring and little fingers 5 and 10 degrees beyond the middle finger.
        # The fingertips form a diagonal through frame 49.
        specs = (
            (1, 11.0,  5.0,  2.5, .17),  # Middle (Long): close to index, least curled
            (2, 14.0,  8.5,  5.0, .17),  # Ring: ~5 deg more flexed, cleanly readable
            (3, 17.0, 12.5,  8.0, .20),  # Little: ~10 deg more flexed, cleanly readable
        )
        for i, deg_mcp, deg_pip, deg_dip, tilt in specs:
            a, b, c = rays[i, :3]
            hinge = unit(np.cross(b - a, c - b))
            ax_mcp = unit(hinge + [0., tilt, 0.])
            for j0, ax, deg in ((0, ax_mcp, deg_mcp), (1, hinge, deg_pip), (2, hinge, deg_dip)):
                orig = rays[i, j0].copy()
                r = rays[i, j0 + 1:] - orig
                th = np.deg2rad(deg)
                rays[i, j0 + 1:] = orig + (
                    r * np.cos(th) + np.cross(ax, r) * np.sin(th)
                    + np.outer(r @ ax, ax) * (1.0 - np.cos(th))
                )
        return
    for i,(degrees,tilt) in enumerate(((11.,.215),(14.,.20),(16.,.24)),1):
        a,b,c=rays[i,:3]
        # Give the middle finger room to pass behind the loaded index.
        axis=unit(unit(np.cross(b-a,c-b))+[0.,tilt,0.])
        r=rays[i,1:]-a
        theta=np.deg2rad(degrees)
        rays[i,1:]+=np.cross(axis,r)*np.sin(theta)+(np.outer(r@axis,axis)-r)*(1-np.cos(theta))

def round_palm(me,q,parts):
    # Fit a low, continuous arch between the carpus and the MCP row.
    # Work in the same coordinates as the thumb web so the displacement
    # stays continuous across the seam. Do not inflate the palmar side.
    x,v,d=(q@PALM).T
    wrist=ss((x+171.)/40.)
    dorsal=ss((d+.50*(26.-v)-.09*(x+120.)-4.)/17.)
    arch=wrist*bell((x+108.)/42.)*bell((v-18.)/27.)*dorsal
    # Carry the little-finger side of the heel into the outer knuckle.
    edge=wrist*bell((x+119.)/26.)*bell((v+7.)/15.)*bell((d+9.)/28.)
    crest=bell((x+98.)/31.)*bell((v-50.)/16.)*ss((d+4.)/18.)
    gate=np.ones(len(q))
    gate[:hand.WRIST_ROWS*hand.QS]=0.
    for i,part in enumerate(parts):
        gate[part]=np.repeat(ss((1.5-S)/.94) if i==4 else ss((.83-S)/.75),WIDTH[i])
    heel=5.4*edge
    thumb=4.*crest
    lift=7.9*arch+.48*heel
    # Blend the back of the hand into the thenar area without lifting
    # the individual knuckles or the web between the two loaded pads.
    lift+=2.35*wrist*dorsal*bell((x+116.)/36.)*bell((v-23.)/27.)
    move=lift[:,None]*np.array(hand.MN)
    move+=np.stack((np.zeros_like(heel),-heel-thumb,-.6*thumb),axis=1)@PALM.T
    q+=gate[:,None]*move
    relax(me,q,gate*np.minimum(1.,arch+.5*edge),40)

    # The first metacarpal runs from the radius to the thumb MCP.
    # Lower its crown and blend the overhang into the first web space.
    x,v,d=(q@PALM).T
    ridge=bell((x+94.)/33.)*ss((v-43.)/28.)
    root=bell((x+76.)/29.)*bell((v-53.)/17.)*ss((d-13.)/14.)
    # Widen the thumb-index opening across both sides of the seam.
    # Preserve a rounded margin of tissue on the dorsal surface.
    throat=bell((x+57.)/15.)*bell((v-34.)/14.)*bell((d-9.)/15.)
    roll=bell((x+66.)/18.)*bell((v-37.)/10.)*ss((d-11.)/10.)
    # Give the index side a longer descent and ease the bottom of the U.
    along=throat*(-6.3-1.25*bell((v-23.)/8.))
    crown=6.7*ridge
    across=-crown+5.4*throat*np.tanh((v-34.)/5.5)
    height=-.24*crown-1.6*root+1.18*roll
    q+=gate[:,None]*(np.stack((along,across,height),axis=1)@PALM.T)
    relax(me,q,gate*np.minimum(1.,.86*root+roll+throat),68)
    # Under load the margin of the web draws slightly towards the knob.
    # Use the existing pressure cue to follow grip and subsequent release.
    tension=np.stack((.62*throat,-.28*throat,.46*roll),axis=1)
    return gate[:,None]*(tension@PALM.T)


def web_relief(ob,q):
    """First web space, in material millimetres. Keep the free margin soft."""
    x,v,d=(q@PALM).T
    # The back of the hand rolls away at the web. Fade on the inside
    # before the projection could reach the underside of the pinch.
    mask=ss((v-7.)/8.)*ss((69.-v)/6.)*ss((d-10.)/9.)*ss((x+102.)/11.)*ss((-x-39.)/10.)
    uv=np.stack(((x+104.)/64.,(v-6.)/64.,mask),axis=1)
    hand.attribute(ob.data,'Web',uv,'FLOAT_VECTOR')
    # A 64 mm patch at 16 samples per mm resolves the fine creases.
    n=1024
    layer=np.zeros((n,n,4),'f')
    rng=np.random.default_rng(513)
    def fold(channel,centre,angle,length,width,depth,bow,phase):
        # Single tapered furrow with unequal, rounded shoulders. The short
        # tributaries do not all start at the same point or have equal depth.
        a,b=centre
        r=.55*length+abs(bow)+4*width
        def span(t):
            return slice(max(int((t-r)*16),0),min(int((t+r)*16)+1,n))
        iy,ix=span(b-6.),span(a+104.)
        y,x=np.ogrid[iy,ix]
        dx=(x+.5)/16.-104.-a
        dy=(y+.5)/16.+6.-b
        c,s=np.cos(angle),np.sin(angle)
        along=(dx*c+dy*s)/(length*.5)
        fade=ss((1.-abs(along))/.65)
        warp=bow*along**2+width*(.27*np.sin(6*along+phase)+.11*np.sin(19*along-phase))
        offset=(dy*c-dx*s-warp)/(width*(1.+.19*np.sin(8*along+phase)))
        envelope=depth*fade*(.79+.17*np.sin(10*along+phase)+.08*np.cos(17*along-phase))
        def profile(t):
            return .36*bell((t-1.54)/1.36)+.19*bell((t+1.7)/1.65)-bell(t)
        layer[iy,ix,channel]+=envelope*profile(offset)
        if channel==0:
            # With less compression the same fold has a broader trough.
            layer[iy,ix,2]+=envelope*profile(offset/1.83)

    # Folds stay organically soft inside the fleshy web saddle (never etched like scratches onto dorsal MCP).
    for j,(a,b,angle,length,width,depth,bow) in enumerate([
            (-70.1,40.9,.60,13.,.95,.115,-.72),
            (-68.1,44.2,.74,8.6,.72,.068,-.52),
            (-73.4,36.7,.40,8.0,.68,.055,-.32),
            (-71.4,30.8,-.31,10.,1.3,.048,.45)]):
        fold(0,(a,b),angle,length,width,depth,bow,j*2.31)
    # Fine subtle dorsal skin micro-grain (MCP flexion pulls dorsal thumb skin taut, so keep striae
    # far below scratch depth at 1:1 4K).
    for a in np.arange(-94.,-46.,1.65):
        b=55.+rng.uniform(-3.1,3.1)
        fold(1,(a+rng.uniform(-.29,.29),b),1.01+.012*(a+72)+rng.uniform(-.126,.126),
             rng.uniform(3.2,7.0),rng.uniform(.28,.44),rng.uniform(.012,.024),
             rng.uniform(-.55,.06),rng.uniform(0,6.28))
    for a in np.arange(-80.,-61.,2.60):
        fold(1,(a,39.+rng.uniform(-1.,3.)),.88+.021*(a+70),rng.uniform(3.5,7.5),
             rng.uniform(.28,.42),rng.uniform(.011,.025),rng.uniform(-.50,.18),rng.uniform(0,6.28))
    for _ in range(49):
        a,b=rng.normal([-70.,40.],[7.5,6.1])
        fold(1,(a,b),.90+.028*(b-41)+rng.normal(0,.33),rng.uniform(2.,7.),
             rng.uniform(.18,.32),rng.uniform(.010,.028),rng.uniform(-.24,.24),rng.uniform(0,6.28))
    # Interrupted lines near the index side soften as the saddle opens.
    for _ in range(20):
        a,b=rng.normal([-72.,25.],[5.,4.1])
        fold(1,(a,b),.66+rng.normal(0,.24),rng.uniform(3.,7.),
             rng.uniform(.16,.28),rng.uniform(.012,.026),rng.uniform(-.26,.26),rng.uniform(0,6.28))
    # Signed relief, packed into the blend. No external image or per-frame noise.
    layer[:,:,:3]=.5+layer[:,:,:3]*1.85
    layer[:,:,3]=1.
    im=bpy.data.images.new('HAND_Web relief',width=n,height=n,alpha=False,float_buffer=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(layer.ravel())
    im.pack()
    m=hand.Texture('Skin')
    coord=m.attr('Web',1)
    axes=m.node('SeparateXYZ')
    m.link(coord,axes.inputs[0])
    tex=m.node('TexImage')
    tex.image=im
    tex.extension='EXTEND'
    tex.interpolation='Cubic'
    m.link(coord,tex.inputs[0])
    sep=m.node('SeparateXYZ')
    m.link(tex.outputs[0],sep.inputs[0])
    keys=ob.data.shape_keys
    load=None
    if keys and keys.animation_data and keys.animation_data.action:
        load=next((fc for fc in base.action_curves(keys.animation_data.action)
                   if fc.data_path=='key_blocks["Press"].value'), None)
    def response(label,rest,rise,fall,delay):
        control=m.node('Value')
        control.label=label
        out=control.outputs[0]
        if load is None:
            out.default_value=rest
            return out
        value=float(ss((load.evaluate(-5)-.12)/.86))
        for f in range(-4,151):
            p=float(ss((load.evaluate(f-delay)-.12)/.86))
            value+=(p-value)*(rise if p>value else fall)
            out.default_value=rest+(1.-rest)*value
            out.keyframe_insert(data_path='default_value',frame=f)
        return out
    # Fine lines retain more resting relief and recover a little later.
    primary=response('Web compression',.055,.55,.29,0)
    fine=response('Web striae',.29,.42,.24,1)
    relaxed=m.add(sep.outputs[2],-.5)
    narrow=m.calc('SUBTRACT',sep.outputs[0],sep.outputs[2])
    trough=m.add(relaxed,m.mul(narrow,primary))
    detail=m.mul(m.add(sep.outputs[1],-.5),fine)
    height=m.mul(m.add(m.mul(trough,primary),detail),axes.outputs[2])
    def source(name):
        return m.p.inputs[name].links[0].from_socket
    normal=m.bump(height,.72,.78,source('Normal'))
    rough=m.add(source('Roughness'),m.mul(height,-.082))
    m.set(Normal=normal,Roughness=rough)


def release_fingers(ob,hair,parts,near):
    """Ease the free fingers as the dial approaches its new setting."""
    def loaded(obj):
        # Reconstruct the loaded shape from the shot's own curves. This
        # includes the wheel turn, wrist weights and original gather.
        keys=obj.data.shape_keys
        rest=get(keys.key_blocks[0])
        pose=rest.copy()
        curves={fc.data_path:fc for fc in base.action_curves(keys.animation_data.action)}
        for k in keys.key_blocks[1:]:
            fc=curves.get(k.path_from_id('value'))
            if fc is not None:
                pose+=(get(k)-rest)*fc.evaluate(85)
        return rest,pose

    # Extra keys contain only the displacement from the existing motion.
    # The midpoint captures the curved path and the lag of the distal joints.
    def attach(obj,rest,pose,idx,s):
        if len(s)==0:
            return
        def unwind(t):
            p=pose[idx].copy()
            # Start at the tip so each proximal rotation carries every
            # joint distal to it. Blend over the skin flanking each hinge.
            for j in (2,1,0):
                a=centres[j]
                axis=axes[j]
                w=ss((s-j+.32)/.64) if j else ss(s/.46)
                # At mid-stroke, each successive joint trails by about
                # two frames. At either end the whole chain is at rest.
                progress=t-.075*j*4.*t*(1.-t)
                theta=-np.deg2rad(degrees[j])*progress*w[:,None]
                v=p-a
                p+=np.cross(axis,v)*np.sin(theta)+(np.outer(v@axis,axis)-v)*(1-np.cos(theta))
            return p-pose[idx]
        delta=unwind(1.)
        arc=unwind(.5)-.5*delta
        for suffix,move,values in [('ease',delta,amount),('arc',arc,4.*amount*(1.-amount))]:
            k=obj.shape_key_add(name=hand.DIGITS[i]+' '+suffix,from_mix=False)
            coords=rest.copy()
            coords[idx]+=move
            set_co(k.data,coords)
            for frame,value in zip(frames,values):
                k.value=float(value)
                k.keyframe_insert(data_path='value',frame=int(frame))
        obj.data.update()

    skin,pose=loaded(ob)
    down,down_pose=loaded(hair)
    # A loose starting grip closes twice. The little finger uncurls first,
    # the other two continue through the return of the wrist.
    frames=np.arange(-4,152)
    section=np.repeat(S,56)
    rows=np.argmin(abs(S[:,None]-[0.,1.,2.,4.]),axis=0)
    # MCP, PIP and DIP extension in degrees, ordered middle to little.
    extension=((4.5,9.,4.),(6.,11.,6.),(7.,14.,9.))
    for i,degrees in enumerate(extension,1):
        free=(.47,.62,.89)[i-1]
        trail=(0.,2.5,5.)[i-1]
        lead=3.5*(3-i)
        t=frames-trail
        u=frames-lead
        amount=(free*(1.-ss((t-6)/22))+.19*bell((t-33)/6)
                +.19*ss((u-42)/19)+.20*bell((u-62)/9)
                +.58*ss((u-79)/22)+.18*bell((u-105)/9)
                -.15*ss((u-110)/16)+.09*ss((u-126)/16))
        if i==3:
            amount+=.19*ss((u-53)/23)
        part=parts[i]
        centres=pose[part].reshape(N,56,3)[rows].mean(1)
        a,b,c=np.diff(centres,axis=0)
        hinge=unit(np.cross(a,b))
        axes=(unit(hinge+[0.,.15,0.]),hinge,unit(np.cross(b,c)))
        attach(ob,skin,pose,part,section)
        ids=np.flatnonzero((near>=part.start)&(near<part.stop))
        attach(hair,down,down_pose,ids,section[near[ids]-part.start])
        for suffix in (' nail',' fold'):
            nail=bpy.data.objects['HAND_'+hand.DIGITS[i]+suffix]
            rest,surface=loaded(nail)
            attach(nail,rest,surface,slice(None),np.full(len(rest),3.))


def pose_grip(sc, preload=True, closeup=False, size=1.):
    ob=bpy.data.objects.get('HAND_Operator')
    if not ob or not ob.data.shape_keys:return
    wheel=bpy.data.objects['HAND_Correction']
    turn=next(c for c in base.action_curves(wheel.animation_data.action)
               if c.data_path=='rotation_euler' and c.array_index==1)
    f=np.arange(sc.frame_start-3,sc.frame_end+5)
    a=np.array([turn.evaluate(int(i)) for i in f])+GRIP_OFFSET
    cues=(list(zip(f.tolist(),np.sin(a)/.30)),list(zip(f.tolist(),(1-np.cos(a))/.04)))
    me=ob.data
    p=get(me.shape_keys.key_blocks[0])
    q=p.copy()
    first=len(q)-OFF[-1]
    # Roll the metacarpal heads together. The change fades out between
    # them and the original wrist. Each finger can then bend separately.
    fingers=[[bend(np.array(hand.RAYS[i][0])),*ray] for i,ray in enumerate(FINGERS)]
    rays=np.array([*fingers,THUMB],float)
    if closeup:
        # Oppose the two pads around the cylinder. Keep the upper ray
        # straighter and turn the index around from below.
        rays[4,1:]=[(-42.,-30.7,49.),(-21.5,-15.5,44.2),
                    (-7.3,-6.7,37.5),(-1.85,-3.55,33.6)]
        # Carry the knuckles and the free digits together as the
        # index takes the lower half of the grip.
        lower=np.array([-3.75,-.5,-6.6])
        rays[1:4]+=lower
        rays[0,:2]+=lower
        rays[0,1]+=[1.15,-1.25,1.15]
        rays[0,2]+=[.82,-1.50,-2.25]
        rays[0,3:]+=[1.15,-1.55,-.4]
        # 1. Seat index distal pad squarely on the knurl (mean_y ~ -8.8mm, PIP clear of black cap)
        rays[0,1]+=[0.0, 2.2, 0.0]
        rays[0,2]+=[0.0, 4.8, 0.0]
        rays[0,3:]+=[0.0, 5.8, 0.0]
        # 2. Clock thumb & index starting grip +GRIP_OFFSET (+10.9 deg CW) directly in rest pose
        #    so the articulated Armature begins cleanly at f1 with zero pre-warp
        if GRIP_OFFSET != 0.:
            c_g, s_g = np.cos(GRIP_OFFSET), np.sin(GRIP_OFFSET)
            Rg = np.array([[c_g, 0., s_g], [0., 1., 0.], [-s_g, 0., c_g]])
            for j_k, frac_g in ((1, .30), (2, .80), (3, 1.0), (4, 1.0)):
                cg, sg = np.cos(GRIP_OFFSET * frac_g), np.sin(GRIP_OFFSET * frac_g)
                Rgf = np.array([[cg, 0., sg], [0., 1., 0.], [-sg, 0., cg]])
                rays[4, j_k] = Rgf @ rays[4, j_k]
                rays[0, j_k] = Rgf @ rays[0, j_k]
        cup_hand(rays, cascade=True)
    parts=[]
    u=np.arange(first)/hand.QS-hand.WRIST_ROWS
    q[:first]+=(bend(p[:first])-p[:first])*ss((u-10)/28)[:,None]
    if closeup:
        axis=(q[:first]@PALM)[:,1]
        weight=ss((u-1.)/32.)*ss((46.-axis)/26.)
        q[:first]+=weight[:,None]*lower
    for i,k in enumerate(rays):
        part=slice(first+OFF[i],first+OFF[i+1])
        parts.append(part)
        q[part]=reshape(i,k,p[part],skin_section(i,p[part]),opposed=closeup).reshape(-1,3)
    smooth=saddle(q,q[parts[4]].reshape(N,88,3))
    for i in range(4):
        smooth[parts[i]]=np.repeat(.92*ss((.58-S)/.29),WIDTH[i])
    angle=(np.arange(56)/56-.125)*np.pi*2.
    inner=ss((.1-np.cos(angle))/.6)
    zone=ss((S-.48)/.32)*ss((1.73-S)/.31)
    # Only a tightly closed joint needs its inside compressed.
    tight=np.zeros(5)
    for i in (1,2,3):
        a0=unit(rays[i,1]-rays[i,0])
        a1=unit(rays[i,2]-rays[i,1])
        tight[i]=ss((np.degrees(np.arccos(np.clip(a0@a1,-1,1)))-35.)/40.)
        smooth[parts[i]]+=tight[i]*np.outer(zone,inner).ravel()
    # Blend through the palmar webs too.
    smooth[first-4*140:first]=np.maximum(smooth[first-4*140:first],.95)
    relax(me,q,smooth)
    m=np.zeros(len(p))
    for i in (1,2,3):
        m[parts[i]]=smooth[parts[i]]*np.repeat(ss((S-.5)/.3),56)
    m[parts[3]]+=tight[3]*np.outer(bell((S-2)/.24),inner*.76).ravel()
    relax(me,q,m,204)
    # Round off the bony prominence on the outer curve of the DIP.
    m.fill(0.)
    for i in (0,1,2,3):
        m[parts[i]]=.65*np.outer(bell((S-2.)/.41),1.-inner*.9).ravel()
    relax(me,q,m,88)
    # The web between the index and middle flexes into the palm.
    centre=np.array([-43.5,-45.5,10.4])
    if closeup:
        centre+=lower
    relax(me,q,np.exp(-np.square((q-centre)/[7.,8.,6.]).sum(1)),134)
    # Ease the concave edge of the web at the first metacarpal.
    x,v,d=(q@PALM).T
    soft=bell((x+56.)/9.)*bell((v-34.)/6.5)*bell((d-10.)/10.)
    relax(me,q,soft,142)
    x,v,d=(q@PALM).T
    soft=bell((x+55.)/13.)*bell((v-33.7)/7.2)*bell((d-9.)/12.)
    q+=soft[:,None]*(np.array([3.85 if closeup else 8.5,-.5,-.2])@PALM.T)
    x,v,d=(q@PALM).T
    soft=bell((x+40.)/10.)*bell((v-34.)/8.5)*bell((d-7.)/10.)
    relax(me,q,soft,108)
    x,v,d=(q@PALM).T
    soft=bell((x+52.2)/6.)*bell((v-39.4)/5.)*bell((d-12.5)/7.)
    q+=soft[:,None]*(np.array([-.2,-.83,.45])@PALM.T)
    relax(me,q,soft,66)
    # A continuous curve along the MCP row.
    surf=q[parts[4]].reshape(N,88,3)
    v=(surf@PALM)[:,:,1]
    j=np.arange(88)[None,:]
    n=np.cos((j-.6)*np.pi/44)
    h=np.sin((j-.6)*np.pi/44)
    # Shape the metacarpal prominence, slender anatomical proximal waist, and modest IP condyle.
    head=1.05 if closeup else 2.45
    dip_amp=-0.68 if closeup else -1.06
    ip_amp=0.62 if closeup else 1.32
    bulge=(head*bell((S[:,None]-1)/.154)+dip_amp*bell((S[:,None]-1.43)/.26)+ip_amp*bell((S[:,None]-1.98)/.155))*ss((v-39)/22.)
    surf[:]+=np.stack([0*bulge,bulge*(h+.44*n),bulge*(n-.44*h)],axis=2)@PALM.T
    # Dorsal relief at the first knuckle
    x,v,d=(q@PALM).T
    near=ss((d-7.)/11.)
    hill=(bell((x+63.)/11)*bell((v-17.)/9))*near
    q[:]+=hill[:,None]*(np.array([1.,.43,1.95])@PALM.T)
    wrist=hand.WRIST_ROWS*hand.QS
    q[:wrist]=p[:wrist]
    # Reduce the pull of short transverse creases into the web.
    shade=np.empty((len(p),4),'f')
    me.attributes['HAND_Flush'].data.foreach_get('color',shade.ravel())
    color=shade[parts[4]].reshape(N,88,4)
    # The ridge direction changes in the web. Stop transverse
    # wrinkles before they get pulled around the free edge.
    tone=ss((S[:,None]-.63)/.19)*ss((1.38-S[:,None])/.22)*ss((j-46)/12.)*ss((90-j)/9)
    color[:,:,:3]+=.93*tone[:,:,None]*(hand.HUE-color[:,:,:3])
    folds=np.empty((len(p),3),'f')
    me.attributes['HAND_Flexion'].data.foreach_get('vector',folds.ravel())
    flex=folds[parts[4]].reshape(N,88,3)
    flex[:,:,2]*=1-.93*tone
    me.attributes['HAND_Flexion'].data.foreach_set('vector',folds.ravel())
    me.attributes['HAND_Flush'].data.foreach_set('color',shade.ravel())
    # Attenuate rotation towards the ulnar side of the wrist. Carry
    # a constant fraction along each finger, easing in across the webs.
    rigid=ss((q[:,0]+119.)/63.)*ss((q[:,1]+110.)/46.)
    lock=ss((q[:,0]+113.)/81.)*rigid
    weights=(1.,.84,.60,.27,1.) if closeup else (1.,.81,.54,.22,1.)
    for i,part in enumerate(parts):
        a=np.repeat(ss(S/(1.05 if i==4 else .52)),WIDTH[i])
        lock[part]+=a*(weights[i]-lock[part])
        rigid[part]+=a*(1.-rigid[part])
    if closeup:
        import shot_s3_biomech as bio
        round_palm(me,q,parts)
        # Apply S1_Grip scale compensation & HEEL shift cleanly to rest mesh BEFORE rigging
        q=bio.size_compensate(q,size)
        q=bio.seat_knurl_contact_station(q,parts,S,size)
        q=bio.refine_rest_anatomy(ob,q,parts,S,size)
        # Reapply pressure tint strictly at the two loaded distal pads (zero pale blotches on dorsal palm)
        att=me.attributes['HAND_Pressure']
        q_st=q*size
        radius_st=np.hypot(q_st[:,0],q_st[:,2])
        pad_only=np.zeros(len(p),dtype=np.float64)
        for i_p in (0,4):
            pad_only[parts[i_p]]=np.repeat(ss((S-2.05)/0.45),WIDTH[i_p])
        rim=ss((R+4.2-radius_st)/3.4)*ss((q_st[:,1]+17.)/2.2)*ss((16.-q_st[:,1])/3.)
        att.data.foreach_set('value',np.array(2.2*rim*pad_only,'f'))
        _paler(ob)
        me.attributes['HAND_Dermis'].data.foreach_set('vector',q.astype('f').ravel())
        # Set rest coordinates on HAND_Operator
        set_co(me.vertices,q)
        me.update()

        # Map existing hair onto the new rest surface q, then refine hair distribution
        hair=bpy.data.objects['HAND_Forearm down']
        hp=get(hair.data.shape_keys.key_blocks[0])
        e=np.empty((len(hair.data.edges),2),'i')
        hair.data.edges.foreach_get('vertices',e.ravel())
        lo,hi=np.sort(e,axis=1).T
        last=np.zeros(len(hp),int)
        np.maximum.at(last,lo,hi)
        start=np.r_[0,np.flatnonzero(np.maximum.accumulate(last)[:-1]==np.arange(len(hp)-1))+1]
        sizes_h=np.diff(np.r_[start,len(hp)])
        root=(hp[start]+hp[start+1]+hp[start+2])/3.
        me.calc_loop_triangles()
        tri=np.empty((len(me.loop_triangles),3),'i')
        me.loop_triangles.foreach_get('vertices',tri.ravel())
        surface=bvhtree.BVHTree.FromPolygons(p,tri,all_triangles=True)
        facet=np.array([surface.find_nearest(x)[2] for x in root])
        corners=tri[facet]
        def frame(x):
            a,b,c=x[corners].transpose(1,0,2)
            w=unit(b-a)
            normal=unit(np.cross(w,c-a))
            return a,np.stack([w,np.cross(normal,w),normal],axis=1)
        a_f,u_f=frame(p)
        b_f,v_f=frame(q)
        strand=np.repeat(np.arange(len(root)),sizes_h)
        dst=np.einsum('ijk,ilk->ijl',u_f.transpose(0,2,1),v_f.transpose(0,2,1))
        hq=b_f[strand]+np.einsum('ij,ijk->ik',hp-a_f[strand],dst[strand])
        set_co(hair.data.vertices,hq)
        hair.data.update()
        hq_rest=bio.rebuild_hair_distribution(ob,hair,q,size)

        # Reshape all 10 nails & cuticles to exact opposed rest pose + scale compensation
        for i,k in enumerate(rays):
            for fold in (False,True):
                o=bpy.data.objects['HAND_'+hand.DIGITS[i]+(' fold' if fold else ' nail')]
                p0=get(o.data.shape_keys.key_blocks[0])
                q0=plate(i,k,p0,fold,opposed=True)
                q0=bio.size_compensate(q0,size)
                o.data.attributes['HAND_Dermis'].data.foreach_set('vector',q0.astype('f').ravel())
                o.shape_key_clear()
                set_co(o.data.vertices,q0)
                o.data.update()

        bio.refine_watch_strap()
        bio.refine_nails_and_cuticles(size)
        q=bio.seat_nails_cleanly(ob,q,parts,S,size)
        set_co(me.vertices,q)
        me.update()

        # Measure exact rest joint centers AND exact knurl contact centroids from final rest mesh (Station mm)
        j_rows=np.argmin(np.abs(S[:,None]-np.array([0.,1.,2.,3.,4.])),axis=0)
        rest_joints_st=np.zeros((5,5,3),dtype=np.float64)
        contact_pts_st={}
        for i in range(5):
            dv=(q[parts[i]]*size).reshape(N,WIDTH[i],3)
            rest_joints_st[i]=dv[j_rows].mean(1)
            if i in (0,4):
                rr_c=np.hypot(dv[:,:,0],dv[:,:,2])
                cmask=(S[:,None]>2.35)&(rr_c<28.35)&(dv[:,:,1]>-15.2)&(dv[:,:,1]<15.0)
                contact_pts_st[i]=dv[cmask].mean(0) if np.any(cmask) else rest_joints_st[i,3].copy()

        # Solve closed-loop articulated kinematics, build Dual-Quaternion Armature & correctives
        kin=bio.compute_biomech_solution(sc,turn,rest_joints_st,contact_pts_st,size)
        _,grip_triangles,h_tri,h_bary,h_st,h_sz=bio.build_armature_and_bind(sc,ob,hair,q,hq_rest,parts,S,kin,size)
        web_relief(ob,q)
        bio.add_anatomical_correctives(ob,hair,q,hq_rest,parts,S,kin,grip_triangles,h_tri,h_bary,h_st,h_sz,size)
        return

    axis=ss(np.linalg.norm(q-p,axis=1)/.14)
    # Reapply the original moving pressure tint, now at the two loaded pads.
    att=me.attributes['HAND_Pressure']
    v=np.empty(len(p),'f')
    att.data.foreach_get('value',v)
    radius=np.hypot(q[:,0],q[:,2])
    rim=ss((R+4.6-radius)/3.8)*ss((q[:,1]+19.)/2.)*ss((18.-q[:,1])/3.)
    att.data.foreach_set('value',np.array(v*1.3+2.1*rim*lock,'f'))
    _paler(ob)
    me.attributes['HAND_Dermis'].data.foreach_set('vector',q.astype('f').ravel())
    # On the original gather beat the free fingers curl a few more
    # degrees. Rotate about each knuckle so length is maintained, and
    # carry the same motion through to the cuticles and the fine hair.
    def gather(i,q):
        if i in (0,4):
            return np.zeros_like(q)
        a,b,c=rays[i,:3]
        hinge=unit(np.cross(b-a,c-b))
        angle=(.034,.054,.065)[i-1]
        r=q-a
        return np.cross(hinge,r)*np.sin(angle)+(np.outer(r@hinge,hinge)-r)*(1-np.cos(angle))
    flex=np.zeros_like(q)
    for i in (1,2,3):
        flex[parts[i]]=gather(i,q[parts[i]])*np.repeat(ss(S/.42),WIDTH[i])[:,None]
    animate(ob,p,q,lock,rigid,flex,cues,preload,size)

    # Match the fine down to the underlying skin.
    hair=bpy.data.objects['HAND_Forearm down']
    hp=get(hair.data.shape_keys.key_blocks[0])
    # Carry each fine strand by its follicle and by the normal of the
    # triangle it grows from. Adjacent hairs may turn independently.
    e=np.empty((len(hair.data.edges),2),'i')
    hair.data.edges.foreach_get('vertices',e.ravel())
    lo,hi=np.sort(e,axis=1).T
    last=np.zeros(len(hp),int)
    np.maximum.at(last,lo,hi)
    start=np.r_[0,np.flatnonzero(np.maximum.accumulate(last)[:-1]==np.arange(len(hp)-1))+1]
    sizes=np.diff(np.r_[start,len(hp)])
    root=(hp[start]+hp[start+1]+hp[start+2])/3.
    me.calc_loop_triangles()
    tri=np.empty((len(me.loop_triangles),3),'i')
    me.loop_triangles.foreach_get('vertices',tri.ravel())
    surface=bvhtree.BVHTree.FromPolygons(p,tri,all_triangles=True)
    facet=np.array([surface.find_nearest(x)[2] for x in root])
    corners=tri[facet]
    def frame(x):
        a,b,c=x[corners].transpose(1,0,2)
        w=unit(b-a)
        normal=unit(np.cross(w,c-a))
        return a,np.stack([w,np.cross(normal,w),normal],axis=1)
    a,u=frame(p)
    b,v=frame(q)
    strand=np.repeat(np.arange(len(root)),sizes)
    dst=np.einsum('ijk,ilk->ijl',u.transpose(0,2,1),v.transpose(0,2,1))
    hq=b[strand]+np.einsum('ij,ijk->ik',hp-a[strand],dst[strand])
    near=corners[strand,0]
    hq[axis[near]==0]=hp[axis[near]==0]
    animate(hair,hp,hq,lock[near],rigid[near],flex[near],cues,preload,size)
    for i,k in enumerate(rays):
        for fold in (False,True):
            o=bpy.data.objects['HAND_'+hand.DIGITS[i]+(' fold' if fold else ' nail')]
            p0=get(o.data.shape_keys.key_blocks[0])
            q0=plate(i,k,p0,fold)
            o.data.attributes['HAND_Dermis'].data.foreach_set('vector',q0.astype('f').ravel())
            full=np.ones(len(p0))
            animate(o,p0,q0,full*weights[i],full,gather(i,q0),cues,preload,size)
    if closeup:
        # Compression bows the two proximal chains in opposition. Fade out
        # the flex before the last joint so neither contact footprint slides.
        squeeze=np.zeros_like(q)
        for i,centre,vector in ((0,1.02,(-1.45,-1.80,.45)),(4,1.86,(.31,-.23,1.48))):
            w=bell((S-centre)/.57)*ss((S-.46)/.55)*ss((2.5-S)/.56)
            squeeze[parts[i]]=np.repeat(w,WIDTH[i])[:,None]*vector
        web_motion+=squeeze
        press=me.shape_keys.key_blocks['Press']
        set_co(press.data,get(press)+web_motion)
        hair_press=hair.data.shape_keys.key_blocks.get('Press')
        if hair_press:
            set_co(hair_press.data,get(hair_press)+web_motion[near])
        # The thumb base passes through neutral as the pads move back.
        phase=np.array([.30*v for t,v in cues[0]])/np.sin(abs(hand.TURN))
        for target,delta in ((ob,follow),(hair,follow[near])):
            key=target.shape_key_add(name='Thumb base follow',from_mix=False)
            key.slider_min=-1.
            set_co(key.data,get(target.data.shape_keys.key_blocks[0])+delta)
            for t,u in zip(f,phase):
                key.value=float(u)
                key.keyframe_insert('value',frame=int(t))
        release_fingers(ob,hair,parts,near)
        web_relief(ob,q)
