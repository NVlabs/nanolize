"""Four seconds | motion pass: the air of the flight deck.

Secondary motion only. Everything is keyframes + F-curve Noise modifiers (no Python at render time).
  1. dust and lint drifting through the engineer's reading lamp over the progress sheet (S2)
  2. the reading lamp trembling on its stalk with the airframe: the pool breathes on the paper (S2)
  3. a tied paper tag turning on its string under the roof, against the port shield sight (S1)
  4. lint turning slowly in the cold light of the port pane and in the trim lamp by the Mach glass (S1, S3)
"""
import bpy, sys, random
from math import radians, sin, cos, pi
from mathutils import Vector

PRE = 'MOTION_'


def _coll():
    c = bpy.data.collections.get(PRE + 'air')
    if not c:
        c = bpy.data.collections.new(PRE + 'air')
        bpy.context.scene.collection.children.link(c)
    return c


def _animated(ob):
    a = ob.animation_data
    return bool(a and (a.action or len(a.drivers)))


def _noise(fc, strength, scale, seed):
    m = fc.modifiers.new('NOISE')
    m.strength = strength
    m.scale = scale
    m.phase = seed * 37.13
    m.offset = seed * 11.7
    m.depth = 1
    return m


def _sway(ob, path, index, amp, per, seed):
    ob.keyframe_insert(path, index=index, frame=1)
    fc = ob.animation_data.action.fcurves.find(path, index=index)
    _noise(fc, amp, per, seed)
    return fc


def _drift(ob, vel, f0=1, f1=217):
    """Linear travel for ever, vel in metres per frame, passing through the present place at frame 1."""
    p = ob.location.copy()
    ob.keyframe_insert('location', frame=f0)
    ob.location = p + Vector(vel) * (f1 - f0)
    ob.keyframe_insert('location', frame=f1)
    ob.location = p
    for fc in ob.animation_data.action.fcurves:
        if fc.data_path == 'location':
            fc.extrapolation = 'LINEAR'
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'


def _mat(name, rgb, rough=.9, sheen=0.):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    if 'Sheen Weight' in b.inputs:
        b.inputs['Sheen Weight'].default_value = sheen
    return m


def _mote_meshes():
    out = []
    import bmesh
    for i, (nm, sc) in enumerate((('speck', (.75, .6, .5)), ('flake', (1.6, 1, .25)), ('fibre', (.28, .28, 4.5)))):
        me = bpy.data.meshes.new(PRE + nm)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.)
        for v in bm.verts:
            v.co = Vector((v.co.x * sc[0], v.co.y * sc[1], v.co.z * sc[2]))
            if nm == 'fibre':   # a bent hair, not a rod
                v.co.x += .8 * sin(v.co.z * .5)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(_mat(PRE + 'lint', (.30, .28, .25), .95, .3))
        out.append(me)
    return out


def _motes(tag, centre, half, n, wind, size, seed, meshes):
    """n motes in a box, carried by one slow current, each wandering on its own."""
    rng = random.Random(seed)
    col = _coll()
    made = 0
    for i in range(n):
        me = meshes[0] if rng.random() < .38 else meshes[1 + (rng.random() < .45)]
        ob = bpy.data.objects.new('%s%s_%03d' % (PRE, tag, i), me)
        col.objects.link(ob)
        ob.location = Vector(centre) + Vector((rng.uniform(-1, 1) * half[0], rng.uniform(-1, 1) * half[1],
                                               rng.uniform(-1, 1) * half[2]))
        s = size * rng.uniform(.55, 1.2)
        ob.scale = (s, s, s)
        ob.rotation_euler = (rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))
        ob.visible_shadow = False
        # heavier bits sink faster and wander less
        k = rng.uniform(.5, 1.5)
        vel = (wind[0] * k + rng.uniform(-1, 1) * 4e-5, wind[1] * k + rng.uniform(-1, 1) * 4e-5,
               wind[2] * rng.uniform(.3, 1.8))
        _drift(ob, vel)
        for fc in ob.animation_data.action.fcurves:
            if fc.data_path == 'location':
                _noise(fc, rng.uniform(.004, .011) / k, rng.uniform(22, 51), seed * 100 + i * 3 + fc.array_index)
        # slow tumble: flakes flash as they turn
        for ax in range(3):
            ob.keyframe_insert('rotation_euler', index=ax, frame=1)
            fc = ob.animation_data.action.fcurves.find('rotation_euler', index=ax)
            _noise(fc, rng.uniform(1.5, 4.), rng.uniform(30, 70), seed * 100 + i * 7 + ax + 50)
        made += 1
    return made


def _dust():
    try:
        import base
        note = Vector(base.NOTE)
        dial = Vector(base.MACH)
    except Exception:
        note, dial = Vector((8.4, .655, .0162)), Vector((6.633, .373, -.101))
    meshes = _mote_meshes()
    n = 0
    # S2: in the lamp over the sheet, a little towards the lens so some are soft
    n += _motes('lamp', note + Vector((-.035, -.045, .075)), (.14, .14, .06), 60,
                (-1.1e-4, 6e-5, -3e-5), .00037, 4, meshes)
    # S1: cold light of the port pane, behind the port pilot's shoulder line
    n += _motes('pane', (6.95, -.52, .36), (.22, .16, .12), 40, (7e-5, 9e-5, -2e-5), .00045, 9, meshes)
    # S3: a few between the trim lamp and the Mach glass, off the needle's path
    n += _motes('trim', dial + Vector((.11, .02, .05)), (.05, .06, .035), 14, (4e-5, -6e-5, -2e-5), .00016, 13, meshes)
    print('MOTION dust and lint in lamp, pane and trim light: %d motes' % n)


def _lamp_tremble():
    n = 0
    for ob in bpy.context.scene.objects:
        if ob.type != 'LIGHT' or 'LAMP_log' not in ob.name or _animated(ob):
            continue
        # a hooded lamp on a stalk, shaken by the airframe: the pool wanders 2 to 3 mm, two rhythms
        _sway(ob, 'rotation_euler', 0, .028, 31, 3)
        _sway(ob, 'rotation_euler', 1, .021, 43, 5)
        _sway(ob, 'rotation_euler', 2, .0016, 5.3, 8)   # the buzz on top
        _sway(ob, 'location', 0, .006, 37, 11)
        _sway(ob, 'location', 1, .005, 27, 12)
        n += 1
    print('MOTION reading lamp trembles on its stalk: %d lamp' % n)


def _tag():
    sc = bpy.context.scene
    win = bpy.data.objects.get('SHELL_Port.Sight.Optical')
    if not win:
        cands = [o for o in sc.objects if o.name.startswith('SHELL_Port') and 'Sight' in o.name and o.type == 'MESH']
        win = cands[0] if cands else None
    if not win:
        print('MOTION tag on a string: 0 (no port sight)')
        return
    bpy.context.view_layer.update()
    bb = [win.matrix_world @ Vector(c) for c in win.bound_box]
    c = sum(bb, Vector()) / 8
    zmin = min(v.z for v in bb)
    cam = Vector((8.116, .064, .492))
    aim = Vector((c.x, c.y + .16, zmin + .22 * (c.z - zmin)))   # low in the pane, towards the mullion
    p = cam + (aim - cam) * .62
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, nor, idx, hob, mw = sc.ray_cast(dg, p, Vector((0, 0, 1)), distance=.6)
    if not hit:
        print('MOTION tag on a string: 0 (no roof above)')
        return
    gap = loc.z - p.z
    L = min(max(gap, .07), .26)
    col = _coll()
    hook = bpy.data.objects.new(PRE + 'tag hook', None)
    hook.empty_display_size = .01
    hook.location = loc - Vector((0, 0, .001))
    hook.rotation_euler = (radians(4), radians(-3), radians(35))
    col.objects.link(hook)
    import bmesh
    # string: a slightly kinked thread
    bm = bmesh.new()
    segs, r = 14, .00045
    rings = []
    for i in range(segs + 1):
        t = i / segs
        z = -t * L
        off = Vector((.0012 * sin(t * 7.), .0009 * sin(t * 4.3 + 1.), 0)) * sin(t * pi)
        rings.append([bm.verts.new(off + Vector((r * cos(a), r * sin(a), z))) for a in (0, 2.094, 4.189)])
    for a, b in zip(rings, rings[1:]):
        for j in range(3):
            bm.faces.new((a[j], a[(j + 1) % 3], b[(j + 1) % 3], b[j]))
    me = bpy.data.meshes.new(PRE + 'string')
    bm.to_mesh(me); bm.free()
    me.materials.append(_mat(PRE + 'twine', (.52, .46, .36), .9))
    s = bpy.data.objects.new(PRE + 'tag string', me)
    s.parent = hook
    col.objects.link(s)
    # tag: a manila label, clipped corners, curled from being handled
    bm = bmesh.new()
    W, H, nx, ny = .024, .046, 6, 10
    grid = [[None] * (ny + 1) for _ in range(nx + 1)]
    for i in range(nx + 1):
        for j in range(ny + 1):
            u, v = i / nx - .5, j / ny
            x, z = u * W, -v * H
            if j == 0:
                x *= .55      # clipped shoulders at the eyelet
            y = .0035 * sin(v * 2.4) + .004 * u * u * 4 * v + .0015 * sin(u * 5 + v * 3)
            grid[i][j] = bm.verts.new((x, y, z - L + .004))
    for i in range(nx):
        for j in range(ny):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
    me = bpy.data.meshes.new(PRE + 'tag')
    bm.to_mesh(me); bm.free()
    for q in me.polygons:
        q.use_smooth = True
    me.materials.append(_mat(PRE + 'manila', (.085, .065, .042), .85))
    t = bpy.data.objects.new(PRE + 'tag card', me)
    t.parent = hook
    m = t.modifiers.new('thick', 'SOLIDIFY')
    m.thickness = .00035
    col.objects.link(t)
    # swing a little on two axes, turn a lot: it is the turning that is seen against the pane
    _sway(hook, 'rotation_euler', 0, .10, 29, 21)
    _sway(hook, 'rotation_euler', 1, .07, 37, 22)
    # a steady slow unwinding with a wander on top, so first, middle and last frame all differ
    hook.keyframe_insert('rotation_euler', index=2, frame=1)
    hook.rotation_euler[2] += radians(115)
    hook.keyframe_insert('rotation_euler', index=2, frame=217)
    fc = hook.animation_data.action.fcurves.find('rotation_euler', index=2)
    fc.extrapolation = 'LINEAR'
    for k in fc.keyframe_points:
        k.interpolation = 'LINEAR'
    _noise(fc, .5, 53, 23)
    print('MOTION tag on a string turns under the roof: 1 tag, string %.0f mm' % (L * 1000))


def apply():
    """Make the set that is in the scene move."""
    for fn in (_dust, _lamp_tremble, _tag):
        try:
            fn()
        except Exception as e:
            print('MOTION %s skipped: %r' % (fn.__name__, e))
    try:
        bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    except Exception:
        pass
