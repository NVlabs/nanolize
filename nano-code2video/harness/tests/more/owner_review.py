# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Find the cause of a loose thread and a jam in a loom. Two witnesses must be distinct."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import closure  # noqa: E402
import owner  # noqa: E402
import owner_review as review  # noqa: E402
from owner_stage import Owner  # noqa: E402

known = {'WO', 'TH', 'FRAME'}
for choice, answer in [('package:TH', 'package:TH'), ('package:WO+TH', 'package:TH+WO'), ('pixels', 'package:TH'),
                       ('simulation', 'simulation'), ('shared', 'shared'), ('plan', 'plan'), ('shot', 'shot')]:
    assert review.destination(choice, known, {'WO': 49, 'TH': 50}) == answer
for choice, pixels in [('pixels', {}), ('pixels', {'TH': 50, 'WO': 50}), ('pixels', {'other': 200, 'TH': 52}),
                       ('package:TH+TH', {}), ('package:TH+WO+FRAME', {}), ('package:TH+XY', {}), ('package:../TH', {})]:
    try:
        review.destination(choice, known, pixels)
    except ValueError:
        continue
    raise AssertionError(choice)

with tempfile.TemporaryDirectory() as tmp:
    run = Path(tmp)
    (run / 'hand').mkdir()
    (run / 'hand/regions.json').write_text(json.dumps([dict(id=k) for k in sorted(known)]))
    (run / 'config.json').write_text('{"owner_rounds": 1}')
    assert closure.mode(dict(owner_rounds=1)) == 'report'
    assert closure.mode(dict(owner_rounds=1, closure='act')) == 'act'
    assert closure.mode(dict(owner_rounds=1, adopt='other')) == 'off'
    it = closure.add(run, 'targets', 'S1', '0', 'bare hook', part='TH_red')
    assert it['owner'] == 'package:TH'
    explicit = closure.add(run, 'operator', 'S1', 'thread', 'pull taut', owner='package:TH+WO', severity='critical')
    assert closure.add(run, 'review', 'S1', 'motion1', 'jammed shuttle')['owner'] == 'simulation'
    assert closure.add(run, 'operator', None, '0', 'wrong cut')['owner'] == 'plan'
    closure.settle(run, it['id'], 'left', 'check', 'late')
    assert closure.summary(run, {})['left'][0]['owner'] == 'package:TH'
    seat = ('ownerroute_S1', 'codex')
    row = dict(owner='shot', why='framing', severity='minor', question='Does it catch?', view='none',
               element='thread', method='layers', render='yes')
    p = review.point(run, explicit, 1, dict(name='S1a'), known, seat, row)
    assert p['owner'] == explicit['owner'] and p['blocked'] and p['severity'] == 'critical'
    p = review.point(run, it, 2, dict(name='S1a'), known, seat, None)
    assert p['owner'] == 'package:TH' and p['blocked']

    # The same flag can be raised on a later version while the author is working.
    stage = Owner(dict(RUN=run, CFG=dict(owner_rounds=1), SET=run / 'set'))
    stage.points = [p]
    newer = closure.add(run, 'targets', 'S1', '0', 'two bare hooks', part='WO_hook', version='S1b')
    stage.record([], set(), [])
    assert newer in closure.open_items(run, 'S1') and newer['owner'] == 'package:WO'

a = dict(row, id='thread', owner='package:TH', shot='S1', seats=[dict(name='ck_S1a')])
b = dict(a, id='thread2')
assert not review.escalation([a, b], [])
b.update(element=' THREAD ', seats=[dict(name='ckf_S1a')])
assert 'wear' in review.escalation([a, b], [])['thread']
b.update(element='unknown')
assert not review.escalation([a, b], [])
t = dict(round=1, checks=dict(thread=dict(votes=[dict(seat='ck_S1a', answer=dict(render='yes'))])))
assert 'real.md 4' in review.escalation([a], [t])['thread']

points = [dict(n=i, owner='package:' + ids, severity='major') for i, ids in enumerate(('WO', 'FRAME', 'TH+WO', 'TH+FRAME'))]
points += [dict(n=4, owner='package:WO', severity='critical'), dict(n=5, owner='package:FRAME', severity='minor')]
(ids, group), = owner.orders(points, 'major')
assert ids == sorted(known) and [p['n'] for p in group] == [4, 0, 1, 2, 3]
print('owner_review assigned parts, pairs and pinned motion, refused ambiguous crops, counted distinct render calls')
