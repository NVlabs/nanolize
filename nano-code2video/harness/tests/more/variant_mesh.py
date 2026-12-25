# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""kit/meshview.py on a small shot (_cove.py: a lighthouse on a cove with scattered trees, grass
as hair, a fog bank, glass, water and a boat), on the CPU.

1. The view is saved, opens again, and its check frame is rendered at the size asked for and is neither black nor flat.
2. No visible object keeps a material of the original; glass and water are drawn as lines, the fog not at all, the
   thing without a material got one, and the boat the request names carries the accent mark with its mast.
3. Nothing else changed: the camera's curves and lens curve, the frame range, every other animation curve, the
   vertices and modifiers of every mesh are those of the shot; the report says the camera was read at every frame
   and is the same.
4. Depth of field is off unless asked for; asked for, and with the blur switched off, the view has the one and not
   the other, and its camera check covers aperture and focus instead of the shutter.
5. A size of another shape and an unknown style are refused and nothing is saved."""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _variant_util import blender, inspect  # noqa: E402

here = Path(__file__).resolve().parent
k = kit()
src = root / 'cove.blend'
blender('--factory-startup', '-P', here / '_cove.py', '--', src, 'small', 8, 320, 180)
before = inspect(src, root)

out = root / 'mesh' / 'cove.blend'
out.parent.mkdir()
log = blender('--disable-autoexec', src, '-P', k / 'meshview.py', '--', out, json.dumps(dict(accent=['BB_boat'], samples=4, check=[4])))
rep = json.loads((root / 'mesh' / 'cove.blend.json').read_text())
assert rep['errors'] == [] and out.is_file(), (rep['errors'], log[-1500:])
assert rep['blend_sha256'] == hashlib.sha256(out.read_bytes()).hexdigest() and rep['source_sha256'] == hashlib.sha256(src.read_bytes()).hexdigest()
shot, = rep['check']
assert shot['frame'] == 4 and shot['size'] == [320, 180] and shot['mean'] > 0.004 and shot['std'] > 0.002, shot
assert (root / 'mesh' / 'check' / 'mesh_f004.png').stat().st_size > 1000
assert rep['resolution'] == [320, 180] and abs(rep['line_px'] - 1.0 * 320 / 1920) < 1e-3 and 0 < rep['near'] < rep['far'], rep

after = inspect(out, root)
assert all(after['view'].values()) and len(after['view']) >= 8, {n: v for n, v in after['view'].items() if not v}
assert rep['originals_left'] == []
kinds = after['kinds']
assert kinds['AA_pane'] == kinds['AA_water'] == 'MV_clear' and kinds['AA_fog'] == 'MV_hide', kinds
assert kinds['AA_land'] == kinds['AA_leaf'] == kinds['BB_hull'] == 'MV_solid', kinds
assert rep['materials']['clear'] == 2 and rep['materials']['hide'] == 1 and rep['materials']['solid'] >= 6 and rep['without_material'] == 2, (rep['materials'], rep['without_material'])
assert after['slots']['AA_buoy'] == ['MV_plain'] and before['slots']['AA_buoy'] == []
# a thing without a material that is not rendered at the frame the file is at (it comes into the shot at frame 3) got one too
assert before['bare'] == ['AA_buoy', 'AA_late'] and after['bare'] == [], (before['bare'], after['bare'])
assert after['accent'] == rep['accent'] == ['BB_boat_hull', 'BB_boat_mast'], (after['accent'], rep['accent'])

for key in ('range', 'camera', 'camera_curves', 'lens_curves', 'curves', 'verts', 'modifiers'):
    assert after[key] == before[key], key
assert len(before['camera_curves']) == 3 and len(before['lens_curves']) == 1 and before['curves']['BB_boat_hull']
bare = ('AA_buoy', 'AA_late')
assert {n: v for n, v in after['slots'].items() if n not in bare} == {n: v for n, v in before['slots'].items() if n not in bare}   # every slot keeps its material: the same datablock, redrawn
cam = rep['camera']
assert cam['same'] and cam['frames'] == 8 and cam['groups'] == ['camera', 'shutter'] and cam['range'] == [1, 8, 24.0], cam
r = after['render']
assert r['engine'] == 'CYCLES' and r['samples'] == 4 and r['blur'] and not r['dof'] and r['view'] == 'Standard' and r['bounces'] == 0 and not r['compositing'], r
assert r['world'] == 'MV_ground' and before['render']['world'] == 'AA_sky'

flat = root / 'flat' / 'cove.blend'
flat.parent.mkdir()
blender('--disable-autoexec', src, '-P', k / 'meshview.py', '--', flat, json.dumps(dict(style='paper', blur='off', dof='keep', check=[])))
rep2 = json.loads((root / 'flat' / 'cove.blend.json').read_text())
r2 = inspect(flat, root)['render']
assert rep2['errors'] == [] and rep2['camera']['same'] and rep2['camera']['groups'] == ['camera', 'aperture', 'focus'] and not r2['blur'] and r2['dof'], (rep2, r2)
assert 'check' not in rep2 and rep2['style'] == 'paper'

for name, spec in (('shape', dict(res=[320, 320])), ('style', dict(style='oil'))):
    bad = root / name / 'cove.blend'
    bad.parent.mkdir()
    blender('--disable-autoexec', src, '-P', k / 'meshview.py', '--', bad, json.dumps(spec), ok=False)
    assert not bad.exists(), name
print('ok')
