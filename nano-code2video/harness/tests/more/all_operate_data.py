# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Two hands on a rim that the scene's data turns further and faster than a wrist follows: 200 degrees at 400
degrees a second. The angle is written and read as a scene's data is (kit/channels.py: save, load), the hands are
planned with the operate kit (kit/operate) at the data's own rate. In the pilot a build raised `Unreachable` at
such a turn and its author froze the rim instead. numpy only, no Blender.

1. A strict plan with the default hold is refused with a sentence that names the hand: what a scene's module must
   not do on data that may change after it was written.
2. `solve(strict=False)` with the default hold, with "shuffle" and with "allow": nothing raises and every number is
   finite. With the default and with "shuffle" the rim slips through the hands (a sentence in `motion.beyond`) and
   the wrist stays within its range while a hand holds.
3. A hold that asks for it (`beyond="slip"`) solves in a strict plan too, and says so in a line `OPERATE slip`.
"""
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
sys.path.insert(0, str(tree / 'kit'))
import channels                                     # noqa: E402
import operate                                      # noqa: E402
from operate import body as B                       # noqa: E402

RATE, SECONDS, TURN, SPEED = 240.0, 3.0, 200.0, 400.0
t = np.arange(int(SECONDS * RATE) + 1) / RATE
angle = np.clip(SPEED * (t - 0.5), 0.0, TURN) * B.DEG           # still for half a second, then 200 degrees in half a second
folder = Path(tempfile.mkdtemp(prefix='all_operate_data-')) / 'data'
channels.save(folder, RATE, {'rim': angle}, events=[dict(t=0.5, kind='turn')], seconds=SECONDS,
              meta=dict(program='tests/more/all_operate_data.py', channels={'rim': dict(unit='rad', what='the angle of the rim')}))
D = channels.load(folder)
got = np.asarray(D['rim'], float).reshape(-1)
assert D.rate == RATE and len(got) == len(angle) and np.abs(got - angle).max() < 1e-6, 'the data read back is not the data written'
assert abs(np.diff(got).max() * RATE / B.DEG - SPEED) < 1.0 and abs(got.max() / B.DEG - TURN) < 1e-3

body = operate.Body()


def plan(beyond=None):
    ring = operate.rim('rim', (0.0, 0.50, 0.42), (0.0, -1.0, 0.35), 0.175, 0.016, angle=got)
    p = operate.Plan(body, D.rate, steps=D.n)
    kw = {} if beyond is None else dict(beyond=beyond)
    p.hold('L', ring, 'wrap', clock=9, **kw)
    p.hold('R', ring, 'wrap', clock=3, **kw)
    return p


def finite(m):
    return all(np.isfinite(x).all() for x in m.D.values()) and all(np.isfinite(np.asarray(v)).all() for v in m.drive.values())


# ---- 1. strict: refused, with a sentence
try:
    plan().solve()
    raise AssertionError('a strict plan followed a rim through 200 degrees at 400 degrees a second')
except operate.Unreachable as e:
    said = str(e)
    assert 'hand' in said and len(said) > 40, said
    print('strict, the default hold: refused: %s' % said[:160])

# ---- 2. not strict: nothing the data can cause is refused
for beyond in (None, 'shuffle', 'allow'):
    m = plan(beyond).solve(strict=False)
    assert finite(m), beyond
    assert m.beyond, 'beyond=%r: nothing says that the turn was more than the hands follow' % beyond
    print('not strict, beyond=%r: %d sentences, the wrist at most %.1f degrees past its range while a hand holds; the first: %s'
          % (beyond, len(m.beyond), m.worst_excess, m.beyond[0][:150]))
    if beyond != 'allow':
        assert any('slips through' in w for w in m.beyond), (beyond, m.beyond)
        assert m.worst_excess <= B.SLACK + 1e-6, (beyond, m.worst_excess)
        assert any(ln.startswith('OPERATE BEYOND') for ln in m.lines), (beyond, m.lines[-3:])

# ---- 3. asked to slip: a strict plan solves
m = plan('slip').solve()
assert finite(m) and m.worst_excess <= B.SLACK + 1e-6, m.worst_excess
assert any(ln.startswith('OPERATE slip') for ln in m.lines), m.lines[-3:]
print('all_operate_data: a rim led by data through %g degrees at %g degrees a second: a strict plan is refused with a sentence; '
      'not strict, and with beyond="slip", the rim slips through the hands, the wrist stays in its range and nothing raises' % (TURN, SPEED))
