# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the figure's surfaces are made of: woven cloth with stitched seams, leather with grain, the painted shell
of a helmet, webbing, a buckle's metal, a knitted under-hood. Every pattern is laid in the coordinates a surface
had when it was modelled (the attribute `rest`), so nothing swims when the figure moves, and the seams are read
from three attributes that `build.py` writes: `sd` (metres from the nearest seam, signed by its side), `su`
(metres along it) and `sm` (1 where a seam may be drawn). Nothing here needs Python once the file is saved."""
import bpy


class Net:
    """A small way to write a node tree: every method returns an output socket; numbers go in as they are."""

    def __init__(self, mat):
        mat.use_nodes = True
        self.t = mat.node_tree
        self.t.nodes.clear()

    def node(self, kind, ins=None, out=0, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (ins or {}).items():
            if v is None:
                continue
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v
        return n.outputs[out] if out is not None else n

    def m(self, op, a, b=None, c=None, clamp=False):
        return self.node("ShaderNodeMath", {0: a, 1: b, 2: c}, operation=op, use_clamp=clamp)

    def attr(self, name, out="Fac"):
        return self.node("ShaderNodeAttribute", out=out, attribute_name=name)

    def step(self, x, lo, hi):
        """0 at lo, 1 at hi, smooth between (lo may be above hi)."""
        return self.node("ShaderNodeMapRange", {"Value": x, "From Min": lo, "From Max": hi}, interpolation_type="SMOOTHSTEP")

    def mix(self, f, a, b):
        return self.node("ShaderNodeMix", {0: f, 6: a, 7: b}, out=2, data_type="RGBA")      # the colour sockets of a Mix node

    def noise(self, v, scale, detail=3.0, rough=0.55):
        return self.node("ShaderNodeTexNoise", {"Vector": v, "Scale": scale, "Detail": detail, "Roughness": rough}, out="Fac")

    def ribs(self, v, direction, period):
        """Fine parallel ribs (0..1) across `direction`, `period` metres apart."""
        d = self.node("ShaderNodeVectorMath", {0: v, 1: direction}, out="Value", operation="DOT_PRODUCT")
        return self.m("ADD", self.m("MULTIPLY", self.m("SINE", self.m("MULTIPLY", d, 6.2831853 / period)), 0.5), 0.5)

    def seam(self, width=0.007, pitch=0.0034, rows=(0.0014, 0.0056), thread=0.00035):
        """A felled seam from `sd` and `su`: (its height in metres, how much thread shows 0..1). A groove on
        the line, a raised band of doubled cloth on its positive side, two rows of stitches."""
        sd, su, sm = self.attr("sd"), self.attr("su"), self.attr("sm")
        ad = self.m("ABSOLUTE", sd)
        groove = self.step(ad, 0.0011, 0.0)
        band = self.m("MULTIPLY", self.step(sd, 0.0, 0.0009), self.step(sd, width + 0.0012, width))
        dash = self.m("LESS_THAN", self.m("FRACT", self.m("DIVIDE", su, pitch)), 0.68)
        st = None
        for r in rows:
            row = self.m("MULTIPLY", self.step(self.m("ABSOLUTE", self.m("SUBTRACT", sd, r)), thread * 1.6, thread * 0.5), dash)
            st = row if st is None else self.m("MAXIMUM", st, row)
        st = self.m("MULTIPLY", st, sm)
        h = self.m("ADD", self.m("MULTIPLY", self.m("ADD", self.m("MULTIPLY", band, 0.00040), self.m("MULTIPLY", groove, -0.0005)), sm),
                   self.m("MULTIPLY", st, 0.00022))
        return h, st

    def near(self, full=0.6, none=2.6):
        """1 close to the camera, 0 far from it: relief finer than a pixel is faded out before it can shimmer
        (the weave of a cloth is there in a close view and is plain roughness in a wide one)."""
        return self.step(self.node("ShaderNodeCameraData", out="View Distance"), none, full)

    def lines(self, pitch=0.065, stitch=0.0032, thread=0.00032):
        """Quilting of a cloth of several layers, from `qa` (a stitch line at every whole number), `qb`
        (metres along a line) and `qm` (0: none here): (height in metres, how much thread shows 0..1)."""
        d = self.m("MULTIPLY", self.m("ABSOLUTE", self.m("SUBTRACT", self.m("FRACT", self.m("ADD", self.attr("qa"), 0.5)), 0.5)), pitch)
        return self._stitched(d, self.attr("qb"), 1.0, stitch, thread)

    def outline(self, stitch=0.0026, thread=0.00028):
        """Stitched outlines of padded panels, from `quilt` (metres from the nearest outline, either sign), `qu`
        (metres along it) and `qm`."""
        return self._stitched(self.m("ABSOLUTE", self.attr("quilt")), self.attr("qu"), 1.0, stitch, thread)

    def _stitched(self, d, along, unit, stitch, thread):
        qm = self.attr("qm")
        dash = self.m("LESS_THAN", self.m("FRACT", self.m("DIVIDE", self.m("MULTIPLY", along, unit), stitch)), 0.7)
        st = self.m("MULTIPLY", self.m("MULTIPLY", self.step(d, thread * 1.8, thread * 0.5), dash), qm)
        dip = self.m("MULTIPLY", self.step(d, 0.0030, 0.0), qm)
        return self.m("ADD", self.m("MULTIPLY", dip, -0.00050), self.m("MULTIPLY", st, 0.00020)), st

    def finish(self, colour, rough, height, metallic=0.0, sheen=0.0, coat=0.0, more=None):
        bump = self.node("ShaderNodeBump", {"Height": height, "Distance": 1.0, "Strength": 1.0}, out="Normal")
        ins = {"Base Color": colour, "Roughness": rough, "Metallic": metallic, "Normal": bump, "Sheen Weight": sheen,
               "Coat Weight": coat}
        ins.update(more or {})
        p = self.node("ShaderNodeBsdfPrincipled", ins, out="BSDF")
        self.node("ShaderNodeOutputMaterial", {"Surface": p}, out=None)


def _mat(name, wear_class=None):
    """A new material of that name (Blender adds a number when the name is taken: a material that is in the
    file already, whoever made it, is never touched). The name asked for is kept as the custom property
    `operate_name`. wear_class: what it ages as, for a kit that puts wear on materials (the custom property
    `wear_class`: cloth, leather, paint, rubber, metal, plastic, clear)."""
    mat = bpy.data.materials.new(name)
    mat["operate_name"] = name
    if wear_class:
        mat["wear_class"] = wear_class
    return mat


def cloth(name, colour=(0.035, 0.05, 0.085), thread=(0.13, 0.15, 0.19), weave=0.0011, second=None, worn=0.35):
    """Cloth of a suit of several layers: a twill's diagonal ribs (faded out with distance), the unevenness of
    worn cloth, felled seams with stitches, quilting lines (`qa`, `qb`, `qm`), panels of a second colour and
    a finer knit (`panel`), and use: where it rubs on a seat and under straps (`rub`) it is smoother, a little
    shiny and greyer, as much as `worn` (0: new)."""
    mat = _mat(name, "cloth")
    n = Net(mat)
    rest = n.attr("rest", "Vector")
    near = n.near()
    h_seam, st = n.seam()
    h_q, st_q = n.lines()
    pan, rub = n.attr("panel"), n.m("MULTIPLY", n.attr("rub"), worn)
    twill = n.m("MULTIPLY", n.ribs(rest, (0.62, 0.50, 0.60), weave), n.ribs(rest, (-0.55, 0.60, 0.58), weave * 2.3))
    rib = n.ribs(rest, (0.9, 0.3, 0.3), 0.0016)                       # the knit of a stretch panel
    fine = n.m("MULTIPLY", n.m("ADD", n.m("MULTIPLY", twill, n.m("SUBTRACT", 1.0, pan)), n.m("MULTIPLY", rib, pan)), near)
    big, mid = n.noise(rest, 9.0, 4.0), n.noise(rest, 160.0, 3.0)
    height = n.m("ADD", n.m("ADD", n.m("ADD", h_seam, h_q), n.m("MULTIPLY", fine, 0.00008)), n.m("MULTIPLY", mid, 0.00030))
    second = tuple(second) if second else tuple(0.55 * c + 0.012 for c in colour)
    c0 = n.mix(pan, tuple(colour) + (1.0,), second + (1.0,))
    c1 = n.mix(pan, tuple(min(1.0, 1.35 * c + 0.01) for c in colour) + (1.0,), tuple(min(1.0, 1.3 * c + 0.01) for c in second) + (1.0,))
    col = n.mix(n.step(big, 0.3, 0.75), c0, c1)
    col = n.mix(n.m("MULTIPLY", fine, 0.14), col, c1)
    grey = tuple(0.5 * c + 0.03 for c in colour) + (1.0,)
    col = n.mix(n.m("MULTIPLY", rub, n.m("ADD", 0.35, n.m("MULTIPLY", mid, 0.5))), col, grey)
    col = n.mix(n.m("MAXIMUM", st, st_q), col, tuple(thread) + (1.0,))
    rough = n.m("SUBTRACT", n.m("ADD", 0.74, n.m("MULTIPLY", big, 0.16)), n.m("MULTIPLY", rub, 0.30))
    n.finish(col, rough, height, sheen=0.16, more={"Sheen Roughness": 0.5, "Sheen Tint": tuple(min(1.0, 3.0 * c + 0.1) for c in colour) + (1.0,)})
    return mat


def glove(name, colour=(0.52, 0.51, 0.48), palm=(0.02, 0.02, 0.022), thread=(0.45, 0.04, 0.03), worn=0.35):
    """A knitted glove: a matt back with fine ribs, strips between the fingers (`fork`), a palm of brushed
    leather (`palm`), padding over the knuckles in stitched panels (`pad`, `quilt`, `qu`, `qm`), outside seams
    (`sd`, `su`), and use: where it holds (`wear`) it is darker and matted, as much as `worn`."""
    mat = _mat(name, "cloth")
    n = Net(mat)
    rest = n.attr("rest", "Vector")
    near = n.near(0.35, 1.6)
    h_seam, st = n.seam(width=0.0026, pitch=0.0024, rows=(0.0017,), thread=0.00026)
    h_q, st_q = n.outline()
    pal, fork, wear = n.attr("palm"), n.attr("fork"), n.m("MULTIPLY", n.attr("wear"), worn)
    rib = n.m("MULTIPLY", n.ribs(rest, (0.25, 0.95, 0.15), 0.0011), n.ribs(rest, (0.95, -0.25, 0.1), 0.0009))
    grain = n.noise(rest, 900.0, 3.0, 0.7)
    fine = n.m("MULTIPLY", n.m("ADD", n.m("MULTIPLY", rib, n.m("SUBTRACT", 1.0, pal)), n.m("MULTIPLY", grain, pal)), near)
    fuzz, big = n.noise(rest, 260.0, 3.0), n.noise(rest, 40.0, 3.0)
    height = n.m("ADD", n.m("ADD", n.m("ADD", h_seam, h_q), n.m("MULTIPLY", fine, 0.00009)), n.m("MULTIPLY", fuzz, 0.00010))
    back = n.mix(n.m("MULTIPLY", fork, 0.45), tuple(colour) + (1.0,), tuple(0.72 * c for c in colour) + (1.0,))
    back = n.mix(n.m("MULTIPLY", big, 0.25), back, tuple(0.86 * c for c in colour) + (1.0,))
    col = n.mix(pal, back, tuple(palm) + (1.0,))
    dirt = n.m("MULTIPLY", wear, n.m("ADD", 0.45, n.m("MULTIPLY", big, 0.55)))
    col = n.mix(dirt, col, (0.085, 0.075, 0.065, 1.0))
    col = n.mix(n.m("MAXIMUM", st, st_q), col, tuple(thread) + (1.0,))
    rough = n.m("ADD", n.m("ADD", 0.82, n.m("MULTIPLY", pal, 0.10)), n.m("MULTIPLY", wear, 0.08))
    tint = tuple(min(1.0, 0.6 * c + 0.35) for c in colour) + (1.0,)
    n.finish(col, rough, height, sheen=0.22, more={"Sheen Roughness": 0.55, "Sheen Tint": tint, "Specular IOR Level": 0.3})
    return mat


def label(name, ground=(0.62, 0.62, 0.60), border=(0.03, 0.03, 0.035)):
    """A woven label or a patch with nothing on it: a ground of fine ribs and a stitched border, drawn from the
    patch's own UV (0..1 across and up). Another kit puts its marks there by giving the patch a material."""
    mat = _mat(name, "cloth")
    n = Net(mat)
    uv = n.node("ShaderNodeUVMap", out="UV")
    sep = n.node("ShaderNodeSeparateXYZ", {"Vector": uv}, out=None)
    u, v = sep.outputs["X"], sep.outputs["Y"]
    eu = n.m("MINIMUM", u, n.m("SUBTRACT", 1.0, u))
    ev = n.m("MINIMUM", v, n.m("SUBTRACT", 1.0, v))
    e = n.m("MINIMUM", eu, ev)
    edge = n.m("MULTIPLY", n.step(e, 0.035, 0.05), n.step(e, 0.10, 0.085))
    rib = n.m("ADD", n.m("MULTIPLY", n.m("SINE", n.m("MULTIPLY", v, 380.0)), 0.5), 0.5)
    col = n.mix(edge, tuple(ground) + (1.0,), tuple(border) + (1.0,))
    height = n.m("MULTIPLY", n.m("ADD", n.m("MULTIPLY", rib, 0.00005), n.m("MULTIPLY", edge, 0.00015)), n.near(0.35, 1.6))
    n.finish(col, 0.78, height, sheen=0.2)
    return mat


def leather(name, colour=(0.016, 0.016, 0.018), palm=None, pad=None, thread=(0.10, 0.085, 0.07)):
    """A glove's surface: grain, a rougher palm patch (attribute `palm`), padding over the knuckles (attribute
    `pad`), stitched seams, creases that darken a little where it folds. A black glove is smooth leather with
    a paler palm; any other colour is matt brushed leather with a darker palm."""
    mat = _mat(name, "leather")
    n = Net(mat)
    dark = max(colour) < 0.03                               # black leather: a paler, rougher palm; any other: a darker one
    palm = palm or ((0.05, 0.043, 0.036) if dark else tuple(0.55 * c for c in colour))
    pad = pad or ((0.010, 0.010, 0.011) if dark else tuple(0.8 * c for c in colour))
    rest = n.attr("rest", "Vector")
    h_seam, st = n.seam(width=0.0042, pitch=0.0026, rows=(0.0011, 0.0031), thread=0.00028)
    pal, pd = n.attr("palm"), n.attr("pad")
    grain = n.node("ShaderNodeTexVoronoi", {"Vector": rest, "Scale": 1150.0, "Randomness": 1.0}, out="Distance", feature="F1")
    wr = n.noise(rest, 55.0, 4.0)
    soft = n.m("SUBTRACT", 1.0, pd)
    fine = n.noise(rest, 420.0, 4.0, 0.7)
    height = n.m("ADD", n.m("ADD", h_seam, n.m("MULTIPLY", n.m("MULTIPLY", grain, soft), 0.00006)),
                 n.m("ADD", n.m("MULTIPLY", n.m("MULTIPLY", fine, soft), 0.00012), n.m("MULTIPLY", wr, 0.0004)))
    col = n.mix(pal, tuple(colour) + (1.0,), tuple(palm) + (1.0,))
    col = n.mix(pd, col, tuple(pad) + (1.0,))
    col = n.mix(n.m("MULTIPLY", n.step(wr, 0.35, 0.8), 0.35), col, (0.045, 0.04, 0.038, 1.0) if dark else tuple(0.6 * c for c in colour) + (1.0,))
    col = n.mix(st, col, tuple(thread) + (1.0,))
    rough = n.m("ADD", n.m("ADD", 0.36 if dark else 0.56, n.m("MULTIPLY", wr, 0.14)), n.m("ADD", n.m("MULTIPLY", pal, 0.25 if dark else 0.2), n.m("MULTIPLY", pd, 0.12 if dark else 0.1)))
    n.finish(col, rough, height, sheen=0.08 if dark else 0.12, more={"Specular IOR Level": 0.55 if dark else 0.36})
    return mat


def shell(name, colour=(0.62, 0.63, 0.64), stripe=(0.75, 0.09, 0.03), worn=0.35):
    """A helmet's painted shell under a clear coat, with one stripe over the top, the fine waviness of paint,
    hairline scratches in the coat and a few chips near its edge (`low`: metres from it), as much as `worn`."""
    mat = _mat(name, "paint")
    n = Net(mat)
    rest = n.attr("rest", "Vector")
    x = n.m("ABSOLUTE", n.attr("across"))
    band = n.step(x, 0.023, 0.0215)
    col = n.mix(band, tuple(colour) + (1.0,), tuple(stripe) + (1.0,))
    edge = n.m("MULTIPLY", n.step(x, 0.020, 0.0215), n.step(x, 0.0245, 0.023))
    long_ = n.node("ShaderNodeVectorMath", {0: rest, 1: (1400.0, 35.0, 260.0)}, out="Vector", operation="MULTIPLY")
    hair = n.m("MULTIPLY", n.step(n.noise(long_, 1.0, 2.0, 0.6), 0.66, 0.72), n.m("MULTIPLY", n.step(n.noise(rest, 14.0, 2.0), 0.45, 0.7), worn))
    low = n.attr("low")
    chip = n.m("MULTIPLY", n.m("MULTIPLY", n.step(n.noise(rest, 520.0, 2.0, 0.5), 0.70, 0.74), n.step(low, 0.030, 0.003)), min(1.0, 2.0 * worn))
    col = n.mix(chip, col, (0.10, 0.10, 0.105, 1.0))
    height = n.m("ADD", n.m("ADD", n.m("MULTIPLY", n.noise(rest, 260.0, 2.0), 0.000025), n.m("MULTIPLY", edge, 0.00004)),
                 n.m("ADD", n.m("MULTIPLY", hair, -0.000025), n.m("MULTIPLY", chip, -0.00012)))
    rough = n.m("ADD", 0.34, n.m("MULTIPLY", chip, 0.45))
    coat = n.m("SUBTRACT", 1.0, chip)
    n.finish(col, rough, height, coat=coat, more={"Coat Roughness": n.m("ADD", 0.035, n.m("MULTIPLY", hair, 0.45))})
    return mat


def glass(name, tint=(0.42, 0.46, 0.50), mirror=0.2, rough=0.02):
    """A visor's clear sheet: it lets the light through (tinted by `tint`), and mirrors what is round it, the
    more the flatter one looks along it and the more of a `mirror` coating it has (0: plain, 1: a mirror)."""
    mat = _mat(name, "clear")
    n = Net(mat)
    rest = n.attr("rest", "Vector")
    hair = n.m("MULTIPLY", n.step(n.noise(rest, 900.0, 2.0, 0.6), 0.62, 0.75), 0.06)
    n.finish(tuple(tint) + (1.0,), n.m("ADD", rough, hair), 0.0, metallic=float(mirror), coat=1.0,
             more={"Transmission Weight": 1.0 - float(mirror), "IOR": 1.5, "Coat Roughness": 0.02, "Specular IOR Level": 0.6})
    return mat


def plain(name, colour, rough=0.5, metallic=0.0, bump=0.0, scale=400.0, coat=0.0, more=None):
    """One colour with a fine unevenness: rubber trim, a visor's dark glass, a buckle's metal, a seat's shell."""
    mat = _mat(name, "metal" if metallic > 0.5 else ("rubber" if rough > 0.5 else "plastic"))
    n = Net(mat)
    rest = n.attr("rest", "Vector")
    nz = n.noise(rest, scale, 3.0)
    n.finish(tuple(colour) + (1.0,), n.m("ADD", rough, n.m("MULTIPLY", nz, 0.08)), n.m("MULTIPLY", nz, bump), metallic=metallic,
             coat=coat, more=more)
    return mat


def webbing(name, colour=(0.02, 0.02, 0.022), edge=(0.05, 0.05, 0.055)):
    """A strap's webbing: ribs along it, a herringbone across, a firmer edge. Reads `su` (metres along) and
    `sv` (-1..1 across)."""
    mat = _mat(name, "cloth")
    n = Net(mat)
    su, sv = n.attr("su"), n.attr("sv")
    across = n.m("MULTIPLY", sv, 0.024)
    zig = n.m("ADD", su, n.m("MULTIPLY", n.m("PINGPONG", across, 0.004), 0.9))
    rib = n.m("ADD", n.m("MULTIPLY", n.m("SINE", n.m("MULTIPLY", zig, 6.2831853 / 0.0016)), 0.5), 0.5)
    lane = n.m("ADD", n.m("MULTIPLY", n.m("SINE", n.m("MULTIPLY", across, 6.2831853 / 0.008)), 0.5), 0.5)
    rim = n.step(n.m("ABSOLUTE", sv), 0.86, 0.95)
    height = n.m("ADD", n.m("ADD", n.m("MULTIPLY", rib, 0.00016), n.m("MULTIPLY", lane, 0.00012)), n.m("MULTIPLY", rim, 0.0003))
    col = n.mix(n.m("MULTIPLY", rib, 0.5), tuple(colour) + (1.0,), tuple(edge) + (1.0,))
    n.finish(col, n.m("ADD", 0.50, n.m("MULTIPLY", rib, 0.12)), height, sheen=0.25)
    return mat


def knit(name, colour=(0.05, 0.05, 0.055)):
    """A knitted under-hood: fine vertical ribs, matt."""
    mat = _mat(name, "cloth")
    n = Net(mat)
    rest = n.attr("rest", "Vector")
    rib = n.ribs(rest, (0.94, 0.33, 0.05), 0.0019)
    row = n.ribs(rest, (0.0, 0.1, 1.0), 0.0012)
    height = n.m("ADD", n.m("MULTIPLY", rib, 0.00030), n.m("MULTIPLY", n.m("MULTIPLY", row, rib), 0.00012))
    col = n.mix(n.m("MULTIPLY", rib, 0.4), tuple(colour) + (1.0,), tuple(min(1.0, 1.8 * c) for c in colour) + (1.0,))
    n.finish(col, 0.85, n.m("ADD", height, n.m("MULTIPLY", n.noise(rest, 30.0), 0.0006)), sheen=0.5, more={"Sheen Roughness": 0.6})
    return mat
