import math

import bpy
import numpy as np

import base

SEED = 53
GLOVE_YARN = 0.17            # how far single yarns differ in value (0 none)
GLOVE_LOOP = 0.00011         # the knit's loops, metres of relief
GLOVE_CRUMPLE = 0.00026      # creases gathered at the wrist, metres
FORK_DARK, PAD_TONE = 0.85, 0.55
SUIT_YARN = 0.30
SUIT_TWILL = 0.00008
SUIT_FOLD = 0.0024           # compression folds at elbow and shoulder, as relief (metres)
LINT = 0.55                  # how pale a fleck of lint is against the cloth (0 none)
SLEEVE_WORD = "VESK"         # the suit maker's mark (the gloves carry the same)
SLEEVE_INK = (0.108, 0.245, 0.222)
SLEEVE_LETTER, SLEEVE_SHIFT = 0.026, 0.026   # letters' height; the line's centre moved towards the elbow from the kit's place (m)
DROPS = 64                   # beads on the helmet (rain only)
VISOR_COAT_IOR = 2.6         # the visor's mirror coat: a fifth of the light head-on (2.05 was still a dark face in the cabin's light)
PAINT_COAT_IOR = 1.45        # the shell's lacquer


def _nodes(mat):
    return mat.node_tree


def _attr(nt, name, out="Fac"):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_name = name
    return a.outputs[out]


def _noise(nt, vec, scale, detail=3.0, rough=0.55, distortion=0.0):
    n = nt.nodes.new("ShaderNodeTexNoise")
    nt.links.new(vec, n.inputs["Vector"])
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
    n.inputs["Roughness"].default_value, n.inputs["Distortion"].default_value = rough, distortion
    return n.outputs["Fac"]


def _range(nt, x, lo, hi, a=0.0, b=1.0):
    m = nt.nodes.new("ShaderNodeMapRange")
    m.interpolation_type = 'SMOOTHSTEP'
    nt.links.new(x, m.inputs["Value"])
    m.inputs["From Min"].default_value, m.inputs["From Max"].default_value = lo, hi
    m.inputs["To Min"].default_value, m.inputs["To Max"].default_value = a, b
    return m.outputs["Result"]


def _scaled(nt, vec, s):
    v = nt.nodes.new("ShaderNodeVectorMath")
    v.operation = 'MULTIPLY'
    nt.links.new(vec, v.inputs[0])
    v.inputs[1].default_value = s
    return v.outputs["Vector"]


def _near(nt, full=0.45, none=1.8):
    """1 close to the lens, 0 far: relief finer than a pixel is faded out before it can shimmer."""
    cam = nt.nodes.new("ShaderNodeCameraData")
    return _range(nt, cam.outputs["View Distance"], none, full)


def _more_bump(mat, R, height):
    """Add `height` (metres, a socket) to the relief the material has: a second Bump node behind the kit's own."""
    nt, b = mat.node_tree, R._principled(mat)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value, bump.inputs["Strength"].default_value = 1.0, 1.0
    nt.links.new(height, bump.inputs["Height"])
    if b.inputs["Normal"].links:
        nt.links.new(b.inputs["Normal"].links[0].from_socket, bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])


# ----------------------------------------------------------------------------------------------------------------------
def gloves(fig, R):
    """The knit of the back seen as a knit: every yarn its own grey, loops in rows across the hand, the thin cloth
    crumpled between the seams; the palm's leather keeps its grain. In rain: damp marks on the backs and the first
    fingers (he shut the door with them), darker and a little closer."""
    mat = fig.materials.get("glove")
    if mat is None or R._principled(mat) is None:
        return 0
    nt = mat.node_tree
    M = R._math
    rest = _attr(nt, "rest", "Vector")
    pal = _attr(nt, "palm")
    back = M(nt, 'SUBTRACT', 1.0, pal, clamp=True)
    near = _near(nt)
    # yarn by yarn: long along the rows, short across (a knit's row is 0.9 mm high)
    yarn = _noise(nt, _scaled(nt, rest, (2600.0, 700.0, 1500.0)), 1.0, 2.0, 0.65)
    R._blend_in(mat, M(nt, 'MULTIPLY', _range(nt, yarn, 0.34, 0.74), GLOVE_YARN), colour=(0.30, 0.30, 0.31), multiply=True)
    pale = M(nt, 'MULTIPLY', _range(nt, yarn, 0.60, 0.22), 0.22 * GLOVE_YARN / 0.34)
    R._blend_in(mat, M(nt, 'MULTIPLY', pale, back), colour=(0.30, 0.30, 0.29))
    # loops: cells of about a millimetre, flattened where the glove holds
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = 'F1'
    nt.links.new(_scaled(nt, rest, (1.0, 0.62, 1.0)), vor.inputs["Vector"])
    vor.inputs["Scale"].default_value, vor.inputs["Randomness"].default_value = 980.0, 0.55
    loop = M(nt, 'MULTIPLY', M(nt, 'SUBTRACT', 0.55, vor.outputs["Distance"]), M(nt, 'MULTIPLY', back, near))
    R._blend_in(mat, _range(nt, M(nt, 'MULTIPLY', vor.outputs["Distance"], back), 0.38, 0.62, 0.0, 0.20), colour=(0.45, 0.44, 0.43), multiply=True)
    # creases: short and branching, gathered where the cloth is pushed together (the wrist and the gauntlet's mouth);
    # over the back of the hand the cloth is pulled taut by the fist and carries only a trace of them
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(rest, sep.inputs[0])
    gather = _range(nt, sep.outputs[0], 0.040, 0.014, 0.16, 1.0)           # the glove's own x runs from the wrist to the fingers
    c1 = _noise(nt, _scaled(nt, rest, (150.0, 62.0, 90.0)), 1.0, 3.0, 0.55, 1.6)
    c2 = _noise(nt, _scaled(nt, rest, (60.0, 210.0, 120.0)), 1.0, 2.0, 0.5, 0.9)
    r1 = _range(nt, M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', c1, 0.5)), 0.060, 0.0)    # 1 in a fold's line
    r2 = _range(nt, M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', c2, 0.5)), 0.035, 0.0, 0.0, 0.6)
    crease = M(nt, 'MULTIPLY', M(nt, 'MAXIMUM', r1, r2), M(nt, 'MULTIPLY', gather, back))
    h = M(nt, 'ADD', M(nt, 'MULTIPLY', loop, GLOVE_LOOP), M(nt, 'MULTIPLY', crease, -GLOVE_CRUMPLE))
    _more_bump(mat, R, h)
    R._blend_in(mat, M(nt, 'MULTIPLY', crease, 0.16), colour=(0.50, 0.48, 0.46), multiply=True)   # dirt stays in a fold
    # the fingers are parted by shadow and dirt: the strips between them are dark, the knuckle panel a tone darker
    me = fig.parts["glove.R"].data
    if "fork" in me.attributes:
        R._blend_in(mat, M(nt, 'MULTIPLY', _attr(nt, "fork"), FORK_DARK, clamp=True), colour=(0.20, 0.19, 0.18), multiply=True)
    if "pad" in me.attributes:
        R._blend_in(mat, M(nt, 'MULTIPLY', _attr(nt, "pad"), PAD_TONE, clamp=True), colour=(0.52, 0.52, 0.54), multiply=True)
    done = 3
    if base.wet():
        d = _noise(nt, rest, 31.0, 2.0, 0.6, 0.4)
        damp = M(nt, 'MULTIPLY', _range(nt, d, 0.50, 0.60), back)
        R._blend_in(mat, damp, colour=(0.56, 0.57, 0.60), rough=0.58, multiply=True)
        done += 1
    return done


def suit(fig, R):
    """The suit's cloth at a hand's distance: threads of uneven dye, the twill's diagonal as relief one can see, lint
    and dust flecks caught in it (a dark suit shows every one), a greyer bloom where the forearm and the shoulder rub."""
    mat = fig.materials.get("cloth")
    if mat is None or R._principled(mat) is None:
        return 0
    nt = mat.node_tree
    M = R._math
    rest = _attr(nt, "rest", "Vector")
    near = _near(nt)
    yarn = _noise(nt, _scaled(nt, rest, (1900.0, 2300.0, 900.0)), 1.0, 2.0, 0.7)
    R._blend_in(mat, M(nt, 'MULTIPLY', _range(nt, yarn, 0.36, 0.72), SUIT_YARN), colour=(0.34, 0.34, 0.36), multiply=True)
    R._blend_in(mat, M(nt, 'MULTIPLY', _range(nt, yarn, 0.56, 0.26), 0.16), colour=(0.075, 0.076, 0.082))
    # the weave's tooth: knots of warp over weft, 0.6 mm apart (cells, not ribs: ribs drawn through a curved sleeve
    # show as contour lines)
    wv = nt.nodes.new("ShaderNodeTexVoronoi")
    wv.feature = 'F1'
    nt.links.new(_scaled(nt, rest, (1.0, 0.8, 1.25)), wv.inputs["Vector"])
    wv.inputs["Scale"].default_value, wv.inputs["Randomness"].default_value = 1650.0, 0.35
    knot = M(nt, 'MULTIPLY', M(nt, 'SUBTRACT', 0.6, wv.outputs["Distance"]), near)
    _more_bump(mat, R, M(nt, 'MULTIPLY', knot, SUIT_TWILL))
    R._blend_in(mat, M(nt, 'MULTIPLY', _range(nt, wv.outputs["Distance"], 0.30, 0.60), M(nt, 'MULTIPLY', near, 0.30)), colour=(0.50, 0.50, 0.52), multiply=True)
    # lint and dust: single pale flecks, in drifts
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = 'F1'
    nt.links.new(_scaled(nt, rest, (1.0, 1.0, 0.45)), vor.inputs["Vector"])
    vor.inputs["Scale"].default_value, vor.inputs["Randomness"].default_value = 310.0, 1.0
    drift = _range(nt, _noise(nt, rest, 13.0, 1.0, 0.6), 0.47, 0.70)
    fleck = M(nt, 'MULTIPLY', _range(nt, vor.outputs["Distance"], 0.085, 0.035), M(nt, 'MULTIPLY', drift, LINT))
    R._blend_in(mat, fleck, colour=(0.26, 0.25, 0.23), rough=0.9)
    # rubbed bloom in clouds (greyer, drier), most where cloth meets cloth and belt
    bloom = _range(nt, _noise(nt, rest, 21.0, 2.0, 0.62, 0.3), 0.52, 0.80, 0.0, 0.30)
    R._blend_in(mat, bloom, colour=(0.050, 0.050, 0.052))
    done = 4
    # compression folds as relief (the cloth's surface stays where it is: the figure's clearances are measured on it):
    # short crossing creases, deepest in the crook of each elbow and under each shoulder, a trace of them everywhere
    J = fig.body.J
    near_joint = None
    for key, reach in (("elbow.R", 0.115), ("elbow.L", 0.115), ("shoulder.R", 0.13), ("shoulder.L", 0.13)):
        if key not in J:
            continue
        dist = nt.nodes.new("ShaderNodeVectorMath")
        dist.operation = 'DISTANCE'
        nt.links.new(rest, dist.inputs[0])
        dist.inputs[1].default_value = tuple(float(v) for v in np.asarray(J[key], float)[:3])
        g = _range(nt, dist.outputs["Value"], reach, 0.35 * reach)
        near_joint = g if near_joint is None else M(nt, 'MAXIMUM', near_joint, g)
    if near_joint is not None:
        # thick cloth of three layers: its folds are few, deep and rounded
        f1 = _noise(nt, _scaled(nt, rest, (13.0, 11.0, 30.0)), 1.0, 1.0, 0.4, 0.5)
        f2 = _noise(nt, _scaled(nt, rest, (30.0, 10.0, 15.0)), 1.0, 1.0, 0.4, 0.3)
        fold = M(nt, 'MAXIMUM', _range(nt, M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', f1, 0.5)), 0.13, 0.0),
                 _range(nt, M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', f2, 0.5)), 0.10, 0.0, 0.0, 0.6))
        amount = M(nt, 'ADD', 0.08, M(nt, 'MULTIPLY', near_joint, 0.92))
        _more_bump(mat, R, M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', fold, amount), -SUIT_FOLD))
        R._blend_in(mat, M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', fold, amount), 0.22), colour=(0.55, 0.55, 0.56), multiply=True)
        done += 1
    if base.wet() and "shoulder.R" in J:
        # rain: single drops that fell on the shoulder and the upper arm on the way to the car and went into the
        # cloth: dark round marks of uneven size, none alike, thinning out down the arm
        dist = nt.nodes.new("ShaderNodeVectorMath")
        dist.operation = 'DISTANCE'
        nt.links.new(rest, dist.inputs[0])
        dist.inputs[1].default_value = tuple(float(v) for v in np.asarray(J["shoulder.R"], float)[:3])
        zone = _range(nt, dist.outputs["Value"], 0.42, 0.16)
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.feature = 'F1'
        nt.links.new(rest, vor.inputs["Vector"])
        vor.inputs["Scale"].default_value, vor.inputs["Randomness"].default_value = 62.0, 1.0
        csep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vor.outputs["Color"], csep.inputs[0])
        size = M(nt, 'MULTIPLY', M(nt, 'ADD', 0.05, M(nt, 'MULTIPLY', csep.outputs[0], 0.26)), zone)
        there = M(nt, 'GREATER_THAN', csep.outputs[1], 0.38)
        spot = M(nt, 'MULTIPLY', _range(nt, M(nt, 'SUBTRACT', size, vor.outputs["Distance"]), 0.0, 0.035), there)
        R._blend_in(mat, M(nt, 'MULTIPLY', spot, 0.85), colour=(0.50, 0.51, 0.55), rough=0.62, multiply=True)
        done += 1
    return done


# ----------------------------------------------------------------------------------------------------------------------
def _word_mask(R, coll, word, h=176, tall=0.74):
    """The word as a picture (h x w, 0..1; w from the word's own length), from the built-in face's outline: every face
    of the filled outline is drawn as triangles; the edge is softened by a pixel."""
    P, F = R._type(coll, word, 1.0)
    if not len(P):
        return np.zeros((h, h), dtype=np.float32)
    ext = np.ptp(P, axis=0)
    k = tall * h / max(ext[1], 1e-6)
    w = int(ext[0] * k + 0.3 * h)
    mask = np.zeros((h, w), dtype=np.float32)
    Q = P * k + np.array([w / 2.0, h / 2.0])
    yy, xx = np.mgrid[0:h, 0:w]
    for f in F:
        for i in range(1, len(f) - 1):
            a, b, c = Q[f[0]], Q[f[i]], Q[f[i + 1]]
            x0, x1 = int(max(0, math.floor(min(a[0], b[0], c[0])))), int(min(w, math.ceil(max(a[0], b[0], c[0])) + 1))
            y0, y1 = int(max(0, math.floor(min(a[1], b[1], c[1])))), int(min(h, math.ceil(max(a[1], b[1], c[1])) + 1))
            if x1 <= x0 or y1 <= y0:
                continue
            X, Y = xx[y0:y1, x0:x1] + 0.5, yy[y0:y1, x0:x1] + 0.5
            d1 = (b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])
            d2 = (c[0] - b[0]) * (Y - b[1]) - (c[1] - b[1]) * (X - b[0])
            d3 = (a[0] - c[0]) * (Y - c[1]) - (a[1] - c[1]) * (X - c[0])
            inside = ((d1 >= 0) & (d2 >= 0) & (d3 >= 0)) | ((d1 <= 0) & (d2 <= 0) & (d3 <= 0))
            mask[y0:y1, x0:x1] = np.maximum(mask[y0:y1, x0:x1], inside)
    for _ in range(2):                                          # a soft edge: thread, not vinyl
        m = np.pad(mask, 1, mode="edge")
        mask = (m[1:-1, 1:-1] * 4 + m[:-2, 1:-1] + m[2:, 1:-1] + m[1:-1, :-2] + m[1:-1, 2:]) / 8.0
    return mask


def sleeve_word(fig, coll, R):

    pt, mat = fig.patches.get("arm_R"), fig.materials.get("cloth")
    if pt is None or mat is None or R._principled(mat) is None:
        return 0
    me = pt.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    uvs = np.zeros((len(me.vertices), 2))
    lay = me.uv_layers[0].data
    for poly in me.polygons:
        for li, vi in zip(poly.loop_indices, poly.vertices):
            uvs[vi] = lay[li].uv
    X = np.column_stack([uvs[:, 0] - 0.5, uvs[:, 1] - 0.5, np.ones(len(uvs))])
    sol = np.linalg.lstsq(X, co, rcond=None)[0]                  # rows: across (u), up the arm (v), centre
    A, B, c = sol[0], sol[1], sol[2]
    e_run = -B / np.linalg.norm(B)                               # the line reads from the shoulder towards the elbow
    e_up = A - e_run * (A @ e_run)
    e_up /= np.linalg.norm(e_up)
    nrm = np.cross(e_run, e_up)
    mask = _word_mask(R, coll, SLEEVE_WORD)
    h, w = mask.shape
    tall = SLEEVE_LETTER / 0.74
    run = tall * w / h
    c = c + e_run * SLEEVE_SHIFT
    img = bpy.data.images.new("DRIVER_sleeve_word", width=w, height=h, alpha=False)
    px = np.ones((h, w, 4), dtype=np.float32)
    px[:, :, :3] = mask[:, :, None]
    img.pixels.foreach_set(px.ravel())
    img.update()
    img.pack()
    nt = mat.node_tree
    M = R._math
    rest = _attr(nt, "rest", "Vector")
    rel = nt.nodes.new("ShaderNodeVectorMath")
    rel.operation = 'SUBTRACT'
    nt.links.new(rest, rel.inputs[0])
    rel.inputs[1].default_value = tuple(float(v) for v in c)

    def along(e, length):
        d = nt.nodes.new("ShaderNodeVectorMath")
        d.operation = 'DOT_PRODUCT'
        nt.links.new(rel.outputs["Vector"], d.inputs[0])
        d.inputs[1].default_value = tuple(float(v) for v in e)
        return d.outputs["Value"] if length is None else M(nt, 'ADD', M(nt, 'DIVIDE', d.outputs["Value"], length), 0.5)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(along(e_run, run), comb.inputs[0])
    nt.links.new(along(e_up, tall), comb.inputs[1])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.extension, tex.interpolation = img, 'CLIP', 'Cubic'
    nt.links.new(comb.outputs[0], tex.inputs["Vector"])
    depth = M(nt, 'ABSOLUTE', along(nrm, None))
    side = M(nt, 'LESS_THAN', depth, 0.040)                     # this side of the sleeve only
    thin = _range(nt, _noise(nt, rest, 230.0, 3.0, 0.6), 0.36, 0.64, 0.30, 1.0)       # the thread worn thin in places
    fac = M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', tex.outputs["Color"], thin), side, clamp=True)
    R._blend_in(mat, fac, colour=SLEEVE_INK, rough=0.60)
    pt.hide_render = True
    pt.hide_viewport = True
    print("DRIVER sleeve word: %s, %.0f x %.0f mm" % (SLEEVE_WORD, run * 1000, SLEEVE_LETTER * 1000))
    return 1


# ----------------------------------------------------------------------------------------------------------------------
def helmet_drops(fig, coll, shell, R):
    """Rain only: beads of water left on the shell and the visor (he came to the car through the rain and the cabin is
    cold): small domes of uneven size and outline, a few run together, two with a short tail downwards. One mesh,
    carried by the head bone as the shell is. Dry: nothing."""
    if not base.wet():
        return []
    rng = np.random.default_rng(SEED)
    V, F = [], []
    seg, prof_r, prof_h = 10, (1.0, 0.90, 0.70, 0.42), (0.0, 0.42, 0.76, 0.94)
    placed = []
    tries = 0
    while len(placed) < DROPS and tries < DROPS * 12:
        tries += 1
        az, el = rng.uniform(-28.0, 100.0), math.degrees(math.asin(rng.uniform(-0.55, 0.92)))
        if rng.random() > 0.35 + 0.65 * max(0.0, math.sin(math.radians(el + 25.0))):       # rain falls on what faces up
            continue
        r = float(np.clip(0.00062 * math.exp(rng.normal(0.0, 0.55)), 0.00030, 0.0024))
        fr = shell.frame(az, el, 0.0)
        if any(np.linalg.norm(fr[0] - q) < (r + rq) * 1.15 for q, rq in placed):
            continue
        placed.append((fr[0], r))
        a = np.linspace(0, 2 * math.pi, seg, endpoint=False) + rng.uniform(0, 1.0)
        wob = 1.0 + 0.13 * np.sin(2 * a + rng.uniform(0, 6.3)) + 0.07 * np.sin(3 * a + rng.uniform(0, 6.3))
        tail = r * rng.uniform(1.2, 3.0) if (r > 0.0011 and rng.random() < 0.4) else 0.0     # a heavy bead has begun to run
        hh = r * rng.uniform(0.42, 0.62)
        b0 = len(V)
        for pr, ph in zip(prof_r, prof_h):
            ring = np.column_stack([r * pr * wob * np.cos(a), r * pr * wob * np.sin(a)])
            if tail:
                up = np.clip(ring[:, 1] / r, 0.0, 1.0)                     # the upper half is drawn out into a thin tail
                ring[:, 1] += tail * up * pr
                ring[:, 0] *= 1.0 - 0.45 * up
            V += list(shell.lay(fr, ring, hh * ph - 0.00003))
        V += list(shell.lay(fr, np.zeros((1, 2)), hh))
        nr = len(prof_r)
        for j in range(nr - 1):
            for k in range(seg):
                F.append((b0 + j * seg + k, b0 + j * seg + (k + 1) % seg, b0 + (j + 1) * seg + (k + 1) % seg, b0 + (j + 1) * seg + k))
        top = b0 + nr * seg
        F += [(b0 + (nr - 1) * seg + k, b0 + (nr - 1) * seg + (k + 1) % seg, top) for k in range(seg)]
    if not V:
        return []
    m = bpy.data.materials.new("DRIVER_helmet_water")
    m.use_nodes = True
    b = R._principled(m)
    b.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    b.inputs["Roughness"].default_value = 0.0
    b.inputs["IOR"].default_value = 1.333
    if "Transmission Weight" in b.inputs:
        b.inputs["Transmission Weight"].default_value = 1.0
    ob = R._on_head(fig, coll, "DRIVER_helmet_drops", np.array(V), F, m)
    ob.visible_shadow = False
    print("DRIVER helmet drops: %d beads" % len(placed))
    return [ob]


def shell_marks(fig, R):
    """The clear coat as it is after a wet morning: a wipe of the glove across the flank (fine parallel dulling), dried
    drop rings, dust that stayed in the lee of the visor's rim. Roughness and a breath of grey only."""
    mat = fig.materials.get("helmet.paint")
    if mat is None or R._principled(mat) is None:
        return 0
    nt = mat.node_tree
    M = R._math
    rest = _attr(nt, "rest", "Vector")
    wipe = _noise(nt, _scaled(nt, rest, (30.0, 900.0, 140.0)), 1.0, 2.0, 0.6)
    where = _range(nt, _noise(nt, rest, 9.0, 2.0, 0.5), 0.50, 0.66)
    f = M(nt, 'MULTIPLY', _range(nt, wipe, 0.50, 0.70), M(nt, 'MULTIPLY', where, 0.55))
    R._blend_socket(mat, "Coat Roughness", f, 0.30)
    R._blend_socket(mat, "Roughness", f, 0.50)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = 'DISTANCE_TO_EDGE'
    nt.links.new(rest, vor.inputs["Vector"])
    vor.inputs["Scale"].default_value = 85.0
    ring = M(nt, 'MULTIPLY', _range(nt, vor.outputs["Distance"], 0.045, 0.0), _range(nt, _noise(nt, rest, 23.0, 2.0, 0.5), 0.55, 0.68, 0.0, 0.5))
    R._blend_socket(mat, "Coat Roughness", ring, 0.42)
    R._blend_in(mat, M(nt, 'MULTIPLY', ring, 0.25), colour=(0.060, 0.058, 0.054))
    return 2


def visor(fig, R):
    """A smoke visor has a hard coat that mirrors like dark glasses (about a tenth of the light, head-on): the bright
    windscreen, the cage's uprights and the door's window stand in it. Wiped with a glove: the coat is dulled in
    smears, and dried drops have left rings."""
    hel = fig.parts.get("helmet")
    if hel is None or len(hel.data.materials) < 3 or R._principled(hel.data.materials[2]) is None:
        return 0
    mat = hel.data.materials[2]
    nt, b = mat.node_tree, R._principled(mat)
    M = R._math
    b.inputs["Coat IOR"].default_value = VISOR_COAT_IOR
    rest = _attr(nt, "rest", "Vector")
    smear = _range(nt, _noise(nt, _scaled(nt, rest, (22.0, 160.0, 420.0)), 1.0, 2.0, 0.55, 0.4), 0.48, 0.74)
    where = _range(nt, _noise(nt, rest, 11.0, 2.0, 0.5), 0.46, 0.66)
    R._blend_socket(mat, "Coat Roughness", M(nt, 'MULTIPLY', smear, where), 0.16)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = 'DISTANCE_TO_EDGE'
    nt.links.new(rest, vor.inputs["Vector"])
    vor.inputs["Scale"].default_value = 120.0
    ring = M(nt, 'MULTIPLY', _range(nt, vor.outputs["Distance"], 0.05, 0.0), _range(nt, _noise(nt, rest, 31.0, 2.0, 0.5), 0.52, 0.66, 0.0, 0.7))
    R._blend_socket(mat, "Coat Roughness", ring, 0.30)
    return 1


def paint(fig, R):
    """The shell's clear coat mirrors what is round it as a lacquer does (it had been set nearly dead), and the paint
    is chipped to the primer along the lower rim and the visor's opening, where the helmet is put down and the
    visor's edge strikes: single specks of half a millimetre to two, thinning out a finger's width from the edge."""
    mat = fig.materials.get("helmet.paint")
    hel = fig.parts.get("helmet")
    if mat is None or hel is None or R._principled(mat) is None:
        return 0
    nt, b = mat.node_tree, R._principled(mat)
    M = R._math
    b.inputs["Coat IOR"].default_value = PAINT_COAT_IOR
    done = 1
    if "low" in hel.data.attributes:
        rest = _attr(nt, "rest", "Vector")
        low = _attr(nt, "low")
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.feature = 'F1'
        nt.links.new(rest, vor.inputs["Vector"])
        vor.inputs["Scale"].default_value, vor.inputs["Randomness"].default_value = 330.0, 1.0
        csep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vor.outputs["Color"], csep.inputs[0])
        size = M(nt, 'MULTIPLY', M(nt, 'ADD', 0.04, M(nt, 'MULTIPLY', csep.outputs[0], 0.24)), _range(nt, low, 0.030, 0.002))
        few = M(nt, 'GREATER_THAN', csep.outputs[1], 0.50)
        chip = M(nt, 'MULTIPLY', M(nt, 'GREATER_THAN', size, vor.outputs["Distance"]), few)
        R._blend_in(mat, chip, colour=(0.21, 0.20, 0.18), rough=0.75)
        R._blend_socket(mat, "Coat Weight", chip, 0.0)
        done += 1
    return done


def hem_frays(fig, coll, R):
    """The gauntlet's mouth has frayed where it is pulled on (the back of the wrist, the side this camera sees): loose     threads of uneven length hanging from the hem, two places on the right glove and one on the left."""
    rng = np.random.default_rng(SEED + 5)
    mat = R._mat("DRIVER_glove_hem_thread", (0.21, 0.205, 0.19), 0.9)
    made = []
    for sd, places in (("R", 2), ("L", 1)):
        gob = fig.parts.get("glove." + sd)
        if gob is None or "rest" not in gob.data.attributes:
            continue
        me = gob.data
        own = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.attributes["rest"].data.foreach_get("vector", own)
        own = own.reshape(-1, 3)                                  # the glove's own frame: x from the wrist to the fingers, z up from the back
        hem = np.where((own[:, 0] < own[:, 0].min() + 0.004) & (own[:, 2] > 0.004))[0]
        if len(hem) < 6:
            hem = np.where(own[:, 0] < own[:, 0].min() + 0.006)[0]
        if len(hem) == 0:
            continue
        for k in range(places):
            centre = own[hem[rng.integers(len(hem))]]
            near = hem[np.linalg.norm(own[hem] - centre, axis=1) < 0.012]
            ob = R._threads(gob, near, rng, int(rng.integers(4, 8)), (0.003, 0.007), "DRIVER_glove_hem_fray_%s%d" % (sd, k), coll, fig, mat,
                            thick=0.00021)
            if ob is not None:
                made.append(ob)
    R._blur_like(fig, made)
    return len(made)


GLOVE_PIPING = (0.30, 0.29, 0.265)      # the cut edges of an outside seam: paler than the knit, fuzzy
GLOVE_PIPING_MOST = 0.52
GLOVE_PANEL = (0.40, 0.40, 0.43)        # the padded knuckle panels: a tone darker and cooler (a multiply)
GLOVE_PANEL_MOST = 0.50
GLOVE_STRAP = (0.020, 0.020, 0.022)     # the wrist's closing tab: black rubberised tape
GLOVE_STRAP_BOX = (-0.047, 0.020, 0.0085, 0.015)      # centre along the glove and round the gauntlet, half sizes (m): the thumb's side, beside the sewn label
GLOVE_STRAP_ON = 0.0                    # off: drawn on the thumb's side of the gauntlet it was not seen by this camera in the frames looked at (360, 480); 1 draws it
GLOVE_MARK_ON = False                   # off: placed twice, not seen by this camera on either gauntlet at frame 480; left for whoever finds its side
GLOVE_MARK = (-0.064, -0.012, 0.016)    # the printed mark on the gauntlet's little-finger side: its place along the glove, round the gauntlet from that side (minus: towards the palm), half its length (m)
GLOVE_PLEAT = 0.00042                   # the elastic's gathers at the wrist, metres of relief
GLOVE_HEM = 0.0075                      # the doubled hem at the gauntlet's mouth (m)


def glove_make(fig, R):
    """What makes a glove a sewn thing at a hand's distance, all in the material and on the glove's own (rest)
    coordinates, so that no surface moves: the stood-up edges of every outside seam pale and fuzzy (they part the
    fingers), the knuckle panels in a second tone inside their stitching, the wrist gathered by its elastic, a black
    closing tab across the back of the wrist with its stitched border, a doubled hem at the gauntlet's mouth, and use:
    the hem and the tab's edge dirty, the pads of the fingers dark and polished."""
    mat = fig.materials.get("glove")
    gob = fig.parts.get("glove.R")
    if mat is None or gob is None or R._principled(mat) is None or "rest" not in gob.data.attributes:
        return 0
    nt = mat.node_tree
    M = R._math
    rest = _attr(nt, "rest", "Vector")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(rest, sep.inputs[0])
    x, y, z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    pal = _attr(nt, "palm")
    back = M(nt, 'SUBTRACT', 1.0, pal, clamp=True)
    own = np.empty(len(gob.data.vertices) * 3, dtype=np.float32)
    gob.data.attributes["rest"].data.foreach_get("vector", own)
    x_mouth = float(own.reshape(-1, 3)[:, 0].min())
    done = 0
    have = gob.data.attributes
    # 1. the wrist's elastic: gathers that run along the arm, deepest at the wrist, dying out up the gauntlet
    ang = M(nt, 'ARCTAN2', M(nt, 'ADD', z, 0.008), y)
    wob = _noise(nt, rest, 55.0, 2.0, 0.5)
    pleat = M(nt, 'SINE', M(nt, 'ADD', M(nt, 'MULTIPLY', ang, 34.0), M(nt, 'MULTIPLY', wob, 9.0)))
    at_wrist = M(nt, 'MULTIPLY', _range(nt, x, -0.060, -0.016), _range(nt, x, 0.006, -0.008))
    band = M(nt, 'MULTIPLY', _range(nt, x, -0.024, -0.017), _range(nt, x, -0.006, -0.012))      # the elastic's own channel
    gath = M(nt, 'MULTIPLY', pleat, at_wrist)
    h = M(nt, 'ADD', M(nt, 'MULTIPLY', gath, GLOVE_PLEAT), M(nt, 'MULTIPLY', band, -0.00045))
    R._blend_in(mat, M(nt, 'MULTIPLY', _range(nt, gath, 0.1, -0.8), 0.42), colour=(0.46, 0.45, 0.44), multiply=True)   # a gather's valley is dark
    R._blend_in(mat, M(nt, 'MULTIPLY', band, 0.35), colour=(0.55, 0.54, 0.53), multiply=True)
    done += 1
    # 2. the hem at the mouth: doubled cloth, one row of stitches, the edge dark from pulling it on
    xm = M(nt, 'SUBTRACT', x, x_mouth)
    hem = _range(nt, xm, GLOVE_HEM + 0.0006, GLOVE_HEM - 0.0006)
    dash = M(nt, 'LESS_THAN', M(nt, 'FRACT', M(nt, 'MULTIPLY', M(nt, 'ADD', M(nt, 'MULTIPLY', ang, 0.045), M(nt, 'MULTIPLY', y, 0.3)), 380.0)), 0.66)
    st_hem = M(nt, 'MULTIPLY', _range(nt, M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', xm, GLOVE_HEM - 0.0022)), 0.00050, 0.00018), dash)
    h = M(nt, 'ADD', h, M(nt, 'ADD', M(nt, 'MULTIPLY', hem, 0.00040), M(nt, 'MULTIPLY', st_hem, 0.00018)))
    grub = _range(nt, _noise(nt, rest, 70.0, 3.0, 0.6), 0.30, 0.70, 0.35, 1.0)
    R._blend_in(mat, M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', _range(nt, xm, 0.020, 0.0), grub), 0.62), colour=(0.40, 0.37, 0.33), multiply=True)
    done += 1
    # 3. the closing tab across the back of the wrist
    cx, cy, hx, hy = GLOVE_STRAP_BOX
    round_ = M(nt, 'MULTIPLY', M(nt, 'ARCTAN2', M(nt, 'SUBTRACT', z, 0.010), M(nt, 'ADD', y, 0.022)), 0.040)   # metres round the gauntlet from the thumb's side over the back
    dx = M(nt, 'SUBTRACT', M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', x, cx)), hx)
    dy = M(nt, 'SUBTRACT', M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', round_, cy)), hy)
    d = M(nt, 'MAXIMUM', dx, dy)                                            # metres outside the tab (minus inside)
    up = M(nt, 'LESS_THAN', x, -0.020)
    tab = M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', _range(nt, d, 0.0005, -0.0003), up), GLOVE_STRAP_ON)
    up = M(nt, 'MULTIPLY', up, GLOVE_STRAP_ON)
    lip = M(nt, 'MULTIPLY', _range(nt, M(nt, 'ABSOLUTE', M(nt, 'ADD', d, 0.0006)), 0.0026, 0.0), up)      # dirt gathers along its edge
    R._blend_in(mat, M(nt, 'MULTIPLY', lip, 0.55), colour=(0.36, 0.34, 0.31), multiply=True)
    tape = _noise(nt, _scaled(nt, rest, (2400.0, 2400.0, 600.0)), 1.0, 1.0, 0.5)
    R._blend_in(mat, tab, colour=GLOVE_STRAP, rough=0.52)
    R._blend_in(mat, M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', tab, _range(nt, tape, 0.45, 0.75)), 0.5), colour=(0.060, 0.060, 0.064))     # its woven face, greyed
    dash2 = M(nt, 'LESS_THAN', M(nt, 'FRACT', M(nt, 'MULTIPLY', M(nt, 'ADD', x, round_), 400.0)), 0.62)
    st_tab = M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', _range(nt, M(nt, 'ABSOLUTE', M(nt, 'ADD', d, 0.0021)), 0.00042, 0.00016), dash2), up)
    R._blend_in(mat, M(nt, 'MULTIPLY', st_tab, 0.8), colour=(0.150, 0.146, 0.135))
    h = M(nt, 'ADD', h, M(nt, 'ADD', M(nt, 'MULTIPLY', tab, 0.00085), M(nt, 'MULTIPLY', st_tab, -0.00020)))
    done += 1
    web = nt.nodes.new("ShaderNodeVectorMath")
    web.operation = 'DISTANCE'
    nt.links.new(rest, web.inputs[0])
    web.inputs[1].default_value = (0.056, 0.036, -0.004)                    # the web between the thumb and the first finger, on the back
    pinch = _noise(nt, _scaled(nt, rest, (70.0, 150.0, 70.0)), 1.0, 2.0, 0.5, 1.2)
    fold = M(nt, 'MULTIPLY', _range(nt, M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', pinch, 0.5)), 0.11, 0.0), _range(nt, web.outputs["Value"], 0.036, 0.010))
    h = M(nt, 'ADD', h, M(nt, 'MULTIPLY', fold, -0.00050))
    R._blend_in(mat, M(nt, 'MULTIPLY', fold, 0.07), colour=(0.48, 0.47, 0.45), multiply=True)   # relief, hardly a tone: drawn dark they read as a print
    if "pad" in have:
        h = M(nt, 'ADD', h, M(nt, 'MULTIPLY', _attr(nt, "pad"), 0.00055))  # the padding stands up over each knuckle
    _more_bump(mat, R, h)
    # 3b. the maker's mark printed on the little finger's side of the gauntlet (the side of the left one this camera sees): two
    # slanted bars of pale ink, cracked and rubbed thin
    if GLOVE_MARK_ON:
        round_ = M(nt, 'MULTIPLY', M(nt, 'ARCTAN2', M(nt, 'SUBTRACT', z, 0.010), M(nt, 'MULTIPLY', M(nt, 'ADD', y, 0.022), -1.0)), 0.040)   # metres round the gauntlet from the little finger's side (plus: towards the back)
        slant = M(nt, 'ADD', x, M(nt, 'MULTIPLY', round_, 0.35))
        bars = M(nt, 'MAXIMUM', _range(nt, M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', slant, GLOVE_MARK[0])), 0.0030, 0.0022),
                 _range(nt, M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', slant, GLOVE_MARK[0] + 0.0085)), 0.0022, 0.0015))
        span = _range(nt, M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', round_, GLOVE_MARK[1])), GLOVE_MARK[2] + 0.0006, GLOVE_MARK[2] - 0.0006)
        thin = _range(nt, _noise(nt, rest, 210.0, 3.0, 0.65), 0.34, 0.62, 0.10, 0.85)
        R._blend_in(mat, M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', bars, span), thin), colour=(0.27, 0.265, 0.245), rough=0.62)
        done += 1
    # 4. the knuckle panels, a second tone inside their stitched outlines
    if "pad" in have:
        R._blend_in(mat, M(nt, 'MULTIPLY', _attr(nt, "pad"), GLOVE_PANEL_MOST, clamp=True), colour=GLOVE_PANEL, multiply=True)
        done += 1
    # 5. the pads of the fingers and the heel of the hand: dark with what they hold, and polished
    if "wear" in have:
        w = M(nt, 'MULTIPLY', _range(nt, _attr(nt, "wear"), 0.25, 0.85), _range(nt, _noise(nt, rest, 120.0, 3.0, 0.6), 0.25, 0.70, 0.45, 1.0))
        R._blend_in(mat, M(nt, 'MULTIPLY', w, 0.55), colour=(0.50, 0.47, 0.43), rough=0.47, multiply=True)
        done += 1
    # 6. the seams, last, so that nothing lies over them: two cut edges standing up, pale and fuzzy, rubbed dark in places
    if "sd" in have and "sm" in have:
        sd = _attr(nt, "sd")                                                    # the kit raises the ridge on the seam's positive side, 1.3 mm off the line
        ridge = M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', _range(nt, sd, 0.0001, 0.0008), _range(nt, sd, 0.0025, 0.0016)), _attr(nt, "sm"))
        fuzz = _range(nt, _noise(nt, rest, 420.0, 2.0, 0.6), 0.25, 0.75, 0.55, 1.0)
        rub = _range(nt, _noise(nt, rest, 38.0, 2.0, 0.55), 0.40, 0.72, 1.0, 0.30)
        R._blend_in(mat, M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', ridge, fuzz), M(nt, 'MULTIPLY', rub, GLOVE_PIPING_MOST)), colour=GLOVE_PIPING, rough=0.92)
        # and the line of shadow and dirt at the ridge's foot, on its other side: it is what parts two fingers that lie together
        foot = M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', _range(nt, sd, 0.0003, -0.0003), _range(nt, sd, -0.0016, -0.0007)), _attr(nt, "sm"))
        R._blend_in(mat, M(nt, 'MULTIPLY', foot, 0.62), colour=(0.30, 0.29, 0.27), multiply=True)
        done += 1
    return done


def shell_history(fig, R):
    """A helmet that has been in and out of cars: hairline scratches in the clear coat (two families of long thin
    lines, in patches: where it is put down and where the belts and the cage's padding rub), and a few stone chips
    down to the pale primer, each with a dull rim. Roughness, a breath of grey and the chips only: no surface moves."""
    mat = fig.materials.get("helmet.paint")
    if mat is None or R._principled(mat) is None:
        return 0
    nt = mat.node_tree
    M = R._math
    rest = _attr(nt, "rest", "Vector")
    hair = None
    for k, (rot, scale, lo) in enumerate((((0.33, 0.0, 0.0), (60.0, 7.0, 150.0), 0.52), ((-0.62, 0.0, 0.0), (70.0, 9.0, 120.0), 0.56))):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = rot
        nt.links.new(rest, mp.inputs["Vector"])
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.feature = 'DISTANCE_TO_EDGE'
        nt.links.new(_scaled(nt, mp.outputs["Vector"], scale), vor.inputs["Vector"])
        vor.inputs["Scale"].default_value, vor.inputs["Randomness"].default_value = 1.0, 1.0
        line = _range(nt, vor.outputs["Distance"], 0.020, 0.005)                 # 0.1 to 0.2 mm wide, running fore and aft along the flank
        where = _range(nt, _noise(nt, rest, 14.0 + 9.0 * k, 2.0, 0.55), lo, lo + 0.10)
        f = M(nt, 'MULTIPLY', line, where)
        hair = f if hair is None else M(nt, 'MAXIMUM', hair, f)
    R._blend_socket(mat, "Coat Roughness", M(nt, 'MULTIPLY', hair, 0.9), 0.55)
    R._blend_in(mat, M(nt, 'MULTIPLY', hair, 0.30), colour=(0.12, 0.115, 0.11))
    # stone chips: few, 1 to 3 mm, uneven
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = 'F1'
    nt.links.new(_scaled(nt, rest, (1.0, 1.0, 1.3)), vor.inputs["Vector"])
    vor.inputs["Scale"].default_value, vor.inputs["Randomness"].default_value = 90.0, 1.0     # cells of 11 mm; the shell cuts few of their cores
    csep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vor.outputs["Color"], csep.inputs[0])
    few = M(nt, 'GREATER_THAN', csep.outputs[1], 0.58)
    size = M(nt, 'ADD', 0.02, M(nt, 'MULTIPLY', csep.outputs[0], 0.075))
    ragged = M(nt, 'ADD', vor.outputs["Distance"], M(nt, 'MULTIPLY', M(nt, 'SUBTRACT', _noise(nt, rest, 520.0, 2.0, 0.6), 0.5), 0.10))
    chip = M(nt, 'MULTIPLY', M(nt, 'GREATER_THAN', size, ragged), few)
    rim = M(nt, 'MULTIPLY', _range(nt, M(nt, 'SUBTRACT', ragged, size), 0.018, 0.0), few)
    R._blend_socket(mat, "Coat Roughness", M(nt, 'MULTIPLY', rim, 0.8), 0.5)
    R._blend_in(mat, chip, colour=(0.115, 0.110, 0.100), rough=0.8)
    R._blend_socket(mat, "Coat Weight", chip, 0.0)
    return 3


def suit_use(fig, R):
    """The suit as worn cloth: the stitching is not a ruled dashed line (stretches of it are sunk, soiled or pulled),
    the sleeves carry the small crossing wrinkles of thick cloth that has been bent a thousand times, and the tops of
    the forearms and the elbows are a little faded."""
    mat = fig.materials.get("cloth")
    if mat is None or R._principled(mat) is None:
        return 0
    nt = mat.node_tree
    M = R._math
    rest = _attr(nt, "rest", "Vector")
    done = 0
    # the thread: find the kit's mix that lays the stitches over the cloth and let soil and tension take part of them
    b = R._principled(mat)
    node, hops = (b.inputs["Base Color"].links[0].from_node if b.inputs["Base Color"].links else None), 0
    thread_mix = None
    while node is not None and hops < 60:
        hops += 1
        if node.type == 'MIX' and node.data_type == 'RGBA' and not node.inputs[7].links and node.inputs[0].links:
            c = node.inputs[7].default_value
            if c[2] > c[0] * 1.25 and c[2] > 0.12 and node.blend_type == 'MIX':          # the kit's bluish thread
                thread_mix = node
                break
        nxt = node.inputs[6].links[0].from_node if (node.type == 'MIX' and node.inputs[6].links) else None
        node = nxt
    if thread_mix is not None:
        sink = _range(nt, _noise(nt, rest, 46.0, 3.0, 0.6), 0.34, 0.66, 0.12, 1.0)
        single = _range(nt, _noise(nt, rest, 700.0, 1.0, 0.5), 0.30, 0.60, 0.45, 1.0)
        src = thread_mix.inputs[0].links[0].from_socket
        nt.links.new(M(nt, 'MULTIPLY', src, M(nt, 'MULTIPLY', sink, single)), thread_mix.inputs[0])
        thread_mix.inputs[7].default_value = (0.105, 0.115, 0.135, 1.0)
        done += 1
    # small crossing wrinkles everywhere on the sleeves and the trunk (relief only; the cloth's surface stays)
    w1 = _noise(nt, _scaled(nt, rest, (24.0, 15.0, 48.0)), 1.0, 1.0, 0.45, 0.7)
    w2 = _noise(nt, _scaled(nt, rest, (52.0, 19.0, 21.0)), 1.0, 1.0, 0.45, 0.5)
    wr = M(nt, 'MAXIMUM', _range(nt, M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', w1, 0.5)), 0.15, 0.0),
           _range(nt, M(nt, 'ABSOLUTE', M(nt, 'SUBTRACT', w2, 0.5)), 0.12, 0.0, 0.0, 0.7))
    patchy = _range(nt, _noise(nt, rest, 7.0, 2.0, 0.5), 0.36, 0.64, 0.25, 1.0)
    wr = M(nt, 'MULTIPLY', wr, patchy)
    _more_bump(mat, R, M(nt, 'MULTIPLY', wr, -0.0010))
    R._blend_in(mat, M(nt, 'MULTIPLY', wr, 0.09), colour=(0.55, 0.55, 0.56), multiply=True)
    done += 1
    # faded where it is bent and rubbed: the elbows and the tops of the forearms
    J = fig.body.J
    fade = None
    for key in ("elbow.R", "elbow.L", "wrist.R", "wrist.L"):
        if key not in J:
            continue
        dist = nt.nodes.new("ShaderNodeVectorMath")
        dist.operation = 'DISTANCE'
        nt.links.new(rest, dist.inputs[0])
        dist.inputs[1].default_value = tuple(float(v) for v in np.asarray(J[key], float)[:3])
        g = _range(nt, dist.outputs["Value"], 0.16, 0.03)
        fade = g if fade is None else M(nt, 'MAXIMUM', fade, g)
    if fade is not None:
        cloud = _range(nt, _noise(nt, rest, 19.0, 3.0, 0.6), 0.35, 0.70)
        R._blend_in(mat, M(nt, 'MULTIPLY', M(nt, 'MULTIPLY', fade, cloud), 0.22), colour=(0.060, 0.061, 0.066), rough=0.86)
        done += 1
    return done


def webbing_use(fig, R):
    """The belts' webbing at this distance: the herringbone is a fine weave, not a drawn pattern (its contrast and
    relief are taken down to what a camera resolves), and the belt is puckered across where it is pulled tight over
    the yoke, with soil in clouds along it."""
    mat = fig.materials.get("harness.webbing")
    if mat is None or R._principled(mat) is None:
        return 0
    nt = mat.node_tree
    M = R._math
    done = 0
    for n in nt.nodes:
        if n.type == 'MIX' and n.data_type == 'RGBA' and n.inputs[0].links and n.inputs[0].links[0].from_node.type == 'MATH':
            f = n.inputs[0].links[0].from_node
            if f.operation == 'MULTIPLY' and not f.inputs[1].links and abs(f.inputs[1].default_value - 0.5) < 1e-6:
                f.inputs[1].default_value = 0.24
                done += 1
        if n.type == 'MATH' and n.operation == 'MULTIPLY' and not n.inputs[1].links and abs(n.inputs[1].default_value - 0.00016) < 1e-7:
            n.inputs[1].default_value = 0.00008
            done += 1
    har = fig.parts.get("harness")
    if har is not None and "su" in har.data.attributes and "sv" in har.data.attributes:
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(M(nt, 'MULTIPLY', _attr(nt, "su"), 55.0), comb.inputs[0])
        nt.links.new(M(nt, 'MULTIPLY', _attr(nt, "sv"), 0.8), comb.inputs[1])
        puck = _noise(nt, comb.outputs[0], 1.0, 2.0, 0.55, 0.6)
        _more_bump(mat, R, M(nt, 'MULTIPLY', M(nt, 'SUBTRACT', puck, 0.5), 0.0009))
        comb2 = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(M(nt, 'MULTIPLY', _attr(nt, "su"), 9.0), comb2.inputs[0])
        nt.links.new(M(nt, 'MULTIPLY', _attr(nt, "sv"), 1.6), comb2.inputs[1])
        soil = _range(nt, _noise(nt, comb2.outputs[0], 1.0, 3.0, 0.6), 0.40, 0.70, 0.0, 0.45)
        R._blend_in(mat, soil, colour=(0.52, 0.49, 0.45), multiply=True)
        done += 1
    return done
