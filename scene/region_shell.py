"""region_shell.py: package SHELL of "Rain stage": the car's body seen from inside, and its cage.

Everything is built in the CAR FRAME (world.py's numbers: +X forward, +Y left, +Z up, origin on the road under the
middle of the wheelbase) as if the car stood at the world's origin; `_adopt()` then parents every object to RIG_car
with an identity parent-inverse, so the built coordinates ARE the local ones. Nothing here moves: the cabin rides
RIG_car; the arm of the camera's mount is aimed at RIG_mount by a Damped Track on MY object (no key, no driver).

One function per kind of thing (`build_*`), run through `_part()` so that one kind that fails says so loudly
(`SHELL PART FAILED`) and the others still stand.  Counts, places and seeds are the constants below.
Weather: read only through base.wet() (mud wet or dry, the bonnet's water, drops on the side panes).
"""
import os
import math
import random
import sys
import time
import traceback

import bpy
import numpy as np
from mathutils import Matrix, Vector

import base
import world as W

if os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit") not in sys.path:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"))
from fitout import parts, wear          # noqa: E402
from fitout.parts import via            # noqa: E402

ID = "SHELL"
P_ = ID + "_"
SEED = 41

# ---- numbers of this package (car frame, metres) ---------------------------------------------------------------
R = W.CAGE_TUBE_R                                   # 45 mm tube
D = 2 * R
HX = W.CAGE_MAIN_HOOP_X
FZ, RZ = W.FLOOR_Z, W.ROOF_Z
HALF = W.CABIN_HALF_W                               # inner face of the door cards
BODY_HALF = 0.80                                    # outer skin of the cabin at the doors (inside of it is what we see)
GB, GT, (WB, WT) = W.GLASS_BASE, W.GLASS_TOP, W.GLASS_HALF_W


def _sight_z(x):

    cx, cz = W.LENS_POS[0], W.LENS_POS[2]
    return cz - (x - cx) * (cz - GB[1]) / (GB[0] - cx)


SILL_Z = 0.30                                       # top of the sill: lower edge of the door opening
BELT_Z = 0.965                                      # top of the door, lower edge of the side pane
RAIL_Z = 1.31                                       # upper edge of the side pane (the cant rail)
B_PILLAR_X = -0.72                                  # rear edge of the front door
REAR_X = -1.56                                      # the rear bulkhead of what we build
TOE_X, FIRE_X = 0.80, 1.00                          # where the toe board begins, and the firewall
CAGE_KNEE = (0.765, 0.685, GB[1] - 0.012)           # the A-leg's bend at the dash corner (|y|)


CAGE_TOP = (0.17, 0.585, 1.335)                     # its bend at the header: the header bar sits above the glass line
CAGE_FOOT_A = (0.80, 0.70, FZ)
HOOP_FOOT_Y, HOOP_TOP_Y = 0.68, 0.585
SEAT_HEADWING_FRONT_X = -0.270                      # the head wing ends here: ahead of x -0.2575 camera F (lens -0.44, -0.19, 1.03) sees it in front of the helmet
VENT_C = (0.055, 0.02)                              # roof vent centre (x, y)
N_MUD, N_PRIMER, N_TOUCHUP, N_DUST = 20, 12, 6, 10
BODY_WHITE = (0.40, 0.41, 0.41)                     # the shell's paint: a dirty white (reads grey in the dark cabin)
UPPER_DARK = (0.052, 0.053, 0.056)                  # anti-glare satin black round the screen: pillars, header, roof
CAGE_BLACK = (0.030, 0.030, 0.033)

_T0 = [0.0]
_REPORT = {}


# =================================================================================================================
# helpers
# =================================================================================================================
def _col():
    return base._coll(ID)


def _obj(name, verts, faces, mat=None, smooth=False):
    me = bpy.data.meshes.new(P_ + name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    o = bpy.data.objects.new(P_ + name, me)
    _col().objects.link(o)
    if mat is not None:
        me.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return o


def _bevel(o, width=0.002, segments=2):
    m = o.modifiers.new("bevel", 'BEVEL')
    m.width, m.segments, m.limit_method, m.angle_limit = width, segments, 'ANGLE', math.radians(35)
    m.harden_normals = False
    return o


def _box(name, lo, hi, mat, bevel=0.0025, rot=None, pivot=None):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if rot is not None:
        c = Vector(pivot if pivot is not None else [(a + b) / 2 for a, b in zip(lo, hi)])
        M = rot.to_matrix() if hasattr(rot, "to_matrix") else rot
        v = [tuple(M @ (Vector(p) - c) + c) for p in v]
    o = _obj(name, v, f, mat)
    if bevel:
        _bevel(o, bevel)
    return o


def _grid(name, fn, us, vs, mat, smooth=True, flip=False):
    """a sheet: fn(u, v) -> (x, y, z) over the two lists of parameters"""
    nu, nv = len(us), len(vs)
    V = [fn(u, v) for u in us for v in vs]
    F = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a, b, c, d = i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j
            F.append((a, d, c, b) if flip else (a, b, c, d))
    return _obj(name, V, F, mat, smooth)


def _loft(name, sections, mat, caps=True, smooth=False, bevel=0.0):
    """closed sections (lists of points, the same number in each) joined in turn"""
    n = len(sections[0])
    V = [p for s in sections for p in s]
    F = []
    for i in range(len(sections) - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            F.append((a, b, b + n, a + n))
    if caps:
        F.append(tuple(reversed(range(n))))
        F.append(tuple(range((len(sections) - 1) * n, len(sections) * n)))
    o = _obj(name, V, F, mat, smooth)
    if bevel:
        _bevel(o, bevel)
    return o


def _tube(name, pts, r, mat, n=10, caps=True):
    """a round line through points (cables, rods, lanyards)"""
    pts = [Vector(p) for p in pts]
    secs = []
    up = Vector((0, 0, 1))
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = t.cross(up)
        if a.length < 1e-4:
            a = t.cross(Vector((0, 1, 0)))
        a.normalize()
        b = t.cross(a).normalized()
        rr = r[i] if isinstance(r, (list, tuple)) else r
        secs.append([tuple(p + (a * math.cos(2 * math.pi * k / n) + b * math.sin(2 * math.pi * k / n)) * rr) for k in range(n)])
    return _loft(name, secs, mat, caps=caps, smooth=True)


def _smooth_path(pts, n=6):
    """Catmull-Rom through the points"""
    P = [Vector(p) for p in pts]
    P = [P[0]] + P + [P[-1]]
    out = []
    for i in range(1, len(P) - 2):
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * P[i]) + (-P[i - 1] + P[i + 1]) * t + (2 * P[i - 1] - 5 * P[i] + 4 * P[i + 1] - P[i + 2]) * t * t
                              + (-P[i - 1] + 3 * P[i] - 3 * P[i + 1] + P[i + 2]) * t ** 3))
    out.append(P[-2])
    return out


def _feathered(mat):
    """a twin of a patch's material whose rim breaks up and fades out (by the mesh's point attribute `feather`: 1 inside,
    0 on the outline), so that a flat patch of paint, primer or dried mud does not end in a cut line"""
    name = mat.name + "_feather"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = mat.copy()
    m.name = name
    nt = m.node_tree
    out = next(nd for nd in nt.nodes if nd.type == 'OUTPUT_MATERIAL')
    src = out.inputs["Surface"].links[0].from_socket
    att = nt.nodes.new("ShaderNodeAttribute"); att.attribute_name = "feather"
    noi = nt.nodes.new("ShaderNodeTexNoise"); noi.inputs["Scale"].default_value = 11.0; noi.inputs["Detail"].default_value = 4.0
    a = nt.nodes.new("ShaderNodeMath"); a.operation = 'MULTIPLY_ADD'; a.inputs[1].default_value = 0.6; a.inputs[2].default_value = -0.55
    b = nt.nodes.new("ShaderNodeMath"); b.operation = 'ADD'
    c = nt.nodes.new("ShaderNodeMath"); c.operation = 'MULTIPLY'; c.inputs[1].default_value = 4.0; c.use_clamp = True
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(noi.outputs["Fac"], a.inputs[0])
    nt.links.new(a.outputs[0], b.inputs[0]); nt.links.new(att.outputs["Fac"], b.inputs[1])
    nt.links.new(b.outputs[0], c.inputs[0])
    nt.links.new(c.outputs[0], mix.inputs[0]); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(src, mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def _blob(name, centre, normal, size, mat, seed, dome=0.0, n=26, lift=0.0006, rough=0.35, tangent=None):
    """an irregular patch lying on a surface (a worn place, a touch-up, a splash of mud); dome > 0 makes a clod"""
    rnd = random.Random(seed)
    nrm = Vector(normal).normalized()
    t = Vector(tangent) if tangent is not None else (Vector((1, 0, 0)) if abs(nrm.x) < 0.9 else Vector((0, 1, 0)))
    t = (t - nrm * t.dot(nrm)).normalized()
    b = nrm.cross(t)
    c = Vector(centre) + nrm * lift
    sx, sy = (size, size) if isinstance(size, (int, float)) else size
    ph = [rnd.uniform(0, 6.283) for _ in range(4)]
    am = [rnd.uniform(0.3, 1.0) * rough * 0.6 / (k + 1) for k in range(4)]
    flat = dome <= 0.0015 and min(sx, sy) >= 0.0085         # a flat patch big enough to show its outline: its rim fades out
    rings = 3 if dome else (2 if flat else 1)
    V = [tuple(c + nrm * dome)]
    F = []
    for ri in range(1, rings + 1):
        f = ri / rings
        for k in range(n):
            a = 2 * math.pi * k / n
            rr = 1.0 + sum(am[j] * math.sin((j + 2) * a + ph[j]) for j in range(4))
            h = dome * (1 - f * f) * (1 + 0.35 * math.sin(5 * a + ph[0] + ri))
            V.append(tuple(c + (t * math.cos(a) * sx + b * math.sin(a) * sy) * rr * f + nrm * h))
    for k in range(n):
        F.append((0, 1 + k, 1 + (k + 1) % n))
    for ri in range(1, rings):
        o0, o1 = 1 + (ri - 1) * n, 1 + ri * n
        for k in range(n):
            F.append((o0 + k, o1 + k, o1 + (k + 1) % n, o0 + (k + 1) % n))
    if not flat:
        return _obj(name, V, F, mat, smooth=True)
    try:
        fm = _feathered(mat)
    except Exception as e:                                  # the plain patch is better than none
        _log("feather of %s failed: %r" % (mat.name, e))
        return _obj(name, V, F, mat, smooth=True)
    o = _obj(name, V, F, fm, smooth=True)
    at = o.data.attributes.new("feather", 'FLOAT', 'POINT')
    at.data.foreach_set("value", [1.0] * (len(V) - n) + [0.0] * n)
    return o


def _lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _at_z(a, b, z):
    return _lerp(a, b, (z - a[2]) / (b[2] - a[2]))


def _bent(pts, rb, step_deg=10.0):
    """The centre line of a bent tube through corner points, as the kit's tube_frame makes it (fitout.parts._fillet_path: every     corner rounded to rb, the arc in steps of 10 degrees)."""
    P = [np.asarray(p, float) for p in pts]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        u, v = P[i] - P[i - 1], P[i + 1] - P[i]
        lu, lv = float(np.linalg.norm(u)), float(np.linalg.norm(v))
        u, v = u / lu, v / lv
        th = math.acos(float(np.clip(np.dot(u, v), -1, 1)))
        if th < math.radians(1.0) or rb <= 0:
            out.append(P[i])
            continue
        T = min(rb * math.tan(th / 2), .45 * lu, .45 * lv)
        R = T / math.tan(th / 2)
        A = P[i] - u * T
        w = (v - u) / np.linalg.norm(v - u)
        C = P[i] + w * (R / math.cos(th / 2))
        n_in = (C - A) / np.linalg.norm(C - A)
        k = max(2, int(math.ceil(math.degrees(th) / step_deg)))
        for q in range(k + 1):
            ph = th * q / k
            out.append(C + R * (-n_in * math.cos(ph) + u * math.sin(ph)))
    out.append(P[-1])
    return np.array(out)


def _bent_near(path, p):
    """The point of a bent line nearest to p (a corner point: the place on its bend)."""
    p = np.asarray(p, float)
    best = None
    for a, b in zip(path[:-1], path[1:]):
        d = b - a
        t = min(1.0, max(0.0, float(np.dot(p - a, d) / max(float(np.dot(d, d)), 1e-18))))
        q = a + t * d
        dist = float(np.linalg.norm(p - q))
        if best is None or dist < best[0]:
            best = (dist, q)
    return tuple(float(x) for x in best[1])


def _bent_at_z(path, z):
    """The first point of a bent line at height z, from its first point on."""
    for a, b in zip(path[:-1], path[1:]):
        if (a[2] - z) * (b[2] - z) <= 0 and a[2] != b[2]:
            return tuple(float(x) for x in a + (b - a) * ((z - a[2]) / (b[2] - a[2])))
    raise ValueError("the bent line does not reach z %.3f" % z)


def _bend_apex(a, c, b, rb):
    """The apex of the true arc of radius rb at the corner c between the legs to a and b."""
    a, c, b = (np.asarray(x, float) for x in (a, c, b))
    u1, u2 = (a - c) / np.linalg.norm(a - c), (b - c) / np.linalg.norm(b - c)
    half = 0.5 * math.acos(float(np.clip(np.dot(u1, u2), -1, 1)))
    bis = (u1 + u2) / np.linalg.norm(u1 + u2)
    return tuple(float(x) for x in c + bis * rb * (1.0 / math.sin(half) - 1.0))


def _side(p, s):
    return (p[0], s * p[1], p[2])


# ---- materials ---------------------------------------------------------------------------------------------------
def _mat(name, rgb, rough=0.6, metallic=0.0, vary=0.12, scale=14.0, rvary=0.12, bump=0.0, bump_scale=120.0, spec=None,
         dirt=None, dirt_z=None, coat=0.0, dust_up=0.0):
    """a plain material with what a used thing has: uneven colour and gloss at two sizes, an optional fine relief,
    and optionally dirt (colour `dirt`) that lies thick below the car-frame height dirt_z[0] and is gone by dirt_z[1]"""
    m = bpy.data.materials.get(P_ + name)
    if m is not None:
        return m
    m = bpy.data.materials.new(P_ + name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = scale
    n1.inputs["Detail"].default_value = 6.0
    n1.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = scale * 9.0
    n2.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.inputs["A"].default_value = (*[c * (1 - vary) for c in rgb], 1)
    mix.inputs["B"].default_value = (*[min(1.0, c * (1 + vary) + 0.004) for c in rgb], 1)
    nt.links.new(n1.outputs["Fac"], mix.inputs["Factor"])
    col = mix.outputs["Result"]
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = max(0.03, rough - rvary)
    rr.inputs["To Max"].default_value = min(1.0, rough + rvary)
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = 'ADD'
    add.use_clamp = True
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = 0.5
    nt.links.new(n2.outputs["Fac"], mul.inputs[0])
    mul2 = nt.nodes.new("ShaderNodeMath")
    mul2.operation = 'MULTIPLY'
    mul2.inputs[1].default_value = 0.6
    nt.links.new(n1.outputs["Fac"], mul2.inputs[0])
    nt.links.new(mul.outputs[0], add.inputs[0])
    nt.links.new(mul2.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], rr.inputs["Value"])
    rough_out = rr.outputs["Result"]
    if dirt is not None:
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs[0])
        zr = nt.nodes.new("ShaderNodeMapRange")
        zr.inputs["From Min"].default_value = dirt_z[0]
        zr.inputs["From Max"].default_value = dirt_z[1]
        zr.inputs["To Min"].default_value = 1.0
        zr.inputs["To Max"].default_value = 0.0
        nt.links.new(sep.outputs["Z"], zr.inputs["Value"])
        n3 = nt.nodes.new("ShaderNodeTexNoise")
        n3.inputs["Scale"].default_value = 5.5
        n3.inputs["Detail"].default_value = 8.0
        n3.inputs["Roughness"].default_value = 0.7
        nt.links.new(tc.outputs["Object"], n3.inputs["Vector"])
        cr = nt.nodes.new("ShaderNodeMapRange")
        cr.inputs["From Min"].default_value = 0.38
        cr.inputs["From Max"].default_value = 0.72
        nt.links.new(n3.outputs["Fac"], cr.inputs["Value"])
        dm = nt.nodes.new("ShaderNodeMath")
        dm.operation = 'MULTIPLY'
        dm.use_clamp = True
        nt.links.new(zr.outputs["Result"], dm.inputs[0])
        nt.links.new(cr.outputs["Result"], dm.inputs[1])
        dmix = nt.nodes.new("ShaderNodeMix")
        dmix.data_type = 'RGBA'
        dmix.inputs["B"].default_value = (*dirt, 1)
        nt.links.new(col, dmix.inputs["A"])
        nt.links.new(dm.outputs[0], dmix.inputs["Factor"])
        col = dmix.outputs["Result"]
        rmix = nt.nodes.new("ShaderNodeMix")
        rmix.data_type = 'FLOAT'
        rmix.inputs["B"].default_value = 0.35 if base.wet() else 0.92
        nt.links.new(rough_out, rmix.inputs["A"])
        nt.links.new(dm.outputs[0], rmix.inputs["Factor"])
        rough_out = rmix.outputs["Result"]
    if dust_up:                                             # dust lies on what faces up, in drifts, not as a coat
        sepn = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Normal"], sepn.inputs[0])
        upm = nt.nodes.new("ShaderNodeMapRange")
        upm.inputs["From Min"].default_value = 0.45
        upm.inputs["From Max"].default_value = 0.95
        nt.links.new(sepn.outputs["Z"], upm.inputs["Value"])
        n4 = nt.nodes.new("ShaderNodeTexNoise")
        n4.inputs["Scale"].default_value = 11.0
        n4.inputs["Detail"].default_value = 9.0
        n4.inputs["Roughness"].default_value = 0.72
        nt.links.new(tc.outputs["Object"], n4.inputs["Vector"])
        dr = nt.nodes.new("ShaderNodeMapRange")
        dr.inputs["From Min"].default_value = 0.34
        dr.inputs["From Max"].default_value = 0.70
        dr.inputs["To Min"].default_value = 0.10
        dr.inputs["To Max"].default_value = dust_up
        nt.links.new(n4.outputs["Fac"], dr.inputs["Value"])
        um = nt.nodes.new("ShaderNodeMath")
        um.operation = 'MULTIPLY'
        um.use_clamp = True
        nt.links.new(upm.outputs["Result"], um.inputs[0])
        nt.links.new(dr.outputs["Result"], um.inputs[1])
        umix = nt.nodes.new("ShaderNodeMix")
        umix.data_type = 'RGBA'
        umix.inputs["B"].default_value = (0.125, 0.115, 0.098, 1) if not base.wet() else (0.105, 0.098, 0.086, 1)
        nt.links.new(col, umix.inputs["A"])
        nt.links.new(um.outputs[0], umix.inputs["Factor"])
        col = umix.outputs["Result"]
        urm = nt.nodes.new("ShaderNodeMix")
        urm.data_type = 'FLOAT'
        urm.inputs["B"].default_value = 0.92
        nt.links.new(rough_out, urm.inputs["A"])
        nt.links.new(um.outputs[0], urm.inputs["Factor"])
        rough_out = urm.outputs["Result"]
    nt.links.new(col, b.inputs["Base Color"])
    nt.links.new(rough_out, b.inputs["Roughness"])
    b.inputs["Metallic"].default_value = metallic
    if spec is not None:
        b.inputs["Specular IOR Level"].default_value = spec
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.25
    if bump:
        nb = nt.nodes.new("ShaderNodeTexNoise")
        nb.inputs["Scale"].default_value = bump_scale
        nb.inputs["Detail"].default_value = 3.0
        nt.links.new(tc.outputs["Object"], nb.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.002
        nt.links.new(nb.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*rgb, 1)
    return m


def M(key):
    """the package's materials by a short name (made once)"""
    wetf = base.wet()
    mud = (0.060, 0.045, 0.030) if wetf else (0.19, 0.155, 0.11)
    table = {
        "white": lambda: _mat("paint_white", BODY_WHITE, 0.42, vary=0.16, scale=9.0, bump=0.06, bump_scale=260.0, dirt=mud, dirt_z=(0.20, 0.62)),
        "white_clean": lambda: _mat("paint_white_upper", (0.36, 0.37, 0.37), 0.45, vary=0.14, scale=11.0, bump=0.05, bump_scale=260.0),
        "dark": lambda: _mat("paint_antiglare", UPPER_DARK, 0.45, vary=0.25, scale=7.0, rvary=0.14, bump=0.05, bump_scale=300.0, dust_up=0.75),
        "roof": lambda: _mat("paint_roof", (0.074, 0.075, 0.078), 0.40, vary=0.30, scale=5.0, rvary=0.15, bump=0.06, bump_scale=220.0),
        "cage": lambda: _mat("cage_satin", CAGE_BLACK, 0.36, vary=0.25, scale=20.0, rvary=0.14, bump=0.03, bump_scale=400.0),
        "primer": lambda: _mat("primer_grey", (0.17, 0.165, 0.155), 0.72, vary=0.3, scale=70.0),
        "primer_dim": lambda: _mat("primer_dim", (0.095, 0.090, 0.084), 0.76, vary=0.3, scale=70.0),
        "chip": lambda: _mat("primer_chip", (0.074, 0.071, 0.066), 0.78, vary=0.3, scale=90.0),
        "card_rub": lambda: _mat("card_rubbed", (0.066, 0.064, 0.060), 0.88, vary=0.3, scale=120.0, rvary=0.08),
        "card_scratch": lambda: _mat("card_scratched", (0.105, 0.100, 0.090), 0.80, vary=0.35, scale=200.0, rvary=0.1),
        "primer_red": lambda: _mat("primer_red", (0.17, 0.10, 0.075), 0.78, vary=0.3, scale=60.0),
        "mud_pale": lambda: _mat("mud_dried", (0.13, 0.105, 0.075) if wetf else (0.24, 0.20, 0.15), 0.9, vary=0.3, scale=50.0, bump=0.6, bump_scale=200.0),
        "bare": lambda: _mat("bare_steel", (0.33, 0.32, 0.30), 0.38, metallic=1.0, vary=0.3, scale=90.0),
        "touchup": lambda: _mat("touchup_white", (0.52, 0.51, 0.46), 0.25, vary=0.08, scale=40.0, bump=0.2, bump_scale=900.0),
        "mud": lambda: _mat("mud", mud, 0.30 if wetf else 0.95, vary=0.35, scale=45.0, rvary=0.2, bump=0.6, bump_scale=160.0),
        "dust": lambda: _mat("dust", (0.16, 0.14, 0.11), 0.95, vary=0.3, scale=30.0, bump=0.3, bump_scale=500.0),
        "rubber": lambda: _mat("rubber", (0.018, 0.018, 0.019), 0.72, vary=0.3, scale=25.0),
        "alu": lambda: _mat("alu", (0.55, 0.56, 0.57), 0.42, metallic=1.0, vary=0.18, scale=35.0, bump=0.04, bump_scale=600.0),
        "alu_dull": lambda: _mat("alu_dull", (0.20, 0.20, 0.21), 0.52, metallic=0.85, vary=0.3, scale=30.0, rvary=0.15, bump=0.05, bump_scale=500.0,
                                 dirt=mud, dirt_z=(0.22, 0.42)),
        "alu_dark": lambda: _mat("alu_black", (0.035, 0.035, 0.038), 0.45, metallic=0.6, vary=0.3, scale=30.0),
        "zinc": lambda: _mat("zinc", (0.50, 0.49, 0.45), 0.35, metallic=1.0, vary=0.2, scale=80.0),
        "plastic": lambda: _mat("plastic_black", (0.022, 0.022, 0.024), 0.48, vary=0.3, scale=18.0, bump=0.08, bump_scale=700.0, dust_up=0.5),
        "composite": lambda: _mat("door_composite", (0.030, 0.029, 0.027), 0.44, vary=0.35, scale=16.0, bump=0.10, bump_scale=420.0,
                                  dirt=tuple(c * 0.8 for c in mud), dirt_z=(0.34, 0.80)),
        "bonnet": lambda: _mat("bonnet_matt", (0.030, 0.031, 0.034), 0.50 if wetf else 0.62, vary=0.25, scale=6.0, rvary=0.16,
                               bump=0.25 if wetf else 0.03, bump_scale=330.0),
        "seat_shell": lambda: _mat("seat_shell", (0.028, 0.028, 0.030), 0.33, vary=0.3, scale=30.0, bump=0.08, bump_scale=500.0, dust_up=0.6),
        "seat_gel": lambda: _mat("seat_gelcoat", (0.024, 0.024, 0.026), 0.30, vary=0.35, scale=11.0, rvary=0.17, bump=0.05, bump_scale=600.0, dust_up=0.7),
        "seat_cover": lambda: _mat("seat_cover_cloth", (0.030, 0.030, 0.033), 0.92, vary=0.3, scale=35.0, rvary=0.06, bump=0.7, bump_scale=2600.0, dust_up=0.6),
        "thread": lambda: _mat("thread_grey", (0.085, 0.085, 0.09), 0.85, vary=0.2, scale=300.0),
        "gel_rub": lambda: _mat("gelcoat_rubbed", (0.052, 0.052, 0.054), 0.80, vary=0.3, scale=140.0, rvary=0.1),
        "tape_dark": lambda: _mat("tape_cloth_dark", (0.070, 0.070, 0.072), 0.58, vary=0.25, scale=60.0, rvary=0.12, bump=0.3, bump_scale=1800.0),

        "foam_a": lambda: _mat("pad_foam_skin_a", (0.046, 0.046, 0.050), 0.38, vary=0.32, scale=22.0, rvary=0.14, bump=0.30, bump_scale=1100.0, dust_up=0.4),
        "foam_b": lambda: _mat("pad_foam_skin_b", (0.052, 0.051, 0.048), 0.44, vary=0.30, scale=17.0, rvary=0.14, bump=0.35, bump_scale=900.0, dust_up=0.5),
        "foam_core": lambda: _mat("pad_foam_core", (0.095, 0.090, 0.082), 0.96, vary=0.3, scale=160.0, rvary=0.03, bump=0.5, bump_scale=1500.0),
        "tape_blue": lambda: _mat("tape_blue_faded", (0.040, 0.052, 0.076), 0.55, vary=0.28, scale=45.0, rvary=0.15, bump=0.25, bump_scale=1500.0),
        "weld": lambda: _mat("weld_bead_painted", (0.080, 0.080, 0.084), 0.20, metallic=0.45, vary=0.3, scale=200.0, rvary=0.08),
        "seat_cloth": lambda: _mat("seat_cloth", (0.020, 0.020, 0.022), 0.9, vary=0.3, scale=40.0, bump=0.5, bump_scale=1500.0),
        "seat_foam": lambda: _mat("seat_foam", (0.30, 0.28, 0.25), 0.95, vary=0.25, scale=200.0, bump=0.8, bump_scale=700.0),
        "web_blue": lambda: _mat("webbing_blue", (0.045, 0.10, 0.26), 0.7, vary=0.2, scale=60.0, bump=0.5, bump_scale=2500.0),
        "web_black": lambda: _mat("webbing_black", (0.020, 0.020, 0.022), 0.72, vary=0.25, scale=60.0, bump=0.5, bump_scale=2500.0),
        "web_grey": lambda: _mat("webbing_grey", (0.11, 0.115, 0.12), 0.75, vary=0.25, scale=60.0, bump=0.5, bump_scale=2500.0),
        "web_red": lambda: _mat("webbing_red", (0.30, 0.025, 0.02), 0.7, vary=0.2, scale=60.0, bump=0.5, bump_scale=2500.0),
        "rag": lambda: _mat("rag", (0.34, 0.20, 0.12), 0.95, vary=0.35, scale=22.0, bump=0.7, bump_scale=900.0),
        "red": lambda: _mat("extinguisher_red", (0.42, 0.045, 0.025), 0.33, vary=0.2, scale=25.0, coat=0.2),
        "tape_grey": lambda: _mat("tape_cloth", (0.13, 0.13, 0.13), 0.6, vary=0.2, scale=50.0, bump=0.3, bump_scale=1800.0),
        "tape_yellow": lambda: _mat("tape_yellow", (0.40, 0.31, 0.045), 0.55, vary=0.28, scale=50.0, rvary=0.15, bump=0.2, bump_scale=1500.0),
        "sticker_old": lambda: _mat("sticker_old", (0.42, 0.40, 0.33), 0.55, vary=0.3, scale=80.0),
        "glue": lambda: _mat("glue_residue", (0.27, 0.25, 0.20), 0.8, vary=0.4, scale=150.0),
        "camera": lambda: _mat("camera_body", (0.025, 0.025, 0.028), 0.5, vary=0.2, scale=40.0, bump=0.1, bump_scale=900.0),
    }
    return table[key]()


def _pane_mat():
    """the side panes: scratched polycarbonate, one sheet (thin); under rain small beads on its outer face"""
    name = P_ + "polycarbonate"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
    glossy.inputs["Roughness"].default_value = 0.06
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.inputs["Color"].default_value = (0.80, 0.82, 0.80, 1)
    haze = nt.nodes.new("ShaderNodeBsdfTranslucent")
    haze.inputs["Color"].default_value = (0.55, 0.56, 0.55, 1)
    fres = nt.nodes.new("ShaderNodeFresnel")
    fres.inputs["IOR"].default_value = 1.58
    geo = nt.nodes.new("ShaderNodeNewGeometry")             # a single sheet is seen from either side: seen from its back
    ior = nt.nodes.new("ShaderNodeMath")                    # the Fresnel node would take it for the inside of a solid
    ior.operation = 'MULTIPLY_ADD'                          # (total reflection beyond 39 degrees): give it the inverse there
    ior.inputs[1].default_value = 1.0 / 1.58 - 1.58
    ior.inputs[2].default_value = 1.58
    nt.links.new(geo.outputs["Backfacing"], ior.inputs[0])
    nt.links.new(ior.outputs[0], fres.inputs["IOR"])
    n1 = nt.nodes.new("ShaderNodeTexNoise")                 # dirt film, thicker in blotches and along the lower edge
    n1.inputs["Scale"].default_value = 7.0
    n1.inputs["Detail"].default_value = 7.0
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    low = nt.nodes.new("ShaderNodeMapRange")
    low.inputs["From Min"].default_value = BELT_Z
    low.inputs["From Max"].default_value = BELT_Z + 0.16
    low.inputs["To Min"].default_value = 0.16
    low.inputs["To Max"].default_value = 0.02
    nt.links.new(sep.outputs["Z"], low.inputs["Value"])
    hz = nt.nodes.new("ShaderNodeMath")
    hz.operation = 'MULTIPLY_ADD'
    hz.inputs[1].default_value = 0.07
    nt.links.new(n1.outputs["Fac"], hz.inputs[0])
    nt.links.new(low.outputs["Result"], hz.inputs[2])
    # fine scratches: a stretched noise tilts the mirror a little
    sc = nt.nodes.new("ShaderNodeTexNoise")
    sc.inputs["Scale"].default_value = 60.0
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.0, 30.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], sc.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.04
    bp.inputs["Distance"].default_value = 0.001
    nt.links.new(sc.outputs["Fac"], bp.inputs["Height"])
    nrm = bp.outputs["Normal"]
    if base.wet():                                          # beads on the outer face: small lenses seen as dark-rimmed dots
        vo = nt.nodes.new("ShaderNodeTexVoronoi")
        vo.inputs["Scale"].default_value = 170.0
        vo.inputs["Randomness"].default_value = 1.0
        mpv = nt.nodes.new("ShaderNodeMapping")                 # beads drawn out a little along the car by the air
        mpv.inputs["Scale"].default_value = (0.62, 1.0, 1.0)
        nt.links.new(tc.outputs["Object"], mpv.inputs["Vector"])
        nt.links.new(mpv.outputs["Vector"], vo.inputs["Vector"])
        sepc = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vo.outputs["Color"], sepc.inputs[0])
        rad = nt.nodes.new("ShaderNodeMath")                    # every bead its own size; two in three cells have none
        rad.operation = 'MULTIPLY_ADD'
        rad.inputs[1].default_value = 0.62
        rad.inputs[2].default_value = -0.34
        nt.links.new(sepc.outputs[0], rad.inputs[0])
        radc = nt.nodes.new("ShaderNodeMath")
        radc.operation = 'MAXIMUM'
        radc.inputs[1].default_value = 0.0001
        nt.links.new(rad.outputs[0], radc.inputs[0])
        dr = nt.nodes.new("ShaderNodeMapRange")
        dr.inputs["From Min"].default_value = 0.0
        dr.inputs["To Min"].default_value = 1.0
        dr.inputs["To Max"].default_value = 0.0
        nt.links.new(radc.outputs[0], dr.inputs["From Max"])
        nt.links.new(vo.outputs["Distance"], dr.inputs["Value"])
        bp2 = nt.nodes.new("ShaderNodeBump")
        bp2.inputs["Strength"].default_value = 0.9
        bp2.inputs["Distance"].default_value = 0.004
        nt.links.new(dr.outputs["Result"], bp2.inputs["Height"])
        nt.links.new(nrm, bp2.inputs["Normal"])
        nrm = bp2.outputs["Normal"]
        refr = nt.nodes.new("ShaderNodeBsdfRefraction")     # inside a bead the view is bent
        refr.inputs["IOR"].default_value = 1.2
        refr.inputs["Roughness"].default_value = 0.0
        nt.links.new(nrm, refr.inputs["Normal"])
        dmix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(dr.outputs["Result"], dmix.inputs["Fac"])
        nt.links.new(transp.outputs[0], dmix.inputs[1])
        nt.links.new(refr.outputs[0], dmix.inputs[2])
        through = dmix.outputs[0]
    else:
        through = transp.outputs[0]
    nt.links.new(nrm, glossy.inputs["Normal"])
    nt.links.new(nrm, fres.inputs["Normal"])
    m1 = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(hz.outputs[0], m1.inputs["Fac"])
    nt.links.new(through, m1.inputs[1])
    nt.links.new(haze.outputs[0], m1.inputs[2])
    m2 = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fres.outputs[0], m2.inputs["Fac"])
    nt.links.new(m1.outputs[0], m2.inputs[1])
    nt.links.new(glossy.outputs[0], m2.inputs[2])
    nt.links.new(m2.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (0.6, 0.65, 0.65, 0.3)
    return m


# =================================================================================================================
# the body
# =================================================================================================================
def _floor_z(x, y):
    zf = FZ + max(0.0, x - TOE_X) * 1.6                                   # the toe board
    zt = W.TUNNEL_TOP_Z + max(0.0, x - 0.45) * 0.30                         # the tunnel rises to the bell housing
    if x < -1.05:
        zt = max(FZ, W.TUNNEL_TOP_Z - (-1.05 - x) * 1.2)
    hw = W.TUNNEL_HALF_W + max(0.0, x - 0.55) * 0.12
    a = abs(y)
    if a <= hw - 0.018:
        z = zt
    elif a >= hw + 0.035:
        z = zf
    else:
        t = (a - (hw - 0.018)) / 0.053
        z = zt + (zf - zt) * (t * t * (3 - 2 * t))
    z = max(z, zf)
    if z - zf < 0.004 and -1.25 < x < 0.72:                                 # pressed swages in the floor pan
        for y0 in (0.27, 0.42, 0.57):
            z += 0.006 * math.exp(-((a - y0) / 0.011) ** 2)
    return z


def build_floor():
    xs = list(np.arange(REAR_X, 0.30, 0.06)) + list(np.arange(0.30, FIRE_X + 1e-6, 0.02))
    ys = list(np.arange(-HALF, HALF + 1e-6, 0.01))
    _grid("floor_pan", lambda x, y: (x, y, _floor_z(x, y)), xs, ys, M("white"))
    for s, k in ((1, "L"), (-1, "R")):
        y0, y1 = sorted((s * HALF, s * BODY_HALF))
        _box("sill_" + k, (REAR_X, y0, FZ - 0.03), (0.90, y1, SILL_Z), M("white"), bevel=0.006)
        _box("hinge_post_" + k, (0.832, y0, FZ - 0.02), (FIRE_X + 0.02, y1 + 0.0, min(GB[1] + 0.01, _sight_z(FIRE_X + 0.02) - 0.035)), M("white"), bevel=0.004)
    _box("firewall", (FIRE_X, -BODY_HALF, 0.44), (FIRE_X + 0.02, BODY_HALF, min(GB[1] - 0.005, _sight_z(FIRE_X + 0.02) - 0.035)), M("white"), bevel=0)
    # seam sealer and spot-welded flanges where tunnel meets floor: two thin beads each side
    for s, k in ((1, "L"), (-1, "R")):
        pts = [(x, s * (W.TUNNEL_HALF_W + 0.036 + 0.004 * math.sin(x * 23.0)), FZ + 0.003) for x in np.arange(-1.0, 0.56, 0.06)]
        _tube("tunnel_sealer_" + k, pts, 0.0045, M("dust"), n=6)


def build_roof():
    xs = list(np.arange(REAR_X, 0.225, 0.02))
    ys = list(np.arange(-0.66, 0.6601, 0.02))

    def z(x, y):
        zz = RZ + 0.028 * (1 - (y / 0.66) ** 2)
        for x0 in (-1.22, -0.82, -0.44, -0.10):                              # roof bows pressed into the skin
            zz -= 0.007 * math.exp(-((x - x0) / 0.022) ** 2) * (1 if abs(y) < 0.56 else 0)
        return zz
    _grid("roof_skin", lambda x, y: (x, y, z(x, y)), xs, ys, M("roof"), flip=True)
    for s, k in ((1, "L"), (-1, "R")):                                       # cant rails over the doors
        y0, y1 = sorted((s * 0.615, s * (BODY_HALF + 0.005)))
        _box("cant_rail_" + k, (REAR_X, y0, RAIL_Z), (0.30, y1, RZ + 0.03), M("dark"), bevel=0.008)


def _pillar_frame(s, t):
    """the glass's side edge at share t of its height, with the outward and the glass-normal directions"""
    g = Vector((GB[0] + (GT[0] - GB[0]) * t, s * (WB + (WT - WB) * t), GB[1] + (GT[1] - GB[1]) * t))
    ax = Vector((GT[0] - GB[0], s * (WT - WB), GT[1] - GB[1])).normalized()
    n = Vector(W.GLASS_NORMAL).normalized()
    o = Vector((0, s, 0))
    o = (o - ax * o.dot(ax)).normalized()
    n = (n - ax * n.dot(ax)).normalized()
    return g, o, n


def build_pillars():
    prof = ((0.012, 0.012), (0.088, 0.014), (0.110, -0.030), (0.108, -0.078), (0.060, -0.092), (0.022, -0.070), (0.010, -0.025))
    for s, k in ((1, "L"), (-1, "R")):
        secs = []
        for t in np.linspace(-0.06, 1.07, 14):
            g, o, n = _pillar_frame(s, float(t))
            w = 1.0 + 0.10 * (1 - t)                                         # a little stouter at its foot
            secs.append([tuple(g + o * (a * w) + n * b) for a, b in prof])
        if s < 0:
            secs = [list(reversed(sec)) for sec in secs]
        _loft("a_pillar_" + k, secs, M("dark"), bevel=0.004)
    # the header across the top of the glass
    up, n = Vector(W.GLASS_UP), Vector(W.GLASS_NORMAL)
    hp = ((0.012, 0.012), (0.075, 0.012), (0.090, -0.035), (0.050, -0.075), (0.012, -0.050))
    secs = []
    for y in np.linspace(-(WT + 0.09), WT + 0.09, 12):
        g = Vector((GT[0], y, GT[1] - 0.006 * (y / WT) ** 2))
        secs.append([tuple(g + up * a + n * b) for a, b in hp])
    _loft("header", secs, M("dark"), bevel=0.004)


def _pane_y(z):
    """|y| of the side pane at height z: it leans in with the screen pillar (tumblehome), 85 mm from belt to rail"""
    return BODY_HALF - 0.012 - 0.085 * min(1.0, max(0.0, (z - BELT_Z) / (RAIL_Z - BELT_Z)))


def _window_outline(front_gap=0.132):
    """the side pane in (x, z): front edge along the screen pillar"""
    def xp(z):
        return GB[0] + (GT[0] - GB[0]) * (z - GB[1]) / (GT[1] - GB[1]) - front_gap
    return [(B_PILLAR_X + 0.05, BELT_Z), (xp(BELT_Z), BELT_Z), (xp(RAIL_Z), RAIL_Z), (B_PILLAR_X + 0.05, RAIL_Z)]


def _ahead_of_glass(x, z, back=0.018):
    """True where a point lies in front of the windscreen's plane (less `back`): outside the cabin."""
    n = Vector(W.GLASS_NORMAL).normalized()
    return (x - GB[0]) * n.x + (z - GB[1]) * n.z > -back


def _glass_cut(o, back=0.018):

    import bmesh
    n = Vector(W.GLASS_NORMAL).normalized()
    p = Vector((GB[0], 0.0, GB[1])) - n * back
    bm = bmesh.new()
    bm.from_mesh(o.data)
    res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6, plane_co=p, plane_no=n, clear_outer=True, clear_inner=False)
    edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if edges:
        bmesh.ops.edgeloop_fill(bm, edges=edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return o


def build_doors():
    comp, white, rub = M("composite"), M("white_clean"), M("rubber")
    cut = []
    for s, k in ((1, "L"), (-1, "R")):
        yi, yo = s * HALF, s * BODY_HALF
        ya, yb = sorted((yi, yi + s * 0.006))
        # the bare composite door card, with two shallow pressed recesses
        card = _box("door_card_" + k, (B_PILLAR_X + 0.035, ya, SILL_Z + 0.03), (0.835, yb, BELT_Z - 0.045), comp, bevel=0.0015)
        cut.append(card)
        # the door's painted inner frame round it, the top ledge, the B-pillar
        ya, yb = sorted((yi + s * 0.006, yo))
        cut.append(_box("door_frame_" + k, (B_PILLAR_X + 0.002, ya, SILL_Z - 0.006), (0.842, yb, BELT_Z - 0.008), white, bevel=0.004))
        ya, yb = sorted((yi - s * 0.012, yo))
        cut.append(_box("door_top_" + k, (B_PILLAR_X + 0.012, ya, BELT_Z - 0.047), (0.848, yb, BELT_Z), M("dark"), bevel=0.006))
        ya, yb = sorted((yi - s * 0.004, yo))
        _box("b_pillar_" + k, (B_PILLAR_X - 0.09, ya, FZ), (B_PILLAR_X + 0.01, yb, RZ + 0.02), white, bevel=0.006)
        _box("quarter_" + k, (REAR_X, ya + (0.02 if s > 0 else 0), FZ), (B_PILLAR_X - 0.09, yb, RZ + 0.02), white, bevel=0)
        # the side pane and its rubber: the pane leans in with the pillar
        out = _window_outline()
        pane = _obj("side_pane_" + k, [(x, s * _pane_y(z), z) for x, z in out], [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)], _pane_mat())
        pane["c2v_clear"] = 1
        loop = out + [out[0]]
        for i in range(4):
            a, b = loop[i], loop[i + 1]
            _tube("pane_rubber_%s%d" % (k, i), [(a[0], s * (_pane_y(a[1]) - 0.004), a[1]), (b[0], s * (_pane_y(b[1]) - 0.004), b[1])], 0.007, rub, n=8)
        # the upper B-pillar comes in with the pane
        ya, yb = sorted((s * (_pane_y(RAIL_Z) - 0.02), yo))
        _box("b_pillar_upper_" + k, (B_PILLAR_X - 0.09, ya, BELT_Z), (B_PILLAR_X + 0.055, yb, RZ + 0.02), white, bevel=0.006)
        # the sliding vent: a smaller pane on two riveted rails, with a finger knob
        x0, x1, z0, z1 = -0.24, 0.06, BELT_Z + 0.045, BELT_Z + 0.175
        tilt = Matrix.Rotation(-s * math.atan2(0.085, RAIL_Z - BELT_Z), 3, 'X')
        yv = s * (_pane_y((z0 + z1) / 2) - 0.006)
        _obj("vent_pane_" + k, [(x0 + 0.09, s * (_pane_y(z0) - 0.006), z0), (x1 + 0.09, s * (_pane_y(z0) - 0.006), z0),
                                (x1 + 0.09, s * (_pane_y(z1) - 0.006), z1), (x0 + 0.09, s * (_pane_y(z1) - 0.006), z1)],
             [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)], _pane_mat())
        for nm, zz in (("lo", z0 - 0.008), ("hi", z1 + 0.008)):
            yr = s * (_pane_y(zz) - 0.006)
            ya, yb = sorted((yr - s * 0.007, yr + s * 0.004))
            rail = _box("vent_rail_%s_%s" % (nm, k), (x0 - 0.03, ya, zz - 0.007), (x1 + 0.13, yb, zz + 0.007), M("alu_dark"), bevel=0.001, rot=tilt)
            rpts = [(x, yr - s * 0.0075, zz) for x in np.arange(x0 - 0.015, x1 + 0.125, 0.062)]
            _rivets("vent_rivets_%s_%s" % (nm, k), rpts, (0, -s, 0.24), 0.0032)
            _REPORT["bolts"] = _REPORT.get("bolts", 0) + len(rpts)
        ya, yb = sorted((yv - s * 0.020, yv - s * 0.002))
        _box("vent_knob_" + k, (x0 + 0.105, ya, (z0 + z1) / 2 - 0.012), (x0 + 0.121, yb, (z0 + z1) / 2 + 0.012), M("plastic"), bevel=0.003, rot=tilt)
        # rivets round the card
        pts = []
        cx0, cx1, cz0, cz1 = B_PILLAR_X + 0.055, 0.815, SILL_Z + 0.05, BELT_Z - 0.065
        rnd = random.Random(SEED + (3 if s > 0 else 7))
        for x in np.arange(cx0, cx1 + 0.01, 0.118):
            for zz in (cz0, cz1):
                if rnd.random() > 0.06:
                    pts.append((x + rnd.uniform(-0.004, 0.004), yi - s * 0.0005, zz + rnd.uniform(-0.003, 0.003)))
        for zz in np.arange(cz0 + 0.11, cz1 - 0.05, 0.115):
            for x in (cx0, cx1):
                pts.append((x + rnd.uniform(-0.003, 0.003), yi - s * 0.0005, zz + rnd.uniform(-0.004, 0.004)))
        pts = [q for q in pts if not _ahead_of_glass(q[0], q[2], back=0.05)]
        _rivets("door_rivets_" + k, pts, (0, -s, 0), 0.0048, M("alu_dull"))    # dulled heads: bright ones read as white pin-points on the dark card
        _REPORT["bolts"] = _REPORT.get("bolts", 0) + len(pts)
        # the webbing pull strap: a slack loop between two bolted ends with penny washers
        a, b = Vector((0.30, yi - s * 0.003, 0.80)), Vector((0.05, yi - s * 0.003, 0.74))
        mid = (a + b) / 2 + Vector((0.0, -s * 0.045, -0.035))
        _ribbon("door_pull_" + k, _smooth_path([a, (a + mid) / 2 + Vector((0, -s * 0.012, 0.004)), mid, (b + mid) / 2 + Vector((0, -s * 0.014, -0.006)), b], 6),
                0.025, (0, 0, 1), M("web_black" if s > 0 else "web_grey"), twist=0.5)
        for j, p in enumerate((a, b)):
            _disc("door_pull_washer_%s%d" % (k, j), p + Vector((0, -s * 0.002, 0)), (0, -s, 0), 0.013, 0.0016, M("zinc"))
            _disc("door_pull_bolt_%s%d" % (k, j), p + Vector((0, -s * 0.0045, 0)), (0, -s, 0), 0.0055, 0.004, M("zinc"), n=6)
        _REPORT["bolts"] += 2
        # the release: a cable loop through a grommet
        c = Vector((0.52, yi - s * 0.004, 0.83))
        _tube("door_release_" + k, [c + Vector((0.04 * math.cos(a_), -s * (0.006 + 0.012 * math.sin(a_ / 2) ** 2), -0.05 * math.sin(a_))) for a_ in np.linspace(0.1, math.pi - 0.1, 12)],
              0.0022, M("zinc"), n=6)
    for o in cut:
        try:
            _glass_cut(o)
        except Exception as e:                                             # the uncut door is better than none
            _log("door %s not cut at the pane: %r" % (o.name, e))


def build_rear():
    white = M("white_clean")
    _box("rear_bulkhead", (REAR_X - 0.02, -BODY_HALF, FZ - 0.02), (REAR_X, BODY_HALF, 0.93), white, bevel=0)
    _box("rear_bulkhead_top", (REAR_X - 0.02, -BODY_HALF, 1.27), (REAR_X, BODY_HALF, RZ + 0.03), white, bevel=0)
    for s in (1, -1):
        y0, y1 = sorted((s * 0.52, s * BODY_HALF))
        _box("rear_bulkhead_side_%s" % ("L" if s > 0 else "R"), (REAR_X - 0.02, y0, 0.93), (REAR_X, y1, 1.27), white, bevel=0)
    pane = _obj("rear_pane", [(REAR_X - 0.01, -0.52, 0.93), (REAR_X - 0.01, 0.52, 0.93), (REAR_X - 0.01, 0.52, 1.27), (REAR_X - 0.01, -0.52, 1.27)],
                [(0, 1, 2, 3)], _pane_mat())
    pane["c2v_clear"] = 1
    _box("floor_under", (REAR_X, -BODY_HALF, FZ - 0.05), (FIRE_X, BODY_HALF, FZ - 0.03), white, bevel=0)     # closes the cabin from below


def build_bonnet():
    """what the lens sees over the dash through the glass: the matt anti-glare bonnet, its pins, vents and the wing tops"""
    x0, x1 = GB[0] + 0.045, 1.98

    def z(x, y):
        u = (x - x0) / (x1 - x0)
        zz = GB[1] - 0.035 - 0.150 * u ** 1.7 - 0.060 * (abs(y) / 0.9) ** 2.2
        zz += 0.012 * math.exp(-(y / 0.20) ** 2) * (1 - u) ** 0.5            # the power bulge

        zz = min(zz, _sight_z(x) - 0.025 - 0.060 * (abs(y) / 0.9) ** 2.2)
        return zz
    xs = list(np.linspace(x0, x1, 48))
    ys = list(np.linspace(-0.665, 0.665, 56))
    bon = _grid("bonnet", lambda x, y: (x, y, z(x, y)), xs, ys, M("bonnet"))
    for s, k in ((1, "L"), (-1, "R")):
        wys = list(np.linspace(s * 0.672, s * 0.90, 10))
        _grid("wing_top_" + k, lambda x, y: (x, y, z(x, y) - 0.002 - 0.35 * max(0.0, abs(y) - 0.80) ** 1.3), xs, wys, M("bonnet"), flip=s < 0)
        # two louvred vents, each a row of raised slats
        for i in range(6):
            xa = 1.12 + i * 0.045
            ya, yb = sorted((s * 0.22, s * 0.44))
            zc = z(xa, s * 0.33)
            _box("bonnet_louvre_%s%d" % (k, i), (xa, ya, zc - 0.002), (xa + 0.030, yb, zc + 0.006), M("bonnet"), bevel=0.002,
                 rot=Matrix.Rotation(-0.30, 3, 'Y'))
        # bonnet pins: scuff plate, pin, clip, lanyard
        for j, (px, py) in enumerate(((1.80, 0.47), (0.98, 0.56))):
            c = Vector((px, s * py, z(px, s * py)))
            _disc("bonnet_pin_plate_%s%d" % (k, j), c + Vector((0, 0, 0.001)), (0, 0, 1), 0.024, 0.0015, M("alu"), n=20)
            _tube("bonnet_pin_%s%d" % (k, j), [c, c + Vector((0, 0, 0.022))], 0.004, M("zinc"), n=8)
            _tube("bonnet_pin_clip_%s%d" % (k, j), [c + Vector((0.03 * math.cos(a), 0.012 * math.sin(a) * (1 + 0.5 * math.cos(a)), 0.012)) for a in np.linspace(0, 5.6, 14)],
                  0.0012, M("zinc"), n=5)
            _tube("bonnet_pin_lanyard_%s%d" % (k, j), _smooth_path([c + Vector((0.03, 0, 0.012)), c + Vector((0.05, s * 0.02, 0.004)), c + Vector((0.075, s * 0.045, 0.002)),
                                                                    c + Vector((0.07, s * 0.07, 0.002))], 4), 0.0009, M("zinc"), n=5)
    return bon


def _mirror_mat():
    name = P_ + "mirror_glass"
    m = bpy.data.materials.get(name)
    if m is None:
        m = _mat("mirror_glass", (0.19, 0.20, 0.21), 0.08, metallic=1.0, vary=0.25, scale=45.0, rvary=0.05,
                 bump=0.0)
    return m


def build_mirrors():
    """the door mirrors, seen through the front corner of each side pane: a plain black housing on a short foot at
    the door's front corner, its glass turned to the driver (it shows the road running away behind the car)"""
    made = []
    for s, k in ((1, "L"), (-1, "R")):
        c = Vector((0.60, s * 0.895, BELT_Z + 0.075))
        look = Vector((-1.0, -s * (0.34 if s > 0 else 0.62), 0.03)).normalized()      # towards the driver's eyes
        side = Vector((0, 0, 1)).cross(look).normalized()
        up = look.cross(side).normalized()
        w, h, d = 0.085, 0.052, 0.060
        secs = []
        for i, (f, sc) in enumerate(((0.0, 1.0), (0.35, 0.98), (0.7, 0.86), (1.0, 0.55))):   # from the glass forward, rounding off
            ring = []
            for j in range(36):
                a = 2 * math.pi * j / 36
                ca, sa = math.cos(a), math.sin(a)
                rx = w * sc * (abs(ca) ** 0.75) * (1 if ca >= 0 else -1)
                ry = h * sc * (abs(sa) ** 0.75) * (1 if sa >= 0 else -1)
                ring.append(tuple(c - look * (f * d) + side * rx + up * ry))
            secs.append(ring)
        made.append(_loft("mirror_housing_" + k, secs, M("plastic"), smooth=True))
        g = c + look * 0.0015
        made.append(_obj("mirror_glass_" + k, [tuple(g + side * (w * 0.86 * (abs(math.cos(a)) ** 0.75) * (1 if math.cos(a) >= 0 else -1))
                                                      + up * (h * 0.84 * (abs(math.sin(a)) ** 0.75) * (1 if math.sin(a) >= 0 else -1)))
                                                for a in np.linspace(0, 2 * math.pi, 36, endpoint=False)],
                         [tuple(range(36))], _mirror_mat()))
        foot = [c - look * 0.03 - up * (h * 0.8), Vector((0.585, s * (BODY_HALF + 0.035), BELT_Z + 0.012)), Vector((0.58, s * (BODY_HALF - 0.01), BELT_Z + 0.004))]
        made.append(_tube("mirror_foot_" + k, _smooth_path(foot, 4), 0.012, M("plastic"), n=10))
    return made


# ---- small made things -------------------------------------------------------------------------------------------
def _disc(name, c, normal, r, h, mat, n=16):
    nrm = Vector(normal).normalized()
    t = Vector((1, 0, 0)) if abs(nrm.x) < 0.9 else Vector((0, 1, 0))
    t = (t - nrm * t.dot(nrm)).normalized()
    b = nrm.cross(t)
    c = Vector(c)
    ring = [c + (t * math.cos(2 * math.pi * i / n) + b * math.sin(2 * math.pi * i / n)) * r for i in range(n)]
    return _loft(name, [[tuple(p) for p in ring], [tuple(p + nrm * h) for p in ring]], mat, bevel=min(0.0008, h * 0.4))


def _rivets(name, pts, normal, r, mat=None):
    """heads of pop rivets as one mesh: a low dome with its mandrel hole"""
    nrm = Vector(normal).normalized()
    t = Vector((1, 0, 0)) if abs(nrm.x) < 0.9 else Vector((0, 0, 1))
    t = (t - nrm * t.dot(nrm)).normalized()
    b = nrm.cross(t)
    V, F = [], []
    n = 10
    for p in pts:
        c = Vector(p)
        o = len(V)
        for rr, hh in ((1.0, 0.0), (0.82, 0.38), (0.34, 0.55), (0.30, 0.30)):
            for i in range(n):
                a = 2 * math.pi * i / n
                V.append(tuple(c + (t * math.cos(a) + b * math.sin(a)) * r * rr + nrm * r * hh))
        for ri in range(3):
            for i in range(n):
                a_, b_ = o + ri * n + i, o + ri * n + (i + 1) % n
                F.append((a_, b_, b_ + n, a_ + n))
        F.append(tuple(o + 3 * n + i for i in range(n)))
    return _obj(name, V, F, mat or M("alu"), smooth=True)


def _ribbon(name, pts, width, side, mat, thick=0.0016, twist=0.0):
    """webbing: a flat band through points; `side` is the direction its width lies along (roughly)"""
    pts = [Vector(p) for p in pts]
    sd = Vector(side).normalized()
    secs = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        w = (sd - t * sd.dot(t)).normalized()
        if twist:
            w = Matrix.Rotation(twist * math.sin(math.pi * i / (len(pts) - 1)), 3, t) @ w
        nn = t.cross(w).normalized()
        secs.append([tuple(p + w * (width / 2) + nn * (thick / 2)), tuple(p - w * (width / 2) + nn * (thick / 2)),
                     tuple(p - w * (width / 2) - nn * (thick / 2)), tuple(p + w * (width / 2) - nn * (thick / 2))])
    return _loft(name, secs, mat, smooth=False)


# =================================================================================================================
# the cage (kit: one welded frame, notched joints, beads, gussets, feet)
# =================================================================================================================
def _cage_nodes():
    N = {}
    for s, k in ((1, "L"), (-1, "R")):
        af, ak, at = _side(CAGE_FOOT_A, s), _side(CAGE_KNEE, s), _side(CAGE_TOP, s)
        hf, hc = (HX, s * HOOP_FOOT_Y, FZ), (HX, s * HOOP_TOP_Y, CAGE_TOP[2])
        N.update({"Af" + k: af, "Ak" + k: ak, "At" + k: at, "Hf" + k: hf, "Hc" + k: hc})
        N["Bs" + k] = (-1.50, s * 0.52, 0.50)                                # backstay foot on the rear tower
        N["Bm" + k] = _lerp(hc, N["Bs" + k], 0.55)


        rr = (HX, s * (HOOP_TOP_Y - 0.0330), CAGE_TOP[2] - 0.0358)            # the roof rail's end on the hoop's bend (N["Rr"] below)
        leg = _bent([af, ak, at, rr], 3.0 * D)                                # the A-leg and the roof rail as tube_frame bends them
        N["DaLo" + k], N["DaHi" + k] = _bent_at_z(leg, 0.33), _bent_at_z(leg, 0.74)   # door bars on the A-leg
        N["DhLo" + k], N["DhHi" + k] = _at_z(hf, hc, 0.31), _at_z(hf, hc, 0.78)   # and on the hoop's leg
        a, b, c, d = N["DaLo" + k], N["DhHi" + k], N["DaHi" + k], N["DhLo" + k]
        # where the two bars cross (in x, z)
        m1 = (b[2] - a[2]) / (b[0] - a[0])
        m2 = (d[2] - c[2]) / (d[0] - c[0])
        x = (c[2] - a[2] + m1 * a[0] - m2 * c[0]) / (m1 - m2)
        N["Dx" + k] = _lerp(a, b, (x - a[0]) / (b[0] - a[0]))
        N["Hb" + k] = _at_z(hf, hc, 0.86)                                    # harness bar
        N["Db" + k] = _bent_at_z(leg, 0.70)                                  # dash bar (behind the dash)
        # a bent tube cuts its corner: what lands on a bend lands on the arc, not on the corner point (the kit says by
        # how much a joint misses: 49 mm at the hoop's corners, 9 mm at the A-legs' top bends, with bends of 3 diameters)
        N["Rr" + k] = (HX, s * (HOOP_TOP_Y - 0.0330), CAGE_TOP[2] - 0.0358)   # the roof rail's end on the hoop's bend
        N["Ht" + k] = _bent_near(leg, at)
        N["Bm" + k] = _lerp(N["Rr" + k], N["Bs" + k], 0.55)
        N["Rg" + k] = _lerp(at, N["Rr" + k], 0.6835)                         # corner brace: roof rail (x = -0.37) ...
        N["Hg" + k] = _at_z(hf, hc, 1.13)                                    # ... to the hoop's leg
    N["Hm"] = (HX, 0.0, CAGE_TOP[2])
    N["HdR"] = _at_z(N["HfR"], N["HcR"], 0.31)
    t = (N["HcL"][2] - 0.86) / (N["HcL"][2] - N["HdR"][2])
    N["HbM"] = _lerp(N["HcL"], N["HdR"], t)
    return N


CAGE_MEMBERS = [
    ("HfL", "HcL", "HcR", "HfR"),                    # 1  main hoop
    ("AfL", "AkL", "AtL", "RrL"),                    # 2  A-leg and roof rail, left
    ("AfR", "AkR", "AtR", "RrR"),                    # 3  ... right
    ("HtL", "HtR"),                                  # 4  header bar
    ("HbL", "HbR"),                                  # 5  harness bar
    ("HcL", "HbM"), ("HbM", "HdR"),                  # 6, 7 the hoop's diagonal, in two halves on the harness bar
    ("Hm", "HtL"), ("Hm", "HtR"),                    # 8, 9 roof diagonals (a V): the camera's mount is clamped to the right one
    ("RrL", "BsL"), ("RrR", "BsR"),                  # 10, 11 backstays
    ("BmL", "BmR"),                                  # 12 cross tube between the backstays
    ("DaLoL", "DhHiL"), ("DaHiL", "DxL"), ("DxL", "DhLoL"),      # 13-15 door cross, left
    ("DaLoR", "DhHiR"), ("DaHiR", "DxR"), ("DxR", "DhLoR"),      # 16-18 door cross, right
    ("DbL", "DbR"),                                  # 19 dash bar
    ("BsL", "BsR"),                                  # 20 rear cross tube at the towers
    ("RgL", "HgL"), ("RgR", "HgR"),                  # 21, 22 corner braces between roof rail and hoop leg
]
CAGE_GUSSETS = [("AtL", "AtR", "HcL", 0.085), ("AtR", "AtL", "HcR", 0.085), ("AtL", "AkL", "AtR", 0.075), ("AtR", "AkR", "AtL", 0.075),
                ("RrL", "Hm", "AtL"), ("RrR", "Hm", "AtR"),
                ("DxL", "DaLoL", "DaHiL"), ("DxR", "DaLoR", "DaHiR"), ("HbL", "HfL", "HbR"), ("HbR", "HfR", "HbL")]
CAGE_FEET = ["AfL", "AfR", "HfL", "HfR", "BsL", "BsR"]


def build_cage():
    N = _cage_nodes()
    try:
        frame = parts.tube_frame(N, CAGE_MEMBERS, diameter=D, wall=0.0025, finish='paint', color=CAGE_BLACK, weld='tig',
                                 feet={k: {'size': (.085, .085), 'thick': .004, 'bolts': 'M8'} for k in CAGE_FEET},
                                 gussets=CAGE_GUSSETS, seed=SEED, name=P_ + "cage", collection=_col())
        _REPORT["cage"] = "kit"
        _REPORT["bolts"] = _REPORT.get("bolts", 0) + 4 * len(CAGE_FEET)
        _REPORT["gussets"] = len(CAGE_GUSSETS)
    except Exception:
        _log("cage: the kit's frame failed, plain tubes instead\n" + traceback.format_exc())
        frame = None
        for i, m in enumerate(CAGE_MEMBERS):
            _tube("cage_tube_%02d" % i, [N[k] for k in m], R, M("cage"), n=20)
        _REPORT["cage"] = "plain"
    if frame is not None:
        for sl in frame.material_slots:                                    # satin black with uneven gloss
            if sl.material is not None and "weld" not in sl.material.name.lower():
                pass
    return frame, N


# =================================================================================================================
# run
# =================================================================================================================
def _log(text):
    print("SHELL " + text)


def _part(name, fn, *a, **k):
    t = time.time()
    try:
        out = fn(*a, **k)
        _log("part %-14s %5.1f s" % (name, time.time() - t))
        return out
    except Exception:
        _log("PART FAILED: %s\n%s" % (name, traceback.format_exc()))
        _REPORT.setdefault("failed", []).append(name)
        return None


def build_age():
    """Years of use on what the lens sits closest to: the kit's ageing (fine scratches, rubbed edges, grime in the
    reach of a hand) on both windscreen pillars, the door tops, the header and the cage.  Stored in the materials."""
    from fitout import wear
    names = ("a_pillar_R", "a_pillar_L", "door_top_R", "door_top_L", "header")
    objs = [bpy.data.objects.get(P_ + n) for n in names]
    objs = [o for o in objs if o is not None]
    if objs:
        wear.age(objs, years=9.0, care='working', edge_mm=7.0, reach=.03, seed=3)
    cage = bpy.data.objects.get(P_ + "cage")
    if cage is not None:
        wear.age([cage], years=9.0, care='working', edge_mm=4.0, reach=.02, seed=5)
    aged = objs + ([cage] if cage is not None else [])
    if aged:
        wear.thrift(aged)                                   # every ray but the camera's gets the plain twin: the cost per sample stays near plain
    bad = wear.too_big()
    if bad:
        _log("AGE: materials too big for Cycles (would render black): %r" % (bad,))
    _REPORT["aged"] = len(aged)


def _adopt(car, before, before_data=()):
    """every new object into the collection SHELL, named SHELL_*, parented to RIG_car in the built (car-frame) coordinates.
    Meshes and materials made in this build get the prefix too; what was in the file before (another package's, or
    a kit's shared part that a neighbour made first) keeps its name."""
    col = _col()
    old = set(before_data)
    new = [o for o in bpy.data.objects if o.name not in before]
    for o in new:
        if col not in o.users_collection:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
        if not o.name.startswith(P_):
            o.name = P_ + o.name
        if o.data is not None and not o.data.name.startswith(P_) and ("me:" + o.data.name) not in old:
            o.data.name = P_ + o.data.name
        if o.parent is None:
            o.parent = car
            o.matrix_parent_inverse = Matrix.Identity(4)
    for o in new:
        for sl in getattr(o, "material_slots", []):
            m = sl.material
            if m is not None and not m.name.startswith(P_) and not m.name.startswith("WEAR") and ("ma:" + m.name) not in old:
                m.name = P_ + m.name
    return new


def build():
    _T0[0] = time.time()
    _REPORT.clear()
    car = bpy.data.objects["RIG_car"]
    before = {o.name for o in bpy.data.objects}
    before_data = {"me:" + m.name for m in bpy.data.meshes} | {"ma:" + m.name for m in bpy.data.materials}
    col = _col()
    parts.COLLECTION = col
    parts.NAMES = P_
    _part("floor", build_floor)
    _part("roof", build_roof)
    _part("pillars", build_pillars)
    _part("doors", build_doors)
    _part("rear", build_rear)
    _part("bonnet", build_bonnet)
    _part("mirrors", build_mirrors)
    got = _part("cage", build_cage)
    frame, N = got if got else (None, _cage_nodes())
    import region_shell_fit as fit
    fit.build_all(sys.modules[__name__], frame, N)
    _part("age", build_age)
    new = _adopt(car, before, before_data)
    parts.COLLECTION = None
    parts.NAMES = ''
    tris = 0
    for o in new:
        if o.type == 'MESH':
            tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
    _log("built: %d objects, %d triangles (before modifiers and instances), %.1f s, report %s"
         % (len(new), tris, time.time() - _T0[0], _REPORT))
    return new
