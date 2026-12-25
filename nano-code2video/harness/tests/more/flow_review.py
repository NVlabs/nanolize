# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A repair gets another attempt and the same bytes. Only its own look may be reused."""
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

tree = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(tree / 'tests/core'), str(tree / 'kit')]
from fixture import lib, module, run, write
import c2vtree  # noqa: E402
import evidence
import flow
import lockqueue
import pilots

s = module()
s.CFG.update(lock_queue=True, closure='act', pilot_close_auto=False)
repairs = flow.Repairs(vars(s))
sid, tag = 'S1', 'S1fix'
shot = dict(id=sid, frames=48, targets=[dict(part='TILE_', mode='direct')])
write(s.HAND / 'contracts.json', dict(shots=[shot]))
home = s.S / ('lock_' + tag)
one, two = [home / key / 'out' for key in ('try1', 'try2')]
for folder in (one, two):
    write(folder / 'check/check.json', dict(blend_sha256='same'))
    (folder / 'scene_s1.blend').touch()
asked = []
s.code_task = lambda name, *a, **kw: asked.append(name)
pilots.choose(run, sid, 'S1a')

# The lock owns the only device. Defer the independent probe until after the vote.
node = run / 'q/agents/n.json'
write(node, dict(sessions={'0': ['lock_S1fix'], '1': []}, workers=['1']))
assert not repairs.begin(sid, one, 'a') and not asked
write(node, dict(sessions={'0': ['lock_S1fix'], '1': []}, workers=[]))
assert repairs.begin(sid, one, 'a')['probe'] == 'pilot_probe_S1fix_a'
assert repairs.begin(sid, one, 'a')['probe'] == asked[-1] and len(asked) == 1
retry = repairs.begin(sid, two, 'b')
assert retry['probe'] == 'pilot_probe_S1fix_b' and retry['lock'] == str(two)
assert pilots.chosen(run, sid) == 'S1a'
(home / 'work').symlink_to('try2')
state = pilots.state_file(run, sid, tag)
ballot = dict(checks=[], accept='pass', reason='clear')
element = dict(k='t0', named='tile', kind=next(iter(pilots.cards())), what='tile', says='', source='named',
               picture=str(two / 'check/crop_s.png'), judges=[dict(name='judge', family='codex')])
write(state, dict(retry, stage='asked', elements=[element]))
assert pilots.close_step(run, sid, s.CFG, tag=tag, answer=lambda n: ballot, strict=True) == 'done'
done = pilots.read(state)
with patch.object(pilots, 'checked_ballot', return_value=ballot):
    winner = pilots.close_begin(run, sid, home / 'work/out', shot, [], s.CFG, task=s.code_task, strict=True)
assert winner['probe'] == retry['probe'] and len(asked) == 2 and pilots.chosen(run, sid) == tag
for answer in (None, dict(ballot, accept='fail')):
    with patch.object(pilots, 'checked_ballot', return_value=answer):
        try:
            pilots.check_saved_look(run, done)
        except lib.QuestionChanged:
            pass
        else:
            raise AssertionError('the answer used by the early look changed')
# The winner of another shot has only just started its probe. Waiting for the
# first shot's reel and vote cannot have spent the second shot's look clock.
done['at'] -= 3600
write(state, done)
other = dict(tag='S2fix', at=time.time(), stage='probing')
write(pilots.state_file(run, 'S2', 'S2fix'), other)
with patch.object(pilots, 'close_begin', side_effect=[done, other]), patch.object(pilots, 'close_step', return_value='done') as step:
    pilots.close_look(run, [(shot, two), (dict(id='S2'), two)], [], dict(s.CFG, pilot_close_wait_min=1), strict=True)
    assert len(step.call_args_list) == 2 and not step.call_args_list[-1].kwargs['final']
print('an early result binds its ballots and leaves other winners time to be examined')
# An unfinished look cannot take the place of the strict comparison after a win.
write(state, retry)
winner = pilots.close_begin(run, sid, home / 'work/out', shot, [], s.CFG, task=s.code_task, strict=True)
assert winner['probe'] == 'pilot_probe_S1fix' and len(asked) == 3
print('a busy node defers the probe, a retry has new tasks, only a completed look on the winner is reused')

before = dict(rules={'dof_ok': False, 'time_ok': True}, rules_failed=['dof_ok'], visible=dict(pieces_ge_64px=20))
after = dict(before)
with patch.object(evidence, 'lock', return_value=({}, after)):
    check = lambda: repairs.check(sid, one, dict(check=before), None)
    assert check() is None
    after['visible'] = dict(pieces_ge_64px=17)
    assert 'fewer things' in check()
    after['rules'] = dict(before['rules'], time_ok=False)
    assert 'time_ok' in check()

# No answer by the start of the reel allowance. Proceed to the ordinary full proof.
q = SimpleNamespace(farm=run / 'body', workers=run / 'workers')
c = SimpleNamespace(q=q, end=time.time() + 100)
write(q.farm / 'review', dict(latest=time.time() - 1, seconds=60, question='q'))
lockqueue.Controller.review(c)
assert not (q.farm / 'waiting').exists()
write(q.farm / 'review', dict(latest=c.end, seconds=60, question='q'))
for question, refusal, error in [('wrong', '', 'another repair'), ('q', 'worse', 'refused'), ('q', '', '')]:
    write(q.workers / 'review.json', dict(question=question, refused=refusal))
    try:
        lockqueue.Controller.review(c)
    except ValueError as exc:
        assert error and error in str(exc)
    else:
        assert not error
print('flow_review ok')
