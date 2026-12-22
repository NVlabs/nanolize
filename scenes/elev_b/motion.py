"""Secondary motion pass mo2 for "On the frame".

A station in vacuum: nothing flutters. What lives here is light and slow machinery:
  1. obstruction beacons on the far corners of the assemblies (slow, eased, each its own period and phase)
  2. the watch window: somebody moves inside, the work light breathes irregularly
  3. a slow amber "latching" pulse near the southwest hook, off frame in the close shot
  4. a far free-flying tug crossing the black sky, with its own strobe
  5. status tell-tales (small green/amber) on the capture frame, steady with rare blinks
Everything is keyframes + F-curve modifiers; no Python at render time.
"""
import bpy, math, random
from mathutils import Vector

TAG = 'MO2_'


def _coll():
    c = bpy.data.collections.get(TAG + 'motion')
    if not c:
        c = bpy.data.collections.new(TAG + 'motion')
        bpy.context.scene.collection.children.link(c)
    return c


def _cyc(owner):
    ad = owner.animation_data
    if ad and ad.action:
        for fc in ad.action.fcurves:
            if not any(m.type == 'CYCLES' for m in fc.modifiers):
                fc.modifiers.new('CYCLES')


def _emit_mat(name, color, peak, period, phase, duty=.45, floor=.03):
    """Emission that eases on and off like a filament lamp, looping for ever."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (*color, 1)
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    s = em.inputs['Strength']
    on = period * duty
    ramp = min(5.0, on * .3)
    f0 = 1 - phase
    for f, v in ((0, floor), (ramp, peak), (on, peak * .9), (on + ramp * 1.6, floor), (period, floor)):
        s.default_value = v
        s.keyframe_insert('default_value', frame=f0 + f)
    _cyc(nt)
    return m


def _bead(name, loc, radius, mat, coll):
    me = bpy.data.meshes.get(TAG + 'bead_mesh')
    if not me:
        import bmesh
        me = bpy.data.meshes.new(TAG + 'bead_mesh')
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
        bm.to_mesh(me); bm.free()
        for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me.copy() if False else me)
    ob.location = loc
    ob.scale = (radius,) * 3
    coll.objects.link(ob)
    ob.active_material = mat          # one shared mesh: material on the object
    ob.material_slots[0].link = 'OBJECT'
    ob.material_slots[0].material = mat
    ob.visible_shadow = False
    return ob


def _extreme_point(prefix, d):
    """World point of the mesh vertex of the package that lies furthest along d."""
    d = Vector(d).normalized()
    best, bo = -1e18, None
    for o in bpy.data.objects:
        if o.type != 'MESH' or not o.name.startswith(prefix) or o.hide_render:
            continue
        mw = o.matrix_world
        for c in o.bound_box:
            v = (mw @ Vector(c)).dot(d)
            if v > best:
                best, bo = v, o
    if bo is None:
        return None
    mw = bo.matrix_world
    vs = bo.data.vertices
    if len(vs) == 0:
        return None
    step = max(1, len(vs) // 4000)
    p = max((mw @ vs[i].co for i in range(0, len(vs), step)), key=lambda q: q.dot(d))
    return p + d * .05


def beacons():
    rnd = random.Random(7)
    coll = _coll()
    red, amber, white, green = (1, .05, .02), (1, .45, .06), (1, .9, .75), (.25, 1, .55)
    # (package prefix, direction of the corner that carries the lamp, colour, radius m)
    spots = [
        ('SIDING_', (-1, .9, -.5), amber, .07), ('SIDING_', (-.6, 1, .9), amber, .07),
        ('SPINE_', (-.3, 1, -.2), red, .09), ('SPINE_', (-.3, -1, -.2), red, .09),
        ('SPINE_', (-.3, 1, .6), red, .09), ('SPINE_', (-.3, -1, .6), red, .09),
        ('HAB_', (-.5, -1, -.4), white, .06), ('HAB_', (-.4, -.3, 1), red, .07),
        ('HAB_', (-1, .1, -1), green, .05),
        ('SOLAR_', (-.2, 1, -1), red, .08), ('SOLAR_', (-.2, -1, -1), red, .08),
        ('SOLAR_', (-1, 1, 1), red, .08), ('SOLAR_', (-1, -1, 1), red, .08),
        ('FRAME_', (-1, 1, 1), green, .04), ('FRAME_', (-1, -1, -1), green, .04),
        ('FRAME_', (-1, 1, -1), amber, .04), ('FRAME_', (1, -1, 1), amber, .04),
        ('WATCH_', (-.3, -.4, 1), white, .045),
        ('OPTICS_', (-1, 0, 1), green, .03),
    ]
    periods = [29, 37, 43, 53, 61, 67, 47, 71, 59, 41, 73, 31]
    n = 0
    for i, (pre, d, col, r) in enumerate(spots):
        p = _extreme_point(pre, d)
        if p is None:
            continue
        per = periods[i % len(periods)] + (i // len(periods)) * 6
        peak = 55.0 if col is not green else 30.0
        duty = .45 if col is not green else .8
        mat = _emit_mat('%sbeacon_%02d' % (TAG, i), col, peak, per, rnd.uniform(0, per), duty=duty)
        _bead('%sbeacon_%02d' % (TAG, i), p, r, mat, coll)
        n += 1
    print('MOTION mo2 beacons: %d' % n)


def watch_light():
    n = 0
    for o in bpy.data.objects:
        if o.type == 'LIGHT' and o.name.startswith('WATCH_'):
            L = o.data
            if L.animation_data and L.animation_data.action:
                continue
            base = L.energy
            # somebody leans across the lamp: slow irregular dips, about a third
            for f, v in ((1, 1.0), (30, .62), (55, 1.08), (78, .8), (104, 1.15), (131, .6), (156, .95), (190, 1.1), (216, .7), (240, 1.0)):
                L.energy = base * v
                L.keyframe_insert('energy', frame=f)
            L.energy = base
            for fc in L.animation_data.action.fcurves:
                m = fc.modifiers.new('NOISE')
                m.strength = base * .12; m.scale = 9; m.phase = 3.1
            n += 1
    print('MOTION mo2 watch window light: %d' % n)


def latch_pulse():
    """Amber interlock lamp near the southwest hook, out of the close shot's frame: its glow
    rides slowly over the machined steel and the yellow cap."""
    sub = None
    for o in bpy.data.objects:
        if o.name.startswith('HOOK_') and o.type == 'MESH':
            sub = o; break
    centre = Vector((-2.0, -4.0, 4.4))
    L = bpy.data.lights.new(TAG + 'latch_pulse', 'POINT')
    L.color = (1.0, .55, .16)
    L.shadow_soft_size = .04
    ob = bpy.data.objects.new(TAG + 'latch_pulse', L)
    ob.location = Vector((-4.7, -6.2, 5.2))
    _coll().objects.link(ob)
    per, peak = 34.0, 130.0
    for f, v in ((1, .12), (9, 1.0), (15, .85), (25, .12), (1 + per, .12)):
        L.energy = peak * v
        k = L.keyframe_insert('energy', frame=f - 6)
    _cyc(L)
    print('MOTION mo2 latch pulse lamp: 1 (hook found: %s)' % bool(sub))


def tug():
    """A far free-flyer crossing the black beyond the station: small, sunlit from below, strobing."""
    coll = _coll()
    import bmesh
    me = bpy.data.meshes.new(TAG + 'tug')
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 2.2; v.co.y *= 1.6; v.co.z *= 1.6
    for sy in (-1, 1):                     # two panels
        vs = [bm.verts.new((x, sy * y, 0.1 * x)) for x, y in ((-.9, 1.0), (.9, 1.0), (.9, 4.6), (-.9, 4.6))]
        bm.faces.new(vs)
    bm.to_mesh(me); bm.free()
    mat = bpy.data.materials.new(TAG + 'tug')
    mat.use_nodes = True
    b = mat.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (.40, .36, .30, 1)
    b.inputs['Metallic'].default_value = .6
    b.inputs['Roughness'].default_value = .45
    me.materials.append(mat)
    ob = bpy.data.objects.new(TAG + 'tug', me)
    coll.objects.link(ob)
    a = Vector((330.0, -95.0, 330.0)); v = Vector((-.05, -.50, .09))   # m per frame, about 12 m/s
    ob.location = a; ob.keyframe_insert('location', frame=1)
    ob.location = a + v * 215; ob.keyframe_insert('location', frame=216)
    ob.rotation_euler = (.3, .5, .2); ob.keyframe_insert('rotation_euler', frame=1)
    ob.rotation_euler = (.42, .47, .55); ob.keyframe_insert('rotation_euler', frame=216)
    for fc in ob.animation_data.action.fcurves:
        fc.extrapolation = 'LINEAR'
        for k in fc.keyframe_points: k.interpolation = 'LINEAR'
    sm = _emit_mat(TAG + 'tug_strobe', (1, .95, .85), 900.0, 41, 11, duty=.12, floor=0.0)
    s = _bead(TAG + 'tug_strobe', (0, 0, -1.0), .22, sm, coll)
    s.parent = ob
    print('MOTION mo2 far tug with strobe: 2')


def apply():
    """Make the set that is in the scene move."""
    for fn in (beacons, watch_light, latch_pulse, tug):
        try:
            fn()
        except Exception as e:
            print('MOTION mo2 %s skipped: %r' % (fn.__name__, e))
