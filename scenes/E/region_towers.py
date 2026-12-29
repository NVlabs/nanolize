"""Flight 376 / NEAR. A single broken convective column.

The density and the optical depths are calculated once, in earth coordinates.
The packed image is a stack of horizontal slices of that 3D data. Geometry Nodes
reconstitutes the actual grids. base.field supplies the light and time at each
sample. No cache, Python or frame ordering dependencies on the farm.

Start with column(), crown(), heads() and ribs() for a different profile.
crown_flow() shapes the two teeth after the large eddies. FRESH and DRY
control the last small ridges and cavities on the rising face, and shreds()
the filaments in the air around them. The front travels because the parent
moves. Leave time and translation to base. All randomness is local to the
bake and each rerun starts from the seeds below.
"""
import bpy
import numpy as np
import base

SEED = 376510
BILLOW_SEED = SEED + 2
TRAIL_SEED = SEED + 13
N_HEADS, N_RIBS, N_FOLDS = 3, 7, 3
N_COVES, N_FRAYS, N_PUFFS = 4, 5, 4
N_TATTERS, N_KNOTS, N_FRINGES = 5, 5, 2
N_WISPS, N_STRANDS = 16, 5
N_BROKEN, N_TIPS, N_ROLLS = 4, 3, 18
BILLOWS = ((214, 123), (131, 266), (76, 590))  # mean radius in m, count
# Centre E, N, ASL, half axes and horizontal shear of the young boils.
CAP_ROLLS = (
    (-996., 118., 9656., 120., 150., 107., .24),
    (-1088., 52., 9640., 79., 94., 89., .07),
    (-917., -345., 9700., 117., 101., 96., -.28),
    (-810., -387., 9752., 100., 101., 126., .21),
    (-566., 218., 9811., 78., 126., 112., .31),
    (-450., 151., 9656., 82., 112., 83., .24),
    (-352., 133., 9560., 100., 121., 97., .08),
    (-450., -104., 9673., 90., 162., 135., -.15),
)
# (east, north, ASL, three radii, rise in metres). Unequal surges below
# the summit. Smaller returning rolls follow each one around its rim.
SURGE_SEED = SEED + 77
SURGES = (
    (-1259, -437, 8907, 223, 174, 261, 116),
    (-977, -512, 9088, 112, 203, 214, -137),
    (-655, -438, 9185, 191, 164, 205, 128),
    (-258, -538, 9331, 157, 227, 187, 115),
    (2, -71, 9335, 113, 180, 123, -27),
    (-212, -1385, 8649, 211, 288, 227, 232),
    (218, -1109, 8644, 210, 308, 261, -172),
    (417, -1099, 8462, 182, 266, 251, 209),
    (829, 478, 8021, 140, 232, 253, 210),
    (1586, 543, 7780, 179, 228, 245, 279),
    (1722, 413, 7506, 161, 215, 227, -253),
    (1970, -325, 7262, 175, 151, 190, 190),
    (-518, -1128, 8446, 129, 205, 171, -62),
    (-972, -559, 9122, 157, 146, 104, 117),
)
COARSE = 143
GRID = 256                 # even perfect square, 16 x 16 tiles in the bake
EXTENT = 6260.0            # in metres
EXTINCTION = .06          # peak m^-1 before sub-grid erosion
BOUNCES = 4                # build-time diffusion passes
VOLUME_STEP = 1.32
CREST_TINT = (2.544, 2.161, 1.704)
CREST_POWER = 1.519
SKY_TINT = (.763, .946, 1.277)
NIGHT_TINT = (1., .948, .981)
CURL_VELOCITY = (-1.15, -.22, .49)
CAP_VELOCITY = (-3.82, -.85, 4.18)
PFX = 'TOWERS_'
LIGHT, SHADE = PFX+'Light', PFX+'Sky'


def column(s):
    # Centres in metres east and north from NEAR, height in metres ASL.
    s(125, 170, 5920, 1550, 1590, 1960, tilt=-.22)
    s(-310, 370, 7190, 1430, 1420, 1610, tilt=-.23)
    s(-670, 380, 7820, 1000, 955, 1410, tilt=-.18)


def foot(s):
    # Sheared foot rising slightly towards the east.
    s(245, -90, 4690, 2220, 2040, 540, slope=.074)
    s(-1170, 1080, 5060, 1340, 990, 590, slope=.13)


def crown(s):
    s(-824, 70, 8490, 703, 704, 861, tilt=.073)
    s(-829, -85, 9420, 306, 392, 627, tilt=.16)
    s(-1280, -207, 8940, 324, 456, 417)
    s(-309, 128, 9010, 273, 366, 475, tilt=.22)
    s(-594, -165, 9130, 395, 441, 482, tilt=-.09)
    s(-426, 100, 9640, 133, 513, 357, cut=True)


def heads(s):
    # Three subsidiary updraughts, descending unevenly eastward.
    lobes = [(-1520, 468, 7650, 693, 698, 920),
             (141, -879, 7760, 520, 500, 965),
             (1130, 618, 7040, 495, 749, 1240)]
    for p in lobes[:N_HEADS]:
        s(*p, tilt=-.09)


def ribs(s):
    ridges = [(-2110, 910, 8040, 258, 325, 567),
              (-1490, -239, 8010, 464, 466, 742),
              (-553, -668, 7370, 521, 590, 1000),
              (502, -1032, 7950, 332, 392, 401),
              (902, -304, 6560, 481, 522, 564),
              (1459, 318, 6245, 428, 625, 892),
              (-1310, -904, 6270, 530, 664, 1150)]
    for p in ridges[:N_RIBS]:
        s(*p, tilt=.12)


def folds(s):
    parts = [(-1510, -548, 5890, 664, 630, 1040),
             (110, -1425, 5820, 847, 531, 950),
             (1290, -685, 5250, 676, 990, 680)]
    for p in parts[:N_FOLDS]:
        s(*p, tilt=.27)


def coves(s):
    # Inlets of dry air between the fingers on the near face.
    parts = [(-947, -686, 7310, 236, 419, 682),
             (392, -259, 7720, 312, 316, 790),
             (-2015, 273, 7820, 445, 548, 421),
             (1090, -1350, 6140, 361, 445, 453)]
    for p in parts[:N_COVES]:
        s(*p, cut=True)


def streamers(s):
    parts = [(-2220, 498, 7410, 428, 220, 342),
             (-2040, -290, 5710, 693, 484, 249),
             (-710, -1460, 6660, 807, 291, 381),
             (1220, -570, 7230, 523, 409, 192),
             (1930, 420, 5340, 589, 633, 360)]
    for p in parts[:N_FRAYS]:
        s(*p, slope=.24)


def tatters(s):
    parts = [(-2370, 395, 7260, 268, 167, 127),
             (-2390, -610, 5540, 528, 303, 142),
             (-1340, -1530, 6710, 534, 154, 183),
             (1790, -429, 7300, 313, 220, 138),
             (2350, 490, 5200, 408, 354, 119)]
    for p in parts[:N_TATTERS]:
        s(*p, slope=.19)


def breaking_edges(s):
    # Last attachments to the body. The one in the north-east has already separated.
    parts = [(-2615, 438, 7640, 182, 175, 174),
             (-2220, -970, 6070, 291, 268, 204),
             (2130, 1400, 6160, 250, 215, 209),
             (2190, -1245, 4970, 424, 370, 189)]
    for p in parts[:N_BROKEN]:
        s(*p, slope=.18)


def fray_tips(s):
    parts = [(-2650, 66, 7540, 125, 118, 92),
             (-2510, -1100, 6220, 151, 146, 147),
             (2510, 1520, 6140, 147, 137, 163)]
    for p in parts[:N_TIPS]:
        s(*p, slope=.18)


def fringes(s):
    rims = [(-2095, 912, 7970, 342, 314, 387, -.27),
            (1426, 398, 7675, 249, 388, 417, -.31)]
    for *p, tilt in rims[:N_FRINGES]:
        s(*p, tilt=tilt)
    # Translucent opening and two eroded undercuts.
    s(-2190, 683, 7880, 157, 892, 230, cut=True)
    s(-2030, 425, 6870, 462, 705, 275, cut=True)
    s(1710, 50, 6060, 530, 380, 260, cut=True)


def rescale(a, n):
    """Separable, smoothed interpolation between two cubic grids."""
    u = np.linspace(0, a.shape[0]-1.0001, n, dtype='f')
    i = u.astype('i')
    t = u-i.astype('f')
    t = t*t*(3-2*t)
    # Start with the least contiguous gather while the arrays are small.
    for axis in (2, 1, 0):
        w = t.reshape(tuple(n if m == axis else 1 for m in range(3)))
        left = np.take(a, i, axis)
        right = np.take(a, i+1, axis)
        left *= (1-w)
        right *= w
        left += right
        a = left
    return a


def smooth(a, lo, hi):
    t = np.clip((a-lo)/(hi-lo), 0, 1)
    return t*t*(3-2*t)


def shape(n, xyz):
    """Union of softly joined growth regions, then subtract the coves."""
    # All work arrays are in z, y, x order, x fastest.
    x, y, z = xyz
    d = np.full((n, n, n), -2400., dtype='f')

    def lump(cx, cy, cz, rx, ry, rz, tilt=0., slope=0., cut=False):
        w = min(rx, ry, rz)
        k = min(150., .30*w)
        i, j, l = [np.searchsorted(v, (c-r*1.4-350, c+r*1.4+350))
                   for v, c, r in zip(xyz, (cx, cy, cz), (rx, ry, rz))]
        dx, dy, dz = x[slice(*i)]-cx, y[None, slice(*j), None]-cy, z[slice(*l), None, None]-cz
        sdf = w*(1.-np.sqrt(((dx-tilt*dz)/rx)**2 + (dy/ry)**2 + ((dz-slope*dx)/rz)**2))
        old = d[slice(*l), slice(*j), slice(*i)]
        other = -old if cut else old
        blend = np.maximum(0, k-np.abs(sdf-other))
        old[:] = (-1 if cut else 1)*(np.maximum(other, sdf)+blend*blend*(.25/k))
    for fn in (column, foot, crown, heads, ribs, folds, coves, streamers, tatters, breaking_edges, fray_tips, fringes):
        fn(lump)
    return d


def billows(d, axes, seed):
    """Entrain smaller air pockets on existing rising faces, from large to small."""
    rng = np.random.default_rng(seed)
    x, y, z = axes
    for mean, count in BILLOWS:
        options = np.flatnonzero((d > .13*mean) & (d < .44*mean) &
                                 (z[:, None, None] > 6150) & (z[:, None, None] < 9980))
        picked = rng.choice(options, count, replace=False)
        for k, j, i in zip(*np.unravel_index(picked, d.shape)):
            r = mean*rng.uniform(.65, 1.27)
            a, b, c = r*rng.uniform(.71, 1.24, 3)
            w = min(a, b, c)
            cx, cy, cz = x[i], y[j], z[k]
            xs, ys, zs = (slice(*np.searchsorted(v, (q-1.55*u, q+1.55*u))) for v, q, u in
                          zip(axes, (cx, cy, cz), (a, b, c)))
            dist = ((x[xs]-cx)/a)**2+((y[None, ys, None]-cy)/b)**2+((z[zs, None, None]-cz)/c)**2
            bump = w*(1.-np.sqrt(dist))
            prev = d[zs, ys, xs]
            prev[:] = np.maximum(prev, bump)+np.maximum(0., .22*w-np.abs(prev-bump))**2/(.88*w)


def advect(grid, flow):
    """Move a scalar field by one step through a vector field, in cells."""
    n = len(grid)
    out = np.empty_like(grid)
    line = np.arange(n, dtype='f')
    # Work in slabs so even the finest lattice doesn't cost 8 more grids.
    for a in range(0, n, 4):
        p = slice(a, a+4)
        offset = 0
        frac = []
        for step, loc, disp in zip((1, n, n*n), (line, line[None, :, None], line[p, None, None]), flow):
            q = np.clip(loc+disp[p], 0, n-1.001)
            baseidx = q.astype('i')
            offset = offset+step*baseidx
            frac.append(q-baseidx.astype('f'))
        x, y, z = frac

        def sample(o):
            return grid.take(offset+o)

        def two(o):
            return (1-x)*sample(o) + x*sample(o+1)

        def four(o):
            return (1-y)*two(o) + y*two(o+n)
        out[p] = (1-z)*four(0)+z*four(n*n)
    return out


def detached(layer, axes):
    """Torn puffs in the wind below the rising core, plus small strays."""
    # The original north-east puff is already separate after advection.
    puffs = [(-2420, -955, 7825, 271, 152, 143, .36),
             (-1730, -1750, 8510, 269, 180, 114, .209),
             (2197, 790, 7275, 196, 134, 119, .104)]
    knots = [(-2540, -1306, 7695, 142, 116, 93, .23),
             (-2215, -1462, 8180, 121, 107, 89, .27),
             (2480, 538, 7140, 143, 83, 61, .047),
             (-2448, -873, 8366, 239, 113, 81, .072, (-.82, -.72, .21)),
             (1975, 478, 7772, 157, 93, 84, .042, (.63, -.53, -.38))]
    x, y, z = axes
    parts = puffs[:max(0, N_PUFFS-1)] + knots[:N_KNOTS]
    for cx, cy, cz, a, b, c, amount, *curve in parts:
        i, j, k = (slice(*np.searchsorted(v, (p-1.7*r, p+1.7*r)))
                   for v, p, r in zip(axes, (cx, cy, cz), (a, b, c)))
        u = (x[i]-cx)/a
        v = (y[None, j, None]-cy)/b
        h = (z[k, None, None]-cz)/c
        # The downwind ends thin faster. The eastern shoulder has
        # quite different shear from the western face.
        bow = (-.54*u + .46*u*u) if cx > 0 else .32*u
        # The higher two fragments were lifted by the return flow.
        # Both spill at their outer edges before the gust breaks them up.
        if curve:
            slope, bend, cross = curve[0]
            bow = slope*u + bend*u*u + cross*v
        q = u*u+(v+.15*u)**2+((h-bow)*(1.-.17*u))**2
        layer[k, j, i] += amount*smooth(q, 1.65, .10)**1.62


def shreds(n, axes):
    """Tendrils shed from the two shoulders and thinning in shear."""
    x, y, z = axes
    layer = np.zeros((n, n, n), dtype='f')
    # Attached end, width, length and shear of the receding tail.
    wisps = [(-1030, -382, 9170, 173, 1185, -285, 137, .113),
             (-2060, 211, 8570, 163, 1019, -677, 377, .070),
             (-1367, -1212, 6420, 173, 1270, -425, -520, .070),
             (-1470, -628, 5520, 271, 1640, 131, 467, .040),
             (1370, 600, 7900, 167, 893, 162, 863, .067),
             (2470, 836, 7180, 133, 865, -117, 574, .143),
             (2495, 605, 7145, 124, 880, -390, 15, .057),
             # Thinning towards the west over the lee cleft.
             (-1128, -157, 9484, 114, 757, 106, 223, .098),
             (-1434, -303, 9363, 79, 791, -258, -142, .079),
             # Two loose curls over the hollow of the sunward face.
             (679, 343, 9207, 84, 544, -405, 161, .016),
             (541, 377, 9105, 97, 562, 350, -375, .023),
             # Older, lower vapour torn off in small trailing sheets
             (-1650, -1190, 8374, 161, 1047, 283, -116, .095),
             (-648, -843, 8542, 147, 907, -381, -249, .128, (.47, -.24)),
             (2023, 688, 7665, 114, 685, -212, -237, .051),
             # A loose veil spills from the near ridge into the blue cleft.
             (-813, -891, 8651, 139, 726, -223, -341, .033, (.58, -.31)),
             (-1087, -1241, 7867, 158, 778, 422, 231, .061, (-.51, .22))]
    gen = np.random.default_rng(TRAIL_SEED)
    for cx, cy, cz, r, l, a, b, strength, *bend in wisps[:N_WISPS]:
        i, j, k = (slice(*np.searchsorted(v, (lo, hi))) for v, lo, hi in
                   ((x, cx-l, cx+.52*r), (y, cy-2*r+min(0, a), cy+2*r+max(0, a)),
                    (z, cz-2*r+min(0, b), cz+2*r+max(0, b))))
        p = np.clip((cx-x[i])/l, 0., 1.)
        scale = (1.-.55*p)
        yy = y[None, j, None]-cy-a*p
        zz = z[k, None, None]-cz-b*p
        # Turn the ribbon in the shadow back up under the overhang.
        # The upper end rises along the column, the loose part drops.
        if bend:
            rise, fall = bend[0]
            zz = zz+r*(rise*np.sin(p*7.1)+fall*np.sin(p*11.4))
        for _ in range(N_STRANDS):
            phase = gen.random()*6.28
            run = np.sin(4.7*p+phase)
            wz = zz-r*(.59*run + gen.uniform(-.40, .35))
            wy = yy-r*(.51*np.sin(8*p+phase)+gen.uniform(-.53, .55))
            q = (wz/(r*scale*.44))**2+(wy/(r*scale*.68))**2
            tail = smooth(p, .996, .41)*smooth(x[i], cx+.42*r, cx-r)
            layer[k, j, i] += strength*tail*np.maximum(1.-q, 0.)**2
    detached(layer, axes)
    return layer



def surges():
    """Plumes fan out over the lip then turn back into the sides."""
    rand = np.random.default_rng(SURGE_SEED)
    for cx, cy, cz, a, b, c, speed in SURGES:
        yield cx, cy, cz, a, b, c, speed
        phase = rand.uniform(-2.8, -.3)
        for width, n in ((.53, 5), (.32, 8)):
            for _ in range(n):
                angle = phase+rand.normal(0., 1.)
                rim = rand.uniform(.46, .94)
                x = cx+rim*a*np.cos(angle)
                y = cy+rim*b*np.sin(angle)
                z = cz+c*rand.uniform(-.26, .83)
                radius = min(a,b,c)*width*rand.uniform(.81, 1.3)
                scale = rand.uniform(.74, 1.26, 3)*radius
                yield x, y, z, *scale, rand.choice((-1., 1.))*radius*rand.uniform(.83, 1.48)


def rolling_edges(flow, x, y, z, extent):
    """Narrow thermals rise, then roll back over the sides of the updraught."""
    rolls = [
        # Fork and a young tongue curling towards the aircraft.
        (-672, -296, 9720, 157, 194, 164, 172),
        (-373, -51, 9792, 194, 293, 249, -205),
        (-496, -107, 9726, 140, 162, 205, -94),
        (-639, 392, 9860, 149, 165, 129, -104),
        (-954, 108, 9660, 118, 117, 157, -103),
        (-791, -408, 9751, 151, 126, 147, 103),
        (-866, -312, 9510, 171, 184, 155, 139),
        # Older eastern tooth and leaning front.
        (33, -367, 9410, 165, 251, 186, 127),
        (-255, -500, 9335, 160, 143, 226, 158),
        (196, 168, 9447, 181, 241, 210, 105),
        (94, -43, 8990, 170, 221, 212, -156),
        # Small shoulder over the eroded western skirt.
        (-1372, -512, 9120, 175, 172, 193, 129),
        (-2440, 640, 8520, 194, 342, 241, -143),
        # The long draping fold in front of the column.
        (342, -1065, 8500, 167, 271, 225, 160),
        (626, -1107, 8210, 142, 282, 220, -165),
        (818, -1130, 8150, 153, 152, 131, 161),
        (1004, -998, 8100, 221, 392, 267, -226),
        (532, -1002, 8134, 213, 224, 207, 159),
    ]
    for cx, cy, cz, a, b, c, speed in rolls[:N_ROLLS]+list(surges()):
        i, j, k = (slice(*np.searchsorted(v, (p-2.5*r, p+2.5*r)))
                   for v, p, r in zip((x, y, z), (cx, cy, cz), (a, b, c)))
        u = (x[i]-cx)/a
        v = (y[None, j, None]-cy)/b
        h = (z[k, None, None]-cz)/c
        q = u*u + v*v
        rise = np.exp(-q-h*h)*(speed*(len(x)-1)/extent)
        flow[0][k, j, i] -= rise*u*h*(a/c)
        flow[1][k, j, i] -= rise*v*h*(b/c)
        flow[2][k, j, i] -= rise*(1.-q)


def crown_flow(d, flow, x, y, z, extent):
    """Form the fork on the western shoulder in the final advection pass."""
    n = len(d)
    # A single narrow overshoot. Keep the adjacent older scallop lower.
    tower = np.exp(-((x+737)/179)**2-((y[:, None]+50)/454)**2)
    dip = np.exp(-((x+43)/380)**2-((y[:, None]-155)/592)**2)
    flow[2] += (smooth(z[:, None, None], 8810, 9850)*(83.*dip-124.*tower))*((n-1)/extent)
    crest = smooth(z[:, None, None], 9010, 9950)
    flow[0] -= crest*(185.*(n-1)/extent)*smooth(x, 115., -514.)
    # Dry westerly bite under the smaller tooth.
    scallop = np.exp(-((x-55)/215.)**2-((z[:, None, None]-9150)/264.)**2)
    flow[0] += scallop*((n-1)*103./extent)
    # A cleft where the two growing cauliflower ridges meet high up.
    high = smooth(z[:, None, None], 9230., 9780.)
    lee = np.exp(-((x+485.)/139.)**2)
    flow[2] += (high*lee)*(146.*(n-1)/extent)
    flow[0] -= high*((z[:, None, None]-9550.)*.052*(n-1)/extent)
    # Keep the second summit low, without a clean gap in the fork.
    young = np.exp(-((x+303.)/178.)**2-((y[:, None]-45.)/325.)**2)
    flow[0] += high*young*(126.*(n-1)/extent)
    flow[2] += high*young*(71.*(n-1)/extent)
    # Shred the western shelf. Only the loose outside of the fold
    # blows away, into a wisp above the cut in the veil.
    gust = smooth(x, -2240., -2730.)*np.exp(-((y[:, None]-635.)/515.)**2)
    shear = np.exp(-((z[:, None, None]-8523.)/143.)**2)*gust
    flow[0] += shear*(141.*(n-1)/extent)
    flow[2] -= shear*(76.*(n-1)/extent)
    d = advect(d, flow)
    wake = flow[0]+.3*flow[2]
    a = (x+675.)/108.
    b2 = (y[:, None]-72.)/176.
    # Off-axis budding tooth, its edge opened up by the same entrainment.
    bud = 155.-141.*np.sqrt(a*a+b2*b2+((z[:, None, None]-9848.)/233.)**2)
    d = np.maximum(d, bud+wake*22.)
    return rising_cap(d, flow, x, y, z)


def rising_cap(d, flow, x, y, z):
    """A slanting line of dry air breaks into the young western updraught."""
    i = slice(*np.searchsorted(x, (-1680., 110.)))
    j = slice(*np.searchsorted(y, (-1210., 1310.)))
    k = slice(np.searchsorted(z, 8970.), None)
    section = k, j, i
    u = x[i] + flow[0][section]*7.
    v = y[None, j, None] + flow[1][section]*15.
    h = z[k, None, None] + flow[2][section]*8.
    edge = d[section]
    # Lower the outside arc of the head where sinking air enters it.
    lip = u+944.-.10*v-.12*(h-9790.)
    edge -= 129.*np.exp(-(lip/98.)**2-((h+.23*v-9870.)/135.)**2-(v/567.)**2)
    # Broken clumps rise on the sheltered side behind the notch.
    for cx,cy,cz,a,b,c,shear in CAP_ROLLS:
        dist = ((u-cx-shear*(h-cz))/a)**2 + ((v-cy)/b)**2 + ((h-cz)/c)**2
        bulge = min(a,b,c)*(1.-np.sqrt(dist))
        np.maximum(edge, bulge, out=edge)
    # Some air spills forward into the folds below.
    fold = ((u+687.+.42*(h-9705.)+.18*(v+270.))/99.)**2
    edge -= 103.*np.exp(-fold-((h-9680.)/181.)**2-((v+307.)/157.)**2)
    return d


# Overturns and entrainment on the rising face. Each parcel has a centre
# (east/north of NEAR, height ASL in m), three radii, two lean slopes and
# a count of smaller eddies spilling over the lip.
FRESH = (
    # first summit, at the head of the new column
    (-702, -292, 9672, 144, 229, 211, .32, .22, 4),
    (-1097, -201, 9524, 117, 178, 181, -.21, -.26, 6),
    # old summit, a little behind it and overhanging the sunward face
    (-185, 46, 9520, 127, 152, 201, -.39, -.16, 5),
    (128, 96, 9394, 138, 157, 112, .28, .12, 3),
    # short-lived shoulders on the camera side of the head
    (-495, -603, 9245, 142, 188, 214, -.23, -.33, 5),
    (-729, -687, 9084, 104, 155, 134, .36, -.12, 3),
    (-1305, -551, 8857, 189, 181, 237, -.17, -.20, 6),
    (-1602, -523, 8970, 120, 98, 163, -.19, .08, 3),
    # entrainment in the shadow of the ledge
    (-886, -749, 8444, 139, 203, 209, .51, .28, 4),
    (-1135, -761, 8137, 183, 186, 127, .42, -.11, 2),
    # a nearer fold at the base
    (207, -1361, 8560, 199, 178, 239, .22, -.10, 6),
    (411, -1496, 8492, 105, 121, 157, -.13, -.31, 3),
    (820, -1051, 8080, 142, 154, 248, -.21, -.17, 5),
    # a curl fraying into the narrow return below the trough
    (106, 563, 8684, 163, 209, 141, .42, -.35, 4),
    (279, 337, 8612, 118, 163, 117, -.27, .17, 3),
    # fragmented smaller heads breaking through the older folds
    (-1868, -1201, 8282, 128, 183, 182, -.29, -.18, 3),
    (-2059, -864, 7920, 147, 172, 146, -.47, .28, 4),
    (1678, 461, 7727, 189, 204, 170, -.16, -.25, 4),
    (1021, 533, 8115, 152, 181, 197, .26, .18, 5),
    # The eastern tooth is breaking down from behind.
    (72, -29, 9441, 106, 137, 94, -.41, .33, 5),
    # Smaller uprushes crossing the shaded channel below the lip.
    (-1061, -764, 8464, 118, 131, 143, .62, -.26, 5),
    (-827, -733, 8674, 115, 116, 154, -.38, -.21, 3),
    (-1121, -1059, 7808, 186, 230, 277, .53, .11, 5),
    (-1243, -907, 7961, 164, 167, 159, -.43, .23, 4),
    (-742, -1202, 7600, 133, 157, 274, .62, -.41, 5),
    # New growth on the sunward side of the split cap.
    (-592, -343, 9812, 115, 165, 172, .28, .15, 5),
)
# Narrow returns between the new rolls. These open on the outside only.
DRY = (
    (-402, 116, 9840, 110, 844, 234, .28, -.2),
    (-918, -350, 9617, 117, 288, 143, .25, .21),
    (-223, -76, 9330, 127, 334, 92, .24, -.18),
    (-555, -558, 8995, 138, 197, 113, .39, .24),
    (229, 398, 9066, 334, 453, 156, -.67, .23),
    (258, 761, 8528, 140, 461, 115, .34, .56),
    (-1277, -678, 8690, 191, 251, 93, -.72, .44),
    (5, -1343, 8580, 162, 232, 91, .59, .45),
    (544, -1290, 8373, 113, 266, 190, -.34, .34),
    (-958, -922, 8318, 133, 229, 104, .58, .28),
    (-1863, -997, 7835, 180, 446, 117, .32, -.10),
    (1754, 518, 7612, 178, 308, 95, -.31, -.23),
    (1121, 211, 7939, 153, 435, 148, .45, .13),
    (171, -9, 9555, 95, 296, 128, -.43, .15),
    (287, 128, 9486, 102, 219, 146, -.37, -.27),
    (-1120, -825, 8570, 87, 193, 114, .47, -.31),
    (-1159, -1007, 7974, 91, 280, 111, -.30, .41),
    (-738, -324, 9887, 78, 233, 101, .61, .18),
    (-532, -503, 9641, 93, 154, 109, .39, -.34),
)


def overturn(d, axes, flow):
    """Upwelling air wrinkles and sheds small rolls along its outside edge."""
    x, y, z = axes
    gen = np.random.default_rng(SEED + 37)

    def eddy(cx, cy, cz, a, b, c, lean, sway, cut=False):
        width = min(a, b, c)
        i, j, k = (slice(*np.searchsorted(v, (p-r-95., p+r+95.))) for v, p, r in zip(
                    axes, (cx,cy,cz), (a+abs(c*lean), b+abs(c*sway), c)))
        area = k, j, i
        # The new lobes grow through the same sheared air as the old ones.
        h = z[k,None,None]-cz+18.*np.tanh(flow[2][area]*.56)
        u = x[i]-cx-lean*h+34.*np.tanh(flow[0][area]*.31)
        v = y[None,j,None]-cy-sway*h+22.*np.tanh(flow[1][area]*.43)
        field = width*(1.-np.sqrt((u/a)**2+(v/b)**2+(h/c)**2))
        target = d[area]
        if cut:
            np.minimum(target, -field, out=target)
        else:
            np.maximum(target, field, out=target)

    for cx, cy, cz, a, b, c, lean, sway, count in FRESH:
        eddy(cx, cy, cz, a, b, c, lean, sway)
        for _ in range(count):
            angle = gen.uniform(-3.22, .53)
            h = gen.uniform(-.27,.96)
            shoulder = gen.uniform(.73,1.1)*np.sqrt(1.-h*h)
            dx = a*np.cos(angle)*shoulder
            dy = b*np.sin(angle)*shoulder
            px, py, pz = cx+dx+c*h*lean, cy+dy+c*h*sway, cz+c*h
            radius = gen.uniform(.32,.73)*min(a,b,c)
            size = radius*gen.uniform(.76,1.27,3)
            eddy(px, py, pz, *size, dx*.002, dy*.002)
            # A fragment of the lip curls over on its way into dry air.
            if radius > 55.:
                for _ in range(gen.integers(2,6)):
                    u = gen.normal(size=3)
                    u[1] -= .55
                    u[2] += .42
                    pos = (px,py,pz) + u*size*(gen.uniform(.74,1.13)/np.linalg.norm(u))
                    radii = size*gen.uniform(.30,.64,3)
                    eddy(*pos, *radii, dx*.004, dy*.004)
    for part in DRY:
        eddy(*part, cut=True)


def condense(d, patches, filaments, old, x, y, z, curve, b, t):
    """Convert growth distance to droplet density and cut back two folds."""
    steep = (1.-old)*np.clip(.84-1.45*patches, .14, 1.)
    # Overshoots have a narrow layer of condensation. Air lifted on the
    # outside of the same roll is mixing out and has a much softer margin.
    rho = smooth(d, -29.-32.*old+19.*steep, 60.+201.*old-31.*steep)**1.72
    rho *= smooth(z+curve, b, b+705)*smooth(z+curve, t, t-76)
    rho *= .032+.968*smooth(z, 5440, 8880)
    # The undiluted tongue breaks up in the dry air underneath the ridge.
    inward = ((x-999.)/326.)**2+((y[:, None]+1017.)/469.)**2+((z-8130.)/358.)**2
    rho *= .07+.93*smooth(inward, .25, 2.2)
    rho *= .63+.37*steep
    # The oldest scallop admits a wedge of unsaturated air from above.
    # Keep a transparent trail along its edge as it unravels.
    mix = smooth(x+.31*(z-9420.)+86.*patches, 137., 310.)*smooth(z, 9100., 9380.)
    rho *= 1.-.987*mix
    # Leave the drawn-out outer lip thin and intermittent as it slips
    # into dry air. The filaments stay in front of it.
    west = smooth(x, -2260., -2760.)*smooth(z, 7700., 8370.)
    rho *= 1.-west*np.clip(.947+patches*.4, .63, .986)
    # The old, low wisp hangs further back. Dry air has stripped away
    # its outer end. Leave a gap under the new rising curl.
    east = smooth(x, 1630., 2050.)*smooth(y[:, None], 837., 1240.)
    rho *= 1.-east*smooth(z, 6960., 6360.)*np.clip(.55+.56*patches, .3, .919)
    gap = ((x-1900.)/231.)**2 + ((z-7380.+.38*(x-1820.))/189.)**2
    rho *= 1.-.963*np.exp(-gap)*smooth(y[:, None], 112., 522.)
    outer = smooth(x, 1680., 2120.)*smooth(z, 6780., 7130.)*smooth(y[:, None], 118., 462.)
    draw = smooth(patches, -.126, .28)
    rho += (.63+outer*(1.13*draw-.26))*filaments
    # Dry air has penetrated the veil along a narrow meandering course.
    # Leave the last vapour in the throat.
    cross = x+2370.+.33*(y[:, None]-665.)
    stream = z-8412.+.29*(y[:, None]-665.)+67.*patches
    roll = stream-.23*cross+.0024*cross*cross
    pocket = ((cross+.13*stream)/171.)**2+(roll/78.)**2
    lip = ((cross+94.)/208.)**2+((stream-.24*cross-107.)/86.)**2
    dry = np.minimum(lip, pocket)+1.25*patches
    rho *= .111+.889*smooth(dry, .11, 2.80)
    return rho


def evaporate(air, filaments, heights):
    """Thin little drops detached from the circulating vapour at the crest.

    The dry upper air can disperse small, isolated knots quickly. Use a
    local average over about 120 metres to distinguish them from the edges
    of much denser bodies and leave the suspended filaments alone.
    """
    mean = air
    for axis in (0, 1, 2):
        mean = .2*(mean + np.roll(mean, -1, axis) + np.roll(mean, 1, axis)
                   + np.roll(mean, -2, axis) + np.roll(mean, 2, axis))
    dilute = smooth(mean, .042, .009)*smooth(heights[:, None, None], 8620., 9060.)
    air -= .972*dilute*np.maximum(air-.63*filaments, 0.)


def density(n, anchor, extent):
    x0, y0, b, t, rx, ry = anchor
    z0 = .5*(b+t)

    def axes(m):
        p = np.linspace(-extent/2, extent/2, m, dtype='f')
        return p*(rx/3080), p*(ry/2910), p+z0

    rand = np.random.default_rng(SEED)

    def noise(m, scales):
        level = np.zeros((m, m, m), dtype='f')
        for k, amount in scales:
            level += amount * rescale(rand.standard_normal((k, k, k), dtype='f'), m)
        return level

    # Updraughts roll at their edges. Fold one field through a finer one so
    # that the smaller curls follow the big ones in the silhouette too.
    m = COARSE
    d = shape(m, axes(m))
    d += noise(m, [(11, 77.), (24, 38.)])
    d = advect(d, [noise(m, [(9, 100.), (19, 64.), (39, 38.)])*((m-1)/extent) for _ in range(3)])
    billows(d, axes(m), BILLOW_SEED)
    d = rescale(d, n)
    x, y, z = axes(n)
    old = 1.-smooth(z[:, None, None], 6250, 9170)
    patches = noise(n, [(16, .24), (38, .16)])
    torn = (.73+.38*old)*np.clip(.95+patches*1.53, .45, 1.78)
    # Less entrainment on the sheltered low shelf.
    torn += smooth(z[:, None, None], 7090, 5650)*(1.15*np.clip(1.+patches, .48, 1.58)-torn)
    d += noise(n, [(43, 33.), (79, 22.)])*torn
    flow = [noise(n, [(61, 31.), (122, 18.)])*((n-1)/extent)*torn for _ in range(3)]
    # Include the change of altitude over the curved footprint.
    curve = (x*x+2*x0*x+y[:, None]*y[:, None]+2*y0*y[:, None])/(2*(base.R+z0))
    flow[2] += curve*((n-1)/extent)
    rolling_edges(flow, x, y, z, extent)
    d = crown_flow(d, flow, x, y, z, extent)
    overturn(d, (x, y, z), flow)
    # Freshly expanding faces keep some uninterrupted bright planes.
    # The tips disintegrate more rapidly where the wind has torn the edge.
    detail = noise(n, [(164, 17.), (228, 11.)])
    d += detail*torn*(.73+.31*smooth(torn, .46, 1.08))
    del detail
    # The curled leading edge admits a tongue of dry air just
    # above the tail. Some of the older vapour still drifts past it.
    inlet = ((x-1760.)/222.)**2 + ((z[:, None, None]-7500.+.18*(x-1710.))/132.)**2
    d -= 204.*np.exp(-inlet)*smooth(y[:, None], 39., 370.)
    # Dry pocket between the rising head and old western fringe.
    cleft = ((x+1420.)/224.)**2 + ((z[:, None, None]-9600.)/212.)**2
    d -= 78.*np.exp(-cleft)
    # Dry notch where the lower lip turns back into the deep gully.
    crest = ((x+655.)/153.)**2 + ((y[:, None]+910.)/196.)**2
    d -= 66.*np.exp(-crest-((z[:, None, None]-8400.)/170.)**2)
    # This turbulence also peels the outer film under the cap.
    curl = ((x+841.)/141.)**2 + ((y[:, None]+502.)/124.)**2
    d -= 76.*np.exp(-curl-((z[:, None, None]-9660.)/134.)**2)
    del torn
    filaments = shreds(n, (x, y, z))
    for i in range(3):
        flow[i] = flow[i]*1.35+noise(n, [(44, 38.)])*((n-1)/extent)
    # Shear the little detached plume and its trailing ends together.
    edge = smooth(x, 1770., 2110.)*smooth(y[:, None], 160., 560.)
    w = smooth(z[:, None, None], 6680., 7080.)*edge
    flow[0] *= 1.+.37*w
    flow[1] *= 1.+.29*w
    flow[2] *= 1.+.59*w
    filaments = advect(filaments, flow)
    del flow
    # The final layer needs several scratch arrays, so work in small slabs.
    for j in range(0, n, 12):
        slab = slice(j, j+12)
        d[slab] = condense(d[slab], patches[slab], filaments[slab], old[slab],
                           x, y, z[slab, None, None], curve, b, t)
    rho = d
    # Dissipation towards the low outer edge.
    toe = (x/rx)**2+((y[:, None]-120)/ry)**2
    rho *= smooth(toe, 1.015, .60)**1.6
    np.minimum(rho, 1., out=rho)
    rho *= smooth(np.abs(x), extent*.496, extent*.452)
    rho *= smooth(np.abs(y), extent*.496, extent*.425)[None, :, None]
    high = slice(np.searchsorted(z, 8520.), None)
    evaporate(rho[high], filaments[high], z[high])
    return rho


def inscatter(rho, key, cell):
    """Approximate multiple scattering, using the reduced scattering coefficient.

    Integrate the in-cloud source along the six axes at half resolution.
    Only the scattered irradiance is soft. Keep the full resolution for
    occlusion of the direct sky and the light from the east.
    """
    n = len(rho)

    def reduce(a):
        a = a[::2]+a[1::2]
        a = a[:, ::2]+a[:, 1::2]
        return (a[:, :, ::2]+a[:, :, 1::2])*.125
    a = reduce(rho)
    source = reduce(key*rho)/np.maximum(a, .00001)
    step = (1.-.76)*EXTINCTION*2*cell
    half = np.exp(-.5*step*a)
    T = half*half
    by_ray = [tuple(np.moveaxis(u, axis, 0).copy(order="C") for u in (T, half)) for axis in range(3)]
    b = source.copy()
    for _ in range(BOUNCES):
        gathered = np.zeros_like(a)
        for axis, (one, mid) in enumerate(by_ray):
            emit = np.ascontiguousarray(np.moveaxis(b, axis, 0))
            out = np.zeros_like(one)
            for order in (range(len(a)), reversed(range(len(a)))):
                light = np.zeros_like(a[0])
                for j in order:
                    diff = light-emit[j]
                    out[j] += emit[j]+diff*mid[j]
                    light = emit[j]+diff*one[j]
            gathered += np.moveaxis(out, 0, axis)
        b = source+(.925/6.)*gathered
    return rescale(b-source, n)


def optical_depth(rho, spacing):
    """March down from the common solar bearing, transporting optical depth."""
    sx, sy, sz = base.SUN_RAY
    u, v = sx/sz, sy/sz
    step = spacing*EXTINCTION/sz
    sky = np.zeros_like(rho)
    key = np.zeros_like(rho)
    tau = np.zeros_like(rho[0])
    above = np.zeros_like(tau)
    for j in range(len(rho)-1, -1, -1):
        a = rho[j]
        # Optical depth to near the centre of the slab. Distinguish the
        # very short direct path from the blue, multiply scattered return.
        optical = tau + (.35*step)*a
        key[j] = .88*np.exp(-1.45*optical)+.12*np.exp(-.096*optical)
        sky[j] = .28*np.exp(-.132*above)
        above += a*step
        tau += a*step
        # The next sunlight sample enters from the east and north.
        # Its optical depth starts at zero outside the cloud.
        tau[:, :-1] += u*(tau[:, 1:]-tau[:, :-1])
        tau[:, -1] *= 1-u
        tau[:-1] += v*(tau[1:]-tau[:-1])
        tau[-1] *= 1-v
    # Broad fill arriving from the rest of the sky opens up the hollows.
    for axis in (0, 1):
        for direction in (-1, 1):
            above.fill(0.)
            for j in range(len(rho)-1, -1, -1):
                sky[j] += .18*np.exp(-.163*above)
                above += rho[j]*step*1.52
                above = np.roll(above, direction, axis=axis)
                if axis:
                    above[:, 0 if direction > 0 else -1] = 0.
                else:
                    above[0 if direction > 0 else -1] = 0.
    bounce = inscatter(rho, key, spacing)
    # Separate new sunlit rims from their older, shaded plumes.
    key = np.minimum(1.083*key**1.39+.174*bounce, 1.)
    return key, sky


def atlas(n, channels):
    """Pack the three grids as square-root density and two lighting weights.

    Eight bits per channel. The root preserves the low densities in the veil.
    This also avoids needing an external VDB path on the farm.
    """
    k = round(n**.5)
    assert k*k == n and n % 2 == 0
    rgba = np.empty((n*k, n*k, 4), dtype='f')
    for i, array in enumerate(channels):
        rgba[:, :, i] = array.reshape(k, k, n, n).transpose(0, 2, 1, 3).reshape(n*k, n*k)
    rgba[:, :, 3] = 1
    img = bpy.data.images.new(PFX+'Optics', width=n*k, height=n*k, alpha=False,
                              float_buffer=False, is_data=True)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    return img


class Graph:
    def __init__(self, tree):
        self.tree = tree

    def node(self, tp, loc, ins=(), **props):
        n = self.tree.nodes.new(tp)
        n.location = (loc[0]*235, loc[1]*288)
        for k, v in props.items():
            setattr(n, k, v)
        for i, v in enumerate(ins):
            if isinstance(v, bpy.types.NodeSocket):
                self.tree.links.new(v, n.inputs[i])
            elif v is not None:
                n.inputs[i].default_value = v
        return n

    def calc(self, loc, op, *args):
        return self.node('ShaderNodeMath', loc, args, operation=op).outputs[0]

    def vec(self, loc, op, *args):
        return self.node('ShaderNodeVectorMath', loc, args, operation=op).outputs[0]

    def ramp(self, loc, sock, a, b, c=0., d=1.):
        return self.node('ShaderNodeMapRange', loc, (sock, a, b, c, d), interpolation_type='SMOOTHSTEP').outputs[0]


def atmosphere():
    mat = bpy.data.materials.new(PFX+'EMIT_Droplets')
    mat.use_nodes = True
    mat.cycles.emission_sampling = 'NONE'
    mat.cycles.volume_step_rate = VOLUME_STEP
    tree = mat.node_tree
    tree.nodes.clear()
    g = Graph(tree)
    n, op, v, r = g.node, g.calc, g.vec, g.ramp
    field = base.field(tree)
    field.location = (-13*235, 2*288)
    field.label = "Common shadow and clock"
    field.width = 205

    def grid(key, y):
        return n('ShaderNodeAttribute', (-8, y), attribute_name=key).outputs['Fac']
    rho, key, amb = grid('density', -3), grid(LIGHT, 4), grid(SHADE, -1)
    pos = n('ShaderNodeTexCoord', (-13, 7), object=base.earth()).outputs['Object']
    z = n('ShaderNodeSeparateXYZ', (-7, 7), (pos,)).outputs[2]
    depth = r((-7, 5), z, 4930-base.ALT, 8110-base.ALT, .36, 0.)
    top = r((-6, 7), z, 7510-base.ALT, 9980-base.ALT, .016, 1.)
    dusk = r((-7, 1), field.outputs['Partial'], 0, .37)
    strength = op((-7, 3), 'POWER', field.outputs['Crown'], CREST_POWER)
    white = op((-6, 4), 'MULTIPLY', strength, key)
    white = op((-5, 4), 'MULTIPLY', white, top)
    direct = v((-4, 4), 'SCALE', CREST_TINT, None, None, white)
    blue = op((-6, 0), 'MULTIPLY_ADD', amb, .100, .020)
    diffuse = op((-6, -2), 'MULTIPLY_ADD', field.outputs['Sky'], 2.75, .54)
    height = op((-5, 1.45), 'MULTIPLY_ADD', top, .607, .886)
    blue = op((-5, 0), 'MULTIPLY', blue, diffuse)
    blue = op((-4, 0), 'MULTIPLY', blue, height)
    cold = v((-3, 0), 'SCALE', SKY_TINT, None, None, blue)
    fill = n('ShaderNodeMixRGB', (-2, 1), (depth, cold, (.079, .060, .048, 1))).outputs[0]
    source = v((-1, 3), 'ADD', direct, fill)
    # In totality the cap grazes the port lamp in projection. Only a
    # trace of the broad sky remains in the droplets at that point.
    night = op((-4, -1.45), 'MULTIPLY_ADD', amb, .0021, .00745)
    basecolor = v((-3, -1.45), 'SCALE', NIGHT_TINT, None, None, night)
    lit = n('ShaderNodeMixRGB', (0, 2), (dusk, basecolor, source)).outputs[0]
    for socket, label in ((direct, 'Ivory shoulder'), (cold, 'Diffuse skylight'),
                          (strength, 'Remaining daylight'), (top, 'Cloud top'), (basecolor, 'Totality'), (depth, 'Dust at the base')):
        socket.node.label = label

    # Pass the last small curls through the moving air at a few metres per
    # second. The tower itself stays anchored in the shared moving land.
    shear = tuple(a-b for a, b in zip(CURL_VELOCITY, CAP_VELOCITY))
    speed = v((-14, -5), 'MULTIPLY_ADD', top, shear, tuple(-a for a in CURL_VELOCITY))
    wind = v((-13, -5), 'SCALE', speed, None, None, field.outputs['Seconds'])
    uv = v((-12, -5), 'ADD', pos, wind)

    def eddy(where, at, scale, detail_level):
        detail = n('ShaderNodeTexNoise', where, (at,))
        for k, val in [('Scale', scale), ('Detail', detail_level), ('Roughness', .61)]:
            detail.inputs[k].default_value = val
        return detail.outputs[0]
    # Patches of entrainment on a larger roll pick out just the finest
    # windblown curls in the last few mean free paths of illuminated air.
    roll = eddy((-14, -10), uv, .0065, 1.63)
    over = v((-14, -12), 'ADD', uv, tuple(base.SUN_RAY*41.))
    high = eddy((-13, -12), over, .0065, 1.63)
    # Smaller whorls follow the curvature of the large ones. Sample
    # that same distorted space farther up the path to the Sun.
    warped = v((-11, -5), 'MULTIPLY_ADD', roll, (48., -45., -57.), uv)
    upstream = v((-11, -8), 'ADD', warped, tuple(base.SUN_RAY*13.))
    here = eddy((-9, -5), warped, .029, 1.73)
    sun = eddy((-9, -8), upstream, .029, 1.73)
    amount = r((-9, -10), roll, .374, .636, .23, 1.415)
    fringe = op((-8, -10), 'SUBTRACT', roll, high)
    grain = op((-8, -6), 'SUBTRACT', here, sun)
    face = op((-7, -9), 'MULTIPLY_ADD', grain, amount, fringe)
    shade = op((-7, -7), 'MULTIPLY', key, top)
    # Small bright lobes with quiet interiors. The difference
    # between successive samples along the solar path gives the small
    # turbulent fronts a preferred direction, including in half light.
    daylight = op((-7, -8), 'MULTIPLY_ADD', shade, 2.28, .206)
    sharp = op((-6, -7), 'MULTIPLY', daylight, dusk)
    tilt = op((-5, -7), 'MULTIPLY_ADD', face, sharp, .946)
    tilt = op((-4, -7), 'MAXIMUM', tilt, .21)
    texture = r((-7, -4), here, .373, .625, -1.27, 1.43)
    texture = op((-6, -5.3), 'MULTIPLY', texture, amount)
    density_detail = op((-6, -4), 'MULTIPLY_ADD', top, .718, .365)
    texture = op((-5, -5), 'MULTIPLY_ADD', texture, density_detail, 1.)
    texture = op((-4, -5), 'MAXIMUM', texture, .012)
    coarse = op((-5, -3), 'MULTIPLY', rho, rho)
    density = op((-4, -3), 'MULTIPLY', coarse, texture)
    extinction = op((-2, -2), 'MULTIPLY', density, EXTINCTION)
    luminosity = op((-1, -1), 'MULTIPLY', tilt, extinction)
    emission = v((1, 2), 'SCALE', lit, None, None, luminosity)
    speed.node.label = 'Wind shear with altitude'
    wind.node.label = 'Advection in metres'
    tilt.node.label = 'Raking light on curls'
    extinction.node.label = 'Inverse mean free path'
    # Use the radiative transfer source function already integrated in
    # inscatter(). Adding stochastic scattering here would count it twice.
    # Extinction on shadow rays also casts the actual footprint onto LAND.
    volume = n('ShaderNodeVolumeCoefficients', (2, 0))
    volume.inputs['Scatter Coefficients'].default_value = (0., 0., 0.)
    tree.links.new(extinction, volume.inputs['Absorption Coefficients'])
    tree.links.new(emission, volume.inputs['Emission Coefficients'])
    n('ShaderNodeOutputMaterial', (3, 0), (None, volume.outputs[0]))
    return mat


def restore_volume(obj, img, mat, size):
    """Materialize sparse density, solar and skylight grids in the saved file."""
    tree = bpy.data.node_groups.new(PFX+'Weather', 'GeometryNodeTree')
    tree.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    g = Graph(tree)
    n, op, v = g.node, g.calc, g.vec
    k = round(GRID**.5)
    pos = n('GeometryNodeInputPosition', (-11, 0)).outputs[0]
    coords = v((-10, 0), 'MULTIPLY_ADD', pos, tuple((GRID-1)/l for l in size), ((GRID-1)/2,)*3)
    x, y, z = n('ShaderNodeSeparateXYZ', (-9, 0), (coords,)).outputs
    iz = op((-8, -1), 'ROUND', z)
    col = op((-7, 1), 'MODULO', iz, k)
    row = op((-7, -1), 'FLOOR', op((-8, -2), 'DIVIDE', iz, k))
    u = op((-6, 1), 'MULTIPLY_ADD', col, GRID, x)
    w = op((-6, -1), 'MULTIPLY_ADD', row, GRID, y)
    uv = n('ShaderNodeCombineXYZ', (-5, 0), (u, w, 0.)).outputs[0]
    v0 = v((-4, 0), 'MULTIPLY_ADD', uv, (1/(k*GRID),)*3, (.5/(k*GRID),)*3)
    value = n('GeometryNodeImageTexture', (-3, 0), (img, v0), interpolation='Closest').outputs[0]
    a = n('ShaderNodeSeparateXYZ', (-2, 0), (value,)).outputs
    mn, mx = tuple(-s/2 for s in size), tuple(s/2 for s in size)
    grids = []
    for i, f in enumerate(a):
        cube = n('GeometryNodeVolumeCube', (0, 2.5-2.6*i), (f, 0., mn, mx, GRID, GRID, GRID))
        cube.label = ("Density (square root)", "Sun transmission and bounce", "Open sky")[i]
        if i == 0:
            body = cube.outputs[0]
        else:
            grids.append(n('GeometryNodeGetNamedGrid', (1, 2.5-2.6*i),
                         (cube.outputs[0], 'density')).outputs['Grid'])
    for i, key in enumerate((LIGHT, SHADE)):
        body = n('GeometryNodeStoreNamedGrid', (2+i, 1.5-i), (body, key, grids[i])).outputs[0]
    body = n('GeometryNodeSetMaterial', (4, 0), (body, True, mat)).outputs[0]
    n('NodeGroupOutput', (5, 0), (body,))
    obj.modifiers.new(PFX+'Grids', 'NODES').node_group = tree


def build():
    coll = bpy.data.collections.new('TOWERS')
    bpy.context.scene.collection.children.link(coll)
    anchor = base.NEAR[0]
    x, y, b, t, rx, ry = anchor
    p = base.geo(x, y, .5*(t+b))
    size = (EXTENT*rx/3080., EXTENT*ry/2910., EXTENT)
    rho = density(GRID, anchor, EXTENT)
    k, s = optical_depth(rho, EXTENT/(GRID-1))
    mask = rho <= .00008
    k[mask] = s[mask] = 0.
    img = atlas(GRID, (np.sqrt(rho), k, s))
    mat = atmosphere()
    mesh = bpy.data.meshes.new(PFX+'Weather')
    mesh.materials.append(mat)
    ob = bpy.data.objects.new(PFX+'NEAR', mesh)
    coll.objects.link(ob)
    ob.parent = base.earth()
    ob.location = p
    ob.visible_diffuse = False
    ob.visible_shadow = True
    restore_volume(ob, img, mat, size)
