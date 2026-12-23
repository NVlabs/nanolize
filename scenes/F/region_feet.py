"""Eagle, deployed landing gear below the primary shafts (scene F).

Builds on shared.eagle via base. Local +Y, on *each pad*, is toward
the engine. The pad joint is at +100 mm in Eagle. All detailed sections
below are in mm, transferred to Blender metres in Part.mesh and place.
A probe's own -Z follows its locked axis, separate from the pad frame.
No deployment or touchdown keys here.
"""
import math
from math import cos, sin, pi, tau, radians, sqrt
import random
from types import SimpleNamespace
import bpy
from mathutils import Vector as V
import base
import shared

SEED = 19690720
LEGS = base.LEGS
WITH_PROBES = LEGS[1:]
R_PAD = base.PAD_D * 500.
PLANE_Z = tuple(-1000. * p[2] for p in base.PADS)
L_PROBE = base.PROBE_LEN * 1000.
# There is a short, fixed offset between the lock and straight tube on
# the flight gear (AS11-44-6574 and 6576). It runs towards the outside
# of the pad. Preserve pivot-to-contact distance and factory shaft cant.
OFFSET = 96.
REACH = sqrt(L_PROBE**2 - OFFSET**2)
R_TUBE = 16.
RIB_COUNT = BOLT_COUNT = 8
HEM_SECTIONS = 6
BOWL_TUCKS = 43
LOCK_LINKS = (-1, 1)
BALL_R = 93.5
FLANGE_R = 145.
WITNESS = tuple(radians(t) for t in (65, 155, 21, 110))
FERRULES = (412., 590., 1302.)
SCALLOPS = (29, 27, 32, 31)
FANS = (17, 14, 16, 15)
SIDE_STEPS = 304
INDEX_OFFSET = (0., .017, -.012, .009)
# Eight pieces cut around a pad. Two joints separate nickel from gold and
# one sits directly under the lead. These are column numbers on the hoop.
GORES = ((0, 29, 76, 121, 152, 182, 224, 273),
         (0, 40, 76, 122, 152, 199, 232, 262),
         (0, 27, 76, 115, 152, 181, 222, 254),
         (0, 43, 76, 126, 152, 192, 218, 269))
CRIMPS = (1,3,6)
# Slopes of the three compressed foil ends above the bead (rise/run).
# The change of reflected light comes from the viewing angle in the yaw.
ROLL = ((.14,.22,.012),(.09,.294,.17),(.23,.060,.17),(.105,.16,.29))
EYE_CLOCK = tuple(radians(t) for t in (57,121,57,122))
TURNS = (0, 16, 14, 17)
ORIGIN = (0, 0, 0)
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def part_objects(parent, label):
    """Only dress our own hardware, including when a neighbour links a copy."""
    members = base.collection('FEET').objects
    return sorted((ob for ob in parent.children
                   if ob.name in members and
                   ob.get('factory', '').split('.')[1:2] == [label]),
                  key=lambda ob: ob.name)


def one(parent, label):
    ob, = part_objects(parent, label)
    return ob


def place(ob, data, xyz=ORIGIN, angles=ORIGIN):
    # Replace detail in the native frame. Never alter either type of pivot.
    ob.data = data
    ob.modifiers.clear()
    ob.location = V(xyz) * .001
    ob.rotation_mode = 'XYZ'
    ob.rotation_euler = angles
    return ob


def add(label, parent, data, xyz=ORIGIN, angles=ORIGIN):
    ob = bpy.data.objects.new('FEET_' + label, data)
    base.collection('FEET').objects.link(ob)
    ob.parent = parent
    return place(ob, data, xyz, angles)


class Part:
    """Batch the little contacting parts of a fitting into one data block."""
    def __init__(self):
        self.v = []
        self.f = []
        self.mats = []
        self.mi = []
        self.smooth = []

    def index(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def row(self, points):
        i = len(self.v)
        self.v.extend(points)
        return list(range(i, len(self.v)))

    def face(self, ring, mat, smooth=False):
        self.f.append(tuple(ring))
        self.mi.append(self.index(mat))
        self.smooth.append(smooth)

    def join(self, a, b, mat, smooth=True, loop=True):
        n = len(a)
        variable = isinstance(mat, list)
        idx = None if variable else self.index(mat)
        for j in range(n if loop else n-1):
            k = (j+1) % n
            self.f.append((a[j], a[k], b[k], b[j]))
            self.mi.append(self.index(mat[j]) if variable else idx)
            self.smooth.append(smooth)

    def turn(self, profile, mat, n=24, at=ORIGIN, axis=Z, close=False,
             cap=True, spin=0., shape=None):
        """Turn a section (radius, Z [, material to next row]) about an axis."""
        cx, cy, cz = at
        circle = [(cos(spin+tau*i/n), sin(spin+tau*i/n)) for i in range(n)]
        rows, mats = [], []
        for p in profile:
            r, z = p[:2]
            v = []
            for j, (x, y) in enumerate(circle):
                a, b, h = r*x, r*y, z
                if shape:
                    a, b, h = shape(a, b, h, j, len(rows))
                if axis == X:
                    a, b, h = h, a, b
                if axis == Y:
                    a, b, h = b, h, a
                v.append((cx+a, cy+b, cz+h))
            rows.append(self.row(v))
            mats.append(p[2] if len(p)>2 else mat)
        for i in range(len(rows) if close else len(rows)-1):
            self.join(rows[i], rows[(i+1) % len(rows)], mats[i], n>8)
        if cap and not close:
            self.face(reversed(rows[0]), mat)
            self.face(rows[-1], mat)

    def block(self, center, size, mat, bevel=1.):
        """Sheared-off corners with a second bevel across the end faces."""
        x, y, z = center
        a, b, h = (s/2 for s in size)
        d = min(bevel, .7*a, .7*b, .8*h)
        rows = []
        for q, dz in ((.7*d,-h), (0,-h+.7*d), (0,h-.7*d), (.7*d,h)):
            u, v, c = a-q, b-q, d-.58*q
            rows.append(self.row([(x+xx,y+yy,z+dz) for xx,yy in (
                (-u+c,-v),(u-c,-v),(u,-v+c),(u,v-c),
                (u-c,v),(-u+c,v),(-u,v-c),(-u,-v+c))]))
        for lo, hi in zip(rows, rows[1:]):
            self.join(lo, hi, mat, False)
        self.face(reversed(rows[0]), mat)
        self.face(rows[-1], mat)

    def tube(self, points, radius, mat, sides=10):
        """Pre-baked pinned wire. Parallel transport the cross section."""
        line = [V(p) for p in points]
        a = V(X)
        rows=[]
        for j, point in enumerate(line):
            axis = (line[min(j+1,len(line)-1)]-line[max(j-1,0)]).normalized()
            if abs(a.dot(axis))>.997:
                a = V(Y)
            b = axis.cross(a).normalized()
            a = b.cross(axis).normalized()
            r = radius if isinstance(radius,(int,float)) else radius[j]
            rows.append(self.row([point+r*(cos(tau*k/sides)*a+sin(tau*k/sides)*b)
                                  for k in range(sides)]))
        for row, other in zip(rows,rows[1:]):
            self.join(row, other, mat, True)
        self.face(reversed(rows[0]),mat)
        self.face(rows[-1],mat)

    def mesh(self, label, crease=33.):
        me = bpy.data.meshes.new('FEET_' + label)
        me.from_pydata([(x*.001, y*.001, z*.001) for x,y,z in self.v], [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', self.mi)
        me.polygons.foreach_set('use_smooth', self.smooth)
        me.update()
        me.set_sharp_from_angle(angle=radians(crease))
        return me


def finishes():
    """Own the coatings but reuse the factory map and colour grades."""
    k = base.kit('FEET')
    def native(name):
        return bpy.data.materials['FEET_' + name]

    def skin(name, original, colour, roughness, metal, relief):
        m = original.copy()
        m.name = 'FEET_' + name
        m.diffuse_color = shared._rgba(colour)
        m.metallic = metal
        m.roughness = roughness
        for node in m.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                node.inputs['Base Color'].default_value = m.diffuse_color
                node.inputs['Roughness'].default_value = roughness
                node.inputs['Metallic'].default_value = metal
            elif node.type == 'MAP_RANGE':
                node.inputs[3].default_value = max(.06,roughness-.145)
                node.inputs[4].default_value = roughness+.145
            elif node.type == 'BUMP':
                node.inputs['Distance'].default_value *= relief
        return m

    thin = native('Kapton thin')
    mid = native('Kapton 2mil')
    heavy = native('Kapton 5mil')
    return SimpleNamespace(
        gold=skin('Pale film',thin,'F5CC71',.173,.966,.253),
        light=skin('Thin leaf',thin,'F8CF83',.157,.968,.20),
        oldgold=skin('Doubled leaf',mid,'DCAB58',.212,.935,.22),
        hot=skin('Fold return',mid,shared.KAPTON,.206,.945,.44),
        heat=skin('Inboard facing',mid,'8D8781',.338,.715,.135),
        nickel=skin('Nickel facing',thin,'A4A5A3',.231,.902,.205),
        soft=skin('Drawn nickel',thin,'B7B8B6',.277,.854,.19),
        satin=skin('Doubled nickel',thin,'898F93',.269,.915,.15),
        edge=skin('Burnished foil return',thin,'DBD8C9',.155,.955,.11),
        flat=skin('Bonded sole',mid,'F2CA73',.165,.95,.236),
        warm=skin('Left sole',mid,'EFA651',.17,.95,.225),
        glue=skin('Adhesive overlaps',mid,'975724',.303,.735,.121),
        dark=skin('Inside fold',heavy,'713B25',.315,.80,.30),
        wrap=skin('Probe film',heavy,'A66B40',.232,.911,.18),
        pale=skin('Probe film, light roll',heavy,'E9B865',.26,.806,.265),
        amber=skin('Probe film, amber roll',heavy,'C28A55',.247,.825,.21),
        lap=skin('Lap',mid,'D9AE74',.26,.76,.19),
        shiny=skin('Exposed tape edge',thin,'F6D995',.173,.936,.13),
        boot=skin('Switch cover',thin,'DFAD59',.221,.895,.263),
        zinc=k.mat('Stamped saddle','B9B8AA',.65,.33,noise=110,bump=.00008),
        dural=k.mat('Socket alloy',shared.DURAL,.72,.305,noise=48,bump=.00009),
        bright=k.mat('Specular land','F6F4EC',.94,.169,noise=125,bump=.00003),
        tin=k.mat('Tin plated','E4E2D6',.48,.33,noise=134,bump=.00004),
        plate=k.mat('Rolled stainless','CED3D1',.855,.264,noise=79,bump=.000047),
        pin=k.mat('Pin','78848A',.86,.322,noise=78),
        recess=k.mat('Parkerized','333234',.47,.48,noise=64),
        seal=k.mat('Gland',shared.CARBON,.045,.49,noise=147),
        band=skin('Draw tape',mid,'D6A057',.282,.734,.172),
        hem=skin('Drawn lip',thin,'E1BA7D',.242,.874,.188),
        lock=native('Probe alignment'),
    )


# Development of the folded blanket, starting *under* the edge of the sole.
# The short row spacing at the top makes a real return on the rim. Under the
# bonded face the grid only needs to follow the broad pressed metal shape.
SECTION = (
    (257,-91.8), (266,-96.7), (274,-97.75), (283,-96.7), (296,-94.7),
    (315,-93.0), (333,-88), (349,-83.2), (365,-77.5), (381,-70.5),
    (396,-61.6), (408,-53.6), (419,-44.5), (429,-34), (438,-23.6),
    (446,-13.2), (452,-3), (457,8), (460.2,18), (462.7,28),
    (463.8,35), (464.2,42), (463.9,49), (464.2,55), (464.7,61),
    (464.1,68), (462.8,72.1), (460.0,74.5), (452.4,75.3), (439,76.8),
    (431,75.4), (424,73.8), (419,71), (413,66.5), (404,62.2),
    (391,57), (375,53.2), (357,48.5), (336,43), (316,37.8),
    (294,32), (273,26.4), (253,22.8), (230,19.3), (211,16.6),
    (192,14.8), (175,12.8), (163,11.9), (153,11.3), (143,10.0),
    (138,7), (133,3), (126,-1.6), (123,-6.9), (123,-14.0)
)
LIP = 29
TOP = 34


def tuck_field(i, n):
    """Unequal tucks with a long tail on one side and darts branching off.

    Form a field on the developed sheet first. A crease can traverse many
    rows. The gathering is concentrated where the side turns under, leaving
    large uninterrupted flats in between. The last turn cinches at the cup.
    """
    rng = random.Random(SEED+457*i)
    kmax = len(SECTION)
    def blank():
        return [[0.] * n for _ in range(kmax)]
    field = blank()
    arc = [0.]
    for (r,z),(r1,z1) in zip(SECTION,SECTION[1:]):
        arc.append(arc[-1]+math.hypot(r1-r,z1-z))

    def tuck(u, vertex, reach, slope, width, depth, hand):
        for k, (r,z) in enumerate(SECTION):
            d = arc[k]-arc[vertex]
            fade = 1-abs(d)/reach
            if fade <= 0:
                continue
            radius = max(214,r)
            scale = n/(tau*radius)
            offset = (slope*d + 2.7*sin(d/19.+u))*scale
            jmid = u+offset
            w = max(1.12,width*scale*(.57+.43*fade))
            for j in range(math.floor(jmid-2*w),math.ceil(jmid+2*w)+1):
                v = hand*(j-jmid)/w
                if -.74 < v < 1.8:
                    # narrow nip, a raised face and a much slower relaxation
                    if v < 0:   t = -(1+v/.74)
                    elif v < .45: t = -1+3.7*v
                    else: t = .665*(1.8-v)/1.35
                    field[k][j%n] += depth*fade*t

    # Triangular gussets between broad, shallow facets on the side of the dish.
    for s in range(SCALLOPS[i]):
        a = (s+rng.random()*.86+.07)*n/SCALLOPS[i]
        hand = rng.choice((-1,1))
        vertex = rng.randrange(7,27)
        slope = rng.uniform(-.91,.83)
        reach = rng.uniform(62,181)
        w = rng.uniform(18,58)
        d = rng.uniform(5.6,14.8)
        tuck(a, vertex, reach, slope, w, d, hand)
        if rng.random()<.73:
            tuck(a+.76*hand, vertex, reach*.61, slope-.37*hand, w*.47, d*.71, hand)
    # A few tighter fan folds running into the bowl, easier on the rim.
    for j in range(BOWL_TUCKS):
        k = rng.randrange(29,51)
        tuck(rng.uniform(0,n), k, rng.uniform(45,180),
             rng.uniform(-1.05,1.05),rng.uniform(12,40),
             rng.uniform(4.1,10.4), rng.choice((-1,1)))
    if i:
        # Two pinches running from either edge of the hinge saddle.
        for hand in (1,-1):
            tuck(n*(.25+hand*.025), 9, 165, hand*.23, 19, 8 if i!=3 else 4, hand)
    # Relief cuts in the skirt are pressed into a few short darts. Each
    # fan originates on the side of the dish. Two ridges fork at the
    # turn-under, leaving broad reflecting planes between the ridges.
    for s in range(FANS[i]):
        k = rng.randint(8,17)
        u = (s+rng.uniform(.07,.96))*n/FANS[i]
        slope = rng.uniform(-.48,.46)
        hand = rng.choice((-1,1))
        deep = rng.uniform(7.,15.)
        tuck(u,k,rng.uniform(83,137),slope,19,deep,hand)
        tuck(u+hand*1.2,k,rng.uniform(62,127),slope-.54*hand,28,deep*.82,-hand)
        if s%3:
            tuck(u-hand*.83,k,81,slope+hand*.67,21,deep*.54,hand)
    # Wider, oblique pleats pulled away from the joins, as in LOOK 18.
    # A second dart on the underside closes against the first, making a
    # triangular facet. Leave the broad areas between the darts taut.
    for j, col in enumerate(GORES[i]):
        hand = (-1,1)[(j+i)%2]
        skew = hand*rng.uniform(.85,1.68)
        u = col+rng.uniform(-6,7)
        start = rng.randint(6,11)
        tuck(u,start,rng.uniform(84,175),skew,34.,12.,hand)
        tuck(u,start+1,rng.uniform(72,127),-.4*skew,29.,9.,-hand)
        tuck(col-2*hand,23,98,.21*hand,23,8.,hand)
        tuck(col+1,28,72,-.65*hand,34,10.,-hand)
    return field


class Dish:
    """Sampled cross-sections and local normals shared by all the sewn laps."""
    def __init__(self, i, m):
        self.i, self.m, self.n = i, m, SIDE_STEPS
        self.rows = []
        self.normal = []
        rng = random.Random(SEED+i*1867)
        draw = random.Random(SEED+3181*i)
        phase = rng.uniform(0,tau)
        crescent = INDEX_OFFSET[i]
        crimp = tuck_field(i,self.n)
        # Flat seats under three folded tabs. Ease the turn-in on both
        # sides of a tab so the retaining strip stays continuous below.
        self.pressed = [min(1.,max(0.,(4-min(abs(k-GORES[i][j])
                            for j in CRIMPS))*.5)) for k in range(self.n)]
        for j,(rr,h) in enumerate(SECTION):
            ra, za = SECTION[max(0,j-1)]
            rb, zb = SECTION[min(j+1,len(SECTION)-1)]
            length = math.hypot(rb-ra,zb-za)
            nx, nz = (zb-za)/length, (ra-rb)/length
            lip = math.exp(-((j-LIP)*.135)**2)
            neck = min(1., max(0,(len(SECTION)-2-j)/6))
            amp = min(1.,max(0.,(j-1)*.20)) * neck
            row, normal = [], []
            for k in range(self.n):
                a = tau*k/self.n + crescent
                # A gentle draw along the bias. Keep the taped edges intact.
                hand = min(1.,min(k%(self.n//2),self.n//2-k%(self.n//2))*.17)
                a += (rng.uniform(-.226,.226)*tau/self.n
                      + .016*sin(3*a+j*.081+phase)*hand*amp)
                if j<32:
                    # A curved cut at either end of the plated sector. The
                    # shoulder and rim were closed separately from the sole.
                    a += cos(a)**4 * (.057*sin(j*.159+i*2.1+1.3)
                                        +.023*sin(j*.296+phase))*amp
                x, y = cos(a), sin(a)
                wave = (2.6*sin(9*a+.08*j+phase)+1.8*sin(5*a-.16*j+phase)
                        +1.5*sin(14*a+.53*j+i)+.88*sin(37*a-.20*j+i))
                kick = 1.0 if j<TOP else 1.57
                noise = rng.uniform(-kick,kick)*.46
                inboard = k<self.n//2 and j<32
                if inboard:
                    delta = (.96*wave+1.5*crimp[j][k]+.92*noise)*amp
                else:
                    delta = (.69*wave+1.71*crimp[j][k]+.88*noise)*amp
                    delta += amp*(1.33*abs(sin(19*a+.31*j))-1.)
                # Clamp the stroke near the thin lip without flattening the foil.
                if j<TOP:
                    limit = 10.2 if inboard else 12.
                    if delta<0.:
                        limit += 4.6*math.exp(-((j-14.)*.126)**2)
                    delta = limit*math.tanh(delta/limit)
                    delta *= 1-(.24 if inboard else .213)*lip
                else:
                    delta = 10.5*math.tanh(delta/10.5)
                # Seat the small circular reinforcement close to the rim.
                if 10<=j<=23:
                    span = math.hypot((a-EYE_CLOCK[i])*455.,(j-16)*12.)
                    delta *= .16+.84*min(1.,max(0.,(span-29.)/39.))
                # At the two lines where the layers meet the surplus is taped flat.
                if j<34:
                    if k in GORES[i]:
                        delta *= .31
                    elif (k+1)%self.n in GORES[i] or k-1 in GORES[i]:
                        delta *= .57
                r = (R_PAD-470.) + rr+nx*delta + amp*(.72*sin(4*a+phase)+.45*noise)
                z = h+nz*delta + amp*(.85*sin(3*a-phase)+.43*noise)
                # Do not align the tips of the small facets on latitude
                # rings. Pull them across the slope of the dish, clear of
                # the binding, the wire chase and the flat bearing land.
                if 3<j<18 or 23<j<32:
                    slip = draw.uniform(-.13,.13)*length
                    slip *= min(1., abs(k-self.n//4)*.15, (j-3)/4.)
                    r -= nz*slip
                    z += nx*slip
                if r>453.:
                    r = 453.+13.3*math.tanh((r-453.)/12.8)
                if 17<=j<=26:
                    r -= max(0.,r-461.6)*self.pressed[k]*min(1.,(j-16)/3.,(27-j)/4.)
                if z>72.:
                    z = 72.+6.4*math.tanh((z-72.)/6.4)
                # A smaller fold at the perimeter of the bearing plate.
                if j<=6:
                    z = max(z,-98.5+.46*max(0,j-3))
                if j<20 and i and y>.96:
                    # Pull the film flush against the mounting pad under the hinge.
                    f = max(0.,1-abs(r-335.)/59.)*max(0.,1-abs(r*x)/83.)
                    z += f*(-85-z)
                if i and 9<j<37:
                    # Compress the blanket into a shallow channel. The lead
                    # crosses the rolled edge at almost the same diameter.
                    w = min(1.,(j-9)/7.,(37-j)/6.)
                    d = 9.25*w*math.exp(-((k-self.lead_col(j))/(self.n*.00775))**2)
                    r -= nx*d
                    z -= nz*d
                row.append(V((r*x,r*y,z)))
                normal.append(V((nx*x,nx*y,nz)))
            self.rows.append(row)
            self.normal.append(normal)

    def sample(self, j, k, height):
        """Bilinear coordinates on the blanket, also used at bias-cut ends."""
        a = math.floor(j)
        b = min(len(SECTION)-1,a+1)
        i = math.floor(k)
        x, y = i%self.n, (i+1)%self.n
        f, g = k-i, j-a
        def loc(r):
            q = self.rows[r][x].lerp(self.rows[r][y],f)
            if height:
                q += height*self.normal[r][x].lerp(self.normal[r][y],f)
            return q
        return loc(a).lerp(loc(b),g)

    def skin(self):
        p, m = Part(), self.m
        rows = [p.row(row) for row in self.rows]
        # The nickel sector towards the hot end remains intact.
        # Different draw on each piece, with one dimmer folded underlap.
        keys = GORES[self.i]
        panels = (m.nickel,m.soft,m.nickel,m.satin,m.gold,m.light,m.gold,m.oldgold)
        panel = [max(u for u,a in enumerate(keys) if a<=k) for k in range(self.n)]
        for j in range(len(rows)-1):
            mats = []
            for k in range(self.n):
                if j<32:
                    slot = panel[k]
                    # Shift the inserted foil pieces from one shoe to the next.
                    t = (slot+self.i)%4 + (4 if slot>3 else 0)
                    mat = panels[t]
                    if j==2 and slot in (1,3,4,7):
                        mat = m.nickel if slot<4 else m.gold
                    if j==19:
                        mat = m.pin if slot<4 else m.dark
                else:
                    mat = m.gold
                    if j>=48 or (self.i in (1,2) and j in (33,34)
                                         and .11*self.n<k<.383*self.n):
                        mat = m.hot
                if 16<=j<29 and self.i in (1,2) and abs(k-self.n//4)<.021*self.n:
                    mat = m.dark
                mats.append(mat)
            p.join(rows[j],rows[j+1],mats)
        # Back the two edges where the film turns under.
        p.join(rows[-1],rows[0],m.heat,False)
        return p.mesh('Pad blanket · '+LEGS[self.i],54.)

    def hem(self, a, b, index):
        """Rolled lip lies over the skirt. End of each strip tucks under the next."""
        p, m = Part(), self.m
        tone = m.hem if a<self.n//2 else m.hot
        rows = []
        contour = ((19.79,-1.), (19.79,1.6), (19.92,2.9), (20.12,3.6),
                   (22.07,3.95), (22.32,3.5), (22.59,2.1), (22.59,-.9))
        for j,h in contour:
            row=[]
            for k in range(a,b+3):
                height = h + .61*sin(k*.67+self.i) + .29*sin(k*2.48+j*1.2)
                if k<=a+2:
                    height -= (2.5 if k<=a+1 else 1.7)
                dy = (.39*sin(.096*k+self.i)+.24*sin(.183*k+index)
                      +.155*sin(.67*k+j*.32+index)+.079*sin(k*3.08+j))
                row.append(self.sample(j+dy,k,height-1.1*self.pressed[k%self.n]))
            rows.append(p.row(row))
        for j in range(len(rows)-1):
            coat = (m.glue,m.dark,m.shiny,tone,m.shiny,m.gold,tone)[j]
            p.join(rows[j],rows[j+1],coat,True,False)
        p.join(rows[-1],rows[0],tone,False,False)
        p.face([row[0] for row in rows],tone)
        p.face([row[-1] for row in rows[::-1]],tone)
        return p.mesh('Rolled edge · '+LEGS[self.i]+' %d'%index,44.)

    def joins(self, pad):
        """Short, doubled-up selvages at the joins between skirt panels.

        Most of each one is pressed into the blanket. A short length of
        adhesive and a folded, faceted tab capture the outer ends of the
        film against the retaining bead. The face of the tab is formed
        across the crease, not crinkled in exactly the same way as the skirt.
        """
        i, m = self.i,self.m
        rng = random.Random(SEED+37*i)
        p = Part()
        for j in (1,3,5,6,7):
            k = GORES[i][j]
            lo, hi = rng.choice((4,5,6)),rng.choice((16,18,19))
            tone = (m.soft if (i+j)%3 else m.satin) if j<4 else (
                m.oldgold if (i+j)%2 else m.light)
            self.strap(p,k-1,k+1,lo,hi,tone,2.24,rng.uniform(-.85,.66))
            if j in (1,3,6) or (i+j)%3==0:
                y = rng.randrange(8,14)
                self.strap(p,k-3,k+3,y,y+1,m.hem if j<4 else m.band,
                           3.4,rng.uniform(-.6,.75))
            if j not in CRIMPS:
                continue
            # The doubled strip over the hem turns through several planar
            # facets. Keep a dark line under the little return.
            rows = []
            tilt = rng.uniform(-.74,.82)
            grade = (m.edge if j==3 else m.satin) if j<4 else m.shiny
            # A short return below the binding and a burnished land above
            # it. A real plane here gives a single small glint which follows
            # the turn, in contrast to the many soft facets of the leaf.
            slope = ROLL[i][CRIMPS.index(j)]
            a = k*tau/self.n + INDEX_OFFSET[i]
            outward,across = V((cos(a),sin(a),0)),V((-sin(a),cos(a),0))
            for v,(row,h) in enumerate(((16.4,-2.),(16.5,1.7),(18.5,2.6),
                                        (19.26,3.),(19.94,5.5),(20.22,5.9),
                                        (21.28,5.4),(22.3,5.4),
                                        (23.1,3.3),(25.,2.6),(26.,-2.))):
                x = k+v*tilt/10.
                ends = [self.sample(row+.135*d,x+d,h) for d in (-2.,2.)]
                pts = [ends[0]]
                for d in (-1,0,1):
                    mid = self.sample(row+.135*d,x+d,h+(.74 if d==0 else .22))
                    pts.append(mid.lerp(ends[0].lerp(ends[1],.25*(d+2)),.33))
                pts.append(ends[1])
                if 3<=v<=6:
                    z0 = SECTION[int(row)][1]+(row%1)*(SECTION[int(row)+1][1]-SECTION[int(row)][1])
                    for d in (-1,0,1):
                        y = d*8.9 + .5*tilt
                        z = z0 + (.55+tilt)*d
                        if v<=4:
                            r = R_PAD-1.5+(.84 if j==1 else .71)*(z-34.5)
                        else:
                            r = R_PAD-.65-slope*(z-37.25)
                        r += -.029*y+.083*abs(d)
                        pts[d+2] = r*outward+y*across+V((0,0,z))
                for vtx in pts:
                    r = math.hypot(vtx.x,vtx.y)
                    if r>R_PAD:
                        vtx.x*=R_PAD/r
                        vtx.y*=R_PAD/r
                rows.append(p.row(pts))
            for q,(a,b) in enumerate(zip(rows,rows[1:])):
                coat = m.lap if q in (1,2) else grade
                if q in (3,5):
                    coat = [grade,m.bright,m.plate,grade]
                p.join(a,b,coat,False,False)
            p.join(rows[-1],rows[0],tone,False,False)
            p.face([r[0] for r in rows],tone)
            p.face([r[-1] for r in reversed(rows)],tone)
        add('Panel returns '+LEGS[i],pad,p.mesh('Panel returns '+LEGS[i],27.))

    def strap(self, p, a,b, low, high, mat, dz=1.32, rake=0.,fit=None):
        """Hand-cut patches rolled over the skin, with turned-in edges."""
        rng = random.Random(SEED+int(243*a+71*high)+self.i)
        rows, backing = [], []
        dr = rng.uniform(-.09,.09)
        for j in range(low, high+1):
            points, inner = [], []
            for k in range(a,b+1):
                u = (k-a)/(b-a)
                v = (j-low)/(high-low)
                dy = (u-.5)*.46 + rng.uniform(-.08,.08) if j in (low,high) else 0.
                dx = rake*(v-.5) + dr*u
                if fit:
                    width, length, off, shift = fit
                    dx += (width-1)*(k-(a+b)*.5)+off
                    dy += (length-1)*(j-(low+high)*.5)+shift
                t = dz + rng.uniform(-.17,.17) - (.28 if k in (a,b) else 0)
                # Flatten the plies where they run under the rolled bead.
                if 19<=j<=23:
                    t = min(1.45,t)
                pt = self.sample(j+dy,k+dx,t)
                pt.z = max(-99.76, pt.z)
                points.append(pt)
                inner.append(self.sample(j+dy,k+dx,-.48))
            rows.append(p.row(points))
            backing.append(p.row(inner))
        for j in range(len(rows)-1):
            p.join(rows[j],rows[j+1],mat,True,False)
            # Keep the same split diagonal in both surfaces. Reversing
            # the rows on a warped quad would drive the back through the face.
            a0, a1 = backing[j], backing[j+1]
            for k in range(len(a0)-1):
                p.face((a0[k],a1[k],a1[k+1],a0[k+1]),mat)
        def border(run):
            return run[0][:-1]+[r[-1] for r in run[:-1]]+run[-1][:0:-1]+[r[0] for r in run[:0:-1]]
        p.join(border(backing),border(rows),mat,False)

    def lead_col(self, j):
        sign = (1,-1,1,-1)[self.i]
        return self.n//4 + sign*self.n/240.*(1.45*sin(.181*(j-9))+.36*sin(.72*j+self.i))

    def connection(self, pad):
        """Armoured lead on the inboard blanket. See the dark bridge in LOOK 14."""
        p, m = Part(), self.m
        i = self.i
        idx = (1,-1,1,-1)[i]
        # From the captured ferrule of the hinge over the lip and under
        # the primary's sleeve, drawn taut under four pieces of tape.
        from_pad = one(pad, LEGS[i]+' Probe pivot').location*1000
        lead = self.lead_col
        pts = [from_pad + V((0,18,-11)),from_pad + V((0,33,-9))]
        for j in range(8,51):
            raw = self.sample(j,lead(j),5.38)
            if j in (19,20,21,22,23):
                raw += self.normal[j][self.n//4]*3.5
            pts.append(raw)
        pts.extend([V((-14*idx,136,26)),V((-11*idx,131,41)),V((-10*idx,122,67))])
        # A cable spans the smaller creases, it doesn't copy each wrinkle.
        for _ in range(2):
            pts = [pts[0]] + [.24*a+.52*b+.24*c for a,b,c in zip(pts,pts[1:],pts[2:])] + [pts[-1]]
        p.tube(pts,6.35,m.recess,12)
        p.tube([v+V((6.1*idx,0,0)) for v in pts],2.82,m.dark,8)
        # Little wraps around the cable and the short flaps attaching it
        # to the blanket. Back each saddle into the insulation.
        for j in (11,17,29,40):
            u = j-6
            t = (pts[u+1]-pts[u-1]).normalized()
            p.tube([pts[u]+v*t for v in (-6.6,-5.75,5.75,6.6)],
                   (7.3,8.4,8.4,7.3),m.band,12)
            for s in (-1,1):
                a, b = round(lead(j)), round(lead(j)+2.32*s)
                self.strap(p,min(a,b),max(a,b),j-1,j+1,m.band,2.62,.14)
        p.tube([from_pad+V((0,15,-11)),from_pad+V((0,23,-11)),
                from_pad+V((0,36,-8))],(12,13.,11.4),m.zinc,16)
        add('Contact lead '+LEGS[i],pad,p.mesh('Contact lead '+LEGS[i],48.))

    def eyelet(self, pad):
        """Low round reinforcement and the three catches under the binding.

        Shape follows the reference view of the inboard sector on the ground.
        Its clock angle on the four different pads is a reconstruction.
        """
        p,m = Part(),self.m
        # s runs along the meridian of the dish, divided at the tangent.
        arc = [0.]
        for (ra,za),(rb,zb) in zip(SECTION,SECTION[1:]):
            arc.append(arc[-1]+math.hypot(rb-ra,zb-za))
        def seat(x,z,d):
            goal = arc[16]+z
            j = next(k for k,v in enumerate(arc) if v>=goal)
            q = j-1 + (goal-arc[j-1])/(arc[j]-arc[j-1])
            k = (EYE_CLOCK[self.i] + x/452.) * self.n/tau
            return self.sample(q,k,d)
        # Soft flange takes up the allowance of the layer below.
        rows, colours = [], []
        for r,d,mat in ((40,-4,m.heat),(42,1.6,m.heat),(40,2.6,m.pin),
                        (36,2.5,m.heat),(27,2.66,m.heat),(18,3.1,m.heat),
                        (10,3.37,m.pin),(6,3.5,m.recess)):
            row = [seat(r*cos(tau*j/32),r*sin(tau*j/32),d) for j in range(32)]
            rows.append(p.row(row))
            colours.append(mat)
        for j in range(len(rows)-1):
            p.join(rows[j],rows[j+1],colours[j])
        p.face(reversed(rows[0]),m.heat)
        p.face(rows[-1],m.recess)
        for j in range(3):
            a = j*tau/3+.28
            x,z = 22*cos(a),22*sin(a)
            pts = [seat(x,z,q) for q in (-1,3.6,5.4,6.2)]
            p.tube(pts,(6.4,6.4,5.1,3.3),m.tin if not j else m.zinc,12)
        # Tiny bright rim around the centre of the three studs.
        p.tube([seat(0,0,h) for h in (2.,4.3,4.7)],(8.,8.,7.),m.pin,16)
        p.tube([seat(0,0,h) for h in (3.4,4.91)],5.,m.seal,16)
        add('Rim reinforcement '+LEGS[self.i],pad,p.mesh('Reinforcement '+LEGS[self.i]))

    def joint(self, j):
        # The axial welds in AS11-44-6574 show a row of shorter amber tabs
        # over the boundary between folded nickel and gold foil.
        m, p = self.m, Part()
        if j<2:
            col = j*self.n//2
            self.strap(p,col-1,col+1,2,19,m.nickel,.98,-.24)
            self.strap(p,col-1,col+1,23,34,m.nickel,1.10,.30)
            rng = random.Random(SEED+77*self.i+13*j)
            for start in (3,7,11,16,25,31):
                fit=(rng.uniform(.74,1.04),rng.uniform(.54,.87),
                     rng.uniform(-.39,.36),rng.uniform(-.65,.61))
                mat = m.band if rng.random()<.55 else m.lap
                self.strap(p,col-2,col+2,start,start+2,mat,1.77,rng.uniform(-.63,.67),fit)
        else:
            # Central radial lap. On three pads the probe harness runs over it.
            col = self.n//4
            self.strap(p,col-2,col+2,2,19,m.heat,1.48,-.21)
            self.strap(p,col-2,col+2,23,35,m.heat,1.48,.39)
            for start in (6,11,16,27):
                self.strap(p,col-3,col+3,start,start+1,m.band,2.45,-.1)
        return p.mesh('Laps · '+LEGS[self.i]+' %d'%j,47.)


def sole_data(dish):
    """A pressure-bonded sole. Pull the creases away from the tape ends.

    The periphery is pressed against the wrapped shoulder. The sole stays at
    the common landing datum even at the tips of the folded tape.
    """
    i, m = dish.i, dish.m
    rng = random.Random(SEED+531*i)
    p = Part()
    n = SIDE_STEPS//2
    floor = PLANE_Z[i]
    warm = m.warm if i==1 else m.flat
    phase = INDEX_OFFSET[i]
    offset = (64.,29.,42.,47.)[i]
    press = rng.uniform(-pi,pi)
    offsets = ((-231,-146,32,77,212),(-208,-29,166,215),
               (-228,-119,-63,121,227),(-215,-41,53,178))
    # Several facets share the pointed end of a fold. Long, divergent
    # creases die out before they reach the hard face around the centre.
    darts = []
    for k in range(14):
        a = (k+rng.uniform(.11,.97))*tau/14
        along = rng.uniform(-.77,.75)
        sign = -1 if along>0 else 1
        for j in range(1 if k%4==0 else 2):
            darts.append((cos(a),sin(a),along+j*.66*sign,rng.uniform(75,214),
                          rng.uniform(8,19),rng.uniform(5.4,10.4),sign))
    # Long, low ridges where the film has been drawn towards the cross
    # tapes. Bias the pull towards the centre of the plate.
    tension = []
    pull = random.Random(SEED-213*i)
    for x0 in offsets[i][1:-1]:
        for side in (-1,1):
            span = side*pull.uniform(92.,202.)
            tension.append((x0,span, -x0*.003+pull.uniform(-.43,.36),
                            pull.uniform(8.,16.),pull.uniform(7.,12.)))

    def xyz(x, y, rough=0.):
        r = math.hypot(x,y)
        allowance = max(0.,1-(r/277.)**2)
        bow = (offset + 7.*sin(x*.026+press) + 9.*sin(x*.011+press))*allowance
        # The faces are pressed down by the lap across the middle and
        # by the turned edge at the shoulder. Folds have a steep flank
        # and a long, low back. The polished facets return sky or rock.
        line = min(1.,abs(y)/42.)**1.45
        free = min(1.,max(0.,(259.-r)/30.))
        puck = 1.35*sin(.027*y+press+.012*x)*sin(.037*x+.023*y)
        puck += 1.02*cos(.022*x-.034*y+press)
        puck += 1.61*abs(sin(.042*x+.020*y+sin(.03*y)+press))
        h = puck-.66
        for c,s,slope,span,width,height,sign in darts:
            d = 273.-x*c-y*s
            if 0.<d<span:
                q = d/span
                t = sign*(y*c-x*s-slope*d)/(width*(1.-.54*q))
                if -2.<t<3.:
                    peak = max(0.,1.+.5*t) if t<0 else max(0.,1.-1.75*t)
                    valley = max(0.,1.-abs(t-.86)*.75)
                    h += height*(peak-.52*valley)*min(1.,d/40.)*(1.-q*q)
        for x0,span,slope,width,depth in tension:
            u = y/span
            if .08<u<1.:
                t = (x-x0-slope*abs(y))/(width*(1.-.48*u))
                if -2.<t<2.:
                    h += sin(pi*u)*depth*(max(0.,1.-abs(t))-.59*max(0.,1.-abs(t+.86)))
        h = 9.4*math.tanh(h/9.4)
        z = -96.6 + .84*sin(x*.056+press) + line*(h+rough)
        z = z*free+(-98.83+.51*cos(.056*y-.032*x))*(1.-free)
        if r>271.:
            z += .094*(r-271.)
        yy = y+bow + allowance*2.1*sin(.058*x+.018*y+press)
        return (x*cos(phase)-yy*sin(phase), x*sin(phase)+yy*cos(phase), z)

    rows = []
    radial = (5,21,40,59,79,99,119,136,153,172,189,205,222,237,247,256,264,270,275,278)
    for j,r in enumerate(radial):
        row=[]
        for k in range(n):
            a = tau*k/n
            u = min(1.,j/4.)*min(1.,(len(radial)-j)/4.)
            rad = r+u*rng.uniform(-3.1,3.1)
            x,y = rad*cos(a),rad*sin(a)
            xs,ys,h = xyz(x,y,u*rng.uniform(-.28,.32))
            # Reserve the bottom fraction of a millimetre for the tape
            # layers. Avoid coplanar patches at the low points.
            row.append((xs,ys,max(h,floor+.48)))
        rows.append(p.row(row))
    # The top of the shoe has to clear the deepest crease from below.
    for r,z in ((278,-95.),(267,-89.),(244,-82.)):
        rows.append(p.row([(r*cos(phase+tau*k/n),r*sin(phase+tau*k/n),z)
                           for k in range(n)]))
    mats = [m.nickel]*(n//2)+[warm]*(n//2)
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        p.join(a,b,mats)
    p.face(reversed(rows[0]),warm)
    p.face(rows[-1],m.heat)

    # Swept heat-shield seam. The narrow edge changes slope where the
    # blanket doubles back. A few cross strips close it at unequal intervals.
    def lap(lo,hi,yl,yh,columns,tone,dz,rake):
        front,back = [],[]
        for w,y in enumerate((yh,(yh+yl)*.5,yl)):
            outer,inner = [],[]
            for k in range(columns+1):
                x = lo+k*(hi-lo)/columns + y*rake
                xx,yy,h = xyz(x,y)
                outer.append((xx,yy,max(floor+(.25 if dz<2. else 0.),
                                        h-dz-(.51 if w==1 else 0.))))
                inner.append((xx,yy,h+2.7))
            front.append(p.row(outer))
            back.append(p.row(inner))
        for j in (0,1):
            p.join(front[j],front[j+1],tone[j],True,False)
            p.join(back[j+1],back[j],tone[j],False,False)
        def rim(q):
            return q[0]+[q[1][-1]]+q[2][::-1]+[q[1][0]]
        p.join(rim(back),rim(front),tone[0],False)
    lap(-268,268,-11,9,44,(m.satin,m.edge),1.1,.075)
    for j,x in enumerate(offsets[i]):
        x += rng.uniform(-5.,7.)
        w = rng.uniform(8.,13.)
        tone = (m.band,m.hem,m.lap,m.soft,m.band)[(i+j)%5]
        lap(x-w,x+w,-rng.uniform(15.,27.),rng.uniform(16.,26.),4,
            (tone,tone),2.36,rng.uniform(-.36,.41))
    # Small returns of the separate skirt pieces trapped under the
    # applied strips. Each one bridges the actual shoe/blanket overlap.
    for j, col in enumerate(GORES[i]):
        centre = round(col/2)
        end = rng.choice((13,14,15,16))
        outer = rng.choice((5,6,7,8))
        tone = (m.band,m.soft,m.satin,m.heat,m.glue,m.oldgold,m.shiny,m.band)[j]
        a, b = [], []
        for k in range(end,19):
            path = [V(p.v[rows[k][(centre+t)%n]]) for t in (-1,0,1)]
            a.append(p.row([(v.x,v.y,max(floor+.09,v.z-1.55)) for v in path]))
            b.append(p.row([(v.x,v.y,v.z+3.) for v in path]))
        for k in range(3,outer+1):
            path = [dish.sample(k,2*centre+t,h) for t,h in ((-2,1.87),(0,2.7),(2,1.87))]
            a.append(p.row([(v.x,v.y,max(floor+.09,v.z)) for v in path]))
            b.append(p.row([dish.sample(k,2*centre+t,-2.) for t in (-2,0,2)]))
        for k in range(len(a)-1):
            p.join(a[k],a[k+1],tone,True,False)
            p.join(b[k+1],b[k],tone,False,False)
        def edge(path):
            return path[0][:-1]+[r[-1] for r in path[:-1]]+path[-1][:0:-1]+[r[0] for r in path[:0:-1]]
        p.join(edge(b),edge(a),tone,False)
    return p.mesh('Sole · '+LEGS[i],22.)


def dress_pad(pad,i,m):
    dish = Dish(i,m)
    place(one(pad,'Pad blanket'),dish.skin())
    place(one(pad,'Sole'),sole_data(dish))
    rng = random.Random(SEED+i)
    end = SIDE_STEPS//2
    half = HEM_SECTIONS//2
    stops = [k*end + round(j*end/half) + (rng.randint(-8,8) if j else 0)
             for k in range(2) for j in range(half)] + [SIDE_STEPS]
    for j,ob in enumerate(part_objects(pad,'Folded hem')):
        place(ob,dish.hem(stops[j],stops[j+1],j))
    for j,ob in enumerate(part_objects(pad,'Splice')):
        place(ob,dish.joint(j))
    dish.joins(pad)
    dish.eyelet(pad)
    if i:
        dish.connection(pad)


def rim_height(sine):
    """Lower the retainer toward the inclined primary shaft on the +Y side."""
    return 48. - 21.5*max(0.,sine)**2 + 2*max(0.,-sine)


def bearing_section(x, y, z, j, k):
    # Let the contact surface follow the sphere all the way around.
    r = math.hypot(x,y)
    w = min(1.,max(0.,(z-17.)/30))
    dh = (rim_height(y/r)-48.) * w
    dz = z + dh
    dr = sqrt(BALL_R**2-dz**2) - sqrt(BALL_R**2-z**2)
    return x*(1+dr/r), y*(1+dr/r), dz


def socket_data(m,i):
    p = Part()
    def cut_flat(x,y,z,j,k):
        x,y,z = bearing_section(x,y,z,j,k)
        cs, sn = cos(WITNESS[i]), sin(WITNESS[i])
        cut = max(0.,x*cs+y*sn-FLANGE_R+2.6)
        return x-cut*cs, y-cut*sn, z
    p.turn([(136,7),(143,9.5),(145,11),(145,15.1,m.bright),
            (143.5,16.4),(115.8,16.4),(112,17),(109,20),(104.4,40),
            (103.4,45),(101.3,48),(93,48,m.pin),(92,46,m.recess),
            (93,42,m.pin),(91,39),(88,39),(94.7,17),(95,1),(134,1)],
           m.dural,80,close=True,shape=cut_flat)
    p.turn([(140,9.2),(145,10.1),(145,11.6),(142,12.0)],m.bright,80,
           close=True,shape=cut_flat)
    return p.mesh('Pressed socket · '+LEGS[i])


def bearing_data(m):
    p = Part()
    rows = [(94.,-31),(121,-27),(140,-16),(145,-2),(149,5),
            (148,9),(143,11),(136,10),(127,8),(94,8)]
    p.turn(rows, m.pin,64, close=True)
    p.turn([(147,6),(150,6.2),(150,8),(145,8)],m.seal,64,close=True)
    return p.mesh('Cup seat')


def ball_data(m):
    p = Part()
    # Only the crown is exposed in the cutout. Keep a few rings below.
    section = [(BALL_R*cos(a*.066),BALL_R*sin(a*.066))
               for a in (-21,-16,-12,-9,-6,-3,*range(0,18))]
    p.turn(section,m.bright,40)
    return p.mesh('Hardened ball')


def seal_data(m):
    p = Part()
    # The lower edge rolls over the ball. A thin wire traps the seal in its groove.
    p.turn([(87,39),(95,40),(95,43),(94,46),(90,48.8),(87,50),
            (81,50),(79.1,49.7),(79,49),(80,47),(84,41)],
           m.seal,64,close=True,shape=bearing_section)
    p.turn([(89,48.9),(88,50.1),(87,50.2),(86.6,49.5)],
           m.tin,64,close=True,shape=bearing_section)
    return p.mesh('Compressed gland')


def rib_data(m):
    p = Part()
    # Section in the local radial plane, flared at the foot. The inner end
    # of every web keys into the cup, the outer sits over the bolt circle.
    sections = ((14.7,105,140,10),(18,105,140,10),(20,104,138,8),
                (23,104,136,6.8),(41.4,101,111,5.6),(44.8,101,106,4.6))
    rows=[]
    for z,lo,hi,w in sections:
        t = min(w*.27,1.6)
        rows.append(p.row([(lo,-w,z),(hi-t,-w,z),(hi,-w+t,z),
                           (hi,w-t,z),(hi-t,w,z),(lo,w,z)]))
    for a,b in zip(rows,rows[1:]):
        p.join(a,b,m.dural,False)
    p.face(reversed(rows[0]),m.dural)
    p.face(rows[-1],m.bright)
    return p.mesh('Tapered web')


def bolt_data(m):
    p = Part()
    p.turn([(9.3,-1.6),(11,-.3),(11,.8),(10,1.6)],m.pin,16)
    p.turn([(9.,1.2),(10,1.7),(10,2.4),(8.6,2.9)],m.tin,16)
    p.turn([(8,2.2),(9.0,3.1),(9.0,9),(7.9,10),(5,10),
            (4.6,9.4)],m.dural,6)
    p.turn([(4.,9.2),(4.,10.9),(3.3,11.45)],m.pin,12)
    return p.mesh('Nut and washer')


def fit_socket(pad, i, m, parts):
    place(one(pad,'Socket'),socket_data(m,i))
    place(one(pad,'Socket base'),parts.seat)
    place(one(pad,'Socket seal'),parts.gland)
    place(one(pad,'Pad ball'),parts.ball)
    for j,ob in enumerate(part_objects(pad,'Socket rib')):
        a = (j+.5)*tau/RIB_COUNT
        place(ob,parts.rib,(0,0,15),(0,0,a))
        ob.scale.z = (rim_height(sin(a))-17.)/31.
        ob.location.z -= ob.scale.z*.015
    rng=random.Random(SEED+765*i)
    for j,ob in enumerate(part_objects(pad,'Pad bolt')):
        a = j*tau/BOLT_COUNT
        place(ob,parts.bolt,(127*cos(a),127*sin(a),16.4),
              (0.,0.,rng.uniform(-.5,.5)))


def hinge_data(m):
    """Fork, castellated pin, two cheeks, positive stop on the pad."""
    p = Part()
    p.block((0,0,17),(98,68,19),m.pin,3)
    # Seat against the sloping shoulder. The insulation is gathered onto
    # a backing plate. Two upturned ears clear the axle and the lead runs
    # down the channel between them. The fasteners are on the inboard side.
    for side in (-1,1):
        x = 48*side
        rows = []
        for y, half, bottom, top in ((-30,14,-11,7),(-25,18,-14,10),
                                     (12,18,-11,15),(21,18,-17,15),
                                     (29,17,-22,12),(33,16,-22,10),
                                     (40,14,-19,6)):
            rows.append(p.row([(x+dx,y,z) for dx,z in (
                (-half+3,bottom),(half-3,bottom),(half,bottom+3),(half,top-3),
                (half-3,top),(-half+3,top),(-half,top-3),(-half,bottom+3))]))
        for j,(a,b) in enumerate(zip(rows,rows[1:])):
            p.join(b,a,[m.plate if j<4 else m.bright,m.bright,m.pin,m.zinc,
                        m.zinc,m.zinc,m.pin,m.bright],False)
        p.face(rows[0],m.pin)
        p.face(rows[-1][::-1],m.plate)
        # Return a hairline of lunar light around each dark socket.
        p.turn([(12,37),(13.6,40),(13.,42),(10,43)],m.recess,16,(x,0,-6),Y)
        p.turn([(11,41.5),(12.7,42.1,m.bright),(12.,45,m.plate),
                (11.2,46.6,m.bright),(9,47.1)],m.tin,16,(x,0,-6),Y)
        p.turn([(8,45.5),(9.7,46.5,m.bright),(9.2,52),(7,54),(4,54),(4,52.8)],
               m.plate,6,(x,0,-6),Y,spin=side*.28)
        p.turn([(3.5,52.7),(3.5,54.3)],m.recess,8,(x,0,-6),Y)
    for s in (-1,1):
        p.block((s*34,0,10),(14,52,26),m.zinc,3)
        p.turn([(26,-7),(28,-5),(28,5),(26,7)],m.zinc,24,(s*34,0,0),X)
        p.turn([(18,-2),(19,-1),(19,1),(18,2)],m.recess,20,(s*42,0,0),X)
        p.turn([(12,-4),(13,-3),(13,3),(11.5,4)],m.tin,6,(s*47,0,0),X,spin=.19*s)
        p.turn([(6,-1),(6,1),(4,2)],m.pin,12,(s*51,0,0),X)
    p.turn([(11,-49),(11,49)],m.dural,20,axis=X)
    p.turn([(21,-27),(24,-24),(24,24),(21,27)],m.dural,28,axis=X)
    p.block((0,24,0),(48,12,30),m.recess,2)
    return p.mesh('Positive stop')


def latch_links(p,m):
    """Pair of stamped over-centre links on the short lock barrel.

    The pin heads sit on bosses at the ends, the middle stands off
    the sleeve. This is fixed, no independent motion during the yaw.
    """
    # Coordinates (x centre, y centre, Z, half width, half thickness).
    # Only the lighter face between the ends is exposed to lunar return.
    for s in LOCK_LINKS:
        rows=[]
        path = [(24,10,-146,3,4),(24.5,11,-143,4,7.7),
                (25,12,-135,4.5,9.5),(27,17,-120,4.5,7.5),
                (29.4,27,-90,4.2,6.6),(31.4,32,-63,4.2,7.4),
                (32.5,32,-52,4.9,9.5),(32.5,31,-45,4.9,10.7),
                (32,29,-36,4.3,8.2),(32,28,-34,3,5.2)]
        for x,y,z,w,h in path:
            # Exposed bevel across each side of a stamped stainless link.
            w += 1.66
            rows.append(p.row([(s*x+u,y+v,z) for u,v in (
                (-w+2.2,-h),(w-2.2,-h),(w,-h+2.2),(w,h-2.4),(w-2.4,h),
                (-w+2.4,h),(-w,h-2.4),(-w,-h+2.2))]))
        for j in range(len(rows)-1):
            p.join(rows[j],rows[j+1],[m.tin,m.bright,m.tin,m.bright,
                                       m.plate,m.bright,m.tin,m.bright],True)
        p.face(reversed(rows[0]),m.dural)
        p.face(rows[-1],m.dural)
        # A cheek from above to the pin. Black reveal between the plates.
        p.block((s*24.,25.,-32),(7,22,43),m.zinc,2.9)
        p.turn([(9.5,-3.6),(12,-3.1),(12,3.1),(9.5,3.6)],m.dural,20,
               (s*24.,31.,-45),X)
    for y,z,x in ((31,-45,38.),(11,-136,30.)):
        p.turn([(5,-x-3),(6,-x-2),(6,x+2),(5,x+3)],m.bright,20,(0,y,z),X)
        for s in (-1,1):
            p.turn([(9,-1.45),(9.5,-.95),(9.5,.95),(9,1.45)],m.pin,20,
                   (s*x,y,z),X)
            p.turn([(4.6,-1),(6,-.5),(6,.5),(4.6,1)],m.tin,6,
                   (s*(x+2.6),y,z),X,spin=.22)
    p.block((0,31.,-46.5),(45.,12.,15.),m.pin,2)
    p.block((0,36.,-44.5),(31.,5.,10.),m.bright,1.7)
    # Folded bridge at the knee of the linkage, relieving the middle of
    # the pressing. Leave daylight between the two side links and barrel.
    rows=[]
    for z,y,w in [(-87,30,9),(-83,37,11),(-78,41,14),(-72,42,20),
                  (-65,41,30),(-57,42,31),(-52,41,28),(-49,37,19)]:
        rows.append(p.row([(u,y+v,z) for u,v in (
            (-w,-4.2),(w,-4.2),(w,-.8),(w-2,1.4),(w*.64,1.4),
            (w*.52,-.3),(-w*.52,-.3),(-w*.64,1.4),(-w+2,1.4),(-w,-.8))]))
    for j in range(len(rows)-1):
        p.join(rows[j],rows[j+1],m.plate if j>=3 else m.bright,True)
    p.face(reversed(rows[0]),m.dural)
    p.face(rows[-1],m.dural)
    p.turn([(7.5,37.),(8,41.5),(7,43.)],m.recess,16,(0,0,-62),Y)
    p.turn([(5.8,42.),(6,44.),(4.,45.5)],m.tin,12,(0,0,-62),Y)


def collar_data(m):
    """Articulated lug cinched to the stem, locked out for orbit."""
    p = Part()
    p.block((0,0,-24),(39,33,38),m.dural,4)
    p.turn([(17,-174),(19.3,-171),(19.3,-164,m.pin),
            (21.8,-162),(22.6,-159),(22.6,-151,m.pin),(21.4,-149),
            (21.4,-145),(22,-144),(22,-132),(20.5,-130),
            (20.5,-77),(19.8,-73),(19.8,-40)],m.dural,28)
    p.turn([(18.9,-127),(21,-125),(21,-70),(19.2,-67)],m.pin,28)
    p.block((0,-9,-99),(41,27,59),m.zinc,4)
    for sign in (-1,1):
        p.block((sign*18,-5,-102),(8,26,61),m.dural,2)
    for z in (-30,-91,-117):
        p.turn([(6,-24),(7.5,-23),(7.5,23),(6,24)],m.recess,16,(0,-4,z),X)
        p.turn([(4,-25),(5,-24.5),(5,24.5),(4,25)],m.bright,6,(0,-4,z),X)
    p.turn([(18,-191),(20,-188),(20,-180),(19,-171)],m.lap,24)
    # Rolled shoulders below the links. A dark tooling groove breaks up
    # the reflection on the exposed land as Eagle turns.
    p.turn([(18.,-172.),(22.,-166.,m.pin),(22.,-163.9,m.plate),
            (23.7,-160.),(23.7,-156.,m.pin),(22.,-154.)],m.bright,24)
    latch_links(p,m)
    return p.mesh('Lock sleeve',38.)


def offset_sleeve(p, m, i):
    """Swaged neck and wrapped stand-off below the latch.

    The whole fitting is fixed to the probe. It shares the hinge axis at
    its top, meeting the tube squarely at the first binding. Stake the
    exposed end of the rolled sleeve just below the shoulder.
    """
    a = OFFSET
    # Station, radial shift outboard, outer radius, coating below.
    section = (
        (163,0,16,m.pin), (174,0,18,m.zinc), (177,0,19,m.lap),
        (183,.3,19,m.hot), (190,1.5,18,m.lap), (196,3.7,17,m.pale),
        (202,6.4,16.3,m.pale), (214,12.8,16.7,m.pale), (230,21.4,16.4,m.lap),
        (236,24.6,16.6,m.wrap), (258,36.4,16.1,m.wrap), (277,46.6,16.5,m.wrap),
        (304,61.1,16,m.wrap), (315,67,16.9,m.lap), (319,69.1,17.3,m.wrap),
        (341,81,17.2,m.wrap), (353,87.3,17.6,m.hot), (359,90.4,18.1,m.wrap),
        (364,92.5,18.4,m.wrap), (372,95,18.7,m.wrap), (380,a,18.8,m.lap),
        (383,a,19.3,m.wrap), (391,a,19,m.wrap), (404,a,18.4,m.pin),
        (423,a,18.5,m.wrap), (436,a,18.1,m.wrap), (459,a,17.7,m.hot),
        (462,a,18.2,m.wrap), (477,a,17.4,m.wrap), (481,a,15,m.pin))
    n = 24
    rng = random.Random(SEED+137*i)
    rings = []
    for j,(d,y,r,tone) in enumerate(section):
        before = section[max(0,j-1)]
        after = section[min(len(section)-1,j+1)]
        tilt = math.atan2(after[1]-before[1],after[0]-before[0])
        row = []
        for k in range(n):
            ang = k*tau/n
            u = min(1.,j/6,(len(section)-1-j)/4)
            rad = r+u*(.31*sin(ang*4+d*.08+i)+rng.uniform(-.25,.24))
            yy = rad*sin(ang)
            z = -d-yy*sin(tilt)+u*(1.7*sin(ang+i+j*.65)+rng.uniform(-.64,.73))
            row.append((rad*cos(ang),-y+yy*cos(tilt),z))
        rings.append(p.row(row))
        if j:
            mat = section[j-1][-1]
            if 4<j<20 and mat in (m.wrap,m.pale):
                # The shallow folded longitudinal lap starts on the
                # inboard face of the sleeve and disappears under the boot.
                mat = [m.lap if k in (4,5) else mat for k in range(n)]
            p.join(rings[j],rings[j-1],mat)
    p.face(rings[0],m.pin)
    p.face(reversed(rings[-1]),m.pin)
    p.turn([(2.8,-21),(4.8,-20),(4.5,-16),(3.3,16),(4.8,17),(4.8,21),(3,22)],
           m.tin,12,(0,-a,-387),X)


def lock_data(m):
    p = Part()
    p.block((0,-22,-95),(41,7,63),m.recess,1.8)
    for z,h in ((-80,26),(-110,29)):
        p.block((0,-26,z),(37,2.6,h),m.lock,1.1)
        for s in (-1,1):
            # Narrow turned edges can also be read from beside the gear.
            p.block((s*19.65,-21,z),(2.2,12,h),m.lock,.9)
            p.turn([(1.75,-.75),(2,.65)],m.zinc,8,(s*14,-27,z),Y)
    return p.mesh('Aligned halves')


def ferrule_data(m, j):
    p = Part()
    r = (20.4,19.7,20.8)[j]
    # Lower chamfer and upper rolled lip. The stop at the swage
    # has only a narrow retaining ring and protruding locking pin.
    h = (.48,.62,.86)[j]
    p.turn([(15.2,-19*h,m.bright),(r-3,-18*h,m.bright),(r,-14.6*h,m.pin),
            (r,-11*h,m.zinc),(r-.6,-10*h),(r-.6,9*h,m.pin),
            (r,11*h,m.plate),(r,15*h,m.bright),(r-3,17*h),(15.3,18*h)],
           m.plate if j else m.band,28)
    # A burnished return to the drawn band and an offset crimp.
    p.turn([(r-1,-10*h),(r+.55,-8*h),(r+.52,-4*h,m.pin),(r-1,-3*h)],m.bright,28)
    if j:
        p.block((0,-r+.5,1),(7.5,3.,21.),m.dural,.9)
    if j==2:
        # The little tab on the inside of the last band in AS11-44-6574.
        p.block((0,38,0),(11,43,14),m.pin,2.)
        for s in (-1,1):
            p.block((s*5,50,5),(2.7,30,8),m.bright,1.2)
        p.turn([(6,-8),(8,-6),(8,6),(6,8)],m.bright,16,(0,63,0),X)
        p.turn([(3.9,-10),(5,-9),(5,9),(3.9,10)],m.tin,12,(0,63,0),X)
    return p.mesh('Ferrule %d'%j)


def tape_end(p, station, width, turn, pitch, m, tone, rng):
    """An overlapping wrap with a skew cut, rolled hard at one edge.

    The tiny lower bevel catches a slash of the Moon during the yaw.
    The pitch at these short ends varies with how hard the tape was pulled.
    """
    rows = []
    steps = 32
    phase = rng.uniform(-pi,pi)
    for j in range(steps+1):
        u = j/steps
        a = turn+tau*u*1.146
        radius = R_TUBE+.73+.55*max(0.,(u-.825)/.175)
        radius += .29*sin(a*3.4+phase)+.13*sin(a*7+phase)
        h = -station+pitch*(u-.5)+2.1*cos(a+phase)+.69*sin(3*a)
        lo,hi = h-.53*width, h+.47*width+.86*sin(2*a)
        row = []
        for rad,z in ((R_TUBE-1.2,lo), (radius-.68,lo-.4), (radius+.31,lo+.3),
                      (radius,hi-.8),(radius-.39,hi),(R_TUBE-1.2,hi)):
            # Rake the leading cut slightly at one end.
            d = a+(.011 if j==steps else -.007 if j==0 else 0.)*(z-h)
            row.append((rad*cos(d),rad*sin(d),z))
        rows.append(p.row(row))
    for a,b in zip(rows,rows[1:]):
        p.join(b,a,[tone,m.shiny,tone,m.lap,m.dark,m.pin],True)
    p.face(rows[0],tone)
    p.face(rows[-1][::-1],tone)


def stem_data(m, i):
    """Continuous helical lap over the straight part of the probe.

    Close each turn against the next, even at the back of the shaft. The
    rolled edges begin under the lock boot and finish under the switch cap.
    """
    rng = random.Random(SEED+201*i)
    p = Part()
    n = 28
    turns = TURNS[i]
    roll = (m.wrap, m.pale, m.amber)[i-1]
    a0 = rng.random()*tau
    first = 392.+rng.uniform(-6,4)
    pitch = (REACH-44-first)/(turns+1.)
    # Continuous core between the swaged receiver and the switch housing.
    p.turn([(R_TUBE-.86, -REACH+16), (R_TUBE-.86,-373)],m.pin,n)
    layers = ((0.,-.135),(.023,.77),(.034,.05),(.142,.01),
              (.38,.03),(.62,.07),(.86,-.035))
    # A few near-flat wraps among the more pronounced edges.
    squeeze = [rng.uniform(.45,1.15) if rng.random()<.67 else .16
               for _ in range(turns+1)]
    # A hand tightens and releases the roll over a few turns. The
    # accumulated error is taken back up below the ferrule.
    drift = [0.,0.]+[rng.uniform(-13.,13.) for k in range(turns-2)]+[0.,0.]
    rows = []
    step = len(layers)
    for k in range(turns*step+1):
        v, raised = layers[k%step]
        row = []
        for j in range(n):
            a = a0 + tau*j/n
            t = k//step + v + j/n
            d = first + pitch*t
            # The hand-wrapped laps slip a few millimetres either way.
            u = int(t)
            wind = drift[u]+(t-u)*(drift[u+1]-drift[u])
            wind += 2.1*sin(2*a+t*.63)+1.26*sin(a*3.-t*.39+i)+7.35*sin(t*1.37+i)
            w = squeeze[k//step] * (.86+.14*sin(a+.61*t))
            r = R_TUBE + raised*w + .236*sin(4*a+.052*d+a0) + .12*sin(7*a+t)
            # A soft longitudinal fold persists for a few turns where the
            # film was pulled over the tube. Shallow enough to keep its gauge.
            r += .288*sin(6*a+.019*d+i)*(.6+.4*sin(t*1.32+.7))
            r += rng.uniform(-.114,.123)
            row.append((r*cos(a), r*sin(a), -d-wind))
        rows.append(p.row(row))
    for k in range(len(rows)-1):
        turn = k//step
        mat = roll
        if turn in (1,turns-1):
            mat = (m.amber,m.lap,m.pale)[i-1]
        elif turn in (4+i,turns-4):
            mat = (m.wrap,m.amber,m.wrap)[i-1]
        if k%step==1 and squeeze[k//step]>.28:
            mat = m.edge if i==2 else m.shiny
        if k%step==2 and squeeze[turn]>.28:
            mat = m.lap if turn%2 else m.shiny
        if k%step==2 and turn in (3,turns-2):
            mat = m.dark if i!=2 else m.plate
        q = [rows[k+step][0], rows[k+1+step][0]] if k+1+step<len(rows) else []
        p.join(rows[k+1]+q[1:2],rows[k]+q[:1],mat,True,False)
    # Close the two cut edges and turn the ends into the tube. The exposed
    # boundary of the helix consists of one turn plus the vertical cut.
    # Both cuts finish below the fittings.
    for end in (0,1):
        if end:
            ids = [r[-1] for r in rows[-step-1:]] + rows[-1][-2::-1]
        else:
            ids = [r[0] for r in rows[step::-1]] + rows[0][1:]
        # A planar cap at constant Z would interfere with the start of
        # the lap. Follow the boundary around the inside of the tube.
        inner = p.row([(p.v[r][0]*.92, p.v[r][1]*.92, p.v[r][2]) for r in ids])
        p.join(ids,inner,m.band,False)
        if end:
            bottom = inner
        else:
            top = inner
    p.join(bottom,top[::-1],m.pin,True)
    # Hand cut ends where the film starts under the swage and finishes
    # against the sleeve of the switch. Dimensions of the core do not vary.
    tabs = (((504.,17.,-4.,m.band),(1258.,12.,-18.,m.oldgold),(1558.,24.,8.,m.hem)),
            ((534.,22.,9.,m.plate),(1178.,16.,-14.,m.edge),(1546.,28.,-9.,m.pale)),
            ((518.,21.,7.,m.lap),(1216.,13.,-10.,m.wrap),(1563.,18.,16.,m.shiny)))
    for z,w,slope,tone in tabs[i-1]:
        tape_end(p,z,w,rng.random()*tau,slope,m,tone,rng)
    p.v = [(x,y-OFFSET,z) for x,y,z in p.v]
    offset_sleeve(p,m,i)
    return p.mesh('Probe stem · '+LEGS[i],38.)


def reed_data(m, i):
    """Peened end plate, retaining shoulder, crimped foil and switch channel."""
    rng = random.Random(SEED+i*109)
    p = Part()
    # Round the rim of the little contact plate.
    # The two polished tapers reflect a dash of light at grazing incidence.
    p.turn([(11,.25),(14,.09),(15.5,0),(16.9,.47),(19,1.8),
            (26.8,10.95),(28,12.63),(28.5,13.88),(28.34,15.32),
            (27.9,16.1),(26.3,19.4),(25.9,20.15),(24.6,20.6),
            (19.2,20.8)],m.bright,48)
    p.turn([(18.5,17.1,m.pin),(19.7,18.4,m.recess),(19.7,21.7),
            (21,22.5),(21,23.2),(18.9,24.4),(18.2,27.3),
            (18.5,83.2),(16.8,98),(16.1,110)],m.tin,32)
    # The sealing band is pressed flush along the two ends. Keep the folded
    # body clear of the hard core so the foil never cuts through the nickel.
    def crushed(x,y,h,j,k):
        w = min(1., max(0.,(h-20.)*.132),max(0.,(111.-h)*.17))
        f = 1+w*(.045*sin(5*tau*j/24+.44*k+i)+rng.uniform(-.053,.044))
        return x*f,y*f,h+w*rng.uniform(-1.5,1.5)
    cover = (m.band,m.shiny,m.oldgold)[i-1]
    p.turn([(19.7,22.6),(21,25,cover),(22.8,32),(22,43),(23,55),(22.8,62),
            (22.2,68),(22.6,77),(21.7,84,cover),(21.0,90,cover),(20.7,99),
            (19.4,104),(17.3,108)],m.boot,24,shape=crushed)
    p.turn([(18.1,104),(19.8,105),(19.3,111),(16.7,114)],m.band,24)
    # Return channel and crimped sides of the twin reed switch package.
    # Pressed flanges taper into the wrapping at either end. The turned
    # edges can return grey ground even when the plate faces black sky.
    rows = []
    for z,w,h in [(20,7,23),(23,10,26),(29,12.4,28.3),(39,12.4,28.3),
                  (43,11.4,27.4),(79,11.4,27.4),(84,12.4,28.3),
                  (92,12.4,28.3),(98,10.6,25.9),(102,7,21.)]:
        rows.append(p.row([(x,y,z) for x,y in (
            (-w,14),(w,14),(w,19),(w*.84,h-.9),(w*.76,h),(w*.60,h),
            (w*.52,h-1.6),(w*.47,h-1.9),(-w*.47,h-1.9),(-w*.52,h-1.6),
            (-w*.60,h),(-w*.76,h),(-w*.84,h-.9),(-w,19))]))
    for a,b in zip(rows,rows[1:]):
        p.join(a,b,[m.pin,m.bright,m.plate,m.bright,m.tin,m.bright,m.pin,
                    m.pin,m.pin,m.bright,m.tin,m.bright,m.plate,m.bright],False)
    p.face(reversed(rows[0]),m.dural)
    p.face(rows[-1],m.dural)
    for z in (32,87):
        p.turn([(3.4,24.1),(4.3,27.6),(3.2,28.85)],m.pin,12,(0,0,z),Y)
        p.turn([(2.3,28.4),(2.3,29.1)],m.bright,6,(0,0,z),Y)
    return p.mesh('Reed switch cover · '+LEGS[i],38.)


def dress_probe(pad, i, m, parts):
    pivot = one(pad, LEGS[i]+' Probe pivot')
    place(one(pad,'Probe hinge'), parts.hinge, pivot.location*1000)
    place(one(pivot,'Probe collar'), parts.collar)
    place(one(pivot,'Lock plate'), parts.indicator)
    place(one(pivot,'Probe stem'), stem_data(m,i))
    place(one(pivot,'Reed switches'), reed_data(m,i), (0,-OFFSET,-REACH))
    for j, ob in enumerate(part_objects(pivot,'Probe ferrule')):
        place(ob, parts.ferrules[j], (0,-OFFSET,-FERRULES[j]),
              (0.,0.,radians((16.,-6.,12.)[i-1] if j==2 else i+1)))
    p = Part()
    p.turn([(20,-7),(21.9,-6),(21.8,7),(20,8)],m.band)
    add('Lock wrap '+LEGS[i], pivot, p.mesh('Lock wrap '+LEGS[i]),
        (0,0,-177-2*i),(radians(1+i),radians(2-i*2),0.))


def build():
    """Run after base.build_base. The seven native joints never move locally."""
    m = finishes()
    parts = SimpleNamespace(hinge=hinge_data(m), collar=collar_data(m),
                            indicator=lock_data(m), seat=bearing_data(m),
                            ball=ball_data(m), gland=seal_data(m),
                            rib=rib_data(m), bolt=bolt_data(m),
                            ferrules=[ferrule_data(m,j) for j in range(len(FERRULES))])
    for i, side in enumerate(LEGS):
        pad = base.obj('FEET_'+side+' pad joint')
        dress_pad(pad,i,m)
        fit_socket(pad,i,m,parts)
        if side in WITH_PROBES:
            dress_probe(pad,i,m,parts)
    for me in list(bpy.data.meshes):
        if me.name.startswith('FEET_') and not me.users:
            bpy.data.meshes.remove(me)
