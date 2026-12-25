# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Library dependencies of a saved shot. Scan the reopened file, including layers and objects off camera."""
import hashlib
import json
import os
from pathlib import Path

import bpy

import assets
import stock


def scan():
    report = dict(sources={}, images=[], meshes=[], unresolved=[])
    try:
        if os.environ.get('C2V_ASSETS_ALLOWED') != '1':
            raise ValueError('no library grant in this task')
        if 'asset_supply' in bpy.context.scene:
            report['requests'] = json.loads(bpy.context.scene['asset_supply'])
        items = stock.unique(assets.index()['items'])
        inventory(report, items, stock.by_file(assets.ROOT, items.values()))
    except Exception as e:
        report['unresolved'].append('incomplete library check: ' + str(e))
    return report


def inventory(report, items, paths):
    issues = report['unresolved']

    def source(name):
        if name not in report['sources']:
            it = items[name]
            report['sources'][name] = stock.describe(it)
            if not stock.allowed(it):
                issues.append('%s: source or licence outside the two CC0 providers' % name)
        return name

    # The kit appends the meshes of a converted model. Its packed pictures need not carry the path
    # of the containing .blend. Preserve that weaker evidence separately from a byte match.
    models = {}
    for mat in bpy.data.materials:
        name = mat.get('asset_model')
        if isinstance(name, str) and mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type == 'TEX_IMAGE' and node.image:
                    models.setdefault(node.image, set()).add(name)
    for mesh in bpy.data.meshes:
        if mesh.users:
            for tag in ('asset_model', 'asset_atlas'):
                name = mesh.get(tag)
                if isinstance(name, str):
                    if name in items and items[name].get('kind') == tag[6:]:
                        report['meshes'].append(dict(mesh=mesh.name, declared=source(name)))
                    else:
                        issues.append('%s: unknown %s %s' % (mesh.name, tag, name))

    for image in bpy.data.images:
        if not image.users or image.source in ('VIEWER', 'GENERATED'):
            continue
        row = dict(image=image.name)
        report['images'].append(row)
        if image.source != 'FILE' or len(image.packed_files) != 1:
            issues.append('%s: not one packed still' % image.name)
            continue
        row['sha256'] = hashlib.sha256(image.packed_file.data).hexdigest()
        p = Path(bpy.path.abspath(image.filepath, library=image.library)).resolve()
        it = paths.get(p)
        if it:
            try:
                with p.open('rb') as f:
                    if hashlib.file_digest(f, 'sha256').hexdigest() != row['sha256']:
                        issues.append('%s: packed bytes differ from %s' % (image.name, it['id']))
                        continue
            except OSError:
                issues.append('%s: missing library file for %s' % (image.name, it['id']))
                continue
            row.update(matched=source(it['id']), file=p.name)
        elif p not in paths and len(models.get(image, ())) == 1:
            name, = models[image]
            if items.get(name, {}).get('kind') == 'model':
                row['model_material'] = source(name)
            else:
                issues.append('%s: unknown model %s' % (image.name, name))
        else:
            issues.append('%s: no unique library path' % image.name)
