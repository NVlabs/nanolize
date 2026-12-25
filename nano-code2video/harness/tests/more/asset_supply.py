# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The answer arrives while a workbench is being built. Recheck the files in the kit on another build."""
import json
import os
import shutil
import sys
from pathlib import Path

if '--' in sys.argv:
    import bpy
    sys.path.insert(0, sys.argv[-2])
    os.environ.update(HOME=sys.argv[-1], C2V_ASSETS_ALLOWED='1', C2V_ASSETS=str(Path.cwd() / 'bank'))
    import assets
    import assetuse
    import supplied

    row = json.loads((Path.home() / 'work/supply/WOOD.json').read_text())
    name = row['source']['id']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    def use(key):
        mat = assets.pbr('WOOD_top', key, displacement='none')
        bpy.ops.mesh.primitive_cube_add()
        assets.assign(bpy.context.object, mat)
        return key
    assert supplied.take('WOOD', use, lambda: None) == name
    assert supplied.take('MISSING', use, lambda: 'handmade') == 'handmade'
    bpy.ops.file.pack_all()
    path = str(Path('wood.blend').resolve())
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
    trace = assetuse.scan()
    print('receipts', trace)
    assert trace['requests'][0]['item'] == name and trace['sources'][name] == row['source']
    assert trace['requests'][1]['fallback'] == 'paint grain' and 'no match' in trace['requests'][1]['reason']
    # A later build sees a different file in the same library.
    (Path(assets.ROOT) / row['files']['color']['path']).write_bytes(b'changed')
    assert supplied.take('WOOD', use, lambda: 'handmade') == 'handmade'
    assert 'changed' in assetuse.scan()['requests'][-1]['reason']
    os.environ['C2V_ASSETS_ALLOWED'] = '0'
    try:
        supplied.take('WOOD', use, lambda: 'handmade')
        raise AssertionError('no library grant')
    except ValueError:
        pass
    print('saved supply ok')
else:
    sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
    from fixture import blend, tree, root, run, lib, write
    from _sound import scene
    import materialbank

    source = Path.home() / 'assets'
    bank = root / 'bank'
    items = lib.read_json(source / 'index.json')['items']
    wood, lamp = [min((i for i in items if i['kind'] == kind and tag in i['tags']),
                      key=lambda i: sum((source / f).stat().st_size for f in i['files'].values()))
                  for kind, tag in [('pbr', 'wood'), ('model', 'lamp')]]
    for item in (wood, lamp):
        for rel in item['files'].values():
            (bank / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / rel, bank / rel)
    write(bank / 'index.json', dict(items=[lamp, wood]))
    cfg = dict(assets=True, assets_dir=str(bank), asset_supply=True)
    ask = dict(kind='pbr', tags=['wood'], fallback='paint grain')
    dirs = {}
    for pid in ('WOOD', 'MISSING'):
        d = dirs[pid] = run / 's' / pid
        write(d / 'attempt-live/out/request.json', dict(ask, tags=['wood'] if pid == 'WOOD' else ['wood', 'nonexistent']))
        (d / 'draft').symlink_to('attempt-live')
    orders = materialbank.Requests(run, cfg, [dict(id=k) for k in dirs])
    orders.poll(dirs)
    page = run / 'supply/WOOD.json'
    assert lib.read_json(page)['source']['id'] == wood['id']
    first = page.read_bytes()
    write(dirs['WOOD'] / 'draft/out/request.json', dict(ask, tags=['different']))
    orders.poll(dirs)
    final = orders.poll(dirs, final=True)['asset_supply']
    assert page.read_bytes() == first and 'warning' in final['WOOD']
    assert final['MISSING']['status'] == 'refused'
    for malformed in (dict(ask, url='somewhere'), dict(ask, fallback=''), dict(ask, kind='sound'), {}, dict(ask, tags=[4])):
        assert orders.answer('NO', malformed)['status'] == 'refused'
    for bad in (dict(cfg, assets='off'), dict(cfg, mode='solo')):
        try:
            materialbank.enabled(bad)
            raise AssertionError('missing permission')
        except ValueError:
            pass
    link = dirs['WOOD'] / 'draft/out/request.json'
    link.unlink()
    link.symlink_to(page)
    assert materialbank.request(dirs['WOOD'], True) == {}
    # A scene with real scheduler, roles and stand-ins. The three packages ask independently.
    demo = root / 'scene'
    scene(tree, demo, cfg, driver=False, kill='set_L1')
    result = lib.read_json(demo / 'stage/2-build.json')
    assert lib.read_json(demo / 'hand/contracts.json')['asset_ledger']
    for nm, pid in result['names'].items():
        assert str(demo / 'supply') + ':supply' in lib.read_json(demo / 'tasks' / (nm + '.json'))['ro']
        r = result['asset_supply'][pid]
        assert r['status'] == 'supplied' and r['source']['id'] == lamp['id'] and r['source']['licence'] == 'CC0 1.0'
        assert r == lib.read_json(demo / 'supply' / (pid + '.json'))
    assert str(demo / 'supply') + ':supply' in lib.read_json(demo / 'tasks/set_L1.json')['ro']
    (root / 'work').mkdir()
    (root / 'work/supply').symlink_to(run / 'supply')
    log = blend(str(Path(__file__).resolve()), tree / 'kit', root)
    assert 'saved supply ok' in log, log[-1800:]
    print('live request, first reply on restart, refusals, stand-ins and Blender fallback ok')
