# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A failed set preview has a private build log. A later, unrelated attempt cannot replace its diagnosis."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *
from _failed_lock import finish
import evidence

s = module()
s.CFG['plan_review'] = 'off'
s.DPS = []
for folder in (s.HAND, s.SET):
    write(folder / 'contracts.json', dict(shots=[dict(id='S1', frames=24, size='close')]))
    write(folder / 'regions.json', [dict(id='DRUM')])


def bad(work):
    (work / 'out/build.log').write_text('the stand did not build')
    return 1


def wait(names):
    assert names == ['set_none']
    d = s.S / names[0]
    work, done = finish(d, bad)
    attempt.append(work)
    (d / 'attempt-other/out').mkdir(parents=True)
    (d / 'attempt-other/out/build.log').write_text('a different error')
    return {d.name: done}


attempt = []
s.wait = wait
try:
    s.stage_look()
except RuntimeError as e:
    path = attempt[0] / 'out/build.log'
    assert str(path) in str(e), 'the set failure points away from its log: ' + str(e)
else:
    raise AssertionError('the set was accepted')
assert not evidence.admit(s.S / 'set_none')
assert s.set_report(s.S / 'set_none')['out'] == s.S / 'set_none/work/out'
print('failed_set ok')
