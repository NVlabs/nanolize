# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A run the film declares and no shot registers is said to be unread, where the edit is recorded and to the editor.

A cut is checked for readings that run back only between shots that register what they read. A film can declare
a run (the showrunner was asked to) of which no team registered a reading: then the check of the cut passes
without having looked at it, as it happened to a film whose clock went back on a cut "while every registered
moment passed". The check cannot know which shots show the thing. It can say that it did not look.

Here: a darts match in two rooms (two scenes of two shots; the subject says nothing to the program). The film
declares three runs: the score (up; both scenes register it), the candle on the bar (down; nobody registers it)
and the ceiling fan (free: its order is not checked anyway).
  1. The record of the edit names the candle under `unread` and still says where the score stands; the notes of
     the edit's own check say that the cut was not checked for it; the editor's list of shots names it, and says
     that only the pictures tell. The fan is not named.
  2. With no reading registered at all the record of the edit is there for the unread runs alone, and the
     editor's list has the section for them.
  3. A film whose every declared run is read has no `unread`, and its list of shots no such sentence.
On the tree before this the first assertion fails: nothing is said."""
from _editsafe import *

rd = lambda run, a, b: dict(run=run, **{'from': float(a), 'to': float(b)})
f, show, sc = film_run([[48, 36], [36, 48]], cfg=dict(editor=True, timeline_runs=True, plan_review='off', cut_judges=0))
es = f.editsafe
f.log = lambda *a: None
runs = [dict(name='score', order='up', unit='points', what='the chalk board beside the dartboard', slack=0.0),
        dict(name='candle', order='down', unit='cm', what='the candle on the bar', slack=0.0),
        dict(name='fan', order='any', unit='', what='the ceiling fan', slack=0.0)]
write(f.SHARED / 'timeline.json', dict(moments=[], intervals=[], runs=runs))
assert es.film_runs(f.CFG, f.SHARED) == runs
in_order = [part('A.S1', 1, 48), part('A.S2', 1, 36), part('B.S1', 1, 36), part('B.S2', 1, 48)]


def register(values):
    """What the leads registered: values[scene] = one (from, to) of the score for each shot, or None for none."""
    for n in ('A', 'B'):
        con = lib.read_json(root / n / 'hand' / 'contracts.json')
        for s, v in zip(con['shots'], values[n]):
            s.pop('readings', None)
            if v:
                s['readings'] = [rd('score', *v)]
        con['runs'] = runs
        write(root / n / 'hand' / 'contracts.json', con)


def edit(k):
    """The edit made again by a stand-in editor, as session edit<k>: (the record, the editor's list of shots, the prompt)."""
    seen = []
    stand_in(f, [dict(clips=in_order, note='in order')], seen)
    real = f.new_session
    f.new_session = lambda name, *a, **kw: real('%s_%d' % (name, k), *a, **kw)
    res = f.stage_edit(show, sc)
    json.dumps(res)
    return res, (run / 'edit' / 'CLIPS.md').read_text(), seen[0]['text']


# ---- 1. one declared run is read, one is not
register(dict(A=[(0, 40), (40, 100)], B=[(100, 180), (180, 301)]))
clips = f.clips_of(show, sc)
res, listed, text = edit(1)
got = res.get('readings') or {}
assert got.get('unread') == ['candle'], 'the record of the edit does not say which declared run nobody read: %s' % sorted(got)
assert es.unread(clips, runs) == ['candle'], es.unread(clips, runs)
assert res['ok'] and got['ok'] and [(r['name'], r['shots']) for r in got['runs']] == [('score', ['A.S1', 'A.S2', 'B.S1', 'B.S2'])], got
said = [n for n in res['tries'][0]['notes'] if n.startswith('readings:')]
assert said == ['readings: the film declares "candle" and no shot registers what it reads: this cut is not checked for it'], res['tries'][0]['notes']
assert '| score: the chalk board beside the dartboard | up only, through the whole film | `A.S1` |' in listed
assert 'The film also declares `candle`, and no shot says what it reads there' in listed and 'read it off the frames' in listed and '`fan`' not in listed, listed
assert '@' not in listed.replace('@ ', '') and 'no such thing may go back in the film' in text
# a cut that plays the score backwards is refused as before, whatever is unread
assert es.cut_runs([in_order[2], in_order[0]], clips, f.CFG, f.SHARED) and not es.cut_runs(in_order, clips, f.CFG, f.SHARED)

# ---- 2. no shot registers anything: the record is there for the unread runs, and the editor is told
register(dict(A=[None, None], B=[None, None]))
res, listed, text = edit(2)
assert res['ok'] and res['readings'] == dict(ok=True, runs=[], declared=runs, planned=[], unread=['score', 'candle']), res.get('readings')
assert listed.count('## Readings that run') == 1 and 'The film also declares `score`, `candle`, and no shot says' in listed, listed
assert len([n for n in res['tries'][0]['notes'] if n.startswith('readings:')]) == 2
es.verify_runs(dict(runs=dict(declared=runs)), res, f.CFG, f.SHARED)       # the record holds the declaration it was made under, as any other

# ---- 3. every declared run is read: nothing is added
write(f.SHARED / 'timeline.json', dict(moments=[], intervals=[], runs=runs[:1] + runs[2:]))
register(dict(A=[(0, 40), (40, 100)], B=[(100, 180), (180, 301)]))
res, listed, text = edit(3)
assert res['ok'] and 'unread' not in res['readings'] and sorted(res['readings']) == ['declared', 'ok', 'planned', 'runs'], res['readings']
assert 'The film also declares' not in listed and not [n for n in res['tries'][0]['notes'] if n.startswith('readings:')]
print('ok: a declared run that no shot reads is named in the record of the edit, in its notes and for the editor')
