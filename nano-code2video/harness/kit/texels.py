# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Texels per pixel in a set view. Call last in the open scene, after idpass.count. Never save it again.

Give each image material an emission of its own texture coordinates and a label. Cycles then sees the actual
mapping, including the UVs of instances, the bends of a procedural mapping, and the camera's projection.
The change of those coordinates across one pixel tells how much of the image that pixel has to describe.
"""
import os
from pathlib import Path

import bpy
import numpy as np

import assets
import idpass
import stock

FACTOR = 2.0                    # one mip level either side of one image texel per frame pixel


def _image(nt, out):
    """One primary picture per material. Only follow links leading to the active surface."""
    if not any(n.type == 'TEX_IMAGE' for n in nt.nodes):
        return None
    # Reading socket.links for every socket is quadratic in the size of the graph.
    parents = {}
    for link in nt.links:
        if not link.is_muted:
            parents.setdefault(link.to_node, []).append(link.from_node)
    todo = [link.from_node for link in out.inputs['Surface'].links if not link.is_muted]
    seen, images = set(), []
    while todo:
        node = todo.pop()
        if node in seen:
            continue
        seen.add(node)
        if node.type == 'TEX_IMAGE' and not node.mute and node.image:
            images.append(node)
        todo.extend(parents.get(node, ()))
    if images:
        return min(images, key=lambda n: (n.name not in ('ASSET_color', 'ASSET_atlas_color'),
                                          n.image.colorspace_settings.is_data, n.name))


def _encode(nt, node, label):
    """Red and green carry unwrapped (u, v). Blue distinguishes materials and box faces."""
    add, link = nt.nodes.new, nt.links.new
    vector = node.inputs['Vector']
    uvw = vector.links[0].from_socket if vector.is_linked else add('ShaderNodeTexCoord').outputs['UV']
    split = add('ShaderNodeSeparateXYZ')
    link(uvw, split.inputs[0])
    x, y, z = split.outputs
    u, v = x, y
    colour = add('ShaderNodeCombineXYZ')
    if node.projection == 'BOX':
        # As in assets.shaped, faces across x, y, z respectively read (y,z), (x,z), (y,x). Sign flips do
        # not affect density. Estimate just the dominant projection in the blended strip between faces.
        def op(*args):
            return assets._math(nt, *args)
        normal = add('ShaderNodeSeparateXYZ')
        link(add('ShaderNodeTexCoord').outputs['Normal'], normal.inputs[0])
        a, b, c = [op('ABSOLUTE', s) for s in normal.outputs]
        side = op('GREATER_THAN', b, op('MAXIMUM', a, c))
        top = op('MULTIPLY', op('GREATER_THAN', c, a), op('SUBTRACT', 1, side))
        u = op('ADD', y, op('MULTIPLY', side, op('SUBTRACT', x, y)))
        v = op('ADD', z, op('MULTIPLY', top, op('SUBTRACT', x, z)))
        link(op('ADD', label, op('ADD', side, op('MULTIPLY', top, 2))), colour.inputs[2])
    else:
        colour.inputs[2].default_value = label
    link(u, colour.inputs[0])
    link(v, colour.inputs[1])
    return colour.outputs[0]


def _metadata(mat, node, items, paths):
    img = node.image
    name = mat.get('asset_set') or mat.get('asset_atlas') or mat.get('asset_model')
    if not isinstance(name, str):
        name = None
    # The author may have replaced the colour map since pbr() set the material's properties.
    path = Path(bpy.path.abspath(img.filepath, library=img.library)).resolve() if img.filepath and paths else None
    item = paths.get(path)
    if path not in paths and (items.get(name) or {}).get('kind') == 'model':
        item = items[name]                       # these pictures are packed inside the source model
    scale = stock.scale(item or {})
    row = dict(material=mat.name, image=img.name, resolution=list(img.size), projection=node.projection,
               asset=(item or {}).get('id'), scale=scale, findings=[])
    if not scale['measured'] and scale['size_from'] != 'not applicable':
        row['findings'].append('no measured size')
    # pbr's scale does not set the UV repeat. With a metric projection, report its declared size separately
    # from the density measured below, which also sees later edits of the node tree.
    if mat.get('asset_scale_m') and (node.projection == 'BOX' or 'ASSET_flat' in mat.node_tree.nodes):
        width = float(mat['asset_scale_m'])
        row['declared_patch_m'] = [width, width * mat.get('asset_aspect', 1.0)]
        if scale['size_from'] == 'source':
            actual = scale['extent_m'] or [scale['size_m']]
            if any(a >= b * FACTOR or a * FACTOR <= b for a, b in zip(row['declared_patch_m'], actual)):
                row['findings'].append('declared tile size differs from source')
    return row


def _prepare(sc, report):
    """Replace the surface links of the disposable set view. Unmeasured objects still block the camera."""
    items, paths = {}, {}
    if os.environ.get('C2V_ASSETS_ALLOWED') == '1':
        try:
            items = stock.unique(assets.index()['items'])
            paths = stock.by_file(assets.ROOT, items.values())
            report['catalogue'] = 'available'
        except (KeyError, ValueError, OSError) as exc:
            report['catalogue'] = 'unavailable: ' + str(exc)
    else:
        report['catalogue'] = 'off'
    surfaces = [None]                   # zero for everything that carries no label
    sc.world = None
    sc.view_layers[0].material_override = None
    for obj in sc.objects:
        if obj.type == 'LIGHT':
            obj.hide_render = True
    for mat in bpy.data.materials:
        if not (mat.users and mat.use_nodes):
            continue
        nt = mat.node_tree
        out = nt.get_output_node('CYCLES')
        if out is None:
            continue
        node = _image(nt, out)
        em = nt.nodes.new('ShaderNodeEmission')
        em.inputs[0].default_value = (0, 0, 0, 1)
        if node:
            if node.projection not in ('BOX', 'FLAT') or node.image.source not in ('FILE', 'GENERATED') or min(node.image.size) < 1:
                report['unsupported'].append(dict(material=mat.name, image=node.image.name, projection=node.projection,
                                                  source=node.image.source, resolution=list(node.image.size)))
            else:
                nt.links.new(_encode(nt, node, 3 * len(surfaces)), em.inputs[0])
                surfaces.append(_metadata(mat, node, items, paths))
        nt.links.new(em.outputs[0], out.inputs['Surface'])
        for key in ('Volume', 'Displacement'):
            for link in list(out.inputs[key].links):
                nt.links.remove(link)
    return surfaces


def _measure(a, pmap, names, surfaces, rows):
    """Measure non-overlapping 2 x 2 cells whose four corners agree on package, material and projection."""
    tag = a[:, :, 2]
    if a.shape[:2] != pmap.shape or not np.isfinite(a).all() or tag.min() < 0 or tag.max() >= len(surfaces) * 3:
        raise ValueError('invalid coordinate pass')
    which = tag.astype(np.int32) // 3 * len(names) + pmap
    counts = np.bincount(which[(tag >= 3) & (pmap >= 0)])
    h, w = tag.shape
    cells = (slice(0, h - 1, 2), slice(0, w - 1, 2))
    anchor = tag[cells]
    ok = (anchor >= 3) & (pmap[cells] >= 0)
    for dy, dx in ((0, 1), (1, 0), (1, 1)):
        corner = (slice(dy, h - 1 + dy, 2), slice(dx, w - 1 + dx, 2))
        ok &= (anchor == tag[corner]) & (pmap[cells] == pmap[corner])
    y, x = np.nonzero(ok)
    y *= 2
    x *= 2
    labels = which[y, x]
    order = np.argsort(labels, kind='stable')
    labels = labels[order]
    for key in np.flatnonzero(counts):
        index, owner = divmod(int(key), len(names))
        meta = surfaces[index]
        row = dict(meta, findings=list(meta['findings']), pixels=int(counts[key]))
        rows[names[owner]].append(row)
        start, end = np.searchsorted(labels, [key, key + 1])
        row['cells'] = int(end - start)
        if start == end:
            row['status'] = 'not observed'
            continue
        idx = order[start:end]
        i, j = y[idx], x[idx]
        uv = a[i, j, :2]
        du = (a[i, j + 1, :2] - uv) * row['resolution']
        dv = (a[i + 1, j, :2] - uv) * row['resolution']
        # Singular values of a 2 x 2 matrix, the least and greatest density over all screen directions.
        p = np.hypot(du[:, 0] + dv[:, 1], du[:, 1] - dv[:, 0])
        q = np.hypot(du[:, 0] - dv[:, 1], du[:, 1] + dv[:, 0])
        low, high = float(np.median(abs(p - q))) / 2, float(np.median(p + q)) / 2
        row.update(status='observed', texels_per_pixel=[round(low, 4), round(high, 4)])
        if low <= 1 / FACTOR:
            row['findings'].append('magnified')
        if high >= FACTOR:
            row['findings'].append('minified')
    for entries in rows.values():
        entries.sort(key=lambda entry: -entry['pixels'])
    return bool(len(labels))


def report(sc, path, names, pmap):
    """Advisory only. The scene still has idpass's one-sample settings, hidden panes and full resolution."""
    rows = {k: [] for k in names}
    result = dict(frame=sc.frame_current, factor=FACTOR, status='not observed', by_package=rows, unsupported=[])
    try:
        if sc.cycles.samples != 1 or not sc.view_layers[0].material_override:
            raise ValueError('texels needs the one-sample ID pass')
        surfaces = _prepare(sc, result)
        if len(surfaces) == 1:
            result['reason'] = 'no supported image material'
        elif _measure(idpass.render(sc, path), pmap, names, surfaces, rows):
            result['status'] = 'observed'
        else:
            result['reason'] = 'no visible interior cell'
    except Exception as exc:
        result.update(reason=str(exc), by_package={})
        try:
            Path(path).unlink(missing_ok=True)
        except OSError as error:
            result['reason'] += ', ' + str(error)
    return result
