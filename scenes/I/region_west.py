"""West, the 35 degree block and the broken north rim.

All meshes in metres in BASE_SITE. Bed and the original ejecta belong to
MARE. Nothing here animates relative to them. The open joint in the cap
exposes the real underlying stone at the reconstructed sight point.

Start in _target for the sight stone and _facet for the edge profile.
GROUPS, POCKETS, TRAINS and RIM are the placement tables. The two TIERS
tables control how many of the old blocks are dressed at each resolution.
The MARE mesh is read once at build time. All final geometry is ordinary
mesh data in site coordinates, with no dependency on a frame callback.
"""
from math import sin, cos, pi, radians, hypot
from functools import lru_cache

import bpy
import numpy as np
from mathutils import Euler
from mathutils.bvhtree import BVHTree
from mathutils.noise import noise
import base
import shared


X, Y, R = base.WEST_ZONE
HIT = np.array(base.AIM_HIT)
ROCK_ATLAS = 'MARE_G.Rays and fragments'
ALBEDO = 'WEST_Breccia'
MATERIAL = 'WEST_Mare clasts'
FACES_LIMIT = 120000
# Two specific surviving blocks on the NW lip, in site metres.
# A broken crest shadows its neighbour. The flatter shelf is dust darkened.
NW_SPUR = np.array([X-97.24, Y+98.76])
NW_SHELF = np.array([X-65.3, Y+106.5])
# The slab at the edge of the dark wall and two small sharp stones
# between channels on the north shoulder.
NE_SLAB = np.array([X+52.67, Y+79.16])
SHOULDER_CHIPS = np.array([[X-5.88, Y+97.32], [X-39.52, Y+131.0]])

# Independent deterministic streams, so a new field of chips won't alter
# the shape of the target. Offsets are relative to SEED.
SEED = 196907201043
CROWN_SEED, SHOULDER_SEED, CHEEK_SEED = 35, 36, 66
PAIR_SEED, SLAB_SEED, TOE_SEED = 100, 200, 400
RAY_SEED, RAY_ANCHOR_SEED, RAY_CHIP_SEED = 710, 720, 1010
LIP_SEED, LIP_BLOCK_SEED, LIP_CHIP_SEED = 1109, 1300, 1400
LARGE_SEED, SMALL_SEED = 1920, 2410
POCKET_SEED, SPALL_SEED = 3100, 3200
FALL_SEED, SCREE_SEED = 9700, 10000

# Sizes are metres. Bearings in these tables are degrees from east.
# Offsets from West's centre, width, yaw of fracture normal, grade,
# fraction under soil. Last two separate and lie flat on the rim break.
GROUPS = (
    ( 92.3,  60.3, 2.42, -46, .59, .50),
    ( 81.0,  84.4, 2.82,  24, .73, .32),
    ( 96.9, 102.0, 2.09, -74, .49, .36),
    ( 63.4,  86.3, 2.46,  61, .65, .29),
    ( 45.3, 109.8, 2.90, 127, .86, .30),
    ( 25.5, 143.0, 2.19, -21, .53, .50),
    ( 11.7, 115.9, 2.69, -79, .82, .31),
    (  4.7, 101.7, 2.78,  17, .52, .45),
    (-39.3,  97.4, 2.54,  52, .50, .48),
)
# Angle CCW from east, first cluster, break, second cluster and counts.
TRAINS = ((67, 112, 122, 135, 155, 7, 4),
          (86, 105, 120, 128, 143, 8, 6),
          (128, 99, 109, 122, 168, 5, 6))
# Polar offsets along and just inside the *far* lip. Individual blocks.
RIM = ((106, 92), (109, 94), (115, 90), (127, 84), (128, 86), (132, 76),
       (144, 78), (145, 81), (149, 63), (185, 72), (188, 89), (202, 81),
       (205, 73), (219, 87), (222, 93), (235, 95))
# Relicts of a few small falls below individual nicks.
FALLS = ((5, 6), (6, 11), (8, 3), (9, 5), (12, 4), (14, 7))
# In the silt at the foot of the target, relative to AIM_HIT.
# Offset, shard count, anchor width, tangent bearing and scatter radius.
POCKETS = ((-1.44, -2.34, 8, .62, -53, .57),
           ( .88,  -.15, 11, .69,  34, .54),
           (2.15,   .98, 6, .55,  64, .45),
           (-1.31, 3.04, 13, .47,  11, .64))
PAIR_COMPANIONS = 2
PAIR_CHIPS = 8
TRAIN_CHIPS = 18
SECONDARY = (sum(t[5] + t[6] for t in TRAINS) + len(POCKETS)
             + PAIR_COMPANIONS * len(GROUPS))                               # 58
SHARDS = (sum(t[2] for t in POCKETS) + PAIR_CHIPS * len(GROUPS)
          + TRAIN_CHIPS * len(TRAINS) + len(RIM))                          # 180
# Zero-based rows in GROUPS. Four of these are buried 45–50 percent.
LEANING = (0, 1, 2, 3, 4, 6)
PALE_CAPS = (0, 1, 2, 3, 4, 5, 6)
UNDERCUT = (1, 2, 3, 4, 6)
FALLEN = (7, 8)
# Each pair is a count and a grid resolution, from near to distant.
LARGE_TIERS = ((14, 12), (29, 9), (44, 7), (25, 6), (33, 5))
SMALL_TIERS = ((24, 6), (44, 5), (85, 4))


def _rng(n):
    return np.random.default_rng(SEED + n)


def _xy(a, d):
    t = radians(a)
    return X + d*cos(t), Y + d*sin(t)


def _unit(v):
    return v/np.linalg.norm(v, axis=-1, keepdims=True).clip(1.e-9)


def _matrix(x, y, z):
    return np.asarray(Euler((x, y, z)).to_matrix(), dtype=float)


def _basalt():
    """Single shader. Facies are explicit per vertex, in linear light.
    Ragged, centimetre-scale matrix clasts stay fixed on the moving site.
    """
    m = bpy.data.materials.new(MATERIAL)
    m.use_nodes = True
    m.diffuse_color = shared._rgba('514E4B')
    t = m.node_tree
    add, link = t.nodes.new, t.links.new
    p = t.nodes['Principled BSDF']
    p.location = (580, 120)
    t.nodes['Material Output'].location = (875, 120)
    p.inputs['Specular IOR Level'].default_value = .072
    def node(name, x, y):
        n = add('ShaderNode'+name)
        n.location = (x, y)
        return n
    uv = node('TexCoord', -990, -90).outputs['Object']
    a = node('Attribute', -782, 395)
    a.attribute_name = ALBEDO
    def mottling(hz, detail, y):
        n = node('TexNoise', -742, y)
        n.inputs['Scale'].default_value = hz
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = .62
        link(uv, n.inputs['Vector'])
        return n.outputs[0]
    cloud = mottling(2.96, 3.9, 98)
    grit = mottling(13.2, 2.6, -260)
    def op(kind, x, y, l, r):
        n = node('Math', x, y)
        n.operation = kind
        for s, v in zip(n.inputs, (l, r)):
            if isinstance(v, (int, float)):
                s.default_value = v
            else:
                link(v, s)
        return n.outputs[0]
    # Use scalar relief only, no terrestrial colour. The short end of
    # the scale is lost through both panes. Keep the broad mineral seams.
    fractured = shared._detail_map(m, 'WEST_Dry', 'rock_face_03', 'color.jpg',
                                 uv, 3.46, (-775, -736), True)
    fractured.node.image.pack()
    value = op('MAXIMUM', -85, -703, .225, op('SUBTRACT', -255, -684,
                  op('MULTIPLY', -470, -698, fractured, 5.25), 1.11))
    s = op('ADD', -491, 130, cloud, grit)
    mottled = op('ADD', -269, 348, .32, op('MULTIPLY', -479, 314, s, .68))
    value = op('MULTIPLY', -269, 132, value, mottled)
    # Match the shared opposition response on the older, dusted surfaces.
    geo = node('NewGeometry', -1370, 620)
    dot = node('VectorMath', -1140, 601)
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = base.LM_SUN
    link(geo.outputs['Incoming'], dot.inputs[0])
    phase = op('POWER', -684, 670, op('MAXIMUM', -904, 682, dot.outputs[1], 0.), 11.)
    factor = op('ADD', -264, 670, op('MULTIPLY', -472, 662, phase, .23), .74)
    weight = op('MULTIPLY', -54, 388, value, factor)
    pigment = node('VectorMath', 198, 453)
    pigment.operation = 'SCALE'
    link(a.outputs['Color'], pigment.inputs[0])
    link(weight, pigment.inputs['Scale'])
    link(pigment.outputs[0], p.inputs['Base Color'])
    link(op('ADD', 210, 173, op('MULTIPLY', -52, 150, grit, .32), .692), p.inputs['Roughness'])
    normal = None
    for i, (src, d) in enumerate(((cloud, .094), (grit, .026), (fractured, .093))):
        b = node('Bump', -363+296*i, -125-140*i)
        link(src, b.inputs['Height'])
        b.inputs['Distance'].default_value = d
        b.inputs['Strength'].default_value = .76
        if normal:
            link(normal, b.inputs['Normal'])
        normal = b.outputs[0]
    link(normal, p.inputs['Normal'])
    base.orient_fines(m)
    return m


class _Batch:
    """One ordinary mesh per assembly, no instances or render-time machinery."""
    def __init__(self):
        self.parts = []
        self.faces = []
        self.tints = []
        self.size = 0

    def add(self, pts, quads, colors):
        self.parts.append(pts)
        self.faces.append(quads+self.size)
        self.tints.append(colors)
        self.size += len(pts)

    def finish(self, label):
        if not self.parts:
            return
        q = np.concatenate(self.faces).astype('i')
        v = np.concatenate(self.parts).astype('f')
        name = 'WEST_'+label
        m = bpy.data.meshes.new(name)
        m.vertices.add(len(v))
        m.vertices.foreach_set('co', v.ravel())
        m.loops.add(q.size)
        m.loops.foreach_set('vertex_index', q.ravel())
        m.polygons.add(len(q))
        m.polygons.foreach_set('loop_start', np.arange(0, q.size, 4, dtype='i'))
        m.polygons.foreach_set('use_smooth', np.ones(len(q), dtype='?'))
        a = m.color_attributes.new(name=ALBEDO, type='FLOAT_COLOR', domain='POINT')
        rgba = np.ones((len(v), 4), 'f')
        rgba[:, :3] = np.concatenate(self.tints)
        a.data.foreach_set('color', rgba.ravel())
        m.materials.append(bpy.data.materials[MATERIAL])
        m.update()
        if label.startswith(('Riven', 'Smaller facets', 'Broken pair', 'Crown', 'Offset', 'Cleft')):
            m.set_sharp_from_angle(angle=.514)
        o = bpy.data.objects.new(name, m)
        bpy.data.collections['WEST'].objects.link(o)
        o.parent = base.site()
        return o


@ lru_cache(None)
def _cube(n):
    """Welded quad sampling grid for radial fracture planes."""
    idx = {}
    faces = []
    for a in range(3):
        b, c = (a+1)%3, (a+2)%3
        for sign in (-1, 1):
            def get(i, j):
                p = [0]*3
                p[a], p[b], p[c] = sign*n, 2*i-n, sign*(2*j-n)
                return idx.setdefault(tuple(p), len(idx))
            for i in range(n):
                for j in range(n):
                    faces.append((get(i, j), get(i+1, j), get(i+1, j+1), get(i, j+1)))
    return _unit(np.tan(np.array(list(idx))*pi/(4*n))), np.asarray(faces)


def _noise(v):
    return np.fromiter((noise(co) for co in v), dtype=float, count=len(v))


def _bedding(p, seed):
    """Fracture and small pitting at fixed positions in the rock."""
    phase = _rng(seed).uniform(-20., 20., 3)
    large = _noise(phase+1.37*p)
    small = _noise(8.7*p-phase)
    grit = _noise(3.8*p+phase)
    vein = p @ np.array([.65, -.31, .86])+.18*large+.084*grit
    vein = np.maximum(0, 1-13*np.abs(vein-.24))
    return .09*large+.064*grit+.034*small-.11*vein, grit, vein


def _tint(grain, vein, albedo, cap=0., dark=0., warmth=1.):
    # Iron-dark interior, bleached uppermost edge, dust in steps and flutes.
    c = np.asarray(albedo)*(1+grain*.41-.27*vein)
    c = c*(1-.63*dark)+cap
    return c[:, None]*np.array([1.054, 1., .944])*np.array([warmth, 1., 2.-warmth])


def _planes(seed):
    rng = _rng(seed)
    principal = np.eye(3)
    a = np.vstack((principal, -principal))
    a += rng.uniform(-.45, .45, a.shape)
    b = _unit(rng.normal(size=(8, 3)))
    return np.vstack((a, b*rng.uniform(.78, 1.16, (len(b), 1))))


def _chip(batch, xy, width, seed, n=3, aspect=None, height=None, yaw=None,
          dip=0., buried=.36, shade=.054, half=0, cap=False, undercut=False):
    """A block cut by intersecting planes. ±half share a common fracture."""
    rng = _rng(seed)
    x, y = xy
    if yaw is None:
        yaw = rng.uniform(-pi, pi)
    if aspect is None:
        aspect = rng.uniform(.44, .91)
    if height is None:
        height = rng.uniform(.34, .85)
    r = .5*width
    d, q = _cube(n)
    d = _unit(d+np.clip(rng.normal(0, .195, d.shape), -.288, .288)/n)
    center = np.zeros(3)
    planes = _planes(seed)
    if half:
        center[0] = .49*half
        d = d*np.array([.57, 1., 1.])
    rad = (d @ planes.T/(1-planes @ center)).max(1)
    if half:
        rad = np.maximum(rad, -half*d[:, 0]/.46)
    loc = center+d/np.maximum(rad, .68)[:, None]
    effect, grain, vein = _bedding(loc, seed)
    loc += effect[:, None]*d
    if undercut:
        loc[:, 0] += .23*np.clip(loc[:, 2]+.36, -.7, .6)
    dark = 0.
    if half:
        dark = np.clip(1.-4*np.abs(loc[:, 0]), 0, 1)
        loc[:, 0] += half*(.034+.052*grain)
        loc[:, 2] += half*.085
    cut = np.clip((loc[:, 2]+.18*grain-.52)*3.8, 0, 1) if cap else 0.
    color = _tint(grain, vein, shade, cut*.047, dark, rng.uniform(.966, 1.021))
    p = (loc*np.array([r, r*aspect, r*height])) @ _matrix(rng.uniform(-.28, .28), dip, yaw).T
    # Set the width after shearing. Paired blocks are sized together below.
    if not half:
        p *= width/np.ptp(p[:, :2], axis=0).max()
    # Carry the buried part into the silt, including on the sloping inner lip.
    u, v = base.height(x+r, y)-base.height(x-r, y), base.height(x, y+r)-base.height(x, y-r)
    p[:, 2] += np.clip([u/width, v/width], -.56, .56) @ p[:, :2].T
    p += np.array([x, y, base.height(x, y)+r*height*(1-2*buried)])
    batch.add(p, q, color)


def _read_blocks():
    """Read island bounds without touching the neighbour's mesh or material.
    The larger blocks in shared.tranquility have six 14-point rings and two poles.
    """
    obj = bpy.data.objects.get(ROCK_ATLAS)
    if obj is None:
        return [], [], np.empty((0, 3))
    mesh = obj.data
    cloud = np.empty((len(mesh.vertices), 3), 'f')
    mesh.vertices.foreach_get('co', cloud.ravel())
    edges = np.empty((len(mesh.edges), 2), 'i')
    mesh.edges.foreach_get('vertices', edges.ravel())
    # shared.tranquility appends one stone at a time. Count edges still
    # open at each index. A return to zero closes one contiguous island.
    edges.sort(axis=1)
    opened = np.bincount(edges[:, 0], minlength=len(cloud))
    closed = np.bincount(edges[:, 1], minlength=len(cloud))
    ends = np.flatnonzero(np.cumsum(opened-closed) == 0)+1
    groups = []
    sizes = np.diff(ends, prepend=0)
    for hi in ends[sizes == 86]:
        b = cloud[hi-86:hi].astype(float)
        x, y, _ = b.mean(0)
        if hypot(x-X, y-Y) < R-3:
            groups.append(b)
    medium = []
    for i in np.flatnonzero((sizes <= 24)&(cloud[ends-1, 0] > X-R)&
                  (cloud[ends-1, 0] < X+109)&(cloud[ends-1, 1] > Y-45)&
                  (cloud[ends-1, 1] < Y+198)):
        b = cloud[ends[i]-sizes[i]:ends[i]].astype(float)
        if np.ptp(b[:, :2], axis=0).max() < .66:
            continue
        x, y, _ = b.mean(0)
        if hypot(x-X, y-Y) < R-3:
            medium.append(b)
    near = (cloud[:, 0] > X-165)&(cloud[:, 1] > Y-145)&(cloud[:, 0] < X+157)&(cloud[:, 1] < Y+185)
    return groups, medium, cloud[near, :]


@ lru_cache(None)
def _directions(n):
    # Sample the support function of each outcrop in different directions.
    k = np.arange(n)
    z = 1-(2*k+1)/n
    a = k*2.399963
    r = np.sqrt(1-z*z)
    return np.column_stack((r*np.cos(a), r*np.sin(a), z))


def _crown_radius(core, c, d):
    """From inside the cap, measure the old block along the sampling
    rays. The 86 points are six rings of fourteen, plus two poles. Work
    in block coordinates to retain precision on the grazing silhouette.
    """
    def at(i, j):
        if j == 0:
            return 0
        if j == 7:
            return 85
        return 1+14*(j-1)+i%14
    faces = []
    for j in range(7):
        for i in range(14):
            a, b, e, f = at(i, j), at(i+1, j), at(i+1, j+1), at(i, j+1)
            if a != b:
                faces.append((a, b, f))
            if f != e:
                faces.append((b, e, f))
    tree = BVHTree.FromPolygons(core, faces, all_triangles=True)
    size = np.linalg.norm(d, axis=-1)
    dist = np.fromiter((tree.ray_cast(c, u)[3] or 1.e4 for u in d), float, len(d))
    return dist/size


def _parting(p, grain, split):
    """Break the convex shoulder into shelves. Work relative to the
    pinprick of exposed core, where both lips must die out. The two sets
    of cut planes meet in a blunt step, with a shallower return fracture
    on the side facing north. The third return is on the detached cheek.
    """
    x, y, z = p.T
    if split < 0:
        # The sunward heel outcrops below a broken light-coloured edge.
        f = z-.24*y+.42*x+.71+.086*grain
        f += .135*np.clip(6.*(y+.56*x+.48), -1., 1.)
        sides = np.minimum.reduce([y+1.59, -.13-y-.06*x, x+.95, .7-z])
    else:
        # A thicker, lower offset on the darker basalt. The break turns
        # back on itself a little at the resistant northern corner.
        f = .81*z+.48*x+.33*y+.142+.077*grain
        f += .123*np.clip(7.*(y-.21*x-1.01), -1., 1.)
        sides = np.minimum.reduce([y-.14-.22*x, 1.72-y, x+1.91, .71-z])
    keep = np.clip(2.8*sides, 0., 1.)*np.clip((x*x+y*y+z*z-.12)*2.3, 0., 1.)
    # Canted face, narrow dark bed and chipped upper lip. A step rather
    # than a groove of constant width, so it survives the flight past it.
    face = np.clip(4.5*f, -.62, 1.)*np.clip(1.36-.97*f, 0., 1.)
    bevel = np.clip(1.-abs(f-.19)*4.3, 0., 1.)
    bed = np.clip(1.-abs(f+.08)*4.4, 0., 1.)
    return (face+.51*bevel)*keep, bevel*keep, bed*keep


def _facet(batch, body, seed, n, split=0):
    """An irregular, solid slab seated in the upper, lit side of a block.
    For the sight rock the two slabs on either side of the sight ray
    preserve the original exposed face inside the open joint.
    """
    rng = _rng(seed)
    center = body.mean(0)
    v = body-center
    width = np.mean(np.ptp(v, axis=0))
    axis = _unit(np.array([.50, .22, .81])+rng.uniform(-.35, .35, 3))
    if split:
        axis = split*_unit(np.array([-.313, .82, .53]))
    planes = _directions(23 if split else (11+seed%9)) @ _matrix(*rng.uniform(-1, 1, 3))
    h = (v @ planes.T).max(0)+width*rng.uniform(-.032, .026, len(planes))
    # Unevenly split off the unlit side. In front of the Sun keep weathered
    # facets at true scale, with a few corners of the underlying stone left.
    support = np.asarray([[1., .05, .10], [-1., .24, -.17], [.13, -1., .13],
                        [.09, .97, -.06], [-.09, -.18, .99]])
    support = _unit(support+rng.uniform(-.11, .11, support.shape))
    planes = np.vstack((planes, support))
    h = np.append(h, (v @ support.T).max(0)+width*rng.uniform(-.018, .033, len(support)))
    if split:
        arris = _unit(np.array([[.79, -.42, .66], [.95, .45, .29],
                              [.43, .19, .98], [.07, -.51, .93]]))
        planes = np.vstack((planes, arris))
        h = np.append(h, (v @ arris.T).max(0)+[.081, .063, .018, .046])
        h += .102 if split < 0 else .024
    bottom = rng.uniform(-.18, .02)*width
    if len(body) < 26:
        # The smaller fragments in the shared field have low-sided tops.
        # Catch light on just a little of the old face below the new spall.
        h += .039*width
        bottom = -.17*width
    if split:
        bottom = (HIT-center) @ axis+.064
    planes = np.vstack((planes, -axis))
    h = np.append(h, -bottom)
    c = axis*(bottom+(v @ axis).max())*.5
    if len(body) < 26:
        c *= .25
    d, q = _cube(n)
    d = _unit(d+np.clip(rng.normal(0, .195, d.shape), -.288, .288)/n)
    d -= .36*(d @ axis)[:, None]*axis
    freq = (d @ planes.T/np.maximum(h-planes @ c, .05)).max(1)
    p = c+d/freq[:, None]
    rel = p/(width*.5)
    a, g, vein = _bedding(rel, seed)
    p += d*(a*width*(.60 if len(body) < 26 else .32))[:, None]
    if not split:
        nrm = _unit(rng.normal(size=3))
        nrm = _unit(nrm-.56*axis*(axis @ nrm))
        scarf = rel @ nrm+rng.uniform(-.36, .45)+.092*g
        # Worn lips on a local fracture plane. Expose part of the old
        # face and keep an angular projecting shoulder on the high side.
        tooth = .17*np.clip(7*(rel[:, 1]+.4*rel[:, 2]+.16), -1., 1.)
        step = np.clip((scarf+tooth)*8.6, -1., 1.)
        shelf = np.clip(1.-np.abs(scarf+tooth-.22)*5.5, 0., 1.)
        rough = rng.uniform(.023, .074)
        top = np.clip((rel[:, 2]+.57), 0, 1)
        travel = width*rough*top
        p += d*((step-.055+.66*shelf)*travel)[:, None]
        vein = np.maximum(vein, 1.-abs(step))
    # Work along the rays. Slipping the points normal to the parting
    # plane would fold the steepest part of the fracture back on itself.
    distance = ((p-c)*d).sum(1)/(d*d).sum(1)
    if split:
        x, y, z = (p+center-HIT).T
        tangent = .85*x+.4*y-.62*z
        jog = .135*np.clip(9*tangent-5.35, -1., 1.)-.115*np.clip(9*tangent-9.6, -1., 1.)
        shift = .061*np.clip(3.8*x+.6*y-1.4*z+2., -1., 1.)+.082*g+.035*np.cos(8*z-4*y)+jog
        shift *= np.clip((x*x+y*y+z*z)*2., 0, 1)
        notch = np.clip(1.-3.2*np.abs(tangent-.55-.14*g), 0, 1)
        skew = np.clip(1.3-1.7*np.abs(tangent-.91), 0, 1)
        # The lips are splayed. Keep the reconstructed 35° line clear
        # through the narrowest part of the opening.
        # The fracture bends around a resistant clast on the basalt side.
        corner = np.clip((tangent-.29)*4., 0., 1.)*np.clip((1.35-tangent)*2., 0., 1.)
        broken = np.maximum(.01-.15*corner, .069+shift*split+.083*notch+.04*skew)
        flat = (c @ axis-bottom-broken)/np.maximum(1e-6, -d @ axis)
        fork = np.abs(-.16*x+.17*y+.87*z+.46+g*.11)
        fork = np.clip((.156-fork)*8.8, 0., 1.)*np.clip((-y-.18)*2., 0., 1.)
        # Short, newly exposed step off the main joint. The smaller
        # branch tapers away into the older flat of the shoulder.
        if split > 0:
            f = .28*x-.41*y+.91*z+1.04
            f += .045*np.sin(8.*x+11.*y)+.096*g
            heel = np.clip((y-.22)*5, 0., 1.)*np.clip((1.53-y)*2., 0., 1.)
            branch = np.clip((.15-np.abs(f))*9., 0., 1.)*heel
            fork = np.maximum(fork, branch)
            distance += .105*heel*np.clip(f*4., -.4, 1.)
        ridge = np.clip(1-(p @ axis-bottom)*2.72, 0, 1)
        distance += ((.164 if split < 0 else .101)*ridge-.128*fork)
        distance = np.minimum(distance, flat)
    # Keep the silhouette close to the original block. These three pairs
    # of limiting planes are also evaluated radially, with soft edges.
    limits = np.ptp(v, axis=0)*.042
    extent = np.where(d < 0, v.min(0)-limits, v.max(0)+limits)
    maximum = np.divide(extent-c, d, out=np.full_like(d, np.inf), where=abs(d) > 1.e-8).min(1)
    distance -= .77*np.maximum(0., distance-maximum)
    light_edge = shadow_edge = np.zeros_like(distance)
    if split and len(body) == 86:
        radius = _crown_radius(v, c, d)
        # Only the inward-facing edge of the joint is raised. Its
        # broken shadow picks out the exposed original block below it.
        point = c+d*radius[:, None]
        front = np.clip((point @ np.array([.84, .26, .47])-1.02)*2.73, 0., 1.)
        seam = np.clip(1.33-(p @ axis-bottom)*2.5, 0., 1.)
        relief = .033+.046*g+(.104+.27*seam)*front
        distance -= .946*np.maximum(0., distance-radius-relief)
        step_out, light_edge, shadow_edge = _parting(c+d*distance[:, None]+center-HIT, g, split)
        travel = (.145 if split < 0 else .195)*step_out
        distance = np.minimum(distance+travel, flat)
    # The northern return shows the squat, rounded sides of the old
    # blocks from above. Break only part of each exposed cap. Some have
    # a planar step running into the heel, others just a chipped corner.
    # Keep the taller edge and the falling side of the same shear.
    north = (not split and len(body) == 86 and -46 < center[1] < 48
             and 385 < center[0] < 615 and seed % 4 != 1)
    if north:
        t = _rng(41000+seed)
        dx, dy, dz = rel.T
        plane = _unit(np.array([t.uniform(-.52,.52), t.uniform(-1.,1.), t.uniform(.42,1.)]))
        bed = rel @ plane-t.uniform(.14,.66)+.107*g
        along = dy*plane[2]-dz*plane[1]+.22*dx
        bed += t.uniform(-.19,.19)*np.clip(along*5., -1., 1.)
        slope = np.clip((rel @ axis+.35)*1.7, 0., 1.)
        flank = np.clip(.89+along*t.uniform(-1.6,1.6), 0., 1.)*slope
        shoulder = flank*np.clip(1.-abs(bed-.24)*3.22, 0., 1.)
        recess = flank*np.clip(1.-abs(bed+.088)*4.6, 0., 1.)
        tilt = np.clip(6.1*bed, -.61, 1.)*flank
        rise = np.minimum(.19, width*t.uniform(.028,.079))
        travel = rise*(.63*tilt+.83*shoulder-.24*recess)
        distance += np.minimum(np.maximum(maximum-distance, 0.)+.037, travel)
    if len(body) == 86 and np.linalg.norm(center[:2]-NE_SLAB) < .45:
        # The old top stands clear against the shadow. Preserve the
        # broad table, split off the offset toe and roughen its arris.
        a, b, h = (c+d*distance[:, None]).T
        edge = .49*a-.74*b+.51*h-.23+.13*g
        edge += .14*np.clip(3.3*(a+h-.42), -1., 1.)
        cut = np.clip(1.-abs(edge)*3.8, 0., 1.)
        step = np.clip(edge*6., -1., 1.)
        radius = _crown_radius(v, c, d)
        distance = np.minimum(distance, radius+.102+.068*g+.048*step)
        distance -= cut*.127
        vein = np.maximum(vein, cut)
    p = c+d*distance[:, None]
    if len(body) == 86 and np.linalg.norm(center[:2]-NW_SPUR) < .45:
        # A chipped ridge on the high side of the joint. Follow the
        # footprint of the old stone. The toe stays in the regolith.
        a, b, h = p.T
        high = np.clip((h+.28)*.84, 0., 1.)
        toe = np.clip(1.32-1.37*abs(b+1.06)-.52*abs(a+.25), 0., 1.)
        notch = np.clip(1.-3.97*abs(b+.80-.16*a), 0., 1.)
        spur = np.clip(toe-.60*notch+.14*g, 0., 1.)
        p[:, 2] += .476*spur*high
        p[:, 1] *= .914
        vein = np.maximum(vein, .61*high*(1.-abs(2*spur-1)))
    if split:
        dark = np.maximum(np.clip((.31+bottom-p @ axis+shift*split*.69)*6.1, 0., 1.), fork)
        lip = np.clip((rel[:, 2]+.26*rel[:, 0]+.46*g-.35)*3.25, 0, 1)
        lip *= 1-np.clip(.8*dark, 0, 1)
        dark = np.clip(dark*1.7+.23*np.clip(1.-rel[:, 2], 0, 1), 0, 1)
        # A muted, pale shard on the high side of the fissure. The
        # opposite return exposes low-albedo basalt beneath a dusty rind.
        dark = np.maximum(dark, shadow_edge)
        col = _tint(g, vein, .114 if split < 0 else .047,
                    lip*(.205 if split < 0 else .034), dark)
        col += ((.078 if split < 0 else .058)*light_edge*(1.-dark))[:, None]
        col *= (1.-.36*shadow_edge)[:, None]
    else:
        ash = np.clip((rel[:, 2]+.48*g-.45)*4, 0, 1)*rng.uniform(.0, .034)
        surface = np.clip((.22-.59*step)*top*rough*20., 0, 1)
        col = _tint(g, vein, rng.uniform(.040, .073), ash+.026*top*shelf,
                    surface, warmth=rng.uniform(.966, 1.03))
        if north:
            # Chips expose a pale dust ledge above darker oxide-rich
            # interiors. Vary freshness by fracture, not by triangle.
            col *= (t.uniform(.76,1.09)*(1.-.55*recess))[:,None]
            col += (shoulder*t.uniform(.012,.059))[:,None]
            # Keep the immediate neighbours of the sighted rock subdued.
            if np.linalg.norm(center-HIT) < 14.:
                col *= .75
    if np.linalg.norm(center[:2]-NW_SHELF) < .6:
        col *= np.clip(1.04-.37*(.75+rel[:, 2])+.10*g, .64, 1.0)[:, None]
    batch.add(p+center, q, col)


def _target(blocks):
    """The cloven shoulder slopes out to the north of the taller old stone."""
    core = min(blocks, key=lambda a:np.linalg.norm(a.mean(0)-HIT), default=None)
    if core is None or np.linalg.norm(core.mean(0)-HIT) > 3.6:
        # Control cage for fitting the same dressing on the stand-in bed.
        u, _ = _cube(3)
        core = HIT+[-1.5, .25, -1.71]+u/[.62, .59, .49]
        core[:, 2] += base.height(*HIT[:2])-HIT[2]+2.464
    crown = _Batch()
    _facet(crown, core, CROWN_SEED, 37, -1)
    crown.finish('Crown')
    slab = _Batch()
    _facet(slab, core, SHOULDER_SEED, 35, 1)
    slab.finish('Offset shoulder')
    # A lower broken-off piece, beside the exposed return of the split.
    cheek = _Batch()
    _chip(cheek, HIT[:2]+[.49, 1.94], 2.13, CHEEK_SEED, n=22, aspect=.66,
          height=.86, yaw=-.81, dip=.37, buried=.248, shade=.078, cap=True, undercut=True)
    # An old shear surface cuts across the lip of the detached piece.
    p = cheek.parts[0]
    u, v, z = (p-HIT).T
    # The fallen part has moved ~0.4 m outwards along the normal
    # of the seam. Follow it as a notch on the upper arris.
    h = -.313*u+.82*v+.53*z-.339
    h += .047*np.sin(8*v-3*z)+.057*np.clip(3.5*u-4., -1., 1.)
    cut = np.clip(1-np.abs(h)/.155, 0., 1.)
    lip = np.clip(1-np.abs(h+.22)/.21, 0., 1.)
    top = np.clip((z+2.43)*1.34, 0., 1.)
    # A little of the same pale fracture remains on the fallen half.
    # Broader at the corner, disappearing at the buried end.
    worn = np.clip((1.03-u-.44*(v-1.8))*1.9, 0., 1.)
    fresh = np.clip(1.-np.abs(h+.33)/.35, 0., 1.)*worn
    inset = .28*cut-.093*lip-.115*fresh
    origin = p.mean(0)
    p -= (p-origin)*(inset*top)[:, None]
    cheek.tints[0] *= np.clip(.82-.22*(h > 0.)-.60*cut+.41*lip, .21, 1.4)[:, None]
    cheek.tints[0] += (top*(.069*lip+.093*fresh))[:, None]
    cheek.finish('Cleft')


def _dress_blocks(blocks, medium):
    """Dress the angular shared tops from the NE shoulder past the rim.
    The limits are static site distances, with no camera-dependent switches.
    """
    def priority(b):
        center = b.mean(0)
        x, y, _ = center
        if np.linalg.norm(center-HIT) < 3.6:
            return -1.
        # Conserve detail for the NE apron and the northern pass.
        if x > 646 or y > 93 or y < -160 or (x > 580 and y < -68):
            return -1.
        if x > 619 and y < -60:
            return -1.
        d = hypot(x-HIT[0], y-HIT[1])
        nearest = hypot(131., y-63.)
        size = np.max(np.ptp(b, axis=0)[:2])
        factor = (1.4 if d < 32. else (1.15 if d < 65. else 1.))
        if (x > 606 and y > -8) or (x > 575 and y > 46):
            factor *= .43
        if y < -106:
            factor *= .60
        if x > 619:
            factor *= .19
        if len(b) < 25 and size < .91 and np.ptp(b[:, 2]) > 1.10:
            factor *= 1.10
        return size*factor/nearest
    for cores, tiers, seed, name in ((blocks, LARGE_TIERS, LARGE_SEED, 'Riven tops'),
                                  (medium, SMALL_TIERS, SMALL_SEED, 'Smaller facets')):
        ranked = sorted(((priority(b), b) for b in cores), key=lambda item:-item[0])
        pieces = (b for weight, b in ranked if weight > 0)
        resolutions = (n for count, n in tiers for _ in range(count))
        dressing = _Batch()
        for i, (b, n) in enumerate(zip(pieces, resolutions)):
            if len(b) == 86 and np.linalg.norm(b.mean(0)[:2]-NW_SPUR) < .45:
                n = min(n+4, 11)
            # Two small tops are just high enough to catch the last
            # sunlight over a larger shadow. Keep the basalt subdued.
            chip = len(b) < 26 and np.min(
                np.linalg.norm(b.mean(0)[:2]-SHOULDER_CHIPS, axis=1)) < .1
            if chip and n == 4:
                n = 5
            _facet(dressing, b, seed+i, n)
            if chip:
                dressing.tints[-1] *= .58
        dressing.finish(name)


def _nearby(occupied, x, y, r):
    if len(occupied) == 0:
        return occupied
    return occupied[(np.abs(occupied[:, 0]-x) < r)&(np.abs(occupied[:, 1]-y) < r), :2]


def _pick(rng, x, y, rad, w, occupied, elongate=1., yaw=0., hero=False):
    """Find a pocket of open silt next to the parent fracture."""
    near = _nearby(occupied, x, y, 3*rad*elongate+2.)
    for attempt in range(36):
        u, v = rng.normal(0, .58, 2).clip(-2., 2.)*rad
        px = x+elongate*u*cos(yaw)-v*sin(yaw)
        py = y+elongate*u*sin(yaw)+v*cos(yaw)
        if not hero and (px-HIT[0])**2+(py-HIT[1])**2 < 8.**2:
            continue
        if len(near) and np.min(np.sum((near-[px, py])**2, axis=1)) < (.6*w)**2:
            continue
        return px, py
    return x, y


def _pockets(occupied):
    """Four separate breakage sites beneath the split. Keep its shadow clear."""
    stones = []
    for i, (a, b, count, anchor, deg, radius) in enumerate(POCKETS):
        batch = _Batch()
        rng = _rng(POCKET_SEED+i)
        x, y = HIT[:2]+[a, b]
        for j in range(count+1):
            w = anchor if j == 0 else rng.uniform(.145, .37)
            for trial in range(35):
                xy = _pick(rng, x, y, radius if j else .12, w, occupied, 1.72, radians(deg), True)
                dx, dy = xy-HIT[:2]
                # Leave room for the offset cheek.
                if ((dx-.55)/1.23)**2+((dy-1.88)/1.10)**2 < 1.02:
                    continue
                if any(hypot(xy[0]-u, xy[1]-v) < (w+t)*.45 for u, v, t in stones):
                    continue
                break
            stones.append((*xy, w))
            _chip(batch, xy, w, SPALL_SEED+40*i+j, n=5 if not j else 2,
                  buried=rng.uniform(.21, .45), height=rng.uniform(.45, .86),
                  shade=rng.uniform(.042, .097))
        batch.finish('Breakage %d'%(i+1))


# Low, flat chips beside the five exposed ledges that pass the window.
# East, north, major axis, long bearing in degrees, loose pieces and fines.
# Keep the bed around the 35 degree stone open.
SPLINTERS = ((573.94, -11.95, .79, 27, 1, 0),
             (563.27, -7.54, 1.06, -73, 3, 2),
             (540.84, 2.45, .94, 69, 2, 0),
             (518.53, 5.51, .73, -27, 1, 1),
             (443.7, -4.63, 1.13, 49, 3, 2))


def _splinters(occupied):
    """Split-off toes below the high side. Keep their undersides in
    contact with the soil, even on a local break in slope."""
    batch = _Batch()
    for i, (x,y,w,angle,n,fines) in enumerate(SPLINTERS):
        rng = _rng(21000+i)
        yaw = radians(angle)
        for j in range(1+n+fines):
            size = w if j==0 else rng.uniform(.37,.64) if j<=n else rng.uniform(.17,.29)
            offset = (0. if j==0 else (1 if j%2 else -1)*(.44+.34*j)*w)
            a = yaw+rng.uniform(-.36,.36)
            xy = _pick(rng, x+cos(a)*offset, y+sin(a)*offset, .23, size, occupied)
            _chip(batch, xy, size, 22000+10*i+j, n=4 if not j else 3 if j<=n else 2,
                  aspect=rng.uniform(.36,.61), height=rng.uniform(.31,.62),
                  yaw=a, dip=rng.uniform(-.46,.18), buried=rng.uniform(.34,.54),
                  shade=rng.uniform(.034,.062), cap=(j==0 and i!=2))
            rock = batch.parts[-1]
            # Re-seat the foot using the actual vertex heights. On a
            # ridge the centre can sit well above one tip of a sliver.
            bottom = rock[:,2]-np.array([base.height(u,v) for u,v in rock[:,:2]])
            rock[:,2] -= max(0., np.quantile(bottom,.18)+.033*size)
    batch.finish('Slivers')


def _tilt_to_toe(batch, x, y, w, i):
    """On a sloping patch the outer piece has pitched forward into the
    angular spall at its foot. Find the direction of local fall on the bed.
    """
    r = .56*w
    down = _unit(np.array([base.height(x-r, y)-base.height(x+r, y),
                         base.height(x, y-r)-base.height(x, y+r)]))
    lower = max(batch.parts, key=lambda p:p[:, :2].mean(0) @ down)
    dip = .206+.089*sin(i*2.5)
    base_pt = lower.mean(0)
    along = (lower[:, :2]-base_pt[:2]) @ down
    up = lower[:, 2]-base_pt[2]
    lower[:, :2] += ((cos(dip)-1.)*along+sin(dip)*up)[:, None]*down
    lower[:, 2] += ((cos(dip)-1.)*up-sin(dip)*along)
    return lower, down


def _brace(batch, lower, down, xy, w):
    """Place the first downhill spall against the slab. A few mm of seat
    avoid coincident faces. Sample the soil again after each trial shift.
    The BVHs are build-time scratch data and never go into the file.
    """
    pts = batch.parts[-1]
    quads = batch.faces[-1]-batch.faces[-1].min()
    index = 0 if lower is batch.parts[0] else 1
    faces = batch.faces[index]
    surface = BVHTree.FromPolygons(lower, faces-faces.min())
    h0 = base.height(*xy)
    def shift(t):
        dx, dy = down*t
        return np.array([dx, dy, base.height(xy[0]+dx, xy[1]+dy)-h0])
    def touches(t):
        return bool(surface.overlap(BVHTree.FromPolygons(pts+shift(t), quads)))
    step = w*.12
    high = w
    low = high-step
    while low > -w*1.2 and not touches(low):
        high = low
        low -= step
    if low <= -w*1.2:
        return
    for trial in range(8):
        mid = .5*(low+high)
        if touches(mid):
            low = mid
        else:
            high = mid
    pts += shift(low-.004)


def _split_groups(occupied):
    """Two complementary pieces of the same local volume, variously tipped."""
    for i, (dx, dy, w, deg, thick, buried) in enumerate(GROUPS):
        rng = _rng(PAIR_SEED+i)
        x, y = X+dx, Y+dy
        yaw = radians(deg)
        batch = _Batch()
        pitch = rng.uniform(-.42, .42)
        aspect = rng.uniform(.68, .94)
        for sign in (-1, 1):
            off = sign*w*(.109 if i in FALLEN else .023)
            dip = pitch
            if i in FALLEN:
                dip += sign*.37
            _chip(batch, (x+off*cos(yaw), y+off*sin(yaw)), w, SLAB_SEED+i, n=11,
                  yaw=yaw, aspect=aspect, height=thick, dip=dip, buried=buried,
                  shade=rng.uniform(.044, .066), half=sign,
                  cap=(i in PALE_CAPS and sign == -1), undercut=(i in UNDERCUT))
        if i in LEANING:
            lower, down = _tilt_to_toe(batch, x, y, w, i)
        # The size belongs to the whole fallen assembly. Keep both halves,
        # the gap and their cant even when one projection is much wider.
        spread = w/np.ptp(np.vstack(batch.parts)[:, :2], axis=0).max()
        pivot = np.array([x, y, base.height(x, y)])
        for part in batch.parts:
            part[:] = pivot+(part-pivot)*spread
        for j in range(PAIR_COMPANIONS + PAIR_CHIPS):
            a = yaw+rng.uniform(-1.36, 1.1)
            r = w*rng.uniform(.49, .97)
            width = rng.uniform(.51, 1.24) if j < PAIR_COMPANIONS else rng.uniform(.105, .38)
            if i in LEANING and j == 0:
                # A small foot of hard rubble stops the forward rotation.
                pts = lower[:, :2]
                dz = lower[:, 2]-np.array([base.height(u, v) for u, v in pts])
                rim = np.argmax(pts @ down-.85*np.abs(dz-.18*width))
                toe = pts[rim]+down*(.24*width)
                p = _pick(rng, *toe, .09, width, occupied)
            else:
                p = _pick(rng, x+cos(a)*r, y+sin(a)*r, .48, width, occupied)
            _chip(batch, p, width, TOE_SEED+20*i+j,
                  n=5 if j < PAIR_COMPANIONS else 2, buried=rng.uniform(.3, .53))
            if i in LEANING and j == 0:
                _brace(batch, lower, down, p, width)
        batch.finish('Broken pair %02d'%(i+1))


def _trains(occupied):
    """Unequal clusters both sides of an interval of open ground."""
    for i, (a, r0, r1, r2, r3, na, nb) in enumerate(TRAINS):
        batch = _Batch()
        rng = _rng(RAY_SEED+i)
        for j in range(na+nb):
            r = rng.uniform(r0, r1) if j < na else rng.uniform(r2, r3)
            x, y = _xy(a+rng.normal(0, 1.13), r)
            width = rng.uniform(.45, 1.49)
            p = _pick(rng, x, y, .97, width, occupied)
            _chip(batch, p, width, RAY_ANCHOR_SEED+i*40+j, n=5, buried=rng.uniform(.28, .48))
        for j in range(TRAIN_CHIPS):
            x, y = _xy(a+rng.normal(0, .92), rng.choice([r1-2, r2+1, r3-3]))
            width = rng.uniform(.14, .4)
            xy = _pick(rng, x, y, 1.4, width, occupied, 1.7, radians(a))
            _chip(batch, xy, width, RAY_CHIP_SEED+i*40+j, n=2)
        batch.finish('Broken train %d'%(i+1))


def _rim(occupied):
    batch = _Batch()
    rng = _rng(LIP_SEED)
    for i, (a, d) in enumerate(RIM):
        x, y = _xy(a, d)
        # Just a few dark nicks on the lit wall.
        width = rng.uniform(1.07, 2.19)
        p = _pick(rng, x, y, .75, width, occupied)
        _chip(batch, p, width, LIP_BLOCK_SEED+i, n=6, yaw=radians(a)+rng.uniform(-1., 1.),
              height=rng.uniform(.53, .92), buried=rng.uniform(.32, .56), shade=.051 if i%3 else .043)
        _chip(batch, (p[0]+width*.42, p[1]+width*.31), rng.uniform(.22, .38), LIP_CHIP_SEED+i, n=2)
    batch.finish('Inner lip')
    fallen = _Batch()
    for i, count in FALLS:
        rng = _rng(FALL_SEED+i)
        a, d = RIM[i]
        # The apron behind the wall is broad. Small loose pieces falling
        # back down the bowl stay close to their source.
        for j in range(count):
            w = rng.uniform(.21, .56)
            t = rng.normal(.17, .74)
            r = d-1.3-abs(rng.normal(0., 3.23))
            _chip(fallen, _xy(a+t, r), w, SCREE_SEED+i*40+j, n=2, buried=rng.uniform(.24, .5),
                  height=rng.uniform(.38, .8), shade=rng.uniform(.042, .069))
    fallen.finish('Scree')


def build():
    """Build once, after MARE. The proxy case has no shared tops to dress."""
    with base.collection('WEST') as col:
        _basalt()
        blocks, medium, occupied = _read_blocks()
        _target(blocks)
        _pockets(occupied)
        _splinters(occupied)
        _split_groups(occupied)
        _trains(occupied)
        _rim(occupied)
        _dress_blocks(blocks, medium)
        count = sum(len(o.data.polygons) for o in col.objects)
        assert count <= FACES_LIMIT, count
