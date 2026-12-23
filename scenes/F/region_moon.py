"""F / A single relief globe under both vehicles.

All fields are locked to the selenographic axes of shared.moon. Metres on
the mesh, kilometres in the mineral and impact fields. The only clock here
is the already animated translation of BASE_Moon.
"""
import math
import bpy
import numpy as np
import base

R = base.MOON_R
KM = R * .001
SEED = 19690720
# Reflectance under the fixed solar spectrum. Affects lunar return too.
MAP_GAIN = (.151,.155,.155)
SOIL_BASE = (.043,.043,.042)
# Mean interval in km, two offsets in cells, erosion weight, fraction
# of light material visible on the apron of a small fresh excavation.
PIT_FAMILIES = (
    (16.1, 13.67, 27.23, .94, .05),
    (5.43, 101.53, 2.73, 1.09, .13),
    (1.84, 31.91, 52.11, 1.29, .41),
    (.67, 13.29, 86.31, 1.04, .57),
)
# Interior derivative, talus and freshness samples along a radial section.
# Black on R = inward slope, neutral R = horizontal, white = outward.
# G = excavated fines, B = darkened breccia.
SECTION = (
    (0., .50, .00, .55), (.14, .483, .03, .57),
    (.30, .314, .04, .66), (.51, .171, .09, .73),
    (.75, .071, .25, .73), (.86, .045, .50, .78),
    (.92, .073, .70, .81), (.948, .13, .77, .51),
    (.989, .49, .99, .09), (1.022, .682, .83, .00),
    (1.086, .620, .36, .00), (1.16, .564, .17, .00),
    (1.33, .532, .07, .00), (1.61, .50, .00, .00),
)

# Normalized section of a mapped impact. The red channel gives the
# change in value through the exposed layers. The other two masks
# separate radial chutes and the rocky slopes above the breccia.
WALL_PROFILE = (
    (0., .556,.00,.57), (.14,.560,.00,.95), (.190,.541,.01,1.),
    (.215,.512,.01,.41), (.240,.460,.15,.47),
    (.34,.455,.43,.52), (.51,.432,.60,.65),
    (.73,.433,.77,.97), (.866,.398,.86,1.),
    (.945,.414,.81,.97), (.988,.576,.65,.53),
    (1.06,.517,.60,.24), (1.25,.504,.39,.14),
    (1.49,.500,.04,.01), (1.72,.500,.00,.00),
)

STRATA = (
    (0.,.50,0,0), (.42,.50,0,0), (.50,.36,0,0), (.55,.83,0,0),
    (.586,.56,0,0),(.622,.35,0,0),(.65,.65,0,0),(.73,.55,0,0),
    (.77,.22,0,0),(.81,.85,0,0),(.85,.54,0,0),(.88,.21,0,0),
    (.912,.87,0,0),(.94,.54,0,0),(.95,.26,0,0),(.99,.74,0,0),
    (1.01,.56,0,0),(1.07,.5,0,0),
)

# The four largest close bowls, located in the two supplied rasters
# (east longitude, north latitude, crest radius km, sharpness of relief).
MAPPED = (
    (98.303,1.520,6.82,.738),
    (96.9251,5.6705,7.86,.76),
    (99.909,.716,6.44,.632),
    (99.374,4.587,7.70,.48),
)
# Local azimuth from east of lighter wall slumps and their strength.
SLUMPS = ((202.,.421), (235.,.27), (190.,.245), (83.,.21))
# Reconstructions around the resolution limit of the DEM. In each group
# an older primary is cut into by its younger neighbour. Last two fields
# are aspect and position angle in the local tangent plane.
WORN_GROUPS = (
    ((96.810,3.305,3.12,.52,1.04,22), (96.896,3.381,1.85,.76,1.02,51)),
    ((97.620,4.802,3.68,.45,1.08,90), (97.475,4.863,2.16,.60,1.04,5)),
    ((97.737,2.421,3.14,.47,1.13,116), (97.814,2.348,1.22,.40,1.01,7)),
    ((100.720,1.60,3.88,.41,1.02,68), (100.837,1.55,1.55,.49,1.07,39)),
    ((94.80,4.599,3.37,.37,1.12,104), (94.664,4.684,2.18,.81,1.02,134)),
    ((93.35,6.391,4.56,.32,1.08,62), (93.489,6.409,1.58,.63,1.07,22)),
    ((117.14,-5.46,3.11,.78,1.06,87), (117.186,-5.594,1.63,.64,1.10,91)),
)
# Scarps along parts of old basin walls. Length, width and amplitude km, km, m.
SCARPS = (
    (96.152,3.517,57.,25.,1.73,94.),(97.14,2.416,16.,27.,2.13,123.),
    (94.916,3.571,26.,31.,1.63,136.),(94.52,3.484,56.,12.7,.99,97.),
    (93.175,5.928,128.,26.,1.42,95.),
)
# Rows are central point, length, bearing counterclockwise from east,
# number of secondaries and maximum radius. Each is a broken scattering.
CHAINS = (
    (96.492,3.111,14.6,164.,7,1.05),
    (97.003,4.61,17.9,49.,8,1.44),
    (98.327,1.865,15.0,6.,6,1.29),
    (95.154,3.416,14.3,123.,7,1.12),
    (94.270,6.292,18.4,72.,8,1.43),
    (92.27,6.14,16.3,16.,6,1.06),
)
PROVINCES = (
    (95.10,1.93,52.,16.,-21.,-.068,.63),
    (99.32,3.23,56.,20.,-15.,-.046,.42),
)
ISLANDS = (
    (95.9,3.62,19.,9.,-35.,-.084,.05),
    (97.38,4.92,12.,14.,10.,.074,.10),
    (99.47,.59,17.,9.,61.,-.108,.00),
    (102.25,.46,29.,8.,40.,.092,.00),
    # Fractured terrain north of the track, and older level patches.
    (93.64,5.68,26.,15.,38.,-.126,.22),
    (91.12,9.44,37.,24.,-21.,-.095,.15),
    (94.55,8.46,33.,12.,13.,.094,.07),
    (98.54,.74,22.,45.,43.,-.079,.08),
    (94.75,4.00,24.,12.,73.,-.084,.16),
    (96.39,4.67,21.,9.,-53.,.079,.02),
    (101.24,6.24,43.,32.,60.,-.052,.09),
    (102.28,-1.45,29.,16.,34.,.062,.16),
)
UPLAND = (99.47,1.15,65.,26.,-31.)
# Scattered worn rays at two of the mapped impacts.
LOBES = ((98.303,1.520,-108.,26.,6.1,.091),
         (96.9251,5.6705,22.,31.,7.8,.083))
TERRAIN_ATTR = 'MOON_Ground'
WALL_ATTR = 'MOON_Walls'
STEP_ATTR = 'MOON_Scarps'
# Extended basin rims visible in the wider shots. Centres and crest radii
# estimated from the height map. Relative wear and the slumps reconstructed.
BASINS = (
    (114.790,-5.860,16.08,.84,12.),
    (117.630,-3.953,7.00,.66,216.),
    (119.589,-5.880,16.48,.51,142.),
    (89.500,8.568,38.80,.47,217.),
    # Crest positions recovered by radial sections in moon_disp_4k.
    # Southern highlands through the opening, then across both ships.
    (116.938,-7.690,8.63,.76,154.),
    (117.114,-11.646,8.10,.48,216.),
    (119.312,-4.966,13.30,.42,95.),
    (117.993,-11.118,10.70,.58,214.),
    (114.126,-9.888,10.70,.42,133.),
    (113.774,-8.394,10.70,.53,51.),
    # Northern sector. Small excavations interrupt the older rim.
    (92.329,8.921,25.30,.39,270.),
    (91.274,9.624,11.9,.65,166.),
    (94.526,8.481,10.55,.57,276.),
    (95.757,11.733,16.76,.47,52.),
    (93.735,8.042,5.74,.49,133.),
    (93.823,5.054,5.61,.69,229.),
    (91.450,7.69,6.22,.53,46.),
    # Wider view beneath the bell.
    (105.601,-3.999,25.25,.53,209.),
    (104.370,6.284,9.71,.61,279.),
    (98.130,.483,13.30,.46,187.),
    (101.733,-.571,18.70,.43,155.),
    (100.591,6.987,14.70,.38,83.),
    (97.690,6.284,8.95,.43,322.),
    (102.876,-2.241,9.15,.54,155.),
)
# Slipped blocks in the large complex crater. Radius as a fraction of
# the measured crest, azimuth, lateral spread, width and step in metres.
BENCHES = (
    (.79,192,29,.075,260.),(.69,223,20,.063,282.),
    (.88,231,24,.061,215.),(.78,263,32,.057,340.),
    (.60,281,18,.062,185.),(.90,302,18,.04,165.),
    (.73,344,27,.075,240.),(.86,41,25,.075,241.),
    (.62,75,29,.08,171.),(.86,149,36,.05,216.),
)
# Eroded central massifs below the mapped grid interval. Local km.
MASSIFS = ((-1.6,-1.13,1.5,.82,285.),(1.1,-.3,1.42,1.24,340.),
           (1.25,1.8,.92,.75,198.),(3.31,-1.03,1.34,.70,178.))

# The measured grid is 4096 x 2048. A 128-longitude base grid at level
# five coincides with this interval. Two more levels resolve the limb
# and close ground. Levels eight and nine are for individual landforms.
# The mesh is the same at every frame, in every shot.
MERIDIANS = 128
LEVELS = 9
BUDGET = 240000
# Distances in km. 240 is the primary close coverage. Should the camera
# cones be revised later, contract the margins first to respect BUDGET.
COVERAGE = (240, 221, 205, 190, 168)

def _sphere(lon,lat):
    cl=np.cos(lat)
    return np.stack((np.cos(lon)*cl,np.sin(lon)*cl,np.sin(lat)),1)


# Surveyed sectors under the two departure and two inspection views.
# Eastward bearing in the tangent plane, then nearest slant range (km).
# The last two bounds allow a wider view from directly under the bell.
ARCS = (('S1', -100., -66., 177.), ('S2', -95., -24., 213.),
        ('S3',   68., 141., 137.), ('S4', -31.,  57., 110.))


def _surveys(globe):
    """Fixed regions on the Moon. Refine one mesh for the entire passage."""
    basis=np.asarray(globe.rotation_quaternion.to_matrix())
    for sid,a,b,first in ARCS:
        pos=-np.asarray(base.moon_pos(sid,(1+base.FRAMES[sid])//2)) @ basis
        k=pos/np.linalg.norm(pos)
        e=np.cross((0.,0.,1.),k)
        e/=np.linalg.norm(e)
        yield sid,k,e,np.cross(k,e),math.radians(a),math.radians(b),first


def _high_ridges(views,values):
    """Locate the high points which can actually silhouette along the arc.

    Search in great-circle sections, using true DEM height and curvature.
    Keep three scales of footprint for each exposed crest. Resolution stays
    constant as the globe moves, including when one ridge hides another.
    """
    indices=[[],[],[]]
    orbit=base.ORBIT_R*.001
    theta=np.arange(464.,803.,1.85)[:,None]/KM
    sn,cs=np.sin(theta),np.cos(theta)
    for sid,zen,e,n,a,b,_ in views:
        az=np.arange(a,b,1.25/640.)
        track=np.cos(az[:,None])*e+np.sin(az[:,None])*n
        v=cs[:,:,None]*zen+sn[:,:,None]*track[None,:,:]
        lo=np.arctan2(v[:,:,1],v[:,:,0])
        la=np.arcsin(v[:,:,2])
        r=KM+.001*_dem(values,lo,la)
        slopes=(cs-orbit/r)/sn
        delta=(slopes.max(axis=0)-slopes)*640.
        for i,(limit,w) in enumerate(((1.9,2048),(.46,4096),(.151,8192))):
            above=delta<limit
            xx=np.floor(w*(.5+lo[above]/math.tau)).astype(int)
            yy=np.floor(w*(.25+la[above]/math.tau)).astype(int)
            indices[i].append(yy*w+xx)
    return [np.unique(np.concatenate(group)) for group in indices]


def _subdivide(unit,views,step,level,reach):
    refine=np.zeros(len(unit),bool)
    for sid,k,e,n,a,b,first in views:
        x,y,z=unit.T
        def dot(v):
            return x*v[0]+y*v[1]+z*v[2]
        length=base.ORBIT_R*.001
        rng=np.sqrt(KM*KM+length*length-2.*length*KM*dot(k))
        if level<2:
            refine |= rng<830+step
            continue
        across=dot(e)*KM
        north=dot(n)*KM
        pad=step*.95+3.6
        if sid=='S4':
            # The nearer ground continues into the inspection sector.
            b=b+np.radians(np.clip((494.-rng)*.214,0,35))
        wedge=((north*math.cos(a)-across*math.sin(a)>-pad)&
               (north*np.cos(b)-across*np.sin(b)<pad))
        if level<5:
            refine |= wedge&(rng>first-pad)&(rng<(525 if level==4 else 811)+pad)
        elif level==5:
            limit=reach if sid=='S4' else min(reach,238.)
            refine |= wedge&(rng>first-pad)&(rng<limit+pad)
    return refine


def _cells(views,ridges,reach):
    n,depth=MERIDIANS,LEVELS
    w=n<<depth
    h=w//2
    u,v=[a.ravel()<<depth for a in np.meshgrid(np.arange(n),np.arange(n//2))]
    tiles=[]
    for i in range(depth+1):
        span=1<<(depth-i)
        d=span*math.tau*KM/w
        lo=(u+.5*span-w//2)*math.tau/w
        la=(v+.5*span-h//2)*math.tau/w
        split=_subdivide(_sphere(lo,la),views,d,i,reach) if i<6 else np.zeros(len(u),bool)
        if i in (4,5,6):
            split |= np.isin((u//span)+(v//span)*(w//span),ridges[i-4])
        split|=_patch_resolution(lo,la,d,i)
        tiles.append(np.stack((u[~split],v[~split],np.full((~split).sum(),span)),1))
        if not split.any():
            break
        x,y=u[split],v[split]
        q=span//2
        u=np.concatenate((x,x+q,x+q,x))
        v=np.concatenate((y,y,y+q,y+q))
    return np.concatenate(tiles),w,h


def _lattice(tiles,w,h):
    """Stitch different spacings in ONE continuous shell, including both poles.

    For each leaf, find every neighbour corner on each edge. Use quads
    except across changes of density, where a fan takes up the difference.
    """
    u,v,span=tiles.T
    x=np.stack((u,u+span,u+span,u),axis=1)
    y=np.stack((v,v,v+span,v+span),axis=1)
    row_idx=np.unique(y*(w+1)+x)
    col_idx=np.unique(x*(h+1)+y)
    row=np.searchsorted(row_idx,y*(w+1)+x)
    col=np.searchsorted(col_idx,x*(h+1)+y)
    steps=np.stack((row[:,1]-row[:,0],col[:,2]-col[:,1],
                    row[:,2]-row[:,3],col[:,3]-col[:,0]),axis=1)
    # Weld 180 E/W and all longitudes at each pole.
    yy,xx=np.divmod(row_idx,w+1)
    xx[(yy==0)|(yy==h)|(xx==w)]=0
    xy,weld=np.unique(yy*w+xx,return_inverse=True)
    weld=weld.ravel()
    yy,xx=np.divmod(xy,w)
    n=len(xy)
    total=steps.sum(axis=1)
    quads=weld[row[(total==4)&(v>0)&(v+span<h)]]
    south=weld[row[v==0][:,(0,2,3)]]
    north=weld[row[v+span==h][:,(0,1,2)]]
    # Iterate just the few thousand transition cells.
    vertical=np.searchsorted(row_idx,(col_idx%(h+1))*(w+1)+col_idx//(h+1))
    transitions=np.flatnonzero(total>4)
    fan,bridge,centres=[],[],[]
    for j in transitions:
        a,b,c,d=row[j]
        l,r,s,t=col[j]
        ring=[*range(a,b),*vertical[r:s],*range(c,d,-1),*vertical[l+1:t+1][::-1]]
        ids=weld[ring].tolist()
        if len(ids)==5:
            # One hanging node. A triangle and a quad share a diagonal.
            k=steps[j].argmax()
            a,b,c,d,e=ids[k:]+ids[:k]
            fan.append((b,c,d))
            bridge.append((a,b,d,e))
            continue
        if len(ids)==6 and np.max(steps[j])==2:
            sides=np.flatnonzero(steps[j]==2)
            if sides[1]-sides[0]==2:
                k=sides[0]
                a,b,c,d,e,f=ids[k:]+ids[:k]
                bridge.extend(((a,b,e,f),(b,c,d,e)))
            else:
                k=sides[0] if sides[1]-sides[0]==1 else 4
                a,b,c,d,e,f=ids[k:]+ids[:k]
                fan.extend(((a,b,f),(b,c,d),(d,e,f),(f,b,d)))
            continue
        k=n+len(centres)
        centres.append(j)
        fan.extend((i,j,k) for i,j in zip(ids,ids[1:]+ids[:1]))
    transitions=np.array(centres,dtype=int)
    quads=np.concatenate((quads,bridge))
    xx=np.concatenate((xx,u[transitions]+span[transitions]*.5))
    yy=np.concatenate((yy,v[transitions]+span[transitions]*.5))
    triangles=np.concatenate((south,north,fan))
    loops=np.concatenate((quads.ravel(),triangles.ravel())).astype(np.int32)
    starts=np.concatenate((np.arange(len(quads))*4,len(quads)*4+
                            np.arange(len(triangles))*3)).astype(np.int32)
    return (xx-w//2)*math.tau/w,(yy-h//2)*math.tau/w,loops,starts


def _weights(t):
    """Cardinal cubic, reproducing the measured samples at pixel centres."""
    return (-.5*t*(1-t)**2,1+t*t*(-2.5+1.5*t),.5*t*(1+t*(4-3*t)),-.5*t*t*(1-t))


def _values(image):
    w,h=image.size
    raw=np.empty(len(image.pixels),np.float32)
    image.pixels.foreach_get(raw)
    return raw.reshape(h,w,-1)[:,:,0].copy()


def _dem(values,lon,lat):
    h,w=values.shape
    x=(.5+lon/math.tau)*w-.5
    y=(.5+lat/math.pi)*h-.5
    i,j=np.floor(x).astype(int),np.floor(y).astype(int)
    wx,wy=_weights(x-i),_weights(y-j)
    field=np.zeros_like(x)
    for k,a in enumerate(wx):
        ii=(i+k-1)%w
        for l,b in enumerate(wy):
            field+=a*b*values[np.clip(j+l-1,0,h-1),ii]
    return field*32767.5-10000.


def _secondaries():
    rng=np.random.default_rng(SEED+731)
    # Compact pairs and outliers within the two younger fragment trains.
    # Entries offset a fragment across and along the throw (km), then
    # adjust radius for break-up in flight.
    fragments={
        3: ((.65,0.,.76),(.18,.45,1.1),(1.4,-.59,.86),(-.2,1.5,.42),
            (0.,.1,1.),(-.46,.73,.53),(.0,.0,1.03)),
        4: ((.2,0.,1.22),(.41,-.63,.93),(-1.7,-.17,.5),(.7,.82,1.05),
            (.66,-.41,1.14),(.39,1.47,.89),(-1.,-.5,.64),(2.01,.9,.44))
    }
    for j,(lon,lat,span,angle,count,largest) in enumerate(CHAINS):
        a=math.radians(angle)
        for i in range(count):
            t=(i+rng.uniform(-.38,.4))/(count-1)-.5
            u=t*span
            v=rng.normal(0,1.32)+5*t*t
            scale=1.
            if j in fragments:
                dv,du,scale=fragments[j][i]
                v+=dv
                u+=du
            xx=lon+math.degrees((u*math.cos(a)-v*math.sin(a))/KM)/math.cos(math.radians(lat))
            yy=lat+math.degrees((u*math.sin(a)+v*math.cos(a))/KM)
            rad=largest*scale*rng.uniform(.43,1.07)
            yield (xx,yy,rad,rng.uniform(.34,.86),rng.uniform(1.,1.17),angle+rng.normal(0,20))


def _patch_resolution(lo,la,step,level):
    """Resolve the slopes and aprons of the nearest craters in the mesh."""
    finer=np.zeros_like(lo,dtype=bool)
    if level<4 or level==LEVELS:
        return finer
    x,y=np.degrees(lo),np.degrees(la)
    d=math.pi*KM/180
    def include(lon,lat,radius):
        ok=(np.abs(x-lon)<radius/d*1.1)&(np.abs(y-lat)<radius/d)
        finer[ok] |= ((x[ok]-lon)*math.cos(math.radians(lat)))**2+(y[ok]-lat)**2 < (radius/d)**2
    for lon,lat,r,wear,_ in BASINS:
        if level==7 and wear>.8:
            include(lon,lat,1.12*r+step)
        if level==8 and wear>.8:
            # The nearest arc is sharply silhouetted against the floor.
            near=(np.abs(x-lon)<.7)&(np.abs(y-lat)<.7)
            u,v=_local(lo[near],la[near],lon,lat,118.)
            rad=np.hypot(u,v)/r
            finer[near] |= ((u>.32*r)&(rad>.812)&(rad<1.087)) | (rad<.295)
        if level<=5 or (level==6 and wear>.59):
            include(lon,lat,1.21*r+step)
    if level in (6,7):
        # Give both sides of each long scarp several rows of edge loops.
        for lon,lat,bearing,length,width,_ in SCARPS:
            near=(np.abs(x-lon)<.7)&(np.abs(y-lat)<.7)
            u,v=_local(lo[near],la[near],lon,lat,bearing)
            finer[near] |= (np.abs(u)<.63*length)&(np.abs(v)<1.1*width+.52*step)

    if level<=7:
        for lon,lat,r,f in MAPPED:
            include(lon,lat,1.4*r+step)
        for group in WORN_GROUPS:
            for lon,lat,r,*_ in group:
                include(lon,lat,1.83*r+step)
    for lon,lat,r,*_ in _secondaries():
        include(lon,lat,1.87*r+step*.78)
    return finer


def _fade(x):
    t=np.clip(x,0,1)
    return t*t*(3.-2.*t)


def _local(lon,lat,x,y,angle=0.):
    """Tangent coordinates in kilometres, axes rotated counterclockwise."""
    a=math.radians(angle)
    u=(lon-math.radians(x))*KM*math.cos(math.radians(y))
    v=(lat-math.radians(y))*KM
    return u*math.cos(a)+v*math.sin(a),v*math.cos(a)-u*math.sin(a)


def _rugged(x,y,scale,seed):
    """Isotropic sum of oblique waves. Seed changes the angle and phase."""
    rng=np.random.default_rng(seed)
    z=np.zeros_like(x)
    for j in range(9):
        phi=rng.uniform(0,math.tau)
        k=math.tau*rng.uniform(.34,1.3)/scale
        z+=np.sin(k*math.cos(phi)*x+k*math.sin(phi)*y+rng.uniform(0,math.tau))
    return z*.35


def _provinces(lo,la,ground):
    """Dusting left by old lava plains, then the return to broken uplands."""
    x,y=_local(lo,la,98,3)
    n=_rugged(x,y,19.,SEED)
    q=_rugged(x,y,12.,SEED+9)
    for lon,lat,a,b,bearing,tint,quiet in PROVINCES+ISLANDS:
        u,v=_local(lo,la,lon,lat,bearing)
        r2=((u+2.8*n)/a)**2+((v+1.75*q)/b)**2
        patch=np.exp(-r2)
        ground[:,0]+=tint*patch
        ground[:,1]*=1.-quiet*patch
    lon,lat,a,b,bearing=UPLAND
    u,v=_local(lo,la,lon,lat,bearing)
    ground[:,2]+=np.exp(-((u+3.*n)/a)**2-((v+2.*q)/b)**2)*(.8+.22*n)


def _breaks(lo,la,height,ground,step):
    """Interrupted transverse slopes with a short, steeper scarp face."""
    for i,(lon,lat,bearing,length,width,rise) in enumerate(SCARPS):
        x,y=_local(lo,la,lon,lat,bearing)
        # A broad margin for skew and slip beyond the ends of the fold.
        # Only expose these nearby vertices to the fine fracture field.
        idx=np.flatnonzero((np.abs(x)<.71*length)&(np.abs(y)<width*14.+9.))
        x,y=x[idx],y[idx]
        t=x/length
        stone=_rugged(x,y,3.65,SEED+121+i)
        ripple=_rugged(x,y,1.68,SEED+143+i)
        skew=(.0,1.,.31,.63,-.25)[i]
        slip=1.3*_fade((t-.08+.28*skew)*13.)*(1.-skew*.67)
        offset=y+5*t*t+slip+.30*np.sin(.57*x+1.1*i)+.18*stone
        offset+=.42*np.sin(.24*x-.7*i)+.19*np.sin(.34*x+.6*i)
        if i>=2:
            offset+=.168*stone+.5*np.cos(.54*x+i)
            offset+=1.35*_fade((t-.30)*7.)
            rise*=.81
        cross=offset/width
        ends=_fade((.60-np.abs(t))*4.)
        broken=ends*(1-.98*np.exp(-((t-.14+.36*skew)*12)**2))
        broken*=.64+.36*_fade(.55+.45*stone+.41*ripple)
        back=np.clip(cross,-12.,12.)
        bank=np.exp(-(back*np.where(cross<0,1.9,.6))**2)
        # Narrow, partly buried front and a broader back. Small rockfalls
        # break the top line. Only some of it exposes the paler substrate.
        crest=np.exp(-((cross+.08)/.29)**2)
        cut=np.exp(-((cross+.44)/.26)**2)
        shift=.74+1.4*t+.15*stone
        fold=np.exp(-((cross-shift)/.32)**2)*_fade((.25-t)*4)
        face=crest*(1.+.33*stone+.44*ripple)
        # A parallel section diverges from the main escarpment before
        # it is worn away, with rubble where the slope levels out below.
        fault=cross+.32+(1.5-skew*.71)*(t+.35)+.09*ripple
        edge=np.exp(-((fault-.07)/.24)**2)-.71*np.exp(-((fault+.21)/.31)**2)
        ledge=edge*_fade(.29+.31*stone-.28*ripple+.53*np.cos(9.5*t-1.62*i))
        height[idx]+=rise*broken*(bank+.42*face-.34*cut+.45*fold+.55*ledge)
        ground[idx,0]+=broken*(.009*bank+.035*face-.033*cut+.115*fold+.178*ledge)
        ground[idx,2]+=broken*bank*.8
        # Distance to edge, degree of exposure and distance along strike.
        use=(np.abs(t)<.70)&(np.abs(cross)<1.8)
        fresh=broken*_fade(.64+.43*stone+.39*ripple)*_fade(1.53-np.abs(cross))
        fresh*=(.65,.76,.64,.39,.63)[i]
        step[idx[use],0]=offset[use]*(1.2-.37*skew)
        step[idx[use],1]=fresh[use]
        step[idx[use],2]=x[use]+63*i


def _ejecta(lo,la,ground):
    for i,(lon,lat,angle,length,width,value) in enumerate(LOBES):
        x,y=_local(lo,la,lon,lat,angle)
        n=_rugged(x,y,8.,SEED+21+i)
        cross=(y+.71*n)/width
        run=np.clip(x/length,0.,1.)
        gain=_fade((x-4.)*.21)*(1.-_fade(run))
        ground[:,0]+=value*gain*np.exp(-cross**2)*(.91+.38*n)


def _rockfall(x,y,rho,seed,speck,blocks,notch):
    """A ragged contact between the head of the slide, the fan at its
    foot and the impact melt. Lengths are fractions of the local radius.
    """
    rubble=_rugged(x,y,.086,seed+14)
    shoal=_rugged(x,y,.45,seed+113)
    # Melt ponds against the lowest wall, shortened by intruding debris.
    margin=rho+.043*speck-.033*shoal+.013*blocks
    melt=_fade((.258-margin)*16.)
    pool=np.exp(-((margin-.21)/.029)**2)
    fragments=_fade(.54+.52*shoal+.52*blocks+.28*rubble)
    relief=.012*pool*fragments+.008*melt*blocks
    tint=melt*(.037+.24*fragments+.11*rubble+.05*blocks)
    tint+=.24*pool*fragments
    # Scalloped head scarp. Erosion exploits a discontinuity in the lip.
    crown=rho+.017*speck+.018*blocks+.007*rubble
    wall=_fade((crown-.54)*3.)*_fade((1.06-crown)*16.)
    rock=_fade(.54+.43*shoal-.34*speck+.27*blocks)
    terrace=np.exp(-((crown-.914)/.051)**2)*notch
    slide=np.exp(-((crown-.858)/.10)**2)*rock
    spoil=np.exp(-((crown-.554)/.17)**2)*rock
    relief+=.016*terrace-.025*slide+.014*spoil
    relief+=wall*(.013*blocks+.008*rubble)
    tint+=wall*(.104*blocks+.073*rubble+.094*shoal)
    tint+=.19*terrace*fragments-.12*slide+.11*spoil
    return relief,tint


def _bowl(lo,la,height,ground,wall,seed,lon,lat,r,fresh,aspect=1.,angle=0.,slump_info=None):
    """Shape one depression. Heights of measured bowls receive only a
    short-wavelength residual. Small secondaries cut older rims and fines.
    """
    mapped=slump_info is not None
    dx=(lo-math.radians(lon))*KM*math.cos(math.radians(lat))
    dy=(la-math.radians(lat))*KM
    mask=np.flatnonzero((np.abs(dx)<2.5*r)&(np.abs(dy)<2.5*r))
    x,y=_local(lo[mask],la[mask],lon,lat,angle)
    x=x/r
    y=y/(r*aspect)
    theta=np.arctan2(y,x)
    rng=np.random.default_rng(seed)
    phases=rng.uniform(0.,math.tau,6)
    def distort(k):
        return np.cos(k*theta+phases[k%6])
    wave=.022*distort(3)+.014*distort(7)+.011*distort(13)+.012*distort(5)
    rho=np.sqrt(x*x+y*y)*(1+wave*(1.63-.77*fresh))
    speck=_rugged(x,y,.33,seed+500)
    apron=_fade((1.85-rho)*1.5)
    flanks=_fade((rho-.18)*2.4)*_fade((1.42-rho)*2.7)
    crest=np.exp(-((rho-1.)/(.24-.112*fresh))**2)
    soil=np.exp(-((rho-.20)*2.65)**2)
    # A steeper, crumbly shelf below the angular top edge.
    cut=np.exp(-((rho-.615)*4.8)**2)
    sand=np.exp(-((rho-1.16)*1.94)**2)
    notch=.74+.19*distort(4)+.11*distort(11)+.09*distort(19)
    sector=.5+.27*distort(1)+.22*distort(2)+.12*distort(5)
    if mapped:
        # Preserve the measured cavity. Accumulate fragments on the
        # centre floor, at the foot of the wall and along its lip.
        base_offset=np.interp(rho,(0.,.20,.36,.57,.89,1.,1.23,1.64),
                              (0.,-.019,-.031,-.018,.015,.024,0.,0.))
        dh=base_offset+.016*crest*notch+.006*speck*flanks
        dh+=.38*wave*flanks
        # Broken shelf at the inner crest and a low, fractured melt pool.
        blocks=_rugged(x,y,.139,seed+602)
        slips,deposit=_rockfall(x,y,rho,seed,speck,blocks,notch)
        dh+=slips
        dh+=.010*flanks*cut*blocks
        slide_side=np.cos(theta-math.radians(slump_info[0]))
        ground[mask,0]+=fresh*deposit*(.80-.29*slide_side)
        # Older slumped wall. A tongue of material spills onto the floor.
        if fresh<.65:
            fall=_fade((.68-slide_side)*1.32+.31*speck-.42)
            band=rho+.048*blocks+.06*speck-.1*distort(5)
            edge=np.exp(-((band-.624)*4.1)**2)*fall
            dh+=edge*(.019+.009*blocks)-.023*fall*crest
            ground[mask,0]+=edge*(.151+.112*blocks+.09*speck)
        dh+=.004*_rugged(x,y,.135,seed+133)*flanks
    else:
        profile=_fade((rho-.046)/(1.04-.09*fresh))
        dh=(profile-1)*.36+notch*crest*.071+apron*.021*profile
        dh+=flanks*.011*speck
    height[mask]+=dh*r*1000*fresh
    # Broken substrate on one side, very fine, brighter mass wasting
    # on the other. Vary the direction of the runs from basin to basin.
    if mapped:
        direction,swing=slump_info
    else:
        direction,swing=170.+rng.normal(0.,36.),.18
    slump=np.cos(theta-math.radians(direction)+.12*distort(5))
    runoff=np.exp(-((rho-.68)*2.53)**4)*flanks
    fan=(slump+.09*distort(10)+.064*speck)
    ground[mask,0]+=fresh*swing*runoff*(fan+.125)
    # Breccia floor, fresh wall, then streaks of immature high-albedo dust.
    edge_tint=(.014 if mapped else .189)*notch*crest
    apron_tint=(.018 if mapped else .102)*(.35+.52*notch+.75*sector)*sand
    scar=-.157*soil+edge_tint+apron_tint-.047*cut+.056*flanks*speck
    ground[mask,0]+=scar*fresh*(.41 if mapped else 1.)
    ground[mask,1]*=1.-_fade((1.32-rho)*3.8)*.86*fresh
    ground[mask,2]+=flanks*fresh*.65
    if not mapped:
        # A separate excavation cuts through the old relief. Resolve the
        # crest between vertices with the same wall section as a large
        # crater. Collapse one side and leave bare stone on the other.
        crown=np.exp(-((rho-.88-.04*speck)/.155)**2)
        rock=_fade(.67+.41*distort(2)-.52*speck)
        overhang=.18*rock*(crest-.91*crown)
        ground[mask,0]+=fresh*(overhang+.16*flanks*fan+.04*sand)
    if mapped or (fresh>.36 and r>.53):
        # Coordinates on mapped slopes and resolved smaller impacts. Retain a collar outside
        # the active area to keep interpolation continuous at its edge.
        use=rho<(2.32 if mapped else 1.72)
        idx=mask[use]
        fac=(1+wave*(1.63-.77*fresh))[use]
        phase=phases[1]
        wall[idx,0]=(x[use]*math.cos(phase)+y[use]*math.sin(phase))*fac
        wall[idx,1]=(y[use]*math.cos(phase)-x[use]*math.sin(phase))*fac
        age=fresh**1.65*(.92-.56*fan[use]*flanks[use])
        if mapped:
            if fresh<.65:
                age*=1.-.4*fall[use]
            wall[idx,2]=age*_fade((1.96-rho[use])*3.)
        else:
            wall[idx,2]=age*.92*_fade((1.31-rho[use])*5.2)


def _complex_floor(x,y,d,angle,r,rock,ridge,seed):
    """A flat impact melt sheet between a low central rise and blocks
    stepped down into the pit. Vary throw along strike, bury the lower
    edges of the older terraces in slides extending out onto the floor.
    """
    fracture=_rugged(x,y,.113,seed+101)
    chip=_rugged(x,y,.062,seed+13)
    relief, stain=np.zeros_like(x),np.zeros_like(y)
    for i,(radius,az,span,width,throw) in enumerate(BENCHES):
        phi=angle-math.radians(az)
        reach=math.radians(span)
        side=np.sin(phi)/reach
        along=_fade((np.cos(phi)-math.cos(reach))/(1.-math.cos(reach))+.18*rock)
        along*=.81+.21*rock+.12*fracture
        # The blocks rotate inwards below the head scarp.
        trace=d-radius+.023*rock+.013*fracture+.007*chip
        trace+=.076*side**2+.056*side*math.cos(i*2.78)
        t=trace/width
        slab=np.exp(-((t-.20)/.94)**2)
        exposed=np.exp(-((t+.33)/.40)**2)
        cut=np.exp(-((t-.99)/.52)**2)
        toe=np.exp(-((t+1.35)/.88)**2)
        relief+=throw*along*(slab-.79*cut+.34*toe+.27*chip*slab)
        stain+=along*(.44*exposed-.39*cut+.26*toe+.17*chip*slab)
    # Fragmented light rock in the inner floor, partly buried by melt.
    for u,v,a,b,height in MASSIFS:
        dist=np.hypot((x*r-u+.32*rock)/a,(y*r-v+.18*fracture)/b)
        mass=_fade(1.54-dist+.14*chip)
        relief+=mass*height*(.72+.27*fracture+.19*chip)
        stain+=mass*(.28+.21*chip+.14*fracture)
    wall=_fade((1.05-d)*13.)*_fade((d-.47)*6.)
    relief+=wall*(49.*chip+83.*fracture)
    stain+=wall*(.089*chip+.057*fracture)
    return relief,stain


def _summits(x,y):
    """Sub-grid fracture along the upthrust blocks on the melt floor.
    Positions in km. The broad rise is already present in the DEM.
    """
    fault=_rugged(x,y,.76,SEED+2318)
    grit=_rugged(x,y,.46,SEED+2320)
    toe=_rugged(x,y,1.25,SEED+2327)
    z=np.zeros_like(x)
    tone=np.zeros_like(x)
    for u,v,axis,a,b,rise in (
        (1.17,-.31,57.,1.82,.68,457.), (.61,.42,31.,1.12,.61,249.),
        (-1.65,-1.14,22.,1.46,.55,305.), (1.20,1.74,155.,.86,.61,178.),
        (2.72,-.83,21.,1.28,.54,164.)):
        angle=math.radians(axis)
        c,s=math.cos(angle),math.sin(angle)
        along=((x-u)*c+(y-v)*s)/a
        cross=((y-v)*c-(x-u)*s)/b
        t=cross+.10*toe+.047*fault-.17*along
        # Jagged arris dividing two unequal slopes. Distinct shoulders,
        # with a short run of fresh stone below the crest on one side.
        rho=.48*np.hypot(t,along)+.52*np.maximum(np.abs(t),np.abs(along))
        rock=np.maximum(0.,1.+.083*fault+.037*grit-rho)
        peak=rise*rock*(1.-.29*along)
        crystal=_fade(.68+.26*grit+.64*toe+.34*fault)
        scree=_fade((1.3-rho)*2.6)
        top=_fade((.47-np.abs(t))*5.)
        seam=(.33+.74*crystal)*top
        face=seam+.16*toe+.12*fault-.23*t-.24
        exposed=scree*(.16+.84*_fade((1.31-np.abs(along))*2.))
        tone+=face*exposed
        z=np.maximum(z,peak)
    return z,tone


def _basin(lo,la,h,ground,wall,step,seed,lon,lat,r,wear,azimuth):
    """Large, obliquely seen basins. The DEM supplies floor and wall slopes.
    A few interrupted arcs and slides break the skyline of their inside lip.
    """
    rng=np.random.default_rng(seed)
    phase=rng.uniform(0.,math.tau)
    dx=(lo-math.radians(lon))*KM*math.cos(math.radians(lat))
    dy=(la-math.radians(lat))*KM
    idx=np.flatnonzero((np.abs(dx)<2.2*r)&(np.abs(dy)<2.2*r))
    x=dx[idx]/r
    y=dy[idx]/r
    angle=np.arctan2(y,x)
    rock=_rugged(x,y,.26,seed+1100)
    ridge=_rugged(x,y,.63,seed+1089)
    ripple=1.+.017*np.sin(4.*angle+phase)+.012*np.cos(9.*angle-2*phase)+.011*rock
    d=np.hypot(x,y)*ripple
    rim=np.exp(-((d-.961)*12.)**2)
    interior=_fade((d-.46)*4.4)*_fade((1.08-d)*5.8)
    slump=np.cos(angle-math.radians(azimuth)+.17*ridge)
    talus=np.exp(-((d-.71-.032*ridge)*21.)**2)
    bed=_fade((.792-d)*4.)
    fragmented=_fade(.75+.55*ridge+.35*rock)
    # Shallow terraces, partly collapsed into a fan on the floor.
    gouge=np.exp(-((d-.85+.023*rock)*25.)**2)
    toe=np.exp(-((d-.527-.046*rock)*16.)**2)
    cracks=_rugged(x,y,.14,seed+1092)
    shear=(.54+np.sin(7*angle+phase+.68*ridge))*.6
    streaks=np.cos(33.*angle+.24*rock+phase)*(.3+np.sin(4.*angle))
    slump_bed=fragmented*(79.*toe-128.*gouge*shear-111.*talus)
    # Part of the lip has broken away. Follow it down to the wide,
    # smooth floor with dark outcrops and bright arcs of exposed rock.
    fracture=.941+.016*np.sin(12.*angle)+.013*cracks+.01*ridge
    bias=np.clip(.79-.36*slump+.16*ridge,.35,1.20)
    crest=np.exp(-((d-fracture)*24.)**2)
    breach=np.exp(-((d-fracture+.062)*19.)**2)
    shelf=np.exp(-((d-.69+.023*rock)*25.)**2)
    rubble=fragmented*(223.*shelf-95.*breach)
    h[idx]+=wear*(rim*(121.+92*ridge)+crest*145.+rubble+
                  interior*(96.*rock+64.*cracks+1.54*slump_bed))
    # Exposed mineral bands at breaks of slope, with darker impact melt
    # beyond the crumbled foot of the wall.
    slide=_fade(.44+.37*ridge+.32*rock)
    bank=np.exp(-((d-.553+.03*ridge+.009*cracks)*24.)**2)
    tint=interior*(slump*.286+.077*rock-.128*talus*fragmented)+.061*rim
    tint+=interior*(.096*cracks-.175*gouge*fragmented+.069*streaks)
    tint+=rim*(.043*ridge+.065*cracks)+.11*toe*fragmented
    tint+=bias*(.183*crest-.133*breach+.241*shelf*fragmented)
    tint+=slide*(.195*bank+.178*toe+.091*cracks*interior)
    tint+=.074*interior+.035*bed*rock+.026*bed*cracks
    low=_fade((.69-d)*6.)
    edge=_fade((d-.39)*7.)
    # Discontinuous dark runs into the foot of a collapsed wall.
    tint-=low*(.153*edge+.091*_fade(-slump+.14*rock))
    if wear<=.8 and r>=13. and lat<11.:
        # Slipping sections of the inner wall throw a few steps of rock
        # across the smooth melt. Uplifts survive only in the deeper basins.
        u=x*math.cos(phase)+y*math.sin(phase)
        v=y*math.cos(phase)-x*math.sin(phase)
        phi=np.arctan2(v,u)
        exposed=_fade(.35+.52*ridge+.3*cracks+.7*np.cos(phi*3.+phase))
        collapse,block=_complex_floor(u,v,d,phi,r,rock,ridge,seed)
        fraction=(.34+.86*wear)*exposed
        h[idx]+=collapse*fraction
        tint+=block*fraction*1.38
        ground[idx,1]*=1.-.42*bed*exposed
    if wear>.8:
        extra,exposure=_complex_floor(x,y,d,angle,r,rock,ridge,seed)
        peaks,stone=_summits(x*r,y*r)
        h[idx]+=extra+peaks
        tint+=exposure+.94*stone-.105*bed+.06*interior
        ground[idx,1]*=1.-.43*bed
        # The high Sun leaves a very short dark band below a broken crest.
        tint+=bias*(.16*crest-.17*breach)*(.87+.38*rock)
        # Cones of fallen material encroach on the ponded floor.
        toe_level=d-.515+.032*ridge+.067*rock+.018*cracks
        tint+=.15*interior*_fade(.4+.8*slump-.24*rock)
        tint+=.20*np.exp(-((toe_level-.044)*14.)**2)*slide
        tint-=.16*np.exp(-((toe_level+.037)*27.)**2)*slide
        # An interrupted seam of exposed pale substrate on the lip.
        runs=_fade(.48-.48*slump+.21*ridge+.13*rock)
        tint+=runs*(.29*crest-.094*breach-.024*interior)
    # Older terraces have lost their high-contrast fines. Retain
    # their projected depth and broken outline against the melt.
    patina=.60 if wear>.8 else 1.
    ground[idx,0]+=wear*patina*(tint-.215*bed)
    face=rim*wear*patina*bias*(.27+.58*fragmented)
    ok=(face>step[idx,1]) | ((step[idx,1]==0.) & (np.abs(d-fracture)*r<4.8))
    step[idx[ok],0]=((d-fracture)*r*.842)[ok]
    step[idx[ok],1]=face[ok]
    step[idx[ok],2]=(r*(x*math.cos(phase)+y*math.sin(phase)))[ok]
    ground[idx,1]*=1.-wear*(.73*interior+.12*bed)
    ground[idx,2]+=wear*(interior*1.07+.66*rim)
    active=wear*interior*.89
    if wear>.8:
        active=wear*patina*_fade((1.21-d)*6.)*(.4+.68*interior)
    ok=(active>wall[idx,2]) | ((wall[idx,2]==0.) & (d<1.44))
    wall[idx[ok],0]=((x*math.cos(phase)+y*math.sin(phase))*ripple)[ok]
    wall[idx[ok],1]=((y*math.cos(phase)-x*math.sin(phase))*ripple)[ok]
    wall[idx[ok],2]=active[ok]


# Radius and mean ray length (radii), light material and prevailing throw.
# Unresolved hummocks and ray patterns are reconstructions. Deposit lives
# in the measured terrain, independent of the light or camera direction.
APRONS=(
    (116.938,-7.690,8.63,4.1,.37,136.),
    (114.790,-5.860,16.08,3.1,.14,276.),
    (117.630,-3.953,7.0,4.3,.25,159.),
    (113.774,-8.394,10.70,3.6,.16,87.),
    (91.274,9.624,11.9,3.6,.21,110.),
    (94.526,8.481,10.55,4.3,.25,339.),
    (93.823,5.054,5.61,5.8,.365,70.),
    (91.45,7.69,6.22,3.8,.185,273.),
    (96.925,5.670,7.86,3.35,.19,185.),
    (98.303,1.520,6.82,4.35,.16,170.),
    (104.370,6.284,9.71,3.71,.22,75.),
    (98.130,.483,13.3,3.4,.132,283.),
    (102.876,-2.241,9.15,4.4,.27,173.),
    (117.14,-5.46,3.11,5.3,.37,311.),
    (94.664,4.684,2.18,4.9,.29,140.),
)


def _deposits(lo,la,ground):
    # Broad changes in soil maturity on the other side of the pass.
    south=np.flatnonzero((lo>1.77)&(lo<2.36)&(la<0.))
    x,y=_local(lo[south],la[south],116,-7)
    rock=_rugged(x,y,25.,SEED+144)
    dirt=_rugged(x,y,16.,SEED+174)
    stain=np.zeros_like(x)
    for lon,lat,a,b,az,value in (
        (114.4,-5.1,43,18,67,-.129), (117.1,-7.2,48,16,34,-.137),
        (117.9,-5.52,32,15,141,.107), (116.,-4.3,21,8,12,.077),
        (116.6,-10.75,26,60,20,.11), (119.2,-5.06,41,28,71,-.13),
        (112.8,-11.42,56,17,64,-.096), (114.7,-7.92,32,35,78,.09)):
        u,v=_local(lo[south],la[south],lon,lat,az)
        area=((u+3.*rock)/a)**2+((v+3.6*dirt)/b)**2
        take=np.flatnonzero(area<50.)
        stain[take]+=value*np.exp(-area[take])
    ground[south,0]+=stain

    for i,(lon,lat,r,length,gain,az) in enumerate(APRONS):
        seed=SEED+1571+i
        rng=np.random.default_rng(seed)
        window=1.32*r*length/KM
        mask=np.flatnonzero((np.abs(lo-math.radians(lon))<window*1.03)&
                            (np.abs(la-math.radians(lat))<window))
        u,v=_local(lo[mask],la[mask],lon,lat,az)
        x,y=u/r,v/r
        d=np.hypot(x,y)
        phi=np.arctan2(y,x)
        rock=_rugged(x,y,.98,seed+103)
        clumps=_rugged(x,y,.364,seed+321)
        apron=np.exp(-((d-1.03+.14*rock)/.48)**2)*(.35+.16*rock+.105*clumps)
        envelope=_fade((d-.66)*3.2)*_fade((1.3*length-d)*2.)
        fans=np.zeros_like(x)
        for j in range(rng.integers(8,16)):
            angle=rng.uniform(-math.pi,math.pi)
            width=rng.uniform(.095,.286)
            extent=length*rng.uniform(.55,1.24)
            # Asymmetric throw. Break parts of a ray into detached islands.
            cross=(np.sin(phi-angle)*d+.071*rock+.038*clumps)
            lateral=np.exp(-(cross/width)**2)
            strength=rng.uniform(.34,1.15)*(.9+.41*math.cos(angle))
            spacing=4.63+2.71*math.sin(j*4.13+seed)
            lobe=np.sin(d*spacing+j+.91*clumps+.4*rock)
            chain=_fade(.61+.48*rock+.53*clumps+.39*lobe)
            fan=lateral*_fade((extent-d)*1.2)*_fade(np.cos(phi-angle))
            fans+=strength*fan*(.28+.86*chain)/np.maximum(.7,d-.25)
        # The younger impacts retain detached streaks well outside the
        # ordinary continuous blanket. Keep the base of each fan subdued.
        fresh=_fade((gain-.145)/.134)
        islands=_fade(.66+1.14*clumps+.65*rock)
        far=_fade((d-1.12)*1.78)
        ejecta=gain*envelope*(apron+fans*(1.+1.58*fresh*far*islands))
        ground[mask,0]+=ejecta
        ground[mask,1]*=1.-.47*np.clip(ejecta,0,1)
        ground[mask,2]+=.85*ejecta


def _facies(lon,lat,height):
    """Physical additions occupy the close survey region only."""
    ground=np.ones((len(lon),3),dtype=np.float32)
    ground[:,2]=0.
    walls=np.zeros_like(ground)
    steps=np.zeros_like(ground)
    mask=(lon>math.radians(87))&(lon<math.radians(110))&(np.abs(lat)<math.radians(14))
    mask|=(np.abs(lon-math.radians(117.14))<.011)&(np.abs(lat+math.radians(5.46))<.012)
    lo,la,h=lon[mask],lat[mask],height[mask]
    g,w=ground[mask],walls[mask]
    _provinces(lo,la,g)
    detail=steps[mask]
    _breaks(lo,la,h,g,detail)
    steps[mask]=detail
    _ejecta(lo,la,g)
    for i,params in enumerate(MAPPED):
        _bowl(lo,la,h,g,w,SEED+i,*params,slump_info=SLUMPS[i])
    for i,group in enumerate(WORN_GROUPS):
        for j,params in enumerate(group):
            _bowl(lo,la,h,g,w,SEED+100+2*i+j,*params)
    for i,params in enumerate(_secondaries()):
        _bowl(lo,la,h,g,w,SEED+200+i,*params)
    ground[mask]=g
    walls[mask]=w
    height[mask]=h
    for i,basin in enumerate(BASINS):
        _basin(lon,lat,height,ground,walls,steps,SEED+1001+i,*basin)
    _deposits(lon,lat,ground)
    return ground,walls,steps


def _relief(globe,image):
    mesh=globe.data
    was=len(mesh.polygons)
    values=_values(image)
    views=list(_surveys(globe))
    ridges=_high_ridges(views,values)
    for reach in COVERAGE:
        lon,lat,loops,starts=_lattice(*_cells(views,ridges,reach))
        if len(starts)-was<=BUDGET:
            break
    else:
        raise ValueError('Lunar relief refinement exceeds the agreed budget')
    height=_dem(values,lon,lat)
    # High crests reveal a metre or two of relief per hundred metres of
    # run, with more broken rock in the highlands. Use terrain coordinates
    # beyond the nearest relief. No per-frame triangulation or noise seed.
    far=np.flatnonzero((lon>1.12)&(lon<2.48)&(np.abs(lat)<.44))
    x,y=lon[far]*KM,lat[far]*KM
    dist=np.full(len(far),1e4)
    directions=_sphere(lon[far],lat[far])
    for _,k,*_ in views:
        cx,cy,cz=(directions-k).T
        dist=np.minimum(dist,KM*np.sqrt(cx*cx+cy*cy+cz*cz))
    use=dist>360.
    x,y=x[use],y[use]
    back=_fade((dist[use]-360.)/100.)
    high=_fade((height[far[use]]+3600.)/5600.)
    crack=_rugged(x,y,5.2,SEED+527)
    block=_rugged(x,y,2.35,SEED+549)
    shelf=_rugged(x,y,11.35,SEED+555)
    height[far[use]]+=back*(.75+.43*high)*(102*crack+46*block+90*shelf)
    terrain,walls,steps=_facies(lon,lat,height)
    verts=_sphere(lon,lat)*(R+height)[:,None]
    mesh.clear_geometry()
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set('co',verts.astype(np.float32).ravel())
    mesh.loops.add(len(loops))
    mesh.loops.foreach_set('vertex_index',loops)
    mesh.polygons.add(len(starts))
    mesh.polygons.foreach_set('loop_start',starts)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(starts),bool))
    mesh.update(calc_edges=True)
    for attr,values in ((TERRAIN_ATTR,terrain),(WALL_ATTR,walls),(STEP_ATTR,steps)):
        layer=mesh.attributes.new(attr,'FLOAT_VECTOR','POINT')
        layer.data.foreach_set('vector',values.ravel())
    print('MOON measured surface: %d faces (%+d), %d km close field'
          %(len(starts),len(starts)-was,reach))


class Graph:
    """Lay out the vector and scalar operations of a shader from left to right."""
    def __init__(self, tree):
        self.tree = tree
        self.rows = {}

    def node(self, kind, x, label=''):
        n = self.tree.nodes.new('ShaderNode' + kind)
        row = self.rows.get(x, 0)
        n.location = (x*230, -row*375)
        self.rows[x] = row+1
        if label:
            n.label = label
        n.name = 'MOON_' + (label or kind)
        return n

    def put(self, n, slot, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, n.inputs[slot])
        else:
            n.inputs[slot].default_value = value

    def math(self, op, x, a, b=None, c=None, clamp=False):
        n = self.node('Math', x)
        n.operation = op
        n.use_clamp = clamp
        for i,t in enumerate((a,b,c)):
            if t is not None:
                self.put(n, i, t)
        return n.outputs[0]

    def vec(self, op, x, a, b=None):
        n = self.node('VectorMath', x)
        n.operation = op
        self.put(n,0,a)
        if b is not None:
            self.put(n,'Scale' if op=='SCALE' else 1,b)
        return n.outputs[1 if op in ('DOT_PRODUCT','LENGTH') else 0]

    def xyz(self, x, a, b, c=0.):
        n = self.node('CombineXYZ', x)
        for i,t in enumerate((a,b,c)):
            self.put(n,i,t)
        return n.outputs[0]

    def split(self, x, a):
        n = self.node('SeparateXYZ', x)
        self.put(n,0,a)
        return tuple(n.outputs)

    def noise(self,x,coords,scale,detail,rough=.54,label=''):
        n = self.node('TexNoise',x,label)
        n.noise_dimensions = '2D'
        self.put(n, 'Vector', coords)
        self.put(n, 'Scale', scale)
        self.put(n, 'Detail', detail)
        self.put(n, 'Roughness', rough)
        return n.outputs

    def remap(self,x,t,lo,hi,a,b):
        n = self.node('MapRange',x)
        for i,val in enumerate((t,lo,hi,a,b)):
            self.put(n,i,val)
        return n.outputs[0]


def _profile(g,col,label,dist,table,curve='B_SPLINE'):
    extent=table[-1][0]
    n=g.node('ValToRGB',col,label)
    ramp=n.color_ramp
    ramp.interpolation=curve
    ramp.elements.remove(ramp.elements[1])
    for i,(t,r,s,b) in enumerate(table):
        pt=ramp.elements.new(t/extent) if i else ramp.elements[0]
        pt.color=(r,s,b,1.)
    g.put(n,0,g.math('MULTIPLY',col-1,dist,1./extent))
    return n.outputs[0]


def _impact_profile():
    """Sub-grid relief. Return the local slope analytically.

    Finite differences of a bump texture only a few hundred metres wide
    can vanish at a radius of 1,737,400 m. A section through the bowl
    gives a stable normal even in the reflection in a strip of foil.
    """
    tree = bpy.data.node_groups.new('MOON_Eroded simple impact','ShaderNodeTree')
    for direction,label,kind in (
            ('INPUT','Field','Vector'),('INPUT','Strength','Float'),
            ('INPUT','Fines','Float'),('INPUT','Sight tangent','Vector'),
            ('OUTPUT','Slope','Vector'),('OUTPUT','Deposit','Float'),
            ('OUTPUT','Surviving pits','Float')):
        tree.interface.new_socket(name=label, in_out=direction, socket_type='NodeSocket'+kind)
    start,end = tree.nodes.new('NodeGroupInput'),tree.nodes.new('NodeGroupOutput')
    start.name,end.name='MOON_Impact field','MOON_Impact response'
    start.location=(-450,0)
    end.location=(9000,0)
    g=Graph(tree)
    m,v=g.math,g.vec
    xy,strength,fines = start.outputs[0:3]
    warp=g.noise(0,xy,3.79,2.75,.57,'Slumped banks')['Color']
    skew=v('SCALE',2,v('SUBTRACT',1,warp,(.5,.5,.5)),.068)
    q=v('ADD',3,xy,skew)
    vor=g.node('TexVoronoi',4,'Scattered impact centres')
    vor.voronoi_dimensions='2D'
    vor.feature='F1'
    g.put(vor,'Scale',1.)
    g.put(vor,'Vector',q)
    g.put(vor,'Randomness',1.)
    # Restrain a pit beside its nearest neighbour. Overlaps are formed
    # by other ages of excavation, never a vertical Voronoi bisector.
    near=g.node('TexVoronoi',5,'Room for a continuous apron')
    near.voronoi_dimensions='2D'
    near.feature='F2'
    g.put(near,'Scale',1.)
    g.put(near,'Vector',vor.outputs['Position'])
    a,b,c=g.split(5,vor.outputs['Color'])
    # Bias toward small impacts. Vary erosion independently of diameter.
    radius=m('MULTIPLY_ADD',7,m('POWER',6,a,2.37),.193,.066)
    radius=m('MINIMUM',7,radius,m('MULTIPLY',6,near.outputs['Distance'],.305))
    age=m('MULTIPLY_ADD',7,m('POWER',6,b,1.64),.824,.187)
    rel=v('MULTIPLY',6,v('SUBTRACT',5,q,vor.outputs['Position']),(1,1,0))
    d=m('DIVIDE',8,vor.outputs['Distance'],radius)
    mag=m('MULTIPLY',9,strength,age)
    # Intersect the ray below the rim with a paraboloid. In units of
    # crest radius, p is the hit on the lip plane, k is the traverse
    # over the full depth. t = 1 - |p - k*t|^2. A grazing view sees
    # the far wall over the near lip and very little of the floor.
    p=v('SCALE',8,rel,m('DIVIDE',7,1.,radius))
    depth=m('MINIMUM',10,.393,m('MULTIPLY',10,mag,.359))
    k=v('SCALE',11,start.outputs[3],depth)
    aa=m('MAXIMUM',13,.0001,v('DOT_PRODUCT',12,k,k))
    bb=m('SUBTRACT',13,v('DOT_PRODUCT',12,p,k),.5)
    cc=m('MULTIPLY_ADD',12,d,m('MULTIPLY',11,d,-1.),1.,clamp=True)
    dd=m('MULTIPLY_ADD',14,bb,bb,m('MULTIPLY',13,aa,cc))
    t=m('DIVIDE',17,m('ADD',16,bb,m('SQRT',15,dd)),aa)
    window=g.remap(15,d,.958,.993,1.,0.)
    travel=m('MULTIPLY',18,t,window)
    bank=v('SUBTRACT',20,p,v('SCALE',19,k,travel))
    outward=v('NORMALIZE',21,bank)
    projected=v('LENGTH',21,bank)
    sample=_profile(g,23,'Floor / wall / rim / apron',projected,SECTION)
    ds,plume,basin=g.split(24,sample)
    slope=m('MULTIPLY',27,m('MULTIPLY_ADD',26,ds,2.08,-1.04),mag)
    g.put(end,0,v('SCALE',28,outward,slope))
    # Where later gardening has not yet destroyed the rays, scatter the
    # lighter fines farther than the rocky rim. Clip the apron smoothly
    # before the nearest bisector. No light is emitted by this material.
    fresh=g.remap(22,c,.864,.998,.0,1.47)
    shift=v('ADD',23,outward,v('SCALE',22,vor.outputs['Position'],.61))
    cord=v('ADD',24,shift,v('SCALE',23,rel,1.59))
    tufts=g.noise(25,cord,3.81,2,.57,'Broken ejecta')[0]
    streak=g.remap(26,tufts,.27,.69,.50,1.28)
    # Scatter rays in separated downrange lobes. Allow bare sectors
    # between them and detached islands of pale debris farther out.
    lobes=g.noise(24,shift,1.01,1.96,.52,'Gaps between fans')[0]
    fans=g.remap(25,lobes,.41,.687,.0,1.54)
    pale=g.remap(24,g.split(23,warp)[2],.33,.674,.12,1.33)
    rays=m('MULTIPLY',27,fans,m('MULTIPLY',26,streak,pale))
    # Different ages of exposed material. Most rings dull back to
    # their surroundings. Leave a few young, broad, asymmetric bright fans.
    limit=m('MULTIPLY',21,near.outputs['Distance'],.483)
    reach=m('MINIMUM',24,limit,m('MULTIPLY',23,radius,3.1))
    extent=m('DIVIDE',25,vor.outputs['Distance'],reach)
    skirt=g.remap(26,extent,.24,1.,1.,0.)
    cut=g.remap(26,d,.44,1.16,.0,1.)
    halo=m('MULTIPLY',28,m('MULTIPLY',27,skirt,cut),.65)
    ejected=m('MULTIPLY',29,m('MULTIPLY_ADD',29,plume,.39,halo),rays)
    # Pale fragments land on parts of the lip and also in the pit.
    # Smallest events scatter their material over the entire footprint.
    scatter=m('MULTIPLY_ADD',28,pale,.62,.36)
    mist=m('MULTIPLY',29,skirt,scatter)
    fines_band=m('MULTIPLY_ADD',30,mist,fines,m('MULTIPLY',28,plume,.207))
    lip=m('MULTIPLY',29,plume,m('MULTIPLY_ADD',28,pale,.235,.053))
    dust=m('MULTIPLY_ADD',31,m('ADD',30,ejected,fines_band),fresh,lip)
    # Bright impact melt confined to part of the floor. One bank is
    # typically steeper, exposing discontinuous outcrops along that side.
    rough=g.remap(25,g.split(24,warp)[0],.27,.72,-.344,.368)
    melt=g.remap(25,projected,.106,.40,.267,0.)
    face=m('MULTIPLY',27,rough,g.remap(26,d,.06,.48,.25,1.))
    streaks=m('MULTIPLY_ADD',28,streak,.158,-.145)
    # Exposed rock on short sections of the upper wall, broken only
    # on the scale of the pit itself. Let lower, old slopes remain smooth.
    stone=g.noise(25,q,26.,1.75,.56,'Fragments on the rim')[0]
    facets=g.remap(26,stone,.327,.675,-.36,.36)
    location=m('ABSOLUTE',26,m('SUBTRACT',25,projected,.78))
    debris=m('MULTIPLY',28,g.remap(27,location,.043,.36,1.,0.),facets)
    blocks=m('ADD',29,m('ADD',28,face,streaks),debris)
    exposure=m('MULTIPLY_ADD',29,fresh,.71,.35)
    inside=m('MULTIPLY_ADD',30,exposure,m('ADD',30,blocks,melt),-.091)
    floor=m('MULTIPLY',31,basin,inside)
    g.put(end,1,m('MULTIPLY',33,mag,m('ADD',32,dust,floor)))
    # Restrict subsequent detail in the latest, most intact excavations.
    burial=g.remap(12,d,.91,1.50,.98,0.)
    scar=g.remap(13,age,.31,.88,.05,1.)
    buried=m('MULTIPLY',14,burial,m('MULTIPLY',13,m('MULTIPLY_ADD',12,fresh,.526,.39),scar))
    g.put(end,2,m('SUBTRACT',15,1.,buried))
    return tree


def _coordinates(g,tc):
    """Longitude/latitude in km. No seam or pole in this equatorial sector."""
    local=g.vec('NORMALIZE',-27,tc)
    x,y,z=g.split(-26,local)
    east=g.math('ARCTAN2',-25,y,x)
    north=g.math('ARCSINE',-25,z)
    return g.vec('SCALE',-23,g.xyz(-24,east,north),KM)


def _outcrops(g,p,rho,stone,gravel):
    """Bedding planes exposed at irregular heights within the same
    wall. Short bright steps on the exposed face and dark fractured
    rock just below each one. Bury sections under fine debris.
    """
    m=g.math
    strata,cover,_=g.split(-20,g.noise(-21,p,3.83,3.33,.53,'Faulted blocks')[1])
    crag=g.noise(-21,p,55.,1,.57,'Broken rock faces')[0]
    corrugation=m('MULTIPLY_ADD',-18,strata,.35,-.175)
    bent=m('ADD',-17,rho,corrugation)
    t=m('MULTIPLY_ADD',-16,gravel,.05,m('SUBTRACT',-17,bent,.025))
    # A succession of raised ledges, with softer lower slopes.
    contour=_profile(g,-14,'Stepped rock faces',t,STRATA,'LINEAR')
    ledge=m('MULTIPLY_ADD',-12,g.split(-13,contour)[0],1.18,-.59)
    dust=m('MULTIPLY_ADD',-17,stone,.42,cover)
    mask=g.remap(-16,dust,.54,.87,.0,1.)
    rubble=g.remap(-17,crag,.35,.65,-.17,.17)
    shelf=m('ADD',-11,ledge,rubble)
    return m('MULTIPLY',-10,shelf,mask)


def _slides(g):
    """Broken bedrock, radial chutes and coalesced impact melt, on the
    surveyed bowls only. Dust sliding in and dust thrown out share radii.
    """
    v,m=g.vec,g.math
    a=g.node('Attribute',-25,'Local radial coordinates')
    a.attribute_name=WALL_ATTR
    xy=a.outputs['Vector']
    _,_,active=g.split(-24,xy)
    p=v('MULTIPLY',-24,xy,(1.,1.,0.))
    # Stretch the coordinate across the wall, compress it along the radius.
    d=v('NORMALIZE',-23,p)
    scale=v('SCALE',-23,p,.31)
    bank=v('ADD',-22,d,scale)
    scour=g.noise(-21,bank,12.1,3.1,.58,'Fall lines')[0]
    debris=g.noise(-22,p,9.,3.4,.55,'Wall fragments')[0]
    gravel=g.noise(-22,p,30.,1.7,.64,'Loose talus')[0]
    dark=m('MULTIPLY_ADD',-20,debris,.566,-.283)
    small=m('MULTIPLY_ADD',-20,gravel,.48,-.24)
    silt=m('MULTIPLY_ADD',-20,scour,.405,-.2025)
    jitter=m('MULTIPLY_ADD',-21,debris,.094,-.047)
    rho=m('ADD',-20,v('LENGTH',-22,p),jitter)
    slope=_profile(g,-18,'Crater wall facies',rho,WALL_PROFILE)
    bed,fan,block=g.split(-17,slope)
    cover=m('MULTIPLY_ADD',-16,bed,1.70,-.85)
    rock=m('MULTIPLY',-16,block,m('ADD',-17,dark,small))
    # Upper scarps: thin, chalky steps above darker banks of immature
    # fragments. The fractured layer follows the distorted rim contour.
    terrace=m('ABSOLUTE',-19,m('SUBTRACT',-20,rho,.950))
    lip=g.remap(-18,terrace,.009,.035,.305,0.)
    fall=m('ABSOLUTE',-19,m('SUBTRACT',-20,rho,.898))
    band=g.remap(-18,fall,.012,.057,-.319,0.)
    exposed=g.remap(-18,scour,.36,.67,.17,1.34)
    seam=m('MULTIPLY',-16,m('ADD',-17,lip,band),exposed)
    flow=m('MULTIPLY_ADD',-15,fan,silt,seam)
    layer=m('ADD',-13,cover,m('ADD',-14,rock,flow))
    ledges=_outcrops(g,p,rho,debris,gravel)
    broken=m('MULTIPLY',-9,block,ledges)
    return m('MULTIPLY',-7,active,m('ADD',-8,layer,broken))


def _scarp_face(g):
    """Narrow fresh exposures on the folded slopes, eroded along strike."""
    m=g.math
    a=g.node('Attribute',-26,'Stratified scarp')
    a.attribute_name=STEP_ATTR
    cross,active,strike=g.split(-25,a.outputs['Vector'])
    uv=g.xyz(-24,cross,strike)
    flake=g.noise(-23,uv,2.71,3.68,.6,'Splintered ledge')['Color']
    stone,dust,bank=g.split(-22,flake)
    offset=m('MULTIPLY_ADD',-21,stone,.67,-.335)
    t=m('ADD',-20,cross,offset)
    # The pale rock breaks through in places. Darker debris at its foot.
    ridge=g.remap(-18,m('ABSOLUTE',-19,t),.036,.30,.45,0.)
    toe=m('ABSOLUTE',-18,m('ADD',-19,t,.36))
    below=g.remap(-17,toe,.04,.40,-.4,0.)
    cover=g.remap(-19,dust,.27,.67,.36,1.34)
    bank=m('MULTIPLY_ADD',-19,bank,2.2,-.071)
    texture=m('ADD',-15,m('MULTIPLY',-16,ridge,bank),m('MULTIPLY',-16,below,cover))
    return m('MULTIPLY',-14,texture,active)


def _regolith(g,xy,rough):
    """Rock flour: coarse mixing, brighter excavation, broken fines."""
    m=g.math
    mixed=g.noise(-21,xy,.042,5,.56,'Patchy highland bedrock')[0]
    speck=g.noise(-20,xy,.53,4,.56,'Weathered soil')[0]
    grit=g.noise(-19,xy,4.5,1,.55,'Kilometre fragments')[0]
    bed=m('MULTIPLY_ADD',-16,mixed,.119,.9405)
    dust=m('MULTIPLY_ADD',-16,speck,.33,-.165)
    fine=m('MULTIPLY_ADD',-16,grit,.224,-.112)
    intensity=m('MULTIPLY_ADD',-15,rough,.38,1.065)
    grain=m('MULTIPLY',-14,intensity,m('ADD',-15,dust,fine))
    return m('ADD',-13,bed,m('ADD',-14,grain,_scarp_face(g)))


def _small_pits(g,xy,geo,wear):
    v,m=g.vec,g.math
    pits=_impact_profile()
    delta=(0.,0.,0.)
    marks=0.
    mantle=g.noise(-21,xy,.0377,3.4,.49,'Partial burial')[0]
    grade=g.remap(-20,mantle,.295,.676,.435,1.36)
    weights=m('MULTIPLY',-19,grade,wear)
    # North in the original selenographic basis follows the relief object.
    axis=g.node('VectorTransform',-27,'Lunar north')
    axis.vector_type='VECTOR'
    axis.convert_from='OBJECT'
    axis.convert_to='WORLD'
    g.put(axis,0,(0,0,1))
    n0=geo.outputs['Normal']
    e=v('NORMALIZE',-24,v('CROSS_PRODUCT',-25,axis.outputs[0],n0))
    y=v('CROSS_PRODUCT',-23,n0,e)
    view=geo.outputs['Incoming']
    ray=g.xyz(-21,v('DOT_PRODUCT',-22,view,e),v('DOT_PRODUCT',-22,view,y))
    elev=v('DOT_PRODUCT',-22,view,n0)
    div=m('DIVIDE',-20,1.,m('MAXIMUM',-21,.138,elev))
    look=v('SCALE',-19,ray,div)
    for i,(step,a,b,k,fines) in enumerate(PIT_FAMILIES):
        local=v('ADD',-18,v('SCALE',-19,xy,1/step),(a,b,0.))
        n=g.node('Group',-17,'Simple impacts  %.2f km spacing'%step)
        n.node_tree=pits
        g.put(n,0,local)
        g.put(n,1,m('MULTIPLY',-18,k,weights))
        g.put(n,2,fines)
        g.put(n,3,look)
        delta=v('ADD',-13,delta,n.outputs[0])
        marks=m('ADD',-12,marks,n.outputs[1])
        if i+1<len(PIT_FAMILIES):
            weights=m('MULTIPLY',-16,weights,n.outputs[2])
    u,w,_=g.split(-11,delta)
    tangent=v('ADD',-8,v('SCALE',-9,e,u),v('SCALE',-9,y,w))
    normal=v('NORMALIZE',-6,v('ADD',-7,n0,tangent))
    # Broken material shadows itself in pits facing away from the Sun.
    # The Sun is high, so retain light except on the very steep banks.
    loss=v('DOT_PRODUCT',-4,v('SUBTRACT',-5,normal,n0),base.SUN_DIR)
    shade=g.remap(-3,loss,-.60,.13,-.167,.036)
    return normal,m('ADD',-2,marks,shade)


def _powder_scattering(g,normal,view):
    """Approximate a mix of Lambert and single scattering in porous soil.

    The diffuse closure supplies the incident cosine. Both primary and
    reflected rays see the same soil under the one fixed Sun.
    """
    v,m=g.vec,g.math
    mu=m('MAXIMUM',-4,v('DOT_PRODUCT',-5,normal,view),.0)
    mu0=m('MAXIMUM',-4,v('DOT_PRODUCT',-5,normal,base.SUN_DIR),.0)
    forward=v('DOT_PRODUCT',-5,view,base.SUN_DIR)
    phase=m('MULTIPLY_ADD',-4,forward,.85,.42)
    peak=g.remap(-3,forward,.83,1.,0.,.18)
    phase=m('MAXIMUM',-1,m('ADD',-2,phase,peak),.12)
    den=m('ADD',-2,.05,m('ADD',-3,mu,mu0))
    disk=m('ADD',0,.195,m('DIVIDE',-1,1.52,m('MAXIMUM',-1,.945,den)))
    return m('MULTIPLY',1,disk,phase)


def _surface(mat):
    """Retain both supplied maps and their geographic registration."""
    tree=mat.node_tree
    tex=[n for n in tree.nodes if n.type=='TEX_ENVIRONMENT']
    color=next(n for n in tex if n.image.name.endswith('.jpg'))
    height=next(n for n in tex if n.image.name.endswith('.tif'))
    for n in list(tree.nodes):
        if n not in tex:
            tree.nodes.remove(n)
    g=Graph(tree)
    m,v=g.math,g.vec
    tc=g.node('TexCoord',-28).outputs['Object']
    ray=v('NORMALIZE',-25,v('MULTIPLY',-26,tc,(1,-1,1)))
    for i,n in enumerate((color,height)):
        g.put(n,'Vector',ray)
        n.location=(-21*230,440+i*400)
        n.name='MOON_'+('Measured colour','Measured height')[i]
        n.interpolation='Cubic'
    xy=_coordinates(g,tc)
    geo=g.node('NewGeometry',-16)
    a=g.node('Attribute',-23,'Basins and debris')
    a.attribute_name=TERRAIN_ATTR
    tint,wear,rough=g.split(-22,a.outputs['Vector'])
    normal,scars=_small_pits(g,xy,geo,wear)
    response=_powder_scattering(g,normal,geo.outputs['Incoming'])
    var=m('ADD',-12,_regolith(g,xy,rough),_slides(g))
    soil=m('MULTIPLY',-10,tint,m('ADD',-11,var,scars))
    soil=m('MAXIMUM',-9,soil,.12)
    albedo=v('ADD',-10,v('MULTIPLY',-11,color.outputs[0],MAP_GAIN),SOIL_BASE)
    # Fresh exposures and highland fragments are less reddened than
    # mature soil. Distinguish facies without changing the mean return.
    pale=m('MULTIPLY_ADD',-7,rough,.37,m('MULTIPLY',-8,scars,2.7))
    lithology=m('ADD',-6,pale,m('MULTIPLY_ADD',-7,tint,4.,-4.))
    cool=g.remap(-5,lithology,-.46,.82,-.57,.98)
    hue=v('ADD',-3,(1.,1.,1.),v('SCALE',-4,(-.029,.003,.075),cool))
    albedo=v('MULTIPLY',-2,albedo,hue)
    albedo=v('SCALE',2,albedo,m('MULTIPLY',2,soil,response))
    pb=g.node('BsdfPrincipled',3,'Highlands and seas')
    g.put(pb,'Specular IOR Level',0.)
    g.put(pb,'Roughness',1.)
    g.put(pb,'Normal',normal)
    g.put(pb,'Base Color',albedo)
    g.put(g.node('OutputMaterial',5),'Surface',pb.outputs[0])


def build():
    globe=base.collection('MOON').objects['MOON_Relief']
    mat=globe.data.materials[0]
    height=next(n.image for n in mat.node_tree.nodes if n.type=='TEX_ENVIRONMENT'
                and n.image.name.endswith('.tif'))
    _relief(globe,height)
    _surface(mat)
