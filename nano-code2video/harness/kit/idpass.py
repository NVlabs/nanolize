# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a camera sees, counted from a one-sample ID render. Used by shotcheck.py (one shot version) and setview.py
(the set as each shot's camera sees it). Changes render settings of the open file: call it last, never save after."""
import os
import subprocess

import bpy
import numpy as np

FFMPEG = '/home/c2v/bin/ffmpeg'
CLEAR = 'c2v_clear'                     # an object property: the count looks through this object (a pane, a visor, a tank's wall)
WET = ('drops', 'skin', 'runs', 'rain', 'far')      # `wet_layer` of kit/wet.py: water on or before a pane is looked through too
MOST = 30                               # clear things reported by name; more are counted together
LABEL = 'c2v_id'                        # an object property, written here: the label of the object in the ID render


def load(path):
    im = bpy.data.images.load(str(path), check_existing=False)
    w, h = im.size
    buf = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(buf)
    bpy.data.images.remove(im)
    return buf.reshape(h, w, 4)[::-1]


def luma(a):
    return a[:, :, :3] @ np.array([.2126, .7152, .0722], np.float32)


def crop_file(src, dst, box):
    """Cut box = [x0, y0, x1, y1] (pixels, origin top left) out of a picture file without touching its colours."""
    x0, y0, x1, y1 = [int(v) for v in box]
    p = subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-i', str(src), '-vf', 'crop=%d:%d:%d:%d' % (x1 - x0, y1 - y0, x0, y0),
                        '-frames:v', '1', str(dst)], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError('ffmpeg crop: ' + p.stderr[-300:])


def scale_file(src, dst, width, quality=3):
    p = subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-i', str(src), '-vf', 'scale=%d:-2:flags=lanczos' % width,
                        '-frames:v', '1', '-q:v', str(quality), str(dst)], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError('ffmpeg scale: ' + p.stderr[-300:])


def volume_only(ob):
    ms = [s.material for s in ob.material_slots if s.material]
    if not ms:
        return False
    for m in ms:
        if not (m.use_nodes and m.node_tree):
            return False
        outs = [n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output]
        if not outs or outs[0].inputs['Surface'].is_linked or not outs[0].inputs['Volume'].is_linked:
            return False
    return True


def clear(ob):
    """Did its maker mark this object as clear? A mark, never a name or a shader: a thing of glass can be the
    subject of a shot, and then it is counted like any other. The object's own mark decides, 1 or 0; where it has
    none, the mark on every material it is made of does (kit/wet.py glass marks the material it makes)."""
    if ob.get('wet_layer') in WET:
        return True
    if ob.get(CLEAR) is not None:
        return bool(ob.get(CLEAR))
    mats = [s.material for s in getattr(ob, 'material_slots', None) or ()]
    return bool(mats) and all(m is not None and bool(m.get(CLEAR)) for m in mats)


def id_material():
    """Emission that encodes what a pixel shows: red = the object's random number, green = a random number per
    connected piece of the mesh, blue = the object's label + depth / 1000. The label is the property LABEL, read the
    way Cycles reads a property for an instance: from the object of the scene that places the instance (a
    collection instance, Geometry Nodes instances, particles; through nested instances the outermost one), and
    where that has none, from the instanced object itself. The pass index cannot say this: an instance carries the
    pass index of its source, which is often not in the scene, and one source may be placed by several owners."""
    m = bpy.data.materials.new('__check_id')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    oi = nt.nodes.new('ShaderNodeObjectInfo')
    lab = nt.nodes.new('ShaderNodeAttribute')
    lab.attribute_type, lab.attribute_name = 'INSTANCER', LABEL
    ge = nt.nodes.new('ShaderNodeNewGeometry')
    cd = nt.nodes.new('ShaderNodeCameraData')
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = .001
    mn = nt.nodes.new('ShaderNodeMath'); mn.operation = 'MINIMUM'; mn.inputs[1].default_value = .999
    add = nt.nodes.new('ShaderNodeMath'); add.operation = 'ADD'
    nt.links.new(cd.outputs['View Z Depth'], mul.inputs[0])
    # A negative camera-space Z (for example, a ray reflected behind the eye)
    # must not borrow one from the integer package label.
    floor = nt.nodes.new('ShaderNodeMath')
    floor.operation = 'MAXIMUM'
    floor.inputs[1].default_value = 0.0
    nt.links.new(mul.outputs[0], floor.inputs[0])
    nt.links.new(floor.outputs[0], mn.inputs[0])
    nt.links.new(mn.outputs[0], add.inputs[0])
    nt.links.new(lab.outputs['Fac'], add.inputs[1])
    cc = nt.nodes.new('ShaderNodeCombineColor')
    nt.links.new(oi.outputs['Random'], cc.inputs[0])
    nt.links.new(ge.outputs['Random Per Island'], cc.inputs[1])
    nt.links.new(add.outputs[0], cc.inputs[2])
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(cc.outputs[0], em.inputs['Color'])
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    return m


def prepare(sc, medium=False):
    """Settings of the ID render. Volumes are hidden: they have no surface to count. So is what its maker marked as
    a part of the camera (`c2v_before_lens`: a pane in front of the lens): it would cover the whole picture."""
    r, c = sc.render, sc.cycles
    for o in sc.objects:
        if (medium or not o.hide_render) and (volume_only(o) or o.type == 'VOLUME' or o.get('c2v_before_lens')):
            o.hide_render = True
            if medium:
                # A key on hide_render can turn a volume's container back into a solid at render time.
                _static_control(o, 'visible_camera')
                o.visible_camera = False
    r.resolution_percentage = 100
    r.use_border = False
    r.use_crop_to_border = False
    r.use_motion_blur = False
    r.use_compositing = False
    r.use_sequencer = False
    r.film_transparent = True
    c.film_exposure = 1.0
    c.sample_clamp_direct = 0
    c.samples = 1
    c.time_limit = 0
    c.use_adaptive_sampling = False
    c.use_denoising = False
    c.pixel_filter_type = 'BOX'
    c.filter_width = .01
    c.max_bounces = 0
    for vl in sc.view_layers:
        vl.cycles.use_denoising = False
    if sc.camera and sc.camera.data.dof:
        sc.camera.data.dof.use_dof = False
    r.image_settings.file_format = 'OPEN_EXR'
    r.image_settings.color_mode = 'RGBA'
    r.image_settings.color_depth = '32'
    sc.view_layers[0].material_override = id_material()
    sc.update_tag()


def render(sc, path):
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    a = load(path)
    try:
        os.unlink(path)
    except OSError:
        pass
    return a


def control_curves(block, name):
    """Curves that can replace the checker's values during a render."""
    ad = block.animation_data
    if not ad:
        return

    def actions(strips):
        for strip in strips:
            if strip.action:
                yield strip.action
            yield from actions(strip.strips)

    candidates = [ad.action] if ad.action else []
    for track in ad.nla_tracks:
        candidates.extend(actions(track.strips))
    curves = [ad.drivers]
    for action in candidates:
        for layer in action.layers:
            for strip in layer.strips:
                curves.extend(bag.fcurves for bag in strip.channelbags)
    yield from (fc for group in curves for fc in group if fc.data_path == name)


def _static_control(block, name):
    if next(control_curves(block, name), None) is not None:
        raise ValueError('animated ID control ' + block.name + '.' + name)


def _id_pixels(sc, path, index_of, classes):
    _static_control(sc, 'cycles.film_exposure')
    _static_control(sc, 'cycles.sample_clamp_direct')
    # Every object of the file gets its label, not only those of the scene: the source of an instance is often
    # outside it. An object whose label is 0 carries no property, so that an instance placed by such an object
    # falls back to the label of its source (id_material).
    labels = [(o, int(index_of(o))) for o in bpy.data.objects if o.type != 'CAMERA']
    for o, label in labels:
        _static_control(o, '["%s"]' % LABEL)
        if int(o.get(LABEL, 0)) != label:
            if label:
                o[LABEL] = label
            else:
                del o[LABEL]
            o.update_tag(refresh={'OBJECT'})        # the evaluated copy takes the property; the geometry is not made again
    dg = bpy.context.evaluated_depsgraph_get()
    if sc.evaluated_get(dg).cycles.film_exposure != 1.0 or any(
            int(o.evaluated_get(dg).get(LABEL, 0)) != label for o, label in labels):
        raise ValueError('ID settings changed on evaluation')
    if sc.evaluated_get(dg).cycles.sample_clamp_direct != 0:
        raise ValueError('ID emission clipped')
    a = render(sc, path)
    if not np.isfinite(a).all():
        raise ValueError('non-finite ID pass')
    hit = a[:, :, 3] > .5
    blue = a[:, :, 2].astype(np.float64)
    if (blue[hit] < 0).any() or (blue[hit] >= classes).any():
        raise ValueError('invalid package label in ID pass')
    return a, np.where(hit, np.floor(blue), -1).astype(np.int64)


def _through(sc, path, panes, index_of, names):
    """The clear things as the camera meets them, before they are taken out of the count: dict(pixel_share: the
    share of the picture whose first surface is a clear thing; things: {object name: its share of first surfaces};
    by_package: {label: the share of the picture in which the view meets a clear thing of that label, through the
    clear things of the other labels})."""
    order = {o.name: i + 1 for i, o in enumerate(panes[:MOST])}
    more = len(order) + 1
    scene = set(sc.objects)              # the labels go to every object of the file: only the scene's are panes here
    _, first = _id_pixels(sc, path, lambda o: order.get(o.name, more if o in scene and clear(o) else 0), more + 1)
    share = lambda i: float((first == i).sum() / first.size)     # noqa: E731
    things = {name: share(i) for name, i in order.items()}
    if len(panes) > MOST:
        things['(%d more)' % (len(panes) - MOST)] = share(more)
    packs = {}
    for o in panes[:MOST]:
        k = names[index_of(o)]
        packs[k] = packs.get(k, 0.0) + things[o.name]
    owner = {o.name: names[index_of(o)] for o in panes}
    if len(set(owner.values())) > 1:
        # The first surface alone gives a clear thing behind another package's clear thing (bottles behind a glass
        # door) no share at all. Each owner's clear things are counted on their own, everybody else's looked through.
        for k in sorted(set(owner.values())):
            rest = [o for o in panes if owner[o.name] != k]
            for o in rest:
                o.hide_render = True
            _, mine = _id_pixels(sc, path, lambda o: 1 if owner.get(o.name) == k and o in scene else 0, 2)
            for o in rest:
                o.hide_render = False
            packs[k] = float((mine == 1).mean())
    elif len(panes) > MOST:                 # one owner: every clear first surface is its own, also those not named
        packs = {owner[panes[0].name]: float((first > 0).mean())}
    return dict(pixel_share=float((first > 0).mean()), things=things, by_package=packs)


def count(sc, path, names, index_of, rx, ry, solid=()):
    """names: labels of the indices (0 = other); index_of(object) -> index. Returns the statistics and the
    per-pixel label map (-1 where nothing is hit). An instance is counted for the object of the scene that places
    it, and where index_of gives that object 0, for its source (id_material). What is marked as clear (clear()) is
    looked through: the things behind it get the pixels, and the result says in `clear` which clear things the
    view passes through and over what share of the picture (`clear_share` of their label in `by_package`). A file
    without such a mark is counted as it always was, and its result has neither field. `solid`: names of clear
    things that this count is asked about themselves; they stay the surfaces they are, behind whatever other clear
    thing lies before them."""
    panes = sorted((o for o in sc.objects if o.type != 'CAMERA' and not o.hide_render and clear(o) and o.name not in solid),
                   key=lambda o: o.name)
    through = _through(sc, path, panes, index_of, names) if panes else None
    for o in panes:
        o.hide_render = True
    a, pk_map = _id_pixels(sc, path, index_of, len(names))
    if pk_map.shape != (ry,rx):
        raise ValueError('wrong ID pass size')
    hit = pk_map >= 0
    blue = a[:, :, 2].astype(np.float64)
    pk = pk_map[hit]
    depth = (blue[hit] - pk) * 1000
    # Copies of a mesh share its island number and can collide on Object Random. Keep the owner in
    # the key. A Blender pass index and two random numbers to six decimal places fit in an int64.
    scale = 10 ** 6
    ids = pk.copy()
    for channel in (0, 1):
        part = (a[:, :, channel][hit].astype(np.float64) * scale).round()
        if (part < 0).any() or (part > scale).any():
            raise ValueError('invalid piece label in ID pass')
        ids *= scale + 1
        ids += part.astype(np.int64)
    u, inv, cnt = np.unique(ids, return_inverse=True, return_counts=True)
    order = np.argsort(inv, kind='stable')
    cuts = np.cumsum(cnt)[:-1]
    med = np.array([np.median(x) for x in np.split(depth[order], cuts)]) if len(u) else np.array([])
    pkg_of = u // (scale + 1) ** 2
    px = 64 * (rx * ry) / (3840 * 2160)          # "64 pixels at 4K", scaled for test sizes
    keep = cnt >= px
    res = dict(empty_share=float(1 - hit.mean()), pieces_any=int(len(u)), pieces_ge_64px=int(keep.sum()),
               pieces_ge_16px=int((cnt >= px / 4).sum()), pieces_ge_256px=int((cnt >= px * 4).sum()),
               near_lt_3m=int((keep & (med < 3)).sum()), mid_3_10m=int((keep & (med >= 3) & (med < 10)).sum()),
               far_ge_10m=int((keep & (med >= 10)).sum()), by_package={})
    total = hit.size
    for i, k in enumerate(names):
        sel = pkg_of == i
        res['by_package'][k] = dict(pixel_share=float((pk == i).sum() / total), pieces_ge_64px=int((keep & sel).sum()))
    if through:
        res['clear'] = dict(pixel_share=through['pixel_share'], things=through['things'])
        for k, v in through['by_package'].items():
            res['by_package'][k]['clear_share'] = v
    return res, pk_map


def moving(sc, cam, frames, medium=False):
    """Which objects change over the shot without Python: a different place or angle at another frame, a shape that
    depends on time (Geometry Nodes with Scene Time, shape keys, armatures), a material or lamp with animated
    values. The camera does not count. Returns (set of object names, counts by kind)."""
    def animated(block):
        ad = getattr(block, 'animation_data', None)
        return bool(ad and ((ad.action and len(ad.action.fcurves)) or len(ad.drivers) or len(ad.nla_tracks)))

    def has_time(ng, seen):
        if ng is None or ng.name in seen:
            return False
        seen.add(ng.name)
        for n in ng.nodes:
            if n.bl_idname == 'GeometryNodeInputSceneTime':
                return True
            if getattr(n, 'node_tree', None) is not None and has_time(n.node_tree, seen):
                return True
        return False

    def mat_animated(m, cache={}):
        if m is None:
            return False
        if m.name not in cache:
            cache[m.name] = animated(m) or (m.node_tree is not None and animated(m.node_tree))
        return cache[m.name]

    kinds = dict(transform=set(), shape=set(), material=set(), lamp=set())
    keep = sc.frame_current
    mats = []
    for f in frames:
        sc.frame_set(f)
        if sc.camera != cam:
            raise RuntimeError('camera changed in motion sample')
        dg = bpy.context.evaluated_depsgraph_get()
        mats.append({o.name: o.evaluated_get(dg).matrix_world.copy() for o in sc.objects if o is not cam})
    sc.frame_set(keep)
    if sc.camera != cam:
        raise RuntimeError('camera changed restoring frame')
    for o in sc.objects:
        if o is cam or o.hide_render:
            continue
        m0 = mats[0].get(o.name)
        for m in mats[1:]:
            mm = m.get(o.name)
            if m0 is None or mm is None:
                continue
            if (m0.translation - mm.translation).length > 1e-3 or any(abs(m0[i][j] - mm[i][j]) > 2e-3 for i in range(3) for j in range(3)):
                kinds['transform'].add(o.name)
                break
        if o.type == 'LIGHT' and (animated(o.data) or (o.data.node_tree is not None and animated(o.data.node_tree))):
            kinds['lamp'].add(o.name)
        # A sequence plays even without curves. A bake with one mesh per frame has one live shape at a time.
        shape = medium and ((o.type == 'VOLUME' and o.data.is_sequence and o.data.frame_duration > 1)
                            or (o.get('c2v_medium') and next(control_curves(o, 'hide_render'), None) is not None))
        for md in getattr(o, 'modifiers', []):
            if md.type == 'NODES' and has_time(md.node_group, set()):
                shape = True
            elif md.type in ('ARMATURE', 'CLOTH', 'SOFT_BODY', 'WAVE', 'OCEAN', 'MESH_SEQUENCE_CACHE') and md.show_render:
                shape = shape or md.type != 'ARMATURE' or (md.object is not None and animated(md.object))
            elif animated(o) and any(fc.data_path.startswith('modifiers[') for fc in (o.animation_data.action.fcurves if o.animation_data and o.animation_data.action else [])):
                shape = True
        data = getattr(o, 'data', None)
        if data is not None and getattr(data, 'shape_keys', None) is not None and animated(data.shape_keys):
            shape = True
        if shape:
            kinds['shape'].add(o.name)
        if any(mat_animated(s.material) for s in o.material_slots):
            kinds['material'].add(o.name)
    names = set().union(*kinds.values())
    return names, {k: len(v) for k, v in kinds.items()}
