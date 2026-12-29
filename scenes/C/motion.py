"""Secondary motion pass for "The last white cloud".

Everything in this set already rides the air rig (BASE_AIR) or is keyed by its builder, so this pass adds
only what nobody owns and what the real place would have:
  1. exhaust: the faint brown smoke of the four early Olympus engines, streaming and tumbling aft
     (animated 4D noise, linear keys with linear extrapolation: a function of the frame alone);
  2. ships: a few vessels with their wakes on the Atlantic, ten kilometres down, parented to the air rig so
     that they slide aft with the sea at ground speed: the slowest rank, and a measure of the distance down.
No handlers, no drivers, no simulation.
"""
import bpy, math, random
from mathutils import Vector, Matrix

TAG = 'Air_'


def _mat(name):
    m = bpy.data.materials.get(name)
    if m: bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name); m.use_nodes = True
    t = m.node_tree; t.nodes.clear()
    return m, t


def _lin(tree, sock, v0, per_frame):
    """sock = v0 + frame*per_frame for ever."""
    sock.default_value = v0 + per_frame
    sock.keyframe_insert('default_value', frame=1)
    sock.default_value = v0 + 217 * per_frame
    sock.keyframe_insert('default_value', frame=217)
    for fc in tree.animation_data.action.fcurves:
        fc.extrapolation = 'LINEAR'
        for k in fc.keyframe_points: k.interpolation = 'LINEAR'


def _collection(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    return c


# ----------------------------------------------------------------------------------------------- exhaust
def _smoke_material(i):
    m, t = _mat(TAG + 'Exhaust_%d' % i)
    N = t.nodes; L = t.links
    tc = N.new('ShaderNodeTexCoord')
    mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, .055, 1.0)
    L.new(tc.outputs['Object'], mp.inputs['Vector'])
    nz = N.new('ShaderNodeTexNoise'); nz.noise_dimensions = '4D'
    nz.inputs['Scale'].default_value = 1.7; nz.inputs['Detail'].default_value = 5.0
    nz.inputs['Roughness'].default_value = .62; nz.inputs['Distortion'].default_value = .35
    L.new(mp.outputs['Vector'], nz.inputs['Vector'])
    _lin(t, nz.inputs['W'], 3.1 * i, .085 + .011 * i)          # each pipe tumbles at its own rate
    ramp = N.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = .28; ramp.color_ramp.elements[1].position = .80
    L.new(nz.outputs['Fac'], ramp.inputs['Fac'])
    # soft silhouette: opaque where the tube faces the lens, nothing at its rim
    lw = N.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = .5
    inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    L.new(lw.outputs['Facing'], inv.inputs[1])
    edge = N.new('ShaderNodeMath'); edge.operation = 'POWER'; edge.inputs[1].default_value = 2.2
    L.new(inv.outputs[0], edge.inputs[0])
    # along the trail: thin at the lip, fullest a few metres aft, dispersing far behind (vertex colour r)
    at = N.new('ShaderNodeAttribute'); at.attribute_name = 'air_len'
    a1 = N.new('ShaderNodeMath'); a1.operation = 'MULTIPLY'
    L.new(ramp.outputs['Color'], a1.inputs[0]); L.new(edge.outputs[0], a1.inputs[1])
    a2 = N.new('ShaderNodeMath'); a2.operation = 'MULTIPLY'
    L.new(a1.outputs[0], a2.inputs[0]); L.new(at.outputs['Fac'], a2.inputs[1])
    a3 = N.new('ShaderNodeMath'); a3.operation = 'MULTIPLY'; a3.inputs[1].default_value = .5
    a3.label = a3.name = 'Air smoke density'
    L.new(a2.outputs[0], a3.inputs[0])
    dif = N.new('ShaderNodeBsdfDiffuse'); dif.inputs['Color'].default_value = (.12, .10, .085, 1)
    tr = N.new('ShaderNodeBsdfTransparent')
    mix = N.new('ShaderNodeMixShader')
    L.new(a3.outputs[0], mix.inputs['Fac']); L.new(tr.outputs[0], mix.inputs[1]); L.new(dif.outputs[0], mix.inputs[2])
    out = N.new('ShaderNodeOutputMaterial'); L.new(mix.outputs[0], out.inputs['Surface'])
    return m


def _exhaust():
    root = None
    noz = [o for o in bpy.data.objects if o.type == 'MESH' and 'nozzle' in o.name.lower()]
    if not noz: return 0
    root = noz[0].parent
    col = _collection(TAG + 'MOTION')
    n = 0
    # one pair of pipes per side, whatever number of nozzle parts the wing package has by now
    sides = {}
    for o in noz:
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        key = -1 if sum(p.x for p in pts) < 0 else 1
        sides.setdefault(key, []).extend(pts)
    for key in sorted(sides):
        pts = sides[key]
        xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
        cx = .5 * (min(xs) + max(xs)); cz = .5 * (min(zs) + max(zs)); y0 = max(ys)
        half = min(.75, .25 * (max(xs) - min(xs)))
        print('MOTION exhaust side %+d at x %.2f y %.2f z %.2f half %.2f' % (key, cx, y0, cz, half))
        for s in (-1, 1):
            rnd = random.Random(n * 7 + 3)
            rings = 40; seg = 20; length = 95.0
            verts = []; faces = []; lens = []
            for r in range(rings):
                u = r / (rings - 1)
                y = y0 - .15 + length * u ** 1.5
                rad = .50 + 2.6 * u ** .8
                # the trail sinks slightly below the flight path and wanders
                dz = -.9 * u ** 1.3 + .25 * math.sin(u * 9 + n) * u
                dx = .35 * math.sin(u * 7 + 2 * n) * u
                for k in range(seg):
                    a = math.tau * k / seg
                    verts.append((cx + s * half + dx + rad * math.cos(a), y, cz + dz + rad * .85 * math.sin(a)))
                lens.append(min(1.0, u / .035) * (1 - u) ** 1.6)
            for r in range(rings - 1):
                for k in range(seg):
                    a = r * seg + k; b = r * seg + (k + 1) % seg
                    faces.append((a, b, b + seg, a + seg))
            me = bpy.data.meshes.new(TAG + 'Exhaust_%d' % n); me.from_pydata(verts, [], faces)
            at = me.attributes.new('air_len', 'FLOAT', 'POINT')
            for vi in range(len(verts)): at.data[vi].value = lens[vi // seg]
            for p in me.polygons: p.use_smooth = True
            me.materials.append(_smoke_material(n))
            ob = bpy.data.objects.new(TAG + 'Exhaust_%d' % n, me); col.objects.link(ob)
            ob.visible_shadow = False; ob.visible_glossy = False
            if root is not None:
                ob.parent = root; ob.matrix_parent_inverse = root.matrix_world.inverted()
            n += 1
    return n


# ------------------------------------------------------------------------------------------------- ships
def _wake_material():
    m, t = _mat(TAG + 'Wake')
    N = t.nodes; L = t.links
    at = N.new('ShaderNodeAttribute'); at.attribute_name = 'air_a'
    tc = N.new('ShaderNodeTexCoord')
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = .02; nz.inputs['Detail'].default_value = 4
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    mr = N.new('ShaderNodeMapRange'); mr.inputs[1].default_value = .3; mr.inputs[2].default_value = .7
    mr.inputs[3].default_value = .55; mr.inputs[4].default_value = 1.0
    L.new(nz.outputs['Fac'], mr.inputs[0])
    mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'
    L.new(at.outputs['Fac'], mul.inputs[0]); L.new(mr.outputs[0], mul.inputs[1])
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (.30, .42, .58, 1)
    em.inputs['Strength'].default_value = .42; em.name = 'Air wake light'
    tr = N.new('ShaderNodeBsdfTransparent'); mix = N.new('ShaderNodeMixShader')
    L.new(mul.outputs[0], mix.inputs['Fac']); L.new(tr.outputs[0], mix.inputs[1]); L.new(em.outputs[0], mix.inputs[2])
    out = N.new('ShaderNodeOutputMaterial'); L.new(mix.outputs[0], out.inputs['Surface'])
    m.cycles.emission_sampling = 'NONE'
    return m


def _hull_material():
    m, t = _mat(TAG + 'Hull')
    N = t.nodes; L = t.links
    at = N.new('ShaderNodeAttribute'); at.attribute_name = 'air_a'
    ramp = N.new('ShaderNodeValToRGB'); ramp.color_ramp.interpolation = 'CONSTANT'
    ramp.color_ramp.elements[0].color = (.045, .06, .085, 1); ramp.color_ramp.elements[1].color = (.26, .30, .36, 1)
    ramp.color_ramp.elements[1].position = .5
    L.new(at.outputs['Fac'], ramp.inputs['Fac'])
    em = N.new('ShaderNodeEmission'); L.new(ramp.outputs['Color'], em.inputs['Color']); em.inputs['Strength'].default_value = .55
    out = N.new('ShaderNodeOutputMaterial'); L.new(em.outputs[0], out.inputs['Surface'])
    m.cycles.emission_sampling = 'NONE'
    return m


def _ship_mesh(name, length, beam, wake, seed):
    """Local x: astern. z up. The vessel's bow at x=-length, stern at 0, wake from 0 to `wake`."""
    rnd = random.Random(seed)
    V = []; F = []; A = []; MI = []

    def quad_strip(pts_l, pts_r, alpha, mat):
        base = len(V)
        for (l, r, a) in zip(pts_l, pts_r, alpha):
            V.extend([l, r]); A.extend([a, a])
        for i in range(len(pts_l) - 1):
            b = base + 2 * i; F.append((b, b + 1, b + 3, b + 2)); MI.append(mat)

    # turbulent wake: three lanes across so that the edges fade (centre alpha, edge 0)
    n = 48
    bend = rnd.uniform(-.00009, .00009)
    def centre(s): return (s, bend * s * s + 6 * math.sin(s * .004 + seed), 0.0)
    for lane in (-1, 1):
        Lp = []; Rp = []; Al = []
        for i in range(n):
            u = i / (n - 1); s = wake * u
            w = beam * (.40 + 1.1 * u ** .6)
            c = centre(s)
            Lp.append((c[0], c[1], 0)); Rp.append((c[0], c[1] + lane * w, 0))
            Al.append(.42 * (1 - u) ** 1.7 * min(1, u / .01 + .6))
        base = len(V)
        for i in range(n):
            V.extend([Lp[i], Rp[i]]); A.extend([Al[i], 0.0])
        for i in range(n - 1):
            b = base + 2 * i; F.append((b, b + 1, b + 3, b + 2)); MI.append(0)
    # Kelvin arms: two thin feathered lines at 19.5 degrees, from the bow
    for lane in (-1, 1):
        m_ = 24; base = len(V)
        for i in range(m_):
            u = i / (m_ - 1); s = -length + (wake * .42) * u
            y = lane * (beam * .5 + (s + length) * math.tan(math.radians(19.5)))
            w = beam * (.35 + 1.6 * u)
            a = .07 * (1 - u) ** 1.5
            V.extend([(s, y - lane * w * .3, 0), (s, y, 0), (s, y + lane * w, 0)]); A.extend([0.0, a, 0.0])
        for i in range(m_ - 1):
            b = base + 3 * i
            F.append((b, b + 1, b + 4, b + 3)); MI.append(0)
            F.append((b + 1, b + 2, b + 5, b + 4)); MI.append(0)
    # hull: a pointed plan form just above the water, a pale deckhouse aft
    hb = beam * .5; base = len(V)
    hull = [(-length, 0), (-length * .86, hb * .8), (-length * .7, hb), (0, hb * .92), (0, -hb * .92),
            (-length * .7, -hb), (-length * .86, -hb * .8)]
    V.extend([(x, y, 4.0) for x, y in hull]); A.extend([0.0] * len(hull)); F.append(tuple(range(base, base + len(hull)))); MI.append(1)
    base = len(V)
    hx0, hx1 = -length * .22, -length * .06
    V.extend([(hx0, -hb * .7, 6), (hx1, -hb * .7, 6), (hx1, hb * .7, 6), (hx0, hb * .7, 6)]); A.extend([1.0] * 4)
    F.append((base, base + 1, base + 2, base + 3)); MI.append(1)
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F)
    at = me.attributes.new('air_a', 'FLOAT', 'POINT')
    for i, a in enumerate(A): at.data[i].value = a
    for p, mi in zip(me.polygons, MI): p.material_index = mi
    return me


def _sea_hit(sc, cam, u, v):
    """World point where the view ray through screen (u,v) (from the top left) meets the sea."""
    dg = bpy.context.evaluated_depsgraph_get()
    mw = cam.matrix_world
    f = cam.data.lens; sw = cam.data.sensor_width
    d = Vector(((u - .5) * sw / f, (.5 - v) * sw / f * 9 / 16, -1.0))
    d = (mw.to_3x3() @ d).normalized()
    org = mw.translation.copy()
    for _ in range(60):
        ok, loc, nor, idx, ob, _m = sc.ray_cast(dg, org, d, distance=4.0e5)
        if not ok: return None
        if ob.name.upper().startswith('SEA'):
            return loc, nor
        org = loc + d * .5
    return None


def _ships():
    sc = bpy.context.scene
    air = bpy.data.objects.get('BASE_AIR')
    if air is None: return 0
    col = _collection(TAG + 'MOTION')
    wake_m = _wake_material(); hull_m = _hull_material()
    # camera, frame at which the vessel sits at (u, v), heading on the sea (deg), length, beam, wake
    plan = [('CAM_S1', 62, .80, .74, 205, 170, 26, 1500),
            ('CAM_S1', 30, .30, .46, 60, 60, 11, 600),
            ('CAM_S2', 44, .21, .60, 150, 160, 26, 2200),
            ('CAM_S3', 50, .80, .66, 250, 120, 18, 1000),
            ('CAM_S3', 20, .40, .93, 20, 50, 10, 450)]
    keep = sc.frame_current
    n = 0
    for i, (cn, fr, u, v, head, ln, bm, wk) in enumerate(plan):
        try:
            cam = bpy.data.objects.get(cn)
            if cam is None: continue
            sc.frame_set(fr)
            hit = _sea_hit(sc, cam, u, v)
            if hit is None: continue
            loc, nor = hit
            if nor.z < 0: nor = -nor
            z = nor.normalized()
            x = Vector((math.cos(math.radians(head)), math.sin(math.radians(head)), 0.0))
            x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
            M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = loc + z * 25.0
            me = _ship_mesh(TAG + 'Ship_%d' % i, ln, bm, wk, 11 + 5 * i)
            me.materials.append(wake_m); me.materials.append(hull_m)
            ob = bpy.data.objects.new(TAG + 'Ship_%d' % i, me); col.objects.link(ob)
            ob.parent = air; ob.matrix_parent_inverse = Matrix.Identity(4)
            ob.matrix_basis = air.matrix_world.inverted() @ M
            ob.visible_shadow = False; ob.visible_diffuse = False
            n += 1
        except Exception as e:
            print('MOTION ship %d skipped: %s' % (i, e))
    sc.frame_set(keep)
    return n


def apply():
    """Make the set that is in the scene move."""
    for o in [o for o in bpy.data.objects if o.name.startswith(TAG)]:
        bpy.data.objects.remove(o)
    for name, fn in (('exhaust smoke trails (tumbling 4D noise, per pipe)', _exhaust),
                     ('ships with wakes riding the sea at ground speed', _ships)):
        try:
            n = fn()
            print('MOTION %s: %d objects' % (name, n))
        except Exception as e:
            import traceback; traceback.print_exc()
            print('MOTION %s failed: %s' % (name, e))
