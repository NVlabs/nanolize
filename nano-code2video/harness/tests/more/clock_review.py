# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The judge of a planned flash can still answer after the account comes back."""
from _clock import *
import qcact

name = 'qcj_f_S1_flash'
views = dict(dir=str(run), fmt='%d.png', a=2, b=2, lo=1, hi=3)
finding = dict(kind='flash', shot='S1', shot_frames=[2, 2], verdict='unexplained', pics=views, **{'class': 'content'})


def ask(task, *args, **kw):
    session(task, 5, ngpu=0)
    assert hold.hold_by_hand(root, 'codex', 'pause') == 'opened'
    advance(3600)
    assert hold.close_hold(root, 'codex', 'test')
    return 1


def reply(seconds):
    advance(seconds)
    write(run / 'q/done' / (name + '.json'), dict(rc=0))


with patch.object(qcact, 'picture', return_value=True), patch.object(lib, 'judge', ask), \
        patch.object(lib, 'ballot', return_value=dict(verdict='planned')), patch.object(time, 'sleep', reply):
    rec = qcact.seat([finding], [], {}, dict(judge=1, judge_min=5), {}, 'f', run)
assert rec['asked'] == 1 and finding['verdict'] == 'explained', 'the judge timed out during a hold'
assert qcact.wait_done('no_answer', clock[0]) is None       # an explicit wait still ends where it says
print('The seat could answer after the hold.')
