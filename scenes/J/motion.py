"""motion.py (mo2): secondary motion for "Tranquility Base".

The place is airless: outside, only what the engine drives may move, and it must stop with the engine.
Inside there is cabin air and a fan.  Everything here lives in the file (keyframes, modifiers, linear
extrapolation); things that follow the story are keyed on the film's J timeline and registered the way
base.on_J does it (action['j_offset'] = 0), so base.setup_shot shifts them into every shot.

  1. foil shiver   gold blankets on the gear tremble in the plume, die away after cutoff (J353)   S3
  2. skitter       loose grains driven outward along the ground while the engine fires, at rest
                   a few frames after the last fans have passed; the split stone does not move    S3, S4
  3. leaf breath   the free corner of the checklist leaves lifts and falls in the cabin fan air    S5
S6 is a contracted absolute hold: nothing is added there, and 1 and 2 are at rest long before it.
"""
import bpy, math, random
from mathutils import Vector, Euler

CUTOFF = 353          # J frame of engine cutoff
TAG = 'MO2_'


def _j(action):
    if action is not None and 'j_offset' not in action:
        action['j_offset'] = 0


def _has_anim(o):
    ad = o.animation_data
    return bool(ad and (ad.action or len(ad.drivers)))


def _linear_forever(o, path):
    for fc in o.animation_data.action.fcurves:
        if fc.data_path == path:
            fc.extrapolation = 'LINEAR'
            for p in fc.keyframe_points:
                p.interpolation = 'LINEAR'


def _coll():
    c = bpy.data.collections.get(TAG + 'motion')
    if c is None:
        c = bpy.data.collections.new(TAG + 'motion')
        bpy.context.scene.collection.children.link(c)
    return c


# ------------------------------------------------------------------ 1. foil shiver
def _foil():
    # The production used a process-randomized string hash. These seeds
    # reproduce both location keys on each original foil controller.
    import json, sys
    from pathlib import Path
    sid = sys.argv[sys.argv.index('--shot') + 1]
    seeds = json.loads(Path(__file__).with_name('foil-seeds.json').read_text())[sid]
    pats = (('FOOT_Primary gold cuff', .0022), ('FOOT_Probe foil hood', .0016),
            ('Upper flight blanket', .0028), ('Ankle blanket', .0022), ('FOOT_Hood band', .0010))
    tex = bpy.data.textures.new(TAG + 'foil', 'CLOUDS')
    tex.noise_scale = .045
    tex.noise_depth = 1
    n = 0
    for o in list(bpy.data.objects):
        if o.type != 'MESH' or _has_anim(o) or o.name.startswith(TAG):
            continue
        amp = next((a for p, a in pats if p in o.name), None)
        if amp is None or len(o.data.vertices) < 60:
            continue
        rnd = random.Random(seeds[o.name])
        e = bpy.data.objects.new(TAG + 'foilcoord.%03d' % n, None)
        _coll().objects.link(e)
        e.parent = o
        e.hide_render = True
        e.hide_viewport = True
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized() * rnd.uniform(.014, .021)
        e.location = Vector((rnd.uniform(-3, 3), rnd.uniform(-3, 3), rnd.uniform(-3, 3)))
        e.keyframe_insert('location', frame=0)
        e.location = e.location + d
        e.keyframe_insert('location', frame=1)
        _linear_forever(e, 'location')
        m = o.modifiers.new(TAG + 'shiver', 'DISPLACE')
        m.texture = tex
        m.texture_coords = 'OBJECT'
        m.texture_coords_object = e
        m.direction = 'NORMAL'
        m.mid_level = .5
        for f, s in ((1, 1.0), (CUTOFF, 1.0), (CUTOFF + 5, .45), (CUTOFF + 14, .12), (CUTOFF + 26, 0.0)):
            m.strength = amp * s
            o.keyframe_insert('modifiers["%s"].strength' % m.name, frame=f)
        _j(o.animation_data.action)
        n += 1
    print('MOTION foil shiver in the plume (stops after cutoff): %d blankets' % n)


# ------------------------------------------------------------------ 2. skittering grains
_NOT_GROUND = ('LIFE_', TAG, 'LM_', 'FOOT_', 'GEAR_', 'DESCENT_', 'ASCENT_', 'CAB_', 'PORT_', 'BLUE_', 'CHECK_', 'HAND_', 'ORB_', 'CAM_', 'PROXY')
_GROUND_PREFIX = ('SITE_', 'PRESS_', 'GRIT_', 'RANGE_', 'BASE_Ground', 'TRANQ', 'Base')


def _ground(x, y, dg):
    """Top of the ground under (x, y): skips the machine, the dust sheets and the stone."""
    sc = bpy.context.scene
    z0 = 30.0
    for _ in range(12):
        hit, loc, nor, idx, ob, mw = sc.ray_cast(dg, (x, y, z0), (0, 0, -1))
        if not hit:
            return None
        nm = ob.name
        if nm.startswith(('STONE_', 'SITE_Core.Split')) or 'Split stone' in nm:
            return 'stone'
        if nm.startswith(_GROUND_PREFIX) and not nm.startswith(TAG) and loc.z < 3.0:
            return loc.z
        z0 = loc.z - .0005
    return None


def _grain_mesh(rnd, k):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=.5)
    sx, sy, sz = rnd.uniform(.8, 1.25), rnd.uniform(.6, 1.0), rnd.uniform(.45, .8)
    ph = [rnd.uniform(0, 6.28) for _ in range(6)]
    for v in bm.verts:
        c = v.co
        b = 1 + .16 * math.sin(5 * c.x + ph[0]) * math.sin(4 * c.y + ph[1]) + .12 * math.sin(7 * c.z + ph[2]) \
            + .07 * math.sin(13 * c.x + ph[3]) * math.sin(11 * c.z + ph[4])
        v.co = Vector((c.x * sx * b, c.y * sy * b, c.z * sz * b))
    me = bpy.data.meshes.new(TAG + 'grain.%02d' % k)
    bm.to_mesh(me)
    bm.free()
    return me


def _grain_material():
    for nm in ('GRIT_Coarse grains', 'GRIT_Friable clods', 'PRESS_Anchored grit', 'GRIT_Flecks'):
        o = bpy.data.objects.get(nm)
        if o and o.type == 'MESH' and o.data.materials and o.data.materials[0]:
            return o.data.materials[0]
    m = bpy.data.materials.new(TAG + 'grain')
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    if b:
        b.inputs['Base Color'].default_value = (.115, .11, .105, 1)
        b.inputs['Roughness'].default_value = .92
    return m


def _skitter():
    dg = bpy.context.evaluated_depsgraph_get()
    mat = _grain_material()
    rnd = random.Random(1969)
    meshes = [_grain_mesh(rnd, k) for k in range(9)]
    import os
    if os.environ.get('MO2_DEBUG'):
        mat = bpy.data.materials.new('MO2_dbg'); mat.use_nodes = True
        b = mat.node_tree.nodes.get('Principled BSDF')
        b.inputs['Emission Color'].default_value = (1, 0, 0, 1); b.inputs['Emission Strength'].default_value = 30
    for me in meshes:
        me.materials.append(mat)
    made = 0
    # (name, how many, x range, y range, size range m, travel range m, J start range, J end range, keep-out of stone)
    fields = (
        ('stone', 'CAM_S4', 38, (-19.3, -15.8), (1.5, 5.3), (.007, .018), (.10, .30), (335, 342), (358, 366)),
        ('pad', 'CAM_S3', 30, (-3.6, 1.6), (4.9, 9.2), (.006, .016), (.35, 1.3), (262, 300), (350, 372)),
    )
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene
    for name, camname, count, xr, yr, sr, tr, j0r, j1r in fields:
        cam = bpy.data.objects.get(camname)
        if cam is not None and cam.type != 'CAMERA':
            cam = None
        tries = 0
        k = 0
        while k < count and tries < count * 40:
            tries += 1
            x, y = rnd.uniform(*xr), rnd.uniform(*yr)
            r = math.hypot(x, y)
            if r < 1e-3:
                continue
            ux, uy = x / r, y / r                      # radially away from the engine
            a = rnd.gauss(0, .10)
            ux, uy = ux * math.cos(a) - uy * math.sin(a), ux * math.sin(a) + uy * math.cos(a)
            size = rnd.uniform(*sr) * (1.6 if rnd.random() < .12 else 1.0)
            travel = rnd.uniform(*tr) * (.011 / size) ** .6          # small grains go further
            steps = 4
            z = _ground(x, y, dg)
            if z is None or z == 'stone':
                continue
            if cam is not None and tries < count * 30:       # where this shot's camera looks (as it stands now)
                try:
                    c0 = world_to_camera_view(sc, cam, Vector((x, y, z)))
                    c1 = world_to_camera_view(sc, cam, Vector((x + ux * travel, y + uy * travel, z)))
                    if not all(.03 < c.x < .97 and .03 < c.y < .97 and c.z > 0 for c in (c0, c1)):
                        continue
                except Exception:
                    pass
            pts = [(x, y, z + size * .22)]
            ok = True
            for i in range(1, steps + 1):
                sd = travel * i / steps
                z = _ground(x + ux * sd, y + uy * sd, dg)
                if z is None or z == 'stone':
                    ok = False
                    break
                pts.append((x + ux * sd, y + uy * sd, z + size * .22))
            if not ok:
                continue
            o = bpy.data.objects.new(TAG + 'grain.%s.%03d' % (name, k), rnd.choice(meshes))
            _coll().objects.link(o)
            o.scale = (size, size, size)
            o.rotation_euler = Euler((rnd.uniform(0, 6.28), rnd.uniform(0, 6.28), rnd.uniform(0, 6.28)))
            j0, j1 = rnd.uniform(*j0r), rnd.uniform(*j1r)
            turns = min(travel / (size * 1.6), 9.0) * rnd.uniform(.6, 1.0)
            ax = Vector((-uy, ux, 0))                  # rolls forward about the horizontal axis across its path
            r0 = o.rotation_euler.to_quaternion()
            o.rotation_mode = 'QUATERNION'
            from mathutils import Quaternion
            for i in range(steps + 1):
                u = i / steps                           # share of the way
                t = 1 - (1 - u) ** .5                   # decelerating: most of the way early, creeping to rest
                f = j0 + (j1 - j0) * t
                hop = 0.0
                if 0 < i < steps and rnd.random() < .35:
                    hop = size * rnd.uniform(.3, 1.1) * (1 - u)
                o.location = (pts[i][0], pts[i][1], pts[i][2] + hop)
                o.rotation_quaternion = Quaternion(ax, turns * u) @ r0
                o.keyframe_insert('location', frame=f)
                o.keyframe_insert('rotation_quaternion', frame=f)
            for fc in o.animation_data.action.fcurves:
                for p in fc.keyframe_points:
                    p.interpolation = 'LINEAR'
                fc.keyframe_points[-1].interpolation = 'CONSTANT'
            _j(o.animation_data.action)
            k += 1
            made += 1
    print('MOTION grains skitter outward under the plume, at rest by J372: %d grains' % made)


# ------------------------------------------------------------------ 3. checklist leaves in the fan air
def _leaves():
    leaves = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('CHECK_') and '.Leaf' in o.name
              and not _has_anim(o)]
    if not leaves:
        print('MOTION checklist leaves breathe in cabin air: 0 leaves')
        return
    clip = next((bpy.data.objects.get(n) for n in ('CHECK_CDR.Clip', 'CHECK_CDR.Bail', 'CHECK_CDR.Clip bearing')
                 if bpy.data.objects.get(n)), None)
    board = next((bpy.data.objects.get(n) for n in ('CHECK_CDR.Board', 'CHECK_CDR.Board support') if bpy.data.objects.get(n)), None)
    bpy.context.view_layer.update()
    tex = bpy.data.textures.new(TAG + 'leaf', 'CLOUDS')
    tex.noise_scale = .16
    tex.noise_depth = 0
    info = []
    for o in leaves:
        cs = [v.co for v in o.data.vertices]
        if len(cs) < 4:
            continue
        lo = Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs)))
        hi = Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs)))
        ext = hi - lo
        axis = min(range(3), key=lambda i: ext[i])                     # the leaf's normal
        inv = o.matrix_world.inverted()
        mid = (lo + hi) / 2
        hinge = inv @ clip.matrix_world.translation if clip else Vector((lo.x, mid.y, hi.z))
        sign = 1.0
        dist_board = 0.0
        if board:
            pts = [board.matrix_world @ Vector(c) for c in board.bound_box]
            bc = inv @ (sum(pts, Vector()) / 8)
            sign = -1.0 if bc[axis] > mid[axis] else 1.0
            dist_board = abs(bc[axis] - mid[axis])
        info.append((dist_board, o, axis, hinge, sign, ext))
    info.sort(key=lambda t: t[0])
    n = 0
    for rank, (db, o, axis, hinge, sign, ext) in enumerate(info):
        inplane = [i for i in range(3) if i != axis]
        d = [math.sqrt(sum((v.co[i] - hinge[i]) ** 2 for i in inplane)) for v in o.data.vertices]
        dmax = max(d) or 1.0
        d0 = .30 * dmax
        vg = o.vertex_groups.new(name=TAG + 'free')
        for i, di in enumerate(d):
            w = max(0.0, (di - d0) / (dmax - d0)) ** 2.0
            vg.add([i], w, 'REPLACE')
        e = bpy.data.objects.new(TAG + 'leafcoord.%d' % rank, None)
        _coll().objects.link(e)
        e.parent = o
        e.hide_render = True
        e.hide_viewport = True
        e.location = (1.7 * rank, .4, .9)
        e.keyframe_insert('location', frame=0)
        e.location = (1.7 * rank + .0052, .4031, .9 + .0017)   # slow: one swell in about 40 to 60 frames
        e.keyframe_insert('location', frame=1)
        _linear_forever(e, 'location')
        m = o.modifiers.new(TAG + 'breath', 'DISPLACE')
        m.texture = tex
        m.texture_coords = 'OBJECT'
        m.texture_coords_object = e
        m.direction = 'XYZ'[axis]
        m.space = 'LOCAL'
        m.mid_level = .12
        m.vertex_group = vg.name
        m.strength = sign * (.0042 + .0030 * rank)             # outer leaves lift more, never through each other
        try:                                                    # before the Solidify, so that the sheet keeps its thickness
            idx = list(o.modifiers).index(m)
            if idx > 0:
                o.modifiers.move(idx, 0)
        except Exception:
            pass
        n += 1
    print('MOTION checklist leaves breathe in cabin air: %d leaves' % n)


def apply():
    """Make the set that is in the scene move."""
    for fn in (_foil, _skitter, _leaves):
        try:
            fn()
        except Exception as ex:
            import traceback
            traceback.print_exc()
            print('MOTION %s skipped: %s' % (fn.__name__, ex))
