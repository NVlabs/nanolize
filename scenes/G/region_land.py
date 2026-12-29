"""The bend of the desert below 001. One moving spherical cap, no extra lights.
Survey coordinates s,t are kilometres in a rotated tangent plane. Height is
metres above MSL. The axis +t follows S4's middle bearing, +s points to the
right of frame. The first break is near (8.5,44), the lower cut near
(6.6,40.4) and the near outlier at (11,24). S5 sees only the southwest reaches of this same cap.

field() makes an erosion height field and pigment masks from the same rock.
gravel() resolves the two closest surfaces. western_field() covers S5.
terrain() samples its heights and adds the spherical sag. The shader reads
the packed masks in moving rock coordinates. The low dust has independent
advection. No runtime Python dependency.
"""
import math
import bpy
import numpy as np
import base
import shared

SEED = 730630
STRIKE = base.TRACK + 49.0
# Geometry spans LAND_R. The detailed drainage field is 64 km square and
# resolves 25 m cells. Keep SIZE divisible by each VALLEY_CUTS stride.
SIZE, SIDE = 2560, 64.
S0, T0 = -32., 16.
DX = SIDE/SIZE
FLOW_STEPS = 7
# Stride, log area threshold, log area span, maximum incision in metres.
VALLEY_CUTS = ((4,1.83,4.14,99.),(2,2.5,4.85,54.))
# One coarse drainage grid resolves the distant ground seen in S5.
WEST_SIZE, WEST_SIDE = 1152, 128.
WEST_S, WEST_T = 56., -4.
BRANCH_SEED = SEED + 77

# Fold tuples are s, t, degrees from s, half-length, width, relative height
# (metres), bow and optional notch station. Move each DRAINS neck with its
# fold. For S4 the first train and both short spurs next to it matter most.
TRAINS = (
    (8.3, 44., 52., 13.3, 1.47, 160., 1.25, .3),
    (-13.3, 51.1, 19., 17.6, 2.64, 102., -2.87, 3.1),
    (1.9, 69.1, 32., 23.7, 1.7, 88., 2.1, -6.2),
)
# Off-axis, cropped by the older flow. The last pair have lost the connecting neck.
SPURS = (
    (12.5, 46.8, 9., 4.1, .71, 84., .43),
    (7.1, 40.9, 21., 4.7, .74, 99., -.86),
    (-18.8, 51.9, 76., 5.8, 1.05, 81., .51),
    (-6.0, 53., -5., 6.3, .85, 81., -.49),
)
OUTLIERS = ((10.8, 23.35, 59., 5.26, 1.27, 96., -.57),
            (-8.3, 46.4, 38., 4.2, .92, 78., -.59))
# Near outlier. Three cross joints in the exposed end of the fold, measured
# along its strike. Position (km), width of soft bed, skew and slip (km).
JOINTS = ((-1.57,.11,.28,.22),(-.64,.16,-.24,-.49),(-.12,.08,-.11,.27))
# Fine gravel near the tip. s and t of the near corner, side in km, and
# number of samples. The microrelief is smaller than one triangle here.
NEAR = (2.,16.5,14.,1400)
RIDGE = (-2.25,30.,20.,1840)
FOLDS = TRAINS + SPURS + OUTLIERS
BASINS = ((-.2, 46., 40., 10.4, 6.2, 43.), (12., 58., 26., 14., 5.2, 50.))
# Distant scarps, almost absorbed by the low air southwest of the mount.
DISTANT = ((85., 79., -30., 32., 6., 91., 4.2),
           (108., 72., -49., 22., 4.2, 111., -2.9),
           (133., 54., -15., 54., 7., 80., 5.1))
# Four dry beds. x,y of neck, angle from s, upstream, downstream, width, fan
DRAINS = ((8.50,44.20,-31.,9.5,10.1,.158,True),
          (-10.46,52.38,-49.,11.7,9.7,.077,True),
          (-3.34,65.52,-53.,11.,10.7,.138,False),
          (10.83,24.51,-25.,6.,7.1,.092,False))
N_FORKS = (11,8,5,9)
BENDS = (.21,-.35,.24,-.19)
# Three worn zones, two redder and one leached. Axes and half-widths in km.
IRON = ((-10.,48.,27.,18.,4.6,.22), (7.,50.,41.,10.,5.4,-.26),
        (9.,26.,53.,13.,5.2,.29))
# Linear twilight radiances. S1 also sees the integrated colour of this cap.
REG = (.0172,.0134,.0139,1.)
OXIDE = (.032,.014,.0076,1.)
SAND = (.039,.0254,.0135,1.)
CLIFF = (.0094,.0077,.0089,1.)
SILT = (.066,.052,.041,1.)
CORE = (.013,.0097,.0109,1.)
EDGE = (.027,.017,.014,1.)
WORLD_LEAK = .23
SCATTER_GAIN = 1.
FOG = (13600.,137000.,.238,.82)  # range limits in m, near and far fractions

# Polar cell density concentrates the shape budget on the visible S4 sector.
ANGLE_BANDS = ((-180.,-37.,30),(-37.,-28.,20),(-28.,28.,588),
               (28.,37.,20),(37.,98.,64),(98.,180.,16))
RADII = ((0.,18.,8),(18.,23.,16),(23.,55.,212),(55.,78.,58),(78.,134.,28))

# Sampling


def sat(x):
    return np.clip(x, 0., 1.)


def smooth(x):
    x = sat(x)
    return x*x*(3.-2.*x)


def bell(d):
    return np.exp(-np.minimum(50.,d*d))


def axes(x, y, angle):
    c,s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return x*c+y*s, y*c-x*s


def noise(x, y, wavelength, key):
    """Broad, rotated value noise for samples on the irregular cap mesh."""
    a = np.random.default_rng(SEED+key).standard_normal((512,512), dtype=np.float32)
    u,v = axes(x/wavelength,y/wavelength,(key*137)%180)
    i,j = np.floor(u).astype(np.int32),np.floor(v).astype(np.int32)
    u,v = smooth(u-i.astype(u.dtype)),smooth(v-j.astype(v.dtype))
    p,q = i & 511,(i+1) & 511
    h,k = j & 511,(j+1) & 511
    return (a[h,p]*(1-u)+a[h,q]*u)*(1-v)+(a[k,p]*(1-u)+a[k,q]*u)*v


def layer(key, scale):
    """Separable interpolation of one octave of the displacements."""
    rng = np.random.default_rng(SEED+key)
    n = max(2, int(SIDE/scale+1))
    a = rng.standard_normal((n+2,n+2),dtype=np.float32)
    for _ in range(2):
        p = np.arange(SIZE,dtype=np.float32)*DX/scale+rng.uniform(0.,.95)
        j = p.astype(np.int32)
        m = smooth(p-j.astype(np.float32))
        a = ((1.-m)*a[:,j]+m*a[:,j+1]).T
    return np.ascontiguousarray(a)


def warp(s,t):
    """Linked buckling and minor dislocations across the sedimentary beds."""
    # Some patches preserve the original strike. Elsewhere the broken
    # cap is easier to dissect across the grain.
    wear = .47+.64*smooth(.54+.48*layer(71,4.1)+.24*layer(72,1.06))
    def shift(k):
        d = 1.28*layer(k,6.8)+.61*layer(k+1,2.32)+.180*layer(k+2,.83)
        d += wear*(.075*layer(k+3,.31)+.034*layer(k+4,.136)+.016*layer(k+5,.062))
        return d
    return s+shift(11),t+shift(21)


def footprint(a,b,rx,ry):
    """Slice in the field enclosing a local structure with room for distortion."""
    def span(p0,p,w):
        return slice(max(0,int((p-p0-w)/DX)),min(SIZE,int((p-p0+w)/DX)+1))
    return span(T0,b,ry),span(S0,a,rx)

# Bedrock and washes


def fold(x,y,params):
    """An asymmetric scarp and back slope. Broken hard beds rise in front."""
    a,b,angle,length,w,h,bow,*gaps = params
    u,v = axes(x-a,y-b,angle)
    ix = abs(u)<length
    r0,r1 = np.zeros_like(x),np.zeros_like(x)
    u,v=u[ix],v[ix]
    v += bow*(u/length*1.65)**2
    v += .71*w*np.sin(u*.36+1.4)*smooth((abs(u)-2.)/6.)
    taper = smooth((1.-abs(u/length))/.54)
    r = v / (w*(.36+.64*taper))
    r *= 1.+.17*np.sin(.49*u+.83)
    dip = bell((r-.2)/1.86)*smooth((r+.28)/.43)
    shoulder = .51*bell((r+.05)/.29)
    traces = (.28*bell((r+.57)/.122)+.18*bell((r+.93)/.086)) * smooth(1.04-.62*np.cos(u*.46))
    if gaps:
        cut = u-gaps[0]+v*.157
        taper *= 1.-.96*bell(cut/(.38+.12*abs(v)))
        # Resistant layers intermittently exposed on the shallow side.
        traces += .18*bell((r-.58)/.163)+.10*bell((r-1.34)/.12)
        if angle<24.:  # older and more dissected
            taper *= .44+.56*smooth(.52+.52*np.cos(u*.72)+.68*np.sin(r*2.1))
        elif angle<42.:
            taper *= .67+.31*np.sin(u*.32+r*2.)
    r0[ix] = h*taper*(dip*.79+shoulder+traces)
    r1[ix] = taper*traces
    return r0,r1


def outcrops(x,y,grain):
    relief,ledges = np.zeros_like(x),np.zeros_like(x)
    for a,b,ang,l,w,h,bow,*gaps in FOLDS:
        d = l+w*3.+5.
        ix = footprint(a,b,d,d)
        if (a,b) == OUTLIERS[0][:2]:
            r,f = jointed_rock(x[ix],y[ix],grain[ix])
        else:
            r,f = fold(x[ix],y[ix],(a,b,ang,l,w,h,bow,*gaps))
        relief[ix] = np.maximum(relief[ix],r)
        ledges[ix] = np.maximum(ledges[ix],f)
    # Pockets of less resistant strata give the hills a ragged foot.
    relief *= np.clip(.89+.115*grain,.37,1.22)
    ledges *= smooth(.72+grain*.42)
    return relief, ledges


def jointed_rock(x,y,grain):
    """Close outlier on the flank of the low wash. Offset the beds on
    either side of each fracture, then let water widen the fracture."""
    a,b,ang,*_ = OUTLIERS[0]
    u,v = axes(x-a,y-b,ang)
    slide = .18*grain+.058*noise(x,y,.094,103)
    broken = np.zeros_like(u)
    for station,width,skew,slip in JOINTS:
        d = u-station+v*skew+.089*grain+.055*np.sin(7.8*v)+.029*np.sin(17.*v+grain)
        slide += slip*smooth(.5+d/(width*1.63))
        broken = np.maximum(broken,bell(d/width))
    dx,dy = axes(0.,slide,-ang)
    r,f = fold(x+dx,y+dy,OUTLIERS[0])
    # Two scarps run out past the opening throat and end in sand.
    chip = smooth(.72+.62*grain)*smooth(1.-abs(u+.45)/3.7)
    apron = (.93*bell((v+slide+.98)/.127)+.54*bell((v+slide+1.73)/.18))*chip
    r = (r+apron*47.)*(1.-.52*broken)
    f = (f+.33*apron)*(1.-broken)
    return r,f


def plain(x,y):
    z = 22.*layer(41,14.) + 9.*layer(42,3.8)
    pool = np.zeros_like(x)
    for a,b,angle,u,v,h in BASINS:
        p,q = axes(x-a,y-b,angle)
        d = bell(p/u)*bell(q/v)
        z -= h*d
        pool = np.maximum(pool,d)
    return z,pool


def washes(x,y):
    """Pale thalwegs broken by old bars and two low fans of silt."""
    bed,fan,ravine = np.zeros_like(x),np.zeros_like(x),np.zeros_like(x)
    rng = np.random.default_rng(BRANCH_SEED)
    for i,(a,b,angle,up,down,w,apron) in enumerate(DRAINS):
        ix = footprint(a,b,max(up,down)+7.,max(up,down)+7.)
        u,v = axes(x[ix]-a,y[ix]-b,angle)
        ix_local = (u>=min(-up,-.76*up-5.)) & (u<=max(down,.41*down+9.)) & (abs(v)<11.)
        u,v=u[ix_local],v[ix_local]
        run = smooth((u+up)/3.)*smooth((down-u)/3.)
        # Cross joint in the throat. Tributaries meet at oblique angles.
        g = v+(.39+i*.055)*np.sin(u*(.79+i*.016))+.14*np.sin((2.13+i*.27)*u)
        g += BENDS[i]*u*np.sin(.51*u+i)*smooth((abs(u)-2.)/6.)
        width_noise = .79 + .24*np.sin(2.55*u+i) + .12*np.sin(u*6.3)
        width = w*width_noise*(.93+.18*np.cos(u*1.43)+.27*u/down)
        body = (bell(g/width)*.84 + .26*bell(g/(width*3.9)))*run
        # Reoccupied bars through the broader parts of the bed.
        twin = bell((g+.22*np.sin(1.33*u)+.097)/(.51*w))
        body = np.maximum(body,twin*run*.47)
        trough = bell(g/(.45+width*3.))*run
        for j in range(N_FORKS[i]):
            joint = rng.uniform(-up*.76,down*.61)
            l = rng.uniform(1.48,5.)
            # A tributary contributes only in the interval ending at its junction.
            active = (u<joint) & (u>joint-l)
            off = (u[active]-joint)/l
            d = g[active] + (1 if j%2 else -1)*off*rng.uniform(1.25,4.5)+.12*np.sin(off*8.4)
            branch = bell(d/(w*rng.uniform(.33,.72)))*smooth((off+1.)*1.8)*smooth(-off*18.)
            body[active] = np.maximum(body[active],branch*rng.uniform(.44,1.02))
        if apron:
            k = u-down*.41
            fanwidth = .18+.60*np.maximum(.001,k)
            deposit = smooth(k/.86)*bell(k/3.5)*bell(g/fanwidth)
            toes = bell((g+k*.19)/w)+bell((g-k*.29)/(.91*w))
            deposit *= .79+.57*toes
            body *= 1.-smooth(k/2.4)
            fan[ix][ix_local] = np.maximum(fan[ix][ix_local],deposit)
        bed[ix][ix_local] = np.maximum(bed[ix][ix_local],body)
        ravine[ix][ix_local] = np.maximum(ravine[ix][ix_local],trough)
    return bed,fan,ravine

# Runoff and deposition


def soften(a,k=1):
    b = (np.roll(a,k,0)+np.roll(a,-k,0)+a*2.)*.25
    return (np.roll(b,k,1)+np.roll(b,-k,1)+b*2.)*.25


def catchment(z):
    """Steepest descent to eight neighbours. Accumulate catchment area in
    parallel by doubling path lengths. Cells ending in a pan leave the flow."""
    n = z.size
    # Uneven friction breaks cardinal streaks in gentle alluvium. All routes
    # still run downhill. Reuse a field for the eight neighbouring faces.
    friction = np.random.default_rng(SEED+n).uniform(.75,1.25,z.shape).astype('f')
    drop = np.zeros_like(z)
    descent = np.zeros_like(z,dtype=np.int32)
    for j,i in ((1,0),(0,-1),(-1,0),(0,1),(1,-1),(-1,-1),(-1,1),(1,1)):
        slope = (z-np.roll(z,(-j,-i),(0,1)))*(.707107 if i*j else 1.)
        slope *= np.roll(friction,(-j,-i),(0,1))
        descent[slope>drop] = j*z.shape[1]+i
        np.maximum(drop,slope,out=drop)
    descent[[0,-1],:] = 0
    descent[:,[0,-1]] = 0
    dest = np.arange(n+1,dtype=np.int32)
    dest[:-1] += descent.ravel()
    dest[:-1][descent.ravel()==0] = n
    area = np.ones(n+1,dtype=np.float32)
    for _ in range(FLOW_STEPS):
        area += np.bincount(dest,weights=area,minlength=n+1)
        dest = dest[dest]
    return area[:-1].reshape(z.shape)


def expand(channel,factor):
    """Interpolate from coarse cell centres."""
    u=np.arange(SIZE,dtype=np.float32)/factor
    i=u.astype(np.int32)
    j=np.minimum(i+1,len(channel)-1)
    w=u-i.astype(np.float32)
    for _ in range(2):
        channel=((1.-w)*channel[:,i]+w*channel[:,j]).T
    return channel


def rock_drainage(h,foot):
    """Distance to the piedmont through a field of weathered rock.
    Branches seek the shortest route to an outlet that keeps to lower
    elevations. Breach shallow depressions in the plateau on the way."""
    # The two main passes use 100 m and 50 m cells. Outlets lie all around
    # the hills. A smooth variation in hardness makes the heads converge.
    n=h.size
    rng=np.random.default_rng(SEED+19)
    d=np.where(foot<2.,0.,1.e6).astype('f')
    d[[0,-1],:]=0.
    d[:,[0,-1]]=0.
    active=np.nonzero(d.ravel())[0]
    # The southwest pass uses a rectangular catchment. Move one full
    # row in the flattened height field to reach its north/south cells.
    stride=h.shape[1]
    offsets=np.array([-1,1,-stride,stride,1+stride,1-stride,-1+stride,-1-stride])
    l=np.array([1.]*4+[1.414214]*4,dtype='f')
    dest=np.full(n+1,n,dtype=np.int32)
    others=active[:,None]+offsets[None,:]
    z=h.ravel()
    fault=rng.standard_normal(h.shape,dtype='f')
    delay=np.clip(1.+.31*fault+.66*soften(fault)+1.16*soften(soften(fault),2),.24,2.33)
    # Cost is small out on the basic slope, high if runoff has to cross a divide.
    travel=l[None,:]*delay.ravel()[others]*(.65+.011*foot.ravel()[others])
    travel+=np.maximum(0.,z[others]-z[active,None])*.48
    d=d.ravel()
    rows=np.arange(len(active))
    for _ in range(94):
        vals=travel+d[others]
        i=vals.argmin(axis=1)
        best=vals[rows,i]
        if not np.any(best<d[active]):
            break
        d[active]=np.minimum(best,d[active])
    dest[active]=others[rows,i]
    area=np.ones(n+1,dtype='f')
    for _ in range(FLOW_STEPS):
        area+=np.bincount(dest,weights=area,minlength=n+1)
        dest=dest[dest]
    return area[:-1].reshape(h.shape)


def old_valleys(z,rock):
    """Dissect the plateau first, before finer runoff follows its relief.
    Runoff concentrates into trunk valleys. Widen the deep cuts by letting
    steep walls slump at an angle of repose, leaving long interfluves."""
    scars = np.zeros_like(z)
    strength = smooth((rock+4.)/106.)
    for factor,start,spread,depth in VALLEY_CUTS:
        h=soften(soften(z,2))[::factor,::factor]
        foot=soften(soften(rock[::factor,::factor]),2)
        h=soften(h)
        flow=rock_drainage(h,foot)
        core=smooth((np.log(flow)-start)/spread)
        reach=core
        for _ in range(4):
            edge=np.maximum(np.roll(reach,1,0),np.roll(reach,-1,0))
            side=np.maximum(np.roll(reach,1,1),np.roll(reach,-1,1))
            corners=np.maximum(np.roll(edge,1,1),np.roll(edge,-1,1))
            reach=np.maximum(reach,np.maximum(np.maximum(edge,side)-.329,corners-.465))
        bed=expand(.4*reach+.6*soften(reach),factor)
        z -= bed*(.062+.90*strength)*depth
        scars += bed
    return scars


def weather(z,rock,grain):
    """Cut tributary gullies with runoff. Smaller forks carry less pale debris."""
    old = old_valleys(z,rock)
    area = catchment(soften(z)+.087*grain)
    drainage = smooth((np.log(area)-1.2)/4.62)
    veins = soften(drainage)
    apron = soften(soften(veins,2),4)
    strength = smooth((rock+8.)/69.)
    z -= (veins*13.+apron*21.)*(.023+.977*strength)
    z = soften(z)
    # Fine relief for the southern skylight. Coarse relief lives in the mesh.
    dy,dx = np.gradient(z,DX*1000.)
    grade = np.sqrt(dx*dx+dy*dy)
    south = np.clip(-(.80*dx+.60*dy),-.40,.45)
    return z,grade,south,.84*veins,old


def lee_sand(rock):
    """Assume older NE winds left trails of sand behind projections in the reg.
    Carry the mask WSW (+s), blur it across-wind and lose load with distance."""
    tail=smooth((rock-4.)/63.)
    for k in (1,2,4,8,16,32,64):
        adv=np.roll(tail,k,1)
        adv[:,:k]=0.
        if k>=4:
            w=max(1,k//7)
            adv=(np.roll(adv,w,0)+adv*2.+np.roll(adv,-w,0))*.25
        tail=np.maximum(tail,adv*math.exp(-k*DX/2.44))
    salt=tail*smooth((48.-rock)/41.)
    # Taper the first fetch length at the outside of the field.
    salt[:,:127]*=smooth(np.arange(127,dtype=np.float32)/127.)
    return salt


def bedding(x,y,rock,grain):
    """Two inclined hard beds and narrow shelves below the first break.
    Their dark lip follows the bed, shedding fines onto the bench below.
    Both are breached by old gullies and disappear under the fans."""
    rims = np.zeros_like(x)
    toes = np.zeros_like(x)
    cap = smooth(.42+.43*layer(73,1.6)+.28*layer(74,.39)+.10*grain)
    for a,b,angle,length,w,h,*_ in (TRAINS[0],TRAINS[1],OUTLIERS[0]):
        d = length+w*3.+4.
        ix = footprint(a,b,d,d)
        u,v = axes(x[ix]-a,y[ix]-b,angle)
        # Disturbed plane height above the foot of the scarp.
        h0 = .41*h+10.2*v+2.85*u+4.2*grain[ix]
        q = rock[ix]-h0
        show = smooth((rock[ix]-6.)/30.)*smooth((length-abs(u))/2.4)
        show *= smooth((2.65*w-abs(v))/w)*(.22+.78*cap[ix])
        bands = bell((q-8.)/9.)+.69*bell((q+17.)/6.)
        shelf = bell((q+5.)/7.)+.66*bell((q+26.)/5.)
        rims[ix] = np.maximum(rims[ix],show*bands)
        toes[ix] = np.maximum(toes[ix],show*shelf)
    rock += 7.*rims - 2.5*toes
    return rims,toes


def terrace(x,y,grain):
    """Old, very low bedding in the gaps. Patchy desert pavement survives
    above country which has been flushed of its iron-stained surface."""
    q = .69*layer(8,4.35)+.26*layer(9,1.58)+.126*grain
    p = .43*x-.68*(y-48.)+.003*y*x+2.3*q
    beds = .36*bell((p+7.2)/1.58)+.16*bell((p+3.51)/.27)
    beds += .44*bell((p-4.82)/1.96)+.17*bell((p-6.9)/.31)
    beds += .31*bell((p-13.04)/.83)+.25*bell((p-13.85)/.19)
    return beds*smooth(.76+q+.22*grain)


def deposit(rock,ledges,grain,grade,south,veins,old,bed,fan,pool,sand,layers,reg):
    """Red channel stores dark stone, green stores light silt, blue stores
    the small-scale response of slope and sediment to the low skylight."""
    rim,toe = layers
    crust = smooth((rock+10.*grain+grade*131.-8.)/108.)
    crust = np.maximum(crust,.97*smooth(ledges/.36))
    crust *= .65+.35*smooth(grain+.71)
    crust *= .86+.14*smooth(.4+grade*4.)
    # Pale fractures on some south-facing slopes.
    crust *= 1.-.16*smooth(.43+layer(75,.84)+grain*.6)*smooth((south+.04)*7.)
    crust += rim*.35+reg*.71
    crust *= 1.-.24*toe
    abandoned = smooth((old-.025)/1.40)
    crust *= 1.-.79*abandoned
    wash = sat(.58+.36*layer(63,1.71)+.20*layer(64,.34))
    crust *= 1.-.42*sand
    # Fines spread beyond the dry beds onto the surrounding piedmont.
    # Keep the unbroken desert pavement darker away from the basins.
    fill = (.032+.047*wash)*sat(1.-crust)
    fill += .125*pool+.84*wash*bed+.51*fan*wash+.17*sand
    fill += veins*(.27+wash*.57)*sat(.26+.53*wash+rock/134.)
    fill += abandoned*(.035+.33*wash)*(.33+.67*smooth(rock/56.))
    exposure = .50+.79*south+(.011+.030*crust)*grain+.028*layer(66,1.82)
    exposure -= rim*.064
    fill += (.035+.18*wash)*toe
    exposure += .053*toe
    exposure += (.014+.049*crust)*layer(65,.083)
    # Fine runoff in the low foreground follows the broader, filled bed.
    # Where the trough cuts hard rock, leave occasional gravel bars in it.
    bar = smooth(.52+layer(83,.23)+.33*grain)*smooth(.5+layer(84,.088))
    fill *= 1.+.52*bar*sat(2.*bed+abandoned)
    crust += .38*bar*bed
    return sat(crust),sat(fill),sat(exposure)

# Re-exposed strata and fans in survey coordinates before flight motion.
# The first three cuts pass directly above the registration in S4.
# Stream centreline control points from high to low, half-width in
# metres, sediment load, then length and direction of the buried fan.
PASSES = (
    (((1.2,43.1),(2.95,42.4),(4.2,42.36),(4.91,41.72),
      (5.96,40.62),(6.56,40.33),(7.16,39.79),(8.,39.43),
      (8.51,38.75),(9.56,38.31),(10.16,37.84)), 70., 1.08, (4.8,-32.)),
    (((.06,40.53),(1.19,40.23),(2.6,39.18),(3.42,39.23),
      (4.14,38.85),(4.39,38.32),(5.38,37.7),(5.7,36.9),
      (6.32,36.31),(6.56,35.32)), 53., 1., (3.66,-69.)),
    (((-1.62,37.7),(-.85,37.1),(1.61,37.04),(2.81,36.67),
      (3.37,36.56),(3.65,35.64),(4.29,35.16),(4.53,34.26),
      (5.74,32.66),(5.71,31.82)), 34., .69, None),
    (((-8.82,47.91),(-8.4,46.27),(-7.19,45.04),(-7.41,44.14),
      (-6.68,42.89),(-5.49,42.18),(-4.83,40.91),(-4.7,39.04)), 49., .58, None),
    (((6.21,30.45),(7.14,28.62),(7.5,26.81),(7.94,25.19),
      (8.84,24.59),(9.14,24.12),(10.2,23.71)), 45., .81, None),
    (((8.94,23.72),(8.11,22.95),(7.91,22.18),(7.08,21.66),
      (6.68,20.61),(5.19,19.7),(4.85,18.66)), 32., .82, None),
)
# Overlapping shoulders of resistant beds, two of them almost buried.
# Origin, strike, length, scarp heights, bow, inter-bed offsets and throw.
RIBS = (
    (5.50,38.67,51.,5.34,26.,.15,(0.,.238,.635),.28),
    (7.62,41.4,33.,4.17,19.,-.29,(0.,-.177),-.39),
    (3.22,41.69,42.,5.8,17.,.47,(0.,.377),.42),
    (-8.96,45.47,36.,5.36,17.,.45,(0.,-.33),.27),
    (8.31,22.46,61.,4.10,21.,-.47,(0.,.17,.465),-.28),
    (8.9,25.6,47.,3.65,15.,.42,(0.,-.29),.31),
    (.86,40.9,18.,4.62,13.,.33,(0.,-.173),.23),
    (6.15,20.45,24.,3.58,14.,-.38,(0.,.31),-.34),
    (4.3,35.24,44.,2.39,17.,.18,(0.,-.164),-.13),
)


def alluvium(z,fields):
    """Dissect the last hard beds and fans. Use a single warped projection
    for channels and tributaries so that they meet even after meandering.
    Keep very dark patches of gravel between pale branches on the fans."""
    stone,silt,light = fields
    crop = footprint(0.,35.,22.,18.)
    a,b = crop
    s = S0+(np.arange(b.start,b.stop,dtype='f')+.5)*DX
    t = T0+(np.arange(a.start,a.stop,dtype='f')[:,None]+.5)*DX
    def octave(seed,scale):
        # Interpolate the smaller field at metre-based spacings.
        rng = np.random.default_rng(SEED+seed)
        x,y = [(q-q.min())/scale+rng.uniform(.2,1.1) for q in (s,t.ravel())]
        v = rng.standard_normal((int(y.max())+2,int(x.max())+2),dtype='f')
        for p in (x,y):
            j = p.astype('i')
            f = smooth(p-j.astype('f'))
            v = ((1.-f)*v[:,j]+f*v[:,j+1]).T
        return np.ascontiguousarray(v)
    def distort(k):
        return (.117*octave(k,.671)+.052*octave(k+1,.28)
                +.027*octave(k+2,.118)+.013*octave(k+3,.052))
    x,y = s+distort(133),t+distort(146)
    erosion = octave(166,1.34)+.58*octave(167,.304)+.19*octave(168,.082)
    broken = octave(178,.129)+.52*octave(179,.062)+.29*octave(180,.032)
    damp = .46+.54*smooth(.61+.46*erosion+.19*broken)
    # Limit each calculation to the small patch that contains it.
    def patch(s0,t0,s1,t1,extra):
        i,j = footprint((s0+s1)*.5,(t0+t1)*.5,abs(s1-s0)*.5+extra,abs(t1-t0)*.5+extra)
        return (slice(max(0,i.start-a.start),i.stop-a.start),
                slice(max(0,j.start-b.start),j.stop-b.start))

    bed = np.zeros_like(x)
    channel = np.zeros_like(x)
    fan = np.zeros_like(x)
    lag = np.zeros_like(x)
    relief = np.zeros_like(x)
    scree = np.zeros_like(x)
    toe = np.zeros_like(x)
    rng = np.random.default_rng(SEED+742)

    # A faulted lip with a narrow dark exposed face and a more gradual
    # surface on the high side. Vary its dip across the family of beds.
    for k,(s0,t0,angle,length,h,bow,beds,throw) in enumerate(RIBS):
        ix = patch(s0,t0,s0,t0,length*.54+2.6)
        w = broken[ix]
        e = erosion[ix]
        u,v = axes(x[ix]-s0,y[ix]-t0,angle)
        a0 = u*2./length
        run = smooth((1.-np.abs(a0))/.36)
        cut = u+.51*v-.37+.047*e
        v = v+bow*(a0*a0-.25)+throw*(smooth(.5+cut/.24)-.5)
        run *= (1.-.84*bell(cut/.15))*damp[ix]
        for j,spacing in enumerate(beds):
            p = v-spacing*(1.+.28*a0)+.014*w+.053*np.sin(u*2.1+j)
            width = .136/(1.+.65*j)
            f = p/width
            taper = run*smooth(.96+.39*e+.20*w-.15*j+.27*np.sin(k+u*(2.45-j*.71)))
            slab = bell(f/1.82)*smooth((f+.29)*1.87)*taper
            lip = bell((f+.11)/.65)*taper
            chips = bell((f+.93)/.5)*taper
            relief[ix] += h*(slab+.33*lip)/(1.+.27*j)
            scree[ix] += .87*slab+.91*lip
            toe[ix] += 1.11*chips

    def line(points,width,load,order):
        # Short, disconnected strings of cobble and light fines on the
        # bars. Smallest feeders are only intermittently occupied.
        last = len(points)-1
        for j,((p,q),(r,h)) in enumerate(zip(points,points[1:])):
            ix = patch(p,q,r,h,1.)
            dx,dy = r-p,h-q
            f = sat(((x[ix]-p)*dx+(y[ix]-q)*dy)/(dx*dx+dy*dy))
            off = np.hypot(x[ix]-p-dx*f,y[ix]-q-dy*f)
            along = (j+f)/last
            wear = smooth(along*3.9)*smooth((1.-along)*(6.1 if order==0 else 36.))
            # Leave a few breaks in the smallest dry beds where mineral
            # staining is all that remains from one flood to the next.
            if order:
                wear *= .28+.72*smooth(.82+.52*erosion[ix]+.19*broken[ix])
            breadth = width*(.61+.57*along)*np.clip(.93+.23*erosion[ix]+.21*broken[ix],.46,1.86)
            d = off/breadth
            flux = wear*load*(.34+.66*damp[ix])
            bar = (.69*bell(d)+.38*bell(d/2.05))
            if order==0:
                bar += .12*bell(d/6.1)+.32*bell((d-3.2)/.73)*smooth(.41+erosion[ix])
                channel[ix] = np.maximum(channel[ix],wear*bell(off/(.19+3.*breadth)))
                lag[ix] = np.maximum(lag[ix],flux*bell((d-2.04)/.64))
            bed[ix] = np.maximum(bed[ix],flux*bar)

    def branches(points,width,load,order):
        line(points,width,load,order)
        if order>=2:
            return
        for j in range(1,len(points)-1):
            if rng.random()>(.81 if order==0 else .48):
                continue
            at = np.array(points[j])
            direction = (at-np.array(points[j+1]))+.71*(np.array(points[j-1])-at)
            ang = math.atan2(*direction[::-1])+rng.choice((-1,1))*rng.uniform(.39,.982)
            distance = rng.uniform(.76,2.96) if order==0 else rng.uniform(.42,1.1)
            pts = [at]
            for m in range(3):
                ang += rng.normal(0.,.241)
                pts.append(pts[-1]+np.array([math.cos(ang),math.sin(ang)])*(distance/3.))
            branches(pts[::-1],width*rng.uniform(.57,.83),load*rng.uniform(.71,1.006),order+1)

    for path,width,load,apron in PASSES:
        branches(path,width*.001,load,0)
        if apron is None:
            continue
        length,angle = apron
        p,q = path[-2]
        ix = patch(p,q,p,q,length+2.)
        u,v = axes(x[ix]-p,y[ix]-q,angle)
        e = erosion[ix]
        w = broken[ix]
        a0 = u/length
        spread = .10+.34*np.maximum(.02,u)
        v += .027*e+.025*u*np.sin(u*.83)
        # Distributaries diverge, split and finally vanish under ochre sand.
        deposit = smooth((a0+.11)/.27)*smooth((1.14-a0+.066*e+.033*w)/.58)
        fines = .24*bell(v/spread)
        for arm in (-.35,-.23,-.042,.059,.268):
            d = v-u*arm + .046*np.sin(u*rng.uniform(1.9,4.7)+.14*w)
            fines += bell(d/(.054+.038*sat(a0)))*smooth(.77+.49*e+.15*w)
        fan[ix] += load*deposit*fines*(.58+.42*damp[ix])
    # Cut openings into the relief. The high-frequency side of
    # the same scarps is shaded at 25 m intervals in the packed field.
    ch = sat(channel)
    z0 = z[crop]
    c = stone[crop]
    f = silt[crop]
    l = light[crop]
    delta = relief*(1.-ch) - ch*(3.+24.*c)
    z0 += delta
    dr,dc = np.gradient(delta,DX*1000.)
    c[:] = sat((c+.76*scree+.65*lag)*(1.-sat(ch*.91+fan*.44)))
    f[:] = sat(np.maximum(f*(1.-.47*sat(scree)),.91*bed)+.59*toe+.48*fan)
    l[:] = sat(l+np.clip(-dc*.86-dr*.65,-.37,.48)-.12*lag+.04*fan)
    # A darker, discontinuous varnish on the upper bank emphasises the
    # break in slope. Pale, leached sand sits in the bottom of the cut.
    l[:] = sat(l + .153*bed - .115*sat(scree) + .15*toe)
    f[:] = sat(f + .16*bed - .04*smooth(.44+erosion)*sat(scree))
    # Remnants of old sheets of windblown sand. Long streaks of darker
    # pavement show through the thinner parts. They split, merge and run
    # out as the wind changes over the lee of each low break.
    sheets = ((-13.,44.5,6.7,2.2,-18.),(-1.,39.2,5.3,1.7,-9.),
              (8.65,35.4,4.16,1.85,-21.),(6.66,21.1,3.43,1.41,-15.))
    for k,(cx,cy,length,width,angle) in enumerate(sheets):
        ix = patch(cx,cy,cx,cy,length*1.74)
        w = broken[ix]
        e = erosion[ix]
        u,v = axes(x[ix]-cx,y[ix]-cy,angle)
        envelope = bell(u/length)*bell(v/width)
        show = smooth((envelope+.088*e-.14)*1.42)*envelope**.35
        show *= sat(1.-1.8*c[ix]-.83*ch[ix]-.97*f[ix])
        along,across = axes(s[ix[1]]-cx,t[ix[0]]-cy,angle)
        across += .12*np.sin(.88*along+k)+.03*(v-across)+.061*e+.01*w
        trains = noise(along*.18,across,.18,431+k)
        trains += .51*noise(along*.13,across,.089,445+k)
        high = smooth(.36+.78*trains+.16*w)
        tail = bell((trains-.31)*3.)*smooth(.71+e+.4*w)
        f[ix] += (.041+.127*high+.164*tail)*show
        c[ix] += .26*show*(1.-high)
        l[ix] += (.057*high+.053*tail-.02)*show
        z0[ix] += 4.3*high*show

    # Small isolated teeth of pavement below each scarp. A soft fan
    # carries much further downwind than does the dark, blunt outcrop.
    # Disturb the leading edges, leave a little sand between the layers.
    ledge = ((-10.6,44.11,27.,2.05,.17), (-9.2,43.57,37.,1.63,.12),
             (-1.33,40.92,26.,1.56,.145), (1.14,39.12,51.,1.83,.19),
             (3.24,35.41,31.,2.57,.23), (6.03,37.37,38.,1.06,.15),
             (9.14,27.65,46.,2.15,.23), (5.73,20.81,48.,1.61,.19))
    detritus = np.zeros_like(c)
    for k,(cx,cy,strike,length,width) in enumerate(ledge):
        ix=patch(cx,cy,cx,cy,length+1.51)
        e,w=erosion[ix],broken[ix]
        u,v=axes(x[ix]-cx,y[ix]-cy,strike)
        # En echelon offsets of hard pavement. Each diminished ridge
        # terminates in a train of much smaller fragments.
        reach=smooth(1.31-abs(u/length))*(1.-ch[ix])
        reach*=smooth(.78+.35*e+.27*w)
        v+=.076*e+.131*(u/length)**2
        rib=v/width
        cap=bell(rib)*smooth(.65-.51*rib+.41*w)
        cap+=.64*bell((rib+1.38)/.44)*smooth(.55+e+.38*w)
        cap+=.43*bell((rib-1.61)/.84)*smooth(.29-e+.25*w)
        base=reach*cap
        cuts=bell((rib+.62)/.28)*reach*smooth(.23+.5*w+.61*e)
        detritus[ix] = np.maximum(detritus[ix],base)
        f[ix] += .34*cuts
        z0[ix] += 13.8*base
        l[ix] += .16*cuts-.104*base
    c += .93*detritus
    f *= 1.-.72*detritus
    lee = np.zeros_like(f)
    # Drift to +s, slightly to -t. Sand accumulates behind the obstructions.
    for j in (2,5,9,14,20,29,43,62):
        side = -int(j*.22)
        moved = np.roll(detritus,(side,j),axis=(0,1))
        moved[:,:j]=0.
        if side:
            moved[side:]=0.
        lee = np.maximum(lee,moved*math.exp(-j/31.))
    tail = sat(lee-detritus)
    f += .31*tail
    l += .055*tail


# Assembly of the spherical cap


def field():
    """Resolve the small drainages at a finer scale than the body of the cap."""
    s = S0 + (np.arange(SIZE,dtype=np.float32)+.5)*DX
    t = T0 + (np.arange(SIZE,dtype=np.float32)[:,None]+.5)*DX
    x,y = warp(s,t)
    z,pool = plain(x,y)
    grain = layer(43,1.24)+.60*layer(44,.45)+.32*layer(45,.17)+.18*layer(46,.075)
    rock,ledges = outcrops(x,y,grain)
    bed,fan,ravine = washes(x,y)
    rock *= 1.-.82*ravine
    layers = bedding(x,y,rock,grain)
    reg = terrace(x,y,grain)
    sand = lee_sand(rock)
    z += rock+(1.8+rock*.023)*grain-5.*ravine+3.5*sand+18.*reg
    z,grade,south,veins,old = weather(z,rock,grain)
    color = deposit(rock,ledges,grain,grade,south,veins,old,bed,fan,pool,sand,layers,reg)
    alluvium(z,color)
    # The southern edge light is diffuse. Preserve high spatial frequencies
    # where a sharp ledge or light sand bed would otherwise be lost at f/8.
    for k,c in enumerate(color):
        c[:] = sat(c+(c-soften(soften(c),2))*(.56,.85,.73)[k])
    return soften(z),color


def store_field(fields,name="Reg and channels"):
    """Save data directly into the .blend. No external raster is read or written."""
    size = fields[0].shape[0]
    im = bpy.data.images.new('LAND_'+name,width=size,height=size,
                             alpha=False,float_buffer=False,is_data=True)
    data = np.ones((size,size,4),dtype=np.float32)
    for i,m in enumerate(fields):
        data[:,:,i] = m
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    return im


def gravel(height,fields,tile):
    """Reconstruct small scale relief from the eroded hills and piedmont.
    Fine runoff follows the older, wider valleys. On the steep, exposed
    side cut across the beds. Silt settles behind the broken cap."""
    s0,t0,side,n = tile
    step = side/n
    q = (np.arange(n,dtype='f')+.5)*step
    s,t = s0+q[None,:],t0+q[:,None]
    def resample(arr):
        for v in ((s0+q-S0)/DX-.5,(t0+q-T0)/DX-.5):
            j = np.floor(v).astype('i')
            f = v-j.astype('f')
            arr = ((1.-f)*arr[:,j]+f*arr[:,j+1]).T
        return arr
    rock,fill,facing = map(resample,fields)
    z = resample(height)
    # Dark sheets of rock split along joints. A second, more closely
    # spaced set of joints truncates their ends. This material response
    # varies with weathering so the terraces come and go in patches.
    u,v = axes(s,t,42.)
    seams = smooth(.39+noise(s,t,.63,98))
    shear = noise(u,v*2.4,.29,95)
    chip = noise(u*2.1,v,.094,96)
    grit = noise(s,t,.036,97)
    split = shear+.56*chip+.34*grit
    cap = smooth((rock-.114)*1.77)
    apron = smooth((fill-.077)*4.07)
    # Basement ledges. The hard edge should cross several valleys before
    # being truncated, so sample the old surface before the last runoff.
    um,vm=axes(s0+.5*side,t0+.5*side,42.)
    strata = z - 7.2*(v-vm) + .55*(u-um) + 3.74*shear+1.47*chip+.65*grit
    if tile==NEAR:
        strata += 34.
    # Four beds of differing thickness and strength.
    # A locally unbroken cap leaves talus just on its exposed downhill lip.
    exposure = sat(.89*cap+.018+rock*.24)
    layer_contact = np.zeros_like(z)
    shelf = np.zeros_like(z)
    fall = np.zeros_like(z)
    for i,(height0,thick,depth) in enumerate(((24.,4.6,.96),(41.,3.9,.65),(78.,7.4,1.),(121.,4.5,.78))):
        f = (strata-height0+2.49*i*np.sin(.65*u))/thick
        bare = smooth(.22+.42*np.sin(.81*u+1.51*i)+.48*seams+.17*chip-.27*apron)
        slab = bell((f-.81)/1.67)*smooth(.96+f)
        lower = bell((f+.49)/.79)
        shelf += slab*depth*bare
        fall += lower*depth*bare
        layer_contact += (7.22*slab-2.54*lower)*depth*bare
    z += layer_contact*exposure
    cap = sat(cap+.35*shelf*exposure)
    z += (.149+cap*(1.81+2.48*seams))*split
    load = catchment(soften(z))
    flow = smooth((np.log(load)-1.52)/4.42)
    gully = .49*flow+.39*soften(flow)+.12*soften(soften(flow),2)
    z -= (7.4*gully+10.4*soften(gully,2))*cap
    unburied = exposure*(1.-.85*gully)
    lip,back=shelf,fall
    # Part of the apparent slope is already in the coarser solution.
    # Accentuate only the slope *change* and grazing skylight on the lips.
    dy,dx = np.gradient(soften(z),step*1000.)
    sun = np.clip(-(.80*dx+.60*dy),-.87,.97)
    face = sun - .72*soften(soften(sun,3),6)
    transfer = .67+.78*seams+.25*split
    visible = gully*sat(transfer)*sat(.023+.64*cap+.18*apron)
    rock *= 1.-.87*visible
    rock += unburied*(.63*lip-.47*back)
    # Fractures expose pale scarps amid the iron varnish. Darken the
    # silt-free face immediately under each scarp.
    flakes = sat((face-.18)*2.2)*smooth(.71+chip+.37*grit)*cap
    fill += (1.-fill)*(.726*visible+.74*back*unburied+.196*flakes)
    fill *= np.clip(1.+.18*split+.14*grit,.57,1.51)
    fill *= 1.-.59*sat(lip)*unburied
    facing += face*cap*.77 + (.018+.042*cap)*split + .04*grit
    facing += unburied*(.16*back-.14*lip)
    return sat(rock),sat(fill),sat(facing)


def oxide(x,y,s,t):
    iron = .47+.24*noise(s,t,9.,53)+.18*noise(s,t,2.8,54)
    for a,b,angle,w,l,intensity in IRON:
        u,v = axes(x-a,y-b,angle)
        iron += intensity*bell(u/w)*bell(v/l)
    return smooth((iron-.091)/.842)


def southwest(s,t):
    """Broad scarps common to the coarse mesh and the distant sediment."""
    x,y = s+3.2*noise(s,t,7.3,11),t+2.2*noise(s,t,6.8,21)
    patina = noise(s,t,7.1,45)+.58*noise(s,t,3.21,46)
    relief = np.zeros_like(x)
    for index,params in enumerate(DISTANT):
        r,_ = fold(x,y,params)
        if index==0:
            # Two older passes, almost completely filled in by wind.
            u0,v0 = axes(x-params[0],y-params[1],params[2])
            r *= 1.-.91*bell((u0+.30*v0-3.1)/2.2)-.66*bell((u0-.18*v0+8.75)/1.7)
        relief = np.maximum(relief,r)
    return x,y,patina,relief


# The tips of the inclined beds under the thin openings in the dust.
# Centre, local strike, half length, width, displacement (m), bow (km).
# These smaller features are beneath the mesh resolution to the southwest.
WEST_BEDS = (
    (78.,76.,-14.,12.7,1.22,39.,.60),
    (92.3,73.,-33.,16.8,1.42,44.,-1.26),
    (83.1,61.4,-46.,8.8,1.09,21.,-1.58),
    (102.,62.,-39.,12.5,2.95,44.,-.97),
    (98.2,51.3,-22.,8.,1.51,28.,.94),
    (112.,33.,-15.,15.7,2.19,35.,-1.27),
    (92.6,39.,-41.,13.2,1.87,32.,-.9),
    (123.,29.,-48.,11.6,1.64,29.,1.48),
    (91.,23.,-19.,9.,1.5,23.,.86),
    (119.,13.,-20.,20.,1.84,31.,1.4),
    (116.,81.,-29.,11.4,2.11,31.,-2.06),
)

def west_beds(s,t,x,y,rock,rough,split):
    """Weather the tilted beds, retaining the inherited strike.
    Drainage fans at the breaks carry pale material onto the flats."""
    dx = WEST_SIDE/WEST_SIZE
    def span(center,origin,reach):
        return slice(max(0,int((center-origin-reach)/dx)),int((center-origin+reach)/dx)+1)
    grain = noise(s,t,.24,112)+.56*noise(s,t,.126,113)
    offset = .22*rough+.24*split+.107*grain
    east = s+.41*(x-s)+offset
    north = t+.38*(y-t)+.13*rough-.2*split-.19*grain
    fines = np.zeros_like(s)
    crust = np.zeros_like(s)
    rng = np.random.default_rng(SEED+259)
    for k,(a,b,ang,half,w,h,bow) in enumerate(WEST_BEDS):
        reach=half+6.*w
        ix = (span(b,WEST_T,reach),span(a,WEST_S,reach))
        u,v = axes(east[ix]-a,north[ix]-b,ang)
        q = rough[ix]
        chip = grain[ix]
        taper = smooth((1.-np.abs(u/half))/.38)
        f = v + bow*(u/half)**2 + .47*np.sin(.49*u+.62*k)
        skirt = np.zeros_like(f)
        opening = np.zeros_like(f)
        debris = np.zeros_like(f)
        for notch in (-.43,.18,.59):
            # Different offsets, cross-dips and fans at each opening.
            along = u - half*(notch+rng.uniform(-.18,.17))
            bank = v*rng.uniform(-.69,.79)
            bend = along+bank+rng.uniform(.42,.87)*np.sin(v*rng.uniform(.58,1.3)+.47*q)
            width = rng.uniform(.29,.76)
            bypass = bell(bend/(width+.08*abs(v)))
            opening = np.maximum(opening,bypass)
            extent = bell(v/rng.uniform(4.2,9.1))
            bed = bell(bend/(.58*width+.055*abs(v)))
            bed += .48*bell((bend+.49*np.sin(.93*v+1.2)+.36*bank)/.25)
            # Smaller washes join before the last open pan.
            for j in range(3):
                cross = v-rng.uniform(-4.5,3.1)
                d = bend+cross*rng.uniform(.5,1.21)*(-1 if j%2 else 1)+.17*chip
                bed += .7*bell(d/.26)*smooth(cross/.56)*bell(cross/2.9)
            trail = extent*(.28*bypass+.79*bed)*smooth(.37+.32*q+.36*split[ix]+.17*chip)
            debris = np.maximum(debris,trail)
        unbroken = taper*(1.-.96*opening)
        for j,distance in enumerate((0.,-.70,-1.08,1.16)):
            d = (f-w*distance*(1.+.105*q))/(w*(.39 if j==0 else rng.uniform(.14,.30)))
            lip = smooth((d+.53)/.71)*bell((d-.17)/1.79)
            exposed = (.16+.84*smooth(.59+.33*q+.41*np.sin(u*.78+1.09*j)+.17*chip))
            ledge = lip*exposed*unbroken/(1.+j*.19)
            skirt = np.maximum(skirt,ledge)
            debris += .41*bell((d+.72)/.63)*exposed*unbroken
        rock[ix] += h*skirt
        crust[ix] = np.maximum(crust[ix],skirt)
        fines[ix] = np.maximum(fines[ix],debris)
    return crust,sat(fines),grain


def western_field():
    """Through 110 km of air, only a handful of incisions are legible.
    Use the same broad relief for the mesh and the finer sediment grid."""
    step = WEST_SIDE/WEST_SIZE
    q = (np.arange(WEST_SIZE,dtype=np.float32)+.5)*step
    s,t = np.meshgrid(q+WEST_S,q+WEST_T)
    x,y,patina,relief = southwest(s,t)
    rough = noise(s,t,1.72,89)+.46*noise(s,t,.62,91)
    rock = relief*np.clip(.90+.28*rough,.12,1.39)
    # The larger of the two passes holds a spread of old ochre sand.
    # Narrow the bed in the neck, then lose the separate strands on the flat.
    a,b,angle = DISTANT[0][:3]
    u,v=axes(x-a,y-b,angle)
    neck=u+.30*v-3.1
    reach=bell(v/9.8)*bell(neck/3.25)
    split=noise(s,t,.86,92)+.47*noise(s,t,.39,93)
    course=neck+.28*rough+.16*split+.79*np.sin(.86*v+.48*patina)
    width=np.clip(.31+.11*rough+.047*abs(v),.18,1.01)
    flat=bell(course/width)+.61*bell((course+.77-.59*np.sin(v))/.26)
    flat+=.54*bell((course-.52-.36*v)/.29)*bell((v-2.2)/5.9)
    spill=reach*(.11+.86*flat)*smooth(.61+.26*rough+.24*split+.21*patina)
    # Dissect the scarps either side of this pass before computing fine runoff.
    flank = bell(v/11.)*bell(neck/11.4)
    # Only this first pass drains the distant plateau. Stop the solve
    # outside its catchment, where the flank weight is already negligible.
    bounds = (slice(int(52./step),int(115./step)),slice(0,int(66./step)))
    mesa=soften(rock)[bounds]
    network=rock_drainage(mesa,mesa)
    valley=smooth((np.log(network)-1.32)/4.8)
    cut=np.zeros_like(rock)
    cut[bounds]=flank[bounds]*(.53*valley+.47*soften(valley))
    rock*=1.-.85*cut
    crust,fines,grain = west_beds(s,t,x,y,rock,rough,split)
    z = 19.*noise(s,t,14.,41)+8.*patina+rock+2.9*rough
    z -= 9.*spill+7.3*fines
    flow = catchment(soften(z))
    bed = smooth((np.log(flow)-1.98)/4.3)
    gully = .53*bed+.47*soften(bed)
    grade = smooth((rock+19.*patina+8.*rough+4.)/84.)
    stone = sat(1.18*grade+.91*crust)*(1.-.66*gully)*(1.-sat(spill+fines*.92))
    fill = (.058+.50*grade)*gully+.76*spill+.34*cut+.51*fines
    z -= 29.*gully*grade
    dy,dx = np.gradient(z,step*1000.)
    light = .50+.071*patina+.046*rough+.035*grain-(.80*dx+.60*dy)*3.27
    light += .05*fines-.19*crust-.075*flank*grade
    return stone,sat(fill),sat(light)


def formation(s,t,z):
    """Sample folds on the mesh. End the field in a long, soft transition
    into the subdued, broad outcrops of the horizon shot."""
    u,v = (s-S0)/SIDE,(t-T0)/SIDE
    # A ragged edge to the last detailed ground under the denser air.
    # Extend the fade where foreshortening compresses the last kilometres.
    far = np.clip(.178+.052*noise(s,t,6.75,81),.103,.25)
    a = smooth(np.minimum.reduce([u,v,1.-u])/.098)*smooth((1.-v)/far)
    p,q = np.clip(u*SIZE-.5,0,SIZE-1.01),np.clip(v*SIZE-.5,0,SIZE-1.01)
    i,j = p.astype(np.int32),q.astype(np.int32)
    p,q = p-i,q-j
    h = (z[j,i]*(1.-p)+z[j,i+1]*p)*(1.-q)+(z[j+1,i]*(1.-p)+z[j+1,i+1]*p)*q
    x,y,patina,relief = southwest(s,t)
    iron = oxide(x,y,s,t)
    rock = smooth((relief+18.*patina+2.)/80.)
    outer = 19.*noise(s,t,14.,41)+8.*patina+relief
    h = outer*(1.-a)+h*a
    # Silt in the more distant basin is almost lost below suspended dust.
    p,q,angle,sx,sy,_ = BASINS[1]
    rx,ry=axes(s-p+.49*(x-s),t-q+.43*(y-t),angle)
    veil=bell(rx/(sx*1.15))*bell(ry/(sy*1.42))
    veil=sat(veil**.86*(.72+.16*patina))
    # A few openings into the reg seen beneath the southwest dust bank.
    # Negative values remove some of the otherwise scattered component.
    window=0.
    for cx,cy,angle,length,width,clear in ((86.,72.,-26.,29.,12.8,.35),
                                        (108.,53.,-42.,24.,8.9,.224),
                                        (117.,28.,-11.,21.,8.1,.15)):
        u0,v0=axes(x-cx,y-cy,angle)
        window=np.maximum(window,clear*bell(u0/length)*bell(v0/width))
    veil-=window*(.79+.21*smooth(.47+.57*patina))
    fields = np.column_stack([rock,veil,sat(.51+.065*patina),iron]).astype('f')
    coords = np.column_stack([u,v,a]).astype('f')
    u,v = (s-WEST_S)/WEST_SIDE,(t-WEST_T)/WEST_SIDE
    w = smooth(np.minimum.reduce([u,v,1.-u,1.-v])/.084)
    west = np.column_stack([u,v,w]).astype('f')
    return base.ROCK_MSL+np.clip(h,-165.,392.),fields,coords,west


def terrain(height):
    """Sea-level sag is sampled by base.ground_z including the actual elevation."""
    angles = np.deg2rad(np.concatenate([np.linspace(a,b,n,endpoint=False)
                                       for a,b,n in ANGLE_BANDS]))
    radii = np.concatenate([np.linspace(a,b,n+1)[1:]
                           for a,b,n in RADII+((134.,base.LAND_R*.001,14),)])
    n = len(angles)
    rng = np.random.default_rng(SEED)
    # Stagger the rows a little to prevent straight spokes on the soil.
    step = np.diff(np.r_[0.,radii])
    arc = np.diff(np.r_[angles,math.pi])
    # Choose the smaller adjacent pitch on each boundary so the transitional
    # rings stay ordered even at the 2.25 km to 312.5 m spacing change.
    step = np.minimum(step,np.r_[step[1:],0.])
    arc = np.minimum(np.minimum(arc,np.roll(arc,1)),np.deg2rad(1.1))
    shape = (len(radii),n)
    r = radii[:,None]+step[:,None]*rng.uniform(-.16,.16,shape)
    r[-1] = radii[-1]
    a = angles+arc*rng.uniform(-.13,.13,shape)
    s,t = np.r_[0.,(r*np.sin(a)).ravel()],np.r_[0.,(r*np.cos(a)).ravel()]
    z,fields,coords,west = formation(s,t,height)
    x,y = axes(s*1000,t*1000,STRIKE)
    z = np.fromiter((base.ground_z(xi,yi,hi) for xi,yi,hi in zip(x,y,z)),float,count=len(z))
    points = np.column_stack([x,y,z])
    i = np.arange(len(points)-n-1,dtype=np.int32)
    j = np.where(i%n==n-1,i-n+1,i+1)
    faces = [(0,int(j[k]+1),k+1) for k in range(n)]
    faces.extend((np.column_stack([i,j,j+n,i+n])+1).tolist())
    mesh = bpy.data.meshes.new('LAND_Bedded stone')
    mesh.from_pydata(points.tolist(),[],faces)
    mesh.update()
    mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    # Detritus channels hold broad rock coverage, basin haze, light and
    # local iron content. Each UV pair carries its blend weight in Z.
    att = mesh.color_attributes.new('LAND_Detritus','FLOAT_COLOR','POINT')
    att.data.foreach_set('color',fields.ravel())
    coord = mesh.attributes.new('LAND_Basin','FLOAT_VECTOR','POINT')
    coord.data.foreach_set('vector',coords.ravel())
    coord = mesh.attributes.new('LAND_West','FLOAT_VECTOR','POINT')
    coord.data.foreach_set('vector',west.ravel())
    return mesh

# Sediment, illumination and the long path through dust


def remap(g,x,col,label,a,b,c=0.,d=1.,ease=False):
    n=g.node('MapRange',col,label)
    if ease:
        n.interpolation_type='SMOOTHSTEP'
    return g.bind(n,[(0,x),(1,a),(2,b),(3,c),(4,d)])


def mix(g,t,a,b,col,label):
    return g.bind(g.node('MixRGB',col,label),[(0,t),(1,a),(2,b)])


def sediment(g,co,im,west,near,ridge):
    units=g.node('Attribute',-20,'Erosion coordinates')
    units.attribute_name='LAND_Basin'
    var=g.node('Attribute',-14,'Far rock, air, value, iron')
    var.attribute_name='LAND_Detritus'
    uv=units.outputs['Vector']
    weight=g.node('SeparateXYZ',-19,'Margin')
    g.bind(weight,[(0,uv)])
    # Sub-texel weathering in rock coordinates, carried with the relief.
    n=g.node('TexNoise',-19,'Abrasion')
    fractured=g.bind(n,[(0,co),('Scale',.0061),('Detail',3.),('Roughness',.58)])
    cut=g.vec('SUBTRACT',n.outputs['Color'],(.5,.5,.5),-18)
    loc=g.vec('ADD',uv,g.vec('SCALE',cut,45./(SIDE*1000.),-17),-16)
    image=g.node('TexImage',-15,'Drainage basins')
    image.image=im
    image.extension='EXTEND'
    data=g.bind(image,[(0,loc)])
    def refined(tile,im,col,name,source):
        s0,t0,side,_=tile
        p=g.vec('SUBTRACT',loc,((s0-S0)/SIDE,(t0-T0)/SIDE,0.),col)
        p=g.vec('MULTIPLY',p,(SIDE/side,SIDE/side,0.),col+1)
        close=g.node('TexImage',col+2,name)
        close.image=im
        close.extension='EXTEND'
        deposit=g.bind(close,[(0,p)])
        radius=g.vec('LENGTH',g.vec('SUBTRACT',p,(.5,.5,0.),col+2),None,col+3)
        blend=remap(g,radius,col+4,name+' reach',.354,.495,1.,0.,True)
        return mix(g,blend,source,deposit,-11,'Fine alluvium')
    data=refined(NEAR,near,-15,'Gravel beds',data)
    data=refined(RIDGE,ridge,-15,'Split strata',data)
    outer=g.node('SeparateXYZ',-13)
    g.bind(outer,[(0,var.outputs['Vector'])])
    far=g.node('Attribute',-15,'West coordinates')
    far.attribute_name='LAND_West'
    distant=g.node('TexImage',-13,'Far tributaries')
    distant.image=west
    distant.extension='EXTEND'
    far_data=g.bind(distant,[(0,far.outputs['Vector'])])
    margin=g.node('SeparateXYZ',-13,'West margin')
    g.bind(margin,[(0,far.outputs['Vector'])])
    flat=g.bind(g.node('CombineXYZ',-12),[(0,outer.outputs[0]),(1,0.),(2,outer.outputs[2])])
    remote=mix(g,margin.outputs[2],flat,far_data,-11,'Low passes')
    values=mix(g,weight.outputs[2],remote,data,-10,'Into the plain')
    split=g.node('SeparateXYZ',-9)
    g.bind(split,[(0,values)])
    rock,silt,light=split.outputs
    sand=g.bind(g.node('TexNoise',-11,'Desert varnish'),[(0,co),('Scale',.00021),
                 ('Detail',5.),('Roughness',.59)])
    frit=remap(g,fractured,-12,'Fractured stone',.28,.73,.85,1.14)
    rock=g.math('MULTIPLY',rock,frit,-8)
    rock.node.use_clamp=True
    grit=mix(g,var.outputs['Alpha'],REG,OXIDE,-8,'Ferric plain')
    ochre=remap(g,sand,-10,'Old sand sheets',.517,.68,0.,.67,True)
    grit=mix(g,ochre,grit,SAND,-8,'Sand on gravel')
    ground=mix(g,rock,grit,CLIFF,-7,'Outcrop')
    ground=mix(g,silt,ground,SILT,-6,'Flood silt')
    salt=remap(g,sand,-9,'Old gravel',.33,.68,.84,1.02)
    relief=remap(g,light,-9,'Horizon on broken faces',.15,.87,.27,1.95)
    # Wind-streaked loess and weathered chips are the last few pixels of detail.
    sandbed=g.vec('ADD',co,g.vec('SCALE',cut,89.,-17),-16)
    v=g.vec('MULTIPLY',sandbed,(.72,1.30,.87),-14)
    grain=g.bind(g.node('TexNoise',-13,'Sandy tongues'),[(0,v),('Scale',.0168),('Detail',2.6),('Roughness',.61)])
    surface=g.math('MULTIPLY',salt,relief,-8)
    fine=remap(g,grain,-12,'Split reg',.36,.642,.85,1.15)
    value=g.math('MULTIPLY',fine,surface,-7)
    return g.vec('SCALE',ground,value,-5),outer.outputs[1]


def low_air(g,co,geo):
    """A drifting near-ground component of the same scatter. Follow the
    sightline to dust 1.45 km above the reg, advect by the flight plus a
    10 m/s northeast wind. The projection gives slightly faster parallax
    than the ground. No moving texture on the rock itself."""
    down = 1450./(base.ALT-base.ROCK_MSL)
    elevated = g.vec('SCALE',geo.outputs['Position'],down,-13)
    air = g.vec('SUBTRACT',co,elevated,-12)
    sec = g.value('Time over the plain',0.,-16)
    for frame in (1,base.LAST):
        sec.default_value=(frame-1)/base.FPS
        sec.keyframe_insert('default_value',frame=frame)
    action=g.tree.animation_data.action
    action.name='LAND_Low dust'
    for fcu in action.fcurves:
        fcu.extrapolation='LINEAR'
        for point in fcu.keyframe_points:
            point.interpolation='LINEAR'
    drift=g.vec('SCALE',(8.,6.,0.),sec,-14)
    air=g.vec('ADD',air,drift,-11)
    a=g.vec('DOT_PRODUCT',air,(.22,.165,0.),-10)
    b=g.vec('DOT_PRODUCT',air,(-.60,.80,0.),-10)
    band=g.bind(g.node('CombineXYZ',-9),[(0,a),(1,b)])
    gust=g.bind(g.node('TexNoise',-8,'Air over the flats'),
                [(0,band),('Scale',.000474),('Detail',4.2),('Roughness',.52)])
    veil=remap(g,gust,-7,'Low dust threads',.474,.699,0.,.266,True)
    return gust,veil


def scatter(g,geo,co,soil,veil):
    p=g.vec('MULTIPLY',geo.outputs['Position'],(1,1,0),-11)
    d=g.vec('LENGTH',p,None,-10)
    # True perpendicular distance to the tilted umbral axis.
    axis_at_msl=(*base.GROUND_AXIS.xy,-base.ALT)
    ray=g.vec('SUBTRACT',geo.outputs['Position'],axis_at_msl,-10)
    along=g.vec('DOT_PRODUCT',ray,tuple(base.U),-9)
    axis=g.vec('SUBTRACT',ray,g.vec('SCALE',tuple(base.U),along,-8),-7)
    rr=g.vec('LENGTH',axis,None,-6)
    pen=remap(g,rr,-5,'Soft southern limb',base.R_UMBRA-42000,base.R_UMBRA+39500,0.,1.,True)
    dust=g.bind(g.node('TexNoise',-9,'Uneven air'),[(0,co),('Scale',.000039),('Detail',4.)])
    extra=remap(g,dust,-8,'Dust depth',.24,.72,-19000.,26600.)
    path=g.math('ADD',d,extra,-7)
    fog=remap(g,path,-5,'Suspension',*FOG,ease=True)
    bank=g.math('MAXIMUM',veil,0.,-5)
    gap=g.math('MINIMUM',veil,0.,-5)
    fog=g.math('ADD',fog,g.math('MULTIPLY',bank,g.math('SUBTRACT',1.,fog,-5),-4),-3)
    fog=g.math('MULTIPLY',fog,g.math('ADD',1.,gap,-4),-3)
    gust,streak=low_air(g,co,geo)
    fog=g.math('ADD',fog,g.math('MULTIPLY',streak,g.math('SUBTRACT',1.,fog,-5),-4),-3)
    grade=remap(g,pen,-4,'Diffuse sky',0.,1.,.74,1.26)
    # Southern skylight grazes the escarpments.
    dot=g.vec('DOT_PRODUCT',geo.outputs['Normal'],(-.38,-.925,0),-6)
    slope=remap(g,dot,-4,'Horizon fill',-.35,.35,.81,1.19)
    lit=g.vec('SCALE',soil,g.math('MULTIPLY',grade,slope,-3),-2)
    layer=mix(g,pen,CORE,EDGE,-3,'Light in dust')
    den=g.math('ADD',g.math('MULTIPLY',dust,.73,-7),g.math('MULTIPLY',gust,.27,-7),-6)
    suspended=remap(g,den,-5,'Stratification',.31,.68,.738,1.27,True)
    layer=g.vec('SCALE',layer,suspended,-2)
    layer=mix(g,streak,layer,(.034,.023,.018,1.),-2,'Warm air in low passes')
    # In the middle distance the dust takes on some of the colder upper
    # light. Blend away that contribution before the AIR and LIFE layers.
    # Differing optical depths soften the far bank more than the near fan.
    depth=g.math('ADD',d,g.math('MULTIPLY',extra,.14,-7),-6)
    near=remap(g,depth,-5,'Cool veil',22000.,55000.,0.,1.,True)
    far=remap(g,depth,-5,'Back into copper',54000.,87000.,1.,0.,True)
    mid=g.math('MULTIPLY',near,far,-4)
    buried=g.math('MULTIPLY',mid,.265,-3)
    fog=g.math('ADD',fog,g.math('MULTIPLY',buried,g.math('SUBTRACT',1.,fog,-3),-2),-1)
    layer=mix(g,g.math('MULTIPLY',mid,.677,-3),layer,(.030,.0228,.026,1.),-1,'Cold light in dust')
    tint=remap(g,d,-4,'Dark inside the shadow',16000.,39000.,.849,1.,True)
    lit=g.vec('SCALE',lit,tint,-1)
    tone=mix(g,fog,lit,layer,0,'Atmospheric perspective')
    return tone,d,fog


def material(im,west,near,ridge):
    # Lighting can balance scattered radiance on the Scatter gain node.
    # This never changes the atmosphere shell or its separate rim gain.
    g=shared._Graph('LAND_EMIT_Reflected sky')
    g.mat.cycles.emission_sampling='NONE'
    co=g.node('TexCoord',-20).outputs['Object']
    geo=g.node('NewGeometry',-12)
    soil,veil=sediment(g,co,im,west,near,ridge)
    tone,d,fog=scatter(g,geo,co,soil,veil)
    gain=g.value('Scatter gain',SCATTER_GAIN,-1)
    em=g.bind(g.node('Emission',1,'Scattered radiance'),[(0,tone),(1,gain)])
    # Actual light returned by the gravel from the filtered solar lamp. Long
    # dusty paths cut the overhead illumination and its return to the lens.
    thin=g.math('SUBTRACT',1.,fog,0)
    transmission=g.math('POWER',thin,1.38,1)
    lambert=g.vec('SCALE',soil,g.math('MULTIPLY',transmission,2.12,2),3)
    reg=g.bind(g.node('BsdfDiffuse',4,'Weak filtered sun'),[(0,lambert),(1,.82)])
    em=g.bind(g.node('AddShader',5),[(0,em),(1,reg)])
    fade=remap(g,d,0,'To distant AIR',base.FADE_START,base.FADE_END,0.,1.,True)
    diffuse=g.node('LightPath',-1).outputs['Is Diffuse Ray']
    blue=g.math('MULTIPLY',diffuse,WORLD_LEAK,0)
    tr=g.node('BsdfTransparent',1).outputs[0]
    f=g.math('MAXIMUM',fade,blue,1)
    surf=g.bind(g.node('MixShader',6,'Blue return'),[(0,f),(1,em),(2,tr)])
    g.to_surface(surf,7)
    # Allow for the taller 4.5 mapping and image nodes in the editor.
    for node in g.tree.nodes:
        node.location.y *= 1.47
    return g.mat


def build():
    """One cap translated at base.V_LAND, with wind in the low scatter."""
    height,fields=field()
    im=store_field(fields)
    near=store_field(gravel(height,fields,NEAR),'Near piedmont')
    ridge=store_field(gravel(height,fields,RIDGE),'Jointed ridge')
    del fields
    mesh=terrain(height)
    del height
    west=store_field(western_field(),'Western outcrops')
    ob=bpy.data.objects.new('LAND_Adrar',mesh)
    base.collection('LAND').objects.link(ob)
    mesh.materials.append(material(im,west,near,ridge))
    ob.visible_shadow=False
    ob.visible_volume_scatter=False
    base._earth_motion(ob)
    ob.animation_data.action.name='LAND_Aft %.0f' % base.SPEED
    for fc in ob.animation_data.action.fcurves:
        fc.extrapolation='LINEAR'
