"""Generate near and distant forest layers along the course."""
import math
import os
import sys

import bpy
import numpy as np

import base
import world as W

ID = "FOREST"
SEED = 41
HALF_ROAD = W.ROAD_WIDTH / 2
NEAR = HALF_ROAD + W.NEAR_REACH  # first tree bases. The ground overlaps at the seam
X_BEHIND = -260.0                # nothing is built behind the start: no camera looks back

# ---- the land ------------------------------------------------------------------------------------------------
# hills: (name, x, y, height, radius along, radius across, turn in degrees)
HILLS = (
    ("north_shoulder", 560.0, 420.0, 76.0, 300.0, 190.0, 15.0),
    ("north_massif", 920.0, 930.0, 185.0, 720.0, 420.0, 10.0),
    ("far_north_ridge", 2300.0, 1750.0, 235.0, 1200.0, 480.0, 30.0),
    ("south_massif", 880.0, -800.0, 150.0, 560.0, 310.0, -8.0),
    ("rim_hill", 1570.0, -170.0, 62.0, 290.0, 210.0, 35.0),
    ("east_knoll", 1950.0, 400.0, 120.0, 380.0, 280.0, 20.0),
)
VALLEY_AT, VALLEY_TURN = (1650.0, -700.0), 45.0     # a point of the valley's axis and its direction (degrees)
VALLEY_DEPTH, VALLEY_HALF = 27.0, 620.0             # how far the floor lies under the plateau, half width of the trough
RIDGE_Q, RIDGE_H = 800.0, 240.0                     # the south-east ridge: crest this far beyond the axis, this high
RELIEF = 0.6                                         # all hills and the ridge times this: from the road the far skylines
                                                     # stand 4 to 5 degrees over the horizon, under the windscreen's upper third
TREE_LINE, TREE_LINE_VAR = 111.0, 33.0              # plantation ends about here (m above the road), ragged
MIST_AMOUNT = (0.30, 0.24)                           # how much of the view a mist band takes at its densest (the banks themselves are volumes)
MIST_Z, CLOUD_BASE = (43.0, 79.0), (145.0, 176.0)    # level mist bands; the cloud base takes the hills between these heights
BLOCK_M, BLOCK_TURN = 230.0, 24.0                   # size of a plantation block, the turn of the block grid
# kinds of cover
GRASS, MOOR, FELL_NEW, FELL_OLD, RESTOCK, THICKET, POLE, TALL, LARCH, THROWN, ROCK, ROAD, WATER, FIELD = range(14)
KIND_H = np.array([0, 0, 0, 0, 2.2, 7.0, 15.0, 24.0, 20.0, 0, 0, 0, 0, 0], np.float32)       # canopy height, m
# rooms of world.ROOMS beyond 45 m: kind on the left, on the right, and how far out the room reaches
ROOM_L = np.array([MOOR, RESTOCK, TALL, TALL, MOOR, TALL, FELL_OLD, TALL, POLE, POLE, TALL, POLE, TALL], np.int8)
ROOM_R = np.array([TALL, POLE, THICKET, RESTOCK, RESTOCK, TALL, THICKET, TALL, POLE, POLE, FELL_NEW, FELL_OLD, RESTOCK], np.int8)
# (the right of the last two rooms is the far side of the clear-cut: open, so that the valley shows over the road's last arm;
#  the tunnel there is TREES' band of 45 m)
REACH_L = np.array([300, 280, 150, 150, 240, 160, 130, 150, 140, 140, 160, 140, 170], np.float32)
REACH_R = np.array([150, 140, 130, 150, 270, 160, 120, 150, 140, 140, 330, 300, 300], np.float32)
FAN = dict(a0=-74.0, a1=-22.0, r=780.0)    # the open view from the clear-cut over the falling ground
# On the heath behind the fence, at the brow and beside the birches the young
# stand continues beyond TREES. Centres are measured from a place on the road
# in the car data. The borders belong to the ground, with no camera dependency.
# second, distance forward, offset from tarmac (+ left), along and across radii
HEATHS = ((1.25, 72., 54., 85., 47.),
          (7.25, 32., -37., 39., 24.),
          (8.00, 57., 57., 61., 46.),
          (19.0, 85., 115., 100., 105.))
# single things; those of the valley in its own coordinates (m along the axis, m across it towards the ridge)
LARCH_AT = ((470.0, 335.0, 85.0), (1345.0, -330.0, 80.0))     # x, y, radius
LARCH_VQ = ((150.0, 520.0, 125.0),)
THROWN_AT = ((1010.0, -205.0, 42.0), (405.0, 262.0, 36.0))
GAPS_AT = ((880.0, 885.0, 90.0),)                    # felled squares on a skyline


WOODS_AT = ((992.0, -166.0, 62.0, 7), (1082.0, -218.0, 58.0, 7), (1118.0, -290.0, 46.0, 6))
GAPS_VQ = ((-620.0, 800.0, 100.0), (720.0, 790.0, 110.0))
SCAR_VQ = (260.0, 560.0)                             # landslip on the ridge's face
QUARRY_AT = (655.0, 352.0)                           # a notch for road stone in the north shoulder
FARM_VQ = (520.0, 400.0)
PYLON_VQ = ((-760.0, 150.0), (980.0, 1040.0))        # from the valley up over the ridge
PYLONS = 8
# ---- counts ----------------------------------------------------------------------------------------------------
MAP_NEAR = (lambda b: b + (int(round(1792 * (b[2] - b[0]) / 2180.0)), int(round(1120 * (b[3] - b[1]) / 1360.0))))(W.place_box(-420.0, -620.0, 1760.0, 740.0))       # x0, y0, x1, y1, pixels
MAP_FAR = (-400.0, -3000.0, 4100.0, 2700.0, 1200, 1520)
GRID_NEAR, GRID_MID, GRID_FAR = 6.0, 16.0, 50.0
TREE_STEP = (2.6, 5.2, 10.0)                         # spacing of trees: to 380 m, to 1000 m, beyond
STUMP_REACH = 210.0
CLOUDS = ((-380.0, 230.0, 40.0, 560.0, 150.0, 17.0), (360.0, 330.0, 58.0, 640.0, 170.0, 20.0),
          (-1050.0, 170.0, 30.0, 460.0, 130.0, 15.0), (980.0, 420.0, 74.0, 520.0, 150.0, 18.0))   # along, across, z, half sizes
CLOUD_DENSITY = 0.0045                               # per metre at a bank's heart: a veil with holes, not a wall
CLOUD_DRIFT = (38.0, 26.0)                           # metres over the film, along the valley
BAND_DRIFT = (-150.0, -105.0, 26.0)                  # the tears in the level mist bands travel this far over the film (m; the noise's cells are 480 m)
VEIL_SIGMA, VEIL_SIGMA_DRY = 0.00042, 0.00012
AIR_RGB, AIR_RGB_DRY = (0.455, 0.465, 0.450), (0.61, 0.64, 0.69)   # the veil's colour, times the world's Background strength
VEIL_FROM = 200.0                                    # the veil begins here (m from the camera): nearer, the corridor stays crisp
KIT_REACH = 200.0                                    # to here the trees are the kit's (flora/trees, far level), beyond it FOREST's own
SWAY = 0.006                                         # radians: the tops move a hand's width
OUTLINE_FROM = (120.0, 220.0)                        # the far woods' top line is broken from here on (m from the road), fully from the second
OUTLINE_DIP, OUTLINE_OVER, OUTLINE_HOLE = 0.24, 0.035, 0.705   # how much lower on poor ground; the share of stems that stand over the crop; holes in the rim (noise level)
GROUP_AT, GROUP_REACH = 0.625, 112.0                 # groups of older trees on restocked ground: where the noise passes this, to this far from the road
GROUP_S_END = 330.0


_TAB = np.random.default_rng(SEED).random((256, 256)).astype(np.float32)


def _smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _vnoise(x, y, seed=0):
    xi, yi = np.floor(x), np.floor(y)
    fx, fy = (x - xi).astype(np.float32), (y - yi).astype(np.float32)
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = (xi.astype(np.int64) + seed * 37) & 255, (yi.astype(np.int64) + seed * 91) & 255
    a1, b1 = (a + 1) & 255, (b + 1) & 255
    return (_TAB[a, b] * (1 - fx) + _TAB[a1, b] * fx) * (1 - fy) + (_TAB[a, b1] * (1 - fx) + _TAB[a1, b1] * fx) * fy


def _fbm(x, y, scale, octaves=2, seed=0):
    v, amp, tot = 0.0, 1.0, 0.0
    for o in range(octaves):
        v = v + amp * _vnoise(x * (2 ** o / scale) + 11.3 * o, y * (2 ** o / scale) - 7.1 * o, seed + 5 * o)
        tot += amp
        amp *= 0.5
    return v / tot


def _bil(G, fx, fy):
    ny, nx = G.shape
    fx, fy = np.clip(fx, 0, nx - 1.001), np.clip(fy, 0, ny - 1.001)
    i, j = fx.astype(np.int64), fy.astype(np.int64)
    u, v = (fx - i).astype(np.float32), (fy - j).astype(np.float32)
    return (G[j, i] * (1 - u) + G[j, i + 1] * u) * (1 - v) + (G[j + 1, i] * (1 - u) + G[j + 1, i + 1] * u) * v


def _blocks(x, y):
    """Plantation blocks: boxy cells of a turned, jittered grid. -> distance to the block's border (m), three random
    numbers of the block, and whether a ride runs along that border."""
    c, s = math.cos(math.radians(BLOCK_TURN)), math.sin(math.radians(BLOCK_TURN))
    xw = x + 30.0 * (_fbm(x, y, 330.0, 2, 21) - 0.5)
    yw = y + 30.0 * (_fbm(x, y, 330.0, 2, 22) - 0.5)
    u, v = (xw * c + yw * s) / BLOCK_M, (-xw * s + yw * c) / BLOCK_M
    iu, iv = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    b1 = np.full(x.shape, 9.0, np.float32)
    b2 = b1.copy()
    c1u, c1v, c2u, c2v = (np.zeros(x.shape, np.int64) for _ in range(4))
    for du in (-1, 0, 1):
        for dv in (-1, 0, 1):
            cu, cv = iu + du, iv + dv
            a, b = cu & 255, cv & 255
            pu = cu + 0.22 + 0.56 * _TAB[a, b]
            pv = cv + 0.22 + 0.56 * _TAB[b, (a + 71) & 255]
            d = np.maximum(np.abs(u - pu), np.abs(v - pv)).astype(np.float32)
            m = d < b1
            m2 = (~m) & (d < b2)
            c2u, c2v = np.where(m, c1u, np.where(m2, cu, c2u)), np.where(m, c1v, np.where(m2, cv, c2v))
            b2 = np.where(m, b1, np.where(m2, d, b2))
            c1u, c1v = np.where(m, cu, c1u), np.where(m, cv, c1v)
            b1 = np.where(m, d, b1)
    edge = (b2 - b1) * 0.5 * BLOCK_M
    a, b = c1u & 255, c1v & 255
    r1, r2, r3 = _TAB[(a + 5) & 255, (b + 9) & 255], _TAB[(b + 40) & 255, (a + 77) & 255], _TAB[(a + 150) & 255, (b + 33) & 255]
    q3 = _TAB[((c2u & 255) + 150) & 255, ((c2v & 255) + 33) & 255]
    return edge, r1, r2, r3, (r3 + q3) > 0.95


class _Land:
    """The one description of FOREST's ground and what covers it: heights, kinds, colours."""

    def __init__(self, C, wet):
        self.C, self.wet = C, wet
        s = np.arange(0.0, C.length - 0.5, 4.0)
        a = C.at(s)
        rp = np.asarray(a.pos, np.float32)[:, :2]
        rt = np.asarray(a.tan, np.float32)[:, :2]
        self.gx0, self.gy0, self.gh = -1800.0, -3200.0, 20.0
        nx, ny = 300, 300
        X, Y = np.meshgrid(self.gx0 + self.gh * np.arange(nx, dtype=np.float32), self.gy0 + self.gh * np.arange(ny, dtype=np.float32))
        px, py = X.ravel(), Y.ravel()
        S, D, R = np.zeros(px.size, np.float32), np.zeros(px.size, np.float32), np.zeros(px.size, np.float32)
        for k in range(0, px.size, 30000):
            d2 = (px[k:k + 30000, None] - rp[None, :, 0]) ** 2 + (py[k:k + 30000, None] - rp[None, :, 1]) ** 2
            i = d2.argmin(1)
            vx, vy = px[k:k + 30000] - rp[i, 0], py[k:k + 30000] - rp[i, 1]
            S[k:k + 30000], R[k:k + 30000] = s[i], np.sqrt(d2[np.arange(i.size), i])
            D[k:k + 30000] = rt[i, 0] * vy - rt[i, 1] * vx
        self.S, self.D, self.R = S.reshape(ny, nx), D.reshape(ny, nx), R.reshape(ny, nx)
        self.rs = np.array([r[0] for r in W.ROOMS], np.float32)
        self.re = np.array([r[1] for r in W.ROOMS], np.float32)
        cut = next(s0 for name, s0, _, _ in W.MARKS if name == "clearcut_right")
        self.cut_end = next(s1 for s0, s1, _, _ in W.ROOMS if s0 <= cut < s1)
        p = np.asarray(C.at(np.array([cut])).pos, float)[0]
        self.fan = (float(p[0]), float(p[1]))
        self.heaths = self._heaths(C)
        vt = math.radians(VALLEY_TURN)
        self.vd, self.vn = (math.cos(vt), math.sin(vt)), (math.sin(vt), -math.cos(vt))
        self.larch = tuple(LARCH_AT) + tuple((*self.vxy(a_, q_), r_) for a_, q_, r_ in LARCH_VQ)
        self.gaps = tuple(GAPS_AT) + tuple((*self.vxy(a_, q_), r_) for a_, q_, r_ in GAPS_VQ)
        self.scar, self.farm = self.vxy(*SCAR_VQ), self.vxy(*FARM_VQ)
        self.pline = (self.vxy(*PYLON_VQ[0]), self.vxy(*PYLON_VQ[1]))
        self.pyl = np.array([[self.pline[0][0] + (self.pline[1][0] - self.pline[0][0]) * k / (PYLONS - 1),
                              self.pline[0][1] + (self.pline[1][1] - self.pline[0][1]) * k / (PYLONS - 1)] for k in range(PYLONS)])

    @staticmethod
    def _heaths(C):
        import channels
        run = channels.load(os.path.join(os.path.dirname(os.path.abspath(base.__file__)), "data"))
        xy = np.array([run.at("car", t)[:2] for t, *_ in HEATHS])
        route = C.at(C.locate(xy)[0])
        heaths = []
        for pos, tangent, (_, forward, side, length, width) in zip(route.pos, route.tan, HEATHS):
            tx, ty = tangent[:2] / np.linalg.norm(tangent[:2])
            side += math.copysign(HALF_ROAD, side)
            heaths.append((pos[0] + forward * tx - side * ty, pos[1] + forward * ty + side * tx,
                           tx, ty, length, width))
        return heaths

    def _restock(self, x, y, kind, edge, n1):
        """Low regrowth behind the banks with a broken rim of older trees.
        Use the same footprint for the ground maps and planting grid."""
        margin = np.full_like(x, np.inf)
        for cx, cy, tx, ty, length, width in self.heaths:
            dx, dy = x - cx, y - cy
            radius = np.hypot((dx * tx + dy * ty) / length, (dy * tx - dx * ty) / width)
            margin = np.minimum(margin, (radius - 1.) * width)
        margin += (n1 - .5) * 26.


        planted = (kind == MOOR) | (kind == GRASS) | ((kind >= RESTOCK) & (kind <= LARCH))
        stand = np.where(margin < -18., RESTOCK, np.where(margin < 0., THICKET, POLE))
        change = planted & (margin < 24.)
        kind = np.where(change, stand, kind)
        edge = np.where(change, np.minimum(edge, np.abs(margin)), edge)
        return kind, edge

    def vxy(self, al, q):
        """a place of the valley (m along its axis, m across towards the ridge) in the world"""
        return (VALLEY_AT[0] + al * self.vd[0] + q * self.vn[0], VALLEY_AT[1] + al * self.vd[1] + q * self.vn[1])

    # -- where a point is along the route ------------------------------------------------------------------------
    def sd(self, x, y):
        fx, fy = (x - self.gx0) / self.gh, (y - self.gy0) / self.gh
        return _bil(self.S, fx, fy), _bil(self.D, fx, fy), _bil(self.R, fx, fy)

    def planting_distance(self, x, y):
        """Check the planting boundary on the actual curves. Interpolating
        the coarse relief grid alone can lose metres in a bend."""
        dist = self.sd(x, y)[2]
        seam = np.abs(dist - NEAR) < self.gh
        xy = np.stack((x[seam], y[seam]), axis=1).astype(float)
        if xy.size:
            s = np.clip(self.C.locate(xy)[0], 0., self.C.length)
            dist[seam] = np.linalg.norm(xy - self.C.at(s).pos[:, :2], axis=1)
        return dist

    def valley(self, x, y):
        dx, dy = x - VALLEY_AT[0], y - VALLEY_AT[1]
        return dx * self.vd[0] + dy * self.vd[1], dx * self.vn[0] + dy * self.vn[1]      # along the axis, across (SE +)

    def _line(self, x, y, a, b):
        """distance to the segment a-b and the place along it 0..1"""
        ax, ay, bx, by = a[0], a[1], b[0], b[1]
        L2 = (bx - ax) ** 2 + (by - ay) ** 2
        t = np.clip(((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L2, 0.0, 1.0)
        return np.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)), t

    # -- heights -----------------------------------------------------------------------------------------------------
    def design(self, x, y, dist):
        """What FOREST adds to the course's ground: hills (up), the valley (down). Metres."""
        up = np.zeros(x.shape, np.float32)
        for k, (name, hx, hy, hh, ra, rb, turn) in enumerate(HILLS):
            c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            u, v = ((x - hx) * c + (y - hy) * s) / ra, (-(x - hx) * s + (y - hy) * c) / rb
            up = up + hh * np.exp(-(u * u + v * v)) * (0.78 + 0.44 * _fbm(x, y, 420.0, 2, 30 + k))
        al, q = self.valley(x, y)
        ends = _smooth(al, -2900.0, -2200.0) * (1 - _smooth(al, 2300.0, 3000.0))
        crest = RIDGE_H * (0.70 + 0.50 * _fbm(al, al * 0.0 + 3.0, 640.0, 2, 40)) * ends
        ridge = crest * np.where(q < RIDGE_Q, _smooth(q, 150.0, RIDGE_Q), 1 - 0.6 * _smooth(q, RIDGE_Q, RIDGE_Q + 1200.0))
        ridge = ridge + (26.0 * (_fbm(x, y, 360.0, 2, 41) - 0.5) - 9.0 * np.abs(_fbm(x, y, 150.0, 2, 42) - 0.5) * 2) * _smooth(q, 170.0, 520.0) * ends
        up = (up + np.maximum(ridge, 0.0)) * RELIEF * _smooth(dist, 110.0, 400.0)
        up = up + 7.0 * (_fbm(x, y, 130.0, 2, 43) - 0.5) * _smooth(dist, 430.0, 700.0)
        cut = VALLEY_DEPTH * (1 - _smooth(np.abs(q), 150.0, VALLEY_HALF)) * ends * _smooth(dist, 425.0, 640.0)
        # the landslip: a dent down the ridge's face;  the quarry: a floor cut into the shoulder
        sx, sy = x - self.scar[0], y - self.scar[1]
        su, sv = sx * self.vn[0] + sy * self.vn[1], sx * self.vd[0] + sy * self.vd[1]
        scar = np.exp(-(sv / (16.0 + 14.0 * _smooth(-su, 0.0, 90.0))) ** 2) * _smooth(su, -110.0, -80.0) * (1 - _smooth(su, 55.0, 80.0))
        qd = np.hypot((x - QUARRY_AT[0]) / 42.0, (y - QUARRY_AT[1]) / 30.0)
        quarry = 1 - _smooth(qd, 0.78, 1.0)
        up = up - 3.5 * scar - quarry * np.clip(up - 21.0, 0.0, 16.0)
        return up, cut, scar, quarry, al, q

    def lift(self, dist):

        return -0.35 + 0.75 * _smooth(dist, NEAR, 62.0) + 0.9 * _smooth(dist, 62.0, 260.0)

    def z(self, x, y, dist=None, up=None, cut=None):
        if dist is None:
            dist = self.sd(x, y)[2]
        if up is None:
            up, cut = self.design(x, y, dist)[:2]
        h = np.asarray(self.C.height(np.stack([x, y], -1).astype(float)), float)
        h = np.where(np.isfinite(h), h, 2.0)
        return (h * (1 - _smooth(dist, 1500.0, 2500.0)) + self.lift(dist) + up - cut).astype(np.float32)

    # -- what covers it ------------------------------------------------------------------------------------------------
    def cover(self, x, y):
        x, y = x.astype(np.float32), y.astype(np.float32)
        s, d, dist = self.sd(x, y)
        up, cut, scar, quarry, al, q = self.design(x, y, dist)
        zd = up - cut
        edge, r1, r2, r3, ride = _blocks(x, y)
        kind = np.select([r1 < .36, r1 < .58, r1 < .71, r1 < .79, r1 < .85, r1 < .90], [TALL, POLE, THICKET, RESTOCK, FELL_OLD, FELL_NEW], GRASS).astype(np.int8)
        n1 = _fbm(x, y, 260.0, 2, 3)
        isride = ride & (edge < 4.5)
        kind = np.where(isride, np.where(n1 > 0.63, RESTOCK, GRASS), kind)       # a ride, overgrown at one end
        tl = TREE_LINE + TREE_LINE_VAR * (_fbm(x, y, 520.0, 2, 5) - 0.5) * 2
        for gx, gy, gr in self.gaps:                                             # the wood goes over the skyline round a felled square
            tl = tl + 400.0 * (1 - _smooth(np.hypot(x - gx, y - gy), gr * 2.0, gr * 3.2))
        kind = np.where(zd > tl, MOOR, kind)
        edge = np.where(kind >= THICKET, np.minimum(edge, np.abs(tl - zd) * 3.0), edge)
        # the valley: a pale flat with the river, fields on the lower far slope
        deep = cut > VALLEY_DEPTH * 0.62
        kind = np.where(deep, GRASS, kind)
        fields = (q > 150.0) & (q < 560.0) & (r1 > 0.45) & (zd < 60.0 * RELIEF)
        kind = np.where(fields, FIELD, kind)
        river = np.abs(q - 70.0 * (_fbm(al, al * 0 + 1.0, 420.0, 2, 8) - 0.5) * 2) < 6.0
        kind = np.where(river & deep, WATER, kind)
        # the rooms along the road
        ri = np.clip(np.searchsorted(self.rs, s, side='right') - 1, 0, len(self.rs) - 1)
        left = d > 0
        reach = np.where(left, REACH_L[ri], REACH_R[ri]) * (0.82 + 0.36 * _fbm(x, y, 110.0, 2, 9))
        inroom = dist < reach
        es = np.minimum(s - self.rs[ri], self.re[ri] - s) + 6.0
        kind = np.where(inroom, np.where(left, ROOM_L[ri], ROOM_R[ri]), kind)
        edge = np.where(inroom, np.minimum(reach - dist, es), edge)
        r2 = np.where(inroom, 0.5 + 0.2 * (r2 - 0.5), r2)
        # the open fan from the clear-cut over the falling ground
        fx, fy = x - self.fan[0], y - self.fan[1]
        ang, rr = np.degrees(np.arctan2(fy, fx)) + 5.0 * (n1 - 0.5), np.hypot(fx, fy)
        infan = (ang > FAN["a0"]) & (ang < FAN["a1"]) & (rr < FAN["r"] * (0.85 + 0.3 * n1)) & ~((s > self.cut_end) & (dist < 150.0)) & (dist > 60.0)
        kind = np.where(infan, np.where(rr < 300.0, FELL_NEW, np.where(n1 > 0.55, RESTOCK, FELL_OLD)), kind)
        # single things
        for lx, ly, lr in self.larch:
            m = np.hypot(x - lx, y - ly) < lr * (0.7 + 0.6 * _fbm(x, y, 70.0, 2, 12))
            kind = np.where(m & (dist > NEAR + 6), LARCH, kind)
            edge = np.where(m, np.minimum(edge, lr - np.hypot(x - lx, y - ly) + 10.0), edge)
        for tx, ty, tr in THROWN_AT:
            m = np.hypot(x - tx, y - ty) < tr * (0.75 + 0.5 * _fbm(x, y, 40.0, 2, 13))
            kind = np.where(m, THROWN, kind)
        for gx, gy, gr in self.gaps:
            m = np.maximum(np.abs((x - gx) * 0.9 + (y - gy) * 0.44), np.abs(-(x - gx) * 0.44 + (y - gy) * 0.9)) < gr
            kind = np.where(m, FELL_OLD, kind)
        wn = 0.70 + 0.60 * _fbm(x, y, 48.0, 2, 19)                               # a ragged rim: the noise moves it by a third
        for wx, wy, wr, wk in WOODS_AT:
            wd = wr * wn - np.hypot(x - wx, y - wy)
            m = (wd > 0.0) & ~inroom & ~infan & (kind != THROWN) & (kind != ROAD) & (kind != WATER) & (kind != ROCK)
            kind = np.where(m, wk, kind).astype(np.int8)
            edge = np.where(m, np.minimum(edge, wd + 1.0), edge)
        kind, edge = self._restock(x, y, kind, edge, n1)
        dl, tline = self._line(x, y, self.pline[0], self.pline[1])                   # the wayleave under the line: a firebreak
        kind = np.where((dl < 17.0) & (kind >= THICKET), np.where((tline > 0.7) & (n1 > 0.5), RESTOCK, GRASS), kind)
        f1 = (np.abs(al + 300.0) < 9.0) & (q > 180.0) & (q < RIDGE_Q + 150.0)                 # a ride straight up the hill
        kind = np.where(f1 & (kind >= THICKET), np.where((q > 560.0) & (n1 > 0.45), THICKET, GRASS), kind)
        fd = np.hypot(x - self.farm[0], y - self.farm[1])
        kind = np.where(fd < 150.0 * (0.8 + 0.4 * n1), np.where((fd > 45.0) & (fd < 62.0) & (x < self.farm[0]), POLE, FIELD), kind)
        # two far forest roads: lines that climb gently across a slope
        road = (np.abs(zd - (70.0 + 0.03 * al)) < 1.3) & (q > 250.0) & (q < RIDGE_Q)
        road |= (np.abs(zd - (30.0 + 0.03 * (x - 500.0))) < 0.9) & (y > 250.0) & (x > 380.0) & (x < 1700.0) & (zd > 12.0)
        kind = np.where(road, ROAD, kind)
        kind = np.where(scar > 0.35, ROCK, kind)
        kind = np.where(quarry > 0.05, ROCK, kind)
        hgt = KIND_H[kind] * (0.84 + 0.32 * r2)
        return dict(kind=kind, edge=edge.astype(np.float32), hgt=hgt.astype(np.float32), r2=r2, r3=r3, s=s, d=d, dist=dist, zd=zd,
                    up=up, cut=cut, n1=n1, q=q, al=al, scar=scar, quarry=quarry)

    def colour(self, x, y, cv, fine):
        """linear RGB of the ground (and of the canopy where it is seen from far off)"""
        wet = self.wet
        k = cv["kind"]
        soil = 0.80 if wet else 1.0
        cols = np.array([
            (0.112, 0.112, 0.050),      # GRASS: rank grass of rides and flats, going tawny (October)
            (0.056, 0.052, 0.031),      # MOOR: heather and dead bracken
            (0.098, 0.084, 0.060),      # FELL_NEW: churned soil, bark, needles
            (0.098, 0.104, 0.064),      # FELL_OLD: grass coming through grey brash
            (0.100, 0.100, 0.046),      # RESTOCK: moor grass and rushes between the young trees
            (0.036, 0.076, 0.022),      # THICKET
            (0.028, 0.055, 0.018),      # POLE
            (0.021, 0.044, 0.015),      # TALL
            (0.118, 0.098, 0.034),      # LARCH: needles turning, a dull russet among the green
            (0.060, 0.055, 0.035),      # THROWN
            (0.190, 0.165, 0.135),      # ROCK
            (0.300, 0.275, 0.230),      # ROAD
            (0.300, 0.330, 0.360),      # WATER
            (0.078, 0.108, 0.045),      # FIELD
        ], np.float32)
        rgb = cols[k]
        wood = (k >= THICKET) & (k <= LARCH)
        m = np.where(wood, 1.0, soil).astype(np.float32)
        # every block its own shade; far-off woods show their crowns, near ones their dark floor
        m = m * (0.80 + 0.40 * cv["r3"])
        farness = _smooth(cv["dist"], 380.0, 900.0)
        m = m * np.where(wood & (k != LARCH), 0.42 + 0.58 * farness, 1.0)
        n2 = _fbm(x, y, 46.0, 2, 14)
        n3 = _fbm(x, y, 9.0 if fine else 28.0, 2, 15)
        m = m * (0.72 + 0.36 * n2 + 0.24 * n3)
        rgb = rgb * m[..., None]
        # brash rows on felled ground: belts 3.5 m wide every 16 m, red-brown when fresh, grey when old
        th = 1.1 + 2.0 * cv["r2"]
        w = (x * np.cos(th) + y * np.sin(th) + 7.0 * (n2 - 0.5)) / 16.0
        row = (w - np.floor(w)) < (0.22 + 0.10 * (n3 - 0.5))
        fn, fo = (k == FELL_NEW) & row, (k == FELL_OLD) & row
        rgb = np.where(fn[..., None], np.array((0.150, 0.092, 0.060), np.float32) * (soil * (0.75 + 0.5 * n3))[..., None], rgb)
        rgb = np.where(fo[..., None], np.array((0.150, 0.138, 0.128), np.float32) * (0.75 + 0.5 * n3)[..., None], rgb)
        # moss and rushes in flushes on felled and open ground
        fl = (n2 > 0.60) & ((k == FELL_NEW) | (k == FELL_OLD) | (k == MOOR) | (k == RESTOCK)) & ~row
        rgb = np.where(fl[..., None], rgb * np.array((0.80, 1.25, 0.70), np.float32), rgb)
        pale = (n3 > 0.66) & ((k == MOOR) | (k == GRASS))
        rgb = np.where(pale[..., None], rgb * np.array((1.5, 1.42, 1.15), np.float32), rgb)
        # what open ground carries in autumn rain (ref img nature_rain_veil..., nature_far_view_mist_bands...): beds of
        # dead bracken gone red-brown, moor grass bleached to straw in drifts, dark heather hummocks, rush flushes
        # that stay green.  No two patches of one colour, none with a straight border.
        opn = ((k == GRASS) | (k == MOOR) | (k == RESTOCK) | (k == FELL_OLD)) & ~row
        n4 = _fbm(x + 40.0 * n2, y - 40.0 * n2, 23.0, 2, 16)
        n5 = _fbm(x, y, 71.0, 2, 17)
        n6 = _fbm(x, y, 5.0 if fine else 13.0, 2, 18)
        brk = opn & (n4 + 0.25 * (n6 - 0.5) > 0.60) & (n5 > 0.38)
        rgb = np.where(brk[..., None], np.array((0.128, 0.064, 0.030), np.float32) * (soil * (0.62 + 0.75 * n6))[..., None], rgb)
        straw = opn & ~brk & (n5 + 0.3 * (n6 - 0.5) > 0.60) & (k != MOOR)
        rgb = np.where(straw[..., None], np.array((0.190, 0.150, 0.068), np.float32) * (0.70 + 0.55 * n3)[..., None], rgb)
        hth = opn & ~brk & ~straw & (n4 + 0.2 * (n6 - 0.5) < 0.37)
        rgb = np.where(hth[..., None], np.array((0.050, 0.040, 0.034), np.float32) * (0.75 + 0.6 * n6)[..., None], rgb)
        return np.clip(rgb, 0.0, 1.0)


# ================================================================================================================
# Blender side
# ================================================================================================================
def _coll(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    par = parent or bpy.context.scene.collection
    if c.name not in par.children:
        par.children.link(c)
    return c


def _mesh_np(name, V, F, coll, mat=None, quads=True, smooth=True):
    """a mesh from arrays: V (n, 3), F (m, 3 or 4)"""
    me = bpy.data.meshes.new(name)
    V, F = np.asarray(V, np.float32), np.asarray(F, np.int32)
    k = F.shape[1] if len(F) else 3
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.ravel())
    if len(F):
        me.loops.add(F.size)
        me.loops.foreach_set("vertex_index", F.ravel())
        me.polygons.add(len(F))
        me.polygons.foreach_set("loop_start", np.arange(0, F.size, k, dtype=np.int32))
        me.polygons.foreach_set("loop_total", np.full(len(F), k, np.int32))
        me.polygons.foreach_set("use_smooth", np.full(len(F), smooth, bool))
    me.update(calc_edges=True)
    me.validate()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    return ob


def _image(name, rgb):
    """a packed 8-bit sRGB picture from linear RGB (h, w, 3), rows from the bottom"""
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False)
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(np.maximum(rgb, 1e-6), 1 / 2.4) - 0.055)
    px = np.round(px * 255.0) / 255.0
    img.colorspace_settings.name = 'sRGB'          # before the pixels: setting it afterwards makes the picture anew, black
    img.pixels.foreach_set(px.ravel())
    img.update()
    img.pack()
    if not img.packed_file or max(img.pixels[0:3]) <= 0.0 and float(rgb[0, 0].max()) > 0.004:
        raise RuntimeError("FOREST: the map %s did not keep its pixels" % name)
    return img


def _m(N, L, op, a, b=None, c=None):
    """a Math node (or, for 'SMOOTHSTEP', a Map Range from [b, c] to 0..1); numbers or sockets"""
    if op == 'SMOOTHSTEP':
        n = N.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        vals = ((0, a), (1, b), (2, c))
    else:
        n = N.new('ShaderNodeMath')
        n.operation = op
        vals = ((0, a), (1, b), (2, c))
    for i, v in vals:
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            L.new(v, n.inputs[i])
    return n.outputs[0]


# ---- the air: one group at the end of every material -------------------------------------------------------------
def _veil_group(wet):
    """Group FOREST_veil: Shader in -> Shader out. Mixes towards a sky-lit pale grey with distance from the
    camera, with level mist bands and with the cloud base. No volume."""
    name = ID + "_veil"
    g = bpy.data.node_groups.get(name)
    if g is not None:
        return g
    g = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    g.interface.new_socket('Shader', in_out='INPUT', socket_type='NodeSocketShader')
    g.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
    N, L = g.nodes, g.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    cam, geo = N.new('ShaderNodeCameraData'), N.new('ShaderNodeNewGeometry')
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(geo.outputs['Position'], sep.inputs[0])

    math_ = lambda op, a, b=None, c=None: _m(N, L, op, a, b, c)

    sigma = VEIL_SIGMA if wet else VEIL_SIGMA_DRY
    dist = math_('MAXIMUM', math_('SUBTRACT', cam.outputs['View Distance'], VEIL_FROM), 0.0)
    fd = math_('SUBTRACT', 1.0, math_('POWER', 2.71828, math_('MULTIPLY', dist, -sigma)))
    z = sep.outputs['Z']
    if wet:
        # level mist bands lying on the plantation, only far off, torn by a slow noise
        tex = N.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value = 0.0021
        tex.inputs['Detail'].default_value = 3.0


        drift = N.new('ShaderNodeVectorMath')
        drift.name, drift.operation = "band_drift", 'ADD'
        L.new(geo.outputs['Position'], drift.inputs[0])
        L.new(drift.outputs[0], tex.inputs['Vector'])
        try:
            for fr, k in ((1, -0.5), (W.FRAMES, 0.5)):
                drift.inputs[1].default_value = (BAND_DRIFT[0] * k, BAND_DRIFT[1] * k, BAND_DRIFT[2] * k)
                drift.inputs[1].keyframe_insert("default_value", frame=fr)
            import craft
            for fc in craft.curves(g):
                fc.extrapolation = 'LINEAR'
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
        except Exception as e:
            print("FOREST: the mist bands stand still (%s)" % e)
        nz = tex.outputs['Fac']
        zz = math_('ADD', z, math_('MULTIPLY', nz, 34.0 * RELIEF))
        far = math_('SMOOTHSTEP', dist, 520.0, 1500.0)
        b1 = math_('SUBTRACT', 1.0, math_('SMOOTHSTEP', math_('ABSOLUTE', math_('SUBTRACT', zz, MIST_Z[0])), 3.0, 34.0 * RELIEF))
        b2 = math_('SUBTRACT', 1.0, math_('SMOOTHSTEP', math_('ABSOLUTE', math_('SUBTRACT', zz, MIST_Z[1])), 3.0, 30.0 * RELIEF))
        band = math_('MULTIPLY', math_('MAXIMUM', math_('MULTIPLY', b1, MIST_AMOUNT[0]), math_('MULTIPLY', b2, MIST_AMOUNT[1])), far)
        base_ = math_('SMOOTHSTEP', zz, CLOUD_BASE[0], CLOUD_BASE[1])                      # the cloud base cuts the hills off
        f = math_('MAXIMUM', math_('MAXIMUM', fd, band), base_)
        f = math_('SUBTRACT', 1.0, math_('MULTIPLY', math_('SUBTRACT', 1.0, f), math_('SUBTRACT', 1.0, math_('MULTIPLY', band, 0.5))))
    else:
        f = fd
    f = math_('MINIMUM', f, 0.985)
    # The air is an emission, not a sky-lit surface: lit by the sky it would stand in the shadow of every bough above
    # it, and a wood would stay black on a hill gone pale. Its strength follows the world's Background strength (a
    # driver of type SUM on the scene: no Python). In rain the light near the horizon is neutral.
    air = N.new('ShaderNodeEmission')
    air.name = "air"
    air.inputs['Color'].default_value = (*(AIR_RGB if wet else AIR_RGB_DRY), 1.0)
    air.inputs['Strength'].default_value = 1.4 if wet else 2.2
    try:
        fc = g.driver_add('nodes["air"].inputs[1].default_value')
        fc.driver.type = 'SUM'
        v = fc.driver.variables.new()
        v.type = 'SINGLE_PROP'
        v.targets[0].id_type = 'SCENE'
        v.targets[0].id = bpy.context.scene
        v.targets[0].data_path = 'world.node_tree.nodes["Background"].inputs[1].default_value'
    except Exception as e:
        print("FOREST: the veil keeps a fixed strength (%s)" % e)
    mix = N.new('ShaderNodeMixShader')
    L.new(f, mix.inputs[0])
    L.new(gi.outputs[0], mix.inputs[1])
    L.new(air.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], go.inputs[0])
    return g


def _veiled(mat, wet):
    """put the veil between the material's surface shader and its output"""
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    src = out.inputs['Surface'].links[0].from_socket
    v = nt.nodes.new('ShaderNodeGroup')
    v.node_tree = _veil_group(wet)
    nt.links.new(src, v.inputs[0])
    nt.links.new(v.outputs[0], out.inputs['Surface'])
    try:
        mat.cycles.emission_sampling = 'NONE'      # the veil lights nothing: no tree becomes a lamp to be sampled
    except Exception:
        pass
    return mat


def _mat_land(wet, img_near, img_far):
    m = bpy.data.materials.new(ID + "_land")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N.get("Principled BSDF")
    geo = N.new('ShaderNodeNewGeometry')
    texs = []
    for img, box in ((img_near, MAP_NEAR), (img_far, MAP_FAR)):
        mp = N.new('ShaderNodeMapping')
        mp.vector_type = 'POINT'
        sx, sy = 1.0 / (box[2] - box[0]), 1.0 / (box[3] - box[1])
        mp.inputs['Scale'].default_value = (sx, sy, 1.0)
        mp.inputs['Location'].default_value = (-box[0] * sx, -box[1] * sy, 0.0)
        L.new(geo.outputs['Position'], mp.inputs['Vector'])
        t = N.new('ShaderNodeTexImage')
        t.image, t.extension, t.interpolation = img, 'EXTEND', 'Cubic'
        L.new(mp.outputs[0], t.inputs['Vector'])
        texs.append((t, mp))
    # inside the near map's box (with a soft border) the near map
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(texs[0][1].outputs[0], sep.inputs[0])

    math_ = lambda op, a, b=None, c=None: _m(N, L, op, a, b, c)

    du = math_('ABSOLUTE', math_('SUBTRACT', sep.outputs[0], 0.5))
    dv = math_('ABSOLUTE', math_('SUBTRACT', sep.outputs[1], 0.5))
    inside = math_('SUBTRACT', 1.0, math_('SMOOTHSTEP', math_('MAXIMUM', du, dv), 0.46, 0.497))
    mix = N.new('ShaderNodeMixRGB')
    L.new(inside, mix.inputs[0])
    L.new(texs[1][0].outputs['Color'], mix.inputs[1])
    L.new(texs[0][0].outputs['Color'], mix.inputs[2])
    # what a texel of a metre cannot hold: tussocks and twigs, two sizes of noise, in colour and in relief
    nz = N.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 0.9
    nz.inputs['Detail'].default_value = 5.0
    nz.inputs['Roughness'].default_value = 0.7
    L.new(geo.outputs['Position'], nz.inputs['Vector'])
    nz2 = N.new('ShaderNodeTexNoise')
    nz2.inputs['Scale'].default_value = 0.13
    nz2.inputs['Detail'].default_value = 3.0
    L.new(geo.outputs['Position'], nz2.inputs['Vector'])
    var = math_('ADD', 0.50, math_('ADD', math_('MULTIPLY', nz.outputs['Fac'], 0.62), math_('MULTIPLY', nz2.outputs['Fac'], 0.42)))
    mul = N.new('ShaderNodeMixRGB')
    mul.blend_type = 'MULTIPLY'
    mul.inputs[0].default_value = 1.0
    L.new(mix.outputs[0], mul.inputs[1])
    L.new(var, mul.inputs[2])
    L.new(mul.outputs[0], b.inputs['Base Color'])
    bump = N.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.55
    bump.inputs['Distance'].default_value = 0.6
    L.new(nz.outputs['Fac'], bump.inputs['Height'])
    L.new(bump.outputs[0], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.85 if wet else 0.95
    if 'Specular IOR Level' in b.inputs:
        b.inputs['Specular IOR Level'].default_value = 0.06 if wet else 0.03     # rough ground seen at a grazing angle is no mirror
    return _veiled(m, wet)


def _mat_plain(name, rgb, rough, wet, attr=None):
    """a matt material, optionally coloured by a mesh colour attribute and varied from instance to instance"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N.get("Principled BSDF")
    b.inputs['Base Color'].default_value = (*rgb, 1.0)
    b.inputs['Roughness'].default_value = rough
    if 'Specular IOR Level' in b.inputs:
        b.inputs['Specular IOR Level'].default_value = 0.12
    if attr:
        a = N.new('ShaderNodeAttribute')
        a.attribute_name = attr
        ti = N.new('ShaderNodeAttribute')
        ti.attribute_type, ti.attribute_name = 'INSTANCER', 'tint'
        oi = N.new('ShaderNodeObjectInfo')
        ad = N.new('ShaderNodeMath')
        ad.operation = 'MULTIPLY_ADD'                                    # 0.78 + 0.5 * tint
        L.new(ti.outputs['Fac'], ad.inputs[0])
        ad.inputs[1].default_value, ad.inputs[2].default_value = 0.5, 0.78
        a2 = N.new('ShaderNodeMath')
        a2.operation = 'MULTIPLY_ADD'                                    # + 0.3 * random of the instance
        L.new(oi.outputs['Random'], a2.inputs[0])
        a2.inputs[1].default_value = 0.3
        L.new(ad.outputs[0], a2.inputs[2])
        mul = N.new('ShaderNodeMixRGB')
        mul.blend_type = 'MULTIPLY'
        mul.inputs[0].default_value = 1.0
        L.new(a.outputs['Color'], mul.inputs[1])
        L.new(a2.outputs[0], mul.inputs[2])
        L.new(mul.outputs[0], b.inputs['Base Color'])
    return _veiled(m, wet)


# ---- the ground -----------------------------------------------------------------------------------------------------
def _grid(land, name, coll, mat, box, step, keep, sink=0.0):
    """a regular grid over box = (x0, y0, x1, y1), kept where keep(cover, x, y) says; canopy lifted far off"""
    x0, y0, x1, y1 = box
    nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
    X, Y = np.meshgrid(x0 + step * np.arange(nx, dtype=np.float32), y0 + step * np.arange(ny, dtype=np.float32))
    cv = land.cover(X.ravel(), Y.ravel())
    z = land.z(X.ravel(), Y.ravel(), cv["dist"], cv["up"], cv["cut"])
    wood = (cv["kind"] >= THICKET) & (cv["kind"] <= LARCH)
    z = z + np.where(wood, 0.8 * cv["hgt"] * _smooth(cv["dist"], 900.0, 1150.0) * _smooth(cv["edge"], 0.0, 22.0), 0.0) - sink
    kv = keep(cv, X.ravel(), Y.ravel()).reshape(ny, nx)
    kc = kv[:-1, :-1] | kv[1:, :-1] | kv[:-1, 1:] | kv[1:, 1:]
    j, i = np.nonzero(kc)
    a = j * nx + i
    F = np.stack([a, a + 1, a + nx + 1, a + nx], 1)
    used = np.zeros(nx * ny, bool)
    used[F.ravel()] = True
    remap = np.cumsum(used) - 1
    V = np.stack([X.ravel(), Y.ravel(), z], 1)[used]
    return _mesh_np(name, V, remap[F], coll, mat)


def _ground(land, coll, mat):
    C = land.C
    near = lambda cv, x, y: (cv["dist"] >= NEAR - GRID_NEAR - 2.0) & (cv["dist"] < 430.0) & (x > X_BEHIND)

    def mid(cv, x, y):
        al, q = cv["al"], cv["q"]
        m = (cv["dist"] >= 400.0) & (cv["dist"] < 1150.0)
        m |= (q > 60.0) & (q < 1400.0) & (al > -1900.0) & (al < 2100.0)
        for name, hx, hy, hh, ra, rb, turn in HILLS[:4]:
            m |= np.hypot((x - hx) / (ra * 1.25), (y - hy) / (ra * 1.25)) < 1.0
        return m & (cv["dist"] >= 400.0) & (x > X_BEHIND)

    far = lambda cv, x, y: (cv["dist"] >= 1000.0) & (x > X_BEHIND)
    obs = [_grid(land, ID + "_land_near", coll, mat, W.place_box(X_BEHIND, -700.0, 1720.0, 620.0), GRID_NEAR, near),
           _grid(land, ID + "_land_mid", coll, mat, W.place_box(X_BEHIND, -2900.0, 3900.0, 2300.0), GRID_MID, mid, sink=0.7),
           _grid(land, ID + "_land_far", coll, mat, (X_BEHIND, -3150.0, 4150.0, 2750.0), GRID_FAR, far, sink=2.5)]
    return obs


def _maps(land):
    out = []
    for name, (x0, y0, x1, y1, w, h), fine in ((ID + "_map_near", MAP_NEAR, True), (ID + "_map_far", MAP_FAR, False)):
        X, Y = np.meshgrid(x0 + (np.arange(w, dtype=np.float32) + 0.5) * (x1 - x0) / w, y0 + (np.arange(h, dtype=np.float32) + 0.5) * (y1 - y0) / h)
        rgb = np.zeros((h, w, 3), np.float32)
        for j in range(0, h, 280):                                         # in bands: the memory stays small
            cv = land.cover(X[j:j + 280].ravel(), Y[j:j + 280].ravel())
            rgb[j:j + 280] = land.colour(X[j:j + 280].ravel(), Y[j:j + 280].ravel(), cv, fine).reshape(-1, w, 3)
        out.append(_image(name, rgb))
    return out


# ---- the conifers ------------------------------------------------------------------------------------------------
def _conifer(rng, form):
    """One far conifer of height 1 (real geometry, no cut-outs): a trunk and whorls of drooping boughs as folded
    skirts. -> V, F (triangles), colours per vertex."""
    P = dict(crowded=dict(cb=.34, ratio=.115, tiers=15, col=(.032, .077, .023)),
             edge=dict(cb=.05, ratio=.160, tiers=22, col=(.036, .083, .023)),
             young=dict(cb=.03, ratio=.230, tiers=11, col=(.051, .099, .029)),
             larch=dict(cb=.22, ratio=.150, tiers=13, col=(.150, .112, .036)),
             exposed=dict(cb=.55, ratio=.100, tiers=9, col=(.028, .063, .021)),
             dead=dict(cb=.30, ratio=.05, tiers=0, col=(.115, .108, .10)),
             thrown=dict(cb=.50, ratio=.07, tiers=4, col=(.10, .068, .036)))[form]
    V, F, K = [], [], []
    bark = (.085, .070, .055) if form not in ("dead", "thrown") else (.125, .115, .105)
    top = 0.80 + 0.1 * rng.random() if form == "dead" else 0.985
    r0 = 0.011 + 0.004 * rng.random()
    lean = (rng.random(2) - 0.5) * 0.05
    n = 5
    for zz, rr in ((-0.03, r0 * 1.5), (0.04, r0), (top, r0 * (0.5 if form == "dead" else 0.12))):
        for k in range(n):
            a = 2 * math.pi * k / n
            V.append((rr * math.cos(a) + lean[0] * zz * zz, rr * math.sin(a) + lean[1] * zz * zz, zz))
            K.append(bark)
    for r in range(2):
        for k in range(n):
            a, b = r * n + k, r * n + (k + 1) % n
            F += [(a, b, b + n), (a, b + n, a + n)]
    if form == "thrown":                                                    # the root plate: a disc of turf on edge
        b0 = len(V)
        V.append((0, 0, -0.03))
        K.append((.05, .04, .03))
        for k in range(7):
            a = 2 * math.pi * k / 7
            rr = 0.06 + 0.035 * rng.random()
            V.append((rr * math.cos(a), rr * math.sin(a), -0.03 - 0.01 * rng.random()))
            K.append((.06, .07, .035))
        F += [(b0, b0 + 1 + k, b0 + 1 + (k + 1) % 7) for k in range(7)]
    cb, ratio, tiers, col = P["cb"], P["ratio"], P["tiers"], np.array(P["col"])
    stubs = 14 if form in ("crowded", "exposed", "dead") else (5 if form == "thrown" else 0)
    for k in range(stubs):                                                  # dead whorls and stubs under the crown
        zz = (0.12 + (cb - 0.14) * rng.random()) if form != "dead" else 0.15 + 0.6 * rng.random()
        a = rng.random() * 6.283
        ln = (0.03 + 0.05 * rng.random()) * (1.3 if form == "dead" else 1.0)
        b0 = len(V)
        V += [(0, 0, zz + .012), (0, 0, zz - .012), (ln * math.cos(a), ln * math.sin(a), zz - 0.02 * rng.random())]
        K += [(.09, .08, .07)] * 3
        F.append((b0, b0 + 1, b0 + 2))
    if tiers:                                                               # a dark core: no daylight through the crown
        b0 = len(V)
        for k in range(6):
            a = 1.047 * k
            V.append((ratio * 0.42 * math.cos(a), ratio * 0.42 * math.sin(a), cb + 0.02))
            K.append(tuple(col * 0.22))
        V.append((lean[0], lean[1], 0.97))
        K.append(tuple(col * 0.4))
        F += [(b0 + k, b0 + (k + 1) % 6, b0 + 6) for k in range(6)]
    droop = 0.12 if form == "larch" else 0.5
    for i in range(tiers):                                                  # whorls of boughs: each a drooping blade
        t = i / max(tiers - 1, 1)
        R = ratio * (1 - t) ** 0.8 * (0.85 + 0.3 * rng.random()) + 0.010
        zc = cb + (1 - cb) * t * 0.97
        m = int(rng.integers(5, 9))
        ph = rng.random() * 6.283
        for k in range(m):
            a = ph + 6.283 * k / m + (rng.random() - 0.5) * 0.5
            ln = R * (0.65 + 0.6 * rng.random())
            dr = droop * ln * (0.5 + rng.random())
            wd = ln * (0.20 + 0.16 * rng.random())
            ca, sa = math.cos(a), math.sin(a)
            ox, oy = lean[0] * zc * zc, lean[1] * zc * zc
            b0 = len(V)
            V += [(ox + 0.08 * ln * ca, oy + 0.08 * ln * sa, zc + 0.012),
                  (ox + 0.55 * ln * ca - wd * sa, oy + 0.55 * ln * sa + wd * ca, zc - 0.40 * dr - 0.3 * wd * rng.random()),
                  (ox + ln * ca, oy + ln * sa, zc - dr),
                  (ox + 0.55 * ln * ca + wd * sa, oy + 0.55 * ln * sa - wd * ca, zc - 0.40 * dr - 0.3 * wd * rng.random())]
            cc = col * (0.75 + 0.6 * rng.random())
            K += [tuple(col * 0.30), tuple(cc * 0.60), tuple(cc * 0.80), tuple(cc * 0.50)]
            F += [(b0, b0 + 1, b0 + 2), (b0, b0 + 2, b0 + 3)]
    return np.array(V, np.float32), np.array(F, np.int32), np.array(K, np.float32)


SOURCES = ("crowded",) * 4 + ("edge",) * 3 + ("young",) * 3 + ("larch",) * 2 + ("dead",) * 2 + ("exposed", "thrown")
SRC = {f: [i for i, g in enumerate(SOURCES) if g == f] for f in set(SOURCES)}


def _sources(mat):
    """the collection FOREST_src (not linked to the scene): the conifers the field instances"""
    src = bpy.data.collections.new(ID + "_src")
    rng = np.random.default_rng(SEED + 1)
    for i, form in enumerate(SOURCES):
        V, F, K = _conifer(rng, form)
        ob = _mesh_np("%s_src_%02d_%s" % (ID, i, form), V, F, src, mat, smooth=False)
        a = ob.data.color_attributes.new("col", 'FLOAT_COLOR', 'POINT')
        a.data.foreach_set("color", np.concatenate([K, np.ones((len(K), 1), np.float32)], 1).ravel())
    return src


def _instancer(name, coll, P, idx, scl, rot, tint, src, sway=0.0):
    """One object: points with idx / scl / rot / tint, a source of FOREST_src on each. Sway from Scene Time."""
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(P))
    me.vertices.foreach_set("co", np.asarray(P, np.float32).ravel())
    for nm, typ, key, arr in (("idx", 'INT', "value", np.asarray(idx, np.int32)), ("tint", 'FLOAT', "value", np.asarray(tint, np.float32)),
                              ("scl", 'FLOAT_VECTOR', "vector", np.asarray(scl, np.float32).ravel()),
                              ("rot", 'FLOAT_VECTOR', "vector", np.asarray(rot, np.float32).ravel())):
        me.attributes.new(nm, typ, 'POINT').data.foreach_set(key, arr)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    inst, info = N.new('GeometryNodeInstanceOnPoints'), N.new('GeometryNodeCollectionInfo')
    info.inputs['Collection'].default_value = src
    info.inputs['Separate Children'].default_value = True
    info.inputs['Reset Children'].default_value = True
    inst.inputs['Pick Instance'].default_value = True

    def attr(nm, typ):
        n = N.new('GeometryNodeInputNamedAttribute')
        n.data_type = typ
        n.inputs['Name'].default_value = nm
        return n.outputs['Attribute']

    L.new(gi.outputs[0], inst.inputs['Points'])
    L.new(info.outputs[0], inst.inputs['Instance'])
    L.new(attr("idx", 'INT'), inst.inputs['Instance Index'])
    L.new(attr("scl", 'FLOAT_VECTOR'), inst.inputs['Scale'])
    rot_ = attr("rot", 'FLOAT_VECTOR')
    if sway:
        # two slow swings that do not share a period, the phase travelling downwind over the land
        tm, pos = N.new('GeometryNodeInputSceneTime'), N.new('GeometryNodeInputPosition')
        sp = N.new('ShaderNodeSeparateXYZ')
        L.new(pos.outputs[0], sp.inputs[0])

        math_ = lambda op, a, b=None, c=None: _m(N, L, op, a, b, c)

        ph = math_('ADD', math_('MULTIPLY', sp.outputs[0], 0.045), math_('MULTIPLY', sp.outputs[1], 0.071))
        t = tm.outputs['Seconds']
        s1 = math_('SINE', math_('ADD', math_('MULTIPLY', t, 2.05), ph))
        s2 = math_('SINE', math_('ADD', math_('MULTIPLY', t, 3.31), math_('MULTIPLY', ph, 1.7)))
        s3 = math_('SINE', math_('ADD', math_('MULTIPLY', t, 0.47), math_('MULTIPLY', ph, 0.13)))
        gust = math_('ADD', 0.55, math_('MULTIPLY', s3, 0.45))
        ax = math_('MULTIPLY', math_('MULTIPLY', math_('ADD', s1, math_('MULTIPLY', s2, 0.55)), gust), sway)
        ay = math_('MULTIPLY', math_('MULTIPLY', math_('ADD', s2, math_('MULTIPLY', s1, 0.35)), gust), sway * 0.7)
        cx = N.new('ShaderNodeCombineXYZ')
        L.new(ax, cx.inputs[0])
        L.new(ay, cx.inputs[1])
        add = N.new('ShaderNodeVectorMath')
        L.new(rot_, add.inputs[0])
        L.new(cx.outputs[0], add.inputs[1])
        rot_ = add.outputs[0]
    e2r = N.new('FunctionNodeEulerToRotation')
    L.new(rot_, e2r.inputs[0])
    L.new(e2r.outputs[0], inst.inputs['Rotation'])
    L.new(inst.outputs[0], go.inputs[0])
    ob.modifiers.new('instances', 'NODES').node_group = ng
    return ob


KIT_SPECS = (   # form, kind of flora/trees, arguments: the trees a camera on the road can tell apart (to KIT_REACH)
    ("crowded", "spruce", dict(seed=11, crowding=.62)), ("crowded", "spruce", dict(seed=12, crowding=.52)),
    ("crowded", "spruce", dict(seed=13, crowding=.48)), ("crowded", "spruce", dict(seed=14, crowding=.67)),
    ("edge", "spruce", dict(seed=21, crowding=.30, light_from=0)), ("edge", "spruce", dict(seed=22, crowding=.42, light_from=0)),
    ("edge", "spruce", dict(seed=23, crowding=.36, light_from=0)),
    ("young", "spruce", dict(seed=31, height=7.0, crowding=.5)), ("young", "spruce", dict(seed=32, height=5.5, crowding=.3)),
    ("young", "spruce_sapling", dict(seed=33)),
    ("larch", "larch", dict(seed=41, crowding=.52, season=.06)), ("larch", "larch", dict(seed=42, crowding=.58, season=.11)),
    ("dead", "spruce_dead", dict(seed=51)), ("dead", "spruce", dict(seed=52, crowding=.9, health=.15)),
    ("exposed", "spruce", dict(seed=61, crowding=1.0, health=.7)), ("thrown", "spruce_dead", dict(seed=62)),
)


def _far_bark(mat, wet, f=None):

    m = mat.copy()
    m.name = "%s_bark_%d" % (ID, len([x for x in bpy.data.materials if x.name.startswith(ID + "_bark_")]))
    nt = m.node_tree
    b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if b is None:
        return m
    f = f or (0.30 if wet else 0.46)
    mul = nt.nodes.new('ShaderNodeMixRGB')
    mul.blend_type = 'MULTIPLY'
    mul.inputs[0].default_value = 1.0
    mul.inputs[2].default_value = (f, f * 1.03, f * 0.93, 1.0)
    if b.inputs['Base Color'].links:
        nt.links.new(b.inputs['Base Color'].links[0].from_socket, mul.inputs[1])
    else:
        mul.inputs[1].default_value = b.inputs['Base Color'].default_value[:]
    nt.links.new(mul.outputs[0], b.inputs['Base Color'])
    return m


def _kit_sources(wet):
    """The kit's trees at their far level, for the band a camera can tell single trees in. -> collection, {form: [index]},
    heights by index. The sources stay the kit's (FLORA_*); only this collection is FOREST's."""
    from flora import trees
    made = []
    before = set(o.name for o in bpy.data.objects)
    for form, kind, kw in KIT_SPECS:
        t = trees.make(kind, wet=1.0 if wet else 0.0, **kw)
        made.append((form, t['lods'][2], float(t['size_m'][2])))
        for lod in t['lods'][:2]:                                           # the near and middle levels are never used out here:
            if lod.name not in before:                                      # if this call made them, they go (a million polygons)
                me = lod.data
                bpy.data.objects.remove(lod, do_unlink=True)
                if me.users == 0:
                    bpy.data.meshes.remove(me)
    src = bpy.data.collections.new(ID + "_src_kit")
    forms, H = {}, []
    barks = {}
    for form, lod, h in made:                                               # Collection Info deals its children by name:
        me = lod.data.copy()                                                # FOREST's names on its own copies of the kit's meshes:
        me.name = "%s_kitmesh_%02d_%s" % (ID, len(H), form)                 # their bark is FOREST's (the kit's stays as TREES has it)
        for i, m in enumerate(me.materials):
            if m is not None and "bark" in m.name.lower():                  # (dead wood is silver when dry and grey-brown when soaked:
                key = (m.name, form == "dead")                              #  half way down, not the living bark's dark)
                if key not in barks:
                    barks[key] = _far_bark(m, wet, (0.52 if wet else 0.80) if form == "dead" else None)
                me.materials[i] = barks[key]
        ob = bpy.data.objects.new("%s_kit_%02d_%s" % (ID, len(H), form), me)
        src.objects.link(ob)
        forms.setdefault(form, []).append(len(H))
        H.append(h)
    for nm in set(lod.name for _, lod, _ in made) - before:                 # the kit's own far objects made by this call:
        bpy.data.objects.remove(bpy.data.objects[nm], do_unlink=True)       # their meshes live on in FOREST_kit_*
    return src, forms, np.array(H, np.float32)


def _trees(land, coll, src, kit):
    """Every tree beyond 45 m: in planting rows near the road, wider apart and broader far off, and only where a
    camera on the road can tell them: at the edges of blocks and rides, on slopes and on skylines.
    To KIT_REACH they are the kit's trees (object FOREST_trees_near), beyond it FOREST's own far conifers."""
    rng = np.random.default_rng(SEED + 2)
    c, s = math.cos(math.radians(BLOCK_TURN)), math.sin(math.radians(BLOCK_TURN))
    own = (src, SRC, np.ones(len(SOURCES), np.float32))
    zones = ((TREE_STEP[0], W.place_box(X_BEHIND, -640.0, 1700.0, 600.0), NEAR, KIT_REACH, 1.0, kit or own),
             (TREE_STEP[0], W.place_box(X_BEHIND, -640.0, 1700.0, 600.0), KIT_REACH, 380.0, 1.0, own),
             (TREE_STEP[1], W.place_box(X_BEHIND, -1500.0, 2500.0, 1400.0), 380.0, 1000.0, 1.55, own),
             (TREE_STEP[2], (X_BEHIND, -3000.0, 4000.0, 2600.0), 1000.0, 3600.0, 2.3, own))
    parts, counts = {}, []
    for step, (x0, y0, x1, y1), d0, d1, wide, (zsrc, forms, H) in zones:
        # a lattice along the block grid: planting rows; every tree a little off its place
        R = math.hypot(x1 - x0, y1 - y0) / 2
        g = np.arange(-R, R, step, dtype=np.float32)
        U, V = np.meshgrid(g, g)
        U, V = U.ravel(), V.ravel()
        jit = 0.55 if step < 3 else 0.95
        U = U + (rng.random(U.size, dtype=np.float32) - 0.5) * step * jit
        V = V + (rng.random(U.size, dtype=np.float32) - 0.5) * step * jit * 0.6
        x, y = (x0 + x1) / 2 + U * c - V * s, (y0 + y1) / 2 + U * s + V * c
        m = (x > x0) & (x < x1) & (y > y0) & (y < y1)
        x, y = x[m], y[m]
        dist = land.planting_distance(x, y) if d0 == NEAR else land.sd(x, y)[2]
        m = (dist >= d0) & (dist < d1)
        x, y = x[m], y[m]
        cv = land.cover(x, y)
        k, edge, hgt = cv["kind"], cv["edge"], cv["hgt"]
        u = rng.random(x.size, dtype=np.float32)
        wood = (k >= THICKET) & (k <= LARCH)
        slope = cv["zd"] > 9.0 * RELIEF                                              # a slope faces the road: its whole canopy counts
        keep = wood & ((edge < 32.0) | slope | (u < 0.16) | (cv["dist"] < 100.0))
        # restocking takes in drifts and fails in others (wet flushes, brash, deer): no even sprinkle of dots
        drift = _smooth(_fbm(x, y, 19.0, 2, 86), 0.30, 0.72)
        drift_far = _smooth(_fbm(x, y, 47.0, 2, 87), 0.28, 0.70)
        keep |= (k == RESTOCK) & (u < ((0.05 + 0.52 * drift) if step < 3 else (0.06 + 0.86 * drift_far))) & (cv["dist"] < 700.0)
        keep |= ((k == FELL_NEW) | (k == FELL_OLD) | (k == MOOR)) & (u < 0.0035) & (cv["dist"] < 900.0)     # left standing, self-sown
        keep |= (k == THROWN) & (u < 0.5)
        if step > 9:
            keep &= (edge < 30.0) | (u < 0.45)


        group = np.zeros(x.size, bool)
        if d0 == NEAR:
            gn = _fbm(x, y, 27.0, 2, 88) + 0.10 * (_fbm(x, y, 6.0, 2, 89) - 0.5)
            group = (k == RESTOCK) & (gn > GROUP_AT) & (cv["dist"] > NEAR + 6.0) & (cv["dist"] < GROUP_REACH) & (cv["s"] < GROUP_S_END) & (cv["d"] > 0)
            keep |= group & (u < 0.9)
            gh = _smooth(gn, GROUP_AT, GROUP_AT + 0.11)[keep]
        hole = (_fbm(x, y, 24.0, 2, 92) > OUTLINE_HOLE) & wood & (cv["dist"] > OUTLINE_FROM[1]) & (edge < 30.0) & (u > 0.04)
        keep &= ~hole
        group = group[keep]
        x, y, k, edge, hgt, u = x[keep], y[keep], k[keep], edge[keep], hgt[keep], u[keep]
        cvk = {a: cv[a][keep] for a in ("dist", "up", "cut", "r3", "zd", "s")}
        z = land.z(x, y, cvk["dist"], cvk["up"], cvk["cut"])
        n = x.size
        v1, v2, v3 = rng.random(n, dtype=np.float32), rng.random(n, dtype=np.float32), rng.random(n, dtype=np.float32)
        # Plantations grow in groups on patches of good ground. Carry the
        # height variation on those patches, with only a few percent from one
        # stem to the next. The low branches overlap across the planting rows.
        growth = _fbm(x, y, 32., 2, 85)
        h = hgt * (.99 + .23 * (growth - .5) + .094 * (v1 - .5))


        farw = _smooth(cvk["dist"], OUTLINE_FROM[0], OUTLINE_FROM[1]) * ((k >= THICKET) & (k <= LARCH))
        lie = _smooth(_fbm(x, y, 85.0, 2, 91), 0.22, 0.74)
        h = h * (1.0 - farw * OUTLINE_DIP * (1.0 - lie))
        over = (v3 > 1.0 - OUTLINE_OVER * (1.0 if step < 3 else 0.3)) & (farw > 0.5) & (k >= POLE)   # (few on the far hills: single spikes on a ridge read as a comb)
        h = np.where(over, h * (1.14 + 0.20 * v2), h)
        w = wide * (1. + .37 * (1. - _smooth(cvk["dist"], 130., 300.)))
        rot = np.zeros((n, 3), np.float32)
        rot[:, 0], rot[:, 1], rot[:, 2] = (v2 - 0.5) * 0.07, (v3 - 0.5) * 0.07, v1 * 6.283
        pick = lambda f, r_: np.array(forms[f])[(r_ * len(forms[f])).astype(int) % len(forms[f])]
        isedge = edge <= 9.0
        idx = np.where(isedge | (step > 3), pick("edge", v2), pick("crowded", v2)).astype(np.int32)
        if zsrc is not src:                                                 # the kit's edge trees have an open side: it looks at the road
            rot[:, :2] *= 0.45                                              # planted stems stand plumb: a degree, not three (they are widened too)
            rp = np.asarray(land.C.at(np.clip(cvk["s"], 0.0, land.C.length - 1.0).astype(float)).pos, float)
            rot[:, 2] = np.where(isedge, np.arctan2(rp[:, 1] - y, rp[:, 0] - x) + (v1 - 0.5) * 0.9, rot[:, 2])
        yng = (k == THICKET) | (k == RESTOCK)
        idx = np.where(yng, pick("young", v3), idx)
        idx = np.where(k == LARCH, pick("larch", v3), idx)
        raw = (k >= POLE) & (k <= TALL) & (edge < 5.0) & (v3 < 0.08) & (step < 6)          # a raw edge: bare stems, a crown on top
        idx = np.where(raw, forms["exposed"][0], idx)
        dead = ((k >= POLE) & (k <= LARCH) & (edge < 7.0) & (u < 0.075)) | (k == FELL_NEW) | (k == FELL_OLD)
        dead &= ~yng
        idx = np.where(dead, pick("dead", v1), idx)
        snag = (k == FELL_NEW) | (k == FELL_OLD)
        h = np.where(snag, 3.5 + 8.5 * v1 * v1, h)                           # snags: what the harvester left, none of them plumb
        rot[:, 0] = np.where(snag, (v2 - 0.5) * 0.34, rot[:, 0])
        rot[:, 1] = np.where(snag, (v3 - 0.5) * 0.34, rot[:, 1])


        gone = dead & ~snag & ~group
        h = np.where(gone, h * (0.46 + 0.46 * v2), h)
        hung = gone & (v3 > 0.86)
        rot[:, 0] = np.where(gone, np.where(hung, 0.20 + 0.30 * v1, (v3 - 0.5) * 0.26), rot[:, 0])
        rot[:, 1] = np.where(gone, (v1 - 0.5) * 0.22, rot[:, 1])
        selfsown = (k == MOOR)
        idx = np.where(selfsown, pick("young", v2), idx)
        h = np.where(selfsown, 1.2 + 4.0 * v1 * v1, h)
        took = _smooth(_fbm(x, y, 19.0, 2, 86), 0.30, 0.72)                  # where it took, it is also taller
        h = np.where(k == RESTOCK, (0.7 + 3.3 * took) * (0.62 + 0.76 * v1), h)
        w = np.where(yng | selfsown, np.minimum(w, 1.25), w)
        if group.any():                                                     # the groups: taller in their middle, a dead one among them
            h = np.where(group, (4.5 + 8.5 * gh) * (0.78 + 0.44 * v1), h)
            idx = np.where(group, np.where(h > 9.0, pick("edge", v3), pick("young", v2)), idx)
            idx = np.where(group & (v3 > 0.955), pick("dead", v1), idx)
            w = np.where(group, 1.15, w)
        # windthrow: trunks like spilled matches, a few hung up in their neighbours
        thr = k == THROWN
        lying = thr & (v2 < 0.8)
        idx = np.where(thr, np.where(lying, forms["thrown"][0], pick("dead", v3)), idx)
        h = np.where(thr, 13.0 + 9.0 * v1, h)
        rot[:, 0] = np.where(thr, np.where(lying, 1.50 + 0.07 * v3, 0.35 + 0.7 * v3), rot[:, 0])
        rot[:, 2] = np.where(thr, 0.9 + (v1 - 0.5) * 1.5, rot[:, 2])
        w = np.where(thr, 1.0, w)
        # far off the ground is lifted to the canopy: the trees stand in it up to their shoulders
        sunk = 0.8 * hgt * _smooth(cvk["dist"], 900.0, 1150.0) * _smooth(edge, 0.0, 22.0) * (~thr)
        z = z + np.where((k >= THICKET) & (k <= LARCH), sunk * 0.55, 0.0) - 0.25 + np.where(lying, 0.5, 0.0)
        hs = h / H[idx]                                                     # the kit's trees have their own heights
        tint = np.clip(0.25 + 0.5 * cvk["r3"] + 0.25 * (v2 - 0.5), 0, 1)
        parts.setdefault(id(zsrc), [zsrc, []])[1].append((np.stack([x, y, z], 1), idx, np.stack([hs * w, hs * w, hs], 1), rot, tint))
        counts.append(n)
    obs = []
    for zsrc, pp in parts.values():
        name = ID + ("_trees" if zsrc is src else "_trees_near")
        ob = _instancer(name, coll, *[np.concatenate([q[i] for q in pp]) for i in range(5)], zsrc, sway=SWAY)
        ob["count"] = int(sum(len(q[0]) for q in pp))
        obs.append(ob)
    print("FOREST trees:", counts, "=", sum(counts))
    return obs


# ---- the felled ground beside the road: stumps, brash ------------------------------------------------------------------
def _litter_sources(mat):
    src = bpy.data.collections.new(ID + "_src_felled")
    rng = np.random.default_rng(SEED + 3)
    for i in range(4):                                                       # stumps: cut low, bark flared, a pale face
        V, F, K = [], [], []
        n, r, h = 7, 0.16 + 0.07 * rng.random(), 0.16 + 0.22 * rng.random()
        tilt = (rng.random(2) - 0.5) * 0.25
        for k in range(n):
            a = 2 * math.pi * k / n
            rr = r * (0.85 + 0.3 * rng.random())
            V += [(rr * 1.45 * math.cos(a), rr * 1.45 * math.sin(a), -0.08), (rr * math.cos(a), rr * math.sin(a), h + tilt[0] * math.cos(a) * r + tilt[1] * math.sin(a) * r)]
            K += [(.045, .038, .03), (.07, .055, .04)]
        V.append((0, 0, h))
        K.append((.42, .33, .19) if i < 3 else (.20, .30, .33))            # one in four treated: blue-green dye
        for k in range(n):
            a, b = 2 * k, 2 * ((k + 1) % n)
            F += [(a, b, b + 1), (a, b + 1, a + 1), (a + 1, b + 1, 2 * n)]
        _src_mesh(src, "%s_srcf_%02d_stump" % (ID, i), V, F, K, mat)
    for i in range(4, 8):                                                    # brash: a low heap of crossed twigs
        V, F, K = [], [], []
        col = np.array((.20, .115, .07)) if i < 6 else np.array((.20, .185, .17))
        nm = 9                                                               # a low dark heap under the twigs
        for k in range(nm):
            a = 2 * math.pi * k / nm
            rr = 0.8 + 0.4 * rng.random()
            V += [(1.25 * rr * math.cos(a), 0.8 * rr * math.sin(a), -0.05), (0.6 * rr * math.cos(a), 0.4 * rr * math.sin(a), 0.16 + 0.12 * rng.random())]
            K += [tuple(col * 0.30), tuple(col * 0.45)]
        V.append((0.0, 0.0, 0.30))
        K.append(tuple(col * 0.5))
        for k in range(nm):
            a, b = 2 * k, 2 * ((k + 1) % nm)
            F += [(a, b, b + 1), (a, b + 1, a + 1), (a + 1, b + 1, 2 * nm)]
        for k in range(120):
            a, el = rng.random() * 6.283, rng.random() * 0.4
            c0 = np.array(((rng.random() - .5) * 2.4, (rng.random() - .5) * 1.5, 0.08 + 0.32 * rng.random()))
            ln = 0.5 + 1.1 * rng.random()
            dv = np.array((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el) * (1 if rng.random() < .7 else -1))) * ln / 2
            sd = np.array((-math.sin(a), math.cos(a), 0.3)) * (0.010 + 0.018 * rng.random())
            b0 = len(V)
            V += [tuple(c0 - dv), tuple(c0 + dv * 0.2 + sd), tuple(c0 + dv), tuple(c0 + dv * 0.2 - sd)]
            cc = col * (0.6 + 0.8 * rng.random())
            K += [tuple(cc * 0.6), tuple(cc), tuple(cc * 1.1), tuple(cc)]
            F += [(b0, b0 + 1, b0 + 2), (b0, b0 + 2, b0 + 3)]
        _src_mesh(src, "%s_srcf_%02d_brash" % (ID, i), V, F, K, mat)
    return src


def _src_mesh(src, name, V, F, K, mat):
    ob = _mesh_np(name, np.array(V, np.float32), np.array(F, np.int32), src, mat, smooth=False)
    a = ob.data.color_attributes.new("col", 'FLOAT_COLOR', 'POINT')
    K = np.array(K, np.float32)
    a.data.foreach_set("color", np.concatenate([K, np.ones((len(K), 1), np.float32)], 1).ravel())
    return ob


def _felled(land, coll, mat):

    rng = np.random.default_rng(SEED + 4)
    src = _litter_sources(mat)
    c, s = math.cos(math.radians(BLOCK_TURN)), math.sin(math.radians(BLOCK_TURN))
    g = np.arange(-900.0, 900.0, 2.5, dtype=np.float32)
    U, V = np.meshgrid(g, g)
    U, V = U.ravel(), V.ravel()
    U = U + (rng.random(U.size, dtype=np.float32) - 0.5) * 1.2
    V = V + (rng.random(U.size, dtype=np.float32) - 0.5) * 0.5
    x, y = 700.0 + U * c - V * s, 0.0 + U * s + V * c
    dist = land.planting_distance(x, y)
    m = (dist > NEAR) & (dist < STUMP_REACH + 60.0)
    x, y = x[m], y[m]
    cv = land.cover(x, y)
    k = cv["kind"]
    n2 = _fbm(x, y, 46.0, 2, 14)
    n3 = _fbm(x, y, 9.0, 2, 15)
    th = 1.1 + 2.0 * cv["r2"]
    w = (x * np.cos(th) + y * np.sin(th) + 7.0 * (n2 - 0.5)) / 16.0
    row = (w - np.floor(w)) < (0.22 + 0.10 * (n3 - 0.5))                    # the same belts as the painted map
    fell = (k == FELL_NEW) | (k == FELL_OLD)
    u = rng.random(x.size, dtype=np.float32)
    stump = fell & ~row & (u < 0.8) & (cv["dist"] < STUMP_REACH)
    brash = fell & row & (u < 0.55)
    keep = stump | brash
    x, y, k, u, brash = x[keep], y[keep], k[keep], u[keep], brash[keep]
    z = land.z(x, y)
    hc = np.asarray(land.C.height(np.stack([x, y], -1).astype(float)), float)      # at its border FOREST's ground lies under
    z = np.maximum(z, np.where(np.isfinite(hc), hc, -1e9)).astype(np.float32)       # the course's: there they stand on that
    n = x.size
    v1, v2 = rng.random(n, dtype=np.float32), rng.random(n, dtype=np.float32)
    idx = np.where(brash, np.where(k == FELL_NEW, 4 + (v1 * 2).astype(int), 6 + (v1 * 2).astype(int)), (v1 * 4).astype(int)).astype(np.int32)
    sc = np.where(brash, 0.9 + 0.9 * v2, 0.8 + 0.7 * v2)
    rot = np.zeros((n, 3), np.float32)
    rot[:, 2] = v2 * 6.283
    ob = _instancer(ID + "_stumps", coll, np.stack([x, y, z + np.where(brash, 0.0, 0.02)], 1), idx, np.stack([sc, sc, sc * (0.7 + 0.6 * v1)], 1), rot, 0.3 + 0.4 * v1, src)
    ob["count"] = int(n)
    print("FOREST stumps and brash:", n)
    return ob


HEATH_REACH = 190.0                                  # to here single clumps can be told from the road; beyond, the map carries them
HEATH_STEP = 1.25


def _heath_sources(mat):
    """Collection FOREST_src_heath: low clumps in metres (the instancer scales them a little): 0, 1 rush tussocks,
    2, 3 moor-grass tussocks bleached to straw, 4, 5 dead bracken, 6 a heather hummock, 7 a bare birch sapling."""
    src = bpy.data.collections.new(ID + "_src_heath")
    rng = np.random.default_rng(SEED + 7)

    def blades(n, spread, hgt, wid, c0, c1, droop=0.0, flat=0.0, z0=0.0):
        V, F, K = [], [], []
        for _ in range(n):
            a = rng.random() * 6.283
            r0 = spread * 0.30 * rng.random()
            out = spread * (0.35 + 0.65 * rng.random())
            h = hgt * (0.55 + 0.45 * rng.random())
            ca, sa = math.cos(a), math.sin(a)
            bs = np.array((r0 * ca, r0 * sa, z0))
            mid = np.array((0.55 * out * ca, 0.55 * out * sa, z0 + h))
            tip = np.array((out * ca, out * sa, z0 + h * (1.0 - droop * (0.5 + rng.random()))))
            sd = np.array((-sa, ca, flat * (rng.random() - 0.5))) * wid * (0.6 + 0.8 * rng.random())
            k = len(V)
            V += [tuple(bs - sd * 0.5), tuple(bs + sd * 0.5), tuple(mid + sd), tuple(mid - sd), tuple(tip)]
            cc = np.array(c1) * (0.7 + 0.6 * rng.random())
            K += [c0, c0, tuple(cc * 0.8), tuple(cc * 0.8), tuple(cc)]
            F += [(k, k + 1, k + 2), (k, k + 2, k + 3), (k + 3, k + 2, k + 4)]
        return V, F, K

    specs = (("rush", 20, 0.30, 0.78, 0.022, (0.018, 0.030, 0.013), (0.058, 0.074, 0.030), 0.15, 0.0),
             ("rush", 16, 0.40, 0.60, 0.026, (0.020, 0.030, 0.013), (0.074, 0.078, 0.034), 0.25, 0.0),
             ("moorgrass", 30, 0.50, 0.48, 0.028, (0.045, 0.038, 0.020), (0.150, 0.120, 0.056), 0.85, 0.0),
             ("moorgrass", 26, 0.66, 0.40, 0.032, (0.042, 0.036, 0.020), (0.128, 0.105, 0.052), 0.95, 0.0),
             ("bracken", 18, 0.80, 0.72, 0.075, (0.032, 0.021, 0.014), (0.092, 0.050, 0.026), 0.70, 0.4),
             ("bracken", 15, 1.00, 0.52, 0.090, (0.032, 0.021, 0.014), (0.078, 0.044, 0.026), 0.95, 0.5),
             ("heather", 30, 0.55, 0.32, 0.080, (0.018, 0.015, 0.014), (0.052, 0.040, 0.038), 0.35, 0.3))
    for i, (nm, n, spread, hgt, wid, c0, c1, droop, flat) in enumerate(specs):
        V, F, K = blades(n, spread, hgt, wid, c0, c1, droop, flat)
        _src_mesh(src, "%s_srch_%02d_%s" % (ID, i, nm), V, F, K, mat)
    # a self-sown birch, bare but for a few leaves: a whippy stem and its twigs
    V, F, K = [], [], []
    stem = (0.070, 0.045, 0.036)
    for zz, rr in ((0.0, 0.022), (1.3, 0.014), (2.6, 0.004)):
        for k in range(3):
            a = 2.094 * k
            V.append((rr * math.cos(a) + 0.05 * zz * zz * 0.2, rr * math.sin(a), zz))
            K.append(stem)
    for r in range(2):
        for k in range(3):
            a_, b_ = r * 3 + k, r * 3 + (k + 1) % 3
            F += [(a_, b_, b_ + 3), (a_, b_ + 3, a_ + 3)]
    for z0, n in ((0.9, 5), (1.4, 6), (1.9, 6), (2.3, 4)):
        v, f, k_ = blades(n, 0.75 - 0.2 * z0, 0.75, 0.022, stem, (0.120, 0.058, 0.040), 0.1, 0.0, z0)
        F += [tuple(q + len(V) for q in t) for t in f]
        V += v
        K += k_
    _src_mesh(src, "%s_srch_07_sapling" % ID, V, F, K, mat)
    return src


def _heath(land, coll, mat):
    """Open ground is not a lawn: tussocks, bracken beds, heather and saplings on the heath, the rides, the moor and the
    older felled ground a camera on the road can tell (to HEATH_REACH), in the same beds as the painted map."""
    rng = np.random.default_rng(SEED + 8)
    src = _heath_sources(mat)
    x0, y0, x1, y1 = W.place_box(X_BEHIND, -640.0, 1700.0, 600.0)
    X, Y = np.meshgrid(np.arange(x0, x1, HEATH_STEP, dtype=np.float32), np.arange(y0, y1, HEATH_STEP, dtype=np.float32))
    x, y = X.ravel(), Y.ravel()
    m = land.sd(x, y)[2] < HEATH_REACH + 25.0
    x, y = x[m], y[m]
    x = x + (rng.random(x.size, dtype=np.float32) - 0.5) * HEATH_STEP
    y = y + (rng.random(x.size, dtype=np.float32) - 0.5) * HEATH_STEP
    dist = land.planting_distance(x, y)
    m = (dist > NEAR + 0.5) & (dist < HEATH_REACH)
    x, y = x[m], y[m]
    cv = land.cover(x, y)
    k, dist = cv["kind"], cv["dist"]
    n2, n3 = _fbm(x, y, 46.0, 2, 14), _fbm(x, y, 9.0, 2, 15)
    n4, n5, n6 = _fbm(x + 40.0 * n2, y - 40.0 * n2, 23.0, 2, 16), _fbm(x, y, 71.0, 2, 17), _fbm(x, y, 5.0, 2, 18)
    th = 1.1 + 2.0 * cv["r2"]
    w = (x * np.cos(th) + y * np.sin(th) + 7.0 * (n2 - 0.5)) / 16.0
    row = ((w - np.floor(w)) < (0.22 + 0.10 * (n3 - 0.5))) & ((k == FELL_NEW) | (k == FELL_OLD))
    opn = ((k == GRASS) | (k == MOOR) | (k == RESTOCK) | (k == FELL_OLD)) & ~row
    brk = opn & (n4 + 0.25 * (n6 - 0.5) > 0.60) & (n5 > 0.38)
    straw = opn & ~brk & (n5 + 0.3 * (n6 - 0.5) > 0.60) & (k != MOOR)
    hth = opn & ~brk & ~straw & (n4 + 0.2 * (n6 - 0.5) < 0.37)
    rush = opn & ~brk & ~straw & ~hth & (n2 > 0.60)
    u, v1, v2 = (rng.random(x.size, dtype=np.float32) for _ in range(3))
    dens = np.select([k == MOOR, k == GRASS, k == RESTOCK, k == FELL_OLD, k == FELL_NEW], [0.62, 0.55, 0.55, 0.36, 0.05], 0.0)
    dens = dens * (1.0 - 0.62 * _smooth(dist, 90.0, HEATH_REACH)) * np.where(brk | straw, 1.25, 1.0) * (0.55 + 0.9 * n6)
    keep = (u < dens) & ~row
    x, y, k, dist, v1, v2, brk, straw, hth, rush, n6 = (q[keep] for q in (x, y, k, dist, v1, v2, brk, straw, hth, rush, n6))
    n = x.size
    v3 = rng.random(n, dtype=np.float32)
    two = (v2 * 2).astype(np.int32)
    idx = np.select([brk & (v3 < 0.85), straw & (v3 < 0.8), hth & (v3 < 0.8), rush & (v3 < 0.8), v3 < 0.012],
                    [4 + two, 2 + two, np.full(n, 6), two, np.full(n, 7)],
                    np.select([v1 < 0.48, v1 < 0.70, v1 < 0.88], [2 + two, two, np.full(n, 6)], 4 + two)).astype(np.int32)
    z = land.z(x, y)
    hc = np.asarray(land.C.height(np.stack([x, y], -1).astype(float)), float)
    z = np.maximum(z, np.where(np.isfinite(hc), hc, -1e9)).astype(np.float32) - 0.04
    sc = (0.60 + 0.60 * v2 * v2 + 0.30 * n6) * (1.0 + 0.5 * _smooth(dist, 80.0, HEATH_REACH))     # fewer and a little larger far off
    sz = sc * (0.75 + 0.5 * v3)
    rot = np.zeros((n, 3), np.float32)
    rot[:, 0], rot[:, 1], rot[:, 2] = (v1 - 0.5) * 0.25, (v3 - 0.5) * 0.25, v2 * 6.283
    ob = _instancer(ID + "_heath", coll, np.stack([x, y, z], 1), idx, np.stack([sc, sc, sz], 1), rot, np.clip(0.05 + 0.45 * v1, 0, 1), src, sway=0.035)
    ob["count"] = int(n)
    print("FOREST heath clumps:", n)
    return ob


def _bar(V, F, a, b, r):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    d /= np.linalg.norm(d) + 1e-9
    p = np.cross(d, (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0))
    p /= np.linalg.norm(p)
    q = np.cross(d, p)
    b0 = len(V)
    for e in (a, b):
        for k in range(3):
            an = 2.094 * k
            V.append(tuple(e + r * (math.cos(an) * p + math.sin(an) * q)))
    for k in range(3):
        F.append((b0 + k, b0 + (k + 1) % 3, b0 + 3 + (k + 1) % 3, b0 + 3 + k))


def _pylons(land, coll, mat_steel, mat_wire):
    """a line of lattice towers from the valley over the ridge, with its wires in their sag"""
    V, F, WV, WF = [], [], [], []
    pts = land.pyl
    z = land.z(pts[:, 0].astype(np.float32), pts[:, 1].astype(np.float32))
    dv = np.array(land.pline[1]) - np.array(land.pline[0])
    dv = dv / np.linalg.norm(dv)
    nv = np.array((-dv[1], dv[0]))
    rng = np.random.default_rng(SEED + 5)
    tops = []
    for (px, py), pz in zip(pts, z):
        H = 27.0 + 5.0 * rng.random()
        o = np.array((px, py, pz - 0.5))
        ax = np.array((nv[0], nv[1], 0.0))
        ay = np.array((dv[0], dv[1], 0.0))
        up = np.array((0.0, 0.0, 1.0))
        levels = (0.0, 0.3, 0.55, 0.72, 0.86, 1.0)
        half = (3.4, 2.3, 1.4, 0.9, 0.7, 0.25)
        ring = [[o + up * H * l + ax * h * sx + ay * h * sy for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))] for l, h in zip(levels, half)]
        for i in range(len(ring) - 1):
            for k in range(4):
                _bar(V, F, ring[i][k], ring[i + 1][k], 0.16)
                _bar(V, F, ring[i][k], ring[i + 1][(k + 1) % 4], 0.09)
                _bar(V, F, ring[i + 1][k], ring[i + 1][(k + 1) % 4], 0.09)
        arms = []
        for l, reach in ((0.62, 7.5), (0.76, 6.0), (0.90, 4.5)):
            for sgn in (-1, 1):
                tip = o + up * H * l + ax * reach * sgn
                _bar(V, F, o + up * H * l, tip, 0.14)
                _bar(V, F, o + up * H * (l + 0.07), tip, 0.09)
                arms.append(tip - up * 1.8)
        tops.append(arms)
    for a, b in zip(tops[:-1], tops[1:]):
        for p0, p1 in zip(a, b):
            span = np.linalg.norm(p1 - p0)
            prev = p0
            for k in range(1, 9):
                t = k / 8
                p = p0 + (p1 - p0) * t - np.array((0, 0, 0.035 * span * 4 * t * (1 - t)))
                _bar(WV, WF, prev, p, 0.11)
                prev = p
    _mesh_np(ID + "_pylons", V, F, coll, mat_steel, smooth=False)
    _mesh_np(ID + "_wires", WV, WF, coll, mat_wire, smooth=False)


def _farm(land, coll, mat_roof, mat_wall):

    FARM_AT = land.farm
    fz = float(land.z(np.array([FARM_AT[0]], np.float32), np.array([FARM_AT[1]], np.float32))[0])
    for i, (dx, dy, L, Wd, hw, hr, turn) in enumerate(((0, 0, 17.0, 7.5, 3.2, 3.0, 0.5), (14.0, -11.0, 9.0, 5.5, 2.6, 1.9, 2.0))):
        c, s = math.cos(turn), math.sin(turn)
        loc = lambda u, v, z: (FARM_AT[0] + dx + u * c - v * s, FARM_AT[1] + dy + u * s + v * c, fz - 0.4 + z)
        V = [loc(-L / 2, -Wd / 2, 0), loc(L / 2, -Wd / 2, 0), loc(L / 2, Wd / 2, 0), loc(-L / 2, Wd / 2, 0),
             loc(-L / 2, -Wd / 2, hw), loc(L / 2, -Wd / 2, hw), loc(L / 2, Wd / 2, hw), loc(-L / 2, Wd / 2, hw),
             loc(-L / 2 - .3, 0, hw + hr), loc(L / 2 + .3, 0, hw + hr),
             loc(-L / 2 - .3, -Wd / 2 - .4, hw - .15), loc(L / 2 + .3, -Wd / 2 - .4, hw - .15), loc(L / 2 + .3, Wd / 2 + .4, hw - .15), loc(-L / 2 - .3, Wd / 2 + .4, hw - .15)]
        walls = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        ob = _mesh_np("%s_farm_walls_%d" % (ID, i), V[:8], walls, coll, mat_wall, smooth=False)
        _mesh_np("%s_farm_roof_%d" % (ID, i), V, [(10, 11, 9, 8), (12, 13, 8, 9)], coll, mat_roof, smooth=False)
        _mesh_np("%s_farm_gable_%d" % (ID, i), V, [(4, 7, 8), (6, 5, 9)], coll, mat_wall, smooth=False)


# ---- the mist lying in the valley -----------------------------------------------------------------------------------
def _mat_cloud():
    m = bpy.data.materials.new(ID + "_cloud")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        if n.type != 'OUTPUT_MATERIAL':
            N.remove(n)
    out = next(n for n in N if n.type == 'OUTPUT_MATERIAL')
    tc = N.new('ShaderNodeTexCoord')
    ln = N.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    L.new(tc.outputs['Object'], ln.inputs[0])
    nz = N.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 2.1
    nz.inputs['Detail'].default_value = 5.0
    nz.inputs['Roughness'].default_value = 0.68
    L.new(tc.outputs['Object'], nz.inputs['Vector'])

    math_ = lambda op, a, b=None, c=None: _m(N, L, op, a, b, c)

    fall = math_('SUBTRACT', 1.0, math_('SMOOTHSTEP', ln.outputs['Value'], 0.25, 1.0))
    torn = math_('SMOOTHSTEP', math_('ADD', nz.outputs['Fac'], math_('MULTIPLY', fall, 0.22)), 0.50, 0.80)
    dens = math_('MULTIPLY', math_('MULTIPLY', fall, torn), CLOUD_DENSITY)
    vol = N.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.765, 0.775, 0.760, 1.0)
    vol.inputs['Anisotropy'].default_value = 0.2
    L.new(dens, vol.inputs['Density'])
    L.new(vol.outputs[0], out.inputs['Volume'])
    return m


def _clouds(land, coll):
    """four banks of mist lying in the valley, each a small volume of its own; they drift along the valley"""
    mat = _mat_cloud()
    obs = []
    t = (1 + 5 ** 0.5) / 2
    V = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], np.float32)
    V /= np.linalg.norm(V[0])
    F = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
                  (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)], np.int32)
    for i, (al_, q_, z, sx, sy, sz) in enumerate(CLOUDS):
        x, y = land.vxy(al_, q_)
        ob = _mesh_np("%s_cloud_%d" % (ID, i), V * 1.3, F, coll, mat, smooth=False)
        ob.scale = (sx, sy, sz)
        ob.rotation_euler = (0.0, 0.0, math.radians(VALLEY_TURN) + 0.2 * (i - 1.5))
        dx, dy = (CLOUD_DRIFT[0] + 9.0 * i) * land.vd[0], (CLOUD_DRIFT[1] + 6.0 * i) * land.vd[1]
        for f, k in ((1, -0.5), (W.FRAMES, 0.5)):
            ob.location = (x + dx * k, y + dy * k, z)
            ob.keyframe_insert("location", frame=f)
        for fc in ob.animation_data.action.fcurves:
            fc.extrapolation = 'LINEAR'
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
        ob.visible_shadow = False
        obs.append(ob)
    return obs


# ================================================================================================================
def build():
    C = base.course_of()
    wet = base.wet()
    coll = _coll(ID)
    land = _Land(C, wet)
    img_near, img_far = _maps(land)
    mat_land = _mat_land(wet, img_near, img_far)
    _ground(land, coll, mat_land)
    mat_tree = _mat_plain(ID + "_needles", (0.03, 0.05, 0.03), 0.55 if wet else 0.8, wet, attr="col")
    try:
        kit = _kit_sources(wet)
    except Exception as e:                                                   # then FOREST's own conifers stand there too: no tree is left out
        print("FOREST: the kit's trees could not be made (%s): own far conifers are used to the road" % e)
        kit = None
    _trees(land, coll, _sources(mat_tree), kit)
    mat_felled = _mat_plain(ID + "_felled", (0.1, 0.08, 0.06), 0.7 if wet else 0.9, wet, attr="col")
    _felled(land, coll, mat_felled)
    _heath(land, coll, _mat_plain(ID + "_heath", (0.10, 0.09, 0.05), 0.72 if wet else 0.9, wet, attr="col"))
    _pylons(land, coll, _mat_plain(ID + "_steel", (0.20, 0.21, 0.22), 0.55, wet), _mat_plain(ID + "_wire", (0.10, 0.10, 0.11), 0.5, wet))
    _farm(land, coll, _mat_plain(ID + "_roof", (0.16, 0.085, 0.07), 0.6 if wet else 0.8, wet), _mat_plain(ID + "_wall", (0.30, 0.29, 0.27), 0.85, wet))
    if wet:
        _clouds(land, coll)
    return coll
