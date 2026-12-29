"""F / S2. The air of a Mach 2 cabin, put into the loose things.

Camera, focus pull, shutter and light are not touched here. What moves:
  the corrugated hose (three bending shapes, zero at both cuffs),
  a card tag on twine under the hose cuff (a damped pendulum that rests),
  a taped-off spare lead at the laced harness (a short cantilever).
The steering mirror, its cell and the reflected discs are left alone.

Everything is a decaying swing started by airframe bumps at irregular
moments, each object with its own pitch and damping, so there is calm
between. Plain keyframes at quarter frames; nothing needs Python later.
"""
import math
import random
import bpy
import numpy as np
from mathutils import Vector, Matrix, Euler
import base

FPS = 24.
SUB = 4
F0, F1 = -6, 92
SIDES = 42

# Airframe bumps in shot frames: (frame, vertical, lateral). Uneven gaps.
BUMPS = ((5.6, .40, .12), (20.9, .72, .66), (35.6, 1.0, .50), (39.9, .66, .86),
         (57.8, .26, .04), (68.2, .82, .20), (80.4, .30, .10))


def _kicks(seed, part, gain, own=0., every=11., skip=()):
    rnd = random.Random(seed)
    out = []
    for i, (f, v, l) in enumerate(BUMPS):
        if i in skip:
            continue
        size = v if part == 'v' else l
        out.append((f + rnd.uniform(0., .9), gain*size*rnd.uniform(.82, 1.12), None))
    f = F0 + rnd.uniform(0., every)
    while f < F1:
        out.append((f, own*rnd.random()**2, rnd.choice((-1., 1.))))
        f += 2. + rnd.expovariate(1./every)
    return out, rnd


def _ring(hz, zeta, kicks, rnd, wobble=.08):
    """Decaying swings added up. Each kick rings at a slightly different
    pitch and is taken up over its first half swing, so nothing snaps."""
    shots = []
    for f, a, sign in sorted(kicks):
        h = hz*(1. + rnd.uniform(-wobble, wobble))
        if sign is None:
            # A second bump on a thing still ringing pushes with the swing.
            now = sum(_one(f + .5*FPS/h, s) for s in shots)
            sign = 1. if now >= 0. else -1.
            if not shots:
                sign = rnd.choice((-1., 1.))
        shots.append((f, a*sign, h, zeta*rnd.uniform(.85, 1.2)))
    return [sum(_one(F0 + i/SUB, s) for s in shots) for i in range((F1 - F0)*SUB + 1)]


def _one(f, shot):
    t0, a, h, z = shot
    tau = (f - t0)/FPS
    if tau <= 0.:
        return 0.
    w = math.tau*h
    rise = min(2.*tau*h, 1.)
    rise = rise*rise*(3. - 2.*rise)
    return a*rise*math.exp(-z*w*tau)*math.sin(w*tau)


def _key(owner, path, series, index=-1, scale=1., rest=0.):
    for i, x in enumerate(series):
        value = rest + scale*x
        if index < 0:
            setattr(owner, path, value)
            owner.keyframe_insert(path, frame=F0 + i/SUB)
        else:
            getattr(owner, path)[index] = value
            owner.keyframe_insert(path, index=index, frame=F0 + i/SUB)


def _say(label, series, px_per_unit):
    at = [x*px_per_unit for x in series]
    step = [abs(b - a) for a, b in zip(at[::SUB], at[SUB::SUB])]
    lo, hi = (38 - F0), (46 - F0)
    print('S2AIR %-12s peak %.1f px, step rms %.2f / max %.1f px over the shot, step max %.1f px in f38-46'
          % (label, max(abs(x) for x in at), math.sqrt(sum(s*s for s in step)/len(step)),
             max(step), max(step[lo:hi])))


# ---------------------------------------------------------------- the hose
def _hose():
    hose = bpy.data.objects.get('PARIS_Hose')
    keys = hose.data.shape_keys if hose and hose.type == 'MESH' else None
    if not keys or 'Travel' not in keys.key_blocks:
        return
    n = len(hose.data.vertices)
    if n % SIDES:
        return

    def coords(block):
        a = np.empty((n, 3), dtype=np.float32)
        block.data.foreach_get('co', a.ravel())
        return a
    rest = coords(keys.reference_key)
    rings = rest.reshape(-1, SIDES, 3).mean(axis=1)
    seg = np.linalg.norm(np.diff(rings, axis=0), axis=1)
    s = np.concatenate(([0.], np.cumsum(seg)))
    total = float(s[-1])
    carried = np.linalg.norm(coords(keys.key_blocks['Travel']) - rest, axis=1).reshape(-1, SIDES).mean(axis=1)
    if carried[0] < carried[-1]:
        vessel, fixed = total - s, s
    else:
        vessel, fixed = s, total - s

    def ease(x):
        x = np.clip(x, 0., 1.)
        return x*x*(3. - 2.*x)
    held = ease((fixed - .035)/.24)*ease((vessel - .022)/.12)
    u = vessel/total
    shapes = (
        # name, weight along the hose, direction in the world, metres at 1
        ('S2 air bounce', held*(.58 + .42*np.sin(math.pi*u)**2), Vector((.04, .05, 1.)), .0088),
        ('S2 air sway', held*np.sin(math.pi*np.clip(u*1.15, 0., 1.))**1.5, Vector((.50, .86, .10)), .0062),
        ('S2 air ripple', held*np.sin(math.tau*1.5*u + .7), Vector((-.12, .2, 1.)), .0019),
    )
    inv = hose.matrix_world.to_3x3().inverted()
    plan = (
        # pitch Hz, damping, part of the bump, gain, own small kicks, gap, seed
        (4.3, .120, 'v', 1.00, .10, 14., 4107, ()),
        (3.1, .110, 'l', 1.00, .08, 15., 2291, (4,)),
        (6.6, .110, 'v', .90, .30, 8., 5533, (0, 6)),
    )
    for (name, weight, world, metres), (hz, zeta, part, gain, own, gap, seed, skip) in zip(shapes, plan):
        block = keys.key_blocks.get(name) or hose.shape_key_add(name=name, from_mix=False)
        block.slider_min, block.slider_max = -2., 2.
        d = np.array((inv @ world.normalized())[:], dtype=np.float32)*metres
        per_vertex = np.repeat(weight.astype(np.float32), SIDES).reshape(n, 1)
        block.data.foreach_set('co', (rest + per_vertex*d).ravel())
        kicks, rnd = _kicks(seed, part, gain, own, gap, skip)
        series = _ring(hz, zeta, kicks, rnd)
        _key(block, 'value', series)
        _say(name[3:], series, metres*3120.)
    hose.data.update()


# ---------------------------------------------------------------- the tag
def _mat_paper():
    ma = base._mat('S2_Manila', '#BDA070', 0., .78)
    nt = ma.node_tree
    bs = nt.nodes['Principled BSDF']
    tex = nt.nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = 26.
    tex.inputs['Detail'].default_value = 7.
    tex.inputs['Distortion'].default_value = .6
    tex.inputs['Roughness'].default_value = .62
    geo = nt.nodes.new('ShaderNodeTexCoord')
    nt.links.new(geo.outputs['Object'], tex.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeMapRange')
    ramp.inputs['From Min'].default_value = .32
    ramp.inputs['From Max'].default_value = .72
    ramp.inputs['To Min'].default_value = .50
    ramp.inputs['To Max'].default_value = 1.06
    nt.links.new(tex.outputs['Fac'], ramp.inputs['Value'])
    dye = nt.nodes.new('ShaderNodeVectorMath')
    dye.operation = 'SCALE'
    dye.inputs[0].default_value = bs.inputs['Base Color'].default_value[:3]
    nt.links.new(ramp.outputs[0], dye.inputs['Scale'])
    nt.links.new(dye.outputs[0], bs.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .25
    bump.inputs['Distance'].default_value = .0003
    nt.links.new(tex.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bs.inputs['Normal'])
    return ma


def _curve(name, pts, r, mat, coll, radii=None):
    crv = bpy.data.curves.new(name, 'CURVE')
    crv.dimensions = '3D'
    crv.bevel_depth = r
    crv.bevel_resolution = 3
    crv.twist_mode = 'MINIMUM'
    crv.use_fill_caps = True
    sp = crv.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for i, (p, pt) in enumerate(zip(sp.points, pts)):
        p.co = (*pt, 1.)
        if radii:
            p.radius = radii[i]
    crv.materials.append(mat)
    ob = bpy.data.objects.new(name, crv)
    coll.objects.link(ob)
    return ob


def _child(ob, parent, world):
    """Place at a world matrix and carry it with the parent from now on."""
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted() if parent else Matrix()
    ob.matrix_world = world


def _tag(sc, coll):
    neck = bpy.data.objects.get('PARIS_Brazed neck')
    if not neck:
        return
    M = neck.matrix_world
    d = (M.to_3x3() @ Vector((0, 0, 1))).normalized()
    centre = M.translation + d*.0745
    down = Vector((0, 0, -1)) + d.z*d
    down.normalize()
    hang = centre + down*.0372
    # Clear air under the knot, or no tag at all.
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, *_ = sc.ray_cast(dg, hang + Vector((0, 0, -.004)), Vector((0, 0, -1)), distance=.11)
    print('S2AIR tag hang', tuple(round(c, 4) for c in hang), 'below:', round((loc - hang).length, 3) if hit else 'clear')
    if hit and (loc - hang).length < .095:
        return
    to_cam = sc.camera.matrix_world.translation - hang
    to_cam.z = 0.
    to_cam.normalize()
    side = Vector((0, 0, 1)).cross(to_cam)
    frame = Matrix((to_cam, side, Vector((0, 0, 1)))).transposed().to_4x4()
    frame.translation = hang

    twine = base._mat('S2_Twine', '#8F7F60', 0., .86)
    ring = [centre + .0352*(math.cos(a)*down + math.sin(a)*d.cross(down)) + d*(.0007*math.sin(2.3*a + .4))
            for a in (math.tau*i/40 for i in range(41))]
    loop = _curve('S2_Tag loop', ring, .00055, twine, coll)
    _child(loop, neck, Matrix())

    swing = bpy.data.objects.new('S2_Tag hang', None)
    swing.empty_display_size = .01
    coll.objects.link(swing)
    _child(swing, neck, frame)
    swing.rotation_mode = 'XYZ'

    # Two strands from the knot to the eyelet, not quite alike.
    for k, (off, bow) in enumerate(((.0011, .0016), (-.0009, -.0012))):
        pts = [(bow*math.sin(math.pi*t)*.5, off*(1. - t) + bow*math.sin(math.pi*t), -.027*t) for t in (i/12 for i in range(13))]
        strand = _curve('S2_Tag strand.%d' % k, pts, .00048, twine, coll)
        strand.parent = swing
    knot = _curve('S2_Tag knot', [(0, .0012*math.cos(a), .0005 + .0012*math.sin(a)) for a in (math.tau*i/10 for i in range(11))],
                  .00075, twine, coll)
    knot.parent = swing

    card = bpy.data.objects.new('S2_Tag card', None)
    coll.objects.link(card)
    card.parent = swing
    card.location = (0, 0, -.027)
    card.rotation_mode = 'XYZ'
    card.rotation_euler = (math.radians(3.5), math.radians(-5.), math.radians(27.))

    # Manila card 25 x 50 mm, clipped shoulders, an old curl and one bent corner.
    w, h, nx, nz = .0125, .050, 6, 12
    verts, faces = [], []
    for j in range(nz + 1):
        v = j/nz
        z = .0052 - h*v
        for i in range(nx + 1):
            t = i/nx*2. - 1.
            half = w*min(1., .50 + v*4.6) if v < .11 else w
            y = half*t
            x = .0016*math.sin(math.pi*v*.9)*(1. - .35*t) + .0011*t*t - .0007
            corner = max(0., (t + 1.)*.5 + v - 1.62)
            x += .035*corner*corner
            verts.append((x, y, z))
    for j in range(nz):
        for i in range(nx):
            a = j*(nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new('S2_Tag')
    me.from_pydata(verts, [], faces)
    for poly in me.polygons:
        poly.use_smooth = True
    me.materials.append(_mat_paper())
    sheet = bpy.data.objects.new('S2_Tag', me)
    coll.objects.link(sheet)
    sheet.parent = card
    solid = sheet.modifiers.new('card', 'SOLIDIFY')
    solid.thickness = .00042
    solid.offset = 0.
    sub = sheet.modifiers.new('fibre', 'SUBSURF')
    sub.levels = sub.render_levels = 1
    sub.subdivision_type = 'SIMPLE'
    # Reinforced eyelet: a darker washer and the hole through it.
    patch = base._mat('S2_Eyelet', '#6E5A3C', 0., .7)
    hole = base._mat('S2_Hole', '#060606', 0., .9)
    for name, r0, r1, lift, mat in (('S2_Tag washer', .0021, .0047, .00084, patch), ('S2_Tag hole', 0., .0021, .00089, hole)):
        vs, fs = [], []
        for i in range(20):
            a = math.tau*i/20
            vs.append((lift - .0007, r1*math.cos(a), r1*math.sin(a)))
            vs.append((lift - .0007, r0*math.cos(a), r0*math.sin(a)))
        for i in range(20):
            a, b = 2*i, 2*((i + 1) % 20)
            fs.append((a, b, b + 1, a + 1))
        m2 = bpy.data.meshes.new(name)
        m2.from_pydata(vs, [], fs)
        m2.materials.append(mat)
        o2 = bpy.data.objects.new(name, m2)
        coll.objects.link(o2)
        o2.parent = card

    # Pendulum: across the picture, towards the lens, and a slower twist on
    # the twine. Heavier damping than the hose (card in air), so it rests.
    reach = .072
    kicks, rnd = _kicks(7741, 'l', .104, .005, 30., skip=(0, 4, 6))
    across = _ring(2.25, .085, kicks, rnd, .03)
    _key(swing, 'rotation_euler', across, 0)
    _say('tag across', across, reach*3120.)
    kicks, rnd = _kicks(3313, 'l', .040, .003, 30., skip=(0, 4, 5, 6))
    _key(swing, 'rotation_euler', _ring(2.4, .09, kicks, rnd, .03), 1)
    kicks, rnd = _kicks(9127, 'l', .45, .03, 26., skip=(0, 4, 6))
    twist = _ring(1.25, .14, kicks, rnd, .05)
    _key(card, 'rotation_euler', twist, 2, 1., card.rotation_euler[2])
    _say('tag twist', twist, .0125*3120.*.45)


# ---------------------------------------------------------- the spare lead
def _spare(sc, coll):
    cam = sc.camera.matrix_world
    dg = bpy.context.evaluated_depsgraph_get()
    # The tie on the laced harness below the motor, as the lens sees it.
    aim = Vector((35.2816, -.1757, .5347))
    ray = (aim - cam.translation).normalized()
    hit, loc, _n, _i, ob, _m = sc.ray_cast(dg, cam.translation, ray)
    if not hit or 'harness' not in ob.name.lower() or (loc - aim).length > .03:
        print('S2AIR spare lead: harness not found where expected, left out')
        return
    carrier = ob.original.parent
    right = (cam.to_3x3() @ Vector((1, 0, 0))).normalized()
    root = loc + ray*.0035
    out = (right*.80 - ray*.42 + Vector((0, 0, -.40))).normalized()
    side = out.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(out)
    frame = Matrix((out, side, up)).transposed().to_4x4()
    frame.translation = root
    hold = bpy.data.objects.new('S2_Spare root', None)
    coll.objects.link(hold)
    _child(hold, carrier, frame)

    length = .066
    pts, radii = [], []
    for i in range(25):
        s = i/24
        x = length*s
        pts.append((x*(1. - .10*s*s), .0045*math.sin(2.4*s)*s, -.0105*s*s + .0028*math.sin(3.1*s)))
        radii.append(1.)
    lead = _curve('S2_Spare lead', pts, .00165, base._mat('S2_Lead', '#55584F', 0., .42), coll, radii)
    lead.parent = hold
    lead.rotation_mode = 'XYZ'
    tape = bpy.data.materials.get('PARIS_cloth tape') or base._mat('S2_End tape', '#B79A62', 0., .8)
    wrap = _curve('S2_Spare end', pts[-5:], .0026, tape, coll, [1., 1.06, .97, 1.08, .9])
    wrap.parent = lead
    core = _curve('S2_Spare core', [pts[-1], tuple(Vector(pts[-1]) + (Vector(pts[-1]) - Vector(pts[-2])).normalized()*.0022)],
                  .0011, base._mat('S2_Strand', '#8C6A45', .9, .45), coll)
    core.parent = lead

    kicks, rnd = _kicks(6217, 'v', .078, .012, 16., skip=(1, 4))
    nod = _ring(5.6, .10, kicks, rnd, .09)
    _key(lead, 'rotation_euler', nod, 1)
    _say('lead nod', nod, length*3120.)
    kicks, rnd = _kicks(8839, 'l', .045, .012, 16., skip=(0, 4, 6))
    wag = _ring(4.4, .08, kicks, rnd, .09)
    _key(lead, 'rotation_euler', wag, 2)
    _say('lead wag', wag, length*3120.*.6)


def apply(sc):
    coll = bpy.data.collections.get('PARIS') or sc.collection
    now = sc.frame_current
    sc.frame_set(42)
    for part in (_hose, lambda: _tag(sc, coll), lambda: _spare(sc, coll)):
        try:
            part()
        except Exception as err:
            print('S2AIR part failed and was left out: %r' % (err,))
    sc.frame_set(now)
