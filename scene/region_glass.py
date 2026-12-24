"""Construct the windscreen, wipers, splashes and animated water film."""
import glob
import hashlib
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

for _p in (os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "water"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"), os.path.dirname(os.path.abspath(__file__))):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import base
import world as W

ID = "GLASS"
OUT = os.path.dirname(os.path.abspath(base.__file__))

# ---- the pane ---------------------------------------------------------------------------------------------------
LEN = math.hypot(W.GLASS_TOP[0] - W.GLASS_BASE[0], W.GLASS_TOP[1] - W.GLASS_BASE[1])   # 0.703 m up the pane
WB, WT = W.GLASS_HALF_W                       # half width at the base, at the top
BOW = 0.006                                   # the sides lie this far behind the middle (a nearly flat screen)
FRIT_W = 0.028                                # the printed black border
CORNER_R = 0.055                              # the border's inner corners


FRIT_FOOT = 0.044
BAND_H = 0.0
SUNBAND = False                               # GLASS_sunband (the lettered vinyl strip) is not built
STICKER = False
BAND_WORDS = "TALVIK  RALLYSPORT"             # invented; seen mirrored from inside
# ---- the wiper (in RIG_wiper's frame: +Y along the arm, +Z out of the glass) -----------------------------------
BLADE_NEAR, BLADE_FAR = 0.170, 0.600          # the blade's two ends from the spindle (it must stay on this pane:
#                                               world.WIPER_ARM + WIPER_BLADE / 2 = 0.795 would leave it by 7 cm)
STREAK_AT, STREAK_GAP = 0.452, 0.007          # where the rubber is nicked: a streak the blade does not wipe
# ---- the water (kit/wet.py) -------------------------------------------------------------------------------------
WATER = "GLASS_water"
RAIN_MM_H, WATER_SEED, WARM_S = 5.0, 11, 25.0


SURFACE, FAN = "filmed", 0.3                  # a name of kit/wet.py SURFACES; None: CONTACT_DEG, SLIDE_MM and FILM below
CONTACT_DEG, SLIDE_MM, FILM = 65.0, 5.2, 1.0  # used when SURFACE is None (these are "filmed"'s own numbers)
MIN_MM = 1.0                                  # the smallest raindrop that gets a lens of its own (smaller ones are specks in the skin)
# A running drop sheds a small bead every 5 to 13 radii of its way. At 20 to 30 m/s these do not stay: the air and the
# next runner take them. With the kit's still-air life (4 to 12 s) ten thousand of them stood in dotted rows along
# every run's path and read as drawn lines of rain; now each lives BEAD_LIFE seconds (in still air; the air's speed
# shortens it further), so a runner has a short broken tail and nothing else.
BEAD_LIFE = (0.3, 1.0)


FAN_EVERY = 3


RUN_IOR = 1.0


DROP_ROUGH, DROP_TINT = 0.6, (0.25, 0.26, 0.26)
SPECK_ROUGH, SPECK_IOR, SPECK_TINT = 0.30, 1.06, (0.85, 0.87, 0.87)
BLADE_ROLL = 0.0026                           # how far the roll of water a blade pushes reaches ahead of the rubber at the end of a stroke, m
WASH = dict(at=(0.5, 0.42), size=1.7, strength=1.0, dirt=0.7, way=(0.12, 1.0))     # the ford's bow wave over the bonnet ...
WASH_2 = dict(at=(0.42, 0.5), size=1.4, strength=0.75, dirt=0.6, way=(-0.25, 1.0))  # ... and what the far bank throws back,
WASH_2_AFTER = 0.30                                                                   # this many seconds later
WATER_GAP = 4e-4                              # the pane travels 1.1 km from the origin: see wet.pane (gap)
# ---- counts and seeds -------------------------------------------------------------------------------------------
N_CHIPS, N_INSECTS, N_MUD, N_PRINTS, N_WAX, N_GHOSTS, N_ARM_CHIPS = 5, 6, 20, 3, 2, 2, 3
N_NEEDLES, N_GRAINS, N_LEAVES = 46, 90, 2
N_POOLS = 30
POOL_ROUGH, POOL_TINT = 0.30, (0.84, 0.86, 0.86)
POOL_IOR = 1.12
# before: 0.16, (0.34, 0.36, 0.36). Seen into (they are 12 to 30 pixels wide); a third of the light: their rims stood white over a dark wood at a half
POOL_CREEP = (0.0, 0.010, 0.026)              # metres up the pane over the take: the held ones, the slow, the fast
TRACK_DRAWN = 0.0
SMEAR_RAD, SMEAR_AMT = 0.20, 0.9
SPECK_PATCH, SPECK_PATCH_SCALE = (0.03, 0.95), 11.0
SHEET_ROUGH = 0.0
DIRT_DRAWN = 1.0
MUD_RIM = 0.62
ROAD_FILM = 0.42
N_SEALANT = 12
SEED = 4

_N = Vector(W.GLASS_NORMAL).normalized()
_U = Vector(W.GLASS_UP).normalized()
PANE_M = Matrix(((0.0, _U.x, _N.x, W.GLASS_BASE[0]), (1.0, _U.y, _N.y, 0.0), (0.0, _U.z, _N.z, W.GLASS_BASE[1]), (0, 0, 0, 1)))
_piv = PANE_M.inverted() @ Vector(W.WIPER_PIVOT)
PIVOT = (_piv.x, _piv.y)                      # the spindle in the pane's frame (x, y); it stands _piv.z proud
PIVOT_Z = _piv.z


def zs(x):
    return -BOW * (np.abs(x) / WB) ** 3


def half_w(y):
    return WB + (WT - WB) * np.asarray(y, float) / LEN


# ================================================================== helpers
def _coll():
    c = bpy.data.collections.get(ID) or bpy.data.collections.new(ID)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def _obj(name, verts, faces, mats, parent=None, local=None, smooth=False, attrs=None, slots=None):
    """A mesh object GLASS_<name> in the collection; verts (N, 3); attrs: {name: (N,) floats}; slots: per-face material index."""
    me = bpy.data.meshes.new("GLASS_" + name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(int(i) for i in f) for f in faces])
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
        me.materials.append(m)
    if slots is not None:
        me.polygons.foreach_set("material_index", [int(s) for s in slots])
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    for k, v in (attrs or {}).items():
        a = me.attributes.new(k, 'FLOAT', 'POINT')
        a.data.foreach_set("value", np.asarray(v, np.float32))
    me.update()
    o = bpy.data.objects.new("GLASS_" + name, me)
    _coll().objects.link(o)
    o.shadow_terminator_geometry_offset = 0.0                    # thin layers lie a millimetre apart: no ray may start beyond the next one
    o.parent = parent if parent is not None else bpy.data.objects["RIG_car"]
    o.matrix_local = PANE_M if local is None else local
    return o


class Geo:
    """Collects verts and faces of several pieces into one mesh."""

    def __init__(self):
        self.v, self.f, self.s, self.a = [], [], [], []

    def add(self, verts, faces, slot=0, a=None):
        b = len(self.v)
        self.v += [tuple(p) for p in verts]
        self.f += [tuple(b + i for i in f) for f in faces]
        self.s += [slot] * len(faces)
        self.a += list(a) if a is not None else [1.0] * len(verts)

    def box(self, lo, hi, slot=0, M=None):
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        if M is not None:
            v = [tuple(M @ Vector(p)) for p in v]
        self.add(v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], slot)

    def tube(self, pts, radii, n=8, slot=0, cap=True, squash=None):
        """A tube along the points (list of 3-vectors); radii: one number or one per point; squash: (rx, ry) factors."""
        pts = [Vector(p) for p in pts]
        if not isinstance(radii, (list, tuple)):
            radii = [radii] * len(pts)
        V = []
        up = Vector((0, 0, 1))
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            a = t.cross(up)
            if a.length < 1e-4:
                a = t.cross(Vector((1, 0, 0)))
            a.normalize()
            b = t.cross(a).normalized()
            for k in range(n):
                ang = 2 * math.pi * k / n
                ca, sa = math.cos(ang) * (squash[0] if squash else 1.0), math.sin(ang) * (squash[1] if squash else 1.0)
                V.append(tuple(p + (a * ca + b * sa) * radii[i]))
        F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(pts) - 1) for k in range(n)]
        if cap:
            F += [tuple(range(n - 1, -1, -1)), tuple((len(pts) - 1) * n + k for k in range(n))]
        self.add(V, F, slot)

    def make(self, name, mats, **kw):
        return _obj(name, self.v, self.f, mats, slots=self.s, **kw)


def outline(inset=0.0, radius=0.05, n=8, foot=None):
    """The pane's outline (the trapezoid), moved inwards by `inset` (along the foot by `foot`), corners rounded:
    (4 (n + 1), 2), anticlockwise."""
    P = [np.array(p, float) for p in ((-WB, 0.0), (WB, 0.0), (WT, LEN), (-WT, LEN))]
    lines = []
    for i in range(4):
        a, b = P[i], P[(i + 1) % 4]
        d = (b - a) / np.linalg.norm(b - a)
        lines.append((a + np.array([-d[1], d[0]]) * (foot if (i == 0 and foot is not None) else inset), d))
    pts = []
    for i in range(4):
        (p0, d0), (p1, d1) = lines[i - 1], lines[i]
        t, _s = np.linalg.solve(np.array([d0, -d1]).T, p1 - p0)
        c = p0 + t * d0
        phi = math.acos(float(np.clip(d0 @ d1, -1, 1)))
        a = c - d0 * radius * math.tan(phi / 2)
        ctr = a + np.array([-d0[1], d0[0]]) * radius
        a0 = math.atan2(a[1] - ctr[1], a[0] - ctr[0])
        for k in range(n + 1):
            pts.append(ctr + radius * np.array([math.cos(a0 + phi * k / n), math.sin(a0 + phi * k / n)]))
    return np.array(pts)


def resample(pts, pitch, closed=True):
    """Points every `pitch` along a polyline: (M, 2) places and (M, 2) inward (left) normals."""
    p = np.vstack([pts, pts[:1]]) if closed else np.asarray(pts)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    m = max(2, int(s[-1] / pitch))
    t = np.linspace(0.0, s[-1], m, endpoint=not closed)
    q = np.stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])], 1)
    e = 1e-4
    q2 = np.stack([np.interp(np.minimum(t + e, s[-1]), s, p[:, 0]), np.interp(np.minimum(t + e, s[-1]), s, p[:, 1])], 1)
    q1 = np.stack([np.interp(np.maximum(t - e, 0), s, p[:, 0]), np.interp(np.maximum(t - e, 0), s, p[:, 1])], 1)
    d = q2 - q1
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-12)
    return q, np.stack([-d[:, 1], d[:, 0]], 1)


def inside_pane(x, y, inset=0.0):
    return (y > inset) & (y < LEN - inset) & (np.abs(x) < half_w(y) - inset)


def sweep_r_ang(x, y):
    """Distance from the spindle and the arm's angle (as the channel `wiper` counts it) of a place on the pane."""
    dx, dy = np.asarray(x, float) - PIVOT[0], np.asarray(y, float) - PIVOT[1]
    return np.hypot(dx, dy), np.arctan2(-dx, dy)


def swept(x, y, soft=0.006):
    """1 where the blade passes, 0 where it never comes (soft edge of `soft` metres)."""
    r, ang = sweep_r_ang(x, y)
    k = np.clip((r - BLADE_NEAR) / soft, 0, 1) * np.clip((BLADE_FAR - r) / soft, 0, 1) * np.clip((W.WIPER_HALF - np.abs(ang)) * r / soft, 0, 1)
    return k * k * (3 - 2 * k)


# ================================================================== materials
def _new_mat(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m, False
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, True


def _pbr(name, rgb, rough=0.6, metal=0.0, noise=0.0, scale=60.0, rough2=None, rgb2=None, spec=None, wet_side=False):
    """A plain surface with an uneven face: colour and roughness wander between two values by a noise."""
    m, new = _new_mat(name)
    if not new:
        return m
    if wet_side and base.wet():                                  # out in the rain: darker, and a water film's sheen
        rgb, rgb2 = tuple(c * 0.75 for c in rgb), (tuple(c * 0.7 for c in rgb2) if rgb2 else None)
        rough, rough2 = rough * 0.45, (rough2 if rough2 is not None else min(1.0, rough + 0.25)) * 0.6
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if spec is not None:
        b.inputs["Specular IOR Level"].default_value = spec
    if noise > 0.0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = 6.0
        nz.inputs["Roughness"].default_value = 0.65
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs[1].default_value, ramp.inputs[2].default_value = 0.5 - 0.5 * noise - 0.02, 0.5 + 0.5 * noise + 0.02
        nt.links.new(nz.outputs["Fac"], ramp.inputs[0])
        mixc = nt.nodes.new("ShaderNodeMix")
        mixc.data_type = 'RGBA'
        mixc.inputs[6].default_value = (*rgb, 1.0)
        mixc.inputs[7].default_value = (*(rgb2 or tuple(min(1.0, c * 2.2 + 0.02) for c in rgb)), 1.0)
        nt.links.new(ramp.outputs[0], mixc.inputs[0])
        nt.links.new(mixc.outputs[2], b.inputs["Base Color"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs[3].default_value, mr.inputs[4].default_value = rough, rough2 if rough2 is not None else min(1.0, rough + 0.25)
        nt.links.new(ramp.outputs[0], mr.inputs[0])
        nt.links.new(mr.outputs[0], b.inputs["Roughness"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.15
        bump.inputs["Distance"].default_value = 0.0004
        nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs[0], b.inputs["Normal"])
    return m


def _film(name, rgb, strength, tex="cloud", scale=30.0, stretch=(1.0, 1.0, 1.0), lo=0.35, hi=0.75, rough=0.6, key=None):
    """Something thin ON the glass that one looks through: a veil that scatters what is seen through it (grease,
    dust, dried dirt, breath): where it lies the view is mixed with a blurred, tinted view (a rough refraction of
    index 1: light keeps its way but is spread over a cone; `rough` is the cone, `rgb` what the film lets through).
    How much of it there is at a place: the point attribute GLASS_a x a texture x `strength`.
    The value node GLASS_amount carries the strength (key: [(frame, value), ...] keys it: it lives in the file).
    It needs no light of its own, so it never glows in a dark wood and costs no shadow rays."""
    m, new = _new_mat(name)
    if not new:
        return m
    m["c2v_clear"] = 1
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    rf = nt.nodes.new("ShaderNodeBsdfRefraction")
    rf.inputs["Color"].default_value = (*rgb, 1.0)
    rf.inputs["Roughness"].default_value = rough
    rf.inputs["IOR"].default_value = 1.0
    body = rf.outputs[0]
    att = nt.nodes.new("ShaderNodeAttribute")
    att.attribute_name = "GLASS_a"
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    if tex == "speck":
        t = nt.nodes.new("ShaderNodeTexVoronoi")
        t.inputs["Scale"].default_value = scale
        t.inputs["Randomness"].default_value = 1.0
        nt.links.new(mp.outputs[0], t.inputs["Vector"])
        src = t.outputs["Distance"]
        lo, hi = hi, lo                                         # near a cell's middle: a speck
    else:
        t = nt.nodes.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = 5.0
        t.inputs["Roughness"].default_value = 0.6
        t.inputs["Distortion"].default_value = 0.6 if tex == "streak" else 0.0
        nt.links.new(mp.outputs[0], t.inputs["Vector"])
        src = t.outputs["Fac"]
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs[1].default_value, mr.inputs[2].default_value = lo, hi
    nt.links.new(src, mr.inputs[0])
    if tex == "speck":                                          # specks on a thin even veil
        big = nt.nodes.new("ShaderNodeTexNoise")
        big.inputs["Scale"].default_value = scale * 0.06
        big.inputs["Detail"].default_value = 3.0
        nt.links.new(tc.outputs["Object"], big.inputs["Vector"])
        bigr = nt.nodes.new("ShaderNodeMapRange")                # here thick with specks, there nearly none
        bigr.inputs[1].default_value, bigr.inputs[2].default_value, bigr.inputs[3].default_value, bigr.inputs[4].default_value = 0.35, 0.7, 0.15, 1.6
        nt.links.new(big.outputs["Fac"], bigr.inputs[0])
        mx = nt.nodes.new("ShaderNodeMath")
        mx.operation = 'MULTIPLY_ADD'
        nt.links.new(mr.outputs[0], mx.inputs[0])
        nt.links.new(bigr.outputs[0], mx.inputs[1])
        mx.inputs[2].default_value = 0.05
        tex_out = mx.outputs[0]
    else:
        tex_out = mr.outputs[0]
    amt = nt.nodes.new("ShaderNodeValue")
    amt.name = amt.label = "GLASS_amount"
    amt.outputs[0].default_value = strength
    m1 = nt.nodes.new("ShaderNodeMath")
    m1.operation = 'MULTIPLY'
    nt.links.new(att.outputs["Fac"], m1.inputs[0])
    nt.links.new(tex_out, m1.inputs[1])
    m2 = nt.nodes.new("ShaderNodeMath")
    m2.name = "GLASS_fac"
    m2.operation = 'MULTIPLY'
    m2.use_clamp = True
    nt.links.new(m1.outputs[0], m2.inputs[0])
    nt.links.new(amt.outputs[0], m2.inputs[1])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(m2.outputs[0], mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(body, mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    if key:
        for f, v in key:
            amt.outputs[0].default_value = v
            amt.outputs[0].keyframe_insert("default_value", frame=f)
        if nt.animation_data and nt.animation_data.action:
            nt.animation_data.action.name = name + "_key"
    return m


def _see_through(n):
    """Thin layers on the pane each take a transparent bounce from a ray that only passes."""
    cy = bpy.context.scene.cycles
    cy.transparent_max_bounces = max(cy.transparent_max_bounces, 8) + n


def patch(g, cx, cy, rx, ry, rot=0.0, off=-0.0006, rings=5, segs=20, amount=1.0, ragged=0.15, rng=None, core=0.35):
    """A soft-edged oval on the glass at (cx, cy): its GLASS_a falls from `amount` in the middle to 0 at the rim."""
    rng = rng or np.random.default_rng(0)
    wob = 1.0 + ragged * rng.standard_normal(segs)
    wob = (wob + np.roll(wob, 1) + np.roll(wob, -1)) / 3.0
    V, A = [], []
    c, s = math.cos(rot), math.sin(rot)
    x0 = cx
    V.append((cx, cy, float(zs(cx)) + off))
    A.append(amount)
    for i in range(1, rings + 1):
        t = i / rings
        for k in range(segs):
            a = 2 * math.pi * k / segs
            px, py = rx * t * wob[k] * math.cos(a), ry * t * wob[k] * math.sin(a)
            x, y = cx + px * c - py * s, cy + px * s + py * c
            V.append((x, y, float(zs(x)) + off))
            A.append(amount * (1.0 if t <= core else max(0.0, 1.0 - (t - core) / (1.0 - core)) ** 1.5))
    F = [(0, 1 + k, 1 + (k + 1) % segs) for k in range(segs)]
    for i in range(rings - 1):
        for k in range(segs):
            p, q = 1 + i * segs + k, 1 + i * segs + (k + 1) % segs
            F.append((p, p + segs, q + segs, q))
    g.add(V, F, 0, A)
    return x0


# ================================================================== the pane, its border and its seal
def make_pane():
    import wet
    nx, ny = 56, 24
    V, F = [], []
    for j in range(ny + 1):
        y = LEN * j / ny
        for i in range(nx + 1):
            x = (2.0 * i / nx - 1.0) * float(half_w(y))
            V.append((x, y, float(zs(x))))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            F.append((a, a + 1, a + nx + 2, a + nx + 1))
    o = _obj("pane", V, F, wet.glass("GLASS_glass", thin=True, tint=(0.985, 1.0, 0.99)), smooth=True)
    o["c2v_clear"] = 1
    return o


def make_frit():
    """The printed black border of a bonded screen, with its three rows of fading dots, on the inner face."""
    black = _pbr("GLASS_frit", (0.010, 0.010, 0.011), 0.42, noise=0.5, scale=900.0, rough2=0.6, rgb2=(0.02, 0.02, 0.021))
    g = Geo()
    n = 10
    a, b = outline(-0.002, 0.012, n), outline(FRIT_W, CORNER_R, n, foot=FRIT_FOOT)
    m = len(a)
    V = [(p[0], p[1], float(zs(p[0])) - 0.0005) for p in a] + [(p[0], p[1], float(zs(p[0])) - 0.0005) for p in b]
    g.add(V, [(i, m + i, m + (i + 1) % m, (i + 1) % m) for i in range(m)])
    for row, (d, r) in enumerate(((0.0019, 0.00105), (0.0044, 0.00078), (0.0066, 0.00052))):
        q, nrm = resample(outline(FRIT_W, CORNER_R, 24, foot=FRIT_FOOT), 0.0027)
        q = q + nrm * d
        if row % 2:
            q = (q + np.roll(q, 1, axis=0)) / 2.0                # the rows are staggered
        ang = np.arange(6) * math.pi / 3
        ring = np.stack([np.cos(ang), np.sin(ang)], 1) * r
        V = (q[:, None, :] + ring[None, :, :]).reshape(-1, 2)
        g.add([(p[0], p[1], float(zs(p[0])) - 0.0005) for p in V], [tuple(i * 6 + k for k in range(6)) for i in range(len(q))])
    return g.make("frit", black)


def make_seal():
    """The rubber round the pane; at the upper corner on the car's right its inner lip has come away."""
    rub = _pbr("GLASS_rubber", (0.016, 0.016, 0.017), 0.62, noise=0.7, scale=140.0, rough2=0.9, rgb2=(0.06, 0.058, 0.054), wet_side=True)
    path, nrm = resample(outline(-0.004, 0.018, 8), 0.012)
    prof = [(0.0145, 0.0008), (0.0140, 0.0030), (0.0085, 0.0043), (-0.0045, 0.0044), (-0.0078, 0.0016), (-0.0078, -0.0030),
            (-0.0048, -0.0050), (0.0092, -0.0048), (0.0112, -0.0032), (0.0115, -0.0011)]
    m, k = len(path), len(prof)
    seg = np.linalg.norm(np.diff(np.vstack([path, path[:1]]), axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])[:-1]
    corner = int(np.argmin(np.hypot(path[:, 0] + WT, path[:, 1] - LEN)))       # top corner on the car's right (x < 0)
    ds = np.abs(s - s[corner] - 0.03)
    lift = np.clip(1.0 - ds / 0.055, 0.0, 1.0) ** 1.5
    rng = np.random.default_rng(SEED + 1)
    wav = 0.0004 * np.sin(s * 37.0 + 1.3) + 0.0003 * rng.standard_normal(m)   # no rubber lies dead straight
    V = []
    for i in range(m):
        for d, z in prof:
            dd, zz = d + wav[i] * (1.0 if z < 0 else 0.6), z
            if z < -0.0005:                                      # the inner lip
                zz -= 0.0085 * lift[i] * (0.4 + d / 0.0115)
                dd -= 0.0030 * lift[i]
            x, y = path[i] + nrm[i] * dd
            V.append((x, y, float(zs(x)) + zz))
    F = [(i * k + j, ((i + 1) % m) * k + j, ((i + 1) % m) * k + (j + 1) % k, i * k + (j + 1) % k) for i in range(m) for j in range(k)]
    return _obj("seal", V, F, rub, smooth=True)


def make_sealant():

    mat = _pbr("GLASS_sealant", (0.012, 0.012, 0.013), 0.36, noise=0.6, scale=260.0, rough2=0.7, rgb2=(0.03, 0.03, 0.032))
    rng = np.random.default_rng(SEED + 21)
    q, nrm = resample(outline(FRIT_W, CORNER_R, 24, foot=FRIT_FOOT), 0.0022)
    m = len(q)
    g = Geo()
    made = 0
    for _try in range(400):
        if made >= N_SEALANT:
            break
        i0 = int(rng.integers(0, m))
        if q[i0, 1] < 0.16:                                      # not along the foot
            continue
        L = max(8, int(rng.uniform(0.014, 0.070) / 0.0022))
        idx = [(i0 + k) % m for k in range(L)]
        t = np.linspace(0.0, 1.0, L)
        env = np.sin(math.pi * t) ** 0.8
        wob = np.convolve(np.pad(rng.standard_normal(L), 6, mode='edge'), np.hanning(13) / np.hanning(13).sum(), 'valid')   # a bead bulges, it has no teeth
        lump = 0.0004 + rng.uniform(0.0010, 0.0030) * env * (1.0 + 0.6 * wob)
        lump = np.maximum(lump, 0.0003)
        V, F = [], []
        for k, i in enumerate(idx):
            p0, p1 = q[i] - nrm[i] * 0.004, q[i] + nrm[i] * lump[k]
            pm = q[i] + nrm[i] * lump[k] * 0.55
            V += [(p0[0], p0[1], float(zs(p0[0])) - 0.0008), (pm[0], pm[1], float(zs(pm[0])) - 0.0026 - 0.0012 * env[k]), (p1[0], p1[1], float(zs(p1[0])) - 0.0007)]
        for k in range(L - 1):
            a = 3 * k
            F += [(a, a + 3, a + 4, a + 1), (a + 1, a + 4, a + 5, a + 2)]
        g.add(V, F, 0)
        made += 1
    return g.make("sealant", mat, smooth=True)


# ================================================================== the sun-band and its letters
_GLYPHS = {
    'T': [[(0, 6), (4, 6)], [(2, 6), (2, 0)]], 'A': [[(0, 0), (2, 6), (4, 0)], [(0.8, 2.1), (3.2, 2.1)]],
    'L': [[(0, 6), (0, 0), (3.6, 0)]], 'V': [[(0, 6), (2, 0), (4, 6)]], 'I': [[(2, 0), (2, 6)]],
    'K': [[(0, 0), (0, 6)], [(4, 6), (0, 2.5)], [(1.4, 3.7), (4, 0)]],
    'R': [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(2, 3), (4, 0)]],
    'Y': [[(0, 6), (2, 3), (4, 6)], [(2, 3), (2, 0)]],
    'S': [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 4), (1, 3), (3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]],
    'P': [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)]],
    'O': [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)]],
    'E': [[(4, 6), (0, 6), (0, 0), (4, 0)], [(0, 3), (3, 3)]], 'N': [[(0, 0), (0, 6), (4, 0), (4, 6)]],
    'M': [[(0, 0), (0, 6), (2, 2.5), (4, 6), (4, 0)]],
}


def _band_mask(words, px_w=2048, px_h=160, slant=0.18):
    """The lettering as a picture (1 where a letter is cut out of the band), made from strokes."""
    name = "GLASS_band_mask"
    img = bpy.data.images.get(name)
    if img is not None:
        return img
    cell, gap, h = 4.0, 1.5, 6.0
    total = len(words) * (cell + gap) - gap
    k = min(px_w * 0.80 / total, px_h * 0.56 / h)
    ox, oy = (px_w - total * k) / 2.0, (px_h - h * k) / 2.0
    yy, xx = np.mgrid[0:px_h, 0:px_w].astype(np.float32)
    dist = np.full((px_h, px_w), 1e9, np.float32)
    for i, ch in enumerate(words):
        for line in _GLYPHS.get(ch, []):
            for (ax, ay), (bx, by) in zip(line[:-1], line[1:]):
                a = np.array([ox + (i * (cell + gap) + ax + slant * ay) * k, oy + ay * k], np.float32)
                b = np.array([ox + (i * (cell + gap) + bx + slant * by) * k, oy + by * k], np.float32)
                x0, x1 = int(max(0, min(a[0], b[0]) - 12)), int(min(px_w, max(a[0], b[0]) + 12))
                if x1 <= x0:
                    continue
                d = b - a
                L2 = float(d @ d) or 1.0
                X, Y = xx[:, x0:x1], yy[:, x0:x1]
                t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1]) / L2, 0, 1)
                dist[:, x0:x1] = np.minimum(dist[:, x0:x1], np.hypot(X - a[0] - t * d[0], Y - a[1] - t * d[1]))
    wdt = 0.60 * k
    mask = np.clip((wdt - dist) / 1.5 + 0.5, 0.0, 1.0)
    img = bpy.data.images.new(name, px_w, px_h, alpha=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(np.repeat(mask.reshape(-1, 1), 4, axis=1).reshape(-1).astype(np.float32))
    try:
        img.pack()
    except Exception as e:                                       # keep it in the file whatever the build's folder is
        print("GLASS band mask not packed:", e)
    return img


def make_sunband():
    """A vinyl sun-band along the top of the outer face, its lettering cut out: from inside the letters are the sky,     mirrored."""
    m, new = _new_mat("GLASS_band")
    if new:
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.014, 0.014, 0.016, 1.0)
        b.inputs["Roughness"].default_value = 0.38
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = _band_mask(BAND_WORDS)
        tex.extension = 'CLIP'
        uv = nt.nodes.new("ShaderNodeUVMap")
        nt.links.new(uv.outputs[0], tex.inputs["Vector"])
        clear = nt.nodes.new("ShaderNodeBsdfTransparent")
        t = 0.12 if base.wet() else 0.035                                      # an open dry sky is many times brighter than the rain's
        clear.inputs["Color"].default_value = (t, t * 1.04, t, 1.0)            # the letters: white vinyl, the sky glowing dimly through it
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tex.outputs["Color"], mix.inputs[0])
        nt.links.new(b.outputs[0], mix.inputs[1])
        nt.links.new(clear.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    nx = 48
    V, F, UV = [], [], []
    for j, t in enumerate((0.0, 1.0)):
        for i in range(nx + 1):
            s = 2.0 * i / nx - 1.0
            y_lo = LEN - BAND_H + 0.002 * s + 0.0006 * math.sin(s * 9.0)
            y = y_lo + (LEN - 0.003 - y_lo) * t
            xr = float(half_w(y)) - 0.004
            x = s * xr if s < 0.985 else s * xr - 0.006 * (s - 0.985) / 0.015      # the end on the car's left has shrunk back
            V.append((x, y, float(zs(x)) + 0.0011))
            UV.append((0.5 + 0.5 * s, t))                         # u runs with +X: read from outside, mirrored from inside
    for i in range(nx):
        F.append((i, i + 1, nx + 2 + i, nx + 1 + i))
    o = _obj("sunband", V, F, m)
    uvl = o.data.uv_layers.new(name="UVMap")
    for lp in o.data.loops:
        uvl.data[lp.index].uv = UV[lp.vertex_index]
    return o


# ================================================================== the wiper
def make_wiper(parent):
    """Arm, blade, spindle with nut and cap, in RIG_wiper's frame (+Y along the arm, +Z out of the glass)."""
    paint = _pbr("GLASS_arm_paint", (0.012, 0.012, 0.013), 0.34, noise=0.55, scale=220.0, rough2=0.62, rgb2=(0.03, 0.03, 0.03), wet_side=True)
    steel = _pbr("GLASS_steel", (0.46, 0.44, 0.41), 0.34, metal=1.0, noise=0.6, scale=300.0, rough2=0.6, rgb2=(0.30, 0.20, 0.12), wet_side=True)
    rub = _pbr("GLASS_blade_rubber", (0.012, 0.012, 0.012), 0.7, noise=0.4, scale=500.0, rough2=0.88, rgb2=(0.035, 0.035, 0.035), wet_side=True)
    cap = _pbr("GLASS_plastic", (0.022, 0.022, 0.024), 0.5, noise=0.6, scale=90.0, rough2=0.8, rgb2=(0.06, 0.058, 0.055), wet_side=True)
    zg = -PIVOT_Z                                                # the glass under the spindle, in this frame
    yb0, yb1 = BLADE_NEAR, BLADE_FAR
    yc = 0.5 * (yb0 + yb1)
    g = Geo()                                                    # slots: 0 paint, 1 steel, 2 rubber, 3 plastic
    # the spindle, its nut and the cap that no longer sits square
    g.tube([(0, 0, zg - 0.03), (0, 0, 0.004)], 0.0065, 12, 1)
    g.tube([(0, 0, 0.004), (0, 0, 0.0095)], 0.0105, 6, 1)
    g.tube([(0.0005, -0.0005, 0.0062), (0.0008, -0.0008, 0.0125), (0.001, -0.001, 0.0150)], [0.0138, 0.0128, 0.0085], 14, 3)
    # the arm's head: a pressed steel hood that narrows, hinged at its end
    hd = [(-0.016, -0.014), (0.016, -0.014), (0.0125, 0.045), (0.0085, 0.092), (-0.0085, 0.092), (-0.0125, 0.045)]
    top, bot = 0.0118, 0.0015
    g.add([(x, y, bot) for x, y in hd] + [(x * 0.82, y, top - 0.004 * (y / 0.092)) for x, y in hd],
          [(5, 4, 3, 2, 1, 0), (6, 7, 8, 9, 10, 11)] + [(i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)], 0)
    g.tube([(-0.0105, 0.092, 0.0055), (0.0105, 0.092, 0.0055)], 0.0026, 8, 1)                  # the hinge pin
    # the spring section: a channel, the spring seen in it
    g.box((-0.0075, 0.092, 0.0020), (0.0075, 0.190, 0.0085), 0)
    g.tube([(0.0, 0.100 + 0.004 * i, 0.0015 + 0.0012 * math.sin(i * 1.9)) for i in range(20)], 0.0021, 6, 1, cap=False)


    zr = zg + 0.0175
    rod = [(0.190, 0.0050), (0.236, zg + 0.0272), (0.300, zg + 0.0218), (yc - 0.012, zr + 0.0012), (yc + 0.006, zr + 0.0012)]
    for (y0, z0), (y1, z1) in zip(rod[:-1], rod[1:]):
        wa, wb = (float(np.interp(yy, [0.190, yc], [0.0045, 0.0027])) for yy in (y0, y1))
        g.add([(-wa, y0, z0 - 0.0017), (wa, y0, z0 - 0.0017), (wb, y1, z1 - 0.0017), (-wb, y1, z1 - 0.0017),
               (-wa, y0, z0 + 0.0017), (wa, y0, z0 + 0.0017), (wb, y1, z1 + 0.0017), (-wb, y1, z1 + 0.0017)],
              [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], 0)
    g.box((-0.0062, yc - 0.010, zr - 0.0060), (0.0062, yc + 0.010, zr + 0.0030), 0)            # the hook over the bridge's pin
    g.tube([(-0.0068, yc, zr - 0.0030), (0.0068, yc, zr - 0.0030)], 0.0019, 8, 1)
    # the blade's frame: one bridge, two yokes, claws that hold the rubber's spine
    def arch(y0, y1, z_end, z_mid, w, slot, n=7):
        for i in range(n):
            ta, tb = i / n, (i + 1) / n
            ya, ybb = y0 + (y1 - y0) * ta, y0 + (y1 - y0) * tb
            za = z_end + (z_mid - z_end) * math.sin(math.pi * ta)
            zb = z_end + (z_mid - z_end) * math.sin(math.pi * tb)
            g.add([(-w, ya, za), (w, ya, za), (w, ybb, zb), (-w, ybb, zb), (-w, ya, za + 0.0016), (w, ya, za + 0.0016), (w, ybb, zb + 0.0016), (-w, ybb, zb + 0.0016)],
                  [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], slot)
    half, yoke = 0.5 * (yb1 - yb0), 0.0
    q = half * 0.5
    arch(yc - q, yc + q, zg + 0.0125, zr - 0.0030, 0.0052, 0)
    for sgn in (-1.0, 1.0):
        ym = yc + sgn * q
        arch(ym - q * 0.86, ym + q * 0.86, zg + 0.0098, zg + 0.0150, 0.0046, 0)
        g.tube([(-0.0060, ym, zg + 0.0140), (0.0060, ym, zg + 0.0140)], 0.0016, 6, 1)          # rivet
        for ye in (ym - q * 0.86, ym + q * 0.86):
            g.box((-0.0060, ye - 0.0035, zg + 0.0068), (0.0060, ye + 0.0035, zg + 0.0104), 0)  # claw
    # the rubber: spine, neck and lip; the steel strip in its back
    prof = [(-0.00035, zg + 0.0004), (0.00035, zg + 0.0004), (0.0011, zg + 0.0040), (0.0046, zg + 0.0054), (0.0046, zg + 0.0078),
            (-0.0046, zg + 0.0078), (-0.0046, zg + 0.0054), (-0.0011, zg + 0.0040)]
    ys = np.linspace(yb0, yb1, 25)
    k = len(prof)
    V = []
    for i, y in enumerate(ys):
        nick = 0.0016 * math.exp(-((y - STREAK_AT) / 0.004) ** 2)        # where the lip is torn it stands off the glass
        V += [(x, y, z + (nick if j < 2 else 0.0)) for j, (x, z) in enumerate(prof)]
    g.add(V, [(i * k + j, (i + 1) * k + j, (i + 1) * k + (j + 1) % k, i * k + (j + 1) % k) for i in range(len(ys) - 1) for j in range(k)]
          + [tuple(range(k - 1, -1, -1)), tuple((len(ys) - 1) * k + j for j in range(k))], 2)
    g.box((-0.0050, yb0 + 0.004, zg + 0.0079), (0.0050, yb1 - 0.004, zg + 0.0086), 1)
    g.box((-0.0058, yb0 - 0.002, zg + 0.0050), (0.0058, yb0 + 0.006, zg + 0.0092), 3)          # end clips
    g.box((-0.0058, yb1 - 0.006, zg + 0.0050), (0.0058, yb1 + 0.002, zg + 0.0092), 3)
    # chipped paint: bare steel showing on the arm, one of the chips rusted
    rng = np.random.default_rng(SEED + 2)
    for i, (y, zt, w) in enumerate(((0.030, top - 0.0012, 0.008), (0.128, 0.0086, 0.0055), (0.292, None, 0.0035))[:N_ARM_CHIPS]):
        if zt is None:
            zt = np.interp(y, [p[0] for p in rod], [p[1] for p in rod]) + 0.0018
        ang = np.sort(rng.uniform(0, 2 * math.pi, 7))
        rad = w * rng.uniform(0.45, 1.0, 7)
        cx = rng.uniform(-0.002, 0.002)
        g.add([(cx + rad[j] * math.cos(ang[j]) * 0.6, y + rad[j] * math.sin(ang[j]), zt + 0.00012) for j in range(7)], [tuple(range(7))], 1)
    o = g.make("wiper", [paint, steel, rub, cap], parent=parent, local=Matrix.Identity(4))
    return o


def _clear_water(name):
    """Water as this camera sees it in a small body on the glass (the same numbers as the drops: DROP_ROUGH, DROP_TINT)."""
    m, new = _new_mat(name)
    if not new:
        return m
    m["c2v_clear"] = 1
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*DROP_TINT, 1.0)
    b.inputs["Roughness"].default_value = DROP_ROUGH
    b.inputs["IOR"].default_value = 1.333
    b.inputs["Transmission Weight"].default_value = 1.0
    return m


def make_blade_water(parent):
    """Rain only."""
    try:
        D = _data()
        tl = D.t0 + (len(D["wiper"]) - 1) / D.rate
        ang = lambda t: float(D.at("wiper", min(max(t, D.t0), tl)))
        ang(0.0)
    except Exception as e:
        print("GLASS blade water: no data (%s)" % e)
        return None
    mat = _clear_water("GLASS_blade_water")
    zg = -PIVOT_Z
    rng = np.random.default_rng(SEED + 10)
    ys = np.linspace(BLADE_NEAR + 0.006, BLADE_FAR - 0.004, 40)
    wob = 1.0 + 0.25 * rng.standard_normal(len(ys))
    wob = np.convolve(np.pad(wob, 2, mode='edge'), np.ones(5) / 5.0, 'valid')
    wide = BLADE_ROLL * wob * np.clip((ys - ys[0]) / 0.03, 0.15, 1.0) * np.clip((ys[-1] - ys) / 0.02, 0.15, 1.0)   # it runs out at both ends
    prof = [(0.0, 0.62), (0.18, 0.60), (0.42, 0.50), (0.66, 0.34), (0.86, 0.16), (1.0, 0.0)]                     # a quarter of a flat drop: against the lip, down to the glass
    out = []
    for side, name in ((-1.0, "blade_water_r"), (1.0, "blade_water_l")):
        V, F = [], []
        k = len(prof) + 1
        for y, w in zip(ys, wide):
            V += [(side * (0.0004 + w * px), y, zg + 0.0003 + w * pz) for px, pz in prof] + [(side * 0.0004, y, zg + 0.0003)]
        for i in range(len(ys) - 1):
            for j in range(k):
                a, b = i * k + j, i * k + (j + 1) % k
                F.append((a, b, b + k, a + k) if side > 0 else (a, a + k, b + k, b))
        F += [tuple(range(k - 1, -1, -1)) if side > 0 else tuple(range(k)), tuple((len(ys) - 1) * k + j for j in (range(k) if side > 0 else range(k - 1, -1, -1)))]
        o = _obj(name, V, F, mat, parent=parent, local=Matrix.Identity(4), smooth=True)
        bm = bmesh.new()                                                     # a closed body, its faces outward: a ray must know when it enters water
        bm.from_mesh(o.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(o.data)
        bm.free()
        o.visible_shadow = False
        out.append((side, o))
    dt = 0.5 / W.FPS
    for f in range(0, W.FRAMES + 2):
        t = (f - 1) / W.FPS
        a, om = ang(t), (ang(t + dt) - ang(t - dt)) / (2.0 * dt)
        go = min(1.0, abs(om) / 1.2)                                         # the blade nearly stands where it turns: the roll is let go there
        for side, o in out:
            lead = (om > 0.0) == (side < 0.0)
            done = (a + W.WIPER_HALF) / (2.0 * W.WIPER_HALF) if om > 0.0 else (W.WIPER_HALF - a) / (2.0 * W.WIPER_HALF)
            s = go * (0.30 + 0.70 * math.sqrt(min(max(done, 0.0), 1.0))) if lead else 0.0
            s = max(s, 0.02)
            o.scale = (s, 1.0, s)
            o.keyframe_insert("scale", frame=f)
    for side, o in out:
        if o.animation_data and o.animation_data.action:
            o.animation_data.action.name = o.name + "_key"
    return [o for _s, o in out]


def make_blade_smear(parent):

    try:
        D = _data()
        tl = D.t0 + (len(D["wiper"]) - 1) / D.rate
        ang = lambda t: float(D.at("wiper", min(max(t, D.t0), tl)))
        ang(0.0)
    except Exception as e:
        print("GLASS blade smear: no data (%s)" % e)
        return None
    dt = 0.5 / W.FPS
    keys = {-1.0: [], 1.0: []}
    for f in range(0, W.FRAMES + 2):
        t = (f - 1) / W.FPS
        om = (ang(t + dt) - ang(t - dt)) / (2.0 * dt)
        go = min(1.0, abs(om) / 2.4) ** 1.5                                  # the film is as wide as the blade is fast
        for side in keys:
            trail = (om > 0.0) == (side > 0.0)                               # a growing angle carries the blade towards its -X: the film lies on +X
            keys[side].append((f, round(SMEAR_AMT * go, 4) if trail else 0.0))
    zg = -PIVOT_Z
    rng = np.random.default_rng(SEED + 31)
    ys = np.linspace(BLADE_NEAR + 0.004, BLADE_FAR - 0.003, 56)
    rag = 1.0 + 0.9 * rng.standard_normal(len(ys))
    rag = np.clip(np.convolve(np.pad(rag, 3, mode='edge'), np.ones(7) / 7.0, 'valid'), 0.55, 1.5)   # the film's far edge is ragged: it breaks up unevenly
    ts = (0.0, 0.06, 0.16, 0.30, 0.46, 0.64, 0.82, 1.0)
    out = []
    for side, name in ((-1.0, "blade_smear_r"), (1.0, "blade_smear_l")):
        mat = _film("GLASS_" + name, (0.86, 0.88, 0.88), 0.0, tex="cloud", scale=34.0, stretch=(1.0, 1.7, 1.0), lo=0.05, hi=0.70, rough=0.30, key=keys[side])
        V, A, F = [], [], []
        for i, y in enumerate(ys):
            endk = min(1.0, (y - ys[0]) / 0.04) * min(1.0, (ys[-1] - y) / 0.025)
            for t in ts:
                a = 0.0035 / y + t * SMEAR_RAD * rag[i]
                V.append((side * y * math.sin(a), y * math.cos(a), zg + 0.0007))
                A.append(float(max(0.0, endk) * (1.0 - t) ** 1.2))
        k = len(ts)
        for i in range(len(ys) - 1):
            for j in range(k - 1):
                F.append((i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j))
        o = _obj(name, V, F, mat, parent=parent, local=Matrix.Identity(4), attrs={"GLASS_a": A}, smooth=True)
        o.visible_shadow = False
        out.append(o)
    _see_through(1)
    f0 = _frames_wanted()[0] + 1
    print("GLASS blade smear: 2 films of %d faces; at frame %d the amounts are r %.2f, l %.2f" % (len(F), f0, keys[-1.0][min(f0, W.FRAMES + 1)][1], keys[1.0][min(f0, W.FRAMES + 1)][1]))
    return out


def make_pools(parent=None):

    m, new = _new_mat("GLASS_pool_water")
    if new:
        m["c2v_clear"] = 1
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*POOL_TINT, 1.0)
        b.inputs["Roughness"].default_value = POOL_ROUGH
        b.inputs["IOR"].default_value = POOL_IOR
        b.inputs["Transmission Weight"].default_value = 1.0
    rng = np.random.default_rng(SEED + 23)
    geos = [Geo(), Geo(), Geo()]

    def dome(g, cx, cy, la, lb, rot, h, segs=18, lobes=0.22):
        w = rng.standard_normal(segs)
        w = 1.0 + lobes * (w + np.roll(w, 1) + np.roll(w, -1)) / 1.7
        rings = ((0.0, 1.0), (0.45, 0.93), (0.74, 0.74), (0.91, 0.45), (1.0, 0.0))         # (how far out, how high): a flat top, a steep rim
        V = [(cx, cy, float(zs(cx)) + 0.0004 + h)]
        c, s_ = math.cos(rot), math.sin(rot)
        for t, hh in rings[1:]:
            for k in range(segs):
                a = 2 * math.pi * k / segs
                px, py = la * t * w[k] * math.cos(a) * (1.25 if math.cos(a) > 0 else 1.0), lb * t * w[k] * math.sin(a)      # blunt head, the way it goes
                x, y = cx + px * c - py * s_, cy + px * s_ + py * c
                V.append((x, y, float(zs(x)) + 0.0004 + h * hh))
        V.append((cx, cy, float(zs(cx)) + 0.0003))                                        # the foot's middle: the body is closed
        F = [(0, 1 + k, 1 + (k + 1) % segs) for k in range(segs)]
        nr = len(rings) - 1
        for i in range(nr - 1):
            for k in range(segs):
                p, q = 1 + i * segs + k, 1 + i * segs + (k + 1) % segs
                F.append((p, p + segs, q + segs, q))
        last, foot = 1 + (nr - 1) * segs, len(V) - 1
        F += [(foot, last + (k + 1) % segs, last + k) for k in range(segs)]
        g.add(V, F, 0)

    placed = []
    tries = 0
    while len(placed) < N_POOLS and tries < 4000:
        tries += 1
        y = rng.uniform(0.20, LEN - FRIT_W - 0.010)
        x = rng.uniform(-1.0, 1.0) * (float(half_w(y)) - FRIT_W - 0.012)
        if float(swept(x, y, 0.02)) > 0.01 or any(math.hypot(x - px, y - py) < 0.034 for px, py in placed):
            continue
        placed.append((x, y))
        la = 0.0026 + 0.0042 * rng.random() ** 1.6                                        # half length: 5 to 13 mm long
        lb = la * rng.uniform(0.55, 0.85)
        way = math.atan2(1.0, 0.55 * x / WB) + rng.normal(0, 0.26)                        # up the pane and outward, 15 degrees either way
        which = 0 if y > LEN - FRIT_W - 0.045 else int(rng.integers(1, 3))
        g = geos[which]
        dome(g, x, y, la, lb, way, min(0.0016, 0.20 * la + 0.0005))
        if rng.random() < 0.30:                                                           # the tail it left: one or two short pieces (a long thin one reads as a drawn line)
            d = la * 1.5
            for j in range(int(rng.integers(1, 3))):
                ln, wd = la * rng.uniform(0.5, 1.1) * (0.8 ** j), la * rng.uniform(0.24, 0.40) * (0.8 ** j)
                d += ln + la * rng.uniform(0.15, 0.9)
                wob = rng.normal(0, 0.0012)
                tx, ty = x - d * math.cos(way) - wob * math.sin(way), y - d * math.sin(way) + wob * math.cos(way)
                if not inside_pane(tx, ty, FRIT_W + 0.004) or float(swept(tx, ty, 0.01)) > 0.01:
                    break
                dome(g, tx, ty, ln, wd, way + rng.normal(0, 0.12), min(0.0008, 0.5 * wd), segs=12, lobes=0.12)
                d += ln
    out = []
    for i, (g, nm) in enumerate(zip(geos, ("pools_held", "pools_slow", "pools_fast"))):
        if not g.v:
            continue
        o = _obj(nm, g.v, g.f, m, parent=parent, smooth=True)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(o.data)
        bm.free()
        o.visible_shadow = False
        if i and POOL_CREEP[i] > 0.0:                                                     # it creeps up the pane with the air, all the take long
            a = o.location.copy()
            b_ = a + (PANE_M.to_3x3() @ Vector((0.0, POOL_CREEP[i], 0.0)))
            for f, v in ((1, a), (W.FRAMES, b_)):
                o.location = v
                o.keyframe_insert("location", frame=f)
            o.location = a
            act = o.animation_data.action if o.animation_data else None
            if act is not None:
                act.name = o.name + "_key"
                try:
                    for fc in act.fcurves:
                        fc.extrapolation = 'LINEAR'
                        for kp in fc.keyframe_points:
                            kp.interpolation = 'LINEAR'
                except Exception as e:                                                    # layered actions: the default Bezier ease stays
                    print("GLASS pools: keys left as they are (%s)" % e)
        out.append(o)
    _see_through(2)
    return out


def make_scuttle():
    """The plastic panel under the glass's foot (car frame): gutter, a row of louvres, the boot round the spindle."""
    pl = _pbr("GLASS_plastic", (0.022, 0.022, 0.024), 0.5, noise=0.6, scale=90.0, rough2=0.8, rgb2=(0.06, 0.058, 0.055), wet_side=True)
    car = bpy.data.objects["RIG_car"]
    gx, gz = W.GLASS_BASE
    prof = [(gx - 0.004, gz - 0.012), (gx + 0.006, gz - 0.016), (gx + 0.022, gz - 0.016), (gx + 0.034, gz - 0.009), (gx + 0.085, gz - 0.012),
            (gx + 0.130, gz - 0.020), (gx + 0.150, gz - 0.040)]
    ny = 36
    V = []
    for j in range(ny + 1):
        y = (2.0 * j / ny - 1.0) * (WB + 0.03)
        back = 0.012 * (abs(y) / WB) ** 2                        # the panel follows the body round
        V += [(x - back, y, z - 0.004 * (abs(y) / WB) ** 2) for x, z in prof]
    k = len(prof)
    F = [(j * k + i, j * k + i + 1, (j + 1) * k + i + 1, (j + 1) * k + i) for j in range(ny) for i in range(k - 1)]
    g = Geo()
    g.add(V, F, 0)
    rng = np.random.default_rng(SEED + 3)
    for side in (-1.0, 1.0):                                     # two vent fields, louvres not quite evenly set
        for i in range(11):
            y = side * (0.20 + 0.034 * i) + rng.uniform(-0.0015, 0.0015)
            if abs(y - W.WIPER_PIVOT[1]) < 0.05:
                continue
            M = Matrix.Translation((gx + 0.060, y, gz - 0.0095)) @ Matrix.Rotation(rng.uniform(-0.02, 0.02), 4, 'Z')
            g.box((-0.020, -0.011, -0.001), (0.020, 0.011, 0.0028), 0, M)
    px, py, pz = W.WIPER_PIVOT                                   # the boot / linkage cover round the spindle
    g.tube([(px, py, pz - 0.030), (px, py, pz - 0.012), (px + 0.001, py, pz - 0.004)], [0.030, 0.024, 0.013], 16, 0, squash=(1.0, 1.25))
    return g.make("scuttle", pl, parent=car, local=Matrix.Identity(4), smooth=False)


# ================================================================== what is ON the glass
def make_chips():
    """Stone chips on the outer face: a pit with a bruised ring; the first has a short crack running from it."""
    mat = _film("GLASS_chip", (0.92, 0.94, 0.93), 1.0, tex="cloud", scale=2500.0, lo=0.1, hi=0.45, rough=1.0)
    _see_through(1)
    rng = np.random.default_rng(SEED + 4)
    places = [(0.212, 0.305), (-0.335, 0.232), (0.052, 0.468), (-0.118, 0.128), (0.445, 0.402)][:N_CHIPS]
    g = Geo()
    for i, (x, y) in enumerate(places):
        r = rng.uniform(0.0012, 0.0021) * (1.5 if i == 0 else 1.0)
        patch(g, x, y, r, r * rng.uniform(0.7, 1.0), rng.uniform(0, 3), off=0.0009, rings=3, segs=9, ragged=0.3, rng=rng, core=0.55)
        if i == 0:                                               # the crack: a hair that wanders
            p = np.array([x, y])
            d = np.array([-0.55, 0.83])
            pts = [p.copy()]
            for _ in range(10):
                d = d + rng.normal(0, 0.22, 2)
                d /= np.linalg.norm(d)
                p = p + d * rng.uniform(0.003, 0.0055)
                pts.append(p.copy())
            pts = np.array(pts)
            w = np.linspace(0.00065, 0.00030, len(pts))
            nrm = np.gradient(pts, axis=0)
            nrm = np.stack([-nrm[:, 1], nrm[:, 0]], 1) / np.linalg.norm(nrm, axis=1, keepdims=True)
            L, R = pts + nrm * w[:, None], pts - nrm * w[:, None]
            V = [(q[0], q[1], float(zs(q[0])) + 0.0009) for q in L] + [(q[0], q[1], float(zs(q[0])) + 0.0009) for q in R]
            n = len(pts)
            g.add(V, [(j, j + 1, n + j + 1, n + j) for j in range(n - 1)], 0, [1.0] * (2 * n))
            for a_ in (0.3, 1.9, 3.5, 4.6):
                a_ += rng.normal(0, 0.25)
                ln = rng.uniform(0.0035, 0.008)
                q0, q1 = np.array([x, y]) + r * 0.5 * np.array([math.cos(a_), math.sin(a_)]), np.array([x, y]) + ln * np.array([math.cos(a_ + rng.normal(0, 0.15)), math.sin(a_)])
                nn = np.array([-(q1 - q0)[1], (q1 - q0)[0]]) / np.linalg.norm(q1 - q0)
                V = [(q[0], q[1], float(zs(q[0])) + 0.0009) for q in (q0 + nn * 0.00045, q0 - nn * 0.00045, q1 - nn * 0.00012, q1 + nn * 0.00012)]
                g.add(V, [(0, 1, 2, 3)], 0, [1.0, 1.0, 0.6, 0.6])
    return _obj("chips", g.v, g.f, mat, attrs={"GLASS_a": g.a}, smooth=True)


def make_insects():
    """What is left of insects on the upper part of the outer face: a small body and the streak it was drawn into."""
    mat = _film("GLASS_insect", (0.40, 0.31, 0.09), 1.0, tex="cloud", scale=1400.0, lo=0.1, hi=0.6, rough=0.9)
    _see_through(1)
    rng = np.random.default_rng(SEED + 5)
    g = Geo()
    n = 0
    while n < N_INSECTS:
        x, y = rng.uniform(-0.62, 0.62), rng.uniform(0.47, LEN - BAND_H - 0.012)
        if not inside_pane(x, y, FRIT_W + 0.01):
            continue
        sw = float(swept(x, y))
        r = rng.uniform(0.0018, 0.0042)
        patch(g, x, y, r, r * rng.uniform(0.5, 0.9), rng.uniform(0, 3), off=0.0009, rings=3, segs=10, ragged=0.35, rng=rng, amount=1.0 if sw < 0.5 else 0.45, core=0.5)
        # the streak: up and outwards with the air where no blade comes, along the blade's arc where one does
        rr, ang = sweep_r_ang(x, y)
        if sw > 0.5:
            rot = float(ang) + (0.0 if rng.random() < 0.5 else math.pi)
            ln = rng.uniform(0.012, 0.03)
        else:
            rot = math.pi / 2 + rng.normal(0, 0.25) - 0.3 * x
            ln = rng.uniform(0.004, 0.010)
        patch(g, x + 0.6 * ln * math.cos(rot), y + 0.6 * ln * math.sin(rot), ln, r * 0.55, rot, off=0.0009, rings=3, segs=12, ragged=0.2, rng=rng, amount=0.35, core=0.2)
        n += 1
    return _obj("insects", g.v, g.f, mat, attrs={"GLASS_a": g.a}, smooth=True)


def make_mud():
    """Dried mud thrown up the edge on the car's right, where no blade comes: dots of several sizes, a few run."""
    mud = _pbr("GLASS_mud", (0.105, 0.080, 0.052), 0.92, noise=0.8, scale=1500.0, rough2=1.0, rgb2=(0.21, 0.165, 0.11), spec=0.1)
    rng = np.random.default_rng(SEED + 6)
    g = Geo()
    spots = []
    n = 0
    while n < N_MUD:
        y = rng.uniform(0.10, LEN - BAND_H - 0.01)
        x = -(float(half_w(y)) - FRIT_W - 0.004) + abs(rng.normal(0, 0.075))
        if not inside_pane(x, y, 0.012) or float(swept(x, y, 0.012)) > 0.02:
            continue
        r = 0.0011 + 0.0042 * rng.random() ** 2.0
        segs = 16
        ang = np.arange(segs) * 2 * math.pi / segs
        rad = rng.standard_normal(segs)
        rad = 0.52 * r * (1.0 + 0.30 * (rad + np.roll(rad, 1) + np.roll(rad, -1)) / 1.7)   # the thick middle; the thin skin round it is GLASS_mud_rim
        tail = rng.random() < 0.3                                # some ran a little before they dried: up, with the air
        V = [(x, y, float(zs(x)) + 0.0013)]
        for a_, r_ in zip(ang, rad):
            px, py = r_ * math.cos(a_), r_ * math.sin(a_) * (1.0 + (1.8 if tail and math.sin(a_) > 0 else 0.0))
            V.append((x + px, y + py, float(zs(x)) + 0.0010))
        g.add(V, [(0, 1 + j, 1 + (j + 1) % segs) for j in range(segs)], 0)
        spots.append((x, y, r, tail))
        n += 1
    o = _obj("mud", g.v, g.f, mud, smooth=True)


    rim = _film("GLASS_mud_rim", (0.33, 0.24, 0.145), MUD_RIM, tex="cloud", scale=1100.0, lo=0.02, hi=0.50, rough=0.75)
    _see_through(1)
    h = Geo()
    for (x, y, r, tail) in spots:
        k = rng.uniform(1.6, 2.3)
        patch(h, x, y + (0.6 * r if tail else 0.0), r * k, r * k * (1.9 if tail else rng.uniform(0.8, 1.15)), rng.uniform(-0.3, 0.3), off=0.0009,
              rings=4, segs=16, ragged=0.3, rng=rng, amount=rng.uniform(0.75, 1.0), core=0.6)
        for _ in range(int(rng.integers(1, 5))):                  # satellites: specks of the same throw
            a_, d_ = rng.uniform(0, 2 * math.pi), r * rng.uniform(2.0, 6.5)
            rs = r * rng.uniform(0.12, 0.34)
            patch(h, x + d_ * math.cos(a_), y + d_ * math.sin(a_) * 1.3, rs, rs * rng.uniform(0.8, 1.6), rng.uniform(0, 3), off=0.0009,
                  rings=2, segs=7, ragged=0.3, rng=rng, amount=1.0, core=0.6)
    _obj("mud_rim", h.v, h.f, rim, attrs={"GLASS_a": h.a}, smooth=True)
    return o


def make_debris():

    ndl = _pbr("GLASS_needle", (0.085, 0.060, 0.026), 0.55, noise=0.8, scale=700.0, rough2=0.8, rgb2=(0.060, 0.075, 0.028), wet_side=True)
    lm, new = _new_mat("GLASS_leaf")
    if new:                                                      # a wet leaf on glass, seen against the light: it glows a little
        nt = lm.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.15, 0.095, 0.028, 1.0)
        b.inputs["Roughness"].default_value = 0.35
        tl = nt.nodes.new("ShaderNodeBsdfTranslucent")
        tl.inputs["Color"].default_value = (0.115, 0.066, 0.016, 1.0)       # a sodden October leaf: brown, hardly yellow
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 260.0
        nz.inputs["Detail"].default_value = 5.0
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs[1].default_value, mr.inputs[2].default_value, mr.inputs[3].default_value, mr.inputs[4].default_value = 0.35, 0.7, 0.15, 0.55
        nt.links.new(nz.outputs["Fac"], mr.inputs[0])
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(mr.outputs[0], mix.inputs[0])
        nt.links.new(b.outputs[0], mix.inputs[1])
        nt.links.new(tl.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])

        bl = nt.nodes.new("ShaderNodeTexNoise")
        bl.inputs["Scale"].default_value = 85.0
        bl.inputs["Detail"].default_value = 6.0
        bl.inputs["Roughness"].default_value = 0.7
        nt.links.new(tc.outputs["Object"], bl.inputs["Vector"])
        br = nt.nodes.new("ShaderNodeMapRange")
        br.inputs[1].default_value, br.inputs[2].default_value = 0.38, 0.66
        nt.links.new(bl.outputs["Fac"], br.inputs[0])
        for sock, dark in ((b.inputs["Base Color"], (0.045, 0.030, 0.014, 1.0)), (tl.inputs["Color"], (0.036, 0.020, 0.007, 1.0))):
            cm = nt.nodes.new("ShaderNodeMix")
            cm.data_type = 'RGBA'
            cm.inputs[6].default_value = tuple(sock.default_value)
            cm.inputs[7].default_value = dark
            nt.links.new(br.outputs[0], cm.inputs[0])
            nt.links.new(cm.outputs[2], sock)
    vein = _pbr("GLASS_leaf_vein", (0.030, 0.019, 0.009), 0.6, noise=0.5, scale=900.0, rough2=0.85, rgb2=(0.07, 0.045, 0.02))
    bank = _film("GLASS_stroke_bank", (0.40, 0.31, 0.21), 0.8, tex="speck", scale=520.0, lo=0.06, hi=0.26, rough=0.8)
    _see_through(1)
    rng = np.random.default_rng(SEED + 22)

    def at(r, sgn, off):                                         # a place `off` metres beyond the stroke's end line, r from the spindle
        a = sgn * (W.WIPER_HALF + off / max(r, 0.05))
        return PIVOT[0] - r * math.sin(a), PIVOT[1] + r * math.cos(a), a

    g, lf, fb = Geo(), Geo(), Geo()
    for sgn in (1.0, -1.0):
        # the line of silt: a strip along the end line, thickest right at it
        rs = np.linspace(BLADE_NEAR + 0.03, BLADE_FAR + 0.004, 60)
        much = np.clip(0.25 + 0.75 * (rs - rs[0]) / (rs[-1] - rs[0]), 0, 1) * (0.65 + 0.35 * np.convolve(np.pad(rng.random(60), 3, mode='edge'), np.ones(7) / 7.0, 'valid') * 1.6)
        V, A = [], []
        for r, mu in zip(rs, much):
            for off, k in ((-0.0015, 0.0), (0.0012, 1.0), (0.0050, 0.55), (0.0115, 0.0)):
                x, y, _a = at(r, sgn, off)
                V.append((x, y, float(zs(x)) + 0.0010))
                A.append(float(min(1.0, mu * k)))
        F = [(4 * i + j, 4 * i + j + 1, 4 * (i + 1) + j + 1, 4 * (i + 1) + j) for i in range(len(rs) - 1) for j in range(3)]
        fb.add(V, F, 0, A)
        # needles
        n = 0
        while n < N_NEEDLES // 2:
            r = BLADE_NEAR + 0.05 + (BLADE_FAR - BLADE_NEAR - 0.03) * rng.random() ** 0.55      # more of them far out
            off = 0.0012 + abs(rng.normal(0, 0.0065))
            x, y, a = at(r, sgn, off)
            if not inside_pane(x, y, FRIT_W + 0.004) or y < FRIT_FOOT + 0.003:
                continue
            along = math.atan2(math.cos(a), -math.sin(a))        # the direction of the blade's line here
            rot = along + (rng.normal(0, 0.16) if rng.random() < 0.78 else rng.uniform(0, math.pi))
            L, wd = rng.uniform(0.008, 0.017), rng.uniform(0.0007, 0.0011)
            bend = rng.normal(0, 0.10)
            pts = []
            for k in range(5):
                t = k / 4.0 - 0.5
                px, py = t * L, bend * L * (0.25 - t * t)
                pts.append((x + px * math.cos(rot) - py * math.sin(rot), y + px * math.sin(rot) + py * math.cos(rot), wd * (1.0 - 0.75 * abs(2 * t) ** 2.5)))
            V = []
            for (qx, qy, w_) in pts:
                V += [(qx - w_ * 0.5 * -math.sin(rot), qy - w_ * 0.5 * math.cos(rot), float(zs(qx)) + 0.0012),
                      (qx + w_ * 0.5 * -math.sin(rot), qy + w_ * 0.5 * math.cos(rot), float(zs(qx)) + 0.0012)]
            g.add(V, [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(4)], 0)
            n += 1
        # grit: grains caught in the silt
        for _ in range(N_GRAINS // 2):
            r = BLADE_NEAR + 0.04 + (BLADE_FAR - BLADE_NEAR - 0.03) * rng.random() ** 0.7
            x, y, a = at(r, sgn, 0.0008 + abs(rng.normal(0, 0.004)))
            if not inside_pane(x, y, FRIT_W + 0.003) or y < FRIT_FOOT + 0.002:
                continue
            rad = rng.uniform(0.0003, 0.0008)
            ang = np.sort(rng.uniform(0, 2 * math.pi, 5))
            g.add([(x + rad * math.cos(t_) * rng.uniform(0.7, 1.2), y + rad * math.sin(t_) * rng.uniform(0.7, 1.2), float(zs(x)) + 0.0012) for t_ in ang], [tuple(range(5))], 0)
    # the leaf: a torn half of a birch leaf at the outer end of the line on the car's right, a scrap on the left
    for (sgn, r, off, size, rot, torn) in ((1.0, 0.535, 0.012, 0.021, 0.7, 0.55), (-1.0, 0.47, 0.007, 0.011, 2.3, 0.3))[:N_LEAVES]:
        x, y, _a = at(r, sgn, off)
        segs = 54
        V = [(x, y, float(zs(x)) + 0.0013)]
        tear = np.repeat(rng.random(segs // 3 + 1), 3)[:segs]    # the torn side breaks in a few straight runs, not tooth by tooth
        for k in range(segs):
            t = 2 * math.pi * k / segs
            rad = size * (0.55 + 0.45 * abs(math.cos(t / 2.0))) * (1.0 + 0.045 * math.sin(23 * t) + 0.03 * math.sin(7 * t + 1.0) + 0.02 * rng.standard_normal())   # pointed at one end, doubly toothed
            if math.sin(t) < -0.2:
                rad *= torn + 0.25 * tear[k]                     # the torn side
            px, py = rad * math.cos(t), rad * 0.72 * math.sin(t)
            qx, qy = x + px * math.cos(rot) - py * math.sin(rot), y + px * math.sin(rot) + py * math.cos(rot)
            V.append((qx, qy, float(zs(qx)) + 0.0013))
        lf.add(V, [(0, 1 + k, 1 + (k + 1) % segs) for k in range(segs)], 0)

        def rib(p0, p1, w0, w1, bend=0.0):
            n_ = 5
            pts = []
            for i in range(n_ + 1):
                u = i / n_
                bx, by = p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u
                ox, oy = -(p1[1] - p0[1]), (p1[0] - p0[0])
                bx, by = bx + ox * bend * u * (1 - u) * 4 * 0.25, by + oy * bend * u * (1 - u) * 4 * 0.25
                pts.append((bx, by, w0 + (w1 - w0) * u))
            Vr = []
            for i, (bx, by, w_) in enumerate(pts):
                j = min(i, n_ - 1)
                tx, ty = pts[j + 1][0] - pts[j][0], pts[j + 1][1] - pts[j][1]
                L_ = math.hypot(tx, ty) or 1.0
                nx_, ny_ = -ty / L_, tx / L_
                for sg in (-0.5, 0.5):
                    qx, qy = x + (bx + nx_ * w_ * sg) * math.cos(rot) - (by + ny_ * w_ * sg) * math.sin(rot), y + (bx + nx_ * w_ * sg) * math.sin(rot) + (by + ny_ * w_ * sg) * math.cos(rot)
                    Vr.append((qx, qy, float(zs(qx)) + 0.00145))
            lf.add(Vr, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n_)], 1)
        rib((-size * 0.50, 0.0), (size * 0.93, 0.0), size * 0.045, size * 0.012, rng.normal(0, 0.05))
        for iv in range(6):
            u = -0.30 + 0.19 * iv + rng.normal(0, 0.02)
            for sg in ((1.0,) if torn < 0.5 or iv % 2 else (1.0, -1.0)):
                reach = (0.42 if sg > 0 else 0.42 * torn) * (1.0 - 0.12 * iv)
                rib((size * u, 0.0), (size * (u + 0.30), sg * size * reach), size * 0.020, size * 0.006, sg * rng.normal(0.1, 0.05))
    _obj("stroke_bank", fb.v, fb.f, bank, attrs={"GLASS_a": fb.a}, smooth=True)
    if lf.v:
        _obj("leaf", lf.v, lf.f, [lm, vein], slots=lf.s, smooth=True)
    return g.make("debris", ndl)


def make_sticker():
    """The scrutineering sticker inside, top right as the driver sees it (its back is what the cabin sees), one
    corner lifting; and the glue ghosts of two passes that were pulled off beside it."""
    m, new = _new_mat("GLASS_sticker")
    if new:
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 0.7
        b.inputs["Subsurface Weight"].default_value = 0.0
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 55.0
        nz.inputs["Detail"].default_value = 4.0
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        att = nt.nodes.new("ShaderNodeAttribute")
        att.attribute_name = "GLASS_a"                           # the print showing through the paper from its face
        mixc = nt.nodes.new("ShaderNodeMix")
        mixc.data_type = 'RGBA'
        mixc.inputs[6].default_value = (0.50, 0.49, 0.44, 1.0)
        mixc.inputs[7].default_value = (0.19, 0.24, 0.30, 1.0)
        nt.links.new(att.outputs["Fac"], mixc.inputs[0])
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = 'RGBA'
        mul.blend_type = 'MULTIPLY'
        mul.inputs[0].default_value = 0.35
        nt.links.new(mixc.outputs[2], mul.inputs[6])
        nt.links.new(nz.outputs["Color"], mul.inputs[7])
        nt.links.new(mul.outputs[2], b.inputs["Base Color"])
    cx, cy, w, h = -0.435, LEN - BAND_H - 0.066, 0.078, 0.056
    nx, ny = 26, 18
    V, A, F = [], [], []
    rc = 0.006
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            px, py = (u - 0.5) * w, (v - 0.5) * h
            ex, ey = max(0.0, abs(px) - (w / 2 - rc)), max(0.0, abs(py) - (h / 2 - rc))       # rounded corners
            if ex > 0 and ey > 0:
                d = math.hypot(ex, ey)
                if d > rc:
                    px -= math.copysign(ex * (1 - rc / d), px)
                    py -= math.copysign(ey * (1 - rc / d), py)
            lift = max(0.0, (u - 0.72) / 0.28) * max(0.0, (0.30 - v) / 0.30)                  # the lower corner towards the pillar peels
            ca, sa = math.cos(-0.035), math.sin(-0.035)                                       # stuck on slightly crooked
            x, y = cx + px * ca - py * sa, cy + px * sa + py * ca
            V.append((x, y, float(zs(x)) - 0.0011 - 0.012 * lift ** 1.6))
            band = 1.0 if 0.70 < v < 0.90 else 0.0                                            # a header bar
            box = 1.0 if (0.12 < v < 0.58 and 0.08 < u < 0.42 and (abs(u - 0.08) < 0.03 or abs(u - 0.42) < 0.03 or abs(v - 0.12) < 0.04 or abs(v - 0.58) < 0.04)) else 0.0
            lines = 1.0 if (0.52 < u < 0.92 and (abs(v - 0.2) < 0.03 or abs(v - 0.35) < 0.03 or abs(v - 0.5) < 0.03)) else 0.0
            A.append(0.75 * band + 0.55 * box + 0.45 * lines)
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            F.append((a, a + nx + 1, a + nx + 2, a + 1))
    o = _obj("sticker", V, F, m, attrs={"GLASS_a": A}, smooth=True)

    gm = _film("GLASS_glue", (0.62, 0.60, 0.52), 0.8, tex="cloud", scale=900.0, lo=0.25, hi=0.7, rough=0.8)
    _see_through(1)
    g = Geo()
    rng = np.random.default_rng(SEED + 7)
    for (gx_, gy_, gw, gh, rot) in ((-0.335, LEN - BAND_H - 0.052, 0.062, 0.040, 0.05), (-0.545, LEN - BAND_H - 0.118, 0.050, 0.050, -0.09))[:N_GHOSTS]:
        n2 = 14
        V, A, F = [], [], []
        for j in range(n2 + 1):
            for i in range(n2 + 1):
                u, v = i / n2, j / n2
                px, py = (u - 0.5) * gw, (v - 0.5) * gh
                x, y = gx_ + px * math.cos(rot) - py * math.sin(rot), gy_ + px * math.sin(rot) + py * math.cos(rot)
                e = min(u, 1 - u) * gw, min(v, 1 - v) * gh
                d = min(e)
                rim = math.exp(-((d - 0.004) / 0.0028) ** 2)
                V.append((x, y, float(zs(x)) - 0.0008))
                A.append(0.0 if d <= 0 else min(1.0, rim * rng.uniform(0.5, 1.0) + 0.10))
        for j in range(n2):
            for i in range(n2):
                a = j * (n2 + 1) + i
                F.append((a, a + n2 + 1, a + n2 + 2, a + 1))
        g.add(V, F, 0, A)
    _obj("glue_ghosts", g.v, g.f, gm, attrs={"GLASS_a": g.a}, smooth=True)
    return o


def make_inner_marks():
    """The inner face: two smears of old wax (a cloth went round and left it), three finger marks near the driver's
    pillar, and the patch low down where the demister never quite clears the breath."""
    rng = np.random.default_rng(SEED + 8)
    wax = _film("GLASS_wax", (0.92, 0.92, 0.88), 0.55, tex="streak", scale=38.0, stretch=(1.0, 9.0, 1.0), lo=0.38, hi=0.72, rough=0.35)
    g = Geo()
    for (x, y, rx, ry, rot) in ((-0.20, 0.40, 0.17, 0.045, 0.42), (0.36, 0.52, 0.12, 0.035, -0.30))[:N_WAX]:
        patch(g, x, y, rx, ry, rot, off=-0.0007, rings=7, segs=28, ragged=0.22, rng=rng, core=0.25)
    _obj("wax", g.v, g.f, wax, attrs={"GLASS_a": g.a}, smooth=True)
    pr = _film("GLASS_print", (0.93, 0.93, 0.90), 0.7, tex="cloud", scale=1800.0, stretch=(1.0, 0.25, 1.0), lo=0.40, hi=0.60, rough=0.45)
    g = Geo()
    for (x, y, rot) in ((0.565, 0.335, 0.5), (0.548, 0.362, 0.75), (0.588, 0.300, 0.2))[:N_PRINTS]:
        patch(g, x, y, 0.0075, 0.0105, rot, off=-0.0007, rings=4, segs=14, ragged=0.12, rng=rng, core=0.45)
        patch(g, x - 0.004, y - 0.012, 0.006, 0.012, rot + 0.2, off=-0.0007, rings=3, segs=12, ragged=0.2, rng=rng, amount=0.4, core=0.2)   # dragged
    _obj("prints", g.v, g.f, pr, attrs={"GLASS_a": g.a}, smooth=True)
    hz = _film("GLASS_haze", (0.95, 0.96, 0.96), 0.75 if base.wet() else 0.25, tex="cloud", scale=7.0, lo=0.2, hi=0.8, rough=0.55)
    g = Geo()
    patch(g, 0.20, 0.070, 0.33, 0.085, 0.03, off=-0.0007, rings=8, segs=36, ragged=0.18, rng=rng, core=0.15)
    patch(g, -0.36, 0.060, 0.17, 0.060, -0.04, off=-0.0009, rings=6, segs=28, ragged=0.2, rng=rng, amount=0.6, core=0.15)


    patch(g, -0.615, 0.075, 0.150, 0.125, 0.25, off=-0.0011, rings=8, segs=30, ragged=0.2, rng=rng, amount=0.62, core=0.12)
    patch(g, 0.625, 0.070, 0.135, 0.110, -0.2, off=-0.0011, rings=8, segs=30, ragged=0.2, rng=rng, amount=0.5, core=0.12)
    _obj("haze", g.v, g.f, hz, attrs={"GLASS_a": g.a}, smooth=True)
    _see_through(2)


def make_inner_film():
    """The inner face is never clean: a thin film of breath, dust and plasticiser over all of it, wiped now and then
    with a glove in curved passes (thinner where the hand went), thick along the foot of the glass and in the
    corners where no hand reaches."""
    mat = _film("GLASS_inner_film", (0.95, 0.95, 0.93), 1.0, tex="streak", scale=11.0, stretch=(1.0, 3.5, 1.0), lo=0.2, hi=0.9, rough=0.42)
    _see_through(1)
    P, quads = _layer_mesh(nx=90, ny=46, inset=FRIT_W * 0.5)
    x, y = P[:, 0], P[:, 1]
    edge = np.minimum(np.minimum(y, LEN - y), half_w(y) - np.abs(x))
    corner = np.exp(-edge / 0.045)
    foot = np.exp(-y / 0.09)
    # two passes of a gloved hand from the driver's seat: arcs about the driver's shoulder
    r = np.hypot(x - 0.42, y + 0.55)
    wiped = np.exp(-((r - 0.88) / 0.07) ** 2) + 0.7 * np.exp(-((r - 1.07) / 0.06) ** 2)
    a = 0.055 + 0.16 * corner + 0.10 * foot
    a *= 1.0 - 0.6 * np.clip(wiped, 0, 1) * (x > -0.25)
    V = [(px, py, float(zs(px)) - 0.0016) for px, py in P]
    return _obj("inner_film", V, quads, mat, attrs={"GLASS_a": np.clip(a, 0, 1)}, smooth=True)


def _layer_mesh(nx=150, ny=76, inset=0.004):
    xs = []
    for j in range(ny + 1):
        y = inset + (LEN - 2 * inset) * j / ny
        for i in range(nx + 1):
            xs.append(((2.0 * i / nx - 1.0) * (float(half_w(y)) - inset), y))
    P = np.array(xs)
    quads = np.array([(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)])
    return P, quads


def make_ford_dirt():
    """Rain only. What the ford's brown water leaves where no blade comes: a speckled film of silt outside the arc,
    thick along the arc's rim where the blade pushed it. It is not there before the `wash` of the data; the amount
    is a keyed value in the material (it lives in the file), and the rain thins it again slowly."""
    try:
        D = _data()
        washes = [float(e["t"]) for e in D.events("wash")]
    except Exception as e:
        print("GLASS ford dirt: no data (%s)" % e)
        washes = []
    if not washes:
        return None
    key = [(1, 0.0)]
    for t in washes:
        f = t * W.FPS + 1.0
        key += [(f, key[-1][1]), (f + 5, 1.0), (f + 60, 0.85), (f + 330, 0.55)]
    key = [(f, v) for f, v in key if f <= W.FRAMES + 2]
    mat = _film("GLASS_ford_dirt", (0.42, 0.31, 0.19), 1.0, tex="speck", scale=300.0, lo=0.05, hi=0.24, rough=0.85, key=key)
    _see_through(1)
    P, quads = _layer_mesh()
    x, y = P[:, 0], P[:, 1]
    sw = swept(x, y, 0.010)
    r, ang = sweep_r_ang(x, y)
    rim = np.exp(-((r - BLADE_FAR - 0.012) / 0.013) ** 2) * np.clip((W.WIPER_HALF + 0.05 - np.abs(ang)) / 0.05, 0, 1)   # the heap along the arc
    rim += np.exp(-(((np.abs(ang) - W.WIPER_HALF) * r - 0.012) / 0.013) ** 2) * np.clip((r - BLADE_NEAR) / 0.02, 0, 1) * np.clip((BLADE_FAR + 0.01 - r) / 0.02, 0, 1)
    rng = np.random.default_rng(SEED + 9)
    low = np.clip(1.0 - y / 0.45, 0.0, 1.0)                      # it came from below: more of it low down and at the sides
    a = (1.0 - sw) * (0.30 + 0.45 * low + 0.25 * (np.abs(x) / WB) ** 2) + 0.9 * rim * (1.0 - sw)
    a *= np.where(y > LEN - BAND_H, 0.0, 1.0)
    a = np.clip(a, 0.0, 1.0)
    keep = a[quads].max(axis=1) > 0.004
    used = np.unique(quads[keep])
    remap = -np.ones(len(P), int)
    remap[used] = np.arange(len(used))
    V = [(P[i, 0], P[i, 1], float(zs(P[i, 0])) + 0.0010) for i in used]
    return _obj("ford_dirt", V, remap[quads[keep]], mat, attrs={"GLASS_a": a[used]}, smooth=True)


def make_unswept_film():
    """Rain only. Where no blade comes the glass keeps its film of road dirt and water: the view through the corners
    and the band under the sun-band is a little blurred and drawn into upward streaks by the air, and the rim of the
    arc is a clean line against it (ref/img glass_swept_sector_vs_unswept_film..., glass_unswept_sector_arc_edge...)."""
    mat = _film("GLASS_unswept_film", (0.88, 0.90, 0.88), 0.36, tex="streak", scale=24.0, stretch=(7.0, 1.0, 1.0), lo=0.3, hi=0.85, rough=0.12)
    _see_through(1)
    P, quads = _layer_mesh()
    x, y = P[:, 0], P[:, 1]
    sw = swept(x, y, 0.010)
    a = (1.0 - sw) * np.clip((LEN - BAND_H + 0.004 - y) / 0.01, 0.0, 1.0)
    keep = a[quads].max(axis=1) > 0.004
    used = np.unique(quads[keep])
    remap = -np.ones(len(P), int)
    remap[used] = np.arange(len(used))
    V = [(P[i, 0], P[i, 1], float(zs(P[i, 0])) + 0.0016) for i in used]
    return _obj("unswept_film", V, remap[quads[keep]], mat, attrs={"GLASS_a": a[used]}, smooth=True)


def make_road_film():

    key = None
    try:                                                         # the ford's sheet washes most of it off and leaves its own silt (GLASS_ford_dirt,
        washes = sorted(float(e["t"]) for e in _data().events("wash"))   # the kit's film): after the first wash a third of it stays
        if washes:
            f = washes[0] * W.FPS + 1.0
            key = [(1, ROAD_FILM), (f, ROAD_FILM), (f + 9, 0.35 * ROAD_FILM)]
    except Exception as e:
        print("GLASS road film: no data (%s): it stays as it is all the take" % e)
    mat = _film("GLASS_road_film", (0.52, 0.45, 0.36), ROAD_FILM, tex="cloud", scale=46.0, stretch=(1.0, 0.45, 1.0), lo=0.22, hi=0.78, rough=0.55, key=key)
    _see_through(1)
    P, quads = _layer_mesh()
    x, y = P[:, 0], P[:, 1]
    sw = swept(x, y, 0.012)
    r, ang = sweep_r_ang(x, y)
    rim = np.exp(-((r - BLADE_FAR - 0.010) / 0.012) ** 2) * np.clip((W.WIPER_HALF + 0.05 - np.abs(ang)) / 0.05, 0, 1)
    low = np.clip(1.0 - y / 0.40, 0.0, 1.0)
    a = (1.0 - sw) * (0.42 + 0.33 * low + 0.25 * (np.abs(x) / WB) ** 2) + 0.55 * rim * (1.0 - sw)
    a = np.clip(a, 0.0, 1.0)
    keep = a[quads].max(axis=1) > 0.004
    used = np.unique(quads[keep])
    remap = -np.ones(len(P), int)
    remap[used] = np.arange(len(used))
    V = [(P[i, 0], P[i, 1], float(zs(P[i, 0])) + 0.0013) for i in used]
    return _obj("road_film", V, remap[quads[keep]], mat, attrs={"GLASS_a": a[used]}, smooth=True)


def make_dust():
    """Dry only. Road dust on the outer face: a veil outside the arc, thinner inside it and drawn into fine arcs by
    the dry blade, a line of it where the blade turns and where it parks."""
    m = _film("GLASS_dust", (0.86, 0.82, 0.74), 1.0, tex="cloud", scale=26.0, lo=0.15, hi=0.85, rough=0.8)
    nt = m.node_tree
    if "GLASS_arcs" not in nt.nodes:                             # fine arcs: a noise of the distance from the spindle
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sub = nt.nodes.new("ShaderNodeVectorMath")
        sub.operation = 'DISTANCE'
        sub.inputs[1].default_value = (PIVOT[0], PIVOT[1], 0.0)
        nt.links.new(tc.outputs["Object"], sub.inputs[0])
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.name = "GLASS_arcs"
        nz.noise_dimensions = '1D'
        nz.inputs["Scale"].default_value = 240.0
        nz.inputs["Detail"].default_value = 4.0
        nt.links.new(sub.outputs["Value"], nz.inputs["W"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs[1].default_value, mr.inputs[2].default_value, mr.inputs[3].default_value, mr.inputs[4].default_value = 0.3, 0.75, 0.25, 1.6
        nt.links.new(nz.outputs["Fac"], mr.inputs[0])
        b = nt.nodes.new("ShaderNodeAttribute")
        b.attribute_name = "GLASS_b"                             # 1 inside the arc
        mixf = nt.nodes.new("ShaderNodeMix")
        mixf.inputs[2].default_value = 1.0
        nt.links.new(b.outputs["Fac"], mixf.inputs[0])
        nt.links.new(mr.outputs[0], mixf.inputs[3])
        amt = nt.nodes["GLASS_amount"]
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = 'MULTIPLY'
        tgt = amt.outputs[0].links[0].to_socket
        nt.links.new(amt.outputs[0], mul.inputs[0])
        nt.links.new(mixf.outputs[0], mul.inputs[1])
        nt.links.new(mul.outputs[0], tgt)
        # lines of dust finer than any mesh, in the shader: the rim of the arc, where the blade's tip heaps it up, and
        # the streak the nicked rubber never wipes
        c = nt.nodes.new("ShaderNodeAttribute")
        c.attribute_name = "GLASS_c"                             # 1 between the two ends of the stroke
        fac = nt.nodes["GLASS_fac"]
        mixsh = fac.outputs[0].links[0].to_socket
        last = fac.outputs[0]
        for at, wide, much in ((BLADE_FAR + 0.0035, 0.0045, 0.22), (STREAK_AT, 0.0030, 0.30)):
            off = nt.nodes.new("ShaderNodeMath")
            off.operation = 'SUBTRACT'
            off.inputs[1].default_value = at
            nt.links.new(sub.outputs["Value"], off.inputs[0])
            ab = nt.nodes.new("ShaderNodeMath")
            ab.operation = 'ABSOLUTE'
            nt.links.new(off.outputs[0], ab.inputs[0])
            ln = nt.nodes.new("ShaderNodeMapRange")
            ln.inputs[1].default_value, ln.inputs[2].default_value, ln.inputs[3].default_value, ln.inputs[4].default_value = 0.0, wide, much, 0.0
            nt.links.new(ab.outputs[0], ln.inputs[0])
            lm = nt.nodes.new("ShaderNodeMath")
            lm.operation = 'MULTIPLY'
            nt.links.new(ln.outputs[0], lm.inputs[0])
            nt.links.new(c.outputs["Fac"], lm.inputs[1])
            add = nt.nodes.new("ShaderNodeMath")
            add.operation = 'ADD'
            add.use_clamp = True
            nt.links.new(last, add.inputs[0])
            nt.links.new(lm.outputs[0], add.inputs[1])
            last = add.outputs[0]
        nt.links.new(last, mixsh)
    _see_through(1)
    P, quads = _layer_mesh()
    x, y = P[:, 0], P[:, 1]
    sw = swept(x, y, 0.008)
    r, ang = sweep_r_ang(x, y)
    # where the blade turns and where it parks the dust lies in a soft band (wide enough for this mesh to carry it)
    ends = np.exp(-(((ang - W.WIPER_HALF) * r - 0.012) / 0.014) ** 2) + 0.6 * np.exp(-(((ang + W.WIPER_HALF) * r + 0.012) / 0.014) ** 2)
    ends *= np.clip((r - BLADE_NEAR) / 0.02, 0, 1) * np.clip((BLADE_FAR - r) / 0.02, 0, 1)
    low = np.clip(1.0 - y / 0.30, 0.0, 1.0)
    a = 0.42 + 0.25 * low + 0.15 * (np.abs(x) / WB) ** 2
    a = a * (1.0 - 0.70 * sw) + 0.25 * np.clip(ends, 0, 1)
    a *= np.clip((LEN - BAND_H - y) / 0.01, 0.0, 1.0)
    c = np.clip((W.WIPER_HALF + 0.03 - np.abs(ang)) / 0.05, 0.0, 1.0)
    V = [(px, py, float(zs(px)) + 0.0010) for px, py in P]
    return _obj("dust", V, quads, m, attrs={"GLASS_a": np.clip(a, 0, 1), "GLASS_b": sw, "GLASS_c": c}, smooth=True)


# ================================================================== the water
def _data():
    import channels
    return channels.load(os.path.join(OUT, "data"))


def _frames_wanted():
    """The frames this build will render: (first, last). A check render of one frame (--frame N) gets that frame's
    water only (the build is then seconds, not minutes, and light); everything else gets the whole take."""
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--frame" in a and "--save" not in a:
        try:
            n = int(float(a[a.index("--frame") + 1]))
            return max(1, n - 1), min(W.FRAMES, n + 1)
        except (ValueError, IndexError):
            pass
    return 1, W.FRAMES


def water_drops(pane):
    """The simulation of the pane's water over the whole take (kit/wet.py, numpy): a Drops object."""
    import wet
    data = os.path.join(OUT, "data")
    named = sorted(p for p in glob.glob(os.path.join(data, "wet_*.npz")) if not p.endswith("_hits.npz"))
    if named:
        nm = os.path.basename(named[0])[4:-4]
        print("GLASS water: the data's own (%s)" % named[0])
        return wet.load(data, nm), nm
    D = _data()
    seconds = W.FRAMES / W.FPS
    tw = np.arange(0.0, seconds + 2.0 / W.FPS, 1.0 / 240.0)
    wip = np.array([float(D.at("wiper", min(t, D.t0 + (len(D["wiper"]) - 1) / D.rate))) for t in tw])
    ts = np.arange(0.0, seconds + 1.0 / W.FPS, 1.0 / 24.0)
    spd = np.array([float(D.at("speed", min(t, D.t0 + (len(D["speed"]) - 1) / D.rate))) for t in ts])
    washes = [round(float(e["t"]), 4) for e in D.events("wash")]
    with open(wet.__file__, "rb") as fp:
        wet_digest = hashlib.sha256(fp.read()).digest()
    h = hashlib.sha1()
    for part in (np.round(wip, 5).tobytes(), np.round(spd, 3).tobytes(), repr(washes).encode(), repr((sorted(WASH.items()), sorted(WASH_2.items()), WASH_2_AFTER)).encode(),
                 repr((RAIN_MM_H, WATER_SEED, WARM_S, SURFACE, FAN, MIN_MM, BLADE_NEAR, BLADE_FAR, STREAK_AT, STREAK_GAP, BOW, PIVOT, WB, WT, LEN)).encode(),
                 repr((CONTACT_DEG, SLIDE_MM, FILM, tuple(BEAD_LIFE))).encode(),
                 wet_digest):
        h.update(part)
    key = "glass_" + h.hexdigest()[:12]
    cache = os.path.join(OUT, "wet", "cache")
    if os.path.isfile(os.path.join(cache, "wet_%s.npz" % key)):
        try:
            d = wet.load(cache, key)
            print("GLASS water: from %s/wet_%s.npz" % (cache, key))
            return d, None
        except Exception as e:
            print("GLASS water: the kept simulation could not be read (%s); made again" % e)
    M_rest = np.array(base.car_rest() @ PANE_M)
    tri_p, tri_n, tri_uv = wet._triangles(pane, None)
    up = np.linalg.inv(M_rest[:3, :3]) @ np.array([0.0, 0.0, 1.0])
    chart = wet.chart_mesh(tri_p, tri_n, None, up=up, outside=1.0)
    p0 = np.array([PIVOT[0], PIVOT[1], 0.0])
    c0 = chart.xy(p0[None])[0]
    c_up = chart.xy((p0 + np.array([0.0, 0.1, 0.0]))[None])[0] - c0
    c_rt = chart.xy((p0 + np.array([-0.1, 0.0, 0.0]))[None])[0] - c0          # towards the car's right: positive `wiper`
    vec = np.cos(wip)[:, None] * c_up[None] + np.sin(wip)[:, None] * c_rt[None]
    ang = np.unwrap(np.arctan2(vec[:, 1], vec[:, 0]))
    sweeps = []
    for near, far in ((BLADE_NEAR, STREAK_AT - STREAK_GAP / 2), (STREAK_AT + STREAK_GAP / 2, BLADE_FAR)):
        sweeps.append(dict(wet.sweep_arc(tuple(c0), (near, far), ang, rate=240.0), width=0.008))
    fwd = M_rest[:3, :3] @ np.linalg.inv(np.array(PANE_M)[:3, :3]) @ np.array([1.0, 0.0, 0.0])   # the car's +X in the world
    vm = float(spd.mean())
    wind = -(spd - vm)[:, None] * fwd[None, :]
    splashes = [dict(WASH, t=t) for t in washes if 0.0 <= t < seconds]
    splashes += [dict(WASH_2, t=t + WASH_2_AFTER) for t in washes if 0.0 <= t + WASH_2_AFTER < seconds]
    sits = dict(surface=SURFACE) if SURFACE else dict(contact_deg=CONTACT_DEG, slide_mm=SLIDE_MM, film=FILM)
    d = wet.simulate(chart, seconds, rain_mm_h=RAIN_MM_H, seed=WATER_SEED, fps=W.FPS, motion=M_rest, speed=tuple(fwd * vm), wind=wind,
                     wind_rate=24.0, sweeps=sweeps, splashes=splashes, fan=FAN, warm=WARM_S, min_mm=MIN_MM, bead_life=tuple(BEAD_LIFE), **sits)
    d.t0 = 0.0
    try:
        wet.save(d, cache, key)
        print("GLASS water: kept as %s/wet_%s.npz" % (cache, key))
    except Exception as e:
        print("GLASS water: could not be kept (%s): the next build makes it again" % e)
    return d, None


def soften_water():
    """The kit's water materials of this pane, set as the constants at the top say. Values in the file, no Python
    at render time. Each material is done once (the mark GLASS_soft); returns how many were done.
      the drops' material: DROP_ROUGH and DROP_TINT on every piece that is a lens (a drop, a bead, what a blade
        lets go); the lines a blade leaves and the sheet of a wash stay as the kit made them, clear (a ribbon some
        hundredths of a millimetre thick bends the view a little and whitens nothing: made rough it reads as a
        scratch, which the first test showed as arcs all over the fan). The piece's kind is the kit's own
        attribute wet_kind.
      the runs' material: RUN_IOR (the drawn tube bends as little as the thin film it stands for); nothing else.
      the skin's specks: SPECK_ROUGH, SPECK_IOR, SPECK_TINT."""
    TRACK, SHEET = 5.0, 3.0                                      # kit/wet.py: the kinds "track" and "sheet"
    done = 0
    for m in bpy.data.materials:
        if m.node_tree is None:
            continue
        nt = m.node_tree
        if m.get("GLASS_soft"):                                          # done before: only the numbers are set again
            for n in nt.nodes:
                if n.name == "GLASS_drop_rough_by":
                    n.inputs[1].default_value = DROP_ROUGH
                elif n.name == "GLASS_drop_tint":
                    n.inputs[7].default_value = (*DROP_TINT, 1.0)
                elif n.name == "GLASS_run":
                    n.inputs["IOR"].default_value = RUN_IOR
                elif n.name == "GLASS_speck":
                    n.inputs["Roughness"].default_value = max(n.inputs["Roughness"].default_value, SPECK_ROUGH)
                    n.inputs["IOR"].default_value = SPECK_IOR
                    n.inputs["Color"].default_value = (*SPECK_TINT, 1.0)
            continue
        if m.name.startswith(WATER + "_run_water"):
            p = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if p is None:
                continue
            p.name = p.label = "GLASS_run"
            p.inputs["IOR"].default_value = RUN_IOR
        elif m.name.startswith(WATER + "_water"):
            p = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            src = next((n for n in nt.nodes if n.type == 'ATTRIBUTE' and n.attribute_name == 'wet_rough'), None)
            if p is None or src is None:
                continue

            def mth(op, a, b, c=None, clamp=False):
                n = nt.nodes.new("ShaderNodeMath")
                n.operation, n.use_clamp = op, clamp
                for i, v in enumerate((a, b, c)):
                    if v is None:
                        continue
                    if isinstance(v, (int, float)):
                        n.inputs[i].default_value = v
                    else:
                        nt.links.new(v, n.inputs[i])
                return n.outputs[0]

            dn = next((n for n in nt.nodes if n.type == 'ATTRIBUTE' and n.attribute_name == 'wet_dirty'), None)
            if dn is not None and DIRT_DRAWN < 1.0:
                tos = [l.to_socket for l in dn.outputs["Fac"].links]
                dm = nt.nodes.new("ShaderNodeMath")
                dm.operation = 'MULTIPLY'
                dm.name = dm.label = "GLASS_dirt_drawn"
                nt.links.new(dn.outputs["Fac"], dm.inputs[0])
                dm.inputs[1].default_value = DIRT_DRAWN
                for t_ in tos:
                    nt.links.new(dm.outputs[0], t_)
            kind = nt.nodes.new("ShaderNodeAttribute")
            kind.name = kind.label = "GLASS_drop_kind"
            kind.attribute_type, kind.attribute_name = src.attribute_type, "wet_kind"
            k = kind.outputs["Fac"]
            lens = mth('SUBTRACT', 1.0, mth('ADD', mth('COMPARE', k, TRACK, 0.5), mth('COMPARE', k, SHEET, 0.5)), clamp=True)
            lens.node.name = lens.node.label = "GLASS_drop_is_lens"
            r = p.inputs["Roughness"]
            old = r.links[0].from_socket if r.is_linked else float(r.default_value)   # dirty water stays as murky as the kit made it
            by = mth('MULTIPLY', lens, DROP_ROUGH)
            by.node.name = by.node.label = "GLASS_drop_rough_by"
            if SHEET_ROUGH > 0.0:
                by = mth('MAXIMUM', by, mth('MULTIPLY', mth('COMPARE', k, SHEET, 0.5), SHEET_ROUGH))
            mx = mth('MAXIMUM', old, by)
            mx.node.name = mx.node.label = "GLASS_drop_rough"
            nt.links.new(mx, r)
            c = p.inputs["Base Color"]
            mul = nt.nodes.new("ShaderNodeMix")
            mul.name = mul.label = "GLASS_drop_tint"
            mul.data_type, mul.blend_type = 'RGBA', 'MULTIPLY'
            nt.links.new(lens, mul.inputs[0])
            if c.is_linked:
                nt.links.new(c.links[0].from_socket, mul.inputs[6])
            else:
                mul.inputs[6].default_value = tuple(c.default_value)
            mul.inputs[7].default_value = (*DROP_TINT, 1.0)
            nt.links.new(mul.outputs[2], c)
            if FAN_EVERY > 1:
                outn = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
                if outn is not None and outn.inputs["Surface"].is_linked:
                    surf = outn.inputs["Surface"].links[0].from_socket
                    tc = nt.nodes.new("ShaderNodeTexCoord")
                    tc.name = tc.label = "GLASS_fan_place"
                    tc.object = bpy.data.objects.get("GLASS_pane")        # the pane's own frame: x to the car's left, y up the pane
                    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
                    nt.links.new(tc.outputs["Object"], sep.inputs[0])
                    dx, dy = mth('SUBTRACT', sep.outputs[0], PIVOT[0]), mth('SUBTRACT', sep.outputs[1], PIVOT[1])
                    rr = mth('SQRT', mth('ADD', mth('MULTIPLY', dx, dx), mth('MULTIPLY', dy, dy)), None)
                    an = mth('ABSOLUTE', mth('ARCTAN2', mth('MULTIPLY', dx, -1.0), dy), None)
                    fan = mth('MULTIPLY', mth('MULTIPLY', mth('GREATER_THAN', rr, BLADE_NEAR + 0.004), mth('LESS_THAN', rr, BLADE_FAR - 0.004)),
                              mth('MULTIPLY', mth('LESS_THAN', an, W.WIPER_HALF - 0.01),
                                  mth('GREATER_THAN', mth('ABSOLUTE', mth('SUBTRACT', rr, STREAK_AT), None), STREAK_GAP / 2 + 0.0025)))
                    fan.node.name = fan.node.label = "GLASS_fan_inside"
                    did = nt.nodes.new("ShaderNodeAttribute")
                    did.name = did.label = "GLASS_drop_id"
                    did.attribute_type, did.attribute_name = src.attribute_type, "wet_drop"
                    gone = mth('MULTIPLY', mth('MULTIPLY', fan, lens), mth('GREATER_THAN', mth('MODULO', did.outputs["Fac"], float(FAN_EVERY)), 0.5))
                    if TRACK_DRAWN < 1.0:
                        gone = mth('MAXIMUM', gone, mth('MULTIPLY', mth('COMPARE', k, TRACK, 0.5), 1.0 - TRACK_DRAWN))
                    gone.node.name = gone.node.label = "GLASS_fan_undrawn"
                    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                    mxs = nt.nodes.new("ShaderNodeMixShader")
                    mxs.name = mxs.label = "GLASS_fan_mix"
                    nt.links.new(gone, mxs.inputs[0])
                    nt.links.new(surf, mxs.inputs[1])
                    nt.links.new(tr.outputs[0], mxs.inputs[2])
                    nt.links.new(mxs.outputs[0], outn.inputs["Surface"])
                    _see_through(4)                                       # an undrawn lens takes two transparent bounces from a ray that passes
        elif m.name.startswith(WATER + "_film"):
            for n in nt.nodes:
                if n.type == 'BSDF_GLASS' and n.inputs["Normal"].is_linked and not n.inputs["Roughness"].is_linked:
                    n.name = n.label = "GLASS_speck"
                    n.inputs["Roughness"].default_value = max(n.inputs["Roughness"].default_value, SPECK_ROUGH)
                    n.inputs["IOR"].default_value = SPECK_IOR
                    n.inputs["Color"].default_value = (*SPECK_TINT, 1.0)
            if SPECK_PATCH is not None:
                tgt = next((n for n in nt.nodes if n.type == 'MATH' and n.operation == 'MULTIPLY' and n.inputs[0].is_linked
                            and not n.inputs[1].is_linked and abs(n.inputs[1].default_value - 0.0015 ** 2) < 2e-8), None)
                uvn = next((n for n in nt.nodes if n.type == 'ATTRIBUTE' and n.attribute_name == 'wet_uv'), None)
                if tgt is not None and uvn is not None:
                    nz = nt.nodes.new("ShaderNodeTexNoise")
                    nz.name = nz.label = "GLASS_speck_patch"
                    nz.noise_dimensions = '2D'
                    nz.inputs["Scale"].default_value = SPECK_PATCH_SCALE
                    nz.inputs["Detail"].default_value = 4.0
                    nz.inputs["Roughness"].default_value = 0.65
                    nt.links.new(uvn.outputs["Vector"], nz.inputs["Vector"])
                    pr = nt.nodes.new("ShaderNodeMapRange")
                    pr.inputs[1].default_value, pr.inputs[2].default_value = 0.36, 0.70
                    pr.inputs[3].default_value, pr.inputs[4].default_value = SPECK_PATCH
                    nt.links.new(nz.outputs["Fac"], pr.inputs[0])
                    pm = nt.nodes.new("ShaderNodeMath")
                    pm.operation = 'MULTIPLY'
                    nt.links.new(tgt.inputs[0].links[0].from_socket, pm.inputs[0])
                    nt.links.new(pr.outputs[0], pm.inputs[1])
                    nt.links.new(pm.outputs[0], tgt.inputs[0])
                else:
                    print("GLASS water: the specks' patches NOT made (the kit's skin material is not as expected)")
        else:
            continue
        m["GLASS_soft"] = 1
        done += 1
    print("GLASS water: %d materials softened (lens roughness %.2f, tint %s; run index %.2f; speck roughness %.2f, index %.2f, tint %s)"
          % (done, DROP_ROUGH, DROP_TINT, RUN_IOR, SPECK_ROUGH, SPECK_IOR, SPECK_TINT))
    return done


def water(frames=None, camera=None):

    import wet
    if not base.wet():
        return None
    pane = bpy.data.objects["GLASS_pane"]
    for n in (WATER, WATER + "_runs", WATER + "_skin"):
        o = bpy.data.objects.get(n)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    cam = camera or bpy.context.scene.camera or bpy.data.objects.get("CAM_S1")
    d, named = water_drops(pane)
    f0, f1 = frames or _frames_wanted()
    tab = os.path.join(OUT, "wet")
    os.makedirs(tab, exist_ok=True)
    res = wet.pane(WATER, pane, camera=cam, drops=d, frames=(f0, f1), table=tab, collection=_coll(), realize=True, gap=WATER_GAP)
    try:
        soften_water()
    except Exception as e:                                       # the water stays as the kit made it: said, not hidden
        print("GLASS water: NOT softened (%r)" % (e,))
    try:
        wet.save_hits(d, tab, "glass")                           # wet_glass_hits.npz: every impact of the take as arrays, for the sound
    except Exception as e:
        print("GLASS water: hits not written (%s)" % e)
    print("GLASS water: frames %d to %d, table %s" % (f0, f1, res.get("file")))
    return res


# ================================================================== build
def build():
    rain = base.wet()
    make_pane()
    make_frit()
    make_seal()
    make_sealant()
    if SUNBAND and BAND_H > 0.0:
        make_sunband()
    make_scuttle()
    make_wiper(bpy.data.objects["RIG_wiper" if rain else "RIG_wiper_park"])
    make_chips()
    make_insects()
    make_mud()
    make_debris()
    if STICKER:
        make_sticker()
    make_inner_marks()
    make_inner_film()
    if rain:
        try:
            make_blade_water(bpy.data.objects["RIG_wiper"])
        except Exception as e:                                   # a layer of its own: the pane and its water do not wait for it
            print("GLASS blade water: NOT made (%r)" % (e,))
        try:
            make_blade_smear(bpy.data.objects["RIG_wiper"])
        except Exception as e:                                   # a layer of its own
            print("GLASS blade smear: NOT made (%r)" % (e,))
        make_ford_dirt()
        make_unswept_film()
        if ROAD_FILM > 0.0:
            make_road_film()
        try:
            make_pools()
        except Exception as e:                                   # a layer of its own, like the blade's water
            print("GLASS pools: NOT made (%r)" % (e,))
        water()
    else:
        make_dust()
