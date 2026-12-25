# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The library's converter and a changed label (tools/library_fetch.py). A texture set comes with a map that is dark
where the stencil paint is; whether that map makes the surface see-through is decided by the set's group, unless the
list says it. The set is a stencil on a stage box.

1. As painted metal the map is left out. The group is changed to a decal: the set is converted again and has the map,
   as it would have in a new library. Changed back: the map is gone again.
2. A change that decides nothing about the map (a tag, the description, another group of the same sort, a group beside
   an explicit `opacity=`) is taken over without converting, as before.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

lib_dir, raw = root / 'lib', root / 'raw'
lib_dir.mkdir()
(lib_dir / 'index.json').write_text('{"items": []}')
for sid in ('Stencil', 'Net'):
    d = raw / ('acg_' + sid) / 'src' / '2K-JPG'
    d.mkdir(parents=True)
    for name, src in (('Color', 'testsrc2=s=64x64'), ('Opacity', 'gradients=s=64x64:c0=black:c1=white')):
        subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', src, '-frames:v', '1', str(d / ('%s_%s.png' % (sid, name)))], check=True)
    (raw / ('acg_' + sid) / 'item.json').write_text(json.dumps(dict(
        src='acg', sid=sid, key='acg_' + sid, id='acg_' + sid.lower(), kind='pbr', res='2k', source='ambientCG', url='https://ambientcg.com/a/' + sid,
        licence='CC0 1.0', author='test', name=sid, fetched='2026-12-21', src_tags=['test'], src_desc='', src_category='Test', data_type='Material',
        dims_cm=[0, 0, 0], got={}, packs=['src/2K-JPG'])))


def run_with(*lines):
    """The tool with this list, conversions only; ({set: its maps}, {set: what the tool did})."""
    (root / 'list.txt').write_text('\n'.join(lines) + '\n')
    p = subprocess.run([sys.executable, '-I', str(tree / 'tools' / 'library_fetch.py'), str(lib_dir), '--list', str(root / 'list.txt'), '--work', str(raw),
                        '--steps', 'convert', '--threads', '2', '--jobs', '2'], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
    assert p.returncode == 0, p.stdout[-2500:]
    did = {x.split()[-2]: x.split()[-1] for x in p.stdout.splitlines() if ' convert ' in ' ' + x or x.startswith('convert')}
    maps = {}
    for sid in ('stencil', 'net'):
        m = json.loads((lib_dir / '_meta' / 'pbr' / ('acg_%s.json' % sid)).read_text())
        assert sorted(m['files']) == sorted(q.stem for q in (lib_dir / 'pbr' / ('acg_' + sid)).iterdir()), (m['files'], sid)
        maps[sid] = sorted(m['files'])
    return maps, did


net = 'acg:Net group=fabric opacity=yes'
maps, did = run_with('acg:Stencil group=metal_painted', net)
assert maps == dict(stencil=['color'], net=['color', 'opacity']) and set(did.values()) == {'ok'}, (maps, did)
maps, did = run_with('acg:Stencil group=decal_stain', net)
print('painted metal, then a decal:', maps['stencil'], did, flush=True)
assert maps['stencil'] == ['color', 'opacity'], 'the label says decal, and the set has no map to be see-through with'
assert did == dict(acg_Stencil='ok', acg_Net='there'), did
maps, did = run_with('acg:Stencil group=decal_paint tags=stage,box', 'acg:Net group=decal_net opacity=yes')
assert maps == dict(stencil=['color', 'opacity'], net=['color', 'opacity']) and set(did.values()) == {'described'}, (maps, did)
maps, did = run_with('acg:Stencil group=metal_painted desc=white letters on a black box', net)
assert maps['stencil'] == ['color'] and did == dict(acg_Stencil='ok', acg_Net='described'), (maps, did)
print('see_library ok')
