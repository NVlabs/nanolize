"""Generate the continuation of the road through the ford."""
import math
import os
import sys

import bpy
import numpy as np

for _p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"), os.path.dirname(os.path.abspath(__file__))):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import base
import channels
import course
import paving
import wet
import world as W
import region_roadb_things as T
import region_roada as RA

ID = "ROADB"
SEED = 5
S0 = base.S_SPLIT                      # 640 m: ROADA owns the route below
# ---- the ground --------------------------------------------------------------------------------------------
NEAR, FAR, PIECE = 45.0, 420.0, 50.0             # pieces of 50 m: 15 of road, 15 of each side


WIN_GRID, WIN_AHEAD, WIN_BEHIND = None, 40.0, 10.0
# ---- the paving: two stretches, each its own material: the first keeps history maps of 2 cm cells (a stretch
# under 327 m), the second, 3 cm, holds the braking zone, the bend and the tunnel. A third costs 12 s of build.
STRETCHES = (("a", S0, 940.0, 51), ("b", 940.0, None, 52))


WET_AMOUNT = float(getattr(RA, 'WET_AMOUNT', 0.64))
WET_UNEVEN = float(getattr(RA, 'WET_UNEVEN', 0.35))
WET_CAVITY = float(getattr(RA, 'WET_CAVITY', 0.8))
TRACK_WEAR = tuple(getattr(RA, 'TRACK_WEAR', (0.09, -0.22, 0.55)))
CENTRE_TONE = tuple(getattr(RA, 'CENTRE_TONE', (-0.16, 0.05)))


CRACKS = dict(long=0.15, cross=30.0, alligator=0.04, edge=0.15, block=0.06)
PATCHES_PER_100M = 1.0
EDGE_GRASS = 0.7                       # tufts leaning over the tarmac's edge (the kit's lane had 0.9: an even row)
TAR_SHARE = 0.1
ROAD_W = W.ROAD_WIDTH
# ---- the events of the continuation (s in metres along the route) ---------------------------------------------
FORD_S, FORD_HALF = 726.3, 5.0
LOG_S0, LOG_S1, LOG_STACK_S = 790.0, 900.0, 865.4      # forwarders: out of the clear-cut (right), over to the stack (left)
YUMP_S = 926.2
SCRAPES = ((931.6, 933.5, 0.12, 0.02), (932.3, 935.0, -0.21, -0.015), (934.1, 935.0, 0.36, 0.0),     # (s from, s to, d, drift)
           (936.4, 938.1, -0.05, 0.03), (933.0, 933.8, -0.43, 0.0))
BRAKE_S0, BRAKE_S1 = 965.0, 1015.0
BEND_S0, BEND_S1 = 1017.0, 1048.0
CULVERT_S = 1031.3
LEAF_S0, LEAF_S1 = 1034.0, 1050.0
TUNNEL_S0 = 1068.0
# ---- counts ---------------------------------------------------------------------------------------------------
N_LEAVES, N_LEAVES_FILM = 2400, 2600
N_TWIGS, N_CONES = 110, 40
N_BARK = 40
N_LUG_RUNS = 14
N_CLODS = 260
N_BRANCH = 3
N_LEAF_PILES = 5
N_MOSS_LIFTED = 4
RAIN_MM_H = 6.0
SHORE_PUDDLE, SHORE_FORD = 0.0045, 0.022
PILE_LEAVES = 420
RUBBER_WET = 1.0
SKID_WET = 1.0
LEAF_LANES = 0.55
LEAF_FILM_WET = 0.5
LEAF_SIZE = 0.82
                                       # hand-sized chips beside ROADA's birch leaves of 4 to 7 cm

SKIDS = (dict(s=BRAKE_S0 + 4.0, d=0.05, length=31.0, gauge=1.55, width=0.21, strength=0.85, veer=-0.25),    # the braking marks: the paving
         dict(s=BRAKE_S0 + 17.0, d=-0.22, length=24.0, gauge=1.5, width=0.19, strength=0.7, veer=0.3),      # draws them, the overlay breaks
         dict(s=BRAKE_S0 + 26.0, d=0.3, length=19.0, gauge=1.62, width=0.23, strength=0.6, veer=-0.5))      # the water's film over them
SKID_FILM = 0.45                       # how much of the water's mirror stays over a braking mark (rubber sheds water)
FWD_S = (793.0, 797.0, 803.0, 812.0, 835.0, 850.0, 857.0, 862.0, 866.0)     # the forwarder's way along the road: s ...
FWD_D = (-2.7, -1.5, -0.35, 0.05, -0.1, 0.1, 0.7, 1.7, 2.7)                   # ... and d of its middle (lugs, clods, the clay film)

BARK_SHRINK = (0.30, 0.85)             # bark strips: f695 showed them as pale planks half a metre long on the wet road
N_BARK_SHREDS = 170                    # shreds and crumbs of bark round the strips and under the grapple's swing
N_MOSS_TUFTS = 330                     # moss that stands up on the centre strip of the tunnel (the strip was flat green paint)
MOSS_WET = 0.62
N_NEEDLE_TWIGS = 260                   # spruce twiglets and cone scales in the needle drifts of the tunnel
HOLLOWS = [f for f in W.COURSE.get('features', []) if f.get('kind') == 'hollow' and float(f.get('s', 0.0)) >= S0]   # the wheel-track puddles

OUT = os.path.dirname(os.path.abspath(base.__file__))


# ================================================================ helpers
def _coll(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    par = parent or bpy.context.scene.collection
    if c.name not in par.children:
        par.children.link(c)
    return c


def _attr(me, name):
    a = me.attributes.get(name)
    v = np.empty(len(a.data), np.float32)
    a.data.foreach_get('value', v)
    return v


def _car_path(C):

    try:
        D = channels.load(os.path.join(OUT, 'data'))
        fr = np.arange(1, W.FRAMES + 1, 4)
        s = np.array([float(np.atleast_1d(D.frame('path', float(f)))[0]) for f in fr])
    except Exception as e:
        print("ROADB path: no data (%s), taking world.VT" % e)
        t, v = np.array([a for a, _ in W.VT]), np.array([b for _, b in W.VT])
        tt = np.arange(0.0, W.SECONDS + 1e-6, 1.0 / 6.0)
        vv = np.interp(tt, t, v)
        s = W.S_START + np.concatenate([[0.0], np.cumsum(0.5 * (vv[1:] + vv[:-1]) * np.diff(tt))])
        fr = 1 + tt * W.FPS
    s = np.maximum.accumulate(s)
    keep = s > S0 - WIN_AHEAD - 5.0
    if keep.sum() < 2:
        return None
    return [[int(round(f)), float(x)] for f, x in zip(fr[keep], s[keep])]


# ================================================================ 1. the ground
def ground(C, coll):
    path = _car_path(C) if WIN_GRID else None
    detail = dict(path=path, ahead=WIN_AHEAD, behind=WIN_BEHIND, grid=WIN_GRID) if (path and WIN_GRID) else None
    objs = course.mesh(C, near=NEAR, far=FAR, piece=PIECE, s0=S0, s1=None, detail=detail, collection=coll)
    return objs


# ================================================================ 2. the standing water
def water(C, coll):
    """The course's water sheets of this stretch (one call of course.water_mesh; the sheets below S_SPLIT are
    ROADA's and are taken out again). A sheet somebody else laid in this stretch is hidden: one water."""
    foreign = [o for o in bpy.data.objects if o.get('part') == 'water' and o.type == 'MESH']
    made = course.water_mesh(C, collection=coll)
    mine = []
    for o in made:
        s = _attr(o.data, 's')
        if 0.5 * (s.min() + s.max()) < S0:
            me = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.meshes.remove(me)
        else:
            o['s_mid'] = float(0.5 * (s.min() + s.max()))
            mine.append(o)
    for o in foreign:
        s = _attr(o.data, 's')
        if 0.5 * (s.min() + s.max()) >= S0:
            o.hide_render = o.hide_viewport = True
            print("ROADB water: hid %s (a second sheet over this stretch's water)" % o.name)
    return mine


# ================================================================ 3. the paving
def _history(P, C, s0, s1):

    inside = lambda s: s0 <= s < s1
    paving.cracks(P, long=CRACKS['long'], cross=CRACKS['cross'], alligator=CRACKS['alligator'], edge=CRACKS['edge'], block=CRACKS['block'])
    at, trenches = [], []
    if inside(CULVERT_S):                                    # the trench cut for the culvert, sunk; and the edge patched beside it
        trenches = [dict(s=CULVERT_S, width=1.15, depth=0.004, tone=0.25)]
        at += [dict(kind='patch', shape='blob', s=CULVERT_S + 2.6, d=1.25, length=1.6, width=0.9, height=-0.003, tone=0.1),
               dict(kind='patch', shape='rect', s=CULVERT_S - 3.4, d=-1.2, length=2.2, width=1.0, height=0.003, tone=0.6)]
    if inside(FORD_S):                                       # the ford's lips are mended again and again
        at += [dict(kind='patch', shape='blob', s=FORD_S - 6.4, d=0.7, length=2.2, width=1.3, height=0.003, tone=0.15),
               dict(kind='patch', shape='blob', s=FORD_S + 6.9, d=-0.6, length=2.6, width=1.5, height=0.003, tone=0.45),
               dict(kind='patch', shape='rect', s=FORD_S + 9.5, d=0.9, length=1.8, width=1.2, height=-0.003, tone=0.8)]
    for k, f in enumerate(HOLLOWS):
        if inside(f['s']):                                   # (its ragged outline and its seam break the clean oval of the course's hollow)
            at += [dict(kind='patch', shape='blob', s=f['s'] + (0.3, -0.5)[k % 2], d=f['d'], length=f['size'][0] * 0.62, width=f['size'][1] * 1.0,
                        height=-0.004, tone=(0.3, 0.65)[k % 2])]
    try:
        more = RA.clip_repairs(s0 + 2.0, s1 - 2.0)
        if more:
            print("ROADB repairs along the course: %d at s = %s" % (len(more), ", ".join("%.0f" % q['s'] for q in more)))
        at += more
    except Exception as e:
        print("ROADB repairs along the course left out (%s)" % e)
    try:
        paving.patches(P, per_100m=PATCHES_PER_100M, potholes=0.0, blobs=0.75, over_alligator=0.5, trenches=trenches, at=at)
    except Exception as e:
        print("ROADB patches by hand refused (%s): rules only" % e)
        paving.patches(P, per_100m=PATCHES_PER_100M, potholes=0.0, blobs=0.75, over_alligator=0.5)
    paving.seams(P, share=TAR_SHARE, patch_edges=0.3)
    bites = []
    if inside(CULVERT_S):                                    # the edge broken where the culvert settles: both sides
        bites = [dict(kind='bite', s=CULVERT_S + 0.4, side=1, length=1.9, depth=0.42),
                 dict(kind='bite', s=CULVERT_S - 0.7, side=-1, length=1.4, depth=0.34)]
    try:
        paving.edges(P, breakup=0.8, drop=0.035, bites=4.0, creep=0.8, grass=EDGE_GRASS, stones=0.7, at=bites)
    except Exception as e:
        print("ROADB bites by hand refused (%s): rules only" % e)
        paving.edges(P, breakup=0.8, drop=0.035, bites=4.0, creep=0.8, grass=EDGE_GRASS, stones=0.7)
    mud, silt = [], []
    if inside(LOG_S0):                                       # forwarders: out of the clear-cut on the right ...
        mud += [dict(s=LOG_S0 + 6.0, side=-1, length=78.0, dir=1, gauge=2.1, width=0.62, amount=1.0),
                dict(s=LOG_STACK_S + 3.0, side=1, length=34.0, dir=0, gauge=2.1, width=0.62, amount=0.9),   # ... to the stack on the left
                dict(s=LOG_S0 + 44.0, side=-1, length=30.0, dir=-1, gauge=2.1, width=0.62, amount=0.6)]
    if inside(FORD_S):                                       # where the ford's water stood and stands
        silt += [dict(s=FORD_S - 4.6, d=0.2, length=3.2, width=3.3, amount=1.0),
                 dict(s=FORD_S + 4.9, d=-0.3, length=4.4, width=3.4, amount=1.0),
                 dict(s=FORD_S + 9.2, d=0.5, length=3.0, width=1.5, amount=0.8),
                 dict(s=FORD_S + 13.4, d=-0.7, length=3.6, width=1.3, amount=0.7)]
    for hs, hd in ((890.4, 0.7), (1101.9, -0.6)):            # round the wheel-track puddles
        if inside(hs):
            silt += [dict(s=hs - 3.6, d=hd, length=1.6, width=1.0, amount=0.7), dict(s=hs + 3.7, d=hd, length=2.0, width=1.1, amount=0.8)]
    drag = [(max(a, s0), min(b, s1), sd) for a, b, sd in paving.bends(C) if b > s0 and a < s1 and min(b, s1) - max(a, s0) > 4.0]
    under_spruce = s1 > TUNNEL_S0
    paving.deposits(P, mud=mud, silt=silt, drag=drag, leaves=0.2 if under_spruce else 0.35, needles=0.6 if under_spruce else 0.2, grit=0.2)
    rubber, skids = [], []
    if inside(BRAKE_S0):                                     # the braking zone before the tight right: six dark lines
        rubber = [(BRAKE_S0, BRAKE_S1, 0.8), (BEND_S0, BEND_S1, 0.45)]
        skids = [dict(kind='skid', **q) for q in SKIDS]
    try:
        paving.marks(P, skids=0.25, rubber=rubber, at=skids)
    except Exception as e:
        print("ROADB marks by hand refused (%s): rules only" % e)
        paving.marks(P, skids=0.25, rubber=rubber)
    if base.wet() and SKID_WET < 1.0:


        try:
            n = 0
            for f in P.layers['marks']['features']:
                if f.get('kind') == 'skid':
                    f['strength'] = float(f.get('strength', 0.7)) * SKID_WET
                    n += 1
                elif f.get('kind') == 'rubber':                  # the darkened wheel tracks of the braking zone and the bend
                    f['strength'] = float(f.get('strength', 0.6)) * RUBBER_WET
            print("ROADB marks: %d skid marks at %.2f of their strength under water" % (n, SKID_WET))
        except Exception as e:
            print("ROADB marks left at full strength (%s)" % e)


def pave(C, objs):
    """Old narrow asphalt on the road pieces of this stretch, in two materials. Returns the list of Pavings."""
    out = []
    end = float(C.length) + 40.0
    for tag, a, b, seed in STRETCHES:
        b = end if b is None else b
        lo = a - (0.0 if a > S0 else 0.5)
        try:
            P = paving.Paving('asphalt_old', s=(lo, b), width=ROAD_W, seed=seed, name='%s_road_%s' % (ID, tag), verge='grass',
                              shoulder=0.0, margin=0.6, wear=TRACK_WEAR, mid=CENTRE_TONE)
        except Exception as e:
            print("ROADB paving: wear and mid refused (%s): without" % e)
            P = paving.Paving('asphalt_old', s=(lo, b), width=ROAD_W, seed=seed, name='%s_road_%s' % (ID, tag), verge='grass',
                              shoulder=0.0, margin=0.6)
        _history(P, C, a, b)
        paving.surface(objs, P)
        leaves_kind = list(C.kinds).index('leaves') if 'leaves' in C.kinds else None
        if leaves_kind is not None:                          # the leaf film lies ON the asphalt: the road under it is the paving's
            for ob in P.objects:
                if ob.get('part') != 'road':
                    continue
                me = ob.data
                kv, sv = me.attributes['kind'], _attr(me, 's')
                k = np.empty(len(kv.data), np.int32)
                kv.data.foreach_get('value', k)
                pts = (k == leaves_kind) & (sv >= P.s0 - 1e-3) & (sv <= P.s1 + 1e-3)
                if not pts.any():
                    continue
                vi = np.empty(len(me.loops), np.int32)
                me.loops.foreach_get('vertex_index', vi)
                n = np.empty(len(me.polygons), np.int32)
                me.polygons.foreach_get('loop_total', n)
                st = np.empty(len(me.polygons), np.int32)
                me.polygons.foreach_get('loop_start', st)
                face = np.add.reduceat(pts[vi].astype(np.int32), st) > 0
                idx = np.empty(len(me.polygons), np.int32)
                me.polygons.foreach_get('material_index', idx)
                slot = list(me.materials).index(P.material)
                idx[face] = slot
                me.polygons.foreach_set('material_index', idx)
                me.update()
                P.leaf_faces = getattr(P, 'leaf_faces', []) + [(ob, face)]
        out.append(P)
    return out


# ================================================================ the course's own material names
def _plain(name, rgb, rough):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if m.use_nodes and m.node_tree and len(m.node_tree.nodes) > 2:
        return m                                             # somebody (ROADA) has filled it already
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    return m


def course_materials(rain):
    """COURSE_asphalt, _patch, _mud, _leaves, _water: used if they exist and are filled, made plain if not. The
    paving lies over every road face, so these only show where a face escaped it."""
    r = 0.35 if rain else 0.85
    _plain("COURSE_asphalt", (0.030, 0.031, 0.033) if rain else (0.075, 0.075, 0.078), r)
    _plain("COURSE_patch", (0.022, 0.022, 0.024) if rain else (0.055, 0.055, 0.058), r)
    _plain("COURSE_mud", (0.040, 0.030, 0.020) if rain else (0.110, 0.085, 0.060), 0.55 if rain else 0.95)
    _plain("COURSE_leaves", (0.070, 0.040, 0.015) if rain else (0.160, 0.100, 0.040), 0.45 if rain else 0.9)
    _plain("COURSE_water", (0.02, 0.02, 0.02), 0.02)


# ================================================================ 6. the wet look
def ragged_shore(mat, reach, lobes=1.3, fine=0.6, seed=0.0):

    nt = mat.node_tree if mat is not None else None
    if nt is None or mat.get('roadb_shore'):
        return False
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    if out is None or not out.inputs['Surface'].is_linked:
        return False
    top = out.inputs['Surface'].links[0].from_node
    X = _Nodes(nt)
    dep = X.attr('wet_depth')
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    v = X.m('ADD', X.m('DIVIDE', dep, float(reach)),
            X.m('ADD', X.m('MULTIPLY', X.m('SUBTRACT', X.noise(geo.outputs['Position'], 2.3, 3.0, 3.0 + seed), 0.5), lobes),
                X.m('MULTIPLY', X.m('SUBTRACT', X.noise(geo.outputs['Position'], 13.0, 3.0, 7.0 + seed), 0.5), fine)))
    keep = X.smooth(v, 0.30, 0.62)
    if top.type == 'MIX_SHADER' and top.inputs[0].is_linked:                 # the kit's own shore: multiply its cover
        old = top.inputs[0].links[0].from_socket
        nt.links.new(X.m('MULTIPLY', old, keep), top.inputs[0])
    else:
        mixs, bare = nt.nodes.new('ShaderNodeMixShader'), nt.nodes.new('ShaderNodeBsdfTransparent')
        nt.links.new(keep, mixs.inputs[0]), nt.links.new(bare.outputs[0], mixs.inputs[1])
        nt.links.new(out.inputs['Surface'].links[0].from_socket, mixs.inputs[2])
        nt.links.new(mixs.outputs[0], out.inputs['Surface'])
    mat['roadb_shore'] = float(reach)
    return True


def wetting(pavings, sheets, C):
    for P in pavings:
        wet.wetten(P.material, WET_AMOUNT, uneven=WET_UNEVEN, cavity=WET_CAVITY)
        # the film by place, the same as on ROADA (same values, same seed: the lows run on across s = 640); before the
        # overlay, which takes the mirror away again where silt, bark dust and leaves lie
        RA.water_film(P.material, ROAD_W / 2, seed=float(RA.SEED))
    ford = [o for o in sheets if abs(o['s_mid'] - FORD_S) < 12.0]
    rest = [o for o in sheets if o not in ford]
    if ford:                                                 # the ford: brown, opaque within a few centimetres
        res = wet.pond(ford, depth=C.water, name=ID + '_ford', rain_mm_h=RAIN_MM_H, clarity=0.12, murk=(0.21, 0.16, 0.10), seed=SEED)
        RA.soft_pond(res.get('material'))
        try:
            ragged_shore(res.get('material'), SHORE_FORD, lobes=1.5, fine=0.5, seed=1.0)
        except Exception as e:
            print("ROADB shore of the ford left as it was (%s)" % e)
    if rest:
        res = wet.pond(rest, depth=C.water, name=ID + '_puddle', rain_mm_h=RAIN_MM_H, clarity=0.35, seed=SEED + 1)
        RA.soft_pond(res.get('material'))
        try:
            ragged_shore(res.get('material'), SHORE_PUDDLE, seed=2.0)
        except Exception as e:
            print("ROADB shore of the puddles left as it was (%s)" % e)


# ================================================================ 4. the overlay: what lies ON the asphalt, in (s, d)
class _Nodes:
    """Short hands for shader nodes of one tree."""

    def __init__(self, nt):
        self.nt, self.N, self.L = nt, nt.nodes, nt.links

    def put(self, sock, v):
        if isinstance(v, (int, float)):
            sock.default_value = float(v)
        elif isinstance(v, (tuple, list)):
            sock.default_value = (*v, 1.0) if len(v) == 3 and len(sock.default_value) == 4 else v
        else:
            self.L.new(v, sock)

    def m(self, op, a, b=None, c=None, clamp=False):
        n = self.N.new('ShaderNodeMath')
        n.operation, n.use_clamp = op, clamp
        for k, v in enumerate((a, b, c)):
            if v is not None:
                self.put(n.inputs[k], v)
        return n.outputs[0]

    def attr(self, name):
        n = self.N.new('ShaderNodeAttribute')
        n.attribute_name = name
        return n.outputs['Fac']

    def smooth(self, x, a, b):
        """0 below a, 1 above b (a < b; a and b may be sockets)."""
        n = self.N.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        self.put(n.inputs['Value'], x), self.put(n.inputs['From Min'], a), self.put(n.inputs['From Max'], b)
        return n.outputs['Result']

    def window(self, x, a0, a1, b0, b1):
        return self.m('MULTIPLY', self.smooth(x, a0, a1), self.m('SUBTRACT', 1.0, self.smooth(x, b0, b1)))

    def noise(self, vec, scale, detail=3.0, w=0.0, rough=0.55):
        n = self.N.new('ShaderNodeTexNoise')
        n.noise_dimensions = '4D'
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = scale, detail
        n.inputs['Roughness'].default_value, n.inputs['W'].default_value = rough, w
        self.L.new(vec, n.inputs['Vector'])
        return n.outputs['Fac']

    def mix(self, fac, a, b):
        n = self.N.new('ShaderNodeMixRGB')
        self.put(n.inputs[0], fac), self.put(n.inputs[1], a), self.put(n.inputs[2], b)
        return n.outputs[0]

    def mixv(self, fac, a, b):                                # a + fac * (b - a) for numbers
        return self.m('ADD', self.m('MULTIPLY', a, self.m('SUBTRACT', 1.0, fac)), self.m('MULTIPLY', b, fac))

    def ramp(self, fac, stops):
        r = self.N.new('ShaderNodeValToRGB')
        el = r.color_ramp.elements
        el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1.0)
        el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1.0)
        for p, c in stops[1:-1]:
            el.new(p).color = (*c, 1.0)
        self.L.new(fac, r.inputs[0])
        return r.outputs[0]


def _tide_wobble(s, d):
    """Metres by which the flood's line lies higher or lower from place to place (wind, the wash of a passing car):
    the same function for the shader's band (overlay) and for the things laid along it (tide_debris)."""
    return sum(amp * np.sin(kd * d + ks * s + ph) for amp, kd, ks, ph in TIDE)


TIDE = ((0.0045, 0.9, 0.0, 0.8), (0.0030, 2.9, 0.31, 0.0), (0.0020, 6.3, 0.9, 1.3), (0.0025, 0.0, 1.7, 2.0), (0.0012, 11.7, 2.3, 0.4))


def _k(rgb, k):
    return tuple(c * k for c in rgb)


def overlay(P, C, rain, ford_level, puddles=()):
    """Lay on the paving's finished material (dry, or wet: after wet.wetten) what the events of this road left on
    it, each from its cause and in the road's own coordinates (the ground's attributes s and d, and the height above
    the ford's water for what a flood leaves). Colours are given dry and wet; `film` is how much of the water's
    mirror stays over the layer."""
    nt = P.material.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        print("ROADB overlay: %s has no Principled BSDF, left as it is" % P.material.name)
        return
    X = _Nodes(nt)
    s, d = X.attr('s'), X.attr('d')
    vec_n = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(s, vec_n.inputs[0]), nt.links.new(d, vec_n.inputs[1])
    vec = vec_n.outputs[0]
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geo.outputs['Position'], sep.inputs[0])
    z = sep.outputs[2]
    absd = X.m('ABSOLUTE', d)

    def src(name, default):
        i = bsdf.inputs[name]
        return i.links[0].from_socket if i.is_linked else (tuple(i.default_value)[:3] if hasattr(i.default_value, '__len__') else float(i.default_value))
    col, rough = src('Base Color', None), src('Roughness', 0.5)
    films = [k for k in ('Coat Weight', 'Specular IOR Level') if bsdf.inputs[k].is_linked]
    film = {k: bsdf.inputs[k].links[0].from_socket for k in films}
    bumps = []                                                # (mask, metres)

    def lay(mask, c_dry, c_wet, r_dry, r_wet, keep, cover=0.92):
        nonlocal col, rough
        c = c_wet if rain else c_dry
        f = X.m('MULTIPLY', mask, cover, clamp=True)
        col = X.mix(f, col, c)
        rough = X.mixv(f, rough, r_wet if rain else r_dry)
        for k in films:                                       # the water's mirror over it: kept, or taken away
            film[k] = X.m('MULTIPLY', film[k], X.m('SUBTRACT', 1.0, X.m('MULTIPLY', f, 1.0 - keep)))

    # the two cleaner lines that wheels keep: 1 between the tracks and at the edges, less in them
    def tracks(low):
        t = X.m('SUBTRACT', 1.0, X.smooth(X.m('ABSOLUTE', X.m('SUBTRACT', absd, 0.8)), 0.14, 0.42))
        return X.m('SUBTRACT', 1.0, X.m('MULTIPLY', t, 1.0 - low))

    lo, hi = P.s0, P.s1
    # ---- the ford: silt where the flood stood, finest and palest lowest down; two lines of what floated ------------
    if lo < FORD_S < hi and ford_level is not None:
        near = X.window(s, FORD_S - 17.0, FORD_S - 12.0, FORD_S + 15.0, FORD_S + 21.0)
        n1, n2 = X.noise(vec, 0.8, 3.0, 1.0), X.noise(vec, 7.0, 4.0, 2.0)
        zrel = X.m('SUBTRACT', z, ford_level)
        zw = X.m('ADD', zrel, X.m('MULTIPLY', X.m('SUBTRACT', n1, 0.5), 0.06))       # lobes: a fan, not a band along the waterline
        silt = X.m('MULTIPLY', near, X.m('SUBTRACT', 1.0, X.smooth(zw, 0.006, 0.058)))
        silt = X.m('MULTIPLY', silt, X.m('ADD', 0.45, X.m('MULTIPLY', n2, 0.9)), clamp=True)
        rill = X.noise(vec, 22.0, 2.0, 3.0)                    # the fine runnels of water that left it
        c_dry = X.ramp(rill, [(0.3, (0.185, 0.155, 0.110)), (0.7, (0.280, 0.240, 0.180))])
        c_wet = X.ramp(rill, [(0.3, (0.085, 0.062, 0.038)), (0.7, (0.150, 0.115, 0.072))])
        lay(silt, c_dry, c_wet, 0.88, 0.42, 0.4, cover=0.95)
        if rain:                                               # the soaked margin: mud that shines like the water, in tongues,
            zs = X.m('ADD', zrel, X.m('ADD', X.m('MULTIPLY', X.m('SUBTRACT', X.noise(vec, 1.1, 3.0, 6.0), 0.5), 0.034),   # so the eye finds no straight waterline
                                      X.m('MULTIPLY', X.m('SUBTRACT', X.noise(vec, 6.0, 3.0, 7.0), 0.5), 0.010)))
            soaked = X.m('MULTIPLY', near, X.m('SUBTRACT', 1.0, X.smooth(zs, 0.001, 0.012)))
            lay(soaked, (0.150, 0.115, 0.070), (0.150, 0.115, 0.070), 0.5, 0.08, 1.0, cover=0.92)     # the colour of the water it borders
        wob = None                                              # = _tide_wobble(s, d)
        for amp, kd, ks, ph in TIDE:
            term = X.m('MULTIPLY', X.m('SINE', X.m('ADD', X.m('MULTIPLY_ADD', d, kd, ph), X.m('MULTIPLY', s, ks))), amp)
            wob = term if wob is None else X.m('ADD', wob, term)
        for height, strength, salt in ((0.052, 1.0, 4.0), (0.090, 0.5, 5.0)):      # the last flood, and an older, higher one
            t = X.m('ABSOLUTE', X.m('SUBTRACT', X.m('SUBTRACT', zrel, wob), height))
            band = X.m('SUBTRACT', 1.0, X.smooth(t, 0.0010, 0.0040 if strength == 1.0 else 0.0065))

            gap = X.smooth(X.noise(vec, 3.3, 4.0, salt), 0.40, 0.60) if strength == 1.0 else X.smooth(X.noise(vec, 2.2, 4.0, salt), 0.46, 0.62)
            band = X.m('MULTIPLY', X.m('MULTIPLY', band, near), X.m('MULTIPLY', gap, strength))      # the older one: faint, in pieces
            lay(band, (0.075, 0.055, 0.035), (0.022, 0.016, 0.010), 0.9, 0.6, 0.25)
    # ---- the wheel-track puddles: a fringe of silt on the part of the hollow that the water does not cover ---------
    for k, pd in enumerate(puddles):
        if not lo < pd['s'] < hi:
            continue
        near = X.m('MULTIPLY', X.window(s, pd['s0'] - 3.5, pd['s0'] - 0.5, pd['s1'] + 0.5, pd['s1'] + 3.5),
                   X.window(d, pd['d0'] - 1.0, pd['d0'] - 0.2, pd['d1'] + 0.2, pd['d1'] + 1.0))
        n1, n2 = X.noise(vec, 1.3, 3.0, 31.0 + k), X.noise(vec, 9.0, 4.0, 41.0 + k)
        zw = X.m('ADD', X.m('SUBTRACT', z, pd['level']), X.m('MULTIPLY', X.m('SUBTRACT', n1, 0.5), 0.034))
        silt = X.m('MULTIPLY', near, X.m('SUBTRACT', 1.0, X.smooth(zw, 0.002, 0.028)))
        silt = X.m('MULTIPLY', silt, X.m('ADD', 0.4, X.m('MULTIPLY', n2, 0.9)), clamp=True)
        lay(silt, (0.185, 0.155, 0.110), (0.095, 0.072, 0.045), 0.88, 0.45, 0.4, cover=0.85)
    # ---- the logging stretch: bark dust and crumbs ground into the surface, most by the stack ---------------------
    if lo < LOG_S1 and hi > LOG_S0:
        zone = X.window(s, LOG_S0 - 4.0, LOG_S0 + 8.0, LOG_S1 - 6.0, LOG_S1 + 8.0)
        stack = X.m('MULTIPLY', X.window(s, LOG_STACK_S - 14.0, LOG_STACK_S - 5.0, LOG_STACK_S + 11.0, LOG_STACK_S + 20.0), X.smooth(d, -0.9, 1.3))
        n1, n3 = X.noise(vec, 0.5, 4.0, 6.0), X.noise(vec, 16.0, 3.0, 7.0)
        amount = X.m('ADD', X.m('MULTIPLY', zone, 0.5), X.m('MULTIPLY', stack, 0.7))
        dust = X.m('MULTIPLY', X.m('MULTIPLY', amount, X.smooth(n1, 0.36, 0.68)), X.m('ADD', 0.35, X.m('MULTIPLY', n3, 0.9)), clamp=True)
        dust = X.m('MULTIPLY', dust, tracks(0.35))
        lay(dust, (0.150, 0.085, 0.045), (0.052, 0.029, 0.016), 0.92, 0.6, 0.55, cover=0.75)
        # clay smeared in the forwarder's two wheel lines where it joined the road (its way lies on the centre there)
        smear = X.m('MULTIPLY', X.window(s, 796.0, 802.0, 822.0, 850.0), X.m('SUBTRACT', 1.0, X.smooth(X.m('ABSOLUTE', X.m('SUBTRACT', absd, 1.05)), 0.2, 0.42)))
        smear = X.m('MULTIPLY', smear, X.m('ADD', 0.25, X.m('MULTIPLY', X.smooth(n1, 0.3, 0.6), 0.75)))
        smear = X.m('MAXIMUM', smear, X.m('MULTIPLY', X.window(s, 852.0, 857.0, 866.0, 872.0), X.m('MULTIPLY', X.smooth(d, -0.6, 0.6), X.smooth(n3, 0.3, 0.55))))
        lay(smear, (0.200, 0.150, 0.090), (0.085, 0.060, 0.036), 0.9, 0.42, 0.5, cover=0.9)


        try:
            fc = nt.nodes.new('ShaderNodeFloatCurve')
            pts = fc.mapping.curves[0].points
            xs, ys = FWD_S, FWD_D
            u = [(a - xs[0]) / (xs[-1] - xs[0]) for a in xs]
            v = [(b + 3.0) / 6.0 for b in ys]
            pts[0].location, pts[1].location = (u[0], v[0]), (u[-1], v[-1])
            for a, b in zip(u[1:-1], v[1:-1]):
                pts.new(a, b)
            for p_ in pts:
                p_.handle_type = 'VECTOR'
            fc.mapping.update()
            X.put(fc.inputs['Value'], X.m('DIVIDE', X.m('SUBTRACT', s, xs[0]), xs[-1] - xs[0], clamp=True))
            line = X.m('MULTIPLY_ADD', fc.outputs['Value'], 6.0, -3.0)
            off = X.m('SUBTRACT', X.m('ABSOLUTE', X.m('SUBTRACT', d, line)), 1.05)          # across one tyre: -0.33 .. 0.33
            sv = nt.nodes.new('ShaderNodeCombineXYZ')                                       # streaks along the way it drove
            nt.links.new(X.m('MULTIPLY', s, 0.9), sv.inputs[0]), nt.links.new(X.m('MULTIPLY', d, 9.0), sv.inputs[1])
            run = X.noise(sv.outputs[0], 1.0, 4.0, 51.0)
            wide = X.m('ADD', 0.27, X.m('MULTIPLY', X.m('SUBTRACT', X.noise(vec, 1.7, 3.0, 52.0), 0.5), 0.22))   # the tyre's edge wanders
            lane = X.m('SUBTRACT', 1.0, X.smooth(X.m('ABSOLUTE', off), wide, X.m('ADD', wide, 0.10)))
            along = X.m('MAXIMUM', X.m('MULTIPLY', X.window(s, 793.0, 796.0, 806.0, 848.0), X.m('ADD', 0.25, X.m('MULTIPLY', X.smooth(n1, 0.25, 0.7), 0.75))),
                        X.m('MULTIPLY', X.window(s, 850.5, 854.5, 862.5, 869.0), 0.85))
            full = X.m('MAXIMUM', X.window(s, 793.5, 796.0, 800.0, 813.0), X.m('MULTIPLY', X.window(s, 852.0, 855.0, 858.0, 864.0), 0.8))   # the tread still full: prints
            chev = X.smooth(X.m('SINE', X.m('MULTIPLY', X.m('SUBTRACT', s, X.m('MULTIPLY', X.m('ABSOLUTE', off), 1.1)), 2.0 * math.pi / 0.19)), -0.35, 0.45)
            body = X.m('MULTIPLY', X.m('MULTIPLY', lane, X.smooth(along, 0.0, 0.5)), X.smooth(run, X.m('SUBTRACT', 0.64, X.m('MULTIPLY', along, 0.6)), 0.76))
            clay = X.m('MULTIPLY', body, X.m('SUBTRACT', 1.0, X.m('MULTIPLY', X.m('MULTIPLY', full, 0.55), X.m('SUBTRACT', 1.0, chev))), clamp=True)
            tone = X.noise(vec, 3.1, 4.0, 53.0)
            c_dry = X.ramp(tone, [(0.3, (0.250, 0.195, 0.125)), (0.7, (0.330, 0.265, 0.170))])
            c_wet = X.ramp(tone, [(0.3, (0.140, 0.102, 0.058)), (0.7, (0.215, 0.160, 0.092))])
            lay(clay, c_dry, c_wet, 0.92, 0.66, 0.08, cover=0.95)
            bumps.append((clay, 0.004))
        except Exception as e:
            print("ROADB clay film of the forwarder left out (%s)" % e)
    # ---- behind the yump: pale scratches where sump guards have touched down, along the way the cars go -----------
    if lo < YUMP_S < hi:
        scr = None
        for a, b, d0, slope in SCRAPES:
            line = X.m('ABSOLUTE', X.m('SUBTRACT', d, X.m('MULTIPLY_ADD', X.m('SUBTRACT', s, a), slope, d0)))
            one = X.m('MULTIPLY', X.window(s, a, a + 0.12, b - 0.3, b), X.m('SUBTRACT', 1.0, X.smooth(line, 0.004, 0.013)))
            scr = one if scr is None else X.m('MAXIMUM', scr, one)
        scr = X.m('MULTIPLY', scr, X.m('ADD', 0.35, X.m('MULTIPLY', X.noise(vec, 40.0, 2.0, 23.0), 0.9)), clamp=True)
        lay(scr, (0.30, 0.29, 0.27), (0.17, 0.165, 0.155), 0.6, 0.45, 0.5, cover=0.8)


    if rain and lo < BRAKE_S0 < hi:
        try:
            sv = nt.nodes.new('ShaderNodeCombineXYZ')
            nt.links.new(X.m('MULTIPLY', s, 0.6), sv.inputs[0]), nt.links.new(X.m('MULTIPLY', d, 14.0), sv.inputs[1])
            grain = X.noise(sv.outputs[0], 1.0, 4.0, 61.0)
            mark = None
            for q in SKIDS:
                tt = X.m('DIVIDE', X.m('SUBTRACT', s, q['s']), q['length'])
                dc = X.m('MULTIPLY_ADD', X.m('MULTIPLY', tt, tt), q['veer'], q['d'])
                off = X.m('ABSOLUTE', X.m('SUBTRACT', X.m('ABSOLUTE', X.m('SUBTRACT', d, dc)), q['gauge'] / 2))
                one = X.m('MULTIPLY', X.m('SUBTRACT', 1.0, X.smooth(off, q['width'] / 2 - 0.03, q['width'] / 2 + 0.02)),
                          X.m('MULTIPLY', X.window(tt, 0.0, 0.08, 0.97, 1.0), X.m('MULTIPLY_ADD', tt, 0.65 * q['strength'], 0.35 * q['strength'])))
                mark = one if mark is None else X.m('MAXIMUM', mark, one)
            mark = X.m('MULTIPLY', mark, X.m('ADD', 0.35, X.m('MULTIPLY', X.smooth(grain, 0.3, 0.7), 0.75)), clamp=True)
            lay(mark, (0.020, 0.020, 0.021), (0.011, 0.011, 0.012), 0.6, 0.4, SKID_FILM, cover=0.6)   # at 0.5 / 0.85 they stood as pale grey scuffs (f790)
        except Exception as e:
            print("ROADB braking marks under the film left as they were (%s)" % e)
    # ---- the leaf film at the exit of the tight right: thrown to the outside, cleaner where wheels run ------------
    if lo < LEAF_S1 and hi > LEAF_S0:
        zone = X.window(s, LEAF_S0 - 6.0, LEAF_S0 + 2.5, LEAF_S1 - 3.0, LEAF_S1 + 4.5)
        outside = X.m('ADD', 0.5, X.m('MULTIPLY', X.smooth(d, -1.3, 1.1), 0.5))
        edge = X.m('ADD', 0.5, X.m('MULTIPLY', X.smooth(absd, 0.9, 1.7), 0.5))
        n1 = X.noise(vec, 1.1, 3.0, 8.0)
        dens = X.m('MULTIPLY', X.m('MULTIPLY', zone, outside), X.m('MULTIPLY', edge, tracks(LEAF_LANES)))
        dens = X.m('ADD', dens, X.m('MULTIPLY', X.m('SUBTRACT', n1, 0.5), X.m('MULTIPLY', zone, 1.0)), clamp=True)   # in bunches, with bare places
        mush = X.m('MULTIPLY', dens, X.smooth(X.noise(vec, 9.0, 4.0, 9.0), 0.3, 0.7))       # the brown paste of crushed leaves
        lay(mush, (0.100, 0.062, 0.030), (0.040, 0.024, 0.012), 0.9, 0.45, 0.7, cover=0.6)
        pal = [(0.0, (0.26, 0.15, 0.03)), (0.25, (0.36, 0.23, 0.035)), (0.45, (0.21, 0.09, 0.022)), (0.65, (0.09, 0.05, 0.02)),
               (0.85, (0.17, 0.11, 0.035)), (1.0, (0.05, 0.03, 0.015))]
        # single leaves pressed flat, a cell each; two sizes laid over each other, so that they overlap and bunch
        for scale, warp_scale, share in ((10.0, 21.0, 0.42), (16.0, 34.0, 0.62)):
            vor = nt.nodes.new('ShaderNodeTexVoronoi')
            vor.inputs['Scale'].default_value = scale
            vor.inputs['Randomness'].default_value = 1.0
            warp = nt.nodes.new('ShaderNodeMixRGB')
            warp.blend_type = 'ADD'
            warp.inputs[0].default_value = 0.09
            nz = nt.nodes.new('ShaderNodeTexNoise')
            nz.inputs['Scale'].default_value = warp_scale
            nt.links.new(vec, nz.inputs['Vector'])
            nt.links.new(vec, warp.inputs[1]), nt.links.new(nz.outputs['Color'], warp.inputs[2])
            nt.links.new(warp.outputs[0], vor.inputs['Vector'])
            cc = nt.nodes.new('ShaderNodeSeparateColor')
            nt.links.new(vor.outputs['Color'], cc.inputs[0])
            there = X.m('LESS_THAN', cc.outputs[0], X.m('MULTIPLY', dens, share))
            size = X.m('ADD', 0.2, X.m('MULTIPLY', cc.outputs[2], 0.18))              # each leaf its own size
            shape = X.m('SUBTRACT', 1.0, X.smooth(vor.outputs['Distance'], size, X.m('ADD', size, 0.07)))
            leaf = X.m('MULTIPLY', there, shape)
            vein = X.m('ADD', 0.55, X.m('MULTIPLY', X.smooth(vor.outputs['Distance'], 0.0, 0.3), 0.45))    # darker at the stalk
            c_dry = X.mix(X.m('SUBTRACT', 1.0, vein), X.ramp(cc.outputs[1], pal), (0.03, 0.02, 0.012))
            c_wet = X.mix(X.m('SUBTRACT', 1.0, vein), X.ramp(cc.outputs[1], [(p, _k(c, LEAF_FILM_WET)) for p, c in pal]), (0.02, 0.013, 0.008))
            lay(leaf, c_dry, c_wet, 0.75, 0.5, 0.2, cover=0.97)
    # ---- the tunnel: needles in drifts along the edges and the middle, moss down the centre where no wheel runs ----
    if hi > TUNNEL_S0:
        zone = X.smooth(s, TUNNEL_S0 - 10.0, TUNNEL_S0 + 18.0)
        wander = X.m('ADD', X.m('MULTIPLY', X.m('SUBTRACT', X.noise(vec, 0.045, 2.0, 11.0), 0.5), 0.5),
                     X.m('MULTIPLY', X.m('SUBTRACT', X.noise(vec, 0.3, 2.0, 12.0), 0.5), 0.3))
        half = X.m('ADD', 0.04, X.m('MULTIPLY', X.smooth(X.noise(vec, 0.13, 3.0, 13.0), 0.22, 0.75), 0.27))   # 4 to 31 cm: it comes and goes
        x = X.m('ABSOLUTE', X.m('SUBTRACT', d, wander))
        xr = X.m('ADD', x, X.m('ADD', X.m('MULTIPLY', X.m('SUBTRACT', X.noise(vec, 9.0, 4.0, 15.0), 0.5), 0.22),
                               X.m('MULTIPLY', X.m('SUBTRACT', X.noise(vec, 1.6, 3.0, 16.0), 0.5), 0.35)))
        core = X.m('SUBTRACT', 1.0, X.smooth(xr, X.m('MULTIPLY', half, 0.55), half))
        streak = X.noise(vec, 13.0, 3.0, 19.0)
        ndl = X.m('SUBTRACT', 1.0, X.smooth(xr, half, X.m('ADD', half, 0.3)))
        ndl = X.m('MAXIMUM', ndl, X.smooth(X.m('ADD', absd, X.m('MULTIPLY', X.m('SUBTRACT', streak, 0.5), 0.5)), 1.3, 1.75))
        ndl = X.m('MULTIPLY', X.m('MULTIPLY', ndl, zone), X.m('ADD', 0.3, X.m('MULTIPLY', streak, 1.1)), clamp=True)
        c_dry = X.ramp(streak, [(0.3, (0.115, 0.072, 0.040)), (0.7, (0.185, 0.122, 0.070))])   # dry needles: tan, not rust
        c_wet = X.ramp(streak, [(0.3, (0.050, 0.026, 0.012)), (0.7, (0.095, 0.052, 0.022))])
        lay(ndl, c_dry, c_wet, 0.92, 0.62, 0.3, cover=0.85)
        gaps = X.m('MULTIPLY', X.smooth(X.noise(vec, 0.22, 3.0, 17.0), 0.32, 0.50), X.smooth(X.noise(vec, 2.4, 4.0, 18.0), 0.33, 0.47))
        gaps = X.m('MULTIPLY', gaps, X.m('ADD', 0.45, X.m('MULTIPLY', X.smooth(X.noise(vec, 0.04, 2.0, 22.0), 0.36, 0.58), 0.55)))   # whole stretches where it is thin
        moss = X.m('MULTIPLY', X.m('MULTIPLY', core, zone), gaps)
        fine = X.noise(vec, 70.0, 4.0, 21.0)
        brown = X.m('MULTIPLY', X.smooth(X.noise(vec, 4.0, 3.0, 23.0), 0.54, 0.78), 0.55)              # needles lie in it, and it dies off in places
        c_dry = X.ramp(fine, [(0.3, (0.035, 0.060, 0.012)), (0.55, (0.075, 0.110, 0.022)), (0.8, (0.130, 0.150, 0.035))])


        c_wet = X.ramp(fine, [(0.3, _k((0.013, 0.024, 0.006), MOSS_WET)), (0.55, _k((0.030, 0.045, 0.012), MOSS_WET)), (0.8, _k((0.054, 0.066, 0.022), MOSS_WET))])
        brown = X.m('MAXIMUM', brown, X.m('MULTIPLY', X.smooth(X.noise(vec, 31.0, 3.0, 24.0), 0.50, 0.72), 0.5))   # needles lying in the felt
        c_dry = X.mix(brown, c_dry, (0.160, 0.100, 0.045))
        c_wet = X.mix(brown, c_wet, (0.060, 0.036, 0.016))
        lay(moss, c_dry, c_wet, 0.95, 0.85, 0.0, cover=0.97)
        bumps.append((X.m('MULTIPLY', moss, X.m('ADD', 0.5, X.m('MULTIPLY', fine, 0.5))), 0.012))
    # ---- into the surface ------------------------------------------------------------------------------------------
    X.put(bsdf.inputs['Base Color'], col)
    X.put(bsdf.inputs['Roughness'], rough)
    for k in films:
        nt.links.new(film[k], bsdf.inputs[k])
    for mask, metres in bumps:                                  # the moss stands on the tarmac: a centimetre
        b = nt.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value, b.inputs['Distance'].default_value = 1.0, metres
        nt.links.new(mask, b.inputs['Height'])
        if bsdf.inputs['Normal'].is_linked:
            nt.links.new(bsdf.inputs['Normal'].links[0].from_socket, b.inputs['Normal'])
        nt.links.new(b.outputs[0], bsdf.inputs['Normal'])


# ================================================================ 5. the loose things
def _weighted_s(rng, n, bands):
    """n places along the route, by bands [(s0, s1, weight per metre)]."""
    w = np.array([(b - a) * k for a, b, k in bands], float)
    which = rng.choice(len(bands), n, p=w / w.sum())
    return np.array([rng.uniform(bands[i][0], bands[i][1]) for i in which])


def _across(rng, n, edge=0.45, centre=0.2, tracks=0.6):
    """d across the road for things wheels and wind sort: along the edges, between the tracks, few in the tracks."""
    hw = ROAD_W / 2
    u = rng.random(n)
    d = np.where(u < edge, rng.choice([-1.0, 1.0], n) * rng.uniform(hw - 0.65, hw + 0.05, n),
                 np.where(u < edge + centre, rng.normal(0.0, 0.2, n), rng.uniform(-hw, hw, n)))
    in_track = np.abs(np.abs(d) - 0.8) < 0.24
    move = in_track & (rng.random(n) < tracks)
    d[move] = np.sign(d[move]) * rng.uniform(hw - 0.5, hw, move.sum())
    return np.clip(d, -hw - 0.1, hw + 0.1)


def _lay(name, C, coll, sources, s, d, rng, size, lift=0.003, tilt=0.08, spin=None, pick=None, squash=None):
    p, nrm, heading = T.place(C, s, d, lift)
    n = len(p)
    spin = rng.uniform(0, 2 * math.pi, n) if spin is None else heading + spin
    rot = T.euler_on(nrm, spin, rng.normal(0.0, tilt, (n, 2)) if tilt else None)
    scl = np.asarray(size, float) if np.ndim(size) else np.full(n, float(size))
    if squash is not None:
        scl = np.stack([scl, scl, scl * squash], 1)
    pick = rng.integers(0, len(sources.objects), n) if pick is None else pick
    return T.scatter("%s_%s" % (ID, name), coll, sources, p, rot, scl, pick)


def leaves(C, coll, src, rng, rain):

    bands = [(S0, 755.6, 1.0), (755.6, 963.5, 0.10), (963.5, LEAF_S0 - 3.0, 2.0), (LEAF_S1 + 3.0, TUNNEL_S0, 0.9), (TUNNEL_S0, 1250.0, 0.12)]
    n_single = N_LEAVES // 2
    s = _weighted_s(rng, n_single, bands)
    d = _across(rng, n_single)
    drift_s = _weighted_s(rng, 70, bands)                       # a drift: a few dozen leaves the wind left together
    drift_d = _across(rng, 70, edge=0.7, centre=0.25)
    k = rng.integers(0, 70, N_LEAVES - n_single)
    s = np.concatenate([s, drift_s[k] + rng.normal(0, 0.55, len(k))])
    d = np.concatenate([d, drift_d[k] + rng.normal(0, 0.14, len(k))])
    u = (rng.uniform(1.0, 1.8, len(s)) - 1.0) / 0.8
    a = _lay("leaves", C, coll, src, s, d, rng, LEAF_SIZE * (0.6 + 1.1 * u ** 1.7), tilt=0.05 if rain else 0.16)
    # the film at the bend's exit: the single leaves that lie on top of the pressed ones
    u = rng.random(N_LEAVES_FILM * 3)
    s = LEAF_S0 - 5.0 + u * (LEAF_S1 - LEAF_S0 + 9.0)
    d = rng.uniform(-ROAD_W / 2 - 0.25, ROAD_W / 2 + 0.25, len(s))
    prof = np.clip((s - (LEAF_S0 - 5.0)) / 7.0, 0, 1) * np.clip((LEAF_S1 + 4.0 - s) / 6.0, 0, 1)
    w = prof * (0.45 + 0.55 * np.clip((d + 1.3) / 2.4, 0, 1)) * (0.5 + 0.5 * np.clip((np.abs(d) - 0.9) / 0.8, 0, 1))
    w *= np.where(np.abs(np.abs(d) - 0.8) < 0.26, 0.3, 1.0)
    keep = np.flatnonzero(rng.random(len(s)) < w)[:N_LEAVES_FILM]
    n0 = len(keep)
    rng.uniform(0.8, 1.5, n0), rng.uniform(0, 2 * math.pi, n0), rng.normal(0.0, 0.04, (n0, 2)), rng.integers(0, len(src.objects), n0)


    r2 = np.random.default_rng(SEED + 73)
    mats = 0.5 + 0.5 * np.sin(2.1 * s + 1.7 * np.sin(1.3 * d + 0.6 * s) + 0.4) * np.sin(3.3 * d + 0.8 * np.sin(0.9 * s) + 1.1)
    lines = np.exp(-(((s + 0.35 * d + 0.25 * np.sin(2.3 * d)) % 3.7) / 0.22) ** 2)             # stranded lines across the road
    w2 = w * (0.10 + 1.9 * mats ** 2.2 + 1.2 * lines)
    w2 *= np.where(np.abs(np.abs(d) - 0.8) < 0.30, 0.35, 1.0)
    keep = np.flatnonzero(r2.random(len(s)) < np.clip(w2, 0.0, 1.0))[:N_LEAVES_FILM]
    u = r2.random(len(keep))
    b = _lay("leaf_film", C, coll, src, s[keep], d[keep], r2, 0.9 * LEAF_SIZE * (0.6 + 1.1 * u ** 1.7), tilt=0.04 if rain else 0.14)
    return a, b


def twigs_cones(C, coll, twig_src, cone_src, rng):
    bands = [(S0, 755.6, 0.6), (755.6, 963.5, 0.35), (963.5, TUNNEL_S0, 0.8), (TUNNEL_S0, 1260.0, 1.0)]
    s = _weighted_s(rng, N_TWIGS, bands)
    a = _lay("twigs", C, coll, twig_src, s, _across(rng, N_TWIGS, edge=0.7, centre=0.1, tracks=0.8), rng, rng.uniform(0.7, 1.3, N_TWIGS),
             lift=0.0, tilt=0.03)
    s = _weighted_s(rng, N_CONES, [(770.0, 900.0, 0.25), (TUNNEL_S0 - 8.0, 1260.0, 1.0)])
    d = _across(rng, N_CONES, edge=0.75, centre=0.15, tracks=0.9)
    d = np.where(s < 900.0, np.abs(d), d)                        # by the clear-cut only the left side still has trees
    b = _lay("cones", C, coll, cone_src, s, d, rng, rng.uniform(0.85, 1.2, N_CONES), lift=0.0, tilt=0.05)
    return a, b


def _forwarder_line(s):
    """d of the middle of the forwarder's way along the road: out of the clear-cut (right) at s 794, along the road,
    off to the stack (left) at s 862."""
    return np.interp(s, FWD_S, FWD_D)


def bark(C, coll, src, rng):
    """Bark strips off the logs: most where they are stacked and where the grapple swings over the road."""
    n_stack = int(N_BARK * 0.6)
    s = np.concatenate([rng.normal(LOG_STACK_S + 1.0, 7.0, n_stack), rng.uniform(LOG_S0 + 2.0, LOG_S1 - 4.0, N_BARK - n_stack)])
    d = np.concatenate([rng.uniform(-0.7, 1.85, n_stack), _across(rng, N_BARK - n_stack, edge=0.6, centre=0.2, tracks=0.7)])
    r2 = np.random.default_rng(SEED + 91)
    shrink = BARK_SHRINK[0] + (BARK_SHRINK[1] - BARK_SHRINK[0]) * r2.random(N_BARK) ** 1.6       # most are a hand long, a few an arm
    out = _lay("bark", C, coll, src, s, d, rng, rng.uniform(0.8, 1.25, N_BARK) * shrink, lift=0.001, tilt=0.03,
               spin=rng.normal(0.0, 0.7, N_BARK) + rng.choice([0.0, math.pi], N_BARK))
    try:                                                         # shreds and crumbs: thrown with the strips, ground small by wheels
        k = r2.integers(0, N_BARK, N_BARK_SHREDS)
        near = r2.random(N_BARK_SHREDS) < 0.65
        ss = np.where(near, s[k] + r2.normal(0.0, 0.45, N_BARK_SHREDS), r2.normal(LOG_STACK_S, 9.0, N_BARK_SHREDS))
        dd = np.where(near, d[k] + r2.normal(0.0, 0.30, N_BARK_SHREDS), r2.uniform(-1.6, ROAD_W / 2, N_BARK_SHREDS))
        dd = np.clip(dd, -ROAD_W / 2 - 0.1, ROAD_W / 2 + 0.2)
        _lay("bark_shreds", C, coll, src, ss, dd, r2, 0.07 + 0.22 * r2.random(N_BARK_SHREDS) ** 2.0, lift=0.0005, tilt=0.05)
    except Exception as e:
        print("ROADB bark shreds left out (%s)" % e)
    return out


def lugs(C, coll, src, clod_src, rng):
    """Forwarder tyre lugs printed in clay on the tarmac: N_LUG_RUNS runs (seven places, both wheels), each a row
    of chevron bars 19 cm apart that thins out as the tread cleans itself; and the clods that fell out between."""
    GAUGE, TYRE, PITCH = 2.1, 0.66, 0.19
    starts = [796.6, 800.2, 804.6, 810.3, 818.0, 855.6, 860.4][:max(1, N_LUG_RUNS // 2)]
    S, D, SPIN, PICKS = [], [], [], []
    for k, s0 in enumerate(starts):
        length = rng.uniform(2.6, 5.2)
        for side in (-1, 1):
            n = int(length / PITCH)
            t = s0 + rng.uniform(-0.3, 0.3) + np.arange(n) * PITCH
            mid = _forwarder_line(t) + side * GAUGE / 2
            slope = np.gradient(_forwarder_line(t), t)             # the way it drove, against the road's own
            fade = np.clip(1.05 - 0.75 * np.arange(n) / n, 0.2, 1.0) * rng.uniform(0.75, 1.0)
            for half in (-1, 1):                                    # the two rows of a chevron tread, staggered
                on = rng.random(n) < fade
                S.append(t[on] + (PITCH / 2 if half > 0 else 0.0) + rng.normal(0, 0.015, on.sum()))
                D.append(mid[on] + half * TYRE * 0.26 + rng.normal(0, 0.03, on.sum()))
                SPIN.append(np.arctan(slope[on]) + half * (math.pi / 2 - 0.55) + rng.normal(0, 0.12, on.sum()))
                PICKS.append(rng.integers(0, len(src.objects), on.sum()))
    S, D, SPIN, PICKS = (np.concatenate(v) for v in (S, D, SPIN, PICKS))
    ok = np.abs(D) < ROAD_W / 2 + 0.5
    S, D, SPIN, PICKS = S[ok], D[ok], SPIN[ok], PICKS[ok]


    base = rng.uniform(0.7, 1.2, len(S))
    r2 = np.random.default_rng(SEED + 94)
    gone = r2.random(len(S)) < 0.16
    lug_scl = np.stack([base * np.where(gone, 0.25, r2.uniform(0.45, 1.05, len(S))), base * r2.uniform(0.9, 1.9, len(S)),
                        base * 0.55 * np.where(gone, 0.4, r2.uniform(0.6, 1.2, len(S)))], 1)
    SPIN = SPIN + r2.normal(0.0, 0.10, len(S))
    a = _lay("lugs", C, coll, src, S + r2.normal(0.0, 0.012, len(S)), D + r2.normal(0.0, 0.025, len(S)), rng, lug_scl, lift=-0.001, tilt=0.0,
             spin=SPIN, pick=PICKS)
    a['runs'] = 2 * len(starts)
    # clods: thrown off the tread along the same way, and crumbs between the lug rows
    s = np.concatenate([rng.choice(S, N_CLODS // 2) + rng.normal(0, 0.25, N_CLODS // 2),
                        _weighted_s(rng, N_CLODS - N_CLODS // 2, [(795.0, 835.0, 1.0), (835.0, 852.0, 0.3), (852.0, 872.0, 1.2), (872.0, 900.0, 0.2)])])
    side = rng.choice([-1.0, 1.0], len(s))
    d = _forwarder_line(s) + side * GAUGE / 2 + rng.normal(0, 0.28, len(s))
    ok = np.abs(d) < ROAD_W / 2 + 0.3
    size = np.minimum(rng.lognormal(math.log(0.045), 0.5, ok.sum()), 0.13)
    b = _lay("clods", C, coll, clod_src, s[ok], d[ok], rng, size, lift=-0.002, tilt=0.1)
    return a, b


def branches(C, coll, mat, rng):
    """Three broken branch ends on the left edge: the stem along the tarmac's edge, the forks reaching in."""
    out = []


    out_by = max(0.0, ROAD_W / 2 - 1.9)
    for k, (s, d) in enumerate(((688.0, 1.62 + out_by), (1003.5, 1.7 + out_by), (1092.0, 1.58 + out_by))[:N_BRANCH]):
        ob = T.branch_end(rng, "%s_branch_end_%d" % (ID, k), mat, length=rng.uniform(1.2, 1.9))
        p, nrm, heading = T.place(C, [s], [d], 0.0)
        e = T.euler_on(nrm, heading + rng.uniform(-0.3, 0.3) + (math.pi if k == 1 else 0.0))[0]
        ob.location, ob.rotation_euler = p[0].tolist(), e.tolist()
        coll.objects.link(ob)
        out.append(ob)
    return out


def leaf_piles(C, coll, mat, leaf_src, rng, rain, top_src=None):
    """Leaves blown against the foot of the stone walls at the culvert (the walls are FURNI's, at |d| about 2.6:
    the heaps lean on |d| = 2.38 and run out towards the tarmac)."""
    spots = ((1029.2, 1), (1031.9, 1), (1034.0, 1), (1030.2, -1), (1033.0, -1))[:N_LEAF_PILES]
    out, S, D, on_top = [], [], [], []
    for k, (s, side) in enumerate(spots):
        ln, wd, h = rng.uniform(0.9, 1.9), rng.uniform(0.45, 0.72), rng.uniform(0.07, 0.14)
        ob = T.leaf_pile(rng, "%s_leaf_pile_%d" % (ID, k), mat, ln, wd, h)
        d = side * (2.38 - 0.25 * wd)
        p, nrm, heading = T.place(C, [s], [d], 0.0)
        ob.location = p[0].tolist()
        ob.rotation_euler = T.euler_on(nrm, heading + (0.0 if side > 0 else math.pi) + rng.normal(0, 0.06))[0].tolist()
        coll.objects.link(ob)
        out.append(ob)
        try:
            import mathutils
            Mr = np.array(mathutils.Euler(ob.rotation_euler, 'XYZ').to_matrix())
            co = np.empty(len(ob.data.vertices) * 3, np.float32)
            ob.data.vertices.foreach_get('co', co)
            co = co.reshape(-1, 3)
            r3 = np.random.default_rng(SEED + 80 + k)
            i1, i2, t = r3.integers(0, len(co), PILE_LEAVES), r3.integers(0, len(co), PILE_LEAVES), r3.random(PILE_LEAVES)
            near = np.linalg.norm(co[i1] - co[i2], axis=1) < 0.25          # only between neighbours: stay on the surface
            q = np.where(near[:, None], co[i1] * (1 - t[:, None]) + co[i2] * t[:, None], co[i1])
            q = q[q[:, 2] > 0.004]
            w = q @ Mr.T + np.array(p[0])
            w[:, 2] += 0.004
            rot = np.stack([r3.normal(0, 0.35, len(w)), r3.normal(0, 0.35, len(w)), r3.uniform(0, 6.28, len(w))], 1)
            on_top.append((w, rot, LEAF_SIZE * (0.7 + 0.8 * r3.random(len(w)) ** 1.5), r3.integers(0, len(leaf_src.objects), len(w))))
        except Exception as e:
            print("ROADB leaf pile %d: no leaves on it (%s)" % (k, e))
        m = 70                                                    # single leaves on its road side and running out from it
        S.append(s + rng.normal(0, ln * 0.33, m))
        D.append(d - side * np.abs(rng.normal(0.25, 0.3, m)))
    lf = _lay("leaf_pile_leaves", C, coll, leaf_src, np.concatenate(S), np.concatenate(D), rng, rng.uniform(0.9, 1.5, 70 * len(spots)) * 0.75,
              lift=0.01, tilt=0.3)
    if on_top:
        T.scatter("%s_leaf_pile_top" % ID, coll, top_src or leaf_src, np.concatenate([a_[0] for a_ in on_top]), np.concatenate([a_[1] for a_ in on_top]),
                  np.concatenate([a_[2] for a_ in on_top]), np.concatenate([a_[3] for a_ in on_top]))
    return out, lf


def moss_lifted(C, coll, src, rng, bits=None):
    """Moss cushions a tyre has lifted off the centre strip and thrown beside it, some on their backs."""
    s = np.array([1083.0, 1096.5, 1108.0, 1121.5][:N_MOSS_LIFTED])
    d = np.array([0.52, -0.61, 0.44, -0.7][:N_MOSS_LIFTED])
    p, nrm, heading = T.place(C, s, d, 0.012)
    rot = T.euler_on(nrm, rng.uniform(0, 6.28, len(s)), rng.normal(0.0, 0.25, (len(s), 2)))
    size = rng.uniform(0.22, 0.32, len(s))
    rng.integers(0, 3, len(s))
    out = T.scatter("%s_moss_lifted" % ID, coll, src, p, rot, size, np.arange(len(s)) % len(src.objects))
    if bits is not None:
        r2 = np.random.default_rng(SEED + 72)
        m = 14
        bs = np.concatenate([si + np.abs(r2.normal(0.0, 0.55, m)) - 0.15 for si in s])
        bd = np.concatenate([di + r2.normal(0.0, 0.16, m) for di in d])
        _lay("moss_bits", C, coll, bits, bs, bd, r2, r2.lognormal(0.0, 0.4, len(bs)), lift=0.0, tilt=0.2)
    return out


def tunnel_floor(C, coll, moss_src, bit_src, twig_src, cone_src):

    r = np.random.default_rng(SEED + 93)
    end = min(float(C.length) + 20.0, 1330.0)
    n_cl = 30                                                   # f940: at 64 groups they made a chain of dark lumps down the mirror of the road
    cs = np.where(r.random(n_cl) < 0.7, r.uniform(TUNNEL_S0 + 4.0, 1185.0, n_cl), r.uniform(1185.0, end, n_cl))
    cd = r.normal(0.0, 0.14, n_cl)
    k = r.integers(0, n_cl, N_MOSS_TUFTS)
    s = cs[k] + r.normal(0.0, 0.32, N_MOSS_TUFTS)
    d = cd[k] + r.normal(0.0, 0.075, N_MOSS_TUFTS)
    size = 0.045 + 0.13 * r.random(N_MOSS_TUFTS) ** 2.2             # the kit shape is a metre across: cushions of 5 to 17 cm
    a = _lay("moss_tufts", C, coll, moss_src, s, d, r, size, lift=-0.001, tilt=0.06, squash=1.4)   # low mats, not lumps
    m = N_MOSS_TUFTS // 2
    b = _lay("moss_shreds", C, coll, bit_src, s[:m] + r.normal(0.0, 0.2, m), d[:m] + r.normal(0.0, 0.16, m), r, r.lognormal(-0.2, 0.4, m), lift=0.0, tilt=0.2)
    n = N_NEEDLE_TWIGS
    ts = np.where(r.random(n) < 0.7, r.uniform(TUNNEL_S0 - 4.0, 1185.0, n), r.uniform(1185.0, end, n))
    td = np.where(r.random(n) < 0.72, r.choice([-1.0, 1.0], n) * r.uniform(ROAD_W / 2 - 0.75, ROAD_W / 2 + 0.05, n), r.normal(0.0, 0.3, n))
    c = _lay("needle_twigs", C, coll, twig_src, ts, td, r, 0.22 + 0.4 * r.random(n) ** 1.5, lift=0.0, tilt=0.03)
    return a, b, c


def tide_debris(C, coll, twig_src, leaf_src, rng, level):
    """What floated and was left where the last flood of the ford stood highest: a line of bits along one height."""
    n = 60000
    s = rng.uniform(FORD_S - 16.0, FORD_S + 20.0, n)
    d = rng.uniform(-ROAD_W / 2, ROAD_W / 2, n)
    p, nrm, heading = T.place(C, s, d, 0.0)
    keep = np.flatnonzero(np.abs(p[:, 2] - level - 0.052 - _tide_wobble(s, d)) < 0.0035)
    out = []
    for name, src, cnt, size, lift in (("tide_twigs", twig_src, 110, (0.18, 0.45), 0.0), ("tide_leaves", leaf_src, 160, (0.7, 1.2), 0.002)):
        if len(keep) == 0:
            break
        w = np.exp(2.2 * np.sin(3.3 * d[keep] + 1.1 * s[keep] + (0.0 if src is twig_src else 1.7)))     # in clumps, not a row
        k = rng.choice(keep, min(cnt, len(keep)), replace=False, p=w / w.sum())
        out.append(_lay(name, C, coll, src, s[k], d[k], rng, rng.uniform(size[0], size[1], len(k)), lift=lift, tilt=0.04))
    return out


def ford_floaters(C, coll, leaf_src, rng, level):
    """Leaves on the ford's water, drifted together against its far left shore, a few alone; and the same leaves
    stranded on its bed when the weather is dry."""
    n = 4000
    s = np.concatenate([rng.normal(FORD_S + 1.6, 0.7, n // 2), rng.uniform(FORD_S - 3.0, FORD_S + 3.0, n // 2)])
    d = np.concatenate([rng.normal(1.1, 0.5, n // 2), rng.uniform(-2.2, 2.2, n // 2)])
    p, nrm, heading = T.place(C, s, d, 0.0)
    deep = np.asarray(C.water(p[:, :2]), float)
    ok = np.flatnonzero(deep > 0.006)
    ok = np.concatenate([ok[ok < n // 2][:75], ok[ok >= n // 2][:25]])
    if len(ok) == 0:
        return None
    pts = p[ok].copy()
    pts[:, 2] = level + 0.0015
    rot = np.stack([rng.normal(0, 0.03, len(ok)), rng.normal(0, 0.03, len(ok)), rng.uniform(0, 6.28, len(ok))], 1)
    return T.scatter("%s_ford_floaters" % ID, coll, leaf_src, pts, rot, rng.uniform(0.9, 1.5, len(ok)), rng.integers(0, len(leaf_src.objects), len(ok)))


def puddle_floaters(C, coll, leaf_src, rng, puddles):
    """A few leaves on each wheel-track puddle and stranded at its ends."""
    P, n_on = [], 0
    for pd in puddles:
        s = rng.uniform(pd['s0'] - 0.6, pd['s1'] + 0.6, 500)
        d = rng.uniform(pd['d0'] - 0.2, pd['d1'] + 0.2, 500)
        p, nrm, heading = T.place(C, s, d, 0.0)
        deep = np.asarray(C.water(p[:, :2]), float)
        on = np.flatnonzero(deep > 0.003)[:9]
        off = np.flatnonzero(deep <= 0.0)[:7]
        q = p[on].copy()
        q[:, 2] = pd['level'] + 0.0015
        r = p[off].copy()
        r[:, 2] += 0.002
        P += [q, r]
        n_on += len(on)
    if not P or not sum(len(q) for q in P):
        return None
    P = np.concatenate(P)
    rot = np.stack([rng.normal(0, 0.03, len(P)), rng.normal(0, 0.03, len(P)), rng.uniform(0, 6.28, len(P))], 1)
    return T.scatter("%s_puddle_leaves" % ID, coll, leaf_src, P, rot, rng.uniform(0.9, 1.4, len(P)), rng.integers(0, len(leaf_src.objects), len(P)))


def ford_wrack(C, coll, twig_src, leaf_src, rng, level):
    """Leaves and bits lying in the ford's very edge, half in the water: what breaks its waterline. In clumps."""
    n = 40000
    s = rng.uniform(FORD_S - 4.0, FORD_S + 4.0, n)
    d = rng.uniform(-ROAD_W / 2 - 0.3, ROAD_W / 2 + 0.3, n)
    p, nrm, heading = T.place(C, s, d, 0.0)
    rel = p[:, 2] - level
    edge = np.flatnonzero((rel > -0.004) & (rel < 0.004))
    if len(edge) == 0:
        return []
    w = np.exp(2.6 * np.sin(2.9 * d[edge] + 0.6 * s[edge] + 0.4)) * np.where(s[edge] > FORD_S, 1.6, 1.0)   # more on the far shore
    out = []
    for name, src, cnt, size in (("wrack_leaves", leaf_src, 170, (0.8, 1.4)), ("wrack_twigs", twig_src, 45, (0.25, 0.6))):
        k = rng.choice(edge, min(cnt, len(edge)), replace=False, p=w / w.sum())
        q = p[k].copy()
        q[:, 2] = np.maximum(q[:, 2], level) + 0.002
        rot = np.stack([rng.normal(0, 0.03, len(k)), rng.normal(0, 0.03, len(k)), rng.uniform(0, 6.28, len(k))], 1)
        out.append(T.scatter("%s_%s" % (ID, name), coll, src, q, rot, rng.uniform(size[0], size[1], len(k)), rng.integers(0, len(src.objects), len(k))))
    return out


def loose(C, coll, rain, ford_level, puddles=()):
    rng = np.random.default_rng(SEED)
    leaf_m = T.leaf_material(rain)
    twig_m = T.wood_material(ID + "_twig", (0.050, 0.036, 0.026), (0.115, 0.095, 0.075), rain, rough=0.85, scale=45.0)
    cone_m = T.wood_material(ID + "_cone", (0.070, 0.040, 0.022), (0.150, 0.095, 0.050), rain, rough=0.75, scale=60.0)
    bark_o = T.wood_material(ID + "_bark_outer", (0.045, 0.036, 0.030), (0.120, 0.100, 0.085), rain, rough=0.9, scale=30.0)
    bark_i = T.wood_material(ID + "_bark_inner", (0.170, 0.082, 0.038) if rain else (0.230, 0.110, 0.050),
                             (0.265, 0.150, 0.070) if rain else (0.360, 0.200, 0.095), rain, rough=0.8, scale=14.0)   # soaked: darker, still red-brown
    branch_m = T.wood_material(ID + "_branch", (0.040, 0.034, 0.028), (0.110, 0.105, 0.085), rain, rough=0.85, scale=25.0)
    mud_m, moss_m, litter_m = T.mud_material(rain), T.moss_material(rain), T.litter_material(rain)
    S = {}
    S['leaf'] = T.source_collection(ID + "_src_leaves", coll, T.leaf_shapes(rng, leaf_m))
    S['twig'] = T.source_collection(ID + "_src_twigs", coll, T.twig_shapes(rng, twig_m))
    S['cone'] = T.source_collection(ID + "_src_cones", coll, T.cone_shapes(rng, cone_m))
    S['bark'] = T.source_collection(ID + "_src_bark", coll, T.bark_shapes(rng, bark_o, bark_i))
    S['lug'] = T.source_collection(ID + "_src_lugs", coll, T.lug_shapes(rng, mud_m))
    S['clod'] = T.source_collection(ID + "_src_clods", coll, T.clod_shapes(rng, mud_m))
    for _ in range(3):
        T.lump(rng, (0.5, 0.4, 0.15), flat=0.35, rough=0.18, rings=5, seg=10)
    S['moss'] = T.source_collection(ID + "_src_moss", coll, T.moss_shapes(np.random.default_rng(SEED + 71), moss_m))
    S['mossbit'] = T.source_collection(ID + "_src_mossbits", coll, T.moss_bit_shapes(np.random.default_rng(SEED + 70), moss_m))
    S['leaf_heap'] = None
    try:


        heap_m = leaf_m.copy()
        heap_m.name = ID + "_leaf_heap"
        hb = next(n for n in heap_m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        hb.inputs['Roughness'].default_value = 0.74 if rain else 0.8
        hb.inputs['Specular IOR Level'].default_value = 0.18
        for n in heap_m.node_tree.nodes:
            if n.type == 'MIX_RGB' and n.blend_type == 'MULTIPLY' and not n.inputs[0].is_linked and not n.inputs[2].is_linked and rain:
                n.inputs[2].default_value = (0.9, 0.86, 0.8, 1.0)
        S['leaf_heap'] = T.source_collection(ID + "_src_leaves_heap", coll, T.leaf_shapes(np.random.default_rng(SEED + 92), heap_m))
    except Exception as e:
        print("ROADB heap leaves keep the road leaves' material (%s)" % e)
    made = dict(leaves=leaves(C, coll, S['leaf'], rng, rain), twigs_cones=twigs_cones(C, coll, S['twig'], S['cone'], rng),
                bark=bark(C, coll, S['bark'], rng), lugs=lugs(C, coll, S['lug'], S['clod'], rng), branches=branches(C, coll, branch_m, rng),
                piles=leaf_piles(C, coll, litter_m, S['leaf'], rng, rain, S['leaf_heap']), moss=moss_lifted(C, coll, S['moss'], rng, S['mossbit']))
    try:
        made['tunnel'] = tunnel_floor(C, coll, S['moss'], S['mossbit'], S['twig'], S['cone'])
    except Exception as e:
        print("ROADB tunnel floor (tufts, twiglets) left out (%s)" % e)
    soaked = S['leaf_heap'] or S['leaf']
    if ford_level is not None:
        made['tide'] = tide_debris(C, coll, S['twig'], soaked, rng, ford_level)
        if rain:
            made['floaters'] = ford_floaters(C, coll, soaked, rng, ford_level)
            made['wrack'] = ford_wrack(C, coll, S['twig'], soaked, rng, ford_level)
    if rain and puddles:
        made['puddle_leaves'] = puddle_floaters(C, coll, soaked, rng, puddles)
    return made


def leaves_material(pavings):

    for P in pavings:
        marked = getattr(P, 'leaf_faces', [])
        if not marked:
            continue
        new = P.material.copy()
        old = bpy.data.materials.get("COURSE_leaves")
        if old is not None:
            old.user_remap(new)
            bpy.data.materials.remove(old)
        new.name = "COURSE_leaves"
        for ob, face in marked:
            me = ob.data
            slots = list(me.materials)
            if new in slots:
                slot = slots.index(new)
            else:
                me.materials.append(new)
                slot = len(me.materials) - 1
            idx = np.empty(len(me.polygons), np.int32)
            me.polygons.foreach_get('material_index', idx)
            idx[face] = slot
            me.polygons.foreach_set('material_index', idx)
            me.update()
        return new
    return None


def summary(coll, objs, sheets, pavings):
    """What was built, counted (printed as `ROADB built ...` and kept on the collection as coll["built"])."""
    import collections
    import json
    n = collections.Counter()
    for o in objs:
        n['ground ' + str(o.get('part'))] += 1
    n['water sheets'] = len(sheets)
    for P in pavings:
        for f in P.features():
            n['%s %s' % (f['layer'], f['kind'])] += 1
    for o in coll.objects:
        if 'count' in o:
            n['instances ' + o.name[len(ID) + 1:]] = int(o['count'])
        if 'runs' in o:
            n['lug runs'] = int(o['runs'])
    n['polygons'] = sum(len(o.data.polygons) for o in coll.all_objects if o.type == 'MESH')
    coll['built'] = json.dumps(dict(n), sort_keys=True)
    print("ROADB built " + coll['built'])
    return dict(n)


# ================================================================ build
def build():
    import time
    t0 = time.time()

    def lap(what):
        nonlocal t0
        print("ROADB %-10s %.1f s" % (what, time.time() - t0))
        t0 = time.time()
    C = base.course_of()
    rain = base.wet()
    coll = _coll(ID)
    ford_level = next((float(f['level']) for f in C.features() if f.get('kind') == 'ford' and f.get('level') is not None), None)
    objs = ground(C, coll)
    lap("ground")
    sheets = water(C, coll)
    lap("water")
    pavings = pave(C, objs)
    lap("paving")
    course_materials(rain)
    if rain:
        wetting(pavings, sheets, C)
        lap("wet")
    else:
        for o in sheets:                                     # dry: the hollows stand empty (their silt is the overlay's)
            o.hide_render = o.hide_viewport = True
    puddles = []                                             # the wheel-track puddles (not the ford): where, and their level
    for o in sheets:
        if abs(o['s_mid'] - FORD_S) < 12.0:
            continue
        sv, dv = _attr(o.data, 's'), _attr(o.data, 'd')
        puddles.append(dict(s=float(o['s_mid']), s0=float(sv.min()), s1=float(sv.max()), d0=float(dv.min()), d1=float(dv.max()), level=float(o['level'])))
    for P in pavings:
        overlay(P, C, rain, ford_level, puddles)
    leaves_material(pavings)
    lap("overlay")
    loose(C, coll, rain, ford_level, puddles)
    lap("loose")
    summary(coll, objs, sheets, pavings)
    return coll
