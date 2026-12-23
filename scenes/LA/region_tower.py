"""Mobile Launcher 1. Installed metal on the common headframe and upper arms.

Geometry is in metres relative to the common F-1 datum, except for parts on
numbered arms, which use the arm's kingpin frame. Do not add the deck offset.
The detailed inset at screen left in S2 is the far south-east column, the
fixed service stubs and the bottom of #3, viewed from about 13 metres away.
"""
from math import sin, cos, pi, tau
import random

import bpy
from mathutils import Vector
import base
import shared as s
import sim

SEED = 390169
MAX_FACES = 85000
LANDINGS = (4, 7, 9, 12, 14)
LANDING_WIDTHS = (2.82, 1.86, 2.47, 3.24, 2.02)
DARK_LIFTS = (2, 4, 8, 11, 14)
FADED_BAYS = (1, 3, 5, 6, 10, 12, 15)
PATCH_BAYS = (3, 8, 13)
DRAINS = (2, 7, 10, 14)
RENEWED_TREADS = (4, 8, 12)
RENEWED_JACKETS = ((0,7), (1,12), (0,9))
WET_FLANGES = ((0,6), (0,10), (1,8), (1,13), (0,5))
CABLE_BAYS = (5, 8, 11, 15)
TRAY_LEVELS = (7, 12)
# Local elevations at the arm pivots, from shared.tower.
PIVOT_SHIFT = (-.18, -.41, -.11, -.53, -.36, -1.27, -.41, -.18, 0.)
L = base.LEVELS
_, CY = base.TOWER_XY
H = base.TOWER_HALF
SOUTH, NORTH = CY-H, CY+H
UP = Vector((0,0,1))
X = Vector((1,0,0))
Y = Vector((0,1,0))


# The stationary side of the lower arms in S2
PIN_BOLTS = 12
FLANGE_BOLTS = 6
DECK_STRIPS = 27
HEADER_RISERS = (7,5)
PIVOT2 = Vector(base.HINGES[1])+UP*PIVOT_SHIFT[1]
PIVOT3 = Vector(base.HINGES[2])+UP*PIVOT_SHIFT[2]
COLUMN_CLIPS = (34.04,35.75,36.72,38.53,39.82,41.97,43.66)
KINGPIN_TIES = (2,3,4,5,6,7,8)

# Crane in its own rotating frame
JIB_Y = 1.93
TROLLEY_X = -17.11
SHED_END = 11.54
ROOF_UPRIGHTS = (1.64,3.77,6.04,8.174,10.06,11.431)

# Service bridges
CONNECTED = (4,5,6,7,8)
CRYO = (4,5,6,7)
# Floor pump station, return radius and number of side conduits
FITTINGS = {4:(.17,.17,4),5:(.66,.098,2),6:(.235,.144,3),
            7:(.416,.107,5),8:(.148,.084,4)}
SIDE_LINES = (4,6,7,9)
STEPS_TO_GATE = {4:4, 5:2, 6:3, 7:4, 8:2}

# Ancillary east and south workspaces
SERVICE_FLIGHTS = (4, 6, 7, 10, 11, 14)
SERVICE_TREADS = 14
DUCT_BANKS = (2,3,5,7,8,10,11,13,14,16)
DISTRIBUTION_PANELS = (3,5,6,8,10,12,13,15)
CAMERA_BAYS = (3,5,7,8,10,12,14,16)
CAMERA_TWINS = ((-1,7),(1,3),(-1,10),(1,16))

# Lower frame and pipe supports
LEG_COLORS = ('iron','russet','oxide','oxide')
CHUTE_OFFSETS = ((-2.36,.16,'old'),(-1.92,.107,'zinc'),(-1.5,.117,'dull'),
                 (-1.163,.071,'zinc'),(-.897,.084,'iron'),(-.542,.139,'dull'))
CLAMP_SECTIONS = (6.77,11.74,16.604,20.828,26.993,31.52)
BOOT_BOLTS = 3

# Service lead and local wear
TAIL_ANCHORS = (.631, 2.294)
TAIL_RADIUS = .0154
TAIL_SAG = .198
TAIL_PERIOD = 18.5
TAIL_SWAY = 15.8   # Noise strength. Actual range across S2 is much less.
TAIL_OUTSET = .365
# Side, distance from rail end, length and angular facet
WORN_AREAS = ((-1,.334,.065,9),(-1,.663,.042,9),(-1,.846,.167,9),
              (1,.383,.147,8),(1,.533,.043,6),(1,.799,.196,7))

# Locations of machinery and stairs
FEED_CHASES = ((3,5),(6,8),(10,14))
SWITCH_BANKS = ((5,-1.847,2.862,3.52),(7,-.592,3.844,2.31),
                (9,-2.371,2.107,3.76),(10,-1.236,2.735,2.647),
                (12,-1.41,3.122,2.878),(14,-.498,3.17,2.98))
UPPER_RUNS = ((16,1,2.774,15),(17,-1,2.431,13))
VALVE_BAYS = (8,13)
VALVE_STEPS = 16

# Pull box and bearing cap
RIBS = (-.152,-.104,-.056,-.008)
PLUG_FACES = (1,-3)


def span(z):
    f = max(0., 1.-(z-base.DECK)/base.FLARE)
    return tuple(H+(w-H)*f for w in base.TOWER_FEET)


class Shop(s._Kit):
    def _name(self, name):
        return 'TOWER_' + name

    def __init__(self):
        super().__init__('TOWER')
        self.collection = base.collection('TOWER')
        self.root = base.root(base.LUT)
        self.rng = random.Random(SEED)
        self.faces = 0

    def batch(self, name, parent=None, bevel=0):
        return Fabrication(self, name, parent or self.root, bevel)

    def paint(self, name, pigment, metal, rough, scale=8., depth=.42, bump=.00036):
        m = self.mat(name, pigment, metal, rough, noise=scale, bump=bump)
        s._lut_finish(m, 1.67, depth)
        return m


class Fabrication:
    """One mesh for one assembly. Rounded bends share a single swept wall."""
    def __init__(self, shop, name, parent, bevel):
        self.shop,self.name,self.parent,self.bevel = shop,name,parent,bevel
        self.v,self.f,self.ids,self.smooth = [],[],[],[]
        self.slots = {}
        self.round_vertices = []

    def sweep(self, rings, mat, smooth=False):
        n = len(rings[0])
        j = len(self.v)
        # Only visible edges of flats and broad bearing collars need a
        # chamfer. Leave small fasteners/short rolls on the cold side sharp.
        if self.bevel and (n==4 or n>=48):
            # Retain bevels on visible plates. The support angles in
            # the distant bays and narrow grating are subpixel already.
            distant = self.name=='Cantilever seats' and min(v.z for v in rings[0])>43.3
            narrow = self.name=='Access landing' and n==4 and min(
                (rings[0][i]-rings[0][i-1]).length for i in range(4))<.03
            if not (distant or narrow):
                self.round_vertices.extend(range(j,j+n*len(rings)))
        first = j
        p = len(self.f)
        for i,ring in enumerate(rings):
            self.v.extend(ring)
            if i:
                for k in range(n):
                    a,b = j+k, j+(k+1)%n
                    self.f.append((a-n,b-n,b,a))
            j += n
        self.smooth.extend([smooth]*(len(self.f)-p))
        self.f.extend((tuple(reversed(range(first,first+n))),tuple(range(j-n,j))))
        self.smooth.extend((False,False))
        self.ids.extend([self.slots.setdefault(mat,len(self.slots))]*(len(self.f)-p))

    def beam(self, a, b, w, h, mat):
        a,b = Vector(a),Vector(b)
        d = (b-a).normalized()
        u = d.cross(UP if abs(d.z)<.96 else Y).normalized()
        v = d.cross(u)*(h*.5)
        u *= w*.5
        self.sweep([(p-u-v,p+u-v,p+u+v,p-u+v) for p in (a,b)], mat)

    def box(self, center, dims, mat):
        x,y,z = center
        w,d,h = dims
        self.beam((x-w/2,y,z),(x+w/2,y,z),d,h,mat)

    def pipe(self, pts, r, mat, n=10, bend=0, steps=4, smooth=True):
        pts = [Vector(a) for a in pts]
        if bend and len(pts)>2:
            path = [pts[0]]
            for a,b,c in zip(pts,pts[1:],pts[2:]):
                i,j = (a-b),(c-b)
                trim = min(i.length*.48, j.length*.48, bend)
                i,j = i.normalized()*trim,j.normalized()*trim
                for k in range(steps+1):
                    t = k/steps
                    path.append(b+i*((1-t)**2)+j*(t*t))
            path.append(pts[-1])
            pts = path
        circle = [(r*cos(tau*j/n),r*sin(tau*j/n)) for j in range(n)]
        rings = []
        v = None
        for i,p in enumerate(pts):
            # Long straights beside a short weld must not bias the ring.
            prev = (p-pts[max(i-1,0)]).normalized()
            next_axis = (pts[min(i+1,len(pts)-1)]-p).normalized()
            d = (prev+next_axis).normalized()
            if v is None:
                v = UP if abs(d.z)<.96 else Y
            u = v.cross(d).normalized()
            v = d.cross(u)
            rings.append([p+x*u+y*v for x,y in circle])
        self.sweep(rings,mat,smooth)

    def cyl(self, p, axis, length, radius, mat, n=10, smooth=True):
        p = Vector(p)
        d = Vector(axis).normalized()*(length/2)
        self.pipe((p-d,p+d),radius,mat,n,smooth=smooth)

    def finish(self):
        k = self.shop
        materials = list(self.slots)
        ob = k.mesh(self.name,self.v,self.f,materials[0],self.parent,bevel=self.bevel if self.round_vertices else 0)
        data = ob.data
        for m in materials[1:]:
            data.materials.append(m)
        data.polygons.foreach_set('material_index',self.ids)
        data.polygons.foreach_set('use_smooth',self.smooth)
        if self.bevel and self.round_vertices:
            mod = ob.modifiers[-1]
            mod.segments = 1
            group = ob.vertex_groups.new(name='TOWER_Rolled edge')
            group.add(self.round_vertices,1.,'REPLACE')
            mod.limit_method = 'VGROUP'
            mod.vertex_group = group.name
        data.update()
        k.faces += len(self.f)
        return ob


def finishes(k):
    k.oxide = k.paint('Enamel',s.OXIDE,.24,.47)
    k.prim = k.paint('Zinc primer','793223',.24,.57,14,.48)
    k.aged = k.paint('South light','CA603F',.19,.52,6,.39)
    k.russet = k.paint('Iron red','983820',.13,.51)
    k.zinc = k.paint('Zinc','A9A9A0',.68,.42,25)
    k.lag = k.paint('Jacket','D6D6C9',.19,.48,9,.29)
    k.old = k.paint('Oxidised jacket','909287',.45,.51,7,.52)
    k.new = k.paint('Recased',s.PORCELAIN,.12,.38,13,.2)
    k.dull = k.paint('Shop grey','676764',.58,.55)
    k.iron = k.paint('Forging','3B3F42',.48,.54)
    k.oil = k.paint('Damp seat','38332F',.56,.23,12)
    k.copper = k.paint('Bronze bush','95704A',.65,.36)
    k.nickel = k.paint('Rubbed steel',s.DURAL,.81,.3,26,.31,.00016)
    k.polish = k.paint('Replacement nut','B6B4A6',.54,.37,33,.29,.00014)
    k.ochre = k.paint('Old yellow','C78B2E',.19,.46)
    k.dark = k.paint('Sheath','27272A',.07,.61,9,.32)
    k.blue = k.paint('Panel','516063',.31,.55)


def lift_and_stairs(k):
    g = k.batch('Lift reveals')
    for i in DARK_LIFTS:
        x = (-1 if i in (2,8,11) else 1)*1.23
        z,y = L[i],CY-.38
        for dx in (-.87,.87):
            g.box((x+dx,y,z+1.26),(.148,.312,2.52),k.iron)
        g.box((x,y-.027,z+2.585),(1.89,.52,.206),k.prim)
        g.box((x,y+.058,z+1.2),(1.585,.023,2.395),k.dark)
        for dx in (-.39,.39):
            g.box((x+dx,y+.031,z+1.18),(.744,.034,2.36),k.iron)
        g.box((x,y-.13,z+.042),(1.62,.47,.084),k.zinc)
    # Repaired portions of the switchback tread bank.
    for i in RENEWED_TREADS:
        for j in (4,5,6):
            z = L[i]+(L[i+1]-L[i])*.5*(1+(j+1)/16)
            y = CY+2.22-4.44*(j+.5)/16
            g.box((-4.742,y,z+.035),(1.134,.291,.023),k.nickel)
    g.finish()


def cages(k):
    """Second escape ladder across the north return from shared east ladder."""
    g = k.batch('North ladder and hoops')
    x,y = H-1.14,NORTH+.3
    lo,hi = L[LANDINGS[0]],L[LANDINGS[-1]]
    for side in (-1,1):
        g.box((x+side*.34,y,(lo+hi+1.07)*.5),(.062,.084,hi-lo+1.07),k.oxide)
    for i in range(1,round((hi-lo)/.3048)+1):
        z = lo+.3048*i
        g.box((x,y,z),(.682,.042,.045),k.zinc)
        if i%5==0:
            for side in (-1,1):
                g.box((x+side*.34,y-.207,z),(.06,.492,.078),k.russet)
            g.box((x+.384,NORTH+.044,z),(1.465,.094,.084),k.prim)
            arc = [(x+.409*cos(j*pi/6),y+.28+.429*sin(j*pi/6),z) for j in range(7)]
            path = [(x+.36,y,z),*arc,(x-.36,y,z)]
            for a,b in zip(path,path[1:]):
                g.beam(a,b,.036,.062,k.oxide)
    for u in (.25,.5,.75):
        g.box((x+.409*cos(u*pi),y+.28+.429*sin(u*pi),(hi+lo+1.52)/2),
              (.041,.051,hi-lo-1.52),k.russet)
    g.finish()


def landings(k):
    g = k.batch('Catch platforms')
    for i,w in zip(LANDINGS,LANDING_WIDTHS):
        z = L[i]
        a,b = H-.07-w,H-.07
        for u in (a,b):
            g.box((u,NORTH,z-.713),(.154,.137,1.385),k.prim)
            g.beam((u,NORTH,z-1.273),(u-.816,NORTH,z-.372),.137,.124,k.prim)
        y = NORTH+1.43
        # Slot for ladder. Deck returns either side, open to the north.
        x = H-1.14
        for x0,x1 in ((a,x-.405),(x+.405,b)):
            g.box(((x0+x1)/2,NORTH+.68,z-.076),(x1-x0,1.5,.151),k.dull)
        g.box((x,NORTH+1.26,z-.077),(.823,.34,.15),k.dull)
        for u in (a,b):
            g.beam((u,NORTH+.031,z-1.31),(u,y-.09,z-.18),.109,.137,k.prim)
            g.box((u,NORTH+.675,z-.116),(.138,1.513,.233),k.oxide)
            g.box((u,y,z+.522),(.057,.057,1.085),k.oxide)
            for h in (.55,1.064):
                g.box((u,y-.716,z+h),(.052,1.48,.05),k.oxide)
        for h,d in ((-.076,.21),(.109,.134),(.55,.05),(1.06,.056)):
            g.box(((a+b)*.5,y,z+h),(w+.044,.075,d),k.oxide)
    g.finish()


def jackets(k):
    g = k.batch('Cold returns')
    # Outside the east gallery, under the walk, and up the west column.
    specs = ((H+.58,CY-2.36,.16,4,11),(H+.56,CY-1.92,.107,4,15),
             (-H-.53,SOUTH+1.89,.178,4,16))
    for num,(x,y,r,a,b) in enumerate(specs):
        sign = -1 if x<0 else 1
        moves = {0:(6,9),1:(10,),2:(7,)}
        for j in range(a,b):
            lo,hi = L[j]-.39,L[j+1]-.39
            mat = k.new if (num,j) in RENEWED_JACKETS else (
                k.lag if j in (5,8) else k.old,
                k.old if j in (4,7,8,10,13) else k.dull,k.zinc)[num]
            path = [(x,y,lo)]
            if j in moves[num]:
                u = x+sign*(.73+.21*num)
                path.extend([(x,y,lo+1.69),(u,y,lo+1.69),
                             (u,y,lo+3.24),(x,y,lo+3.24)])
            path.append((x,y,hi))
            g.pipe(path,r,mat,12,.351)
            g.box((x-sign*.321,y,lo+.061),(.78,.1,.205),k.prim)
            for h,d,f in ((.035,.184,1.23),(.174,.071,1.21),(1.113,.054,1.046),
                          (4.51,.071,1.052)):
                g.cyl((x,y,lo+h),UP,d,f*r,k.zinc if h>.1 else k.iron)
            if (num,j) in WET_FLANGES:
                g.cyl((x,y,lo+.067),UP,.149,r*1.34,k.oil,12)
                g.cyl((x,y,lo-.084),UP,.132,r*1.165,k.iron,12)
            if (num,j) in RENEWED_JACKETS:
                # Jointed shell above the foot of the riser and its
                # galvanised cover straps, distinct from the old lagging.
                for h in (3.857,4.808,5.844):
                    g.cyl((x,y,lo+h),UP,.77,r+.039,k.new)
                    g.cyl((x,y,lo+h-.369),UP,.082,r+.053,k.dull)
        for z in ((L[b]-.39,) if num<2 else (L[a]-.39,L[b]-.39)):
            g.pipe([(x,y,z-.055 if z>L[a] else z+.055),(x,y,z+.56 if z>L[a] else z-.56),
                    (x-1.63*sign,y,z+.56 if z>L[a] else z-.56)],r,(k.lag,k.old,k.zinc)[num],12,.37)
    g.finish()


def looms(k):
    g = k.batch('Tray brackets')
    x = H+.93
    for i in TRAY_LEVELS:
        z = L[i]-.5
        for dh in (0.,.256):
            g.box((x,CY-.29,z+dh),(.55,3.58,.094),k.prim)
            g.box((x+.226,CY-.29,z+dh+.09),(.09,3.58,.09),k.oxide)
        for yi in (-2.029,.036,1.43):
            g.box((x-.52,CY+yi,z-.079),(1.35,.118,.14),k.russet)
            g.box((x+.202,CY+yi,z+.141),(.073,.126,.571),k.russet)
        for j in range(3):
            t = z+.116+.26*(j==1)
            g.pipe([(H-.76,CY-2.011+j*.18,t),(x-.161+j*.102,CY-2.011+j*.18,t),
                    (x-.161+j*.102,CY+.93+j*.145,t),(H-.4,CY+.93+j*.145,t)],
                    .055,k.zinc if j==1 else k.dark,8,.218)
    for j,i in enumerate(CABLE_BAYS):
        z = L[i]-.81
        for x1 in (-5.41,-1.46):
            g.box((x1,SOUTH+.89,z+.081),(.31,.473,.37),k.iron)
        for q in range(3):
            y = SOUTH+.76+.125*q
            ob = sim.hang('TOWER_Service loop %d-%d'%(i,q),(-5.41,y,z),(-1.46,y,z),
                         sag=(.09,.145,.068,.12)[j]+.008*q,radius=(.049,.036,.059)[q],
                         sway_deg=3.2,frames_per_swing=34+4*j,kink=.0031,seed=SEED+i+q,
                         material=k.dull if q==2 else k.dark,collection=k.collection)
            ob.parent=k.root
            ob.data.bevel_resolution = 1
            ob.data.use_fill_caps = False  # Both ends buried in clamps
    g.finish()


def frame_repairs(k):
    g = k.batch('Gussets and repairs')
    for i in FADED_BAYS:
        w,d = span(L[i])
        w1,d1 = span(L[i+1])
        start = Vector((w+.32,CY-d,L[i]))
        end = Vector((w1+.32,CY-d1,L[i+1]))
        g.beam(start.lerp(end,.064),start.lerp(end,.869),.123,.64,k.aged)
    for i in PATCH_BAYS:
        z = L[i]
        w,d = span(z)
        g.box((w+.364,CY-d,z-.183),(.043,.659,.598),k.prim)
    for i in DRAINS:
        z = L[i]
        w,d = span(z)
        y = CY+d-1.46
        g.box((w+.16,y,z-.204),(.207,.476,.266),k.iron)
        g.cyl((w+.31,y,z-.338),UP,.574,.141,k.dull)
        g.cyl((w+.31,y,z-.555),UP,.059,.174,k.iron,10)
        g.cyl((w+.31,y,z-.629),UP,.024,.149,k.oil,10)
        g.box((w+.216,y,z-.122),(.213,.368,.076),k.dull)
        for j in range(5):
            h = k.rng.uniform(.173,.46)
            p = Vector((w+.143,y-.181+j*.09,z-.177))
            gusset(g,p,Y,X,[(-.069,0.),(-.042,-h*.85),(-.011,-h),
                   (.026,-h*.821),(.033,-h*.489),(.058,0.)],
                   .012+j*.002,k.oil if j in (0,2) else k.prim)
    for i,l in ((4,.424),(5,.236),(8,.659),(10,.527),(12,.497),(14,.344)):
        g.box((H,CY-2.36,L[i]+1.078),(.05,l,.046),k.zinc)
    g.finish()


# --- Left frame edge, S2 -------------------------------------------------


def hex_head(g, p, axis, radius, mat, washer=None, stud=0., n=12):
    """Starts at the supporting surface, stands out in direction axis."""
    axis,p = Vector(axis).normalized(),Vector(p)
    if washer:
        g.cyl(p+axis*(.094*radius),axis,.226*radius,1.29*radius,washer,n)
        p += axis*(.186*radius)
    g.cyl(p+axis*(.31*radius),axis,.69*radius,radius,mat,6,False)
    if stud:
        g.cyl(p+axis*(.631*radius+.5*stud),axis,stud+.04*radius,radius*.56,g.shop.dull,n)


def trunnion_cover(k):
    """Kingpin 3 is parked. The gland and retention plate are on its underside."""
    arm = base.lut('Arm3')
    z = PIVOT_SHIFT[2]-1.37
    g = k.batch('No 3 bearing retainer',arm,.0026)
    for dz,depth,r,mat in (
            (.124,.037,.561,k.iron),(.107,.021,.535,k.zinc),
            (.096,.015,.443,k.oil),(.077,.024,.431,k.copper),
            (.044,.049,.417,k.russet),(.016,.014,.413,k.oil),
            (.001,.020,.426,k.iron),(-.021,.035,.423,k.oxide),
            (-.038,.013,.396,k.prim),(-.049,.013,.248,k.iron),
            (-.066,.029,.221,k.dull),(-.083,.012,.195,k.oil),
            (-.099,.021,.176,k.russet),(-.111,.009,.126,k.prim)):
        g.cyl((0,0,z+dz),UP,depth,r,mat,64)
    # Recessed dark grease line, witness plugs and locking hardware.
    for j in range(PIN_BOLTS):
        a = (j+.5)*tau/PIN_BOLTS
        v = X*cos(a)+Y*sin(a)
        head = k.polish if j in (3,9) else k.dull if j in (6,8) else k.iron
        hex_head(g,v*.333+UP*(z-.044),-UP,.035,head,k.zinc,.012)
        if j%3==0:
            hex_head(g,v*.139+UP*(z-.108),-UP,.019,k.zinc,k.oil)
        if j<7:
            hex_head(g,v*.498+UP*(z+.097),-UP,.022,k.iron,k.dull)
    hex_head(g,(0,0,z-.115),-UP,.062,k.iron,k.russet,.014,16)
    # The wear strips finish just short of the stringer ends. At park
    # these edges are seen against the loops on the approaching bridge.
    for side in (-1,1):
        x = side*.928
        g.box((x,-1.148,z+.2365),(.171,1.658,.012),k.russet)
        for y in (-.436,-.648,-1.133,-1.492,-1.692):
            hex_head(g,(x,y,z+.231),-UP,.027,k.prim,k.dull)
    g.finish()
    g = k.batch('No 3 saddle cheeks',bevel=.0028)
    x,y,z = PIVOT3
    for side in (-1,1):
        # Ribs on the fixed support.
        for y0 in (.684,1.126,2.03):
            g.box((x+side*.437,y+y0,z-1.056),(.046,.088,.357),k.prim)
        for dz in (-1.224,-.902):
            g.box((x+side*.388,y+1.737,z+dz),(.187,2.578,.044),k.russet)
    for y0 in (.57,.945,1.316,1.853):
        g.box((x-.456,y+y0,z-1.067),(.044,.183,.251),k.oxide)
        for dz in (-1.15,-.983):
            hex_head(g,(x-.478,y+y0,z+dz),-X,.023,k.iron,k.zinc)
    g.beam((x-.159,y+.518,z-1.317),(x-.159,y+2.84,z-2.142),.06,.312,k.prim)
    g.beam((x-.16,y+.486,z-1.199),(x-.16,y+2.82,z-2.021),.121,.044,k.oxide)
    for y0 in (.763,.92,1.78,2.24):
        hex_head(g,(x-.189,y+y0,z-1.317-(y0-.518)*.355),-X,.025,k.dull,k.iron)
    g.finish()


def flanged_pair(k,g,p,axis,r,paint):
    """Gasket and backing rings on a straight axial run."""
    axis = Vector(axis).normalized()
    a = axis.orthogonal().normalized()
    b = axis.cross(a)
    p = Vector(p)
    for t,d,f,mat in (
            (-.065,.065,1.11,paint),(.065,.065,1.11,paint),
            (-.025,.042,1.84,k.zinc),(.025,.042,1.84,k.dull),(0.,.012,1.78,k.oil),
            (-.039,.007,1.859,k.nickel),(.01,.009,1.86,k.polish),
            (-.097,.011,1.12,k.nickel),(.097,.011,1.12,k.zinc)):
        g.cyl(p+axis*t,axis,d,r*f,mat,24)
    for j in range(FLANGE_BOLTS):
        v = a*cos(tau*j/FLANGE_BOLTS)+b*sin(tau*j/FLANGE_BOLTS)
        center = p+v*(1.495*r)
        hex_head(g,center-axis*.046,-axis,.016,k.dull,k.zinc,.011,8)
        hex_head(g,center+axis*.046,axis,.017,k.polish if j in (0,3) else k.iron,k.zinc,0.,8)


def fixed_headers(k):
    """Re-elbow just the two fixed stubs at 2. The shared straight sections
    have coincident centrelines above their mitres. Retain the stub seats and
    take two paths into the gallery. The travelling feeds belong to SPAN.
    """
    g = k.batch('No 2 manifold')
    x,y,z = PIVOT2
    for j in range(2):
        side = 1 if j==0 else -1
        a = x+(.296,-.349)[j]
        b = y+(.561,1.108)[j]
        c = (2.046,1.992)[j]
        h = z+(2.44,2.386)[j]
        r = (.067,.063)[j]
        mat = (k.dull,k.zinc)[j]
        # Pass both stubs through the clear 0.52 m gap between columns.
        # Tee into the actual odd-index risers on the shared pipe rack.
        xx = .36+.435*HEADER_RISERS[j]
        yy = CY-4.96
        taper = x+side*.107
        g.pipe([(a,b,z+1.236),(a,b,z+c),(a,b+.419,h),
                (a,17.829,h),(taper,18.102,h),(taper,18.729,h),
                (xx,19.076,h),(xx,yy-.03,h)],r,mat,24,.154,10)
        for t,l,rr,m in ((1.265,.061,.119,k.prim),(1.326,.069,.115,k.iron),
                         (1.376,.031,.087,k.copper),(1.405,.033,.091,k.nickel)):
            g.cyl((a,b,z+t),UP,l,rr,m,32)
        flanged_pair(k,g,(a,b,z+1.628),UP,r,mat)
        # Offset unions fore and aft so backing rings cannot touch.
        flanged_pair(k,g,(taper,(18.324,18.477)[j],h),Y,r,mat)
        # Weld beads follow the two oblique elbows.
        u,v = Vector((a,b,z+c)),Vector((a,b+.419,h))
        for p in (u.lerp(v,.38),u.lerp(v,.667)):
            g.cyl(p,v-u,.011,r+.004,k.dull,24)
        for along in (.616,.667) if j==0 else ():
            g.cyl((a,b+along,h),Y,.031,r+.006,k.iron if along>.62 else mat,24)
        # Transition sleeve, compression fitting and union.
        g.cyl((xx,yy,h),UP,.312,(.131,.199)[j],k.iron,16)
        g.cyl((xx,yy-(.148,.21)[j],h),Y,.082,r+.039,k.zinc,12,False)
        for t in (-.16,.16):
            g.cyl((xx,yy,h+t),UP,.04,(.134,.203)[j],k.dull,16)
    g.finish()


def walkway(k):
    """Stationary tread immediately behind the second rotating arm."""
    x,y,z = PIVOT2
    z -= .831
    y0 = y+1.117
    y1 = CY-5.71
    g = k.batch('Access landing',bevel=.002)
    for side in (-1,1):
        a = x+side*.8
        g.box((a,(y1+y0)*.5,z-.019),(.184,y1-y0,.194),k.russet)
        for s0 in (-1,1):
            g.box((a,(y0+y1)*.5,z+s0*.105),(.225,y1-y0,.033),k.oxide)
        g.box((a,(y0+y1)*.5,z+.194),(.022,y1-y0,.17),k.russet)
        g.pipe([(a,y0,z+.12),(a,y0,z+1.102),(a,y1,z+1.102),(a,y1,z+.12)],
               .031,k.oxide,16,.142,7)
        g.pipe([(a,y0,z+.61),(a,y1,z+.61)],.025,k.russet,12)
        # Threaded sleeves with the oxide worn off at the base.
        for b in (y0,y1):
            g.box((a,b,z+.124),(.182,.182,.03),k.dull)
            g.cyl((a,b,z+.193),UP,.154,.052,k.prim,12)
            g.cyl((a,b,z+.279),UP,.023,.046,k.dull,12)
            for d in (-1,1):
                hex_head(g,(a+side*.064,b+d*.059,z+.131),UP,.014,k.dull,k.iron)
            for h in (.579,.644):
                g.cyl((a,b,z+h),UP,.026,.037,k.prim,16)
        # Expanded metal splash guard set back from the posts.
        yb,ye = y0+.055, y1-.055
        for d in (0,1):
            for j in range(-3,15):
                u,v = max(0,-j/3),min(1,(14-j)/3)
                if v-u<.005: continue
                def point(t):
                    return (a+(d-.5)*.01,yb+(ye-yb)*(j+3*t)/14,
                            z+.26+.302*(1-t if d else t))
                g.beam(point(u),point(v),.009,.009,k.prim)
        for b in (yb,ye):
            g.box((a,b,z+.414),(.04,.037,.349),k.oxide)
        for h in (.256,.566):
            g.box((a,(ye+yb)*.5,z+h),(.04,ye-yb,.026),k.oxide)
        for j in range(5):
            b = y0+.049+(y1-y0-.098)*j/4
            g.box((a+side*.093,b,z),(.022,.093,.199),k.russet)
            for h in (-.055,.049):
                cover = k.zinc if j==1 and h>0 else k.dull
                seat = k.old if j in (0,3) else k.iron
                hex_head(g,(a+side*.104,b,z+h),X*side,.019,cover,seat,.008)
    g.box((x,(y1+y0)/2,z),(.84,y1-y0,.159),k.iron)
    for b in (y0+.022,y0+.359,y1-.512,y1-.042):
        g.box((x,b,z+.046),(1.664,.075,.094),k.russet)
    for j in range(DECK_STRIPS):
        g.box((x,y0+.03+(y1-y0-.06)*j/(DECK_STRIPS-1),z+.102),
              (1.49,.027,.052),k.dull if j%7 else k.zinc)
    for j in range(15):
        g.box((x-.686+j*.098,(y0+y1)/2,z+.122),(.007,y1-y0,.014),k.zinc)
    g.box((x,y0+.009,z+.068),(1.564,.031,.117),k.iron)
    g.box((x,y0+.032,z+.121),(1.438,.063,.019),k.zinc)
    g.finish()


def refit(k):
    """Leave each shared batch and its parent in place. Strip out ONLY the
    #2 fixed stubs, walkway slab and rectangular handrails now replaced here.
    _Steel makes a disconnected prism for each piece, with two end faces first.
    """
    import bmesh
    x,y,h = PIVOT2
    z = h-.831
    def match(mat, p):
        if mat in ('Lagging','Galvanized'):
            return h+.16 < p.z < h+2.45
        if mat=='Iron':
            return abs(p.z-z)<.01
        if mat=='Lead oxide':
            return (abs(abs(p.x-x)-.80)<.014 and
                    min(abs(p.z-z-t) for t in (.555,.61,1.102))<.007)
    for name in ('Lagging','Galvanized','Iron','Lead oxide'):
        ob = base.root('BASE_P.L.Trunnions.'+name)
        mesh = ob.data.copy()
        mesh.name = 'TOWER_Fixed '+name
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        remove = []
        j = 0
        while j<len(bm.faces):
            a,b = bm.faces[j],bm.faces[j+1]
            n = len(a.verts)
            p = (a.calc_center_median()+b.calc_center_median())*.5
            p += ob.parent.location
            if match(name,p):
                remove.extend(list(a.verts)+list(b.verts))
            j += n+2
        if remove:
            bmesh.ops.delete(bm,geom=remove,context='VERTS')
            bm.to_mesh(mesh)
            mesh.update()
            ob.data = mesh
        bm.free()

# The SE post at the left margin carries a cable drop. Keep it within
# the depth of one stringer.


def heel(k):
    g = k.batch('Instrument bracket heel',bevel=.002)
    z = L[6]-1.22
    # Inner knee of the existing projecting camera shelf.
    x,y = H-.04,SOUTH-.42
    g.box((x,y+.063,z+.014),(.216,.271,.185),k.russet)
    g.box((x+.024,y+.091,z-.086),(.339,.303,.048),k.prim)
    g.box((x,y+.113,z+.124),(.319,.037,.538),k.russet)
    for t in (-1,1):
        g.beam((x+t*.086,y,z-.056),(x+t*.086,y+.111,z+.311),.029,.055,k.oxide)
        for h in (-.022,.084):
            hex_head(g,(x+t*.101,y-.053,z+h),-Y,.021,k.dull,k.prim)
    g.box((H-.283,SOUTH-.105,z-.114),(.04,.397,.702),k.prim)
    for h in (-.352,-.118,.023,.16):
        for off in (-.24,.028):
            hex_head(g,(H-.302,SOUTH+off,z+h),-X,.031,k.dull,k.oxide,.012)
    g.finish()


def conduit(k):
    g = k.batch('Perch supply',bevel=.0016)
    x,y = H-.229,SOUTH-.43
    # Cast junction box fixed to the post. Top tube enters the camera arm.
    h = L[5]-1.773
    g.box((x+.049,y+.066,h),(.32,.22,.448),k.iron)
    g.box((x-.11,y+.036,h),(.039,.251,.501),k.dull)
    g.box((x-.131,y+.038,h),(.021,.207,.435),k.blue)
    for side in (-1,1):
        for t in (-1,1):
            hex_head(g,(x-.131,y+.034+side*.099,h+.221*t),-X,.018,k.zinc,k.oil)
        b = h+side*.131
        g.box((x+.017,y+.209,b),(.24,.174,.077),k.prim)
        g.cyl((x,y,h+side*.267),UP,.14,.06,k.iron,12)
        g.cyl((x,y,h+side*.311),UP,.056,.069,k.zinc,8,False)
        g.cyl((x,y,h+side*.367),UP,.05,.044,k.dark,12)
    g.pipe([(x,y,h+.37),(x,y,L[6]-.461),(x+.908,y,L[6]-.461),
            (x+1.226,y,L[6]-.254),(x+1.226,y,L[6]-.056)],.034,k.dull,12,.164)
    g.pipe([(x,y,h-.37),(x,y,L[4]+.555),(x,SOUTH+.118,L[4]+.555),
            (x,SOUTH+.118,L[4]+.032)],.034,k.dull,12,.163)
    for z in COLUMN_CLIPS:
        g.box((x+.02,y+.123,z),(.136,.194,.047),k.russet)
        g.box((x-.061,y+.138,z),(.039,.196,.075),k.oxide)
        g.cyl((x,y,z),UP,.055,.049,k.iron,16)
        g.cyl((x,y,z+.024),UP,.013,.052,k.zinc,16)
        hex_head(g,(x-.079,y+.114,z),-X,.013,k.nickel,k.iron)
    # A green-grey splice panel and two gussets replacing the bare column web.
    for i in (4,5):
        lo,hi = L[i:i+2]
        g.box((H-.281,SOUTH-.257,(lo+hi)/2),(.044,.144,hi-lo-.34),k.russet)
        g.box((H-.281,SOUTH+.253,(lo+hi)/2),(.054,.119,hi-lo-.34),k.oxide)
        for z in (lo+.681,hi-1.211):
            g.box((H-.303,SOUTH,z),(.027,.612,.255),k.prim)
            for v in (-.207,0.,.229):
                hex_head(g,(H-.315,SOUTH+v,z),-X,.029,k.russet,k.dull,.01)
    g.finish()


def saddle_webs(k):
    """Bolt lands, gussets and stiffeners behind the rotating kingpins."""
    g = k.batch('Cantilever seats',bevel=.0021)
    for i in KINGPIN_TIES:
        p = Vector(base.HINGES[i-1])+UP*PIVOT_SHIFT[i-1]
        x,y,z = p
        lo = max(b for b in L if b<z-.56)
        hi = min(b for b in L if b>z+1.64)
        for sign in (-1,1):
            xx = x+sign*.383
            g.box((xx,SOUTH+.153,(lo+hi)*.5),(.182,.233,hi-lo-.066),k.prim)
            g.box((xx,SOUTH+.04,(lo+hi)*.5),(.243,.043,hi-lo-.012),k.oxide)
            for dz in (-1.06,1.06):
                g.box((xx,SOUTH+.048,z+dz),(.307,.119,.604),k.russet)
                g.beam((xx,SOUTH-.811,z+dz),(xx,SOUTH+.119,z+dz*1.69),
                       .091,.124,k.prim)
        if i>2:
            continue
        # Fixed web at 2, west face nearest S2. Stop short of the joint.
        for sign in (-1,1):
            a = z+sign*1.06
            for dz in (-.173,.174):
                g.box((x-.403,y+2.031,a+dz),(.128,1.494,.038),k.russet)
            for j in range(4):
                t = y+1.377+j*.399
                g.box((x-.447,t,a),(.031,.113,.344),k.oxide)
                for dh in (-.099,.099):
                    seat = k.old if (j==0 and dh>0) or j==2 else k.iron
                    hex_head(g,(x-.462,t,a+dh),-X,.024,k.dull,seat,.011)
            for offset in (-.14,.14):
                a0 = (x-.148,y+1.34,a+sign*(.475+offset))
                a1 = (x-.148,y+2.684,a+sign*(.945+offset))
                g.beam(a0,a1,.103,.044,k.prim)
            for t in (1.431,1.676,2.12,2.41):
                b = a+sign*.355*t
                g.box((x-.152,y+t,b),(.045,.152,.257),k.russet)
                for dh in (-.063,.066):
                    hex_head(g,(x-.174,y+t,b+dh),-X,.019,k.iron,k.dull,.01)
    g.finish()

# --- Hammerhead. The highest handrail is the surveyed top, 13.454 m
# above the tip. The mast and the single lanyard keep their shared paths.


def crane_cabin(k):
    g = k.batch('Drum room',base.root('BASE_P.L.Hammerhead'))
    high = base.CRANE-base.STEEL
    x0,xe = 1.51,SHED_END
    yellow = k.paint('Marigold',s.LUT_YELLOW,.21,.39,9,.27)
    trim = k.paint('Ochre trim','D28D30',.26,.44)
    for side in (-1,1):
        # Walk rails on the curved roof, feet let into each second bow.
        y = side*1.874
        for x in ROOF_UPRIGHTS:
            g.box((x,y,4.916),(.055,.062,1.057),trim)
            g.box((x,y,4.411),(.172,.104,.122),k.dull)
        for h in (high-.024,high-.493):
            g.box(((x0+xe)/2,y,h),(xe-x0-.158,.051,.048),yellow)
        # Laid gutters streak the paint just below the eaves.
        for h,w,d,m in ((2.34,.173,.089,trim),(2.395,.23,.044,yellow),
                        (.861,.153,.203,k.prim),(.763,.208,.068,trim)):
            g.box(((x0+xe)/2,side*2.677,h),(xe-x0+.003,w,d),m)
        # Recess along the dark lower rail bracket.
        g.box((6.54,side*2.28,.792),(9.85,.171,.302),k.iron)
        for x in (1.86,4.9,7.81,9.8,11.34):
            g.box((x,side*2.028,.769),(.207,1.24,.349),k.ochre)
            g.beam((x,side*2.549,.813),(x,side*2.16,.531),.129,.105,k.prim)
        # Latch, hinge and access plates, the side lights are dark glass.
        y = side*2.708
        g.box((7.598,y,1.724),(1.21,.09,1.586),trim)
        g.box((7.528,y+side*.046,1.731),(1.036,.063,1.481),yellow)
        g.box((7.786,y+side*.106,1.693),(.094,.081,.294),k.iron)
        for z in (1.313,2.22):
            g.box((7.075,y+side*.089,z),(.169,.097,.107),k.dull)
        g.box((4.354,y+side*.08,2.203),(5.378,.178,.092),k.ochre)
        for j in range(5):
            g.box((2.13+j*1.1,side*2.807,1.86),(.051,.048,.592),trim)
    # Arched barge board and the rain cap above an intake grille.
    arc = [(-2.663,.974)]+[(2.663*cos(j*pi/26),2.106+3.112*sin(j*pi/26))
                            for j in reversed(range(27))]+[(2.663,.974)]
    g.pipe([(xe+.002,y,z) for y,z in arc],.063,yellow,8)
    for y in (-1.887,-1.004,1.004,1.887):
        g.box((xe+.012,y,2.421 if abs(y)<1.1 else 2.253),
              (.049,.052,3.121 if abs(y)<1.1 else 2.745),yellow)
    g.box((xe+.072,0,1.019),(.153,5.271,.265),trim)
    g.box((xe+.074,0,1.139),(.24,5.282,.055),yellow)
    g.box((xe+.082,-.01,2.604),(.047,1.58,1.083),k.ochre)
    g.box((xe+.112,-.01,2.622),(.064,1.389,.954),k.prim)
    for i in range(5):
        g.box((xe+.159,-.01,2.228+.18*i),(.126,1.361,.09),trim)
    g.box((xe+.172,-.01,3.171),(.448,1.772,.103),trim)
    for side in (-1,1):
        g.box((xe+.214,side*.803,3.061),(.306,.059,.161),k.ochre)
    # Counterweight stowage under the overhang.
    for j in range(3):
        g.box((10.271,0,.438+.131*j),(2.382,3.618,.117),k.ochre if j!=1 else trim)
    for y in (-1.19,1.19):
        for dx in (-.784,.784):
            g.cyl((10.18+dx,y,.664),UP,.653,.121,k.iron,8)
        g.box((10.18,y,.421),(2.493,.253,.122),k.prim)
    g.finish()


def hoist(k):
    g = k.batch('Overhead travelling gear',base.root('BASE_P.L.Hammerhead'))
    y0 = JIB_Y
    x = TROLLEY_X
    # Shoes and roller trucks under the longitudinal H sections.
    g.box((x,0,.556),(2.104,3.232,.112),k.prim)
    for sign in (-1,1):
        y = sign*1.551
        g.box((x,y,.695),(2.27,.267,.437),k.russet)
        g.box((x,sign*.36,.48),(1.14,.203,.211),k.dull)
        for u in (-.716,.716):
            g.cyl((x+u,y,.873),Y,.367,.251,k.iron,14)
            g.cyl((x+u,y,.873),Y,.401,.122,k.ochre,12)
            g.box((x+u*.9,0,.391),(.139,3.422,.179),k.russet)
        for t in (-.206,.206):
            g.cyl((x+t,.17*sign,.539),Y,.091,.188,k.ochre,14)
            g.cyl((x+t,.22*sign,.547),Y,.117,.079,k.zinc)
        # Abraded strip and motor return rope, wholly inside the jib.
        g.box((-11.291,y0*sign,.562),(29.398,.126,.043),k.dull)
        g.box((-11.119,y0*sign,.544),(27.991,.085,.02),k.nickel)
        for u,h in ((-25.761,1.12),(-10.67,1.262),(-1.125,1.21)):
            g.cyl((u,1.182*sign,h),Y,.144,.224,k.ochre,12)
            g.box((u,1.572*sign,.947),(.386,.714,.509),k.prim)
        for a,b in ((-25.761,-10.67),(-10.67,-1.125)):
            g.pipe([(a+(b-a)*i/6,sign*1.181,1.382-.17*sin(pi*i/6)) for i in range(7)],
                   .021,k.iron,6)
        # End stop assembly and turned rail at the bullnose.
        g.box((-25.736,sign*1.434,.891),(.482,.854,.403),k.prim)
        g.box((-25.825,sign*.95,1.933),(.049,1.953,.064),k.ochre)
        g.beam((-25.917,sign*y0,.886),(-25.917,0,1.559),.076,.111,k.russet)
        g.box((-25.944,sign*1.8,.841),(.11,.604,.711),k.russet)
        # The hook is unloaded and seared under the cheeks.
        g.box((x,.22*sign,-1.631),(.478,.032,.296),k.ochre)
        g.cyl((x,.249*sign,-1.628),Y,.039,.105,k.iron,12)
        g.cyl((x,.27*sign,-1.63),Y,.024,.061,k.zinc,6,False)
    g.box((-25.89,0,.647),(.16,3.926,.161),k.oxide)
    g.cyl((x,0,-1.9),UP,.198,.126,k.iron,12)
    g.cyl((x,0,-2.006),UP,.07,.103,k.zinc,12)
    g.beam((x+.036,0,-2.122),(x+.294,0,-2.383),.034,.051,k.ochre)
    # Stays and a maintenance access under the mast heel.
    for y in (-1.93,1.93):
        g.beam((-1.77,y,.891),(.61,0,5.268),.116,.123,k.prim)
        g.beam((.36,0,5.26),(.28,y,.899),.124,.117,k.russet)
    g.cyl((0,0,5.236),UP,.122,.592,k.prim,14)
    g.cyl((0,0,5.387),UP,.243,.471,k.oxide,14)
    g.finish()


def hoist_line(k):
    # Preserve shared mast, retrieval line and sheave. Box its free axle end
    # and seat the upper end of the short return on an actual roller.
    g = k.batch('Retrieval fairlead')
    x,y,z = s.LUT_SHEAVE
    for sign in (-1,1):
        x = sign*.105
        g.beam((x,y,z),(x,SOUTH+.242,base.STEEL-.65),.068,.118,k.prim)
        g.beam((x,y+.273,z-.086),(x,SOUTH+.02,base.STEEL-.15),.064,.109,k.oxide)
        g.cyl((x,y,z),X,.116,.093,k.dull,10)
        g.cyl((x+sign*.073,y,z),X,.05,.067,k.ochre,6,False)
        g.box((x,21.435,119.793),(.084,.224,.61),k.prim)
    g.cyl((0.,21.43,119.99),X,.193,.164,k.ochre,16)
    g.cyl((0.,21.43,119.99),X,.307,.058,k.iron,10)
    g.box((0,21.462,119.49),(.481,.505,.148),k.dull)
    # Unloaded parking saddles at the 320-foot escape wire drum.
    x,y,z = -H, CY-1.1, L[15]
    for sign in (-1,1):
        g.box((x,y+sign*.379,z+1.067),(.246,.103,.822),k.russet)
        g.cyl((x,y+sign*.397,z+1.103),Y,.191,.149,k.dull,12)
    g.finish()

# --- Service bridges, facing -Y in kingpin space ------------------------


def bridge_lines(k):
    for i in CONNECTED:
        arm = base.lut('Arm'+str(i))
        end = arm['length']-1.59
        bottom = PIVOT_SHIFT[i-1]-1.012
        top = bottom+1.832
        pos,r,count = FITTINGS[i]
        g = k.batch('Arm %d lower services'%i, arm)
        # Lead-in steel and the protection with the cables snug against it.
        # Ends remain behind the throw of the carrier and short of its face.
        w = 1.042
        z = bottom+.483
        y = -1.36-(end-3)*pos
        g.box((w,y,z+.137),(.303,1.176,.783),k.russet)
        g.box((w+.142,y,z+.138),(.091,1.087,.561),k.oxide if i!=8 else k.aged)
        g.box((w,y,z+.539),(.487,1.342,.111),k.prim)
        g.box((w+.108,y,z-.211),(.226,1.221,.092),k.dull)
        for y0 in (y-.427,y+.427):
            g.box((w+.194,y0,z+.178),(.042,.067,.627),k.prim)
            for h in (-.076,.281):
                g.cyl((w+.231,y0,z+h),X,.061,.047,k.zinc,6,False)
        for j in range(count):
            a = z+j*.106
            g.pipe([(.83,-.579,a+.293),(w,-1.018,a),(w,-end+1.083,a),
                    (.859,-end+.308,a+.132)],.041 if j%2 else .053,
                   (k.iron,k.dark,k.dull,k.dark,k.iron)[j],8,.271,3)
        n = max(5,round(end/1.65))
        for j in range(1,n):
            t = -end*j/n
            g.box((w,t,z+.083),(.253,.093,.092),k.russet)
            g.box((w+.06,t,z+.119),(.044,.071,.514),k.oxide)
        # Two fill arms carry a pipe under the floor, arm 7 has a smaller
        # return at one side. Provide distinct offsets and rise to the gate.
        if i in CRYO:
            outside = 1.267 if i!=5 else 1.234
            z0 = bottom+(-.259 if i in (4,6) else .389)
            t0 = -(.796 if i==4 else 1.718)
            v = -end+(1.46 if i==7 else .823)
            z1 = z0+(.35 if i==4 else .61)
            g.pipe([(.674,-.308,bottom+.465),(outside,t0,z1),
                    (outside,t0-.527,z0),(outside,v+.631,z0),
                    (outside,v,z1),(.881,-end+.133,z+.53)],r,k.zinc if i==4 else k.iron if i!=5 else k.russet,
                    10,.366,4)
            for j in range(2,n-1):
                t = -end*j/n
                if not v+.91<t<t0-.58:
                    continue
                g.cyl((outside,t,z0),Y,.109,r+.033,k.prim if j%3 else k.zinc,10)
                g.beam((.934,t,bottom+.069),(outside,t,z0),.114,.111,k.russet)
            g.cyl((outside,v+1.132,z0),Y,.201,r+.067,k.dull,10)
            g.cyl((outside,v+1.125,z0),Y,.036,r+.076,k.iron,10)
        # Fitted deep, open-edged lower girder. In counterlight the
        # insulation and the dark tray above the beam separate.
        g.box((.952,-end*.5,bottom-.059),(.211,end,.218),
              (k.russet,k.oxide,k.prim,k.russet,k.aged)[i-4])
        for j in range(n+1):
            g.box((1.054,-end*j/n,bottom-.018),(.04,.167,.29),
                  k.russet if (j+i)%3 else k.aged)
        g.finish()


def rising_loops(k):
    for i in SIDE_LINES:
        arm = base.lut('Arm'+str(i))
        end = arm['length']-(3.27 if i==9 else 1.59)
        dz = PIVOT_SHIFT[i-1]
        top = dz+.82
        side = -1 if i==9 else 1
        # The near side of 9 faces east in park.
        x = side*(1.397 if i!=9 else 1.424)
        z = top+{4:.323,6:.173,7:.236,9:.146}[i]
        z1 = z+{4:1.514,6:1.174,7:1.349,9:1.418}[i]
        t = -{4:4.86,6:3.018,7:2.344,9:2.472}[i]
        y0 = -end+{4:2.893,6:1.762,7:3.18,9:.845}[i]
        r = {4:.164,6:.181,7:.127,9:.156}[i]
        g = k.batch('Arm %d transition'%i,arm)
        rise = {4:.848,6:1.218,7:.657,9:.632}[i]
        g.pipe([(side*.291,-.14,dz+1.258),(side*.291,-.14,z1),
                (x,-.974,z1),(x,t+.62,z1),(x,t,z),
                (x,y0,z),(x,y0-.667,z+rise),(x*.68,-end+.182,z+rise),
                (x*.55,-end+.041,top-.15)],r,k.lag if i in (4,9) else k.new if i==6 else k.lag,
               12,.401,4)
        for j in range(2,round(end)-1,2):
            u = -j-.29
            if not y0+.34 < u < t-.08:
                continue
            g.cyl((x,u,z),Y,.074,r+.026,k.zinc,12)
            g.beam((x,u,z-.075),(side*.928,u,top-.383),.099,.104,k.prim)
            g.beam((x,u,z-.077),(side*.928,u,top),.064,.064,k.oxide)
        if i!=9:
            # A heavier saddle at the rise, and removable jackets held
            # off the flared rim of the elbow by black compression rings.
            g.beam((x,y0+.11,z-.102),(side*.928,y0+.11,top-.238),.159,.131,k.prim)
            g.cyl((x,y0+.252,z),Y,.201,r+.059,k.zinc,10)
            g.cyl((x,y0+.258,z),Y,.072,r+.064,k.iron,10)
            g.cyl((x,t+.98,z1),Y,.376,r+.026,k.old,10)
            g.beam((x,t+.916,z1-r),(side*.928,t+.916,top),.078,.079,k.prim)
        for u in (t+.981,):
            g.cyl((x,u,z1),Y,.158,r+.038,k.dull,12)
            g.cyl((x,u,z1),Y,.058,r+.046,k.zinc,12)
        g.box((side*.218,-.133,dz+1.413),(.418,.337,.497),k.prim)
        g.finish()


def bridge_gates(k):
    for i in CONNECTED:
        arm = base.lut('Arm'+str(i))
        end = arm['length']-1.59
        bottom = PIVOT_SHIFT[i-1]-1.012
        top = bottom+1.832
        g = k.batch('Gate %d'%i,arm)
        # Folding grating, the raised guards above and a bank of wiring
        # beneath. No part of this frame follows the release plate.
        z = bottom+.211
        for side in (-1,1):
            x = side*.848
            g.box((x,-end-.223,z),(.139,.436,.137),k.oxide)
            g.box((x,-end-.35,bottom+.733),(.122,.151,.722),k.russet)
            if i in (4,8):
                dx = side*1.078
                g.pipe([(dx,-end+1.128,top-.286),(dx,-end+1.128,top+.67),
                        (dx,-end-.282,top+.67),(dx,-end-.282,top-.314)],
                       .044,k.ochre,8,.186,3)
                g.box((dx,-end-.258,top-.066),(.317,.136,.174),k.russet)
                g.box((dx,-end+1.119,top-.066),(.317,.136,.174),k.russet)
                for j in range(2):
                    g.pipe([(.935*side,-end-.186,top-.276+j*.186),
                            (dx,-end-.151,top+.329+j*.168),
                            (dx,-end+1.108,top+.329+j*.168)],.029,k.ochre,8,.124,3)
        # Offset elbows to the seated manifold on the bridge side.
        for j in range(STEPS_TO_GATE[i]):
            x = .387-.2*j
            h = bottom-.322-j*.032
            g.pipe([(x,-end+2.88,bottom-.164),(x,-end+2.536,h),
                    (x,-end+.402,h),(x,-end+.077,bottom+.011)],.069,
                   k.dull if j%2 else k.iron,8,.19)
        if i in (5,8):
            w = .669
            y = -end+.738
            g.box((w,y,top+.209),(.376,.817,.441),k.russet)
            g.box((w,y,top+.421),(.511,.838,.079),k.oxide)
            for j in range(3):
                g.cyl((w,y+.167*j-.128,top+.511),UP,.147,.065,k.iron,8)
        g.finish()


def white_room(k):
    # L13 and L23 show a recessed seal, overhead cooling lines, tiebacks
    # and a step under the sill.
    arm = base.lut('Arm9')
    yc = -arm['length']+1.66
    y = yc-.20
    g = k.batch('Crew access trim',arm)
    g.box((-1.727,y,-1.349),(1.036,2.488,.126),k.dull)
    g.box((-2.224,y,-1.304),(.307,2.676,.147),k.lag)
    for side in (-1,1):
        v = y+side*1.024
        g.box((-1.881,v,1.424),(.861,.104,.089),k.lag)
        g.box((-1.983,v,1.327),(.606,.156,.126),k.dull)
        g.beam((-2.261,v,1.303),(-2.086,v,.794),.096,.082,k.zinc)
        g.beam((-2.261,v,-1.247),(-1.367,v,-1.497),.089,.097,k.zinc)
        for j in range(6):
            g.box((-2.248,v-.048*side,-.731+j*.322),(.089,.141,.061),k.zinc)
        # Accordion surround, weathered folded canvas over return struts.
        for h in (-.86,.914):
            g.box((-1.903,v-.029*side,h),(.573,.163,.081),k.dull)
        for j in range(4):
            g.box((-1.757-j*.114,v,.022),(.081,.091+(.05 if j%2 else 0),1.94),
                  k.lag if j%2 else k.dull)
        g.cyl((-2.217,y+side*.76,1.466),Y,.246,.144,k.zinc,10)
    g.box((-1.904,y,1.452),(.677,2.344,.142),k.new)
    g.box((-.609,yc+.292,1.605),(.892,1.08,.247),k.dull)
    for j in range(3):
        x = -.295-j*.25
        g.pipe([(x,yc+.702,1.563),(x,yc+.643,1.873+j*.087),
                (x-.06,yc-.872,1.873+j*.087),(-1.18,yc-1.121,1.573),
                (-1.18,yc-1.351,1.414)],.067,k.lag if j!=1 else k.zinc,10,.24)
    for h in (-1.291,1.34):
        g.box((0,yc+1.977,h),(3.175,.083,.082),k.dull)
    g.finish()

# --- East and south sides of the shaft ----------------------------------

# Short open stairs to process cabinets. The continuous pair of return
# flights is inside the west opening of the shared tower.


def east_steps(k):
    g = k.batch('Cabinet access steps')
    for i in SERVICE_FLIGHTS:
        # Land at the service side of each enclosure, clear of its louvers.
        side = 1 if i%2 else -1
        run = 3.386+.217*(i%3)
        x = H-.424
        top = CY+(4.432 if side>0 else .485)
        bottom = top-side*run
        z = L[i]+.038
        rise = 2.53
        u = top+side*.406
        g.box((x-.41,u,z+rise-.079),(1.624,.883,.138),k.dull)
        for dx in (-.316,.317):
            a = x+dx
            g.beam((a,bottom,z-.031),(a,top,z+rise-.051),.096,.139,k.zinc)
            g.beam((a,bottom,z+.923),(a,top,z+rise+.914),.049,.054,k.zinc)
            g.beam((a,top,z+rise+.914),(a,u+.39*side,z+rise+.914),.041,.054,k.zinc)
            g.box((a,u,z+rise*.5),(.091,.127,rise),k.prim)
            g.box((a,u+.39*side,z+rise+.44),(.058,.058,.956),k.russet)
            for j in (0,5,10,SERVICE_TREADS):
                b = bottom+(top-bottom)*j/SERVICE_TREADS
                g.box((a,b,z+.435+rise*j/SERVICE_TREADS),(.048,.053,1.02),k.russet)
        g.box((x-.398,u+side*.39,z+rise+.914),(1.516,.053,.053),k.zinc)
        for j in range(SERVICE_TREADS):
            b = bottom+side*run*(j+.5)/SERVICE_TREADS
            h = z+rise*(j+1)/SERVICE_TREADS
            g.box((x,b,h),(.734,.266,.064),k.lag if j%6 else k.zinc)
            g.box((x,b-side*.125,h-.014),(.693,.052,.104),k.lag)
        # Junction cabinet with two conduits at the top of the flight.
        g.box((x-1.033,u,z+rise+.548),(.342,.581,1.118),k.blue)
        g.box((x-.861,u,z+rise+.492),(.051,.514,.929),k.dull)
        for dt in (-.121,.121):
            g.pipe([(x-1.07,u+dt,z+rise+1.036),
                    (x-1.07,u+dt,z+rise+1.473),(x-1.515,u+dt,z+rise+1.856),
                    (x-1.515,u+dt,L[i+1]-.158)],.049,k.zinc if dt>0 else k.iron,8,.139,2)
    g.finish()


def ductwork(k):
    """Inboard returns against the left row of pipes. Gaps matter: the
    steel should silhouette against sky at the upper machine and stair bays.
    """
    g = k.batch('South services')
    for i in DUCT_BANKS:
        z = L[i]
        h = L[i+1]-z
        cx,cy = (-4.72 if i%3 else -3.718),CY-3.518
        w = k.rng.uniform(.986,1.617)
        # Packed banks of metal ducts, relief boxes and slipped couplings.
        v = h*k.rng.uniform(.37,.58)
        g.box((cx,cy,z+v/2),(w,.917,v),k.iron if i%4 else k.blue)
        g.box((cx,cy,z+v),(w+.151,1.094,.177),k.dull)
        for x in (cx-.29*w,cx+.259*w):
            g.cyl((x,cy,z+v+.157),UP,.28,.259,k.prim)
            g.pipe([(x,cy,z+v+.093),(x,cy,z+h-1.189),(x,cy+.872,z+h-.629),
                    (x,cy+.906,z+h-.113)],.201,k.iron if i%3 else k.dull,8,.263,2)
            for dz in (1.346,1.119):
                g.cyl((x,cy,z+h-dz),UP,.093,.236,k.dull,8)
        if i not in (7,13):
            g.box((cx-.87,cy+.17,z+1.454),(.617,.989,2.934),k.blue)
        # Two-tier valve trays and a service return.
        x0,y0 = -5.27,SOUTH+.64
        g.box((x0,y0,z+1.202),(.731,.384,2.36),k.iron if i not in (5,13) else k.dull)
        g.box((x0,y0-.191,z+1.38),(.621,.063,1.451),k.blue)
        for j in range(4):
            g.box((x0,y0-.241,z+.757+j*.29),(.496,.073,.111),k.iron)
        g.pipe([(x0,y0,z+2.209),(x0,y0,z+2.724),(x0-.601,y0,z+3.001),
                (x0-.601,y0,z+h-.121)],.089,k.dull,8,.194)
    g.finish()


def distribution(k):
    g = k.batch('Switchgear and supply')
    for i in DISTRIBUTION_PANELS:
        z = L[i]
        x = -2.04 if i%3 else -2.641
        y = SOUTH+.462
        w = k.rng.uniform(1.327,2.318)
        h = k.rng.uniform(1.104,2.194)
        mat = k.dull if i in (5,13) else k.blue
        # A bank of shallow corrugated panels between service chases.
        g.box((x,y,z+h/2-.006),(w,.493,h+.012),mat)
        g.box((x,y,z+h+.043),(w+.043,.595,.086),k.iron)
        for j in range(1,int(w/.221)):
            g.box((x-w*.5+.221*j,y-.26,z+h/2),(.057,.039,h-.141),k.iron)
        for sgn in (-1,1):
            u = x+sgn*.378*w
            g.box((u,y-.259,z+h*.665),(.225,.083,.307),k.zinc if i%3 else k.prim)
            g.pipe([(u,y,z+h),(u,y,z+h+.424),(u+sgn*.194,y,z+h+.693),
                    (u+sgn*.194,y,L[i+1]-.141)],.061 if i%3 else .108,k.iron,8,.22)
        if i in (5,8,13):
            for j in range(4):
                a = x-w*.28+.317*j
                g.cyl((a,y+.467,z+2.216),UP,4.417,.107,k.dull,8)
                g.cyl((a,y+.467,z+4.499),UP,.298,.146,k.iron,8)
                g.pipe([(a,y+.467,z+4.44),(a,y+.467,z+4.802),
                        (a,y+.967,z+5.043),(a,y+.967,L[i+1]-.136)],.095,k.zinc,8,.106,2)
    g.finish()


def perches(k):
    """Existing L11 camera ledges. Weather hoods, driving motors, tie rods
    and mesh toe guards. The small white heads are optical, never lights.
    """
    g = k.batch('Camera shields')
    for i in CAMERA_BAYS:
        h = L[i+1]
        for sign in (-1,1):
            if sign>0 and i==14: continue
            x = sign*6.06
            y = CY-5.73
            z = h-.14
            # Perimeter toe protection. Leave a hand-sized gap at the ends.
            for b in (y-.777,y+.777):
                g.box((x+sign*.969,b,z+.159),(1.83,.07,.281),k.russet)
                g.box((x+sign*1.071,b,h+.494),(.049,.056,1.081),k.oxide)
                g.beam((x+sign*1.73,b,h-.217),(x,b,h-.682),.066,.061,k.prim)
                if sign==-1 or i in (7,10):
                    g.beam((x+sign*1.814,b,h),(x,b,h+1.873),.057,.047,k.prim)
            g.box((x+sign*1.901,y,z+.157),(.086,1.592,.352),k.russet)
            for t in range(6):
                g.box((x+sign*1.889,y-.626+t*.251,h+.539),(.039,.038,1.015),k.russet)
            # Small motor under the head and a junction box on the steel.
            a = x+sign*1.42
            b = CY-5.87
            g.cyl((a,b,h+1.014),UP,.28,.19,k.dull,8)
            g.box((a,b-.085,h+1.478),(.483,.817,.082),k.lag)
            g.box((x+sign*.438,y+.461,h+.525),(.521,.338,1.062),k.blue)
            if (sign,i) in CAMERA_TWINS:
                bx = x+sign*.702
                g.cyl((bx,b,h+.736),UP,1.489,.071,k.zinc,8)
                g.box((bx,b,h+1.61),(.437,.654,.376),k.lag)
                g.cyl((bx,b-.374,h+1.622),Y,.147,.117,k.dark,8)
                g.pipe([(bx,b+.146,h+1.53),(bx,b+.312,h+1.193),
                        (bx,b+.433,h+.877)],.044,k.dark,6,.113)
    g.finish()


def machine_house(k):
    """Upper headgear, under the crane, leaving sky on the 360 ft bay."""
    g = k.batch('Hoistway heads')
    z = L[16]
    for sign in (-1,1):
        x = sign*1.23
        g.box((x,CY+1.68,z+2.048),(2.332,3.262,.18),k.iron)
        for dx in (-.733,.733):
            a = x+dx
            g.box((a,CY+1.637,z+2.343),(.127,2.248,.669),k.prim)
            g.cyl((a,CY+1.816,z+2.723),X,.216,.713,k.dull,12)
        g.cyl((x,CY+1.816,z+2.723),X,1.94,.245,k.iron,12)
        g.cyl((x,CY+1.816,z+2.723),X,.988,.563,k.prim,12)
        g.box((x,CY-.047,z+.837),(1.817,.279,1.604),k.blue)
        for j in range(6):
            g.box((x,CY-.213,z+.348+j*.19),(1.711,.074,.056),k.iron)
        # Ribbed cover and projecting sheave guards, with a walkway between.
        g.box((x,CY+1.697,z+3.608),(2.39,3.384,.126),k.dull)
        for y in (CY+.94,CY+2.377):
            for dx in (-1.066,1.066):
                g.box((x+dx,y,z+2.722),(.121,.146,1.779),k.iron)
    g.finish()

# --- Splayed bays. The inclined bank of pipes can be seen particularly
# well along the near edge of the structure in the rollout aerial L06.


def flare_runs(k):
    g = k.batch('Inclined services')
    z0 = L[4]-.39

    def bank(z,j):
        dx = (.58,.56,.581,.702,.581,.702)[j]
        return Vector((span(z)[0]+dx,CY+CHUTE_OFFSETS[j][0],z))

    for j,(offset,r,material) in enumerate(CHUTE_OFFSETS):
        foot = bank(5.652,j)
        plate = Vector((15.479-.42*(j%3),foot.y,base.DECK+.34))
        head = Vector((H+(.58 if j==0 else .56),CY+offset,z0))
        if j<2:
            top = [head]
        else:
            a = H+.4+.151*(j%2)
            h = base.DECK+31.1
            top = [(a,CY+offset,h),(a+.284,CY+offset,h),(a+.284,CY+offset,h-.478)]
        path = [plate,(plate.x,plate.y,3.914),(foot.x-.075,foot.y,4.717),
                foot,bank(32.24,j),*reversed(top)]
        mat = getattr(k,material)
        g.pipe(path,r,mat,12,.482,5)
        g.cyl(plate,UP,.267,r+.061,k.iron)
        g.cyl(plate+UP*.146,UP,.107,r+.079,k.zinc)
        g.box((plate.x,plate.y,base.DECK+.109),(.653,.448,.217),k.iron)
        axis = (bank(27,j)-bank(8,j)).normalized()
        for i,z in enumerate(CLAMP_SECTIONS):
            v = bank(z,j)
            if i==5:v.x-=.013
            g.cyl(v,axis,.213,r+.052,k.iron,10)
            g.cyl(v+axis*.115,axis,.087,r+.061,k.zinc if (i+j)%3 else k.prim,10)
            if z<31:
                g.cyl(v+axis*1.079,axis,.072,r+.013,k.dull,10)
                g.cyl(v+axis*2.867,axis,.052,r+.014,k.zinc,10)
    # The load goes back to the edge beam. Short intermediate braces below.
    for i,z in enumerate(CLAMP_SECTIONS):
        w = span(z)[0]
        mat = k.iron if i<2 else k.prim
        g.box((w+.352,CY-.163,z),(.977,.223,.284),mat)
        g.box((w+.819,CY-1.371,z),(.142,2.671,.186),mat)
        g.box((w+.325,CY-2.617,z),(.917,.163,.173),mat)
        g.beam((w-.177,CY-.036,z-.734),(w+.671,CY-.189,z),.143,.135,mat)
        g.box((w+.843,CY-1.371,z-.11),(.116,2.772,.047),k.russet if i else k.dull)
        if i in (1,3,4):
            g.beam((w+.071,CY-2.622,z),(w+.214,CY-2.627,z-1.091),.12,.148,mat)
        else:
            g.box((w+.312,CY-1.359,z),(.112,2.356,.096),mat)
    g.finish()


def shoes(k):
    g = k.batch('Shoe jackets')
    for sx in (-1,1):
        for sy in (-1,1):
            def corner(z):
                w,d=span(z)
                return Vector((w*sx,CY+d*sy,z))
            a = corner(base.DECK)
            foot = corner(base.DECK+.317)
            m = (corner(L[4])-a).normalized()
            # Side cheeks fitted to the battered column between splice pads.
            v = m.cross(UP).normalized()
            normal = m.cross(v).normalized()
            for i,mname in enumerate(LEG_COLORS):
                mat = getattr(k,mname)
                low = corner(L[i]+(.844 if not i else .195))
                high = corner(L[i+1]-.395)
                for side in (-1,1):
                    offset = normal*(side*.365)
                    g.beam(low+offset,high+offset,.827,.076,mat)
                    if i in (1,3):
                        g.beam(low+offset+v*.314,high+offset+v*.314,.108,.095,
                               k.aged if sx>0 else k.russet)
                for t in (0.,.92):
                    center = low.lerp(high,t)
                    if i==0 and t==0.:center+=m*.234
                    g.beam(center-m*.12,center+m*.149,.935,.861,
                           mat if t else k.prim if i else k.dull)
                    g.beam(center+m*.127,center+m*.188,.954,.884,
                           k.russet if i else k.iron)
            # Scuffed lower protection plates and anchor hardware.
            lip = corner(base.DECK+.762)
            g.beam(lip,lip+m*.985,.891,.825,k.dull if sy<0 else k.zinc)
            g.box((foot.x-.158*sx,foot.y,foot.z+.051),(.982,.983,.203),k.iron)
            g.beam(foot-X*(sx*.284),lip+m*.532,.676,.531,k.dull)
            for sign in (-1,1):
                for j in range(BOOT_BOLTS):
                    o = lip+m*(.253+j*.257)+normal*.409+v*sign*.261
                    g.cyl(o,normal,.078,.067,k.iron,6,False)
                g.beam(foot-X*(sx*.464)+Y*sign*.359,lip+m*.31+Y*sign*.277,
                       .144,.121,k.dull)
            # A deep knee at the point where the flare straightens.
            c = corner(L[4])
            g.box(c+UP*.095,(.826,.819,1.092),k.russet)
            g.beam(c-UP*.946-X*(sx*1.231),c+UP*.318,.292,.291,k.prim)
            g.beam(c-UP*.946-Y*(sy*1.308),c+UP*.274,.233,.235,k.oxide)
    g.finish()


def gusset(g,corner,run,normal,outline,thickness,mat):
    # Ordered plate profile, flipped where necessary to keep normals out.
    a,b = [],[]
    for u,v in outline:
        p = corner+u*run+v*UP
        a.append(p)
        b.append(p+normal*thickness)
    area = sum(u*t-v*s for (u,v),(s,t) in zip(outline,outline[1:]+outline[:1]))
    if area*run.cross(UP).dot(normal)<0:
        a.reverse()
        b.reverse()
    g.sweep((a,b),mat)


def gusset_plates(k):
    g = k.batch('Connection plates')
    # The rectilinear upper bays carry deeper webs than the flared legs.
    for i in range(4,len(L)):
        a = L[i]
        for sign in (-1,1):
            for front in (True,False):
                n = -Y if front else X
                tangent = (-X if front else -Y)*sign
                p = Vector((sign*H,SOUTH,a) if front else (H,CY+sign*H,a))
                mat = (k.russet,k.prim,k.russet,k.oxide)[(i+sign+int(front))%4]
                # Knee on the lower side of the floor beam.
                gusset(g,p+n*.184,tangent,n,[(.04,-.161),(.04,-1.271),
                    (.261,-1.271),(0.925,-.537),(0.925,-.161)],.049,mat)
                if i<len(L)-1:
                    gusset(g,p+n*.169,tangent,n,[(0.,-.18),(.94,-.18),
                        (.94,.189),(.497,.668),(.247,.668),(0.,.498)],.053,mat)
                for u,v in ((.385,-.985),(.73,-.583),(.741,.074),(.444,.421)):
                    if v>0 and i==len(L)-1: continue
                    g.cyl(p+tangent*u+UP*v+n*.25,n,.074,.054,
                          k.prim if v>0 else k.russet,6,False)
                # Web clip at the chevron apex.
                c = p+H*tangent+n*.174
                gusset(g,c,tangent,n,[(0.,-.261),(.722,-.261),(.722,-.494),
                    (.271,-.938),(0.,-.938)],.049,k.prim if i%3 else k.russet)
                for u,v in ((.242,-.71),(.556,-.444)):
                    g.cyl(c+tangent*u+UP*v+n*.047,n,.081,.048,k.iron,6,False)
                # Ends of the rolled flange, at non-uniform splice locations.
                if i%4==0:
                    for j in (1.41,2.82,4.23):
                        g.box(p+tangent*j-UP*.346+n*.144,
                              (.116,.142,.493) if front else (.14,.119,.493),k.prim)
    g.finish()

# --- Service lead under parked access-arm saddle ------------------------


def service_lead(k):
    """Short loop between the limit switch and fixed conduit. Everything
    lives on the same side of the kingpin. Both saddles stay fixed.
    """
    x,y,h = PIVOT3
    g = k.batch('Instrument lead',bevel=.0016)
    pts = []
    for j,t in enumerate(TAIL_ANCHORS):
        p = Vector((x-.311,y+t,h-1.317-(t-.518)*.355))
        if j:
            # The inboard gland is clear of the packed flange bolts on
            # a projecting angle. The near gland bolts to the drop itself.
            a = p-X*TAIL_OUTSET
            g.beam(a+X*.103,p+X*.133,.089,.084,k.prim)
            g.beam(a+X*.166,p+X*.132+UP*.137,.067,.049,k.russet)
            p = a
        g.box(p+X*.111,(.055,.154,.182),k.prim)
        g.box(p+X*.034,(.136,.131,.149),k.dull if j else k.iron)
        g.box(p-X*.034,(.022,.153,.168),k.iron if j else k.dull)
        for sign in (-1,1):
            for a in (-1,1):
                hex_head(g,p-X*.045+Y*(a*.051)+UP*(.059*sign),-X,
                         .009,k.zinc,None,.004,8)
        # The switch housing ends in an angled cable gland. Align each
        # strain relief to the tangent the loop has on that side.
        sign = 1 if j==0 else -1
        slope = TAIL_OUTSET/(TAIL_ANCHORS[1]-TAIL_ANCHORS[0])
        axis = ((Y-X*slope)*sign-UP*(1.061 if j==0 else .294)).normalized()
        q = p-UP*.018
        q.z -= .036 if not j else 0.
        g.cyl(q+axis*.079,axis,.081,.044,k.iron,14)
        g.cyl(q+axis*.115,axis,.029,.048,k.dull,8,False)
        g.cyl(q+axis*.147,axis,.058,.028,k.dark,14)
        for i in range(4):
            g.cyl(q+axis*(.139+.013*i),axis,.006,.032-.002*i,k.iron,14)
        pts.append(q+axis*.167)
    ob = sim.hang('TOWER_Switch lead',*pts,sag=TAIL_SAG,radius=TAIL_RADIUS,
                  sway_deg=TAIL_SWAY,frames_per_swing=TAIL_PERIOD,kink=.0012,
                  seed=SEED+650,material=k.dark,collection=k.collection)
    ob.parent = k.root
    ob.data.use_fill_caps = False
    g.finish()

# --- Contact wear at the exposed landing --------------------------------

# Heights on the front uprights of the guard rail. The scrapings follow
# the small flats of the rolled tube, with the longest on the walking side.


def hand_wear(k):
    g = k.batch('Landing rail wear')
    x,y,z = PIVOT2
    rng = random.Random(SEED+47)
    def ring_point(i):
        a = i*tau/16
        return (X*cos(a)+Y*sin(a))*.031
    for side,offset,w,bearing in WORN_AREAS:
        p = Vector((x+side*.8,y+1.117,z-.831+offset))
        for row in range(-2,3):
            v = bearing+row
            low,high = ring_point(v),ring_point(v+1)
            normal = (low+high).normalized()
            for part in range(rng.randint(2,5)):
                a = rng.uniform(-.43,.25)
                b = min(a+rng.uniform(.09,.65),.47)
                start = p+low.lerp(high,rng.uniform(.26,.74))
                r = rng.uniform(.00214,.00451)
                axis = (high-low).normalized()
                slip = rng.uniform(-.002,.002)
                def edge(t,u):
                    return start+UP*(w*t)+axis*(slip*t+r*u)
                line = [edge(a,.05),edge(a+.14*(b-a),1.),edge(b-.22*(b-a),.69),
                        edge(b,0.),edge(b-.27*(b-a),-.49),edge(a+.18*(b-a),-.72)]
                if (line[1]-line[0]).cross(line[2]-line[1]).dot(normal)<0:
                    line.reverse()
                amount = .00074+part*.00023
                g.sweep(([v-normal*.0011 for v in line],
                         [v+normal*amount for v in line]),
                        rng.choice((k.prim,k.dull,k.nickel,k.zinc,k.zinc)))
    g.finish()


def stub_shoes(k):
    """The socket cut into the upper face of the box beam has a doubler
    and a lock plate. Dark fall lines under the threaded ends."""
    x,y,z = PIVOT2
    g = k.batch('No 2 socket shoes',bevel=.0012)
    run = k.batch('Oil below lock plates')
    brown = k.paint('Bleed under nut','632B1D',.32,.343,29.,.36)
    rng = random.Random(SEED+116)
    for side,dx,dy in ((-1,-.349,1.108),(1,.296,.561)):
        a = x+side*.435
        b = y+dy
        # A lapped angle over the beam. Stop at the shear web.
        g.box((x+dx,b,z+1.248),(.308,.354,.027),k.russet)
        g.box((x+dx,b,z+1.266),(.292,.336,.014),k.prim)
        g.cyl((x+dx,b,z+1.277),UP,.015,.138,k.iron,32)
        g.cyl((x+dx,b,z+1.291),UP,.017,.129,k.oil,32)
        for ds in (-1,1):
            for t in (-1,1):
                hex_head(g,(x+dx+.113*t,b+.133*ds,z+1.272),UP,.019,
                         k.dull,k.iron,.005,10)
        if side==1:
            continue
        a -= .027
        g.box((a+.013,b,z+1.137),(.032,.354,.221),k.oxide)
        # Shear key behind the heading of the cover.
        g.box((a-.011,b,z+1.241),(.038,.323,.033),k.prim)
        for t in (-1,1):
            g.box((a-.012,b+.164*t,z+1.134),(.022,.023,.207),k.russet)
            for dz in (1.184,1.078):
                c = Vector((a-.003,b+.109*t,z+dz))
                seat = k.zinc if t>0 and dz>1.1 else k.dull
                hex_head(g,c,-X,.019,k.dull if dz==1.078 else k.iron,seat,.007)
                for j in range(3):
                    p = c+Y*rng.uniform(-.017,.017)
                    w = rng.uniform(.0026,.009)
                    h = rng.uniform(.027,.087) if dz>1.1 else rng.uniform(.022,.05)
                    outline = [(-w,.0),(w,0.),(.611*w,-h*.49),
                               (-w*.15,-h),(-w*.63,-h*.88),(-w*.35,-h*.62)]
                    gusset(run,p+X*.0014,Y,-X,outline,.00189+.00014*j,
                           brown if j!=1 else k.prim)
        g.box((a+.011,b,z+1.014),(.035,.348,.025),k.russet)
    g.finish()
    run.finish()

# --- In the shadow behind the southern chevrons --------------------------

# Leave gaps, especially between the large masses. A service rack at each
# storey would obscure the change in scale between 30 ft and 20 ft bays.


def south_chase(k):
    g = k.batch('Utility chase')
    # The first pair bends through the west web. Tees are inboard of
    # the column. The upper corner gets a much thinner secondary bundle.
    for low,high in FEED_CHASES:
        x0,y = -H+.613,SOUTH+1.065
        for j in range(3 if low!=10 else 2):
            x = x0+.245*j
            lo,hi = L[low],L[high]
            r = (.116,.089,.098)[j]
            g.pipe([(x-.82,y,lo-.324),(x,y,lo-.324),
                    (x,y,hi-1.662+j*.311),(x,y+.601,hi-1.079+j*.278),
                    (x,y+1.418,hi-1.079+j*.278),(x,y+1.418,hi-.141)],r,
                   k.iron if j<2 else k.dull,10,.25)
        for i in range(low,high):
            z = L[i]
            for dz in (.611,2.932,4.122):
                g.box((x0+.255,y-.124,z+dz),(.821,.073,.136),k.prim)
                g.box((x0+.255,y+.12,z+dz),(.998,.107,.134),k.iron)
                g.box((x0-.272,y+.023,z+dz),(.111,.454,.136),k.dull)
                g.box((x0-.254,y-.531,z+dz),(.109,1.254,.089),k.iron)
            if i%3:
                g.box((x0+.213,y+.155,z+.994),(.875,.285,1.928),k.iron)
                g.box((x0+.21,y-.086,z+.987),(.673,.211,1.536),k.blue)
                for j in range(6):
                    g.box((x0+.212,y-.199,z+.646+.136*j),(.681,.047,.064),k.iron)
    # Relays behind the pair of riser banks. This leaves a clear passage to
    # the lift doors, including space for the outward swing of a panel.
    for i,x,w,h in SWITCH_BANKS:
        z,y = L[i],CY-3.448
        g.box((x,y,z+.073),(w+.152,.983,.152),k.prim)
        g.box((x,y,z+h/2+.133),(w,.743,h),k.iron if i!=10 else k.blue)
        g.box((x,y,z+h+.182),(w+.124,.926,.108),k.dull)
        for j in (0,1,2):
            a = x+(j-1)*w/3
            g.box((a,y-.396,z+h*.49+.11),(w/3-.046,.052,h-.179),
                  k.dull if j==2 and i in (7,12) else k.iron)
            g.box((a+.072,y-.435,z+h*.522),(.331,.047,.193),k.prim)
        for j in range(3 if i%2 else 2):
            a = x+.296*j-w*.33
            b = y+.058
            top = z+h+.214
            g.cyl((a,b,top+.094),UP,.215,.161,k.dull,10)
            g.pipe([(a,b,top+.067),(a,b,top+.414),(a+.362,b,top+.728),
                    (a+.362,b,L[i+1]-.173)],.13 if j!=1 else .105,
                   k.iron if j!=2 else k.dull,8,.179,3)
    g.finish()


def high_stairs(k):
    # Stair from the top landing to the level of the drum covers. The
    # second short flight reaches the rotary drive panels under the jib.
    g = k.batch('Machine access')
    for i,side,rise,n in UPPER_RUNS:
        y = CY-2.893 if i==16 else CY-3.321
        z = L[i]
        run = .264*n
        top = 1.112*side
        bottom = top-run*side
        for sign in (-1,1):
            b = y+.551*sign
            g.beam((bottom,b,z-.02),(top,b,z+rise-.04),.074,.193,k.prim)
            for h in (.512,1.031):
                g.beam((bottom,b,z+h),(top,b,z+rise+h),.048,.055,k.zinc)
                g.beam((top,b,z+rise+h),(top+side*1.58,b,z+rise+h),.045,.049,k.zinc)
            for j in (0,4,8,12,n):
                x = bottom+side*j*.264
                g.box((x,b,z+rise*j/n+.492),(.053,.053,1.08),k.oxide)
            g.box((top+side*1.561,b,z+.5*rise+.529),(.109,.123,rise+1.06),k.russet)
            g.box((top+side*.807,b,z+rise-.134),(1.74,.116,.231),k.oxide)
            g.beam((top+side*1.56,b,z+rise-.94),(top,b,z+rise-.136),.086,.103,k.russet)
        for j in range(n):
            a = bottom+side*(j+.5)*.264
            h = z+rise*(j+1)/n
            g.box((a,y,h-.036),(.272,1.101,.062),k.dull)
            g.box((a-.134*side,y,h-.032),(.056,1.115,.073),k.old)
        x = top+side*1.894
        h = z+rise
        g.box((top+side*1.358,y,h-.077),(2.778,1.137,.139),k.dull)
        g.box((x,y,h+1.103),(.641,1.366,2.248),k.blue)
        g.box((x,y,h+2.22),(.72,1.421,.131),k.iron)
        for j in range(7):
            g.box((x,y-.68,h+.51+.113*j),(.585,.068,.044),k.zinc)
        for sgn in (-1,1):
            g.box((x+side*.285,y+sgn*.439,z+rise*.5),(.101,.117,rise),k.prim)
            g.pipe([(x,y+.432*sgn,h+2.218),(x,y+.432*sgn,h+2.471),
                    (x+.368*side,y+.432*sgn,L[i+1]-.492),
                    (x+.368*side,y+.432*sgn,L[i+1]-.132)],.066,k.dull,8,.106,2)
    g.finish()


def turning_gear(k):
    # The crane bears on the roof steel, with equipment close inboard.
    g = k.batch('Slew gear and cabinet')
    z = base.STEEL
    y = CY+.18
    g.cyl((0,y,z-.899),UP,.617,1.569,k.iron,18)
    g.cyl((0,y,z-.611),UP,.195,1.741,k.prim,20)
    g.cyl((0,y,z-.303),UP,.449,1.313,k.iron,20)
    g.cyl((0,y,z-1.216),UP,.174,.942,k.prim,16)
    for sgn in (-1,1):
        a = sgn*1.11
        g.box((a,y,z-1.321),(.187,3.771,.31),k.russet)
        for side in (-1,1):
            g.beam((a,y+side*1.251,z-1.302),(a,y+side*2.856,z-.127),
                   .172,.206,k.prim)
        # Gate motor and drive below its panel. One housing is newer.
        x = sgn*2.151
        g.box((x,y+.136,z-1.099),(1.261,2.142,1.907),k.iron)
        g.box((x+.652*sgn,y+.135,z-1.104),(.071,1.917,1.66),
              k.blue if sgn==1 else k.dull)
        for j in range(5):
            g.box((x+.694*sgn,y-.13,z-1.636+.133*j),(.053,1.227,.061),k.dull)
        g.cyl((x,y-.437,z-2.338),UP,.626,.426,k.prim,12)
        g.cyl((x,y-.437,z-2.657),UP,.12,.465,k.iron,12)
        for dy in (.26,.54):
            g.pipe([(x,y+dy,z-1.827),(x,y+dy,z-2.349),(a*.589,y+dy,z-2.349),
                    (a*.589,y+dy,z-1.242)],.068,k.iron,8,.211,2)
    g.finish()

# --- Outboard crew room and pump access ---------------------------------


def crew_seal(k):
    """L13. Light-coloured return inside the dark pleats. Set the lip
    back inside the bellows so the reveal still reads from across water.
    """
    a = base.lut('Arm9')
    y = -a['length']+1.46
    g = k.batch('Crew room seal',a)
    # Soft folded sides turning in around the actual, recessed inner panel.
    for side in (-1,1):
        v = y+side*.67
        g.box((-1.462,v,.026),(.143,.42,1.735),k.lag)
        g.box((-1.584,v,.026),(.147,.448,1.731),k.old)
        for j in range(4):
            b = y+side*(.498+.088*j)
            g.box((-1.717,b,.034),(.15,.114,1.713),k.lag if j!=1 else k.old)
            g.box((-1.798,b,.037),(.053,.047,1.714),k.new)
        b = y+side*.391
        g.pipe([(-1.811,b,.712),(-1.811,b,-.676),(-1.811,y,-.676)],
               .071,k.zinc,8,.152,3)
        g.box((-1.658,y,side*.72),(.269,1.128,.286),k.lag)
        g.box((-1.621,y+side*.456,.034),(.397,.127,1.451),k.lag)
        # A pair of small dark rollers above the closure.
        g.cyl((-2.039,y+side*.66,1.079),X,.116,.127,k.iron,12)
        g.box((-1.875,y+side*.626,1.094),(.409,.362,.372),k.old)
        g.box((-2.104,y+side*.642,1.182),(.086,.366,.207),k.dull)
        g.box((-2.138,y+side*.642,1.286),(.158,.424,.057),k.iron)
    # Floor pan and latches over the lip.
    g.box((-1.889,y,-.94),(.631,1.656,.113),k.old)
    for j in range(3):
        g.box((-2.271,y-.749+j*.747,-1.102),(.099,.071,.389),k.zinc)
        g.cyl((-2.324,y-.749+j*.747,-1.173),X,.059,.063,k.iron,8)
    g.finish()


def valve_steps(k):
    """Two stairs on the outside of the east row of tanks. The open
    treads and the last part of the handrail catch the early sun."""
    g = k.batch('East valve stairs')
    for i in VALVE_BAYS:
        x = H-.442
        top = NORTH-.936
        run = .237*VALVE_STEPS
        bottom = top-run
        z = L[i]
        h = z+3.096
        for sign in (-1,1):
            a = x+.334*sign
            g.beam((a,bottom,z),(a,top,h),.077,.156,k.old)
            g.beam((a,bottom,z+.936),(a,top,h+.936),.059,.059,k.lag)
            g.beam((a,bottom,z+.477),(a,top,h+.477),.044,.044,k.zinc)
            g.box((a,top+.391,h+.936),(.059,.828,.059),k.lag)
            g.box((a,top+.805,h+.418),(.071,.071,1.117),k.russet)
            g.box((a,top+.598,(z+h)*.5),(.086,.095,h-z),k.prim)
            g.beam((a,top+.592,h-1.128),(a,top-.739,h-.646),.072,.093,k.russet)
            for j in (0,4,9,13,16):
                t = j/VALVE_STEPS
                g.box((a,bottom+run*t,z+.436+(h-z)*t),(.049,.074,1.052),k.oxide)
            g.box((a,top+.413,h-.117),(.123,.916,.198),k.russet)
        g.box((x-.173,top+.408,h-.054),(1.207,.904,.109),k.zinc)
        g.box((x-.18,top+.812,h+.938),(1.166,.061,.064),k.russet)
        for j in range(VALVE_STEPS):
            y = bottom+.237*(j+.5)
            v = z+(h-z)*(j+1)/VALVE_STEPS
            g.box((x,y,v-.027),(.749,.241,.054),k.lag)
            g.box((x,y-.101,v-.042),(.777,.068,.102),k.zinc if j%6==1 else k.old)
        # Pipe reaching to the underside of the next deck, local valve
        # and a five-spoke wheel facing out onto the tread.
        x -= 1.081
        y = top+.5
        g.box((x,y,z+.112),(.598,.558,.224),k.iron)
        g.cyl((x,y,(z+L[i+1])/2),UP,L[i+1]-z-.215,.176,k.dull if i==13 else k.zinc)
        g.cyl((x,y,h+.781),UP,.664,.281,k.iron,12)
        for t in (h+.453,h+1.119):
            g.cyl((x,y,t),UP,.093,.349,k.dull,10)
        g.cyl((x+.264,y,h+.816),X,.461,.099,k.iron)
        center = Vector((x+.466,y,h+.816))
        rim = []
        for j in range(11):
            p = center+.284*(Y*cos(tau*j/10)+UP*sin(tau*j/10))
            rim.append(p)
            if j%2==0 and j!=10:
                g.cyl((center+p)*.5,p-center,.288,.024,k.aged,6)
        g.pipe(rim,.034,k.oxide,6)
    g.finish()

# --- Exposed corner of the structure at the bottom of S2 ----------------


def pull_box(k):
    """Ribbed die casting on the vertical camera supply conduit. A
    retaining lip, two hinges and the narrow skirt shed the water."""
    g = k.batch('Perch supply cover',bevel=.00135)
    h = L[5]-1.773
    x,y = H-.229,SOUTH-.43
    u,v = x-.144,y+.038
    # Return rim and the flat gasket inside the cover.
    for t in (-1,1):
        g.box((u+.002,v+.091*t,h),(.015,.018,.419),k.dull)
        g.box((u+.001,v,h+.199*t),(.014,.187,.016),k.dull)
        g.cyl((u+.017,v-.115,h+t*.132),UP,.069,.021,k.iron,12)
        g.cyl((u+.017,v-.115,h+t*.132),UP,.087,.014,k.zinc,12)
        g.box((u+.021,v-.091,h+t*.132),(.026,.052,.041),k.iron)
        g.box((u+.013,v+.112,h+.091*t),(.04,.038,.088),k.iron)
        hex_head(g,(u-.007,v+.113,h+.09*t),-X,.011,k.zinc,k.dull)
    for z in RIBS:
        g.box((u-.002,v,h+z),(.019,.13,.014),k.blue)
        g.box((u-.009,v,h+z+.007),(.009,.123,.006),k.dull)
    # Shallow ribs around the blank inspection boss. No legend.
    c = Vector((u,v,h+.101))
    g.cyl(c,X,.032,.056,k.dull,20)
    g.cyl(c-X*.018,X,.012,.046,k.iron,20)
    g.cyl(c-X*.027,X,.014,.036,k.zinc,8,False)
    g.cyl(c-X*.033,X,.011,.026,k.blue,16)
    g.box((u+.02,v,h+.253),(.14,.284,.016),k.dull)
    g.box((u-.047,v,h+.244),(.014,.281,.028),k.zinc)
    # Fill the socket down to the taped neck of each conduit.
    for sgn in (-1,1):
        for d,r,m in ((.241,.075,k.iron),(.266,.067,k.dull),(.284,.062,k.zinc),
                      (.346,.056,k.iron),(.379,.047,k.dark),(.396,.044,k.dull)):
            g.cyl((x,y,h+d*sgn),UP,.014,r,m,16)
        for s in (-1,1):
            g.cyl((x+.058*s,y+.149,h+.243*sgn),UP,.059,.034,k.russet,8)
    # Grounding strap folded back to the column. The two ends are
    # crimped flat at the terminal and on the beam behind it.
    a = Vector((x-.076,v+.086,h-.24))
    b = Vector((x-.076,SOUTH-.257,h-.48))
    g.box(a,(.073,.069,.051),k.iron)
    g.box(b+Y*.042,(.055,.158,.117),k.prim)
    for p in (a,b):
        hex_head(g,p-.026*X,-X,.019,k.nickel,k.copper,.007)
    g.pipe([a,a-UP*.047,(a.x,v+.004,h-.397),
            (a.x,v+.004,h-.527),(a.x,v+.074,h-.527),b],.009,
           k.copper,8,.063,4)
    g.finish()

# --- Working faces of the third pivot -----------------------------------


def lubrication(k):
    g = k.batch('No 3 inspection plugs')
    rng = random.Random(SEED+163)
    for i,j in enumerate(PLUG_FACES):
        a = j*pi/16
        n = -(X*cos(a)+Y*sin(a))
        lateral = UP.cross(n)
        p = PIVOT3 + n*(.542*cos(pi/16)) - UP*(1.054+i*.049)
        # Grease port and a lock plug, each on a different face.
        g.cyl(p+.005*n,n,.014,.061,k.prim,16)
        g.cyl(p+.016*n,n,.013,.052,k.iron,16)
        hex_head(g,p+.022*n,n,.037,k.polish if i else k.old,k.oil)
        if i:
            g.cyl(p+.056*n,n,.019,.023,k.copper,8)
            g.cyl(p+.076*n,n,.034,.012,k.dull,10)
            g.cyl(p+.097*n,n,.012,.018,k.zinc,10)
        else:
            g.cyl(p+.054*n,n,.008,.024,k.oil,12)
            g.cyl(p+.059*n,n,.009,.019,k.iron,6,False)
        for t in range(4):
            u = rng.uniform(-.031,.031)
            w = rng.uniform(.004,.011)
            h = rng.uniform(.063,.117-i*.025)
            # Grip on the bottom edge with a softer, broader residue in
            # the primer beside the darkest trace of oil.
            outline = [(u-w,-.029),(u-w*.63,-h*.61),(u-w*.45,-h),
                       (u+.26*w,-h+.002),(u+.38*w,-h*.84),
                       (u+w*.67,-h*.62),(u+w,-.029)]
            gusset(g,p-n*.001,lateral,n,outline,.0016+.00017*t,k.russet if t!=1 else k.prim)
    g.finish()

# --- Chalking and impact wear -------------------------------------------

PAINTED_BASE = ('Lead oxide','Mill primer')
DRESS_BASE = ('Headframe.', 'Trunnions.', 'Crane.') + tuple(
              'Arm %d.'%i for i in range(3,10))
CLOSE_BASE = ('Headframe.', 'Trunnions.', 'Arm 3.')
CLOSE_METAL = ('No 2','No 3','Access landing','Perch supply',
               'Instrument bracket','Cantilever seats','Connection plates')
RIM_FIELDS = ('TOWER_Bend A','TOWER_Bend B')


def edge_data(mesh):
    """Metres to each of four edges, interpolated on each face. Ignore
    shallow dihedrals: a cylinder is not a row of chipped strips.
    """
    import numpy as np
    def read(src, field, width=1, dtype=np.int32):
        arr = np.empty(len(src)*width,dtype=dtype)
        src.foreach_get(field,arr)
        return arr.reshape((-1,width)) if width>1 else arr
    v = read(mesh.vertices,'co',3,np.float32)
    edges = read(mesh.edges,'vertices',2)
    starts = read(mesh.polygons,'loop_start')
    counts = read(mesh.polygons,'loop_total')
    normals = read(mesh.polygons,'normal',3,np.float32)
    loops = read(mesh.loops,'edge_index')
    # In each batch all pieces are closed, with exactly two faces per edge.
    summed = np.zeros((len(edges),3),dtype=np.float32)
    np.add.at(summed,loops,np.repeat(normals,counts,axis=0))
    sharp = (summed*summed).sum(1)<3.23
    lengths = np.linalg.norm(v[edges[:,1]]-v[edges[:,0]],axis=1)
    indices = starts[counts==4,None]+np.arange(4)[None,:]
    ce = loops[indices]
    # Shared steel has rectilinear faces. Estimate the distance by the
    # adjacent edge for the couple of tapered flanges in the assembly.
    pair = np.zeros((len(mesh.loops),3),dtype=np.float32)
    pair[:,2] = 1.
    for j,name in enumerate(RIM_FIELDS):
        a,b = j*2,j*2+1
        for axis,k in enumerate((a,b)):
            dist = lengths[ce[:,(k+1)%4]]
            hard = sharp[ce[:,k]] & (dist>.019)
            near = np.where(hard,0.,1.)
            far = np.where(hard,dist,1.)
            for u in (0,1,2,3):
                pair[indices[:,(k+u)%4],axis] = near if u<2 else far
        attr = mesh.attributes.new(name=name,type='FLOAT_VECTOR',domain='CORNER')
        attr.data.foreach_set('vector',pair.ravel())


def enamel_group():
    ng = bpy.data.node_groups.new('TOWER_Exposed steel','ShaderNodeTree')
    for label,kind in (('Colour','Color'),('Roughness','Float'),('Metallic','Float')):
        for io in ('INPUT','OUTPUT'):
            ng.interface.new_socket(name=label,in_out=io,socket_type='NodeSocket'+kind)
    def node(name,x,y):
        n = ng.nodes.new(name)
        n.location = x,y
        return n
    link = ng.links.new
    def put(skt,val):
        if isinstance(val,(tuple,float,int)):
            skt.default_value = val
        else:
            link(val,skt)
    def calc(op,a,b,x,y,c=None,clamp=False):
        n = node('ShaderNodeMath',x,y)
        n.operation = op
        for i,val in enumerate((a,b,c)):
            if val is not None:
                put(n.inputs[i],val)
        n.use_clamp = clamp
        return n.outputs[0]
    def mix(op,weight,a,b,x,y):
        n = node('ShaderNodeMixRGB',x,y)
        n.blend_type = op
        for i,val in enumerate((weight,a,b)):
            put(n.inputs[i],val)
        return n.outputs[0]
    def noise(vec,scale,detail,x,y):
        n = node('ShaderNodeTexNoise',x,y)
        put(n.inputs['Vector'],vec)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = .654
        return n.outputs[0]
    gi = node('NodeGroupInput',-520,854)
    go = node('NodeGroupOutput',1210,370)
    # Independent shop lots, then the broad change at the weather side.
    pos = node('ShaderNodeTexCoord',-1840,651).outputs['Object']
    stretch = node('ShaderNodeVectorMath',-1600,526)
    stretch.operation = 'MULTIPLY'
    put(stretch.inputs[0],pos)
    stretch.inputs[1].default_value = (2.37,2.37,.411)
    run = noise(stretch.outputs[0],1.,5.,-1390,672)
    island = node('ShaderNodeNewGeometry',-1370,230).outputs['Random Per Island']
    batch = calc('MULTIPLY_ADD',island,.59,-1140,355,.565)
    weather = calc('MULTIPLY_ADD',run,1.96,-1130,651,.022)
    gain = calc('MULTIPLY',batch,weather,-867,562)
    paint = mix('MULTIPLY',1.,gi.outputs[0],gain,-124,679)
    worn = calc('MULTIPLY_ADD',run,1.4,-894,296,-.57,True)
    paint = mix('MIX',worn,paint,s._rgba('AE6B48'),120,697)
    # Drier, chalked finish at the unshielded east face and the top
    # six galleries. Preserve the dark oxide of the inboard framing.
    geo = node('ShaderNodeNewGeometry',-1906,1474)
    zz = node('ShaderNodeSeparateXYZ',-1630,1521)
    link(geo.outputs['Position'],zz.inputs[0])
    high = calc('MULTIPLY_ADD',zz.outputs[2],.022,-1404,1508,-1.47,True)
    vec = node('ShaderNodeVectorMath',-1641,1310)
    vec.operation = 'DOT_PRODUCT'
    link(geo.outputs['True Normal'],vec.inputs[0])
    vec.inputs[1].default_value = (.874,-.064,.487)
    side = calc('MAXIMUM',vec.outputs['Value'],0.,-1386,1205)
    outer = calc('MULTIPLY_ADD',side,.14,-1126,1238,.012)
    fade = calc('MULTIPLY_ADD',high,.125,-941,1426,outer)
    paint = mix('MIX',fade,paint,s._rgba('B87350'),329,853)
    # Intermittent chips to phosphate and rubbed metal, at the actual
    # edge of the flange. Attribute Z is absent on distant, tiny details.
    attrs=[]
    for i,name in enumerate(RIM_FIELDS):
        n = node('ShaderNodeAttribute',-1871,-111-i*277)
        n.attribute_name = name
        attrs.append(n.outputs['Vector'])
    n = node('ShaderNodeVectorMath',-1620,-166)
    n.operation = 'MINIMUM'
    for i,a in enumerate(attrs):
        link(a,n.inputs[i])
    x = node('ShaderNodeSeparateXYZ',-1421,-188)
    link(n.outputs[0],x.inputs[0])
    edge = calc('MINIMUM',x.outputs[0],x.outputs[1],-1212,-217)
    chip = noise(pos,17.,4.,-1023,-515)
    width = calc('MULTIPLY_ADD',edge,16.,-991,-171,.536)
    cut = calc('SUBTRACT',chip,width,-744,-207)
    amount = calc('MULTIPLY',cut,22.,-533,-126,clamp=True)
    mask = calc('MULTIPLY',amount,x.outputs[2],-342,-198)
    zinc = mix('MIX',island,s._rgba('4E3B34'),s._rgba('ACA898'),-217,353)
    colour = mix('MIX',mask,paint,zinc,588,622)
    r = calc('MULTIPLY_ADD',run,.754,-208,87,-.364)
    finish = calc('ADD',r,gi.outputs[1],59,176)
    rough = calc('MULTIPLY_ADD',mask,-.113,386,128,finish,True)
    metal = calc('MULTIPLY_ADD',mask,.451,405,-138,gi.outputs[2],True)
    for i,a in enumerate((colour,rough,metal)):
        link(a,go.inputs[i])
    return ng


def exposed_steel(k):
    group = enamel_group()
    def apply(mat):
        nt = mat.node_tree
        p = nt.nodes.get('Principled BSDF')
        n = nt.nodes.new('ShaderNodeGroup')
        n.node_tree = group
        n.location = (-100,438)
        p.location.x += 204
        for j,inp in enumerate(('Base Color','Roughness','Metallic')):
            socket = p.inputs[inp]
            if socket.is_linked:
                nt.links.new(socket.links[0].from_socket,n.inputs[j])
            else:
                n.inputs[j].default_value = socket.default_value
            nt.links.new(n.outputs[j],socket)
    for mat in (k.oxide,k.russet,k.prim,k.aged):
        apply(mat)
    for o in k.collection.objects:
        if o.type=='MESH' and o.name[6:].startswith(CLOSE_METAL):
            edge_data(o.data)
    # Restrict finish changes to the shared structural batches. Keep the
    # arm 1/2 moving groups, paint on other packages and every key intact.
    copies = {}
    for o in tuple(bpy.data.objects):
        if o.type!='MESH' or not o.name.startswith('BASE_P.L.'):
            continue
        local = o.name[len('BASE_P.L.'):]
        if not local.startswith(DRESS_BASE) or not local.endswith(PAINTED_BASE):
            continue
        old = o.active_material
        if old not in copies:
            mat = old.copy()
            mat.name = 'TOWER_Weathered '+old.name.rsplit('.',1)[-1]
            apply(mat)
            copies[old] = mat
        if local.startswith(CLOSE_BASE):
            if not o.data.name.startswith('TOWER_'):
                o.data = o.data.copy()
                o.data.name = 'TOWER_'+local
            edge_data(o.data)
        slot = o.material_slots[0]
        slot.link = 'OBJECT'
        slot.material = copies[old]


def bay_paint(k):
    """Local repainting confined to the four-post frame. _Steel stores
    the two end caps, then the sides of each member. Leave the original
    geometry, all bevels and the arm articulation as supplied."""
    ob = base.root('BASE_P.L.Headframe.Lead oxide')
    # exposed_steel has already made a local copy for the corner fields.
    me = ob.data
    faces = me.polygons
    fresh = k.paint('Mill red','A13827',.16,.5,3.,.44)
    touch = k.paint('Sealer','76372B',.19,.55,4.,.67)
    shade = k.paint('Inner girders','813024',.16,.58,3.6,.57)
    for mat in (k.prim, k.aged, fresh, touch, k.russet, shade):
        me.materials.append(mat)
    # The joint crew renewed one long member at a time. On two floors
    # there is a lot of old primer still to cover on the inward web.
    diagonal = {2:1,4:3,5:2,7:4,8:3,10:5,11:1,13:4,14:2,16:5,17:3}
    j = 0
    while j<len(faces):
        ends = faces[j],faces[j+1]
        count = len(ends[0].vertices)+2
        a,b = (f.center for f in ends)
        mid = .5*(a+b)
        slot = 0
        if count==6 and mid.z>10.:
            i = min(range(len(L)),key=lambda i:abs(L[i]-base.DECK-min(a.z,b.z)))
            run = b-a
            if (i in diagonal and abs(run.y)>4.8 and abs(run.z)>4.
                    and mid.x>5.8 and (mid.y>0)==(i not in (5,8,14,17))):
                slot = diagonal[i]
            elif mid.y< -5.9 and abs(run.x)>4.5 and abs(run.z)<.12:
                slot = (6,5,4,6,0)[(i+(mid.x<0))%5]
            elif mid.y< -5.9 and abs(run.z)>4. and abs(run.x)>3.:
                slot = 5 if i%3 else 6
            elif abs(mid.x-H)<.06 and abs(run.y)>4. and abs(run.z)<.015:
                slot = (5,0,0,3,0,1)[(i+(mid.y>0))%6]
        if slot:
            for fn in range(j,j+count):
                faces[fn].material_index = slot
        j += count
    me.update()


def rain_tracks(k):
    """Runoff from each splice plate follows its own drainage path.
    Build the streaks on the post faces, not in world texture space."""
    g = k.batch('Post splice runoff')
    rng = random.Random(SEED+467)
    oxide = k.paint('Wash stain','823726',.13,.59,3.,.66)
    umber = k.paint('Rust wash','8E452A',.17,.49,2.66,.58)
    for i in range(4,len(L)-1):
        for side,(x,y,axis,n,thick) in enumerate((
                (H,SOUTH,Y,X,.3815 if i in FADED_BAYS else .28),
                (H,NORTH,Y,X,.28),
                (H,SOUTH,X,-Y,.297),
                (-H,SOUTH,X,-Y,.297))):
            a = L[i+1]-(.804 if side==0 and i in FADED_BAYS else .742)
            p = Vector((x,y,a))+n*(thick-.001)
            w = rng.uniform(.058,.111)
            sign = rng.choice((-1,1))
            u = sign*rng.uniform(.078,.17)
            h = rng.uniform(.58,2.67)
            # A broad, bleached channel and a broken dark rivulet from
            # the lowest bolt, tapering into bare streaks at the bottom.
            for j in range(1+(side<2 and i%3!=1)):
                dy = rng.uniform(-.038,.038)
                m = rng.choice((oxide,umber,k.russet)) if not j else k.prim
                gusset(g,p+axis*u,axis,n,[(-w,0.),(-w*.83,-.16*h),
                    (dy-w*.52,-.48*h),(dy-w*.25,-h*.91),
                    (dy,-h),(dy+w*.24,-h*.82),(w*.64,-.24*h),(w,0.)],
                    .003+.0015*j,m)
                h *= rng.uniform(.52,1.36)
                u += sign*w*.7
                w *= .37
    g.finish()


def east_service(k):
    """Floor-edge trunking, tread repairs and stepped steel returns.
    Give the inclined grey lines some dark air against the cabinet backs."""
    g = k.batch('East tread and riser repairs')
    rng = random.Random(SEED+229)
    # Change a short run of grating above three separate pump cabinets.
    for i in SERVICE_FLIGHTS:
        sign = 1 if i%2 else -1
        run = 3.386+.217*(i%3)
        x = H-.424
        top = CY+(4.432 if sign>0 else .485)
        bottom = top-sign*run
        z = L[i]+.038
        u = top+sign*.406
        mat = k.new if i in (4,10,14) else k.old
        # Worn, light outer stringer, shadows between individual risers.
        g.beam((x+.366,bottom,z-.107),(x+.366,top,z+2.44),.106,.206,mat)
        g.beam((x+.37,bottom,z-.205),(x+.37,top,z+2.329),.134,.065,k.iron)
        g.box((x+.349,u,z+2.392),(.163,.951,.261),k.aged if i==10 else k.zinc)
        g.box((x+.338,u,z+2.619),(.085,.858,.134),k.prim)
        if i not in (4,10,14):continue
        # Roughened panels on top of the old tread pan.
        for j in range(3,7):
            y0 = bottom+sign*run*(j+.5)/SERVICE_TREADS
            h = z+2.53*(j+1)/SERVICE_TREADS
            g.box((x,y0,h+.046),(.767,.267,.031),k.zinc)
            g.box((x,y0-sign*.134,h-.007),(.78,.043,.137),k.new)
            g.box((x+.421,y0,h-.092),(.053,.217,.178),k.new)
    for i in DARK_LIFTS:
        # Short overhead cabinets over each of five lift entries. Standing
        # well clear of the passenger landings, behind the south risers.
        x = (-1 if i in (2,8,11) else 1)*1.23
        z = L[i]+2.8
        y = CY-.59
        ht = rng.uniform(1.23,1.96)
        g.box((x,y,z),(2.334,.787,.24),k.prim)
        g.box((x,y+.074,z+.113+ht/2),(1.975,.516,ht),k.iron)
        for j in range(3):
            g.box((x-.646+.646*j,y-.212,z+.113+ht/2),(.61,.085,ht-.169),k.dark)
        g.box((x,y-.169,z+ht+.174),(2.166,.712,.165),k.russet)
        for dx in (-1.101,1.101):
            g.box((x+dx,y-.214,z-1.377),(.171,.174,2.803),k.iron)
        g.box((x,y+.02,z-1.301),(1.911,.155,2.513),k.dark)
    # Projecting bundles on the south side. Dark under each floor, with
    # a few lengths of brighter conduit and one exposed return. Keep the
    # open 360 ft bay and the flared feet.
    for i in (3,5,6,8,9,10,12,13,15,16,17):
        h = L[i]-1.025
        x = rng.uniform(-2.3,-.42)
        length = rng.uniform(5.12,7.66)
        y = SOUTH+.243
        for j in range(2+(i in (5,8,12,15))):
            z = h-.285*j
            l = length-rng.uniform(.0,.658)
            g.box((x,y,z),(l,.537,.223),k.dark if j==0 else k.iron)
            g.box((x,y-.26,z-.104),(l+.033,.118,.106),k.prim if j==1 else k.russet)
            for dx in (-.38,.094,.382):
                g.box((x+l*dx,y-.29,z),(.093,.143,.353),k.dull if j==0 else k.prim)
        for dx in (-.38,.094,.382):
            g.box((x+length*dx,y-.242,h+.185),(.114,.173,.487),k.prim)
    g.finish()


def ground_services(k):
    """Visible side of each engaged bridge. The service menus follow the
    flight manual. Everything here ends on the arm, behind its slide.
    The original carrier, its hoses and its number signs are untouched."""
    # Air/coolant, two transfer banks and the vent lines have quite
    # different weight. Leave the sky under the access-only bridge bare.
    harness = {
        4: ((1.42, .751, .115, .086), (3.34, .372, .095, .048)),
        5: ((2.28, .526, .062, .051),),
        6: ((1.11, 1.27, .136, .071), (1.48, .842, .092, .059)),
        7: ((3.37, .968, .077, .056), (1.01, 2.132, .092, .044)),
        8: ((2.53, 2.37, .115, .048),)
    }
    for i in CONNECTED:
        arm = base.lut('Arm'+str(i))
        end = arm['length']-1.59
        bottom = PIVOT_SHIFT[i-1]-1.012
        top = bottom+1.832
        g = k.batch('Bridge %d service rack'%i,arm)
        for j,(start,stop,sag,radius) in enumerate(harness[i]):
            x = (.806,.566)[j]
            y0,y1 = -start,-end+stop
            h = bottom-.353
            for y in (y0,y1):
                g.box((x,y,h+.121),(.247,.169,.382),k.prim)
                g.box((x,y,bottom-.036),(.513,.196,.086),k.russet)
                g.cyl((x,y,h),Y,.28,radius+.061,k.iron,8)
                g.cyl((x,y,h),Y,.076,radius+.081,k.zinc,8)
            ob=sim.hang('TOWER_Underfloor %d-%d'%(i,j),(x,y0,h),(x,y1,h),
                     sag=sag,radius=radius,sway_deg=8.2 if not j else 6.,
                     frames_per_swing=32.+(4*i+j)%13,kink=.0027,
                     seed=SEED+613+i*13+j,material=k.dark if j else k.dull if i==5 else k.iron,
                     collection=k.collection)
            ob.parent = arm
            ob.data.bevel_resolution = 1
            ob.data.use_fill_caps = False
        # Dark cable duct covers immediately inside the expanded steel.
        # End bays are mesh only. The cover over the pneumatic bank is
        # shorter than the one over the cryogenic fill controls.
        bays = max(5,round(end/1.65))
        keep = {4:(0,1,2,4),5:(1,2),6:(0,1,2,4,5),7:(0,2,3,4),8:(2,4,5)}
        for j in keep[i]:
            if j>=bays-1:continue
            a = -(j+.5)*end/bays
            h = (1.064,.643,.905,.771,.556)[i-4]
            m = k.dark if (i+j)%3 else k.prim
            g.box((.823,a,bottom+.435+h/2),(.031,end/bays-.069,h),m)
            g.box((.842,a,bottom+.43+h),(.058,end/bays,.075),k.russet)
        # Different backs to the folded step and the chilled manifold.
        if i in (4,6):
            w = .81 if i==4 else .65
            a = -end+1.65
            g.box((1.021,a,bottom+.91),(.194,w,.821),k.russet)
            g.box((1.125,a,bottom+.91),(.081,w-.108,.697),k.prim)
            g.box((1.066,a,bottom+1.312),(.307,w+.198,.128),k.oxide)
            for y in (a-.196,a+.196):
                g.cyl((1.231,y,bottom+1.029),X,.204,.133,k.dull,8)
                g.cyl((1.342,y,bottom+1.029),X,.071,.086,k.iron,8)
        elif i==8:
            # Short yellow step rails over the high air line on the SM arm.
            y = -end+.883
            for x in (-1.196,1.196):
                g.beam((x,y,top+.063),(x,y-.652,top+1.235),.078,.085,k.ochre)
                g.box((x,y-.589,top+.57),(.081,.081,1.299),k.ochre)
                g.box((x,y-.602,top+.472),(.143,.377,.442),k.prim)
                g.box((x*.873,y-.589,top+.072),(.406,.174,.121),k.russet)
                g.box((x*.873,y,top+.061),(.406,.143,.124),k.prim)
            g.box((0,y-.652,top+1.231),(2.473,.106,.094),k.ochre)
        else:
            # Weather lid over the forward vent valve.
            h = top+.322
            a = -end+1.207
            g.cyl((-.442,a,h),UP,.719,.261,k.russet,10)
            g.cyl((-.442,a,h+.321),UP,.123,.34,k.dull,10)
            g.cyl((-.442,a,h+.451),UP,.202,.209,k.iron,10)
            g.box((-.442,a,h+.586),(.69,.673,.119),k.aged if i==5 else k.oxide)
        g.finish()
        # The two main insulated lines should separate from each other
        # and from the smaller, often newer return on the gallery side.
        for ob in arm.children:
            if not ob.name.startswith('BASE_P.L.Insulated elbow'): continue
            outer = ob.data.splines[0].points[3].co.x>0
            mat = (k.old,k.lag,k.dull,k.old,k.zinc)[i-4] if outer else (
                    k.dull,k.iron,k.old,k.dull,k.dull)[i-4]
            slot = ob.material_slots[0]
            slot.link = 'OBJECT'
            slot.material = mat


def drum_panels(k):
    """Folded joints in the arched sheet over the crane drums. The ribs
    belong to the common roof. Weather the strips between them and the
    base of the end wall below the intake, away from the window band."""
    shed = base.root('BASE_P.L.Crane shed')
    mat = shed.active_material.copy()
    mat.name='TOWER_Drum house skins'
    slot=shed.material_slots[0]
    slot.link='OBJECT'
    slot.material=mat
    nt=mat.node_tree
    N,link=nt.nodes,nt.links.new
    def node(typ,x,y):
        n=N.new(typ)
        n.location=(x,y)
        return n
    coord=next(n for n in N if n.type=='TEX_COORD').outputs['Object']
    p=N.get('Principled BSDF')
    basecolor=p.inputs['Base Color'].links[0].from_socket
    sep=node('ShaderNodeSeparateXYZ',-1141,1322)
    link(coord,sep.inputs[0])
    def mathnode(op,a,b,x,y,c=None,clip=False):
        n=node('ShaderNodeMath',x,y)
        n.operation=op
        n.use_clamp=clip
        for i,v in enumerate((a,b,c)):
            if v is None: continue
            if isinstance(v,(int,float)):n.inputs[i].default_value=v
            else:link(v,n.inputs[i])
        return n.outputs[0]
    # Streaks run down from the eave. A darker bottom chine and one
    # replacement sheet, painted in a different yellow.
    idx=mathnode('MULTIPLY_ADD',sep.outputs[0],1/1.101,-920,1446,-1.56/1.101)
    ramp=node('ShaderNodeValToRGB',-483,1543)
    pal=ramp.color_ramp
    pal.interpolation='CONSTANT'
    pal.elements.remove(pal.elements[-1])
    for i,c in enumerate(('E9DBC3','FCFCFE','DDD1BC','FFF3E0','CEC8BB',
                          'E8D3AE','F4EFEC','CBB9A2','ECE4D7','F5EFE8')):
        e=pal.elements.new(.1*i) if i else pal.elements[0]
        e.color=s._rgba(c)
    link(mathnode('MULTIPLY',idx,.1,-724,1443),ramp.inputs[0])
    coat=node('ShaderNodeMixRGB',-162,1512)
    coat.blend_type='MULTIPLY'
    coat.inputs[0].default_value=.94
    link(basecolor,coat.inputs[1])
    link(ramp.outputs[0],coat.inputs[2])
    v=node('ShaderNodeVectorMath',-1162,1011)
    v.operation='MULTIPLY'
    link(coord,v.inputs[0])
    v.inputs[1].default_value=(3.32,2.741,.491)
    rain=node('ShaderNodeTexNoise',-946,1044)
    rain.inputs['Scale'].default_value=1.35
    rain.inputs['Detail'].default_value=4
    link(v.outputs[0],rain.inputs[0])
    lower=mathnode('MULTIPLY_ADD',sep.outputs[2],-.724,-752,1055,1.755,True)
    stain=mathnode('MULTIPLY_ADD',rain.outputs[0],2.88,-523,1016,-.977,True)
    mix=node('ShaderNodeMixRGB',131,1223)
    link(mathnode('MULTIPLY',stain,lower,-255,1090),mix.inputs[0])
    link(coat.outputs[0],mix.inputs[1])
    mix.inputs[2].default_value=s._rgba('875226')
    link(mix.outputs[0],p.inputs['Base Color'])
    p.location.x += 342
    # End ladder, chafed sill and two hinged lower access hatches.
    g=k.batch('Hoist inspection hatches',shed.parent)
    for j,y in enumerate((-1.72,1.66)):
        x=SHED_END+.062
        g.box((x,y,1.68),(.129,1.211,.959),k.ochre)
        g.box((x+.069,y,1.68),(.068,1.017,.825),k.ochre)
        for z in (1.41,1.93):
            g.box((x+.139,y+.495,z),(.128,.184,.102),k.iron)
        g.box((x+.136,y-.361,1.632),(.123,.083,.299),k.prim)
    x=SHED_END+.428
    for y in (-1.964,-1.326):
        g.box((x,y,2.469),(.062,.078,3.169),k.ochre)
        for z in (1.091,2.294,3.862):
            g.box((x-.211,y,z),(.456,.097,.112),k.prim)
    for j in range(10):
        g.box((x,-1.645,1.104+.31*j),(.053,.669,.052),k.old if j in (3,4) else k.ochre)
    g.box((SHED_END+.171,.661,.939),(.07,1.919,.101),k.iron)
    g.finish()


def wiped_gland(k):
    """A band of graphite grease forced out under the fitted cover.
    The dark edge breaks where the swivel has wiped it clean. Follow
    the actual 64-facet rings so it is visible from underneath too."""
    arm = base.lut('Arm3')
    g = k.batch('Gland tracks',arm)
    rng=random.Random(SEED+341)
    z = PIVOT_SHIFT[2]-1.37
    grease=k.paint('Graphite grease','231D16',.18,.216,19,.49,.00013)
    bronze=k.paint('Old bearing metal','9A784A',.73,.294,13,.48,.00022)
    for a,b,r,h,depth,mat in (
            (32,46,.417,.067,.026,grease), (50,56,.417,.068,.022,k.oil),
            (59,65,.417,.066,.031,grease), (37,47,.426,.004,.013,bronze),
            (52,60,.426,.006,.009,k.nickel), (37,43,.423,-.009,.026,k.oil),
            (45,52,.423,-.008,.013,grease), (56,60,.423,-.011,.024,k.prim),
            (32,44,.561,.122,.013,k.iron),(50,58,.561,.136,.017,grease)):
        rings=[]
        for j in range(a,b+1):
            v = X*cos(tau*j/64)+Y*sin(tau*j/64)
            length = rng.uniform(.45,1.33)*depth*(.19 if j in (a,b) else 1.)
            edge = rng.uniform(.0014,.0039)
            p = v*r + UP*(z+h+rng.uniform(-.002,.002))
            rings.append((p-v*.003,p+v*edge,p+v*edge-UP*length,p-v*.003-UP*length))
        g.sweep(rings,mat)
    # Fold-over lock tabs under the retaining nuts. Edges are burnished.
    for j in (6,7,9,10,11):
        a=(j+.5)*tau/PIN_BOLTS
        u=X*cos(a)+Y*sin(a)
        v=UP.cross(u)
        p=u*.333+UP*(z-.049)
        g.beam(p+u*.024,p+u*.055,.063,.008,k.zinc if j==10 else k.dull)
        g.beam(p+u*.052,p+u*.039-UP*.025,.059,.008,k.old if j==10 else k.iron)
        g.beam(p-.028*u,p-.079*u+v*.013,.043,.006,k.dull)
    # Tool nicks and wiped faces on the starboard rub strip. In the
    # camera this is the last short run of steel at the top of frame.
    x=.928
    for j in range(13):
        y=-rng.uniform(.11,1.44)
        x0=x+rng.uniform(.035,.084)
        h=z+.231
        w=rng.uniform(.003,.019)
        l=rng.uniform(.019,.132)
        path=[(x0-w,y-.17*l),(x0-w*.31,y-l),(x0+w*.34,y-.82*l),
              (x0+w*.54,y-.43*l),(x0+w*.91,y),(x0,y+.048*l)]
        path=[(min(1.013,u),v)for u,v in path]
        g.sweep([[(u,v,h+d) for u,v in path] for d in (-.002-.00014*j,.002)],
                rng.choice((k.iron,k.nickel,k.prim,k.russet,k.dull)))
    g.box((x,-.169,z+.219),(.164,.286,.026),k.prim)
    g.box((x,-.116,z+.202),(.161,.16,.021),k.dull)
    hex_head(g,(x,-.114,z+.192),-UP,.041,k.iron,k.old,.012,10)
    g.finish()
    # Oil follows the facets of the cast boss below its inspection plugs.
    g=k.batch('Wiped ports')
    # Start each trail under a washer. Split the film into a broad
    # dirty halo, a narrow irregular channel and occasional fresh oil.
    # The facets without a plug stay clean.
    runs=((-3,-.019,.027,.110),(-3,.023,.018,.066),
          (-1,-.026,.023,.138),(-1,.021,.015,.099),
          (1,-.034,.017,.085),(1,-.011,.029,.152),(1,.029,.019,.118))
    for j,u,d,h in runs:
        a=j*pi/16
        n=-(X*cos(a)+Y*sin(a))
        tangent=UP.cross(n)
        seat={-3:1.103,-1:1.048,1:1.054}[j]
        p=PIVOT3+n*(.542*cos(pi/16)-.0005)+tangent*u-UP*seat
        oil=k.oil if (j in (-3,1) and -.02<u<0) else k.prim
        drift=rng.uniform(-.012,.012)
        walk=[rng.uniform(-.003,.003) for i in range(12)]
        for row,mat in enumerate((k.russet,k.prim,oil)):
            w=d*(1.,.52,.194)[row]
            h0=(h-.033)*(1.,.93,.84)[row]
            left,right=[],[]
            for i,offset in enumerate(walk):
                t=i/11
                z=-.033-t*h0
                mid=drift*t+offset+(row-1)*d*.088
                r=w*(.29+.72*(1.-t)**3)*rng.uniform(.66,1.38)
                if i==10:
                    r *= 1.39
                elif i==11:
                    r *= .45
                left.append((mid-r,z))
                right.append((mid+r*rng.uniform(.7,1.4),z))
            gusset(g,p,tangent,n,left+right[::-1],.0018+.0008*row,mat)
    # Cap boss on the outer inspection flat and a small rib spaced off
    # the grease plug. Counterbore in shadow, clean crescent at the nut.
    a=5*pi/16
    n=-(X*cos(a)+Y*sin(a))
    v=UP.cross(n)
    p=PIVOT3+n*(.542*cos(pi/16)-.001)-UP*1.077
    gusset(g,p,v,n,[(-.103,.195),(-.095,-.058),(-.058,-.107),(.069,-.107),
                    (.105,-.061),(.105,.194)],.024,k.russet)
    g.cyl(p+n*.03,n,.021,.077,k.oil,16)
    g.cyl(p+n*.041,n,.012,.066,k.dull,16)
    hex_head(g,p+n*.047,n,.043,k.russet,k.iron,.009)
    g.finish()


def equalising_lead(k):
    """A short bonding jumper on arm 3 between the fixed saddle and
    its gland. Both are at rest in these two shots. A slack bight is
    free to move in the wind. No line goes toward the rocket."""
    g=k.batch('Bonding studs')
    q=PIVOT3
    a=-pi/16
    n=-(X*cos(a)+Y*sin(a))
    p=q+n*(.542*cos(pi/16)-.001)-UP*1.048
    g.cyl(p+n*.03,n,.067,.078,k.prim,16)
    g.cyl(p+n*.076,n,.039,.063,k.iron,16)
    g.cyl(p+n*.097,n,.014,.057,k.copper,16)
    hex_head(g,p+n*.112,n,.036,k.dull,k.zinc,.017)
    g.beam(p+n*.103,p+n*.103-UP*.094,.022,.061,k.copper)
    # The inboard end bolts to a return angle off the diagonal stiffener.
    b=q+Vector((-.862,.949,-1.467))
    g.beam(b+X*.04,b+X*.721,.102,.104,k.prim)
    g.beam(b+X*.121,b+X*.739+UP*.184,.062,.068,k.russet)
    g.box(b+X*.067,(.078,.155,.229),k.russet)
    g.box(b+X*.026,(.026,.111,.196),k.iron)
    hex_head(g,b+UP*.02,-X,.029,k.nickel,k.copper,.01)
    g.beam(b+UP*.016,b-UP*.079,.021,.049,k.dull)
    # Keep the eyelets seated while the flexible part bends. Scuffed
    # copper shows on one ferrule, faded black rubber on the other.
    pts=[]
    for j,(c,axis) in enumerate(((p+n*.102-UP*.082,Vector((-.236,.262,-.942))),
                                    (b-UP*.051,Vector((.136,-.592,-.794))))):
        axis.normalize()
        for dist,length,r,mat in ((.026,.073,.031,k.copper if j else k.dull),
                      (.042,.021,.034,k.iron),(.079,.052,.024,k.dark),
                      (.101,.014,.026,k.dull),(.116,.022,.019,k.dark)):
            g.cyl(c+axis*dist,axis,length,r,mat,12)
        pts.append(c+.118*axis)
    g.finish()
    ob=sim.hang('TOWER_Bond return',*pts,sag=.354,radius=.0126,
                sway_deg=18.4,frames_per_swing=16.4,kink=.0075,
                seed=SEED+323,material=k.iron,collection=k.collection)
    ob.data.use_fill_caps=False
    ob.data.bevel_resolution=2
    ob.parent=k.root
    # A short taped section just beyond the boot moves with the wire.
    vertices=ob.data.splines[0].points
    for j,scale in ((1,1.192),(2,1.255),(3,1.199),(4,1.064)):
        vertices[j].radius=scale
    # A light kick via the fixed frame as #2 settles into its stop.
    # The catenary is built with its X axis through both end crimps.
    if base.shot_id()=='S2':
        rest=ob.rotation_euler.x
        for f,angle in ((93,0.),(96,-.012),(99,.097),(104,-.041),(110,.013),(117,0.)):
            ob.rotation_euler.x=rest+angle
            ob.keyframe_insert(data_path='rotation_euler',index=0,frame=f)
        ob.rotation_euler.x=rest


def header_clips(k):
    """The pair of stationary elbows above the moving second truss.
    A split sleeve over the diagonal joint and a flexible earth bond,
    behind the seal, remain clear of the travelling valve flange."""
    g=k.batch('No 2 diagonal service union')
    x,y,z=PIVOT2
    # Seen edge-on in S2. The outer flange is turned so its closing
    # bolts catch different sides of the sun as the opposite pipes pass.
    p=Vector((x+.296,y+.561,z+2.046))
    q=Vector((p.x,p.y+.419,z+2.44))
    axis=(q-p).normalized()
    up=axis.cross(X)
    u=p.lerp(q,.523)
    mat=k.paint('Tarnished union','887764',.58,.44,17,.57,.0002)
    for d,l,r,m in ((-.063,.014,.077,k.iron),(-.034,.052,.081,k.dull),
              (.003,.026,.087,mat),(.032,.041,.081,k.old),(.054,.013,.083,k.nickel),
              (-.091,.011,.072,k.zinc),(.087,.014,.074,k.oil)):
        g.cyl(u+axis*d,axis,l,r,m,24)
    for sign in (-1,1):
        n=(up*sign-X*.36).normalized()
        g.beam(u+n*.088-axis*.034,u+n*.088+axis*.041,.052,.052,k.dull)
        g.cyl(u+n*.101,axis,.103,.011,k.iron,10)
        hex_head(g,u+n*.103-axis*.037,-axis,.021,k.iron,k.old,.013,8)
        hex_head(g,u+n*.103+axis*.04,axis,.019,k.zinc)
    # Two wide collars at the elbow, bonded across the joint. The
    # braid is short and stays close to the bend where it is tied.
    a=p-UP*.201
    b=q+Y*.264
    for v,normal in ((a,UP),(b,Y)):
        g.cyl(v,normal,.062,.072,k.old,24)
        for sign in (-1,1):
            g.cyl(v+normal*(.027*sign),normal,.012,.074,k.iron if sign<0 else k.nickel,24)
        g.box(v-X*.075,(.034,.055,.058),k.dull)
        hex_head(g,v-X*.094,-X,.019,k.iron,k.copper,.012)
    path=[a-X*.083,a-X*.114+UP*.057,p-X*.133-UP*.046,
          u-X*.151-up*.093,q-X*.126-Y*.059,b-X*.115-Y*.047,b-X*.078]
    g.pipe(path,.0095,k.copper,8,.055,4)
    # Offset the bright rim at the other union from the seal of the
    # first. Only a sliver of this collar survives the edge of frame.
    w=Vector((x-.349,y+1.108,z+1.854))
    for dz,depth,r,mt in ((0,.091,.071,k.dull),(.063,.027,.077,k.zinc),
                          (-.052,.016,.076,k.iron)):
        g.cyl(w+UP*dz,UP,depth,r,mt,20)
    g.finish()


def transverse_feeds(k):
    """Fixed returns at the service floors where they join the long
    insulated risers. Preserve uninterrupted bays between the feeds."""
    g = k.batch('Transfer gallery')
    # The first and last carry the ventilating line, the intermediate
    # taps have larger tees and removable lagging over the joints.
    for i,j,drop,r,mat in ((4,0,.946,.152,k.lag),(5,1,.628,.083,k.old),
                           (6,0,1.165,.141,k.new),(7,1,.472,.104,k.lag),
                           (8,1,1.122,.097,k.old)):
        x,y,z=base.HINGES[i-1]
        h=z+PIVOT_SHIFT[i-1]+2.38
        # A lateral tee, a short crossing on its own knee and a lower
        # parallel run past the south-east corner. No moving attachments.
        y += 1.334
        xx=H+(.58 if not j else .56)
        yy=CY-2.36 if not j else CY-1.92
        x1=H+.347+.37*j
        x2=H+1.668-.17*j
        h2=h-drop
        # Work round the camera gallery decking, which projects 2 m.
        if i==7:
            x2=H+2.34
        h3=h2+(.773 if i==7 else -.47 if i==5 else .26)
        g.pipe([(x,y,h),(x1-.257,y,h),(x1+.43,y,h2),
               (x2,y,h2),(x2,yy-.536,h2),(x2,yy,h3),(xx,yy,h3)],
               r,mat,10,.357,3)
        # Fitted tee. Keep an insulated shoulder and two dark seams.
        R=.218 if not j else .156
        g.cyl((xx,yy,h3),UP,.671,R,k.dull if i==5 else k.old,10)
        for sign in (-1,1):
            g.cyl((xx,yy,h3+sign*.302),UP,.077,R+.029,k.iron,10)
        g.cyl((x+.604,y,h),X,.153,r+.051,k.prim)
        g.cyl((x+.696,y,h),X,.091,r+.043,k.iron)
        # Side saddle catches the elbow on an angle back to the post.
        g.box((H+.07,y+.504,h-r-.132),(.204,1.249,.148),k.russet)
        g.beam((H+.087,y,h-r-.164),(H,SOUTH,h-.984),.093,.122,k.prim)
        g.box((H-.228,y,h-r-.068),(.839,.306,.113),k.iron)
        u=CY-5.166
        g.cyl((x2,u,h2),Y,.257,r+.039,k.dull if i%2 else k.old)
        g.cyl((x2,u,h2),Y,.094,r+.057,k.prim)
        g.box(((H+x2)/2,u,h2-r-.081),(x2-H+.255,.178,.189),k.russet)
        g.beam((H-.06,SOUTH,h2-.862),(x2,u,h2-r-.124),.116,.12,k.prim)
        g.beam((H-.06,SOUTH,h2-.267),(H-.06,u,h2-r-.09),.158,.154,k.russet)
    g.finish()


def service_panels(k):
    """Break up the silvery strip behind the truss. A different length
    of each bank is protected under overlapping oxide cable covers."""
    ironred=k.paint('Cable guard','752E23',.13,.66,4.,.52)
    oxide=k.paint('Bridge repair','963925',.17,.583,6.,.53)
    old=k.paint('Paint on gratings','56372E',.32,.47,6.,.42)
    for i in CONNECTED:
        arm=base.lut('Arm'+str(i))
        end=arm['length']-1.59
        g=k.batch('Arm %d duct shields'%i,arm)
        bottom=PIVOT_SHIFT[i-1]-1.012
        n=max(5,round(end/1.65))
        paint={4:ironred,5:k.russet,6:oxide,7:ironred,8:k.russet}[i]
        # Recessed grating and kickboards. Use object slots on the
        # shared arm only, preserving the rest of the common steel.
        for name,mat in (('Lead oxide',paint),('Mill primer',old),
                         ('Galvanized',k.dull),('Iron',k.iron)):
            ob=bpy.data.objects.get('BASE_P.L.Arm %d.%s'%(i,name))
            if ob and len(ob.material_slots):
                slot=ob.material_slots[0]
                slot.link='OBJECT'
                slot.material=mat
        # Sitting between the angles of the grating, on the outside
        # of the conduit tray, with a turned-out lower lip and clips.
        for j in {4:(1,3,4),5:(1,2),6:(1,2,3,5),7:(0,1,3),8:(2,3,5,6)}[i]:
            if j>=n-1:continue
            a = -(j+.5)*end/n
            h = (.632,.288,.432,.717,.591)[i-4]
            m = (paint,k.prim,ironred,k.russet)[(i+j)%4]
            x = 1.179
            z = bottom+.382+h*.5
            wid = end/n-.13
            # Leave the pump enclosure itself uncovered.
            p = -1.36-(end-3)*FITTINGS[i][0]
            if abs(a-p)<.54+wid*.5: continue
            g.box((x,a,z),(.044,wid,h),m)
            g.box((x-.022,a,z+h*.5),(.134,wid+.011,.081),k.aged if j==3 else paint)
            g.box((x-.08,a,z-h*.5),(.229,wid,.064),ironred)
            for sign in (-1,1):
                b=a+sign*(wid*.5-.062)
                g.box((x+.017,b,z),(.059,.092,h+.079),oxide if j%3 else k.prim)
                g.box((x-.077,b,z-h*.5-.047),(.284,.107,.102),k.prim)
        # Service arm 8 has a shallow plate at the top of the gate.
        # The cryogenic fittings on 4 and 6 sit on deeper shield plates.
        if i in (4,6,8):
            x=1.16
            y=-end+.077
            h=bottom+1.409
            g.box((x,y,h),(.149,.519,.649),paint)
            g.box((x-.113,y,h+.287),(.437,.582,.114),k.prim)
            for j in range(3):
                g.box((x+.082,y,h+.173-.17*j),(.076,.478,.061),k.oxide if j else k.aged)
            # Cross cheek at the base of the vertical, before the slide.
            g.beam((x,y-.115,h-.291),(.937,y-.068,bottom+.316),.168,.142,k.prim)
            g.beam((x,y+.137,h-.274),(.94,y+.392,bottom+.295),.081,.113,k.russet)
        g.finish()


def headgear_cases(k):
    """Shaded service towers behind the upper lift machinery, leaving
    an open strip overhead and the taper of sky beside the vehicle."""
    g=k.batch('Upper motor covers')
    for i,x,y,w,h in ((15,-4.60,20.85,1.512,3.207),
                       (16,-2.05,19.95,1.47,3.443),
                       (17,-4.9,20.55,1.517,2.936)):
        z=L[i]
        g.box((x,y,z+.16),(w+.261,1.219,.313),k.prim)
        g.box((x,y,z+.293+h*.5),(w,1.064,h),k.iron)
        g.box((x,y,z+.28+h),(w+.128,1.145,.179),k.dull)
        for j in (-1,1):
            dx=j*(w*.5-.119)
            g.box((x+dx,y-.574,z+.277+h*.5),(.109,.119,h+.181),k.prim)
        g.box((x,y-.544,z+.63+h*.46),(.62*w,.083,1.137),k.dark)
        for j in range(4):
            g.box((x,y-.601,z+.236+h*.46+j*.239),(.66*w,.154,.074),k.dull)
        g.cyl((x,y,z+h+.532),UP,.537,.376,k.russet,10)
        g.cyl((x,y,z+h+1.002),UP,.495,.283,k.iron,10)
        g.cyl((x,y,z+h+1.234),UP,.067,.358,k.russet,10)
    g.finish()


def build():
    """Add detail to the shared launcher without changing time or camera."""
    k = Shop()
    finishes(k)
    # Fixed steel on the common root. Build order also seeds the dressings.
    lift_and_stairs(k)
    cages(k)
    landings(k)
    jackets(k)
    looms(k)
    frame_repairs(k)
    fixed_headers(k)
    trunnion_cover(k)
    walkway(k)
    heel(k)
    conduit(k)
    saddle_webs(k)
    crane_cabin(k)
    hoist(k)
    hoist_line(k)
    bridge_lines(k)
    rising_loops(k)
    bridge_gates(k)
    white_room(k)
    east_steps(k)
    ductwork(k)
    distribution(k)
    perches(k)
    machine_house(k)
    flare_runs(k)
    shoes(k)
    gusset_plates(k)
    hand_wear(k)
    stub_shoes(k)
    service_lead(k)
    south_chase(k)
    high_stairs(k)
    turning_gear(k)
    crew_seal(k)
    valve_steps(k)
    pull_box(k)
    lubrication(k)
    # Install the replacement pipes and rails only once their meshes exist.
    refit(k)
    wiped_gland(k)
    equalising_lead(k)
    header_clips(k)
    exposed_steel(k)
    bay_paint(k)
    rain_tracks(k)
    east_service(k)
    transverse_feeds(k)
    ground_services(k)
    drum_panels(k)
    service_panels(k)
    headgear_cases(k)
    print('TOWER added %d / %d faces'%(k.faces,MAX_FACES))
