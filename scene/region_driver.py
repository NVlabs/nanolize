"""Rig and animate the driver, helmet, suit, hands and cockpit contact points."""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

for _p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"), os.path.dirname(os.path.abspath(__file__))):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import base
import world as W
import channels
import operate
import region_driver_pose as pilot

SEED = pilot.SEED
ID = "DRIVER"
NAME = "DRIVER_driver"

# ---- the person ---------------------------------------------------------------------------------------------
DETAIL = {"suit": 0.5, "gloves": 1.0, "head": 0.5}          # the kit's budget for a camera behind the shoulder
WORN = 0.62                                                 # 0 new .. 1 much used
SUIT, SECOND = (0.016, 0.017, 0.021), (0.108, 0.004, 0.008)  # charcoal three-layer suit; red flashes at the shoulders
SHELL, STRIPE = (0.006, 0.007, 0.009), (0.058, 0.008, 0.011)  # dark crown, dull oxblood chin
GLOVE, PALM, THREAD = (0.118, 0.120, 0.118), (0.036, 0.035, 0.034), (0.250, 0.240, 0.215)   # worn grey knit, darker palm, pale thread


SEED_DRESS = 26
STICKERS = (   # (name, word, az, el, width, height, turn deg, ground colour, ink colour, a corner lifts)
    ("brow", "KORVEN", 52.0, 44.0, 0.046, 0.013, -4.0, (0.007, 0.008, 0.010), (0.024, 0.024, 0.026), False),
    ("temple", "VESK 7", 10.0, 36.0, 0.027, 0.011, 7.0, (0.007, 0.008, 0.010), (0.041, 0.009, 0.011), True),
    ("chin", "ALTA", 58.0, -47.0, 0.040, 0.016, 3.0, (0.039, 0.007, 0.011), (0.012, 0.008, 0.009), True),
    ("rear", "ORMA OIL", -42.0, 8.0, 0.050, 0.014, -6.0, (0.45, 0.05, 0.035), (0.75, 0.74, 0.70), False),


    ("scrut", "TC 0417", 23.0, -29.0, 0.027, 0.012, -7.0, (0.100, 0.093, 0.066), (0.014, 0.014, 0.016), True),
    ("maker", "ORMA", 48.0, -27.0, 0.024, 0.009, 5.0, (0.010, 0.010, 0.012), (0.150, 0.150, 0.140), False),
    ("blood", "0 RH+", 3.0, -32.0, 0.019, 0.010, -13.0, (0.085, 0.082, 0.074), (0.120, 0.014, 0.014), True),
)
TAPE = ("HALVERS", 30.0, 58.0, 0.062, 0.017, 9.0)           # the name in marker on a strip of cloth tape: word, az, el, w, h, turn
TEAROFF = (20.0, 17.0)                                      # the tear-off tab at the visor's right end: az, el
MUD_FLECKS = ((38.0, -21.0, 0.0050), (49.0, -22.5, 0.0032), (57.0, -20.0, 0.0065), (44.0, -17.5, 0.0022), (63.0, -22.0, 0.0028))   # az, el, size
SCUFFS = ((-55.0, 2.0, 0.050, 0.030), (-125.0, 2.0, 0.046, 0.032))   # where the shell meets the seat's head wings: az, el, w, h
BOOM_SIDE = -1.0                                            # the intercom boom comes from the LEFT cheek (away from this camera)


# ---- wear on the kit's own parts ---------------------------------------------------------------------------------
TIP_GREY, TIP_ROUGH, TIP_STRENGTH = (0.082, 0.080, 0.075), 0.47, 0.75     # fingertips and pads worn smooth and grey (where the glove holds)
SMUDGE, SMUDGE_SCALE = 0.8, 17.0                            # how far the helmet's clear coat is dulled in clouds (0 none), their size (1/m)
GRIME, GRIME_STRENGTH = (0.42, 0.39, 0.34), 0.50            # the gloves' grey is not one grey: oil and dust in clouds (a multiply)
SEAM_DIRT, SEAM_DIRT_REACH = 0.95, 0.0050                    # how dark the dirt in the gloves' seams and finger forks is, how far from a seam it reaches (m)
FRAYS = 3                                                   # places where an outside seam of a glove has frayed (2 right, 1 left)
FRAY_THREADS = 17                                           # loose threads at each
BELT_FUZZ = 60                                              # short fibres on each shoulder belt at its adjuster
SEED_FRAY = 7
LABELS = (  # (the kit's patch, ground, ink, rows of type)
    ("strap_R", (0.72, 0.70, 0.62), (0.03, 0.03, 0.035), 9), ("strap_L", (0.72, 0.70, 0.62), (0.03, 0.03, 0.035), 9),
    ("cuff_R", (0.060, 0.061, 0.060), (0.185, 0.180, 0.165), 1), ("cuff_L", (0.060, 0.061, 0.060), (0.185, 0.180, 0.165), 1),
    ("arm_R", (0.022, 0.060, 0.052), (0.15, 0.17, 0.155), 3), ("collar_back", (0.70, 0.69, 0.64), (0.35, 0.03, 0.03), 2),
)
PRINT_SECOND, PRINT_OCHRE, PRINT_LEFT = 0.0, 0.40, 0.50
WET_SHOULDER_REACH = (0.07, 0.24)                           # metres from the right shoulder joint: soaked .. dry (rain only)


def _collection():
    sc = bpy.context.scene
    c = bpy.data.collections.get(ID) or bpy.data.collections.new(ID)
    if c.name not in sc.collection.children:
        sc.collection.children.link(c)
    return c


def build_figure(coll):
    """The figure of the operate kit, modelled with the hands near the rim."""
    fig = operate.figure(NAME, collection=coll, body=pilot.person(), seed=pilot.SEED,
                         head="helmet", form="full", visor="smoke", peak=True, harness=True, yoke=True,
                         hands="gloves", suit=SUIT, second=SECOND, shell=SHELL, stripe=(.010,.011,.013), glove=GLOVE, palm=PALM,
                         thread=THREAD, worn=WORN, patches=True, detail=DETAIL)
    return fig


# ======================================================================================================================
# the dress of the helmet: surface sampling, patches that lie on the shell, type
# ======================================================================================================================
def _mat(name, rgb, rough=0.5, metallic=0.0, coat=0.0, alpha=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if coat and "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.12
    return m


class _Shell:
    """The helmet as it is rendered (rounded), in the pose it was modelled in, to lay things on: rays from outside
    towards its centre. Directions are given in the helmet's own frame (see STICKERS)."""

    def __init__(self, fig):
        from mathutils.bvhtree import BVHTree
        arm = fig.root.data
        was = arm.pose_position
        arm.pose_position = 'REST'
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        ob = fig.parts["helmet"].evaluated_get(dg)
        me = ob.to_mesh()
        V = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3)
        self.mat = np.empty(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get("material_index", self.mat)
        polys = [tuple(p.vertices) for p in me.polygons]
        self.tree = BVHTree.FromPolygons([tuple(v) for v in V], polys)
        ob.to_mesh_clear()
        arm.pose_position = was
        bpy.context.view_layer.update()
        body = fig.body
        m, s = body.m, body.stature / 1.756
        self.c = np.asarray(body.up([0.0, 0.112 * s, m["sitting height"] - 0.5 * m["head height"]]), float)
        self.L = np.asarray(body.lean_matrix, float)

    def direction(self, az, el):
        a, e = math.radians(az), math.radians(el)
        return self.L @ np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])

    def cast(self, origin, direction):
        hit = self.tree.ray_cast(Vector(origin.tolist()), Vector(direction.tolist()), 0.6)
        if hit[0] is None:
            return None
        return np.array(hit[0]), np.array(hit[1]), int(self.mat[hit[2]])

    def at(self, az, el):
        """(point, outward normal, material index) where the ray from outside along that direction meets the helmet."""
        d = self.direction(az, el)
        h = self.cast(self.c + d * 0.45, -d)
        if h is None:
            return self.c + d * 0.13, d, -1
        p, n, mi = h
        return p, (n if n @ d > 0 else -n), mi

    def frame(self, az, el, turn=0.0):
        """A place on the shell: point, normal, the tangent to the reader's right and the tangent up."""
        p, n, mi = self.at(az, el)
        up = self.L @ np.array([0.0, 0.0, 1.0])
        eu = np.cross(up, n)
        eu = eu / max(np.linalg.norm(eu), 1e-9)
        ev = np.cross(n, eu)
        a = math.radians(turn)
        return p, n, math.cos(a) * eu + math.sin(a) * ev, -math.sin(a) * eu + math.cos(a) * ev, mi

    def lay(self, fr, uv, lift):
        """Points (u, v) metres in the place's tangent plane, laid on the shell and lifted off it by `lift` (a number
        or one per point)."""
        p, n, eu, ev, _ = fr
        uv = np.asarray(uv, float)
        lift = np.broadcast_to(np.asarray(lift, float), (len(uv),))
        out = np.empty((len(uv), 3))
        for i, (u, v) in enumerate(uv):
            q = p + eu * u + ev * v
            h = self.cast(q + n * 0.04, -n)
            if h is None:
                out[i] = q + n * lift[i]
            else:
                hn = h[1] if h[1] @ n > 0 else -h[1]
                out[i] = h[0] + hn * lift[i]
        return out


def _on_head(fig, coll, name, V, F, mat, smooth=True, uv=None):
    """A mesh given in the figure's frame at rest, carried by the head bone exactly as the helmet is."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(f) for f in F])
    me.update()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if uv is not None:
        lay = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li, vi in zip(poly.loop_indices, poly.vertices):
                lay.data[li].uv = (float(uv[vi][0]), float(uv[vi][1]))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.parent = fig.root
    g = ob.vertex_groups.new(name="head")
    g.add(list(range(len(V))), 1.0, 'REPLACE')
    md = ob.modifiers.new("bones", "ARMATURE")
    md.object = fig.root
    return ob


def _grid(w, h, cell):
    nu, nv = max(2, int(round(w / cell)) + 1), max(2, int(round(h / cell)) + 1)
    u, v = np.meshgrid(np.linspace(-w / 2, w / 2, nu), np.linspace(-h / 2, h / 2, nv))
    uv = np.column_stack([u.ravel(), v.ravel()])
    F = [(j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i) for j in range(nv - 1) for i in range(nu - 1)]
    return uv, F, nu, nv


def _round_corners(uv, w, h, r):
    """Pull the grid's corner points in so that the patch has rounded corners (a cut sticker, not a pixel)."""
    out = uv.copy()
    cx, cy = w / 2 - r, h / 2 - r
    for i, (u, v) in enumerate(uv):
        du, dv = abs(u) - cx, abs(v) - cy
        if du > 0 and dv > 0:
            d = math.hypot(du, dv)
            if d > r:
                out[i] = (math.copysign(cx + du * r / d, u), math.copysign(cy + dv * r / d, v))
    return out


def _type(coll, word, height):
    """The outline of a word as a flat mesh (the built-in face), centred: (points (N, 2), faces)."""
    cu = bpy.data.curves.new("DRIVER_tmp_type", 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = word, height, 'CENTER', 'CENTER', 3
    ob = bpy.data.objects.new("DRIVER_tmp_type", cu)


    me = bpy.data.meshes.new_from_object(ob)
    if not len(me.vertices):
        bpy.data.meshes.remove(me)
        coll.objects.link(ob)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    P = np.array([(v.co.x, v.co.y) for v in me.vertices], float).reshape(-1, 2)
    F = [tuple(p.vertices) for p in me.polygons]
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    if len(P):
        P = P - 0.5 * (P.min(0) + P.max(0))
    return P, F


def _label(fig, coll, shell, name, word, az, el, w, h, turn, ground, ink, lifts=False, rough=0.38, cell=0.0022,
           thick=0.00012, shear=0.0, ink_scale=0.52, rng=None):
    """A sticker (or a strip of tape) lying on the shell, with a word on it; one corner stands off if `lifts`."""
    fr = shell.frame(az, el, turn)
    uv, F, nu, nv = _grid(w, h, cell)
    uvr = _round_corners(uv, w, h, min(0.0022, 0.3 * h))
    lift = np.full(len(uv), thick)
    if lifts:                                                # a corner that has let go: it stands off and curls
        corner = np.array([w / 2, -h / 2])
        d = np.linalg.norm(uv - corner, axis=1)
        k = np.clip(1.0 - d / (0.55 * h + 0.004), 0.0, 1.0)
        lift = lift + 0.0021 * k * k
    V = shell.lay(fr, uvr, lift)
    tex = np.column_stack([uv[:, 0] / w + 0.5, uv[:, 1] / h + 0.5])
    gm = _mat("DRIVER_helmet_%s_ground" % name, ground, rough)
    _age_print(gm)
    obs = [_on_head(fig, coll, "DRIVER_helmet_%s" % name, V, F, gm, uv=tex)]
    P, TF = _type(coll, word, h * ink_scale)
    if len(P):
        k = min(1.0, 0.86 * w / max(np.ptp(P[:, 0]), 1e-6))
        P = P * k
        if shear:
            P[:, 0] += shear * P[:, 1]
        if rng is not None:
            P[:, 1] += 0.0009 * np.sin(P[:, 0] / w * 7.0 + rng.uniform(0, 6.0)) + 0.012 * P[:, 0] * rng.uniform(-1, 1)
        im = _mat("DRIVER_helmet_%s_ink" % name, ink, 0.55)
        _age_print(im, rub=0.5)
        obs.append(_on_head(fig, coll, "DRIVER_helmet_%s_ink" % name, shell.lay(fr, P, thick + 0.00007), TF, im, smooth=False))
    return obs


def _age_print(mat, rub=0.0):
    """A print that has been on the helmet for a season: dust in clouds greys it, fine scratches change its sheen,
    and (rub) the ink is thin in places. On object coordinates: the patch is rigid with the head."""
    nt, b = mat.node_tree, _principled(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1, n2 = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeTexNoise")
    for nz, sc in ((n1, 55.0), (n2, 900.0)):
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = sc, 4.0
    dust = nt.nodes.new("ShaderNodeMapRange")
    dust.inputs["From Min"].default_value, dust.inputs["From Max"].default_value = 0.42, 0.72
    dust.inputs["To Min"].default_value, dust.inputs["To Max"].default_value = 0.0, 0.55
    nt.links.new(n1.outputs["Fac"], dust.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.inputs[6].default_value = b.inputs["Base Color"].default_value
    mix.inputs[7].default_value = (0.022, 0.021, 0.019, 1.0)
    f = dust.outputs["Result"]
    if rub:
        f = _math(nt, 'MAXIMUM', f, _math(nt, 'MULTIPLY', _math(nt, 'GREATER_THAN', n2.outputs["Fac"], 0.62), rub))
    nt.links.new(f, mix.inputs[0])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    r = _math(nt, 'ADD', b.inputs["Roughness"].default_value - 0.08, _math(nt, 'MULTIPLY', n2.outputs["Fac"], 0.22))
    nt.links.new(r, b.inputs["Roughness"])


def helmet_stickers(fig, coll, shell):
    """Four stickers of invented words; two have a corner that lifts."""
    out = []
    for name, word, az, el, w, h, turn, ground, ink, lifts in STICKERS:
        out += _label(fig, coll, shell, "sticker_" + name, word, az, el, w, h, turn, ground, ink, lifts)
    return out


def helmet_tape(fig, coll, shell):

    word, az, el, w, h, turn = TAPE
    rng = np.random.default_rng(SEED_DRESS)
    return _label(fig, coll, shell, "tape_name", word, az, el, w, h, turn, (0.008, 0.009, 0.011), (0.022, 0.023, 0.025), lifts=True,
                  rough=0.85, thick=0.00022, shear=0.22, ink_scale=0.60, rng=rng)


def helmet_tearoff(fig, coll, shell):
    """The tab of a tear-off film at the visor's right end: a small tongue that stands off the visor."""
    az, el = TEAROFF
    fr = shell.frame(az, el, 20.0)
    uv, F, nu, nv = _grid(0.014, 0.008, 0.0014)
    uvr = _round_corners(uv, 0.014, 0.008, 0.0035)
    k = np.clip((uv[:, 0] + 0.007) / 0.014, 0.0, 1.0)        # the free end (reader's right) stands off
    V = shell.lay(fr, uvr, 0.0002 + 0.0038 * k * k)
    tm = _mat("DRIVER_helmet_tearoff", (0.10, 0.11, 0.10), 0.12)
    pb = _principled(tm)
    if "Transmission Weight" in pb.inputs:
        pb.inputs["Transmission Weight"].default_value = 0.6
    tab = _on_head(fig, coll, "DRIVER_helmet_tearoff_tab", V, F, tm)
    sm = tab.modifiers.new("thick", "SOLIDIFY")
    sm.thickness = 0.00030
    # the button the films sit on
    p, n, eu, ev, _ = shell.frame(az - 4.0, el, 0.0)
    ring = np.array([[0.0038 * math.cos(a), 0.0038 * math.sin(a)] for a in np.linspace(0, 2 * math.pi, 20, endpoint=False)])
    top = shell.lay((p, n, eu, ev, 0), ring * 0.8, 0.0024)
    base = shell.lay((p, n, eu, ev, 0), ring, 0.0001)
    V2 = np.vstack([base, top, top.mean(0)[None]])
    F2 = [(i, (i + 1) % 20, 20 + (i + 1) % 20, 20 + i) for i in range(20)] + [(20 + i, 20 + (i + 1) % 20, 40) for i in range(20)]
    post = _on_head(fig, coll, "DRIVER_helmet_tearoff_post", V2, F2, _mat("DRIVER_helmet_tearoff_post", (0.02, 0.02, 0.022), 0.4))
    return [tab, post]


def helmet_mud(fig, coll, shell):
    """Flecks of mud thrown up at the last service, dried on the visor's lower edge and the chin bar (wet and dark in rain)."""
    rng = np.random.default_rng(SEED_DRESS + 1)
    wet = base.wet()
    mat = _mat("DRIVER_helmet_mud", (0.060, 0.043, 0.028) if wet else (0.21, 0.16, 0.11), 0.42 if wet else 0.92)
    out = []
    for i, (az, el, size) in enumerate(MUD_FLECKS):
        fr = shell.frame(az, el, rng.uniform(0, 360))
        n = 14
        a = np.linspace(0, 2 * math.pi, n, endpoint=False)
        r = size * (0.55 + 0.45 * rng.random(n)) * np.where(np.abs(np.sin(a)) > 0.5, 1.0, 1.5)      # a run downwards
        ringp = np.column_stack([r * np.cos(a), r * np.sin(a)])
        V = np.vstack([shell.lay(fr, ringp, 0.00006), shell.lay(fr, ringp * 0.5, 0.00035 + 0.07 * size), shell.lay(fr, np.zeros((1, 2)), 0.0005 + 0.09 * size)])
        F = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [(n + k, n + (k + 1) % n, 2 * n) for k in range(n)]
        out.append(_on_head(fig, coll, "DRIVER_helmet_mud_%d" % i, V, F, mat))
    return out


def helmet_scuffs(fig, coll, shell):
    """Where the shell rubs on the seat's head wings: the clear coat gone matt in a patch of fine scratches."""
    m = bpy.data.materials.new("DRIVER_helmet_scuff")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.16, 0.16, 0.165, 1.0)
    b.inputs["Roughness"].default_value = 0.72
    uvn, mp, nz = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeMapping"), nt.nodes.new("ShaderNodeTexNoise")
    mp.inputs["Scale"].default_value = (3.0, 90.0, 1.0)      # streaks along the rub
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 6.0, 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.50, 0.68
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = 'SPHERICAL'
    mp2 = nt.nodes.new("ShaderNodeMapping")
    mp2.inputs["Location"].default_value = (-1.0, -1.0, 0.0)
    mp2.inputs["Scale"].default_value = (2.0, 2.0, 1.0)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    nt.links.new(uvn.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(uvn.outputs["UV"], mp2.inputs["Vector"])
    nt.links.new(mp2.outputs["Vector"], grad.inputs["Vector"])
    nt.links.new(ramp.outputs["Color"], mul.inputs[0])
    nt.links.new(grad.outputs["Fac"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], b.inputs["Alpha"])
    out = []
    for i, (az, el, w, h) in enumerate(SCUFFS):
        fr = shell.frame(az, el, 12.0 if i == 0 else -8.0)
        uv, F, nu, nv = _grid(w, h, 0.003)
        V = shell.lay(fr, uv, 0.00005)
        tex = np.column_stack([uv[:, 0] / w + 0.5, uv[:, 1] / h + 0.5])
        o = _on_head(fig, coll, "DRIVER_helmet_scuff_%d" % i, V, F, m, uv=tex)
        o.visible_shadow = False
        out.append(o)
    return out


def _tube(path, r, seg=10):
    """A round tube along points (N, 3): (V, F), closed with fans at both ends."""
    P = np.asarray(path, float)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    ref = np.array([0.0, 0.0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    V, F = [], []
    n1 = np.cross(T[0], ref)
    n1 /= np.linalg.norm(n1)
    rr = np.broadcast_to(np.asarray(r, float), (len(P),))
    for i in range(len(P)):
        n1 = n1 - T[i] * (n1 @ T[i])
        n1 /= max(np.linalg.norm(n1), 1e-12)
        n2 = np.cross(T[i], n1)
        for k in range(seg):
            a = 2 * math.pi * k / seg
            V.append(P[i] + rr[i] * (math.cos(a) * n1 + math.sin(a) * n2))
    for i in range(len(P) - 1):
        for k in range(seg):
            F.append((i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k))
    V.append(P[0])
    V.append(P[-1])
    a, b = len(V) - 2, len(V) - 1
    F += [(a, (k + 1) % seg, k) for k in range(seg)] + [(b, (len(P) - 1) * seg + k, (len(P) - 1) * seg + (k + 1) % seg) for k in range(seg)]
    return np.array(V), F


def helmet_boom(fig, coll, shell):
    """The intercom: a boom from the left cheek round to the mouth with its foam, and the plug with a short lead
    low at the left rear (LIFE's curly lead on RIG_cable comes down to it)."""
    sg = BOOM_SIDE                                           # -1: the left side (az 180 is left)
    az0 = 180.0 if sg < 0 else 0.0
    pts = []
    for k in np.linspace(0.0, 1.0, 14):
        az = az0 + (-sg) * (-1.0) * 0.0 + (180.0 - 82.0 * k if sg < 0 else 82.0 * k) - (180.0 if sg < 0 else 0.0) + az0
        p, n, _ = shell.at(180.0 - 78.0 * k if sg < 0 else 78.0 * k, -52.0 - 6.0 * k)
        pts.append(p + n * (0.006 + 0.010 * k))
    V, F = _tube(pts, 0.0026, 8)
    black = _mat("DRIVER_helmet_boom_mat", (0.012, 0.012, 0.013), 0.5)
    out = [_on_head(fig, coll, "DRIVER_helmet_boom", V, F, black)]
    end, prev = np.array(pts[-1]), np.array(pts[-2])
    d = (end - prev) / np.linalg.norm(end - prev)
    V, F = _tube([end - d * 0.004, end + d * 0.004, end + d * 0.014, end + d * 0.021], [0.006, 0.0085, 0.0085, 0.005], 12)
    out.append(_on_head(fig, coll, "DRIVER_helmet_boom_foam", V, F, _mat("DRIVER_helmet_boom_foam_mat", (0.02, 0.02, 0.02), 0.95)))
    # the plug and its short lead
    p, n, _ = shell.at(-118.0 if sg < 0 else -62.0, -48.0)
    down = shell.L @ np.array([0.0, -0.25, -1.0])
    down /= np.linalg.norm(down)
    V, F = _tube([p + n * 0.004, p + n * 0.004 + down * 0.012, p + n * 0.005 + down * 0.030, p + n * 0.006 + down * 0.038], [0.0062, 0.0062, 0.0050, 0.0030], 12)
    out.append(_on_head(fig, coll, "DRIVER_helmet_plug", V, F, _mat("DRIVER_helmet_plug_mat", (0.02, 0.02, 0.022), 0.35)))
    q = p + n * 0.006 + down * 0.038
    lead = [q + down * 0.012 * i + n * 0.004 * math.sin(i * 0.9) for i in range(8)]
    V, F = _tube(lead, 0.0021, 8)
    out.append(_on_head(fig, coll, "DRIVER_helmet_plug_lead", V, F, black))
    return out


def helmet_clips(fig, coll, shell):
    """The tether's clip on the post behind each ear: a small sprung steel hook, scratched from being opened with gloves on."""
    m = bpy.data.materials.new("DRIVER_helmet_clip_steel")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.42, 0.42, 0.43, 1.0)
    b.inputs["Metallic"].default_value = 1.0
    nz, ramp = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeValToRGB")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 420.0, 5.0
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (0.22, 0.22, 0.22, 1.0), (0.55, 0.55, 0.55, 1.0)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Roughness"])
    out = []
    for i, az in enumerate((-30.0, -150.0)):                 # low behind each ear: right, left
        p, n, eu, ev, _ = shell.frame(az, -34.0, 0.0)
        a = np.linspace(-0.6 * math.pi, 1.1 * math.pi, 18)
        path = [p + n * 0.0075 + 0.0095 * (math.cos(t) * eu + math.sin(t) * ev) - ev * 0.004 for t in a]
        path += [path[-1] - ev * 0.006 * k + n * 0.001 * k for k in (1, 2, 3)]
        V, F = _tube(path, 0.0016, 8)
        out.append(_on_head(fig, coll, "DRIVER_helmet_tether_clip_%s" % "RL"[i], V, F, m))
    return out


def helmet_drops(fig, coll, shell):
    """Rain only: beads of water on the shell and the visor (region_driver_fine)."""
    import region_driver_fine as fine
    return fine.helmet_drops(fig, coll, shell, sys.modules[__name__])


def _blur_like(fig, objs):
    """What rides the figure's bones is blurred as the figure's own parts are (the same motion steps, deformation on)."""
    ref = fig.parts.get("helmet") or fig.parts.get("suit")
    for o in objs:
        try:
            o.cycles.use_motion_blur = True
            o.cycles.use_deform_motion = True
            if ref is not None:
                o.cycles.motion_steps = ref.cycles.motion_steps
        except Exception:
            pass


def dress_helmet(fig, coll):
    shell = _Shell(fig)
    chin_paint(fig, shell)
    made = []
    for f in (helmet_stickers, helmet_tape, helmet_tearoff, helmet_mud, helmet_scuffs, helmet_boom, helmet_clips, helmet_drops):
        try:
            made += f(fig, coll, shell)
        except Exception as e:                               # a sticker must never cost the driver
            import traceback
            traceback.print_exc()
            print("DRIVER %s not made: %s" % (f.__name__, e))
    # Size the rigid shell and its trim as one, about the head datum.
    # Leave the back of the helmet, pivot centres and tether mounts alone.
    # Forward axis is +Y in the helmet's own rest frame. Fit this before
    # deformation, preserving every head and harness key.
    for ob in [fig.parts["helmet"], *made]:
        verts = ob.data.vertices
        co = np.empty(len(verts)*3, dtype=np.float32)
        verts.foreach_get("co", co)
        q = (co.reshape(-1,3) - shell.c) @ shell.L
        q[:,1] += .020 * np.maximum((q[:,1] - .016)/.134, 0.)
        q[:,2] += .022 * np.maximum((q[:,2] - .020)/.117, 0.)
        co.reshape(-1,3)[:] = q @ shell.L.T + shell.c
        verts.foreach_set("co", co)
        ob.data.update()
    _blur_like(fig, made)
    print("DRIVER helmet dress: %d objects" % len(made))
    return made


# ======================================================================================================================
# wear on the figure's own parts: materials that read the kit's attributes, loose threads, labels
# ======================================================================================================================
def _principled(mat):
    return next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)


def _blend_in(mat, fac, colour=None, rough=None, multiply=False):
    """Lead what goes into the material's base colour and roughness through a mix with `colour` / `rough` by `fac`
    (a socket). The material stays the kit's; nothing is replaced."""
    nt, b = mat.node_tree, _principled(mat)
    if b is None:
        return
    if colour is not None:
        sk = b.inputs["Base Color"]
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = 'RGBA', ('MULTIPLY' if multiply else 'MIX')
        if sk.links:
            nt.links.new(sk.links[0].from_socket, mix.inputs[6])
        else:
            mix.inputs[6].default_value = sk.default_value
        mix.inputs[7].default_value = (colour[0], colour[1], colour[2], 1.0)
        nt.links.new(fac, mix.inputs[0])
        nt.links.new(mix.outputs[2], sk)
    if rough is not None:
        sk = b.inputs["Roughness"]
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = 'FLOAT'
        if sk.links:
            nt.links.new(sk.links[0].from_socket, mix.inputs[2])
        else:
            mix.inputs[2].default_value = sk.default_value
        mix.inputs[3].default_value = rough
        nt.links.new(fac, mix.inputs[0])
        nt.links.new(mix.outputs[0], sk)


def _blend_socket(mat, socket, fac, value):
    """Lead one number of the material's Principled node (roughness, coat roughness ...) through a mix with `value`."""
    nt, b = mat.node_tree, _principled(mat)
    if b is None or socket not in b.inputs:
        return False
    sk = b.inputs[socket]
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'FLOAT'
    if sk.links:
        nt.links.new(sk.links[0].from_socket, mix.inputs[2])
    else:
        mix.inputs[2].default_value = sk.default_value
    mix.inputs[3].default_value = value
    nt.links.new(fac, mix.inputs[0])
    nt.links.new(mix.outputs[0], sk)
    return True


def _math(nt, op, a, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation, n.use_clamp = op, clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def chin_paint(fig, shell):
    """Dull red cheek and chin with one narrow off-white line.
    Use the same two coordinates on the two pieces under the visor. Cut
    the edges in the shader so they survive subdivision and animation.
    """
    me = fig.parts["helmet"].data
    mat = fig.materials["helmet.paint"]
    nt = mat.node_tree
    p = np.empty(3*len(me.vertices), dtype=np.float32)
    me.vertices.foreach_get("co", p)
    x, y, z = ((p.reshape(-1,3) - shell.c) @ shell.L).T
    m, scale = fig.body.m, fig.body.stature / 1.756
    def field(name, value):
        me.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", value.astype(np.float32))
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = name
        return attr.outputs["Fac"]
    # Keep the shell deep black, with the strongest reflected light
    # on the visor. The cheek line sits below the visor pivot.
    b = _principled(mat)
    b.inputs["Specular IOR Level"].default_value = .20
    b.inputs["Coat IOR"].default_value = 1.23
    # Position around the cheek, and height down from the centre.
    lon = np.arctan2(y/(0.5*m["head length"] + .040*scale),
                    abs(x)/(0.5*m["head breadth"] + .045*scale))
    u = field("chin_arc", np.clip(lon, -.54, 1.12))
    h = field("chin_drop", -z/(0.5*m["head height"] + .022*scale))
    def op(mode, a, b=None):
        return _math(nt, mode, a, b)
    def slope(c, k):
        return op('ADD', c, op('MULTIPLY', k, u))
    def edge(d):
        # About a millimetre of feather at full scale.
        return _math(nt, 'ADD', .5, op('MULTIPLY', d, 120.), clamp=True)
    border = op('SUBTRACT', h, op('MINIMUM', .464, slope(.255, .438)))
    red = op('MINIMUM', border, op('SUBTRACT', .752, h))
    _blend_in(mat, edge(red), colour=STRIPE, rough=.47)
    d = op('ABSOLUTE', op('SUBTRACT', h, slope(.591, .065)))
    # One tapered stroke, notched at the rear as in the f289 close-up.
    outer = op('SUBTRACT', slope(.046, -.028), d)
    notch = op('SUBTRACT', d, slope(.011, -.052))
    white = op('MINIMUM', outer, notch)
    _blend_in(mat, edge(white), colour=(.137,.133,.127))


def wear_gloves(fig):
    """Fingertips and pads worn smooth and grey: where the kit's `wear` says the glove holds, outside the palm's
    own leather, the knit has gone flat, paler and a little shiny (eight fingertips; the thumbs' too)."""
    mat = fig.materials.get("glove")
    if mat is None or _principled(mat) is None:
        return 0
    nt = mat.node_tree
    wear, palm = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeAttribute")
    wear.attribute_name, palm.attribute_name = "wear", "palm"
    nz = nt.nodes.new("ShaderNodeTexNoise")
    rest = nt.nodes.new("ShaderNodeAttribute")
    rest.attribute_name = "rest"
    nt.links.new(rest.outputs["Vector"], nz.inputs["Vector"])
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 260.0, 3.0
    f = _math(nt, 'MULTIPLY', _math(nt, 'POWER', wear.outputs["Fac"], 1.6), _math(nt, 'SUBTRACT', 1.0, _math(nt, 'MULTIPLY', palm.outputs["Fac"], 0.8), clamp=True))
    f = _math(nt, 'MULTIPLY', f, _math(nt, 'ADD', 0.55, nz.outputs["Fac"]))
    f = _math(nt, 'MULTIPLY', f, TIP_STRENGTH, clamp=True)
    _blend_in(mat, f, colour=TIP_GREY, rough=TIP_ROUGH)
    # grime in clouds: two sizes of noise on the cloth's own (rest) coordinates, so that it stays on the glove
    g1, g2 = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeTexNoise")
    for g, sc in ((g1, 38.0), (g2, 150.0)):
        nt.links.new(rest.outputs["Vector"], g.inputs["Vector"])
        g.inputs["Scale"].default_value, g.inputs["Detail"].default_value, g.inputs["Roughness"].default_value = sc, 5.0, 0.62
    cloud = _math(nt, 'ADD', _math(nt, 'MULTIPLY', g1.outputs["Fac"], 0.7), _math(nt, 'MULTIPLY', g2.outputs["Fac"], 0.3))
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 0.40, 0.66
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 0.0, GRIME_STRENGTH
    nt.links.new(cloud, ramp.inputs["Value"])
    _blend_in(mat, ramp.outputs["Result"], colour=GRIME, multiply=True)
    # dirt sits in the seams and between the fingers: darker along every outside seam (`sd`: metres from it) and in the forks
    me = fig.parts["glove.R"].data
    if "sd" in me.attributes and "fork" in me.attributes:
        sd, fork = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeAttribute")
        sd.attribute_name, fork.attribute_name = "sd", "fork"
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.0004, SEAM_DIRT_REACH
        mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = SEAM_DIRT, 0.0
        nt.links.new(_math(nt, 'ABSOLUTE', sd.outputs["Fac"]), mr.inputs["Value"])
        f2 = _math(nt, 'MAXIMUM', mr.outputs["Result"], _math(nt, 'MULTIPLY', fork.outputs["Fac"], SEAM_DIRT))
        f2 = _math(nt, 'MULTIPLY', f2, _math(nt, 'ADD', 0.5, g2.outputs["Fac"]), clamp=True)
        _blend_in(mat, f2, colour=(0.36, 0.33, 0.29), multiply=True)
    for name,c in [('ivory',(.163,.166,.147)),('ochre',(.283,.165,.029))]:
        mask = nt.nodes.new("ShaderNodeAttribute")
        mask.attribute_name = name
        worn = _math(nt,'MULTIPLY',_math(nt,'MULTIPLY',mask.outputs["Fac"],_math(nt,'ADD',nz.outputs["Fac"],.33),clamp=True),PRINT_LEFT)
        _blend_in(mat,worn,colour=c,rough=.59)
    # Matte, dark grey backs under the bright windscreen. Reduce the
    # bright grazing reflection from the stock pale knit as well.
    b = _principled(mat)
    b.inputs["Sheen Weight"].default_value = 0.083
    b.inputs["Specular IOR Level"].default_value = 0.19
    # figure() makes one material per glove with the same slot key.
    # Apply the finish to both. The stock slot lookup returns just one.
    for side in ('L','R'):
        fig.parts['glove.'+side].data.materials[0] = mat
    return 8


def _threads(src, picks, rng, count, length, name, coll, fig, mat, thick=0.00030):
    """Loose fibres that stand off the mesh `src` at the vertices `picks` and curl; each is carried by the bones of the
    vertex it grows from, so it goes where the cloth under it goes. Returns the object (or None)."""
    me = src.data
    nvt = len(me.vertices)
    co, no = np.empty(nvt * 3), np.empty(nvt * 3)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", no)
    co, no = co.reshape(-1, 3), no.reshape(-1, 3)
    names = [g.name for g in src.vertex_groups]
    V, F, W = [], [], {}
    for _ in range(count):
        vi = int(picks[rng.integers(len(picks))])
        n = no[vi]
        tng = np.cross(n, rng.standard_normal(3))
        tng /= max(np.linalg.norm(tng), 1e-9)
        d = n * rng.uniform(0.5, 1.0) + tng * rng.uniform(0.3, 1.1)
        d /= np.linalg.norm(d)
        L = rng.uniform(*length)
        curl = np.cross(d, rng.standard_normal(3)) * rng.uniform(0.2, 0.9)
        pts = [co[vi] - n * 0.0003 + d * L * u + curl * L * u * u * 0.6 + np.array([0, 0, -1.0]) * L * u * u * 0.25 for u in np.linspace(0, 1, 6)]
        tv, tf = _tube(pts, np.linspace(thick, 0.55 * thick, 6), 4)
        b0 = len(V)
        V += list(tv)
        F += [tuple(i + b0 for i in f) for f in tf]
        for g in me.vertices[vi].groups:
            W.setdefault(names[g.group], []).append((b0, len(tv), g.weight))
    if not V:
        return None
    m2 = bpy.data.meshes.new(name)
    m2.from_pydata([tuple(map(float, v)) for v in V], [], F)
    m2.update()
    m2.materials.append(mat)
    ob = bpy.data.objects.new(name, m2)
    coll.objects.link(ob)
    ob.parent = fig.root
    for gname, runs in W.items():
        g = ob.vertex_groups.new(name=gname)
        for b0, cnt, w in runs:
            g.add(list(range(b0, b0 + cnt)), w, 'REPLACE')
    md = ob.modifiers.new("bones", "ARMATURE")
    md.object = fig.root
    return ob


def _rest_points(ob):
    me = ob.data
    co, no = np.empty(len(me.vertices) * 3), np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", no)
    return co.reshape(-1, 3), no.reshape(-1, 3)


def fray_gloves(fig, coll):
    """Loose threads where an outside seam has frayed (FRAYS places: two on the right glove, one on the left)."""
    rng = np.random.default_rng(SEED_FRAY)
    mat = _mat("DRIVER_glove_fray_thread", (0.27, 0.26, 0.235), 0.9)
    made, want = [], [("R", 0), ("R", 1), ("L", 0)][:FRAYS]
    for sd in "RL":
        n_here = sum(1 for w in want if w[0] == sd)
        gob = fig.parts["glove." + sd]
        me = gob.data
        if not n_here or "sd" not in me.attributes:
            continue
        seam = np.empty(len(me.vertices))
        me.attributes["sd"].data.foreach_get("value", seam)
        co, no = _rest_points(gob)
        on = np.where((np.abs(seam) < 0.0007) & (no[:, 2] > 0.25))[0]       # on a seam, on the side that faces up and back (the camera's)
        if len(on) < 20:
            on = np.where(np.abs(seam) < 0.0012)[0]
        if len(on) == 0:
            continue
        for k in range(n_here):
            centre = co[on[rng.integers(len(on))]]
            near = on[np.linalg.norm(co[on] - centre, axis=1) < 0.009]
            ob = _threads(gob, near, rng, FRAY_THREADS, (0.003, 0.009), "DRIVER_glove_fray_%s%d" % (sd, k), coll, fig, mat, thick=0.00023)
            if ob is not None:
                made.append(ob)
    return made


def smudge_shell(fig):
    """The helmet's clear coat is not a mirror all over: glove marks, dried drops and dust dull it in clouds (it has
    been put on and taken off with dirty gloves all day), most on the flank where the hand takes it."""
    mat = fig.materials.get("helmet.paint")
    if mat is None or _principled(mat) is None:
        return 0
    nt = mat.node_tree
    rest = nt.nodes.new("ShaderNodeAttribute")
    rest.attribute_name = "rest"
    n1, n2 = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeTexNoise")
    for nz, sc, det in ((n1, SMUDGE_SCALE, 4.0), (n2, SMUDGE_SCALE * 9.0, 3.0)):
        nt.links.new(rest.outputs["Vector"], nz.inputs["Vector"])
        nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value, nz.inputs["Roughness"].default_value = sc, det, 0.6
    cloud = _math(nt, 'ADD', _math(nt, 'MULTIPLY', n1.outputs["Fac"], 0.75), _math(nt, 'MULTIPLY', n2.outputs["Fac"], 0.25))
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.44, 0.70
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 0.0, SMUDGE
    nt.links.new(cloud, mr.inputs["Value"])
    f = mr.outputs["Result"]
    done = sum(bool(_blend_socket(mat, sk, f, v)) for sk, v in (("Roughness", 0.38), ("Coat Roughness", 0.20)))
    _blend_in(mat, _math(nt, 'MULTIPLY', f, 0.35), colour=(0.033, 0.032, 0.031))
    return done


def fuzz_belts(fig, coll):
    """The webbing gone fuzzy where it runs through the adjuster of each shoulder belt (under the belt's label)."""
    rng = np.random.default_rng(SEED_FRAY + 3)
    har = fig.parts.get("harness")
    if har is None:
        return []
    co, no = _rest_points(har)
    mat = _mat("DRIVER_belt_fuzz_thread", (0.05, 0.05, 0.055), 0.95)
    made = []
    for sd in "RL":
        pt = fig.patches.get("strap_" + sd)
        if pt is None:
            continue
        pc = _rest_points(pt)[0].mean(0)
        d = np.linalg.norm(co - pc, axis=1)
        picks = np.where((d > 0.035) & (d < 0.085) & (co[:, 2] < pc[2] - 0.02))[0]      # below the label: the adjuster and the belt under it
        if len(picks) == 0:
            picks = np.where((d > 0.03) & (d < 0.09))[0]     # the belt beside the label, wherever the adjuster lies
        if len(picks) == 0:
            continue
        ob = _threads(har, picks, rng, BELT_FUZZ, (0.0012, 0.0035), "DRIVER_belt_fuzz_" + sd, coll, fig, mat, thick=0.00010)
        if ob is not None:
            made.append(ob)
    return made


def cuff_print(nt,uv,name):
    # A slanted woven wordmark, VESK as on the helmet. Generate the
    # four-letter stencil directly. Keep it packed in the shot.
    image=bpy.data.images.new(name+"_ink",width=384,height=256,alpha=False)
    y,x=np.mgrid[0:256,0:384]
    x=(x-193.-.16*(y-126.))
    y=y-126.
    def stem(a,b):
        ax,ay,bx,by=*a,*b
        dx,dy=bx-ax,by-ay
        s=np.clip(((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy),0.,1.)
        return np.maximum(abs(x-ax-s*dx),abs(y-ay-s*dy)) < 9.
    shapes=[
        [(-148,34),(-135,-35),(-120,-35),(-91,34)],
        [(-13,34),(-67,34),(-67,-35),(-14,-35)],
        [(-66,1),(-27,1)],
        [(71,34),(24,34),(15,23),(15,9),(25,0),(57,0),(67,-10),(67,-24),(57,-35),(10,-35)],
        [(98,34),(98,-35)],[(151,34),(100,-3),(121,11),(149,-35)]]
    mask = np.maximum.reduce([stem(a,b) for path in shapes for a,b in zip(path,path[1:])])
    pixels=np.ones((256,384,4),dtype=np.float32)
    pixels[:,:,:3]=mask[:,:,None]*(.88+.1*np.sin(y*.85))[:,:,None]
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image.pack()
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=image
    nt.links.new(uv,tex.inputs['Vector'])
    return tex.outputs['Color']


def _label_material(name, ground, ink, rows):
    """A woven label with rows of small type that cannot quite be read (no real wording): words of uneven length."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _principled(m)
    b.inputs["Roughness"].default_value = 0.78
    uv, sep = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs["UV"], sep.inputs[0])
    u, v = sep.outputs[0], sep.outputs[1]
    fr = _math(nt, 'FRACT', _math(nt, 'MULTIPLY', v, float(rows)))
    band = _math(nt, 'MULTIPLY', _math(nt, 'GREATER_THAN', fr, 0.30), _math(nt, 'LESS_THAN', fr, 0.74))
    row = _math(nt, 'FLOOR', _math(nt, 'MULTIPLY', v, float(rows)))
    comb, nz = nt.nodes.new("ShaderNodeCombineXYZ"), nt.nodes.new("ShaderNodeTexNoise")
    nt.links.new(_math(nt, 'MULTIPLY', u, 38.0), comb.inputs[0])
    nt.links.new(_math(nt, 'MULTIPLY', row, 7.3), comb.inputs[1])
    nt.links.new(comb.outputs[0], nz.inputs["Vector"])
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 1.0, 0.0
    words = _math(nt, 'GREATER_THAN', nz.outputs["Fac"], 0.43)
    glyph = nt.nodes.new("ShaderNodeTexNoise")
    comb2 = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(_math(nt, 'MULTIPLY', u, 260.0), comb2.inputs[0])
    nt.links.new(_math(nt, 'MULTIPLY', v, 3.0 * rows), comb2.inputs[1])
    nt.links.new(comb2.outputs[0], glyph.inputs["Vector"])
    glyph.inputs["Scale"].default_value = 1.0
    letters = _math(nt, 'GREATER_THAN', glyph.outputs["Fac"], 0.47)
    edge = _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', _math(nt, 'GREATER_THAN', u, 0.10), _math(nt, 'LESS_THAN', u, 0.90)),
                 _math(nt, 'MULTIPLY', _math(nt, 'GREATER_THAN', v, 0.10), _math(nt, 'LESS_THAN', v, 0.92)))
    fac = _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', band, words), _math(nt, 'MULTIPLY', letters, edge))
    if "label_cuff" in name:
        fac = cuff_print(nt, uv.outputs["UV"], name)
        rubbed = nt.nodes.new("ShaderNodeTexNoise")                 # the print is rubbed thin where the cuff is pulled on
        nt.links.new(uv.outputs["UV"], rubbed.inputs["Vector"])
        rubbed.inputs["Scale"].default_value, rubbed.inputs["Detail"].default_value, rubbed.inputs["Roughness"].default_value = 9.0, 4.0, 0.65
        keep = nt.nodes.new("ShaderNodeMapRange")
        keep.inputs["From Min"].default_value, keep.inputs["From Max"].default_value = 0.36, 0.62
        keep.inputs["To Min"].default_value, keep.inputs["To Max"].default_value = 0.22, 0.95
        nt.links.new(rubbed.outputs["Fac"], keep.inputs["Value"])
        fac = _math(nt, 'MULTIPLY', fac, keep.outputs["Result"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*ground, 1.0), (*ink, 1.0)
    nt.links.new(fac, mix.inputs[0])
    # no label is one flat tone: soil in clouds and the weave's grain over ground and ink alike
    soil, grain = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeTexNoise")
    for nz_, sc_, det_ in ((soil, 5.0, 4.0), (grain, 190.0, 2.0)):
        nt.links.new(uv.outputs["UV"], nz_.inputs["Vector"])
        nz_.inputs["Scale"].default_value, nz_.inputs["Detail"].default_value = sc_, det_
    dirt = nt.nodes.new("ShaderNodeMapRange")
    dirt.inputs["From Min"].default_value, dirt.inputs["From Max"].default_value = 0.38, 0.70
    dirt.inputs["To Min"].default_value, dirt.inputs["To Max"].default_value = 0.0, 0.42
    nt.links.new(soil.outputs["Fac"], dirt.inputs["Value"])
    f_soil = _math(nt, 'ADD', dirt.outputs["Result"], _math(nt, 'MULTIPLY', grain.outputs["Fac"], 0.16), clamp=True)
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type, mul.blend_type = 'RGBA', 'MULTIPLY'
    nt.links.new(f_soil, mul.inputs[0])
    nt.links.new(mix.outputs[2], mul.inputs[6])
    mul.inputs[7].default_value = (0.50, 0.47, 0.42, 1.0)
    nt.links.new(mul.outputs[2], b.inputs["Base Color"])
    return m


def labels(fig):
    """The labels on the belts, the gauntlets, the sleeve and the collar: the kit's flat places, with type of our own."""
    done = 0
    for name, ground, ink, rows in LABELS:
        if name in fig.patches:
            fig.label(name, _label_material("DRIVER_label_" + name, ground, ink, rows))
            done += 1
    return done


def wet_shoulder(fig):
    """Rain only: the right shoulder and upper arm are dark and damp from getting in (he came to the car through the
    rain): the cloth darker, a little shiny, with an uneven edge. Dry: nothing."""
    mat = fig.materials.get("cloth")
    if not base.wet() or mat is None or _principled(mat) is None:
        return 0
    nt = mat.node_tree
    rest = nt.nodes.new("ShaderNodeAttribute")
    rest.attribute_name = "rest"
    J = np.asarray(fig.body.J["shoulder.R"], float)
    dist = nt.nodes.new("ShaderNodeVectorMath")
    dist.operation = 'DISTANCE'
    nt.links.new(rest.outputs["Vector"], dist.inputs[0])
    dist.inputs[1].default_value = (float(J[0] + 0.02), float(J[1]), float(J[2] + 0.03))
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nt.links.new(rest.outputs["Vector"], nz.inputs["Vector"])
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 28.0, 5.0
    d = _math(nt, 'ADD', dist.outputs["Value"], _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', nz.outputs["Fac"], 0.5), 0.10))
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = WET_SHOULDER_REACH
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(d, mr.inputs["Value"])
    _blend_in(mat, mr.outputs["Result"], colour=(0.42, 0.43, 0.46), rough=0.66, multiply=True)
    return 1


def _fine():

    try:
        import region_driver_fine as fine
    except Exception as e:
        print("DRIVER fine pass not there: %s" % e)
        return ()
    me = sys.modules[__name__]
    return ((lambda fig: fine.gloves(fig, me), "fine_gloves"), (lambda fig: fine.suit(fig, me), "fine_suit"),
            (lambda fig: fine.shell_marks(fig, me), "fine_shell_marks"), (lambda fig: fine.visor(fig, me), "fine_visor"),
            (lambda fig: fine.paint(fig, me), "fine_paint"), (lambda fig: fine.hem_frays(fig, bpy.data.collections[ID], me), "fine_hem_frays"),
            (lambda fig: fine.glove_make(fig, me), "fine_glove_make"), (lambda fig: fine.shell_history(fig, me), "fine_shell_history"),
            (lambda fig: fine.suit_use(fig, me), "fine_suit_use"), (lambda fig: fine.webbing_use(fig, me), "fine_webbing_use"))


def dress_figure(fig, coll):
    for f, args in ((wear_gloves, (fig,)), (smudge_shell, (fig,)), (labels, (fig,)), (fray_gloves, (fig, coll)), (fuzz_belts, (fig, coll)), (wet_shoulder, (fig,))):
        try:
            r = f(*args)
            if isinstance(r, list):
                _blur_like(fig, r)
            print("DRIVER %s: %s" % (f.__name__, len(r) if isinstance(r, list) else r))
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("DRIVER %s not made: %s" % (f.__name__, e))
    for f, what in _fine():
        try:
            print("DRIVER %s: %s" % (what, f(fig)))
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("DRIVER %s not made: %s" % (what, e))
    try:
        import region_driver_fine as fine
        print("DRIVER fine_sleeve_word: %s" % fine.sleeve_word(fig, coll, sys.modules[__name__]))
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("DRIVER fine_sleeve_word not made: %s" % e)


def cushion(fig, A):
    """The foam supports the thighs. Fit the cloth in the space between the
    lateral bolsters. Apply the same tailoring in all the corrective keys.
    This takes place in the relaxed pose *before* the motion, as for a seat
    fitted to this particular driver.
    """
    from region_driver_pose import smooth
    def resign(P):
        a,b,z = P.T

        x = b + A[0,3] - W.SEAT_H[0] - .25
        up = z + A[2,3] - W.SEAT_H[2] + .36
        mid = smooth((.22-x)/.115)
        under = mid*smooth((.492-up)/.104)
        # pan with a cutout for the anti-sub strap
        pad = .3056 + .0055*np.exp(-((x+.10)/.053)**4-(a/.054)**4)
        d = pad-up
        squeeze = .5*(d+np.hypot(d,.004))
        z += mid*squeeze
        # Fit the soles in car coordinates. Allow for the raised
        # paint on top of the floor pan, and roll up onto the toe board.
        forward = b + A[0,3]
        sole = W.FLOOR_Z + .00084 + 1.60*np.maximum(0.,forward-.80)
        margin = sole - (z + A[2,3])
        z += smooth((forward-.41)/.09)*.5*(margin+np.hypot(margin,.0006))
        u = abs(a)
        def limit(dist, edge, taper):
            return dist-.5*((dist-edge)+np.hypot(dist-edge,taper))
        fit = limit(u,.151,.029)
        a[:] = np.sign(a)*(u+under*(fit-u))
        # Taper into the cloth on the sides of the bucket. Keep the front
        # of each sleeve full where it clears the shoulder wings.
        shoulder = smooth((.218-x)/.300)*smooth((up-.415)/.135)*smooth((.94-up)/.10)
        width = np.interp(up,[.40,.55,.69,.79,.86,.91],[.187,.184,.178,.179,.183,.180])
        edge = np.interp(up,[.40,.58,.70,.80,.86,.91],[-.12,-.257,-.26,-.241,-.273,-.35])
        fit = limit(abs(a),width,.030)
        a[:] += np.sign(a)*shoulder*smooth((edge+.127-x)/.085)*(np.maximum(fit-abs(a),-.048))
        return P
    me=fig.parts['suit'].data
    # The patch of red is at the shoulder in the source. The cuff
    # of the undersleeve uses the charcoal stretch fabric.
    panel = me.attributes['panel'].data
    amount=np.empty(len(panel),dtype=np.float32)
    panel.foreach_get('value',amount)
    suit=fig.parts['suit']
    fore={g.index for g in suit.vertex_groups if g.name.startswith(('forearm.','wrist.'))}
    mask=np.array([sum(g.weight for g in v.groups if g.group in fore) for v in me.vertices])
    # Cut the shoulder cap on the relaxed garment. The signed distance
    # interpolates on the mesh, then the cloth shader resolves the edge.
    co = np.empty(3*len(me.vertices), dtype=np.float32)
    me.vertices.foreach_get("co", co)
    x, y, z = co.reshape(-1,3).T
    sx, sy, sz = fig.body.J["shoulder.R"]
    dx, dy, dz = abs(x) - sx, y - sy, z - sz
    cap = np.minimum.reduce((dx + .044, .064 - dx + .27*dz + .23*dy,
                             .050 - dy - .20*dx, dz + .017 - .29*abs(dy+.020)))
    top = (dx > -.078) & (dz > -.064) & (abs(dy) < .155)
    amount[top] = np.clip(.5 + cap[top]/.045, 0., 1.)
    panel.foreach_set('value',(amount*(1.-smooth(mask*3.))).astype(np.float32))
    cloth = fig.materials["cloth"]
    nt = cloth.node_tree
    pan = next(n for n in nt.nodes if n.type == 'ATTRIBUTE' and n.attribute_name == "panel")
    consumers = [link.to_socket for link in pan.outputs["Fac"].links]
    sharp = _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', pan.outputs["Fac"], .484), 31.25, clamp=True)
    for socket in consumers:
        nt.links.new(sharp, socket)
    _blend_socket(cloth, "Sheen Weight", sharp, .062)
    _blend_socket(cloth, "Specular IOR Level", sharp, .21)
    for v in [me.vertices]+[key.data for key in me.shape_keys.key_blocks]:
        arr=np.empty(len(v)*3,dtype=np.float32)
        v.foreach_get('co',arr)
        resign(arr.reshape(-1,3))
        v.foreach_set('co',arr)
    me.update()


def gauntlets(fig):
    """Overprinted knit on the back of the hand. The point attributes
    follow the skin and the loose wrist gathers through all finger poses.
    """
    from region_driver_pose import smooth
    for sd in ('L','R'):
        gl = fig.parts["glove."+sd]
        me = gl.data
        p = np.empty(len(me.vertices)*3, dtype=np.float32)
        me.attributes["rest"].data.foreach_get("vector",p)
        x,y,z = p.reshape(-1,3).T*1000.
        # Split arrow on the back. Plastisol flaking on the highest ribs.
        up = smooth((z-7.)/5.)
        yy = y + .14*(x-42.)
        h = x+.58*abs(yy)
        inset = smooth((27.-abs(yy))*.55)
        cut = smooth((yy+13.+.04*x)/1.6)
        white = (smooth((h-56.)/2.)*smooth((68.-h)/1.5)*inset*cut
               + PRINT_SECOND*smooth((h-32.)/2.)*smooth((45.-h)/2.)*inset
                  *smooth((30.-abs(yy))*.34)*smooth((abs(yy)-3.)/1.4))
        sun = PRINT_OCHRE*smooth((h-56.)/2.)*smooth((68.-h)/1.5)*inset*(1.-cut)
        for name,mask in [('ivory',white),('ochre',sun)]:
            me.attributes.new(name,"FLOAT","POINT").data.foreach_set("value",(up*mask).astype(np.float32))
        # Bias-cut wrinkles crossing the pad just behind the knuckles and
        # deeper wrinkles where the cuff is drawn in. Keep palm unchanged.
        co,norm = _rest_points(gl)
        hand = fig.body.hand(sd)
        rest = fig.body.bind()['arms'][sd]
        Hr = rest.frames['hand'][0] @ hand.mirror
        e = pilot.unit(pilot.at(pilot.inv(Hr),rest.E[0]))
        axis = p.reshape(-1,3)@e * 1000.
        d = axis+.38*y-.08*z + 4.6*np.sin(.081*y+.045*z-.011*x)
        offset = smooth((axis-2.)/14.)*smooth((93.-axis)/24.)*(
            2.3*np.exp(-((d-32.)/6.)**2) -1.65*np.exp(-((d-41.)/4.)**2)
            +1.1*np.sin(.21*d+.051*z+.065*y)+.65*np.sin(.41*d-.03*z))
        offset += up*smooth((x-3.)/20.)*smooth((85.-x)/21.)*(
            .68*np.sin(.27*y-.14*x)+.67*np.sin(.10*x+.17*y)+.65)
        # Thin, scuffed gauntlets with stitched panels. The back pads
        # have lost some loft, most on the first finger.
        attr=np.empty(len(me.vertices),dtype=np.float32)
        me.attributes['pad'].data.foreach_get('value',attr)
        offset -= attr*.51*smooth((x-63.)/23.)
        me.attributes['qm'].data.foreach_get('value',attr)
        attr *= .53
        me.attributes['qm'].data.foreach_set('value',attr)
        delta = norm*(offset*.001)[:,None]
        for v in [me.vertices]+[key.data for key in me.shape_keys.key_blocks]:
            v.foreach_get("co",p)
            p.reshape(-1,3)[:] += delta
            v.foreach_set("co",p)
        me.update()


def seam_relief(ob, bead, depth=.0023, width=.0058):
    # Compression of the pad where the two edges of the suede cover
    # and their crossing threads stand proud of the ideal tube.
    group = ob.vertex_groups.new(name="piping")
    group.add(list(range(len(ob.data.vertices))), 0., 'REPLACE')
    pm = ob.modifiers.new("Welt contact", "VERTEX_WEIGHT_PROXIMITY")
    pm.vertex_group, pm.target = group.name, bead
    pm.proximity_mode, pm.proximity_geometry = "GEOMETRY", {"FACE"}
    pm.min_dist, pm.max_dist, pm.falloff_type = width, 0., "SMOOTH"
    dm = ob.modifiers.new("Welt give", "DISPLACE")
    dm.direction, dm.vertex_group, dm.strength, dm.mid_level = "NORMAL", group.name, -depth, 0.
    # Small accumulations of worn nap on the shoulders of the tube.
    pills = bpy.data.objects.get("WHEEL_rim_pills")
    if pills is not None:
        pm = ob.modifiers.new("Nap contact", "VERTEX_WEIGHT_PROXIMITY")
        pm.vertex_group, pm.target = group.name, pills
        pm.proximity_mode, pm.proximity_geometry = "GEOMETRY", {"FACE"}
        pm.min_dist, pm.max_dist, pm.falloff_type = .0034, 0., "SMOOTH"
        dm = ob.modifiers.new("Nap give", "DISPLACE")
        dm.direction, dm.vertex_group, dm.strength, dm.mid_level = "NORMAL", group.name, -.00085, 0.

    rim = bpy.data.objects.get("WHEEL_rim")
    if rim is not None:
        sw = ob.modifiers.new("Suede contact", "SHRINKWRAP")
        sw.target, sw.wrap_method, sw.wrap_mode = rim, "NEAREST_SURFACEPOINT", "OUTSIDE"
    if "round" in ob.modifiers:
        ob.modifiers.move(ob.modifiers.find("round"),len(ob.modifiers)-1)


def blade_pressure(ob, blade):
    """Resolve the last few world-space ulps at the flat pulling face."""
    from region_wheel import PADDLE
    hx, y0, y1, _ = blade["paddle_hinge"]
    x, y = PADDLE["pad_ear"]
    face = -.5 * PADDLE["thick"]
    pad = (math.copysign(x, hx) - hx, y - .5 * (y0 + y1), face)
    ng = bpy.data.node_groups.new("Driver contact " + blade.name, "GeometryNodeTree")
    for direct in ("INPUT", "OUTPUT"):
        ng.interface.new_socket(name="Geometry", in_out=direct, socket_type="NodeSocketGeometry")
    def node(kind, **kwargs):
        n = ng.nodes.new(kind)
        for k,v in kwargs.items():
            setattr(n,k,v)
        return n
    def put(s, v):
        if hasattr(v, "is_linked"):
            ng.links.new(v, s)
        else:
            s.default_value = v
    def rotate(v, obj, invert=False):
        r = obj.outputs["Rotation"]
        if invert:
            inv = node("FunctionNodeInvertRotation")
            put(inv.inputs[0], r)
            r = inv.outputs[0]
        n = node("FunctionNodeRotateVector")
        put(n.inputs["Vector"], v)
        put(n.inputs["Rotation"], r)
        return n.outputs[0]
    def vec(op, a, b):
        n = node("ShaderNodeVectorMath", operation=op)
        put(n.inputs[0], a)
        put(n.inputs["Scale" if op=="SCALE" else 1], b)
        return n.outputs["Value" if op in ("DOT_PRODUCT", "DISTANCE") else "Vector"]
    def times(a, b):
        n = node("ShaderNodeMath", operation="MULTIPLY")
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]
    def fade(dist, lo, hi):
        n = node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        for i, value in enumerate((dist, lo, hi, 1., 0.)):
            put(n.inputs[i], value)
        return n.outputs[0]

    me = node("GeometryNodeObjectInfo", transform_space="ORIGINAL")
    put(me.inputs["Object"], node("GeometryNodeSelfObject").outputs[0])
    plate = node("GeometryNodeObjectInfo", transform_space="ORIGINAL")
    plate.inputs["Object"].default_value = blade
    offset = vec("SUBTRACT", me.outputs["Location"], plate.outputs["Location"])
    p = node("GeometryNodeInputPosition").outputs[0]
    v = rotate(vec("MULTIPLY", p, me.outputs["Scale"]), me)
    q = vec("DIVIDE", rotate(vec("ADD", offset, v), plate, True), plate.outputs["Scale"])
    # Allow 16 ulps of a metre for the local rotation and its inverse.
    # At the stage's scale, two ulps of a kilometre belong in the
    # pressure patch. Feather the lining away from that patch.
    tol = 16. * 2.**-23
    dz = vec("DOT_PRODUCT", vec("SUBTRACT", (0., 0., face-tol), q), (0., 0., 1.))
    dist = node("ShaderNodeMath", operation="ABSOLUTE")
    put(dist.inputs[0], dz)
    skin = fade(dist.outputs[0], 2.**-12, 2.**-11)
    pad_weight = fade(vec("DISTANCE", q, pad), .010, .014)
    travel = times(dz, times(skin, pad_weight))
    normal = rotate(vec("MULTIPLY", (0., 0., 1.), plate.outputs["Scale"]), plate)
    axis = vec("DIVIDE", rotate(normal, me, True), me.outputs["Scale"])
    move = node("GeometryNodeSetPosition")
    put(move.inputs["Geometry"], node("NodeGroupInput").outputs["Geometry"])
    put(move.inputs["Offset"], vec("SCALE", axis, travel))
    put(node("NodeGroupOutput").inputs["Geometry"], move.outputs["Geometry"])
    levels = {}
    def rank(n):
        if n not in levels:
            levels[n] = max((rank(e.from_node)+1 for inp in n.inputs for e in inp.links),default=0)
        return levels[n]
    used = {}
    for n in ng.nodes:
        i = rank(n)
        n.location = (230*i, -415*used.get(i,0))
        used[i] = used.get(i,0)+1
    ob.modifiers.new("Fingertip pressure", "NODES").node_group = ng


def build():
    import time
    t_ = [time.time()]

    def tick(what):
        t_.append(time.time())
        print("DRIVER time: %s %.1f s" % (what, t_[-1] - t_[-2]))
    coll = _collection()
    car = bpy.data.objects["RIG_car"]
    fig = build_figure(coll)
    tick("figure")
    A = pilot.fit(fig.body)
    cushion(fig,A)
    gauntlets(fig)
    motion = pilot.solve(fig.body)
    fig.bake(motion, fps=W.FPS, frames_before=0)
    tick("plan and bake")
    fig.root.parent = car
    fig.root.matrix_local = Matrix(A.tolist())
    suede = bpy.data.objects.get('WHEEL_rim')
    if suede is not None:
        for side in ('L','R'):
            fig.press(side, suede, bulge=.00065, reach=.004)
    for side in ('L','R'):
        blade = bpy.data.objects.get('WHEEL_paddle_'+side)
        if blade is not None:
            # The glove rests lightly on the blade. Allow lining
            # compression under load at the fingertip just as at the rim.
            fig.press(side, blade, bulge=.00004, reach=.0023).offset=.000008
    bead = bpy.data.objects.get('WHEEL_seam_bead')
    if bead is not None:
        for side in ('R','L'):
            seam_relief(fig.parts['glove.'+side], bead)
    for side in ('R','L'):
        blade = bpy.data.objects.get('WHEEL_paddle_'+side)
        if blade is not None and 'paddle_hinge' in blade:
            blade_pressure(fig.parts['glove.'+side], blade)
    dress_helmet(fig, coll)
    tick("helmet dress")
    dress_figure(fig, coll)
    tick("figure dress")
    return fig
