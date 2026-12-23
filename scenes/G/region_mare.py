"""High mare in Moon-fixed coordinates, metres, G frame keys via base.track_moon.

Surface addresses are arc lengths measured east and north of the PDI point.
Only the measured relief and reflectance above map resolution are geographical.
Smaller features are reconstructed. Vary the tables at the head for placement.
The film cuts west between three patches near x = 0, W and SOUTH. Edits
inside a moving swath need no animation. The globe and its shader carry them.
S1 reads from the north side, S2 sees Maskelyne W, S3 starts southwest.
"""
from math import sin, cos, pi, atan2, asin, tau
from random import Random
from mathutils import Matrix, Vector
import bpy
import numpy as np
import base
import shared

PREFIX = 'MARE_Sea'
R = base.MOON_R
G = base.MASK_PASS
W = -base.ground_metres(G)
SOUTH = -base.ground_metres(base.START['S3'])
MASK_RADIUS = 732.
MASK_DEPTH = .372
# Maxima and minima read from the supplied height grid. Detail the rims
# without adding the depth of an impact a second time.
BASINS = ((34000,88500,5120,9), (25000,136500,5380,8),
          (198500,157500,5200,8), (-407000,-111500,5540,8))
SUMMITS = ((41000,208500,7300,8), (69500,205500,5470,8),
           (102000,259000,8100,7), (30100,200300,4000,7),
           (85100,220500,7700,7), (-508000,-136000,16400,7))
# Cell width in metres, max radius in cells, depth / radius, rotation in radians.
MICRO = ((1647.,.191,.348,.0),(718.,.208,.384,.759),(292.,.212,.37,1.24),(106.,.19,.292,.41))
# Old basalt lobes. Distances in km, angle, value shift, warm / cool.
FLOWS = ((-6,51,6.7,16.2, .41, -.132, .029),
         ( 9,37,12.,5.2, -.29, -.112,-.025),
         (12,58,16.,9.3, -.73,  .088, .018),
         (13,92,31.,18., -.38, -.097, .023),
         (48,72,11.,30., -.65, -.125,-.024),
         (54,41,9.1,23., -.96,  .108, .028),
         (73,55,15.,24., -.05, -.143, .022))
SEED = 19690720
FIELD_SEED = 111967
NOISE_SEED = 21
# Local refinement levels for the entries below. 10 = 83 m, 11 = 42 m,
# 12 = 21 m, 13 = 10 m. Lower by one to free about 3/4 of a patch.
GROUP_LEVELS = (10,12,11,10,11,10)
PIT_LEVELS = (10,11,11,11,11,11)
PRIMARY_LEVELS = (12,11,11,11,11,11,11,10,12,11,11,10)
COMMON_LIPS = (0,1,2,4)
RILLE_GAPS = (-.325,-.122,.196)
# Number, centre & radii of scatter ellipse (km), min/max impact radii (m).
FIELDS = ((25,12,35,20,16,164,420),
          (18,42,40,24,24,183,587),
          (12,20,68,26,22,295,748),
          (15,71,105,74,37,416,1258),
          (14,88,168,93,43,760,1906),
          (9,SOUTH/1e3-3,-22,8,17,176,381),
          (9,SOUTH/1e3-8,-57,18,32,253,608))
MAX_LEVEL = 14
BASE_NX = 128
STEP = tau*R/BASE_NX
FACE_BOUND = 460000
# Narrow eroded divides on the limb. Unequal saddles on the north rim of
# the basin and on the return behind the lander, within the height samples.
# Coordinates and half-widths in km, orientation in ENU, height in m.
DIVIDES = (
    (-35.,235.,5.8,2.2,.61,225), (-27.,251.,6.7,2.6,-.45,283),
    (-23.,254.,4.8,1.5,.86,321), (-14.,258.,4.4,1.6,.76,159),
    (-6.,236.,9.,2.9,-.45,196), (2.7,247.,4.3,2.2,-.71,229),
    (5.3,247.,6.9,3.1,-.61,436), (11.5,248.,4.1,1.9,.82,324),
    (26.,224.,5.3,1.6,.43,169), (56.,221.,6.4,1.7,.81,226),
    (158.,140.,7.2,2.7,-.45,396), (162.,141.,4.7,1.3,-.94,158),
    (186.,136.,9.1,2.1,-1.30,214), (187.8,131.,5.4,2.8,-1.44,370),
    (189.,125.,4.3,2.4,.26,241))
# Additional points along the northward view. These are below the
# resolution of the supplied height field. Depth suggests relative age.
NORTH = ((-7210,73550,984,.323), (-6580,74550,445,.242),
         (12490,53430,451,.288), (19260,61200,801,.196),
         (-3710,51500,317,.213), (-4170,51660,183,.296),
         (41200,72140,1008,.168), (-4540,91670,1623,.109),
         (43770,35510,423,.285),(44830,31730,686,.251),
         (7300,80340,760,.162), (19110,119680,1380,.268),
         (22600,128740,936,.189), (19233,57110,386,.317),
         (-2710,88710,741,.249),(-5930,91240,424,.252))
NORTH_LEVELS = (11,11,11,10,11,12,10,9,11,11,10,9,10,11,10,11)
# Staggered groups cross the fossil arcs. Each throw produces a big pit,
# smaller irregular secondaries and a gap where only pale dust landed.
TRAIN = ((-3710,51500,364,2.70,7),(10670,45780,233,.51,11),
         (44730,33440,254,-1.65,6),(6880,56370,215,2.85,6))

# cx, cy, radius in metres. Downtrack cuts have their own origin.
GHOSTS = ((25500, 21900, 4690), (8300, 56800, 6730),
          (54300, 47740, 5100), (SOUTH-4660,-18800,3440),
          (-4430,91100,6370), (41500,34400,4030))
# Overlapping impacts. Depth/radius, secondary radius and azimuth follow the first radius.
GROUPS = ((5670, 31740, 1150,.382, 464, 2.44), (8210, 44800, 520,.228, 227, -.93),
          (34660, 29530, 849,.303, 386, 1.04), (45700, 74930, 1870,.307, 676, -.25),
          (SOUTH-2460,-14400,688,.375,246,2.01), (SOUTH-9760,-34500,1130,.283,467,-1.33))
PRIMARIES = ((1345,49030,1130,.384), (9760,24800,380,.37), (13120,35930,690,.205),
             (3550,60640,747,.257), (29170,37190,540,.23), (35990,47700,1430,.333),
             (15200,73460,1390,.373), (54700,58100,1180,.27), (W-1320,11500,192,.336),
             (SOUTH-6280,-22130,454,.384), (SOUTH-2880,-26510,450,.28),
             (SOUTH-18300,-74300,1960,.36))
# Coordinates, azimuth east through north in radians, half length, half width, height.
RILLES = ((6670,41400,-.76,13800,225,-76), (31800,33450,.58,11600,187,-58),
          (SOUTH-5810,-28700,1.20,12340,122,-43))
DORSA = ((960,38600,1.13,13800,1380,160), (32600,31900,-.73,16500,1160,175),
         (SOUTH-7810,-37600,1.83,19930,1300,185))
CHAINS = ((4100,30300,3.91,175,12), (SOUTH-3050,-20240,-1.89,125,9))
BURIAL_PITS = ((0,-.44,-.18,513),(0,-.15,.28,178),(1,-.41,.31,340),
               (1,.34,.27,638),(2,.51,-.14,344),(3,.42,.19,211))
# Angle from east and length / width relative to the radius of Maskelyne W.
RAYS = ((.22,4.8,.20),(-.67,3.6,.23),(1.4,5.1,.32),
        (2.16,3.7,.18),(3.72,3.9,.38))
# Two other sites with narrow fans, tied to the two merged pairs.
EJECTA = ((0,-.51,5670,496,.29),(4,2.17,2810,231,.242))
# Collapsed channel walls along a stretch of each break. Positions in metres.
BREACHES = ((10880,37750,192,.229),(10970,37470,161,.31),
            (5740,42630,328,.278),(6120,42540,166,.207),
            (34650,35050,260,.224),(34890,35170,197,.174),
            (SOUTH-2620,-25800,377,.189),(SOUTH-2730,-26090,215,.277),
            (29950,34420,237,.247),(30310,34190,152,.343),
            (31480,33750,112,.283))
# Nested footprints of the wide exterior, left sight and right pane. Each row
# sets the axes of an ellipse to refine, from coarse to fine. Dimensions in km.
SWATH = (
    ((68,142,228,187),(72,145,168,139),(65,97,102,75),(43,73,63,49),
     (22,62,42,29),(11,48,26,10)),
    ((W/1000,7,63,70),(W/1000,7,44,40),(W/1000,8,21,21),
     (W/1000,9,10,11),(W/1000,10,6,7),(W/1000,11,4,5),
     (W/1000,11,2,2.7)),
    ((SOUTH/1000-37,-98,207,207),(SOUTH/1000-31,-95,86,132),
     (SOUTH/1000-19,-67,48,74),(SOUTH/1000-11,-46,28,51),
     (SOUTH/1000-7,-31,15,26),(SOUTH/1000-4,-24,7,15),
     (SOUTH/1000-4,-16,3.1,4.8))
)


def globe():
    root = shared.moon(PREFIX, direction=(0,0,-1), north=(0,1,0),
                       lat_deg=base.PDI_LATLON[0], lon_deg=base.PDI_LATLON[1],
                       distance_m=R+base.PDI_HEIGHT, segments=128)
    base.track_moon(root)
    for im in bpy.data.images:
        if im.name.startswith(PREFIX+'.') and not im.packed_file:
            im.pack()
    return root, root.children[0]


def lola():
    """Read shared's 16-bit, 0.5 m contour values once."""
    image = bpy.data.images[PREFIX+'.moon_disp_4k.tif']
    w,h = image.size
    rgba = np.empty(len(image.pixels),np.float32)
    image.pixels.foreach_get(rgba)
    return (rgba.reshape(h,w,-1)[:,:,0] * 32767.5 - 10000.).astype(np.float64)


def sphere(x,y,basis):
    u,v = x/R,y/R
    return np.stack((np.sin(u)*np.cos(v),np.sin(v),np.cos(u)*np.cos(v)),axis=-1) @ basis


def measured(p,data):
    """Smooth interpolation across the 2.67 km cells, wrapping longitude."""
    h,w = data.shape
    u = (.5 + np.arctan2(p[...,1],p[...,0])/tau)*w - .5
    v = np.clip((.5+np.arcsin(np.clip(p[...,2],-1,1))/pi)*h-.5,1,h-2.0001)
    i,j = np.floor(u).astype(int),np.floor(v).astype(int)
    def cubic(t,a,b,c,d):
        return b + .5*t*(c-a+t*(2*a-5*b+4*c-d+t*(-a+3*b-3*c+d)))
    cols = tuple((i+k)%w for k in range(-1,3))
    def along(iy):
        return cubic(u-i,*(data[iy,col] for col in cols))
    return cubic(v-j,*(along(j+k) for k in range(-1,3)))


def timing_mark(data,basis):
    """Iterate the sight ray down to the floor, including the depth of the bowl."""
    ray = base.mask_ray()
    h = base.height(G)
    undo = Matrix.Rotation(-base.ground_metres(G)/R,3,'Y')
    hit = base.sphere_intercept(ray,h)
    for _ in range(4):
        p = undo @ hit
        x,y = R*atan2(p.x,p.z),R*asin(p.y/p.length)
        ground = Swath(np.array([x]),np.array([y]),np.array([measured(sphere(x,y,basis),data)]))
        ground.plains()
        floor = float(ground.h[0]) - MASK_RADIUS*MASK_DEPTH*.83
        hit = base.sphere_intercept(ray,h-floor,R+floor)
    return x,y


def trace(x,y,params,seed):
    """Meander about the shear direction. In refinement and sculpting
    the same spine is used to grade the edge of the channel."""
    cx,cy,a,l,w,h = params
    u,v = x*cos(a)+y*sin(a), y*cos(a)-x*sin(a)
    t = u/l
    n = noise(u,v*.17,l*.154,seed)
    v += (np.sin(4.7*t+seed)*.89+n*.62)*l*.048
    if h<0:
        # A buried flow front diverts the channel, and two short doglegs
        # near the shoulders interrupt the longer curves of the spine.
        v += w*(1.37*noise(u,.21*v,2427,seed+30)+.71*np.sin(11.4*t+seed))
        v += w*(noise(u,v,993,seed)*.55+noise(u,v,382,seed)*.21)
    else:
        # A coherent fold across the flanks. Keep the small transverse
        # gradients low so the fold cannot turn back through its own scarp.
        v += w*(noise(u,v*.38,1471,seed)*.39+noise(u,v*.21,502,seed)*.095)
    v /= w*(.95+n*.31)
    return t,v,n


def want_cell(x,y,d,level,focus):
    """Subdivide the visible cap, then the individual lips swept by the lens."""
    mask = np.zeros(len(x),bool)
    for ellipses in SWATH:
        row = level-3
        if row>=len(ellipses):
            continue
        cx,cy,a,b = ellipses[max(0,row)]
        mask |= ((x-1000*cx)/(a*1000+1.4*d))**2 + ((y-1000*cy)/(b*1000+1.4*d))**2<1
    if level>=5:
        for cx,cy,r,n in focus:
            if level<n:
                mask |= (x-cx)**2+(y-cy)**2 < (1.18*r + 1.52*d)**2
    if 7<=level<10:
        # The far wall of the largest mapped depression catches the sun
        # behind the foot. Follow its crest through the lateral cuts.
        cx,cy,r,_ = BASINS[0]
        u,v = x-cx,y-cy
        rho2 = u*u+v*v
        mask |= ((u*.62+v) > -.22*r-d) & (rho2<(1.15*r+d)**2)&(rho2>(.49*r-1.5*d)**2)
    # Resolve wrinkle ridge scarps and the darker channel walls right
    # through each shadow line. Avoid a row of grazing unlit triangles.
    if 6<=level<10:
        for j,params in enumerate(DORSA[:2]):
            cx,cy,a,l,w,h = params
            keep = np.where((abs(x-cx)<1.2*l+2*d)&(abs(y-cy)<1.2*l+2*d))[0]
            t,v,n = trace(x[keep]-cx,y[keep]-cy,params,j+2)
            spine = (abs(v-.79+.114*n)<.49+1.68*d/w)
            toe = (abs(v+1.24+.36*n)<.56+1.68*d/w)
            mask[keep] |= (abs(t)<.91+2*d/l)&(spine|toe)&(y[keep]>31000-2*d)
    if 6<=level<11:
        # The lower third of the right pane catches this bank before roll.
        params = RILLES[2]
        cx,cy,a,l,w,h = params
        keep = np.where((abs(x-cx)<1.2*l+2*d)&(abs(y-cy)<1.2*l+2*d))[0]
        t,v,n = trace(x[keep]-cx,y[keep]-cy,params,6)
        mask[keep] |= (abs(t-.19)<.49)&(abs(v)<1.23+1.17*d/w)&(abs(t-RILLE_GAPS[2])>.068)
    if 6<=level<12:
        for j,p in enumerate(RILLES[:2]):
            cx,cy,a,l,w,h = p
            keep = np.where((abs(x-cx)<1.2*l+2*d)&(abs(y-cy)<1.2*l+2*d))[0]
            t,v,_ = trace(x[keep]-cx,y[keep]-cy,p,j+4)
            if level==11:
                face = v*(1 if a<0 else -1)
                mask[keep] |= (abs(t)<.84)&(y[keep]>35500)&(abs(t-RILLE_GAPS[j])>.087)&(abs(face-.69)<.51+1.2*d/w)
            elif level==10:
                mask[keep] |= (abs(t)<.84)&(abs(v)<1.63+1.24*d/w)
            else:
                mask[keep] |= (abs(t)<.91+2*d/l)&(abs(v)<2.48+1.88*d/w)
    return mask


def grid(focus):
    """A single closed mesh. Recursively bisect and stitch all hanging edges.

    Integer addresses let the two sides share a vertex at each split. Fans at
    transitions keep the rasterizer from bridging two sides of the same ridge.
    """
    nx = BASE_NX << MAX_LEVEL
    ny = nx//2
    a,b = np.meshgrid(np.arange(BASE_NX),np.arange(BASE_NX//2))
    a,b = a.ravel(),b.ravel()
    cells = []
    for level in range(MAX_LEVEL+1):
        d = STEP / (1<<level)
        x = (a+.5)*d - pi*R
        y = (b+.5)*d - pi*.5*R
        cut = want_cell(x,y,d,level,focus) if level < MAX_LEVEL else np.zeros(len(x),bool)
        s = 1<<(MAX_LEVEL-level)
        cells.append(np.column_stack((a[~cut]*s, b[~cut]*s, np.full(np.sum(~cut),s))))
        if not np.any(cut): break
        a = (a[cut,None]*2+[0,1,0,1]).ravel()
        b = (b[cut,None]*2+[0,0,1,1]).ravel()
    a,b,span = np.concatenate(cells,axis=0).T
    stride = nx*2
    origin = a + b*stride
    corners = np.column_stack((origin,origin+span,origin+span*(stride+1),origin+span*stride))
    keys,inverse = np.unique(corners,return_inverse=True)
    inverse = inverse.reshape(corners.shape)
    # Join the two meridians and close the polar caps.
    ux,uy = keys%stride,keys//stride
    ids = np.arange(len(keys))
    keep = (ux!=nx) & (((uy!=0)&(uy!=ny))|(ux==0))
    ids[~keep] = np.searchsorted(keys,uy[~keep]*stride)
    ids = (np.cumsum(keep)-1)[ids]
    vx,vy = ux[keep],uy[keep]
    faces = ids[inverse]
    mids = (corners+np.roll(corners,-1,axis=1))//2
    mid_i = np.searchsorted(keys,mids)
    split = (keys[mid_i]==mids)&(span[:,None]>1)
    rim = np.any(split,axis=1)
    pole = (b==0)|(b+span==ny)
    assert not np.any(pole & rim)
    quads = faces[~(rim|pole)]
    tris = [faces[b==0][:,[0,2,3]],faces[b+span==ny][:,:3]]
    # Traversal of all subdivided edges in the strip around each change of scale.
    p = corners[rim].ravel()
    q = np.roll(corners[rim],-1,axis=1).ravel()
    c = np.repeat(len(vx)+np.arange(np.sum(rim)),4)
    vx = np.r_[vx, a[rim]+span[rim]//2]
    vy = np.r_[vy, b[rim]+span[rim]//2]
    while len(p):
        m = (p+q)//2
        div = (keys[np.searchsorted(keys,m)]==m)&(np.abs(p-q)!=1)&(np.abs(p-q)!=stride)
        tris.append(np.column_stack((ids[np.searchsorted(keys,p[~div])],
                                     ids[np.searchsorted(keys,q[~div])],c[~div])))
        p,q,c = np.r_[p[div],m[div]],np.r_[m[div],q[div]],np.r_[c[div],c[div]]
    triangles = np.concatenate(tris)
    print('MARE topology',len(vx),len(quads),'quads',len(triangles),'triangles')
    return (vx-nx//2)*(tau*R/nx), (vy-ny//2)*(tau*R/nx), quads, triangles


def secondaries():
    """Pits smaller than the mapped rims but still deep enough to cast.
    Leave a quiet pocket under the bell and keep the big bowls intact.
    """
    rng = Random(FIELD_SEED)
    avoid = [p[:3] for p in (*BASINS,*GROUPS,*PRIMARIES)]
    for n,mx,my,a,b,r0,r1 in FIELDS:
        got = 0
        for _ in range(n*10):
            t = rng.random()*tau
            u = rng.random()**.5
            x,y = (mx+a*cos(t)*u)*1000,(my+b*sin(t)*u)*1000
            r = r0+(r1-r0)*rng.random()**2
            if ((x-28100)/11200)**2+((y-52000)/19000)**2 < 1.: continue
            if any((x-X)**2+(y-Y)**2 < (1.27*size+r)**2 for X,Y,size in avoid):
                continue
            d = .087 + .261*rng.random()**1.1
            yield (x,y,r,d)
            avoid.append((x,y,r))
            got += 1
            if got>=n: break


def chains():
    for j,(x,y,a,r,n) in enumerate(CHAINS):
        rng = Random(SEED+200*j)
        for k in range(n):
            radius = r*rng.uniform(.48,1.17)*(1.-.59*k/n)
            yield x,y,radius,rng.uniform(.143,.33)
            delta = rng.uniform(.83,3.67)*radius*(1.87 if k==2 else 1.)
            scatter = r*rng.uniform(-1.65,1.62)
            x += cos(a)*delta-sin(a)*scatter
            y += sin(a)*delta+cos(a)*scatter


def trains():
    for j,(cx,cy,r,a,n) in enumerate(TRAIN):
        rng = Random(SEED+8261+j)
        for k in range(n):
            offset = rng.uniform(.12,.66)*(-1 if k%2==0 else 1)
            radius = r*rng.uniform(.37,.82)*(1.-.46*k/n)
            step = r*rng.uniform(1.1,2.2)*(1.77 if k==2 else 1.)
            cx += step*cos(a+offset)
            cy += step*sin(a+offset)
            yield cx,cy,radius,rng.uniform(.16,.359)


def focus_list(mark):
    focus = [(*mark,MASK_RADIUS,12),*BASINS,*SUMMITS]
    focus += [(mark[0]+1180,mark[1]+245,126,13),(mark[0]+1472,mark[1]+319,92,13)]
    for j,(k,u,v,s) in enumerate(BURIAL_PITS):
        x,y,r = GHOSTS[k]
        focus.append((x+r*u,y+r*v,s,PIT_LEVELS[j]))
    for i,(cx,cy,r,*_) in enumerate(GROUPS):
        n = GROUP_LEVELS[i]
        focus.append((cx,cy,r,n))
    for i,(cx,cy,r,*_) in enumerate(PRIMARIES):
        focus.append((cx,cy,r,PRIMARY_LEVELS[i]))
    for x,y,l,w,a,h in DIVIDES:
        focus.append((x*1000,y*1000,l*636,7))
    # Ray blankets on the two younger impacts.
    for j in (0,6):
        x,y,r,_ = PRIMARIES[j]
        focus.append((x,y,2.55*r,10))
    for row,n in zip(NORTH,NORTH_LEVELS):
        focus.append((*row[:3],n))
    for x,y,r,depth in (*secondaries(),*chains(),*BREACHES,*trains()):
        n = int(round(np.log2(STEP*(5.8 if depth>.28 else 4.8)/r)))
        if x>-150000 and y<30500:
            n -= 1
        focus.append((x,y,r,min(n,13)))
    return focus


def smooth(t):
    a = np.clip(t,0.,1.)
    return a*a*(3.-2.*a)


def noise(x,y,p,seed=NOISE_SEED):
    """Value noise in a rotated lattice. The variance is about .20."""
    def h(a,b):
        q = np.sin(a*13.412+b*74.172+p*.0373+seed)*48100.481
        return (q-np.floor(q))*2.-1.
    a = (.917*x+.399*y)/p
    b = (.917*y-.399*x)/p
    u,v = np.floor(a),np.floor(b)
    f,g = smooth(a-u),smooth(b-v)
    return (1.-g)*((1.-f)*h(u,v)+f*h(u+1,v))+g*((1.-f)*h(u,v+1)+f*h(u+1,v+1))


class Swath:
    """Share points between all scales of terrain and index scar footprints."""
    def __init__(self,x,y,h):
        self.x,self.y,self.h = x,y,h
        self.order = np.argsort(x)
        self.sorted_x = x[self.order]
        self.tint = np.ones_like(h)
        self.iron = np.zeros_like(h)
        self.rough = np.zeros_like(h)
        self.renewal = np.zeros_like(h)

    def patch(self,cx,cy,r):
        """Return indices and relative coordinates in a square of half-width r."""
        i,j = np.searchsorted(self.sorted_x,[cx-r,cx+r])
        ids = self.order[i:j]
        ids = ids[abs(self.y[ids]-cy)<r]
        return ids, self.x[ids]-cx, self.y[ids]-cy

    def plains(self):
        """Drown the long undulations of older crust under the mare basalt."""
        x,y = self.x,self.y
        on = smooth((670000-np.hypot(x+116000,y))/125000)
        a = noise(x,y,6300)
        b = noise(x,y,2100)
        c = noise(x,y,837)
        d = noise(x,y,311)
        e = noise(x,y,103)
        f = noise(x,y,46)
        activity = .69+.78*smooth(a*.8+b*.45+.31)
        self.h += on*(a*76.+activity*(b*31.+c*14.+d*5.7+e*1.95+f*1.03))
        self.tint += (.065*a+.059*b+.048*c+.038*d)*on
        # Irregular contacts between basalts survive where the surface has
        # not been excavated. Cooler, darker patches give way to warmer ones.
        for cx,cy,l,w,ang,value,hue in FLOWS:
            i,u,v = self.patch(cx*1000,cy*1000,1650*max(l,w))
            p = (u*np.cos(ang)+v*np.sin(ang))/(l*1000)
            q = (v*np.cos(ang)-u*np.sin(ang))/(w*1000)
            t = np.hypot(p,q)+.21*a[i]+.135*b[i]+.065*c[i]+.036*d[i]
            weight = smooth((1.25-t)/.61)*(.94+.15*b[i])
            self.tint[i] += value*weight
            self.iron[i] += hue*weight
        # The broadest mare flows conceal most pre-existing craters.
        self.renewal = .362+.72*smooth(.58*b+.82*a+.38*c+.29*d+.51)
        self.rough += d*.47+e*.76+f*.52

    def massif(self,cx,cy,r,seed):
        """Fractured uplands. Worn ribs break through each mapped summit."""
        i,x,y = self.patch(cx,cy,1.7*r)
        a = noise(x,y,r*.31,seed)
        b = noise(x,y,r*.145,seed)
        c = noise(x,y,r*.069,seed)
        u = x+.46*y
        v = y-.46*x
        t = np.hypot(x,y)/r
        shoulder = smooth((1.53-t)/1.10)
        fracture = (.50-abs(noise(u,v*.53,r*.148,seed+101)))
        spine = np.maximum(0.,.27-abs((u*.74+v*.38)/r + .090*a))
        self.h[i] += shoulder*r*(a*.022+b*.015+c*.008+.027*fracture+.051*spine)
        self.tint[i] += shoulder*(.165+.124*fracture+.07*c)

    def divide(self,cx,cy,l,w,ang,height,seed):
        i,x,y = self.patch(cx*1000,cy*1000,l*1250)
        a = noise(x,y,1650,seed)
        b = noise(x,y,618,seed+15)
        p = (x*cos(ang)+y*sin(ang))/(l*1000)
        q = (y*cos(ang)-x*sin(ang))/(w*1000)
        span = np.maximum(0.,1.-p*p)**1.65
        # Unequal flanks, a ragged crown and a little spur on a shoulder.
        blade = np.maximum(0.,1.-abs(q+.26*a+.12*b))**1.35
        spur = .47*np.maximum(0.,1.-abs(q-.89-.38*a))**1.7
        mass = span*(blade+spur)*(.92+.37*a+.22*b)
        self.h[i] += height*mass
        self.tint[i] += .168*mass

    def basin(self,cx,cy,r,seed):
        """Restore the short wavelength missing at the crest of each basin."""
        i,x,y = self.patch(cx,cy,1.95*r)
        u = np.hypot(x,y)/r
        a = np.arctan2(y,x)
        t = noise(x,y,670,seed)+.41*noise(x,y,324,seed+4)
        scallop = np.sin(a*4.+seed)+.73*np.cos(a*7.)+.33*np.sin(a*15.-seed)
        v = u*(1.+scallop*.027+.011*t)
        lip = np.exp(-((v-1.)/.121)**2)
        inside = np.exp(-((v-.786)/.168)**2)
        apron = np.exp(-((v-1.11)/.319)**2)
        # Vary crest spacing and keep a few coherent slips all the way
        # down to their skirts. The biggest spur has a low, slumped saddle.
        block = noise(x/(.29+u),y/(.29+u),640,seed+536)
        spall = noise(x,y,248,seed+104)
        flutes = .79*block+.23*np.sin(30.*a+seed+1.34*t)+.15*spall
        ridge = .036*lip - .031*inside + .013*apron
        h = 1.+.094*t+.103*flutes
        self.h[i] += r*(h*ridge + (.005*t+.0034*flutes)*(lip+inside+.33*apron))
        if seed==SEED+50:
            wall = smooth((1.235-abs(a-.11))/.875)
            throat = .718+.021*block-.006*spall
            slip = np.exp(-((v-throat)/.156)**2)
            self.h[i] -= r*(.034+.012*block)*slip*wall
            # The outer edge is lower on one side of the scar. Pale tongues
            # of talus catch light between the shoulder and its low apron.
            spray = np.exp(-((v-1.21)/.29)**2)
            toes = smooth(.67+.81*block+.31*spall+.34*t)
            self.tint[i] += (.182*toes-.047)*spray
            self.h[i] += .005*r*spray*(toes-.52)
            self.tint[i] += .167*spall*lip+.095*slip*block
        # One surviving terrace, one jagged wall collapsed onto a broad fan.
        west = np.exp(-6.*(1.-np.cos(a-seed*.64)))
        fall = np.exp(-((v-.673-.021*flutes)/.124)**2)
        self.h[i] += r*(.029*fall-.026*lip)*west
        self.tint[i] += .136*fall*west
        self.tint[i] += (.14+flutes*.14+t*.10)*(inside+lip)+.095*apron
        self.renewal[i] *= .36+.64*smooth((u-.71)/.93)

    def fault(self,params,seed,rille):
        cx,cy,a,l,w,h = params
        i,x,y = self.patch(cx,cy,1.3*l)
        t,v,n = trace(x,y,params,seed)
        power = smooth((1.-abs(t))/.26)*(.87+.19*n+.054*self.rough[i])
        if rille:
            # Subsided, partly plugged channel with a step beside the deep cut.
            plug = RILLE_GAPS[seed-4]
            gap = abs(t-plug)
            # Jointed shoulders, a flattened floor and two unequal scarps.
            # The older ridge at the crossing surfaces through the rille.
            if seed==6:
                power *= .73+.18*noise(x,y,2380,seed+31)
            power *= smooth((gap-.045)/.073)*(.91+.20*n+.12*noise(x,y,1183,seed+58))
            if seed==4:
                power *= 1.-.94*np.exp(-((t+.489)/.074)**2)
                power *= .91-.21*np.exp(-((t+.687)/.082)**2)
                power *= 1.-.53*np.exp(-((t+.754)/.019)**2)
                power *= 1.-.64*np.exp(-((t-.423)/.018)**2)
            if seed==5:
                # Older lava covered the end of this bank. A much shorter
                # shoulder continues on the other side of the displacement.
                power *= 1.-.92*np.exp(-((t-.009)/.083)**2)
                power *= .955+.20*noise(x,y,1580,seed+27)
            waver = noise(x,y,404,seed+79)
            v += noise(x,y,179,seed+81)*.215+.071*noise(x,y,83,seed+47)
            v *= 1.+.29*waver+.083*self.rough[i]
            power *= 1.+.086*self.rough[i]+.22*noise(x,y,590,seed+3)
            power *= 1.+.112*noise(x,y,136,seed+8)
            inner = .381+.148*waver
            trench = smooth((1.-abs(v))/(.98-inner+.22*n))
            section = trench*(1.05+.104*waver)+.192*np.exp(-((v+1.01)/1.55)**2)
            section -= .174*np.exp(-((abs(v)-1.20)/.392)**2)
            # Subsidiary fracture steps away, opening into occasional pits.
            echo = np.exp(-((v-2.16-.75*n)/.77)**2)*smooth(.53+1.62*n)
            section += .43*echo
            # Broken ledges and freshly exposed basalt on the lit face.
            sun_face = v*(-1 if a<0 else 1)
            ledge = np.exp(-((sun_face-.778+.054*waver)/.32)**2)
            section -= .113*ledge*(1.+waver)
            self.tint[i] += power*(.476*ledge-.041*trench)
            self.tint[i] += .156*power*echo
            self.renewal[i] *= 1.-.31*trench
        else:
            # Broad rise and a sharper scarp kicked out on one side.
            section = .54*np.exp(-(v*.57)**2)+.39*np.exp(-((v-.42)*1.71)**2)
            crest = v-.79+.114*n
            rise = .387*(.82+.58*n)
            if seed==3:
                # Along the eastern wrinkle ridge low saddles separate
                # raised spurs. A second rib emerges as the first recedes.
                p = noise(t*l,v*119.,1350,seed+77)
                slide = smooth(.31+1.02*p+.46*noise(x,y,720,seed+75))
                back = np.exp(-((t+.133)/.081)**2)
                split = np.exp(-((t+.313)/.174)**2)+.72*np.exp(-((t-.12)/.118)**2)
                fork = smooth(.428-.74*p+.33*noise(x,y,530,seed+89))
                branch = crest-.45+.20*slide+.64*p-.26*t
                section += .33*split*fork*np.exp(-(branch*4.10)**2)
                mound = np.exp(-((crest+.37+.55*p)/.24)**2)
                section += .21*mound*smooth(.041+1.67*noise(t*l,v*81.,2570,seed+102))
                section += .051*noise(x,y,492,seed+28)*np.exp(-((v-.5)/.84)**2)
                rise *= (.37+.82*slide)*(1.-.64*back)
                crest = crest+.43*p+.289*back+.11*noise(t*l,v*119.,386,seed+44)
                self.tint[i] += power*split*fork*.17*np.exp(-(branch*4.5)**2)
            section += rise*np.exp(-(crest*5.03)**2)
            section *= .92+.215*noise(x,y,3602,seed+17)+.048*self.rough[i]
            section += .27*np.exp(-((v+1.24+.36*n)*2.89)**2)*smooth(.46-.86*n)
            # Interrupted high spots and a cooler band of old basalt.
            self.tint[i] += .094*power*section
            self.tint[i] -= .141*power*np.exp(-((v-.29)/.41)**2)
            self.iron[i] -= .019*section*power
        self.h[i] += h*power*section

    def crater(self,cx,cy,r,d,seed,ghost=False,slump=False,notched=False):
        """d is rim-to-bed depth divided by radius. A flooded floor sits
        under old rings. In recent craters vary rim height around the wall."""
        i,x,y = self.patch(cx,cy,2.6*r)
        if len(i)<7: return
        rng = Random(seed)
        a,b,c = (rng.uniform(-pi,pi) for _ in range(3))
        squish = rng.uniform(.943,1.06)
        t = np.arctan2(y,x)
        z = np.hypot(x,y*squish)/r
        wear = .012 if d>.27 else .021
        radial = (np.sin(3*t+a)+.66*np.cos(5*t+b)+.28*np.sin(9*t+c)
                  +.12*np.cos(19*t-a)+.06*np.cos(37*t+c))
        # Collapse of the crest is local to the upper wall. Do not carry
        # radial fractures all the way into accumulated debris on the floor.
        z *= 1.+(.51+.49*smooth((z-.70)/.31))*wear*radial+.0012*self.rough[i]
        if notched:
            notch = np.exp(-136*(1.-np.cos(t-1.77-b*.48)))
            z *= 1.-.063*notch
        rim = .165 + .023*np.cos(5*t+a)+.0045*np.sin(t*15+b)+.004*self.rough[i]
        if notched: rim += .061*notch
        # Rounded excavation profile, flatter where old lava covered the bed.
        mound = np.exp(-((z-1.015)/(.244 if ghost else .181))**2)
        tail = np.exp(-((z-1.064)/.456)**2)
        edge = .60*mound+.40*tail
        hole = np.maximum(0.,1.-z*z)**1.32
        height = rim*edge - .83*hole
        # Fine aprons washed down the walls, bounded by the fall line.
        talus = np.exp(-((z-.91)/.274)**2)
        falls = noise(x,y,.106*r,seed+19) + .4*noise(x,y,.057*r,seed+591)
        height += .009*talus*falls
        # Outcrops at a new impact are cut through on the inside and
        # rounded on the outside. Run radial debris toward a flatter floor.
        if not ghost:
            fresh_wall = smooth((d-.19)/.167)
            bed = .135+.099*cos(a)
            wall = 1.-smooth((z-bed)/(1.026-bed))
            crest = np.exp(-((z-.981)/(.091+.029*sin(c)))**2)
            profile = rim*(.52*crest+.48*tail)-.83*wall
            runout = np.exp(-((z-.743)/.243)**2)
            clefts = noise(x/(.24+z),y/(.24+z),.13*r,seed+34)
            chips = .023*talus*(.59*falls+.56*clefts+.29*self.rough[i])
            slump_band = .036*runout*(np.maximum(0.,clefts+.48*falls)-.24)
            height += fresh_wall*(profile-height+chips+slump_band)
            self.tint[i] += fresh_wall*(.241*crest+.154*runout*clefts)
            # Older interiors sit half full, with low crescent walls poking
            # through the younger deposit on only part of a former lip.
            if d<.222 and r>390.:
                flow = .61+.28*np.cos(t+a)+.114*falls
                height = np.maximum(height,-.406+.026*falls*hole)
                height *= .25+.75*smooth(.22+flow)
                self.tint[i] -= .102*hole*smooth(.61+flow)

        if ghost:
            flood = smooth(.53+.69*np.cos(t+a)+.31*np.sin(t*3+c)+.075*self.rough[i])
            high = .64+.31*np.cos(7.*t+a*2)+.39*noise(x,y,.14*r,seed)
            crown = np.exp(-((z-1.054)/.070)**2)
            height = (.025+flood)*(.27*edge+.269*crown*high)-.139*smooth((.98-z)*4.)
            # Localised collapses on a much broader, broken scarp.
            height += .084*flood*crown*self.rough[i]
            self.renewal[i] *= .95-.31*smooth((1.04-z)*4.)
            self.tint[i] += (.12*high*crown-.099*smooth((.94-z)*2.15))*flood
        if slump:
            # Scalloped shelf and a fan of fallen material just below it.
            scar = np.exp(-9.4*(1.-np.cos(t+.79-a*.41)))
            height += scar*(.135*np.exp(-((z-.58-.072*falls)/.164)**2)-.148*mound)
            self.tint[i] += .18*scar*talus*(1.+falls)
        self.h[i] += (d*r)*height
        fresh = d**1.45 * (1.15+.52*np.sin(7*t+c)*np.sin(3*t+b))
        if not ghost:
            self.renewal[i] *= 1.-min(d*2.61,.91)*smooth((1.94-z)/.84)
        self.tint[i] += fresh*(.57*tail+.86*edge-.15*hole)
        self.tint[i] += min(1.,3.1*d)**3*.13*np.exp(-((z-.71)/.29)**2)
        self.tint[i] += fresh*.34*np.exp(-((z-.93)/.97)**2)
        self.tint[i] += .054*self.rough[i]*edge + .071*talus*falls
        if r>380. and d>.22 and not ghost:
            # Irregular toes of debris beyond the rim. They thin into
            # a discontinuous skirt of lighter material extending radially.
            apron = np.exp(-((z-1.19)/.356)**2)
            ribs = noise(.61*x/(.60+z),.61*y/(.60+z),r*.054,seed+17)
            fingers = (.61+ribs*.19+.68*falls+.36*np.cos(t*21+a))
            lifting = smooth((fingers-.46)/.83)*apron
            self.h[i] += r*.0074*lifting*smooth((z-.916)/.314)
            self.tint[i] += (lifting*.266 - .031*apron)*smooth(d*4.-.45)
            if seed in (SEED+123,SEED+129):
                # Two young blankets with a thin patchy apron and irregular
                # rays on selected azimuths. Preserve the dark sunward toe.
                self.tint[i] += .284*(1.+.68*ribs+.56*falls)*tail
                self.tint[i] += .067*lifting
                self.h[i] += r*lifting*.012


    def streak(self,cx,cy,r,a,length,width,lift):
        """Soft, broken and outward-fanning ejecta. No geometric decal."""
        i,x,y = self.patch(cx,cy,length*1.2)
        u,v = x*cos(a)+y*sin(a), y*cos(a)-x*sin(a)
        gate = smooth((u-r*.86)/(.56*r))*smooth((length-u)/(.78*length))
        v += width*.39*noise(x,y,r*.7)
        scale = width*(.48+np.maximum(u,0.)/length)
        scud = (.81+.40*self.rough[i]+.69*noise(x,y,r*.46))
        fork = np.exp(-((v/scale+1.32)/.465)**2)
        veil = np.exp(-(v/scale)**2) + .45*fork
        self.tint[i] += lift*gate*veil*np.maximum(.12,scud)

    def dress(self,mark):
        """Work from oldest to youngest. Fresh impacts hide the smaller pits."""
        self.plains()
        for j,(x,y,r,n) in enumerate(SUMMITS): self.massif(x,y,r,SEED+j+39)
        for j,p in enumerate(DIVIDES): self.divide(*p,SEED+151+j)
        for j,(x,y,r,n) in enumerate(BASINS): self.basin(x,y,r,SEED+j+50)
        for j,p in enumerate(GHOSTS): self.crater(*p,.083,SEED+j,ghost=True)
        for j,p in enumerate(DORSA): self.fault(p,j+2,False)
        for j,p in enumerate(RILLES): self.fault(p,j+4,True)
        for j,p in enumerate(BREACHES): self.crater(*p,SEED+745+j)
        for j,(cx,cy,r,d,s,a) in enumerate(GROUPS):
            self.crater(cx,cy,r,d,SEED+311+j,slump=(j in COMMON_LIPS),notched=j==2)
            offset = r+(.42 if j in COMMON_LIPS else .77)*s
            self.crater(cx+offset*cos(a),cy+offset*sin(a),s,d*.89,SEED+921+j)
        for j,(k,u,v,s) in enumerate(BURIAL_PITS):
            x,y,r = GHOSTS[k]
            self.crater(x+r*u,y+r*v,s,.27,SEED+568+j)
        for j,(cx,cy,r,d) in enumerate(PRIMARIES):
            self.crater(cx,cy,r,d,SEED+123+j,slump=j in (0,3,5),notched=j in (0,6))
        for j,p in enumerate(secondaries()): self.crater(*p,FIELD_SEED+j)
        for j,p in enumerate(chains()): self.crater(*p,SEED+789+j)
        for j,p in enumerate(NORTH): self.crater(*p,SEED+615+j,slump=j in (0,3,9),notched=j==10)
        for j,p in enumerate(trains()): self.crater(*p,SEED+835+j)
        self.crater(*mark,MASK_RADIUS,MASK_DEPTH,SEED+119,slump=True,notched=True)
        idx,dx,dy = self.patch(*mark,2.7*MASK_RADIUS)
        rho = np.hypot(dx,dy)/MASK_RADIUS
        self.tint[idx] += (.53+.09*self.rough[idx])*np.exp(-((rho-.867)/.411)**2)
        # The sight is focused on the cabin instruments. Keep a broad
        # mantle visible outside the thin white ring through the glass.
        self.tint[idx] += .178*np.exp(-((rho-1.29)/.273)**2)
        self.crater(mark[0]+1180,mark[1]+245,126,.174,SEED+173)
        self.crater(mark[0]+1472,mark[1]+319,92,.213,SEED+174)
        for a,k,w in RAYS:
            self.streak(*mark,MASK_RADIUS,a,k*MASK_RADIUS,w*MASK_RADIUS,.481)
        for j,directions in ((0,(-2.82,-2.51,-1.03,-.81,.32,.69,1.48,1.74,2.13)),
                             (6,(-2.93,-2.01,-1.54,-.22,-.12,.95,1.79))):
            cx,cy,r,d = PRIMARIES[j]
            random = Random(SEED*2+j)
            for a in directions:
                self.streak(cx,cy,r,a,r*random.uniform(3.4,7.8),
                            r*random.uniform(.181,.512),random.uniform(.32,.71))
        for j,a,length,width,lift in EJECTA:
            self.streak(*GROUPS[j][:3],a,length,width,lift)


def retessellate(mesh,vertices,q,f,tint,renewal,iron):
    """Reset only the shared geometry, preserving its object space and shader."""
    if len(q)+len(f)>FACE_BOUND:
        raise ValueError(f'MARE {len(q)+len(f)} faces over budget of {FACE_BOUND}. Reduce local levels.')
    mesh.clear_geometry()
    mesh.vertices.add(len(vertices))
    mesh.vertices.foreach_set('co',np.asarray(vertices,dtype='f').ravel())
    mesh.loops.add(q.size+f.size)
    mesh.loops.foreach_set('vertex_index',np.r_[q.ravel(),f.ravel()].astype('i'))
    mesh.polygons.add(len(q)+len(f))
    mesh.polygons.foreach_set('loop_start',np.r_[np.arange(len(q))*4,q.size+np.arange(len(f))*3].astype('i'))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(q)+len(f),dtype=bool))
    mesh.update(calc_edges=True)
    attr = mesh.attributes.new('MARE_Basalt','FLOAT','POINT')
    attr.data.foreach_set('value',iron.astype('f'))
    attr = mesh.attributes.new('MARE_Fresh','FLOAT','POINT')
    attr.data.foreach_set('value',np.clip(tint,.54,2.16).astype('f'))
    attr = mesh.attributes.new('MARE_Weathering','FLOAT','POINT')
    attr.data.foreach_set('value',renewal.astype('f'))


class Fines(shared._PlanetShader):
    """Use the shared Moon's fixed geographic coordinates for all wavelengths.
    Derive our microrelief in a tangent projection to keep pits circular.
    """

    def __init__(self,mat):
        self.k = shared._Kit(PREFIX)
        self.mat = mat
        self.nodes = mat.node_tree.nodes
        self.nodes.clear()
        self.link = mat.node_tree.links.new
        self.rows = {}
        self.vector = None

    def ease(self,x,a,b,c=0.,d=1.,step=-2):
        out = self.remap(x,a,b,c,d,step)
        out.node.interpolation_type = 'SMOOTHSTEP'
        return out

    def fine_craters(self,plane,scuff,scale,step,maximum,depth):
        """A shallow paraboloid, a rounded lip and a broad dust halo.
        Vary weathering independently of radius and soften both transitions.
        """
        grain = self.node('TexVoronoi',step)
        grain.voronoi_dimensions = '2D'
        grain.feature = 'F1'
        self.put(grain,'Vector',plane)
        self.put(grain,'Scale',R/scale)
        self.put(grain,'Randomness',.65)
        attr = self.node('SeparateXYZ',step+1)
        self.put(attr,0,grain.outputs['Color'])
        age = self.ease(attr.outputs[0],.105,.87,.069,1.04,step+2)
        # Inverse CDF of dN/dr proportional to 1/r². Ten times as
        # many impacts per unit radius at the small end of each band.
        inv = self.remap(attr.outputs[1],0.,1.,3.25,1.,step+2)
        r = self.math('DIVIDE',maximum,inv,step+3)
        d = self.math('DIVIDE',grain.outputs['Distance'],r,step+3)
        d = self.math('MULTIPLY',d,scuff,step+4)
        bed = self.ease(d,.195,1.021,.84,0.,step+5)
        margin = self.math('ABSOLUTE',self.math('SUBTRACT',d,1.05,step+5),step=step+6)
        lip = self.ease(margin,0.,.39,.16,0.,step+7)
        z = self.math('SUBTRACT',lip,bed,step+8)
        height = self.math('MULTIPLY',z,self.math('MULTIPLY',r,age,step+8),step+9)
        # Only a few of the newest impacts expose a bright splash of rock.
        halo = self.ease(margin,.1,1.88,.46,0.,step+7)
        hot = self.ease(attr.outputs[2],.65,.96,.058,1.63,step+8)
        ash = self.math('MULTIPLY',halo,self.math('MULTIPLY',hot,age,step+9),step+10)
        return self.math('MULTIPLY',height,scale*depth,step+10),ash

    def surface(self,basis):
        self.mat.diffuse_color = shared._rgba(shared.MARE)
        from functools import reduce
        def add(a,b): return self.math('ADD',a,b,2)
        def mul(a,b): return self.math('MULTIPLY',a,b,1)
        # East and north in the moving datum, independent of distance.
        coord = self.v('MULTIPLY',self.coords(),(1,-1,1),-10)
        uv = self.node('CombineXYZ',-8)
        for j in range(2):
            self.put(uv,j,self.v('DOT_PRODUCT',coord,basis[j,:],-9))
        # The very broad field belongs to the photographed highlands.
        albedo = self.tex(bpy.data.images[PREFIX+'.moon_color_8k.jpg'])
        under = self.v('ADD',self.v('MULTIPLY',albedo,(.44,.45,.429),-6),
                       (.057,.0554,.0528),-5)
        # The height texture itself is already in the geometry.
        photo = self.tex(bpy.data.images[PREFIX+'.moon_disp_4k.tif'])
        dust = self.node('Attribute',-5)
        dust.attribute_name = 'MARE_Fresh'
        age = self.node('Attribute',-5)
        age.attribute_name = 'MARE_Weathering'
        wear = age.outputs['Fac']
        # Optical limb brightening of fine dust. Fixed glints stay off.
        geo = self.node('NewGeometry',-6)
        facing = self.v('DOT_PRODUCT',geo.outputs['Normal'],geo.outputs['Incoming'],-4)
        # Broad phase dependence of regolith. The normal still receives the
        # actual Sun in Cycles. This weak angular term changes reflectance only.
        dust_angle = self.node('VectorMath',-4)
        dust_angle.operation = 'DOT_PRODUCT'
        self.put(dust_angle,0,geo.outputs['Incoming'])
        dust_angle.label = 'Angle from the 5770 K Sun'
        to_sun = dust_angle.inputs[1]
        for g in base.SKY_KEYS:
            to_sun.default_value = base.sun_dir(g)
            to_sun.keyframe_insert('default_value',frame=g)
        base._linear(self.mat.node_tree)
        # At grazing angles, fine soil returns more of the sunlight.
        limb = self.remap(facing,.0,.45,1.737,.937,-3)
        backscatter = self.remap(dust_angle.outputs['Value'],-.91,.89,.725,1.39,-3)
        phase = mul(limb,backscatter)
        iron = self.node('Attribute',-5)
        iron.attribute_name = 'MARE_Basalt'
        under = self.v('MULTIPLY',under,self.v('ADD',(1.,1.,1.),
                       self.v('SCALE',(.94,.02,-1.),iron.outputs['Fac'],-3),-2),-1)
        swell = self.noise(R/720.,3)
        fines = self.noise(R/145.,3)
        splinters = self.noise(R/71.,2)
        n = self.remap(fines,.18,.82,.92,1.08,-6)
        heights = []
        ejecta = []
        buckled = self.v('ADD',uv.outputs[0],self.v('SCALE',swell.node.outputs['Color'],91./R,-8),-7)
        # Break up alignments between generations of small impacts.
        for scale,r,depth,az in MICRO:
            xy = buckled
            if az:
                rot = self.node('VectorRotate',-8)
                rot.rotation_type = 'Z_AXIS'
                self.put(rot,'Vector',buckled)
                self.put(rot,'Angle',az)
                xy = rot.outputs['Vector']
            h,ash = self.fine_craters(xy,n,scale,-7,r,depth)
            heights.append(h)
            ejecta.append(ash)
        texture = self.remap(swell,.2,.82,.919,1.096,-2)
        grain = self.remap(fines,.14,.86,.936,1.083,-2)
        multi = reduce(mul,(dust.outputs['Fac'],texture,grain,phase,add(1.,mul(wear,reduce(add,ejecta)))))
        color = self.v('SCALE',under,multi,3)
        height = reduce(add,[mul(wear,reduce(add,heights)),mul(swell,27.),mul(fines,8.7),mul(splinters,3.54)])
        normal = self.bump(height,1.,1.,step=4)
        bs = self.node('BsdfDiffuse',5)
        self.put(bs,'Color',color)
        self.put(bs,'Roughness',self.remap(photo,.18,.39,.41,.23,0))
        self.put(bs,'Normal',normal)
        self.end(bs)
        out = next(n for n in self.nodes if n.type=='OUTPUT_MATERIAL')
        out.location=(1460,0)


def throw_sites():
    """Exposed basalt blocks from 5 rims and the collapses on 2 rilles.
    At this range a visible point is often several adjacent blocks."""
    rng = Random(SEED+372)
    for (cx,cy,r,*_),n in ((PRIMARIES[0],89), (PRIMARIES[6],52),
                           (NORTH[0],45), (PRIMARIES[5],48), (GROUPS[2],37)):
        lobes = [(rng.random()*tau,rng.uniform(.904,1.46)) for _ in range(8)]
        for _ in range(n):
            theta,extent = rng.choice(lobes)
            a = theta + rng.gauss(0.,.113)
            d = r*(extent+rng.gauss(0.,.11))
            x,y = cx+d*cos(a),cy+d*sin(a)
            # Angular, partly buried bedrock survives close to the crest.
            radius = rng.uniform(12.,18.)+21.*rng.random()**1.55
            yield x,y,radius, a+rng.gauss(0.,.56)
    for j,(params,n) in enumerate(zip(RILLES,(93,57))):
        cx,cy,a,l,w,h = params
        centers = np.array((-.71,-.59,-.251,-.032,.078,.186,.399,.531))
        u = l*(np.array(rng.choices(centers,k=n))+np.array([rng.gauss(0.,.036) for _ in range(n)]))
        v = np.zeros_like(u)
        side = np.array([rng.choice((-1,1))*rng.uniform(.666,1.38) for _ in range(n)])
        # Invert the transverse displacement of the banks.
        for _ in range(4):
            x,y = u*cos(a)-v*sin(a),u*sin(a)+v*cos(a)
            t,across,bend = trace(x,y,params,4+j)
            v += w*(.95+bend*.31)*(side-across)
        for along,offset in zip(u,v):
            yield (cx+along*cos(a)-offset*sin(a), cy+along*sin(a)+offset*cos(a),
                   11.+21.*rng.random()**1.63, a+rng.gauss(0.,.38))


def outcrops(ground,basis):
    """Cast onto the final triangles of the swath. A jagged shoulder above
    the hit point and a broad base below it keep every slab in contact."""
    sites = list(throw_sites())
    x,y = np.array(sites).T[:2]
    dirs = sphere(x,y,basis)
    rng = Random(SEED+408)
    bpy.context.view_layer.update()
    verts,faces,shades = [],[],[]
    placed = 0
    for row,direction in zip(sites,dirs):
        _,_,r,angle = row
        up = Vector(direction)
        hit,loc,normal,_ = ground.ray_cast((R+7500.)*up,-up,distance=23000.)
        if not hit:
            continue
        placed += 1
        # Face a random edge of each slab up the slope or along a fracture.
        side = Vector(basis[0]*cos(angle)+basis[1]*sin(angle))
        t = normal.cross(side).normalized()
        u = t.cross(normal).normalized()
        start = len(verts)
        n = rng.randrange(4,8)
        roof = rng.uniform(.60,1.29)*r
        stretch = rng.uniform(.46,1.11)
        shear = rng.uniform(-.37,.41)
        dx,dy = rng.uniform(-.26,.27),rng.uniform(-.27,.16)
        points = []
        for j in range(n):
            a = (j+rng.uniform(-.213,.214))*tau/n
            points.append(cos(a)*u+sin(a)*stretch*t)
        for p in points:
            verts.append(loc+r*(p*rng.uniform(.81,1.17)-.54*normal))
        for p in points:
            h = roof*(rng.uniform(.49,.89)+shear*p.dot(u))
            verts.append(loc+r*(p*rng.uniform(.55,.91)+dx*u+dy*t)+h*normal)
        verts.append(loc+roof*normal+r*(dx*u+dy*t))
        tone = rng.choices((0,1,2,3),weights=(17,47,21,15))[0]
        faces.append(tuple(reversed(range(start,start+n))))
        for j in range(n):
            a,b = j+start,(j+1)%n+start
            faces.extend(((a,b,b+n,a+n),(a+n,b+n,start+2*n)))
        shades.extend([tone]*(2*n+1))
    if len(faces)+len(ground.data.polygons)>FACE_BOUND:
        raise ValueError('MARE blocks exceed surface budget')
    kit = shared._Kit(PREFIX)
    mats = []
    for i,col in enumerate(('423F3B','5C5A57','726F68','878278')):
        rock = kit.mat('Basalt '+str(i+1),col,rough=.91)
        rock.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value = .046
        mats.append(rock)
    out = kit.mesh('Breccia',verts,faces,None,ground)
    for mat in mats:
        out.data.materials.append(mat)
    out.data.polygons.foreach_set('material_index',np.asarray(shades,dtype='i'))
    out['MARE_blocks'] = placed
    print('MARE lodged blocks',placed,len(faces),'faces')


def build():
    with base.package('MARE'):
        root,o = globe()
        # The child of shared.moon maps the measured geographic frame
        # into the fixed ENU basis at ignition. Leave that rotation in place.
        basis = np.array(o.rotation_quaternion.to_matrix())
        data = lola()
        mark = timing_mark(data,basis)
        x,y,q,f = grid(focus_list(mark))
        p = sphere(x,y,basis)
        swath = Swath(x,y,measured(p,data))
        swath.dress(mark)
        retessellate(o.data,p*(R+swath.h[:,None]),q,f,swath.tint,swath.renewal,swath.iron)
        o.cycles.shadow_terminator_geometry_offset = .21
        Fines(o.active_material).surface(basis)
        outcrops(o,basis)
        o['G111_mark'] = mark
        o['MARE_Maskelyne_radius_m'] = MASK_RADIUS
        root['MARE_Timing_frame'] = G
