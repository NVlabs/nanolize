# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A scanned vase and a wood sample through the real lock, a finish, and the elected farm file."""
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import blend, capped_lock, deliver, kit, lib, module, root, run, scene, write
import assetledger
import evidence

s = module()
scene(s)
assert not assetledger.keys({}) and not assetledger.keys(dict(asset_ledger=False))
for grant in (0, 1, 'false', 'off', False):
    try:
        assetledger.keys(dict(asset_ledger=True, assets=grant))
        raise AssertionError(grant)
    except ValueError:
        pass
s.CFG.update(assets=True, asset_ledger=True)
for folder in (s.SET, s.HAND):
    p = folder / 'contracts.json'
    write(p, dict(lib.read_json(p), **s.build_keys()))
    assert lib.read_json(p)['asset_ledger']
src = Path.home() / 'assets'
items = lib.read_json(src / 'index.json')['items']
wood = min((i for i in items if i['kind'] == 'pbr' and 'wood' in i['tags'] and i.get('size_from') == 'source'),
           key=lambda i: (src / i['files']['color']).stat().st_size)
vase = next(i for i in items if i['id'] == 'ceramic_vase_01')
bank = root / 'bank'
write(bank / 'index.json', dict(items=[wood, vase]))
for rel in (wood['files']['color'], vase['files']['blend']):
    (bank / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src / rel, bank / rel)
os.environ.update(C2V_ASSETS=str(bank), C2V_ASSETS_ALLOWED='1')
box = s.SET / 'region_box.py'
box.write_text(box.read_text() + """
    import sys
    sys.path.insert(0, %r)
    import assets
    n = mat.node_tree.nodes.new('ShaderNodeTexImage')
    n.image = assets.image(assets.path(%r, 'color'))
    mat.node_tree.links.new(n.outputs[0], node.inputs['Emission Color'])
    for obj in assets.model(%r):
        obj.location.x += .75
""" % (str(kit()), wood['id'], vase['id']))
d = capped_lock(s, [deliver(s)])
lock = s.locked('S1a', 'S1')
assert lock['valid']
proof = lock['check']['asset_ledger']
print('lock', proof)
assert not proof['unresolved'], proof
assert proof['sources'][wood['id']]['measured'] and proof['sources'][vase['id']]['licence'] == 'CC0 1.0'
assert proof['meshes'][0]['declared'] == vase['id']
sample = bank / wood['files']['color']
entry, = [x for x in proof['images'] if x.get('matched')]
assert entry['sha256'] == evidence.digest(sample) and entry['matched'] == wood['id']
assert any(x.get('model_material') == vase['id'] for x in proof['images'])

def check(blend, look, expected=None, adopted=False):
    group = dict(sid='S1', version='S1a', blend=str(blend), sha256=expected or evidence.digest(blend), adopted=adopted)
    assetledger.publish(run / 'farm', [group], dict(shots=dict(S1=dict(look=look))))
    row = lib.read_json(run / 'farm/ASSETS.json')['shots']['S1']
    assert row['blend_sha256'] == group['sha256']
    return row


path = Path(lock['blend'])
assert check(path, None)['images'] == proof['images']
assert 'sources' not in check(path, None, 'wrong blend')
assert 'sources' not in check(path, None, adopted=True)
# Change a library file on disk. A finish opens the intact packed copy and must flag the mismatch.
sample.write_bytes(b'changed')
dest = root / 'look' / path.name
blend(kit() / 'lookpass.py', json.dumps(dict(ambient=.35)), dest, 'S1', '256', '144', src=path)
row = check(dest, 'dim')
assert row['blend_sha256'] != lock['check']['blend_sha256']
assert any('packed bytes differ' in i for i in row['unresolved']) and wood['id'] not in row['sources'], row
assert vase['id'] in row['sources']
print('elected file, finish and changed library bytes ok')

# The film gathers these through its existing licence reader. Preserve another lane's review points.
import lanerun
licences = run / 'lanes/LICENCES.json'
film = root / 'cut'
assetledger.include(run)
copy = lanerun.film_licences(film, [run], {}, lambda *s: None)
assert copy['scenes'][run.name]['library']['S1'] == row and not copy['release_ok']
assert len(copy['before_release']) == 1 and 'packed bytes differ' in copy['before_release'][0]
assetledger.include(run)
old = lib.read_json(licences)
assert len(old['before_release']) == 1
old['before_release'].append('check a font')
write(licences, old)
check(path, None)
assetledger.include(run)
copy = lanerun.film_licences(film, [run], {}, lambda *s: None)
assert copy['before_release'] == [run.name + ': check a font'] and not copy['release_ok']
assert copy['scenes'][run.name]['library']['S1']['images'] == proof['images']
print('film collected the elected sources, replay replaced just the library warnings')
