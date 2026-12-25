# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Simulate once while the scene is built, keep only the result. Blender 4.5, bpy + numpy.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import sim

Reviewers of earlier films named the same tells again and again: things stand too tidily, cloth is stiff, nothing
hangs or sags, steam looks like cotton, soft food looks like plastic. Each of them is what a hand-placed scene
looks like, and each goes away when gravity places the thing instead. The functions here run a short physics
simulation at build time (seconds), then BAKE what came out into plain data (object transforms, mesh shapes, shape
keys with keyframes, Geometry Nodes that read Scene Time) and remove the simulation. So the saved file holds no
physics, no cache and nothing that needs Python, and renders on the farm as it is. See cards/sim.md.

At rest:   settle(objs)                      things dropped so that they come to rest in a heap or lean on each other
           fill(container, things, count)    a crate, basket, bowl or shelf filled with copies that fell into it
Cloth:     drape(name, ...)                  a sheet that fell over things or hangs from pins; flutter=N makes it move
           flutter(obj)                      the same motion for a cloth mesh you made yourself
           soft_wrap(name, location)         a thin wet skin gathered round a filling (wonton, dumpling, cloth bag)
           skin(name)  filling(name)         the two materials that go with it
Lines:     hang(name, a, b)                  a cable, hose, rope between two points, with sag, a loose end and sway
           hang_run(name, points)            the same along several supports;  bundle(name, a, b): several together
Air:       plume(name, location)             thin, wispy steam or smoke that rises (no simulation cache)
           beam(name, origin, target)        a visible cone of light with dust motes in it
Falling:   rain(name, box)  drips(name, points)  sparks(name, origin)      endless, driven by Scene Time

Units are metres, seconds and radians unless a name says otherwise (`_mm`, `_deg`). Every function prints one line
that starts with `SIM` and says what it did and how long it took. After calling one, LOOK at a crop.
"""
import math
import random
import sys
import time

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils import noise as _mn

_warn = sys.modules['compose_warn'].printer('sim') if 'compose_warn' in sys.modules else print

# ------------------------------------------------------------------ plumbing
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
    """The F-curves of a datablock: those of its own slot of the action (an object and its data can share one
    action with a slot each; `action.fcurves` is then the first slot's only)."""
    ad = idb.animation_data
    if ad is None or ad.action is None:
        return []
    slot = getattr(ad, 'action_slot', None)
    if slot is None or not hasattr(ad.action, 'layers'):
        return list(ad.action.fcurves)
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(slot)
            if bag is not None:
                return list(bag.fcurves)
    return []


def _noise_fc(owner, path, index, strength, scale, seed, frame=1, depth=1):
    """An F-curve Noise modifier on one channel: irregular endless motion, evaluated without Python."""
    n0 = len(_fcurves(owner.id_data))
    owner.keyframe_insert(path, index=index, frame=frame)
    fcs = _fcurves(owner.id_data)
    fc = fcs[n0] if len(fcs) > n0 else [f for f in fcs if f.data_path.endswith(path) and f.array_index == max(index, 0)][-1]
    m = fc.modifiers.new('NOISE')
    m.strength, m.scale, m.phase, m.depth = strength, scale, seed * 17.31 + 1.0, depth
    return fc


def _drift(owner, path, index, per_frame, frame=1):
    """A value that grows steadily for ever (two keys, linear extrapolation). owner: an object or a node socket."""
    idb = owner.id_data
    n0 = len(_fcurves(idb))
    cur = getattr(owner, path)
    v0 = cur[index] if index is not None else cur
    owner.keyframe_insert(path, index=index if index is not None else -1, frame=frame)
    if index is not None:
        cur[index] = v0 + per_frame * 100
    else:
        setattr(owner, path, v0 + per_frame * 100)
    owner.keyframe_insert(path, index=index if index is not None else -1, frame=frame + 100)
    if index is not None:
        cur[index] = v0
    else:
        setattr(owner, path, v0)
    for fc in _fcurves(idb)[n0:]:
        fc.extrapolation = 'LINEAR'
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'


def _m(nt, op, a, b=None, c=None, clamp=False):
    """A Math node (works in material and in geometry node trees); a, b, c are numbers or output sockets."""
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _vm(nt, op, a, b=None, scale=None):
    n = nt.nodes.new('ShaderNodeVectorMath')
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (tuple, list, Vector)):
            n.inputs[i].default_value = tuple(v)
        else:
            nt.links.new(v, n.inputs[i])
    if scale is not None:
        if isinstance(scale, (int, float)):
            n.inputs['Scale'].default_value = float(scale)
        else:
            nt.links.new(scale, n.inputs['Scale'])
    return n.outputs['Value'] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else n.outputs['Vector']


def _xyz(nt, x, y, z):
    n = nt.nodes.new('ShaderNodeCombineXYZ')
    for i, v in enumerate((x, y, z)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _noise4(nt, vector, scale, detail, rough, w0, w_per_s, distortion=0.0):
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.noise_dimensions = '4D'
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    n.inputs['Distortion'].default_value = distortion
    n.inputs['W'].default_value = w0
    if vector is not None:
        nt.links.new(vector, n.inputs['Vector'])
    if w_per_s:
        _drift(n.inputs['W'], 'default_value', None, w_per_s / bpy.context.scene.render.fps)
    return n


def _principled(mat):
    mat.use_nodes = True
    for n in mat.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            return n
    return None


def _say(what, t0, **kw):
    print('SIM %s: %s (%.1f s)' % (what, ', '.join('%s %s' % (k, v) for k, v in kw.items()), time.time() - t0), flush=True)


# ------------------------------------------------------------------ at rest: rigid bodies, baked to transforms
LAST = dict(lost=[])                     # the objects the last settle() had to put back (they fell or flew out of the world)


def _rb(rbw, ob, kind, shape, friction, bounce, mass=1.0, drag=.12):
    if ob.name not in rbw.collection.objects:
        rbw.collection.objects.link(ob)
    if ob.rigid_body is None:
        with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
            bpy.ops.rigidbody.object_add(type=kind)
    rb = ob.rigid_body
    rb.type = kind
    rb.collision_shape = shape
    rb.friction, rb.restitution, rb.mass = friction, bounce, mass
    rb.use_margin, rb.collision_margin = True, 0.002
    rb.linear_damping, rb.angular_damping = drag, max(.35, drag)
    rb.use_deactivation = False
    return rb


def _aabb(o):
    c = [o.matrix_world @ Vector(v) for v in o.bound_box]
    return (min(v.x for v in c), min(v.y for v in c), min(v.z for v in c), max(v.x for v in c), max(v.y for v in c), max(v.z for v in c))


def _lift_apart(objs, gap=.004):
    """Objects whose boxes intersect at the start are pushed apart by the solver with great force and fly off. So,
    from the lowest upward, each object is lifted until its (axis-aligned) box clears those already placed."""
    placed, lifted = [], 0
    for o in sorted(objs, key=lambda q: _aabb(q)[2]):
        b = list(_aabb(o))
        dz = 0.0
        for _ in range(200):
            hit = [p for p in placed if b[0] < p[3] and p[0] < b[3] and b[1] < p[4] and p[1] < b[4] and b[2] + dz < p[5] and p[2] < b[5] + dz]
            if not hit:
                break
            dz = max(p[5] for p in hit) - b[2] + gap
        if dz > 0:
            o.matrix_world = Matrix.Translation((0, 0, dz)) @ o.matrix_world
            lifted += 1
        placed.append((b[0], b[1], b[2] + dz, b[3], b[4], b[5] + dz))
    return lifted


def settle(objs, ground=None, colliders=(), frames=120, seed=0, drop=0.0, tilt=0.0, friction=.8, bounce=.02,
           shape='CONVEX_HULL', sim_scale=None, apart=True, drag=.12):
    """Let these mesh objects fall from where they are until they rest: on the ground, on the colliders, on and
    against each other. Then their transforms are fixed and the physics is removed. Use it for everything that
    people put down, pile up, lean or throw: crates, sacks, bottles, tools, boxes on a shelf, planks against a
    wall, rubble, fruit, parts on a bench.

    objs       mesh objects, placed roughly where they should end up, a little ABOVE their support and not
               intersecting each other (stack a heap as loose layers; lean a plank by starting it tilted)
    ground     height (z) of a flat floor they may land on, or None
    colliders  objects they collide with and that do not move (table, shelf, crate, wall), as exact meshes
    drop, tilt each object is first lifted by a random 0..drop metres and turned by about `tilt` radians: more
               of both gives a wilder heap
    frames     length of the simulation at 24 fps; 120 is enough for a fall of a metre
    shape      'CONVEX_HULL' (fast, right for most things) or 'MESH' (hollow things that must nest: bowls, rings)
    drag       air resistance, 0 to 1: .12 lets things fall and tumble freely; .9 lets them sink slowly, which keeps
               a deep pile of many small things from being driven through a thin floor by its own impact
    apart      objects whose bounding boxes intersect at the start are first lifted until they do not (intersecting
               bodies are thrown apart by the solver); set False for long things that lean close together
    An object that ends more than half a metre under the ground or flew far away is put back where it was.
    Small things are simulated enlarged (the solver is poor below 10 cm) and scaled back; you need not care.
    Cost (measured): 34 crates 0.7 s (2.3 s when most overlapped at the start), 14 bottles 1.5 s, 150 small things
    in a crate 14 s of build time; nothing at render time; nothing added to the file. Objects that left the world
    are put back where they started and listed in sim.LAST['lost']. Returns the objects."""
    t0 = time.time()
    sc = bpy.context.scene
    objs = [o for o in objs if o is not None and o.type == 'MESH' and o.data is not None and len(o.data.vertices) >= 4]
    if not objs:
        return []
    vl = bpy.context.view_layer
    vl.update()
    rnd = random.Random(seed * 9973 + 5)
    dims = sorted(max(o.dimensions) for o in objs)
    med = max(dims[len(dims) // 2], 1e-4)
    k = float(sim_scale) if sim_scale else min(50.0, max(1.0, .25 / med))
    S, Si = Matrix.Scale(k, 4), Matrix.Scale(1.0 / k, 4)
    f_keep = sc.frame_current
    temps = []
    for c in colliders:
        try:
            temps.append(_world_copy(c, k))
        except Exception as e:
            _warn('SIM settle: collider %s left out (%s)' % (c.name, e))
    if ground is not None:
        bb = [_aabb(o) for o in objs]
        cx, cy = (min(b[0] for b in bb) + max(b[3] for b in bb)) / 2, (min(b[1] for b in bb) + max(b[4] for b in bb)) / 2
        half = max(max(b[3] for b in bb) - min(b[0] for b in bb), max(b[4] for b in bb) - min(b[1] for b in bb)) / 2 + max(1.5, 6 * med)
        g = _box('SIM_ground', 2 * half * k, 2 * half * k, 2.0)
        g.location = (cx * k, cy * k, float(ground) * k - 1.0)
        temps.append(g)
    for o in objs:
        mw = o.matrix_world.copy()
        if drop or tilt:
            loc = mw.to_translation()
            ax = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))
            ax = ax.normalized() if ax.length > 1e-6 else Vector((0, 0, 1))
            mw = (Matrix.Translation((0, 0, rnd.uniform(0, drop))) @ Matrix.Translation(loc) @
                  Matrix.Rotation(rnd.gauss(0, tilt), 4, ax) @ Matrix.Translation(-loc) @ mw)
        o.matrix_world = S @ mw
    vl.update()
    lifted = _lift_apart(objs) if apart else 0
    vl.update()
    start = {o.name: o.matrix_world.copy() for o in objs}
    made = sc.rigidbody_world is None
    if made:
        bpy.ops.rigidbody.world_add()
    rbw = sc.rigidbody_world
    if rbw.collection is None:
        rbw.collection = bpy.data.collections.new('SIM_rigid')
    keep = (rbw.substeps_per_frame, rbw.solver_iterations, rbw.point_cache.frame_start, rbw.point_cache.frame_end, rbw.enabled)
    rbw.enabled = True
    rbw.substeps_per_frame, rbw.solver_iterations = 20, 30
    rbw.point_cache.frame_start, rbw.point_cache.frame_end = 1, frames + 2
    for o in objs:
        d = o.dimensions
        _rb(rbw, o, 'ACTIVE', shape, friction, bounce, mass=max(.05, d.x * d.y * d.z * 300.0), drag=drag)
    for t in temps:
        _rb(rbw, t, 'PASSIVE', 'BOX' if t.name.startswith('SIM_ground') else 'MESH', friction, bounce)
    before = {}
    for f in range(1, frames + 2):
        sc.frame_set(f)
        if f == frames - 6:
            dg = bpy.context.evaluated_depsgraph_get()
            before = {o.name: o.evaluated_get(dg).matrix_world.to_translation().copy() for o in objs}
    dg = bpy.context.evaluated_depsgraph_get()
    res = {o.name: o.evaluated_get(dg).matrix_world.copy() for o in objs}
    moved = sorted([(res[n].to_translation() - p).length for n, p in before.items()] or [0.0])
    moved = moved[int(.9 * (len(moved) - 1))] / k                      # of nine in ten objects
    for o in objs + temps:
        try:
            rbw.collection.objects.unlink(o)
        except Exception:
            pass
        if o.rigid_body is not None:
            try:
                with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
                    bpy.ops.rigidbody.object_remove()
            except Exception:
                pass
    if made:
        col = rbw.collection
        try:
            bpy.ops.rigidbody.world_remove()
        except Exception:
            pass
        try:
            if col is not None and col.users == 0:
                bpy.data.collections.remove(col)
        except Exception:
            pass
    else:
        rbw.substeps_per_frame, rbw.solver_iterations, rbw.point_cache.frame_start, rbw.point_cache.frame_end, rbw.enabled = keep
    for t in temps:
        _drop(t)
    sc.frame_set(f_keep)
    LAST['lost'] = []
    for o in objs:
        p, q = res[o.name].to_translation(), start[o.name].to_translation()
        gone = (p - q).length > 60.0 * k or (ground is not None and p.z < (float(ground) - .5) * k) or not all(math.isfinite(c) for c in p)
        if gone:
            LAST['lost'].append(o)
            if len(LAST['lost']) <= 3:
                _warn('SIM settle: %s left the world at (%.2f, %.2f, %.2f) m' % (o.name, p.x / k, p.y / k, p.z / k))
        o.matrix_world = Si @ (start[o.name] if gone else res[o.name])
    vl.update()
    _say('settle', t0, objects=len(objs), enlarged='%.1fx' % k, lifted_apart=lifted, flew_off_and_put_back=len(LAST['lost']),
         still_moving_mm='%.1f' % (moved * 1000))
    return objs


def fill(container, things, count, seed=0, name=None, collection=None, frames=None, margin=.18, scale=(.88, 1.12),
         floor=True, keep_spill=True, friction=.8, shape='CONVEX_HULL'):
    """Fill a container (crate, basket, bowl, tray, bin, a shelf with a rim) with `count` copies of the template
    objects in `things`, dropped in from above so that they lie as they fell. The copies share the mesh of their
    template (no extra memory, and Cycles instances them); each is turned at random and scaled within `scale`.

    container  a mesh object with real walls (it is used as an exact collider); its bounding box says where the
               opening is: copies start above it, inside the box shrunk by `margin` on each side
    things     one template object or a list of them (they are not moved; hide or delete them yourself)
    floor      also put a floor at the container's lowest point
    keep_spill False removes the copies that ended up outside the container

    KNOWN LIMIT (measured twice): every kept copy lies inside the container as it fell, but the container ends
    up only part full (about half in the test picture) and nothing is left lying beside it: the lowest ones are pressed through the container's
    thin bottom and the floor, and such copies are deleted. Asked for 150 in a 0.5 m crate, 68 stayed. So `count`
    is an upper limit: read the number in the SIM line and look at a crop; for a heaped container call fill() a
    second time with another seed and name (not tested), or set a few on top by hand and settle() them. For
    things lying next to the container, place a few yourself and call settle() on them.
    Cost (measured): 150 copies 11 s of build time; nothing at render time (the copies share their mesh).
    Returns the list of copies that stayed."""
    t0 = time.time()
    bpy.context.view_layer.update()
    rnd = random.Random(seed * 7919 + 3)
    things = list(things) if isinstance(things, (list, tuple)) else [things]
    bb = [container.matrix_world @ Vector(c) for c in container.bound_box]
    lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    w = hi - lo
    x0, x1, y0, y1 = lo.x + margin * w.x, hi.x - margin * w.x, lo.y + margin * w.y, hi.y - margin * w.y
    d = max(max(t.dimensions) for t in things) * scale[1]
    nx, ny = max(1, int((x1 - x0) / (d * 1.05))), max(1, int((y1 - y0) / (d * 1.05)))
    made, z, i = [], hi.z + d * .7, 0
    while i < count:
        cells = [(a, b) for a in range(nx) for b in range(ny)]
        rnd.shuffle(cells)
        for a, b in cells:
            if i >= count:
                break
            t = rnd.choice(things)
            o = t.copy()
            o.animation_data_clear()
            o.name = '%s_%03d' % (name or t.name, i)
            _link(o, collection if collection is not None else (t.users_collection[0] if t.users_collection else None))
            o.hide_render = o.hide_viewport = False
            jx, jy = max(0.0, ((x1 - x0) / nx - d) / 2), max(0.0, ((y1 - y0) / ny - d) / 2)
            p = Vector((x0 + (a + .5) * (x1 - x0) / nx + rnd.uniform(-jx, jx), y0 + (b + .5) * (y1 - y0) / ny + rnd.uniform(-jy, jy),
                        z + rnd.uniform(0, d * .3)))
            rot = Euler((rnd.uniform(0, 6.283), rnd.uniform(0, 6.283), rnd.uniform(0, 6.283)))
            o.matrix_world = Matrix.LocRotScale(p, rot, t.matrix_world.to_scale() * rnd.uniform(*scale))
            made.append(o)
            i += 1
        z += d * 1.4
    med = sorted(max(t.dimensions) for t in things)[len(things) // 2]
    k = min(50.0, max(1.0, .25 / max(med, 1e-4)))
    if frames is None:                                         # they sink at about 4 m/s (enlarged), then need time to roll out
        frames = int(24 * (z - lo.z) * k / 4.0) + 90
    settle(made, ground=lo.z if floor else None, colliders=[container], frames=frames, seed=seed, friction=friction, shape=shape, apart=False,
           drag=.9)
    for o in list(LAST['lost']):                               # a copy that fell out of the world is not kept floating
        made.remove(o)
        bpy.data.objects.remove(o, do_unlink=True)
    LAST['lost'] = []
    if not keep_spill:
        ex, ey = .03 * w.x, .03 * w.y
        out = [o for o in made if not (lo.x - ex < o.matrix_world.translation.x < hi.x + ex and lo.y - ey < o.matrix_world.translation.y < hi.y + ey)]
        for o in out:
            made.remove(o)
            bpy.data.objects.remove(o, do_unlink=True)
    _say('fill', t0, copies=len(made), frames=frames)
    return made


# ------------------------------------------------------------------ cloth, baked to a mesh (and to shape keys)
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
            _warn('SIM drape: collider %s left out (%s)' % (c.name, e))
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
            _warn('SIM flutter: collider %s left out (%s)' % (c.name, e))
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


# ------------------------------------------------------------------ a thin wet skin round a filling
def skin(name, color=(.93, .84, .63), clarity=.62, wet=.8, thickness_mm=.7, seed=0.0):
    """The material of a boiled wrapper (wonton, dumpling, rice sheet) or of any thin wet translucent skin. It is
    physical, not painted: half of the light goes THROUGH the sheet (rough transmission), so a filling that really
    lies under it shows where the skin clings to it and blurs where the skin lifts off; the rest scatters inside
    the sheet (subsurface), so folds and free edges glow against a back light; a thin, almost smooth water coat
    lies on a finely puckered surface, so the highlight breaks into many small ones. Shadow rays pass in part, so
    the filling is lit. clarity 0.3 (thick, floury) to 0.75 (rice paper); wet 0 (dry, steamed) to 1 (dripping).
    Use it on a closed thin shell (a sheet with Solidify) with a real filling object inside. Returns the material.
    Cost (measured, 4K, 128 samples): three wontons in a close-up add 16 s to a 17 s frame; give the scene at
    least 8 transmission bounces."""
    m = bpy.data.materials.new(name)
    p = _principled(m)
    nt = m.node_tree
    tc = nt.nodes.new('ShaderNodeTexCoord')
    co = tc.outputs['Object']
    blot = _noise4(nt, co, 90.0, 2.0, .5, seed + .3, 0)
    mix = nt.nodes.new('ShaderNodeMixRGB')
    mix.inputs['Color1'].default_value = (*color, 1)
    mix.inputs['Color2'].default_value = (color[0] * .93, color[1] * .88, color[2] * .78, 1)
    nt.links.new(_m(nt, 'MULTIPLY', blot.outputs['Fac'], .9, clamp=True), mix.inputs['Fac'])
    nt.links.new(mix.outputs[0], p.inputs['Base Color'])
    p.inputs['Subsurface Weight'].default_value = 1.0
    p.inputs['Subsurface Radius'].default_value = (1.0, .65, .4)
    p.inputs['Subsurface Scale'].default_value = max(thickness_mm, .3) * .004
    p.inputs['Transmission Weight'].default_value = clarity
    p.inputs['IOR'].default_value = 1.40
    rn = _noise4(nt, co, 320.0, 3.0, .55, seed + 1.1, 0)
    nt.links.new(_m(nt, 'ADD', .26, _m(nt, 'MULTIPLY', rn.outputs['Fac'], .16)), p.inputs['Roughness'])
    p.inputs['Coat Weight'].default_value = wet
    p.inputs['Coat IOR'].default_value = 1.33
    nt.links.new(_m(nt, 'ADD', .04, _m(nt, 'MULTIPLY', rn.outputs['Fac'], .07)), p.inputs['Coat Roughness'])
    fine = _noise4(nt, co, 1500.0, 2.0, .5, seed + 2.2, 0)       # flour grain, well under a millimetre
    puck = _noise4(nt, co, 420.0, 3.0, .55, seed + 3.3, 0)       # puckers of the boiled skin, about 2 mm
    h = _m(nt, 'ADD', _m(nt, 'MULTIPLY', fine.outputs['Fac'], .2), _m(nt, 'MULTIPLY', puck.outputs['Fac'], .8))
    for sock, dist in ((p.inputs['Normal'], .0005), (p.inputs['Coat Normal'], .00022)):
        b = nt.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value = .9
        b.inputs['Distance'].default_value = dist
        nt.links.new(h, b.inputs['Height'])
        nt.links.new(b.outputs['Normal'], sock)
    out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
    lp = nt.nodes.new('ShaderNodeLightPath')
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs['Color'].default_value = (min(1.0, color[0] * 1.04), color[1], color[2] * .9, 1)
    ms = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(_m(nt, 'MULTIPLY', lp.outputs['Is Shadow Ray'], min(1.0, clarity * 1.5)), ms.inputs[0])
    nt.links.new(p.outputs[0], ms.inputs[1])
    nt.links.new(tr.outputs[0], ms.inputs[2])
    nt.links.new(ms.outputs[0], out.inputs['Surface'])
    return m


def filling(name, color=(.80, .52, .47), specks=((.24, .46, .16), (.92, .55, .20)), seed=0.0):
    """Minced filling seen through a skin: lumps of lighter and darker meat a few millimetres across, and specks of
    two other colours (scallion green, carrot or shrimp orange). Returns the material."""
    m = bpy.data.materials.new(name)
    p = _principled(m)
    nt = m.node_tree
    co = nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    lump = _noise4(nt, co, 260.0, 3.0, .6, seed + .5, 0)
    a = nt.nodes.new('ShaderNodeMixRGB')
    a.inputs['Color1'].default_value = (*color, 1)
    a.inputs['Color2'].default_value = (color[0] * .72, color[1] * .60, color[2] * .60, 1)
    nt.links.new(_m(nt, 'MULTIPLY', _m(nt, 'SUBTRACT', lump.outputs['Fac'], .3, clamp=True), 2.2, clamp=True), a.inputs['Fac'])
    last = a.outputs[0]
    for i, col in enumerate(specks):
        vo = nt.nodes.new('ShaderNodeTexVoronoi')
        vo.inputs['Scale'].default_value = 330.0 + 90.0 * i
        nt.links.new(co, vo.inputs['Vector'])
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(vo.outputs['Color'], sep.inputs[0])
        pick = _m(nt, 'LESS_THAN', sep.outputs[0], .16 + .05 * i)
        near = _m(nt, 'LESS_THAN', vo.outputs['Distance'], .42)
        mx = nt.nodes.new('ShaderNodeMixRGB')
        mx.inputs['Color2'].default_value = (*col, 1)
        nt.links.new(_m(nt, 'MULTIPLY', pick, near), mx.inputs['Fac'])
        nt.links.new(last, mx.inputs['Color1'])
        last = mx.outputs[0]
    nt.links.new(last, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = .5
    p.inputs['Subsurface Weight'].default_value = .5
    p.inputs['Subsurface Radius'].default_value = (1.0, .4, .3)
    p.inputs['Subsurface Scale'].default_value = .003
    return m


def soft_wrap(name, location, size=.08, filling_size=(.025, .020, .016), seed=0, skin_mat=None, filling_mat=None,
              collection=None, sheet_mm=.7, heading=None, rest='plate', cells=60, subdivide=2):
    """One wrapped thing made the way it is made by hand: a square sheet (`size` a side) is laid over a lump of
    filling, a ring of it is gathered and pinched behind the lump, and the wet sheet is left to cling and to
    sag. All of that is simulated (cloth with self-collision; the SIM line says how long it took), then baked: every seed gives another
    one, with its own pleats, creases and tail, and the skin lies ON the filling so that the lumps show through
    it. Use it for wontons, dumplings, a cloth bag tied at the neck, a wet rag round a pipe.

    location      the centre of the filling. The thing lies on its side with its tail along `heading` (radians
                  about Z; random if None); the lowest point of the filling is filling_size[2] / 2 below location
    filling_size  length (along the tail), width, height of the lump
    rest          'plate': the tail sinks onto a flat support under the lump (a plate, a spoon, the bottom of a
                  bowl). 'float': the tail keeps its loose gathered shape, as in soup
    skin_mat, filling_mat   default: sim.skin() and sim.filling(), made once and shared
    Cost (measured): 50 to 70 s to simulate each; two in a 4K close-up add 13 s to a 16 s frame; about 0.15 MB each
    in the file. Seen in a picture: pleated neck, thin frilled tail, wet skin; the filling shows only faintly.
    The skin is one object (Subdivision + Solidify, about 115,000 faces at render time), the filling a child of it;
    the skin carries the float attribute `under` (1 where it lies on the filling), which craft.dough() also reads.
    Simulate three or four with different seeds and copy them (`ob.copy()` shares the mesh; do not forget the
    child) rather than simulating twenty. Returns the skin."""
    t0 = time.time()
    rnd = random.Random(seed * 7919 + 11)
    k = 10.0
    a, b, c = (filling_size[0] / 2 * k, filling_size[1] / 2 * k, filling_size[2] / 2 * k)
    # the filling, lumpy, in its final frame: long axis X, lying flat
    NU, NV = 48, 24
    fv, ff = [], []
    off = Vector((seed * 1.37, seed * .71, 3.3))
    for j in range(NV + 1):
        th = math.pi * j / NV
        for i in range(NU):
            ph = 2 * math.pi * i / NU
            d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
            r = 1.0 + .09 * _mn.noise(d * 2.3 + off) + .04 * _mn.noise(d * 6.0 + off)
            fv.append((a * r * d.x, b * r * d.y, c * r * d.z))
    for j in range(NV):
        for i in range(NU):
            i2 = (i + 1) % NU
            ff.append((j * NU + i, (j + 1) * NU + i, (j + 1) * NU + i2, j * NU + i2))
    fv = np.array(fv)
    # phase 1 works in a frame where the long axis is vertical and the neck is under the lump: x' = -z, z' = x
    R1 = np.array(((0, 0, -1.0), (0, 1.0, 0), (1.0, 0, 0)))    # final -> phase 1
    ball1 = fv @ R1.T
    top = float(ball1[:, 2].max())
    S = size * k
    nx = ny = int(cells)
    sheet, faces, uv = _grid(S, S, nx, ny)
    ang = rnd.uniform(0, math.pi / 2)
    ca, sa = math.cos(ang), math.sin(ang)
    sheet = np.stack([sheet[:, 0] * ca - sheet[:, 1] * sa, sheet[:, 0] * sa + sheet[:, 1] * ca, sheet[:, 2]], 1)
    o2 = Vector((seed * 2.9, 1.1, 0))
    sheet[:, 2] = [top + .012 + .006 * _mn.noise(Vector((p[0] * 4, p[1] * 4, 0)) + o2) for p in sheet]
    rr = np.hypot(sheet[:, 0], sheet[:, 1])
    th = np.arctan2(sheet[:, 1], sheet[:, 0])
    rh = (b + c) / 2
    r_pin = min(.93 * S / 2, .98 * math.pi * math.sqrt((rh * rh + a * a) / 2))
    cell = S / nx
    pins = np.nonzero(np.abs(rr - r_pin) < .62 * cell)[0]
    pleats, phase = rnd.randint(5, 8), rnd.uniform(0, 6.28)
    st1, st2 = sheet.copy(), sheet.copy()
    tp = th[pins]
    st1[pins] = np.stack([1.22 * c * np.cos(tp), 1.22 * b * np.sin(tp), np.full(len(pins), -.35 * a)], 1)
    rn = .030 * (1.0 + .45 * np.cos(pleats * tp + phase)) + .010 * np.cos(2 * tp + phase * .7)
    st2[pins] = np.stack([rn * np.cos(tp) + rnd.uniform(-.01, .01), rn * np.sin(tp) + rnd.uniform(-.01, .01),
                          np.full(len(pins), -a - .018) - .012 * np.cos(pleats * tp + phase)], 1)
    col1 = _mesh_obj('SIM_fill_tmp', ball1, ff)
    cfg = dict(CLOTH['wet'])
    g1 = _cloth_sim(sheet, faces, pins, [col1], cfg, 64, {64}, selfcol=True, dmin=.0035, stages=[(22, st1), (48, st2)],
                    gravity=.25, quality=6)
    _drop(col1)
    t1 = time.time()
    p1 = g1[64] @ R1                                            # back to the final frame (R1 is orthogonal)
    # phase 2: on its side; the gathered shape is the new rest shape; the tail sinks under its weight
    col2 = _mesh_obj('SIM_fill_tmp', fv, ff)
    temps = [col2]
    if rest == 'plate':
        g = _box('SIM_ground', 60.0, 60.0, 2.0)
        g.location = (0, 0, float(fv[:, 2].min()) - .012 - 1.0)
        temps.append(g)
    g2 = _cloth_sim(p1, faces, pins, temps, cfg, 30, {30}, selfcol=True, dmin=.0035, gravity=1.0 if rest == 'plate' else .06, quality=6)
    for t in temps:
        _drop(t)
    final = g2[30] / k
    if skin_mat is None:
        skin_mat = bpy.data.materials.get('SIM_skin') or skin('SIM_skin')
    if filling_mat is None:
        filling_mat = bpy.data.materials.get('SIM_filling') or filling('SIM_filling')
    ob = _mesh_obj(name, final, faces, collection=collection, smooth=True, material=skin_mat)
    uvl = ob.data.uv_layers.new(name='UVMap')
    li = np.empty(len(ob.data.loops), np.int32)
    ob.data.loops.foreach_get('vertex_index', li)
    uvl.data.foreach_set('uv', uv[li].astype(np.float32).ravel())
    fl = _mesh_obj(name + '_filling', fv / k * .985, ff, collection=collection, smooth=True, material=filling_mat)
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons([Vector(v) for v in (fv / k)], ff)
    und = np.empty(len(final), np.float32)
    for i, v in enumerate(final):
        hit = tree.find_nearest(Vector(v))
        dist = hit[3] if hit and hit[3] is not None else 1.0
        und[i] = min(1.0, max(0.0, 1.0 - (dist - .0010) / .0022))
    ob.data.attributes.new('under', 'FLOAT', 'POINT').data.foreach_set('value', und)
    sub = ob.modifiers.new('SIM_subdiv', 'SUBSURF')
    sub.levels = sub.render_levels = int(subdivide)
    so = ob.modifiers.new('SIM_thick', 'SOLIDIFY')
    so.thickness, so.offset = sheet_mm / 1000.0, 1.0
    fl.parent = ob
    ob.location = location
    ob.rotation_euler = (0, 0, (rnd.uniform(0, 6.283) if heading is None else heading) + math.pi)   # the tail is at local -X
    bpy.context.view_layer.update()
    _say('soft_wrap', t0, name=name, pleats=pleats, gather_s='%.0f' % (t1 - t0), on_filling='%d%%' % (100 * float((und > .5).mean())),
         size_mm='%.0f x %.0f x %.0f' % tuple(1000 * (final.max(0) - final.min(0))))
    return ob


# ------------------------------------------------------------------ lines that hang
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


def hang_run(name, points, sag=.035, vary=.5, **kw):
    """A line that runs over several supports (hooks along a wall, poles, a lamp chain): one hang() per span, each
    with its own sag (sag times 1 - vary .. 1 + vary) and seed. Other arguments as hang(). Returns the list."""
    rnd = random.Random(kw.get('seed', 0) * 17 + 3)
    seed = kw.pop('seed', 0)
    tail = kw.pop('tail', 0.0)
    out = []
    for i in range(len(points) - 1):
        out.append(hang('%s_%02d' % (name, i), points[i], points[i + 1], sag=sag * rnd.uniform(1 - vary, 1 + vary), seed=seed + i,
                        tail=tail if i == len(points) - 2 else 0.0, **kw))
    return out


def bundle(name, a, b, count=4, spread=.015, radius=(.003, .007), sag=.05, materials=(), seed=0, **kw):
    """Several lines between the same two places, as cables really run: each with its own thickness, its own sag
    and its own fixing point within `spread` metres of a and b. materials: a list that is used in turn.
    Other arguments as hang(). Returns the list."""
    rnd = random.Random(seed * 53 + 9)
    out = []
    for i in range(count):
        ja = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * spread
        jb = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * spread
        out.append(hang('%s_%02d' % (name, i), Vector(a) + ja, Vector(b) + jb, sag=sag * rnd.uniform(.7, 1.5),
                        radius=rnd.uniform(*radius) if isinstance(radius, (tuple, list)) else radius, seed=seed * 7 + i,
                        material=materials[i % len(materials)] if materials else None, **kw))
    return out


# ------------------------------------------------------------------ air: steam, smoke, a beam of light
def plume(name, location, radius=.10, height=.8, density=1.0, rise=.30, lean=(0.0, 0.0), wisps=1.0, kind='steam',
          color=None, collection=None, seed=0):
    """Steam or smoke that does not look like cotton wool. Cotton comes from a dense, even, blobby volume lit from
    the front; this one is thin (you see through it), made of stretched filaments that rise and curl (a ridged
    noise, pulled out along the flow and bent by a second noise, both moving up and churning with Scene Time: no
    simulation, no cache), it widens and fades as it rises, and it scatters light forward, so it glows when a lamp
    is BEHIND it and nearly vanishes when lit from the front, as real steam does.

    location   the foot of the plume (centre of the pot's rim, the tip of the cigarette, the vent)
    radius     of the plume at its foot; it is about 2.5 times as wide at the top
    height     how far it rises before it has thinned to nothing
    density    1: thin steam over a bowl. 2 to 3: a boiling pot. .4: breath, a cup. Smoke: 1.5 to 4
    rise       metres per second (steam over food .2 to .4, a kettle .8, incense smoke .08)
    lean       how far the top is pushed sideways by a draught, (x, y) in metres
    wisps      1: filaments. 0: softer and fuller. 2: a few thin threads
    kind       'steam' (white, glows against the light) or 'smoke' (grey-blue, also seen in front light)
    Cost (measured, H100, 4K): three plumes that cover a sixth of the frame add 18 s to a 24 s frame, so about
    6 s for each; the box is as tight as the plume. Nothing to bake; a few kB in the file.
    Seen in pictures: density 1 at the first setting was a dense white column with a cut-off top; the default was
    then halved and the fade to the top made stronger, and THAT setting has not been seen in a picture: look at
    your own frame and set `density` (about .4 for a cup, 1 for a pot, 2 for a steamer). Returns the object (a box with a volume material)."""
    wtop = radius * 2.6
    hw = wtop + max(abs(lean[0]), abs(lean[1]))
    v = [(-hw, -hw, 0), (hw, -hw, 0), (hw, hw, 0), (-hw, hw, 0), (-hw, -hw, height), (hw, -hw, height), (hw, hw, height), (-hw, hw, height)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = _mesh_obj(name, v, f, collection=collection)
    ob.location = location
    mat = bpy.data.materials.new(name + '_vol')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    smoke = kind == 'smoke'
    vol.inputs['Color'].default_value = (*(color or ((.42, .45, .50) if smoke else (.96, .96, .96))), 1)
    vol.inputs['Anisotropy'].default_value = .35 if smoke else .72
    nt.links.new(vol.outputs[0], out.inputs['Volume'])
    co = nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(co, sep.inputs[0])
    z01 = _m(nt, 'DIVIDE', sep.outputs['Z'], height, clamp=True)
    z2 = _m(nt, 'MULTIPLY', z01, z01)
    xl = _m(nt, 'SUBTRACT', sep.outputs['X'], _m(nt, 'MULTIPLY', z2, lean[0]))
    yl = _m(nt, 'SUBTRACT', sep.outputs['Y'], _m(nt, 'MULTIPLY', z2, lean[1]))
    r = _m(nt, 'SQRT', _m(nt, 'ADD', _m(nt, 'MULTIPLY', xl, xl), _m(nt, 'MULTIPLY', yl, yl)))
    rz = _m(nt, 'MULTIPLY', _m(nt, 'ADD', .8, _m(nt, 'MULTIPLY', _m(nt, 'POWER', z01, .8), 1.8)), radius)
    q = _m(nt, 'DIVIDE', r, rz)
    core = _m(nt, 'SUBTRACT', 1.0, _m(nt, 'MULTIPLY', q, q), clamp=True)
    fps = bpy.context.scene.render.fps
    stretch = 2.4
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.0, 1.0, 1.0 / stretch)
    mp.inputs['Location'].default_value = (seed * .37, seed * .11, 0.0)
    nt.links.new(_xyz(nt, xl, yl, sep.outputs['Z']), mp.inputs['Vector'])
    _drift(mp.inputs['Location'], 'default_value', 2, -rise / fps / stretch)
    warp = _noise4(nt, mp.outputs['Vector'], 1.1 / radius, 2.0, .5, seed * 2.3, .22)
    wv = _vm(nt, 'SCALE', _vm(nt, 'SUBTRACT', warp.outputs['Color'], (.5, .5, .5)), scale=radius * (.9 + .5 * wisps))
    fine = _noise4(nt, _vm(nt, 'ADD', mp.outputs['Vector'], wv), 2.1 / radius, 6.0, .62, seed * 3.7 + 5.0, .30)
    # filaments: the thin sheets where the noise crosses its middle value (the values of a noise crowd round 0.5)
    ridge = _m(nt, 'SUBTRACT', 1.0, _m(nt, 'MULTIPLY', _m(nt, 'ABSOLUTE', _m(nt, 'SUBTRACT', fine.outputs['Fac'], .5)), 5.0 + 13.0 * wisps), clamp=True)
    puff = _m(nt, 'MULTIPLY', _m(nt, 'SUBTRACT', warp.outputs['Fac'], .5 - .18 / (.4 + wisps), clamp=True), 4.0, clamp=True)   # gaps
    wisp = _m(nt, 'MULTIPLY', _m(nt, 'MULTIPLY', ridge, ridge), puff)
    foot = _m(nt, 'MULTIPLY', z01, 14.0, clamp=True)
    fade = _m(nt, 'POWER', _m(nt, 'SUBTRACT', 1.0, z01, clamp=True), 2.0)
    d = _m(nt, 'MULTIPLY', _m(nt, 'MULTIPLY', _m(nt, 'MULTIPLY', core, wisp), _m(nt, 'MULTIPLY', foot, fade)),
           density * (1.2 if smoke else 1.1) / radius)
    nt.links.new(d, vol.inputs['Density'])
    ob.data.materials.append(mat)
    return ob


def beam(name, origin, target, spread_deg=14.0, length=None, strength_w=600.0, lamp=None, haze=.10, dust=.6,
         motes=1500, mote_mm=.5, color=(1.0, .95, .86), collection=None, seed=0):
    """A beam of light you can see: a projector's cone in a smoky booth, the sweep of a lighthouse lens, sun through a
    roof light. Three things together: a spot lamp; a cone of thin haze exactly where the light is (a volume
    only inside the cone costs a tenth of a room full of haze); and dust motes, small bright grains that drift
    in it and glint (Geometry Nodes with Scene Time).

    origin, target  where the light leaves and what it points at
    spread_deg      full angle of the cone;  length: how far the visible cone reaches (default: to the target)
    lamp            an existing spot lamp object to use (it is not changed); None makes one of strength_w watts
    haze            density of the air in the beam, per metre (.05 clean room, .1 dusty, .3 smoke)
    dust            0: even haze (fastest). up to 1: the haze is uneven and drifts slowly, as smoke in still air
    motes           how many grains (0: none); mote_mm: their size. They read only where the beam is bright and the
                    background dark
    To turn the beam (a lighthouse), parent the three objects to an empty and turn that.
    Cost (measured, H100, 4K): cone and 2,500 motes add 12 s to a 31 s frame. Nothing to bake.
    Use it only where the spot is the main light: the haze scatters every light in the scene, so in a bright room
    the cone shows as a grey wedge with a visible end (seen in the test picture).
    Returns dict(lamp=, cone=, motes=)."""
    o, t = Vector(origin), Vector(target)
    dirv = (t - o)
    L = float(length or dirv.length)
    rot = dirv.to_track_quat('-Z', 'Y').to_euler()
    rnd = random.Random(seed * 911 + 1)
    if lamp is None:
        ld = bpy.data.lights.new(name + '_LAMP', 'SPOT')
        ld.energy, ld.color = strength_w, color[:3]
        ld.spot_size, ld.spot_blend, ld.shadow_soft_size = math.radians(spread_deg), .35, .01
        lamp = _link(bpy.data.objects.new(name + '_LAMP', ld), collection)
        lamp.location, lamp.rotation_euler = o, rot
    tan = math.tan(math.radians(spread_deg) / 2) * 1.06
    seg = 40
    verts = [(0.0, 0.0, 0.0)] + [(L * tan * math.cos(2 * math.pi * i / seg), L * tan * math.sin(2 * math.pi * i / seg), -L) for i in range(seg)]
    faces = [(0, 1 + (i + 1) % seg, 1 + i) for i in range(seg)] + [tuple(range(1, seg + 1))]
    cone = _mesh_obj(name + '_cone', verts, faces, collection=collection)
    cone.location, cone.rotation_euler = o, rot
    cone.visible_shadow = False
    mat = bpy.data.materials.new(name + '_haze')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    sca = nt.nodes.new('ShaderNodeVolumeScatter')
    sca.inputs['Color'].default_value = (1, 1, 1, 1)
    sca.inputs['Anisotropy'].default_value = .55
    sca.inputs['Density'].default_value = haze
    nt.links.new(sca.outputs[0], out.inputs['Volume'])
    if dust > 0:
        co = nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        nz = _noise4(nt, co, 5.0, 4.0, .6, seed * 1.9, .05, distortion=.8)
        nt.links.new(_m(nt, 'MULTIPLY', _m(nt, 'ADD', 1.0 - dust * .75, _m(nt, 'MULTIPLY', nz.outputs['Fac'], dust * 1.5)), haze), sca.inputs['Density'])
    cone.data.materials.append(mat)
    res = dict(lamp=lamp, cone=cone, motes=None)
    if motes:
        pts, ph, sz = [], [], []
        while len(pts) < motes:
            zz = L * rnd.uniform(.03, 1.0)
            rr = zz * tan * .92 * math.sqrt(rnd.random())
            an = rnd.uniform(0, 6.283)
            pts.append((rr * math.cos(an), rr * math.sin(an), -zz))
            ph.append((rnd.random() * 6.283, rnd.random() * 6.283, rnd.random() * 6.283))
            sz.append(rnd.uniform(.5, 1.6))
        mo = _mesh_obj(name + '_motes', pts, collection=collection)
        mo.location, mo.rotation_euler = o, rot
        mo.data.attributes.new('ph', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.asarray(ph, np.float32).ravel())
        mo.data.attributes.new('sz', 'FLOAT', 'POINT').data.foreach_set('value', np.asarray(sz, np.float32))
        grain = _ico(name + '_grain', mote_mm / 2000.0, collection)
        gm = bpy.data.materials.new(name + '_dust')
        gp = _principled(gm)
        gp.inputs['Base Color'].default_value = (.9, .88, .82, 1)
        gp.inputs['Roughness'].default_value = .6
        grain.data.materials.append(gm)
        ng, gi, go = _gn(name + '_motes')
        tm = ng.nodes.new('GeometryNodeInputSceneTime')
        wob = _vm(ng, 'SCALE', _vm(ng, 'SINE', _vm(ng, 'ADD', _attr(ng, 'ph', 'FLOAT_VECTOR'),
                                                    _vm(ng, 'SCALE', (.7, .53, .31), scale=tm.outputs['Seconds']))), scale=.035)
        sp = ng.nodes.new('GeometryNodeSetPosition')
        ng.links.new(gi.outputs[0], sp.inputs['Geometry'])
        ng.links.new(wob, sp.inputs['Offset'])
        _instance(ng, sp.outputs['Geometry'], grain, go, scale=_attr(ng, 'sz', 'FLOAT'))
        mo.modifiers.new('SIM_motes', 'NODES').node_group = ng
        res['motes'] = mo
    return res


# ------------------------------------------------------------------ falling things, driven by Scene Time
def _gn(name):
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    return ng, ng.nodes.new('NodeGroupInput'), ng.nodes.new('NodeGroupOutput')


def _attr(ng, name, kind='FLOAT'):
    n = ng.nodes.new('GeometryNodeInputNamedAttribute')
    n.data_type = kind
    n.inputs['Name'].default_value = name
    return n.outputs['Attribute']


def _instance(ng, points, src, group_out, scale=None, rotation=None):
    """Put the geometry of object `src` on every point and send the result to the group's output."""
    oi = ng.nodes.new('GeometryNodeObjectInfo')
    oi.inputs['Object'].default_value = src
    if 'As Instance' in oi.inputs:
        oi.inputs['As Instance'].default_value = True
    io = ng.nodes.new('GeometryNodeInstanceOnPoints')
    ng.links.new(points, io.inputs['Points'])
    ng.links.new(oi.outputs['Geometry'], io.inputs['Instance'])
    if scale is not None:
        ng.links.new(scale, io.inputs['Scale'])
    if rotation is not None:
        ng.links.new(rotation, io.inputs['Rotation'])
    ng.links.new(io.outputs['Instances'], group_out.inputs[0])
    return io


def _ico(name, radius, collection=None, stretch=1.0, base=False):
    """A small ball (an icosphere of 42 vertices), kept out of the render: it is only instanced."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=radius)
    for v in bm.verts:
        v.co.z = v.co.z * stretch + (radius * stretch if base else 0.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    ob = _link(bpy.data.objects.new(name, me), collection)
    ob.hide_render = ob.hide_viewport = True
    return ob


def _streak(name, direction, length, radius, collection=None, sides=5):
    """A thin stick from the origin along `direction`, kept out of the render: it is only instanced."""
    d = Vector(direction).normalized()
    u = d.orthogonal().normalized()
    w = d.cross(u)
    verts, faces = [], []
    for end in (0.0, length):
        for i in range(sides):
            an = 2 * math.pi * i / sides
            verts.append(tuple(d * end + (u * math.cos(an) + w * math.sin(an)) * radius))
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((i, j, sides + j, sides + i))
    faces += [tuple(range(sides - 1, -1, -1)), tuple(range(sides, 2 * sides))]
    ob = _mesh_obj(name, verts, faces, collection=collection, smooth=True)
    ob.hide_render = ob.hide_viewport = True
    return ob


def _water(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        p = _principled(m)
        p.inputs['Base Color'].default_value = (1, 1, 1, 1)
        p.inputs['Transmission Weight'].default_value = 1.0
        p.inputs['Roughness'].default_value = .04
        p.inputs['IOR'].default_value = 1.33
    return m


def rain(name, box, count=6000, speed=8.0, slant=(.12, 0.0), streak=None, width_mm=1.4, material=None, collection=None, seed=0):
    """Rain in a box of air: `count` streaks that fall for ever (each re-enters at the top when it leaves at the
    bottom), moved by Geometry Nodes that read Scene Time. A drop falls 33 cm per frame, so what a camera records
    is a streak, not a drop: streak length defaults to speed / 48 (a 1/48 s exposure).

    box     ((x0, y0, z0), (x1, y1, z1)): the air the rain fills. Keep it to what the camera sees and no deeper
            than 10 to 15 m: 6,000 streaks in 8 x 6 x 5 m is steady rain, 20,000 a downpour
    speed   metres per second (rain 7 to 9, drizzle 2 to 4, snow .8 with streak=.004 and width_mm=4)
    slant   sideways drift per metre of fall, (x, y): wind
    Rain is seen only against the dark with a light behind or beside it: put a lamp there. Cost (measured, 4K):
    9,000 streaks add 6 s to a 22 s frame; build under 1 s; the file grows by about 0.2 MB. Returns the object."""
    (x0, y0, z0), (x1, y1, z1) = box
    H = z1 - z0
    rnd = np.random.default_rng(seed * 31 + 4)
    ex, ey = abs(slant[0]) * H, abs(slant[1]) * H
    pts = np.stack([rnd.uniform(x0 - ex, x1 + ex, count), rnd.uniform(y0 - ey, y1 + ey, count), np.full(count, z1)], 1)
    ob = _mesh_obj(name, pts, collection=collection)
    ob.data.attributes.new('ph', 'FLOAT', 'POINT').data.foreach_set('value', rnd.random(count).astype(np.float32))
    ob.data.attributes.new('sp', 'FLOAT', 'POINT').data.foreach_set('value', (speed * rnd.uniform(.8, 1.2, count)).astype(np.float32))
    st = _streak(name + '_streak', (slant[0], slant[1], -1.0), streak or speed / 48.0, width_mm / 2000.0, collection)
    st.data.materials.append(material or _water('SIM_water'))
    ng, gi, go = _gn(name)
    tm = ng.nodes.new('GeometryNodeInputSceneTime')
    fall = _m(ng, 'MULTIPLY', _m(ng, 'FRACT', _m(ng, 'ADD', _attr(ng, 'ph'), _m(ng, 'MULTIPLY', tm.outputs['Seconds'], _m(ng, 'DIVIDE', _attr(ng, 'sp'), H)))), H)
    off = _xyz(ng, _m(ng, 'MULTIPLY', fall, slant[0]), _m(ng, 'MULTIPLY', fall, slant[1]), _m(ng, 'MULTIPLY', fall, -1.0))
    sp = ng.nodes.new('GeometryNodeSetPosition')
    ng.links.new(gi.outputs[0], sp.inputs['Geometry'])
    ng.links.new(off, sp.inputs['Offset'])
    _instance(ng, sp.outputs['Geometry'], st, go)
    ob.modifiers.new('SIM_rain', 'NODES').node_group = ng
    return ob


def drips(name, points, fall=2.0, period=(.7, 2.4), size_mm=4.0, per_point=1, material=None, collection=None, seed=0):
    """Drops that let go, fall faster and faster, and let go again: from an eave, a tap, a pipe joint, the edge of
    an awning, wet laundry. Each drop has its own rhythm, so no two fall together.

    points     where drops form (world positions): give many, 20 along an eave rather than 3
    fall       how far each falls before it lands, in metres: one number or one per point
    period     seconds between two drops of one point, (least, most)
    size_mm    width of a drop; it is drawn out along its path as it gains speed (a round drop is under a pixel)
    Put a light behind them. Cost: build well under 1 s; render cost not measured separately. Returns the object."""
    rnd = np.random.default_rng(seed * 17 + 2)
    P = np.repeat(np.asarray([tuple(p) for p in points], np.float64), per_point, 0)
    n = len(P)
    hg = np.repeat(np.asarray(fall if isinstance(fall, (list, tuple)) else [fall] * len(points), np.float64), per_point)
    P[:, :2] += rnd.normal(0, .004, (n, 2)) * (per_point > 1)
    ob = _mesh_obj(name, P, collection=collection)
    ob.data.attributes.new('ph', 'FLOAT', 'POINT').data.foreach_set('value', rnd.random(n).astype(np.float32))
    ob.data.attributes.new('per', 'FLOAT', 'POINT').data.foreach_set('value', rnd.uniform(period[0], period[1], n).astype(np.float32))
    ob.data.attributes.new('hg', 'FLOAT', 'POINT').data.foreach_set('value', hg.astype(np.float32))
    base = size_mm / 1000.0 * 2.2                                    # length of the drop at rest
    dr = _ico(name + '_drop', size_mm / 2000.0, collection, stretch=2.2, base=True)
    dr.data.materials.append(material or _water('SIM_water'))
    ng, gi, go = _gn(name)
    tm = ng.nodes.new('GeometryNodeInputSceneTime')
    per = _attr(ng, 'per')
    tl = _m(ng, 'MULTIPLY', _m(ng, 'FRACT', _m(ng, 'ADD', _attr(ng, 'ph'), _m(ng, 'DIVIDE', tm.outputs['Seconds'], per))), per)
    d = _m(ng, 'MULTIPLY', _m(ng, 'MULTIPLY', tl, tl), 4.905)
    vis = _m(ng, 'LESS_THAN', d, _attr(ng, 'hg'))
    sp = ng.nodes.new('GeometryNodeSetPosition')
    ng.links.new(gi.outputs[0], sp.inputs['Geometry'])
    ng.links.new(_xyz(ng, 0.0, 0.0, _m(ng, 'MULTIPLY', _m(ng, 'MINIMUM', d, _attr(ng, 'hg')), -1.0)), sp.inputs['Offset'])
    stretch = _m(ng, 'ADD', 1.0, _m(ng, 'DIVIDE', _m(ng, 'MULTIPLY', tl, 9.81 / 48.0), base))
    _instance(ng, sp.outputs['Geometry'], dr, go, scale=_xyz(ng, vis, vis, _m(ng, 'MULTIPLY', vis, stretch)))
    ob.modifiers.new('SIM_drips', 'NODES').node_group = ng
    return ob


def sparks(name, origin, direction=(0, 0, 1), count=160, speed=(2.0, 6.0), spread_deg=35.0, life=(.25, .8), every=(.5, 1.6),
           size_mm=1.6, strength=80.0, color=(1.0, .5, .12), collection=None, seed=0):
    """Sparks from a weld, a grinder, a fire, a short circuit: each flies off, arcs down under gravity, thins and
    goes out, and the next one leaves from the same place; drawn as the streak a 1/48 s exposure records.

    origin, direction   where they come from and which way they are thrown
    speed, spread_deg   metres per second (least, most) and the half angle of the cone they fill
    life, every         seconds a spark lasts, and seconds between two sparks of one emitter (least, most each)
    strength            emission of the streaks; they light nothing themselves: add a small flickering lamp
    Cost: build well under 1 s; render cost not measured separately. Returns the object."""
    rnd = np.random.default_rng(seed * 13 + 6)
    dv = Vector(direction).normalized()
    u = dv.orthogonal().normalized()
    w = dv.cross(u)
    v0 = []
    for _ in range(count):
        an, off = rnd.uniform(0, 6.283), math.tan(math.radians(spread_deg)) * math.sqrt(rnd.random())
        v0.append(tuple((dv + (u * math.cos(an) + w * math.sin(an)) * off).normalized() * rnd.uniform(*speed)))
    ob = _mesh_obj(name, [tuple(origin)] * count, collection=collection)
    at = ob.data.attributes
    at.new('v0', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.asarray(v0, np.float32).ravel())
    at.new('ph', 'FLOAT', 'POINT').data.foreach_set('value', rnd.random(count).astype(np.float32))
    at.new('per', 'FLOAT', 'POINT').data.foreach_set('value', rnd.uniform(every[0], every[1], count).astype(np.float32))
    at.new('life', 'FLOAT', 'POINT').data.foreach_set('value', rnd.uniform(life[0], life[1], count).astype(np.float32))
    st = _streak(name + '_streak', (0, 0, -1), 1.0, size_mm / 2000.0, collection, sides=4)
    m = bpy.data.materials.new(name + '_glow')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (*color, 1)
    em.inputs['Strength'].default_value = strength
    nt.links.new(em.outputs[0], nt.nodes.new('ShaderNodeOutputMaterial').inputs['Surface'])
    st.data.materials.append(m)
    ng, gi, go = _gn(name)
    tm = ng.nodes.new('GeometryNodeInputSceneTime')
    per, lf, v = _attr(ng, 'per'), _attr(ng, 'life'), _attr(ng, 'v0', 'FLOAT_VECTOR')
    tl = _m(ng, 'MULTIPLY', _m(ng, 'FRACT', _m(ng, 'ADD', _attr(ng, 'ph'), _m(ng, 'DIVIDE', tm.outputs['Seconds'], per))), per)
    alive = _m(ng, 'LESS_THAN', tl, lf)
    off = _vm(ng, 'ADD', _vm(ng, 'SCALE', v, scale=tl), _xyz(ng, 0.0, 0.0, _m(ng, 'MULTIPLY', _m(ng, 'MULTIPLY', tl, tl), -4.905)))
    vel = _vm(ng, 'ADD', v, _xyz(ng, 0.0, 0.0, _m(ng, 'MULTIPLY', tl, -9.81)))
    sp = ng.nodes.new('GeometryNodeSetPosition')
    ng.links.new(gi.outputs[0], sp.inputs['Geometry'])
    ng.links.new(off, sp.inputs['Offset'])
    try:
        al = ng.nodes.new('FunctionNodeAlignRotationToVector')
    except RuntimeError:
        al = ng.nodes.new('FunctionNodeAlignEulerToVector')
    al.axis = 'Z'
    ng.links.new(vel, al.inputs['Vector'])
    thin = _m(ng, 'MULTIPLY', alive, _m(ng, 'SUBTRACT', 1.0, _m(ng, 'MULTIPLY', _m(ng, 'DIVIDE', tl, lf), .7), clamp=True))
    ln = _m(ng, 'MULTIPLY', alive, _m(ng, 'DIVIDE', _vm(ng, 'LENGTH', vel), 48.0))
    _instance(ng, sp.outputs['Geometry'], st, go, scale=_xyz(ng, thin, thin, ln), rotation=al.outputs['Rotation'])
    ob.modifiers.new('SIM_sparks', 'NODES').node_group = ng
    return ob
