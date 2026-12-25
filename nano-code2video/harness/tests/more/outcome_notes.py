# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A package critic and a shot checker see the same problem. Both pass on the evidence and the desired result."""
from _revise import root, rj, scene, SMALL

run = root('outcomes') / 'team'
rc, out = scene(run, dict(SMALL, fable=True, outcome_notes=True, pilots='off', plan_review='off', look_pass=False))
assert not rc and (run / 'stage/7-film.json').is_file(), out[-3000:]
print(run)
notes = (run / 'notes/AA.md').read_text()
assert 'gap below the box at left' in notes and 'the box sits on the shelf' in notes
assert 'Do, in this order:' not in notes
for sid in ('S1', 'S2'):
    shot = rj(run / 'stage/4-shots.json')['shots'][sid]
    win = shot['winner']
    ck = (run / 's' / ('ck_' + win) / 'PROMPT.md').read_text()
    crit = (run / 's' / ('crit_' + sid) / 'PROMPT.md').read_text()
    assert 'The strip shows frames' in ck and 'no_large_empty_area' not in ck and 'unseen' in ck
    assert 'last film' not in crit and 'must carry a number' not in crit and 'one corresponding outcome' in crit
    review = (run / 's' / (sid + 'fix') / 'inputs/REVIEW.md').read_text()
    assert '- structure_holds' in review and '- action_reads' not in review
    assert 'middle frame at left' in review and 'the upper box rests on the lower one' in review
    assert 'things move' in review and 'aim for 10' not in review and 'Suggested change' not in review
    fix = (run / 's' / (sid + 'fix') / 'PROMPT.md').read_text()
    assert 'Check at the same place and time' in fix and 'suggested changes' not in fix
    print(sid, 'critic and checklist passed the observed gap to the two authors. Unseen motion gave no fault.')
