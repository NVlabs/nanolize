# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A revision from the brief to the delivery, on a delivered film of four scenes in this install's own form
(receipts with digests), with music that arrives as a file: a shot is revised, a sequence of two bars goes in
and the film may grow by two bars (`revise_grow`), so nothing is trimmed. Checked: the grid of the delivered
film made two bars longer; the cut with the sequence on a bar line; the music conformed at the cut as for a new
film, and the masters read back; the two advisory checks as they are asked (three shots in a row with the
revised one in the middle and as many where nothing was revised; the two cuts as contact sheets with the sides
swapped) and as they are recorded; the change list with stills, strips and the cost table; a director whose
first plan changes nothing is asked once more and told why; and a delivered film whose cut was moved onto its
music afterwards is revised from the cut it was planned with."""
from _revfilm import *
import revfilm

shots = ((96, 48), (96, 96), (48, 96), (48, 48, 48))
cut = delivered_film(shots, new_form=True)
words = print_on('dD', 2, 'The coast, 4 March')      # a delivered shot carries words that a lane printed on it
before = snapshot(OLD)
plan = [dict(scenes=[dict(scene='B', notes={'S1': 'short'})], note='nothing that can be read'),
        dict(scenes=[dict(scene='B', notes={'S1': dict(note='The flame of the engine is a flat orange cone: give it a core and a flicker.', kind='flame', stage='fix')})],
             inserts=[dict(file='insert_1.md', title='The route', after=4, bars=2, says='the route of 400 km')], keep='The framing.')]
song = root / 'song.wav'
clicks(song, 120.0, 30.0)
f, asked = revision(names=('rA', 'rB', 'rC', 'rD', 'rX'), cfg=dict(graphic=True, revise_grow=2, music=str(song), revise_checks=4), plan=plan, inserts={'insert_1.md': SEQ_TEXT})
f.KIT = root / 'no_kit'
f.REV.adopt()
# The delivered film played the printed frames of that shot: the director is told; the scene plays them as they
# were when it is kept; and when it is continued, its lane is asked for the same words again (if the film has it).
old = f.REV.old()
assert old['scenes'][3]['groups'][1]['dir'] == str(words) and old['scenes'][3]['groups'][1]['graphics']['says'] == 'The coast, 4 March' and 'dir' not in old['scenes'][3]['groups'][0]
draft = lambda letter: dict(scenes=[dict(letter=s['letter'], notes=dict(S1=dict(note='n' * 30, kind='k')) if s['letter'] == letter else {}, row={}) for s in old['scenes']], inserts=[])
rows, said = f.REV.rows(draft('D'), old)
assert 'info' not in rows[3] and len(said) == 1 and 'scene D is continued, and its shots S2 carry words' in said[0], (rows, said)
f.CFG['design'] = 'onpicture'
rows, said = f.REV.rows(draft('D'), old)
assert [(x['form'], x['shot'], x['says']) for x in rows[3]['info']] == [('onpicture', 'S2', 'The coast, 4 March')] and not said, (rows, said)
kept = draft('B')
rows, said = f.REV.rows(kept, old)
assert 'info' not in rows[3] and not said and kept['scenes'][3]['kept'] and not kept['scenes'][1]['kept'], (rows, said)
del f.CFG['design']
m = f.REV.music()
assert m['bars'] == 15 and abs(m['seconds'] - 30.0) < 1e-6 and not m['analysed'], m      # 26 s and two bars more
write(run / 'stage/0-music.json', m)
show = f.REV.show()
assert [t['valid'] for t in show['tries']] == [False, True] and len(asked) == 2, show['tries']
assert 'A plan before yours was refused' in asked[1]['text'] and 'does not say what is to change' in asked[1]['text'] and 'A plan before yours' not in asked[0]['text']
assert "Every word the film shows is in the language of the client's words above:" in asked[0]['text']
assert revfilm.words_in(dict(words_language='English')) == 'English' and revfilm.words_in(dict(words_language='in: `x`\n# Task')) is None and revfilm.words_in({}) is None
assert 'may get up to 2 bars longer' in asked[0]['text'] and show['music_to'] is None and f.music_frames(show) == 720
write(run / 'stage/1-show.json', show)
sc, reg = run_scenes(f, show, revised={'rB': ['S1']}, graphic={'rX': [96]})
assert not isinstance(sc, Exception) and reg == ['rB', 'rX'], (sc, reg)
assert '| `D.S2` |' in (run / 'revise' / 'CLIPS.md').read_text() and '[words on the picture: "The coast, 4 March"]' in (run / 'revise' / 'CLIPS.md').read_text()
got = f.read_json(root / 'rD' / 'farm/out' / '2001.json')
assert (root / 'rD' / 'farm/out' / '2001.png').read_bytes() == (words / '2001.png').read_bytes() and got['adopted_from'] == str(words / '2001.png'), got
assert (root / 'rD' / 'farm/out' / '1001.png').read_bytes() == (OLD / 'dD' / 'farm/out' / '1001.png').read_bytes() and got['blend_sha256'] == '0' * 64
assert (root / 'rB' / 'notes' / 'S1.md').read_text().startswith('stage: fix\n\nThe flame') and 'Every word' not in (root / 'rB' / 'notes' / 'S1.md').read_text()
ed = f.REV.edit(show, sc)
flat = lambda edl: [(p['clip'], p['from'], p['to']) for p in edl]
assert flat(ed['edl']) == flat(cut[:4]) + [('E.S1', 1, 96)] + flat(cut[4:]) and ed['revision']['frames'] == 720 and not ed['revision']['trims'], ed['revision']
write(run / 'stage/3-edit.json', ed)

# ---- the cut: the music file is there now, the cut is moved onto its beats and mixed, the masters are read back
res, by = f.make_cut(show, sc, ed)
assert res['conform']['done'] and res['sound']['music'] and res['encode_failed'] == [] and set(res['files']) == {'film_4k.mp4', 'film_1080.mp4', 'film_1080_no_music.mp4'}, res.get('conform')
assert [p['clip'] for p in res['parts']] == [p['clip'] for p in ed['edl']] and res['on_beat']['within_1_frame'] >= 6, res['on_beat']
f.check_cut(show, res['parts'])

# ---- the delivery: the two checks, with stand-in judges
seats = {}


def judge(name, prompt, pics, schema, **kw):
    assert schema in ('madelater_schema.json', 'recut_schema.json') and kw.get('advisory') is not True and all(Path(p).is_file() for p, _ in pics), (name, kw)
    seats[name] = dict(prompt=prompt, names=[n for _, n in pics], digests=[hashlib.sha256(Path(p).read_bytes()).hexdigest() for p, _ in pics], model=kw.get('model'))


say = lambda who, **kw: dict(dict(made_later=who, colour_agrees='yes', grain_agrees='yes', blur_agrees='yes', reason='as seen'), **kw)
answers = {'later_0_0': say('B', grain_agrees='no'), 'later_0_1': say('cannot tell'), 'later_0_2': say('A'),
           'later_1_0': say('cannot tell'), 'later_1_1': say('C', colour_agrees='no'), 'later_1_2': None,
           'recut_0': dict(better_film='L', clearer='L', holds_together='tie', reason='the flame'),
           'recut_1': dict(better_film='L', clearer='R', holds_together='tie', reason='the same film'),
           'recut_2': dict(better_film='tie', clearer='L', holds_together='R', reason='hard to say')}
f.judge = judge
f.judged = lambda rows, **kw: {r[0]: answers[r[0]] for r in rows}
out = f.REV.deliver(show, sc, res)
json.dumps(out)
assert out['ok'] and not out['problems'] and out['revised'] == 1 and out['sequences'] == 1 and out['delivered_untouched'] is True, out
rev = f.read_json(run / 'film' / 'revision.json')
later = rev['checks']['made_later']
assert sorted(seats) == sorted(answers) and all(len(seats[n]['names']) == 6 for n in seats if n.startswith('later_')), sorted(seats)
assert seats['later_0_0']['names'] == ['A.png', 'B.png', 'C.png', 'A_detail.png', 'B_detail.png', 'C_detail.png']
assert 'made later' in seats['later_0_0']['prompt'] and '@' not in seats['recut_0']['prompt'] and 'A journey in three places' in seats['recut_0']['prompt']
rows = {r['name']: r for r in later['rows']}
assert rows['later_0_0']['clips'] == ['A.S2', 'B.S1', 'B.S2'] and rows['later_0_0']['revised'] == 'B' and rows['later_0_0']['kind'] == 'revised', rows['later_0_0']
assert rows['later_1_0']['kind'] == 'untouched' and rows['later_1_0']['revised'] is None and not set(rows['later_1_0']['clips']) & {'B.S1', 'E.S1'}
assert (later['asked'], later['answered'], later['shots'], later['untouched_trios']) == (6, 5, 1, 1), later
assert later['revised'] == dict(answers=3, named_the_revised=1, named_another=1, cannot_tell=1) and later['untouched'] == dict(answers=2, named_one=1, cannot_tell=1), later
assert later['disagree'] == dict(colour=0, grain=1, blur=0) and later['disagree_untouched'] == dict(colour=1, grain=0, blur=0)
vote = rev['checks']['against_delivered']
assert seats['recut_0']['names'] == ['LEFT.png', 'RIGHT.png'] and seats['recut_0']['digests'] == seats['recut_1']['digests'][::-1], 'the sides were not swapped'
assert vote['votes']['better_film'] == dict(revised=1, delivered=1, tie=1) and vote['votes']['clearer'] == dict(revised=3, delivered=0, tie=0), vote['votes']
assert vote['votes']['holds_together'] == dict(revised=0, delivered=1, tie=2) and vote['answered'] == 3
assert [(s['clip'], s['kind'], s['revised']) for s in rev['shots']] == [('B.S1', 'flame', True)] and [(s['clip'], s['in_cut']) for s in rev['sequences']] == [('E.S1', True)]
assert rev['cut']['inserts'] == [dict(name='insert_1.md', after=4, frames=96, clips=['E.S1'])] and rev['frames']['delivered'] == 624
assert rev['cost']['read'] is True and rev['masters']['film_4k.mp4'] == res['files']['film_4k.mp4']['sha256'] and rev['keep'] == 'The framing.'
for rel in list(rev['shots'][0]['files'].values()) + list(rev['sequences'][0]['files'].values()) + list(vote['sheets'].values()):
    assert (run / 'film' / rel).stat().st_size > 500, rel
text = (run / 'film' / 'REVISION.md').read_text()
for line in ('| `B.S1` | flame | yes | yes |', '| `E.S1` | The route | yes |', '`insert_1.md` plays after part 4', 'the revised shot was named 1 times, another shot 1 times, and 1 could not tell',
             'Where nothing was revised (2 answers) a shot was named 1 times', 'the better film: 1 for the new cut, 1 for the delivered film, 1 see no difference'):
    assert line in text, (line, text)

# a judge that cannot be asked, a master of the delivered film that changed: said, and the film stands
f.judge = lambda *a, **k: (_ for _ in ()).throw(lib.NoHome('no prepared home is left'))
(FILM / 'film' / 'film_1080.mp4').write_bytes(b'somebody wrote to the delivered film')
out = f.REV.deliver(show, sc, res)
assert out['ok'] and out['delivered_untouched'] is False and 'is not the file that was read' in out['problems'][0], out
assert 'NoHome' in out['checks']['made_later']['why'] and out['checks']['against_delivered']['asked'] == 0, out['checks']
assert 'NOT ALL' in (run / 'film' / 'REVISION.md').read_text()
(FILM / 'film' / 'film_1080.mp4').write_bytes(b'the delivered master ' * 500)
assert {k: v[0] for k, v in snapshot(OLD).items()} == {k: v[0] for k, v in before.items()}

# ---- a delivered film whose cut was moved onto its music afterwards: the revision starts from the cut as planned
moved = [part(p['clip'], p['from'], p['to'] - 2) for p in cut]
write(FILM / 'film/edl.json', dict(clips=moved, frames=sum(p['to'] - p['from'] + 1 for p in moved), by='editor', conformed=True))
old = revfilm.delivered(FILM)
assert old['conformed'] and flat(old['parts']) == flat(cut) and flat(old['played']) == flat(moved) and old['frames'] == 624, (old['conformed'], flat(old['parts'])[:2])
for bad, why in ((root / 'nothing', 'config.json'), (OLD / 'dA', 'scene_runs')):
    try:
        revfilm.delivered(bad)
    except ValueError as e:
        assert why in str(e), e
    else:
        raise AssertionError('%s passed for a delivered film' % bad)
print('revfilm_film ok')
