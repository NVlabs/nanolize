"""North end auction line. Dimensions in metres. All station subscripts start at zero.
Use local space (front at -Y, deck z=0) inside a station, and floor space between.
Each batch becomes one editable mesh. 'at' accepts yaw in degrees or an XYZ tuple in degrees.

Extension guide
    station() and incidentals() near the end place the merchandise.
    STATIONS is relative to base.ROW_CENTRES. Stack X is absolute and Y is relative.
    B6, the near stall, is 0. Its weighing gear and auction slips show to the left
    of the dresser apron. Herring, hooks and the wiping cloth show to the right.
    At 1 the heavy canvas is stretched from a rear rail behind the eel display.
    2 is turned end-on, 3 wraps the orders, 4 leads through to the hand winch.
    floor_gear() and stock() place loose items between them.

    Use at() to work in the current station space. Use batch() inside it to gather
    box, tube, turn, etc. into one mesh in the local coordinates of that batch.
    pivot() establishes an animated parent and must be outside a batch.
    The local random stream resets at each station. Tallies are generated alongside
    the geometry for the build log. No handlers or render-time scripts are used.
"""
import bpy
import base
import craft
from math import pi, tau, sin, cos, radians, exp, atan2
from mathutils import Matrix, Vector, Euler
from random import Random
from collections import Counter
from contextlib import contextmanager

SEED = 761105
DROP_FRAMES=((34, 104), (21, 78), (51, 95), (17, 72), (44, 111), (27, 88), (64, 114), (38, 98))
# x/y offsets from the survey, yaw, width, depth, height and number of deck boards
STATIONS = ((.055, -.34, -5, 2.298, 1.04, .846, 7), (.044, -.16, 7, 2.18, 1.08, .789, 8),
            (-.357, -.18, 84, 2.40, 1.046, .802, 6), (.069, -.04, -11, 2.16, 1.12, .904, 8),
            (.112, -.23, 3, 2.19, .99, .81, 6))
# Survey station, X, Y offset, number of boxes, heading
STACKS = (
    (0, -1.181, .72, 3, -11), (0, -.339, .72, 2, 11), (0, .426, 1.09, 1, -5),
    (1, -1.19, 1.28, 5, 5), (1, -.38, 1.21, 3, -7),
    (2, .365, -.745, 7, -10), (2, .363, .128, 4, 8), (2, .32, .963, 2, -15),
    (3, -1.136, -1.284, 2, 18), (3, .28, 1.172, 3, 6),
    (4, -1.16, -1.736, 5, -9), (4, -.337, -1.79, 2, -9), (4, .421, -1.77, 1, 4),
    (4, -1.144, 1.12, 2, 11), (4, -.322, 1.472, 1, -9))
BOX_H=.249
EEL_COUNTS=(8, 6)
COD_COUNTS=(7, 6, 7, 7)
HERRING_COUNTS=(18, 14, 21, 23)
LOBSTER_COUNTS=(6, 5, 4)  # whole animals, two claws each
CLAW_BASKETS={5:9, 6:9, 9:9}  # loose claws, sold separately
# Brief counts. The floor positions and tray lots above and below are hand set.
N_BOOT, N_BUCKET, N_HOSE, N_HORSE=7, 6, 4, 3
N_NEWS, N_PAPER, N_STRING=19, 7, 12
N_CARDS, N_KNIVES, N_BLOCKS=12, 9, 5
N_TRAYS, N_BASKETS, N_RACKS, N_HOOKS=16, 14, 7, 46
N_TAGS, N_CHIPS, N_CLOTH=31, 2400, 11
TRAY_CHIPS=238
N_SCALES, N_WINCH, N_GLOVES=2, 1, 3
N_NAILS, N_WASHERS=356, 56
N_TORN, N_MISSING, N_SPLIT, N_OVER, N_CROSS=3, 9, 11, 2, 13
N_STREAKS, N_CHIPPED, N_BUCKLED, N_FLAT, N_LEGS=16, 6, 8, 4, 4
FLOOR=base.FLOOR_Z
P='ROW_'
V=Vector
I=Matrix.Identity(4)
W=I # transform of current batch relative to active animated parent
mats={}
tally=Counter()

def add(k, n=1): tally[k]+=n

# Paint, metal and raw wood
# ----------------------------------------------------------------------

def material(k, c, rough=.42, metal=0, coat=0):
    m=bpy.data.materials.new(P+k); mats[k]=m
    m.diffuse_color=(*c, 1)
    p=craft.principled(m)
    for a, b in [('Base Color', (*c, 1)), ('Roughness', rough), ('Metallic', metal), ('Coat Weight', coat)]:
        p.inputs[a].default_value=b
    return m

def skin(k, c, r=.42, m=0, coat=0, scale=11, grain=None, bump=.0009, ground=False):
    mt=material(k, c, r, m, coat)
    nt=mt.node_tree; p=craft.principled(mt); L=nt.links.new
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    if grain:
        mul=nt.nodes.new('ShaderNodeVectorMath'); mul.operation='MULTIPLY'
        L(uv, mul.inputs[0]); mul.inputs[1].default_value=grain
        uv=mul.outputs[0]
    a=craft._noise(nt, scale, 4, coords=uv).outputs['Fac']
    b=craft._noise(nt, scale*6.5, 2, coords=uv).outputs['Fac']
    def span(x, w, t):
        return craft._math(nt, 'ADD', craft._math(nt, 'MULTIPLY', x, w), t-.5*w, True)
    shade=span(a, 1.34 if k in ('silver eel', 'bronze eel', 'olive eel', 'eel belly', 'pilchard') else (1.86 if k in ('bone', 'jade', 'flax', 'buff', 'blue', 'oxblood') else 2.68), .51)
    basecolor=craft._mix_color(nt, shade, [v*.42 for v in c], [min(.83, v*1.36+.012) for v in c])
    L(basecolor, p.inputs['Base Color'])
    L(span(b, .83 if r>.26 else .41, r), p.inputs['Roughness'])
    if bump:
        bu=nt.nodes.new('ShaderNodeBump')
        bu.inputs['Distance'].default_value=bump; bu.inputs['Strength'].default_value=.42
        L(b, bu.inputs['Height']); L(bu.outputs[0], p.inputs['Normal'])
    if ground: craft.grime(mt, amount=.75, height=.39, streaks=True)
    return mt

WOODS=['old pine', 'pitch', 'drift', 'salt oak', 'alder', 'fresh']

def palette():
    for k, c in zip(WOODS, [(.24, .139, .068), (.092, .052, .033), (.23, .198, .145), (.36, .251, .146), (.179, .092, .049), (.46, .303, .157)]):
        skin(k, c, .43, 0, .07, 5, (.53, 4, 12), .0014, True)
    for k, c in [('moss', (.056, .121, .09)), ('oxblood', (.32, .054, .032)), ('ochre', (.61, .276, .053)), ('inkblue', (.032, .082, .121)), ('bone', (.61, .561, .429)), ('tar', (.032, .041, .039)), ('blue', (.049, .19, .215))]:
        skin(k, c, .345, .07, .13, 13, None, .0007, True)
    for k, c, r, m in [('iron', (.09, .102, .097), .4, .61), ('aluminium', (.44, .48, .502), .24, .8), ('zinc', (.238, .26, .26), .32, .68), ('brass', (.456, .243, .092), .29, .74), ('rust', (.246, .091, .034), .588, .25), ('nickel', (.56, .621, .64), .167, .87)]:
        skin(k, c, r, m, 0, 23, None, .00076)
    for k, c in [('wash', (.254, .042, .026)), ('chalk', (.71, .667, .523)), ('ink', (.022, .025, .023)), ('glint', (.753, .779, .796)), ('slate', (.053, .078, .074))]:
        material(k, c, .23 if k=='wash' else .51)

# Local transforms and mesh batches
# ----------------------------------------------------------------------

def mov(p=(0, 0, 0), ang=0):
    if isinstance(ang, (int, float)): q=Matrix.Rotation(radians(ang), 4, 'Z')
    elif isinstance(ang, Matrix):q=ang
    else:q=Euler(tuple(map(radians, ang))).to_matrix().to_4x4()
    return Matrix.Translation(p) @ q

@contextmanager
def at(p=(0, 0, 0), ang=0):
    global T
    prev=T; T=T@mov(p, ang)
    try: yield
    finally:T=prev

def obj(name, data, trans):
    o=bpy.data.objects.new(P+name, data); col.objects.link(o)
    if parent:o.parent=parent
    o.matrix_basis=W@trans
    return o

def mesh(name, verts, faces, idx, slots, smooth, trans):
    me=bpy.data.meshes.new(P+name)
    me.from_pydata(verts, [], faces)
    for k in slots: me.materials.append(mats[k])
    me.polygons.foreach_set('material_index', idx)
    me.polygons.foreach_set('use_smooth', smooth)
    me.update()
    return obj(name, me, trans)

@contextmanager
def batch(name, p=(0, 0, 0), ang=0):
    """Bake local transforms into a single mesh. Return its object in a list on exit."""
    global T, B, W
    prev, B0, W0=T, B, W; M=T@mov(p, ang); T=I
    W=W0@M
    B=[[], [], [], {}, []]
    result=[]
    try:
        yield result
        W=W0
        if B[1]: result.append(mesh(name, *B, M))
    finally:T, B, W=prev, B0, W0

def part(k, v, f, smooth=False):
    vs, fs, ids, slots, sm=B
    n=len(vs)
    vs.extend(T@V(p) for p in v)
    fs.extend(tuple(n+i for i in face) for face in f)
    ids.extend([slots.setdefault(k, len(slots))]*len(f))
    sm.extend([smooth]*len(f))

# custom chamfers, broad flats stay flat
AX=[(0, 1, 2), (1, 2, 0), (2, 0, 1)]
SIG=(-1, 1)
CORNERS=[(a, b, c) for a in SIG for b in SIG for c in SIG]
FACES=[(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]

def chamfers():
    faces=[]
    for i, c in enumerate(CORNERS):
        a, b, d=c
        tri=(3*i, 3*i+1, 3*i+2)
        faces.append(tri if a*b*d>0 else tri[::-1])
    for x, y, z in AX:
        for s in SIG:
            ids=[i for i, c in enumerate(CORNERS) if c[x]==s]
            ids.sort(key=lambda i: atan2(CORNERS[i][z]*s, CORNERS[i][y]))
            faces.append(tuple(i*3+x for i in ids))
            for u in SIG:
                i, j=[i for i, c in enumerate(CORNERS) if c[x]==s and c[y]==u]
                q=(i*3+x, i*3+y, j*3+y, j*3+x)
                faces.append(q if s*u>0 else q[::-1])
    return faces
BEVF=chamfers()

def box(k, p, d, b=0, ang=0):
    with at(p, ang):
        if not b:
            part(k, [(i*d[0]/2, j*d[1]/2, h*d[2]/2) for i, j, h in CORNERS], FACES)
        else:
            b=min(b, min(d)*.47)
            part(k, [tuple(c[i]*(d[i]/2-(b if i!=axis else 0)) for i in range(3)) for c in CORNERS for axis in range(3)], BEVF)

def beam(k, p, q, w, d=None, b=0):
    a=V(q)-V(p)
    box(k, (V(p)+V(q))*.5, (w, d or w, a.length), b, a.to_track_quat('Z', 'Y').to_matrix().to_4x4())

def circles(n):return [(cos(tau*i/n), sin(tau*i/n)) for i in range(n)]

def sew(k, rings, cap=False, soft=True, loop=False):
    n=len(rings[0]); count=len(rings)
    f=[]
    for i in range(count if loop else count-1):
        j=(i+1)%count
        for a in range(n):
            b=(a+1)%n
            f.append((n*i+a, n*i+b, n*j+b, n*j+a))
    if cap:f.extend([tuple(range(n-1, -1, -1)), tuple(range((count-1)*n, count*n))])
    part(k, [p for row in rings for p in row], f, soft)

def turn(k, p, profile, n=16, ang=0, cap=False, soft=True):
    with at(p, ang):
        sew(k, [[(r*c, r*s, h) for c, s in circles(n)] for r, h in profile], cap, soft)

def cyl(k, p, r, h, n=12, ang=0, r2=None):
    turn(k, p, [(r, -h/2), (r2 or r, h/2)], n, ang, True, False)

def blob(k, p, d, n=10, steps=5, ang=0):
    with at(p, ang):
        rings=[]
        for i in range(steps):
            a=2.97*(i/(steps-1)-.5)
            rings.append([(c*d[0]*cos(a), s*d[1]*cos(a), d[2]*sin(a)) for c, s in circles(n)])
        sew(k, rings, True)

def tube(k, pts, r, n=6, cap=True, closed=False):
    pts=list(map(V, pts)); rings=[]; prev=None
    for j, p in enumerate(pts):
        a=pts[j-1] if j or closed else p
        b=pts[(j+1)%len(pts)] if closed or j+1<len(pts) else p
        axis=(b-a).normalized()
        w=axis.orthogonal().normalized() if prev is None else axis.cross(prev.cross(axis)).normalized()
        prev=w
        u=axis.cross(w)
        rad=r[j] if isinstance(r, (list, tuple)) else r
        rings.append([p+rad*(c*w+s*u) for c, s in circles(n)])
    sew(k, rings, cap and not closed, True, closed)

def ring(k, p, r, w, n=16, m=5, ang=0):
    with at(p, ang):tube(k, [(c*r, s*r, 0) for c, s in circles(n)], w, m, closed=True)

def label(body, k, p, size, ang=0, shear=0):
    ft=bpy.data.curves.new(P+'Letterpress', 'FONT')
    ft.body=body; ft.size=size; ft.align_x='CENTER'; ft.align_y='CENTER'
    ft.shear=shear; ft.extrude=0; ft.resolution_u=2
    ft.materials.append(mats[k]); obj('Mark '+body, ft, T@mov(p, (90, 0, ang) if isinstance(ang, (float, int)) else ang))

def nail(p, ang=(90, 0, 0), washer=False):
    with at(p, ang):
        if washer:
            add('washers')
            cyl('zinc', (0, 0, 0), .018, .004, 10)
        cyl(R.choice(['iron', 'iron', 'rust', 'zinc']), (0, 0, .003), .009 if washer else .005, .005, 6)
        add('nails')

# Trestles and cross-stacked auction boxes
# ----------------------------------------------------------------------

def table(i, w, d, h, n):
    add('distinctive trestle tables')
    accent=['moss', 'pitch', 'blue', 'bone', 'oxblood'][i]
    with batch('Trestle %d'%i):
        for j in range(n):
            y=(j-(n-1)/2)*d/n
            box(R.choice(WOODS[1:5]), (R.uniform(-.005, .005), y, -.024), (w, d/n-.003, .048), .0035)
            for s in SIG:nail((s*(w*.5-.125), y, -.0048), (0, 0, 0))
        for s in SIG:
            box(accent, (0, s*(d/2-.035), -.109), (w-.038, .045, .123), .003)
            for x in [-w/2+.105, w/2-.105]:
                nail((x, s*(d/2-.012), -.103), (90*s, 0, 0), True)
        for s in SIG:
            x=(w/2-.178)*s
            box('alder', (x, 0, -.11), (.117, d-.085, .116), .003)
            box('pitch', (x, 0, -h+.24), (.109, d-.045, .072), .003)
            for u in SIG:
                fix=s==1 and u==-1 and i<N_LEGS
                if fix:add('different replacement trestle legs')
                k=['fresh', 'inkblue', 'ochre', 'salt oak'][i] if fix else R.choice([accent, 'old pine', 'pitch'])
                with at((x, (d/2-.167)*u, -h/2-.06), (u*11, 0, 0)):
                    box(k, (0, 0, 0), (.093 if fix else .081, .085, (h-.12)/cos(.192)-.015), .003)
                nail((x+s*.062, u*(d/2-.118), -h+.249), (0, 90*s, 0), True)
            beam('old pine', (x, 0, -h+.225), (x-s*.46, 0, -.065), .072, .061, .0025)
            box('iron', (x+s*.058, 0, -.11), (.012, .256, .089), .002)
            nail((x+s*.065, 0, -.113), (0, 90*s, 0), True)
        box('pitch', (0, 0, -h+.19), (w-.21, .09, .11), .004)

def crate(p, yaw=0, over=False, cross=False):
    i=tally['timber fish boxes']; add('timber fish boxes')
    if over:add('overturned boxes')
    if cross:add('cross-stacked boxes')
    w=.624; d=.441; h=BOX_H
    k=R.choice(WOODS); band=R.choice(['inkblue', 'moss', 'oxblood', 'blue', 'ochre', 'bone', 'pitch'])
    with at(p, yaw), batch('Box %02d'%i, (0, 0, h if over else 0), (180 if over else 0, 0, 0)):
        for j in range(4):
            box(k, (0, d*(j-1.5)/4, .011), (w, d*.25-.005, .022))
        for s in SIG:
            for u in SIG:box('alder', (s*(w/2-.048), u*(d/2-.041), h*.53), (.047, .044, h-.021))
            for j in range(3):
                z=.061+j*.075
                if j==1 and i%4==1 and s==-1:
                    add('missing slats'); continue
                box(k if R.random()<.8 else R.choice(WOODS), (0, s*(d/2-.011), z), (w-.003, .022, .069), .002 if j==2 or i<4 else 0)
                for u in SIG:nail((u*(w/2-.046), s*d/2, z+R.uniform(-.013, .013)), (-90*s, 0, 0))
            with at((s*(w/2-.011), 0, 0), 90*s):
                box(k, (0, 0, .074), (d-.043, .022, .106), .002)
                for u in SIG:box(k, (u*.143, 0, .159), (.108, .023, .066))
                if i%4==0 and s==1:
                    add('split handles')
                    for u in SIG:box(band, (u*.103, 0, .219+u*.005), (.191, .025, .052), .003, (0, u*3, 0))
                else:box(band, (0, 0, .22), (d-.041, .024, .058), .003)
                for u in SIG:nail((u*.167, -.013, .208))
        if 14<=i<=20:shore_boxes(i)
        if i%3!=2:label(R.choice(['N 14', 'P. S.', '26', 'WICK', 'K  7', 'SALT', 'NB']), 'ink' if k!='pitch' else 'chalk', (0, -d/2-.001, .06), .058)

def stock():
    capstacks.clear()
    for st, (i, x, dy, num, yaw) in enumerate(STACKS):
        y=base.ROW_CENTRES[i][1]+dy
        for j in range(num):
            cross=j%2==1
            p=(x+R.uniform(-.02, .02), y+R.uniform(-.022, .022), FLOOR+j*(BOX_H-.0015))
            th=yaw+R.uniform(-5, 5)+(90 if cross else 0)
            crate(p, th, st in [8, 11] and j==num-1, cross)
            if st==5 and j==4:left_behind(p,th)
        capstacks[st]=(*p[:2], p[2]+BOX_H-.001, th)
        if st not in (5, 8, 11):
            add('salvage lids')
            with batch('Lid', capstacks[st][:3], th):
                for j in range(4):
                    box('old pine' if (j+st)%5 else 'drift', (0, .107*(j-1.5), .009), (.613, .103, .021), .0025)
                    for u in SIG:
                        cyl('iron', (.267*u, .107*(j-1.5), .019), .0045, .003, 6)
                        add('nails')
capstacks={}

# The bulk catch and chipped ice
# ----------------------------------------------------------------------

def food_mats():
    skin('pewter belly', (.506, .532, .484), .206, .42, .51, 40, None, .0005)
    skin('silvering', (.42, .486, .521), .178, .63, .59, 55, None, .00045)
    skin('pilchard', (.055, .122, .152), .18, .51, .64, 58, None, .00042)
    skin('codskin', (.206, .19, .093), .221, .29, .522, 44, None, .00082)
    skin('fin', (.132, .143, .11), .29, .14, .21, 78, (.3, 2, 2))
    skin('carapace', (.106, .054, .062), .247, .17, .56, 44, None, .00047)
    skin('claw', (.333, .084, .046), .258, .211, .56, 27, None, .00053)
    skin('gill', (.237, .045, .035), .28, .08, .38, 62)
    material('vitreous', (.019, .024, .028), .079, .22, .9)
    mt=material('ice', (.519, .621, .661), .184, .046, .441)
    bs=craft.principled(mt)
    bs.inputs['IOR'].default_value=1.31
    bs.inputs['Transmission Weight'].default_value=.37
    nt=mt.node_tree
    rand=nt.nodes.new('ShaderNodeObjectInfo').outputs['Random']
    nt.links.new(craft._mix_color(nt, rand, (.254, .396, .422), (.768, .822, .829)), bs.inputs['Base Color'])
    nt.links.new(craft._math(nt, 'ADD', craft._math(nt, 'MULTIPLY', rand, .286), .083), bs.inputs['Roughness'])
    skin('slush', (.41, .502, .533), .242, .06, .4, 46, None, .002)
    material('icedge', (.74, .80, .795), .27, .037, .41)
    skin('salt', (.684, .662, .568), .62, 0, .04, 51, None, .0016)

def ice_nodes():
    # For every broken ice bed, scatter shards without making thousands of objects.
    g=bpy.data.node_groups.new(P+'Chipped ice', 'GeometryNodeTree')
    for i in ('INPUT', 'OUTPUT'):
        g.interface.new_socket(name='Geometry', in_out=i, socket_type='NodeSocketGeometry')
    N=g.nodes.new; L=g.links.new
    a=N('NodeGroupInput'); z=N('NodeGroupOutput')
    inst=N('GeometryNodeInstanceOnPoints')
    shape=N('GeometryNodeMeshIcoSphere'); shape.inputs['Subdivisions'].default_value=1
    material=N('GeometryNodeSetMaterial'); material.inputs['Material'].default_value=mats['ice']
    # Distort the coarse crystal before scattering and tint each unbaked instance.
    offset=N('FunctionNodeRandomValue')
    offset.data_type='FLOAT_VECTOR'
    offset.inputs[0].default_value=(-.373, -.267, -.296)
    offset.inputs[1].default_value=(.259, .321, .38)
    offset.inputs['Seed'].default_value=217
    split=N('GeometryNodeSetPosition')
    L(shape.outputs[0], split.inputs['Geometry'])
    L(offset.outputs[0], split.inputs['Offset'])
    L(split.outputs[0], material.inputs[0])
    L(material.outputs[0], inst.inputs['Instance']); L(a.outputs[0], inst.inputs['Points'])
    for kind, mn, mx, seed in [('Scale', (.008, .007, .006), (.031, .021, .019), 15), ('Rotation', (-.77, -1.4, -pi), (1.52, 1.1, pi), 66)]:
        r=N('FunctionNodeRandomValue'); r.data_type='FLOAT_VECTOR'
        r.inputs[0].default_value=mn; r.inputs[1].default_value=mx; r.inputs['Seed'].default_value=seed
        L(r.outputs[0], inst.inputs[kind])
    L(inst.outputs[0], z.inputs[0])
    for idx, node in enumerate(g.nodes):
        x, y=[(-620, 200), (350, 180), (60, 200), (-977, 0), (-320, 0), (-950, -246), (-617, 0), (-325, -230), (-330, -520)][idx]
        node.location=(x, y)
    return g

def bed(w, d, flat, n, bank=0):
    if flat:add('flattened ice piles')
    def level(x, y):
        xx, yy=(x*1.93/w)**2, (y*1.88/d)**2
        mound=.06+(.013 if flat else .043)*max(0, 1-xx-yy)
        if bank:
            # Press the slush up under both ends of the fish. Taper to the rim.
            u=max(0, min(1, (1-xx)*3.8, (1-yy)*2.65))
            peak=.034+.004*sin(12*x+8*y)+.004*cos(24*x-17*y)
            if bank==1:peak+=.014*y/d-.004
            mound=max(mound, .063+peak*u)
        return mound
    nx, ny=18, 11
    verts=[]; f=[]
    for i in range(nx+1):
        for j in range(ny+1):
            x=(i/nx-.5)*(w-.021); y=(j/ny-.5)*(d-.021)
            verts.append((x, y, level(x, y)+R.uniform(-.013, .008)))
            if i*j:
                b=i*(ny+1)+j; f.append((b-ny-2, b-1, b, b-ny-1))
    boundary=([i*(ny+1) for i in range(nx)]+[nx*(ny+1)+j for j in range(ny)]
              +[i*(ny+1)+ny for i in range(nx, 0, -1)]+list(range(ny, 0, -1)))
    for v, idx in enumerate(boundary):
        nxt=boundary[(v+1)%len(boundary)]
        x, y, z=verts[idx]; a, b, c=verts[nxt]
        num=len(verts)
        verts.extend([(x*.96, y*.95, .012), (a*.96, b*.95, .012)])
        f.append((idx, num, num+1, nxt))
    part('slush', verts, f)
    pts=[]
    for i in range(n):
        x=R.uniform(-.5, .5)*(w-.048); y=R.uniform(-.5, .5)*(d-.05)
        pts.append((x, y, level(x, y)+R.uniform(-.008, .012)))
    ob=mesh('Shard scatter', pts, [], [], [], [], T)
    ob.modifiers.new(P+'scatter', 'NODES').node_group=shards
    add('crushed ice fragments', len(pts))

def rectloop(w, d, r, h, n=4):
    q=[]
    for j in range(4):
        sx=1 if j in [0, 3] else -1; sy=1 if j<2 else -1
        for k in range(n):
            a=(j+k/(n-1))*pi*.5
            q.append((sx*(w*.5-r)+r*cos(a), sy*(d*.5-r)+r*sin(a), h))
    return q

def enamel(w, d, h=.085):
    i=tally['enamel trays']; add('enamel trays')
    m=R.choice(['bone', 'bone', 'bone', 'moss', 'blue', 'inkblue'])
    rim='inkblue' if m=='bone' else R.choice(['bone', 'iron'])
    sew(m, [rectloop(w-2*q, d-2*q, .038-q*.7, h*z, 5) for q, z in [
        (.028, 0), (.018, .05), (.014, .14), (.002, .91), (.001, 1), (.006, 1), (.019, .13), (.027, .076)]], True)
    tube(rim, rectloop(w-.003, d-.003, .037, h, 6), .005, 6, closed=True)
    if i%2==0 or i==1:
        add('chipped enamel rims')
        for _ in range(R.randrange(2, 6)):
            x=R.uniform(-.4, .4)*w
            blob('rust' if _ else 'iron', (x, -d*.5+.001, h-.002), (R.uniform(.006, .022), .006, .007), 7, 3)
    for u in SIG:
        x=(w/2-.01)*u
        tube('iron', [(x, -.076, .057), (x+u*.027, -.046, .108), (x+u*.027, .042, .108), (x, .065, .055)], .0048, 6)

def fish(p, l, angle, cod, roll, near=False):
    add('cod' if cod else 'herring')
    k='codskin' if cod else 'pilchard'; m='pewter belly' if cod else 'silvering'
    # Nose to tail. Fish lies on side, darker back towards positive local Y.
    with at(p, (roll, R.uniform(-5, 6), angle)):
        form=[(-.5, .023), (-.46, .059), (-.34, .099), (-.24, .119), (-.026, .115), (.13, .091), (.286, .048), (.367, .025), (.406, .026)]
        curve=R.uniform(-.071, .077); s=R.uniform(.9, 1.06) if cod else R.uniform(.77, .911)
        sections=[]
        for x, r in form:
            sections.append([(x*l, (curve*(x*2)**2+s*r*c)*l, s*r*t*l*.71) for c, t in circles(10 if cod else 8)])
        n=len(sections[0]); v=sum(sections, [])
        for mat, cols in [(k, [0, 1, n-2, n-1]), (m, list(range(2, n-2)))]:
            part(mat, v, [(i*n+j, i*n+(j+1)%n, (i+1)*n+(j+1)%n, (i+1)*n+j) for i in range(len(form)-1) for j in cols], True)
        part('gill', sections[0], [list(reversed(range(n)))])
        def fin(pts, b='fin'):
            points=[(x*l, (y+curve*(2*x)**2)*l, z*l) for x, y, z in pts]
            part(b, points, [list(range(len(pts)))])
        fin([(.358, .009, 0), (.493, .102, .015), (.518, .109, .01), (.465 if not cod else .501, 0, .013), (.522, -.105, .017), (.388, -.03, .005), (.362, -.02, .002)])
        fin([(-.202, .018, .074), (-.05, -.057, .074), (-.084, -.014, .085)])
        fin([(-.14, .08, .008), (-.054, .171, .021), (.081, .073, .02)])
        if cod:
            fin([(.068, .073, .012), (.122, .132, .027), (.254, .042, .014)])
            fin([(-.289, .02, .06), (-.243, .187, .024), (-.145, .068, .01)])
            tube('gill', [(-.319*l, -.053*l, .05*l), (-.281*l, -.02*l, .076*l), (-.31*l, .069*l, .056*l)], .0027, 4)
            tube('pewter belly', [(-.49*l, (curve-.017)*l, .003), (-.499*l, (curve-.079)*l, -.005)], .00145, 4)
        if near:
            # Amber cod stipple and one bright line of broken silver under the dorsal.
            rg=Random(108)
            def flank(x,r,a):
                return (x*l,(curve*(x*2)**2+s*r*cos(a))*l,s*r*sin(a)*l*.71)
            for j in range(2,7):
                x0,r0=form[j-1]; x1,r1=form[j]
                for m0 in range(9):
                    t=rg.random(); a=rg.uniform(.61,1.22)
                    p=flank(x0+(x1-x0)*t,r0+(r1-r0)*t,a)
                    d=rg.uniform(.0017,.0042)
                    blob(rg.choice(['olive eel','roe gold','deep bottle']),p,(d*1.51,d,d),5,3)
            tube('mother of pearl',[flank(x,r,1.321) for x,r in form[2:]],.0015,4)
            tube('jaw',[(-.49*l,(curve-.01)*l,.006),(-.433*l,(curve*.747-.051)*l,.012),(-.376*l,(curve*.56-.063)*l,.014)],.0024,5)
            for u in SIG:
                tube('silver eel',[(.37*l,(curve*.55+u*.014)*l,.006),(.501*l,(curve+u*.083)*l,.006)],.0015,4)
            tube('fin',[(-.25*l,.045,.009),(-.219*l,.068,.012),(-.141*l,.033,.007)],.0017,4)
        eye=(-.408*l, (.024+curve*.667)*l, (.056 if near else .049)*l)
        if near:
            with at(eye):
                blob('roe gold',(0,0,-.001),(.013,.012,.004),12,4)
                blob('vitreous',(0,0,.003),(.0087,.0087,.0053),10,4)
                blob('glint',(-.002,.003,.008),(.0029,.0021,.001),6,3)
        with at(eye):
            cyl('brass', (0, 0, 0), l*.022, l*.009, 9)
            blob('vitreous', (0, 0, l*.004), (l*.016, l*.016, l*.011), 7, 3)

def landing(w, d, cod, n, flat):
    rows=1 if cod else (2 if n<19 else 3)
    for j in range(n):
        c=j%rows; row=j//rows
        x=(c-(rows-1)*.5)*w/rows
        y=(row-(int((n-1)/rows))*.5)*(d-.113)/max(1, (n-1)//rows)
        length=(min(.48, w*.8) if cod else min(.238, w/rows*.99))*R.uniform(.81, 1.08)
        fish((x+R.uniform(-.033, .031), y+R.uniform(-.015, .015), .094+(.0 if flat else .022)-.017*(abs(y)/d)**2+R.uniform(-.012, .015)), length,
             R.choice([0, 180])+R.uniform(-15, 19), cod, R.uniform(-18, 20))

def lobster(p, yaw, factor):
    add('lobsters and claws')
    with at(p, yaw):
        a=factor
        blob('carapace', (0, 0, 0), (.071*a, .041*a, .036), 9, 5)
        for j in range(5):
            blob('claw' if j==4 else 'carapace', (-(.063+j*.017)*a, 0, -.009), (.016*a, (.037-j*.003)*a, .023-j*.0025), 7, 3)
        for u in SIG:
            blob('claw', (-.147*a, .016*u*a, -.019), (.025, .015, .009), 7, 3, ang=u*-22)
            blob('vitreous', (.063*a, .018*u*a, .02), (.007, .006, .007), 6, 3)
            tube('claw', [(.04*a, .03*u*a, .001), (.071*a, .055*u*a, .009), (.108*a, .057*u*a, .008)], [.013, .011, .014], 6)
            blob('claw', (.119*a, .05*u*a, .015), (.038*a, .023*a, .019), 8, 4, ang=-u*20)
            for f in (1, -1):
                tube('claw', [(.135*a, (.042+.01*f)*u*a, .015), (.163*a, (.035+.012*f)*u*a, .009), (.18*a, (.028+.004*f)*u*a, .013)], [.013, .007, .0015], 5)
            tube('brass', [(.05*a, .02*u*a, .022), (.116*a, .024*u*a, .065), (.177*a, .054*u*a, .053), (.225*a, .087*u*a, .023)], [.0021, .0014, .001, .0007], 4)
            for j in range(4):
                x=(j*.018-.047)*a
                tube('carapace', [(x, .024*u*a, 0), (x-.017, .06*u*a, -.005), (x-.03, .079*u*a, -.023)], [.005, .004, .0017], 4)

def tray(p, yaw, w, d, kind='', group=0):
    with batch('Tray '+kind, p, yaw):
        enamel(w, d)
        if not kind:return
        flat=tally['flattened ice piles']<N_FLAT and tally['enamel trays']%2==1
        bed(w, d, flat, TRAY_CHIPS, group+1 if kind=="herring" and group<2 else 0)
        if kind in ('cod', 'herring'):
            cod=kind=='cod'
            if kind=='herring' and group in (0, 1):
                state=R.getstate()
                R.seed(SEED+933+group)
                fine_lot(HERRING_COUNTS[group], group)
                R.setstate(state)
            else:
                landing(w, d, cod, (COD_COUNTS if cod else HERRING_COUNTS)[group], flat)
        elif kind=='lobster':
            n=LOBSTER_COUNTS[group]
            for j in range(n):
                lobster(((j%2-.5)*(w-.327), (.5-(j//2)/((n-1)//2))*(d-.138), .103+R.uniform(-.01, .014)),
                        R.choice([0, 180])+R.uniform(-16, 13), R.uniform(.77, .998))

def scales(p, yaw, dark=False):
    add('weighing scales')
    with batch('Salter balance', p, yaw):
        k='moss' if dark else 'oxblood'
        for u in SIG:
            for v in SIG:
                cyl('tar', (u*.155, v*.126, .016), .027, .038, 12)
        box(k, (0, 0, .064), (.427, .343, .082), .021)
        box('iron', (0, 0, .043), (.434, .347, .016), .006)
        box(k, (0, .016, .177), (.291, .25, .19), .03)
        box('zinc', (0, .016, .281), (.301, .254, .025), .008)
        for u in SIG:
            cyl('aluminium', (u*.068, .04, .365), .024, .179, 14)
            cyl('brass', (u*.068, .04, .313), .031, .055, 14)
        cyl(k, (0, -.116, .221), .174, .162, 36, (90, 0, 0))
        with at((0, -.2, .221), (90, 0, 0)):
            turn('brass', (0, 0, 0), [(.173, -.041), (.178, -.006), (.176, .004), (.168, .013), (.154, .011), (.145, -.001)], 44)
            cyl('chalk', (0, 0, 0), .154, .009, 44)
            for j in range(97):
                with at((0, 0, .006), 150-j*3.125):
                    box('ink', (0, .129 if j%8==0 else .135, 0), (.0031 if j%8==0 else .0015, .022 if j%8==0 else .012, .001))
                    if j%8==0:label(str(j//8), 'ink', (0, .105, .001), .026, (0, 0, 0))
            label('lb', 'ink', (0, -.088, .007), .021, (0, 0, 0))
            label('12 LB   BY   2 OZ', 'ink', (0, -.055, .007), .009, (0, 0, 0))
            with at((0, 0, .011), 150 if dark else 71):
                part('wash', [(-.005, -.049, 0), (.005, -.049, 0), (.004, .066, 0), (.001, .138, 0), (-.002, .12, 0)], [tuple(range(5))])
                beam('oxblood', (0, -.057, 0), (0, .136, 0), .002, .002)
                blob('iron', (0, -.042, .002), (.012, .021, .002), 8, 3)
            cyl('brass', (0, 0, .011), .016, .015, 14)
            cyl('ink', (0, 0, .02), .006, .004, 10)
            for s in SIG:cyl('zinc', (s*.079, 0, .006), .003, .003, 7)
        if not dark:
            state=R.getstate()
            scale_catch()
            R.setstate(state)
        if not dark: scale_patina()
        box('iron', (0, .033, .44), (.273, .215, .03), .006)
        with at((0, .026, .448)):
            sew('aluminium', [rectloop(w, d, .098, h, 8) for w, d, h in [(.244, .204, 0), (.31, .245, .006), (.506, .328, .044), (.54, .35, .076), (.542, .354, .082), (.516, .34, .073), (.312, .238, .012), (.246, .201, .005)]], True)
            tube('nickel', rectloop(.541, .355, .106, .082, 8), .0048, 6, closed=True)

# The near fish, broken wrack and scale details
# ----------------------------------------------------------------------

def fine_materials():
    material('roe gold', (.526, .383, .127), .243, .551, .471)
    material('mother of pearl', (.664, .706, .697), .181, .46, .671)
    material('jaw', (.634, .531, .432), .302, .13, .413)
    skin('lateral line', (.312, .426, .396), .186, .477, .47, 68, (.204, 1, 3), .00011)
    skin('indigo back', (.033, .051, .084), .173, .478, .565, 111, None, .00024)
    skin('oil slick', (.076, .15, .162), .209, .418, .649, 86, None, .00024)
    skin('silver flank', (.36, .453, .478), .207, .596, .72, 79, None, .000217)
    skin('fin rays', (.112, .157, .135), .278, .115, .358, 105, (.48, 1, 1), .00039)
    skin('wrack', (.093, .112, .042), .234, .133, .516, 58, None, .00054)
    skin('bladder', (.181, .148, .045), .175, .11, .47, 43, None, .00034)
    m=material('brine', (.448, .553, .577), .095, .053, .427)
    bs=craft.principled(m); bs.inputs['Transmission Weight'].default_value=.554; bs.inputs['IOR'].default_value=1.334
    m=material('spindrift', (.553, .697, .731), .182, .129, .386)
    bs=craft.principled(m); bs.inputs['Transmission Weight'].default_value=.279; bs.inputs['IOR'].default_value=1.316

def buckling(p, yaw, l, roll, tilt):
    """Whole herring, lower jaw and forked tail. Roll is about the animal's long axis."""
    add('herring')
    with at(p, (roll, tilt, yaw)):
        bend=R.uniform(-.121, .122)
        tip=R.uniform(-.059, .016)
        deep=R.uniform(.89, 1.08)
        profile=[(-.494, .017), (-.463, .044), (-.415, .074), (-.36, .086), (-.301, .105), (-.246, .111),
                 (-.138, .114), (.052, .099), (.213, .061), (.306, .034), (.37, .022), (.419, .024)]
        back=R.choice(['pilchard', 'indigo back', 'oil slick'])
        side=R.choice(['silvering', 'silver flank', 'silver flank'])
        def pos(x, y, z):return (x*l, (y+bend*(x*2)**2)*l, (z+tip*(x*2)**4)*l)
        rings=[[pos(x, r*c*deep, .636*r*s) for c, s in circles(12)] for x, r in profile]
        for mat, cols in [(back, [0, 11]), ('lateral line', [1, 10]), (side, [2, 3, 4, 7, 8, 9]), ('mother of pearl', [5, 6])]:
            part(mat, sum(rings, []), [(i*12+j, i*12+(j+1)%12, (i+1)*12+(j+1)%12, (i+1)*12+j) for i in range(len(rings)-1) for j in cols], True)
        part('jaw', rings[0], [list(reversed(range(12)))])
        # operculum, mouth crease, glassy eye and pectoral
        tube('jaw', [pos(x, y, z) for x, y, z in [(-.493, -.015, 0), (-.445, -.05, .022), (-.357, -.073, .031)]], [.0017, .0021, .00088], 4)
        tube('gill', [pos(x, y, z) for x, y, z in [(-.321, .052, .054), (-.292, .012, .069), (-.282, -.036, .062), (-.326, -.078, .033)]], .00106, 4)
        with at(pos(-.411, .011, .047)):
            cyl('roe gold', (0, 0, 0), l*.026, l*.007, 10)
            blob('vitreous', (0, 0, l*.003), (l*.019, l*.019, l*.012), 8, 4)
            blob('glint', (l*.008, -.001, l*.013), (.0013, .001, .00055), 5, 3)
        tube('silvering', [pos(x, r*.533, r*.562) for x, r in profile[5:11]], .00097, 4)
        def membrane(coords, k):
            a=[pos(*p) for p in coords]
            sew(k, [a, [(x, y, z+.00072) for x, y, z in a]], True, False)
        membrane([(-.286, .012, .059), (-.126, -.051, .076), (-.139, -.013, .078), (-.254, .026, .067)], 'fin rays')
        membrane([(-.122, .089, .011), (-.021, .167, -.011), (.115, .082, .018)], back)
        membrane([(.357, .021, 0), (.52, .108, .033), (.476, .023, .009), (.454, -.002, .006), (.532, -.117, .013), (.365, -.017, 0)], 'fin rays')
        for i in (-1, 1):
            tube('lateral line', [pos(.365, i*.011, .001), pos(.499, i*.089, .027 if i>0 else .018)], .00134, 4)
        for j in range(5):
            x=R.uniform(-.221, .03); y=R.uniform(-.045, .057)
            blob(R.choice(['mother of pearl', 'brine', 'silvering']), pos(x, y, .071-1.73*y*y), (.00166, .00134, .0011), 5, 3)

def wrack(p, yaw, n=3):
    add('seaweed tufts')
    with at(p, yaw):
        for j in range(n):
            loc=[]
            a=R.uniform(0, 6.23)
            for i in range(13):
                t=i/12
                q=sin(t*11+a)
                loc.append((.145*t, .012*q+t*(j-1)*.039, .009*sin(8*t+a)))
            tube('wrack', loc, .0024, 4)
            strips=[]
            for i, (x, y, z) in enumerate(loc):
                r=(.007+.003*cos(i*3.2+a))*(.34 if i in [0, 6, 12] else 1)
                strips.extend([(x, y+u*r, z+u*.011*cos(i*.881)) for u in SIG])
            part('wrack', strips, [(j*2, j*2+2, j*2+3, j*2+1) for j in range(12)], True)
            for i in [3, 7]:
                blob('bladder', loc[i], (.009, .006, .005), 7, 4)

def fine_lot(n, group):
    for j in range(n):
        if group==0 and j<11:
            # A loose fan. Several noses break over the lip at the front.
            x=-.273+j*.054+R.uniform(-.014, .015)
            y=R.uniform(-.086, -.017)
            a=R.uniform(47, 114)-x*35
            if j in [2, 7, 8]:a+=171
            z=.117+R.uniform(.0, .014)-.031*abs(x)
            l=R.uniform(.219, .296)
        elif group==0:
            x=(j-14)*.081+R.uniform(-.022, .03)
            y=R.uniform(.058, .113)
            a=R.choice([-35, 125, 121, 140, 160])+R.uniform(-21, 26)
            z=.129+R.uniform(-.008, .012)
            l=R.uniform(.189, .233)
        else:
            x=R.uniform(-.237, .225)
            y=R.uniform(-.087, .078)
            a=R.choice([-29, 6, 11, 177, 192])+R.uniform(-16, 21)
            z=.111+.00164*j+R.uniform(-.006, .008)
            l=R.uniform(.191, .253)
        buckling((x, y, z), a, l, R.uniform(-24, 22), R.uniform(-6, 7))
    if group==0:
        buckling((.16, -.089, .143), 22, .277, 14, -2)
        wrack((.243, -.142, .113), 169)
        wrack((-.286, .084, .11), -71, 2)
    else:wrack((-.241, .09, .137), -22, 2)

def scale_catch():
    # Bruised greaseproof liner sagging over the left lip, three fish tumbled together.
    with at((0, 0, .454)):
        grid=[]; f=[]
        for i in range(15):
            for j in range(9):
                x=(i/14-.548)*.482; y=(j/8-.541)*.298
                t=max(0, abs(x)/.259-.53, abs(y)/.175-.548)
                z=.008+.173*t+.008*sin(j*1.34+i*.7)
                if i==0:z=.041+.01*cos(j*.88)
                if i==1:z=.098+.008*sin(j)
                grid.append((x+.003*sin(i+j), y+.007*sin(i), z+.003))
                v=9*i+j
                if i*j:f.append((v-10, v-1, v, v-9))
        part('buff', grid, f, True)
        tube('flax', grid[:9], .00151, 4)
        for j in range(3):
            x=R.uniform(-.033,.034)
            if j==2:
                with at((.098,-.063,.116),(0,-4,-20)):
                    fish((0,0,0),.386,0,True,65,True)
            else:fish((x,-.064+j*.098,.059+j*.009),.337+j*.017,[-8,186][j],True,22-17*j)
        wrack((-.148, -.069, .071), 22, 2)

def scale_patina():
    """Adjustment key, scratched riveted glass, blue-black lettering, polished corners."""
    rg=Random(3351)
    with at((0, -.201, .221), (90, 0, 0)):
        # Subtle edge reflection. A transparent component lets light through to the numerals.
        turn('glass', (0, 0, 0), [(.152, .018), (.148, .021), (.13, .024), (.083, .026), (.001, .027)], 48)
        ring('iron', (0, 0, .02), .15, .0035, 39, 5)
        for j in range(4):
            with at(ang=45+90*j):
                cyl('brass', (0, .162, .012), .006, .006, 11)
                box('alder', (0, .162, .016), (.008, .0015, .0008))
        for j in range(26):
            with at(ang=rg.randrange(360)):
                tube(rg.choice(['nickel', 'rust', 'alder']), [(rg.uniform(-.027, -.004), .173, .009), (.0, .173, .008), (.004, .172, .006)], rg.uniform(.0004, .0014), 4)
        for j in range(4):
            a=j*.009
            beam('silvering', (-.106+a, .042, .026), (-.098+a, .079, .026), .0005, .0005)
        label('TO  WEIGH', 'ink', (0, .062, .007), .013, (0, 0, 0))
        label('TRADE', 'wash', (0, .038, .007), .018, (0, 0, 0))
        for u in SIG:
            box('wash',(u*.052,.039,.007),(.027,.0018,.001))
        for j in range(20):
            with at(ang=rg.uniform(0,360)):
                sl=rg.uniform(.003,.018)
                part('buff',[(-sl,.143,.005),(.002,.146,.005),(.003,.15,.005),(-sl,.148,.005)],[(0,1,2,3)])
        # Frost marks and water pearls at the lowest edge of the rolled brass.
        for j in range(18):
            with at(ang=rg.uniform(132,237)):
                blob('brine',(0,.168,.012),(.0025,.0045,.0029),6,3)
        # Vermilion zero index marking, old calibration seal.
        with at(ang=150):
            box('wash', (0, .147, .013), (.002, .023, .001))
        cyl('brass', (.064, -.066, .009), .013, .002, 14)
        cyl('iron', (.064, -.066, .011), .008, .0013, 10)
    for u in SIG:
        for x in (-.19, .19):
            cyl('zinc', (x, u*.141, .097), .009, .009, 10)
            box('ink', (x, u*.141, .102), (.013, .002, .001), ang=27)
        for i in range(9):
            a=.063+.005*i
            with at((u*.146, a, .204)):
                box('iron', (0, 0, 0), (.002, .0025, .056), .0005)
        cyl('brass', (u*.136, .04, .318), .025, .047, 14)
        cyl('tar', (u*.136, .04, .347), .013, .015, 12)
    for j in range(25):
        a=rg.uniform(.0, 1)
        x=-.185+.372*a
        box(rg.choice(['zinc', 'alder', 'rust']), (x, -.17, .079+rg.uniform(-.004, .006)), (rg.uniform(.004, .024), .004, .0025), .001)
    box('brass', (.129, -.175, .065), (.097, .003, .024), .001)
    label('TESTED', 'ink', (.128, -.177, .066), .015)
    for x in [.09, .168]:cyl('iron', (x, -.177, .066), .0017, .0018, 8, (90, 0, 0))

def dial_glass():
    m=material('glass', (.658, .698, .675), .146, .739, .42)
    nt=m.node_tree; N=nt.nodes.new; L=nt.links.new
    a=N('ShaderNodeBsdfTransparent')
    b=craft.principled(m)
    mix=N('ShaderNodeMixShader')
    mix.inputs[0].default_value=.087
    L(a.outputs[0], mix.inputs[1]); L(b.outputs[0], mix.inputs[2]); L(mix.outputs[0], nt.nodes['Material Output'].inputs[0])
# Wind acts along negative X, except for hanging clothes in station-local coordinates.

# Wind, suspension hardware and numbered tickets
# ----------------------------------------------------------------------

def gust(f, delay=0):
    return sum(exp(-((f-g-delay)/8.4)**2) for g in base.GUSTS)

@contextmanager
def pivot(name, p, ang=0):
    global T, parent
    assert B is None
    save=T, parent; parent=obj(name, None, T@mov(p, ang)); T=I
    parent.empty_display_type='PLAIN_AXES'; parent.empty_display_size=.016
    try:yield parent
    finally:T, parent=save

def animate(ob, kind='tag', k=1):
    """Key each oscillating piece in hinge space. Heavier catches lag and turn less."""
    old=ob.rotation_euler.copy()
    a=R.uniform(0, tau); period=R.uniform(29, 44); lag=R.uniform(-2, 5)
    for f in range(-3, 126, 3):
        g=gust(f, lag)
        s=sin(tau*f/period+a)
        t=sin(tau*f/52+a*.31)
        if kind=='tag':
            # Counterfoils drift sideways and twist against the pull in short bursts.
            x=.044+.049*t+.062*g+.029*sin(f*.84+a)
            y=.086+.115*s+.244*g
            z=.237*sin(.21*f+a)-.461*g+.101*sin(f*.44+a)
        elif kind=='eel':
            x=.011+.032*t+.037*g
            y=.031+.027*s+.114*gust(f, lag+4)
            z=.103*(s+t)-.146*g
        elif kind=='rail':
            x=.035+.094*sin(f*.159)+.17*g
            y=z=0
        elif kind=='cloth':
            x=.07+.05*s+.148*g; y=.08+.063*t+.19*g; z=.071*t
        elif kind=='hook':
            x=.039+.103*s+.14*g; y=.085+.064*t+.16*g; z=.117*s
        ob.rotation_euler=tuple(v+d*k for v, d in zip(old, (x, y, z)))
        ob.keyframe_insert('rotation_euler', frame=f)
    ob.animation_data.action.name=ob.name+' breeze'

def rack_mats():
    skin('silver eel', (.256, .239, .125), .227, .29, .6, 28, None, .00057)
    skin('olive eel', (.065, .08, .039), .18, .308, .71, 41, None, .00046)
    skin('bronze eel', (.157, .103, .054), .206, .28, .632, 35, None, .00053)
    skin('eel belly', (.457, .393, .256), .245, .27, .611, 51)
    skin('hemp', (.355, .218, .113), .636, 0, 0, 66)
    skin('sisal', (.466, .367, .197), .51, 0, .03, 48, (1, 1, 5))
    skin('buff', (.621, .427, .216), .61, 0, 0, 53, None, .00036)
    skin('rose', (.587, .235, .188), .653, 0, 0, 43, None, .00044)
    skin('flax', (.66, .627, .533), .74, .01, .026, 51)
    skin('jade', (.153, .296, .234), .533, .02, .095, 43)

def eel(length, dia, yaw):
    i=tally['eels']
    # Keep the two short lots nearer the empty hooks, alternate belly and flank.
    if i<8:
        length=(.648, .741, .483, .602, .555, .706, .527, .627)[i]
        dia=(.051, .063, .049, .058, .047, .055, .047, .061)[i]
        yaw=(69, -108, 54, -115, -77, 62, 122, -62)[i]
    add('eels')
    with at((0, 0, -.082), yaw):
        body=R.choice(['olive eel', 'olive eel', 'bronze eel', 'pilchard', 'codskin'])
        if i<8:body=('deep bottle','kelp black','sea bronze','deep bottle','kelp black','sea bronze','deep bottle','kelp black')[i]
        a=R.uniform(-pi, pi); b=R.uniform(-pi, pi)
        def middle(t):
            # Spinal S-curve and varying breadth, cap the snout at the hook.
            h=sin(t*9+a)-sin(a)
            upper=.011*sin(t*11)*exp(-2.72*t)*sin(i*3.67+1) if i<8 else 0
            return V((.010*h+.014*t*sin(t*12+b), upper+(.012+.016*t)*t*sin(t*10+a), -t*length))
        q=[(0, .31), (.013, .6), (.03, .821), (.064, .969), (.086, .92), (.108, 1), (.132, 1.07)]
        q.extend([(t/24, 1.104-.58*(t/24)-.481*(t/24)**3) for t in range(4, 25)])
        if i<8:
            tips.append((parent, T@middle(1)))
            # A narrow reflective lateral line, separated by dorsal speckles.
            rng=Random(311+i)
            for u in SIG:
                pts=[]
                for t, r in q[7:]:
                    radius=.5*dia*r
                    p=middle(t)+V((u*(.92-t**3*.373)*radius, .216*radius, 0))
                    pts.append(p)
                    if t<.76:
                        blob('silver eel' if u>0 else 'lateral line', p+V((0, rng.uniform(-.008, -.003), 0)), (.0018, .0015, .003), 5, 3)
                tube('lateral line', pts, .00117, 4)
                for j in range(4):
                    t, r=rng.choice(q[6:18]); radius=.5*dia*r
                    p=middle(t)+V((u*.786*radius, -.51*radius, 0))
                    blob('brine', p, (.0028, .0027, .0049), 6, 3)
            if i in (2, 6):
                with at(middle(.103)):
                    ring('hemp', (0, 0, 0), dia*.492, .003, 13, 4)
                    ring('sisal', (0, 0, -.007), dia*.498, .0024, 13, 4, (2, -8, 0))
                    tube('hemp', [(0, -dia*.502, 0), (.018, -dia*.621, -.016), (.013, -dia*.726, -.062)], .0022, 4)
                    tube('sisal', [(0, -dia*.51, -.003), (-.023, -dia*.791, -.044)], .0026, 4)
        # From tail to mouth, looking down the z axis.
        rings=[]; side=[]
        for t, r in reversed(q):
            v=middle(t); radius=dia*r*.5
            side.append(v+V((0, radius*(1+min(.51, t)), 0)))
            rings.append([v+V((radius*x*(.95-t**3*.38), radius*y, 0)) for x, y in circles(12)])
        vertices=sum(rings, [])
        # A single welded profile keeps the highlight continuous through the colours.
        belly='pale eel' if i in (0,1,4,5,7) else 'eel belly'
        flank='lateral line' if i in (1,4,7) else 'silver eel'
        part(body,vertices,[(r*12+j,r*12+(j+1)%12,(r+1)*12+(j+1)%12,(r+1)*12+j)
                             for r in range(len(q)-1) for j in range(12)],True)
        row=[body]*6+[flank]+[belly]*4+[flank]
        B[2][-12*(len(q)-1):]=[B[3].setdefault(k,len(B[3])) for k in row]*(len(q)-1)
        part('silver eel', rings[-1], [tuple(range(12))])
        # An undulating continuous fin barely clears the dark side.
        fin=[p for j in range(17) for p in (rings[j][3], side[j])]
        part('fin', fin, [(i*2, i*2+1, i*2+3, i*2+2) for i in range(16)], True)
        for u in SIG:
            if i<8:head_detail(i,u,middle,dia)
            h=middle(.044)
            with at(h+V((u*dia*.403, .0017, 0)), (0, u*90, 0)):
                blob('roe gold', (0, 0, 0), (.0082, .0072, .0042), 10, 4)
                blob('vitreous', (0, 0, .0035), (.0054, .0057, .0034), 10, 4)
                blob('glint', (-.001, .002, .0068), (.0017, .0016, .0009), 6, 3)
            a0=middle(.097)
            tube('gill', [a0+V((u*.44*dia, v*dia, t)) for v, t in [(-.213, .008), (-.28, -.001), (-.226, -.009)]], .0016, 5)
            if i>=8:
                with at(middle(.124)):blob('fin', (u*dia*.558, -.005, -.013), (.0024, .011, .03), 8, 4, (23, -u*15, 0))
        tube('ink', [middle(.037)+V((-dia*.34, -dia*.195, 0)), middle(.01)+V((0, -dia*.286, 0)), middle(.037)+V((dia*.34, -dia*.195, 0))], .0014, 4)

def hook(k='nickel'):
    add('hooks')
    pts=[(-.021, .002), (-.017, .014), (-.008, .021), (.008, .021), (.017, .013), (.02, .003), (.013, -.017), (-.018, -.063), (-.022, -.078), (-.019, -.089), (-.01, -.097), (.006, -.1), (.017, -.094), (.022, -.083), (.018, -.061)]
    tube(k, [(x, 0, z) for x, z in pts], [.0036]*14+[.00086], 7)

def ticket(size, yaw):
    add('tied tickets')
    with batch('Punched docket', ang=yaw):
        w, h=size; q=R.uniform(.05, .132)
        k=R.choice(['flax', 'chalk', 'buff', 'buff', 'rose', 'jade'])
        t=tally['tied tickets']
        w,h,curl,k=ticket_stock(size,t,k)
        if t==1:q=.137; w=.048
        if t==3:q=.041
        if t==5:q=.102
        tube(R.choice(['hemp', 'sisal', 'flax']), [(-.004, 0, .005), (.008, 0, -q*.41), (0, -.004, -q-.012), (-.008, .002, -q*.55), (-.004, .003, .003)], .00151, 5)
        ring('hemp', (0, 0, .001), .006, .002, 8, 4, (0, 90, 0))
        with at((0, 0, -q)):
            fibre_card(w,h,curl,k)
            cyl('brass', (0, 0, -.014), .0067, .003, 10, (90, 0, 0))
            cyl('ink', (0, 0, -.014), .003, .004, 8, (90, 0, 0))
            label(str(R.randrange(11, 97)), 'ink', (0, -.0011, -h*.427), w*.572, (90, 0, R.uniform(-7, 9)), R.uniform(.064, .243))
        # short twine ends flare on the blind side
        tube('sisal', [(0, 0, -q), (.017, .006, -q-.016), (.038, .003, -q+.003)], .00112, 4)

def railfeet(w, h, metal, mode):
    paint='dock wall' if w>1 else 'coaming'
    if w>1.5:paint='faded pea'
    for u in SIG:
        with at((w*.5*u, 0, 0)):
            if metal:
                cyl('faded pea' if mode=='eel far' else ('coaming' if mode=='sail' else 'iron'), (0, 0, h/2), .0165, h, 12)
                cyl('zinc', (0, 0, .03), .024, .064, 16)
                box('iron', (0, 0, .007), (.094, .102, .016), .004)
                for t in SIG:nail((.021*t, -.031, .015), (0, 0, 0), True)
                for z in [.071, h-.063, h-.021]:
                    cyl('brass' if z>.1 else 'rust', (0, 0, z), .021, .021, 12)
                blob('iron', (0, 0, h), (.023, .023, .024), 12, 5)
            else:
                box('end post' if w<.9 and u==1 else paint, (0, 0, h/2), (.047, .052, h+.004), .003)
                beam('alder', (0, -.052, .001), (0, 0, .137), .026, .022, .002)
                box('zinc', (0, -.004, .051), (.051, .055, .044), .002)
                nail((0, -.033, .061), washer=True)
                for y in range(4):ring('hemp', (0, 0, h-.07+.006*y), .034, .004, 9, 4)
    if metal:cyl('iron', (0, 0, h), .013, w+.072, 12, (0, 90, 0))
    else:box(paint, (0, -.02, h-.016), (w+.093, .042, .041), .003)

def rack(p, yaw, w, h, mode, n):
    add('hanging racks')
    offset=-.257 if mode=='eel near' else 0
    with at(p, yaw):
        with batch(mode+' rail'):
            railfeet(w, h, mode!='tags', mode)
            if offset:
                for u in SIG:
                    x=w/2*u
                    tube('iron', [(x, .008, h), (x, offset, h)], .013, 12)
                    tube('zinc', [(x, 0, h-.196), (x, offset+.066, h-.011)], .008, 8)
                    for yy in (offset, offset+.065, -.031):
                        cyl('rust' if yy==offset else 'brass', (x, yy, h), .017, .023, 11, (90, 0, 0))
                    for j in range(5):
                        ring('hemp', (x, offset+.009*j, h), .015, .003, 11, 4, (90, 0, 0))
                cyl('iron', (0, offset, h), .013, w+.061, 14, (0, 90, 0))
                for u in SIG:blob('brass', (w*.5*u, offset, h), (.023, .022, .021), 11, 4)
        if mode=='tags':
            ticket_line(w,h)
            supplies(w,h,n)
            if n==8:
                state=R.getstate(); weighhouse(w,h); R.setstate(state)
            for j in range(n):
                s=(j+R.uniform(.34, .67))/n
                if n==8:s=(.118,.241,.337,.486,.638,.743,.848,.945)[j]
                if n==7:s=(.067,.162,.322,.461,.528,.779,.908)[j]
                if n==16:s=(.029,.125,.153,.228,.251,.339,.4,.429,.547,.614,.668,.721,.753,.883,.901,.976)[j]
                with pivot('Docket', (w*(s-.5), -.031-.023*sin(pi*s), h-.042-.082*sin(pi*s))) as o:
                    size=(R.uniform(.05, .075), R.uniform(.089, .125))
                    theta=R.uniform(-43, 28)
                    if n==8 and j in (1, 3):
                        # Keep the base set of loose tags. Pair one peg with a knotted ticket.
                        receipt(j, 'flax' if j==1 else 'rose')
                        with at((.042, .016, -.021), 4):
                            ticket((size[0]*.841, size[1]*.765), theta+40)
                    else:
                        ticket(size, theta)
                    animate(o, 'tag', R.uniform(.82, 1.11))
                    lift_ticket(o,w,s)
            return
        # The whole lower rail can move, and each catch swings from the rail.
        with pivot(mode+' swivel', (0, offset, h)) as swivel:
            with batch('Hanging iron'):
                for u in SIG:
                    x=u*(w/2-.056)
                    ring('zinc', (x, 0, .001), .018, .0045, 11, 5, (0, 90, 0))
                    tube('iron', [(x, 0, -.018), (x, 0, -.074)], .0055)
                    ring('brass', (x, 0, -.076), .017, .0046, 11, 5, (0, 90, 0))
                cyl('zinc', (0, 0, -.076), .012, w-.064, 14, (0, 90, 0))
            animate(swivel, 'rail')
            for j in range(n):
                x=(w-.171)*((j+R.uniform(-.264, .264))/(n-1)-.5)
                if offset:x=(-.398, -.311, -.243, -.173, -.061, .044, .177, .23, .292, .396)[j]
                if mode=='tools':x=(w-.208)*(j/(n-1)-.5)
                with pivot('Shackle', (x, 0, -.076)) as ob:
                    full=mode.startswith('eel') and j not in [2, n-3]
                    with batch('Silver eel' if full else 'Hook'):
                        with at(ang=R.uniform(66, 120)):
                            hook(R.choice(['iron', 'nickel', 'zinc', 'nickel']))
                        if full:
                            eel(R.uniform(.42, min(h-.304, .81)), R.uniform(.041, .068), R.choice([-1, 1])*R.uniform(52, 109))
                    if offset and j==2:
                        state=R.getstate(); sale_mark(); R.setstate(state)
                    if mode=='tools': tool_hang(j)
                    animate(ob, 'eel' if full else ('cloth' if mode=='tools' else 'hook'), R.uniform(.76, 1.082))

def rails(i):
    if i==0:
        rack((.593, .503, 0), -.7, .981, 1.103, 'eel near', EEL_COUNTS[0]+2)
        rack((-.603, .506, 0), 1, 1.028, 1.016, 'tags', 8)
    elif i==1:
        rack((-.745, .492, 0), 0, .589, 1.013, 'tags', 7)
        rack((.359, .468, 0), 1, 1.297, .729, 'sail', 8)
    elif i==2:
        rack((-.343, .47, 0), -.4, 1.438, 1.144, 'eel far', EEL_COUNTS[1]+2)
    elif i==3:
        rack((-.125, .514, 0), .3, 1.732, .974, 'tags', N_TAGS-15)
    elif i==4:
        rack((-.043, .459, 0), 0, 1.960, 1.071, 'tools', N_HOOKS-sum(EEL_COUNTS)-12)

tips=[]

def tip_position(obj, p, frame):
    # Only local Euler channels are animated on the hook and rail. Evaluate them
    # directly at build time to avoid advancing anybody else's scene or simulations.
    while obj:
        channels=obj.animation_data.action.fcurves
        euler=Euler([fc.evaluate(frame) for fc in channels])
        p=euler.to_matrix()@p+obj.location
        obj=obj.parent
    return p

def water_drops():
    # Follow the swinging hook until release, retain lateral momentum, accelerate
    # through the fall. Each point is baked to ordinary transform curves.
    for i, (hinge, tip) in enumerate(tips):
        with batch('Weeping tail %02d'%i) as group:
            turn('brine', (0, 0, 0), [(.001, -.005), (.0043, -.004), (.005, -.001), (.004, .002), (.0012, .005)], 9, cap=True)
            blob('spindrift', (-.001, -.002, .001), (.002, .002, .0026), 6, 3)
        ob=group[0]
        add('drops shed', len(DROP_FRAMES[i]))
        for f in range(0, 123):
            f0, f1=DROP_FRAMES[i]
            release=f0 if f<f0+16 else f1
            dt=f-release
            pt=tip_position(hinge, tip, min(release, f))
            pt.z-=.003
            if dt<=0:
                stretch=max(.001, min(1, 1+dt/31))
                S=(stretch**.53, stretch**.53, stretch*(1+.377*exp(dt*.58)))
            else:
                vel=(pt+V((0, 0, .003))-tip_position(hinge, tip, release-1))
                pt+=vel*min(dt, 10)+V((-.00032, 0, -9.81*.5))*(min(dt, 11)/24)**2
                if pt.z<.95:
                    S=(.001,)*3; pt.z=.95
                else:S=(.841, .841, min(3.9, 1+.5*dt))
            ob.location=pt
            ob.scale=S
            ob.keyframe_insert('location', frame=f)
            ob.keyframe_insert('scale', frame=f)
        ob.animation_data.action.name=P+'Salt drip'

def receipt(j, hue):
    """Counterfoils and short carbon copies pegged behind the weighing pan."""
    add('clipped auction slips')
    long=j==1
    w=.105 if long else .087
    h=.178 if long else .129
    gap=.036 if long else .069
    with batch('Perforated account', ang=(-5, 4 if long else -7, 8 if long else -19)):
        with at((0, -.007, -gap)):
            # An uneven lower edge, one corner folding toward us.
            a=[(-w/2, 0, 0), (-w/2, 0, -h+.001)]
            for m in range(1, 10):
                a.extend([(-w/2+(m-.3)*w/10, 0, -h+.002), (-w/2+m*w/10, 0, -h-.002)])
            a.extend([(w/2, 0, -h+.024), (w/2, 0, 0)])
            sew(hue, [list(reversed(a)), [(x, y+.0013, z) for x, y, z in a[::-1]]], True, False)
            part('flax', [(w/2-.011, -.0001, -h), (w/2, -.0001, -h+.024), (w/2-.026, -.015, -h+.029)], [(0, 1, 2)])
            for t in (-1, 1):
                box('wash', (t*w*.403, -.001, -h*.562), (.001, .0004, h*.673))
            # A dark carbon duplicate showing beneath the original.
            box('jade' if long else 'buff', (.004, .007, -.5*h), (.967*w, .001, h*1.04), 0, (2, 6, 0))
            label('SOLD' if long else 'P. 4', 'wash', (0, -.001, -.025), .022, 0, .07)
            for n in range(6):
                z=-h*(.321+n*.094)
                box('old paint', (0, -.0009, z), (.89*w, .0006, .001))
                if n<4:
                    label(str(14+n*3+j), 'ink', (-.018, -.0011, z+.007), .013, 0, .18)
                tube('ink', [(.003, -.0015, z+.005), (.009, -.0015, z+.008), (.017, -.0015, z+.004), (.021, -.0015, z+.008), (.031, -.0015, z+.006)], .00074, 4)
            tube('red selvedge', [(-.036, -.003, -h*.81), (.004, -.003, -h*.592), (.041, -.003, -h*.442)], .00132, 4)
            for px in (-.034, 0, .034):
                cyl('ink', (px, -.00048, -.009), .0022, .0031, 7, (90, 0, 0))
            # Spring peg and pin.
            with at((-.002, -.005, .018), (-8, 11, -3)):
                for u in SIG:
                    box('fresh' if long else 'ochre', (0, .011*u, .012), (.015, .009, .069), .002, (-u*9, 0, 0))
                cyl('zinc', (0, 0, .011), .006, .022, 9, (0, 90, 0))
                ring('iron', (0, 0, .012), .009, .0018, 9, 4, (0, 90, 0))
            tube('sisal', [(.005, -.007, -.005), (.011, .004, .021), (.006, .007, gap+.004), (0, .008, gap), (-.003, .008, gap-.007)], .0026, 6)

# Keyed cloth surfaces
# ----------------------------------------------------------------------

def cloth_mats():
    for k, c in [('sail', (.413, .301, .164)), ('edge tape', (.221, .151, .072)), ('old paint', (.088, .127, .124)), ('red selvedge', (.383, .108, .062)), ('teacloth', (.543, .535, .417)), ('blue workshirt', (.067, .152, .18)), ('oilskin', (.452, .22, .049))]:
        mt=material(k, c, .452, .012, .077)
        nt=mt.node_tree
        pig=craft.principled(mt)
        pig.inputs['Sheen Weight'].default_value=.202 if k!='oilskin' else .041
        # Windblown salt dying down into tide stains and long wet, stretched fibres.
        N, L=nt.nodes.new, nt.links.new
        uv=N('ShaderNodeTexCoord').outputs['Object']
        def stretch(q):
            sc=N('ShaderNodeVectorMath'); sc.operation='MULTIPLY'
            L(uv, sc.inputs[0]); sc.inputs[1].default_value=q
            return sc.outputs[0]
        def mul(a, b):return craft._math(nt, 'MULTIPLY', a, b)
        def plus(a, b):return craft._math(nt, 'ADD', a, b)
        def clamp(a):return craft._math(nt, 'ADD', a, 0., clamp=True)
        warp=stretch((1., .47, .212))
        vertical=craft._noise(nt, 24, 3, coords=warp).outputs[0]
        weather=craft._noise(nt, 4.5, 5, coords=uv).outputs[0]
        weave=craft._noise(nt, 181, 2, coords=stretch((1.71, .47, .76))).outputs[0]
        xy=N('ShaderNodeSeparateXYZ'); L(uv, xy.inputs[0])
        field=plus(mul(weather, .59), mul(vertical, .41))
        tide=clamp(plus(mul(xy.outputs[2], -2.24), mul(field, 1.26)))
        fac=clamp(plus(plus(mul(field, 5.1), -2.91), mul(tide, .81)))
        fibre=craft._mix_color(nt, vertical, [v*.684 for v in c], [min(.81, v*1.24) for v in c])
        damp=craft._mix_color(nt, fac, fibre, [v*.423 for v in c])
        L(damp, pig.inputs['Base Color'])
        L(plus(mul(fac, -.29), .594 if k!='oilskin' else .448), pig.inputs['Roughness'])
        bump=N('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.00124
        bump.inputs['Strength'].default_value=.493
        L(weave, bump.inputs['Height']); L(bump.outputs[0], pig.inputs['Normal'])

def sheet(name, nx, ny, coord, pattern, thick=.002, animate_mesh=True, tear=False):
    """Grid with rolled edge, a dogleg rip and three relative keys, pinned analytically."""
    positions=[]; faces=[]; slots={}; mid=[]; sm=[]
    def face(q, k):
        faces.append(q); mid.append(slots.setdefault(k, len(slots))); sm.append(True)
    def a(i, j):return (ny+1)*i+j
    for i in range(nx+1):
        for j in range(ny+1):
            positions.append((i/nx, j/ny, 0))
            if i*j and not (tear and ((i==nx//3 and j>ny-6) or (i==nx//3+1 and j>ny-2) or (i in [nx-4, nx-5] and j==ny))):
                face([a(i-1, j-1), a(i-1, j), a(i, j), a(i, j-1)], pattern(i, j))
    edge=list(range(ny+1))+[a(i, ny) for i in range(1, nx)]+[a(nx, j) for j in range(ny, -1, -1)]+[a(i, 0) for i in range(nx-1, 0, -1)]
    start=len(positions)
    for j, v in enumerate(edge):positions.append((*positions[v][:2], thick))
    for j, v in enumerate(edge):
        jj=(j+1)%len(edge)
        face([v, start+j, start+jj, edge[jj]], 'edge tape')
    if nx==66:
        # Sew the old sail by hand. The seams and patch share the billow keys.
        def strip(u, v, du, dv, w, k):
            j=len(positions)
            di, dj=(w, 0) if abs(du)<abs(dv) else (0, w)
            positions.extend([(u-di, v-dj, -.004), (u+du-di, v+dv-dj, -.004),
                              (u+du+di, v+dv+dj, -.004), (u+di, v+dj, -.004)])
            face((j, j+1, j+2, j+3), k)
        for u in (9.23, 15.95, 46.36, 56.83):
            for j in range(61):
                strip(u/nx, .032+.014*j, .00025*sin(j*2), .008, .00128, 'flax' if u<12 or u>50 else 'edge tape')
        for j in range(9):
            for i in [26, 35]:strip((47.13+.872*j)/66, (i+.145)/43, .0072, 0, .001, 'buff')
        for i in range(13):strip((17+i*.671)/66, .312+i*.012, .011, .013, .003, 'edge tape')
        rg=Random(773)
        for side in (17.4,26.5):
            for j in range(16):
                strip(side/66,.307+.0118*j,.006,.004,.00133,'flax')
        for side in (13.39,20.33):
            for j in range(17):
                strip((17.38+.553*j)/66,side/43,.0038,rg.uniform(-.0009,.0009),.0021,'flax')
        # Marine canvas stencils, lines rubbed away unevenly on lifted folds
        glyphs=[[(0,1,0,0),(0,0,1,1),(1,1,1,0)],
                [(0,0,.93,0),(.94,0,.94,1),(.1,.47,1,.47),(0,1,.92,1)],
                [(0,0,1,0),(1,0,.23,1)]]
        for letter,strokes in enumerate(glyphs):
            for x,y,x1,y1 in strokes:
                for m in range(11):
                    du=(x1-x)*.049/11
                    dv=(y1-y)*.127/11
                    if rg.random()<.048:continue
                    u=.465+letter*.071+x*.049+m*du
                    v=.249+y*.127+m*dv-.051*(u-.46)
                    strip(u,v,du*1.076,dv*1.08,rg.uniform(.004,.008) if abs(dv)>0 else rg.uniform(.005,.009),'old paint')
        for i in range(39):
            u=rg.uniform(.134,.642)
            v=rg.choice([.142,.357,.488])+rg.uniform(-.025,.025)
            strip(u,v,.003*sin(i),rg.uniform(.009,.038),rg.uniform(.0007,.003),'edge tape' if i%3 else 'teacloth')
    ob=mesh(name, [coord(*q, 0) for q in positions], faces, mid, slots, sm, T)
    if animate_mesh:
        # Fixed fibre coordinates make stains stay with the billowing cloth.
        if nx==66:
            rest=ob.data.attributes.new(P+'sailRest','FLOAT_VECTOR','POINT')
            rest.data.foreach_set('vector',[x for vertex in ob.data.vertices for x in vertex.co])
            for i,mt in enumerate(list(ob.data.materials)):
                clone=mt.copy()
                clone.name=P+'Fly '+mt.name[4:]
                nt=clone.node_tree
                uv=nt.nodes.new('ShaderNodeAttribute');uv.attribute_name=P+'sailRest'
                for link in list(nt.links):
                    if link.from_node.type=='TEX_COORD' and link.from_socket.name=='Object':
                        nt.links.new(uv.outputs['Vector'],link.to_socket)
                ob.data.materials[i]=clone
        ob.shape_key_add(name='Stitched')
        ob.data.shape_keys.name=P+name+' wind'
        for kind, keyname in enumerate(['Lift', 'First billow', 'Return'], 1):
            key=ob.shape_key_add(name=keyname, from_mix=False)
            key.slider_min=-1.; key.slider_max=1.3
            key.data.foreach_set('co', [d for q in positions for d in coord(*q, kind)])
            for frame in range(-2, 126, 3):
                g=gust(frame, 1.6)
                key.value=(.181+.754*g+.061*sin(frame*.224), (.348+.51*g)*sin(frame*.26), (.367+.47*g)*cos(frame*.26))[kind-1]
                key.keyframe_insert('value', frame=frame)
        ob.data.shape_keys.animation_data.action.name=P+name+' flutter'
    return ob

def sail():
    add('torn sails'); add('cloths and covers')
    # A tent over the right-hand lot. Slack between two grommets, then a long torn fly.
    def surf(u, v, th, k):
        x=-.242+1.215*u
        arch=sin(pi*u)
        crumple=.016*sin(25*u+v*1.23)+.014*sin(50*u+v*4.17)+.006*sin(91*u-v*3.4)
        tension=(sin(32*atan2(u+.01, v+.01))*exp(-3.6*(u+v))+
                 sin(27*atan2(1-u, v+.04))*exp(-3.2*(1-u+v)))
        crumple+=.106*tension+.008*sin(41*(u+.122*v)+2*sin(5*v))
        crumple+=.007*sin(86*u+2*sin(13*v)+.3)*sin(pi*v)+.004*cos(139*u+v*23)
        loose=sin(pi*v*.774)
        drop=max(0, (v-.618)/.382)
        sag=.188*arch*(1-v)**3
        if v<.625:
            y=.423-1.556*v+th*.38
            z=.704-.856*v-sag+.053*sin(v*4.88)-th
        else:
            t=(v-.625)/.375
            y=-.55-.103*(1-exp(-6*t))-.064*t+.026*t*sin(12*u)+th
            z=.172-.593*t-.047*t*sin(u*8)+t*t*(.012*sin(u*36)+.006*sin(u*171))
        x+=loose*(.012*sin(v*5+u*23)-.026*drop)
        z+=crumple*loose
        y+=crumple*drop*1.57
        wt=arch**.91
        if k==1:
            y-=wt*(.084*drop+.012*loose)
            z+=wt*(.17*loose+.106*drop)
            x-=.098*loose*wt
        if k in (2, 3):
            wave=sin(4.62*u+v*4.73+(k-2)*pi/2)
            z+=wt*wave*(.047*loose+.042*drop)
            y+=wave*drop*wt*.058
            x+=wave*wt*loose*.031
        return (x, y, z)
    def textile(i, j):
        if i in [1, 66] or j in [1, 43]:return 'edge tape'
        if i in (6, 8, 9, 57, 58, 60):return 'old paint'
        if i in (16, 47) or j in [41]:return 'teacloth'
        if i in range(48, 56) and j in range(27, 36):return 'edge tape'
        if i in range(18,27) and j in range(14,21):return 'blue workshirt' if j!=19 else 'old paint'
        if i in (29,31) and j<40:return 'red selvedge'
        if i in (30,32):return 'edge tape'
        if i in (5, 61):return 'red selvedge'
        if i in [11, 55]:return 'red selvedge'
        return 'sail'
    sheet('Twice patched tarpaulin', 66, 43, surf, textile, .0038, True, True)
    with batch('Canvas tie-downs'):
        for s in SIG:
            x, y, z=surf((s+1)/2, 0, 0, 0)
            ring('brass', (x, y, z), .014, .0035, 12, 5, (-27, 0, 0))
            tube('hemp', [(x, y, z), (x, .469, .752), (x+s*.023, .492, .721), (x, .436, .694)], .0048, 6)
            x, y, z=surf((s+1)/2, 1, 0, 0)
            ring('brass', (x, y, z+.006), .016, .0037, 12, 5, (90, 0, 0))
            tube('hemp', [(x, y, z), (x-.012, y-.012, z-.039), (x, y, z-.126)], .0048, 6)
            cyl('zinc', (x, y, z-.134), .026, .105, 12)
            ring('iron', (x, y, z-.114), .026, .004, 12, 5)
        # A salt box and a rolled weight under the ridge.
        box('alder', (.404, .025, .063), (.666, .448, .127), .007)
        cyl('pitch', (.399, .055, .222), .105, .631, 18, (0, 90, 0))
        cyl('zinc', (.41, .051, .232), .051, .787, 12, (0, 90, 0))

def horse_sheet(w, h, k):
    add('cloths and covers'); add('torn sails')
    def coord(u, v, th, mode):
        x=(u-.5)*w
        q=(v-.34)
        y=-(.136*sin(min(.5*pi, abs(q)*13))+.213*abs(q))*(1 if q>=0 else -1)-.026*sin(u*28+v*2)*abs(q)+th
        z=h+.004-.94*max(0, abs(q)-.037)+.021*cos(5*u)*q-.023*sin(18*u)*q
        if mode==1 and q>0:
            x-=q*.139; z+=q*.103*sin(pi*u)
            y-=.077*q
        if mode>1 and q>0:
            y+=.072*q*cos(8*u+q*3+(mode-2)*pi/2)
        return (x, y, z)
    def dye(i, j):return 'teacloth' if i in (3, 5, 25, 27) else k
    sheet('Bait cloth', 29, 21, coord, dye, .003, True, True)

def rag(width, height, k):
    add('cloths and covers')
    def coord(u, v, th, mode):
        x=(u-.5)*width*(.081+.91*v**.48)
        y=(.024*sin(6*pi*u-v*2)+.017*sin(u*14+v*2))*sin(pi*v*.51)+th
        z=-.079-v*height+v*(.036*sin(u*3.58)-.028*u)
        return (x+.042*v*v, y-.034*v, z)
    def dye(i, j):
        return ('red selvedge' if k=='teacloth' else 'teacloth') if j in (13, 15) else k
    sheet('Damp towel', 14, 17, coord, dye, .002, False)

def tool_hang(j):
    if j in [1, 3, 5, 7, 9, 11, 12, 14]:
        rag(R.uniform(.101, .146), R.uniform(.275, .512), R.choice(['teacloth', 'blue workshirt', 'oilskin', 'sail']))
    elif j in [0, 4, 15, 19]:
        with batch('Tether'):
            for i in range(3):
                tube('hemp', [(.031*c+i*.004, i*.004, .168*s-.258) for c, s in circles(21)], .006, 5, closed=True)

def hand_cloth():
    """The tray pins a wet folded cloth near the customer's edge."""
    add('cloths and covers')
    def cloth(u, v, th, k):
        x=.622+u*.287+.01*sin(v*4)
        t=max(0, (v-.25)/.75)
        ripple=.011*sin(u*17-t*5)+.006*sin(u*31+t*1.93)
        y=-.434-.359*min(v, .25)-.079*(1-exp(-t*15))+.54*ripple*t+th
        z=.002+.0016*sin(u*19)-.259*t*(.89+.227*sin(5*u)+.052*sin(19*u))-th
        x-=.086*t*(.49+u)
        if k==1:
            x-=t*.091; y-=.049*t; z+=.053*t*t
        if k in (2, 3):
            y+=t*.021*sin(9*u+t*2+k*1.57)
            z+=t*.012*sin(5*u+t+k*1.57)
        return (x, y, z)
    def pattern(i, j):
        if j in (16, 18, 19) or i==4:return 'teacloth'
        if j==15 or i==5:return 'red selvedge'
        if j==20 or i==24:return 'old paint'
        return 'blue workshirt'
    sheet('Wet wiping cloth', 24, 20, cloth, pattern, .0024, True, False)

def scale_paper():
    """Greaseproof folded over the pan, with one unweighted corner."""
    add('greaseproof sheet')
    with at((-.804, -.198, 0), 36):
        def coord(u, v, th, k):
            x=.008+.138*u+.025*v
            y=-.081-.119*min(1, v/.486)-.024*v+th
            t=max(0, (v-.45)/.55)
            z=.495+.045*sin(min(1, v/.45)*pi*.5)+.003*sin(12*u+1.5*v)-th
            z-=.097*t*(1.21-.57*u)
            x-=.029*t*t
            if k==1:x-=.026*t; y-=.035*t; z+=.027*t
            if k in (2, 3):
                z+=.017*t*sin(u*6+v*3+k*1.57); y+=.023*t*cos(u*3+v*6+k*1.57)
            return x, y, z
        def dye(i, j):
            return 'sisal' if i in (3, 4) or j==15 else 'flax'
        sheet('Pan liner', 13, 17, coord, dye, .0009)

# Floor dressing and the hand winch
# ----------------------------------------------------------------------

def boot(p, yaw, k):
    add('rubber boots')
    with batch('Sea boot', p, yaw):
        h=R.uniform(.31, .431)
        for mat, profile in [
            ('tar', [(0, .062, .15, -.068), (.012, .068, .152, -.068), (.032, .066, .15, -.068)]),
            (k, [(.029, .065, .149, -.068), (.049, .064, .148, -.067), (.074, .061, .139, -.061), (.103, .058, .085, -.008), (.125, .053, .071, .004), (.141, .058, .074, -.002), (.149, .052, .072, .002), (.17, .055, .069, .004), (h-.022, .08, .083, .015), (h, .081, .086, .014), (h-.005, .075, .08, .014)]),
            ('ink', [(h-.005, .075, .08, .014), (h-.024, .073, .08, .014), (.155, .051, .062, .008)])]:
            sew(mat, [[(x*a, y*b+c, z+(.013*x+.006*y if z>h-.05 else 0)) for x, y in circles(16)] for z, a, b, c in profile], mat=='tar')
        tube('ochre' if k!='ochre' else 'tar', [(x*.08, .015+y*.086, h-.014+.013*x+.006*y) for x, y in circles(18)], .006, 5, closed=True)
        for j in range(6):box('ink', (0, -.161+.028*j, .011), (.106, .018, .019), 0)
        tube(k, [(-.019, .094, h-.042), (-.015, .099, h+.018), (.014, .101, h+.025), (.019, .094, h-.038)], .0056)
        box('rust', (0, -.065, h-.057), (.047, .008, .021), .003)

def bucket(p, k, yaw=0):
    add('empty buckets')
    with batch('Pail', p, yaw):
        h=R.uniform(.237, .334); r=R.uniform(.125, .157)
        turn(k, (0, 0, 0), [(r*.783, 0), (r*.79, .02), (r, .95*h), (r, h), (r-.006, h), (r-.007, h-.009), (r*.763, .012)], 24, cap=True)
        for t in [.018, .814, .997]:ring('zinc' if k!='zinc' else 'iron', (0, 0, h*t), r*(.786+.218*t), .0048, 21, 5)
        for s in SIG:
            box('aluminium', (s*r, 0, h-.043), (.011, .041, .064), .004)
            cyl('brass', (s*(r+.005), 0, h-.042), .012, .019, 10, (0, 90, 0))
        with at((0, 0, h-.043), (R.choice([118, 71, -66, 14]), 0, 0)):
            a=[(r*1.063*cos(pi*i/16), 0, r*1.15*sin(pi*i/16)) for i in range(17)]
            tube('zinc', a, .0048)
            cyl('pitch', (0, 0, r*1.126), .012, .094, 9, (0, 90, 0))

def hose(p, r, yaw, k):
    add('hose coils')
    with batch('Hose', p, yaw):
        a=[]; turns=R.randint(3, 5)
        for i in range(24*turns+1):
            s=i*tau/24
            rr=r+.013*sin(s*2.056)+.004*sin(s*.53)
            a.append((rr*cos(s)+.008*cos(s*.54), .81*rr*sin(s), .016+.031*i/24))
        a.extend([(r+.016, .066, a[-1][2]), (r+.09, .137, .069), (r+.113, .187, .027)])
        tube(k, a, .015, 7)
        tube('brass', [a[-1], (r+.132, .23, .019), (r+.14, .26, .019)], .02, 10)
        for s in SIG:tube('hemp', [(s*(r-.021), 0, .003), (s*(r-.035), 0, .025+turns*.031), (s*(r+.028), 0, .029+turns*.031), (s*(r+.024), 0, .007)], .004)

def horse(p, yaw, w, h, cover=None):
    add('sawhorses')
    with at(p, yaw):
        with batch('Horse'):
            box(R.choice(WOODS), (0, 0, h-.062), (w, .101, .125), .005)
            for u in SIG:
                x=u*(w*.5-.16)
                box('pitch', (x, 0, .215), (.065, .429, .063), .003)
                beam('alder', (x, 0, .236), (x-u*.19, 0, h-.073), .052, .06, .001)
                for v in SIG:
                    beam(R.choice(WOODS), (x, v*.224, .011), (x, v*.041, h-.057), .069, .064, .002)
                    nail((x, v*.216, .217), (-90*v, 0, 0), True)
                box('iron', (x, 0, h-.083), (.094, .183, .084), .007)
                nail((x, -.097, h-.085), washer=True)
        if cover:horse_sheet(w*.68, h, cover)

def basket(p, yaw, w, d, h):
    add('wire baskets')
    with batch('Shrimper basket', p, yaw):
        if tally["wire baskets"] in CLAW_BASKETS: basket_lot(w, d, h, CLAW_BASKETS[tally["wire baskets"]])
        k=R.choice(['iron', 'rust', 'zinc', 'zinc', 'aluminium'])
        for t in [0, .35, .698, 1]:
            tube(k, rectloop(w*(.79+.211*t), d*(.81+.196*t), .038, h*t+.005, 3), .006 if t in (0, 1) else .003, 5, closed=True)
        for i in range(10):
            x=(i/9-.5)*(w-.08)
            tube(k, [(x, -d*.5, h), (x*.8, -d*.406, .006), (x*.8, d*.406, .006), (x, d*.5, h)], .0035, 4)
        for j in range(7):
            y=(j/6-.5)*(d-.08)
            tube(k, [(-w*.5, y, h), (-w*.395, y*.8, .009), (w*.395, y*.8, .009), (w*.5, y, h)], .0032, 4)
        for u in SIG:
            x=w*.5*u
            tube('zinc', [(x, .072, h), (x-.038*u, .057, h+.073), (x-.038*u, -.057, h+.073), (x, -.072, h)], .006)
            cyl('alder', (x-.038*u, 0, h+.073), .012, .104, 9, (90, 0, 0))

def creel(p, yaw, s=1):
    add('split pots')
    with batch('Broken lobster pot', p, yaw):
        w=.58*s; d=.392*s; h=.333*s
        if tally["split pots"]==1:pot_floats()
        for u in SIG:
            box('pitch', (0, u*(d*.5-.019), .022), (w+.034, .047, .044), .003)
            box('old pine', (u*(w*.5-.023), 0, .04), (.043, d, .041), .002)
        for j in range(9):
            x=w*(j/8-.5)
            a=[(x, .5*d*cos(pi*i/12), .024+h*sin(pi*i/12)) for i in range(13)]
            if j==6:
                tube('sisal', a[:5]+[(x+.051, .11, h+.067)], .008)
                tube('sisal', a[7:], .008)
            else:tube('alder' if j%2 else 'sisal', a, .009, 6)
        for i in range(1, 12):
            a=pi*i/12
            pts=[(w*(j/8-.5), (.5*d+.006*(-1)**j)*cos(a), .024+(h+.01*(-1)**j)*sin(a)) for j in range(9)]
            if 5<=i<=7:
                tube('hemp', pts[:5], .004, 5)
                tube('hemp', pts[6:], .004, 5)
            else:tube('hemp', pts, .0045, 5)
        for u in SIG:
            ring('sisal', (u*w*.406, 0, h*.54), .083*s, .009, 15, 5, (0, 90, 0))
            for i in range(12):
                t=pi*i/6
                tube('hemp', [(u*w*.406, .083*s*cos(t), h*.54+.083*s*sin(t)), (u*w*.5, .5*d*cos(t), max(.026, .026+h*sin(t)))], .005, 4)

def winch(p, yaw):
    add('hand winch')
    with at(p, yaw):
        with batch('Windlass bed'):
            for u in SIG:
                x=u*.272
                box('pitch', (x, 0, .064), (.171, .825, .126), .005)
                box('old pine', (x, 0, .372), (.128, .138, .601), .007)
                for v in SIG:
                    beam('inkblue', (x, v*.32, .113), (x, v*.04, .625), .084, .074, .004)
                    box('rust', (x, v*.28, .114), (.156, .171, .037), .004)
                    nail((x, v*.266, .134), (0, 0, 0), True)
                box('iron', (x, 0, .664), (.148, .249, .16), .012)
                cyl('brass', (x, 0, .723), .092, .16, 24, (0, 90, 0))
                nail((x, -.126, .706), washer=True)
            box('iron', (0, 0, .383), (.594, .124, .103), .008)
            cyl('iron', (0, 0, .721), .047, .89, 20, (0, 90, 0))
            # Upright roller for the bight.
            for u in SIG:beam('ochre', (u*.236, .271, .101), (u*.236, .237, 1.139), .059, .082, .004)
            cyl('zinc', (0, .237, 1.08), .047, .642, 18, (0, 90, 0))
            for u in SIG:cyl('brass', (u*.28, .237, 1.08), .063, .016, 14, (0, 90, 0))
            tube('hemp', [(.092, -.08, .86), (.089, .163, 1.11), (.077, .224, 1.135), (.061, .26, 1.133), (.043, .293, 1.067), (.056, .322, .065), (.092, .376, .018), (.151, .411, .017), (.148, .47, -.054), (.168, .493, -.23), (.179, .518, -.358), (.176, .489, -.409), (.161, .428, -.389), (.151, .42, -.294)], .012, 8)
            ring('iron', (.152, .441, -.326), .031, .011, 15, 5, (0, 90, 0))
        with pivot('Windlass crank', (0, 0, .721)) as drum:
            with batch('Spool and ratchet'):
                cyl('alder', (0, 0, 0), .156, .403, 27, (0, 90, 0))
                for u in SIG:
                    cyl('inkblue', (u*.193, 0, 0), .252, .027, 32, (0, 90, 0))
                    ring('iron', (u*.193, 0, 0), .25, .014, 24, 6, (0, 90, 0))
                for j in range(18):
                    ring('sisal' if j%4 else 'hemp', (-.176+.02*j, 0, 0), .168+.005*sin(j), .011, 21, 5, (0, 90, 0))
                cyl('rust', (-.38, 0, 0), .161, .044, 30, (0, 90, 0))
                for j in range(23):
                    with at(ang=(360*j/23, 0, 0)):box('iron', (-.38, 0, .162), (.044, .023, .037))
                ring('oxblood', (.382, 0, 0), .344, .023, 36, 7, (0, 90, 0))
                for j in range(7):
                    with at(ang=(360*j/7, 0, 0)):
                        beam('iron', (.382, 0, .027), (.382, 0, .331), .022, .021, .003)
                beam('ochre', (.415, 0, 0), (.415, 0, .281), .038, .051, .004)
                cyl('pitch', (.489, 0, .287), .031, .148, 12, (0, 90, 0))
                cyl('brass', (.568, 0, .287), .034, .016, 10, (0, 90, 0))
            for f in range(0, 128, 4):
                drum.rotation_euler.x=-.62+.066*sin(f*.174)+.137*gust(f, 3)
                drum.keyframe_insert('rotation_euler', index=0, frame=f)
            drum.animation_data.action.name=P+'Taking the strain'

def floor_gear():
    y0=base.ROW_RECT[2]
    for x, y, yaw, k in [(-1.495, y0+.243, 15, 'tar'), (-1.272, y0+.242, -9, 'tar'), (-.556, y0+.248, 21, 'moss'), (-.296, y0+.243, 3, 'moss'), (.626, 13.679, -16, 'inkblue'), (-1.471, 14.357, -11, 'ochre'), (-1.187, 14.224, 16, 'ochre')]:
        boot((x, y, FLOOR), yaw, k)
    for x, y, k in [(-.908, 2.566, 'zinc'), (.404, 4.209, 'moss'), (.053, 6.874, 'bone'), (-.608, 7.917, 'oxblood'), (-1.427, 13.903, 'inkblue'), (-.365, 17.261, 'zinc')]:
        bucket((x, y, FLOOR), k, R.randint(-30, 34))
    for x, y, r, yaw, k in [(.152, 2.595, .171, 5, 'blue'), (-.071, 11.108, .134, 188, 'moss'), (-1.306, 8.072, .187, 26, 'tar'), (-.481, 14.152, .239, 150, 'ochre')]:
        hose((x, y, FLOOR), r, yaw, k)
    horse((.403, 7.587, FLOOR), 84, 1.146, .663, 'oilskin')
    horse((-.01, 11.602, FLOOR), -7, 1.328, .748, 'blue workshirt')
    horse((-1.023, 19.063, FLOOR), 18, 1.107, .733)
    windlass_stand((.124, 19.018, FLOOR), -66)
    basket((.612, 2.576, FLOOR), 13, .352, .29, .245)
    basket((.12, 8.347, FLOOR), -4, .433, .306, .304)
    basket((.283, 17.625, FLOOR), -16, .486, .377, .368)
    basket((-.943, 17.145, FLOOR), -4, .427, .284, .268)
    for s in [1, 2, 4, 6, 7, 9, 10, 11, 12, 14]:
        i, x, y, n, a=STACKS[s]
        u=base.ROW_CENTRES[i][1]+y
        basket((*capstacks[s][:2], capstacks[s][2]+(.018 if s!=11 else 0)), capstacks[s][3]+R.uniform(-9, 11), R.uniform(.432, .51), .334, R.uniform(.225, .316))
    for s in [0, 3, 13]:
        i, x, y, n, a=STACKS[s]
        creel((*capstacks[s][:2], capstacks[s][2]+.018), capstacks[s][3]+R.uniform(-8, 9))

# Cutting, weighing, price tickets and wrapping
# ----------------------------------------------------------------------

def knife(p, yaw, length, style):
    add('knives')
    with at(p, yaw):
        k=['tar', 'pitch', 'old pine', 'bone'][style%4]
        box(k, (-.052, 0, .008), (.123, .025, .017), .005)
        box('aluminium', (.004, 0, .008), (.013, .028, .015), .003)
        for x in [-.094, -.054, -.016]:cyl('brass', (x, 0, .017), .003, .002, 8)
        profile=[(0, .012), (length*.68, .013), (length, .006), (length*.938, -.008), (length*.74, -.021), (.012, -.024), (.005, -.012)]
        if style%3==0:profile=[(0, .012), (length, .026), (length, -.048), (.007, -.053)]
        sew('nickel', [[(x, y, z) for x, y in profile[::-1]] for z in [.006, .009]], True, False)
        tube('glint', [(x, y, .0091) for x, y in profile[-4:-1]], .00084, 4)
        if style%3==0:cyl('iron', (length*.892, .009, .009), .006, .002, 9)

def streak(k, p, L, ang):
    add('blood and salt streaks')
    with at(p, ang):
        pts=[]
        for i in range(8):
            w=R.uniform(.004, .022)*(1-i/9)
            x=R.uniform(-.004, .004)
            for u in SIG:pts.append((x+u*w, i*L/7, .00081+R.uniform(0, .00025)))
        part(k, pts, [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(7)])
        for j in range(9):
            blob(k, (R.uniform(-.045, .045), R.uniform(.0, L), .001), (R.uniform(.001, .004), R.uniform(.002, .011), .0007), 5, 3)

def board(p, yaw, w, d, n):
    add('chopping blocks')
    with batch('Gutting block', p, yaw):
        for i in range(6):
            box(R.choice(['old pine', 'salt oak', 'alder']), (w*(i-2.5)/6, 0, .039), (w/6+.0003, d, .077), .001)
        for u in SIG:
            box('iron', (0, u*d*.5, .028), (w, .006, .029), .002)
            for s in SIG:nail((s*w*.42, u*(d/2+.004), .029), (-90*u, 0, 0))
        with at((0, 0, .077)):
            for j in range(28):
                beam(R.choice(['pitch', 'salt oak', 'fresh']), (R.uniform(-.132, .114), R.uniform(-d*.396, 0), .001), (R.uniform(-.108, .176), R.uniform(0, d*.38), .001), R.uniform(.0006, .0013), .0012)
            for j in range(4):
                streak(R.choice(['wash', 'wash', 'chalk']), (R.uniform(-w*.31, w*.31), -.102, 0), R.uniform(.071, d*.631), R.uniform(-17, 14))
            for j in range(n):
                knife((-.042, (j-(n-1)/2)*d*.371, 0), R.uniform(-11, 11)+(180 if j%2 else 0), R.uniform(.138, .212), R.randint(0, 7))

def price(p, word, yaw):
    add('price cards')
    i=tally['price cards']
    with batch('Price '+word, p, yaw):
        h=R.uniform(.174, .267)
        with at(ang=(R.uniform(-9, -2), R.uniform(-11, 10), 0)):
            cyl('alder', (0, 0, h*.5), .0046, h, 7)
            with at((0, -.013, h)):
                w, h=.114, .055
                k=R.choice(['flax', 'buff', 'bone', 'slate'])
                ink='chalk' if k=='slate' else 'inkblue'
                box(k, (-.012, 0, 0), (.204, .004, .11), .0016)
                bend=R.choice([-25, -18, 27]) if i<=N_BUCKLED else 0
                if bend:add('buckled price cards')
                with at((.089, 0, 0), bend):
                    box(k, (.014, 0, 0), (.029, .004, .11), .001)
                    box('wash', (.013, -.002, .003), (.027, .001, .003))
                box('wash', (-.012, -.002, .003), (.20, .001, .003))
                label(word.split()[0], ink, (-.013, -.0028, .024), .032, 0, .169)
                label(word.split()[1], ink, (-.014, -.003, -.025), .059, 0, .214)
                cyl('rust', (-.004, -.002, .046), .003, .006, 8, (90, 0, 0))

def glove(p, yaw, k):
    add('lost gloves')
    with batch('Marigold', p, yaw):
        blob(k, (0, 0, .018), (.057, .069, .021), 12, 6)
        sew(k, [[(c*r, y, .016+s*h) for c, s in circles(13)] for r, h, y in [(.046, .015, -.012), (.041, .008, .054), (.051, .011, .091), (.066, .019, .156), (.061, .017, .166), (.061, .012, .162)]])
        for i in range(4):
            x=(i-1.45)*.024
            q=[(x, -.044, .014), (x*1.25, -.083, .016), (x*1.318+.005, -.112+.012*abs(i-1), .013), (x*1.48+.011, -.126+.015*abs(i-1), .008)]
            tube(k, q, [.014, .011, .009, .0035], 8)
        tube(k, [(.036, .025, .021), (.064, -.018, .016), (.078, -.032, .02), (.087, -.067, .013)], [.023, .017, .013, .009], 8)
        tube('bone', [(.066*c, .153, .016+.019*s) for c, s in circles(12)], .0026, 5, closed=True)

def newsprint(p, yaw, i):
    add('sheets of newsprint')
    with at(p, yaw):
        paper=R.choice(['flax', 'teacloth', 'buff'])
        box(paper, (0, 0, 0), (.403, .317, .0011))
        if i in [3, 11, 15, 18]:
            ink='ink'
            for j in range(5):
                for m in range(20):
                    box('slate', ((j-2)*.074, (m-11)*.012, .00085), (R.uniform(.043, .067), .0023, .0004))
            label('THE QUAY', ink, (0, .132, .001), .056, (0, 0, 0))
            box('ink', (.061, .012, .001), (.112, .071, .0005))

def reel(p, yaw, k, length, r=.053):
    add('wrapping rolls')
    with at(p, yaw):
        with at((0, 0, r), (0, 90, 0)):
            turn(k, (0, 0, 0), [(.021, -length/2), (.046, -length/2), (r, -length/2+.002), (r, length/2), (.021, length/2), (.021, -length/2)], 18)
            for u in SIG:
                ring('buff', (0, 0, u*length/2), .023, .003, 15, 4)
            cyl('ink', (0, 0, 0), .021, .102, 15)
            ring('hemp', (0, 0, -.04), r+.001, .002, 15, 4)
        box('buff', (0, .037, .001), (length, .098, .0015))

def string(p, k):
    add('string bundles')
    with at(p):
        h=R.uniform(.066, .105)
        turn(k, (0, 0, 0), [(.018, .0), (.038, .0), (.043, .023), (.043, h-.019), (.037, h), (.014, h), (.014, 0)], 12)
        for j in range(5):
            ring('sisal' if j%3 else 'hemp', (0, 0, .018+j*(h-.031)/4), .043, .0028, 13, 4, (R.uniform(-7, 8), 0, 0))
        tube(k, [(.017, -.038, h*.4), (.055, -.019, .017), (.063, .023, .006), (.078, .046, .005)], .0021, 4)

def wrapping():
    with batch('Wrapping counter'):
        for i in range(N_NEWS):
            newsprint((.025+R.uniform(-.029, .033), -.273+R.uniform(-.032, .033), .002+i*.0016), R.uniform(-16, 16), i)
        glove((.054, -.213, .047), -47, 'oilskin')
        for i in range(N_PAPER):
            length=.413+R.uniform(-.044, .062)
            reel((-.029, .073+.11*(i%4)+.045*(i//4), .097*(i//4)), R.uniform(-3, 4), R.choice(['flax', 'teacloth', 'buff']), length)
        for i in range(N_STRING):
            string((.318+i%4*.127+R.uniform(-.015, .012), .103+.123*(i//4)+R.uniform(-.012, .012), 0), R.choice(['sisal', 'hemp', 'jade', 'flax']))

def incidentals(i):
    if i==0:
        board((-.799, .245, 0), -4, .491, .286, 2)
        price((.535, .145, .013), 'HERRING 12p', 11)
        price((-.204, -.142, .03), 'COD 29p', 4)
        glove((-.35, -.415, .123), 55, 'jade')
    elif i==1:
        price((-.652, -.076, .043), 'COD 32p', -11)
        price((-.605, .371, .052), 'LOBSTER 75p', 19)
    elif i==2:
        board((.821, -.274, 0), 4, .506, .264, 2)
        price((-.821, -.056, .036), 'LOBSTER 68p', -59)
        price((.253, -.175, .057), 'CLAWS 35p', -74)
        price((-.81, .376, .044), 'SILD 9p', -22)
    elif i==3:
        board((.658, -.229, 0), -6, .568, .458, 2)
        wrapping()
        price((-.681, -.097, .049), 'HERRING 11p', 15)
    elif i==4:
        price((.693, -.109, .024), 'COD 29p', 7)
        price((.052, -.109, .046), 'ROE 14p', -6)
        board((.779, .205, .009), 0, .459, .277, 2)
        board((.077, .196, .009), -8, .461, .255, 1)
        glove((.031, .221, .119), 27, 'ochre')

def windlass_stand(p, yaw):
    with at(p, yaw):
        with batch('Windlass plinth'):
            for u in SIG:
                x=.272*u
                box('pitch', (x, 0, .051), (.163, .862, .105), .006)
                box('old pine', (x, 0, .398), (.171, .832, .087), .004)
                for s in SIG:
                    y=s*.284
                    box('end post', (x, y, .232), (.123, .138, .336), .004)
                    box('zinc', (x, y, .115), (.132, .145, .049), .002)
                    cyl('iron', (x, y, .421), .017, .061, 9)
                    for z in [.113, .395]:
                        nail((x+u*(.068 if z<.3 else .085), y, z), (0, 90*u, 0), True)
                beam('old pine', (x, -.195, .083), (x, .188, .38), .081, .072, .002)
            for i in range(4):
                box('pitch' if i%2 else 'drift', (0, .208*(i-1.5), .352), (.49, .204, .037), .003)
            box('iron', (0, .411, .334), (.572, .051, .124), .006)
        winch((0, 0, .439), 0)

# Details in the two windows between the dressing table, apron and scale pan.

# B6 details and high lot
# ----------------------------------------------------------------------

def touch_materials():
    skin('end post', (.198, .114, .066), .39, .02, .067, 6, (11, 4, .63), .0014)
    skin('plum', (.211, .038, .036), .278, .218, .23, 23, None, .00043)
    skin('coal', (.036, .042, .051), .44, .56, .07, 37, None, .00071)
    skin('rubbed brass', (.381, .219, .075), .28, .79, .13, 32, None, .00038)
    skin('white paint', (.526, .492, .361), .493, .02, .081, 38, (1, 2, 3), .00041)
    skin('oaken split', (.086, .043, .019), .49, .01, .064, 48, (.83, 2.4, 3), .00078)
    skin('bilge', (.068, .079, .063), .214, .072, .22, 37, None, .00037)

def flask(p, yaw):
    add('vacuum flasks')
    with batch('Vacuum flask', p, yaw):
        turn('plum', (0, 0, 0), [(.046, 0), (.054, .006), (.055, .021), (.055, .258), (.051, .266), (.043, .267), (.042, .276)], 26, cap=True)
        for h in [.019, .249]:
            turn('aluminium', (0, 0, h), [(.054, -.012), (.056, -.008), (.056, .006), (.054, .009)], 26)
            for z in [-.007, .004]:ring('iron', (0, 0, h+z), .056, .0016, 23, 4)
        for z in [.064, .086, .139, .161, .214, .227]:
            cyl('inkblue' if z<.2 else 'oxblood', (0, 0, z), .0554, .014, 26)
            for s in SIG:
                cyl('chalk' if z<.21 else 'ochre', (0, 0, z+s*.008), .0559, .0018, 26)
        for i in range(14):
            with at(ang=i*360/14):
                box('jade' if i%2 else 'ochre', (0, -.0556, .132), (.004, .001, .21))
        turn('aluminium', (0, 0, .273), [(.042, -.003), (.045, .002), (.046, .064), (.044, .07), (.038, .071), (.037, .068), (.001, .068)], 26)
        ring('nickel', (0, 0, .282), .044, .0024, 26, 5)
        tube('iron', [(.045, 0, .282), (.065, 0, .286), (.074, 0, .297), (.073, 0, .324), (.064, 0, .331), (.044, 0, .334)], .0044, 6)
        cyl('ink', (0, 0, .269), .043, .005, 21)
        for j in range(10):
            with at(ang=R.uniform(0, 360)):
                box('zinc', (0, -.055, R.uniform(.041, .23)), (.003, .001, .012))

def weights():
    with batch('Counterweights'):
        for i, (x, y, r, h) in enumerate([(-1.077, -.416, .043, .083), (-.983, -.461, .032, .059), (-1.081, -.327, .031, .045), (-.913, -.455, .025, .042), (-.529, -.423, .021, .04)]):
            add('balance weights')
            with at((x, y, 0), R.uniform(-33, 43)):
                k='coal' if i<3 else 'rubbed brass'
                turn(k, (0, 0, 0), [(r*.921, -.001), (r, .003), (r, h*.113), (r*.907, h*.53), (r*.781, h*.66), (r*.392, h*.7), (r*.376, h*.821), (r*.667, h*.859), (r*.707, h*.951), (r*.62, h)], 17, cap=True)
                ring('brass', (0, 0, h*.124), r*.98, .0018, 15, 5)
                cyl('zinc' if i==0 else 'brass', (0, 0, h), r*.478, .0013, 12)
                label(('1', '8', '4', '2', '1')[i], 'ink', (0, 0, h+.0009), r*.971, (0, 0, 0))
        for x, y in [(-.704, -.456), (-.733, -.475), (-.742, -.448), (-.603, -.487), (-.573, -.477)]:
            add('coins')
            r=R.uniform(.011, .016)
            cyl(R.choice(['rust', 'zinc', 'brass']), (x, y, .0014), r, .0027, 13)
            cyl('rubbed brass', (x, y, .0025), r*.721, .0007, 11)

def board_scars():
    with batch('Patched front'):
        # At the front edge, the timber has been scarred through old coats of green.
        for x in [-1.08, -.924, -.51, .183, .772, 1.052]:
            for j in range(R.randint(10, 23)):
                with at((x+R.uniform(-.068, .067), -.5078, R.choice([-.057, -.163, -.074])+R.uniform(-.009, .012))):
                    w=R.uniform(.004, .046); h=R.uniform(.001, .007)
                    part(R.choice(['pitch', 'old pine', 'fresh', 'oaken split', 'white paint', 'alder']),
                         [(-w, 0, 0), (-.15*w, -.001, -h), (0, -.0014, -.31*h), (w, 0, h*.366), (.333*w, -.001, h*.9)], [(0, 1, 2, 3, 4)])
        for j in range(97):
            x=R.uniform(-1.119, 1.119)
            z=R.uniform(-.037, -.0021)
            w=R.uniform(.007, .068)
            y=-.5204-R.uniform(.00015, .00087)
            part(R.choice(['salt oak', 'alder', 'oaken split', 'fresh', 'pitch']),
                [(x-w*.5, y, z), (x+w*.25, y, z-.003), (x+w*.5, y, z), (x-.004, y, z+.0013)], [(0, 1, 2, 3)])
        for u in SIG:
            with at((u*1.078, -.522, -.078)):
                box('zinc', (0, 0, 0), (.112, .011, .147), .0034)
                box('iron', (u*.056, .099, .0), (.014, .192, .148), .0024)
                for j in SIG:
                    nail((0, -.009, j*.044), washer=True)
                    for f in range(4):
                        x=R.uniform(-.015, .015)
                        tube('rust', [(x, -.0061, j*.044), (x+.002, -.00625, j*.044-R.uniform(.011, .03))], [.0026, .0009], 4)
        box('old pine', (-.661, -.521, -.103), (.441, .029, .106), .004)
        box('inkblue', (-.656, -.536, -.096), (.36, .003, .078), .002)
        label('B  6', 'white paint', (-.66, -.539, -.095), .077, 0, .071)
        for x in [-.851, -.472]:nail((x, -.535, -.091))
        for x in [.297, .935]:
            # Bent restraint straps and low cup hooks below the ledge.
            box('iron', (x, -.511, -.105), (.032, .009, .109), .002)
            nail((x, -.516, -.067), washer=True)
            tube('rust', [(x, -.518, -.136), (x, -.526, -.184), (x, -.54, -.19), (x, -.567, -.182), (x, -.572, -.161)], .0056, 8)
        for j in range(27):
            x=R.uniform(.271, 1.081)
            blob('brine', (x, -.514, -.044), (.009, .005, R.uniform(.004, .014)), 7, 3)
        for i in range(11):
            x=R.uniform(.283, 1.074)
            L=R.uniform(.014, .064)
            tube('brine', [(x, -.508, -.048), (x, -.509, -.048-L*.5), (x+.004, -.508, -.048-L)], [.0029, .0022, .0012], 5)

def tray_marks():
    with batch('Catch tally', (.693, -.253, .0), 5):
        # A worn paper mark still adhering to the chipped enamel, partially peeled at the end.
        with at((-.126, -.213, .043), (-7, 3, 0)):
            box('buff', (0, -.001, 0), (.12, .0024, .026), .001)
            label('P  173', 'ink', (0, -.0024, 0), .021, 0, .182)
            box('oxblood', (-.05, -.0028, 0), (.004, .0005, .022))
        for j in range(47):
            x=R.uniform(-.333, .331)
            z=R.uniform(.021, .079)
            y=-.202-.155*(z-.015)
            blob(R.choice(['brine', 'brine', 'spindrift']), (x, y, z), (.0024, .0034, .0044), 6, 3)
        for j in range(16):
            x=R.uniform(-.344, .321)
            tube('rust', [(x, -.216, .081), (x+.004, -.214, .072), (x+.005, -.212, R.uniform(.044, .071))], [.003, .0014, .00036], 4)
        for j in range(26):
            x=R.choice([-.201, .147, .286])+R.uniform(-.057, .061)
            y=R.uniform(-.224, -.257)
            blob(R.choice(['brine', 'slush', 'spindrift']), (x, y, .002), (R.uniform(.002, .015), R.uniform(.003, .009), R.uniform(.002, .012)), 7, 3, R.uniform(-40, 40))
        for i in range(4):
            with at((.328, .12-i*.051, .082)):
                tube('wrack', [(0, 0, .016), (.035, -.021, .015), (.053, -.026, .007), (.059, -.033, -.018)], .0027, 5)

def scale_story():
    R.seed(SEED+2121)
    flask((-1.078, .04, 0), -145)
    weights()
    board_scars()
    tray_marks()
    hand_cloth()
    scale_paper()

def stacked_catch():
    R.seed(SEED+3466)
    x, y, z, a=capstacks[5]
    with batch('Boxed cod', (x, y, z), a):
        box('slush', (0, 0, -.061), (.573, .399, .09), .009)
        for j in range(6):
            fish((R.uniform(-.024, .018), (j-2.5)*.052, .017+R.uniform(-.012, .015)), .488+R.uniform(-.022, .029), R.choice([0, 180])+R.uniform(-8, 7), True, R.uniform(-10, 21))
        wrack((.053, -.187, .021), 8, 3)
        with at((0, 0, -.077)):
            bed(.562, .393, True, 183)
        for t in SIG:
            with at((t*.262, -.223, -.125)):
                box('inkblue', (0, 0, 0), (.051, .004, .233), .0015)
                for j in [-.079, .0, .079]:nail((0, -.003, j))
        label('N 46', 'white paint', (.096, -.223, -.119), .074, 0, .047)
    for s in [1, 3, 4, 7, 10]:
        x, y, z, a=capstacks[s]
        with batch('Chalked order', (x, y, z), a):
            for j in range(5):
                x=.042+j*.025
                tube('white paint', [(x, -.223, -.075), (x+.019, -.224, -.034)], .00251, 4)
            tube('white paint', [(.026, -.224, -.076), (.195, -.224, -.037)], .0021, 4)
            for j in range(3):
                x=R.uniform(-.245, .245)
                box('oxblood', (x, -.223, -.128), (.043, .006, .059))
    # Salt in two of the shallow wooden boxes. Streaked shovel marks in the surface.
    for i, p, a in [(0, (-.154, .21, .249), -.8), (2, (.796, .151, .249), 8)]:
        dx, dy, theta, w, d, h, n=STATIONS[i]; x, y=base.ROW_CENTRES[i]
        with at((x+dx, y+dy, FLOOR+h), theta), batch('Hand salt', p, a):
            add('salt boxes')
            box('salt', (0, 0, -.092), (.573, .39, .133), .006)
            for j in range(42):
                px=R.uniform(-.241, .243); py=R.uniform(-.142, .147)
                blob('salt', (px, py, -.027), (.044, .035, .044-.113*abs(px)), 7, 3)
            turn('aluminium', (.046, .029, .014), [(.057, .003), (.074, .035), (.075, .072), (.069, .067), (.044, .013)], 15, (39, 21, 0), True)
            tube('aluminium', [(.105, .016, .032), (.172, .051, .083), (.254, .088, .121)], .011, 7)

def claw(p, yaw):
    """Chipped loose claw, broken knuckle and two tapered nippers."""
    add('lobsters and claws')
    with at(p, yaw):
        c=R.choice(['carapace', 'claw', 'claw', 'plum'])
        blob(c, (.0, .0, .004), (.05, .028, .022), 8, 4)
        blob('gill', (-.043, .007, .0), (.021, .017, .017), 7, 3)
        cyl('jaw', (-.057, .007, .0), .013, .007, 7, (0, 90, 0))
        for u in SIG:
            tube(c, [(.024, .009*u, .003), (.048, u*.017, .008), (.078, u*.014, .002), (.089, u*.006, .006)], [.014, .012, .007, .002], 6)
        for j in range(3):
            blob('bone', (.058+j*.007, -.008, .003), (.0024, .0034, .0024), 5, 3)
        ring('hemp', (.047, 0, .006), .026, .002, 9, 4, (0, 90, 0))

def basket_lot(w, d, h, n):
    state=R.getstate()
    R.seed(SEED+878+tally['wire baskets'])
    # Slush in a waxed sailcloth insert keeps ice and fragments off the floor.
    sew('buff', [rectloop(w*.748, d*.729, .041, .017), rectloop(w*.924, d*.894, .049, h-.034)], True, False)
    box('slush', (0, 0, h-.03), (w*.874, d*.869, .037), .014)
    for j in range(n):
        x=(j%3-1)*w*.267+R.uniform(-.009, .009)
        y=(j//3-1)*d*.289+R.uniform(-.014, .014)
        claw((x, y, h+R.uniform(-.003, .011)), R.choice([180, 0])+R.uniform(-61, 63))
    wrack((.046, .121, h+.023), -121, 2)
    R.setstate(state)

# Station layout and build
# ----------------------------------------------------------------------

def station(i, w, d, h):
    if i==0:
        scales((-.804, -.198, 0), 36)
        tray((-.144, -.267, 0), -3, .685, .426, 'cod', 0)
        tray((.693, -.253, 0), 5, .751, .434, 'herring', 0)
        tray((.677, .231, 0), -1, .713, .359, 'herring', 1)
        crate((-.154, .21, 0), -.8)
        state=R.getstate(); scale_story(); R.setstate(state)
    elif i==1:
        sail()
        tray((-.692, -.27, 0), -7, .656, .419, 'cod', 1)
        tray((-.694, .197, 0), 2, .632, .356, 'lobster', 1)
    elif i==2:
        tray((-.749, -.207, 0), 2, .758, .473, 'lobster', 0)
        tray((.087, -.244, 0), -2, .714, .443, 'lobster', 2)
        tray((-.739, .223, 0), -2, .661, .316, 'herring', 2)
        tray((.043, .236, 0), -5, .597, .408)
        crate((.796, .151, 0), 8)
    elif i==3:
        tray((-.671, -.242, 0), 11, .62, .421, 'herring', 3)
        tray((-.668, .228, 0), -4, .578, .32)
        tray((-.668, .228, .084), -4, .548, .302)
    elif i==4:
        tray((.76, -.263, 0), -4, .572, .386, 'cod', 2)
        tray((.074, -.277, 0), 4, .643, .393, 'cod', 3)
        tray((.764, .218, 0), 2, .596, .394)
        tray((.074, .196, 0), -8, .602, .331)
        scales((-.693, -.216, 0), 14, True)
        crate((-.638, .268, 0), 1)

# Exposure through the two gaps either side of the dresser.
# Work in the local system of each existing piece. Keep the station RNG intact.
def sliver(k,x,z,length,height,rg,depth=.0):
    """A skip in the paint, or an old streak, on a vertical surface facing south."""
    a=rg.uniform(-.14,.14)*height
    part(k, [(x+u*length,depth,z+v*height+u*a) for u,v in
             [(-.61,-.21),(-.27,-.52),(.21,-.38),(.51,-.4),(.38,.12),
             (.6,.28),(-.01,.31),(-.42,.53),(-.34,.07)]],
         [(0,1,2,3,4,5,6,7,8)])

def rivet(k,x,z,r=.009,depth=0):
    cyl(k,(x,depth-.001,z),r,.004,8,(90,0,0))
    cyl('iron',(x,depth-.004,z),r*.524,.005,6,(90,0,0))

def lash(k,pts,r=.007):
    tube(k,pts,r,6)
    for p,q in zip(pts[1:-1],pts[2:]):
        d=V(q)-V(p)
        if d.length<.024: continue
        across=d.orthogonal().normalized()
        u=d.cross(across).normalized()
        for j in range(1,int(d.length/.019)):
            a=V(p)+d.normalized()*(.019*j)
            tube('sisal',[a+r*(.877*(sin(t)*across+cos(t)*u)+t*.46*d.normalized()) for t in (-1.6,-.6,.35,1.43)],.0018,3)

def shore_boxes(i):
    """High stack facing the aisle. Shippers' bands, a repair and rope bails."""
    rg=Random(2437+i)
    add('reconditioned boxes')
    if i%2==0:
        k={14:'old paint',16:'white paint',18:'oxblood',20:'blue'}[i]
        with at((0,-.2208,0)):
            # '46' has its own hoops on the outer boards.
            if i!=20:
                for u in SIG:
                    x=u*(.225 if i!=16 else .265)
                    for z in (.061,.136,.211):
                        t=rg.uniform(.028,.045)
                        box(k,(x,0,z),(t,.002,.065))
                        for j in range(6):
                            sliver(rg.choice(['salt oak','pitch','old pine']), x+rg.uniform(-.023,.023),
                                   z+rg.uniform(-.027,.027),rg.uniform(.006,.032),rg.uniform(.004,.009),rg,-.0015)
                    for z in (.052,.21):rivet('rust',x,z,.011,-.002)
            if i in (16,18):
                # Tally cards driven into the wood with a brad, one torn corner.
                a=.082 if i==16 else -.079
                with at((a,-.004,.166),(2,6 if i==16 else -10,0)):
                    box('buff' if i==18 else 'flax',(0,0,0),(.18,.003,.092),.001)
                    label('C  6' if i==16 else 'ICE', 'ink', (0,-.002,.002),.068,0,.115)
                    for z in (-.034,.032):
                        box('red selvedge',(0,-.002,z),(.173,.0015,.003))
                    rivet('nickel',.067,.023,.007,-.002)
                add('shipment stubs')
            for j in range(15):
                x=rg.uniform(-.29,.29)
                z=rg.choice([.036,.087,.155,.183,.237])+rg.uniform(-.004,.004)
                sliver(rg.choice(['alder','fresh','white paint','oaken split']),x,z,rg.uniform(.023,.094),.006,rg,-.0006)
    else:
        with at((-.313,0,0),-90):
            # End-on boxes have bleached hemp threaded back through the grip.
            for u in SIG:
                x=u*.144
                rivet('rust',x,.087,.018)
                rivet('zinc',x,.032,.009)
                for j in range(4):
                    sliver('rust', x+rg.uniform(-.015,.015), .065,rg.uniform(.004,.011),rg.uniform(.016,.064),rg,-.002)
            if i!=17:
                lash('hemp',[(-.064,.018,.161),(-.082,-.019,.143),(-.086,-.026,.096),
                    (-.042,-.027,.064),(.045,-.029,.062),(.097,-.035,.103),(.084,-.028,.141),(.076,.016,.159)],.012)
                for j in range(6):
                    cyl('tar' if j in (0,5) else 'sisal', (-.03+.009*j,-.028,.063),.015,.0088,9,(0,90,0))
                add('hemp bails')
            else:
                with at((0,-.002,.067),(0,-3,0)):
                    label('M 18', 'chalk', (0,0,0),.08,0,.04)
                beam('zinc',(.064,-.006,.194),(.145,-.005,.12),.024,.006,.002)
                rivet('iron',.074,.186,.006,-.01)
                rivet('iron',.137,.131,.006,-.01)
            for j in range(9):
                sliver(rg.choice(['fresh','oaken split','chalk']),rg.uniform(-.17,.17),rg.uniform(.195,.243),rg.uniform(.016,.058),.006,rg,-.002)

def weighhouse(w,h):
    rg=Random(7314)
    with batch('Register and pegs',(-w*.5,0,h)):
        # The stall register is a chipped enamel plate, screwed over a cracked batten.
        with at((.135,-.046,-.015),(0,-2,0)):
            box('iron',(0,0,0),(.204,.011,.086),.006)
            box('white paint',(0,-.006,0),(.195,.004,.079),.002)
            box('moss',(0,-.008,0),(.184,.003,.071),.001)
            label('B  6','chalk',(0,-.010,0),.071,0,.017)
            for u in SIG:
                rivet('nickel',.081*u,0,.007,-.01)
                for j in range(8):
                    sliver(rg.choice(['rust','iron','fresh']),rg.uniform(-.088,.088),
                           u*rg.uniform(.031,.039),rg.uniform(.002,.022),rg.uniform(.003,.013),rg,-.01)
        for j in range(22):
            sliver(rg.choice(['pitch','fresh','iron']),rg.uniform(.25,.594),rg.choice([-.033,-.001]),rg.uniform(.021,.051),.005,rg,-.0415)
        rivet('zinc',0,-.012,.013,-.041)
        tube('zinc',[(0,-.014,-.126),(-.018,-.095,-.12),(-.01,-.106,-.098)],.006)
        for j in range(4):
            ring('sisal' if j!=2 else 'blue workshirt',(0,0,-.096-.008*j),.035,.0043,9,4,(6,11,0))
        for j in range(7):
            t=j/7
            tube('sisal',[(.02,-.028,-.124),(.046+.004*sin(j),-.051,-.153),(.068-.037*t,-.061,-.189+t*t*.016)],.0012,3)
    with at((-w*.5,0,h)):
        # Spare spring pegs gripping the line, their steel coils oxidised.
        for j,x in enumerate([.195,.457,.713]):
            s=x/w; v=sin(pi*s)
            with pivot('Spare peg',(x,-.031-.023*v,-.042-.082*v)) as ob, batch('Pinch',ang=(-11+j*3,(-12,5,17)[j],-8+15*j)):
                lift_ticket(ob,w,s)
                for side in SIG:
                    box('fresh' if j else 'ochre',(0,.009*side,.019),(.018,.01,.076),.002,(-side*8,0,0))
                cyl('zinc',(0,0,.014),.007,.025,9,(0,90,0))
                ring('iron',(0,0,.014),.01,.002,9,4,(0,90,0))
                add('spare pegs')
    # Packing twine and an old red netting needle slung on the hook.
    with pivot('Packing twine',(-w*.5-.018,-.081,h-.116), -14) as ob:
        with batch('Hank and shuttle'):
            for i in range(6):
                with at(((i-3)*.005, .004*cos(i*2.7),0),(i*.91,-4.7+i*2.51,2)):
                    a=.111+rg.uniform(-.014,.018)
                    tube(('sisal','hemp','sisal','flax','hemp','sisal')[i],[
                        ((.045-.019*s)*c, .011*sin(4*c+i)*s, a*(s-1)+.004*c) for c,s in circles(21)],
                        rg.uniform(.0034,.0057),5,closed=True)
            for j in range(4):
                tube('red selvedge' if j!=2 else 'buff',[(.047*c,.024*s,-.039-.006*j+.005*c) for c,s in circles(10)],.004,4,closed=True)
            tube('hemp',[(.023,-.017,-.041),(.055,-.009,-.097),(.054,0,-.155),(.039,-.016,-.242),(.046,-.024,-.254)],.003,5)
            with at((.012,-.016,-.083),(2,-11,7)):
                for u in SIG:
                    beam('oxblood',(.014*u,0,-.085),(.014*u,0,.047),.008,.006,.0015)
                    beam('oxblood',(.014*u,0,.047),(0,0,.079),.008,.006,.0015)
                box('oxblood',(0,0,-.009),(.023,.006,.103),.002)
                box('ochre',(0,0,-.038),(.026,.008,.026),.002)
                for j in range(6):
                    box('flax',(0,-.005,-.047+.004*j),(.027,.001,.002),0,(0,4,0))
        animate(ob,'cloth',.89)
        add('packing hanks')
    # Clerk's pencil hangs from a staple on the inner face.
    with batch('Stapled eye',(.414-w*.5,-.043,h-.015)):
        ring('iron',(0,0,0),.012,.003,10,4,(0,90,0))
    with pivot('Scorer',(.414-w*.5,-.054,h-.021), 8) as ob:
        with batch('String and pencil'):
            tube('flax',[(0,0,0),(.005,-.008,-.037),(-.008,-.011,-.103),(-.011,-.025,-.142)],.0021,4)
            with at((-.011,-.025,-.142),(2,5,0)):
                cyl('ochre',(0,0,-.063),.0078,.152,6)
                cyl('fresh',(0,0,-.149),.0014,.021,6,0,.0077)
                cyl('ink',(0,0,-.161),.0012,.005,6)
                cyl('plum',(0,0,.012),.008,.017,7)
                cyl('brass',(0,0,.004),.009,.006,8)
                ring('sisal',(0,0,-.001),.009,.0024,8,4)
        animate(ob,'hook',.828)
        add('clerk pencils')

def pot_floats():
    """A cork line slipped between the split hoops of the near pot."""
    with at((.082,-.191,.23),(15,5,0)):
        pts=[(-.304,.092,-.039),(-.174,-.018,.071),(-.084,-.041,.071),
             (.042,-.053,.042),(.109,-.051,.026),(.238,.052,.011)]
        lash('hemp',pts,.006)
        for i,(p,q) in enumerate(zip(pts[1:4],pts[2:5])):
            axis=V(q)-V(p); z=axis.length*.38
            with at((V(p)+V(q))*.5,axis.to_track_quat('Z','Y').to_matrix().to_4x4()):
                k=['oxblood','oilskin','bone'][i]
                turn(k,(0,0,0),[(.011,-z),(.028,-z*.826),(.031,0),(.026,z*.839),(.013,z)],10,cap=True)
                cyl('white paint' if i<2 else 'moss',(0,0,.001),.0314,.012,10)
                for u in SIG: ring('alder',(0,0,u*z*.85),.025,.0023,10,4)
                add('pot corks')

def supplies(w,h,n):
    """Clerk's narrow return shelf behind the receipts and two others farther in."""
    rg=Random(365+n)
    k={8:'moss',7:'blue',16:'plum'}[n]
    with batch('Returns shelf',(-w/2,.132,h-.528)):
        box('fresh' if n==7 else 'salt oak', (w/2,0,-.015), (w+.054,.215,.032), .003)
        box(k,(w/2,.1,.018),(w+.043,.018,.063),.001)
        box('drift' if n==7 else k,(w/2,-.107,-.01),(w+.06,.008,.044),.002)
        for i in range(24):
            sliver(rg.choice(['pitch','fresh','white paint']),rg.uniform(0,w),
                rg.choice([-.029,.006]),rg.uniform(.022,.067),rg.uniform(.002,.009),rg,-.112)
        for x in (0,w):
            beam('zinc',(x,-.106,-.183),(x,.069,-.029),.019,.011,.002)
            box('iron',(x,-.119,-.133),(.054,.056,.036),.002)
            rivet('zinc',x,-.014,.009,-.11)
        def book(x,z,yaw,width,k):
            with at((x,-.009,z),yaw):
                box('buff',(0,0,.019),(width-.006,.133,.03))
                for a in (.002,.035):
                    box(k,(0,0,a),(width,.145,.006),.001)
                box(k,(0,-.07,.019),(width,.009,.037),.002)
                for a in (-.41,.32,.4):box('rubbed brass',(width*a,-.075,.019),(.004,.001,.028))
                box('flax',(-.024,-.075,.018),(.059,.001,.019))
                box('pitch',(-.021,-.076,.019),(.036,.001,.004))
                add('tally ledgers')
        def tins(x,z,r,h,k,code):
            with at((x,0,z),rg.uniform(-16,21)):
                cyl(k,(0,0,h/2),r,h,14)
                for t in (.005,h-.016,h-.008):
                    cyl('zinc',(0,0,t),r+.003,.006,14)
                # Printed paper label and a rough crease in the tin
                cyl('flax' if k!='zinc' else 'buff',(0,0,h*.506),r+.0008,.044,14)
                cyl('plum',(0,0,h*.506-.016),r+.0015,.004,14)
                label(code,'ink',(0,-r-.0014,h*.51),.021,0,.11)
                for t in range(4):
                    sliver('rust',rg.uniform(-.018,.017),h-.024,.016,.005,rg,-r-.0007)
                add('provision tins')
        def dishes(x,num,tilt):
            for i in range(num):
                with at((x+i*.004,0,.024*i), (0,tilt*(i>0),rg.uniform(-24,24))):
                    c=['bone','inkblue','bone','jade','bone'][i]
                    turn(c,(0,0,0),[(.041,0),(.058,.005),(.074,.039),(.09,.063),(.084,.064),(.048,.009)],14,cap=True)
                    cyl('blue' if c=='bone' else 'white paint',(0,0,.061),.09,.006,14)
                    blob('rust',(.013,-.089,.06),(.012,.004,.005),6,3)
                    add('nested bowls');add('chipped enamel rims')
        def chalkpot(x):
            with at((x,-.027,0)):
                turn('plum',(0,0,0),[(.039,0),(.048,.008),(.051,.113),(.047,.113),(.042,.014)],13,cap=True)
                for z in (.012,.109):
                    ring('zinc',(0,0,z),.051,.003,12,4)
                for i in range(4):
                    t=rg.uniform(.01,.068)
                    cyl(['ochre','bone','blue','white paint'][i],((i-1.5)*.021,.005,.086+t*.5),.008,.13+t,7,(rg.uniform(-8,6),i*11-16,0))
                    add('marking sticks')
                add('chalk tins')
        def bobbin(x,k):
            with at((x,.0,.0)):
                turn('fresh',(0,0,0),[(.04,.001),(.042,.008),(.024,.009),(.023,.103),(.042,.104),(.041,.115),(.012,.115)],12,cap=True)
                cyl(k,(0,0,.057),.038,.089,14)
                for i in range(8):cyl('sisal' if i%3 else 'flax',(0,0,.014+.011*i),.039,.0035,11,(2,rg.uniform(-6,6),0))
                tube(k,[(0,-.039,.043),(.05,-.04,.019),(.036,-.105,.008),(.038,-.121,-.016),(.067,-.133,-.085)],.0034,4)
                add('packing spools')
        def scoop(x,tilt):
            with at((x,-.01,.007),tilt):
                turn('zinc',(0,0,0),[(.04,0),(.071,.049),(.074,.053),(.064,.047),(.042,.006)],13,cap=True)
                tube('nickel',[(.039,0,.009),(.068,0,.045),(.13,.0,.112)],.009,5)
                tube('alder',[(.119,0,.104),(.198,.0,.191)],.016,8)
                add('ice scoops')
        def lead(x):
            r=.043
            turn('coal',(x,-.036,0),[(r,0),(r,.015),(.037,.061),(.018,.064),(.018,.079),(.032,.083),(.031,.098)],11,cap=True)
            cyl('brass',(x,-.036,.019),r,.006,10)
            add('balance weights')
        if n==8:
            dishes(.091,4,7)
            tins(.266,0,.049,.121,'oxblood','2 lb')
            bobbin(.38,'jade')
            for j,a in enumerate([9,-6,-16,5]):book(.561-.005*j,.037*j,a,.217,['moss','plum','inkblue','pitch'][j])
            lead(.815)
            chalkpot(.929)
            # One docket missed the peg and has been left half on the shelf.
            with at((.327,-.081,.004),-14):
                box('rose',(0,0,0),(.063,.11,.001))
                with at((0,-.055,0), (71,0,0)):
                    box('rose',(0,-.036,0),(.063,.073,.001))
                    label('71','ink',(0,-.027,.001),.034,(0,0,0),.08)
                    for j in range(2):box('plum',(0,-.05-.007*j,.001),(.041,.002,.001))
            add('fallen dockets')
        if n==7:
            scoop(.091,24)
            dishes(.312,3,-8)
            lead(.471)
            bobbin(.565,'sisal')
        if n==16:
            for j in range(3):
                tins(.273-.006*j, .084*j, .059,.085, ['moss','plum','inkblue'][j],'8 oz')
            lead(.422)
            scoop(.58,18)
            dishes(.879,5,6)
            tins(1.049,0,.058,.138,'zinc','S')
            chalkpot(1.19)
            bobbin(1.334,'jade')
            bobbin(1.45,'hemp')
            lead(1.585)


def dock_paint():
    for k,c in [('dock wall',(.153,.321,.318)),('coaming',(.425,.159,.124)),('faded pea',(.36,.384,.222))]:
        mt=skin(k,c,.403,.031,.087,29,(.286,1.7,3),.00058)
        p=craft.principled(mt)
        nt=mt.node_tree
        a=craft._source(nt,p.inputs['Base Color'])
        uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        flakes=craft._noise(nt,23,4,coords=uv).outputs[0]
        t=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',flakes,15),-9.09,True)
        nt.links.new(craft._mix_color(nt,t,a,(.307,.161,.064)),p.inputs['Base Color'])

def ticket_line(w,h):
    # Slack hemp lifts off the beam in puffs. The pegs and slips move with it.
    with batch('Spring line') as made:
        pts=[(w*(i/32-.5),-.031-.023*sin(pi*i/32),h-.042-.082*sin(pi*i/32)) for i in range(33)]
        tube('hemp',pts,.0041,6)
        tube('sisal',[(x,y-.003,z+.0023*sin(j*2.2)) for j,(x,y,z) in enumerate(pts)],.00185,4)
    ob=made[0]
    ob.shape_key_add(name='Slack')
    ob.data.shape_keys.name='ROW_Bowed line'
    key=ob.shape_key_add(name='Lifted')
    key.slider_min=-1.;key.slider_max=1.21
    for v in key.data:
        v.co+=bend_line(v.co.x/w+.5)
    for f in range(-3,126,3):
        key.value=line_pull(f,w)
        key.keyframe_insert('value',frame=f)
    ob.data.shape_keys.animation_data.action.name='ROW_Load on cord'

def line_pull(f,w):
    return .23*sin(f*.218+w*5)+.7*gust(f,w*2)+.12*cos(f*.307+w*9)

def bend_line(s):
    return V((-.009,.024,.031))*sin(pi*s)

def lift_ticket(ob,w,s):
    p=ob.location.copy()
    for f in range(-3,126,3):
        ob.location=p+bend_line(s)*line_pull(f,w)
        ob.keyframe_insert('location',frame=f)

def ticket_stock(size,t,colour):
    # Tensioned strings on different lengths of card. Last 25% of a few cards
    # curls tightly back leaving the printed price area flat.
    w,h=size
    if t in (1,4,6,10,13,19,23):
        k=-1 if t in (1,6,19) else 1
        return (w*1.18,h*1.18,k,('flax','buff','jade','rose')[t%4])
    if t%3==0:return (w*.831,h*.724,0,'rose' if t%2 else 'jade')
    return (w*1.024,h,0,colour)

def fibre_card(w,h,curl,k):
    rows=[(0,.32),(.14,.5),(.69,.5),(.76,.5),(.82,.5),(.90,.5),(.965,.5),(1,.5)]
    def sheet_p(x,t):
        b=max(0,(t-.69)/.31)
        y=curl*.024*b*b*(1+.5*x)
        z=-t*h+abs(curl)*b**3*.014*(1+.7*x)
        return (w*x,y,z)
    vertices=[];faces=[]
    for j,(t,r) in enumerate(rows):
        for x in (-r,r):
            a,y,z=sheet_p(x,t)
            vertices.extend([(a,y,z),(a,y+.0011,z)])
        if j:
            l=4*j
            for a,b in [(0,2),(2,3),(3,1),(1,0)]:
                faces.append((l-4+a,l+a,l+b,l-4+b))
    faces.extend([(0,2,3,1),(-4+len(vertices),-3+len(vertices),-1+len(vertices),-2+len(vertices))])
    part(k,vertices,faces)
    if curl:add('curled tags')
    box('wash',(0,-.001,-h*.677),(w*.87,.0006,.002))
    for i in range(3):
        v=R.uniform(.331,.735)/2
        pts=[sheet_p(x,.758+i*.081) for x in [-v,v]]
        tube('alder',[(x,y-.001,z) for x,y,z in pts],.00105,4)

def silvering():
    # Slightly broken pigment where a smoked-brown or green back turns to silver.
    for k,c,d in [('sea bronze',(.188,.096,.035),(.512,.37,.105)),
                  ('deep bottle',(.045,.081,.063),(.236,.221,.086)),
                  ('kelp black',(.034,.036,.064),(.281,.187,.129)),
                  ('pale eel',(.487,.42,.261),(.786,.704,.605))]:
        m=skin(k,c,.209,.242,.446,36,(1.6,1.6,1),.000515)
        p=craft.principled(m); nt=m.node_tree; L=nt.links.new
        uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        a=craft._noise(nt,104,2,coords=uv).outputs[0]
        b=craft._noise(nt,18,3,coords=uv).outputs[0]
        mask=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',
            craft._math(nt,'ADD',a,craft._math(nt,'MULTIPLY',b,.347)),6.4),-4.81,True)
        L(craft._mix_color(nt,mask,craft._source(nt,p.inputs['Base Color']),d),p.inputs['Base Color'])
        L(craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',b,.79),-.17,True),p.inputs['Coat Weight'])
        p.inputs['Coat Roughness'].default_value=.141
    skin('bronze fin',(.192,.131,.061),.33,.135,.166,74,(.7,1.8,1.6),.0002)

def head_detail(i,u,middle,dia):
    # A fine bar below the jaw, pectoral fan and wet broken cheek markings.
    with at(middle(.105)):
        l=dia*u
        a=[(.448*l,.004,.002),(.455*l,-.007,-.005),(.52*l,-.015,-.023),
           (.53*l,-.024,-.045),(.596*l,-.019,-.052),(.706*l,-.006,-.044),
           (.697*l,.005,-.032),(.528*l,.006,-.014)]
        sew('bronze fin' if i%3 else 'fin',[a,[(x+u*.002,y,z) for x,y,z in a]],True,False)
        for j in range(3,7):
            x,y,z=a[j]
            tube('silver eel',[(.50*l,-.002,-.006),((.5*l+x)*.5+u*.003,y*.5,z*.49), (x+u*.002,y,z)], [.0019,.0013,.00074],4)
        tube('gill',[(.42*l,-.009,.015),(.492*l,-.004,.009),(.495*l,.001,.006),(.452*l,.01,.005)],.002,4)
        tube('jaw',[(.42*l,-.01,.019),(.5*l,-.004,.011),(.5*l,.001,.009)],.0014,4)
    pts=[]
    for t,b,v in [(.008,.246,-.252),(.018,.352,-.261),(.034,.396,-.178),(.055,.45,-.097)]:
        pts.append(middle(t)+V((u*dia*b,v*dia,0)))
    tube('ink',pts,[.002,.0028,.0023,.001],4)
    tube('jaw',[p+V((0,-.0012,-.003)) for p in pts],.0019,4)
    with at(middle(.016)):
        blob('ink',(.305*u*dia,-.001,.001),(.0017,.0015,.0021),6,3)

def sale_mark():
    """Enamel inspector's token hung on the spare S hook."""
    with pivot('Seal pivot', (.007,-.015,-.091),(-32,0,6)) as o:
        with batch('Oval tag'):
            ring('sisal',(0,0,0),.012,.0024,11,4,(90,0,0))
            tube('sisal',[(0,0,-.007),(0,-.009,-.021),(0,-.018,-.035)],.002,4)
            with at((0,-.017,-.056),(24,0,0)):
                cyl('brass',(0,0,0),.029,.005,14,(90,0,0))
                cyl('plum',(0,-.002,0),.025,.004,14,(90,0,0))
                label('8','flax',(0,-.0045,-.001),.044,0,.037)
                rivet('iron',0,.021,.004,-.004)
        animate(o,'tag',.713)
        add('auction seals')

def left_behind(p,th):
    """A single creel glove hung to drain on a protruding nail."""
    with at(p,th):
        with batch('Bent fastener',(.197,-.22,.194)):
            tube('iron',[(0,.008,0),(0,-.086,.001),(0,-.1,.017)],.006,6)
            tube('rust',[(0,.004,-.042),(0,-.061,.001)],.004,6)
            cyl('zinc',(0,-.099,.017),.009,.006,8,(74,0,0))
        with pivot('Draining',(.197,-.092-.22,.193),(-18,-7,0)) as ob:
            with batch('Chafed rubber mitt'):
                # Slip the glove down the nail by the back corner of the gauntlet.
                shape=[(.002,.061,.013),(-.008,.064,.019),(-.034,.061,.021),(-.099,.05,.019),
                       (-.122,.044,.012),(-.135,.043,.016),(-.14,.049,.018),
                       (-.177,.055,.023),(-.208,.055,.019),(-.224,.046,.011)]
                def loop(z,r,d):
                    return [(r*c+z*.097,d*s+.021*z+.003*sin(4*s),z-.014*c) for c,s in circles(12)]
                sew('ochre',[loop(*q) for q in reversed(shape)],True)
                for j in range(4):
                    x=(j-1.5)*.0245
                    l=[.071,.082,.092,.084][j]
                    tip=(x*1.41-.014,-.016-.014*sin(j*1.73),-.205-l)
                    tube('ochre',[(x-.021,0,-.201),(x*1.2-.02,-.014,-.232),(x*1.32-.019,-.019,-.257),tip],
                         [.016,.013,.012,.008],8)
                    blob('ochre',tip,(.008,.008,.011),7,3)
                    if j!=1:
                        tube('rust',[(x*1.32-.019,-.029,-.257),(tip[0],tip[1]-.008,tip[2])],.0025,4)
                tube('ochre',[(.003,0,-.161),(.05,-.008,-.179),(.074,-.019,-.209),(.079,-.026,-.227)],[.027,.019,.015,.008],8)
                for j,(z,r,d) in enumerate([(-.006,.064,.019),(-.029,.061,.021),(-.043,.06,.021),(-.121,.045,.012)]):
                    tube(['moss','bone','inkblue','oilskin'][j],loop(z,r,d),.005 if j==0 else .0032,5,closed=True)
                with at((-.014,-.024,-.167),(0,7,0)):
                    label('9','pitch',(0,0,0),.043,0,.073)
                    ring('pitch',(0,0,0),.023,.0015,13,4,(90,0,0))
                    for j in range(4):
                        sliver('alder',.016,-.031-j*.004,.023,.003,Random(j))
                rivet('zinc',.0,-.004,.01,-.02)
            old=ob.rotation_euler.copy()
            for f in range(-3,126,3):
                g=gust(f,3)
                ob.rotation_euler=(old.x-.066*g+.037*sin(.27*f),old.y+.107*sin(.24*f)+.269*g,.092*cos(.17*f)-.121*g)
                ob.keyframe_insert('rotation_euler',frame=f)
            ob.animation_data.action.name=P+'Wet cuff'
            add('lost gloves')


def build():
    global col, T, B, R, parent, shards
    col=bpy.data.collections.new('ROW'); bpy.context.scene.collection.children.link(col)
    T=I; B=None; parent=None
    R=Random(SEED); tally.clear(); mats.clear()
    palette()
    food_mats(); shards=ice_nodes()
    rack_mats()
    cloth_mats()
    fine_materials()
    dial_glass()
    touch_materials(); dock_paint(); silvering()
    tips.clear()
    stock()
    floor_gear()
    price((.351, 8.865, 1.648), "COD 28p", 16)
    price((-.371, 7.103, .747), "SALT 4p", -11)
    for i, (dx, dy, yaw, w, d, h, n) in enumerate(STATIONS):
        x, y=base.ROW_CENTRES[i]
        R.seed(SEED+37+i)
        with at((x+dx, y+dy, FLOOR+h), yaw):
            table(i, w, d, h, n)
            station(i, w, d, h)
            rails(i)
            incidentals(i)
    water_drops()
    stacked_catch()
    print('ROW made', dict(tally))
