# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Partial or malformed evidence must not manufacture a clean version. Use the scheduler's own parser."""
from copy import deepcopy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import root, run  # noqa: E402
import compose_report as report

pair = ['ARM_jaw', 'JIG_work']
rule = dict(id='grip', shot='S', window=[1, 5], kind='slide', a=pair[0], b=pair[1], move_by=[['ARM'], []],
            gap_mm=0., depth_mm=0., slide_mm=2., source='rigid faces')
block = dict(relations=[rule])
old = [dict(frame=f, pair=pair, baseline_mm=0.) for f in range(1, 6)]


def sample(lo, hi):
    rows = []
    for frame in range(lo, hi + 1):
        reading = dict(pair=pair, id='grip', failed=[], moved={}, depth_mm=0., gap_mm=0., slide_mm=0., epsilon_mm=0.)
        rows.append(dict(frame=frame, objects=2, changed=0, before_objects=2, bounds=1, measured=1,
                         before_measured=0, relations=[reading], crossings=[], unobserved=[]))
    return dict(shot='S', first=lo, last=hi, rows=rows, changed={},
                fingerprints={name: dict(geometry='1'*64, animation='2'*64) for name in pair})


def parsed(part):
    return report.valid(deepcopy(part), 'S', part['first'], part['last'], block)


def combined(*parts):
    return report.combine('S', 5, block, 'motion', [parsed(s) for s in parts], {'ARM', 'JIG'}, old)


a, b = sample(1, 2), sample(3, 5)
clean = combined(a, b)
assert not clean['findings'] and not clean['active']
carry = deepcopy(b)
carry['rows'][0]['crossings'] = [dict(kind='new_crossing', pair=pair, depth_mm=2, before_mm=2, epsilon_mm=0.,
                                      worsened=False, baseline_mm=0., deeper_mm=1.)]
kept = combined(a, carry)
assert {x['kind'] for x in kept['findings']} == {'new_crossing', 'deeper_crossing'}
assert kept['active'] == [dict(frame=3, pair=pair, baseline_mm=0., deeper_mm=1.)]
bad = combined(a)
assert bad['coverage']['frames'] == [[1, 2]] and bad['active'] == old[2:]
assert all(r['kind'] == 'unobserved' and r['frames'] == [3, 5] for r in bad['findings'])
for k, v in (('pair', ['X', 'Y']), ('id', 'other'), ('slide_mm', None), ('gap_mm', float('inf'))):
    wrong = deepcopy(a)
    wrong['rows'][0]['relations'][0][k] = v
    try:
        parsed(wrong)
        raise AssertionError(k)
    except (TypeError, ValueError, KeyError):
        pass
b['rows'][1]['relations'].clear()
a['rows'][0]['unobserved'].append(dict(pair=pair, id='grip', why='bad vertex', only='slide'))
a['rows'][0]['relations'][0].update(failed=['lost_contact'], gap_mm=3, moved={pair[0]: 4})
b['rows'][2]['unobserved'].append(dict(pair=pair, id='grip', why='missing part'))
b['rows'][2]['relations'].clear()
bad = combined(a, b)
rows = {m['kind']: m for m in bad['findings']}
assert bad['coverage']['relations'] == {'grip': 2}
assert rows['unobserved']['intervals'] == [[1, 1], [4, 5]]
assert rows['moved']['owner'] == 'ARM' and rows['lost_contact']['amount'] == 3
assert rows['moved']['amount'] == 4 and rows['moved']['unit'] == 'mm'
for editors in (['ARM'], ['JIG']):
    trial = report.combine('S', 5, block, 'round2', [parsed(a), parsed(b)], {'ARM', 'JIG'}, editors=editors)
    assert any(it['kind'] == 'moved' for it in trial['findings']) == ('ARM' not in editors)
assert bad['active'] == old[-1:]
assert json.loads(json.dumps(bad)) == bad
print('Missing shard, wrong relation, bad slip, exact coverage, move rights, gap and unresolved crossing.')

# Session failures have one syntax, including explicit whole-shot and whole-cut reports.
import closure
note = root / 'LIMITS.md'
note.write_text('LIMIT missed S 2-3 The spring breaks loose.\nLIMIT dropped * * The spring is absent.\n'
                'LIMIT missed S 1-6 Outside.\nLIMIT wrong * 1-1 No shot.\nsomething else\n')
rows = report.limits(note, 'ARM', {'S': 5})
assert [r['kind'] for r in rows] == ['missed', 'dropped', 'unobserved', 'unobserved', 'unobserved']
assert rows[0]['frames'] == [2, 3] and rows[1]['shot'] is None
bad_file = root / 'bad'
bad_file.symlink_to(note)
assert report.limits(bad_file, 'ARM', {'S': 5})[0]['kind'] == 'unobserved'
report.publish(run, 'session', 'ARM', rows * 2)
first = closure.items(run)
assert len(first) == len(rows) and first[0]['owner'] == 'ARM'
closure.settle(run, first[0]['id'], 'explained', 'reader', 'The pin catches it.')
settled = closure.items(run)
report.publish(run, 'session', 'ARM', rows)
assert settled == closure.items(run)
assert report.warnings(dict(warnings={}, warning_count=1), 'S')[0]['kind'] == 'unobserved'
