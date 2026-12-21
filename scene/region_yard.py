"""North Spur / wind-packed apron.

Continuous adaptive mesh in metres. Edit the layout tables first. The gate,
steps, anchors, drips and truck use the shared survey. In apron(), all fields
are sampled on the same vertices, 25 cm behind the hut down to 3.9 mm in the
last impressions. Keep the adaptive_grid() refinement with the subject.

Point colour channels used in snow_material():
    Compaction   packed snow, dirt, wet ice
    Thaw         sole, rut, walking route
    Timing       deposition delay, erosion, wind slab
    Stamp        sole outline, tread blocks, rim

The spray of clods and loose pieces uses the actual tessellated surface as
its datum. Create those objects after apron(). To extend the package, add
new detail functions before releasing the surface BVH at the end of build().
Animations use ordinary shape and material keys. Nothing runs at frame time.
"""
import bpy, base
import numpy as np
from math import sin, cos, atan2, pi, sqrt, radians
from random import Random
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree

SEED = 17407
RIDGES = 92
SCUFFS = 20
N_GRAIN_FANS = 92
N_SPLASH = 24
N_GRASS = 28
N_CLUMPS = 167
N_WASHERS = 11
N_TIES = 8
N_SPIRALS = 13
N_GRAVEL = 32
N_DIESEL = 10
N_LUG_ROWS = 78
# x, y, length, height, angle of the wind slabs near the front corners.
GATE_COMBS = [(-2.33,-8.926,.96,.058,.26),(-1.67,-9.032,.86,.076,.179),
    (-1.28,-9.321,1.17,.063,.32),(-.72,-8.684,1.087,.048,.224),
    (-.236,-8.29,.65,.057,.13),(-.69,-9.529,.87,.048,.171),
    (4.368,-8.402,.85,.054,.16),(4.815,-8.112,.66,.046,.28),
    (5.356,-9.056,.77,.065,.267),(6.36,-9.354,1.07,.084,.203),
    (6.571,-8.921,1.28,.096,.274),(7.381,-9.062,.89,.078,.18)]
GATE_SHALE = [(-2.37,-8.718,.171,-.41),(-1.775,-9.215,.112,-.28),
        (-.552,-8.768,.085,-.29),(4.438,-8.132,.081,.412),
        (5.21,-8.615,.116,-.237),(6.556,-9.07,.145,-.49)]
# Layout tables for traffic and service debris, m. Positive yaw turns +Y to -X.
# The last survey marks are the fresh soles. Older depressions go down first.
TRACK_ARCS = [(-2.5,-4.3,-.38,.029),(-1.93,-2.89,-.42,.038),
                       (2.16,-6.6,-1.69,.045),(3.87,-6.18,-1.66,.048)]
RUSTED_BOLTS = [(-2.221,-1.371,-.191),(-1.874,-1.211,.43),(-.343,-1.055,-1.23),
                      (.482,-1.735,-.54),(1.121,-1.326,.279),(2.312,-1.42,.84)]
BURIED_SLEEVES = [(2.665,-1.024,.586,.101),(-2.799,-.898,-.326,.062),
                       (3.686,-7.166,-.399,.129)]
WIND_TAPE = [(2.707,-.983,.139,.025),(3.751,-7.133,.198,.039)]
WASHER_POINTS = [(-2.349,-.878),(-2.279,-1.143),(-1.768,-1.134),(-1.622,-1.668),
                    (-.293,-1.175),(.26,-1.436),(.355,-1.39),(2.11,-1.342),(2.459,-1.452),
                    (2.619,-1.862),(3.948,-6.936)]
TRIM_OFFCUTS = [(-2.586,-1.316,.122,.59,4),(-1.824,-1.62,.071,-.11,8),
            (-.18,-1.414,.121,-.82,5),(.526,-1.701,.077,.63,7),
            (2.479,-1.524,.213,.261,7),(2.164,-1.566,.101,-.652,8),
            (2.311,-1.67,.177,-.27,5),(2.733,-1.209,.103,-2.81,4)]
CUT_TAILS = [(-2.382,-1.377,.39),(-1.881,-.956,-.35),(-.515,-1.357,.23),
           (-.357,-1.265,-.37),(.865,-1.792,-2.85),(1.76,-1.2,-.19),
           (2.415,-1.324,-1.16),(2.809,-1.967,2.49)]
SILT_EDDIES = [(-2.26,-.56),(-1.65,-.89),(-.21,-.77),(.07,-1.18),(1.67,-1.09),(2.56,-.83),
           (3.71,-6.85),(4.26,-6.22),(-2.14,-8.31),(5.76,-8.16),(-3.52,-4.67),
           (4.99,-2.64),(6.97,-3.51)]
GRASS_ROOTS = [(-2.965,-.827),(-3.203,-1.051),(-2.755,-.823),
           (2.529,-1.301),(2.685,-1.457),(2.816,-1.131),(2.195,-1.59),
           (-2.384,-8.672),(-2.153,-8.526),(-1.967,-8.652),(-1.772,-8.819),
           (4.179,-6.929),(4.444,-6.954),(3.516,-6.809),(3.319,-6.973),
           (5.305,-8.306),(5.612,-8.626),(5.912,-8.861),(5.398,-8.918),
           (-4.546,-5.13),(-4.977,-5.24),(-5.337,-5.476),
           (6.01,-3.73),(5.527,-3.82),(4.886,-3.168),
           (3.934,-1.261),(4.382,-1.43),(-3.477,-1.857)]
OLD_TRACKS = [(-.96,-1.275,-28,.34),(-.655,-1.962,50,.25),(-1.172,-1.03,73,.37),
             (-1.365,-1.175,117,.752),(-1.666,-1.539,151,.623),(-1.357,-1.729,152,.738),
             (-.469,-1.417,52,.81),(-.161,-1.516,47,.28),(.35,-1.69,60,.19),
             (.89,-1.56,102,.27),(1.33,-1.78,91,.21),(1.85,-1.61,83,.21),
             (-1.84,-.89,-97,.39),(-2.312,-1.14,-93,.29)]
MELT_SPOTS = [(-2.293,-.838,.216,.082,.059),(-2.085,-.90,.151,.112,.054),
            (-1.753,-1.049,.096,.221,.031),(-1.506,-.889,.137,.065,.032),
            (-1.964,-1.258,.068,.093,.075),(-.532,-.987,.192,.107,.033),
            (-.32,-1.098,.186,.181,.031),(-.15,-1.266,.229,.114,.045),
            (.19,-1.509,.176,.043,.066),(1.895,-1.289,.388,.114,.095),
            (2.238,-1.436,.183,.221,.093),(-.397,-1.871,.112,.064,.064)]
HEEL_SLIDES = (3,5,21,27)
BOOT_YAWS = [11,27,37,-17,24,-47]
ROUTE_STRIDES = [4,3,3]
BANDS = [(1.292,-1.161,.143,10,.032,.59),(-2.456,-1.075,-.342,5,.031,.94),
         (4.316,-7.316,.442,8,.037,.71)]
ICE_SECTORS = 5
POWDER_CLUSTERS = 32
RIME_CONES = 11
GATE_FAN_SIZE = 26
FRONT_DRIFTS = (4,3)
SIDE_DRIFTS = 6
BACK_DRIFTS = 8

X0,X1 = base.YARD_X
Y0,Y1 = base.YARD_Y
SX,EX = base.STEP_X
SY,EY = base.STEP_Y
WX,WY = base.WIND[:2]
WIND = atan2(WY,WX)
P = 'YARD_'
TAU = pi * 2
exp, ab, mx, mn = np.exp, np.abs, np.maximum, np.minimum


def smooth(t):
    u=np.clip(t,0,1)
    return u*u*(3-2*u)


def noise(x,y,s,seed=1):
    """Signed value noise, continuous slope, world coordinates."""
    xx=x*s+seed*13.71
    yy=y*s+seed*7.32
    i=np.floor(xx)
    j=np.floor(yy)
    t=smooth(xx-i)
    v=smooth(yy-j)
    def lattice(u):
        a=np.sin(u)*43758.5453123
        return 2*(a-np.floor(a))-1
    a=i*127.1+j*311.7
    return (1-v)*((1-t)*lattice(a)+t*lattice(a+127.1))+v*((1-t)*lattice(a+311.7)+t*lattice(a+438.8))


def mesh(name,vs,faces,mats=(),smooth_shading=True,ids=None):
    m=bpy.data.meshes.new(P+name)
    m.from_pydata(vs,[],faces)
    for mat in mats: m.materials.append(mat)
    if ids is not None:
        m.polygons.foreach_set('material_index',np.asarray(ids,dtype=np.int32))
    if smooth_shading: m.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    m.update()
    ob=bpy.data.objects.new(m.name,m)
    collection.objects.link(ob)
    return ob


def sole_course():
    """Last six survey centres are fixed. Earlier points are bends in the route.
    Yaw measured from +Y, positive towards -X. Old pairs cut across it."""
    path=base.BOOT_PATH
    fresh=[]
    rng=Random(SEED)
    for i,n in enumerate(ROUTE_STRIDES):
        x,y=path[i]
        u,v=path[i+1]
        a=atan2(x-u,v-y)
        for j in range(n):
            t=(j+rng.uniform(-.09,.09))/n
            sign=1 if len(fresh)%2 else -1
            l=sign*rng.uniform(.065,.133)
            fresh.append((x+t*(u-x)+l*cos(a),y+t*(v-y)+l*sin(a),a-sign*rng.uniform(.05,.2),1.))
    fresh.extend((x,y,radians(a),1.) for (x,y),a in zip(path[len(ROUTE_STRIDES):],BOOT_YAWS))
    crossed=OLD_TRACKS
    return [(x,y,radians(a),f) for x,y,a,f in crossed]+fresh


def wheel_local(x,y):
    u,v=x-base.TRUCK[0],y-base.TRUCK[1]
    a=base.TRUCK_YAW
    p=u*cos(a)+v*sin(a)
    q=v*cos(a)-u*sin(a)
    # Reversed off the service road. First part straight to match both axles.
    b=mx(0,p-3.05)
    return p,q+.095*b*b, np.sqrt(1+(.19*b)**2)


def patrol():
    """Overnight inspection round. Entered through the gate and later
    crossed downhill to the pickup. Scoured smooth except for deep heels."""
    r=Random(SEED+54)
    route=[]
    for way,count in enumerate((17,11)):
        for i in range(count):
            t=(i+r.uniform(-.107,.107))/(count-1)
            side=1 if i%2 else -1
            if not way:
                x=2.72-2.986*t+.207*sin(5*t)
                y=-9.42+7.66*t
                yaw=.41-.121*cos(5*t)
            else:
                x=-1.58-2.19*t+.136*sin(4.3*t)
                y=-1.93-3.167*t
                yaw=2.58+.193*sin(3.4*t)
            a=r.uniform(.081,.141)*side
            route.append((x+a*cos(yaw),y+a*sin(yaw),
                          yaw+r.uniform(.092,.29)*side,.41+.137*r.random()))
    return route


def old_round(x,y,z,packed,mud,q,k):
    """Old snow, blown into the boots from one side. The deep edge and
    two scraped toes remain readable at the grazing angle of the ridge."""
    fade=np.zeros_like(x)
    for i,(cx,cy,a,power) in enumerate(patrol()):
        if cy> -2.26:power*=.43
        j=(ab(x-cx)<.366)&(ab(y-cy)<.461)
        u=x[j]-cx
        v=y[j]-cy
        s=u*cos(a)+v*sin(a)+.009*q[j]
        t=v*cos(a)-u*sin(a)+.008*k[j]
        d=mn(np.hypot(s/.074,(t-.059)/.118),np.hypot(s/.067,(t+.104)/.073))
        cut=smooth((1.24-d)/.57)
        depth=power*(.921+.307*q[j]+.134*k[j])*(.76+.42*smooth(s/.088+.5))
        rim=exp(-((d-1.25)/.412)**2)
        if i in (5,18):
            drag=smooth((.065-ab(s+.081*t))/.036)*smooth((-t-.106)/.077)*smooth((t+.39)/.21)
            cut=mx(cut,.79*drag)
        z[j]+=depth*(.032*rim-.06*cut)
        packed[j]=mx(packed[j],depth*1.64*cut)
        mud[j]=mx(mud[j],depth*.746*cut)
        fade[j]=mx(fade[j],depth*cut)
    return fade


def apron_weather(x,y,z,packed,mud,ice,m,q,k,tyre):
    """Flow streaks, with short, undercut edges facing upwind. Stick to
    the exposed apron and leave the path and all working clearances alone.
    """
    t=x+.21*y
    v=y-.21*x
    carrier=noise(t*.681,v*1.36,1.23,983)
    band=noise(t*.61,v*3.1+.51*carrier+.14*m+.082*q,1.43,714)
    lip=smooth((band+.067)*8.4)
    alpha=smooth((-y-1.45)/1.19)*smooth((y+9.93)/.49)
    alpha*=smooth((x+4.81)/2.61)*smooth((8.4-x)/1.87)
    field=alpha*(.528+.37*carrier+.151*m)*(1-.84*tyre)
    z+=field*(.033*lip+.021*band+.014*q)
    packed[:]=mx(packed,field*(1.-lip)*(.36+.17*m))
    # The rebounding gust scoops at the posts and lee-side anchor.
    for x0,y0 in [(x0,base.FENCE_Y[0]) for x0 in base.GATE]+[(3.84,-6.53),(-3.39,-8.18)]:
        j=(ab(x-x0)<1.4)&(ab(y-y0)<1.03)
        u=x[j]-x0+.13+.041*m[j]+.034*q[j]
        v=y[j]-y0+.08+.024*q[j]
        r=np.hypot(u/.265,v/.264)
        cut=exp(-1.32*r**2)
        rim=exp(-((r-1.28)/.34)**2)
        z[j]-=mn(z[j]*.49,.178)*cut-.051*rim*(.83+.52*q[j])
        packed[j]=mx(packed[j],.792*cut)
        mud[j]=mx(mud[j],cut*(.46+.31*m[j]))
    # Old slips at the narrow turn. A short brown gouge, dark glazing on
    # refrozen stones, and clumps and ridges flung back down-track.
    p,offset,k1=wheel_local(x,y)
    for sign,where in ((1,7.35),(-1,6.45)):
        b=p-where
        a=offset/k1-sign*base.WHEEL_Y-.056*m+.075*b*sign
        along=exp(-(b/.277)**4)
        pit=along*exp(-(a/.159)**4)
        throw=exp(-((b-.46)/.184)**2-((a+sign*.066)/.205)**4)
        z-=.093*pit-.046*throw*(1+.533*q)
        mud[:]=mx(mud,(.893*pit+.554*throw)*(.86+.489*q+.24*m))
        ice[:]=mx(ice,.77*pit)
        packed[:]=mx(packed,.91*pit+.62*throw)
    return field*lip


def adaptive_grid(steps):
    """Dyadic refinement. Split coarse polygon edges where they meet finer cells."""
    unit=1/256
    size=64
    X,Y=np.meshgrid(np.arange(round(X0/unit),round(X1/unit),size),
                    np.arange(round(Y0/unit),round(Y1/unit),size))
    X,Y=X.ravel(),Y.ravel()
    cells=[]
    previous=patrol()
    verts={}
    def index(i,j):
        return verts.setdefault((i,j),len(verts))
    while True:
        h=size*unit
        x=(X+size*.5)*unit
        y=(Y+size*.5)*unit
        refine=np.zeros(len(x),bool)
        if size>=64: refine |= (y<.75)&(x>-9)&(x<10)
        if size>=32: refine |= ((x>-3.9)&(x<8.1)&(y<-6.13))|((ab(x)<3.77)&(y>-2.49)&(y<.18))
        if size>=16:
            refine |= (ab(x)<3.38)&(y> -2.13)&(y<.031)&~((x>SX+.04)&(x<EX-.04)&(y>SY+.07))
            refine |= (y>-9.61)&(y<-8.13)&(((x>5.46)&(x<7.56))|((x>-2.91)&(x<-.85)))
        if size>=8:
            # Focus sub-2 cm cells on visible banks, runoff and the boot path.
            near=(x>-2.82)&(x<2.92)&(y>-1.96)&(y<.03)&~((x>SX)&(x<EX)&(y>SY))
            near &= ~((x< -1.81)&(y>-.64)) & ~((x>.62)&(y< -1.54)) & ~((x< -1.89)&(y< -1.7))
            refine |= near
        if size>=8:
            p,q,k=wheel_local(x,y)
            w=.277 if size>=16 else .167
            refine |= (ab(ab(q/k)-base.WHEEL_Y)<w+h)&(p>(-1.98 if size>=16 else 5.89))&(y>-9.61)
        if size>=16:
            for cx,cy,a,f in previous:
                u=x-cx
                v=y-cy
                refine |= (ab(u*cos(a)+v*sin(a))<.102+h)&(ab(v*cos(a)-u*sin(a))<.173+h)
        if size>=2:
            for i,(cx,cy,a,f) in enumerate(steps):
                hero=(cy>=-2.04 and f>.45)
                if h<=.0079 and (not hero or f<.98):continue
                if h<=.0157 and not hero:continue
                if h<=.0314 and f<.41:continue
                dx,dy=x-cx,y-cy
                stamp=(ab(dx*cos(a)+dy*sin(a))<.086+h)&(ab(dy*cos(a)-dx*sin(a))<.179+h)
                if size<=4:
                    stamp &= (y<SY-.012)&(y>-2.12)
                if size==2:
                    stamp &= (y>-1.99)&(ab(dx*cos(a)+dy*sin(a))<.079+h)
                refine |= stamp
        slab=(x>base.HUT_X[0]+h*.5)&(x<base.HUT_X[1]-h*.5)&(y>base.FRONT+.5*h)&(y<base.HUT_Y[1]-.5*h)
        keep=~refine & ~slab
        for i,j in zip(X[keep].tolist(),Y[keep].tolist()):
            cells.append((i,j,size,(index(i,j),index(i+size,j),index(i+size,j+size),index(i,j+size))))
        if size==1:break
        size//=2
        X=(X[refine,None]+[0,size,0,size]).ravel()
        Y=(Y[refine,None]+[0,0,size,size]).ravel()
    def mids(i,j,s,t):
        u=i+s//2
        v=j+t//2
        k=verts.get((u,v))
        if k is None:return []
        if abs(s+t)==2:return [k]
        return mids(i,j,s//2,t//2)+[k]+mids(u,v,s//2,t//2)
    faces=[]
    for i,j,h,ids in cells:
        if h>1:
            ll,lr,ur,ul=ids
            ids=[ll]+mids(i,j,h,0)+[lr]+mids(i+h,j,0,h)+[ur]+mids(i+h,j+h,-h,0)+[ul]+mids(i,j+h,0,-h)
        faces.append(ids)
    x,y=np.array(list(verts),float).T*unit
    return x,y,faces


def fence_drifts(x,y,n,m):
    """Windward scour and leeward overhang along each run."""
    fence=np.zeros_like(x)
    r=Random(SEED+1)
    def run(u,v,a,b,k):
        t=(u-a)/(b-a)
        window=smooth((u-a+.48)/1.02)*smooth((b-u+.42)/.92)
        mid=v+.165*n+.06*m+.08*np.sin(2.37*u)
        width=.82+.24*n+.13*np.sin(u)
        d=mid/np.where(mid<0,width*.83,width*1.45)
        high=np.zeros_like(x)+.48
        for i in range(k):
            high+=r.uniform(.29,.56)*exp(-((t-(i+r.uniform(.14,.86))/k*k/.55)**2))
        return base.BANK_H*window*high*exp(-ab(d)**1.76)
    for a,b in [(base.FENCE_X[0],base.GATE[0]),(base.GATE[1],base.FENCE_X[1])]:
        fence=mx(fence,run(x,y-base.FENCE_Y[0],a,b,FRONT_DRIFTS[0 if a<0 else 1]))
    for u in base.FENCE_X:
        fence=mx(fence,run(y,x-u,*base.FENCE_Y,SIDE_DRIFTS))
    fence=mx(fence,run(x,y-base.FENCE_Y[1],*base.FENCE_X,BACK_DRIFTS))
    return fence


def lee_banks(x,y,n,m):
    t=base.TANK
    g=base.GENSET
    a,b=base.HUT_X
    banks=[(a-.11,.7,.95,2.4,.4),(a+.12,-.11,.7,.84,.32),
        (-2.67,-.04,.48,.32,.10),(-2.71,-.91,.63,.39,.16),
        (.14,-.23,.55,.49,.19),(.88,-.01,1.05,.55,.315),
        (1.96,-.44,1.56,.41,.24),(b-.27,-.15,1.1,.76,.38),
        (b+.17,1.34,.71,1.74,.37),(b+.20,3.69,1.05,2.1,.46),
        (t[0]-1.76,t[1],.76,1.46,.38),(t[0]-.32,t[1]-1.06,1.7,.66,.32),
        (t[0]+1.67,t[1]-.83,1.12,.99,.50),(g[0],g[1]-.85,2.01,.68,.37)]
    banks.extend((u+.29,v+.06,.95,.46,.285) for u,v,_ in base.GUYS)
    banks.extend((*base.mast_chord(i,0)[:2],.7,.48,.155) for i in range(4))
    banks.extend((*base.truck_world(p,q)[:2],1.14,.65,z) for p,q,z in
                 [(-2.25,-1,.31),(-.38,-.92,.21),(1.92,-1.15,.19),(1.31,1,.27),(-1.56,.95,.34)])
    bank=np.zeros_like(x)
    for u,v,w,l,h in banks:
        j=(ab(x-u)<w*3)&(ab(y-v)<l*3)
        dx=(x[j]-u+.135*n[j]+.052*m[j])/w
        dy=(y[j]-v+.097*n[j]+.055*m[j])/l
        k=h*exp(-dx*dx-dy*dy)
        bank[j]=mx(bank[j],k)+.22*mn(bank[j],k)
    return bank


def sastrugi(x,y,n,m):
    r=Random(SEED+2)
    ribs=np.zeros_like(x)
    for i in range(RIDGES):
        if i<37: u,v=r.uniform(-4.9,8),r.uniform(-9.95,-5.6)
        elif i<66: u,v=r.uniform(-3.75,3.65),r.uniform(-2.28,-.13)
        else: u,v=r.uniform(-9.8,10),r.uniform(-7,2)
        a=WIND+r.uniform(-.26,.18)
        scale=.46 if -2.4<v<0 else 1
        length=r.uniform(.48,2.1)*scale
        w=r.uniform(.10,.34)*scale
        h=r.uniform(.034,.098)*scale
        j=(ab(x-u)<length*2)&(ab(y-v)<length*1.35)
        dx,dy=x[j]-u,y[j]-v
        b=(dx*cos(a)+dy*sin(a))/length
        c=(dy*cos(a)-dx*sin(a)+scale*(.065*n[j]+.032*m[j]))/w+.39*b**2
        ribs[j]+=h*exp(-b*b)*(exp(-(c*np.where(c<0,1.53,.71))**2)-.28*exp(-((c+.9)*1.8)**2))
    return ribs


def gate_scour(x,y,z,packed,n,m,q):
    """Ramped wind slabs in cross-section with thinner, tucked-under lee sides."""
    t=x+.21*y
    w=y-.21*x
    front=smooth((-y-5.55)/1.92)
    lee=np.zeros_like(z)
    for i,(u,v,l,h,a) in enumerate(GATE_COMBS):
        j=(ab(x-u)<2.6*l)&(ab(y-v)<1.45*l)
        dx=x[j]-u
        dy=y[j]-v
        along=(dx*cos(a)+dy*sin(a))/l
        cross=dy*cos(a)-dx*sin(a)+.058*n[j]+.028*m[j]+.016*q[j]+.069*along**2
        width=.113+.033*n[j]
        scallop=exp(-((along-.14)/.91)**4)
        side=cross/width
        side+=.07*np.sin(17*along)
        lip=smooth((side+1.24)/.86)*exp(-.53*mx(side+.39,0)**2)
        flute=exp(-((side+1.31)/.48)**2)
        z[j]+=scallop*h*(lip-.32*flute)
        lee[j]=mx(lee[j],scallop*flute)
    # Broken silt streaks and thin overhangs in the lee of exposed fragments.
    weather=noise(.41*t,w*4.2+.11*n,2.62,32)
    frost=smooth((weather+.13*q-.04)*2.36)
    z+=front*(.008*frost+.007*m)
    stripe=mx(lee,smooth((weather+.29*q+.2*m-.19)*3.07))
    packed[:]=mx(packed,front*stripe*(.46+.13*q+.11*m))
    trace=np.zeros_like(x)
    for u,v,w,a in GATE_SHALE:
        j=(ab(x-u)<1.76)&(ab(y-v)<.88)
        dx,dy=x[j]-u,y[j]-v
        k=np.hypot(dx/(1.73*w),dy/w)
        trail=exp(-((dy-dx*.218+.04*m[j])/(.43*w))**2)*smooth((dx+.1)/.22)*exp(-(dx/.597)**2)
        z[j]+=w*(.17*exp(-((k-1.33)/.33)**2)-.20*exp(-k*k))
        trace[j]=mx(trace[j],(.75+.22*q[j])*mx(.78*trail,exp(-k*k)))
    return trace,lee


def shale_block(p,r,u,v,l,a,m):
    """Thin, inclined plates, a chipped arris, and an interrupted edge of rime."""
    c,x,y,n=ground_frame(u,v,l*.62)
    x,y=x*cos(a)+y*sin(a),y*cos(a)-x*sin(a)
    t=r.uniform(-.26,.21)
    n,y=n*cos(t)+y*sin(t),y*cos(t)-n*sin(t)
    poly=[(-.94,-.16),(-.79,-.46),(-.18,-.67),(.23,-.53),(.94,-.29),
          (.83,-.05),(1.03,.13),(.73,.472),(.04,.43),(-.56,.6),(-1.02,.246)]
    rim=[(i+r.uniform(-.11,.11),j+r.uniform(-.091,.096)) for i,j in poly]
    h=r.uniform(.192,.366)
    def contour(k,z,jitter,lower=False):
        pts=[]
        for i,j in rim:
            q=c+l*(x*i*k+y*j*k+n*(z+jitter*r.uniform(-1.,1.)))
            if lower:q.z=min(q.z,ground(q.x,q.y)-.012)
            pts.append(q)
        return p.add(pts)
    base=contour(.76,-.53,.09,True)
    mid=contour(1.,h-.172,.071)
    edge=contour(.95,h-.038,.025)
    cap=contour(.844,h,.018)
    p.face(base[::-1],m)
    p.loft(base,mid,m)
    p.loft(mid,edge,m)
    p.loft(edge,cap,r.choice([0,1,m]))
    p.face(cap,m)
    if r.random()<.86:
        # Wind pushes an asymmetric cap over one edge of the split shale.
        bias=.21*sin(41*u+22*v)
        c+=l*(x*bias-y*.087)
        drift=contour(r.uniform(.79,1.14),h-.132,.065)
        upper=contour(.72,h+.015,.069)
        c+=l*(x*.087+y*.066)
        snow=contour(.37,h+.091,.027)
        p.face(drift[::-1],3)
        p.loft(drift,upper,4)
        p.loft(upper,snow,3)
        p.face(snow,3)


def shale():
    r=Random(SEED+13)
    U=r.uniform
    p=Parts(material('Blue_lamella',(.092,.102,.146),.54,.07,.0051,hue=(.179,.163,.167),coated=.19),
            material('Shale_inclusion',(.234,.21,.174),.51,.07,.0035,hue=(.137,.106,.093),coated=.26),
            material('Shale_limonite',(.217,.117,.062),.43,.07,.0035,hue=(.113,.092,.093),coated=.26),
            bpy.data.materials[P+'Drift_chunks'],bpy.data.materials[P+'Old_dirty_ice'])
    for cx,cy,l,a in GATE_SHALE:
        for j in range(5):
            u,v=cx+U(-.61,.74)*l,cy+U(-.57,.67)*l
            w=l*U(.44,1.1)
            angle=a+U(-.35,.35)
            shale_block(p,r,u,v,w,angle,r.choice([0,0,1,2]))
        for j in range(GATE_FAN_SIZE):
            t=r.expovariate(6.1)
            u=cx+min(1,t*1.62)+U(-.096,.11)
            v=cy+t*.23+r.gauss(0,.087)
            w=U(.009,.061)
            if not legal(u,v,w*2):continue
            p.grit(r,u,v,w,w*U(.4,.93),w*U(.26,.73),a+U(-.58,.46),r.choice([0,0,1,2,3,3,3,4]),quality=int(j<5))
    stone=p.make('Flaked_shale',False)
    for face in stone.data.polygons:
        if face.material_index>=3:face.use_smooth=True


def tyre_ruts(x,y,z,packed,n,m):
    p,q,k=wheel_local(x,y)
    r=ab(q/k)-base.WHEEL_Y
    run=smooth((p+2.04)*2.8)
    d=ab(r+.013*m)
    bed=smooth((.235+.018*m-d)/.119)*run
    # Prior plough pass took the tops off windrows along the approach.
    driven=smooth((p-4.2)/2.1)*smooth((.61-d)/.39)
    z=z-driven*mx(0.,z-.099)*.768
    # Hard old ribs survive in islands where the passing wind cut back.
    loss=noise(p*.79,q*1.28,1.17,618)+.226*m+.151*noise(x,y,9,738)
    drift=smooth((loss+.051)*1.82)
    wear=1.103-.691*drift
    phase=p+.0052*np.maximum(p-3,0)**3+.0072*m+.0062*loss
    tread=smooth((np.cos(phase*TAU*N_LUG_ROWS/10.1+np.sign(r)*1.76-ab(r)*26)-.05)*1.75)
    lug=tread*smooth((ab(r)-.018)/.022)*wear
    bed*=1-.195*drift
    relief=(.016+.023*bed)*exp(-((d-.241)/.081)**2)*run*(1-.35*drift)
    z=z*(1-.548*bed)+relief+(.012+.013*n-lug*.027+.008*drift)*bed
    bruise=noise(p,q,5.52,33)
    packed[:]=mx(packed,bed*(.421+.136*m+.086*n+.093*bruise+.278*lug))
    # Compressed lugs inside the rut. Shadow grit collecting at the turn.
    packed[:]=mx(packed,run*exp(-((d-.195)/.019)**2)*(.392+.242*bruise+.133*n))
    for u,v,_ in base.WHEELS:
        a=exp(-(((x-u)/.36)**2+((y-v)/.30)**2)**2)
        z=z*(1-a)+a*.004
    return z,bed,relief,lug*bed


# Wind and blade damage to older snow
def scoured(z,x,y,packed,m,q):
    for cx,cy,a,h in TRACK_ARCS:
        u,v=x-cx,y-cy
        p=u*cos(a)+v*sin(a)
        t=v*cos(a)-u*sin(a)+.086*p**2+.032*m
        footprint=smooth((3.51-ab(p))/.8)*(.62+.28*m+.10*q)
        packed[:]=mx(packed,footprint*.47*exp(-(t/.172)**4))
        z+=h*footprint*(exp(-((ab(t)-.178)/.061)**2)-exp(-(t/.123)**4))
    r=Random(SEED+3)
    for i in range(SCUFFS):
        if i<6: u,v,a=-1.98+i*.075,-1.10+r.uniform(-.21,.045),-1.34+r.uniform(-.09,.09)
        elif i<10:u,v,a=-.28+i*.028,-1.34+r.uniform(-.58,.15),-1.18+r.uniform(-.07,.18)
        elif i<15:u,v,a=-2.86+.09*i,-8.5+r.uniform(-.6,.6),-1.91+r.uniform(-.09,.09)
        else:u,v,a=2.84+.157*(i-15),-8.01+r.uniform(-1,1),-1.34+r.uniform(-.19,.16)
        j=(ab(x-u)<1.9)&(ab(y-v)<2.32)
        s=.44 if i<10 else 1.
        b=((x[j]-u)*cos(a)+(y[j]-v)*sin(a))/(s*r.uniform(.74,1.75))
        t=((y[j]-v)*cos(a)-(x[j]-u)*sin(a)+.011*q[j]+.015*m[j])/(s*r.uniform(.059,.131))
        flow=smooth((1-ab(b))/.44)*(.76+.21*m[j]+.17*q[j])*(.57 if i>=10 else .71)
        z[j]+=flow*(.061*s*exp(-((t-1.17)/.63)**2)-s*.045*exp(-(t**2)))
        packed[j]=mx(packed[j],flow*.71*exp(-t*t))
    return z


def gravel_sites():
    r=Random(SEED+4)
    sites=[(-2.544,-.77,.17,.095),(-2.206,-1.053,.134,.102),(-1.63,-.976,.15,.078),
           (-1.952,-1.487,.066,.052),(-.32,-1.05,.163,.082),(.26,-1.78,.195,.103),
           (.93,-1.79,.114,.121),(1.71,-1.13,.18,.109),(2.10,-1.19,.147,.082),
           (2.76,-1.68,.234,.117),(-.492,-1.877,.076,.101)]
    while len(sites)<N_GRAVEL:
        sites.append((r.uniform(-2.5,5.67),r.uniform(-9.5,-5.26),r.uniform(.114,.46),r.uniform(.087,.28)))
    return sites


def spill_sites():
    """Shallow snow melt. Consecutive pools partly bridge one another."""
    return MELT_SPOTS


def mire(x,y,z,packed,m,q,k):
    """Under the base of the scoop, wet from runoff; out on the apron, scree."""
    mud=np.zeros_like(z)
    ice=np.zeros_like(z)
    for u,v,w,h in gravel_sites():
        j=(ab(x-u)<2*w)&(ab(y-v)<2*h)
        d=np.hypot((x[j]-u)/w,(y[j]-v)/h)+.24*q[j]+.16*k[j]+.19*m[j]
        cut=smooth((1.26-d)/.88)
        mud[j]=mx(mud[j],cut*(.86 if v<-4 else 1.))
        packed[j]=mx(packed[j],.8*cut)
        z[j]-=(.021+.009*k[j])*cut
    r=Random(SEED+5)
    for i in range(N_DIESEL):
        if i<7:
            u=base.TANK[0]+r.uniform(-2.4,1.0)
            v=base.TANK[1]+r.uniform(-2.25,-1.11)
        else:u,v=base.truck_world(r.uniform(-2.42,.91),r.uniform(-1.53,-.96))[:2]
        w,h=r.uniform(.18,.52),r.uniform(.13,.28)
        j=(ab(x-u)<2*w)&(ab(y-v)<2*h)
        cut=smooth((1.37-np.hypot((x[j]-u)/w,(y[j]-v)/h)-.31*m[j]-.24*q[j])/1.4)
        mud[j]=mx(mud[j],.91*cut)
        ice[j]=mx(ice[j],.66*cut)
        z[j]-=.034*cut
    for u,v,w,h,level in spill_sites():
        j=(ab(x-u)<1.95*w)&(ab(y-v)<1.95*h)
        d=np.hypot((x[j]-u)/w,(y[j]-v)/h)+.28*q[j]+.16*k[j]+.16*m[j]
        wet=smooth((1.31-d)/.55)
        blend=smooth((1.65-d)/.77)
        ice[j]=mx(ice[j],wet)
        packed[j]=mx(packed[j],.66*blend)
        mud[j]=mx(mud[j],.42*wet)
        z[j]=z[j]*(1-blend)+blend*(level+.0019*q[j]+.001*k[j]+.012*exp(-((d-1.21)/.16)**2))
    return mud,ice


def bootprints(x,y,z,packed,steps):
    """Press a cambered heel, waist and toe into the bed, including individual lugs."""
    relief=np.zeros_like(z)
    fill=np.zeros_like(z)
    age=np.zeros_like(z)
    timing=np.zeros_like(z)
    sole=np.zeros_like(z)
    cleat=np.zeros_like(z)
    halo=np.zeros_like(z)
    for i,(cx,cy,a,f) in enumerate(steps):
        # Stamp order matters at the three crossed prints.
        j=(ab(x-cx)<.31)&(ab(y-cy)<.34)
        u,v=x[j]-cx,y[j]-cy
        side=(-1)**i
        q=noise(u,v,62,i+4)
        s=noise(u,v,19,i+2)
        b=(u*cos(a)+v*sin(a))+.0026*q+.003*s
        t=(v*cos(a)-u*sin(a))*(1+.04*sin(2*i))+.003*q
        def rounded(dx,dy,w,l,r):
            xx,yy=ab(dx)-w+r,ab(dy)-l+r
            return np.hypot(mx(xx,0),mx(yy,0))+mn(mx(xx,yy),0)-r
        # Wide, insulated winter boots. The inner arch lifts free of the snow.
        toe=rounded(b+.006*side+.038*t*side,t-.069,.0735,.102,.054)
        heel=rounded(b,t+.11,.066,.06,.027)
        arch=rounded(b+.026*side,t+.033,.046,.048,.028)
        d=mn(mn(heel,toe),arch)
        wall=smooth((.008-d)/.015)
        press=smooth((.004-mn(toe,heel))/.011)
        # Four chevron rows under the ball, two reversed under the heel.
        # Mud in the big lugs prints darker than the unpressed snow between them.
        rib=ab((t+np.where(t<-.04,-.31,.49)*ab(b)+.003)%.045-.0225)
        centre=smooth((.015-rib)/.004)*smooth((ab(b)-.001)/.004)*smooth((.045-ab(b))/.006)
        outer=smooth((ab(b)-.047)/.006)*smooth((.015-ab((t-.009)%.041-.0205))/.005)
        grooves=mx(centre,outer)
        sharp=smooth((.002-mn(toe,heel))/.009)
        sole[j]=mx(sole[j],wall*f)
        cleat[j]=mx(cleat[j],sharp*f*grooves)
        halo[j]=mx(halo[j],f*exp(-((d-.013)/.019)**2)*(.69+.31*s+.35*q))
        load=(.009+.005*smooth((-t-.04)/.035)+.004*smooth((t-.105)/.05)+.002*s)
        # The rear lip has broken down as the sole rolled forward. Keep the
        # cut under the heel but let the camera see over the crumbling edge.
        back=smooth((-t-.128)/.052)
        dip=f*(wall*.009+press*(load+.009*grooves+.042*b*side))*(1-.31*back)
        if i in HEEL_SLIDES:
            slide=smooth((.057-ab(b+.15*(t+.13)))/.019)*smooth((-t-.119)/.032)*smooth((t+.259)/.122)
            dip=mx(dip,.019*f*slide)
        lip=f*(.0075+.006*s+.005*q)*exp(-((d-.014)/.014)**2)*(1-.73*back)
        relief[j]=mx(relief[j],dip)
        z[j]+=lip
        packed[j]=mx(packed[j],f*(.334*wall+press*(.116+.45*grooves+.046*s)))
        # The second gust works across the tread from the windward side.
        deep=1-.12*smooth((-t-.063)/.05)
        fresh=dip*deep*smooth(1.39-.56*b/.073+.12*s)*(.949+.051*sin(i*4.3))
        timing[j]=np.where(fresh>fill[j],np.clip(.581+.36*u/.093+.086*sin(i*2.3)+.08*s,.04,.97),timing[j])
        fill[j]=mx(fill[j],fresh)
        # Powder spilling over a lip also masks part of the adjacent dirty
        # snow. A ragged tail broadens to leeward instead of outlining a
        # pristine white sole on darker slush once the hollow is almost full.
        feather=exp(-(mx(0,d)/(.051+.02*s+.013*q))**1.39)
        tail=exp(-((u-.094)/.171)**2-((v-.205*u)/.113)**2)
        fringe=mx(feather,.79*tail)
        spill=fringe*(.72+.135*s+.085*q)*(.54+.46*f)
        age[j]=mx(age[j],mx(spill,wall*(.983-.105*b/.073+.105*s)*(.76+.24*f)))
        timing[j]=np.where((fresh<=.0002)&(spill>.02)&(fill[j]<.0002),
                           .65+.066*s+.058*q,timing[j])
    return z-relief,fill,age,timing,(sole,cleat,halo)


def contact(x,y,z,tyre,shoulder):
    # Keep snow well short of the turnbuckles and elevated equipment.
    for u,v,_ in base.GUYS:
        fade=smooth((np.hypot((x-u)*1.12,y-v)-.105)/.79)
        z=mn(z,.076+.19*fade+z*fade)
    for (u,v,_),(w,h,_) in [(base.TANK,base.TANK_SIZE),(base.GENSET,base.GEN_SIZE)]:
        outside=mx(ab(x-u)-w*.5,ab(y-v)-h*.5)
        fade=smooth((outside+.35)/.62)
        z=mn(z,.028+.14*fade+z*fade)
    for u,v,_ in base.WHEELS:
        fade=smooth((np.hypot((x-u)*.86,y-v)-.075)/.193)
        z=z*fade+.002*(1-fade)
        tyre*=fade
        shoulder*=fade
    # Shovel and service pail have been set down in scraped-out powder.
    left=smooth((x-base.FEED_L[0])/.59)*smooth((base.FEED_L[1]-x)/.19)
    area=smooth((y+1.28)/.65)*smooth((.30-y)/.49)
    z*=1-.902*left*area
    right=smooth((x-base.FEED_R[0])/.48)*smooth((base.FEED_R[1]-x)/.53)
    z*=1-.57*right*area
    return z


def eave_thaw(x,y,z,packed,mud,ice,q,k):
    """Cold runnels preserve successive channels below the overhang."""
    r=Random(SEED+11)
    for i,(u,v,_) in enumerate(base.DRIP_TIPS):
        if SX<u<EX:continue
        # The falling water blows a little towards +X.
        u+=.062
        reach=r.uniform(.32,.82)
        j=(ab(x-u)<.56)&(ab(y-v)<1.18)
        a=x[j]-u
        b=v-y[j]
        width=r.uniform(.023,.057)
        path=.22*b+.039*np.sin(b*12+u)+.036*q[j]+.011*k[j]
        d=np.hypot(a+.013*q[j],b)
        flow=smooth((reach-b)/.20)*smooth((b+.089)/.212)
        channel=exp(-((a-path)/width)**2)*flow
        rim=exp(-((ab(a-path)-width*1.21)/.024)**2)*flow
        spray=exp(-((d-.079-.017*q[j])/.048)**2)
        pit=exp(-(d/.085)**2)
        z[j]+=.01*rim+.014*spray-.022*channel-.052*pit
        wet=mn(1,pit*.58+channel*.65+spray*.21)
        ice[j]=mx(ice[j],wet)
        packed[j]=mx(packed[j],.83*wet)
        mud[j]=mx(mud[j],.22*wet)


def wind_skin(x,y,z,q,k):
    """Turbulent ramparts and overrun hardpan streaks. Diminish on shoveled path."""
    t=x+.18*y
    u=y-.19*x
    wide=noise(t*.68,u*2.84,1.12,51)
    rill=noise(t*.5,u*3.31+wide*.116,3.41,52)
    rime=noise(t*.75,u*3.54+rill*.028,8.87,53)
    armour=smooth((z-.12)/.29)
    erode=smooth((wide+.37*rill+.07*q-.13)*4.3)
    h=(.011*rill+.004*rime+.013*erode)*(.41+armour)
    h+=armour*(.012*q+.005*k)
    return h,erode,armour


def deposition_layers(ob,pts,dz,progress,windward):
    """Three layers, sculpted from the leading edge of every impression.

    Their sum is the final settled depth. Each can hold independently between
    gusts. The left edge is first to whiten and the lee-side wall goes last.
    """
    ob.shape_key_add(name='Basis')
    ob.data.shape_keys.name=P+'Deposits'
    g,h,j=base.GUSTS
    a=smooth((.51-progress)/.43)
    b=smooth((.781-progress)/.429)
    def layer(label,delta,keys):
        sk=ob.shape_key_add(name=label,from_mix=False)
        co=pts.copy()
        co[:,2]+=delta
        sk.data.foreach_set('co',co.astype('f').ravel())
        for f,v in keys:
            sk.value=v
            sk.keyframe_insert(data_path='value',frame=f)
    layer('Spill over windward rim',dz*a,[(1,0),(g-11,.12),(g+7,.86),(h-17,.99),(h-6,1.)])
    layer('Heel pockets',dz*(b-a),[(1,0),(g+2,.026),(h-11,.23),(h+9,.908),(j+2,1.)])
    layer('Wind shadow',dz*(1-b),[(1,0),(h-5,.04),(h+14,.27),(j-5,.35),(j+7,.87),(120,1.)])
    # A few millimetres redistribute across hard lips in the exposed yard.
    layer('Wind scour',windward,[(1,.08),(g-11,.24),(g+2,.81),(g+16,.34),
                                 (61,.21),(h+2,1.),(94,.38),(j+3,.76),(120,.48)])


def surface_drift(s,comb,wet):
    """Advect loose surface grains only. Upper sheets and snow in air belong to LIFE."""
    g,h,j=base.GUSTS
    speed=[(1,0,.12),(g-12,.31,.24),(g,1.03,.86),(g+14,1.71,.31),
           (60,2.25,.21),(h-7,2.58,.53),(h,3.14,.97),(h+15,4.24,.29),
           (j-5,4.55,.48),(j,4.93,.86),(120,5.65,.36)]
    move=s.node('VectorMath',operation='SUBTRACT',label='Surface transport')
    s.link(s.coords,move.inputs[0])
    peak=s.node('Value',label='Gust strength')
    for frame,t,v in speed:
        move.inputs[1].default_value=(WX*t,WY*t,0.)
        move.inputs[1].keyframe_insert(data_path='default_value',frame=frame)
        peak.outputs[0].default_value=v
        peak.outputs[0].keyframe_insert(data_path='default_value',frame=frame)
    # Stretch along slope, with broad sweeps punctuated by thin, fast tongues.
    rot=s.node('VectorRotate',rotation_type='Z_AXIS')
    s.link(move.outputs[0],rot.inputs['Vector'])
    rot.inputs['Angle'].default_value=-WIND
    vec=s.node('VectorMath',operation='MULTIPLY')
    s.link(rot.outputs[0],vec.inputs[0])
    vec.inputs[1].default_value=(1.,8.3,2.42)
    a=s.tex(1.84,3,.57,vec.outputs[0])
    b=s.tex(6.71,2,.62,vec.outputs[0])
    patch=s.contrast(s.add(s.mul(a,.69),s.mul(b,.31)),8.7,.527)
    loose=s.mul(patch,peak.outputs[0])
    loose=s.mul(loose,s.sub(1,s.mul(wet,.489)))
    loose=s.mul(loose,s.add(.67,s.mul(comb,1.15)))
    return loose


# Thin surfaces exposed where the shovel or the next gust took a bite.
# x, y, angle, half span, thickness. Angles follow the tiers of snow.
CRUST_BREAKS = (
    (.27,-.823,.18,.21,.030),(.53,-.957,-.11,.26,.029),
    (.76,-.496,.11,.315,.022),(1.04,-.748,.21,.279,.037),
    (1.39,-.89,.31,.24,.018),(1.48,-.569,-.17,.199,.027),
    (1.824,-.932,.22,.29,.031),(1.799,-.679,-.1,.115,.023),
    (2.277,-.987,-.13,.165,.034),(2.46,-.584,.23,.209,.026),
    (2.91,-.836,.17,.225,.038),(3.182,-.66,.31,.345,.059),
    (3.314,-.471,.22,.26,.048),(2.777,-1.27,.11,.13,.028),
    (-2.517,-1.12,.14,.215,.031),(-2.684,-1.319,.097,.16,.033),
    (6.429,-8.52,.23,.433,.072),(6.714,-8.76,.09,.691,.062),
    (6.993,-8.304,.16,.458,.055),(7.393,-8.633,.24,.637,.047),
    (-1.836,-8.336,.32,.618,.064),(3.793,-7.086,.21,.413,.052),
    (4.494,-7.385,-.38,.368,.059),(3.247,-6.448,.15,.323,.065),
    (4.964,-8.866,.23,.586,.062),(2.457,-8.586,.09,.386,.034),
    (.837,-8.37,.12,.269,.039),(-.489,-7.43,.33,.558,.048),
    (-1.667,-5.758,.13,.57,.049),(2.92,-4.537,.37,.502,.038),
    (2.715,-.464,-.29,.168,.021),(3.236,-.337,.21,.141,.026),
    (2.861,-.574,-.04,.157,.028),(1.531,-.302,.207,.188,.021),
    (5.087,-7.426,.06,.26,.045))

def wind_breaks(x,y,z,packed,mud,ice,n,m,q,k):
    """Scallop, polish and flake the last layer of wind slab.
    Small corrugations build up on the windward side of the broken lips.
    """
    scar=np.zeros_like(z)
    comb=np.zeros_like(z)
    for i,(cx,cy,a,l,h) in enumerate(CRUST_BREAKS):
        j=(ab(x-cx)<l*1.7)&(ab(y-cy)<l*1.22)
        u,v=x[j]-cx,y[j]-cy
        t=(u*cos(a)+v*sin(a))/l
        b=(v*cos(a)-u*sin(a)) / h
        b+=.579*q[j]+.26*k[j]+(.79+.24*sin(i))*t*t+.28*np.sin(t*6.4+i)
        broken=.71+.26*m[j]+.18*k[j]+.13*q[j]
        span=smooth((1.24-ab(t+.06*q[j]))/.61)
        lip=smooth((b+.33)/.82)*exp(-.12*mx(b-.22,0)**2)
        cavity=exp(-((b+.44)/.76)**2)
        z[j]+=span*broken*h*(lip-.61*cavity)
        scar[j]=mx(scar[j],span*cavity*(.8+.46*q[j]+.31*k[j]))
        comb[j]=mx(comb[j],span*lip*broken)
    packed[:]=mx(packed,.857*scar)
    mud[:]=mx(mud,.54*scar*smooth((m+.63*q+.7)*1.68))
    ice[:]=mx(ice,.597*scar)
    # Dirty runnels beneath a broken feeder, following the fall line.
    for i,(u,v,length,width) in enumerate([(2.797,-.725,.49,.041),(2.738,-.759,.25,.022),
                  (3.14,-.481,.69,.038),(2.429,-.661,.47,.031)]):
        j=(ab(x-u)<.52)&(ab(y-v)<length*1.15)
        t=(v-y[j])/length
        path=x[j]-u+.186*t-.08*t*t+.026*q[j]+.007*k[j]+.017*np.sin(t*10+i)
        flow=smooth((1-t)/.38)*smooth((t+.12)/.21)
        wash=flow*exp(-(path/width)**2)*(.92+.37*k[j]+.21*q[j])
        z[j]-=width*.57*wash
        mud[j]=mx(mud[j],.61*wash)
        ice[j]=mx(ice[j],.54*wash)
        packed[j]=mx(packed[j],.81*wash)
    return np.clip(comb,0,1),np.clip(scar,0,1)


def apron():
    steps=sole_course()
    x,y,faces=adaptive_grid(steps)
    n=noise(x,y,.93)
    m=noise(x,y,3.23,3)
    q=noise(x,y,12.21,4)
    k=noise(x,y,38.25,7)
    seam=smooth(mn(mn(x-X0,X1-x),mn(y-Y0,Y1-y))/.72)
    # Continue the final toe right up to the lip of the riser, with a clearance
    # for the step below grade. Slower falloff along the two exposed cheeks.
    step=mx(smooth((mx(SX-x,x-EX)-.016)/.104),smooth((SY-y-.014)/.046))
    shovel=smooth(np.hypot((x-base.SHOVEL[0])/.4,(y-base.SHOVEL[1])/.29))
    house=smooth(mx(mx(base.HUT_X[0]-x,x-base.HUT_X[1]),mx(base.FRONT-y,y-base.HUT_Y[1]))/.13+.44)
    base_z=np.array([base.grade(a,b) for a,b in zip(x,y)])
    fine=.004*q+.002*k
    bed=.084+.043*n+.021*m+fine
    windrow=fence_drifts(x,y,n,m)+lee_banks(x,y,n,m)
    ribs=sastrugi(x,y,n,m)
    z=bed+windrow*(1+.082*m+.043*q)+ribs
    skin,erode,armour=wind_skin(x,y,z,q,k)
    z+=skin
    packed=erode*(.184+.131*armour)
    trace,lee=gate_scour(x,y,z,packed,n,m,q)
    z=scoured(z,x,y,packed,m,q)
    z,tyre,shoulder,lugs=tyre_ruts(x,y,z,packed,n,m)
    door=exp(-(((x-base.DOOR_CENTER)/1.13)**4+((y+1.16)/1.06)**4))
    z=z*(1-door*.88)+door*(.052+.015*m+fine)
    packed=mx(packed,door*(.13+.08*q+.075*m))
    mud,ice=mire(x,y,z,packed,m,q,k)
    mud=mx(mud,trace)
    # Ghosts of an older, tighter turn across the east apron, overrun by
    # wind. The compressed bands reappear where the ridge has been scoured.
    for offset in (0.,1.73):
        j=(x>.14)&(x<4.67)&(y>-4.58)&(y< -1.23)
        t=x[j]-1.58
        path=y[j]+1.94+offset+.072*t*t-.061*t+.018*q[j]
        remnant=smooth((1.48-ab(t-.26))/.64)*smooth((.179-ab(path))/.093)
        survive=remnant*smooth((.268+.457*m[j]+.232*n[j]+.164*q[j])*1.76)
        lug=smooth((np.sin(44*t+path*31+np.sign(path)*1.45)-.04)*2.56)
        z[j]+=.017*remnant*exp(-((ab(path)-.129)/.033)**2)-(.018+.013*lug)*survive
        packed[j]=mx(packed[j],survive*(.537+.198*lug))
        mud[j]=mx(mud[j],.324*survive)
        ice[j]=mx(ice[j],.268*survive*lug)
    # A shallow dirty trough runs across the boot path.
    j=(x>-2.23)&(x<.42)&(y<-.825)&(y>-2.20)
    strip=smooth((.98-ab(x[j]+.96))/.61)*smooth((y[j]+2.2)/.55)
    dirty=strip*smooth((.343+.38*m[j]+.392*q[j]+.341*k[j])*1.37)
    packed[j]=mx(packed[j],dirty*.401)
    mud[j]=mx(mud[j],dirty*.365)
    ice[j]=mx(ice[j],dirty*.136)
    tongues=apron_weather(x,y,z,packed,mud,ice,m,q,k,tyre)
    trail=old_round(x,y,z,packed,mud,q,k)
    eave_thaw(x,y,z,packed,mud,ice,q,k)
    stained_snow(x,y,packed,mud,ice,k,q)
    z=contact(x,y,z,tyre,shoulder)
    z=mx(.002,z)*(.15+.85*shovel)*house
    curl,scar=wind_breaks(x,y,z,packed,mud,ice,n,m,q,k)
    z,fill,age,timing,tread=bootprints(x,y,z,packed,steps)
    z=mn(z,1.145) *step
    dz=fill+.022*tyre+.015*lugs-.36*shoulder+.009*scar-.004*curl+.046*trail
    progress=np.where((fill>.0002)|(age>.025),timing,.47+.25*n+.13*m+.19*q)
    windward=(.014*erode-.004*armour+.003*q+.011*lee)*seam*step
    windward+=(.013*curl-.005*scar+.012*tongues)*seam*step
    windward*=smooth((z-.057)/.12)*(1-.62*age)
    z=base_z+seam*z
    dz*=seam*step
    points=np.column_stack((x,y,z))
    ob=mesh('Wind_cut_apron',points.tolist(),faces,[snow_material()])
    def field(name,c1,c2,c3):
        attr=ob.data.color_attributes.new(name=name,type='FLOAT_COLOR',domain='POINT')
        attr.data.foreach_set('color',np.column_stack((c1,c2,c3,np.ones_like(z))).astype('f').ravel())
    field('Compaction',packed*seam,mud*seam,ice*seam)
    field('Stamp',*tread)
    field('Thaw',age,mx(.76*tyre,trail*1.5),door)
    field('Timing',progress,mx(erode,curl),mx(armour,scar))
    deposition_layers(ob,points,dz,progress,windward)
    return ob


def animate(item,prop):
    g,h,i=base.GUSTS
    for frame,t in [(1,0),(g-10,.047),(g+7,.29),(h-11,.37),(h+9,.735),(i-6,.783),(i+10,.957),(120,1.)]:
        setattr(item,prop,t)
        item.keyframe_insert(data_path=prop,frame=frame)


class Shader:
    """Small layout helpers used by the grit, snow and glaze shaders."""
    def __init__(self,name,rgb,rough=.65,metal=0):
        self.mat=bpy.data.materials.new(P+name)
        self.mat.use_nodes=True
        self.mat.diffuse_color=(*rgb,1)
        self.nt=self.mat.node_tree
        self.new=self.nt.nodes.new
        self.link=self.nt.links.new
        self.p=self.nt.nodes.get('Principled BSDF')
        self.p.inputs['Base Color'].default_value=(*rgb,1)
        self.p.inputs['Roughness'].default_value=rough
        self.p.inputs['Metallic'].default_value=metal
        self.coords=self.new('ShaderNodeTexCoord').outputs['Object']

    def node(self,kind,**kw):
        n=self.new('ShaderNode'+kind)
        for k,v in kw.items():setattr(n,k,v)
        return n

    def feed(self,socket,val):
        if isinstance(val,(tuple,list)):socket.default_value=tuple(val) if len(socket.default_value)==len(val) else (*val,1)
        elif isinstance(val,(int,float)):socket.default_value=val
        else:self.link(val,socket)

    def set(self,key,v):
        self.feed(self.p.inputs[key],v)

    def op(self,mode,a,b,clamp=False):
        n=self.node('Math',operation=mode,use_clamp=clamp)
        self.feed(n.inputs[0],a)
        self.feed(n.inputs[1],b)
        return n.outputs[0]

    def add(self,a,b,c=False):return self.op('ADD',a,b,c)
    def mul(self,a,b,c=False):return self.op('MULTIPLY',a,b,c)
    def sub(self,a,b,c=False):return self.op('SUBTRACT',a,b,c)
    def contrast(self,a,gain,mid=.5):return self.mul(self.sub(a,mid-.5/gain),gain,True)

    def mix(self,t,a,b,mode='MIX'):
        n=self.node('MixRGB',blend_type=mode)
        for i,value in enumerate([t,a,b]):self.feed(n.inputs[i],value)
        return n.outputs[0]

    def tex(self,scale,detail=3,rough=.61,p=None):
        n=self.node('TexNoise')
        self.feed(n.inputs[0],self.coords if p is None else p)
        for name,value in [('Scale',scale),('Detail',detail),('Roughness',rough)]:
            self.feed(n.inputs[name],value)
        return n.outputs[0]

    def field(self,name):
        c=self.node('VertexColor',layer_name=name)
        s=self.node('SeparateXYZ')
        self.link(c.outputs[0],s.inputs[0])
        return s.outputs[:]

    def bump(self,v,distance,strength,normal=None):
        b=self.node('Bump')
        self.feed(b.inputs['Strength'],strength)
        self.feed(b.inputs['Distance'],distance)
        self.feed(b.inputs['Height'],v)
        if normal is not None:self.feed(b.inputs['Normal'],normal)
        return b.outputs[0]

    def layout(self):
        # Give the next artist space to read the controls.
        depth={}
        def walk(node,d):
            if node in depth and depth[node]>=d:return
            depth[node]=d
            for s in node.inputs:
                for l in s.links:walk(l.from_node,d+1)
        walk(self.nt.nodes.get('Material Output'),0)
        y={}
        for n,d in depth.items():
            n.location=(920-260*d,300-y.get(d,0))
            y[d]=y.get(d,0)+({'BSDF_PRINCIPLED':780,'TEX_NOISE':525,'TEX_COORD':324}.get(n.type,248))
        return self.mat


def snow_material():
    """Accumulation, spalled glaze and sheltered wet fines. Geometry stays opaque."""
    s=Shader('Firn',base.SNOW_RGB)
    s.set('IOR',base.ICE_IOR)
    s.set('Specular IOR Level',.52)
    packed,mud,ice=s.field('Compaction')
    boot,rut,traffic=s.field('Thaw')
    arrival,erode,armour=s.field('Timing')
    fine=s.tex(188,2,.54)
    chips=s.tex(55,3,.64)
    mid=s.tex(14,5,.61)
    vec=s.node('VectorMath',operation='MULTIPLY')
    rot=s.node('VectorRotate',rotation_type='Z_AXIS')
    s.link(s.coords,rot.inputs['Vector'])
    rot.inputs['Angle'].default_value=-WIND
    s.link(rot.outputs[0],vec.inputs[0])
    vec.inputs[1].default_value=(.51,4.3,1.34)
    comb=s.tex(2.18,5,.66,vec.outputs[0])
    wind_cut=s.contrast(s.add(s.mul(comb,.83),s.mul(mid,.17)),6.1,.483)
    melt=s.contrast(s.add(s.mul(mid,.6),s.mul(chips,.4)),5,.53)
    ice=s.mul(ice,s.add(.58,s.mul(melt,.78)),True)
    mud=s.mul(mud,s.add(.39,s.mul(chips,1.26)),True)
    packed=s.add(packed,s.mul(s.sub(comb,.46),.67),True)
    hardpan=s.mul(s.sub(1,wind_cut),s.add(.31,s.mul(armour,.48)))
    packed=s.add(packed,s.mul(hardpan,.258),True)
    packed=s.add(packed,s.mul(s.mul(melt,.28),traffic),True)
    dirt=s.contrast(s.add(s.mul(packed,.8),s.mul(mid,.46)),2.31,.69)
    silt=s.contrast(s.add(s.mul(mud,.72),s.mul(chips,.75)),3.5,.746)
    # Dust from the plough and boot edges catches in ice hollows.
    speck=s.contrast(s.add(s.mul(chips,.64),s.mul(fine,.36)),18,.665)
    speck=s.mul(speck,s.add(s.add(mud,dirt),s.add(s.mul(traffic,.47),s.mul(packed,.53)),True))
    base_grains=s.mix(s.contrast(fine,3),(.77,.793,.81),(1.112,1.102,1.10))
    surface=s.mix(s.add(s.mul(packed,1.49),s.mul(comb,.21),True),base.SNOW_RGB,base.CRUST_RGB)
    surface=s.mix(dirt,surface,s.mix(melt,(.192,.187,.18),(.058,.065,.066)))
    surface=s.mix(silt,surface,s.mix(melt,(.206,.134,.065),(.044,.032,.029)))
    surface=s.mix(ice,surface,s.mix(mid,(.032,.048,.06),(.125,.158,.173)))
    surface=s.mix(s.mul(speck,.87),surface,(.051,.037,.029))
    # Frost fractures under refrozen melt. Flow masks interrupt the seams.
    glass=s.node('TexVoronoi',voronoi_dimensions='2D',feature='DISTANCE_TO_EDGE')
    warp=s.node('VectorMath',operation='ADD')
    s.link(s.coords,warp.inputs[0])
    s.link(s.mul(mid,.072),warp.inputs[1])
    s.feed(glass.inputs['Vector'],warp.outputs[0])
    s.feed(glass.inputs['Scale'],11.3)
    crack=s.mul(ice,s.mul(s.contrast(mid,7.,.483),s.sub(1,s.mul(glass.outputs['Distance'],38,True))))
    surface=s.mix(s.mul(crack,.58),surface,(.57,.628,.68))
    # Dark mineral grit in the grooves, granular white ridges between.
    sole,cleat,halo=s.field('Stamp')
    soil=s.mix(melt,(.037,.039,.041),(.119,.072,.042))
    salt=s.mix(s.contrast(chips,4),(.31,.303,.267),(.56,.614,.63))
    print_mask=s.contrast(sole,2.4,.511)
    cleat=s.contrast(cleat,3.6,.481)
    surface=s.mix(s.mul(print_mask,.83),surface,salt)
    surface=s.mix(cleat,surface,soil)
    splash=s.mul(halo,s.contrast(s.add(s.mul(chips,.77),s.mul(fine,.23)),13,.582))
    surface=s.mix(s.mul(splash,.86),surface,soil)
    dirt=s.op('MAXIMUM',dirt,s.add(s.mul(cleat,.93),s.mul(splash,.46)))
    # Powder progresses up the shoulder first; rough, pale veneers overhang darker voids.
    deposit=s.node('Value',label='Storm deposition')
    animate(deposit.outputs[0],'default_value')
    cover=s.add(boot,rut,True)
    elapsed=s.sub(deposit.outputs[0],s.mul(arrival,.62))
    grain=s.add(s.mul(melt,.159),s.mul(chips,.271))
    powder=s.mul(cover,s.contrast(s.add(elapsed,grain),6.8,.465),True)
    powder=s.mul(powder,s.add(.78,s.mul(chips,.245),True))
    surface=s.mix(powder,surface,base.SNOW_RGB)
    wet=s.mul(s.add(ice,s.add(s.mul(dirt,.65),s.mul(silt,.43)),True),s.sub(1,powder))
    drift=surface_drift(s,comb,wet)
    wet=s.mul(wet,s.sub(1,s.mul(drift,.61)))
    surface=s.mix(s.mul(drift,.96,True),surface,(.822,.839,.849))
    s.set('Base Color',s.mix(.493,surface,base_grains,'MULTIPLY'))
    gloss=s.add(.469,s.mul(comb,.38))
    frozen=s.contrast(s.add(s.mul(fine,.83),s.mul(comb,.17)),41,.673)
    gloss=s.sub(gloss,s.add(s.mul(frozen,.51),s.mul(hardpan,.085)))
    s.set('Roughness',s.op('MAXIMUM',.087,s.sub(gloss,s.mul(wet,.485),True)))
    s.set('Coat Weight',s.add(s.mul(wet,.48),s.mul(frozen,.51)))
    s.set('Coat Roughness',s.add(.074,s.mul(chips,.25)))
    striae=s.add(s.mul(comb,.52),s.add(s.mul(wind_cut,.254),s.mul(drift,.296)))
    n1=s.bump(s.add(mid,striae),.013,.59)
    n2=s.bump(s.add(chips,s.add(s.mul(crack,.52),s.mul(speck,.39))),.0044,s.sub(.61,s.mul(wet,.35)),n1)
    s.set('Normal',s.bump(fine,.00131,s.sub(.49,s.mul(wet,.26)),n2))
    s.set('Coat Normal',n2)
    s.nt.animation_data.action.name=P+'Creep over wind slab'
    return s.layout()


def material(name,color,rough,metal=0,bump=.001,hue=None,coated=0):
    shader=Shader(name,color,rough,metal)
    rand=shader.node('NewGeometry').outputs['Random Per Island']
    blot=shader.tex(41,4,.61)
    fine=shader.tex(237,2,.64)
    b=shader.mix(shader.contrast(blot,3.7),color,hue or tuple(c*.54 for c in color))
    b=shader.mix(shader.mul(rand,.47),b,(.52,.535,.55),'MULTIPLY')
    if name in ('Slate_fissile','Shale_wet','Pink_feldspar','Basalt','Chalk','Iron_stone','Blue_lamella','Shale_inclusion','Shale_limonite'):
        # Worn patches on a few sides, powder stays on an upward facet.
        v=shader.node('SeparateXYZ')
        shader.link(shader.node('NewGeometry').outputs['Normal'],v.inputs[0])
        upward=shader.contrast(v.outputs[2],4.1,.62)
        rime=shader.contrast(shader.add(shader.mul(blot,.68),shader.mul(fine,.32)),8.8,.569)
        b=shader.mix(shader.mul(shader.mul(upward,rime),.84),b,base.CRUST_RGB)
    if name in ('Drift_chunks','New_powder','Pushed_crust','Old_dirty_ice'):
        b=shader.mix(shader.mul(fine,.78),b,base.SNOW_RGB)
    shader.set('Base Color',b)
    shader.set('Roughness',shader.add(rough-.18,shader.mul(blot,.37),True))
    if coated:
        shader.set('Coat Weight',coated)
        shader.set('Coat Roughness',shader.add(.089,shader.mul(blot,.19)))
    if bump:
        n=shader.bump(shader.add(blot,shader.mul(fine,.62)),bump,.44)
        shader.set('Normal',n)
    return shader.layout()


class Parts:
    """Combine the static details of one family without making hundreds of objects."""
    def __init__(self,*mats):
        self.v,self.f,self.ids=[],[],[]
        self.mats=list(mats)

    def add(self,vs):
        i=len(self.v)
        self.v.extend(vs)
        return list(range(i,len(self.v)))

    def face(self,inds,m):
        self.f.append(inds)
        self.ids.append(m)

    def loft(self,a,b,m,closed=True):
        for i in range(0 if closed else 1,len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]),m)

    def make(self,name,smooth=True):
        return mesh(name,self.v,self.f,self.mats,smooth,self.ids)

    def grit(self,r,x,y,w,l,h,a,m,z=None,quality=0):
        """Splintered aggregate, shale flakes and ice spalls. Half widths."""
        attached=z is None
        if attached:z=ground(x,y)
        if z is None:return
        n=4+int(cos(a*29)>-.28) if not quality else 4+quality
        b,c=r.uniform(-.42,.42),r.uniform(-.5,.44)
        ca,sa=cos(a),sin(a)
        rim=[(j*TAU/n+r.uniform(-.21,.21),r.uniform(.61,1.32)) for j in range(n)]
        def ring(t,d):
            p=[]
            for ang,rho in rim:
                dr=r.uniform(-.085,.085)
                i,j=(rho+dr)*w*cos(ang)*d,(rho+dr)*l*sin(ang)*d
                p.append((x+i*ca-j*sa,y+i*sa+j*ca,z+h*(t+b*i/w+c*j/l+r.uniform(-.18,.16))))
            return self.add(p)
        if quality:
            base=ring(-1.71,.84)
            if attached:
                # Bury the roots even on a convex corner of the crust.
                for idx in base:
                    vx,vy,vz=self.v[idx]
                    self.v[idx]=vx,vy,min(ground(vx,vy)-.009,vz)
            mid=ring(.28,1.07)
            cap=ring(.89,.58)
            self.face(base[::-1],m)
            self.loft(base,mid,m)
            self.loft(mid,cap,m)
            self.face(cap,m)
        else:
            bottom=z-.006-1.28*h
            if not attached:bottom=min(bottom,ground(x,y)-.006)
            root=self.add([(x,y,bottom)])[0]
            top=ring(.58,.923)
            for j in range(n):self.face((top[j],top[j-1],root),m)
            self.face(top,m)


def ground(x,y):
    """The actual tessellated cold surface, before the gusts."""
    p=surface.ray_cast((x,y,2.),(0.,0.,-1.),5.)[0]
    return p.z if p is not None else None


def legal(x,y,r=.02):
    return (X0+r<x<X1-r and Y0+r<y<Y1-r
          and (y<SY-r or x<SX-r or x>EX+r)
          and (y<base.FRONT-r or x<base.HUT_X[0]-r or x>base.HUT_X[1]+r))


def grit_fans():
    """Sharp stone, dull road grit, salt, and frozen shards of sand in spits."""
    r=Random(SEED+6)
    U=r.uniform
    p=Parts(material('Slate_fissile',(.108,.109,.135),.34,bump=.003,coated=.24),
            material('Shale_wet',(.069,.055,.046),.31,bump=.004,coated=.42),
            material('Pink_feldspar',(.34,.24,.17),.53,bump=.003),
            material('Iron_stone',(.19,.108,.042),.44,bump=.003),
            material('Chalk',(.495,.504,.499),.67,bump=.003),
            material('Halite',(.77,.741,.655),.39,bump=.002,coated=.15),
            material('Basalt',(.063,.063,.068),.39,bump=.004,coated=.23))
    soil=[0,0,1,1,2,3,4,5,6,6]
    def grit(u,v,rad,i,larger=False):
        if not legal(u,v,rad*1.61):return
        p.grit(r,u,v,rad,rad*U(.39,1.04),rad*U(.28,.84),U(-pi,pi),i,quality=(r.choice([1,1,2,3]) if larger else 0))
    for x,y,w,h in gravel_sites():
        far=y<-3
        for j in range(23 if far else 34):
            u,v=r.gauss(x,w*.5),r.gauss(y,h*.5)
            rad=U(.004,.013)*(1.92 if far else 1)
            grit(u,v,rad*(2.21 if j<5 else .93),r.choice(soil),j<9)
    for i in range(N_GRAIN_FANS):
        if i<18:
            x,y=U(-2.95,-1.53),U(-1.74,-.69)
            palette=[3,4,5,5,5,6]
        elif i<35:
            x,y=U(-1.52,.33),U(-1.64,-.87)
            palette=soil
        elif i<58:
            x,y=U(.22,3.33),U(-2.4,-1.03)
            palette=[0,1,4,5,5,6]
        else:
            # Displaced by the plough at the sides of the cut.
            x,y=r.choice([U(-2.32,-.16),U(2.84,5.7)]),U(-9.51,-5.83)
            palette=soil
        a=U(-1.4,.4)
        for j in range(r.randint(6,15)):
            t=U(0,.134)
            s=r.gauss(0,.015+.37*t)
            rad=U(.0019,.0076)*(2.6 if y<-4 else 1)
            grit(x+t*cos(a)-s*sin(a),y+s*cos(a)+t*sin(a),rad,r.choice(palette))
    for i in range(N_SPLASH):
        x,y=r.choice(gravel_sites())[:2]
        a=U(-pi,pi)
        length=U(.16,.56)
        for j in range(15):
            k=U(.1,1.)
            t=length*k
            s=r.gauss(0,.015*k+.006)
            rad=U(.003,.012)*(1.32-.72*k)*(2.4 if y<-4 else 1)
            grit(x+t*cos(a)-s*sin(a),y+s*cos(a)+t*sin(a),rad,r.choice(soil))
    # Vortices at concrete blocks and corners leave the heaviest grit in scalloped arcs.
    sites=SILT_EDDIES
    for i in range(N_SPIRALS):
        x,y=sites[i%len(sites)]
        size=.175 if y>-3 else .36
        for j in range(28):
            k=U(0,1)
            a=(i%3)*1.13+k*4.57
            rad=size*(.32+.7*k)*U(.87,1.16)
            grit(x+rad*cos(a),y+rad*sin(a),size*U(.016,.058),r.choice([0,1,1,3,6]))
    p.make('Scree_and_salt',False)


def clods():
    r=Random(SEED+7)
    U=r.uniform
    p=Parts(material('Drift_chunks',base.SNOW_RGB,.71,bump=.004,hue=base.CRUST_RGB),
            material('Pushed_crust',base.CRUST_RGB,.51,bump=.0027,hue=(.235,.209,.17)),
            material('Old_dirty_ice',(.347,.36,.38),.31,bump=.0023,hue=(.15,.13,.117),coated=.42),
            material('New_powder',base.SNOW_RGB,.68,bump=.0031,hue=(.672,.704,.742)))
    for cx,cy,a,f in sole_course():
        for j in range(13 if cy>-2.2 else 5):
            b=r.choice([-1,1])*U(.066,.096)
            t=U(-.171,.17)
            u,v=cx+b*cos(a)-t*sin(a),cy+t*cos(a)+b*sin(a)
            if not legal(u,v):continue
            rad=U(.004,.014)*(.57+.48*f)
            p.grit(r,u,v,rad*U(.49,.94),rad*U(.7,1.8),rad*U(.53,1.08),a+U(-.51,.51),r.choice([0,0,1,3,3]),quality=2)
    for i in range(N_CLUMPS):
        if i<78:
            x,y=U(-2.69,.46),U(-1.99,-.8)
            w=U(.01,.037)
        elif i<118:
            x,y=U(-3.42,3.6),U(-2.2,-.89)
            w=U(.021,.067)
            if -1.36<x<-.51:w*=.42
        else:
            t=U(1.46,7.32)
            b=mx(0,t-3.05)
            q=(r.choice([-1,1])*base.WHEEL_Y+r.choice([-1,1])*U(.23,.38))*sqrt(1+(.19*b)**2)-.095*b*b
            x,y=base.truck_world(t,q)[:2]
            w=U(.038,.128)
        for j in range(r.randint(2,5)):
            rad=w if j==0 else w*U(.124,.63)
            u,v=x+U(-w,w),y+U(-w,w)
            if not legal(u,v,rad*2):continue
            p.grit(r,u,v,rad,rad*U(.48,.93),rad*U(.24,.87),U(-pi,pi),r.choice([0,0,0,1,2,3,3,3]),quality=2 if j==0 else 1)
    ob=p.make('Heel_kick_and_rut_spoil')
    for pol in ob.data.polygons:
        if pol.material_index in (1,2):pol.use_smooth=False


def ice_edges():
    """Cantilevered shelves along the high sides of the melt. White trapped bubbles."""
    r=Random(SEED+8)
    U=r.uniform
    p=Parts(material('Thin_ice',(.26,.34,.395),.18,bump=.0011,hue=(.135,.17,.202),coated=.45),
            material('Milk_rind',(.68,.727,.772),.333,bump=.002,hue=(.38,.43,.48),coated=.41),
            material('Skim',(.135,.17,.192),.135,bump=.00074,hue=(.059,.065,.071),coated=.71))
    for x,y,w,h,level in spill_sites():
        for i in range(ICE_SECTORS):
            a0=TAU/ICE_SECTORS*(i+U(-.26,.26))
            length=U(.28,1.19)
            prev=None
            span=0
            for j in range(10):
                a=a0+length*j/9
                d=U(.88,1.13)
                u=x+d*w*cos(a)
                v=y+d*h*sin(a)
                if not legal(u,v,.026):
                    if span>1:p.face(prev,0)
                    if span==1:del p.v[-5:]
                    span=0
                    prev=None
                    continue
                z=min(ground(u,v)+.001,(ground(u,v)+level)*.5)
                l=U(.008,.021)*(.58+.47*sin(j*pi/9))
                section=p.add([(u+t*l*cos(a),v+t*l*sin(a),z+l*dz) for t,dz in
                               [(-.74,-1.33),(-.88,.08),(-.49,.38),(.49,.218),(.56,-1.31)]])
                if span==1:p.face(prev[::-1],1)
                if prev:
                    for k,m in enumerate([0,r.choice([0,0,1,1]),r.choice([0,2,2]),2]):
                        p.face((prev[k],prev[k+1],section[k+1],section[k]),m)
                    p.face((prev[-1],prev[0],section[0],section[-1]),2)
                span+=1
                prev=section
            if span>1:p.face(prev,0)
            if span==1:del p.v[-5:]
            for j in range(3):
                u,v=x+U(-w,w),y+U(-h,h)
                if legal(u,v):
                    l=U(.004,.024)
                    p.grit(r,u,v,l,l*U(.3,.89),U(.002,.006),U(-2,2),r.choice([0,1,2]),quality=int(j==0))
    p.make('Spalled_glaze',False)


def ground_frame(x,y,r):
    """Approximate a plane for half-buried metalwork on a lumpy surface."""
    z=ground(x,y)
    u=(ground(x+r,y)-ground(x-r,y))/(2*r)
    v=(ground(x,y+r)-ground(x,y-r))/(2*r)
    n=Vector((-u,-v,1)).normalized()
    i=Vector((1,0,u)).normalized()
    return Vector((x,y,z)),i,n.cross(i),n


def section_line(p,pts,width,m,n=6,aspect=1):
    """Solid line with rectangular, elliptical or hexagonal section."""
    prev=None
    points=[Vector(v) for v in pts]
    for i,x in enumerate(points):
        t=(points[min(i+1,len(pts)-1)]-points[max(i-1,0)]).normalized()
        u=Vector((-t.y,t.x,0)).normalized()
        v=t.cross(u)
        rad=width[i] if isinstance(width,list) else width
        a=p.add([x+rad*cos(TAU*(k+.5)/n)*u+rad*aspect*sin(TAU*(k+.5)/n)*v for k in range(n)])
        if not i:p.face(a[::-1],m)
        if prev:p.loft(prev,a,m)
        prev=a
    p.face(prev,m)


def ground_ice():
    """Rime cones and translucent splinters in the drip line of the eaves.

    These are frozen into the ground. Moving drops in the air are owned by LIFE.
    """
    r=Random(SEED+12)
    U=r.uniform
    core=Shader('Blue_ice',(.214,.288,.344),.195)
    core.set('IOR',base.ICE_IOR)
    core.set('Coat Weight',.43)
    core.set('Coat Roughness',.127)
    core.set('Transmission Weight',.27)
    frost=core.tex(65,3,.57)
    core.set('Roughness',core.add(.085,core.mul(frost,.23)))
    core.set('Normal',core.bump(frost,.0027,.48))
    core.set('Base Color',core.mix(core.contrast(frost,5),(.176,.267,.321),(.526,.618,.702)))
    core.mat.cycles.use_transparent_shadow=False
    p=Parts(core.layout(),material('Sintered_ice',(.631,.728,.754),.27,bump=.0019,
                                   hue=(.378,.429,.458),coated=.48),
            material('Rime_skin',(.729,.775,.786),.45,bump=.0024,hue=(.565,.605,.644),coated=.23))
    def cone(u,v,rad,h):
        z=ground(u,v)
        dx,dy=U(-.264,.36)*h,U(-.24,.22)*h
        n=r.choice([5,6,7,8])
        angles=[j*TAU/n+U(-.15,.15) for j in range(n)]
        prev=None
        for t,w in [(-.36,1.12),(.15,1.),(.67,.79),(.88,.52),(.99,.22)]:
            ring=[]
            for a in angles:
                d=rad*w*U(.78,1.23)
                ring.append((u+dx*t+d*cos(a),v+dy*t+d*sin(a)*.83,z+h*(t+U(-.055,.055))))
            section=p.add(ring)
            if prev:p.loft(prev,section,r.choice([0,0,1]) if t<.9 else r.choice([0,1,1,2]))
            else:p.face(section[::-1],0)
            prev=section
        p.face(prev,1)
    for i,(x,y,_) in enumerate(base.DRIP_TIPS):
        if SX<x<EX:continue
        x+=.062
        for j in range(RIME_CONES):
            a=U(-pi,pi)
            d=U(.034,.113)
            u=x+cos(a)*d
            v=y+sin(a)*d
            if not legal(u,v,.041):continue
            rad=U(.005,.023)
            height=rad*U(.63,2.21)*(1 if j==0 else .71)
            cone(u,v,rad,height)
        # Interrupted flow over ledges facing the door camera.
        for j in range(5):
            length=U(.081,.29)
            t0=U(.087,.49)
            l=U(-.057,.063)
            pts=[]
            for k in range(9):
                t=t0+length*k/8
                u=x+.22*t+.039*sin(t*12+x)+l+.004*sin(k+j)
                v=y-t
                if not legal(u,v,.037):break
                pts.append((u,v,ground(u,v)-.003))
            if len(pts)>1:
                width=U(.006,.015)
                section_line(p,pts,[width*U(.67,1.28) for _ in pts],r.choice([0,0,1]),6,.762)
        for j in range(25):
            u=x+r.gauss(.056,.109)
            v=y-r.uniform(.05,.61)
            if not legal(u,v):continue
            rad=U(.003,.013)
            p.grit(r,u,v,rad,rad*U(.64,1.5),rad*U(.62,1.42),U(0,TAU),r.choice([0,1,1,2]))
    p.make('Eave_ice_apron')


def service_debris():
    r=Random(SEED+9)
    U=r.uniform
    p=Parts(material('Pitted_washer',(.092,.055,.038),.51,.52,.0019,hue=(.309,.115,.03)),
            material('Bright_galvanising',(.535,.516,.424),.359,.75,.00075),
            material('PA66_ties',(.064,.057,.049),.44,bump=.00026),
            material('Clear_tie',(.63,.57,.429),.49,bump=.00027),
            material('PVC_old',(.15,.066,.032),.38,bump=.00056,hue=(.311,.096,.023)),
            material('Return_lead',(.025,.114,.201),.33,bump=.00051,hue=(.037,.226,.392)),
            material('Bare_strand',(.591,.253,.079),.31,.79,.00045),
            material('Seal_rubber',(.029,.028,.027),.53,bump=.00101),
            material('Cable_sleeve',(.51,.091,.034),.361,bump=.00078,hue=(.235,.064,.035)))
    # Galvanising has polished away on the outer roll and in the bore.
    ring_positions=WASHER_POINTS
    for h,(x,y) in enumerate(ring_positions[:N_WASHERS]):
        rad=U(.015,.028)
        c,u,v,n=ground_frame(x,y,rad)
        c+=n*U(-.0007,.0026)
        t=U(-.32,.29)
        v,n=v*cos(t)+n*sin(t),n*cos(t)-v*sin(t)
        k=19
        prev=None
        for rho,w,m in [(1,-.24,0),(1,-.065,0),(.93,0,1),(.46,0,0),(.39,-.047,1),(.39,-.24,0),(1,-.24,0)]:
            ring=p.add([c+rad*rho*(u*cos(i*TAU/k)+v*sin(i*TAU/k))+n*w*rad for i in range(k)])
            if prev:p.loft(prev,ring,m)
            prev=ring
    tails=CUT_TAILS
    for i,(x,y,a) in enumerate(tails[:N_TIES]):
        m=3 if i%3==0 else 2
        length=U(.118,.237)
        sag=U(.18,.48)
        c=U(-.48,.68)
        pts=[]
        for j in range(14):
            t=j/13
            f=a+c*t
            u=x+length*t*cos(f)
            v=y+length*t*sin(f)
            z=ground(u,v)
            pts.append((u,v,z-.001+.004*sin(pi*t)+.42*sag*max(0,t-.82)))
        section_line(p,pts,[.0052]*(len(pts)-2)+[.004,.001],m,4,.293)
        # ratchet head and slot
        a,b=Vector(pts[0]),Vector(pts[1])
        a.z+=.001
        d=(b-a).normalized()
        section_line(p,[a-.006*d,a+.008*d],.0093,m,4,.65)
        section_line(p,[a-.002*d+Vector((0,0,.004)),a+.004*d+Vector((0,0,.004))],.0063,7,4,.34)
    # Armoured cable and little cut ends of two-colour insulating sleeves.
    scraps=TRIM_OFFCUTS
    for i,(x,y,l,a,m) in enumerate(scraps):
        bend=U(-.72,.72)
        rad=U(.0041,.0091)
        pts=[]
        for j in range(13):
            t=j/12
            u=x+l*t*cos(a+t*bend)
            v=y+l*t*sin(a+t*bend)
            z=ground(u,v)
            pts.append(Vector((u,v,z-.003+rad*(.67+.88*sin(t*4.1)))))
        section_line(p,pts,rad,m,7)
        d=(pts[0]-pts[1]).normalized()
        for j in range(4):
            l=U(.012,.033)
            root=pts[0]+Vector((d.y,-d.x,0))*rad*.355*(j-1.5)
            end=root+d*l+Vector((U(-.006,.006),U(-.005,.005),U(-.004,.007)))
            section_line(p,[root-d*.002,(end+root)*.5+Vector((0,0,.003)),end],.00132,6,4)
    p.make('Old_cable_work',False)


def wind_keys(key,phase,amount=1.):
    """Three impacts, each with a different recovery time and local chatter."""
    g,h,j=base.GUSTS
    for f,v in [(1,.24),(10,.47),(18,.32),(g,.92),(g+4,.69),(g+7,.79),(g+16,.28),
                (48,.39),(52,.51),(57,.42),(64,.20),(h-7,.66),(h,1.),(h+5,.74),
                (h+8,.85),(h+15,.43),(101,.48),(j,.89),(113,.39),(120,.42)]:
        key.value=min(1,max(0,v*amount+.071*sin(f+phase)))
        key.keyframe_insert(data_path='value',frame=f+(phase if 1<f<120 else 0))


def hanger_strap(p,cx,cy,theta,count,pitch=.032,tilt=.59):
    """Bent galvanised perforated band. Proper open eyelets with rolled lips."""
    dx,dy=cos(theta),sin(theta)
    def world(x,y,z):
        t=x/(count*pitch)
        a=tilt+.45*sin(t*4.26)
        b=.011*sin(t*5.13)-.061*t*t
        u=cx+x*dx-b*dy
        v=cy+x*dy+b*dx
        h=ground(cx,cy)+x*slope+.022*sin((t+.32)*5.1)+.01*t
        return (u-dy*(cos(a)*y-sin(a)*z),v+dx*(cos(a)*y-sin(a)*z),h+y*sin(a)+z*cos(a))
    half=pitch*count*.5
    slope=(ground(cx+dx*half,cy+dy*half)-ground(cx-dx*half,cy-dy*half))/(2*half)
    # Square cell to round bore transition. Suppress internal end walls.
    for i in range(count):
        x=(i-(count-1)*.5)*pitch
        ring_count=16
        aa=[j*TAU/ring_count for j in range(ring_count)]
        def ring(rad,h,outer=False):
            coords=[]
            for a in aa:
                u,v=cos(a),sin(a)
                if outer:
                    k=max(abs(u),abs(v))
                    w,l=u/k*pitch*.5,v/k*pitch*.41
                else:
                    w,l=u*rad,v*rad
                coords.append(world(x+w,l,h))
            return p.add(coords)
        ro=ring(0,0,True)
        ri=ring(.0067,0)
        bevel=ring(.0059,-.0005)
        lower=ring(.0059,-.0021)
        back=ring(0,-.0021,True)
        p.loft(ro,ri,0)
        p.loft(ri,bevel,1)
        p.loft(bevel,lower,2)
        p.loft(lower,back,2)
        for j in range(16):
            if (i==0 and 6<=j<=9) or (i==count-1 and (j<=1 or j>=14)) or 2<=j<=5 or 10<=j<=13:
                k=(j+1)%16
                p.face((back[j],back[k],ro[k],ro[j]),1)


def fastener(p,x,y,theta,length=.078,rad=.007):
    # Flat-sided head, inset boss, corroded thread and a bare lead.
    c,u,v,n=ground_frame(x,y,min(.027,length*.31))
    d=u*cos(theta)+v*sin(theta)
    c+=n*rad*.39
    end=c+d*length
    section_line(p,[c,end-d*.003,end],[rad,rad,rad*.74],2,10)
    section_line(p,[c-d*.011,c-d*.008,c-d*.001,c+d*.0005],
                 [rad*1.73,rad*1.96,rad*1.96,rad*1.72],0,6)
    section_line(p,[c-d*.011,c-d*.0119],[rad,rad*.88],2,9)
    section_line(p,[c+d*.0006,c+d*.002,c+d*.003],[rad*1.87,rad*2.1,rad*2.06],1,12)
    for j in range(6):
        t=length-.0042-j*.0034
        section_line(p,[c+d*t,c+d*(t+.0014),c+d*(t+.0024)],
                     [rad,rad*1.16,rad],1 if j%3 else 0,8)


def clamp_scraps():
    p=Parts(material('Galvanic_bloom',(.36,.367,.288),.42,.76,.0012,hue=(.087,.065,.041)),
            material('Cut_edges',(.376,.353,.289),.328,.72,.00073,hue=(.624,.565,.457)),
            material('Tarnish',(.206,.098,.055),.54,.59,.00151,hue=(.052,.036,.026)),
            material('Split_wrap',(.027,.029,.035),.52,.19,.0012))
    for band in BANDS:
        hanger_strap(p,*band)
    for x,y,angle in RUSTED_BOLTS:
        fastener(p,x,y,angle)
    for x,y,a,rad in BURIED_SLEEVES:
        c,u,v,n=ground_frame(x,y,rad)
        h=u*cos(a)+v*sin(a)
        t=-u*sin(a)+v*cos(a)
        c+=n*(-.033 if x>0 else -.024)
        bend=.41 if x>3 else .6
        path=[c+rad*(h*(cos(q)+.18*q)+n*(sin(q)*.887+.16*sin(2*q))+
                     t*(bend*sin(q)+.094*q)) for q in np.linspace(-.49,3.93,31)]
        section_line(p,path,.007,0,8,.81)
        section_line(p,path[4:-8],.012,3,9,.91)
        for i in [5,6,15,16,19]:
            section_line(p,path[i:i+2],.01245,2,9,.92)
    p.make('Service_hardware',False)


def tape():
    """A torn end of old orange binding caught low on the scrap, whipping at gusts."""
    m=material('Frayed_vinyl',(.386,.058,.014),.39,bump=.00061,hue=(.609,.206,.071))
    lining=material('Adhesive',(.337,.223,.158),.56,bump=.00083)
    for i,(x,y,l,w) in enumerate(WIND_TAPE):
        p=Parts(m,lining)
        start=ground(x,y)-.011
        def ribbon(lean,roll):
            prev=None
            v=[]
            for j in range(25):
                t=j/24
                a=1.61+2.44*t+roll*sin(5.83*t)
                u=x+l*t*(.334+.525*lean)
                b=y+l*t*(.16-.29*roll)
                z=start+l*((.662-.39*lean)*sin(t*1.76)+.072*sin(9*t+roll*4)*t)
                z=max(z,ground(u,b)+.006*t)
                sec=[]
                for dv,dz in [(-.5,-.038),(.5,-.038),(.5,.038),(-.5,.038)]:
                    point=(u+.0043*dv*t,b+w*(dv*cos(a)-dz*sin(a)),z+w*(dv*sin(a)+dz*cos(a)))
                    if j==24:point=(point[0]-.013*dv,point[1],point[2]+.005*dv)
                    sec.append(point)
                if lean==0 and roll==0:
                    ring=p.add(sec)
                    if prev:
                        for k in range(4):
                            h=(k+1)%4
                            p.face((prev[k],prev[h],ring[h],ring[k]),int(k==0))
                    else:p.face(ring[::-1],0)
                    prev=ring
                v+=sec
            if prev:p.face(prev,0)
            return v
        ribbon(0,0)
        ob=p.make('Loose_binding_%d'%i,True)
        ob.shape_key_add(name='Basis')
        ob.data.shape_keys.name=ob.name+' movement'
        for j,(lean,roll) in enumerate([(1,.87),(.92,-.64)]):
            key=ob.shape_key_add(name='Twist_%d'%j,from_mix=False)
            key.data.foreach_set('co',np.asarray(ribbon(lean,roll),dtype='f').ravel())
            for f in range(1,125,3):
                envelope=.27+.70*max(np.exp(-((f-g)/10)**2) for g in base.GUSTS)
                value=.47+.38*sin(f*.92+i*5.14)+.095*sin(f*.317)
                key.value=envelope*(value if j else 1-value)
                key.keyframe_insert(data_path='value',frame=f)


def grass():
    """Old stems in the rock gaps. A few dead heads have gathered rime."""
    seeds=GRASS_ROOTS
    r=Random(SEED+10)
    U=r.uniform
    seed_detail=Random(SEED+14)
    mats=[material('Bents',(.255,.158,.062),.62,hue=(.528,.347,.182)),
          material('Sedge',(.131,.082,.038),.74,hue=(.192,.128,.06)),
          material('Seeds',(.207,.116,.049),.65,hue=(.107,.055,.028)),
          material('Hoarfrost',base.SNOW_RGB,.56,hue=(.496,.569,.617),coated=.21)]
    for group in range(3):
        p=Parts(*mats)
        slopes=[]
        for cx,cy in seeds[group:N_GRASS:3]:
            size=U(.105,.224) if cy>-2 else U(.172,.375)
            for j in range(r.randint(9,16)):
                start=len(p.v)
                x,y=r.gauss(cx,.026),r.gauss(cy,.02)
                z=ground(x,y)-.023
                a=U(-pi,pi)
                b=U(-.36,.34)
                tall=j in (2,5)
                length=size*(U(.98,1.26) if tall else U(.44,1.15))
                d=length*(U(.12,.45) if tall else U(.28,.83))
                width=U(.00165,.0039)*(1.49 if cy<-2 else 1)
                blade=[]
                for i in range(6):
                    t=i/5
                    dx=length*t**1.74*.42
                    blade.append(Vector((x+d*t*cos(a)+dx,y+d*t*sin(a)+.21*dx,
                                         z+length*(t-.176*t*t+b*t**3))))
                thickness=[width*(1-.91*(k/5)**2) for k in range(6)]
                # Triangular keel for highlights on both faces.
                section_line(p,blade,thickness,r.choice([0,0,1,1]),3,.56)
                if tall:
                    tip=blade[-1]
                    v=(tip-blade[-2]).normalized()
                    section_line(p,[tip-v*length*k for k in (.18,.142,.077,.041,-.022)],
                                 [width*m for m in (.38,1.8,2.32,1.72,.19)],2,4,.87)
                    for side in [-1,1,1]:
                        root=tip-v*length*seed_detail.uniform(.02,.15)
                        s=side*seed_detail.uniform(.009,.021)
                        delta=Vector((-v.y*s,v.x*s,s*.26))
                        b=root+v*length*seed_detail.uniform(.088,.169)
                        section_line(p,[root,b+delta],[width*.49,width*.079],seed_detail.choice([0,1,2,2]),3,.71)
                    if j==2:
                        p.grit(r,tip.x,tip.y,width*1.37,width*1.86,width*2.14,a,3,tip.z,1)
                if r.random()<.29:
                    section_line(p,[pt+Vector((-.0014,0,.001)) for pt in blade[1:4]],[width,width*1.3,.00081],3,3)
                flex=U(.146,.38)
                for q in p.v[start:]:
                    t=max(0,(q[2]-z)/length)
                    slopes.append(flex*length*t*t)
        ob=p.make('Rime_bent_%d'%group,True)
        ob.shape_key_add(name='Basis')
        ob.data.shape_keys.name=ob.name+' flex'
        key=ob.shape_key_add(name='Shear')
        coords=np.asarray(p.v)+np.asarray(slopes)[:,None]*np.array([WX,WY,-.42])
        key.data.foreach_set('co',coords.astype('f').ravel())
        wind_keys(key,group*2-2)



def stained_snow(x,y,packed,mud,ice,k,q):
    """Rust halos, a little blown sand and contact polish under each offcut."""
    sites=[(u,v,.036,.031) for u,v in WASHER_POINTS]
    sites.extend((u+.032*cos(a),v+.032*sin(a),.066,.037) for u,v,a in RUSTED_BOLTS)
    sites.extend((u,v,.087,.046) for u,v,*_ in TRIM_OFFCUTS)
    sites.extend((u,v,.126,.067) for u,v,*_ in BURIED_SLEEVES)
    sites.extend((u,v,.132,.055) for u,v,*_ in BANDS)
    sites.extend([(1.303,-1.608,.095,.042),(1.515,-1.695,.143,.043),
                  (2.372,-.93,.076,.04),(4.962,-7.24,.36,.126)])
    for u,v,w,l in sites:
        j=(ab(x-u)<w*2.8)&(ab(y-v)<l*2.8)
        r=((x[j]-u-.009*q[j])/w)**2+((y[j]-v-.009*k[j])/l)**2
        stain=exp(-r*.776)*(.83+.38*k[j]+.136*q[j])
        mud[j]=mx(mud[j],stain*.56)
        ice[j]=mx(ice[j],stain*.26)
        packed[j]=mx(packed[j],stain*.62)


def filings():
    """Metallic swarf and whipped up spalls from the service equipment."""
    r=Random(SEED+15)
    U=r.uniform
    p=Parts(*[bpy.data.materials[P+n] for n in
              ('Pitted_washer','Drift_chunks','Old_dirty_ice','New_powder','Shale_wet','Bare_strand')])
    for x,y,*_ in WASHER_POINTS+TRIM_OFFCUTS+RUSTED_BOLTS+BANDS+BURIED_SLEEVES:
        for j in range(9):
            t=r.gauss(.016,.043)
            u,v=x+t,y+t*.21+r.gauss(0,.022)
            w=U(.0021,.0081)*(1.53 if y<-4 else 1.)
            if not legal(u,v,w*2.5):continue
            p.grit(r,u,v,w*U(.86,1.85),w*U(.48,.97),w*U(.31,.87),U(-.92,.64),r.choice([0,0,1,2,2,3,3,3,4,5]))
    p.make('Swarf_and_splinters',False)


def fresh_lips():
    """Loose powder nests against the windward edges and overhangs the cuts.

    Each short tongue is based on the unfilled surface. It fattens just as the
    main settling layer catches up, then partly buries itself in the drift.
    """
    r=Random(SEED+16)
    U=r.uniform
    sites=sole_course()
    popular=sites[-5:]+[sites[3],sites[5],sites[6]]
    p=Parts(*[bpy.data.materials[P+n] for n in ('New_powder','Drift_chunks','Milk_rind')])
    delta=[]
    for i in range(POWDER_CLUSTERS):
        cx,cy,a,f=popular[i%len(popular)]
        side=-1 if i%3 else 1
        t=U(-.146,.126)
        for j in range(4):
            b=side*U(.055,.077)
            l=t+.011*j
            x=cx+b*cos(a)-l*sin(a)
            y=cy+l*cos(a)+b*sin(a)
            w=U(.006,.019)
            if not legal(x,y,w*2.4):continue
            z=ground(x,y)
            start=len(p.v)
            h=U(.004,.013)
            p.grit(r,x,y,w*U(1.,1.7),w*U(.42,.97),h,WIND+U(-.17,.18),r.choice([0,0,0,1,2]),z=z-.77*h,quality=1)
            for _,_,local_z in p.v[start:]:
                grow=max(0.,min(1.,1.+(local_z-z)/h))
                delta.append((.009*grow,.002*grow,.89*h*grow))
    ob=p.make('Powder_lips')
    ob.shape_key_add(name='Basis')
    ob.data.shape_keys.name=ob.name+' deposits'
    key=ob.shape_key_add(name='Rounding edges',from_mix=False)
    key.data.foreach_set('co',(np.asarray(p.v)+np.asarray(delta)).astype('f').ravel())
    animate(key,'value')


def failed_jumper():
    """Discarded foam-dielectric jumper washed out of the plough bank.
    The plug rests against snow, the far end remains buried in the slope.
    """
    r=Random(SEED+117)
    U=r.uniform
    m=lambda name:bpy.data.materials[P+name]
    marker=material('UV_faded_sleeve',(.741,.396,.057),.49,.04,.00093,
                    hue=(.413,.136,.021),coated=.23)
    brass=material('Nickel_over_brass',(.669,.49,.25),.285,.76,.00069,
                   hue=(.283,.196,.078),coated=.22)
    jacket=material('Scored_EPDM',(.026,.035,.044),.48,.07,.00142,
                    hue=(.091,.097,.084),coated=.15)
    p=Parts(jacket,brass,m('Cut_edges'),m('Seal_rubber'),m('Clear_tie'),marker,
            m('Cable_sleeve'),m('New_powder'),m('Pitted_washer'),m('Old_dirty_ice'))
    c=Vector((2.371,-.942,ground(2.371,-.942)+.018))
    d=Vector((-.914,-.433,-.002)).normalized()
    # Coupling nut, chamfer, annular opening, dark recess, insulator and inner pin.
    def turn(bands,n=14):
        prev=None
        for mm,rad,mi in bands:
            u=Vector((d.y,-d.x,0)).normalized()
            v=d.cross(u)
            ring=p.add([c+.001*(mm*d+rad*(u*cos(i*TAU/n)+v*sin(i*TAU/n))) for i in range(n)])
            if prev:p.loft(prev,ring,mi)
            else:p.face(ring[::-1],mi)
            prev=ring
        p.face(prev,mi)
    turn([(-92,18,0),(-77,20,0),(-45,20,3),(-42,18,3),(-38,19,2),
          (-34,19,1),(-31,22,2),(-12,22,1),(-10,24,2),(0,24,1),(2,22,2),
          (2,18,2),(0,17,1),(-7,17,8),(-7,11,3),(-3,11,4),(-3,5,4),
          (2,5,1),(6,4,1),(7,3,2)],18)
    turn([(-32,22,1),(-29,27.8,2),(-13,27.8,1),(-11,23,2)],6)
    for i in range(5):
        t=-74+5.3*i
        turn([(t,19.7,0),(t+1.4,21.6,0),(t+3,21.4,3),(t+4.5,19.8,3)],12)
    def cable(t):
        s=1-t
        b=c-d*.084
        return b*s**3+(b-d*.194)*3*s*s*t+Vector((2.857,-.503,.363))*3*t*t*s+Vector((3.102,-.489,.353))*t**3
    line=[cable(i/34) for i in range(35)]
    section_line(p,line,.017,0,12)
    for start,stop,rad,mi in [(.084,.181,.0182,5),(.098,.111,.0188,3),
            (.272,.448,.0189,6),(.372,.459,.0196,5),(.459,.48,.0194,3),
            (.51,.58,.0184,0),(.574,.59,.0192,6),(.624,.646,.0183,2)]:
        section_line(p,[cable(start+(stop-start)*i/4) for i in range(5)],rad,mi,12)
    for j in range(33):
        t=r.choice([U(.002,.186),U(.46,.619),U(.71,.905)])
        u=cable(t)+Vector((U(-.008,.007),U(-.011,.006),.015))
        w=U(.002,.009)
        p.grit(r,u.x,u.y,w,w*U(.54,1.54),w*U(.6,1.3),U(0,pi),
               r.choice([7,7,7,9]),z=u.z,quality=1)
    ob=p.make('Salvaged_jumper',False)
    for face in ob.data.polygons:
        if face.material_index in (0,3,5,6,7,9):face.use_smooth=True
    # The loose tail of split self-amalgamating tape vibrates in the lee.
    start=cable(.357)+Vector((.001,-.017,0.))
    strip=Parts(m('Cable_sleeve'),m('Adhesive'))
    def tail(flex,twist):
        coords=[]
        prev=None
        for i in range(20):
            t=i/19
            spin=.29+3.89*t+twist*sin(5*t)
            centre=start+Vector((.132*t*(.67+.3*flex),-.046*sin(t*2.49)+.046*t*twist,
                                 -.068*t+.057*flex*t+.013*t*sin(t*9+twist*3)))
            rim=[]
            for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1)):
                a=.0106*sx*(1-.11*t+.073*sin(i*9)) if i<19 else .0082*sx
                b=.00081*sy
                rim.append(centre+Vector((.003*t*sx if i<19 else -.009*sx,
                    a*cos(spin)-b*sin(spin),a*sin(spin)+b*cos(spin))))
            if not flex and not twist:
                ring=strip.add(rim)
                if prev:
                    for k in range(4):
                        strip.face((prev[k-1],prev[k],ring[k],ring[k-1]),int(k==1))
                else:strip.face(ring[::-1],0)
                prev=ring
            coords+=rim
        if prev:strip.face(prev,0)
        return coords
    tail(0,0)
    ob=strip.make('Split_weatherproof_wrap')
    ob.shape_key_add(name='Basis')
    ob.data.shape_keys.name=ob.name+' flutter'
    for i,twist in enumerate((.622,-.745)):
        key=ob.shape_key_add(name='Torsion_%d'%i,from_mix=False)
        key.data.foreach_set('co',np.asarray(tail(1,twist),dtype='f').ravel())
        for f in range(0,124,3):
            power=.22+.73*max(exp(-((f-g-2)/9.)**2) for g in base.GUSTS)
            wave=.48+.36*sin(f*.67+1.73)+.127*sin(f*.231)
            key.value=power*(wave if i else 1-wave)
            key.keyframe_insert(data_path='value',frame=f)


def broken_edges():
    """Clusters by cause. Separate scale distributions for plough spoil, the
    wash line, boot salt and ice. Each prototype is a small connected island
    in a hidden portion of the point mesh, split to instances by the modifier.
    """
    r=Random(SEED+41)
    U=r.uniform
    G=r.gauss
    C=r.choice
    names=('New_powder','Drift_chunks','Pushed_crust','Milk_rind','Old_dirty_ice',
           'Sintered_ice','Skim','Thin_ice','Halite','Basalt','Iron_stone',
           'Slate_fissile','Shale_wet','Pink_feldspar','Chalk','Tarnish','Bare_strand')
    p=Parts(*[bpy.data.materials[P+n] for n in names])
    # Multiple profiles of hail, thin sheets of glass ice, grit and metal flake.
    powder=[0,1,0,1,0,2,1,0,3]
    glasses=[4,5,7,6,4,7,3,5]
    grit=[8,8,9,10,11,12,12,9,13,14]
    metal=[15,15,16,11]
    materials=powder+glasses+grit+metal
    for i,mi in enumerate(materials):
        n=r.randint(5,8)
        tilt=U(-.31,.52)
        profile=[(2*pi*j/n+U(-.17,.19),U(.697,1.21)) for j in range(n)]
        prev=None
        for rise,extent in [(-2.4,.46),(.23,1.),(.72,.841),(.93,U(.31,.78))]:
            ring=[]
            for a,d in profile:
                x=extent*cos(a)*d*U(.96,1.066)
                y=extent*sin(a)*d*U(.93,1.046)
                z=rise+tilt*x+.216*y+U(-.143,.155)
                ring.append((x*.046,y*.046,z*.046))
            ids=p.add(ring)
            if prev:p.loft(prev,ids,mi)
            else:p.face(ids[::-1],mi)
            prev=ids
        p.face(prev,mi)
    k=len(p.v)
    pick=[0]*k
    angles=[(0,0,0)]*k
    scales=[(0,0,0)]*k
    def deposit(x,y,w,kind,angle=None):
        if not legal(x,y,w*1.46):return
        hit=surface.ray_cast((x,y,2.),(0,0,-1),5.)
        if hit[0] is None:return
        z=hit[0].z
        w*=U(.75,1.32)
        if kind==0:
            index=r.randrange(0,9)
            h,l=w*U(.39,.97),w*U(.46,.98)
        elif kind==1:
            index=r.randrange(9,17)
            h,l=w*U(.21,.54),w*U(.26,.91)
        elif kind==2:
            index=r.randrange(17,27)
            h,l=w*U(.39,.83),w*U(.38,1.06)
        else:
            index=r.randrange(27,31)
            h,l=w*U(.28,.48),w*U(.23,.72)
        # Protrude from and slope with the actual triangulated facet.
        normal=hit[1]
        if normal.z<0:normal=-normal
        yaw=U(-pi,pi) if angle is None else angle+U(-.31,.31)
        rot=normal.to_track_quat('Z','Y')
        rot=rot@Quaternion((0,0,1),yaw)
        angles.append(tuple(rot.to_euler()))
        scales.append((w/.046,l/.046,h/.046))
        pick.append(index)
        p.v.append((x,y,z-.108*h))
    # Corrosion and broken crust beneath the upper edge of a snow shelf.
    for i,(cx,cy,a,l,h) in enumerate(CRUST_BREAKS):
        for j in range(8):
            t=U(-.98,.96)
            u=t*l
            v=-(.43+t*t)*h
            for k1 in range(r.randint(3,10)):
                x=cx+cos(a)*u-sin(a)*v+G(0,h*.84)
                y=cy+sin(a)*u+cos(a)*v+G(0,h*.59)
                w=h*(U(.28,.89) if k1==0 else U(.073,.33))
                deposit(x,y,w,C([0,0,0,1,1,2]) if k1 else C([0,0,1]),a)
    # Short trails in the lost turn under the returns.
    for j in range(12):
        cx=U(.69,2.43)
        cy=-1.94-.072*(cx-1.58)**2+.061*(cx-1.58)+r.choice([-.17,.18])
        for i in range(13):
            deposit(G(cx,.067),G(cy,.042),U(.0028,.019),C([0,0,1,1,2,2]))
    # The dew line around each remnant of glaze. Flakes turn up on end
    # where the boot has broken the old film. Some dissolved road salt.
    for cx,cy,w,h,level in spill_sites():
        for i in range(12):
            a=U(-pi,pi)
            t=U(.79,1.12)
            x=cx+w*t*cos(a)
            y=cy+h*t*sin(a)
            for j in range(r.randint(2,8)):
                size=U(.0092,.026) if j==0 else U(.003,.0091)
                deposit(G(x,.029),G(y,.023),size,C([1,1,1,0,2]),a+pi*.5)
    # A shower of torn-up dark slush outside the heel and kicking toe.
    for cx,cy,a,f in sole_course():
        if cy< -2.1:continue
        for j in range(7):
            side=C((-1,1))
            b=U(.079,.133)*side
            t=U(-.223,.193)
            for l in range(r.randint(3,12)):
                u=G(b,.012)
                v=G(t,.021)
                size=U(.0021,.0083)*(1.29 if not l else .91)
                deposit(cx+u*cos(a)-v*sin(a),cy+u*sin(a)+v*cos(a),size,C([2,2,2,0,0,1]))
    # Fresh turns scour through brittle layers. Grow spray in short fans
    # between blocks, favouring the outside of the two tyre impressions.
    for sign in [-1,1]:
        for j in range(58):
            p0=U(4.6,8.37 if sign<0 else 9.92)
            side=C((-1,1))
            radius=U(.192,.349)
            for i in range(r.randint(5,18)):
                t=G(p0,.064)
                b=max(0,t-3.05)
                dist=G(radius,.049)
                q=(sign*base.WHEEL_Y+side*dist)*sqrt(1+(.19*b)**2)-.095*b*b
                x,y=base.truck_world(t,q)[:2]
                w=U(.02,.059) if i==0 and dist>.17 else U(.005,.029)
                deposit(x,y,w,C([0,0,0,1,1,2,2]) if i else 0,base.TRUCK_YAW-atan2(.19*b,1))
    # Salt and swarf fall from the broken armour and the door brushes.
    for x,y in [(2.385,-.93),(2.674,-.932),(2.94,-.66),
                (-1.765,-.959),(-2.11,-.864),(-.363,-1.236),(.447,-1.448)]:
        for i in range(42):
            t=U(-.11,.188)
            deposit(x+t,y+.24*t+G(0,.034),U(.0025,.0112),C([3,3,0,1,2]))
    ob=p.make('Windfall',False)
    for face in ob.data.polygons:
        if face.material_index<3:face.use_smooth=True
    me=ob.data
    def attribute(name,kind,values):
        a=me.attributes.new(P+name,kind,'POINT')
        vec=kind=='FLOAT_VECTOR'
        a.data.foreach_set('vector' if vec else 'value',
                           np.asarray(values,np.float32 if vec else np.int32).ravel())
    attribute('Variant','INT',pick)
    attribute('Turn','FLOAT_VECTOR',angles)
    attribute('Size','FLOAT_VECTOR',scales)
    mask=me.attributes.new(P+'Original','BOOLEAN','POINT')
    mask.data.foreach_set('value',np.arange(len(p.v))<k)
    ng=bpy.data.node_groups.new(P+'Shattered crust','GeometryNodeTree')
    for side in ('INPUT','OUTPUT'):
        ng.interface.new_socket(name='Geometry',in_out=side,socket_type='NodeSocketGeometry')
    def node(name,x,y):
        nd=ng.nodes.new(name)
        nd.location=x,y
        return nd
    def read(name,kind,x,y):
        nd=node('GeometryNodeInputNamedAttribute',x,y)
        nd.data_type=kind
        nd.inputs['Name'].default_value=P+name
        return nd.outputs['Attribute']
    link=ng.links.new
    split=node('GeometryNodeSeparateGeometry',-510,180)
    link(node('NodeGroupInput',-765,275).outputs[0],split.inputs[0])
    link(read('Original','BOOLEAN',-770,61),split.inputs[1])
    source=node('GeometryNodeSplitToInstances',-241,519)
    link(split.outputs[0],source.inputs['Geometry'])
    link(node('GeometryNodeInputMeshIsland',-534,487).outputs[0],source.inputs['Group ID'])
    inst=node('GeometryNodeInstanceOnPoints',65,339)
    inst.inputs['Pick Instance'].default_value=True
    link(split.outputs[1],inst.inputs['Points'])
    link(source.outputs[0],inst.inputs['Instance'])
    link(read('Variant','INT',-248,181),inst.inputs['Instance Index'])
    link(read('Size','FLOAT_VECTOR',-224,-219),inst.inputs['Scale'])
    turn=node('FunctionNodeEulerToRotation',-231,-76)
    link(read('Turn','FLOAT_VECTOR',-482,-85),turn.inputs[0])
    link(turn.outputs[0],inst.inputs['Rotation'])
    link(inst.outputs[0],node('NodeGroupOutput',329,338).inputs[0])
    ob.modifiers.new(P+'Swept gravel','NODES').node_group=ng
    ob['settled_fragments']=len(p.v)-k


def plough_cast():
    """Old compressed slabs chipped by the flat of the shovel. A wet dark
    undercut, a thin lift of old ice and variable white, rounded top crust.
    """
    r=Random(SEED+39)
    U=r.uniform
    p=Parts(*[bpy.data.materials[P+n] for n in
        ('Pushed_crust','Drift_chunks','New_powder','Sintered_ice','Old_dirty_ice','Thin_ice','Milk_rind')])
    def chip(x,y,w,l,h,a,wet=False):
        centre,u,v,n=ground_frame(x,y,w*.67)
        u,v=u*cos(a)+v*sin(a),v*cos(a)-u*sin(a)
        theta=U(-.41,.34)
        v,n=v*cos(theta)+n*sin(theta),n*cos(theta)-v*sin(theta)
        outline=[(-.93,-.68),(.11,-.93),(.682,-.73),(1,-.26),(.71,.14),
                 (.84,.68),(.066,.937),(-.76,.741),(-1,.31)]
        edge=[(w*(i+U(-.183,.19)),l*(j+U(-.18,.19))) for i,j in outline]
        rings=[]
        colour=r.choice([4,5,6]) if wet else r.choice([0,1,1,2])
        for depth,scale in ((-.55,.72),(.46,1.),(.76,.96),(.886,.851),(1.,.58)):
            row=[]
            for dx,dy in edge:
                pt=centre+scale*(u*dx+v*dy)+h*n*(depth+U(-.114,.121))
                if depth<0:pt.z=min(pt.z,ground(pt.x,pt.y)-.011)
                row.append(pt)
            ring=p.add(row)
            if not rings:p.face(ring[::-1],4)
            else:p.loft(rings[-1],ring,[4,3 if wet else 0,6 if wet else 1,colour][len(rings)-1])
            rings.append(ring)
        p.face(rings[-1],colour)
    # A rough pair of fans, only at the outside corners of the step.
    for cx,cy,a,count in [(-1.892,-1.036,.39,11),(.035,-.971,-.591,13)]:
        for i in range(count):
            t=U(-.16,.203)
            x=cx+t*cos(a)
            y=cy+t*sin(a)+r.gauss(0,.052)
            w=U(.027,.075)
            if not legal(x,y,w*1.49):y=SY-w*1.61
            chip(x,y,w,w*U(.51,1.21),w*U(.38,.83),a+U(-1.14,1.32))
    p.make('Shovel_cast')
    p=Parts(*p.mats)
    for i,(cx,cy,l) in enumerate([(-.272,-1.209,.129),(-2.245,-.941,.125),
                      (2.21,-1.328,.131),(1.721,-1.426,.243),(1.974,-1.359,.117)]):
        for j in range(4):
            a=U(-.41,.266)
            w=U(.017,.059)
            chip(cx+U(-l,l),cy+r.gauss(0,.033),w,w*U(.34,.96),w*U(.118,.371),a,True)
    ob=p.make('Lifted_ice_plates',False)
    for face in ob.data.polygons:
        if face.material_index in (1,2,6):face.use_smooth=True


def snowbound_reel():
    """A nearly spent reel left beside the east anchor. Alternating weathered
    end-grain slats, battered steel hub, old bonds and a crust of blown rime.
    """
    r=Random(SEED+147)
    U=r.uniform
    w=Shader('Salted_spruce',(.215,.153,.107))
    vec=w.node('VectorMath',operation='MULTIPLY')
    w.link(w.coords,vec.inputs[0])
    vec.inputs[1].default_value=(13.,21.,157.)
    grain=w.tex(1.,3,.67,vec.outputs[0])
    bleach=w.tex(8,3,.55)
    wash=w.mix(w.contrast(bleach,4.1),(.058,.043,.031),(.321,.232,.147))
    w.set('Base Color',w.mix(w.contrast(grain,6),wash,(.427,.367,.292),'MULTIPLY'))
    w.set('Normal',w.bump(grain,.0032,.48))
    w.set('Roughness',w.add(.46,w.mul(grain,.39)))
    p=Parts(w.layout(),*[bpy.data.materials[P+n] for n in
        ('Pitted_washer','Galvanic_bloom','Cut_edges','Scored_EPDM',
         'Cable_sleeve','Drift_chunks','Pushed_crust','New_powder','Old_dirty_ice')])
    x,y=4.983,-7.148
    c=Vector((x,y,ground(x,y)+.023))
    n=Vector((-.703,-.732,.081)).normalized()
    h=Vector((-n.y,n.x,0)).normalized()
    v=n.cross(h)
    def pos(x,y,d):
        return c+x*h+y*v+d*n
    def wheel(t,R,d):
        return pos(R*cos(t),R*sin(t),d)
    def annulus(R1,R2,d,depth,m,nseg=24):
        prev=None
        for rad,z in [(R2,d),(R2,d+depth-.002),(R2-.002,d+depth),(R1+.002,d+depth),(R1,d+depth-.002),(R1,d),(R2,d)]:
            ring=p.add([wheel(i*TAU/nseg,rad,z) for i in range(nseg)])
            if prev:p.loft(prev,ring,m)
            prev=ring
    # The front flange has warped slightly. Open seams between boards.
    annulus(.042,.234,-.278,.024,0,24)
    annulus(.03,.151,-.258,.235,4,24)
    annulus(.036,.223,-.042,.016,1,24)
    for i in range(-3,4):
        t=.349
        row=[]
        height=U(-.003,.003)
        for j in range(6):
            y0=i*.067+(j/5-.5)*.0637
            x0=sqrt(.237**2-y0**2)
            ring=[]
            for xx,zz in ((-x0+.003,-.026),(x0-.003,-.026),(x0,-.005),
                          (x0-.002,height),(-x0+.002,height),(-x0,-.004)):
                ring.append(pos(xx*cos(t)-y0*sin(t),xx*sin(t)+y0*cos(t),zz))
            ring=p.add(ring)
            if j:p.loft(ring,row[-1],0)
            else:p.face(ring,0)
            row.append(ring)
        p.face(row[-1][::-1],0)
    annulus(.039,.084,.003,.009,2,20)
    annulus(.035,.048,.012,.012,1,16)
    section_line(p,[c,c+n*.006],.041,4,16)
    for i in range(7):
        t=i*TAU/7+.181
        hub=wheel(t,.115,.001)
        section_line(p,[hub-n*.006,hub+n*.007],.022,1,10)
        section_line(p,[hub+n*.006,hub+n*.015,hub+n*.018],[.014,.014,.012],3,6)
    for i in range(6):
        path=[wheel(-.49+j*.216,.157+.006*sin(i+j/3),-.06-.032*i) for j in range(19)]
        section_line(p,path,.0165,4 if i!=2 else 5,6)
    # A length of sheath unwinds into the snow.
    path=[pos(-.11,-.021,-.079),pos(-.163,.073,-.108),pos(-.241,.149,-.154),
          pos(-.314,.14,-.18),pos(-.36,.096,-.193),pos(-.391,.03,-.197),
          pos(-.397,-.139,-.202)]
    section_line(p,path,.012,4,7)
    section_line(p,path[2:4],.0135,5,7)
    for i in range(3):
        strip=[pos(.203,.035,-.273),pos(.192,.124,-.293),
               pos(.167,.143-.02*i,-.35-i*.017),pos(.119,.073,-.382-i*.025),
               pos(.102,-.075,-.374-i*.043)]
        section_line(p,strip,.009,1 if i else 5,5)
    drum=p.make('Stranded_reel',False)
    for face in drum.data.polygons:
        if face.material_index in (4,5):face.use_smooth=True
    p=Parts(*p.mats)
    for d in [-.009,-.269]:
        path=[wheel(t,.238,d+.005*sin(t*17)) for t in np.linspace(.54,2.612,21)]
        section_line(p,path,[U(.026,.041)*sin((i+.56)*pi/21)**.51 for i in range(21)],6,7,1.41)
        for j in range(13):
            t=U(.54,2.6)
            u=wheel(t,.249,d+U(-.03,.024))
            w=U(.008,.027)
            p.grit(r,u.x,u.y,w,w*U(.77,1.65),w*U(.68,1.34),U(-1,1),r.choice([6,7,8,8,9]),z=u.z,quality=1)
    for j in range(8):
        a=pos(U(-.143,.131),.123,U(-.244,-.04))
        p.grit(r,a.x,a.y,.067,.048,U(.049,.093),U(-2,2),r.choice([6,6,7,8]),a.z,2)
    p.make('Drum_rime')


def pigtail():
    """Short, splayed length of flexible three-core cable in churned snow.
    A tired boot pulled the yellow earthing sleeve right off the braid."""
    r=Random(SEED+178)
    U=r.uniform
    p=Parts(*[bpy.data.materials[P+n] for n in ('Scored_EPDM','PVC_old','Return_lead',
            'UV_faded_sleeve','Bare_strand','Galvanic_bloom','Bright_galvanising','New_powder',
            'Pitted_washer','Tarnish','Seal_rubber')])
    def pin(x,y,h):
        return Vector((x,y,ground(x,y)+h))
    # Jacket partly submerged, the last four cm just above the crust.
    sleeve=[pin(1.697,-1.72,-.026),pin(1.651,-1.694,-.005),
            pin(1.613,-1.675,.008),pin(1.571,-1.673,.014),
            pin(1.512,-1.689,.017),pin(1.476,-1.706,.018)]
    section_line(p,sleeve,.014,0,11)
    end=sleeve[-1]
    d=(end-sleeve[-2]).normalized()
    section_line(p,[end-d*.03,end-d*.025,end-d*.012,end-d*.009],
                 [.014,.016,.016,.014],5,10)
    section_line(p,[end-d*.011,end-d*.007],[.016,.0157],6,10)
    section_line(p,[end,end+d*.002],.011,10,10)
    for i,(mi,a,length) in enumerate(((2,-.686,.121),(1,-.14,.086),(3,.359,.07))):
        axis=Vector((-cos(a),sin(a),0))
        root=end+Vector((0,.0062*(i-1),.0023))
        track=[root-d*.007,root+d*.01]
        for j in range(1,6):
            v=j/5
            pt=root+axis*v*length+Vector((.01*sin(2.16*v),-.021*sin(3*v),0))
            pt.z=max(ground(pt.x,pt.y)+.001,root.z+.022*sin(pi*v)-.013*v)
            track.append(pt)
        section_line(p,track,.0049,mi,7)
        for j in range(6):
            root=track[-1]+Vector((0,U(-.003,.003),U(-.002,.002)))
            tip=root+axis*U(.019,.051)+Vector((U(-.01,.01),U(-.009,.011),U(-.009,.011)))
            tip.z=max(ground(tip.x,tip.y)+.001,tip.z)
            section_line(p,[root-.003*axis,(root+tip)*.5+Vector((0,.002,.004)),tip],.00132,4,4)
    # Rusty locknut and two displaced thrust washers.
    for x,y,radius,sides,t in [(1.267,-1.591,.022,17,-.19),(1.235,-1.612,.018,16,.55),
                               (1.296,-1.556,.021,6,.33)]:
        c,u,v,n=ground_frame(x,y,.021)
        v,n=v*cos(t)+n*sin(t),n*cos(t)-v*sin(t)
        prev=None
        deep=.019 if sides==6 else .006
        c.z-=deep*.48
        for rad,h,m in [(1,0,8),(1,.86,8),(.91,1,6),(.55,1,9),(.51,.92,6),(.51,0,8),(1,0,8)]:
            ring=p.add([c+h*deep*n+rad*radius*(u*cos(i*TAU/sides)+v*sin(i*TAU/sides)) for i in range(sides)])
            if prev:p.loft(prev,ring,m)
            prev=ring
    for i in range(16):
        x=U(1.331,1.731)
        y=U(-1.79,-1.65)
        w=U(.004,.019)
        p.grit(r,x,y,w,w*U(.41,1.01),w*U(.51,1.05),U(-pi,pi),r.choice([7,7,7,8,9]),quality=1)
    ob=p.make('Broken_flex',False)
    for face in ob.data.polygons:
        if face.material_index in (0,1,2,3,7):face.use_smooth=True


def build():
    global collection,surface
    collection=bpy.data.collections.new('YARD')
    bpy.context.scene.collection.children.link(collection)
    snow=apron()
    snow.data.calc_loop_triangles()
    surface=BVHTree.FromPolygons([v.co[:] for v in snow.data.vertices],
                                  [f.vertices[:] for f in snow.data.loop_triangles],all_triangles=True)
    grit_fans()
    ice_edges()
    clods()
    service_debris()
    ground_ice()
    clamp_scraps()
    tape()
    grass()
    shale()
    filings()
    fresh_lips()
    failed_jumper()
    broken_edges()
    plough_cast()
    snowbound_reel()
    pigtail()
    surface=None
