"""Rebounding water at the two liner edges seen by the northwest socket.
Native mesh poses store the thin skins. The finer fragments use the same
gravity and drag integration as the nozzles.
"""
import numpy as np
import bpy
import sim
import base as b
from region_spray_water import UP, Z, LIP, G, T, smooth, side, animate_water

# outward vector, signed distance parallel to the rim, half-width, onset
# after T+2, run to the thin film, drift and crest height above the steel
SPILLS=(
    ((0,1,0),1.75,.56,.149,1.54,-.17,.134),
    ((0,1,0),2.49,.311,.208,.85,.14,.073),
    ((0,1,0),3.44,.79,.132,1.87,.26,.164),
    ((0,1,0),4.85,.50,.174,1.27,.37,.078),
    ((0,1,0),5.86,.69,.213,1.15,.06,.099),
    ((-1,0,0),-6.19,.42,.24,1.08,-.23,.119),
    ((-1,0,0),-5.23,.63,.182,1.64,-.14,.072),
    ((-1,0,0),-3.97,.77,.153,1.38,-.37,.181),
    ((-1,0,0),-2.96,.36,.161,.93,-.31,.117),
)

def closed_skin(count,rows,cols):
    """Twin grids connected all the way round the ragged edge.
    First layer goes towards the light, then the opposite winding."""
    q=rows*cols
    faces=[]
    for k in range(count):
        a=2*k*q
        for i in range(rows-1):
            for j in range(cols-1):
                h=a+i*cols+j
                faces.append((h,h+cols,h+cols+1,h+1))
                h+=q
                faces.append((h,h+1,h+1+cols,h+cols))
        border=[a+i*cols for i in range(rows)]
        border.extend(a+(rows-1)*cols+j for j in range(1,cols))
        border.extend(a+i*cols+cols-1 for i in reversed(range(rows-1)))
        border.extend(a+j for j in reversed(range(1,cols-1)))
        for h,j in zip(border,border[1:]+border[:1]):
            faces.append((j,h,h+q,j+q))
    return faces

def field(data,t):
    """Linear interpolation of correlated disturbances stored at the lip."""
    n=np.arange(len(data))[:,None,None]
    i=t.astype(np.int32)
    a=np.arange(data.shape[2])[None,None,:]
    return data[n,i,a]+(data[n,i+1,a]-data[n,i,a])*(t-i)

def streaks(rng,count,cols,span):
    # Shear couples adjacent lanes. A fresh front reaches the lip in
    # patches so neighbouring tongues do not detach at once.
    u=rng.normal(size=(count,160,cols+span-1))
    return sum(u[...,j:j+cols] for j in range(span))/np.sqrt(span)

def film():
    """Very thin, aerated film with a broken grazing reflection. Use the
    transmitted direction of a parallel film, skipping internal refractions.
    At glancing angles the floodlight in the well appears in its wrinkles.
    """
    m=bpy.data.materials.new('SPRAY_S1_Spindrift')
    m.use_nodes=True
    nt=m.node_tree
    nt.nodes.clear()
    N,L=nt.nodes.new,nt.links.new
    geo=N('ShaderNodeNewGeometry')
    noise=N('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=17.
    noise.inputs['Detail'].default_value=3.6
    noise.inputs['Roughness'].default_value=.69
    pos=geo.outputs['Position']
    direction=sim._vm(nt,'NORMALIZE',sim._vm(nt,'MULTIPLY',pos,(1.,1.,0.)))
    delta=N('ShaderNodeValue').outputs[0]
    for frame in (1,b.N+1):
        delta.default_value=-2.25*(b.time_at(frame)-T)
        delta.keyframe_insert('default_value',frame=frame)
    moving=sim._vm(nt,'ADD',pos,sim._vm(nt,'SCALE',direction,scale=delta))
    L(moving,noise.inputs['Vector'])
    normal=N('ShaderNodeBump')
    normal.inputs['Distance'].default_value=.022
    normal.inputs['Strength'].default_value=.68
    L(noise.outputs['Fac'],normal.inputs['Height'])
    clear=N('ShaderNodeBsdfTransparent')
    skim=N('ShaderNodeBsdfAnisotropic')
    L(normal.outputs[0],skim.inputs['Normal'])
    skim.inputs['Roughness'].default_value=.113
    bubbles=N('ShaderNodeBsdfTranslucent')
    L(normal.outputs[0],bubbles.inputs['Normal'])
    bubbles.inputs[0].default_value=(.91,.95,.98,1.)
    f=N('ShaderNodeFresnel')
    f.inputs['IOR'].default_value=1.333
    L(normal.outputs[0],f.inputs['Normal'])
    def mix(a,c,w):
        n=N('ShaderNodeMixShader')
        L(w,n.inputs[0])
        L(a,n.inputs[1])
        L(c,n.inputs[2])
        return n.outputs[0]
    air=sim._m(nt,'MULTIPLY_ADD',noise.outputs[0],1.51,-.68,clamp=True)
    glint=sim._m(nt,'MULTIPLY',f.outputs[0],.76)
    result=mix(mix(clear.outputs[0],bubbles.outputs[0],air),skim.outputs[0],glint)
    # The two faces approximate a single interface. Shadow rays through
    # the water still see the air caught in it.
    rear=sim._m(nt,'MULTIPLY',geo.outputs['Backfacing'],.90)
    L(mix(result,clear.outputs[0],rear),N('ShaderNodeOutputMaterial').inputs['Surface'])
    return m

def sheet(col,mat,rng):
    rows,cols=14,19
    count=len(SPILLS)
    vec,*vals=zip(*SPILLS)
    d=np.array(vec,dtype=float)[:,None,None,:]
    along=np.stack([-d[...,1],d[...,0],d[...,2]],axis=-1)
    y,width,on,run,slew,lift=(np.array(x)[:,None,None] for x in vals)
    # Extra samples over the 150 mm steel cap and its narrow upstand.
    u=np.array([0.,.055,.11,.148,.18,.228,.27,.32,.41,.52,.66,.79,.91,1.])[None,:,None]
    v=np.linspace(-1.,1.,cols)[None,None,:]
    f=streaks(rng,count,cols,5)
    g=streaks(rng,count,cols,2)
    h=streaks(rng,count,cols,1)
    onset=on+rng.normal(0.,.013,(count,1,cols))
    velocity=rng.uniform(5.4,10.8,(count,1,1))
    crease=rng.uniform(-.14,.14,(count,1,1))
    def coords(t):
        age=np.maximum(0.,t-onset)
        speed=velocity*(.58+.42*smooth(age/.24))
        front=speed*age
        growth=smooth(age/.071)
        # Travelling fingers run faster along the cold lanes. Stretch and
        # contract the outer strip while the water hugs the liner itself.
        turn=field(f,(t+.62)*14.+0.*width)
        end=run*np.clip(1.+.21*turn-.19*v*v,.50,1.39)
        span=np.minimum(end,front)
        x=-.162+np.where(u<.32,u/.32*.49,.49+(u-.32)/.68*(end-.49))*span/end
        issued=t-(x+.162)/speed
        tide=field(g,(issued+.72)*21.)
        cross=field(f,(issued+.72)*17.)
        small=field(h,(issued+.72)*47.)
        r=smooth((x+.16)/.51)
        # Start inside the liner, fly over the raised steel, land on the
        # lower cover and flatten into a running glaze. Break the toe up.
        rim=np.interp(x,[-.162,-.092,-.042,.014,.143,.187,.26,.336,.425,.52],
                          [-.055,.055,.112,.123,.111,.084,.061,.045,.019,.012])
        crest=np.clip(.38+.35*cross+.23*tide+.29*small,.018,1.81)
        curl=np.exp(-((x-.097-.173*r*crease)/.134)**2)
        toe=.014*(.61+np.clip(tide*.4+small*.23,-.57,1.61))*r
        raised=lift*crest*curl*growth+toe
        height=rim+raised-.012*r*smooth((x-.33)/.23)-.024*smooth((u-.64)/.34)
        thickness=np.clip(.012+curl*.012+.006*small,.004,.035)
        low=height-thickness*(1.-.76*u**4)
        low=np.minimum(low,np.where(x>.39,-.003,low))
        # Drift and tear along the changing wake instead of a planar edge.
        bend=slew*x*r+.016*cross+.009*small+crease*r*tide*.21
        w=width
        lateral=y+w*v*(.85+.35*r)+growth*bend
        coords=(d*(x+LIP)[...,None]+along*lateral[...,None]+UP*Z)
        htop=UP*(-.055+(height+.055)*growth)[...,None]
        base=UP*(-.055+(low+.055)*growth)[...,None]
        return np.stack([coords+htop,coords+base],axis=1).reshape(-1,3)
    return animate_water(col,'SPRAY_S1_Return',mat,coords,closed_skin(count,rows,cols))

def off_crest(rng):
    """Atomisation of the spray blown out of the hole over the cap.
    A chain of pressure pulses tears a thin lobe off the sheet. Drops
    leaving together shear apart in flight, the finest carried farthest.
    """
    U,N=rng.uniform,rng.normal
    batches=[]
    for axis,centre,width,onset,run,slide,lift in SPILLS:
        axis=np.array(axis,dtype=float)
        across=side(axis)
        # Each violent splash is a bundle of small jets, each jet throws
        # a handful of drops. No repeating fan angle or steady emission rate.
        count=round((.38+width)*385)
        unbound=21
        group=rng.integers(0,count,count*unbound)
        n=len(group)
        def group_value(v):
            return v[group]
        strip=U(-1.,1.,count)
        birth=U(onset+.007,1.016,count)
        pulse=streaks(rng,1,1,2)[0,:29,0]
        field=np.interp(birth,np.linspace(0.,1.04,len(pulse)),pulse)
        drive=np.clip(.93+.26*field+.19*strip,.44,1.66)
        # Pressure drives a growing share over the curb as the bells rise.
        gain=.51+.49*smooth((birth-onset)/.237)
        speed=U(6.,14.3,count)*drive*gain
        slope=N(slide,.144,count)
        up=U(.06,.49,count)*(.56+lift*3.26)
        strong=U(0.,1.,count)<.16
        up[strong]+=U(.23,.53,strong.sum())
        up[~strong]*=.89
        lag=N(0.,.0074,n)
        emit=np.maximum(onset,group_value(birth)+lag)
        y=centre+width*(group_value(strip)+N(.0,.04,n))
        # The leading edge is wet first. Drop separation proceeds out
        # along the stream once the water overtops the flange.
        x=U(.017,.164,n)+np.minimum(np.maximum(lag*4.,0.),.074)
        z=Z+.124+lift*group_value(gain)*U(.12,1.,n)
        loc=axis*(LIP+x)[:,None]+across*y[:,None]+UP*z[:,None]
        d=group_value(speed)*U(.76,1.13,n)
        w=group_value(slope)+N(0,.073,n)
        h=group_value(up)+N(0,.095,n)
        vel=axis*d[:,None]+across*(w*d)[:,None]+UP*(h*d)[:,None]
        size=U(0.,1.,n)**2.97
        radius=(.0014+.00618*size)*group_value(U(.62,1.45,count))
        stretch=U(1.02,4.3,n)
        # Outflow accelerates the finest spray; heavier clots fall out
        # quickly. Prevent the leading sheet turning into a uniform wall.
        k=(1.-.72*size)*U(4.2,9.9,n)
        wind=(axis*U(12.,26.,(n,1))+np.array(b.WIND)
              +across*(w*13.)[:,None]+UP*(U(-1.,3.,n)-G/k)[:,None])
        life=U(.073,.196,n)
        batches.append((loc,vel-wind,wind,emit,k,life,radius,stretch))
    return batches

def contacts(col,mat,landings,rng):
    """Concave skirts of the six splashes as they throw off separate
    prongs. The lower parts are swept out with the advancing water film.
    """
    U,N=rng.uniform,rng.normal
    xy,t0=zip(*landings)
    count=len(xy)
    rows,cols=6,22
    origin=np.array(xy)[:,None,None,:].copy()
    origin[...,2]=Z-.002
    wind=origin.copy()
    wind[...,2]=0.
    wind/=np.linalg.norm(wind,axis=-1,keepdims=True)
    w=np.linspace(0.,1.,cols)[None,None,:]
    u=np.array([0.,.13,.35,.66,.87,1.])[None,:,None]
    phi=U(0.,6.28,(count,1,1))+U(4.54,6.18,(count,1,1))*w
    directions=np.stack([np.cos(phi),np.sin(phi),np.zeros_like(phi)],axis=-1)
    start=np.array(t0)[:,None,None]-.016
    rate=U(.94,1.64,(count,1,1))
    duration=U(.117,.209,(count,1,1))
    arc=U(.22,.41,(count,1,1))
    jets=U(.014,1.,(count,1,cols))**2.4
    ridge=U(.72,1.16,(count,1,cols))
    def shape(t):
        age=np.clip((t-start)/duration,0,1)
        lift=4.*age*(1.-age)
        flare=smooth(age/.18)*(1.-smooth((age-.69)/.31))
        h=(arc*lift*(.27+jets*.80)-.012)*u
        rad=rate*(.047+.113*age**.65+(.072*u*u+.06*jets*u)*lift)*ridge
        center=origin+wind*((age*duration)*(.67+1.19*u))[:,:,:,None]
        skin=center+directions*rad[...,None]+UP*h[...,None]
        thickness=.012*(1.-.64*u)*flare
        outside=skin+directions*thickness[...,None]
        inside=skin-directions*thickness[...,None]
        # Winding: up, then tangent is inward.
        return np.stack([inside,outside],axis=1).reshape(-1,3)
    animate_water(col,'SPRAY_S1_Crowns',mat,shape,closed_skin(count,rows,cols))
    ripples(col,mat,landings,rng)

def ripples(col,mat,landings,rng):
    """Travelling segments of capillary ridges, some under the main sheet.
    Height fades as the ring stretches and drifts away from the impact."""
    U,N=rng.uniform,rng.normal
    count=36
    samples=16
    faces=[]
    for k in range(count):
        start=k*samples*4
        for i in range(samples-1):
            for j in range(4):
                a=start+i*4+j
                p=start+i*4+(j+1)%4
                faces.append((a,a+4,p+4,p))
        faces.extend([tuple(range(start,start+4)),
                      tuple(reversed(range(start+samples*4-4,start+samples*4)))])
    pts=np.array([v for v,t in landings])
    trigger=np.array([t for v,t in landings])
    order=np.arange(count)%len(landings)
    start=trigger[order]
    p=pts[order].copy()
    start[6:12]+=.052
    # Smaller offshoots hit the lee of both machinery bases and return
    # across the low swale on the northwest corner.
    p[12:,:2]+=N(0.,.362,(count-12,2))
    # Centres that disperse inland of the cap stay on steel as the
    # first crest goes past, even with a drift toward the liner.
    edge=np.argmax(np.abs(p[:,:2]),axis=1)
    p[np.arange(count),edge]=np.where(edge==0,-1.,1.)*np.maximum(
        np.abs(p[np.arange(count),edge]),LIP+.42)
    start[12:]=U(.183,.896,count-12)
    p[:,2]=0
    outward=p/np.linalg.norm(p,axis=1)[:,None]
    p[:,2]=Z-.005
    def var(lo,hi):return U(lo,hi,(count,1,1))
    phase=np.linspace(0.,1.,samples)[None,:,None]
    angle=var(0.,6.28)+var(2.86,6.12)*phase
    d=np.stack([np.cos(angle),np.sin(angle),np.zeros_like(angle)],axis=-1)
    scale=var(.73,1.32)
    d[...,1]*=scale
    speed=var(.54,1.25)
    duration=var(.19,.306)
    roll=var(.47,1.46)
    lead=var(.02,.082)
    jitter=N(1.,.038,(count,samples,1))
    radial=np.array([.018,0.,-.018,0.])
    z=np.array([0.,.021,0.,-.009])
    cap=var(.54,1.19)*N(1.,.147,(count,samples,1))
    edge=smooth(phase/.23)*smooth((1.-phase)/.23)
    def coords(t):
        age=np.clip((t-start[:,None,None])/duration,0.,1.)
        height=smooth(age/.155)*smooth((1.-age)/.58)*cap*edge
        radius=(lead+speed*age*duration)*jitter+radial*height
        center=p+outward*(roll*age*duration)[:,0,:]
        v=center[:,None,None]+d*radius[...,None]+UP*(height*z)[...,None]
        return v.reshape(-1,3)
    animate_water(col,'SPRAY_S1_Ripples',mat,coords,faces)

def cabinet(col,mat,hits,face,normal,tangent,rng):
    """Fast water fans along the cabinet before flying off the edges of
    the sloping cover. Follow the centre of pressure of the actual strikes,
    averaged over the last 50 ms, including the time to reach the mast.
    """
    p,_,_,birth,_,_,r,_=hits
    rank=np.argsort(birth)
    birth=birth[rank]
    p=p[rank]
    weight=r[rank]**2
    up=np.cross(normal,tangent)
    rows,cols=10,16
    # Five separate lobes, split by the grille and the projecting cap.
    bounds=[(-.16,.79,.45),(.83,1.56,.28),(1.76,3.05,.39),
            (3.18,4.28,.32),(4.45,5.99,.54)]
    count=len(bounds)
    low,high,span=np.asarray(bounds).T[:,:,None,None]
    v=np.linspace(0.,1.,cols)[None,None,:]
    u=np.linspace(0.,1.,rows)[None,:,None]
    az=low+(high-low)*v
    shear=streaks(rng,count,cols,4)
    finger=streaks(rng,count,cols,1)
    tilt=streaks(rng,count,cols,2)
    def shape(t):
        a,c=birth.searchsorted([t-.052,t])
        if c>a:
            focus=np.average(p[a:c],axis=0,weights=weight[a:c])
        else:
            focus=face-.27*up
        f=smooth((c-a)/1120.)
        dist=u*span
        delay=dist/6.1
        q=field(shear,(t+.31-delay)*24.)
        z=field(finger,(t+.34-delay)*33.)
        roll=field(tilt,(t+.34-delay)*24.)
        theta=az+.058*q*u
        radius=(.05+dist*np.clip(.91+.22*q+.135*z,.36,1.5))*f
        airgap=radius*(.26+.31*u+.15*q+.16*z)
        rise=radius*np.sin(theta)-.078*u*u*f
        spread=radius*np.cos(theta)
        sheet=(focus+tangent*spread[...,None]+up*rise[...,None]
               +normal*(airgap-.047)[...,None])
        thick=(.017-.013*u)*np.clip(1.+.29*roll,.13,1.5)*f
        thickness=normal*thick[...,None]
        return np.stack([sheet+thickness,sheet-thickness],axis=1).reshape(-1,3)
    animate_water(col,'SPRAY_S1_Cabinet',mat,shape,closed_skin(count,rows,cols))
