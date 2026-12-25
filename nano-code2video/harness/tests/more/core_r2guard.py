# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The round-2 guard, replayed on every round-2 version of every archived scene.

tests/data/r2guard.json holds, for the 35 archived scenes that have a shot stage (several films and the
plumbing runs), what the id pass saw of each round-2 package before and after, shot by shot, and what was decided
then (tests/data/r2guard_extract.py made it). The guard must
- give the archived decisions again when it is set to the old rule and both rounds have a view of every shot;
- with its default rule, refuse no version that was accepted, and refuse only where both witnesses (pieces and share
  of the frames) fell over the shots that both rounds show;
- still refuse a package that was emptied."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *

data = json.loads((tree / 'tests/data/r2guard.json').read_text())
s = module()
rows = [(name, sc, row) for name, sc in data.items() for row in sc['rows']]
assert len(data) >= 30 and len(rows) >= 300 and len({name.split('/')[0] for name in data}) >= 5, 'the archive fixture is too small'


def views(row, side):
    return {sid: dict(packages={row['pid']: dict(pieces_ge_64px=v[0], pixel_share=v[1])}) for sid, v in row[side].items()}


def decide(sc, row, mode):
    s.CFG.update(r2_keep=sc['r2_keep'], r2_guard=mode)
    return s.seen_less(views(row, 'before'), views(row, 'after'), row['pid'])


kept = refused = partial = count_only = both = 0
for name, sc, row in rows:
    whole = set(row['after']) == set(row['before'])
    old, ev_old = decide(sc, row, 'pieces')
    new, ev = decide(sc, row, 'both')
    assert ev['shots'] == [x for x in row['before'] if x in row['after']] and ev == ev_old
    if whole:                                       # the old rule on complete views: the archive, row for row
        assert (ev['pieces'], ev['pieces_before']) == (row['pieces'], row['pieces_before'] or 0), (name, row['pid'])
        assert old == (not row['usable']), (name, row['pid'], ev)
    assert new == (ev['fell'] == ['pieces', 'share']), (name, row['pid'], ev)
    assert not (new and not old), 'the default rule refused what the count alone lets through'
    if row['usable']:
        kept += 1
        assert not new, ('an accepted version is refused now', name, row['pid'], ev)
    else:
        refused += 1
        partial += not whole
        count_only += whole and ev['fell'] == ['pieces']
        both += new
        assert whole or not old, ('judged on the shots both rounds show, nothing fell', name, row['pid'], ev)
assert not decide(data[rows[0][0]], rows[0][2], 'off')[0]
print('archive: %d scenes, %d round-2 versions; %d accepted then and now; %d refused then: %d only because the round-2 set '
      'lacked the view of a shot, %d on the count alone while the share of the frames held, %d by both witnesses'
      % (len(data), len(rows), kept, refused, partial, count_only, both))
assert kept and refused and refused == partial + count_only + both

# what the guard is for: a package that was emptied is refused by either rule; one that was joined or grew only by the count
sc = dict(r2_keep=.8)
def case(before, after):
    return dict(pid='X', before={'S1': before, 'S2': [0, 0.0]}, after={'S1': after, 'S2': [0, 0.0]})
emptied, joined, grown, shrunk = case([100, .05], [10, .004]), case([100, .05], [40, .05]), case([100, .05], [70, .09]), case([100, .05], [100, .01])
assert decide(sc, emptied, 'both')[0] and decide(sc, emptied, 'pieces')[0] and not decide(sc, emptied, 'off')[0]
assert not decide(sc, joined, 'both')[0] and decide(sc, joined, 'pieces')[0] and decide(sc, joined, 'both')[1]['fell'] == ['pieces']
assert not decide(sc, grown, 'both')[0] and not decide(sc, shrunk, 'both')[0] and decide(sc, shrunk, 'both')[1]['fell'] == ['share']
assert not decide(dict(r2_keep=.05), emptied, 'both')[0], 'r2_keep is not honoured'
gone = dict(pid='X', before={'S1': [50, .02], 'S2': [50, .02]}, after={'S1': [50, .02]})
assert not decide(sc, gone, 'both')[0] and not decide(sc, gone, 'pieces')[0] and decide(sc, gone, 'both')[1]['shots'] == ['S1']
# the words a round-2 session is given follow the rule
for mode, word in (('both', 'both the number'), ('pieces', 'fewer pieces'), ('off', '')):
    s.CFG['r2_guard'] = mode
    assert word in s.r2_rule() and bool(s.r2_rule()) == (mode != 'off')
