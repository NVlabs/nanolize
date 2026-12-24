"""region_roadb_things.py: the loose things of ROADB and the tool that lays them on the road.

Shapes are small meshes made here (leaf, twig, cone, bark strip, tyre-lug ridge, clod, moss cushion, branch end,
leaf pile); `scatter()` puts many of them on the ground as instances (one mesh of points with a Geometry Nodes
modifier: Instance on Points, picking from a hidden collection of shapes). Nothing is copied, nothing is keyed.
"""
import math

import bpy
import numpy as np

ID = "ROADB"


# ================================================================ small tools
def mesh_object(name, verts, faces, mats=(), smooth=True, face_mat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(int(i) for i in f) for f in faces])
    me.update()
    if smooth:
        me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    for m in mats:
        me.materials.append(m)
    if face_mat is not None:
        me.polygons.foreach_set('material_index', np.asarray(face_mat, np.int32))
    me.update()
    return bpy.data.objects.new(name, me)


def source_collection(name, parent, objs):
    """A hidden collection of shapes that instances are picked from."""
    col = bpy.data.collections.new(name)
    col.hide_render = col.hide_viewport = True
    parent.children.link(col)
    for o in objs:
        col.objects.link(o)
        o.hide_render = True
    return col


def tube(path, radii, sides=5, phase=0.0):
    """A tube along a polyline (n, 3) with a radius at each point: verts, faces (closed with caps)."""
    path, radii = np.asarray(path, float), np.asarray(radii, float)
    n = len(path)
    V, F = [], []
    up0 = np.array([0.0, 0.0, 1.0])
    for i in range(n):
        t = path[min(i + 1, n - 1)] - path[max(i - 1, 0)]
        t = t / (np.linalg.norm(t) + 1e-12)
        a = np.cross(t, up0)
        if np.linalg.norm(a) < 1e-6:
            a = np.array([1.0, 0.0, 0.0])
        a = a / np.linalg.norm(a)
        b = np.cross(t, a)
        for k in range(sides):
            ang = phase + 2 * math.pi * k / sides
            V.append(path[i] + radii[i] * (math.cos(ang) * a + math.sin(ang) * b))
    for i in range(n - 1):
        for k in range(sides):
            p, q = i * sides + k, i * sides + (k + 1) % sides
            F.append((p, q, q + sides, p + sides))
    F.append(tuple(range(sides - 1, -1, -1)))
    F.append(tuple((n - 1) * sides + k for k in range(sides)))
    return V, F


def join(parts):
    V, F = [], []
    for v, f in parts:
        b = len(V)
        V += list(v)
        F += [tuple(i + b for i in face) for face in f]
    return V, F


# ================================================================ materials
def _mat(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree, m.node_tree.nodes.get("Principled BSDF")


def _ramp(nt, fac, stops):
    r = nt.nodes.new('ShaderNodeValToRGB')
    el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1.0)
    el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1.0)
    for p, c in stops[1:-1]:
        e = el.new(p)
        e.color = (*c, 1.0)
    nt.links.new(fac, r.inputs[0])
    return r.outputs[0]


def _scaled(nt, col, k):
    m = nt.nodes.new('ShaderNodeMixRGB')
    m.blend_type = 'MULTIPLY'
    m.inputs[0].default_value = 1.0
    nt.links.new(col, m.inputs[1])
    m.inputs[2].default_value = (k, k, k, 1.0)
    return m.outputs[0]


def leaf_material(rain):
    """Fallen leaves: each instance its own tone between yellow, ochre, rust and dark brown; darker and glossy when wet."""
    m, nt, b = _mat(ID + "_leaf")
    oi = nt.nodes.new('ShaderNodeObjectInfo')


    if rain:
        stops = [(0.0, (0.150, 0.085, 0.022)), (0.10, (0.290, 0.185, 0.036)), (0.20, (0.160, 0.075, 0.020)),
                 (0.48, (0.075, 0.042, 0.018)), (0.76, (0.115, 0.072, 0.028)), (1.0, (0.040, 0.026, 0.014))]
    else:
        stops = [(0.0, (0.23, 0.13, 0.025)), (0.22, (0.34, 0.21, 0.03)), (0.42, (0.20, 0.085, 0.02)),
                 (0.62, (0.085, 0.045, 0.018)), (0.82, (0.16, 0.10, 0.03)), (1.0, (0.045, 0.028, 0.014))]
    col = _ramp(nt, oi.outputs['Random'], stops)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 55.0
    nz.inputs['Detail'].default_value = 3.0
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    blot = nt.nodes.new('ShaderNodeMixRGB')                    # blotches and the darker midrib side: no leaf is one colour
    blot.blend_type = 'MULTIPLY'
    nt.links.new(nz.outputs['Fac'], blot.inputs[0])
    nt.links.new(col, blot.inputs[1])
    blot.inputs[2].default_value = (0.62, 0.52, 0.42, 1.0)
    nt.links.new(_scaled(nt, blot.outputs[0], 0.62 if rain else 1.0), b.inputs['Base Color'])


    b.inputs['Roughness'].default_value = 0.6 if rain else 0.72           # wet leaves shine a little, they are no mirrors
    b.inputs['Specular IOR Level'].default_value = 0.25
    b.inputs['Subsurface Weight'].default_value = 0.0
    return m


def wood_material(name, rgb_a, rgb_b, rain, rough=0.8, scale=35.0):
    """Twigs, cones, bark, branches: two tones mixed by a stretched noise, darker and slightly shining when wet."""
    m, nt, b = _mat(name)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (scale * 0.25, scale, scale)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 1.0
    nz.inputs['Detail'].default_value = 5.0
    nt.links.new(mp.outputs[0], nz.inputs['Vector'])
    k = 0.55 if rain else 1.0
    col = _ramp(nt, nz.outputs['Fac'], [(0.3, tuple(c * k for c in rgb_a)), (0.7, tuple(c * k for c in rgb_b))])
    oi = nt.nodes.new('ShaderNodeObjectInfo')
    var = nt.nodes.new('ShaderNodeMixRGB')
    var.blend_type = 'MULTIPLY'
    var.inputs[0].default_value = 0.5
    nt.links.new(col, var.inputs[1])
    nt.links.new(_ramp(nt, oi.outputs['Random'], [(0.0, (0.55, 0.5, 0.45)), (1.0, (1.0, 1.0, 1.0))]), var.inputs[2])
    nt.links.new(var.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = (rough - 0.2) if rain else rough     # soaked wood and bark: a dull sheen, no mirror
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.6
    bump.inputs['Distance'].default_value = 0.004
    nt.links.new(nz.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs[0], b.inputs['Normal'])
    return m


def mud_material(rain):
    """Clay from the clear-cut pressed out between tyre lugs: brown, lumpy; wet it shines in patches."""
    m, nt, b = _mat(ID + "_mud")
    tc = nt.nodes.new('ShaderNodeTexCoord')
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 9.0
    nz.inputs['Detail'].default_value = 6.0
    nz.inputs['Roughness'].default_value = 0.65
    nt.links.new(geo.outputs['Position'], nz.inputs['Vector'])


    k = 0.92 if rain else 1.7
    col = _ramp(nt, nz.outputs['Fac'], [(0.25, (0.060 * k, 0.041 * k, 0.024 * k)), (0.55, (0.095 * k, 0.066 * k, 0.039 * k)),
                                        (0.8, (0.130 * k, 0.096 * k, 0.060 * k))])
    nt.links.new(col, b.inputs['Base Color'])
    fine = nt.nodes.new('ShaderNodeTexNoise')
    fine.inputs['Scale'].default_value = 140.0
    fine.inputs['Detail'].default_value = 4.0
    nt.links.new(tc.outputs['Object'], fine.inputs['Vector'])
    if rain:
        rr = _ramp(nt, nz.outputs['Fac'], [(0.35, (0.46, 0.46, 0.46)), (0.7, (0.78, 0.78, 0.78))])   # it shines in places, it is no mirror of the sky
        b.inputs['Specular IOR Level'].default_value = 0.3
        nt.links.new(rr, b.inputs['Roughness'])
    else:
        b.inputs['Roughness'].default_value = 0.92
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.8
    bump.inputs['Distance'].default_value = 0.003
    nt.links.new(fine.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs[0], b.inputs['Normal'])
    return m


def moss_material(rain):
    m, nt, b = _mat(ID + "_moss")
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 60.0
    nz.inputs['Detail'].default_value = 5.0
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    k = 0.72 if rain else 1.2
    col = _ramp(nt, nz.outputs['Fac'], [(0.3, (0.030 * k, 0.055 * k, 0.012 * k)), (0.6, (0.065 * k, 0.105 * k, 0.022 * k)),
                                        (0.85, (0.115 * k, 0.145 * k, 0.036 * k))])


    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    nz2 = nt.nodes.new('ShaderNodeTexNoise')
    nz2.inputs['Scale'].default_value = 9.0
    nz2.inputs['Detail'].default_value = 4.0
    nt.links.new(tc.outputs['Object'], nz2.inputs['Vector'])
    hgt = nt.nodes.new('ShaderNodeMath')
    hgt.operation = 'MULTIPLY_ADD'                             # z + (noise - 0.5) * 0.05
    nt.links.new(nz2.outputs['Fac'], hgt.inputs[0])
    hgt.inputs[1].default_value, hgt.inputs[2].default_value = 0.05, -0.025
    zz = nt.nodes.new('ShaderNodeMath')
    zz.operation = 'ADD'
    nt.links.new(sep.outputs[2], zz.inputs[0]), nt.links.new(hgt.outputs[0], zz.inputs[1])
    rim = nt.nodes.new('ShaderNodeMapRange')
    rim.interpolation_type = 'SMOOTHSTEP'
    rim.inputs['From Min'].default_value, rim.inputs['From Max'].default_value = 0.012, 0.045
    rim.inputs['To Min'].default_value, rim.inputs['To Max'].default_value = 1.0, 0.0
    nt.links.new(zz.outputs[0], rim.inputs['Value'])
    dead = nt.nodes.new('ShaderNodeMapRange')
    dead.interpolation_type = 'SMOOTHSTEP'
    dead.inputs['From Min'].default_value, dead.inputs['From Max'].default_value = 0.56, 0.74
    dead.inputs['To Min'].default_value, dead.inputs['To Max'].default_value = 0.0, 0.7
    nt.links.new(nz2.outputs['Fac'], dead.inputs['Value'])
    brown = nt.nodes.new('ShaderNodeMixRGB')
    nt.links.new(dead.outputs[0], brown.inputs[0]), nt.links.new(col, brown.inputs[1])
    brown.inputs[2].default_value = (0.060, 0.040, 0.018, 1.0) if rain else (0.150, 0.105, 0.050, 1.0)
    soil = nt.nodes.new('ShaderNodeMixRGB')
    nt.links.new(rim.outputs[0], soil.inputs[0]), nt.links.new(brown.outputs[0], soil.inputs[1])
    soil.inputs[2].default_value = (0.016, 0.011, 0.007, 1.0) if rain else (0.050, 0.036, 0.024, 1.0)
    nt.links.new(soil.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.8 if rain else 0.95
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.inputs['Scale'].default_value = 260.0
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 1.0
    bump.inputs['Distance'].default_value = 0.004
    bump.invert = True
    nt.links.new(vor.outputs['Distance'], bump.inputs['Height'])
    nt.links.new(bump.outputs[0], b.inputs['Normal'])
    return m


def litter_material(rain):
    """A heap of leaves seen as a mass (the single leaves lie on it as instances)."""
    m, nt, b = _mat(ID + "_litter")
    tc = nt.nodes.new('ShaderNodeTexCoord')
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.inputs['Scale'].default_value = 26.0
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(vor.outputs['Color'], sep.inputs[0])
    k = 0.45 if rain else 1.0
    col = _ramp(nt, sep.outputs[0], [(0.0, (0.20 * k, 0.11 * k, 0.025 * k)), (0.3, (0.075 * k, 0.04 * k, 0.016 * k)),
                                     (0.6, (0.14 * k, 0.085 * k, 0.03 * k)), (1.0, (0.035 * k, 0.022 * k, 0.012 * k))])
    edge = nt.nodes.new('ShaderNodeMixRGB')
    edge.blend_type = 'MULTIPLY'
    edge.inputs[0].default_value = 1.0
    nt.links.new(col, edge.inputs[1])
    nt.links.new(_ramp(nt, vor.outputs['Distance'], [(0.0, (1, 1, 1)), (0.035, (0.25, 0.22, 0.2))]), edge.inputs[2])
    nt.links.new(edge.outputs[0], b.inputs['Base Color'])


    b.inputs['Roughness'].default_value = 0.86 if rain else 0.9
    b.inputs['Specular IOR Level'].default_value = 0.1
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 1.0
    bump.inputs['Distance'].default_value = 0.02
    nt.links.new(sep.outputs[1], bump.inputs['Height'])
    nt.links.new(bump.outputs[0], b.inputs['Normal'])
    return m


# ================================================================ shapes
def leaf_shapes(rng, mat, n=7):
    """Birch, beech and alder leaves lying on a road: 3.5 to 8 cm, curled along the midrib, tips lifted or pressed flat."""
    out = []
    for k in range(n):
        ln = rng.uniform(0.035, 0.08)
        wd = ln * rng.uniform(0.55, 0.85)
        point = rng.uniform(0.25, 0.6)                          # where the widest part is
        curl, lift, twist = rng.uniform(-0.05, 0.22), rng.uniform(-0.03, 0.12), rng.uniform(-0.12, 0.12)   # wet leaves lie flat
        nu, nv = 7, 5
        V = []
        for i in range(nu):
            u = i / (nu - 1)
            half = wd / 2 * (math.sin(math.pi * u ** (math.log(0.5) / math.log(point))) ** 0.8) * (1 + 0.12 * rng.normal())
            half = max(half, 0.0015)
            for j in range(nv):
                v = j / (nv - 1) * 2 - 1
                x = (u - 0.5) * ln
                y = v * half
                z = curl * (abs(v) ** 1.5) * half + lift * ln * (u - 0.5) ** 2 * 2 + twist * v * half * (u - 0.5) + 0.002
                V.append((x, y, max(z + 0.0008 * rng.normal(), 0.0008)))
        F = [(i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1) for i in range(nu - 1) for j in range(nv - 1)]
        out.append(mesh_object("%s_src_leaf_%d" % (ID, k), V, F, [mat]))
    return out


def twig_shapes(rng, mat, n=5):
    out = []
    for k in range(n):
        ln = rng.uniform(0.12, 0.38)
        m = 7
        x = np.linspace(-ln / 2, ln / 2, m)
        y = np.cumsum(rng.normal(0, 0.012, m))
        r0 = rng.uniform(0.003, 0.006)
        path = np.stack([x, y - y.mean(), np.full(m, r0) + np.abs(rng.normal(0, 0.003, m))], 1)
        parts = [tube(path, np.linspace(r0, r0 * 0.45, m), 5)]
        for _ in range(int(rng.integers(1, 4))):               # side shoots
            i = int(rng.integers(1, m - 2))
            d = np.array([rng.uniform(0.3, 1.0), rng.choice([-1, 1]) * rng.uniform(0.5, 1.0), rng.uniform(0.0, 0.25)])
            d = d / np.linalg.norm(d) * rng.uniform(0.04, 0.12)
            sp = np.stack([path[i], path[i] + d * 0.5 + rng.normal(0, 0.004, 3), path[i] + d])
            sp[:, 2] = np.maximum(sp[:, 2], 0.002)
            parts.append(tube(sp, [r0 * 0.6, r0 * 0.45, r0 * 0.25], 4))
        V, F = join(parts)
        out.append(mesh_object("%s_src_twig_%d" % (ID, k), V, F, [mat]))
    return out


def cone_shapes(rng, mat, n=3):
    """Spruce cones: 9 to 14 cm, a spindle of overlapping scales (some opened by the dry weeks, some gnawed)."""
    out = []
    for k in range(n):
        ln, r = rng.uniform(0.09, 0.14), rng.uniform(0.012, 0.017)
        rings, seg = 15, 9
        V, F = [], []
        for i in range(rings + 1):
            u = i / rings
            prof = r * (math.sin(math.pi * (0.06 + 0.9 * u)) ** 0.6)
            if k == n - 1 and u > 0.55:                          # a squirrel has stripped this one to the core at one end
                prof *= 0.35
            for j in range(seg):
                a = 2 * math.pi * (j + 0.5 * (i % 2)) / seg
                rr = prof * (1.0 + (0.28 if (i % 2 == 0) else -0.05) * (1 if j % 1 == 0 else 0))
                V.append(((u - 0.5) * ln + (0.004 if i % 2 == 0 else 0.0), rr * math.cos(a), rr * math.sin(a) + r))
        for i in range(rings):
            for j in range(seg):
                p, q = i * seg + j, i * seg + (j + 1) % seg
                F.append((p, q, q + seg, p + seg))
        F.append(tuple(range(seg - 1, -1, -1)))
        F.append(tuple(rings * seg + j for j in range(seg)))
        out.append(mesh_object("%s_src_cone_%d" % (ID, k), V, F, [mat], smooth=False))
    return out


def bark_shapes(rng, outer, inner, n=6):
    """Strips of spruce bark torn off by the harvester head and the grapple: 15 to 50 cm, curled across, ragged ends;
    scaly grey-brown outside, pale red-brown inside."""
    out = []
    for k in range(n):
        ln, wd, th = rng.uniform(0.15, 0.5), rng.uniform(0.035, 0.10), rng.uniform(0.004, 0.009)
        curl = rng.uniform(0.2, 1.3) * rng.choice([1, 1, -1])    # curled up (inside showing) or lying on its back
        bend = rng.uniform(-0.25, 0.25)
        nu, nv = 9, 5
        top, bot = [], []
        for i in range(nu):
            u = i / (nu - 1)
            w = wd * (0.55 + 0.45 * math.sin(math.pi * (0.1 + 0.8 * u))) * (1 + 0.15 * rng.normal())
            end = 0.03 * rng.normal() if i in (0, nu - 1) else 0.0
            for j in range(nv):
                v = j / (nv - 1) * 2 - 1
                x = (u - 0.5) * ln + end * (1 + v * rng.normal())
                y = v * w / 2 + bend * ln * (u - 0.5) ** 2
                z = abs(curl) * (v ** 2) * w * 0.5 + 0.004 * math.sin(7 * u + k) + 0.002
                top.append((x, y, z + th))
                bot.append((x, y, z))
        V = top + bot
        nt_ = nu * nv
        F, fm = [], []
        for i in range(nu - 1):
            for j in range(nv - 1):
                a, b_, c, d = i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1
                F.append((a, b_, c, d)); fm.append(0 if curl < 0 else 1)
                F.append((nt_ + d, nt_ + c, nt_ + b_, nt_ + a)); fm.append(1 if curl < 0 else 0)
        rim = [i * nv for i in range(nu)] + [(nu - 1) * nv + j for j in range(1, nv)] + \
              [i * nv + nv - 1 for i in range(nu - 2, -1, -1)] + [j for j in range(nv - 2, 0, -1)]
        for a, b_ in zip(rim, rim[1:] + rim[:1]):
            F.append((a, nt_ + a, nt_ + b_, b_)); fm.append(1)
        out.append(mesh_object("%s_src_bark_%d" % (ID, k), V, F, [outer, inner], face_mat=fm))
    return out


def lump(rng, size, flat=0.5, rough=0.25, rings=5, seg=8, base=0.0):
    """A lumpy dome on the ground: verts, faces. size (x, y, z)."""
    V = [(0.0, 0.0, size[2] * (1 + rough * rng.normal() * 0.3) + base)]
    for i in range(1, rings + 1):
        th = (math.pi / 2) * i / rings
        for j in range(seg):
            ph = 2 * math.pi * (j + 0.5 * (i % 2)) / seg
            k = 1.0 + rough * rng.normal()
            V.append((size[0] * math.sin(th) * math.cos(ph) * k, size[1] * math.sin(th) * math.sin(ph) * k,
                      max(size[2] * (math.cos(th) ** flat) * (1 + 0.5 * rough * rng.normal()), 0.0) * (0 if i == rings else 1) + base))
    F = [(0, 1 + j, 1 + (j + 1) % seg) for j in range(seg)]
    for i in range(rings - 1):
        for j in range(seg):
            p, q = 1 + i * seg + j, 1 + i * seg + (j + 1) % seg
            F.append((p, p + seg, q + seg, q))
    return V, F


def lug_shapes(rng, mat, n=4):
    """What one lug of a forwarder tyre leaves on tarmac: a ridge of clay 22 to 30 cm long, 5 to 7 cm wide, 1 to 2 cm
    high, squeezed out between two lugs, thicker at the shoulder end, broken along its length."""
    out = []
    for k in range(n):
        ln, wd, h = rng.uniform(0.22, 0.30), rng.uniform(0.05, 0.07), rng.uniform(0.008, 0.018)
        m = 9
        parts = []
        gap = int(rng.integers(2, m - 2)) if rng.random() < 0.5 else -1
        seg0 = 0
        for i in range(m):
            if i == gap or i == m - 1:
                a, b = seg0, i if i == gap else m
                if b - a >= 2:
                    cx = (a + b - 1) / 2 / (m - 1) * ln - ln / 2
                    V, F = lump(rng, ((b - a) / (m - 1) * ln / 2 * 1.05, wd / 2, h * (0.7 + 0.6 * (a + b) / (2 * m))), flat=0.45, rough=0.22, rings=4, seg=10)
                    parts.append(([(x + cx, y + 0.01 * rng.normal(), z) for x, y, z in V], F))
                seg0 = i + 1
        V, F = join(parts)
        out.append(mesh_object("%s_src_lug_%d" % (ID, k), V, F, [mat]))
    return out


def clod_shapes(rng, mat, n=5):
    out = []
    for k in range(n):
        s = rng.uniform(0.6, 1.0)
        V, F = lump(rng, (0.5 * s, 0.4 * s, 0.32 * s * rng.uniform(0.5, 1.0)), flat=0.6, rough=0.3, rings=4, seg=7)
        out.append(mesh_object("%s_src_clod_%d" % (ID, k), V, F, [mat]))
    return out


def moss_shapes(rng, mat, n=4):

    out = []
    for k in range(n):
        rings, seg = 8, 28
        ph = rng.uniform(0, 2 * math.pi, 5)
        amp = (0.22, 0.17, 0.12, 0.08, 0.05)
        frq = (2, 3, 5, 8, 13)
        rx, ry = rng.uniform(0.42, 0.6), rng.uniform(0.26, 0.4)
        h = rng.uniform(0.085, 0.13)
        fold_a, fold_w = rng.uniform(0, 2 * math.pi), rng.uniform(0.5, 0.9)     # where the tread lifted its edge
        V = [(0.0, 0.0, h * rng.uniform(0.8, 1.05))]
        for i in range(1, rings + 1):
            f = i / rings
            for j in range(seg):
                a = 2 * math.pi * (j + 0.5 * (i % 2)) / seg
                lobe = 1.0 + sum(am * math.sin(fr * a + p) for am, fr, p in zip(amp, frq, ph))
                r = f ** 0.85 * max(lobe, 0.35) * (1 + 0.05 * rng.normal())
                z = h * (1 - f ** 2.6) ** 0.55 * (1 + 0.22 * math.sin(3.1 * a + 5 * f + ph[0]) * f + 0.10 * rng.normal())
                da = (a - fold_a + math.pi) % (2 * math.pi) - math.pi
                lift = math.exp(-(da / fold_w) ** 2) * max(f - 0.45, 0.0) * 0.26       # the folded-up side
                z = max(z, 0.0) + lift
                if i == rings:
                    z = lift * 0.9 + 0.004
                    r *= 0.97
                V.append((rx * r * math.cos(a), ry * r * math.sin(a), z))
        F = [(0, 1 + j, 1 + (j + 1) % seg) for j in range(seg)]
        for i in range(rings - 1):
            for j in range(seg):
                p_, q_ = 1 + i * seg + j, 1 + i * seg + (j + 1) % seg
                F.append((p_, p_ + seg, q_ + seg, q_))
        out.append(mesh_object("%s_src_moss_%d" % (ID, k), V, F, [mat]))
    return out


def moss_bit_shapes(rng, mat, n=4):
    """Shreds of the same moss and crumbs of its soil, thrown beside a lifted cushion: 2 to 6 cm."""
    out = []
    for k in range(n):
        V, F = lump(rng, (rng.uniform(0.018, 0.04), rng.uniform(0.012, 0.028), rng.uniform(0.008, 0.02)), flat=0.6, rough=0.3, rings=3, seg=7)
        out.append(mesh_object("%s_src_mossbit_%d" % (ID, k), V, F, [mat]))
    return out


def branch_end(rng, name, mat, length=1.6):
    """The broken end of a branch that came down in the last wind: a main stem with forks, lying flat."""
    m = 12
    x = np.linspace(0.0, length, m)
    y = np.cumsum(rng.normal(0, 0.035, m))
    r0 = rng.uniform(0.016, 0.024)
    z = r0 + 0.02 + 0.03 * np.abs(np.sin(np.linspace(0, 3.0, m) + rng.uniform(0, 3)))     # it rests on its forks, not flat
    z[0] = r0
    path = np.stack([x, y, z], 1)
    parts = [tube(path, np.linspace(r0, r0 * 0.35, m), 7)]
    for i in range(2, m - 1):
        for side in (-1, 1):
            if rng.random() < 0.75:
                ln = rng.uniform(0.25, 0.7) * (1 - 0.5 * i / m)
                d = np.array([rng.uniform(0.4, 0.9), side * rng.uniform(0.5, 1.0), 0.0])
                d = d / np.linalg.norm(d)
                q = 5
                t = np.linspace(0, 1, q)
                sp = path[i] + np.outer(t * ln, d) + np.stack([np.zeros(q), np.cumsum(rng.normal(0, 0.012, q)), 0.02 * np.sin(t * 3.0) - (path[i][2] - 0.006) * t], 1)
                rr = r0 * (1 - 0.6 * i / m) * 0.55
                parts.append(tube(sp, np.linspace(rr, rr * 0.3, q), 5))
                if rng.random() < 0.7:                           # a second order of twigs
                    j = int(rng.integers(1, q - 1))
                    d2 = np.array([d[0] + rng.normal(0, 0.5), d[1] + rng.normal(0, 0.5), 0.0])
                    d2 = d2 / np.linalg.norm(d2) * ln * 0.4
                    sp2 = np.stack([sp[j], sp[j] + d2 * 0.5 + rng.normal(0, 0.006, 3), sp[j] + d2])
                    sp2[:, 2] = np.maximum(sp2[:, 2], 0.003)
                    parts.append(tube(sp2, [rr * 0.5, rr * 0.35, rr * 0.2], 4))
    V, F = join(parts)
    return mesh_object(name, V, F, [mat])


def leaf_pile(rng, name, mat, length, width, height):
    """Leaves blown against a wall foot: a long low heap, steep on the wall's side (+y), running out thin towards the road."""
    nu, nv = 22, 9
    V = []
    for i in range(nu):
        u = i / (nu - 1)
        along = math.sin(math.pi * u) ** 0.7 * (1 + 0.18 * rng.normal())
        for j in range(nv):
            v = j / (nv - 1)
            prof = (v ** 1.6) * (1.0 - 0.25 * (v > 0.9))
            V.append(((u - 0.5) * length + 0.02 * rng.normal(), (v - 0.75) * width * (0.7 + 0.3 * along) + 0.01 * rng.normal(),
                      max(0.0, height * along * prof * (1 + 0.15 * rng.normal())) - 0.004))
    F = [(i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1) for i in range(nu - 1) for j in range(nv - 1)]
    return mesh_object(name, V, F, [mat])


# ================================================================ laying things on the ground
def euler_on(normal, spin, tilt=None):
    """Euler XYZ (n, 3) of a thing whose +Z is the ground's normal, turned by `spin` about it (and tilted a little)."""
    n = np.asarray(normal, float)
    n = n / np.linalg.norm(n, axis=1, keepdims=True)
    fx = np.stack([np.cos(spin), np.sin(spin), np.zeros(len(n))], 1)
    x = fx - n * (fx * n).sum(1, keepdims=True)
    x = x / np.linalg.norm(x, axis=1, keepdims=True)
    y = np.cross(n, x)
    b = -np.arcsin(np.clip(x[:, 2], -1, 1))
    a = np.arctan2(y[:, 2], n[:, 2])
    c = np.arctan2(x[:, 1], x[:, 0])
    e = np.stack([a, b, c], 1)
    if tilt is not None:
        e[:, :2] += tilt
    return e


def place(C, s, d, lift=0.0):
    """World points and ground normals at (s, d) of the course."""
    a = C.at(np.asarray(s, float))
    pos, left = np.asarray(a.pos, float), np.asarray(a.left, float)
    xy = pos[:, :2] + left[:, :2] * np.asarray(d, float)[:, None]
    z = np.asarray(C.height(xy), float)
    z = np.where(np.isfinite(z), z, pos[:, 2])
    nrm = np.asarray(C.normal(xy, step=0.25), float)
    nrm = np.where(np.isfinite(nrm), nrm, np.array([0.0, 0.0, 1.0]))
    heading = np.arctan2(np.asarray(a.tan, float)[:, 1], np.asarray(a.tan, float)[:, 0])
    p = np.column_stack([xy, z]) + nrm * np.asarray(lift, float).reshape(-1, 1) if np.ndim(lift) else np.column_stack([xy, z + lift])
    return p, nrm, heading


def _group(name, sources):
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')

    def named(attr, typ):
        n = N.new('GeometryNodeInputNamedAttribute')
        n.data_type = typ
        n.inputs['Name'].default_value = attr
        return next(o for o in n.outputs if o.enabled and o.name == 'Attribute')
    ci = N.new('GeometryNodeCollectionInfo')
    ci.inputs['Collection'].default_value = sources
    ci.inputs['Separate Children'].default_value, ci.inputs['Reset Children'].default_value = True, True
    e2r = N.new('FunctionNodeEulerToRotation')
    L.new(named('rot', 'FLOAT_VECTOR'), e2r.inputs[0])
    ip = N.new('GeometryNodeInstanceOnPoints')
    L.new(gi.outputs[0], ip.inputs['Points']), L.new(ci.outputs[0], ip.inputs['Instance'])
    ip.inputs['Pick Instance'].default_value = True
    L.new(named('pick', 'INT'), ip.inputs['Instance Index'])
    L.new(e2r.outputs[0], ip.inputs['Rotation'])
    L.new(named('scl', 'FLOAT_VECTOR'), ip.inputs['Scale'])
    L.new(ip.outputs[0], go.inputs[0])
    return ng


def scatter(name, coll, sources, pts, rot, scl, pick):
    """One object: a point per thing, instances of `sources` (a collection) on them. rot: Euler XYZ; scl (n,) or (n, 3)."""
    pts = np.asarray(pts, np.float32)
    n = len(pts)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    me.vertices.foreach_set('co', pts.ravel())
    scl = np.asarray(scl, np.float32)
    if scl.ndim == 1:
        scl = np.repeat(scl[:, None], 3, 1)
    me.attributes.new('rot', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.asarray(rot, np.float32).ravel())
    me.attributes.new('scl', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', scl.ravel())
    me.attributes.new('pick', 'INT', 'POINT').data.foreach_set('value', np.asarray(pick, np.int32))
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    md = ob.modifiers.new('instances', 'NODES')
    md.node_group = _group(name + '_gn', sources)
    ob['count'] = int(n)
    return ob
