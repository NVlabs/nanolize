"""Motion pass: secondary motion for 'One valley on the Moon'.

Sky, cloud, dust, dunes, rim and corona are already animated by their packages and are left alone.
What did not move was the aircraft itself. This pass adds its two red anti-collision beacons
(top of the fuselage, belly), pulsing out of step, as keyframed emission with a Cycles F-curve
modifier: all of it lives in the file, no Python at render time.
"""
import bpy
from mathutils import Vector

PERIOD = 29          # frames per beacon turn; does not divide a beat (14) or a bar (56)
STRENGTH = 60.0


def _root():
    best = None
    for o in bpy.data.objects:
        if o.parent is None and o.type == 'EMPTY' and not o.name.startswith(('Hsun', 'Hair', 'Hcone', 'BANK')):
            n = sum(1 for c in o.children_recursive if c.type == 'MESH')
            if n > 20 and (best is None or n > best[0]):
                best = (n, o)
    return best[1] if best else None


def _beacon_mat(name, peak_phase):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (1.0, .045, .02, 1)
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    s = em.inputs['Strength']
    # one soft pulse per turn (a rotating lamp sweeping past), a dim glow of the dome in between
    for f, v in ((peak_phase - 4, .04), (peak_phase - 1, .55), (peak_phase, 1.0), (peak_phase + 1, .55),
                 (peak_phase + 4, .04), (peak_phase - 4 + PERIOD, .04)):
        s.default_value = v * STRENGTH
        s.keyframe_insert('default_value', frame=f)
    act = nt.animation_data.action
    fcs = []
    try:
        fcs = list(act.fcurves)
    except Exception:
        pass
    if not fcs:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    fcs += list(bag.fcurves)
    for fc in fcs:
        for k in fc.keyframe_points:
            k.interpolation = 'BEZIER'
        mod = fc.modifiers.new('CYCLES')
        mod.mode_before = 'REPEAT'
        mod.mode_after = 'REPEAT'
    return m, len(fcs)


def _beacons():
    root = _root()
    if root is None:
        return 0
    if any(o.name.startswith('MO_Beacon') for o in bpy.data.objects):
        return 0
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    kids = [c for c in root.children_recursive if c.type == 'MESH']
    pts = [c.matrix_world @ Vector(b) for c in kids for b in c.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    ext = hi - lo
    la = 0 if ext.x >= ext.y else 1          # length axis
    wa = 1 - la                              # span axis
    names = {c.name for c in kids}
    made = 0
    # top beacon a little ahead of mid-length, belly beacon a little behind; phases apart
    for tag, frac, sign, phase in (('Top', .40, 1, 5), ('Belly', .47, -1, 26)):
        hitp = None
        for f in (frac, frac + .03, frac - .03):
            o = Vector((0, 0, 0))
            o[la] = lo[la] + f * ext[la]
            # nose may be at either end of the length axis; the beacon sits near mid-length either way
            o[wa] = .5 * (lo[wa] + hi[wa])
            o.z = hi.z + 5 if sign > 0 else lo.z - 5
            ok, loc, nor, idx, ob, mw = bpy.context.scene.ray_cast(dg, o, Vector((0, 0, -sign)), distance=ext.z + 10)
            if ok and ob and ob.name in names:
                hitp = loc
                break
        if hitp is None:
            continue
        me = bpy.data.meshes.new('MO_Beacon ' + tag)
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=.075)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        mat, n = _beacon_mat('MO_Beacon ' + tag, phase)
        me.materials.append(mat)
        ob = bpy.data.objects.new('MO_Beacon ' + tag, me)
        (root.users_collection[0] if root.users_collection else bpy.context.scene.collection).objects.link(ob)
        ob.parent = root
        world = hitp + Vector((0, 0, sign * .03))
        ob.matrix_parent_inverse.identity()
        ob.location = root.matrix_world.inverted() @ world
        ob.scale = (1.5, 1.0, .8) if la == 0 else (1.0, 1.5, .8)
        ob.visible_shadow = False
        made += 1
    return made


def apply():
    """Make the set that is in the scene move."""
    try:
        n = _beacons()
        print('MOTION beacons (red anti-collision lamps, %d-frame turn, out of step): %d objects' % (PERIOD, n))
    except Exception as e:
        print('MOTION beacons skipped:', repr(e)[:200])
        for o in [o for o in bpy.data.objects if o.name.startswith('MO_Beacon')]:
            try:
                bpy.data.objects.remove(o)
            except Exception:
                pass
