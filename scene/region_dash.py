"""region_dash.py: the package DASH of "Rain stage": the dashboard along the bottom of the frame.

Everything is a child of RIG_car (car frame: +X forward, +Y left, +Z up, metres) except the display unit, which
hangs on RIG_display.  Nothing here moves a RIG_ object.  What moves: the gear digit and the ten shift lamps of
`DASH_display`, by two drivers of type SUM that copy RIG_display["gear"] and ["revs"] (no Python expression) and
two Attribute nodes (type OBJECT) in the materials DASH_EMIT_display and DASH_EMIT_shift.

One function per kind of thing; counts, seeds and places are the constants below.  Kits used: fitout.panels (the
switch panel, type, knobs), fitout.wear (materials and age), fitout.parts (cable ties).
"""
import math
import os
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import base
import world as W
from fitout import panels, parts, wear

ID = "DASH"
SEED = 21
# ---- the dash moulding (car frame) ---------------------------------------------------------------------------
HALF_W = 0.718                          # half width of the dash (the door cards are at 0.74)
LIP_R = 0.020                           # the rolled rear edge of the top
TOP_REAR = W.DASH_TOP[1]                # (0.42, 0.85)
TOP_FRONT = W.DASH_TOP[0]               # (0.80, 0.88) = the foot of the glass
FACE_TOP_X, FACE_BOTTOM_X = 0.440, 0.452    # the face stands back under the rolled edge and leans away from the knees
FACE_TOP_DZ = 0.038                     # its upper edge lies this far under the top line, hidden behind the roll
HUMP = (0.37, 0.172, 0.040)             # the cowl over the column: y, half width of its plateau, height
SLOTS_Y = (-0.42, -0.02, 0.40)          # three demister slots at the foot of the glass
SLOT_X, SLOT_LEN, SLOT_W = 0.742, 0.170, 0.018
COLUMN_HOLE = (0.37, 0.722, 0.070)      # the opening for the steering column in the face: y, z, radius
# ---- the switch panel ----------------------------------------------------------------------------------------
PANEL_TILT = math.radians(13.0)         # the plate leans back so that the driver (and the camera) read it
PANEL_MM = (200.0, 160.0)
TOGGLE_X = (-80.0, -54.0, -28.0, -2.0, 24.0)
TOGGLE_ROWS = (18.0, -22.0)
TOGGLE_WORDS = (("IGN", "PUMP 1", "PUMP 2", "FAN", "LAMPS"), ("WIPER", "DEMIST", "RAIN LT", "TRIP", "COMMS"))
TOGGLE_UP = ((1, 1, 0, 1, 0), (1, 1, 1, 0, 1))
LAMPS = (("OIL", "green", 1), ("ALT", "green", 0), ("FUEL", "green", 0), ("TEMP", "amber", 0), ("FIRE", "red", 0), ("ECU", "green", 1))
BREAKERS = (5, 5, 10, 10, 15, 20, 7, 30)
TOGGLE_SIZE = 'standard'                # 12 mm bushing, a lever a gloved finger finds ('mini': 6.35 mm)
GUARD_H, GUARD_HALF = 0.0235, 0.0105     # the hoops stand a little over the levers
GUARD_WIRE = 0.0014
STRIP_GROUNDS = ((0.50, 0.485, 0.43), (0.56, 0.55, 0.51), (0.44, 0.42, 0.36))     # label strips: yellowed laminate, none the same, none white
POD_BROW = 0.013                         # how far the pod's brow stands out over the plate
BENT_GUARD = 7                           # which of the twenty guard hoops was knocked sideways
# ---- the display on the column -------------------------------------------------------------------------------
DISPLAY_TILT = math.radians(20.0)
HOUSING = (0.132, 0.082, 0.024)
SCREEN_MM = (96.0, 56.0)
SCREEN_AT = (0.013, -0.006)             # its middle on the housing's front (x right, y up)
SHIFT_LAMPS = 10
FINGER_PRINTS = ((0.80, 0.26, 5.5, 8.0, 0.5), (0.70, 0.20, 5.0, 7.5, 0.75), (0.30, 0.74, 6.0, 8.5, -0.35))   # (u, v, half width mm, half length mm, turn): finger marks on the glass


SHIFT_RPM = (4740.0, 5160.0, 5680.0, 5880.0, 6360.0, 6425.0, 6400.0, 5920.0, 5720.0, 5270.0)
SHIFT_COLOURS = ("green", "green", "amber", "red", "red", "red", "red", "red", "amber", "green")
SHIFT_RGB = {"green": (0.03, 1.0, 0.08), "amber": (1.0, 0.22, 0.0), "red": (1.0, 0.02, 0.01)}
DISPLAY_LEVEL = 0.42

SCREEN_WHITE = (0.80, 0.84, 0.87)
SCREEN_BLACK = (0.017, 0.020, 0.028)
SCREEN_FALL = 0.30                      # the backlight falls off towards the corners by this share
SHIFT_LEVEL = 0.85                      # a lit lamp: at the film's exposure (-0.6 .. +2.5 stops) bright but still its colour
LAMP_LEVEL = 0.36
TEMPS = ((88, 103, 1), (89, 103, 268), (89, 104, 286), (90, 104, 640), (90, 105, 801))


COVER_AGE = 0.55
WATER_C, OIL_C = 89, 104
# ---- loose and small things ----------------------------------------------------------------------------------
N_GRIT, N_NEEDLES = 520, 64
N_LINT, N_TIDE = 340, 7

LOOSE_ON_TOP = False                    # DASH_loose_pencil, DASH_glove, DASH_loose_cloth (the red rag) on the dash top
FACE_PAPER = False                      # DASH_note_pressures (tape with the tyre pressures) and DASH_sticker_isolate (CAUTION) on the face
INTERCOM_BOX = False
CABLE_LOOP = (-0.335, 0.757, 0.120, 0.100)   # that lead, DASH_cable_loop: y and z of its clip on the face, drop and width of the loop (m); None = not built
FACE_SCREWS_TOP = (-0.672, -0.515, -0.392, -0.287, -0.225, -0.118, 0.018, 0.187, 0.243, 0.478, 0.612, 0.690)   # as the fitter drilled them: not a ruler's row
FACE_SCREWS_LOW = (-0.665, -0.47, -0.287, -0.225, -0.10, 0.06, 0.187, 0.243, 0.53, 0.675)
FACE_SEAMS = (-0.256, 0.215)            # the face is three sheets: where they butt
N_MUD = 6


TOP_FADE = 0.0
TOP_DUST = 0.10


ROLL_R = 0.030                          # the roll's radius where the top is free of the cowl (LIP_R stays on the cowl, under the display's bracket)
ROLL_Z_SIDE = 0.775                     # height at which the top turns into the roll, right of the panel and left of the cowl
LIP_DEPTH = 0.0535                      # the lip's lower edge under that height on the cowl (as it was)
LIP_DEPTH_FREE = ROLL_R + 0.0085        # and where the top is free of the cowl: the roll and a short lip under it (try01 had 45 mm + 8.5:


POD_GAP = 0.006                         # the lip's lower edge stays this far over the panel's pod
COWL_KEEP = (0.19, 0.13)                # within 0.19 of the cowl's middle nothing changes; over the next 0.13 the change comes in
DROP_X0 = 0.72                          # in front of this (the slots, the seal, the foot of the glass) nothing changes
MID_SIDE = (0.14, 0.12)                 # from |y| 0.14 the edge goes from the height the panel allows down to ROLL_Z_SIDE, over 0.12
N_TIES = 20
LOOM_TAPES = ((0.17, (0.035, 0.05, 0.13)), (0.46, (0.27, 0.035, 0.03)), (0.72, (0.02, 0.02, 0.022)))      # where along the loom (0..1) and which tape: a dull blue, a red, a black
LOOM_SAG = 1.55
N_CONNECTORS = 12


# ================================================================== small geometry helpers
def _frame(at, normal, up):
    """A 4x4: x right, y up, z out of the surface."""
    z = Vector(normal).normalized()
    y = Vector(up)
    y = (y - z * y.dot(z)).normalized()
    x = y.cross(z)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(at)
    return m


def _chaikin(points, n=2):
    pts = [Vector(p) for p in points]
    for _ in range(n):
        out = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            out += [a * 0.75 + b * 0.25, a * 0.25 + b * 0.75]
        out.append(pts[-1])
        pts = out
    return pts


def _tube(points, r, n=8, cap=True, radii=None, squash=None):
    """A round line through the points; radii: one per point; squash (axis vector, factor): flattened that way."""
    pts = [Vector(p) for p in points]
    t0 = (pts[1] - pts[0]).normalized()
    ref = Vector((0, 0, 1)) if abs(t0.z) < 0.9 else Vector((1, 0, 0))
    u = t0.cross(ref).normalized()
    verts, faces = [], []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u)
        rr = radii[i] if radii is not None else r
        for k in range(n):
            a = 2 * math.pi * k / n
            d = (u * math.cos(a) + v * math.sin(a)) * rr
            if squash is not None:
                ax = Vector(squash[0]).normalized()
                d -= ax * d.dot(ax) * (1.0 - squash[1])
            verts.append(p + d)
    for i in range(len(pts) - 1):
        for k in range(n):
            a, b = i * n + k, i * n + (k + 1) % n
            faces.append((a, b, b + n, a + n))
    if cap:
        faces.append(tuple(reversed(range(n))))
        faces.append(tuple(range((len(pts) - 1) * n, len(pts) * n)))
    return verts, faces


def _lathe(profile, n=20):
    """Turned about z: profile [(r, z)] from the outside at the bottom, up and in."""
    verts, faces = [], []
    for r, z in profile:
        for k in range(n):
            a = 2 * math.pi * k / n
            verts.append(Vector((max(r, 1e-6) * math.cos(a), max(r, 1e-6) * math.sin(a), z)))
    for i in range(len(profile) - 1):
        for k in range(n):
            a, b = i * n + k, i * n + (k + 1) % n
            faces.append((a, b, b + n, a + n))
    return verts, faces


def _rbox(size, bevel=0.002, segs=2):
    """A box with rounded edges, centred."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=segs, profile=0.5, affect='EDGES')
    bm.verts.index_update()
    verts = [v.co.copy() for v in bm.verts]
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return verts, faces


class Geo:
    """Collects pieces into one mesh with material slots."""

    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def add(self, vf, mat=0, M=None):
        v, f = vf
        b = len(self.v)
        self.v += [tuple(M @ Vector(p)) if M is not None else tuple(p) for p in v]
        self.f += [tuple(i + b for i in q) for q in f]
        self.m += [mat] * len(f)
        return self

    def make(self, name, mats, coll, parent=None, matrix=None, smooth=True, sharp_deg=40.0):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.m)
        if smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(self.f))
            if sharp_deg:
                me.set_sharp_from_angle(angle=math.radians(sharp_deg))
        me.update()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        if parent is not None:
            ob.parent = parent
        if matrix is not None:
            ob.matrix_basis = matrix
        return ob


def _pbr(name, color, rough=0.6, metallic=0.0, emit=None, level=0.0, coat=0.0):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metallic
        if coat:
            b.inputs["Coat Weight"].default_value = coat
            b.inputs["Coat Roughness"].default_value = 0.08
        if emit is not None:
            b.inputs["Emission Color"].default_value = (*emit, 1.0)
            b.inputs["Emission Strength"].default_value = level
        m.diffuse_color = (*color, 1.0)
    return m


def _hot_core(mat, rim=0.30, power=1.6, node=None):
    """A lit lens is not one flat colour: the die shows through its middle, the rim is dimmer. The emission's strength
    (a number, or the output `node` already drives it with) is multiplied by rim + (1 - rim) * (facing the lens) ** power."""
    nt = mat.node_tree
    b = nt.nodes.get("Principled BSDF")
    if b is None or nt.nodes.get("DASH_core"):
        return mat
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.name = "DASH_core"
    lw.inputs["Blend"].default_value = 0.5
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = 'POWER'; pw.inputs[1].default_value = power
    nt.links.new(inv.outputs[0], pw.inputs[0])
    ma = nt.nodes.new("ShaderNodeMath"); ma.operation = 'MULTIPLY_ADD'; ma.inputs[1].default_value = 1.0 - rim; ma.inputs[2].default_value = rim
    nt.links.new(pw.outputs[0], ma.inputs[0])
    out = nt.nodes.new("ShaderNodeMath"); out.operation = 'MULTIPLY'
    nt.links.new(ma.outputs[0], out.inputs[0])
    sock = b.inputs["Emission Strength"]
    if sock.is_linked:
        nt.links.new(sock.links[0].from_socket, out.inputs[1])
    else:
        out.inputs[1].default_value = sock.default_value
    nt.links.new(out.outputs[0], sock)
    try:
        mat.cycles.emission_sampling = 'NONE'                 # it glows, it lights nothing (what look.py sets for a pilot lamp whose strength is a plain number)
    except Exception:
        pass
    return mat


def _noisy(mat, scale=900.0, amount=0.12, bump=0.0, detail=3.0):
    """Give a plain material a roughness that is not one number (and a little relief)."""
    nt = mat.node_tree
    b = nt.nodes.get("Principled BSDF")
    if b is None or nt.nodes.get("DASH_noise"):
        return mat
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.name = "DASH_noise"
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    r0 = b.inputs["Roughness"].default_value
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = max(0.02, r0 - amount)
    mr.inputs["To Max"].default_value = min(1.0, r0 + amount)
    nt.links.new(n.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
    if bump > 0:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.0004
        nt.links.new(n.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return mat


def _wm(kind, name, **kw):
    """A material of the wear kit under this package's name (a plain one if the kit refuses)."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    try:
        return wear.material(kind, name=name, **kw)
    except Exception as e:                                  # said, not hidden: the part is still built
        print("DASH WARNING: wear.material(%r) refused (%s): plain material instead" % (kind, e))
        return _noisy(_pbr(name, (0.02, 0.02, 0.022), 0.6))


def _rag_material():
    """A workshop rag: faded red cotton, oil-dark in patches, a weave that takes the light."""
    name = "DASH_rag"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    N = nt.nodes.new
    tc = N("ShaderNodeTexCoord")
    st = N("ShaderNodeTexNoise"); st.inputs["Scale"].default_value = 14.0; st.inputs["Detail"].default_value = 5.0; st.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], st.inputs["Vector"])
    ramp = N("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.36, (0.020, 0.012, 0.010, 1.0)
    e[1].position, e[1].color = 0.62, (0.085, 0.019, 0.017, 1.0)
    e2 = e.new(0.80); e2.color = (0.118, 0.032, 0.028, 1.0)
    nt.links.new(st.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    wv = N("ShaderNodeTexWave"); wv.inputs["Scale"].default_value = 900.0; wv.inputs["Distortion"].default_value = 1.5
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    wv2 = N("ShaderNodeTexWave"); wv2.bands_direction = 'Y'; wv2.inputs["Scale"].default_value = 900.0; wv2.inputs["Distortion"].default_value = 1.5
    nt.links.new(tc.outputs["Object"], wv2.inputs["Vector"])
    mx = N("ShaderNodeMath"); mx.operation = 'MULTIPLY'
    nt.links.new(wv.outputs["Fac"], mx.inputs[0]); nt.links.new(wv2.outputs["Fac"], mx.inputs[1])
    bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.0004
    nt.links.new(mx.outputs[0], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.92
    b.inputs["Sheen Weight"].default_value = 0.12
    b.inputs["Sheen Roughness"].default_value = 0.6
    m.diffuse_color = (0.12, 0.03, 0.026, 1.0)
    return m


def materials():
    M = {}
    M["flock"] = _wm('flock', "DASH_flock", color=(0.018, 0.018, 0.020), seed=SEED, nap=FLOCK_NAP, patch_m=0.10, fibre_mm=0.9, lint=0.16)
    M["carbon"] = _wm('carbon', "DASH_carbon", finish='dry', seed=SEED + 1)
    M["plate"] = _wm('powdercoat', "DASH_plate_coat", color=(0.085, 0.088, 0.092), gloss=0.22, texture='fine', on='aluminium', seed=SEED + 2)
    M["abs"] = _wm('abs', "DASH_abs", seed=SEED + 3)
    M["pod"] = _wm('powdercoat', "DASH_pod_coat", color=(0.022, 0.022, 0.024), gloss=0.3, on='aluminium', seed=SEED + 4)
    M["box"] = _wm('powdercoat', "DASH_box_coat", color=(0.035, 0.036, 0.04), gloss=0.45, texture='fine', on='aluminium', seed=SEED + 5)
    M["alu"] = _wm('anodised', "DASH_alu_black", color='black', finish='blasted', seed=SEED + 6)
    M["alu_bare"] = _wm('anodised', "DASH_alu_bare", color='natural', finish='brushed', seed=SEED + 7)
    M["steel"] = _wm('steel', "DASH_steel", finish='zinc', seed=SEED + 8)
    M["rubber"] = _wm('rubber', "DASH_rubber", state='old', seed=SEED + 9)
    M["foam"] = _wm('foam', "DASH_foam", seed=SEED + 10)
    M["suede"] = _wm('suede', "DASH_glove_suede", color=(0.03, 0.03, 0.034), seed=SEED + 11)
    M["knit"] = _wm('aramid', "DASH_glove_knit", color=(0.045, 0.045, 0.05), seed=SEED + 12)
    M["rag"] = _rag_material()
    M["sleeve"] = _noisy(_pbr("DASH_loom_sleeve", (0.014, 0.014, 0.015), 0.62), 2600.0, 0.12, 0.5)
    M["chrome"] = _noisy(_pbr("DASH_nickel", (0.62, 0.60, 0.56), 0.28, 1.0), 1500.0, 0.10)
    M["black_metal"] = _noisy(_pbr("DASH_black_oxide", (0.045, 0.045, 0.048), 0.27, 1.0), 2500.0, 0.12)
    M["zinc"] = _noisy(_pbr("DASH_zinc", (0.50, 0.51, 0.52), 0.24, 1.0), 2500.0, 0.14)
    M["zinc_yellow"] = _noisy(_pbr("DASH_zinc_yellow", (0.50, 0.42, 0.20), 0.27, 1.0), 2500.0, 0.14)
    M["washer"] = _noisy(_pbr("DASH_washer_black", (0.17, 0.168, 0.16), 0.30, 1.0), 2200.0, 0.15)
    M["screw_steel"] = _noisy(_pbr("DASH_screw_steel", (0.42, 0.42, 0.40), 0.22, 1.0), 2600.0, 0.14)
    M["key_grey"] = _noisy(_pbr("DASH_key_grey", (0.15, 0.15, 0.14), 0.55), 1500.0, 0.1)
    M["lint"] = _pbr("DASH_lint", (0.17, 0.165, 0.15), 0.9)
    M["tide"] = _noisy(_pbr("DASH_tide", (0.085, 0.080, 0.070), 0.95), 1800.0, 0.04)
    M["dark"] = _pbr("DASH_void", (0.004, 0.004, 0.004), 0.9)
    M["nylon_grey"] = _noisy(_pbr("DASH_connector_grey", (0.13, 0.13, 0.122), 0.5), 1200.0, 0.1, 0.2)
    M["nylon_black"] = _noisy(_pbr("DASH_connector_black", (0.02, 0.02, 0.022), 0.45), 1200.0, 0.1, 0.2)
    M["cable"] = _noisy(_pbr("DASH_cable_pvc", (0.016, 0.016, 0.018), 0.42), 600.0, 0.1)
    M["cable_grey"] = _noisy(_pbr("DASH_cable_grey", (0.10, 0.10, 0.105), 0.5), 600.0, 0.1)
    M["tape_yellow"] = _noisy(_pbr("DASH_tape_yellow", (0.62, 0.44, 0.03), 0.42), 400.0, 0.12, 0.3)
    M["tape_black"] = _noisy(_pbr("DASH_tape_black", (0.015, 0.015, 0.016), 0.35), 400.0, 0.12, 0.3)
    M["mud"] = _noisy(_pbr("DASH_mud_dried", (0.092, 0.079, 0.060), 0.95), 2500.0, 0.04, 0.6)
    M["grit"] = _pbr("DASH_grit", (0.19, 0.16, 0.12), 0.9)
    M["needle"] = _pbr("DASH_needle", (0.15, 0.085, 0.03), 0.7)
    M["wood"] = _noisy(_pbr("DASH_pencil_wood", (0.52, 0.36, 0.20), 0.75), 900.0, 0.1)
    M["lacquer"] = _noisy(_pbr("DASH_pencil_lacquer", (0.05, 0.10, 0.07), 0.3, coat=0.4), 300.0, 0.12)
    M["graphite"] = _pbr("DASH_pencil_graphite", (0.03, 0.03, 0.035), 0.35, 0.6)
    M["ferrule"] = _noisy(_pbr("DASH_pencil_ferrule", (0.55, 0.50, 0.38), 0.35, 1.0), 2000.0, 0.1)
    M["eraser"] = _pbr("DASH_pencil_eraser", (0.45, 0.25, 0.22), 0.9)
    M["button"] = _noisy(_pbr("DASH_button_rubber", (0.02, 0.02, 0.022), 0.7), 1500.0, 0.1)
    M["ring"] = _pbr("DASH_button_ring", (0.55, 0.56, 0.55), 0.5)
    M["red_lens"] = _pbr("DASH_lens_red_off", (0.10, 0.006, 0.006), 0.18, coat=0.5)
    M["green_lens"] = _pbr("DASH_lens_green_off", (0.012, 0.06, 0.018), 0.18, coat=0.5)       # a green lamp that is not lit (LAMPS' third value 0)
    M["glass_dark"] = _noisy(_pbr("DASH_lcd_off", (0.012, 0.014, 0.012), 0.12, coat=0.6), 60.0, 0.08)
    M["lamp_green"] = _hot_core(_pbr("DASH_EMIT_lamp_green", (0.02, 0.10, 0.03), 0.2, emit=(0.10, 1.0, 0.18), level=LAMP_LEVEL * 1.25), rim=0.22, power=2.2)
    M["lamp_amber"] = _pbr("DASH_EMIT_lamp_amber", (0.12, 0.06, 0.01), 0.2, emit=(1.0, 0.45, 0.05), level=0.0)
    return M


# ================================================================== the moulding: top, face
def _smooth(t):
    t = np.clip(np.asarray(t, float), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def free(y):
    """0 on the cowl over the column and close beside it (nothing changes there), 1 where the top is free of it."""
    return _smooth((np.abs(np.asarray(y, float) - HUMP[0]) - COWL_KEEP[0]) / COWL_KEEP[1])


def lip_r(y):
    """The roll's radius at y."""
    return LIP_R + (ROLL_R - LIP_R) * free(y)


def lip_d(y):
    """How far the lip's lower edge lies under the line where the top turns into the roll, at y."""
    return LIP_DEPTH + (LIP_DEPTH_FREE - LIP_DEPTH) * free(y)


def roll_x(y):
    """Where the top turns into the roll at y (the roll's rearmost line stays 2.5 mm behind TOP_REAR)."""
    return TOP_REAR[0] + lip_r(y) + 0.0025


def _line(x):
    return TOP_REAR[1] + (x - TOP_REAR[0]) * (TOP_FRONT[1] - TOP_REAR[1]) / (TOP_FRONT[0] - TOP_REAR[0])


POD_TOP = W.PANEL_C[2] + PANEL_MM[1] / 2000.0 * math.cos(PANEL_TILT) + 0.0085          # the upper edge of the panel's pod (built: 0.7461)
DROP_MID = max(0.0, _line(TOP_REAR[0] + ROLL_R + 0.0025) - LIP_DEPTH_FREE - (POD_TOP + POD_GAP))   # over the panel: as far as the pod lets the lip come down
DROP_SIDE = max(DROP_MID, _line(TOP_REAR[0] + ROLL_R + 0.0025) - ROLL_Z_SIDE)
# the face's upper edge and its upper screws do not follow the tighter roll down: they stay where the 45 mm roll had them
FACE_EDGE_UP = (LIP_DEPTH - LIP_DEPTH_FREE) * (1.0 + (TOP_REAR[1] - TOP_FRONT[1]) / (TOP_FRONT[0] - TOP_REAR[0]))


def roll_drop(x, y):
    """How far the top lies under the plain line: nothing in front of DROP_X0 and on the cowl, most where it turns into the roll."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = free(y) * (DROP_MID + (DROP_SIDE - DROP_MID) * _smooth((np.abs(y) - MID_SIDE[0]) / MID_SIDE[1]))
    s = np.clip((DROP_X0 - x) / (DROP_X0 - roll_x(y)), 0.0, 1.0)
    return d * s * s


def edge_dz(y):
    """What the face's upper edge and its upper fixings follow at y."""
    return float(top_dz(TOP_REAR[0] + LIP_R, y)) + FACE_EDGE_UP * float(free(y))


def lip_bottom(y):
    """Height of the lip's lower edge at y."""
    return float(top_z(roll_x(y), y)) - float(lip_d(y))


def surface_z(x, y):
    """The top's surface at (x, y), on the roll as well."""
    xr, R = float(roll_x(y)), float(lip_r(y))
    if x >= xr:
        return float(top_z(x, y))
    return float(top_z(xr, y)) - R + math.sqrt(max(0.0, R * R - (xr - x) ** 2))


def _drop_along(x, y, turn, e=0.03):
    """How fast the drop grows along the own x axis of a thing lying on the top (turned by `turn` about Z): its tilt gives that back."""
    cx, cy = math.cos(turn), math.sin(turn)
    return (float(roll_drop(x + e * cx, y + e * cy)) - float(roll_drop(x - e * cx, y - e * cy))) / (2 * e)


def top_dz(x, y):

    x, y = np.asarray(x, float), np.asarray(y, float)
    s = np.clip((x - 0.485) / 0.20, 0.0, 1.0)
    fade = 1.0 - s * s * (3 - 2 * s)
    hump = HUMP[2] * np.exp(-(np.abs(y - HUMP[0]) / HUMP[1]) ** 3.2) * fade * (0.86 + 0.14 * np.clip(np.abs(y - HUMP[0]) / HUMP[1], 0.0, 1.0) ** 2)   # shoulders a little higher than its middle
    crown = -0.009 * (np.abs(y) / HALF_W) ** 3
    wave = 0.0011 * np.sin(7.3 * y + 1.3) * np.sin(11.0 * x) + 0.0006 * np.sin(23.0 * y + 0.4)
    return hump + crown + wave - roll_drop(x, y)


def top_z(x, y):
    (x0, z0), (x1, z1) = TOP_FRONT, TOP_REAR
    return z1 + (np.asarray(x, float) - x1) * (z0 - z1) / (x0 - x1) + top_dz(x, y)


def _in_slot(x, y):
    return any(abs(y - sy) < SLOT_LEN / 2 and abs(x - SLOT_X) < SLOT_W / 2 for sy in SLOTS_Y)


def dash_top(car, coll, M):
    """The flocked top from the foot of the glass back over the rolled edge, with three demister slots cut in."""
    xc = TOP_REAR[0] + 0.080                                # from here forward the rows run straight across; behind it they follow the roll
    xs = np.unique(np.round(np.concatenate([np.linspace(xc, TOP_FRONT[0] - 0.003, 41), [SLOT_X - SLOT_W / 2, SLOT_X + SLOT_W / 2]]), 5))
    ys = [np.linspace(-HALF_W, HALF_W, 145)]
    for sy in SLOTS_Y:
        ys.append([sy - SLOT_LEN / 2, sy + SLOT_LEN / 2])
    ys = np.unique(np.round(np.concatenate(ys), 5))
    NA, NB = 10, 8
    cols = []                                               # per y: the underside, up the roll, and the first rows of the plain top
    for y in ys:
        y = float(y)
        R, xr = float(lip_r(y)), float(roll_x(y))           # the roll's radius here, and where it meets the plain top
        zs = float(top_z(xr, y))
        zf = TOP_REAR[1] - FACE_TOP_DZ + edge_dz(y)                                     # the face's upper edge (dash_face.ztop)
        x0 = FACE_TOP_X + 0.004 + max(0.0, float(face_x(zf)) - FACE_TOP_X)              # the underside reaches over it
        ld = float(lip_d(y))
        col = [(x0, zs - ld), (TOP_REAR[0] + 0.0105, zs - ld + 0.0005), (TOP_REAR[0] + 0.0060, zs - (ld - 0.003)),
               (TOP_REAR[0] + 0.0035, zs - (R + (ld - 0.003 - R) * 0.459))]             # the underside, then up to the roll
        for t in np.linspace(0.0, math.pi / 2, NA)[:-1]:
            col.append((xr - R * math.cos(t), zs - R + R * math.sin(t)))
        for k in range(NB):
            x = xr + (xc - xr) * k / NB
            col.append((x, float(top_z(x, y))))
        cols.append([(px, y, pz) for px, pz in col])
    rows = [[c[i] for c in cols] for i in range(len(cols[0]))]
    for x in xs:
        rows.append([(float(x), y, float(top_z(x, y))) for y in ys])
    g = Geo()
    nj = len(ys)
    verts = [p for r in rows for p in r]
    faces = []
    for i in range(len(rows) - 1):
        for j in range(nj - 1):
            a, b, c, d = verts[i * nj + j], verts[i * nj + j + 1], verts[(i + 1) * nj + j + 1], verts[(i + 1) * nj + j]
            if _in_slot((a[0] + c[0]) / 2, (a[1] + c[1]) / 2):
                continue
            faces.append((i * nj + j, (i + 1) * nj + j, (i + 1) * nj + j + 1, i * nj + j + 1))
    g.add((verts, faces), 0)
    top = g.make("DASH_top", [M["flock"]], coll, car, sharp_deg=0)
    # the slots: a moulded rim, a well, slats
    s = Geo()
    slope = math.atan2(TOP_FRONT[1] - TOP_REAR[1], TOP_FRONT[0] - TOP_REAR[0])
    for k, sy in enumerate(SLOTS_Y):
        F = _frame((SLOT_X, sy, float(top_z(SLOT_X, sy))), (-math.sin(slope), 0, math.cos(slope)), (0, 1, 0))     # x: along car -X.. see below
        hl, hw = SLOT_LEN / 2, SLOT_W / 2
        ring = [(-hw - 0.004, -hl - 0.004), (hw + 0.004, -hl - 0.004), (hw + 0.004, hl + 0.004), (-hw - 0.004, hl + 0.004)]
        inner = [(-hw, -hl), (hw, -hl), (hw, hl), (-hw, hl)]
        v = [(x, y, 0.0002) for x, y in ring] + [(x * 1.0, y, 0.0022) for x, y in ring] + [(x, y, 0.0022) for x, y in inner] + \
            [(x, y, -0.016) for x, y in inner]
        f = []
        for a in range(4):
            b = (a + 1) % 4
            f += [(a, b, 4 + b, 4 + a), (4 + a, 4 + b, 8 + b, 8 + a), (8 + a, 8 + b, 12 + b, 12 + a)]
        f.append((12, 13, 14, 15))
        s.add((v, f), 0, F)
        v, f = v[12:], [(0, 1, 2, 3)]
        s.add((v, f), 1, F)
        for i in range(2):                                   # two long slats, leaning to the glass
            xx = -hw + (i + 0.7) * SLOT_W / 2.6
            s.add(_rbox((0.0012, SLOT_LEN - 0.002, 0.010), 0.0003, 1), 0, F @ Matrix.Translation((xx, 0, -0.005)) @ Matrix.Rotation(0.5, 4, 'Y'))
        for i in range(5):                                   # cross ribs
            yy = -hl + (i + 0.5) * SLOT_LEN / 5 + 0.004 * math.sin(i * 2.1 + k)
            s.add(_rbox((SLOT_W - 0.001, 0.0016, 0.006), 0.0003, 1), 0, F @ Matrix.Translation((0, yy, -0.0075)))
    s.make("DASH_demister_slots", [M["abs"], M["dark"]], coll, car, sharp_deg=30)
    # the foam strip between the top and the glass
    pts = [(TOP_FRONT[0] - 0.0085, y, float(top_z(TOP_FRONT[0] - 0.008, y)) + 0.0035 + 0.0012 * math.sin(31 * y)) for y in np.linspace(-HALF_W + 0.01, HALF_W - 0.01, 90)]
    Geo().add(_tube(pts, 0.0062, 8, squash=((0, 0, 1), 0.75)), 0).make("DASH_seal_strip", [M["foam"]], coll, car, sharp_deg=0)
    return top


FLOCK_NAP = 0.80
BALD_BY_TOUCH = True
BALD_AMOUNT = 0.58


TOP_LEANT = (((0.56, -0.30), (0.61, -0.43), 0.045), ((0.63, -0.61), (0.56, -0.67), 0.040), ((0.535, -0.10), None, 0.034), ((0.700, -0.27), (0.712, -0.10), 0.026),
             ((0.52, -0.56), None, 0.030), ((0.60, 0.05), (0.66, -0.02), 0.030))
TOP_LEANT_AMOUNT = 0.17
BALD = ((0.565, 0.055), (0.135, 0.045), (-0.262, 0.065), (-0.585, 0.038))     # (y, half length): where hands and knees took the flock off the edge


def _bald_material():
    """Where the flock is gone: the moulding's own smooth resin, grey and a little shiny, with a ragged, thinning border."""
    name = "DASH_flock_bald"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    N = nt.nodes.new

    def mth(op, a, c=None):
        n = N("ShaderNodeMath")
        n.operation = op
        for k, val in enumerate((a, c)):
            if val is None:
                continue
            if isinstance(val, (int, float)):
                n.inputs[k].default_value = val
            else:
                nt.links.new(val, n.inputs[k])
        return n.outputs[0]

    uv = N("ShaderNodeUVMap")
    sep = N("ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs["UV"], sep.inputs[0])
    fu = mth('SUBTRACT', 1.0, mth('POWER', mth('ABSOLUTE', mth('SUBTRACT', mth('MULTIPLY', sep.outputs["X"], 2.0), 1.0)), 2.2))
    fv = mth('SUBTRACT', 1.0, mth('POWER', mth('ABSOLUTE', mth('SUBTRACT', mth('MULTIPLY', sep.outputs["Y"], 2.0), 1.0)), 2.0))
    tc = N("ShaderNodeTexCoord")
    no = N("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 95.0; no.inputs["Detail"].default_value = 6.0; no.inputs["Roughness"].default_value = 0.7
    nt.links.new(tc.outputs["Object"], no.inputs["Vector"])
    fall = mth('MULTIPLY', mth('MULTIPLY', fu, fv), mth('ADD', mth('MULTIPLY', no.outputs["Fac"], 1.3), 0.25))
    al = N("ShaderNodeMapRange"); al.interpolation_type = 'SMOOTHSTEP'
    al.inputs["From Min"].default_value = 0.26; al.inputs["From Max"].default_value = 0.72; al.inputs["To Max"].default_value = 0.85
    nt.links.new(fall, al.inputs["Value"])
    nt.links.new(al.outputs["Result"], b.inputs["Alpha"])
    n2 = N("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 420.0; n2.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    cr = N("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = (0.012, 0.012, 0.0125, 1.0)
    cr.color_ramp.elements[1].color = (0.030, 0.029, 0.027, 1.0)
    nt.links.new(n2.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
    rr = N("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.34; rr.inputs["To Max"].default_value = 0.56
    nt.links.new(n2.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    m.diffuse_color = (0.06, 0.057, 0.05, 1.0)
    return m


def bald_places(car, coll, M):
    """Four places on the rolled edge where the flock is rubbed through: thin sheets a hair above the roll."""
    from mathutils import noise as mnoise
    verts, faces, mask = [], [], []
    ny, ns = 96, 44

    def sm(t):
        t = max(0.0, min(1.0, t))
        return t * t * (3.0 - 2.0 * t)
    for kp, (yc, half) in enumerate(BALD):
        b0 = len(verts)
        off = Vector((17.3 * kp, 5.1 * kp, 0.0))
        for i in range(ny + 1):
            y = yc - half + 2 * half * i / ny
            xr, R = float(roll_x(y)), float(lip_r(y))
            zt = float(top_z(xr, y))
            for j in range(ns + 1):
                sp = j / ns
                if sp < 0.72:
                    t = math.radians(8.0) + (math.pi / 2 - math.radians(8.0)) * sp / 0.72
                    p = Vector((xr - R * math.cos(t), y, zt - R + R * math.sin(t))) + Vector((-math.cos(t), 0, math.sin(t))) * 0.0004
                else:
                    x = xr + (sp - 0.72) * 0.085
                    p = Vector((x, y, float(top_z(x, y)) + 0.0004))
                verts.append(tuple(p))
                fu = 1.0 - abs(2.0 * i / ny - 1.0) ** 2.2
                fv = 1.0 - abs(2.0 * min(1.0, sp / 0.80) - 1.0) ** 2.0           # worn most where the roll turns over, little on the flat
                n1 = 0.5 + 0.5 * mnoise.noise(p * 34.0 + off)
                n2 = 0.5 + 0.5 * mnoise.noise(p * 210.0 + off)
                n3 = 0.5 + 0.5 * mnoise.noise(p * 720.0 + off)
                fall = fu * fv * (0.22 + 1.25 * (0.62 * n1 + 0.38 * n2))
                mask.append(min(0.80, 0.80 * sm((fall - 0.33) / 0.24) * (0.55 + 0.6 * n3)))
        for i in range(ny):
            for j in range(ns):
                a = b0 + i * (ns + 1) + j
                q = (a, a + ns + 1, a + ns + 2, a + 1)
                if max(mask[k] for k in q) > 0.012:
                    faces.append(q)
    me = bpy.data.meshes.new("DASH_top_bald")
    me.from_pydata(verts, [], faces)
    mat = _bald_material()
    nt = mat.node_tree
    if nt.nodes.get("DASH_bald_mask") is None:
        at = nt.nodes.new("ShaderNodeAttribute")
        at.name, at.attribute_type, at.attribute_name = "DASH_bald_mask", 'GEOMETRY', "bald"
        nt.links.new(at.outputs["Fac"], nt.nodes.get("Principled BSDF").inputs["Alpha"])
    me.materials.append(mat)
    me.attributes.new("bald", 'FLOAT', 'POINT').data.foreach_set("value", mask)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.update()
    ob = bpy.data.objects.new("DASH_top_bald", me)
    coll.objects.link(ob)
    ob.parent = car
    ob.visible_shadow = False
    return ob


def face_x(z):
    z0, z1 = W.DASH_FACE_Z, TOP_REAR[1] - FACE_TOP_DZ
    return FACE_BOTTOM_X + (FACE_TOP_X - FACE_BOTTOM_X) * (np.asarray(z, float) - z0) / (z1 - z0)


FACE_N = Vector((-(TOP_REAR[1] - FACE_TOP_DZ - W.DASH_FACE_Z), 0.0, -(FACE_BOTTOM_X - FACE_TOP_X))).normalized()     # out of the face, into the cabin


def face_point(y, z, lift=0.0):
    return Vector((float(face_x(z)), y, z)) + FACE_N * lift


def _in_hole(y, z):
    cy, cz, r = COLUMN_HOLE
    return (y - cy) ** 2 + (z - cz) ** 2 < r * r or (abs(y - cy) < r and z < cz)


def dash_face(car, coll, M):
    """The carbon face from under the rolled edge to DASH_FACE_Z, with the opening for the column and a return flange."""
    cy, cz, r = COLUMN_HOLE
    g = Geo()

    def ztop(y):
        return TOP_REAR[1] - FACE_TOP_DZ + edge_dz(y)

    def sheet(ys, zlo, nz):
        verts, faces = [], []
        for y in ys:
            z0, z1 = zlo(y), ztop(y)
            verts += [tuple(face_point(y, z0 + (z1 - z0) * i / (nz - 1), 0.0012)) for i in range(nz)]
        for j in range(len(ys) - 1):
            for i in range(nz - 1):
                a_ = j * nz + i
                faces.append((a_, a_ + 1, a_ + nz + 1, a_ + nz))
        g.add((verts, faces), 0)

    sheet(np.linspace(-HALF_W, cy - r, 150), lambda y: W.DASH_FACE_Z, 30)
    sheet(np.linspace(cy + r, HALF_W, 40), lambda y: W.DASH_FACE_Z, 30)
    sheet([cy - r * math.cos(t) for t in np.linspace(0.0, math.pi, 41)], lambda y: cz + math.sqrt(max(0.0, r * r - (y - cy) ** 2)), 12)   # over the arch
    # the return flange along the lower edge (rolled forward), left and right of the opening
    for y0, y1 in ((-HALF_W, cy - r), (cy + r, HALF_W)):
        yy = np.linspace(y0, y1, max(2, int((y1 - y0) / 0.02)))
        prof = [(0.0, 0.0), (0.0015, -0.0035), (0.006, -0.006), (0.022, -0.0065)]
        v, f = [], []
        for y in yy:
            b0 = face_point(y, W.DASH_FACE_Z, 0.0012)
            v += [(b0.x + dx, y, b0.z + dz) for dx, dz in prof]
        for j in range(len(yy) - 1):
            for i in range(len(prof) - 1):
                a = j * len(prof) + i
                f.append((a, a + 1, a + 1 + len(prof), a + len(prof)))
        g.add((v, f), 0)
    face = g.make("DASH_face", [M["carbon"]], coll, car, sharp_deg=0)
    sg = Geo()
    for k, ys_ in enumerate(FACE_SEAMS):
        pts = [face_point(ys_ + 0.0006 * math.sin(40 * z), z, 0.0013) for z in np.linspace(W.DASH_FACE_Z + 0.001, ztop(ys_) - 0.002, 14)]
        sg.add(_tube(pts, 0.0011, 4, cap=False, squash=(tuple(FACE_N), 0.25)), 0)
    sg.make("DASH_face_seams", [M["dark"]], coll, car, smooth=False)
    # rubber edge trim round the column opening
    arch = [face_point(cy - r, W.DASH_FACE_Z - 0.004, 0.003)]
    arch += [face_point(cy - r, z, 0.003) for z in np.linspace(W.DASH_FACE_Z, cz, 8)]
    arch += [face_point(cy - r * math.cos(t), cz + r * math.sin(t), 0.003) for t in np.linspace(0, math.pi, 22)[1:-1]]
    arch += [face_point(cy + r, z, 0.003) for z in np.linspace(cz, W.DASH_FACE_Z, 8)]
    arch.append(face_point(cy + r, W.DASH_FACE_Z - 0.004, 0.003))
    Geo().add(_tube(arch, 0.0042, 8), 0).make("DASH_column_trim", [M["rubber"]], coll, car, sharp_deg=0)
    return face


# ================================================================== fasteners of our own (so that some can be chewed)
def _fastener(g, F, kind='button', d=0.0095, washer=False, chewed=False, rng=None, mats=(0, 1, 2)):
    """A head on the surface at frame F (z out): 'button' with a hexagon socket or 'pan' with a cross.
    mats: (head, recess, washer) slots.  chewed: the recess rounded out, a burr thrown up."""
    rng = rng or np.random.default_rng(0)
    turn = Matrix.Rotation(float(rng.uniform(0, 6.28)), 4, 'Z')
    tilt = Matrix.Rotation(float(rng.normal(0, 0.012)), 4, 'X')
    z0 = 0.0
    if washer:
        g.add(_lathe([(d * 0.82, 0.0), (d * 0.82, 0.0009), (d * 0.80, 0.0011), (d * 0.3, 0.0011)], 20), mats[2], F)
        z0 = 0.0011
    R, h = d / 2, d * 0.27 if kind == 'button' else d * 0.2
    F2 = F @ Matrix.Translation((0, 0, z0)) @ tilt @ turn
    rs = R * 0.36
    if kind == 'button':
        prof = [(R, 0.0), (R * 0.97, h * 0.45), (R * 0.82, h * 0.8), (R * 0.55, h), (rs * 1.25, h)]
    else:
        prof = [(R, 0.0), (R, h * 0.5), (R * 0.9, h * 0.85), (R * 0.6, h), (rs * 1.25, h)]
    g.add(_lathe(prof, 20), mats[0], F2)
    n = 6 if kind == 'button' else 8
    if chewed:
        n = 14
    ring_o, ring_i = [], []
    for k in range(n):
        a = 2 * math.pi * k / n
        if chewed:
            rr = rs * float(rng.uniform(0.95, 1.5))
            ring_o.append((rr * 1.12 * math.cos(a), rr * 1.12 * math.sin(a), h + float(rng.uniform(0.0, 0.0006))))
            ring_i.append((rr * 0.7 * math.cos(a), rr * 0.7 * math.sin(a), h * 0.25))
        elif kind == 'button':
            ring_o.append((rs * 1.25 * math.cos(a), rs * 1.25 * math.sin(a), h))
            ring_i.append((rs * math.cos(a), rs * math.sin(a), h - d * 0.2))
        else:                                                # a cross: four arms
            rr = rs * (1.25 if k % 2 == 0 else 0.42)
            ring_o.append((rs * 1.25 * math.cos(a), rs * 1.25 * math.sin(a), h))
            ring_i.append((rr * math.cos(a), rr * math.sin(a), h - d * 0.14))
    v = ring_o + ring_i + [(0, 0, h - d * (0.2 if kind == 'button' else 0.2))]
    f = []
    for k in range(n):
        b = (k + 1) % n
        f.append((k, b, n + b, n + k))
        f.append((n + k, n + b, 2 * n))
    g.add((v, f), mats[1], F2)
    if kind == 'button' or chewed:                           # close the gap between the turned head and the recess rim
        v2 = [(rs * 1.25 * math.cos(2 * math.pi * k / 20), rs * 1.25 * math.sin(2 * math.pi * k / 20), h) for k in range(20)] + [(0, 0, h - 0.0001)]
        g.add((v2, [(k, (k + 1) % 20, 20) for k in range(20)]), mats[1], F2)


# ================================================================== the switch panel
def panel_frame():
    n = (-math.cos(PANEL_TILT), 0.0, math.sin(PANEL_TILT))
    up = (math.sin(PANEL_TILT), 0.0, math.cos(PANEL_TILT))
    return _frame(W.PANEL_C, n, up)


def _lift_corner(ob, corner=(1, 1), amount=0.004, reach=0.012):
    """A label whose corner has come up: cut its mesh along three lines across the corner and curl what lies beyond."""
    me = ob.data
    if me is None or not hasattr(me, "polygons"):
        return False
    bm = bmesh.new()
    bm.from_mesh(me)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    c = Vector((max(xs) if corner[0] > 0 else min(xs), max(ys) if corner[1] > 0 else min(ys), 0.0))
    d = Vector((-corner[0], -corner[1], 0.0)).normalized()
    for k in (1.0, 0.75, 0.5, 0.25):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=c + d * reach * k, plane_no=d, dist=1e-6)
    for v in bm.verts:
        sdist = (Vector((v.co.x, v.co.y, 0.0)) - c).dot(d)
        if sdist < reach:
            t = 1.0 - sdist / reach
            v.co.z += amount * t * t
            v.co.x += d.x * amount * 0.3 * t * t
            v.co.y += d.y * amount * 0.3 * t * t
    bm.to_mesh(me)
    bm.free()
    me.update()
    return True


def _guard(x, y, bent=False, lean=0.0, tall=1.0):
    """One wire hoop beside a toggle (panel millimetres -> metres), standing in the plate."""
    hgt, half = GUARD_H * tall, GUARD_HALF
    pts = [(0, -half, -0.001), (0, -half, hgt * 0.55), (0, -half * 0.8, hgt * 0.9), (0, -half * 0.35, hgt), (0, half * 0.35, hgt),
           (0, half * 0.8, hgt * 0.9), (0, half, hgt * 0.55), (0, half, -0.001)]
    pts = _chaikin(pts, 2)
    if bent:                                                  # knocked over to one side by a boot or a helmet bag
        pts = [Vector((p.x + 0.95 * max(0.0, p.z) + 0.25 * p.y * max(0.0, p.z) / hgt, p.y + 0.2 * max(0.0, p.z), p.z * 0.70)) for p in pts]
    if lean:
        pts = [Vector((p.x + lean * max(0.0, p.z), p.y + 0.35 * lean * max(0.0, p.z), p.z)) for p in pts]
    T = Matrix.Translation((x / 1000.0, y / 1000.0, 0.0))
    return _tube([T @ p for p in pts], GUARD_WIRE, 8)


def switch_panel(car, coll, M, rng):
    """The carbon plate at PANEL_C with its controls, lamps, guards and legends, on a pod that stands off the face."""
    PF = panel_frame()
    lay = []
    for r, yrow in enumerate(TOGGLE_ROWS):
        for i, x in enumerate(TOGGLE_X):
            lay.append(dict(kind='toggle', at=(x, yrow), size=TOGGLE_SIZE, state='up' if TOGGLE_UP[r][i] else 'down'))
    i_master = len(lay)
    lay.append(dict(kind='push', at=(72.0, 50.0), color='red', size_mm=22.0, legend='MASTER', legend_mm=3.4))
    lay.append(dict(kind='rotary', at=(-74.0, 57.0), legend='MAP', positions=('1', '2', '3', '4'), state='2'))
    lay.append(dict(kind='push', at=(56.0, 18.0), color='black', size_mm=16.0))
    lay.append(dict(kind='push', at=(84.0, 18.0), color='black', size_mm=16.0))
    lay.append(dict(kind='knob', at=(56.0, -22.0), scale=True, state=0.7))
    lay.append(dict(kind='push', at=(84.0, -22.0), color='black', size_mm=12.0))      # was yellow
    i_brk = len(lay)
    for i, a in enumerate(BREAKERS):
        lay.append(dict(kind='breaker', at=(-84.0 + 19.0 * i, -60.0), rating=str(a), state='tripped' if i == 5 else 'in'))
    lay.append(dict(kind='socket', at=(80.0, -60.0), style='circular', legend='DIAG'))
    for i, (word, col, lit) in enumerate(LAMPS):
        lay.append(dict(kind='label', at=(-40.0 + 14.0 * i, 47.5), text=word, cap_mm=2.6))
    root = panels.panel(lay, size_mm=PANEL_MM, finish='black', cap_mm=3.0, name="DASH_panel", collection=coll, seen_m=0.55,
                        wiring=False, seed=SEED,
                        parent=car, at=tuple(PF.translation), normal=tuple(PF.col[2][:3]), up=tuple(PF.col[1][:3]))
    kids = list(root.children_recursive)
    zmin = 0.0
    for o in kids:                                           # the plate: carbon, a little glossy
        if o.type == 'MESH' and o.parent == root and max(o.dimensions) > 0.15:
            o.data.materials.clear()
            o.data.materials.append(M["plate"])
            zmin = min(zmin, min((o.matrix_local @ Vector(c)).z for c in o.bound_box))
            o.name = "DASH_panel.plate" if not o.name.startswith("DASH_panel") else o.name
    # ---- the pod behind the plate
    g = Geo()
    depth = 0.085
    g.add(_rbox((PANEL_MM[0] / 1000 - 0.004, PANEL_MM[1] / 1000 - 0.004, depth), 0.006, 3), 0, Matrix.Translation((0, 0, zmin - depth / 2 - 0.0003)))
    hw_, hh_ = PANEL_MM[0] / 2000.0, PANEL_MM[1] / 2000.0
    g.add(_rbox((2 * hw_ + 0.012, 0.005, POD_BROW + 0.02), 0.0015, 2), 0, Matrix.Translation((0, hh_ + 0.0032, (POD_BROW - 0.02) / 2)))       # the brow over the plate
    for sx in (-1, 1):
        g.add(_rbox((0.005, 2 * hh_ + 0.008, 0.026), 0.0015, 2), 0, Matrix.Translation((sx * (hw_ + 0.0032), 0, -0.007)))                   # the cheeks
    g.add(_rbox((2 * hw_ + 0.012, 0.005, 0.024), 0.0015, 2), 0, Matrix.Translation((0, -hh_ - 0.0032, -0.008)))                              # the sill
    pod = g.make("DASH_panel_pod", [M["pod"]], coll, root)
    pod.modifiers.new("DASH_wn", 'WEIGHTED_NORMAL')
    # ---- guards: two wire hoops per toggle, one knocked sideways
    g = Geo()
    k = 0
    for yrow in TOGGLE_ROWS:
        for x in TOGGLE_X:
            for side in (-10.5, 10.5):
                g.add(_guard(x + side, yrow, bent=(k == BENT_GUARD), lean=0.11 * math.sin(1.7 * k + 0.4) + (0.16 if k in (2, 13) else 0.0), tall=1.0 + 0.05 * math.sin(2.9 * k)), 0)
                k += 1
    g.make("DASH_panel_guards", [M["steel"]], coll, root, sharp_deg=0)
    # ---- indicator lamps (our own: emitters named DASH_EMIT_*), one of another make
    g = Geo()
    slots = [M["chrome"], M["black_metal"], M["lamp_green"], M["lamp_amber"], M["red_lens"], M["green_lens"]]
    for i, (word, col, lit) in enumerate(LAMPS):
        T = Matrix.Translation(((-40.0 + 14.0 * i) / 1000.0, 0.0575, 0.0))
        lens = {'green': 2, 'amber': 3, 'red': 4}[col]
        if col == 'green' and not lit:
            lens = 5                                         # dark lens: until now every green lamp shone whatever LAMPS said
        if i == 3:                                           # the odd one: a bigger flat lens in a black bezel, fitted later
            g.add(_lathe([(0.0062, 0.0), (0.0062, 0.0022), (0.0054, 0.0030), (0.0046, 0.0030)], 20), 1, T)
            g.add(_lathe([(0.0046, 0.0024), (0.0044, 0.0029), (0.0, 0.0029)], 20), lens, T)
        else:
            g.add(_lathe([(0.0050, 0.0), (0.0050, 0.0016), (0.0043, 0.0026), (0.0034, 0.0026)], 20), 0, T)
            g.add(_lathe([(0.0034, 0.0020), (0.0033, 0.0036), (0.0027, 0.0048), (0.0015, 0.0055), (0.0, 0.0057)], 16), lens, T)
    g.make("DASH_panel_lamps", slots, coll, root, sharp_deg=50)

    tapes = []
    grounds = [(0.02, 0.02, 0.022), (0.030, 0.042, 0.105), (0.02, 0.02, 0.022), (0.02, 0.02, 0.022), (0.02, 0.02, 0.022), (0.028, 0.058, 0.036)]
    k = 0
    for r, yrow in enumerate(TOGGLE_ROWS):
        for i, x in enumerate(TOGGLE_X):
            word = TOGGLE_WORDS[r][i]
            at = ((x + float(rng.normal(0, 0.5))) / 1000.0, (yrow - 21.0 + float(rng.normal(0, 0.4))) / 1000.0, 0.00025)
            turn = float(rng.normal(0, 1.6))
            nm = "DASH_tape_%02d" % k
            if (r, i) == (0, 2):
                t = panels.handwriting("SPARE", tape_mm=(25.0, 11.0), tape='masking', seed=SEED + k, seen_m=0.55, name=nm, parent=root, at=at, turn_deg=turn + 3.0)
            elif (r, i) == (1, 3):
                t = panels.handwriting("TRIP 2", tape_mm=(25.0, 11.0), tape='white', seed=SEED + k, seen_m=0.55, name=nm, parent=root, at=at, turn_deg=turn - 2.0)
            elif k % 4 == 3:
                t = panels.label(word, cap_mm=3.6, kind='strip', ground=STRIP_GROUNDS[k % len(STRIP_GROUNDS)], wear=0.4, seed=SEED + k, seen_m=0.55, name=nm, parent=root, at=at, turn_deg=turn)
            elif k % 4 == 1:
                t = panels.label(word, cap_mm=3.8, kind='embossed', ground=grounds[k % len(grounds)], wear=0.35, seed=SEED + k, seen_m=0.55, name=nm,
                                 parent=root, at=at, turn_deg=turn)
            else:                                            # printed tape, white on black
                t = panels.label(word, cap_mm=3.5, kind='strip', ground=(0.022, 0.022, 0.024), ink=(0.60, 0.59, 0.55), wear=0.4, seed=SEED + k, seen_m=0.55, name=nm,
                                 parent=root, at=at, turn_deg=turn)
            tapes.append(t)
            k += 1
    for word, (x, y) in (("START", (56.0, 4.5)), ("WASH", (84.0, 4.0)), ("DIM", (56.0, -38.5)), ("RESET", (84.0, -34.5))):
        t = panels.label(word, cap_mm=3.4, kind='embossed' if k % 2 else 'strip', wear=0.35,
                         ground={"WASH": (0.030, 0.042, 0.105), "RESET": (0.20, 0.028, 0.024), "START": STRIP_GROUNDS[1], "DIM": STRIP_GROUNDS[2]}.get(word), seed=SEED + k, seen_m=0.55,
                         name="DASH_tape_%02d" % k, parent=root, at=(x / 1000.0, y / 1000.0, 0.00025), turn_deg=float(rng.normal(0, 1.8)))
        tapes.append(t)
        k += 1
    lifted = 0
    for t, corner in ((tapes[0], (1, 1)), (tapes[4], (-1, -1)), (tapes[6], (1, -1)), (tapes[11], (-1, 1)), (tapes[9], (1, 1))):
        if lifted < 4 and _lift_corner(t, corner, amount=0.0042, reach=0.0085):
            lifted += 1
    root["dash_tapes"], root["dash_lifted"] = len(tapes), lifted
    # ---- a strip of yellow tape marking the wiper switch
    g = Geo()
    L, Wd = 0.032, 0.0095
    v, f = [], []
    nx = 12
    for i in range(nx + 1):
        u = i / nx
        zz = 0.0003 + 0.00035 * math.sin(u * 9.0) ** 2 + (0.0035 * max(0.0, u - 0.82) / 0.18 if u > 0.82 else 0.0)
        v += [(-L / 2 + L * u, -Wd / 2, zz), (-L / 2 + L * u, Wd / 2, zz + 0.0002 * math.sin(u * 5))]
    for i in range(nx):
        f.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    g.add((v, f), 0, Matrix.Translation((TOGGLE_X[0] / 1000.0 - 0.0148, TOGGLE_ROWS[1] / 1000.0 + 0.002, 0.0)) @ Matrix.Rotation(math.radians(94.0), 4, 'Z'))
    yt = g.make("DASH_tape_yellow_mark", [M["tape_yellow"]], coll, root, sharp_deg=0)
    yt.modifiers.new("DASH_solid", 'SOLIDIFY').thickness = 0.00018
    # ---- screws of the pod's cheeks and four stand-offs to the face
    g = Geo()
    for sx in (-1, 1):
        for j, yy in enumerate((-0.055, 0.0, 0.055)):
            F = Matrix.Translation((sx * (PANEL_MM[0] / 2000 - 0.002), yy, zmin - 0.020 - 0.03 * (j % 2))) @ Matrix.Rotation(sx * math.pi / 2, 4, 'Y')
            _fastener(g, F, 'button', 0.0085, washer=(j != 1), chewed=(sx == -1 and j == 0), rng=rng)
    g.make("DASH_panel_pod_screws", [M["black_metal"], M["dark"], M["zinc"]], coll, root, sharp_deg=35)
    return root


# ================================================================== the display on the column
def display_frame():
    n = (-math.cos(DISPLAY_TILT), 0.0, math.sin(DISPLAY_TILT))
    up = (math.sin(DISPLAY_TILT), 0.0, math.cos(DISPLAY_TILT))
    return _frame((0, 0, 0), n, up)


def _screen_picture():
    """The six pages of the screen side by side (N, then gear 1..5): one packed picture, row 0 at the bottom."""
    name = "DASH_screen_pages"
    img = bpy.data.images.get(name)
    if img is not None:
        return img
    PP = 7.0
    w, h = int(SCREEN_MM[0] * PP), int(SCREEN_MM[1] * PP)

    def stamp(rgb, text, face, cap, x, y, color, align='center'):
        cov, bw, bh, _ = panels._block(text, face, cap, PP, margin=0.08)
        hh, ww = cov.shape
        x0 = int(x * PP - (ww / 2 if align == 'center' else ww if align == 'right' else 0))
        y0 = int(y * PP - hh / 2)
        x0, y0 = max(0, min(w - ww, x0)), max(0, min(h - hh, y0))
        for c in range(3):
            rgb[y0:y0 + hh, x0:x0 + ww, c] = rgb[y0:y0 + hh, x0:x0 + ww, c] * (1 - cov) + color[c] * cov

    def rect(rgb, x0, y0, x1, y1, color):
        rgb[int(y0 * PP):int(y1 * PP), int(x0 * PP):int(x1 * PP), :] = color

    rows = []
    white, grey, chip = SCREEN_WHITE, (0.46, 0.50, 0.53), (0.15, 0.18, 0.215)
    for gear, (water_c, oil_c, _f) in ((g_, t_) for t_ in TEMPS for g_ in range(0, 6)):
        if gear == 0:
            pages = []
            rows.append(pages)
        rgb = np.zeros((h, w, 3), np.float32) + np.array(SCREEN_BLACK, np.float32)
        rect(rgb, 2.0, 7.5, 44.0, 54.0, (0.035, 0.04, 0.05))
        rect(rgb, 2.6, 8.1, 43.4, 53.4, SCREEN_BLACK)
        stamp(rgb, str(gear) if gear else 'N', 'sans-bold', 37.0, 23.0, 30.5, white)
        rect(rgb, 48.0, 45.5, 94.0, 52.5, chip)
        stamp(rgb, "WATER", 'sans-semibold', 3.6, 49.5, 49.0, white, 'left')
        stamp(rgb, "C", 'sans', 3.0, 92.5, 49.0, grey, 'right')
        stamp(rgb, str(water_c), 'sans-bold', 10.5, 92.5, 37.5, white, 'right')
        rect(rgb, 48.0, 22.5, 94.0, 29.5, chip)
        stamp(rgb, "OIL", 'sans-semibold', 3.6, 49.5, 26.0, white, 'left')
        stamp(rgb, "C", 'sans', 3.0, 92.5, 26.0, grey, 'right')
        stamp(rgb, str(oil_c), 'sans-bold', 10.5, 92.5, 14.5, white, 'right')
        rect(rgb, 0.0, 0.0, 96.0, 5.6, (0.05, 0.055, 0.06))                       # the row of pages along the bottom
        rect(rgb, 48.0, 0.0, 72.0, 5.6, tuple(0.82 * c for c in SCREEN_WHITE))
        for word, x, col in (("ROAD", 12.0, grey), ("LINK", 36.0, grey), ("STAGE", 60.0, (0.02, 0.02, 0.02)), ("SERV", 84.0, grey)):
            stamp(rgb, word, 'sans-semibold', 2.9, x, 2.8, col)
        rect(rgb, 2.0, 55.2, 30.0, 55.6, (0.10, 0.55, 0.16))                      # a thin status line
        pages.append(rgb)
    arr = np.concatenate([np.concatenate(pg, axis=1) for pg in rows], axis=0)     # one row of six gear pages per pair of temperatures, the first pair at the bottom
    rgba = np.concatenate([arr, np.ones(arr.shape[:2] + (1,), np.float32)], axis=2)
    img = bpy.data.images.new(name, arr.shape[1], arr.shape[0], alpha=False)
    img.colorspace_settings.name = 'sRGB'
    img.pixels.foreach_set(np.clip(rgba, 0, 1).astype(np.float32).ravel())
    img.pack()
    return img


def _screen_material():
    name = "DASH_EMIT_display"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    N = nt.nodes.new
    uv = N("ShaderNodeUVMap")
    sep = N("ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs["UV"], sep.inputs[0])
    at = N("ShaderNodeAttribute")
    at.attribute_type, at.attribute_name = 'OBJECT', "gear"
    rnd = N("ShaderNodeMath"); rnd.operation = 'ROUND'
    nt.links.new(at.outputs["Fac"], rnd.inputs[0])
    lo = N("ShaderNodeMath"); lo.operation = 'MAXIMUM'; lo.inputs[1].default_value = 0.0
    hi = N("ShaderNodeMath"); hi.operation = 'MINIMUM'; hi.inputs[1].default_value = 5.0
    nt.links.new(rnd.outputs[0], lo.inputs[0])
    nt.links.new(lo.outputs[0], hi.inputs[0])
    sub = N("ShaderNodeMath"); sub.operation = 'SUBTRACT'; sub.inputs[1].default_value = 0.0     # the page: 0 (N, should the data ever say neutral), 1..5
    nt.links.new(hi.outputs[0], sub.inputs[0])
    add = N("ShaderNodeMath"); add.operation = 'ADD'
    nt.links.new(sep.outputs["X"], add.inputs[0])
    nt.links.new(sub.outputs[0], add.inputs[1])
    div = N("ShaderNodeMath"); div.operation = 'DIVIDE'; div.inputs[1].default_value = 6.0
    nt.links.new(add.outputs[0], div.inputs[0])
    comb = N("ShaderNodeCombineXYZ")
    nt.links.new(div.outputs[0], comb.inputs["X"])
    nt.links.new(sep.outputs["Y"], comb.inputs["Y"])
    tex = N("ShaderNodeTexImage")
    tex.image = _screen_picture()
    tex.interpolation, tex.extension = 'Cubic', 'EXTEND'
    nt.links.new(comb.outputs[0], tex.inputs["Vector"])
    # the cover glass: finger marks and a wipe, as a roughness that is not one number
    tc = N("ShaderNodeTexCoord")
    n1 = N("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 38.0; n1.inputs["Detail"].default_value = 4.0
    n1.inputs["Distortion"].default_value = 1.6
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    vor = N("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 52.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    pr = N("ShaderNodeMapRange"); pr.inputs["From Min"].default_value = 0.0; pr.inputs["From Max"].default_value = 0.55
    pr.inputs["To Min"].default_value = 1.0; pr.inputs["To Max"].default_value = 0.0
    nt.links.new(vor.outputs["Distance"], pr.inputs["Value"])
    mul = N("ShaderNodeMath"); mul.operation = 'MULTIPLY'
    nt.links.new(pr.outputs["Result"], mul.inputs[0])
    nt.links.new(n1.outputs["Fac"], mul.inputs[1])
    ro = N("ShaderNodeMapRange"); ro.inputs["From Min"].default_value = 0.18; ro.inputs["From Max"].default_value = 0.55
    ro.inputs["To Min"].default_value = 0.06; ro.inputs["To Max"].default_value = 0.42
    nt.links.new(mul.outputs[0], ro.inputs["Value"])
    nt.links.new(ro.outputs["Result"], b.inputs["Roughness"])
    b.inputs["IOR"].default_value = 1.5
    sm = N("ShaderNodeMapRange"); sm.inputs["From Min"].default_value = 0.20; sm.inputs["From Max"].default_value = 0.60     # 0 clean .. 1 greasy
    nt.links.new(mul.outputs[0], sm.inputs["Value"])

    def mth(op, a, c=None):
        n = N("ShaderNodeMath")
        n.operation = op
        for k, val in enumerate((a, c)):
            if val is None:
                continue
            if isinstance(val, (int, float)):
                n.inputs[k].default_value = val
            else:
                nt.links.new(val, n.inputs[k])
        return n.outputs[0]


    val = N("ShaderNodeValue")
    val.name = "DASH_temps"
    nt.links.new(mth('DIVIDE', mth('ADD', sep.outputs["Y"], val.outputs[0]), float(len(TEMPS))), comb.inputs["Y"])
    try:
        for k, (_w, _o, f0) in enumerate(TEMPS):
            val.outputs[0].default_value = float(k)
            val.outputs[0].keyframe_insert("default_value", frame=int(f0))
        import craft
        for fc in craft.curves(nt):
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'
    except Exception as e:                                    # said, not hidden: the display then shows the first pair throughout
        print("DASH WARNING: the temperatures stay as they are (%s)" % (e,))
    fine = N("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 900.0; fine.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], fine.inputs["Vector"])
    grease = sm.outputs["Result"]
    for cu, cv, ra, rb, rot in FINGER_PRINTS:                 # each an oval of skin grease, in millimetres on the glass
        xm = mth('MULTIPLY', mth('SUBTRACT', sep.outputs["X"], cu), SCREEN_MM[0])
        ym = mth('MULTIPLY', mth('SUBTRACT', sep.outputs["Y"], cv), SCREEN_MM[1])
        xr = mth('ADD', mth('MULTIPLY', xm, math.cos(rot)), mth('MULTIPLY', ym, math.sin(rot)))
        yr = mth('SUBTRACT', mth('MULTIPLY', ym, math.cos(rot)), mth('MULTIPLY', xm, math.sin(rot)))
        d = mth('SQRT', mth('ADD', mth('POWER', mth('DIVIDE', xr, ra), 2.0), mth('POWER', mth('DIVIDE', yr, rb), 2.0)))
        blob = N("ShaderNodeMapRange"); blob.interpolation_type = 'SMOOTHSTEP'
        blob.inputs["From Min"].default_value = 0.55; blob.inputs["From Max"].default_value = 1.05
        blob.inputs["To Min"].default_value = 1.0; blob.inputs["To Max"].default_value = 0.0
        nt.links.new(d, blob.inputs["Value"])
        pr_ = mth('MULTIPLY', blob.outputs["Result"], mth('ADD', mth('MULTIPLY', fine.outputs["Fac"], 0.7), 0.45))
        grease = mth('MAXIMUM', grease, pr_)
    veil = N("ShaderNodeMixRGB"); veil.inputs["Color1"].default_value = (0.006, 0.006, 0.007, 1.0); veil.inputs["Color2"].default_value = (0.105, 0.100, 0.092, 1.0)
    nt.links.new(grease, veil.inputs["Fac"])
    nt.links.new(veil.outputs["Color"], b.inputs["Base Color"])
    glow = N("ShaderNodeMixRGB"); glow.blend_type = 'ADD'; glow.inputs["Fac"].default_value = 1.0
    haze = N("ShaderNodeMixRGB")                                                         # the backlight that leaks through black; grease scatters more of it
    haze.inputs["Color1"].default_value = (0.010, 0.012, 0.017, 1.0); haze.inputs["Color2"].default_value = (0.075, 0.075, 0.072, 1.0)
    nt.links.new(grease, haze.inputs["Fac"])
    nt.links.new(haze.outputs["Color"], glow.inputs["Color2"])
    nt.links.new(tex.outputs["Color"], glow.inputs["Color1"])
    dimr = N("ShaderNodeMapRange"); dimr.inputs["To Min"].default_value = 1.0; dimr.inputs["To Max"].default_value = 0.62
    nt.links.new(grease, dimr.inputs["Value"])
    dm = N("ShaderNodeMixRGB"); dm.blend_type = 'MULTIPLY'; dm.inputs["Fac"].default_value = 1.0
    nt.links.new(glow.outputs["Color"], dm.inputs["Color1"])
    nt.links.new(dimr.outputs["Result"], dm.inputs["Color2"])
    nt.links.new(dm.outputs["Color"], b.inputs["Emission Color"])

    du, dv = mth('SUBTRACT', sep.outputs["X"], 0.47), mth('SUBTRACT', sep.outputs["Y"], 0.56)
    r2 = mth('ADD', mth('MULTIPLY', mth('MULTIPLY', du, du), 2.3), mth('MULTIPLY', mth('MULTIPLY', dv, dv), 1.7))
    fall = mth('MULTIPLY', mth('SUBTRACT', 1.0, mth('MULTIPLY', r2, SCREEN_FALL)), DISPLAY_LEVEL)
    nt.links.new(fall, b.inputs["Emission Strength"])
    m.diffuse_color = (0.02, 0.02, 0.025, 1.0)
    return m


def _shift_material():
    name = "DASH_EMIT_shift"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    N = nt.nodes.new
    uv = N("ShaderNodeUVMap")
    sep = N("ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs["UV"], sep.inputs[0])
    # each lamp's own threshold and colour: two stepped ramps along the row (UV.x = (k + 0.5) / SHIFT_LAMPS), one step
    # a lamp; the first holds SHIFT_RPM[k] in its alpha, scaled to 0..1 between the table's lowest and highest
    lo, hi = min(SHIFT_RPM), max(SHIFT_RPM)
    tab = N("ShaderNodeValToRGB")
    tab.color_ramp.interpolation = 'CONSTANT'
    ramp = N("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = 'CONSTANT'
    for cr in (tab.color_ramp, ramp.color_ramp):
        cr.elements[0].position, cr.elements[1].position = 0.0, 1.0 / SHIFT_LAMPS
    for k in range(SHIFT_LAMPS):
        te = tab.color_ramp.elements[k] if k < 2 else tab.color_ramp.elements.new(float(k) / SHIFT_LAMPS)
        v = (SHIFT_RPM[k] - lo) / (hi - lo)
        te.color = (v, v, v, v)
        ce = ramp.color_ramp.elements[k] if k < 2 else ramp.color_ramp.elements.new(float(k) / SHIFT_LAMPS)
        ce.color = tuple(SHIFT_RGB[SHIFT_COLOURS[k]]) + (1.0,)
    nt.links.new(sep.outputs["X"], tab.inputs["Fac"])
    thr = N("ShaderNodeMath"); thr.operation = 'MULTIPLY_ADD'; thr.inputs[1].default_value = hi - lo; thr.inputs[2].default_value = lo
    nt.links.new(tab.outputs["Alpha"], thr.inputs[0])
    at = N("ShaderNodeAttribute")
    at.attribute_type, at.attribute_name = 'OBJECT', "revs"
    gt = N("ShaderNodeMath"); gt.operation = 'GREATER_THAN'
    nt.links.new(at.outputs["Fac"], gt.inputs[0])
    nt.links.new(thr.outputs[0], gt.inputs[1])
    nt.links.new(sep.outputs["X"], ramp.inputs["Fac"])
    dim = N("ShaderNodeMixRGB"); dim.blend_type = 'MULTIPLY'; dim.inputs["Fac"].default_value = 1.0
    dim.inputs["Color2"].default_value = (0.05, 0.05, 0.05, 1.0)
    nt.links.new(ramp.outputs["Color"], dim.inputs["Color1"])
    nt.links.new(dim.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Emission Color"])
    st = N("ShaderNodeMath"); st.operation = 'MULTIPLY'; st.inputs[1].default_value = SHIFT_LEVEL
    nt.links.new(gt.outputs[0], st.inputs[0])
    nt.links.new(st.outputs[0], b.inputs["Emission Strength"])
    b.inputs["Roughness"].default_value = 0.22
    _hot_core(m, rim=0.45, power=1.5)
    m.diffuse_color = (0.05, 0.03, 0.02, 1.0)
    return m


def display_unit(car, coll, M, rng):
    """The display on the column: housing, bezel, four buttons, the screen and ten shift lamps, a bracket, a lead."""
    rig = bpy.data.objects["RIG_display"]
    DF = display_frame()
    hx, hy, hz = HOUSING
    sw, sh = SCREEN_MM[0] / 1000.0, SCREEN_MM[1] / 1000.0
    sx, sy = SCREEN_AT
    g = Geo()
    g.add(_rbox(HOUSING, 0.0045, 3), 0, Matrix.Translation((0, 0, -hz / 2)))
    # the bezel round the screen: a raised frame
    o, i_ = 0.0042, 0.0
    ring_o = [(sx - sw / 2 - o, sy - sh / 2 - o), (sx + sw / 2 + o, sy - sh / 2 - o), (sx + sw / 2 + o, sy + sh / 2 + o), (sx - sw / 2 - o, sy + sh / 2 + o)]
    ring_i = [(sx - sw / 2, sy - sh / 2), (sx + sw / 2, sy - sh / 2), (sx + sw / 2, sy + sh / 2), (sx - sw / 2, sy + sh / 2)]
    v = [(x, y, 0.0) for x, y in ring_o] + [(x * 1.0, y, 0.0016) for x, y in ring_o] + [(x, y, 0.0016) for x, y in ring_i] + [(x, y, 0.0002) for x, y in ring_i]
    f = []
    for a in range(4):
        b = (a + 1) % 4
        f += [(a, b, 4 + b, 4 + a), (4 + a, 4 + b, 8 + b, 8 + a), (8 + a, 8 + b, 12 + b, 12 + a)]
    g.add((v, f), 0)
    # four buttons down the left side, each in a pale ring
    for k in range(4):
        T = Matrix.Translation((-hx / 2 + 0.0105, -0.0265 + 0.0177 * k, 0.0))
        g.add(_lathe([(0.0050, 0.0), (0.0050, 0.0007 + 0.0003 * (k % 2)), (0.0044, 0.0011 + 0.0003 * (k % 2)), (0.0, 0.0012 + 0.0003 * (k % 2))], 20), 1, T)
    # the dark window strip of the shift lamps along the top edge
    ly = sy + sh / 2 + 0.0105
    g.add(_rbox((sw + 0.006, 0.0085, 0.0012), 0.0004, 1), 3, Matrix.Translation((sx, ly, 0.0005)))
    # four screws in the corners
    for cx in (-1, 1):
        for cyy in (-1, 1):
            _fastener(g, Matrix.Translation((cx * (hx / 2 - 0.0052), cyy * (hy / 2 - 0.0052), 0.0)), 'button', 0.0046, rng=rng, mats=(4, 5, 4))
    housing = g.make("DASH_display_housing", [M["alu"], M["button"], M["ring"], M["dark"], M["black_metal"], M["dark"]], coll, rig, DF, sharp_deg=35)
    # ---- the emitters: the screen (UV 0..1) and ten lenses (UV.x = its place in the row)
    verts = [(sx - sw / 2, sy - sh / 2, 0.0004), (sx + sw / 2, sy - sh / 2, 0.0004), (sx + sw / 2, sy + sh / 2, 0.0004), (sx - sw / 2, sy + sh / 2, 0.0004)]
    faces = [(0, 1, 2, 3)]
    uvs = [[(0, 0), (1, 0), (1, 1), (0, 1)]]
    mats = [0]
    pitch = sw / SHIFT_LAMPS
    for k in range(SHIFT_LAMPS):
        lv, lf = _lathe([(0.00235, 0.0), (0.00235, 0.0005), (0.0019, 0.0010), (0.0011, 0.0013), (0.0003, 0.0014)], 14)
        lf = lf + [tuple(range(4 * 14, 5 * 14))]
        T = Matrix.Translation((sx - sw / 2 + (k + 0.5) * pitch, ly, 0.0008))
        b0 = len(verts)
        verts += [tuple(T @ p) for p in lv]
        faces += [tuple(i + b0 for i in q) for q in lf]
        uvs += [[((k + 0.5) / SHIFT_LAMPS, 0.5)] * len(q) for q in lf]
        mats += [1] * len(lf)
    me = bpy.data.meshes.new("DASH_display")
    me.from_pydata(verts, [], faces)
    me.materials.append(_screen_material())
    me.materials.append(_shift_material())
    me.polygons.foreach_set("material_index", mats)
    uvl = me.uv_layers.new(name="UVMap")
    flat = [c for poly in uvs for uvc in poly for c in uvc]
    uvl.data.foreach_set("uv", flat)
    me.update()
    if COVER_AGE > 0:
        try:
            wear.on_clear(me.materials[0], COVER_AGE, seed=SEED + 21, dust=0.45 * COVER_AGE)
        except Exception as e:
            print("DASH WARNING: the cover glass stays clean (%s)" % (e,))
    scr = bpy.data.objects.new("DASH_display", me)
    coll.objects.link(scr)
    scr.parent = rig
    scr.matrix_basis = DF
    for prop in ("gear", "revs"):                            # the data, copied without Python: a SUM of one Single Property
        scr[prop] = float(rig[prop])
        fc = scr.driver_add('["%s"]' % prop)
        fc.driver.type = 'SUM'
        var = fc.driver.variables.new()
        var.name, var.type = prop, 'SINGLE_PROP'
        var.targets[0].id = rig
        var.targets[0].data_path = '["%s"]' % prop
    # ---- the bracket: a bent alloy strap from the back of the housing to the dash top, two bolts
    g = Geo()
    back = DF @ Vector((0.0, -0.012, -hz))
    for side in (-0.034, 0.034):
        a = DF @ Vector((side, -0.012, -hz - 0.0015))
        dy = W.DISPLAY_C[1] - side
        xb = TOP_REAR[0] + LIP_R + 0.022
        foot = Vector((xb - W.DISPLAY_C[0], -side, float(top_z(xb, dy)) + 0.0022 - W.DISPLAY_C[2]))
        knee = Vector((TOP_REAR[0] - 0.012 - W.DISPLAY_C[0], -side, foot.z + 0.004))
        toe = foot + Vector((0.030, 0, 0.0025))
        pts = _chaikin([a, a + (knee - a) * 0.5 + Vector((0, 0, 0.004)), knee, foot, toe], 1)
        g.add(_tube(pts, 0.0105, 8, squash=((0.35, 0, 1), 0.16)), 0)
        F = _frame(foot + (toe - foot) * 0.55 + Vector((0, 0, 0.0018)), (-0.08, 0, 1), (0, 1, 0))
        _fastener(g, F, 'button', 0.0085, washer=True, chewed=(side > 0), rng=rng, mats=(1, 2, 3))
    g.make("DASH_display_bracket", [M["alu"], M["black_metal"], M["dark"], M["zinc"]], coll, rig, sharp_deg=40)


    g = Geo()
    p0 = DF @ Vector((0.0, -0.004, -hz))
    ax = Vector((math.cos(DISPLAY_TILT), 0, -math.sin(DISPLAY_TILT)))
    gy = W.DISPLAY_C[1]
    gx = float(roll_x(gy)) - float(lip_r(gy)) + 0.0011
    gz = float(top_z(roll_x(gy), gy)) - float(lip_r(gy)) - 0.008
    end = Vector((gx, gy, gz)) - Vector(W.DISPLAY_C)
    pts = [p0, p0 + ax * 0.012, p0 + ax * 0.024, end + Vector((-0.007, 0, 0.0005)), end + Vector((-0.002, 0, 0)), end + Vector((0.004, 0, 0))]
    g.add(_tube(_chaikin(pts, 3), 0.0034, 8), 0)
    g.add(_lathe([(0.0058, 0.0), (0.0058, 0.012), (0.0045, 0.020), (0.0036, 0.022)], 12), 1, _frame(p0, tuple(ax), (0, 1, 0)))
    g.add(_lathe([(0.0105, 0.0), (0.0105, 0.0016), (0.0085, 0.0034), (0.0040, 0.0034)], 16), 1, _frame(end, (-1, 0, -0.08), (0, 1, 0)))
    g.make("DASH_display_lead", [M["cable"], M["rubber"]], coll, rig, sharp_deg=45)
    return scr, housing


# ================================================================== the intercom box
def intercom(car, coll, M, rng):
    """A small amplifier box on the face, right of the panel: two knobs, a lamp, a strip label, two leads."""
    y0, z0 = -0.335, 0.705
    F = _frame(face_point(y0, z0, 0.004), FACE_N, (0, 0, 1)) @ Matrix.Rotation(math.radians(-3.0), 4, 'Z')
    root = bpy.data.objects.new("DASH_intercom", None)
    root.empty_display_size = 0.02
    coll.objects.link(root)
    root.parent = car
    root.matrix_basis = F
    bx, by, bz = 0.118, 0.066, 0.030
    g = Geo()
    g.add(_rbox((bx, by, bz), 0.0028, 2), 0, Matrix.Translation((0, 0, bz / 2 + 0.003)))
    g.add(_rbox((bx + 0.034, 0.040, 0.003), 0.0008, 1), 1, Matrix.Translation((0, 0, 0.0015)))     # its mounting plate with ears
    for sx in (-1, 1):
        _fastener(g, Matrix.Translation((sx * (bx / 2 + 0.009), 0.0, 0.003)), 'pan', 0.008, washer=True, chewed=(sx == 1), rng=rng, mats=(2, 3, 2))
    for sx in (-1, 1):
        for sy in (-1, 1):
            _fastener(g, Matrix.Translation((sx * (bx / 2 - 0.006), sy * (by / 2 - 0.006), bz + 0.003)), 'pan', 0.0048, rng=rng, mats=(4, 3, 4))
    # a lamp and two jack collars on the lower edge
    g.add(_lathe([(0.0030, 0.0), (0.0030, 0.0012), (0.0022, 0.0030), (0.0, 0.0034)], 12), 5, Matrix.Translation((0.044, 0.018, bz + 0.003)))
    box = g.make("DASH_intercom_box", [M["box"], M["alu_bare"], M["zinc"], M["dark"], M["black_metal"], M["lamp_green"]], coll, root, sharp_deg=35)
    box.modifiers.new("DASH_wn", 'WEIGHTED_NORMAL')
    for k, (x, word) in enumerate(((-0.030, "VOL"), (0.008, "VOX"))):
        panels.knob(state=0.35 + 0.3 * k, size_mm=15.0, name="DASH_intercom_knob_%d" % k, parent=root, at=(x, -0.004, bz + 0.003), collection=coll)
        panels.label(word, cap_mm=2.8, seed=SEED + 40 + k, seen_m=0.55, name="DASH_intercom_legend_%d" % k, parent=root, at=(x, 0.0215, bz + 0.0032), collection=coll)
    panels.label("CREW 2", cap_mm=3.2, kind='strip', seed=SEED + 44, seen_m=0.55, name="DASH_intercom_strip", parent=root, at=(0.036, -0.021, bz + 0.0033),
                 turn_deg=-4.0, collection=coll)
    # two leads from its lower side: down and away under the dash
    g = Geo()
    for k, (x, col, r) in enumerate(((-0.030, 0, 0.0030), (0.022, 1, 0.0024))):
        a = F @ Vector((x, -by / 2, bz / 2 + 0.003))
        g.add(_lathe([(0.0052, 0.0), (0.0052, 0.010), (0.0040, 0.016), (r, 0.018)], 12), 2, _frame(a, F.to_3x3() @ Vector((0, -1, 0)), F.to_3x3() @ Vector((0, 0, 1))))
        b = face_point(y0 + x + 0.03 * (k - 0.5), W.DASH_FACE_Z + 0.02, 0.012)
        c = Vector((FACE_BOTTOM_X + 0.004, y0 + x + 0.07 * (1 - 2 * k), W.DASH_FACE_Z - 0.026))
        d = c + Vector((0.03, 0.05 * (1 - 2 * k), 0.0))
        pts = _chaikin([a, a + (F.to_3x3() @ Vector((0, -0.022, 0.002))), (a + b) / 2 + (F.to_3x3() @ Vector((0.01 * (1 - 2 * k), 0, 0.012))), b, c, d], 3)
        g.add(_tube(pts, r, 8), col)
    g.make("DASH_intercom_leads", [M["cable"], M["cable_grey"], M["black_metal"]], coll, car, sharp_deg=45)
    return root


# ================================================================== the co-driver's trip meter (switched off: a test run, driver alone)
def trip_meter(car, coll, M, rng):
    """A trip meter on the passenger side of the face: a box on a plate, two dark windows, five keys, its lead. Off."""
    y0, z0 = -0.520, 0.672
    F = _frame(face_point(y0, z0, 0.004), FACE_N, (0, 0, 1)) @ Matrix.Rotation(math.radians(1.5), 4, 'Z') @ Matrix.Rotation(math.radians(-9.0), 4, 'X')
    root = bpy.data.objects.new("DASH_trip", None)
    root.empty_display_size = 0.02
    coll.objects.link(root)
    root.parent = car
    root.matrix_basis = F
    bx, by, bz = 0.168, 0.064, 0.036
    g = Geo()
    g.add(_rbox((bx, by, bz), 0.0035, 2), 0, Matrix.Translation((0, 0, bz / 2 + 0.0105)))
    g.add(_rbox((bx + 0.005, by + 0.004, 0.0045), 0.0012, 1), 7, Matrix.Translation((0.0008, -0.0006, 0.0105)) @ Matrix.Rotation(math.radians(0.8), 4, 'Z'))
    for cx, cy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        _fastener(g, Matrix.Translation((cx * (bx / 2 - 0.0062), cy * (by / 2 - 0.0058), bz + 0.0105)), 'pan', 0.0052, chewed=(cx, cy) == (1, -1), rng=rng, mats=(4, 3, 4))
    g.add(_rbox((bx - 0.03, 0.046, 0.003), 0.0008, 1), 1, Matrix.Translation((0, 0.004, 0.0015)))                 # the plate on the face
    for sx in (-1, 1):                                                                                          # two stand-offs, so it leans up to its reader
        g.add(_lathe([(0.0045, 0.003), (0.0045, 0.012), (0.0, 0.012)], 10), 1, Matrix.Translation((sx * 0.05, 0.0, 0.0)))
        _fastener(g, Matrix.Translation((sx * 0.062, 0.018, 0.003)), 'pan', 0.0075, rng=rng, mats=(4, 3, 4))
    top = bz + 0.0105
    for k, x in enumerate((-0.041, 0.036)):                                                                     # the windows: dark glass in a shallow frame
        g.add(_rbox((0.066, 0.025, 0.0016), 0.0006, 1), 2, Matrix.Translation((x, 0.011, top + 0.0002)))
        g.add(_rbox((0.060, 0.020, 0.0004), 0.0, 1), 5, Matrix.Translation((x, 0.011, top + 0.0011)))
    for k in range(5):                                                                                          # keys, worn
        rk, hk = (0.0052, 0.0052, 0.0044, 0.0061, 0.0050)[k], (0.0019, 0.0014, 0.0024, 0.0019, 0.0028)[k]
        g.add(_lathe([(rk, 0.0), (rk, hk), (rk * 0.8, hk + 0.0007), (0.0, hk + 0.0008)], 14), 6 if k == 4 else (8 if k == 2 else 3),
              Matrix.Translation((-0.066 + 0.024 * k + float(rng.normal(0, 0.0006)), -0.018 + float(rng.normal(0, 0.0005)), top)))
    box = g.make("DASH_trip_box", [M["box"], M["alu_bare"], M["abs"], M["button"], M["zinc"], M["glass_dark"], M["red_lens"], M["foam"], M["key_grey"]], coll, root, sharp_deg=35)
    box.modifiers.new("DASH_wn", 'WEIGHTED_NORMAL')
    for k, (x, word) in enumerate(((-0.041, "TOTAL"), (0.036, "STAGE"))):
        panels.label(word, cap_mm=2.4, seed=SEED + 70 + k, seen_m=0.55, name="DASH_trip_legend_%d" % k, parent=root, at=(x, -0.0055, top + 0.0003), collection=coll)
    panels.label("TRIP 1", cap_mm=3.2, kind='embossed', ground=(0.02, 0.02, 0.022), seed=SEED + 73, seen_m=0.55, name="DASH_trip_tape", parent=root,
                 at=(0.062, -0.0185, top + 0.0003), turn_deg=2.5, collection=coll)
    try:
        for k, word in enumerate(("SET", "CAL", "DIST", "+/-", "CLR")):
            panels.label(word, cap_mm=1.7, wear=0.3, seed=SEED + 75 + k, seen_m=0.55, name="DASH_trip_key_legend_%d" % k, parent=root,
                         at=(-0.066 + 0.024 * k, -0.0275, top + 0.0003), collection=coll)
        for k, (x, word) in enumerate(((-0.041, "000.00"), (0.036, "00.00"))):                                  # the dead crystal still shows its figures as a shade
            panels.label(word, cap_mm=11.0, ink=(0.030, 0.034, 0.030), wear=0.0, seed=SEED + 81 + k, seen_m=0.55, name="DASH_trip_ghost_%d" % k, parent=root,
                         at=(x, 0.011, top + 0.0014), collection=coll)
    except Exception as e:
        print("DASH note: trip legends left out (%s)" % (e,))
    g = Geo()                                                                                                   # its lead: out of the right end, down under the edge
    a = F @ Vector((bx / 2, -0.012, bz / 2 + 0.0105))
    ex = F.to_3x3() @ Vector((1, 0, 0))
    g.add(_lathe([(0.0048, 0.0), (0.0048, 0.009), (0.0036, 0.014), (0.0028, 0.016)], 12), 1, _frame(a, ex, (0, 0, 1)))
    b = face_point(y0 - 0.125, W.DASH_FACE_Z + 0.03, 0.010)
    c = Vector((FACE_BOTTOM_X + 0.002, y0 - 0.10, W.DASH_FACE_Z - 0.022))
    pts = _chaikin([a, a + ex * 0.024, a + ex * 0.04 + Vector((0, 0, -0.02)), b, c, c + Vector((0.03, 0.03, 0.0))], 3)
    g.add(_tube(pts, 0.0026, 8), 0)
    g.make("DASH_trip_lead", [M["cable"], M["black_metal"]], coll, car, sharp_deg=45)
    return root


# ================================================================== loom and connectors under the dash
def _connector(g, F, kind, rng):
    """A plug-and-socket pair on its pigtail: 'block' (moulded nylon, a latch) or 'round' (a knurled ring)."""
    if kind == 'block':
        w, h = float(rng.uniform(0.016, 0.026)), float(rng.uniform(0.010, 0.014))
        g.add(_rbox((w, h, 0.020), 0.0012, 1), 0, F @ Matrix.Translation((0, 0, 0.010)))
        g.add(_rbox((w * 0.9, h * 0.88, 0.016), 0.0010, 1), 1, F @ Matrix.Translation((0, 0, 0.0275)))
        g.add(_rbox((w * 0.34, 0.003, 0.012), 0.0006, 1), 0, F @ Matrix.Translation((0, h / 2 + 0.001, 0.021)))
    else:
        r = float(rng.uniform(0.0075, 0.0105))
        g.add(_lathe([(r * 0.8, 0.0), (r * 0.8, 0.012), (r, 0.013), (r, 0.022), (r * 0.86, 0.023), (r * 0.86, 0.036), (r * 0.5, 0.044), (r * 0.36, 0.046)], 14), 2, F)


def under_dash(car, coll, M, rng, Wm):
    """The loom that hangs under the lower edge of the face, what branches off it, connectors and cable ties."""
    zf = W.DASH_FACE_Z
    g = Geo()
    # the main loom: hung from the flange by clips, sagging between them
    clips = [-0.66, -0.47, -0.25, -0.06, 0.12, 0.27]
    main = []
    for a, b in zip(clips[:-1], clips[1:]):
        n = 9
        sag = LOOM_SAG * float(rng.uniform(0.007, 0.017))
        for i in range(n):
            u = i / n
            main.append(Vector((FACE_BOTTOM_X - 0.001 + 0.004 * math.sin(7 * (a + u)), a + (b - a) * u, zf - 0.016 - sag * 4 * u * (1 - u))))
    main.append(Vector((FACE_BOTTOM_X + 0.004, clips[-1], zf - 0.016)))
    main += [Vector((FACE_BOTTOM_X + 0.03, clips[-1] + 0.02, zf - 0.012)), Vector((FACE_BOTTOM_X + 0.07, clips[-1] + 0.025, zf + 0.02))]
    main = _chaikin(main, 1)
    g.add(_tube(main, 0.0088, 10), 0)
    # a thinner grey cable that follows it loosely
    side = [p + Vector((-0.006 + 0.005 * math.sin(i * 0.45), 0, -0.008 - 0.005 * math.sin(i * 0.31 + 1.0) ** 2)) for i, p in enumerate(main[2:-6])]
    g.add(_tube(side, 0.0027, 6), 1)
    # branches that come over the edge and go up the face (to the pod's cheek and to the right-hand end)
    for k, (yb, yt, zt, r) in enumerate(((-0.215, -0.168, 0.640, 0.0048), (0.105, 0.062, 0.655, 0.0042), (-0.52, -0.56, 0.69, 0.0036))):
        a = Vector((FACE_BOTTOM_X, yb, zf - 0.027))
        e = face_point(yt, zt, 0.006)
        pts = [a, a + Vector((-0.012, (yt - yb) * 0.2, 0.004)), face_point(yb + (yt - yb) * 0.35, zf + 0.012, r + 0.004), face_point(yb + (yt - yb) * 0.8, (zf + zt) / 2, r + 0.002), e,
               e + Vector((0.02, (yt - yb) * 0.1, 0.004))]
        g.add(_tube(_chaikin(pts, 3), r, 8), 0 if k != 2 else 1)
        gm = _frame(face_point(yt, zt, 0.0), FACE_N, (0, 0, 1))
        g.add(_lathe([(r + 0.006, 0.0), (r + 0.006, 0.002), (r + 0.004, 0.0045), (r + 0.0005, 0.0045)], 14), 3, gm)       # a grommet where it goes in
    # clips: a P-clip strap round the loom at each hanging point, a screw into the flange
    for yc in clips:
        c = Vector((FACE_BOTTOM_X - 0.001 + 0.004 * math.sin(7 * yc), yc, zf - 0.016))
        g.add(_tube([c + Vector((0, d, 0)) for d in (-0.006, 0.006)], 0.0102, 12), 3)
        g.add(_rbox((0.010, 0.011, 0.008), 0.001, 1), 3, Matrix.Translation(c + Vector((0.006, 0, 0.011))))
    # connectors: each on its pigtail below the loom, hanging as it was left
    g2 = Geo()
    made = 0
    ys = np.linspace(-0.60, 0.20, N_CONNECTORS) + rng.normal(0, 0.02, N_CONNECTORS)
    for k, yc in enumerate(ys):
        kind = 'round' if k % 4 == 1 else 'block'
        j = int(np.argmin([abs(p.y - yc) for p in main]))
        p = main[j]
        drop = float(rng.uniform(0.006, 0.014))
        lean = float(rng.normal(0, 0.5))
        ax = Vector((0.25 * float(rng.normal()), math.sin(lean) + (0.6 if lean >= 0 else -0.6), -0.30 * math.cos(lean) - 0.05)).normalized()     # the way the plug points: along the loom, a little down
        q = p + Vector((-0.005 + float(rng.normal(0, 0.004)), 0.010 * math.sin(lean), -drop))
        F = _frame(q, ax, (1, 0, 0)) @ Matrix.Rotation(float(rng.uniform(0, 3.1)), 4, 'Z')
        _connector(g2, F, kind, rng)
        g.add(_tube(_chaikin([p + Vector((0, -0.022, 0.0)), p + Vector((-0.004, -0.010, -0.007)), q - ax * 0.006, q + ax * 0.004], 2), 0.0026, 6), 0)
        made += 1
    obj = g.make("DASH_loom", [M["sleeve"], M["cable_grey"], M["nylon_black"], M["rubber"], M["zinc"]], coll, car, sharp_deg=40)
    g2.make("DASH_connectors", [M["nylon_grey"], M["nylon_black"], M["black_metal"]], coll, car, sharp_deg=40)
    # cable ties (the kit's: head and tail), along the loom and on the branches
    ties = 0
    rt = np.random.default_rng(SEED + 300)
    idx = np.unique(np.clip(np.concatenate([c + rt.integers(-3, 4, int(rt.integers(2, 5))) for c in np.sort(rt.choice(np.arange(6, len(main) - 9), 7, replace=False))]), 4, len(main) - 8))[:N_TIES]
    tails = [float(rng.uniform(0.004, 0.022)) for _ in range(N_TIES)]         # drawn as before, so that what is built after this stays where it was
    tails[min(9, len(tails) - 1)] = 0.034                                       # one tail nobody cut
    for k, j in enumerate(idx):
        p, t = main[j], (main[j + 1] - main[j - 1]).normalized()
        try:
            o = parts.tie(tuple(Wm @ p), axis=tuple(Wm.to_3x3() @ t), radius=0.0092 if k % 3 else 0.0118, normal=tuple(Wm.to_3x3() @ Vector((-0.3, 0, -1))),
                          tail=tails[k], color='natural' if k in (5, 13) else 'black', seed=SEED + k, name="tie_%02d" % k, collection=coll)
            ties += 1
        except Exception as e:
            print("DASH WARNING: parts.tie refused (%s)" % e)
            break

    wraps = 0
    for k, (fr, col) in enumerate(LOOM_TAPES):
        j = max(2, min(len(main) - 3, int(len(main) * fr)))
        p, t = main[j], (main[j + 1] - main[j - 1]).normalized()
        try:
            wear.tape_wrap(tuple(Wm @ p), tuple(Wm.to_3x3() @ t), 0.0090, width=0.019, turns=1.7, pitch=0.005 if k != 1 else 0.0, kind='electrical', color=col,
                           seed=SEED + 70 + k, lift=0.5, name="DASH_loom_tape_%d" % k, collection=coll)
            wraps += 1
        except Exception as e:
            print("DASH WARNING: wear.tape_wrap refused (%s)" % e)
            break
    obj["dash_connectors"], obj["dash_ties"], obj["dash_wraps"] = made, ties, wraps
    return obj


# ================================================================== loose things on the top
def pencil(car, coll, M, rng):
    L, r = 0.118, 0.0036
    g = Geo()
    hexv = _lathe([(r, 0.0), (r, L)], 6)
    g.add(hexv, 0)
    g.add(_lathe([(r * 0.96, L), (0.0011, L + 0.012)], 12), 1)
    g.add(_lathe([(0.0011, L + 0.012), (0.0002, L + 0.0155)], 8), 2)
    g.add(_lathe([(r * 1.05, -0.009), (r * 1.05, 0.0005), (r * 0.5, 0.0005)], 12), 3)
    g.add(_lathe([(r * 0.92, -0.014), (r * 0.92, -0.009), (r * 0.5, -0.009)], 12), 4)
    g.add((list(_lathe([(r * 0.92, -0.014), (0.0, -0.0142)], 12)[0]), [(k + 12, (k + 1) % 12 + 12, (k + 1) % 12, k) for k in range(12)]), 4)
    x, y = TOP_FRONT[0] - 0.021, -0.165
    z = float(top_z(x, y)) + r * 0.87
    ob = g.make("DASH_loose_pencil", [M["lacquer"], M["wood"], M["graphite"], M["ferrule"], M["eraser"]], coll, car, sharp_deg=35)
    ob.matrix_basis = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(-96.5), 4, 'Z') @ Matrix.Rotation(math.radians(90.0 - 4.5), 4, 'Y')
    return ob


CLOTH_SIM = False                        # True lets the rag fall with kit/sim.py: tried, 75 s of build and it slid over the rolled edge; the folded sheet below is used


RAG_CREASES = (((0.12, -0.10), 0.45, 0.075, 0.0060), ((-0.30, 0.25), 2.05, 0.060, 0.0045))     # (point, direction, half width, height) in the rag's own -1..1


def cloth(car, coll, M, rng, Wm=None, over=()):
    """A workshop rag dropped on the passenger side of the top. It is let fall by kit/sim.py, a little crumpled and
    tilted, so that it lands on one edge and folds as a real one does; only the result is kept (a plain mesh)."""
    if CLOTH_SIM and Wm is not None:
        try:
            import sim
            x, y = 0.615, -0.50
            start = Wm @ Vector((x, y, float(top_z(x, y)) + 0.075))
            rot = (Wm.to_quaternion() @ Matrix.Rotation(0.42, 4, 'Z').to_quaternion() @ Matrix.Rotation(0.95, 4, 'X').to_quaternion()).to_euler()
            ob = sim.drape("DASH_loose_cloth", size=(0.30, 0.25), location=tuple(start), rotation=tuple(rot), over=list(over), cloth='cotton',
                           frames=70, cells=72, thickness=0.0011, crumple=0.022, seed=SEED + 3, collection=coll, material=M["rag"])
            return ob
        except Exception as e:
            print("DASH WARNING: sim.drape refused (%s): the folded sheet instead" % e)
            ob = bpy.data.objects.get("DASH_loose_cloth")
            if ob is not None:
                bpy.data.objects.remove(ob, do_unlink=True)
    cx, cy, ang = 0.605, -0.505, math.radians(24.0)
    nu, nv = 64, 54
    Lu, Lv = 0.27, 0.22
    lines = [(rng.uniform(-1, 1, 2), rng.uniform(0, math.pi), rng.uniform(0.008, 0.02), rng.uniform(0.004, 0.012)) for _ in range(9)]
    verts, faces = [], []
    for i in range(nu):
        for j in range(nv):
            u, v = i / (nu - 1) - 0.5, j / (nv - 1) - 0.5
            edge = 0.012 * math.sin(9 * v + 1) * (abs(u) * 2) ** 3 + 0.01 * math.sin(7 * u) * (abs(v) * 2) ** 3
            lx, ly = (u * (1 + 0.1 * math.sin(5 * v))) * Lu + edge, v * Lv * (1 + 0.08 * math.sin(4 * u + 2))
            h = 0.0
            for (c, a, wd, amp) in lines:
                d = (lx / Lu * 2 - c[0]) * math.cos(a) + (ly / Lv * 2 - c[1]) * math.sin(a)
                h += amp * math.exp(-(d * 0.11 / wd) ** 2)
            for (c, a, wd, amp) in RAG_CREASES:              # where it was folded in a pocket: sharp, straight, right across
                d = (lx / Lu * 2 - c[0]) * math.cos(a) + (ly / Lv * 2 - c[1]) * math.sin(a)
                h += amp * max(0.0, 1.0 - abs(d) / wd)
            h += 0.0030 * math.sin(31 * u + 3 * math.sin(11 * v)) * math.sin(23 * v) + 0.0016 * abs(math.sin(57 * u + 2.0 * math.sin(29 * v + 1.0))) + 0.0012 * abs(math.sin(71 * v + 3 * u))
            shrink = 1.0 - 0.10 * h / 0.02                   # where it stands up in folds it covers less ground
            x = cx + (lx * math.cos(ang) - ly * math.sin(ang)) * shrink
            y = cy + (lx * math.sin(ang) + ly * math.cos(ang)) * shrink
            verts.append((x, y, float(top_z(x, y)) + 0.0016 + max(0.0, h)))
    for i in range(nu - 1):
        for j in range(nv - 1):
            a = i * nv + j
            faces.append((a, a + nv, a + nv + 1, a + 1))
    g = Geo().add((verts, faces), 0)
    rim = [i * nv for i in range(nu)] + [(nu - 1) * nv + j for j in range(1, nv)] + [i * nv + nv - 1 for i in range(nu - 2, -1, -1)] + [j for j in range(nv - 2, 0, -1)]
    hem = [Vector(verts[k]) + Vector((0, 0, 0.0006)) for k in rim]
    g.add(_tube(hem + hem[:2], 0.0011, 5, cap=False), 0)                    # the overlocked edge
    ob = g.make("DASH_loose_cloth", [M["rag"]], coll, car, sharp_deg=0)
    ob.modifiers.new("DASH_solid", 'SOLIDIFY').thickness = 0.0014
    return ob


def glove(car, coll, M, rng):
    """A spare glove dropped on the top, palm down and empty, so it lies flat: fingers towards the passenger door."""
    g = Geo()
    up = (0, 0, 1)
    # palm and back of the hand: wide and thin, a little fuller over the knuckles
    palm = _chaikin([(-0.052, 0.002, 0.0085), (-0.02, 0.002, 0.0095), (0.02, 0.0, 0.0100), (0.052, -0.001, 0.0090)], 2)
    g.add(_tube(palm, 0.046, 16, radii=[0.043 + 0.006 * math.sin(math.pi * i / (len(palm) - 1)) for i in range(len(palm))], squash=(up, 0.21)), 0)
    # the cuff: wider, flatter, its edge turned up on one side
    cuff = _chaikin([(-0.122, 0.006, 0.0075), (-0.09, 0.004, 0.0075), (-0.048, 0.002, 0.0085)], 2)
    g.add(_tube(cuff, 0.05, 16, radii=[0.053 - 0.009 * i / (len(cuff) - 1) for i in range(len(cuff))], squash=(up, 0.15)), 1)
    g.add(_rbox((0.040, 0.026, 0.0028), 0.0008, 1), 2, Matrix.Translation((-0.086, -0.014, 0.0158)) @ Matrix.Rotation(0.12, 4, 'Z') @ Matrix.Rotation(-0.06, 4, 'X'))
    # four fingers and the thumb: each a flat tube, bent a little where it fell
    for k, (y0, L, bend, lift) in enumerate(((0.0335, 0.060, 0.36, 0.0), (0.0115, 0.074, 0.07, 0.004), (-0.0105, 0.070, -0.52, 0.014), (-0.0320, 0.054, -0.10, 0.001))):
        pts = [Vector((0.030, y0 * 0.9, 0.0085))]
        d = Vector((1, 0.10 * (1.5 - k) * 0.5, 0)).normalized()
        nseg = 7
        for q in range(1, nseg + 1):
            rot = Matrix.Rotation(bend * q / nseg, 3, 'Z')
            pts.append(pts[-1] + (rot @ d) * ((L + 0.016) / nseg) + Vector((0, 0, (lift - 0.002) * (q / nseg) ** 2 / nseg * 2)))
        sm = _chaikin(pts, 1)
        n = len(sm) - 1.0
        rad = [0.0112 - 0.0012 * (i / n) - 0.0048 * (i / n) ** 6 for i in range(len(sm))]
        g.add(_tube(sm, 0.011, 12, radii=rad, squash=(up, 0.50)), 0)
        for sgn in (-1, 1):                                   # the outside seams
            edge = []
            for i in range(1, len(sm) - 1):
                t = (sm[i + 1] - sm[i - 1]).normalized()
                edge.append(sm[i] + Vector((-t.y, t.x, 0)) * sgn * rad[i] * 0.97 + Vector((0, 0, 0.0012)))
            g.add(_tube(edge, 0.00075, 4, cap=False), 2)
    th = _chaikin([Vector((-0.020, 0.030, 0.0085)), Vector((0.000, 0.052, 0.008)), Vector((0.022, 0.066, 0.0075)), Vector((0.044, 0.070, 0.007)), Vector((0.054, 0.069, 0.007))], 2)
    n = len(th) - 1.0
    g.add(_tube(th, 0.012, 12, radii=[0.0135 - 0.002 * (i / n) - 0.005 * (i / n) ** 6 for i in range(len(th))], squash=(up, 0.5)), 0)
    g.add(_rbox((0.062, 0.058, 0.0035), 0.0015, 2), 1, Matrix.Translation((0.004, -0.002, 0.0188)) @ Matrix.Rotation(0.05, 4, 'Z'))        # the knitted panel on the back
    for k in range(4):                                        # its ribs
        g.add(_tube([(-0.024, -0.024 + 0.0145 * k, 0.0208), (0.032, -0.022 + 0.0145 * k, 0.0206)], 0.0011, 5), 2)
    x, y = 0.650, -0.225
    ob = g.make("DASH_glove", [M["suede"], M["knit"], M["rubber"]], coll, car, sharp_deg=0)
    ob.matrix_basis = Matrix.Translation((x, y, float(top_z(x, y)) + 0.0008)) @ Matrix.Rotation(math.radians(-112.0), 4, 'Z') @ Matrix.Rotation(-0.078 + _drop_along(x, y, math.radians(-112.0)), 4, 'Y')
    return ob


def grit(car, coll, M, rng):
    """Grit and spruce needles on the top: most at the foot of the glass and in the corners, none where it was wiped."""
    g = Geo()
    wipe_a, wipe_b = Vector((0.50, 0.02, 0)), Vector((0.66, 0.17, 0))
    n = 0
    while n < N_GRIT:
        x = TOP_FRONT[0] - 0.012 - abs(float(rng.normal(0, 0.11)))
        y = float(rng.uniform(-HALF_W + 0.02, HALF_W - 0.02))
        if x < TOP_REAR[0] + 0.04 or _in_slot(x, y):
            continue
        p = Vector((x, y, 0))
        ab = wipe_b - wipe_a
        t = max(0.0, min(1.0, (p - wipe_a).dot(ab) / ab.length_squared))
        if (p - (wipe_a + ab * t)).length < 0.055:
            continue
        s = float(rng.uniform(0.0004, 0.0012)) * (2.2 if rng.random() < 0.06 else 1.0)
        v, f = _rbox((s * float(rng.uniform(0.8, 1.6)), s, s * 0.7), 0.0, 1)
        g.add((v, f), 0, Matrix.Translation((x, y, surface_z(x, y) + s * 0.3)) @ Matrix.Rotation(float(rng.uniform(0, 3.14)), 4, 'Z'))
        n += 1
    n = 0
    while n < N_NEEDLES:
        x = TOP_FRONT[0] - 0.014 - abs(float(rng.normal(0, 0.07)))
        y = float(rng.uniform(-HALF_W + 0.03, HALF_W - 0.03))
        if x < TOP_REAR[0] + 0.05 or _in_slot(x, y):
            continue
        L = float(rng.uniform(0.010, 0.017))
        a = float(rng.uniform(0, math.pi))
        d = Vector((math.cos(a), math.sin(a), 0)) * L / 2
        c = Vector((x, y, float(top_z(x, y)) + 0.0006))
        bow = Vector((-d.y, d.x, 0)) * float(rng.normal(0, 0.12))
        g.add(_tube([c - d, c + bow, c + d], 0.00045, 4, radii=[0.0002, 0.00048, 0.00015]), 1)
        n += 1

    n = 0
    while n < N_LINT:
        x = float(rng.uniform(TOP_REAR[0] + 0.035, TOP_FRONT[0] - 0.02))
        y = float(rng.uniform(-HALF_W + 0.02, HALF_W - 0.02))
        if _in_slot(x, y):
            continue
        p = Vector((x, y, 0))
        ab = wipe_b - wipe_a
        t = max(0.0, min(1.0, (p - wipe_a).dot(ab) / ab.length_squared))
        if (p - (wipe_a + ab * t)).length < 0.05 and rng.random() < 0.9:
            continue
        L = float(rng.uniform(0.0015, 0.006)) * (2.0 if rng.random() < 0.07 else 1.0)
        a = float(rng.uniform(0, math.pi))
        d = Vector((math.cos(a), math.sin(a), 0)) * L / 2
        bow = Vector((-d.y, d.x, 0)) * float(rng.normal(0, 0.45))
        q = [Vector((x, y, 0)) - d, Vector((x, y, 0)) + bow * 0.6 - d * 0.3, Vector((x, y, 0)) + bow - d * -0.3, Vector((x, y, 0)) + d]
        q = [Vector((v.x, v.y, float(surface_z(v.x, v.y)) + 0.0004)) for v in q]
        g.add(_tube(q, 0.00019, 3, cap=False), 2)
        n += 1

    for k in range(N_TIDE):
        yc = float(rng.uniform(-HALF_W + 0.06, HALF_W - 0.06))
        x0 = TOP_FRONT[0] - 0.016
        rad = float(rng.uniform(0.018, 0.05))
        ph = [float(rng.uniform(0, 6.28)) for _ in range(3)]
        nseg = 26
        v, f = [], []
        for i in range(nseg + 1):
            th = math.pi * i / nseg
            r = rad * (1.0 + 0.16 * math.sin(3 * th + ph[0]) + 0.09 * math.sin(7 * th + ph[1]) + 0.05 * math.sin(13 * th + ph[2]))
            wd = 0.0022 * (0.6 + 0.8 * abs(math.sin(5 * th + ph[1])))
            for rr in (r, r - wd):
                x, y = x0 - 0.62 * rr * math.sin(th), yc + rr * math.cos(th) * 1.5
                if _in_slot(x, y):
                    x = SLOT_X - SLOT_W / 2 - 0.006
                v.append((x, y, float(surface_z(x, y)) + 0.00035))
        for i in range(nseg):
            f.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
        g.add((v, f), 3)
    return g.make("DASH_grit", [M["grit"], M["needle"], M["lint"], M["tide"]], coll, car, smooth=False)


N_MUD_FINE = 120
N_MUD_CHIPS = 76                         # and dried drops of 1 to 5 mm round the lower screws and along the lower edge
N_MUD_FACE = 300                         # and what years of boots and wet gloves left over the whole face, most along its lower edge


def _mud_material(M):
    """Dried mud is not one colour: every speck its own tone between damp brown and dry pale dust."""
    m = M["mud"]
    nt = m.node_tree
    if nt.nodes.get("DASH_mud_isl"):
        return m
    b = nt.nodes.get("Principled BSDF")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    geo.name = "DASH_mud_isl"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (0.046, 0.037, 0.026, 1.0)
    e[1].position, e[1].color = 1.0, (0.135, 0.116, 0.086, 1.0)
    mid = e.new(0.6)
    mid.color = (0.088, 0.074, 0.054, 1.0)
    nt.links.new(geo.outputs["Random Per Island"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


def _speck(rng, s, stretch=1.0, nseg=11):
    """One dried drop: a low dome with an uneven rim, drawn out along its own x by `stretch`, a short tail behind the big ones."""
    ph = [float(rng.uniform(0, 6.28)) for _ in range(2)]
    amp = float(rng.uniform(0.08, 0.26))
    rim = []
    for j in range(nseg):
        a = 2 * math.pi * j / nseg
        r = s * (1.0 + amp * math.sin(2 * a + ph[0]) + 0.6 * amp * math.sin(3 * a + ph[1]))
        tail = 1.0 + (stretch - 1.0) * max(0.0, math.cos(a)) ** 2
        rim.append((r * tail * math.cos(a), r * math.sin(a), 0.0))
    v = rim + [(0.12 * s * stretch, 0.0, 0.00012 + 0.11 * s)]
    f = [(j, (j + 1) % nseg, nseg) for j in range(nseg)]
    return v, f


def mud(car, coll, M, rng):
    """Dried mud on the face."""
    g = Geo()
    rm = np.random.default_rng(SEED + 400)                      # its own stream
    spots = [(0.245, 0.60), (-0.205, 0.665), (-0.175, 0.605), (-0.265, 0.70), (-0.44, 0.615), (-0.60, 0.66)][:N_MUD]
    zf = W.DASH_FACE_Z

    def ok(y, z):
        return not (z < zf + 0.003 or z > 0.775 or _in_hole(y, z) or abs(y) > HALF_W - 0.01)

    def put(y, z, s, a, stretch):
        F = _frame(face_point(y, z, 0.0013), FACE_N, (0, 0, 1)) @ Matrix.Rotation(a + math.pi / 2, 4, 'Z')
        g.add(_speck(rm, s, stretch, 11 if s > 0.0009 else 7), 0, F)

    n = 0
    for k, (y0, z0) in enumerate(spots):
        ang = float(rm.uniform(0.5, 2.6))
        reach = float(rm.uniform(0.030, 0.055))
        for i in range(N_MUD_FINE):
            d = abs(float(rm.normal(0, reach)))
            a = ang + float(rm.normal(0, 0.42))
            y, z = y0 + d * math.cos(a), z0 + d * math.sin(a)
            if not ok(y, z):
                continue
            s = min(0.0034, 0.00046 / float(rm.uniform(0.03, 1.0)) ** 0.62) * (1.0 - 0.55 * min(1.0, d / 0.08))      # a few heavy drops, many fine ones
            put(y, z, s, a, 1.0 + 1.8 * min(1.0, d / 0.05) * float(rm.uniform(0.2, 1.0)))
            n += 1
    for i in range(N_MUD_FACE):
        y = float(rm.uniform(-HALF_W + 0.02, 0.16))
        z = zf + 0.004 + 0.20 * float(rm.uniform(0.0, 1.0)) ** 2.4
        if not ok(y, z) or (abs(y) < PANEL_MM[0] / 2000.0 + 0.004 and z > zf + 0.012):
            continue
        s = min(0.0026, 0.00040 / float(rm.uniform(0.04, 1.0)) ** 0.6)
        put(y, z, s, float(rm.normal(math.pi / 2, 0.5)), 1.0 + 1.2 * float(rm.uniform(0.0, 1.0)) ** 2)
        n += 1
    for i in range(N_MUD_CHIPS):                               # dried drops of 1 to 5 mm: half of them round the lower screws (where a thumb pushed a dirty cover home), half along the lower edge
        if i % 2:
            d, a = abs(float(rm.normal(0, 0.017))), float(rm.uniform(0, 6.28))
            y, z = float(rm.choice(FACE_SCREWS_LOW)) + d * math.cos(a), 0.578 + d * math.sin(a)
        else:
            y, z = float(rm.uniform(-HALF_W + 0.02, 0.16)), zf + 0.004 + 0.11 * float(rm.uniform(0.0, 1.0)) ** 2
        s = float(rm.uniform(0.0006, 0.0024))
        if not ok(y, z) or (abs(y) < PANEL_MM[0] / 2000.0 + 0.004 and z > zf + 0.012):
            continue
        put(y, z, s, float(rm.normal(math.pi / 2, 0.6)), 1.0 + 0.8 * float(rm.uniform(0.0, 1.0)) ** 2)
        n += 1
    ob = g.make("DASH_mud", [_mud_material(M)], coll, car, sharp_deg=0)
    ob["dash_specks"] = n
    return ob


def face_fixings(car, coll, M, rng):
    """The screws that hold the face to the moulding and its brackets: button heads on washers, some zinc, five chewed."""
    g = Geo()
    n = 0
    cy, cz, r = COLUMN_HOLE
    places = [(y, 0.772) for y in FACE_SCREWS_TOP] + [(y, 0.578) for y in FACE_SCREWS_LOW]
    places += [(cy - r - 0.022, 0.70), (cy + r + 0.022, 0.70), (cy - r - 0.022, 0.60), (cy + r + 0.022, 0.60), (-0.205, 0.752), (0.105, 0.752)]
    chew = {3, 7, 13, 16, 21}
    for k, (y, z) in enumerate(places):
        y = float(y) + float(rng.normal(0, 0.004))
        zt = z + (edge_dz(y) if z > 0.75 else 0.0) + float(rng.normal(0, 0.0015))
        if z > 0.75 and abs(y) < PANEL_MM[0] / 2000.0 + 0.025:
            zt = max(zt, POD_TOP + 0.012)                    # over the panel: not into its pod
        F = _frame(face_point(y, zt, 0.0013), FACE_N, (0, 0, 1))
        odd = k in (5, 14, 20)                               # replaced with whatever was in the van: yellow-zinc pan heads
        ch = k in chew
        _fastener(g, F, 'pan' if odd else 'button', (0.0098 if not odd else 0.0088) * float(rng.uniform(0.93, 1.06)), washer=(k % 3 != 1), chewed=ch, rng=rng,
                  mats=((3, 2, 2) if odd else (0, 2, 2)) if ch else ((3, 1, 2) if odd else ((5 if k % 5 in (0, 2, 3) else 0), 1, 4)))     # a chewed socket is bright torn metal; the washers are dull black, three zinc
        n += 1
    ob = g.make("DASH_face_screws", [M["black_metal"], M["dark"], M["zinc"], M["zinc_yellow"], M["washer"], M["screw_steel"]], coll, car, sharp_deg=35)
    ob["dash_screws"] = n
    return ob


def face_notes(car, coll, M, rng):
    """What people stuck on the face: tyre pressures in marker on a strip of tape, a riveted plate, a warning sticker."""
    made = []
    F = _frame(face_point(0.155, min(0.745, lip_bottom(0.155) - 0.0135), 0.0016), FACE_N, (0, 0, 1))
    if FACE_PAPER:
        made.append(panels.handwriting("F 1.9  R 1.8", tape_mm=(74.0, 19.0), tape='white', seed=SEED + 60, seen_m=0.55, name="DASH_note_pressures", parent=car,
                                       at=tuple(F.translation), normal=tuple(FACE_N), up=(0, 0, 1), turn_deg=-3.5, collection=coll))
    F = _frame(face_point(-0.640, min(0.748, lip_bottom(-0.640) - 0.0175), 0.0016), FACE_N, (0, 0, 1))
    made.append(panels.placard(["CAGE CERT", "T45  HOMOL"], stamped={'NO': '00417', 'INSP': '03 26'}, seed=SEED + 61, seen_m=0.55, name="DASH_placard_cage", parent=car,
                               at=tuple(F.translation), normal=tuple(FACE_N), up=(0, 0, 1), turn_deg=1.2, collection=coll))
    F = _frame(face_point(-0.19, min(0.762, lip_bottom(-0.19) - 0.017), 0.0016), FACE_N, (0, 0, 1))
    if FACE_PAPER:
        made.append(panels.sticker(["ISOLATE BEFORE", "WELDING"], size_mm=(46.0, 26.0), header='CAUTION', symbol='voltage', seed=SEED + 62, seen_m=0.55,
                                   name="DASH_sticker_isolate", parent=car, at=tuple(F.translation), normal=tuple(FACE_N), up=(0, 0, 1), turn_deg=-2.0, collection=coll))
    return made


LOOP_SWING = True
LOOP_L = 0.075                           # the loop's centre of mass under its clip, m
LOOP_HZ = 4.6
LOOP_ZETA = 0.20                         # it swings on twice after a hit and is still: PVC bent in a clip, rubbing on the face, loses a lot (0.085 rang at 5 Hz all the time: 65 frames with more than 3 degrees a frame)
LOOP_STOP = 0.03                         # how far it can lean towards the face before it lies on it, rad


def _lead_material():
    """The pale lead: grey-white PVC that hands and years have greyed in patches; not one tone, not one gloss."""
    m = _pbr("DASH_lead_grey", (0.30, 0.30, 0.29), 0.55)
    nt = m.node_tree
    if nt.nodes.get("DASH_lead_dirt"):
        return m
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.name = "DASH_lead_dirt"
    n.inputs["Scale"].default_value = 55.0
    n.inputs["Detail"].default_value = 4.0
    n.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.36, (0.105, 0.098, 0.086, 1.0)
    e[1].position, e[1].color = 0.66, (0.27, 0.268, 0.252, 1.0)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 0.40, 0.70
    nt.links.new(n.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
    return m


def _loop_swing(ob, low_local, P0, L=None, hz=None, zeta=None, stop=None, what='loop'):

    import channels
    OUT = os.path.dirname(os.path.abspath(base.__file__))
    folder = next((f for f in (os.path.join(OUT, 'data'), os.path.join(HERE, 'data'), os.path.join(os.path.dirname(OUT), 'data')) if os.path.isdir(f)), None)
    if folder is None:
        raise RuntimeError("no data folder")
    D = channels.load(folder)
    me = channels.shot(OUT, 'S1')
    acc = np.asarray(D['seat_acc'], dtype=np.float64)
    n = len(acc)
    rate = float(D.rate)
    dt = 1.0 / rate
    R = P0.to_3x3()

    def sign(axis, toward):                                  # which way a positive turn about this local axis carries the loop's low point
        d = R @ Vector(axis).cross(Vector(low_local))
        return 1.0 if d.dot(Vector(toward)) > 0 else -1.0
    s_r, s_f = sign((0, 0, 1), (0, -1, 0)), sign((1, 0, 0), (1, 0, 0))
    LOOP_L, LOOP_HZ, LOOP_ZETA, LOOP_STOP = (globals()[k] if v is None else v for k, v in (("LOOP_L", L), ("LOOP_HZ", hz), ("LOOP_ZETA", zeta), ("LOOP_STOP", stop)))
    ws2 = (2.0 * math.pi * LOOP_HZ) ** 2
    w2_0 = ws2 + 9.81 / LOOP_L
    k = max(1, min(n, int(rate * 0.1)))
    u = -float(acc[:k, 0].mean()) / (LOOP_L * w2_0)          # it starts where the first tenth of a second holds it
    p = min(LOOP_STOP, -float(acc[:k, 1].mean()) / (LOOP_L * w2_0 * 1.25))
    v = q = 0.0
    out = np.zeros((n, 2))
    out[0] = (s_f * p, s_r * u)
    for i in range(n - 1):
        ar, af, au = float(acc[i, 0]), float(acc[i, 1]), float(acc[i, 2])
        w2 = ws2 + max(2.0, 9.81 + au) / LOOP_L
        c = 2.0 * LOOP_ZETA * math.sqrt(w2)
        v += (-w2 * u - c * v - ar / LOOP_L) * dt            # the speed first, then the place with the new speed
        u += v * dt
        if abs(u) > 0.40:
            u = math.copysign(0.40, u)
            v = 0.0
        q += (-1.25 * w2 * p - 1.3 * c * q - af / LOOP_L) * dt
        p += q * dt
        if p > LOOP_STOP:                                    # it lies on the face: most of the speed is gone
            p = LOOP_STOP
            q = -0.2 * q if q > 0 else q
        elif p < -0.45:
            p, q = -0.45, 0.0
        out[i + 1] = (s_f * p, s_r * u)
    ob.rotation_mode = 'XYZ'
    got = channels.bake(ob, 'rotation_euler', out, rate, index=(0, 2), t0=D.t0, frames_before=me['before'])
    lo, hi = np.degrees(out[:, 1].min()), np.degrees(out[:, 1].max())
    print("DASH %s swing: %d keys from seat_acc; sideways %.1f .. %.1f deg, fore and aft %.1f .. %.1f deg" % (
        what, got.get('keys', 0), lo, hi, np.degrees(out[:, 0].min()), np.degrees(out[:, 0].max())))
    return got


def cable_loop(car, coll, M):

    yc, zt, drop, width = CABLE_LOOP
    zt = min(zt, lip_bottom(yc) - 0.022)                                 # its clip stays under the lip where the edge came down
    drop = min(drop, zt - (W.DASH_FACE_Z + 0.030))
    P0 = _frame(face_point(yc, zt + 0.004, 0.006), FACE_N, (0, 0, 1))
    inv = P0.inverted()
    pts = []
    n = 52
    for i in range(n + 1):
        a = 2.0 * math.pi * i / n
        low = (1.0 - math.cos(a)) / 2.0
        sd = math.sin(a)
        wid = 0.5 * width * 1.38 * (0.35 + 0.65 * low) * (1.0 + 0.17 * sd)        # one flank fuller than the other
        y = yc - wid * sd + 0.011 * low * low                            # and the bottom hangs a little to one side
        z = zt - drop * low * (1.0 - 0.07 * sd) + 0.0035 * math.sin(3.0 * a + 0.8) * low
        pts.append(face_point(y, z, 0.0045 + 0.007 * low + 0.0035 * sd + 0.002 * math.sin(3.0 * a + 0.7)))   # the two runs do not lie in each other
    tail = [face_point(yc + 0.021, zt - 0.049, 0.010), face_point(yc + 0.019, zt - 0.034, 0.013), face_point(yc + 0.013, zt - 0.014, 0.015),
            face_point(yc + 0.005, zt + 0.002, 0.012)]
    stub = [face_point(yc - 0.005, zt + 0.012, 0.007), face_point(yc - 0.012, zt + 0.021, 0.004)]      # the other end goes up under the lip
    line = _chaikin(tail, 2) + pts[1:-1] + _chaikin([pts[-1]] + stub, 1)
    g = Geo()
    g.add(_tube([inv @ Vector(q) for q in line], 0.0032, 8), 0)
    g.add(_rbox((0.016, 0.022, 0.011), 0.002, 2), 1, inv @ _frame(face_point(yc, zt + 0.004, 0.005), FACE_N, (0, 0, 1)))
    if LOOP_BAND:
        i0, i1 = int(LOOP_BAND[0] * n), int(LOOP_BAND[1] * n)
        g.add(_tube([inv @ Vector(q) for q in pts[i0:i1 + 1]], 0.0037, 8), 3)
        g.add(_tube([inv @ Vector(q) for q in pts[i1 + 2:i1 + 4]], 0.0036, 8), 4)
    d = (Vector(tail[0]) - Vector(tail[1])).normalized()
    g.add(_lathe([(0.0034, -0.004), (0.0046, 0.0), (0.0052, 0.004), (0.0052, 0.020), (0.0047, 0.021), (0.0047, 0.024), (0.0030, 0.026), (0.0030, 0.033), (0.0, 0.034)], 12), 1,
          inv @ _frame(tail[0], tuple(d), (1, 0, 0)))                                                                         # the plug at the free end, with its strain relief
    g.add(_lathe([(0.0030, 0.026), (0.0030, 0.033), (0.0012, 0.0345), (0.0, 0.0345)], 10), 2, inv @ _frame(tail[0], tuple(d), (1, 0, 0)))  # its metal tip
    pivot = bpy.data.objects.new("DASH_cable_loop_pivot", None)
    pivot.empty_display_size = 0.02
    coll.objects.link(pivot)
    pivot.parent = car
    pivot.matrix_basis = P0
    ob = g.make("DASH_cable_loop", [_lead_material(), M["rubber"], M["chrome"], M["tape_yellow"], M["tape_black"]], coll, pivot, sharp_deg=45)
    if LOOP_SWING:
        low_local = inv @ Vector(pts[n // 2])
        try:
            _loop_swing(ob, low_local, P0)
        except Exception as e:
            print("DASH WARNING: the hung lead's swing left out (%s)" % (e,))
    return ob


PIGTAIL = (-0.228, 0.744, 0.060)


def loose_pigtail(car, coll, M, rng):
    """One connector that was never plugged back in: it comes out of a grommet in the face and hangs on 6 cm of twin
    wire, a little proud of the face, and swings with the car (keys from the data's seat_acc, like the hung lead;
    softer and lighter, so it answers further and rings longer; the face stops it)."""
    yc, zc, length = PIGTAIL
    zc = min(zc, lip_bottom(yc) - 0.016)
    P0 = _frame(face_point(yc, zc, 0.004), FACE_N, (0, 0, 1))             # x: the car's right, y: up the face, z: out of it
    g = Geo()
    g.add(_lathe([(0.0085, 0.0), (0.0085, 0.0018), (0.0062, 0.0040), (0.0030, 0.0040)], 14), 0, _frame(face_point(yc, zc, 0.0), FACE_N, (0, 0, 1)))
    g.make("DASH_pigtail_grommet", [M["rubber"]], coll, car, sharp_deg=40)
    pivot = bpy.data.objects.new("DASH_pigtail_pivot", None)
    pivot.empty_display_size = 0.02
    coll.objects.link(pivot)
    pivot.parent = car
    pivot.matrix_basis = P0
    g = Geo()
    line = _chaikin([(0, 0.0, -0.003), (0.0005, -0.004, 0.004), (0.002, -0.30 * length, 0.007), (0.006, -0.66 * length, 0.007), (0.005, -length, 0.006)], 2)
    g.add(_tube(line, 0.0021, 6), 0)
    g.add(_tube([Vector(q) + Vector((0.0034, 0, 0.0006)) for q in line], 0.0016, 5), 3)                  # a second, thinner wire beside it
    _connector(g, _frame((0.005, -length - 0.001, 0.006), (0.07, -1.0, 0.02), (0, 0, 1)), 'block', rng)
    ob = g.make("DASH_pigtail", [M["nylon_grey"], M["nylon_black"], M["black_metal"], M["cable_grey"]], coll, pivot, sharp_deg=40)
    try:
        _loop_swing(ob, (0.005, -length, 0.006), P0, L=0.75 * length, hz=5.0, zeta=0.22, stop=0.04, what='pigtail')
    except Exception as e:
        print("DASH WARNING: the pigtail's swing left out (%s)" % (e,))
    return ob


TOP_SEAM_Y = -0.522                      # the top is two mouldings: the passenger's end butts here
TOP_SCREWS = ((0.034, 0.047), (0.031, -0.118), (0.036, -0.272), (0.030, -0.447), (0.033, -0.500), (0.035, -0.548), (0.032, -0.668),     # (metres in front of the roll's start, y): the rear row,
              (0.262, -0.497), (0.265, -0.549), (0.300, -0.236), (0.296, 0.118))        # two at the seam near the glass, two that hold the slot's duct
FACE_TAPE = (-0.160, 0.727, -4.0)
LOOP_BAND = (0.30, 0.355)


def _top_frame(x, y, lift=0.0):
    """A frame on the top's surface at (x, y), z out of the surface (on the roll as well)."""
    e = 0.003
    z = surface_z(x, y)
    n = Vector((-(surface_z(x + e, y) - surface_z(x - e, y)) / (2 * e), -(surface_z(x, y + e) - surface_z(x, y - e)) / (2 * e), 1.0)).normalized()
    return _frame(tuple(Vector((x, y, z)) + n * lift), tuple(n), (0, 1, 0))


def top_fixings(car, coll, M, rng):

    g = Geo()
    n = 0
    for k, (dx, y) in enumerate(TOP_SCREWS):
        x = float(roll_x(y)) + dx + float(rng.normal(0, 0.002))
        y = y + float(rng.normal(0, 0.003))
        if _in_slot(x, y) or abs(y - TOP_SEAM_Y) < 0.012:
            continue
        F = _top_frame(x, y, -0.0002)
        d = 0.0064 * float(rng.uniform(0.94, 1.06))
        if k != 4:                                           # the cup washer: a pressed ring, 2 mm proud, the head sunk in its middle
            R = d * 1.42
            g.add(_lathe([(R, 0.0), (R * 0.97, 0.0009), (R * 0.82, 0.0019), (R * 0.64, 0.0021), (R * 0.52, 0.0013), (R * 0.47, 0.0006)], 20), 0 if k != 5 else 3, F)      # black, one zinc: bright rings on the top would be the first thing the eye finds
        _fastener(g, F @ Matrix.Translation((0, 0, 0.0003)), 'pan' if k != 6 else 'button', d if k != 6 else d * 1.2, washer=False, chewed=(k == 9), rng=rng,
                  mats=(3, 1, 2) if k == 5 else (0, 1, 2))
        n += 1
    ob = g.make("DASH_top_screws", [M["black_metal"], M["dark"], M["washer"], M["zinc"]], coll, car, sharp_deg=35)
    ob["dash_top_screws"] = n
    return ob


def top_seam(car, coll, M):
    """The butt joint of the top's two mouldings: a dark gap of 2 to 3 mm from the glass's foot back over the roll and
    down the lip, not quite straight, one side standing half a millimetre proud."""
    y0 = TOP_SEAM_Y
    line = []                                                # (point, normal)
    xr, R = float(roll_x(y0)), float(lip_r(y0))
    zs = float(top_z(xr, y0))
    for x in np.linspace(TOP_FRONT[0] - 0.016, xr, 40):
        F = _top_frame(float(x), y0)
        line.append((Vector((float(x), y0, surface_z(float(x), y0))), Vector(F.col[2][:3])))
    for t in np.linspace(math.pi / 2, 0.0, 12)[1:]:
        line.append((Vector((xr - R * math.cos(t), y0, zs - R + R * math.sin(t))), Vector((-math.cos(t), 0.0, math.sin(t)))))
    ld = float(lip_d(y0))
    for zz in np.linspace(zs - R, zs - ld + 0.001, 5)[1:]:
        line.append((Vector((TOP_REAR[0] + 0.0030, y0, float(zz))), Vector((-1.0, 0.0, 0.0))))
    v, f = [], []
    for i, (p, n) in enumerate(line):
        wob = 0.0007 * math.sin(i * 0.37 + 1.1) + 0.0004 * math.sin(i * 1.3)
        half = 0.00150 + 0.00040 * math.sin(i * 0.21 + 0.5)
        a = p + n * 0.00035 + Vector((0, wob - half, 0))
        b = p + n * 0.00035 + Vector((0, wob + half, 0))
        c = p + n * 0.00075 + Vector((0, wob + half + 0.0011, 0))          # the proud side's edge: a narrow strip of the flock, a step higher
        v += [tuple(a), tuple(b), tuple(c)]
    for i in range(len(line) - 1):
        f.append((3 * i, 3 * i + 3, 3 * i + 4, 3 * i + 1))
    g = Geo()
    g.add((v, f), 0)
    g.add((v, [(3 * i + 1, 3 * i + 4, 3 * i + 5, 3 * i + 2) for i in range(len(line) - 1)]), 1)
    return g.make("DASH_top_seam", [M["dark"], M["flock"]], coll, car, sharp_deg=0)


def face_tape(car, coll, M):
    """The tyre pressures in marker on a strip of grey tape, stuck a little crooked on the face right of the panel."""
    y, z, turn = FACE_TAPE
    z = min(z, lip_bottom(y) - 0.016)
    F = _frame(face_point(y, z, 0.0016), FACE_N, (0, 0, 1))
    t = panels.handwriting("F 1.9  R 1.8", tape_mm=(50.0, 15.0), tape=(0.23, 0.225, 0.21), seed=SEED + 63, seen_m=0.55, name="DASH_note_tape", parent=car,
                           at=tuple(F.translation), normal=tuple(FACE_N), up=(0, 0, 1), turn_deg=turn, collection=coll)
    try:
        _lift_corner(t, (1, -1), amount=0.003, reach=0.008)
    except Exception as e:
        print("DASH note: the tape's corner stays down (%s)" % (e,))
    return t


# ================================================================== age and use
AGE = ('top', 'panel', 'boxes')                 # which surfaces get the wear kit's age. 'face' was measured: +20 % render time on the dash's part of the frame, nothing seen in the dark


def age(top, face, panel_root, M, Wm):
    """Dust on the top, wiped in one place; finger polish and grime on the panel. Said when the kit refuses."""
    def w(p):
        return tuple(Wm @ Vector(p))
    done = []
    if 'top' in AGE:
        try:
            wear.age([top], years=9.0, care='working', seed=SEED, edge_mm=9.0, reach=0.03, dust=0.0, runs=0.0, fade=TOP_FADE)
            wear.dust([top], amount=TOP_DUST, seed=SEED + 7, lint=0.05, wiped=0.6, reach=0.03)
            wear.touch([top], [(w((0.50, 0.02, float(top_z(0.50, 0.02)))), w((0.66, 0.17, float(top_z(0.66, 0.17)))), 0.06)], 'seat' if BALD_BY_TOUCH else 'hand', 0.14, seed=SEED + 1)      # wiped with a glove
            if BALD_BY_TOUCH:
                places = []
                for (yc, half) in BALD:
                    ends = []
                    for y in (yc - 1.15 * half, yc + 1.15 * half):
                        xr, R = float(roll_x(y)), float(lip_r(y))
                        ends.append(w((xr - 0.55 * R, y, float(top_z(xr, y)) - 0.17 * R)))
                    places.append((ends[0], ends[1], 0.014))                 # a narrow line along the roll's crest: a rubbed edge, not a patch
                wear.touch([top], places, 'hand', BALD_AMOUNT, seed=SEED + 2)
            if TOP_LEANT:
                try:
                    more = []
                    for a, b, rad in TOP_LEANT:
                        pa = w((a[0], a[1], float(top_z(a[0], a[1]))))
                        more.append((pa, w((b[0], b[1], float(top_z(b[0], b[1])))), rad) if b else (pa, rad))
                    wear.touch([top], more, 'seat', TOP_LEANT_AMOUNT, seed=SEED + 12)
                except Exception as e:
                    print("DASH WARNING: the leant-on places of the top left out (%s)" % (e,))
            done.append('top')
        except Exception as e:
            print("DASH WARNING: wear on the top refused (%s)" % e)
    if 'face' in AGE:
        try:
            wear.age([face], years=8.0, care='working', seed=SEED + 3, floor=tuple(Wm @ Vector((0, 0, 0.3)))[2], edge_mm=4.0, reach=0.02, runs=0.0)
            done.append('face')
        except Exception as e:
            print("DASH WARNING: wear on the face refused (%s)" % e)
    if 'panel' in AGE:
        try:
            objs = [o for o in panel_root.children if o.type == 'MESH' and o.data.materials and o.data.materials[0] in (M["plate"], M["pod"])]
            wear.age(objs, years=8.0, care='working', seed=SEED + 5, edge_mm=3.0, reach=0.01, runs=0.0)
            PF = panel_frame()
            spots = [(w(PF @ Vector((x / 1000.0, y / 1000.0, 0.0))), rad) for x, y, rad in ((72, 34, 0.020), (56, 4, 0.016), (-80, -34, 0.018), (-28, 4, 0.014), (70, -40, 0.02))]
            wear.touch(objs, spots, 'hand', 0.7, seed=SEED + 6)              # where fingers rest beside the master, the starter, the wiper switch
            done.append('panel')
        except Exception as e:
            print("DASH WARNING: wear on the panel refused (%s)" % e)
    if 'boxes' in AGE:
        try:
            boxes = [bpy.data.objects[n] for n in ("DASH_intercom_box", "DASH_trip_box", "DASH_panel_pod", "DASH_display_housing") if n in bpy.data.objects]
            wear.dust(boxes, amount=0.5, seed=SEED + 9, lint=0.25, wiped=0.3, reach=0.012)
            done.append('boxes')
        except Exception as e:
            print("DASH WARNING: dust on the boxes refused (%s)" % e)
    try:
        wear.thrift([o for o, k in ((top, 'top'), (face, 'face')) if k in done])
    except Exception as e:
        print("DASH WARNING: wear.thrift refused (%s)" % e)
    return done


# ================================================================== build
def build():
    bpy.context.view_layer.update()
    car = bpy.data.objects["RIG_car"]
    coll = bpy.data.collections.get(ID) or bpy.data.collections.new(ID)
    if coll.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(coll)
    parts.COLLECTION, parts.NAMES = coll, ID + "_"
    Wm = car.matrix_world.copy()
    rng = np.random.default_rng(SEED)
    M = materials()
    top = dash_top(car, coll, M)
    if not BALD_BY_TOUCH:
        bald_places(car, coll, M)
    face = dash_face(car, coll, M)
    face_fixings(car, coll, M, rng)
    face_notes(car, coll, M, rng)
    panel_root = switch_panel(car, coll, M, rng)
    display_unit(car, coll, M, rng)
    if INTERCOM_BOX:
        intercom(car, coll, M, rng)
    if CABLE_LOOP:
        try:
            cable_loop(car, coll, M)
        except Exception as e:                                         # noqa
            print("DASH note: the hung lead left out (%s)" % (e,))
    trip_meter(car, coll, M, rng)
    rng2 = np.random.default_rng(SEED + 200)
    try:
        loose_pigtail(car, coll, M, rng2)
    except Exception as e:
        print("DASH note: the loose pigtail left out (%s)" % (e,))
    under_dash(car, coll, M, rng, Wm)
    if LOOSE_ON_TOP:
        pencil(car, coll, M, rng)
        gl = glove(car, coll, M, rng)
        bpy.context.view_layer.update()
        cloth(car, coll, M, rng, Wm, over=[top, gl])
    grit(car, coll, M, rng)
    mud(car, coll, M, rng)
    rng3 = np.random.default_rng(SEED + 500)
    for what, call in (("the top's screws", lambda: top_fixings(car, coll, M, rng3)), ("the top's seam", lambda: top_seam(car, coll, M)),
                       ("the tape on the face", lambda: face_tape(car, coll, M))):
        try:
            call()
        except Exception as e:                                         # said, not hidden: the rest is still built
            print("DASH WARNING: %s left out (%s)" % (what, e))
    age(top, face, panel_root, M, Wm)
    # whatever a kit made in the world goes on the car, where it stands; everything gets the package's prefix
    inv = Wm.inverted()
    for o in list(coll.all_objects):
        if o.parent is None:
            o.parent = car
            o.matrix_parent_inverse = inv
        if not o.name.startswith(ID + "_"):
            o.name = ID + "_" + o.name
    parts.COLLECTION, parts.NAMES = None, ''
    loom = bpy.data.objects.get("DASH_loom")
    print("DASH built: %d objects, %d polygons; tapes %s (corners lifted %s), ties %s, connectors %s" % (
        len(coll.all_objects), sum(len(o.data.polygons) for o in coll.all_objects if o.type == 'MESH'),
        panel_root.get("dash_tapes"), panel_root.get("dash_lifted"), loom.get("dash_ties") if loom else None, loom.get("dash_connectors") if loom else None))
    bad = wear.too_big(say=False) if hasattr(wear, "too_big") else []
    if bad:
        print("DASH WARNING: materials too big for Cycles:", bad)
    return coll
