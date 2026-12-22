"""Motion and simulation for the film. Blender 4.5 LTS."""
import math
import random
import time
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils import noise as _mn


def _link(ob, collection=None):
    (collection if collection is not None else bpy.context.scene.collection).objects.link(ob)
    return ob


def _mesh_obj(name, verts, faces=(), collection=None, smooth=False, material=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(float(c) for c in v) for v in verts], [], [tuple(int(i) for i in f) for f in faces])
    me.update()
    if smooth and len(me.polygons):
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    if material is not None:
        me.materials.append(material)
    return _link(bpy.data.objects.new(name, me), collection)


def _drop(ob):
    data = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    try:
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Curve):
                bpy.data.curves.remove(data)
    except Exception:
        pass


def _world_copy(ob, k=1.0):
    """A temporary mesh copy of an object as it is after its modifiers, in world coordinates times k."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, depsgraph=dg)
    me.transform(Matrix.Scale(k, 4) @ ev.matrix_world)
    me.update()
    return _link(bpy.data.objects.new('SIM_tmp_' + ob.name, me))


def _box(name, sx, sy, sz):
    x, y, z = sx / 2, sy / 2, sz / 2
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return _mesh_obj(name, v, f)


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


def _say(what, t0, **kw):
    print('SIM %s: %s (%.1f s)' % (what, ', '.join('%s %s' % (k, v) for k, v in kw.items()), time.time() - t0), flush=True)
CLOTH = dict(   # mass per vertex, stiffness against stretching, shearing and bending, damping
    silk=dict(mass=.15, tension=5, shear=5, bend=.05, damp=0),
    cotton=dict(mass=.3, tension=15, shear=15, bend=.5, damp=5),
    towel=dict(mass=.45, tension=20, shear=15, bend=1.5, damp=5),
    canvas=dict(mass=.5, tension=40, shear=40, bend=5, damp=8),      # tarpaulin, awning, sailcloth
    denim=dict(mass=1.0, tension=40, shear=40, bend=10, damp=25),
    leather=dict(mass=.4, tension=80, shear=80, bend=150, damp=25),
    plastic=dict(mass=.2, tension=30, shear=30, bend=.3, damp=2),    # a thin plastic sheet or bag
    wet=dict(mass=.5, tension=12, shear=6, bend=.03, damp=8),        # wet cloth, boiled dough: limp, clings
)


def _cloth_sim(verts, faces, pins, colliders, cfg, frames, record, wind=None, gust=0.0, period=36, selfcol=True,
               dmin=.004, stages=(), gravity=1.0, quality=8):
    """Run one cloth simulation on a temporary mesh given in world coordinates; returns {frame: (N, 3) array}.
    stages: [(last frame, (N, 3) array)]: the pinned vertices are moved from the start shape to each array in turn."""
    sc = bpy.context.scene
    ob = _mesh_obj('SIM_cloth_tmp', verts, faces)
    if pins is not None and len(pins):
        ob.vertex_groups.new(name='SIM_pin').add([int(i) for i in pins], 1.0, 'REPLACE')
    if stages:
        ob.shape_key_add(name='Basis')
        kbs = []
        for i, (f_end, co) in enumerate(stages):
            kb = ob.shape_key_add(name='st%d' % i)
            kb.data.foreach_set('co', np.asarray(co, np.float32).ravel())
            kbs.append((kb, int(f_end)))
        for i, (kb, f_end) in enumerate(kbs):
            kb.value = 0.0
            kb.keyframe_insert('value', frame=1 if i == 0 else kbs[i - 1][1])
            kb.value = 1.0
            kb.keyframe_insert('value', frame=f_end)
            if i + 1 < len(kbs):
                kb.value = 0.0
                kb.keyframe_insert('value', frame=kbs[i + 1][1])
        for fc in _fcurves(ob.data.shape_keys):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    mod = ob.modifiers.new('SIM_cloth', 'CLOTH')
    s = mod.settings
    s.quality = quality
    s.mass = cfg['mass']
    s.tension_stiffness = s.compression_stiffness = cfg['tension']
    s.shear_stiffness, s.bending_stiffness = cfg['shear'], cfg['bend']
    s.tension_damping = s.compression_damping = s.shear_damping = cfg.get('damp', 5)
    s.bending_damping = .5
    s.air_damping = cfg.get('air', 1.0)
    if pins is not None and len(pins):
        s.vertex_group_mass = 'SIM_pin'
        s.pin_stiffness = 1.0
    s.effector_weights.gravity = gravity
    cs = mod.collision_settings
    cs.use_collision = bool(colliders)
    cs.distance_min = dmin
    cs.collision_quality = 4
    cs.friction = cfg.get('friction', 12)
    cs.use_self_collision = bool(selfcol)
    cs.self_distance_min = dmin
    cs.self_friction = 5
    mod.point_cache.frame_start, mod.point_cache.frame_end = 1, frames + 1
    for c in colliders:
        c.modifiers.new('SIM_col', 'COLLISION')
        c.collision.thickness_outer = dmin
        c.collision.cloth_friction = cfg.get('friction', 12)
        c.collision.damping = .4
    wobj = None
    if wind is not None and Vector(wind).length > 1e-6:
        w = Vector(wind)
        bpy.ops.object.effector_add(type='WIND', location=(0, 0, 0))
        wobj = bpy.context.object
        wobj.name = 'SIM_wind'
        wobj.rotation_euler = w.to_track_quat('Z', 'Y').to_euler()
        wobj.field.flow = 0.0
        wobj.field.noise = 0.0
        st = w.length * 100.0
        wobj.field.strength = st
        if gust:
            for f in range(1, frames + 2, 2):
                wobj.field.strength = st * (1.0 + gust * math.sin(2 * math.pi * f / period) + .35 * gust * math.sin(4 * math.pi * f / period + 1.3))
                wobj.field.keyframe_insert('strength', frame=f)
    out, f_keep, n = {}, sc.frame_current, len(verts)
    for f in range(1, frames + 1):
        sc.frame_set(f)
        if f in record:
            dg = bpy.context.evaluated_depsgraph_get()
            a = np.empty(n * 3, np.float32)
            ob.evaluated_get(dg).data.vertices.foreach_get('co', a)
            out[f] = a.reshape(-1, 3).astype(np.float64)
    if wobj is not None:
        bpy.data.objects.remove(wobj, do_unlink=True)
    _drop(ob)
    sc.frame_set(f_keep)
    return out


def _grid(sx, sy, nx, ny):
    xs, ys = np.linspace(-sx / 2, sx / 2, nx + 1), np.linspace(-sy / 2, sy / 2, ny + 1)
    X, Y = np.meshgrid(xs, ys)                                  # row j (y), column i (x): index j * (nx + 1) + i
    v = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
    faces = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]
    uv = np.stack([(X.ravel() + sx / 2) / sx, (Y.ravel() + sy / 2) / sy], 1)
    return v, faces, uv


def _pins(pin, uv, nx, ny):
    if pin is None:
        return []
    u, v = uv[:, 0], uv[:, 1]
    eu, ev = .5 / nx, .5 / ny
    if callable(pin):
        return [i for i in range(len(u)) if pin(float(u[i]), float(v[i]))]
    if isinstance(pin, str):
        m = {'top': v > 1 - ev, 'bottom': v < ev, 'left': u < eu, 'right': u > 1 - eu,
             'corners': ((u < eu) | (u > 1 - eu)) & ((v < ev) | (v > 1 - ev)),
             'top_corners': ((u < eu) | (u > 1 - eu)) & (v > 1 - ev),
             'edges': (u < eu) | (u > 1 - eu) | (v < ev) | (v > 1 - ev),
             'ends': (u < eu) | (u > 1 - eu)}[pin]
        return [int(i) for i in np.nonzero(m)[0]]
    idx = set()
    for pu, pv in pin:                                          # points given as (u, v): the nearest few vertices
        d = (u - pu) ** 2 * (nx * nx) + (v - pv) ** 2 * (ny * ny)
        idx.update(int(i) for i in np.nonzero(d <= 1.3)[0])
    return sorted(idx)


def _loop_keys(ob, shapes, step, start=1):
    """shapes[0] is the mesh as it is; the others become shape keys whose values are keyed on every frame so that the
    mesh passes smoothly through all shapes and back to the first, for ever (Catmull-Rom weights, Cycles modifier)."""
    n = len(shapes)
    if n < 2:
        return
    if ob.data.shape_keys is None:
        ob.shape_key_add(name='Basis')
    kbs = []
    for i in range(1, n):
        kb = ob.shape_key_add(name='SIM_flutter_%d' % i)
        kb.data.foreach_set('co', np.asarray(shapes[i], np.float32).ravel())
        kb.slider_min, kb.slider_max = -1.0, 2.0
        kbs.append(kb)
    period = n * step
    for t in range(period + 1):
        u = (t % period) / step
        i0, f = int(math.floor(u)), u - math.floor(u)
        w = [0.0] * n
        for j, wt in ((i0 - 1, (-f ** 3 + 2 * f * f - f) / 2), (i0, (3 * f ** 3 - 5 * f * f + 2) / 2),
                      (i0 + 1, (-3 * f ** 3 + 4 * f * f + f) / 2), (i0 + 2, (f ** 3 - f * f) / 2)):
            w[j % n] += wt
        for i, kb in enumerate(kbs, 1):
            kb.value = w[i]
            kb.keyframe_insert('value', frame=start + t)
    for kb in kbs:
        kb.value = 0.0
    for fc in _fcurves(ob.data.shape_keys):
        if 'SIM_flutter' in fc.data_path:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            if not fc.modifiers:
                fc.modifiers.new('CYCLES')


def drape(name, size=(1.0, .7), location=(0, 0, 1.0), rotation=(0, 0, 0), over=(), pin=None, ground=None,
          cloth='cotton', frames=70, cells=None, thickness=.0008, wind=None, flutter=0, step=6, gust=.6, crumple=.01,
          seed=0, collection=None, material=None, self_collision=True, subdivide=1):
    """A rectangular sheet of cloth that fell where you let it go: a towel over a rail, a rag on a bench, a tarp over
    crates, a tablecloth, a sagging awning, a curtain, laundry on a line. It is simulated for `frames` frames and
    the result is a plain mesh (with a Solidify modifier for thickness and a UV map over the sheet).

    size       width (local X) and length (local Y) of the sheet
    location, rotation   where the flat sheet starts (its centre, Euler angles). Start it just above what it falls
               on; for something that hangs, start it vertical: rotation=(pi/2, 0, 0) puts local Y up
    over       the objects it falls on or against (exact colliders); ground: a floor height, or None
    pin        what holds it: None (it falls free), 'top' (the +Y edge: curtain, hanging towel), 'top_corners'
               (laundry on two pegs), 'corners' (an awning on four poles), 'ends' (both X edges: a banner),
               'edges', a list of (u, v) points in 0..1, or a function (u, v) -> bool
    cloth      a key of sim.CLOTH: silk, cotton, towel, canvas, denim, leather, plastic, wet; or a dict of your own
    wind       a vector; its length is roughly metres per second (2: a breeze, 6: strong). It pushes the cloth while
               it settles, so an awning bellies and a curtain leans
    flutter    0: a still cloth. N (5 to 8): after settling, N more shapes are taken `step` frames apart in a
               gusting wind and stored as shape keys with keyframes: the cloth moves for ever on the farm, with a
               period of N * step frames (default wind when none is given: 2.5 against the sheet's face)
    cells      cells along the longer side (default 60 per metre, 36 to 150). Folds need 8 cells across
    Cost (measured): 30 x 57 cells 5 s; 120 x 78 cells 19 s; 132 x 114 cells 33 s; 72 x 102 cells with six flutter
    shapes 18 s. Nothing at render time beyond the faces; about 0.4 MB in the file for a sheet with six shapes.
    Measured motion with the default wind: a curtain pinned along its top 36 mm, a pegged cloth 8 mm, a free
    flag 0.8 m; for more, pass a stronger wind (not tested above 2.5 m/s). Returns the object."""
    t0 = time.time()
    sx, sy = size
    big = max(sx, sy)
    if cells is None:
        cells = int(min(150, max(36, big * 60)))
    nx, ny = max(4, int(round(cells * sx / big))), max(4, int(round(cells * sy / big)))
    k = 1.0 if big >= .6 else min(20.0, .8 / big)
    M = Matrix.LocRotScale(Vector(location), Euler(rotation), None)
    local, faces, uv = _grid(sx, sy, nx, ny)
    if crumple:
        off = Vector((seed * 3.1 + .7, seed * 1.7, 0))
        local[:, 2] = [crumple * big * _mn.noise(Vector((p[0] * 3.0 / big, p[1] * 3.0 / big, 0)) + off) for p in local]
    Mn = np.array(M)
    world = (local @ Mn[:3, :3].T + Mn[:3, 3]) * k
    pins = _pins(pin, uv, nx, ny)
    temps = []
    for c in over:
        try:
            temps.append(_world_copy(c, k))
        except Exception as e:
            print('SIM drape: collider %s left out (%s)' % (c.name, e))
    if ground is not None:
        g = _box('SIM_ground', 600.0, 600.0, 2.0)
        g.location = (0, 0, float(ground) * k - 1.0)
        temps.append(g)
    cfg = CLOTH[cloth] if isinstance(cloth, str) else dict(CLOTH['cotton'], **cloth)
    if flutter and wind is None:
        wind = tuple(M.to_3x3() @ Vector((0, 0, 2.5)))
    total = frames + max(0, flutter - 1) * step
    rec = [frames + i * step for i in range(max(1, flutter))]
    got = _cloth_sim(world, faces, pins, temps, cfg, total, set(rec), wind=wind, gust=gust if flutter else 0.0,
                     period=max(2, flutter) * step, selfcol=self_collision, dmin=.004 if k == 1.0 else .006)
    for t in temps:
        _drop(t)
    Mi = np.array(M.inverted())
    shapes = [(got[f] / k) @ Mi[:3, :3].T + Mi[:3, 3] for f in rec]
    ob = _mesh_obj(name, shapes[0], faces, collection=collection, smooth=True, material=material)
    uvl = ob.data.uv_layers.new(name='UVMap')
    li = np.empty(len(ob.data.loops), np.int32)
    ob.data.loops.foreach_get('vertex_index', li)
    uvl.data.foreach_set('uv', uv[li].astype(np.float32).ravel())
    if pins:
        ob.vertex_groups.new(name='SIM_pin').add(pins, 1.0, 'REPLACE')
    ob.matrix_world = M
    if flutter:
        _loop_keys(ob, shapes, step)
    if subdivide:
        sub = ob.modifiers.new('SIM_subdiv', 'SUBSURF')
        sub.levels = sub.render_levels = int(subdivide)
    if thickness:
        so = ob.modifiers.new('SIM_thick', 'SOLIDIFY')
        so.thickness, so.offset = thickness, 0.0
    move = float(np.abs(np.array(shapes) - np.mean(shapes, 0)).max()) * 2 if flutter else 0.0
    _say('drape', t0, name=name, cells='%dx%d' % (nx, ny), pinned=len(pins), frames=total, flutter_moves_mm='%.0f' % (move * 1000))
    return ob


def flutter(ob, wind=None, gust=.6, shapes=6, step=6, over=(), ground=None, cloth='cotton', warm=36, pin=None, start=1):
    """Make a cloth mesh you built yourself move in the wind on the farm: its present shape is taken as the cloth at
    rest, a short simulation in a gusting wind gives `shapes` shapes `step` frames apart, and they are stored as
    shape keys keyed to loop for ever (period shapes * step frames). The object must be a mesh without shape keys;
    modifiers such as Solidify stay. What holds the cloth: the vertex group `SIM_pin` if it has one (drape() leaves
    it), else `pin`, a function of the world position (x, y, z) -> bool, else the highest 4 % of its vertices.
    wind: as in drape(); default 2.5 along world +Y. Cost (measured): 1.6 s for 1,100 vertices. Returns the object."""
    t0 = time.time()
    bpy.context.view_layer.update()
    me = ob.data
    n = len(me.vertices)
    local = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', local)
    local = local.reshape(-1, 3).astype(np.float64)
    M = np.array(ob.matrix_world)
    world = local @ M[:3, :3].T + M[:3, 3]
    big = float((world.max(0) - world.min(0)).max())
    k = 1.0 if big >= .6 else min(20.0, .8 / max(big, 1e-3))
    faces = [tuple(p.vertices) for p in me.polygons]
    vg = ob.vertex_groups.get('SIM_pin')
    if vg is not None:
        pins = [v.index for v in me.vertices if any(g.group == vg.index and g.weight > .5 for g in v.groups)]
    elif pin is not None:
        pins = [i for i in range(n) if pin(*world[i])]
    else:
        zc = np.quantile(world[:, 2], .96)
        pins = [int(i) for i in np.nonzero(world[:, 2] >= zc)[0]]
    temps = []
    for c in over:
        try:
            temps.append(_world_copy(c, k))
        except Exception as e:
            print('SIM flutter: collider %s left out (%s)' % (c.name, e))
    if ground is not None:
        g = _box('SIM_ground', 600.0, 600.0, 2.0)
        g.location = (0, 0, float(ground) * k - 1.0)
        temps.append(g)
    cfg = CLOTH[cloth] if isinstance(cloth, str) else dict(CLOTH['cotton'], **cloth)
    rec = [warm + i * step for i in range(shapes)]
    got = _cloth_sim(world * k, faces, pins, temps, cfg, rec[-1], set(rec), wind=wind if wind is not None else (0, 2.5, 0), gust=gust,
                     period=shapes * step, selfcol=False, dmin=.004 if k == 1.0 else .006)
    for t in temps:
        _drop(t)
    Mi = np.array(ob.matrix_world.inverted())
    sh = [(got[f] / k) @ Mi[:3, :3].T + Mi[:3, 3] for f in rec]
    me.vertices.foreach_set('co', np.asarray(sh[0], np.float32).ravel())
    me.update()
    _loop_keys(ob, sh, step, start)
    _say('flutter', t0, name=ob.name, vertices=n, pinned=len(pins), moves_mm='%.0f' % (float(np.abs(np.array(sh) - np.mean(sh, 0)).max()) * 2000))
    return ob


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
