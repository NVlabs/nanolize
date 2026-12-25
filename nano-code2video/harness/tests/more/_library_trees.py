# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Blender side of tests/more/library_same.py: what kit/assets.py makes for names the library had before the
models and atlases came (2026-12-19), written down so that two versions of the kit can be compared.

    blender -b --factory-startup -P _library_trees.py -- KIT OUT.json

OUT.json: one entry per call with a SHA-256 over every node, property, value, link and picture of the tree it
made, and the answers of the look-up functions for the old names."""
import hashlib
import json
import os
import sys

import bpy

args = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, args[0])
import assets  # noqa: E402

OLD_PBR = ['red_brick_03', 'dirty_concrete', 'worn_asphalt', 'rusty_metal_02', 'weathered_brown_planks', 'forrest_ground_01', 'pine_bark',
           'mossy_rock', 'denim_fabric', 'acg_metal009', 'acg_fence007a', 'acg_fingerprints009', 'acg_moss002', 'acg_solarpanel003']
OLD_HDRI = ['kloofendal_48d_partly_cloudy_puresky', 'overcast_soil_puresky', 'cobblestone_street_night', 'qwantani_dusk_2_puresky']
PROPS = ('operation', 'blend_type', 'data_type', 'projection', 'projection_blend', 'vector_type', 'convert_from', 'convert_to',
         'interpolation', 'extension', 'noise_dimensions', 'clamp', 'use_clamp', 'clamp_result', 'clamp_factor', 'space', 'uv_map')


def val(v):
    """A value as JSON can hold it: numbers rounded (two builds differ in the last bits), anything else as text."""
    if isinstance(v, (bool, str)) or v is None:
        return v
    if isinstance(v, (int, float)):
        return round(float(v), 6)
    try:
        return [val(x) for x in v]
    except TypeError:
        return str(v)


def tree(nt):
    nodes = []
    for n in sorted(nt.nodes, key=lambda n: n.name):
        d = dict(name=n.name, label=n.label, kind=n.bl_idname, at=[round(n.location.x, 2), round(n.location.y, 2)])
        for p in PROPS:
            if hasattr(n, p):
                d[p] = val(getattr(n, p))
        if getattr(n, 'image', None) is not None:
            d['image'] = [os.path.relpath(bpy.path.abspath(n.image.filepath), assets.ROOT), n.image.colorspace_settings.name]
        d['in'] = [[s.identifier, val(s.default_value)] for s in n.inputs if not s.is_linked and hasattr(s, 'default_value')]
        nodes.append(d)
    links = sorted([l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier] for l in nt.links)
    return dict(nodes=nodes, links=links)


def mark(what, owner):
    extra = {k: val(owner[k]) for k in sorted(owner.keys()) if k.startswith('asset_')}
    for k in ('displacement_method',):
        if hasattr(owner, k):
            extra[k] = str(getattr(owner, k))
    blob = json.dumps(dict(tree=tree(owner.node_tree), extra=extra), sort_keys=True)
    return dict(sha256=hashlib.sha256(blob.encode()).hexdigest(), nodes=len(owner.node_tree.nodes), links=len(owner.node_tree.links))


out = dict(trees={}, lookups={})
for name in OLD_PBR:
    out['trees']['pbr ' + name] = mark(name, assets.pbr('T_' + name, name))
V = [dict(mapping='uv', repeat=3.0, seed=2), dict(mapping='object', axis='y', rotation_deg=90.0, scale_m=1.5), dict(displacement='true', relief_mm=12.0),
     dict(seed=5, tint=(0.9, 0.8, 0.7), value=0.8, saturation=0.7, variation=0.25), dict(metallic=0.5, rough_scale=0.5, rough_add=0.1, break_tiling=0.0, per_object=False),
     dict(displacement='none', ao=0.0, variation=0.0, bump_strength=2.0)]
for i, kw in enumerate(V):
    for name in OLD_PBR[i::3]:
        out['trees']['pbr %s variant %d' % (name, i)] = mark(name, assets.pbr('V%d_%s' % (i, name), name, **kw))
m = assets.pbr('IMP', 'acg_metal009')
out['trees']['imperfect'] = mark('imp', assets.imperfect(m, 'acg_fingerprints009', amount=0.2, darken=0.3, seed=4))
m = bpy.data.materials.new('PLAIN')
m.use_nodes = True
out['trees']['imperfect plain'] = mark('imp2', assets.imperfect(m, 'acg_surfaceimperfections003', amount=0.4))
sc = bpy.context.scene
for i, name in enumerate(OLD_HDRI):
    kw = [dict(), dict(floor=0.3, sun_azimuth_deg=120.0), dict(strength=0.1, backdrop_strength=0.0, saturation=0.5), dict(rotation_deg=40.0, tint=(0.9, 0.95, 1.0))][i]
    out['trees']['hdri ' + name] = mark(name, assets.hdri(sc, name, **kw))
    out['lookups']['light ' + name] = assets.light_of(name)
for name in OLD_PBR + OLD_HDRI + ['earth_day_8k', 'stars_8k']:
    out['lookups']['info ' + name] = assets.info(name)
    out['lookups']['path ' + name] = os.path.relpath(assets.path(name), assets.ROOT)
out['lookups']['names'] = dict(hdri=57, pbr=161, space=9)
out['old'] = dict(hdri=assets.names('hdri'), pbr=assets.names('pbr'), space=assets.names('space'))
out['lookups']['find'] = {' '.join(q): assets.find(*q) for q in (('pbr', 'rust'), ('pbr', 'concrete'), ('hdri', 'overcast'), ('hdri', 'night', 'street'), ('space', 'moon'))}
with open(args[1], 'w') as f:
    json.dump(out, f, indent=1, sort_keys=True)
print('TREES', len(out['trees']), 'written')
