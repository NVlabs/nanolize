"""ML-1 in B. Fixed structure, no deluge. The four liner sides use local
X outwards from the centre of the well, Y along the wall, Z in pad metres.
Everything else is in the pad frame of base.ML. See build() for pass order.
"""
from math import cos, sin, pi, tau, sqrt
from random import Random
from mathutils import Vector
import bpy
import base
import shared as s
import region_deck_finish as finish

SEED = 39011969
SIDE = ('east', 'north', 'west', 'south')
N_SEAMS = 10
PITCH = base.WELL/N_SEAMS
PAIRS_PER_STRAP, N_DARK = 3, 7
R, B, Z, G = base.RIM, base.BOTTOM, base.DECK_Z, base.APRON_Z
X = base.DECK_SIZE[0]/2
Y0, Y1 = (base.DECK_Y+d*base.DECK_SIZE[1]/2 for d in (-1, 1))
SKIN = .173                                # outboard setback under rib caps
COURSES = (B+.04, B+2.42, B+4.96, Z-.244)  # retained horizontal seams
SEAMS = tuple((i-4.5)*PITCH for i in range(N_SEAMS))
# Three differently oxidised replacement sheets and four emergency fishplates.
NEW = {(1,4,1), (2,7,0), (3,3,2)}
WELDS = [(1,1,.34,.49), (1,2,-.66,.22), (2,5,-4.22,.68),
         (3,7,-2.08,.31),(3,8,-3.93,.19)]
NICKS = [(-4.82,-4.71,-4.13,1.44,1.76,3.76,3.81), (-3.13,-3.21,-4.28,-4.52,-1.21),
         (-3.06,-2.64,3.6,4.26), (3.22,3.57,4.13)]
STREAKS = [(0,-4.61,-1),(0,4.61,1),(1,-5.70,1),(2,.51,-1),(3,3.93,-1)]
PATCHES = [(1,3,-.69,.286,.357), (1,1,-1.48,.278,.36),
           (2,5,-3.12,.43,.29), (3,6,-.46,.29,.44)]
STRAPS = [(-4.61,-3.75,4.61), (-5.70,-1.42,4.17),
          (-3.44,.51,5.01), (-5.2,1.43,3.93)]
DRAIN_XY = [(12.04,-8.35),(8.45,-5.64),(9.01,5.82),(-8.66,5.13),
            (-10.05,-8.51),(-5.27,9.11)]
COVERS = [(11.74,2.54,.344),(-11.59,-2.2,.29),(-5.6,-10.,.372)]
# Approximate footprints of residual deck wetting, away from the chamber.
WET_SPOTS = [(8.57,-4.54,1.4,.66),(9.5,-5.49,.53,.39),(7.87,-3.12,.49,.99),
             (-6.32,8.12,2.,.64),(-8.48,6.2,.86,2.1),(-8.3,4.36,.52,.4),
             (6.83,8.05,1.55,.7),(3.66,-8.65,1.24,1.1),(-4.41,-7.71,1.34,.51)]

SCRAPES = [(Y0+.14+(base.DECK_SIZE[1]-.28)*i/20,z) for i,z in ((2,-1.72),(4,.72))]

# Counts follow the station lists. Change the lists to adjust for close-ups.
N_PATCH, N_WEEP, N_WELD = len(PATCHES), len(finish.WEEPS), len(WELDS)
N_STRAPS, N_NICKS = sum(map(len, STRAPS)), sum(map(len, NICKS))
N_DRAINS, N_WET, N_COVER_RINGS = len(DRAIN_XY), len(WET_SPOTS), len(COVERS)
N_REPLACED, N_STREAKS, N_SCRAPES = len(NEW), len(STREAKS), len(SCRAPES)

class Batch:
    """A named part, made of independent pieces. Prism profiles with a bevel
    are actual faces so the shape and the budget survive joining."""
    def __init__(self, model, name, side=0):
        self.model = model
        self.name = 'DECK_'+name
        self.side = side
        self.v, self.f, self.m, self.slots = [], [], [], []

    def face(self, vs, metal):
        self.f.append(tuple(vs))
        if metal not in self.slots:
            self.slots.append(metal)
        self.m.append(self.slots.index(metal))

    def rings(self, rows, metal, bevel=None, closed=False, caps=True):
        ix, n = len(self.v), len(rows[0])
        self.v.extend(v for row in rows for v in row)
        if not closed and caps:
            self.face(reversed(range(ix,ix+n)), metal)
            start = ix+(len(rows)-1)*n
            self.face(range(start,start+n),metal)
        for j in range(len(rows) if closed else len(rows)-1):
            low, high = ix+j*n, ix+((j+1)%len(rows))*n
            edge = bevel if bevel and j==0 else metal
            for i in range(n):
                k = (i+1)%n
                self.face((low+i,low+k,high+k,high+i),edge)

    def box(self, p, size, metal, bevel=0., edge=None, axis=2):
        # The -axis face can be broken back on four sides (visible edges).
        i,j,k = (axis+1)%3, (axis+2)%3, axis
        radial = size[axis]*.5
        rows = []
        levels = [(-radial,0.),(radial,0.)]
        if bevel>0:
            levels = [(-radial,bevel),(-radial+bevel,0.),(radial,0.)]
        for d,trim in levels:
            ring = []
            for a,b in ((-1,-1),(1,-1),(1,1),(-1,1)):
                q = list(p)
                q[k] += d
                q[i] += a*(size[i]/2-trim)
                q[j] += b*(size[j]/2-trim)
                ring.append(q)
            rows.append(ring)
        self.rings(rows,metal,edge)

    def rod(self, p, q, width, metal, depth=None, n=4, roll=0., up=None):
        p, q = Vector(p), Vector(q)
        h = (q-p).normalized()
        if up is None:
            up = (0,0,1) if abs(h.z)<.94 else (0,1,0)
        u = h.cross(Vector(up)).normalized()
        v = h.cross(u)
        if n==4:
            u *= width*.5
            v *= (depth or width)*.5
            offsets = (-u-v, u-v, u+v, -u+v)
        else:
            offsets = [(u*cos(roll+i*tau/n)+v*sin(roll+i*tau/n))*width*.5 for i in range(n)]
        self.rings([[a+o for o in offsets] for a in (p,q)],metal)

    def turn(self, centre, axis, profile, metal, n=12, roll=0., closed=False, edge=None):
        # Revolved profile of (axial offset, radius), from negative end to positive.
        rows = []
        for t,r in profile:
            row = []
            for a in range(n):
                alpha = a*(tau/n)+roll
                p = list(centre)
                p[axis] += t
                p[(axis+1)%3] += r*cos(alpha)
                p[(axis+2)%3] += r*sin(alpha)
                row.append(p)
            rows.append(row)
        self.rings(rows,metal,edge,closed)

    def put(self):
        if not self.f:
            return
        data = bpy.data.meshes.new(self.name)
        data.from_pydata(self.v, [], self.f)
        for key in self.slots:
            data.materials.append(self.model.mat[key])
        data.polygons.foreach_set('material_index', self.m)
        data.update()
        ob = bpy.data.objects.new(self.name,data)
        ob.parent = base.ML
        ob.rotation_euler.z = self.side*pi/2
        self.model.c.objects.link(ob)
        return ob

class Set:
    def __init__(self):
        self.c = base.package('DECK')
        self.mat = {m.name[5:]:m for ob in self.c.objects if ob.data for m in ob.data.materials
                    if m and m.name.startswith('DECK_')}
    def metal(self, key, tone, metal, rough, grain=22, bump=.00054):
        m = s._Kit('DECK_').mat(key,tone,metal,rough,noise=grain,bump=bump)
        m.name = 'DECK_'+key
        self.mat[key] = m
        return m

def palette(d):
    d.metal('Joints','232221',.31,.56)
    d.metal('Doubler','484545',.51,.49)
    d.metal('Cold steel','5B5B59',.46,.42)
    d.metal('Burnished','938D7F',.73,.37)
    d.metal('Mill scale','474340',.52,.41)
    d.metal('Wet soot','2F2B28',.28,.22)
    d.metal('Old weld','696354',.62,.39)
    d.metal('Heat affected','443C31',.52,.46)
    d.metal('Runoff','593B2B',.22,.57)
    d.metal('Prime coat','696C6D',.26,.56)
    d.metal('Chipped edge','848277',.61,.40)
    d.metal('Sill','3B4044',.45,.51)
    d.metal('Scorched washer','433934',.39,.49)
    d.metal('Black phosphate','2A2B2A',.52,.34)
    d.metal('Flash plate','55514D',.52,.405)
    d.metal('Replaced','66635C',.55,.35)

def recess_stock(d):
    """Make the four shared shields the continuous backing of the panels.
    Existing zinc hexagons, web joints and the 168 slots stay in their shared
    positions along the wall. Recess fastenings radially to clear 13.70 m."""
    rear = .063
    for o in d.c.objects:
        if o.name.startswith('DECK_Blast shield'):
            axis = 0 if 'EW' in o.name else 1
            o.location[axis] += rear*.5*(1 if o.location[axis]>0 else -1)
            o.scale[axis] = 1-rear/.112
            if axis==1:
                o.scale.x = (R+rear)/R
            o.material_slots[0].material = d.mat['Joints']
    mesh = d.c.objects['DECK_Shell.Steel web'].data
    # All these shared members are rectangular bars packed as 8-vertex islands.
    for i in range(0,len(mesh.vertices),8):
        vv = mesh.vertices[i:i+8]
        c = sum((v.co for v in vv),Vector())/8
        axis = int(abs(c.y)>abs(c.x))
        if c.z<B or abs(c[axis])>R+.05:
            continue
        vertical = abs(vv[4].co.z-vv[0].co.z)>1.
        for v in vv:
            v.co[axis] += (.044 if vertical else .049)*(1 if c[axis]>0 else -1)
    mesh.update()
    for item,step in (('Flex',.008),('Zinc',.010)):
        mesh = d.c.objects['DECK_Shell.'+item].data
        for v in mesh.vertices:
            axis = int(abs(v.co.y)>abs(v.co.x))
            v.co[axis] += step*(1 if v.co[axis]>0 else -1)
        mesh.update()

def upset_heads(d):
    """The cap of every original shared hexagon, at its original radius
    and depth, gets a chamfer and a shallow, round forging depression. Keep
    a crescent of mill scale in the centre, visible in reflected engine light."""
    m = d.c.objects['DECK_Shell.Zinc'].data
    rng = Random(SEED+63)
    wear = Random(SEED+160)
    dark = set(rng.sample(range(len(m.vertices)//12),N_DARK))
    b = Batch(d,'Liner head profile')
    for j in range(len(m.vertices)//12):
        vertices = m.vertices[12*j:12*j+12]
        rear = sum((v.co for v in vertices[:6]),Vector())/6
        face = sum((v.co for v in vertices[6:]),Vector())/6
        u = (face-rear).normalized()
        h = (face-rear).length
        along = Vector((0,0,1))
        right = u.cross(along)
        angle = rng.uniform(-pi/6,pi/6)
        def ring(n,r,t,shift=0.):
            c = rear+u*t+along*shift
            points = []
            for k in range(n):
                a = angle+k*tau/n
                points.append(len(b.v))
                b.v.append(c+r*(along*cos(a)+right*sin(a)))
            return points
        metal = 'Black phosphate' if j in dark else 'Burnished'
        seat = metal if j in dark or wear.random()<.12 else 'Cold steel'
        r = (vertices[0].co-rear).length
        a = ring(6,r,0)
        b.face(reversed(a),seat)
        # Preserve the shared hexagon. The small heads on the far walls
        # get the same rolled shoulder but omit the subpixel die stamp.
        near = rear.y>R and abs(rear.x)<6.76
        if not near and (rear.x>R or rear.z<-.3):
            step = ring(6,r,h-.0033)
            rim = ring(6,r*.847,h)
            for i in range(6):
                k = (i+1)%6
                b.face((a[i],a[k],step[k],step[i]),seat)
                b.face((step[i],step[k],rim[k],rim[i]),metal)
            b.face(rim,metal)
            continue
        c = ring(6,r,h-wear.uniform(.002,.0038))
        rim = ring(12,r*.839,h)
        stamp = ring(12,r*wear.uniform(.506,.615),h)
        dish = ring(12,r*.459,h-wear.uniform(.0007,.00154),wear.uniform(-.001,.0008))
        for i in range(6):
            k = (i+1)%6
            t = i*2
            b.face((a[i],a[k],c[k],c[i]),seat)
            b.face((c[i],c[k],rim[t+1]),metal)
            b.face((c[i],rim[t+1],rim[t]),metal)
            b.face((c[k],rim[2*k],rim[t+1]),metal)
        for i in range(12):
            k = (i+1)%12
            b.face((rim[i],rim[k],stamp[k],stamp[i]),metal)
            b.face((stamp[i],stamp[k],dish[k],dish[i]),seat)
        b.face(dish,seat)
    m.clear_geometry()
    m.from_pydata(b.v,[],b.f)
    m.materials.clear()
    for name in b.slots:
        m.materials.append(d.mat[name])
    m.polygons.foreach_set('material_index',b.m)
    m.update()

def fit_plate(batch, bounds, x, bevel, metal, worked, jig, smooth):
    """Cut the corners independently. Forms a slightly tapered gap between
    adjacent plates. Keep the hanging points flush against their washers.
    On the three sides seen up the well the front also bows between bolts.
    A folded bevel returns to a continuous backing, outside the 6.85 radius.
    """
    lo,hi,bottom,top = bounds
    slope = jig.uniform(-.0028,.0028)
    crown = jig.uniform(-.0085,.0075)
    lean = jig.uniform(-.002,.002)
    twist = jig.uniform(-.0016,.0016)
    def corner(u,v):
        y = (hi if u>0 else lo)+v*slope+jig.uniform(-.0018,.0018)
        z = (top if v>0 else bottom)+u*lean+jig.uniform(-.0021,.0021)
        return Vector((x+twist*u+jig.uniform(-.0017,.0017),y,z))
    corners = [corner(i,j) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    widths = [bevel*jig.uniform(.67,1.32) for i in range(4)]
    front = [p+Vector((0,dy*w,dz*w)) for p,w,(dy,dz) in zip(corners,widths,
                           ((1,1),(-1,1),(-1,-1),(1,-1)))]
    shoulder = [p+Vector((w,0,0)) for p,w in zip(corners,widths)]
    back = [(R+.064,p.y,p.z) for p in corners]
    if not worked:
        batch.rings([front,shoulder,back],metal,'Cold steel')
        return
    # A low thermal set and one slightly lifted edge on an otherwise flat
    # steel sheet. The edges are precision cut, not wrinkled foil.
    a,b,c,d = front
    start = len(batch.v)
    def idx(i,j):
        return start+j*4+i
    for j in range(5):
        v = j*.25
        for i in range(4):
            u = i/3
            p = a.lerp(b,u).lerp(d.lerp(c,u),v)
            p.x += 16*u*(1-u)*v*(1-v)*(crown+v*lean)
            batch.v.append(p)
            if i*j:
                smooth.append(len(batch.f))
                batch.face((idx(i-1,j-1),idx(i-1,j),idx(i,j),idx(i,j-1)),metal)
    perimeter = [[idx(i,0) for i in range(4)], [idx(3,j) for j in range(5)],
                 [idx(i,4) for i in range(3,-1,-1)], [idx(0,j) for j in range(4,-1,-1)]]
    ring = len(batch.v)
    batch.v.extend(shoulder+back)
    batch.face(range(ring+4,ring+8),metal)
    for i,edge in enumerate(perimeter):
        lo_i,hi_i = ring+i,ring+(i+1)%4
        batch.face((lo_i,hi_i,hi_i+4,lo_i+4),metal)
        outer = [lo_i]
        for j in range(1,len(edge)-1):
            outer.append(len(batch.v))
            batch.v.append(shoulder[i].lerp(shoulder[(i+1)%4],j/(len(edge)-1)))
        outer.append(hi_i)
        # Share the long edge with the return. All faces remain closed.
        batch.f[-1] = tuple(outer+[hi_i+4,lo_i+4])
        for j in range(len(edge)-1):
            batch.face((edge[j],edge[j+1],outer[j+1],outer[j]),
                       jig.choice(('Cold steel','Cold steel','Mill scale','Old weld')))

def keeper_keys(d):
    """Two-hole tab washers on the hottest repaired joints. These local
    fittings, like the original heads, stop short of the blast envelope.
    Attached to the shield, completely independent of the main structure.
    """
    placements = (
        (1,1,-.76,.205), (1,2, .39,.168), (1,3,-.19,.247),
        (1,4,-1.21,.191),(1,4,-.66,.19),(1,6,-.238,.178),
        (2,3,-2.65,.191),(2,4,-2.82,.208),(2,5,-.16,.192),
        (2,6,-3.72,.192),(3,7,-.98,.172),(3,8,-1.86,.19))
    rng = Random(SEED+5689)
    for side in (1,2,3):
        b = Batch(d,'Lock tabs '+SIDE[side],side)
        for n,j,z,length in placements:
            if n!=side: continue
            y = SEAMS[j]
            w = rng.uniform(.031,.046)
            half = length/2
            angle = rng.uniform(-.058,.055)
            def at(x,u,v):
                return (R+x,y+u*cos(angle)-v*sin(angle),z+v*cos(angle)+u*sin(angle))
            # Cropped corners turn away from the flow. Blued strip
            # brightened by removal on the replacement course.
            rows = []
            for x,t in ((.011,.004),(.014,0.),(.029,0.)):
                a,h = half-t,w-t
                rows.append([at(x,u,v) for u,v in ((-a,-h*.5),(-a+.023,-h),
                    (a-.017,-h),(a,-h*.48),(a,h*.26),(a-.03,h),(-a+.017,h),(-a,h*.47))])
            b.rings(rows,'Doubler' if j%3 else 'Mill scale','Cold steel')
            for k in (-1,1):
                p = at(0,k*(half-.038),rng.uniform(-.001,.001))
                b.turn(p,0,[(.009,.023),(.013,.023)],'Scorched washer',10)
                b.turn(p,0,[(.0012,.013),(.0031,.017),(.01,.017)],
                       'Cold steel' if rng.random()<.8 else 'Burnished',6,rng.random())
        b.put()


def plate_courses(d):
    """Physical grooves, charcoal packing and glinting bevels. Each side
    has 9 full plates, 2 half plates and a separate slot belt."""
    rng = Random(SEED+42)
    for side in range(4):
        plates = Batch(d,'Shield plates '+SIDE[side],side)
        trim = Batch(d,'Liner returns '+SIDE[side],side)
        jig = Random(SEED+972+side)
        smooth = []
        joints = (-R, *SEAMS, R)
        for j,(left,right) in enumerate(zip(joints,joints[1:])):
            for k,(a,b) in enumerate(zip(COURSES,COURSES[1:])):
                left_gap,right_gap = rng.uniform(.005,.010),rng.uniform(.005,.010)
                if j==0: left_gap = -.018
                if j==10: right_gap = -.018
                x0 = R+rng.uniform(.019,.0235)
                y0,y1 = left+left_gap, right-right_gap
                z0,z1 = a+rng.uniform(.005,.013),b-rng.uniform(.005,.0105)
                metal = 'Replaced' if (side,j,k) in NEW else 'Flash plate'
                worked = (side==1 or (side in (2,3) and 1<=j<=9 and k<=1))
                fit_plate(plates,(y0,y1,z0,z1),x0,rng.uniform(.0035,.0065),
                          metal,worked,jig,smooth)
        # lower nose, undercut top rail with seat for the inactive curtain
        trim.box((R+.0315,0,B+.0175),(.063,2*R,.035),'Mill scale',.005,'Burnished',0)
        trim.box((R+.038,0,Z-.124),(.05,2*R,.248),'Cold steel',.004,'Old weld',0)
        trim.box((R+.0065,0,Z-.171),(.013,2*R,.017),'Mill scale',.003,'Burnished',0)
        # Fold the liner into the corner. Return finish always faces inward.
        trim.box((R+.009, R-.049, (Z+B-.26)/2),(.017,.144,Z-B-.34),'Mill scale',.003,'Cold steel',0)
        trim.box((R+.013,-R+.043, (Z+B-.26)/2),(.016,.092,Z-B-.34),'Cold steel',.003,None,0)
        ob = plates.put()
        for i in smooth:
            ob.data.polygons[i].use_smooth = True
        ob.data.set_sharp_from_angle(angle=.33)
        finish.panel_uv(ob,side)
        trim.put()

def washers(d):
    """Under the 160 existing heads. Blackened thermal washers have a very
    thin chamfer, and a soot shadow on the compressed packing behind."""
    for side in range(4):
        b = Batch(d,'Liner seats '+SIDE[side],side)
        for y in SEAMS:
            for z in (B+.17,Z-.29,B+2.46,B+4.95):
                b.turn((R,y,z),0,[(.011,.043),(.015,.047),(.032,.047)],'Scorched washer',16,.1,edge='Cold steel')
        b.put()

def repairs(d):
    """Flame-cut fishplates. Leave machining on one, broken oxide on
    the others. Domed rivets trap a dark line round their countersinks."""
    rng = Random(SEED+534)
    for index,(side,j,z,w,h) in enumerate(PATCHES):
        b = Batch(d,'Lap patch '+SIDE[side],side)
        y = SEAMS[j]
        angle = rng.uniform(-.022,.022)+(.043,-.071,.058,-.049)[index]
        cut = [rng.uniform(.009,.034) for i in range(4)]
        cx,cy = w/2,h/2
        def point(depth,dy,dz):
            return R+depth,y+dy*cos(angle)-dz*sin(angle),z+dz*cos(angle)+dy*sin(angle)
        def corners(depth,inset):
            a,r = cx-inset,cy-inset
            pts = [(-a+cut[0],-r),(a-cut[1],-r),(a,-r+cut[1]),(a,r-cut[2]),
                   (a-cut[2],r),(-a+cut[3],r),(-a,r-cut[3]),(-a,-r+cut[0])]
            return [point(depth,dy,dz) for dy,dz in pts]
        b.rings([corners(.0067,.0044),corners(.0101,.0000),corners(.027,0)],
                'Doubler' if index!=3 else 'Cold steel','Mill scale')
        for k in (1,-1):
            for i in (1,-1):
                ctr = point(0,k*(cx-.047)+rng.uniform(-.002,.002),i*(cy-.042))
                b.turn(ctr,0,[(.0048,.020),(.0059,.023),(.0073,.023)],'Black phosphate',12)
                b.turn(ctr,0,[(.0006,.009),(.002,.0143),(.004,.017),(.006,.018)],
                       'Burnished' if k*i<0 else 'Cold steel',10)
        for k in range(4):
            q = point(.0067,rng.uniform(-.104,-.05),-.02+k*.006)
            scale_flake(b,q,(-1,0,0),(0,.96,rng.uniform(-.13,.1)),
                        rng.uniform(.016,.066),.0019,.00031,'Burnished' if k%2 else 'Mill scale',rng,5)
        b.put()

def joining_straps(d):
    """Bottom flange splices by the liner return. Three opposed bolt pairs
    bear each strap. The strap lands on a machined pad below the T flange."""
    rng = Random(SEED+122)
    for side,positions in enumerate(STRAPS):
        straps = Batch(d,'Lower splices '+SIDE[side],side)
        nuts = Batch(d,'Through bolts '+SIDE[side],side)
        x = R+(.22 if side%2==0 else .44)
        for y in positions:
            straps.box((x,y,B-.148),(.242,.54,.024),'Cold steel',.004,'Burnished')
            for i in range(PAIRS_PER_STRAP):
                for j in (-1,1):
                    p = (x+j*.059,y+(i-1)*.182,B-.16)
                    nuts.turn(p,2,[(-.009,.039),(.003,.039)],'Scorched washer',10)
                    nuts.turn(p,2,[(-.046,.025),(-.041,.032),(-.009,.032)],
                              rng.choice(('Cold steel','Burnished','Mill scale')),6,rng.random())
                    nuts.turn(p,2,[(-.055,.016),(-.045,.016)],'Old weld',8)
        straps.put()
        nuts.put()

def drains(d):
    b = Batch(d,'Scupper inserts')
    for x,y in DRAIN_XY:
        b.turn((x,y,Z),2,[(-.004,.187),(.012,.187),(.017,.177)],'Sill',24)
        b.turn((x,y,Z),2,[(.016,.142),(.0174,.142)],'Joints',24)
        for j in range(-5,6):
            r = sqrt(.143**2-(j*.026)**2)
            b.box((x,y+.026*j,Z+.019), (2*r,.010,.004),'Cold steel')
    b.put()

def third_tray(d):
    """A short protected branch of the starboard tray bank on the north
    side runs into two covers. The long main trays are shared."""
    b = Batch(d,'Gland tray')
    x0,x1,y = 11.89,15.31,13.34
    for k in (-1,1):
        b.box(((x0+x1)/2,y+k*.202,Z+.104),(x1-x0,.03,.201),'Cold steel')
    for j in range(7):
        b.box((x0+.25+j*.461,y,Z+.027),(.081,.431,.059),'Steel web')
    for k in range(-2,3):
        b.rod((x0,y+k*.068,Z+.105),(x1,y+k*.068,Z+.105),.063,'Flex' if k!=1 else 'Zinc',n=8)
    b.box((x0-.326,y,Z+.169),(.672,.828,.34),'Sill')
    b.box((x0-.326,y,Z+.346),(.68,.834,.018),'Prime coat')
    b.box((x1+.029,y,Z+.233),(.23,.44,.096),'Cold steel')
    b.put()


def welds(d):
    """Coalesced weld pools fill the V at the ends of buckled plates.
    A rolled edge each side, a slightly glassy face in the middle and
    small spatter where the electrode made and broke contact."""
    rng = Random(SEED+49)
    # Offset to each side, depth relative to centre of built up bead.
    section = [(.79,1.51),(.991,1.07),(.97,.683),(.756,.448),
               (.54,.25),(.24,.066),(-.13,0),(-.506,.203),
               (-.725,.45),(-.93,.584),(-1.,.841),(-.87,1.53)]
    for side,j,z,length in WELDS:
        b = Batch(d,'Arc repair '+SIDE[side],side)
        y = SEAMS[j]
        n = round(length/.011)
        rows = []
        drift = 0.
        width = .019
        for i in range(n+1):
            f = i/n
            taper = min(1.,.46+min(f,1-f)*12.)
            width = .51*width+.49*rng.uniform(.013,.025)
            drift = .67*drift + rng.uniform(-.0026,.0026)
            zz = z+length*f
            crown = rng.uniform(.011,.0137)+.004*(1.-taper)
            spatter = rng.uniform(-.0023,.0023)
            for off,step in ((0.,.0),(.42,-.00164)) if i<n else ((0.,.0009),):
                row = []
                for u,h in section:
                    x = R+crown+h*.012+step+rng.uniform(-.00038,.00043)
                    yy = y+drift+u*width*taper*rng.uniform(.929,1.077)
                    lift = 0. if i==n or (i==0 and not off) else (.0051*(u*u-.41)+u*spatter)
                    row.append((x,yy,zz+off*length/n+lift))
                rows.append(row)
        b.rings(rows,'Heat affected')
        bead = len(b.f)
        # Random runs of cooled slag at the wetter outside edges.
        for i in range(2,bead):
            if (i-2)%len(section) in (1,2,9,10) and rng.random()<.77:
                if 'Doubler' not in b.slots:
                    b.slots.append('Doubler')
                b.m[i] = b.slots.index('Doubler')
        for i in range(round(length*46)):
            dz = z+length*rng.random()
            sign = rng.choice((-1,1))
            centre = y+sign*rng.uniform(.027,.096)
            b.turn((R,centre,dz),0,[(.017,.0018),(.021,rng.uniform(.0029,.0073)),(.027,.003)],
                   'Mill scale' if i%3 else 'Old weld',6)
        mesh = b.put().data
        for poly in mesh.polygons[2:bead]:
            poly.use_smooth = True

def scale_flake(b,p,axis,tangent,length,width,depth,metal,rng,n=9):
    """Edge of a worn area. A thin tapered ridge in the surface, within the
    width of the lip or flange. Local normal × long axis is transverse."""
    u = Vector(tangent).normalized()
    normal = Vector(axis).normalized()
    v = normal.cross(u)
    rows = []
    drift = 0.
    for j in range(n+1):
        t = j/n
        drift = drift*.49 + width*rng.uniform(-.12,.12)
        q = Vector(p)+u*(length*(t-.5))+v*drift
        w = width*rng.uniform(.24,.54)*min(1.,.08+5.6*min(t,1-t))
        rows.append([q-v*w-normal*depth,q+v*w-normal*depth,
                     q+v*w+normal*depth,q-v*w+normal*depth])
    b.rings(rows,metal)

def edge_wear(d):
    rng = Random(SEED+133)
    for side,positions in enumerate(NICKS):
        b = Batch(d,'Rim scouring '+SIDE[side],side)
        for i,y in enumerate(positions):
            length = rng.uniform(.083,.32)
            if side==0 or i==0 or side in (2,3) or (side==1 and i in (1,4)):
                # Witness on the lower inward break of the blast liner.
                p = (R+.012,y,B)
                axis = (0,0,-1)
                tangent = (rng.uniform(-.015,.015),1,0)
            else:
                # Moving steel over the raised edge left a bright scrape.
                p = (R+.033,y,Z+.0895)
                axis = (0,0,1)
                tangent = (rng.uniform(-.052,.052),1,0)
            width = rng.uniform(.005,.017)
            metal = 'Chipped edge'
            if axis==(0,0,-1) and side!=0:
                # The old bright line runs along the inward bevel at the
                # low edge, turned just enough to pick up reflected sky.
                p = (R+.0025,y,B+.0025)
                axis = (-1,0,-1)
                tangent = (.001,1,-.001)
                width = min(.004,width)
                metal = 'Burnished'
            if side==1 and i in (2,3):
                # Hardware dragged across the upper bevel. Its 11 mm
                # radius turns away from the S1 lens at this station.
                p = (R+.00549,y,Z+.084)
                axis = (-1,0,1)
                tangent = (.004,1,.004)
                length,width = ((.166,.009) if i==2 else (.083,.006))
                metal = 'Burnished' if i==2 else 'Chipped edge'
            scale_flake(b,p,axis,tangent,length,width,
                        .00034 if axis==(-1,0,-1) else .00082,metal,rng)
        b.put()
    b = Batch(d,'Lost paint on vertical caps')
    for y,z in SCRAPES:
        for run in range(6):
            length = rng.uniform(.087,.42)
            p = (X-rng.uniform(.015,.024),y-.1005,z+rng.uniform(-.38,.35))
            scale_flake(b,p,(0,-1,0),(rng.uniform(-.018,.018),0,1),length,.018,.001+run*.00018,
                        'Chipped edge' if run%2 else 'Mill scale',rng)
    b.put()

def flange_streaks(d):
    """A few short edges of lifting scale in the five actual stain areas.
    The much larger water/oxide tracks belong in the surface, not in relief.
    """
    rng = Random(SEED+134)
    for side,y0,sign in STREAKS:
        b = Batch(d,'Weeping splice '+SIDE[side],side)
        x = R+(.22 if side%2==0 else .44)
        y = y0+sign*.27
        for i in range(6):
            length = rng.uniform(.036,.116)
            a = x+rng.uniform(-.059,.057)
            scale_flake(b,(a,y+sign*(length/2+rng.expovariate(10)),B-.1375),(0,0,-1),
                        (rng.uniform(-.104,.083),sign,0),length,rng.uniform(.004,.012),
                        .00055+.00009*i,('Cold steel','Mill scale','Runoff')[i%3],rng,6)
        b.put()
    finish.flange_skin(d,STREAKS)

def access_plugs(d):
    """Low-profile blind inspection plugs between the inner T flanges.
    Coarse cleanout hex, safety ear and two paired fasteners at the flange.
    Keep the fittings wholly clear of the castings and exhaust path.
    """
    rng = Random(SEED+919)
    seats = Batch(d,'Soffit plugs')
    locks = Batch(d,'Plug keepers')
    stations = ((5.48,-7.96,.205), (5.82,-9.33,.127), (4.06,7.86,.168),
                (3.72,10.73,.133), (-8.57,5.13,.171), (-9.78,-8.85,.183),
                (-5.27,9.11,.186))
    for x,y,r in stations:
        p = (x,y,B)
        seats.turn(p,2,[(-.024,r*.93),(-.016,r),(.003,r)],'Sill',20,edge='Mill scale')
        seats.turn(p,2,[(-.03,r*.671),(-.022,r*.671)],'Joints',20)
        seats.turn(p,2,[(-.054,r*.505),(-.048,r*.592),(-.029,r*.592)],
                   'Cold steel',18,edge='Mill scale')
        seats.turn(p,2,[(-.089,r*.216),(-.084,r*.256),(-.053,r*.256)],
                   'Mill scale',6,rng.uniform(0,.61),edge='Cold steel')
        tilt = rng.uniform(-.42,.43)
        for i in range(6):
            a = tilt+i*tau/6
            pp=(x+.805*r*cos(a),y+.805*r*sin(a),B-.024)
            locks.turn(pp,2,[(-.022,.018),(.002,.018)],
                       'Cold steel' if i!=1 else 'Old weld',6,rng.random())
        u = Vector((cos(tilt),sin(tilt),0.))
        c = Vector((x,y,B-.066))
        locks.rod(c+u*(.19*r),c+u*(.79*r),.031,'Doubler',.015)
        locks.rod(c+u*(.76*r),c+u*(.76*r)+Vector((0,0,.033)),.025,'Doubler',.025)
    seats.put()
    locks.put()


def round_lead(ob,idx):
    """The shared loose ends have POLY control points at their knuckles.
    Keep both terminations but ease the turns and sag the bight of each."""
    spl = ob.data.splines[0]
    if spl.type!='POLY':
        return
    pts = [Vector(pt.co[:3]) for pt in spl.points]
    low = min(v.z for v in pts)
    rng = Random(SEED+393+idx)
    new = [pts[0]]
    for j in range(1,len(pts)-1):
        p = pts[j]
        a = p.lerp(pts[j-1],.48)
        b = p.lerp(pts[j+1],.48)
        if p.z-low<.20:
            p.z -= rng.uniform(.068,.148)
            p.x += rng.uniform(-.036,.056)
        for i in range(6):
            f = i/5
            new.append(a.lerp(p,f).lerp(p.lerp(b,f),f))
    new.append(pts[-1])
    spl.points.add(len(new)-len(pts))
    spl.points.foreach_set('co',[k for p in new for k in (*p,1.)])


def painted_profile(o):
    """The numeral is a continuous paint film over the lower shell weld.
    Four cross cuts let it run flat, climb the fillet and return on top."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    seam = B+2.58-o.location.z
    for offset in (-.013,-.006,.006,.013):
        bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                               dist=.00001,plane_co=(0.,0.,seam+offset),plane_no=(0.,0.,1.))
    for v in bm.verts:
        if abs(v.co.z-seam)<.008:
            v.co.y -= .0079/o.scale.y
    bm.normal_update()
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()

def shared_edges(d):
    """Keep the installed metal in the same stations. The service tower's
    crossed flats lap each other in depth. Paint sits on the web skin."""
    mesh = d.c.objects['DECK_Services.Weathered siding'].data
    # Locate the 5.88 by 2.864 diagonals in the shared batch.
    for i in range(0,len(mesh.vertices)-7,8):
        vv = mesh.vertices[i:i+8]
        p = sum((v.co for v in vv[:4]),Vector())*.25
        q = sum((v.co for v in vv[4:]),Vector())*.25
        if abs(p.y+2.94)<.001 and abs(q.y-2.94)<.001 and abs(abs(q.z-p.z)-2.864)<.001:
            # Arms keep their ends on the posts, no new support.
            for v in vv:
                v.co.x += (.062 if p.z>q.z else -.062)
    mesh.update()
    for idx,ob in enumerate(d.c.objects):
        if ob.name.startswith(('DECK_Drop lead','DECK_Instrument loop')):
            round_lead(ob,idx)
            if base.SID in ("S3","S4"):
                lead_motion(ob,idx)
        if ob.type=='FONT' or ob.name.startswith('DECK_Platform ID'):
            axis = int(abs(ob.location.x)<X-.55)
            if ob.type=='FONT':
                # Clear the last letter on the foreshortened south face.
                if axis:
                    ob.scale.x *= .90
                if 'SOUTH' in ob.data.body:
                    ob.location.x -= .092
            else:
                ob.scale.y = .38
                painted_profile(ob)
            ob.location[axis] -= .010 * (1 if ob.location[axis]>(base.DECK_Y if axis else 0) else -1)
    for name,radius in [('Shell.Steel web',.0033), ('Shell.Weathered siding',.005),
                        ('Shell.Throat',.011)]:
        m = d.c.objects['DECK_'+name].modifiers.new('DECK_Rolled edge','BEVEL')
        m.width = radius
        m.segments = 1
        m.limit_method='ANGLE'
        m.angle_limit=.56
        m.harden_normals = True

def fascia(d):
    """The horizontal bars on the ends of the shared box stop short of
    the web. A return behind the lip closes this edge on the end wings."""
    b = Batch(d,'Sill returns')
    for sgn,y in ((-1,Y0),(1,Y1)):
        for v in (B+.087,Z-.082):
            b.box((0,y-sgn*.142,v),(2*X-.313,.134,.144),'Sill',.004)
    b.put()

def rib_details(d):
    """Short radius toes and toe clips on the outboard faces, without any
    openings cut in the chamber wall. Closest corner retains a narrow lap."""
    clips = Batch(d,'Rib end cleats')
    fast = Batch(d,'Cleat bolts')
    for sign in (-1,1):
        for i in range(21):
            y = Y0+.14+(Y1-Y0-.28)*i/20
            for z in (B+.217,Z-.209):
                # Tie the flange to the adjacent cap strip.
                clips.box((sign*(X-.063),y,z),(.038,.242,.178),'Sill')
                if i%4==1:
                    clips.box((sign*(X-.099),y,z),(.134,.306,.031),'Cold steel')
        for i in range(1,17):
            x = -X+.14+(2*X-.28)*i/17
            y = Y0 if sign<0 else Y1
            for z in (B+.252,Z-.254):
                clips.box((x,y-sign*.084,z),(.252,.045,.201),'Sill')
        # Small flush doubler under the unit camera mount and pin key.
        yy = Y0+.122
        x = sign*(X-3.74)
        clips.box((x,yy,Z-.85),(.49,.11,.48),'Prime coat')
        for i in (-1,1):
            for j in (-1,1):
                fast.turn((x+i*.181,yy-.059,Z-.85+j*.167),1,[(-.013,.031),(.018,.031)],
                          'Cold steel',6)
        for j in (3,4,7,12,13,17):
            y = Y0+.14+(Y1-Y0-.28)*j/20
            for t in (-1,1):
                clips.box((sign*(X-.122),y+.091*t,Z-.317),(.092,.108,.315),'Sill')
                fast.turn((sign*(X-.068),y+.088*t,Z-.345),0,[(-.021,.023),(.024,.023)],'Cold steel',6)
    clips.put()
    fast.put()

def access(d):
    """Two closed service hatches per long wall, reachable from the
    gantry landings. Each leaf has its own recessed seal and dog handle."""
    rng = Random(SEED+12)
    for side in (0,2):
        sgn = 1 if side==0 else -1
        b = Batch(d,'Sealed doors '+SIDE[side],side)
        x = X-SKIN
        for storey in (1,2):
            y = sgn*(Y0+.14+(Y1-Y0-.28)*(5.5 if storey==1 else 6.5)/20)
            z = Z-(Z-G)/5*storey+1.23
            b.box((x+.029,y,z),(.062,1.38,2.35),'Cold steel')
            b.box((x+.064,y,z),(.015,1.212,2.23),'Joints')
            b.box((x+.084,y,z),(.036,1.172,2.17),'Sill' if storey==1 else 'Prime coat')
            for sign in (1,-1):
                b.box((x+.107,y+sign*.533,z),(.016,.039,2.115),'Cold steel')
                b.box((x+.112,y,z+sign*.975),(.021,1.05,.048),'Cold steel')
            for i in range(3):
                hz = z+(i-1)*.786
                b.box((x+.117,y+.57,hz),(.044,.215,.084),'Cold steel')
                b.rod((x+.12,y+.604,hz-.115),(x+.12,y+.604,hz+.115),.069,'Sill',n=8)
            b.turn((x+.104,y-.44,z-.061),0,[(-.012,.08),(.049,.08)],'Sill')
            b.rod((x+.15,y-.44,z-.061),(x+.15,y-.24,z-.075-rng.uniform(.0,.012)),.031,'Zinc',n=8)
            b.box((x+.075,y,z+1.169),(.161,1.59,.052),'Cold steel')
        b.put()

def service_chases(d):
    """In the raking south view (L09) light lagging shows between two
    narrow channels just below the top flange. Keep the intervening bays bare."""
    rng = Random(SEED+18)
    p = Batch(d,'Recessed service chases')
    for bay,drop in ((4,2.73),(11,3.19)):
        x = -X+.14+(2*X-.28)*(bay+.5)/17
        y = Y0+SKIN
        z = Z-drop
        p.box((x,y-.024,Z-.08-drop/2),(.868,.052,drop-.14),'Sill')
        p.box((x,y-.074,z+.24),(.821,.139,.47),'Cold steel')
        p.box((x,y-.148,z+.24),(.694,.019,.365),'Sill')
        for i in (-1,1):
            p.box((x+.396*i,y-.084,Z-.08-drop/2),(.057,.151,drop-.17),'Cold steel')
        for i in (-1,0,1):
            a = x+.187*i
            r = .068 if i==0 else .102
            pipe = 'Cold steel' if i==0 else 'Zinc'
            p.rod((a,y-.095,z+.438),(a,y-.095,Z-.123),r,pipe,n=12)
            for dz in (.514,drop*.634,drop-.21):
                p.rod((a,y-.095,z+dz-.041),(a,y-.095,z+dz+.041),r+.032,'Steel web',n=10)
            p.turn((a,y-.154,z+.274),1,[(-.011,.047),(.016,.047)],'Mill scale',8,rng.random())
    p.put()


def round_vertical_bearings(d):
    """Turned sliding diameters need curved reflections. The plate ends
    and the flats of the existing lock nuts remain flat-shaded."""
    for name in ('Zinc','Weathered siding','Steel web'):
        mesh = d.c.objects['DECK_Pedestal.'+name].data
        ix = 0
        while ix<len(mesh.polygons):
            face = mesh.polygons[ix]
            n = len(face.vertices)
            if n>=16:
                for f in mesh.polygons[ix+2:ix+2+n]:
                    f.use_smooth = True
            ix += n+2
        mesh.update()

def columns(d):
    """Packing glands, removable collars and pad shims on the four
    extensible columns. Ends follow the datums of the shared ML ram."""
    rng = Random(SEED+730)
    b = Batch(d,'Column glands')
    nuts = Batch(d,'Gland dogs')
    fittings = Batch(d,'Jack fittings')
    for j,(x,y) in enumerate(base.STAYS):
        p = (x,y,0)
        b.turn(p,2,[(G+.377,.897),(G+.446,.897),(G+.464,.884),(G+.465,.705),(G+.51,.672)],
               'Sill',32)
        b.turn(p,2,[(B-2.428,.66),(B-2.413,.71),(B-2.35,.73),(B-2.27,.764)],'Cold steel',32)
        b.turn(p,2,[(B-2.249,.758),(B-2.232,.778),(B-2.151,.778),(B-2.137,.761)],'Sill',32)
        b.turn(p,2,[(B-2.069,.769),(B-2.019,.769),(B-1.986,.745)],'Cold steel',32)
        b.turn(p,2,[(B-1.987,.61),(B-1.966,.61),(B-1.96,.545)],'Flex',32)
        b.turn(p,2,[(B-1.969,.554),(B-1.948,.554),(B-1.94,.541)],'Burnished',32)
        b.turn(p,2,[(B-.591,.533),(B-.561,.576),(B-.499,.576),(B-.442,.654),(B-.408,.654)],'Sill',32)
        b.turn(p,2,[(B-.392,.784),(B-.364,.803),(B-.319,.803),(B-.312,.766)],'Cold steel',32)
        b.box((x,y,B-.098),(1.62,1.54,.174),'Sill',.014)
        for n in range(10):
            a = (n+.5)*tau/10
            for r,z,rad in ((.767,G+.46,.057),(.664,B-1.99,.05)):
                q = (x+cos(a)*r,y+sin(a)*r,z)
                nuts.turn(q,2,[(-.018,rad),(.059,rad),(.069,rad*.83)],
                          'Mill scale' if rng.random()<.19 else 'Cold steel',6,rng.random())
        # A dogged gland on the camera-facing side with one stepped hardline.
        u = -1 if x>0 else 1
        v = -1 if y>0 else 1
        for z in (G+.812,B-2.594):
            fittings.turn((x,y+v*.247,z),0,
                          [(u*.566,.126),(u*.738,.126)] if u>0 else [(-.738,.126),(-.566,.126)],
                          'Sill',10)
            fittings.turn((x+u*.763,y+v*.247,z),0,[(-.045,.083),(.039,.083)],
                          'Burnished',6,rng.random())
        line = [(x+u*.795,y+v*.247,G+.812),(x+u*.838,y+v*.247,G+.812),
                (x+u*.893,y+v*.247,G+.881),(x+u*.898,y+v*.247,G+.976),
                (x+u*.898,y+v*.247,B-2.741),(x+u*.874,y+v*.247,B-2.65),
                (x+u*.839,y+v*.247,B-2.594),(x+u*.795,y+v*.247,B-2.594)]
        for a,c in zip(line,line[1:]):
            fittings.rod(a,c,.055,'Cold steel' if j!=1 else 'Burnished',n=8)
        for z in (G+1.43,G+2.97):
            fittings.box((x+u*.767,y+v*.247,z),(.342,.071,.082),'Sill')
            fittings.turn((x+u*.935,y+v*.247,z),0,[(-.016,.024),(.013,.024)],'Zinc',6)
        # Backing angles on the two existing splayed strips.
        for sign in (-1,1):
            a = Vector((x,y,G+.45))
            q = Vector((x,y+sign*2.3,B-.14))
            along = (q-a).normalized()
            inner = along.cross(Vector((1,0,0)))
            for k in (1,-1):
                off = inner*k*.119
                fittings.rod(a+off+along*1.6,q+off,.334,'Sill',.036)
            for t in (.34,.73):
                p1 = a.lerp(q,t)
                fittings.rod(p1-.125*along,p1+.125*along,.287,'Cold steel',.252)
    b.put()
    nuts.put()
    fittings.put()

def pedestal_heads(d):
    """Stepped bearing and bolted flange doublers on the existing knees.
    Nothing bridges the clear bays under the frame."""
    rng = Random(SEED+889)
    b = Batch(d,'Bearing steps')
    plates = Batch(d,'Knee doublers')
    bolts = Batch(d,'Grip bolts')
    for x,y in base.FEET:
        sgn = -1 if x<0 else 1
        p = (x,y,0)
        b.turn(p,2,[(B-.989,.704),(B-.97,.77),(B-.871,.784),(B-.792,.929)],'Cold steel',32)
        b.turn(p,2,[(B-1.055,.738),(B-1.036,.743),(B-1.,.743)],'Sill',28)
        b.turn(p,2,[(B-.296,.892),(B-.242,.909),(B-.209,.881)],'Mill scale',32)
        b.turn(p,2,[(G+.873,.714),(G+.885,.734),(G+.984,.734),(G+.992,.711)],'Cold steel',28)
        # Return flange and seat along the outboard edge of each cap.
        for k in (-1,1):
            b.box((x+1.756*k,y,B-.754),(.24,4.047,.059),'Sill',.009)
            b.box((x,y+1.936*k,B-.771),(3.35,.177,.082),'Sill',.006)
            b.box((x+1.755*k,y,B-.375),(.24,3.815,.26),'Cold steel',.014)
            for i in range(-3,4):
                b.turn((x+1.755*k,y+.584*i,B-.777),2,[(-.056,.044),(.004,.044)],
                       'Cold steel' if i else 'Burnished',6,rng.random())
        for t in (-1,1):
            end = y<0 or y>20
            a = Vector((x-3.31*sgn if end else x,y+t*(2.14 if end else 3.6),G+.66))
            q = Vector((x,y,B-1.25))
            u = (q-a).normalized()
            v = u.cross(Vector((0,0,1))).normalized()
            face = v.cross(u)
            for sign in (-1,1):
                centre = q-u*1.768+sign*face*.354
                plates.rod(centre-u*.55,centre+u*.55,.514,'Sill',.052)
                for i in range(4):
                    for k in (-1,1):
                        mid = centre+v*(.169*k)+u*((i-1.5)*.257)
                        bolts.rod(mid+sign*.020*face,mid+sign*.065*face,.089,
                                  'Cold steel' if rng.random()>.15 else 'Scorched washer',n=6,roll=rng.random())
                mid = a+u*1.375+sign*face*.33
                plates.rod(mid-u*.169,mid+u*.169,.498,'Cold steel',.043)
            for k in (-1,1):
                mid = q-u*1.68+v*.115*k
                plates.rod(mid-u*.55,mid+u*.55,.051,'Cold steel',.61)
                for i in range(3):
                    for h in (-.169,.169):
                        c = mid+u*(i-1)*.291+face*h
                        bolts.rod(c+v*k*.02,c+v*k*.073,.079,'Cold steel',n=6,roll=rng.random())
    b.put()
    plates.put()
    bolts.put()


def proper_laps(d):
    """Fit the existing transverse flange ends against the first through
    member, instead of leaving coplanar patches across its underside."""
    for key,edge in (('Steel web',.181),('Weathered siding',.061)):
        m = d.c.objects['DECK_Shell.'+key].data
        for i in range(0,len(m.vertices),8):
            vv = m.vertices[i:i+8]
            if not all(v.co.z<B+.01 and abs(abs(v.co.x)-(R+.23))<.001 for v in vv):
                continue
            for v in vv:
                v.co.x = (1 if v.co.x>0 else -1)*(R+.22-edge*.5+.0003)
        m.update()

def flange_joints(d):
    rng = Random(SEED+400)
    plates = Batch(d,'Toe and web plates')
    studs = Batch(d,'Toe screws')
    for side in (-1,1):
        for sign,n in ((-1,6),(1,19)):
            for j in range(n):
                y = sign*(R+.44+1.33*j)
                x = side*(R+.22)
                # Short clip plates at the ends of the 25 transverse flanges.
                plates.box((x-.114*side,y,B-.147),(.38,.178,.020),'Sill',.005,'Cold steel')
                plates.box((x-.062*side,y,B-.065),(.078,.216,.091),'Sill',.004)
                for u in (.002,-.247):
                    cx = x+side*u
                    studs.turn((cx,y,B-.157),2,[(-.039,.031),(-.031,.039),(.0008,.039)],
                               rng.choice(('Mill scale','Cold steel','Sill')),6,rng.random())
    plates.put()
    studs.put()

def flange_ends(d):
    """Folded ends on the long T sections at the north and south outer
    walls. Against the glancing light their ends break up at the corners."""
    caps = Batch(d,'Boxed web ends')
    for sign in (-1,1):
        for i in range(13):
            x = sign*(R+.22+i*1.092)
            for y,k in ((Y0+.28,-1),(Y1-.28,1)):
                caps.box((x,y+.017*k,B-.061),(.193,.051,.151),'Steel web',.007)
                caps.box((x,y+.099*k,B-.027),(.193,.122,.06),'Sill')
                if i in (0,1,4,8,9,10,11,12):
                    caps.box((x,y-.06*k,B-.146),(.211,.218,.021),'Mill scale',.004)
    caps.put()

def flange_fishplates(d):
    """Local replacements and the fasteners passing through the existing
    long flanges. Follow the same construction breaks as the floor plates."""
    rng = Random(SEED+215)
    plates = Batch(d,'Soffit flange caps')
    studs = Batch(d,'Flange cap bolts')
    for sign in (-1,1):
        for y,parts in ((-13.49,(4,5,6)),(-8.49,(1,2)),(-4.225,(5,6,7,11)),
                        (.075,(2,3,4,8,9)),(4.74,(1,2,6,7)),(14.42,(8,9,10)),
                        (24.26,(4,5)),(29.1,(2,3,5))):
            for j in parts:
                x = sign*(R+.22+j*1.092)
                width = rng.uniform(.155,.198)
                length = rng.uniform(.321,.503)
                plates.box((x,y,B-.146),(width,length,.025),
                           'Cold steel' if rng.random()<.24 else 'Sill',.005,'Mill scale')
                for dy in (-1,1):
                    p=(x,y+dy*(length*.5-.064),B-.158)
                    studs.turn(p,2,[(-.035,.029),(-.029,.036),(.003,.036)],
                               rng.choice(('Mill scale','Sill','Cold steel')),6,rng.random())
    plates.put()
    studs.put()

def stay_seats(d):
    """Cast corner breaks and anchor clips on the upper bolts of the
    four jacks. Retain the apron bearing faces in the original planes."""
    o = d.c.objects['DECK_Pedestal.Footing']
    m = o.modifiers.new('DECK_Concrete arris','BEVEL')
    m.width = .032
    m.segments = 1
    m.limit_method = 'ANGLE'
    m.angle_limit=.377
    m.harden_normals=True
    rng = Random(SEED+553)
    b = Batch(d,'Stay closing plates')
    for x,y in base.STAYS:
        for sign in (-1,1):
            cy = y+sign*2.3
            b.box((x,cy,B-.212),(.56,.584,.022),'Cold steel',.007)
            b.box((x,cy-sign*.037,B-.258),(.386,.406,.091),'Sill',.012)
            for i in (-1,1):
                for j in (-1,1):
                    b.turn((x+.223*i,cy+.214*j,B-.219),2,
                           [(-.045,.034),(-.039,.044),(.003,.044)],'Mill scale',6,rng.random())
    b.put()

def floor_laps(d):
    """Soffit butt welds and intermittent doubler plates, largely in shadow."""
    rng = Random(SEED+401)
    covers = {0:[(4,-1.61),(2,3.33)],1:[(1,-1.89),(2,-2.51)],
              2:[(3,-3.96)],3:[(1,.39),(2,3.16)]}
    for side in range(4):
        b = Batch(d,'Floor skin '+SIDE[side],side)
        c = Batch(d,'Soffit covers '+SIDE[side],side)
        # Local Y spans the shared T sections.
        start = R+(.22 if side%2==0 else .44)
        pitch = 1.092 if side%2==0 else 1.33
        if side%2==0:
            seams = [-13.49,-8.49,-4.225,.075,4.74,9.6,14.42,19.41,24.26,29.1]
            seams = [(y if side==0 else -y) for y in seams]
            nb = 12
        else:
            seams = [-4.28,.07,4.66]
            nb = 5 if side==3 else 18
        # Welds stop inside the web. No continuous bars across the well.
        for y in seams:
            b.box((start+nb*pitch/2,y,B-.003),(nb*pitch,.026,.011),'Mill scale')
            for k in rng.sample(range(nb),min(3,nb)):
                x = start+pitch*(k+.5)
                a = rng.uniform(-.04,.04)
                b.box((x+a,y+.006,B-.006),(rng.uniform(.21,.62),.042,.018),'Cold steel',.004)
        for i,(k,y) in enumerate(covers[side]):
            x = start+pitch*(k+.5)
            dx = pitch*.58
            dy = rng.uniform(.69,1.19)
            c.box((x,y,B-.012),(dx+.035,dy+.035,.026),'Joints')
            c.box((x,y,B-.034),(dx,dy,.024),'Cold steel' if i else 'Sill',.005)
            for sign in (-1,1):
                for j in (-1,0,1):
                    c.turn((x+sign*(dx*.5-.056),y+j*(dy*.5-.058),B-.046),2,
                           [(-.015,.021),(.003,.021)],'Mill scale',6,rng.random())
            if i:
                c.box((x,y,B-.049),(.237,.087,.013),'Black phosphate',.003)
                for v in (-1,1):
                    c.box((x+.09*v,y,B-.074),(.031,.038,.056),'Sill')
                c.box((x,y,B-.099),(.203,.045,.018),'Burnished',.005)
        b.put()
        c.put()

def lower_returns(d):
    """Folded closeout of the liner at the underside. The face nearest
    the camera in S2 carries the most stresses. Angle points all face away
    from the opening. The first flange centres are at R+.22 and R+.44."""
    rng = Random(SEED+1205)
    for side in range(4):
        b = Batch(d,'Lip closeout '+SIDE[side],side)
        capped = Batch(d,'Lock key '+SIDE[side],side)
        depth = .163 if side%2==0 else .305
        for j in range(5):
            width = base.WELL/5
            y = (j-2)*width
            z = B-rng.uniform(.013,.015)
            b.box((R+.06+depth/2,y,z),(depth,width-.011,.03),'Sill',.006,'Mill scale')
            b.box((R+.081,y,B-.047),(.04,width-.009,.064),'Mill scale',.006,'Burnished')
            for sign in (-1,1):
                y0 = y+sign*(width*.5-.106)
                capped.turn((R+.137,y0,B-.027),2,[(-.032,.032),(-.026,.04),(.002,.04)],
                           'Cold steel' if rng.random()<.76 else 'Scorched washer',6,rng.random())
        b.put()
        capped.put()


def yoke_cheeks(d):
    """Relieve the broad casting faces between three full-thickness ribs.
    The original projecting end-on attachment yokes keep their envelopes,
    landing positions, lock axes and shoulders against the kingpins."""
    import bmesh
    apron = d.metal('Cast cheek','515456',.33,.51)
    finish.cast_iron(d,apron)
    for o in d.c.objects:
        if o.name.startswith('DECK_Kingpin'):
            o.material_slots[0].material=d.mat['Cold steel']
        if o.name.partition('.')[0]=='DECK_Lock':
            o.material_slots[0].material=d.mat['Mill scale']
            m = o.modifiers.new('DECK_Forged radius','BEVEL')
            m.limit_method='ANGLE'
            m.width=.016
            m.segments=1
            m.harden_normals=True
        if not o.name.startswith('DECK_Clevis'): continue
        mesh = o.data
        mesh.materials[0] = apron
        mesh.materials.append(d.mat['Sill'])
        bm = bmesh.new()
        bm.from_mesh(mesh)
        for z in (1.48,2.94,4.13):
            bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                                   dist=.00001,plane_co=(0.,0.,z),plane_no=(0.,0.,1.))
        bm.normal_update()
        # Only the external cheek is relieved, by 31 mm. Keep the top full.
        faces = [f for f in bm.faces if abs(f.normal.y)>.99 and
                 f.calc_center_median().y*f.normal.y>.29 and f.calc_center_median().z<4.13]
        bmesh.ops.inset_individual(bm,faces=faces,thickness=.069,depth=0.)
        bmesh.ops.inset_individual(bm,faces=faces,thickness=.042,depth=-.031)
        for face in faces:
            face.material_index=1
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

def return_bends(d):
    """Return the outside ends of the existing yoke handrails to the
    landing. The old end was about 35 cm beyond it. Keep the same eight
    continuous rails, the same joints on the house and the same landings."""
    import bmesh
    mesh = d.c.objects['DECK_Pedestal.Zinc'].data
    tips = []
    corners = [((x+.29*(1 if x>0 else -1)),y+3.01*sign,sign)
               for x,y in base.FEET if y<0 or y>20 for sign in (1 if y>20 else -1,)]
    ix,j = 0,0
    while ix<len(mesh.polygons):
        n = len(mesh.polygons[ix].vertices)
        vv = mesh.vertices[j:j+2*n]
        ix += n+2
        j += 2*n
        if n!=8: continue
        p = sum((v.co for v in vv[:8]),Vector())*.125
        q = sum((v.co for v in vv[8:]),Vector())*.125
        for x,y,end in corners:
            if abs(p.x-x)>1.01 or abs(q.y-y-end)>.003 or abs(q.z-p.z)>.001:
                continue
            if abs(q.z-B-.44)>.001 and abs(q.z-B-.02)>.001:
                continue
            top = q.z>B+.25
            if abs(q.x-p.x)<.001 and abs(q.y-p.y)>1.5:
                target = y+end*(.432 if top else .511)
                for v in vv[8:]:
                    v.co.y += target-q.y
                if top:
                    tips.append((j-8,q.x,target,q.z,end))
            elif abs(q.x-p.x)>.94 and abs(p.y-q.y)<.001:
                for v in vv:
                    v.co.y -= .49*end
                    if top: v.co.z -= .087
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    original = list(bm.verts)
    for first,x,y,z,end in tips:
        last = original[first:first+8]
        cap = next(f for f in last[0].link_faces if len(f.verts)==8)
        bm.faces.remove(cap)
        # Circle axis follows the sweep from horizontal to vertical.
        for j in range(1,7):
            a = min(j,5)*pi/10
            height = z-.078*(1-cos(a)) if j<6 else B-.422
            row = []
            for k in range(8):
                rad = .023*sin(k*pi*.25)
                row.append(bm.verts.new((x+end*.023*cos(k*pi*.25),
                            y+end*(.078-rad)*sin(a),height-rad*cos(a))))
            for i in range(8):
                t = (i+1)%8
                bm.faces.new((last[i],last[t],row[t],row[i]))
            last = row
        bm.faces.new(last)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def nozzle_seats(d):
    """Dress the dry quench fittings. Rotate the shared dark bore closures
    up onto their original outlets. The mouth centres stay at NOZZLES."""
    b = Batch(d,'Quench mouth rings')
    rings = Batch(d,'Feed unions')
    rng = Random(SEED+671)
    m = d.c.objects['DECK_Deck iron.Flex'].data
    for i,p0 in enumerate(base.NOZZLES):
        p = Vector(p0)
        radial = Vector((p.x,p.y,0.)).normalized()
        stem = p+radial*.155
        u = (-radial*.155+Vector((0.,0.,.092))).normalized()
        # The shared 12-sided dark terminations were cut vertically.
        rot = (-radial).rotation_difference(u)
        for vert in m.vertices[24*i:24*i+24]:
            centre = Vector((p.x,p.y,p.z-Z))
            vert.co = centre+rot@(vert.co-centre)
        # A narrow steel lip, shadow recess and a flared outer ring.
        a = u.cross(Vector((0.,0.,1.))).normalized()
        v = u.cross(a)
        def circle(h,r):
            return [p+u*h+(a*cos(j*tau/14)+v*sin(j*tau/14))*r for j in range(14)]
        b.rings([circle(h,r) for h,r in ((-.035,.060),(-.031,.074),(.009,.074),(.015,.065),
                  (.015,.049),(.013,.046),(-.005,.046))],'Cold steel',closed=True)
        center = (stem.x,stem.y,Z)
        rings.turn(center,2,[(.043,.125),(.058,.124),(.07,.111)],'Sill',12)
        for n in range(4):
            angle = .24*pi+n*pi/2
            x,y = stem.x+.135*cos(angle),stem.y+.135*sin(angle)
            rings.turn((x,y,Z+.053),2,[(-.005,.014),(.015,.014)],'Cold steel',6,rng.random())
    m.update()
    b.put()
    rings.put()

def socket_feet(d):
    """The four corners of the shared upper instrumentation housings have
    a thin black isolation gasket. Clamps and feet keep the leads on steel."""
    brackets = Batch(d,'Camera shoe pads')
    screws = Batch(d,'Camera mount screws')
    rng = Random(SEED+611)
    for side in (-1,1):
        for i in range(2):
            x,y = side*(X-5.12-i*1.82),Y0+.37
            brackets.box((x,y,Z+.024),(.396,.445,.049),'Cold steel',.006)
            brackets.turn((x,y,Z),2,[(.044,.144),(.083,.121),(.117,.081)],
                          'Sill',12)
            brackets.box((x,y,Z+1.169),(.368,.42,.049),'Sill',.008)
            brackets.box((x,y,Z+1.195),(.455,.647,.024),'Cold steel')
            brackets.box((x,y,Z+1.231),(.453,.649,.029),'Sill')
            for k in (-1,1):
                for j in (-1,1):
                    screws.turn((x+k*.146,y+j*.16,Z+.052),2,
                               [(-.005,.024),(.021,.024)],'Mill scale',6,rng.random())
    brackets.put()
    screws.put()

def bearing_clips(d):
    """The visible seams on the pedestal heads are fits, not daylight.
    The caps have replaceable cheek packing, a small access joint and
    studs passing through the existing steel. No shoring below the slab.
    """
    rng = Random(SEED+4566)
    seats = Batch(d,'Bearing packing')
    fast = Batch(d,'Bearing studs')
    for x,y in base.FEET:
        if x<0: continue
        for axis,offset in ((0,1.89),(1,-2.025)):
            if axis and y>0: continue
            def point(h,u,z):
                if axis:
                    return (x+u,y+offset-h,B+z)
                return (x+offset+h,y+u,B+z)
            # Shim joint is staggered from the centre of the bearing.
            cut = rng.uniform(-.79,.62)
            end = 1.75 if axis else 1.94
            for k,(a,b) in enumerate(((-end,cut-.009),(cut+.009,end))):
                p = point(.013,.5*(a+b),-.621)
                seats.box(p,(b-a,.029,.184) if axis else (.029,b-a,.184),
                          'Mill scale' if k else 'Sill',.007)
                for t in (a+.119,(2*a+b)/3,(a+2*b)/3,b-.119):
                    at = point(.03,t,-.629)
                    h = rng.uniform(.041,.068)
                    fast.turn(at,axis,[(-h,.047),(.007,.047)] if axis else [(-.007,.047),(h,.047)],
                              'Cold steel' if rng.random()<.72 else 'Old weld',6,rng.random())
            # Corner blocks on the existing cap above the inspection rail.
            if not axis:
                for u in (-1.76,-1.23,.92,1.76):
                    seats.box(point(-.004,u,-.37),(.054,.224,.231),'Sill',.009)
                    fast.turn(point(.019,u,-.37),0,[(-.009,.053),(.043,.053)],
                              'Mill scale',6,rng.random())
    for x,y in base.STAYS:
        # Four machined corners outside the circular ram head.
        for i in (-1,1):
            for j in (-1,1):
                p=(x+i*.677,y+j*.648,B-.185)
                seats.turn(p,2,[(-.03,.091),(.004,.091)],'Mill scale',10)
                fast.turn(p,2,[(-.091,.049),(-.081,.063),(-.029,.063)],'Cold steel',
                          6,rng.random(),edge='Old weld')
    seats.put()
    fast.put()

def rib_laps(d):
    """Small clips at the horizontal butt welds by the service chases.
    Set them on the wing, inside the outer line of the rib flange.
    """
    rng = Random(SEED+146)
    lap = Batch(d,'Weld stops')
    caps = Batch(d,'Stop fasteners')
    for bay,k,sign in ((1,0,1),(2,0,-1),(2,1,-1),(4,1,1),(4,1,-1),
                       (5,0,-1),(8,1,1),(9,1,-1),(9,0,-1),(10,0,1),
                       (13,1,1),(14,1,-1)):
        x = X-SKIN
        y = Y0+.14+(Y1-Y0-.28)*bay/20
        z = (B+2.58,B+5.13)[k]
        h = rng.uniform(.334,.565)
        width = rng.uniform(.158,.248)
        cy = y+sign*(width/2+.034)
        lap.box((x+.012,cy,z),(.029,width,h),'Sill' if k else 'Cold steel',.006)
        lap.box((x+.06,y+.053*sign,z),(.1,.04,h-.017),'Mill scale',.005)
        for t in (-1,1):
            caps.turn((x+.022,y+sign*(width-.032),z+(h/2-.076)*t),0,
                      [(-.004,.033),(.04,.033)],'Cold steel',6,rng.random())
    # Return glands for the flexible leads to the unit housings.
    for sgn in (-1,1):
        p=(sgn*(X-3.74)+.41,Y0+SKIN,Z-.85)
        lap.box(p,(.37,.048,.34),'Cold steel',.006,axis=1)
        lap.turn(p,1,[(-.089,.104),(-.072,.136),(-.019,.136)],'Sill',14)
        caps.turn(p,1,[(-.143,.069),(-.135,.082),(-.082,.082)],'Mill scale',6,rng.random())
    lap.put()
    caps.put()

def lead_motion(o,idx):
    """Two cable bending modes under irregular pressure loading. Integrate
    damped responses once in physical time so even the accelerated cameras
    see the same impulse. Key the loose span only. End fittings stay fixed.
    """
    loop = o.name.startswith('DECK_Instrument loop')
    rng = Random(SEED+845+idx)
    pts = o.data.splines[0].points
    path = [Vector(pt.co[:3]) for pt in pts]
    along = [0.]
    for a,b in zip(path,path[1:]):
        along.append(along[-1]+(b-a).length)
    if along[-1]<.1: return
    o.shape_key_add(name='DECK_At rest',from_mix=False)
    keys = []
    o.data.shape_keys.name = 'DECK_Flexible '+o.name[5:]
    for j in range(2):
        key = o.shape_key_add(name='DECK_Bend '+str(j+1),from_mix=False)
        key.slider_min = -1.
        keys.append(key)
        for i,s0 in enumerate(along):
            u = s0/along[-1]
            gain = 16*u*u*(1.-u)**2
            if j==1: gain *= (u-.5)*5.
            amp = (.036 if loop else .083)*gain
            # Only motion across the front and a small lift. Keep the
            # original cable bight off the sharp outer edge of the deck.
            q = path[i]+Vector((amp,0.,amp*(.28 if j else .14)))
            key.data[i].co = q
    # Seeded irregular load sampled at 500 Hz, a damped oscillator per
    # bending mode. Pressure begins near the first escape under the deck.
    freq = rng.uniform(4.7,7.8) * (1.37 if loop else 1.)
    omega = (tau*freq,tau*freq*1.87)
    phase = [0.,0.]
    rate = [0.,0.]
    tick = -2520
    load = 0.
    def smooth(t):
        t = min(1.,max(0.,t))
        return t*t*(3.-2.*t)
    for frame,t in base.samples(-1,base.N+2):
        while tick<round(t*500):
            tick += 1
            now = tick/500
            strength = .24*smooth((now+5.04)/1.15)+.76*smooth((now+3.71)/1.49)
            load = .76*load+rng.gauss(0,.48)
            for j,w in enumerate(omega):
                force = (load if j==0 else rng.gauss(.0,1.))*strength
                rate[j] += (w*w*(force-phase[j])-.48*w*rate[j])/500
                phase[j] += rate[j]/500
        for j,key in enumerate(keys):
            v = phase[j]*(.74 if j==0 else .52)
            key.value = v/sqrt(1.+v*v)
            key.keyframe_insert('value',frame=frame)
    o.data.shape_keys.animation_data.action.name='DECK_Pressure on '+o.name[5:]


def renewed_flange_sections(d):
    """Scabbed ends of the flange under the west and south wings. Some
    retain just the short lap. Two have the longer, four bolt repair.
    """
    rng = Random(SEED+769)
    strips = Batch(d,'Flange lap returns')
    studs = Batch(d,'Lap keepers')
    # Longitudinal west members, then cross ribs on the two returns.
    work = [(0,-2.81,.84),(1,-2.69,.62),(1,2.73,1.18),(2,2.49,.79),
            (3,2.6,.58),(5,-1.71,.73),(6,-1.74,.85),(7,5.95,.57),
            (8,-6.29,1.07),(9,-6.12,.72),(11,.07,.66)]
    runs = [((-R-.22-i*1.092,y,B-.15),(0,1,0),length) for i,y,length in work]
    for side,i,x,length in [(-1,1,5.61,.57),(-1,2,5.58,.69),(-1,3,2.54,.53),
                            (1,1,4.35,.93),(1,1,3.53,.54),(1,3,2.64,.64)]:
        runs.append(((x,side*(R+.44+i*1.33),B-.15),(1,0,0),length))
    for p,along,length in runs:
        u = Vector(along)
        normal = Vector((0,0,-1))
        width = rng.uniform(.168,.201)
        v = u.cross(normal)
        size = (length,width,.027) if u.x else (width,length,.027)
        strips.box(p,size,rng.choice(('Cold steel','Sill','Mill scale')), .005,'Old weld')
        for sign in (-1,1):
            q = Vector(p)+sign*u*(length*.5-.082)+normal*.013
            for station in ((-.044,.044) if length>1. else (rng.uniform(-.01,.01),)):
                c = q+station*v
                studs.turn(c,2,[(-.008,.041),(.001,.041)],'Scorched washer',10)
                studs.turn(c,2,[(-.043,.026),(-.039,.032),(-.007,.032)],
                           'Cold steel' if rng.random()<.81 else 'Mill scale',6,rng.random())
    strips.put()
    studs.put()


def build():
    d = Set()
    palette(d)
    recess_stock(d)
    upset_heads(d)
    plate_courses(d)
    washers(d)
    repairs(d)
    keeper_keys(d)
    joining_straps(d)
    welds(d)
    edge_wear(d)
    flange_streaks(d)
    drains(d)
    third_tray(d)
    finish.liner(d,SEAMS,COURSES,PATCHES,WELDS)
    finish.deck(d,WET_SPOTS,COVERS)
    finish.walls(d)
    shared_edges(d)
    fascia(d)
    rib_details(d)
    access(d)
    service_chases(d)
    round_vertical_bearings(d)
    return_bends(d)
    yoke_cheeks(d)
    columns(d)
    pedestal_heads(d)
    bearing_clips(d)
    rib_laps(d)
    proper_laps(d)
    flange_joints(d)
    floor_laps(d)
    access_plugs(d)
    flange_ends(d)
    flange_fishplates(d)
    renewed_flange_sections(d)
    stay_seats(d)
    lower_returns(d)
    nozzle_seats(d)
    socket_feet(d)
    finish.feet(d)
    finish.small_steel(d)
