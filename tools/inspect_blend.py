"""Writes a description of a saved shot file, to compare a rebuilt file with the delivered one.

    blender -b --factory-startup --disable-autoexec FILE.blend -t 6 -P tools/inspect_blend.py -- OUT.json

What is recorded: every render and Cycles setting, the frame range and camera; per object its type, data and
modifiers; per mesh the number of vertices and polygons and a digest of the vertex positions; every node tree
(materials, world, geometry nodes, compositor) as a digest of its nodes, values and links; images with a digest
of their pixels; lamps; animation curves; and the evaluated scene at the first, middle and last frame (number of
instances and sums over their positions), which covers motion and instancing. tools/compare_blend.py compares two
such descriptions."""
import hashlib
import json
import sys

import bpy
import numpy as np

OUT = sys.argv[sys.argv.index('--') + 1]
sc = bpy.context.scene


def val(v):
    if isinstance(v, float):
        return float('%.6g' % v)
    if isinstance(v, (bool, int, str)) or v is None:
        return v
    if isinstance(v, (set, frozenset)):
        return sorted(str(x) for x in v)
    if isinstance(v, bpy.types.ID):            # a pointer to an object, collection, image, ...: its kind and name
        return [type(v).__name__, v.name]
    try:
        return [val(x) for x in v]
    except TypeError:
        return type(v).__name__


def props(x, skip=()):
    d = {}
    for p in x.bl_rna.properties:
        k = p.identifier
        if k == 'rna_type' or k in skip or p.type not in ('BOOLEAN', 'INT', 'FLOAT', 'STRING', 'ENUM'):
            continue
        try:
            d[k] = val(getattr(x, k))
        except Exception:
            pass
    return d


def digest(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def tree(nt):
    nodes = []
    for n in nt.nodes:
        ins = []
        for s in n.inputs:
            value = val(s.default_value) if hasattr(s, 'default_value') else None
            # These Color Balance controls store RGB. Blender 4.5 can leave the
            # unused fourth socket component uninitialized on different CPUs.
            if n.type == 'COLORBALANCE' and s.identifier in ('Color Offset', 'Color Power', 'Color Slope'):
                value = value[:3]
            ins.append([s.identifier, value])
        outs = [[s.identifier, val(s.default_value) if hasattr(s, 'default_value') else None] for s in n.outputs]
        own = props(n, skip=('location', 'location_absolute', 'width', 'height', 'select', 'dimensions', 'warning_propagation'))
        extra = {}
        for attr in ('node_tree', 'image', 'object', 'collection'):
            if hasattr(n, attr) and getattr(n, attr) is not None:
                extra[attr] = getattr(n, attr).name
        if hasattr(n, 'color_ramp') and n.color_ramp:
            extra['ramp'] = [[val(e.position), val(e.color)] for e in n.color_ramp.elements]
        if hasattr(n, 'mapping') and getattr(n, 'mapping', None) and hasattr(n.mapping, 'curves'):
            extra['curves'] = [[val(pt.location) for pt in cu.points] for cu in n.mapping.curves]
        nodes.append([n.bl_idname, n.name, own, ins, outs, extra])
    links = sorted([l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier] for l in nt.links)
    return dict(nodes=len(nt.nodes), links=len(nt.links), digest=digest([sorted(nodes, key=lambda x: x[1]), links]))


R = dict(file=bpy.data.filepath.split('/')[-1], blender=bpy.app.version_string)
R['scene'] = dict(frames=[sc.frame_start, sc.frame_end], camera=sc.camera.name if sc.camera else None,
                  render=props(sc.render, skip=('filepath', 'frame_path')), cycles=props(sc.cycles),
                  view=props(sc.view_settings), display=props(sc.display_settings),
                  image=props(sc.render.image_settings), objects=len(sc.objects))

objs = {}
for ob in sorted(bpy.data.objects, key=lambda o: o.name):
    e = dict(type=ob.type, data=ob.data.name if ob.data else None, parent=ob.parent.name if ob.parent else None,
             hide_render=ob.hide_render, mods=[[m.type, m.name, digest(props(m))] for m in ob.modifiers],
             mats=[s.material.name if s.material else None for s in ob.material_slots])
    for m in ob.modifiers:
        if m.type == 'NODES' and m.node_group is not None:
            e.setdefault('gn', []).append(m.node_group.name)
    objs[ob.name] = e
R['objects'] = dict(count=len(objs), by_type={}, digest=digest(objs))
for e in objs.values():
    R['objects']['by_type'][e['type']] = R['objects']['by_type'].get(e['type'], 0) + 1
R['object_names'] = digest(sorted(objs))
R['lock'] = dict(samples=int(sc.cycles.samples), time_limit=float(sc.cycles.time_limit))      # unrounded: for reference/lock.json

meshes, nv, npoly = {}, 0, 0
for me in sorted(bpy.data.meshes, key=lambda m: m.name):
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', co)
    meshes[me.name] = [n, len(me.polygons), hashlib.sha1(np.round(co.astype(np.float64), 4).tobytes()).hexdigest()[:16]]
    nv += n
    npoly += len(me.polygons)
R['meshes'] = dict(count=len(meshes), vertices=nv, polygons=npoly, digest=digest(meshes))
R['mesh_table'] = meshes

trees = {}
for m in bpy.data.materials:
    if m.node_tree:
        trees['MAT ' + m.name] = tree(m.node_tree)
for w in bpy.data.worlds:
    if w.node_tree:
        trees['WORLD ' + w.name] = tree(w.node_tree)
for g in bpy.data.node_groups:
    trees['GROUP ' + g.name] = tree(g)
if sc.node_tree:
    trees['COMPOSITOR'] = tree(sc.node_tree)
R['node_trees'] = dict(count=len(trees), nodes=sum(t['nodes'] for t in trees.values()), digest=digest(trees))
R['node_tree_table'] = {k: v['digest'] for k, v in trees.items()}

imgs = {}
for im in bpy.data.images:
    if im.type in ('RENDER_RESULT', 'COMPOSITING'):      # left by a render in the session that saved the file
        continue
    w, h = im.size
    d = None
    if 0 < w * h <= 8192 * 8192:
        try:
            buf = np.empty(w * h * im.channels, np.float32)
            im.pixels.foreach_get(buf)
            d = hashlib.sha1(np.round(buf.astype(np.float64), 3).tobytes()).hexdigest()[:16]
        except Exception as ex:
            d = 'unreadable: %r' % ex
    imgs[im.name] = dict(size=[w, h], source=im.source, packed=bool(im.packed_file), pixels=d)
R['images'] = imgs

R['lights'] = {l.name: props(l) for l in bpy.data.lights}
R['cameras'] = {c.name: dict(props(c), dof=props(c.dof)) for c in bpy.data.cameras}

acts = {}
for a in bpy.data.actions:
    n, s = 0, 0.0
    fcs = getattr(a, 'fcurves', [])
    for fc in fcs:
        k = len(fc.keyframe_points)
        if k:
            co = np.empty(k * 2, np.float32)
            fc.keyframe_points.foreach_get('co', co)
            s += float(np.abs(co.astype(np.float64)).sum())
        n += k
        s += len(fc.modifiers) * 1000.0
    acts[a.name] = [len(fcs), n, float('%.7g' % s)]
R['animation'] = dict(actions=len(acts), curves=sum(v[0] for v in acts.values()), keys=sum(v[1] for v in acts.values()),
                      digest=digest(acts))
R['action_table'] = acts

ev = {}
N = sc.frame_end
for f in (1, (1 + N) // 2, N):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    cnt, tris = 0, 0
    acc = np.zeros(4, np.float64)
    per = {}
    seen = {}
    for inst in dg.object_instances:
        ob = inst.object
        cnt += 1
        t = inst.matrix_world.translation
        acc += (t.x, t.y, t.z, abs(t.x) + abs(t.y) + abs(t.z))
        per[ob.name] = per.get(ob.name, 0) + 1
        if ob.type == 'MESH' and ob.data is not None:
            key = ob.data.name_full if not inst.is_instance else 'I ' + ob.data.name_full
            if key not in seen:
                seen[key] = len(ob.data.polygons)
            tris += seen[key]
    cam = sc.camera.evaluated_get(dg) if sc.camera else None
    ev[str(f)] = dict(instances=cnt, polygons_with_instances=tris, sum_xyz=[float('%.7g' % v) for v in acc],
                      objects=len(per), per_object=digest(per),
                      camera=[val(list(row)) for row in cam.matrix_world] if cam else None,
                      lens=val(cam.data.lens) if cam else None,
                      focus=val(cam.data.dof.focus_distance) if cam else None, fstop=val(cam.data.dof.aperture_fstop) if cam else None)
R['evaluated'] = ev

json.dump(R, open(OUT, 'w'), indent=1, sort_keys=True)
print('INSPECT wrote', OUT)
