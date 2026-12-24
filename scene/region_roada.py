"""Generate the first road section along the course."""
import math
import os
import sys

import bpy
import numpy as np

for _p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"),):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import base
import world as W
import channels
import course
import paving
import wet

ID = "ROADA"
SEED = 5                        # the paving's seed (ROADB: use the same kind and tone so that s = 640 shows no seam)
S0, S1 = 0.0, float(base.S_SPLIT)
KIND = 'asphalt_old'
MARGIN = 0.5                    # metres beside the tarmac that the paving draws (soil, moss, grass at the broken edge)
NEAR = 45.0
WINDOW = dict(ahead=40.0, behind=10.0, grid=0.04)     # the fine road mesh that goes with the car
PIECE = 25.0                    # metres per piece of ground (the card's value for a travelling window)
RAIN_MM_H = 6.0                 # steady rain: the rings on the standing water
WET_AMOUNT, WET_CAVITY = 0.64, 0.8
                                       # from 0.68 up they are back, at 0.6 / 0.5 the road reads as drying.  Looked at on frames 12, 66, 250, 336, 400, 497
WET_UNEVEN = 0.35               # how far the wetness wanders from place to place (the kit's default)
POND_RIPPLE, POND_SHORE = 0.15, 0.002    # the standing water: how much rain and air move its face; the depth (m) down to which the grain stands out of it
TRACK_WEAR = (0.09, -0.22, 0.55)   # the two wheel tracks against the rest: paler, smoother, flatter (recipe 'wear')
CENTRE_TONE = (-0.16, 0.05)        # the strip between them: darker (oil, binder), a little rougher (recipe 'mid')


JUNCTION_S = 157.6              # world.MARKS 'junction_left_taped': a forest track joins from the left
MUD_BEND = (W.PLACES['mud'][0] - 3.0, W.PLACES['mud'][1] - 1.0)   # the left bend where tractors drag mud across: from 3 m before the course's soft ground to 1 m before its end (first course: kind 'mud' 461..481 -> 458..480)
POTHOLE = (323.7, -1.2)         # the course's pothole (felt by the right wheels)
PATCH_STRETCHES = ((57.5, 64.75), (139.75, 160.75), (213.75, 225.5), (315.5, 331.75), (430.75, 444.0), (509.0, 527.0),
                   (597.25, 615.25))            # C.runs(0): where the course is 'patch' (rougher): relaid stretches
HOLLOWS = tuple(sorted((f['s'], f['d'], f['size'][0], f['size'][1]) for f in W.COURSE['features'] if f['kind'] == 'hollow' and f['s'] < W.S_SPLIT))
#                                                 (s, d, length, width) of the course's hollows that hold water, read from the course (they were typed)
N_BITES_PER_100M = 0.35         # places per 100 m and side where the edge broke out (each a few bites: about 20 in all)
PATCHES_PER_100M = 1.3
CRACKS = dict(long=0.35, cross=18.0, alligator=0.12, edge=0.35, block=0.15)   # the cracks' rules (see paving.cracks)
N_OIL = 5
N_CLODS = 34
N_NEEDLE_DRIFTS = 6
N_EDGE_RUTS = 3
N_LEAVES = 2600                 # birch leaves on the tarmac, most of them in the birch room (s 536..640)
LEAF_WET = 0.8
                                # with the leaves hidden the road's fine speckle at f430/f457 is the same, so it is not the leaves)
LEAF_SHARE = (0.66, 0.2)        # of them along the edges, between the wheel tracks; the rest anywhere
N_JUNCTION_STONES = 380
N_BEND_STONES = 150
N_POTHOLE_STONES = 16
SEED_LOOSE = 41
FRINGE_REACH = 0.0              # metres beside standing water over which a film of our own stands in the tarmac's grain (0: none is made;


CLIP_REPAIRS = (                # (second, metres ahead, d / half width (+ left), length m, width / half width, tone 0 new and dark .. 1 old)
    (3.0, 8.0, 0.50, 6.0, 0.85, 0.08),          # 3 s: on the left half, before the mouth of the apron
    (9.0, 7.0, 0.45, 3.2, 0.60, 0.06),          # 9 s: two small ones
    (9.0, 13.0, -0.05, 2.4, 0.50, 0.12),
    (19.0, 10.0, 0.30, 4.5, 0.75, 0.05),        # 19 s: the dark rectangle left of the middle
    (19.0, 31.0, -0.35, 3.0, 0.55, 0.18),       # and two more in the last 60 m of the first 20 s
    (20.0, 24.0, 0.40, 3.6, 0.60, 0.10),
)


def _coll():
    c = bpy.data.collections.get(ID) or bpy.data.collections.new(ID)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def _out():
    return os.path.dirname(os.path.abspath(base.__file__))


def car_path(step=4):
    """[[frame, s], ...]: where along the route the car is, from the data (channel `path`)."""
    OUT = _out()
    try:
        D, me = channels.load(os.path.join(OUT, 'data')), channels.shot(OUT, 'S1')
        fr = list(range(1, me['frames'] + 1, step))
        if fr[-1] != me['frames']:
            fr.append(me['frames'])
        path = [[f, float(np.asarray(D.frame('path', f, frames_before=me['before'])).ravel()[0])] for f in fr]
        for a, b in zip(path, path[1:]):                      # the frames must increase; s as it is
            assert b[0] > a[0]
        return path
    except Exception as e:                                    # no data yet: the plan of world.py (never silently: say so)
        print("ROADA: no channel `path` (%s): window from world.VT" % e)
        t = np.array([q[0] for q in W.VT]); v = np.array([q[1] for q in W.VT])
        ts = np.arange(0.0, W.SECONDS + 1e-6, step / W.FPS)
        s = W.S_START + np.concatenate([[0.0], np.cumsum(np.interp(ts[:-1] + 0.5 * step / W.FPS, t, v) * step / W.FPS)])
        return [[int(round(1 + k * step)), float(x)] for k, x in enumerate(s)]


_CAR_PATH = []


def clip_s(t):
    """The car's station (metres along the route) at second t of the take, from the data (channel `path`; the plan     of world.py when there is none)."""
    if not _CAR_PATH:
        _CAR_PATH.extend(car_path(step=4))
    fr, s = np.array([q[0] for q in _CAR_PATH], float), np.array([q[1] for q in _CAR_PATH], float)
    return float(np.interp(1.0 + t * W.FPS, fr, s))


def clip_repairs(lo=None, hi=None):

    hw, out = W.ROAD_WIDTH / 2, []
    lo, hi = (S0 + 2.0 if lo is None else float(lo)), (S1 - 2.0 if hi is None else float(hi))
    for t, ahead, share, ln, wide, tone in CLIP_REPAIRS:
        s = clip_s(t) + ahead
        if lo < s < hi:
            out.append(dict(kind='patch', s=float(s), d=share * hw, length=ln, width=wide * hw, shape='rect', height=0.006, tone=tone))
    return out


# ---------------------------------------------------------------------------------------------------- 1. the ground
def build_ground(C, coll):

    detail = dict(path=car_path(), **WINDOW)
    objs = course.mesh(C, s0=S0, s1=S1, near=NEAR, far=420, piece=PIECE, detail=detail, collection=coll)
    print("ROADA ground: %d pieces, %d faces" % (len(objs), sum(len(o.data.polygons) for o in objs)))
    return objs


def rekey_window():
    """For the shot's module, only when the set was built with other data than the shot has: key the window of fine
    road again from the data's `path` as it is now (hide_render of the course's twins; no ground vertex moves)."""
    d = dict(path=car_path(), ahead=WINDOW['ahead'], behind=WINDOW['behind'])
    return course.window(list(bpy.data.objects), d)


# ----------------------------------------------------------------------------------------------------- 2. the water
def build_water(C, coll):
    """The course's standing water.  The kit lays every pond of the route in one call; this package keeps those of
    its own stretch (their middle at s < S_SPLIT) and removes the others (ROADB lays its own)."""
    obs = course.water_mesh(C, collection=coll)
    keep = []
    for ob in obs:
        co = np.array([v.co[:] for v in ob.data.vertices], float)
        s = np.asarray(C.locate(co[:, :2])[0], float)
        s = float(np.nanmean(s)) if np.isfinite(s).any() else 1e9
        if S0 <= s < S1:
            ob["roada_s"] = s
            keep.append(ob)
        else:
            me = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if me.users == 0:
                bpy.data.meshes.remove(me)
    print("ROADA water: %d sheets at s = %s" % (len(keep), ", ".join("%.0f" % o["roada_s"] for o in keep)))
    return keep


# ---------------------------------------------------------------------------------------------------- 3. the paving
def paving_history(C):
    """The surface and its history as a `Paving` (no Blender): rules with a seed, and things placed for a cause."""
    stretches = sorted(set([round(a, 2) for a, b in PATCH_STRETCHES] + [round(b, 2) for a, b in PATCH_STRETCHES]))
    P = paving.Paving(KIND, s=(S0, S1), width=W.ROAD_WIDTH, seed=SEED, name='ROADA_road', verge='grass', shoulder=0.0,
                      margin=MARGIN, stretches=stretches, wear=TRACK_WEAR, mid=CENTRE_TONE)
    paving.cracks(P, long=CRACKS['long'], cross=CRACKS['cross'], alligator=CRACKS['alligator'], edge=CRACKS['edge'],
                  block=CRACKS['block'], fill=0.5, grass=0.45)
    by_hand = [dict(kind='pothole', s=POTHOLE[0], d=POTHOLE[1], length=0.6, width=0.5, depth=0.05)]
    # the square patch by the junction (s 150 to 158): a saw-cut repair where the track's traffic broke the edge
    by_hand.append(dict(kind='patch', s=W.place_s(154.0), d=0.55, length=8.0, width=2.3, shape='rect', height=0.006, tone=0.15))
    for k, (s, d, ln, wd) in enumerate(HOLLOWS[:4]):                      # patches that sank and now hold water
        by_hand.append(dict(kind='patch', s=s, d=d, length=ln * 0.8, width=wd * 1.05, shape='blob', depth=0.004,
                            tone=(0.25, 0.7, 0.45, 0.6)[k]))
    repairs = clip_repairs()
    try:
        paving.patches(P, per_100m=PATCHES_PER_100M, potholes=0.0, blobs=0.75, over_alligator=0.5, sealed=0.7, at=by_hand + repairs)
        print("ROADA repairs along the course: %d at s = %s" % (len(repairs), ", ".join("%.0f" % q['s'] for q in repairs)))
    except Exception as e:                                    # a repair the kit refuses must not cost the road: without them
        print("ROADA repairs along the course refused (%s): the patches as before" % e)
        paving.patches(P, per_100m=PATCHES_PER_100M, potholes=0.0, blobs=0.75, over_alligator=0.5, sealed=0.7, at=by_hand)
    paving.seams(P, share=0.35, patch_edges=0.6, age=0.6)
    paving.edges(P, breakup=0.85, drop=0.035, bites=N_BITES_PER_100M, creep=0.85, grass=0.9, stones=0.7)
    # a faded give-way line across the mouth of the track (it lies along the edge of this road), nearly worn away
    dashes = [dict(kind='line', s0=JUNCTION_S - 3.6 + k * 0.95, s1=JUNCTION_S - 3.6 + k * 0.95 + 0.6, d=W.place_d(1.52, 1.3), width=0.2)
              for k in range(8)]
    paving.paint(P, centre=None, edge=False, wear=0.86, at=dashes)
    drag = [q for q in paving.bends(C) if (q[0] if not isinstance(q, dict) else q['s0']) < S1]
    paving.deposits(P,
                    gravel=[dict(s=JUNCTION_S, side=1, reach=3.2, spread=3.0, amount=1.0, drift=0.25)],
                    mud=[dict(s=MUD_BEND[0] + 2.0, side=1, length=MUD_BEND[1] - MUD_BEND[0] + 14.0, dir=1, amount=1.0),
                         dict(s=JUNCTION_S + 1.0, side=1, length=26.0, dir=1, amount=0.45)],
                    silt=[dict(s=s, d=d, length=ln * 1.15, width=wd * 1.3, amount=0.8) for s, d, ln, wd in HOLLOWS],
                    drag=drag, leaves=0.3, needles=0.35, grit=0.2)
    paving.marks(P, skids=0.7, rubber=[(W.place_s(440.0), W.place_s(462.0), 0.6), (W.place_s(120.0), W.place_s(150.0), 0.4)])
    return P


def build_paving(C, ground):
    P = paving_history(C)
    paving.surface(ground, P)
    feats = P.features()
    kinds = {}
    for f in feats:
        key = "%s/%s" % (f.get('layer'), f.get('kind'))
        kinds[key] = kinds.get(key, 0) + 1
    print("ROADA paving: %s" % ", ".join("%s %d" % kv for kv in sorted(kinds.items())))
    return P, kinds


# ------------------------------------------------------------------------------- 4. ROADA's own small things
def _place(C, s, d, cut=None):
    """World points (n, 3) on the ground at (s, d), and the route's tangent and left there (n, 3 each)."""
    s, d = np.atleast_1d(np.asarray(s, float)), np.atleast_1d(np.asarray(d, float))
    a = C.at(s)
    pos, tan, left = (np.asarray(v, float).reshape(-1, 3) for v in (a.pos, a.tan, a.left))
    xy = pos[:, :2] + left[:, :2] * d[:, None]
    z = np.asarray(C.height(xy) if cut is None else C.height(xy, cut=cut), float)
    z = np.where(np.isfinite(z), z, pos[:, 2])
    return np.column_stack([xy, z]), tan, left


def _new_mesh(name, V, F, coll, mat, uv=None, smooth=True):
    me = bpy.data.meshes.new(name)
    V = np.asarray(V, np.float32)
    F = np.asarray(F, np.int32)
    k = F.shape[1]
    me.vertices.add(len(V))
    me.vertices.foreach_set('co', V.ravel())
    me.loops.add(F.size)
    me.loops.foreach_set('vertex_index', F.ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set('loop_start', (np.arange(len(F)) * k).astype(np.int32))
    me.polygons.foreach_set('loop_total', np.full(len(F), k, np.int32))
    me.polygons.foreach_set('use_smooth', np.full(len(F), bool(smooth)))
    me.update(calc_edges=True)
    if uv is not None:
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(uv, np.float32)[F.ravel()].ravel())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


_MADE = {}                      # the materials of this build, by maker and arguments: each is written once


def _once(maker, *args):
    """A material is made once in a build and shared: making it again would take it from the meshes that have it."""
    key = (maker.__name__,) + tuple(args)
    m = _MADE.get(key)
    try:
        ok = m is not None and m.name is not None
    except ReferenceError:
        ok = False
    if not ok:
        m = _MADE[key] = maker(*args)
    return m


class _Nodes:
    """A few lines to write a material by."""

    def __init__(self, name):
        m = bpy.data.materials.get(name)
        if m is not None:
            bpy.data.materials.remove(m)
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.bsdf = self.nt.nodes.get("Principled BSDF")

    def node(self, kind, **props):
        n = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None, clamp=False):
        n = self.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]

    def noise(self, vec, scale, detail=3.0, rough=0.55, dims='3D'):
        n = self.node('ShaderNodeTexNoise', noise_dimensions=dims)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        if vec is not None:
            self.link(vec, n.inputs['Vector'])
        return n.outputs['Fac']

    def ramp(self, fac, stops):
        n = self.node('ShaderNodeValToRGB')
        el = n.color_ramp.elements
        while len(el) < len(stops):
            el.new(0.5)
        for e, (p, c) in zip(el, stops):
            e.position = p
            e.color = (c[0], c[1], c[2], 1.0) if len(c) == 3 else c
        self.link(fac, n.inputs['Fac'])
        return n.outputs['Color']

    def set(self, name, v):
        sock = self.bsdf.inputs[name]
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, (tuple, list)):
            sock.default_value = (*v, 1.0) if len(v) == 3 else v
        else:
            self.link(v, sock)

    def bump(self, height, strength=0.4, distance=0.01):
        n = self.node('ShaderNodeBump')
        n.inputs['Strength'].default_value = strength
        n.inputs['Distance'].default_value = distance
        self.link(height, n.inputs['Height'])
        self.link(n.outputs['Normal'], self.bsdf.inputs['Normal'])


def _uv(N):
    return N.node('ShaderNodeTexCoord').outputs['UV']


def _obj_co(N):
    return N.node('ShaderNodeTexCoord').outputs['Object']


def mat_oil(rain):
    """An oil stain: a thin dark film; on a wet road it floats on the water and shows its colours."""
    N = _Nodes('ROADA_oil')
    uv = _uv(N)
    sep = N.node('ShaderNodeSeparateXYZ')
    N.link(uv, sep.inputs[0])
    du, dv = N.math('SUBTRACT', sep.outputs['X'], 0.5), N.math('SUBTRACT', sep.outputs['Y'], 0.5)
    r = N.math('SQRT', N.math('ADD', N.math('MULTIPLY', du, du), N.math('MULTIPLY', dv, dv)))
    warp = N.noise(_obj_co(N), 3.3, 4.0, 0.6)
    r2 = N.math('ADD', r, N.math('MULTIPLY', N.math('SUBTRACT', warp, 0.5), 0.42))
    a = N.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
    N.link(r2, a.inputs['Value'])
    a.inputs['From Min'].default_value, a.inputs['From Max'].default_value = 0.48, 0.08
    a.inputs['To Min'].default_value, a.inputs['To Max'].default_value = 0.0, 0.5 if rain else 0.4
    fine = N.noise(_obj_co(N), 45.0, 2.0, 0.5)                       # the film is torn where the stones stand through
    alpha = N.math('MULTIPLY', a.outputs['Result'], N.math('ADD', 0.55, N.math('MULTIPLY', fine, 0.6)), clamp=True)
    N.set('Base Color', (0.010, 0.010, 0.012))
    N.set('Alpha', alpha)
    if rain:
        N.set('Roughness', 0.06)
        film = N.math('ADD', 180.0, N.math('MULTIPLY', N.noise(_obj_co(N), 2.2, 3.0, 0.5), 520.0))
        N.set('Thin Film Thickness', film)
        N.bsdf.inputs['Thin Film IOR'].default_value = 1.45
        N.set('Specular IOR Level', 0.9)
    else:
        N.set('Roughness', N.math('ADD', 0.45, N.math('MULTIPLY', fine, 0.3)))
    return N.mat


def mat_needles(rain):
    """A drift of spruce needles washed along the edge: dark rust, in streaks, thinning to single needles.
    Point attribute `cover`: how much lies there."""
    N = _Nodes('ROADA_needles')
    oc = _obj_co(N)
    cover = N.node('ShaderNodeAttribute', attribute_name='cover').outputs['Fac']
    mid = N.noise(oc, 31.0, 4.0, 0.65)
    fib = N.noise(oc, 240.0, 1.0, 0.4)
    c2 = N.math('ADD', cover, N.math('MULTIPLY', N.math('SUBTRACT', mid, 0.5), 0.9))
    c2 = N.math('ADD', c2, N.math('MULTIPLY', N.math('SUBTRACT', fib, 0.5), 0.6))
    alpha = N.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
    N.link(c2, alpha.inputs['Value'])
    alpha.inputs['From Min'].default_value, alpha.inputs['From Max'].default_value = 0.42, 0.62
    alpha.inputs['To Max'].default_value = 0.92
    col = N.ramp(N.noise(oc, 75.0, 3.0, 0.55), [(0.25, (0.030, 0.015, 0.008) if rain else (0.16, 0.085, 0.04)),
                                               (0.55, (0.080, 0.036, 0.014) if rain else (0.30, 0.165, 0.07)),
                                               (0.85, (0.135, 0.068, 0.024) if rain else (0.40, 0.26, 0.11))])
    N.set('Base Color', col)
    N.set('Alpha', alpha.outputs['Result'])
    N.set('Roughness', 0.68 if rain else 0.88)
    N.set('Specular IOR Level', 0.18)
    N.bump(N.math('ADD', fib, mid), 0.6, 0.006)
    return N.mat


def mat_litter(rain):

    N = _Nodes('ROADA_edge_litter')
    oc = _obj_co(N)
    cover = N.node('ShaderNodeAttribute', attribute_name='cover').outputs['Fac']
    kind = N.node('ShaderNodeAttribute', attribute_name='kind').outputs['Fac']
    clump = N.noise(oc, 11.0, 4.0, 0.65)
    crumb = N.noise(oc, 150.0, 2.0, 0.5)
    c2 = N.math('ADD', cover, N.math('MULTIPLY', N.math('SUBTRACT', clump, 0.5), 1.1))
    c2 = N.math('ADD', c2, N.math('MULTIPLY', N.math('SUBTRACT', crumb, 0.5), 0.7))
    alpha = N.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
    N.link(c2, alpha.inputs['Value'])
    alpha.inputs['From Min'].default_value, alpha.inputs['From Max'].default_value = 0.44, 0.60
    alpha.inputs['To Max'].default_value = 0.94
    k = 1.0 if rain else 2.6
    humus = N.ramp(N.noise(oc, 46.0, 3.0, 0.6), [(0.25, (0.012 * k, 0.010 * k, 0.008 * k)), (0.55, (0.030 * k, 0.024 * k, 0.017 * k)),
                                                (0.85, (0.058 * k, 0.050 * k, 0.038 * k))])
    rust = N.ramp(N.noise(oc, 75.0, 3.0, 0.55), [(0.25, (0.028 * k, 0.015 * k, 0.008 * k)), (0.55, (0.070 * k, 0.034 * k, 0.014 * k)),
                                                (0.85, (0.115 * k, 0.062 * k, 0.024 * k))])
    mix = N.node('ShaderNodeMixRGB', blend_type='MIX')
    N.link(N.math('ADD', N.math('MULTIPLY', kind, 0.8), N.math('MULTIPLY', N.math('SUBTRACT', clump, 0.5), 0.8), clamp=True), mix.inputs['Fac'])
    N.link(humus, mix.inputs['Color1'])
    N.link(rust, mix.inputs['Color2'])
    N.set('Base Color', mix.outputs['Color'])
    N.set('Alpha', alpha.outputs['Result'])
    N.set('Roughness', N.math('ADD', 0.5 if rain else 0.86, N.math('MULTIPLY', crumb, 0.25 if rain else 0.1)))
    N.set('Specular IOR Level', 0.3 if rain else 0.2)
    N.bump(N.math('ADD', crumb, clump), 0.6, 0.006)
    return N.mat


EDGE_LITTER = dict(width=(0.14, 0.46), share=0.56, grid=(0.2, 0.045))   # (the strip's width m, least and most), the share of the edge that carries one, the sheet's grid


def build_edge_litter(C, coll, rain, rng):

    mat = _once(mat_litter, rain)
    hw = W.ROAD_WIDTH / 2
    w0, w1 = EDGE_LITTER['width']
    ss = np.arange(S0 + 1.5, S1 - 0.3, EDGE_LITTER['grid'][0])
    dd = np.arange(hw - w1 - 0.1, hw + 0.07, EDGE_LITTER['grid'][1])
    S, Dg = np.meshgrid(ss, dd, indexing='ij')
    obs = []
    for side, name in ((1.0, 'left'), (-1.0, 'right')):
        wide = w0 + (w1 - w0) * np.clip(0.45 + 0.6 * _waves(rng, ss, (37.0, 11.0, 3.7), 1.0), 0.0, 1.0)
        there = _waves(rng, ss, (53.0, 17.0, 6.1, 2.2), 1.0)
        level = np.quantile(there, 1.0 - EDGE_LITTER['share'])
        there = _smooth(there, level - 0.05, level + 0.12)
        swept = np.zeros(len(ss))
        cuts = [(JUNCTION_S - 9.0, JUNCTION_S + 8.0, 1.0), (MUD_BEND[0] - 3.0, MUD_BEND[1] + 8.0, 1.0)]
        cuts += [(a - 1.0, b + 1.0, 1.0 if d0 > 0 else -1.0) for a, b, d0 in RUT_AT]
        for a, b, sd in cuts:
            if sd == side:
                swept = np.maximum(swept, _smooth(ss, a - 3.0, a) * (1.0 - _smooth(ss, b, b + 3.0)))
        there = there * (1.0 - swept)
        needles = np.zeros(len(ss))
        if side > 0:                                                    # under the spruce of the left side: more of it is needles
            for a, b in NEEDLE_AT:
                needles = np.maximum(needles, _smooth(ss, a - 6.0, a) * (1.0 - _smooth(ss, b, b + 6.0)))
        kind = np.clip(0.25 + 0.3 * _waves(rng, ss, (29.0, 8.3), 1.0) + 0.6 * needles, 0.0, 1.0)
        x = np.clip(hw + 0.02 - Dg, 0.0, None) / wide[:, None]         # 0 at the edge .. 1 at the strip's inner rim
        tongue = 1.0 + 0.45 * _waves(rng, S * 1.0 + Dg * 2.3, (1.9, 0.7, 0.31), 1.0)     # it reaches in by tongues
        cover = np.clip(np.exp(-(x / tongue) ** 1.8) * there[:, None], 0.0, 1.0)
        ob = _sheet("ROADA_edge_litter_%s" % name, C, coll, mat, S, side * Dg, zoff=0.0035,
                    attrs=dict(cover=cover, kind=np.repeat(kind[:, None], len(dd), 1)), keep=cover > 0.1)
        ob["metres"] = float((there > 0.5).sum() * EDGE_LITTER['grid'][0])
        obs.append(ob)
    print("ROADA edge litter: %.0f m on the left, %.0f m on the right of %.0f m" % (obs[0]["metres"], obs[1]["metres"], S1 - S0))
    return obs


def mat_rut(rain):
    """Soil pressed down by a wide tyre at the soft edge: dark, smeared, the tread's bars across it."""
    N = _Nodes('ROADA_rut')
    uv = _uv(N)
    sep = N.node('ShaderNodeSeparateXYZ')
    N.link(uv, sep.inputs[0])
    v = sep.outputs['Y']
    oc = _obj_co(N)
    rag = N.noise(oc, 5.0, 4.0, 0.65)
    across = N.math('SUBTRACT', 1.0, N.math('POWER', N.math('ABSOLUTE', N.math('SUBTRACT', N.math('MULTIPLY', v, 2.0), 1.0)), 2.5))
    ends = N.math('MULTIPLY', N.math('MULTIPLY', sep.outputs['X'], N.math('SUBTRACT', 1.0, sep.outputs['X'])), 10.0, clamp=True)
    a = N.math('MULTIPLY', N.math('MULTIPLY', across, ends), N.math('ADD', 0.45, N.math('MULTIPLY', rag, 1.5)), clamp=True)
    alpha = N.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
    N.link(a, alpha.inputs['Value'])
    alpha.inputs['From Min'].default_value, alpha.inputs['From Max'].default_value = 0.28, 0.5
    wave = N.node('ShaderNodeTexWave', wave_type='BANDS', bands_direction='X')
    wave.inputs['Scale'].default_value = 5.5
    wave.inputs['Distortion'].default_value = 1.2
    wave.inputs['Detail'].default_value = 1.0
    N.link(oc, wave.inputs['Vector'])
    tread = wave.outputs['Fac']
    col = N.ramp(N.noise(oc, 14.0, 4.0, 0.6), [(0.3, (0.028, 0.020, 0.012) if rain else (0.13, 0.095, 0.06)),
                                              (0.7, (0.060, 0.042, 0.024) if rain else (0.22, 0.165, 0.10))])
    N.set('Base Color', col)
    N.set('Alpha', alpha.outputs['Result'])
    if rain:
        N.set('Roughness', N.math('ADD', 0.12, N.math('MULTIPLY', tread, 0.5)))
    else:
        N.set('Roughness', 0.9)
    h = N.math('ADD', N.math('MULTIPLY', tread, 0.6), N.math('MULTIPLY', across, -1.0))
    N.bump(h, 0.9, 0.03)
    return N.mat


def mat_clods(rain):
    N = _Nodes('ROADA_clod')
    oc = _obj_co(N)
    dark, light, _ = MUD_TONES['ROADA_mud']['rain' if rain else 'dry']         # the mud of the bend, a little darker where it is thick
    col = N.ramp(N.noise(oc, 30.0, 4.0, 0.6), [(0.3, tuple(0.8 * v for v in dark)), (0.7, tuple(0.95 * v for v in light))])
    N.set('Base Color', col)
    N.set('Roughness', N.math('ADD', 0.42 if rain else 0.8, N.math('MULTIPLY', N.noise(oc, 120.0, 2.0, 0.5), 0.3 if rain else 0.2)))
    N.bump(N.noise(oc, 160.0, 3.0, 0.6), 0.6, 0.006)
    return N.mat


def mat_stones(rain):
    """Gravel of the forest track: grey whinstone and brown sandstone, each stone its own tone; wet they are dark."""
    N = _Nodes('ROADA_stone')
    geo = N.node('ShaderNodeNewGeometry')
    k = 0.5 if rain else 1.0
    col = N.ramp(geo.outputs['Random Per Island'], [(0.0, (0.10 * k, 0.10 * k, 0.105 * k)), (0.35, (0.17 * k, 0.165 * k, 0.16 * k)),
                                                   (0.6, (0.16 * k, 0.125 * k, 0.09 * k)), (0.82, (0.23 * k, 0.215 * k, 0.195 * k)),
                                                   (1.0, (0.07 * k, 0.065 * k, 0.06 * k))])
    speck = N.noise(_obj_co(N), 260.0, 3.0, 0.6)
    mix = N.node('ShaderNodeMixRGB', blend_type='MULTIPLY')
    mix.inputs['Fac'].default_value = 0.6
    N.link(col, mix.inputs['Color1'])
    N.link(N.ramp(speck, [(0.3, (0.45, 0.42, 0.40)), (0.65, (1.0, 1.0, 1.0))]), mix.inputs['Color2'])
    N.set('Base Color', mix.outputs['Color'])
    N.set('Roughness', 0.58 if rain else 0.85)
    N.set('Specular IOR Level', 0.25)
    N.bump(speck, 0.4, 0.003)
    return N.mat


def mat_leaves(rain):
    """Fallen birch leaves: yellow going ochre and brown, each its own; wet they lie dark and stuck down."""
    N = _Nodes('ROADA_leaf')
    geo = N.node('ShaderNodeNewGeometry')
    k = LEAF_WET if rain else 1.0
    if rain:
        col = N.ramp(geo.outputs['Random Per Island'], [(0.0, (0.34 * k, 0.235 * k, 0.04 * k)), (0.2, (0.42 * k, 0.30 * k, 0.055 * k)),
                                                       (0.42, (0.27 * k, 0.165 * k, 0.04 * k)), (0.66, (0.15 * k, 0.085 * k, 0.03 * k)),
                                                       (0.86, (0.075 * k, 0.05 * k, 0.03 * k)), (1.0, (0.05 * k, 0.04 * k, 0.03 * k))])
    else:
        col = N.ramp(geo.outputs['Random Per Island'], [(0.0, (0.50 * k, 0.36 * k, 0.045 * k)), (0.38, (0.58 * k, 0.43 * k, 0.07 * k)),
                                                       (0.62, (0.44 * k, 0.27 * k, 0.05 * k)), (0.84, (0.24 * k, 0.12 * k, 0.03 * k)),
                                                       (1.0, (0.11 * k, 0.06 * k, 0.025 * k))])
    spots = N.noise(_obj_co(N), 95.0, 4.0, 0.7)
    mix = N.node('ShaderNodeMixRGB', blend_type='MULTIPLY')
    mix.inputs['Fac'].default_value = 0.8
    N.link(col, mix.inputs['Color1'])
    N.link(N.ramp(spots, [(0.32, (0.22, 0.13, 0.07)), (0.5, (0.8, 0.7, 0.55)), (0.66, (1.0, 1.0, 1.0))]), mix.inputs['Color2'])
    N.set('Base Color', mix.outputs['Color'])
    N.set('Roughness', 0.5 if rain else 0.75)
    N.set('Specular IOR Level', 0.22)
    return N.mat


def _ico(subdiv):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    V = np.array([v.co[:] for v in bm.verts], float)
    F = np.array([[v.index for v in f.verts] for f in bm.faces], np.int32)
    bm.free()
    return V, F


def _lumps(rng, base, pts, size, flat=0.55, lump=0.3, sink=0.3, heading=None, slim=None, rough=0.0):
    """Lumpy stones or clods: one mesh.  pts (n, 3) where they lie, size (n,) their length in metres.
    heading (n,): radians about Z of their long side (default: any); slim (n,): width as a share of the length."""
    V0, F0 = base
    Vs, Fs = [], []
    for i, (p, sz) in enumerate(zip(pts, size)):
        w = rng.normal(0, 1.6, (3, 3))
        ph = rng.uniform(0, 6.28, 3)
        r = 1.0 + lump * (np.sin(V0 @ w.T + ph) * rng.uniform(0.3, 1.0, 3)).sum(1) / 2.0
        if rough:
            w2 = rng.normal(0, 4.6, (3, 3))
            r = r + rough * lump * (np.sin(V0 @ w2.T + rng.uniform(0, 6.28, 3)) * rng.uniform(0.3, 1.0, 3)).sum(1) / 2.0
            r = np.maximum(r, 0.35)
        wide = rng.uniform(0.55, 0.95) if slim is None else float(slim[i])
        V = V0 * r[:, None] * np.array([1.0, wide, wide * rng.uniform(flat * 0.6, flat) if slim is not None else rng.uniform(flat * 0.6, flat)]) * (sz / 2.0)
        zmin = V[:, 2].min()
        V[:, 2] = np.maximum(V[:, 2], zmin * (1.0 - sink))               # it lies on its flat side, pressed down
        V[:, 2] -= V[:, 2].min()
        a = rng.uniform(0, 6.28) if heading is None else float(heading[i])
        c, s_ = math.cos(a), math.sin(a)
        V = V @ np.array([[c, s_, 0], [-s_, c, 0], [0, 0, 1]])
        Vs.append(V + p)
        Fs.append(F0 + i * len(V0))
    return np.concatenate(Vs), np.concatenate(Fs)


def _sheet(name, C, coll, mat, S, Dg, zoff=0.004, verge=False, attrs=None, keep=None):
    """A thin sheet lying on the ground: S, Dg are (n, m) arrays of s and d.  UV: u along 0..1, v across 0..1.  It lies
    `zoff` above the ground's own height (the ground is never moved).  attrs: float point attributes {name: (n, m)};
    keep: (n, m) bool, a face stays where one of its corners is kept."""
    n, m = S.shape
    P, _, _ = _place(C, S.ravel(), Dg.ravel(), cut=0.2)
    if verge:                                                           # beside the tarmac the ground's faces are coarser
        P2, _, _ = _place(C, S.ravel(), Dg.ravel(), cut=0.4)
        P[:, 2] = np.maximum(P[:, 2], P2[:, 2])
    P[:, 2] += zoff
    UV = np.column_stack([np.repeat(np.linspace(0, 1, n), m), np.tile(np.linspace(0, 1, m), n)])
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij')
    a = (i * m + j).ravel()
    F = np.column_stack([a, a + m, a + m + 1, a + 1]).astype(np.int32)      # normal up (d grows to the left)
    if keep is not None:
        F = F[np.asarray(keep).ravel()[F].any(1)]
    org = P.mean(0)
    ob = _new_mesh(name, P - org, F, coll, mat, uv=UV)
    for k, v in (attrs or {}).items():
        ob.data.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', np.asarray(v, np.float32).ravel())
    ob.location = org.tolist()
    ob.visible_shadow = False
    return ob


def _drape(name, C, coll, mat, s0, s1, d_of_s, width, cols=7, every=0.12, zoff=0.004, verge=False):
    """A sheet along the route from s0 to s1, its middle at d_of_s(s), `width` (a number or a function of s) wide."""
    n = max(4, int((s1 - s0) / every) + 1)
    ss = np.linspace(s0, s1, n)
    dm = np.asarray(d_of_s(ss), float) * np.ones(n)
    wd = np.asarray(width(ss) if callable(width) else width, float) * np.ones(n)
    q = np.linspace(-0.5, 0.5, cols)
    return _sheet(name, C, coll, mat, np.repeat(ss[:, None], cols, 1), dm[:, None] + q[None, :] * wd[:, None], zoff=zoff, verge=verge)


def _waves(rng, x, wavelengths, amp=1.0):
    """A slow wander: a few sines of the given wavelengths with seeded phases (about -amp .. amp)."""
    y = np.zeros_like(np.asarray(x, float))
    for wl in wavelengths:
        y += np.sin(np.asarray(x, float) / wl * 6.2832 + rng.uniform(0, 6.2832)) * rng.uniform(0.6, 1.0)
    return amp * y / len(wavelengths)


def _smooth(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


MUD_TONES = dict(      # (thick: dark, light), (pressed by a tyre); each for rain and for dry
    ROADA_mud=dict(rain=((0.118, 0.084, 0.050), (0.255, 0.190, 0.115), (0.040, 0.030, 0.020)),
                   dry=((0.27, 0.215, 0.15), (0.39, 0.325, 0.235), (0.20, 0.16, 0.11))),
    ROADA_wash=dict(rain=((0.115, 0.100, 0.078), (0.235, 0.205, 0.160), (0.045, 0.040, 0.032)),      # silt and fine gravel: greyer
                    dry=((0.30, 0.27, 0.215), (0.46, 0.42, 0.34), (0.22, 0.195, 0.155))))


def mat_mud(rain, name='ROADA_mud'):
    """Mud brought onto the tarmac by forestry machines: pale and matt where it lies thick, dark and shining where
    tyres pressed it thin.  Point attributes: `cover` (how much lies there), `track` (pressed by a tyre).
    `ROADA_wash` is the same stuff washed fine: silt and grit along a low edge."""
    N = _Nodes(name)
    dark, light, pressed = MUD_TONES[name]['rain' if rain else 'dry']
    oc = _obj_co(N)
    cover = N.node('ShaderNodeAttribute', attribute_name='cover').outputs['Fac']
    track = N.node('ShaderNodeAttribute', attribute_name='track').outputs['Fac']
    fine = N.noise(oc, 23.0, 5.0, 0.62)
    grain = N.noise(oc, 170.0, 2.0, 0.5)
    isle = N.noise(oc, 4.3, 5.0, 0.7)                                 # islands and fingers a hand to a foot wide
    c2 = N.math('ADD', cover, N.math('MULTIPLY', N.math('SUBTRACT', isle, 0.5), 0.8))
    c2 = N.math('ADD', c2, N.math('MULTIPLY', N.math('SUBTRACT', fine, 0.5), 0.55))
    c2 = N.math('ADD', c2, N.math('MULTIPLY', N.math('SUBTRACT', grain, 0.5), 0.4))
    alpha = N.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
    N.link(c2, alpha.inputs['Value'])
    alpha.inputs['From Min'].default_value, alpha.inputs['From Max'].default_value = 0.36, 0.45
    tr = N.math('MULTIPLY', track, N.math('ADD', 0.55, N.math('MULTIPLY', N.noise(oc, 6.0, 3.0, 0.6), 0.9)), clamp=True)
    tone = N.ramp(N.noise(oc, 9.0, 4.0, 0.6), [(0.25, dark), (0.75, light)])
    mix = N.node('ShaderNodeMixRGB', blend_type='MIX')
    N.link(tr, mix.inputs['Fac'])
    N.link(tone, mix.inputs['Color1'])
    mix.inputs['Color2'].default_value = (*pressed, 1.0)
    N.set('Base Color', mix.outputs['Color'])
    N.set('Alpha', N.math('MULTIPLY', alpha.outputs['Result'], N.math('SUBTRACT', 1.0, N.math('MULTIPLY', tr, 0.35))))
    if rain:        # matt on the lumps, a film of water where a tyre pressed it flat
        N.set('Roughness', N.math('SUBTRACT', N.math('ADD', 0.52, N.math('MULTIPLY', fine, 0.3)), N.math('MULTIPLY', tr, 0.5), clamp=True))
    else:
        N.set('Roughness', 0.9)
    N.set('Specular IOR Level', 0.35)
    h = N.math('SUBTRACT', N.math('ADD', N.math('MULTIPLY', fine, 0.7), N.math('MULTIPLY', grain, 0.3)), N.math('MULTIPLY', tr, 0.8))
    h = N.math('ADD', h, N.math('MULTIPLY', isle, 0.8))
    N.bump(h, 0.9, 0.035)
    return N.mat


def build_mud_bend(C, coll, rain, rng):
    """The muddy left bend (s 458..480): mud dragged across the inside half of the road, thick at the left edge, with
    the dark lines of the tyres that went through it, and the lines they carried on along the road beyond."""
    s0, s1, s2 = MUD_BEND[0] - 3.0, MUD_BEND[1] + 5.0, MUD_BEND[1] + MUD_DRAG
    ss, dd = np.arange(s0, s2, 0.12), np.arange(-1.3, W.ROAD_WIDTH / 2 + 0.16, 0.05)
    S, Dg = np.meshgrid(ss, dd, indexing='ij')


    onset = _smooth(S, s0 + MUD_ONSET[0], s0 + MUD_ONSET[1])
    along = onset * (1.0 - _smooth(S, s1 - 2.0, s1 + MUD_RUNOUT))
    reach = -0.45 + _waves(rng, ss, (9.0, 3.7), 0.45)                       # how far to the right the mud lies
    reach = reach[:, None] + 1.5 * (1.0 - _smooth(S, s0 + MUD_ONSET[0] + 2.0, s0 + MUD_ONSET[1] + 4.0))   # it starts at the left edge and widens
    body = along * _smooth(Dg, reach - 0.45, reach + 1.0)
    body *= 0.62 + 0.38 * _smooth(Dg, 0.2, 2.1)                              # thickest by the left edge, where it came on
    body *= 0.8 + 0.35 * _waves(rng, S * 1.0 + Dg * 2.3, (2.1, 0.9), 1.0)
    track = np.zeros_like(S)
    lines = np.zeros_like(S)
    fade = np.exp(-np.clip(S - (s1 - 6.0), 0.0, None) / 13.0)               # what the tyres carried on thins out
    mids = []
    for k, (dk, w, gain) in enumerate(MUD_LINES):
        mid = dk + _waves(rng, ss, (17.0, 6.0), 0.11)
        mids.append(mid)
        g = np.exp(-((Dg - mid[:, None]) / w) ** 2)
        strong = np.clip(0.6 + 0.6 * _waves(rng, ss, (7.0, 2.6, 1.1), 1.0), 0.0, 1.0)[:, None]
        track = np.maximum(track, g * strong * gain)
        lines = np.maximum(lines, g * fade * (0.45 + 0.5 * strong) * gain * _smooth(S, s1 - 10.0, s1 - 3.0))
    drag = _waves(rng, Dg * 1.0 + 0.012 * S + 0.05 * _waves(rng, S, (9.0, 3.0), 1.0), (0.37, 0.21, 0.16), 1.0)   # thin streaks along the way
    drag = np.clip(drag * 1.6, -1.0, 1.0) * (0.5 + 0.5 * _waves(rng, S * 1.0 + Dg * 0.4, (4.0, 1.4), 1.0))
    body = body * (1.0 + (0.28 + 0.75 * (1.0 - onset)) * drag)                # where it is thin it is streaks drawn along the way
    feather = _waves(rng, S * 0.9 + Dg * 5.5, (0.83, 0.37, 0.19), 1.0)        # the open (right) border frays into fingers along the way
    body = np.clip(body + 0.22 * feather * (body > 0.04) * (body < 0.6), 0.0, None)
    track = np.maximum(track, np.clip(-drag, 0.0, 1.0) * 0.7 * (body > 0.2))
    cover = np.clip(np.maximum(body, lines * 0.8), 0.0, 1.0)
    track = np.where(body > lines * 0.8, track, 0.25 * track)               # beyond the bend the line itself is the mud
    ob = _sheet("ROADA_mud_bend", C, coll, _once(mat_mud, rain, "ROADA_mud"), S, Dg, zoff=0.004, attrs=dict(cover=cover, track=track), keep=cover > 0.12)
    ob["lines"] = len(MUD_LINES)
    # the thickness the sheet cannot have: ridges squeezed up beside the tyres' lines and lumps left between them,
    # long along the way they were dragged (the bend is the slowest place of the take: it is looked at)
    n = N_MUD_RIDGES
    i = rng.integers(0, len(ss), n)
    k = rng.integers(0, len(MUD_LINES), n)
    beside = rng.uniform(0, 1, n) < 0.6
    d_line = np.array([mids[a][b] for a, b in zip(k, i)]) + rng.choice([-1.0, 1.0], n) * (np.array([MUD_LINES[a][1] for a in k]) + rng.uniform(0.02, 0.10, n))
    d = np.where(beside, d_line, rng.uniform(-0.9, 1.75, n))
    j = np.clip(np.round((d - dd[0]) / 0.05).astype(int), 0, len(dd) - 1)
    keep = body[i, j] > 0.3
    s_r, d_r = ss[i][keep], np.clip(d[keep], -1.6, 1.75)
    P, T, _ = _place(C, s_r, d_r, cut=0.2)
    m = len(P)
    head = np.arctan2(T[:, 1], T[:, 0]) + rng.normal(0, 0.12, m)


    length = 0.035 + 0.10 * rng.uniform(0, 1, m) ** 2.2
    V, F = _lumps(rng, _ico(2), P, length, flat=0.7, lump=0.7, sink=0.5, heading=-head, slim=np.clip(rng.uniform(0.03, 0.065, m) / length, 0.2, 0.85), rough=0.7)
    org = V.mean(0)
    rid = _new_mesh("ROADA_mud_ridges", V - org, F, coll, _once(mat_mud_lump, rain))
    rid.location = org.tolist()
    rid["count"] = int(m)
    ob["ridges"] = int(m)
    return ob


def mat_mud_lump(rain):
    """The mud of the bend where it stands up in ridges: the same tones as the sheet, matt, wet in its hollows."""
    N = _Nodes('ROADA_mud_lump')
    dark, light, pressed = MUD_TONES['ROADA_mud']['rain' if rain else 'dry']
    oc = _obj_co(N)
    N.set('Base Color', N.ramp(N.noise(oc, 31.0, 4.0, 0.62), [(0.28, tuple(0.55 * v for v in dark)), (0.72, tuple(0.8 * v for v in light))]))
    N.set('Roughness', N.math('ADD', 0.42 if rain else 0.85, N.math('MULTIPLY', N.noise(oc, 90.0, 2.0, 0.5), 0.3 if rain else 0.1)))
    N.set('Specular IOR Level', 0.35)
    N.bump(N.noise(oc, 130.0, 3.0, 0.6), 0.85, 0.006)
    return N.mat


def build_edge_wash(C, coll, rain, rng):

    mat = _once(mat_mud, rain, 'ROADA_wash')
    obs = []
    hw = W.ROAD_WIDTH / 2
    for k, (s0, s1, side, reach0, line) in enumerate(WASH_AT):
        ss, dd = np.arange(s0, s1, 0.15), np.arange(hw - 1.5, hw + 0.08, 0.05)
        S, Dg = np.meshgrid(ss, dd, indexing='ij')
        reach = reach0 * (0.75 + 0.45 * _waves(rng, ss, (8.0, 2.9), 1.0))
        x = np.clip((hw + 0.03 - Dg) / np.clip(reach, 0.12, None)[:, None], 0.0, None)
        ends = _smooth(S, s0, s0 + 4.0) * (1.0 - _smooth(S, s1 - 6.0, s1))
        cover = np.exp(-x ** 1.7) * ends * (0.8 + 0.3 * _waves(rng, S * 0.5 + Dg * 3.0, (1.7, 0.6), 1.0))
        mid = line + _waves(rng, ss, (11.0, 4.0), 0.1)
        strong = np.clip(0.55 + 0.6 * _waves(rng, ss, (6.0, 2.1), 1.0), 0.0, 1.0)[:, None]
        track = np.exp(-((Dg - mid[:, None]) / 0.11) ** 2) * strong
        cover = np.clip(cover, 0.0, 1.0)
        ob = _sheet("ROADA_edge_wash_%02d" % k, C, coll, mat, S, side * Dg, zoff=0.004, attrs=dict(cover=cover, track=track), keep=cover > 0.12)
        obs.append(ob)
    n = N_WASH_STONES
    s0, s1, side, reach0, line = WASH_AT[0]
    s = rng.uniform(s0 + 2.0, s1 - 3.0, n)
    d = side * (hw - 0.02 - reach0 * rng.exponential(0.5, n))
    P, _, _ = _place(C, s, np.clip(d, -hw + 0.05, hw - 0.02), cut=0.2)
    V, F = _lumps(rng, _ico(1), P, 0.008 + 0.028 * rng.uniform(0, 1, n) ** 2.4, flat=0.6, lump=0.5, sink=0.25)
    org = V.mean(0)
    st = _new_mesh("ROADA_wash_stones", V - org, F, coll, _once(mat_stones, rain), smooth=False)
    st.location = org.tolist()
    st["count"] = int(n)
    return obs + [st]


OIL_AT = ((152.6, 0.95, 1.1, 0.8), (158.4, 0.25, 0.7, 0.6), (266.5, -0.15, 0.9, 0.55), (454.0, 0.1, 1.3, 0.7),
          (96.0, 0.05, 0.6, 0.5))                     # (s, d, length, width): where machines stood or dripped
NEEDLE_AT = ((207.0, 216.5), (224.0, 237.0), (309.0, 321.0), (341.0, 356.0), (392.0, 404.5), (492.0, 506.0))
MUD_ONSET = (3.0, 11.0)         # metres after the sheet's first metre between which the mud closes from streaks to a sheet
MUD_RUNOUT = 8.0
N_MUD_RIDGES = 620              # tried places for ridges and lumps in the bend's mud (those on thick mud stay)
MUD_DRAG = 46.0                 # metres beyond the bend over which the tyres' mud lines thin out
MUD_LINES = ((-0.55, 0.10, 1.0), (0.95, 0.10, 1.0), (-0.30, 0.15, 0.8), (1.40, 0.15, 0.8), (0.30, 0.08, 0.55), (-0.85, 0.08, 0.5),
             (0.05, 0.12, 1.0), (1.90, 0.13, 0.6))
#             (d of the line, half width, strength): a car's pair cutting the bend, a tractor's pair, two strays
WASH_AT = ((235.0, 265.0, 1.0, 0.95, 1.05), (118.0, 138.0, 1.0, 0.4, 1.3))   # (s0, s1, side, reach in from the edge, d of a wheel's line)
N_WASH_STONES = 90
RUT_AT = ((133.0, 149.0, -2.02), (462.0, 477.0, 2.03), (160.5, 169.0, -2.0))   # (s0, s1, d): inside of bends, the passing place


def mat_tar(rain):
    """Bitumen poured along cracks and round repairs: black when new, grey and broken when old, never the road's own
    black.  Smooth: in rain it carries a film, so it is a black line under trees and a bright one under open sky.
    UV: u along the band in metres, v across 0..1.  Point attribute `age`: 0 poured last year .. 1 nearly worn away."""
    N = _Nodes('ROADA_tar')
    uv = _uv(N)
    sep = N.node('ShaderNodeSeparateXYZ')
    N.link(uv, sep.inputs[0])
    oc = _obj_co(N)
    age = N.node('ShaderNodeAttribute', attribute_name='age').outputs['Fac']
    mid = N.math('SUBTRACT', 1.0, N.math('ABSOLUTE', N.math('SUBTRACT', N.math('MULTIPLY', sep.outputs['Y'], 2.0), 1.0)))   # 0 at the rims .. 1 in the middle
    rag = N.noise(oc, 38.0, 3.0, 0.6)                                 # the poured rim runs out and in by a finger
    worn = N.noise(oc, 2.6, 4.0, 0.65)                                # an old band is gone in places, most where wheels run
    grain = N.noise(oc, 190.0, 2.0, 0.5)                              # and the stones' heads come through it


    pour = N.noise(oc, 7.5, 2.0, 0.55)
    a = N.math('ADD', N.math('MULTIPLY', mid, N.math('ADD', 0.45, N.math('MULTIPLY', pour, 1.15))), N.math('MULTIPLY', N.math('SUBTRACT', rag, 0.5), 1.1))
    a = N.math('SUBTRACT', a, N.math('MULTIPLY', N.math('ADD', 0.14, N.math('MULTIPLY', age, 0.86)),
                                     N.math('ADD', N.math('MULTIPLY', worn, 1.1), N.math('MULTIPLY', grain, 0.5))))
    alpha = N.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
    N.link(a, alpha.inputs['Value'])
    alpha.inputs['From Min'].default_value, alpha.inputs['From Max'].default_value = 0.08, 0.3
    alpha.inputs['To Max'].default_value = 0.96
    new, old = ((0.008, 0.008, 0.009), (0.030, 0.030, 0.031)) if rain else ((0.018, 0.018, 0.019), (0.075, 0.074, 0.072))
    tone = N.node('ShaderNodeMixRGB', blend_type='MIX')
    N.link(N.math('ADD', N.math('MULTIPLY', age, 0.8), N.math('MULTIPLY', worn, 0.35), clamp=True), tone.inputs['Fac'])
    tone.inputs['Color1'].default_value, tone.inputs['Color2'].default_value = (*new, 1.0), (*old, 1.0)
    N.set('Base Color', tone.outputs['Color'])
    N.set('Alpha', alpha.outputs['Result'])
    if rain:
        N.set('Roughness', N.math('ADD', 0.40, N.math('ADD', N.math('MULTIPLY', worn, 0.18), N.math('MULTIPLY', age, 0.15))))
    else:
        N.set('Roughness', N.math('ADD', 0.55, N.math('ADD', N.math('MULTIPLY', worn, 0.2), N.math('MULTIPLY', age, 0.2))))
    N.set('Specular IOR Level', 0.12 if rain else 0.3)       # wet and seen along the road it must not shine pale with the whole sky (see FILM `under`)
    N.bump(N.math('ADD', N.math('MULTIPLY', mid, 0.08), N.math('MULTIPLY', grain, 0.25)), 0.15, 0.003)
    return N.mat


def mat_repair(rain):
    """A repair laid a year or two ago: open-grained, black, saw-cut."""
    N = _Nodes('ROADA_repair')
    oc = _obj_co(N)
    rim = N.node('ShaderNodeAttribute', attribute_name='rim').outputs['Fac']
    tone = N.node('ShaderNodeAttribute', attribute_name='tone').outputs['Fac']
    stones = N.noise(oc, 330.0, 2.0, 0.5)                             # its stones' heads, a centimetre apart
    blot = N.noise(oc, 2.7, 4.0, 0.62)
    a = N.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
    N.link(N.math('ADD', rim, N.math('MULTIPLY', N.math('SUBTRACT', N.noise(oc, 55.0, 2.0, 0.5), 0.5), 0.014)), a.inputs['Value'])
    a.inputs['From Min'].default_value, a.inputs['From Max'].default_value = 0.0, 0.012
    dark, pale = ((0.011, 0.011, 0.012), (0.042, 0.042, 0.043)) if rain else ((0.034, 0.034, 0.035), (0.105, 0.104, 0.10))
    # looked at (f457): it lay there as a card of one grey.  A hand-laid repair is streaked along the way it was raked and
    # rolled, polished where the wheels cross it, and water stands in its lows: `lane` runs along the road (attributes s, d)
    sd = N.node('ShaderNodeCombineXYZ')
    N.link(N.math('DIVIDE', N.node('ShaderNodeAttribute', attribute_name='s').outputs['Fac'], 2.6), sd.inputs[0])
    N.link(N.math('DIVIDE', N.node('ShaderNodeAttribute', attribute_name='d').outputs['Fac'], 0.22), sd.inputs[1])
    lane = N.noise(sd.outputs[0], 1.0, 3.0, 0.55)
    low = N.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
    N.link(N.math('ADD', N.math('MULTIPLY', lane, 0.6), N.math('MULTIPLY', blot, 0.4)), low.inputs['Value'])
    low.inputs['From Min'].default_value, low.inputs['From Max'].default_value = 0.52, 0.66
    low = low.outputs['Result']                                       # where a film stands on it (rain) or the wheels polished it (dry)
    f = N.math('ADD', N.math('MULTIPLY', tone, 1.5), N.math('ADD', N.math('MULTIPLY', N.math('SUBTRACT', blot, 0.5), 0.7), N.math('MULTIPLY', N.math('SUBTRACT', stones, 0.5), 0.5)), clamp=True)
    f = N.math('ADD', f, N.math('MULTIPLY', N.math('SUBTRACT', lane, 0.5), 0.9), clamp=True)
    mix = N.node('ShaderNodeMixRGB', blend_type='MIX')
    N.link(f, mix.inputs['Fac'])
    mix.inputs['Color1'].default_value, mix.inputs['Color2'].default_value = (*dark, 1.0), (*pale, 1.0)
    N.set('Base Color', mix.outputs['Color'])
    N.set('Alpha', a.outputs['Result'])
    r = N.math('ADD', 0.46 if rain else 0.78, N.math('ADD', N.math('MULTIPLY', stones, 0.2), N.math('MULTIPLY', blot, 0.12)))
    N.set('Roughness', N.math('SUBTRACT', r, N.math('MULTIPLY', low, 0.33 if rain else 0.12)))
    N.set('Specular IOR Level', N.math('ADD', 0.07 if rain else 0.3, N.math('MULTIPLY', low, 0.43 if rain else 0.1)))   # matt and dark; a mirror only where water stands
    N.bump(stones, 0.45, 0.004)
    return N.mat


def build_repairs(C, coll, rain):

    mat = _once(mat_repair, rain)
    obs = []
    for k, q in enumerate(clip_repairs()):
        s, d, ln, wd = q['s'], q['d'], q['length'], q['width']
        ss = np.linspace(s - ln / 2, s + ln / 2, max(4, int(ln / 0.1) + 1))
        dd = np.linspace(d - wd / 2, d + wd / 2, max(4, int(wd / 0.1) + 1))
        S, Dg = np.meshgrid(ss, dd, indexing='ij')
        rim = np.minimum(np.minimum(S - ss[0], ss[-1] - S), np.minimum(Dg - dd[0], dd[-1] - Dg))
        rk = np.random.default_rng(SEED_TAR + 31 * k)
        rim = rim - 0.012 * (1.0 + _waves(rk, S * 1.0 + Dg * 1.7, (0.9, 0.37), 1.0))          # the cut has broken out a little here and there
        cs, cd = rk.choice([ss[0], ss[-1]]), rk.choice([dd[0], dd[-1]])
        rim = np.minimum(rim, (np.abs(S - cs) + np.abs(Dg - cd)) * 0.7 - rk.uniform(0.05, 0.16))   # one corner gone
        S = S + (Dg - d) * rk.uniform(-0.07, 0.07)                           # marked out by eye: not square to the road
        ob = _sheet("ROADA_repair_%02d" % k, C, coll, mat, S, Dg, zoff=0.008, keep=rim > -0.02,
                    attrs=dict(rim=rim, tone=np.full(S.shape, float(q.get('tone', 0.1))), s=S, d=Dg))
        ob["roada_s"] = float(s)
        obs.append(ob)
    print("ROADA repairs on top: %d at s = %s" % (len(obs), ", ".join("%.0f" % o["roada_s"] for o in obs)))
    return obs


def _ribbons(name, C, coll, mat, lines, zoff=0.003, cols=5):
    """Thin bands lying on the ground, all in one mesh.  lines: [(s (n,), d (n,), width (n,), age), ...]: the middle line
    of each band in the road's own s and d (any direction), its width in metres along it, one age for the band."""
    Vs, Fs, UVs, Ag, base = [], [], [], [], 0
    q = np.linspace(-0.5, 0.5, cols)
    for s, d, w, age in lines:
        s, d, w = np.asarray(s, float), np.asarray(d, float), np.asarray(w, float) * np.ones(len(s))
        if len(s) < 3:
            continue
        ts, td = np.gradient(s), np.gradient(d)
        ln = np.hypot(ts, td) + 1e-9
        ns, nd = -td / ln, ts / ln                                       # across the band, in (s, d)
        S = s[:, None] + q[None, :] * w[:, None] * ns[:, None]
        Dg = d[:, None] + q[None, :] * w[:, None] * nd[:, None]
        P, _, _ = _place(C, S.ravel(), Dg.ravel(), cut=0.12)
        P[:, 2] += zoff
        n = len(s)
        u = np.concatenate([[0.0], np.cumsum(ln[1:])])
        UVs.append(np.column_stack([np.repeat(u, cols), np.tile(np.linspace(0, 1, cols), n)]))
        i, j = np.meshgrid(np.arange(n - 1), np.arange(cols - 1), indexing='ij')
        a = (i * cols + j).ravel() + base
        Fs.append(np.column_stack([a, a + cols, a + cols + 1, a + 1]))
        Vs.append(P)
        Ag.append(np.full(n * cols, float(age)))
        base += n * cols
    V, F, UV = np.concatenate(Vs), np.concatenate(Fs).astype(np.int32), np.concatenate(UVs)
    org = V.mean(0)
    ob = _new_mesh(name, V - org, F, coll, mat, uv=UV)
    ob.data.attributes.new('age', 'FLOAT', 'POINT').data.foreach_set('value', np.concatenate(Ag).astype(np.float32))
    ob.location = org.tolist()
    ob.visible_shadow = False
    ob["count"] = len(Vs)
    return ob


TAR_AT = ((1.1, 16.0, 22.0), (3.9, 14.0, 16.0), (6.6, 12.0, 20.0), (8.9, 12.0, 14.0), (10.6, 12.0, 18.0), (12.1, 12.0, 24.0),
          (13.3, 10.0, 16.0), (14.4, 13.0, 22.0, -0.75), (16.3, 9.0, 14.0), (18.6, 14.0, 12.0))


TAR_LINES = (-1.95, -1.35, -0.7, -0.08, 0.1, 0.65, 1.25, 1.9)     # where this road cracks along its length: the edges, both sides of each wheel track, the joint in the middle
SEED_TAR = 77


def build_tar_seals(C, coll, rain, rng):
    """Old repairs with tar bands of a different black: cracks sealed with poured bitumen in mended places (long ones
    that wander along the wheel tracks and the middle joint, short ones across that meet them), and the bands round the
    saw-cut repairs.  What is long lies along the road: that is what a camera at speed still shows."""
    hw = W.ROAD_WIDTH / 2
    lines = []
    places = 0
    for t, ahead, length, *lim in TAR_AT:
        dmax = float(lim[0]) if lim else hw
        own = [x for x in TAR_LINES if x < dmax - 0.3]
        sc = clip_s(t) + ahead
        if not (S0 + 12.0 < sc < S1 - 12.0):
            continue
        places += 1
        a0, a1 = sc - length / 2, sc + length / 2
        longs = []
        for k in range(int(rng.integers(2, 5))):
            ln = rng.uniform(0.35, 1.0) * length
            b0 = rng.uniform(a0, a1 - ln)
            ss = np.arange(b0, b0 + ln, 0.09)
            d0 = float(rng.choice(own)) + rng.normal(0, 0.12)
            d = d0 + _waves(rng, ss, (7.0,), 0.2) + _waves(rng, ss, (2.3,), 0.07) + _waves(rng, ss, (0.8, 0.33), 0.022)
            d = np.clip(d, -hw + 0.08, hw - 0.08)
            w = rng.uniform(0.05, 0.10) * (1.0 + 0.35 * _waves(rng, ss, (0.9, 0.31), 1.0)) * (1.0 + 0.5 * np.clip(_waves(rng, ss, (2.9, 1.3), 1.6) - 0.75, 0.0, None))   # (through the glass at f457 a band 25 cm wide read as a brush stroke: narrower, smaller blobs)
            age = float(np.clip(rng.beta(1.3, 1.6), 0.0, 0.95))
            lines.append((ss, d, w, age))
            longs.append((ss, d, age))
        for k in range(int(rng.integers(3, 7))):                        # across: from one long crack towards the edge or the next
            ss0, d0, age = longs[int(rng.integers(0, len(longs)))]
            i = int(rng.integers(0, len(ss0)))
            ln = rng.uniform(0.7, 3.4)
            sign = rng.choice([-1.0, 1.0])
            th = rng.normal(0, 0.4)                                      # off the square, as a crack runs
            tt = np.arange(0.0, ln, 0.06)
            s = ss0[i] + tt * math.sin(th) + _waves(rng, tt, (1.1, 0.4), 0.05)
            d = d0[i] + sign * tt * math.cos(th) + _waves(rng, tt, (0.7,), 0.02)
            ok = (np.abs(d) < hw - 0.06) & (d < dmax)
            if ok.sum() < 6:
                continue
            ok = np.cumprod(ok).astype(bool)                             # it ends at the edge
            w = rng.uniform(0.05, 0.10) * (1.0 + 0.35 * _waves(rng, tt, (0.6, 0.23), 1.0))
            lines.append((s[ok], d[ok], w[ok], float(np.clip(age + rng.normal(0, 0.12), 0.0, 0.95))))
    rects = [(q['s'], q['d'], q['length'], q['width']) for q in clip_repairs()]
    rects.append((W.place_s(154.0), 0.55, 8.0, 2.3))                     # the saw-cut square by the junction
    for s, d, ln, wd in rects:                                           # the band poured over the saw cut, corners overrun, not every side
        age = float(rng.uniform(0.05, 0.6))
        for side in range(4):
            if rng.uniform() < 0.18:
                continue
            over = rng.uniform(0.04, 0.3, 2)
            if side < 2:                                                 # the long sides (along the road)
                tt = np.arange(-ln / 2 - over[0], ln / 2 + over[1], 0.09)
                ps, pd = s + tt, d + (wd / 2) * (1 if side == 0 else -1) + _waves(rng, tt, (1.7, 0.5), 0.012)
            else:
                tt = np.arange(-wd / 2 - over[0], wd / 2 + over[1], 0.06)
                ps, pd = s + (ln / 2) * (1 if side == 2 else -1) + _waves(rng, tt, (1.1, 0.4), 0.012), d + tt
            ok = np.abs(pd) < hw - 0.05
            if ok.sum() < 6:
                continue
            w = rng.uniform(0.06, 0.10) * (1.0 + 0.25 * _waves(rng, tt, (0.7, 0.27), 1.0))
            lines.append((ps[ok], pd[ok], w[ok], float(np.clip(age + rng.normal(0, 0.08), 0.0, 0.9))))
    ob = _ribbons("ROADA_tar_seals", C, coll, _once(mat_tar, rain), lines)
    ob["places"] = places
    print("ROADA tar seals: %d bands in %d mended places and round %d repairs" % (ob["count"], places, len(rects)))
    return ob


def build_oil(C, coll, rain):
    mat = _once(mat_oil, rain)
    obs = []
    for k, (s, d, ln, wd) in enumerate(OIL_AT[:N_OIL]):
        obs.append(_drape("ROADA_oil_%02d" % k, C, coll, mat, s - ln / 2, s + ln / 2, lambda x, d=d: d + 0 * x, wd, cols=9, every=0.08, zoff=0.003))
    return obs


def build_needle_drifts(C, coll, rain, rng):
    """Needles along the left edge under the spruce: banked against the grass, drawn out into streaks by the water
    that runs along the edge, thinning towards the wheel track."""
    mat = _once(mat_needles, rain)
    obs = []
    hw = W.ROAD_WIDTH / 2
    for k, (s0, s1) in enumerate(NEEDLE_AT[:N_NEEDLE_DRIFTS]):
        ss, dd = np.arange(s0, s1, 0.2), np.arange(hw - 0.95, hw + 0.06, 0.05)
        S, Dg = np.meshgrid(ss, dd, indexing='ij')
        edge = hw - 0.16 + _waves(rng, ss, (5.0, 1.9), 0.09)                       # the bank against the grass
        reach = 0.22 + 0.2 * (1.0 + _waves(rng, ss, (6.5, 2.4), 1.0))             # how far in the drift lies
        x = (edge[:, None] - Dg) / reach[:, None]
        across = np.exp(-np.clip(x, 0.0, None) ** 1.5) * _smooth(Dg, edge[:, None] + 0.14, edge[:, None] + 0.02)
        streak = 0.6 + 0.4 * _waves(rng, S * 0.33 + Dg * 8.0, (1.0, 0.43), 1.0) + 0.25 * _waves(rng, S, (3.1, 1.3), 1.0)
        ends = _smooth(S, s0, s0 + 1.8) * (1.0 - _smooth(S, s1 - 2.5, s1))
        cover = np.clip(across * streak * ends, 0.0, 1.0)
        obs.append(_sheet("ROADA_needle_drift_%02d" % k, C, coll, mat, S, Dg, zoff=0.003, attrs=dict(cover=cover), keep=cover > 0.1))
    return obs


def build_edge_ruts(C, coll, rain):
    mat = _once(mat_rut, rain)
    return [_drape("ROADA_edge_rut_%02d" % k, C, coll, mat, s0, s1, lambda x, d=d, s0=s0: d + 0.06 * np.sin((x - s0) / 7.0), 0.52,
                   cols=7, every=0.2, zoff=0.012, verge=True) for k, (s0, s1, d) in enumerate(RUT_AT[:N_EDGE_RUTS])]


def build_clods(C, coll, rain, rng):
    """Clods thrown off tractor tyres: in two lines a tractor's gauge apart, thick where it came off the mud, fewer on."""
    n_bend = int(N_CLODS * 0.72)
    s = MUD_BEND[1] - 6.0 + rng.exponential(13.0, n_bend)
    d = 0.25 + rng.choice([-0.85, 0.85], n_bend) + rng.normal(0, 0.16, n_bend)
    s2 = JUNCTION_S + 1.0 + rng.exponential(7.0, N_CLODS - n_bend)
    d2 = 0.5 + rng.choice([-0.85, 0.85], N_CLODS - n_bend) + rng.normal(0, 0.2, N_CLODS - n_bend)
    s, d = np.concatenate([s, s2]), np.clip(np.concatenate([d, d2]), -1.6, 1.6)
    P, _, _ = _place(C, np.clip(s, S0 + 1, S1 - 1), d, cut=0.2)
    V, F = _lumps(rng, _ico(2), P, rng.uniform(0.03, 0.085, len(P)), flat=0.42, lump=0.55, sink=0.5)     # squashed where they landed
    org = V.mean(0)
    ob = _new_mesh("ROADA_clods", V - org, F, coll, _once(mat_clods, rain))
    ob.location = org.tolist()
    ob["count"] = int(len(P))
    return ob


def build_junction_stones(C, coll, rain, rng, n=N_JUNCTION_STONES):
    """Loose stones of the forest track, washed out of its mouth across the tarmac: coarse where they came on."""
    t = rng.uniform(0, 1, n) ** 1.7                                    # 0 at the mouth .. 1 at the far reach
    d = W.ROAD_WIDTH / 2 + 0.15 - t * 3.3
    s = JUNCTION_S + 0.9 * t + rng.normal(0, 0.9 + 1.6 * t, n)       # the fan widens, and drifts down the fall of the road
    swept = np.exp(-((np.abs(d) - 0.8) / 0.24) ** 2)                 # wheels sweep the two tracks thin
    keep = rng.uniform(0, 1, n) > 0.8 * swept
    s, d, t = s[keep], d[keep], t[keep]
    P, _, _ = _place(C, s, d, cut=0.2)
    size = (0.012 + 0.03 * rng.uniform(0, 1, len(P)) ** 2.2) * (1.35 - 0.7 * t)
    V, F = _lumps(rng, _ico(1), P, size, flat=0.6, lump=0.5, sink=0.25)
    org = V.mean(0)
    ob = _new_mesh("ROADA_junction_stones", V - org, F, coll, _once(mat_stones, rain), smooth=False)
    ob.location = org.tolist()
    ob["count"] = int(len(P))
    return ob


def build_bend_stones(C, coll, rain, rng, n=N_BEND_STONES):
    """Gravel dragged with the mud across the left bend, and the broken pieces round the pothole's rim."""
    s = rng.uniform(MUD_BEND[0], MUD_BEND[1] + 3.0, n)
    d = 1.85 - 2.6 * rng.uniform(0, 1, n) ** 1.6
    swept = np.exp(-((np.abs(d - 0.25) - 0.8) / 0.22) ** 2)
    keep = rng.uniform(0, 1, n) > 0.75 * swept
    s, d = s[keep], d[keep]
    size = 0.010 + 0.035 * rng.uniform(0, 1, len(s)) ** 2.5
    m = N_POTHOLE_STONES                                               # the pothole: pieces of its own rim, thrown out by wheels
    a = rng.uniform(0, 6.28, m)
    r = rng.uniform(0.22, 0.55, m)
    s = np.concatenate([s, POTHOLE[0] + 0.2 + r * np.cos(a) * 1.4 + rng.exponential(0.35, m)])
    d = np.concatenate([d, np.clip(POTHOLE[1] + r * np.sin(a), -1.78, 1.7)])
    size = np.concatenate([size, 0.015 + 0.04 * rng.uniform(0, 1, m) ** 2.0])
    P, _, _ = _place(C, s, d, cut=0.2)
    V, F = _lumps(rng, _ico(1), P, size, flat=0.6, lump=0.5, sink=0.25)
    org = V.mean(0)
    ob = _new_mesh("ROADA_bend_stones", V - org, F, coll, _once(mat_stones, rain), smooth=False)
    ob.location = org.tolist()
    ob["count"] = int(len(P))
    return ob


LEAF_ROOMS = ((530.0, 640.0, 0.70), (436.0, 486.0, 0.13), (142.0, 203.0, 0.10), (60.0, 130.0, 0.07))   # (s0, s1, share): under birch and bushes


def build_leaves(C, coll, rain, rng, n=N_LEAVES):
    """Fallen birch leaves on the tarmac: banked at the edges, stranded between the wheel tracks, few where wheels run."""
    out = np.array([(0, -0.5), (0.30, -0.27), (0.42, -0.02), (0.27, 0.27), (0.0, 0.5), (-0.27, 0.27), (-0.42, -0.02), (-0.30, -0.27)])
    ss, dd = [], []
    hw = W.ROAD_WIDTH / 2
    for s0, s1, share in LEAF_ROOMS:
        m = int(round(n * share))
        s = rng.uniform(s0, s1, m * 3)                                   # more here, fewer there: under single crowns
        w = np.clip(0.5 + 0.5 * _waves(rng, s, (23.0, 7.0, 2.6), 1.6), 0.03, 1.0)
        s = s[rng.uniform(0, 1, len(s)) < w][:m]
        m = len(s)
        u = rng.uniform(0, 1, m)
        side = rng.choice([-1.0, 1.0], m)
        edge = side * (hw - 0.03 - rng.exponential(0.2, m))             # banked against the grass by wind and water
        mid = rng.normal(0.0, 0.26, m)                                   # stranded between the wheel tracks
        lone = rng.uniform(-hw, hw, m)                                   # and the few that wheels have not yet thrown off
        d = np.where(u < LEAF_SHARE[0], edge, np.where(u < LEAF_SHARE[0] + LEAF_SHARE[1], mid, lone))
        ss.append(s), dd.append(d)
    s, d = np.clip(np.concatenate(ss), S0 + 1, S1 - 0.5), np.clip(np.concatenate(dd), -(hw - 0.02), hw - 0.02)
    P, T, L = _place(C, s, d, cut=0.2)
    Vs, Fs = [], []
    for i in range(len(P)):
        ln, a = rng.uniform(0.026, 0.05) + 0.03 * rng.uniform(0, 1) ** 3, rng.uniform(0, 6.28)
        o = out * ln * np.array([rng.uniform(0.6, 1.15), 1.0])
        o = o + rng.normal(0, 0.07 * ln, o.shape)                          # torn, folded, eaten: no two outlines alike
        c, s_ = math.cos(a), math.sin(a)
        o = o @ np.array([[c, s_], [-s_, c]])
        curl = rng.uniform(0.0, 0.05 if rain else 0.22)
        z = 0.0025 + curl * np.abs(out[:, 0]) * ln * 2.0
        ring = P[i] + T[i] * o[:, :1] + L[i] * o[:, 1:2]
        ring[:, 2] += z
        cen = P[i] + np.array([0, 0, 0.0025])
        b = len(Vs) * 9
        Vs.append(np.vstack([cen, ring]))
        Fs += [(b, b + 1 + k, b + 1 + (k + 1) % 8) for k in range(8)]
    V = np.concatenate(Vs)
    org = V.mean(0)
    ob = _new_mesh("ROADA_leaves", V - org, np.array(Fs, np.int32), coll, _once(mat_leaves, rain), smooth=False)
    ob.location = org.tolist()
    ob["count"] = int(len(P))
    return ob


def mat_fringe():
    """The ground beside standing water: soaked dark, the water standing in its grain as a broken mirror that thins
    out with every hand's breadth from the shore.  Point attribute `cover`: 1 at the shore .. 0 where it ends."""
    N = _Nodes('ROADA_fringe')
    oc = _obj_co(N)
    cover = N.node('ShaderNodeAttribute', attribute_name='cover').outputs['Fac']
    grain = N.noise(oc, 210.0, 2.0, 0.5)                              # the stones' heads stand out of it
    hand = N.noise(oc, 7.0, 4.0, 0.65)                                # tongues and islands a hand to a foot wide
    c2 = N.math('ADD', cover, N.math('MULTIPLY', N.math('SUBTRACT', hand, 0.5), 0.8))
    c2 = N.math('ADD', c2, N.math('MULTIPLY', N.math('SUBTRACT', grain, 0.5), 0.9))
    alpha = N.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
    N.link(c2, alpha.inputs['Value'])
    alpha.inputs['From Min'].default_value, alpha.inputs['From Max'].default_value = 0.42, 0.62
    alpha.inputs['To Max'].default_value = 0.88
    N.set('Base Color', (0.014, 0.014, 0.013))
    N.set('Alpha', alpha.outputs['Result'])
    N.set('Roughness', 0.035)
    N.set('Specular IOR Level', 0.5)
    N.bsdf.inputs['IOR'].default_value = 1.33
    return N.mat


def build_fringe(C, coll, rng):
    """Round each sheet of standing water (where C.water has water, read here) the soaked margin of the tarmac: the
    water's outline is then not a cut line but a shore that breaks up into the grain.  Rain only."""
    if FRINGE_REACH <= 0:
        return []
    mat = _once(mat_fringe)
    obs = []
    hw = W.ROAD_WIDTH / 2
    for k, (s, d, ln, wd) in enumerate(HOLLOWS):
        ss = np.arange(s - ln / 2 - 2.0, s + ln / 2 + 2.0, 0.07)
        dd = np.arange(max(-hw + 0.04, d - wd / 2 - 1.2), min(hw - 0.04, d + wd / 2 + 1.2), 0.04)
        S, Dg = np.meshgrid(ss, dd, indexing='ij')
        P, _, _ = _place(C, S.ravel(), Dg.ravel(), cut=0.2)
        depth = np.nan_to_num(np.asarray(C.water(P[:, :2]), float).ravel()).reshape(S.shape)
        inside = (depth > 0.0015).astype(float)
        if inside.sum() < 4:
            continue
        near = inside.copy()                                           # how near the water is: the mask spread over the reach
        for axis, step in ((0, 0.07), (1, 0.04)):
            r = max(1, int(round(FRINGE_REACH / step)))
            ker = np.hanning(2 * r + 1)
            ker /= ker.sum()
            near = np.apply_along_axis(lambda v: np.convolve(v, ker, mode='same'), axis, near)
        cover = np.clip(near * 2.1, 0.0, 1.0) * (0.75 + 0.35 * _waves(rng, S * 1.0 + Dg * 2.7, (1.9, 0.8), 1.0))
        cover = np.clip(cover, 0.0, 1.0) * (depth < 0.0008)             # beside the water only: the water's own face and its rings stay free
        ob = _sheet("ROADA_fringe_%02d" % k, C, coll, mat, S, Dg, zoff=0.0025, attrs=dict(cover=cover), keep=cover > 0.08)
        ob["roada_s"] = float(s)
        obs.append(ob)
    return obs


def build_loose(C, coll, rain):
    rng = np.random.default_rng(SEED_LOOSE)
    _MADE.clear()
    made = dict(mud=build_mud_bend(C, coll, rain, np.random.default_rng(SEED_LOOSE + 1)), oil=build_oil(C, coll, rain),
                wash=build_edge_wash(C, coll, rain, np.random.default_rng(SEED_LOOSE + 2)), needles=build_needle_drifts(C, coll, rain, rng), ruts=build_edge_ruts(C, coll, rain),
                clods=build_clods(C, coll, rain, rng), stones=build_junction_stones(C, coll, rain, rng),
                bend_stones=build_bend_stones(C, coll, rain, rng),
                leaves=build_leaves(C, coll, rain, rng))
    made['repairs'] = build_repairs(C, coll, rain)
    made['tar'] = build_tar_seals(C, coll, rain, np.random.default_rng(SEED_TAR))
    made['fringe'] = build_fringe(C, coll, np.random.default_rng(SEED_LOOSE + 3)) if rain else []
    try:
        made['litter'] = build_edge_litter(C, coll, rain, np.random.default_rng(SEED_LOOSE + 5))
    except Exception as e:                                         # never at the cost of the road
        made['litter'] = []
        print("ROADA edge litter: not made (%s)" % e)
    print("ROADA loose: oil %d, needle drifts %d, edge ruts %d, clods %d, junction stones %d, bend and pothole stones %d, leaves %d, mud lines %d" % (
        len(made['oil']), len(made['needles']), len(made['ruts']), made['clods']['count'], made['stones']['count'],
        made['bend_stones']['count'], made['leaves']['count'], made['mud']['lines']) + ", mud ridges %d" % made['mud']['ridges'])
    return made


FILM = dict(
    base=0.55,              # how high the water stands in the grain on the crown (0 the heads dry .. 1 flooded)


    cross=0.22,             # more towards the edge: x (|d| / half width) ** 1.5
    edge=0.35, edge_strip=0.6,   # and along the edge, over the outer `edge_strip` metres of tarmac (broken by the lows below)
    hold=2.2,               # x the paving's `hold` (0 .. 0.7 in a wheel track; sunk patches, silt) ...


    hold_min=0.15, reach=(9.0, 1.3),   # ... of which a track keeps this share where it runs empty; it fills and empties in metres (along, across)
    shed=22.0, shed_most=0.35,   # per metre of the paving's own relief (its hook `height`): a patch 6 mm proud sheds (-0.13),
                            # a rut 8 mm deep or a sunk patch holds (+0.18), the drop at the broken edge holds; at most +-shed_most
    long=(8.0, 1.0), wander=0.42,    # lows (metres along, across) and how much they add or take
    short=(1.6, 0.28), fine=0.10,
    lo=0.45, hi=0.95,       # between these the film closes over the grain (wide: no outline, the film thins out)
    grain_weight=1.0,       # the mirror of water lying in the grain, as a share of the kit's coat (1: in steady rain a face of
                            # water lies over all of it; lying and standing differ in smoothness, so an open sky gives a flat road)
    all_wet=0.95,           # the kit's coat is taken as at least this everywhere (no dry patches in steady rain)
    grain_rough=(0.18, 0.26),    # its roughness is held between these (worn smooth tarmac: the image is soft, not gone)
    water_rough=(0.05, 0.12),    # a standing film in rain, from place to place
    deep=(0.95, 1.6), deep_rough=None,   # where the water is deeper than a sheet over the grain (a track that holds, a low,

    under=0.12,             # what is left of the stone's own sheen under a face of water (1: all of it, as the kit leaves it)
    sheen_by_wet=False,     # True: that sheen goes by the share of the stone that is wet, not by the mirror's weight
    beside=(0.10, 0.35),    # metres past the tarmac's edge between which the film ends (the margin's soil and grass keep the kit's wet look)


    pit=0.34,               # the film closes in the pits between the stones first and over their heads last: x (the paving's
                            # hook `cavity` - 0.5).  Zero in the mean: at 20 m it is the same share of mirror as before, at
                            # 4 to 8 m the sheet's rim is a speckle of the tarmac's own grain instead of a soft gradient
    grain_pit=0.0,          # the water lying IN the grain smoother in the pits than over the heads (+- this, roughness).


    pool=((0.33, 0.15), 0.11),   # hand-sized lows (metres along, across; how much): the sheet breaks up into small pools at its rim
    rain=(0.00055, 42.0, 3.2),   # the rain's rings ruffle a film that is deep enough to carry a wave: height (m), 1 / size
                            # (1 / m), changes a second.  A keyed 4D noise on the coat's normal (two keys, a straight line
                            # for ever: the saved file needs no Python), slopes about 0.07.  None: a still film, as before
    rain_from=(0.80, 1.30), # NOT USED any more: the ruffle lay on all deep film (level between these) and, with grain_pit,


    puddle=((4.4, 0.30), 0.645, 0.075, 0.85),   # (first laid at 2.3 x 0.42 m: seen along the road at 15 m they were
                            # compact dark blots with a tail; a low in a wheel track is long and narrow)
    tone=(0.30, 0.24),      # the tarmac's own tone under the water, by place: streaks along the way (binder, drips, wear;


    patch_proud=(0.0025, 0.005), patch_weight=1.0, patch_rough=0.5,    # a repair that stands this proud (m) could be open-grained:


)


def water_film(mat, half_width, seed=5.0, **over):
    """Lay the film of FILM on a paving material that wet.wetten has made wet (call it right after wetten, before
    anything else reads the coat).  half_width: W.ROAD_WIDTH / 2, the tarmac's edge.  The ground's point attributes
    s and d say where a point lies (the paving reads the same), so the film goes with the road wherever its course
    is laid.  Returns the dict of the values used, or None when nothing was done."""
    K = dict(FILM)
    K.update(over)
    nt = mat.node_tree if mat is not None else None
    p = None
    if nt is not None:
        ps = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']
        p = next((n for n in ps if n.inputs['Coat Weight'].is_linked), ps[0] if ps else None)
    if p is None:
        print("ROAD film: %s has no Principled BSDF, left as it is" % (mat.name if mat else None))
        return None
    if mat.get('road_film'):
        print("ROAD film: %s has its film already" % mat.name)
        return None
    N, L = nt.nodes, nt.links

    def m(op, a, b=None, clamp=False):
        n = N.new('ShaderNodeMath')
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = float(v)
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    def smooth(v, lo, hi):
        n = N.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = float(lo), float(max(hi, lo + 1e-4))
        L.new(v, n.inputs['Value'])
        return n.outputs['Result']

    def attr(name):
        n = N.new('ShaderNodeAttribute')
        n.attribute_name = name
        return n.outputs['Fac']

    def noise(vec, scale, detail):
        n = N.new('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = scale, detail, 0.55
        L.new(vec, n.inputs['Vector'])
        return n.outputs['Fac']

    def src(name):
        i = p.inputs[name]
        return i.links[0].from_socket if i.is_linked else float(i.default_value)

    s, d = attr('s'), attr('d')
    absd = m('ABSOLUTE', d)
    u = m('DIVIDE', absd, float(half_width), clamp=True)                 # 0 on the crown .. 1 at the edge
    t = m('ADD', m('MULTIPLY', m('POWER', u, 1.5), K['cross']), K['base'])
    t = m('ADD', t, m('MULTIPLY', smooth(absd, half_width - K['edge_strip'], half_width - 0.05), K['edge']))
    hold = N.get('PAVE_OUT_hold')
    if hold is not None and K['hold']:
        h = m('MULTIPLY', hold.outputs[0], K['hold'])
        if K.get('hold_min', 1.0) < 1.0:
            # a wheel track holds water where the laid surface runs level, not along its whole length: in metres of
            # `reach` it fills, and runs empty again (else every track is one unbroken pale stripe to the horizon)
            v = N.new('ShaderNodeCombineXYZ')
            L.new(m('DIVIDE', s, float(K['reach'][0])), v.inputs[0])
            L.new(m('DIVIDE', d, float(K['reach'][1])), v.inputs[1])
            v.inputs[2].default_value = float(seed) + 11.9
            fill = smooth(noise(v.outputs[0], 1.0, 1.0), 0.36, 0.64)
            h = m('MULTIPLY', h, m('ADD', m('MULTIPLY', fill, 1.0 - K['hold_min']), K['hold_min']))
        t = m('ADD', t, h)
    height = N.get('PAVE_OUT_height')
    if height is not None and K['shed']:
        t = m('ADD', t, m('MINIMUM', m('MAXIMUM', m('MULTIPLY', height.outputs[0], -float(K['shed'])), -float(K['shed_most'])), float(K['shed_most'])))
    for (along, across), amp, salt in ((K['long'], K['wander'], 0.0), (K['short'], K['fine'], 7.3)):
        if not amp:
            continue
        v = N.new('ShaderNodeCombineXYZ')
        L.new(m('DIVIDE', s, float(along)), v.inputs[0])
        L.new(m('DIVIDE', d, float(across)), v.inputs[1])
        v.inputs[2].default_value = float(seed) + salt
        t = m('ADD', t, m('MULTIPLY', m('SUBTRACT', noise(v.outputs[0], 1.0, 2.0), 0.5), 4.0 * amp))
    if K.get('pool') and K['pool'][1]:
        (along, across), amp = K['pool']
        v = N.new('ShaderNodeCombineXYZ')
        L.new(m('DIVIDE', s, float(along)), v.inputs[0])
        L.new(m('DIVIDE', d, float(across)), v.inputs[1])
        v.inputs[2].default_value = float(seed) + 23.7
        t = m('ADD', t, m('MULTIPLY', m('SUBTRACT', noise(v.outputs[0], 1.0, 2.0), 0.5), 4.0 * float(amp)))
    pud = None
    if K.get('puddle'):
        (along, across), level0, bonus, lift = K['puddle']
        v = N.new('ShaderNodeCombineXYZ')
        L.new(m('DIVIDE', s, float(along)), v.inputs[0])
        L.new(m('DIVIDE', d, float(across)), v.inputs[1])
        v.inputs[2].default_value = float(seed) + 41.3
        low = noise(v.outputs[0], 1.0, 1.5)
        place = smooth(absd, half_width - 0.95, half_width - 0.25)          # along the edges ...
        if hold is not None:
            place = m('MAXIMUM', place, m('MULTIPLY', hold.outputs[0], 2.6), clamp=True)   # ... and where a wheel track holds
        low = m('ADD', low, m('MULTIPLY', place, float(bonus)))
        pud = smooth(low, float(level0), float(level0) + 0.035)
        t = m('ADD', t, m('MULTIPLY', pud, float(lift)))
    t_sheet = t                                                             # the water's level without the grain (what a ring needs)
    cav = N.get('PAVE_OUT_cavity')
    if cav is not None and K.get('pit'):
        t = m('ADD', t, m('MULTIPLY', m('SUBTRACT', m('MINIMUM', m('MAXIMUM', cav.outputs[0], 0.0), 1.0), 0.5), float(K['pit'])))
    stand = smooth(t, K['lo'], K['hi'])
    deep = smooth(t, K['deep'][0], K['deep'][1]) if K.get('deep_rough') else None
    geo, tn = N.new('ShaderNodeNewGeometry'), N.new('ShaderNodeSeparateXYZ')
    L.new(geo.outputs['True Normal'], tn.inputs[0])
    level = smooth(tn.outputs[2], 0.9563, 0.9877)                           # no water stands or lies on a step of the relief (as the kit has it)
    stand = m('MULTIPLY', stand, level)
    kw, kr = src('Coat Weight'), src('Coat Roughness')
    on = None
    if K.get('beside'):
        # the paving's material also draws the margin beside the tarmac (soil, moss, grass at the broken edge): the
        # film is the tarmac's; a little way out (the low of the edge's drop holds water) the wet look is the kit's again
        on = m('SUBTRACT', 1.0, smooth(absd, half_width + K['beside'][0], half_width + K['beside'][1]))
        stand = m('MULTIPLY', stand, on)
    # the road is wet everywhere in this rain: where the kit's own wander lets it dry (its coat falls to 0 in patches of
    # metres: "wet and dry by turns") the water still lies in the grain
    wet_share = m('MAXIMUM', kw, m('MULTIPLY', level if on is None else m('MULTIPLY', level, on), K['all_wet']))
    lying = m('MULTIPLY', wet_share, K['grain_weight'])
    not_standing = m('SUBTRACT', 1.0, stand)
    weight = m('ADD', m('MULTIPLY', lying, not_standing), stand, clamp=True)
    covered = weight if on is None else m('MULTIPLY', weight, on)           # the share of the stone that has water on it
    if K.get('sheen_by_wet'):
        # water lying IN the grain mirrors with a share of its face (grain_weight: the heads of the stones stand
        # out of it and break the mirror), but the stone under and between it is as wet as under a standing film: its
        # own pale sheen stays down by the share that is WET, not by the share that mirrors
        wet = m('ADD', m('MULTIPLY', wet_share, not_standing), stand, clamp=True)
        covered = wet if on is None else m('MULTIPLY', wet, on)
    pos = N.new('ShaderNodeCombineXYZ')
    L.new(s, pos.inputs[0]), L.new(d, pos.inputs[1])
    pos.inputs[2].default_value = float(seed) + 3.1
    ruffle = smooth(noise(pos.outputs[0], 2.3, 3.0), 0.3, 0.7)             # where the rain and the air move it more
    r_water = m('ADD', m('MULTIPLY', ruffle, K['water_rough'][1] - K['water_rough'][0]), K['water_rough'][0])
    if deep is not None:
        dr = K['deep_rough']
        r_deep = m('ADD', m('MULTIPLY', ruffle, float(dr[1]) - float(dr[0])), float(dr[0]))
        r_water = m('ADD', m('MULTIPLY', r_water, m('SUBTRACT', 1.0, deep)), m('MULTIPLY', r_deep, deep))
    gr = K['grain_rough']
    gr = (float(gr), 1.0) if isinstance(gr, (int, float)) else (float(gr[0]), float(gr[1]))
    r_grain = m('MINIMUM', m('MAXIMUM', kr, gr[0]), gr[1])
    if cav is not None and K.get('grain_pit'):
        r_grain = m('MAXIMUM', m('ADD', r_grain, m('MULTIPLY', m('SUBTRACT', 0.5, m('MINIMUM', m('MAXIMUM', cav.outputs[0], 0.0), 1.0)), 2.0 * float(K['grain_pit']))), 0.04)
    if on is not None:
        r_grain = m('ADD', m('MULTIPLY', r_grain, on), m('MULTIPLY', kr, m('SUBTRACT', 1.0, on)))
    if height is not None and K.get('patch_weight', 1.0) < 1.0:


        proud = m('MULTIPLY', smooth(height.outputs[0], K['patch_proud'][0], K['patch_proud'][1]), m('SUBTRACT', 1.0, stand))
        weight = m('MULTIPLY', weight, m('SUBTRACT', 1.0, m('MULTIPLY', proud, 1.0 - K['patch_weight'])))
        r_grain = m('ADD', r_grain, m('MULTIPLY', proud, max(0.0, K['patch_rough'] - (gr[1] if gr[1] < 1.0 else gr[0]))))
    rough = m('ADD', m('MULTIPLY', r_grain, m('SUBTRACT', 1.0, stand)), m('MULTIPLY', r_water, stand))
    if K.get('under', 1.0) < 1.0:
        # A dry rough stone seen along the road shines pale with the whole sky (its own sheen at a grazing angle).
        # Under a face of water it does not: the light reaches it steeply, bent by the water, and stone against
        # water mirrors a tenth of stone against air.  So a wet road is dark where its water mirrors trees.  The
        # shader's coat does not bend the light: take the stone's sheen down by the share of water over it.
        sp = p.inputs['Specular IOR Level']
        s0 = sp.links[0].from_socket if sp.is_linked else float(sp.default_value)
        L.new(m('MULTIPLY', s0, m('SUBTRACT', 1.0, m('MULTIPLY', covered, 1.0 - K['under']))), sp)
    L.new(weight, p.inputs['Coat Weight'])
    L.new(rough, p.inputs['Coat Roughness'])
    if K.get('rain') and pud is not None and not p.inputs['Coat Normal'].is_linked:
        try:
            import sim as _kit_sim                                          # the kit's keyed 4D noise (sim._noise4, sim._drift)
            amp, size, per_s = (float(x) for x in K['rain'])
            sp, xy = N.new('ShaderNodeSeparateXYZ'), N.new('ShaderNodeCombineXYZ')
            L.new(geo.outputs['Position'], sp.inputs[0])
            L.new(sp.outputs[0], xy.inputs[0]), L.new(sp.outputs[1], xy.inputs[1])
            n4 = _kit_sim._noise4(nt, xy.outputs[0], size, 2.0, 0.55, float(seed) * 1.7, per_s)
            n4.label = 'ROAD film rain'
            carry = m('MULTIPLY', pud, level if on is None else m('MULTIPLY', level, on))
            # the bump reads its height three times: only the noise hangs on it (with the film's level on it too the
            # shader ran out of stack and the road rendered black); where the film carries a ring is mixed in after it
            bp = N.new('ShaderNodeBump')
            bp.inputs['Distance'].default_value = 1.0
            L.new(m('MULTIPLY', n4.outputs['Fac'], amp), bp.inputs['Height'])
            mixn = N.new('ShaderNodeMix')
            mixn.data_type = 'VECTOR'
            L.new(carry, mixn.inputs['Factor'])
            L.new(geo.outputs['Normal'], mixn.inputs[4])
            L.new(bp.outputs['Normal'], mixn.inputs[5])
            nrm = N.new('ShaderNodeVectorMath')
            nrm.operation = 'NORMALIZE'
            L.new(mixn.outputs[1], nrm.inputs[0])
            L.new(nrm.outputs['Vector'], p.inputs['Coat Normal'])
        except Exception as e:                                              # never at the cost of the film
            print("ROAD film: no rain ruffle on %s (%s)" % (mat.name, e))
    mat['road_film'] = repr(sorted(K.items()))
    print("ROAD film on %s: half width %.2f, hold hook %s, %s" % (mat.name, half_width, hold is not None, mat['road_film']))
    try:
        tarmac_tone(mat, half_width, seed=seed, tone=K.get('tone'))
    except Exception as e:                                                  # never at the cost of the film
        print("ROAD tone: %s left as it is (%s)" % (mat.name, e))
    return K


def tarmac_tone(mat, half_width, seed=5.0, tone=None):
    """The tarmac's own tone by place (FILM `tone`): streaks along the way and blotches, multiplied into the colour the
    paving gives, on the tarmac only (the margin's soil and grass keep theirs).  Wet or dry; once per material."""
    tone = FILM.get('tone') if tone is None else tone
    nt = mat.node_tree if mat is not None else None
    if nt is None or not tone or mat.get('road_tone'):
        return None
    ps = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']
    p = next((n for n in ps if n.inputs['Coat Weight'].is_linked), ps[0] if ps else None)
    if p is None or not p.inputs['Base Color'].is_linked:
        return None
    N, L = nt.nodes, nt.links

    def m(op, a, b=None, clamp=False):
        n = N.new('ShaderNodeMath')
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = float(v)
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    def attr(name):
        n = N.new('ShaderNodeAttribute')
        n.attribute_name = name
        return n.outputs['Fac']

    s, d = attr('s'), attr('d')
    k = None
    for (along, across), amp, salt, detail in (((4.0, 0.30), float(tone[0]), 61.7, 2.0), ((1.2, 1.2), float(tone[1]), 67.1, 3.0)):
        v = N.new('ShaderNodeCombineXYZ')
        L.new(m('DIVIDE', s, along), v.inputs[0])
        L.new(m('DIVIDE', d, across), v.inputs[1])
        v.inputs[2].default_value = float(seed) + salt
        n = N.new('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = 1.0, detail, 0.55
        L.new(v.outputs[0], n.inputs['Vector'])
        q = m('MULTIPLY', m('SUBTRACT', n.outputs['Fac'], 0.5), 4.0 * amp)
        k = q if k is None else m('ADD', k, q)
    mr = N.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = float(half_width) - 0.05, float(half_width) + 0.2
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 1.0, 0.0
    L.new(m('ABSOLUTE', d), mr.inputs['Value'])
    k = m('ADD', 1.0, m('MULTIPLY', m('MINIMUM', m('MAXIMUM', k, -0.42), 0.30), mr.outputs['Result']))
    mix = N.new('ShaderNodeMixRGB')
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Fac'].default_value = 1.0
    L.new(p.inputs['Base Color'].links[0].from_socket, mix.inputs['Color1'])
    L.new(k, mix.inputs['Color2'])
    L.new(mix.outputs['Color'], p.inputs['Base Color'])
    mat['road_tone'] = repr(tuple(tone))
    print("ROAD tone on %s: streaks %.2f, blotches %.2f" % (mat.name, tone[0], tone[1]))
    return tone


POND_ROUGH = 0.05           # the face of standing water in rain between its rings (the kit: 0, a still mirror)


def soft_pond(mat, rough=POND_ROUGH):
    """A sheet of standing water in rain is never still: the kit's pond is a perfect mirror between its rings (sharp
    and burnt under a bright sky).  Give its two faces the least roughness of rained-on water."""
    if mat is None or mat.node_tree is None:
        return 0
    n = 0
    for nd in mat.node_tree.nodes:
        if nd.type == 'BSDF_PRINCIPLED' and not nd.inputs['Roughness'].is_linked and nd.inputs['Roughness'].default_value < rough:
            nd.inputs['Roughness'].default_value = rough
            n += 1
    print("ROAD pond %s: %d faces at roughness %.3f" % (mat.name, n, rough))
    return n
# <<< FILM


def build_wet(C, P, water):
    """Rain rings on the standing water, then the wet look of the paving, then the film by place, last."""
    res = wet.pond(water, depth=C.water, name='ROADA_pond', rain_mm_h=RAIN_MM_H, seed=SEED, ripple=POND_RIPPLE, shore=POND_SHORE)
    soft_pond(res.get('material'))
    wet.wetten(P.material, amount=WET_AMOUNT, cavity=WET_CAVITY, uneven=WET_UNEVEN)
    water_film(P.material, W.ROAD_WIDTH / 2, seed=float(SEED))
    return res


def fill_course_slots(rain):

    tones = dict(asphalt=(0.060, 0.060, 0.058), patch=(0.040, 0.040, 0.040), mud=(0.110, 0.080, 0.050), water=(0.045, 0.045, 0.043))
    done = []
    for kind, rgb in tones.items():
        m = bpy.data.materials.get('COURSE_' + kind)
        if m is None or m.use_nodes:
            continue                                               # not there, or somebody has filled it already
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        k = 0.6 if rain else 1.0
        b.inputs['Base Color'].default_value = (rgb[0] * k, rgb[1] * k, rgb[2] * k, 1.0)
        b.inputs['Roughness'].default_value = (0.35 if rain else 0.85) if kind != 'mud' else (0.55 if rain else 0.9)
        done.append(m.name)
    return done


def tame_tufts(P):

    name = (getattr(P, 'scatter', None) or {}).get('tufts', (None,))[0]
    ob = bpy.data.objects.get(name or (P.name + '_tufts'))
    if ob is None or ob.data.attributes.get('pd') is None or ob.data.attributes.get('size') is None:
        print("ROADA tufts: none found, nothing changed")
        return 0
    me = ob.data
    n = len(me.vertices)
    d, size = np.empty(n, np.float32), np.empty(n, np.float32)
    me.attributes['pd'].data.foreach_get('value', d)
    me.attributes['size'].data.foreach_get('value', size)
    hw = W.ROAD_WIDTH / 2
    on = np.abs(d) < hw - 0.3                                           # in a crack of the tarmac, not at its edge
    worn = on & (np.abs(d) > TUFT_TRACK[0]) & (np.abs(d) < TUFT_TRACK[1])
    size = np.where(worn, 0.001, np.where(on, size * TUFT_CROP, size)).astype(np.float32)
    me.attributes['size'].data.foreach_set('value', size)
    me.update()
    print("ROADA tufts: %d in cracks, %d of them worn off where wheels run, the rest cropped to %.2f; %d at the edges as they were" % (
        int(on.sum()), int(worn.sum()), TUFT_CROP, int((~on).sum())))
    return int(worn.sum())


def ragged_edge_tufts(P):

    name = (getattr(P, 'scatter', None) or {}).get('tufts', (None,))[0]
    ob = bpy.data.objects.get(name or (P.name + '_tufts'))
    at = ob.data.attributes if ob is not None else None
    if ob is None or at.get('pd') is None or at.get('ps') is None or at.get('size') is None:
        print("ROADA edge tufts: none found, nothing changed")
        return 0
    me = ob.data
    n = len(me.vertices)
    s, d, size = np.empty(n, np.float32), np.empty(n, np.float32), np.empty(n, np.float32)
    at['ps'].data.foreach_get('value', s)
    at['pd'].data.foreach_get('value', d)
    at['size'].data.foreach_get('value', size)
    hw = W.ROAD_WIDTH / 2
    edge = np.abs(d) >= hw - 0.3
    rng = np.random.default_rng(SEED + 97)
    k = np.ones(n)
    bare = np.zeros(n, bool)
    for side in (-1.0, 1.0):
        sel = edge & (np.sign(d) == side)
        if not sel.any():
            continue
        x = s[sel].astype(float)
        slow = _waves(rng, x, (47.0, 19.0), 1.0)                         # stretches where the verge is rank, and where it is poor
        clump = _waves(rng, x, (6.1, 2.3, 0.9), 1.0)                     # clumps a stride long
        each = rng.uniform(0.0, 1.0, len(x))
        kk = np.clip(1.0 + 0.45 * slow + 0.55 * clump, 0.3, 1.7) * (0.75 + 0.5 * each)
        gap = _waves(rng, x, (13.0, 4.7, 1.7), 1.0) + 0.25 * slow       # where it has been run over or broken away
        low = gap < -0.42
        kk = np.where(low, kk * np.where(each < 0.72, 0.0, 0.35), kk)
        k[sel], bare[sel] = kk, low & (each < 0.72)
    size = np.where(edge, np.where(bare, 0.001, size * k), size).astype(np.float32)
    at['size'].data.foreach_set('value', size)
    me.update()
    print("ROADA edge tufts: %d along the edges, sizes x %.2f .. %.2f, %d gone where the edge is run over or broken away" % (
        int(edge.sum()), float(k[edge].min()), float(k[edge].max()), int(bare.sum())))
    return int(bare.sum())


TUFT_TRACK = (0.3, 1.3)         # |d| between which wheels run on this road (ordinary traffic and the stage's line)
TUFT_CROP = 0.55                # what is left of a crack tuft's height elsewhere on the tarmac


def build():
    C = base.course_of()
    coll = _coll()
    rain = base.wet()
    wet.dry(0.0 if rain else 1.0)
    ground = build_ground(C, coll)
    water = build_water(C, coll)
    P, kinds = build_paving(C, ground)
    if rain:
        build_wet(C, P, water)
    else:
        wet.pond(water, depth=C.water, name='ROADA_pond')          # dry: the kit hides the sheets
        try:
            tarmac_tone(P.material, W.ROAD_WIDTH / 2, seed=float(SEED))   # the surface's own: the same streaks under a dry sky
        except Exception as e:
            print("ROAD tone: left as it is (%s)" % e)
    build_loose(C, coll, rain)
    fill_course_slots(rain)
    try:
        tame_tufts(P)
    except Exception as e:                                         # never at the cost of the road
        print("ROADA tufts: left as the kit made them (%s)" % e)
    try:
        ragged_edge_tufts(P)
    except Exception as e:
        print("ROADA edge tufts: left as the kit made them (%s)" % e)
    return coll


JUNCTION_S = W.place_rows(JUNCTION_S)
POTHOLE = next(((f['s'], f['d']) for f in W.COURSE['features'] if f['kind'] == 'pothole'), POTHOLE)
PATCH_STRETCHES, NEEDLE_AT, OIL_AT = W.place_rows(PATCH_STRETCHES, (0, 1)), W.place_rows(NEEDLE_AT, (0, 1)), W.place_rows(OIL_AT)
WASH_AT, RUT_AT, LEAF_ROOMS = W.place_rows(WASH_AT, (0, 1)), W.place_rows(RUT_AT, (0, 1)), W.place_rows(LEAF_ROOMS, (0, 1))


RUT_AT = W.place_rows(RUT_AT, (), d=(2,))
