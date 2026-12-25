# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A clock that runs backwards in the finished film, as it happened: every scene was made by its own team, each
shot showed the clock at the value its story had reached, and the editor moved a later shot in front of an
earlier one. Nothing knew what the shots read, so the cut was taken and the film was delivered with the clock
jumping back.

Here: two scenes of two shots, a wall clock in every shot (the contracts register what each reads, the film
declares the run), and a stand-in editor whose first cut opens with a shot of the second scene. The film must
refuse that cut with a reason that names both shots and both values, ask a second editor, who is told why, and
deliver a film in which the clock only goes forward. On the tree before this (0aba9d2) the first cut is taken:
the first assertion fails there."""
from _editsafe import *

rd = lambda a, b: dict(run='wall clock', shows='0:00:%02d' % a, **{'from': float(a), 'to': float(b)})
seen = []
f, show, sc = film_run([[48, 36], [36, 48]], cfg=dict(editor=True, cut_judges=0, plan_review='off', timeline_runs=True))
f.log = lambda *a: None
back = dict(clips=[part('B.S1', 1, 36), part('A.S1', 1, 48), part('A.S2', 1, 36), part('B.S2', 1, 48)], note='the second room first')
forward = dict(clips=[part('A.S1', 3, 48), part('A.S2', 1, 36), part('B.S1', 1, 36), part('B.S2', 1, 40)], note='in the order of the story')
stand_in(f, [back, forward], seen)
write(f.SHARED / 'timeline.json', dict(moments=[], intervals=[], runs=[dict(name='wall clock', order='up', unit='s', what='the clock over the door', slack=0.0)]))
for n, values in (('A', [(0, 2), (2, 3.5)]), ('B', [(10, 11.5), (11.5, 13.5)])):      # what the leads registered, as the scenes hand it on
    con = lib.read_json(root / n / 'hand' / 'contracts.json')
    for s, v in zip(con['shots'], values):
        s['readings'] = [rd(*v)]
    write(root / n / 'hand' / 'contracts.json', con)

assert f.main() == 0, reason()
cut = lib.read_json(run / 'stage' / '3-cut.json')
played = [(p['clip'], p['from'], p['to']) for p in cut['parts']]
assert len(seen) == 2 and played[0][0] == 'A.S1', 'the film was delivered with the clock running back: %s (%d editor session(s))' % (played, len(seen))
assert played == [('A.S1', 3, 48), ('A.S2', 1, 36), ('B.S1', 1, 36), ('B.S2', 1, 40)] and cut['cut_by'] == 'editor', played
ed = lib.read_json(run / 'stage' / '3-edit.json')
assert [t['valid'] for t in ed['tries']] == [False, True], ed['tries']
why = ed['tries'][0]['notes']
assert why == ('the cut plays a reading backwards: "wall clock" runs back: `A.S1` reads 0 s ("0:00:00") at its frame 1 and plays after `B.S1`, which had '
               'reached 11.5 s at its frame 36; in the plan `A.S1` comes before `B.S1`: a later reading may not play before an earlier one'), why
assert 'A cut before yours was refused' in seen[1]['text'] and 'reached 11.5 s at its frame 36' in seen[1]['text'] and 'A cut before yours' not in seen[0]['text']
assert all('no such thing may go back in the film' in x['text'] for x in seen)
assert ed['readings']['ok'] and ed['readings']['runs'] == [dict(name='wall clock', scene=None, order='up', shots=['A.S1', 'A.S2', 'B.S1', 'B.S2'])], ed['readings']
print('ok: refused "%s", then delivered %s' % (why[:60], [p[0] for p in played]))
