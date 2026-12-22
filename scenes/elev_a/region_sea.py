"""Pacific at first light. One continuous adaptive mesh, an open well and
a curved far field. All units SI, bearings TO. No render-time Python.

grid and waves build the surface. fields locates wind shadows and foam.
slope_maps computes short waves in memory and packs the quadratures.
water uses those fields and never changes the world or adds lights.
Tune the four reflection colours and the roughness floor here first."""
import bpy
import math
import numpy as np
import base as B

SEED = 120393
RIPPLE_SEED = SEED + 83
BASIN_SKIN = (.092,.132,.182,1.)
OFFSHORE_SKIN = (.128,.193,.266,1.)
EAST_SKIN = (.57,.55,.49,1.)
TIP_SKIN = (.78,.80,.84,1.)
ROUGHNESS_FLOOR = .041
BASIN_BODY = (.005,.018,.028,1.)
PACIFIC_BODY = (.006,.026,.060,1.)
FOAM_BODY = (.65,.72,.75,1.)
FAR_FADE = (2200.,12100.)
N_DIRECTIONS = 11
MAP_SIZE = 512
# extent, dominant wavelength, TO, spread, RMS slope (m/m)
CHOP = ((221.,11.7,B.TRAINS[0][1],21.,.064),
        (118.,4.13,B.WIND_AZ,27.,.066),
        (76.,2.81,B.WIND_AZ+52,31.,.058),
        (134.,6.76,B.TRAINS[0][1]-180,18.,.055),
        (41.,1.08,B.WIND_AZ,38.,.062))
# (train, period or peak, fraction of variance, half spread in degrees)
SPECTRUM = ((0,None,.660,29.),(1,None,.82,14.),(1,10.2,.18,19.),
            (0,4.53,.210,35.),(0,3.14,.094,46.),(0,2.28,.036,54.))
EARTH_R = 6378000.
SKIRT_R = 49750.
WELL = 14.
# Allocate longitudes per arc and radial stations per reach independently.
ARCS = ((0,45,44),(45,90,62),(90,135,34),(135,200,40),
        (200,225,60),(225,255,170),(255,280,55),(280,360,55))
RADII = ((14,370,85),(370,528,62),(528,585,34),(585,677,108),
         (677,775,55),(775,1050,45),(1050,1580,27))
FAR_STEPS = 38
# (sector, radius, tangent offset, discharge bearing, size, intensity)
BOILS = ((226,500,36,284,22,.98),(260,420,-36,151,22,.82),
         (40,420,-36,196,29,.61),(80,420,36,231,21,.45),
         (100,420,-36,279,26,.72),(20,420,36,169,17,1.04))
# metre offsets in the lee of the central float and the western heads
LEES = ((-162,23,108,49),(-410,-199,78,29))
GUSTS = ((239,623,94,26),(246,622,58,16),(28,751,190,58),(74,836,135,50),
         (316,185,108,32),(246,410,67,18),(188,182,118,21),
         (342,277,86,28),(227,382,72,16),(254,231,53,18),(17,124,84,26))
SLICKS = ((-262,-112,113,8),(31,-194,132,10),(177,147,106,6),
          (-51,144,146,12),(-437,-222,76,5),
          (-144,48,45,3.5),(-144,-9,41,4),(-150,-55,57,3.6))
EDDIES = ((241,505,12),(234,502,11),(245,619,10),(231,608,12),(81,379,18),
          (250,467,10),(238,468,9))
BREAKS = ((232,614),(237,624),(244,618),(247,631),(240,613))
GAPS = ((233,623),(242,629),(246,629))
WAKE_SCARS = ((-368,-162,64,6,105),(-299,-221,65,5,84))
COLLARS = (234.8,244.1,230.2)

def smooth(a,b,x):
    u = np.clip((x-a)/(b-a),0,1)
    return u*u*(3-2*u)

def grid():
    """Concentric quads with a rectangular hole. Smooth the changes of
    pitch so the shorter swells don't terminate along straight rays."""
    n=sum(n for _,_,n in ARCS)
    a0=np.concatenate([np.linspace(a,b,k,endpoint=False) for a,b,k in ARCS])
    r0=np.concatenate([np.linspace(a,b,k,endpoint=False) for a,b,k in RADII])
    # Cosine filters smooth vertex density at sector transitions.
    h=np.hanning(29)
    a=np.convolve(np.r_[a0[-14:]-360,a0,a0[:14]+360],h/h.sum(),mode='valid')
    # Include all four dry well corners.
    ii=np.argmin(np.abs(a[:,None]-np.array([45.,135.,225.,315.])),axis=0)
    a+=np.interp(np.arange(n),np.r_[0,ii,n],np.r_[0,[45.,135.,225.,315.]-a[ii],0])
    a=np.deg2rad(a)
    h=np.hanning(21)
    r0[10:-10]=np.convolve(r0,h/h.sum(),mode='valid')
    r=np.r_[r0,np.geomspace(RADII[-1][1],SKIRT_R,FAR_STEPS+1)][:,None]
    dx,dy=np.sin(a),np.cos(a)
    rho=r + WELL*(1/np.maximum(abs(dx),abs(dy))-1)*smooth(50,WELL,r)
    x,y=(rho*dx).ravel(),(rho*dy).ravel()
    # Tangent plane through the moorings keeps sea datum in port.
    z=B.SEA_Z - np.maximum(0,np.hypot(x,y)-B.WALL_R)**2/(2*EARTH_R)
    points=np.column_stack([x,y,z])
    ids=np.arange(len(x),dtype=np.int32).reshape(-1,n)
    nxt=np.roll(ids,-1,axis=1)
    faces=np.stack((ids[:-1],nxt[:-1],nxt[1:],ids[1:]),axis=-1).reshape(-1,4)
    return points,faces

def cells(points):
    """Area for variance normalization and sampling pitch for antialiasing."""
    x,y,z=points.T
    r=np.hypot(x,y)
    count=sum(n for _,_,n in ARCS)
    a=np.unwrap(np.arctan2(x[:count],y[:count]))
    da=np.diff(np.r_[a[-1]-math.tau,a,a[0]+math.tau])
    dr=np.gradient(r[::count])
    delta_r=np.repeat(dr,count)
    delta_a=r*np.tile(.5*(da[1:]+da[:-1]),len(dr))
    area=delta_r*delta_a
    port_area=area.copy()
    area[(r<B.OUTER_R+6)|(r>B.OUTER_R+220)]=0.
    area/=area.sum()
    spacing=np.hypot(delta_r,delta_a)
    return area,spacing,port_area

def surface(col,points,faces):
    mesh = bpy.data.meshes.new('SEA_Offshore and harbour')
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set('co',np.float32(points).ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set('vertex_index',faces.ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set('loop_start',np.arange(0,faces.size,4,dtype=np.int32))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    mesh.update(calc_edges=True)
    ob = bpy.data.objects.new('SEA_Pacific',mesh)
    col.objects.link(ob)
    return ob

def exposure(x,y):
    r = np.hypot(x,y)
    approach = smooth(130.,68.,np.abs(y-.08*x))*smooth(-300,-570,x)
    outside = smooth(B.WALL_R-29,B.WALL_R+9,r)
    outside += (1-outside)*.68*approach
    shelter = B.BERTH_HS/B.OUTSIDE_HS
    wash = 1-smooth(24,54,np.hypot(x-B.TUG[0]+20,y-B.TUG[1]))
    amp = (shelter + (1-shelter)*outside)*(1-.58*wash)
    return outside,amp*smooth(2050,1000,r)

def attribute(mesh,name,data):
    field = mesh.attributes.new('SEA_'+name,'FLOAT','POINT')
    field.data.foreach_set('value',np.asarray(data,dtype=np.float32).ravel())

def shear_xy(x,y,cx,cy,az):
    dx,dy=B.bearing(az)
    p,q=x-cx,y-cy
    return p*dx+q*dy,p*dy-q*dx

def old_tracks(x,y):
    """Surface film in the remains of two long turns, with a broken,
    rougher rim on either side of the smoothed centre."""
    film=np.zeros_like(x)
    scum=np.zeros_like(x)
    for i,(cx,cy,length,width,heading) in enumerate(WAKE_SCARS):
        p,q=shear_xy(x,y,cx,cy,heading)
        q+=(.0018*p**2+.82*np.sin(.14*p+i))
        envelope=np.exp(-(p/length)**2)*(.12+.88*np.cos(p*.059+i)**2)
        film+=envelope*np.exp(-(q/width)**2)
        # One wake edge outlives the other. Leave open water between
        # the short, irregular fragments of the two swept curves.
        scum+=envelope*(np.exp(-((q-1.44*width)/(width*.51))**2)
                      +.41*np.exp(-((q+1.68*width)/(width*.68))**2))
    return film,scum

def outfalls(x,y,current):
    """Six thruster plumes. A dense root at a support and air entrained
    along a curved, widening jet. Leave the central fairway clear."""
    foam=np.zeros_like(x)
    agitation=np.zeros_like(x)
    for i,(az,r,t,heading,size,load) in enumerate(BOILS):
        cx,cy,_=B.polar(az,r,0,t)
        u,v=shear_xy(x,y,cx,cy,heading)
        dx,dy=B.bearing(heading)
        v+=.008*u*u*(-1)**i
        width=5.1+.26*np.clip(u,0,40)
        core=np.exp(-((u-.66*size)/size)**2)
        flow=core*np.exp(-(v/width)**2)*smooth(-6,7,u)
        margin=core*np.exp(-((abs(v)-width)/(.45*width))**2)*smooth(-3,14,u)
        agitation+=load*(.79*flow+.48*margin)
        foam+=load*(flow+.55*margin)
        current[:,0]+=dx*flow*1.54
        current[:,1]+=dy*flow*1.54
    return foam,agitation

def vortices(x,y,current):
    """Tidal return, elongated off axis. The upstream edge gathers lace."""
    film=np.zeros_like(x)
    foam=np.zeros_like(x)
    for i,(a,r,w) in enumerate(EDDIES):
        cx,cy=B.bearing(a,r)
        u,v=shear_xy(x,y,cx,cy,a+61)
        q=np.hypot(u/w,v/(.63*w))
        core=np.exp(-q*q)
        rim=np.exp(-((q-.85)/.33)**2)*smooth(-.8,.9,v/w)
        film+=core
        foam+=rim+.18*core
        current[:,0]-=core*(y-cy)/w*1.34*(-1)**i
        current[:,1]+=core*(x-cx)/w*1.34*(-1)**i
    return foam,film

def vector_attr(mesh,name,data):
    field=mesh.attributes.new('SEA_'+name,'FLOAT_VECTOR','POINT')
    field.data.foreach_set('vector',np.float32(data).ravel())

def hardware(mesh,x,y,current):
    """Distance to rolling steel and normals to scatter short waves.
    Store in metres so the material can form a fine collar on coarse cells."""
    r=np.hypot(x,y)
    d=np.full_like(x,44.)
    nx,ny=np.zeros_like(x),np.zeros_like(y)
    def nearest(index,u,v,dist):
        mask=dist<d[index]
        sel=index[mask]
        d[sel]=dist[mask]
        length=np.maximum(np.hypot(u[mask],v[mask]),.01)
        nx[sel],ny[sel]=u[mask]/length,v[mask]/length

    # The two 16 m columns at each end of both submerged pontoons.
    outer=np.flatnonzero(abs(r-B.RING_R)<72)
    for a in B.RING_AZ:
        ax,ay=B.bearing(a)
        u,v=shear_xy(x[outer],y[outer],0,0,a)
        u-=B.RING_R
        u-=np.sign(u)*40
        v-=np.sign(v)*36
        nearest(outer,u*ax+v*ay,u*ay-v*ax,np.hypot(u,v)-8.)

    # PORT's terminal rests on eight columns with open water between.
    inner=np.flatnonzero(r<139.)
    for a in (-80.,-34.,34.,80.):
        for b in (-50.,50.):
            u,v=x[inner]-a,y[inner]-b
            nearest(inner,u,v,np.hypot(u,v)-8.85)

    # More drag at the weather edge of the anchored picks. Keep
    # ripples small around a float, relative to an eight metre spar.
    from region_sea_floaters import STATIONS
    for kind,a,b,size,*_ in STATIONS:
        if kind not in ('Can','Cone','Pick-up'):
            continue
        u,v=x-a,y-b
        radius=np.hypot(u,v)
        ix=np.flatnonzero(radius<12)
        dist=2.35*(radius[ix]-size)
        nearest(ix,u[ix],v[ix],dist)
        current[ix,0]-=.18*np.exp(-((radius[ix]-size)/2.)**2)

    # The southwest bridge runs along 333 degrees. The four raking
    # tubes on each shoe are 5.5 by 9.16 apart where they enter water.
    # Preserve local XY and fold by quadrant AFTER interpolation.
    legs=np.zeros((len(r),3))
    legs[:,2]=50.
    p=np.asarray(B.polar(226,B.RING_R,0,B.HULL_SIZE[0]/2)[:2])
    q=np.asarray(B.polar(260,B.RING_R,0,-B.HULL_SIZE[0]/2)[:2])
    count=max(4,round(np.linalg.norm(q-p)/12)*2)
    for frac in (.25,.78):
        cx,cy=p+(q-p)*round(frac*count)/count
        u,v=shear_xy(x,y,cx,cy,333)
        ix=np.flatnonzero(np.hypot(u,v)<28.)
        legs[ix,0]=u[ix]
        legs[ix,1]=v[ix]
        legs[ix,2]=0
        # The long-wave return sees the entire shoe as one obstacle.
        nearest(ix,x[ix]-cx,y[ix]-cy,np.hypot(u[ix],v[ix])-4.3)
        whirl=np.exp(-((u[ix]+3.4)/6)**2-(v[ix]/10)**2)
        current[ix,0]-=.24*whirl
        current[ix,1]+=.28*np.sin(.53*u[ix])*whirl
    vector_attr(mesh,'rakers',legs)
    vector_attr(mesh,'scatter',np.column_stack((nx,ny,d)))

    # Waterline of the cargo ship, following the forefoot taper. Keep
    # the turbulence of the mooring separate from the tug's own wake.
    p=x-B.SHIP[0]
    q=y-B.SHIP[1]
    width=B.SHIP_SIZE[1]*.5
    l=B.SHIP_SIZE[0]*.5
    t=np.clip((q-17.5)/(l-17.5),0.,1.)
    side=width-(width-.11)*t*t*(.64+.36*t)
    hull=np.hypot(np.maximum(0.,np.abs(p)-side),np.maximum(0.,np.abs(q)-l))
    corners=.52+.38*np.sin(.29*q+.074*x)**2+.33*smooth(20,36,abs(q))
    ship=corners*np.exp(-hull/2.16)
    quiet=smooth(26,43,np.hypot(x-B.TUG[0],y-B.TUG[1]))
    attribute(mesh,'quiet_side',ship*quiet)
    return .51*ship*quiet

def wall_contact(x,y,r,az):
    outside=B.WALL_R+B.WALL_W*.5
    inside=B.WALL_R-B.WALL_W*.5
    wall=smooth(250,249.7,az)+smooth(280,280.3,az)
    # The wall is built from chords, with a 2.2 metre departure from
    # the circle at each end. Follow the real face into each joint.
    local=np.deg2rad((az%10.)-5.)
    along=r*np.sin(local)
    r=r*np.cos(local)
    edge_distance=np.hypot(np.maximum(0.,abs(along)-50.9),r-outside)
    collar=sum(np.exp(-(p/7)**2-(q/36)**2) for p,q in
        (shear_xy(x,y,*B.bearing(a,outside),a) for a in COLLARS))
    # Foam has already dispersed in the gaps between sectors.
    gap=.34+.66*smooth(0,1.18,abs(((az+5)%10)-5.))
    gap*=.71+.29*np.cos(.36*along+np.sin(.71*along+az))**2
    # LIFE ejects the near fans 10 and 24 metres along the wall from
    # their nominal anchors. Feed the foam at the foot of those jets.
    spray=np.zeros_like(x)
    cycle=B.TRAINS[0][2]
    timing=np.full_like(x,cycle)
    impacts=((17,-10.,14.2),(-13,-24.,12.1),(7,0.,24.),(47,0.,21.),(11,3.,25.))
    for a,(start,offset,width) in zip(B.SPRAY_AZ,impacts):
        cx,cy,_=B.polar(a,outside+2.,0.,offset)
        p,q=shear_xy(x,y,cx,cy,a)
        hit=np.exp(-(p/5.9)**2-(q/(.65*width))**2)
        timing[hit>spray]=cycle+.27-(start-1)/B.FPS
        spray=np.maximum(spray,hit)
    edge=wall*gap*(np.exp(-edge_distance/3.48)+.19*np.exp(-abs(r-inside)/3.1))
    return edge,1.19*edge+.29*collar+.24*spray,spray,timing

def fields(ob,points,open_sea):
    """Stationary fetch, shear and near-structure turbulence in metres."""
    x,y,z=points.T
    r=np.hypot(x,y)
    az=np.rad2deg(np.arctan2(x,y))%360
    def oval(cx,cy,along,cross,heading=B.WIND_AZ):
        p,q=shear_xy(x,y,cx,cy,heading)
        return np.exp(-(p/along)**2-(q/cross)**2)
    def polar(a,r,l,w,heading=B.WIND_AZ):
        return oval(*B.bearing(a,r),l,w,heading)
    current=np.zeros_like(points)
    lee=sum(oval(*p) for p in LEES)
    # Capillary wave suppression. Let the long lines of film snake in
    # the wind. Each bends in the cross sea instead of marking a ruler.
    slick=np.zeros_like(x)
    for i,(cx,cy,l,w) in enumerate(SLICKS):
        p,q=shear_xy(x,y,cx,cy,B.WIND_AZ+6*math.sin(i*7.7))
        q=q+w*(.53*np.sin(.047*p+i)+.18*np.cos(.107*p-i))
        slick+=np.exp(-(p/l)**2-(q/w)**2)*(.86+.14*np.sin(.107*p-i))
    gust=sum(polar(*p) for p in GUSTS)
    scar,scum=old_tracks(x,y)
    rim,eddy=vortices(x,y,current)
    boil,churn=outfalls(x,y,current)
    trace=hardware(ob.data,x,y,current)
    # Smoother capillary layer beside the moored hull. Let short-range
    # reflections of boot paint through without tinting the sea itself.
    ship_dx=(x-B.SHIP[0])/(B.SHIP_SIZE[1]*1.26)
    ship_dy=(y-B.SHIP[1])/(B.SHIP_SIZE[0]*.49)
    lee_ship=np.exp(-.69*ship_dx**2-ship_dy**4)
    # The horizon falls away differently across the receding weather.
    angle=np.deg2rad(az)
    reach=1.+.155*np.cos(13*angle+.98)+.11*np.sin(27*angle-.71)
    reach+=.062*np.cos(53*angle+1.51)
    attribute(ob.data,'reach',reach)
    attribute(ob.data,'hull',lee_ship)
    edge,lace,spray,timing=wall_contact(x,y,r,az)
    attribute(ob.data,"impact",timing)
    breaks=sum(polar(a,d,7,14,58) for a,d in BREAKS)
    gaps=sum(polar(a,d,8,19,58) for a,d in GAPS)
    # Two scales of aligned gust and interrupted slick. Avoid a single,
    # uniform ripple strength across eight hundred metres of water.
    rhythm=.93+.09*np.cos(x*.054+.81*np.sin(.07*y)+.063*y)
    rhythm+=.079*np.sin(.077*x+.112*y+.78*np.cos(.034*x-.084*y))
    # Short, disordered backscatter between the pontoon shoes.
    reflected=np.zeros_like(x)
    for a in (226,260):
        u,v=shear_xy(x,y,0,0,a)
        reflected+=np.exp(-((u-B.RING_R)/45.)**2-(v/47.)**4)
    rough=np.clip((.62+.42*open_sea+.36*gust+.29*reflected)*rhythm
              *np.maximum(.22,1-.56*lee-.66*slick-.68*scar)
              +.49*churn+.36*eddy+.22*edge+.58*trace+.41*scum,.06,1.45)
    foam=lace+.86*boil+.27*rim+.46*scum+trace
    backwash=smooth(730,617,r)*smooth(190,226,az)*smooth(280,248,az)*open_sea
    backwash+=.62*reflected
    for k,v in [('return',backwash),('swell',open_sea),('wind',rough),
                ('lee',lee),('lace',foam),('spray',spray),('plume',churn),
                ('film',np.minimum(1.,scar+slick)),
                ('break',open_sea*np.clip(.83+.64*breaks-.7*gaps,0,1.5))]:
        attribute(ob.data,k,v)
    vector_attr(ob.data,'flow',current)

def packet(points,angle,wavelength,spread,rng):
    """Complex amplitude of a small band of deep-water waves.
    Positive imaginary advances the crest toward the bearing. Horizontal
    orbitals follow at a quarter cycle behind the vertical displacement."""
    x,y,z=points.T
    p=np.zeros((len(x),3),dtype=np.complex128)
    n=N_DIRECTIONS
    bearings=angle+spread*(2*np.arange(n)/(n-1)-1)
    bearings+=rng.uniform(-.58,.58,n)*spread/(n-1)
    bearings[n//2]=angle
    envelope=np.exp(-1.2*((bearings-angle)/spread)**2)
    for a,weight in zip(bearings,envelope):
        dx,dy=B.bearing(a)
        phase=(math.tau/wavelength)*(x*dx+y*dy)+rng.uniform(0,math.tau)
        component=(np.cos(phase)+1j*np.sin(phase))*weight
        p[:,2]+=component
        p[:,0]+=1j*dx*component
        p[:,1]+=1j*dy*component
    return p

def quadrature(ob,points,p,period):
    """Only two keys per frequency regardless of directional spread."""
    for j,xyz in enumerate((p.real,p.imag)):
        key=ob.shape_key_add(name='SEA_%g s %s'%(period,'CS'[j]),from_mix=False)
        key.data.foreach_set('co',np.float32(points+xyz).ravel())
        key.slider_min=-1.
        for f in range(-7,229,3):
            key.value=math.cos(math.tau*(f-1)/(period*B.FPS)-j*math.pi*.5)
            key.keyframe_insert('value',frame=f)

def waves(ob,points,amp):
    rng=np.random.default_rng(SEED)
    x,y,z=points.T
    r=np.hypot(x,y)
    area,spacing,port_area=cells(points)
    ob.shape_key_add(name='SEA_Datum')
    ob.data.shape_keys.name='SEA_Water'
    # Each train carries a dominant wavelength plus a shorter dispersed
    # tail. Partition energy rather than increasing significant height.
    # Preserve total energy when the highest frequencies fall below
    # the local Nyquist limit. Short waves then live in the shader.
    norms=np.zeros((2,len(x)))
    resolved=[]
    for idx,period,energy,spread in SPECTRUM:
        hs,az,t0,w0=B.TRAINS[idx]
        if period is None: period=t0
        wavelength=w0*(period/t0)**2
        resolve=smooth(wavelength*.53,wavelength*.20,spacing)
        norms[idx]+=energy*resolve**2
        resolved.append(resolve)
    bands=[]
    for (idx,period,energy,spread),resolve in zip(SPECTRUM,resolved):
        hs,az,t0,w0=B.TRAINS[idx]
        if period is None: period=t0
        wavelength=w0*(period/t0)**2
        p=packet(points,az,wavelength,spread,rng)
        resolve=resolve/np.sqrt(np.maximum(.12,norms[idx]))
        weight=np.sqrt(energy)*resolve
        p*=weight[:,None]
        norm=math.sqrt(.5*np.sum(area*np.abs(p[:,2])**2)/np.sum(area*weight**2))
        # Fade out short waves ahead of the sampling limit of the skirt.
        p[:,:2]*=(.7*smooth(25,42,r))[:,None]
        p*=((hs*.25/norm)*amp)[:,None]
        bands.append((period,p.astype(np.complex64)))

    # Measure Hm0 from time samples in the active annulus. In a finite
    # realization crossing trains can interfere even across the port.
    # Normalize each reach only once, never per frame.
    def tune(region,weight,target,falloff):
        z=np.zeros((15,np.sum(region)),dtype=np.float32)
        t=np.linspace(0.,216./B.FPS,len(z),endpoint=False)
        for period,p in bands:
            ph=np.exp(-1j*math.tau*t/period)[:,None]
            z+=(p[region,2]*ph).real
        hm0=4*np.sqrt(np.average(np.mean(z*z,axis=0),weights=weight[region]))
        correction=1.+(target/hm0-1.)*falloff
        for _,p in bands:
            p*=correction[:,None]
    tune(area>0,area,B.OUTSIDE_HS,smooth(500,600,r))
    berth=np.hypot(x-B.SHIP[0],y-B.SHIP[1])
    tune(berth<40.,port_area,B.BERTH_HS,smooth(81,40,berth))
    for period,p in bands:
        quadrature(ob,points,p,period)
    act=ob.data.shape_keys.animation_data.action
    act.name='SEA_Crossing seas'
    for curve in act.fcurves:
        for k in curve.keyframe_points:
            k.interpolation='BEZIER'
    return bands

class Graph:
    def __init__(self):
        self.mat = bpy.data.materials.new('SEA_Wind over Pacific')
        self.mat.diffuse_color=PACIFIC_BODY
        self.mat.use_nodes=True
        self.t=self.mat.node_tree
        self.t.nodes.clear()
        self.seconds=self.node('Value').outputs[0]
        for f in (-6,228):
            self.seconds.default_value=(f-1)/B.FPS
            self.seconds.keyframe_insert('default_value',frame=f)
        self.geom=self.node('NewGeometry')
        self.pos=self.geom.outputs['Position']
        flow=self.node('Attribute',attribute_name='SEA_flow').outputs['Vector']
        # Advect the patch of bubbles leaving a thruster, allowing it to
        # stretch a few metres before turbulent breakup.
        elapsed=self.add(self.seconds,-2.)
        self.advected=self.vop('SUBTRACT',self.pos,self.vop('SCALE',flow,elapsed))
    def node(self,kind,**kw):
        n=self.t.nodes.new('ShaderNode'+kind)
        n.name='SEA_'+kind
        for k,v in kw.items(): setattr(n,k,v)
        return n
    def put(self,n,k,v):
        if hasattr(v,'node'): self.t.links.new(v,n.inputs[k])
        else: n.inputs[k].default_value=v
    def op(self,op,a,b,clamp=False):
        n=self.node('Math',operation=op,use_clamp=clamp)
        self.put(n,0,a)
        self.put(n,1,b)
        return n.outputs[0]
    def mul(self,a,b): return self.op('MULTIPLY',a,b)
    def add(self,a,b): return self.op('ADD',a,b)
    def ramp(self,a,lo,hi,v0=0.,v1=1.):
        n=self.node('MapRange')
        for i,v in enumerate([a,lo,hi,v0,v1]): self.put(n,i,v)
        return n.outputs[0]
    def mix(self,k,c,d):
        n=self.node('MixRGB')
        for i,v in enumerate([k,c,d]): self.put(n,i,v)
        return n.outputs[0]
    def field(self,k):
        return self.node('Attribute',attribute_name='SEA_'+k).outputs['Fac']
    def vop(self,op,a,b=None):
        n=self.node('VectorMath',operation=op)
        self.put(n,0,a)
        if b is not None: self.put(n,'Scale' if op=='SCALE' else 1,b)
        return n.outputs[0]
    def dot(self,a,b):
        n=self.node('VectorMath',operation='DOT_PRODUCT')
        self.put(n,0,a)
        self.put(n,1,b)
        return n.outputs['Value']
    def z(self,vec):
        n=self.node('SeparateXYZ')
        self.put(n,0,vec)
        return n.outputs['Z']
    def drift(self,sock,velocity):
        for f in (-6,228):
            t=(f-1)/B.FPS
            sock.default_value=tuple(v*t for v in velocity)
            sock.keyframe_insert('default_value',frame=f)
    def field_noise(self,metres,speed,stretch,az,details=2.,evolve=.21):
        mp=self.node('Mapping')
        self.put(mp,'Vector',self.advected)
        self.put(mp,'Rotation',(0,0,math.radians(az-90)))
        self.put(mp,'Scale',(1,1,0))
        self.drift(mp.inputs['Location'],(-speed,0,metres*evolve))
        s=self.node('VectorMath',operation='MULTIPLY')
        self.put(s,0,mp.outputs[0]); self.put(s,1,(1/metres,1/(metres*stretch),1/metres))
        n=self.node('TexNoise')
        self.put(n,'Vector',s.outputs[0]); self.put(n,'Scale',1.)
        self.put(n,'Detail',details); self.put(n,'Roughness',.5)
        return n.outputs[0]
    def layout(self,out):
        """Lay out the material by dependencies so the next artist can
        edit fields, spectral bands or the glancing response in isolation."""
        incoming={n:[] for n in self.t.nodes}
        for link in self.t.links:
            incoming[link.to_node].append(link.from_node)
        depths={}
        def depth(n,d):
            if depths.get(n,-1)>=d: return
            depths[n]=d
            for other in incoming[n]:
                depth(other,d+1)
        depth(out,0)
        columns={}
        for n,d in depths.items():
            columns.setdefault(d,[]).append(n)
        for n in list(self.t.nodes):
            if n not in depths:
                self.t.nodes.remove(n)
        for d,column in columns.items():
            sizes=[]
            for n in column:
                n.select=False
                if n.type in ('MATH','VECT_MATH','SEPXYZ','MAP_RANGE'):
                    n.hide=True
                if n.type=='ATTRIBUTE':
                    n.label=n.attribute_name
                if n.type=='TEX_IMAGE':
                    n.label=n.image.name
                if n.hide:
                    sizes.append(118)
                elif n.type in ('MAPPING','TEX_IMAGE','TEX_NOISE','NEW_GEOMETRY'):
                    sizes.append(560)
                else:
                    sizes.append(355)
            y=sum(sizes)*.5
            for n,h in zip(column,sizes):
                n.location=(950-300*d,y)
                y-=h
    def finish(self,surface):
        out=self.node('OutputMaterial')
        self.put(out,'Surface',surface)
        self.layout(out)
        act=self.t.animation_data.action
        act.name='SEA_Moving wind'
        for fc in act.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'
        return self.mat

def slope_maps(seed,metres,wavelength,bearing,spread):
    """Generate the two quadratures of a short-wave packet. R and G
    encode the horizontal components of its normal vector. B carries
    crest elevation, useful for spotting breaks. All from one spectrum."""
    n=MAP_SIZE
    rng=np.random.default_rng(seed)
    k=np.fft.fftfreq(n,d=metres/n)*math.tau
    kx,ky=k[None,:],k[:,None]
    kr=np.hypot(kx,ky)
    dx,dy=B.bearing(bearing)
    da=np.arctan2(-dy*kx+dx*ky,dx*kx+dy*ky)
    logk=np.log(np.maximum(kr,1e-6)*wavelength/math.tau)
    envelope=np.exp(-.25*((logk/.31)**2+(da/math.radians(spread))**2)-logk)
    if wavelength<1.2:
        # Approximate short-wave drift by the packet mean. Resolve
        # the 46 cm shoulder of the spectrum
        # inside the last spectral band to keep the map count at ten.
        shoulder=logk+math.log(.46/wavelength)
        envelope+=.25*np.exp(-.25*((shoulder/.24)**2+
                                   ((da-.19)/math.radians(43))**2)-logk)
    sp=envelope*(rng.normal(size=(n,n))+1j*rng.normal(size=(n,n)))
    h=np.fft.ifft2(sp)
    sx=np.fft.ifft2(-1j*kx*sp)
    sy=np.fft.ifft2(-1j*ky*sp)
    slope_sd=np.sqrt(sx.real.var()+sy.real.var())
    buf=np.stack([sx/slope_sd,sy/slope_sd,h/h.real.std()],axis=2)
    rgba=np.ones((n,n,4),dtype=np.float32)
    maps=[]
    for suffix,data in [('C',buf.real),('S',buf.imag)]:
        im=bpy.data.images.new('SEA_%gm %s'%(wavelength,suffix),n,n,alpha=False)
        im.colorspace_settings.name='Non-Color'
        rgba[:,:,:3]=np.clip(.5+data/8,0,1)
        im.pixels.foreach_set(rgba.ravel())
        im.update()
        im.pack()
        maps.append(im)
    return maps

def short_waves(g,seed,metres,wavelength,angle,spread,slope):
    """Deep-water group speed is half of phase speed. Carry a complex
    envelope with the group and rotate phase within that envelope."""
    cu,su=slope_maps(seed,metres,wavelength,angle,spread)
    speed=.5*math.sqrt(9.81*wavelength/math.tau)
    shift=g.node('Mapping',label='SEA_%g m packet'%wavelength)
    g.put(shift,'Vector',g.advected if wavelength<6. else g.pos)
    g.put(shift,'Scale',(1/metres,1/metres,0))
    dx,dy=B.bearing(angle,speed/metres)
    g.drift(shift.inputs['Location'],(-dx,-dy,0))
    phase=g.mul(g.seconds,speed*math.tau/wavelength)
    def sample(im,op):
        tex=g.node('TexImage',image=im)
        g.put(tex,'Vector',shift.outputs[0])
        signal=g.vop('SUBTRACT',tex.outputs['Color'],(.5,.5,.5))
        return g.vop('SCALE',signal,g.op(op,phase,0.))
    packed=g.vop('ADD',sample(cu,'COSINE'),sample(su,'SINE'))
    slope_xy=g.vop('MULTIPLY',packed,(8*slope,8*slope,0.))
    return slope_xy,g.mul(g.z(packed),8.)

def facets(g,wind,sea):
    fields=[short_waves(g,RIPPLE_SEED+i,*band) for i,band in enumerate(CHOP)]
    (cut,crest),(cross,top),(dock,_),(rift,cap),(fine,chop)=fields
    lee=g.field('lee')
    rebounding=g.field('return')
    # Cross seas in reflected water. In the central float's wind
    # shadow the short ripples veer toward the western dogleg.
    primary=g.vop('ADD',g.vop('SCALE',cut,g.add(.39,g.mul(sea,.61))),cross)
    across=g.vop('SCALE',dock,g.add(.78,g.mul(lee,1.04)))
    back=g.vop('SCALE',rift,rebounding)
    sum_xy=g.vop('ADD',primary,g.vop('ADD',across,back))
    fuzz=g.vop('SCALE',fine,g.add(.78,g.mul(sea,.39)))
    slope=g.vop('SCALE',g.vop('ADD',sum_xy,fuzz),wind)
    # Reflected short waves travel back from the piles. Bending the
    # phase with the incident chop leaves incomplete, asymmetric arcs.
    scatter=g.node('Attribute',attribute_name='SEA_scatter').outputs['Vector']
    distance=g.z(scatter)
    grad=g.vop('MULTIPLY',scatter,(1,1,0))
    phase=g.add(g.mul(distance,2.36),g.mul(g.seconds,-4.83))
    phase=g.add(phase,g.add(g.mul(crest,.71),g.mul(cap,.64)))
    echo=g.op('SINE',phase,0.)
    reach=g.ramp(distance,0.,11.,.123,0.)
    slope=g.vop('ADD',slope,g.vop('SCALE',grad,g.mul(reach,echo)))
    normal=g.vop('ADD',g.geom.outputs['Normal'],slope)
    normal=g.vop('NORMALIZE',normal)
    normal.node.label='SEA_Combined slope'
    def along(v,i):
        return g.mul(g.dot(v,(*B.bearing(CHOP[i][2]),0.)),1./CHOP[i][4])
    local=g.node('Attribute',attribute_name='SEA_rakers').outputs['Vector']
    offs=g.vop('SUBTRACT',g.vop('ABSOLUTE',local),(2.75,4.58,0))
    rake=g.vop('LENGTH',offs).node.outputs['Value']
    # Hold the foam close to the steel, with only a few retreating arcs.
    arms=g.ramp(rake,.54,3.35,1.44,0.)
    piles=g.mul(g.ramp(distance,0.,4.5,1.09,0.),g.ramp(rake,9.,19.))
    collar=g.add(arms,piles)
    halo=g.mul(g.ramp(distance,.5,10.,.46,0.),g.ramp(echo,.24,.92))
    strength=g.ramp(top,-1.3,1.6,.49,1.2)
    contact=g.mul(strength,g.add(halo,collar))
    lip=g.mul(g.ramp(rake,.54,1.39,.77,0.),g.ramp(chop,-.56,.9,.47,1.12))
    lip=g.add(lip,g.mul(g.ramp(distance,.08,1.45,.51,0.),g.ramp(rake,9.,19.)))
    phases=(along(cross,1),along(rift,3))
    return normal,crest,top,cap,phases,contact,lip,chop

def breakers(g,crest,top,cap,level,phase,ragged):
    """White leading edge followed by decaying foam. The signed slope
    distinguishes the back of the wave from its advancing face."""
    short,back=phase
    # Angular phase lag cues foam left on the back after a crest spilled.
    def roller(height,signed_slope,lo,hi):
        peak=g.ramp(g.add(height,g.mul(ragged,.41)),lo,hi)
        lip=g.ramp(signed_slope,-.24,.39,.27,1.42)
        front=g.mul(peak,lip)
        late=g.add(g.mul(height,.77),g.mul(signed_slope,-.61))
        trail=g.ramp(g.add(late,g.mul(ragged,.63)),lo-.28,hi,.0,.35)
        return g.add(front,trail)

    lips=g.add(g.mul(crest,.47),g.mul(top,.55))
    windcap=roller(g.add(lips,g.mul(level,.88)),short,1.66,2.56)
    curl=roller(g.add(cap,g.mul(crest,.27)),back,1.64,2.58)
    falling=g.add(windcap,g.mul(g.field('return'),curl))
    return g.mul(g.field('break'),falling)

def bubble_map():
    """Gap between nearest fronts in a periodic, irregular 24 m patch.
    Pack this at build time. Flow, shearing and coalescence run in Cycles."""
    n=MAP_SIZE
    rng=np.random.default_rng(SEED+43)
    count=21
    centres=rng.uniform(.04,.96,size=(count,count,2)).astype(np.float32)
    coord=(np.arange(n,dtype=np.float32)+.5)*(count/n)
    ix=coord.astype(np.int32)
    delta=coord-ix.astype(np.float32)
    first=np.full((n,n),64.,dtype=np.float32)
    second=first.copy()
    for j in range(-1,2):
        for i in range(-1,2):
            off=centres[((ix+j)%count)[:,None],((ix+i)%count)[None,:]]
            dx=off[:,:,0]+i-delta[None,:]
            dy=off[:,:,1]+j-delta[:,None]
            d2=dx*dx+dy*dy
            second=np.minimum(second,np.maximum(first,d2))
            first=np.minimum(first,d2)
    gap=.5*(np.sqrt(second)-np.sqrt(first))
    rgba=np.ones((n,n,4),dtype=np.float32)
    rgba[:,:,:3]=np.minimum(1.,gap[:,:,None]*2.)
    im=bpy.data.images.new('SEA_Shattered foam',n,n,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im

def foam_patterns(g,crest,top,cap,level,phase,collar,lip,chop):
    # The slower, larger rafts can remain almost stationary in the lee.
    fine=g.field_noise(.47,.39,1.37,B.WIND_AZ,2.1,.53)
    rafts=g.field_noise(4.83,.53,1.58,B.WIND_AZ+17,3.,.18)
    strands=g.field_noise(1.41,.75,2.31,61,2.5,.32)
    ragged=g.ramp(g.add(strands,g.mul(fine,.68)),.62,1.07,-1.06,1.06)
    falling=breakers(g,crest,top,cap,level,phase,ragged)
    # Keep small holes of dark water in aerated outflow and rebound.
    drift=g.ramp(g.add(rafts,g.mul(strands,.61)),.745,.92,.006,1.88)
    # Wash folds back into the contact line and dissipates over
    # three seconds. No airborne particles or secondary water sheet.
    age=g.op('MODULO',g.add(g.seconds,g.field('impact')),B.TRAINS[0][2])
    pulse=g.mul(g.ramp(age,.03,.65),g.ramp(age,3.85,1.28))
    g.impact=g.mul(pulse,g.field('spray'))
    load=g.mul(g.field('lace'),g.ramp(level,-.67,.75,.47,1.5))
    load=g.add(load,g.mul(g.impact,1.16))
    contact=g.mul(g.add(load,collar),drift)
    # A lace of holes in the surface film. Deform a field of cells
    # along the outflows, undercut their rims with sub-metre bubbles.
    tex=g.node('TexImage',image=bubble_map())
    offset=g.vop('SCALE',(.53,-.84,0),g.add(g.mul(strands,2.38),g.mul(fine,.81)))
    offset=g.vop('ADD',offset,g.vop('SCALE',(.79,.61,0),g.mul(rafts,2.74)))
    mp=g.node('Mapping')
    g.put(mp,'Vector',g.vop('ADD',g.advected,offset))
    g.drift(mp.inputs['Location'],(.42/24.,-.095/24.,0.))
    g.put(tex,'Vector',mp.outputs[0])
    g.put(mp,'Scale',(1/24.,1/24.,0))
    rim_width=g.ramp(strands,.33,.65,.148,.418)
    cells=g.ramp(tex.outputs['Color'],.018,rim_width,1.46,.20)
    contact=g.add(g.mul(contact,cells),lip)
    # The root stays aerated under the fan even between the larger rafts.
    root=g.add(g.ramp(rafts,.45,.69,.029,.36),g.mul(.24,g.impact))
    contact=g.add(contact,g.mul(load,root))
    falling=g.mul(falling,g.ramp(chop,-1.7,1.46,.55,1.41))
    # Flecks from drains and from small side-on impacts.
    bits=g.ramp(g.add(rafts,g.mul(fine,.75)),.805,1.014)
    contact=g.add(contact,g.mul(bits,g.mul(g.field('quiet_side'),.97)))
    foam=g.mul(g.add(falling,contact),g.ramp(fine,.28,.68,.089,1.21))
    density=g.ramp(foam,.055,.83)
    density.node.label='SEA_Lace and broken crests'
    return density

def gloss(g,normal,sea,wind,crest,film,top,chop):
    """Microfacet horizon masking. The same sky and practicals illuminate
    every patch. Reduce colour filtering where slopes see the eastern slit."""
    view=g.geom.outputs['Incoming']
    direction=g.vop('REFLECT',g.vop('SCALE',view,-1.),normal)
    sun=(*B.bearing(B.SUN_AZ),0.)
    align=g.dot(direction,sun)
    east=g.ramp(align,.817,.997)
    # Isolated flashes from facets that resolve the warm low sky.
    window=g.ramp(g.z(direction),.14,.017)
    # Only exposed points of the wind chop see the narrow, bright
    # slot right down to the water. At this incidence the troughs are
    # masked by their neighbours even when the mean slope aligns.
    visible=g.ramp(g.add(chop,g.mul(top,.66)),-.74,.68,.075,1.)
    opening=g.mul(g.mul(east,window),visible)
    opening.node.label='SEA_East light path'
    tide=g.mix(sea,BASIN_SKIN,OFFSHORE_SKIN)
    # Quiet, sheltered lanes return more of the low sky. Unresolved
    # capillary slopes in the gusts see mostly the backs of other waves.
    masking=g.ramp(wind,.22,.89,1.,0.)
    lanes=g.mix(masking,tide,(.335,.387,.436,1.))
    tint=g.mix(opening,lanes,EAST_SKIN)
    # More of a low-angle source is visible on the *high* part
    # of a ripple. Keep lamp streaks fragmented with dark gaps.
    # Use coincident peaks of crossing trains, never a continuous
    # stripe across a wave. Some catch the high, cold shelf above the gap.
    tip=g.add(g.add(g.mul(crest,.57),g.mul(top,.76)),g.mul(chop,.34))
    exposure=g.ramp(tip,.74,2.04,0.,.86)
    shelf=g.ramp(g.z(direction),.26,.04,.24,1.)
    tint=g.mix(g.mul(exposure,shelf),tint,TIP_SKIN)
    tint=g.mix(g.impact,tint,(.052,.094,.125,1.))
    tint=g.mix(g.mul(film,.67),tint,(.519,.57,.607,1.))
    hull=g.mul(g.field('hull'),g.ramp(crest,-.96,.89,.27,1.53))
    tint=g.mix(hull,tint,(.88,.86,.814,1.))
    glossy=g.node('BsdfAnisotropic')
    g.put(glossy,'Color',tint)
    g.put(glossy,'Normal',normal)
    g.put(glossy,'Roughness',g.add(ROUGHNESS_FLOOR,g.mul(wind,.082)))
    return glossy.outputs[0]

def sea_state(g):
    """Long gusts are wind-aligned. The quieter furrows carry smoother,
    more continuous reflections in the lee and in old slicks."""
    dx,dy=B.WIND_XY
    az=math.degrees(math.atan2(dx,dy))
    speed=math.hypot(dx,dy)
    broad=g.field_noise(118.,speed*.54,.56,az+15,2.,.019)
    patches=g.field_noise(37.,speed*.72,.32,az,2.5,.053)
    band=g.add(broad,g.mul(patches,.91))
    gust=g.ramp(band,.694,1.23,.34,1.61)
    film=g.field('film')
    filaments=g.field_noise(14.7,speed*.48,.24,az+5,1.9,.083)
    filaments=g.ramp(filaments,.3,.69,.64,1.28)
    wind=g.mul(g.mul(gust,filaments),g.field('wind'))
    return g.mul(wind,g.ramp(g.field('hull'),0.,1.,1.,.62)),film

def water():
    g=Graph()
    wind,film=sea_state(g)
    sea=g.field('swell')
    normal,crest,top,cap,phase,collar,lip,chop=facets(g,wind,sea)
    level=g.z(g.pos)
    foam=foam_patterns(g,crest,top,cap,level,phase,collar,lip,chop)
    deep=g.mix(sea,BASIN_BODY,PACIFIC_BODY)
    translucency=g.ramp(g.add(g.mul(level,1.36),g.mul(crest,.19)),.05,1.4)
    base=g.mix(translucency,deep,(.031,.111,.139,1.))
    milk=g.mix(g.field('plume'),base,(.043,.126,.15,1.))
    col=g.mix(foam,milk,FOAM_BODY)
    # The unresolved capillary slopes hide most of the sky at grazing
    # incidence. Treat this separately from Fresnel on visible facets.
    diffuse=g.node('BsdfDiffuse')
    g.put(diffuse,'Color',col)
    g.put(diffuse,'Normal',normal)
    reflection=gloss(g,normal,sea,wind,crest,film,top,chop)
    fresnel=g.node('Fresnel')
    g.put(fresnel,'IOR',1.335)
    g.put(fresnel,'Normal',normal)
    p=g.node('MixShader')
    gloss_weight=g.mul(fresnel.outputs[0],g.ramp(foam,0,.65,1.,.08))
    g.put(p,0,gloss_weight)
    g.put(p,1,diffuse.outputs[0])
    g.put(p,2,reflection)
    horizon=g.node('MixShader',label='SEA_Open to air')
    far=g.node('VectorMath',operation='LENGTH')
    g.put(far,0,g.pos)
    distance=g.mul(far.outputs['Value'],g.field('reach'))
    fade=g.ramp(distance,*FAR_FADE)
    g.put(horizon,0,g.op('POWER',fade,.77))
    g.put(horizon,1,p.outputs[0])
    g.put(horizon,2,g.node('BsdfTransparent').outputs[0])
    return g.finish(horizon.outputs[0])

def build():
    col=bpy.data.collections.new('SEA')
    bpy.context.scene.collection.children.link(col)
    pts,faces=grid()
    ob=surface(col,pts,faces)
    open_sea,amp=exposure(*pts.T[:2])
    fields(ob,pts,open_sea)
    from region_sea_floaters import build as add_floaters
    bands=waves(ob,pts,amp)
    add_floaters(col,pts,bands)
    ob.data.materials.append(water())
    ob['Offshore Hs (m)']=B.OUTSIDE_HS
    ob['Sheltered Hs (m)']=B.BERTH_HS
    ob['Wind toward (degrees)']=B.WIND_AZ
