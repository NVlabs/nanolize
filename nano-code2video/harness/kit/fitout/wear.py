# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The materials of a working place and the age they carry. Blender 4.5, bpy only, Cycles.

    import sys; sys.path.insert(0, "/home/c2v/kit"); from fitout import wear

A render looks rendered when every surface is new and evenly so. A place that is used has been touched, kicked,
wiped, repaired and left: its materials differ in how they take light, and each carries its history where the
history happened. This module gives the materials (each with its own structure at real scale: a weave, a nap, a
grain, a brushing, a peel) and the age (driven by the geometry and by use, never by an even noise).

Materials:  material(kind, ...)   kinds()        flock suede carbon glassfibre anodised steel powdercoat enamel abs
                                                 polycarbonate softtouch rubber foam aramid nylon leather glass clearplastic
Age:        age(objs, years=6, care='working')   one line for a whole place; made of the next six, each usable alone:
            fade  scratches  edges  grime  runs  dust
Use:        touch(objs, where, kind)             'hand' 'foot' 'tool' 'strap' 'seat': what use does where it happens
            swing(objs, pivot, radius)           the arc a corner scratches where something is opened every day
Making:     heat  mould_line  sink  scribe  residue
Repairs:    tape  tape_wrap  witness  sealant  tie  newer  mismatch
Clear:      clear(pane, kind, age)               a pane seen through is never clean; wet_state(pane) when water lies on it
            on_clear(target, age)                dust, prints and fine scratches on a glass another package made
Tools:      layers(mat)  remove(target, effect)  signature(mat)  kind_of(mat)  thrift(target)
            too_big(materials)                   the materials that will render black: too big for Cycles

Every effect takes an amount from 0 to 1 and a seed, is uneven by itself, and is ONE group node (`WEAR:<effect>`)
between what feeds the material's Principled BSDF and the BSDF: its `Amount` can be turned afterwards, its `Mask`
can be fed by any texture or attribute, and remove() takes it out again and leaves the rest as it was. An amount
of 0 puts nothing on and leaves what is there. A material that is too big for Cycles renders black without an
error: an effect that would make it so is refused with a sentence (CHECK, see _apply and too_big). The effects
order themselves (dust lies on what use has done, whichever was called first). Everything is node trees and small
meshes: it is stored in the file and renders on the farm with Python switched off. Lengths are metres unless a
name says `_mm`. See CARD_wear.md, and LOOK at a crop after every call.
"""
import hashlib
import math
import os
import random
import sys

import bpy

_KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _KIT not in sys.path:
    sys.path.append(_KIT)                       # craft.py lives one folder up; appended, so `out/` stays ahead of the kit
import craft  # noqa: E402

_warn = sys.modules['compose_warn'].printer('wear') if 'compose_warn' in sys.modules else print
PREFIX = 'WEAR'
_V = 2                                          # version of the shared groups: a file made with another one gets new groups
_SOCK = {'F': 'NodeSocketFloat', 'V': 'NodeSocketVector', 'C': 'NodeSocketColor', 'S': 'NodeSocketShader'}
_FOLD = {'ADD': lambda a, b, c: a + b, 'SUBTRACT': lambda a, b, c: a - b, 'MULTIPLY': lambda a, b, c: a * b,
         'DIVIDE': lambda a, b, c: a / b if b else 0.0, 'MAXIMUM': lambda a, b, c: max(a, b),
         'MINIMUM': lambda a, b, c: min(a, b), 'MULTIPLY_ADD': lambda a, b, c: a * b + c}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _rgb(c):
    """A colour as three numbers: a name of _COLORS or a tuple."""
    if isinstance(c, str):
        if c not in _COLORS:
            raise ValueError('no colour %r; there are: %s' % (c, ', '.join(sorted(_COLORS))))
        return _COLORS[c]
    return tuple(float(v) for v in tuple(c)[:3])


_COLORS = {'natural': (.78, .78, .80), 'black': (.028, .028, .032), 'red': (.52, .03, .035), 'blue': (.03, .11, .48),
           'gold': (.74, .50, .12), 'orange': (.74, .24, .04), 'green': (.04, .30, .09), 'purple': (.28, .06, .42),
           'grey': (.22, .22, .23), 'white': (.80, .80, .78), 'yellow': (.80, .60, .05), 'titanium': (.45, .43, .41)}


# ------------------------------------------------------------------ plumbing: a node tree and short ways into it
class _B:
    """A node tree and short ways to put nodes into it. A value is a number, a tuple (a vector or a colour) or a
    socket; numbers are folded in Python where both sides are numbers."""

    def __init__(self, nt):
        self.nt = nt
        self._geo = None

    def new(self, kind, **props):
        n = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, sock)
            return
        cur = sock.default_value
        if _num(v):
            sock.default_value = float(v) if not hasattr(cur, '__len__') else ((v, v, v, 1.0) if len(cur) == 4 else (v, v, v))
        else:
            v = tuple(float(x) for x in v)
            sock.default_value = (v + (1.0,) * 4)[:len(cur)] if len(cur) == 4 else (v + (0.0,) * 3)[:3]

    def geo(self):
        if self._geo is None:
            self._geo = self.new('ShaderNodeNewGeometry')
        return self._geo

    # numbers
    def m(self, op, a, b=None, c=None, clamp=False):
        if op in _FOLD and _num(a) and _num(b) and (c is None or _num(c)):
            r = _FOLD[op](a, b, c)
            return min(1.0, max(0.0, r)) if clamp else r
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def add(self, *vs):
        r = vs[0]
        for v in vs[1:]:
            r = self.m('ADD', r, v)
        return r

    def mul(self, *vs):
        r = vs[0]
        for v in vs[1:]:
            r = self.m('MULTIPLY', r, v)
        return r

    def sub(self, a, b):
        return self.m('SUBTRACT', a, b)

    def inv(self, a):
        return self.m('SUBTRACT', 1.0, a)

    def lin(self, a, k, c):
        return self.m('MULTIPLY_ADD', a, k, c)

    def clamp(self, a):
        return self.m('MAXIMUM', a, 0.0, clamp=True)

    def one(self, op, a):
        return self.m(op, a)

    def mixf(self, fac, a, b):
        if _num(fac) and _num(a) and _num(b):
            return a + (b - a) * min(1.0, max(0.0, fac))
        n = self.new('ShaderNodeMix', data_type='FLOAT', clamp_factor=True)
        self.put(n.inputs[0], fac)
        self.put(n.inputs[2], a)
        self.put(n.inputs[3], b)
        return n.outputs[0]

    def ramp(self, v, lo, hi, a=0.0, b=1.0, kind='SMOOTHSTEP'):
        """`a` where v is at lo, `b` where it is at hi, smooth between and held outside (lo may be above hi)."""
        n = self.new('ShaderNodeMapRange', interpolation_type=kind, clamp=True)
        for name, x in (('Value', v), ('From Min', lo), ('From Max', hi), ('To Min', a), ('To Max', b)):
            self.put(n.inputs[name], x)
        return n.outputs[0]

    # vectors and colours
    def vm(self, op, a, b=None, scale=None):
        n = self.new('ShaderNodeVectorMath', operation=op)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs['Scale'], scale)
        return n.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs[0]

    def mixv(self, fac, a, b):
        n = self.new('ShaderNodeMix', data_type='VECTOR', clamp_factor=True)
        self.put(n.inputs[0], fac)
        self.put(n.inputs[4], a)
        self.put(n.inputs[5], b)
        return n.outputs[1]

    def mix(self, fac, a, b, blend='MIX'):
        """Colours; the result is held between 0 and 1, so no layer can make a surface return more light than falls on it."""
        n = self.new('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_factor=True, clamp_result=True)
        self.put(n.inputs[0], fac)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def sep(self, v):
        n = self.new('ShaderNodeSeparateXYZ')
        self.put(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def comb(self, x, y, z=0.0):
        n = self.new('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def vt(self, v, kind='VECTOR', frm='OBJECT', to='WORLD'):
        n = self.new('ShaderNodeVectorTransform', vector_type=kind, convert_from=frm, convert_to=to)
        self.put(n.inputs[0], v)
        return n.outputs[0]

    def rot2(self, uv, deg):
        """Flat coordinates turned so that the pattern's own x axis lies `deg` degrees from u."""
        if not deg:
            return uv
        n = self.new('ShaderNodeMapping', vector_type='POINT')
        n.inputs['Rotation'].default_value = (0.0, 0.0, -math.radians(deg))
        self.put(n.inputs['Vector'], uv)
        return n.outputs[0]

    # textures
    def noise(self, vec, scale, detail=2.0, rough=.5, dims='3D', w=None, distortion=0.0, color=False):
        n = self.new('ShaderNodeTexNoise', noise_dimensions=dims)
        self.put(n.inputs['Vector'], vec)
        self.put(n.inputs['Scale'], scale)
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        if w is not None:
            self.put(n.inputs['W'], w)
        return n.outputs['Color' if color else 'Fac']

    def voronoi(self, vec, scale, feature='F1', dims='3D', rand=1.0):
        n = self.new('ShaderNodeTexVoronoi', voronoi_dimensions=dims, feature=feature)
        self.put(n.inputs['Vector'], vec)
        self.put(n.inputs['Scale'], scale)
        n.inputs['Randomness'].default_value = rand
        return n

    def white(self, v):
        """A number 0..1 per whole number of v."""
        n = self.new('ShaderNodeTexWhiteNoise', noise_dimensions='1D')
        self.put(n.inputs['W'], v)
        return n.outputs['Value']

    def bump(self, height, dist, normal=None, strength=1.0):
        n = self.new('ShaderNodeBump')
        n.inputs['Strength'].default_value = strength
        self.put(n.inputs['Distance'], dist)
        self.put(n.inputs['Height'], height)
        self.put(n.inputs['Normal'], normal)
        return n.outputs[0]

    def group(self, ng, **inputs):
        n = self.new('ShaderNodeGroup')
        n.node_tree = ng
        for k, v in inputs.items():
            self.put(n.inputs[k], v)
        return n


def _fill(ng, ins, outs, build):
    """Give a new group its sockets and its inside: ins [(name, 'F' 'V' 'C', default)], outs [(name, kind)];
    build(B, inputs by name) returns the outputs by name."""
    for name, kind, dv in ins:
        s = ng.interface.new_socket(name=name, in_out='INPUT', socket_type=_SOCK[kind])
        if dv is not None:
            s.default_value = dv
        if kind == 'V':
            s.hide_value = True
    for name, kind in outs:
        ng.interface.new_socket(name=name, in_out='OUTPUT', socket_type=_SOCK[kind])
    gi, go = ng.nodes.new('NodeGroupInput'), ng.nodes.new('NodeGroupOutput')
    B = _B(ng)
    res = build(B, {name: gi.outputs[name] for name, _, _ in ins})
    for name, _ in outs:
        B.put(go.inputs[name], res[name])
    return ng


def _group(name, ins, outs, build):
    """A shared group: made once per file."""
    ng = bpy.data.node_groups.get(name)
    if ng is not None and ng.get('wear_v') == _V:
        return ng
    ng = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    ng['wear_v'] = _V
    return _fill(ng, ins, outs, build)


# ------------------------------------------------------------------ the three shared groups: where, what is near, marks
def _coords_group():
    """Where a point of a surface is, in the object's own axes and in METRES whatever the object's scale, so that a
    weave keeps its size on a scaled box and stays on a thing that moves. P: the point; Pr: the same with an
    offset of its own for every object (forty panels of one material are not forty copies); UV: a flat pair of
    coordinates, projected along the object axis the face looks along most (box mapping without a blend); Tu, Tv:
    the world directions of that pair, for everything that has a grain; Up: how much the face looks up in the
    world; Rand: a number per object."""
    def build(B, i):
        tc, geo, oi = B.new('ShaderNodeTexCoord'), B.geo(), B.new('ShaderNodeObjectInfo')
        x, y, z = B.sep(tc.outputs['Object'])
        ln = [B.vm('LENGTH', B.vt(axis)) for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
        px, py, pz = B.mul(x, ln[0]), B.mul(y, ln[1]), B.mul(z, ln[2])
        P = B.comb(px, py, pz)
        N = B.vt(geo.outputs['Normal'], 'NORMAL', 'WORLD', 'OBJECT')
        ax, ay, az = B.sep(B.vm('ABSOLUTE', N))
        isx = B.m('GREATER_THAN', ax, B.m('MAXIMUM', ay, az))
        isz = B.mul(B.inv(isx), B.m('GREATER_THAN', az, ay))
        off = B.vm('SCALE', (3.7, 1.7, 2.9), scale=oi.outputs['Random'])
        uv = B.comb(B.mixf(isx, px, py), B.mixf(isz, pz, py), 0.0)
        tu = B.vm('NORMALIZE', B.vt(B.mixv(isx, (1, 0, 0), (0, 1, 0))))
        tv = B.vm('NORMALIZE', B.vt(B.mixv(isz, (0, 0, 1), (0, 1, 0))))
        return {'P': P, 'Pr': B.vm('ADD', P, off), 'N': N, 'UV': B.vm('ADD', uv, off), 'Tu': tu, 'Tv': tv,
                'Up': B.sep(geo.outputs['Normal'])[2], 'Rand': oi.outputs['Random']}
    return _group(PREFIX + '_coords', [], [('P', 'V'), ('Pr', 'V'), ('N', 'V'), ('UV', 'V'), ('Tu', 'V'), ('Tv', 'V'),
                                           ('Up', 'F'), ('Rand', 'F')], build)


def _sense_group():
    """What the geometry around a point is like. Edge: 1 on a convex edge or corner, falling to 0 within Radius of
    it (the Bevel node: it compares the face's direction with that of its neighbourhood; where the Ambient
    Occlusion node says the place is a hollow, the edge is an inner one and does not count). Cavity: 1 deep in a
    corner or where another thing stands close, within Reach. Both nodes trace rays; they are switched off for
    every ray that is not the camera's own or its first mirror or glass bounce, so that a mask made of them is
    not one more source of noise in bounced light. (Measured on the cost scene: no difference in render time
    with or without this gate; what saves time is thrift().) Round: the surface's direction with its edges
    rounded off by Radius, for whatever has lost its corners. A label, a tape or a transfer that LIES on the
    surface is not a corner: it shuts off the whole sky within a hair's breadth, which no corner does, and the
    place under it does not count as a hollow."""
    def build(B, i):
        lp, geo = B.new('ShaderNodeLightPath'), B.geo()
        near = B.mul(B.inv(lp.outputs['Is Diffuse Ray']), B.m('LESS_THAN', lp.outputs['Ray Depth'], 2.5))
        gate = B.m('MAXIMUM', lp.outputs['Is Camera Ray'], near)
        bev = B.new('ShaderNodeBevel', samples=4)
        B.put(bev.inputs['Radius'], B.mul(i['Radius'], gate))
        dev = B.inv(B.vm('DOT_PRODUCT', bev.outputs[0], geo.outputs['Normal']))
        ao = B.new('ShaderNodeAmbientOcclusion', samples=6, only_local=False)
        B.put(ao.inputs['Distance'], B.mul(i['Reach'], gate))
        lying = B.new('ShaderNodeAmbientOcclusion', samples=3, only_local=False)
        B.put(lying.inputs['Distance'], B.mul(gate, 3e-4))
        cav = B.mul(B.m('MULTIPLY', B.inv(ao.outputs['AO']), 2.0, clamp=True), B.ramp(lying.outputs['AO'], .08, .35))
        edge = B.mul(B.m('MULTIPLY', dev, 5.0, clamp=True), B.inv(B.m('MULTIPLY', cav, 2.5, clamp=True)))
        return {'Edge': edge, 'Cavity': cav, 'Round': bev.outputs[0]}
    return _group(PREFIX + '_sense', [('Radius', 'F', .003), ('Reach', 'F', .02)], [('Edge', 'F'), ('Cavity', 'F'), ('Round', 'V')], build)


def _marks_group():
    """Thin marks strewn over a surface: scratches, scuffs, cracks, lint, single fibres. One mark per cell (in
    `Density` of the cells). A cell is `Cell` metres across and `Aspect` times as long along the pattern's own x
    axis, which lies at `Angle` (radians from u). A mark is `Length` of its cell long, `Width` metres wide in the
    middle (give or take: the marks with a low Id are the wide ones, those with a high one hairlines) and drawn
    to a point at both ends (`Taper` 0: cut square); it lies along that axis give or take `Spread` (1 = any
    direction: use that with Aspect 1), is bent by `Curve` and waved by `Wobble`. Mask: 1 on a mark; Id: a
    number per mark; Dir: the mark's direction in the flat coordinates; Tilt: the slope across the mark as a
    flat vector, for marks that are grooves (see _tilted).

    The cells are a grid whose rows are each pushed along by their own amount, and a mark lies where it fits
    into its cell and is as long as the cell lets it be in its direction: no mark is cut at a border.

    This group is what a material's size is counted in. Cycles compiles a material into a stack of 255 values
    and gives up without an error when it does not fit (the log says `out of SVM stack space`, the material
    renders black; too_big() finds such materials). Measured with it: every kind of material() takes age() and
    six uses (12 effects) at once; all 17 that exist, on one material, fit only the kinds without marks of
    their own. Keep a material's own count at 2 or below."""
    def build(B, i):
        x, y, _ = B.sep(i['Vector'])
        c0, s0 = B.one('COSINE', i['Angle']), B.one('SINE', i['Angle'])
        px, py = B.add(B.mul(c0, x), B.mul(s0, y)), B.sub(B.mul(c0, y), B.mul(s0, x))
        inv = B.m('DIVIDE', 1.0, i['Cell'])
        sy = B.lin(py, inv, B.mul(i['Seed'], 9.1))
        row = B.one('FLOOR', sy)
        sx = B.add(B.lin(px, B.m('DIVIDE', inv, i['Aspect']), B.mul(i['Seed'], 17.3)), B.mul(B.white(B.add(row, i['Seed'])), 37.0))
        col = B.one('FLOOR', sx)

        def numbers(cx, cy):                                     # three numbers of its own for every cell
            n = B.new('ShaderNodeTexWhiteNoise', noise_dimensions='2D')
            B.put(n.inputs['Vector'], B.comb(cx, cy, 0.0))
            return B.sep(n.outputs['Color'])
        r, g, b = numbers(col, row)
        jx, jy, _ = numbers(B.add(col, 71.5), B.sub(row, 33.5))
        a = B.mul(B.sub(r, .5), i['Spread'], 2 * math.pi)
        c, sn = B.one('COSINE', a), B.one('SINE', a)
        ac, asn = B.one('ABSOLUTE', c), B.one('ABSOLUTE', sn)
        bend = B.lin(i['Curve'], .4, B.mul(i['Wobble'], .12))    # how far a mark leaves its own line, in half lengths
        ex = B.m('MAXIMUM', B.lin(bend, asn, ac), 1e-3)          # what it takes of the cell's length and of its height
        ey = B.m('MAXIMUM', B.lin(bend, ac, asn), 1e-3)
        half = B.m('MINIMUM', B.mul(i['Length'], i['Aspect'], .5),
                   B.m('MINIMUM', B.m('DIVIDE', B.mul(i['Aspect'], .47), ex), B.m('DIVIDE', .47, ey)))
        cx = B.mul(B.lin(jx, 2.0, -1.0), B.m('MAXIMUM', B.sub(B.mul(i['Aspect'], .49), B.mul(half, ex)), 0.0))
        cy = B.mul(B.lin(jy, 2.0, -1.0), B.m('MAXIMUM', B.sub(.49, B.mul(half, ey)), 0.0))
        lx = B.sub(B.mul(B.sub(B.one('FRACT', sx), .5), i['Aspect']), cx)      # from the mark's middle, in units as long as wide
        ly = B.sub(B.sub(B.one('FRACT', sy), .5), cy)
        xa = B.add(B.mul(c, lx), B.mul(sn, ly))
        ya = B.sub(B.mul(c, ly), B.mul(sn, lx))
        t = B.m('DIVIDE', xa, half)                              # -1 .. 1 along the mark
        ya = B.add(ya, B.mul(i['Curve'], B.sub(b, .5), B.mul(t, t), half),
                   B.mul(i['Wobble'], half, .12, B.one('SINE', B.add(B.mul(t, B.lin(g, 5.0, 3.0)), B.mul(b, 40.0)))))
        ident = B.one('FRACT', B.add(B.mul(r, 7.13), B.mul(b, 3.71)))
        taper = B.mixf(i['Taper'], 1.0, B.one('SQRT', B.m('SUBTRACT', 1.0, B.mul(t, t), clamp=True)))
        w = B.mul(B.m('DIVIDE', i['Width'], i['Cell']), taper, B.lin(ident, -1.1, 1.55))
        on = B.mul(B.m('LESS_THAN', B.one('ABSOLUTE', t), 1.0), B.m('LESS_THAN', g, i['Density']))
        mask = B.mul(B.ramp(B.one('ABSOLUTE', ya), B.mul(w, .5), B.mul(w, .2)), on)
        ang = B.add(i['Angle'], a)
        ca, sa = B.one('COSINE', ang), B.one('SINE', ang)
        slope = B.m('DIVIDE', ya, B.m('MAXIMUM', B.mul(w, .5), 1e-6))            # -1 at one rim of the groove, 1 at the other
        slope = B.mul(slope, B.m('LESS_THAN', B.one('ABSOLUTE', slope), 1.0), on)
        return {'Mask': mask, 'Id': ident, 'Dir': B.comb(ca, sa, 0.0), 'Tilt': B.comb(B.mul(sa, slope, -1.0), B.mul(ca, slope), 0.0)}
    return _group(PREFIX + '_marks', [('Vector', 'V', None), ('Cell', 'F', .01), ('Aspect', 'F', 1.0), ('Length', 'F', .8),
                                      ('Width', 'F', 1e-4), ('Density', 'F', .5), ('Angle', 'F', 0.0), ('Spread', 'F', 1.0),
                                      ('Curve', 'F', 0.0), ('Wobble', 'F', 0.0), ('Taper', 'F', 1.0), ('Seed', 'F', 0.0)],
                  [('Mask', 'F'), ('Id', 'F'), ('Dir', 'V'), ('Tilt', 'V')], build)


def _tilted(B, C, normal, tilt, k=1.0):
    """The normal of a surface with grooves in it. tilt: what the marks group gives as Tilt (added up over the
    groups); k: twice the depth of a groove over its half width. Not a Bump node: that runs everything that
    leads to the marks three times, and a material has only so much room (see _marks_group)."""
    if tilt is None:
        return normal
    tx, ty, _ = B.sep(tilt)
    w = B.vm('ADD', B.vm('SCALE', C['Tu'], scale=tx), B.vm('SCALE', C['Tv'], scale=ty))
    return B.vm('NORMALIZE', B.vm('SUBTRACT', normal, B.vm('SCALE', w, scale=k)))


def _surface(B, mapping='box', uv_m=1.0, seed=0, uv_map=''):
    """The coordinates a material or an effect is built on (the outputs of the coords group, see there). mapping
    'uv' takes the flat pair from a UV map instead: uv_m is the size in metres that the 0..1 square of the map
    covers (a number or a pair), the grain then follows the map's u."""
    g = B.group(_coords_group())
    C = {k: g.outputs[k] for k in ('P', 'Pr', 'N', 'UV', 'Tu', 'Tv', 'Up', 'Rand')}
    if mapping == 'uv':
        w, h = (uv_m, uv_m) if _num(uv_m) else uv_m
        uvn = B.new('ShaderNodeUVMap')
        tan = B.new('ShaderNodeTangent', direction_type='UV_MAP')
        uvn.uv_map = tan.uv_map = uv_map
        C['UV'] = B.vm('MULTIPLY', uvn.outputs['UV'], (w, h, 0.0))
        C['Tu'] = tan.outputs[0]
        C['Tv'] = B.vm('NORMALIZE', B.vm('CROSS_PRODUCT', B.geo().outputs['Normal'], tan.outputs[0]))
    elif mapping != 'box':
        raise ValueError("mapping must be 'box' or 'uv'")
    s = float(seed)
    off = ((s * 1.37) % 7.0, (s * .73) % 7.0, (s * .31) % 7.0)
    C['Ps'] = B.vm('ADD', C['Pr'], off) if seed else C['Pr']
    C['UVs'] = B.vm('ADD', C['UV'], off) if seed else C['UV']
    return C


def _axes(B, C, deg):
    """World directions of a pattern's own x and y axes when it is turned by deg from u."""
    if not deg:
        return C['Tu'], C['Tv']
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (B.vm('ADD', B.vm('SCALE', C['Tu'], scale=c), B.vm('SCALE', C['Tv'], scale=s)),
            B.vm('ADD', B.vm('SCALE', C['Tu'], scale=-s), B.vm('SCALE', C['Tv'], scale=c)))


# ------------------------------------------------------------------ what a surface is, and what lies under it
# class: how a surface of this kind ages. Materials of material() carry it; for other materials it is guessed from
# the name, then from the numbers of the Principled BSDF (see _cls).
_NAMES = (('rubber', 'rubber'), ('tyre', 'rubber'), ('flock', 'pile'), ('suede', 'pile'), ('velvet', 'pile'), ('carpet', 'pile'),
          ('leather', 'leather'), ('webbing', 'cloth'), ('strap', 'cloth'), ('cloth', 'cloth'), ('fabric', 'cloth'),
          ('nylon', 'cloth'), ('canvas', 'cloth'), ('foam', 'foam'), ('pad', 'foam'), ('carbon', 'laminate'), ('anod', 'anodised'),
          ('zinc', 'plated'), ('plated', 'plated'), ('galv', 'plated'), ('chrome', 'metal'), ('stainless', 'metal'),
          ('steel', 'metal'), ('alumin', 'metal'), ('brass', 'metal'), ('copper', 'metal'), ('iron', 'metal'),
          ('paint', 'paint'), ('powder', 'paint'), ('enamel', 'paint'), ('lacquer', 'paint'), ('glass', 'clear'),
          ('perspex', 'clear'), ('acrylic', 'clear'), ('polycarb', 'gloss'), ('soft', 'softtouch'), ('plastic', 'plastic'),
          ('abs', 'plastic'), ('vinyl', 'plastic'), ('wood', 'wood'), ('ply', 'wood'))
# the kinds of kit/fitout/parts.py (its materials carry `fit_kind`); 'clear' is left alone by age
_FIT = dict(zinc='plated', zinc_yellow='plated', black_oxide='plated', stainless='metal', steel='metal', weld='metal', alu='metal',
            anodised='anodised', brass='metal', copper='metal', chrome='metal', lead='metal', spring_steel='metal', paint='paint',
            plastic='plastic', nylon='plastic', rubber='rubber', pvc='plastic', heatshrink='plastic', conduit='plastic',
            silicone='rubber', braid='metal', sleeve='cloth', webbing='cloth', thread='cloth', elastic='cloth', fabric='cloth',
            hook_loop='pile', foam='foam', vinyl='plastic', tape_cloth='cloth', tape_pvc='plastic', tape_alu='metal', clear='clear',
            glass='clear', label='paint', insert='plastic', liquid='clear', shadow='clear')
# what shows where the top of a surface is gone
_BARE = {'steel': dict(color=(.36, .36, .37), metal=1.0, rough=.34, coat=0.0, sheen=0.0, flat=1.0),
         'aluminium': dict(color=(.80, .80, .82), metal=1.0, rough=.26, coat=0.0, sheen=0.0, flat=1.0),
         'plastic': dict(color=(.11, .11, .115), metal=0.0, rough=.42, coat=0.0, sheen=0.0, flat=1.0),
         'wood': dict(color=(.42, .30, .19), metal=0.0, rough=.65, coat=0.0, sheen=0.0, flat=.5),
         'primer': dict(color=(.47, .46, .44), metal=0.0, rough=.78, coat=0.0, sheen=0.0, flat=1.0)}
# where an edge is rubbed or a scratch is deep: through the top (paint, plating, pile) or the same stuff changed
_WORN = {'paint': 'under', 'anodised': 'aluminium', 'wood': 'wood',
         'plated': dict(color=(.30, .29, .28), metal=1.0, rough=.46, coat=0.0),
         'metal': dict(mul=1.22, rough_mul=.6),
         'plastic': dict(mul=1.5, add=.02, rough_mul=.55, flat=.9),
         'softtouch': dict(color=(.06, .06, .065), rough=.4, sheen=0.0, flat=1.0),
         'gloss': dict(add=.03, rough=.5),
         'rubber': dict(color=(.14, .14, .135), rough=.86, k=.6),
         'pile': dict(color=(.075, .07, .065), rough=.6, sheen=0.0, flat=1.0),
         'cloth': dict(mul=1.3, add=.03, rough=1.0, sheen=.8),
         'leather': dict(color=(.42, .30, .20), rough_mul=.8, k=.7),
         'laminate': dict(add=.04, coat_rough=.5, k=.8),
         'foam': dict(mul=1.35, add=.02, rough=1.0)}
# where hands have been for years: polished, greasy, the texture gone
_HANDLED = {'paint': dict(mul=.84, rough_mul=.5), 'anodised': dict(mul=1.05, rough_mul=.55), 'wood': dict(mul=.8, rough=.3),
            'plated': dict(mul=1.08, rough_mul=.5), 'metal': dict(mul=1.1, rough_mul=.5),
            'plastic': dict(mul=.8, rough=.22, flat=.85), 'softtouch': dict(mul=.9, rough=.27, sheen=0.0, flat=.7),
            'gloss': dict(rough=.2, k=.6), 'rubber': dict(mul=.7, rough=.38),
            'pile': dict(mul=.8, rough=.4, sheen=.05, flat=.95, coat=.35, coat_rough=.36), 'cloth': dict(mul=.8, rough=.62, sheen=.1, flat=.5, coat=.08, coat_rough=.5),
            'leather': dict(mul=.75, rough=.24), 'laminate': dict(mul=.95, coat_rough=.12, k=.7),
            'foam': dict(mul=.8, rough=.5, flat=.6)}
# a light scratch or scuff that does not go through: a gloss goes dull, a matt surface goes smooth and pale
_SCUFFED = {'paint': dict(add=.02, rough=.5, k=.8), 'anodised': dict(add=.05, rough=.45, k=.7), 'wood': dict(add=.04, rough=.6),
            'plated': dict(mul=1.1, rough=.42), 'metal': dict(mul=1.15, rough_mul=.75),
            'plastic': dict(mul=1.3, add=.012, rough_mul=.75, flat=.6), 'softtouch': dict(mul=1.2, rough=.4, sheen=0.0),
            'gloss': dict(add=.025, rough=.45), 'rubber': dict(mul=1.5, add=.01, rough=.8),
            'pile': dict(mul=1.25, add=.01, sheen=.4, k=.6), 'cloth': dict(mul=1.2, add=.02, rough=1.0),
            'leather': dict(mul=1.3, add=.02, rough_mul=1.2, k=.6), 'laminate': dict(add=.03, coat_rough=.4, k=.7),
            'foam': dict(mul=1.3, add=.015, rough=1.0)}
_CH = (('Base Color', 'C'), ('Metallic', 'F'), ('Roughness', 'F'), ('Coat Weight', 'F'), ('Coat Roughness', 'F'),
       ('Sheen Weight', 'F'), ('Normal', 'V'))
_RANK = {'heat': 10, 'mould_line': 11, 'sink': 12, 'scribe': 13, 'fade': 20, 'scratches': 30, 'edges': 40, 'touch': 50,
         'swing': 52, 'residue': 60, 'grime': 70, 'runs': 72, 'dust': 80, 'cover': 90}


_MOST = 12                                      # effects on one material that every kind was found to take (too_big)
CHECK = True                                    # an effect that would make a material too big for Cycles is refused (_apply)
_PLAIN = 6                                      # effects every kind takes for sure (age() has six): put on without asking Cycles
_LONG = 260                                     # nodes of one effect above which it is asked for (a long list of places)


def _emits(p):
    s, c = p.inputs['Emission Strength'], p.inputs['Emission Color']
    return (s.is_linked or s.default_value > 0) and (c.is_linked or max(c.default_value[:3]) > 0)


def _lit(mat):
    """Does this material give the light itself (a screen's picture, a lit dial, whatever emits)? Asked apart
    from the class, because a package may call such a thing 'clear' to have it left alone."""
    p = craft.principled(mat)
    return mat.get('pn_of') in ('page', 'dial') or (p is not None and _emits(p))


def _cls(mat):
    """The class a material ages by: its custom property `wear_class` if it has one (any package may set it:
    paint anodised plated metal plastic softtouch gloss rubber pile cloth leather laminate foam wood ink clear
    lit), else what another package of the kit says it is, else a word in its name (_NAMES), else the numbers
    of its Principled BSDF. 'lit' (whatever emits, a screen's picture, a lit dial) is never aged: what ages is
    the glass in front of it (on_clear). 'clear' is left to clear() and on_clear(). 'ink' takes what settles
    on it and no chips or scratches."""
    c = mat.get('wear_class')
    if c:
        return c
    pn, p = mat.get('pn_of'), craft.principled(mat)                    # pn_of: what kit/fitout/panels.py says a material is
    if pn in ('lens', 'cover', 'crystal', 'lamps'):                    # seen through
        return 'clear'
    if _lit(mat):                                                      # a picture that is lit, a lamp, a lit needle
        return 'lit'
    if pn in ('ink', 'print', 'groove', 'emboss'):                     # type on a plate: it takes dust and dirt, no chips
        return 'ink'
    metal = _insert_point(p, 'Metallic', -1) if p is not None else None     # what fed it before any effect of wear
    if pn == 'finish' and p is not None:
        return 'metal' if metal.is_linked or metal.default_value > .5 else 'paint'
    if mat.get('fit_kind') in _FIT:                                    # what kit/fitout/parts.py says a material is
        return _FIT[mat['fit_kind']]
    low = mat.name.lower()
    for word, cls in _NAMES:
        if word in low:
            return cls
    if p is None:
        return 'paint'
    v = lambda name: float(p.inputs[name].default_value)       # noqa: E731
    if v('Transmission Weight') > .5:
        return 'clear'
    if metal.default_value > .5 or metal.is_linked:
        return 'metal'
    if v('Sheen Weight') > .5:
        return 'pile'
    return 'paint' if v('Roughness') < .45 else 'plastic'


def kind_of(mat):
    """What wear knows of a material: dict(kind=the name material() made it by or None, cls=the class it ages
    by, under=what shows where it is worn through)."""
    return dict(kind=mat.get('wear_kind'), cls=_cls(mat), under=mat.get('wear_under'))


def _target(mat, cls, table):
    """The surface a mask moves this material towards: an entry of one of the tables above, with 'under' filled
    in from what the material says lies under it."""
    t = table.get(cls, table['paint'])
    if t == 'under':
        u = mat.get('wear_under') or 'steel'
        t = _BARE[u] if isinstance(u, str) else dict(_BARE['plastic'], color=tuple(u)[:3])
    elif isinstance(t, str):
        t = _BARE[t]
    return t


def _toward(B, ch, m, t):
    """Move the channels of a surface towards the surface `t` where the mask m is 1. t: color (to this colour), mul
    and add (the same colour, darker or paler), rough or rough_mul, metal, coat, coat_rough, sheen, flat (how much
    of the fine relief goes), k (strength)."""
    out = dict(ch)
    if t.get('k', 1.0) != 1.0:
        m = B.mul(m, t['k'])
    col = ch['Base Color']
    if 'color' in t:
        col = B.mix(m, col, t['color'])
    if 'mul' in t:
        col = B.mix(m, col, (t['mul'],) * 3, 'MULTIPLY')
    if 'add' in t:
        col = B.mix(m, col, (t['add'],) * 3, 'ADD')
    out['Base Color'] = col
    if 'rough' in t:
        out['Roughness'] = B.mixf(m, ch['Roughness'], t['rough'])
    elif 'rough_mul' in t:
        out['Roughness'] = B.m('MULTIPLY', ch['Roughness'], B.mixf(m, 1.0, t['rough_mul']), clamp=True)
    for key, name in (('metal', 'Metallic'), ('coat', 'Coat Weight'), ('coat_rough', 'Coat Roughness'), ('sheen', 'Sheen Weight')):
        if key in t:
            out[name] = B.mixf(m, ch[name], t[key])
    if t.get('flat'):
        out['Normal'] = B.mixv(B.mul(m, t['flat']), ch['Normal'], B.geo().outputs['Normal'])
    return out


# ------------------------------------------------------------------ an effect is one group node; putting in, taking out
def _materials(target, clear=False, every=False):
    """The materials of objects, of a collection or of a list of either; or the materials given. Each once, in the
    order met; those without a Principled BSDF are left out, what is lit too, and panes (class 'clear') unless
    asked for. every=True: all that have nodes."""
    out, seen = [], set()

    def take(x):
        if isinstance(x, bpy.types.Material):
            if x.name not in seen and x.use_nodes and (every or (
                    craft.principled(x) is not None and _cls(x) != 'lit' and (clear or _cls(x) != 'clear'))):
                seen.add(x.name)
                out.append(x)
        elif isinstance(x, bpy.types.Collection):
            for o in x.all_objects:
                take(o)
        elif isinstance(x, bpy.types.Object):
            for slot in x.material_slots:
                if slot.material is not None:
                    take(slot.material)
        elif isinstance(x, (list, tuple, set, bpy.types.bpy_prop_collection)):
            for y in x:
                take(y)
        elif x is not None:                      # a name, a mesh: nothing would be aged and nobody would know
            raise ValueError('wear: cannot take %r: give objects, a collection, materials, or a list of them' % (x,))
    take(target)
    return out


def _objects(target):
    if isinstance(target, bpy.types.Object):
        return [target]
    if isinstance(target, bpy.types.Collection):
        return list(target.all_objects)
    if isinstance(target, (list, tuple, set, bpy.types.bpy_prop_collection)):
        return [o for x in target for o in _objects(x)]
    return []


def _is_layer(n, effect=None):
    return n.type == 'GROUP' and n.name.startswith(PREFIX + ':') and not n.name.startswith(PREFIX + ':~') and \
        (effect is None or n.name == effect or n.name.split(':')[1].split('.')[0] == effect)


def _insert_point(p, channel, rank):
    """The socket a new effect of this rank feeds: the BSDF's, or that of the first later effect in the chain, so
    that dust lies on top of what use has done whichever was called first."""
    sock = p.inputs[channel]
    while sock.is_linked:
        n = sock.links[0].from_node
        if _is_layer(n) and n.get('wear_rank', 0) > rank and channel in n.inputs:
            sock = n.inputs[channel]
        else:
            break
    return sock


def _rejoin(mat):
    """Where hands and feet go there is no dust: every effect that says where something is handled (an output
    `Handled`) is led into every effect that can be kept clear (an input `Clear`), whatever the order of calls."""
    nt = mat.node_tree
    for n in [n for n in nt.nodes if n.name.startswith(PREFIX + ':~')]:
        nt.nodes.remove(n)
    hands = sorted((n for n in nt.nodes if _is_layer(n) and 'Handled' in n.outputs), key=lambda n: n.name)
    for d in [n for n in nt.nodes if _is_layer(n) and 'Clear' in n.inputs]:
        for link in list(d.inputs['Clear'].links):
            nt.links.remove(link)
        src = None
        for h in hands:
            if src is None:
                src = h.outputs['Handled']
            else:
                j = nt.nodes.new('ShaderNodeMath')
                j.operation, j.name = 'MAXIMUM', PREFIX + ':~join'
                nt.links.new(src, j.inputs[0])
                nt.links.new(h.outputs['Handled'], j.inputs[1])
                src = j.outputs[0]
        if src is not None:
            nt.links.new(src, d.inputs['Clear'])


def _apply(mat, effect, build, amount, seed, extra_in=(), extra_out=(), replace=True, zones=None, ref=None):
    """Put one effect into a material as one group node. build(B, ch, amt, C, i) gets the incoming channels, the
    amount (Amount x Mask x zones), the coordinates and the group's inputs, and returns the channels it changed."""
    p = craft.principled(mat)
    if p is None:
        return None
    if amount <= 0:                             # amount 0 is "none of it": nothing is put in, and what is there stays
        return None                             # (remove() is what takes an effect away)
    nt = mat.node_tree
    # a material that other things carry too: the effect is for the objects of this call only (they get a custom
    # property, the effect's Mask reads it), and an earlier call for other objects keeps its own node
    objs = _CALL['objects']
    mine = set(o.name for o in objs)
    shared = bool(objs) and any(o.name not in mine and any(sl.material == mat for sl in o.material_slots) for o in bpy.data.objects)
    key = 'wear_' + hashlib.md5(','.join(sorted(mine)).encode()).hexdigest()[:8] if shared else None
    ins = [('Amount', 'F', float(min(1.0, amount))), ('Mask', 'F', 1.0), ('Seed', 'F', float(seed))] + \
        [(c, k, None) for c, k in _CH] + list(extra_in)

    def inner(B, i):
        ch = {c: i[c] for c, _ in _CH}
        # a vector socket that nothing feeds is (0, 0, 0), not the surface's normal
        ch['Normal'] = B.mixv(B.m('GREATER_THAN', B.vm('LENGTH', i['Normal']), .5), B.geo().outputs['Normal'], i['Normal'])
        C = _surface(B)
        C['phase'] = _phase(B, i['Seed'], seed)
        shift = B.vm('SCALE', (13.7, 7.3, 3.1), scale=C['phase'])
        C['Ps'], C['UVs'] = B.vm('ADD', C['Pr'], shift), B.vm('ADD', C['UV'], shift)
        amt = B.mul(i['Amount'], i['Mask'])
        if zones:                               # a zone may double an effect, never take it past its own range
            amt = B.m('MULTIPLY', amt, _zone_factor(B, zones, ref), clamp=True)
        out = dict(ch)
        out.update(build(B, ch, amt, C, i) or {})
        out['Base Color'] = B.mix(0.0, out['Base Color'], (0, 0, 0))        # held between 0 and 1
        return out
    # the new layer is built before the one it replaces is taken out: a place that cannot be built (too many
    # points in a zone) raises here, and the material keeps what it had
    ng = bpy.data.node_groups.new('%s_%s' % (PREFIX, effect), 'ShaderNodeTree')
    try:
        _fill(ng, ins, list(_CH) + list(extra_out), inner)
    except Exception:
        bpy.data.node_groups.remove(ng)
        raise
    def insert(m, real):
        nt, p = m.node_tree, craft.principled(m)
        if replace:
            for old in [n for n in nt.nodes if _is_layer(n, effect)]:
                if key is None or old.get('wear_only') in (None, key):
                    _take_out(nt, old)
        node = nt.nodes.new('ShaderNodeGroup')
        node.node_tree = ng
        node.name, node.label = '%s:%s' % (PREFIX, effect), 'wear: ' + effect
        node['wear_rank'] = _RANK[effect]
        node.location = (p.location.x - 260, p.location.y + 40 * (_RANK[effect] - 40))
        for c, _ in _CH:
            to = _insert_point(p, c, _RANK[effect])
            if to.is_linked:
                nt.links.new(to.links[0].from_socket, node.inputs[c])
            elif c != 'Normal':
                node.inputs[c].default_value = to.default_value
            nt.links.new(node.outputs[c], to)
        if key is not None:
            if real:
                for o in objs:
                    o[key] = 1.0
            gate = nt.nodes.new('ShaderNodeAttribute')
            gate.name, gate.label = PREFIX + '_only', 'wear: only the objects it was called for'
            gate.attribute_type, gate.attribute_name = 'OBJECT', key
            gate.location = (node.location.x - 200, node.location.y)
            nt.links.new(gate.outputs['Fac'], node.inputs['Mask'])
            node['wear_only'] = key
        _rejoin(m)
        return node
    # Cycles drops a material that is too big for it and renders it BLACK. What decides is not the number of
    # effects but how many values wait at once inside them (see too_big), and only Cycles counts that. So past
    # the six effects every kind was seen to take, and for an effect with a long list of places, the effect
    # is first put on a copy of the material and Cycles is asked; if the copy is too big the call is refused
    # and the material keeps what it had.
    # (age() asks once for all its materials when its six effects are on: see _settle)
    count = sum(1 for n in nt.nodes if _is_layer(n)) + 1
    if CHECK and not _CALL.get('later') and (
            count > _PLAIN or len(ng.nodes) > _LONG or nt.nodes.get(PREFIX + '_thrift') is not None or
            mat.get('wear_kind') is None):       # a material of another package may be near the limit as it comes
        trial = mat.copy()
        try:
            insert(trial, False)
            bad = too_big([trial], say=False)
        finally:
            bpy.data.materials.remove(trial)
        if bad:
            if ng.users == 0:
                bpy.data.node_groups.remove(ng)
            raise ValueError('wear: %s was not put on material %r: with it the material would be too big for Cycles, which '
                             'renders such a material BLACK (it has: %s). Take an effect off it first (wear.remove(x, name)), '
                             'give this call fewer places, or give the thing a second material.'
                             % (effect, mat.name, ', '.join(l['effect'] for l in layers(mat)) or 'no effect yet'))
    node = insert(mat, True)
    count = sum(1 for n in nt.nodes if _is_layer(n))
    if count == _MOST + 1 and not CHECK:        # said once, where the room that was measured ends: too_big() knows
        _warn('wear: %d effects on material %r: more than every kind was seen to take (%d). Call wear.too_big() '
              'before saving: a material Cycles cannot compile renders black.' % (count, mat.name, _MOST), flush=True)
    return node


def _keep(out, node):
    if node is not None:
        out.append(node)


def _settle(mats, order=('fade', 'runs', 'scratches', 'grime', 'edges', 'dust')):
    """After age(): no material of its call may be too big for Cycles (it would render black). From one that is,
    the effects of age are taken off again, the least seen first, until it fits, and a line says which."""
    for name in too_big(mats, say=False):
        m, took = bpy.data.materials[name], []
        for effect in order:
            if remove(m, effect):
                took.append(effect)
                if not too_big([m], say=False):
                    break
        else:
            _warn('wear: material %r is too big for Cycles even without the effects of age(): it renders BLACK. '
                  'Take other effects off it (wear.layers(mat) lists them).' % name, flush=True)
            continue
        _warn('wear: age() took %s off material %r again: with all six it would be too big for Cycles and render '
              'black.' % (', '.join(took), name), flush=True)


def _phase(B, sock, seed):
    """The number an effect's Seed moves its patterns by. The patterns are moved by metres times this, and a
    float keeps seven digits: with a seed like a date (20261221) nothing finer than tens of metres would be
    left of a millimetre pattern. A seed above 8 is therefore folded to a number between -1 and 1 that is its
    own (the group's Seed socket still scales it: turning it by hand keeps working for small steps)."""
    if abs(seed) <= 8:
        return sock
    return B.mul(sock, random.Random(float(seed)).uniform(-1.0, 1.0) / seed)


def remove(target, effect=None):
    """Take effects out of materials again (of objects, a collection, or materials): all of them, or those of one
    name ('dust', 'edges', 'touch' ...). What fed an effect feeds again what the effect fed; a number goes back
    into its socket. Returns how many were taken out."""
    count = 0
    for mat in _materials(target, every=True):
        nt = mat.node_tree
        for node in [n for n in nt.nodes if _is_layer(n, effect)]:
            _take_out(nt, node)
            count += 1
        _rejoin(mat)
    return count


def _take_out(nt, node):
    """One effect node out of its tree: what fed it feeds again what it fed."""
    gate = node.inputs['Mask'].links[0].from_node if 'Mask' in node.inputs and node.inputs['Mask'].is_linked else None
    if gate is not None and gate.name.startswith(PREFIX + '_only'):
        nt.nodes.remove(gate)
    for out in node.outputs:
        inp = node.inputs.get(out.name)
        for link in list(out.links):
            to = link.to_socket
            nt.links.remove(link)
            if inp is None:
                continue
            if inp.is_linked:
                nt.links.new(inp.links[0].from_socket, to)
            elif out.name != 'Normal' and hasattr(to, 'default_value'):
                to.default_value = inp.default_value
    ng = node.node_tree
    nt.nodes.remove(node)
    if ng is not None and ng.users == 0:
        bpy.data.node_groups.remove(ng)


def layers(mat):
    """The effects a material carries, in the order they lie on it: [dict(effect, amount, seed, node)]."""
    out = [dict(effect=n.name.split(':')[1].split('.')[0], amount=float(n.inputs['Amount'].default_value),
                seed=float(n.inputs['Seed'].default_value), node=n.name, rank=n.get('wear_rank', 0))
           for n in mat.node_tree.nodes if _is_layer(n)] if mat.use_nodes else []
    return sorted(out, key=lambda d: (d['rank'], d['node']))


_SKIP = {'name', 'label', 'location', 'location_absolute', 'width', 'width_hidden', 'height', 'dimensions', 'select', 'hide',
         'mute', 'show_options', 'show_preview', 'show_texture', 'use_custom_color', 'color', 'warning_propagation', 'parent',
         'bl_idname', 'bl_label', 'bl_description', 'bl_icon', 'bl_static_type', 'bl_width_default', 'bl_width_min',
         'bl_width_max', 'bl_height_default', 'bl_height_min', 'bl_height_max', 'type', 'color_tag'}


def _plain(v):
    if isinstance(v, float):
        return float('%.5g' % v)
    if isinstance(v, (int, bool, str)) or v is None:
        return v
    try:
        return tuple(_plain(float(x)) for x in v)
    except TypeError:
        return getattr(v, 'name', str(type(v)))


def _tree_digest(nt, cache):
    if nt.name in cache:
        return cache[nt.name]
    order, stack = {}, sorted((n for n in nt.nodes if n.type in ('OUTPUT_MATERIAL', 'GROUP_OUTPUT')), key=lambda n: n.name)[::-1]
    nodes = []
    while stack:                                             # every node that reaches an output, in the order met
        n = stack.pop()
        if n.name in order:
            continue
        order[n.name] = len(order)
        nodes.append(n)
        for s in reversed(n.inputs):
            if s.is_linked:
                stack.append(s.links[0].from_node)
    rows = []
    for n in nodes:
        row = [n.bl_idname, n.mute]
        if n.type in ('RGB', 'VALUE'):
            row.append(_plain(n.outputs[0].default_value))
        for pr in n.bl_rna.properties:
            if pr.identifier in _SKIP or pr.is_readonly or pr.type in ('POINTER', 'COLLECTION'):
                continue
            row.append((pr.identifier, _plain(getattr(n, pr.identifier))))
        if n.type == 'GROUP' and n.node_tree is not None:
            row.append(('tree', _tree_digest(n.node_tree, cache)))
        if n.type == 'VALTORGB':
            row.append(('ramp', [(_plain(e.position), _plain(e.color)) for e in n.color_ramp.elements]))
        for attr in ('object', 'image'):
            if getattr(n, attr, None) is not None:
                row.append((attr, getattr(n, attr).name))
        for s in n.inputs:
            if s.is_linked:
                link = s.links[0]
                row.append((s.identifier, 'from', order[link.from_node.name], link.from_socket.identifier))
            elif hasattr(s, 'default_value'):
                row.append((s.identifier, _plain(s.default_value)))
        rows.append(row)
    cache[nt.name] = hashlib.sha256(repr(rows).encode()).hexdigest()[:20]
    return cache[nt.name]


def signature(mat):
    """A digest of what a material's node tree computes: the nodes that reach the output with their settings,
    numbers and links, groups included; names and places of nodes do not count. Two materials with the same
    digest render the same; the tests use it for 'the same seed gives the same material' and for 'taking an
    effect out leaves what was there'."""
    return _tree_digest(mat.node_tree, {}) if mat.use_nodes else ''


# ------------------------------------------------------------------ materials
# Each builder gets the tree (B), the Principled BSDF (p), the coordinates (C) and its options (o), sets the BSDF's
# inputs and returns what age needs to know: the class, and what lies under the surface.
def _set(B, p, values):
    for name, v in values.items():
        B.put(p.inputs[name], v)


def _grey(B, v):
    return B.comb(v, v, v)


def _pale(col, k=3.0, add=.1):
    return tuple(min(1.0, c * k + add) for c in col)


def _lint(B, C, col, amount):
    """Lint and dust that show on a dark matt surface: pale fibres of a few millimetres, each bent its own way and
    none as bright as the next, and specks of no particular shape."""
    m = 0.0
    for cell, width, seed in ((.009, 5e-5, 1.0), (.005, 3.5e-5, 2.0)):
        mk = B.group(_marks_group(), Vector=C['UVs'], Cell=cell, Length=.7, Width=width, Density=amount, Spread=1.0, Curve=1.2,
                     Wobble=1.0, Seed=seed)
        m = B.m('MAXIMUM', m, B.mul(mk.outputs['Mask'], B.lin(mk.outputs['Id'], .55, .2)))
    sp = B.voronoi(C['UVs'], 1.0 / .003, 'F1', '2D', rand=.8)
    r, g, b = B.sep(sp.outputs['Color'])
    ragged = B.add(sp.outputs['Distance'], B.mul(B.sub(B.noise(C['UVs'], 1.0 / .0003, 1.0), .5), .12))
    dot = B.mul(B.ramp(ragged, B.lin(g, .09, .03), .01), B.m('LESS_THAN', r, amount * .5), B.lin(b, .5, .12))
    return B.mix(B.m('MAXIMUM', m, dot), col, (.5, .49, .46))


def _pile(B, p, C, o):
    """Flock and synthetic suede: no highlight at all, a pale bloom towards the edge of every curve (the sheen
    lobe: light caught in the tips of the fibres), a grain of fibre tips one can count at arm's length, and a nap.
    The fibres lean the way a hand or a cloth last went over them, and a patch that leans towards the light is
    paler than one that leans away: the tone of the patches changes as the eye or the light moves. Flock leans
    in soft blotches, suede in the strokes of the hand."""
    col, nap, f = o['color'], o['nap'], o['fibre_mm'] * .001
    tips = B.voronoi(C['Ps'], 1.0 / f, 'F1').outputs['Distance']
    fib = B.noise(C['Ps'], 1.3 / f, 2.0, .6)
    grain = B.add(B.mul(B.ramp(tips, .55, .1), .45), B.mul(fib, .8))        # light on the tips, dark between them
    clump = B.noise(C['Ps'], 240.0, 2.0, .5)
    if o['strokes']:
        u, v, _ = B.sep(B.rot2(C['UVs'], o['direction_deg']))
        pm = o['patch_m']
        a = B.noise(B.comb(B.mul(u, 1.0 / (pm * 3.0)), B.mul(v, 1.0 / (pm * .45)), 0.0), 1.0, 2.0, .45, dims='2D', distortion=.3)
        tone = B.ramp(a, .38, .62, -.5, .5)
        lean = B.vm('SCALE', _axes(B, C, o['direction_deg'])[0], scale=B.mul(tone, .5 * nap))
    else:
        n3 = B.vm('SUBTRACT', B.noise(C['Ps'], 1.0 / o['patch_m'], 1.5, .45, color=True), (.5, .5, .5))
        tone = B.mul(B.sep(n3)[0], 2.0)
        lean = B.vt(B.vm('SCALE', n3, scale=.7 * nap))
    normal = B.vm('NORMALIZE', B.vm('ADD', B.geo().outputs['Normal'], lean))
    v = B.mul(B.lin(grain, .9, .5), B.lin(clump, .24, .88), B.lin(tone, .2 * nap, 1.0))
    c = B.mix(1.0, col, _grey(B, v), 'MULTIPLY')
    if o['lint'] > 0:
        c = _lint(B, C, c, o['lint'])
    _set(B, p, {'Base Color': c, 'Roughness': 1.0, 'Specular IOR Level': o['spec'], 'Sheen Weight': o['sheen'],
                'Sheen Roughness': o['sheen_rough'], 'Sheen Tint': _pale(col, 3.0, .12) + (1.0,),
                'Normal': B.bump(grain, f * .25, normal, .7)})
    return dict(cls='pile', under='plastic', vary=(.004, .03, 0.0))


def _weave(B, uv, pitch, twill, wander=.15, flat=False):
    """A woven sheet as numbers. pitch: metres from one tow or yarn to the next. Returns warp (1 where the family
    that runs along v lies on top), edge (0 at the side of a piece, 1 on it: a round yarn, or with flat=True a
    ribbon with a narrow shoulder), crimp (0 where a piece dives under the next, 1 on its crown), height (the two
    multiplied), tid (a number per tow) and g (the coordinates in cells). The lines of a real weave are never
    straight: the coordinates wander by `wander` of a cell."""
    g = B.vm('SCALE', uv, scale=1.0 / pitch)
    if wander:
        w = B.vm('SUBTRACT', B.noise(g, 1.0 / 14.0, 1.0, .4, color=True), (.5, .5, .5))
        g = B.vm('ADD', g, B.vm('MULTIPLY', w, (2.0 * wander, 2.0 * wander, 0.0)))
    gx, gy, _ = B.sep(g)
    i, j, fx, fy = B.one('FLOOR', gx), B.one('FLOOR', gy), B.one('FRACT', gx), B.one('FRACT', gy)
    n = 4.0 if twill else 2.0
    k = B.m('FLOORED_MODULO', B.add(i, j), n)
    warp = B.m('LESS_THAN', k, n / 2 - .5)
    across, along = B.mixf(warp, fy, fx), B.mixf(warp, fx, fy)
    if twill:                                                   # a float is two cells long
        along = B.mul(B.add(B.mixf(warp, B.sub(k, 2.0), k), along), .5)
    crimp = B.lin(B.one('SINE', B.mul(along, math.pi)), .5, .5)
    if flat:
        edge = B.ramp(B.m('MINIMUM', across, B.inv(across)), 0.0, .14)
    else:
        edge = B.one('SQRT', B.one('SINE', B.mul(across, math.pi)))
    tid = B.white(B.mixf(warp, B.add(j, 517.0), i))
    return dict(warp=warp, height=B.mul(edge, crimp), edge=edge, crimp=crimp, tid=tid, g=g)


def _carbon(B, p, C, o):
    """Carbon-fibre laminate, 2x2 twill or plain. What makes it carbon: every tow is a flat ribbon of filaments, a
    dark mirror that is smooth along the filaments and rough across them, and the two families of tows lie at
    right angles: one family catches a light as a silver band while the other is black, and they change places as
    the light or the eye moves. Under a clear coat (finish 'gloss') that play lies below a second, sharp
    reflection of the room; 'dry' is the matt kind without it."""
    tow, dry = o['tow_mm'] / 1000.0, o['finish'] == 'dry'
    uv = B.rot2(C['UVs'], o['direction_deg'])
    W = _weave(B, uv, tow, o['weave'] == 'twill', .12, flat=True)
    Tx, Ty = _axes(B, C, o['direction_deg'])
    gx, gy, _ = B.sep(W['g'])
    fib = B.noise(B.comb(B.mul(gx, B.mixf(W['warp'], .7, 14.0)), B.mul(gy, B.mixf(W['warp'], 14.0, .7)), B.mul(W['tid'], 50.0)),
                  1.0, 2.0, .6)                                  # the filaments: lines along the tow
    v = B.mul(B.lin(W['tid'], .3, .85), B.lin(fib, .5, .75), B.lin(W['edge'], .6, .4), B.lin(W['crimp'], .25, .75))
    c = B.mix(1.0, o['color'], _grey(B, B.mul(v, .5 if dry else 1.0)), 'MULTIPLY')
    values = {'Base Color': c, 'Metallic': .75 if dry else .9, 'Roughness': B.lin(B.sub(fib, .5), .16, .56 if dry else .34),
              'Anisotropic': .7 if dry else .85, 'Tangent': B.mixv(W['warp'], Ty, Tx),      # the Tangent is the rough way: across
              'Normal': B.bump(W['height'], tow * .03)}
    if not dry:
        smudge = B.noise(C['Ps'], 22.0, 3.0)
        wave = B.add(B.mul(W['height'], .1), B.noise(C['Ps'], 1.0 / .012, 1.0))      # the weave prints through the coat
        values.update({'Coat Weight': 1.0, 'Coat Roughness': B.lin(smudge, .04, .015), 'Coat IOR': 1.55,
                       'Coat Tint': (1.0, .985, .95, 1.0), 'Coat Normal': B.bump(wave, 1.5e-5)})
    _set(B, p, values)
    return dict(cls='plastic' if dry else 'laminate', under='plastic', vary=(0.0, .02, .01))


def _glassfibre(B, p, C, o):
    """Glass-fibre laminate seen from its raw side: chopped strand, each strand a flat bundle of filaments a
    millimetre or two wide and a few centimetres long, stiff and straight, lying any way and layer over layer,
    paler than the resin they lie in, which light enters. layers (1..4, default 2): how many layers of strands.
    Each one is dear: with 2 the material takes age() and six kinds of use at once (12 effects), with 3 age()
    and three (9), past that Cycles cannot compile it and it renders BLACK (the render log says `out of SVM
    stack space, shader "..." too big`; too_big() finds such a material before the file is saved)."""
    s, n = 0.0, max(1, min(4, int(o['layers'])))
    spread = {1: .2, 2: .13, 3: .09, 4: .06}[n]                  # fewer layers: each has to lie more ways
    for k, (cell, asp, width) in enumerate(((.010, 4.0, 1.5e-3), (.008, 4.5, 1.1e-3), (.014, 3.0, 2.0e-3), (.009, 4.5, 1.0e-3))[:n]):
        ang = k * math.pi / n + .3
        mk = B.group(_marks_group(), Vector=C['UVs'], Cell=cell, Aspect=asp, Length=.9, Width=width, Density=1.0, Angle=ang,
                     Spread=spread, Curve=.08, Taper=.1, Seed=k + 1.0)
        d = mk.outputs['Dir']                                    # the filaments run along each strand, whichever way it lies
        u, v = B.vm('DOT_PRODUCT', C['UVs'], d), B.vm('DOT_PRODUCT', C['UVs'], B.vm('CROSS_PRODUCT', (0.0, 0.0, 1.0), d))
        fil = B.noise(B.comb(B.mul(u, 30.0), B.add(B.mul(v, 1.0 / 1.5e-4), k * 7.0), 0.0), 1.0, 1.0, dims='2D')   # its filaments
        s = B.m('MAXIMUM', s, B.mul(mk.outputs['Mask'], B.lin(mk.outputs['Id'], .5, .5), B.lin(fil, .8, .4)))
    slow = B.noise(C['Ps'], 14.0, 3.0)
    resin = B.mix(1.0, o['color'], _grey(B, B.lin(slow, .5, .7)), 'MULTIPLY')
    _set(B, p, {'Base Color': B.mix(B.mul(s, .6), resin, (.70, .71, .60)), 'Roughness': B.add(B.lin(s, .15, .3), B.mul(slow, .12)),
                'Subsurface Weight': .3, 'Subsurface Radius': (.7, .8, .45), 'Subsurface Scale': .002,
                'Normal': B.bump(B.add(B.mul(s, .7), B.mul(slow, .4)), 7e-5)})
    return dict(cls='plastic', under=(.6, .62, .5))


def _streaks(B, uv, across, along=14.0, seed=0.0):
    """The fine lines of brushing, grinding or rolling: a noise drawn out along the pattern's x axis."""
    u, v, _ = B.sep(uv)
    a = B.noise(B.comb(B.mul(u, along), B.mul(v, across), seed), 1.0, 3.0, .6, dims='2D')
    b = B.noise(B.comb(B.mul(u, along * .35), B.mul(v, across * .27), seed + 3.3), 1.0, 2.0, dims='2D')
    return B.add(B.mul(a, .65), B.mul(b, .35))


def _milled(B, uv, cutter_mm, feed_mm):
    """What an end mill leaves on a face: arcs of the cutter's radius, one every `feed`, in passes side by side.
    Returns the height 0..1, the direction along the marks as (x, y) in the pattern's axes, and a number per pass."""
    R, f = cutter_mm / 2000.0, feed_mm / 1000.0
    W = R * 1.5
    u, v, _ = B.sep(uv)
    strip = B.one('FLOOR', B.m('DIVIDE', v, W))
    ys = B.sub(B.m('FLOORED_MODULO', v, W), W / 2)
    sq = B.one('SQRT', B.m('MAXIMUM', B.sub(R * R, B.mul(ys, ys)), 1e-9))
    per = B.white(strip)
    ph = B.add(B.m('DIVIDE', B.sub(u, sq), f), B.mul(per, 7.0))
    step = B.ramp(B.one('ABSOLUTE', ys), W / 2 - 2.5e-4, W / 2)             # the small step where two passes meet
    height = B.add(B.lin(B.one('SINE', B.mul(ph, 2 * math.pi)), .3, .3), B.mul(step, .4))
    return height, B.m('DIVIDE', B.mul(ys, -1.0), sq), per


def _anodised(B, p, C, o):
    """Anodised aluminium: metal seen through a hard clear skin that holds the dye. The colour is in the metal's
    own reflection; on top lies a second, weak, colourless reflection from the skin (the coat), which is what
    tells an anodised part from a painted or a plain coloured-metal one. The finish under the skin gives the
    highlight its shape: 'brushed' draws it out across the brushing, 'machined' breaks it into the arcs of the
    cutter, 'blasted' spreads it wide and sparkling, 'plain' is the etched satin."""
    finish = o['finish']
    uv = B.rot2(C['UVs'], o['direction_deg'])
    Tx, Ty = _axes(B, C, o['direction_deg'])
    dye = B.noise(C['Ps'], 9.0, 2.0)                             # the dye never takes quite evenly
    # the dye is in the skin: light crosses it twice at any angle, so the reflection keeps its colour out to the
    # rim of a curve (Specular Tint) and only the skin's own weak gloss is white
    values = {'Metallic': 1.0, 'Coat Weight': o['skin'], 'Coat IOR': 1.65, 'Specular Tint': tuple(o['color'])[:3] + (1.0,)}
    tone = B.lin(dye, .12, .94)
    if finish == 'brushed':
        st = _streaks(B, uv, 3500.0)
        rough = B.lin(B.sub(st, .5), .22, .28)
        values.update({'Anisotropic': .8, 'Tangent': Ty, 'Normal': B.bump(st, 4e-6)})       # the Tangent is the rough way: across
    elif finish == 'machined':
        h, tx, per = _milled(B, uv, o['cutter_mm'], o['feed_mm'])
        rough = B.add(.16, B.mul(dye, .05), B.mul(per, .04))
        tone = B.mul(tone, B.lin(per, .05, .97))
        values.update({'Anisotropic': .65, 'Tangent': B.vm('NORMALIZE', B.vm('SUBTRACT', Tx, B.vm('SCALE', Ty, scale=tx))),
                       'Normal': B.bump(h, o['feed_mm'] * 1.4e-5)})
    elif finish == 'blasted':
        grain = B.noise(C['Ps'], 1.0 / .00012, 1.0, .5)
        rough = B.lin(B.sub(grain, .5), .2, .47)
        values['Normal'] = B.bump(grain, 9e-6)
    elif finish == 'plain':
        rough = B.lin(B.sub(dye, .5), .1, .34)
    else:
        raise ValueError("finish must be 'brushed', 'machined', 'blasted' or 'plain'")
    values.update({'Base Color': B.mix(1.0, o['color'], _grey(B, tone), 'MULTIPLY'), 'Roughness': rough,
                   'Coat Roughness': B.mul(rough, .85)})
    _set(B, p, values)
    return dict(cls='anodised', under='aluminium', vary=(.004, .02, .01))


def _ramp_colors(B, t, stops):
    """A colour for t from 0 to 1 along stops [(place, (r, g, b))]."""
    r = B.new('ShaderNodeValToRGB')
    e = r.color_ramp.elements
    for k, (pos, col) in enumerate(stops):
        el = e[k] if k < 2 else e.new(pos)
        el.position, el.color = pos, (*col, 1.0)
    B.put(r.inputs['Fac'], t)
    return r.outputs['Color']


_HEAT = ((0.0, (.30, .30, .31)), (.16, (.36, .43, .52)), (.33, (.13, .21, .50)), (.5, (.36, .15, .38)),
         (.66, (.52, .30, .13)), (.84, (.66, .54, .26)), (1.0, (.5, .5, .5)))


def _heat_ramp(B, t):
    """The colours steel takes beside a weld, from the weld (0) outwards (1): grey oxide, pale blue, blue, purple,
    bronze, straw. The last stop is a place holder: the caller fades to the metal before it."""
    return _ramp_colors(B, t, _HEAT)


def _steel(B, p, C, o):
    """Steel as it comes: 'bare' (cold-rolled sheet: grey, the faint lines of rolling, the stains of oil and hands,
    a freckle of rust), 'brushed' (stainless), 'zinc' (plated, bluish, in drifts), 'yellow' (zinc with the gold,
    green and pink of a yellow passivate), 'black' (black oxide), 'heat' (bare, tinted straw to blue all over as
    near a weld or on an exhaust; for a band beside a real weld use heat())."""
    finish = o['finish']
    uv = B.rot2(C['UVs'], o['direction_deg'])
    blot, slow = B.noise(C['Ps'], 14.0, 3.0), B.noise(C['Ps'], 30.0, 2.0)
    values, cls = {'Metallic': 1.0}, 'metal'
    if finish in ('bare', 'heat'):
        st = _streaks(B, uv, 600.0, 3.0)
        stain = B.ramp(B.noise(C['Ps'], 9.0, 4.0, .6, distortion=.8), .42, .7)
        c = B.mix(1.0, o['color'] or (.40, .41, .43), _grey(B, B.lin(blot, .25, .85)), 'MULTIPLY')
        c = B.mix(B.mul(stain, .45), c, (.19, .165, .14))
        rough = B.add(.33, B.mul(B.sub(blot, .5), .16), B.mul(B.sub(st, .5), .14), B.mul(stain, .12))
        if finish == 'heat':
            saw = B.one('FRACT', B.mul(B.sep(uv)[0], .5 / o['heat_m']))            # hot, cooler, cold, cooler, hot: every 2 x heat_m
            t = B.add(B.one('ABSOLUTE', B.lin(saw, 2.0, -1.0)), B.mul(B.sub(B.noise(C['Ps'], 9.0, 3.0, distortion=1.0), .5), .4))
            c = B.mix(B.ramp(t, 1.0, .8, 0.0, .9), c, _heat_ramp(B, B.m('MAXIMUM', t, 0.0, clamp=True)))
        speck = B.noise(C['Ps'], 1.0 / .003, 2.0)
        fr = B.mul(B.ramp(speck, .68, .76), B.ramp(blot, .5, .7), o['rust'])
        halo = B.mul(B.ramp(speck, .56, .7), B.ramp(blot, .5, .7), o['rust'], .35)
        c = B.mix(fr, B.mix(halo, c, (.34, .17, .07)), (.25, .09, .03))
        values.update({'Base Color': c, 'Metallic': B.inv(fr), 'Roughness': B.mixf(B.m('MAXIMUM', fr, halo), rough, .85),
                       'Normal': B.bump(st, 3e-6)})
    elif finish == 'brushed':
        st = _streaks(B, uv, 3000.0)
        values.update({'Base Color': B.mix(1.0, o['color'] or (.58, .58, .57), _grey(B, B.lin(blot, .1, .95)), 'MULTIPLY'),
                       'Roughness': B.lin(B.sub(st, .5), .2, .26), 'Anisotropic': .75, 'Tangent': _axes(B, C, o['direction_deg'])[1],
                       'Normal': B.bump(st, 4e-6)})
    elif finish in ('zinc', 'yellow'):
        cls = 'plated'
        drift = B.noise(C['Ps'], 22.0, 3.0, .6, distortion=1.0)
        fine = B.noise(C['Ps'], 1.0 / .0007, 1.0)
        if finish == 'zinc':
            c = B.mix(1.0, o['color'] or (.62, .65, .69), _grey(B, B.lin(slow, .2, .9)), 'MULTIPLY')
            c = B.mix(B.mul(B.ramp(drift, .4, .7), .35), c, (.46, .55, .72))
        else:
            c = _ramp_colors(B, B.ramp(drift, .25, .75, kind='LINEAR'), ((0.0, (.62, .45, .14)), (.3, (.66, .55, .20)), (.5, (.50, .58, .26)),
                                                                        (.68, (.70, .44, .36)), (.85, (.55, .42, .58)), (1.0, (.62, .50, .18))))
            c = B.mix(1.0, c, _grey(B, B.lin(slow, .2, .9)), 'MULTIPLY')
        values.update({'Base Color': c, 'Roughness': B.add(.27, B.mul(B.sub(slow, .5), .16), B.mul(B.sub(drift, .5), .12),
                                                           B.mul(B.sub(fine, .5), .08)), 'Normal': B.bump(fine, 5e-6)})
    elif finish == 'black':
        cls = 'plated'
        values.update({'Base Color': B.mix(1.0, o['color'] or (.04, .04, .045), _grey(B, B.lin(blot, .4, .8)), 'MULTIPLY'),
                       'Metallic': .6, 'Roughness': B.lin(B.sub(slow, .5), .2, .52)})
    else:
        raise ValueError("finish must be 'bare', 'brushed', 'zinc', 'yellow', 'black' or 'heat'")
    _set(B, p, values)
    return dict(cls=cls, under='steel', vary=(.003, .03, .02))


def _paint(B, p, C, o):
    """Powder coat and enamel paint. Neither is flat: the film has flowed and set, and its surface is the slow
    ripple painters call orange peel. Nobody sees the ripple itself; it is seen in every reflection, whose edges
    wave. texture 'fine' is the sandy matt powder of frames and brackets; enamel adds a wet top layer and the
    odd nib of dust that settled while it dried."""
    gloss, enamel = o['gloss'], o['enamel']
    slow = B.noise(C['Ps'], 7.0, 2.0)
    c = B.mix(1.0, o['color'], _grey(B, B.lin(slow, .08, .96)), 'MULTIPLY')
    values = {'Base Color': c}
    if o['texture'] == 'fine':
        grain = B.noise(C['Ps'], 1.0 / .00035, 2.0, .65)
        values.update({'Roughness': B.lin(B.sub(grain, .5), .2, .62), 'Normal': B.bump(grain, 4.5e-5)})
    else:
        peel = B.noise(C['Ps'], .5 / (o['peel_mm'] * .001), 0.0)             # one smooth wave, no detail: paint flows
        h = peel
        if enamel:
            nib = B.voronoi(C['Ps'], 1.0 / .012, 'F1')
            h = B.add(peel, B.mul(B.ramp(nib.outputs['Distance'], .035, .01), B.m('LESS_THAN', B.sep(nib.outputs['Color'])[0], .15), .6))
        normal = B.bump(h, o['peel_mm'] * (6e-6 if enamel else 1.6e-5))
        values.update({'Roughness': B.lin(B.sub(slow, .5), .08, .5 - .38 * gloss), 'Normal': normal})
        if enamel:
            values.update({'Coat Weight': .6, 'Coat Roughness': .04, 'Coat Normal': normal})
    _set(B, p, values)
    return dict(cls='paint', under=o['on'])


def _abs(B, p, C, o):
    """Textured ABS: the fine pebble grain a mould leaves (so that scratches and flow marks do not show), half
    matt, with a pale sheen where the light grazes it."""
    g = o['grain_mm'] / 1000.0
    slow = B.noise(C['Ps'], 9.0, 2.0)
    h = B.add(B.ramp(B.voronoi(C['Ps'], 1.0 / g, 'F1').outputs['Distance'], .75, .1), B.mul(B.noise(C['Ps'], 3.0 / g, 1.0), .35))
    _set(B, p, {'Base Color': B.mix(1.0, o['color'], _grey(B, B.lin(slow, .16, .92)), 'MULTIPLY'),
                'Roughness': B.add(.4, B.mul(B.sub(slow, .5), .1), B.mul(B.inv(h), .07)), 'Normal': B.bump(h, g * .09)})
    return dict(cls='plastic', under='plastic')


def _polycarbonate(B, p, C, o):
    """Shiny moulded plastic: a clean deep gloss over a surface that is very slightly wavy (reflections bend), with
    the faint swirl of hairlines every glossy plastic has from its first wipe, seen only inside a highlight."""
    smudge = B.noise(C['Ps'], 30.0, 3.0)
    hair = B.group(_marks_group(), Vector=C['UVs'], Cell=.02, Length=.9, Width=4e-5, Density=.7 * o['swirl'], Spread=1.0, Curve=.6, Seed=2.0)
    _set(B, p, {'Base Color': B.mix(1.0, o['color'], _grey(B, B.lin(smudge, .06, .97)), 'MULTIPLY'),
                'Roughness': B.add(.045, B.mul(smudge, .05), B.mul(hair.outputs['Mask'], .3)),
                'Normal': B.bump(B.noise(C['Ps'], 1.0 / .035, 1.0), 1.2e-4)})
    return dict(cls='gloss', under='plastic')


def _softtouch(B, p, C, o):
    """Soft-touch coating: a rubbery paint that is almost perfectly matt and feels like velvet. New, it has less
    highlight than any other plastic; where it is touched it goes sticky and shiny (touch() and age() do that)."""
    slow = B.noise(C['Ps'], 11.0, 2.0)
    grain = B.noise(C['Ps'], 1.0 / .0002, 1.0)
    _set(B, p, {'Base Color': B.mix(1.0, o['color'], _grey(B, B.lin(slow, .2, .9)), 'MULTIPLY'),
                'Roughness': B.lin(B.sub(slow, .5), .06, .9), 'Specular IOR Level': .25, 'Sheen Weight': .3,
                'Sheen Roughness': .6, 'Normal': B.bump(grain, 6e-6)})
    return dict(cls='softtouch', under='plastic')


def _rubber(B, p, C, o):
    """Rubber: 'new' is matt black with the fine tooth of its mould; 'old' has gone grey and carries bloom, the
    pale waxy film that comes out of it, thinner where it was last rubbed; 'cracked' adds the cracks of weather
    and flexing: short, jagged, all lying one way (across the stretch, which is direction_deg), fine ones
    between the wide ones."""
    state = o['state']
    if state not in ('new', 'old', 'cracked'):
        raise ValueError("state must be 'new', 'old' or 'cracked'")
    slow, grain = B.noise(C['Ps'], 16.0, 2.0), B.noise(C['Ps'], 1.0 / .0005, 2.0)
    c = B.mix(1.0, o['color'], _grey(B, B.lin(slow, .3, .85)), 'MULTIPLY')
    rough = B.add(.66, B.mul(B.sub(slow, .5), .1), B.mul(B.sub(grain, .5), .1))
    h, dist, tilt = grain, 1.2e-5, None
    if state != 'new':
        u, v, _ = B.sep(B.rot2(C['UVs'], o['direction_deg']))
        wipe = B.noise(B.comb(B.mul(u, 5.0), B.mul(v, 30.0), 0.0), 1.0, 1.0, .5, dims='2D')
        mottle = B.noise(C['Ps'], 70.0, 3.0, .6)
        film = B.m('MULTIPLY', B.lin(slow, .15, .62), B.add(B.lin(wipe, .25, .5), B.mul(mottle, .35)), clamp=True)
        c = B.mix(B.mul(film, .42), B.mix(.5, c, (.085, .082, .078)), (.33, .32, .29))
        rough = B.mixf(film, B.add(rough, .08), .92)
    if state == 'cracked':
        line, ang = 0.0, math.radians(o['direction_deg'] + 90.0)
        jag = B.vm('SCALE', B.vm('SUBTRACT', B.noise(C['UVs'], 1.0 / .0012, 2.0, color=True), (.5, .5, .5)), scale=.0007)
        uvj = B.vm('ADD', C['UVs'], jag)                                         # no crack runs straight
        # cracks open where the rubber was bent most: dense bands and nearly whole places between them
        bent = B.ramp(B.noise(C['Ps'], 22.0, 1.0), .34, .62, .12, 1.0)
        for cell, asp, width, dens, seed in ((.0035, 4.0, 3.0e-4, .75, 1.0), (.002, 3.5, 1.7e-4, .8, 2.0), (.0011, 3.0, 9e-5, .7, 3.0)):
            mk = B.group(_marks_group(), Vector=uvj, Cell=cell, Aspect=asp, Length=.85, Width=width, Density=B.mul(bent, dens), Angle=ang,
                         Spread=.03, Curve=.25, Seed=seed)
            line = B.m('MAXIMUM', line, B.mul(mk.outputs['Mask'], B.lin(mk.outputs['Id'], .55, .45)))
            tilt = mk.outputs['Tilt'] if tilt is None else B.vm('ADD', tilt, mk.outputs['Tilt'])
        c = B.mix(line, c, (.006, .006, .006))
        rough = B.mixf(line, rough, 1.0)
    # the cracks are cuts with walls: one lip of each takes the light, the other is in its own shade
    _set(B, p, {'Base Color': c, 'Roughness': rough, 'Specular IOR Level': .4, 'Normal': _tilted(B, C, B.bump(h, dist), tilt, 2.5)})
    return dict(cls='rubber', under=(.05, .05, .05))


def _foam(B, p, C, o):
    """Closed-cell foam: face 'skin' is the moulded outside (dull, finely wrinkled), 'cut' the sawn face, where
    every cell is an open pit and the light is lost in them."""
    slow = B.noise(C['Ps'], 12.0, 2.0)
    if o['face'] == 'cut':
        pit = B.ramp(B.voronoi(C['Ps'], 1000.0 / o['cell_mm'], 'F1').outputs['Distance'], .1, .55)
        v, values = B.mul(B.lin(pit, .55, .55), B.lin(slow, .2, .9)), {'Roughness': .95, 'Sheen Weight': .3, 'Normal': B.bump(pit, o['cell_mm'] * 3e-4)}
    else:
        wr = B.noise(C['Ps'], 1.0 / .0025, 2.0, distortion=1.5)
        v, values = B.lin(slow, .2, .9), {'Roughness': B.lin(B.sub(wr, .5), .12, .85), 'Sheen Weight': .15, 'Normal': B.bump(wr, 2.5e-5)}
    # duller than rubber and far duller than a moulded plastic: at a low angle a window's bars are gone in it
    values.update({'Base Color': B.mix(1.0, o['color'], _grey(B, v), 'MULTIPLY'), 'Specular IOR Level': .14})
    _set(B, p, values)
    return dict(cls='foam', under=_pale(o['color'], 1.4, .02))


def _cloth(B, p, C, o):
    """Woven cloth, plain weave: fire-resistant aramid (matt, a little fuzzy) and nylon (a sheen that runs along
    each yarn, so the two families shine in turn as on carbon, only softly). The weave is real: at 30 cm a yarn
    is four or five pixels of a 4K frame."""
    yarn = o['yarn_mm'] / 1000.0
    W = _weave(B, B.rot2(C['UVs'], o['direction_deg']), yarn, False, .25)
    Tx, Ty = _axes(B, C, o['direction_deg'])
    gx, gy, _ = B.sep(W['g'])
    twist = B.noise(B.comb(B.mul(gx, B.mixf(W['warp'], 2.0, 9.0)), B.mul(gy, B.mixf(W['warp'], 9.0, 2.0)), 0.0), 1.0, 2.0, dims='2D')
    v = B.mul(B.lin(W['height'], .55, .5), B.lin(W['tid'], .2, .9), B.lin(twist, .2, .9))
    c = B.mix(1.0, o['color'], _grey(B, v), 'MULTIPLY')
    if o['fuzz'] > 0:                                            # single fibres that have come out of the yarn
        mk = B.group(_marks_group(), Vector=C['UVs'], Cell=yarn * 2.4, Length=.9, Width=2.4e-5, Density=o['fuzz'], Spread=1.0, Curve=2.0, Seed=4.0)
        c = B.mix(B.mul(mk.outputs['Mask'], .45), c, _pale(o['color'], 2.2, .06))
    _set(B, p, {'Base Color': c, 'Roughness': o['rough'], 'Specular IOR Level': o['spec'], 'Sheen Weight': o['sheen'],
                'Sheen Roughness': .5, 'Sheen Tint': _pale(o['color'], 2.0, .1) + (1.0,), 'Anisotropic': o['aniso'],
                'Tangent': B.mixv(W['warp'], Ty, Tx), 'Normal': B.bump(W['height'], yarn * .3)})
    return dict(cls='cloth', under=_pale(o['color'], 1.5, .03), vary=(.008, .04, .02))


def _leather(B, p, C, o):
    """Leather: pebbles under a millimetre, packed and never in rows; creases that follow the pebbles, come and go
    and nowhere run straight; a finish that is smoother on the tops than in the valleys. worn 0..1 is its used
    state: the tops polished and rubbed pale in patches, the creases opened and dry."""
    worn, g = o['worn'], o['grain_mm'] * .001
    slow = B.noise(C['Ps'], 10.0, 3.0)
    w1 = B.vm('SUBTRACT', B.noise(C['Ps'], 1.0 / (g * 6.0), 2.0, color=True), (.5, .5, .5))
    peb = B.voronoi(B.vm('ADD', C['Ps'], B.vm('SCALE', w1, scale=g * 2.5)), 1.0 / g, 'SMOOTH_F1')
    peb.inputs['Smoothness'].default_value = .35
    top = B.ramp(peb.outputs['Distance'], .75, .2)                              # 1 on the top of a pebble
    w2 = B.vm('SUBTRACT', B.noise(C['Ps'], 1.0 / (g * 22.0), 3.0, color=True), (.5, .5, .5))
    fold = B.voronoi(B.vm('ADD', C['Ps'], B.vm('SCALE', w2, scale=g * 14.0)), 1.0 / (g * 7.0), 'DISTANCE_TO_EDGE').outputs['Distance']
    crease = B.mul(B.ramp(fold, .08, 0.0), B.ramp(B.noise(C['Ps'], 1.0 / (g * 30.0), 2.0), .38, .6))
    patch = B.mul(B.ramp(slow, .3, .7), worn)                                   # worn in patches, not all over
    c = B.mix(1.0, o['color'], _grey(B, B.mul(B.lin(slow, .25, .88), B.lin(top, .3, .75))), 'MULTIPLY')
    c = B.mix(B.mul(top, patch, .6), c, _pale(o['color'], 2.6, .08))
    c = B.mix(B.mul(crease, B.lin(patch, .7, .3)), c, B.mix(patch, _pale(o['color'], .45, 0.0), _pale(o['color'], 3.0, .12)))
    rough = B.sub(B.add(.5, B.mul(B.sub(slow, .5), .1)), B.mul(top, B.lin(patch, .25, .12)))
    _set(B, p, {'Base Color': c, 'Roughness': B.mixf(B.mul(crease, patch), rough, .95), 'Sheen Weight': .1,
                'Normal': B.bump(B.sub(B.mul(top, .5), B.mul(crease, B.lin(patch, .8, .7))), g * .1)})
    return dict(cls='leather', under=_pale(o['color'], 2.6, .08), vary=(.01, .05, .03))


_KINDS = {
    'flock': (_pile, dict(color=(.032, .032, .035), nap=.3, lint=.12, fibre_mm=.7, patch_m=.06, strokes=False, sheen=.5, sheen_rough=.5, spec=.04)),
    'suede': (_pile, dict(color=(.035, .035, .04), nap=1.0, lint=.05, fibre_mm=.35, patch_m=.05, strokes=True, sheen=.45, sheen_rough=.4, spec=.08)),
    'carbon': (_carbon, dict(color=(.15, .15, .16), finish='gloss', weave='twill', tow_mm=2.0)),
    'glassfibre': (_glassfibre, dict(color=(.36, .38, .22), layers=2)),
    'anodised': (_anodised, dict(color=_COLORS['red'], finish='brushed', skin=.22, cutter_mm=24.0, feed_mm=.4)),
    'steel': (_steel, dict(color=None, finish='bare', rust=.5, heat_m=.16)),
    'powdercoat': (_paint, dict(color=(.75, .75, .72), gloss=.5, texture='peel', peel_mm=1.8, enamel=False, on='steel')),
    'enamel': (_paint, dict(color=(.05, .22, .10), gloss=.92, texture='peel', peel_mm=4.0, enamel=True, on='steel')),
    'abs': (_abs, dict(color=(.035, .035, .038), grain_mm=.45)),
    'polycarbonate': (_polycarbonate, dict(color=(.02, .02, .022), swirl=1.0)),
    'softtouch': (_softtouch, dict(color=(.018, .018, .02))),
    'rubber': (_rubber, dict(color=(.022, .022, .024), state='new')),
    'foam': (_foam, dict(color=(.03, .03, .033), face='skin', cell_mm=.4)),
    'aramid': (_cloth, dict(color=(.035, .04, .07), yarn_mm=.4, rough=.92, sheen=.7, aniso=0.0, spec=.15, fuzz=.5)),
    'nylon': (_cloth, dict(color=(.02, .02, .022), yarn_mm=.55, rough=.5, sheen=.25, aniso=.55, spec=.5, fuzz=.08)),
    'leather': (_leather, dict(color=(.11, .055, .028), grain_mm=.7, worn=0.0)),
}


# options that are a choice among words: any other word is refused (it used to give the default, silently)
_CHOICES = {'carbon': {'finish': ('gloss', 'dry'), 'weave': ('twill', 'plain')}, 'foam': {'face': ('skin', 'cut')},
            'enamel': {'texture': ('peel', 'fine')}, 'powdercoat': {'texture': ('peel', 'fine')},
            'rubber': {'state': ('new', 'old', 'cracked')}}


def kinds():
    """The names material() knows."""
    return sorted(_KINDS) + ['clearplastic', 'glass']


def material(kind, name=None, color=None, seed=0, mapping='box', uv_m=1.0, direction_deg=0.0, uv_map='', **options):
    """A material that is right in itself; returns it. Every kind has its own structure at real scale and its own
    way with light (read the builder's docstring: `help(wear._carbon)`), none is only a colour and a roughness.

    kind           one of kinds(). Options by kind (defaults in wear._KINDS):
                   flock, suede    nap (how strongly the pile leans, 0..1.5), lint (0..1), patch_m, fibre_mm
                   carbon          finish 'gloss' | 'dry', weave 'twill' | 'plain', tow_mm
                   glassfibre      layers 1..4 of strands (2; each layer costs room for effects, see _glassfibre)
                   anodised        finish 'brushed' | 'machined' | 'blasted' | 'plain', skin, cutter_mm, feed_mm
                   steel           finish 'bare' | 'brushed' | 'zinc' | 'yellow' | 'black' | 'heat', rust, heat_m
                   powdercoat      gloss 0..1, texture 'peel' | 'fine', peel_mm, on 'steel' | 'aluminium' | 'plastic'
                   enamel          gloss, peel_mm, on
                   abs             grain_mm            polycarbonate   swirl            softtouch
                   rubber          state 'new' | 'old' | 'cracked'      foam    face 'skin' | 'cut', cell_mm
                   aramid, nylon   yarn_mm, fuzz, sheen, aniso          leather grain_mm, worn 0..1
                   glass, clearplastic   a clean sheet: the same as clear(None, kind, age=0); see clear()
    color          (r, g, b) linear, or a name: natural black red blue gold orange green purple grey white yellow titanium
    seed           another number, another piece of the same stuff
    mapping        'box' (default): needs no UV map; the pattern is projected along the object's own axes, in metres
                   whatever the object's scale, and stays on a thing that moves. Right for flat and gently curved
                   parts. 'uv': from the UV map `uv_map`; uv_m is the size in metres its 0..1 square covers. Use
                   it where a weave or a brushing must follow a strongly curved part.
    direction_deg  turns whatever has a direction (brushing, machining, the weave, the nap, cracks) from the u axis

    The material carries what age() needs: its class and what lies under it (kind_of(mat))."""
    if kind in ('glass', 'clearplastic'):
        if options:
            raise ValueError('material(%r) makes a clean sheet and takes no options: use clear() for an aged pane' % kind)
        return clear(None, 'plastic' if kind == 'clearplastic' else 'glass', age=0.0, seed=seed, name=name)
    if kind not in _KINDS:
        raise ValueError('no material kind %r; there are: %s' % (kind, ', '.join(kinds())))
    fn, defaults = _KINDS[kind]
    unknown = set(options) - set(defaults)
    for key, valid in _CHOICES.get(kind, {}).items():
        if key in options and options[key] not in valid:
            raise ValueError('%s %s must be one of: %s' % (kind, key, ', '.join(valid)))
    if unknown:
        raise ValueError('%s has no option %s; it has: %s' % (kind, ', '.join(sorted(unknown)), ', '.join(sorted(defaults))))
    o = dict(defaults)
    o.update(options)
    o.update(seed=seed, direction_deg=direction_deg)
    if color is not None:
        o['color'] = _rgb(color)
    mat = bpy.data.materials.new(name or '%s_%s' % (PREFIX, kind))
    mat.use_nodes = True
    p, B = craft.principled(mat), _B(mat.node_tree)
    info = fn(B, p, _surface(B, mapping, uv_m, seed, uv_map), o)
    mat['wear_kind'], mat['wear_class'] = kind, info['cls']
    if info.get('under') is not None:
        mat['wear_under'] = info['under']
    hue, value, rough = info.get('vary', (.006, .04, .03))
    craft.vary(mat, hue=hue, value=value, rough=rough, scale=12.0,
               seed=random.Random(float(seed)).random() if abs(seed) > 8 else seed)        # see _phase()
    B.put(p.inputs['Base Color'], B.mix(0.0, p.inputs['Base Color'].links[0].from_socket, (0, 0, 0)))   # held between 0 and 1
    mean = o.get('color') or ((.5, .5, .5) if info['cls'] in ('metal', 'plated') else (.3, .3, .3))
    mat.diffuse_color = (*mean, 1.0)                           # the viewport's colour, and the thrifty twin's
    return mat


def thrift(target, on=True):
    """Buy render time with what mirrors show. Every ray that is not the camera's own (bounced light, what a
    mirror or a gloss shows, what is seen through a refracting pane) gets a plain surface of the material's
    mean colour instead of the real one, and Cycles skips the whole tree behind the real one for those rays.
    Measured in a closed room of aged matt things: 14.3 s instead of 23.0 s (a plain room: 6.0 s). The price:
    a mirror, a polished panel or a solid pane shows these things without their weave and their age. Use it
    in shots where nothing aged is seen in a reflection that is sharp enough to tell; a pane of ONE sheet
    (`clear(thin=True)`) is no bounce and still shows everything. For objects, a collection or materials;
    on=False takes it out again. Gating on diffuse rays only was tried and saved nothing: dark matt things
    send most of their light on from the gloss lobe."""
    names = [PREFIX + '_thrift', PREFIX + '_thrift_twin', PREFIX + '_thrift_path']
    out = []
    for mat in _materials(target):
        nt, p = mat.node_tree, craft.principled(mat)

        def take_out():                                         # the real surface feeds again what the mix fed
            mix = nt.nodes.get(names[0])
            if mix is None:
                return
            for link in list(mix.outputs[0].links):
                to = link.to_socket
                nt.links.remove(link)
                nt.links.new(p.outputs[0], to)
            for name in names:
                if nt.nodes.get(name) is not None:
                    nt.nodes.remove(nt.nodes[name])
        take_out()
        if not on or not p.outputs[0].is_linked:
            continue
        cls = _cls(mat)
        B = _B(nt)
        twin = B.new('ShaderNodeBsdfPrincipled', name=names[1], label='wear: for bounced light')
        c = p.inputs['Base Color']
        twin.inputs['Base Color'].default_value = tuple(mat.diffuse_color) if (c.is_linked or mat.get('wear_kind')) else tuple(c.default_value)
        for name, guess in (('Metallic', 1.0 if cls in ('metal', 'plated', 'anodised') else 0.0), ('Roughness', .5)):
            twin.inputs[name].default_value = guess if p.inputs[name].is_linked else p.inputs[name].default_value
        path = B.new('ShaderNodeLightPath', name=names[2])
        mix = B.new('ShaderNodeMixShader', name=names[0], label='wear: thrift')
        mix.inputs[0].default_value = 0.0
        for link in list(p.outputs[0].links):
            to = link.to_socket
            nt.links.remove(link)
            nt.links.new(mix.outputs[0], to)
        B.put(mix.inputs[0], path.outputs['Is Camera Ray'])
        B.put(mix.inputs[1], twin.outputs[0])
        B.put(mix.inputs[2], p.outputs[0])
        if CHECK and too_big([mat], say=False):                 # the twin is a few values more: one step too many
            take_out()
            _warn('wear: thrift left material %r as it was: with the plain twin it would be too big for Cycles and '
                  'render black' % mat.name, flush=True)
            continue
        out.append(mat)
    return out


# ------------------------------------------------------------------ where things happen: spots, lines, frames
def _frame(ref):
    """How world points and directions are written in the space a mask is fixed to: the object `ref` (so the mask
    moves with it), in metres whatever its scale; or the world when ref is None."""
    from mathutils import Vector
    if ref is None:
        return (lambda p: Vector(p)), (lambda d: Vector(d).normalized())
    inv, sc, rot = ref.matrix_world.inverted(), ref.matrix_world.to_scale(), ref.matrix_world.to_quaternion().inverted()
    return (lambda p: Vector([c * s for c, s in zip(inv @ Vector(p), sc)])), (lambda d: (rot @ Vector(d)).normalized())


def _ref_P(B, ref):
    """The shaded point in that space."""
    if ref is None:
        return B.geo().outputs['Position']
    tc = B.new('ShaderNodeTexCoord')
    tc.object = ref
    return B.vm('MULTIPLY', tc.outputs['Object'], tuple(ref.matrix_world.to_scale()))


_MOVES = ('location', 'rotation_euler', 'rotation_quaternion', 'rotation_axis_angle', 'scale', 'delta_location',
          'delta_rotation_euler', 'delta_rotation_quaternion', 'delta_scale')
_CALL = {'objects': [], 'target': None}                         # the objects of the call that is being carried out (see _ref_of, _apply)


def _mover(o):
    """What moves an object: the names of itself and of its ancestors that have keys or drivers on their place,
    a constraint or a rigid body, and the bones it hangs on. Two things with the same answer move as one."""
    out = []
    while o is not None:
        ad, moved = o.animation_data, len(o.constraints) > 0 or o.rigid_body is not None
        if ad is not None and not moved:
            try:
                paths = [f.data_path for f in ad.action.fcurves] if ad.action is not None else []
            except Exception:                   # an action this build cannot list: take it that it moves the thing
                paths = ['location']
            moved = any(q in _MOVES for q in paths + [d.data_path for d in ad.drivers])
        if moved:
            out.append(o.name)
        if o.parent is not None and o.parent_type == 'BONE':
            out.append('%s/%s' % (o.parent.name, o.parent_bone))
        o = o.parent
    return tuple(out)


_BENDS = ('ARMATURE', 'CLOTH', 'SOFT_BODY', 'MESH_DEFORM', 'SURFACE_DEFORM', 'MESH_CACHE', 'MESH_SEQUENCE_CACHE', 'WAVE',
          'LATTICE', 'HOOK', 'CURVE')
_TOLD = set()                                   # the things that were said to be left alone (once each)


def _bends(o):
    """What bends the mesh of an object while the shot runs: the kind of its modifier, 'shape keys' when
    they are keyed or driven, or that parts.settle() has yet to make it move (a line asked with swing(later=True)
    or cable(follow=)); '' for a thing that keeps its shape. The patterns of age lie in the space of the
    mesh as it is at each moment and its dust follows the world's up: on a surface that bends they would swim
    (a third to two thirds of the pixels of a sliding strip changed in a review). Until age can be read from a
    rest position, such a thing is left alone."""
    for md in getattr(o, 'modifiers', ()):
        if md.type in _BENDS:
            return md.type.lower().replace('_', ' ')
    keys = getattr(getattr(o, 'data', None), 'shape_keys', None)
    if keys is not None and keys.animation_data is not None:
        return 'shape keys'
    if o.get('fit_swing_ask'):                      # a line of parts that waits for the shot's settle(): its shapes come later
        return 'a line that parts.settle() will move'
    return ''


def _loose(target):
    """The materials that were given as such."""
    if isinstance(target, bpy.types.Material):
        return [target]
    if isinstance(target, (list, tuple, set, bpy.types.bpy_prop_collection)):
        return [m for x in target for m in _loose(x)]
    return []


def _ref_of(objects, space, placed=True):
    """The object the masks of a call are fixed to: the first one. Also brings the scene up to date (a thing that
    was made or moved a line earlier has its old place in matrix_world until then). placed: the call puts
    something at a place (a touch, a zone); such a call is refused when its objects do not move as one, because
    a mask fixed to the first would slide over the others."""
    bpy.context.view_layer.update()
    given = _objects(objects)
    objs = [o for o in given if not _bends(o)]
    for o in given:
        if _bends(o) and o.name not in _TOLD:
            _TOLD.add(o.name)
            _warn('wear: left %r alone: it bends (%s), and age lies in the space of the mesh as it is at each moment: on '
                  'a surface that bends it would swim. Age what keeps its shape.' % (o.name, _bends(o)), flush=True)
    _CALL['objects'] = objs
    _CALL['target'] = objects if len(objs) == len(given) else objs + _loose(objects)
    if space != 'object' or not objs:
        return None
    if placed:
        first = _mover(objs[0])
        for o in objs[1:]:
            if _mover(o) != first:
                raise ValueError(
                    "wear: '%s' and '%s' do not move together (moved by: %s; %s), and the places of one call are fixed to "
                    "its first object: on the other they would slide. Make one call for each thing that moves with its own "
                    "objects, or give space='world' if the places belong to the room and nothing in the call moves."
                    % (objs[0].name, o.name, ', '.join(first) or 'nothing', ', '.join(_mover(o)) or 'nothing'))
    return objs[0]


def _spots(where, radius):
    """`where` as a list of (a, b or None, radius) in world metres. An entry is an object (its place; its size as
    the radius), a point (x, y, z), (point, radius), a line (point, point) or (point, point, radius)."""
    out = []
    for w in where:
        if isinstance(w, bpy.types.Object):
            r = max(w.dimensions) / 2 if w.type != 'EMPTY' else w.empty_display_size * max(w.matrix_world.to_scale())
            out.append((tuple(w.matrix_world.translation), None, r or radius))
            continue
        w = tuple(w)
        if len(w) == 3 and all(_num(v) for v in w):
            out.append((w, None, radius))
        elif len(w) == 2 and _num(w[1]):
            out.append((tuple(w[0]), None, float(w[1])))
        elif len(w) == 2:
            out.append((tuple(w[0]), tuple(w[1]), radius))
        elif len(w) == 3:
            out.append((tuple(w[0]), tuple(w[1]), float(w[2])))
        else:
            raise ValueError('cannot read %r as a place' % (w,))
    if len(out) > 32:
        raise ValueError('%d places in one call; at most 32 (each is a few nodes in every material)' % len(out))
    return out


def _capsule(B, P, a, b, point):
    """Distance of the shaded point from a point or from a line between two points."""
    A = point(a)
    q = B.vm('SUBTRACT', P, tuple(A))
    if b is not None:
        BA = point(b) - A
        h = B.m('MULTIPLY', B.vm('DOT_PRODUCT', q, tuple(BA)), 1.0 / max(BA.length_squared, 1e-12), clamp=True)
        q = B.vm('SUBTRACT', q, B.vm('SCALE', tuple(BA), scale=h))
    return B.vm('LENGTH', q)


def _spot_mask(B, P, spots, point, soft=.6):
    """1 in the middle of every spot, 0 at its radius; soft: the share of the radius over which it falls (1: a
    dome without a flat top)."""
    m = None
    for a, b, r in spots:
        f = B.ramp(_capsule(B, P, a, b, point), r, r * (1.0 - soft))
        m = f if m is None else B.m('MAXIMUM', m, f)
    return m if m is not None else 0.0


def _spot_dist(B, P, spots, point):
    d = None
    for a, b, _ in spots:
        f = _capsule(B, P, a, b, point)
        d = f if d is None else B.m('MINIMUM', d, f)
    return d


def _zone_factor(B, zones, ref):
    """zones: [(where, factor)] or [(where, factor, radius)]: inside the places `where` (a list as for touch) an
    effect is multiplied by factor (0 spares the place, 2 doubles it, up to the effect's own amount 1)."""
    point, _ = _frame(ref)
    P, f = _ref_P(B, ref), 1.0
    for z in zones:
        m = _spot_mask(B, P, _spots(z[0], z[2] if len(z) > 2 else .15), point)
        f = B.mul(f, B.mixf(m, 1.0, float(z[1])))
    return f


def _uneven(B, C, big=.03, fine=.0015):
    """The two noises every mask is broken up with: blotches of `big` metres and a ragged edge of `fine` metres."""
    return B.noise(C['Ps'], 1.0 / big, 3.0, .55), B.noise(C['Ps'], 1.0 / fine, 2.0, .6)


# ------------------------------------------------------------------ age from the geometry
def edges(objects, amount=.4, seed=0, edge_mm=3.0, zones=None, space='object'):
    """Edges and corners lose what covers them: paint goes to primer and then to bare metal, anodising to bright
    aluminium, plating to steel, a textured plastic goes smooth and pale, flock goes bald, cloth goes fuzzy. Only
    outer edges: an inner corner is never rubbed. amount 0.2 is a line of chips along the sharpest edges, 0.5
    every edge with ragged bays, above 0.7 the faces begin to go as well. edge_mm: how far from an edge the wear
    reaches at most (3 for hand-sized things, 8 to 15 for furniture and doors). Returns the group nodes."""
    out, ref = [], _ref_of(objects, space, bool(zones))
    for mat in _materials(_CALL['target']):
        cls = _cls(mat)
        if cls == 'ink':
            continue
        worn = _target(mat, cls, _WORN)

        def build(B, ch, amt, C, i, cls=cls, worn=worn):
            s = B.group(_sense_group(), Radius=edge_mm / 1000.0)
            nb, nf = _uneven(B, C)
            t = B.add(s.outputs['Edge'], B.mul(B.sub(nb, .5), .8), B.mul(B.sub(nf, .5), .35))
            lo = B.sub(1.6, B.mul(amt, 1.45))
            res = ch
            if cls == 'paint':                                   # a rim of primer round every bare place
                rim = B.mul(B.ramp(t, B.sub(lo, .13), B.sub(lo, .03)), B.m('MULTIPLY', amt, 8.0, clamp=True))
                res = _toward(B, res, rim, _BARE['primer'])
            bare = B.ramp(t, lo, B.add(lo, .1))
            res = _toward(B, res, bare, worn)
            # an edge that has lost its cover has lost its corner too: it is round and takes the light as a line.
            # (The step of the cover round the bare place was tried as a lean of the normal and given up: it took
            # the room of three effects out of every material, measured with too_big().)
            res['Normal'] = B.mixv(B.mul(bare, .85), res['Normal'], s.outputs['Round'])
            return res
        _keep(out, _apply(mat, 'edges', build, amount, seed, zones=zones, ref=ref))
    return out


def scratches(objects, amount=.4, seed=0, direction_deg=None, spread=1.0, zones=None, space='object'):
    """Scratches and scuffs: long ones in a few families that each lie their own way, many short ones, and wide
    faint scuffs, in clusters as real ones lie (things are put down in the same place every day). One in three
    goes through to what lies under the surface (in paint: to the primer, and one long one in ten to the metal);
    the others only dull a gloss or polish a matt. direction_deg
    (from the surface's u axis) with spread below 1 gives them all one way: the way a drawer slides, a crate is
    dragged."""
    out, ref = [], _ref_of(objects, space, bool(zones))
    one_way = direction_deg is not None
    ang = math.radians(direction_deg or 0.0)
    for mat in _materials(_CALL['target']):
        cls = _cls(mat)
        if cls == 'ink':
            continue
        worn, scuffed = _target(mat, cls, _WORN), _target(mat, cls, _SCUFFED)

        def build(B, ch, amt, C, i, cls=cls, worn=worn, scuffed=scuffed):
            cluster = B.ramp(B.noise(C['Ps'], 5.0, 2.0), .4, .65, .03, 1.0)
            deep = thru = light = 0.0
            tilt = None
            for k, (cell, asp, length, width, dens, curve) in enumerate(((.010, 7.0, .8, 1.3e-4, .3, .15), (.008, 5.0, .8, 9e-5, .3, .25),
                                                                         (.012, 6.0, .7, 1.1e-4, .25, .15), (.006, 1.0, .7, 8e-5, .45, .3),
                                                                         (.008, 1.0, .6, 4.5e-4, .3, .15))):
                long = asp > 1.0
                a_k = ang if one_way else ang + k * 2.1 + (seed * .6) % math.tau
                spr = (min(.12, spread * .5) if one_way else .05) if long else (spread if one_way else 1.0)
                mk = B.group(_marks_group(), Vector=C['UVs'], Cell=cell, Aspect=asp, Length=length, Width=width, Angle=a_k, Spread=spr,
                             Curve=curve, Wobble=.08, Seed=k + 1.0, Density=B.mul(amt, cluster, dens * 1.6))
                is_deep = B.m('LESS_THAN', mk.outputs['Id'], .33 if k < 4 else 0.0)
                deep = B.m('MAXIMUM', deep, B.mul(mk.outputs['Mask'], is_deep))
                thru = B.m('MAXIMUM', thru, B.mul(mk.outputs['Mask'], B.m('LESS_THAN', mk.outputs['Id'], .1 if k < 3 else 0.0)))
                light = B.m('MAXIMUM', light, B.mul(mk.outputs['Mask'], B.inv(is_deep), B.lin(mk.outputs['Id'], .6, .4)))
                if k < 4:                                        # a deep one is a groove: its walls take the light
                    tv = B.vm('SCALE', mk.outputs['Tilt'], scale=is_deep)
                    tilt = tv if tilt is None else B.vm('ADD', tilt, tv)
            res = _toward(B, ch, light, scuffed)
            if cls != 'paint':
                res = _toward(B, res, deep, worn)
            else:
                # paint: a deep scratch stops in the primer; only one long one in ten shows the metal (a wall full
                # of bare-metal scratches reads as mould from across a room)
                res = _toward(B, _toward(B, res, deep, _BARE['primer']), thru, worn)
            res['Normal'] = _tilted(B, C, res['Normal'], tilt, 1.2)
            return res
        _keep(out, _apply(mat, 'scratches', build, amount, seed, zones=zones, ref=ref))
    return out


def fade(objects, amount=.3, seed=0, toward=(0.0, 0.0, 1.0), zones=None, space='object'):
    """What light does over years: colour goes pale and chalky, most on the faces that look `toward` (a world
    direction: up by default; give the direction of the window or of the sun)."""
    from mathutils import Vector
    out, ref, d = [], _ref_of(objects, space, bool(zones)), tuple(Vector(toward).normalized())
    for mat in _materials(_CALL['target']):
        if _cls(mat) in ('metal', 'plated', 'anodised'):
            continue                                             # metal does not fade

        def build(B, ch, amt, C, i):
            facing = B.ramp(B.vm('DOT_PRODUCT', B.geo().outputs['Normal'], d), -.3, .8, .3, 1.0)
            m = B.m('MULTIPLY', B.mul(amt, facing), B.ramp(B.noise(C['Ps'], 4.0, 2.0), .2, .8, .6, 1.0), clamp=True)
            hs = B.new('ShaderNodeHueSaturation')
            B.put(hs.inputs['Color'], ch['Base Color'])
            B.put(hs.inputs['Saturation'], B.inv(B.mul(m, .55)))
            B.put(hs.inputs['Value'], B.lin(m, .4, 1.0))
            return {'Base Color': B.mix(B.mul(m, .12), hs.outputs['Color'], (.6, .6, .58)),
                    'Roughness': B.m('ADD', ch['Roughness'], B.mul(m, .12), clamp=True)}
        _keep(out, _apply(mat, 'fade', build, amount, seed, zones=zones, ref=ref))
    return out


def grime(objects, amount=.4, seed=0, color=(.035, .03, .026), floor=None, height=.4, reach=.04, zones=None, space='object'):
    """Dirt that stays where no cloth reaches: dark and greasy in inner corners, in the gaps between things and
    round whatever stands on a surface (cavities stay dark), a thin film in blotches on the open faces, and (floor=
    a world height) the splash zone that fades out `height` metres above the floor. reach: how far out of a
    corner the dirt comes (4 cm in a room; 1 cm on a thing held in the hand). A soft-touch coating also goes
    sticky and shiny in blotches, which is how that coating ages."""
    out, ref = [], _ref_of(objects, space, bool(zones))
    for mat in _materials(_CALL['target']):
        cls = _cls(mat)

        def build(B, ch, amt, C, i, cls=cls):
            s = B.group(_sense_group(), Reach=reach)
            nb, nf, tone = B.noise(C['Ps'], 12.0, 1.0), B.noise(C['Ps'], 250.0, 2.0), B.noise(C['Ps'], 1.5, 1.0)
            deep = B.m('POWER', s.outputs['Cavity'], 1.5)                            # most of it deep in the corner
            m = B.m('MAXIMUM', B.add(B.mul(deep, B.lin(nb, .5, .6)), B.mul(B.sub(tone, .35), .25)), 0.0)
            if floor is not None:
                z = B.sep(B.geo().outputs['Position'])[2]
                low = B.m('SUBTRACT', 1.0, B.m('DIVIDE', B.sub(z, floor), max(height, 1e-3)), clamp=True)
                m = B.add(m, B.mul(B.m('POWER', low, 1.6), B.lin(nf, .4, .7), B.ramp(C['Up'], .7, .2)))
            m = B.m('MULTIPLY', m, B.mul(amt, 1.4), clamp=True)
            rough = B.mixf(B.mul(m, .75), ch['Roughness'], .55)
            col = B.mix(B.mul(m, .85), ch['Base Color'], i['Color'])
            if cls == 'softtouch':
                sticky = B.mul(B.ramp(B.noise(C['Ps'], 35.0, 3.0), .45, .7), amt)
                rough, col = B.mixf(sticky, rough, .16), B.mix(sticky, col, (.8, .8, .8), 'MULTIPLY')
            return {'Base Color': col, 'Roughness': rough, 'Coat Weight': B.mul(ch['Coat Weight'], B.inv(B.mul(m, .8))),
                    'Metallic': B.mul(ch['Metallic'], B.inv(B.mul(m, .7))), 'Sheen Weight': B.mul(ch['Sheen Weight'], B.inv(B.mul(m, .6)))}
        _keep(out, _apply(mat, 'grime', build, amount, seed, extra_in=[('Color', 'C', (*color, 1.0))], zones=zones, ref=ref))
    return out


def runs(objects, amount=.4, seed=0, where=None, color=(.06, .05, .04), length=.3, width=.012, zones=None, space='world'):
    """Dirt that ran down with water and dried: thin streaks on faces that stand. where: the places water gets in
    (a list as for touch: points, or lines such as the lower edge of a window frame or a seam): a streak hangs
    under each. Without it, streaks start here and there, as under any ledge. length and width of a streak in
    metres. The streaks are fixed in the world (space='world') unless the things move: then space='object' fixes
    them to the first object, with down as it is now."""
    out, ref = [], _ref_of(objects, space, bool(zones) or where is not None)
    point, direction = _frame(ref)
    down = direction((0.0, 0.0, -1.0))
    spots = _spots(where, width) if where else []
    for mat in _materials(_CALL['target']):

        def build(B, ch, amt, C, i):
            P = B.vm('ADD', _ref_P(B, ref), B.vm('SCALE', (1.3, .7, 0.0), scale=C['phase']))
            al = B.vm('DOT_PRODUCT', P, tuple(down))
            lat = B.vm('SUBTRACT', P, B.vm('SCALE', tuple(down), scale=al))
            st = B.noise(B.vm('ADD', B.vm('SCALE', lat, scale=.5 / width), B.vm('SCALE', tuple(down), scale=B.mul(al, .6 / length))), 1.0, 3.0)
            run = B.ramp(st, .55, .7)
            if spots:
                m, P0 = 0.0, _ref_P(B, ref)
                for a, b, r in spots:
                    A = point(a)
                    q = B.vm('SUBTRACT', P0, tuple(A))
                    below = B.vm('DOT_PRODUCT', q, tuple(down))
                    side = B.vm('SUBTRACT', q, B.vm('SCALE', tuple(down), scale=below))
                    if b is not None:
                        BA = point(b) - A
                        drop = BA.dot(down)
                        BA = BA - down * drop
                        if BA.length_squared > 1e-12:
                            h = B.m('MULTIPLY', B.vm('DOT_PRODUCT', side, tuple(BA)), 1.0 / BA.length_squared, clamp=True)
                            side = B.vm('SUBTRACT', side, B.vm('SCALE', tuple(BA), scale=h))
                            if drop:                              # a seam that slopes: the run hangs under the seam, all along
                                below = B.sub(below, B.mul(h, drop))
                        else:                                     # a seam that runs straight down: from its upper end
                            below = B.sub(below, min(drop, 0.0))
                    near = B.ramp(B.mul(B.vm('LENGTH', side), B.lin(st, .8, .6)), r, r * .3)
                    m = B.m('MAXIMUM', m, B.mul(near, B.ramp(below, 0.0, .008), B.ramp(below, length, length * .2)))
                m = B.mul(m, B.lin(run, .6, .5))
            else:
                head = B.noise(B.vm('ADD', B.vm('SCALE', lat, scale=.12 / width), B.vm('SCALE', tuple(down), scale=B.mul(al, .25 / length))), 1.0, 2.0)
                m = B.mul(run, B.ramp(head, .5, .62))
            m = B.m('MULTIPLY', B.mul(m, B.ramp(B.one('ABSOLUTE', C['Up']), .8, .45)), B.mul(amt, 1.5), clamp=True)
            return {'Base Color': B.mix(B.mul(m, .75), ch['Base Color'], i['Color']), 'Roughness': B.mixf(B.mul(m, .8), ch['Roughness'], .82),
                    'Coat Weight': B.mul(ch['Coat Weight'], B.inv(m)), 'Metallic': B.mul(ch['Metallic'], B.inv(B.mul(m, .7)))}
        _keep(out, _apply(mat, 'runs', build, amount, seed, extra_in=[('Color', 'C', (*color, 1.0))], zones=zones, ref=ref))
    return out


def dust(objects, amount=.4, seed=0, color=(.50, .46, .40), lint=.5, wiped=.5, reach=.03, zones=None, space='object'):
    """Dust and lint: on what faces up, deeper in inner corners and round whatever stands or is screwed on a
    surface, thinner in the swathes where a cloth went over it (wiped 0..1), gone where things are handled (every
    place given to touch() is kept clear, whichever was called first). A film of dust shows most where the eye
    looks along the surface, as real dust does; it takes the gloss off whatever it lies on. lint 0..1: pale
    fibres and dark grit in it. reach: how far out of a corner the deeper dust comes."""
    out, ref = [], _ref_of(objects, space, bool(zones))
    for mat in _materials(_CALL['target']):
        # On what is dark and matt an even pale film reads as grey paint (flock with it measured .17 for .04), and
        # it brightens the image of the thing in any pane. There the film in the open is a third; what gathers in
        # corners and along what stands on the surface stays, and so does the lint.
        film = .3 if (_cls(mat) in ('pile', 'foam', 'rubber', 'softtouch', 'cloth') or sum(mat.diffuse_color[:3]) < .3) else 1.0

        def build(B, ch, amt, C, i, film=film):
            s = B.group(_sense_group(), Reach=reach)
            up = B.ramp(C['Up'], .2, .9)
            big, fine = B.noise(C['Ps'], 1.6, 0.0), B.noise(C['Ps'], 1.0 / .0004, 2.0, .6)     # a drift over a metre, and its grain
            settle = B.add(B.mul(up, B.lin(big, .3 * film, .8 * film)), B.mul(s.outputs['Cavity'], B.lin(up, .6, .4)))
            u, v, _ = B.sep(C['UVs'])
            stroke = B.noise(B.comb(B.mul(u, 1.6), B.mul(v, 7.0), 0.0), 1.0, 0.0, .5, dims='2D')
            swathe = B.ramp(stroke, .44, .62)                                        # where a cloth went: 60 cm long, 14 wide, soft
            keep = B.mul(B.inv(B.mul(swathe, wiped)), B.inv(i['Clear']))
            d = B.m('MULTIPLY', B.mul(settle, keep, B.lin(fine, .5, .75)), B.mul(amt, 1.6), clamp=True)
            graze = B.new('ShaderNodeLayerWeight')
            graze.inputs['Blend'].default_value = .35
            show = B.mul(d, d, B.lin(graze.outputs['Facing'], .5, .5))     # a thin layer hardly shows, a thick one is a blanket
            col = B.mix(show, ch['Base Color'], i['Color'])
            mk = B.group(_marks_group(), Vector=C['UVs'], Cell=.011, Length=.7, Width=6e-5, Spread=1.0, Curve=1.4, Wobble=1.0, Seed=5.0,
                         Density=B.mul(amt, lint * .6))
            sp = B.voronoi(C['UVs'], 1.0 / .004, 'F1', '2D')
            r, g, b = B.sep(sp.outputs['Color'])
            grit = B.mul(B.ramp(sp.outputs['Distance'], B.lin(g, .1, .04), .02), B.m('LESS_THAN', r, B.mul(amt, lint * .5)))
            bits = B.mul(B.m('MAXIMUM', mk.outputs['Mask'], grit), up, B.inv(i['Clear']))
            col = B.mix(B.mul(bits, .75), col, B.mix(B.ramp(b, .6, .7), (.62, .60, .56), (.20, .17, .13)))
            return {'Base Color': col, 'Roughness': B.mixf(d, ch['Roughness'], .93), 'Coat Weight': B.mul(ch['Coat Weight'], B.inv(d)),
                    'Metallic': B.mul(ch['Metallic'], B.inv(B.mul(show, .8))),
                    'Sheen Weight': B.m('ADD', ch['Sheen Weight'], B.mul(d, .4 * film), clamp=True)}
        _keep(out, _apply(mat, 'dust', build, amount, seed, extra_in=[('Clear', 'F', 0.0), ('Color', 'C', (*color, 1.0))],
                          zones=zones, ref=ref))
    return out


# ------------------------------------------------------------------ age from use
_REACH = {'hand': .045, 'foot': .07, 'tool': .03, 'strap': .012, 'seat': .15}


def touch(objects, where, kind='hand', amount=.5, seed=0, radius=None, space='object'):
    """What use does, where it happens. where: a list of places in world metres: objects (an empty: its place and
    size), points (x, y, z), (point, radius), lines (point, point) or (point, point, radius); the masks are fixed
    to the first object (space='object'), so they stay on things that move together; space='world' fixes them
    in the world. radius: of a place that gives none (hand 4.5 cm, foot 7, tool 3, strap 1.2, seat 15).

    'hand'   polished and greasy, the texture gone: a grip, a lever, a latch, the rim of a hatch. Flock and suede
             lie flat, dark and shiny, a soft-touch coating goes sticky, paint gets a gloss and, held long enough,
             goes through where the thing stands proud: its edges and ridges first, then patches
    'foot'   scuffs any way, dried mud and grit round the place, paint worn through under the ball of the foot
    'tool'   where tools are put down or slip: dense scratches and chips through to what lies under
    'strap'  where a strap, a cable or a hose has rubbed: give a line; a bright line with a grain along it
    'seat'   where someone sits or leans: cloth and pile pressed flat and shiny, pilling round the place

    The patch grows from the middle of each place as amount rises. Dust keeps off every place given here."""
    if kind not in _REACH:
        raise ValueError("kind must be one of %s" % ', '.join(sorted(_REACH)))
    out, ref = [], _ref_of(objects, space)
    point, _ = _frame(ref)
    spots = _spots(where, radius or _REACH[kind])
    if not spots:
        return out
    for mat in _materials(_CALL['target']):
        cls = _cls(mat)
        worn, handled, scuffed = _target(mat, cls, _WORN), _target(mat, cls, _HANDLED), _target(mat, cls, _SCUFFED)

        def build(B, ch, amt, C, i, cls=cls, worn=worn, handled=handled, scuffed=scuffed):
            P = _ref_P(B, ref)
            nb, nf = _uneven(B, C, .02, .002)
            if kind in ('hand', 'seat'):                                                 # a hand leaves no ragged rim
                # and no disc either (a round soft disc reads as a stamp on any material). A hand is no compass:
                # the point is shifted by a share of the place's size before its distance is taken, so the outline
                # wanders like a palm's, and the fingers and the ball of the thumb each polish a patch of their
                # own, so that some of the middle is left alone
                size = sum(r for _, _, r in spots) / len(spots)
                shift = B.vm('SUBTRACT', B.noise(P, .6 / size, 3.0, .6, color=True), (.5, .5, .5))
                dome = _spot_mask(B, B.vm('ADD', P, B.vm('SCALE', shift, scale=1.6 * size)), spots, point, soft=1.0)
                patch = B.noise(C['Ps'], 38.0 if kind == 'hand' else 12.0, 2.0, .55)
                lobes = B.ramp(patch, .36, .64)
                t = B.mul(dome, B.lin(B.noise(C['Ps'], 14.0, 1.0), .7, .75), B.lin(lobes, .35, 1.3))    # 0 .. 2.4, uneven
            else:
                dome = _spot_mask(B, P, spots, point, soft=1.0)
                t = B.mul(dome, B.add(B.lin(nb, 1.0, .5), B.mul(B.sub(nf, .5), .3)))    # 0 .. 1.4, uneven, ragged at the rim
            t = B.mul(t, B.m('MULTIPLY', amt, 5.0, clamp=True))          # at nought even the highest peak leaves the surface alone
            lo = B.sub(1.2, B.mul(amt, 1.2))
            z = B.ramp(t, lo, B.add(lo, .6))
            if kind in ('hand', 'seat'):
                # skin and cloth polish all they reach and go through only where the thing stands proud: on its
                # edges and ridges first, then in patches of no shape, never as a ring round a middle
                sn = B.group(_sense_group(), Radius=.004)
                proud = B.add(B.mul(sn.outputs['Edge'], .6), B.mul(B.noise(C['Ps'], 38.0, 2.0, .55), .75), B.mul(B.sub(nf, .5), .12))
                wt, hi = B.mul(z, proud), B.sub(1.3, B.mul(amt, .85))
                core, prim = B.ramp(wt, hi, B.add(hi, .1)), B.ramp(wt, B.sub(hi, .12), B.sub(hi, .02))
            elif kind == 'foot':
                # a sole grinds the middle through: what is left of the cover ends at a broken line with a narrow
                # rim of what lay under it, not in a cloud
                tt = B.add(t, B.mul(B.sub(B.noise(C['Ps'], 85.0, 3.0, .65), .5), .55), B.mul(B.sub(nf, .5), .2))
                core, prim = B.ramp(tt, B.add(lo, .86), B.add(lo, .93)), B.ramp(tt, B.add(lo, .74), B.add(lo, .84))
            else:                                                                        # a tool: the middle goes first
                core, prim = B.ramp(t, B.add(lo, .75), B.add(lo, 1.1)), B.ramp(t, B.add(lo, .6), B.add(lo, .9))
            res = dict(ch)
            if cls == 'paint' and kind in ('hand', 'seat', 'foot'):                      # paint goes to its primer before it is gone
                res = _toward(B, res, prim, dict(_BARE['primer'], k=.8))
            if kind in ('hand', 'seat'):
                res = _toward(B, res, z, handled)
                prints = B.noise(C['Ps'], 260.0, 2.0)                                   # grease is never even
                res['Roughness'] = B.m('ADD', res['Roughness'], B.mul(B.sub(prints, .5), z, .16), clamp=True)
                if kind == 'seat' and cls in ('cloth', 'pile'):                          # pills round the pressed place
                    pv = B.voronoi(C['Ps'], 1.0 / .0025, 'F1')
                    pill = B.mul(B.ramp(pv.outputs['Distance'], .32, .18), B.m('LESS_THAN', B.sep(pv.outputs['Color'])[0], .3),
                                 B.mul(z, B.inv(z), 4.0))
                    res['Base Color'] = B.mix(B.mul(pill, .5), res['Base Color'], (1.5, 1.5, 1.5), 'MULTIPLY')
                    res['Normal'] = B.bump(pill, 4e-4, res['Normal'])
                res = _toward(B, res, core, worn)
            elif kind == 'foot':
                # (the lower end never below nought: else mud lay everywhere at a full amount, metres from the place)
                wide = B.ramp(B.mul(t, B.lin(nf, .5, .8)), B.m('MAXIMUM', B.sub(lo, .3), 0.0), B.add(lo, .15))
                sc = 0.0
                for cell, width, k in ((.013, 9e-4, 6.0), (.04, 6e-4, 7.0)):
                    # (the scuffs and the grit are the same for every foot call on a material: Cycles keeps one copy of
                    # what is equal, so three places cost little more than one; each place keeps its own shape and mud)
                    mk = B.group(_marks_group(), Vector=C['UV'], Cell=cell, Length=.85, Width=width, Density=.85, Spread=1.0, Curve=.5, Seed=k)
                    sc = B.m('MAXIMUM', sc, B.mul(mk.outputs['Mask'], B.lin(mk.outputs['Id'], .6, .4)))
                res = _toward(B, res, B.mul(sc, z), scuffed)
                res = _toward(B, res, core, worn)
                # the bared middle is ground, not polished: dull, and every scuff in it is a dark line
                res['Roughness'] = B.m('ADD', res['Roughness'], B.mul(core, B.add(.16, B.mul(sc, .3), B.mul(B.sub(nf, .5), .2))), clamp=True)
                res['Base Color'] = B.mix(B.mul(core, B.add(.25, B.mul(sc, .45))), res['Base Color'], (.5, .49, .47), 'MULTIPLY')
                # mud is trodden in beside the place in a few patches, not as a ring round it
                lies = B.mul(wide, B.ramp(C['Up'], .3, .8), B.ramp(B.noise(C['Ps'], 11.0, 1.0), .38, .6), B.inv(core))
                mud = B.mul(lies, B.ramp(B.noise(C['Ps'], 30.0, 2.0), .4, .7))
                gv = B.voronoi(C['Pr'], 1.0 / .003, 'F1')
                grit = B.mul(B.ramp(gv.outputs['Distance'], .3, .12), B.m('LESS_THAN', B.sep(gv.outputs['Color'])[0], .12), lies)
                dirt = B.m('MAXIMUM', B.mul(mud, .6), grit)
                res = _toward(B, res, dirt, dict(color=(.12, .105, .085), rough=.95, metal=0.0, coat=0.0, sheen=0.0))
                # (a Bump node works its height out three times: bumping the whole patch tripled it and cost the room)
                res['Normal'] = B.mixv(dirt, res['Normal'], B.bump(B.noise(C['Pr'], 500.0, 2.0), 5e-4))
            elif kind == 'tool':
                res = _toward(B, res, B.mul(z, .5), scuffed)
                sc, tilt = 0.0, None
                for cell, width, k in ((.006, 1.6e-4, 8.0), (.02, 2.6e-4, 9.0)):
                    mk = B.group(_marks_group(), Vector=C['UVs'], Cell=cell, Length=.9, Width=width, Density=.95, Spread=1.0, Curve=.2, Seed=k)
                    sc = B.m('MAXIMUM', sc, mk.outputs['Mask'])
                    tv = B.vm('SCALE', mk.outputs['Tilt'], scale=z)
                    tilt = tv if tilt is None else B.vm('ADD', tilt, tv)
                # no chip is round: the places are looked up a little beside themselves
                Pw = B.vm('ADD', C['Ps'], B.vm('SCALE', B.noise(C['Ps'], 330.0, 2.0, color=True), scale=.003))
                cv = B.voronoi(Pw, 1.0 / .004, 'F1')
                chip = B.mul(B.ramp(cv.outputs['Distance'], .3, .2), B.m('LESS_THAN', B.sep(cv.outputs['Color'])[0], .25))
                # and a few flakes a finger wide, where something heavy hit: they are what is seen from across a room
                fv = B.voronoi(Pw, 1.0 / .016, 'F1')
                chip = B.m('MAXIMUM', chip, B.mul(B.ramp(fv.outputs['Distance'], .34, .3), B.m('LESS_THAN', B.sep(fv.outputs['Color'])[0], .14)))
                res = _toward(B, res, B.mul(B.m('MAXIMUM', sc, chip), z), worn)
                res['Normal'] = _tilted(B, C, B.bump(B.inv(B.mul(chip, z)), 1.5e-4, res['Normal']), tilt, 1.5)
            else:                                                                        # strap
                a, b, _ = spots[0]
                d = (point(b) - point(a)).normalized() if b is not None else point((0.0, 0.0, 1.0)).normalized()
                al = B.vm('DOT_PRODUCT', P, tuple(d))
                grain = B.noise(B.vm('ADD', B.vm('SCALE', P, scale=900.0), B.vm('SCALE', tuple(d), scale=B.mul(al, -894.0))), 1.0, 2.0)
                res = _toward(B, res, z, handled)
                hi = B.sub(1.25, B.mul(amt, .7))
                res = _toward(B, res, B.ramp(B.mul(z, B.lin(grain, .9, .55)), hi, B.add(hi, .2)), worn)
            res['Handled'] = z
            return res
        _keep(out, _apply(mat, 'touch', build, amount, seed, extra_out=[('Handled', 'F')], replace=False, ref=ref))
    return out


def swing(objects, pivot, radius, start_deg=0.0, end_deg=90.0, axis=(0.0, 0.0, 1.0), amount=.5, seed=0, width=.004, space='object'):
    """Where something is opened every day its corner scratches an arc: a hasp on a locker door, a latch on a
    lid, the foot of a gate on a floor. pivot: the hinge or pin (world), axis: its direction, radius: from the pin
    to the corner that drags; the arc runs from start_deg to end_deg about the axis, counted from the world X
    axis laid into the plane of the arc (from world Y where the axis is X). Fine lines that follow the arc, worn
    through where they are densest."""
    from mathutils import Vector
    out, ref = [], _ref_of(objects, space)
    point, direction = _frame(ref)
    n = Vector(axis).normalized()
    e1 = Vector((1.0, 0.0, 0.0)) if abs(n.x) < .9 else Vector((0.0, 1.0, 0.0))
    e1 = (e1 - n * e1.dot(n)).normalized()
    e2 = n.cross(e1)
    O, n, e1, e2 = point(pivot), direction(n), direction(e1), direction(e2)
    a0, span = math.radians(start_deg), math.radians((end_deg - start_deg) % 360.0 or 360.0)
    for mat in _materials(_CALL['target']):
        cls = _cls(mat)
        worn, scuffed = _target(mat, cls, _WORN), _target(mat, cls, _SCUFFED)

        def build(B, ch, amt, C, i, worn=worn, scuffed=scuffed):
            q = B.vm('SUBTRACT', _ref_P(B, ref), tuple(O))
            qn = B.vm('DOT_PRODUCT', q, tuple(n))
            flat = B.vm('SUBTRACT', q, B.vm('SCALE', tuple(n), scale=qn))
            rad = B.vm('LENGTH', flat)
            ang = B.m('ARCTAN2', B.vm('DOT_PRODUCT', flat, tuple(e2)), B.vm('DOT_PRODUCT', flat, tuple(e1)))
            rel = B.m('FLOORED_MODULO', B.sub(ang, a0), 2 * math.pi)
            inside = B.mul(B.ramp(rel, 0.0, .05), B.ramp(rel, span, span - .05)) if span < 6.2 else 1.0
            band = B.mul(B.ramp(B.one('ABSOLUTE', B.sub(rad, radius)), width, width * .3), inside, B.ramp(B.one('ABSOLUTE', qn), .03, .015))
            lines = B.noise(B.comb(B.mul(rad, 1.0 / 1.5e-4), B.add(B.mul(ang, radius / .02), C['phase']), 0.0), 1.0, 2.0, dims='2D')
            lo = B.sub(1.4, B.mul(amt, 1.25))
            res = _toward(B, ch, B.mul(band, B.m('MULTIPLY', amt, 2.0, clamp=True), .6), scuffed)
            return _toward(B, res, B.ramp(B.mul(band, B.lin(lines, .9, .45)), lo, B.add(lo, .2)), worn)
        _keep(out, _apply(mat, 'swing', build, amount, seed, replace=False, ref=ref))
    return out


# ------------------------------------------------------------------ marks of making
def heat(objects, where, width=.02, amount=.8, seed=0, space='object'):
    """Heat tint beside a weld or a cut: on steel the bands of oxide colour, from the weld outwards grey, pale
    blue, blue, purple, bronze, straw, within `width` metres; paint and plastic scorch brown instead. where: the
    welds, a list of lines (point, point) or points."""
    out, ref = [], _ref_of(objects, space)
    point, _ = _frame(ref)
    spots = _spots(where, width)
    for mat in _materials(_CALL['target']):
        cls = _cls(mat)

        def build(B, ch, amt, C, i, cls=cls):
            d = _spot_dist(B, _ref_P(B, ref), spots, point)
            t = B.m('ADD', B.m('DIVIDE', d, width), B.mul(B.sub(B.noise(C['Ps'], 60.0, 2.0), .5), .3), clamp=True)
            m = B.mul(B.ramp(t, 1.0, .8), amt)
            if cls in ('metal', 'plated', 'anodised'):
                return {'Base Color': B.mix(B.mul(m, .92), ch['Base Color'], _heat_ramp(B, t)),
                        'Roughness': B.m('ADD', ch['Roughness'], B.mul(m, B.inv(t), .2), clamp=True), 'Coat Weight': B.mul(ch['Coat Weight'], B.inv(m))}
            burnt = B.mul(m, B.inv(t))
            return _toward(B, ch, burnt, dict(color=(.05, .035, .02), rough=.8, coat=0.0, k=.9))
        _keep(out, _apply(mat, 'heat', build, amount, seed, replace=False, ref=ref))
    return out


def mould_line(objects, point, normal, amount=.6, seed=0, width=3e-4, space='object'):
    """The parting line of a moulded part: a fine raised ridge with a little flash, where the plane through
    `point` across `normal` (world) cuts the part. Seen only as a line of light, which is how the real one is seen."""
    out, ref = [], _ref_of(objects, space)
    to_point, direction = _frame(ref)
    p0, n = to_point(point), direction(normal)
    for mat in _materials(_CALL['target']):

        def build(B, ch, amt, C, i):
            dn = B.one('ABSOLUTE', B.vm('DOT_PRODUCT', B.vm('SUBTRACT', _ref_P(B, ref), tuple(p0)), tuple(n)))
            ridge = B.mul(B.ramp(dn, width, 0.0), B.lin(B.noise(C['Ps'], 300.0, 2.0), .8, .5), amt)
            return {'Normal': B.bump(ridge, 8e-5, ch['Normal']), 'Roughness': B.m('MULTIPLY', ch['Roughness'], B.inv(B.mul(ridge, .4)))}
        _keep(out, _apply(mat, 'mould_line', build, amount, seed, replace=False, ref=ref))
    return out


def sink(objects, where, amount=.5, seed=0, radius=.012, space='object'):
    """Sink marks: the shallow dimples a moulded part has over every rib and boss behind its face. No colour, no
    edge: a dimple shows only in a reflection that bends as it crosses it. where: a list of places."""
    out, ref = [], _ref_of(objects, space)
    point, _ = _frame(ref)
    spots = _spots(where, radius)
    for mat in _materials(_CALL['target']):

        def build(B, ch, amt, C, i):
            m = _spot_mask(B, _ref_P(B, ref), spots, point, soft=1.0)
            depth = B.lin(B.noise(C['Ps'], 1.0 / max(radius, 1e-6), 1.0), .3, .85)      # no two sinks are as deep
            return {'Normal': B.bump(B.inv(B.mul(m, amt, depth)), radius * .03, ch['Normal'])}
        _keep(out, _apply(mat, 'sink', build, amount, seed, replace=False, ref=ref))
    return out


def scribe(objects, a, b, amount=.7, seed=0, width=2e-4, space='object'):
    """A scribed line: a fitter's mark from a to b (world), a fine groove through the finish with a bright bottom."""
    out, ref = [], _ref_of(objects, space)
    point, _ = _frame(ref)
    for mat in _materials(_CALL['target']):
        worn = _target(mat, _cls(mat), _WORN)

        def build(B, ch, amt, C, i, worn=worn):
            d = _capsule(B, _ref_P(B, ref), a, b, point)
            pressure = B.lin(B.noise(C['Ps'], 100.0, 1.0), .3, .7)                      # a hand does not press evenly
            line = B.mul(B.ramp(d, width, width * .4), B.m('MULTIPLY', amt, 1.5, clamp=True), pressure)
            res = _toward(B, ch, line, worn)
            res['Normal'] = B.bump(B.inv(line), 3e-5, res['Normal'])
            return res
        _keep(out, _apply(mat, 'scribe', build, amount, seed, replace=False, ref=ref))
    return out


def residue(objects, center, size, amount=.6, seed=0, color=(.42, .41, .38), space='object'):
    """Where a sticker or a tape was: the gum that stayed, thickest along the old edge and in islands inside,
    greyed by the dirt it holds, and shreds of paper. center (world), size (x, y, z): a box round the old sticker
    in the first object's own axes (make the side across the surface a centimetre)."""
    out, ref = [], _ref_of(objects, space)
    point, _ = _frame(ref)
    c, half = point(center), tuple(s / 2.0 for s in size)
    for mat in _materials(_CALL['target']):

        def build(B, ch, amt, C, i):
            q = B.vm('SUBTRACT', B.vm('ABSOLUTE', B.vm('SUBTRACT', _ref_P(B, ref), tuple(c))), half)
            qx, qy, qz = B.sep(q)
            dist = B.m('MAXIMUM', qx, B.m('MAXIMUM', qy, qz))                           # below 0 inside the box
            nb, nf = _uneven(B, C, .012, .0012)
            inside = B.ramp(dist, 0.0, -.0015)
            rim = B.mul(B.ramp(B.one('ABSOLUTE', dist), .004, 0.0), B.lin(nb, 1.2, .2))
            gum = B.m('MULTIPLY', B.add(rim, B.mul(inside, B.ramp(nb, .45, .7), .8)), amt, clamp=True)
            paper = B.mul(inside, B.ramp(nf, .62, .7), B.ramp(nb, .3, .5, 1.0, 0.0), amt)
            res = _toward(B, ch, gum, dict(color=color, rough=.7, coat=0.0, k=.75))
            return _toward(B, res, paper, dict(color=(.70, .68, .62), rough=.92, metal=0.0, coat=0.0))
        _keep(out, _apply(mat, 'residue', build, amount, seed, replace=False, ref=ref))
    return out


# ------------------------------------------------------------------ a whole place in one line
# How fast each kind of age comes and where it levels off, by how a place is kept: (rate per year, level);
# amount = level x (1 - exp(-years x rate)). A place that is cleaned does not gather dust for ever.
_CARE = {'kept': dict(fade=(.03, .4), scratches=(.08, .35), edges=(.06, .35), grime=(.2, .15), runs=(.1, 0.0), dust=(.6, .1)),
         'working': dict(fade=(.04, .6), scratches=(.12, .8), edges=(.10, .8), grime=(.14, .65), runs=(.06, .4), dust=(.6, .35)),
         'neglected': dict(fade=(.08, .9), scratches=(.04, .3), edges=(.03, .3), grime=(.10, .8), runs=(.10, .8), dust=(.3, 1.0)),
         'abused': dict(fade=(.05, .6), scratches=(.28, 1.0), edges=(.25, 1.0), grime=(.25, 1.0), runs=(.08, .6), dust=(.5, .5))}


def age(objects, years=6.0, care='working', seed=0, floor=None, zones=None, edge_mm=3.0, reach=.04, toward=(0.0, 0.0, 1.0),
        space='object', **amounts):
    """How old and how hard-used a place is, in one line: age(objs, years=6, care='working').

    care       'kept' (cleaned, looked after: a few fine scratches, clean corners), 'working' (used every day,
               cleaned when there is time), 'neglected' (hardly used, never cleaned: dust, runs, fading, few
               scratches), 'abused' (everything goes through)
    years      0 leaves everything as it is; each effect comes in at its own rate and levels off where the care
               keeps it (wear._CARE)
    floor      world height of the floor: dirt gathers in the splash zone above it
    edge_mm    how far from an edge wear reaches (3: things held in the hand; 8 to 15: furniture, doors, a room)
    reach      how far out of a corner dirt and dust come, in metres (.04: a room; .01: a thing on a bench)
    toward     the world direction the light that fades comes from (up; or towards the window)
    zones      [(where, factor)] or [(where, factor, radius)]: correct by place: where = a list of places as for
               touch(), factor multiplies every effect there (0.2: behind a cover; 2: by the door)
    amounts    set one effect yourself, 0..1: fade=, scratches=, edges=, grime=, runs=, dust= (0 leaves it out)

    It puts fade, scratches, edges, grime, runs and dust on every material of the objects (panes are left to
    clear(); what is lit is left alone, and the instrument glass in front of it gets on_clear()). Where a
    material is carried by other objects too, only the objects of the call show it. Use touch() and swing() for what hands, feet and hinges did, before or after: the order of calls
    does not matter. Returns the amounts it used."""
    if care not in _CARE:
        raise ValueError('care must be one of %s' % ', '.join(sorted(_CARE)))
    unknown = set(amounts) - set(_CARE[care])
    if unknown:
        raise ValueError('age() has no effect %s' % ', '.join(sorted(unknown)))
    use = {k: level * (1.0 - math.exp(-max(0.0, years) * rate)) for k, (rate, level) in _CARE[care].items()}
    use.update(amounts)
    kw = dict(zones=zones, space=space)
    later = _CALL.get('later')
    _CALL['later'] = True                        # Cycles is asked once, when all six are on
    try:
        fade(objects, use['fade'], seed + 1, toward=toward, **kw)
        scratches(objects, use['scratches'], seed + 2, **kw)
        edges(objects, use['edges'], seed + 3, edge_mm=edge_mm, **kw)
        grime(objects, use['grime'], seed + 4, floor=floor, reach=reach, **kw)
        runs(objects, use['runs'], seed + 5, **kw)
        dust(objects, use['dust'], seed + 6, reach=reach * .75, **kw)
    finally:
        _CALL['later'] = later
    if CHECK and not later:
        _settle(_materials(_CALL['target'] if _CALL['target'] is not None else objects))
    # what is lit is left alone; the glass that kit/fitout/panels.py puts in front of it takes the age instead
    covers = [sl.material for o in _objects(objects) for sl in o.material_slots
              if sl.material is not None and sl.material.get('pn_of') in ('cover', 'lens')]
    if covers and max(use['dust'], use['scratches']) > 0:
        on_clear(covers, age=min(1.0, use['dust'] + .5 * use['scratches']), seed=seed + 7)
    return use


# ------------------------------------------------------------------ repairs and what was added later (small meshes)
def _mesh(name, verts, faces, material=None, collection=None, uvs=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    if uvs is not None:                                          # in metres: one unit of the map is one metre
        layer = me.uv_layers.new(name='UVMap')
        for loop in me.loops:
            layer.data[loop.index].uv = uvs[loop.vertex_index]
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    if material is not None:
        me.materials.append(material)
    return ob


def _grid(nu, nv):
    return [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1) for i in range(nu) for j in range(nv)]


def _caster(onto):
    """A function that drops a point onto the surfaces of `onto` along a direction: (place, normal) or None."""
    objs = _objects(onto) if onto is not None else []
    if not objs:
        if onto is not None:
            _warn('wear: nothing to lay it on (onto= holds no object): it stays where it was given', flush=True)
        return None
    bpy.context.view_layer.update()
    trees = [craft._world_tree(o) for o in objs]

    def cast(p, d, reach=.05):
        best = None
        for t in trees:
            hit = t.ray_cast(p - d * reach, d, reach * 2)
            if hit[0] is not None and (best is None or hit[3] < best[3]):
                best = hit
        if best is None:
            return None
        cast.hit = True
        return best[0], (best[1] if best[1].dot(d) < 0 else -best[1])
    cast.hit = False
    return cast


def _missed(cast, what):
    if cast is not None and not cast.hit:
        _warn('wear: %s missed every surface within 5 cm, keeping the given coordinates' % what, flush=True)


def _wobble(rnd, n=4):
    """A smooth irregular function of a position 0..1, between about -1 and 1."""
    parts = [(rnd.uniform(.5, 1.0) / (k + 1), rnd.uniform(1.0, 3.0) * (k + 1), rnd.uniform(0, 6.283)) for k in range(n)]
    return lambda t: sum(a * math.sin(f * 6.283 * t + ph) for a, f, ph in parts) / 1.6


def _repair_material(kind, color=None):
    """The materials of mending: cloth tape (the scrim shows through the coat), aluminium tape (bright, crinkled),
    electrical tape (shiny, drawn out), sealant, paint-pen paint, cable-tie nylon. Made once per colour."""
    default = {'tape_cloth': (.42, .43, .44), 'tape_aluminium': (.86, .87, .89), 'tape_electrical': (.016, .016, .017),
               'sealant': (.78, .78, .75), 'paintpen': (.80, .60, .04), 'tie': (.02, .02, .021)}[kind]
    col = _rgb(color) if color is not None else default
    name = '%s_%s' % (PREFIX, kind) + ('' if color is None else '_%02x%02x%02x' % tuple(int(min(1.0, c) * 255) for c in col))
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    p, B = craft.principled(mat), _B(mat.node_tree)
    C = _surface(B, 'uv' if kind.startswith('tape') else 'box')
    slow = B.noise(C['Ps'], 25.0, 3.0)
    c = B.mix(1.0, col, _grey(B, B.lin(slow, .2, .9)), 'MULTIPLY')
    if kind == 'tape_cloth':
        W = _weave(B, C['UV'], .0016, False, .2)
        values = {'Roughness': B.lin(slow, .12, .36), 'Normal': B.bump(W['height'], 5e-5)}
    elif kind == 'tape_aluminium':
        values = {'Metallic': 1.0, 'Roughness': B.lin(slow, .12, .12), 'Normal': B.bump(B.noise(C['Ps'], 1.0 / .004, 2.0, distortion=2.0), 7e-5)}
    elif kind == 'tape_electrical':
        values = {'Roughness': B.lin(slow, .1, .18), 'Normal': B.bump(_streaks(B, C['UV'], 2500.0), 3e-6)}
    elif kind == 'sealant':
        values = {'Roughness': B.lin(slow, .1, .3), 'Subsurface Weight': .4, 'Subsurface Scale': .003,
                  'Normal': B.bump(B.noise(C['Ps'], 1.0 / .003, 2.0), 6e-5)}
    elif kind == 'paintpen':
        values = {'Roughness': B.lin(slow, .15, .2), 'Normal': B.bump(B.noise(C['Ps'], 1.0 / .0012, 2.0), 3e-5)}
    else:
        values = {'Roughness': .36, 'Specular IOR Level': .5}
    values['Base Color'] = B.mix(0.0, c, (0, 0, 0))
    _set(B, p, values)
    mat['wear_kind'], mat['wear_class'] = kind, 'metal' if kind == 'tape_aluminium' else 'plastic'
    return mat


def tape(a, b, onto=None, width=None, kind='cloth', color=None, seed=0, lift=.5, wrinkle=1.0, normal=(0.0, 0.0, 1.0),
         name=None, collection=None):
    """A strip of tape from a to b (world): a mend, a label, a cable held down. kind 'cloth' (duct or gaffer tape:
    torn ends, the scrim showing), 'aluminium' (bright, crinkled, cut ends), 'electrical' (19 mm, shiny). It
    lies on the surfaces of `onto` (objects; it is dropped onto them against `normal`, so it follows a step or a
    cable under it), with wrinkles across it and the far end come off and curled up by `lift` (0 = stuck down).
    Returns the object (a thin solid with a UV map in metres)."""
    from mathutils import Vector
    rnd = random.Random(seed * 131 + 7)
    if width is None:
        width = .019 if kind == 'electrical' else .048
    a, b, n0 = Vector(a), Vector(b), Vector(normal).normalized()
    along = b - a
    L = along.length
    along.normalize()
    side = n0.cross(along).normalized()
    n0 = along.cross(side).normalized()
    thick = {'cloth': 3e-4, 'aluminium': 1.2e-4, 'electrical': 1.8e-4}[kind]
    nu, nv = max(8, int(L / .003)), max(6, int(width / .004))
    cast = _caster(onto)
    ridges = [(rnd.uniform(.05, .95) * L, rnd.uniform(-.6, .6), rnd.uniform(.0003, .001) * wrinkle, rnd.uniform(.002, .006))
              for _ in range(int(L / .03) + 1)]
    rag = 0.0025 if kind == 'cloth' else 0.0002                 # cloth tape is torn, the others are cut
    ends = [[rnd.uniform(-rag, rag) for j in range(nv + 1)] for _ in range(2)]
    skew = [rnd.uniform(-.004, .004), rnd.uniform(-.004, .004)]
    lift_len, corner = lift * width, rnd.choice((-1.0, 1.0))
    verts, uvs = [], []
    for i in range(nu + 1):
        for j in range(nv + 1):
            t, s = i / nu, j / nv - .5
            e0, e1 = ends[0][j] + skew[0] * s, ends[1][j] + skew[1] * s
            x = e0 + t * (L - e0 + e1)
            p, nrm = a + along * x + side * (s * width), n0
            if cast is not None:
                hit = cast(p, -n0)
                if hit is not None:
                    p, nrm = hit
            h = thick * .5 + sum(amp * math.exp(-((x - xc + tilt * s * width) / wd) ** 2) for xc, tilt, amp, wd in ridges)
            left = L + e1 - x
            if lift_len > 0 and left < lift_len:                # the end has come off and curls up, one corner first
                q = 1.0 - left / lift_len
                h += lift_len * .35 * q * q * (1.0 + .8 * s * corner)
            verts.append(p + nrm * h)
            uvs.append((x, (s + .5) * width))
    _missed(cast, name or 'tape')
    ob = _mesh(name or '%s_tape' % PREFIX, verts, _grid(nu, nv), _repair_material('tape_' + kind, color), collection, uvs)
    so = ob.modifiers.new('thickness', 'SOLIDIFY')
    so.thickness, so.offset = thick, 0.0
    return ob


def tape_wrap(center, axis, radius, width=.019, turns=1.3, pitch=0.0, kind='electrical', color=None, seed=0, lift=.4,
              name=None, collection=None):
    """Tape wound round a tube, a cable or a bundle: center (world, on the axis), axis, radius of what it is wound
    on. turns: how often round (each turn lies on the last); pitch: metres along the axis per turn (0: a band;
    0.6 x width: a spiral bandage). The last bit of the tail stands off by `lift`. Returns the object."""
    from mathutils import Vector
    rnd = random.Random(seed * 137 + 5)
    c, ax = Vector(center), Vector(axis).normalized()
    e1 = ax.orthogonal().normalized()
    e2 = ax.cross(e1)
    thick = {'cloth': 3e-4, 'aluminium': 1.2e-4, 'electrical': 1.8e-4}[kind]
    nu, nv = max(12, int(turns * 56)), 6
    start, wob = rnd.uniform(0, 6.283), _wobble(rnd)
    verts, uvs = [], []
    for i in range(nu + 1):
        t = i / nu
        th = start + 6.283 * turns * t
        r = radius + thick * (.5 + t * turns) + abs(wob(t)) * thick * .6
        tail = max(0.0, (t - (1.0 - .07 / max(turns, .1))) / (.07 / max(turns, .1)))
        r += lift * width * .25 * tail * tail
        for j in range(nv + 1):
            s = j / nv - .5
            z = s * width + pitch * turns * t + wob(t + .37) * width * .03
            verts.append(c + ax * z + (e1 * math.cos(th) + e2 * math.sin(th)) * r)
            uvs.append((th * radius, (s + .5) * width))
    ob = _mesh(name or '%s_tape_wrap' % PREFIX, verts, _grid(nu, nv), _repair_material('tape_' + kind, color), collection, uvs)
    so = ob.modifiers.new('thickness', 'SOLIDIFY')
    so.thickness, so.offset = thick, 0.0
    return ob


def witness(center, direction, onto=None, length=.03, width=.003, color=None, seed=0, normal=(0.0, 0.0, 1.0), name=None, collection=None):
    """A paint-pen witness mark: the line a fitter draws across a nut and on to the part beside it, so that a nut
    that has turned shows. center (world, on the nut), direction of the stroke, onto: the nut and the part (the
    line is dropped onto them against `normal` and so runs over the nut, down its side and on). Uneven in width
    as a pen stroke is, a little thicker where the pen started. Returns the object."""
    from mathutils import Vector
    rnd = random.Random(seed * 139 + 3)
    c, n0 = Vector(center), Vector(normal).normalized()
    d = Vector(direction)
    d = (d - n0 * d.dot(n0)).normalized()
    side = n0.cross(d)
    cast, wob, wander = _caster(onto), _wobble(rnd), _wobble(rnd)
    nu, nv = max(12, int(length / .0006)), 4
    verts = []
    for i in range(nu + 1):
        t = i / nu
        w = width * (.8 + .3 * wob(t) + .5 * math.exp(-(t / .08) ** 2)) * min(1.0, math.sqrt(max(0.0, min(t, 1 - t)) * 14))
        for j in range(nv + 1):
            s = j / nv - .5
            p, nrm = c + d * ((t - .5) * length) + side * (s * w + wander(t) * width * .25), n0
            if cast is not None:
                hit = cast(p, -n0)
                if hit is not None:
                    p, nrm = hit[0], (hit[1] + n0).normalized()
            verts.append(p + nrm * (6e-5 + 1.2e-4 * (1.0 - (2 * s) ** 2)))
    _missed(cast, name or 'witness')
    ob = _mesh(name or '%s_witness' % PREFIX, verts, _grid(nu, nv), _repair_material('paintpen', color), collection)
    so = ob.modifiers.new('thickness', 'SOLIDIFY')
    so.thickness, so.offset = 1e-4, -1.0
    return ob


def sealant(points, onto=None, bead_mm=6.0, color=None, seed=0, normal=(0.0, 0.0, 1.0), name=None, collection=None):
    """Sealant: a bead along the points (world), uneven as a hand lays it, lying on the surfaces of `onto`; one
    point gives a dab. Returns the object."""
    from mathutils import Vector
    rnd = random.Random(seed * 149 + 11)
    n0, r0, cast = Vector(normal).normalized(), bead_mm / 2000.0, _caster(onto)
    pts = [Vector(p) for p in points]
    if len(pts) == 1:                                            # a dab: drawn out a little, as the nozzle left it
        pts = [pts[0], pts[0] + n0.orthogonal().normalized() * r0 * 1.5]
    path = []
    for p, q in zip(pts[:-1], pts[1:]):
        k = max(1, int((q - p).length / (r0 * .6)))
        path += [p.lerp(q, i / k) for i in range(k)]
    path.append(pts[-1])
    wob, seg, verts = _wobble(rnd), 10, []
    for i, p in enumerate(path):
        t = i / max(1, len(path) - 1)
        tang = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        nrm = n0
        if cast is not None:
            hit = cast(p, -n0)
            if hit is not None:
                p, nrm = hit
        side = nrm.cross(tang).normalized()
        # the width drifts over a hand's breadth: a wobble every centimetre reads as a string of beads
        r = r0 * (.9 + .2 * wob(t * max(1.0, len(path) / 60.0))) * min(1.0, .35 + 3.0 * min(i, len(path) - 1 - i) / 3.0)
        for k in range(seg):
            a = 6.283 * k / seg
            verts.append(p + side * (math.cos(a) * r * 1.15) + nrm * (max(-.15, math.sin(a)) * r * .7 + r * .1))
    faces = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(path) - 1) for k in range(seg)]
    faces += [tuple(range(seg))[::-1], tuple((len(path) - 1) * seg + k for k in range(seg))]
    _missed(cast, name or 'sealant')
    ob = _mesh(name or '%s_sealant' % PREFIX, verts, faces, _repair_material('sealant', color), collection)
    sub = ob.modifiers.new('smooth', 'SUBSURF')
    sub.levels = sub.render_levels = 1
    return ob


def tie(center, axis, radius, width=.0036, stub=.004, color=None, seed=0, name=None, collection=None):
    """A cable tie round a bundle, cut short as a fitter leaves it: a band round `axis` at `radius` (world), its
    head, and `stub` metres of tail cut on the slant. Returns the object."""
    from mathutils import Vector
    rnd = random.Random(seed * 151 + 13)
    c, ax = Vector(center), Vector(axis).normalized()
    e1 = ax.orthogonal().normalized()
    e2, th0, t, n = ax.cross(e1), rnd.uniform(0, 6.283), .0011, 28
    verts, faces = [], []
    ring = lambda th, r, z: c + ax * z + (e1 * math.cos(th) + e2 * math.sin(th)) * r     # noqa: E731
    for i in range(n):
        th = th0 + 6.283 * i / n
        verts += [ring(th, radius, -width / 2), ring(th, radius + t, -width / 2), ring(th, radius + t, width / 2), ring(th, radius, width / 2)]
        j = (i + 1) % n
        faces += [(4 * i + q, 4 * j + q, 4 * j + (q + 1) % 4, 4 * i + (q + 1) % 4) for q in range(4)]

    def box(o, x, y, z, hx, hy, hz, slant=0.0):
        base = len(verts)
        for sx, sy, sz in ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)):
            verts.append(o + x * (sx * hx + (slant * sz if sx > 0 else 0.0)) + y * (sy * hy) + z * (sz * hz))
        faces.extend(tuple(base + k for k in f) for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)))
    out, tang = e1 * math.cos(th0) + e2 * math.sin(th0), -e1 * math.sin(th0) + e2 * math.cos(th0)
    head = c + out * (radius + .0024)
    box(head, tang, ax, out, .0028, width / 2 + .0006, .0022)                           # the head
    box(head + tang * (.0028 + stub / 2) + out * .0006, tang, ax, out, stub / 2, width / 2, t / 2, slant=rnd.uniform(.0008, .002))
    return _mesh(name or '%s_tie' % PREFIX, verts, faces, _repair_material('tie', color), collection, smooth=False)


def _give(ob, mat, slot=None):
    """A material for THIS object only, also when linked duplicates share its mesh: the slot is made the object's
    own; a first slot is added to a mesh of its own."""
    if slot is None:
        if ob.data.users > 1:
            ob.data = ob.data.copy()
        ob.data.materials.append(mat)
    else:
        if slot.link == 'DATA' and ob.data.users > 1:
            slot.link = 'OBJECT'
        slot.material = mat


def newer(objects, keep=.15, tint=.06, seed=0):
    """A newer part among older ones: every object given gets its own copy of its materials with the age turned
    down to `keep` of what it was (0 = as new), no fading, and the slightly different shade and gloss of
    another batch (tint = half-range of the shade). Returns the new materials."""
    rnd, out = random.Random(seed * 157 + 17), []
    for ob in _objects(objects):
        for slot in ob.material_slots:
            m = slot.material
            if m is None or not m.use_nodes or craft.principled(m) is None:
                continue
            c = m.copy()
            c.name = m.name + '_newer'
            for n in c.node_tree.nodes:
                if _is_layer(n):
                    n.inputs['Amount'].default_value *= keep
            remove(c, 'fade')
            p, B = craft.principled(c), _B(c.node_tree)
            k = 1.0 + rnd.uniform(-tint, tint)
            sock = _insert_point(p, 'Base Color', -1)                                    # under every effect
            src = sock.links[0].from_socket if sock.is_linked else tuple(sock.default_value)[:3]
            B.put(sock, B.mix(1.0, src, (k, k * (1.0 + rnd.uniform(-tint, tint) * .3), k), 'MULTIPLY'))
            _give(ob, c, slot)
            out.append(c)
    return out


def mismatch(objects, share=.2, seed=0, finishes=('zinc', 'black', 'brushed', 'bare')):
    """Fasteners that do not match: a share of the given objects (screws, bolts, rivets: whatever was replaced
    over the years) gets another finish of steel in its first material slot. Returns the objects it changed."""
    rnd, out = random.Random(seed * 163 + 19), []
    for ob in _objects(objects):
        if rnd.random() >= share or getattr(ob, 'data', None) is None or not hasattr(ob.data, 'materials'):
            continue
        f = rnd.choice(finishes)
        name = '%s_fastener_%s' % (PREFIX, f)
        mat = bpy.data.materials.get(name) or material('steel', name, finish=f)
        _give(ob, mat, ob.material_slots[0] if len(ob.material_slots) else None)
        out.append(ob)
    return out


# ------------------------------------------------------------------ clear things
def _named(B, name, what):
    """An input left open for another package: a Math node (0 + 0) of a fixed name; link a mask into its first socket."""
    n = B.new('ShaderNodeMath', operation='ADD')
    n.name, n.label = name, what
    n.inputs[0].default_value = n.inputs[1].default_value = 0.0
    return n.outputs[0]


def _prints(B, C, where, amount):
    """Finger marks: an oval of ridges 0.45 mm apart that bend round a point below its middle, never whole, in one
    place in a few of those that `where` says are handled."""
    fv = B.voronoi(C['UVs'], 1.0 / .03, 'F1', '2D', rand=.5)
    fr, fg, _ = B.sep(fv.outputs['Color'])
    lx, ly, _ = B.sep(B.vm('SUBTRACT', C['UVs'], fv.outputs['Position']))
    fc, fs = B.one('COSINE', B.mul(fg, 6.283)), B.one('SINE', B.mul(fg, 6.283))
    qx, qy = B.add(B.mul(fc, lx), B.mul(fs, ly)), B.sub(B.mul(fc, ly), B.mul(fs, lx))
    oval = B.one('SQRT', B.add(B.mul(qx, qx, 2.0), B.mul(qy, qy)))
    qy2 = B.add(qy, .005)
    core = B.add(B.one('SQRT', B.add(B.mul(qx, qx), B.mul(qy2, qy2))), B.mul(B.noise(C['UVs'], 1.0 / .006, 1.0), .0012))
    ridge = B.lin(B.one('SINE', B.mul(core, 6.283 / .00045)), .5, .5)
    part = B.ramp(B.noise(C['UVs'], 1.0 / .004, 2.0), .35, .6)
    return B.mul(B.ramp(oval, .0075, .0045), B.lin(ridge, .75, .25), part, B.m('LESS_THAN', fr, B.mul(where, amount * .45)), .6)


def clear(pane, kind='glass', age=.3, seed=0, inside=None, sweeps=(), handled=None, tint_band=0.0, frit=0.0, cracks=(),
          thin=None, name=None, **amounts):
    """A pane that is seen through: a window, a screen, a visor, a guard, a gauge glass. It is never clean. Makes
    the material, gives it to `pane` (a mesh object; None: only the material) and returns it.

    kind       'glass' or 'plastic' (acrylic, polycarbonate: scratches several times as much, yellows, bends
               the reflections a little)
    age        0..1: how long since it was new and how it was kept; sets the amounts below, each of which can be
               given by itself (0..1): scratches (fine wipe scratches that light up in a streak through a bright
               source and are invisible otherwise, and single scratches one can see), haze (the film inside that
               glows towards the light and greys the view), smears (finger marks and moved grease where it is
               handled), dust (a veil, specks, more along the lower edge), rings (dried drops), chips (pits
               that glint), yellow, film (what the weather leaves on the outer face: thick and streaked where
               nothing wipes it, drawn into arcs where a blade does, a line of it along the end of the blade's
               reach). mist is not age but the hour: 0..1, breath on the inner face of a cold pane, an even
               veil that lifts the blacks and keeps large shapes, growing in from the lower corners and the
               edges; a hand that wiped it (`handled`) leaves a smeary window
    inside     a point or an object on the inner side (default: the scene's camera): tells which face of a solid
               pane is the outer one
    sweeps     what wipes the outer face: [dict(pivot=(x, y, z) or an object, reach=(near, far), angles=(from,
               to))]: in that field the scratches lie on arcs round the pivot and the pane is cleaner; outside
               it keeps its film. angles (optional; without them the field is the whole ring): the two ends of
               the blade's stroke in degrees, counted in the pane's plane from its level axis towards its top
    handled    places where it is touched (a list as for touch()); default: a hand's breadth along its edges
    tint_band  share of the height, from the top, with a shade band (0 = none)
    frit       width in metres of the black printed border of a bonded pane, with its fading dots (0 = none)
    cracks     lines through the pane, each a list of world points: they catch the light
    thin       True for a pane that is ONE sheet of faces: light goes straight through and the pane mirrors by
               the angle as a sheet with two faces does (a refracting material on a single sheet would bend the
               whole view). False for a solid with two faces: real refraction, shadows that let light through,
               a green edge. Default: by the pane's thickness.

    The scratches are a real scattering lobe drawn out across their direction, not a texture: with the sun or a
    lamp behind the pane they make the streak a wiped pane shows (through the light and, on arcs, through the
    pivot of the blade), and under a grey sky nothing. Checked on renders, see the card.

    A pane against a dark inside mirrors what lies in front of it (a console top, a hand, a lamp). The renderer
    does that by itself with this material. To keep it: do not give the pane a Transparent BSDF or alpha instead;
    leave its `visible_glossy` on and glossy bounces at 2 or more; light what lies in front of it (it is the lit
    top of the console that is mirrored, a black one mirrors as nothing); and do not hide that thing from
    glossy rays to save noise.

    For kit/wet.py (drops and running water lie on the OUTER face): the material has two open inputs, Math nodes
    named `WEAR_IN_wet` (0..1 where water covers the outer face: fine scratches and dried rings are filled and
    do not show, the film goes into the water) and `WEAR_IN_swept` (0..1 where a blade has just cleaned it:
    outer dust and film are gone). Set the node's first socket (wet_state() does, and keys it) or link a mask
    into it. What is on the inner face stays."""
    from mathutils import Vector
    if kind not in ('glass', 'plastic', 'clearplastic'):
        raise ValueError("kind must be 'glass' or 'plastic'")
    plastic = kind != 'glass'
    bpy.context.view_layer.update()             # the pane may have been made or moved a line earlier
    a = dict(scratches=.5 * age, haze=.7 * age, smears=.8 * age, dust=.6 * age, rings=.5 * age, chips=.4 * age, yellow=0.0,
             film=.6 * age, mist=0.0)
    if plastic:
        a = dict(scratches=min(1.0, 1.6 * age), haze=age, smears=.8 * age, dust=.7 * age, rings=.4 * age, chips=0.0, yellow=.8 * age,
                 film=.4 * age, mist=0.0)
    unknown = set(amounts) - set(a)
    if unknown:
        raise ValueError('clear() has no amount %s; it has: %s' % (', '.join(sorted(unknown)), ', '.join(sorted(a))))
    a.update(amounts)
    mat = bpy.data.materials.new(name or '%s_%s' % (PREFIX, 'clearplastic' if plastic else 'glass'))
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    B = _B(nt)
    out = B.new('ShaderNodeOutputMaterial')
    C, geo = _surface(B, 'box', seed=seed), B.geo()
    # ---- the pane's own measures: its edges, which way is up, which side is in
    point, _ = _frame(pane)
    edge_d = tf = c_in = None
    k = 2
    if pane is not None:
        sc, m3 = pane.matrix_world.to_scale(), pane.matrix_world.to_3x3()
        bb = [Vector(c) for c in pane.bound_box]
        lo = [min(v[i] for v in bb) * sc[i] for i in range(3)]
        hi = [max(v[i] for v in bb) * sc[i] for i in range(3)]
        ext = [hi[i] - lo[i] for i in range(3)]
        k = ext.index(min(ext))
        ij = [i for i in range(3) if i != k]
        iu = max(ij, key=lambda i: abs(m3.col[i].normalized().z))
        if thin is None:
            thin = ext[k] < 5e-4
        px = B.sep(C['P'])
        for i in ij:
            d = B.m('MINIMUM', B.sub(px[i], lo[i]), B.sub(hi[i], px[i]))
            edge_d = d if edge_d is None else B.m('MINIMUM', edge_d, d)
        tf = B.m('DIVIDE', B.sub(px[iu], lo[iu]), max(ext[iu], 1e-6))
        if m3.col[iu].z < 0:
            tf = B.inv(tf)
        if inside is None and bpy.context.scene.camera is not None:
            inside = bpy.context.scene.camera
        if inside is not None:
            c_in = point(inside.matrix_world.translation if isinstance(inside, bpy.types.Object) else inside)
    elif thin is None:
        thin = True
    across = tuple(1.0 if i == k else 0.0 for i in range(3))          # the pane's own axis through its thickness
    nb, nm, nf = B.noise(C['Ps'], 6.0, 3.0), B.noise(C['Ps'], 40.0, 3.0), B.noise(C['Ps'], 500.0, 2.0)
    # ---- which face: on a solid pane the outer dirt is on the outer face and the film on the inner one
    og = ig = 1.0
    if not thin:
        if c_in is not None:
            real = B.vt(B.vm('SCALE', geo.outputs['True Normal'], scale=B.lin(geo.outputs['Backfacing'], -2.0, 1.0)), 'NORMAL', 'WORLD', 'OBJECT')
            og = B.m('GREATER_THAN', B.vm('DOT_PRODUCT', real, B.vm('SUBTRACT', C['P'], tuple(c_in))), 0.0)
        else:
            og = geo.outputs['Backfacing']
        ig = B.inv(og)
    wet_in, swept_in = _named(B, PREFIX + '_IN_wet', 'wear input: water on the outer face'), _named(B, PREFIX + '_IN_swept', 'wear input: just swept')
    wet1 = B.m('MULTIPLY', wet_in, 1.0, clamp=True)
    dry = B.inv(wet1)                                                  # water fills the fine scratches: none of their glow is left
    # a blade that has just passed: what lay on the outer face is gone (the inner face keeps its own). This is not
    # `swept` below, the place where blades go year in year out, which is where the pane is scratched.
    clean = B.mul(B.m('MULTIPLY', swept_in, 1.0, clamp=True), og)
    dirty = B.inv(clean)
    out_keep = B.inv(B.mul(clean, .3)) if thin else dirty             # one sheet is both faces: 0.7 of its film is inside
    # ---- where it is handled, where it is swept
    if handled and pane is not None:
        hz = B.mul(_spot_mask(B, _ref_P(B, pane), _spots(handled, .08), point), B.lin(nm, .8, .6))
    elif edge_d is not None:
        hz = B.mul(B.ramp(edge_d, .16, .03), B.ramp(nb, .3, .65))
    else:
        hz = B.ramp(nb, .55, .75)
    swept, t_arc, drawn, rim = 0.0, None, 0.0, 0.0
    for s in (sweeps if pane is not None else ()):
        pv = s['pivot']
        q = B.vm('SUBTRACT', C['P'], tuple(point(pv.matrix_world.translation if isinstance(pv, bpy.types.Object) else pv)))
        rad = B.vm('LENGTH', q)
        r0, r1 = s['reach']
        ring = B.mul(B.ramp(rad, r0, r0 + .015), B.ramp(rad, r1, r1 - .015))
        qs = B.sep(q)
        side = [i for i in ij if i != iu][0]
        up_q = qs[iu] if m3.col[iu].z >= 0 else B.mul(qs[iu], -1.0)
        ang = B.m('ARCTAN2', up_q, qs[side])
        ends = 0.0
        if s.get('angles'):                                       # a blade turns between two angles, not all the way round
            lo_a, hi_a = sorted(math.radians(v) for v in s['angles'])
            ring = B.mul(ring, B.ramp(ang, lo_a, lo_a + .03), B.ramp(ang, hi_a, hi_a - .03))
            for a_end in (lo_a, hi_a):                            # where it turns back it leaves what it pushed, as a line
                ends = B.m('MAXIMUM', ends, B.ramp(B.mul(B.one('ABSOLUTE', B.sub(ang, a_end)), rad), .012, .002))
            ends = B.mul(ends, B.ramp(rad, r0, r0 + .015), B.ramp(rad, r1, r1 - .015), .45)
        arc = B.vm('NORMALIZE', B.vm('CROSS_PRODUCT', across, q))
        t_arc = arc if t_arc is None else B.mixv(ring, t_arc, arc)
        swept = B.m('MAXIMUM', swept, ring)
        # the film a blade does not take off it draws into bands along its arcs; the end of its reach is one line
        band = B.noise(B.comb(B.mul(rad, 55.0), B.mul(ang, 1.2), 0.0), 1.0, 2.0, .6, dims='2D')
        drawn = B.m('MAXIMUM', drawn, B.mul(ring, B.ramp(band, .42, .8)))
        outer = B.mul(B.ramp(B.one('ABSOLUTE', B.sub(rad, r1)), .010, .002), B.ramp(ang, -.2, 0.0), B.ramp(ang, 3.34, 3.14))
        if s.get('angles'):
            outer = B.mul(outer, B.ramp(ang, lo_a - .05, lo_a), B.ramp(ang, hi_a + .05, hi_a))
        broken = B.ramp(B.noise(B.comb(B.mul(rad, 9.0), B.mul(ang, 7.0), 0.0), 1.0, 2.0, .6, dims='2D'), .3, .7, .25, 1.0)
        rim = B.m('MAXIMUM', rim, B.mul(B.m('MAXIMUM', outer, ends), broken))
    # ---- the direction of the fine scratches: the way it was last wiped
    turn = B.new('ShaderNodeVectorRotate', rotation_type='AXIS_ANGLE')
    B.put(turn.inputs['Vector'], C['Tu'])
    B.put(turn.inputs['Axis'], geo.outputs['Normal'])
    B.put(turn.inputs['Angle'], B.mul(B.noise(C['Ps'], 3.5, 1.0), 6.283))
    t_hand = turn.outputs[0]
    # (the arcs are in the pane's own axes in metres: back to its own units, then to the world)
    T = t_hand if t_arc is None else B.mixv(swept, t_hand, B.vm('NORMALIZE', B.vt(B.vm('DIVIDE', t_arc, tuple(max(abs(v), 1e-9) for v in sc)))))
    # no two scratches of a wipe lie quite the same way: a hand's go 40 degrees either side of its stroke, a blade's
    # a few. Without this the lit ones are a thin curve, the contour of the direction field, which no pane shows
    fan = B.new('ShaderNodeVectorRotate', rotation_type='AXIS_ANGLE')
    B.put(fan.inputs['Vector'], T)
    B.put(fan.inputs['Axis'], geo.outputs['Normal'])
    B.put(fan.inputs['Angle'], B.mul(B.sub(B.noise(C['Ps'], 1.0 / .0005, 1.0), .5), B.mixf(swept, 2.8, .3)))
    T = fan.outputs[0]
    w_scr = B.mul(a['scratches'], B.lin(nm, .06, .02), B.add(1.0, B.mul(swept, 3.0), hz), dry, og)
    line = 0.0
    sizes = [(.06, 6e-5, .7, 1.0), (.015, 3.5e-5, .8, 2.0)] + ([(.03, 9e-5, .9, 3.0), (.1, 1.2e-4, .6, 4.0)] if plastic else [])
    for cell, width, dens, sd in (sizes if a['scratches'] > 0 else ()):
        mk = B.group(_marks_group(), Vector=C['UVs'], Cell=cell, Length=.92, Width=width, Density=min(1.0, a['scratches'] * dens * 1.5),
                     Spread=1.0, Curve=1.0 if plastic else .5, Seed=sd)
        dx, dy, _ = B.sep(mk.outputs['Dir'])
        T = B.mixv(mk.outputs['Mask'], T, B.vm('ADD', B.vm('SCALE', C['Tu'], scale=dx), B.vm('SCALE', C['Tv'], scale=dy)))
        line = B.m('MAXIMUM', line, mk.outputs['Mask'])
    w_scr = B.m('ADD', w_scr, B.mul(line, .55, dry, og), clamp=True)
    # ---- finger marks (an oval of ridges 0.45 mm apart that bend round a point below its middle, never whole, in
    # one place in a few) and grease that a wipe only moved
    fp = _prints(B, C, hz, a['smears'])
    u, v, _ = B.sep(C['UVs'])
    st = B.noise(B.comb(B.mul(u, 2.5), B.mul(v, 22.0), 0.0), 1.0, 1.0, .5, dims='2D', distortion=.25)     # soft bands, a hand wide
    smear = B.mul(B.add(fp, B.mul(B.ramp(st, .45, .8), B.lin(hz, .7, .3), a['smears'] * .35)), ig)
    # ---- dried drops (no drop dries round, and its ring is broken), chips
    rv = B.voronoi(C['UVs'], 1.0 / .012, 'F1', '2D', rand=.5)
    rr, rg, _ = B.sep(rv.outputs['Color'])
    rd = B.add(rv.outputs['Distance'], B.mul(B.sub(B.noise(C['UVs'], 1.0 / .003, 2.0), .5), .09))
    rad_r = B.lin(B.mul(rg, rg), .16, .05)                                          # 0.6 to 2.5 mm, most of them small
    drift = B.ramp(B.noise(C['Ps'], 7.0, 2.0), .4, .65)                             # where the spray dried, not everywhere
    there = B.mul(B.m('LESS_THAN', rr, B.mul(drift, a['rings'] * .7)), dry, dirty, B.inv(B.mul(swept, .7)), og)
    rings = B.mul(B.add(B.mul(B.ramp(B.one('ABSOLUTE', B.sub(rd, rad_r)), .03, .008), B.lin(B.noise(C['UVs'], 1.0 / .0015, 1.0), .7, .1), .6),
                        B.mul(B.ramp(rd, rad_r, B.sub(rad_r, .04)), .3)), there)
    cv = B.voronoi(C['UVs'], 1.0 / .11, 'F1', '2D')
    chip = B.mul(B.ramp(cv.outputs['Distance'], .016, .006), B.m('LESS_THAN', B.sep(cv.outputs['Color'])[0], a['chips'] * .35), og)
    # ---- the weights of what scatters
    # what no blade reaches keeps its film, in the streaks it ran down and dried in; a blade draws what it leaves
    # into bands; the end of its reach is a line. Water on the pane takes most of it into itself.
    old_film = 0.0
    if sweeps and pane is not None and a['film'] > 0:
        ran = B.noise(B.comb(B.mul(px[side], 55.0), B.mul(px[iu], 3.0), 0.0), 1.0, 2.0, .6, dims='2D')
        old_film = B.mul(a['film'], B.add(B.mul(B.inv(swept), B.lin(ran, .4, .12)), B.mul(drawn, .1), B.mul(rim, .2)),
                         B.lin(wet1, -.6, 1.0), og, dirty)
    pits = B.lin(nf, .5, .75)                                                        # an old pane is pitted: the veil has a grain
    w_haze = B.m('ADD', B.add(B.mul(a['haze'], B.add(B.lin(nb, .06, .02), B.mul(nm, .03)), B.lin(ig, .7, .3), pits, out_keep), B.mul(smear, .35)),
                 B.add(B.mul(rings, .1), old_film), clamp=True)
    sv = B.voronoi(C['UVs'], 1.0 / .003, 'F1', '2D')
    sr, sg, _ = B.sep(sv.outputs['Color'])
    speck = B.mul(B.ramp(sv.outputs['Distance'], B.lin(sg, .1, .03), .01), B.m('LESS_THAN', sr, a['dust'] * .45))
    low = B.mul(B.ramp(tf, .15, 0.0), .1) if tf is not None else 0.0
    w_dust = B.m('ADD', B.add(B.mul(a['dust'], B.add(B.lin(nb, .035, .012), low), B.inv(B.mul(swept, og, .8))), B.mul(old_film, .5)),
                 B.mul(speck, .7), clamp=True)
    # the dust and its specks: gone behind the blade, most of it in the water when the pane is wet; one sheet keeps
    # the share that lies inside
    w_dust = B.mul(w_dust, B.inv(B.mul(clean, .8)) if thin else dirty, B.lin(B.mul(wet1, og), -.7, 1.0))
    # ---- what goes straight through, and its colour
    y = a['yellow']
    tint = (1.0, .99 - .06 * y, .97 - .3 * y) if plastic else (.985, .995, .985)
    if tint_band > 0 and tf is not None:
        tint = B.mix(B.ramp(tf, 1.0 - tint_band, 1.0 - tint_band * .45), tint, (.30, .52, .42))
    wave = B.bump(B.noise(C['Ps'], 1.0 / .05, 1.0), 2.5e-4 if plastic else 2e-5)      # a plastic sheet is never optically flat
    rough = B.m('ADD', B.mul(smear, .3), B.mul(a['haze'] * .02, out_keep), clamp=True)
    if thin:
        straight = B.new('ShaderNodeBsdfTransparent')
        B.put(straight.inputs['Color'], tint)
        mirror = B.new('ShaderNodeBsdfGlossy')
        B.put(mirror.inputs['Roughness'], rough)
        B.put(mirror.inputs['Normal'], wave)
        B.put(mirror.inputs['Color'], (1.0, 1.0, 1.0))           # the node's own grey would lose a fifth of the mirror
        cos = B.one('ABSOLUTE', B.vm('DOT_PRODUCT', geo.outputs['Normal'], geo.outputs['Incoming']))
        ior = 1.58 if plastic else 1.52
        # one face, unpolarised light, by Fresnel's own law (the short form is a quarter low at 60 degrees, the
        # angle a raked pane is looked through): g2 = n2 - 1 + c2, F = (g-c)2 / (g+c)2 x (1 + B2) / 2
        g = B.one('SQRT', B.add(B.mul(cos, cos), ior * ior - 1.0))
        gm, gp = B.sub(g, cos), B.add(g, cos)
        ra = B.m('DIVIDE', gm, gp)
        rb = B.m('DIVIDE', B.sub(B.mul(cos, gp), 1.0), B.add(B.mul(cos, gm), 1.0))
        one = B.m('MULTIPLY', B.mul(ra, ra, .5), B.add(B.mul(rb, rb), 1.0), clamp=True)
        base = B.new('ShaderNodeMixShader')
        B.put(base.inputs[0], B.m('DIVIDE', B.mul(one, 2.0), B.add(one, 1.0)))         # two faces: 2F / (1 + F)
        B.put(base.inputs[1], straight.outputs[0])
        B.put(base.inputs[2], mirror.outputs[0])
    else:
        body = B.new('ShaderNodeBsdfPrincipled')
        _set(B, body, {'Base Color': tint, 'Transmission Weight': 1.0, 'Roughness': B.mul(rough, .5), 'IOR': 1.58 if plastic else 1.52, 'Normal': wave})
        through = B.new('ShaderNodeBsdfTransparent')                                 # shadows let the light through
        B.put(through.inputs['Color'], B.mix(1.0, tint, (.92, .92, .92), 'MULTIPLY'))
        base = B.new('ShaderNodeMixShader')
        B.put(base.inputs[0], B.new('ShaderNodeLightPath').outputs['Is Shadow Ray'])
        B.put(base.inputs[1], body.outputs[0])
        B.put(base.inputs[2], through.outputs[0])

    def over(below, weight, shader):
        mx = B.new('ShaderNodeMixShader')
        B.put(mx.inputs[0], weight)
        B.put(mx.inputs[1], below)
        B.put(mx.inputs[2], shader)
        return mx.outputs[0]

    def lobe(component, ru, rv_, tangent, color=(1.0, 1.0, 1.0)):
        h = B.new('ShaderNodeBsdfHair', component=component)
        B.put(h.inputs['Color'], color)
        h.inputs['RoughnessU'].default_value, h.inputs['RoughnessV'].default_value = ru, rv_
        B.put(h.inputs['Tangent'], tangent)
        return h.outputs[0]
    # the film: a wide glow towards the light. The scratches: a streak across their direction (most of it forward,
    # a little thrown back, which is what is seen from the lit side). Dust: lit from either side. The forward
    # streak is gathered towards the source (.3 round the scratch): spread evenly round it (.85) it was as dim
    # beside the sun as far from it, and showed only against something dark.
    s = over(base.outputs[0], w_haze, lobe('Transmission', .28, .5, t_hand, (.95, .95, .93)))
    s = over(s, w_scr, over(lobe('Transmission', .03, .3, T), .15, lobe('Reflection', .03, .85, T)))
    dcol = (.55, .52, .47)
    tl, df = B.new('ShaderNodeBsdfTranslucent'), B.new('ShaderNodeBsdfDiffuse')
    B.put(tl.inputs['Color'], dcol)
    B.put(df.inputs['Color'], dcol)
    s = over(s, w_dust, over(tl.outputs[0], .5, df.outputs[0]))
    if a['mist'] > 0 and edge_d is not None:
        # breath on the cold inner face: it grows in from the edges, furthest along the lower one, and a hand that
        # wiped it left a window. Droplets of a few microns: light goes on forwards in a wide cone, so blacks lift
        # and large shapes stay.
        reach_m = B.mul(B.lin(tf, -.5, 1.0), .04 + .55 * a['mist'])
        # (its border is a soft slope, not a cloud: the noise only moves it a little)
        grown = B.ramp(B.mul(edge_d, B.lin(nb, .5, .8)), reach_m, B.mul(reach_m, .2))
        wiped = B.mul(_spot_mask(B, _ref_P(B, pane), _spots(handled, .08), point), B.lin(nm, .5, .7)) if handled else 0.0
        w_mist = B.mul(grown, B.lin(nm, .1, .82), B.inv(B.m('MULTIPLY', wiped, 1.0, clamp=True)), ig, min(1.0, a['mist'] * 2.5))
        white = B.new('ShaderNodeBsdfTranslucent')
        B.put(white.inputs['Color'], (.9, .92, .93))
        s = over(s, w_mist, over(lobe('Transmission', .45, .75, t_hand, (.94, .95, .96)), .3, white.outputs[0]))
    crack = 0.0
    if cracks and pane is not None:
        # (a line through the middle of a 6 mm sheet is 3 mm from either face and showed on neither: for a solid
        # pane the points and the surface are both laid flat along the pane's thin axis before the distance is taken)
        flat = Vector((1.0, 1.0, 1.0))
        if not thin:
            flat[k] = 0.0
        P0 = B.vm('MULTIPLY', _ref_P(B, pane), tuple(flat))

        def on_plane(v):
            return point(v) * flat
        for path in cracks:
            for p0, p1 in zip(path[:-1], path[1:]):
                if (on_plane(p1) - on_plane(p0)).length < 1e-9:
                    continue
                d = B.add(_capsule(B, P0, p0, p1, on_plane), B.mul(B.sub(nf, .5), 6e-4))
                seg = B.ramp(d, 3e-4, 6e-5)
                T = B.mixv(seg, T, tuple((Vector(p1) - Vector(p0)).normalized()))
                crack = B.m('MAXIMUM', crack, seg)
    if (cracks and pane is not None) or a['chips'] > 0:
        # a crack and a pit are faces inside the glass: they mirror whatever is bright, from most directions
        glint = B.new('ShaderNodeBsdfGlossy')
        glint.inputs['Roughness'].default_value = .08
        B.put(glint.inputs['Normal'], B.bump(B.add(nf, B.mul(chip, 3.0)), 2e-4))
        s = over(s, B.m('MAXIMUM', B.mul(crack, .9), B.mul(chip, .85)), over(lobe('Transmission', .05, .9, T), .5, glint.outputs[0]))
    if (frit > 0 and edge_d is not None) or not thin:
        if frit > 0 and edge_d is not None:                                           # the printed border and its fading dots
            dark = B.new('ShaderNodeBsdfPrincipled')
            dv = B.voronoi(C['UV'], 1.0 / .0028, 'F1', '2D', rand=0.0)
            near = B.ramp(edge_d, frit * 1.8, frit)
            dots = B.mul(B.ramp(dv.outputs['Distance'], B.lin(near, .5, .02), B.lin(near, .42, 0.0)), B.m('GREATER_THAN', near, .02))
            _set(B, dark, {'Base Color': (.012, .012, .013, 1.0), 'Roughness': .3})
            s = over(s, B.m('MAXIMUM', B.ramp(edge_d, frit, frit * .9), dots), dark.outputs[0])
        if not thin:                                                                  # the ground edge of the sheet: green, dull
            edge = B.new('ShaderNodeBsdfPrincipled')
            _set(B, edge, {'Base Color': (.10, .28, .20, 1.0), 'Roughness': .35, 'Transmission Weight': .5})
            rim = B.ramp(B.one('ABSOLUTE', B.vm('DOT_PRODUCT', C['N'], across)), .5, .2)
            s = over(s, rim, edge.outputs[0])
    B.put(out.inputs['Surface'], s)
    mat['wear_kind'], mat['wear_class'] = 'clearplastic' if plastic else 'glass', 'clear'
    mat.diffuse_color = (.8, .9, .9, .25)
    if CHECK and too_big([mat], say=False):      # a pane is one material: asked at once, and refused before it is given
        name_ = mat.name
        bpy.data.materials.remove(mat)
        raise ValueError('wear: the pane material %r was not made: it would be too big for Cycles, which renders such a '
                         'material BLACK. Give its cracks fewer points (%d were given; a crack reads with ten), fewer '
                         'sweeps (%d), or leave out mist, frit or the tint band.'
                         % (name_, sum(len(c) for c in cracks), len(sweeps)))
    if pane is not None and hasattr(pane.data, 'materials'):
        if len(pane.material_slots):
            for slot in pane.material_slots:
                _give(pane, mat, slot)
        else:
            _give(pane, mat)
    return mat


def wet_state(pane, wet=1.0, swept=None, frame=None):
    """Tell a pane of clear() that water lies on its outer face (kit/wet.py puts the water there as geometry; this
    takes the dry dirt out from under it: the fine scratches are filled, the dried rings and the dust are in the
    water, the film is thinned). wet 0..1, the same all over the pane; swept likewise (None leaves it as it is).
    frame: key the values at that frame, so that a shot can begin dry. Returns the materials it set."""
    mats = []
    for m in ([pane] if isinstance(pane, bpy.types.Material) else [sl.material for o in _objects(pane) for sl in o.material_slots]):
        if m is not None and m.use_nodes and m.node_tree.nodes.get(PREFIX + '_IN_wet') is not None and m not in mats:
            mats.append(m)
    for m in mats:
        for name, v in ((PREFIX + '_IN_wet', wet), (PREFIX + '_IN_swept', swept)):
            if v is None:
                continue
            sock = m.node_tree.nodes[name].inputs[0]
            sock.default_value = float(v)
            if frame is not None:
                sock.keyframe_insert('default_value', frame=frame)
    return mats


def on_clear(target, age=.4, seed=0, **amounts):
    """Age for what is seen through or glows and was made elsewhere: the glass over an instrument, the lens of a
    lamp, the cover of a screen. Its material is kept, whatever it is made of: one group node (`WEAR:cover`)
    goes between the material's surface and its output and lays on it dust (a veil in drifts, thinner where a
    cloth went, and specks), prints (finger marks and the grease a wipe only moved) and scratches (fine ones
    that light up as a streak against whatever glows behind the glass or mirrors in it). age 0..1 sets the
    three; each can be given by itself. target: objects or a collection (their materials of class 'clear') or
    materials (taken as they are). A pane of clear() has all this already and is left alone. What is lit itself
    (a screen's picture, a lit dial) is never aged by this module: this is how its age shows. Returns the nodes."""
    a = dict(dust=.7 * age, prints=.6 * age, scratches=.5 * age)
    unknown = set(amounts) - set(a)
    if unknown:
        raise ValueError('on_clear() has no amount %s; it has: %s' % (', '.join(sorted(unknown)), ', '.join(sorted(a))))
    a.update(amounts)
    mats = []

    def take(m, asked):
        if m is not None and m.use_nodes and m not in mats and m.get('wear_kind') not in ('glass', 'clearplastic') and \
                (asked or (_cls(m) == 'clear' and not _lit(m))):       # never the picture itself, whatever it is called
            mats.append(m)
    for x in (target if isinstance(target, (list, tuple, set)) else [target]):
        if isinstance(x, bpy.types.Material):
            take(x, True)
        else:
            for o in _objects(x):
                for sl in o.material_slots:
                    take(sl.material, False)

    def build(B, i):
        C, geo = _surface(B), B.geo()
        shift = B.vm('SCALE', (13.7, 7.3, 3.1), scale=_phase(B, i['Seed'], seed))
        C['Ps'], C['UVs'] = B.vm('ADD', C['Pr'], shift), B.vm('ADD', C['UV'], shift)
        amt = B.mul(i['Amount'], i['Mask'])
        nb, nm = B.noise(C['Ps'], 9.0, 3.0), B.noise(C['Ps'], 70.0, 3.0)
        u, v, _ = B.sep(C['UVs'])

        def over(below, weight, shader):
            mx = B.new('ShaderNodeMixShader')
            B.put(mx.inputs[0], weight)
            B.put(mx.inputs[1], below)
            B.put(mx.inputs[2], shader)
            return mx.outputs[0]

        def lobe(component, ru, rv_, tangent, color=(1.0, 1.0, 1.0)):
            h = B.new('ShaderNodeBsdfHair', component=component)
            B.put(h.inputs['Color'], color)
            h.inputs['RoughnessU'].default_value, h.inputs['RoughnessV'].default_value = ru, rv_
            B.put(h.inputs['Tangent'], tangent)
            return h.outputs[0]
        s = i['Shader']
        if a['prints'] > 0:                                      # grease: a duller mirror, and a glow round what is lit behind it
            fp = _prints(B, C, B.ramp(nb, .3, .6), min(1.0, a['prints'] * 1.6))
            st = B.noise(B.comb(B.mul(u, 5.0), B.mul(v, 45.0), 0.0), 1.0, 1.0, .5, dims='2D')
            grease = B.m('ADD', fp, B.mul(B.ramp(st, .5, .8), a['prints'] * .3), clamp=True)
            dull = B.new('ShaderNodeBsdfGlossy')
            dull.inputs['Roughness'].default_value = .3
            s = over(s, B.mul(grease, amt, .5), over(lobe('Transmission', .3, .5, C['Tu'], (.95, .95, .93)), .4, dull.outputs[0]))
        if a['dust'] > 0:
            stroke = B.noise(B.comb(B.mul(u, 4.0), B.mul(v, 30.0), 0.0), 1.0, 0.0, .5, dims='2D')
            sv = B.voronoi(C['UVs'], 1.0 / .0016, 'F1', '2D')
            sr, sg, _ = B.sep(sv.outputs['Color'])
            speck = B.mul(B.ramp(sv.outputs['Distance'], B.lin(sg, .2, .06), .02), B.m('LESS_THAN', sr, a['dust'] * .5))
            w = B.m('ADD', B.mul(a['dust'], B.lin(nb, .14, .03), B.inv(B.mul(B.ramp(stroke, .45, .62), .8))), B.mul(speck, .8), clamp=True)
            tl, df = B.new('ShaderNodeBsdfTranslucent'), B.new('ShaderNodeBsdfDiffuse')
            B.put(tl.inputs['Color'], (.55, .52, .47))
            B.put(df.inputs['Color'], (.55, .52, .47))
            s = over(s, B.mul(w, amt), over(tl.outputs[0], .5, df.outputs[0]))
        if a['scratches'] > 0:                                   # each wipe has its own way; no two scratches of it lie quite alike
            turn = B.new('ShaderNodeVectorRotate', rotation_type='AXIS_ANGLE')
            B.put(turn.inputs['Vector'], C['Tu'])
            B.put(turn.inputs['Axis'], geo.outputs['Normal'])
            B.put(turn.inputs['Angle'], B.mul(B.noise(C['Ps'], 8.0, 1.0), 6.283))
            fan = B.new('ShaderNodeVectorRotate', rotation_type='AXIS_ANGLE')
            B.put(fan.inputs['Vector'], turn.outputs[0])
            B.put(fan.inputs['Axis'], geo.outputs['Normal'])
            B.put(fan.inputs['Angle'], B.mul(B.sub(B.noise(C['Ps'], 2000.0, 1.0), .5), 2.8))
            mk = B.group(_marks_group(), Vector=C['UVs'], Cell=.02, Length=.92, Width=5e-5, Density=min(1.0, a['scratches'] * 1.2),
                         Spread=1.0, Curve=.6, Seed=3.0)
            dx, dy, _ = B.sep(mk.outputs['Dir'])
            T = B.mixv(mk.outputs['Mask'], fan.outputs[0], B.vm('ADD', B.vm('SCALE', C['Tu'], scale=dx), B.vm('SCALE', C['Tv'], scale=dy)))
            w = B.m('ADD', B.mul(a['scratches'], B.lin(nm, .1, .03)), B.mul(mk.outputs['Mask'], .5), clamp=True)
            s = over(s, B.mul(w, amt), over(lobe('Transmission', .03, .3, T), .2, lobe('Reflection', .03, .85, T)))
        return {'Shader': s}
    out = []
    for mat in mats:
        nt = mat.node_tree
        if max(a.values()) <= 0:                                 # nought leaves what is there (remove() takes it off)
            continue
        for n in [n for n in nt.nodes if _is_layer(n, 'cover')]:
            _take_out(nt, n)
        outn = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
        if outn is None or not outn.inputs['Surface'].is_linked:
            continue
        src = outn.inputs['Surface'].links[0].from_socket
        ng = _fill(bpy.data.node_groups.new(PREFIX + '_cover', 'ShaderNodeTree'),
                   [('Amount', 'F', 1.0), ('Mask', 'F', 1.0), ('Seed', 'F', float(seed)), ('Shader', 'S', None)], [('Shader', 'S')], build)
        node = nt.nodes.new('ShaderNodeGroup')
        node.node_tree = ng
        node.name, node.label = PREFIX + ':cover', 'wear: on a glass'
        node['wear_rank'] = _RANK['cover']
        node.location = (outn.location.x - 220, outn.location.y)
        nt.links.new(src, node.inputs['Shader'])
        nt.links.new(node.outputs['Shader'], outn.inputs['Surface'])
        if CHECK and too_big([mat], say=False):
            _take_out(nt, node)
            raise ValueError('wear: the cover was taken off material %r again: with it the material would be too big for '
                             'Cycles, which renders such a material BLACK. Set one of dust, prints, scratches to 0.' % mat.name)
        out.append(node)
    return out


_SEEN = {'named': False}                        # Cycles named a material that is too big, in this process (too_big)


def too_big(materials=None, say=True):
    """The names of the materials that will render BLACK because they are too big for Cycles. Cycles compiles a
    material into a stack of 255 values; one that does not fit is dropped without an error (the only sign is
    the log line `out of SVM stack space`), and the count cannot be had from Python. So this lets Cycles do the
    counting: it renders a few pixels of a scene of its own that holds one flat tile of each material (on the
    CPU, nothing is written, the scene is taken away again) and reads what Cycles says meanwhile. Among the
    tiles lies one that is too big on purpose: if Cycles does not name that one, its message has changed and
    the answer would be worth nothing, so the call raises RuntimeError instead of saying "none".
    The one that is too big on purpose is asked about once in a process (5.8 s on two threads); after that a
    call for one material took 0.2 s.
    materials: a list (default: every material of the file that is in use). say=False: without the printed
    lines. Call it after the last effect is on, before the file is saved; for each name take an effect off
    (remove(mat, 'runs')), give the thing two materials, or lower the material's own detail (layers= of
    'glassfibre'). With CHECK on (the default) the effects, clear() and on_clear() ask this themselves where a
    material may have grown too big, and refuse; kit/shotcheck.py asks it for the file a shot is locked from."""
    import re
    import tempfile
    asked = [m for m in (materials if materials is not None else bpy.data.materials)
             if m is not None and m.use_nodes and (materials is not None or m.users > 0)]
    if not asked:
        return []
    # What is asked about is a copy of each: without its keys, with every effect switched on and with water half
    # on a pane. Cycles folds away what is multiplied by nought, so a material whose amount is keyed from 0, or a
    # pane that is dry (or all wet) now, fits at this frame and goes black later in the shot.
    mats, back = [], {}
    for m in asked:
        c = m.copy()
        c.animation_data_clear()
        if c.node_tree.animation_data is not None:
            c.node_tree.animation_data_clear()
        for n in c.node_tree.nodes:
            if _is_layer(n) and 'Amount' in n.inputs and not n.inputs['Amount'].is_linked and n.inputs['Amount'].default_value <= 0:
                n.inputs['Amount'].default_value = .5
            if n.name in (PREFIX + '_IN_wet', PREFIX + '_IN_swept') and len(n.inputs) and not n.inputs[0].is_linked:
                n.inputs[0].default_value = .5
        mats.append(c)
        back[c.name] = m.name
    # the one that cannot fit: 300 textures that are all needed twice, so that all of them wait at once. Once
    # Cycles has named it in this process its message is known, and later calls go without it (it costs time)
    probe = None
    if not _SEEN['named']:
        probe = bpy.data.materials.new(PREFIX + '_check_probe')
        probe.use_nodes = True
        B, total = _B(probe.node_tree), 0.0
        tex = [B.noise(B.geo().outputs['Position'], 1.0 + k, 0.0) for k in range(300)]
        for t in tex:
            total = B.add(total, t)
        for t in tex:
            total = B.add(total, B.mul(total, t))
        B.put(craft.principled(probe).inputs['Roughness'], total)
    every = mats + ([probe] if probe is not None else [])
    cols = int(math.ceil(math.sqrt(len(every))))
    verts, faces = [], []
    for k in range(len(every)):
        x, y = k % cols, k // cols
        verts += [(x, y, 0.0), (x + 1.0, y, 0.0), (x + 1.0, y + 1.0, 0.0), (x, y + 1.0, 0.0)]
        faces.append((4 * k, 4 * k + 1, 4 * k + 2, 4 * k + 3))
    me = bpy.data.meshes.new(PREFIX + '_check')
    me.from_pydata(verts, [], faces)
    for m in every:
        me.materials.append(m)
    for k, poly in enumerate(me.polygons):
        poly.material_index = k
    ob = bpy.data.objects.new(PREFIX + '_check', me)
    cam_d = bpy.data.cameras.new(PREFIX + '_check')
    cam_d.type, cam_d.ortho_scale = 'ORTHO', float(cols)
    cam = bpy.data.objects.new(PREFIX + '_check_cam', cam_d)
    cam.location = (cols / 2.0, cols / 2.0, 5.0)
    world = bpy.data.worlds.new(PREFIX + '_check')
    sc = bpy.data.scenes.new(PREFIX + '_check')
    sc.collection.objects.link(ob)
    sc.collection.objects.link(cam)
    sc.camera, sc.world = cam, world
    sc.render.engine = 'CYCLES'
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.use_adaptive_sampling = 'CPU', 1, False, False
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = cols * 4, cols * 4, 100
    sc.render.use_compositing = sc.render.use_sequencer = False
    said = ''

    def flush():                                # Python's streams and the C library's (Cycles writes there)
        sys.stdout.flush()
        sys.stderr.flush()
        try:
            import ctypes
            ctypes.CDLL(None).fflush(None)
        except Exception:
            pass
    try:
        # what Cycles prints goes to the process's own output, not through Python: catch it there
        flush()
        keep, tf = (os.dup(1), os.dup(2)), tempfile.TemporaryFile()
        os.dup2(tf.fileno(), 1)
        os.dup2(tf.fileno(), 2)
        try:
            bpy.ops.render.render(write_still=False, scene=sc.name)
        finally:
            flush()
            os.dup2(keep[0], 1)
            os.dup2(keep[1], 2)
            for f in keep:
                os.close(f)
            tf.seek(0)
            said = tf.read().decode('utf-8', 'replace')
            tf.close()
    finally:
        bpy.data.scenes.remove(sc)
        bpy.data.objects.remove(ob)
        bpy.data.objects.remove(cam)
        bpy.data.meshes.remove(me)
        bpy.data.cameras.remove(cam_d)
        bpy.data.worlds.remove(world)
        if probe is not None:
            bpy.data.materials.remove(probe)
        names = [c.name for c in mats]
        for c in mats:
            bpy.data.materials.remove(c)
    named = set(re.findall(r'out of SVM stack space, shader "([^"]*)" too big', said))
    if probe is not None:
        if PREFIX + '_check_probe' not in named:
            raise RuntimeError('wear.too_big cannot tell: Cycles did not report a material that is too big on purpose '
                               '(its message may have changed). Look for "stack space" in the render log yourself.')
        _SEEN['named'] = True
    black = [back[n] for n in names if n in named]
    for name in (black if say else ()):
        _warn('wear: material %r is too big for Cycles and renders black: take an effect off it' % name, flush=True)
    return black
