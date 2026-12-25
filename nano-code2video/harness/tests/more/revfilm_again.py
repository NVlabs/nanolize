# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film that is itself the result of a revision is revised again: a revision is a film like any other, and
nothing may depend on the delivered film having been made from a showrunner's plan. A delivered film of four
scenes is revised once (a shot of scene B, a sequence of two bars, the film two bars longer; scenes A, C and D
are used as delivered, D with words a lane printed on one shot, C with a licence record), and the run of that
revision is adopted by a second one. Checked: the second revision holds the film's description, its tempo and
the length of the music the first one left, though the first one's config names none of them; it reads the cut
of the first revision (the sequence is a scene of the film now); a scene the first revision only copied is
continued from the run its frames came from, with the settings that scene was made with, and the words its
copy carries are asked for again; the scene the first revision revised and the other copy are used as they are; the sequence of the first revision is made again from a new text of the director and plays where
the delivered one played, as long, with nothing else in the cut moved; the licence record goes with a copy, and what stood against a release of the delivered film
stands against a release of its revision; the new cut plays the first revision's pictures frame for frame
except in the revised shots; and nothing of the first revision or of the film before it is touched."""
from _revfilm import *
import _revfilm as T
import revfilm

shots = ((96, 48), (96, 96), (48, 96), (48, 48, 48))
delivered_film(shots, new_form=True)
print_on('dD', 2, 'The coast, 4 March')
point = 'the licence text was read from a copy: read the source again before any public release'
write(OLD / 'dC' / 'lanes' / 'LICENCES.json', dict(scene='dC', release_ok=False, before_release=[point]))
flat = lambda edl: [(p['clip'], p['from'], p['to']) for p in edl]


def judges(f):
    f.KIT = root / 'no_kit'
    f.judge = lambda name, prompt, pics, schema, **kw: None
    f.judged = lambda rows, **kw: {r[0]: None for r in rows}


# ---- the first revision, to its delivery
note = 'The flame of the engine is a flat orange cone: give it a core and a flicker.'
plan = dict(scenes=[dict(scene='B', notes={'S1': dict(note=note, kind='flame', stage='fix')})],
            inserts=[dict(file='insert_1.md', title='The route', after=4, bars=2, says='the route of 400 km')], keep='The framing.')
f, asked = revision(names=('rA', 'rB', 'rC', 'rD', 'rX'), cfg=dict(graphic=True, revise_grow=2, cut_judges=0), plan=plan, inserts={'insert_1.md': SEQ_TEXT})
judges(f)
f.REV.adopt()
write(run / 'stage/0-music.json', f.REV.music())
show = f.REV.show()
write(run / 'stage/1-show.json', show)
sc, reg = run_scenes(f, show, revised={'rB': ['S1']}, graphic={'rX': [96]})
assert not isinstance(sc, Exception) and reg == ['rB', 'rX'], (sc, reg)
ed = f.REV.edit(show, sc)
write(run / 'stage/3-edit.json', ed)
res, by = f.make_cut(show, sc, ed, only='4k')
f.check_sources(show, sc)
f.check_cut(show, res['parts'])
write(run / 'stage/3-cut.json', res)
assert f.REV.deliver(show, sc, res)['ok'] and res['frames'] == 720 and len(ed['edl']) == 10, (res['frames'], len(ed['edl']))
first = pictures_of(f, show, sc, ed['edl'])
mine = lib.read_json(run / 'config.json')
assert not any(mine.get(k) for k in ('film_text', 'tempo', 'music_seconds')), mine      # the first revision's config names none of them: it took them over
assert lib.read_json(root / 'rC' / 'lanes' / 'LICENCES.json')['before_release'] == [point] and lib.read_json(root / 'rC' / 'lanes' / 'LICENCES.json')['kept_from'] == str(OLD / 'dC')
assert lib.read_json(root / 'rD' / 'adopt' / 'as_delivered.json')['graphics'] == {'S2': dict(says='The coast, 4 March', asked_by='director')}
lic = f.lanerun.film_licences(run, [root / n for n in ('rA', 'rB', 'rC', 'rD', 'rX')], f.CFG, lambda *a: None)
assert lic and not lic['release_ok'] and lic['before_release'] == ['rC: ' + point], lic      # no lane is on in this film: the record of the copy is why there is one

# ---- the second revision adopts the run of the first: a run of its own in the same pool
once = run
before = {str(d): snapshot(d) for d in [OLD, once] + [root / n for n in ('rA', 'rB', 'rC', 'rD', 'rX')]}
(root / 'runs.txt').rename(root / 'runs.first.txt')
again = root / 'again'
(again / 'stage').mkdir(parents=True)
write(again / 'config.json', dict(scene_runs=[]))
pin(again)
load = T.module
T.run, T.FILM, T.module = again, once, lambda name='film', path=again: load(name, path)
names = ['sA', 'sB', 'sC', 'sD', 'sE']               # one run for each scene of the delivered film; the sequence is one of them
plan = dict(scenes=[dict(scene='A', notes={'S2': dict(note='The aircraft sits still in the air: let it tremble a little.', kind='shake', stage='fix')}),
                    dict(scene='D', notes={'S1': dict(note=note, kind='flame', stage='fix')}),
                    dict(scene='E', notes={'S1': 'A note for a sequence is not a way to change it: it is made again or left.'},
                         again=dict(file='insert_1.md', title='The route, drawn again', says='the route of 400 km, in the light of the film')),
                    dict(scene='C', again=dict(file='insert_1.md', says='a built scene cannot be asked for like this'))],
            keep='The revised flame of scene B.')
g, asked = revision(names=names, cfg=dict(design='full', cut_judges=0), plan=plan, inserts={'insert_1.md': SEQ_TEXT})
judges(g)
assert g.CFG['film_text'] == 'A short film about a journey, made for a test.' and float(g.CFG['tempo']) == 120.0 and abs(float(g.CFG['music_seconds']) - 30.0) < 1e-6, (
    'the film\'s description and its music are not found through the first revision', {k: g.CFG.get(k) for k in ('film_text', 'tempo', 'music_seconds')})
g.REV.adopt()
old = g.REV.old()
assert [s['kind'] for s in old['scenes']] == ['set'] * 4 + ['graphic'] and old['frames'] == 720 and flat(old['parts']) == flat(ed['edl']), (old['frames'], old['parts'])
assert [s.get('source') for s in old['scenes']] == [str(OLD / 'dA'), None, str(OLD / 'dC'), str(OLD / 'dD'), None], [s.get('source') for s in old['scenes']]
assert not old['scenes'][0]['fixed'] and not old['scenes'][3]['fixed'] and old['scenes'][4]['fixed'], [s['fixed'] for s in old['scenes']]
assert old['scenes'][3]['groups'][1]['graphics']['says'] == 'The coast, 4 March' and 'dir' not in old['scenes'][3]['groups'][1]      # the copy holds the printed frames as its own
m = g.REV.music()
assert m['bars'] == 15 and abs(m['seconds'] - 30.0) < 1e-6 and m['adopted'], m      # the grid the first revision left, two bars longer than the film before it
write(again / 'stage/0-music.json', m)
show2 = g.REV.show()
write(again / 'stage/1-show.json', show2)
assert [s['kind'] for s in show2['scenes']] == ['set'] * 4 + ['graphic'], show2['scenes']
said = str(show2['tries'][-1]['notes'])
assert 'dropped the note for E.S1' in said and 'scene C stays as delivered: only a sequence of the delivered film can be made again' in said, said
assert show2['revision']['again'] == ['E'] and show2['revision']['adopted'] == ['A', 'D'] and show2['revision']['kept'] == ['B', 'C'], show2['revision']
assert show2['scenes'][4]['title'] == 'The route, drawn again' and show2['scenes'][4]['seconds'] == 4.0, show2['scenes'][4]
text = (again / 'scenes' / '5.md').read_text()       # the director's new text is the text of the scene; the delivered one is kept beside it
assert text.startswith('"The route"') and 'made again: it plays where the delivered sequence' in text and 'It is 2 bars' in text and (again / 'scenes' / '5.delivered.md').is_file(), text
assert '"again"' in asked[0]['text'] and 'A sequence of the delivered film, made again' in asked[0]['text'] and 'This revision cannot insert new sequences' in asked[0]['text']
none, why = revfilm.check_plan(dict(scenes=[dict(scene='E', again=dict(file='insert_1.md', says='the route of 400 km'))]), old, g.CFG, again / 's' / 'revise' / 'work' / 'out', g.REV.grid(), 0, False)
assert none is None and 'this film does not permit sequences' in str(why), why      # a film that makes no sequences leaves it as delivered
assert [(x['form'], x['shot'], x['says']) for x in show2['scenes'][3]['info']] == [('onpicture', 'S2', 'The coast, 4 March')], show2['scenes'][3]      # asked for again on the same shot
sc2, reg = run_scenes(g, show2, revised={'sA': ['S2'], 'sD': ['S1']}, graphic={'sE': [48, 60]})      # the new sequence: two shots where there was one, a few frames over
assert not isinstance(sc2, Exception) and reg == ['sA', 'sD', 'sE'], (sc2, reg)
ce = lib.read_json(root / 'sE' / 'config.json')
assert ce.get('mode') == 'solo' and 'adopt' not in ce and not (root / 'sE' / 'adopt').exists(), ce      # a sequence's own run, nothing taken over
ca = lib.read_json(root / 'sA' / 'config.json')
assert ca['adopt'] == str(OLD / 'dA') and ca['shot_min'] == 24 and ca['budget'] == dict(wide=80, medium=90), ca      # continued from the run that holds the scene, with its settings
for n, src in (('sB', root / 'rB'), ('sC', root / 'rC')):      # used as the first revision left them
    rec = lib.read_json(root / n / 'adopt' / 'as_delivered.json')
    assert rec['as_delivered'] and rec['from'] == str(src) and sc2['scenes'][n].get('as_delivered'), (n, rec)
assert lib.read_json(root / 'sC' / 'lanes' / 'LICENCES.json')['before_release'] == [point]
ed2 = g.REV.edit(show2, sc2)
write(again / 'stage/3-edit.json', ed2)
at = [k for k, p in enumerate(ed['edl']) if p['clip'] == 'E.S1']
assert len(at) == 1 and flat(ed2['edl']) == flat(ed['edl'][:at[0]]) + [('E.S1', 1, 48), ('E.S2', 1, 48)] + flat(ed['edl'][at[0] + 1:]), flat(ed2['edl'])
assert ed2['revision']['frames'] == 720 and not ed2['revision']['trims'] and not ed2['revision']['left_out'], ed2['revision']
assert ed2['revision']['inserts'] == [dict(name='insert_1.md', after=at[0], frames=96, clips=['E.S1', 'E.S2'], again=True)], ed2['revision']['inserts']
res2, by = g.make_cut(show2, sc2, ed2, only='4k')
g.check_sources(show2, sc2)
g.check_cut(show2, res2['parts'])
assert res2['frames'] == 720 and res2['encode_failed'] == [], res2
out = g.REV.deliver(show2, sc2, res2)
assert out['ok'] and out['sequences'] == 2, out
rec = lib.read_json(again / 'film' / 'revision.json')
# (D.S2 is in the list without a note: the delivered film played it with words, and the stand-in scene prints none)
assert [(x['clip'], bool(x['note']), x['revised']) for x in rec['shots']] == [('A.S2', True, True), ('D.S1', True, True), ('D.S2', False, True)], rec['shots']
assert [(x['clip'], x['kind'], x['replaces']) for x in rec['sequences']] == [('E.S1', 'sequence made again', ['E.S1']), ('E.S2', 'sequence made again', ['E.S1'])], rec['sequences']
assert not any(x['clip'].startswith('E.') for x in rec['shots']), [x['clip'] for x in rec['shots']]
second, k, wrong = pictures_of(g, show2, sc2, ed2['edl']), 0, []
for p in ed2['edl']:
    n = p['to'] - p['from'] + 1
    if p['clip'] != 'D.S2' and (second[k:k + n] == first[k:k + n]) == (p['clip'] in ('A.S2', 'D.S1', 'E.S1', 'E.S2')):
        wrong.append(p['clip'])                      # (D.S2: the stand-in scene prints no words; its plain frames are those of the scene's run)
    k += n
assert not wrong, wrong
lic = g.lanerun.film_licences(again, [root / n for n in names], g.CFG, lambda *a: None)
assert not lic['release_ok'] and lic['before_release'] == ['sC: ' + point] and lic['delivered']['before_release'] == ['rC: ' + point], lic
(root / 'sC' / 'lanes' / 'LICENCES.json').rename(root / 'sC' / 'lanes' / 'aside.json')      # without the record of the copy, the delivered film's point still stands
lic = g.lanerun.film_licences(again, [root / n for n in names], g.CFG, lambda *a: None)
assert not lic['release_ok'] and lic['before_release'] == ['delivered film: rC: ' + point], lic
assert {str(d): snapshot(d) for d in [OLD, once] + [root / n for n in ('rA', 'rB', 'rC', 'rD', 'rX')]} == before, 'the first revision or the film before it was touched'
print('revfilm_again ok')
