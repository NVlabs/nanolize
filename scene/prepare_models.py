"""Prepare the Poly Haven models in Blender. Run via prepare_assets.py."""

import json
import math
import os
from pathlib import Path
import re
import sys

import bpy


def _world_box(objs):
    from mathutils import Vector
    lo, hi = Vector((1e9, 1e9, 1e9)), Vector((-1e9, -1e9, -1e9))
    for o in objs:
        m = o.matrix_world if o.parent is not None else o.matrix_basis     # true also for an object that is hidden
        for c in o.bound_box:
            p = m @ Vector(c)
            lo, hi = Vector(map(min, lo, p)), Vector(map(max, hi, p))
    return lo, hi


def _tris(me):
    me.calc_loop_triangles()
    return len(me.loop_triangles)


def _select(objs, active=None):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


_SCATTER = ('GeometryNodeObjectInfo', 'GeometryNodeCollectionInfo', 'GeometryNodeInstanceOnPoints', 'GeometryNodeDistributePointsOnFaces')


def _scatters(o):
    """True for an object that a node modifier builds out of other objects (a demonstration that strews the model
    over a patch of ground): that is not the model. A node modifier that only smooths or shades ('Smooth by
    Angle', which most files carry) leaves the object what it is."""
    for m in o.modifiers:
        if m.type != 'NODES' or m.node_group is None:
            continue
        todo, seen = [m.node_group], set()
        while todo:
            g = todo.pop()
            if g.name in seen:
                continue
            seen.add(g.name)
            for n in g.nodes:
                if n.bl_idname in _SCATTER:
                    return True
                if n.bl_idname == 'GeometryNodeGroup' and n.node_tree is not None:
                    todo.append(n.node_tree)
    return False


def _rig_handles():
    """Names of the objects that only draw the handles of a rig: the shapes an armature gives its bones, and what
    lies in a collection the makers call `wdg_...` (arrows, and words such as "Open" and "Close" cut as meshes).
    They are an animator's controls beside the thing, not part of it."""
    names = set()
    for o in bpy.data.objects:
        if o.type == 'ARMATURE' and o.pose:
            names.update(b.custom_shape.name for b in o.pose.bones if b.custom_shape)
        if o.name.startswith('wdg_'):
            names.add(o.name)
    for c in bpy.data.collections:
        if c.name.startswith('wdg_'):
            names.update(o.name for o in c.all_objects)
    return names


def _source_objects(sid):
    """The objects of the source file that are the model: those of the collection named like the item (or of its
    `_static` collection), without demonstration objects that scatter the others and without a rig's handles."""
    handles = _rig_handles()

    def plain(o):
        # Text objects are left out: in the source files they are notes and
        # rig labels ("Open", "Close"), not part of the thing.
        return (o.type in ('MESH', 'CURVE', 'SURFACE') and o.name not in handles and not _scatters(o)
                and not (o.type == 'MESH' and len(o.data.polygons) == 0))
    for name in (sid, sid + '_static', sid + '_geometry'):
        col = bpy.data.collections.get(name)
        if col:
            objs = [o for o in col.all_objects if plain(o)]
            if objs:
                return objs
    objs = [o for o in bpy.data.objects if plain(o)]
    if not objs:                                         # everything is made by node modifiers: they are applied
        col = bpy.data.collections.get(sid)
        objs = [o for o in (col.all_objects if col else bpy.data.objects) if o.type == 'MESH' and o.name not in handles]
    return objs


def _pieces(objs):
    """Group the objects into things: an object with its children is one thing, and things whose boxes overlap by
    a third of the smaller footprint are one thing too (a chair of three loose parts). Returns lists of objects."""
    root = {}
    for o in objs:
        r = o
        while r.parent is not None:
            r = r.parent
        root.setdefault(r.name, []).append(o)
    groups = list(root.values())
    boxes = [_world_box(g) for g in groups]
    parent = list(range(len(groups)))

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for i in range(len(groups)):
        for j in range(i):
            (a0, a1), (b0, b1) = boxes[i], boxes[j]
            ox = min(a1.x, b1.x) - max(a0.x, b0.x)
            oy = min(a1.y, b1.y) - max(a0.y, b0.y)
            oz = min(a1.z, b1.z) - max(a0.z, b0.z)
            if ox > 0 and oy > 0 and oz > -0.01:
                small = min((a1.x - a0.x) * (a1.y - a0.y), (b1.x - b0.x) * (b1.y - b0.y))
                if ox * oy > 0.33 * max(small, 1e-9):
                    parent[find(i)] = find(j)
    out = {}
    for i, g in enumerate(groups):
        out.setdefault(find(i), []).extend(g)
    return list(out.values())


CARDS_MIN = 24                                           # fewer see-through loose parts than this are not foliage
PART_MIN = 0.005                                         # a part with this share of a thing's surface is one to keep,
PART_REACH = 0.1                                         # and one as long as this share of the thing (an aerial, a handle)
LONG_MAX = 24                                            # more long parts than this are no aerials: blades of grass
PART = 'lib_part'                                        # a face attribute while a level is made: the part of the face


def _cut_out_slots(me):
    """The material slots of a mesh that are see-through in places: leaves and petals on cards, also glass."""
    out = set()
    for i, m in enumerate(me.materials):
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if (n.type == 'BSDF_PRINCIPLED' and n.inputs['Alpha'].is_linked) or n.type in ('BSDF_TRANSPARENT', 'BSDF_TRANSLUCENT'):
                    out.add(i)
    return out


def _parts(me):
    """The loose parts of a mesh: (the part of every face, the area of every part, whether every part is a card:
    made of see-through material alone, the box round every part: its lowest and its highest corner)."""
    import bmesh
    import numpy as np
    slots = _cut_out_slots(me)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    part, area, card = [-1] * len(bm.faces), [], []
    for f in bm.faces:
        if part[f.index] >= 0:
            continue
        n, stack, a, c = len(area), [f], 0.0, bool(slots)
        part[f.index] = n
        while stack:
            g = stack.pop()
            a += g.calc_area()
            c = c and g.material_index in slots
            for e in g.edges:
                for q in e.link_faces:
                    if part[q.index] < 0:
                        part[q.index] = n
                        stack.append(q)
        area.append(a)
        card.append(c)
    bm.free()
    part = np.array(part, np.int32)
    mid = np.zeros(3 * len(part), np.float32)
    me.polygons.foreach_get('center', mid)
    mid = mid.reshape(-1, 3)
    order = np.argsort(part, kind='stable')              # the faces part by part
    start = np.searchsorted(part[order], np.arange(len(area)))
    return part, np.array(area), np.array(card, bool), np.minimum.reduceat(mid[order], start), np.maximum.reduceat(mid[order], start)


def _without(me_src, faces, part=None):
    """A copy of a mesh without the faces whose numbers are given. With `part` every face of the copy carries the
    number of its part, through whatever is done to the copy later."""
    import bmesh
    me = me_src.copy()
    if part is not None:
        (me.attributes.get(PART) or me.attributes.new(PART, 'INT', 'FACE')).data.foreach_set('value', part)
    if len(faces):
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in faces.tolist()], context='FACES')
        bm.to_mesh(me)
        bm.free()
    return me


def _collapse(me, ratio, name):
    """The mesh with its edges collapsed until `ratio` of the faces is left (the Decimate modifier, which keeps
    UV seams as well as it can). The mesh that is given is used up."""
    if ratio >= 0.98:
        me.name = name
        return me
    ob = bpy.data.objects.new('tmp_lod', me)
    bpy.context.scene.collection.objects.link(ob)
    try:
        mod = ob.modifiers.new('dec', 'DECIMATE')
        mod.decimate_type = 'COLLAPSE'
        mod.ratio = max(0.01, min(1.0, ratio))
        mod.use_collapse_triangulate = True
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    finally:
        bpy.data.objects.remove(ob)
    for k in list(me.keys()):
        new[k] = me[k]
    bpy.data.meshes.remove(me)
    new.name = name
    return new


def _joined(a, b, name):
    """One mesh of two that have the same materials in the same slots. Both are used up."""
    obs = []
    for me in (a, b):
        ob = bpy.data.objects.new('tmp_lod', me)
        bpy.context.scene.collection.objects.link(ob)
        obs.append(ob)
    bpy.context.view_layer.update()                      # the layer still lists the objects that were removed before
    _select(obs, obs[0])
    bpy.ops.object.join()
    me = obs[0].data
    bpy.data.objects.remove(obs[0])
    if b.users == 0:
        bpy.data.meshes.remove(b)
    me.name = name
    return me


def _solid(me_src, name, ratio, parts, gone=None):
    """The mesh, without the faces `gone`, collapsed to `ratio` of its faces. The collapse folds what is thin (a
    board, a blade, a pane of glass, an aerial) until nothing is left of it, or a rag. So a part of some size
    (PART_MIN of the surface, or one of a few that are PART_REACH of the thing long) whose surface is no longer
    about what it was is put back as its makers made it."""
    import numpy as np
    part, area, card, lo, hi = parts
    here = np.ones(len(area), bool)
    if gone is not None:
        here[np.unique(part[gone])] = False
    new = _collapse(_without(me_src, np.zeros(0, np.int64) if gone is None else gone, part), ratio, name)
    ids, left = np.zeros(len(new.polygons), np.int32), np.zeros(len(new.polygons), np.float32)
    new.attributes[PART].data.foreach_get('value', ids)
    new.polygons.foreach_get('area', left)
    after = np.bincount(ids, weights=left, minlength=len(area))
    large = area >= PART_MIN * area[here].sum()
    long = here & ((hi - lo).max(axis=1) >= PART_REACH * float((hi[here].max(axis=0) - lo[here].min(axis=0)).max()))
    if long.sum() <= LONG_MAX:                           # a few: an aerial, a handle. Many are twigs or blades, and may go
        large |= long
    lost = here & large & ((after < 0.4 * area) | (after > 1.6 * area))
    if lost.any():
        rest = _without(new, np.nonzero(lost[ids])[0])            # what the collapse left of them goes
        back = _without(me_src, np.nonzero(~lost[part])[0])
        bpy.data.meshes.remove(new)
        new = _joined(rest, back, name)
        print('LOD %s: %d of %d parts put back whole' % (me_src.name, int(lost.sum()), int(here.sum())))
    if new.attributes.get(PART):
        new.attributes.remove(new.attributes[PART])
    return new


def _outline_differs(me, lighter, share=0.12):
    """Whether the box round a lighter level is not the box round the thing, by `share` of its largest side."""
    import numpy as np
    boxes = []
    for m in (me, lighter):
        co = np.zeros(3 * len(m.vertices), np.float32)
        m.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        boxes.append((co.min(axis=0), co.max(axis=0)))
    (lo, hi), (lo2, hi2) = boxes
    return float(max(np.abs(lo - lo2).max(), np.abs(hi - hi2).max())) > share * float((hi - lo).max())


def _lighter(me_src, name, ratio, parts):
    """A lighter copy of a mesh: its edges collapsed until `ratio` of the faces is left (_solid). Foliage is the
    exception. Its leaves are cards with a cut-out picture, and collapsing cards tears them. So where a mesh
    has many loose parts made of see-through material alone (`parts`, from _parts), some of those are dropped
    whole, the largest kept first, and what stays of them is collapsed mildly. Every other part (a trunk, a
    twig, a pot) is collapsed as any solid thing. A lighter level drops the cards a heavier one dropped and
    more, never others."""
    import random
    import numpy as np
    part, area, card, lo, hi = parts
    cards = [int(i) for i in np.argsort(-area, kind='stable') if card[i]]           # largest first
    if len(cards) < CARDS_MIN:
        return _solid(me_src, name, ratio, parts)
    rnd = random.Random(len(cards))
    keep_share = max(0.12, ratio ** 0.5)                 # half of the saving comes from dropping cards
    first = max(1, int(0.2 * len(cards) * keep_share))
    stays = np.zeros(len(area), bool)
    for i, c in enumerate(cards):                        # a draw for every card, so that the levels agree
        if rnd.random() <= keep_share or i < first:
            stays[c] = True
    for axis in range(3):                                # the outermost cards stay: the outline is theirs
        stays[cards[int(np.argmin(lo[cards, axis]))]] = stays[cards[int(np.argmax(hi[cards, axis]))]] = True
    leaves = _collapse(_without(me_src, np.nonzero(~stays[part])[0]), ratio / keep_share, name)
    if card.all():
        return leaves
    return _joined(_solid(me_src, name, ratio, parts, np.nonzero(card[part])[0]), leaves, name)


def _strip(objs):
    """Take out of the file what the model's faces do not use."""
    import numpy as np
    things = {}
    for o in objs:
        things.setdefault(o['asset_piece'], []).append(o.data)
    for meshes in things.values():
        used = []
        for me in meshes:
            idx = np.zeros(len(me.polygons), np.int32)
            me.polygons.foreach_get('material_index', idx)
            used.append(set(idx.tolist()))
        alike = len({len(me.materials) for me in meshes}) == 1
        for me, own in zip(meshes, used):
            keep = set().union(*used) if alike else own
            for i in reversed(range(len(me.materials))):
                if i not in keep:
                    me.materials.pop(index=i)            # the faces' numbers follow
    for t in list(bpy.data.texts):
        bpy.data.texts.remove(t)
    for kind in ('materials', 'images', 'textures', 'node_groups', 'brushes', 'palettes', 'linestyles', 'actions', 'worlds',
                 'grease_pencils', 'grease_pencils_v3', 'curves', 'fonts', 'cameras', 'lights', 'armatures', 'meshes',
                 'paint_curves', 'particles', 'movieclips', 'sounds', 'masks', 'cache_files', 'lattices', 'metaballs',
                 'volumes', 'pointclouds', 'hair_curves', 'lightprobes', 'speakers'):
        for idb in getattr(bpy.data, kind, ()):
            if idb.use_fake_user and idb.library is None:
                idb.use_fake_user = False
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)


def convert_model(rec, raw, lib):
    from mathutils import Matrix, Vector
    name = rec['id']
    if rec['source'] != 'Poly Haven':
        raise ValueError('Expected a Poly Haven source')
    else:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(raw, rec['got']['blend']), load_ui=False, use_scripts=False)
        for img in bpy.data.images:                      # the 8-bit picture that was fetched in place of an EXR
            p = bpy.path.abspath(img.filepath)
            if p and not os.path.exists(p):
                for ext in ('.jpg', '.png'):
                    q = os.path.splitext(p)[0] + ext
                    if os.path.exists(q):
                        cs = img.colorspace_settings.name
                        img.filepath = q
                        img.reload()
                        img.colorspace_settings.name = cs
                        break
        levels = {0: _source_objects(rec['sid'])}
    sc = bpy.context.scene
    if not levels[0]:
        raise ValueError('no mesh object found in the source of ' + name)
    for old in list(bpy.data.collections):
        if old.name == name:
            old.name = 'src_' + old.name
    # ---- every level: real meshes, no parents, joined into things, rotation and scale applied
    things = {}                                          # lod -> [object]
    for lod, objs in sorted(levels.items()):
        for o in objs:
            if o.name not in sc.collection.objects:
                sc.collection.objects.link(o)
            o.hide_viewport = o.hide_select = o.hide_render = False
        bpy.context.view_layer.update()
        for o in objs:
            o.hide_set(False)
        for lc in bpy.context.view_layer.layer_collection.children:
            lc.exclude = False
        _select(objs)
        bpy.ops.object.make_single_user(object=True, obdata=True)
        bpy.ops.object.convert(target='MESH')
        bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
        # a curve that only guides (the path of a cable) has become a mesh without faces: it is no thing
        groups = _pieces([o for o in objs if o.type == 'MESH' and len(o.data.polygons) > 0])
        done = []
        for g in groups:
            g.sort(key=lambda o: -len(o.data.polygons))
            if len(g) > 1:
                _select(g, g[0])
                bpy.ops.object.join()
            _select([g[0]])
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            done.append(g[0])
        things[lod] = done
    if len(things) > 1 and len({len(v) for v in things.values()}) != 1:
        raise ValueError('the levels of %s have different numbers of things' % name)
    # ---- names, origins, a compact lay-out
    base = things[0]
    base.sort(key=lambda o: o.name)
    for lod in things:
        if lod:
            things[lod].sort(key=lambda o: o.name)


    spare = {}                                           # name of a thing -> its lighter versions, heaviest first
    if len(things) == 1:
        by_name = {o.name.lower(): o for o in base}
        for o in list(base):
            m = re.match(r'(.+)_lod([1-9])$', o.name.lower())
            first = by_name.get(m.group(1)) or by_name.get(m.group(1) + '_lod0') if m else None
            if first is not None:
                base.remove(o)
                spare.setdefault(first.name, []).append(o)
        for first_name, more in spare.items():
            lo, hi = _world_box([bpy.data.objects[first_name]])
            least, keep = _tris(bpy.data.objects[first_name].data), []
            for n, o in sorted(((_tris(q.data), q) for q in more), key=lambda t: -t[0]):
                if n < least:
                    l2, h2 = _world_box([o])
                    o.location += Vector(((lo.x + hi.x - l2.x - h2.x) / 2, (lo.y + hi.y - l2.y - h2.y) / 2, lo.z - l2.z))
                    least = n
                    keep.append(o)
            spare[first_name] = keep
        bpy.context.view_layer.update()
    used, pieces = set(), []
    mode = rec.get('origin', 'base')
    if mode not in ('base', 'buried', 'keep'):
        raise ValueError('origin=%s: base, buried or keep' % mode)
    for i, o in enumerate(base):
        lo, hi = _world_box([o])
        at = o.matrix_world.translation.copy()
        inside = lo.x - 0.1 * (hi.x - lo.x) <= at.x <= hi.x + 0.1 * (hi.x - lo.x) and lo.y - 0.1 * (hi.y - lo.y) <= at.y <= hi.y + 0.1 * (hi.y - lo.y) \
            and lo.z - 0.02 <= at.z <= hi.z + 0.02
        ext = hi - lo
        rel = (at.z - lo.z) / ext.z if ext.z > 1e-6 else 0.0
        # Where the origin goes. A made thing stands on it: the lowest point, under the maker's origin. A plant, a
        # rock or a tree (origin=buried) keeps a maker's origin low in the thing: it is the ground line, and what
        # is under it is roots and the buried foot. origin=keep leaves the maker's point where it is: a part made
        # to be joined to others, a thing for a wall or a ceiling, a stump scanned with its soil.
        kept = inside and (mode == 'keep' or (mode == 'buried' and rel <= 0.3))
        if not inside:                                   # an origin somewhere else in the source's lay-out
            at = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        elif not kept:
            at = Vector((at.x, at.y, lo.z))
        pn = re.sub(r'[^a-z0-9_]+', '_', o.name.lower()).strip('_') if len(base) > 1 else name
        if not pn.startswith(name):
            pn = name + '_' + pn
        pn = re.sub(r'_(geo|static|lod0)$', '', pn)
        if len(pn) > 48:                                 # Blender cuts names at 63 characters, and '_LOD2' must fit
            pn = '%s_%02d' % (name[:44], i + 1)
        while pn in used:
            pn += 'x'
        used.add(pn)
        pieces.append(dict(name=pn, at=at, lo=lo - at, hi=hi - at, own=kept and mode == 'keep',
                           objs=[things[lod][i] for lod in sorted(things)] + spare.get(o.name, [])))
    area = sum((p['hi'].x - p['lo'].x) * (p['hi'].y - p['lo'].y) for p in pieces)
    gap = 0.12 * math.sqrt(area / len(pieces))
    limit = math.sqrt(area) * 1.25 + gap * len(pieces) ** 0.5
    x = y = row = 0.0
    for p in pieces:                                     # rows of at most `limit` width; every thing at its own place
        w, d = p['hi'].x - p['lo'].x, p['hi'].y - p['lo'].y
        if x > 0 and x + w > limit:
            x, y, row = 0.0, y - row - gap, 0.0
        p['home'] = Vector((x - p['lo'].x, y - d - p['lo'].y, 0.0))
        x, row = x + w + gap, max(row, d)
    los = [p['home'] + p['lo'] for p in pieces]
    his = [p['home'] + p['hi'] for p in pieces]
    mid = Vector(((min(v.x for v in los) + max(v.x for v in his)) / 2, (min(v.y for v in los) + max(v.y for v in his)) / 2, 0.0))
    col = bpy.data.collections.new(name)
    sc.collection.children.link(col)
    want_lods = rec.get('lod', 'yes') != 'no' and len(things) == 1
    meta_pieces, all_objs, show = [], [], []
    for p in pieces:
        home = p['home'] - mid if len(pieces) > 1 else Vector((0.0, 0.0, 0.0))
        meshes = []
        for o in p['objs']:
            delta = p['at'] - o.matrix_world.translation
            o.data.transform(Matrix.Translation(-delta))
            meshes.append(o.data)
            bpy.data.objects.remove(o)
        tri0 = _tris(meshes[0])
        if want_lods and tri0 > 1200 and len(meshes) == 1:
            parts = _parts(meshes[0])
            for ratio in (0.25, 0.06):
                if tri0 * ratio < 150 and ratio < 0.25:
                    break
                try:
                    # The shrub levels were reduced as a single silhouette.
                    if name == "shrub_02":
                        new = _collapse(meshes[0].copy(), ratio, 'tmp')
                    else:
                        new = _lighter(meshes[0], 'tmp', max(ratio, 300.0 / tri0), parts)
                except Exception as e:
                    print('LOD failed', p['name'], repr(e))
                    break
                if _tris(new) > 0.9 * _tris(meshes[-1]):          # nothing is won: this thing does not bear it
                    print('LOD %s: no level %d, it would be no lighter' % (p['name'], len(meshes)))
                    bpy.data.meshes.remove(new)
                    break
                if _outline_differs(meshes[0], new):
                    print('LOD %s: no level %d, its outline is not that of the thing' % (p['name'], len(meshes)))
                    bpy.data.meshes.remove(new)
                    break
                meshes.append(new)
        tris = []
        for lod, me in enumerate(meshes):
            me.name = '%s_LOD%d' % (p['name'], lod)
            me['asset_model'], me['asset_piece'], me['asset_lod'] = name, p['name'], lod
            me['asset_home'] = [round(v, 5) for v in home]
            ob = bpy.data.objects.new(me.name, me)
            ob.location = home
            ob['asset_model'], ob['asset_piece'], ob['asset_lod'] = name, p['name'], lod
            col.objects.link(ob)
            ob.hide_render = ob.hide_viewport = lod > 0
            all_objs.append(ob)
            tris.append(_tris(me))
            if lod == 0:
                show.append(ob)
        ext = p['hi'] - p['lo']
        below = max(0.0, -p['lo'].z)
        meta_pieces.append(dict(name=p['name'], size_m=[round(ext.x, 3), round(ext.y, 3), round(ext.z, 3)], tris=tris, below_m=round(below, 3),
                                origin='ground' if not p['own'] or below <= max(0.005, 0.02 * ext.z) else 'top' if p['hi'].z < 0.1 * ext.z else 'inside'))
    # ---- nothing else stays in the file
    for o in [o for o in bpy.data.objects if o not in all_objs]:
        bpy.data.objects.remove(o)
    for c in [c for c in bpy.data.collections if c != col]:
        bpy.data.collections.remove(c)
    fresh = bpy.data.scenes.new('library')               # the source's own render settings must not colour the picture
    fresh.collection.children.link(col)
    for s in [s for s in bpy.data.scenes if s != fresh]:
        bpy.data.scenes.remove(s)
    sc = bpy.context.scene
    _strip(all_objs)
    for m in bpy.data.materials:
        if m.users:
            m['asset_model'], m['asset_material'] = name, m.name
    bpy.context.view_layer.update()
    for ob in all_objs:
        ob.hide_render = ob.hide_viewport = ob['asset_lod'] > 0
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    missing = []
    for img in bpy.data.images:
        if img.source == 'FILE' and not img.packed_file:
            try:
                img.pack()
            except RuntimeError:
                missing.append(img.name)
    if missing:
        raise RuntimeError(f"Unresolved textures in {name}: {missing}")
    for image in bpy.data.images:
        if image.source == "FILE" and image.packed_file:
            rel = "//textures/" + os.path.basename(image.filepath)
            image.filepath_raw = rel
            for packed in image.packed_files:
                packed.filepath = rel
    d = os.path.join(lib, 'models', name)
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, '.tmp_' + name + '.blend')
    bpy.ops.wm.save_as_mainfile(filepath=tmp, compress=True, copy=True, relative_remap=False)
    os.replace(tmp, os.path.join(d, name + '.blend'))

    return meta_pieces


def main():
    raw, assets, item = sys.argv[sys.argv.index("--") + 1:]
    manifest = json.loads(Path(__file__).with_name("sources.json").read_text())
    record = manifest["models"][item]
    actual = convert_model(record, os.path.join(raw, item), assets)
    if actual != record["pieces"]:
        raise RuntimeError(f"Unexpected mesh topology or dimensions for {item}, got {actual}" )
    print("Prepared", item, len(actual), "pieces", flush=True)


if __name__ == "__main__":
    main()
