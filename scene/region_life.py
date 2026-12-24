"""Animate loose leaves, roadside details and motion in the cabin."""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

import base
import world as W

if os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit") not in sys.path:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"))

ID = "LIFE"
# ---- counts and seeds ---------------------------------------------------------------------------------------
N_LEAVES, N_STUCK, N_FLYERS, N_FALLING = 460, 40, 5, 66
LEAF_LIFT = float(os.environ.get("LIFE_LEAF_LIFT", "0"))   # test only: LIFE_LEAF_LIFT=0.011 shows the leaves over the stand-in road (it lies 10 mm high)
N_LITTER = 5200                                     # the birch room's fallen leaves along the tarmac's edges: one mesh, they stay
SEED_LEAVES, SEED_CARD, SEED_STRAP, SEED_MARSHAL, SEED_CROWS, SEED_TAPE, SEED_UMBRELLA = 41, 7, 3, 19, 23, 29, 31
LEAF_RESET = 0.5
LEAF_S0, LEAF_S1 = 535.0, 620.0                     # the bright room among the birches
LEAF_OPEN_S, LEAF_TAIL = 598.0, 24.0
                                                    # reference's clean wet road has it; from there on also on the crown and pressed into the wheel tracks, thinning out over LEAF_TAIL m past the room
CROW_S, CROW_D = (694.0, 698.5), (0.55, -0.9)       # where the two crows stand, before the ford at s 726
CROW_FLEE_M = (96.0, 62.0)                          # the car's distance at which each lifts off (the second is slower)
PIGEON_S, PIGEON_D, N_PIGEONS, PIGEON_FLEE_M = 884.0, -5.2, 6, 92.0
UMBRELLA_AXIS = (0.22, -0.70, 0.68)                  # ferrule's direction (along the road, to the left, up): seen in profile from the car, canopy over shaft
MARSHAL_LUMPS = 0.014                                # depth of the lumps in the marshal's coat, m (0.035 read as armour plates)
HOOD_DRAPE = 0.16                                    # how far the hood widens from the head down onto the shoulders (a flared collar read as a helmet's brim)
SHOULDER_IN = 0.035                                  # the sleeves' tops set into the coat by this much, m (standing proud they read as shoulder plates)
FLAG_HANG = (0.10, 0.03, -0.47)                      # the furled flag from the hand to its tip, in the marshal's frame, m
MARSHAL_COAT = (0.06, 0.10, 0.165)
MARSHAL_S, MARSHAL_D = 1061.6, -4.9                 # beside the taped gate (world.MARKS gate at s 1066.5, d -4.5)
UMBRELLA_S, UMBRELLA_D = 1066.0, -3.0
TAPE_STAKES = ((986.0, 3.3, 0.9), (1074.0, -4.1, -0.7))   # (s, d, lean) of my two stakes with a wrapped tape end
WIND = Vector((0.82, -0.57, 0.0))                   # the wind of the day, world direction (weak, gusting)

AIR_PANEL = 0.05                                    # m of air kept between a leaf's outermost point and the car's panels
AIR_DX, AIR_NT = 0.05, 36                           # the panels' outline is read by slabs of 5 cm along the car and 5 degrees round the car's line on the road
AIR_NOSE, AIR_WAKE = 1.2, 3.0                       # at speed the air begins to part this far ahead of the bumper (a bluff body's reach upstream: about its height) and has closed again this far behind the tail (two heights)
AIR_SLOW, AIR_FAST = 3.0, 15.0                      # m/s of the car: from the second on a falling leaf rides the stream surfaces; at the first and below it only lands on the panels and slides off
AIR_HARD = (16, 0.15, 0.30)                         # that landing (and every thrown leaf, whose keys are a path in the car's flow already): sharpness of the push-out, its short caps ahead of the nose and behind the tail (m)
AIR_FAR = (3.0, 6.0)                                # m from the car's line: the parting is whole inside the first and has faded out at the second
AIR_SMOOTH = 0.20                                   # m: for the stream surfaces the outline is evened along the car over this much either way (never made smaller): a mirror is a swell in the leaf's way, not a kick
AIR_STEP = 0.125                                    # frames between the baked keys (the car goes 0.16 m in one; a chord of that over a 0.5 m curve sags 6 mm, inside AIR_PANEL)
AIR_FLOOR, AIR_LIE, AIR_RISE = 0.10, 0.02, 0.3      # a leaf lower than the first (m over its ground) when the car's outline comes over it stays under the floor: no higher than the second while the car is over it; behind the tail it may rise 0.3 m per m the car has gone (9 m/s at 30 m/s: the wake's draught, not a jump)
# ---- the cabin, car frame -----------------------------------------------------------------------------------
STRAP_W, STRAP_T, STRAP_TWIST = 0.025, 0.0017, 2.7  # webbing 25 mm wide, 1.7 mm thick; the tail's twist in radians
BAR_OFF = (-0.02, 0.0, 0.07)                        # the header bar's centre from STRAP_PIVOT (base.py: cage_a tops at x 0.18, z 1.34)
CABIN_STRAP = False
CABIN_CARD = False
CARD_PIVOT = (0.330, -0.572, 0.905)                 # the card's clip hangs from a tie on the right A-bar of the cage
CARD_SIZE = (0.105, 0.21)
LEAD_PLUG = (-0.07, 0.112, -0.062)                  # the plug on the helmet's left rear, in RIG_head's space
LEAD_BELLY = (-0.16, 0.23, -0.14)
LEAD_TURNS, LEAD_R, LEAD_WIRE = 62, 0.0052, 0.0024  # coils, coil radius, wire radius
LEAD_SWING = 0.35                                   # how much of RIG_cable's swing the belly takes


# =================================================== helpers =================================================
def _coll():
    return base._coll(ID)


def _obj(name, verts, faces, mat=None, parent=None, smooth=True, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(f) for f in faces])
    if uvs is not None:
        uv = me.uv_layers.new(name="UVMap")
        flat = []
        for p in me.polygons:
            for vi in p.vertices:
                flat.extend(uvs[vi])
        uv.data.foreach_set("uv", flat)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    o = bpy.data.objects.new(name, me)
    _coll().objects.link(o)
    if mat is not None:
        me.materials.append(mat)
    if parent is not None:
        o.parent = parent
    return o


def _empty(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.02
    o.rotation_mode = 'XYZ'
    _coll().objects.link(o)
    o.parent = parent
    o.location = loc
    return o


def _box_mesh(size, off=(0, 0, 0)):
    x, y, z = (s / 2 for s in size)
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    v = [(a + off[0], b + off[1], c + off[2]) for a, b, c in v]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return v, f


def _bevel(o, w=0.0006, seg=2):
    m = o.modifiers.new("bevel", 'BEVEL')
    m.width, m.segments, m.limit_method = w, seg, 'ANGLE'
    return m


def _tube(path, r, n=8, cap=True):
    """verts, faces of a round tube along a list of points."""
    P = [Vector(p) for p in path]
    V, F = [], []
    up = Vector((0, 0, 1))
    prev = None
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        a = (prev if prev is not None else (up if abs(t.z) < 0.9 else Vector((1, 0, 0))))
        a = (a - t * a.dot(t)).normalized()
        b = t.cross(a)
        prev = a
        rr = r[i] if isinstance(r, (list, tuple)) else r
        for k in range(n):
            ph = 2 * math.pi * k / n
            V.append(p + (a * math.cos(ph) + b * math.sin(ph)) * rr)
    for i in range(len(P) - 1):
        for k in range(n):
            F.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
    if cap:
        F.append(tuple(range(n - 1, -1, -1)))
        F.append(tuple((len(P) - 1) * n + k for k in range(n)))
    return V, F


def _ribbon(centres, sides, half_w, nu=6):
    """A strip: centre points, unit vectors across it, half width. Returns verts, faces, uvs (u across 0..1, v metres)."""
    V, F, UV = [], [], []
    v_m = 0.0
    for i, (c, s) in enumerate(zip(centres, sides)):
        c, s = Vector(c), Vector(s)
        if i:
            v_m += (c - Vector(centres[i - 1])).length
        hw = half_w[i] if isinstance(half_w, (list, tuple)) else half_w
        for k in range(nu + 1):
            u = k / nu
            V.append(c + s * (u * 2 - 1) * hw)
            UV.append((u, v_m))
    for i in range(len(centres) - 1):
        for k in range(nu):
            a = i * (nu + 1) + k
            F.append((a, a + 1, a + nu + 2, a + nu + 1))
    return V, F, UV


def _sm(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# ---- materials ----------------------------------------------------------------------------------------------
def _pset(b, **kw):
    for k, v in kw.items():
        name = k.replace("_", " ")
        if name in b.inputs:
            b.inputs[name].default_value = v


def _mat(name, rgb=(0.5, 0.5, 0.5), rough=0.6, metal=0.0, **kw):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    _pset(b, **kw)
    return m


def _math(nt, op, a, b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = float(x)
        else:
            nt.links.new(x, n.inputs[i])
    return n.outputs[0]


def _noise(nt, scale, detail=3.0, vec=None, rough=0.55):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    if vec is not None:
        nt.links.new(vec, n.inputs["Vector"])
    return n.outputs["Fac"]


def _ramp(nt, fac, stops):
    n = nt.nodes.new("ShaderNodeValToRGB")
    el = n.color_ramp.elements
    while len(el) < len(stops):
        el.new(0.5)
    for e, (p, c) in zip(el, stops):
        e.position = p
        e.color = (*c, 1.0) if len(c) == 3 else c
    nt.links.new(fac, n.inputs["Fac"])
    return n.outputs["Color"]


def _mixc(nt, fac, a, b, mode='MIX'):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = 'RGBA'
    n.blend_type = mode
    for sock, x in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(x, (int, float)):
            sock.default_value = float(x)
        elif isinstance(x, (tuple, list)):
            sock.default_value = (*x, 1.0) if len(x) == 3 else x
        else:
            nt.links.new(x, sock)
    return n.outputs[2]


def _bump(nt, b, height, strength=0.4, dist=0.001):
    n = nt.nodes.new("ShaderNodeBump")
    n.inputs["Strength"].default_value = strength
    n.inputs["Distance"].default_value = dist
    nt.links.new(height, n.inputs["Height"])
    nt.links.new(n.outputs["Normal"], b.inputs["Normal"])


def _uv(nt):
    n = nt.nodes.new("ShaderNodeUVMap")
    s = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(n.outputs["UV"], s.inputs[0])
    return n.outputs["UV"], s.outputs[0], s.outputs[1]


def mat_webbing():
    """Worn grey-khaki webbing: ribs across, two dark tracer threads, dirty selvedge, a little light through it."""
    name = "LIFE_webbing"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = _mat(name, (0.23, 0.22, 0.19), 0.85)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    uv, u, v = _uv(nt)
    zig = _math(nt, 'ABSOLUTE', _math(nt, 'SUBTRACT', _math(nt, 'FRACT', _math(nt, 'MULTIPLY', u, 3.0)), 0.5))   # chevrons: 3 across
    rib = _math(nt, 'SINE', _math(nt, 'ADD', _math(nt, 'MULTIPLY', v, 2 * math.pi / 0.0021), _math(nt, 'MULTIPLY', zig, 34.0)))
    warp = _math(nt, 'SINE', _math(nt, 'MULTIPLY', u, 2 * math.pi * 38))                      # the warp threads, 0.65 mm
    h = _math(nt, 'ADD', _math(nt, 'MULTIPLY', rib, 0.7), _math(nt, 'MULTIPLY', warp, 0.3))
    obj = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    dirt = _noise(nt, 55.0, 5.0, obj)
    fuzz = _noise(nt, 2600.0, 2.0, obj)
    edge = _math(nt, 'ABSOLUTE', _math(nt, 'SUBTRACT', u, 0.5))                             # 0 middle .. 0.5 selvedge
    tr = _math(nt, 'LESS_THAN', _math(nt, 'ABSOLUTE', _math(nt, 'SUBTRACT', edge, 0.30)), 0.046)   # two woven stripes, 2.3 mm
    tr = _math(nt, 'MULTIPLY', tr, _math(nt, 'ADD', 0.5, _math(nt, 'MULTIPLY', rib, 0.22)))            # broken by the weft, faded
    col = _ramp(nt, dirt, [(0.25, (0.105, 0.10, 0.085)), (0.55, (0.26, 0.245, 0.20)), (0.85, (0.36, 0.34, 0.28))])
    col = _mixc(nt, tr, col, (0.05, 0.052, 0.045))
    col = _mixc(nt, _math(nt, 'MULTIPLY', _math(nt, 'GREATER_THAN', edge, 0.44), 0.6), col, (0.07, 0.065, 0.055))
    col = _mixc(nt, _math(nt, 'MULTIPLY', _math(nt, 'ADD', _math(nt, 'MULTIPLY', h, 0.5), 0.5), 0.16), col, (0.02, 0.02, 0.02), 'MULTIPLY')
    nt.links.new(col, b.inputs["Base Color"])
    _bump(nt, b, _math(nt, 'ADD', h, _math(nt, 'MULTIPLY', fuzz, 0.9)), 0.45, 0.0003)
    _pset(b, Sheen_Weight=0.5, Sheen_Roughness=0.6, Specular_IOR_Level=0.2)
    return m


def mat_steel(name="LIFE_steel", base=(0.42, 0.42, 0.41), rough=0.38):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = _mat(name, base, rough, 1.0)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    obj = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    n1 = _noise(nt, 420.0, 6.0, obj, 0.7)
    n2 = _noise(nt, 60.0, 3.0, obj)
    nt.links.new(_ramp(nt, n2, [(0.3, tuple(c * 0.45 for c in base)), (0.62, base), (0.9, (0.30, 0.22, 0.14))]), b.inputs["Base Color"])
    nt.links.new(_math(nt, 'ADD', rough - 0.12, _math(nt, 'MULTIPLY', n1, 0.38)), b.inputs["Roughness"])
    _bump(nt, b, n1, 0.25, 0.0002)
    return m


def mat_plastic(name, rgb, rough=0.42, wetable=False):
    m = bpy.data.materials.get(name)
    if m:
        return m
    if wetable and base.wet():
        rgb, rough = tuple(c * 0.72 for c in rgb), rough * 0.45
    m = _mat(name, rgb, rough)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    obj = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    n = _noise(nt, 90.0, 5.0, obj)
    nt.links.new(_math(nt, 'ADD', rough * 0.7, _math(nt, 'MULTIPLY', n, rough * 0.7)), b.inputs["Roughness"])
    nt.links.new(_mixc(nt, _math(nt, 'MULTIPLY', n, 0.5), rgb, tuple(c * 0.5 for c in rgb)), b.inputs["Base Color"])
    return m


# =================================================== the cabin ===============================================
def strap_end(car, rig):
    """A loose webbing tail on RIG_strap (hangs along local -Z for W.STRAP_LEN): twisted, a crimped steel tip,     frayed where the weave opens."""
    rng = np.random.default_rng(SEED_STRAP)
    web, steel = mat_webbing(), mat_steel()
    L, hw = W.STRAP_LEN - 0.016, STRAP_W / 2
    n = 72
    cen, sid = [], []
    for i in range(n + 1):
        v = i / n
        tw = STRAP_TWIST * _sm((v - 0.22) / 0.5)
        x = 0.011 * math.sin(v * 3.6 + 0.4) * v + 0.0025 * math.sin(v * 9.0)     # the curl it kept from being rolled up
        y = 0.006 * math.sin(v * 2.7 + 1.0) * v
        cen.append((x, y, -L * v))
        sid.append((math.sin(tw), math.cos(tw), 0.05 * math.sin(v * 7.0)))
    sid = [Vector(s).normalized() for s in sid]
    hws = [hw * (1.0 + 0.03 * math.sin(i * 0.9) - (0.05 * _sm((i / n - 0.9) / 0.1))) for i in range(n + 1)]
    V, F, UV = _ribbon(cen, sid, hws, nu=8)
    tail = _obj("LIFE_strap_tail", V, F, web, rig, uvs=UV)
    s = tail.modifiers.new("thick", 'SOLIDIFY')
    s.thickness, s.offset = STRAP_T, 0.0
    # the sewn fold above the tip: a second layer, 24 mm
    c2, s2 = [], []
    for i in range(n - 9, n + 1):
        nrm = Vector((0, 0, -1)).cross(sid[i]).normalized()
        c2.append(Vector(cen[i]) + nrm * (STRAP_T * 1.05))
        s2.append(sid[i])
    V, F, UV = _ribbon(c2, s2, hw * 0.97, nu=8)
    fold = _obj("LIFE_strap_fold", V, F, web, rig, uvs=[(u, v + 0.31) for u, v in UV])
    s = fold.modifiers.new("thick", 'SOLIDIFY')
    s.thickness, s.offset = STRAP_T, 0.0
    # bar-tack stitches across the fold (pale thread, worn)
    thread = _mat("LIFE_thread", (0.42, 0.38, 0.27), 0.9)
    V, F = [], []
    nrm_e = Vector((0, 0, -1)).cross(sid[n - 5]).normalized()
    for row, i in enumerate((n - 8, n - 7, n - 3)):
        for k in range(11):
            a = Vector(cen[i]) + sid[i] * ((k / 10 * 2 - 1) * hw * 0.8) + nrm_e * (STRAP_T * 1.65)
            d = Vector((0, 0, -0.0026 if (k + row) % 2 else 0.0026)) + sid[i] * 0.0012
            b0 = len(V)
            w_ = sid[i] * 0.00035
            V += [a - w_, a + w_, a + d + w_, a + d - w_]
            F.append((b0, b0 + 1, b0 + 2, b0 + 3))
    _obj("LIFE_strap_stitch", V, F, thread, rig, smooth=False)
    # the steel tip: a crimped plate over the end, two rivets, edges knocked
    end, es = Vector(cen[-1]), sid[-1]
    en = Vector((0, 0, -1)).cross(es).normalized()
    M = Matrix((es, en, Vector((0, 0, 1)))).transposed().to_4x4()
    M.translation = end + Vector((0, 0, -0.006))
    v, f = _box_mesh((STRAP_W + 0.003, 0.0052, 0.017))
    tip = _obj("LIFE_strap_tip", v, f, steel, rig, smooth=False)
    tip.matrix_local = M
    _bevel(tip, 0.0009, 3)
    V, F = [], []
    for sx in (-0.0075, 0.0075):
        b0 = len(V)
        for k in range(10):
            a = 2 * math.pi * k / 10
            V.append((sx + 0.0021 * math.cos(a), -0.0026, 0.0021 * math.sin(a) + 0.001))
            V.append((sx + 0.0012 * math.cos(a), -0.0036, 0.0012 * math.sin(a) + 0.001))
        for k in range(10):
            F.append((b0 + 2 * k, b0 + 2 * ((k + 1) % 10), b0 + 2 * ((k + 1) % 10) + 1, b0 + 2 * k + 1))
        F.append(tuple(b0 + 2 * k + 1 for k in range(10)))
    rv = _obj("LIFE_strap_rivets", V, F, mat_steel("LIFE_steel_dull", (0.30, 0.29, 0.27), 0.5), rig)
    rv.matrix_local = M
    # frayed: threads that left the weave at the cut end and along one selvedge
    V, F = [], []
    fib = _mat("LIFE_fibre", (0.30, 0.285, 0.235), 0.95)
    for k in range(34):
        if k < 22:                                   # under the tip
            p = end + es * rng.uniform(-hw, hw) + Vector((0, 0, -0.0145)) + en * rng.uniform(-0.001, 0.001)
            d = Vector((rng.normal(0, 0.35), rng.normal(0, 0.35), -1.0)).normalized()
            ln = rng.uniform(0.004, 0.017)
        else:                                        # along the selvedge near the end
            i = int(rng.uniform(n * 0.62, n - 10))
            sg = 1 if rng.random() < 0.75 else -1
            p = Vector(cen[i]) + sid[i] * (sg * hws[i])
            d = (sid[i] * sg * 0.8 + Vector((rng.normal(0, 0.3), rng.normal(0, 0.3), -0.7))).normalized()
            ln = rng.uniform(0.003, 0.010)
        side = d.cross(Vector((rng.normal(), rng.normal(), rng.normal()))).normalized() * 0.00016
        curl = Vector((rng.normal(0, 0.4), rng.normal(0, 0.4), 0))
        b0 = len(V)
        for j in range(5):
            t = j / 4
            q = p + d * (ln * t) + curl * (ln * t * t * 0.5)
            V += [q - side * (1 - 0.7 * t), q + side * (1 - 0.7 * t)]
        for j in range(4):
            F.append((b0 + 2 * j, b0 + 2 * j + 1, b0 + 2 * j + 3, b0 + 2 * j + 2))
    fray = _obj("LIFE_strap_fray", V, F, fib, rig, smooth=False)
    try:
        _strap_flex(rig, [tail, fold, bpy.data.objects["LIFE_strap_stitch"], fray], [tip, rv])
    except Exception as e:                                # then it stays a rigid tail on RIG_strap, which is still the data's
        print("LIFE strap: no flex (%s)" % e)

    piv = Vector(W.STRAP_PIVOT)
    c = piv + Vector(BAR_OFF)
    R = W.CAGE_TUBE_R + 0.0035
    bpt = piv + Vector((0, 0, 0.012))
    dv = bpt - c
    al = math.acos(min(1.0, R / dv.length))
    a0 = math.atan2(dv.z, dv.x)
    pts = [bpt]
    na = 28
    for k in range(na + 1):
        a = a0 + al + (2 * math.pi - 2 * al) * k / na
        pts.append(c + Vector((math.cos(a), 0, math.sin(a))) * R)
    pts.append(bpt + Vector((0.0025, 0, 0)))
    V, F, UV = _ribbon(pts, [Vector((0, 1, 0))] * len(pts), hw, nu=8)
    loop = _obj("LIFE_strap_loop", V, F, web, car, uvs=[(u, v + 0.5) for u, v in UV])
    s = loop.modifiers.new("thick", 'SOLIDIFY')
    s.thickness, s.offset = STRAP_T, 0.0
    dull = mat_steel("LIFE_steel_dull", (0.30, 0.29, 0.27), 0.5)
    bw = STRAP_W + 0.008
    parts = [("back", (0.0016, bw, 0.034), (0.0052, 0, 0.004), (0, 0, 0), steel),          # the pressed back plate (far side)
             ("cheek_a", (0.0125, 0.0016, 0.026), (-0.0002, bw / 2, 0.006), (0, 0, 0), steel),
             ("cheek_b", (0.0125, 0.0016, 0.026), (-0.0002, -bw / 2, 0.006), (0, 0, 0), steel),
             ("cam", (0.0075, STRAP_W + 0.002, 0.012), (-0.0018, 0, 0.010), (0, 0.35, 0), dull),   # the toothed cam on its pin
             ("tab", (0.0016, STRAP_W - 0.004, 0.024), (-0.0085, 0, -0.004), (0, -0.42, 0), dull)]  # the thumb tab, worn bright at its lip
    for nm, size, loc, rot, mt in parts:
        v, f = _box_mesh(size)
        o = _obj("LIFE_strap_buckle_" + nm, v, f, mt, car, smooth=False)
        o.location = piv + Vector(loc)
        o.rotation_euler = rot
        _bevel(o, 0.0006, 2)
    V, F = _tube([(0, -bw / 2 - 0.0016, 0), (0, bw / 2 + 0.0016, 0)], 0.0021, 10)
    pin = _obj("LIFE_strap_buckle_pin", V, F, dull, car)
    pin.location = piv + Vector((-0.0018, 0, 0.011))
    coil = [(0.0031 * math.cos(a), -bw / 2 + 0.0012 + 0.0052 * a / (2 * math.pi * 7), 0.0031 * math.sin(a)) for a in np.linspace(0, 2 * math.pi * 7, 7 * 10)]
    coil += [(-0.004, coil[-1][1] + 0.0008, -0.012)]                       # the spring's leg on the tab
    V, F = _tube(coil, 0.00042, 5)
    spr = _obj("LIFE_strap_buckle_spring", V, F, mat_steel("LIFE_clip_wire", (0.5, 0.5, 0.48), 0.3), car)
    spr.location = piv + Vector((-0.0018, 0, 0.011))
    v, f = _box_mesh((0.0016, STRAP_W - 0.004, 0.006))
    lip = _obj("LIFE_strap_buckle_lip", v, f, steel, car, smooth=False)        # worn bright where the thumb goes
    lip.location = piv + Vector((-0.0148, 0, -0.0165))
    lip.rotation_euler = (0, -1.15, 0)
    _bevel(lip, 0.0006, 2)
    return tail


def _strap_flex(rig, soft, hard):
    """Webbing is not a stick: the tail bends along its length."""
    cable = bpy.data.objects.get("RIG_cable")
    L = W.STRAP_LEN
    ad = bpy.data.armatures.new("LIFE_strap_arm")
    arm = bpy.data.objects.new("LIFE_strap_arm", ad)
    _coll().objects.link(arm)
    arm.parent = rig
    vl = bpy.context.view_layer
    vl.update()
    vl.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    cuts = (0.0, 0.40, 0.72, 1.0)
    prev = None
    for k in range(3):
        eb = ad.edit_bones.new("b%d" % k)
        eb.head, eb.tail = (0, 0, -L * cuts[k]), (0, 0, -L * cuts[k + 1])
        eb.align_roll(Vector((0, 1, 0)))                  # bone X = the rig's X, bone Z = the rig's Y
        if prev is not None:
            eb.parent, eb.use_connect = prev, True
        prev = eb
    bpy.ops.object.mode_set(mode='OBJECT')
    if cable is not None:
        for name, gain in (("b1", 0.22), ("b2", 0.34)):
            c = arm.pose.bones[name].constraints.new('TRANSFORM')
            c.target = cable
            c.target_space = c.owner_space = 'LOCAL'
            c.map_from = c.map_to = 'ROTATION'
            c.from_min_x_rot, c.from_max_x_rot, c.from_min_y_rot, c.from_max_y_rot = -1.5, 1.5, -1.5, 1.5
            c.map_to_x_from, c.map_to_y_from, c.map_to_z_from = 'X', 'Z', 'Y'
            c.to_min_x_rot, c.to_max_x_rot = -1.5 * gain, 1.5 * gain
            c.to_min_z_rot, c.to_max_z_rot = -1.5 * gain, 1.5 * gain
            c.to_min_y_rot = c.to_max_y_rot = 0.0
    for o in soft:
        groups = [o.vertex_groups.new(name="b%d" % k) for k in range(3)]
        for v in o.data.vertices:
            t = -v.co.z / L
            w2 = _sm((t - 0.62) / 0.2)
            w1 = _sm((t - 0.30) / 0.2) * (1 - w2)
            for g, w_ in zip(groups, (1 - w1 - w2, w1, w2)):
                if w_ > 1e-4:
                    g.add([v.index], w_, 'REPLACE')
        md = o.modifiers.new("flex", 'ARMATURE')
        md.object = arm
        o.modifiers.move(len(o.modifiers) - 1, 0)           # bend first, give it thickness afterwards
    vl.update()
    for o in hard:                                          # the steel tip rides the lowest bone
        mw = o.matrix_world.copy()
        o.parent, o.parent_type, o.parent_bone = arm, 'BONE', "b2"
        vl.update()
        o.matrix_world = mw
    return arm


def _lead_nodes(top, belly_fix, belly_swing, plug, mat):
    ng = bpy.data.node_groups.new("LIFE_lead_nodes", 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, Lk = ng.nodes, ng.links

    def info(ob):
        n = N.new("GeometryNodeObjectInfo")
        n.transform_space = 'RELATIVE'
        n.inputs["Object"].default_value = ob
        return n.outputs["Location"]

    def mth(op, a, b=None):
        n = N.new("ShaderNodeMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = float(x)
            else:
                Lk.new(x, n.inputs[i])
        return n.outputs[0]

    def vm(op, a, b=None, scale=None):
        n = N.new("ShaderNodeVectorMath")
        n.operation = op
        Lk.new(a, n.inputs[0])
        if b is not None:
            Lk.new(b, n.inputs[1])
        if scale is not None:
            Lk.new(scale, n.inputs["Scale"])
        return n.outputs[0]

    mix = N.new("ShaderNodeMix")
    mix.data_type = 'VECTOR'
    mix.inputs[0].default_value = LEAD_SWING
    Lk.new(info(belly_fix), mix.inputs[4])
    Lk.new(info(belly_swing), mix.inputs[5])
    bez = N.new("GeometryNodeCurveQuadraticBezier")
    bez.inputs["Resolution"].default_value = 40
    Lk.new(info(top), bez.inputs["Start"])
    Lk.new(mix.outputs[1], bez.inputs["Middle"])
    Lk.new(info(plug), bez.inputs["End"])
    res = N.new("GeometryNodeResampleCurve")
    res.mode = 'COUNT'
    res.inputs["Count"].default_value = LEAD_TURNS * 11
    Lk.new(bez.outputs["Curve"], res.inputs["Curve"])
    f = N.new("GeometryNodeSplineParameter").outputs["Factor"]
    tan = N.new("GeometryNodeInputTangent").outputs["Tangent"]
    nrm = N.new("GeometryNodeInputNormal").outputs["Normal"]
    bin_ = vm('CROSS_PRODUCT', tan, nrm)
    th = mth('MULTIPLY', f, 2 * math.pi * LEAD_TURNS)
    # straight tails at both ends, and one place where the curl has been pulled out
    def smooth(lo, hi):
        n = N.new("ShaderNodeMapRange")
        n.interpolation_type = 'SMOOTHSTEP'
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
        Lk.new(f, n.inputs["Value"])
        return n.outputs["Result"]
    ends = mth('MULTIPLY', smooth(0.03, 0.09), smooth(0.97, 0.90))
    g = mth('DIVIDE', mth('SUBTRACT', f, 0.61), 0.05)
    pulled = mth('SUBTRACT', 1.0, mth('MULTIPLY', mth('EXPONENT', mth('MULTIPLY', mth('MULTIPLY', g, g), -1.0)), 0.88))
    rad = mth('MULTIPLY', mth('MULTIPLY', ends, pulled), LEAD_R)
    off = vm('ADD', vm('SCALE', nrm, scale=mth('MULTIPLY', mth('COSINE', th), rad)),
             vm('SCALE', bin_, scale=mth('MULTIPLY', mth('SINE', th), rad)))
    sp = N.new("GeometryNodeSetPosition")
    Lk.new(res.outputs["Curve"], sp.inputs["Geometry"])
    Lk.new(off, sp.inputs["Offset"])
    circ = N.new("GeometryNodeCurvePrimitiveCircle")
    circ.inputs["Resolution"].default_value = 6
    circ.inputs["Radius"].default_value = LEAD_WIRE
    c2m = N.new("GeometryNodeCurveToMesh")
    Lk.new(sp.outputs["Geometry"], c2m.inputs["Curve"])
    Lk.new(circ.outputs["Curve"], c2m.inputs["Profile Curve"])
    c2m.inputs["Fill Caps"].default_value = True
    sh = N.new("GeometryNodeSetShadeSmooth")
    Lk.new(c2m.outputs["Mesh"], sh.inputs["Geometry"])
    sm_ = N.new("GeometryNodeSetMaterial")
    sm_.inputs["Material"].default_value = mat
    Lk.new(sh.outputs["Geometry"], sm_.inputs["Geometry"])
    out = N.new("NodeGroupOutput")
    Lk.new(sm_.outputs["Geometry"], out.inputs[0])
    return ng


def intercom_lead(car, cable_rig, head):
    """The curly lead: roof box at CABLE_PIVOT -> round the back of the helmet -> a plug on the helmet's left.
    Its belly takes part of RIG_cable's swing, its end is a child of RIG_head; nothing is keyed."""
    black = mat_plastic("LIFE_lead_black", (0.018, 0.018, 0.02), 0.33)
    piv = Vector(W.CABLE_PIVOT)
    top = _empty("LIFE_lead_top", car, piv + Vector((0, 0.012, -0.006)))
    b_fix = _empty("LIFE_lead_belly_fix", car, piv + Vector(LEAD_BELLY))
    b_sw = _empty("LIFE_lead_belly_swing", cable_rig, LEAD_BELLY)
    plug_e = _empty("LIFE_lead_plug_end", head, Vector(LEAD_PLUG) + Vector((-0.012, 0.012, 0.004)))
    lead = _obj("LIFE_lead", [(0, 0, 0)], [], black, car)
    md = lead.modifiers.new("coil", 'NODES')
    md.node_group = _lead_nodes(top, b_fix, b_sw, plug_e, black)
    # the intercom's amplifier box on the roof with its socket; a moulded plug on the helmet
    v, f = _box_mesh((0.092, 0.062, 0.024))
    box = _obj("LIFE_lead_box", v, f, mat_plastic("LIFE_box_black", (0.03, 0.03, 0.032), 0.5), car, smooth=False)
    box.location = piv + Vector((0.01, -0.012, 0.016))
    _bevel(box, 0.002, 3)
    v, f = _box_mesh((0.05, 0.022, 0.0005))
    lab = _obj("LIFE_lead_box_label", v, f, _mat("LIFE_label_worn", (0.55, 0.53, 0.46), 0.7), car, smooth=False)
    lab.location = piv + Vector((0.0, -0.016, 0.0038))
    V, F = _tube([(0, 0, 0.004), (0, 0, -0.004), (0, 0, -0.011), (0, 0, -0.02)], [0.0062, 0.0062, 0.0046, 0.0034], 10)
    j = _obj("LIFE_lead_jack", V, F, black, car)
    j.location = piv + Vector((0, 0.012, 0.004))
    V, F = _tube([(0, 0, 0), (-0.007, 0.007, 0.002), (-0.012, 0.012, 0.004), (-0.02, 0.02, 0.007)], [0.0075, 0.0075, 0.0048, 0.0032], 10)
    p = _obj("LIFE_lead_plug", V, F, black, head)
    p.location = LEAD_PLUG
    return lead


def _card_image(damp):
    """The printed card, drawn by numpy: ruled boxes, greeked print, a few pen entries, a round stamp, a water stain."""
    name = "LIFE_card_print"
    old = bpy.data.images.get(name)
    if old:
        return old
    Wd, Hd = 384, 768
    rng = np.random.default_rng(SEED_CARD)
    img = np.empty((Hd, Wd, 3), np.float32)
    img[:] = (0.80, 0.74, 0.56)
    ink = np.array((0.10, 0.10, 0.12), np.float32)

    def rect(x0, y0, x1, y1, c, a=1.0):
        img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a) + np.asarray(c, np.float32) * a

    def greek(x, y, n, h=5, c=ink, a=0.8):
        for _ in range(n):
            w_ = int(rng.integers(6, 26))
            rect(x, y, x + w_, y + h, c, a)
            x += w_ + int(rng.integers(4, 8))

    def stroke(pts, c, w_=2):
        for (xa, ya), (xb, yb) in zip(pts[:-1], pts[1:]):
            m = int(max(abs(xb - xa), abs(yb - ya))) + 1
            for t in np.linspace(0, 1, m):
                x, y = int(xa + (xb - xa) * t), int(ya + (yb - ya) * t)
                rect(x, y, x + w_, y + w_, c, 0.85)

    rect(18, 20, Wd - 18, 86, (0.12, 0.12, 0.13), 0.92)                 # the heading block
    greek(30, 36, 5, 12, (0.82, 0.78, 0.62), 0.9)
    greek(30, 60, 7, 6, (0.82, 0.78, 0.62), 0.7)
    rect(Wd - 96, 30, Wd - 30, 76, (0.62, 0.10, 0.07), 0.9)             # a red corner block with a number
    greek(Wd - 88, 46, 2, 14, (0.85, 0.8, 0.66), 0.9)
    y = 104
    cols = (18, 120, 232, Wd - 18)
    pen = (0.08, 0.12, 0.42)
    for r in range(9):
        h = 66
        rect(18, y, Wd - 18, y + 2, ink, 0.85)
        for cx in cols:
            rect(cx, y, cx + 2, y + h, ink, 0.85)
        for ci in range(3):
            greek(cols[ci] + 8, y + 7, 3, 4)
            greek(cols[ci] + 8, y + 15, 2, 3, a=0.55)
        if r < 5:
            for ci in (1, 2):
                x0 = cols[ci] + 14
                for dgt in range(4 if ci == 1 else 5):
                    pts = [(x0 + rng.uniform(0, 12), y + 30 + rng.uniform(0, 26)) for _ in range(int(rng.integers(3, 6)))]
                    stroke(pts, pen)
                    x0 += 19 + (8 if dgt == 1 else 0)
            if r in (1, 3):
                pts = [(cols[0] + 20 + 16 * k, y + 38 + 9 * math.sin(k * 1.7 + r)) for k in range(5)]
                stroke(pts, pen)
        y += h
    rect(18, y, Wd - 18, y + 2, ink, 0.85)
    yy, xx = np.mgrid[0:Hd, 0:Wd]
    rr = np.hypot(xx - 300, yy - 250)                                      # an official's round stamp, weak
    ring = ((np.abs(rr - 38) < 3) | (np.abs(rr - 30) < 1.2)) & (rng.random((Hd, Wd)) < 0.8)
    img[ring] = img[ring] * 0.45 + np.array((0.45, 0.08, 0.2), np.float32) * 0.55
    grain = rng.normal(0, 0.018, (Hd, Wd, 1)).astype(np.float32)
    def field(cell):                                                        # smooth random field, bilinear
        g = rng.random((Hd // cell + 3, Wd // cell + 3)).astype(np.float32)
        fy, fx = yy / cell, xx / cell
        iy, ix = fy.astype(int), fx.astype(int)
        ty, tx = fy - iy, fx - ix
        ty, tx = ty * ty * (3 - 2 * ty), tx * tx * (3 - 2 * tx)
        return (g[iy, ix] * (1 - ty) * (1 - tx) + g[iy + 1, ix] * ty * (1 - tx) + g[iy, ix + 1] * (1 - ty) * tx + g[iy + 1, ix + 1] * ty * tx)
    low = 0.6 * field(96) + 0.28 * field(37) + 0.12 * field(11)
    img *= (0.93 + 0.14 * low[..., None])                                  # handled, uneven
    stain = np.clip(((yy / Hd) * 1.25 - 0.62 + (low - 0.5) * 1.3 - (xx / Wd) * 0.35) * (6 if damp else 2.2), 0, 1)
    rim = np.clip(1 - np.abs(stain - 0.5) * 6, 0, 1) * (0.10 if damp else 0.16)
    k = (0.30 if damp else 0.07)
    img = img * (1 - k * stain[..., None]) * (1 - rim[..., None]) + grain
    thumb = np.exp(-(((xx - 60) / 34.0) ** 2 + ((yy - 610) / 46.0) ** 2))  # a muddy thumb
    img = img * (1 - 0.35 * thumb[..., None]) + np.array((0.16, 0.12, 0.08), np.float32) * 0.2 * thumb[..., None]
    rgba = np.ones((Hd, Wd, 4), np.float32)
    rgba[..., :3] = np.clip(img[::-1] * 0.6, 0, 1)                         # old manila in a dark cabin: never the brightest thing
    im = bpy.data.images.new(name, Wd, Hd, alpha=False)
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    return im


def time_card(car, cable_rig):
    """A time card on a bulldog clip, hung by a cable tie from the right A-bar."""
    damp = base.wet()
    piv = _empty("LIFE_card_pivot", car, CARD_PIVOT)
    c = piv.constraints.new('COPY_ROTATION')
    c.target = cable_rig
    c.owner_space = c.target_space = 'LOCAL'
    c.influence = 0.55
    lim = piv.constraints.new('LIMIT_ROTATION')          # it cannot swing through the cage tube (-Y) or the dash (+X)
    lim.owner_space = 'LOCAL'
    lim.use_limit_x, lim.min_x, lim.max_x = True, -0.10, 0.75
    lim.use_limit_y, lim.min_y, lim.max_y = True, -0.22, 0.80
    hold = _empty("LIFE_card_hold", piv, (0, 0, 0))
    hold.rotation_euler = (0.06, 0.05, math.radians(118))        # the card's face turned towards the lens
    m = _mat("LIFE_card_paper", (0.8, 0.74, 0.56), 0.78 if not damp else 0.62)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    if "tex" not in nt.nodes:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.name = "tex"
        t.image = _card_image(damp)
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        obj = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
        _bump(nt, b, _noise(nt, 900.0, 3.0, obj), 0.15, 0.0002)
        _pset(b, Specular_IOR_Level=0.25)
    wd, ht = CARD_SIZE
    nu, nv = 10, 20
    V, F, UV = [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            u, v = i / nu, j / nv
            x, z = (u - 0.5) * wd, -0.034 - v * ht
            y = 0.004 * math.sin(v * 2.6 + 0.4) * (0.4 + v) + 0.0025 * math.sin(u * 3.0 + v * 4.0) * v   # warped by damp
            d = max(0.0, (u + v) - 1.62) / 0.38                 # the dog-ear: the lower corner folded forward
            if d > 0:
                y += -0.016 * d - 0.01 * d * d
                x -= 0.006 * d
                z += 0.012 * d * d
            V.append((x, y, z))
            UV.append((u, 1 - v))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            F.append((a, a + 1, a + nu + 2, a + nu + 1))
    card = _obj("LIFE_card", V, F, m, hold, uvs=UV)

    jaw = mat_steel("LIFE_clip_black", (0.03, 0.03, 0.035), 0.42)
    w2 = 0.016
    V = [(-w2, -0.0065, 0), (w2, -0.0065, 0), (w2, 0.0065, 0), (-w2, 0.0065, 0),
         (-w2, -0.0008, -0.017), (w2, -0.0008, -0.017), (w2, 0.0008, -0.017), (-w2, 0.0008, -0.017)]
    F = [(0, 1, 2, 3), (0, 4, 5, 1), (2, 6, 7, 3), (0, 3, 7, 4), (1, 5, 6, 2)]
    cl = _obj("LIFE_card_clip", V, F, jaw, hold, smooth=False)
    cl.location = (0, 0.0015, -0.02)
    _bevel(cl, 0.0006, 2)
    wire = mat_steel("LIFE_clip_wire", (0.5, 0.5, 0.48), 0.3)
    for sgn, nm in ((1, "a"), (-1, "b")):
        path = [(-0.011, sgn * 0.0065, -0.02)] + [(-0.011 + 0.022 * k / 8, sgn * (0.0065 + 0.0035 * math.sin(math.pi * k / 8)),
                                                   -0.02 + 0.021 * math.sin(math.pi * k / 8) ** 0.7) for k in range(1, 8)] + [(0.011, sgn * 0.0065, -0.02)]
        V, F = _tube(path, 0.0009, 6)
        _obj("LIFE_card_clip_wire_" + nm, V, F, wire, hold)
    tie = _mat("LIFE_tie_black", (0.02, 0.02, 0.022), 0.4)
    path = [(0.018 * math.cos(a) - 0.0, 0.004 * math.sin(2 * a), 0.019 + 0.019 * math.sin(a)) for a in np.linspace(-math.pi / 2, 1.5 * math.pi, 22)]
    V, F, UV = _ribbon(path, [Vector((0, 1, 0))] * len(path), 0.0018, nu=1)
    t = _obj("LIFE_card_tie", V, F, tie, piv, smooth=True)
    s = t.modifiers.new("thick", 'SOLIDIFY')
    s.thickness = 0.0011
    V, F, UV = _ribbon([(0.012, 0, 0.036), (0.022, 0.001, 0.047), (0.036, 0.004, 0.055)], [Vector((0, 1, 0))] * 3, 0.0018, nu=1)
    t2 = _obj("LIFE_card_tie_tail", V, F, tie, piv)                        # the tail nobody cut off
    s = t2.modifiers.new("thick", 'SOLIDIFY')
    s.thickness = 0.0011
    return card


# =================================================== the roadside ============================================
def _place(o, s, d, yaw=0.0, lift=0.0, upright=True):
    C = base.course_of()
    try:
        M = Matrix(np.asarray(C.frame(s, d, upright=upright), float).tolist())
    except TypeError:
        M = Matrix(np.asarray(C.frame(s, d), float).tolist())
    o.matrix_world = M @ Matrix.Translation((0, 0, lift)) @ Matrix.Rotation(yaw, 4, 'Z')
    return M


def _noise_fc(o, path, index, amp, period, seed, depth=1):

    import craft
    o.keyframe_insert(path, index=index, frame=1)
    fc = [c for c in craft.curves(o) if c.data_path == path and c.array_index == index][-1]
    md = fc.modifiers.new('NOISE')
    md.strength, md.scale, md.phase, md.depth = amp * 2.0, period, seed * 13.7, depth
    md.blend_type = 'ADD'
    return fc


def _keys(o, path, rows, interp='LINEAR'):
    """rows: [(frame, value or vector)]."""
    import craft
    f0, v0 = rows[0]
    setattr(o, path, v0)
    o.keyframe_insert(path, frame=f0)
    fcs = [c for c in craft.curves(o) if c.data_path == path]
    for fc in fcs:
        for f, v in rows[1:]:
            val = v[fc.array_index] if hasattr(v, "__len__") else v
            fc.keyframe_points.insert(f, float(val), options={'FAST'})
        for kp in fc.keyframe_points:
            kp.interpolation = interp
        fc.update()
    return fcs


def mat_tape():
    name = "LIFE_tape"
    m = bpy.data.materials.get(name)
    if m:
        return m
    wet = base.wet()
    m = _mat(name, (0.7, 0.7, 0.68), 0.25 if wet else 0.45)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    uv, u, v = _uv(nt)
    st = _math(nt, 'FRACT', _math(nt, 'ADD', _math(nt, 'MULTIPLY', v, 1 / 0.14), _math(nt, 'MULTIPLY', u, 0.5)))
    red = _math(nt, 'GREATER_THAN', st, 0.5)
    obj = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    dirt = _noise(nt, 30.0, 4.0, obj)
    col = _mixc(nt, red, (0.62, 0.60, 0.55), (0.50, 0.035, 0.03))
    col = _mixc(nt, _math(nt, 'MULTIPLY', dirt, 0.55), col, (0.10, 0.09, 0.07))
    nt.links.new(col, b.inputs["Base Color"])
    _pset(b, Transmission_Weight=0.12)
    _bump(nt, b, _noise(nt, 160.0, 2.0, obj), 0.3, 0.001)
    return m


def tape_tails():
    """Two leaning stakes; on each a tape end the wind has wound round the wood, with a short free tail."""
    rng = np.random.default_rng(SEED_TAPE)
    wood = _mat("LIFE_stake_wood", (0.20, 0.15, 0.10) if base.wet() else (0.34, 0.28, 0.20), 0.6 if base.wet() else 0.9)
    nt = wood.node_tree
    if "grain" not in nt.nodes:
        obj = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.name = "grain"
        mp.inputs["Scale"].default_value = (30, 30, 1.5)
        nt.links.new(obj, mp.inputs["Vector"])
        g = _noise(nt, 6.0, 6.0, mp.outputs["Vector"])
        base_c = wood.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:3]
        nt.links.new(_ramp(nt, g, [(0.3, tuple(c * 0.45 for c in base_c)), (0.7, base_c)]), nt.nodes["Principled BSDF"].inputs["Base Color"])
        _bump(nt, nt.nodes["Principled BSDF"], g, 0.5, 0.002)
    tape = mat_tape()
    out = []
    for k, (s, d, lean) in enumerate(TAPE_STAKES):
        h = 1.05 + 0.1 * k
        v, f = _box_mesh((0.038, 0.036, h + 0.25), (0, 0, h / 2 - 0.125))
        v[4:] = [(x * 0.8, y * 0.85, z) for x, y, z in v[4:]]                # split, weathered top
        st = _obj("LIFE_tape_stake_%d" % k, v, f, wood, None, smooth=False)
        M = _place(st, s, d, yaw=rng.uniform(0, 3.1))
        st.matrix_world = st.matrix_world @ Matrix.Rotation(0.14 * lean, 4, 'X') @ Matrix.Rotation(0.06, 4, 'Y')
        _bevel(st, 0.003, 1)
        # wound round the wood: 2.6 turns, the turns slipping down
        cen, sid = [], []
        nn = 60
        for i in range(nn + 1):
            t = i / nn
            a = t * 2.6 * 2 * math.pi
            r = 0.027 + 0.004 * math.sin(a * 0.5) + 0.002 * math.sin(a * 3)
            z = h - 0.10 - 0.11 * t + 0.012 * math.sin(a)
            cen.append((r * math.cos(a) * (1 if abs(math.cos(a)) < 0.7 else 0.9), r * math.sin(a), z))
            sid.append(Vector((0.25 * math.sin(a * 1.3), 0.2 * math.cos(a), 1.0)).normalized())
        V, F, UV = _ribbon(cen, sid, [0.03 * (0.55 + 0.45 * abs(math.sin(i * 0.37))) for i in range(nn + 1)], nu=3)
        wr = _obj("LIFE_tape_wrap_%d" % k, V, F, tape, st, uvs=UV)
        # the free tail: its origin at the last turn, +X along the tape; flutters (Wave + noise), snaps in the wake (cue)
        Lt = 0.62 - 0.2 * k
        nn = 26
        carry = 0.45 if base.wet() else 0.7                       # wet tape hangs heavier
        cen = [(Lt * carry * (1 - (1 - i / nn) ** 2), 0.02 * math.sin(i * 0.5), -Lt * (0.95 - 0.4 * carry) * (i / nn) ** 1.35) for i in range(nn + 1)]
        sd = []                                              # it turns along its length: a flat tape seen edge-on would vanish
        for i in range(nn + 1):
            tg = (Vector(cen[min(i + 1, nn)]) - Vector(cen[max(i - 1, 0)])).normalized()
            n1 = (Vector((0, 1, 0)) - tg * tg.y).normalized()
            tw = 0.7 + 2.9 * (i / nn) + 0.3 * math.sin(i * 0.6 + k)
            sd.append(n1 * math.cos(tw) + tg.cross(n1) * math.sin(tw))
        V, F, UV = _ribbon(cen, sd, [0.035 * (1 - 0.25 * (i / nn) ** 3) for i in range(nn + 1)], nu=3)
        tl = _obj("LIFE_tape_tail_%d" % k, V, F, tape, st, uvs=[(u, v + 1.0) for u, v in UV])
        tl.location = (0.027, 0.0, h - 0.21)
        wdir = (st.matrix_world.inverted().to_3x3() @ WIND).normalized()
        tl.rotation_euler = (0.0, 0.0, math.atan2(wdir.y, wdir.x))
        _flutter_mesh(tl, amp=0.028 if base.wet() else 0.045, seed=SEED_TAPE + k, axis_len=Lt)
        tl["life_s"] = s
        out.append(tl)
    return out


def _flutter_mesh(o, amp, seed, axis_len=None):
    """Flutter for a cloth-like mesh whose origin is where it is held: a Wave modifier weighted by the distance
    from the origin (travels outward), and noise on the delta rotation. Works with Python off."""
    me = o.data
    co = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    dist = np.linalg.norm(co, axis=1)
    ext = float(dist.max()) or 1.0
    vg = o.vertex_groups.get("LIFE_free") or o.vertex_groups.new(name="LIFE_free")
    wgt = np.clip(dist / ext, 0, 1) ** 1.3
    for i, w_ in enumerate(wgt):
        vg.add([i], float(w_), 'REPLACE')
    wv = o.modifiers.new("LIFE_wave", 'WAVE')
    wv.use_normal = True
    wv.use_x, wv.use_y, wv.use_cyclic = True, True, True
    heavy = 0.4 if "jacket" in o.name.lower() else 1.0
    amp *= heavy
    wv.height, wv.width, wv.narrowness = amp, max(0.12, ext * 0.55), 1.2 / max(0.12, ext * 0.55)
    wv.speed = max(0.03, ext * 0.11)
    wv.time_offset = -200.0 - 17.0 * (seed % 11)
    wv.vertex_group = vg.name
    o["life_wave"] = amp
    o.rotation_mode = 'XYZ'
    off = float(np.linalg.norm(co.mean(axis=0))) / max(1e-6, float(np.ptp(co, axis=0).max()))
    held = 1.0 if off < 0.75 else 0.0                # the origin is far outside the thing: do not swing it about that point
    o["life_held"] = held
    for idx, (a, per) in enumerate(((0.10, 9.0), (0.16, 13.0), (0.22, 17.0))):
        _noise_fc(o, "delta_rotation_euler", idx, a * held * heavy * (0.6 if base.wet() else 1.0), per, seed + idx * 3, depth=2)
    return wv


def jacket_sleeve(jacket):
    """The hung jacket's sleeve, pulled inside out when it was taken off: a pale lining tube at its side. It is a
    child of FURNI's jacket (placed from its bounding box, whatever its axes) and moves with it."""
    mw = jacket.matrix_world
    pts = np.array([list(mw @ Vector(c)) for c in jacket.bound_box])
    c, top, bot = pts.mean(axis=0), pts[:, 2].max(), pts[:, 2].min()
    xy = pts[:, :2] - c[:2]
    w_, v_ = np.linalg.eigh(xy.T @ xy)
    hdir = Vector((float(v_[0, 1]), float(v_[1, 1]), 0.0)).normalized()        # the jacket's width, in the world
    half = float(np.abs(xy @ v_[:, 1]).max())
    sh = Vector(c.tolist()) + hdir * (half * 0.92)
    sh.z = top - 0.16 * (top - bot)
    ln = min(0.5, 0.62 * (top - bot))
    path = [sh + hdir * (0.05 * math.sin(t * 2.4)) + Vector((0, 0, -ln * t)) for t in np.linspace(0, 1, 7)]
    V, F = _tube(path, [0.06, 0.062, 0.058, 0.055, 0.052, 0.05, 0.046], 10, cap=False)
    lining = mat_plastic("LIFE_jacket_lining", (0.34, 0.35, 0.33), 0.75, wetable=True)
    o = _obj("LIFE_jacket_sleeve", V, F, lining, None)
    o.parent = jacket
    o.matrix_parent_inverse = mw.inverted()
    return o


def animate_loose(quiet=False):
    """Every FURNI_loose_* object that exists now and has no flutter yet gets it (cue() adds the snap of the wake).
    Safe to call again: a thing that has it is passed over. Never raises for a single object."""
    n = 0
    C = base.course_of()
    for o in list(bpy.data.objects):
        if not o.name.startswith("FURNI_loose_") or o.get("life_wave") is not None:
            continue
        try:
            if o.type == 'MESH' and len(o.data.vertices) > 3:
                big = max(o.dimensions) if max(o.dimensions) > 0 else 0.5
                _flutter_mesh(o, amp=min(0.05, 0.035 * big + 0.008) * (0.7 if base.wet() else 1.0), seed=101 + n)
            else:
                o.rotation_mode = 'XYZ'
                for idx in range(3):
                    _noise_fc(o, "delta_rotation_euler", idx, 0.08, 11.0 + 3 * idx, 200 + n + idx)
                o["life_wave"] = 0.0
            xy = np.array([[o.matrix_world.translation.x, o.matrix_world.translation.y]])
            o["life_s"] = float(np.asarray(C.locate(xy)[0], float).ravel()[0])
            n += 1
            if "jacket" in o.name.lower() and o.type == 'MESH' and bpy.data.objects.get("LIFE_jacket_sleeve") is None:
                jacket_sleeve(o)
        except Exception as e:                       # a neighbour's odd object must not cost the film my package
            print("LIFE loose: left %s alone (%s)" % (o.name, e))
    if n or not quiet:
        print("LIFE loose: %d FURNI_loose_* objects flutter" % n)
    return n


def umbrella():
    """A spectator's umbrella left open on the bank before the junction: eight panels, one rib broken, rocking."""
    rng = np.random.default_rng(SEED_UMBRELLA)
    wet = base.wet()
    R, Hd, seg, rings = 0.60, 0.22, 48, 9
    kb = 3                                              # the broken rib
    V, F, cols = [], [], []
    for j in range(rings + 1):
        t = j / rings
        for i in range(seg):
            ph = 2 * math.pi * i / seg
            sc = math.sin(4 * ph) ** 2                  # 0 on a rib, 1 between
            r = R * math.sin(t * math.pi / 2 * 0.96) * (1 - 0.05 * sc * t * t)
            z = Hd * (math.cos(t * math.pi / 2) ** 0.8 if t < 1 else 0) - 0.035 * sc * t * t
            dph = (ph - kb * math.pi / 4 + math.pi) % (2 * math.pi) - math.pi
            w_ = math.exp(-(dph / 0.42) ** 2) * t ** 2
            r *= 1 - 0.42 * w_
            z += -0.16 * w_ + 0.03 * w_ * math.sin(ph * 9)
            V.append((r * math.cos(ph), r * math.sin(ph), z + rng.normal(0, 0.002)))
    V.append((0, 0, Hd + 0.004))
    for j in range(rings):
        for i in range(seg):
            a, bq = j * seg + i, j * seg + (i + 1) % seg
            F.append((a, bq, bq + seg, a + seg))
    top = len(V) - 1
    pan_a = mat_plastic("LIFE_umbrella_navy", (0.035, 0.05, 0.10), 0.8, wetable=True)
    pan_b = mat_plastic("LIFE_umbrella_cream", (0.27, 0.245, 0.20), 0.9, wetable=True)
    for mm in (pan_a, pan_b):
        _pset(mm.node_tree.nodes["Principled BSDF"], Transmission_Weight=0.15)
    can = _obj("LIFE_umbrella", V, F, pan_a, None)
    can.data.materials.append(pan_b)
    for p in can.data.polygons:
        i = p.index % seg
        p.material_index = (i * 8 // seg) % 2
    steel = mat_steel("LIFE_steel_dull", (0.30, 0.29, 0.27), 0.5)
    # shaft with a crook handle, the ferrule, eight ribs under the cloth; the broken one hangs out
    path = [(0, 0, Hd + 0.05), (0, 0, Hd - 0.02), (0, 0, -0.62)]
    path += [(0.035 * (1 - math.cos(a)), 0, -0.62 - 0.035 * math.sin(a)) for a in np.linspace(0.3, math.pi * 1.1, 7)]
    Vs, Fs = _tube(path, [0.004, 0.007] + [0.007] * 2 + [0.013] * 6, 8)
    _obj("LIFE_umbrella_shaft", Vs, Fs, mat_plastic("LIFE_umbrella_handle", (0.32, 0.22, 0.12), 0.35), can)
    Vr, Fr = [], []
    for k in range(8):
        ph = k * math.pi / 4
        pts = []
        for t in np.linspace(0.05, 1.0, 7):
            r = R * math.sin(t * math.pi / 2 * 0.96)
            z = Hd * math.cos(t * math.pi / 2) ** 0.8 - 0.006
            if k == kb and t > 0.55:                    # snapped at mid length: the outer half folds down and out
                u = (t - 0.55) / 0.45
                r = R * math.sin(0.55 * math.pi / 2 * 0.96) + 0.12 * u
                z = Hd * math.cos(0.55 * math.pi / 2) ** 0.8 - 0.006 - 0.22 * u
            pts.append((r * math.cos(ph), r * math.sin(ph), z))
        v_, f_ = _tube(pts, 0.0022, 4)
        b0 = len(Vr)
        Vr += v_
        Fr += [tuple(i + b0 for i in f) for f in f_]
    _obj("LIFE_umbrella_ribs", Vr, Fr, steel, can)
    # lying on its side where the wind left it: canopy edge and handle on the grass
    C = base.course_of()
    M = _place(can, UMBRELLA_S, UMBRELLA_D)
    zl = Vector(UMBRELLA_AXIS).normalized()             # set down open: it rests on its rim and its handle, the ferrule up and away from the road
    xl = zl.cross(Vector((0, 0, 1))).normalized()
    Rm = Matrix((xl, zl.cross(xl), zl)).transposed().to_4x4()
    can.matrix_world = M @ Matrix.Translation((0, 0, 0.6)) @ Rm @ Matrix.Rotation(0.4, 4, 'Z')
    bpy.context.view_layer.update()
    mw = can.matrix_world
    low = min(((mw @ Vector(v)).z - float(np.asarray(C.height(np.array([[(mw @ Vector(v)).x, (mw @ Vector(v)).y]])), float).ravel()[0]))
              for v in V[::7] + [path[-1]])
    can.matrix_world = Matrix.Translation((0, 0, -low - 0.012)) @ can.matrix_world
    can.rotation_mode = 'XYZ'
    _noise_fc(can, "delta_rotation_euler", 1, 0.035 if wet else 0.06, 31.0, SEED_UMBRELLA, depth=2)
    _noise_fc(can, "delta_rotation_euler", 2, 0.02, 47.0, SEED_UMBRELLA + 1)
    can["life_s"] = UMBRELLA_S
    return can


def marshal():
    """A person in a long hooded waterproof beside the gate, one arm a little raised; the hood follows the car."""
    rng = np.random.default_rng(SEED_MARSHAL)
    wet = base.wet()
    coat = mat_plastic("LIFE_marshal_coat", MARSHAL_COAT, 0.8, wetable=True)     # wet cloth, not lacquer: 0.36 in rain
    nt_c = coat.node_tree
    if wet and "LIFE_soak" not in nt_c.nodes:


        b_c = nt_c.nodes["Principled BSDF"]
        geo = nt_c.nodes.new("ShaderNodeNewGeometry")
        geo.name = "LIFE_soak"
        sz = nt_c.nodes.new("ShaderNodeSeparateXYZ")
        nt_c.links.new(geo.outputs["Normal"], sz.inputs[0])
        upm = nt_c.nodes.new("ShaderNodeMapRange")
        upm.interpolation_type = 'SMOOTHSTEP'
        upm.inputs["From Min"].default_value, upm.inputs["From Max"].default_value = 0.05, 0.75
        nt_c.links.new(sz.outputs["Z"], upm.inputs["Value"])
        blot = _noise(nt_c, 7.0, 3.0, nt_c.nodes.new("ShaderNodeTexCoord").outputs["Object"], 0.6)
        soak = _math(nt_c, 'MULTIPLY', upm.outputs["Result"], _math(nt_c, 'ADD', 0.45, _math(nt_c, 'MULTIPLY', blot, 0.9)))
        soak = _math(nt_c, 'MINIMUM', soak, 1.0)
        c0 = b_c.inputs["Base Color"].links[0].from_socket
        r0 = b_c.inputs["Roughness"].links[0].from_socket
        nt_c.links.new(_mixc(nt_c, _math(nt_c, 'MULTIPLY', soak, 0.55), c0, tuple(c * 0.3 for c in MARSHAL_COAT)), b_c.inputs["Base Color"])
        nt_c.links.new(_math(nt_c, 'SUBTRACT', r0, _math(nt_c, 'MULTIPLY', soak, 0.14)), b_c.inputs["Roughness"])
    root = _empty("LIFE_marshal", None)
    _place(root, MARSHAL_S, MARSHAL_D, yaw=math.radians(118), lift=-0.02)      # facing the road and the car that comes
    seg, rings = 28, 22
    V, F = [], []
    ph0 = rng.uniform(0, 6.28, 6)
    for j in range(rings + 1):
        t = j / rings                                   # 0 hem .. 1 neck
        z = 0.47 + (1.50 - 0.47) * t
        rx = 0.125 + 0.04 * (1 - t) + 0.02 * math.sin(t * 3.0)           # depth (front-back)
        ry = (0.18 + 0.05 * (1 - t)) * (1 - 0.55 * _sm((t - 0.865) / 0.135))
        rx *= (1 - 0.45 * _sm((t - 0.84) / 0.16))
        for i in range(seg):
            ph = 2 * math.pi * i / seg
            fold = (0.22 + 0.78 * (1 - t) ** 1.5) * (0.035 * math.sin(5 * ph + ph0[0] + 2 * t) + 0.02 * math.sin(9 * ph + ph0[1]))


            pl = math.sin(3 * ph + ph0[3] + 0.9 * math.sin(2 * ph + ph0[4]))
            fold += 0.030 * (1 - t) ** 0.8 * (-abs(pl) ** 0.55 + 0.6) * _sm((0.72 - t) / 0.3)
            fold -= 0.022 * math.exp(-((ph - 4.45) / 0.22) ** 2) * _sm((0.9 - t) / 0.4) * _sm(t / 0.3)
            belly = 0.03 * math.exp(-((t - 0.45) / 0.2) ** 2) * max(0.0, math.cos(ph))
            flare = 1.0 + 0.22 * (1 - t) ** 2                               # a long cape: wider at the hem
            pull = max(0.0, -math.sin(ph)) ** 2 * (1 - t)                    # the raised arm lifts the cloth on its side
            lee = 0.035 * (1 - t) ** 2                                       # the wind lays the hem over to one side
            V.append(((rx + fold + belly) * flare * math.cos(ph) + 0.03 * (t - 0.5) + lee,
                      (ry + fold) * flare * math.sin(ph) - 0.5 * lee,
                      z + (0.012 * math.sin(3 * ph + ph0[2]) + 0.022 * math.sin(2 * ph + ph0[5]) + 0.012 * pl) * (1 - t) + 0.07 * pull))
    for j in range(rings):
        for i in range(seg):
            a, bq = j * seg + i, j * seg + (i + 1) % seg
            F.append((a, bq, bq + seg, a + seg))
    body = _obj("LIFE_marshal_coat", V, F, coat, root)
    vg = body.vertex_groups.new(name="LIFE_free")                           # the hem moves in the wind, the shoulders do not
    for j in range(rings + 1):
        w_ = (1 - j / rings) ** 2
        if w_ > 0.01:
            vg.add(list(range(j * seg, (j + 1) * seg)), w_, 'REPLACE')
    wv = body.modifiers.new("LIFE_wave", 'WAVE')
    wv.use_normal, wv.use_x, wv.use_y, wv.use_cyclic = True, True, False, True
    wv.height, wv.width, wv.narrowness, wv.speed = (0.012 if wet else 0.02), 0.30, 4.0, 0.035
    wv.time_offset, wv.vertex_group = -300.0, vg.name


    V, F, fmask = [], [], []
    hs, hr, extra = 32, 18, 3
    OPEN_U, OPEN_H, OPEN_W = 0.50, 0.27, 1.02           # the opening: its middle and half height along the hood, its half width round it (rad)
    for j in range(hr + 1 + extra):
        je = min(j, hr)
        th = math.pi * (0.04 + 0.80 * je / hr)
        for i in range(hs):
            ph = 2 * math.pi * i / hs
            r = 0.128 * (1 + 0.10 * math.cos(ph) * math.sin(th))           # deeper at the front: a peak over the face
            sth = math.sin(th)
            u = je / hr
            if u > 0.5:                                                     # cloth falls from the head onto the shoulders: no neck, no brim (HOOD_DRAPE)
                sth = max(sth, 0.96 + HOOD_DRAPE * (u - 0.5)) * (1 + 0.035 * math.sin(3 * ph + 1.0) * (u - 0.5) * 2)
            x, y, z = r * sth * math.cos(ph), 0.9 * r * sth * math.sin(ph), 1.06 * r * math.cos(th) - 0.10 * max(0.0, u - 0.62)
            pk = max(0.0, 1 - u / 0.45) ** 2                                # the crown is a soft point, back and up, as a hood's seam makes it
            x, z = x - 0.035 * pk, z + 0.022 * pk
            a_ = math.atan2(math.sin(ph), math.cos(ph))
            m = 1.0 - ((a_ / OPEN_W) ** 2 + ((u - OPEN_U) / OPEN_H) ** 2) if j <= hr else -1.0
            if m > 0.0:                                                     # the opening: the cloth's edge turns in, then the face
                dep = _sm(m / 0.42)
                xf = 0.094 * math.sqrt(max(0.05, 1.0 - (y / 0.105) ** 2 - ((z - 0.015) / 0.135) ** 2))      # a head inside
                xf += 0.017 * math.exp(-((y / 0.017) ** 2 + ((z - 0.004) / 0.026) ** 2))                    # the nose
                xf -= 0.006 * math.exp(-(((abs(y) - 0.03) / 0.016) ** 2 + ((z - 0.034) / 0.012) ** 2))      # the eyes lie in
                x = x + (min(x, xf) - x) * dep
            if j > hr:                                                      # on down into the shoulders, gathered a little
                z -= 0.045 * (j - hr)
                x *= 1.0 - 0.03 * (j - hr)
            fmask.append(m)
            V.append((x - 0.01, y, z))
    nr = hr + extra
    for j in range(nr):
        for i in range(hs):
            a, bq = j * hs + i, j * hs + (i + 1) % hs
            F.append((a, bq, bq + hs, a + hs))
    V.append((-0.01 - 0.035, 0, 0.137 + 0.022))
    F += [(len(V) - 1, i, (i + 1) % hs) for i in range(hs)]
    hood = _obj("LIFE_marshal_hood", V, F, coat, root)
    hood.location = (0.015, 0, 1.60)
    face = _mat("LIFE_marshal_face", (0.09, 0.06, 0.05), 0.8)
    nt = face.node_tree
    if "face_z" not in nt.nodes:
        sx = nt.nodes.new("ShaderNodeSeparateXYZ")
        sx.name = "face_z"
        nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Object"], sx.inputs[0])
        zf = _math(nt, 'MULTIPLY', _math(nt, 'ADD', sx.outputs["Z"], 0.07), 1.0 / 0.16)


        ay = _math(nt, 'ABSOLUTE', _math(nt, 'ADD', sx.outputs["Y"], 0.006))          # a little off the middle: the head is turned
        yf = _math(nt, 'POWER', _math(nt, 'MULTIPLY', ay, 11.0), 2.0)
        colr = _ramp(nt, zf, [(0.0, (0.05, 0.04, 0.036)), (0.16, (0.17, 0.115, 0.09)), (0.34, (0.33, 0.215, 0.165)), (0.50, (0.40, 0.26, 0.20)),
                              (0.60, (0.34, 0.22, 0.17)), (0.72, (0.13, 0.085, 0.068)), (0.84, (0.045, 0.034, 0.03)), (1.0, (0.03, 0.026, 0.026))])
        eyes = _math(nt, 'MULTIPLY', _math(nt, 'LESS_THAN', _math(nt, 'ABSOLUTE', _math(nt, 'SUBTRACT', zf, 0.64)), 0.045), 0.5)    # the eyes' hollows under the brow
        colr = _mixc(nt, eyes, colr, (0.06, 0.04, 0.035))
        mouth = _math(nt, 'MULTIPLY', _math(nt, 'LESS_THAN', _math(nt, 'ABSOLUTE', _math(nt, 'SUBTRACT', zf, 0.285)), 0.02), 0.4)
        mouth = _math(nt, 'MULTIPLY', mouth, _math(nt, 'LESS_THAN', ay, 0.028))
        colr = _mixc(nt, mouth, colr, (0.10, 0.05, 0.045))
        skin = _noise(nt, 60.0, 2.0, nt.nodes["face_z"].inputs[0].links[0].from_socket, 0.6)                                        # no face is one even tone
        colr = _mixc(nt, _math(nt, 'MULTIPLY', skin, 0.3), colr, (0.16, 0.10, 0.08))
        colr = _mixc(nt, yf, colr, (0.05, 0.036, 0.03))
        # the face's edge is the cloth's colour: the border between the two materials is not seen (it ran in steps)
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_name = "life_face"
        inn = nt.nodes.new("ShaderNodeMapRange")
        inn.interpolation_type = 'SMOOTHSTEP'
        inn.inputs["From Min"].default_value, inn.inputs["From Max"].default_value = 0.14, 0.40
        nt.links.new(at.outputs["Fac"], inn.inputs["Value"])
        cloth = tuple(c * (0.72 * 0.55 if wet else 0.8) for c in MARSHAL_COAT)      # the turned-in edge is in the hood's own shade (and soaked, in the rain): lighter, it was a pale ring round the face
        nt.links.new(_mixc(nt, inn.outputs["Result"], cloth, colr), nt.nodes["Principled BSDF"].inputs["Base Color"])
        nt.links.new(_math(nt, 'ADD', 0.36 if wet else 0.8, _math(nt, 'MULTIPLY', inn.outputs["Result"], 0.2 if wet else -0.2)), nt.nodes["Principled BSDF"].inputs["Roughness"])
    fa = hood.data.attributes.new("life_face", 'FLOAT', 'POINT')
    fa.data.foreach_set("value", fmask + [-1.0] * (len(hood.data.vertices) - len(fmask)))
    hood.data.materials.append(face)
    pv, pf = [], []                                       # the cap's peak under the hood
    for i in range(9):
        a_ = -1.25 + 2.5 * i / 8
        pv += [(0.055 + 0.088 * math.cos(a_), 0.078 * math.sin(a_), 0.060 - 0.016 * math.cos(a_)), (0.055 + 0.088 * math.cos(a_), 0.078 * math.sin(a_), 0.053 - 0.016 * math.cos(a_))]
    pv += [(0.05, 0.0, 0.062), (0.05, 0.0, 0.055)]
    for i in range(8):
        pf += [(2 * i, 2 * i + 2, 18), (2 * i + 1, 19, 2 * i + 3), (2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2)]
    _obj("LIFE_marshal_cap_peak", pv, pf, _mat("LIFE_marshal_cap", (0.035, 0.03, 0.028), 0.75), hood)
    for p in hood.data.polygons:
        if len(p.vertices) == 4 and max(p.vertices) < len(fmask) and sum(fmask[v] for v in p.vertices) / 4.0 > 0.10:
            p.material_index = 1
    lt = hood.constraints.new('LOCKED_TRACK')
    lt.target = bpy.data.objects.get("RIG_car")
    lt.track_axis, lt.lock_axis = 'TRACK_X', 'LOCK_Z'
    lt.influence = 0.7
    # sleeves: the left hangs under the cape, the right is raised a little towards the road, a gloved hand
    def sleeve(name, pts3, radii):
        """shoulder, elbow, wrist: a sleeve with a crease at the elbow and a gathered cuff"""
        sh, el, wr = (Vector(p) for p in pts3)
        pts, rr = [], []
        for t in np.linspace(0, 1, 6):
            pts.append(sh.lerp(el, t)); rr.append(radii[0] + (radii[1] - radii[0]) * t)
        for t in np.linspace(0.18, 1, 6):
            pts.append(el.lerp(wr, t)); rr.append(radii[1] + (radii[2] - radii[1]) * t)
        rr[5] *= 1.08                                             # the cloth bunches at the elbow
        rr[6] *= 0.93
        d = (wr - el).normalized()
        pts += [wr + d * 0.012, wr + d * 0.02]
        rr += [radii[2] * 0.82, radii[2] * 0.8]                   # the elastic cuff
        v_, f_ = _tube(pts, rr, 10)
        return _obj(name, v_, f_, coat, root), wr, d
    sh_r = Vector((0.02, -0.165 + SHOULDER_IN, 1.415))
    arm, wr_r, d_r = sleeve("LIFE_marshal_arm_R", (sh_r, (0.105, -0.25, 1.215), (0.235, -0.205, 1.43)), (0.076, 0.068, 0.056))
    _, wr_l, d_l = sleeve("LIFE_marshal_arm_L", ((0.0, 0.17 - SHOULDER_IN, 1.405), (-0.015, 0.236, 1.15), (0.05, 0.228, 0.93)), (0.074, 0.065, 0.055))
    glove = _mat("LIFE_marshal_glove", (0.105, 0.068, 0.036) if not wet else (0.07, 0.044, 0.024), 0.62)
    for nm, w0, d0 in (("R", wr_r, d_r), ("L", wr_l, d_l)):
        side = Vector((0, 0, 1)).cross(d0).normalized() if abs(d0.z) < 0.9 else Vector((1, 0, 0))
        hp = [w0 + d0 * 0.015, w0 + d0 * 0.05, w0 + d0 * 0.10 + side * 0.006, w0 + d0 * 0.15 + side * 0.012 - Vector((0, 0, 0.012)), w0 + d0 * 0.175 + side * 0.014 - Vector((0, 0, 0.022))]
        v_, f_ = _tube(hp, [0.036, 0.04, 0.043, 0.036, 0.02], 8)


        pn = Vector((1, 0, 0)) if nm == "R" else Vector((0, 1, 0))
        pn = (pn - d0 * pn.dot(d0)).normalized()
        flat = []
        for q in v_:
            q = Vector(q)
            rel = q - w0
            flat.append(tuple(q - pn * (rel - d0 * rel.dot(d0)).dot(pn) * 0.58))
        v_ = flat
        hd_ = _obj("LIFE_marshal_hand_" + nm, v_, f_, glove, arm if nm == "R" else root)
        acr = d0.cross(pn).normalized() * (-1.0 if nm == "R" else 1.0)          # across the palm, to the thumb's side
        tv, tf = _tube([w0 + d0 * 0.045 + acr * 0.025, w0 + d0 * 0.075 + acr * 0.052 + pn * 0.008, w0 + d0 * 0.112 + acr * 0.066 + pn * 0.014],
                       [0.015, 0.0135, 0.010], 6)
        th_ = _obj("LIFE_marshal_thumb_" + nm, tv, tf, glove, arm if nm == "R" else root)
        if nm == "R":
            for v0 in th_.data.vertices:
                v0.co -= sh_r
        if nm == "R":                                             # the arm turns about its shoulder (it turned about the feet: the sleeve slid on the coat)
            for o_ in (arm, hd_):
                for v0 in o_.data.vertices:
                    v0.co -= sh_r
            arm.location = sh_r
    # the red flag stays furled: cloth wound round its stick, held low in the left hand
    red = mat_plastic("LIFE_marshal_flag", (0.21, 0.03, 0.028), 0.7, wetable=True)
    a0 = wr_l + d_l * 0.10
    a1 = a0 + Vector(FLAG_HANG)                                     # hangs by the leg; held out it read as a rod of light
    pts = [a0.lerp(a1, t) + Vector((0.012 * math.sin(4.0 * t), 0, 0)) for t in np.linspace(0, 1, 8)]
    v_, f_ = _tube(pts, [0.008, 0.010, 0.024, 0.031, 0.033, 0.029, 0.022, 0.012], 8)
    _obj("LIFE_marshal_flag", v_, f_, red, root)
    v_, f_ = _tube([a0 + (a0 - a1).normalized() * 0.12, a0], 0.008, 6)
    _obj("LIFE_marshal_flag_stick", v_, f_, _mat("LIFE_marshal_stick", (0.25, 0.18, 0.1), 0.7), root)
    tx = bpy.data.textures.get("LIFE_cloth_lumps") or bpy.data.textures.new("LIFE_cloth_lumps", 'CLOUDS')
    tx.noise_scale, tx.noise_depth = 0.13, 2
    for o_ in [body, hood, arm] + [o2 for o2 in root.children if o2.name.startswith("LIFE_marshal_arm")]:
        if o_.modifiers.get("lumps"):
            continue
        sub = o_.modifiers.new("smooth", 'SUBSURF')
        sub.levels = sub.render_levels = 1
        dm = o_.modifiers.new("lumps", 'DISPLACE')
        dm.texture, dm.texture_coords, dm.strength, dm.mid_level = tx, 'LOCAL', (MARSHAL_LUMPS if o_ is body else MARSHAL_LUMPS * 0.6), 0.5
        o_.modifiers.move(len(o_.modifiers) - 1, 0)
        o_.modifiers.move(len(o_.modifiers) - 1, 0)
    # reflective band and trousers, boots
    band = _mat("LIFE_marshal_band", (0.20, 0.20, 0.19), 0.4)
    V2, F2 = [], []
    for jj, t in enumerate((0.62, 0.66)):
        j = int(t * rings)
        for i in range(seg):
            p = Vector(V and body.data.vertices[j * seg + i].co)
            n = Vector((p.x, p.y, 0)).normalized()
            V2.append(p + n * 0.006)
    F2 = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    bd = _obj("LIFE_marshal_band", V2, F2, band, root)
    bd.rotation_euler, bd.location = body.rotation_euler, body.location
    dm = bd.modifiers.new("lumps", 'DISPLACE')                               # it lies on the same lumps as the coat
    dm.texture, dm.texture_coords, dm.strength, dm.mid_level = tx, 'LOCAL', MARSHAL_LUMPS, 0.5
    trs = _mat("LIFE_marshal_trousers", (0.02, 0.022, 0.03), 0.8)
    boot = mat_plastic("LIFE_marshal_boot", (0.035, 0.04, 0.028), 0.95, wetable=True)
    for sgn in (1, -1):
        fwd = 0.07 if sgn < 0 else -0.02                             # one foot ahead of the other

        v_, f_ = _tube([(0.0, sgn * 0.1, 0.66), (0.005 + fwd * 0.5, sgn * 0.104, 0.48), (0.012 + fwd, sgn * 0.108, 0.30), (0.006 + fwd, sgn * 0.11, 0.215), (fwd, sgn * 0.11, 0.19)],
                       [0.098, 0.094, 0.088, 0.092, 0.07], 12)
        _obj("LIFE_marshal_leg_%s" % ("L" if sgn > 0 else "R"), v_, f_, trs, root)
        v_, f_ = _tube([(fwd, sgn * 0.108, 0.30), (fwd, sgn * 0.11, 0.10), (fwd + 0.02, sgn * 0.116, 0.055), (fwd + 0.13, sgn * 0.138, 0.05), (fwd + 0.19, sgn * 0.15, 0.036)],
                       [0.066, 0.064, 0.064, 0.058, 0.036], 10)
        _obj("LIFE_marshal_boot_%s" % ("L" if sgn > 0 else "R"), v_, f_, boot, root)

    body.rotation_euler = (0.035, 0.03, 0.0)                    # the weight on one leg
    body.location = (0.0, 0.012, 0.0)
    root.rotation_mode = 'XYZ'
    _noise_fc(root, "delta_rotation_euler", 0, 0.012, 55.0, SEED_MARSHAL)
    _noise_fc(root, "delta_rotation_euler", 1, 0.010, 70.0, SEED_MARSHAL + 1)
    arm.rotation_mode = 'XYZ'
    _noise_fc(arm, "delta_rotation_euler", 1, 0.05, 30.0, SEED_MARSHAL + 2)
    _noise_fc(arm, "delta_rotation_euler", 0, 0.03, 41.0, SEED_MARSHAL + 3)
    return root


def _crow_mesh():
    V, F = [], []
    # body: nose at +X; a lathe of 8 rings
    prof = [(-0.20, 0.004), (-0.16, 0.03), (-0.08, 0.062), (0.02, 0.075), (0.10, 0.066), (0.16, 0.046), (0.20, 0.05), (0.235, 0.042), (0.26, 0.022), (0.325, 0.003)]
    n = 10
    for x, r in prof:
        for k in range(n):
            a = 2 * math.pi * k / n
            V.append((x, r * math.cos(a), r * 0.9 * math.sin(a) + (0.03 if x > 0.15 else 0.0) + (0.012 * (x + 0.2) / 0.4)))
    for i in range(len(prof) - 1):
        for k in range(n):
            F.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
    b0 = len(V)                                           # the tail: a fan
    V += [(-0.14, -0.03, 0.0), (-0.14, 0.03, 0.0), (-0.34, 0.075, -0.01), (-0.36, 0.0, -0.012), (-0.34, -0.075, -0.01)]
    F += [(b0, b0 + 1, b0 + 2, b0 + 3), (b0, b0 + 3, b0 + 4)]
    return V, F


def _wing_mesh(sgn):
    """a wing along sgn * Y from the shoulder: arched, with the spread primaries of a crow at the tip"""
    pts = [(0.07, 0.0), (0.10, 0.13), (0.09, 0.26), (0.06, 0.35),
           (0.05, 0.415), (0.03, 0.37), (0.012, 0.435), (-0.008, 0.38), (-0.028, 0.425), (-0.048, 0.37), (-0.068, 0.40), (-0.08, 0.34), (-0.10, 0.35),
           (-0.12, 0.26), (-0.14, 0.14), (-0.11, 0.0)]
    V = [(x, sgn * y, 0.035 * math.sin(math.pi * min(1.0, y / 0.43)) - 0.02 * (y / 0.43) ** 2) for x, y in pts] + [(-0.01, sgn * 0.19, 0.04)]
    c = len(V) - 1
    F = [((i, (i + 1) % c, c) if sgn > 0 else ((i + 1) % c, i, c)) for i in range(c)]
    return V, F


def crows():
    """Two crows on the road before the ford. cue() makes them lift off when the car comes (the second later)."""
    black = _mat("LIFE_crow_black", (0.006, 0.006, 0.008), 0.72, Specular_IOR_Level=0.12)   # black under a grey sky, not a gull
    out = []
    for k in range(2):
        V, F = _crow_mesh()
        body = _obj("LIFE_crow_%d" % k, V, F, black, None)
        _place(body, CROW_S[k], CROW_D[k], yaw=(2.4, -1.9)[k], lift=0.085)
        body.rotation_mode = 'XYZ'
        wings = []
        for sgn, nm in ((1, "L"), (-1, "R")):
            V, F = _wing_mesh(sgn)
            w_ = _obj("LIFE_crow_%d_wing_%s" % (k, nm), V, F, black, body, smooth=False)
            w_.location = (0.06, sgn * 0.045, 0.045)
            w_.rotation_mode = 'XYZ'
            w_.rotation_euler = (sgn * -0.9, 0.0, sgn * -1.25)        # folded along the back
            w_.scale = (1.0, 0.55, 1.0)
            wings.append(w_)
        out.append((body, wings))
    return out


def pigeons():

    grey = _mat("LIFE_pigeon_grey", (0.075, 0.08, 0.095), 0.7, Specular_IOR_Level=0.2)
    rng = np.random.default_rng(SEED_CROWS + 5)
    out = []
    for k in range(N_PIGEONS):
        V, F = _crow_mesh()
        body = _obj("LIFE_pigeon_%d" % k, V, F, grey, None)
        s, d = PIGEON_S + rng.normal(0, 3.0), PIGEON_D - abs(rng.normal(0, 2.6))
        _place(body, s, d, yaw=rng.uniform(0, 6.28), lift=0.075)
        body.rotation_mode = 'XYZ'
        sc = rng.uniform(0.74, 0.86)                              # plumper and shorter than a crow
        body.scale = (sc, sc * 1.25, sc * 1.2)
        body["life_bird_s"] = float(s)
        wings = []
        for sgn, nm in ((1, "L"), (-1, "R")):
            V, F = _wing_mesh(sgn)
            w_ = _obj("LIFE_pigeon_%d_wing_%s" % (k, nm), V, F, grey, body, smooth=False)
            w_.location = (0.06, sgn * 0.045, 0.045)
            w_.rotation_mode = 'XYZ'
            w_.rotation_euler = (sgn * -0.9, 0.0, sgn * -1.25)
            w_.scale = (1.0, 0.55, 1.0)
            wings.append(w_)
        out.append((body, wings))
    return out


def _leaf_meshes(rng):
    """Four birch leaves (4 to 5.5 cm): ovate with a point, toothed edge, folded along the midrib, a stalk."""
    out = []
    for k in range(4):
        Ln = 0.042 + 0.004 * k
        wd = Ln * (0.72 + 0.06 * k)
        n = 9
        edge = []
        for i in range(n + 1):
            t = i / n
            hw = wd / 2 * (math.sin(math.pi * t ** 0.62) ** 0.9) * (1 + (0.09 if i % 2 else -0.05))
            edge.append((t * Ln, hw))
        curl = rng.uniform(0.15, 0.5)
        V = []
        for x, hw in edge:
            lift = curl * 0.25 * hw + 0.004 * math.sin(x * 60 + k)
            V += [(x, hw, lift), (x, 0.0, 0.0006 * math.sin(x * 90)), (x, -hw * rng.uniform(0.85, 1.0), lift * rng.uniform(0.5, 1.2))]
        F = []
        for i in range(n):
            a = i * 3
            F += [(a, a + 1, a + 4, a + 3), (a + 1, a + 2, a + 5, a + 4)]
        b0 = len(V)
        V += [(-0.014, 0.0006, 0.002), (-0.014, -0.0006, 0.002), (0.001, -0.0006, 0.0), (0.001, 0.0006, 0.0)]
        F.append((b0, b0 + 1, b0 + 2, b0 + 3))
        me = bpy.data.meshes.new("LIFE_leaf_mesh_%d" % k)
        me.from_pydata(V, [], F)
        uv = me.uv_layers.new(name="UVMap")
        flat = []
        for p in me.polygons:
            for vi in p.vertices:
                flat.extend((V[vi][0] / Ln, 0.5 + V[vi][1] / wd))
        uv.data.foreach_set("uv", flat)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.update()
        out.append(me)
    return out


def mat_leaf(k, stuck=False):
    name = "LIFE_leaf_%d%s" % (k, "_stuck" if stuck else "")
    m = bpy.data.materials.get(name)
    if m:
        return m
    wet = base.wet()
    hues = ((0.56, 0.41, 0.065), (0.46, 0.29, 0.045), (0.41, 0.35, 0.085), (0.29, 0.17, 0.04))
    c = hues[k % 4]
    if wet:
        c = tuple(x * (0.64 if not stuck else 0.42) for x in c)
    else:
        c = tuple(min(1.0, x * 1.12 + 0.03) for x in c)                # drier and lighter
    m = _mat(name, c, (0.22 if stuck else 0.35) if wet else 0.7)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    uv, u, v = _uv(nt)
    obj = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    spots = _noise(nt, 170.0, 4.0, obj, 0.7)
    vein = _math(nt, 'ABSOLUTE', _math(nt, 'SINE', _math(nt, 'ADD', _math(nt, 'MULTIPLY', u, 34.0), _math(nt, 'MULTIPLY', _math(nt, 'ABSOLUTE', _math(nt, 'SUBTRACT', v, 0.5)), 30.0))))
    col = _ramp(nt, spots, [(0.36, tuple(x * 0.28 for x in c)), (0.5, c), (0.8, tuple(min(1, x * 1.25) for x in c))])
    col = _mixc(nt, _math(nt, 'MULTIPLY', _math(nt, 'LESS_THAN', vein, 0.12), 0.35), col, tuple(x * 0.45 for x in c))
    nt.links.new(col, b.inputs["Base Color"])
    _pset(b, Transmission_Weight=0.0, Subsurface_Weight=0.0, Specular_IOR_Level=0.6 if wet else 0.3)
    _bump(nt, b, vein, 0.35, 0.0006)
    return m


def mat_leaf_air(k):

    name = "LIFE_leaf_air_%d" % k
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = mat_leaf(k).copy()
    m.name = name
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value = 1.2
    hs.inputs["Value"].default_value = 1.8 if base.wet() else 1.6          # a wet leaf is clearer; no more than this: at 2.3 a falling leaf was the most saturated thing in the frame
    if b.inputs["Base Color"].links:
        nt.links.new(b.inputs["Base Color"].links[0].from_socket, hs.inputs["Color"])
    else:
        hs.inputs["Color"].default_value = b.inputs["Base Color"].default_value
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    nt.links.new(hs.outputs["Color"], tr.inputs["Color"])
    if b.inputs["Normal"].links:
        nt.links.new(b.inputs["Normal"].links[0].from_socket, tr.inputs["Normal"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.45
    nt.links.new(b.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def _air_mesh(me):
    """the same leaf mesh with the material of a leaf in the air (made once, shared)"""
    if not me.name.startswith("LIFE_leaf_mesh_"):
        return me
    k = int(me.name.rsplit("_", 1)[1])
    air = bpy.data.meshes.get("LIFE_leaf_air_mesh_%d" % k)
    if air is None:
        air = me.copy()
        air.name = "LIFE_leaf_air_mesh_%d" % k
        air.materials.clear()
        air.materials.append(mat_leaf_air(k))
    return air


def leaves():
    """Birch leaves on the tarmac of the bright room (s 535 to 620): swept to the edges and the crown by the runs
    of the morning, N_STUCK pressed wet onto the road (they never lift), and N_FALLING coming down through the rain."""
    rng = np.random.default_rng(SEED_LEAVES)
    C = base.course_of()
    meshes = _leaf_meshes(rng)
    for k, me in enumerate(meshes):
        me.materials.append(mat_leaf(k))
    stuck_meshes = []
    for k in range(2):
        me = meshes[k].copy()
        me.name = "LIFE_leaf_stuck_mesh_%d" % k
        for v in me.vertices:
            v.co.z *= 0.12                                   # pressed flat by a tyre
        me.materials.clear()
        me.materials.append(mat_leaf(k + 2, stuck=True))
        stuck_meshes.append(me)
    hw = W.ROAD_WIDTH / 2
    lying = []
    drifts = LEAF_S0 + (LEAF_S1 - LEAF_S0) * rng.beta(1.6, 1.3, 46)          # they lie in drifts, not evenly
    for i in range(N_LEAVES):
        s = float(np.clip(drifts[int(rng.integers(0, len(drifts)))] + rng.normal(0, 1.3), LEAF_S0, LEAF_S1)) if rng.random() < 0.7 \
            else LEAF_S0 + (LEAF_S1 - LEAF_S0) * rng.random()
        u = rng.random()
        stuck = i < N_STUCK
        if stuck:
            s = float(LEAF_OPEN_S + 2.0 + (LEAF_S1 + LEAF_TAIL - LEAF_OPEN_S - 2.0) * rng.beta(1.1, 1.9))
        elif s > LEAF_OPEN_S - 10 and rng.random() < 0.45:   # the far end of the room carries more, and runs out past it
            s = float(LEAF_OPEN_S - 4.0 + (LEAF_S1 + LEAF_TAIL - LEAF_OPEN_S + 4.0) * rng.beta(1.2, 2.2))
        open_ = _sm((s - (LEAF_OPEN_S - 5.0)) / 12.0)
        if stuck:
            d = rng.choice((-1, 1)) * rng.normal(0.78, 0.16) - 0.25
        elif u < 0.55 or rng.random() > open_:
            d = rng.choice((-1, 1)) * (hw - abs(rng.normal(0, 0.17 + 0.11 * open_)) - 0.03)        # along the edges
        elif u < 0.92:
            d = rng.normal(-0.2, 0.2)                                             # the crown between the tracks
        else:
            d = rng.uniform(-hw, hw)
        d = float(np.clip(d, -hw + 0.03, hw - 0.03))
        me = stuck_meshes[i % 2] if stuck else meshes[int(rng.integers(0, 4))]
        o = bpy.data.objects.new("LIFE_leaf_%03d" % i, me)
        _coll().objects.link(o)
        a_ = C.at(s)
        xy_ = np.asarray(a_.pos, float).ravel()[:2] + np.asarray(a_.left, float).ravel()[:2] * d
        wat = float(np.nan_to_num(np.asarray(C.water(xy_[None, :]), float)).ravel()[0])     # on a puddle it floats
        _place(o, s, d, yaw=rng.uniform(0, 6.283), lift=(0.005 if stuck else 0.0065) + wat + LEAF_LIFT, upright=False)
        if not stuck:
            o.matrix_world = o.matrix_world @ Euler((rng.normal(0, 0.12), rng.normal(0, 0.12), 0)).to_matrix().to_4x4()
            if rng.random() < 0.25:                           # some lie face down
                o.matrix_world = o.matrix_world @ Matrix.Rotation(math.pi, 4, 'X') @ Matrix.Translation((0, 0, -0.006))
        o.rotation_mode = 'XYZ'
        sc = rng.uniform(0.8, 1.25)
        o.scale = (sc, sc, sc)
        o["life_s"], o["life_d"], o["life_stuck"] = float(s), float(d), bool(stuck)
        lying.append(o)
    # falling through the rain: each one a loop of its own length, drifting with the wind, turning
    for i in range(N_FALLING):
        s = rng.uniform(LEAF_S0 + 4, LEAF_S1 + 14)
        d = rng.uniform(-5.5, 5.5)
        o = bpy.data.objects.new("LIFE_leaf_fall_%02d" % i, _air_mesh(meshes[int(rng.integers(0, 4))]))
        _coll().objects.link(o)
        M = _place(o, s, d)
        g = M.translation.copy()
        top = rng.uniform(5.0, 11.0)
        per = int(top / rng.uniform(1.3, 2.1) * W.FPS)                  # 1.3 to 2.1 m/s: a wet leaf falls fast
        ph = int(rng.integers(0, per))
        drift = WIND * rng.uniform(0.3, 0.9) * (per / W.FPS)
        o.rotation_mode = 'XYZ'
        fcs = _keys(o, "location", [(1 - ph - LEAF_RESET, g + Vector((0, 0, top)) - drift * 0.5), (1 - ph - LEAF_RESET + per, g + Vector((0, 0, 0.02)) + drift * 0.5)])
        for fc in fcs:
            fc.modifiers.new('CYCLES')
        o.rotation_euler = (rng.uniform(0, 6), rng.uniform(0, 6), rng.uniform(0, 6))
        for idx in range(3):
            o.keyframe_insert("rotation_euler", index=idx, frame=1)
        import craft
        for fc in craft.curves(o):
            if fc.data_path == "rotation_euler":
                o.rotation_euler[fc.array_index] += rng.choice((-1, 1)) * rng.uniform(0.12, 0.4) * 100
                o.keyframe_insert("rotation_euler", index=fc.array_index, frame=101)
        for fc in craft.curves(o):
            if fc.data_path == "rotation_euler":
                fc.extrapolation = 'LINEAR'
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
        _noise_fc(o, "delta_location", 0, 0.25, 19.0, 300 + i)
        _noise_fc(o, "delta_location", 1, 0.25, 23.0, 400 + i)
    return lying


def leaf_litter():
    """What a week of leaf fall leaves on a wet lane: N_LITTER birch leaves pasted along both edges of the tarmac
    and in the unswept crown of the bright room, thinning out to its ends. One mesh, a colour per leaf; they are
    wet through and do not lift (the free ones of leaves() lie among them)."""
    rng = np.random.default_rng(SEED_LEAVES + 7)
    C = base.course_of()
    wet = base.wet()
    hw = W.ROAD_WIDTH / 2
    n = N_LITTER
    drifts = LEAF_S0 + (LEAF_S1 - LEAF_S0) * rng.beta(1.5, 1.4, 60)
    s = np.where(rng.random(n) < 0.72, drifts[rng.integers(0, len(drifts), n)] + rng.normal(0, 2.2, n),
                 LEAF_S0 - 8 + (LEAF_S1 - LEAF_S0 + 16) * rng.random(n))
    s = np.clip(s, LEAF_S0 - 10, LEAF_S1 + 10)
    u = rng.random(n)
    side = rng.choice((-1.0, 1.0), n)
    tail = rng.random(n) < 0.22
    s = np.where(tail, LEAF_OPEN_S + (LEAF_S1 + LEAF_TAIL - LEAF_OPEN_S) * rng.beta(1.2, 2.4, n), s)
    open_ = np.clip((s - (LEAF_OPEN_S - 5.0)) / 12.0, 0.0, 1.0)
    open_ = open_ * open_ * (3 - 2 * open_)
    edge = (u < 0.84) | (rng.random(n) > open_)
    d = np.where(edge, side * (hw - 0.02 - np.abs(rng.normal(0, 0.13, n) * (1 + 0.6 * open_)) - 0.05 * rng.random(n)),
                 np.where(u < 0.97, rng.normal(-0.2, 0.17, n), rng.uniform(-hw, hw, n)))   # the crown between the car's tracks; hardly any in the tracks
    d = np.clip(d, -hw + 0.02, hw - 0.02)
    a = C.at(s)
    pos, tan, left = (np.asarray(v, float) for v in (a.pos, a.tan, a.left))
    xy = pos[:, :2] + left[:, :2] * d[:, None]
    z = np.asarray(C.height(xy), float)
    wat = np.nan_to_num(np.asarray(C.water(xy), float))                   # on a puddle they float
    z = np.where(np.isfinite(z), z, pos[:, 2]) + wat + 0.005 + LEAF_LIFT
    yaw = rng.uniform(0, 2 * math.pi, n)
    ln = rng.uniform(0.034, 0.056, n)
    wd = ln * rng.uniform(0.62, 0.82, n)

    shape = np.array([(0.0, 0.0, 0.0), (0.10, 0.37, 0.8), (0.33, 0.5, 1.0), (0.62, 0.35, 0.75), (0.84, 0.15, 0.4), (1.0, 0.0, 0.1),
                      (0.84, -0.15, 0.4), (0.62, -0.35, 0.75), (0.33, -0.5, 1.0), (0.10, -0.37, 0.8)])
    skew = rng.normal(0, 0.09, n)                                         # no two alike: bent to one side, one half narrower
    half = rng.uniform(0.78, 1.0, n)
    NV = len(shape)
    curl = rng.uniform(0.0, 0.004, n) * (0.5 if wet else 1.6)
    ax = tan * np.cos(yaw)[:, None] + left * np.sin(yaw)[:, None]
    ay = -tan * np.sin(yaw)[:, None] + left * np.cos(yaw)[:, None]
    base_p = np.column_stack([xy, z])
    sy = shape[None, :, 1] * np.where(shape[None, :, 1] > 0, half[:, None], 1.0) + skew[:, None] * shape[None, :, 0] ** 2
    V = (base_p[:, None, :] + ax[:, None, :] * (shape[None, :, 0:1] * ln[:, None, None])
         + ay[:, None, :] * (sy[:, :, None] * wd[:, None, None]))
    V[:, :, 2] += shape[None, :, 2] * curl[:, None]
    V = V.reshape(-1, 3)
    F = []
    for i in range(n):
        b = i * NV
        F += [(b, b + 1, b + 2, b + 3, b + 4, b + 5), (b, b + 5, b + 6, b + 7, b + 8, b + 9)]
    name = "LIFE_leaf_litter"
    m = bpy.data.materials.get(name)
    if m is None:
        m = _mat(name, (0.5, 0.36, 0.05), 0.3 if wet else 0.75)
        nt = m.node_tree
        b_ = nt.nodes["Principled BSDF"]
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_name = "life_col"
        obj = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
        sp = _noise(nt, 140.0, 4.0, obj, 0.7)
        col = _mixc(nt, _math(nt, 'MULTIPLY', _math(nt, 'GREATER_THAN', sp, 0.6), 0.6), at.outputs["Color"], (0.07, 0.04, 0.015))
        nt.links.new(col, b_.inputs["Base Color"])
        _pset(b_, Specular_IOR_Level=0.6 if wet else 0.3)
    o = _obj(name, V, F, m, None, smooth=True)
    hues = np.array([(0.60, 0.44, 0.065), (0.50, 0.32, 0.045), (0.44, 0.38, 0.09), (0.32, 0.19, 0.04), (0.19, 0.11, 0.035)])
    pick = rng.choice(len(hues), n, p=(0.20, 0.28, 0.16, 0.22, 0.14))
    c = hues[pick] * rng.uniform(0.6, 1.08, (n, 1)) * (0.56 if wet else 1.05)
    cols = np.ones((n, NV, 4), np.float32)
    cols[:, :, :3] = c[:, None, :]
    ca = o.data.color_attributes.new("life_col", 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set("color", cols.reshape(-1))
    return o


# =================================================== from the data ===========================================
def _track():
    """The car by half frames from the data: frames, s, d, 4x4 poses. None when the data cannot be read."""
    try:
        import channels
        out = os.path.dirname(os.path.abspath(base.__file__))
        D = channels.load(os.path.join(out, "data"))
        fr = np.arange(1.0, W.FRAMES + 0.51, 0.5)
        path = np.array([np.asarray(D.frame("path", float(f)), float).ravel()[:2] for f in fr])
        car = np.array([np.asarray(D.frame("car", float(f)), float).ravel() for f in fr])
        return fr, path[:, 0], path[:, 1], car
    except Exception as e:
        print("LIFE cue: no data (%s): the roadside keeps its wind, nothing answers the car" % e)
        return None


def _car_matrix(row):
    if len(row) >= 7:
        from mathutils import Quaternion
        M = Quaternion(row[3:7]).to_matrix().to_4x4()
    else:
        M = Euler(row[3:6], 'XYZ').to_matrix().to_4x4()
    M.translation = Vector(row[:3])
    return M


def _clear(o, paths):
    import craft
    ad = o.animation_data
    if ad is None or ad.action is None:
        return
    for fc in list(craft.curves(o)):
        if fc.data_path in paths and not fc.modifiers:
            try:
                ad.action.fcurves.remove(fc)
            except Exception:
                pass


def _car_outline():
    """Points on the car's panels in RIG_car's frame (every SHELL_ mesh and GLASS_pane as the scene holds them,
    modifiers applied; faces filled in so that no two points are further apart than about 4 to 8 cm), and how many
    meshes gave them. (None, 0) when this build has no cabin."""
    car = bpy.data.objects.get("RIG_car")
    if car is None:
        return None, 0
    dg = bpy.context.evaluated_depsgraph_get()
    Mi = np.linalg.inv(np.array(car.evaluated_get(dg).matrix_world))
    parts, n_obj = [], 0
    for o in bpy.data.objects:
        if o.type != 'MESH' or o.hide_render or not (o.name.startswith("SHELL_") or o.name == "GLASS_pane"):
            continue
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        try:
            n = len(me.vertices)
            if not n:
                continue
            co = np.empty(n * 3)
            me.vertices.foreach_get("co", co)
            mw = Mi @ np.array(oe.matrix_world)
            c = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
            parts.append(c)
            n_obj += 1
            me.calc_loop_triangles()
            nt = len(me.loop_triangles)
            if nt:
                tri = np.empty(nt * 3, 'i4')
                me.loop_triangles.foreach_get("vertices", tri)
                a, b, d = (c[tri.reshape(-1, 3)[:, k]] for k in range(3))
                e = np.maximum.reduce([np.linalg.norm(a - b, axis=1), np.linalg.norm(b - d, axis=1), np.linalg.norm(d - a, axis=1)])
                k = np.clip(np.ceil(e / 0.04), 1, 24).astype(int)
                for kk in np.unique(k[k > 1]):
                    m = k == kk
                    i, j = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1), indexing='ij')
                    ok = (i + j) <= kk
                    wa, wb = i[ok] / kk, j[ok] / kk
                    parts.append((a[m][:, None, :] * wa[None, :, None] + b[m][:, None, :] * wb[None, :, None]
                                  + d[m][:, None, :] * (1 - wa - wb)[None, :, None]).reshape(-1, 3))
        finally:
            oe.to_mesh_clear()
    return (np.concatenate(parts) if parts else None), n_obj


def _outline_table(P):
    """The body's outline from points P on its panels (car frame): x of the tail, x of the nose, half width, and
    T[slab, direction] = the farthest point from the car's line on the road (y = 0, z = 0), slabs of AIR_DX from
    the tail, directions of pi / AIR_NT from the right (0) over the top to the left (pi)."""
    nose = float(P[:, 0].max())
    tail = min(float(P[:, 0].min()), nose - W.LENGTH)        # the shell ends behind the seats; the body's rear end by world.py's length
    half = float(np.abs(P[:, 1]).max())
    low = P[P[:, 2] < 0.35]                                  # for the air the sills go down to the road (the gap under the floor belongs to the lying leaves: AIR_FLOOR)
    P = np.concatenate([P] + [low * np.array([1.0, 1.0, t]) for t in (0.0, 0.25, 0.5, 0.75)])
    z = np.maximum(P[:, 2], 0.0)
    nx = int(math.ceil((nose - tail) / AIR_DX))
    i = np.clip(((P[:, 0] - tail) / AIR_DX).astype(int), 0, nx - 1)
    j = np.clip((np.arctan2(z, P[:, 1]) / (math.pi / AIR_NT)).astype(int), 0, AIR_NT - 1)
    T = np.zeros((nx, AIR_NT))
    np.maximum.at(T, (i, j), np.hypot(P[:, 1], z))
    tc = np.arange(AIR_NT) + 0.5
    for row in T:                                            # a direction without a point: between its neighbours
        f = row > 0
        if f.any() and not f.all():
            row[~f] = np.interp(tc[~f], tc[f], row[f])
    full = T.max(axis=1) > 0
    first = int(np.argmax(full))
    T[:first] = T[first:first + max(1, int(round(0.5 / AIR_DX)))].max(axis=0)   # the unseen rear end: as high and as wide as the cabin's last half metre
    full = T.max(axis=1) > 0
    xs = np.arange(nx)
    for c in range(AIR_NT):                                  # a slab without a point: between its neighbours
        if not full.all():
            T[~full, c] = np.interp(xs[~full], xs[full], T[full, c])
    Tp = np.pad(T, 1, mode='edge')                           # each cell takes the farthest of itself and its eight neighbours: what is read between cells is never inside the panels
    T = np.max([Tp[1 + a:1 + a + nx, 1 + b:1 + b + AIR_NT] for a in (-1, 0, 1) for b in (-1, 0, 1)], axis=0)
    k = max(1, int(round(AIR_SMOOTH / AIR_DX)))              # the stream surfaces' outline: the farthest within AIR_SMOOTH along the car, then the mean of that: smooth, and nowhere inside T
    Tp = np.pad(T, ((k, k), (0, 0)), mode='edge')
    Tp = np.pad(np.max([Tp[a:a + nx] for a in range(2 * k + 1)], axis=0), ((k, k), (0, 0)), mode='edge')
    Ts = np.mean([Tp[a:a + nx] for a in range(2 * k + 1)], axis=0)
    return tail, nose, half, T, Ts


def _outline_r(tab, x, th, soft=False):
    """The outline's distance from the car's line in the slab at x (held at the body's two ends), direction th;
    soft: the evened outline of the stream surfaces."""
    tail, nose, half = tab[:3]
    T = tab[4] if soft else tab[3]
    nx, nt = T.shape
    u = np.clip((x - tail) / AIR_DX - 0.5, 0.0, nx - 1.0)
    v = np.clip(th / (math.pi / AIR_NT) - 0.5, 0.0, nt - 1.0)
    i0, j0 = np.minimum(u.astype(int), nx - 2), np.minimum(v.astype(int), nt - 2)
    fu, fv = u - i0, v - j0
    return T[i0, j0] * (1 - fu) * (1 - fv) + T[i0 + 1, j0] * fu * (1 - fv) + T[i0, j0 + 1] * (1 - fu) * fv + T[i0 + 1, j0 + 1] * fu * fv


def _carry(tab, pc, clear, n, nose, wake, soft=False):
    """Where the air puts the leaf points pc ([m, 3], car frame): r^n = r0^n + R^n along each point's own direction
    from the car's line on the road, in its own slab (x is kept). R = the outline + clear between the body's ends,
    swelling over `nose` m ahead and closing over `wake` m behind, fading from AIR_FAR[0] to AIR_FAR[1] off the line.
    n, nose, wake: numbers or arrays; soft: on the evened outline. Returns the points and the body's R (0 where the
    body is not abreast)."""
    tail, nose_x, half = tab[:3]
    x, y, z = pc[:, 0], pc[:, 1], pc[:, 2]
    zc = np.maximum(z, 0.0)
    r0 = np.hypot(y, zc)
    th = np.where(r0 > 1e-6, np.arctan2(zc, y), math.pi / 2)
    xa, xb = tail - clear, nose_x + clear
    Rb = _outline_r(tab, x, th, soft) + clear
    s = np.clip(1.0 - np.where(x > xb, (x - xb) / nose, np.where(x < xa, (xa - x) / wake, 0.0)), 0.0, 1.0)
    far = np.clip((r0 - AIR_FAR[0]) / (AIR_FAR[1] - AIR_FAR[0]), 0.0, 1.0)
    R = Rb * np.sqrt(s * s * (3 - 2 * s)) * (1 - far * far * (3 - 2 * far))
    g = np.clip((r0 / np.maximum(R, 1e-9) - 1.2) / 0.2, 0.0, 1.0)             # the hard rule leaves alone what is 1.4 R off and more
    R = R * (1 - (n - 2.0) / (AIR_HARD[0] - 2.0) * g * g * (3 - 2 * g))
    r1 = (r0 ** n + R ** n) ** (1.0 / n)
    k = r1 / np.maximum(r0, 1e-6)
    out = np.array(pc, float)
    out[:, 1] = np.where(r0 > 1e-6, y * k, r1 * np.cos(th))
    out[:, 2] = z + np.where(r0 > 1e-6, zc * (k - 1.0), r1 * np.sin(th))
    return out, np.where((x >= xa) & (x <= xb), Rb, 0.0)


def _air_clear(o):
    """Take this pass's keys off a leaf again (cue() may be called again after the data changed)."""
    import craft
    for fc in list(craft.curves(o)):
        if fc.data_path != "delta_location":
            continue
        if fc.modifiers:                                     # the fall's noise: its one key stays
            while len(fc.keyframe_points) > 1:
                fc.keyframe_points.remove(fc.keyframe_points[-1])
            fc.update()
        else:
            try:
                o.animation_data.action.fcurves.remove(fc)
            except Exception:
                pass


def _air_keys(o, ts, off):
    """The carried path as keys on delta_location (world metres; under them the leaf's own curves and noise go on)."""
    import craft
    n = 0
    for i in range(3):
        fc = next((c for c in craft.curves(o) if c.data_path == "delta_location" and c.array_index == i), None)
        if fc is None:
            o.keyframe_insert("delta_location", index=i, frame=1)
            fc = next(c for c in craft.curves(o) if c.data_path == "delta_location" and c.array_index == i)
        v0 = float(fc.keyframe_points[0].co[1])
        for t, v in zip(ts, off[:, i]):
            fc.keyframe_points.insert(float(t), v0 + float(v), options={'FAST'})
            n += 1
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
        fc.update()
    return n


def air_round_car():
    """Every moving leaf of LIFE against the car, for every frame of the take: see the block above. Reads the data's
    `car` only (the pose by eighths of a frame, the speed from it) and the panels the scene holds. Returns the keys."""
    import channels
    import craft
    D = channels.load(os.path.join(os.path.dirname(os.path.abspath(base.__file__)), "data"))
    C = base.course_of()
    P, n_obj = _car_outline()
    if P is None:                                            # a build without the cabin (--only LIFE): the body is world.py's box
        g = np.arange(-0.5, 0.5001, 0.02)
        P = np.array([(a * W.LENGTH, b * W.WIDTH, c * W.HEIGHT) for a in g for b in (-0.5, 0.5) for c in (0.1, 0.4, 0.7, 1.0)]
                     + [(a * W.LENGTH, b * W.WIDTH, W.HEIGHT) for a in g for b in g])
        print("LIFE air: this build has no cabin (no RIG_car / SHELL): the body is world.py's box, %.2f x %.2f x %.2f m" % (W.LENGTH, W.WIDTH, W.HEIGHT))
    tab = _outline_table(P)
    tail, nose_x, half, T = tab[:4]
    lo, hi = 1.0, float(W.FRAMES) + 0.5

    def pose(t):
        """the car at frames t: positions [m, 3], rotation matrices [m, 3, 3] (Euler XYZ, as _car_matrix)"""
        rows = np.asarray(D.frame("car", np.asarray(t, float)), float).reshape(len(t), -1)
        if rows.shape[1] >= 7:
            Rm = np.array([np.array(_car_matrix(r).to_3x3()) for r in rows])
        else:
            ca, sa, cb, sb, cc, sc = np.cos(rows[:, 3]), np.sin(rows[:, 3]), np.cos(rows[:, 4]), np.sin(rows[:, 4]), np.cos(rows[:, 5]), np.sin(rows[:, 5])
            Rm = np.array([[cb * cc, sa * sb * cc - ca * sc, ca * sb * cc + sa * sc],
                           [cb * sc, sa * sb * sc + ca * cc, ca * sb * sc - sa * cc],
                           [-sb, sa * cb, ca * cb]]).transpose(2, 0, 1)
        return rows[:, :3], Rm

    t_, R_ = pose(np.array([lo, 0.5 * (lo + hi)]))            # my matrices against _car_matrix's, once
    for k_, f_ in enumerate((lo, 0.5 * (lo + hi))):
        Mk = np.array(_car_matrix(np.asarray(D.frame("car", float(f_)), float).ravel()))
        if np.abs(Mk[:3, :3] - R_[k_]).max() > 1e-5 or np.abs(Mk[:3, 3] - t_[k_]).max() > 1e-3:      # mathutils keeps single precision
            raise ValueError("the car's pose is not read as _car_matrix reads it")
    cf = np.arange(lo, hi + 1e-9, 0.5)
    ct, cR = pose(cf)
    leaves_ = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith("LIFE_leaf_") and o.animation_data and o.animation_data.action]
    for o in leaves_:
        _air_clear(o)
    n_keys = n_in = 0
    told = dict(fall=0, thrown=0, under=0)
    worst = dict(fall=(0.0, "-", 0.0), thrown=(0.0, "-", 0.0), under=(0.0, "-", 0.0))
    for o in leaves_:
        loc, dlo = {}, {}
        for fc in craft.curves(o):
            if fc.data_path == "location":
                loc[fc.array_index] = fc
            elif fc.data_path == "delta_location":
                dlo[fc.array_index] = fc
        if len(loc) < 3:
            continue
        falling = any(len(fc.modifiers) for fc in loc.values())     # the fall is a loop (F-curve Cycles); a thrown leaf has plain keys
        if falling:
            a, b = lo, hi
        else:                                                # it lies still before its first key and after its last
            rg = [fc.range() for fc in loc.values()]
            a, b = max(lo, min(r[0] for r in rg) - 1.0), min(hi, max(r[1] for r in rg) + 1.0)

        def own(ts):
            """the leaf's own path at frames ts (its curves with their modifiers; world metres)"""
            return np.array([[loc[i].evaluate(t) + (dlo[i].evaluate(t) if i in dlo else o.delta_location[i]) for i in range(3)] for t in ts])

        m = (cf >= a) & (cf <= b)
        if not m.any():
            continue
        pcc = np.einsum('mi,mij->mj', own(cf[m]) - ct[m], cR[m])
        eng = (pcc[:, 0] > tail - AIR_WAKE - 2.0) & (pcc[:, 0] < nose_x + AIR_NOSE + 2.0) & (np.hypot(pcc[:, 1], np.maximum(pcc[:, 2], 0.0)) < AIR_FAR[1] + 0.5)
        if not eng.any():
            continue
        co = np.empty(len(o.data.vertices) * 3)
        o.data.vertices.foreach_get("co", co)
        clear = AIR_PANEL + float(np.linalg.norm(co.reshape(-1, 3) * np.array(o.scale), axis=1).max())   # the panel's air + the leaf's own length
        idx = np.flatnonzero(eng)
        ts_all, off_all, mode_all = [], [], []
        for run in np.split(idx, np.flatnonzero(np.diff(idx) > 2) + 1):      # each meeting, a frame more at both ends
            t0, t1 = max(lo, cf[m][run[0]] - 1.0), min(hi, cf[m][run[-1]] + 1.0)
            tf = np.arange(int(math.ceil(t0 / AIR_STEP - 1e-9)), int(math.floor(t1 / AIR_STEP + 1e-9)) + 1) * AIR_STEP
            pf = own(tf)
            tw, Rw = pose(tf)
            pcf = np.einsum('mi,mij->mj', pf - tw, Rw)
            ta, tb = np.clip(tf - AIR_STEP, lo, hi), np.clip(tf + AIR_STEP, lo, hi)
            v = np.linalg.norm(pose(tb)[0] - pose(ta)[0], axis=1) / ((tb - ta) / W.FPS)
            fast = np.clip((v - AIR_SLOW) / (AIR_FAST - AIR_SLOW), 0.0, 1.0) if falling else np.zeros(len(tf))
            fast = fast * fast * (3 - 2 * fast)
            n = AIR_HARD[0] + (2.0 - AIR_HARD[0]) * fast
            nose, wake = AIR_HARD[1] + (AIR_NOSE - AIR_HARD[1]) * fast, AIR_HARD[2] + (AIR_WAKE - AIR_HARD[2]) * fast
            off = np.zeros_like(pf)
            for seg in np.split(np.arange(len(tf)), np.flatnonzero(np.linalg.norm(np.diff(pf, axis=0), axis=1) > 1.0) + 1):   # the fall's loop starts again: a new leaf
                p0, pcs = pf[seg], pcf[seg]
                zg = np.asarray(C.height(p0[:, :2]), float).ravel()
                h0 = p0[:, 2] - np.where(np.isfinite(zg), zg, p0[:, 2].min())
                over_it = (pcs[:, 0] > tail - clear) & (pcs[:, 0] < nose_x + clear) & (np.abs(pcs[:, 1]) < half + clear)
                if over_it.any() and h0[int(np.argmax(over_it))] < AIR_FLOOR:
                    # on the road when the car comes over it: it stays under the floor, and rises behind the car
                    gone = np.hypot(np.maximum(0.0, np.maximum(tail - clear - pcs[:, 0], pcs[:, 0] - nose_x - clear)), np.maximum(0.0, np.abs(pcs[:, 1]) - half - clear))
                    off[seg, 2] = np.minimum(h0, max(AIR_LIE, float(h0.min())) + AIR_RISE * gone) - h0
                    mode = "under"
                else:
                    q, Rb = _carry(tab, pcs, clear, n[seg], nose[seg], wake[seg], falling)
                    off[seg] = np.einsum('mij,mj->mi', Rw[seg], q - pcs)
                    n_in += int((np.hypot(q[:, 1], np.maximum(q[:, 2], 0.0)) < Rb - 1e-6).sum())
                    mode = "fall" if falling else "thrown"
                dm = np.linalg.norm(off[seg], axis=1)
                if dm.max() > 0.002:
                    mode_all.append(mode)
                    if dm.max() > worst[mode][0]:
                        worst[mode] = (float(dm.max()), o.name, float(tf[seg][int(dm.argmax())]))
            ts_all.append(tf)
            off_all.append(off)
        ts_all, off_all = np.concatenate(ts_all), np.concatenate(off_all)
        d = np.linalg.norm(off_all, axis=1)
        if d.max() <= 0.002:
            continue
        keep = d > 1e-5
        keep = (keep | np.roll(keep, 1) | np.roll(keep, -1)) & (ts_all > lo)         # the still keys next to the moved ones stay, the rest go
        off_all[d <= 1e-5] = 0.0
        n_keys += _air_keys(o, ts_all[keep], off_all[keep])
        for md in set(mode_all):
            told[md] += 1
    print("LIFE air: the car's outline from %d meshes of the cabin (x %.2f..%.2f m, half width %.2f, top %.2f; +%.2f m and the leaf's length); "
          "of %d moving leaves %d falling are carried round the body (farthest %.2f m: %s, frame %.1f), %d thrown are kept off the panels "
          "(%.2f m: %s, frame %.1f), %d on the road stay under the floor until the car has gone (%.2f m: %s, frame %.1f); "
          "%d keys by eighths of a frame; baked points inside the outline: %d" % (
              (n_obj, tail, nose_x, half, float(P[:, 2].max()), AIR_PANEL, len(leaves_), told["fall"]) + worst["fall"] + (told["thrown"],) + worst["thrown"]
              + (told["under"],) + worst["under"] + (n_keys, n_in)))
    return n_keys


def cue(lying=None, crow_set=None):
    """What answers the car, keyed from the data's `path` and `car` (frames of S1; the only shot, nothing before it).
    Safe to call again after the data changed: shot_s1.py may call `region_life.cue()`."""
    tr = _track()
    if tr is None:
        return 0
    fr, cs, cd, car = tr
    cs = np.maximum.accumulate(cs)
    C = base.course_of()
    rng = np.random.default_rng(SEED_LEAVES + 1)
    wet = base.wet()
    f_at = lambda s: float(np.interp(s, cs, fr))
    n_keys = 0
    # ---- leaves ------------------------------------------------------------------------------------------------
    if lying is None:
        lying = [o for o in bpy.data.objects if o.name.startswith("LIFE_leaf_") and "life_s" in o.keys()]
    free = [o for o in lying if not o.get("life_stuck")]
    mid = sorted((o for o in free if LEAF_S0 + 6 < o["life_s"] < LEAF_S1 - 2), key=lambda o: abs(o["life_d"] - float(np.interp(f_at(o["life_s"]), fr, cd))))


    n_fly = int(N_FLYERS * (1.0 if wet else 1.6))
    cand = sorted((o for o in free if LEAF_OPEN_S + 3 < o["life_s"] < LEAF_S1 + LEAF_TAIL - 2
                   and abs(o["life_d"] - float(np.interp(f_at(o["life_s"]), fr, cd))) < 0.8), key=lambda o: o["life_s"])
    if len(cand) > n_fly:
        cand = [cand[int(round(i * (len(cand) - 1) / (n_fly - 1)))] for i in range(n_fly)]
    flyers = set(o.name for o in (cand if cand else mid[:n_fly]))
    gain = 1.0 if wet else 1.8
    for o in free:
        _clear(o, ("location", "rotation_euler"))
        s, d = o["life_s"], o["life_d"]
        f0 = f_at(s - W.LENGTH / 2)                                   # the bumper is over the leaf
        if f0 >= W.FRAMES - 2 or s < cs[0] + 3:
            continue
        rel = d - float(np.interp(f0, fr, cd))
        rest, rot0 = o.matrix_world.translation.copy(), Vector(o.rotation_euler)
        spin = Vector((rng.normal(0, 5), rng.normal(0, 5), rng.normal(0, 4)))
        if o.name in flyers:
            o.data = _air_mesh(o.data)                 # seen against the sky from below: the light comes through it
            # caught by the air over the bonnet: up the glass and over the roof, a few frames, with the car
            side = rel + rng.normal(0, 0.25)
            rows, rrows = [(f0 - 1.5, rest)], [(f0 - 1.5, rot0)]
            prof = ((0.0, 2.02, 0.42), (1.0, 1.55, 0.86), (2.0, 1.12, 1.02), (3.2, 0.74, 1.13), (4.6, 0.42, 1.42), (5.8, 0.02, 1.56), (7.2, -0.9, 1.62), (9.5, -2.6, 1.75))
            slow = rng.uniform(0.28, 0.8)
            for dt, x, z in prof:
                for sub in (0.0, 0.5):
                    f = f0 + (dt + sub * 0.0) * slow
                    if sub:
                        continue
                    i = int(np.clip(round((f - 1.0) * 2), 0, len(fr) - 1))
                    f = fr[i]
                    M = _car_matrix(car[i])
                    y = side * (1.0 + 0.12 * dt) + 0.05 * math.sin(dt * 2 + side * 9)
                    p = M @ Vector((x, y, z + 0.05 + 0.03 * math.sin(dt * 3.1 + side * 5)))
                    rows.append((float(f), p))
                    rrows.append((float(f), rot0 + spin * (0.5 * dt)))
            end = rows[-1][1] + Vector((rng.normal(0, 0.6), rng.normal(0, 0.6), 0))
            end.z = float(np.asarray(C.height(np.array([[end.x, end.y]])), float).ravel()[0]) + 0.004
            rows.append((rows[-1][0] + 38, end))
            rrows.append((rows[-1][0], rot0 + spin * 9.0))
        else:
            under = abs(rel) < W.WIDTH / 2
            fa = f0 + (W.LENGTH / max(8.0, 1.0)) * 0.0 + (3.0 if under else 1.0)      # the tail has gone over / the side wash
            up = (rng.uniform(0.25, 1.1) if under else rng.uniform(0.04, 0.3) * max(0.0, 1.9 - abs(rel))) * gain
            if up < 0.03:
                continue
            a = C.at(s)
            tan, left = Vector(np.asarray(a.tan, float).ravel().tolist()), Vector(np.asarray(a.left, float).ravel().tolist())
            out_ = left * ((1 if rel >= 0 else -1) * rng.uniform(0.2, 1.4) * (1.0 if not under else 0.7)) + tan * rng.uniform(0.5, 3.0) * gain
            T = rng.uniform(22, 40) * (1.0 if wet else 1.5)
            rows, rrows = [(fa - 1, rest)], [(fa - 1, rot0)]
            for t in (0.12, 0.3, 0.5, 0.72, 0.9):
                p = rest + out_ * (1 - (1 - t) ** 2) + Vector((0, 0, up * 4 * t * (1 - t) ** 1.5 * 1.6))
                p += left * (0.25 * up * math.sin(t * 9 + s))
                rows.append((fa + T * t, p))
                rrows.append((fa + T * t, rot0 + spin * t * 1.5))
            end = rest + out_
            end.z = float(np.asarray(C.height(np.array([[end.x, end.y]])), float).ravel()[0]) + 0.004
            rows.append((fa + T, end))
            rrows.append((fa + T, rot0 + spin * 1.5 + Vector((0, 0, 0))))
        _keys(o, "location", rows)
        _keys(o, "rotation_euler", rrows)
        n_keys += len(rows)

    try:
        n_keys += air_round_car()
    except Exception as e:                                   # noqa: BLE001  (the crows and the wake are still keyed)
        import traceback
        traceback.print_exc()
        print("LIFE air FAILED, the leaves keep their own paths: %s: %s" % (type(e).__name__, e))
    # ---- crows -------------------------------------------------------------------------------------------------
    if crow_set is None:
        crow_set = []
        for k in range(2):
            b = bpy.data.objects.get("LIFE_crow_%d" % k)
            if b:
                crow_set.append((b, [bpy.data.objects.get("LIFE_crow_%d_wing_%s" % (k, nm)) for nm in ("L", "R")]))
    for k, (body, wings) in enumerate(crow_set):
        _clear(body, ("location", "rotation_euler", "hide_render"))
        for w_ in wings:
            _clear(w_, ("rotation_euler", "scale"))
        s0 = CROW_S[k]
        f_go = f_at(s0 - CROW_FLEE_M[k])
        f_by = f_at(s0)
        a = C.at(s0)
        tan, left = Vector(np.asarray(a.tan, float).ravel().tolist()), Vector(np.asarray(a.left, float).ravel().tolist())
        rest = body.matrix_world.translation.copy()
        yaw0 = body.rotation_euler.z
        sideways = (1.0, -1.0)[k]                       # the first to the left over the alders, the slow one right
        per = (6.2, 7.6)[k]
        vs, l1, l2, t_l, h1, h2, t_h = ((8.5, 0.5, 3.2, 1.1, 0.5, 2.6, 1.0), (6.5, 0.3, 2.2, 0.8, 0.35, 1.6, 0.9))[k]

        def pos(t, j=0.0):
            # low along the pale road first (a dark bird is seen against the wet tarmac), then up and over the trees
            e = 1 - math.exp(-t / 0.45)
            return rest + tan * (vs * t * e) + left * (sideways * (l1 * t + l2 * max(0.0, t - t_l) ** 2)) + Vector(
                (0, 0, 0.05 + 0.2 * e + h1 * t + h2 * max(0.0, t - t_h) ** 1.6 + 0.05 * math.sin(2 * math.pi * j / per)))

        rows, rrows = [(f_go - 4, rest)], [(f_go - 4, Vector((0, 0, yaw0)))]
        rows.append((f_go, rest + Vector((0, 0, 0.05))))
        rrows.append((f_go, Vector((0, -0.3, yaw0))))
        nfl = int((f_by - f_go) + 40)
        yaw = yaw0
        for j in range(2, nfl, 2):
            t = j / W.FPS
            p, q = pos(t, j), pos(t + 0.05, j)
            v = q - p
            dy = (math.atan2(v.y, v.x) - yaw + math.pi) % (2 * math.pi) - math.pi
            yaw += dy * min(1.0, 0.25 + t)                # it turns into its way in the first beats
            climb = math.atan2(v.z, math.hypot(v.x, v.y))
            rows.append((f_go + j, p))
            rrows.append((f_go + j, Vector((sideways * -0.2 * min(1.0, t), -0.25 - 0.8 * climb, yaw))))
        _keys(body, "location", rows)
        _keys(body, "rotation_euler", rrows)
        for w_ in wings:
            sgn = 1 if w_.name.endswith("L") else -1
            fold_r, fold_s = Vector((sgn * -0.9, 0.0, sgn * -1.25)), Vector((1.0, 0.55, 1.0))
            wr, ws = [(f_go - 3, fold_r)], [(f_go - 3, fold_s), (f_go + 1, Vector((1, 1, 1)))]
            j = 0.0
            up = True
            while j < nfl:
                wr.append((f_go + 1 + j, Vector((sgn * (0.95 if up else -0.6), 0.0, sgn * (-0.1 if up else -0.3)))))
                j += per * (0.42 if up else 0.58)
                up = not up
            _keys(w_, "rotation_euler", wr, interp='BEZIER')
            _keys(w_, "scale", ws)
        hide = [(1, False), (int(f_go + nfl - 1), False), (int(f_go + nfl), True)]
        body.hide_render = False
        for f, hv in hide:
            body.hide_render = hv
            body.keyframe_insert("hide_render", frame=f)
            for w_ in wings:
                w_.hide_render = hv
                w_.keyframe_insert("hide_render", frame=f)
        n_keys += len(rows)

    prng = np.random.default_rng(SEED_CROWS + 9)
    for k in range(N_PIGEONS):
        body = bpy.data.objects.get("LIFE_pigeon_%d" % k)
        if body is None or PIGEON_S - PIGEON_FLEE_M < cs[0] + 2:
            continue
        wings = [bpy.data.objects.get("LIFE_pigeon_%d_wing_%s" % (k, nm)) for nm in ("L", "R")]
        _clear(body, ("location", "rotation_euler", "hide_render"))
        for w_ in wings:
            _clear(w_, ("rotation_euler", "scale", "hide_render"))
        f_go = f_at(PIGEON_S - PIGEON_FLEE_M) + (0.0 if k == 0 else prng.uniform(3.0, 13.0))
        a = C.at(float(body.get("life_bird_s", PIGEON_S)))
        tan, left = Vector(np.asarray(a.tan, float).ravel().tolist()), Vector(np.asarray(a.left, float).ravel().tolist())
        rest = body.matrix_world.translation.copy()
        yaw0 = body.rotation_euler.z
        way = (tan * prng.uniform(0.55, 1.05) - left * 0.9).normalized()          # away from the road, over the felled ground
        vs, clim, per = prng.uniform(9.5, 12.5), prng.uniform(1.6, 2.6), prng.uniform(3.6, 4.6)
        wob = prng.uniform(0, 6.28)

        def ppos(t):
            e = 1 - math.exp(-t / 0.35)
            return rest + way * (vs * t * e) + left * (0.5 * math.sin(1.7 * t + wob)) + Vector((0, 0, 0.1 + 0.9 * e + clim * t + 0.5 * max(0.0, t - 1.2) ** 1.5))

        rows, rrows = [(f_go - 3, rest), (f_go, rest + Vector((0, 0, 0.06)))], [(f_go - 3, Vector((0, 0, yaw0))), (f_go, Vector((0, -0.5, yaw0)))]
        nfl = 150
        yaw = yaw0
        for j in range(2, nfl, 2):
            t = j / W.FPS
            p_, q_ = ppos(t), ppos(t + 0.05)
            v = q_ - p_
            dy = (math.atan2(v.y, v.x) - yaw + math.pi) % (2 * math.pi) - math.pi
            yaw += dy * min(1.0, 0.3 + 1.5 * t)
            rows.append((f_go + j, p_))
            rrows.append((f_go + j, Vector((0.15 * math.sin(2.3 * t + wob), -0.2 - 0.8 * math.atan2(v.z, math.hypot(v.x, v.y)), yaw))))
        _keys(body, "location", rows)
        _keys(body, "rotation_euler", rrows)
        for w_ in wings:
            sgn = 1 if w_.name.endswith("L") else -1
            wr, ws = [(f_go - 2, Vector((sgn * -0.9, 0.0, sgn * -1.25)))], [(f_go - 2, Vector((1.0, 0.55, 1.0))), (f_go + 1, Vector((1, 1, 1)))]
            j, up = 0.0, True
            while j < nfl:
                wr.append((f_go + 1 + j, Vector((sgn * (1.05 if up else -0.7), 0.0, sgn * (-0.1 if up else -0.3)))))
                j += per * (0.45 if up else 0.55)
                up = not up
            _keys(w_, "rotation_euler", wr, interp='BEZIER')
            _keys(w_, "scale", ws)
        for f, hv in ((1, False), (int(f_go + nfl - 2), False), (int(f_go + nfl - 1), True)):
            for o_ in [body] + wings:
                o_.hide_render = hv
                o_.keyframe_insert("hide_render", frame=f)
        n_keys += len(rows)
    # ---- the wake: tape, flag, jacket, umbrella snap as the car goes by ---------------------------------------
    import craft
    try:                                             # loose things that were made after LIFE was built
        animate_loose(quiet=True)
    except Exception as e:                           # noqa: BLE001
        print("LIFE cue: loose things not looked for again (%s)" % e)
    for o in bpy.data.objects:
        if "life_s" not in o.keys() or o.name.startswith("LIFE_leaf_"):
            continue
        s = float(o["life_s"])
        if not (cs[0] + 2 < s < cs[-1] - 1):
            continue
        fp = f_at(s)
        try:
            d = float(np.asarray(C.locate(np.array([[o.matrix_world.translation.x, o.matrix_world.translation.y]]))[1], float).ravel()[0])
        except Exception:
            d = 4.0
        near = float(np.clip(1.0 - (abs(d) - 2.0) / 7.0, 0.15, 1.0))       # the wake dies away from the road
        sgn = -1.0 if d > 0 else 1.0
        wv = o.modifiers.get("LIFE_wave") if hasattr(o, "modifiers") else None
        amp0 = float(o.get("life_wave", 0.0))
        if wv is not None and amp0 > 0:
            for fc in list(craft.curves(o)):
                if fc.data_path.endswith("height"):
                    o.animation_data.action.fcurves.remove(fc)
            rows = [(fp - 3, amp0), (fp + 3, amp0 * (1 + 2.6 * near)), (fp + 10, amp0 * (1 + 1.7 * near)), (fp + 26, amp0 * (1 + 0.6 * near)), (fp + 60, amp0)]
            for f, v in rows:
                wv.height = v
                wv.keyframe_insert("height", frame=f)
            wv.height = amp0
        # a gust on the delta rotation: thrown along the car's way, back and through, dying (keys under the noise)
        for fc in craft.curves(o):
            if fc.data_path == "delta_rotation_euler" and fc.array_index in (1, 2):
                while len(fc.keyframe_points) > 1:
                    fc.keyframe_points.remove(fc.keyframe_points[-1])
                base_v = fc.keyframe_points[0].co[1]
                fc.keyframe_points[0].co[0] = 1.0
                k_ = (0.5 if fc.array_index == 2 else 0.28) * float(o.get("life_held", 1.0))
                for df, a in ((-2, 0.0), (3, 1.0), (8, -0.55), (14, 0.34), (21, -0.18), (30, 0.08), (44, 0.0)):
                    fc.keyframe_points.insert(fp + df, base_v + sgn * a * k_ * near, options={'FAST'})
                fc.update()
        n_keys += 7
    print("LIFE cue: keyed from the data (car at s %.0f..%.0f): %d flyers of %d leaves, crows lift at frames %s" % (
        cs[0], cs[-1], len(flyers), len(free), ", ".join("%.0f" % f_at(CROW_S[k] - CROW_FLEE_M[k]) for k in range(2))))
    print("LIFE cue: flyers reach the bonnet at frames %s; pigeons go up at frame %.0f" % (
        " ".join(sorted("%.0f" % f_at(o["life_s"] - W.LENGTH / 2) for o in free if o.name in flyers)), f_at(PIGEON_S - PIGEON_FLEE_M)))
    return n_keys


# =================================================== build ===================================================
def _part(label, fn, *args):
    """One part of the package. If it fails (a neighbour's thing is not where base.py said, a name is missing), the
    reason is printed, what the part had made so far is taken out, and the other parts are still built."""
    before = set(bpy.data.objects.keys())
    try:
        return fn(*args)
    except Exception as e:                                  # noqa: BLE001  (one part must not cost the package)
        import traceback
        traceback.print_exc()
        print("LIFE %s FAILED and was left out: %s: %s" % (label, type(e).__name__, e))
        for nm in set(bpy.data.objects.keys()) - before:
            o = bpy.data.objects.get(nm)
            if o is not None and nm.startswith("LIFE_"):
                bpy.data.objects.remove(o, do_unlink=True)
        return None


def build():
    coll = _coll()
    ob = bpy.data.objects
    car, strap, cable, head = ob.get("RIG_car"), ob.get("RIG_strap"), ob.get("RIG_cable"), ob.get("RIG_head")
    if car and strap and CABIN_STRAP:
        _part("strap end", strap_end, car, strap)
    if car and cable and head:
        _part("intercom lead", intercom_lead, car, cable, head)
    if car and cable and CABIN_CARD:
        _part("time card", time_card, car, cable)
    _part("tape tails", tape_tails)
    _part("umbrella", umbrella)
    _part("marshal", marshal)
    cr = _part("crows", crows)
    _part("pigeons", pigeons)
    lying = _part("leaves", leaves)
    _part("leaf litter", leaf_litter)
    _part("loose things", animate_loose)
    if len(base.SHOTS) == 1:                 # one take: the data's frames are the scene's frames
        _part("cue", cue, lying, cr)
    n = sum(len(o.data.polygons) for o in coll.objects if o.type == 'MESH')
    print("LIFE built: %d objects, %d polygons (before modifiers)" % (len(coll.objects), n))
    return coll


LEAF_S0, LEAF_S1, CROW_S = W.place_s(LEAF_S0), W.place_s(LEAF_S1), W.place_rows(CROW_S)
MARSHAL_S, UMBRELLA_S, TAPE_STAKES = W.place_s(MARSHAL_S), W.place_s(UMBRELLA_S), W.place_rows(TAPE_STAKES)


MARSHAL_D, UMBRELLA_D, PIGEON_D = W.place_d(MARSHAL_D), W.place_d(UMBRELLA_D), W.place_d(PIGEON_D)
TAPE_STAKES = W.place_rows(TAPE_STAKES, (), d=(1,))
