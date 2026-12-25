# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The contract of a chosen camera is written from the frames at which the lock checks it.

The scheduler lets the contract follow a camera that won its comparison (sched.py use_cams): the shot's
`camera_zone` becomes the box of the path its build reported, plus a metre. The lock checks the camera against that
box (kit/shotcheck.py, 0.3 m of slack): at the first, the middle and the last frame, and for a long take at the
five to nine places of its grid. The build reported the path at three frames whatever the shot: a camera that winds
between its ends (a rail through a workshop, a crane that swings round a load, a boat on a river) left a box
through its ends only, and every version of the shot then failed `camera_zone_ok` at its lock. Both sides now
read their frames from kit/reel.py camera_frames.

In Blender without a render (_cam_samples_blend.py): a camera on a rail that swings 8 m to either side of a hall
three times in forty seconds and is on the axis at the first, the middle and the last frame.
1. The path of a view of the set has the lock's frames (nine here), and the zone the scheduler writes from it holds
   the camera at every frame the lock checks.
2. A shot that is no long take, and a contract that knows none, report the three frames they always did; so does a
   build with the shot module (nobody writes a contract from it).

    python cam_samples.py TREE        exit 0 = pass
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *

sys.path.insert(0, str(tree / 'kit'))
import reel

out = root / 'cam'
out.mkdir()
log = blend(str(tree / 'tests' / 'more' / '_cam_samples_blend.py'), tree, out)
assert 'CAM SAMPLES BLEND OK' in log, log[-2000:]
res = lib.read_json(out / 'paths.json')
N = 960
con = dict(take={'from': 240}, fps=24, resolution=[256, 144],
           shots=[dict(id='S1', title='the hall', frames=N, size='wide', intent='', moves=[], must_see=[], camera_zone=[[0, -1, 1], [30, 1, 3]], lens_mm=35.0)])
checked = reel.plan(N, con, 'S1')['grid']           # the frames at which the lock of this long take checks the camera
assert len(checked) == 9, checked

# 1. the scheduler writes the zone from the path of the chosen proposal; the lock's rule at the lock's frames
s = module()
(run / 's/c1/work/out').mkdir(parents=True)
(run / 's/c1/work/out/cams.py').write_text('def apply(shots):\n    pass\n')
write(run / 'hand/contracts.json', con)
view = res['long']['view']
assert s.use_cams({'S1': 'c1'}, {'c1': dict(shots=[dict(id='S1', ok=True, path=view)])}) == ['c1']
zone = lib.read_json(run / 'hand/contracts.json')['shots'][0]['camera_zone']
lo, hi = zone
outside = [f for f in checked                       # kit/shotcheck.py rules(): `in_zone`, each axis within the box and 0.3 m
           if not all(min(lo[i], hi[i]) - .3 <= res['every'][f - 1][i] <= max(lo[i], hi[i]) + .3 for i in range(3))]
assert not outside, ('the zone written from the chosen camera does not hold it at the lock\'s frames', outside, zone)
assert [q['frame'] for q in view] == checked, ('the path of a view has other frames than the lock checks', [q['frame'] for q in view], checked)
assert reel.camera_frames(N, con, 'S1') == checked
assert 'for f in reel.camera_frames(N, con, SID)' in (tree / 'kit' / 'shotcheck.py').read_text(), 'the lock reads its camera frames elsewhere'
print('long take: the path has the lock\'s %d frames, the zone %s holds the camera at each ok' % (len(checked), zone))

# 2. as before where no long take is asked, and in a build with the shot module
three = lambda n: [1, (1 + n) // 2, n]              # noqa: E731
assert [q['frame'] for q in res['short']['view']] == three(120) == reel.camera_frames(120, con), res['short']
assert [q['frame'] for q in res['plain']['view']] == three(N) == reel.camera_frames(N, dict(shots=con['shots'])), res['plain']
assert all([q['frame'] for q in res[k]['author']] == three(n) for k, n in (('long', N), ('short', 120), ('plain', N))), res
print('short shot, no take, author\'s build: first, middle and last frame as before ok')
print('cam_samples: ok')
