"""Relief of the quiet patch. Never add a plate over the lunar surface.

All u,v horizontal locations are offsets from the fixed stone in site axes.
Keep the old site perimeter and its exact edge loops, insert one local fine
grid and sew it directly to them. Do not touch soil load keys or MARKER.
"""
import bmesh
import bpy
import numpy as np
from math import sin,cos,hypot
from mathutils.bvhtree import BVHTree
import base as B
from region_grit_materials import bed_material

BED_SEED=126071
NX,NY=266,288
SX,SY=B.STONE_XY
# centre, two half-widths, bearing in the ground plane, depth in metres.
SCOOPS=((- .344,-.391,.101,.067,-.41,.0061),
        (-.103,.499,.112,.088,1.09,.0085))
# centre, radius, squash, depth, lost section
RIMS=((- .082,-.415,.041,.81,.00425,2.86),
      ( .338, .042,.027,.82,.0026, .68),
      ( .082, .612,.046,.78,.0031,3.06),
      (-.332, .588,.045,.9,.0044,1.95))
# Hairline, interrupted grooves set in small, loosely parallel families.
# x,y, half-length, half-width, angle, depth
GROOVES=((- .122,-.363,.083,.0078,-.32,.00132),
         (- .137,-.384,.054,.0061,-.28,.00124),
         (- .061,-.369,.038,.0059,-.35,.00118),
         ( .236, .351,.079,.0092, .67,.00207),
         ( .282, .354,.055,.0068, .61,.00165),
         ( .003, .525,.073,.0074, .69,.00142),
         (-.024, .524,.057,.0095, .57,.00115))
# Very shallow, old contrasts in the fabric of the silt. The four disappear
# in front of the stone. No furrows, exhaust damage or airborne material here.
LANES=((.375,-.113,.162,.021,-.22,.00062),(.454,-.097,.145,.011,-.19,.00043),
       (.471,-.024,.130,.017,-.18,.00048),(.414,-.038,.092,.009,-.21,.00039))
PITS=(( .165,-.288,.013),(-.261,-.466,.023),(.31,-.062,.016),
      (-.208,-.301,.021),(.123,.283,.024),(.158,.297,.012),(-.083,.404,.021),
      (-.103,.377,.015),(.369,.133,.016),(-.58,-.26,.027),(-.281,.648,.034))
# Small accumulations where projecting shoulders trap the flour.
DEPOSITS=((.154,-.165,.038,.091,.06,.0044),(.184,.128,.058,.034,.26,.0053),
          (-.124,-.233,.069,.035,.15,.0037))
FINE_HEAPS=((.083,-.278),(.146,-.226),(.258,.096),(-.203,-.547))

def fade(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)

def field(x,y,period,seed):
    """Smooth aperiodic value noise in metres, independent of sampling order."""
    a=x*(.8/period)+y*(.6/period)+seed*.31
    b=y*(.8/period)-x*(.6/period)+seed*.18
    i=np.floor(a); j=np.floor(b)
    u=fade(a-i);v=fade(b-j)
    def rand(p,q):
        z=np.sin(p*14.3167+q*71.3823+seed*18.076)*32564.417
        return 2.*(z-np.floor(z))-1.
    return (1.-u)*((1.-v)*rand(i,j)+v*rand(i,j+1))+u*((1.-v)*rand(i+1,j)+v*rand(i+1,j+1))

def uv(x,y,X,Y,a,b,t):
    u,v=x-X,y-Y
    return (u*cos(t)+v*sin(t))/a,(v*cos(t)-u*sin(t))/b

def scoops(x,y):
    z=np.zeros_like(x)
    for X,Y,a,b,t,depth in SCOOPS:
        u,v=uv(x,y,X,Y,a,b,t)
        d2=(u+.17*v)**2+v*v
        z-=depth*np.exp(-d2*(1.38+.32*np.tanh(u-v)))
    return z

def impact_pockets(x,y):
    z=np.zeros_like(x)
    crumble=field(x,y,.0107,941)
    slip=field(x,y,.0225,149)
    for X,Y,r,s,h,phase in RIMS:
        u,v=uv(x,y,X,Y,r,r*s,phase*.7)
        t=np.arctan2(v,u)
        d=np.hypot(u,v)*(1.+.037*np.sin(4*t)+.031*np.cos(7*t+1.2))
        wear=fade(.78-.74*np.cos(t-phase)-.35*np.sin(6*t+phase)+.11*np.sin(11*t))
        # Uneven shoulders and slumped rims. A few pieces of an older lip
        # persist inside, with dustier, flatter stretches between them.
        d*=1.-.079*slip-.035*crumble
        edge=np.exp(-((d-.974)/(.18+.069*slip))**2)
        lip=wear*edge*(.274+.19*slip+.17*crumble)
        centre=np.maximum(0.,1.-d*d)**1.32
        ledge=np.exp(-((d-.62)/.14)**2)*fade(.05+.88*crumble+.74*slip)
        z+=h*(lip-centre+.155*ledge*(.83+.7*np.sin(4.*t)))
    for i,(X,Y,r) in enumerate(PITS):
        u,v=uv(x,y,X,Y,r,r*(.71+.16*sin(i)),.6*i)
        # A low lobe within the hollow partly fills the oldest pits.
        z+=r*(-.172*np.exp(-1.83*(u*u+v*v))+.121*np.exp(-2.65*((u+.28)**2+(v-.23)**2)))
    return z

def hairlines(x,y):
    z=np.zeros_like(x)
    for i,(X,Y,a,b,t,h) in enumerate(GROOVES):
        u,v=uv(x,y,X,Y,a,b,t)
        f=fade((1-np.abs(u))/.52)
        if i<5:
            f*=1.-.92*np.exp(-((u-.48+.12*sin(5*i))/.104)**2)
        z-=h*f*np.exp(-(v+.16*np.cos(5*u+i))**2)
    for X,Y,a,b,t,h in LANES:
        u,v=uv(x,y,X,Y,a,b,t)
        z-=h*fade((1.-np.abs(u))/.88)*np.exp(-v*v)
    return z

def fillet(x,y,z):
    """Closest distance to the two actual lobes near grade. ROCK is read only.
    Suppress the lip entering the cleft on its exposed, east-facing side.
    """
    m=B.ob(B.ROCK).data
    rock=BVHTree.FromPolygons([v.co[:] for v in m.vertices],[p.vertices[:] for p in m.polygons])
    where=(abs(x)<.40)&(abs(y)<.364)
    d=np.full_like(x,.2)
    d[where]=np.array([rock.find_nearest((u+SX,v+SY,h))[3] for u,v,h in
                       zip(x[where],y[where],z[where])])
    open_side=1.-fade((x+.055)/.135)*fade((.068-abs(y+.021))/.041)
    w=field(x,y,.073,23)
    f=field(x,y,.018,33)
    soft=np.maximum(0.,1.-d/(.052+.014*w+.006*f))
    return open_side*soft**1.65*(.0076+.0041*w+.0037*f+.0016*field(x,y,.009,49))

def toe(x,y,z,talus):
    """Small patches of fine soil lean against the emerging faces of the
    spalls. Distances are from their individual slopes, with broken edges.
    """
    m=talus.data
    shards=BVHTree.FromPolygons([p.co[:] for p in m.vertices],[p.vertices[:] for p in m.polygons])
    where=(abs(x)<.7)&(abs(y)<.75)
    d=np.full_like(x,.2)
    d[where]=np.array([shards.find_nearest((u+SX,v+SY,h),.058)[3] or .2 for u,v,h in
                       zip(x[where],y[where],z[where])])
    w=field(x,y,.035,308)
    f=field(x,y,.0123,131)
    s=field(x,y,.0067,50)
    group=fade(.89+w+f*.41)
    soft=np.maximum(0.,1.-d/(.032+.013*w+.007*f))
    # Short tongues of silt cross the slab's low edge, leaving the
    # intervening scallops of basalt exposed.
    u,v=uv(x,y,-.256,-.588,.023,.014,1.22)
    drift=.0053*np.exp(-u*u-v*v)
    u,v=uv(x,y,-.285,-.631,.014,.009,.42)
    drift+=.0048*np.exp(-u*u-v*v)
    return soft**1.47*(.0017+.0033*group+.00182*f+.0014*s+drift*(1.+.41*f))

def deposits(x,y):
    z=np.zeros_like(x)
    for X,Y,a,b,t,h in DEPOSITS:
        u,v=uv(x,y,X,Y,a,b,t)
        z+=h*np.exp(-u*u-v*v)
    for i,(X,Y) in enumerate(FINE_HEAPS):
        u,v=uv(x,y,X,Y,.021,.012,1.09*i)
        z+=.0019*np.exp(-u*u-v*v)
    return z

def _cubic(a,b,c,d,f):
    return b+.5*f*(c-a+f*((2*a-5*b+4*c-d)+f*(3*(b-c)+d-a)))

def old_bed(x,y,xs,ys,heights):
    """Interpolate the existing surveyed mesh at the new resolution."""
    i=np.searchsorted(xs,x)-1;j=np.searchsorted(ys,y)-1
    u=(x-xs[i])/(xs[i+1]-xs[i])
    v=(y-ys[j])/(ys[j+1]-ys[j])
    def row(j):
        return _cubic(*(heights[j,i+q] for q in (-1,0,1,2)),u)
    smooth=_cubic(*(row(j+q) for q in (-1,0,1,2)),v)
    a,b,c,d=heights[j,i],heights[j,i+1],heights[j+1,i],heights[j+1,i+1]
    plain=((1.-u)*a+u*b)*(1.-v)+((1.-u)*c+u*d)*v
    return smooth,plain

def refined_grid(xs,ys,heights,talus):
    # Most of the resolution goes to the break and the two nearest fragments.
    # Nonuniform intervals keep the return to the original bed economical.
    rng=np.random.default_rng(BED_SEED)
    def axis(count,low,high,a,b):
        t=np.linspace(0.,1.,count+1)
        return np.interp(t,(0.,.043,.12,.87,.956,1.),
                         (low+.08,a-.183,a,b,b+.184,high-.08))
    xp=axis(NX,xs[1],xs[-2],-.48,.416)
    yp=np.interp(np.linspace(0.,1.,NY+1),(0.,.036,.104,.811,.897,.98,1.),
                 (ys[1]+.08,-.724,-.541,.445,.649,1.414,ys[-2]-.08))
    x,y=np.meshgrid(xp,yp)
    jitter=np.minimum(np.gradient(xp)[None,:],np.gradient(yp)[:,None])
    x+=rng.uniform(-.18,.18,x.shape)*jitter
    y+=rng.uniform(-.18,.18,y.shape)*jitter
    x[:,0],x[:,-1]=xp[0],xp[-1]
    y[0,:],y[-1,:]=yp[0],yp[-1]
    # Smooth a worn lip behind the landmark where the old terrain has a
    # long, steep gradient. Ease away before the spliced outer edge.
    smoothed=heights.copy()
    smoothed[:,1:-1]=.62*heights[:,1:-1]+.19*(heights[:,:-2]+heights[:,2:])
    smoothed[1:-1]=.46*smoothed[1:-1]+.27*(smoothed[:-2]+smoothed[2:])
    smooth,plain=old_bed(x,y,xs,ys,heights)
    worn,_=old_bed(x,y,xs,ys,smoothed)
    smooth+=fade((y-.44)/.38)*(worn-smooth)
    edge=np.minimum.reduce([x-xp[0],xp[-1]-x,y-yp[0],yp[-1]-y])
    w=fade(edge/.319)
    z=plain+(smooth-plain)*w
    p=field(x,y,.13,1)
    q=field(x,y,.037,4)
    r=field(x,y,.017,9)
    s=field(x,y,.0086,12)
    K=field(x,y,.095,6)
    a=x+.0038*q+.0012*r+.00074*s
    b=y+.0031*r-.0022*p+.00041*s
    # Suppress fine grades where one axis of the grid has opened out.
    rate=np.maximum(np.gradient(xp)[None,:],np.gradient(yp)[:,None])
    trim=fade((.012-rate)/.007)
    relief=.00204*p+.00094*q*fade((.033-rate)/.026)
    # Soften the far shoulder in the low Sun. Interrupted undulations
    # keep the rim from drawing a straight chord against its opposite slope.
    relief*=1.-.58*fade((y-.79)/.28)
    relief+=fade((y-.79)/.28)*(.0018*field(x,y,.153,85)+.00083*field(x,y,.092,71))
    relief+=trim*(.00046*r+(.00037+.00022*K)*s)
    relief+=scoops(a,b)+impact_pockets(a,b)+hairlines(a,b)+deposits(a,b)
    relief+=fillet(x,y,z+relief)
    relief+=toe(x,y,z+relief,talus)
    z+=relief*w
    return np.stack((x+SX,y+SY,z),axis=2).reshape(-1,3)

def stitch(bm,outer,inner,k,slot):
    """Zipper a CCW run of the new edge to the old one. No T joins."""
    def fractions(a):
        lo=a[0].co[k]
        f=1./(a[-1].co[k]-lo)
        return [(v.co[k]-lo)*f for v in a]
    u=fractions(outer)
    v=fractions(inner)
    i=j=0
    while i+1<len(u) or j+1<len(v):
        if i+1<len(u) and (j+1==len(v) or u[i+1]<v[j+1]):
            tri=(outer[i],outer[i+1],inner[j]);i+=1
        else:
            tri=(outer[i],inner[j+1],inner[j]);j+=1
        f=bm.faces.new(tri)
        f.material_index=slot
        f.smooth=True

def make_bed(talus):
    obj=B.ob(B.GROUND)
    m=obj.data
    prev=len(m.polygons)
    verts=np.empty(len(m.vertices)*3,'f')
    m.vertices.foreach_get('co',verts)
    verts=verts.reshape(-1,3)
    x=verts[:,0].astype(float)-SX
    y=verts[:,1].astype(float)-SY
    local=np.flatnonzero((np.abs(x)<1.593)&(y> -1.428)&(y<1.815))
    xs=np.unique(x[local]);ys=np.unique(y[local])
    # Reuse the perimeter, and keep a full row outside for interpolation.
    ids=local[np.lexsort((x[local],y[local]))].reshape(len(ys),len(xs))
    grid=refined_grid(xs,ys,verts[ids,2],talus)
    ids=ids[1:-1,1:-1]
    bm=bmesh.new()
    bm.from_mesh(m)
    bm.verts.ensure_lookup_table()
    rect=[[bm.verts[int(i)] for i in row] for row in ids]
    # Adjacent faces in the blend annulus only. The copy is identical at
    # distances >=2.10m, leaving another complete cell before the outer limit.
    faces=set()
    for i in np.flatnonzero((x*x+y*y)<(B.TALUS_RAD-.30)**2):
        for f in bm.verts[int(i)].link_faces:
            c=f.calc_center_median()
            if hypot(c.x-SX,c.y-SY)<B.TALUS_RAD-.16:faces.add(f)
    mat=bed_material(m.materials[rect[len(rect)//2][len(rect[0])//2].link_faces[0].material_index])
    slot=len(m.materials)
    m.materials.append(mat)
    for f in faces:f.material_index=slot
    bmesh.ops.delete(bm,geom=[v for row in rect[1:-1] for v in row[1:-1]],context='VERTS')
    verts=[bm.verts.new(co) for co in grid.tolist()]
    new=[verts[i:i+NX+1] for i in range(0,len(verts),NX+1)]
    for r,s in zip(new,new[1:]):
        for a,b,c,d in zip(r,r[1:],s,s[1:]):
            f=bm.faces.new((a,b,d,c))
            f.material_index=slot
            f.smooth=True
    stitch(bm,rect[0],new[0],0,slot)
    stitch(bm,[r[-1] for r in rect],[r[-1] for r in new],1,slot)
    stitch(bm,rect[-1][::-1],new[-1][::-1],0,slot)
    stitch(bm,[r[0] for r in rect[::-1]],[r[0] for r in new[::-1]],1,slot)
    bm.to_mesh(m)
    bm.free()
    m.update()
    bpy.context.view_layer.update()
    return len(m.polygons)-prev
