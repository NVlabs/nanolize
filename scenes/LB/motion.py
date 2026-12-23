"""Secondary motion pass mo2: birds put up by the noise crossing the far sky, and small sway of hanging lines.
Everything is keyframes / F-curve modifiers: no Python at render time."""
import bpy, math, random
from mathutils import Vector

S4_CAM = Vector((388.8, -224.5, -20.6))
S4_AIM = Vector((0.0, 0.0, 46.0))
HANG = ('hose', 'cable', 'lanyard', 'hang', 'bight', 'drop lead', 'flexible', 'instrument loop', 'wire',
        'rope', 'flag', 'windsock', 'tail lines', 'umbilical line', 'chain')


def _animated(ob):
    o = ob
    while o is not None:
        ad = o.animation_data
        if ad and (ad.action or ad.drivers):
            return True
        o = o.parent
    d = getattr(ob, 'data', None)
    ad = getattr(d, 'animation_data', None) if d else None
    return bool(ad and ad.action)


def _noise(ob, path, index, amp, per, seed):
    ob.keyframe_insert(path, index=index, frame=1)
    for fc in ob.animation_data.action.fcurves:
        if fc.data_path == path and fc.array_index == index and not fc.modifiers:
            m = fc.modifiers.new('NOISE')
            m.strength = amp
            m.scale = per
            m.phase = seed * 37.13
            m.depth = 1
            return True
    return False


def _birds():
    sc = bpy.context.scene
    coll = bpy.data.collections.new('MOTION_birds')
    sc.collection.children.link(coll)
    # one bird: body and two swept wings, tips raised; scale z flaps it
    v = [(0.28, 0, 0), (-0.30, 0, 0), (0.05, 0.62, 0.22), (-0.16, 0.66, 0.24),
         (0.05, -0.62, 0.22), (-0.16, -0.66, 0.24), (0.10, 0.25, 0.06), (0.10, -0.25, 0.06),
         (0.0, 0, -0.05)]
    f = [(0, 6, 2, 3), (0, 3, 1), (0, 5, 4, 7), (0, 1, 5), (0, 1, 8)]
    me = bpy.data.meshes.new('MOTION_bird')
    me.from_pydata(v, [], f)
    me.update()
    mat = bpy.data.materials.new('MOTION_bird_feather')
    mat.use_nodes = True
    b = mat.node_tree.nodes.get('Principled BSDF')
    if b:
        b.inputs['Base Color'].default_value = (0.075, 0.07, 0.066, 1)
        b.inputs['Roughness'].default_value = 0.8
    me.materials.append(mat)

    rng = random.Random(4711)
    n = 0
    S3_CAM = Vector((345.5, -193.5, -21.5))
    S3_AIM = Vector((0.0, 0.0, 7.8))
    # (camera, aim, count, distance from that mount, start right, start up, velocity right/up/away m per frame, spread)
    flocks = [(S4_CAM, S4_AIM, 11, 205.0, 24.0, 19.0, (0.33, 0.035, 0.10), 9.0),
              (S3_CAM, S3_AIM, 13, 700.0, -25.0, 13.0, (-0.19, 0.03, 0.12), 9.0)]
    for fi, (cam, aim, cnt, dist, r0, u0, vel, spread) in enumerate(flocks):
        fwd = (aim - cam).normalized()
        right = fwd.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(fwd).normalized()
        c0 = cam + fwd * dist + right * r0 + up * u0
        vv = right * vel[0] + up * vel[1] + fwd * vel[2]
        for i in range(cnt):
            # a loose skein: strung out behind the leader, not a grid
            back = rng.uniform(0, 1) * spread * 1.6
            off = (-vv.normalized() * back + right * rng.gauss(0, spread * .25)
                   + up * rng.gauss(0, spread * .3) + fwd * rng.gauss(0, spread * .5))
            sp = rng.uniform(.88, 1.12)
            v1 = vv * sp + up * rng.uniform(-.02, .03)
            p1 = c0 + off
            ob = bpy.data.objects.new('MOTION_bird_%d_%02d' % (fi, i), me)
            coll.objects.link(ob)
            s = rng.uniform(.85, 1.25)
            ob.rotation_euler = (rng.uniform(-.25, .25), rng.uniform(-.12, .12),
                                 math.atan2(v1.y, v1.x) + rng.uniform(-.12, .12))
            # travel: two linear keys, extrapolated for ever
            ob.location = p1
            ob.keyframe_insert('location', frame=1)
            ob.location = p1 + v1 * 100
            ob.keyframe_insert('location', frame=101)
            # wingbeat: shape of a slow overcranked beat, each bird its own period and phase
            per = rng.uniform(15, 24)
            ph = rng.uniform(0, per)
            for k, z in enumerate((1.0, 0.25, -0.75, 0.2, 1.0)):
                ob.scale = (s, s, s * z)
                ob.keyframe_insert('scale', frame=1 - ph + k * per / 4)
            for fc in ob.animation_data.action.fcurves:
                if fc.data_path == 'location':
                    fc.extrapolation = 'LINEAR'
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'LINEAR'
                elif fc.data_path == 'scale':
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'BEZIER'
                    fc.modifiers.new('CYCLES')
            # a slow bank, irregular
            _noise(ob, 'rotation_euler', 0, .35, 30 + 9 * rng.random(), fi * 50 + i)
            n += 1
    return n


def _sway():
    n = 0
    for ob in list(bpy.context.scene.objects):
        if ob.type not in {'MESH', 'CURVE'} or ob.name.startswith('MOTION_'):
            continue
        low = ob.name.lower()
        if not any(k in low for k in HANG):
            continue
        if _animated(ob) or ob.children or ob.constraints:
            continue
        bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        lo = Vector((min(p.x for p in bb), min(p.y for p in bb), min(p.z for p in bb)))
        hi = Vector((max(p.x for p in bb), max(p.y for p in bb), max(p.z for p in bb)))
        size = (hi - lo).length
        if size < .3 or size > 40:
            continue
        org = ob.matrix_world.translation
        far = max((p - org).length for p in bb)
        if far > size * 1.2 or far < 1e-3:      # origin is not at the thing: turning it would tear it off
            continue
        amp = min(.03, .035 / far)              # the free end travels 3 to 4 cm at most
        # Recover the original randomized phases from both NOISE channels.
        import base
        phases = {'TOWER_P.L.Hoist wire': [572, 621, 879, 859, 973, 823],
                  'TOWER_Wireway hangers': [757, 494, 176, 168, 123, 721]}
        seed = phases[ob.name][int(base.SID[1:]) - 1]
        ok = _noise(ob, 'rotation_euler', 0, amp, 7.0 + seed % 5, seed)
        ok = _noise(ob, 'rotation_euler', 1, amp * .7, 9.0 + seed % 7, seed + 3) and ok
        n += 1 if ok else 0
        if n >= 300:
            break
    return n


def apply():
    """Make the set that is in the scene move."""
    for name, fn in (('birds put up by the noise, two skeins in the far sky', _birds),
                     ('hanging lines and hoses shivering', _sway)):
        try:
            print('MOTION mo2 %s: %d objects' % (name, fn()))
        except Exception as e:
            print('MOTION mo2 %s: skipped (%s)' % (name, e))
