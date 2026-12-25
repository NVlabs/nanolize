# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Scanned models and cut-outs of the library through kit/assets.py (interface 6 of the second wave).

A copy of one model and one atlas of ~/assets is made in a temporary folder and the kit is pointed at it, so that
the library can be taken away afterwards.

1. `assets.model(name)` twice gives new objects that share one mesh per thing, and the second call adds no mesh,
   material or picture; `collection=` puts them where asked, `only=` gives one thing at the origin, a lighter
   level has fewer triangles and the same material and pictures, every thing stands on the ground.
2. `assets.atlas(name)` gives one material however often it is called; `assets.card_mesh` gives a strip of the
   cut-out's real size with the rectangle of the picture as its UVs, lying flat, bent when asked, shared between
   equal calls.
3. The file is saved without packing anything by hand. Then the library is deleted and the file is opened in a
   new Blender with Python scripts off: every picture is inside the file and has pixels, nothing is linked, there
   is no script, driver or text in it, a render of it is the same picture as before, and calling the kit again in
   the opened file takes nothing a second time.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

LIB = Path(os.environ.get('C2V_ASSETS') or Path.home() / 'assets')
idx = json.loads((LIB / 'index.json').read_text())
models = sorted((it for it in idx['items'] if it['kind'] == 'model' and len(it['pieces']) > 1 and it['lods'] > 1), key=lambda it: (it['mb'], it['id']))
atlases = sorted((it for it in idx['items'] if it['kind'] == 'atlas'), key=lambda it: (it['mb'], it['id']))
assert models and atlases, 'the library has no model of several things with levels of detail, or no atlas'
model, atlas = models[0], atlases[0]

# ---- a library of two items that can be deleted
small = root / 'assets'
for it in (model, atlas):
    for rel in it['files'].values():
        (small / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(LIB / rel, small / rel)
(small / 'index.json').write_text(json.dumps(dict(idx, items=[model, atlas])))
os.environ['C2V_ASSETS'] = str(small)
script = str(tree / 'tests' / 'more' / '_library_scene.py')
out = root / 'scene.blend'


def run(*args, src=None):
    cmd = ['blender', '-b', '--disable-autoexec', '-t', '4', '--python-exit-code', '1', src or '--factory-startup', '-P', script, '--', *map(str, args)]
    p = subprocess.run(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    assert p.returncode == 0, p.stdout[-3000:]
    line = [ln for ln in p.stdout.splitlines() if ln.startswith('RESULT ')]
    assert line, p.stdout[-3000:]
    return json.loads(line[-1][7:])


b = run('build', tree / 'kit', out, model['id'], atlas['id'], root / 'a.jpg')
# ---------------------------------------------------------------- 1. models
for k in ('found', 'shared', 'new_objects', 'nothing_new', 'in_scene', 'homes', 'only', 'lod_same_material', 'lod_nothing_new', 'lod_unlinked'):
    assert b[k] is True, (k, b)
assert b['pieces'] == len(model['pieces'])
for (full, light), p, level in zip(b['lod_tris'], model['pieces'], b['lod_levels']):
    assert full == p['tris'][0] and light == p['tris'][-1] and level == len(p['tris']) - 1, (full, light, p)
assert any(light < full for full, light in b['lod_tris']), b['lod_tris']
assert all(-0.35 * p['size_m'][2] - 0.02 <= z <= 0.02 for z, p in zip(b['on_ground'], model['pieces'])), b['on_ground']
print('models: %s, %d things, shared between calls; lightest level %s of %s triangles' % (
    model['id'], b['pieces'], sum(t[1] for t in b['lod_tris']), sum(t[0] for t in b['lod_tris'])))
# ---------------------------------------------------------------- 2. cut-outs
for k in ('atlas_once', 'card_once', 'card_flat', 'card_bent', 'card_up', 'card_uv', 'card_material'):
    assert b[k] is True, (k, b)
w, h, size, side = b['card_size']
want = (size[1], size[0]) if side in ('left', 'right') else (size[0], size[1])
assert abs(w - want[0]) < 1e-3 and abs(h - want[1]) < 1e-3, b['card_size']
print('cut-outs: %s, a card of %.3f x %.3f m' % (atlas['id'], w, h))
# ---------------------------------------------------------------- 3. the saved file without the library
s = b['state']
assert s['unpacked'] == [] and s['libraries'] == 0 and len(s['images']) >= 3, s
assert b['picture']['spread'] > 0.02, b['picture']
shutil.rmtree(small)
os.environ['C2V_ASSETS'] = str(root / 'gone')
c = run('check', tree / 'kit', out, root / 'b.jpg', src=str(out))
t = c['state']
assert t['images'] == s['images'] and t['meshes'] == s['meshes'] and t['materials'] == s['materials'], (s, t)
assert t['unpacked'] == [] and t['no_pixels'] == [] and t['libraries'] == 0 and t['texts'] == 0 and t['drivers'] == 0, t
assert c['autoexec'] is False and c['one_mesh_per_thing'] is True, c
pa, pb = b['picture'], c['picture']
assert abs(pa['mean'] - pb['mean']) < 0.01 and abs(pa['spread'] - pb['spread']) < 0.01, (pa, pb)
print('saved file: %d pictures packed, opened with the library gone and scripts off, picture mean %.4f against %.4f' % (
    len(t['images']), pb['mean'], pa['mean']))
# ---- the kit again in the opened file (the library is back): the meshes that are there are used
for it in (model,):
    for rel in it['files'].values():
        (small / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(LIB / rel, small / rel)
(small / 'index.json').write_text(json.dumps(dict(idx, items=[model, atlas])))
os.environ['C2V_ASSETS'] = str(small)
d = run('check', tree / 'kit', out, root / 'c.jpg', model['id'], src=str(out))
assert d['again_shared'] is True, d
print('opened again: the kit uses the meshes of the file')
print('library_models: ok')
