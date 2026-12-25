# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A close look at an element that its judges could not see is `not observed`, not a pass and not a rejection
(pilots.outcome, looked.void). The element is a glass vase on a window sill; the card is the general one.

The card tells a judge to answer "cannot tell" on a line the pictures do not show, and the schema makes him say
"pass" or "fail" overall all the same. Six judges who could tell nothing on any line used to be counted by that
forced word: six passes made the element "examined" and passed (and closure.regression read six passes from it),
and four "fail" among them made a finding the fix had to address, about a picture that did not show the thing.
Now such an answer is `unseen` on the record and counts for neither side; an element with only such answers is
`not observed`, raises nothing, gives closure.seats no seats, and the ledger names it as not verified with the
reason. A judge who could tell on one line counts as before, and a record without such an answer is what it was.
No session, no Blender.

    python3 cover_close.py TREE
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

import closure  # noqa: E402
import pilots  # noqa: E402

ids = [i['id'] for i in pilots.cards()['other']['items']]
fams = ['codex', 'claude']
names = {f: ['close_S1a_pvase_%s%d' % (f, j) for j in range(3)] for f in fams}
e = dict(k='pvase', kind='other', named='other', what='a glass vase on the window sill', source='share', share=.08, frame=48,
         judges=[dict(name=n, family=f) for f in fams for n in names[f]])


def answer(accept, verdicts, reason='none'):
    verdicts = [verdicts] * len(ids) if isinstance(verdicts, str) else verdicts
    return dict(accept=accept, reason=reason, checks=[dict(id=i, verdict=v, note='none' if v != 'fail' else 'the rim is doubled') for i, v in zip(ids, verdicts)])


def look(*answers):
    return pilots.outcome(e, {n: a for n, a in zip(names['codex'] + names['claude'], answers) if a}, fams)


blind_pass, blind_fail = answer('pass', 'cannot tell'), answer('fail', 'cannot tell', 'the vase is not in the crop')
saw_pass, saw_fail = answer('pass', 'pass'), answer('fail', ['pass', 'fail'] + ['cannot tell'] * (len(ids) - 2), 'the rim is doubled')

# ---- six judges, none of whom could tell on any line; their forced overall word is "pass"
r = look(*[blind_pass] * 6)
assert r['status'] == 'not observed' and r['level'] == 'none' and closure.seats(r) is None, (r['status'], r['level'], closure.seats(r))
assert r['votes']['codex'] == dict(asked=3, answered=0, fail=0, majority_fail=False, reasons=[], unseen=3), r['votes']
assert all(it['cannot_tell'] == 6 and it['fail'] == 0 for it in r['items'].values())
# ---- the same six, four of them with "fail" as the forced word: no finding about a picture that does not show the thing
r = look(blind_fail, blind_fail, blind_pass, blind_fail, blind_fail, blind_pass)
assert r['status'] == 'not observed' and r['level'] == 'none' and r['findings'] == [], (r['status'], r['level'], r['findings'])
# ---- judges who saw it count as they did; the one who did not is beside them
r = look(saw_pass, saw_pass, blind_fail, saw_fail, saw_fail, saw_fail)
assert r['status'] == 'examined' and r['level'] == 'advise' and closure.seats(r) == (2, 3), (r['status'], r['level'], closure.seats(r))
assert (r['votes']['codex']['answered'], r['votes']['codex']['unseen'], r['votes']['codex']['fail']) == (2, 1, 0) and 'unseen' not in r['votes']['claude']
r = look(saw_fail, saw_fail, blind_pass, saw_fail, saw_fail, saw_fail)
assert r['level'] == 'address', r['level']
# ---- nobody answered, and a look where everybody saw it: the records of before
r = look()
assert r['status'] == 'not examined' and r['votes']['codex'] == dict(asked=3, answered=0, fail=0, majority_fail=False, reasons=[])
r = look(*[saw_pass] * 6)
assert r['status'] == 'examined' and r['votes']['claude'] == dict(asked=3, answered=3, fail=0, majority_fail=False, reasons=[]) and closure.seats(r) == (6, 0)
# a judge who gives no lines at all gave an overall answer only: it is taken as it was
r = look(*[dict(accept='pass', reason='none', checks=[])] * 6)
assert r['status'] == 'examined' and closure.seats(r) == (6, 0)

# ---- the ledger: the element nobody could see is a thing that was not verified, with its reason
write(run / 'pilots.json', dict(looks=dict(S1a=dict(shot='S1', close=dict(pvase=look(*[blind_pass] * 6)))), chosen=dict(S1='S1a')))
gaps = closure.gaps(run, 'S1', 'S1a')
assert list(gaps) == ['unverified:S1:close_pvase'] and 'could tell nothing of it from the picture' in gaps['unverified:S1:close_pvase']['why'], gaps
print('cover_close: six judges who could tell nothing on any line are "not observed": no pass, no finding, and the ledger says the element was not verified')
