# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The comparison of a revised film with the delivered one as two contact sheets (revfilm.check_film) says what it
looked at, and a comparison that nobody saw is no vote. A delivered film of four scenes; one shot is revised (the
flame of a stove) and a sequence of two bars goes in.

1. The sheets differ and three judges answer: the votes are what they were, the record carries the coverage (which
   of the changed shots stand on the sheet, how many seats saw two pictures), and the change list is the text it
   was, because every changed shot is on the sheet.
2. The two sheets are the same picture, so no judge is asked (lib.judged gives such a seat "tie" on every
   question): that used to be written as "0 for the new cut, 0 for the delivered film, 3 see no difference". Now
   no tie is counted, the coverage of the seats is `not observed`, and the change list says so.
3. Without a film: a changed shot of twenty frames that falls between two moments of the sheet is named as not
   compared (partial), and a cut without a changed shot has nothing left out.

    python3 cover_film.py TREE
"""
from _revfilm import *
import revfilm

shots = ((96, 48), (96, 96), (48, 96), (48, 48, 48))
cut = delivered_film(shots, new_form=True)
plan = [dict(scenes=[dict(scene='B', notes={'S1': dict(note='The flame of the stove is a flat orange cone: give it a core and a flicker.', kind='flame', stage='fix')})],
             inserts=[dict(file='insert_1.md', title='The route', after=4, bars=2, says='the route of 400 km')], keep='The framing.')]
song = root / 'song.wav'
clicks(song, 120.0, 30.0)
f, asked = revision(names=('rA', 'rB', 'rC', 'rD', 'rX'), cfg=dict(graphic=True, revise_grow=2, music=str(song), revise_checks=4), plan=plan, inserts={'insert_1.md': SEQ_TEXT})
f.KIT = root / 'no_kit'
f.REV.adopt()
write(run / 'stage/0-music.json', f.REV.music())
show = f.REV.show()
write(run / 'stage/1-show.json', show)
sc, reg = run_scenes(f, show, revised={'rB': ['S1']}, graphic={'rX': [96]})
ed = f.REV.edit(show, sc)
write(run / 'stage/3-edit.json', ed)
res, by = f.make_cut(show, sc, ed)
f.check_cut(show, res['parts'])

say = lambda who: dict(made_later=who, colour_agrees='yes', grain_agrees='yes', blur_agrees='yes', reason='as seen')
recut = {'recut_0': dict(better_film='L', clearer='L', holds_together='tie', reason='the flame'),
         'recut_1': dict(better_film='L', clearer='R', holds_together='tie', reason='the same film'),
         'recut_2': dict(better_film='tie', clearer='L', holds_together='R', reason='hard to say')}
same = dict(better_film='tie', clearer='tie', holds_together='tie', reason='identical pictures, not sent to a judge: mean difference 0.000 of 255, largest 0',
            identical=True, measure=dict(mean=0.0, peak=0, share=0.0))
f.judge = lambda name, prompt, pics, schema, **kw: None

# ---- 1. the sheets differ, three judges answer
f.judged = lambda rows, **kw: {r[0]: recut.get(r[0], say('cannot tell')) for r in rows}
out = f.REV.deliver(show, sc, res)
assert out['ok'], out
vote = f.read_json(run / 'film' / 'revision.json')['checks']['against_delivered']
assert vote['votes']['better_film'] == dict(revised=1, delivered=1, tie=1) and vote['answered'] == 3, vote
cov = vote.get('coverage')
assert cov and cov['moments'] == 16 and cov['changed'] == dict(looked=2, of=2, status='complete') and cov['moments_on_changed'] == 5, cov
assert cov['seats'] == dict(looked=3, of=3, status='complete') and cov['same_picture'] == 0, cov
text = (run / 'film' / 'REVISION.md').read_text()
assert 'the better film: 1 for the new cut, 1 for the delivered film, 1 see no difference' in text and 'contact sheets show' not in text, text
later = f.read_json(run / 'film' / 'revision.json')['checks']['made_later']
assert later['coverage'] == dict(looked=1, of=1, status='complete') and 'revised shots the cut plays' not in text, later['coverage']

# ---- 2. the two sheets are the same picture: nobody was asked, and that is no vote of "no difference"
f.judged = lambda rows, **kw: {r[0]: same if r[0].startswith('recut_') else say('cannot tell') for r in rows}
out = f.REV.deliver(show, sc, res)
vote = f.read_json(run / 'film' / 'revision.json')['checks']['against_delivered']
assert all(v == dict(revised=0, delivered=0, tie=0) for v in vote['votes'].values()), vote['votes']
assert vote['coverage']['seats'] == dict(looked=0, of=3, status='not observed', why='the two sheets are the same picture') and vote['coverage']['same_picture'] == 3, vote['coverage']
text = (run / 'film' / 'REVISION.md').read_text()
assert 'see no difference' not in text and 'The new cut against the delivered film: not observed.' in text and 'no judge was asked' in text, text

# ---- 3. the coverage alone: a short changed shot between two moments of the sheet
parts = [dict(clip='A.S1', **{'from': 1, 'to': 300}), dict(clip='A.S2', **{'from': 1, 'to': 20}), dict(clip='B.S1', **{'from': 1, 'to': 400}), dict(clip='N.S1', **{'from': 1, 'to': 240})]
was = {'A.S1': {}, 'A.S2': {}, 'B.S1': {}}
rows = [dict(name='recut_%d' % j, answer=recut['recut_%d' % j]) for j in range(3)]
shown = ['A.S1'] * 5 + ['B.S1'] * 7 + ['N.S1'] * 4                      # sixteen moments; the twenty frames of A.S2 fall between two of them
c = revfilm.film_cover([dict(clip='A.S2', revised=True), dict(clip='B.S1', revised=False)], parts, was, shown, rows)
assert c['changed'] == dict(looked=1, of=2, status='partial') and c['moments_on_changed'] == 4 and c['seats']['status'] == 'complete', c
assert revfilm.film_cover_says(c) == 'The two contact sheets show 1 of the 2 changed shots of the new cut (on 4 of their 16 moments): the answers above say nothing about the others.'
c = revfilm.film_cover([dict(clip='B.S1', revised=False)], parts[:3], was, ['A.S1'] * 8 + ['B.S1'] * 8, rows)
assert c['changed'] == dict(looked=0, of=0, status='complete'), c      # nothing changed in the pictures (a cut or the music alone): nothing left out
# the check of "which was made later": a revised shot with another revised shot beside it stands in no trio, and the list says so
rec = f.read_json(run / 'film' / 'revision.json')
rec['checks']['made_later']['coverage'] = dict(looked=1, of=3, status='partial')
assert 'That is 1 of the 3 revised shots the cut plays' in revfilm.readable(rec) and 'That is 1 of' not in text
print('cover_film: a film comparison of two sheets that are the same picture is "not observed" and counts no tie; a changed shot that is on no moment is named')
