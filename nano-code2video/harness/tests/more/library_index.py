# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The library on disk (~/assets) agrees with its index, and stays inside what a session can see.

1. index.json: every id once, every kind known, the counts true, every sheet it names is there, every file of
   every item is there. A model's record agrees with itself (levels, things, triangles that fall with the
   level), an atlas's with its cards.json.
2. Nothing lies in models/, atlas/, pbr/ or hdri/ without an item (an item on its way in, whose record in
   _meta/ is newer than the index, is let through: the fetch tool writes the files before the index).
3. No link in the library leaves it: the sandbox shows the library alone, so such a link would be dead there.
4. The rectangles of every cards.json enclose the cut-outs of the opacity map: each lies in the picture, holds
   opaque pixels that reach all four of its sides, has its pivot on it, and together they hold all but a trace
   of what is opaque. Sizes are positive and names are not used twice.
5. Every model, atlas and newly fetched item says where it comes from: source, page, author, licence (CC0 or
   public domain), the day it was fetched; LICENCES.md names the folders.
6. The library stays under 60,000 files and 40 GB.
"""
import json
import os
import sys
from pathlib import Path

LIB = Path(os.environ.get('C2V_ASSETS') or Path.home() / 'assets')
tree = Path(sys.argv[1]).resolve()
idx = json.loads((LIB / 'index.json').read_text())
items = idx['items']
KINDS = ('hdri', 'pbr', 'space', 'model', 'atlas')

# ---------------------------------------------------------------- 1. the index
ids = [it['id'] for it in items]
assert len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1][:5]
assert all(it['kind'] in KINDS for it in items)
assert idx['counts'] == {k: sum(1 for it in items if it['kind'] == k) for k in KINDS if any(it['kind'] == k for it in items)}, idx['counts']
for kind, names in idx['sheets'].items():
    assert names and all((LIB / n).is_file() for n in names), (kind, names)
    per = dict(model=16, atlas=20).get(kind, 48)
    assert len(names) == (idx['counts'][kind] + per - 1) // per, (kind, len(names), idx['counts'][kind])
owned = set()
for it in items:
    assert it.get('desc') and it.get('tags') is not None and it.get('group') is not None, it['id']
    for key, rel in it['files'].items():
        p = LIB / rel
        assert p.is_file() and p.stat().st_size > 0, (it['id'], rel)
        assert not os.path.isabs(rel) and '..' not in rel, rel
        owned.add(rel)
    if it['kind'] in ('model', 'atlas', 'pbr', 'hdri'):
        assert (LIB / 'thumbs' / it['kind'] / (it['id'] + '.jpg')).is_file(), it['id']
    if it['kind'] == 'model':
        assert it['files'] == dict(blend='models/%s/%s.blend' % (it['id'], it['id'])), it['files']
        names = [p['name'] for p in it['pieces']]
        assert names and len(names) == len(set(names)) and all(len(n) <= 48 for n in names), names
        assert it['lods'] == max(len(p['tris']) for p in it['pieces']) >= 1 and it['tris'] == sum(p['tris'][0] for p in it['pieces'])
        for p in it['pieces']:
            assert all(a > b > 0 for a, b in zip(p['tris'], p['tris'][1:])) and p['tris'][0] > 0, (it['id'], p)
            assert p['origin'] == 'ground' or p['below_m'] > 0, (it['id'], p)
            assert len(p['size_m']) == 3 and min(p['size_m']) >= 0 and max(p['size_m']) > 0 and p['origin'] in ('ground', 'top', 'inside') and p['below_m'] >= 0, p
        assert it['size_m'] in [p['size_m'] for p in it['pieces']] and min(it['size_m']) > 0 and not it.get('missing'), it['id']
    if it['kind'] == 'pbr' and it['group'].startswith('decal'):      # a decal is see-through round its motif
        assert {'color', 'opacity'} <= set(it['files']), (it['id'], sorted(it['files']))
    if it['kind'] == 'atlas':
        assert {'color', 'opacity', 'cards'} <= set(it['files']), it['files']
        cards = json.loads((LIB / it['files']['cards']).read_text())
        assert it['cards'] == len(cards) > 0 and it['size_m'] > 0 and it['size_from'] in ('source', 'estimate', 'unknown'), it['id']
n = idx['counts']
print('index: %d items (%s), every file there' % (len(items), ', '.join('%d %s' % (n[k], k) for k in n)))

# ---------------------------------------------------------------- 2. no file without an item, 3. no link leaves
stamp = (LIB / 'index.json').stat().st_mtime
known = {it['id'] for it in items}
real = os.path.realpath(LIB)
files = size = 0
stray, links = [], []
for base, dirs, names in os.walk(LIB):
    rel_base = os.path.relpath(base, LIB)
    top = rel_base.split(os.sep)[0]
    for n in names + dirs:
        p = os.path.join(base, n)
        if os.path.islink(p):
            target = os.path.realpath(p)
            if not (target == real or target.startswith(real + os.sep)) or os.path.isabs(os.readlink(p)):
                links.append(os.path.relpath(p, LIB))
    for n in names:
        p = os.path.join(base, n)
        files += 1
        size += os.lstat(p).st_size
        if top not in ('models', 'atlas', 'pbr', 'hdri') or n.startswith('.tmp_') or n.endswith(('.tmp', '.part')):
            continue
        rel = os.path.join(rel_base, n)
        if rel in owned:
            continue
        iid = n[:-4] if top == 'hdri' else rel_base.split(os.sep)[1] if os.sep in rel_base else ''
        kind = dict(models='model', atlas='atlas', pbr='pbr', hdri='hdri')[top]
        meta = LIB / '_meta' / kind / (iid + '.json')
        if iid in known and top == 'atlas' and n == 'cards.jpg':
            continue
        if meta.is_file() and meta.stat().st_mtime > stamp:
            continue                                     # on its way in
        stray.append(rel)
assert not stray, stray[:10]
assert not links, links[:10]
print('folders: %d files, %.2f GB, none without an item, no link that leaves the library' % (files, size / 1e9))

# ---------------------------------------------------------------- 4. the cut-outs
import numpy as np  # noqa: E402
import OpenImageIO as oiio  # noqa: E402

worst, bad = 1.0, []                                     # everything that is wrong is named, not the first only
for it in items:
    if it['kind'] != 'atlas':
        continue
    buf = oiio.ImageBuf(str(LIB / it['files']['opacity']))
    a = np.asarray(buf.get_pixels(oiio.FLOAT))
    a = (a[..., 0] if a.ndim == 3 else a) > 0.5
    H, W = a.shape
    assert [W, H] == it['resolution'], (it['id'], W, H)
    cards = json.loads((LIB / it['files']['cards']).read_text())
    assert len({c['name'] for c in cards}) == len(cards)
    k = -(-max(H, W) // 1024)                            # the tool looks for cut-outs on a picture k times smaller
    inside = np.zeros_like(a)
    for c in cards:
        u0, v0, u1, v1 = c['uv']
        assert 0 <= u0 < u1 <= 1 and 0 <= v0 < v1 <= 1, (it['id'], c)
        x0, x1, y0, y1 = int(round(u0 * W)), int(round(u1 * W)), int(round((1 - v1) * H)), int(round((1 - v0) * H))
        box = a[y0:y1, x0:x1]
        m = max(2 * k, int(0.02 * max(box.shape)))       # and leaves a rim of one of its pixels round each
        pu, pv = c['pivot']
        w, h = c['size_m']
        for what, right in (
                ('empty', box.mean() > 0.02),
                ('not tight', box[:m].any() and box[-m:].any() and box[:, :m].any() and box[:, -m:].any()),
                ('fill %.3f' % box.mean(), abs(box.mean() - c['fill']) < 0.08),
                ('pivot off it', u0 - 1e-6 <= pu <= u1 + 1e-6 and v0 - 1e-6 <= pv <= v1 + 1e-6),
                ('side', c['side'] in ('bottom', 'top', 'left', 'right')
                 and dict(bottom=abs(pv - v0), top=abs(pv - v1), left=abs(pu - u0), right=abs(pu - u1))[c['side']] < 1e-6),
                ('width', w > 0 and abs(w / (u1 - u0) - it['size_m']) < 0.01 * it['size_m'] + 1e-3),
                ('height', h > 0 and abs(h / (v1 - v0) - it['size_m'] * H / W) < 0.01 * it['size_m'] + 1e-3)):
            if not right:
                bad.append((it['id'], c['name'], what))
        inside[y0:y1, x0:x1] = True
    held = float((a & inside).sum()) / max(1, int(a.sum()))
    worst = min(worst, held)
    if held <= 0.985:
        bad.append((it['id'], 'holds %.4f of what is opaque' % held))
for line in bad:
    print('cut-out wrong:', *line)
assert not bad, '%d things wrong with the cut-outs' % len(bad)
print('cut-outs: every rectangle of %d atlases is tight on its cut-out; at least %.4f of the opaque pixels are held' % (idx['counts'].get('atlas', 0), worst))

# ---------------------------------------------------------------- 5. where things come from
for it in items:
    assert it.get('source') and it.get('url', '').startswith('http') and it.get('licence'), it['id']
    if it['kind'] in ('model', 'atlas') or it.get('fetched'):
        assert it['licence'] == 'CC0 1.0' and it['source'] in ('Poly Haven', 'ambientCG'), (it['id'], it['licence'], it['source'])
        assert it.get('author') and len(it['fetched']) == 10 and it['url'].startswith(('https://polyhaven.com/a/', 'https://ambientcg.com/a/')), it['id']
        assert it.get('desc_from') in ('picture', 'source'), it['id']
    if it['kind'] in ('model', 'atlas'):                 # what a model is cannot be told from its file name
        assert it['desc_from'] == 'picture' and len(it['desc']) > 15, (it['id'], it.get('desc'))
text = (LIB / 'LICENCES.md').read_text()
assert 'models/' in text and 'atlas/' in text and 'CC0 1.0' in text, 'LICENCES.md does not name the new folders'

# ---------------------------------------------------------------- 6. the quota
assert files < 60000 and size < 40e9, (files, size)
print('library_index: ok')
