# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Change the look of a locked shot file without touching what is in it, and save a copy.

    blender -b --disable-autoexec SHOT.blend -P relook_job.py -- '{"ambient": 0.35, "exposure": 0.4, "lens": true}' OUT.blend

ambient   factor on the light that comes from the sky: the world's background strength, sun lamps, and area lamps
          three metres or wider (in the sets made so far those are sky fills). Lamps that belong to the place
          (bulbs, lanterns, windows) keep their strength, so the ratio between them and the dusk changes.
exposure  stops added to the view exposure, to bring the lit parts back after the ambient light went down
lens      the lens and film layer of filmlook.py (grain, halation, slight distortion, vignette) and motion blur
Whatever is animated (a lamp that flickers) keeps its animation: its key frames are scaled."""
import json
import sys

import bpy

sys.path.insert(0, '/home/c2v/kit')
import filmlook  # noqa: E402

a = sys.argv[sys.argv.index('--') + 1:]
SPEC, OUT = json.loads(a[0]), a[1]
sc = bpy.context.scene
rep = dict(spec=SPEC, world=[], lights=[], look={})


def scale_curves(idblock, path, k):
    """Scale the key frames of an animated value; True when there were any."""
    ad = getattr(idblock, 'animation_data', None)
    act = ad.action if ad else None
    n = 0
    try:
        for fc in (act.fcurves if act else []):
            if fc.data_path == path:
                for kp in fc.keyframe_points:
                    kp.co[1] *= k
                    kp.handle_left[1] *= k
                    kp.handle_right[1] *= k
                fc.update()
                n += 1
    except Exception as e:                                # a layered action without the old list of curves
        rep.setdefault('errors', []).append(repr(e))
    return n > 0


k = SPEC.get('ambient')
if k is not None:
    w = sc.world
    if w and w.use_nodes:
        nt = w.node_tree
        for n in list(nt.nodes):
            if n.type != 'BACKGROUND':
                continue
            s = n.inputs['Strength']
            if s.is_linked:                               # driven by other nodes: multiply what arrives
                src = s.links[0].from_socket
                m = nt.nodes.new('ShaderNodeMath')
                m.operation = 'MULTIPLY'
                m.inputs[1].default_value = k
                nt.links.new(src, m.inputs[0])
                nt.links.new(m.outputs[0], s)
                rep['world'].append([n.name, 'linked'])
            else:
                rep['world'].append([n.name, round(s.default_value, 4)])
                if not scale_curves(nt, 'nodes["%s"].inputs[1].default_value' % n.name, k):
                    s.default_value *= k
    for o in bpy.data.objects:
        if o.type != 'LIGHT':
            continue
        L = o.data
        wide = max(getattr(L, 'size', 0.0), getattr(L, 'size_y', 0.0)) * max(abs(x) for x in o.scale) if L.type == 'AREA' else 0.0
        sky = L.type == 'SUN' or wide >= 3.0
        rep['lights'].append([o.name, L.type, round(L.energy, 2), round(wide, 2), sky])
        if sky and not scale_curves(L, 'energy', k):
            L.energy *= k
if SPEC.get('exposure'):
    sc.view_settings.exposure += float(SPEC['exposure'])
    rep['look']['exposure'] = sc.view_settings.exposure
if SPEC.get('lens'):
    rep['look']['motion_blur'] = str(filmlook.motion_blur(sc, 0.5))[:200]
    rep['look']['lens'] = str(filmlook.lens(sc, vignette=float(SPEC.get('vignette', 0.22))))[:200]
    sc.render.compositor_device = 'CPU'
if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True, copy=True):
    raise RuntimeError('variant not saved')
import hashlib
with open(OUT, 'rb') as fp:
    rep['blend_sha256'] = hashlib.file_digest(fp, 'sha256').hexdigest()
bpy.ops.wm.open_mainfile(filepath=OUT, use_scripts=False)
with open(OUT + '.json', 'w') as f:
    json.dump(rep, f, indent=1)
print('RELOOK DONE', OUT, 'sky lights', sum(1 for x in rep['lights'] if x[4]), 'of', len(rep['lights']), 'world nodes', len(rep['world']), flush=True)
