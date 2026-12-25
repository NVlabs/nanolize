# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Publish the second author first and the first one a poll later. A failed author has the
same files as a successful one. Only the real completion records may launch a lock."""
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import deliver, lib, module, run, scene, write
import c2vtree  # noqa: E402
import flow

s = module()
shots = scene(s, two=True)
s.CANDS = [('a', ''), ('b', ''), ('c', '')]
names = ['S1a', 'S1b', 'S1c']
for name in names:
    deliver(s, name, rc=1 if name.endswith('c') else 0)
first = lib.C.Q / 'done/S1a.json'
published = lib.read_json(first)
first.unlink()                                           # the attempt exists but its result is not yet final
tasks = run / 'tasks'


def later(seconds):
    assert seconds == 2 and not first.exists()
    assert not (tasks / 'lock_S1a.json').exists()
    assert (tasks / 'lock_S1b.json').exists() is s.CFG['lock_queue']
    assert not (tasks / 'lock_S1c.json').exists()
    write(first, published)


s.CFG['lock_queue'] = True
with patch.object(lib.time, 'sleep', later):
    recs, todo = flow.candidates(vars(s), shots[:1], names)
assert todo == names[:2] and recs['S1c']['rc'] == 1
saved = [(tasks / ('lock_' + n + '.json')).read_bytes() for n in todo]
assert flow.candidates(vars(s), shots[:1], names) == (recs, todo)
assert [(tasks / ('lock_' + n + '.json')).read_bytes() for n in todo] == saved
assert len(list((lib.C.Q / 'todo').glob('g_lock_*'))) == 2
print('the second author starts first, no draft or failed author can lock, vote order and journal survive replay')

# The old path has its barrier and its original order, even with results delivered backwards.
for name in ('S2a', 'S2b'):
    deliver(s, name, sid='S2')
s.CFG['lock_queue'] = False
first = lib.C.Q / 'done/S2a.json'
published = lib.read_json(first)
first.unlink()
order = []


def finish(seconds):
    assert not order
    write(first, published)


with patch.object(lib.time, 'sleep', finish):
    flow.receive(vars(s), ['S2a', 'S2b'], order.append)
assert order == ['S2a', 'S2b']

# A wrong question is never passed to the action. An error from the action stops
# the scheduler instead of being swallowed as an advisory tick error.
s.CFG['lock_queue'] = True
write(first, dict(published, question='wrong'))
for changed in (True, False):
    if not changed:
        write(first, published)
    try:
        flow.receive(vars(s), ['S2a'], lambda name: 1 / 0)
    except lib.QuestionChanged:
        assert changed
    except ZeroDivisionError:
        assert not changed
    else:
        raise AssertionError('wrong completion or action failure lost')
print('flow_ready ok')
