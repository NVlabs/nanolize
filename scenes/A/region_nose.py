"""001 on the line. Forward fittings added to the shared parked airframe.

Build order is at the end of the module. Shop holds only the current build.
Each Batch makes one static mesh. Patina is a Batch with feathered coverage.
The parent applies the rotation from apron to world. Use apron metres here.
side() takes station and local height. polar() follows the drooped nose.
pane() takes the shared window fractions, v increasing from top to bottom.
In all three charts d goes out. Turned sections in turn() are in mm.

Dedicated JET materials are copied on write. No animation or render hooks.
USE_WIPE_MASK and GLASS_SCATTER control the veil on the three near panes.
"""
import math
from math import pi, tau, sin, cos, sqrt, ceil, hypot
from random import Random
import bpy
from mathutils import Vector as V
import base
import shared

SEED = 376073
SIDES = (-1, 1)

# Static ports, guide blocks and movable joint in the parked position.
FERRULE_HEADS = 5
TAPS = ((3.41, 1.402), (4.809, .635))
TAP_RIM_STEPS = 86
TAP_SCREWS = (.77,2.82,4.87)
GUIDE_BLOCKS = ((5.563,1.152),(5.591,1.964))
JOINT_SCUFFS = 13
RADOME = (2.412,1.712)
ACCESS = ((4.566, 1.787, .351, .213, .047),
          (6.34, 2.147, .183, .125, .061))
ROW_LENGTHS = (12, 9)
RUNOFF_STREAKS = 5
RADOME_FLECKS = 12

# Strakes, door and lower cheek.
ROOT_HEADS = (6.281,6.419,6.748,7.116,7.398,7.646,7.848)
STRIPS = ((6.102,.039,6),(7.204,.021,3),(7.853,.040,9))
LATCHES = ((7.63, -.82), (9.57, -.94), (10.70, -.863), (11.47, -.972))
LATCH_TRIM = (('ACA89E','B8B6AE',.331,.44), ('D6D0C1','D2D1CC',.274,.36),
              ('9B9C95','979585',.443,.625), ('B7ADA2','A4A39B',.34,.51))
KEEL_STATIONS = ((8.20,-1),(11.15,1))
HINGES = (.814, .232, -.396)
DOOR_X = base.DOOR[0]
DOOR_Z = base.DOOR[2] - base.AXIS_H
OPERATING_STEPS = (('1  TIRER','PULL'),('2  TOURNER','TURN'))
PLACARD_FLECKS = (18, 8)
TAB_WEAR = (3, 9, 4, 15)
THUMB_ARCS = 5
HANDLE_FLECKS = 13
SILL_SCARS = 39
SILL_PRINTS = 18
SILL_FLECKS = 16
SILL_HEADS = 6
HINGE_SCUFFS = ((.556,.019,.006,-.23),(.410,-.045,.009,.058),(.539,-.047,.013,.37))

# Glazing, wipers and gutter traces.
USE_WIPE_MASK = True
GLASS_SCATTER = .304
SPRING_TURNS = 43
DRAIN_RUNS = (.086,.223,.161,.064)
RIM_FLECKS = 17
# The corner parameters in shared._loft, clockwise in x,theta.
PANES = {
    'Windscreen': ((5.63,.040),(6.38,.033),(6.415,.684),(5.73,1.034)),
    'SlidingLight': ((6.542,.731),(7.132,.748),(7.05,1.126),(6.294,1.141)),
    'AftLight': ((7.274,.754),(7.54,.776),(7.93,1.095),(7.184,1.124)),
}
GLAZING = (('Windscreen', -1), ('SlidingLight', -1),
           ('AftLight', -1), ('Windscreen', 1))
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))


def jet(tag, i=0):
    suffix = f'.{i:03}' if i else ''
    return bpy.data.objects[base.PREFIX+'.'+tag+suffix]


def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def finish(name, color, rough, metal=.0, coat=.0, delta=.1, scale=68., source=None):
    """Local changes are always made on private copies."""
    if source is not None:
        m = source.data.materials[0].copy()
        m.name = 'NOSE_'+name
    else:
        m = bpy.data.materials.new('NOSE_'+name)
        m.use_nodes = True
    color = shared._linear('#'+color.lstrip('#'))
    m.diffuse_color = color
    p = bsdf(m)
    p.inputs['Base Color'].default_value = color
    p.inputs['Metallic'].default_value = metal
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Coat Roughness'].default_value = max(.085,rough*.58)
    p.inputs['Roughness'].default_value = rough
    nt = m.node_tree
    # Reuse the shared roughness graph if it is present.
    if delta:
        remap = next((n for n in nt.nodes if n.type=='MAP_RANGE'), None)
        if not remap:
            co = nt.nodes.new('ShaderNodeTexCoord')
            co.location = (-980,270)
            noise = nt.nodes.new('ShaderNodeTexNoise')
            noise.location = (-770,270)
            remap = nt.nodes.new('ShaderNodeMapRange')
            remap.location = (-530,270)
            nt.links.new(co.outputs['Object'], noise.inputs['Vector'])
            nt.links.new(noise.outputs[0],remap.inputs[0])
            nt.links.new(remap.outputs[0],p.inputs['Roughness'])
        noise = next(n for n in nt.nodes if n.type=='TEX_NOISE')
        noise.inputs['Scale'].default_value = scale
        noise.inputs['Detail'].default_value = 2.5
        remap.inputs['From Min'].default_value = .26
        remap.inputs['From Max'].default_value = .74
        remap.inputs['To Min'].default_value = max(.05,rough-delta)
        remap.inputs['To Max'].default_value = rough+delta
    return m


def palette():
    return dict(
        paint=finish('Fairings',shared.ENAMEL,.314,.045,.29,.042,15,jet('Strake')),
        cream=finish('Retouch','DDDCD0',.37,.045,.22,.056,27),
        patch=finish('Fresh_spray','EFEFE8',.238,.049,.443,.047,19),
        gray=finish('Aged_lacquer','C1BFB3',.432,.055,.13,.058,42),
        grime=finish('Watermark','A49F91',.536,.025,.04,.087,96),
        sealant=finish('Sealer','897E72',.47,.08,.08,.12,77),
        seam=finish('Seam','716E68',.55,.19,.03,.105),
        cast=finish('Cast','91918C',.346,.67,.07,.127,135),
        dull=finish('Dural','B2B0A6',.36,.57,.095,.104,53),
        light=finish('Satin','C6C6C1',.276,.77,.06,.094,42),
        fresh=finish('Replaced','E8E8E3',.16,.712,.277,.052,49),
        nick=finish('Nickel','C9CDD0',.19,.89,.08,.09,67),
        zinc=finish('Cadmium','AA9475',.317,.71,.03,.08,128),
        steel=finish('Hardened','716F69',.327,.78,.1),
        blade=finish('Blade','222223',.632,0,0,.09,147),
        jap=finish('Black_bake','313336',.315,.26,.23),
        rubber=finish('Rubber','393738',.554,.05,.05,.08,132),
        gap=finish('Back_of_slot','202128',.629,.159,.0,.06),
        edge=finish('Triplex_edge','366565',.136,.43,.75,.05),
        gasket=finish('Mastic','504C46',.49,.145,0),
        red=finish('Marking',shared.TEST_RED,.372,.031,.22,.07,34),
        faded=finish('Worn_red','B45350',.46,.03,.065,.09,82),
        black=finish('Carbon','493E39',.456,.027,.07,.09,60),
        lightink=finish('Letter','F0E6D4',.443,.023,.075,.068,71),
    )


class Batch:
    """Small joined parts per assembly. Rings are ordered CCW when
    looking at their outer face, profiles from the outside toward axis."""
    def __init__(self, shop, name, shadows=True):
        self.shop, self.name = shop, 'NOSE_'+name
        self.shadows = shadows
        self.v, self.f, self.ids, self.smooth, self.slots = [], [], [], [], {}

    def face(self, indices, mat, smooth=False):
        self.f.append(indices)
        self.ids.append(self.slots.setdefault(mat, len(self.slots)))
        self.smooth.append(smooth)

    def poly(self, points, mat):
        i = len(self.v)
        self.v.extend(points)
        self.face(tuple(range(i,len(self.v))),mat)

    def loft(self, rows, mats, close=True, smooth=True, cap=None, flip=False):
        n = len(rows[0])
        for j,row in enumerate(rows):
            k = len(self.v)
            self.v.extend(row)
            if not j:
                if cap:
                    self.face(tuple(range(k,k+n))[::1 if flip else -1],cap)
                continue
            m = mats if isinstance(mats,str) else mats[j-1]
            for i in range(n if close else n-1):
                a,b = k+i,k+(i+1)%n
                f = (a-n,b-n,b,a)
                self.face(f[::-1] if flip else f,m,smooth)
        if cap:
            self.face(tuple(range(k,k+n))[::-1 if flip else 1],cap)

    def finish(self):
        if not self.f:
            return
        me = bpy.data.meshes.new(self.name)
        ctr = self.v[0].copy()
        me.from_pydata([p-ctr for p in self.v], [], self.f)
        for mat in self.slots:
            me.materials.append(self.shop.mat[mat])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        obj = bpy.data.objects.new(self.name,me)
        self.shop.coll.objects.link(obj)
        obj.parent = self.shop.root
        obj.location = ctr
        obj.visible_shadow = self.shadows
        return obj


class Shop:
    def __init__(self):
        self.coll,self.root = base.package('NOSE')
        self.rng = Random(SEED)
        self.mat = palette()


def side(x,z,d=0.,s=-1):
    w,k,h=shared._hermite(shared._LOW,x)
    a=math.acos(max(-1,min(1,(2*z-k-h)/(h-k))))
    p=base.skin(x,s*a,nose=False)
    p.y += s*d
    return p


def polar(x,a,s=-1):
    """An approximately metric chart near one fitting on the rotating nose."""
    rad = (base.skin(x,s*(a+.001))-base.skin(x,s*(a-.001))).length/.002
    return lambda u,v,d=0.: base.skin(x+u,s*(a-v/rad),d)


def norm(fn,x,z):
    return ((fn(x+.001,z,0)-fn(x-.001,z,0)).cross(
            fn(x,z+.001,0)-fn(x,z-.001,0))).normalized()


def axes(n):
    n=V(n).normalized()
    x=(Y if abs(n.x)>.95 else X)
    x=(x-x.dot(n)*n).normalized()
    return x,n.cross(x),n


def turn(b,c,n,profile,mats,nseg=24,cap=None):
    """Lathe. Pairs (radius, axial height) in mm. N-gon caps deliberately flat."""
    u,v,n=axes(n)
    vectors=[.001*(u*cos(tau*i/nseg)+v*sin(tau*i/nseg)) for i in range(nseg)]
    b.loft([[c+ax*.001*n+r*q for q in vectors] for r,ax in profile],mats,cap=cap)


def fastener(b,p,n,r=.006,metal='cast',slot=True):
    """Shallow dimple and bevel, recessed seat, real slot between two lands."""
    u,v,n=axes(n)
    a=b.shop.rng.uniform(-pi,pi)
    u,v=u*cos(a)+v*sin(a),v*cos(a)-u*sin(a)
    def pt(x,y,z):
        return p + r*(x*u+y*v+z*n)
    N=16
    fresh=metal=='fresh'
    def circle(R,h):
        return [pt(R*cos(tau*i/N),R*sin(tau*i/N),h) for i in range(N)]
    if fresh:
        # A shallow raised countersunk head. Rolling the shoulder above
        # the washer leaves a 60 degree chamfer exposed to grazing light.
        N=36
        b.loft([circle(R,h) for R,h in ((1.22,-.14),(1.07,.053),(.979,.079),
               (.92,.071),(.899,.021),(.882,.022),(.864,.098),(.855,.120),
               (.80,.217),(.787,.239),(.749,.251),(.674,.26))],
               ['gray','dull','light','steel','gap','light','nick',
                'nick','nick','light','fresh'])
    else:
        b.loft([circle(R,h) for R,h in ((1.22,-.14),(1.07,.053),(.93,.087),(.83,.015),
                                          (.77,.046),(.735,.108),(.674,.143))],
               ['gray','dull','seam','gap',metal,metal])
    k=len(b.v)
    b.v.extend(circle(.674,.143))
    b.face(tuple(range(k,k+N)),'gap' if slot else metal)
    if slot and fresh:
        # Rolled nickel lip and a gently domed pair of lands. The polished
        # bevel sees the light sky when the flat of the slot faces the apron.
        for m in (1,-1):
            rows=[]
            for h in (.104,.107,.132,.185,.26,.36,.464,.56,.617,.652,.669):
                radius=sqrt(.674**2-h*h)
                row=[]
                for j in range(15):
                    u0=radius*sin(pi*(j/14.-.5))
                    k2=(u0*u0+h*h)/(.674**2)
                    z=.26+.104*(1.-k2)-.036*k2**9
                    if h<.11: z=.118 if h<.105 else z-.024
                    row.append(pt(m*u0,m*h,z))
                rows.append(row)
            b.loft(rows,['steel','nick']+['fresh']*8,False)
    elif slot:
        for m in (1,-1):
            a=.105
            arc=[a+(pi-2*a)*i/8 for i in range(9)]
            b.loft([[pt(m*s*cos(t),m*s*sin(t),h) for t in arc]
                    for s,h in ((.674,.117),(.664,.209))],metal,cap=metal,smooth=False)


def rectangle(x,z,w,h,r,step=.033,div=6):
    """Rounded rectangle with extra points along the straight parts."""
    p=shared._perimeter(x,z,w,h,r,div)
    out=[]
    for (u,v),(a,c) in zip(p,p[1:]+p[:1]):
        count=max(1,ceil(hypot(a-u,c-v)/step))
        out.extend((u+(a-u)*j/count, v+(c-v)*j/count) for j in range(count))
    return out


def rim(b,fn,x,z,w,h,r,profile,mats,step=.029,flip=False):
    # Inset is positive toward the centre.
    loop=rectangle(x,z,w,h,r,step)
    def point(u,v,t,d):
        du = u-min(x+w/2-r,max(x-w/2+r,u))
        dv = v-min(z+h/2-r,max(z-h/2+r,v))
        return fn(u-t*du/r,v-t*dv/r,d)
    b.loft([[point(u,v,t,d) for u,v in loop] for t,d in profile],mats,flip=flip)


def fill(b,fn,x,z,w,h,r,d,mat,step=.03,flip=False):
    # Small curved plaques. Equipotential rows with rounded top and bottom.
    a=h/2-r
    vv=[-a-r*cos(i*pi/12) for i in range(6)]
    count=max(1,ceil(2*a/step))
    vv+=list(-a+2*a*i/count for i in range(count+1))
    vv+=list(a+r*sin(i*pi/12) for i in range(1,7))
    rows=[]
    count=max(1,ceil(w/step))
    for v in vv:
        half=w/2-r+sqrt(max(0,r*r-max(0,abs(v)-a)**2))
        rows.append([fn(x+half*(2*i/count-1),z+v,d) for i in range(count+1)])
    b.loft(rows,mat,close=False,flip=flip)


def ribbon(b,fn,pts,width,d,m,flip=False):
    """Paint, scored joints and narrow wear patches, with taper."""
    l,r=[],[]
    for i,(x,z) in enumerate(pts):
        a,c=pts[max(i-1,0)]
        u,v=pts[min(i+1,len(pts)-1)]
        w=(width if isinstance(width,(float,int)) else width[i])*.5/max(1e-9,hypot(u-a,v-c))
        l.append(fn(x+w*(v-c),z-w*(u-a),d))
        r.append(fn(x-w*(v-c),z+w*(u-a),d))
    b.loft([l,r],m,False,flip=flip)


def path(f,n=24):
    return [f(i/n) for i in range(n+1)]


def beam(b,p,q,n,w,h,mat,w2=None,h2=None):
    """Square channel with planed edges, upper face toward n."""
    t=(q-p).normalized()
    u=n.cross(t).normalized()
    v=t.cross(u)
    def section(c,a,d):
        return [c+i*u+j*v for i,j in shared._perimeter(0,0,a,d,.20*min(a,d),2)]
    b.loft([section(p,w,h),section(q,w2 or w,h2 or h)], mat, cap=mat, smooth=False)


def probe(shop):
    b=Batch(shop,'Pitot_glands')
    q=base.probe(0)
    axis=(q-base.probe(-1.)).normalized()
    # The shared probe tapers from 24 mm radius aft to 6 mm at the free end.
    turn(b,q,axis,[(16,-112),(17.7,-110),(18.3,-91),(19.4,-89),
                    (19.4,-83),(18,-81),(18,-77),(20.4,-75),(20.6,-69),
                    (22,-68),(23.5,-50),(24,-22),(26,-21),(27,-16),
                    (27,-10),(26,-8),(25,-7),(26,-5),(28,-4),(30,11),
                    (30.4,23),(27,32),(22,33)],
        ['steel','nick','steel','zinc','steel','gap','steel','nick','cast','light',
         'cast','seam','nick','steel','nick','steel','gap','steel','dull','nick','paint','cream'],40)
    turn(b,q,axis,[(10,-610),(14.5,-608),(15.1,-603),(15.5,-588),
                    (16,-587),(16,-565),(14,-562),(11.5,-561)],
         ['steel','nick','cast','nick','steel','nick','seam'])
    for i in range(FERRULE_HEADS):
        v=-Y*cos(i*tau/FERRULE_HEADS)+axis.cross(-Y)*sin(i*tau/FERRULE_HEADS)
        fastener(b,q-.032*axis+.0238*v,v,.0039,'steel')
    # Small collars at the roots of the two incidence vanes.
    for s in SIDES:
        shaft=(base.drooped((-.586,0,-.911+s*.075))+V(base.JET_POS)-base.probe(-.57)).normalized()
        turn(b,base.probe(-.57),shaft,[(7,8),(8,14),(7,18),(5,20)],
             ['cast','nick','steel'],16)
    b.finish()


def pressure_taps(shop):
    b=Batch(shop,'Static_ports')
    film=Batch(shop,'Pressure_halo',False)
    for x,a in TAPS:
        fn=polar(x,a)
        # Refinished spots where a masking disc was removed and the ports dressed.
        rows=[]
        circ=range(TAP_RIM_STEPS)
        # Scalloped just where the tape tore at the lower edge.
        loss=[shop.rng.uniform(-.0019,.0026) for i in circ]
        for r,d in ((.066,.00032),(.055,.00053),(.045,.00060),(.042,.00088),
                    (.04,.00092),(.038,.00072),(.022,.00127),(.016,.00188)):
            def at(t):
                i=round(t*TAP_RIM_STEPS/tau)
                rr=r
                if r>.050:
                    rr+=.0014*cos(3*t+x)+(.14+max(0,-sin(t+.7*x))**5)*loss[i]
                return fn(rr*1.08*cos(t),rr*sin(t),d)
            rows.append([at(i*tau/TAP_RIM_STEPS) for i in circ])
        # The tapped boss is dark. The flat mounting washer was
        # oversprayed with the cone and its screws are still bare.
        film.loft(rows,['patch','cream','gray','dull','seam','gray','steel'])
        for angle in TAP_SCREWS:
            u,v=.032*cos(angle),.032*sin(angle)
            fastener(b,fn(u,v,.00117),norm(fn,u,v),.0049,'cast',False)
        for u in (-.063,.063):
            ribbon(film,fn,[(u,-.012),(u,.011)],.0038,.00113,'faded')
        n=V((0,-.015,.002)).normalized()
        turn(b,fn(0,0,.003),n,[(11.8,13),(12.3,14.6),(11.7,16),(8.7,16.7),
                               (7.8,15.7),(5.5,15.4)],
             ['cast','light','nick','steel','gap'],24)
        # Outermost dark aperture just clears the plug in the common airframe.
        turn(b,fn(0,0,.003),n,[(6,15.32),(6,15.56)],'gap',18,'gap')
        for k in range(3):
            start=3.05+k*.32
            ribbon(film,fn,path(lambda t:(.049*cos(start+t*.209),.049*sin(start+t*.209)),6),
                   .0029,.00085,'grime')
    b.finish()
    film.finish()


def radome(shop):
    b=Batch(shop,'Radome')
    paint=Batch(shop,'Latch_polish',False)
    fn=polar(*RADOME)
    # A glossier ring around the frequently opened catch.
    fill(paint,fn,-.003,.005,.253,.177,.076,.00068,'patch',.017)
    rim(b,fn,0,0,.192,.127,.046,
        [(0,-.001),(.002,.0016),(.005,.0022),(.007,.0014),(.009,.0013),(.012,.0021),(.014,.0012)],
        ['cream','gray','seam','gasket','cast','cream'],.016)
    fill(b,fn,0,0,.169,.104,.034,.00164,'cream',.014)
    for x in (-.063,.063):
        for z in (-.033,.033):
            fastener(b,fn(x,z,.0018),norm(fn,x,z),.0083 if x<0 and z>0 else .0067,'fresh' if x<0 and z>0 else 'dull')
    rim(b,fn,0,0,.087,.045,.019,[(0,.0018),(.003,.0026),(.006,.0021)],
        ['cast','steel'])
    fill(b,fn,0,0,.076,.034,.0135,.00218,'gasket')
    # Rolled edge of slotted latch. Countersunk slot with two machined lands.
    rim(b,fn,-.004,0,.061,.029,.011,
        [(0,.00204),(.0013,.00302),(.0027,.00463),(.0041,.00516)],
        ['steel','cast','nick'],.009)
    fill(b,fn,-.004,0,.054,.022,.0076,.00512,'light',.006)
    rim(b,fn,-.004,.002,.043,.007,.0033,
        [(0,.00497),(.00074,.00564),(.00124,.00575),(.00186,.00531)],
        ['light','nick','steel'],.007)
    fill(b,fn,-.004,.002,.0394,.00337,.00155,.00524,'gap',.008)
    chip(paint,fn,-.021,.0053,.007,.0011,.132,.00579,'nick','cast')
    ribbon(paint,fn,[(.057,-.010),(.07,-.010),(.094,-.011)],.0036,.00275,'faded')
    # Cowl joints. A short row of heads follows the reinforced lip.
    for j,count in enumerate(ROW_LENGTHS):
        x=(2.203,5.448)[j]
        for i in range(count):
            a=(1.225,1.308)[j]+i*(.119,.087)[j]
            chart=polar(x,a)
            fastener(b,chart(0,0,.00047),norm(chart,0,0),.0073 if j and i==3 else .0055,
                     'fresh' if j and i==3 else 'cream',i%3==1 or j and i==3)
    b.finish()
    paint.finish()


def cheek_access(shop):
    b=Batch(shop,'Inspection_lids')
    ticks=Batch(shop,'Quarter_turns',False)
    for j,(x,a,w,h,r) in enumerate(ACCESS):
        fn=polar(x,a)
        if not j:
            # Screw-fastened lid on the moving cheek. Slightly interrupted
            # paint at the catch, just showing the old red setting mark.
            rim(b,fn,0,0,w,h,r,[(0,-.00043),(.002,.00052),(.003,.0008),
                             (.004,.00048),(.005,.00042),(.007,.00074),(.009,.00047)],
                ['paint','cream','seam','seam','gray','cream'])
            for s in SIDES:
                for v in (-h*.5+.028,h*.5-.028):
                    u=s*(w*.5-.029)
                    fastener(b,fn(u,v,.00056),norm(fn,u,v),.0058,'cream')
            u=w*.5-.039
            p=fn(u,0,.00068)
            n=norm(fn,u,0)
            turn(b,p,n,[(17,-.42),(16,.6),(14,1.1),(13,.52),(10,.35)],
                 ['gray','dull','seam','steel'])
            fastener(b,p+.00057*n,n,.0109,'cast')
            ribbon(ticks,fn,[(u+.014,.004),(u+.034,.005)],.0037,.00138,'faded')
            ribbon(ticks,fn,[(u+.041,.005),(u+.046,.005)],.0028,.00126,'faded')
        else:
            # Small oval inspection cover on the fixed sill.
            rim(b,fn,0,0,w,h,r,[(0,-.0006),(.0016,.00046),(.004,.00168),(.007,.00172),
                            (.01,.00091),(.012,.00076),(.015,.00201),(.018,.00233)],
                ['paint','gray','dull','steel','gasket','cast','light'],.012)
            fill(b,fn,0,0,w-.034,h-.034,r-.017,.00195,'gray',.013)
            for k in SIDES:
                u=k*(w*.5-.034)
                fastener(b,fn(u,0,.00202),norm(fn,u,0),.0085,'cast')
            # Shallow keyed cap with a single diagonal bayonet notch.
            p=fn(-.008,.001,.0021)
            n=norm(fn,-.008,.001)
            turn(b,p,n,[(32,-.8),(31,.9),(29,1.5),(26,1.8),(24,1.2),
                        (22,.74),(21,1.23),(19,2.7),(17,3.1)],
                 ['gray','cast','light','cast','gasket','gap','steel','dull'],28,'cast')
            t=(X*.88+Z*.46)
            t=(t-n*n.dot(t)).normalized()
            beam(b,p+n*.00314-.013*t,p+n*.00314+.013*t,n,.0051,.00043,'gap')
            ribbon(ticks,fn,[(.012,.011),(.021,.016),(.028,.019)],.004,.0042,'faded')
    b.finish()
    ticks.finish()


def joint(shop):
    """Bedding of the moving nose. Interpolate between the last drooped
    and first fixed frames. The large dark seal and steel edge are in JET."""
    b=Batch(shop,'Folding_joint')
    patina=Patina(shop,'Chafe')
    rng=shop.rng
    def pt(u,a,d):
        p=base.skin(shared.NOSE_JOINT,-a,d,nose=True)
        q=base.skin(shared.NOSE_JOINT+.002,-a,d,nose=False)
        return p.lerp(q,u)
    # Slip tape on the sliding side, under the flexible packing.
    prof=((.033,.00043),(.094,.0015),(.124,.00188),
          (.182,.00188),(.217,.0015),(.246,.00064))
    b.loft([[pt(u,.531+1.702*i/132,d) for i in range(133)] for u,d in prof],
           ['gasket','cast','dull','gray','cream'],False)
    # A very small number of rubs along the direction of travel.
    for i in range(JOINT_SCUFFS):
        pos=rng.choice((.86,1.173,1.39,1.94))+rng.uniform(-.071,.071)
        length=rng.uniform(.268,.722)
        p=path(lambda t:(.115+t*length,pos+.0032*sin(t*2.5)-.011*t),12)
        # Use the metric chart across the strip, not its fractional width.
        width=(pt(1,pos,0)-pt(0,pos,0)).length
        p=[(u*width,v) for u,v in p]
        patina.trace(lambda u,v,d:pt(u/width,v,d),p,rng.uniform(.003,.013),
                     .00195+i*.000028,rng.uniform(.195,.325),
                     'dirt' if i%4 else 'buff',.73)
    # Two short access blocks at the lower ends of the guides.
    for x,t in GUIDE_BLOCKS:
        fn=polar(x,t)
        w=.064 if t<1.4 else .083
        rim(b,fn,0,0,w,.091,.018,[(0,-.00047),(.002,.00082),(.004,.00107),
                                   (.006,.0012)],['cream','gray','cream'])
        for v in (-.023,.023):
            fastener(b,fn(0,v,.00056),norm(fn,0,v),.0051,'cream')
    patina.finish()
    b.finish()


def keel_ends(shop):
    # Join the two longitudinal lines in shared._belly around the keel.
    # Same developed coordinates as there. The joint narrows to the welded
    # section under the centreline.
    b=Batch(shop,'Keel_ends')
    fn=lambda x,q,d:base.skin(x,pi+q/base.RADIUS,d)
    q,r=.96,.076
    for x,s in KEEL_STATIONS:
        arc=path(lambda t:(x+s*r*sin(pi*t/2),q-r*(1.-cos(pi*t/2))),14)
        pts=arc+path(lambda t:(x+s*r,(q-r)*(1.-2*t)),96)[1:-1]
        pts.extend((xp,-v) for xp,v in reversed(arc))
        widths=[.00273+.0052*(abs(v)/q)**7 for xp,v in pts]
        ribbon(b,fn,pts,widths,.00092,'seam')
        for u,v in ((-.061,.023),(.058,-.014),(.098,-.081),(.097,-.273),
                    (.097,-.619),(.096,-1.601),(.098,-1.838)):
            a,c=x+s*u,q+v
            fastener(b,fn(a,c,.00054),norm(fn,a,c),.0052,'cream',False)
    b.finish()


def rails(shop):
    for s in SIDES:
        b=Batch(shop,'Slider_'+('L' if s<0 else 'R'))
        t=lambda x:1.063+.077*(x-2.54)/2.96
        fn=lambda x,v,d:base.skin(x,s*(t(x)-v),d)
        # A bedding strip beside the supplied track. Thin polished stop where
        # the stowed visor ends, and the two fasteners that take the thrust.
        b.loft([[fn(x,v,d) for x in (2.54+2.921*i/100 for i in range(101))]
                for v,d in ((-.023,.00018),(-.015,.0015),(-.006,.002),
                            (.005,.002),(.018,.0019),(.026,.0004))],
               ['gray','dull','gasket','cast','gray'],False,flip=s>0)
        rim(b,fn,5.365,0,.212,.067,.024,
            [(0,-.001),(.003,.0018),(.006,.0043),(.010,.0028)],
            ['seam','light','cast'],flip=s>0)
        fill(b,fn,5.365,0,.194,.049,.015,.0034,'cast',flip=s>0)
        for x in (5.294,5.416):
            for v in (-.017,.017):
                fastener(b,fn(x,v,.0035),-s*norm(fn,x,v),.0049,'light')
        b.loft([[fn(x,v,d) for x in (5.326,5.388,5.428,5.445,5.46)]
                for v,d in ((-.011,.0025),(-.009,.011),(-.006,.013),
                            (.004,.013),(.009,.011),(.011,.003))],
                ['steel','nick','light','nick','steel'],False,flip=s>0)
        # Transverse break of the slider, visible at the shoulder.
        bt=lambda x,v,d: base.skin(x,s*v,d)
        ribbon(b,bt,path(lambda f:(5.03+.033*f*f,.006+1.112*f),52),.0044,.00065,'gray',s<0)
        b.finish()


def pane(tag,s,u,v,d):
    a,c,e,g=PANES[tag]
    x=(1-v)*((1-u)*a[0]+u*c[0])+v*((1-u)*g[0]+u*e[0])
    if tag=='Windscreen':
        t=(1-v)*((1-u)*a[1]+u*c[1])+v*((1-u)*g[1]+u*e[1])
        return base.skin(x,s*t,d,nose=False)
    lo=.196+.020*(x-6.294)
    hi=.545+.072*(x-6.294)
    return side(x,lo+(hi-lo)*(1-v),d,s)


def pressure_spring(b,foot,top,n):
    """Tension spring and hooked keepers under the near wiper arm."""
    axis=(top-foot).normalized()
    span=(top-foot).length
    across=axis.cross(n).normalized()
    down=axis.cross(across)
    start=foot+axis*.021+down*.011
    end=foot+axis*min(.17,span*.5)+down*.009
    wire=(end-start).normalized()
    normal=wire.cross(across)
    for tip in (start,end):
        beam(b,tip-down*.012,tip+down*.004,n,.014,.004,'jap')
        turn(b,tip-across*.009,across,[(3.,0),(3.4,1.5),(2.75,3),(2.75,15),(3.3,17),(2.96,18)],
             'steel',12,'cast')
    rows=[]
    for i in range(SPRING_TURNS*12+1):
        t=i/(SPRING_TURNS*12)
        a=t*SPRING_TURNS*tau
        radial=normal*cos(a)+across*sin(a)
        q=start.lerp(end,t)+radial*.0042
        rows.append([q+.00122*(wire*cos(j*tau/7)+radial*sin(j*tau/7)) for j in range(7)])
    b.loft(rows,'steel',cap='cast')


def screen_flange(shop,tag,s):
    """Very shallow reveal around the existing line of flush heads."""
    b=Batch(shop,tag+'_flange_'+str(s))
    fn=lambda u,v,d:pane(tag,s,u,v,d)
    # Keep the heads proud of the flange. Use only a narrow shoulder on
    # the front glass to keep it away from the centre post.
    front=tag=='Windscreen'
    if not front:
        rim(b,fn,.5,.5,1.148,1.246,.167,[(0,-.00048),(.004,.00043),(.008,.00074),
            (.012,.00057),(.016,.00028)],['paint','gray','grime','cream'],.031,flip=s<0)
    # Fine exposed outer strip between rubber and alloy. Small change of
    # colour at the join between packing compound and pressed metal.
    rim(b,fn,.5,.5,1.079,1.108,.116,[(0,-.00043),(.003,.0021),(.008,.005),
        (.012,.007),(.016,.0088),(.021,.0097),(.032,.0103),(.036,.007)],
        ['gray','sealant','cast','light','zinc','gasket','rubber'],.024,flip=s<0)
    b.finish()


def wiper(shop,s):
    b=Batch(shop,'Parked_wiper_'+('L' if s<0 else 'R'))
    fn=lambda u,v,d: pane('Windscreen',s,u,v,d)
    # Heel on stationary sill. Knurled nut on a stepped bronze bush.
    p=fn(-.105,.867,0)
    n=s*norm(fn,-.105,.867)
    turn(b,p,n,[(46,-3),(46,1),(43,4),(39,4.3),(37,6),(29,7),
                 (28,15),(25,18),(19,19),(18,40),(17,44),(14,48),(11,49)],
         ['gasket','cream','cast','light','cast','jap','rubber','zinc','steel','nick','jap','cast'],32,'cast')
    turn(b,p,n,[(12.5,46),(12.5,54),(10,55.6)],'light',6,'cast')
    def blade(t,d):
        return fn(.08+t*.815,.889-.18*t+.025*sin(t*pi),d)
    def up(t):
        return s*norm(fn,.08+t*.815,.889-.18*t+.025*sin(t*pi))
    def wing(t):
        return up(t).cross((blade(t+.002,0)-blade(t-.002,0)).normalized())
    # Full contact neoprene edge, steel spine, four shoes, bridge and spring.
    profile=((-1,6),(1,6),(4,12),(3.3,15),(6.5,16),(6.5,19),(-6.5,19),(-6.5,16),(-3.3,15),(-4,12))
    b.loft([[blade(t,z*.001)+wing(t)*(.001*y) for y,z in profile] for t in (i/36 for i in range(37))],
           'blade',cap='blade',smooth=False)
    for sign in SIDES:
        for i in range(8):
            a,c=i/8,(i+1)/8
            beam(b,blade(a,.018)+sign*.006*wing(a),blade(c,.018)+sign*.006*wing(c),
                 up(a),.0025,.004,'steel')
    for l,r in ((.047,.421),(.579,.951)):
        mid=(l+r)*.5
        for u in (l,r):
            beam(b,blade(u-.018,.021),blade(u+.018,.021),up(u),.018,.011,'jap')
            beam(b,blade(u,.024),blade(mid,.031),up(mid),.012,.008,'jap')
        beam(b,blade(mid,.031),blade(.5,.045),up(.5),.016,.010,'jap')
        turn(b,blade(mid,.03)-wing(mid)*.011,wing(mid),
             [(4,0),(5,1),(4.4,3),(4,20),(4.5,21),(4.5,23)],'cast',12,'nick')
    heel=p+n*.032
    wrist=blade(.50,.049)
    joint=fn(.048,.85,.062)
    beam(b,heel,joint,n,.038,.020,'jap',.029,.017)
    beam(b,joint,wrist,up(.28),.027,.016,'jap',.016,.010)
    if s<0:
        pressure_spring(b,joint,wrist,up(.22))
    beam(b,heel+n*.010,joint+n*.008,n,.011,.0019,'steel')
    beam(b,blade(.474,.046),blade(.526,.046),up(.5),.028,.023,'rubber')
    for ctr,tx in ((joint,.06),(wrist,.5)):
        a=wing(tx)
        turn(b,ctr-.016*a,a,[(7,0),(7.6,1),(6,3),(6,28),(7,30),(6,32)],'steel',18,'cast')
        for k in SIDES:
            turn(b,ctr+.016*k*a,k*a,[(5.3,-1),(5.5,.3),(4.8,.86),(2.9,1.4)],
                 ['zinc','nick','cast'],14,'steel')
    b.finish()


def inner_frame(m,tag,s):
    """Optical return of the inner laminate, on the opaque exterior glass.
    Trace the sightline through the slab and a shallow air gap to its seat.
    Only diffuse backing colour changes here. The outer coat reflects the set.
    The convex opening is given by four half-planes in the mean pane plane.
    """
    nt=m.node_tree
    p=bsdf(m)
    def shader(kind,x,y,*values,**props):
        nd=nt.nodes.new('ShaderNode'+kind)
        nd.location=(x,y)
        for key,value in props.items():
            setattr(nd,key,value)
        for i,value in enumerate(values):
            if value is None:
                continue
            if isinstance(value,bpy.types.NodeSocket):
                nt.links.new(value,nd.inputs[i])
            else:
                nd.inputs[i].default_value=value
        return nd
    def vec(op,x,y,*args):
        return shader('VectorMath',x,y,*args,operation=op).outputs[
            'Value' if op=='DOT_PRODUCT' else 'Vector']
    def calc(op,x,y,*args):
        return shader('Math',x,y,*args,operation=op).outputs[0]

    fn=lambda u,v,d=0.:pane(tag,s,u,v,d)-V(base.JET_POS)
    corners=[fn(u,v,.007) for u,v in ((0,0),(1,0),(1,1),(0,1))]
    n=s*norm(fn,.5,.5)
    co=shader('TexCoord',-2960,-160).outputs['Object']
    ray=shader('NewGeometry',-4010,-700).outputs['Incoming']
    incoming=shader('VectorTransform',-3800,-700,ray,vector_type='VECTOR',
                    convert_from='WORLD',convert_to='OBJECT').outputs['Vector']
    mu=vec('DOT_PRODUCT',-3590,-700,incoming,n)
    mu=calc('MAXIMUM',-3390,-700,mu,.16)
    # Tangent shift in metres per unit tangent of the external ray.
    sq=calc('MULTIPLY_ADD',-3190,-920,mu,mu,1.4336)  # 1.56^2 - 1
    slab=calc('DIVIDE',-2780,-920,.039,calc('SQRT',-2990,-920,sq))
    recess=.037 if tag=='AftLight' else .018
    gap=calc('DIVIDE',-2990,-700,recess,mu)
    depth=calc('ADD',-2580,-700,gap,slab)
    shift=vec('SCALE',-2380,-700,incoming,None,None,depth)
    q=vec('SUBTRACT',-2160,-250,co,shift)
    planes=[]
    for i,(a,c) in enumerate(zip(corners,corners[1:]+corners[:1])):
        inward=s*n.cross(c-a).normalized()
        tmp=vec('DOT_PRODUCT',-1940,-220-i*246,q,inward)
        planes.append(calc('SUBTRACT',-1740,-220-i*246,tmp,inward.dot(a)))
    left=calc('SMOOTH_MIN',-1530,-320,*planes[:2],.027)
    right=calc('SMOOTH_MIN',-1530,-830,*planes[2:],.027)
    edge=calc('SMOOTH_MIN',-1330,-470,left,right,.027)
    dist=calc('MULTIPLY_ADD',-1130,-470,edge,5.,.29)
    remap=shader('ValToRGB',-898,-470,dist)
    remap.label='Slab, bedding and pressure frame'
    ramp=remap.color_ramp
    ramp.interpolation='EASE'
    colors=((.0,'303B3C'),(.192,'535F54'),(.228,'3B4744'),(.283,'303F40'),
            (.304,'928066'),(.321,'625F50'),(.367,'434D47'),(.413,'243332'),
            (.452,'47564A'),(.494,'424F44'),(.519,'222D31'),
            (.626,'192622'),(1., '485953' if tag=='AftLight' else '2F443E'))
    for i,(pos,color) in enumerate(colors):
        el=ramp.elements[i] if i<2 else ramp.elements.new(pos)
        el.position=pos
        el.color=shared._linear('#'+color)
    nt.links.new(remap.outputs[0],p.inputs['Base Color'])

    if tag=='SlidingLight':
        # The shot looks up and forward into the top of the flight deck.
        # Project the refracted sight line on to the centre windscreen rail.
        # Only the inner colour of the opaque laminate is affected. The sky
        # reflection is still the real outside, with its own moving normal.
        front=lambda u,v,d:pane('Windscreen',s,u,v,d)-V(base.JET_POS)
        origin=front(.5,.15,-.035)
        facing=s*norm(front,.5,.15)
        run=(front(1.,.15,0.)-front(.0,.15,0.)).normalized()
        up=facing.cross(run)
        side=vec('DOT_PRODUCT',-2660,-1475,q,facing)
        dz=calc('SUBTRACT',-2420,-1475,side,facing.dot(origin))
        cosine=vec('DOT_PRODUCT',-2670,-1730,incoming,facing)
        cosine=calc('MINIMUM',-2420,-1715,cosine,-.16)
        k=calc('DIVIDE',-2200,-1520,dz,cosine)
        behind=vec('SCALE',-2010,-1520,incoming,None,None,k)
        at=vec('SUBTRACT',-1820,-1540,q,behind)
        at=vec('SUBTRACT',-1610,-1540,at,origin)
        # Tangent-plane approximations to the two planes of the back of
        # the post, under a rounded shadow from the pressure frame.
        u=vec('DOT_PRODUCT',-1390,-1610,at,run)
        v=vec('DOT_PRODUCT',-1390,-1860,at,up+.056*run)
        xr=calc('MULTIPLY_ADD',-1150,-1620,u,-1.,.378)
        yr=calc('SUBTRACT',-1150,-1860,.091,v)
        shoulder=calc('SMOOTH_MIN',-914,-1670,xr,yr,.102)
        line=calc('MULTIPLY_ADD',-715,-1660,shoulder,3.46,.419)
        relay=shader('ValToRGB',-518,-1620,line)
        relay.label='Light through the forward glass, compression rail'
        stops=((.0,'192228'),(.174,'202D2F'),(.254,'2B3C39'),(.301,'4C564C'),
               (.325,'64685C'),(.34,'373C32'),(.362,'242822'),(.382,'191C17'),
               (.409,'1B272C'),(.44,'344748'),(.493,'3B6369'),
               (.65,'51818F'),(1.,'72989E'))
        ramp=relay.color_ramp
        ramp.interpolation='EASE'
        for i,(t,c) in enumerate(stops):
            el=ramp.elements[i] if i<2 else ramp.elements.new(t)
            el.position=t
            el.color=shared._linear('#'+c)
        mask=shader('MapRange',-1040,-930,edge,.045,.067,.0,.83)
        mix=shader('MixRGB',-439,-930,mask.outputs[0],remap.outputs[0],relay.outputs[0])
        nt.links.new(mix.outputs[0],p.inputs['Base Color'])

    # Through the back light the return of the frame is in front of the
    # bulkhead. A narrow shadow and a strip of unpainted alloy slide behind
    # the outer reflection when the sightline changes.
    if tag=='AftLight':
        depth=calc('DIVIDE',-2610,-1300,.179,mu)
        offset=vec('SCALE',-2380,-1300,incoming,None,None,depth)
        inner=vec('SUBTRACT',-2170,-1300,q,offset)
        u=(s*n.cross(corners[0]-corners[3])).normalized()
        v=n.cross(u).normalized()
        u=(u+.241*v).normalized()
        plane=vec('DOT_PRODUCT',-1950,-1300,inner,u)
        dist=calc('SUBTRACT',-1740,-1300,plane,u.dot(corners[3]))
        d=calc('MULTIPLY_ADD',-1520,-1300,dist,3.1,.34)
        plate=shader('ValToRGB',-1210,-1300,d)
        plate.label='Return of the side post'
        ramp=plate.color_ramp
        ramp.interpolation='EASE'
        stops=((.03,'555444'),(.185,'41413B'),(.24,'333D38'),(.285,'34443C'),
               (.302,'31372D'),(.36,'23291F'),(.379,'736F58'),(.406,'AFA688'),
               (.474,'928F7E'),(.493,'4F5047'),(.53,'2C3431'),
               (.543,'717056'),(.556,'242622'),(.617,'202729'),
               (.71,'495B51'),(1.,'223234'))
        for i,(t,c) in enumerate(stops):
            el=ramp.elements[i] if i<2 else ramp.elements.new(t)
            el.position=t
            el.color=shared._linear('#'+c)
        mask=shader('MapRange',-1030,-922,edge,.035,.061,.0,.905)
        # A shallow flange with cut-outs and the foot of a bracket.
        top=vec('DOT_PRODUCT',-1960,-1570,inner,v)
        h=calc('SUBTRACT',-1740,-1570,top,v.dot(corners[3]))
        shape=calc('MULTIPLY_ADD',-1480,-1570,h,2.17,-.17)
        fall=shader('ValToRGB',-1110,-1640,shape)
        fall.label='Small clamp across the post'
        ramp=fall.color_ramp
        ramp.interpolation='EASE'
        for i,(t,value) in enumerate(((0.,.36),(.172,.61),(.239,.39),(.253,1.14),
                                      (.271,.96),(.281,.18),(.299,.11),(.31,.32),
                                      (.326,.42),(.643,.71),(1.,.04))):
            el=ramp.elements[i] if i<2 else ramp.elements.new(t)
            el.position=t
            el.color=(value,value,value,1.)
        limit=shader('MapRange',-1140,-1940,d,.49,.595,.812,0.)
        detail=shader('MixRGB',-777,-1350,limit.outputs[0],plate.outputs[0],fall.outputs[0])
        detail.blend_type='MULTIPLY'
        mix=shader('MixRGB',-550,-990,mask.outputs[0],remap.outputs[0],detail.outputs[0])
        nt.links.new(mix.outputs[0],p.inputs['Base Color'])


def wiped_pane(shop,m,tag):
    """One photographic mask, mapped in metres. It only modulates the
    residual scatter and roughness of the outer surface."""
    nt=m.node_tree
    p=bsdf(m)
    def new(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    tex=new('TexCoord',-1660,855)
    mapping=new('Mapping',-1430,855)
    # Z is up the sides, the pilot's pane is sloped much further over.
    mapping.inputs['Rotation'].default_value=(1.34 if tag=='Windscreen' else 1.53,.105,.073)
    mapping.inputs['Location'].default_value=(.127,.78,0)
    mapping.inputs['Scale'].default_value=(1.15,1.15,1.15)
    nt.links.new(tex.outputs['Object'],mapping.inputs[0])
    img=new('TexImage',-1210,855)
    img.image=shop.film
    nt.links.new(mapping.outputs[0],img.inputs[0])
    remap=new('MapRange',-886,855)
    remap.inputs['From Min'].default_value=.047
    remap.inputs['From Max'].default_value=.652
    nt.links.new(img.outputs[0],remap.inputs[0])
    film=remap.outputs[0]
    for j,(key,level) in enumerate([('Roughness',.173),('Coat Roughness',.094)]):
        mr=new('Math',-665+j*195,750+j*75)
        mr.operation='MULTIPLY_ADD'
        nt.links.new(film,mr.inputs[0])
        mr.inputs[1].default_value=level
        inp=p.inputs[key]
        if inp.is_linked:
            nt.links.new(inp.links[0].from_socket,mr.inputs[2])
        else:
            mr.inputs[2].default_value=inp.default_value
        nt.links.new(mr.outputs[0],inp)
    scatter=new('Math',-470,-175)
    scatter.operation='MULTIPLY'
    nt.links.new(film,scatter.inputs[0])
    scatter.inputs[1].default_value=GLASS_SCATTER
    mix=new('MixRGB',-270,-135)
    mix.inputs[2].default_value=shared._linear('#928A70')
    nt.links.new(scatter.outputs[0],mix.inputs[0])
    inp=p.inputs['Base Color']
    if inp.is_linked:
        nt.links.new(inp.links[0].from_socket,mix.inputs[1])
    else:
        mix.inputs[1].default_value=inp.default_value
    nt.links.new(mix.outputs[0],inp)


def optical_normal(m,tag,s):
    """A smooth field fitted in aircraft coordinates. The front glass is
    nearly edge-on in the low shot. The mean normal of the shared pane can
    point away from this camera even on the visible fraction of the glass.
    Keep the side lights flatter, with a little roll in their outer layer.
    """
    import numpy as np
    fn=lambda u,v,d:pane(tag,s,u,v,d)
    mid=fn(.5,.5,.007)
    a,d=[],[]
    for i in range(11):
        for j in range(11):
            u,v=i*.1,j*.1
            a.append((*tuple(fn(u,v,.007)-mid),1.))
            d.append(tuple(s*norm(fn,u,v)))
    # Solve at build time. On the farm this is three dot products.
    mat=np.linalg.lstsq(np.asarray(a),np.asarray(d),rcond=None)[0]
    mat[:3,:]*={'SlidingLight':.597,'AftLight':.738,'Windscreen':1.}[tag]
    # A small difference in rake between the moving frame and fixed quarter
    # light. Give the latter a flatter aft edge and a little crossfall. This
    # lets the actual break in the northern sky roll across the outer ply.
    if tag=='AftLight':
        mat[3,:]+=(.081,.011,.012)
        mat[0,:]+=(.122,.0,-.085)
    elif tag=='SlidingLight':
        mat[3,:]+=(.033,.0,-.014)
        mat[0,:]+=(.074,.0,-.038)
    nt=m.node_tree
    def nd(kind,x,y):
        node=nt.nodes.new('ShaderNode'+kind)
        node.location=(x,y)
        return node
    pos=nd('TexCoord',-2010,1570).outputs['Object']
    sub=nd('VectorMath',-1790,1570)
    sub.operation='SUBTRACT'
    nt.links.new(pos,sub.inputs[0])
    sub.inputs[1].default_value=mid-V(base.JET_POS)
    combine=nd('CombineXYZ',-1320,1550)
    for j in range(3):
        dot=nd('VectorMath',-1560,1900-j*196)
        dot.operation='DOT_PRODUCT'
        dot.inputs[1].default_value=tuple(mat[:3,j])
        nt.links.new(sub.outputs[0],dot.inputs[0])
        nt.links.new(dot.outputs['Value'],combine.inputs[j])
    add=nd('VectorMath',-1120,1540)
    add.operation='ADD'
    nt.links.new(combine.outputs[0],add.inputs[0])
    add.inputs[1].default_value=tuple(mat[3,:])
    tr=nd('VectorTransform',-921,1540)
    tr.vector_type='NORMAL'
    tr.convert_from='OBJECT'
    tr.convert_to='WORLD'
    nt.links.new(add.outputs[0],tr.inputs[0])
    p=bsdf(m)
    nt.links.new(tr.outputs['Vector'],p.inputs['Coat Normal'])
    if tag=='Windscreen':
        nt.links.new(tr.outputs['Vector'],p.inputs['Normal'])


def finish_glass(shop):
    if USE_WIPE_MASK:
        import assets
        file=assets.path('acg_surfaceimperfections003','opacity')
        shop.film=bpy.data.images.load(file, check_existing=False)
        shop.film.name='NOSE_Wipe_mask'
        shop.film.colorspace_settings.name='Non-Color'
    for tag,s in GLAZING:
        i=int(s>0)
        o=jet(tag,i)
        tones={'Windscreen':'1F3139','SlidingLight':'293A41','AftLight':'344346'}
        m=finish(tag+('_R' if i else '_L'),tones[tag],.114,.116,.997,.033,9,o)
        p=bsdf(m)
        p.inputs['Coat IOR'].default_value=1.81 if tag=='AftLight' else 1.72
        p.inputs['IOR'].default_value=1.62
        p.inputs['Specular IOR Level'].default_value=.67
        if tag!='Windscreen':
            inner_frame(m,tag,s)
        if USE_WIPE_MASK and s<0:
            wiped_pane(shop,m,tag)
        optical_normal(m,tag,s)
        o.data.materials[0]=m
        g=jet(tag+'.seal',i)
        sleeve=finish(tag+'_compression'+str(i),'323333',.462,.09,.07,.089,85,g)
        transfer(sleeve,.665)
        g.data.materials[0]=sleeve


def laminate(shop,tag,s):
    b=Batch(shop,tag+'_laminate'+('_L' if s<0 else '_R'))
    # Inside the rubber lip, the stepped glass and wire bus have different
    # edge colours. Use the actual pane chart, allowing for the skew sides.
    fn=lambda u,v,d:pane(tag,s,u,v,d)
    loop=rectangle(.5,.5,1,1,.077,.035,9)
    samples=[]
    for i,(u,v) in enumerate(loop):
        r,t=loop[(i+1)%len(loop)]
        q,w=loop[i-1]
        x=(r-q)
        y=(t-w)
        tu=(fn(u+.001,v,0)-fn(u-.001,v,0))*500
        tv=(fn(u,v+.001,0)-fn(u,v-.001,0))*500
        inward=(tu.cross(tv)).normalized().cross((tu*x+tv*y).normalized())
        du=(inward.cross(tv)).dot(tu.cross(tv))/tu.cross(tv).length_squared
        dv=(tu.cross(inward)).dot(tu.cross(tv))/tu.cross(tv).length_squared
        samples.append((u,v,du,dv))
    def strip(w,d):
        return [fn(u+w*du,v+w*dv,d) for u,v,du,dv in samples]
    b.loft([strip(w*.001,d*.001) for w,d in ((10.,11.),(14.,15.4),(17.,13.2),(18.,10.1),
                                          (21.,9.4),(22.,8.6),(24.,8.4),(26.,7.85),(27.,7.1))],
           ['rubber','gasket','rubber','edge','nick','steel','edge','gap'],flip=s<0)
    b.finish()


def drains(shop,s):
    b=Batch(shop,'Gutter_'+('L' if s<0 else 'R'))
    # Short folded gutter under the windscreen, opening toward the cheek.
    fn=lambda u,v,d:pane('Windscreen',s,u,v,d)
    prof=((1.041,0),(1.047,.005),(1.052,.009),(1.058,.010),(1.061,.006),(1.066,.0002))
    b.loft([path(lambda u:fn(-.037+u*.752,v,d),36) for v,d in prof],
           ['seam','steel','dull','light','cream'],False,flip=s<0)
    u=.695
    rim(b,fn,u,1.057,.058,.028,.011,[(0,.002),(.003,.012),(.006,.010)],
        ['cast','steel'],flip=s<0)
    fill(b,fn,u,1.057,.048,.018,.007,.0103,'gap',flip=s<0)
    b.finish()
    dust=Patina(shop,'Seal_dust_'+str(s))
    # A single interrupted run and older traces either side of it.
    for i,length in enumerate(DRAIN_RUNS):
        u0=u+.019*(i-1.5)
        def run(t):
            return (u0+t*.028+t*t*.020+.0013*sin(19*t+i),1.058+length*t)
        dust.trace(fn,path(run,23),lambda t:(.035-.021*t),
                   .00078+i*.00005,.31 if i==1 else .216,'oxide',.89)
    dust.trace(fn,path(lambda t:(.04+.413*t,1.026+.003*sin(t*6)),36),
               .025,.0012,.39,'oxide')
    dust.trace(fn,path(lambda t:(.52+.26*t,1.029-.013*sin(t*5)),26),
               .023,.0013,.36,'dirt')
    if s<0:
        # In the swept field the outboard tip is the same distance from
        # the pivot. Solve on the front pane, stopping shy of the seal.
        pivot=fn(-.105,.867,0)
        radius=(fn(.895,.709,.007)-pivot).length
        def arc(t):
            v=.704-t*.547
            lo,hi=.04,.99
            for _ in range(16):
                mid=(lo+hi)*.5
                if (fn(mid,v,.007)-pivot).length<radius:
                    lo=mid
                else:
                    hi=mid
            return ((lo+hi)*.5,v)
        line=path(arc,58)
        dust.trace(fn,[(a+.009,c) for a,c in line],.027,.00743,.118,'salt',.42)
        dust.trace(fn,line[:39],.0054,.00758,.352,'salt',.37)
        dust.trace(fn,[(a-.004,c) for a,c in line[10:54]],.002,.00754,.138,'salt')
    dust.finish()


def window_seats(shop):
    # A little dull bedding compound at the low corners of the two
    # side panes. The seal, rim and all the heads are already in the jet.
    dirt=Patina(shop,'Glazing_compound')
    rimwear=Batch(shop,'Glazing_lands',False)
    rng=shop.rng
    for k,tag in enumerate(('SlidingLight','AftLight')):
        fn=lambda u,v,d:pane(tag,-1,u,v,d)
        # Water runs to the low point, gets through at just one corner.
        u0=(.839,.039)[k]
        for i in range(3):
            x=u0+.012*i
            length=rng.uniform(.119,.354)
            p=path(lambda t:(x+.008*t+.029*t*t+.0012*sin(12*t+i),
                             1.062+length*t),24)
            dirt.trace(fn,p,.028-i*.006,.00052+i*.000051,.30,'oxide',.83)
        for i in range(6):
            x=rng.uniform(.011,.915)
            length=min(.996-x,rng.uniform(.028,.325))
            p=path(lambda t:(x+t*length,1.058+.006*cos(t*7.)),21)
            dirt.trace(fn,p,.035,.0009+i*.000067,.215,'dirt',.28)
        # Very thin oxide trapped inboard of the gasket, never over the pane.
        for i in range(5):
            x=rng.uniform(.12,.78)
            length=min(.91-x,rng.uniform(.04,.269))
            v=.929-rng.uniform(.004,.015)
            p=path(lambda t:(x+t*length,v+.003*sin(11*t+i)),22)
            dirt.trace(fn,p,.015,.00835+i*.000045,.163,'salt',.48)
        for i in range(RIM_FLECKS):
            x=rng.uniform(.091,.89)
            rr=rng.uniform(.001,.0037)
            chip(rimwear,fn,x,1.046,rr*2.64,rr*1.73,rng.uniform(-.7,.7),
                 .01227+rng.uniform(-.00012,.00012),'dull','cast')
    dirt.finish()
    rimwear.finish()


# Local stroke alphabet for the two small bilingual placards. Coordinates in
# tenths of the cap height, with breaks for the stencil bridges. A slash
# starts the next pen stroke. No added type on the broad shoulder.
LETTERS={
    'A':('004A80','2464'),
    'C':('886A2A0802206082',),
    'D':('000A','2A5A87735020',),
    'E':('8A0A0080','0565'),
    'H':('000A','808A','0585'),
    'I':('0020','101A','0A2A'),
    'L':('0A0080',),
    'M':('000A448A80',),
    'N':('000A808A',),
    'O':('3A1A08021030','5A7A88827050'),
    'P':('000A6A88866525',),
    'R':('000A6A88866525','4580'),
    'S':('886A2A080725','657482602002'),
    'T':('0A8A','4A40'),
    'U':('0A021070828A',),
    'V':('0A408A',),
    '1':('062A20','0040'),
    '2':('082A6A88870080',),
}


def stencil(b,fn,x,z,words,height,d,m,weight=.122,aspect=.78,step=.05):
    rng=b.shop.rng
    w={'I':.245,'1':.49,' ':.5}
    pitch=.32
    length=sum(w.get(k,.80)+pitch for k in words)-pitch
    l=x-.5*length*height*aspect
    for ch in words:
        r=height*rng.uniform(.983,1.01)
        bottom=z-r*.5+r*rng.uniform(-.016,.016)
        for line in LETTERS.get(ch,()):
            pts=[(l+int(a,16)*r*aspect*.1,bottom+int(c,16)*r*.1) for a,c in zip(line[::2],line[1::2])]
            for u,v in zip(pts,pts[1:]):
                ds=V(v)-V(u)
                if ds.length==0:
                    continue
                ds.normalize()
                wi=height*weight*rng.uniform(.88,1.08)
                a=V(u)-ds*wi*.46
                c=V(v)+ds*wi*.46
                ribbon(b,fn,path(lambda t:a.lerp(c,t),ceil((c-a).length/step)),wi,d,m)
        l+=height*aspect*(w.get(ch,.80)+pitch)


def transfer(m,amount=1):
    """Keep a paint transfer from throwing a displaced second outline."""
    nt=m.node_tree
    p=bsdf(m)
    ray=nt.nodes.new('ShaderNodeLightPath')
    ray.location=(70,-320)
    glass=nt.nodes.new('ShaderNodeBsdfTransparent')
    glass.location=(190,-110)
    glass.inputs[0].default_value=(amount,amount,amount,1.)
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.location=(450,200)
    out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    out.location=(660,200)
    nt.links.new(ray.outputs['Is Shadow Ray'],mix.inputs[0])
    nt.links.new(p.outputs[0],mix.inputs[1])
    nt.links.new(glass.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],out.inputs['Surface'])


def instructions(shop):
    b=Batch(shop,'Instructions',False)
    for j,(a,c) in enumerate(OPERATING_STEPS):
        o=jet('Entry.tab',j)
        m=finish('Placard_'+str(j),'A34A47' if j else 'AC5751',.419,.034,.112,.119,67,o)
        transfer(m)
        o.data.materials[0]=m
        x=DOOR_X-.210+j*.420
        stencil(b,side,x,.56,a,.0285,.00575,'lightink',.146,.713 if j else .768)
        stencil(b,side,x,.513,c,.0236,.00575,'lightink',.153,.821)
    # Direction and stop for the handle, worn down at the heel of the palm.
    x,z=DOOR_X-.05,DOOR_Z
    arc=lambda a:(x+.163*cos(a),z-.163*sin(a))
    for l,r in ((.983,1.526),(1.553,2.065),(2.080,2.29)):
        ribbon(b,side,path(lambda t:arc(l+t*(r-l)),18),.0067,.00072,'black')
    a,c=arc(2.29)
    b.poly([side(a+.018,c+.006,.00077),side(a-.021,c+.022,.00077),side(a-.008,c-.018,.00077)],'black')
    b.finish()


def deposit_materials(shop):
    # Very small masks with soft coverage, no duplicate layer of skin.
    for name,tone,rough in (('oxide','6B5A46',.58),('salt','E6DBC3',.61),
                            ('dirt','474338',.65),('buff','E8EAE7',.168)):
        m=finish('Dry_'+name,tone,rough,.027,.065,.16,142.)
        p=bsdf(m)
        nt=m.node_tree
        attr=nt.nodes.new('ShaderNodeAttribute')
        attr.attribute_name='NOSE_coverage'
        attr.location=(-750,-170)
        noise=next(n for n in nt.nodes if n.type=='TEX_NOISE')
        f=nt.nodes.new('ShaderNodeMapRange')
        f.location=(-512,-118)
        f.inputs['From Min'].default_value=.305
        f.inputs['From Max'].default_value=.681
        f.inputs['To Min'].default_value=.15
        f.inputs['To Max'].default_value=1.0
        nt.links.new(noise.outputs[0],f.inputs[0])
        mul=nt.nodes.new('ShaderNodeMath')
        mul.operation='MULTIPLY'
        mul.location=(-273,-88)
        nt.links.new(attr.outputs['Fac'],mul.inputs[0])
        nt.links.new(f.outputs[0],mul.inputs[1])
        nt.links.new(mul.outputs[0],p.inputs['Alpha'])
        shop.mat[name]=m


class Patina(Batch):
    """Locally feathered traces with independent ragged leading edges."""
    def __init__(self,shop,name):
        super().__init__(shop,name,False)
        self.coverage=[]

    def trace(self,fn,points,width,d,opacity,mat='oxide',bias=0.,rough=.24):
        rng=self.shop.rng
        count=len(points)
        strengths=[rng.uniform(.62,1.17) for i in points]
        spread=[rng.uniform(1-rough,1+rough) for i in points]
        rows=[]
        for off in (-1,-.61,-.23,0,.31,.67,1):
            row=[]
            for i,(x,z) in enumerate(points):
                t=i/(count-1)
                a,c=points[max(0,i-1)]
                u,v=points[min(i+1,count-1)]
                mr=width(t) if callable(width) else width
                # End feathers soften even the shortest little run.
                fade=min(1.,t*7.,(1.-t)*4.)*(1.-bias*t)
                w=off*mr*.5*spread[i]*(.84+.16*fade)/max(1e-8,hypot(u-a,v-c))
                row.append(fn(x+w*(v-c),z-w*(u-a),d))
                self.coverage.append(min(1.,opacity*strengths[i]*fade*(1.-abs(off))**1.37))
            rows.append(row)
        self.loft(rows,mat,False)

    def finish(self):
        obj=super().finish()
        if obj:
            a=obj.data.attributes.new('NOSE_coverage','FLOAT','POINT')
            a.data.foreach_set('value',self.coverage)
        return obj


def chip(b,fn,x,z,l,w,angle,d,mat='dull',primer='gray'):
    """Short scallops of missing finish with a finer edge of exposed primer."""
    n=14
    raw=[]
    for i in range(n):
        r=b.shop.rng.uniform(.78,1.23)
        a=i*tau/n
        u=l*.5*r*cos(a)
        v=w*.5*r*sin(a)
        raw.append((u*cos(angle)-v*sin(angle),v*cos(angle)+u*sin(angle)))
    def loop(r,t):
        return [fn(x+u*r,z+v*r,d+t) for u,v in raw]
    b.loft([loop(1.30,0),loop(1,.00009),loop(.68,.00011)], [primer,mat])
    b.face(tuple(range(len(b.v)-n,len(b.v))),mat)


def hand_wear(shop):
    marks=Patina(shop,'Frequent_use')
    chips=Batch(shop,'Scuffs',False)
    rng=shop.rng
    x,z=DOOR_X-.050,DOOR_Z
    # Colour transfers from a thumb and rubbed arcs of polish around the latch.
    for j in range(THUMB_ARCS):
        r=.180+rng.uniform(.002,.066)
        th=rng.uniform(.07,.87)
        c=path(lambda t:(x+r*cos(th+t*.87),z-r*sin(th+t*.87)),36)
        marks.trace(side,c,.023 if j!=0 else .084,.00038+j*.00007,.123,
                    'buff' if j%2 else 'dirt')
    for i in range(3):
        p=path(lambda t:(x+.218-.019*t+i*.011,z-.079+.121*t),16)
        marks.trace(side,p,.033,.00046+i*.00004,.183,'oxide',.34)
    for i in range(HANDLE_FLECKS):
        t=rng.uniform(.11,.95)
        w=rng.uniform(.0009,.003)
        chip(chips,side,x+.236*cos(t*.77),z-.17*sin(t*.77),
             rng.uniform(w,.011),w,t*.55,.00082,'grime','cream')
    # Heel wear runs fore-and-aft on the stainless sill. A coat of touch-up
    # paint on the forward end has a few spatters at the mask.
    z=DOOR_Z-.9
    for i in range(SILL_SCARS):
        u=rng.uniform(-.29,.29)
        h=rng.uniform(.037,.090)
        length=rng.uniform(.002,.041)
        w=rng.uniform(.0005,.0024)
        chip(chips,side,DOOR_X+u,z+h,length,w,
             rng.uniform(-.34,.31),.00362+rng.random()*.00032,
             rng.choice(['cast','light','dull','gray','gray']),'dull')
    for i in range(SILL_PRINTS):
        u=rng.uniform(-.228,.27)
        h=rng.uniform(.1,.17)
        direction=rng.uniform(-.028,.017)
        p=path(lambda t:(DOOR_X+u+t*.054,z+h+direction*t+.007*t*t),10)
        marks.trace(side,p,rng.uniform(.007,.031),.00069+i*.000025,
                    rng.uniform(.1,.33),'dirt',.47)
    for i in range(SILL_FLECKS):
        chip(chips,side,DOOR_X+rng.uniform(-.306,-.181),z+rng.uniform(.118,.145),
             rng.uniform(.001,.012),.0026,-.12,.00094,'patch','cream')
    # A little oxidation below the three pintles, most under the lower one.
    for k,h in enumerate(HINGES):
        for i in range(k+1):
            u=DOOR_X+.503+.011*i
            p=path(lambda t:(u+.004*t+.00083*sin(21*t),h-.047-t*(.072+.038*k)),23)
            marks.trace(side,p,.012,.00062+i*.00008,.305,'oxide',.81)
        ux,vx,size,angle=HINGE_SCUFFS[k]
        chip(chips,side,DOOR_X+ux,h+vx,size,.003,angle,.0034,'cast')
        if k==2:
            chip(chips,side,DOOR_X+ux-.013,h+vx-.004,.006,.0019,.12,.0033,'dull')
    for j,(x,z) in enumerate(LATCHES):
        # The catches acquire different amounts of oxide on their lower bead.
        for k in range(1+j%3):
            u=x+.071-k*.049
            p=path(lambda t:(u+.021*t*t,z-.056-t*(.069+.022*k)),20)
            marks.trace(side,p,.017+k*.006,.00058+k*.00005,.246,'oxide',.85)
        for k in range(5-j):
            u=x+rng.uniform(-.068,.112)
            chip(chips,side,u,z-.067+rng.uniform(-.006,.002),.011,.003,
                 rng.uniform(-.62,.42),.00054,'gray','cream')
    marks.finish()
    chips.finish()


def runoff(shop):
    """Water ran while parked, then streamed aft: keep only dry deposits."""
    marks=Patina(shop,'Salt_tracks')
    chips=Batch(shop,'Paint_repairs',False)
    rng=shop.rng
    # Streak from the lower pressure orifice.
    for i in range(RUNOFF_STREAKS):
        k=rng.uniform(0.,.04)
        def curve(t):
            return (3.397+.011*i+.057*t*t+k*t+.0011*sin(33*t+i),
                    -1.435-t*(.453-.033*i))
        marks.trace(base.skin,path(curve,32),lambda t:.029*(1-.59*t),
                    .00058+i*.00005,.225,'oxide' if i%2 else 'dirt',.87)
    for x,a in TAPS:
        fn=polar(x,a)
        marks.trace(fn,path(lambda t:(.014+.227*t,-.012-.023*t),22),
                    .047,.00095,.194,'oxide',.65)
    # Lighter material lifted by the recent retouch around the radome.
    fn=polar(*RADOME)
    for i in range(RADOME_FLECKS):
        a=rng.uniform(-.73,2.19)
        chip(chips,fn,.119*cos(a),.086*sin(a),rng.uniform(.0017,.016),
             .004,a+pi*.45,.00083,'patch','cream')
    for i in range(3):
        k=i*.088
        marks.trace(fn,path(lambda t:(-.065+k+.021*t*t,-.061-.118*t),16),
                    .021,.001+i*.00004,.23,'dirt',.81)
    # Deposits along the underside of the port track, gathered at stops.
    for start,length in ((2.416,.447),(3.71,.277),(4.92,.535)):
        def guide(t):
            x=start+length*t
            return (x,-(1.078+.077*(x-2.54)/2.96))
        marks.trace(base.skin,path(guide,38),.019,.00189,.26,'dirt')
    for x,a,w,h,r in ACCESS:
        fn=polar(x,a)
        for k in range(3):
            u=rng.choice([-1,1])*rng.uniform(w*.22,w*.43)
            marks.trace(fn,path(lambda t:(u+t*t*.016,-h*.397-.105*t),18),
                        .019,.00094+k*.00005,.218,'oxide',.76)
    marks.finish()
    chips.finish()


def strake(shop,s):
    from mathutils.bvhtree import BVHTree
    # Use the four sections of the supplied strake. Each station gives
    # root on top, knife edge, bottom. Interpolate the span coordinate
    # there, then meet the real upper face. Opposite diagonals split the
    # non-planar quads on the two sides, changing the height by up to 6 mm.
    o=jet('Strake',int(s>0))
    o.data.materials[0]=finish('Strake_'+str(s),shared.ENAMEL,.32,.05,.36,.083,25,o)
    tree=BVHTree.FromObject(o,bpy.context.evaluated_depsgraph_get())
    pts=[v.co+V(base.JET_POS) for v in o.data.vertices]
    def skin(x,q,d):
        j=next((i for i in (0,3,6) if x<=pts[i+3].x),6)
        t=(x-pts[j].x)/(pts[j+3].x-pts[j].x)
        p=pts[j].lerp(pts[j+3],t)
        e=pts[j+1].lerp(pts[j+4],t)
        a=p.lerp(e,q)
        hit=tree.ray_cast(V((x,a.y,.1)),-Z)[0]
        if hit is not None:
            a=hit+V(base.JET_POS)
        return a+Z*d
    b=Batch(shop,'Step_warning_'+str(s),False)
    for j,q in enumerate((.378,.669)):
        for l,r in (((6.485,6.717),(6.724,6.789),(6.828,7.616))
                    if j==1 and s<0 else ((6.485,7.616),)):
            b.loft([path(lambda f:skin(l+(r-l)*f,q+h,.00021),64) for h in (-.012,.012)],
                   'faded' if j else 'red',False,flip=s<0)
    # Stencilled parallel to the root. The reference shows only the upper face marked.
    fn=lambda x,h,d:skin(7.053-s*(x-7.053),.523-h/.19,d)
    stencil(b,fn,7.053,0,'NE PAS MARCHER   DO NOT STEP',.033,.00032,'red',.15,1.14,.004)
    b.finish()


def strake_bedding(shop):
    """Fillet against the actual beveled metal on the near side. The chine
    twists across triangulated faces, so fit by ray casting at build time."""
    from mathutils.bvhtree import BVHTree
    o=jet('Strake')
    tree=BVHTree.FromObject(o,bpy.context.evaluated_depsgraph_get())
    b=Batch(shop,'Root_fillet')
    wear=Batch(shop,'Edge_chips',False)
    dirt=Patina(shop,'Root_soil')
    def apex(x):
        p=tree.ray_cast(V((x,-1.8,-.343+.014*(x-6))),Y)[0]
        if p is None:
            return side(x,-.343+.014*(x-6),.018+.112*(x-6))
        return p+V(base.JET_POS)
    def surface(x,y,upper):
        ray= -Z if upper else Z
        pt=tree.ray_cast(V((x,y,.2 if upper else -.63)),ray)[0]
        if pt is None:
            return apex(x)
        return pt+V(base.JET_POS)
    def contact(x,upper):
        edge=apex(x)
        p=surface(x,edge.y+.004,upper)
        for j in range(5):
            y=side(x,p.z-base.AXIS_H).y
            p=surface(x,y,upper)
        return p
    stations=[5.996+i*1.914/96 for i in range(97)]
    for upper in (False,True):
        sections=[]
        sg=1 if upper else -1
        for x in stations:
            a=contact(x,upper)
            f=min(1.,(x-5.99)*3.24,(7.919-x)*12)
            drop=(.017 if upper else .026)*f
            z=a.z-base.AXIS_H+sg*drop
            p=side(x,z,.00055)
            q=surface(x,a.y-.028*f,upper)
            q.z+=sg*.00023
            # The flange has a narrow cut edge and a pressed return.
            row=[side(x,z+sg*.005,-.00048),side(x,z+sg*.0034,.00091),
                 side(x,z+sg*.0014,.00106),p]
            row+=path(lambda t:p*(1-t)**2+a*(2*t*(1-t))+q*t*t,9)[1:]
            row.append(q-.0017*X-.0016*sg*Z)
            sections.append(row)
        b.loft(list(zip(*sections)),['paint','gray','cream']+['paint']*9+['cream'],
               close=False,flip=upper)
    def under(x,y,d):
        return surface(x,y,False)-d*Z
    def reveal(x,off,d):
        a=apex(x)
        return surface(x,a.y+off,False)-Z*d
    # Anti-chafe return on the blade. Taper to the existing ends and
    # follow both bevels. The lip is bright mostly where it has been rubbed.
    binding=Batch(shop,'Edge_return')
    xs=[6.007+j*1.884/194 for j in range(195)]
    sections=[]
    for x in xs:
        fade=min(1.,(x-xs[0])/.074,(xs[-1]-x)/.031)
        c=apex(x)
        h=fade*.00176
        section=[]
        for top in (False,True):
            sign=1. if top else -1.
            arc=[c+V((0.,h*u,h*v*sign)) for u,v in
                 ((-1.,0.),(-.86,.61),(-.56,.96),(-.19,1.13))]
            for width,extra in ((.00074,.00129),(.00254,.00153),(.0052,.00128),
                                (.0091,.00084),(.0117,.00063),(.0128,.00032),(.014,-.00018)):
                q=surface(x,c.y+width,top)
                q.z+=sign*(extra*fade-.00021*(1.-fade))
                arc.append(q)
            if top:
                section.extend(arc[1:])
            else:
                section.extend(arc[::-1])
        sections.append(section)
    binding.loft(list(zip(*sections)),['gray','set2','cream','paint','land','land','cream',
                 'dull','light','paint','paint','paint','cream','cream','land','land',
                 'paint','paint','cream','gray'],False)
    # Three rubbed patches on the lip change both the silhouette of the
    # enamel and its sheen. Exposed metal is brightest at the recent nick.
    for i,poly in enumerate(binding.f):
        edge=i//(len(xs)-1)
        x=xs[i%(len(xs)-1)]
        for k,(start,width,count) in enumerate(STRIPS):
            r=(x-start)/width
            if 0<=r<=1 and abs(edge-8.3+.65*sin(x*700))<2.7*sin(pi*r)+1.31:
                mat=('dull','light','nick')[k] if shop.rng.random()<.73 else 'cast'
                binding.ids[i]=binding.slots.setdefault(mat,len(binding.slots))
    binding.finish()
    run=Batch(shop,'Fin_fold',False)
    # Short clinched lower return with a joint on the last rib.
    def unit(x,u,d):
        y=apex(x).y
        return under(x,y+(contact(x,False).y-y)*u,d)
    ribbon(run,unit,path(lambda t:(6.158+t*1.718,.162+.019*sin(t*4)),143),
           .012,.00048,'set3')
    ribbon(run,unit,path(lambda t:(7.789+.024*t,.202+.665*t),49),
           .00289,.00055,'seam')
    for u in (.302,.717):
        p=unit(7.83,u,.00033)
        fastener(run,p,-norm(under,p.x,p.y),.0067,'gray',False)
    # A soft fan of oxide follows one of the fasteners, where the air
    # wraps around onto the lower surface.
    for j,(x,span) in enumerate(((6.445,.184),(7.399,.119),(7.652,.146))):
        y=contact(x,False).y-.049
        ps=path(lambda t:(x+t*span,y-.018*t-.012*t*t),16)
        dirt.trace(under,ps,.042-j*.004,.00064,.49,'dirt',.71)
    run.finish()

    # A few painted underside screws against the return.
    for x in ROOT_HEADS:
        y=contact(x,False).y-.047
        fn=lambda x,v,d:surface(x,v,False)-d*Z
        p=fn(x,y,.00023)
        fastener(b,p,-norm(fn,x,y),.00724,'dull' if x in (6.419,7.646) else 'cream',x<7)
    # Scallops in the lacquer on the rolled knife edge, rubbed through at
    # the two ends and on a third spot where the track changes sweep.
    def rubbed(x,width,d):
        point=apex(x)
        return surface(x,point.y+max(.002,width),False)-d*Z
    for pos,length,num in STRIPS:
        for i in range(num):
            x=pos+shop.rng.random()*length
            y=shop.rng.uniform(.0092,.017)
            chip(wear,rubbed,x,y,shop.rng.uniform(.004,.021),shop.rng.uniform(.0021,.0061),
                 shop.rng.uniform(-.11,.11),.00097+shop.rng.uniform(0,.00015),
                 'dull' if i%3 else 'light','cream')
    # Directions here are local x, local z. Keep these soft enough to die
    # into the shade below the fairing.
    for x0,x1 in ((6.1,6.63),(6.86,7.236),(7.46,7.813)):
        def track(t):
            x=x0+(x1-x0)*t
            return x,contact(x,False).z-base.AXIS_H-.028
        dirt.trace(side,path(track,28),.016,.00135,.211,'oxide')
    b.finish()
    wear.finish()
    dirt.finish()


def strake_ends(shop):
    """Close the exposed ends of the port strake. The bevel on the long
    edge ends a few millimetres inside the sharp end faces. A thin folded
    return bridges that step. Dimensions below follow those evaluated faces."""
    b=Batch(shop,'Strake_returns')
    edge=jet('Strake').data.vertices
    front=edge[1].co+V(base.JET_POS)
    back=edge[10].co+V(base.JET_POS)

    # Round leading corner, blended back into the root on both sides.
    def nose(dx,width,top,bottom):
        x=front.x+dx
        z=front.z+.014*dx
        y=side(x,z-base.AXIS_H).y-width
        q=width+.004
        return [V((x,y+q*u,z+v*(top if v>0 else bottom))) for u,v in (
            (1.4,1.21),(1.,1.),(.63,.80),(.22,.49),(.065,.31),(.006,.12),
            (0,-.027),(.027,-.172),(.114,-.336),(.337,-.584),
            (.655,-.81),(1.,-1.),(1.4,-1.25))]
    b.loft([nose(*r) for r in ((-.045,-.002,.002,.002),(-.038,.001,.004,.005),
            (-.03,.0037,.008,.009),(-.016,.007,.013,.014),
            (.001,.0103,.015,.018),(.016,.0116,.015,.020),(.031,.0127,.013,.022),
            (.052,.0136,.011,.026),(.074,.0148,.009,.027),(.09,.015,.006,.029),
            (.116,.015,.003,.029))],
           'paint',close=False)

    # The aft closeout wraps round a feathered lip and flattens onto
    # the triangular cheek. A casting fillet just clears the last bevel.
    def end(dx,y,thickness,roll,high,low):
        p=back+V((dx,y,.014*dx+.00027))
        def point(d,sg):
            h=roll+(high if sg>0 else low)*d
            return p+Y*d+sg*h*Z
        return ([point(d,1) for d in (.29,.262,.239,.21,.129,.051,.02,.006,.0015,0.)]
               +[p+Z*(.83*roll)-Y*(.68*thickness),p-Y*thickness,
                 p-Z*(.83*roll)-Y*(.68*thickness)]
               +[point(d,-1) for d in (0.,.0015,.006,.02,.051,.129,.21,.239,.262,.29)])
    profiles=(
        (-.054,.012,.0006,.00012,.17,.20),(-.046,.0061,.0009,.00036,.18,.208),
        (-.038,.004,.0009,.00058,.181,.207),(-.031,.0001,.0011,.0008,.182,.207),
        (-.021,-.008,.0012,.0011,.181,.207),(-.011,-.0156,.0013,.0013,.181,.207),
        (-.004,-.0193,.00135,.00138,.184,.211),
        (-.0012,-.0205,.0013,.00137,.186,.213),
        (.00032,-.0204,.0012,.00124,.186,.213),
        (.0011,-.0198,.00094,.0011,.185,.212),
        (.00181,-.0187,.00058,.00067,.184,.211),
        (.002,-.0161,.00022,.00032,.181,.208))
    b.loft([end(*r) for r in profiles], 'paint',cap='cream')
    # Two small painted, countersunk, flush heads on this end alone.
    for d in (.145,.216):
        p=back+V((.00212,d-.016,-.0024))
        fastener(b,p,X,.0056,'set3' if d<.18 else 'cream',False)
    # Cut edge of the lower sheet at the back, ending under the fillet.
    # Carry the last patch of rubbed enamel around the folded corner.
    endface=lambda u,v,d:back+V((.002+d,u-.016,v+.000298))
    def turnup(t):
        u=.028+t*.198
        return u,-.208*u+.00424+.00027*sin(t*4.7)
    ribbon(b,endface,path(turnup,26),.0021,.00021,'grime')
    ribbon(b,endface,path(lambda t:(turnup(t)[0],turnup(t)[1]-.00144),26),
           .00101,.00025,'new')
    for j in range(8):
        u=shop.rng.uniform(.014,.084)
        v=shop.rng.uniform(-.11,.12)*u
        chip(b,endface,u,v,shop.rng.uniform(.004,.011),.0019,.132,
             .00032+j*.00005,'cast' if j in (1,2) else 'dull','gray')
    b.finish()


def latches(shop):
    """Bedded catches with a tongue, stop and captive cross-pin each."""
    b=Batch(shop,'Lower_catches')
    scars=Batch(shop,'Tool_marks',False)
    for i,(x,z) in enumerate(LATCHES):
        o=jet('Latch',i)
        bead,lever,rough,metal=LATCH_TRIM[i]
        seal=finish('Latch_bead_'+str(i),bead,.442,.22,.075,.105,114,o)
        # A flush gasket casts only a thin line of shade.
        transfer(seal,.75)
        o.data.materials[0]=seal
        tab=jet('Latch.tab',i)
        tab.data.materials[0]=finish('Tongue_'+str(i),lever,rough,metal,.118,.142,64,tab)
        fill(b,side,x,z,.276,.104,.040,.0035,'gray' if i!=1 else 'cream',.018)
        rim(b,side,x,z,.249,.079,.030,[(0,.002),(.003,.0056),(.005,.0065),(.009,.0042)],
            ['gray','light','cast'])
        fill(b,side,x,z,.233,.062,.021,.0044,'seam',.018)
        fill(b,side,x,z-.003,.158,.052,.021,.0049,'steel',.015)
        for j in SIDES:
            dx=.097*j
            fastener(b,side(x+dx,z,.005),norm(side,x+dx,z),.0086,'dull')
        start=side(x-.08,z,.019)
        end=side(x+.08,z,.019)
        axis=(end-start).normalized()
        turn(b,start,axis,[(7,-4.3),(14,-4),(16.4,-1.2),(16.8,7.2),(15.8,9.1)],
             ['cast','light','dull','steel'],18,'cast')
        turn(b,end,axis,[(15.9,-21.2),(16.9,-20),(17.4,-11),(16.6,-8),
                          (17.6,-7),(17.6,-1),(15,1.2)],
             ['seam','cast','nick','steel','cast','light'],18,'cast')
        # The bar rotates in a fork at one end. The other end is free.
        u=x-.072
        n=norm(side,u,z)
        for sg in SIDES:
            q=side(u,z+sg*.019,.0053)
            head=start+.008*axis+.0165*sg*n.cross(axis)
            beam(b,q,head,n,.020,.0049,'cast',.015,.004)
            d=sg*n.cross(axis).normalized()
            turn(b,head,d,[(6.4,-4.2),(6.9,.65),(6.4,1.5),(4.6,1.6),
                           (4.1,1.35),(3.7,1.64)],['cast','light','dull','seam','cast'],16,'steel')
        if i==1:
            # Touch-up on a replaced tab, with witness paint across the pin.
            ribbon(scars,side,[(x+.093,z+.002),(x+.103,z-.001),(x+.121,z-.002)],
                   [.0032,.0044,.0012],.00678,'faded')
        # Small mark left where a lever slipped off the tab. Uneven tails.
        if i<3:
            p=x+(.113 if i!=1 else -.102)
            sign=1 if i!=1 else -1
            ribbon(scars,side,path(lambda t:(p+sign*(.024+.013*i)*t,
                                              z-.065-.017*t-.008*t*t),12),
                   [.003*(1-j/13) for j in range(13)],.00081,'grime')
            ribbon(scars,side,[(p,-.067+z),(p+.014*sign,z-.073)],.0017,.001,'light')
    b.finish()
    scars.finish()


def placard_edges(shop):
    # A few tiny losses from the transfers. Hard breaks gather on the
    # older placard, above the heel of the palm, not across the words.
    b=Batch(shop,'Placard_edges',False)
    rng=shop.rng
    for j,count in enumerate(PLACARD_FLECKS):
        x=DOOR_X-.210+j*.420
        fn=lambda u,v,d:side(x+u,.537+v,d)
        for i in range(count):
            if i<3:
                u=rng.uniform(-.123,-.112)
                v=rng.uniform(-.055,-.041)
            elif j:
                u=rng.uniform(.088,.123)
                v=rng.uniform(.052,.057)
            else:
                u=rng.uniform(-.038,.115)
                v=rng.uniform(-.056,-.048)
            chip(b,fn,u,v,rng.uniform(.0018,.0101),rng.uniform(.0015,.0043),
                 rng.uniform(-.5,.46),.00569+rng.uniform(0,.00013),
                 'cream' if i%4==0 else 'faded','faded')
        # A hairline of duller paint just inside the long edge.
        ribbon(b,fn,[(-.123,-.055),(-.06,-.055),(.060,-.055),(.125,-.055)],
               [.0007,.0013,.002,.0006],.00549,'faded')
    b.finish()


def latch_wear(shop):
    b=Batch(shop,'Catch_wear',False)
    rng=shop.rng
    for i,(x,z) in enumerate(LATCHES):
        a,c=side(x-.08,z,.019),side(x+.08,z,.019)
        axis=(c-a).normalized()
        up=axis.cross(-Y).normalized()
        out=up.cross(axis).normalized()
        def handle(u,v,d):
            theta=v/.016
            return a.lerp(c,.5)+axis*u+(.016+d)*(out*cos(theta)+up*sin(theta))
        # Enamel has worn to bright metal along one side of the release.
        count=TAB_WEAR[i]
        for j in range(count):
            chip(b,handle,rng.uniform(-.056,.043),rng.uniform(.0008,.012),
                 rng.uniform(.002,.017),rng.uniform(.001,.003),
                 rng.uniform(-.4,.2),rng.uniform(.00024,.00047),
                 'nick' if j%4==0 else 'dull','light')
        if i in (0,3):
            # Surviving torque seal on two catches.
            ribbon(b,handle,[(.02,-.008),(.021,.004),(.021,.011)],.0037,.00068,'faded')
    b.finish()


def compressed_rubber(m):
    """Aged rubber between a pair of fabric binding strips. The shared bead
    has a round section. Use the falloff of its normals from the hull normal
    to follow the strip round all four corners. A flat bearing surface keeps
    the centre of the seal from taking a full cylindrical highlight."""
    nt=m.node_tree
    def new(kind,x,y):
        a=nt.nodes.new('ShaderNode'+kind)
        a.location=x,y
        return a
    # Centreline of the local near-circular section just below the axis.
    w,k,h=shared._hermite(shared._LOW,DOOR_X)
    co=new('TexCoord',-1940,-260).outputs['Object']
    cyl=new('VectorMath',-1720,-260)
    cyl.operation='MULTIPLY_ADD'
    cyl.inputs[1].default_value=(0,1,2*w/(h-k))
    cyl.inputs[2].default_value=(-.027,0,-w*(h+k)/(h-k))
    nt.links.new(co,cyl.inputs[0])
    tr=new('VectorTransform',-1500,-260)
    tr.vector_type='NORMAL'
    tr.convert_from='OBJECT'
    tr.convert_to='WORLD'
    nt.links.new(cyl.outputs[0],tr.inputs[0])
    skin=tr.outputs[0]
    rubber=new('NewGeometry',-1470,-590).outputs['Normal']
    dot=new('VectorMath',-1180,-310)
    dot.operation='DOT_PRODUCT'
    nt.links.new(skin,dot.inputs[0])
    nt.links.new(rubber,dot.inputs[1])
    ramp=new('ValToRGB',-913,-310)
    nt.links.new(dot.outputs['Value'],ramp.inputs[0])
    stops=((.06,'898473'),(.32,'AEA897'),(.46,'A79E89'),(.522,'625D54'),
           (.575,'48443D'),(.637,'BEB7AA'),(.711,'ACA591'),(.737,'333132'),
           (.827,'36363A'),(.92,'635F55'),(1.,'737066'))
    for i,(t,c) in enumerate(stops):
        el=ramp.color_ramp.elements[i] if i<2 else ramp.color_ramp.elements.new(t)
        el.position=t
        el.color=shared._linear('#'+c)
    p=bsdf(m)
    # Oxidation varies along the exposed top of the rubber. Keep it out
    # of the fine alloy return and the thin shadow rimming the coaming.
    variation=new('TexNoise',-1260,492)
    variation.inputs['Scale'].default_value=12.7
    variation.inputs['Detail'].default_value=4.4
    variation.inputs['Roughness'].default_value=.612
    nt.links.new(co,variation.inputs[0])
    level=new('MapRange',-1030,478)
    level.inputs[1].default_value=.271
    level.inputs[2].default_value=.672
    level.inputs[3].default_value=-.23
    level.inputs[4].default_value=.311
    nt.links.new(variation.outputs[0],level.inputs[0])
    mask=new('MapRange',-768,106)
    mask.inputs[1].default_value=.766
    mask.inputs[2].default_value=.962
    nt.links.new(dot.outputs['Value'],mask.inputs[0])
    value=new('Math',-520,232)
    value.operation='MULTIPLY_ADD'
    value.inputs[2].default_value=1.
    nt.links.new(mask.outputs[0],value.inputs[0])
    nt.links.new(level.outputs[0],value.inputs[1])
    tone=new('VectorMath',-307,-72)
    tone.operation='SCALE'
    nt.links.new(value.outputs[0],tone.inputs['Scale'])
    nt.links.new(ramp.outputs[0],tone.inputs[0])
    nt.links.new(tone.outputs[0],p.inputs['Base Color'])
    bearing=new('VectorMath',-740,-775)
    bearing.operation='SCALE'
    bearing.inputs['Scale'].default_value=.283
    nt.links.new(rubber,bearing.inputs[0])
    mix=new('VectorMath',-540,-600)
    mix.operation='ADD'
    nt.links.new(skin,mix.inputs[0])
    nt.links.new(bearing.outputs[0],mix.inputs[1])
    normal=new('VectorMath',-352,-600)
    normal.operation='NORMALIZE'
    nt.links.new(mix.outputs[0],normal.inputs[0])
    nt.links.new(normal.outputs[0],p.inputs['Normal'])


def door_seal(shop):
    seal=jet('Entry')
    private=finish('Door_compression','514E4B',.507,.056,.073,.141,57,seal)
    compressed_rubber(private)
    transfer(private,.905)
    seal.data.materials[0]=private
    lip=jet('Entry.lip')
    lip.data.materials[0]=finish('Inner_coaming','AAA9A2',.315,.643,.051,.1,95,lip)
    # Exposed paint edge stops just under the outer face of the shared seal.
    b=Batch(shop,'Door_rebate')
    rim(b,side,DOOR_X,DOOR_Z,1.008,1.858,.181,
        [(0,-.0006),(.002,.00064),(.004,.0011),(.006,.0024),(.008,.0029),(.014,.0048)],
        ['cream','gray','dull','gasket','rubber'],.021)
    b.finish()


def hinge_leaf(b,foot,pin,up):
    """Radiused forging. The arm steps out quickly enough to clear the
    compression strip. Width is measured along the hinge axis."""
    across=(pin-foot).normalized()
    forward=up.cross(across).normalized()
    if forward.y>0:
        up=-up
        forward=-forward
    rows=[]
    for t,width,h,offset in ((0,.019,.0031,0),(.037,.021,.0051,.0006),
        (.116,.022,.0081,.0014),(.174,.022,.0093,.0027),
        (.298,.020,.0109,.0053),(.437,.0187,.012,.0075),
        (.594,.0184,.0126,.0081),(.762,.019,.0132,.0064),
        (.855,.020,.0149,.0039),(.945,.021,.0162,.0012),(1,.021,.016,0)):
        p=foot.lerp(pin,t)+forward*offset
        rimpts=shared._perimeter(0.,0.,width,h,.355*h,3)
        rows.append([p+forward*u+up*v for v,u in rimpts])
    # up cross forward runs back toward foot.
    b.loft(rows,'cream',flip=True,cap='cream')


def hinges(shop):
    b=Batch(shop,'Door_knuckles')
    x=DOOR_X+.475
    for index,z in enumerate(HINGES):
        lo=side(x,z-.052,.035)
        hi=side(x,z+.052,.035)
        n=(hi-lo).normalized()
        # Three aft hinge knuckles. Recessed flanges with countersunk screws.
        for s in SIDES:
            u=x+s*.060
            rim(b,side,u,z,.070,.114,.013,
                [(0,-.0008),(.002,.0012),(.004,.0028),(.007,.0025)],
                ['seam','dull','cream'])
            fill(b,side,u,z,.059,.103,.007,.00276,'patch' if index==1 and s==1 else 'cream')
            for k in SIDES:
                fastener(b,side(u+s*.011,z+k*.031,.003),norm(side,u,z+k*.031),
                         .0062,'dull')
            for off in (0,.052):
                h=off-.026+s*.013
                seat=side(x+s*.060,z+h,.0016)
                hinge_leaf(b,seat,lo.lerp(hi,.5+h/.104),n)
        step=(hi-lo).length*250
        for j in range(4):
            start=lo+n*step*.001*j
            turn(b,start,n,[(11,.2),(12.8,1.1),(13,1.9),(13,step-1.7),
                            (12.8,step-.9),(11,step-.1)],
                 ['cast','dull','cream','light','cast'],24,'steel')
            if j:
                turn(b,start,n,[(11.1,-.69),(12.4,-.42),(12.4,.37),(11.1,.72)],
                     ['steel','zinc','cast'],20)
        turn(b,lo-n*.003,n,[(7,0),(8,1.3),(8,4)],'steel',12,'nick')
        turn(b,hi,n,[(8,-1),(9,.5),(9,1.8),(7.4,2.6)],['cast','dull','nick'],20,'cast')
    b.finish()


def release(shop):
    b=Batch(shop,'Release')
    x,z=DOOR_X-.050,DOOR_Z
    # Hand pocket and spun escutcheon under the common lever.
    fn=lambda u,v,d:side(x+.946*u+.324*v,z-.324*u+.946*v,d)
    rim(b,fn,.074,0,.332,.154,.073,[(0,-.001),(.002,.0014),(.005,.003),(.008,.004),
                             (.012,.002),(.015,.0016)],
        ['gray','dull','light','cast','steel'])
    fill(b,fn,.074,0,.306,.128,.060,.0019,'dull',.016)
    # Rolled lip of the hand pocket, relieved clear of the thumb grip.
    # Inner wall returns into the shadow. Dull rubbed metal on its lower land.
    rim(b,fn,.130,0,.169,.102,.045,
        [(0,.00178),(.002,.00284),(.004,.00344),(.006,.00335),
         (.008,.00261),(.011,.00216),(.013,.00210)],
        ['cast','light','dull','steel','jap','gasket'],.013)
    fill(b,fn,.130,0,.144,.077,.0325,.00215,'rubber',.013)
    ribbon(b,fn,path(lambda t:(.169+.0341*cos(.29+1.07*t),-.006-.0339*sin(.29+1.07*t)),17),
           [.00017+.0012*sin(j*pi/17) for j in range(18)],.00249,'cast')
    for v in (-.057,.057):
        for u in (.046,.145):
            fastener(b,fn(u,v,.0021),norm(fn,u,v),.00365,'dull')
    turn(b,side(x,z,0),-Y,[(58,5),(58,30),(57,32),(54,33),(47,33),
                           (45,32),(44,31.5),(42,31.6)],
         ['steel','dull','nick','cast','steel','gap','light'],36)
    # Short raised land at the root of the rotating handle.
    turn(b,side(x,z,0),-Y,[(25,30),(25,32),(24,32.6),(22,33.1),(21,34.7),
                           (20,40.3),(18.8,42),(17.2,42.4),(11.9,42.4),
                           (11.3,41.7),(10,41.3),(9.3,42)],
         ['steel','light','cast','steel','dull','light','nick','dull',
          'cast','steel','dull'],32,'cast')
    for a in (1.08,2.42,3.68,4.95):
        fastener(b,side(x,z,.0315)+.034*(cos(a)*X+sin(a)*Z),-Y,.005,'light')
    ribbon(b,fn,path(lambda t:(.237+.095*t,-.018-.022*t+.014*t*t),24),
           [.0036*(1-i/27) for i in range(25)],.0006,'grime')
    b.finish()


def thumbrest(shop):
    b=Batch(shop,'Lever_cap')
    o=jet('Entry.handle')
    o.data.materials[0]=finish('Forging','B4B1AB',.312,.661,.19,.104,142,o)
    a=side(11.453,.234,.024)
    c=side(11.586,.190,.024)
    axis=(c-a).normalized()
    n=axis.cross(Z).normalized()
    w=n.cross(axis)
    turn(b,c,axis,[(16.3,-42),(17.9,-40),(18.1,-37),(17.5,-34),
                   (18.7,-33),(19.3,-28),(19.9,-14),(20.3,-6),(20,0),
                   (19,2),(17,3.4),(14,3.82),(12,4),(11,3.4)],
         ['cast','nick','light','steel','dull','light','dull','cast',
          'light','nick','dull','light','steel'],28,'cast')
    # Flattened thumb pad on the top. Compressed lands, bright on the right.
    for i in range(4):
        p=c-axis*(.008+.005*i)+n*.0189
        beam(b,p-w*.011,p+w*.011, n,.0027,.0026,'nick' if i==1 else 'dull')
    # Painted release index on the hub. The centre bar belongs to JET.
    u=side(11.45,.234,.032)
    beam(b,u-X*.026,u-X*.048,-Y,.006,.003,'red')
    b.finish()


def threshold(shop):
    b=Batch(shop,'Threshold')
    z=DOOR_Z-.9
    rim(b,side,DOOR_X,z+.064,.666,.069,.011,[(0,0),(.003,.0022),(.005,.0035)],
        ['seam','light'])
    fill(b,side,DOOR_X,z+.064,.657,.060,.007,.0032,'dull')
    for i in range(SILL_HEADS):
        u=DOOR_X-.294+.588*i/(SILL_HEADS-1)
        fastener(b,side(u,z+.064,.0033),norm(side,u,z+.064),.0054,'cast')
    fn=lambda x,v,d:side(x,z+v,d)
    fill(b,fn,DOOR_X-.245,.122,.162,.057,.010,.00068,'new')
    b.finish()


def title(shop):
    # The same painted strokes, without a separate specular outline.
    o=jet('Concorde')
    m=finish('Letter_lacquer',shared.INK,.303,.034,.308,.087,24,o)
    o.data.materials[0]=m
    # At S1 scale white pinholes show where two pen strokes almost join.
    # Two tiny fills behind the shared ink, in _cheek_title's coordinates.
    # Preserve the outer contours of the serifs and the no-shadow setting.
    shop.mat['ink']=m
    b=Batch(shop,'Ink_joins',False)
    for points in (((1.839,.549),(1.885,.549),(1.965,.637),(1.869,.630)),
                   ((4.985,.019),(5.024,.019),(5.109,.086),(5.063,.086))):
        b.poly([side(8.102+(x+.238*y)*2.8/6.085,.455+.226*y,.00168)
                for x,y in points],'ink')
    b.finish()


def set_marks(shop):
    """Paint over the bucked ends, with just the swage visible in raking
    light. Model the film in the hollow, including the side of the seat.
    These heads are *under* the finish. Reserve slots for the covers."""
    rng=shop.rng
    shop.mat.update(
        land=finish('Drawn_land','E6E6DE',.301,.039,.317,.052,21),
        new=finish('Overspray','EDEEEB',.246,.047,.34,.042,19),
        set1=finish('White_plug','DEDFD8',.342,.03,.23,.062,31),
        set2=finish('Dry_plug','D6D4CA',.378,.043,.19,.069,37),
        set3=finish('Filled_edge','BCB7A9',.407,.09,.125,.073,58),
        hair=finish('Enamel_joint','ABA99F',.461,.06,.08,.07,49))
    b=Batch(shop,'Countersinks',False)
    angles=[(cos(tau*j/9),sin(tau*j/9)) for j in range(9)]
    def pitch(fn,p,q,count,scale=1.,fresh=False):
        # A gentle irregularity of the shop pitch, no wandering rivet lines.
        for i in range(count):
            t=(i+.5+rng.uniform(-.05,.05))/count
            x=p[0]*(1-t)+q[0]*t+rng.uniform(-.00055,.00055)
            z=p[1]*(1-t)+q[1]*t+rng.uniform(-.00048,.00048)
            c=fn(x,z,.00080)
            u,v,n=axes(norm(fn,x,z))
            radius=scale*rng.uniform(.00245,.00324)
            ring=[(a*u+d*v)*radius for a,d in angles]
            depth=rng.uniform(.000157,.000361)*scale
            seat=rng.random()
            edge='set1' if seat<.56 else 'set2' if seat<.91 else 'set3'
            head='cream' if seat>.82 else 'set1' if seat>.42 else 'land'
            # An annular recess plus centre, no raised hemisphere.
            rows=[[c+f*e+n*(depth*h) for e in ring] for f,h in
                  ((1.91,0),(1.47,-.12),(1.,-.95),(.787,-.58))]
            b.loft(rows,['new' if fresh else 'land',edge,edge])
            b.face(tuple(range(len(b.v)-9,len(b.v))),head)
    # Short paired runs at pressure bulkheads and the door jamb. Break
    # around the removable pieces. The rows disappear beneath the ink.
    for x,z0,z1,count,size in (
        (7.983,-1.16,-.53,23,1.11),(7.986,-.257,.257,15,.94),
        (8.056,-1.15,-.44,25,1.),(8.055,-.438,.91,44,1.05),
        (9.524,-.754,.028,25,.89),(10.927,-1.11,.885,65,.94),
        (11.081,-.497,.916,47,1.),(11.917,-.315,.112,14,.88),
        (11.918,.316,.699,13,.88)):
        pitch(side,(x,z0),(x+.002,z1),count,size)
    for p,q,k,sc,f in (
        ((8.1,.499),(10.899,.513),95,1.,False),
        ((8.1,.558),(10.898,.572),95,.98,False),
        ((8.102,.809),(10.888,.84),83,.93,False),
        ((6.315,.066),(7.94,.109),51,1.,True),
        ((5.722,-.612),(7.949,-.573),62,.98,False),
        ((8.092,-.573),(10.899,-.594),82,1.,False),
        ((8.299,-1.026),(9.378,-1.05),31,.92,False),
        ((9.752,-1.056),(11.037,-1.067),39,1.,False),
        ((11.242,-.712),(11.805,-.712),18,1.09,True)):
        pitch(side,p,q,k,sc,f)
    # Forebody doublers, on the rotated surface rather than the main tube.
    for x,a,h,k in ((2.242,1.184,.367,7),(2.243,1.918,.736,14),
                    (4.983,1.179,1.491,41),(5.397,1.215,1.281,37)):
        pitch(polar(x,a),(0,0),(0,-h*(.48 if x<3 else .83)),k,1.09)
    moving=lambda x,v,d:base.skin(x,v,d)
    pitch(moving,(2.68,-1.144),(5.233,-1.199),74,.96)
    pitch(moving,(2.318,-2.655),(5.288,-2.773),80,1.)
    pitch(side,(9.042,.312),(10.91,.323),61,.937)
    b.finish()
    # Long scarf joints have one darker hairline and a pale cut edge.
    # Keep the leading end of the shoulder plain around the glazing.
    e=Batch(shop,'Skin_joins',False)
    def lap(fn,p,q,w,shade='hair',land='land',offset=.00058):
        a,c=V(p),V(q)
        dx,dz=(c-a).normalized()
        count=ceil((c-a).length/.021)
        pts=[a.lerp(c,j/count) for j in range(count+1)]
        kink=[rng.uniform(-.00022,.00022) for u in pts]
        section=[(-2.,-.00023),(-.76,0.),(-.5,.00009),(.47,.00008),
                 (.62,.00031),(1.5,.00035),(3.8,.00018),(6.,-.00023)]
        rows=[[fn(x-dz*(u*w+k),z+dx*(u*w+k),offset+h)
               for (x,z),k in zip(pts,kink)] for u,h in section]
        e.loft(rows,['land','set1',shade,'set3','cream',land,land],False)
    lap(side,(8.021,.53),(10.967,.544),.00163,'set2','land')
    # A short return can be seen just under the final six letters in
    # the port close-up. The vertical lands inside the counter of the n.
    lap(side,(9.01,.338),(9.019,.533),.00114,'set1')
    lap(side,(9.01,.338),(10.967,.349),.00148,'set3')
    lap(side,(6.287,.101),(8.017,.146),.00205,'set3','new')
    lap(side,(6.287,.101),(6.076,-.335),.00189,'set3','new')
    lap(side,(5.524,-.648),(8.018,-.607),.00177,'set3')
    lap(side,(8.023,-.607),(10.969,-.628),.0019)
    lap(side,(9.489,-.618),(9.476,-.889),.00164,'set3')
    lap(moving,(2.184,-2.593),(5.453,-2.732),.00205,'set3')
    lap(moving,(5.025,-1.171),(5.016,-2.722),.00197,'set3')
    e.finish()


def ink_wear(shop):
    """Old sign paint. Register the lacquer into the same horizontal
    scarf as the shoulder. Corner losses restricted to the outside edge
    of the strokes, keeping the hairlines of the name continuous."""
    m=shop.mat['ink']
    tree=m.node_tree
    def node(kind,x,y,op=None):
        a=tree.nodes.new('ShaderNode'+kind)
        a.location=x,y
        if op: a.operation=op
        return a
    p=bsdf(m)
    # Absolute apron coordinates using the skin as a measuring frame, also
    # for the two small fills in the n and d which have their own origin.
    ref=node('TexCoord',-1820,-583)
    ref.object=jet('Concorde')
    xy=node('VectorMath',-1518,-598,'DOT_PRODUCT')
    slope=.014/(10.967-8.021)
    xy.inputs[1].default_value=(-slope,0.,1.)
    tree.links.new(ref.outputs['Object'],xy.inputs[0])
    c=node('Math',-1292,-618,'SUBTRACT')
    tree.links.new(xy.outputs['Value'],c.inputs[0])
    c.inputs[1].default_value=.53-8.021*slope
    dist=node('Math',-1094,-611,'ABSOLUTE')
    tree.links.new(c.outputs[0],dist.inputs[0])
    soft=node('MapRange',-867,-596)
    soft.interpolation_type='SMOOTHSTEP'
    tree.links.new(dist.outputs[0],soft.inputs[0])
    soft.inputs[1].default_value=.00082
    soft.inputs[2].default_value=.0039
    bump=node('Bump',-273,-517)
    bump.inputs['Distance'].default_value=.00024
    bump.inputs['Strength'].default_value=.82
    tree.links.new(soft.outputs[0],bump.inputs['Height'])
    for inp in ('Normal','Coat Normal'):
        tree.links.new(bump.outputs[0],p.inputs[inp])
    wash=node('TexNoise',-1219,-144)
    wash.inputs['Scale'].default_value=14.3
    wash.inputs['Detail'].default_value=3.4
    tree.links.new(ref.outputs['Object'],wash.inputs[0])
    tone=node('MixRGB',-898,-147)
    tone.inputs[1].default_value=shared._linear('#101720')
    tone.inputs[2].default_value=shared._linear('#383C41')
    tree.links.new(wash.outputs[0],tone.inputs[0])
    dark=node('MixRGB',-534,-188)
    dark.inputs[1].default_value=shared._linear('#191A1D')
    tree.links.new(soft.outputs[0],dark.inputs[0])
    tree.links.new(tone.outputs[0],dark.inputs[2])
    tree.links.new(dark.outputs[0],p.inputs['Base Color'])
    b=Batch(shop,'Letter_losses',False)
    # Points evaluated on the bowls from shared._cheek_title.
    for j,(x,y,w,h,t) in enumerate((
        (.47,.49,.465,.50,2.73),(.47,.49,.465,.50,3.24),
        (1.28,.326,.333,.337,3.56),(2.824,.323,.331,.336,2.51),
        (3.54,.326,.333,.337,.31),(3.54,.326,.333,.337,.345),
        (4.872,.326,.307,.337,3.34),(5.63,.326,.322,.337,2.96),
        (5.63,.326,.322,.337,3.51))):
        top=y+h*sin(t)
        u=8.102+(x+w*cos(t)+.238*top)*2.8/6.085
        z=.455+.226*top
        angle=math.atan2(.226*h*cos(t),(.238*h*cos(t)-w*sin(t))*2.8/6.085)
        chip(b,side,u,z,(.0031,.0048,.0022)[j%3],.00163,angle,.00248,
             'cream' if j in (1,4,7) else 'gray','seam')
    b.finish()


def drain_plates(shop):
    """Two little relief cuts below the side-light seals. Water carries
    packing compound out of the lower corners and along the flange."""
    b=Batch(shop,'Scuppers')
    silt=Patina(shop,'Sill_dust')
    rng=shop.rng
    for j,tag in enumerate(('SlidingLight','AftLight')):
        fn=lambda u,v,d:pane(tag,-1,u,v,d)
        u=(.849,.091)[j]
        p=fn(u,1.133,.00071)
        a=fn(u+.003,1.133,.00071)-p
        a.normalize()
        n=-norm(fn,u,1.133)
        c=n.cross(a).normalized()
        plane=lambda x,y,d:p+a*x+c*y+n*d
        rim(b,plane,0.,0.,.050,.019,.009,
            [(0.,-.0006),(.001,.0018),(.002,.0025),(.003,.0023),
             (.005,.0028),(.0065,.00121)],
            ['set2','cream','gray','dull','steel'],.006)
        fill(b,plane,0.,0.,.038,.0069,.0032,.00102,'gasket',.005)
        beam(b,plane(-.018,.003,.0023),plane(.019,.003,.0023),n,.0023,.0017,'nick')
        for k in range(3):
            x=(k-1)*.011
            points=path(lambda t:(x+.014*t*t+.00081*sin(t*18.),-.003-.051*t),19)
            silt.trace(plane,points,.016,.00055,.425-.048*k,'oxide',.84)
        # Darkened mastic tapering into the clean white strip. Offset
        # the second pocket inboard of the corner that's often wiped.
        end=.834 if j==0 else .119
        for i in range(4):
            l=rng.uniform(.106,.242)
            z=1.055+i*.0117
            pts=path(lambda t:(end+(1 if j else -1)*l*t,z+.006*sin(t*4.15+i)),21)
            silt.trace(fn,pts,.034,.00215+.00008*i,.43-.062*i,'dirt',.65)
        for i in range(7):
            x=u+(.032 if not j else -.027)+rng.uniform(-.042,.054)
            y=1.146+rng.uniform(.0,.025)
            l=rng.uniform(.024,.152)
            pts=path(lambda t:(x+t*l,y+.074*t+.046*t*t+.002*cos(12*t)),17)
            silt.trace(fn,pts,.023,.00091+.00004*i,.305,'oxide' if i%3 else 'dirt',.65)
        # A few grains gathered between the glass and the edge of the metal bus.
        for i in range(15):
            x=rng.uniform(.132,.76) if i>5 else rng.uniform(.61,.75)
            y=rng.uniform(.885,.922)
            length=rng.uniform(.009,.092)
            ps=path(lambda t:(x+length*t,y+.017*t+.003*cos(t*2.8)),11)
            silt.trace(fn,ps,rng.uniform(.004,.017),.00762+i*.000012,
                       rng.uniform(.05,.18),'salt',.36)
    # Outboard turn of a hand wipe on the sliding light. A short broken
    # tide mark left by the hem, softening towards the upper edge. The
    # blade sweep itself stays on the front glass behind the wiper.
    fn=lambda u,v,d:pane('SlidingLight',-1,u,v,d)
    def hem(t):
        return (.352+.307*sin(t*1.986)+.0017*sin(14*t),.864-.542*t-.089*t*t)
    edge=path(hem,55)
    silt.trace(fn,edge,lambda t:.013+.029*t,.00738,.122,'salt',.66)
    silt.trace(fn,[(u+.0034,v) for u,v in edge[4:34]],.0061,.00748,.275,'salt',.24)
    silt.trace(fn,[(u+.0021,v) for u,v in edge[37:49]],.0048,.00746,.177,'salt',.62)
    silt.trace(fn,[(u-.018,v+.0018) for u,v in edge[9:28]],.0094,.00755,.106,'salt',.48)
    b.finish()
    silt.finish()


def linkages(shop):
    # Small exposed rod ends and a necked pin on the visible bridge.
    b=Batch(shop,'Screen_clevis')
    fn=lambda u,v,d:pane('Windscreen',-1,u,v,d)
    def blade(t,d):
        return fn(.08+t*.815,.889-.18*t+.025*sin(t*pi),d)
    for t,level in ((.234,.031),(.499,.047),(.765,.031)):
        n=-norm(fn,.08+t*.815,.889-.18*t+.025*sin(t*pi))
        along=(blade(t+.01,level)-blade(t-.01,level)).normalized()
        out=n.cross(along).normalized()
        if out.y>0:
            out=-out
        m=blade(t,level)
        a=.017 if t==.499 else .011
        turn(b,m+out*a,out,[(6.4,-.7),(6.7,1.4),(6.2,2.1),(4.5,2.3),(4.2,3.8),(3.6,4.3)],
             ['cast','dull','nick','zinc','steel'],18,'dull')
        for k in (-1,1):
            p=m+out*(a-.0017)
            beam(b,p+along*(k*.004),p+along*(k*.020)-n*.007,n,.0039,.0084,'steel',.0031,.0065)
        beam(b,m+n*.007-along*.012,m+n*.007+along*.012,n,.019,.0032,'jap')
    # The arm has a pressed ridge, broken at the keeper where it is lifted
    # to wash the glass. Polished through on the heel of the catch.
    heel=fn(.048,.85,.062)
    wrist=blade(.50,.049)
    n=-norm(fn,.232,.864)
    u=(wrist-heel).normalized()
    v=n.cross(u).normalized()
    for t,w,h in ((.167,.024,.008),(.646,.020,.0069),(.808,.017,.0059)):
        m=heel.lerp(wrist,t)+n*h
        beam(b,m-u*.004,m+u*.004,n,w,.003,'cast' if t<.2 else 'jap')
        beam(b,m-u*.001+n*.0016,m+u*.002+n*.0016,n,w*.87,.0012,'dull')
    for s in (-1,1):
        beam(b,heel+n*.0083+s*v*.009,wrist+n*.005+s*v*.004,
             n,.0021,.002,'steel',.0015,.0017)
    b.finish()


def pockets(shop):
    """The same nominal fitting, after four different lives. One clean
    knurled repair collar, a newer push plate, one smooth and one peened
    grip. The latch rods, door and handle are still the common parts."""
    b=Batch(shop,'Levers')
    m=Batch(shop,'Release_index',False)
    sc=Patina(shop,'Service_smears')
    rng=shop.rng
    shop.mat.update(
        broach=finish('Machined_edge','D8DACF',.225,.73,.15,.102,55),
        rag=finish('Old_dope','BE9683',.481,.13,.02,.107,34),
        newbar=finish('Cad_plated','C2BFAE',.346,.58,.128,.089,76),
        spring=finish('Oiled_wire','6F635D',.349,.533,.22,.127,92),
        under=finish('Undercoat','989283',.465,.072,.088,.121,31))
    for i,(x,z) in enumerate(LATCHES):
        mid=side(x,z,.019)
        unit=(side(x+.08,z,.019)-side(x-.08,z,.019)).normalized()
        out=unit.cross(Z).normalized()
        across=unit.cross(out).normalized()
        def rod(s,ang,d):
            return mid+unit*s+(out*cos(ang)+across*sin(ang))*(.016+d)
        if i in (0,3):
            # Narrow knurled sleeve, polished at one end. The worn one
            # nearest the door has very little left of its alignment dot.
            a,c=((.012,.054),(-.035,.022))[i==3]
            mat='newbar' if i==0 else 'steel'
            f=(c-a)*1000
            turn(b,mid+unit*a,unit,[(15.5,-1.5),(17.2,.34),(17.65,1.6),
                  (17.7,f-1.8),(17.1,f-.6),(15.7,f+.45)],
                 ['cast','broach',mat,'cast','steel'],28)
            for j in range(6):
                t=a+.0026+(c-a-.005)*j/5
                turn(b,mid+t*unit,unit,[(17.55,-1.5),(18.17,-.44),(18.15,.74),(17.6,1.28)],
                     [mat,'light' if i==0 else 'cast','spring'],24)
            if i==3:
                chip(m,rod,-.016,.15,.018,.49,.0,.00244,'faded','rag')
        if i==1:
            # Older instrument silver beneath a newly installed thumb
            # paddle. The upper surface catches the grazing source.
            for j in (-1,1):
                a=mid+unit*(.021+j*.023)
                turn(b,a,unit,[(15.9,-4),(17.1,-3.2),(17.6,2.7),(15.9,4.2)],
                     ['dull','newbar','light'],22)
            pts=[]
            for dx,k,r in ((-.042,.52,.010),(-.04,.89,.011),(-.038,1.,.011),
                           (.038,1.,.011),(.040,.88,.011),(.042,.54,.011)):
                pts.append([mid+unit*(.012+dx)+out*(r+d*k)+across*u*k
                            for u,d in shared._perimeter(0.,0.,.037,.016,.005,4)])
            b.loft(pts,['cast','broach','newbar','light','dull'],cap='dull',flip=True)
            for j in range(3):
                y=(j-1)*.0078
                beam(b,mid-.013*unit+out*.019+y*across,mid+.037*unit+out*.019+y*across,
                     out,.0024,.0019,'broach')
        if i==2:
            # Plain handle. A split retaining pin is visible on one side.
            for sign in (-1,1):
                pos=mid+unit*.066+out*.013
                beam(b,pos,mid+unit*.075+across*sign*.009+out*.014,
                     out,.0039,.0029,'zinc')
        if i in (1,3):
            # Inspection lacquer bridges the head and the pressing. The
            # witness lines have broken where the fork was last turned.
            u=x+(.106 if i==1 else -.098)
            for a,c in ((-.029,-.012),(-.008,.001)):
                ribbon(m,side,[(u,z+a),(u+.006,z+c)],.0057,.0081,
                       'faded' if i==1 else 'rag')
        # Finger polish and a little dust inside the return. Avoid painting
        # the whole area as a single uniformly coloured rectangular patch.
        for j in range(3):
            u=rng.uniform(-.07,.03)
            p=path(lambda t:(x+u+.06*t,z+.046+.004*sin(t*4)),17)
            sc.trace(side,p,.015,.0051+j*.00011,.38,'oxide' if i==0 else 'dirt')
        for j in range((2,4,1,5)[i]):
            py=rng.uniform(-.027,.032)
            theta=rng.uniform(-.27,.36)
            p=path(lambda t:(x+.132+.083*t,z+py+theta*.044*t+.022*t*t),22)
            sc.trace(side,p,.024,.00054+j*.00006,rng.uniform(.141,.227),
                     'buff' if j%2 else 'dirt',.63)
        # Tiny slips widen into the paint and flatten as the tool skips.
        if i<3:
            h=-1 if i==1 else 1
            q=x+h*(.106+.004*i)
            curve=path(lambda t:(q+h*(.041+.016*i)*t,z-.061-.025*t-.003*t*t),15)
            sc.trace(side,curve,.011,.0009,.42,'dirt',.41)
            ribbon(m,side,curve,[.0037*(1-j/16) for j in range(16)],.00096,'under')
            chip(m,side,q+h*.018,z-.070,.0117,.003,-h*.38,.00104,'light','gray')
    b.finish()
    m.finish()
    sc.finish()


def ground_traces(shop):
    """Rain held by rubber and tiny aftward trails of oxidised alloy.
    Larger, soft dry marks remain only at the points of contact."""
    b=Patina(shop,'Dry_tracks')
    flecks=Batch(shop,'Pitting',False)
    rng=shop.rng
    def tail(fn,x,z,length,w,dz,strength,off=.00069):
        curl=rng.uniform(-.01,.012)
        pts=path(lambda t:(x+length*t,z+dz*t+curl*t*t+.0013*sin(t*7)),26)
        b.trace(fn,pts,lambda t:w*(1.-.42*t),off,strength,
                'oxide' if rng.random()<.57 else 'dirt',.72,.27)
        if w>.026:
            b.trace(fn,[(u,v+.23*w) for u,v in pts[1:20]],.011,off+.00005,strength*.59,
                    'buff' if rng.random()<.29 else 'dirt',.46)
    # Flow lines sweeping into the boundary layer. Very faint with a
    # few narrow traces of darker dust caught in the lips.
    for j,(x,z) in enumerate(LATCHES):
        for k in range((3,2,4,3)[j]):
            u,v=((.102,-.062),(.133,-.024),(.096,.056),(.037,-.064))[k]
            tail(side,x+u,z+v,rng.uniform(.14,.46),rng.uniform(.018,.051),
                 rng.uniform(-.042,.023),rng.uniform(.175,.292),.00064+k*.000061)
    for x,z,w,l,dz in ((6.399,-.887,.035,.278,-.033),(6.405,-.831,.021,.143,-.021),
                     (7.855,-.364,.016,.192,-.039),(7.864,-.354,.061,.248,-.043),
                     (11.626,-.643,.049,.263,-.029),(11.767,-.666,.023,.269,-.037),
                     (11.966,-.557,.053,.229,-.051),(11.968,-.522,.023,.172,-.033),
                     (11.765,.114,.035,.137,-.031)):
        tail(side,x,z,l,w,dz,.258)
    for i,a in enumerate((1.163,1.211,1.946,1.997,2.21)):
        fn=polar(5.532,a)
        tail(fn,.024,0.,(.304,.113,.239,.202,.37)[i],
             rng.uniform(.022,.045),rng.uniform(-.037,.007),.281)
    # Seal dirt, interrupted where the latch side of the door is
    # regularly wiped. No even outline round the top.
    for j,sg in enumerate(SIDES):
        x=DOOR_X+sg*.496
        for k,(a,c) in enumerate(((-.51,-.2),(-.29,.08),(.253,.54),(.61,.93))):
            x0=x+sg*rng.uniform(.0,.006)
            pts=path(lambda t:(x0+.0018*sin(t*22),a+(c-a)*t),31)
            b.trace(side,pts,rng.uniform(.046,.090),.00082+.00007*k,
                    (.376,.23,.283,.202)[k],'dirt' if k%2==1 else 'oxide',.48)
        for i in range(3):
            q=.159+.019*i
            xc=DOOR_X+sg*.323
            zc=DOOR_Z-.748
            p=path(lambda t:(xc+sg*q*cos(t*1.657),zc-q*sin(t*1.657)),25)
            b.trace(side,p,.041,.00073+.00006*i,.376-i*.078,'dirt',.19)
        for i in range(6):
            u=DOOR_X+sg*rng.uniform(.23,.432)
            drop=rng.uniform(.029,.121)
            p=path(lambda t:(u+.004*t+.008*t*t,-.677-drop*t),19)
            b.trace(side,p,rng.uniform(.014,.038),.00083+.000054*i,.268,'oxide',.89)
    for u,length in ((-.318,.357),(-.056,.27),(.187,.147)):
        pts=path(lambda t:(DOOR_X+u+t*length,-.691+.005*t+.002*sin(t*9)),26)
        b.trace(side,pts,.069,.00066,.264,'oxide',.24)
    # Pale polish in the arc of the palm, and old grey wipe at its stop.
    for a,r,op,w in ((-.43,.276,.275,.067),(-.08,.242,.271,.06),
                     (.25,.254,.197,.037),(.93,.235,.19,.026)):
        x,z=DOOR_X-.052,DOOR_Z
        p=path(lambda t:(x+r*cos(a+.824*t),z-r*.82*sin(a+.824*t)),28)
        b.trace(side,p,w,.00078+.00012*a,op,'dirt' if a>.0 else 'buff',.52)
    for i in range(8):
        x=DOOR_X+rng.uniform(.025,.145)
        z=DOOR_Z-.12-rng.uniform(.003,.027)
        chip(flecks,side,x,z,rng.uniform(.001,.0062),rng.uniform(.0014,.0035),
             rng.uniform(-.57,-.1),.00083,'under','set2')
    b.finish()
    flecks.finish()


def sill_edge(shop):
    # Heel stop folded up at the exposed edge. Two lengths of
    # mirror-bright aluminium, the rest still under the old finish.
    b=Batch(shop,'Threshold_turn')
    chipper=Batch(shop,'Retouch_losses',False)
    rng=shop.rng
    x,z=DOOR_X,DOOR_Z-.90
    def sole(u,v,d):
        return side(x+u,z+v,d)
    for i,(a,c) in enumerate(((-.319,-.229),(-.229,-.116),(-.116,-.056),
                               (-.056,.193),(.193,.217),(.217,.312))):
        pts=path(lambda t:a+(c-a)*t,12)
        profile=((.031,.0021),(.0319,.0044),(.034,.0054),(.036,.0057),
                 (.038,.0049),(.04,.0034),(.041,.0029))
        b.loft([[sole(u,v,d) for u in pts] for v,d in profile],
               ['cast','dull','broach' if i in (1,4) else 'dull','steel','cast','light'],False)
    for i in range(3):
        u=(-.212,-.009,.129)[i]
        a=rng.uniform(.058,.087)
        points=path(lambda t:(u+.064*t,a+.00165*sin(t*8)),17)
        ribbon(chipper,sole,points,[.0028*sin(t*pi/17) for t in range(18)],.00402,
               'light' if i==0 else 'nick')
    # Faint overspray around the masked-off repair on the forward end.
    for i in range(24):
        u=rng.uniform(-.323,-.18)
        h=.156+rng.uniform(-.013,.005)+.014*u
        chip(chipper,sole,u,h,rng.uniform(.0012,.0082),rng.uniform(.0016,.0054),
             rng.uniform(-.29,.18),.00122,'new','set1')
    b.finish()
    chipper.finish()


def lower_lip(shop):
    """Reconstruction from the 1973 group shot under the nose. The
    stepped bottom edge of the fairing ends below the round inspection
    plug. Two pairs of narrow openings turn away under the belly."""
    b=Batch(shop,'Keel_return')
    marks=Patina(shop,'Keel_wipe')
    h=lambda x:2.35-.02*(x-5.54)
    fn=lambda x,v,d:base.skin(x,-h(x)+v,d,nose=False)
    # Flange, shadow and the upturned edge of the removable plate.
    pts=[5.522+1.095*i/61 for i in range(62)]
    profile=((-0.041,-.00049),(-.035,.00086),(-.029,.0015),(-.018,.0021),
             (-.009,.00252),(-.005,.00203),(-.0019,.00069),(.0019,.00061),
             (.005,.0018),(.009,.0024),(.014,.0021),(.026,.0006),(.032,-.00039))
    widths=[.10+.90*min(1.,(x-pts[0])/.084,(pts[-1]-x)/.104) for x in pts]
    b.loft([[fn(x,v*w,d*w) for x,w in zip(pts,widths)] for v,d in profile],
        ['land','cream','new','paint','gray','cast','seam','gray','dull','cream','land','land'],
        False)
    for x in (5.595,5.674,5.812,5.931,6.048,6.169,6.288,6.401,6.536):
        p=fn(x,-.018,.00213)
        fastener(b,p,norm(fn,x,-.018),.0057,
                 'light' if x==6.401 else 'cream',False)
    aft=lambda t:(6.617+.037*sin(t*pi*.5),-.056*(1-cos(t*pi*.5)))
    aft_pts=path(aft,10)+[(6.654,-v) for v in (.079,.098,.119,.141,.16,.192,.209,.222)]
    aft_pts+=path(lambda t:(6.654-.142*t*t*(3.-2.*t),-.222-.173*t),27)[1:]
    aft_pts+=path(lambda t:(6.512+.006*t,-.395-.418*t),24)[1:]
    ribbon(b,fn,aft_pts,[.00397-.0018*min(1.,i/42) for i in range(len(aft_pts))],.00071,'seam')
    marks.trace(fn,path(lambda t:(5.617+.91*t,.016+.003*sin(13*t)),43),
                .043,.0028,.252,'oxide',.13)
    # Flush metal returns. Side-by-side slots as seen from the apron,
    # the second pair more foreshortened on the wider keel. The upper
    # end of the first pair clears the plate and the #4 probe stay.
    for j,(x,t,L,r) in enumerate(((6.631,2.799,.254,1.015),(9.616,2.67,.33,1.317))):
        at=lambda u,v,d:base.skin(x+u+v*.023,-t+v/r,d,nose=False)
        for i in SIDES:
            q=i*.054
            rim(b,at,q,0.,.042,L,.019,[(0.,-.0006),(.003,.0012),(.005,.0021),
                (.008,.0022),(.011,.0016),(.013,.0011),(.014,.00107)],
                ['land','set1','gray','dull','cast','gasket'],.014)
            fill(b,at,q,0.,.016,L-.027,.005,.00116,'seam' if i==1 and j else 'gasket',.012)
            ribbon(b,at,path(lambda t:(q-.004,-L*.5+.027+t*(L-.054)),18),.0055,.00129,'rubber')
            for s in SIDES:
                p=at(q,s*(.5*L+.012),.00048)
                fastener(b,p,norm(at,q,s*(.5*L+.012)),.00496,'gray',False)
            for k in range(3):
                v=(k-1)*.055
                pts=path(lambda u:(q+.019+.174*u,v-.024*u*u),16)
                marks.trace(at,pts,.045,.00071+k*.00013,.213,'dirt',.79)
    b.finish()
    marks.finish()


def nose_seals(shop):
    """The droop has a resilient packing and a fixed rubbing strip.
    Keep the existing rings. Reduce the hard shadow from the raised
    template edges where these are really nearly flush with the paint."""
    for i,(colour,rough,metal,occlusion) in enumerate((
            ('44403B',.484,.097,.431),('AAA79C',.419,.149,.643),
            ('8D877F',.375,.46,.583),('ABA99E',.403,.077,.722),
            ('9B998F',.443,.089,.684),('ABA79D',.392,.083,.671))):
        ob=jet('Frame',i)
        private=finish('Joint_'+str(i),colour,rough,metal,.097,.146,24.+i,ob)
        transfer(private,occlusion)
        ob.data.materials[0]=private
    b=Batch(shop,'Bearing_lands')
    stains=Patina(shop,'Slide_wear')
    c=Batch(shop,'Latch_scratches',False)
    # Four unequal lengths of retaining strip inside the forward packing.
    # Each lies on the ruled wedge between the two sections of the loft.
    def skin(u,v,d):
        a=-v
        x=base.skin(5.50,a,d,nose=True)
        y=base.skin(5.502,a,d,nose=False)
        return x.lerp(y,u)
    for j,(lo,hi) in enumerate(((.724,1.081),(1.091,1.403),(1.412,1.843),(1.855,2.201))):
        t=[lo+(hi-lo)*k/36 for k in range(37)]
        prof=((.15,.00161),(.197,.00211),(.239,.00254),(.267,.00234),
               (.286,.00224),(.307,.00273),(.363,.00294),(.398,.0022),(.435,.00046))
        layers=['dull','gray','cast','gasket','cast','set1' if j==1 else 'cream','dull','set2']
        b.loft([[skin(u,v,d) for v in t] for u,d in prof],layers,False)
        for v in (lo+.026,hi-.027):
            normal= -norm(skin,.325,v)
            fastener(b,skin(.325,v,.00282),normal,.00471,'cast',False)
        for i in range(4):
            q=shop.rng.uniform(lo+.033,hi-.032)
            pts=path(lambda t:(.172+.617*t,q+.009*t*t-.004*t),18)
            stains.trace(skin,pts,.017,.00321+.00003*i,
                         .275,'dirt' if i%3 else 'buff',.68)
    # Masking dirt sits ahead of the rubber and collects underneath it.
    for j,(a,length) in enumerate(((.991,.297),(1.259,.515),(1.828,.273),(2.058,.498))):
        fn=polar(5.477,a)
        for i in range(2):
            d=.00058+i*.00011
            pts=path(lambda t:(-.007+.008*i+.0025*sin(t*14+j),-length*t),28)
            stains.trace(fn,pts,.038-i*.015,d,.37,'dirt' if i else 'oxide',.24)
    # An old tape boundary around the radome latch. The new dope
    # changes the return from the sky more than it changes colour.
    fn=polar(*RADOME)
    for i in range(4):
        arc=(-.94,1.141,2.176,3.392)[i]
        points=path(lambda t:(.121*cos(arc+t*1.38),.084*sin(arc+t*1.38)),23)
        stains.trace(fn,points,.025,.00086+i*.000041,.29,'oxide' if i!=1 else 'buff',.28)
    for i in range(3):
        p=path(lambda t:(.065+.139*t,.025-i*.027+.013*t*t),21)
        stains.trace(fn,p,.022,.0008+.0001*i,.22,'dirt',.76)
    # Tool dragged off the key slot. Shorter secondary scratches parallel
    # to it, plus one bare edge on the rear corner of the inspection cover.
    for i in range(4):
        points=path(lambda t:(-.009+.084*t,-.011-i*.004-.014*t+.003*sin(3*t)),13)
        ribbon(c,fn,points,[.00248*(1-t/16) for t in range(14)],.00221+i*.000083,
               'set3' if i else 'cast')
    fn=polar(*ACCESS[0][:2])
    for i in range(11):
        u=.173+shop.rng.uniform(-.012,.003)
        v=shop.rng.uniform(-.030,.018)
        chip(c,fn,u,v,shop.rng.uniform(.003,.017),.003,-.18,.00104,
             'dull' if i in (2,3,7) else 'gray','cream')
    b.finish()
    stains.finish()
    c.finish()


def brightwork(shop):
    """Different metals from the heat sleeve out to the vane. The milled
    flats reflect the eastern opening as the camera travels. Don't extend
    past the root of the fabric cover or add anything to the pickup stems."""
    for i,(hexcode,rough,mix) in enumerate((
            ('868178',.285,.67),('CED1CE',.213,.832),
            ('615F5A',.292,.81),('B9BAB4',.259,.79))):
        ob=jet('Probe',i)
        mat=finish('Tube_'+str(i),hexcode,rough,mix,.178,.089,20.,ob)
        ob.data.materials[0]=mat
    for i in range(2):
        vane=jet('Probe.vane',i)
        vane.data.materials[0]=finish('Tab_'+str(i),'545052' if i else '625F5C',
                                      .331,.73,.147,.114,47,vane)
    b=Batch(shop,'Collet')
    axis=(base.probe(0.)-base.probe(-1.)).normalized()
    p=base.probe(-.17)
    # A milled collet with a soft shoulder, a fine relief cut and an
    # undisturbed length of drawn tube between it and the vane.
    turn(b,p,axis,[(15.4,-11),(16.8,-9),(17.7,-8.1),(17.8,-3),
                   (17.1,-2),(17.1,1),(18.2,2),(18.3,9),
                   (17.6,10),(16.4,12)],['steel','nick','dull','cast',
                   'steel','broach','light','nick','cast'],24)
    turn(b,p,axis,[(16.2,14),(18.3,15),(19.3,19),(19.4,35),
                   (18.2,37),(16.8,40)],['cast','light','steel','nick','dull'],8)
    # Tiny inspection notch and witness mark on the alloy lip.
    v=axis.cross(-Y).normalized()
    beam(b,p-axis*.008-Y*.01745,p+axis*.006-Y*.0177,-Y,.004,.00083,'gap')
    turn(b,base.probe(-.083),axis,[(18.49,-.4),(19.57,.2),(19.5,4.),(18.,5.7)],
         ['cast','zinc','steel'],28)
    for i in range(8):
        a=(i+.5)*pi*.25
        n=-Y*cos(a)+v*sin(a)
        q=base.probe(-.037)+n*.0237
        beam(b,q-axis*.007,q+axis*.004,n,.0036,.00163,'cast')
    # Wear at the join into the composite tip, where the collar is
    # handled. Conical cross section and asymmetry with the nose parked.
    t=Batch(shop,'Ferrule_film',False)
    for i,(a,span) in enumerate(((.73,.436),(1.487,.322),(1.962,.518),(2.511,.31))):
        def taper(x,u,d):
            return base.skin(x,-u,d)
        w=.00066+.00012*i
        k=.061+.004*i
        theta=path(lambda s:(k+.00083*sin(s*9),a+s*span),13)
        ribbon(t,taper,theta,.0043,w,'gray' if i!=1 else 'cream',True)
    b.finish()
    t.finish()


def hinge_wear(shop):
    """Two parts of the hinge stay painted. Bare lands on the folded
    edge of one strap, a pale touch-up at the foot of another."""
    b=Batch(shop,'Hinge_ends')
    wear=Batch(shop,'Knuckle_wear',False)
    press=Patina(shop,'Dressed_lands')
    rng=shop.rng
    x=DOOR_X+.475
    for i,z in enumerate(HINGES):
        lo=side(x,z-.052,.035)
        hi=side(x,z+.052,.035)
        axis=(hi-lo).normalized()
        outward=axis.cross(X)*-1.
        across=axis.cross(outward)
        def skin(u,t,d):
            a=u/.013
            return lo+t*axis+(.013+d)*(outward*cos(a)+across*sin(a))
        # Wear exposes two pins. A punched land and the small dark
        # relief in the middle of the pin catch the light separately.
        if i!=1:
            turn(b,lo-axis*.003,-axis,[(7.6,-.72),(8.4,.02),(8.25,.93),
                                       (6.7,1.2),(5.8,.72),(4.7,.83)],
                 ['cast','light','broach','dull','cast'],18,'steel')
        for j in range((5,2,12)[i]):
            t=(hi-lo).length*rng.choice((.19,.26,.52,.83))
            chip(wear,skin,rng.uniform(-.016,.009),t+rng.uniform(-.005,.005),
                 rng.uniform(.0024,.011),rng.uniform(.0012,.0047),rng.uniform(-.46,.84),
                 .00023+j*.000023,'dull' if j%3 else 'cast','set2')
        for sign in (-1,1):
            q=x+sign*.060
            points=path(lambda t:(q-.028+.062*t,z-.058-.007*t),16)
            press.trace(side,points,.019,.00078,.425 if i!=1 else .21,'oxide')
            if sign==1:
                for j in range((2,7,4)[i]):
                    chip(wear,side,x+sign*.087,z+rng.uniform(-.044,.038),
                         rng.uniform(.002,.007),.0026,rng.uniform(-.2,1.57),.003,
                         'light' if j%3==1 else 'cast','gray')
    b.finish()
    wear.finish()
    press.finish()


def build():
    shop=Shop()
    deposit_materials(shop)
    # Stable wear placement: editing one fitting never resamples the others.
    for assembly in (probe,pressure_taps,radome,cheek_access,joint,keel_ends,
                     rails,finish_glass,window_seats):
        shop.rng.seed(f'{SEED}/{assembly.__name__}')
        assembly(shop)
    for tag,s in GLAZING:
        laminate(shop,tag,s)
        screen_flange(shop,tag,s)
    for s in SIDES:
        for assembly in (wiper,drains,strake):
            shop.rng.seed(f'{SEED}/{assembly.__name__}/{s}')
            assembly(shop,s)
    for assembly in (set_marks,drain_plates,linkages,strake_bedding,strake_ends,latches,latch_wear,door_seal,hinges,release,thumbrest,
                     threshold,instructions,placard_edges,runoff,hand_wear,title,ink_wear,
                     pockets,ground_traces,sill_edge,lower_lip,nose_seals,brightwork,hinge_wear):
        shop.rng.seed(f'{SEED}/{assembly.__name__}')
        assembly(shop)
