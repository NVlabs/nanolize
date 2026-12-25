# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Everybody who works on a revision or judges it reads the same words: the client's, the director's and the guide's.

The film shows a potter at the wheel. Its guide forbids words on the picture in its first lines and says how the light
ends in its last ones; the client now asks for the names of the steps on the picture. As it was, the scenes, the
designers and the judges of the film got the delivered guide alone (the judges its first 900 characters): what the
client had just ordered was forbidden to them, and the light at the end was known to the teams and not to the judges.
Checked: the director gets the delivered guide; the scenes, a sequence, the judges of the cuts between scenes and those
who compare the two cuts get one text, with the client's words first, what stays under them, the whole guide after
them and the order they hold in; and what the plan says at a length that is not taken is named, not dropped silently."""
from _revfilm import *
import revfilm

cut = delivered_film(((48, 48), (48,), (48,)))
GUIDE = '# The potter\n\nNo words are laid on the picture, anywhere.\n\n' + '\n'.join(
    '- The %s is %d cm high, of red clay, and stands at the left of the wheel.' % (thing, 12 + 3 * k) for k, thing in enumerate(
        ('water jar', 'sponge bowl', 'tall vase', 'cup', 'plate rack', 'lamp', 'stool', 'kiln door', 'glaze pot', 'brush jar', 'towel hook', 'clay block', 'wire cutter'))) \
    + '\n\nThe light ends blue: the last scene plays after the lamp is out.\n'
(FILM / 'shared' / 'BIBLE.md').write_text(GUIDE)
assert len(GUIDE) > 1000 and 'ends blue' not in ' '.join(GUIDE.split())[:900]
ASK = 'We want the name of each step on the picture while the hands do it. The clay in the first shot looks dry: it must be wet.'
long = 'The clay on the wheel is dry and grey: wet it, with a film of slip that shines where the fingers press. ' * 60 + 'The hands stay as they are.'
wet = 'The clay on the wheel is dry: wet it. ' + 'The slip gathers at the base and runs over the fingers. ' * 35 + 'If it cannot be wet everywhere, leave the rim as it was.'
plan = dict(scenes=[dict(scene='A', notes={'S1': dict(note=wet, kind='clay'), 'S2': dict(note=long, kind='clay')})],
            inserts=[dict(file='insert_1.md', title='The steps', after=2, bars=1, says='the four steps of throwing a pot')], keep='The hands and their pace.')
f, asked = revision(cfg=dict(graphic=True, revise_grow=1, revise_text=ASK), plan=plan, inserts={'insert_1.md': SEQ_TEXT})
given = {}
inner = f.new_session


def session(name, text, role, files=(), **kw):
    given.update({rel: Path(p).read_text() for p, rel in files if rel == 'BIBLE.md'})
    return inner(name, text, role, files=files, **kw)


f.new_session = session
f.KIT = root / 'no_kit'
f.REV.adopt()
write(run / 'stage/0-music.json', f.REV.music())
show = f.REV.show()
write(run / 'stage/1-show.json', show)
assert given['BIBLE.md'] == GUIDE and ASK in asked[0]['text'], 'the director reads the delivered guide and the client apart'
text = (run / 'shared' / 'BIBLE.md').read_text()
order = [text.find(x) for x in (ASK, 'The hands and their pace.', 'these words hold', GUIDE.strip())]
assert -1 not in order and order == sorted(order), (order, text[:600])
assert (FILM / 'shared' / 'BIBLE.md').read_text() == GUIDE, 'the delivered film was changed'

# the notes: the long one ends at a sentence, and the plan's record says where; the other is whole
notes = show['tries'][0]['notes']
assert any('the note for A.S2 is longer than 6000 characters' in n for n in notes) and not any('A.S1' in n for n in notes), notes
got = lib.read_json(run / 'revise' / 'plan.json')['scenes'][0]['notes']
assert got['S1']['note'] == wet and 5000 < len(got['S2']['note']) <= 6000 and got['S2']['note'].endswith('where the fingers press.'), got['S2']['note'][-80:]

# the scenes: the one that is continued and the new sequence name this text as the film's
sc, reg = run_scenes(f, show, revised={'rA': ['S1']}, graphic={'rX': [48]})
assert not isinstance(sc, Exception) and reg == ['rA', 'rX'], (sc, reg)
for n in reg:
    assert str(run / 'shared' / 'BIBLE.md') in lib.read_json(root / n / 'config.json')['shared'], n
assert wet in (root / 'rA' / 'notes' / 'S1.md').read_text()

# the judges of the cuts between the scenes, and of the new cut against the delivered one
ed = f.REV.edit(show, sc)
write(run / 'stage/3-edit.json', ed)
res, by = f.make_cut(show, sc, ed)
seen = {}
f.judge = lambda name, prompt, pics, schema, **kw: seen.update({name: prompt})
f.judged = lambda rows, **kw: {r[0]: None for r in rows}
f.judge_cuts(run / 'film', res['parts'], by)
f.REV.deliver(show, sc, res)
readers = {k: v for k, v in seen.items() if k.startswith(('cont_', 'recut_'))}
assert {k.split('_')[0] for k in readers} == {'cont', 'recut'}, sorted(seen)
for name, prompt in readers.items():
    assert text.strip() in prompt, '%s reads another guide than the teams: %s' % (name, prompt[-900:])
print('one text for every reader: OK')
