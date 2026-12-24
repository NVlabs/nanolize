"""region_furni.py: FURNI, what people put beside the road of "Rain stage", at the places of world.MARKS.

build() makes, from s = 60 to s = 1080 (one function per kind of thing; counts and seeds are the constants below):
  fence()        46 leaning stakes with a net of 7 line wires and a top wire, 4 snapped and hanging, 9 slack spans with wool
  junction()     the taped-off side road at s 158: apron (concrete slab, then gravel), pipe ends in the ditch, tape on
                 stakes, flag pole, no-entry disc, weld-mesh barrier, old sign, tyre
  posts()        red marker posts (one knocked flat), red-and-white posts, black-and-white bend markers
  blocks()       the two white concrete blocks, each chipped at the corner a car met, lifting eye, rubble
  boards()       stage arrow boards and distance boards on stakes (two hung crooked on cable ties)
  timber()       the log stack at s 865 on bearers, sprayed numbers on the ends, a sign, brash
  walls()        four stretches of dry-stone wall and the two culvert parapets at the tight right
  gate()         the field gate hung low on one hinge, chained and taped; the marshal's post (chair, flask, mug,
                 aerial mast with its lead, radio case, board) and the hi-vis jacket on the gatepost
  tape runs      three more runs of barrier tape on stakes (muddy bend, wall, gate), three torn

WHAT IS LOOSE (for LIFE): every object named FURNI_loose_* has its origin at the knot or hook it hangs from and
hangs along its local -Z (identity rotation, world axes); ob["length"] is its length in metres. Swing it about
its local X and Y; nothing else of FURNI is meant to move.
They carry a small idle sway of their own (craft.sway: noise F-curve modifiers on rotation X and Y, in the file); LIFE may
add to it or clear it (ob.animation_data_clear()) before keying its own.
Weather: surfaces are made by surf() below, which reads base.wet(): soaked and filmed in rain, matt when dry; the
rainwater standing in the chair's seat is made only under base.wet(), and so are the rain rings on the apron's
standing water (material FURNI_apron, node "rain_time": two keys and a straight line beyond them, in the file).
"""
import math
import os
import sys

import bpy
import numpy as np

import base
import world as W

ID = "FURNI"
STONE_FLAT = 0.20
TAPE_TURNS = 3.5                                                      # metres of span per turn-over of a barrier tape
SEED = 41

N_FENCE_POSTS, N_SNAPPED, N_SLACK, N_REPLACED = 46, 4, 9, 3
FENCE_S, FENCE_D = (62.0, 151.6), 4.75                       # beyond the ditch (the mark's d = 4.0 lies in it)
FENCE2_S, N_FENCE2_POSTS, FENCE2_TALL = (171.5, 204.0), 13, 1.75
JUNCTION_S, SIDE_ROAD_DEG, SIDE_ROAD_LEN = 157.0, 60.0, 21.0
RED_POSTS = ((236.2, 2.75, 'flat'), (243.3, 2.6, ''), (246.6, 2.72, ''), (716.0, 2.6, ''), (1026.6, 2.45, ''))
REDWHITE_POSTS = ((396.4, -2.5), (399.2, -2.55), (402.3, -2.45))
BEND_MARKERS = (461.4, 464.6, 467.5, 470.9, 473.8, 477.2, 480.1)      # s; on the outside (right) of the muddy left
BLOCKS = ((265.8, 2.5, 0.10), (274.3, -2.6, -0.16))                   # s, d, turned by (radians)
ARROWS = ((139.5, -2.45, 90, 'yellow', True), (169.6, 2.85, 90, 'red', False), (449.0, -2.5, 180, 'yellow', True),
          (1011.3, 2.9, 0, 'yellow', False))                       # s, d, arrow's angle (0 right, 90 on, 180 left), board, on ties
DIST_BOARDS = ((872.0, -2.5, "150"), (921.0, -2.45, "100"), (969.0, -2.5, "50"))
TYRES = ((149.6, 3.15), (467.0, 3.1))
STACK = (865.4, 7.0, 8.0, 3.0, 1.65)                               # s, d, length along the road, log length, height
WALLS = ((1006.0, 1026.5, 4.7, 1.25), (1035.5, 1049.5, 4.75, 1.3), (1013.0, 1026.5, -4.9, 1.15), (1035.5, 1046.5, -4.85, 1.2))
PARAPETS = ((1027.6, 1034.4, 2.55), (1027.9, 1034.6, -2.55))
GATE = (1066.5, -4.6, 3.6)                                         # s of its middle, d, width


FENCE_S, FENCE2_S, JUNCTION_S = W.place_rows(FENCE_S), W.place_rows(FENCE2_S), W.place_rows(JUNCTION_S)
RED_POSTS, REDWHITE_POSTS, BLOCKS, ARROWS = W.place_rows(RED_POSTS), W.place_rows(REDWHITE_POSTS), W.place_rows(BLOCKS), W.place_rows(ARROWS)
BEND_MARKERS, DIST_BOARDS, TYRES = W.place_rows(BEND_MARKERS), W.place_rows(DIST_BOARDS), W.place_rows(TYRES)
STACK, GATE = W.place_rows((STACK,))[0], W.place_rows((GATE,))[0]
WALLS, PARAPETS = W.place_rows(WALLS, (0, 1)), W.place_rows(PARAPETS, (0, 1))


RED_POSTS = ((287.4, 2.3, 'flat'), (294.5, 2.1, ''), (300.6, 2.2, ''), (309.0, 2.1, ''), (434.0, -2.15, '')) + tuple(RED_POSTS[3:])
REDWHITE_POSTS = ((689.6, -2.2), (692.9, -2.3))                       # the painted timber posts: on the continuation, before the ford
BEND_MARKERS = (489.0, 499.0, 509.2)                                  # the first lies knocked flat in the grass
BLOCKS = ((324.0, 2.95, 0.10), (319.0, -3.2, -0.16))                    # set across the verge: the inner end 0.5 m (left) and 0.75 m (right) off the tarmac
ARROWS = ((792.0, 2.3, 0, 'yellow', True), (1052.0, -2.3, 180, 'red', False), (996.5, -2.3, 0, 'yellow', True)) + tuple(ARROWS[3:])
FENCE2_S, N_FENCE2_POSTS, FENCE2_TALL = (FENCE2_S[0], FENCE2_S[0] + 45.0), 17, 1.3
FENCE_TALL = 1.3


# =================================================================================================================
# THE TOOLS: a mesh builder (MB), weathered materials (surf), lettering (text)
# =================================================================================================================
from assets import ROOT as ASSET_ROOT
FONT = os.path.join(ASSET_ROOT, "fonts", "Inter", "Inter-Bold.ttf")


def srgb(r, g, b):
    """0..255 sRGB -> linear"""
    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b))


def coll():
    c = bpy.data.collections.get(ID)
    if c is None:
        c = bpy.data.collections.new(ID)
        bpy.context.scene.collection.children.link(c)
    return c


# ------------------------------------------------------------------------------------------------ matrices
def rot(axis, a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    if axis == 'x':
        m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    elif axis == 'y':
        m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    else:
        m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def tr(x=0.0, y=0.0, z=0.0):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def xf(M, pts):
    pts = np.asarray(pts, float).reshape(-1, 3)
    return pts @ M[:3, :3].T + M[:3, 3]


# ------------------------------------------------------------------------------------------------ the mesh builder
_ST = {}


def _stone_template(n=2):
    """a cube whose faces are cut n x n (n = 2: 26 points, 24 quads; n = 4: 98 points, 96 quads), in -1..1"""
    if n not in _ST:
        idx, pts, faces = {}, [], []

        def vid(p):
            if p not in idx:
                idx[p] = len(pts)
                pts.append(p)
            return idx[p]

        for ax in range(3):
            u, v = [a for a in range(3) if a != ax]
            for sg in (0, n):
                for i in range(n):
                    for j in range(n):
                        q = []
                        for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                            p = [0, 0, 0]
                            p[ax], p[u], p[v] = sg, i + du, j + dv
                            q.append(vid(tuple(p)))
                        P = np.array([pts[k] for k in q], float)
                        if np.cross(P[1] - P[0], P[2] - P[1])[ax] * (1 if sg else -1) < 0:
                            q.reverse()
                        faces.append(tuple(q))
        _ST[n] = (np.asarray(pts, float) / n * 2 - 1, faces)
    return _ST[n]


class MB:
    def __init__(self):
        self.V, self.F, self.M, self.UV, self.A, self.n = [], [], [], [], [], 0

    def add(self, verts, faces, mat=0, uv=None, attr=None):
        verts = np.asarray(verts, float).reshape(-1, 3)
        self.A.append(np.zeros(len(verts)) if attr is None else np.asarray(attr, float))
        k = self.n
        if uv is None:
            uv = np.zeros((len(verts), 2))
        per = isinstance(mat, (list, tuple, np.ndarray))
        for i, f in enumerate(faces):
            self.F.append(tuple(k + j for j in f))
            self.M.append(int(mat[i]) if per else mat)
            self.UV.extend((float(uv[j][0]), float(uv[j][1])) for j in f)
        self.V.append(verts)
        self.n += len(verts)

    def box(self, M, sx, sy, sz, mat=0, z0=0.0, taper=1.0):
        """a box on its foot: x and y centred, z from z0 to z0 + sz, placed by the 4x4 M; uv = (x + y, z)"""
        x, y = sx / 2, sy / 2
        t = taper
        v = np.array([(-x, -y, z0), (x, -y, z0), (x, y, z0), (-x, y, z0),
                      (-x * t, -y * t, z0 + sz), (x * t, -y * t, z0 + sz), (x * t, y * t, z0 + sz), (-x * t, y * t, z0 + sz)])
        uv = np.stack([v[:, 0] + v[:, 1], v[:, 2]], 1)
        self.add(xf(M, v), [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat, uv)

    def cyl(self, a, b, r0, r1=None, n=8, mat=0, caps=True, capmat=None, v0=0.0, rings=1, wob=0.0, rng=None):
        """a round bar from a to b; uv = (round the bar in metres, metres from a) ; caps get uv = the cap's own x, y"""
        a, b = np.asarray(a, float), np.asarray(b, float)
        r1 = r0 if r1 is None else r1
        ax = b - a
        L = float(np.linalg.norm(ax))
        if L < 1e-9:
            return
        ax = ax / L
        ref = np.array([0.0, 0.0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        e1 = np.cross(ax, ref)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(ax, e1)
        th = np.arange(n + 1) * (2 * math.pi / n)
        prof = np.ones(n + 1)
        if wob and rng is not None:
            u = rng.uniform(-wob, wob, n)
            if n >= 14:                                                        # many sides: a slow out-of-round, not a saw edge
                u = sum(np.roll(u, k) * w for k, w in ((-2, 1), (-1, 2), (0, 3), (1, 2), (2, 1))) / 9 * 2.4
            prof[:n] = 1 + u
            prof[n] = prof[0]
        V, UVs = [], []
        for i in range(rings + 1):
            t = i / rings
            r = r0 + (r1 - r0) * t
            ring = a + ax * (L * t) + (np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2) * (r * prof)[:, None]
            V.append(ring)
            UVs.append(np.stack([th * r0, np.full(n + 1, v0 + L * t)], 1))
        V, UVs = np.concatenate(V), np.concatenate(UVs)
        F = []
        for i in range(rings):
            for j in range(n):
                p = i * (n + 1) + j
                F.append((p, p + 1, p + n + 2, p + n + 1))
        self.add(V, F, mat, UVs)
        if caps:
            cm = mat if capmat is None else capmat
            for end, r, sgn in ((a, r0, -1), (b, r1, 1)):
                ring = (np.cos(th[:n])[:, None] * e1 + np.sin(th[:n])[:, None] * e2) * (r * prof[:n])[:, None]
                uvc = np.stack([np.cos(th[:n]) * r * prof[:n], np.sin(th[:n]) * r * prof[:n]], 1)
                Vc = np.concatenate([end + ring, [end]])
                uvc = np.concatenate([uvc, [(0.0, 0.0)]])
                Fc = [((j, (j + 1) % n, n) if sgn > 0 else ((j + 1) % n, j, n)) for j in range(n)]
                self.add(Vc, Fc, cm, uvc, attr=np.concatenate([np.ones(n), [0.0]]))

    def tube(self, pts, r, n=3, mat=0, v0=0.0):
        """a thin line through the points (a wire, a chain, a cable); uv = (0, metres along)"""
        pts = np.asarray(pts, float)
        m = len(pts)
        if m < 2:
            return
        tan = np.gradient(pts, axis=0)
        tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
        ref = np.array([0.0, 0.0, 1.0])
        e1 = np.cross(tan, ref)
        bad = np.linalg.norm(e1, axis=1) < 0.2
        e1[bad] = np.cross(tan[bad], np.array([1.0, 0.0, 0.0]))
        e1 /= np.linalg.norm(e1, axis=1, keepdims=True)
        e2 = np.cross(tan, e1)
        th = np.arange(n) * (2 * math.pi / n)
        rr = np.broadcast_to(np.asarray(r, float), (m,))
        V = (pts[:, None, :] + (np.cos(th)[None, :, None] * e1[:, None, :] + np.sin(th)[None, :, None] * e2[:, None, :]) * rr[:, None, None]).reshape(-1, 3)
        d = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]) + v0
        uv = np.stack([np.zeros(m * n), np.repeat(d, n)], 1)
        F = []
        for i in range(m - 1):
            for j in range(n):
                a, b = i * n + j, i * n + (j + 1) % n
                F.append((a, b, b + n, a + n))
        self.add(V, F, mat, uv)

    def ribbon(self, pts, across, mat=0, u0=0.0):
        """a tape through the points; across: one vector (or one per point) from its lower to its upper edge; uv = (metres along, 0..1)"""
        pts = np.asarray(pts, float)
        m = len(pts)
        ac = np.broadcast_to(np.asarray(across, float), (m, 3))
        d = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]) + u0
        V = np.concatenate([pts - ac / 2, pts + ac / 2])
        uv = np.concatenate([np.stack([d, np.zeros(m)], 1), np.stack([d, np.ones(m)], 1)])
        F = [(i, i + 1, m + i + 1, m + i) for i in range(m - 1)]
        self.add(V, F, mat, uv)

    def stones(self, centres, sizes, rots, rng, mat=0, round_=0.45, jit=0.12, v=None, cut=2, warp=0.0):
        """round stones: centres (n, 3), half sizes (n, 3), 3x3 rotations (n, 3, 3); cut = 2: 24 quads each (from the
        car), cut = 4: 96 quads each with a slow warp of the whole stone (for what stands within 3 m of the lens)"""
        T, F = _stone_template(cut)
        nv = len(T)
        centres = np.asarray(centres, float).reshape(-1, 3)
        sizes = np.asarray(sizes, float).reshape(-1, 3)
        n = len(centres)
        if n == 0:
            return
        P = np.broadcast_to(T, (n, nv, 3)).copy()
        ln = np.maximum(np.linalg.norm(P, axis=2, keepdims=True), 1e-9)
        if cut >= 3:                                                           # near the lens: flat faces, worn arrises
            pw = 2.0 + 4.0 * (1 - round_)
            P = np.sign(P) * np.abs(P) ** STONE_FLAT                           # the face stays flat out to its arris (no pillows)
            P = P / np.maximum((np.abs(P) ** pw).sum(axis=2, keepdims=True) ** (1 / pw), 1e-9) * 1.1
        else:
            P = P * (1 - round_) + P / ln * round_ * 1.25
        if warp:
            Kw = rng.normal(0, 2.2, (n, 3, 3))
            ph = rng.uniform(0, 6.28, (n, 1, 3))
            P = P + warp * np.sin(np.einsum('nij,nkj->nki', Kw, P) + ph)
        P += rng.normal(0, jit, P.shape)
        P *= sizes[:, None, :]
        P = np.einsum('nij,nkj->nki', np.asarray(rots, float), P) + centres[:, None, :]
        uvv = P[:, :, 2] if v is None else np.broadcast_to(np.asarray(v, float)[:, None], (n, nv)) + (P[:, :, 2] - centres[:, None, 2])
        uv = np.stack([P[:, :, 0] + P[:, :, 1], uvv], 2).reshape(-1, 2)
        k = self.n
        for i in range(n):
            o = k + i * nv
            for f in F:
                self.F.append((o + f[0], o + f[1], o + f[2], o + f[3]))
                self.M.append(mat)
                self.UV.extend((float(uv[i * nv + j][0]), float(uv[i * nv + j][1])) for j in f)
        self.V.append(P.reshape(-1, 3))
        self.A.append(np.zeros(n * nv))
        self.n += n * nv

    def obj(self, name, mats, origin=None, smooth=True, sharp=40.0, parent=None):
        V = np.concatenate(self.V) if self.V else np.zeros((0, 3))
        o3 = V.mean(axis=0) if origin is None else np.asarray(origin, float)[:3]
        me = bpy.data.meshes.new(name)
        me.from_pydata((V - o3).tolist(), [], self.F)
        me.polygons.foreach_set("material_index", self.M)
        if smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(self.F))
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", np.asarray(self.UV, 'f').ravel())
        for m in mats:
            me.materials.append(m)
        A = np.concatenate(self.A) if self.A else np.zeros(0)
        if len(A) == len(V) and A.any():
            me.attributes.new('mark', 'FLOAT', 'POINT').data.foreach_set('value', A.astype('f'))
        me.update()
        if smooth and sharp:
            try:
                me.set_sharp_from_angle(angle=math.radians(sharp))
            except Exception:
                pass
        ob = bpy.data.objects.new(name, me)
        ob.location = o3
        coll().objects.link(ob)
        if parent is not None:
            ob.parent = parent
        return ob


# ------------------------------------------------------------------------------------------------ materials
class G:
    """a small hand for node trees"""

    def __init__(self, name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        self.m, self.t = m, m.node_tree
        self.b = next(n for n in self.t.nodes if n.type == 'BSDF_PRINCIPLED')
        self._tc = self._geo = self._uv = None

    def new(self, typ, **kw):
        n = self.t.nodes.new(typ)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif isinstance(v, (tuple, list)):
            sock.default_value = (*v, 1.0) if (len(v) == 3 and len(sock.default_value) == 4) else tuple(v)
        else:
            sock.default_value = v

    def math(self, op, a, b=None, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        return n.outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        n = self.new('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        self.set(n.inputs[0], fac)
        self.set(n.inputs[6], a)
        self.set(n.inputs[7], b)
        return n.outputs[2]

    def ramp(self, v, lo, hi, a=0.0, b=1.0):
        n = self.new('ShaderNodeMapRange')
        self.set(n.inputs[0], v)
        n.inputs[1].default_value, n.inputs[2].default_value = lo, hi
        n.inputs[3].default_value, n.inputs[4].default_value = a, b
        return n.outputs[0]

    def obj(self):
        if self._tc is None:
            self._tc = self.new('ShaderNodeTexCoord')
        return self._tc.outputs['Object']

    def uv(self):
        if self._uv is None:
            n = self.new('ShaderNodeSeparateXYZ')
            self.t.links.new(self.new('ShaderNodeUVMap').outputs[0], n.inputs[0])
            self._uv = n
        return self._uv.outputs[0], self._uv.outputs[1]

    def geo(self):
        if self._geo is None:
            self._geo = self.new('ShaderNodeNewGeometry')
        return self._geo

    def island(self):
        return self.geo().outputs['Random Per Island']

    def noise(self, scale, detail=3.0, rough=0.55, seed=0.0, coords=None, color=False):
        n = self.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        co = self.obj() if coords is None else coords
        if seed:
            a = self.new('ShaderNodeVectorMath', operation='ADD')
            self.t.links.new(co, a.inputs[0])
            a.inputs[1].default_value = (seed * 7.3, seed * 3.1, seed * 5.7)
            co = a.outputs[0]
        self.t.links.new(co, n.inputs['Vector'])
        return n.outputs['Color'] if color else n.outputs['Fac']


_MATS = {}


def surf(name, col, rough=0.7, metal=0.0, porous=True, mottle=0.25, mscale=6.0, bump=0.15, bscale=45.0, isl=0.12,
         hue=0.015, lichen=0.0, lichen_col=(0.36, 0.40, 0.30), moss=0.0, moss_h=None, moss_col=(0.045, 0.075, 0.018),
         foot=0.0, foot_col=(0.045, 0.038, 0.028), bands=None, up_moss=0.0, sheen=0.0, fade=0.0, soak=0.5, mark=None, lscale=None, streak=0.0, spatter=0.0, bdist=0.01, scuff=0.0, scuff_col=(0.66, 0.40, 0.33), grain=0.0,
         algae=0.0, gloss=1.0):
    """One weathered material. bands = dict(a=rgb, b=rgb, period=m, duty=0..1, shift=m, diag=0) on the UV's v (metres
    above the foot); diag adds the UV's u (a tape's stripes). lichen 0..1: pale blotches; moss 0..1: green patches
    (below moss_h metres when given); up_moss: on faces that look up; foot: metres of splash dirt above the ground."""
    name = ID + "_" + name
    if name in _MATS:
        return _MATS[name]
    g = G(name)
    wet = base.wet()
    n1 = g.noise(mscale, 4.0)
    n2 = g.noise(mscale * 5.3, 3.0, seed=1.0)
    u, v = g.uv()
    c = col
    if bands:
        t = v if not bands.get('diag') else g.math('ADD', v if bands.get('diag') == 2 else g.math('MULTIPLY', v, 0.05), g.math('MULTIPLY', u, 1.0))
        t = g.math('ADD', t, bands.get('shift', 0.0))
        if bands.get('wander'):
            t = g.math('ADD', t, g.math('MULTIPLY', g.math('SUBTRACT', g.noise(bands.get('wscale', 1.4), 2.0, seed=11.0), 0.5), bands['wander']))
        fr = g.math('FRACT', g.math('DIVIDE', t, bands['period']))
        sel = g.math('GREATER_THAN', fr, bands.get('duty', 0.5))
        c = g.mix(sel, bands['a'], bands['b'])
        if bands.get('bleach'):
            f = g.ramp(g.noise(bands.get('bscale', 0.8), 3.0, 0.6, seed=12.0), 0.40, 0.64)
            c = g.mix(g.math('MULTIPLY', f, bands['bleach']), c, bands.get('bleach_col', (0.60, 0.47, 0.41)))
    val = g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', n1, 0.5), 2 * mottle), 1.0)
    val = g.math('ADD', val, g.math('MULTIPLY', g.math('SUBTRACT', g.island(), 0.5), 2 * isl))
    hs = g.new('ShaderNodeHueSaturation')
    g.set(hs.inputs['Hue'], g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', g.island(), 0.5), 2 * hue), 0.5))
    hs.inputs['Saturation'].default_value = 1.0 - fade
    g.set(hs.inputs['Value'], val)
    g.set(hs.inputs['Color'], c)
    c = hs.outputs[0]
    if lichen:
        f = g.ramp(g.noise(lscale or mscale * 3.1, 5.0, 0.7, seed=2.0), 0.72 - 0.22 * lichen, 0.76 - 0.22 * lichen)
        c = g.mix(g.math('MULTIPLY', f, 0.85), c, lichen_col)
    if moss:
        f = g.ramp(g.noise(mscale * 1.7, 4.0, 0.6, seed=3.0), 0.66 - 0.3 * moss, 0.72 - 0.3 * moss)
        if moss_h:
            f = g.math('MULTIPLY', f, g.ramp(g.math('ADD', v, g.math('MULTIPLY', n2, moss_h * 0.6)), moss_h * 0.5, moss_h * 1.3, 1.0, 0.0))
        c = g.mix(f, c, moss_col)
    if up_moss:
        nz = g.new('ShaderNodeSeparateXYZ')
        g.t.links.new(g.geo().outputs['Normal'], nz.inputs[0])
        f = g.ramp(g.math('ADD', nz.outputs[2], g.math('MULTIPLY', g.math('SUBTRACT', n2, 0.5), 0.6)), 0.6, 0.9)
        c = g.mix(g.math('MULTIPLY', f, up_moss), c, moss_col)
    if foot:
        f = g.ramp(g.math('ADD', v, g.math('MULTIPLY', g.math('SUBTRACT', n2, 0.5), foot)), 0.0, foot, 0.9, 0.0)
        c = g.mix(f, c, foot_col)
    if grain:
        mp = g.new('ShaderNodeMapping')
        g.t.links.new(g.obj(), mp.inputs['Vector'])
        mp.inputs['Scale'].default_value = (1.0, 1.0, 0.035)
        gn = g.noise(70.0, 4.0, 0.7, seed=17.0, coords=mp.outputs[0])
        c = g.mix(g.math('MULTIPLY', g.ramp(gn, 0.52, 0.70), grain), c, (0.03, 0.026, 0.021))                      # the checks
        gb = g.noise(9.0, 3.0, 0.6, seed=18.0, coords=mp.outputs[0])
        c = g.mix(g.math('MULTIPLY', g.ramp(gb, 0.38, 0.66), 0.55 * grain), c, (0.09, 0.08, 0.065))                # broad bands where the water has gone in
    if algae:                                          # the green of the weather side, strongest low down and in the shade of the wires
        ga = g.ramp(g.noise(4.5, 3.0, 0.6, seed=19.0), 0.42, 0.62)
        c = g.mix(g.math('MULTIPLY', ga, algae), c, (0.10, 0.14, 0.055))
    if streak:                                         # dirt that ran down with the rain
        mp = g.new('ShaderNodeMapping')
        g.t.links.new(g.obj(), mp.inputs['Vector'])
        mp.inputs['Scale'].default_value = (1.0, 1.0, 0.045)
        f = g.ramp(g.noise(34.0, 3.0, 0.6, coords=mp.outputs[0]), 0.5, 0.78)
        f = g.math('MULTIPLY', f, g.ramp(g.noise(1.7, 2.0, seed=16.0), 0.36, 0.60))
        c = g.mix(g.math('MULTIPLY', f, streak), c, (0.05, 0.043, 0.033))
    if scuff:
        mp = g.new('ShaderNodeMapping')
        g.t.links.new(g.obj(), mp.inputs['Vector'])
        mp.inputs['Scale'].default_value = (0.8, 0.8, 2.6)
        ns = g.noise(26.0, 3.0, 0.65, seed=13.0, coords=mp.outputs[0])
        f = g.math('MULTIPLY', g.ramp(ns, 0.60, 0.68), g.ramp(g.noise(5.0, 2.0, seed=14.0), 0.42, 0.62))      # scars in a few places, not all the way up
        c = g.mix(g.math('MULTIPLY', f, scuff), c, scuff_col)
        f = g.math('MULTIPLY', g.ramp(ns, 0.33, 0.27), g.ramp(g.noise(2.2, 2.0, seed=15.0), 0.35, 0.65))
        c = g.mix(g.math('MULTIPLY', f, 0.7 * scuff), c, (0.06, 0.05, 0.04))
    if spatter:                                        # mud thrown up by the cars
        f = g.ramp(g.noise(120.0, 2.0, 0.5, seed=8.0), 0.60, 0.66)
        f = g.math('MULTIPLY', f, g.ramp(g.noise(4.0, 2.0, seed=9.0), 0.35, 0.65))
        c = g.mix(g.math('MULTIPLY', f, spatter), c, (0.075, 0.058, 0.036))
    r = g.math('ADD', rough, g.math('MULTIPLY', g.math('SUBTRACT', n2, 0.5), 0.22))
    if mark:                                           # the point attribute 'mark' (0..1): a broken face, bare of its paint
        at = g.new('ShaderNodeAttribute', attribute_name='mark')
        mk = g.ramp(g.math('ADD', at.outputs['Fac'], g.math('MULTIPLY', g.math('SUBTRACT', n2, 0.5), 0.5)), 0.4, 0.6)
        c = g.mix(mk, c, g.mix(g.noise(55.0, 3.0, 0.7, seed=6.0), mark, tuple(1.7 * x for x in mark)))
    if wet:
        patch = g.ramp(g.noise(mscale * 0.6, 2.0, seed=5.0), 0.3, 0.7)
        if porous:
            c = g.mix(g.math('MULTIPLY', g.math('ADD', g.math('MULTIPLY', patch, 0.5), 0.7), soak), c, (0.0, 0.0, 0.0))    # soaked: darker
            r = g.math('SUBTRACT', g.math('MULTIPLY', r, 0.62), g.math('MULTIPLY', patch, 0.12))
            g.set(g.b.inputs['Coat Weight'], g.math('MULTIPLY', patch, 0.35))
            g.b.inputs['Coat Roughness'].default_value = 0.18
        else:
            c = g.mix(0.12, c, (0.0, 0.0, 0.0))
            r = g.math('MULTIPLY', r, 0.8)
            g.set(g.b.inputs['Coat Weight'], g.math('MULTIPLY', g.math('ADD', g.math('MULTIPLY', patch, 0.5), 0.3), gloss))
            g.b.inputs['Coat Roughness'].default_value = 0.06 if gloss >= 1.0 else 0.22
    r = g.math('MAXIMUM', g.math('MINIMUM', r, 1.0), 0.06)
    g.set(g.b.inputs['Base Color'], c)
    g.set(g.b.inputs['Roughness'], r)
    g.b.inputs['Metallic'].default_value = metal
    if sheen:
        g.b.inputs['Sheen Weight'].default_value = sheen
    if bump:
        bn = g.new('ShaderNodeBump')
        bn.inputs['Strength'].default_value = bump
        bn.inputs['Distance'].default_value = bdist
        h = g.math('ADD', g.noise(bscale, 6.0, 0.7, seed=4.0), g.math('MULTIPLY', n2, 0.6))
        g.set(bn.inputs['Height'], h)
        g.t.links.new(bn.outputs[0], g.b.inputs['Normal'])
    _MATS[name] = g.m
    return g.m


def plain(name, col, rough=0.6, metal=0.0, emit=0.0):
    name = ID + "_" + name
    if name in _MATS:
        return _MATS[name]
    g = G(name)
    g.set(g.b.inputs['Base Color'], col)
    g.b.inputs['Roughness'].default_value = rough * (0.75 if base.wet() else 1.0)
    g.b.inputs['Metallic'].default_value = metal
    _MATS[name] = g.m
    return g.m


def log_end():
    """the sawn end of a log: rings round the cap's own centre (its UV, metres), sapwood and a dark rim by the point
    attribute 'mark' (0 in the middle, 1 at the bark), weathered or fresh by the piece"""
    name = ID + "_log_end"
    if name in _MATS:
        return _MATS[name]
    g = G(name)
    uvn = g.new('ShaderNodeUVMap')
    ln = g.new('ShaderNodeVectorMath', operation='LENGTH')
    g.t.links.new(uvn.outputs[0], ln.inputs[0])
    rad = ln.outputs['Value']
    nz = g.noise(14.0, 4.0, 0.6)
    ring = g.math('SINE', g.math('ADD', g.math('MULTIPLY', rad, 2 * math.pi / 0.0065), g.math('MULTIPLY', nz, 22.0)))
    isl = g.island()
    fresh = g.ramp(isl, 0.15, 1.0)
    wetk = 0.66 if base.wet() else 1.0
    old = tuple(wetk * x for x in srgb(92, 78, 64))
    new = tuple(wetk * x for x in srgb(196, 150, 104))
    c = g.mix(fresh, old, new)
    c = g.mix(g.ramp(g.noise(2.5, 2.0, seed=4.0), 0.3, 0.7, 0.0, 0.45), c, old)                       # ends that greyed in patches
    c = g.mix(g.ramp(ring, -1.0, 1.0, 0.0, 0.2), c, (0.03, 0.02, 0.012))
    at = g.new('ShaderNodeAttribute', attribute_name='mark')
    mk = at.outputs['Fac']
    c = g.mix(g.ramp(mk, 0.0, 0.5, 0.4, 0.0), c, tuple(wetk * x for x in srgb(128, 70, 46)))            # the heart
    c = g.mix(g.ramp(mk, 0.55, 0.8, 0.0, 0.25), c, tuple(wetk * x for x in srgb(214, 186, 140)))        # sapwood
    c = g.mix(g.ramp(g.math('ADD', mk, g.math('MULTIPLY', nz, 0.08)), 0.93, 0.99), c, (0.02, 0.015, 0.01))     # bark's edge
    c = g.mix(g.ramp(g.noise(45.0, 4.0, seed=2.0), 0.55, 0.8, 0.0, 0.45), c, (0.02, 0.016, 0.012))      # mould, dirt, saw marks
    vor = g.new('ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE')                                     # drying checks
    vor.inputs['Scale'].default_value = 16.0
    g.t.links.new(g.obj(), vor.inputs['Vector'])
    chk = g.math('MULTIPLY', g.math('LESS_THAN', vor.outputs['Distance'], 0.02), g.ramp(g.noise(6.0, 2.0, seed=6.0), 0.5, 0.6))
    c = g.mix(g.math('MULTIPLY', chk, 0.7), c, (0.012, 0.01, 0.008))
    g.set(g.b.inputs['Base Color'], c)
    g.set(g.b.inputs['Roughness'], 0.6 if base.wet() else 0.85)
    bn = g.new('ShaderNodeBump')
    bn.inputs['Strength'].default_value = 0.12
    bn.inputs['Distance'].default_value = 0.003
    g.set(bn.inputs['Height'], g.math('ADD', ring, g.math('MULTIPLY', g.noise(260.0, 2.0, seed=7.0), 2.0)))
    g.t.links.new(bn.outputs[0], g.b.inputs['Normal'])
    _MATS[name] = g.m
    return g.m


def water_mat():
    name = ID + "_rainwater"
    if name in _MATS:
        return _MATS[name]
    g = G(name)
    g.set(g.b.inputs['Base Color'], (0.9, 0.9, 0.88))
    g.b.inputs['Roughness'].default_value = 0.02
    g.b.inputs['IOR'].default_value = 1.33
    g.b.inputs['Transmission Weight'].default_value = 1.0
    _MATS[name] = g.m
    return g.m


def ground_mat(name="apron"):
    """the side road's apron: a cast concrete slab by the road, broken at its outer edge, then gravel with two
    wheel bands; the UV is (metres across from the track's middle, metres out from the road's edge)"""
    name = ID + "_" + name
    if name in _MATS:
        return _MATS[name]
    g = G(name)
    wet = base.wet()
    u, v = g.uv()
    n1, n2, n3 = g.noise(0.35, 3.0), g.noise(3.0, 4.0, seed=1.0), g.noise(60.0, 3.0, 0.7, seed=2.0)
    conc = g.ramp(g.math('ADD', v, g.math('MULTIPLY', g.math('SUBTRACT', n2, 0.5), 3.0)), 5.4, 5.6, 1.0, 0.0)     # 1 on the slab
    cc = g.mix(n2, srgb(168, 164, 154), srgb(206, 201, 188))
    joint = g.math('LESS_THAN', g.math('ABSOLUTE', g.math('SUBTRACT', g.math('FRACT', g.math('DIVIDE', g.math('ADD', v, 0.4), 2.6)), 0.5)), 0.006)
    crack = g.new('ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE')
    crack.inputs['Scale'].default_value = 0.38
    g.t.links.new(g.obj(), crack.inputs['Vector'])
    ck = g.math('MULTIPLY', g.math('LESS_THAN', crack.outputs['Distance'], g.math('MULTIPLY', n2, 0.008)), g.math('GREATER_THAN', n1, 0.47))
    cc = g.mix(g.math('MULTIPLY', g.math('MAXIMUM', joint, ck), 0.6), cc, (0.03, 0.028, 0.024))
    grav = g.mix(n3, srgb(110, 102, 90), srgb(190, 182, 166))
    band = g.ramp(g.math('ABSOLUTE', g.math('SUBTRACT', g.math('ABSOLUTE', u), 0.85)), 0.2, 0.55, 1.0, 0.0)      # the two wheel bands
    grav = g.mix(g.math('MULTIPLY', band, 0.55), grav, srgb(120, 112, 100))
    grassy = g.ramp(g.math('ADD', g.math('ABSOLUTE', u), g.math('MULTIPLY', n2, 0.8)), 0.25, 0.5, 1.0, 0.0)      # the green middle
    grav = g.mix(g.math('MULTIPLY', grassy, g.ramp(v, 6.0, 9.0)), grav, (0.05, 0.075, 0.02))
    c = g.mix(conc, grav, cc)
    c = g.mix(g.ramp(n1, 0.4, 0.75, 0.0, 0.3), c, (0.05, 0.042, 0.03))                                           # stains, silt


    rim = g.ramp(g.math('ADD', v, g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', n2, 0.5), 1.1), g.math('MULTIPLY', g.math('SUBTRACT', n1, 0.5), 0.8))), 0.1, 0.8, 1.0, 0.0)
    rim = g.math('MULTIPLY', rim, g.ramp(g.math('ADD', g.math('ABSOLUTE', u), g.math('MULTIPLY', g.math('SUBTRACT', n2, 0.5), 0.6)), 1.4, 2.2))
    c = g.mix(g.math('MULTIPLY', rim, 0.88), c, g.mix(n3, (0.030, 0.027, 0.023), (0.105, 0.095, 0.08)))
    if wet:
        pn = g.math('ADD', g.noise(0.5, 2.0, seed=7.0), g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', n2, 0.5), 0.10), g.math('MULTIPLY', g.math('SUBTRACT', n3, 0.5), 0.035)))
        pool = g.ramp(pn, 0.545, 0.575)
        damp = g.ramp(pn, 0.43, 0.545)                                                                             # and a soaked, darker margin round each sheet
        c = g.mix(g.math('ADD', g.math('MULTIPLY', pool, 0.2), g.math('ADD', g.math('MULTIPLY', damp, 0.22), 0.12)), c, (0.01, 0.01, 0.01))
        g.set(g.b.inputs['Roughness'], g.ramp(pool, 0.0, 1.0, 0.42, 0.03))
        hgt = g.math('MULTIPLY', n3, g.ramp(pool, 0.0, 1.0, 1.0, 0.0))
    else:
        g.set(g.b.inputs['Roughness'], 0.85)
        hgt = n3
    bn = g.new('ShaderNodeBump')
    g.set(bn.inputs['Strength'], g.ramp(conc, 0.0, 1.0, 0.8, 0.2))
    bn.inputs['Distance'].default_value = 0.012
    g.set(bn.inputs['Height'], hgt)
    if wet:


        vor = g.new('ShaderNodeTexVoronoi', feature='F1')
        vor.inputs['Scale'].default_value = 6.0
        g.t.links.new(g.obj(), vor.inputs['Vector'])
        rnd = g.new('ShaderNodeSeparateXYZ')
        g.t.links.new(vor.outputs['Color'], rnd.inputs[0])
        tv = g.new('ShaderNodeValue')
        tv.label = tv.name = "rain_time"
        tv.outputs[0].default_value = 0.0
        beat = g.math('ADD', tv.outputs[0], g.math('MULTIPLY', rnd.outputs[0], 6.2832))
        ring = g.math('SINE', g.math('SUBTRACT', g.math('MULTIPLY', vor.outputs['Distance'], 30.0), beat))
        life = g.ramp(g.math('SINE', g.math('ADD', g.math('MULTIPLY', tv.outputs[0], 0.21), g.math('MULTIPLY', rnd.outputs[1], 6.2832))), -0.2, 0.7)   # a point is struck, rings, and lies still again
        env = g.ramp(vor.outputs['Distance'], 0.04, 0.5, 1.0, 0.0)
        rh = g.math('MULTIPLY', g.math('MULTIPLY', ring, env), g.math('MULTIPLY', life, pool))
        bn2 = g.new('ShaderNodeBump')
        bn2.inputs['Strength'].default_value = 1.0
        bn2.inputs['Distance'].default_value = 0.0007
        g.set(bn2.inputs['Height'], rh)
        g.t.links.new(bn.outputs[0], bn2.inputs['Normal'])
        bn = bn2
        try:
            import craft
            craft.drift(tv.outputs[0], 'default_value', None, 1.7)
        except Exception as e:
            print("FURNI: the apron's rain rings stand still:", e)
    g.t.links.new(bn.outputs[0], g.b.inputs['Normal'])
    g.set(g.b.inputs['Base Color'], c)
    _MATS[name] = g.m
    return g.m


# ------------------------------------------------------------------------------------------------ lettering
_FONT = None


def text(body, size=0.1, align='CENTER'):
    """-> (verts (n, 3) in the XY plane, faces): a word as a flat mesh, `size` metres high, centred on x"""
    global _FONT
    if _FONT is None:
        try:
            _FONT = bpy.data.fonts.load(FONT) if os.path.isfile(FONT) else False
            if _FONT:
                _FONT.name = ID + "_font"
        except Exception:
            _FONT = False
    cu = bpy.data.curves.new(ID + "_tmp_text", 'FONT')
    cu.body = body
    cu.size = size
    cu.align_x = align
    cu.align_y = 'CENTER'
    cu.resolution_u = 2
    if _FONT:
        cu.font = _FONT
    ob = bpy.data.objects.new(ID + "_tmp_text", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    V = np.array([v.co[:] for v in me.vertices], float).reshape(-1, 3)
    F = [tuple(p.vertices) for p in me.polygons]
    bpy.data.meshes.remove(me)
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    return V, F


class _Here:
    """K.name is this module's own `name` (the tools below were a module of their own once)"""

    def __getattr__(self, name):
        return globals()[name]


K = _Here()

# =================================================================================================================
# THE THINGS
# =================================================================================================================
C = None


def gp(s, d, z=0.0):
    p = np.array(C.offset(s, W.place_d(d, 1.6)), float)
    p[..., 2] += z
    return p


def FR(s, d, yaw=0.0, z=0.0):
    M = np.asarray(C.frame(float(s), W.place_d(float(d), 1.6)), float).reshape(4, 4)
    return M @ K.tr(0, 0, z) @ K.rot('z', yaw)


def frame_from(a, b):
    """origin a, x towards b (level), z up"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    x = b - a
    x[2] = 0.0
    x /= np.linalg.norm(x)
    z = np.array([0.0, 0.0, 1.0])
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, np.cross(z, x), z, a
    return M


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


# ------------------------------------------------------------------------------------------------ materials
def mats():
    m = {}


    m['wood_old'] = K.surf('wood_old', (0.37, 0.36, 0.33), soak=0.55, rough=0.85, lichen=0.9, moss=0.5, moss_h=0.35, foot=0.15, isl=0.3, bump=0.5, bscale=60, grain=0.8, algae=0.4)
    m['wood_new'] = K.surf('wood_new', (0.36, 0.30, 0.19), rough=0.8, foot=0.2, isl=0.2, bump=0.3, bscale=70, grain=0.45)
    m['wood_stake'] = K.surf('wood_stake', (0.40, 0.33, 0.22), soak=0.58, rough=0.8, foot=0.25, isl=0.25, bump=0.25, bscale=80, grain=0.6, algae=0.15)
    m['wire'] = K.surf('wire', (0.50, 0.50, 0.49), rough=0.36, metal=0.8, porous=False, mottle=0.3, mscale=30, bump=0.0, isl=0.0)
    m['galv'] = K.surf('galv', (0.42, 0.43, 0.43), streak=0.3, rough=0.45, metal=0.85, porous=False, mottle=0.35, mscale=25, bump=0.1, bscale=120, foot=0.12, lichen=0.15)
    m['rust'] = K.surf('rust', (0.16, 0.07, 0.03), rough=0.85, metal=0.2, mottle=0.5, mscale=40, bump=0.4, bscale=150)
    m['wool'] = K.surf('wool', (0.78, 0.76, 0.70), soak=0.14, rough=1.0, mottle=0.3, mscale=60, bump=0.6, bscale=300, sheen=0.8)
    red, white = (0.50, 0.05, 0.035), (0.74, 0.74, 0.70)
    m['tape'] = K.surf('tape', red, rough=0.32, porous=False, mottle=0.2, mscale=9, spatter=0.8, streak=0.25, isl=0.0, bump=0.0,
                       bands=dict(a=(0.56, 0.56, 0.50), b=(0.46, 0.05, 0.035), period=0.5, duty=0.5, diag=1, wander=0.3, bleach=0.75))


    m['red_plastic'] = K.surf('red_plastic', (0.50, 0.035, 0.022), scuff=0.55, scuff_col=(0.56, 0.27, 0.22), streak=0.42, spatter=0.95, rough=0.46, porous=False, mottle=0.22, isl=0.15, foot=0.32, bump=0.06, bscale=200,
                              bands=dict(a=(0.50, 0.035, 0.022), b=(0.70, 0.70, 0.66), period=2.0, duty=0.93, shift=1.08), fade=0.08)
    m['redwhite'] = K.surf('redwhite', red, soak=0.2, streak=0.35, spatter=0.6, rough=0.6, mottle=0.2, isl=0.1, foot=0.25, lichen=0.25, bump=0.3, bscale=90,
                           bands=dict(a=white, b=(0.50, 0.04, 0.03), period=0.5, duty=0.5, shift=0.1), fade=0.1)
    m['blackwhite'] = K.surf('blackwhite', white, soak=0.2, streak=0.35, spatter=0.7, rough=0.6, mottle=0.2, isl=0.1, foot=0.3, lichen=0.2, bump=0.3, bscale=90,
                             bands=dict(a=(0.70, 0.70, 0.66), b=(0.025, 0.025, 0.028), period=0.5, duty=0.5, shift=0.02))
    m['delineator'] = K.surf('delineator', (0.72, 0.72, 0.69), scuff=0.6, scuff_col=(0.50, 0.49, 0.45), streak=0.4, spatter=0.8, rough=0.45, porous=False, mottle=0.15, isl=0.12, foot=0.3, lichen=0.12, bump=0.05, bscale=200,
                             bands=dict(a=(0.72, 0.72, 0.69), b=(0.02, 0.02, 0.022), period=2.0, duty=0.93, shift=1.12), fade=0.1)
    m['block_white'] = K.surf('block_white', (0.74, 0.74, 0.70), rough=0.8, mottle=0.2, mscale=7, lichen=0.35, lichen_col=(0.34, 0.35, 0.30),
                              moss=0.9, moss_h=0.28, foot=0.2, bump=0.5, bscale=35, isl=0.0, soak=0.16, mark=(0.20, 0.19, 0.175), streak=0.45, spatter=0.3)
    m['concrete_raw'] = K.surf('concrete_raw', (0.30, 0.29, 0.27), rough=0.9, mottle=0.4, mscale=30, bump=0.9, bscale=70, isl=0.0)
    m['yellow'] = K.surf('board_yellow', (0.70, 0.50, 0.06), streak=0.4, spatter=0.7, rough=0.45, porous=False, mottle=0.12, mscale=12, isl=0.12, foot=0.0, bump=0.04, fade=0.1)
    m['redboard'] = K.surf('board_red', (0.55, 0.045, 0.03), streak=0.5, spatter=0.7, rough=0.45, porous=False, mottle=0.2, mscale=12, isl=0.1, bump=0.04, fade=0.24, lichen=0.12)
    m['whiteboard'] = K.surf('board_white', (0.72, 0.72, 0.69), streak=0.4, spatter=0.5, rough=0.5, porous=False, mottle=0.15, mscale=10, isl=0.05, bump=0.04)
    m['bleached'] = K.surf('board_bleached', (0.60, 0.42, 0.38), soak=0.2, streak=0.5, rough=0.7, mottle=0.3, mscale=14, lichen=0.3, bump=0.2, fade=0.45)
    m['oldgreen'] = K.surf('board_oldgreen', (0.13, 0.22, 0.15), soak=0.3, streak=0.6, rough=0.75, mottle=0.35, mscale=16, lichen=0.6, bump=0.3, fade=0.3)
    m['black'] = K.surf('paint_black', (0.02, 0.02, 0.022), rough=0.5, porous=False, mottle=0.1, isl=0.0, bump=0.0)
    m['rubber'] = K.surf('rubber', (0.022, 0.022, 0.024), rough=0.75, porous=False, mottle=0.3, mscale=20, foot=0.0, bump=0.4, bscale=120, isl=0.0,
                         moss=0.4, moss_col=(0.05, 0.06, 0.03), gloss=0.4)
    m['stone'] = K.surf('stone', (0.31, 0.30, 0.275), soak=0.42, rough=0.88, mottle=0.3, mscale=5, isl=0.42, hue=0.03, lichen=0.55, lichen_col=(0.36, 0.38, 0.31), lscale=38, up_moss=0.85,
                        moss=0.25, bump=1.0, bscale=42, bdist=0.03)
    m['stone_b'] = K.surf('stone_other', (0.40, 0.31, 0.21), soak=0.4, rough=0.85, mottle=0.25, mscale=5, isl=0.3, hue=0.03, lichen=0.2, up_moss=0.2, bump=0.9, bscale=42, bdist=0.03)
    m['stone_cope'] = K.surf('stone_cope', (0.28, 0.275, 0.255), soak=0.42, lscale=38, rough=0.9, mottle=0.3, mscale=5, isl=0.4, lichen=0.6, up_moss=1.0, moss=0.8, bump=1.0, bscale=42, bdist=0.03)
    m['mortar'] = K.surf('mortar', (0.26, 0.25, 0.22), rough=0.95, mottle=0.3, mscale=20, bump=0.8, bscale=90, isl=0.0, moss=0.5)
    m['dark'] = K.surf('dark_core', (0.012, 0.012, 0.011), rough=1.0, mottle=0.0, bump=0.0, isl=0.0)
    m['bark'] = K.surf('bark', (0.11, 0.08, 0.055), soak=0.35, rough=0.9, mottle=0.4, mscale=14, isl=0.35, hue=0.02, lichen=0.3, bump=1.0, bscale=55, moss=0.25)
    m['log_end'] = K.log_end()
    m['spray_o'] = K.plain('spray_orange', (0.85, 0.20, 0.02), 0.6)
    m['spray_b'] = K.plain('spray_blue', (0.03, 0.16, 0.55), 0.6)
    m['spray_p'] = K.plain('spray_pink', (0.80, 0.10, 0.30), 0.6)
    m['twine'] = K.plain('twine_blue', (0.02, 0.22, 0.62), 0.6)
    m['apron'] = K.ground_mat()
    m['heap'] = K.surf('road_stone_heap', (0.30, 0.285, 0.26), rough=0.9, soak=0.35, mottle=0.5, mscale=40, isl=0.0, bump=1.0, bscale=140, moss=0.35)
    m['gravel'] = K.surf('gravel_stone', (0.34, 0.32, 0.28), rough=0.8, soak=0.3, mottle=0.3, mscale=30, isl=0.5, hue=0.03, bump=0.4, bscale=200)
    m['pipe'] = K.surf('pipe_black', (0.03, 0.03, 0.032), rough=0.5, porous=False, mottle=0.3, mscale=15, foot=0.0, bump=0.1, isl=0.0, moss=0.5)
    m['hivis'] = K.surf('hivis_orange', (0.62, 0.19, 0.055), soak=0.55, rough=0.75, mottle=0.32, mscale=5, bump=0.3, bscale=160, isl=0.0, foot=0.0, sheen=0.3)
    m['silver'] = K.surf('reflective_band', (0.50, 0.51, 0.50), rough=0.35, porous=False, mottle=0.1, bump=0.2, bscale=300, isl=0.0)
    m['canvas'] = K.surf('canvas_navy', (0.02, 0.04, 0.085), rough=0.85, mottle=0.2, mscale=12, bump=0.5, bscale=400, isl=0.0, sheen=0.2)
    m['steel_dark'] = K.surf('steel_dark', (0.05, 0.05, 0.055), rough=0.4, metal=0.7, porous=False, mottle=0.3, mscale=40, bump=0.0, isl=0.0)
    m['flask'] = K.surf('flask_steel', (0.50, 0.50, 0.50), rough=0.28, metal=1.0, porous=False, mottle=0.15, mscale=30, bump=0.0, isl=0.0)
    m['case'] = K.surf('case_yellow', (0.70, 0.45, 0.02), spatter=0.5, rough=0.5, porous=False, mottle=0.12, foot=0.05, bump=0.1, isl=0.0)
    m['flag'] = K.surf('flag_orange', (0.74, 0.17, 0.035), soak=0.25, rough=0.8, mottle=0.2, mscale=15, bump=0.3, bscale=300, isl=0.0, sheen=0.3)
    m['mug'] = K.surf('mug_enamel', (0.60, 0.62, 0.60), rough=0.3, porous=False, mottle=0.1, bump=0.0, isl=0.0)
    return m


# ------------------------------------------------------------------------------------------------ small parts
def loose(name, mb, mlist, origin, length, local=True):
    """a thing that hangs from `origin` along -Z, for LIFE to swing (local: its points were made round (0, 0, 0))"""
    if local:
        o3 = np.asarray(origin, float)[:3]
        f = 1.0
        try:                                                                   # no longer than the air under it: it must swing clear of the ground
            for f in (1.0, 0.85, 0.72, 0.6, 0.5, 0.4, 0.3):
                P = np.concatenate(mb.V) * np.array([1.0, 1.0, f]) + o3
                if float(np.min(P[:, 2] - np.asarray(C.height(P[:, :2]), float).ravel())) >= 0.06:
                    break
        except Exception:
            f = 1.0
        for part in mb.V:
            part *= np.array([1.0, 1.0, f])
            part += o3[None, :]
        length = float(length) * f
    ob = mb.obj(ID + "_loose_" + name, mlist, origin=origin)
    ob["length"] = float(length)
    ob["hangs"] = "-Z from the origin; swing about local X and Y"
    try:                                                                       # a small idle sway, stored in the file
        import craft
        k = sum(ord(ch) for ch in name)


        amp, quick = (0.2, 0.8) if name == "jacket" else (0.4, 0.62) if name.startswith("flag") else (0.55, 0.5)
        craft.sway(ob, 'rotation_euler', 0, amplitude=amp, frames_per_swing=(34.0 + k % 17) * quick, seed=k)
        craft.sway(ob, 'rotation_euler', 1, amplitude=amp * 0.75, frames_per_swing=(27.0 + k % 13) * quick, seed=k + 5)
    except Exception as e:
        print("FURNI: no idle sway on", name, e)
    return ob


def flutter(ob, tape_mat, knots, height=0.028, width=1.5, speed=0.2, hold=1.1):

    try:
        me = ob.data
        n = len(me.vertices)
        co = np.zeros(n * 3)
        me.vertices.foreach_get('co', co)
        P = co.reshape(n, 3) + np.asarray(ob.location, float)
        tape = np.zeros(n, bool)
        for pl in me.polygons:
            if pl.material_index == tape_mat:
                tape[list(pl.vertices)] = True
        Kn = np.asarray(knots, float).reshape(-1, 3)
        dmin = np.full(n, 1e9)
        for kpt in Kn:
            dmin = np.minimum(dmin, np.linalg.norm(P - kpt[None], axis=1))
        above = P[:, 2] - np.asarray(C.height(P[:, :2]), float).ravel()        # what lies on the ground stays there
        w = np.where(tape, np.clip(dmin / hold, 0, 1) ** 1.5 * np.clip((above - 0.12) / 0.25, 0, 1), 0.0)
        vg = ob.vertex_groups.new(name="flutter")
        for i in np.nonzero(w > 0.002)[0]:
            vg.add([int(i)], float(w[i]), 'REPLACE')
        md = ob.modifiers.new(ID + "_flutter", 'WAVE')
        md.vertex_group = "flutter"
        md.use_x, md.use_y, md.use_cyclic, md.use_normal = True, True, True, False
        md.height, md.width, md.narrowness, md.speed = height, width, 4.0 / width, speed
        md.time_offset, md.lifetime, md.damping_time, md.falloff_radius = -400.0, 0.0, 0.0, 0.0
    except Exception as e:
        print("FURNI: no flutter on", ob.name, e)


def tape_span(mb, a, b, rng, sag=0.12, width=0.07, mat=0, step=0.22, u0=0.0):
    """barrier tape from a to b: it sags, turns on itself and shows both sides"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    n = max(4, int(L / step))
    t = np.linspace(0, 1, n + 1)
    pts = a[None] * (1 - t)[:, None] + b[None] * t[:, None]
    pts[:, 2] -= sag * 4 * t * (1 - t) * (1 + 0.15 * np.sin(t * 9 + rng.uniform(0, 6)))
    along = unit(b - a)
    side = unit(np.cross(along, (0, 0, 1.0)))
    up = np.cross(side, along)
    pts += side[None] * (0.03 * np.sin(t * L * 1.3 + rng.uniform(0, 6)))[:, None]
    ang = 0.5 * np.sin(t * L * 0.9 + rng.uniform(0, 6)) + 0.35 * np.sin(t * L * 2.7 + rng.uniform(0, 6))
    k = rng.uniform(0.2, 0.8)                                                  # one place where it has turned right over
    ang += math.pi * np.clip((t - k) * L / 0.5, 0, 1) * (1 if L > 3 else 0)
    r2 = np.random.default_rng(int(abs(a[0] * 131.0 + a[1] * 17.0 + b[0] * 7.0 + L * 1000.0)) % 1000003)
    for kk in r2.uniform(0.06, 0.94, int(L / TAPE_TURNS)):                     # more turn-overs on a long span, each over 0.3 to 0.9 m
        ang += math.pi * np.clip((t - kk) * L / r2.uniform(0.45, 0.9), 0, 1) * (1 if r2.random() < 0.5 else -1)
    ang += 0.3 * np.sin(t * L * 5.3 + r2.uniform(0, 6))
    pts[:, 2] -= 0.025 * np.sin(t * L * 1.9 + r2.uniform(0, 6)) * np.clip(np.minimum(t, 1 - t) * L / 0.5, 0, 1)
    wd = width * (0.38 + 0.62 * np.clip(np.minimum(t, 1 - t) * L / 0.4, 0, 1) ** 0.7)       # bunched to a cord where it is tied
    wd = wd * (1 + 0.07 * np.sin(t * L * 3.1 + rng.uniform(0, 6)))
    ac = (np.cos(ang)[:, None] * up[None] + np.sin(ang)[:, None] * side[None]) * wd[:, None]
    mb.ribbon(pts, ac, mat, u0=u0)
    return L


def tape_tail(mb, length, rng, width=0.07, mat=0, bend=0.25):
    """a torn end hanging from the origin along -Z"""
    n = max(5, int(length / 0.06))
    t = np.linspace(0, 1, n + 1)
    ph = rng.uniform(0, 6, 3)
    pts = np.stack([bend * length * t ** 2 * math.cos(ph[0]) + 0.02 * np.sin(t * 7 + ph[1]),
                    bend * length * t ** 2 * math.sin(ph[0]) + 0.02 * np.sin(t * 5 + ph[2]), -length * t], 1)
    ang = ph[1] + 2.2 * t + 0.6 * np.sin(t * 6 + ph[2])
    ac = np.stack([np.cos(ang), np.sin(ang), 0.25 * np.sin(t * 4)], 1) * width
    mb.ribbon(pts, ac, mat)


def tape_on_ground(mb, a, way, length, rng, mat=0, width=0.07):
    """a torn end lying on the ground from the world point a (on the ground) roughly along `way`"""
    n = int(length / 0.12) + 2
    way = unit(way)
    side = unit(np.cross(way, (0, 0, 1.0)))
    pts, p = [], np.asarray(a, float).copy()
    h = rng.uniform(0, 6)
    for i in range(n):
        q = p.copy()
        q[2] = float(C.height(q[:2])) + 0.02 + 0.03 * abs(math.sin(i * 0.9 + h))
        pts.append(q)
        p = p + (way * math.cos(0.7 * math.sin(i * 0.5 + h)) + side * math.sin(0.7 * math.sin(i * 0.5 + h))) * 0.12
    pts = np.array(pts)
    ang = 1.2 * np.sin(np.arange(n) * 0.8 + h)
    ac = (np.cos(ang)[:, None] * side[None] + np.sin(ang)[:, None] * np.array([0, 0, 0.6])[None]) * width
    mb.ribbon(pts, ac, mat)


def stake(mb, s, d, rng, h=1.0, mat=0, lean=0.12, sz=0.04):
    """a sawn stake driven into the ground; returns the world point of its top"""
    M = FR(s, d, rng.uniform(0, 3)) @ K.rot('x', rng.normal(0, lean)) @ K.rot('y', rng.normal(0, lean))


    r2 = np.random.default_rng(int(abs(s * 977.0 + d * 131.0 + h * 53.0)) % 1000003)
    sx, sy = sz * r2.uniform(0.85, 1.25), sz * r2.uniform(0.7, 1.0)
    zk = h * r2.uniform(0.35, 0.6)                                             # where it bows
    M2 = M @ K.tr(0, 0, zk) @ K.rot('x', r2.normal(0, 0.03)) @ K.rot('y', r2.normal(0, 0.03))
    M3 = M2 @ K.tr(0, 0, h - zk - 0.012) @ K.rot('x', r2.normal(0, 0.22)) @ K.rot('y', r2.normal(0, 0.22))
    tp, bx, by = r2.uniform(0.9, 1.0), r2.uniform(1.05, 1.22), r2.uniform(1.05, 1.22)
    q = np.array([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)])
    ring = lambda Mq, kx, ky, z: K.xf(Mq, np.stack([q[:, 0] * sx * kx, q[:, 1] * sy * ky, np.full(4, z)], 1))
    levels = [(ring(M, 1, 1, -0.12), -0.12), (ring(M, 1, 1, zk), zk), (ring(M2, tp, tp, h - zk - 0.012), h - 0.012),
              (ring(M3, bx, by, -0.004), h - 0.008), (ring(M3, bx * 0.8, by * 0.8, 0.012), h + 0.004)]     # one skin (one island: one colour), the burr of the hammer on top
    V = np.concatenate([lv[0] for lv in levels])
    uv = np.concatenate([np.stack([(q[:, 0] + q[:, 1]) * sx, np.full(4, lv[1])], 1) for lv in levels])
    F = [(i * 4 + j, i * 4 + (j + 1) % 4, (i + 1) * 4 + (j + 1) % 4, (i + 1) * 4 + j) for i in range(len(levels) - 1) for j in range(4)]
    F.append((16, 17, 18, 19))
    mb.add(V, F, mat, uv)
    return K.xf(M, [(0, 0, h - 0.05)])[0]


def drape(mb, w_top, w_bot, length, rng, mat=0, nfold=2.5, depth=0.03, nu=14, nv=10, band_rows=(), band_mat=1, origin=(0, 0, 0), yaw=0.0):
    """a limp cloth hanging from a line at the origin, in folds"""
    u = np.linspace(-0.5, 0.5, nu)
    v = np.linspace(0, 1, nv)
    U, V = np.meshgrid(u, v)
    ph = rng.uniform(0, 6, 3)
    wd = w_top + (w_bot - w_top) * V
    X = U * wd
    Y = depth * np.sin(U * nfold * 2 * math.pi + ph[0] + V * 1.3) * (0.35 + 0.65 * V) + 0.012 * np.sin(U * 23 + V * 9 + ph[1])
    Z = -V * length - 0.015 * np.sin(U * 9 + ph[2]) * V
    P = np.stack([X, Y, Z], 2).reshape(-1, 3)
    P = P @ K.rot('z', yaw)[:3, :3].T + np.asarray(origin, float)
    uv = np.stack([U * wd, V * length], 2).reshape(-1, 2)
    F, FM = [], []
    for j in range(nv - 1):
        for i in range(nu - 1):
            F.append((j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i))
            FM.append(band_mat if j in band_rows else mat)
    mb.add(P, F, FM, uv)


def blob(mb, c, size, rng, mat=0, n=3):
    """a tuft (wool on a wire): a few soft lumps"""
    c = np.asarray(c, float)
    cs = c[None] + rng.normal(0, 1, (n, 3)) * np.asarray(size) * 0.45
    hs = np.abs(rng.normal(1, 0.25, (n, 3))) * np.asarray(size) * 0.6
    R = np.broadcast_to(np.eye(3), (n, 3, 3))
    mb.stones(cs, hs, R, rng, mat, round_=0.9, jit=0.22)


# ------------------------------------------------------------------------------------------------ the fence
def fence(m, name="fence", s_rng=FENCE_S, n=N_FENCE_POSTS, d0=FENCE_D, seed=1, N_SNAPPED=N_SNAPPED, N_SLACK=N_SLACK, N_REPLACED=N_REPLACED, tall=FENCE_TALL):
    """a post-and-wire fence along the route; tall = 1: a stock fence of 1.1 m; 1.75: a deer fence of 1.9 m"""
    rng = np.random.default_rng(SEED + seed)
    ss = np.linspace(s_rng[0], s_rng[1], n) + rng.uniform(-0.28, 0.28, n)
    dd = d0 + 0.15 * np.sin(ss / 11.0) + rng.normal(0, 0.035, n)
    G0 = gp(ss, dd)
    Fr = np.asarray(C.frame(ss, W.place_d(dd, 1.6)), float).reshape(n, 4, 4)
    snapped = set(int(i) for i in rng.choice(np.arange(4, n - 4, 3), N_SNAPPED, replace=False))
    replaced = set(int(i) for i in rng.choice(np.arange(2, n - 2), N_REPLACED + 3, replace=False)) - snapped
    replaced = set(sorted(replaced)[:N_REPLACED])
    slack = set(int(i) for i in rng.choice(np.arange(1, n - 2), N_SLACK, replace=False)) | snapped | {i - 1 for i in snapped}
    mb = K.MB()
    OLD, NEW, WIRE, WOOL = 0, 1, 2, 3
    NET = np.array([0.07, 0.17, 0.28, 0.40, 0.53, 0.67, 0.82, 0.99]) * tall    # 7 line wires of the net, and the top wire
    att = np.zeros((n, len(NET), 3))
    for i in range(n):
        R3 = Fr[i][:3, :3]
        big = rng.random() < 0.17
        la, lo = rng.normal(0, 0.05 + 0.13 * big), rng.normal(0.035, 0.06 + 0.12 * big)
        ax = R3 @ unit((la, lo, 1.0))
        h, r = rng.uniform(1.03, 1.22) * tall, rng.uniform(0.038, 0.052)
        road = -R3[:, 1]                                                       # towards the road: the wire's side
        if i in (0, n - 1):                                                    # straining posts with a strut
            h, r = 1.38 * tall, 0.075
            ax = R3 @ unit((0.02 * (1 if i else -1), 0.02, 1.0))
            sdir = R3[:, 0] * (1 if i == 0 else -1)
            mb.cyl(G0[i] + ax * 0.95 * tall + sdir * 0.05, G0[i] + sdir * 1.7 * tall - (0, 0, 0.05), 0.04, n=7, mat=OLD, wob=0.08, rng=rng)
        if i in snapped:
            hs = rng.uniform(0.2, 0.38)
            mb.cyl(G0[i] - ax * 0.1, G0[i] + ax * hs, r, r * 0.9, n=7, mat=OLD, wob=0.1, rng=rng)
            for q in range(4):                                                 # the splintered break
                o = R3 @ np.array([rng.uniform(-r, r) * 0.6, rng.uniform(-r, r) * 0.6, 0.0])
                mb.cyl(G0[i] + ax * (hs - 0.02) + o, G0[i] + ax * (hs + rng.uniform(0.04, 0.12)) + o * 1.4, 0.011, 0.002, n=4, mat=NEW)
            tilt = rng.uniform(0.75, 1.1) * rng.choice([-1, 1])
            ax2 = unit(R3 @ np.array([math.sin(tilt), rng.normal(-0.25, 0.1), math.cos(tilt)]))
            pc = G0[i] + np.array([0, 0, 0.55 * tall]) + road * 0.12 + R3[:, 0] * 0.3 * np.sign(tilt)
            mb.cyl(pc - ax2 * 0.42 * tall, pc + ax2 * (h - hs - 0.42 * tall), r, r * 0.9, n=7, mat=OLD, wob=0.1, rng=rng)
            for k, hk in enumerate(NET):
                att[i, k] = pc + ax2 * (hk - 0.5 * tall) * 0.85 + road * r
        else:
            square = i in replaced
            if square:
                Mx = np.eye(4)
                Mx[:3, 2] = ax
                Mx[:3, 0] = unit(np.cross(R3[:, 1], ax))
                Mx[:3, 1] = np.cross(ax, Mx[:3, 0])
                Mx[:3, 3] = G0[i]
                mb.box(Mx, 0.075, 0.075, h + 0.22, NEW, z0=-0.1)
            else:
                mb.cyl(G0[i] - ax * 0.1, G0[i] + ax * h, r, r * rng.uniform(0.8, 0.95), n=7, mat=OLD, wob=0.1, rng=rng, rings=2)
            for k, hk in enumerate(NET):
                att[i, k] = G0[i] + ax * hk + road * (r + 0.002)
    # the wires: every line wire is one run through all the posts
    SUB = 8
    t = np.linspace(0, 1, SUB + 1)[:-1]
    lines = [[] for _ in NET]
    wool_at = []
    for i in range(n - 1):
        sl = i in slack
        sag = rng.uniform(0.07, 0.2) if sl else rng.uniform(0.008, 0.03)
        bulge = rng.normal(0, 0.05 if sl else 0.012)
        road = -Fr[i][:3, 1]
        for k in range(len(NET)):
            a, b = att[i, k], att[i + 1, k]
            kk = (1.6 if (k == len(NET) - 1 and sl) else 1.0) * (0.6 + 0.4 * k / len(NET))
            p = a[None] * (1 - t)[:, None] + b[None] * t[:, None]
            w = 4 * t * (1 - t)
            p[:, 2] -= sag * kk * w
            p += road[None] * (bulge * w)[:, None]
            lines[k].append(p)
        if sl and len(wool_at) < N_SLACK:
            wool_at.append((i, rng.integers(2, SUB - 1), rng.integers(4, len(NET))))
    for k in range(len(NET)):
        lines[k].append(att[n - 1, k][None])
        lines[k] = np.concatenate(lines[k])
        mb.tube(lines[k], 0.0019 if k in (0, len(NET) - 2, len(NET) - 1) else 0.0015, 3, WIRE)
    m_tot = len(lines[0])
    for j in range(m_tot):                                                     # the net's upright stay wires
        if j % SUB == 0:
            continue
        mb.tube(np.array([lines[0][j], lines[3][j], lines[6][j]]), 0.0013, 3, WIRE)
    for i, j, k in wool_at:                                                    # wool caught where the wire hangs slack
        p = lines[k][i * SUB + j]
        blob(mb, p - (0, 0, 0.022), (0.022, 0.012, 0.034), rng, WOOL, n=4)
    # mended: a lath wired across one broken stake, a coil of spare wire hung on another
    i = sorted(snapped)[0] + 1
    p = G0[i] + (0, 0, 0.75)
    th = np.linspace(0, 2 * math.pi * 3, 40)
    R3 = Fr[i][:3, :3]
    coil = p[None] + (np.cos(th)[:, None] * R3[:, 0][None] + np.sin(th)[:, None] * np.array([0, 0, 1.0])[None]) * (0.14 + 0.004 * th[:, None]) - R3[:, 1][None] * (0.06 + 0.002 * th[:, None])
    mb.tube(coil - (0, 0, 0.16), 0.002, 3, WIRE)
    for i in list(rng.choice(np.arange(1, n - 1), min(3, n - 2), replace=False)):          # blue baler twine round a post where a wire was tied back
        ax = unit(att[i, 6] - att[i, 1])
        th = np.linspace(0, 2 * math.pi * 2.5, 30)
        e1 = Fr[i][:3, 0]
        e2 = unit(np.cross(ax, e1))
        c0 = att[i, 5] + Fr[i][:3, 1] * 0.045
        ring = c0[None] + (np.cos(th)[:, None] * e1[None] + np.sin(th)[:, None] * e2[None]) * 0.052 + ax[None] * (th[:, None] * 0.004)
        mb.tube(np.concatenate([ring, [ring[-1] - (0, 0, 0.12) - e1 * 0.03]]), 0.003, 3, 4)
    return mb.obj(ID + "_" + name, [m['wood_old'], m['wood_new'], m['wire'], m['wool'], m['twine']], origin=G0[0])


# ------------------------------------------------------------------------------------------------ signs on stakes
S_WOOD, S_YEL, S_BLACK, S_RED, S_WHITE, S_GALV, S_BLEACH, S_GREEN, S_TAPE = range(9)


def sign_mats(m):
    return [m['wood_stake'], m['yellow'], m['black'], m['redboard'], m['whiteboard'], m['galv'], m['bleached'], m['oldgreen'], m['tape']]


def arrow_shape(angle_deg, k=1.0):
    V = np.array([(-0.19, -0.045), (0.03, -0.045), (0.03, 0.045), (-0.19, 0.045), (0.03, -0.13), (0.2, 0.0), (0.03, 0.13)]) * k
    a = math.radians(angle_deg)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    return V @ R.T, [(0, 1, 2, 3), (4, 5, 6)]


def sign(m, name, s, d, kind='arrow', label=None, yaw=0.0, lean=(0.0, 0.0), zc=0.8, w=0.5, h=0.5, crook=0.0, ties=False,
         board=S_YEL, ink=S_BLACK, arrow=0.0, post='stake', size=0.16, rng=None):
    """a board on a stake, facing the car that comes (local -X), turned by yaw towards the road"""
    M0 = FR(s, d, yaw)
    M = M0 @ K.rot('x', lean[0]) @ K.rot('y', lean[1])
    mb = K.MB()
    sh = zc + h / 2 + (0.07 if post == 'stake' else 0.02)
    if post == 'stake':
        mb.box(M @ K.tr(0.026, 0.01, 0), 0.045, 0.045, sh + 0.12, S_WOOD, z0=-0.12)
    else:
        mb.cyl(K.xf(M, [(0.03, 0, -0.1)])[0], K.xf(M, [(0.03, 0, sh)])[0], 0.024, n=10, mat=S_GALV)
    B = M @ K.tr(0, 0, zc) @ K.rot('x', crook)

    def put(V, F, mat, off=(0.0, 0.0), eps=0.0012):
        V = np.asarray(V, float)
        P = np.stack([np.full(len(V), -0.006 - eps), -(V[:, 0] + off[0]), V[:, 1] + off[1]], 1)
        mb.add(K.xf(B, P), F, mat, np.stack([V[:, 0], V[:, 1] + 1.0], 1))

    if kind == 'disc':                                                         # the no-entry disc: red, a white bar
        c0, c1 = K.xf(B, [(-0.006, 0, 0), (0.0, 0, 0)])
        mb.cyl(c0, c1, w / 2, n=28, mat=S_RED)
        put([(-w * 0.36, -w * 0.075), (w * 0.36, -w * 0.075), (w * 0.36, w * 0.075), (-w * 0.36, w * 0.075)], [(0, 1, 2, 3)], S_WHITE)
    elif kind == 'ring':                                                       # white disc with a red ring (at the stack)
        c0, c1 = K.xf(B, [(-0.006, 0, 0), (0.0, 0, 0)])
        mb.cyl(c0, c1, w / 2, n=28, mat=S_RED)
        th = np.arange(24) * (2 * math.pi / 24)
        Vd = np.concatenate([np.stack([np.cos(th), np.sin(th)], 1) * w * 0.37, [(0, 0)]])
        put(Vd, [(j, (j + 1) % 24, 24) for j in range(24)], S_WHITE)
        put([(-w * 0.3, -0.02), (w * 0.3, -0.02), (w * 0.3, 0.02), (-w * 0.3, 0.02)], [(0, 1, 2, 3)], S_BLACK, eps=0.002)
    else:
        mb.box(B @ K.tr(-0.003, 0, 0), 0.006, w, h, board, z0=-h / 2)
        if kind == 'arrow':
            V, F = arrow_shape(arrow, k=w / 0.5)
            put(V, F, ink)
        if label:
            V, F = K.text(label, size=size)
            put(V[:, :2], F, ink, off=(0, -h * 0.30 if kind == 'arrow' else 0.0), eps=0.0016)
    if ties:                                                                   # two cable ties through the board, tails out
        for zz in (h * 0.32, -h * 0.34):
            p = K.xf(B, [(-0.0075, -0.035, zz), (-0.0075, 0.045, zz), (-0.03, 0.075, zz + 0.035), (0.05, 0.0, zz), (0.05, -0.035, zz)])
            mb.tube(p[:2], 0.0022, 4, S_BLACK)
            mb.tube(p[1:3], 0.0018, 4, S_BLACK)
    else:
        for yy, zz in ((0.0, h * 0.3), (0.0, -h * 0.3)):
            p = K.xf(B, [(-0.0062, yy, zz), (-0.011, yy, zz)])
            mb.cyl(p[0], p[1], 0.007, n=6, mat=S_GALV)
    return mb, M0, B


def boards(m):
    rng = np.random.default_rng(SEED + 2)
    sm = sign_mats(m)
    for i, (s, d, ang, col, tied) in enumerate(ARROWS):
        side = 1 if d > 0 else -1
        mb, M0, B = sign(m, "arrow_%d" % i, s, d, 'arrow', yaw=side * rng.uniform(0.15, 0.4), lean=(rng.normal(0, 0.05), rng.normal(0, 0.05)),
                         zc=rng.uniform(0.7, 0.85), crook=(rng.choice([-1, 1]) * rng.uniform(0.2, 0.33) if tied else rng.normal(0, 0.03)), ties=tied,
                         board=S_YEL if col == 'yellow' else S_RED, ink=S_BLACK if col == 'yellow' else S_WHITE, arrow=ang)
        mb.obj(ID + "_arrow_board_%d" % i, sm, origin=M0[:3, 3], sharp=30)
    for i, (s, d, word) in enumerate(DIST_BOARDS):
        side = 1 if d > 0 else -1
        mb, M0, B = sign(m, "dist_%d" % i, s, d, 'text', label=word, yaw=side * rng.uniform(0.1, 0.35), lean=(rng.normal(0, 0.06), rng.normal(0.03, 0.06)),
                         zc=rng.uniform(0.62, 0.78), w=0.52, h=0.36, crook=rng.normal(0, 0.05), ties=(i == 1), board=S_YEL, size=0.2)
        mb.obj(ID + "_distance_board_%d" % i, sm, origin=M0[:3, 3], sharp=30)


# ------------------------------------------------------------------------------------------------ the taped junction
def junction(m):
    rng = np.random.default_rng(SEED + 3)
    a = math.radians(SIDE_ROAD_DEG)
    ca, sa = math.cos(a), math.sin(a)
    s_ax = lambda d: JUNCTION_S + (d - 1.8) * ca / sa
    s_near = lambda d: s_ax(d) - 2.3 - 7.0 * np.exp(-(d - 1.8) / sa / 4.0)
    s_far = lambda d: s_ax(d) + 2.3 + 3.2 * np.exp(-(d - 1.8) / sa / 2.4)
    # ---- the apron: a sheet on the ground that bridges the ditch (a pipe carries the ditch under it)
    nr, nc = 64, 26
    D = np.concatenate([[1.72, 1.8, 2.0], np.linspace(2.25, 1.8 + SIDE_ROAD_LEN * sa, nr - 3)])
    q = np.linspace(0, 1, nc)
    Dg = np.repeat(D[:, None], nc, 1)
    Sg = s_near(Dg) * (1 - q)[None, :] + s_far(Dg) * q[None, :]
    Sg += 0.25 * np.sin(Dg * 1.7 + q[None, :] * 40) * ((q[None, :] < 0.05) | (q[None, :] > 0.95))        # a ragged edge
    P = gp(Sg, Dg)

    def sheet_z(S, D):
        """the top of the made ground: over every lip within a hand's reach (so no ground stands through the sheet whatever
        the grid of the ground mesh), a low hump over the pipe in the ditch, 4 mm up at the tarmac and 45 mm farther out"""
        z0 = gp(S, D)[..., 2]
        zg = z0
        for ds_, dd_ in ((0.3, 0.0), (-0.3, 0.0), (0.0, 0.25), (0.0, -0.25)):
            zg = np.maximum(zg, gp(S + ds_, np.maximum(D + dd_, 1.72))[..., 2])
        w = np.clip((D - 2.0) / 0.6, 0, 1)
        zg = z0 * (1 - w) + zg * w
        zin, zout = gp(S, 2.85)[..., 2], gp(S, 4.5)[..., 2]
        tt = np.clip((D - 2.85) / 1.65, 0, 1)
        zb = zin * (1 - tt) + zout * tt + 0.05 * np.sin(np.pi * tt)
        zz = np.where((D > 2.85) & (D < 4.5), np.maximum(zg, zb), zg)
        return zz + np.clip((D - 1.72) / 0.6, 0, 1) * 0.041 + 0.004

    z = sheet_z(Sg, Dg)
    edge = np.zeros_like(z, bool)
    edge[:, 0] = edge[:, -1] = True
    edge[-1, :] = True
    z = np.where(edge, P[..., 2] - 0.04, z)
    P[..., 2] = z
    uv = np.stack([(Sg - s_ax(Dg)) * sa, Dg - 1.8], 2).reshape(-1, 2)
    F = [(i * nc + j, i * nc + j + 1, (i + 1) * nc + j + 1, (i + 1) * nc + j) for i in range(nr - 1) for j in range(nc - 1)]
    mb = K.MB()
    mb.add(P.reshape(-1, 3), F, 0, uv)
    for sgn, sfun in ((-1, s_near), (1, s_far)):                               # the pipe's two ends in the ditch
        s0 = float(sfun(3.6))
        p0, p1 = gp(s0 - sgn * 0.8, 3.6, 0.19), gp(s0 + sgn * 0.3, 3.6, 0.17)
        mb.cyl(p0, p1, 0.17, n=14, mat=1, capmat=2)
        mb.cyl(p1 - (p1 - p0) * 0.02, p1 + (p1 - p0) * 0.001, 0.14, n=14, mat=2)
    ns = 90                                                                    # loose stones on it, most along its edges and its middle
    dq = 2.3 + np.abs(rng.normal(0, 6.0, ns))
    qq = np.clip(np.where(rng.random(ns) < 0.6, rng.choice([0.06, 0.5, 0.94], ns) + rng.normal(0, 0.05, ns), rng.random(ns)), 0.03, 0.97)
    dq = np.clip(dq, 2.3, 1.8 + SIDE_ROAD_LEN * sa - 1.0)
    sq = s_near(dq) * (1 - qq) + s_far(dq) * qq
    Pq = gp(sq, dq)
    Pq[:, 2] = sheet_z(sq, dq) + 0.004
    hq = np.abs(rng.normal(0.016, 0.012, (ns, 3))) + 0.007
    hq[:, 2] *= 0.6
    mb.stones(Pq, hq, np.stack([K.rot('z', a_)[:3, :3] for a_ in rng.uniform(0, 6, ns)]), rng, 3, round_=0.4, jit=0.15)
    hs0, hd0, Rh, Hh = W.place_s(155.9), 10.7, 1.35, 0.62                                   # a heap of road stone left by the track
    rr_ = np.linspace(0, 1, 9)[1:]
    thh = np.arange(22) * (2 * math.pi / 22)
    Rg, Tg = np.meshgrid(rr_, thh, indexing='ij')
    wobh = 1 + 0.18 * np.sin(Tg * 3 + 1.0) + 0.08 * np.sin(Tg * 7)
    Ph = gp(hs0 + Rg * Rh * wobh * np.cos(Tg), hd0 + Rg * Rh * wobh * np.sin(Tg) * 0.8)
    Ph[..., 2] += Hh * np.clip(1 - Rg ** 1.5, 0, 1) * (1 + 0.12 * np.sin(Tg * 5 + Rg * 9)) - 0.03 * (Rg > 0.95)
    apex = gp(hs0, hd0, Hh)
    Vh = np.concatenate([Ph.reshape(-1, 3), apex[None]])
    Fh = [(i * 22 + j, i * 22 + (j + 1) % 22, (i + 1) * 22 + (j + 1) % 22, (i + 1) * 22 + j) for i in range(7) for j in range(22)]
    Fh += [(8 * 22, (j + 1) % 22, j) for j in range(22)]
    mb.add(Vh, Fh, 4, np.stack([Vh[:, 0], Vh[:, 1]], 1))
    nh = 60
    ah, rh_ = rng.uniform(0, 6.28, nh), Rh * np.abs(rng.normal(0.9, 0.35, nh))
    Pk = gp(hs0 + rh_ * np.cos(ah), hd0 + rh_ * np.sin(ah) * 0.8)
    Pk[:, 2] += Hh * np.clip(1 - (rh_ / Rh) ** 1.5, 0, 1) + 0.01
    hk = np.abs(rng.normal(0.022, 0.012, (nh, 3))) + 0.008
    mb.stones(Pk, hk, np.stack([K.rot('z', a_)[:3, :3] for a_ in ah]), rng, 3, round_=0.35, jit=0.16)
    org = gp(JUNCTION_S, 1.8)
    mb.obj(ID + "_junction_apron", [m['apron'], m['pipe'], m['dark'], m['gravel'], m['heap']], origin=org, sharp=60)

    # ---- tape across the mouth: stake, a lath stuck in a cone-less tyre, flag pole
    sm = sign_mats(m)
    mb = K.MB()
    A = stake(mb, W.place_s(149.3), 5.15, rng, h=1.05, lean=0.16)
    Mp = FR(W.place_s(167.6), 2.9) @ K.rot('x', -0.05) @ K.rot('y', 0.06)                # the flag pole at the far corner
    mb.cyl(K.xf(Mp, [(0, 0, -0.15)])[0], K.xf(Mp, [(0, 0, 1.46)])[0], 0.016, n=8, mat=S_GALV)
    Bt = K.xf(Mp, [(0, 0, 1.0)])[0]
    top = K.xf(Mp, [(0, 0, 1.42)])[0]
    L1 = tape_span(mb, A + (0, 0, -0.08), Bt, rng, sag=0.2, mat=S_TAPE)
    for p in (A + (0, 0, -0.08), Bt):                                          # the knots
        blob(mb, p, (0.035, 0.035, 0.045), rng, S_TAPE, n=2)
    A2 = stake(mb, W.place_s(151.9), 7.9, rng, h=0.95, lean=0.2)                          # a second, lower run back along the near edge
    tape_span(mb, A + (0, 0, -0.3), A2 + (0, 0, -0.1), rng, sag=0.1, mat=S_TAPE)
    tape_on_ground(mb, gp(W.place_s(149.3), 5.0) , gp(W.place_s(156.5), 4.3) - gp(W.place_s(149.3), 5.0), 3.4, rng, S_TAPE)      # the torn lower strand
    flutter(mb.obj(ID + "_junction_tape", sm, origin=A, sharp=30), S_TAPE, [A + (0, 0, -0.08), Bt, A + (0, 0, -0.3), A2 + (0, 0, -0.1)])
    lb = K.MB()
    tape_tail(lb, 0.85, rng, mat=0)
    loose("tape_junction_stake", lb, [m['tape']], A + (0, 0, -0.3), 0.85)
    lb = K.MB()
    tape_tail(lb, 0.6, rng, mat=0)
    loose("tape_junction_pole", lb, [m['tape']], Bt, 0.6)
    lb = K.MB()                                                                # the flag: limp and wet on its pole
    drape(lb, 0.10, 0.30, 0.40, rng, mat=0, nfold=2.2, depth=0.035)
    loose("flag_junction", lb, [m['flag']], top, 0.40)


    M0 = FR(W.place_s(152.6), 6.6, 0.75)
    M = M0 @ K.rot('y', 0.06)
    mb = K.MB()
    for yy in (-0.36, 0.36):
        mb.box(M @ K.tr(0.045, yy, 0) @ K.rot('x', 0.03 * yy), 0.07, 0.07, 1.55, 0, z0=-0.1)
    mb.box(M @ K.tr(-0.008, 0, 0.95) @ K.rot('x', -0.03), 0.012, 0.95, 0.6, S_GREEN, z0=-0.3)
    V, F = K.text("KELD RIGG", size=0.085)
    P3 = np.stack([np.full(len(V), -0.0155), -V[:, 0], V[:, 1] + 1.14], 1)
    mb.add(K.xf(M @ K.rot('x', -0.03), P3), F, S_WHITE)
    Bn = M @ K.tr(-0.016, 0.1, 0.9) @ K.rot('x', 0.07)
    mb.box(Bn @ K.tr(-0.004, 0, 0), 0.008, 0.6, 0.36, S_BLEACH, z0=-0.18)
    V, F = K.text("NO ROAD", size=0.11)
    mb.add(K.xf(Bn, np.stack([np.full(len(V), -0.0092), -V[:, 0], V[:, 1]], 1)), F, S_WHITE)
    for yy in (-0.26, 0.26):
        for zz in (-0.14, 0.14):
            p = K.xf(Bn, [(-0.008, yy, zz), (-0.014, yy, zz)])
            mb.cyl(p[0], p[1], 0.009, n=6, mat=S_GALV)
    sm2 = list(sm)
    sm2[0] = m['wood_old']
    mb.obj(ID + "_old_sign", sm2, origin=M0[:3, 3], sharp=30)

    # ---- the weld-mesh barrier across the side road, 13 m in; one leaf ajar
    t = 9.5
    c = (JUNCTION_S + t * ca, 1.8 + t * sa)
    ends = [gp(c[0] + k * sa, c[1] - k * ca) for k in (2.7, 0.0, -2.7)]
    mb = K.MB()
    for e in ends:
        mb.cyl(e - (0, 0, 0.1), e + (0, 0, 2.15), 0.03, n=10, mat=0)
        mb.box(frame_from(e, e + (1, 0, 0)), 0.3, 0.3, 0.16, 2, z0=-0.06)
    for k in range(2):
        Mg = frame_from(ends[k], ends[k + 1]) @ K.tr(0.05, 0, 0.12)
        if k == 1:
            Mg = Mg @ K.rot('z', 0.2) @ K.rot('y', 0.02)
        Lp, Hp = 2.58, 1.9
        fr = [(0, 0, 0), (Lp, 0, 0), (Lp, 0, Hp), (0, 0, Hp), (0, 0, 0)]
        for i in range(4):
            p = K.xf(Mg, [fr[i], fr[i + 1]])
            mb.cyl(p[0], p[1], 0.021, n=8, mat=0)
        p = K.xf(Mg, [(0, 0, Hp * 0.52), (Lp, 0, Hp * 0.52)])
        mb.cyl(p[0], p[1], 0.016, n=8, mat=0)
        if k == 1:
            p = K.xf(Mg, [(0.02, 0, 0.03), (Lp - 0.02, 0, Hp * 0.52)])
            mb.cyl(p[0], p[1], 0.012, n=6, mat=0)
        for x in np.arange(0.06, Lp, 0.075):
            mb.tube(K.xf(Mg, [(x, 0.004, 0), (x, 0.004, Hp)]), 0.0028, 3, 0)
        for zz in np.arange(0.12, Hp, 0.24):
            mb.tube(K.xf(Mg, [(0, -0.002, zz), (Lp, -0.002, zz)]), 0.003, 3, 0)
    mb.obj(ID + "_junction_barrier", [m['galv'], m['wire'], m['concrete_raw']], origin=ends[1], sharp=30)
    Bd = frame_from(ends[0], ends[1]) @ K.tr(1.5, 0.012, 1.3) @ K.rot('y', 0.14) @ K.rot('x', -0.05)      # local +Y looks down the side road to the junction
    db = K.MB()
    c = K.xf(Bd, [(0, 0.0, 0), (0, 0.006, 0)])
    db.cyl(c[0], c[1], 0.21, n=28, mat=S_RED)
    db.add(K.xf(Bd, [(-0.15, 0.0075, 0.032), (0.15, 0.0075, 0.032), (0.15, 0.0075, -0.032), (-0.15, 0.0075, -0.032)]), [(0, 1, 2, 3)], S_WHITE)
    for xx, zz in ((-0.11, 0.165), (0.1, -0.17), (0.17, 0.1)):                 # tie wire through the disc and round a mesh wire, the ends twisted
        q = K.xf(Bd, [(xx, 0.0085, zz), (xx + 0.004, -0.012, zz + 0.006), (xx + 0.02, -0.02, zz + 0.03), (xx + 0.012, -0.045, zz + 0.05)])
        db.tube(q, 0.0016, 4, S_GALV)
    db.obj(ID + "_no_entry_disc", sm, origin=K.xf(Bd, [(0, 0, 0)])[0], sharp=30)


# ------------------------------------------------------------------------------------------------ marker posts
def posts(m):
    rng = np.random.default_rng(SEED + 4)
    for i, (s, d, how) in enumerate(RED_POSTS):                               # red plastic marker posts, a pale band at the top
        mb = K.MB()
        M0 = FR(s, d, rng.uniform(0, 6))
        if how == 'flat':                                                      # knocked flat by a car, pushed into the verge
            M = FR(s, d - 0.3, 0.85, z=0.045) @ K.rot('y', math.pi / 2 + 0.03)      # lies across the verge, its top over the ditch's lip
        else:
            M = M0 @ K.rot('x', rng.normal(0, 0.07)) @ K.rot('y', rng.normal(0.04, 0.08))
        p = K.xf(M, [(0, 0, -0.1), (0, 0, 1.02), (0, 0, 1.045)])
        if i == 2:
            kk = K.rot('x', 0.19) @ K.rot('y', -0.07)
            p = list(K.xf(M, [(0, 0, -0.1), (0, 0, 0.27)])) + list(K.xf(M @ K.tr(0, 0, 0.27) @ kk, [(0, 0, -0.004), (0, 0, 0.75), (0, 0, 0.775)]))
            mb.cyl(p[0], p[1], 0.04, 0.039, n=12, mat=0, rings=2, caps=False)
            mb.cyl(p[2], p[3], 0.039, 0.037, n=12, mat=0, rings=2, v0=0.37, caps=False)
            mb.cyl(p[3], p[4], 0.037, 0.02, n=12, mat=0, v0=1.12)
        else:
            mb.cyl(p[0], p[1], 0.04, 0.037, n=12, mat=0, rings=3)
            mb.cyl(p[1], p[2], 0.037, 0.02, n=12, mat=0, v0=1.12)
        if how == 'flat':
            mb.box(FR(s - 0.55, d - 0.05, 0.2), 0.16, 0.16, 0.05, 1, z0=-0.02)   # its torn foot stays in the ground
        else:
            q = K.xf(M, [(0, 0, -0.03), (0, 0, 0.035), (0, 0, 0.06)])
            mb.cyl(q[0], q[1], 0.075, 0.066, n=12, mat=1)
            mb.cyl(q[1], q[2], 0.066, 0.046, n=12, mat=1)
        mb.obj(ID + "_red_post_%d" % i, [m['red_plastic'], m['black']], origin=M0[:3, 3])
    for i, (s, d) in enumerate(REDWHITE_POSTS):                               # timber posts painted red and white
        mb = K.MB()
        M0 = FR(s, d, rng.uniform(0, 6))
        M = M0 @ K.rot('x', rng.normal(0, 0.06)) @ K.rot('y', rng.normal(0, 0.06) + (0.3 if i == len(REDWHITE_POSTS) - 1 else 0))
        p = K.xf(M, [(0, 0, -0.12), (0, 0, rng.uniform(1.1, 1.22))])
        mb.cyl(p[0], p[1], 0.05, 0.046, n=10, mat=0, wob=0.05, rng=rng, rings=2)
        mb.obj(ID + "_redwhite_post_%d" % i, [m['redwhite']], origin=M0[:3, 3])
    for i, s in enumerate(BEND_MARKERS):
        mb = K.MB()
        d = -2.75 - rng.uniform(0, 0.15)
        M0 = FR(s, d, rng.uniform(0, 6))
        if i == 0:                                                             # one was hit: it lies in the grass, pointing away from the road
            M = FR(s, d - 0.5, 2.45, z=0.05) @ K.rot('y', math.pi / 2 - 0.05)
        else:
            M = M0 @ K.rot('x', rng.normal(0, 0.05)) @ K.rot('y', rng.normal(0.03, 0.06))
        H = rng.uniform(0.98, 1.06)
        p = K.xf(M, [(0, 0, -0.12), (0, 0, H), (0, 0, H + 0.02)])
        mb.cyl(p[0], p[1], 0.043, 0.04, n=12, mat=0, rings=3, v0=-0.12)
        mb.cyl(p[1], p[2], 0.04, 0.026, n=12, mat=0, v0=H)
        mb.obj(ID + "_bend_marker_%d" % i, [m['delineator'], m['wood_stake']], origin=M0[:3, 3], sharp=30)


def tyres(m):
    rng = np.random.default_rng(SEED + 5)
    prof = np.array([(0.19, -0.085), (0.25, -0.1), (0.305, -0.09), (0.32, -0.05), (0.325, 0.0), (0.32, 0.05), (0.305, 0.09), (0.25, 0.1), (0.19, 0.085),
                     (0.2, 0.06), (0.27, 0.07), (0.27, -0.07), (0.2, -0.06)])
    nseg = 28
    for i, (s, d) in enumerate(TYRES):
        M0 = FR(s, d, rng.uniform(0, 6), z=0.09)
        M = M0 @ K.rot('x', 0.42 + 0.1 * i) @ K.rot('y', rng.normal(0, 0.1))
        th = np.arange(nseg) * (2 * math.pi / nseg)
        V = np.stack([prof[None, :, 0] * np.cos(th)[:, None], prof[None, :, 0] * np.sin(th)[:, None], np.broadcast_to(prof[None, :, 1], (nseg, len(prof)))], 2).reshape(-1, 3)
        npf = len(prof)
        F = [(a * npf + b, ((a + 1) % nseg) * npf + b, ((a + 1) % nseg) * npf + (b + 1) % npf, a * npf + (b + 1) % npf) for a in range(nseg) for b in range(npf)]
        mb = K.MB()
        mb.add(K.xf(M, V), F, 0, np.stack([V[:, 0], V[:, 2] + 0.1], 1))
        if i == 1:                                                             # one was painted white once
            mb.M[:] = [1 if (k % npf) in (2, 3, 4, 5) and (k // npf) % 7 < 5 else 0 for k in range(len(mb.M))]
        mb.obj(ID + "_tyre_marker_%d" % i, [m['rubber'], m['whiteboard']], origin=M0[:3, 3], sharp=50)


# ------------------------------------------------------------------------------------------------ the white blocks
def _fbm(p, seed):
    r = np.random.default_rng(seed)
    out = np.zeros(len(p))
    for o in range(4):
        k = r.normal(0, 1, (3, 3)) * (3.0 * 2 ** o)
        ph = r.uniform(0, 6, 3)
        out += (np.sin(p @ k.T + ph).sum(1) / 3) * 0.5 ** o
    return out


def blocks(m):
    rng = np.random.default_rng(SEED + 6)
    for bi, (s, d, yaw) in enumerate(BLOCKS):
        sx, sy, sz = 1.0 + rng.uniform(-0.03, 0.08), 0.5 + rng.uniform(-0.02, 0.05), 0.7
        sx, sy, sz = sx * 1.2, sy * 1.2, sz * 1.14
        sx, sy = sy, sx                                                       # ... and stand ACROSS the verge, the long face to the car that comes (they stood end-on: a pillar in the picture)
        hx, hy, hz = sx / 2, sy / 2, sz / 2
        V, F = [], []
        nx, ny, nz = 20, 10, 14
        for ax, (na, nb) in ((0, (ny, nz)), (1, (nx, nz)), (2, (nx, ny))):
            for sg in (-1, 1):
                a = np.linspace(-1, 1, na + 1)
                b = np.linspace(-1, 1, nb + 1)
                Ag, Bg = np.meshgrid(a, b, indexing='ij')
                Pp = np.zeros((na + 1, nb + 1, 3))
                o = [i for i in range(3) if i != ax]
                Pp[..., ax] = sg
                Pp[..., o[0]] = Ag
                Pp[..., o[1]] = Bg
                k = len(V)
                V.extend(Pp.reshape(-1, 3))
                for i in range(na):
                    for j in range(nb):
                        q = [k + i * (nb + 1) + j, k + (i + 1) * (nb + 1) + j, k + (i + 1) * (nb + 1) + j + 1, k + i * (nb + 1) + j + 1]
                        e1, e2 = Pp[i + 1, j] - Pp[i, j], Pp[i + 1, j + 1] - Pp[i + 1, j]
                        if np.cross(e1, e2)[ax] * sg < 0:
                            q.reverse()
                        F.append(tuple(q))
        V = np.array(V) * (hx, hy, hz)
        rr = 0.03                                                             # the cast edge, rounded
        inner = np.clip(V, (-hx + rr, -hy + rr, -hz + rr), (hx - rr, hy - rr, hz - rr))
        dv = V - inner
        ln = np.linalg.norm(dv, axis=1, keepdims=True)
        V = inner + dv / np.maximum(ln, 1e-9) * rr
        nrm = dv / np.maximum(ln, 1e-9)
        V = V + nrm * (0.006 * _fbm(V * 1.5, 7 + bi) + 0.003 * _fbm(V * 9, 9 + bi))[:, None]
        # the corner a car met: towards the road and the cars that come (local -X, road side)
        road = -1 if d > 0 else 1
        corner = np.array([-hx, road * hy, hz])
        chip = np.zeros(len(V))
        for cn, depth, corner in ((unit((-1.0, road * 0.9, 0.75)), 0.115, corner), (unit((-1.0, road * 0.8, -0.9)), 0.06, corner * (1, 1, -1))):
            dist = (V - corner) @ cn + depth + 0.03 * _fbm(V * 5, 21 + bi) + 0.012 * _fbm(V * 17, 3 + bi)
            sel = dist > 0
            chip = np.maximum(chip, np.clip(0.5 + dist / 0.06, 0.0, 1.0))
            V[sel] -= cn[None] * dist[sel][:, None]
        cnr2 = np.array([hx, -road * hy, hz])                                  # an older, smaller loss at the far top corner
        dist = (V - cnr2) @ unit((1.0, -road * 1.0, 1.0)) + 0.06 + 0.02 * _fbm(V * 8, 5 + bi)
        sel = dist > 0
        chip = np.maximum(chip, np.clip(0.5 + dist / 0.06, 0.0, 1.0))
        V[sel] -= unit((1.0, -road * 1.0, 1.0))[None] * dist[sel][:, None]
        V[:, 2] += hz
        M0 = FR(s, d, yaw, z=-0.03)
        M = M0 @ K.rot('x', rng.normal(0, 0.03) + 0.03 * road) @ K.rot('y', rng.normal(0, 0.02))
        mb = K.MB()
        uv = np.stack([V[:, 0] + V[:, 1], V[:, 2]], 1)
        mb.add(K.xf(M, V), F, 0, uv, attr=chip)
        th = np.linspace(0, math.pi, 12)                                       # the lifting eye: a loop of rusty bar
        loop = np.stack([0.075 * np.cos(th) + 0.08 * rng.normal(0, 0.3), np.zeros(12) + 0.02, sz - 0.02 + 0.085 * np.sin(th)], 1)
        mb.tube(K.xf(M @ K.rot('z', 0.4), loop), 0.007, 6, 2)
        nrub = 9                                                               # what broke off lies beside it
        cs = K.xf(M0, np.stack([-hx - np.abs(rng.normal(0.1, 0.4, nrub)), road * (hy + rng.uniform(-0.2, 0.15, nrub)), np.full(nrub, 0.03)], 1))   # (on the verge: nothing on the tarmac)
        cs[:, 2] = np.array([float(C.height(c[:2])) for c in cs]) + 0.02
        hsz = np.abs(rng.normal(0.028, 0.014, (nrub, 3))) + 0.012
        hsz[:, 2] *= 0.6
        cs[:, 2] -= 0.008
        mb.stones(cs, hsz, np.stack([K.rot('z', a)[:3, :3] for a in rng.uniform(0, 6, nrub)]), rng, 1, round_=0.25, jit=0.06, cut=4, warp=0.14)
        mb.obj(ID + "_white_block_%s" % ("left" if d > 0 else "right"), [m['block_white'], m['concrete_raw'], m['rust']], origin=M0[:3, 3], sharp=50)


# ------------------------------------------------------------------------------------------------ the timber stack
def timber(m):
    rng = np.random.default_rng(SEED + 7)
    s, d, Lx, Ll, Hmax = STACK
    M0 = FR(s, d, rng.normal(0, 0.03))
    zc = [float(gp(s + a, d + b)[2]) for a in (-Lx / 2, Lx / 2) for b in (-Ll / 2, Ll / 2)]
    M0[2, 3] = min(zc) + 0.0
    mb = K.MB()
    BARK, END, SO, SB, SP = 0, 1, 2, 3, 4
    for yy in (-0.85, 0.9):                                                    # two bearers, so the ditch runs under
        p = K.xf(M0, [(-Lx / 2 - 0.3, yy, 0.08), (Lx / 2 + 0.2, yy + 0.1, 0.09)])
        mb.cyl(p[0], p[1], 0.085, 0.07, n=9, mat=BARK, capmat=END, wob=0.08, rng=rng)
    circ = []
    z0 = 0.17
    for _ in range(420):
        r = float(np.clip(rng.normal(0.135, 0.04), 0.075, 0.24))
        best = None
        for _try in range(14):
            x = rng.uniform(-Lx / 2 + r, Lx / 2 - r)
            z = z0 + r
            for (cx, cz, cr) in circ:
                dx = abs(x - cx)
                if dx < r + cr:
                    z = max(z, cz + math.sqrt((r + cr) ** 2 - dx * dx))
            if best is None or z < best[1]:
                best = (x, z)
        x, z = best
        if z + r > Hmax + z0 or abs(x) > Lx / 2 - 0.35 * (z - z0):
            continue
        circ.append((x, z, r))
    ends = []
    for (x, z, r) in circ:
        l = Ll + rng.normal(0, 0.06)
        y0 = -Ll / 2 + rng.normal(0, 0.07) + (rng.uniform(0.15, 0.4) if rng.random() < 0.1 else 0)
        skew = rng.normal(0, 0.012, 2)
        p = K.xf(M0, [(x, y0, z), (x + skew[0] * l, y0 + l, z + abs(skew[1]) * l * 0.3)])
        mb.cyl(p[0], p[1], r, r * rng.uniform(0.86, 0.97), n=(28 if r > 0.13 else 20), mat=BARK, capmat=END, wob=0.07, rng=rng)
        ends.append((x, y0, z, r))
    # sprayed numbers, letters and dots on some ends (the forester's tally)
    words = ["47", "3.1", "K", "12", "X", "208", "S", "9", "II", "5.4", "V", "31"]
    big = sorted(ends, key=lambda e: -e[3])[:40]
    pick = rng.choice(len(big), min(len(words), len(big)), replace=False)
    for wi, bi in enumerate(pick):
        x, y0, z, r = big[bi]
        V, F = K.text(words[wi], size=min(0.15, r * 0.95))
        a = rng.normal(0, 0.25)
        Rz = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        V2 = V[:, :2] @ Rz.T
        sc = min(1.0, 1.5 * r / max(np.abs(V2[:, 0]).max(), 1e-3))
        V2 = V2 * sc
        P3 = np.stack([x + V2[:, 0], np.full(len(V2), y0 - 0.004), z + V2[:, 1]], 1)
        mb.add(K.xf(M0, P3), F, (SO, SO, SB, SP)[wi % 4])
    for e in ends[::9]:                                                        # dots
        x, y0, z, r = e
        th = np.arange(8) * (math.pi / 4)
        Vd = np.concatenate([np.stack([x + 0.022 * np.cos(th), np.full(8, y0 - 0.004), z + 0.3 * r + 0.022 * np.sin(th)], 1), [(x, y0 - 0.004, z + 0.3 * r)]])
        mb.add(K.xf(M0, Vd), [(j, (j + 1) % 8, 8) for j in range(8)], SB)
    for _ in range(30):                                                        # bark, brash and offcuts on the ground round it
        x, y = rng.uniform(-Lx / 2 - 1.2, Lx / 2 + 1.2), rng.uniform(-Ll / 2 - 1.6, -Ll / 2 + 0.3)
        p = K.xf(M0, [(x, y, 0)])[0]
        p[2] = float(C.height(p[:2])) + 0.02
        dr = unit((rng.normal(0, 1), rng.normal(0, 1), 0.0))
        l = rng.uniform(0.2, 0.8)
        q = p + dr * l
        q[2] = float(C.height(q[:2])) + rng.uniform(0.015, 0.05)
        mb.cyl(p, q, rng.uniform(0.012, 0.035), rng.uniform(0.006, 0.02), n=5, mat=BARK, capmat=END)
    mb.obj(ID + "_timber_stack", [m['bark'], m['log_end'], m['spray_o'], m['spray_b'], m['spray_p']], origin=M0[:3, 3], sharp=50)
    sm = sign_mats(m)
    sm[0] = m['wood_new']
    mb, Ms, B = sign(m, "stack", s - Lx / 2 - 0.9, d - Ll / 2 - 0.5, 'ring', yaw=0.45, lean=(0.05, 0.08), zc=1.0, w=0.38, h=0.38)
    mb.obj(ID + "_stack_sign", sm, origin=Ms[:3, 3], sharp=30)


# ------------------------------------------------------------------------------------------------ walls
def wall(mb, s0, s1, d, H, rng, mats_i=(0, 1, 2, 3), gaps=(), other=None, batter=0.14, half=0.33, cope='cams', lmin=0.16, lmax=0.55,
         round_=0.42, jit=0.12, back=True, taper=True, courses=None, core_in=0.13, cut=2, warp=0.0):
    """a dry-stone wall along the route from s0 to s1 at d: face stones in courses on both faces, a dark heart, copes.
    gaps: [(s, width, depth)] where the top has come down; other: (sa, sb) rebuilt in the second stone."""
    STONE, OTHER, COPE, CORE = mats_i
    road = -1.0 if d > 0 else 1.0                                              # the face the road sees: towards d = 0

    def top(s):
        h = H + (0.06 * np.sin(s * 0.9 + d) + 0.04 * np.sin(s * 2.3) if courses is None else 0.0 * s)
        for (gs, gw, gd) in gaps:
            h = h - gd * np.exp(-((s - gs) / (gw / 2)) ** 2)
        if taper:
            h = h * np.clip((s - s0 + 0.15) / 0.5, 0.25, 1) * np.clip((s1 + 0.15 - s) / 0.5, 0.25, 1)
        return h

    for face, coarse in ((road, 1.0), (-road, 1.5)):
        if face != road and not back:
            continue
        z = 0.0
        ci = 0
        S_, D_, Z_, HS, MT, ZV = [], [], [], [], [], []
        while z < (H + 0.3 if courses is None else H - 0.01):
            hc = (0.21 - 0.07 * min(1.0, z / H) + rng.uniform(-0.02, 0.03)) * coarse
            if courses is not None:                                            # laid in mortar to a level top
                hc = H / courses
            s = s0 + rng.uniform(-0.2, 0.0)
            while s < s1:
                l = rng.uniform(lmin, lmax) * coarse * (1.25 if ci == 0 else 1.0)
                sc = s + l / 2
                if courses is not None or z + hc * 0.6 < top(sc):
                    w = half - batter * (z + hc / 2) / H
                    dep = rng.uniform(0.11, 0.17)
                    bigs = rng.random() < 0.09 and ci > 0 and courses is None                      # one in eleven is a big stone that takes two courses
                    hh = hc * (1.75 if bigs else rng.uniform(0.8, 1.12))
                    S_.append(sc)
                    D_.append(d + face * (w - dep + rng.normal(0, 0.014) + (0.02 if bigs else 0.0)))
                    Z_.append(z + hh / 2 + rng.normal(0, 0.012) - (hc * 0.75 if bigs else 0.0))
                    HS.append((l / 2 * (1.25 if bigs else 1.04), dep, hh / 2 * 1.03))
                    isb = other is not None and (other[0] + 0.14 * math.sin(ci * 2.1)) < sc < (other[1] + 0.14 * math.cos(ci * 1.7))
                    MT.append(OTHER if isb else STONE)
                s += l + rng.uniform(0.0, 0.012)
            z += hc
            ci += 1
        if not S_:
            continue
        S_, D_, Z_, HS, MT = np.array(S_), np.array(D_), np.array(Z_), np.array(HS), np.array(MT)
        P = gp(S_, D_)
        zg = gp(S_, d)[:, 2]
        P[:, 2] = zg + Z_ - 0.04
        R = np.asarray(C.frame(S_, d), float).reshape(-1, 4, 4)[:, :3, :3].copy()
        tw = rng.normal(0, 0.05, len(S_))
        for i in range(len(S_)):
            R[i] = R[i] @ K.rot('z', tw[i])[:3, :3] @ K.rot('x', face * 0.1)[:3, :3]
        for mt in (STONE, OTHER):
            sel = MT == mt
            if sel.any():
                mb.stones(P[sel], HS[sel], R[sel], rng, mt, round_=round_ if mt == STONE else round_ * 0.75, jit=jit, v=Z_[sel], cut=cut, warp=warp)
    # the heart: dark, so that no light comes through the joints
    for se in ((s0 + 0.14, s1 - 0.14) if (taper or courses) else ()):                         # the wall's ends: through-stones, one on another
        z = 0.0
        while z < float(top(se)) - 0.05:
            hc = rng.uniform(0.13, 0.2)
            P = gp(se + rng.normal(0, 0.02), d)
            P[2] += z + hc / 2 - 0.03
            R = np.asarray(C.frame(se, d), float).reshape(4, 4)[:3, :3] @ K.rot('z', rng.normal(0, 0.06))[:3, :3]
            wz = half - batter * z / H
            mb.stones(P[None], [(rng.uniform(0.13, 0.19), wz * rng.uniform(0.9, 1.02), hc / 2 * 1.03)], R[None], rng, STONE, round_=round_, jit=jit * 0.7, v=[z], cut=cut, warp=warp)
            z += hc
    for s in np.arange(s0 + 0.6, s1 - 0.5, 0.7):
        h = float(top(s)) - 0.1
        if h > 0.1:
            mb.box(FR(s, d), 0.75, 2 * (half - core_in), h, CORE, z0=-0.05, taper=0.7 if courses is None else 1.0)
    # copes
    if cope == 'cams':                                                         # stones set on edge, leaning on each other
        s = s0 + 0.1
        S_, HS, LN, MT = [], [], [], []
        while s < s1 - 0.1:
            t = rng.uniform(0.035, 0.07)
            S_.append(s + t)
            HS.append((t, rng.uniform(0.17, 0.24), rng.uniform(0.09, 0.15)))
            LN.append(rng.normal(0.25, 0.15) * (1 if rng.random() < 0.85 else -1))
            s += 2 * t + rng.uniform(0.0, 0.02)
        S_, HS = np.array(S_), np.array(HS)
        ht = top(S_)
        keep = np.ones(len(S_), bool)
        for (gs, gw, gd) in gaps:
            keep &= np.abs(S_ - gs) > gw * 0.45
        P = gp(S_, d)
        P[:, 2] += ht + HS[:, 2] * 0.8 - 0.08
        R = np.asarray(C.frame(S_, d), float).reshape(-1, 4, 4)[:, :3, :3].copy()
        for i in range(len(S_)):
            R[i] = R[i] @ K.rot('y', LN[i])[:3, :3]
        mb.stones(P[keep], HS[keep], R[keep], rng, COPE, round_=0.35, jit=(0.12 if cut < 3 else 0.05), v=ht[keep], cut=min(cut, 3),
                  warp=(warp if cut >= 3 else 0.0))
    else:                                                                      # flat slabs laid in mortar
        s = s0 - 0.05
        S_, HS = [], []
        while s < s1:
            l = min(rng.uniform(0.45, 0.8), s1 + 0.05 - s)
            S_.append(s + l / 2)
            HS.append((l / 2 * 0.985, half + rng.uniform(0.03, 0.06), rng.uniform(0.045, 0.06)))
            s += l
        S_, HS = np.array(S_), np.array(HS)
        P = gp(S_, d)
        P[:, 2] += H + HS[:, 2] - 0.045 + rng.normal(0, 0.004, len(S_))
        R = np.asarray(C.frame(S_, d), float).reshape(-1, 4, 4)[:, :3, :3].copy()
        for i in range(len(S_)):
            R[i] = R[i] @ K.rot('z', rng.normal(0, 0.03))[:3, :3] @ K.rot('x', rng.normal(0, 0.02))[:3, :3]
        mb.stones(P, HS, R, rng, COPE, round_=0.2, jit=0.05 if cut == 2 else 0.03, v=np.full(len(S_), H), cut=cut, warp=warp * 0.5)
    # what came down lies at the foot, on the road's side
    for (gs, gw, gd) in gaps:
        nt = int(14 * gd / 0.5)
        ss = gs + rng.normal(0, gw * 0.4, nt)
        dd = d + road * (half + np.abs(rng.normal(0.25, 0.3, nt)))
        P = gp(ss, dd)
        hs = np.abs(rng.normal(0.11, 0.03, (nt, 3))) + 0.04
        hs[:, 2] *= 0.6
        P[:, 2] += hs[:, 2] * 0.6
        R = np.stack([K.rot('z', a)[:3, :3] @ K.rot('x', b)[:3, :3] for a, b in zip(rng.uniform(0, 6, nt), rng.normal(0, 0.3, nt))])
        mb.stones(P, hs, R, rng, STONE, round_=0.5, jit=0.15, v=np.full(nt, 0.1))


def walls(m):
    rng = np.random.default_rng(SEED + 8)
    ml = [m['stone'], m['stone_b'], m['stone_cope'], m['dark']]
    spec = ((dict(gaps=[(1011.5, 2.4, 0.55)], other=(1017.5, 1020.6), cut=4, warp=0.12, jit=0.05), "wall_left_a"),   # the one the lens passes closest
            (dict(gaps=[(1046.5, 3.0, 0.75)], cut=3, warp=0.12, jit=0.06), "wall_left_b"),
            (dict(gaps=[(1016.0, 1.6, 0.35)], cut=3, warp=0.12, jit=0.06), "wall_right_a"),
            (dict(other=(1038.6, 1041.4), gaps=[(1045.6, 1.4, 0.5)], cut=3, warp=0.12, jit=0.06), "wall_right_b"))
    for (s0, s1, d, H), (kw, name) in zip(WALLS, spec):
        mb = K.MB()
        wall(mb, s0, s1, d, H, rng, **kw)
        mb.obj(ID + "_" + name, ml, origin=gp(s0, d), sharp=80)
    mp = [m['stone'], m['stone_b'], m['stone_cope'], m['mortar']]
    for i, (s0, s1, d) in enumerate(PARAPETS):                                 # the culvert's parapets: mortared, flat copes
        mb = K.MB()
        wall(mb, s0, s1, d, 0.74, rng, batter=0.0, half=0.21, cope='flat', lmin=0.2, lmax=0.45, round_=0.3, jit=0.035, taper=False, courses=5, core_in=0.055, cut=4, warp=0.09)
        mb.obj(ID + "_culvert_parapet_%s" % ("left" if d > 0 else "right"), mp, origin=gp(s0, d), sharp=80)


# ------------------------------------------------------------------------------------------------ the gate and the marshal's post
def gate(m):
    rng = np.random.default_rng(SEED + 9)
    sg, dg, wg = GATE
    s_latch, s_hinge = sg - wg / 2, sg + wg / 2
    pl, ph = gp(s_latch - 0.14, dg), gp(s_hinge + 0.14, dg)
    mb = K.MB()
    GALV, WOOD, RUST, TAPE = 0, 1, 2, 3
    Ml = FR(s_latch - 0.14, dg) @ K.rot('y', -0.06) @ K.rot('x', 0.04)
    Mh = FR(s_hinge + 0.14, dg) @ K.rot('y', -0.03)
    for Mq, hh in ((Ml, 1.42), (Mh, 1.5)):
        p = K.xf(Mq, [(0, 0, -0.15), (0, 0, hh), (0, 0, hh + 0.05)])
        mb.cyl(p[0], p[1], 0.10, 0.095, n=12, mat=WOOD, wob=0.06, rng=rng, rings=3)
        mb.cyl(p[1], p[2], 0.095, 0.05, n=12, mat=WOOD, v0=hh)
    # the gate: hinge stile at the far post; the top hinge has gone, so it hangs low at the latch and leans out
    Mg = FR(s_hinge, dg + 0.02, z=0.16) @ K.rot('z', math.pi) @ K.rot('y', -0.052) @ K.rot('x', -0.07)     # local +X runs to the latch
    L, Hg = wg - 0.1, 1.12
    rails = [0.0, 0.13, 0.27, 0.43, 0.62, 0.85, Hg]
    for i, zz in enumerate(rails):
        p = K.xf(Mg, [(0, 0, zz), (L, 0, zz)])
        mb.cyl(p[0], p[1], 0.017 if 0 < i < len(rails) - 1 else 0.021, n=8, mat=GALV)
    for xx in (0.0, L):
        p = K.xf(Mg, [(xx, 0, -0.02), (xx, 0, Hg + 0.02)])
        mb.cyl(p[0], p[1], 0.021, n=8, mat=GALV)
    for (x0, z0, x1, z1) in ((0.0, 0.0, L / 2, Hg), (L, 0.0, L / 2, Hg)):       # the braces: flat bar
        a, b = np.array([x0, 0.021, z0]), np.array([x1, 0.021, z1])
        ln = np.linalg.norm(b - a)
        Mb = Mg @ K.tr(*a) @ K.rot('y', -math.atan2(z1 - z0, x1 - x0))
        mb.box(Mb @ K.tr(ln / 2, 0, 0), ln, 0.005, 0.03, GALV, z0=-0.015)
    p = K.xf(Mg, [(L / 2, 0.022, 0), (L / 2, 0.022, Hg)])
    mb.box(Mg @ K.tr(L / 2, 0.023, 0), 0.03, 0.005, Hg, GALV)
    p = K.xf(Mg, [(-0.02, 0, 0.12), (-0.14, 0, 0.12), (-0.14, 0, 0.05)])           # the bottom hinge that still holds
    mb.tube(p, 0.009, 6, RUST)
    p = K.xf(Mh, [(-0.11, 0, 1.12), (-0.19, 0.0, 1.12), (-0.19, 0, 1.2)])          # the top hinge pin, bare
    mb.tube(p, 0.009, 6, RUST)
    # chain round the latch post and the gate's stile, a padlock
    c0 = K.xf(Mg, [(L, 0, 0.78)])[0]
    c1 = K.xf(Ml, [(0, 0, 0.98)])[0]
    th = np.linspace(0, 2 * math.pi, 40)
    mid, rx = (c0 + c1) / 2, np.linalg.norm(c1 - c0) / 2 + 0.11
    ax = unit(c1 - c0)
    side = unit(np.cross(ax, (0, 0, 1.0)))
    loop = mid[None] + np.cos(th)[:, None] * ax[None] * rx + np.sin(th)[:, None] * side[None] * 0.12
    loop[:, 2] -= 0.09 * np.sin(th * 0.5) ** 2 + 0.03 * np.abs(np.sin(th * 20))
    mb.tube(loop, 0.006, 5, RUST)
    mb.box(frame_from(loop[20] - (0, 0, 0.09), loop[21] - (0, 0, 0.09)), 0.045, 0.02, 0.06, RUST, z0=-0.02)
    # tape wound through the bars and round both posts
    tp = [K.xf(Ml, [(0, -0.11, 1.2)])[0], K.xf(Mg, [(L * 0.72, 0.03, Hg + 0.01)])[0], K.xf(Mg, [(L * 0.45, -0.03, 0.62)])[0],
          K.xf(Mg, [(L * 0.2, 0.03, Hg + 0.01)])[0], K.xf(Mh, [(0, -0.11, 1.25)])[0]]
    for a, b in zip(tp[:-1], tp[1:]):
        tape_span(mb, a, b, rng, sag=0.05, mat=TAPE)
    org = gp(sg, dg)
    mb.obj(ID + "_gate", [m['galv'], m['wood_old'], m['rust'], m['tape']], origin=org, sharp=40)
    lb = K.MB()
    tape_tail(lb, 0.55, rng, mat=0)
    loose("tape_gate", lb, [m['tape']], tp[0], 0.55)

    # ---- the jacket on the latch post: hi-vis orange, two reflective bands, sleeves hanging
    top = K.xf(Ml, [(0, 0, 1.47)])[0]
    jb = K.MB()
    nu, nv, Lj = 22, 13, 0.74
    th = np.arange(nu + 1) * (2 * math.pi / nu)
    V, UVj = [], []
    prof = [(0.0, 0.07, 0.07), (0.05, 0.10, 0.085), (0.12, 0.165, 0.075)] + [(v, 0.165 + 0.08 * v, 0.075 + 0.02 * v) for v in np.linspace(0.2, 1.0, nv - 3)]   # limp: narrow at the collar it hangs by, flat, wider at the hem
    phs = rng.uniform(0, 6, 4)
    for j, (v, a, b) in enumerate(prof):
        fold = 1 + 0.24 * np.sin(th * 4 + phs[0] + v * 2.5) * min(1, v * 3) + 0.07 * np.sin(th * 11 + phs[1] + v * 4) + 0.05 * math.sin(v * 17 + phs[3])
        off = -0.125 * min(1.0, v * 6)
        V.append(np.stack([a * np.cos(th) * fold + 0.03 * math.sin(v * 5 + phs[2]) * v + 0.07 * v, 0.5 * b * np.sin(th) * fold + off, np.full(nu + 1, -v * Lj) - 0.02 * np.cos(th * 2) * v - 0.09 * np.cos(th) * v
                           - 0.42 * a * np.abs(np.cos(th)) * (1 - v) ** 2 * min(1.0, v * 12)], 1))    # the shoulders droop from the collar
        UVj.append(np.stack([th * 0.2, np.full(nu + 1, v * Lj)], 1))
    V, UVj = np.concatenate(V), np.concatenate(UVj)
    Fj, FMj = [], []
    for j in range(len(prof) - 1):
        for i in range(nu):
            Fj.append((j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i))
            FMj.append(1 if j in (6, 9) else 0)
    jb.add(V, Fj, FMj, UVj)
    for sgn in (-1, 1):                                                        # sleeves
        pts = np.array([(sgn * 0.13, -0.12, -0.19), (sgn * 0.205 + 0.01, -0.105, -0.36), (sgn * 0.225 + 0.03, -0.135 + 0.03 * sgn, -0.57 + 0.03 * sgn),
                        (sgn * 0.215 + 0.05, -0.115, -0.8 + 0.05 * sgn)])                 # (they start inside the body, under the shoulder seam)
        for _ in range(2):                                                     # round the elbow (corner cutting)
            q = [pts[0]]
            for a, b in zip(pts[:-1], pts[1:]):
                q += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
            pts = np.array(q + [pts[-1]])
        ns_, na_ = len(pts), 12
        ts = np.linspace(0, 1, ns_)
        tha = np.arange(na_ + 1) * (2 * math.pi / na_)
        ph_ = rng.uniform(0, 6, 3)
        Vs, UVs_ = [], []
        for i in range(ns_):
            tg = unit(pts[min(i + 1, ns_ - 1)] - pts[max(i - 1, 0)])
            e1 = unit(np.cross(tg, (0.0, 1.0, 0.0)))
            e2 = np.cross(tg, e1)
            rr = (0.078 - 0.024 * ts[i]) * (1 + 0.09 * math.sin(ts[i] * 21 + ph_[0])) * (1 + 0.10 * np.sin(tha * 3 + ph_[1] + ts[i] * 5))
            Vs.append(pts[i] + (np.cos(tha)[:, None] * e1 * 1.0 + np.sin(tha)[:, None] * e2 * (0.45 + 0.12 * math.sin(ts[i] * 9 + ph_[2]))) * rr[:, None])
            UVs_.append(np.stack([tha * 0.07, np.full(na_ + 1, ts[i] * 0.7)], 1))
        Fs_ = [(i * (na_ + 1) + j, i * (na_ + 1) + j + 1, (i + 1) * (na_ + 1) + j + 1, (i + 1) * (na_ + 1) + j) for i in range(ns_ - 1) for j in range(na_)]
        Ms_ = [1 if 0.74 < ts[i] < 0.86 else 0 for i in range(ns_ - 1) for j in range(na_)]
        jb.add(np.concatenate(Vs), Fs_, Ms_, np.concatenate(UVs_))
    yawj = math.atan2(Ml[1, 0], Ml[0, 0]) - 2.2
    for part in jb.V:
        part[:] = part @ K.rot('z', yawj)[:3, :3].T + top
    loose("jacket", jb, [m['hivis'], m['silver']], top, Lj, local=False)

    # ---- the marshal's post: folding chair, flask, mug, radio case, aerial mast lashed to the hinge post, a board
    mb = K.MB()
    FRAME, CLOTH, FLASK, CASE, MUG, GALV2, BLK, WATER = range(8)
    Mc = FR(s_latch - 1.35, dg - 0.35, yaw=1.9)                                # the chair faces the road and the cars that come
    Mc[2, 3] = float(C.height(Mc[:2, 3])) + 0.0
    Mc = Mc @ K.rot('x', 0.04) @ K.rot('y', -0.03)
    hw, hd, hs, hb = 0.26, 0.24, 0.43, 0.86
    foot = {(-1, -1): (-hw - 0.03, -hd - 0.03, 0), (1, -1): (hw + 0.03, -hd - 0.03, 0), (1, 1): (hw + 0.03, hd + 0.03, 0), (-1, 1): (-hw - 0.03, hd + 0.03, 0)}
    topc = {k: (k[0] * hw, k[1] * hd, hs if k[1] < 0 else hb) for k in foot}       # y < 0 is the front; the back legs go up to the back's top
    for k in foot:
        p = K.xf(Mc, [foot[k], topc[k]])
        mb.cyl(p[0], p[1], 0.008, n=6, mat=FRAME)
    for (a, b) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):    # the crossed stays of each side
        za, zb = hs * 0.98, hs * 0.98
        p = K.xf(Mc, [foot[a], (topc[b][0], topc[b][1], zb), foot[b], (topc[a][0], topc[a][1], za)])
        mb.cyl(p[0], p[1], 0.006, n=5, mat=FRAME)
        mb.cyl(p[2], p[3], 0.006, n=5, mat=FRAME)
    n = 7                                                                      # the seat sags
    u = np.linspace(-1, 1, n)
    Us, Vs = np.meshgrid(u, u)
    seat = np.stack([Us * hw, Vs * hd, hs - 0.075 * (1 - Us ** 2) * (1 - Vs ** 2) - 0.01 * (1 - Us ** 2)], 2).reshape(-1, 3)
    Fq = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(n - 1) for j in range(n - 1)]
    mb.add(K.xf(Mc, seat), Fq, CLOTH, seat[:, :2])
    if base.wet():                                                             # the rain stands in the empty seat
        thw = np.arange(20) * (2 * math.pi / 20)
        rw = 0.105 * (1 + 0.12 * np.sin(thw * 3 + 0.5) + 0.06 * np.sin(thw * 5))
        Vw = np.concatenate([np.stack([rw * np.cos(thw) * 1.15, rw * np.sin(thw), np.full(20, hs - 0.085 + 0.024)], 1), [(0, 0, hs - 0.085 + 0.024)]])
        mb.add(K.xf(Mc, Vw), [(j, (j + 1) % 20, 20) for j in range(20)], WATER)
    back = np.stack([Us * hw, hd + 0.035 * (1 - Us ** 2), 0.66 + 0.1 + 0.1 * Vs], 2).reshape(-1, 3)
    mb.add(K.xf(Mc, back), Fq, CLOTH, back[:, [0, 2]])
    for sgn in (-1, 1):                                                        # arm straps
        arm = np.array([(sgn * hw, -hd, hs), (sgn * (hw + 0.01), -hd * 0.3, hs + 0.15), (sgn * hw, hd, hs + 0.2)])
        mb.ribbon(K.xf(Mc, arm), K.xf(Mc, [(0.05, 0, 0)])[0] - Mc[:3, 3], CLOTH)
    g = lambda x, y: np.array([*K.xf(Mc, [(x, y, 0)])[0][:2], float(C.height(K.xf(Mc, [(x, y, 0)])[0][:2]))])
    f0 = g(0.42, -0.1)                                                         # the flask stands in the grass, its cup beside it
    mb.cyl(f0, f0 + (0.01, 0, 0.23), 0.038, n=14, mat=FLASK)
    mb.cyl(f0 + (0.01, 0, 0.23), f0 + (0.012, 0, 0.275), 0.034, 0.03, n=14, mat=BLK)
    f1 = g(0.5, -0.27)
    mb.cyl(f1, f1 + (0.02, 0.01, 0.085), 0.036, 0.042, n=14, mat=MUG, capmat=BLK)
    f2 = g(-0.5, 0.25)                                                         # the radio's case
    Mk = frame_from(f2, f2 + Mc[:3, 0] + 0.3 * Mc[:3, 1])
    mb.box(Mk, 0.34, 0.24, 0.13, CASE, z0=-0.01)
    mb.box(Mk @ K.tr(0, 0, 0.13), 0.345, 0.245, 0.035, BLK)
    mb.cyl(K.xf(Mk, [(0.1, 0.05, 0.16)])[0], K.xf(Mk, [(0.1, 0.05, 0.42)])[0], 0.004, n=5, mat=BLK)
    # the aerial: a mast lashed to the hinge post, a whip, three radials, its lead down to the case
    Mm = Mh @ K.tr(0.02, -0.13, 0) @ K.rot('x', 0.03) @ K.rot('y', 0.025)
    pm = K.xf(Mm, [(0, 0, 0.05), (0, 0, 3.3), (0, 0, 4.25)])
    mb.cyl(pm[0], pm[1], 0.016, 0.013, n=8, mat=GALV2, rings=4)
    mb.cyl(pm[1], pm[2], 0.004, 0.002, n=5, mat=BLK)
    for a in (0.3, 2.4, 4.5):
        e = K.xf(Mm, [(0.42 * math.cos(a), 0.42 * math.sin(a), 3.3 - 0.3)])[0]
        mb.cyl(pm[1], e, 0.003, n=4, mat=BLK)
    for zz in (0.5, 1.2):                                                      # lashings
        th2 = np.linspace(0, 2 * math.pi, 14)
        ring = K.xf(Mh, np.stack([0.118 * np.cos(th2) + 0.008, 0.125 * np.sin(th2) - 0.02, np.full(14, zz)], 1))
        mb.tube(ring, 0.004, 4, BLK)
    tl = np.linspace(0, 1, 40)
    lead = pm[1][None] * (1 - tl)[:, None] + pm[0][None] * tl[:, None]
    lead += (np.stack([np.cos(tl * 25), np.sin(tl * 25), np.zeros(40)], 1) * 0.022)
    tail = np.linspace(0, 1, 14)[:, None]
    f2t = f2 + (0, 0, 0.14)
    run = pm[0][None] * (1 - tail) + f2t[None] * tail
    run[:, 2] = np.array([float(C.height(q[:2])) for q in run]) + 0.015 + 0.12 * (tail[:, 0] ** 6) + 0.05 * (1 - tail[:, 0]) ** 6
    mb.tube(np.concatenate([lead, run]), 0.0035, 4, BLK)
    mb.obj(ID + "_marshal_post", [m['steel_dark'], m['canvas'], m['flask'], m['case'], m['mug'], m['galv'], m['black'], K.water_mat()], origin=Mc[:3, 3], sharp=40)
    # the post's board, on cable ties on the gate
    sm = sign_mats(m)
    mbb, Mb0, B = sign(m, "post", s_latch + 0.9, dg + 0.06, 'text', label="POST 7", yaw=-1.45, lean=(0.0, 0.07), zc=0.86, w=0.5, h=0.3, crook=0.09,
                       ties=True, size=0.1)
    mbb.F, mbb.M, mbb.UV = mbb.F[6:], mbb.M[6:], mbb.UV[24:]                     # (no stake: it hangs on the gate)
    mbb.obj(ID + "_post_board", sm, origin=Mb0[:3, 3], sharp=30)


# ------------------------------------------------------------------------------------------------ tape runs on stakes
def tape_runs(m):
    rng = np.random.default_rng(SEED + 10)
    runs = (("wall", [(992.0, 3.3), (997.5, 3.5), (1003.0, 3.6), (1006.4, 4.2)], 1),
            ("gate", [(1049.5, -4.6), (1054.2, -4.7), (1058.9, -4.6), (1063.0, -4.45)], 0))

    runs = tuple((n_, list(W.place_rows(tuple(pl_))), t_) for n_, pl_, t_ in runs)
    for name, pl, torn_at in runs:
        mb = K.MB()
        tops = [stake(mb, s, d, rng, h=rng.uniform(0.85, 1.1), mat=0, lean=0.13) for s, d in pl]
        for i in range(len(tops) - 1):
            a, b = tops[i] - (0, 0, 0.06), tops[i + 1] - (0, 0, 0.06)
            if i == torn_at:                                                   # torn here: one end on the ground, the other hangs
                ga = gp(pl[i][0] + 0.1, pl[i][1])
                tape_on_ground(mb, ga, b - a, rng.uniform(2.2, 3.4), rng, 1)
                mb.tube(np.array([a, a * 0.5 + ga * 0.5 + (0.03, 0.02, 0), ga + (0, 0, 0.02)]), 0.012, 4, 1)
                lb = K.MB()
                ln = rng.uniform(0.6, 1.0)
                tape_tail(lb, ln, rng, mat=0)
                loose("tape_%s" % ("gate_run" if name == "gate" else name), lb, [m['tape']], b, ln)   # (the gate has a tail of its own)
            else:
                tape_span(mb, a, b, rng, sag=rng.uniform(0.06, 0.2), mat=1)
            blob(mb, a, (0.03, 0.03, 0.04), rng, 1, n=2)
        flutter(mb.obj(ID + "_tape_run_%s" % name, [m['wood_stake'], m['tape']], origin=tops[0], sharp=30), 1, [t_ - (0, 0, 0.06) for t_ in tops],
                height=0.022, width=1.2, speed=0.17)


# ------------------------------------------------------------------------------------------------ build
def build():
    global C
    C = base.course_of()
    K.coll()
    K._MATS.clear()
    fonts_before = set(bpy.data.fonts.keys())
    m = mats()
    for fn in (fence, junction, posts, tyres, blocks, boards, timber, walls, gate, tape_runs):
        fn(m)
    fence(m, "fence_beyond_junction", FENCE2_S, N_FENCE2_POSTS, 4.8, seed=11, N_SNAPPED=1, N_SLACK=3, N_REPLACED=1, tall=FENCE2_TALL)
    for f in list(bpy.data.fonts):
        if f.name not in fonts_before and not f.name.startswith(ID + "_") and f.users == 0:
            try:
                bpy.data.fonts.remove(f)
            except Exception:
                pass
    c = K.coll()
    for ob in c.objects:
        ob["package"] = ID
    return c
