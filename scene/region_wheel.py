"""Create the steering assembly, control surfaces and instrument display."""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"), HERE, os.path.dirname(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import base
import world as W

ID = "WHEEL"
SEED = 41
LEVERS = False                         # DECISIONS D1: no gear lever and no handbrake lever in this cabin (see _build)
# ---- the wheel ---------------------------------------------------------------------------------------------------
RIM_SEG, TUBE_SEG = 192, 32            # the rim's mesh: round at 4K (the tube is 70 px across)
DISH = 0.015
#                                        Measured with the film's driver over 25 frames: nearest glove 82 mm from the hub)
PLATE_T = 0.004                        # spoke plate thickness
SPOKE_DEG = (0.0, 180.0, 270.0)


HUB_R, HUB_HOLE_R = 0.056, 0.021
BOLT_N, BOLT_CIRCLE_R = 6, 0.035       # six screws on a 70 mm circle
STITCH_PITCH = 0.0052
SEAM_PHI = math.radians(152.0)         # where the cover is sewn: inside of the rim, turned to the driver
FRAY_AT_DEG = (59.0, 122.0, 212.0)     # three places where the stitching has let go (tree stands: the first one lay at 38 deg, under the
#                                        right glove, which holds 5 to 45 deg: never seen, and its threads stood up into the palm; the second at 131 deg, where
#                                        its longest threads ended at the left glove's index finger)
TAPE_W = 0.023                         # the yellow band at 12 o'clock
TAPE_END_PHI_DEG = 62.0                # where round the tube the tape's last end lifts (90 = facing the driver)
PILLS = 260                            # balls of rubbed-off nap beside the places the hands sit
MAKER = "TARN 350"                     # an invented maker's word on the hub plate
POD_TWIST_DEG = (2.4, -1.3)             # each button pod sits a little crooked on its spoke
QR_FLANGE_R = 0.058
LEGENDS = ("WIPE", "WASH", "PIT", "MAP", "TALK", "LAMP", "FAN", "RST")      # invented; one per button
LEGEND_WORN = (1,)                     # rubbed off (details: with one cap an arm, the blue cap's; the maker's word is the second worn legend)
KEEP_CAPS = (1, 4)
POD_SIZE = (0.032, 0.036)              # the switch plate that carries the one cap (radial, tangential)
POD_RHO = 0.106
BUTTON_RGB = ((.03, .03, .03), (.04, .10, .33), (.03, .03, .03), (.03, .03, .03), (.40, .035, .03), (.03, .03, .03),
              (.03, .03, .03), (.03, .03, .03))
# ---- lever and handbrake ---------------------------------------------------------------------------------------
LEVER_BALL_R = 0.024                   # "a 24 mm ball": its radius (the figure kit's knob)
LEVER_SHAFT_R = 0.010
LEVER_SCRATCHES = 8
PLATE_Z = W.TUNNEL_TOP_Z + 0.002       # the base plate stands 2 mm clear of SHELL's tunnel top
HB_TUBE_R = 0.014

_COLL = None
_R2 = {}


# ====================================================================================================================
# small mesh tools (numpy; every object keeps an identity transform under its parent)
# ====================================================================================================================
def _obj(name, V, F, mat, parent, smooth=True, sharp=38.0, uv=None):
    me = bpy.data.meshes.new(ID + "_" + name)
    V = np.asarray(V, float).reshape(-1, 3)
    me.from_pydata(V.tolist(), [], [tuple(int(i) for i in f) for f in F])
    me.update()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        if sharp is not None and hasattr(me, "set_sharp_from_angle"):
            me.set_sharp_from_angle(angle=math.radians(sharp))
    if uv is not None:
        uv = np.asarray(uv, float)
        layer = me.uv_layers.new(name="UVMap")
        idx = np.zeros(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", idx)
        layer.data.foreach_set("uv", uv[idx].reshape(-1))
    o = bpy.data.objects.new(ID + "_" + name, me)
    _COLL.objects.link(o)
    if mat is not None:
        me.materials.append(mat)
    o.parent = parent
    return o


def _empty(name, parent, loc):
    o = bpy.data.objects.new(ID + "_" + name, None)
    o.empty_display_size = 0.01
    _COLL.objects.link(o)
    o.parent = parent
    o.location = loc
    return o


def _basis(z, x=None):
    z = np.asarray(z, float)
    z = z / np.linalg.norm(z)
    if x is None:
        x = np.array((1.0, 0, 0)) if abs(z[0]) < 0.9 else np.array((0, 1.0, 0))
    x = np.asarray(x, float)
    x = x - z * x.dot(z)
    x = x / np.linalg.norm(x)
    return np.stack([x, np.cross(z, x), z], 1)            # columns x, y, z


def _xf(V, origin=(0, 0, 0), z=(0, 0, 1), x=None):
    """canonical coordinates (axis Z) to a frame at origin with its Z along z"""
    return np.asarray(V, float) @ _basis(z, x).T + np.asarray(origin, float)


def _hex_r(a, th):
    return a / np.cos(((th + math.pi / 6) % (math.pi / 3)) - math.pi / 6)


def _lathe(profile, n=32, hexes=(), shape=None):
    """rings (r, z) about Z; ring k in `hexes` is a hexagon of apothem r; shape(k, theta) -> factor on r"""
    th = np.arange(n) * 2 * math.pi / n
    V = []
    for k, (r, z) in enumerate(profile):
        rr = _hex_r(r, th) if k in hexes else np.full(n, max(r, 1e-4))
        if shape is not None:
            rr = rr * shape(k, th)
        V.append(np.stack([rr * np.cos(th), rr * np.sin(th), np.full(n, z)], 1))
    F = [(k * n + j, k * n + (j + 1) % n, (k + 1) * n + (j + 1) % n, (k + 1) * n + j) for k in range(len(profile) - 1) for j in range(n)]
    return np.concatenate(V), F


def _tube(P, r, n=12, cap=True, twist=0.0):
    """a tube along the points P (parallel transport); r a number or one per point"""
    P = np.asarray(P, float)
    m = len(P)
    r = np.full(m, r, float) if np.isscalar(r) else np.asarray(r, float)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    B = _basis(T[0])
    x = B[:, 0]
    th = np.arange(n) * 2 * math.pi / n
    V = []
    for i in range(m):
        x = x - T[i] * x.dot(T[i])
        x /= np.linalg.norm(x)
        y = np.cross(T[i], x)
        a = th + twist * i
        V.append(P[i] + r[i] * (np.cos(a)[:, None] * x + np.sin(a)[:, None] * y))
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n)]
    V = np.concatenate(V)
    if cap:
        F.append(tuple(range(n - 1, -1, -1)))
        F.append(tuple(range((m - 1) * n, m * n)))
    return V, F


def _boxvf(size, at=(0, 0, 0)):
    x, y, z = (s / 2 for s in size)
    V = np.array([(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]) + np.asarray(at, float)
    F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return V, F


def _rrect(w, h, rad, seg=5):
    pts = []
    for cx, cy, a0 in ((w / 2 - rad, h / 2 - rad, 0), (-w / 2 + rad, h / 2 - rad, 90), (-w / 2 + rad, -h / 2 + rad, 180), (w / 2 - rad, -h / 2 + rad, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90.0 * k / seg)
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return np.array(pts)


def _extrude(outline, z0, z1):
    n = len(outline)
    V = np.concatenate([np.column_stack([outline, np.full(n, z0)]), np.column_stack([outline, np.full(n, z1)])])
    F = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)]
    return V, F


def _join(parts):
    """[(V, F), ...] -> one (V, F)"""
    Vs, Fs, k = [], [], 0
    for V, F in parts:
        V = np.asarray(V, float).reshape(-1, 3)
        Vs.append(V)
        Fs += [tuple(i + k for i in f) for f in F]
        k += len(V)
    return np.concatenate(Vs), Fs


def _bevel(o, width=0.0005, seg=2, angle=35.0):
    m = o.modifiers.new("bevel", 'BEVEL')
    m.width, m.segments, m.limit_method, m.angle_limit = width, seg, 'ANGLE', math.radians(angle)
    m.harden_normals = False
    return o


# ====================================================================================================================
# materials: the wear kit's where it loads, a plain twin where it does not
# ====================================================================================================================
def _plain(name, rgb, rough=0.5, metal=0.0, emit=0.0, spec=0.5, coat=0.0, sheen=0.0):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*rgb, 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        b.inputs["Specular IOR Level"].default_value = spec
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Sheen Weight"].default_value = sheen
        if emit:
            b.inputs["Emission Color"].default_value = (*rgb, 1.0)
            b.inputs["Emission Strength"].default_value = emit
        m.diffuse_color = (*rgb, 1.0)
    return m


def _wear():
    try:
        from fitout import wear
        return wear
    except Exception as e:                                           # noqa
        print("WHEEL note: wear kit not loaded (%s): plain materials" % e)
        return None


def _wm(name, kind, fallback, **kw):
    """a material of the wear kit under OUR name; the plain twin if the kit refuses"""
    name = ID + "_" + name
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    w = _wear()
    if w is not None:
        try:
            return w.material(kind, name=name, **kw)
        except Exception as e:                                       # noqa
            print("WHEEL note: wear.material(%s) refused (%s): plain" % (kind, e))
    return _plain(name, *fallback[:1], **(fallback[1] if len(fallback) > 1 else {}))


def _noise_mat(name, rgb_a, rgb_b, scale, rough_a, rough_b, metal=0.0, detail=6.0, bump=0.0, coat=0.0, spec=0.5, emit=None):
    """two tones and two roughnesses mixed by an object-space noise: dirt, rubbed paint, worn plastic"""
    name = ID + "_" + name
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    no = nt.nodes.new("ShaderNodeTexNoise")
    no.inputs["Scale"].default_value = scale
    no.inputs["Detail"].default_value = detail
    no.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], no.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.38, 0.66
    nt.links.new(no.outputs["Fac"], ramp.inputs["Fac"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.inputs["A"].default_value, mix.inputs["B"].default_value = (*rgb_a, 1), (*rgb_b, 1)
    nt.links.new(ramp.outputs["Color"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = rough_a, rough_b
    nt.links.new(ramp.outputs["Color"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Specular IOR Level"].default_value = spec
    if bump:
        fine = nt.nodes.new("ShaderNodeTexNoise")
        fine.inputs["Scale"].default_value = scale * 9.0
        fine.inputs["Detail"].default_value = 3.0
        nt.links.new(tc.outputs["Object"], fine.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.0004
        nt.links.new(fine.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    if emit:
        b.inputs["Emission Color"].default_value = (*emit[0], 1.0)
        b.inputs["Emission Strength"].default_value = emit[1]
    m.diffuse_color = (*rgb_a, 1.0)
    return m


def _tape_mat():
    """yellow cloth tape: dirty and darker towards its two edges (UV v across the band), grubby along it"""
    name = ID + "_tape_yellow"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    uv = nt.nodes.new("ShaderNodeUVMap")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs["UV"], sep.inputs["Vector"])
    edge = nt.nodes.new("ShaderNodeMath")                           # |v - .5| * 2: 0 in the middle, 1 at the edges
    edge.operation = 'SUBTRACT'
    edge.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["Y"], edge.inputs[0])
    ab = nt.nodes.new("ShaderNodeMath")
    ab.operation = 'ABSOLUTE'
    nt.links.new(edge.outputs[0], ab.inputs[0])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    no = nt.nodes.new("ShaderNodeTexNoise")
    no.inputs["Scale"].default_value = 260.0
    no.inputs["Detail"].default_value = 7.0
    no.inputs["Roughness"].default_value = 0.7
    nt.links.new(tc.outputs["Object"], no.inputs["Vector"])
    add = nt.nodes.new("ShaderNodeMath")                            # edge dirt + noise
    add.operation = 'MULTIPLY_ADD'
    add.inputs[1].default_value = 1.15
    nt.links.new(ab.outputs[0], add.inputs[0])
    nt.links.new(no.outputs["Fac"], add.inputs[2])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.64, (0.72, 0.50, 0.035, 1)        # the tape
    e[1].position, e[1].color = 1.12, (0.07, 0.055, 0.03, 1)        # hand dirt
    mid = ramp.color_ramp.elements.new(0.90)
    mid.color = (0.42, 0.28, 0.035, 1)
    nt.links.new(add.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    weave = nt.nodes.new("ShaderNodeTexWave")                       # the cloth's ribs across the band
    weave.inputs["Scale"].default_value = 900.0
    weave.inputs["Distortion"].default_value = 1.5
    nt.links.new(tc.outputs["Object"], weave.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.25
    bp.inputs["Distance"].default_value = 0.0002
    nt.links.new(weave.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.62
    b.inputs["Sheen Weight"].default_value = 0.15
    m.diffuse_color = (0.62, 0.43, 0.035, 1)
    return m


def _thread_mat():

    name = ID + "_thread"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    L = nt.links
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    def noise(scale, detail, rough=.6):
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, rough
        L.new(tc.outputs["Object"], n.inputs["Vector"])
        return n.outputs["Fac"]

    def mrange(v, lo, hi, a, c):
        n = nt.nodes.new("ShaderNodeMapRange")
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
        n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = a, c
        L.new(v, n.inputs["Value"])
        return n.outputs["Result"]

    stretch = mrange(noise(11.0, 2.0), 0.50, 0.70, 0.0, 1.0)            # where it stayed dry and paler: a few stretches
    fibre = mrange(noise(1100.0, 3.0), 0.3, 0.7, 0.0, 1.0)
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = 'RGBA'
    mx.inputs["A"].default_value, mx.inputs["B"].default_value = (.030, .029, .028, 1), (.072, .068, .060, 1)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    L.new(stretch, mul.inputs[0])
    L.new(mrange(fibre, 0.0, 1.0, 0.45, 1.0), mul.inputs[1])
    L.new(mul.outputs[0], mx.inputs["Factor"])
    L.new(mx.outputs["Result"], b.inputs["Base Color"])
    L.new(mrange(stretch, 0.0, 1.0, 0.62, 0.93), b.inputs["Roughness"])   # dirt-black thread is waxy; dry thread is matt
    b.inputs["Specular IOR Level"].default_value = 0.3
    b.inputs["Sheen Weight"].default_value = 0.25
    m.diffuse_color = (.05, .05, .048, 1)
    return m


def _lit_ring_mat():
    """the backlight ring round a key: a milky plastic ring lit from behind by one small lamp, so brighter on one
    side, dimmer and yellowed where dirt sits in it; very dim (it must never light the gloves)"""
    name = ID + "_EMIT_key_ring"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (.30, .31, .33, 1)
    b.inputs["Roughness"].default_value = .45
    tc = nt.nodes.new("ShaderNodeTexCoord")
    no = nt.nodes.new("ShaderNodeTexNoise")
    no.inputs["Scale"].default_value = 95.0
    no.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], no.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.36, (0.10, 0.09, 0.06, 1)
    e[1].position, e[1].color = 0.68, (0.62, 0.68, 0.85, 1)
    nt.links.new(no.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 0.04
    m.diffuse_color = (.3, .31, .33, 1)
    return m


def _mats():
    M = {}
    M["suede"] = _wm("suede", "suede", ((.035, .035, .04), dict(rough=.9, sheen=.5, spec=.1)), color=(.046, .046, .051), nap=1.3, lint=.16, seed=SEED)
    M["thread"] = _thread_mat()
    M["pill"] = _noise_mat("suede_pill", (.085, .085, .088), (.045, .045, .05), 1200.0, .9, 1.0)
    M["thread_loose"] = _noise_mat("thread_loose", (.22, .21, .19), (.10, .10, .095), 700.0, .8, .95)
    M["tape"] = _tape_mat()
    M["tape_old"] = _noise_mat("tape_old", (.27, .215, .085), (.085, .075, .05), 420.0, .75, .92, bump=.3)
    M["spoke"] = _wm("spoke_anodised", "anodised", ((.03, .03, .032), dict(rough=.45, metal=1.0)), color='black', finish='blasted', seed=SEED + 1)
    M["carbon"] = _wm("carbon", "carbon", ((.03, .03, .032), dict(rough=.35, coat=.3)), finish='dry', tow_mm=1.5, seed=SEED + 2)
    M["qr_yellow"] = _wm("qr_yellow", "anodised", ((.62, .43, .03), dict(rough=.35, metal=1.0)), color=(.72, .47, .035), finish='machined', seed=SEED + 3)
    M["qr_black"] = _wm("qr_black", "anodised", ((.03, .03, .032), dict(rough=.4, metal=1.0)), color='black', finish='machined', seed=SEED + 4)
    M["bolt"] = _wm("bolt_black", "steel", ((.05, .05, .052), dict(rough=.4, metal=1.0)), finish='black', seed=SEED + 5)
    M["zinc"] = _wm("bolt_zinc", "steel", ((.5, .5, .5), dict(rough=.35, metal=1.0)), finish='zinc', seed=SEED + 6)
    M["steel"] = _wm("steel", "steel", ((.36, .36, .37), dict(rough=.35, metal=1.0)), finish='brushed', seed=SEED + 7)
    M["alu"] = _wm("alu", "anodised", ((.45, .45, .46), dict(rough=.4, metal=1.0)), color=(.56, .57, .58), finish='brushed', seed=SEED + 8)
    M["alu_tube"] = _wm("alu_tube", "anodised", ((.45, .45, .46), dict(rough=.4, metal=1.0)), color=(.50, .51, .53), finish='plain', seed=SEED + 9)
    M["shaft"] = _wm("lever_shaft", "anodised", ((.03, .03, .032), dict(rough=.4, metal=1.0)), color='black', finish='plain', seed=SEED + 10)
    M["column"] = _wm("column_paint", "powdercoat", ((.03, .03, .032), dict(rough=.5)), color=(.03, .03, .033), gloss=.35, seed=SEED + 11)
    M["plate"] = _wm("plate_paint", "powdercoat", ((.03, .03, .032), dict(rough=.5)), color=(.028, .028, .031), gloss=.3, on='aluminium', seed=SEED + 16)
    M["abs"] = _wm("abs", "abs", ((.035, .035, .038), dict(rough=.55)), seed=SEED + 12)
    M["shroud"] = _wm("shroud_rubber", "rubber", ((.05, .05, .052), dict(rough=.8)), color=(.045, .045, .047), state='old', seed=SEED + 13)
    M["gaiter"] = _wm("gaiter_rubber", "rubber", ((.03, .03, .03), dict(rough=.8)), state='cracked', seed=SEED + 14)
    M["grip"] = _wm("grip_foam", "foam", ((.03, .03, .033), dict(rough=.95)), seed=SEED + 15)
    M["cord"] = _noise_mat("cord_pvc", (.022, .022, .024), (.05, .05, .05), 400.0, .32, .6, spec=.5)
    # the ball: a black phenolic knob, gloss left on its flanks, rubbed matt and grey where the palm lands
    M["ball"] = _noise_mat("ball_phenolic", (.018, .018, .02), (.10, .098, .094), 55.0, .16, .66, bump=.15, coat=.0)
    M["grime"] = _noise_mat("grime", (.012, .011, .010), (.07, .06, .045), 500.0, .45, .95, bump=.6)
    M["paintpen"] = _noise_mat("paintpen", (.70, .62, .12), (.42, .36, .08), 1500.0, .45, .7)
    M["paintpen_w"] = _noise_mat("paintpen_white", (.66, .66, .62), (.36, .36, .34), 1500.0, .45, .7)
    M["scratch"] = _plain(ID + "_scratch_bare", (.62, .62, .63), rough=.3, metal=1.0)
    M["scratch_dull"] = _plain(ID + "_scratch_dull", (.30, .30, .31), rough=.42, metal=1.0)
    M["braid"] = _noise_mat("braid", (.30, .30, .31), (.10, .10, .11), 2400.0, .34, .55, metal=1.0, bump=.5)
    M["string"] = _noise_mat("string", (.30, .27, .21), (.14, .12, .09), 1500.0, .85, .95)
    M["manila"] = _noise_mat("manila_card", (.40, .31, .18), (.22, .17, .10), 160.0, .7, .9, bump=.3)
    M["label"] = _noise_mat("label_white", (.60, .60, .57), (.36, .35, .32), 600.0, .5, .8)
    # details: what the judges missed beside the photographs
    M["bolt_face"] = _noise_mat("bolt_face", (.42, .42, .41), (.22, .21, .20), 2600.0, .22, .46, metal=1.0)        # bright steel heads on the black hub
    M["bolt_zinc_y"] = _noise_mat("bolt_zinc_yellow", (.42, .35, .16), (.26, .21, .11), 2600.0, .26, .5, metal=1.0)  # the one screw that was replaced: yellow passivated
    M["edge_bare"] = _noise_mat("spoke_edge_bare", (.40, .40, .41), (.17, .17, .18), 1800.0, .30, .55, metal=1.0)   # anodising rubbed through on an edge
    M["hairline"] = _noise_mat("hub_hairline", (.13, .13, .135), (.06, .06, .06), 2200.0, .34, .5, metal=1.0)
    M["shroud2"] = _noise_mat("shroud_rubber_dark", (.030, .030, .032), (.014, .014, .014), 240.0, .52, .86, bump=.35, spec=.35)
    M["clamp"] = _noise_mat("hose_clamp", (.46, .46, .45), (.22, .21, .20), 1500.0, .26, .5, metal=1.0, bump=.2)
    M["paddle_worn"] = _noise_mat("paddle_worn", (.150, .145, .135), (.058, .057, .055), 1400.0, .5, .8)                 # carbon rubbed pale and matt by a glove
    M["paddle_scratch"] = _noise_mat("paddle_scratch", (.20, .20, .205), (.075, .075, .075), 3000.0, .28, .5)
    M["fleck"] = _noise_mat("hub_fleck", (.30, .28, .24), (.16, .15, .13), 3000.0, .75, .95)                         # dried road dirt
    M["tape_thread"] = _noise_mat("tape_thread", (.52, .40, .08), (.20, .15, .05), 900.0, .8, .95)

    M["bolt_face_b"] = _noise_mat("bolt_face_bright", (.66, .66, .65), (.40, .40, .39), 2600.0, .10, .26, metal=1.0)     # a newer, polished head
    M["bolt_face_c"] = _noise_mat("bolt_face_dull", (.30, .29, .27), (.15, .14, .13), 2600.0, .36, .62, metal=1.0)      # one gone dull and brown
    M["socket"] = _plain(ID + "_bolt_socket", (.010, .009, .008), rough=.85, spec=.2)
    M["pod_scratch"] = _noise_mat("pod_scratch", (.19, .19, .195), (.085, .085, .085), 2600.0, .34, .5, metal=1.0)       # (bare-metal bright they read as chalk scribbles)
    M["marker"] = _noise_mat("marker_silver", (.36, .36, .345), (.11, .11, .105), 1100.0, .38, .7)                       # silver marker pen, half rubbed off
    M["dust"] = _noise_mat("recess_dust", (.150, .136, .112), (.062, .056, .048), 1700.0, .88, .97, bump=.5)          # settled road dust: pale, matt, mottled
    M["lint"] = _noise_mat("lint", (.27, .265, .25), (.14, .14, .13), 2500.0, .85, .95)
    mud_wet = base.wet()
    M["mud"] = _noise_mat("mud", (.035, .026, .017) if mud_wet else (.16, .13, .09), (.06, .045, .03) if mud_wet else (.24, .20, .15),
                          700.0, .22 if mud_wet else .9, .55 if mud_wet else .98, bump=.8)
    for k, rgb in enumerate(BUTTON_RGB):
        M["btn%d" % k] = _noise_mat("button_%d" % k, rgb, tuple(c * .45 for c in rgb), 900.0, .32, .6, bump=.1)
    M["led_red"] = _plain(ID + "_EMIT_led_red", (.9, .05, .03), rough=.3, emit=0.14)
    M["led_green"] = _plain(ID + "_EMIT_led_green", (.1, .8, .15), rough=.3, emit=0.17)
    M["ring_lit"] = _lit_ring_mat()
    return M


# ====================================================================================================================
# the steering wheel (children of RIG_steer; coordinates of the column frame)
# ====================================================================================================================
def _torus_pt(theta, phi, r=W.WHEEL_TUBE, R=W.WHEEL_R):
    """a point of the rim: theta round the wheel (0 = 3 o'clock), phi round the tube (0 = outside, 90 deg = to the driver)"""
    c, s = np.cos(theta), np.sin(theta)
    rho = R + r * np.cos(phi)
    return np.stack([rho * c, rho * s, r * np.sin(phi) * np.ones_like(c)], -1)


def wheel_rim(M, steer):
    """the rim: a true torus, radius W.WHEEL_R, tube W.WHEEL_TUBE, nothing on it that changes its section"""
    th = np.arange(RIM_SEG) * 2 * math.pi / RIM_SEG
    ph = np.arange(TUBE_SEG) * 2 * math.pi / TUBE_SEG
    TH, PH = np.meshgrid(th, ph, indexing='ij')
    V = _torus_pt(TH.ravel(), PH.ravel())
    n, k = RIM_SEG, TUBE_SEG
    F = [(i * k + j, ((i + 1) % n) * k + j, ((i + 1) % n) * k + (j + 1) % k, i * k + (j + 1) % k) for i in range(n) for j in range(k)]
    o = _obj("rim", V, F, M["suede"], steer, sharp=None)
    o["wheel_radius"], o["wheel_tube"] = W.WHEEL_R, W.WHEEL_TUBE
    return o


def wheel_seam(M, steer):
    """the sewn seam on the inside of the rim: a low bead where the two edges of the cover meet, cross stitches
    over it, and three places where the thread has frayed and stands off"""
    rng = random.Random(SEED + 2)
    r = W.WHEEL_TUBE
    under_tape = (TAPE_W / 2 + 0.0015) / W.WHEEL_R                     # the tape lies over the seam: no bead, no stitch shows there
    th = np.linspace(math.pi / 2 + under_tape, 2.5 * math.pi - under_tape, RIM_SEG + 1)
    bead = _torus_pt(th, np.full_like(th, SEAM_PHI), r=r + 0.0003)
    out = [_obj("seam_bead", *_tube(bead, 0.0007, 6, cap=False), M["suede"], steer, sharp=None)]
    ring = (W.WHEEL_R + r * math.cos(SEAM_PHI))
    n = int(2 * math.pi * ring / STITCH_PITCH)
    dth = 2 * math.pi / n
    dphi = 0.0030 / r
    gone = set()
    for a in FRAY_AT_DEG:
        i0 = int(math.radians(a) / dth)
        gone.update(range(i0, i0 + rng.randint(2, 4)))
    parts, loose = [], []
    rng2 = random.Random(SEED + 47)
    for i in range(n):
        if i in gone or abs(((i * dth - math.pi / 2 + math.pi) % (2 * math.pi)) - math.pi) < under_tape + dth * .5:
            continue
        t0 = i * dth


        tight = rng2.uniform(0.55, 1.0)
        for sgn in (1, -1):
            if rng2.random() < 1.0 / 30.0:
                continue
            wd = dphi * rng2.uniform(0.74, 1.0)
            a = (t0 - dth * .5, SEAM_PHI - sgn * wd)
            b = (t0 + dth * .5, SEAM_PHI + sgn * wd)
            j = rng.uniform(-.12, .12) * dth
            P = [_torus_pt(np.array(a[0] + j), np.array(a[1]), r=r + 0.00005),
                 _torus_pt(np.array((a[0] + b[0]) / 2 + j + rng2.uniform(-.1, .1) * dth), np.array(SEAM_PHI), r=r + 0.0011 * tight + (0.0003 if sgn > 0 else 0.0)),
                 _torus_pt(np.array(b[0] + j), np.array(b[1]), r=r + 0.00005)]
            parts.append(_tube(np.array(P), 0.00034, 4, cap=False))
    out.append(_obj("stitching", *_join(parts), M["thread"], steer, sharp=None))
    for a in FRAY_AT_DEG:                                              # the frayed ends: three to five loose threads each
        for q in range(rng.randint(3, 5)):
            t0 = math.radians(a) + rng.uniform(-.5, 3.5) * dth
            p0 = _torus_pt(np.array(t0), np.array(SEAM_PHI + rng.uniform(-1, 1) * dphi), r=r + 0.0003)
            nrm = p0 - _torus_pt(np.array(t0), np.array(0.0), r=0.0)
            nrm /= np.linalg.norm(nrm)
            tan = np.array((-math.sin(t0), math.cos(t0), 0.0)) * rng.choice((-1, 1))
            L = rng.uniform(0.006, 0.016)
            curl = rng.uniform(.5, 1.6)
            pts = []
            for u in np.linspace(0, 1, 9):
                pts.append(p0 + nrm * (L * .55 * math.sin(u * curl * 1.6)) + tan * (L * u * math.cos(u * curl)) + np.array((0, 0, 1.0)) * (L * .25 * u * u * rng.uniform(.6, 1.2)))
            loose.append(_tube(np.array(pts), 0.00022, 4, cap=False))
    out.append(_obj("stitching_frayed", *_join(loose), M["thread_loose"], steer, sharp=None))
    return out


def wheel_tape(M, steer):
    """the yellow band at 12 o'clock: cloth tape wound one and a quarter times round the section, following the
    rim's curve; its last end lifts and its edges are dark from the gloves"""
    r, R = W.WHEEL_TUBE, W.WHEEL_R
    half = TAPE_W / 2 / R                                              # half the band, as an angle round the wheel
    nu, nv = 96, 8
    turns = 1.27
    V, UV = [], []
    rng = random.Random(SEED + 3)
    wob = [rng.uniform(-1, 1) for _ in range(nu + 1)]
    for i in range(nu + 1):
        t = i / nu
        phi = math.radians(TAPE_END_PHI_DEG - 360.0 * turns) + 2 * math.pi * turns * t   # its end lies on the driver's side of the top, where it is seen
        lift = max(0.0, (t - 0.92) / 0.08)
        rad = r + 0.00030 + 0.00022 * t * turns + 0.0034 * lift ** 1.6
        skew = 0.0011 * (t - .5) + 0.0002 * wob[i]                     # not wound quite square
        for j in range(nv + 1):
            s = j / nv - .5
            th = math.pi / 2 + (2 * s) * half + skew / R
            curl = lift * (0.0009 * abs(2 * s) ** 2 + 0.0030 * max(0.0, 2 * s) ** 3)   # the lifting end curls at its corners; one corner stands 4 mm off
            V.append(_torus_pt(np.array(th), np.array(phi), r=rad + curl))
            UV.append((t * turns * 2 * math.pi * r / TAPE_W, j / nv))
    F = [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1) for i in range(nu) for j in range(nv)]
    o = _obj("tape_band", np.array(V), F, M["tape"], steer, sharp=None, uv=UV)
    so = o.modifiers.new("thickness", 'SOLIDIFY')
    so.thickness, so.offset = 0.00022, 1.0


    half2, th2 = 0.0052 / 2 / R, math.pi / 2 + half + 0.0010 / R
    V2, n2 = [], 72
    for i in range(n2 + 1):
        t = i / n2
        phi = math.radians(-48.0) + 2 * math.pi * 0.84 * t
        rag = 0.45 * (0.0007 * math.sin(t * 31.0) + 0.0005 * math.sin(t * 77.0 + 1.0) + 0.0006 * wob[i % len(wob)]) / R
        for j in range(3):
            sj = j / 2 - .5
            V2.append(_torus_pt(np.array(th2 + 2 * sj * half2 + (rag if j == 2 else 0.0)), np.array(phi), r=r + 0.00012))
    F2 = [(i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + j + 1, i * 3 + j + 1) for i in range(n2) for j in range(2)]
    o2 = _obj("tape_band_old", np.array(V2), F2, M["tape_old"], steer, sharp=None)
    so = o2.modifiers.new("thickness", 'SOLIDIFY')
    so.thickness, so.offset = 0.00016, 1.0
    # two loose threads of the cloth at the lifted corner
    phi_e = math.radians(TAPE_END_PHI_DEG)
    th_c = math.pi / 2 + half
    p0 = _torus_pt(np.array(th_c), np.array(phi_e), r=r + 0.0042)
    nrm = p0 - _torus_pt(np.array(th_c), np.array(0.0), r=0.0)
    nrm /= np.linalg.norm(nrm)
    tan = np.array((-math.sin(th_c), math.cos(th_c), 0.0))
    thr = []
    for q, (L, cu) in enumerate(((0.011, 1.3), (0.007, -0.8))):
        pts = [p0 - tan * 0.001 * q + nrm * (L * .35 * math.sin(u * 2.2)) + tan * (L * u * math.cos(u * cu)) + np.array((0, 0, 1.0)) * (L * .5 * u * u * (1 if q else -0.6)) for u in np.linspace(0, 1, 9)]
        thr.append(_tube(np.array(pts), 0.00024, 4, cap=False))
    o3 = _obj("tape_threads", *_join(thr), M["tape_thread"], steer, sharp=None)
    return [o, o2, o3]


def wheel_pills(M, steer):
    """worn suede pills: small balls of rubbed-off nap that gather beside the places the hands sit (never under them)"""
    rng = random.Random(SEED + 9)
    parts = []
    for k in range(PILLS):
        side = rng.choice((0.0, 180.0))
        off = rng.choice((-1, 1)) * (rng.uniform(26.0, 34.0) + abs(rng.gauss(0, 14.0)))      # degrees from 9 or 3: thick at the hand's edge, thinning
        th = math.radians(side + off)
        ph = math.radians(rng.uniform(-60.0, 200.0))                   # outside, driver's face and inside of the tube
        rad = rng.uniform(0.00022, 0.00062) * (1.5 if k % 23 == 0 else 1.0)
        c = _torus_pt(np.array(th), np.array(ph), r=W.WHEEL_TUBE + rad * 0.55)
        V, F = _lathe([(0.0, -rad), (rad * .8, -rad * .55), (rad, 0.0), (rad * .8, rad * .6), (0.0, rad)], 5)
        V = V * np.array((1.0, rng.uniform(.6, 1.0), rng.uniform(.5, .9)))
        parts.append((_xf(V, c, (rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1) + 1.5)), F))
    return _obj("rim_pills", *_join(parts), M["pill"], steer, sharp=None)


def wheel_cover_joint(M, steer):
    """where the two ends of the suede cover meet, at 6 o'clock: a butt joint round the section, drawn together by
    a few long stitches"""
    r = W.WHEEL_TUBE
    th0 = math.radians(270.0)
    ph = np.linspace(0, 2 * math.pi, 41)
    ring = _torus_pt(np.full_like(ph, th0), ph, r=r + 0.0002)
    out = [_obj("cover_joint", *_tube(ring, 0.0006, 5, cap=False), M["suede"], steer, sharp=None)]
    st = []
    d = 0.0035 / W.WHEEL_R
    for a in np.arange(0.0, 360.0, 20.0):
        p = math.radians(a + 7.0)
        P = [_torus_pt(np.array(th0 - d), np.array(p), r=r + 0.00005), _torus_pt(np.array(th0), np.array(p + .04), r=r + 0.0011),
             _torus_pt(np.array(th0 + d), np.array(p + .08), r=r + 0.00005)]
        st.append(_tube(np.array(P), 0.00034, 4, cap=False))
    out.append(_obj("cover_joint_stitches", *_join(st), M["thread"], steer, sharp=None))
    return out


def wheel_maker(M, steer):
    """an invented maker's word, silk-screened on the hub plate above the recess (half rubbed away by thumbs)"""
    try:
        from fitout import parts
        zt = -DISH + PLATE_T / 2
        mk = parts.mark('legend', MAKER, at=(0, 0, 0), normal=(0, 0, 1), cap_mm=3.2, ink=(.50, .50, .47), seed=SEED, name=ID + "_maker_word", collection=_COLL)
        for c_ in list(mk.users_collection):
            if c_ is not _COLL:
                c_.objects.unlink(mk)
        if mk.name not in _COLL.objects:
            _COLL.objects.link(mk)
        a = math.radians(SPOKE_DEG[2])
        o, s_, t, n = spoke_frame(SPOKE_DEG[2], 0.0505)
        up = -s_
        right = np.cross(up, n)
        R = Matrix(np.stack([right, up, n], 1).tolist()).to_4x4()
        R.translation = Vector((o + n * 0.00015).tolist())
        mk.parent = steer
        mk.matrix_parent_inverse = Matrix.Identity(4)
        mk.matrix_basis = R
        rng = random.Random(SEED + 31)
        rub = []
        for k in range(26):
            u, v = rng.uniform(0.0005, 0.0125), rng.uniform(-0.0022, 0.0022)
            r0 = rng.uniform(0.0004, 0.0011) * (0.6 + 0.6 * u / 0.0125)          # more gone towards the end of the word
            a0 = rng.uniform(0, 6.28)
            ring = [o + right * (u + r0 * rng.uniform(.6, 1.2) * math.cos(a0 + 2 * math.pi * i / 7)) + up * (v + r0 * rng.uniform(.5, 1.0) * math.sin(a0 + 2 * math.pi * i / 7)) + n * 0.00032 for i in range(7)]
            rub.append((np.array(ring), [tuple(range(7))]))
        rb = _obj("maker_word_rubbed", *_join(rub), M["spoke"], steer, smooth=False)
        return [mk, rb]
    except Exception as e:                                             # noqa
        print("WHEEL note: maker's word not set (%s)" % e)
        return []


def _dish_z(rho):
    u = np.clip((np.asarray(rho, float) - 0.058) / (0.160 - 0.058), 0, 1)
    return -DISH * (1.0 - u * u * (3 - 2 * u))


def spoke_frame(alpha_deg, rho, lift=0.0):
    """a place on the driver's face of a spoke: origin, s (outward up the slope), t (anticlockwise), n (to the driver)"""
    a = math.radians(alpha_deg)
    er, et = np.array((math.cos(a), math.sin(a), 0.0)), np.array((-math.sin(a), math.cos(a), 0.0))
    dz = float(_dish_z(rho + 1e-4) - _dish_z(rho - 1e-4)) / 2e-4
    s = er + np.array((0, 0, dz))
    s /= np.linalg.norm(s)
    n = np.cross(s, et)
    if n[2] < 0:
        n = -n
    o = er * rho + np.array((0, 0, float(_dish_z(rho)) + PLATE_T / 2)) + n * lift
    return o, s, et, n


def wheel_spokes(M, steer):
    """the spoke plate: a flat hub disc with a centre hole and three dished spokes running into the rim"""
    parts = []
    zt, zb = -DISH + PLATE_T / 2, -DISH - PLATE_T / 2
    parts.append(_lathe([(HUB_HOLE_R, zt), (HUB_R, zt), (HUB_R + .0004, zt - .0004), (HUB_R + .0004, zb + .0004), (HUB_R, zb), (HUB_HOLE_R, zb), (HUB_HOLE_R, zt)], 72))
    rho = np.linspace(0.046, W.WHEEL_R - 0.003, 30)
    for a_deg in SPOKE_DEG:
        a = math.radians(a_deg)
        er, et = np.array((math.cos(a), math.sin(a), 0.0)), np.array((-math.sin(a), math.cos(a), 0.0))
        w = 0.0150 + 0.011 * np.exp(-(rho - 0.046) / 0.028) + 0.004 * np.exp(-(W.WHEEL_R - rho) / 0.012)
        z = _dish_z(rho)
        V = []
        for k in range(len(rho)):
            c = er * rho[k] + np.array((0, 0, z[k]))
            for sw, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
                V.append(c + et * (sw * w[k]) + np.array((0, 0, sz * PLATE_T / 2)))
        m = len(rho)
        F = [(k * 4 + j, (k + 1) * 4 + j, (k + 1) * 4 + (j + 1) % 4, k * 4 + (j + 1) % 4) for k in range(m - 1) for j in range(4)]
        F += [(3, 2, 1, 0), tuple((m - 1) * 4 + j for j in range(4))]
        parts.append((np.array(V), F))
    o = _obj("spokes", *_join(parts), M["spoke"], steer, sharp=30.0)
    _bevel(o, 0.0006, 2, 50.0)
    return o


def wheel_hub(M, steer):
    """the hub's middle: the recess with the boss of the quick release at its bottom (grime lies in it), six socket
    screws on the 70 mm circle, each with a paint-pen mark that runs on to the plate"""
    rng = random.Random(SEED + 4)
    zt = -DISH + PLATE_T / 2
    out = []
    # the recess: wall, floor, a centre boss with a circlip groove
    cup = _lathe([(HUB_HOLE_R, zt - 0.0005), (HUB_HOLE_R - .0005, zt - 0.011), (0.0125, zt - 0.011), (0.0125, zt - 0.006), (0.0105, zt - 0.0052),
                  (0.0105, zt - 0.0068), (0.0098, zt - 0.0068), (0.0098, zt - 0.0046), (0.0045, zt - 0.0046), (0.0045, zt - 0.008), (0.0, zt - 0.008)], 48)
    out.append(_obj("hub_recess", *cup, M["qr_black"], steer))
    # grime: a ragged ring of dirt in the corner of the recess and a film on its floor
    g = _lathe([(HUB_HOLE_R - .0006, zt - 0.0072), (HUB_HOLE_R - 0.0022, zt - 0.0100), (0.0128, zt - 0.01085), (0.0126, zt - 0.0102)], 64,
               shape=lambda k, th: 1.0 + (0.035 * np.sin(th * 5 + 1.3) + 0.02 * np.sin(th * 11 + .4)) * (1 if k in (1, 2) else 0))
    out.append(_obj("hub_grime", *g, M["grime"], steer, sharp=None))
    heads, marks, sockets = [], [], []
    for k in range(BOLT_N):
        a = math.radians(30.0 + 60.0 * k)
        c = np.array((BOLT_CIRCLE_R * math.cos(a), BOLT_CIRCLE_R * math.sin(a), zt))
        turn = rng.uniform(0, math.pi / 3)
        hd = _lathe([(0.0042, 0.0), (0.0042, 0.0042), (0.0038, 0.0048), (0.0029, 0.0048), (0.00215, 0.0048), (0.00215, 0.0018), (0.0, 0.0016)], 24, hexes=(4, 5))
        heads.append((_xf(hd[0], c, (0, 0, 1), (math.cos(turn), math.sin(turn), 0)), hd[1]))
        sk = _lathe([(0.00208, 0.0048 - 0.0007 - 0.0002 * (k % 3)), (0.0, 0.0048 - 0.0008 - 0.0002 * (k % 3))], 24, hexes=(0,))   # the socket: dark with old grease
        sockets.append((_xf(sk[0], c, (0, 0, 1), (math.cos(turn), math.sin(turn), 0)), sk[1]))
        # washer
        ws = _lathe([(0.0030, 0.0), (0.0056, 0.0), (0.0056, 0.0007), (0.0030, 0.0007)], 24)
        heads.append((_xf(ws[0], c - np.array((0, 0, 0.0)), (0, 0, 1)), ws[1]))
        # paint-pen mark: across the head, over its edge and on to the plate; one screw has been turned since
        d = a + rng.uniform(-1.9, 1.9) + (1.1 if k == 4 else 0.0)        # drawn from wherever the fitter stood: no two alike
        dv = np.array((math.cos(d), math.sin(d), 0.0))
        sv = np.array((-dv[1], dv[0], 0.0))
        wdt = rng.uniform(0.0007, 0.0011)
        # (tree stands: the stroke begins at the socket's edge; drawn right across, it lay over the hole and hid the head's metal)
        pts = [(0.0023, 0.0049 + 0.0007), (0.0031, 0.0049 + 0.0007), (0.0039, 0.0049 + 0.0007), (0.0044, 0.0040 + 0.0007), (0.0046, 0.0008 + 0.0007),
               (0.0060, 0.0008), (0.0062, 0.00012), (0.0074 + rng.uniform(0, .0025), 0.00012)]
        Vm = []
        for i, (u, h) in enumerate(pts):
            ww = wdt * (1.0 + .3 * math.sin(i * 2.1 + k))
            Vm += [c + dv * u + sv * (ww / 2) + np.array((0, 0, h)), c + dv * u - sv * (ww / 2) + np.array((0, 0, h))]
        Fm = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(pts) - 1)]
        if k == 4:                                                      # the turned screw: the plate's half of the mark stays where it was
            d0 = d - 1.1
            dv0, sv0 = np.array((math.cos(d0), math.sin(d0), 0.0)), np.array((-math.sin(d0), math.cos(d0), 0.0))
            Vm = Vm[:6]
            Fm = Fm[:2]
            b0 = len(Vm)
            for u in (0.0062, 0.0082):
                Vm += [c + dv0 * u + sv0 * (wdt / 2) + np.array((0, 0, 0.00012)), c + dv0 * u - sv0 * (wdt / 2) + np.array((0, 0, 0.00012))]
            Fm.append((b0, b0 + 2, b0 + 3, b0 + 1))
        marks.append((np.array(Vm), Fm))
    # where the hex key has slipped off a screw: short curved scratches beside four of them (the kit's long straight
    # scratches are left off this plate: at this distance they read as a drawn overlay)
    slips = []
    for k in (0, 1, 3, 5):
        a = math.radians(30.0 + 60.0 * k)
        c = np.array((BOLT_CIRCLE_R * math.cos(a), BOLT_CIRCLE_R * math.sin(a), zt + 0.00004))
        for q in range(rng.randint(1, 3)):
            a0, sweep, rad = rng.uniform(0, 6.28), rng.uniform(.5, 1.3) * rng.choice((-1, 1)), rng.uniform(0.0064, 0.0105)
            wd = rng.uniform(0.00018, 0.00038)
            Vs = []
            for i in range(9):
                f = i / 8
                ang = a0 + sweep * f
                rr = rad + 0.004 * f * f                               # it runs off outward
                w_ = wd * math.sin(math.pi * min(1.0, f * 1.15 + .08)) ** .5
                for sg in (-1, 1):
                    Vs.append(c + np.array(((rr + sg * w_) * math.cos(ang), (rr + sg * w_) * math.sin(ang), 0.0)))
            slips.append((np.array(Vs), [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(8)]))
    out.append(_obj("hub_key_slips", *_join(slips), M["scratch_dull"], steer, smooth=False))
    # dirt that no cloth reaches: a ragged dark ring round each washer, wider on the side that faces down at rest
    rings = []
    for k in range(BOLT_N):
        a = math.radians(30.0 + 60.0 * k)
        c = np.array((BOLT_CIRCLE_R * math.cos(a), BOLT_CIRCLE_R * math.sin(a), zt))
        ph0 = rng.uniform(0, 6.28)
        rg = _lathe([(0.0054, 0.00075), (0.0060, 0.00030), (0.0072, 0.00005)], 24,
                    shape=lambda kk, th, p0=ph0: 1.0 + (0.0 if kk == 0 else (0.10 * (1.0 - np.sin(th)) + 0.05 * np.sin(th * 5 + p0)) * (kk * .6)))
        rings.append((rg[0] + c, rg[1]))
    out.append(_obj("hub_bolt_grime", *_join(rings), M["grime"], steer, sharp=None))


    out.append(_obj("hub_bolts", *_join(heads[0:2] + heads[6:8]), M["bolt_face"], steer, sharp=30.0))
    out.append(_obj("hub_bolts_bright", *_join(heads[2:4] + heads[10:12]), M["bolt_face_b"], steer, sharp=30.0))
    out.append(_obj("hub_bolts_dull", *_join(heads[4:6]), M["bolt_face_c"], steer, sharp=30.0))
    out.append(_obj("hub_bolt_sockets", *_join(sockets), M["socket"], steer, smooth=False))
    out.append(_obj("hub_bolt_replaced", *_join(heads[8:10]), M["bolt_zinc_y"], steer, sharp=30.0))    # the turned one (its mark is broken): another finish
    # tree stands: not all six from one pen.  One screw (the upper left one) was checked at another service with a white pen
    out.append(_obj("hub_paintpen", *_join(marks[:2] + marks[3:]), M["paintpen"], steer, smooth=False))
    out.append(_obj("hub_paintpen_white", *marks[2], M["paintpen_w"], steer, smooth=False))
    return out


def wheel_keypad(M, steer):
    """eight buttons: three on a carbon pod on each side spoke, two straight on the lower spoke; a legend by each
    (two rubbed off), pod screws, three dim lamps (WHEEL_EMIT_*)"""
    rng = random.Random(SEED + 5)
    out, places = [], []                                              # places: (origin, right, up, n, on_pod)
    pod_parts, screw_parts = [], []
    for q, a_deg in enumerate(SPOKE_DEG[:2]):
        o, s, t, n = spoke_frame(a_deg, POD_RHO, lift=0.0055)
        up = t if t[1] > 0 else -t
        right = np.cross(up, n)
        tw = math.radians(POD_TWIST_DEG[q])                            # not quite square on its spoke
        right, up = right * math.cos(tw) + up * math.sin(tw), up * math.cos(tw) - right * math.sin(tw)
        outl = _rrect(POD_SIZE[0], POD_SIZE[1], 0.006)
        V, F = _extrude(outl, 0.0, 0.003)
        pod_parts.append((V @ np.stack([right, up, n], 1).T + o, F))
        for sx in (-1, 1):                                             # two stand-offs and their screws
            c = o + right * (sx * (POD_SIZE[0] / 2 - 0.0050)) + up * (-(POD_SIZE[1] / 2 - 0.0048))
            so_ = _lathe([(0.0032, -0.0056), (0.0032, 0.0)], 12)
            screw_parts.append((_xf(so_[0], c, n), so_[1]))
            hd = _lathe([(0.0034, 0.003), (0.0031, 0.0042), (0.0018, 0.0046), (0.0013, 0.0046), (0.0013, 0.0036), (0.0, 0.0036)], 16, hexes=(3, 4))
            screw_parts.append((_xf(hd[0], c, n, right * math.cos(sx) + up * math.sin(sx)), hd[1]))
        for k in range(3):
            if q * 3 + k not in KEEP_CAPS:
                continue
            c = o + up * (-0.0045) + n * 0.003
            places.append((c, right, up, n, True, q * 3 + k))
    o_pod = _obj("keypad_pods", *_join(pod_parts), M["carbon"], steer, sharp=30.0)
    _bevel(o_pod, 0.0005, 2, 60.0)
    out.append(o_pod)
    out.append(_obj("keypad_screws", *_join(screw_parts), M["zinc"], steer, sharp=30.0))
    for j, rho in enumerate((0.082, 0.113)):
        if 6 + j not in KEEP_CAPS:
            continue
        o, s, t, n = spoke_frame(SPOKE_DEG[2], rho)
        up = -s
        right = np.cross(up, n)
        places.append((o + right * (-0.0065), right, up, n, False, 6 + j))
    bez, lit, leds = [], [], []
    caps = {}
    for (c, right, up, n, on_pod, k) in places:
        prof = [(0.0068, 0.0), (0.0068, 0.0016), (0.0060, 0.0022), (0.0052, 0.0022), (0.0052, 0.0010)]
        b = _lathe(prof, 28)
        bez.append((_xf(b[0], c, n, right), b[1]))
        press = 0.0 if k != 3 else -0.0006                             # one cap sits a little lower: it sticks
        cp = _lathe([(0.0050, 0.0008), (0.0050, 0.0026 + press), (0.0044, 0.0033 + press), (0.0028, 0.0037 + press), (0.0, 0.0038 + press)], 24)
        caps.setdefault(k, []).append((_xf(cp[0], c, n, right), cp[1]))
        if k in (0, 4, 7):                                             # a thin lit ring round three of them: the backlight
            rg = _lathe([(0.0069, 0.0003), (0.0076, 0.0003), (0.0076, 0.0008), (0.0069, 0.0008)], 28)
            lit.append((_xf(rg[0], c, n, right), rg[1]))
        if k in (1, 5):
            ld = _lathe([(0.0008, 0.0), (0.0008, 0.0005), (0.0, 0.0007)], 10)
            leds.append((k, (_xf(ld[0], c + up * 0.0118 + right * 0.0105, n, right), ld[1])))
    out.append(_obj("keypad_bezels", *_join(bez), M["qr_black"], steer, sharp=35.0))
    for k, parts in caps.items():
        out.append(_obj("keypad_button_%d" % k, *_join(parts), M["btn%d" % k], steer, sharp=40.0))
    if lit:
        out.append(_obj("keypad_backlight", *_join(lit), M["ring_lit"], steer))
    for k, part in leds:
        out.append(_obj("keypad_led_%d" % k, *part, M["led_red" if k == 1 else "led_green"], steer))
    out += _legends(M, steer, places)
    # a thin lead from each pod and from the lower buttons to the back of the hub
    leads = []
    for a_deg in SPOKE_DEG[:2]:
        o, s, t, n = spoke_frame(a_deg, POD_RHO, lift=0.0055)
        up = t if t[1] > 0 else -t
        p0 = o - up * (POD_SIZE[1] / 2 - 0.001) + n * 0.0012
        o2, s2, t2, n2 = spoke_frame(a_deg, 0.060)
        lowside = -up
        pts = [p0, p0 + lowside * 0.006 - n * 0.004, o2 + lowside * 0.024 - n2 * 0.002, o2 + lowside * 0.020 - n2 * 0.012 - s2 * 0.01]
        leads.append(_tube(_smooth(pts, 6), 0.0014, 6))
    out.append(_obj("keypad_leads", *_join(leads), M["cord"], steer, sharp=None))
    return out


def _smooth(pts, n=8):
    """a Catmull-Rom curve through the points, n pieces per span"""
    P = np.asarray(pts, float)
    P = np.concatenate([P[:1] * 2 - P[1:2], P, P[-1:] * 2 - P[-2:-1]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for u in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    out.append(P[-2])
    return np.array(out)


def _legends(M, steer, places):
    """a white label strip with an invented word by each button (the kit's type where it loads); two are rubbed off"""
    out, strips = [], []
    try:
        from fitout import parts
    except Exception as e:                                             # noqa
        parts = None
        print("WHEEL note: parts kit not loaded (%s): blank labels" % e)
    Ws = steer.matrix_world
    for (c, right, up, n, on_pod, k) in places:
        if on_pod:
            tl = math.radians((4.5, -3.0)[k % 2])
            right, up = right * math.cos(tl) + up * math.sin(tl), up * math.cos(tl) - right * math.sin(tl)
            at = c + up * 0.0128
        else:
            at = c + right * 0.0135
        worn = k in LEGEND_WORN
        w, h = 0.0122, 0.0042
        V, F = _boxvf((w, h, 0.00012), (0, 0, 0.00008))
        if worn:                                                       # the worn ones: the strip half gone, scraped at one end
            V[[1, 2, 5, 6], 0] -= w * 0.45
            V[[2, 6], 1] -= h * 0.35
        strips.append((V @ np.stack([right, up, n], 1).T + at, F))
        if parts is None or worn:
            continue
        try:
            mk = parts.mark('legend', LEGENDS[k], at=(0, 0, 0), normal=(0, 0, 1), cap_mm=2.1, ink=(.02, .02, .02), seed=SEED + k,
                            name=ID + "_legend_%d" % k, collection=_COLL)
            for c_ in list(mk.users_collection):
                if c_ is not _COLL:
                    c_.objects.unlink(mk)
            if mk.name not in _COLL.objects:
                _COLL.objects.link(mk)
            R = Matrix(np.stack([right, up, n], 1).tolist()).to_4x4()
            R.translation = Vector((at + n * 0.00022).tolist())
            mk.parent = steer
            mk.matrix_parent_inverse = Matrix.Identity(4)
            mk.matrix_basis = R
            out.append(mk)
        except Exception as e:                                         # noqa
            print("WHEEL note: legend %s not set (%s)" % (LEGENDS[k], e))
    out.append(_obj("keypad_labels", *_join(strips), M["label"], steer, smooth=False))
    return out


def quick_release(M, steer):

    zb = -DISH - PLATE_T / 2
    out = []
    ad = _lathe([(0.020, zb), (0.040, zb), (0.040, zb - 0.010), (0.031, zb - 0.012), (0.020, zb - 0.012)], 64)
    out.append(_obj("qr_adapter", *ad, M["qr_black"], steer))
    fl = _lathe([(0.031, zb - 0.0125), (QR_FLANGE_R - 0.001, zb - 0.0125), (QR_FLANGE_R, zb - 0.0135), (QR_FLANGE_R, zb - 0.0185), (QR_FLANGE_R - 0.0015, zb - 0.0200),
                 (0.044, zb - 0.0200), (0.040, zb - 0.0255), (0.031, zb - 0.0255)], 96)
    out.append(_obj("qr_flange_yellow", *fl, M["qr_yellow"], steer))
    bd = _lathe([(0.031, zb - 0.012), (0.031, zb - 0.030), (0.029, zb - 0.031), (0.029, zb - 0.034), (0.031, zb - 0.035), (0.031, zb - 0.056), (0.0285, zb - 0.059),
                 (0.017, zb - 0.059)], 64)
    out.append(_obj("qr_body", *bd, M["qr_black"], steer))
    return out


PADDLE = dict(


    seen=((-0.067, 0.043), (-0.076, 0.091), (-0.124, 0.109), (-0.132, 0.097), (-0.1305, 0.0615)),
    # Short D12 ear in the plate plane. In this hold the pad of
    # the gloved index lands at radius 176-179 mm. Leave a broad,
    # flat pulling face there and end the tab behind the tube.
    ear=((-0.131, 0.113), (-0.114, 0.117), (-0.115, 0.136), (-0.129, 0.137), (-0.136, 0.129)),
    neck=((-0.104, 0.1015), (-0.114, 0.117), (-0.131, 0.113), (-0.1154, 0.105775)),

    outline=((-0.067, 0.043), (-0.076, 0.091),
             (-0.104, 0.1015), (-0.114, 0.117), (-0.115, 0.136), (-0.129, 0.137),
             (-0.136, 0.129), (-0.131, 0.113), (-0.1154, 0.105775),
             (-0.124, 0.109), (-0.132, 0.097), (-0.1305, 0.0615)),
    fillet=(0.002, 0.006, 0.0, 0.0, 0.004, 0.004, 0.004, 0.002, 0.0, 0.003, 0.004, 0.006),
    z_near=-0.040,            # local Z of the face towards the driver: 40 mm behind the rim's plane (the far face: z_near - thick)
    thick=0.003,
    hinge_x=0.071,            # the hinge line: X = -+hinge_x, parallel to local Y, in the middle of the plate's thickness
    hinge_y=(0.045, 0.089),
    pull_deg=3.0,             # a full pull turns the plate this far about its hinge: 2.7 mm at the pad, 3.2 mm at the

    pad=(0.123, 0.082),       # |X|, Y of the middle of the fingertip's place, on the FAR face (the finger pulls it at the driver)
    pad_ear=(0.129, 0.122),   # the same on the ear: paddle_pad(side, pull, at=PADDLE["pad_ear"])
    lever_full=0.11,          # the `lever` channel's value (radians) of a full pull; the build takes world.LEVER_THROW
    lead=0.08, back=0.12,     # seconds before and after a `shift` event's t: used ONLY for data that has no `lever`
    #                           channel and whose events carry no t_pull / t_release (paddle_lever below)
)


def paddle_pull(side, lever, P=None):
    """How far the plate of this side ('R' or 'L') is pulled, 0 (rest) to 1 (full), for a value of the data's
    `lever` channel (radians): negative values pull the right plate (a change up), positive ones the left plate."""
    P = P or PADDLE
    v = (-float(lever) if side == 'R' else float(lever)) / P["lever_full"]
    return 0.0 if v <= 0.0 else (1.0 if v >= 1.0 else v)


def paddle_pad(side, pull=0.0, P=None, at=None):
    """(point, normal) in RIG_steer's own frame for a pull of 0..1: the middle of the fingertip's place on the far
    face of this side's plate, and the unit direction the finger pulls it in (the face's normal on the driver's side;
    (0, 0, 1) at rest).  at=(|x|, y): another place on the far face than PADDLE["pad"], inside the outline."""
    P = P or PADDLE
    ax, ay = at or P["pad"]
    sx = 1.0 if side == 'R' else -1.0
    a = math.radians(P["pull_deg"]) * pull
    c, s = math.cos(a), math.sin(a)
    out_, dz = ax - P["hinge_x"], -P["thick"] / 2.0                    # from the hinge line: outward, and along local Z
    hz = P["z_near"] - P["thick"] / 2.0
    return ((sx * (P["hinge_x"] + out_ * c - dz * s), ay, hz + out_ * s + dz * c), (-sx * s, 0.0, c))


def paddle_lever(events, t, P=None):
    """What the `lever` channel would hold at second t if the data had none: one pulse for every `shift` event, as the
    correction's data shapes it (up from t_pull to the full value at the flip, back to 0 at t_release; negative for a
    change up).  Reads the event's own plate, t_pull, t_flip, t_release where it has them."""
    P = P or PADDLE

    def s(u):
        u = 0.0 if u <= 0.0 else (1.0 if u >= 1.0 else u)
        return u * u * u * (u * (6.0 * u - 15.0) + 10.0)

    v = 0.0
    for e in events:
        try:
            tf = float(e.get("t_flip", e["t"]))
            tp = float(e.get("t_pull", tf - P["lead"]))
            tr = float(e.get("t_release", tf + P["back"]))
            plate = e.get("plate")
            if plate is None:
                if float(e["gear"]) == float(e["was"]):
                    continue
                plate = 'R' if float(e["gear"]) > float(e["was"]) else 'L'
        except (KeyError, TypeError, ValueError):
            continue
        if not tp < tf < tr or t <= tp or t >= tr:
            continue
        w = (s((t - tp) / (tf - tp)) - s((t - tf) / (tr - tf))) * P["lever_full"]
        v += -w if str(plate).upper().startswith('R') else w
    return v


def _fillet(poly, rad, seg=5):
    """an outline with its corners rounded: corner k by the radius rad[k] (0: left sharp)"""
    Q = np.asarray(poly, float)
    n, out = len(Q), []
    for i in range(n):
        v, a, b, r = Q[i], Q[i - 1], Q[(i + 1) % n], float(rad[i])
        if r <= 0.0:
            out.append(v)
            continue
        u, w = (a - v) / np.linalg.norm(a - v), (b - v) / np.linalg.norm(b - v)
        half = math.acos(max(-1.0, min(1.0, float(u.dot(w))))) / 2.0
        c = v + (u + w) / np.linalg.norm(u + w) * (r / math.sin(half))
        p0, p1 = v + u * (r / math.tan(half)), v + w * (r / math.tan(half))
        a0, a1 = math.atan2(p0[1] - c[1], p0[0] - c[0]), math.atan2(p1[1] - c[1], p1[0] - c[0])
        d = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        for k in range(seg + 1):
            ang = a0 + d * k / seg
            out.append(c + r * np.array((math.cos(ang), math.sin(ang))))
    return np.array(out)


def _paddle_source():
    """What moves the plates, at the data's own steps: (seconds, `lever` values, where they are from)."""
    try:
        import channels
        D = channels.load(os.path.join(os.path.dirname(os.path.abspath(base.__file__)), "data"))
        t = np.asarray(D.t, float)
        if "lever" in D:
            return t, np.asarray(D["lever"], float).reshape(len(t), -1)[:, 0], "the lever channel"
        ev = D.events("shift")
        return t, np.array([paddle_lever(ev, float(x)) for x in t]), "the shift events (the data has no lever channel)"
    except Exception as e:                                             # noqa
        print("WHEEL note: no data read for the plates (%s): they stand still" % str(e)[:160])
        return np.zeros(0), np.zeros(0), "nothing"


def _paddle_fcurves(o):
    ad = o.animation_data
    if ad is None or ad.action is None:
        return []
    slot = getattr(ad, "action_slot", None)
    if slot is not None and hasattr(ad.action, "layers"):               # Blender 4.5 keeps the curves per slot
        for layer in ad.action.layers:
            for strip in layer.strips:
                bag = strip.channelbag(slot)
                if bag is not None:
                    return list(bag.fcurves)
    return list(ad.action.fcurves)


def _paddle_keys(o, side, t, lever):
    """plain keys on the plate's own turn about its hinge (its local Y; the object's origin lies on the hinge), baked
    from the lever's values at the data's own steps: every step at which this plate is off its rest, the step before
    and the step after each such run, and frames 1 and the last.  Straight lines between the keys, as the data itself
    is read between its steps.  Nothing else is keyed and no RIG_ object is touched.  Returns (pulls of half the
    travel or more, all the times the plate leaves its rest)."""
    if not len(t):
        return 0, 0
    u = np.array([paddle_pull(side, x) for x in lever])
    on = u > 0.0
    if not on.any():
        return 0, 0
    f = 1.0 + np.asarray(t, float) * W.FPS
    first, last = 1.0, float(W.FRAMES)
    keep = on.copy()
    keep[:-1] |= on[1:]
    keep[1:] |= on[:-1]
    keep &= (f > first) & (f < last)
    full = math.radians(PADDLE["pull_deg"]) * (-1.0 if side == 'R' else 1.0)      # the outer side comes towards the driver
    pts = [(first, float(np.interp(first, f, u)))] + [(float(a), float(b)) for a, b in zip(f[keep], u[keep])] + [(last, float(np.interp(last, f, u)))]
    for fr, val in pts:
        o.rotation_euler[1] = full * val
        o.keyframe_insert("rotation_euler", index=1, frame=fr)
    o.rotation_euler[1] = full * pts[0][1]
    try:
        for fc in _paddle_fcurves(o):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    except Exception as e:                                             # noqa
        print("WHEEL note: the plates' keys keep their default interpolation (%s)" % str(e)[:120])
    starts = np.flatnonzero(on & ~np.r_[False, on[:-1]])
    ends = np.flatnonzero(on & ~np.r_[on[1:], False])
    return sum(1 for a, b in zip(starts, ends) if u[a:b + 1].max() >= 0.5), len(starts)


def wheel_paddles(M, steer):
    """the two shift plates behind the rim and what carries them: WHEEL_paddle_L and WHEEL_paddle_R (flat carbon
    dark plates, each with an ear behind the tube; each object's origin lies on its hinge line and it
    turns about its local Y),
    WHEEL_paddle_bracket (a ring behind the hub plate, an arm and a hinge block for each plate) and WHEEL_paddle_pins
    (the two hinge pins).  All four are children of RIG_steer.  The plates follow the data's `lever` channel."""
    P = PADDLE
    P["lever_full"] = float(getattr(W, "LEVER_THROW", P["lever_full"]))
    hx, (y0, y1), th = P["hinge_x"], P["hinge_y"], P["thick"]
    hy, hz = (y0 + y1) / 2.0, P["z_near"] - th / 2.0
    edge = _noise_mat("paddle_edge", (.050, .050, .052), (.032, .032, .032), 900.0, .45, .60)
    t, lever, source = _paddle_source()
    outl = _fillet(P["outline"], P["fillet"])
    out, count = [], {}
    for side, sx in (("L", -1.0), ("R", 1.0)):
        q = outl.copy()
        if sx > 0:
            q = q[::-1] * np.array((-1.0, 1.0))                       # the mirror image, counter-clockwise again
        V, F = _extrude(q - np.array((sx * hx, hy)), -th / 2.0, th / 2.0)
        o = _obj("paddle_" + side, V, F, M["carbon"], steer, sharp=30.0)
        o.data.materials.append(edge)
        ring = np.asarray(P["seen"], float) * np.array((-sx, 1.0)) - np.array((sx * hx, hy))
        for j, poly in enumerate(list(o.data.polygons)[2:]):
            m = (V[j, :2] + V[(j + 1) % len(q), :2]) / 2.0            # material (neck and ear: the face's)
            for a, b in zip(ring, np.roll(ring, -1, axis=0)):
                w = min(1.0, max(0.0, float((m - a).dot(b - a) / (b - a).dot(b - a))))
                if np.linalg.norm(m - (a + w * (b - a))) < 0.0016:
                    poly.material_index = 1
                    break
        o.location = (sx * hx, hy, hz)
        o.rotation_mode = 'XYZ'
        _bevel(o, 0.0004, 2, 50.0)
        pad, _n = paddle_pad(side, 0.0)
        o["paddle_side"] = side
        o["paddle_hinge"] = [sx * hx, y0, y1, hz]                     # X, Y from, Y to, Z of the hinge line (RIG_steer's frame)
        o["paddle_pad"] = [float(c) for c in pad]                     # the fingertip's place at rest (far face)
        o["paddle_pull_deg"] = float(P["pull_deg"])
        o["paddle_lever_full"] = float(P["lever_full"])               # the lever value of a full pull, radians
        o["paddle_source"] = source
        count[side] = _paddle_keys(o, side, t, lever)
        out.append(o)
    # what carries them: a ring clamped behind the hub plate (round the quick release's adapter), an arm to each hinge
    zr0 = -DISH - PLATE_T / 2 - 0.0010                                # 1 mm behind the hub plate (its bevel reaches 0.6 mm)
    zr1 = zr0 - 0.004
    zm = (zr0 + zr1) / 2.0
    parts = [_lathe([(0.0405, zr0), (0.0535, zr0), (0.0535, zr1), (0.0405, zr1), (0.0405, zr0)], 64)]
    pins = []
    for sx in (-1.0, 1.0):
        e = np.array((sx * hx, hy, 0.0))
        e /= np.linalg.norm(e)
        et = np.array((-e[1], e[0], 0.0))
        blk = np.array((sx * (hx - 0.006), hy, hz - 0.0075))
        pts = [e * 0.048 + np.array((0, 0, zm)), e * 0.070 + np.array((0, 0, zm)), e * 0.088 + np.array((0, 0, hz - 0.0095)), blk]
        for a, b in zip(pts[:-1], pts[1:]):
            L = float(np.linalg.norm(b - a))
            Vb, Fb = _boxvf((0.012, 0.004, L + 0.003))
            parts.append((_xf(Vb, (a + b) / 2, b - a, et), Fb))
        parts.append(_boxvf((0.010, y1 - y0 + 0.006, 0.008), blk))
        pn = _lathe([(0.0, 0.0), (0.003, 0.0), (0.003, y1 - y0 + 0.004), (0.0, y1 - y0 + 0.004)], 16)
        pins.append((_xf(pn[0], (sx * hx, y0 - 0.002, hz), (0.0, 1.0, 0.0)), pn[1]))
    br = _obj("paddle_bracket", *_join(parts), M["spoke"], steer, sharp=30.0)
    _bevel(br, 0.0005, 2, 50.0)
    out.append(br)
    out.append(_obj("paddle_pins", *_join(pins), M["spoke"], steer, sharp=35.0))      # dark as the bracket: bare steel showed as a bright line
    cr, cl = count.get("R", (0, 0)), count.get("L", (0, 0))
    print("WHEEL paddles: moved by %s: right plate pulled %d times, left plate %d times (it leaves its rest %d and %d times in all); %.1f deg about the hinge = %.1f mm at the pad, at a lever value of %.3f rad"
          % (source, cr[0], cl[0], cr[1], cl[1], P["pull_deg"], 1000.0 * (P["pad"][0] - hx) * math.sin(math.radians(P["pull_deg"])), P["lever_full"]))
    return out


CORD_WHEEL_END = (0.030, -0.034, -DISH - PLATE_T / 2 - 0.013)        # on the adapter's back, in the gap right of the lower spoke
CORD_SOCKET_BASE = (0.016, -0.026, -0.230 + (0.060 - DISH))                            # the socket stands out of the switch body's underside ...
CORD_SOCKET_DIR = (0.0, -0.62, 0.78)                                  # ... pointing down and back towards the wheel
CORD_PLUG = tuple(b + d * 0.018 for b, d in zip(CORD_SOCKET_BASE, CORD_SOCKET_DIR))


def column(M, col):
    out = []
    z0 = -DISH - PLATE_T / 2 - 0.059
    sh = _lathe([(0.0, z0 + 0.004), (0.0125, z0 + 0.004), (0.0125, z0 - 0.02), (0.015, z0 - 0.022), (0.015, -0.372), (0.0, -0.372)], 32)
    out.append(_obj("column_shaft", *sh, M["steel"], col))
    ribs = 11
    prof = [(0.0285, z0 - 0.003), (0.0335, z0 - 0.005)]
    zz = np.linspace(z0 - 0.007, z0 - 0.075, ribs * 4 + 1)
    for i, z in enumerate(zz):
        prof.append((0.0335 + 0.0040 * (0.5 - 0.5 * math.cos(i * math.pi / 2)) + 0.004 * (i / len(zz)), z))
    prof += [(0.0355, zz[-1] - 0.003), (0.0300, zz[-1] - 0.005)]
    out.append(_obj("column_shroud", *_lathe(prof, 64), M["shroud2"], col, sharp=None))
    out += shroud_dress(M, col, z0, zz)
    zc = zz[-1] - 0.004                                                # about -0.207
    tube = _lathe([(0.0235, zc + 0.002), (0.0235, -0.372), (0.0, -0.372)], 40)
    out.append(_obj("column_tube", *tube, M["column"], col))

    blk = []
    V, F = _extrude(_rrect(0.066, 0.058, 0.010), zc - 0.036, zc - 0.002)
    blk.append((V, F))
    V, F = _extrude(_rrect(0.030, 0.022, 0.004), zc - 0.030, zc - 0.008)
    blk.append((V + np.array((0.038, 0.004, 0.0)), F))                 # the boss the stalk comes out of
    o = _obj("column_switch_body", *_join(blk), M["abs"], col, sharp=30.0)
    _bevel(o, 0.0008, 2, 50.0)
    out.append(o)
    # the clamp: an alloy split collar with two pinch bolts, and the strap that carries the display above the hub
    cl = _lathe([(0.0240, 0.0), (0.0290, 0.0), (0.0290, -0.016), (0.0240, -0.016), (0.0240, 0.0)], 40)
    zk = zc - 0.050
    parts_ = [(cl[0] + np.array((0, 0, zk)), cl[1])]
    V, F = _boxvf((0.012, 0.016, 0.016), (0.0, 0.034, zk - 0.008))
    parts_.append((V, F))
    V, F = _boxvf((0.024, 0.003, 0.016))                               # the display strap: up from the clamp, then back over the shroud
    strap_pts = [(0.0, 0.040, zk - 0.008), (0.0, 0.074, zk + 0.010), (0.0, 0.080, -0.100)]
    for a, b in zip(strap_pts[:-1], strap_pts[1:]):
        a, b = np.array(a), np.array(b)
        L = np.linalg.norm(b - a)
        Vs, Fs = _boxvf((0.022, 0.003, L + 0.003))
        parts_.append((_xf(Vs, (a + b) / 2, b - a, (1, 0, 0)), Fs))
    o = _obj("column_clamp", *_join(parts_), M["alu"], col, sharp=30.0)
    _bevel(o, 0.0006, 2, 50.0)
    out.append(o)
    pb = []
    for sx in (-1, 1):
        hd = _lathe([(0.0043, 0.0), (0.0043, 0.0046), (0.0038, 0.0052), (0.0022, 0.0052), (0.0022, 0.002), (0.0, 0.002)], 20, hexes=(3, 4))
        pb.append((_xf(hd[0], (sx * 0.006, 0.034, zk - 0.008), (sx, 0, 0)), hd[1]))
    out.append(_obj("column_clamp_bolts", *_join(pb), M["zinc"], col, sharp=30.0))
    # the wiper stalk on the right: a thin arm, a fat ribbed end with a turning collar
    a, b = np.array((0.050, 0.004, zc - 0.019)), np.array((0.128, 0.020, zc + 0.030))
    d = (b - a) / np.linalg.norm(b - a)
    L = np.linalg.norm(b - a)
    prof = [(0.0, 0.0), (0.0058, 0.0), (0.0052, L * .50), (0.0060, L * .53), (0.0085, L * .56), (0.0085, L * .66), (0.0078, L * .665), (0.0078, L * .69),
            (0.0088, L * .695), (0.0090, L * .93), (0.0072, L * .985), (0.0, L)]
    rib = lambda k, th: 1.0 + (0.03 * np.sign(np.sin(th * 18)) if k in (4, 5) else 0.0)
    st = _lathe(prof, 36, shape=rib)
    out.append(_obj("column_stalk", _xf(st[0], a, d), st[1], M["abs"], col, sharp=35.0))
    # a white wiper symbol patch and a ring mark on the stalk's fat end
    V, F = _lathe([(0.00905, L * .74), (0.00905, L * .755)], 36)
    out.append(_obj("column_stalk_mark", _xf(V, a, d), F, M["label"], col))
    # the socket of the coiled lead
    sk = _lathe([(0.0, 0.0), (0.0062, 0.0), (0.0062, 0.013), (0.0052, 0.0135), (0.0052, 0.019), (0.0030, 0.021), (0.0, 0.021)], 20)
    out.append(_obj("cord_socket", _xf(sk[0], np.array(CORD_SOCKET_BASE) - np.array(CORD_SOCKET_DIR) * 0.003, CORD_SOCKET_DIR), sk[1], M["abs"], col, sharp=35.0))
    return out


LEAD_HZ = (5.5, 4.8, 6.5)               # the hanging coil's own swing: fore-aft, sideways, up-down (a 20 cm curly lead held at both ends, which
#                                         sags about a centimetre under its own weight: about 5 Hz)
LEAD_ZETA = (0.42, 0.38, 0.45)          # a PVC coil is lossy (its turns rub): it overshoots once and settles.  With less (0.1: it rang for a second)
#                                         the road's own 3 to 8 Hz kept it whipping 4 mm every frame, which reads as jitter, not as a lead
LEAD_HARD = (0.014, 0.020, 0.014)       # m: where the coil has stretched so far that it is twice as stiff (a coil hardens as it is pulled out)
LEAD_REACH = (0.010, 0.016, 0.012)      # m: the most its belly may go (clear of the column's sleeve by more than 20 mm, behind the spokes)


def _lead_sway(o, col, s_frac):

    import channels
    D = channels.load(os.path.join(os.path.dirname(os.path.abspath(base.__file__)), "data"))
    t = np.asarray(D.t, float)
    a = np.asarray(D["seat_acc"], float).reshape(len(t), -1)[:, :3]
    acc = np.stack([a[:, 1], -a[:, 0], a[:, 2]], 1)                    # in the car frame: forward, left, up
    dt = float(np.median(np.diff(t)))
    w = 2 * math.pi * np.array(LEAD_HZ)
    z = np.array(LEAD_ZETA)
    x = -acc[0] / w ** 2                                               # it starts where the first step's push holds it
    v = np.zeros(3)
    X = np.empty_like(acc)
    hard = np.array(LEAD_HARD)
    for _ in range(40):                                                # ... with the hardening spring: x (1 + (x / hard)^2) = -a / w^2
        x = (-acc[0] / w ** 2) / (1.0 + (x / hard) ** 2)
    for i in range(len(t)):
        v = v + (-acc[i] - 2 * z * w * v - w * w * x * (1.0 + (x / hard) ** 2)) * dt
        x = x + v * dt
        X[i] = x
    reach = np.array(LEAD_REACH)
    X = np.clip(X, -reach, reach)
    car = bpy.data.objects["RIG_car"]
    R = np.array((car.matrix_world.inverted() @ col.matrix_world).to_3x3())       # the column's axes in the car frame
    Xc = X @ R                                                         # the same displacement in the column's own axes
    hk = _empty("hook_sway", col, (0, 0, 0))                           # (no view-layer update here: in the whole set each one costs many seconds)
    wv = np.repeat(np.sin(np.clip(s_frac, 0, 1) * math.pi) ** 1.3, 6)   # (the tube has six vertices a ring)
    vg = o.vertex_groups.new(name="belly")
    n_v = len(o.data.vertices)
    for i, w_ in enumerate(wv[:n_v]):
        if w_ > 0.004:
            vg.add([i], float(w_), 'REPLACE')
    mod = o.modifiers.new("sway", 'HOOK')
    mod.object = hk
    mod.vertex_group = vg.name
    mod.falloff_type = 'NONE'
    mod.strength = 1.0
    mod.matrix_inverse = col.matrix_world.inverted() @ o.matrix_world   # the empty stands on RIG_column's origin at rest: its world matrix is the column's
    idx = np.arange(0, len(t), 5)
    fr = 1.0 + t[idx] * W.FPS
    keep = (fr >= 0.0) & (fr <= W.FRAMES + 1.0)
    idx, fr = idx[keep], fr[keep]
    hk.location = [float(c) for c in Xc[idx[0]]]
    hk.keyframe_insert("location", frame=float(fr[0]))
    fcs = [fc for fc in _paddle_fcurves(hk) if fc.data_path == "location"]
    for fc in fcs:
        k = fc.array_index
        fc.keyframe_points.add(len(idx) - 1)
        co = np.empty(2 * len(idx))
        co[0::2], co[1::2] = fr, Xc[idx, k]
        fc.keyframe_points.foreach_set("co", co)
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
        fc.update()
    i0 = int(np.argmin(np.abs(1.0 + t * W.FPS - 1.0)))
    hk.location = [float(c) for c in Xc[i0]]
    print("WHEEL lead: its belly swings from the data's seat_acc (%d keys a curve, %d curves): most %.1f mm fore-aft, %.1f mm sideways, %.1f mm up-down; rms %.1f mm"
          % (len(idx), len(fcs), 1000 * np.abs(X[:, 0]).max(), 1000 * np.abs(X[:, 1]).max(), 1000 * np.abs(X[:, 2]).max(), 1000 * float(np.sqrt((X ** 2).sum(1).mean()))))
    _R2["lead sway keys"] = len(idx)
    return hk


def coiled_lead(M, col, steer):

    a, b = np.array(CORD_WHEEL_END), np.array(CORD_PLUG)
    sd = np.array(CORD_SOCKET_DIR)
    ctrl = [a, a + np.array((0.004, -0.010, -0.016)), a + np.array((0.012, -0.044, -0.058)), b + sd * 0.05 + np.array((0.010, -0.022, 0.0)), b + sd * 0.016, b]
    C = _smooth(ctrl, 40)
    seg = np.linalg.norm(np.diff(C, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    Ltot = s[-1]
    lead, wire_r, coil_r, pitch = 0.016, 0.0016, 0.0050, 0.0040
    turns = int((Ltot - 2 * lead) / pitch)
    npts = turns * 14
    u = np.linspace(0, Ltot, npts)
    P = np.stack([np.interp(u, s, C[:, k]) for k in range(3)], 1)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    x = _basis(T[0])[:, 0]
    amp = np.clip(np.minimum(u, Ltot - u) / lead - 0.6, 0, 1)          # straight tails at both ends
    amp = amp * amp * (3 - 2 * amp)
    ang = np.cumsum(np.where(amp > 0, 2 * math.pi * (u[1] - u[0]) / pitch, 0.0))
    rng = random.Random(SEED + 6)
    Q = []
    for i in range(npts):
        x = x - T[i] * x.dot(T[i])
        x /= np.linalg.norm(x)
        y = np.cross(T[i], x)
        rr = coil_r * amp[i] * (1.0 + 0.08 * math.sin(i * 0.013 + 1.0))
        Q.append(P[i] + rr * (math.cos(ang[i]) * x + math.sin(ang[i]) * y))
    Q = np.array(Q)
    V, F = _tube(Q, wire_r, 6)
    o = _obj("cord_coiled", V, F, M["cord"], col, sharp=None)

    wv = np.repeat(1.0 - u / Ltot, 6)
    wv = np.clip((wv - 0.04) / 0.92, 0, 1)
    vg = o.vertex_groups.new(name="to_wheel")
    for i, w_ in enumerate(wv):
        if w_ > 0:
            vg.add([i], float(w_), 'REPLACE')
    hk = _empty("hook_steer", steer, (0, 0, 0))
    bpy.context.view_layer.update()
    mod = o.modifiers.new("with_wheel", 'HOOK')
    mod.object = hk
    mod.vertex_group = vg.name
    mod.falloff_type = 'NONE'
    mod.strength = 1.0
    mod.matrix_inverse = hk.matrix_world.inverted() @ o.matrix_world
    try:
        _lead_sway(o, col, u / Ltot)
    except Exception as e:                                             # noqa
        print("WHEEL note: the lead hangs still (%s)" % str(e)[:160])
    # the wheel's end of it: a moulded plug on the adapter (turns with the wheel)
    pl = _lathe([(0.0, 0.0), (0.0048, 0.0), (0.0048, 0.008), (0.0034, 0.011), (0.0024, 0.016), (0.0, 0.016)], 16)
    d = C[1] - C[0]
    plug = _obj("cord_plug_wheel", _xf(pl[0], a - d / np.linalg.norm(d) * 0.004, d), pl[1], M["abs"], steer, sharp=35.0)
    return [o, plug, hk]


# ====================================================================================================================
# the gear lever (RIG_lever: coordinates from W.LEVER_PIVOT, car axes), its gaiter, the shift rod
# ====================================================================================================================
def _lever_axis():
    lk = np.array(W.LEVER_KNOB) - np.array(W.LEVER_PIVOT)
    L = float(np.linalg.norm(lk))
    return lk / L, L


def gear_lever(M, lever):
    u, L = _lever_axis()
    out = []
    side = np.cross(u, (0, 1, 0))
    side /= np.linalg.norm(side)                                       # roughly forward-up: the lever's front

    prof = [(0.0, -0.012), (LEVER_SHAFT_R, -0.012), (LEVER_SHAFT_R, L - 0.062), (LEVER_SHAFT_R - 0.0012, L - 0.060), (LEVER_SHAFT_R - 0.0012, L - 0.052),
            (0.0062, L - 0.050), (0.0062, L - 0.018)]
    V, F = _lathe(prof, 32)
    out.append(_obj("lever_shaft", _xf(V, (0, 0, 0), u), F, M["shaft"], lever))
    nut = _lathe([(0.0062, L - 0.036), (0.0085, L - 0.036), (0.0085, L - 0.028), (0.0062, L - 0.028)], 24, hexes=(1, 2))
    out.append(_obj("lever_locknut", _xf(nut[0], (0, 0, 0), u), nut[1], M["zinc"], lever, sharp=25.0))
    n_lat, n_lon = 24, 40
    prof = [(0.0085, L - 0.0235)] + [(LEVER_BALL_R * math.sin(a), L - LEVER_BALL_R * math.cos(a)) for a in np.linspace(math.radians(21), math.pi, n_lat)]
    V, F = _lathe(prof, n_lon)
    out.append(_obj("lever_ball", _xf(V, (0, 0, 0), u), F, M["ball"], lever, sharp=None))
    # what a moulded knob has: the mould's parting line round its equator, and a pressed-in cap on top, a little proud
    th = np.linspace(0, 2 * math.pi, 65)
    eq = np.stack([(LEVER_BALL_R + 0.00006) * np.cos(th), (LEVER_BALL_R + 0.00006) * np.sin(th), np.full_like(th, L + 0.0012)], 1)
    Ve, Fe = _tube(eq, 0.00022, 5, cap=False)
    a_cap = math.asin(0.0072 / LEVER_BALL_R)
    capz = L + LEVER_BALL_R * math.cos(a_cap)
    cp = _lathe([(0.0072, capz - 0.0004), (0.0073, capz + 0.0003), (0.0066, capz + 0.0007), (0.0045, capz + 0.0011), (0.0, capz + 0.00125)], 28)
    out.append(_obj("lever_ball_seam", *_join([(_xf(Ve, (0, 0, 0), u), Fe), (_xf(cp[0], (0, 0, 0), u), cp[1])]), M["ball"], lever, sharp=50.0))
    # the collar with the lug the shift rod hangs on, clamped round the shaft
    hc = 0.078
    col_ = _lathe([(LEVER_SHAFT_R + .0002, hc - 0.009), (LEVER_SHAFT_R + 0.0045, hc - 0.009), (LEVER_SHAFT_R + 0.0045, hc + 0.009), (LEVER_SHAFT_R + .0002, hc + 0.009)], 28)
    parts_ = [(_xf(col_[0], (0, 0, 0), u), col_[1])]
    lug_c = u * hc + side * 0.022
    for sy in (-1, 1):
        Vb, Fb = _boxvf((0.020, 0.0028, 0.016))
        parts_.append((_xf(Vb, lug_c + np.array((0, sy * 0.0062, 0)), u, side) , Fb))
    o = _obj("lever_collar", *_join(parts_), M["alu"], lever, sharp=30.0)
    _bevel(o, 0.0005, 2, 50.0)
    out.append(o)
    pin = _lathe([(0.0, -0.0105), (0.0042, -0.0105), (0.0042, -0.0078), (0.0026, -0.0078), (0.0026, 0.0078), (0.0045, 0.0078), (0.0045, 0.0105), (0.0, 0.0105)], 16, hexes=(5, 6))
    out.append(_obj("lever_lug_pin", _xf(pin[0], u * hc + side * 0.026, (0, 1, 0)), pin[1], M["zinc"], lever, sharp=25.0))
    # scratches: bare metal through the anodising, where rings, buckles and a belt adjuster have hit it
    rng = random.Random(SEED + 7)
    sc = []
    for k in range(LEVER_SCRATCHES):
        h0 = rng.uniform(0.11, L - 0.075)
        a0 = rng.uniform(-2.4, 0.9)                                    # mostly the side that faces the driver and the camera
        ln = rng.uniform(0.006, 0.034)
        slope = rng.uniform(-1.4, 1.4)
        wdt = rng.uniform(0.00025, 0.0007)
        nseg = 10
        Vs = []
        for i in range(nseg + 1):
            f = i / nseg
            h = h0 + ln * f / math.sqrt(1 + slope * slope)
            a = a0 + (ln * f * slope / math.sqrt(1 + slope * slope)) / LEVER_SHAFT_R + 0.02 * math.sin(f * 9 + k)
            w_ = wdt * (0.35 + 0.65 * math.sin(math.pi * f) ** .6)
            for sg in (-1, 1):
                aa = a + sg * w_ / LEVER_SHAFT_R / 2 * (1.0 if abs(slope) < .5 else .6)
                hh = h + sg * w_ / 2 * (0.0 if abs(slope) < .5 else .8)
                rad = LEVER_SHAFT_R + 0.00005
                Vs.append(np.array((rad * math.cos(aa), rad * math.sin(aa), hh)))
        Fs = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(nseg)]
        sc.append((_xf(np.array(Vs), (0, 0, 0), u, -side), Fs))
    out.append(_obj("lever_scratches", *_join(sc), M["scratch"], lever, sharp=None))
    # a grey band where the shaft has been rubbed by the right glove's cuff, just under the neck: a ring of worn tape
    tp = _lathe([(LEVER_SHAFT_R + 0.00025, L - 0.098), (LEVER_SHAFT_R + 0.00030, L - 0.066)], 32)
    out.append(_obj("lever_tape", _xf(tp[0], (0, 0, 0), u), tp[1], M["label"], lever, sharp=None))
    # the flat-shift sensor's wire: from the collar up the back of the shaft, held by three ties, into the neck
    back = -side
    pts = [u * (hc + 0.010) + back * (LEVER_SHAFT_R + 0.0045) + np.array((0, 0.004, 0))]
    for f in np.linspace(0.0, 1.0, 9):
        h = hc + 0.02 + f * (L - 0.062 - hc - 0.03)
        pts.append(u * h + back * (LEVER_SHAFT_R + 0.0016 + 0.0016 * math.sin(f * 7.0) ** 2) + np.array((0, 0.0022 * math.sin(f * 5.2), 0)))
    out.append(_obj("lever_wire", *_tube(_smooth(pts, 6), 0.0013, 6), M["cord"], lever, sharp=None))
    ties = []
    for f in (0.12, 0.47, 0.83):
        h = hc + 0.02 + f * (L - 0.062 - hc - 0.03)
        # a tie is pulled tight: it lies on the shaft all the way round and rises only over the wire (at theta = 0)
        tr = _lathe([(LEVER_SHAFT_R + 0.0002, h - 0.0018), (LEVER_SHAFT_R + 0.0008, h - 0.0018), (LEVER_SHAFT_R + 0.0008, h + 0.0018), (LEVER_SHAFT_R + 0.0002, h + 0.0018)], 40,
                    shape=lambda k, th: 1.0 + (0.0042 / LEVER_SHAFT_R) * np.exp(-((((th + math.pi) % (2 * math.pi)) - math.pi) / 0.40) ** 2))
        Vt = tr[0]
        ties.append((_xf(Vt, (0, 0, 0), u, -side), tr[1]))
        Vb, Fb = _boxvf((0.0045, 0.0036, 0.0042))                      # the tie's head and its cut tail
        ties.append((_xf(Vb + np.array((LEVER_SHAFT_R + 0.004, 0.003, h)), (0, 0, 0), u, -side), Fb))
        Vb, Fb = _boxvf((0.0012, 0.009 * (0.6 + f), 0.0034))
        ties.append((_xf(Vb + np.array((LEVER_SHAFT_R + 0.0052, 0.008, h)), (0, 0, 0), u, -side), Fb))
    out.append(_obj("lever_ties", *_join(ties), M["abs"], lever, sharp=30.0))
    return out


def _gaiter_ring(c, ax, r, p, n=48, x=None):
    th = np.arange(n) * 2 * math.pi / n
    rr = r / (np.abs(np.cos(th)) ** p + np.abs(np.sin(th)) ** p) ** (1.0 / p)
    V = np.stack([rr * np.cos(th), rr * np.sin(th), np.zeros(n)], 1)
    return _xf(V, c, ax, x)


def gaiter(M, car, lever):
    """a rubber gaiter in two halves that slide over each other at the pivot's height (where the lever does not
    travel): the lower stands on the base plate in its frame, the upper is tied to the shaft and goes with it"""
    u, L = _lever_axis()
    piv = np.array(W.LEVER_PIVOT)
    out = []
    n = 48
    foot = np.array((piv[0] + 0.012, piv[1], PLATE_Z + 0.0055))
    rings = []
    K = 13
    for i in range(K):
        f = i / (K - 1)
        c = foot * (1 - f) + (piv + np.array((0, 0, 0.004))) * f
        r = 0.047 * (1 - f) + 0.0245 * f + 0.0045 * (0.5 - 0.5 * math.cos(f * math.pi * 6)) * (1 - .3 * f)
        p = 5.0 * (1 - f) + 2.0 * f
        rings.append(_gaiter_ring(c, (0, 0, 1) if f < .5 else (u * (f - .5) * 2 + np.array((0, 0, 1)) * (1 - (f - .5) * 2)), r, p, n, x=(1, 0, 0)))
    V = np.concatenate(rings)
    F = [(k * n + j, k * n + (j + 1) % n, (k + 1) * n + (j + 1) % n, (k + 1) * n + j) for k in range(K - 1) for j in range(n)]
    out.append(_obj("gaiter_lower", V, F, M["gaiter"], car, sharp=None))
    # its retaining frame: a flat alloy ring with four screws
    fr_o, fr_i = _rrect(0.112, 0.112, 0.016, 6), _rrect(0.090, 0.090, 0.012, 6)
    m = len(fr_o)
    Vf = np.concatenate([np.column_stack([fr_o, np.full(m, 0.0)]), np.column_stack([fr_i, np.full(m, 0.0)]), np.column_stack([fr_o, np.full(m, 0.003)]), np.column_stack([fr_i, np.full(m, 0.003)])])
    Ff = []
    for j in range(m):
        j2 = (j + 1) % m
        Ff += [(2 * m + j, 2 * m + j2, 3 * m + j2, 3 * m + j), (j, j2, 2 * m + j2, 2 * m + j), (m + j2, m + j, 3 * m + j, 3 * m + j2)]
    o = _obj("gaiter_frame", Vf + np.array((foot[0], foot[1], PLATE_Z + 0.004)), Ff, M["plate"], car, sharp=30.0)
    out.append(o)
    scr = []
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        hd = _lathe([(0.0042, 0.0), (0.0040, 0.0020), (0.0024, 0.0030), (0.0016, 0.0030), (0.0016, 0.0016), (0.0, 0.0016)], 16, hexes=(3, 4))
        scr.append((hd[0] + np.array((foot[0] + sx * 0.0505, foot[1] + sy * 0.0505, PLATE_Z + 0.007)), hd[1]))
    out.append(_obj("gaiter_screws", *_join(scr), M["zinc"], car, sharp=30.0))
    # the upper half, on the lever
    rings = []
    K2 = 9
    for i in range(K2):
        f = i / (K2 - 1)
        h = -0.006 + 0.058 * f
        r = 0.0285 * (1 - f) + 0.0118 * f + 0.0035 * (0.5 - 0.5 * math.cos(f * math.pi * 4)) * (1 - f)
        rings.append(_gaiter_ring(u * h, u, r, 2.0, n, x=(1, 0, 0)))
    V = np.concatenate(rings)
    F = [(k * n + j, k * n + (j + 1) % n, (k + 1) * n + (j + 1) % n, (k + 1) * n + j) for k in range(K2 - 1) for j in range(n)]
    out.append(_obj("gaiter_upper", V, F, M["gaiter"], lever, sharp=None))
    tie = _lathe([(0.0121, 0.047), (0.0127, 0.047), (0.0127, 0.0508), (0.0121, 0.0508)], 24)
    Vb, Fb = _boxvf((0.005, 0.004, 0.0045), (0.0145, 0.0, 0.049))
    out.append(_obj("gaiter_tie", *_join([(_xf(tie[0], (0, 0, 0), u), tie[1]), (_xf(Vb, (0, 0, 0), u), Fb)]), M["abs"], lever, sharp=30.0))
    return out


def shift_rod(M, car, lever):

    u, L = _lever_axis()
    side = np.cross(u, (0, 1, 0))
    side /= np.linalg.norm(side)
    piv = np.array(W.LEVER_PIVOT)
    a_local = u * 0.078 + side * 0.026                                 # the lug's pin, in RIG_lever
    A = piv + a_local
    B = np.array((0.585, piv[1] - 0.006, A[2] - 0.018))
    Lr = float(np.linalg.norm(B - A))
    ea = _empty("rod_at_lever", lever, a_local.tolist())
    eb = _empty("rod_at_bulkhead", car, B.tolist())
    prof = [(0.0, -0.0048), (0.0048, -0.0048), (0.0055, 0.0), (0.0048, 0.0048), (0.0036, 0.0060), (0.0036, 0.020), (0.0058, 0.020), (0.0058, 0.027),
            (0.0036, 0.027), (0.0036, 0.031), (0.0062, 0.033), (0.0062, Lr - 0.004), (0.0, Lr - 0.004)]
    V, F = _lathe(prof, 20, hexes=(6, 7))
    rod = _obj("shift_rod", V, F, M["alu_tube"], car, sharp=30.0)
    rod.matrix_parent_inverse = Matrix.Identity(4)
    R = Matrix(_basis(B - A).tolist()).to_4x4()
    R.translation = Vector(A.tolist())
    rod.matrix_basis = R
    c1 = rod.constraints.new('COPY_LOCATION')
    c1.target = ea
    c2 = rod.constraints.new('DAMPED_TRACK')
    c2.target, c2.track_axis = eb, 'TRACK_Z'

    d = (B - A) / Lr
    prof = [(0.0075, -0.070)]
    for i, z in enumerate(np.linspace(-0.066, -0.006, 25)):
        f = i / 24
        prof.append((0.0085 + 0.012 * f + 0.0028 * (0.5 - 0.5 * math.cos(i * math.pi / 2)), z))
    prof += [(0.024, 0.0), (0.0, 0.0)]
    V, F = _lathe(prof, 32)
    boot = _obj("shift_rod_boot", _xf(V, B, d), F, M["gaiter"], car, sharp=None)
    return [rod, boot, ea, eb]


def base_plate(M, car):
    out = []
    x0, x1, y0, y1 = 0.135, 0.495, 0.002, 0.168
    outl = _rrect(x1 - x0, y1 - y0, 0.010, 5) + np.array(((x0 + x1) / 2, (y0 + y1) / 2))
    o = _obj("base_plate", *_extrude(outl, PLATE_Z, PLATE_Z + 0.004), M["plate"], car, sharp=30.0)
    _bevel(o, 0.0007, 2, 50.0)
    out.append(o)
    rng = random.Random(SEED + 8)
    bl, mk = [], []
    for k, (bx, by) in enumerate(((x0 + .014, y0 + .014), (x0 + .014, y1 - .014), ((x0 + x1) / 2, y0 + .012), (x1 - .014, y0 + .014), (x1 - .014, y1 - .014), (x0 + .09, y1 - .012))):
        c = np.array((bx, by, PLATE_Z + 0.004))
        ws = _lathe([(0.0034, 0.0), (0.0075, 0.0), (0.0075, 0.0012), (0.0034, 0.0012)], 20)
        hd = _lathe([(0.0, 0.0012), (0.0050, 0.0012), (0.0050, 0.0048), (0.0044, 0.0054), (0.0, 0.0056)], 24, hexes=(1, 2, 3))
        tw = rng.uniform(0, 1)
        bl += [(ws[0] + c, ws[1]), (_xf(hd[0], c, (0, 0, 1), (math.cos(tw), math.sin(tw), 0)), hd[1])]
        d = rng.uniform(0, 6.28)
        dv, sv = np.array((math.cos(d), math.sin(d), 0)), np.array((-math.sin(d), math.cos(d), 0))
        pts = [(-0.004, 0.0058), (0.0045, 0.0058), (0.0052, 0.0014), (0.0076, 0.0014), (0.0078, 0.00012), (0.0125, 0.00012)]
        Vm = []
        for u_, h in pts:
            Vm += [c + dv * u_ + sv * 0.0009 + np.array((0, 0, h)), c + dv * u_ - sv * 0.0009 + np.array((0, 0, h))]
        mk.append((np.array(Vm), [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(pts) - 1)]))
    out.append(_obj("base_bolts", *_join(bl), M["zinc"], car, sharp=30.0))
    out.append(_obj("base_paintpen", *_join(mk), M["paintpen_w"], car, smooth=False))
    # crumbs of mud that fell off a boot: wet and dark in the rain, dry and pale without it
    cr = []
    for k in range(46):
        c = np.array((rng.uniform(x0 + .01, x1 - .01), rng.uniform(y0 + .008, y1 - .008), PLATE_Z + 0.004))
        if abs(c[0] - (W.LEVER_PIVOT[0] + .012)) < .06 and abs(c[1] - W.LEVER_PIVOT[1]) < .06:
            continue
        r = rng.uniform(0.0012, 0.0042) * (1.6 if k < 5 else 1.0)
        V, F = _lathe([(0.0, 0.0), (r, 0.0), (r * .9, r * .28), (r * .5, r * .55), (0.0, r * .6)], 7,
                      shape=lambda kk, th, s_=rng.uniform(0, 6): 1.0 + .25 * np.sin(th * 2 + s_) + .15 * np.sin(th * 3 + s_ * 2))
        cr.append((V + c, F))
    out.append(_obj("base_mud_crumbs", *_join(cr), M["mud"], car, sharp=None))
    return out


def handbrake(M, car):
    """the upright hydraulic handbrake: a bare alloy tube with a foam grip, pivoting in a clevis on the base plate;
    a lug low on its front pushes a rod into the master cylinder that lies ahead of it; a braided hose leaves forward"""
    P, G = np.array(W.HANDBRAKE_PIVOT), np.array(W.HANDBRAKE_GRIP)
    u = (G - P) / np.linalg.norm(G - P)
    L = float(np.linalg.norm(G - P))
    front = np.cross((0, 1, 0), u)
    front = front / np.linalg.norm(front) * (1 if np.cross((0, 1, 0), u)[0] > 0 else -1)
    out = []
    top = L + 0.046
    prof = [(0.0, -0.016), (HB_TUBE_R - 0.002, -0.016), (HB_TUBE_R, -0.014), (HB_TUBE_R, top - 0.001), (HB_TUBE_R - 0.002, top), (HB_TUBE_R - 0.0025, top - 0.004), (0.0, top - 0.004)]
    V, F = _lathe(prof, 36)
    out.append(_obj("handbrake_tube", _xf(V, P, u), F, M["alu_tube"], car))
    g0, g1 = L - 0.062, L + 0.050
    prof = [(HB_TUBE_R + .0002, g0)]
    for i, z in enumerate(np.linspace(g0 + 0.002, g1 - 0.002, 23)):
        prof.append((HB_TUBE_R + 0.0052 + 0.0006 * math.sin(i * 1.7) + (0.0008 if 6 < i < 16 else 0.0) * -1, z))
    prof += [(HB_TUBE_R + 0.0046, g1 + 0.0008), (HB_TUBE_R + 0.0015, g1 + 0.0026), (0.006, g1 + 0.0032), (0.0, g1 + 0.0033)]      # closed over the tube's end
    V, F = _lathe(prof, 36)
    out.append(_obj("handbrake_grip", _xf(V, P, u), F, M["grip"], car, sharp=None))
    tw = []
    for z0_, z1_, dr in ((g1 - 0.020, g1 - 0.004, 0.0060), (g0 + 0.010, g0 + 0.027, 0.0061)):
        Vt, Ft = _lathe([(HB_TUBE_R + dr - 0.0006, z0_ - 0.0005), (HB_TUBE_R + dr, z0_), (HB_TUBE_R + dr + 0.0001, z1_), (HB_TUBE_R + dr - 0.0006, z1_ + 0.0005)], 36,
                        shape=lambda k, th_: 1.0 + 0.006 * np.sin(th_ * 3 + k))
        tw.append((_xf(Vt, P, u), Ft))
    out.append(_obj("handbrake_grip_tape", *_join(tw), M["cord"], car, sharp=None))
    # the clevis: two cheeks on the plate and the pivot bolt
    ch = []
    for sy in (-1, 1):
        outl = np.array([(-0.034, 0.0), (0.034, 0.0), (0.034, 0.006), (0.012, P[2] - PLATE_Z + 0.008), (-0.012, P[2] - PLATE_Z + 0.008), (-0.034, 0.006)])
        Vc, Fc = _extrude(outl, -0.0018, 0.0018)
        Vc = np.stack([Vc[:, 0] + P[0], Vc[:, 2] + P[1] + sy * (HB_TUBE_R + 0.0035), Vc[:, 1] + PLATE_Z + 0.004], 1)
        ch.append((Vc, Fc))
    o = _obj("handbrake_clevis", *_join(ch), M["alu"], car, sharp=30.0)
    _bevel(o, 0.0005, 2, 50.0)
    out.append(o)
    pv = _lathe([(0.0, -0.026), (0.0065, -0.026), (0.0065, -0.0205), (0.004, -0.0205), (0.004, 0.0205), (0.0068, 0.0205), (0.0068, 0.026), (0.0, 0.026)], 20, hexes=(1, 2, 5, 6))
    out.append(_obj("handbrake_pivot_bolt", _xf(pv[0], P, (0, 1, 0)), pv[1], M["zinc"], car, sharp=25.0))
    # lug, push rod, master cylinder
    lug_c = P + u * 0.052 + front * (HB_TUBE_R + 0.008)
    lg = []
    for sy in (-1, 1):
        Vb, Fb = _boxvf((0.022, 0.0028, 0.018))
        lg.append((_xf(Vb, lug_c - front * 0.004 + np.array((0, sy * 0.0055, 0)), u, front), Fb))
    o = _obj("handbrake_lug", *_join(lg), M["alu"], car, sharp=30.0)
    out.append(o)
    cyl_a = np.array((P[0] + 0.105, P[1], P[2] + 0.030))
    cyl_d = np.array((1.0, 0.0, -0.12))
    cyl_d /= np.linalg.norm(cyl_d)
    rd = cyl_a - lug_c
    Lr = float(np.linalg.norm(rd))
    V, F = _lathe([(0.0, -0.004), (0.0045, -0.004), (0.0045, 0.004), (0.0032, 0.006), (0.0032, Lr * .45), (0.0056, Lr * .45), (0.0056, Lr * .55), (0.0032, Lr * .55), (0.0032, Lr)], 16, hexes=(5, 6))
    out.append(_obj("handbrake_pushrod", _xf(V, lug_c, rd), F, M["steel"], car, sharp=30.0))
    prof = [(0.0, -0.004), (0.006, -0.004), (0.009, 0.0)]
    for i, z in enumerate(np.linspace(0.002, 0.022, 9)):                # the dust boot
        prof.append((0.0105 + 0.0022 * (i % 2), z))
    prof += [(0.0125, 0.024), (0.0, 0.024)]
    V, F = _lathe(prof, 24)
    out.append(_obj("handbrake_cyl_boot", _xf(V, cyl_a, cyl_d), F, M["gaiter"], car, sharp=None))
    prof = [(0.0, 0.022), (0.021, 0.022), (0.021, 0.027), (0.0135, 0.028), (0.0135, 0.100), (0.0125, 0.102), (0.0085, 0.102), (0.0085, 0.110), (0.0, 0.110)]
    V, F = _lathe(prof, 32)
    out.append(_obj("handbrake_master_cyl", _xf(V, cyl_a, cyl_d), F, M["qr_black"], car))
    # its bracket to the plate, the reservoir on top with its cap, a banjo and the braided hose going forward
    bc = cyl_a + cyl_d * 0.0245
    Vb, Fb = _boxvf((0.004, 0.060, bc[2] - PLATE_Z + 0.02))
    brk = [(Vb + np.array((bc[0], bc[1], (bc[2] + 0.02 + PLATE_Z + 0.004) / 2)), Fb)]
    Vb, Fb = _boxvf((0.034, 0.060, 0.004))
    brk.append((Vb + np.array((bc[0] + 0.017, bc[1], PLATE_Z + 0.006)), Fb))
    o = _obj("handbrake_cyl_bracket", *_join(brk), M["alu"], car, sharp=30.0)
    _bevel(o, 0.0005, 2, 50.0)
    out.append(o)
    rc = cyl_a + cyl_d * 0.060 + np.array((0, 0, 0.013))
    V, F = _lathe([(0.0, 0.0), (0.013, 0.0), (0.013, 0.030), (0.015, 0.031), (0.015, 0.041), (0.0135, 0.042), (0.0, 0.042)], 28,
                  shape=lambda k, th: 1.0 + (0.035 * np.sign(np.sin(th * 14)) if k in (3, 4) else 0.0))
    out.append(_obj("handbrake_reservoir", V + rc, F, M["abs"], car, sharp=35.0))
    hb = cyl_a + cyl_d * 0.106
    gx, gy = min(hb[0] + 0.062, 0.585), P[1] + 0.046                    # the grommet in the tunnel top where the hose goes down
    pts = [hb, hb + cyl_d * 0.020, hb + np.array((0.040, 0.014, 0.006)), np.array((gx - 0.004, gy - 0.004, PLATE_Z + 0.022)), np.array((gx, gy, PLATE_Z + 0.004)),
           np.array((gx + 0.001, gy, PLATE_Z - 0.0015))]
    out.append(_obj("handbrake_hose", *_tube(_smooth(pts, 10), 0.0034, 10), M["braid"], car, sharp=None))
    V, F = _lathe([(0.0042, 0.0045), (0.0075, 0.0045), (0.0105, 0.0015), (0.0105, -0.0015), (0.0042, -0.0015)], 20)
    out.append(_obj("handbrake_hose_grommet", V + np.array((gx, gy, PLATE_Z)), F, M["gaiter"], car, sharp=None))
    V, F = _lathe([(0.0, 0.0), (0.0062, 0.0), (0.0062, 0.010), (0.0045, 0.012), (0.0045, 0.020), (0.0, 0.020)], 16, hexes=(1, 2))
    out.append(_obj("handbrake_hose_fitting", _xf(V, hb - cyl_d * 0.002, cyl_d), F, M["zinc"], car, sharp=25.0))
    # a turn of cloth tape under the grip, a cable tie with its tail left long
    tp = _lathe([(HB_TUBE_R + 0.0003, g0 - 0.030), (HB_TUBE_R + 0.0004, g0 - 0.004)], 32)
    out.append(_obj("handbrake_tape", _xf(tp[0], P, u), tp[1], M["label"], car, sharp=None))
    return out


def service_tag(M, car):
    """what is loose: a mechanic's card tag on a loop of string round the handbrake under its grip ("BLED" and a date     in pen: the hydraulics were bled before the rally)."""
    P, G = np.array(W.HANDBRAKE_PIVOT), np.array(W.HANDBRAKE_GRIP)
    u = (G - P) / np.linalg.norm(G - P)
    L = float(np.linalg.norm(G - P))
    h = L - 0.079
    out = []
    lp = _lathe([(HB_TUBE_R + 0.0004, -0.0005), (HB_TUBE_R + 0.0012, 0.0), (HB_TUBE_R + 0.0004, 0.0005)], 28)
    out.append(_obj("handbrake_tag_loop", _xf(lp[0], P + u * h, u), lp[1], M["string"], car, sharp=None))
    O = P + u * h + np.array((-0.004, -(HB_TUBE_R + 0.0012), 0.0))
    nrm = np.array((-0.86, -0.50, 0.08))
    nrm /= np.linalg.norm(nrm)
    down = np.array((0.0, 0.0, -1.0))
    side = np.cross(down, nrm)
    side /= np.linalg.norm(side)
    nrm = np.cross(side, down)
    strand = _smooth([np.zeros(3), down * 0.012 + nrm * 0.0015, down * 0.026 - nrm * 0.0008, down * 0.036], 6)
    parts_ = [_tube(strand, 0.00045, 5)]
    strand2 = _smooth([np.zeros(3) + side * 0.001, down * 0.014 - nrm * 0.0012 + side * 0.002, down * 0.027 + nrm * 0.001 + side * 0.0012, down * 0.036], 6)
    parts_.append(_tube(strand2, 0.00045, 5))
    o_str = _obj("loose_tag", *_join(parts_), M["string"], car, sharp=None)
    o_str.location = O.tolist()
    # the card: 26 x 46 mm manila, a punched and ringed hole, bent a little, one corner dog-eared
    w_, h_ = 0.026, 0.046
    nx, ny = 6, 10
    V, UV = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = (i / nx - .5) * w_, -0.032 - (j / ny) * h_
            z = 0.0016 * math.sin(j / ny * 2.4) - 0.0009 * (i / nx - .5) ** 2 * 4
            if i == nx and j == ny:
                z += 0.004                                                # the dog-ear
            if j == 0 and i in (0, nx):
                y -= 0.006                                                # clipped top corners
            V.append(side * x + down * (-y) + nrm * z)
    F = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]
    card = _obj("loose_tag_card", np.array(V), F, M["manila"], o_str, sharp=None)
    so = card.modifiers.new("thickness", 'SOLIDIFY')
    so.thickness, so.offset = 0.0005, 0.0
    ey = _lathe([(0.0016, -0.0005), (0.0030, -0.0005), (0.0030, 0.0005), (0.0016, 0.0005)], 14)
    eye = _obj("loose_tag_eyelet", _xf(ey[0], down * 0.0365, nrm), ey[1], M["zinc"], o_str, sharp=30.0)
    out += [o_str, card, eye]
    try:
        from fitout import parts
        mk = parts.mark('legend', ["BLED", "14/10"], at=(0, 0, 0), normal=(0, 0, 1), cap_mm=4.2, ink=(.03, .03, .09), seed=SEED + 31, name=ID + "_loose_tag_words", collection=_COLL)
        for c_ in list(mk.users_collection):
            if c_ is not _COLL:
                c_.objects.unlink(mk)
        if mk.name not in _COLL.objects:
            _COLL.objects.link(mk)
        R = Matrix(np.stack([-side, -down, nrm], 1).tolist()).to_4x4() @ Matrix.Rotation(math.radians(-7.0), 4, 'Z')   # right, up, out: right-handed
        R.translation = Vector((down * 0.060 + nrm * 0.0024).tolist())
        mk.parent = o_str
        mk.matrix_parent_inverse = Matrix.Identity(4)
        mk.matrix_basis = R
        out.append(mk)
    except Exception as e:                                             # noqa
        print("WHEEL note: tag words not set (%s)" % e)
    return out


# ====================================================================================================================
# use: where the hands have been (the wear kit; each rigid group its own call)
# ====================================================================================================================
def _world(obj, p):
    return tuple(obj.matrix_world @ Vector([float(c) for c in p]))


def use_and_age(G, steer, col, lever, car):
    w = _wear()
    if w is None:
        return
    bpy.context.view_layer.update()

    def attempt(what, fn):
        try:
            fn()
        except Exception as e:                                         # noqa
            print("WHEEL note: %s left out (%s)" % (what, str(e)[:160]))

    rim = G["rim"]
    R = W.WHEEL_R

    places = []
    for c in (0.0, 180.0):
        for d in (-24, -12, 0, 12, 24):                              # the gloves cover about +-17 degrees; the shine ends just beyond them
            a0, a1 = math.radians(c + d - 8), math.radians(c + d + 8)
            places.append((_world(steer, (R * math.cos(a0), R * math.sin(a0), 0.004)), _world(steer, (R * math.cos(a1), R * math.sin(a1), 0.004)), 0.030))
    attempt("hand polish on the rim", lambda: w.touch([rim], places, 'hand', 0.9, seed=SEED))
    top = [(_world(steer, (R * math.cos(math.radians(a)), R * math.sin(math.radians(a)), 0.006)), 0.028) for a in (62, 118)]


    attempt("age of the wheel", lambda: w.age(G["wheel_metal"], years=7.0, care='working', seed=SEED, edge_mm=2.5, reach=.008, dust=.3, scratches=0.0))
    attempt("thumbs on the spokes", lambda: w.touch([G["spokes"]], [(_world(steer, (.135 * math.cos(math.radians(a)), .135 * math.sin(math.radians(a)), -0.008)), 0.028) for a in SPOKE_DEG[:2]], 'hand', 0.7, seed=SEED + 2))
    attempt("age of the column", lambda: w.age(G["column"], years=8.0, care='working', seed=SEED + 3, edge_mm=3.0, reach=.012))
    u, L = _lever_axis()
    if G["lever"]:
        attempt("age of the lever", lambda: w.age(G["lever"], years=7.0, care='working', seed=SEED + 4, edge_mm=2.0, reach=.008, dust=.15, scratches=.3))
    if G["lever_shaft"] is not None:
        attempt("hand on the lever's shaft", lambda: w.touch([G["lever_shaft"]], [(_world(lever, u * (L - 0.14)), _world(lever, u * (L - 0.06)), 0.022)], 'hand', 0.7, seed=SEED + 5))
    if G["fixed"]:
        attempt("age of the fixed parts", lambda: w.age(G["fixed"], years=8.0, care='working', seed=SEED + 6, floor=None, edge_mm=3.0, reach=.02, dust=.4, grime=.5))
    P, Gp = np.array(W.HANDBRAKE_PIVOT), np.array(W.HANDBRAKE_GRIP)
    if G["hb_grip"] is not None:
        attempt("hand on the handbrake", lambda: w.touch([G["hb_grip"]], [(_world(car, Gp - (Gp - P) * 0.1), _world(car, Gp + (Gp - P) * 0.1), 0.03)], 'hand', 0.6, seed=SEED + 7))
    attempt("thrift", lambda: w.thrift([o for k in ("wheel_metal", "column", "lever", "fixed") for o in G[k]] + [rim]))
    try:
        bad = w.too_big()
        if bad:
            print("WHEEL note: wear.too_big says", bad)
    except Exception as e:                                             # noqa
        print("WHEEL note: too_big not asked (%s)" % e)


def sweat_marks(mat):
    """dried sweat on the suede: a pale, wavy tide line across the tube at each end of the places the hands sit, and
    a faint bloom inside it.  Added in front of the material's colour, in the rim's own coordinates (the rim's
    origin is the wheel's centre, its XY plane the rim's), so it turns with the wheel."""
    if mat is None or not mat.use_nodes or mat.get("wheel_sweat"):
        return
    nt = mat.node_tree
    done = 0
    for b in [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']:
        sock = b.inputs["Base Color"]
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
        ax = nt.nodes.new("ShaderNodeMath")
        ax.operation = 'ABSOLUTE'
        nt.links.new(sep.outputs["X"], ax.inputs[0])
        at = nt.nodes.new("ShaderNodeMath")                            # 0 at 9 and 3 o'clock, +-pi/2 at 12 and 6
        at.operation = 'ARCTAN2'
        nt.links.new(sep.outputs["Y"], at.inputs[0])
        nt.links.new(ax.outputs[0], at.inputs[1])
        aa = nt.nodes.new("ShaderNodeMath")
        aa.operation = 'ABSOLUTE'
        nt.links.new(at.outputs[0], aa.inputs[0])
        no = nt.nodes.new("ShaderNodeTexNoise")
        no.inputs["Scale"].default_value = 120.0
        no.inputs["Detail"].default_value = 5.0
        nt.links.new(tc.outputs["Object"], no.inputs["Vector"])
        f = nt.nodes.new("ShaderNodeMath")                             # the angle, made wavy
        f.operation = 'MULTIPLY_ADD'
        f.inputs[1].default_value = 0.13
        nt.links.new(no.outputs["Fac"], f.inputs[0])
        nt.links.new(aa.outputs[0], f.inputs[2])
        ramp = nt.nodes.new("ShaderNodeValToRGB")                      # bloom inside, a thin line at the edge, nothing beyond
        e = ramp.color_ramp.elements
        e[0].position, e[0].color = 0.50, (0, 0, 0, 1)
        e[1].position, e[1].color = 0.74, (0, 0, 0, 1)
        for pos, v in ((0.60, 0.02), (0.66, 0.05), (0.682, 0.20), (0.70, 0.03)):
            el = e.new(pos)
            el.color = (v, v, v, 1)
        nt.links.new(f.outputs[0], ramp.inputs["Fac"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.inputs["B"].default_value = (0.22, 0.21, 0.195, 1.0)
        if sock.links:
            nt.links.new(sock.links[0].from_socket, mix.inputs["A"])
        else:
            mix.inputs["A"].default_value = sock.default_value
        big = nt.nodes.new("ShaderNodeTexNoise")                       # not the same at all four ends: one strong, one hardly there
        big.inputs["Scale"].default_value = 7.0
        big.inputs["Detail"].default_value = 1.0
        nt.links.new(tc.outputs["Object"], big.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.38, 0.62
        nt.links.new(big.outputs["Fac"], mr.inputs["Value"])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = 'MULTIPLY'
        nt.links.new(ramp.outputs["Color"], mul.inputs[0])
        nt.links.new(mr.outputs["Result"], mul.inputs[1])
        nt.links.new(mul.outputs[0], mix.inputs["Factor"])
        nt.links.new(mix.outputs["Result"], sock)
        done += 1
    mat["wheel_sweat"] = done


def _ribbon(P, w, nrm):
    """a flat ribbon along the points P: width w (one number or one per point), lying square to nrm"""
    P = np.asarray(P, float)
    w = np.full(len(P), w, float) if np.isscalar(w) else np.asarray(w, float)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1)[:, None], 1e-12)
    nrm = np.asarray(nrm, float)
    S = np.cross(np.broadcast_to(nrm, T.shape), T)
    S /= np.maximum(np.linalg.norm(S, axis=1)[:, None], 1e-12)
    V = np.empty((2 * len(P), 3))
    V[0::2], V[1::2] = P + S * (w[:, None] / 2), P - S * (w[:, None] / 2)
    return V, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(P) - 1)]


def shroud_dress(M, col, z0, zz):
    """the ribbed sleeve on the column: dirt that lies in its folds, and a worm-drive clip at each end (each turned
    its own way, one with its tail left long)"""
    rng = random.Random(SEED + 21)
    out, dirt = [], []
    nz = len(zz)
    for i in range(0, nz, 4):                                          # the folds' valleys
        r = 0.0335 + 0.004 * (i / nz) + 0.00035
        ph, amp = rng.uniform(0, 6.28), rng.uniform(.4, 1.0)
        wd = 0.0011 * amp + 0.0004
        rg = _lathe([(r + 0.0002, zz[i] + wd), (r, zz[i]), (r + 0.0002, zz[i] - wd)], 40,
                    shape=lambda k, th, p0=ph: 1.0 + (0.012 * np.sin(th * 3 + p0)) * (1 if k != 1 else 0))
        dirt.append(rg)
    out.append(_obj("shroud_fold_dirt", *_join(dirt), M["grime"], col, sharp=None))
    clips = []
    for zc_, r, a_deg, tail in ((z0 - 0.0040, 0.0342, 62.0, 0.012), (zz[-1] - 0.0015, 0.0382, 118.0, 0.026)):
        band = _lathe([(r, zc_ + 0.0045), (r + 0.0007, zc_ + 0.0045), (r + 0.0007, zc_ - 0.0045), (r, zc_ - 0.0045)], 56)
        clips.append(band)
        a = math.radians(a_deg)
        er, et = np.array((math.cos(a), math.sin(a), 0.0)), np.array((-math.sin(a), math.cos(a), 0.0))
        Vb, Fb = _boxvf((0.0075, 0.013, 0.0085))                       # the worm's housing
        clips.append((_xf(Vb, er * (r + 0.0042) + np.array((0, 0, zc_)), (0, 0, 1), er), Fb))
        sc = _lathe([(0.0, -0.011), (0.0030, -0.011), (0.0030, -0.0065), (0.0040, -0.0065), (0.0040, -0.0105 + 0.0075), (0.0, -0.0105 + 0.0075)], 12, hexes=(3, 4))
        clips.append((_xf(sc[0], er * (r + 0.0042) + np.array((0, 0, zc_)), et, er), sc[1]))
        # the band's free tail, standing a little off the sleeve
        tp = [np.array((math.cos(a + u), math.sin(a + u), 0.0)) * (r + 0.0012 + 0.0025 * (u * r / tail) ** 2) + np.array((0, 0, zc_)) for u in np.linspace(0.006 / r, (0.006 + tail) / r, 9)]
        Vt, Ft = _ribbon(np.array(tp), 0.0078, (0, 0, 1))
        Vt = np.array([v if k % 2 == 0 else v for k, v in enumerate(Vt)])
        clips.append((Vt, Ft))
    o = _obj("shroud_clips", *_join(clips), M["clamp"], col, sharp=30.0)
    so = o.modifiers.new("thickness", 'SOLIDIFY')                      # (the tail is one sheet: 0.6 mm)
    so.thickness = 0.0006
    out.append(o)
    return out


def hub_round2(M, steer):
    """what a used hub plate shows when the light comes over it: the lip of the centre recess rubbed bare in arcs,
    a dozen hairlines from tools and rings, and the anodising gone from the spokes' edges where the thumbs rest and
    where the wheel has been stood on a bench"""
    rng = random.Random(SEED + 22)
    zt = -DISH + PLATE_T / 2
    out, lip = [], []
    for a0, a1 in ((0.35, 1.75), (2.2, 2.9), (3.6, 4.5), (5.3, 5.9)):   # broken: bright along the upper right, less elsewhere
        th = np.linspace(a0, a1, int((a1 - a0) * 22) + 3)
        f = np.sin(np.linspace(0, math.pi, len(th))) ** .5
        V = []
        for t_, k in zip(th, f):
            c, s_ = math.cos(t_), math.sin(t_)
            V += [((HUB_HOLE_R - 0.0001) * c, (HUB_HOLE_R - 0.0001) * s_, zt - 0.00055 * k - 0.00005), ((HUB_HOLE_R + 0.00015 + 0.00055 * k) * c, (HUB_HOLE_R + 0.00015 + 0.00055 * k) * s_, zt + 0.00006)]
        lip.append((np.array(V), [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(th) - 1)]))
    out.append(_obj("hub_lip_bare", *_join(lip), M["edge_bare"], steer, sharp=None))
    hair = []
    for k in range(11):
        a, rad = rng.uniform(0, 6.28), rng.uniform(0.024, 0.050)
        p = np.array((rad * math.cos(a), rad * math.sin(a), zt + 0.00005))
        d = a + math.pi / 2 + rng.uniform(-.9, .9)
        L, bend = rng.uniform(0.006, 0.021), rng.uniform(-.5, .5)
        pts = []
        for u in np.linspace(-.5, .5, 9):
            q = p + np.array((math.cos(d + bend * u), math.sin(d + bend * u), 0.0)) * (L * u)
            rq = math.hypot(q[0], q[1])
            if HUB_HOLE_R + 0.001 < rq < HUB_R - 0.0015:
                pts.append(q)
        if len(pts) >= 4:
            w = rng.uniform(0.00018, 0.00034) * np.sin(np.linspace(0.25, math.pi - 0.1, len(pts))) ** .7
            hair.append(_ribbon(np.array(pts), w, (0, 0, 1)))
    out.append(_obj("hub_hairlines", *_join(hair), M["hairline"], steer, smooth=False))
    _R2["hairlines"] = len(hair)
    # the spokes' edges: runs of bare metal on the rounded edge, about a third of its length
    runs = []
    for a_deg in SPOKE_DEG:
        a = math.radians(a_deg)
        er, et = np.array((math.cos(a), math.sin(a), 0.0)), np.array((-math.sin(a), math.cos(a), 0.0))
        for sw in (1, -1):
            x = 0.060 + rng.uniform(0, 0.02)
            while x < W.WHEEL_R - 0.020:
                L = rng.uniform(0.008, 0.024)
                rho = np.linspace(x, min(x + L, W.WHEEL_R - 0.018), 9)
                wv = 0.0150 + 0.011 * np.exp(-(rho - 0.046) / 0.028) + 0.004 * np.exp(-(W.WHEEL_R - rho) / 0.012)
                k = np.sin(np.linspace(0, math.pi, len(rho))) ** .6          # ragged: thin at both ends
                V = []
                for r_, w_, k_ in zip(rho, wv, k):
                    c = er * r_ + np.array((0, 0, float(_dish_z(r_))))
                    A = c + et * (sw * (w_ - 0.00014 - 0.00036 * k_)) + np.array((0, 0, PLATE_T / 2 - 0.00014 + 0.00036 * k_))
                    B = c + et * (sw * (w_ - 0.00014 + 0.00036 * k_)) + np.array((0, 0, PLATE_T / 2 - 0.00014 - 0.00036 * k_))
                    V += [A, B]
                F = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(rho) - 1)]
                runs.append((np.array(V), F if sw > 0 else [f[::-1] for f in F]))
                x += L + rng.uniform(0.012, 0.050)
    out.append(_obj("spoke_edge_bare", *_join(runs), M["edge_bare"], steer, sharp=None))
    _R2["edge_runs"] = len(runs)


    fl = []
    for k in range(70):
        a, rad = rng.uniform(0, 6.28), HUB_HOLE_R + 0.002 + (HUB_R + 0.03 - HUB_HOLE_R) * rng.random() ** .8
        if math.sin(a) > 0.2 and rng.random() < .55:
            continue                                                   # fewer on the upper half
        p = np.array((rad * math.cos(a), rad * math.sin(a)))
        on_hub = rad < HUB_R - 0.001
        if not on_hub:                                                 # beyond the disc: only where a spoke is
            ok = False
            for a_deg in SPOKE_DEG:
                aa = math.radians(a_deg)
                lat = -p[0] * math.sin(aa) + p[1] * math.cos(aa)
                if p[0] * math.cos(aa) + p[1] * math.sin(aa) > 0 and abs(lat) < 0.013:
                    ok = True
            if not ok:
                continue
        z = float(_dish_z(rad)) + PLATE_T / 2 + 0.00005
        r0 = rng.uniform(0.00022, 0.00075) * (1.6 if k % 17 == 0 else 1.0)
        n_ = 7
        ang0 = rng.uniform(0, 6.28)
        ring = [(p[0] + r0 * rng.uniform(.6, 1.15) * math.cos(ang0 + 2 * math.pi * i / n_), p[1] + r0 * rng.uniform(.6, 1.15) * math.sin(ang0 + 2 * math.pi * i / n_) * rng.uniform(.6, 1.0), z) for i in range(n_)]
        fl.append((np.array(ring), [tuple(range(n_))]))
    _R2["flecks"] = len(fl)
    if fl:
        out.append(_obj("hub_flecks", *_join(fl), M["fleck"], steer, smooth=False))
    return out


def plate_marks(M, steer):
    """on each shift plate (children of the plate itself: they are pulled with it): four fine scratches across the
    face the driver sees, the carbon rubbed pale and matt along the outer edge where the glove passes, and the two
    screws that hold the blade to its hinge.  Nothing here changes the plate's own mesh, its place or its travel."""
    rng = random.Random(SEED + 23)
    P = PADDLE
    hx, (y0, y1), th = P["hinge_x"], P["hinge_y"], P["thick"]
    hy = (y0 + y1) / 2.0
    zf = th / 2.0 + 0.00004
    out = []
    for side, sx in (("L", -1.0), ("R", 1.0)):
        plate = bpy.data.objects.get(ID + "_paddle_" + side)
        if plate is None:
            continue
        seen = np.asarray(P["seen"], float) * np.array((-sx, 1.0)) - np.array((sx * hx, hy))      # in the plate's own frame
        cen = seen.mean(axis=0)
        sc = []
        for k in range(4):
            wts = np.array([rng.uniform(.2, 1.0) for _ in seen])
            p = (seen * wts[:, None]).sum(0) / wts.sum()
            d = rng.uniform(-.7, .7) + (0.0 if k % 2 else 1.2)
            L, bend = rng.uniform(0.010, 0.030), rng.uniform(-.4, .4)
            pts = []
            for u in np.linspace(-.5, .5, 9):
                q = p + np.array((math.cos(d + bend * u), math.sin(d + bend * u))) * (L * u)
                q = cen + (q - cen) * 0.86
                inside = all(np.cross(b - a, q - a) * np.cross(b - a, cen - a) > 0 for a, b in zip(seen, np.roll(seen, -1, axis=0)))
                if inside:
                    pts.append((q[0], q[1], zf))
            if len(pts) >= 4:
                w = rng.uniform(0.00026, 0.00044) * np.sin(np.linspace(0.3, math.pi - 0.15, len(pts))) ** .7
                sc.append(_ribbon(np.array(pts), w, (0, 0, 1)))
        _R2["plate_scratches"] = _R2.get("plate_scratches", 0) + len(sc)
        if sc:
            out.append(_obj("plate_scratches_" + side, *_join(sc), M["paddle_scratch"], plate, smooth=False))
        # the worn band: along the outer edge (the last three corners of `seen`), ragged, widest at the upper corner
        edge = [seen[2] + (seen[1] - seen[2]) * 0.22, seen[2], seen[3], seen[4], seen[4] + (seen[0] - seen[4]) * 0.10]
        E = _smooth([cen + (np.asarray(e) - cen) * 0.955 for e in edge], 7)
        n = len(E)
        w = (0.0009 + 0.0016 * np.exp(-((np.linspace(0, 1, n) - 0.36) / 0.22) ** 2)) * np.sin(np.linspace(0.12, math.pi - 0.12, n)) ** .5
        w = w * (1.0 + 0.25 * np.sin(np.linspace(0, 23.0, n) + rng.uniform(0, 6)))
        V, F = _ribbon(np.column_stack([E, np.full(n, zf - 0.00001)]), w, (0, 0, 1))
        out.append(_obj("plate_worn_" + side, V, F, M["paddle_worn"], plate, sharp=None))
        # two button-head screws through the blade into its hinge leaf
        scr = []
        for j, yy in enumerate((-0.0135, 0.0125)):
            hd = _lathe([(0.0030, th / 2.0), (0.0029, th / 2.0 + 0.0009), (0.0021, th / 2.0 + 0.0014), (0.0012, th / 2.0 + 0.0014), (0.0012, th / 2.0 + 0.0006), (0.0, th / 2.0 + 0.0006)], 14, hexes=(3, 4))
            turn = rng.uniform(0, 1.0)
            scr.append((_xf(hd[0], (-sx * 0.0052 + sx * 0.0004 * j, yy, 0.0), (0, 0, 1), (math.cos(turn), math.sin(turn), 0)), hd[1]))
        out.append(_obj("plate_screws_" + side, *_join(scr), M["bolt"], plate, sharp=30.0))
    return out


def suede_round2(mat):
    """the suede as the photographs show it, on top of the kit's pile: the nap stands in patches (pale and bright at a
    grazing angle, nearly black seen square on), it is pressed flat, a little paler and half as rough where the two
    hands hold (9:50 and 2:10, 12 cm each, ragged ends: the shine shows above and below the gloves), and it has gone
    grey along the outside of the top arc where the palms slide when the wheel is fed through.  In the rim's own
    coordinates, so it turns with the wheel."""
    if mat is None or not mat.use_nodes or mat.get("wheel_round2"):
        return
    nt = mat.node_tree
    L = nt.links
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs["Vector"])

    def math_(op, a=None, b=None, c=None):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    def noise(scale, detail=3.0, rough=.55):
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, rough
        L.new(tc.outputs["Object"], n.inputs["Vector"])
        return n.outputs["Fac"]

    def ramp(v, lo, hi, a=0.0, b=1.0, smooth=True):
        n = nt.nodes.new("ShaderNodeMapRange")
        n.interpolation_type = 'SMOOTHSTEP' if smooth else 'LINEAR'
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
        n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = a, b
        L.new(v, n.inputs["Value"])
        return n

    ang = math_('ARCTAN2', sep.outputs["Y"], math_('ABSOLUTE', sep.outputs["X"]))            # 0 at 9 and 3, pi/2 at 12
    mid = noise(34.0, 4.0)


    off = math_('SUBTRACT', ang, math.radians(25.0))
    d = math_('MULTIPLY_ADD', mid, 0.22, math_('ADD', math_('MULTIPLY', math_('MAXIMUM', off, 0.0), 0.65), math_('MAXIMUM', math_('MULTIPLY', off, -1.0), 0.0)))
    grip = ramp(d, 0.42, 0.60, 1.0, 0.0).outputs["Result"]                                    # 1 where the hands hold
    patch = ramp(noise(21.0, 5.0, .62), 0.36, 0.66).outputs["Result"]                         # where the nap still stands
    top = ramp(math_('MULTIPLY_ADD', mid, 0.25, ang), 0.95, 1.35).outputs["Result"]           # the top arc
    rad = math_('SQRT', math_('ADD', math_('POWER', sep.outputs["X"], 2.0), math_('POWER', sep.outputs["Y"], 2.0)))
    outside = ramp(rad, W.WHEEL_R - 0.004, W.WHEEL_R + W.WHEEL_TUBE, 0.0, 1.0).outputs["Result"]
    slide = math_('MULTIPLY', math_('MULTIPLY', top, outside), ramp(noise(60.0, 4.0), 0.30, 0.62).outputs["Result"])
    nograb = math_('SUBTRACT', 1.0, grip)
    outer = ramp(rad, W.WHEEL_R - 0.009, W.WHEEL_R + 0.010, 0.0, 1.0).outputs["Result"]      # the half of the tube that looks outward
    stand = math_('MULTIPLY', patch, ramp(outer, 0.0, 1.0, 0.30, 1.0, smooth=False).outputs["Result"])   # the nap stands mostly there
    stand = math_('MULTIPLY', stand, ramp(noise(560.0, 2.0, .6), 0.28, 0.72, 0.45, 1.25).outputs["Result"])   # ... in tufts of a millimetre or two, not as a cloud
    tint = nt.nodes.new("ShaderNodeMix")
    tint.data_type = 'RGBA'
    tint.inputs["A"].default_value, tint.inputs["B"].default_value = (0.46, 0.43, 0.39, 1.0), (0.33, 0.35, 0.40, 1.0)
    L.new(ramp(noise(13.0, 2.0), 0.35, 0.65).outputs["Result"], tint.inputs["Factor"])
    done = 0
    for b in [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']:
        # colour: darker where the nap lies, paler where it stands; grey where the palms slide; 15 % lighter and even in the grip
        col = b.inputs["Base Color"]
        m1 = nt.nodes.new("ShaderNodeMix")
        m1.data_type, m1.blend_type = 'RGBA', 'MULTIPLY'
        m1.inputs["B"].default_value = (0.36, 0.36, 0.38, 1.0)
        L.new(math_('MULTIPLY', math_('SUBTRACT', 1.0, math_('MULTIPLY', stand, 0.8)), ramp(grip, 0.0, 1.0, 1.0, 0.35, smooth=False).outputs["Result"]), m1.inputs["Factor"])
        if col.links:
            L.new(col.links[0].from_socket, m1.inputs["A"])
        else:
            m1.inputs["A"].default_value = col.default_value
        m2 = nt.nodes.new("ShaderNodeMix")
        m2.data_type = 'RGBA'
        m2.inputs["B"].default_value = (0.105, 0.102, 0.098, 1.0)
        L.new(math_('MAXIMUM', math_('MULTIPLY', slide, 0.55), math_('MULTIPLY', grip, 0.24)), m2.inputs["Factor"])
        L.new(m1.outputs["Result"], m2.inputs["A"])
        L.new(m2.outputs["Result"], col)
        # roughness: 40 % down in the grip
        ro = b.inputs["Roughness"]
        k = ramp(grip, 0.0, 1.0, 1.0, 0.52, smooth=False).outputs["Result"]
        L.new(math_('MULTIPLY', ro.links[0].from_socket if ro.links else float(ro.default_value), k), ro)
        # the nap's sheen: strong where it stands, gone where it is pressed flat; a harder glint from the polished skin
        sh = b.inputs["Sheen Weight"]
        L.new(math_('MULTIPLY', ramp(stand, 0.0, 1.0, 0.07, 1.0, smooth=False).outputs["Result"], ramp(grip, 0.0, 1.0, 1.0, 0.10, smooth=False).outputs["Result"]), sh)
        b.inputs["Sheen Roughness"].default_value = 0.30
        L.new(tint.outputs["Result"], b.inputs["Sheen Tint"])
        L.new(ramp(grip, 0.0, 1.0, float(b.inputs["Specular IOR Level"].default_value), 0.55, smooth=False).outputs["Result"], b.inputs["Specular IOR Level"])
        done += 1
    mat["wheel_round2"] = done


# ====================================================================================================================
# tree stands: what the film's frame at 1:1 still gave away (the pale zigzag of thread, a recess that looked
# turned yesterday, plates of one black, a tape band that looked painted on) and one loose thing that moves
# ====================================================================================================================
HUB_CAP_DEEP = 0.0022                   # the cap's face lies this far under the hub plate's face


def pod_scratches(M, steer):
    """round the two switch plates the anodising is scratched: a watch strap, a ring, the screwdriver that changed
    a cap.  Twelve fine curved lines on the side spokes' faces, inward and outward of each pod, none parallel."""
    rng = random.Random(SEED + 46)
    sc = []
    for a_deg in SPOKE_DEG[:2]:
        for q in range(6):
            rho = rng.uniform(0.066, 0.086) if q < 4 else rng.uniform(0.126, 0.146)
            lat = rng.uniform(-0.010, 0.010)
            d, bend, Ls = rng.uniform(0, 3.14), rng.uniform(-.9, .9), rng.uniform(0.005, 0.014)
            pts = []
            for u in np.linspace(-.5, .5, 9):
                r_ = rho + math.cos(d + bend * u) * Ls * u
                l_ = lat + math.sin(d + bend * u) * Ls * u
                if abs(l_) > 0.0125 or not (0.060 < r_ < 0.088 or 0.1245 < r_ < 0.150):
                    continue
                o, s_, t, n = spoke_frame(a_deg, r_)
                pts.append(o + t * l_ + n * 0.00005)
            if len(pts) >= 4:
                wd = rng.uniform(0.00020, 0.00034) * np.sin(np.linspace(0.3, math.pi - 0.2, len(pts))) ** .7
                o, s_, t, n = spoke_frame(a_deg, rho)
                sc.append(_ribbon(np.array(pts), wd, n))
    _R2["pod scratches"] = len(sc)
    return [_obj("pod_scratches", *_join(sc), M["pod_scratch"], steer, smooth=False)] if sc else []


def recess_dust(M, steer):
    """the hub's recess as a cloth leaves it: pale road dust settled in the corner no cloth reaches, most of it on
    the side that is down when the car stands (6 o'clock), crumbs of dried mud, and a few fibres of glove lint
    caught on the circlip.  Black grime on black anodising was there and was not seen."""
    rng = random.Random(SEED + 41)
    zt = -DISH + PLATE_T / 2
    zf = zt - HUB_CAP_DEEP                                             # (the dust lies on the cap that closes the recess)
    out = []
    # the cap: a black plastic disc pressed into the recess 2.2 mm under the plate's face, a 1.2 mm gap round it,
    # two pry notches' worth of scuffing, and an arrow drawn with a silver marker to the wheel's top (rubbed half away)
    rc = HUB_HOLE_R - 0.0012
    cap = _lathe([(rc - 0.0008, zf - 0.0030), (rc, zf - 0.0030), (rc, zf - 0.0005), (rc - 0.0005, zf), (0.0052, zf), (0.0046, zf - 0.0005), (0.0, zf - 0.0005)], 64)
    out.append(_obj("hub_cap", *cap, M["abs"], steer, sharp=40.0))
    tilt = math.radians(-5.0)
    ca, sa = math.cos(tilt), math.sin(tilt)
    strokes = []
    for (x0, y0), (x1, y1), bend in (((0.0004, -0.0125), (-0.0002, 0.0128), 0.0006), ((-0.0002, 0.0128), (-0.0042, 0.0082), -0.0003), ((-0.0002, 0.0128), (0.0037, 0.0087), 0.0004)):
        pts = []
        for u in np.linspace(0, 1, 9):
            x = x0 + (x1 - x0) * u + bend * math.sin(u * math.pi)
            y = y0 + (y1 - y0) * u
            if math.hypot(x, y) < 0.0058:                              # (not across the centre dimple)
                continue
            pts.append((x * ca - y * sa, x * sa + y * ca, zf + 0.00004))
        if len(pts) >= 3:
            wd = 0.0010 * (0.75 + 0.25 * np.sin(np.linspace(0.4, 2.6, len(pts))))
            strokes.append(_ribbon(np.array(pts), wd, (0, 0, 1)))
    out.append(_obj("hub_cap_arrow", *_join(strokes), M["marker"], steer, smooth=False))
    # 1. the dust: a ragged crescent on the floor, 215..325 deg and a thin second one opposite; it climbs the wall a little
    cres = []
    for a0, a1, wmax, climb in ((3.55, 5.95, 0.0058, 0.0030), (0.9, 2.1, 0.0026, 0.0010)):
        th = np.linspace(a0, a1, int((a1 - a0) * 60) + 3)
        k = np.sin(np.linspace(0, math.pi, len(th))) ** .55
        V = []
        for i, (t_, k_) in enumerate(zip(th, k)):
            rag = 1.0 + 0.22 * math.sin(t_ * 2.9 + a0) + 0.14 * math.sin(t_ * 7.1 + 1.0)
            r_in = (HUB_HOLE_R - 0.0007) - wmax * k_ * rag
            c, s_ = math.cos(t_), math.sin(t_)
            V += [(r_in * c, r_in * s_, zf + 0.00012),
                  ((HUB_HOLE_R - 0.0007) * c, (HUB_HOLE_R - 0.0007) * s_, zf + 0.00030),
                  ((HUB_HOLE_R - 0.00058) * c, (HUB_HOLE_R - 0.00058) * s_, zf + 0.0003 + climb * k_ * (0.7 + 0.3 * math.sin(t_ * 4.7)))]
        F = [(3 * i + j, 3 * i + 3 + j, 3 * i + 4 + j, 3 * i + 1 + j) for i in range(len(th) - 1) for j in range(2)]
        cres.append((np.array(V), F))
    # ... and on the boss's flat top, which the lens sees whole: a ragged crescent against the circlip, widest low,
    # never the full width of the ring (three full sectors read as a painted sign)
    for a0, a1, wmax in (() if HUB_CAP_DEEP < 0.004 else ((3.25, 6.05, 0.0031), (0.95, 1.75, 0.0013))):      # (only for an open recess)
        th = np.linspace(a0, a1, int((a1 - a0) * 60) + 3)
        k = np.sin(np.linspace(0, math.pi, len(th))) ** 1.3
        V = []
        p1, p2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
        for i, (t_, k_) in enumerate(zip(th, k)):
            rag = 1.0 + 0.34 * math.sin(t_ * 2.3 + p1) + 0.20 * math.sin(t_ * 5.9 + p2)       # slow and unequal: no teeth
            r_a = 0.0097 - max(0.0002, wmax * k_ * rag)
            c, s_ = math.cos(t_), math.sin(t_)
            V += [(r_a * c, r_a * s_, zt - 0.0046 + 0.00010), (0.0097 * c, 0.0097 * s_, zt - 0.0046 + 0.00016)]
        cres.append((np.array(V), [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(th) - 1)]))
    out.append(_obj("recess_dust", *_join(cres), M["dust"], steer, sharp=None))
    # 2. crumbs: dried mud that fell off a glove, lying on the floor and on the boss; most of them low
    cr = []
    for k in range(46):
        a = rng.gauss(4.71, 1.1) if rng.random() < .7 else rng.uniform(0, 6.28)
        on_boss = rng.random() < .22
        rad = rng.uniform(0.0050, 0.0094) if on_boss else rng.uniform(0.0135, 0.0196)
        z0 = zf
        r0 = rng.uniform(0.00020, 0.00058) * (1.9 if k % 13 == 0 else 1.0)
        V, F = _lathe([(0.0, 0.0), (r0, 0.0), (r0 * .85, r0 * .55), (r0 * .35, r0 * .9), (0.0, r0 * .95)], 6)
        V = V * np.array((1.0, rng.uniform(.55, 1.0), rng.uniform(.5, 1.0)))
        cr.append((_xf(V, (rad * math.cos(a), rad * math.sin(a), z0), (rng.uniform(-.25, .25), rng.uniform(-.25, .25), 1.0)), F))
    out.append(_obj("recess_crumbs", *_join(cr), M["fleck"], steer, sharp=None))
    # 3. lint: five pale fibres, curled, caught on the circlip groove and in the corner
    li = []
    for k in range(5):
        a = rng.uniform(0, 6.28)
        rad = (0.0102, 0.0195, 0.0102, 0.0150, 0.0190)[k]
        p0 = np.array((rad * math.cos(a), rad * math.sin(a), zf + 0.0002))
        d = a + rng.uniform(1.0, 2.2)
        Lf, cu = rng.uniform(0.005, 0.011), rng.uniform(-2.4, 2.4)
        pts = [p0 + np.array((math.cos(d + cu * u), math.sin(d + cu * u), 0.0)) * (Lf * u) + np.array((0, 0, 1.0)) * (0.0022 * math.sin(u * math.pi) * rng.uniform(.5, 1.0)) for u in np.linspace(0, 1, 10)]
        li.append(_tube(np.array(pts), 0.00016, 4, cap=False))
    out.append(_obj("recess_lint", *_join(li), M["lint"], steer, sharp=None))
    _R2["recess crumbs"], _R2["recess lint fibres"], _R2["recess dust crescents"] = len(cr), len(li), len(cres)
    return out


def spoke_fixings(M, steer):
    """where each spoke runs into the rim the cover is closed over it and held by two small dome rivets (the
    photographed wheels show them as two pale dots at each spoke's end).  Not in a row: each pair sits a little
    askew, one rivet of the six was replaced by a pan-head screw, one has lost its plating."""
    rng = random.Random(SEED + 43)
    riv, odd, dirt = [], [], []
    for q, a_deg in enumerate(SPOKE_DEG):
        skew = rng.uniform(-0.0012, 0.0012)
        for j, sw in enumerate((-1.0, 1.0)):
            rho = W.WHEEL_R - W.WHEEL_TUBE - 0.0085 + sw * skew + rng.uniform(-0.0006, 0.0006)
            o, s_, t, n = spoke_frame(a_deg, rho)
            c = o + t * (sw * (0.0078 + rng.uniform(-0.0007, 0.0007)))
            if q == 2 and j == 0:                                      # the replaced one: a pan-head screw, slot turned anyhow
                hd = _lathe([(0.0021, 0.0), (0.0021, 0.0007), (0.0016, 0.0011), (0.0, 0.0011)], 12)
                odd.append((_xf(hd[0], c, n), hd[1]))
                sl = _boxvf((0.0036, 0.00045, 0.0003), (0, 0, 0.00115))
                a_ = rng.uniform(0, 3.14)
                odd.append((_xf(sl[0], c, n, t * math.cos(a_) + s_ * math.sin(a_)), sl[1]))
            else:
                r0 = 0.00165 + rng.uniform(-0.00012, 0.00012)
                hd = _lathe([(r0, 0.0), (r0 * .92, r0 * .30), (r0 * .62, r0 * .52), (0.0, r0 * .60)], 12)
                riv.append((_xf(hd[0], c, n), hd[1]))
            rg = _lathe([(0.0019, 0.00035), (0.0024, 0.00012), (0.0031, 0.00004)], 12, shape=lambda kk, th, p0=rng.uniform(0, 6.28): 1.0 + 0.14 * kk * np.sin(th * 3 + p0))
            dirt.append((_xf(rg[0], c, n), rg[1]))
    out = [_obj("spoke_rivets", *_join(riv[:-1]), M["bolt_face"], steer, sharp=35.0),
           _obj("spoke_rivet_dull", *riv[-1], M["scratch_dull"], steer, sharp=35.0),
           _obj("spoke_rivet_replaced", *_join(odd), M["bolt_zinc_y"], steer, sharp=35.0),
           _obj("spoke_rivet_grime", *_join(dirt), M["grime"], steer, sharp=None)]
    _R2["spoke rivets"] = len(riv) + 1
    return out


def plate_dust(M, steer):
    """the face of each shift plate that looks at the driver is never wiped (a hand does not get behind the rim with
    a cloth): flecks of dried road dirt and dust lie on it.  Children of the plate, on its near face only (the
    finger lands on the far face); nothing of the plate itself is changed."""
    rng = random.Random(SEED + 44)
    P = PADDLE
    hx, (y0, y1), th = P["hinge_x"], P["hinge_y"], P["thick"]
    hy = (y0 + y1) / 2.0
    zf = th / 2.0 + 0.00005
    out, n_all = [], 0
    for side, sx in (("L", -1.0), ("R", 1.0)):
        plate = bpy.data.objects.get(ID + "_paddle_" + side)
        if plate is None:
            continue
        seen = np.asarray(P["seen"], float) * np.array((-sx, 1.0)) - np.array((sx * hx, hy))
        cen = seen.mean(axis=0)
        fl = []
        for k in range(34):
            wts = np.array([rng.uniform(.05, 1.0) ** 1.5 for _ in seen])
            q = (seen * wts[:, None]).sum(0) / wts.sum()
            q = cen + (q - cen) * 0.93
            if rng.random() < .45:                                     # more of it low on the plate, where it slides to
                q[1] -= abs(rng.gauss(0, 0.010))
            if not all(np.cross(b - a, q - a) * np.cross(b - a, cen - a) > 0 for a, b in zip(seen, np.roll(seen, -1, axis=0))):
                continue
            r0 = rng.uniform(0.00020, 0.00060) * (1.8 if k % 11 == 0 else 1.0)
            a0 = rng.uniform(0, 6.28)
            ring = [(q[0] + r0 * rng.uniform(.6, 1.15) * math.cos(a0 + 2 * math.pi * i / 7), q[1] + r0 * rng.uniform(.5, 1.0) * math.sin(a0 + 2 * math.pi * i / 7), zf) for i in range(7)]
            fl.append((np.array(ring), [tuple(range(7))]))
        if fl:
            out.append(_obj("plate_dust_" + side, *_join(fl), M["fleck"], plate, smooth=False))
            n_all += len(fl)
    _R2["plate dust flecks"] = n_all
    return out


def bracket_screws(M, steer):
    """the arms that carry the plates are bolted, not grown: a socket-head screw where each arm leaves the ring
    behind the hub and one half-way up it, each turned its own way; one of the four is a yellow-passivated screw
    from the spares box.  On the arms' faces towards the driver, between the spokes."""
    rng = random.Random(SEED + 45)
    P = PADDLE
    hx, (y0, y1), th = P["hinge_x"], P["hinge_y"], P["thick"]
    hy, hz = (y0 + y1) / 2.0, P["z_near"] - th / 2.0
    zr0 = -DISH - PLATE_T / 2 - 0.0010
    zm = zr0 - 0.002
    black, zinc = [], []
    k = 0
    for sx in (-1.0, 1.0):
        e = np.array((sx * hx, hy, 0.0))
        e /= np.linalg.norm(e)
        et = np.array((-e[1], e[0], 0.0))
        a, b = e * 0.070 + np.array((0, 0, zm)), e * 0.088 + np.array((0, 0, hz - 0.0095))
        n2 = np.cross(b - a, et)
        n2 /= np.linalg.norm(n2)
        if n2[2] < 0:
            n2 = -n2
        for c, n in ((e * (0.0635 + rng.uniform(-.001, .001)) + et * rng.uniform(-.0012, .0012) + np.array((0, 0, zm + 0.002)), np.array((0.0, 0.0, 1.0))),
                     ((a + b) / 2 + et * rng.uniform(-.0015, .0015) + n2 * 0.002, n2)):
            hd = _lathe([(0.0027, 0.0), (0.0027, 0.0021), (0.0023, 0.0025), (0.0014, 0.0025), (0.0014, 0.0011), (0.0, 0.0011)], 14, hexes=(3, 4))
            tn = rng.uniform(0, 1.0)
            xa = et * math.cos(tn) + np.cross(n, et) * math.sin(tn)
            (zinc if k == 2 else black).append((_xf(hd[0], c, n, xa), hd[1]))
            k += 1
    out = [_obj("paddle_bracket_screws", *_join(black), M["bolt"], steer, sharp=30.0)]
    if zinc:
        out.append(_obj("paddle_bracket_screw_zinc", *_join(zinc), M["bolt_zinc_y"], steer, sharp=30.0))    # (yellow passivated: bright zinc read as a white dot beside the hub)
    _R2["bracket screws"] = k
    return out


def plate_gloss_round2(mat):
    """the black anodising of the hub plate and spokes is not one gloss: thumbs and the heel of a glove have left
    greasy smears (smoother, a shade darker), dust lies in between (rougher, a shade paler).  Laid over the kit's
    material in the wheel's own coordinates; the smears are stretched along the way a hand wipes across the hub."""
    if mat is None or not mat.use_nodes or mat.get("wheel_gloss2"):
        return
    nt = mat.node_tree
    L = nt.links
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 2.6, 1.0)
    mp.inputs["Rotation"].default_value = (0.0, 0.0, 0.5)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    no = nt.nodes.new("ShaderNodeTexNoise")
    no.inputs["Scale"].default_value, no.inputs["Detail"].default_value, no.inputs["Roughness"].default_value = 26.0, 3.0, .55
    no.inputs["Distortion"].default_value = 1.2
    L.new(mp.outputs["Vector"], no.inputs["Vector"])
    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value, fine.inputs["Detail"].default_value = 420.0, 2.0
    L.new(tc.outputs["Object"], fine.inputs["Vector"])

    def mrange(v, lo, hi, a, b):
        n = nt.nodes.new("ShaderNodeMapRange")
        n.interpolation_type = 'SMOOTHSTEP'
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
        n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = a, b
        L.new(v, n.inputs["Value"])
        return n.outputs["Result"]

    def math_(op, a, b):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    smear = mrange(no.outputs["Fac"], 0.40, 0.62, 0.0, 1.0)             # 1 where a greasy hand went
    kr = math_('MULTIPLY', mrange(smear, 0.0, 1.0, 1.12, 0.74), mrange(fine.outputs["Fac"], 0.3, 0.7, 0.94, 1.06))
    kc = mrange(smear, 0.0, 1.0, 1.22, 0.82)
    done = 0
    for b in [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']:
        ro = b.inputs["Roughness"]
        L.new(math_('MULTIPLY', ro.links[0].from_socket if ro.links else float(ro.default_value), kr), ro)
        col = b.inputs["Base Color"]
        m1 = nt.nodes.new("ShaderNodeMix")
        m1.data_type, m1.blend_type = 'RGBA', 'MULTIPLY'
        m1.inputs["Factor"].default_value = 1.0
        if col.links:
            L.new(col.links[0].from_socket, m1.inputs["A"])
        else:
            m1.inputs["A"].default_value = col.default_value
        cc = nt.nodes.new("ShaderNodeCombineColor")
        for i in range(3):
            L.new(kc, cc.inputs[i])
        L.new(cc.outputs["Color"], m1.inputs["B"])
        L.new(m1.outputs["Result"], col)
        done += 1
    mat["wheel_gloss2"] = done


# ====================================================================================================================
def build():
    global _COLL
    sc = bpy.context.scene
    _COLL = bpy.data.collections.get(ID) or bpy.data.collections.new(ID)
    if _COLL.name not in sc.collection.children:
        sc.collection.children.link(_COLL)
    car, col, steer, lever = (bpy.data.objects[n] for n in ("RIG_car", "RIG_column", "RIG_steer", "RIG_lever"))
    bpy.context.view_layer.update()
    parts_mod, parts_was = None, None
    try:
        from fitout import parts as parts_mod
        parts_was = (parts_mod.COLLECTION, parts_mod.NAMES)
        parts_mod.COLLECTION, parts_mod.NAMES = _COLL, ID + "_"
    except Exception:                                                  # noqa
        parts_mod = None
    try:
        return _build(sc, car, col, steer, lever)
    finally:
        if parts_mod is not None and parts_was is not None:
            parts_mod.COLLECTION, parts_mod.NAMES = parts_was


def _build(sc, car, col, steer, lever):
    _R2.clear()
    M = _mats()
    G = {}
    G["rim"] = wheel_rim(M, steer)
    seam = wheel_seam(M, steer)
    tape = wheel_tape(M, steer)
    wheel_pills(M, steer)
    wheel_cover_joint(M, steer)
    G["spokes"] = wheel_spokes(M, steer)
    hub = wheel_hub(M, steer)
    keys = wheel_keypad(M, steer)
    qr = quick_release(M, steer)
    wheel_paddles(M, steer)
    plate_marks(M, steer)
    hub2 = hub_round2(M, steer)
    try:
        recess_dust(M, steer)
    except Exception as e:                                             # noqa
        print("WHEEL note: the recess's dust left out (%s)" % e)
    try:
        spoke_fixings(M, steer)
    except Exception as e:                                             # noqa
        print("WHEEL note: the spokes' rivets left out (%s)" % e)
    for fn in (plate_dust, bracket_screws, pod_scratches):
        try:
            fn(M, steer)
        except Exception as e:                                         # noqa
            print("WHEEL note: %s left out (%s)" % (fn.__name__, e))
    wheel_maker(M, steer)
    colm = column(M, col)
    cord = coiled_lead(M, col, steer)


    lev = gear_lever(M, lever) if LEVERS else []
    gt = gaiter(M, car, lever) if LEVERS else []
    rod = shift_rod(M, car, lever) if LEVERS else []
    plate = base_plate(M, car) if LEVERS else []
    hb = handbrake(M, car) if LEVERS else []
    if LEVERS:
        service_tag(M, car)
    G["wheel_metal"] = [G["spokes"]] + [o for o in hub + keys + qr if o.type == 'MESH' and not o.name.startswith(ID + "_legend") and "EMIT" not in "".join(m.name for m in o.data.materials if m)]
    G["column"] = [o for o in colm if o.type == 'MESH' and "shroud" not in o.name]      # the sleeve keeps its own dark rubber: aged, it came out off-white
    G["lever"] = [o for o in lev if o.type == 'MESH' and "scratches" not in o.name]
    G["lever_shaft"] = lev[0] if lev else None
    G["fixed"] = [o for o in plate + hb + gt[:3] if o.type == 'MESH' and "mud" not in o.name]
    G["hb_grip"] = ([o for o in hb if o.name.endswith("handbrake_grip")] or [None])[0]
    use_and_age(G, steer, col, lever, car)
    try:
        sweat_marks(M["suede"])
    except Exception as e:                                             # noqa
        print("WHEEL note: sweat marks left out (%s)" % e)
    try:
        plate_gloss_round2(M["spoke"])
    except Exception as e:                                             # noqa
        print("WHEEL note: the hub plate keeps one gloss (%s)" % e)
    try:
        suede_round2(M["suede"])
    except Exception as e:                                             # noqa
        print("WHEEL note: the suede's detail layer left out (%s)" % e)
    print("WHEEL details: " + ", ".join("%s %d" % kv for kv in sorted(_R2.items())) + ", lip arcs 4, word rubs 26, sleeve clips 2")
    n = sum(len(o.data.polygons) for o in _COLL.objects if o.type == 'MESH')
    print("WHEEL built: %d objects, %d polygons (before modifiers)" % (len(_COLL.objects), n))
    return _COLL
