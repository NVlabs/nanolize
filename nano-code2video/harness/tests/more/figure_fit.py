# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One gloved hand moving between two tools at a bench, before any meshes exist."""
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'kit'))
from operate.feasible import feasible, _sweep, _box


a = dict(name='left', center=[.08, .41, .38], radius=.03)
b = dict(name='right', center=[.38, .41, .38], radius=.03)
shelf = dict(name='shelf', min=[0, .3, .1], max=[.5, .6, .25])
layout = dict(side='R', statures=[1.6, 1.8], holds=[a, b], obstacles=[shelf])


def trial(passable, **changes):
    case = dict(layout, **changes)
    before = json.dumps(case)
    fit = feasible(case)
    assert json.dumps(case) == before
    json.dumps(fit, allow_nan=False)
    print(fit)
    assert fit['ok'] is passable, fit
    if not passable:
        assert 'outside the kit' in fit['why'], fit
    assert [r['stature'] for r in fit['samples']] == case['statures'], fit
    return fit['samples']


# A free path. Moving the shelf upright into the middle of that path must fail
# even though neither grip nor arm reach changes.
for row in trial(True, holds=[a, b, 'left']):
    assert row['steps'] > 2 and row['checks'][-1]['margin_m'] > 0
    assert row['checks'][-1]['travel'] == ['right', 'left']
post = dict(name='post', min=[.222, .38, .18], max=[.24, .52, .6])
for row in trial(False, obstacles=[post]):
    first, last, way = row['checks']
    assert min(first['clearance_m'], last['clearance_m']) > 0
    assert way['other'] == 'post' and way['margin_m'] < 0
    assert row['issues'][0].startswith('way from left to right')
elbow = dict(name='rail', min=[.25, .18, .29], max=[.34, .23, .34])
for row in trial(False, holds=[a], obstacles=[elbow]):
    assert row['checks'][0]['part'] == 'arm'

# The tools fit, the fingers don't. Then put one tool just outside the shorter arm's reach.
for row in trial(False, holds=[a, dict(b, center=[.15, .41, .38])], obstacles=[]):
    assert row['checks'][1]['clearance_m'] < 0 and 'clearance' in row['issues'][0]
short, tall = trial(False, holds=[dict(a, center=[.15, .68, .40])])
assert short['miss_m'] > 0 and 'cannot reach' in short['issues'][0]
assert tall['miss_m'] < 1e-9 and not tall['issues']  # Body.arm's numerical tolerance

trial(True, side='L', holds=[dict(a, center=[-.25, .47, .42], axis=[1, 0, 0], radius=.015, length=.3)])
trial(True, holds=[dict(a, center=[0, .47, .42], axis=[0, -1, .25], radius=.2, tube=.015, clock=3)])
assert not feasible(dict(layout, holds=[dict(a, radius=.002)]))['ok']
assert not feasible(dict(layout, statures=[1.8, 2.2]))['ok']

# A thin obstacle between two collision-free samples. The swept volume must find it.
block = _box(dict(name='edge', min=[-.001] * 3, max=[.001] * 3))
x = np.array([[-.04, 0., 0.], [.04, 0., 0.]])
assert _sweep([(x, x + (0, .02, 0), .01, .01)], [block])[block].min() < 0

for changes in (dict(side='r'), dict(statures=[1.7]), dict(statures=[1.6, 1.6]), dict(statures=[True, 1.7]),
                dict(holds=[]), dict(holds=[a, a]), dict(holds=[a, 'new']), dict(holds=[dict(a, axis=[0, 0, 0])]),
                dict(holds=[dict(a, center=[0, float('nan'), .2])]), dict(holds=[dict(a, radius='0.03')]),
                dict(holds=[dict(a, roll=20)]), dict(holds=[dict(a, length=.1, tube=.1)]),
                dict(obstacles=[dict(shelf, min=[0, 0, .3])]), dict(obstcale=[post])):
    try:
        feasible(dict(layout, **changes))
    except ValueError:
        continue
    raise AssertionError(changes)
