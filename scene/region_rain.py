"""Generate rain relative to the moving vehicle and light."""
import math
import os
import sys

import bpy
import numpy as np

import base
import world as W

if os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit") not in sys.path:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"))
import channels

OUT = os.path.dirname(os.path.abspath(base.__file__))
FPS = float(W.FPS)
G = 9.81

# ---- the rain veil ------------------------------------------------------------------------------------------------
SEED = 41
RAIN_MM_H = 5.0
VEIL_D_MIN = 1.25              # mm: smaller drops are left to the far shells
VEIL_BOX = (0.9, 15.4, 19.0, 5.6)      # car frame: x from, x to, width across (centred), height above the road
VEIL_SIZE = 1.0


VEIL_A_MAX = 0.05              # never more than this, however short the shutter makes the streak
VEIL_GAIN = 3.4                # how much of its streak a drop fills, times this, at the brightest place of the streak (the
                               # streak is beaded, see _mat_streak: over its whole length it carries about what the drop fills)
VEIL_NEAR = (1.3, 7.5, 0.08)   # the car pushes its air ahead: of the drops this near its nose (m ahead of the car's origin) only
                               # this share is left in the lens's way (the rest goes over the roof), all of them from 7.5 m on
VEIL_GUSTY = (1.5, 0.9)        # m/s: each drop's own sideways and upward speed in the torn air (no two streaks parallel)
VEIL_SPLAY = 0.11              # ... and near the nose the air parts to both sides: this share of the car's speed, outward
VEIL_WIND = (1.3, -0.4)        # the air across the car (m/s to the left) and its lift
VEIL_MAX = 110000              # points in the box (about a third stand in the view)
# density of the rain along the route, 1 = steady: (s from, s to, factor, what)
VEIL_ZONES = (
    (96.0, 128.0, 1.55, "gust"), (236.0, 262.0, 1.45, "gust"), (441.0, 470.0, 1.6, "gust"), (561.0, 596.0, 1.35, "gust"),
    (792.0, 846.0, 1.7, "gust over the clear-cut"), (931.0, 962.0, 1.45, "gust"),
    (318.0, 328.0, 0.0, "gap behind a dense crown"), (372.0, 381.0, 0.05, "gap"), (498.0, 506.0, 0.0, "gap"),
    (1071.0, 1080.0, 0.05, "gap"), (1168.0, 1178.0, 0.0, "gap"),
)


def _mark(name, first):
    """The station of a landmark by its name in world.MARKS (made again with the course); a world without that name:
    the station typed for the first course, through the world's own table if it has one."""
    return next((float(m[1]) for m in getattr(W, "MARKS", ()) if m[0] == name), getattr(W, "place_s", lambda s: s)(first))


VEIL_TUNNEL = 0.42             # under closed spruce the rain is thinner (the drips take over)


FAR_SIGMA = 0.0050
FAR_NEAR = (18.0, 70.0)        # the mist thins towards the camera: nothing of it up to 18 m, all of it from 70 m on (the near scrub and
#                                the trees whose image lies on the wet road stay dark; the road's own darks are not lifted)
FAR_NEAR_OPEN = (40.0, 160.0)
#                                behind the road's far end stood 20 to 33 points too pale); inside a closed room FAR_NEAR holds, so a wall
#                                of trunks keeps its near mist (the brow at 7.9 s). Beyond 160 m both are the same air.
FAR_NEAR_ROOM = (0.55, 0.95)   # how closed a place must be (the rooms' closedness, blurred) to count as a room: from, to
FAR_CAR_EASE = 24.0            # m: while the CAR is inside a closed room every shell keeps FAR_NEAR (the camera's meter stands at the end
#                                of its range in the dark plantation at 10 to 13 s: the open bank seen from inside it must not lose its
#                                air there); past the room's end that hold eases off over this many metres of road (0.8 s), and comes on
#                                over as many before its start: no step from frame to frame
FAR_EDGES = (28.0, 40.0, 52.0, 66.0, 82.0, 102.0, 128.0, 162.0, 208.0, 275.0, 385.0, 560.0, 1100.0)   # the air in slabs: one shell stands in each
#                                thin slabs up to 200 m: no step that can be seen where a shell meets a trunk or the road
FAR_SHELLS = tuple((math.sqrt(a * b), a, b) for a, b in zip(FAR_EDGES[:-1], FAR_EDGES[1:]))
FAR_LOW = (4.0, 15.0, 0.40)    # mist lies under the crowns: whole up to 4 m above the ground, 0.40 of it from 15 m up
FAR_WOOD = 1.8                 # by place: this much more of it inside a closed wood (world.ROOMS by name; 0.014 a metre in a spruce tunnel) ...
FAR_HOLLOW = 1.5               # ... and where the land lies lower than the land round it (full at FAR_HOLLOW_M below)
FAR_HOLLOW_M, FAR_HOLLOW_ROUND = 5.0, 110.0
FAR_PLACE_M = 8.0              # metres a pixel of the picture that holds the place's share
FAR_GROUND = (lambda b: (b[0], b[2], b[1], b[3], int(round(2048 * (b[2] - b[0]) / 2250.0)), int(round(1200 * (b[3] - b[1]) / 1320.0))))(W.place_box(-500.0, -700.0, 1750.0, 620.0))   # the ground's heights as a picture: x from, to, y from, to, pixels
FAR_GROUND_FADE = 0.30         # a shell is nothing where it meets the ground and whole this far above it: no line on the land,
#                                and the far road goes into the mist with the wood beside it
FAR_COLOR = (1.0, 1.0, 1.0)
FAR_SHADE = 0.6                        # the mist that stands between the walls of a closed wood is lit by a strip of sky only: this much less light on it there (0: as in the open)
FAR_SHADE_UP = (12.0, 28.0)            # ... whole up to 12 m above the land, nothing of it from 28 m up: over the crowns the whole sky lights the mist
FAR_SKY_SHARE = 0.50                   # the sky high up (where the shell looks) is brighter than the sky at the horizon the far air fades to;
#                                        with look.py's overcast (zenith 2.6 x horizon) this share lands the far wood just under the low sky
# ---- thrown water -------------------------------------------------------------------------------------------------
SPRAY_FILM = 26.0              # puffs a second per front wheel on the plain wet road at 30 m/s
SPRAY_DROPS = 4400.0           # drops a second per wheel in 10 mm of standing water at 30 m/s
SPRAY_PUFFS = 950.0
SPRAY_RIGHT_PUDDLE = (608.0, 628.0, 1.7)   # the long puddle: heavier from the right wheel
SPRAY_JET = 2600.0
SPRAY_JET_PUFFS = 480.0        # itself (and as many puffs of mist): the fan of (a) leaves the wheel slower than the car and passes beside the
#                                cabin, where this film's camera never sees it (counted in the saved scene at frames 503 to 510: 8 of 2,468
#                                drops in the picture). Water pressed out of the closing gap in front of a tyre leaves faster than the tyre
#                                (1.25 to 1.9 x the car's speed, low, a little outward): for a third of a second it stands ahead of the front
#                                corner, low in the corner of the glass, before the air stops it and the car passes it. Not in the ford
#                                (deeper than SPRAY_JET_DEEPEST): there the bow wave is that water.
SPRAY_JET_DEEPEST = 0.04
WAVE_DROPS = (9000, 5600)      # the ford's two wings, left and right: lopsided, more from the left wheel
WAVE_PUFFS = (580, 330)
WAVE_SECONDS = 0.31
WAVE_SHREDS = (46, 30)         # torn sheets each wing breaks into
WAVE_SHEETS = (70, 44)         # tongues of unbroken water at the root of each wing (0: none)
MUD_CLODS = 620.0              # a second per front wheel on mud at 14 m/s
DROP_GAIN = 1.3                # thrown drops this much larger than they are
# dirt of what the wheels throw, by the car's s: (from s, value there, fading over m, to)
# (the mud by world.PLACES; the ford and the culvert by their names in world.MARKS: 8.3 m before the one, 0.7 m after the other)
DIRT = ((0.0, 0.0, 1.0, 0.0), (W.PLACES['mud'][0] - 2.0, 0.92, 110.0, 0.2), (_mark("ford", 726.3) - 8.3, 0.85, 140.0, 0.16),
        (_mark("stone_culvert_walls", 1031.3) + 0.7, 0.5, 80.0, 0.16))
# ---- drips --------------------------------------------------------------------------------------------------------
DRIP_LINES = 30
DRIP_ROOMS = ((304.0, 434.0), (486.0, 535.0), (1048.0, 1262.0))
DRIP_HEAVY = 3
# ---- crowns -------------------------------------------------------------------------------------------------------
CROWNS = 40
CROWN_DROPS = 22
MIST_STEP_RATE = 8.0           # the mist is soft: long steps through it cost a third and show nothing
# ---- mist: (name, s, d, along, across, high, density per metre) ------------------------------------------------------
MIST = (("hollow", 727.0, 3.0, 76.0, 38.0, 4.2, 0.030),
        ("stand_a", 372.0, -34.0, 70.0, 30.0, 7.0, 0.026),
        ("valley", 872.0, -85.0, 150.0, 70.0, 9.0, 0.022),
        ("slot", 1292.0, 0.0, 60.0, 46.0, 9.0, 0.024))
MIST_COLOR = (0.93, 0.93, 0.93)        # neutral: the bank takes the colour of the light that reaches it


# ==================================================================================================================
# small tools
def _coll():
    return base._coll("RAIN")


def _link(ob, col, layer='rain'):
    col.objects.link(ob)
    ob['wet_layer'] = layer
    ob['c2v_clear'] = 1                     # a thing one looks through
    ob.visible_shadow = False
    try:
        ob.visible_diffuse = False
        ob.visible_glossy = False
    except Exception:
        pass
    return ob


def _points(name, co, attrs, col, parent=None):
    """A mesh of loose points with float / vector attributes; the Geometry Nodes on it do the rest."""
    me = bpy.data.meshes.new(name)
    n = len(co)
    me.vertices.add(n)
    if n:
        me.vertices.foreach_set('co', np.ascontiguousarray(co, np.float32).ravel())
    for key, val in attrs.items():
        val = np.asarray(val)
        if val.ndim == 2:
            a = me.attributes.new(key, 'FLOAT_VECTOR', 'POINT')
            if n:
                a.data.foreach_set('vector', np.ascontiguousarray(val, np.float32).ravel())
        else:
            a = me.attributes.new(key, 'FLOAT', 'POINT')
            if n:
                a.data.foreach_set('value', np.ascontiguousarray(val, np.float32))
    me.update()
    ob = bpy.data.objects.new(name, me)
    if parent is not None:
        ob.parent = parent
    return _link(ob, col)


def _proto(name, verts, faces, mat, col, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    me.update()
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob.hide_render = ob.hide_viewport = True
    return ob


def _stick(name, mat, col, sides=5):
    """A stick of length 1 along +Z, 1 wide: scaled per drop to (width, width, length)."""
    V = [(0.5 * math.cos(2 * math.pi * i / sides), 0.5 * math.sin(2 * math.pi * i / sides), z) for z in (0.0, 1.0) for i in range(sides)]
    F = [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)]
    return _proto(name, V, F, mat, col)


def _blob(name, mat, col, rings=5, segs=8, lump=0.0, seed=0):
    """A ball of diameter 1 centred on the origin (a drop drawn along its way is scaled along Z); lump > 0: a clod."""
    rng = np.random.default_rng(seed)
    V, F = [(0.0, 0.0, 0.5)], []
    for i in range(1, rings):
        th = math.pi * i / rings
        for k in range(segs):
            ph = 2 * math.pi * k / segs
            r = 0.5 * (1.0 + lump * rng.uniform(-1, 1))
            V.append((r * math.sin(th) * math.cos(ph), r * math.sin(th) * math.sin(ph), r * math.cos(th)))
    V.append((0.0, 0.0, -0.5))
    F += [(0, 1 + k, 1 + (k + 1) % segs) for k in range(segs)]
    for i in range(rings - 2):
        for k in range(segs):
            p, q = 1 + i * segs + k, 1 + i * segs + (k + 1) % segs
            F.append((p, p + segs, q + segs, q))
    last = len(V) - 1
    F += [(last, 1 + (rings - 2) * segs + (k + 1) % segs, 1 + (rings - 2) * segs + k) for k in range(segs)]
    return _proto(name, V, F, mat, col)


# ---- node helpers (geometry and shader trees) -------------------------------------------------------------------------
def _m(nt, op, a, b=None, c=None, clamp=False):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _ss(nt, e0, e1, x):
    """smoothstep(e0, e1, x): 0 below e0, 1 above e1 (a Map Range node; works in geometry and shader trees)."""
    n = nt.nodes.new('ShaderNodeMapRange')
    n.interpolation_type = 'SMOOTHSTEP'
    n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = float(e0), float(e1)
    n.inputs['To Min'].default_value, n.inputs['To Max'].default_value = 0.0, 1.0
    if isinstance(x, (int, float)):
        n.inputs['Value'].default_value = float(x)
    else:
        nt.links.new(x, n.inputs['Value'])
    return n.outputs['Result']


def _vm(nt, op, a, b=None, scale=None):
    n = nt.nodes.new('ShaderNodeVectorMath')
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (tuple, list)):
            n.inputs[i].default_value = tuple(v)
        else:
            nt.links.new(v, n.inputs[i])
    if scale is not None:
        if isinstance(scale, (int, float)):
            n.inputs['Scale'].default_value = float(scale)
        else:
            nt.links.new(scale, n.inputs['Scale'])
    return n.outputs['Value'] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else n.outputs['Vector']


def _xyz(nt, x, y, z):
    n = nt.nodes.new('ShaderNodeCombineXYZ')
    for i, v in enumerate((x, y, z)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _sep(nt, v):
    n = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(v, n.inputs[0])
    return n.outputs


def _attr(ng, name, kind='FLOAT'):
    n = ng.nodes.new('GeometryNodeInputNamedAttribute')
    n.data_type = kind
    n.inputs['Name'].default_value = name
    return n.outputs['Attribute']


def _store(ng, geo, name, value, kind='FLOAT'):
    n = ng.nodes.new('GeometryNodeStoreNamedAttribute')
    n.data_type = kind
    n.domain = 'POINT'
    n.inputs['Name'].default_value = name
    ng.links.new(geo, n.inputs['Geometry'])
    ng.links.new(value, n.inputs['Value'])
    return n.outputs['Geometry']


def _gn(name):
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    return ng, ng.nodes.new('NodeGroupInput'), ng.nodes.new('NodeGroupOutput')


def _held_value(ng, label, frames, values):
    """A number that is a frame's own value during the whole of that frame's exposure: keyed half a frame early, held."""
    node = ng.nodes.new('ShaderNodeValue')
    node.label = node.name = label
    sock = node.outputs[0]
    for f, v in zip(frames, values):
        sock.default_value = float(v)
        sock.keyframe_insert('default_value', frame=float(f) - 0.5)
    return sock


def _hold(idb):
    """Every key of this ID's action holds its value until the next key (works with layered actions)."""
    ad = idb.animation_data
    act = ad.action if ad is not None else None
    if act is None:
        return 0
    curves = []
    for layer in getattr(act, 'layers', ()):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', ()):
                curves += list(bag.fcurves)
    if not curves:
        curves = list(getattr(act, 'fcurves', ()))
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'
        fc.update()
    return len(curves)


def _drift(sock, index, per_second):
    """A node value that grows steadily for ever: two keys and linear extrapolation."""
    idb = sock.id_data
    v0 = sock.default_value[index]
    sock.keyframe_insert('default_value', index=index, frame=1)
    sock.default_value[index] = v0 + per_second * 100.0 / FPS
    sock.keyframe_insert('default_value', index=index, frame=101)
    sock.default_value[index] = v0
    act = idb.animation_data.action
    curves = []
    for layer in getattr(act, 'layers', ()):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', ()):
                curves += list(bag.fcurves)
    if not curves:
        curves = list(getattr(act, 'fcurves', ()))
    for fc in curves:
        if len(fc.keyframe_points) == 2:
            fc.extrapolation = 'LINEAR'
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            fc.update()


# ==================================================================================================================
# the data: where the car is, how fast, what is under its wheels
class _Run:
    def __init__(self):
        D = channels.load(os.path.join(OUT, 'data'))
        self.D = D
        self.rate, self.t0, self.n = float(D.rate), float(D.t0), int(D.n)
        self.t = self.t0 + np.arange(self.n) / self.rate
        car = np.asarray(D['car'], float)
        self.pos = car[:, :3]
        self.R = _rot(car[:, 3:6])
        self.vel = np.gradient(self.pos, 1.0 / self.rate, axis=0)
        self.speed = np.asarray(D['speed'], float).ravel()
        self.s = np.asarray(D['path'], float)[:, 0]
        self.water = np.asarray(D['tyre_water'], float)
        self.kind = np.asarray(D['tyre_kind'], float)
        try:
            self.slip = np.asarray(D['slip'], float).ravel()
        except Exception:
            self.slip = np.zeros(self.n)
        # the car's way across its own nose (a slide): the rain then comes from where the car goes, not from where it points
        self.side = np.cumsum(self.speed * np.sin(self.slip)) / self.rate

    def row(self, t):
        return np.clip(np.rint((np.asarray(t, float) - self.t0) * self.rate).astype(int), 0, self.n - 1)

    def at_frame(self, arr, f):
        return arr[self.row((np.asarray(f, float) - 1.0) / FPS)]

    def events(self, kind):
        try:
            return list(self.D.events(kind))
        except Exception:
            return []

    def to_car(self, t, p):
        """World points p (..., 3) at the seconds t (...) in the car's frame at those seconds."""
        i = self.row(t)
        return np.einsum('...ji,...j->...i', self.R[i], p - self.pos[i])


def _rot(e):
    cx, sx, cy, sy, cz, sz = np.cos(e[:, 0]), np.sin(e[:, 0]), np.cos(e[:, 1]), np.sin(e[:, 1]), np.cos(e[:, 2]), np.sin(e[:, 2])
    R = np.empty((len(e), 3, 3))
    R[:, 0, 0], R[:, 0, 1], R[:, 0, 2] = cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx
    R[:, 1, 0], R[:, 1, 1], R[:, 1, 2] = sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx
    R[:, 2, 0], R[:, 2, 1], R[:, 2, 2] = -sy, cy * sx, cy * cx
    return R


def _dirt_at(s):
    out = np.zeros_like(np.asarray(s, float))
    for s0, v, fade, rest in DIRT:
        on = s >= s0
        out = np.where(on, rest + (v - rest) * np.exp(-np.maximum(s - s0 - 22.0, 0.0) / fade), out)
    return out


# ==================================================================================================================
# ballistic water: one node tree for everything that is thrown, falls or drips
FIELDS = dict(t0=0.0, life=1.0, size=0.005, k=1.5, dirt=0.0, alpha=0.8, aspect=1.0, period=0.0, grow=0.0)


class _Bag:
    def __init__(self):
        self.p, self.v, self.a = [], [], {f: [] for f in FIELDS}

    def add(self, p, v, **kw):
        n = len(p)
        if not n:
            return
        self.p.append(np.asarray(p, float))
        self.v.append(np.asarray(v, float))
        for f, dflt in FIELDS.items():
            self.a[f].append(np.broadcast_to(np.asarray(kw.get(f, dflt), float), (n,)).copy())

    def arrays(self):
        if not self.p:
            return np.zeros((0, 3)), np.zeros((0, 3)), {f: np.zeros(0) for f in FIELDS}
        return np.concatenate(self.p), np.concatenate(self.v), {f: np.concatenate(v) for f, v in self.a.items()}

    def __len__(self):
        return sum(len(p) for p in self.p)


def _fly(p0, v0, k, tau):
    """Where a thing thrown from p0 with v0 is after tau seconds: drag k (1/s) against still air, gravity."""
    k = np.maximum(k, 1e-3)
    E = (1.0 - np.exp(-k * tau)) / k
    p = p0 + v0 * E[..., None]
    p[..., 2] -= G / k * (tau - E)
    return p


def _lives(run, C, p0, v0, t0, k, most, steps=22, body=True):
    """Seconds until each thing lands on the ground or meets the car's body (the cabin is closed: nothing flies through).
    The moment is found between two looks (bisection), so that nothing is drawn inside the glass for a frame."""
    n = len(p0)
    if not n:
        return np.zeros(0)
    most = np.broadcast_to(np.asarray(most, float), (n,)).copy()
    k = np.broadcast_to(np.asarray(k, float), (n,))

    def hit_at(tau):                                                        # tau (n, m) -> met something by then (n, m)
        m = tau.shape[1]
        P = _fly(p0[:, None, :], v0[:, None, :], k[:, None], tau)
        gz = np.asarray(C.height(P[..., :2].reshape(-1, 2)), float).reshape(n, m)
        gz = np.where(np.isfinite(gz), gz, p0[:, None, 2] - 1.0)
        hit = P[..., 2] < gz + 0.005
        if body:
            q = run.to_car(np.minimum(t0[:, None] + tau, run.t[-1]), P)
            x, y, z = q[..., 0], q[..., 1], q[..., 2]
            gbx, gbz = W.GLASS_BASE
            glass_x = (gbx + 0.06) - (gbx - W.GLASS_TOP[0]) / (W.GLASS_TOP[1] - gbz) * (z - gbz)
            gk = (W.LENS_POS[2] - gbz) / (gbx - W.LENS_POS[0])
            hit |= (np.abs(y) < 0.90) & (x > -2.0) & (((z < np.minimum(gbz + 0.02, W.LENS_POS[2] - (x - W.LENS_POS[0]) * gk)) & (x < 1.98) & (z > 0.05) & (np.abs(y) < 0.78)) |
                                                      ((z >= gbz + 0.02) & (z < 1.43) & (x < glass_x)))
        return hit

    frac = (np.arange(1, steps + 1) / steps) ** 1.3
    tau = most[:, None] * frac[None, :]
    hit = hit_at(tau)
    met = hit.any(1)
    first = np.where(met, hit.argmax(1), steps - 1)
    hi = tau[np.arange(n), first]
    lo = np.where(first > 0, tau[np.arange(n), np.maximum(first - 1, 0)], 0.0)
    for _ in range(8):
        mid = 0.5 * (lo + hi)
        h = hit_at(mid[:, None])[:, 0]
        hi = np.where(h, mid, hi)
        lo = np.where(h, lo, mid)
    return np.where(met, lo, most)


def _ballistic_tree(name, proto, puff=False):
    """Points with p0 (their place), v0, t0, life, k, size, aspect, period, grow -> instances of proto on their way."""
    ng, gi, go = _gn(name)
    tm = ng.nodes.new('GeometryNodeInputSceneTime')
    t = _m(ng, 'DIVIDE', _m(ng, 'SUBTRACT', tm.outputs['Frame'], 1.0), FPS)
    posn = ng.nodes.new('GeometryNodeInputPosition').outputs['Position']
    v0, t0, life, k = _attr(ng, 'v0', 'FLOAT_VECTOR'), _attr(ng, 't0'), _attr(ng, 'life'), _attr(ng, 'k')
    size, aspect, period, grow, alpha = _attr(ng, 'size'), _attr(ng, 'aspect'), _attr(ng, 'period'), _attr(ng, 'grow'), _attr(ng, 'alpha')
    per = _m(ng, 'ADD', period, _m(ng, 'MULTIPLY', _m(ng, 'LESS_THAN', period, 1e-4), 1.0e7))
    tau = _m(ng, 'FLOORED_MODULO', _m(ng, 'SUBTRACT', t, t0), per)
    dead = _m(ng, 'GREATER_THAN', tau, life)
    ex = _m(ng, 'EXPONENT', _m(ng, 'MULTIPLY', _m(ng, 'MULTIPLY', k, tau), -1.0))
    E = _m(ng, 'DIVIDE', _m(ng, 'SUBTRACT', 1.0, ex), k)
    fall = _m(ng, 'MULTIPLY', _m(ng, 'DIVIDE', -G, k), _m(ng, 'SUBTRACT', tau, E))
    place = _vm(ng, 'ADD', _vm(ng, 'ADD', posn, _vm(ng, 'SCALE', v0, scale=E)), _xyz(ng, 0.0, 0.0, fall))
    vel = _vm(ng, 'ADD', _vm(ng, 'SCALE', v0, scale=ex), _xyz(ng, 0.0, 0.0, _m(ng, 'MULTIPLY', _m(ng, 'DIVIDE', -G, k), _m(ng, 'SUBTRACT', 1.0, ex))))
    swell = _m(ng, 'ADD', 1.0, _m(ng, 'MULTIPLY', grow, tau))
    age = _m(ng, 'DIVIDE', tau, _m(ng, 'MAXIMUM', life, 1e-3))
    fade = _m(ng, 'SUBTRACT', 1.0, _ss(ng, 0.55, 1.0, age)) if puff else 1.0
    a_now = _m(ng, 'MULTIPLY', _m(ng, 'DIVIDE', alpha, _m(ng, 'POWER', swell, 1.6)), fade)
    cut = ng.nodes.new('GeometryNodeDeleteGeometry')
    cut.domain = 'POINT'
    ng.links.new(gi.outputs['Geometry'], cut.inputs['Geometry'])
    ng.links.new(dead, cut.inputs['Selection'])
    geo = _store(ng, cut.outputs['Geometry'], 'RAIN_a', a_now)
    put = ng.nodes.new('GeometryNodeSetPosition')
    ng.links.new(geo, put.inputs['Geometry'])
    ng.links.new(place, put.inputs['Position'])
    oi = ng.nodes.new('GeometryNodeObjectInfo')
    oi.inputs['Object'].default_value = proto
    oi.inputs['As Instance'].default_value = True
    io = ng.nodes.new('GeometryNodeInstanceOnPoints')
    ng.links.new(put.outputs['Geometry'], io.inputs['Points'])
    ng.links.new(oi.outputs['Geometry'], io.inputs['Instance'])
    al = ng.nodes.new('FunctionNodeAlignRotationToVector')
    al.axis = 'Z'
    ng.links.new(vel, al.inputs['Vector'])


    h1 = _m(ng, 'FRACT', _m(ng, 'ADD', _m(ng, 'MULTIPLY', t0, 977.13), _m(ng, 'MULTIPLY', life, 131.71)))
    h2 = _m(ng, 'FRACT', _m(ng, 'ADD', _m(ng, 'MULTIPLY', t0, 413.57), _m(ng, 'MULTIPLY', k, 71.93)))
    if not puff:                                                            # drops and clods; the tongues keep their lie
        tw = ng.nodes.new('FunctionNodeEulerToRotation')
        ng.links.new(_xyz(ng, 0.0, 0.0, _m(ng, 'MULTIPLY', h1, 6.2832)), tw.inputs['Euler'])
        ng.links.new(tw.outputs['Rotation'], al.inputs['Rotation'])
    ng.links.new(al.outputs['Rotation'], io.inputs['Rotation'])
    w = _m(ng, 'MULTIPLY', size, swell)
    flat = 0.0 if puff else 0.34
    e = _m(ng, 'MULTIPLY', _m(ng, 'SUBTRACT', h2, 0.5), 2.0 * flat)
    ng.links.new(_xyz(ng, _m(ng, 'MULTIPLY', w, _m(ng, 'ADD', 1.0, e)), _m(ng, 'MULTIPLY', w, _m(ng, 'SUBTRACT', 1.0, e)), _m(ng, 'MULTIPLY', w, aspect)), io.inputs['Scale'])
    ng.links.new(io.outputs['Instances'], go.inputs['Geometry'])
    return ng


def _thrown_object(name, bag, tree, col):
    p, v, a = bag.arrays()
    attrs = dict(v0=v)
    attrs.update(a)
    ob = _points(name, p, attrs, col)
    md = ob.modifiers.new('RAIN_fly', 'NODES')
    md.node_group = tree
    ob["RAIN_count"] = int(len(p))
    return ob


# ---- materials ---------------------------------------------------------------------------------------------------
def _mat_new(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    return m, nt, nt.nodes.new('ShaderNodeOutputMaterial')


def _inst(nt, name):
    a = nt.nodes.new('ShaderNodeAttribute')
    a.attribute_type, a.attribute_name = 'INSTANCER', name
    return a.outputs['Fac']


def _mat_streak(name, color=(0.93, 0.93, 0.93)):
    """A drop spread over its way: lets through all but the share the drop fills; that share is lit by the sky like a thing
    light passes through: bright against the dark wood, darker than the sky."""
    m, nt, out = _mat_new(name)
    mix, clear, water = nt.nodes.new('ShaderNodeMixShader'), nt.nodes.new('ShaderNodeBsdfTransparent'), nt.nodes.new('ShaderNodeMixShader')
    thru, lit = nt.nodes.new('ShaderNodeBsdfTranslucent'), nt.nodes.new('ShaderNodeBsdfDiffuse')
    thru.inputs['Color'].default_value = lit.inputs['Color'].default_value = (*color, 1.0)
    water.inputs[0].default_value = 0.35
    nt.links.new(thru.outputs[0], water.inputs[1])
    nt.links.new(lit.outputs[0], water.inputs[2])


    tc = nt.nodes.new('ShaderNodeTexCoord')
    along = _sep(nt, tc.outputs['Object'])[2]                              # 0 .. 1 along the stick (the instance's own space)
    wave = _m(nt, 'SINE', _m(nt, 'MULTIPLY', _m(nt, 'ADD', _m(nt, 'MULTIPLY', along, _inst(nt, 'RAIN_k')), _inst(nt, 'RAIN_ph')), 2.0 * math.pi))
    bead = _m(nt, 'ADD', 0.22, _m(nt, 'MULTIPLY', _m(nt, 'POWER', _m(nt, 'ADD', 0.5, _m(nt, 'MULTIPLY', wave, 0.5)), 2.0), 0.78))
    ends = _m(nt, 'MULTIPLY', _ss(nt, 0.0, 0.22, along), _m(nt, 'SUBTRACT', 1.0, _ss(nt, 0.78, 1.0, along)))
    nt.links.new(_m(nt, 'MULTIPLY', _inst(nt, 'RAIN_a'), _m(nt, 'MULTIPLY', bead, ends)), mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(water.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m


def _dirt_color(nt, clean, muddy):
    c = nt.nodes.new('ShaderNodeMix')
    c.data_type = 'RGBA'
    nt.links.new(_inst(nt, 'dirt'), c.inputs['Factor'])
    c.inputs['A'].default_value, c.inputs['B'].default_value = (*clean, 1.0), (*muddy, 1.0)
    return c.outputs['Result']


def _mat_drop(name, muddy=(0.21, 0.135, 0.075), clear=0.42):
    """Thrown water: clear water that carries the sky, brown and dull the more dirt it carries."""
    m, nt, out = _mat_new(name)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(_dirt_color(nt, (0.82, 0.86, 0.9), muddy), b.inputs['Base Color'])
    d = _inst(nt, 'dirt')
    nt.links.new(_m(nt, 'MULTIPLY', 0.9, _m(nt, 'SUBTRACT', 1.0, _m(nt, 'MULTIPLY', d, 1.0 - clear), clamp=True)), b.inputs['Transmission Weight'])
    nt.links.new(_m(nt, 'ADD', 0.03, _m(nt, 'MULTIPLY', d, 0.12 if clear > 0.2 else 0.45)), b.inputs['Roughness'])
    b.inputs['IOR'].default_value = 1.333
    mix, clear = nt.nodes.new('ShaderNodeMixShader'), nt.nodes.new('ShaderNodeBsdfTransparent')
    nt.links.new(_inst(nt, 'RAIN_a'), mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(b.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m


def _mat_puff(name, clean=(0.895, 0.895, 0.895), muddy=(0.50, 0.39, 0.26)):
    """Water beaten to spray: a soft ball, thin at its rim, lit by the sky from all sides."""
    m, nt, out = _mat_new(name)
    col = _dirt_color(nt, clean, muddy)
    mix, clear, body = nt.nodes.new('ShaderNodeMixShader'), nt.nodes.new('ShaderNodeBsdfTransparent'), nt.nodes.new('ShaderNodeMixShader')
    thru, lit = nt.nodes.new('ShaderNodeBsdfTranslucent'), nt.nodes.new('ShaderNodeBsdfDiffuse')
    nt.links.new(col, thru.inputs['Color'])
    nt.links.new(col, lit.inputs['Color'])
    body.inputs[0].default_value = 0.5
    nt.links.new(thru.outputs[0], body.inputs[1])
    nt.links.new(lit.outputs[0], body.inputs[2])
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.5
    rim = _m(nt, 'POWER', _m(nt, 'SUBTRACT', 1.0, lw.outputs['Facing']), 2.2)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 2.6
    nz.inputs['Detail'].default_value = 1.0                                  # every layer a ray crosses pays for this noise
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    torn = _ss(nt, 0.3, 0.75, nz.outputs['Fac'])
    nt.links.new(_m(nt, 'MULTIPLY', _m(nt, 'MULTIPLY', _inst(nt, 'RAIN_a'), rim), _m(nt, 'ADD', 0.35, torn), clamp=True), mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(body.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m


def _tongue(name, mat, col, nu=11, nv=21, seed=0):
    """A tongue of unbroken water: a wavy, ragged ribbon 1 wide (Y) and 1 long (Z), facing X; thrown, it flies end first."""
    rng = np.random.default_rng(seed)
    V, F = [], []
    for j in range(nv):
        v = j / (nv - 1)
        wide = (0.35 + 0.65 * math.sin(math.pi * min(1.0, 0.15 + v * 0.95)) ** 0.7) * (1.0 + 0.10 * math.sin(9.0 * v + seed))
        for i in range(nu):
            u = i / (nu - 1) - 0.5
            V.append((0.06 * math.sin(6.0 * v + 2.5 * u) + 0.035 * math.sin(11.0 * u + 4.0 * v) + 0.006 * rng.uniform(-1, 1), u * wide, v - 0.5))
    for j in range(nv - 1):
        for i in range(nu - 1):
            F.append((j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i))
    return _proto(name, V, F, mat, col)


def _mat_sheet(name):
    """Unbroken muddy water in the air: brown, shining with the sky, torn open where it is thin."""
    m, nt, out = _mat_new(name)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Base Color'].default_value = (0.175, 0.122, 0.072, 1.0)
    b.inputs['Roughness'].default_value = 0.22
    b.inputs['Transmission Weight'].default_value = 0.25
    b.inputs['Specular IOR Level'].default_value = 0.25
    b.inputs['IOR'].default_value = 1.333
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 4.5
    nz.inputs['Detail'].default_value = 4.0
    nz.inputs['Roughness'].default_value = 0.6
    oi = nt.nodes.new('ShaderNodeObjectInfo')                               # every tongue torn its own way
    nt.links.new(_vm(nt, 'ADD', tc.outputs['Object'], _vm(nt, 'SCALE', (3.1, 7.7, 5.3), scale=oi.outputs['Random'])), nz.inputs['Vector'])
    g = _sep(nt, tc.outputs['Object'])
    rim = _m(nt, 'MULTIPLY', _ss(nt, 0.5, 0.3, _m(nt, 'ABSOLUTE', g[1])), _ss(nt, 0.5, 0.25, _m(nt, 'ABSOLUTE', g[2])))
    holes = _ss(nt, 0.40, 0.60, _m(nt, 'MULTIPLY', nz.outputs['Fac'], _m(nt, 'ADD', 0.5, _m(nt, 'MULTIPLY', rim, 0.8))))
    mix, clear = nt.nodes.new('ShaderNodeMixShader'), nt.nodes.new('ShaderNodeBsdfTransparent')
    nt.links.new(_m(nt, 'MULTIPLY', holes, _inst(nt, 'RAIN_a'), clamp=True), mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(b.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m


# ==================================================================================================================
# 1. the rain veil
def _profile(C):
    """How dense the rain is at each metre of the route (1 = steady)."""
    n = int(C.length) + 60
    s = np.arange(n, dtype=float)
    rho = np.ones(n)
    for s0, s1, left, right in W.ROOMS:
        closed = sum(any(k in side.lower() for k in ("tunnel", "tall", "plantation", "wall")) for side in (left, right))
        if closed == 2:
            rho *= 1.0 - (1.0 - VEIL_TUNNEL) * np.clip(np.minimum(s - s0, s1 - s) / 8.0, 0.0, 1.0)
    for s0, s1, f, _ in VEIL_ZONES:
        soft = 3.0 if f < 1.0 else 9.0
        rho *= 1.0 + (f - 1.0) * np.clip(np.minimum(s - s0, s1 - s) / soft, 0.0, 1.0)
    return rho


def _veil(run, C, col):
    rng = np.random.default_rng([SEED, 1])
    x0, x1, wy, hz = VEIL_BOX
    lam = 4.1 * RAIN_MM_H ** -0.21
    vol = (x1 - x0) * wy * hz
    n = int(min(VEIL_MAX, 8000.0 / lam * math.exp(-lam * VEIL_D_MIN) * vol))
    p0 = np.column_stack([rng.uniform(x0, x1, n), rng.uniform(-wy / 2, wy / 2, n), rng.uniform(0.0, hz, n)])
    dia = VEIL_D_MIN + rng.exponential(1.0 / lam, n)                       # mm
    fall = 9.65 - 10.3 * np.exp(-0.6 * dia)                                # m/s
    osc = np.sqrt(8.0 * 0.072 / (1000.0 * (0.5e-3 * dia) ** 3)) / (2.0 * math.pi)   # Hz: a falling drop wobbles (Rayleigh's first mode,
                                                                           # 120 Hz at 2 mm, 250 Hz at 1.25 mm): its glint comes and goes
    rho = _profile(C)
    car = bpy.data.objects["RIG_car"]
    ob = _points("RAIN_veil", p0, dict(fall=fall, d=dia * 1e-3 * VEIL_SIZE, u=rng.uniform(0, 1, n), u2=rng.uniform(0, 1, n), osc=osc), col, parent=car)
    prof = _points("RAIN_profile", np.column_stack([np.arange(len(rho)), np.zeros(len(rho)), np.zeros(len(rho))]), dict(rho=rho), col)
    prof.hide_render = prof.hide_viewport = True
    stick = _stick("RAIN_veil_stick", _mat_streak("RAIN_veil_water"), col)

    ng, gi, go = _gn("RAIN_veil_nodes")
    tm = ng.nodes.new('GeometryNodeInputSceneTime')
    fref = _m(ng, 'ROUND', tm.outputs['Frame'])
    ts = _m(ng, 'DIVIDE', _m(ng, 'SUBTRACT', fref, 1.0), FPS)              # the frame's own second, for the whole exposure
    frames = np.arange(0, W.FRAMES + 3)
    s_car = _held_value(ng, "RAIN car s", frames, run.at_frame(run.s, frames))
    v_car = _held_value(ng, "RAIN car speed", frames, run.at_frame(run.speed, frames))
    v_side = _held_value(ng, "RAIN car sideways speed", frames, run.at_frame(run.speed * np.sin(run.slip), frames))
    y_side = _held_value(ng, "RAIN car sideways way", frames, run.at_frame(run.side, frames))
    shut = ng.nodes.new('ShaderNodeValue')                                 # the scene's shutter, read without Python
    shut.label = "RAIN shutter"
    sc = bpy.context.scene
    shut.outputs[0].default_value = sc.render.motion_blur_shutter
    drv = shut.outputs[0].driver_add('default_value').driver
    drv.type = 'AVERAGE'
    var = drv.variables.new()
    var.type = 'SINGLE_PROP'
    var.targets[0].id_type = 'SCENE'
    var.targets[0].id = sc
    var.targets[0].data_path = 'render.motion_blur_shutter'
    expo = _m(ng, 'DIVIDE', shut.outputs[0], FPS)
    posn = ng.nodes.new('GeometryNodeInputPosition').outputs['Position']
    p = _sep(ng, posn)
    fallv, dv, u, u2 = _attr(ng, 'fall'), _attr(ng, 'd'), _attr(ng, 'u'), _attr(ng, 'u2')

    own_y = _m(ng, 'MULTIPLY', _m(ng, 'SUBTRACT', _m(ng, 'FRACT', _m(ng, 'ADD', _m(ng, 'MULTIPLY', u, 7.31), _m(ng, 'MULTIPLY', u2, 3.17))), 0.5), 2.0 * VEIL_GUSTY[0])
    own_z = _m(ng, 'MULTIPLY', _m(ng, 'SUBTRACT', _m(ng, 'FRACT', _m(ng, 'ADD', _m(ng, 'MULTIPLY', u, 3.71), _m(ng, 'MULTIPLY', u2, 9.13))), 0.5), 2.0 * VEIL_GUSTY[1])
    x = _m(ng, 'WRAP', _m(ng, 'SUBTRACT', p[0], s_car), x1, x0)
    y = _m(ng, 'WRAP', _m(ng, 'ADD', _m(ng, 'ADD', p[1], y_side), _m(ng, 'MULTIPLY', ts, _m(ng, 'ADD', own_y, VEIL_WIND[0]))), wy / 2, -wy / 2)
    z = _m(ng, 'WRAP', _m(ng, 'SUBTRACT', p[2], _m(ng, 'MULTIPLY', ts, _m(ng, 'SUBTRACT', _m(ng, 'SUBTRACT', fallv, own_z), VEIL_WIND[1]))), hz, 0.0)
    # the air the car pushes ahead of its glass: near it the drops are slowed and lifted (streaks of uneven length)
    near = _m(ng, 'SUBTRACT', 1.0, _ss(ng, 1.2, 3.6, x))
    slow = _m(ng, 'MULTIPLY', _m(ng, 'SUBTRACT', 1.0, _m(ng, 'MULTIPLY', near, 0.35)), _m(ng, 'ADD', 0.78, _m(ng, 'MULTIPLY', u2, 0.44)))
    splay = _m(ng, 'MULTIPLY', _m(ng, 'MULTIPLY', near, _m(ng, 'MULTIPLY', v_car, VEIL_SPLAY)), _m(ng, 'MULTIPLY', y, 1.0 / 0.9, clamp=False))
    splay = _m(ng, 'MAXIMUM', _m(ng, 'MINIMUM', splay, _m(ng, 'MULTIPLY', v_car, VEIL_SPLAY)), _m(ng, 'MULTIPLY', v_car, -VEIL_SPLAY))
    way = _vm(ng, 'SCALE', _xyz(ng, _m(ng, 'MULTIPLY', v_car, -1.0), _m(ng, 'ADD', _m(ng, 'ADD', v_side, VEIL_WIND[0]), _m(ng, 'ADD', own_y, splay)),
                                 _m(ng, 'ADD', _m(ng, 'ADD', _m(ng, 'MULTIPLY', fallv, -1.0), own_z), _m(ng, 'MULTIPLY', near, _m(ng, 'MULTIPLY', v_car, 0.16)))),
              scale=_m(ng, 'MULTIPLY', expo, slow))
    wv = _sep(ng, way)
    xe, ze = _m(ng, 'ADD', x, wv[0]), _m(ng, 'ADD', z, wv[2])              # where the streak ends: nearer the car
    # what the lens can see through the screen, and never inside the car: in front of the glass's plane, above the bonnet
    cam = W.LENS_POS
    ahead = _m(ng, 'SUBTRACT', x, cam[0])
    seen = _m(ng, 'LESS_THAN', _m(ng, 'ABSOLUTE', _m(ng, 'SUBTRACT', y, cam[1])), _m(ng, 'ADD', 0.75, _m(ng, 'MULTIPLY', ahead, 0.60)))
    seen = _m(ng, 'MULTIPLY', seen, _m(ng, 'LESS_THAN', z, _m(ng, 'ADD', cam[2] + 0.22, _m(ng, 'MULTIPLY', ahead, 0.27))))
    seen = _m(ng, 'MULTIPLY', seen, _m(ng, 'GREATER_THAN', z, _m(ng, 'SUBTRACT', cam[2] - 0.05, _m(ng, 'MULTIPLY', ahead, 0.25))))

    gk = (cam[2] - W.GLASS_BASE[1]) / (W.GLASS_BASE[0] - cam[0])
    glass_x = _m(ng, 'SUBTRACT', W.GLASS_BASE[0] + 0.10, _m(ng, 'MULTIPLY', _m(ng, 'SUBTRACT', _m(ng, 'MINIMUM', ze, z), W.GLASS_BASE[1]),
                                                           (W.GLASS_BASE[0] - W.GLASS_TOP[0]) / (W.GLASS_TOP[1] - W.GLASS_BASE[1])))
    seen = _m(ng, 'MULTIPLY', seen, _m(ng, 'GREATER_THAN', xe, glass_x))
    over = _m(ng, 'MAXIMUM', _m(ng, 'GREATER_THAN', xe, 2.08), _m(ng, 'GREATER_THAN', _m(ng, 'MINIMUM', ze, z), _m(ng, 'SUBTRACT', cam[2] + cam[0] * gk - 0.02, _m(ng, 'MULTIPLY', xe, gk))))
    seen = _m(ng, 'MULTIPLY', seen, over)
    # the rain's density where the drop is on the route
    si = ng.nodes.new('GeometryNodeSampleIndex')
    si.data_type, si.domain, si.clamp = 'FLOAT', 'POINT', True
    oi = ng.nodes.new('GeometryNodeObjectInfo')
    oi.inputs['Object'].default_value = prof
    ng.links.new(oi.outputs['Geometry'], si.inputs['Geometry'])
    ng.links.new(_attr(ng, 'rho'), si.inputs['Value'])
    ng.links.new(_m(ng, 'ROUND', _m(ng, 'ADD', s_car, x)), si.inputs['Index'])
    kept = _m(ng, 'ADD', VEIL_NEAR[2], _m(ng, 'MULTIPLY', _ss(ng, VEIL_NEAR[0], VEIL_NEAR[1], x), 1.0 - VEIL_NEAR[2]))   # the car's own air
    shown = _m(ng, 'LESS_THAN', _m(ng, 'MULTIPLY', u, 1.75), _m(ng, 'MULTIPLY', si.outputs['Value'], kept))
    gone = _m(ng, 'SUBTRACT', 1.0, _m(ng, 'MULTIPLY', seen, shown))
    length = _vm(ng, 'LENGTH', way)
    a = _m(ng, 'MINIMUM', _m(ng, 'MULTIPLY', _m(ng, 'DIVIDE', dv, _m(ng, 'MAXIMUM', length, 0.02)), VEIL_GAIN), VEIL_A_MAX)
    cut = ng.nodes.new('GeometryNodeDeleteGeometry')
    cut.domain = 'POINT'
    ng.links.new(gi.outputs['Geometry'], cut.inputs['Geometry'])
    ng.links.new(gone, cut.inputs['Selection'])
    geo = _store(ng, cut.outputs['Geometry'], 'RAIN_a', a)
    geo = _store(ng, geo, 'RAIN_k', _m(ng, 'MULTIPLY', _attr(ng, 'osc'), expo))     # how often the drop's glint comes and goes along its streak
    geo = _store(ng, geo, 'RAIN_ph', u2)
    put = ng.nodes.new('GeometryNodeSetPosition')
    ng.links.new(geo, put.inputs['Geometry'])
    ng.links.new(_xyz(ng, x, y, z), put.inputs['Position'])
    so = ng.nodes.new('GeometryNodeObjectInfo')
    so.inputs['Object'].default_value = stick
    so.inputs['As Instance'].default_value = True
    io = ng.nodes.new('GeometryNodeInstanceOnPoints')
    ng.links.new(put.outputs['Geometry'], io.inputs['Points'])
    ng.links.new(so.outputs['Geometry'], io.inputs['Instance'])
    al = ng.nodes.new('FunctionNodeAlignRotationToVector')
    al.axis = 'Z'
    ng.links.new(way, al.inputs['Vector'])
    ng.links.new(al.outputs['Rotation'], io.inputs['Rotation'])
    ng.links.new(_xyz(ng, dv, dv, length), io.inputs['Scale'])
    ng.links.new(io.outputs['Instances'], go.inputs['Geometry'])
    _hold(ng)
    md = ob.modifiers.new('RAIN_veil', 'NODES')
    md.node_group = ng
    ob["RAIN_count"] = n
    return ob


# ==================================================================================================================
# 2. the far rain: shells round the car
def _ground_image(C):
    """The course's ground as a packed picture of heights (red = metres), so that a shell knows where the land is."""
    x0, x1, y0, y1, nx, ny = FAR_GROUND
    xs = x0 + (np.arange(nx) + 0.5) * (x1 - x0) / nx
    ys = y0 + (np.arange(ny) + 0.5) * (y1 - y0) / ny
    X, Y = np.meshgrid(xs, ys)
    H = np.asarray(C.height(np.column_stack([X.ravel(), Y.ravel()])), float)
    H = np.where(np.isfinite(H), H, float(np.nanmean(H)))
    img = bpy.data.images.new("RAIN_ground", nx, ny, alpha=False, float_buffer=True, is_data=True)
    px = np.ones((ny * nx, 4), np.float32)
    px[:, 0] = px[:, 1] = px[:, 2] = H
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def _closed(words):

    w = words.lower()
    if any(k in w for k in ("tunnel", "tall", "plantation", "wall", "dark")):
        return 1.0
    if any(k in w for k in ("open", "clear-cut", "heath", "felled", "light", "bright", "birch")):
        return 0.0
    return 0.5


def _air_image(C):
    """Where the mist is thicker, as a packed picture over the same ground as RAIN_ground (red = the share, 1 at the road
    in the open): more inside a closed wood (the rooms' own names, the side of the road the point lies on) and where the
    land lies lower than the land round it. Made from the course and world.ROOMS: nothing is typed."""
    x0, x1, y0, y1 = FAR_GROUND[:4]
    nx, ny = max(8, int(round((x1 - x0) / FAR_PLACE_M))), max(8, int(round((y1 - y0) / FAR_PLACE_M)))
    xs = x0 + (np.arange(nx) + 0.5) * (x1 - x0) / nx
    ys = y0 + (np.arange(ny) + 0.5) * (y1 - y0) / ny
    X, Y = np.meshgrid(xs, ys)
    xy = np.column_stack([X.ravel(), Y.ravel()])
    H = np.asarray(C.height(xy), float)
    H = np.where(np.isfinite(H), H, float(np.nanmean(H))).reshape(ny, nx)

    def blur(a, r):                                                          # a box mean, twice: cheap and smooth enough
        r = max(1, int(round(r)))
        k = np.ones(2 * r + 1) / (2 * r + 1)
        for _ in range(2):
            a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode='edge'), k, mode='valid'), 0, a)
            a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode='edge'), k, mode='valid'), 1, a)
        return a
    hollow = np.clip((blur(H, FAR_HOLLOW_ROUND / FAR_PLACE_M / 2.0) - H) / FAR_HOLLOW_M, 0.0, 1.0)
    s, d = C.locate(xy)
    s, d = np.asarray(s, float).ravel(), np.asarray(d, float).ravel()
    left, right = np.full(len(s), 0.5), np.full(len(s), 0.5)
    for s0, s1, lw, rw in W.ROOMS:
        on = (s >= s0) & (s < s1)
        left[on], right[on] = _closed(lw), _closed(rw)
    to_left = np.clip(d / 12.0 + 0.5, 0.0, 1.0)                              # over the road itself: both sides count
    wood = right + (left - right) * to_left
    room = left * right                                                      # a strip of sky is all the mist has only where BOTH sides of the road are closed (a wall on one side leaves it the open side's sky)
    far = np.clip((np.abs(d) - 70.0) / 110.0, 0.0, 1.0)                      # away from the road the rooms say nothing: plain forest
    wood = (wood + (0.5 - wood) * far).reshape(ny, nx)
    shade = (room * (1.0 - 0.5 * far)).reshape(ny, nx)                       # the light's field: the land beyond an open room stays open, beyond a closed one half closed
    share = blur(1.0 + FAR_WOOD * wood + FAR_HOLLOW * hollow, 1.5)
    img = bpy.data.images.new("RAIN_air", nx, ny, alpha=False, float_buffer=True, is_data=True)
    px = np.ones((ny * nx, 4), np.float32)
    px[:, 0] = px[:, 1] = px[:, 2] = share.ravel()
    cu = np.clip((blur(wood, 1.5) - FAR_NEAR_ROOM[0]) / (FAR_NEAR_ROOM[1] - FAR_NEAR_ROOM[0]), 0.0, 1.0)
    closed = cu * cu * (3.0 - 2.0 * cu)                                      # blue: 1 inside a closed room, 0 on open ground (where the mist begins further off)
    px[:, 2] = closed.ravel()
    print("RAIN air: closed rooms (the near mist stays) on %.0f %% of the place's picture" % (100.0 * float(closed.mean())))
    if FAR_SHADE > 0.0:                                                      # green: how much of the open land's light the mist has here
        lit = 1.0 - FAR_SHADE * np.clip(blur(shade, 1.5), 0.0, 1.0)
        px[:, 1] = lit.ravel()
        print("RAIN air: the light on the mist under the wood %.2f .. %.2f (mean %.2f) of the open land's" % (lit.min(), lit.max(), lit.mean()))
    img.pixels.foreach_set(px.ravel())
    img.pack()
    print("RAIN air: the place's share %.2f .. %.2f (mean %.2f) on %d x %d" % (share.min(), share.max(), share.mean(), nx, ny))
    return img


def _car_room(run):
    """Per frame: 1 while the car itself is inside a closed room (both sides of the road closed, world.ROOMS), easing to 0
    over FAR_CAR_EASE metres of road before its start and past its end. From the data's station of the car, as _veil has it.
    Returns the frames that need a key (where the value changes, and the ends of each level stretch) and their values."""
    frames = np.arange(0, W.FRAMES + 3)
    s = np.asarray(run.at_frame(run.s, frames), float)
    w = np.zeros(len(s))
    for s0, s1, lw, rw in W.ROOMS:
        if _closed(lw) * _closed(rw) < 0.99:
            continue
        u = np.clip(np.minimum(s - (s0 - FAR_CAR_EASE), (s1 + FAR_CAR_EASE) - s) / FAR_CAR_EASE, 0.0, 1.0)
        w = np.maximum(w, u * u * (3.0 - 2.0 * u))
    keep = np.ones(len(w), bool)
    keep[1:-1] = (np.abs(w[1:-1] - w[:-2]) > 1e-9) | (np.abs(w[1:-1] - w[2:]) > 1e-9)
    inside = [int(f) for f in frames[w > 0.999]]
    print("RAIN air: the car is inside a closed room on %d frame(s)%s; the near mist is by place on %d" % (
        len(inside), (" (first %d, last %d)" % (inside[0], inside[-1])) if inside else "", int(np.sum(w < 0.001))))
    return frames[keep], w[keep]


def _keyed_linear(nt, label, frames, values):
    """A node value keyed at these frames, straight lines between (a keyed number: nothing is computed at render time)."""
    node = nt.nodes.new('ShaderNodeValue')
    node.label = node.name = label
    sock = node.outputs[0]
    for f, v in zip(frames, values):
        sock.default_value = float(v)
        sock.keyframe_insert('default_value', frame=float(f))
    act = nt.animation_data.action
    curves = []
    for layer in getattr(act, 'layers', ()):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', ()):
                curves += list(bag.fcurves)
    if not curves:
        curves = list(getattr(act, 'fcurves', ()))
    for fc in curves:
        if label in fc.data_path:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            fc.update()
    return sock


def _far(col, C, run=None):
    car = bpy.data.objects["RIG_car"]
    made = []
    ground = _ground_image(C)
    place = _air_image(C)
    x0, x1, y0, y1 = FAR_GROUND[:4]
    room_keys = _car_room(run) if run is not None else None
    for k, (R, d0, d1) in enumerate(FAR_SHELLS):
        x = np.linspace(d0, d1, 65)                                          # of this slab of air, in the open: sigma x the metres of
        u = np.clip((x - FAR_NEAR[0]) / (FAR_NEAR[1] - FAR_NEAR[0]), 0.0, 1.0)   # it that count (the mist thins towards the camera)
        tau = FAR_SIGMA * float(np.mean(u * u * (3.0 - 2.0 * u))) * (d1 - d0)
        uo = np.clip((x - FAR_NEAR_OPEN[0]) / (FAR_NEAR_OPEN[1] - FAR_NEAR_OPEN[0]), 0.0, 1.0)   # the same slab over open ground
        tau_open = FAR_SIGMA * float(np.mean(uo * uo * (3.0 - 2.0 * uo))) * (d1 - d0)
        print("RAIN far %2d: %4.0f to %4.0f m, depth in a closed room %.4f, on open ground %.4f" % (k, d0, d1, tau, tau_open))
        m, nt, out = _mat_new("RAIN_far_%d" % k)
        # What the rain in that depth of air sends on is the light of the sky above it. The sheet takes it from the sky itself:
        # a sharp mirror whose normal is turned so that the ray that meets it goes on steeply upward (a little back towards
        # the viewer, the side a mirror can send it to). No colour is copied from the world: whatever sky the look sets, an
        # HDRI or one colour, the far rain has its light, and under a closed canopy it is as dim as the wood.
        mix, clear = nt.nodes.new('ShaderNodeMixShader'), nt.nodes.new('ShaderNodeBsdfTransparent')
        air = nt.nodes.new('ShaderNodeBsdfAnisotropic')
        air.inputs['Roughness'].default_value = 0.0
        air.inputs['Color'].default_value = (*[c * FAR_SKY_SHARE for c in FAR_COLOR], 1.0)
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        view = geo.outputs['Incoming']
        flat = _vm(nt, 'MULTIPLY', view, (1.0, 1.0, 0.0))
        upward = _vm(nt, 'NORMALIZE', _vm(nt, 'ADD', _vm(nt, 'SCALE', _vm(nt, 'NORMALIZE', flat), scale=0.42), (0.0, 0.0, 1.0)))
        nt.links.new(_vm(nt, 'NORMALIZE', _vm(nt, 'ADD', upward, view)), air.inputs['Normal'])
        tc = nt.nodes.new('ShaderNodeTexCoord')
        o = _sep(nt, tc.outputs['Object'])
        elev = _m(nt, 'DIVIDE', o[2], R)
        high = _m(nt, 'SUBTRACT', 1.0, _ss(nt, 0.16, 0.42, elev))      # the sky itself is not veiled
        nz = nt.nodes.new('ShaderNodeTexNoise')                              # rain comes in curtains: uneven, falling
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (2.4 / R, 2.4 / R, 0.5 / R)
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
        nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
        nz.inputs['Scale'].default_value = 1.0
        nz.inputs['Detail'].default_value = 2.0
        _drift(mp.inputs['Location'], 2, 0.5 * 4.0 / R)
        curt = _m(nt, 'ADD', 0.72, _m(nt, 'MULTIPLY', nz.outputs['Fac'], 0.56))
        wp = _sep(nt, geo.outputs['Position'])                              # the land under this point of the shell
        it = nt.nodes.new('ShaderNodeTexImage')
        it.image, it.extension, it.interpolation = ground, 'EXTEND', 'Linear'
        uv = _xyz(nt, _m(nt, 'DIVIDE', _m(nt, 'SUBTRACT', wp[0], x0), x1 - x0), _m(nt, 'DIVIDE', _m(nt, 'SUBTRACT', wp[1], y0), y1 - y0), 0.0)
        nt.links.new(uv, it.inputs['Vector'])
        up = _m(nt, 'SUBTRACT', wp[2], it.outputs['Color'])                 # metres above the land
        above = _ss(nt, 0.03, FAR_GROUND_FADE, up)
        # how much air this slab holds HERE: more in a closed wood and in a hollow (the place's picture), less above the
        # crowns' underside; what it lets through falls off as light does in air, exp(-tau)
        pl = nt.nodes.new('ShaderNodeTexImage')
        pl.image, pl.extension, pl.interpolation = place, 'EXTEND', 'Linear'
        nt.links.new(uv, pl.inputs['Vector'])
        low = _m(nt, 'SUBTRACT', 1.0, _m(nt, 'MULTIPLY', _ss(nt, FAR_LOW[0], FAR_LOW[1], up), 1.0 - FAR_LOW[2]))
        ps = _sep(nt, pl.outputs['Color'])
        share_here = ps[0]
        tau_here = tau
        if tau - tau_open > 1e-9:                                            # by place: the closed room's depth where the shell's point lies in a
            room = ps[2]                                                     # closed room, or while the car itself is inside one; else the open ground's
            if room_keys is not None:
                room = _m(nt, 'MAXIMUM', room, _keyed_linear(nt, "RAIN car room", *room_keys))
            tau_here = _m(nt, 'ADD', tau_open, _m(nt, 'MULTIPLY', room, tau - tau_open, clamp=True))
        if FAR_SHADE > 0.0:                                                  # between the walls of a wood the mist has a strip of sky for its light
            under = _m(nt, 'SUBTRACT', 1.0, _ss(nt, FAR_SHADE_UP[0], FAR_SHADE_UP[1], up))
            lit = _m(nt, 'SUBTRACT', 1.0, _m(nt, 'MULTIPLY', _m(nt, 'SUBTRACT', 1.0, ps[1]), under))
            nt.links.new(_xyz(nt, *[_m(nt, 'MULTIPLY', lit, c * FAR_SKY_SHARE) for c in FAR_COLOR]), air.inputs['Color'])
        here = _m(nt, 'MULTIPLY', _m(nt, 'MULTIPLY', _m(nt, 'MULTIPLY', share_here, low), curt), _m(nt, 'MULTIPLY', tau_here, -1.0))
        alpha = _m(nt, 'SUBTRACT', 1.0, _m(nt, 'EXPONENT', here))
        nt.links.new(_m(nt, 'MULTIPLY', _m(nt, 'MULTIPLY', high, above), alpha, clamp=True), mix.inputs[0])
        nt.links.new(clear.outputs[0], mix.inputs[1])
        nt.links.new(air.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs['Surface'])
        seg, rows = 56, 5
        zs = [-0.10 * R - 8.0, 0.0, 0.14 * R, 0.30 * R, 0.46 * R]
        V = [(R * math.cos(an), R * math.sin(an), z) for z in zs for an in (-2.5 + 5.0 * i / seg for i in range(seg + 1))]
        F = [(r * (seg + 1) + i, r * (seg + 1) + i + 1, (r + 1) * (seg + 1) + i + 1, (r + 1) * (seg + 1) + i) for r in range(rows - 1) for i in range(seg)]
        me = bpy.data.meshes.new("RAIN_far_%d" % k)
        me.from_pydata(V, [], F)
        me.update()
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.materials.append(m)
        ob = bpy.data.objects.new("RAIN_far_%d" % k, me)
        ob.parent = car
        made.append(_link(ob, col, 'far'))
        ob.visible_glossy = True                # the wet road and the visor mirror the far rain too (its own ray upward meets no other shell)
    return made


# ==================================================================================================================
# 3. what the wheels throw: spray, the ford's bow wave, mud
def _births(run, rate_per_s, rng):
    """Rows and seconds of births for a rate (per second) given at every row of the data."""
    lam = np.clip(rate_per_s, 0.0, None) / run.rate
    k = rng.poisson(lam)
    idx = np.repeat(np.arange(run.n), k)
    return idx, run.t[idx] + rng.uniform(0.0, 1.0 / run.rate, len(idx))


def _from_wheel(run, idx, off, vloc):
    """World place and velocity of things born at the car's rows idx, at `off` in the car frame, thrown with vloc (car frame)."""
    R = run.R[idx]
    return run.pos[idx] + np.einsum('nij,nj->ni', R, off), np.einsum('nij,nj->ni', R, vloc)


def _wheel_spray(run, C, col, trees, wet=True):
    rng = np.random.default_rng([SEED, 3])
    made = []
    live = (run.t >= -0.02) & (run.t <= W.SECONDS + 0.05)
    for w, nm, side in ((0, "L", 1.0), (1, "R", -1.0)):
        wx, wy = W.WHEELS[W.WHEEL_ORDER[w]]
        drops, puffs = _Bag(), _Bag()
        v, s = run.speed, run.s
        depth = np.clip(run.water[:, w], 0.0, 0.03)
        heavy = 1.0 + (SPRAY_RIGHT_PUDDLE[2] - 1.0) * ((s > SPRAY_RIGHT_PUDDLE[0]) & (s < SPRAY_RIGHT_PUDDLE[1])) * (side < 0)
        deep = np.clip(depth / 0.010, 0.0, 2.2) * (depth > 0.002)
        dirt = _dirt_at(s)
        # (a) standing water squeezed out sideways by the tyre: a fan of ligaments and drops, outward, forward and up
        idx, tb = _births(run, live * SPRAY_DROPS * deep * heavy * v / 30.0, rng)
        n = len(idx)
        if n:
            vv = v[idx]
            off = np.column_stack([wx + rng.uniform(-0.1, 0.3, n), wy + side * rng.uniform(0.08, 0.16, n), rng.uniform(0.01, 0.08, n)])
            up = rng.uniform(0.10, 0.42, n) * (0.75 + 0.5 * deep[idx] / 2.2)
            vloc = np.column_stack([vv * rng.uniform(0.72, 1.2, n), side * vv * rng.uniform(0.04, 0.36, n), vv * up])
            p0, v0 = _from_wheel(run, idx, off, vloc)
            k = rng.uniform(1.0, 2.6, n)
            size = DROP_GAIN * rng.uniform(0.0016, 0.0062, n) * rng.uniform(0.6, 1.4, n)
            life = _lives(run, C, p0, v0, tb, k, 1.6)
            drops.add(p0, v0, t0=tb, life=life, size=size, k=k, dirt=np.clip(dirt[idx] + rng.uniform(-0.08, 0.08, n), 0, 1),
                      alpha=rng.uniform(0.35, 0.8, n),
                      aspect=np.where(rng.uniform(0, 1, n) < 0.22, rng.uniform(3.0, 9.0, n), rng.uniform(1.0, 2.6, n)))
        # (b) the same water beaten to mist, and the thin film of the plain wet road: low puffs that hang and swell
        rate = live * (SPRAY_PUFFS * deep * heavy + SPRAY_FILM * (1.0 if wet else 0.0)) * v / 30.0
        idx, tb = _births(run, rate, rng)
        n = len(idx)
        if n:
            vv, dp = v[idx], deep[idx]
            off = np.column_stack([wx + rng.uniform(-0.35, 0.15, n), wy + side * rng.uniform(0.05, 0.2, n), rng.uniform(0.05, 0.3, n)])
            vloc = np.column_stack([vv * rng.uniform(0.15, 0.7 + 0.65 * (dp > 0), n), side * vv * rng.uniform(0.03, 0.22 + 0.12 * (dp > 0), n), vv * rng.uniform(0.02, 0.07 + 0.33 * (dp > 0), n)])
            p0, v0 = _from_wheel(run, idx, off, vloc)
            k = rng.uniform(5.0, 9.0, n) - 1.6 * (dp > 0)                      # beaten out of standing water it is coarser and flies further
            life = _lives(run, C, p0, v0, tb, k, rng.uniform(0.45, 1.0, n))
            puffs.add(p0, v0, t0=tb, life=life, size=rng.uniform(0.12, 0.3, n) * (1.0 + 0.5 * (dp > 0)), k=k,
                      dirt=np.clip(dirt[idx] + rng.uniform(-0.08, 0.08, n), 0, 1), alpha=rng.uniform(0.05, 0.11, n) * (1.0 + 3.3 * (dp > 0)),
                      grow=rng.uniform(3.0, 6.5, n))

        jet = live * deep * heavy * v / 30.0 * (run.water[:, w] < SPRAY_JET_DEEPEST)
        for kind, per_s in (("drops", SPRAY_JET), ("puffs", SPRAY_JET_PUFFS)):
            idx, tb = _births(run, per_s * jet, rng)
            n = len(idx)
            if not n:
                continue
            vv, dp = v[idx], deep[idx]
            off = np.column_stack([wx + rng.uniform(0.12, 0.42, n), wy + side * rng.uniform(0.08, 0.2, n), rng.uniform(0.02, 0.12, n)])
            gust = rng.uniform(0.75, 1.15, n)                                    # it leaves in bursts: one burst's water shares its speed
            vloc = np.column_stack([vv * gust * rng.uniform(1.6, 1.68, n) * rng.uniform(0.78, 1.14, n), side * vv * rng.uniform(0.02, 0.3, n),
                                    vv * rng.uniform(0.05, 0.3, n) * (0.8 + 0.4 * dp / 2.2)])
            p0, v0 = _from_wheel(run, idx, off, vloc)
            if kind == "drops":
                k = rng.uniform(1.2, 3.0, n)
                life = _lives(run, C, p0, v0, tb, k, 1.4)
                drops.add(p0, v0, t0=tb, life=life, size=DROP_GAIN * rng.uniform(0.0016, 0.0068, n) * rng.uniform(0.6, 1.5, n), k=k,
                          dirt=np.clip(dirt[idx] + rng.uniform(-0.08, 0.08, n), 0, 1), alpha=rng.uniform(0.35, 0.8, n),
                          aspect=np.where(rng.uniform(0, 1, n) < 0.34, rng.uniform(3.0, 9.0, n), rng.uniform(1.0, 2.6, n)))
            else:
                k = rng.uniform(2.2, 4.2, n)
                life = _lives(run, C, p0, v0, tb, k, rng.uniform(0.4, 0.9, n))
                puffs.add(p0, v0, t0=tb, life=life, size=rng.uniform(0.1, 0.26, n), k=k, dirt=np.clip(dirt[idx] + rng.uniform(-0.08, 0.08, n), 0, 1),
                          alpha=rng.uniform(0.12, 0.32, n), grow=rng.uniform(3.0, 6.5, n))
        made.append(_thrown_object("RAIN_spray_%s" % nm, drops, trees['drop'], col))
        made.append(_thrown_object("RAIN_spray_%s_mist" % nm, puffs, trees['puff'], col))
    return made


def _wave_time(run, C):
    ev = run.events('wash')
    if ev:
        return float(ev[0]['t'])
    fords = [f for f in W.COURSE.get("features", ()) if f.get("kind") == "ford"]
    s_f = (fords[0]["s"] - 0.5 * fords[0]["size"][0] - W.WHEELBASE / 2) if fords else 720.0
    i = int(np.argmax(run.s >= s_f))
    return float(run.t[i]) if run.s[-1] >= s_f else None


def _bow_wave(run, C, col, trees):
    """The ford: the nose and both front wheels plough 5 cm of brown water at full speed. Two wings are thrown forward,
    up and outward; the air stops them and the car drives into them: over the bonnet, onto the glass, half a second."""
    rng = np.random.default_rng([SEED, 5])
    tw = _wave_time(run, C)
    made = []
    if tw is None:
        return made
    for w, nm, side in ((0, "L", 1.0), (1, "R", -1.0)):
        drops, puffs = _Bag(), _Bag()
        lift = 1.22 if side > 0 else 1.0
        for bag, n, is_puff in ((drops, WAVE_DROPS[w], False), (puffs, WAVE_PUFFS[w], True)):
            tb = tw + WAVE_SECONDS * rng.uniform(0, 1, n) ** 1.15 * (1.1 if side > 0 else 0.9)
            idx = run.row(tb)
            vv = run.speed[idx]
            nose = rng.uniform(0, 1, n) < 0.62                              # thrown by the nose, forward and up over the bonnet;
            sheet = rng.uniform(0, 1, n)                                    # the rest by the wheel, outward (0 at the wheel, 1 at the nose)
            off = np.where(nose[:, None],
                           np.column_stack([2.03 + rng.uniform(0, 0.12, n), side * (0.10 + 0.84 * sheet ** 0.8) + rng.normal(0, 0.03, n), rng.uniform(0.04, 0.36, n)]),
                           np.column_stack([1.30 + 0.72 * sheet + rng.normal(0, 0.04, n), side * (0.97 - 0.12 * sheet + np.abs(rng.normal(0, 0.03, n))), rng.uniform(0.03, 0.30, n)]))
            crest = np.sin(np.pi * np.clip((tb - tw) / (WAVE_SECONDS * 1.1), 0, 1)) ** 0.5       # the wing rises and falls
            up = lift * (0.15 + 0.31 * rng.uniform(0, 1, n) ** 1.4 * (0.5 + 0.5 * crest))
            fwd = np.where(nose, rng.uniform(1.02, 1.30, n), rng.uniform(0.90, 1.22, n))
            out = side * np.where(nose, rng.uniform(-0.03, 0.07, n) * (0.4 + sheet), rng.uniform(0.02, 0.22, n))
            # Water leaves as sheets that tear into strings: most drops belong to one of a few dozen shreds and share its
            # moment, its place on the wing and its throw, so the wing has curtains and gaps and is no even cloud of grains.
            nc = WAVE_SHREDS[w]
            c = rng.integers(0, nc, n)
            held = rng.uniform(0, 1, n) < (0.80 if is_puff else 0.72)
            thick = (0.30 + 1.45 * rng.uniform(0, 1, nc) ** 1.6)[c]         # (it was an even brown sheet over the glass): shreds, some thin, a few dense
            cs = [rng.uniform(0, 1, nc) for _ in range(5)]
            spread = rng.uniform(0.03, 0.16, nc)[c]
            fold = lambda x: np.clip(1.0 - np.abs(1.0 - np.abs(x)), 0, 1)   # turned back at the ends: clipping would stack drops in a row there
            mixin = lambda own, k, lo, hi: np.where(held, lo + (hi - lo) * fold(cs[k][c] + spread * rng.normal(0, 1, n)), own)
            tb = mixin(tb, 0, tw, tw + WAVE_SECONDS * (1.1 if side > 0 else 0.9))
            idx = run.row(tb)
            vv = run.speed[idx]
            up = mixin(up, 1, 0.13 * lift, 0.44 * lift)
            fwd = mixin(fwd, 2, 0.96, 1.28)
            out = side * mixin(side * out, 3, -0.02, 0.16)
            off[:, 1] = np.where(held & nose, side * (0.10 + 0.84 * fold(cs[4][c] + 0.5 * spread * rng.normal(0, 1, n))) + rng.normal(0, 0.02, n), off[:, 1])
            vloc = np.column_stack([vv * fwd, vv * out, vv * up])
            p0, v0 = _from_wheel(run, idx, off, vloc)
            if is_puff:
                k = rng.uniform(4.5, 8.0, n)
                life = _lives(run, C, p0, v0, tb, k, rng.uniform(0.35, 0.8, n))
                bag.add(p0, v0, t0=tb, life=life, size=rng.uniform(0.13, 0.40, n), k=k, dirt=rng.uniform(0.45, 0.85, n),
                        alpha=np.clip(rng.uniform(0.22, 0.52, n) * np.where(held, thick, 0.55) * 1.35, 0.04, 0.72), grow=rng.uniform(2.5, 5.0, n))
            else:
                k = rng.uniform(1.6, 4.2, n)
                big = rng.uniform(0, 1, n) < 0.16                           # torn sheets: thick ligaments among the drops
                size = DROP_GAIN * np.where(big, rng.uniform(0.004, 0.009, n), rng.uniform(0.0012, 0.0048, n) * rng.uniform(0.5, 1.2, n))
                life = _lives(run, C, p0, v0, tb, k, 1.3)
                bag.add(p0, v0, t0=tb, life=life, size=size, k=k, dirt=rng.uniform(0.6, 1.0, n), alpha=rng.uniform(0.45, 0.9, n),
                        aspect=np.where(big, rng.uniform(3.0, 11.0, n), rng.uniform(1.0, 3.2, n)))
        n = WAVE_SHEETS[w]
        if n and 'sheet' in trees:                                          # the unbroken root of the wing: tongues that tear as they rise
            sheets = _Bag()
            tb = tw + 0.75 * WAVE_SECONDS * rng.uniform(0, 1, n) ** 1.3
            idx = run.row(tb)
            vv = run.speed[idx]
            sheet = rng.uniform(0, 1, n)
            off = np.column_stack([2.04 + rng.uniform(0, 0.1, n), side * (0.12 + 0.82 * sheet ** 0.8), rng.uniform(0.05, 0.3, n)])
            vloc = np.column_stack([vv * rng.uniform(1.03, 1.24, n), vv * side * rng.uniform(-0.02, 0.07, n) * (0.4 + sheet), vv * lift * rng.uniform(0.15, 0.36, n)])
            p0, v0 = _from_wheel(run, idx, off, vloc)
            k = rng.uniform(2.2, 4.0, n)
            life = np.minimum(_lives(run, C, p0, v0, tb, k, 0.6), rng.uniform(0.16, 0.34, n))      # a tongue is drops after a third of a second
            sheets.add(p0, v0, t0=tb, life=life, size=rng.uniform(0.12, 0.32, n), k=k, dirt=0.8, alpha=rng.uniform(0.42, 0.78, n),
                       aspect=rng.uniform(1.6, 3.6, n), grow=rng.uniform(1.5, 3.2, n))
            made.append(_thrown_object("RAIN_wave_%s_sheet" % nm, sheets, trees['sheet'], col))
        made.append(_thrown_object("RAIN_wave_%s" % nm, drops, trees.get('wash', trees['drop']), col))
        made.append(_thrown_object("RAIN_wave_%s_mist" % nm, puffs, trees['puff'], col))
    return made


def _mud(run, C, col, trees):
    """Mud (and brown water) thrown by the front wheels while they run on mud or wet leaves: clods, not spray."""
    rng = np.random.default_rng([SEED, 7])
    kinds = list(getattr(C, 'kinds', []))
    soft = [i for i, nm in enumerate(kinds) if str(nm) in ("mud", "leaves", "dirt")]
    bag = _Bag()
    live = (run.t >= -0.02) & (run.t <= W.SECONDS + 0.05)
    for w, side in ((0, 1.0), (1, -1.0)):
        wx, wy = W.WHEELS[W.WHEEL_ORDER[w]]
        on = np.isin(np.rint(run.kind[:, w]).astype(int), soft) if soft else ((run.s > W.PLACES['mud'][0] - 2.0) & (run.s < W.PLACES['mud'][1] + 1.0))
        is_mud = (run.s > W.PLACES['mud'][0] - 6.0) & (run.s < W.PLACES['mud'][1] + 5.0)
        idx, tb = _births(run, live * on * MUD_CLODS * (0.4 + 0.6 * is_mud) * np.clip(run.speed / 14.0, 0.5, 1.6), rng)
        n = len(idx)
        if not n:
            continue
        vv = run.speed[idx]
        off = np.column_stack([wx + rng.uniform(-0.2, 0.3, n), wy + side * rng.uniform(0.05, 0.18, n), rng.uniform(0.02, 0.2, n)])
        vloc = np.column_stack([vv * rng.uniform(0.45, 1.12, n), side * vv * rng.uniform(0.05, 0.5, n), vv * rng.uniform(0.08, 0.5, n) ** 1.0])
        p0, v0 = _from_wheel(run, idx, off, vloc)
        k = rng.uniform(0.5, 1.4, n)
        clod = rng.uniform(0, 1, n) < 0.45
        size = np.where(clod, rng.uniform(0.010, 0.034, n), DROP_GAIN * rng.uniform(0.004, 0.010, n))
        life = _lives(run, C, p0, v0, tb, k, 1.5)
        bag.add(p0, v0, t0=tb, life=life, size=size, k=k, dirt=np.where(is_mud[idx], np.where(clod, rng.uniform(0.96, 1.0, n), rng.uniform(0.85, 1.0, n)), rng.uniform(0.45, 0.7, n)),   # a clod is earth, not water
                alpha=1.0, aspect=np.where(clod, rng.uniform(0.8, 1.7, n), rng.uniform(1.5, 5.0, n)))
    return [_thrown_object("RAIN_mud", bag, trees['clod'], col)]


# ==================================================================================================================
# 4. drips under the branches, and 5. crowns where water falls back
def _fall_time(h, k):
    """Seconds a drop with drag k needs to fall h metres from rest."""
    t = np.sqrt(2.0 * h / G)
    for _ in range(6):
        E = (1.0 - np.exp(-k * t)) / k
        f = G / k * (t - E) - h
        df = G / k * (1.0 - np.exp(-k * t))
        t = t - f / np.maximum(df, 1e-6)
    return t


def _drips(C, col, trees, reach=1e9):
    """reach: the last metre of the route a drip can still be seen from (the take ends inside the last spruce room)."""
    rng = np.random.default_rng([SEED, 9])
    bag = _Bag()
    rooms = [(a, min(b, reach)) for a, b in DRIP_ROOMS if a + 10.0 < reach] or list(DRIP_ROOMS)
    total = sum(b - a for a, b in rooms)
    lines, land = [], []
    for a, b in rooms:
        m = max(1, int(round(DRIP_LINES * (b - a) / total)))
        lines += list(np.sort(rng.uniform(a, b, m)))
    lines = lines[:DRIP_LINES]
    while len(lines) < DRIP_LINES:
        lines.append(rng.uniform(*rooms[-1]))
    passed = [i for i, s in enumerate(lines) if s < reach - 38.0]            # a heavy stream is one the car drives past
    if len(passed) < DRIP_HEAVY:
        passed = list(range(len(lines)))
    heavy = set(rng.choice(passed, DRIP_HEAVY, replace=False).tolist())
    hw = W.ROAD_WIDTH / 2
    for li, s in enumerate(lines):
        side = rng.choice([-1.0, 1.0])
        d_in, d_out = side * rng.uniform(-1.6, 0.4), side * (hw + rng.uniform(1.0, 3.0))       # a bough reaching over the road from one side
        h_out, h_in = rng.uniform(3.2, 5.0), rng.uniform(4.6, 7.4)
        sites = int(rng.integers(9, 20))
        f = np.sort(rng.uniform(0, 1, sites))
        ds = d_out + (d_in - d_out) * f
        ss = s + rng.normal(0, 0.35, sites) + (f - 0.5) * rng.uniform(-2.0, 2.0)
        hs = h_out + (h_in - h_out) * f - 0.6 * np.sin(np.pi * f) + rng.normal(0, 0.12, sites)   # the bough sags
        per_site = rng.integers(3, 9, sites)
        if li in heavy:                                                      # one bough end sheds a steady stream
            j = int(rng.integers(0, sites))
            per_site[j] = 64
        for j in range(sites):
            M = np.asarray(C.frame(float(ss[j]), float(ds[j])), float)
            base_p = M[:3, 3]
            n = int(per_site[j])
            stream = n > 10
            k = rng.uniform(0.95, 1.35, n)
            h = np.full(n, hs[j])
            life = _fall_time(h, k)
            period = (life.max() + 0.18) * np.ones(n) if stream else life + rng.uniform(0.25, 1.4, n)
            t0 = rng.uniform(0, period)                                      # a stream is no metronome: its drops come unevenly
            p0 = base_p[None, :] + np.column_stack([rng.normal(0, 0.02 if stream else 0.05, n), rng.normal(0, 0.02 if stream else 0.05, n), h])
            vh = rng.normal(0, 0.13 if stream else 0.22, (n, 2)) + rng.normal(0, 0.15, 2)[None, :]      # the bough sways, the air moves
            v0 = np.column_stack([vh, np.zeros(n)])
            size = DROP_GAIN * (rng.uniform(0.008, 0.014, n) if stream else rng.uniform(0.0055, 0.0105, n))     # fat drops: they gather on the needles
            bag.add(p0, v0, t0=t0 - period, life=life, size=size, k=k, dirt=0.0, alpha=rng.uniform(0.7, 0.95, n),
                    aspect=rng.uniform(5.0, 11.0, n) if stream else rng.uniform(3.0, 8.0, n), period=period)
            E = (1.0 - np.exp(-k * life)) / k
            for q in range(n if not stream else 6):
                if abs(ds[j]) < hw + 0.3:
                    land.append((np.array([p0[q, 0] + vh[q, 0] * E[q], p0[q, 1] + vh[q, 1] * E[q], base_p[2]]), t0[q] - period[q] + life[q], period[q], size[q]))
    ob = _thrown_object("RAIN_drips", bag, trees['drop'], col)
    ob["RAIN_lines"] = len(lines)
    ob["RAIN_heavy_s"] = [round(float(lines[i]), 1) for i in sorted(heavy)]
    return ob, land


def _crowns(run, C, col, trees, land):
    """A heavy drop on the road's film, thrown water on the ford: a ring of droplets jumps up and falls back."""
    rng = np.random.default_rng([SEED, 11])
    bag = _Bag()
    spots = []
    if land:                                                                # under the drips: every time that drop lands
        pick = rng.choice(len(land), min(len(land), CROWNS - 16), replace=False)
        spots += [land[i] for i in pick]
    tw = _wave_time(run, C)
    if tw is not None:                                                      # where the wings fall back ahead of the car, once each
        i = run.row(tw)
        fwd, left = run.R[i][:, 0], run.R[i][:, 1]
        for _ in range(CROWNS - len(spots)):
            p = run.pos[i] + fwd * rng.uniform(5.0, 20.0) + left * rng.uniform(-2.6, 2.6)
            p[2] = float(np.asarray(C.height(p[None, :2])).ravel()[0])
            spots.append((p, tw + rng.uniform(0.12, 0.5), 0.0, DROP_GAIN * rng.uniform(0.008, 0.02)))
    for p, t_land, period, size in spots:
        n = CROWN_DROPS + int(rng.integers(-5, 8))
        an = rng.uniform(0, 2 * np.pi, n)
        big = size / (DROP_GAIN * 0.005)
        vr, vz = rng.uniform(0.5, 1.5, n) * big ** 0.5, rng.uniform(1.0, 2.6, n) * big ** 0.5
        p0 = np.repeat(np.asarray(p, float)[None, :], n, 0) + np.column_stack([0.012 * np.cos(an), 0.012 * np.sin(an), np.full(n, 0.004)])
        v0 = np.column_stack([vr * np.cos(an), vr * np.sin(an), vz])
        life = 2.0 * vz / G * 0.93
        bag.add(p0, v0, t0=t_land - (period if period else 0.0), life=life, size=np.clip(size * rng.uniform(0.25, 0.6, n), 0.002, 0.012),
                k=0.6, dirt=0.75 if not period else 0.05, alpha=0.8, aspect=rng.uniform(1.0, 2.2, n), period=period)
    ob = _thrown_object("RAIN_crowns", bag, trees['drop'], col)
    ob["RAIN_crowns"] = len(spots)
    return ob


def _mist(C, col):
    made = []
    for i, (nm, s, d, la, wa, hz, dens) in enumerate(MIST):
        d = getattr(W, "place_d", lambda v, frm=1.8: v)(d)                   # a bank beside the road keeps its distance from the tarmac's edge
        M = np.asarray(C.frame(min(s, C.length - 2.0), d), float)
        m, nt, out = _mat_new("RAIN_mist_" + nm)
        vol = nt.nodes.new('ShaderNodeVolumePrincipled')
        vol.inputs['Color'].default_value = (*MIST_COLOR, 1.0)
        vol.inputs['Anisotropy'].default_value = 0.25
        tc = nt.nodes.new('ShaderNodeTexCoord')
        g = _sep(nt, tc.outputs['Generated'])
        edge = None
        for ax in (0, 1):                                                   # no wall at the box's sides
            e = _ss(nt, 0.0, 0.42, _m(nt, 'MULTIPLY', _m(nt, 'MULTIPLY', g[ax], _m(nt, 'SUBTRACT', 1.0, g[ax])), 4.0))
            edge = e if edge is None else _m(nt, 'MULTIPLY', edge, e)
        mp = nt.nodes.new('ShaderNodeMapping')                              # torn, in long shreds that lie level and drift
        mp.inputs['Scale'].default_value = (1.0 / 13.0, 1.0 / 9.0, 1.0 / 2.2)
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
        _drift(mp.inputs['Location'], 1, 0.035 + 0.01 * i)
        nz = nt.nodes.new('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = 1.0
        nz.inputs['Detail'].default_value = 3.0
        nz.inputs['Roughness'].default_value = 0.55
        nz.inputs['Distortion'].default_value = 0.6
        nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
        torn = _ss(nt, 0.40, 0.68, nz.outputs['Fac'])
        # thickest a little above the ground, thinning upward; the shreds hang lower where the noise is weak
        lay = _m(nt, 'MULTIPLY', _ss(nt, 0.0, 0.16, g[2]), _m(nt, 'SUBTRACT', 1.0, _ss(nt, 0.22, 0.95, g[2])))
        nt.links.new(_m(nt, 'MULTIPLY', _m(nt, 'MULTIPLY', _m(nt, 'MULTIPLY', torn, lay), edge), dens), vol.inputs['Density'])
        nt.links.new(vol.outputs[0], out.inputs['Volume'])
        try:
            m.cycles.volume_step_rate = MIST_STEP_RATE
        except Exception:
            pass
        x, y = la / 2, wa / 2
        z0, z1 = -1.2, hz
        V = [(-x, -y, z0), (x, -y, z0), (x, y, z0), (-x, y, z0), (-x, -y, z1), (x, -y, z1), (x, y, z1), (-x, y, z1)]
        F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me = bpy.data.meshes.new("RAIN_mist_" + nm)
        me.from_pydata(V, [], F)
        me.update()
        me.materials.append(m)
        ob = bpy.data.objects.new("RAIN_mist_" + nm, me)
        from mathutils import Matrix
        ob.matrix_world = Matrix(M.tolist())
        ob["RAIN_at"] = [round(float(s), 1), round(float(d), 1)]
        made.append(_link(ob, col, 'far'))
    return made


# ==================================================================================================================
# dry: a little dust from the front wheels along the clear-cut
def _dust(run, C, col):
    rng = np.random.default_rng([SEED, 13])
    bag = _Bag()
    room = next(((a, b) for a, b, l, r in W.ROOMS if "clear-cut" in r), (755.6, 963.5))
    on = (run.s > room[0]) & (run.s < room[1]) & (run.t >= 0) & (run.t <= W.SECONDS)
    for w, side in ((0, 1.0), (1, -1.0)):
        wx, wy = W.WHEELS[W.WHEEL_ORDER[w]]
        idx, tb = _births(run, on * 34.0 * run.speed / 30.0, rng)
        n = len(idx)
        if not n:
            continue
        vv = run.speed[idx]
        off = np.column_stack([wx + rng.uniform(-0.4, 0.1, n), wy + side * rng.uniform(0.05, 0.25, n), rng.uniform(0.03, 0.2, n)])
        vloc = np.column_stack([vv * rng.uniform(0.1, 0.5, n), side * vv * rng.uniform(0.02, 0.16, n), vv * rng.uniform(0.01, 0.06, n)])
        p0, v0 = _from_wheel(run, idx, off, vloc)
        k = rng.uniform(5.0, 8.0, n)
        bag.add(p0, v0, t0=tb, life=rng.uniform(0.8, 1.6, n), size=rng.uniform(0.15, 0.3, n), k=k, dirt=1.0, alpha=rng.uniform(0.02, 0.05, n),
                grow=rng.uniform(2.5, 5.0, n))
    puff = _blob("RAIN_dust_puff", _mat_puff("RAIN_dust_air", muddy=(0.42, 0.38, 0.31)), col, rings=6, segs=10)
    tree = _ballistic_tree("RAIN_dust_nodes", puff, puff=True)
    return _thrown_object("RAIN_dust", bag, tree, col)


# ==================================================================================================================
def without_veil():
    """For a shot that would rather call the kit's wet.veil(): takes this package's rain streaks and far shells out first
    (never both: the film would have its rain twice). Everything else of RAIN stays."""
    gone = [o for o in bpy.data.objects if o.name == "RAIN_veil" or o.name.startswith("RAIN_far_")]
    for o in gone:
        bpy.data.objects.remove(o, do_unlink=True)
    return len(gone)


def build():
    col = _coll()
    C = base.course_of()
    run = _Run()
    sc = bpy.context.scene
    made = {}
    if not base.wet():
        made['dust'] = _dust(run, C, col)
        print("RAIN dry: dust puffs %d" % made['dust']["RAIN_count"])
        return made
    # every ray that looks out crosses streaks, shells and thrown water that only let it pass: give it the bounces
    sc.cycles.transparent_max_bounces = max(sc.cycles.transparent_max_bounces, 48)
    drop = _blob("RAIN_drop", _mat_drop("RAIN_water"), col, rings=6, segs=9, lump=0.13, seed=5)
    clod = _blob("RAIN_clod", _mat_drop("RAIN_mud_water", muddy=(0.05, 0.036, 0.024), clear=0.0), col, rings=5, segs=7, lump=0.22, seed=3)
    puff = _blob("RAIN_puff", _mat_puff("RAIN_spray_air"), col, rings=6, segs=10)
    wash = _blob("RAIN_wash_drop", _mat_drop("RAIN_ford_water", muddy=(0.20, 0.13, 0.072), clear=0.21), col, rings=6, segs=9, lump=0.16, seed=8)
    trees = dict(drop=_ballistic_tree("RAIN_drop_nodes", drop), clod=_ballistic_tree("RAIN_clod_nodes", clod),
                 puff=_ballistic_tree("RAIN_puff_nodes", puff, puff=True))
    tongue = _tongue("RAIN_tongue", _mat_sheet("RAIN_sheet_water"), col, seed=2)
    trees['sheet'] = _ballistic_tree("RAIN_sheet_nodes", tongue, puff=True)
    trees['wash'] = _ballistic_tree("RAIN_wash_nodes", wash)             # the ford's water is silt: it lets little light through
    only = [k for k in os.environ.get("RAIN_ONLY", "").split(",") if k]      # for looking at one kind alone while working
    land = []
    for key, fn in (('veil', lambda: _veil(run, C, col)), ('far', lambda: _far(col, C, run)), ('spray', lambda: _wheel_spray(run, C, col, trees)),
                    ('wave', lambda: _bow_wave(run, C, col, trees)), ('mud', lambda: _mud(run, C, col, trees)),
                    ('drips', lambda: _drips(C, col, trees, float(np.max(run.s)) + 32.0)), ('crowns', lambda: _crowns(run, C, col, trees, land)),
                    ('mist', lambda: _mist(C, col))):
        if only and key not in only:
            continue
        made[key] = fn()
        if key == 'drips':
            made[key], found = made[key]
            land.extend(found)


    for o in col.objects:
        if o.name.startswith(("RAIN_wave_", "RAIN_spray_", "RAIN_mud", "RAIN_crowns")):      # the wheels' spray stands in the ford too
            o.cycles.use_motion_blur = False
    n = {o.name: o.get("RAIN_count", 0) for o in col.objects if o.get("RAIN_count") is not None}
    print("RAIN built: " + ", ".join("%s %d" % kv for kv in sorted(n.items())))
    if 'drips' in made:
        print("RAIN drips: %d lines, heavy streams at s = %s; crowns %d" % (made['drips']["RAIN_lines"], list(made['drips']["RAIN_heavy_s"]), made['crowns']["RAIN_crowns"] if 'crowns' in made else 0))
    return made


VEIL_ZONES, DRIP_ROOMS = W.place_rows(VEIL_ZONES, (0, 1)), W.place_rows(DRIP_ROOMS, (0, 1))
SPRAY_RIGHT_PUDDLE = W.place_rows((SPRAY_RIGHT_PUDDLE,), (0, 1))[0]
MIST = W.place_rows(MIST, (1,))
