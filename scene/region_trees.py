"""Build the tree stands and distribute instances along the course."""
import json
import math
import os
import sys
import time

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"), HERE, os.path.dirname(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import base
import channels
import world as W
from mathutils import Euler
from flora import scatter, trees, wind

ID = "TREES"
SEED = 41
CELL = 2.0                                  # metres of one cell of the painted density maps
HW = W.ROAD_WIDTH / 2
D_IN, D_OUT = HW + 3.0, HW + W.NEAR_REACH   # trunks stand between these distances from the centre line
WEATHER_SIDE = 250.0                        # compass degrees (from +X towards +Y) the rain comes from: bark darker, moss there
WIND_TO = 70.0                              # where the wind blows to
WIND = dict(strength=0.42, gust=0.65, speed=7.0)
CLOSE_STRIP, CLOSE_DENSITY, N_CLOSING = 7.0, 0.45, 5     # the last metres of my band in a dark room: trees a m2, individuals
# Keep the sky at the end of the last tunnel, even if the run-out changes.
S_SLOT = W.ROOMS[-1][1] - 51.0
MARK = {name: s for name, s, d, owner in W.MARKS}

# how many distinct individuals of each kind
N_SPRUCE_IN, N_SPRUCE_EDGE, N_BIRCH_IN, N_BIRCH_EDGE = 12, 8, 8, 6
N_YOUNG_SPRUCE, N_SAPLING, N_BIRCH_SAPLING, N_ALDER, N_OAK, N_DEAD = 6, 4, 4, 5, 6, 5
# what is placed one by one
N_LEANING, N_SNAPPED, N_DEAD_STANDING, N_WINDTHROWN, N_BENT_BIRCH, N_OAKS, N_ALDERS, N_GAP_STUMPS = 40, 8, 25, 30, 6, 46, 40, 35
N_DEAD_BRANCH_TRUNKS, DEAD_BRANCHES_PER_TRUNK = 150, (4, 8)
N_UNDERSTORY = 40
N_HANGING, N_BLUE_DOTS, N_SCARS, N_FUNGUS, N_IVY = 30, 20, 12, 15, 5
N_FALLING_LEAVES = 5000
LEAF_CLEAR = HW + 1.1

# the rooms of world.ROOMS as habitats (left, right); one entry per room, in order
HABITAT = (("open", "spruce"), ("open", "spruce_gap"), ("spruce_j", "light"), ("spruce", "light"), ("open", "lowspruce"),
           ("spruce", "spruce"), ("felled", "young"), ("tunnel", "tunnel"), ("birch", "birch_light"), ("mixed", "mixed"),
           ("spruce", "clearcut"), ("old", "old"), ("tunnel", "tunnel"))
# trees per square metre of each layer in each habitat: (tall spruce near the road, tall spruce at the back, young, birch)
DENSITY = {"spruce": (0.30, 0.15, 0.006, 0.0015), "tunnel": (0.33, 0.16, 0.005, 0.0), "spruce_j": (0.30, 0.15, 0.006, 0.002),
           "spruce_gap": (0.14, 0.08, 0.02, 0.006), "open": (0.0, 0.003, 0.012, 0.0015), "light": (0.003, 0.01, 0.022, 0.008),
           "lowspruce": (0.008, 0.02, 0.07, 0.004), "felled": (0.0, 0.002, 0.01, 0.002), "young": (0.0, 0.004, 0.045, 0.02),
           "birch": (0.0, 0.05, 0.012, 0.11), "birch_light": (0.0, 0.03, 0.02, 0.07), "mixed": (0.16, 0.09, 0.05, 0.04),
           "clearcut": (0.0, 0.0, 0.003, 0.0), "old": (0.035, 0.045, 0.045, 0.025)}
# what the floor is under each habitat: (heath and dead grass, felled ground, leaf litter), 0..1; the rest is needle carpet
FLOOR = {"open": (1.0, 0.0, 0.0), "light": (0.8, 0.0, 0.15), "lowspruce": (0.6, 0.0, 0.0), "young": (0.7, 0.0, 0.2), "felled": (0.25, 1.0, 0.0),
         "clearcut": (0.15, 1.0, 0.0), "birch": (0.1, 0.0, 1.0), "birch_light": (0.3, 0.0, 0.8), "old": (0.0, 0.0, 0.9), "mixed": (0.0, 0.0, 0.45),
         "spruce_gap": (0.1, 0.0, 0.1)}
# places where something else stands or a way leaves the road: (s from, s to, d from, d to) kept free of trunks
# BASE-F: MARKS already carries the mapped stations. Applying place_rows
# here would move the four named clearings a second time.
CLEAR = (
    (MARK["junction_left_taped"] - 7, MARK["junction_left_taped"] + 8, 0, D_OUT + 4),
    (MARK["log_stack_left"] - 10, MARK["log_stack_left"] + 12, 0, HW + 14),
    (MARK["gate_taped_marshal_post"] - 7, MARK["gate_taped_marshal_post"] + 7, -HW - 23, 0),
    (MARK["ford"] - 5, MARK["ford"] + 5, -D_OUT - 4, D_OUT + 4),
)

# The edge of each stand, seen a little way ahead. Times locate the actual
# stems, not the camera seeing them. Each row gives seconds then densities
# (trees per square metre, before competition) of tall spruce and broadleaf
# on the left, then on the right. Interpolate across the ends of the stands.
STANDS = (
    (0.00, .42, .01, .00, .08),  # first dark bank, scrub across the road
    (0.83, .42, .01, .20, .03),
    (0.96, .00, .00, .36, .01),  # fence: view left to the hills
    (2.04, .00, .00, .36, .01),
    (2.47, .00, .03, .29, .02),
    (3.02, .04, .04, .12, .07),
    (3.55, .30, .02, .02, .10),  # wood just beyond the side road
    (4.02, .00, .00, .00, .09),
    (4.61, .00, .00, .01, .10),
    (4.98, .43, .01, .04, .12),
    (6.91, .44, .02, .01, .15),  # last skirts of spruce before the crest
    (7.13, .00, .00, .00, .00),
    (7.80, .00, .00, .00, .00),
    (8.17, .00, .00, .14, .06),
    (9.20, .00, .03, .19, .05),  # low left bank, dark edge on the right
    (9.57, .39, .02, .40, .01),
    (13.87,.39, .01, .40, .01),  # plantation
    (14.38,.00, .00, .10, .08),  # grass on the inside of the muddy bend
    (15.22,.00, .00, .11, .07),
    (15.69,.12, .09, .14, .09),
    (16.59,.34, .03, .38, .01),
    (18.62,.38, .01, .40, .01),
    (18.90,.00, .01, .00, .06),
    (19.52,.00, .01, .00, .06),
    (19.90,.15, .07, .02, .12),
    (20.24,.35, .04, .11, .11),  # conifers resume, birch on the right
    (21.24,.26, .03, .19, .05),
    (22.34,.16, .04, .16, .04),
    (23.80,.16, .04, .16, .04),  # the scrub past the arch runs on (GLADE), then the mixed wood
)

COUNT = {}


NEEDLES_WET, NEEDLES_DRY = (.57, .68, .59, 1.), (.66, .82, .66, 1.)
THROUGH, THROUGH_TINT = 0.4, (1.2, 1.3, .9, 1.)
# out of order where the camera sees it: in the first row, in gaps between the trunks of the fields (nothing moves for them)
N_EDGE_SNAGS, N_EDGE_LEANERS, N_EDGE_FALLEN = 16, 12, 9
EDGE_S = (120.0, 1330.0)                         # the stations the film drives and sees

N_OAK_LEAVES = 3600
SLOT_LEANERS = ((1196.0, 1214.0, 1), (1238.0, 1256.0, -1), (1282.0, 1304.0, 1))   # (s from, s to, side): they lean in over the road
BROW_BACK = 16.0                                 # metres from the road's edge that stay free of tall trees over the brow (7.96 to 9.45 s)
RAGGED = 2.8                                     # metres: how far the first row of a dark room stands back at most


GLADE_FROM, GLADE_TO = (19.22, 18.70), 22.20     # no tall spruce from here (left, right) to here (seconds the car passes them)
WALL_L, WALL_TO = 0.34, 19.22                    # the left wall of the arch: trees a m2, and the second it ends
GLADE_CONIFER, GLADE_BACK = 0.010, 24.           # single tall conifers far back: trees a m2, from this many m off the edge
RISE = 19.90                                     # from this second the medium wood stands, either side
LOW_DENSITY, LOW_SIZE, LOW_FROM, LOW_ROW, LOW_DEEP = 0.30, (0.40, 0.62), (19.30, 19.42), (5.0, 5.5), 8.0   # the low rows before it (left, right)
LEAFY_DENSITY, LEAFY_SIZE, LEAFY_ROW, LEAFY_DEEP = 0.30, (0.65, 0.95), 5.0, 7.0                      # the left wood near the road
GOLD_DENSITY, GOLD_SIZE, GOLD_AT, GOLD_ROW = 0.90, (0.90, 1.20), (19.36, 19.70), (4.0, 10.0)         # the yellow group on the left
BUSH_DENSITY, BUSH_SIZE, BUSH_ROW, BUSH_DEEP = 0.30, (0.70, 0.95), 5.5, 6.0                          # the right row of young trees
COPSE_DENSITY, COPSE_SIZE, COPSE_ROW, COPSE_DEEP = (0.24, 0.16), (0.50, 0.78), (9.5, 11.0), 22.0     # medium dark conifers behind (left, right)


STANDBACK = (20.85, 21.25, 15.0, 23.60)


BEHIND = (0.34, 21.50, 17.0)
YOUNG_WALL = (0.26, 18.70, 19.45, 5.5, 8.0)      # the right arch's end in young dark conifers: trees a m2, from, to (s), m off the edge, m deep


STAND = (0.30, 20.78, 22.15, 13.5, 13.0)         # trees a m2, from, to (s), m off the left edge (15 m before 21.3 s), m deep
STAND_TALL = (0.26, 21.90, 23.60, 13.5, 9.0)     # the same of the green-skirted tall edge spruce, where the stand must be over 20 m
# the height of both along the road: seconds of the car's passing, metres. Each is about 2 m over what closes its
# column at 19.96 s and about 1 m under what would close it at 19.0 s (the measured sight lines above).
STAND_RISE = ((20.78, 21.39, 21.71, 22.03, 22.35, 22.67, 22.98, 23.29, 23.60), (11.0, 15.0, 18.0, 20.0, 21.8, 23.5, 25.0, 26.5, 26.5))
# The right arch's end (YOUNG_WALL) did not show at 18.0 s: under the copse's noise mask its 21 m were all but empty.
# A field of its own without the mask: trees a m2, from, to (s), m off the right edge, m deep, size (7 to 14 m).
YWALL = (0.50, 18.70, 19.45, 5.5, 8.0, (0.55, 0.85))


def _say(*a):
    print("TREES", *a, flush=True)


# ---------------------------------------------------------------------------------------------------- small tools
def _coll():
    c = bpy.data.collections.get(ID) or bpy.data.collections.new(ID)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def _qrot(q, v):
    """Rotate vectors v (n, 3) by quaternions q (n, 4: w x y z)."""
    u, w = q[:, 1:], q[:, :1]
    t = 2.0 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


class _Acc:
    """Collects tubes and faces of one mesh."""

    def __init__(self):
        self.V, self.F, self.M, self.n = [], [], [], 0

    def tube(self, pts, rad, sides=5, mat=0, cap=False):
        pts = np.asarray(pts, float)
        rad = np.broadcast_to(np.asarray(rad, float), (len(pts),))
        t = np.gradient(pts, axis=0)
        t /= np.maximum(1e-9, np.linalg.norm(t, axis=1))[:, None]
        ang = np.arange(sides) * 2 * math.pi / sides
        ref = np.array([0.0, 0.0, 1.0]) if abs(t[0, 2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        for i in range(len(pts)):
            a = np.cross(t[i], ref)
            a /= max(1e-9, np.linalg.norm(a))
            b = np.cross(t[i], a)
            self.V.append(pts[i] + rad[i] * (np.outer(np.cos(ang), a) + np.outer(np.sin(ang), b)))
        b0 = self.n
        for i in range(len(pts) - 1):
            for k in range(sides):
                p, q = b0 + i * sides + k, b0 + i * sides + (k + 1) % sides
                self.F.append((p, q, q + sides, p + sides))
                self.M.append(mat)
        self.n += len(pts) * sides
        if cap:
            self.F.append(tuple(self.n - sides + k for k in range(sides)))
            self.M.append(cap if isinstance(cap, int) and cap > 0 else mat)

    def poly(self, pts, mat=0):
        pts = np.asarray(pts, float)
        self.V.append(pts)
        self.F.append(tuple(range(self.n, self.n + len(pts))))
        self.M.append(mat)
        self.n += len(pts)

    def object(self, name, mats, coll, smooth=True):
        me = bpy.data.meshes.new(name)
        V = np.concatenate(self.V) if self.V else np.zeros((0, 3))
        me.from_pydata(V.tolist(), [], self.F)
        for m in mats:
            me.materials.append(m)
        if self.F:
            me.polygons.foreach_set("material_index", self.M)
            me.polygons.foreach_set("use_smooth", [smooth] * len(self.F))
        me.update()
        ob = bpy.data.objects.new(name, me)
        if coll is not None:
            coll.objects.link(ob)
        return ob


def _material(name, rgb, rough=0.8, rgb2=None, scale=6.0, bump=0.0, wet_rough=None, sss=0.0, stretch=None):
    """A plain worn surface: two colours mixed by noise in object space, a little bump; darker and shinier when wet."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    rain = base.wet()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N.get("Principled BSDF")
    dark = 0.62 if (rain and wet_rough is not None) else 1.0
    tc, mp, nz, ramp = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeMapping"), N.new("ShaderNodeTexNoise"), N.new("ShaderNodeMixRGB")
    if stretch:
        mp.inputs["Scale"].default_value = stretch
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 6.0
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    L.new(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp.inputs[1].default_value = (*[c * dark for c in rgb], 1.0)
    ramp.inputs[2].default_value = (*[c * dark for c in (rgb2 or [v * 0.55 for v in rgb])], 1.0)
    L.new(nz.outputs["Fac"], ramp.inputs[0])
    L.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = (wet_rough if (rain and wet_rough is not None) else rough)
    if bump:
        bp = N.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.01
        L.new(nz.outputs["Fac"], bp.inputs["Height"])
        L.new(bp.outputs["Normal"], b.inputs["Normal"])
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
    if rain and wet_rough is not None:
        m["wet"] = 'its own'                                              # darkened and glossed here: wet.wetten leaves it alone
    return m


def _mats():
    return dict(
        dead=_material("TREES_deadwood", (0.16, 0.14, 0.12), 0.85, (0.07, 0.06, 0.05), 9.0, 0.6, 0.55, stretch=(1, 1, 0.15)),
        bark=_material("TREES_stumpbark", (0.10, 0.065, 0.04), 0.9, (0.03, 0.022, 0.016), 14.0, 1.0, 0.78, stretch=(1, 1, 0.2)),
        cut=_material("TREES_cutwood", (0.58, 0.38, 0.16), 0.8, (0.30, 0.18, 0.08), 22.0, 0.3, 0.6),
        scar=_material("TREES_scarwood", (0.50, 0.36, 0.20), 0.75, (0.22, 0.13, 0.07), 18.0, 0.4, 0.45, stretch=(1, 1, 0.2)),
        paint=_material("TREES_paint_blue", (0.02, 0.13, 0.55), 0.6, (0.015, 0.08, 0.36), 30.0, 0.2, 0.4),
        fungus=_material("TREES_fungus", (0.36, 0.26, 0.15), 0.7, (0.12, 0.08, 0.05), 25.0, 0.5, 0.4),
        ivy=_material("TREES_ivy", (0.018, 0.055, 0.016), 0.45, (0.03, 0.08, 0.02), 40.0, 0.2, 0.25),
        cone=_material("TREES_cone", (0.16, 0.09, 0.045), 0.8, (0.07, 0.04, 0.025), 60.0, 0.8, 0.5),
        leaf=_material("TREES_leaf_fall", (0.24, 0.28, 0.045), 0.5, (0.15, 0.13, 0.025), 3.0, 0.0, 0.35, sss=0.1),
        leaf_oak=_material("TREES_leaf_oak", (0.30, 0.19, 0.05), 0.55, (0.16, 0.09, 0.03), 3.0, 0.0, 0.38, sss=0.05),
        grass=_material("TREES_grass_dead", (0.145, 0.145, 0.047), 0.8, (0.088, 0.09, 0.03), 9.0, 0.0, 0.5),
        grass_green=_material("TREES_grass_green", (0.07, 0.10, 0.025), 0.7, (0.12, 0.13, 0.04), 9.0, 0.0, 0.45),
        heather=_material("TREES_heather", (0.046, 0.056, 0.018), 0.9, (0.04, 0.079, 0.023), 28.0, 0.6, 0.7),
        bracken=_material("TREES_bracken", (0.12, 0.14, 0.028), 0.8, (0.045, 0.058, 0.015), 16.0, 0.3, 0.55),
        moss=_material("TREES_moss", (0.035, 0.075, 0.015), 0.95, (0.02, 0.04, 0.012), 30.0, 0.8, 0.8),
    )


# ---------------------------------------------------------------------------------------------------- habitats
def _ragged(s, side, seed, step=13.0):
    """Metres by which the first row of a stand stands back at stations s: mostly little, here and there a bay."""
    rng = np.random.default_rng(seed + (0 if side > 0 else 1))
    knots = rng.uniform(0.0, 1.0, int(1600.0 / step) + 2) ** 2.2
    return RAGGED * np.interp(s, np.arange(len(knots)) * step, knots)


class _Land:
    """The route's rooms painted into maps: one density map (trees per m2) per layer over the box of the route."""

    def __init__(self, C):
        self.C = C
        a = C.at(np.arange(0.0, C.length, 2.0))
        pos = np.asarray(a.pos, float)[:, :2]
        m = D_OUT + 8.0
        x0, y0 = pos.min(0) - m
        x1, y1 = pos.max(0) + m
        self.nx, self.ny = int(math.ceil((x1 - x0) / CELL)), int(math.ceil((y1 - y0) / CELL))
        self.bounds = (float(x0), float(y0), float(x0 + self.nx * CELL), float(y0 + self.ny * CELL))
        X, Y = np.meshgrid(x0 + (np.arange(self.nx) + 0.5) * CELL, y0 + (np.arange(self.ny) + 0.5) * CELL)
        xy = np.column_stack([X.ravel(), Y.ravel()])
        s, d = (np.asarray(v, float) for v in C.locate(xy))
        self.s, self.d = np.nan_to_num(s, nan=-1e6), np.nan_to_num(d, nan=1e6)
        self.s0 = np.array([r[0] for r in W.ROOMS])
        self.s1 = np.array([r[1] for r in W.ROOMS])
        assert len(HABITAT) == len(W.ROOMS), "HABITAT must name one pair per room of world.ROOMS"


        data = channels.load(os.path.join(HERE, "data"))
        ts = np.arange(0.0, W.SECONDS, 1.0 / W.FPS)
        stations = np.asarray(C.locate(data.at("car", ts)[:, :2])[0], float)
        self.sec = np.interp(self.s, stations, ts, left=-1., right=W.SECONDS)
        self._stations, self._ts = stations, ts
        self.maps = self._paint()

    def seconds(self, xy):
        """The second at which the car passes the places xy (n, 2 or 3)."""
        st = np.nan_to_num(np.asarray(self.C.locate(np.asarray(xy, float)[:, :2])[0], float), nan=-1e6)
        return np.interp(st, self._stations, self._ts, left=-1., right=W.SECONDS)

    def habitat(self, s, d):
        """The habitat names at arrays of (s, d)."""
        i = np.clip(np.searchsorted(self.s1, s, side="right"), 0, len(HABITAT) - 1)
        left = np.asarray(d) > 0
        return np.array([HABITAT[k][0 if l else 1] for k, l in zip(i, left)], dtype=object), i

    def _paint(self):
        s, d = self.s, self.d
        ad = np.abs(d)
        i = np.clip(np.searchsorted(self.s1, s, side="right"), 0, len(HABITAT) - 1)
        out = {k: np.zeros(len(s)) for k in ("tall", "young", "birch", "stump", "litter", "brash", "tuft", "close", "leafy", "bush", "copse", "gold", "low", "stand", "stand_tall", "ywall")}
        fl = {k: np.zeros(len(s)) for k in ("heath", "felled", "leaf")}                 # what the floor is, 0..1, at any distance
        onroute = (s >= 0.0) & (s <= self.C.length - 1.0)
        for k, (hl, hr) in enumerate(HABITAT):
            for side, h in ((1, hl), (-1, hr)):
                m = onroute & (i == k) & ((d > 0) if side > 0 else (d < 0))
                a, b, c = FLOOR.get(h, (0.0, 0.0, 0.0))
                fl["heath"][m], fl["felled"][m], fl["leaf"][m] = a, b, c
        self.floor = {k: self._soft(v.reshape(self.ny, self.nx)) for k, v in fl.items()}
        inband = (ad >= D_IN) & (ad <= D_OUT) & (s >= 0.0) & (s <= self.C.length - 1.0)
        edge = ad - HW
        back = np.clip((edge - 12.0) / 16.0, 0.0, 1.0)                    # 0 near the road .. 1 from 30 m out
        for k, (hl, hr) in enumerate(HABITAT):
            for side, h in ((1, hl), (-1, hr)):
                m = inband & (i == k) & ((d > 0) if side > 0 else (d < 0))
                if not m.any():
                    continue
                near, far, young, birch = DENSITY[h]
                out["tall"][m] = near + (far - near) * back[m]
                out["young"][m] = young
                out["birch"][m] = birch
                if h in ("open", "light", "lowspruce", "felled", "young"):     # young trees keep further off the road
                    out["young"][m] *= np.clip((edge[m] - 4.0) / 3.0, 0.0, 1.0)
                    out["tall"][m] *= np.clip((edge[m] - 7.0) / 6.0, 0.0, 1.0)
                if h in ("birch", "birch_light"):
                    out["tall"][m] *= np.clip((edge[m] - 16.0) / 8.0, 0.0, 1.0)  # spruce only behind the birches
                    out["birch"][m] *= 1.0 - 0.5 * back[m]


                bay = _ragged(s[m], side, SEED + 61)
                if h == "tunnel":
                    out["tall"][m] *= np.where(edge[m] < 6.0 + bay, 1.5, 1.0) * np.clip((edge[m] - 3.0 - bay) / 0.3, 0.0, 1.0)   # the first rows shoulder to shoulder
                elif h.startswith("spruce") or h == "mixed":
                    out["tall"][m] *= np.clip((edge[m] - 3.2 - bay) / 0.6, 0.0, 1.0) * np.where(edge[m] < 6.5 + bay, 1.35, 1.0)   # a wall, a little further out
                if h == "clearcut":
                    cut_start = self.s0[k] + 0.21 * (self.s1[k] - self.s0[k])
                    cc = (s[m] > cut_start) & (s[m] < self.s1[k] - 3)
                    out["stump"][m] = np.where(cc, 0.085, 0.02)
                    out["brash"][m] = np.where(cc, 0.22, 0.05)
                    out["tall"][m] = np.where(cc, 0.0, 0.05 * (1 - np.clip((s[m] - cut_start + 30.0) / 30.0, 0, 1)))
                if h == "felled":
                    out["stump"][m] = 0.05
                    out["brash"][m] = 0.12
                if h in ("spruce", "tunnel", "spruce_j"):                                 # the far side of a dark room: rows of
                    out["close"][m] = np.where(ad[m] > D_OUT - CLOSE_STRIP, CLOSE_DENSITY, 0.0)   # spruce green to the ground
                if h in ("spruce", "tunnel", "spruce_j", "spruce_gap", "mixed"):
                    out["litter"][m] = 0.5 * np.clip((14.0 - edge[m]) / 8.0, 0.0, 1.0)      # cones and twigs near the road
                    out["brash"][m] = 0.035
        out["tuft"] = np.where(inband & (ad > HW + W.VERGE_REACH - 2.0), 1.3 * fl["heath"] + 0.5 * fl["felled"] + 0.06 * fl["leaf"], 0.0)


        self._stands(out, inband, edge, back)
        slot = np.clip((S_SLOT - s) / 20.0, 0.0, 1.0)                                      # the tunnel's end: sky
        for k in out:
            out[k] *= slot
        for sa, sb, da, db in CLEAR:
            fade = np.clip(np.minimum(np.minimum(s - sa, sb - s), np.minimum(d - da, db - d)) / 2.0 + 1.0, 0.0, 1.0)
            for k in out:
                out[k] *= 1.0 - fade
        return {k: v.reshape(self.ny, self.nx) for k, v in out.items()}

    def _stands(self, out, inband, edge, back):
        t = self.sec
        left = self.d > 0
        times, sl, bl, sr, br = np.asarray(STANDS).T
        spruce = np.where(left, np.interp(t, times, sl), np.interp(t, times, sr))
        birch = np.where(left, np.interp(t, times, bl), np.interp(t, times, br))
        # Diagonal ends to the stands. Set the more distant stems back
        # around the two left openings, keeping the roadward point of
        # the stand close on the way out.
        brow = np.clip((t - 9.30 - .036 * np.maximum(0., edge - 6.)) / .31, 0., 1.)
        glade = np.clip((t - 19.94 - .046 * np.maximum(0., edge - 5.)) / .25, 0., 1.)
        spruce *= np.where(left & (t > 8.0), brow, 1.)
        spruce *= np.where(left & (t > 18.8), glade, 1.)
        # Set the dark background of a bank well behind its grass and posts.
        # At the brow, leave the view to the far edge past the young trees.
        bank = (t >= 14.0) & (t <= 15.7)
        setback = np.clip((edge - np.where(left, 16., 9.)) / 4., 0., 1.)
        spruce = np.where(bank, np.maximum(.23, spruce) * setback, spruce)
        birch = np.where(bank, birch * setback, birch)
        open_side = ((left & (((t >= .95) & (t < 2.3)) | ((t >= 7.1) & (t < 9.25))))
                     | ((t >= 7.1) & (t < 7.86)))
        young = .038 + .085 * (birch >= .05)
        young = np.where(open_side, .018 * np.clip((edge - 5.) / 4., 0., 1.), young)


        over = np.clip((t - 7.86) / .1, 0., 1.) * np.clip((9.95 - t) / .5, 0., 1.)
        keep = 1. - over * (1. - .22 * np.clip((edge - BROW_BACK - 8.) / 6., 0., 1.))   # a few tall ones far back
        spruce, birch = spruce * keep, birch * keep
        young = np.where((over > 0.) & (t > 9.25), np.maximum(young, .11 * over), young)
        # ... and the tree line behind the shrubs is of medium height and green to the ground (the open-grown
        # spruce of the layer `close`, 12 to 17 m), in clumps, from BROW_BACK metres off the edge.
        line = np.where(left, 0., .13 * over * np.clip((edge - BROW_BACK) / 3., 0., 1.))   # the right side only: the left stays open to the hills


        spruce = np.where(left & (t > 18.62), np.maximum(spruce, WALL_L * np.clip((WALL_TO - t) / .12, 0., 1.)), spruce)
        # Then, either side, no tall spruce and no tall birch near the road until GLADE_TO: single ones far back.
        out_ = np.clip((GLADE_TO - t) / .5, 0., 1.)
        gl = np.clip((t - np.where(left, GLADE_FROM[0], GLADE_FROM[1])) / np.where(left, .10, .25), 0., 1.) * out_
        spruce = spruce * (1. - gl) + gl * GLADE_CONIFER * np.clip((edge - GLADE_BACK) / 4., 0., 1.)
        birch = birch * (1. - gl * (1. - .25 * np.clip((edge - 14.) / 4., 0., 1.)))
        young = young * (1. - gl) + gl * .012
        def strip(row, deep, soft):
            return np.clip((edge - row) / 1.5, 0., 1.) * np.clip((row + deep + soft - edge) / soft, 0., 1.)
        # LEFT: the yellow group on the low bank, a low row, then (RISE) the broadleaf wood near the road; RIGHT: the
        # arch runs out in young dark conifers, a low row, then (RISE) the row of young trees.
        rise = np.clip((t - RISE) / .12, 0., 1.) * out_
        back_l = np.where(left & (t < STANDBACK[3]), np.clip((t - STANDBACK[0]) / (STANDBACK[1] - STANDBACK[0]), 0., 1.), 0.)   # 0 at the road, 1 stood back
        spruce = spruce * (1. - back_l * (1. - np.clip((edge - STANDBACK[2]) / 3., 0., 1.)))
        birch = birch * (1. - back_l * (1. - np.clip((edge - STANDBACK[2]) / 3., 0., 1.)))
        spruce = np.where(left, np.maximum(spruce, BEHIND[0] * np.clip((t - BEHIND[1]) / .25, 0., 1.) * np.clip((STANDBACK[3] - t) / .4, 0., 1.)
                                           * np.clip((edge - BEHIND[2]) / 3., 0., 1.)), spruce)
        gold = np.where(left, GOLD_DENSITY * np.clip((t - GOLD_AT[0]) / .05, 0., 1.) * np.clip((GOLD_AT[1] - t) / .05, 0., 1.)
                        * np.clip((edge - GOLD_ROW[0]) / 1., 0., 1.) * np.clip((GOLD_ROW[1] - edge) / 2., 0., 1.), 0.)
        low = (LOW_DENSITY * np.clip((t - np.where(left, LOW_FROM[0], LOW_FROM[1])) / .1, 0., 1.) * np.clip((RISE + .1 - t) / .12, 0., 1.)
               * strip(np.where(left, LOW_ROW[0], LOW_ROW[1]), LOW_DEEP, 3.))
        leafy = np.where(left, LEAFY_DENSITY * rise * strip(LEAFY_ROW + back_l * (STANDBACK[2] - LEAFY_ROW), LEAFY_DEEP, 3.), 0.)
        bush = np.where(left, 0., BUSH_DENSITY * rise * strip(BUSH_ROW, BUSH_DEEP, 3.))
        # ... and behind them dark conifers of medium height (the open-grown spruce, smaller): the left ones stand in
        # the picture's middle beyond the bend, the right ones are the young spruce set back.
        copse = (np.where(left, COPSE_DENSITY[0], COPSE_DENSITY[1]) * rise
                 * strip(np.where(left, COPSE_ROW[0] + back_l * (STANDBACK[2] + 4. - COPSE_ROW[0]), COPSE_ROW[1]), COPSE_DEEP, 6.))
        copse = np.where(left, copse, np.maximum(copse, YOUNG_WALL[0] * np.clip((t - YOUNG_WALL[1]) / .12, 0., 1.)
                                                 * np.clip((YOUNG_WALL[2] - t) / .15, 0., 1.) * strip(YOUNG_WALL[3], YOUNG_WALL[4], 3.)))
        # Ease back into the room-led continuation among the mixed wood.
        mix = np.where(inband & (t >= 0), np.clip((times[-1] - t) / .8, 0., 1.), 0.)
        def plant(layer, density):
            out[layer] += mix * (density - out[layer])
        plant("tall", spruce * (1. - .58 * back))
        plant("birch", birch * (1. - .58 * back))
        plant("young", young * (1. - .60 * back))
        plant("close", np.maximum(line, np.where(edge > W.NEAR_REACH - CLOSE_STRIP, np.minimum(spruce * 1.4, CLOSE_DENSITY), 0.)))
        plant("leafy", leafy)
        plant("bush", bush)
        plant("copse", copse)
        plant("gold", gold)
        plant("low", low)
        # The tree stands: the dark stand behind the stood-back left bank, and the right arch's end by itself.
        def span(a, b, ea, eb):
            return np.clip((t - a) / ea, 0., 1.) * np.clip((b - t) / eb, 0., 1.)
        plant("stand", np.where(left, STAND[0] * span(STAND[1], STAND[2], .15, .2) * strip(np.where(t < 21.3, 15., STAND[3]), STAND[4], 4.), 0.))
        plant("stand_tall", np.where(left, STAND_TALL[0] * span(STAND_TALL[1], STAND_TALL[2], .2, .4) * strip(STAND_TALL[3], STAND_TALL[4], 4.), 0.))
        plant("ywall", np.where(left, 0., YWALL[0] * span(YWALL[1], YWALL[2], .12, .15) * strip(YWALL[3], YWALL[4], 3.)))

    @staticmethod
    def _soft(Z, rounds=3):
        """Soften a map by its neighbours: a room's floor passes into the next over a few metres."""
        for _ in range(rounds):
            P = np.pad(Z, 1, mode="edge")
            Z = (P[1:-1, 1:-1] * 2 + P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:]) / 6.0
        return Z

    def rule(self, layer):
        return scatter.painted(self.maps[layer], self.bounds)

    def stretches(self, names, side=None):
        """(s0, s1, side) of every room side whose habitat is one of `names`."""
        r = []
        for k, (hl, hr) in enumerate(HABITAT):
            for sd, h in ((1, hl), (-1, hr)):
                if h in names and (side is None or side == sd):
                    r.append((float(self.s0[k]), float(min(self.s1[k], S_SLOT - 10.0)), sd))
        return r


class _Spots:


    def __init__(self, C, land, seed):
        self.C, self.land, self.rng = C, land, np.random.default_rng(seed)
        self.pts = []                                   # (x, y, radius kept free)

    def free(self, xy, r):
        return all((xy[0] - p[0]) ** 2 + (xy[1] - p[1]) ** 2 > (r + p[2]) ** 2 for p in self.pts)

    def pick(self, stretches, dlo, dhi, r, n=1, bias=1.0):
        """n places in the given stretches, |d| between dlo and dhi (bias > 1: nearer the road)."""
        out, C, rng = [], self.C, self.rng
        if not stretches:
            return out
        w = np.array([max(0.0, b - a) for a, b, _ in stretches])
        if w.sum() <= 0:
            return out
        for _ in range(n * 60):
            if len(out) >= n:
                break
            a, b, sd = stretches[rng.choice(len(stretches), p=w / w.sum())]
            s = rng.uniform(a, b)
            d = sd * (dlo + (dhi - dlo) * rng.uniform() ** bias)
            if any(sa - 2 < s < sb + 2 and da - 2 < d < db + 2 for sa, sb, da, db in CLEAR):
                continue
            p = np.asarray(C.offset(s, d), float)
            s2, d2 = (float(np.asarray(v).ravel()[0]) for v in C.locate(p[None, :2]))
            if not np.isfinite(d2) or abs(d2) < min(abs(d), dlo) - 0.4 or abs(s2 - s) > 6.0:
                continue                                 # the inside of a bend: this place is nearer to another part of the road
            if float(np.asarray(C.water(p[None, :2])).ravel()[0]) > 0.005 or not self.free(p, r):
                continue
            self.pts.append((p[0], p[1], r))
            out.append(dict(s=s, d=d, xy=p[:2].copy(), z=float(p[2]), side=sd,
                            to_road=math.degrees(math.atan2(*(np.asarray(C.at(s).pos, float)[:2] - p[:2])[::-1]))))
        return out

    def array(self):
        return np.array(self.pts, float).reshape(-1, 3)


# ---------------------------------------------------------------------------------------------------- the trees
def _individuals():
    rain = base.wet()
    kw = dict(wet=0.8 if rain else 0.0, wet_side=WEATHER_SIDE, moss=0.55)
    T = {}
    T["spruce"] = [trees.make("spruce", seed=SEED + i, height=16.5 + 9.5 * ((i * 7) % N_SPRUCE_IN) / (N_SPRUCE_IN - 1),
                              crowding=0.61 + 0.27 * ((i * 5) % 4) / 3, health=1.0 if i % 5 else 0.72, **kw) for i in range(N_SPRUCE_IN)]
    T["spruce_edge"] = [trees.make("spruce", seed=SEED + 40 + i, height=20.0 + 7.0 * ((i * 3) % N_SPRUCE_EDGE) / (N_SPRUCE_EDGE - 1),
                                   crowding=0.19 + 0.21 * (i % 3) / 2, light_from=0, **kw) for i in range(N_SPRUCE_EDGE)]
    T["birch"] = [trees.make("birch", seed=SEED + i, height=12.0 + 8.0 * ((i * 3) % N_BIRCH_IN) / (N_BIRCH_IN - 1),
                             crowding=0.45 + 0.25 * (i % 3) / 2, season=0.10 + 0.06 * (i % 3), **kw) for i in range(N_BIRCH_IN)]
    T["birch_edge"] = [trees.make("birch", seed=SEED + 30 + i, height=6.5 + 6.0 * ((i * 5) % N_BIRCH_EDGE) / (N_BIRCH_EDGE - 1),
                                  crowding=0.22 + 0.2 * (i % 3) / 2, light_from=0, season=0.09 + 0.035 * (i % 4), **kw)
                       for i in range(N_BIRCH_EDGE)]
    T["young"] = ([trees.make("spruce", seed=SEED + 60 + i, height=3.6 + 4.4 * i / (N_YOUNG_SPRUCE - 1), age=9 + 2 * i,
                              crowding=0.1 + 0.1 * (i % 3), **kw) for i in range(N_YOUNG_SPRUCE)]
                  + [trees.make("spruce_sapling", seed=SEED + 70 + i, **kw) for i in range(N_SAPLING)])
    T["birch_young"] = [trees.make("birch_sapling", seed=SEED + 80 + i, season=0.10 + 0.04 * i, **kw) for i in range(N_BIRCH_SAPLING)]
    T["alder"] = [trees.make("alder", seed=SEED + i, height=7.5 + 6.0 * i / (N_ALDER - 1), crowding=0.2 + 0.1 * (i % 3),
                             season=0.16 + 0.05 * (i % 3), **kw) for i in range(N_ALDER)]
    T["oak"] = [trees.make("oak", seed=SEED + i, height=15.0 + 6.0 * ((i * 5) % N_OAK) / (N_OAK - 1), crowding=0.3 + 0.15 * (i % 3),
                           season=0.20 + 0.045 * (i % 4), **kw) for i in range(N_OAK)]
    T["dead"] = ([trees.make("spruce_dead", seed=SEED + i, **kw) for i in range(N_DEAD - 2)]
                 + [trees.make("birch_dying", seed=SEED + 5 + i, **kw) for i in range(2)])
    T["closing"] = [trees.make("spruce", seed=SEED + 100 + i, height=12.5 + 1.2 * i, crowding=0.1 + 0.04 * i, light_from=0, detail=0.5, **kw)
                    for i in range(N_CLOSING)]                             # grown in the open: a green cone down to the ground
    T["bent"] = [trees.make("birch", seed=SEED + 90 + i, height=6.5 + 1.5 * i, crowding=0.48, season=.38 + .04 * i, **kw) for i in range(3)]
    _edge_growth(T["spruce_edge"])
    _needles(T)
    return T


def _edge_growth(trees_at_edge):
    """Short lower lateral growth by the road. Longer, light-seeking limbs
    overhead. The pivot of every spray follows its bough at all three LODs."""
    for tree in trees_at_edge:
        for ob in tree["lods"]:
            mesh = ob.data
            if mesh.get("TREES_skirt"):
                continue
            for array, prop in ((mesh.vertices, "co"), (mesh.attributes["wind_pivot"].data, "vector")):
                pts = np.empty((len(array), 3), dtype=np.float32)
                array.foreach_get(prop, pts.ravel())
                # A soft knee keeps the fine twigs apart at a branch tip.
                length = np.hypot(pts[:, 0], pts[:, 1])
                u = np.clip((pts[:, 2] - 5.5) / 2.6, 0., 1.)
                limit = 2.12 + 3.4 * u * u * (3. - 2. * u)
                excess = np.maximum(0., length - 1.32)
                reach = 1.32 + (limit - 1.32) * np.tanh(excess / (limit - 1.32))
                pts[:, :2] *= np.minimum(1., reach / np.maximum(.001, length))[:, None]
                array.foreach_set(prop, pts.ravel())
            mesh.update()
            mesh["TREES_skirt"] = True


def _less_light_through(nt):
    """A spruce needle is thick and lets hardly any light through; the card that carries a spray does, and a bough
    seen from below against the sky then glows lime green. Take most of that glow out, and its yellow."""
    for node in list(nt.nodes):
        if node.type != 'BSDF_TRANSLUCENT':
            continue
        col = node.inputs['Color']
        if col.links:
            tint = col.links[0].from_node
            for sock in tint.inputs:
                if sock.name == 'B' and sock.type == 'RGBA' and not sock.links:
                    sock.default_value = THROUGH_TINT
        for link in list(node.outputs[0].links):
            fac = link.to_node.inputs[0]
            if fac.links:
                src = fac.links[0].from_socket
                less = nt.nodes.new('ShaderNodeMath')
                less.operation = 'MULTIPLY'
                less.inputs[1].default_value = THROUGH
                nt.links.new(src, less.inputs[0])
                nt.links.new(less.outputs[0], fac)
            else:
                fac.default_value *= THROUGH


def _needles(groups):
    """Keep wet-looking diffuse detail under the cool sky. Use a local copy
    of the leaf material so other packages can still use the same species."""
    mats = {}
    for group in groups.values():
        for tree in group:
            for ob in tree["lods"]:
                mesh = ob.data
                for ix, original in enumerate(mesh.materials):
                    if not original.name.startswith("FLORA_leaf_spruce_"):
                        continue
                    if original not in mats:
                        mat = original.copy()
                        mat.name = "TREES_wet_spruce"
                        nt = mat.node_tree
                        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
                        # Both reflected colour and the light inside a spray
                        # come from the same needles. Keep the atlas and tint.
                        src = bsdf.inputs["Base Color"].links[0].from_socket
                        dest = [link.to_socket for link in src.links]
                        pigment = nt.nodes.new("ShaderNodeMixRGB")
                        pigment.blend_type = 'MULTIPLY'
                        pigment.inputs[0].default_value = 1.


                        pigment.inputs[2].default_value = NEEDLES_WET if base.wet() else NEEDLES_DRY
                        nt.links.new(src, pigment.inputs[1])
                        for socket in dest:
                            nt.links.new(pigment.outputs[0], socket)
                        _less_light_through(nt)
                        if base.wet():
                            bsdf.inputs["Specular IOR Level"].default_value = .21
                            bsdf.inputs["Roughness"].default_value = .56
                        mats[original] = mat
                    mesh.materials[ix] = mats[original]


def _specials(C, land, T, col):
    """What stands out of order, placed one by one. Returns the places (for the fields to keep away from) and the objects."""
    sp = _Spots(C, land, SEED + 3)
    rng = np.random.default_rng(SEED + 4)
    placed, logs, stumps_at, marks = [], [], [], dict(oaks=[], dead=[], birch=[])
    spruce = land.stretches(("spruce", "tunnel", "spruce_j", "spruce_gap"))

    def put(tree, at, name, lean=0.0, turn=None, scale=1.0, sink=0.12):
        """One tree at a place, as trees.place would stand it (lean about its foot towards where `turn` points +X),
        kept as a record: the records become two instancing objects, so that 180 single trees stay instances."""
        turn = rng.uniform(0, 360) if turn is None else turn
        q = Euler((0.0, math.radians(lean), math.radians(turn)), 'XYZ').to_quaternion()
        return dict(name=name, co=np.array([at["xy"][0], at["xy"][1], at["z"] - sink * scale]), q=np.array([q.w, q.x, q.y, q.z]),
                    sc=np.array([scale] * 3), ob=tree["lods"][0], me=tree["lods"][0].data, to_road=None)

    # old oaks and beeches at the tight right (both sides), set back so that no limb hangs in the car's way
    for k, at in enumerate(sp.pick(land.stretches(("old",)), HW + 6, HW + 30, 2.9, N_OAKS, bias=2.4)):
        t = T["oak"][k % len(T["oak"])]
        o = put(t, at, "TREES_oak_%02d" % k, lean=rng.uniform(0, 3), scale=rng.uniform(0.85, 1.15))
        placed.append(o)
        o["to_road"] = at["to_road"]
        marks["oaks"].append(o)
    # alder and willow along the stream at the ford, and a few more in the wet hollow
    a0 = C.at(MARK["ford"])
    k = 0
    for sd in (1, -1):
        for j in range(N_ALDERS // 2 - 6):
            d = sd * (D_IN + 0.6 + j * 2.9 + rng.uniform(-0.8, 0.8))
            s = MARK["ford"] + rng.uniform(-4.2, 4.2) + (3.0 if j % 2 else -3.0) + 0.12 * abs(d)
            p = np.asarray(C.offset(s, d), float)
            if abs(d) > D_OUT or not sp.free(p, 1.3):
                continue
            sp.pts.append((p[0], p[1], 1.3))
            at = dict(xy=p[:2], z=float(p[2]))
            placed.append(put(T["alder"][k % len(T["alder"])], at, "TREES_alder_%02d" % k, lean=rng.uniform(2, 9),
                              turn=math.degrees(math.atan2(*(np.asarray(a0.pos, float)[:2] - p[:2])[::-1])) + rng.uniform(-50, 50),
                              scale=rng.uniform(0.75, 1.15)))
            k += 1
    for at in sp.pick(land.stretches(("mixed",)), D_IN + 0.5, HW + 28, 1.6, N_ALDERS - k, bias=1.5):
        placed.append(put(T["alder"][k % len(T["alder"])], at, "TREES_alder_%02d" % k, lean=rng.uniform(0, 6), scale=rng.uniform(0.7, 1.1)))
        k += 1
    COUNT["alder and willow at the ford"] = k
    for j, at in enumerate(sp.pick(land.stretches(("old",)), D_IN + 0.8, HW + 28, 1.4, N_UNDERSTORY, bias=1.5)):   # hazel and young beech under the oaks
        placed.append(put(T["alder"][j % len(T["alder"])], at, "TREES_understory_%02d" % j, lean=rng.uniform(0, 8), scale=rng.uniform(0.4, 0.75)))
    COUNT["understory under the oaks"] = j + 1 if N_UNDERSTORY else 0
    COUNT["old oaks and beeches"] = len(marks["oaks"])
    # trees leaning out of the row (towards the road or along it), in the plantation
    n = 0
    for at in sp.pick(spruce, D_IN + 1.2, HW + 20, 1.5, N_LEANING, bias=1.8):
        t = T["spruce"][n % len(T["spruce"])]
        placed.append(put(t, at, "TREES_leaning_%02d" % n, lean=rng.uniform(6.0, 14.0), scale=rng.uniform(0.8, 1.05),
                          turn=at["to_road"] + rng.uniform(-110, 110) + (0 if abs(at["d"]) > HW + 6 else 180)))
        n += 1
    COUNT["tree leaning out of the row"] = n
    # crowns snapped off: dead spruce with the top gone, upright in the stand
    n = 0
    for at in sp.pick(spruce, D_IN + 0.8, HW + 24, 1.5, N_SNAPPED, bias=1.5):
        o = put(T["dead"][n % (N_DEAD - 2)], at, "TREES_snapped_%02d" % n, lean=rng.uniform(0, 4), scale=rng.uniform(0.7, 1.0))
        logs.append(o)
        o["to_road"] = at["to_road"]
        marks["dead"].append(o)
        n += 1
    COUNT["crown snapped off"] = n
    # standing dead trees and snags: a few left on the clear-cut, the rest among the living; some hung up in neighbours
    n = 0
    for at in (sp.pick([(a + .24 * (b-a), b, sd) for a, b, sd in land.stretches(("clearcut",))], HW + 8, D_OUT - 2, 4.0, 7) + sp.pick(land.stretches(("felled", "open")), HW + 7, HW + 38, 4.0, 4)
               + sp.pick(spruce + land.stretches(("mixed", "birch")), D_IN + 1.0, HW + 34, 1.6, N_DEAD_STANDING - 11)):
        t = T["dead"][(n * 3 + 1) % len(T["dead"])]
        hung = (n % 4 == 3)
        o = put(t, at, "TREES_snag_%02d" % n, lean=rng.uniform(20, 42) if hung else rng.uniform(0, 7), scale=rng.uniform(0.55, 1.0),
                turn=(at["to_road"] + 180 + rng.uniform(-90, 90)) if hung else None)     # a hung-up stem never leans over the road
        logs.append(o)
        if not hung:
            o["to_road"] = at["to_road"]
            marks["dead"].append(o)
        n += 1
    COUNT["standing dead trees and snags"] = n
    # windthrown trunks lying in the stand
    n = 0
    for at in sp.pick(spruce + land.stretches(("mixed", "old")), HW + 6, HW + 36, 2.0, N_WINDTHROWN, bias=1.3):
        t = T["dead"][n % (N_DEAD - 2)]
        o = put(t, at, "TREES_windthrown_%02d" % n, lean=rng.uniform(85.5, 89.5), scale=rng.uniform(0.6, 1.0), sink=-0.12,
                turn=at["to_road"] + 180 + rng.uniform(-70, 70))
        logs.append(o)
        n += 1
    COUNT["windthrown trunks lying in the stand"] = n
    # birches bent over by an old snow load, in and near the bright room
    n = 0
    for at in sp.pick(land.stretches(("birch", "birch_light")), D_IN + 2.0, HW + 18, 2.5, N_BENT_BIRCH, bias=1.4):
        placed.append(put(T["bent"][n % len(T["bent"])], at, "TREES_bent_birch_%02d" % n, lean=rng.uniform(38, 58),
                          turn=at["to_road"] + rng.uniform(60, 120) * (1 if n % 2 else -1), scale=rng.uniform(0.9, 1.2)))
        n += 1
    COUNT["a birch bent over by an old snow load"] = n
    # gaps where one was felled: the stump is left (the fields keep 2.4 m off)
    for at in sp.pick(spruce, D_IN + 0.3, HW + 18, 2.4, N_GAP_STUMPS, bias=1.7):
        stumps_at.append(at)
    COUNT["gap where one was felled, stump left"] = len(stumps_at)
    return sp, placed, logs, stumps_at, marks


def _stump_sources(M, n=6):
    """Distinct stumps: a flared, ragged cylinder with a paler cut face (old ones grey, mossed)."""
    rng = np.random.default_rng(SEED + 11)
    src = bpy.data.collections.get("TREES_sources") or bpy.data.collections.new("TREES_sources")
    src.use_fake_user = True
    out = []
    for i in range(n):
        r, h, sides = rng.uniform(0.13, 0.27), rng.uniform(0.14, 0.5), 18
        ang = np.arange(sides) * 2 * math.pi / sides
        wob = 1 + 0.14 * np.sin(ang * rng.integers(3, 6) + rng.uniform(0, 6)) + 0.09 * rng.standard_normal(sides)
        A = _Acc()
        rings = [(-0.2, 1.9), (0.0, 1.45), (0.07, 1.16), (0.18, 1.04), (h, 1.0)]
        tilt = rng.uniform(-0.12, 0.12, 2)
        a0, step = rng.uniform(0, 6.283), rng.uniform(0.02, 0.07)          # the felling cut and the back cut do not meet level:
        for z, k in rings:
            flare = 1 + (k - 1) * (1 + 0.5 * np.sin(ang * 5 + i))        # root buttresses where it flares
            zz = z + (ang * 0 + (np.cos(ang) * tilt[0] + np.sin(ang) * tilt[1]) * r * (z / h if z > 0 else 0))
            if z == h:
                zz = zz - np.where(np.cos(ang - a0) > 0.25, step, 0.0)   # a step across the face, the hinge left standing
            A.V.append(np.column_stack([np.cos(ang) * r * wob * flare, np.sin(ang) * r * wob * flare, zz]))
        for j in range(len(rings) - 1):
            for k in range(sides):
                p, q = j * sides + k, j * sides + (k + 1) % sides
                A.F.append((p, q, q + sides, p + sides))
                A.M.append(0)
        A.n = len(rings) * sides
        top = A.V[-1]
        c = top.mean(0) + (0, 0, rng.uniform(-0.01, 0.02))
        b0 = A.n
        A.V.append(np.vstack([top * (0.5, 0.5, 1) + c * (0.5, 0.5, 0), c[None]]))       # an inner ring and the centre
        for k in range(sides):
            k1 = (k + 1) % sides
            A.F.append((b0 - sides + k, b0 - sides + k1, b0 + k1, b0 + k))
            A.F.append((b0 + k, b0 + k1, b0 + sides))
            A.M += [1, 1]
        A.n += sides + 1
        ob = A.object("TREES_stump_src_%d" % i, [M["bark"], M["cut"] if i % 3 else M["moss"]], src)
        out.append(ob)
    return out


def _litter_sources(M):
    """Fallen cones, twigs and broken branches: small real meshes to instance."""
    rng = np.random.default_rng(SEED + 12)
    src = bpy.data.collections.get("TREES_sources") or bpy.data.collections.new("TREES_sources")
    src.use_fake_user = True
    cones, twigs, brash = [], [], []
    for i in range(3):                                                    # spruce cones, 9 to 14 cm, lying
        L = rng.uniform(0.09, 0.14)
        t = np.linspace(0, 1, 7)
        A = _Acc()
        A.tube(np.column_stack([t * L - L / 2, 0.006 * np.sin(t * 3), 0.014 + 0 * t]), 0.004 + 0.014 * np.sin(np.pi * t) ** 0.6, 6, cap=True)
        cones.append(A.object("TREES_cone_src_%d" % i, [M["cone"]], src))

    def branch(A, p0, d0, L, r0, depth, lift=0.0):
        n = 5
        pts, d = [np.array(p0, float)], np.array(d0, float)
        for _ in range(n):
            d = d + rng.normal(0, 0.22, 3) * (1, 1, 0.25)
            d /= np.linalg.norm(d)
            pts.append(pts[-1] + d * L / n)
        pts = np.array(pts)
        pts[:, 2] = np.maximum(pts[:, 2] * lift, 0.0) + r0 + rng.uniform(0, 0.02)
        A.tube(pts, np.linspace(r0, r0 * 0.25, n + 1), 4 if r0 < 0.02 else 5)
        if depth > 0:
            for _ in range(rng.integers(2, 5)):
                k = rng.integers(1, n)
                side = np.cross(pts[k + 1] - pts[k], (0, 0, 1))
                side = side / max(1e-9, np.linalg.norm(side)) * rng.choice((-1, 1)) + (pts[k + 1] - pts[k]) / (L / n) * 0.8
                branch(A, pts[k], side / np.linalg.norm(side), L * rng.uniform(0.3, 0.55), r0 * 0.5, depth - 1, lift)

    for i in range(5):                                                    # twigs, 25 to 70 cm
        A = _Acc()
        branch(A, (0, 0, 0), (1, 0, 0), rng.uniform(0.25, 0.7), rng.uniform(0.004, 0.008), 1)
        twigs.append(A.object("TREES_twig_src_%d" % i, [M["dead"]], src))
    for i in range(6):                                                    # brash: broken branches 1 to 2.8 m, some propped up
        A = _Acc()
        branch(A, (0, 0, 0), (1, 0, 0.1 * (i % 3)), rng.uniform(1.0, 2.8), rng.uniform(0.012, 0.03), 2, lift=0.6 * (i % 3))
        brash.append(A.object("TREES_brash_src_%d" % i, [M["dead"]], src))
    return cones, twigs, brash


def _cover_sources(M):
    """What stands low on open ground beyond the verge: dead moor grass in tussocks, heather hummocks, bracken gone rust
    and half fallen. Small real meshes to instance (the verge packages own the first 9 m)."""
    rng = np.random.default_rng(SEED + 14)
    src = bpy.data.collections.get("TREES_sources") or bpy.data.collections.new("TREES_sources")
    src.use_fake_user = True
    grass, heather, bracken = [], [], []

    def blade(A, p0, out, L, w, droop, mat=0):
        up = np.array([0, 0, 1.0])
        side = _unit(np.cross(out, up)) * w
        pts = [p0, p0 + out * L * 0.28 + up * L * 0.62, p0 + out * L * 0.62 + up * L * (0.82 - 0.3 * droop), p0 + out * L + up * L * (0.72 - 0.75 * droop)]
        for a in range(3):
            f0, f1 = 1 - a / 3.2, 1 - (a + 1) / 3.2
            A.poly([pts[a] - side * f0, pts[a] + side * f0, pts[a + 1] + side * f1, pts[a + 1] - side * f1], mat)

    for i in range(4):                                                    # tussocks of dead grass, 0.4 to 0.8 m across
        A, R = _Acc(), rng.uniform(0.1, 0.22)
        for _ in range(110):
            az, rr = rng.uniform(0, 6.283), R * rng.uniform() ** 0.6
            out = _unit(np.array([math.cos(az), math.sin(az), 0]) * (0.25 + rr / R) + rng.normal(0, 0.25, 3) * (1, 1, 0))
            blade(A, np.array([math.cos(az) * rr, math.sin(az) * rr, -0.03]), out, rng.uniform(0.3, 0.75), rng.uniform(0.006, 0.012),
                  rng.uniform(0.2, 1.0), 0 if rng.uniform() < 0.8 else 1)
        grass.append(A.object("TREES_tussock_src_%d" % i, [M["grass"], M["grass_green"]], src, smooth=False))
    for i in range(3):                                                    # heather hummocks
        A, R, H = _Acc(), rng.uniform(0.3, 0.5), rng.uniform(0.18, 0.34)
        nu, nv = 12, 5
        ring = []
        for a in range(nv + 1):
            th = 0.5 * math.pi * a / nv
            ang = np.arange(nu) * 2 * math.pi / nu
            rr = R * math.cos(th) * (1 + 0.18 * rng.standard_normal(nu)) + 0.02
            ring.append(np.column_stack([np.cos(ang) * rr, np.sin(ang) * rr, H * math.sin(th) * (1 + 0.15 * rng.standard_normal(nu)) - 0.04]))
        A.V.append(np.concatenate(ring))
        for a in range(nv):
            for b in range(nu):
                p, q = a * nu + b, a * nu + (b + 1) % nu
                A.F.append((p, q, q + nu, p + nu))
                A.M.append(0)
        A.n = (nv + 1) * nu
        for _ in range(90):                                               # sprigs standing out of it
            az, rr = rng.uniform(0, 6.283), R * rng.uniform() ** 0.5
            z = H * math.sqrt(max(0.0, 1 - (rr / R) ** 2)) - 0.05
            out = _unit(np.array([math.cos(az) * rr / R, math.sin(az) * rr / R, 0.25]) + rng.normal(0, 0.2, 3))
            blade(A, np.array([math.cos(az) * rr, math.sin(az) * rr, z]), out, rng.uniform(0.12, 0.26), rng.uniform(0.008, 0.014), 0.1, 0)
        heather.append(A.object("TREES_heather_src_%d" % i, [M["heather"]], src))
    for i in range(3):                                                    # bracken, rust, half fallen: a spine with leaflets
        A = _Acc()
        for _ in range(rng.integers(9, 15)):
            az = rng.uniform(0, 6.283)
            out, L = np.array([math.cos(az), math.sin(az), 0.0]), rng.uniform(0.45, 0.95)
            fallen, n = rng.uniform(0.35, 1.0), 10
            tt = np.linspace(0, 1, n)
            spine = np.outer(tt * L, out) + np.outer(L * (0.7 * np.sin(tt * math.pi * 0.62) * (1 - 0.75 * fallen) + 0.03), (0, 0, 1))
            spine += rng.normal(0, 0.012, spine.shape)
            side = _unit(np.cross(out, (0, 0, 1)))
            wdt = 0.2 * L * np.sin(np.clip(tt * 1.1 + 0.08, 0, 1) * math.pi) ** 0.8
            for a_ in range(1, n - 1):                                     # a pair of leaflets at every station, gaps between
                step = (spine[a_ + 1] - spine[a_]) * 0.42
                for sg in (1.0, -1.0):
                    tip = spine[a_] + sg * side * wdt[a_] + step * 1.6 + np.array([0, 0, -0.3 * wdt[a_] * rng.uniform(0.3, 1.6)])
                    A.poly([spine[a_] - step, spine[a_] + step, tip], 0)
            A.poly([spine[0] - side * 0.006, spine[0] + side * 0.006, spine[-1]], 0)      # the stalk
        bracken.append(A.object("TREES_bracken_src_%d" % i, [M["bracken"]], src, smooth=False))
    return grass, heather, bracken


def _fields(C, land, T, sp, M, col):
    G = scatter.Ground(C, bounds=land.bounds)
    # Bilinear interpolation of the density cells must not seed a tree
    # inside the setback, especially on the inside of a bend.
    trunks = scatter.band(C, [(D_IN, D_OUT, 1.)], fade=0.)
    keep_off = sp.array()
    off = scatter.away(keep_off, 0.0) if len(keep_off) else 1.0
    common = dict(bounds=land.bounds, course=C, seed=SEED, collection=col)
    F = {}
    F["spruce"] = scatter.field(
        "TREES_spruce", scatter.edge(C, HW + 7.8, T["spruce_edge"], T["spruce"], name="spruce", spacing=1.52, start=0.0, fade=1.5,
                                     jitter=38.0, lean_out=5.8),
        G, trunks * land.rule("tall") * scatter.noise(55, 8, open=0.015, sharp=0.41) * off,
        layer="TREES_spruce", align=0.0, lean=1.9, sink=0.12, size=(0.84, 1.07), **common)
    F["birch"] = scatter.field(
        "TREES_birch", scatter.edge(C, HW + 8.2, T["birch_edge"], T["birch"], name="birch", spacing=2.4, fade=2.0, jitter=60.0, lean_out=4.0),
        G, trunks * land.rule("birch") * scatter.noise(40, 7, open=0.12, sharp=0.5) * off * scatter.away(F["spruce"], 1.2),
        layer="TREES_birch", align=0.0, lean=4.0, sink=0.1, size=(0.7, 1.15), **common)
    F["young"] = scatter.field(
        "TREES_young", [dict(name="young_spruce", of=T["young"], weight=3, spacing=1.3),
                        dict(name="young_birch", of=T["birch_young"], weight=1, spacing=1.2)],
        G, trunks * land.rule("young") * scatter.noise(30, 5, open=0.25, sharp=0.3) * off * scatter.away(F["spruce"], 0.9)
        * scatter.away(F["birch"], 0.9),
        layer="TREES_young", align=0.0, lean=3.0, sink=0.05, size=(0.6, 1.3), **common)
    stumps = _stump_sources(M)
    F["stumps"] = scatter.field(
        "TREES_stumps", [scatter.source(o, name=o.name) for o in stumps], G, 1.0 * land.rule("stump") * scatter.noise(25, 4, open=0.1) * off,
        spacing=1.9, layer="TREES_stumps", align=0.3, lean=4.0, sink=0.02, size=(0.75, 1.35), **common)
    cones, twigs, brash = _litter_sources(M)
    F["litter"] = scatter.field(
        "TREES_litter", [dict(name="cone", of=[scatter.source(o, name=o.name) for o in cones], weight=3),
                         dict(name="twig", of=[scatter.source(o, name=o.name) for o in twigs], weight=2)],
        G, 1.0 * land.rule("litter") * scatter.noise(18, 2.5, open=0.3, sharp=0.2) * scatter.gather(F["spruce"], 2.5, 2.0),
        layer="TREES_litter", align=1.0, lean=0.0, sink=0.0, size=(0.7, 1.3), **common)
    F["brash"] = scatter.field(
        "TREES_brash", [scatter.source(o, name=o.name) for o in brash], G,
        1.0 * land.rule("brash") * scatter.noise(22, 3, open=0.35, sharp=0.2),
        layer="TREES_brash", align=1.0, lean=0.0, sink=0.0, size=(0.7, 1.35), **common)
    grass, heather, bracken = _cover_sources(M)
    F["cover"] = scatter.field(
        "TREES_cover", [dict(name="tussock", of=[scatter.source(o, name=o.name) for o in grass], weight=5),
                        dict(name="heather", of=[scatter.source(o, name=o.name) for o in heather], weight=2),
                        dict(name="bracken", of=[scatter.source(o, name=o.name) for o in bracken], weight=1.5)],
        G, 1.0 * land.rule("tuft") * scatter.noise(26, 3.5, open=0.3, sharp=0.3),
        layer="TREES_cover", align=0.7, lean=6.0, sink=0.02, size=(0.65, 1.5), **common)
    for k, ob in F.items():
        n = len(scatter.points(ob)["src"])
        COUNT["field " + k] = n


    F["closing"] = scatter.field(
        "TREES_closing", scatter.edge(C, 1e6, T["closing"], name="closing", spacing=1.4, jitter=50.0, lean_out=0.0),
        G, trunks * land.rule("close") * scatter.away(F["spruce"], 0.7) * off,
        layer="TREES_closing", align=0.0, lean=2.0, sink=0.1, size=(0.8, 1.25), **common)
    COUNT["field closing"] = len(scatter.points(F["closing"])["src"])
    # the broadleaf scrub past the dark arch (layers `leafy`, left, and `bush`, right):
    # instances of the edge birches, the alders, the yellow bent birches and the birch saplings that were there.
    for key, size, grain in (("leafy", LEAFY_SIZE, (26, 5, 0.05)), ("bush", BUSH_SIZE, (22, 4, 0.08))):
        F[key] = scatter.field(
            "TREES_" + key, [dict(name=key + "_birch", of=T["birch_edge"], weight=3, spacing=2.0),
                             dict(name=key + "_alder", of=T["alder"], weight=4, spacing=2.0),
                             dict(name=key + "_yellow", of=T["bent"], weight=1, spacing=2.0),
                             dict(name=key + "_sapling", of=T["birch_young"], weight=1, spacing=1.1)],
            G, trunks * land.rule(key) * scatter.noise(grain[0], grain[1], open=grain[2], sharp=0.35) * off * scatter.away(F["spruce"], 1.2),
            layer="TREES_" + key, align=0.0, lean=4.0, sink=0.1, size=size, **common)
        COUNT["field " + key] = len(scatter.points(F[key])["src"])
    # ... the dark conifers of medium height behind them (layer `copse`: the open-grown spruce at half to four fifths
    # of their size, 6 to 14 m, green to the ground) and the yellow group (layer `gold`: the yellow birches, larger).
    F["copse"] = scatter.field(
        "TREES_copse", [dict(name="copse_spruce", of=T["closing"], weight=1, spacing=1.8)],
        G, trunks * land.rule("copse") * scatter.noise(30, 5, open=0.04, sharp=0.35) * off * scatter.away(F["spruce"], 0.9)
        * scatter.away(F["closing"], 0.9) * scatter.away(F["leafy"], 1.0) * scatter.away(F["bush"], 1.0),
        layer="TREES_copse", align=0.0, lean=2.0, sink=0.1, size=COPSE_SIZE, **common)
    COUNT["field copse"] = len(scatter.points(F["copse"])["src"])
    F["gold"] = scatter.field(
        "TREES_gold", [dict(name="gold_birch", of=T["bent"], weight=1, spacing=1.9),
                       dict(name="gold_sapling", of=T["birch_young"], weight=2, spacing=1.0)],   # leaves down to the ground under the bare stems
        G, trunks * land.rule("gold") * off * scatter.away(F["spruce"], 1.2),
        layer="TREES_gold", align=0.0, lean=3.0, sink=0.1, size=GOLD_SIZE, **common)
    COUNT["field gold"] = len(scatter.points(F["gold"])["src"])
    # ... and the low rows before the wood rises (layer `low`): the same broadleaf kinds at two fifths to three fifths.
    F["low"] = scatter.field(
        "TREES_low", [dict(name="low_birch", of=T["birch_edge"], weight=3, spacing=1.8),
                      dict(name="low_alder", of=T["alder"], weight=4, spacing=1.8),
                      dict(name="low_yellow", of=T["bent"], weight=1, spacing=1.8)],
        G, trunks * land.rule("low") * scatter.noise(22, 4, open=0.06, sharp=0.35) * off * scatter.away(F["spruce"], 1.2)
        * scatter.away(F["gold"], 1.5) * scatter.away(F["copse"], 1.0),
        layer="TREES_low", align=0.0, lean=4.0, sink=0.1, size=LOW_SIZE, **common)
    COUNT["field low"] = len(scatter.points(F["low"])["src"])
    _CTX.update(G=G, trunks=trunks, off=off, common=common)
    return F, stumps


_CTX = {}


def _second_round(land, T, F):
    """The tree stands: the dark stand of the left bank (rising along the road) and the right arch's end."""
    G, trunks, off, common = (_CTX[k] for k in ("G", "trunks", "off", "common"))
    rng = np.random.default_rng(SEED + 77)
    t0 = time.time()
    s0, s1 = (float(np.interp(v, land._ts, land._stations)) for v in (STAND[1], STAND_TALL[2]))
    w0, w1 = (float(np.interp(v, land._ts, land._stations)) for v in (YWALL[1], YWALL[2]))
    for key, of, spacing in (("stand", T["closing"], 2.1), ("stand_tall", T["spruce_edge"], 2.0)):
        rule = trunks * land.rule(key) * off * scatter.away(F["spruce"], 0.9) * scatter.away(F["copse"], 1.0) * scatter.away(F["leafy"], 1.0)
        if key == "stand_tall":
            rule = rule * scatter.away(F["stand"], 1.2)
        F[key] = ob = scatter.field("TREES_" + key, [dict(name=key + "_spruce", of=of, weight=1, spacing=spacing)], G, rule,
                                    zone=scatter.along(land.C, s0 - 12., s1 + 12., HW + 9., HW + 36.),   # only this stretch is worked out
                                    layer="TREES_" + key, align=0.0, lean=2.0, sink=0.1, size=(1.0, 1.0), **common)
        me = ob.data
        n = len(me.vertices)
        if n:
            high = np.array([i["height"] for i in json.loads(ob["scatter"])["sources"]], float)
            co, src = np.zeros(n * 3, np.float32), np.zeros(n, np.int32)
            me.vertices.foreach_get("co", co)
            me.attributes["src"].data.foreach_get("value", src)
            want = np.interp(land.seconds(co.reshape(n, 3)), STAND_RISE[0], STAND_RISE[1]) * rng.uniform(0.86, 1.09, n)
            want *= np.where(rng.uniform(0., 1., n) < 0.17, rng.uniform(0.60, 0.80, n), 1.0)   # one in six stayed behind: no ruled line of tops
            for a in ("scale", "size"):
                v = np.zeros(n * 3, np.float32)
                me.attributes[a].data.foreach_get("vector", v)
                v = v.reshape(n, 3)
                g = want / np.maximum(high[src] * v[:, 2], 1.0)
                me.attributes[a].data.foreach_set("vector", (v * g[:, None]).astype(np.float32).ravel())
            me.update()
            _say("tree stands: %s %d trees, %.1f to %.1f m" % (key, n, float(want.min()), float(want.max())))
        COUNT["tree stands: dark stand behind the left bank (%s)" % key] = n
    F["ywall"] = scatter.field(
        "TREES_ywall", [dict(name="ywall_spruce", of=T["closing"], weight=1, spacing=1.7)],
        G, trunks * land.rule("ywall") * off * scatter.away(F["spruce"], 0.9) * scatter.away(F["copse"], 1.0) * scatter.away(F["bush"], 1.0)
        * scatter.away(F["low"], 1.0),
        zone=scatter.along(land.C, w0 - 12., w1 + 12., -HW - 20., -HW - 2.),
        layer="TREES_ywall", align=0.0, lean=2.0, sink=0.1, size=YWALL[5], **common)
    _say("tree stands: fields %.1fs" % (time.time() - t0))
    COUNT["tree stands: young conifers at the right arch's end"] = len(scatter.points(F["ywall"])["src"])


def _instancer(name, recs, col):
    """Single trees as one instancing object: a point each with `pick`, `rot` (w x y z) and `scale`, as a field has them."""
    if not recs:
        return None
    srcs = []
    for r in recs:
        if r["ob"] not in srcs:
            srcs.append(r["ob"])
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, r["co"])) for r in recs], [], [])
    me.attributes.new("pick", 'INT', 'POINT').data.foreach_set("value", [srcs.index(r["ob"]) for r in recs])
    me.attributes.new("rot", 'QUATERNION', 'POINT').data.foreach_set("value", np.concatenate([r["q"] for r in recs]).astype(np.float32))
    me.attributes.new("scale", 'FLOAT_VECTOR', 'POINT').data.foreach_set("vector", np.concatenate([r["sc"] for r in recs]).astype(np.float32))
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    g.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = g.nodes, g.links
    gi, go, join, io = N.new('NodeGroupInput'), N.new('NodeGroupOutput'), N.new('GeometryNodeJoinGeometry'), N.new('GeometryNodeInstanceOnPoints')
    for o in reversed(srcs):                                # the join numbers its inputs from the last link to the first
        nd = N.new('GeometryNodeObjectInfo')
        nd.inputs['Object'].default_value = o
        nd.inputs['As Instance'].default_value = True
        nd.transform_space = 'ORIGINAL'
        L.new(nd.outputs['Geometry'], join.inputs[0])
    io.inputs['Pick Instance'].default_value = True

    def named(nm, kind):
        nd = N.new('GeometryNodeInputNamedAttribute')
        nd.data_type = kind
        nd.inputs['Name'].default_value = nm
        return nd.outputs['Attribute']
    L.new(gi.outputs[0], io.inputs['Points'])
    L.new(join.outputs[0], io.inputs['Instance'])
    L.new(named('pick', 'INT'), io.inputs['Instance Index'])
    L.new(named('rot', 'QUATERNION'), io.inputs['Rotation'])
    L.new(named('scale', 'FLOAT_VECTOR'), io.inputs['Scale'])
    L.new(io.outputs['Instances'], go.inputs[0])
    ob.modifiers.new('instances', 'NODES').node_group = g
    ob["TREES_singles"] = len(recs)
    return ob


def _map_at(land, layer, xy):
    """The painted density of a layer at points (n, 2)."""
    x0, y0, _x1, _y1 = land.bounds
    xy = np.atleast_2d(np.asarray(xy, float))
    ix = np.clip(((xy[:, 0] - x0) / CELL).astype(int), 0, land.nx - 1)
    iy = np.clip(((xy[:, 1] - y0) / CELL).astype(int), 0, land.ny - 1)
    return land.maps[layer][iy, ix]


def _rec(tree, name, xy, z, lean=0.0, turn=0.0, scale=1.0, sink=0.12):
    """One single tree as a record for _instancer (as _specials' put makes them): leaning about its foot towards `turn`."""
    q = Euler((0.0, math.radians(lean), math.radians(turn)), 'XYZ').to_quaternion()
    return dict(name=name, co=np.array([xy[0], xy[1], z - sink * scale]), q=np.array([q.w, q.x, q.y, q.z]),
                sc=np.array([scale] * 3), ob=tree["lods"][0], me=tree["lods"][0].data, to_road=None)


def _edge_disorder(C, land, T, F, sp, col):

    rng = np.random.default_rng(SEED + 51)
    trunks = np.concatenate([scatter.points(F[k])["co"][:, :2] for k in ("spruce", "birch", "young", "closing")])
    old = sp.array()
    taken = []

    def one(v):
        return float(np.asarray(v, float).ravel()[0])

    def spot(lo, hi, gap, apart=16.0, srange=None, at_side=None):
        for _ in range(500):
            s, side = rng.uniform(*(srange or EDGE_S)), int(rng.choice((1, -1)))
            side = at_side or side
            if s > C.length - 60.0:
                continue
            d = side * (D_IN + rng.uniform(lo, hi))
            if any(sa - 3 < s < sb + 3 and da - 3 < d < db + 3 for sa, sb, da, db in CLEAR):
                continue
            p = np.asarray(C.offset(s, d), float)
            s2, d2 = (one(v) for v in C.locate(p[None, :2]))
            if not np.isfinite(d2) or abs(d2) < D_IN or abs(s2 - s) > 6.0:
                continue                                          # the inside of a bend: nearer to another arm of the road
            if _map_at(land, "tall", np.asarray(C.offset(s, d + side * 3.0), float)[None, :2])[0] < 0.12:
                continue                                          # only where a wall of spruce stands behind it
            if one(C.water(p[None, :2])) > 0.005:
                continue
            near = math.sqrt(float(((trunks - p[:2]) ** 2).sum(1).min()))
            if near < gap or near > 4.5:
                continue
            if len(old) and (np.hypot(old[:, 0] - p[0], old[:, 1] - p[1]) < old[:, 2] + 1.0).any():
                continue
            if any((p[0] - t[0]) ** 2 + (p[1] - t[1]) ** 2 < apart ** 2 for t in taken):
                continue
            taken.append((p[0], p[1]))
            road = np.asarray(C.at(s).pos, float)[:2] - p[:2]
            return dict(s=s, d=d, xy=p[:2].copy(), z=float(p[2]), side=side, to_road=math.degrees(math.atan2(road[1], road[0])))
        return None

    dead, live = [], []
    for k in range(N_EDGE_SNAGS):                                          # dead stems standing in the first row
        at = spot(0.05, 1.1, 0.9)
        if at is None:
            break
        dead.append(_rec(T["dead"][k % len(T["dead"])], "TREES_edge_snag_%02d" % k, at["xy"], at["z"], lean=rng.uniform(1.5, 9.0),
                         turn=rng.uniform(0, 360), scale=rng.uniform(0.5, 0.95)))
    COUNT["details: dead stem standing in the first row"] = len(dead)
    for k in range(N_EDGE_LEANERS):                                        # living, leaning out along the verge
        at = spot(0.3, 2.2, 1.0)
        if at is None:
            break
        live.append(_rec(T["spruce"][(k * 5 + 2) % len(T["spruce"])], "TREES_edge_leaner_%02d" % k, at["xy"], at["z"],
                         lean=rng.uniform(9.0, 17.0), turn=at["to_road"] + rng.uniform(25, 75) * rng.choice((-1, 1)),
                         scale=rng.uniform(0.78, 1.0)))
    for k, (sa, sb, sd) in enumerate(SLOT_LEANERS):                        # in the last tunnel: over the road, across the bright slot
        at = spot(0.2, 1.6, 1.0, apart=7.0, srange=(sa, sb), at_side=sd)
        if at is None:
            continue
        live.append(_rec(T["spruce"][(k * 7 + 4) % len(T["spruce"])], "TREES_edge_leaner_slot_%d" % k, at["xy"], at["z"],
                         lean=rng.uniform(10.5, 15.0), turn=at["to_road"] + rng.uniform(-18, 18), scale=rng.uniform(0.82, 0.98)))
    COUNT["details: tree leaning out of the first row"] = len(live)
    nf = 0
    for k in range(N_EDGE_FALLEN):                                         # come down along the edge of the wood
        at = spot(0.1, 1.6, 0.7)
        if at is None:
            break
        t = T["dead"][k % (N_DEAD - 2)]
        sc = rng.uniform(0.45, 0.7)
        L = float(t["size_m"][2]) * sc
        turn = None
        for _try in range(16):
            cand = at["to_road"] + rng.uniform(62, 105) * rng.choice((-1, 1))
            u = np.array([math.cos(math.radians(cand)), math.sin(math.radians(cand))])
            dd = [one(C.locate((at["xy"] + u * L * f)[None])[1]) for f in (0.3, 0.6, 0.85, 1.0)]
            if all(np.isfinite(v) and abs(v) > HW + 2.3 for v in dd):
                turn = cand
                break
        if turn is None:
            continue
        rise = math.degrees(math.atan2(one(C.height((at["xy"] + u * L)[None])) - at["z"], L))
        dead.append(_rec(t, "TREES_edge_fallen_%02d" % nf, at["xy"], at["z"], lean=90.0 - rise - 0.6, turn=turn, scale=sc, sink=-0.1))
        nf += 1
    COUNT["details: dead trunk come down along the wood's edge"] = nf
    _say("details: first-row things at (s, d): " + " ".join("%s:%d/%+.1f" % (r["name"][11:], *[float(np.asarray(v).ravel()[0]) for v in C.locate(r["co"][None, :2])]) for r in dead + live))
    _instancer("TREES_edge_dead", dead, col)
    return _instancer("TREES_edge_leaners", live, col)


def _gap_stumps(C, stumps, stumps_at, col):
    rng = np.random.default_rng(SEED + 13)
    for k, at in enumerate(stumps_at):
        src = stumps[k % len(stumps)]
        o = bpy.data.objects.new("TREES_stump_%02d" % k, src.data)
        o.location = (at["xy"][0], at["xy"][1], at["z"] - 0.02)
        o.rotation_euler = (rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), rng.uniform(0, 6.28))
        o.scale = (rng.uniform(0.9, 1.4),) * 3
        col.objects.link(o)


# ---------------------------------------------------------------------------------------------------- marks on trunks
_PROFILE = {}


def _trunk_profile(me, heights):
    """Centre (x, y) and radius of a tree's trunk at local heights, read off its near mesh."""
    key = me.name
    if key not in _PROFILE:
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", v)
        _PROFILE[key] = v.reshape(-1, 3)
    v = _PROFILE[key]
    out = []
    for h in np.atleast_1d(heights):
        m = (np.abs(v[:, 2] - h) < 0.22) & (v[:, 0] ** 2 + v[:, 1] ** 2 < 0.45 ** 2)
        if m.sum() < 6:
            out.append((0.0, 0.0, 0.1))
            continue
        c = np.median(v[m, :2], axis=0)
        rr = np.linalg.norm(v[m, :2] - c, axis=1)
        out.append((float(c[0]), float(c[1]), float(np.median(rr[rr < 0.4]) if (rr < 0.4).any() else 0.1)))
    return np.array(out)


def _near_trunks(C, field, dmax, only=None):
    """Trunks of a field within dmax of the centre line: dicts with what is needed to stand on their bark.
    only: the names of the meshes that count (the inner individuals: their boles are bare; an edge tree's are hidden
    behind its own green boughs on the road's side)."""
    A = scatter.points(field)
    info = __import__("json").loads(field["scatter"])
    lod0 = [bpy.data.objects.get(s["lods"][0][0]) for s in info["sources"]]
    s, d = (np.asarray(v, float) for v in C.locate(A["co"][:, :2]))
    idx = np.where(np.isfinite(d) & (np.abs(d) < dmax))[0]
    out = []
    for i in idx:
        ob = lod0[int(A["src"][i])]
        if ob is None or (only is not None and ob.data.name not in only):
            continue
        out.append(dict(co=A["co"][i], q=A["rot"][i], sc=A["scale"][i], me=ob.data, s=float(s[i]), d=float(d[i]),
                        to_road=np.asarray(C.at(float(s[i])).pos, float)[:2] - A["co"][i][:2]))
    return out


def _on_bark(t, h, n_xy, inside=0.0):
    """The world point on the bark of trunk t at height h (m above its foot) on the side n_xy (unit, world), and the radius."""
    lh = h / t["sc"][2]
    cx, cy, r = _trunk_profile(t["me"], [lh])[0]
    c = t["co"] + _qrot(t["q"][None], np.array([[cx * t["sc"][0], cy * t["sc"][1], h]]))[0]
    r = r * t["sc"][0]
    return c + np.array([n_xy[0], n_xy[1], 0.0]) * (r - inside), r, c


def _unit(v):
    v = np.asarray(v, float)
    return v / max(1e-9, np.linalg.norm(v))


def _trunk_marks(C, F, marks, M, col, T):
    rng = np.random.default_rng(SEED + 21)
    near = _near_trunks(C, F["spruce"], HW + 13, {t["lods"][0].data.name for t in T["spruce"]})
    near.sort(key=lambda t: abs(t["d"]))
    # ---- low dead branches on the near trunks (grey whorls under the green), and branches hanging broken
    A, nb = _Acc(), 0
    pick = [near[i] for i in rng.permutation(min(len(near), 3 * N_DEAD_BRANCH_TRUNKS))[:N_DEAD_BRANCH_TRUNKS]] if near else []
    for t in pick:
        for _ in range(rng.integers(*DEAD_BRANCHES_PER_TRUNK)):
            h = rng.uniform(1.3, 7.5)
            az = rng.uniform(0, 2 * math.pi)
            n = np.array([math.cos(az), math.sin(az)])
            p, r, _c = _on_bark(t, h, n, inside=0.03)
            L = rng.uniform(0.7, 2.3) * (1.0 - 0.05 * h)
            droop = rng.uniform(0.1, 0.5)
            k = np.linspace(0, 1, 6)
            pts = p + np.outer(k * L, (n[0], n[1], 0)) + np.outer(-droop * L * k ** 1.6 + 0.12 * L * k ** 4, (0, 0, 1))
            pts[1:] += rng.normal(0, 0.02, (5, 3))
            A.tube(pts, np.linspace(rng.uniform(0.011, 0.02), 0.003, 6), 4)
            for _j in range(rng.integers(1, 4)):                          # side twigs
                j = rng.integers(2, 5)
                side = _unit(np.cross(pts[j + 1] - pts[j], (0, 0, 1))) * rng.choice((-1, 1)) + _unit(pts[j + 1] - pts[j]) * 0.7
                q = pts[j] + np.outer(np.linspace(0, 1, 4) * L * rng.uniform(0.15, 0.35), _unit(side + (0, 0, -0.25)))
                A.tube(q, np.linspace(0.005, 0.0015, 4), 3)
            nb += 1
    A.object("TREES_dead_branches", [M["dead"]], col)
    COUNT["low dead branches on the near trunks"] = nb
    A, nh = _Acc(), 0
    for t in (near[5::max(1, len(near) // (N_HANGING + 1))][:N_HANGING] if near else []):
        h = rng.uniform(3.2, 7.0)
        n = _unit(_unit(t["to_road"]) + rng.normal(0, 0.8, 2))
        p, r, _c = _on_bark(t, h, n, inside=0.02)
        L = rng.uniform(1.2, 2.6)
        k = np.linspace(0, 1, 8)
        out = 0.22 * L * (1 - (1 - k) ** 3)                                # out a little, then straight down: torn at the collar
        pts = p + np.outer(out, (n[0], n[1], 0)) + np.outer(-L * k ** 1.5, (0, 0, 1)) + np.outer(0.05 * np.sin(k * 5), (n[1], -n[0], 0))
        A.tube(pts, np.linspace(rng.uniform(0.016, 0.028), 0.004, 8), 5)
        for j in range(2, 7):
            side = _unit(np.array([n[1], -n[0], 0]) * rng.choice((-1, 1)) + (0, 0, -0.9))
            q = pts[j] + np.outer(np.linspace(0, 1, 4) * L * rng.uniform(0.12, 0.3), side)
            A.tube(q, np.linspace(0.006, 0.002, 4), 3)
        nh += 1
    A.object("TREES_hanging_branches", [M["dead"]], col)
    COUNT["branch hanging broken"] = nh
    # ---- the forester's blue paint dots (sprayed blobs at breast height, facing the road) and forwarder scars low down
    A, nd, ns = _Acc(), 0, 0
    road_side = [t for t in near if abs(t["d"]) < HW + 11]
    for t in (road_side[2::max(1, len(road_side) // (N_BLUE_DOTS + 1))][:N_BLUE_DOTS] if road_side else []):
        n = _unit(_unit(t["to_road"]) + rng.normal(0, 0.35, 2))
        h = rng.uniform(1.25, 1.6)
        p, r, c = _on_bark(t, h, n)
        tang = np.array([-n[1], n[0], 0.0])
        size = rng.uniform(0.04, 0.062)                                   # a sprayed blob 8 to 12 cm across

        def wrap(u, v):                                                    # arc length round the trunk, height: on the bark
            th = np.asarray(u) / r
            return c + np.outer(np.cos(th) * (r + 0.006), (n[0], n[1], 0)) + np.outer(np.sin(th) * (r + 0.006), tang) + np.outer(v, (0, 0, 1))
        ang = np.arange(16) * 2 * math.pi / 16
        rr = size * (1 + 0.1 * np.sin(ang * 3 + rng.uniform(0, 6)) + 0.05 * rng.standard_normal(16))
        A.poly(wrap(np.cos(ang) * rr, np.sin(ang) * rr * 1.12), 0)
        if rng.uniform() < 0.65:                                           # where the can was held too long the paint ran
            w, run, u0 = rng.uniform(0.005, 0.01), rng.uniform(0.04, 0.13), rng.uniform(-0.35, 0.35) * size
            A.poly(wrap([u0 - w, u0 + w, u0 + 0.4 * w, u0 - 0.4 * w], [-0.75 * size, -0.75 * size, -size - run, -size - run]), 0)
        nd += 1
    for t in (road_side[0::max(1, len(road_side) // (N_SCARS + 1))][:N_SCARS] if road_side else []):
        n = _unit(_unit(t["to_road"]) + rng.normal(0, 0.25, 2))
        tang = np.array([-n[1], n[0], 0.0])
        h0, hh, wdt = rng.uniform(0.25, 0.6), rng.uniform(0.35, 0.8), rng.uniform(0.5, 0.95)      # height above ground, length, arc in rad
        rows, cols = 7, 6
        grid = []
        for a in range(rows):
            z = h0 + hh * a / (rows - 1)
            p, r, c = _on_bark(t, z, n)
            wa = wdt * math.sin(math.pi * (a + 0.6) / (rows + 0.2)) ** 0.7 * rng.uniform(0.85, 1.1)
            th = np.linspace(-wa / 2, wa / 2, cols) + rng.uniform(-0.03, 0.03)
            grid.append(c + np.outer(np.cos(th) * (r + 0.004), (n[0], n[1], 0)) + np.outer(np.sin(th) * (r + 0.004), tang))
        b0 = A.n
        A.V.append(np.concatenate(grid))
        for a in range(rows - 1):
            for b in range(cols - 1):
                p = b0 + a * cols + b
                A.F.append((p, p + 1, p + cols + 1, p + cols))
                A.M.append(1)
        A.n += rows * cols
        ns += 1
    A.object("TREES_trunk_marks", [M["paint"], M["scar"]], col)
    COUNT["paint mark of the forester on a trunk (blue dot)"] = nd
    COUNT["trunk scarred by a forwarder"] = ns
    # ---- bracket fungus on dead stems and on birches; ivy on oaks
    A, nf = _Acc(), 0
    hosts = [dict(o, to_road=np.array([math.cos(math.radians(o["to_road"])), math.sin(math.radians(o["to_road"]))])) for o in marks["dead"]]
    for k in range(N_FUNGUS):
        if not hosts:
            break
        t = hosts[k % len(hosts)]
        n = _unit(_unit(t["to_road"]) + rng.normal(0, 0.6, 2))
        h = rng.uniform(0.6, 3.2)
        p, r, c = _on_bark(t, h, n, inside=0.01)
        tang = np.array([-n[1], n[0], 0.0])
        w = rng.uniform(0.07, 0.16)
        ang = np.linspace(-1.35, 1.35, 9)
        rim = p + np.outer(np.cos(ang) * w, (n[0], n[1], 0)) + np.outer(np.sin(ang) * w * 1.25, tang)
        b0 = A.n
        A.V.append(np.vstack([rim + (0, 0, 0.012), rim * 1.0 + (0, 0, -0.012), (p + (0, 0, 0.05))[None], (p + (0, 0, -0.07))[None]]))
        for j in range(8):
            A.F += [(b0 + j, b0 + j + 1, b0 + 18), (b0 + 9 + j + 1, b0 + 9 + j, b0 + 19), (b0 + j, b0 + 9 + j, b0 + 9 + j + 1, b0 + j + 1)]
            A.M += [0, 0, 0]
        A.n += 20
        nf += 1
    A.object("TREES_fungus", [M["fungus"]], col)
    COUNT["bracket fungus"] = nf
    A, ni = _Acc(), 0
    for host in marks["oaks"][:N_IVY]:
        top = rng.uniform(3.5, 7.0)
        prof = {}
        for _ in range(1700):
            h = top * rng.uniform(0, 1) ** 1.4
            az = rng.uniform(0, 2 * math.pi)
            n = np.array([math.cos(az), math.sin(az)])
            hk = round(h * 2) / 2
            if hk not in prof:
                prof[hk] = _on_bark(host, max(0.3, hk), np.array([1.0, 0.0]))
            _p, r, c = prof[hk]
            c = c + (0, 0, h - max(0.3, hk))
            base_p = c + np.array([n[0], n[1], 0]) * (r + rng.uniform(0.0, 0.09))
            sz = rng.uniform(0.03, 0.065)
            up = _unit(np.array([rng.normal(0, 0.5) * -n[1], rng.normal(0, 0.5) * n[0], -1.0]))     # leaves hang, tips down
            sd = _unit(np.cross(up, (n[0], n[1], rng.normal(0, 0.4))))
            A.poly([base_p, base_p + sd * sz * 0.55 + up * sz * 0.35, base_p + up * sz, base_p - sd * sz * 0.55 + up * sz * 0.35], 0)
        ni += 1
    A.object("TREES_ivy", [M["ivy"]], col, smooth=False)
    COUNT["ivy on an oak"] = ni


# ---------------------------------------------------------------------------------------------------- the floor
def _habitat_image(land):
    """The rooms as a packed picture (2 m a pixel): R heath, G felled ground, B leaf litter. Made by this code."""
    img = bpy.data.images.get("TREES_habitat")
    if img is None:
        img = bpy.data.images.new("TREES_habitat", land.nx, land.ny, alpha=False, float_buffer=False)
    px = np.ones((land.ny, land.nx, 4), np.float32)
    for c, k in enumerate(("heath", "felled", "leaf")):
        px[:, :, c] = np.clip(land.floor[k], 0.0, 1.0)
    img.colorspace_settings.name = 'Non-Color'                           # BEFORE the pixels: changing it afterwards reloads the
    img.pixels.foreach_set(px.ravel())                                   # picture and a generated one comes back black
    img.pixels[0] = float(px.ravel()[0])                                 # marks it changed, so that pack() really packs it
    img.pack()
    _say("habitat picture %d x %d packed: %s" % (land.nx, land.ny, bool(img.packed_file)))
    return img


def _floor_material(land=None):
    """COURSE_forest: a needle carpet with moss and bare wet soil, in world space (no UVs needed)."""
    rain = base.wet()
    m = bpy.data.materials.get("COURSE_forest") or bpy.data.materials.new("COURSE_forest")
    if m.get("TREES_floor"):
        return m
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    for n in list(N):
        N.remove(n)
    out, b, geo = N.new("ShaderNodeOutputMaterial"), N.new("ShaderNodeBsdfPrincipled"), N.new("ShaderNodeNewGeometry")
    L.new(b.outputs[0], out.inputs[0])

    def noise(scale, detail=5.0, rough=0.55):
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, rough
        L.new(geo.outputs["Position"], n.inputs["Vector"])
        return n

    def ramp(src, lo, hi):
        r = N.new("ShaderNodeMapRange")
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = lo, hi
        L.new(src, r.inputs["Value"])
        return r.outputs[0]

    def mix(fac, a, b_):
        x = N.new("ShaderNodeMixRGB")
        for i, v in ((1, a), (2, b_)):
            if isinstance(v, tuple):
                x.inputs[i].default_value = (*v, 1.0)
            else:
                L.new(v, x.inputs[i])
        if isinstance(fac, float):
            x.inputs[0].default_value = fac
        else:
            L.new(fac, x.inputs[0])
        return x.outputs[0]

    k = 0.6 if rain else 1.0                                              # wet: everything a stop darker
    big, mid, fine, grain = noise(0.09, 3.0), noise(0.3, 5.0), noise(3.0, 6.0, 0.65), noise(90.0, 3.0, 0.7)
    needles = mix(grain.outputs["Fac"], (0.07 * k, 0.032 * k, 0.014 * k), (0.028 * k, 0.014 * k, 0.007 * k))
    needles = mix(ramp(fine.outputs["Fac"], 0.35, 0.7), needles, (0.10 * k, 0.052 * k, 0.02 * k))          # drifts of paler old needles
    moss = mix(fine.outputs["Fac"], (0.02 * k, 0.06 * k, 0.008 * k), (0.05 * k, 0.09 * k, 0.012 * k))
    soil = (0.014 * k, 0.011 * k, 0.008 * k)
    col = mix(ramp(mid.outputs["Fac"], 0.5, 0.6), needles, moss)                                           # moss in patches
    col = mix(ramp(big.outputs["Fac"], 0.6, 0.7), col, soil)                                                 # bare dark ground here and there
    if land is not None:                                                  # every room its own floor, from the habitat picture
        x0, y0, x1, y1 = land.bounds
        mp, tex, sep = N.new("ShaderNodeMapping"), N.new("ShaderNodeTexImage"), N.new("ShaderNodeSeparateColor")
        mp.vector_type = 'POINT'
        mp.inputs["Location"].default_value = (-x0 / (x1 - x0), -y0 / (y1 - y0), 0.0)
        mp.inputs["Scale"].default_value = (1.0 / (x1 - x0), 1.0 / (y1 - y0), 1.0)
        tex.image, tex.extension, tex.interpolation = _habitat_image(land), 'EXTEND', 'Linear'
        L.new(geo.outputs["Position"], mp.inputs["Vector"])
        L.new(mp.outputs["Vector"], tex.inputs["Vector"])
        L.new(tex.outputs["Color"], sep.inputs[0])
        patch = noise(0.8, 4.0)

        def part(chan, lo=0.35, hi=0.65):                                  # the map's share, its border torn by noise
            a = N.new("ShaderNodeMath")
            a.operation = 'ADD'
            L.new(sep.outputs[chan], a.inputs[0])
            m2 = N.new("ShaderNodeMath")
            m2.operation = 'MULTIPLY_ADD'
            L.new(patch.outputs["Fac"], m2.inputs[0])
            m2.inputs[1].default_value, m2.inputs[2].default_value = 0.5, -0.25
            L.new(m2.outputs[0], a.inputs[1])
            return ramp(a.outputs[0], lo, hi)
        heath = mix(ramp(fine.outputs["Fac"], 0.3, 0.7), (0.13 * k, 0.16 * k, 0.045 * k), (0.085 * k, 0.095 * k, 0.03 * k))   # dead grass, olive
        heath = mix(ramp(mid.outputs["Fac"], 0.56, 0.66), heath, (0.04 * k, 0.024 * k, 0.026 * k))                            # heather, dark
        felled = mix(fine.outputs["Fac"], (0.075 * k, 0.06 * k, 0.045 * k), (0.03 * k, 0.025 * k, 0.02 * k))                  # torn grey-brown soil
        felled = mix(ramp(mid.outputs["Fac"], 0.55, 0.65), felled, (0.035 * k, 0.065 * k, 0.015 * k))
        leaf = mix(ramp(grain.outputs["Fac"], 0.35, 0.65), (0.16 * k, 0.17 * k, 0.035 * k), (0.085 * k, 0.066 * k, 0.022 * k)) # yellow and rust leaves
        leaf = mix(ramp(fine.outputs["Fac"], 0.5, 0.75), leaf, (0.03 * k, 0.02 * k, 0.012 * k))                             # wet dark ground between
        col = mix(part("Red"), col, heath)
        col = mix(part("Green"), col, felled)
        col = mix(part("Blue", 0.3, 0.7), col, leaf)
    L.new(col, b.inputs["Base Color"])
    rg = N.new("ShaderNodeMapRange")                                                                         # wet soil shines, moss and needles do not
    L.new(ramp(big.outputs["Fac"], 0.6, 0.72), rg.inputs["Value"])
    rg.inputs["To Min"].default_value, rg.inputs["To Max"].default_value = (0.72, 0.28) if rain else (0.95, 0.9)
    L.new(rg.outputs[0], b.inputs["Roughness"])
    bp, add = N.new("ShaderNodeBump"), N.new("ShaderNodeMath")
    add.operation = 'ADD'
    L.new(fine.outputs["Fac"], add.inputs[0])
    L.new(grain.outputs["Fac"], add.inputs[1])
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 0.8, 0.03
    L.new(add.outputs[0], bp.inputs["Height"])
    L.new(bp.outputs["Normal"], b.inputs["Normal"])
    m["TREES_floor"] = 1
    if rain:
        m["wet"] = 'its own'                                              # made wet here: the mark wet.wetten leaves alone
    return m


def _floor(C, land, col):
    """The material of the land kind, and a stand-in floor where no mesh of the course's land is in the scene."""
    mat = _floor_material(land)
    lands = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.get("part") == "land"]
    if lands:
        COUNT["forest floor: needle carpet with moss and brash"] = 1
        return None
    s = np.arange(0.0, C.length - 1.0, 4.0)
    for side, nm in ((1, "L"), (-1, "R")):
        cols = [side * v for v in (HW + W.VERGE_REACH - 1.0, HW + 12.0, HW + 17.0, HW + 23.0, HW + 30.0, HW + 38.0, D_OUT + 6.0)]
        o = base._ribbon("TREES_floor_" + nm, C, s, cols if side < 0 else cols[::-1], col, mat, zoff=-0.03)
        o["TREES_standin"] = 1
    COUNT["forest floor: needle carpet with moss and brash"] = 1
    return True


# ---------------------------------------------------------------------------------------------------- what moves
def _leaf_fall(C, land, M, col, name="TREES_leaf_fall", rooms=("birch",), n=N_FALLING_LEAVES, mat="leaf", size=1.0, label="yellow birch leaves in the air"):
    """Yellow birch leaves coming down in the bright room: points that fall, drift and turn with Scene Time and
    start again at the top (no simulation, no Python at render time)."""
    rng = np.random.default_rng(SEED + 31)
    st = [(a, b) for a, b, sd in land.stretches(rooms)]
    if not st:
        return None
    s0, s1 = min(a for a, _ in st) - 6.0, max(b for _, b in st) + 8.0
    s = rng.uniform(s0, s1, n)
    d = rng.normal(0.0, 8.0, n).clip(-24, 24)
    d = np.sign(d + 1e-9) * (LEAF_CLEAR + np.abs(d))                       # the car's own corridor stays free (drift is under 1.3 m)
    p = np.asarray(C.offset(s, d), float)
    if name != "TREES_leaf_fall":                                          # a room with a tight bend: a place beside one arm of the
        d2 = np.asarray(C.locate(p[:, :2])[1], float)                      # road may lie over the other; those leaves are left out
        p = p[np.isfinite(d2) & (np.abs(d2) >= LEAF_CLEAR + 0.25)]
    H = 13.0
    me = bpy.data.meshes.new(name)
    me.from_pydata(p.tolist(), [], [])
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    src = bpy.data.collections.get("TREES_sources") or bpy.data.collections.new("TREES_sources")
    A = _Acc()
    A.poly([(-0.018 * size, 0, 0), (0, -0.013 * size, 0.004 * size), (0.02 * size, 0, 0), (0, 0.013 * size, 0.004 * size)], 0)
    leaf = A.object(name + "_src", [M[mat]], src, smooth=False)
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = g.nodes, g.links
    gi, go, tm, idx = N.new('NodeGroupInput'), N.new('NodeGroupOutput'), N.new('GeometryNodeInputSceneTime'), N.new('GeometryNodeInputIndex')

    def rnd(lo, hi, seed):
        r = N.new('FunctionNodeRandomValue')
        r.data_type = 'FLOAT'
        r.inputs[2].default_value, r.inputs[3].default_value = lo, hi
        r.inputs['Seed'].default_value = seed
        L.new(idx.outputs[0], r.inputs['ID'])
        return r.outputs[1]

    def math_(op, a, b=None):
        n = N.new('ShaderNodeMath')
        n.operation = op
        for i, v in ((0, a), (1, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    t = tm.outputs['Seconds']
    fallen = math_('FLOORED_MODULO', math_('ADD', math_('MULTIPLY', t, rnd(0.7, 1.7, 1)), rnd(0.0, H, 2)), H)      # metres fallen, wraps at H
    ph = math_('ADD', math_('MULTIPLY', t, rnd(1.5, 4.0, 3)), rnd(0.0, 6.28, 4))
    dx = math_('ADD', math_('MULTIPLY', math_('SINE', ph), rnd(0.1, 0.45, 5)), math_('MULTIPLY', fallen, 0.05))     # flutter, and the wind's drift
    dy = math_('ADD', math_('MULTIPLY', math_('COSINE', math_('MULTIPLY', ph, 0.83)), rnd(0.1, 0.4, 6)), math_('MULTIPLY', fallen, 0.03))
    off = N.new('ShaderNodeCombineXYZ')
    L.new(dx, off.inputs[0])
    L.new(dy, off.inputs[1])
    L.new(math_('SUBTRACT', H, fallen), off.inputs[2])
    sp_ = N.new('GeometryNodeSetPosition')
    L.new(gi.outputs[0], sp_.inputs['Geometry'])
    L.new(off.outputs[0], sp_.inputs['Offset'])
    rot = N.new('ShaderNodeCombineXYZ')
    L.new(math_('MULTIPLY', ph, 1.7), rot.inputs[0])
    L.new(math_('MULTIPLY', math_('SINE', ph), 1.2), rot.inputs[1])
    L.new(math_('ADD', ph, rnd(0, 6.28, 7)), rot.inputs[2])
    inst, info = N.new('GeometryNodeInstanceOnPoints'), N.new('GeometryNodeObjectInfo')
    info.inputs[0].default_value = leaf
    L.new(sp_.outputs[0], inst.inputs['Points'])
    L.new(info.outputs['Geometry'], inst.inputs['Instance'])
    L.new(rot.outputs[0], inst.inputs['Rotation'])
    L.new(rnd(0.8, 1.6, 8), inst.inputs['Scale'])
    L.new(inst.outputs[0], go.inputs[0])
    ob.modifiers.new(name, 'NODES').node_group = g
    COUNT[label] = len(p)
    return ob


def _wind(F, placed, more=None):
    """Crowns and branch tips sway (stored in the file: Geometry Nodes reading Scene Time). blur=False: at 30 m/s the
    wind's centimetres are lost in the blur of the passing trunks, and the frame is a fifth cheaper."""
    wind.sway([F["spruce"], F["birch"], F["young"], F["cover"], F["closing"]] + [F[k] for k in ("leafy", "bush", "copse", "gold", "low", "stand", "stand_tall", "ywall") if k in F], seed=SEED,
              direction_deg=WIND_TO, blur=False, **WIND)
    if placed is not None:
        wind.sway([placed], seed=SEED, direction_deg=WIND_TO, blur=False, **WIND)
    if more is not None:
        wind.sway([more], seed=SEED, direction_deg=WIND_TO, blur=False, **WIND)


TINT = dict(hue=0.022, value=0.24, saturation=0.14)        # how far a tree or a tuft may differ from its neighbour


def _tint():
    """No two trees of a stand have the same green: every material of the instanced sources follows the `tint` number
    its field gives each instance (slow patches mixed with the thing's own). Single trees keep their colour."""
    mats = []
    for c in ("TREES_sources", "FLORA_sources"):
        cc = bpy.data.collections.get(c)
        for o in (cc.objects if cc else []):
            if o.type == 'MESH':
                mats += [m for m in o.data.materials if m is not None and m not in mats]
    scatter.tint(mats, **TINT)
    return len(mats)


# ---------------------------------------------------------------------------------------------------- the package
def build():
    t0 = time.time()
    C = base.course_of()
    col = _coll()
    M = _mats()
    land = _Land(C)
    _say("maps %.1fs" % (time.time() - t0))
    T = _individuals()
    _say("individuals %d in %.1fs" % (sum(len(v) for v in T.values()), time.time() - t0))
    sp, placed, logs, stumps_at, marks = _specials(C, land, T, col)
    singles = _instancer("TREES_singles", placed, col)                    # living single trees: they sway with the rest
    _instancer("TREES_singles_dead", logs, col)                           # snags, snapped and lying trunks: stiff
    F, stumps = _fields(C, land, T, sp, M, col)
    _say("fields %.1fs" % (time.time() - t0))
    _gap_stumps(C, stumps, stumps_at, col)
    _trunk_marks(C, F, marks, M, col, T)
    _floor(C, land, col)
    _leaf_fall(C, land, M, col)
    leaners = None
    for what, call in (("tree stands", lambda: _second_round(land, T, F)),
                       ("edge disorder", lambda: _edge_disorder(C, land, T, F, sp, col)),
                       ("oak leaves", lambda: _leaf_fall(C, land, M, col, name="TREES_leaf_fall_oak", rooms=("old",), n=N_OAK_LEAVES,
                                                          mat="leaf_oak", size=2.3, label="brown oak and beech leaves in the air"))):
        try:
            got = call()
            if what == "edge disorder":
                leaners = got
        except Exception as e:
            _say("details: %s left out: %r" % (what, e))
    _wind(F, singles, leaners)
    try:
        _say("tint on %d materials" % _tint())
    except Exception as e:                                                 # colour variety is never worth a failed build
        _say("tint left out: %r" % (e,))
    for o in col.objects:                                                  # everything of the package answers to its name
        if not o.name.startswith("TREES_"):
            o.name = "TREES_" + o.name
    real = sum(len(o.data.polygons) for o in col.objects if o.type == 'MESH')
    srcp = sum(len(o.data.polygons) for c in ("TREES_sources", "FLORA_sources") if bpy.data.collections.get(c)
               for o in bpy.data.collections[c].objects if o.type == 'MESH')
    _say("polygons: %d real in the scene (collection TREES), %d in the sources that are instanced" % (real, srcp))
    for k in sorted(COUNT):
        _say("count %-50s %d" % (k, COUNT[k]))
    _say("built in %.1fs" % (time.time() - t0))
