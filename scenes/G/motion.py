"""motion.py (mo2): secondary motion for "The yellow square".

Everything here is baked to plain keyframes on frames 1..216 (a function of the frame number only), or is an
F-curve Noise modifier. No handlers, no drivers, no simulations. Objects that already carry an animation are
left alone; cameras and the contract's actions are not touched.

The idea of the pass: the hull is under thrust. What is soft or sprung answers it: blanket panels on the
descent stage rock and throw their glints, the contact probes whip, hoses, tethers and headset leads hang
and swing against the deceleration, flight-director needles hunt, a loom by the keypad quivers.
"""
import bpy, math, random, re
from mathutils import Matrix, Vector

F0, F1 = 1, 216
EULER = {'XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX'}


def _animated(o):
    a = o.animation_data
    if a and (a.action or len(a.drivers)):
        return True
    d = getattr(o, 'data', None)
    a = getattr(d, 'animation_data', None) if d is not None else None
    if a and a.action:
        return True
    sk = getattr(d, 'shape_keys', None) if d is not None else None
    if sk and sk.animation_data and sk.animation_data.action:
        return True
    return False


def _free(o):
    """True when neither the object nor a camera/armature relation says 'hands off'."""
    if o.type in ('CAMERA', 'LIGHT', 'ARMATURE') or _animated(o):
        return False
    if o.rotation_mode not in EULER:
        o.rotation_mode = 'XYZ'          # RNA converts the stored pose; the rest pose is unchanged
    return o.rotation_mode in EULER


def _find(pattern, types=None):
    rx = re.compile(pattern)
    out = [o for o in bpy.data.objects if rx.match(o.name) and (types is None or o.type in types)]
    out.sort(key=lambda o: o.name)
    return out


def _bbox(o):
    bb = [Vector(c) for c in o.bound_box]
    mn = Vector([min(c[i] for c in bb) for i in range(3)])
    mx = Vector([max(c[i] for c in bb) for i in range(3)])
    return mn, mx


def _wave(rng, slow, mid, fast, w=(0.6, 0.3, 0.22)):
    """Three sines whose periods do not divide each other: slow sway, steady swing, quick shiver."""
    ps = [rng.uniform(*slow), rng.uniform(*mid), rng.uniform(*fast)]
    ph = [rng.uniform(0, math.tau) for _ in ps]
    return lambda f: sum(a * math.sin(math.tau * f / p + q) for a, p, q in zip(w, ps, ph))


def _set_curve(idb, path, index, values, group='motion'):
    if idb.animation_data is None:
        idb.animation_data_create()
    act = idb.animation_data.action
    if act is None:
        act = bpy.data.actions.new('MO_' + idb.name[:54])
        idb.animation_data.action = act
    try:
        fc = act.fcurves.new(path, index=index, action_group=group)
    except Exception:
        fc = act.fcurves.find(path, index=index)
        if fc is None:
            raise
        fc.keyframe_points.clear()
    try:                                  # Blender 4.4+: an action only drives its owner through a slot
        ad = idb.animation_data
        if getattr(ad, 'action_slot', 1) is None and len(act.slots):
            ad.action_slot = act.slots[0]
    except Exception:
        pass
    n = len(values)
    fc.keyframe_points.add(n)
    co = [0.0] * (2 * n)
    for i, v in enumerate(values):
        co[2 * i] = F0 + i
        co[2 * i + 1] = v
    fc.keyframe_points.foreach_set('co', co)
    for k in fc.keyframe_points:
        k.interpolation = 'LINEAR'
    fc.update()
    return fc


def _quiver(o, pivot, axis, amp, wave):
    """Rotate o about a pivot and axis given in its own local space; bake location and rotation, every frame."""
    m0 = o.matrix_basis.copy()
    tp, tn = Matrix.Translation(pivot), Matrix.Translation(-Vector(pivot))
    mode = o.rotation_mode
    prev = o.rotation_euler.copy()
    loc = [[], [], []]
    rot = [[], [], []]
    for f in range(F0, F1 + 1):
        m = m0 @ tp @ Matrix.Rotation(amp * wave(f), 4, axis) @ tn
        l = m.to_translation()
        e = m.to_euler(mode, prev)
        prev = e
        for i in range(3):
            loc[i].append(l[i])
            rot[i].append(e[i])
    for i in range(3):
        _set_curve(o, 'location', i, loc[i])
        _set_curve(o, 'rotation_euler', i, rot[i])


def _local_dir(o, world_dir):
    """A world direction in the local space of o (rest pose)."""
    d = o.matrix_world.to_3x3().inverted_safe() @ Vector(world_dir)
    return d.normalized() if d.length > 1e-9 else Vector((0, 0, 1))


def _top_pivot(o):
    """Bounding-box point that is highest in world Z (cabin 'up', against the thrust), in local space."""
    mn, mx = _bbox(o)
    c = (mn + mx) / 2
    up = _local_dir(o, (0, 0, 1))
    i = max(range(3), key=lambda k: abs(up[k]))
    c[i] = mx[i] if up[i] > 0 else mn[i]
    return c


# ---------------------------------------------------------------------------------------------------------------

def _blankets():
    """S1: loose blanket panels on the descent stage rock a degree or two and throw their glints."""
    n = 0
    for o in _find(r'SKIRT_LM\.(Flap|Hood flap|Hood top|Pad blanket|Heat skirt)(\.\d+)?$', {'MESH'}):
        if not _free(o):
            continue
        rng = random.Random('blk' + o.name)
        mn, mx = _bbox(o)
        d = mx - mn
        if max(d) < 0.05:
            continue
        i = max(range(3), key=lambda k: d[k])
        axis = Vector((0, 0, 0)); axis[i] = 1.0
        amp = math.radians(rng.uniform(2.6, 4.2))
        _quiver(o, (mn + mx) / 2, axis, amp, _wave(rng, (38, 67), (9, 15), (2.9, 4.3), (0.55, 0.35, 0.3)))
        n += 1
    print('MOTION blanket panels rock: %d' % n)


def _probes():
    """S1: the three 1.7 m contact probes whip at their hinges."""
    n = 0
    for o in _find(r'SKIRT_LM\..*Probe pivot(\.\d+)?$'):
        if not _free(o):
            continue
        rng = random.Random('prb' + o.name)
        ang = rng.uniform(0, math.pi)
        axis = Vector((math.cos(ang), math.sin(ang), 0))
        _quiver(o, Vector((0, 0, 0)), axis, math.radians(rng.uniform(3.2, 4.4)),
                _wave(rng, (29, 43), (7.3, 10.7), (3.1, 4.1), (0.5, 0.45, 0.2)))
        n += 1
    print('MOTION contact probes whip: %d' % n)


def _hanging():
    """Cabin: hoses, tethers, headset leads and a loom hang against the deceleration and swing."""
    kinds = [
        (r'CREW_\w+\.Ventilation hose(\.\d+)?$', 1.6, (41, 71), (13, 19)),
        (r'CREW_\w+\.Waist tether(\.\d+)?$', 0.9, (23, 37), (6.1, 8.9)),
        (r'CREW_\w+\.Communication lead(\.\d+)?$', 5.0, (31, 47), (8.3, 12.1)),
        (r'CREW_\w+\.Lanyard in flap(\.\d+)?$', 7.0, (19, 29), (5.3, 7.7)),
        (r'MOUNT_LM\.Return loom(\.\d+)?$', 2.2, (33, 53), (9.1, 13.3)),
        (r'WINDOW_LM\.D bail(\.\d+)?$', 6.0, (17, 27), (4.7, 6.9)),
    ]
    n = 0
    for pat, deg, slow, mid in kinds:
        for o in _find(pat, {'MESH', 'CURVE'}):
            if not _free(o):
                continue
            rng = random.Random('hng' + o.name)
            ang = rng.uniform(0, math.tau)
            axis = _local_dir(o, (math.cos(ang), math.sin(ang), 0))
            _quiver(o, _top_pivot(o), axis, math.radians(deg * rng.uniform(0.8, 1.2)),
                    _wave(rng, slow, mid, (3.1, 4.6)))
            n += 1
    print('MOTION hoses, tethers, leads swing: %d' % n)


def _needles():
    """S2: the flight-director error needles and the cross pointers hunt a millimetre or two."""
    n = 0
    for o in _find(r'DIALS_LM\.Error bar(\.\d+)?$'):
        if not _free(o):
            continue
        kids = [c for c in o.children if c.type == 'MESH']
        if not kids:
            continue
        mn, mx = _bbox(kids[0])
        d = mx - mn
        # the needle's long axis; it travels across it, in the plane of the dial (local Y is the dial's normal)
        cand = [i for i in (0, 2)]
        long_i = max(cand, key=lambda k: d[k])
        move_i = 2 if long_i == 0 else 0
        rng = random.Random('ndl' + o.name)
        w = _wave(rng, (47, 83), (11, 17), (3.3, 5.1), (0.6, 0.3, 0.12))
        base = o.location[move_i]
        amp = rng.uniform(0.0016, 0.0026)
        off = rng.uniform(-0.0012, 0.0012)
        _set_curve(o, 'location', move_i, [base + off + amp * w(f) for f in range(F0, F1 + 1)])
        n += 1
    for o in _find(r'DIALS_LM\.Cross pointer(\.\d+)?$'):
        for c in o.children:
            if c.type != 'MESH' or 'mask' in c.name.lower() or not _free(c):
                continue
            mn, mx = _bbox(c)
            d = mx - mn
            if max(d[0], d[2]) < 0.03 or min(d[0], d[2]) > 0.004:
                continue                      # only the two thin needles
            long_i = 0 if d[0] > d[2] else 2
            move_i = 2 if long_i == 0 else 0
            rng = random.Random('xp' + c.name)
            w = _wave(rng, (53, 89), (13, 21), (4.1, 6.3), (0.65, 0.3, 0.1))
            base = c.location[move_i]
            amp = rng.uniform(0.004, 0.006)
            _set_curve(c, 'location', move_i, [base + amp * w(f) for f in range(F0, F1 + 1)])
            n += 1
    print('MOTION needles hunt: %d' % n)


def apply():
    """Make the set that is in the scene move."""
    try:
        bpy.context.view_layer.update()      # world matrices and bounding boxes of what was just built
    except Exception:
        pass
    for fn in (_blankets, _probes, _hanging, _needles):
        try:
            fn()
        except Exception as e:
            print('MOTION %s skipped: %r' % (fn.__name__, e))
