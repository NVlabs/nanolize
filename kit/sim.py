"""Motion and simulation for the film. Blender 4.5 LTS."""
import math
import random
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils import noise as _mn


def _link(ob, collection=None):
    (collection if collection is not None else bpy.context.scene.collection).objects.link(ob)
    return ob


def _fcurves(idb):
    ad = idb.animation_data
    return list(ad.action.fcurves) if ad is not None and ad.action is not None else []


def _noise_fc(owner, path, index, strength, scale, seed, frame=1, depth=1):
    """An F-curve Noise modifier on one channel: irregular endless motion, evaluated without Python."""
    n0 = len(_fcurves(owner.id_data))
    owner.keyframe_insert(path, index=index, frame=frame)
    fcs = _fcurves(owner.id_data)
    fc = fcs[n0] if len(fcs) > n0 else [f for f in fcs if f.data_path.endswith(path) and f.array_index == max(index, 0)][-1]
    m = fc.modifiers.new('NOISE')
    m.strength, m.scale, m.phase, m.depth = strength, scale, seed * 17.31 + 1.0, depth
    return fc


def _catenary(d, h, length, n):
    """n + 1 points (x, z) of a chain of this length hung from (0, 0) to (d, h)."""
    if length <= math.hypot(d, h) * 1.0002 or d < 1e-6:
        return [(d * i / n, h * i / n) for i in range(n + 1)]
    target = math.sqrt(length * length - h * h)
    lo, hi = d / 600.0, d * 1e4
    for _ in range(80):
        mid = math.sqrt(lo * hi)
        if 2 * mid * math.sinh(d / (2 * mid)) > target:
            lo = mid
        else:
            hi = mid
    aa = math.sqrt(lo * hi)
    x0 = d / 2 - aa * math.atanh(max(-.999999, min(.999999, h / length)))
    z0 = aa * math.cosh(-x0 / aa)
    return [(d * i / n, aa * math.cosh((d * i / n - x0) / aa) - z0) for i in range(n + 1)]


def hang(name, a, b, sag=.04, radius=.004, sway_deg=0.0, frames_per_swing=55.0, tail=0.0, kink=.004, seed=0,
         material=None, collection=None):
    """A cable, wire, hose, rope or cord between two points, hanging as a real one does (a catenary), never straight.

    a, b       the two fixing points (world). They may be at different heights
    sag        how far it hangs below the straight line, as a share of the span: a tight wire .01 to .02, a normal
               cable .03 to .06, a slack rope or hose .1 to .3
    radius     of the line (a lamp cord 2 to 3 mm, a power cable 4 to 8 mm, a hose 10 to 25 mm, a rope 8 to 20 mm)
    tail       length of a loose end that hangs down from b (0: none)
    kink       small irregular bends, as a share of the span, so that it is not a mathematical curve
    sway_deg   if not 0: the line swings about the axis through its two fixing points by about this many degrees,
               irregularly and for ever (an F-curve Noise modifier: it survives the farm)
    It is a curve object with a round bevel; give it a material. Cost: build well under 1 s; render cost not measured separately. Returns the object."""
    a, b = Vector(a), Vector(b)
    rnd = random.Random(seed * 131 + 7)
    chord = b - a
    span = max(chord.length, 1e-6)
    hv = Vector((chord.x, chord.y, 0))
    d, h = hv.length, chord.z
    length = span * (1.0 + 8.0 / 3.0 * sag * sag)
    n = int(max(12, min(140, length / max(radius * 5, .015))))
    ex = hv.normalized() if d > 1e-6 else Vector((1, 0, 0))
    pts = [a + ex * x + Vector((0, 0, z)) for x, z in _catenary(d, h, length, n)]
    X = chord.normalized()
    Y = Vector((0, 0, 1)).cross(X)
    Y = Y.normalized() if Y.length > 1e-6 else Vector((0, 1, 0))
    Z = X.cross(Y)
    M = Matrix(((X.x, Y.x, Z.x, a.x), (X.y, Y.y, Z.y, a.y), (X.z, Y.z, Z.z, a.z), (0, 0, 0, 1)))
    Mi = M.inverted()
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = radius, 3, True
    o1, o2 = rnd.uniform(0, 50), rnd.uniform(0, 50)

    def spline(points, wob):
        sp = cu.splines.new('POLY')
        sp.points.add(len(points) - 1)
        m = len(points) - 1
        for i, p in enumerate(points):
            q = Mi @ p
            e = math.sin(math.pi * i / m) if wob else min(1.0, i / max(1, m) * 3)        # none at fixed ends
            q.y += kink * span * e * _mn.noise(Vector((i / m * 4.0 + o1, 0, 0)))
            q.z += kink * span * e * .6 * _mn.noise(Vector((i / m * 5.0 + o2, 3.0, 0)))
            sp.points[i].co = (q.x, q.y, q.z, 1.0)
    spline(pts, True)
    if tail > 0:
        m = max(6, int(tail / max(radius * 5, .015)))
        curl = rnd.uniform(.05, .18) * tail
        side = Y * rnd.choice((-1, 1))
        spline([b + Vector((0, 0, -tail * i / m)) + side * curl * (i / m) ** 2 for i in range(m + 1)], False)
    ob = _link(bpy.data.objects.new(name, cu), collection)
    ob.matrix_world = M
    if material is not None:
        cu.materials.append(material)
    if sway_deg:
        ob.rotation_mode = 'XYZ'
        _noise_fc(ob, 'rotation_euler', 0, math.radians(sway_deg), frames_per_swing, seed + 1)
    return ob
