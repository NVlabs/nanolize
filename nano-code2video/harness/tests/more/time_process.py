# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The same moving edge can reveal a bright area or a shadow. Judge only phases that the pictures support."""
import sys
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
from kit import phasecheck
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import timejudge

for invalid in (-1, float('inf'), True, '30', 300):
    try:
        timejudge.Scene(dict(CFG=dict(time_preview_min=invalid), RUN=tree, HAND=tree)).validate()
    except ValueError:
        pass
    else:
        raise AssertionError(invalid)
scene = timejudge.Scene(dict(CFG=dict(time_preview_min=1), RUN=tree, HAND=tree))
try:
    scene.register([dict(id='S1')], [dict(id='S1', frames=8)])
except ValueError as exc:
    assert 'processes' in str(exc)
else:
    raise AssertionError('plan silently omitted')
p = dict(phase='half', frames=[4, 6], brightness=[1.25, 1.4], extent=[.5, .5], never='No second shadow.')
r = dict(what='light spreads over a screen', source='test', box=[0, 0, .5, 1], key=[.5, 0, 1, 1],
         threshold_ev=1, phases=[p])
assert phasecheck.declarations(dict(id='S2', processes=[r]), 8) == [r]
for wrong in (dict(box=[.1, 0, .1, 1]), dict(key=[0, 0, .5, 10]), dict(what=' '), dict(source=None),
              dict(threshold_ev=float('nan')), dict(phases=[]), dict(phases=[p, p]),
              dict(phases=[dict(p, never='')]), dict(phases=[dict(p, frames=[6, 10])]),
              dict(phases=[dict(p, extent=[.6, .3])]), dict(phases=[dict(p, brightness=1)])):
    try:
        phasecheck.declarations(dict(id='S2', processes=[dict(r, **wrong)]), 8)
    except ValueError:
        pass
    else:
        raise AssertionError(wrong)

y = np.full((8, 8), .125)
y[:, :2] *= 4
reading = phasecheck.measure(y, r)
assert reading == (.5, np.log2(2.5)), reading
samples = dict.fromkeys(range(4, 7), reading)
assert phasecheck.evaluate(p, samples)['program'] == 'within'
del samples[5]
assert phasecheck.evaluate(p, samples)['program'] == 'not observed'
y[:, :2] /= 16
samples[5] = phasecheck.measure(y, dict(r, threshold_ev=-1))
assert samples[5][0] == .5 and samples[5][1] < 0
assert phasecheck.evaluate(p, samples)['outside'] == [5]
y[:, 4:] = 0
assert phasecheck.measure(y, r) is None

# Neither a missing vote, a repeated ID, a frame outside the strip nor an unobserved interval can win a pair.
a, b = dict(name='a'), dict(name='b')
for rows in ([], [5], [4, 4], [4]):
    t = timejudge.Scene(dict(CFG=dict(time_preview_min=1, judge_min=1), RUN=tree, HAND=tree,
        judged=lambda *a, **kw: dict(test=dict(phases=[dict(id='P1_1', verdict='pass', frame=f, note='visible') for f in rows]))))
    t.cache = dict(a=dict(phases=[dict(id='P1_1', program='within', shown=[4, 6])]),
                   b=dict(phases=[dict(id='P1_1', program='outside', judge=dict(verdict='fail'))]))
    t.pending['test'] = ((), t.cache['a'])
    assert t.prefer(a, b) == (a if rows == [4] else None)
    t.cache['a']['phases'][0]['program'] = 'not observed'
    assert t.prefer(b, a) is None
print('light, shadow, duration, missing observations, bad targets and incomplete ballots passed')
