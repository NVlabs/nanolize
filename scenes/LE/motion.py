"""Motion pass mo2: what a staging sheds. Frost flakes and joint debris that leave with the
skirt (S4) and ice chips twinkling in the widening gap (S3). Everything is keyframes in the file."""
import bpy, math, random
from mathutils import Vector, Matrix

U = Vector((37.6, 12.17492, 16.04822)).normalized()     # vehicle axis, pointing forward
E1 = U.cross(Vector((0, 0, 1))).normalized()
E2 = U.cross(E1).normalized()
REL = 19          # S4 local frame of skirt release
FPS4 = 40.0       # S4 is captured at 40 fps


def _flake_mesh(name, seed):
    """An irregular, slightly curled shard: no two outlines alike, none a regular polygon."""
    me = bpy.data.meshes.get(name)
    if me:
        return me
    r = random.Random(seed * 7 + 3)
    n = r.choice((7, 8, 9, 10))
    asp = r.uniform(.35, .8)
    curl = r.uniform(-.35, .35)
    vs = []
    a = r.uniform(0, 6.28)
    for i in range(n):
        a += 2 * math.pi / n * r.uniform(.55, 1.45)
        rad = r.uniform(.35, 1.0)
        x, y = rad * math.cos(a), rad * math.sin(a) * asp
        vs.append((x, y, curl * x * x + r.uniform(-.05, .05)))
    vs.append((r.uniform(-.1, .1), r.uniform(-.1, .1), .04))
    faces = [(i, (i + 1) % n, n) for i in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], faces)
    me.update()
    return me


def _mat():
    m = bpy.data.materials.get('MO_Frost')
    if m:
        return m
    m = bpy.data.materials.new('MO_Frost')
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    if b:
        b.inputs['Base Color'].default_value = (.5, .53, .56, 1)
        b.inputs['Roughness'].default_value = .45
        try:    # each piece its own grey (frost, sealant, cork), so they are not one white
            nt = m.node_tree
            oi = nt.nodes.new('ShaderNodeObjectInfo')
            ramp = nt.nodes.new('ShaderNodeValToRGB')
            ramp.color_ramp.elements[0].color = (.16, .15, .13, 1)
            ramp.color_ramp.elements[1].color = (.62, .66, .70, 1)
            nt.links.new(oi.outputs['Random'], ramp.inputs['Fac'])
            nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
        except Exception:
            pass
        for k in ('Specular IOR Level',):
            if k in b.inputs:
                b.inputs[k].default_value = .6
    return m


def _coll(name):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def _parent(o, par):
    if par:
        o.parent = par
        o.matrix_parent_inverse = par.matrix_world.inverted()


def _spin(o, r, frames=216, turns=(0.6, 3.0)):
    o.rotation_euler = (r.uniform(0, 6.28), r.uniform(0, 6.28), r.uniform(0, 6.28))
    o.keyframe_insert('rotation_euler', frame=1)
    o.rotation_euler = tuple(o.rotation_euler[i] + r.choice((-1, 1)) * r.uniform(*turns) * 6.283 * (.3 + .7 * (i != 1))
                             for i in range(3))
    o.keyframe_insert('rotation_euler', frame=frames)


def _skirt_flakes(scene):
    """S4: frost and sealant flakes freed at the upper joint leave with the skirt."""
    cam = scene.camera
    stack = bpy.data.objects.get('BASE.Stack')
    coll = _coll('MO_Flakes')
    mat = _mat()
    r = random.Random(1969)
    cs = cam.matrix_world.translation.dot(U)
    crad = cam.matrix_world.translation - cs * U
    made = 0
    for i in range(90):
        for _ in range(20):
            th = r.uniform(0, 2 * math.pi)
            rv = math.cos(th) * E1 + math.sin(th) * E2
            if (rv * 5.0 - crad).length > 3.0:
                break
        tv = U.cross(rv)
        late = i >= 26          # 26 leave at release, the rest keep shaking off the aft frame all shot long
        birth = (REL + int(r.uniform(0, 1) ** 2 * 30)) if not late else int(r.uniform(-30, 205))
        s0 = 47.634 - r.uniform(0, .25)
        r0 = (5.03 + r.uniform(-.12, .1)) if not late else r.uniform(4.3, 5.3)
        va = r.uniform(0, 1.3)
        vr = r.uniform(-.45, 1.1)
        vt = r.uniform(-.5, .5)
        me = _flake_mesh('MO_Flake%d' % (i % 11), i % 11)
        o = bpy.data.objects.new('MO_Flake.%03d' % i, me)
        coll.objects.link(o)
        if not me.materials:
            me.materials.append(mat)
        size = r.uniform(.012, .04) * (1.8 if r.random() < .12 else 1)
        f = birth
        if birth < 1:
            f = 1
        while True:
            tb = (f - birth) / FPS4
            t = tb if late else (f - REL) / FPS4
            aft = 4.3 * t * t + va * tb
            p = (s0 - aft) * U + (r0 + vr * tb) * rv + (vt * tb) * tv
            o.location = p
            o.keyframe_insert('location', frame=f)
            if f >= 216:
                break
            f = min(216, f + 4)
        if birth > 1:
            o.scale = (0, 0, 0)
            o.keyframe_insert('scale', frame=1)
            o.keyframe_insert('scale', frame=birth - 1)
            o.scale = (size, size, size)
            o.keyframe_insert('scale', frame=birth)
        else:
            o.scale = (size, size, size)
        _spin(o, r)
        _parent(o, stack)
        made += 1
    return made


def _ring_company(scene):
    """S4: a few larger pieces of joint insulation leave with the ring and stay loosely round it,
    turning, so the far circle of the last seconds is not alone. They follow the ring's own keys."""
    stack = bpy.data.objects.get('BASE.Stack')
    ring = bpy.data.objects.get('BASE.Ring')
    if not (stack and ring):
        return 0
    frames = sorted(set([1, REL] + list(range(REL, 217, 6)) + [216]))
    scene.frame_set(1)
    m1 = stack.matrix_world.copy()
    disp = {}
    for f in frames:
        scene.frame_set(f)
        disp[f] = (m1 @ stack.matrix_world.inverted() @ ring.matrix_world).translation.copy()
    scene.frame_set(1)
    d0 = disp[REL]
    if (disp[216] - d0).length < 2.0:      # the ring does not leave in this build: nothing to accompany
        return 0
    coll = _coll('MO_Company')
    mat = _mat()
    r = random.Random(4226)
    made = 0
    for i in range(16):
        th = r.uniform(0, 2 * math.pi)
        rv = math.cos(th) * E1 + math.sin(th) * E2
        tv = U.cross(rv)
        p0 = r.uniform(43.0, 47.6) * U + (5.06 + r.uniform(0, .05)) * rv
        v = rv * r.uniform(.05, .75) + tv * r.uniform(-.35, .35) + U * r.uniform(-.5, .9)
        birth = REL + 1 + int(r.random() ** 2 * 24)
        me = _flake_mesh('MO_Flake%d' % (i % 11), i % 11)
        if not me.materials:
            me.materials.append(mat)
        o = bpy.data.objects.new('MO_Company.%03d' % i, me)
        coll.objects.link(o)
        size = r.uniform(.06, .17)
        for f in frames:
            if f < birth and f != 1:
                continue
            t = max(0.0, (f - birth) / FPS4)
            o.location = p0 + (disp[f] - d0 if f >= REL else Vector((0, 0, 0))) + v * t
            o.keyframe_insert('location', frame=f)
        o.scale = (0, 0, 0)
        o.keyframe_insert('scale', frame=1)
        o.keyframe_insert('scale', frame=birth - 1)
        o.scale = (size, size * r.uniform(.5, 1), size)
        o.keyframe_insert('scale', frame=birth)
        _spin(o, r, turns=(1.0, 4.0))
        _parent(o, stack)
        made += 1
    return made


def _gap_ice(scene):
    """S3: ice chips shaken from the tanks twinkle and spread in the gap between the stages."""
    origin = bpy.data.objects.get('BASE_Origin')
    coll = _coll('MO_Ice')
    mat = _mat()
    r = random.Random(506)
    made = 0
    for i in range(54):
        th = r.uniform(0, 2 * math.pi)
        rv = math.cos(th) * E1 + math.sin(th) * E2
        s0 = r.uniform(27.5, 41.0)
        r0 = r.uniform(1.0, 7.5)
        v = U * r.uniform(-7.0, -.5) + rv * r.uniform(.3, 2.2) + U.cross(rv) * r.uniform(-.8, .8)
        me = _flake_mesh('MO_Flake%d' % (i % 11), i % 11)
        if not me.materials:
            me.materials.append(mat)
        o = bpy.data.objects.new('MO_Ice.%03d' % i, me)
        coll.objects.link(o)
        size = .05 + .17 * r.random() ** 2.2
        o.scale = (size, size, size)
        p0 = s0 * U + r0 * rv
        o.location = p0
        o.keyframe_insert('location', frame=1)
        o.location = p0 + v * (215 / 24.0)
        o.keyframe_insert('location', frame=216)
        _spin(o, r, turns=(1.0, 5.0))
        _parent(o, origin)
        made += 1
    return made


def apply():
    """Make the set that is in the scene move."""
    scene = bpy.context.scene
    prefs = bpy.context.preferences.edit
    old = prefs.keyframe_new_interpolation_type
    try:
        prefs.keyframe_new_interpolation_type = 'LINEAR'
        scene.frame_set(1)
        cam = scene.camera.name if scene.camera else ''
        shot = cam.rsplit('_', 1)[-1] if cam else ''
        try:
            n = _skirt_flakes(scene) if shot == 'S4' else 0
            print('MOTION skirt flakes (S4, from release, drift aft with the ring, tumble): %d' % n)
        except Exception as e:
            print('MOTION skirt flakes failed:', e)
        try:
            n = _ring_company(scene) if shot == 'S4' else 0
            print('MOTION ring company (S4, insulation pieces that leave with the ring and turn beside it): %d' % n)
        except Exception as e:
            print('MOTION ring company failed:', e)
        try:
            n = _gap_ice(scene) if shot == 'S3' else 0
            print('MOTION gap ice (S3, slow spread and twinkle between the stages): %d' % n)
        except Exception as e:
            print('MOTION gap ice failed:', e)
    except Exception as e:
        print('MOTION failed:', e)
    finally:
        try:
            prefs.keyframe_new_interpolation_type = old
        except Exception:
            pass
