# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The vote sees a moving cube at the requested moment. The guard keeps its usual views."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(sys.argv[1]) / 'tests/core'))
import fixture as f
import evidence

s = f.module()
f.scene(s, two=True)
s.KITX = f.kit()
s.CFG['hard_versions'] = 3
with s.build_files() as files:
    for src, rel in files:
        shutil.copyfile(src, s.SET / Path(rel).name)
con = s.SET / 'contracts.json'
f.write(con, dict(f.lib.read_json(con), preview_children=1))
with (s.SET / 'region_box.py').open('a') as script:
    script.write("""
    o = bpy.context.object
    for frame in range(1, 10):
        o.location.x = (frame - 5) / 4
        o.keyframe_insert('location', frame=frame)
""")

assert evidence.strip_frames(9, 9) == [7, 8, 9]
assert evidence.strip_frames(9, 1) == [1, 2, 3]
assert evidence.strip_frames(2, 2) == [1, 2, 2]
opts = dict(version=('S1', 3), strips=True)
d = s.set_task('moving', **opts)
out = f.execute(d)
r = s.set_report(d, **opts)
assert r['rep'], f.logs(d)
assert r['views']['S1']['frame'] == 5 and r['views']['S2']['frame'] == 6
assert r['at']['frame'] == 3 and r['at']['packages']['BOX']['crops']
crop = out / 'views/at' / r['at']['packages']['BOX']['crops'][0]['file']
strip = out / 'strips/S1.jpg'
info = f.lib.read_json(strip.with_suffix('.json'))
assert info['frames'] == [2, 3, 4] and not list(strip.parent.glob('S2*'))


def positions(path):
    """The white cube on a red field. Read its centre from the green channel of each tile."""
    raw = subprocess.check_output([f.ff, '-v', 'error', '-threads', '1', '-i', path, '-pix_fmt', 'rgb24',
                                   '-threads', '1', '-f', 'rawvideo', '-'])
    green = np.frombuffer(raw, np.uint8).reshape(144, -1, 256, 3)[:, :, :, 1]
    return [np.nonzero(tile > 127)[1].mean() for tile in green.transpose(1, 0, 2)]


left, centre, right = positions(strip)
assert left < centre < right < positions(out / 'views/S1.png')[0]
assert abs(centre - positions(out / 'views/at/S1.png')[0]) < 1
if os.environ.get('VERSIONS_PICS'):
    dst = Path(os.environ['VERSIONS_PICS'])
    dst.mkdir(parents=True, exist_ok=True)
    for p in (strip, crop, out / 'views/at/S1.png'):
        shutil.copyfile(p, dst / p.name)
assert not s.set_report(d, strips=True, version=('S1', 4))['rep']
f.write(strip.with_suffix('.json'), dict(info, frames=[1, 5, 9]))
assert not s.set_report(d, **opts)['rep']
f.write(strip.with_suffix('.json'), info)
crop.unlink()
assert not s.set_report(d, **opts)['rep']

# A still at the middle reuses the guard's picture, without another view or a strip.
v = ('S1', 5)
d = s.set_task('still', version=v)
out = f.execute(d)
r = s.set_report(d, version=v)
assert r['rep'] and r['at'] == r['views']['S1'], f.logs(d)
assert not (out / 'views/at').exists() and not (out / 'strips').exists()
print('versions_render: frame 3 beside frames 2, 3, 4. Guard at 5 and 6. Missing and mistimed evidence refused.')
