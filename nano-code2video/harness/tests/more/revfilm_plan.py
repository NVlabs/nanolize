# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The revision of a delivered film, from the brief to the scenes, without a model. The delivered film is in the
form an older install left it (receipts without digests, a show record without `sources`). The stand-in director
writes a plan with a note, two lane triggers, two sequences (one more than the film has room for) and entries
that cannot be read. Checked: what the director is given; what of the plan is kept and what is named as dropped;
the notes and the configs written into the scene runs before they are registered (a note with what is tried
next if its first way is not kept, as far as `revise_rounds` permits; the scheme of the film's words as the
director wrote it, and where the beats fall in the shots of a continued scene); that a delivered scene without
a note is never registered and is used from a copy whose evidence is real (a changed picture or receipt stops
the film); and that nothing in the delivered film was touched."""
from _revfilm import *

cut = delivered_film()
before = snapshot(OLD)
plan = dict(scenes=[dict(scene='A', people='two travellers walk from the gate to the road',
                         notes={'S1': dict(note='The two figures at the gate stand like posts: let them walk towards the camera. Keep the framing and the light.',
                                           kind='People', stage='motion', candidates=2, risk='body, contact', unlock=['focus'], part='gate',
                                           people='two travellers  walk\n from the gate to the road',
                                           fallbacks=[dict(note='Show the two from behind and further away, as they pass through the gate, so that their gait is all one sees.',
                                                           unlock='camera', candidates=3, stage='shot', part='gate', risk=['body']),
                                                      'A second fallback, one more than this revision works: leave the figures out and let the gate swing.']),
                                'S9': 'This shot does not exist in the delivered film, whatever the note says about it.',
                                'S2': 'too short'}),
                    dict(scene='B', info=[dict(form='onpicture', shot='S1', says='The gate, 2 March', **{'from': 'director'})]),
                    dict(scene='Q', notes={'S1': 'A scene the film does not have, with a note that is long enough.'})],
            inserts=[dict(file='insert_1.md', title='The route', after=2, bars=2, says='the route of 400 km and the date'),
                     dict(file='insert_2.md', title='One too many', after=4, bars=2, says='a second one, and no scene run is left for it')],
            trims=[dict(part=4, bars=1, end='tail'), dict(part=99, bars=1)],
            keep='The light of dusk. The framing of every shot.', note='people who move, and a map',
            words_style='  Inter Medium, white. Captions at 3 % of the frame height,\n lower left; they fade in and out over 6 frames, on a beat. ')
STYLE = 'Inter Medium, white. Captions at 3 % of the frame height, lower left; they fade in and out over 6 frames, on a beat.'
f, asked = revision(cfg=dict(design='full', people=True, scene_cfg=dict(fix_min=7), words_language='English', revise_rounds=2), plan=plan,
                    inserts={'insert_1.md': SEQ_TEXT, 'insert_2.md': SEQ_TEXT})

# what the revision takes over from the delivered film's own config
assert f.CFG['editor'] is True and f.CFG['free'] is True and f.CFG['tempo'] == 120 and f.CFG['music_seconds'] == 20.0, f.CFG
assert f.TEXT.startswith('A short film about a journey') and f.REV.on and f.CFG['graphic']

# ---- 0-adopt: the delivered film is read; its guide, texts and reference pack are copied; a sheet for every shot
rec = f.REV.adopt()
assert (rec['scenes'], rec['shots'], rec['parts'], rec['frames'], rec['sheets_failed']) == (3, 6, 6, 480, 0), rec
assert sorted(p.name for p in (run / 'revise' / 'sheets').glob('*.jpg')) == ['A.S1.jpg', 'A.S2.jpg', 'B.S1.jpg', 'B.S2.jpg', 'C.S1.jpg', 'C.S2.jpg']
for name in ('shared/BIBLE.md', 'shared/shared.py', 'shared/BEATS.md', 'scenes/1.md', 'scenes/3.md', 'ref/FACTS.md'):
    assert (run / name).read_bytes() == (FILM / name).read_bytes(), name
assert rec['masters'] == {'film_1080.mp4': hashlib.sha256((FILM / 'film' / 'film_1080.mp4').read_bytes()).hexdigest()}
m = f.REV.music()
assert m['ok'] and m['bars'] == 10 and m['adopted'] and not m['analysed'] and m['sha256'] is None and f.has_music(), m
assert f.read_json(f.MUSIC / 'beats.json') == f.read_json(FILM / 'music' / 'beats.json')

# ---- 1-show: the director's material, and the plan made valid
show = f.REV.show()
json.dumps(show)
assert len(asked) == 1 and asked[0]['role'] == 'revision director' and asked[0]['kw'].get('warm') is False, asked
text = asked[0]['text']
assert BRIEF in text and 'A short film about a journey' in text and '@' not in text.replace('@ ', ''), [w for w in text.split() if '@' in w]
assert 'An inserted sequence' in text and 'At most 1 in this revision' in text and 'whole number of bars' in text and 'cannot insert new sequences' not in text
assert 'Every word the film shows is in English:' in text and 'Every word this sequence shows is in English.' in (run / 'scenes' / '4.md').read_text()
assert '`revision.json`' in text and 'film.json' not in text and '"people"' in text and '<!--' not in text
# a note may say what is tried next (this film works a note twice at most), and the director writes the scheme of the film's words
assert '`"fallbacks": [{"note": ..., ...}]`, at most\n   one for a note' in text and '"people": ..., "fallbacks": [{"note": ...' in text, text[3000:6000]
assert 'write the one scheme they are all set by into `revision.json` as `"words_style"`' in text and 'All words this revision adds are set by one scheme, which you write' in text
assert 'given with the film' not in text and 'WORDS' not in text
for name in ('BIBLE.md', 'CLIPS.md', 'sheets', 'contracts', 'scenes/A.md', 'scenes/C.md', 'BEATS.md', 'beats.json'):
    assert name in asked[0]['files'], (name, asked[0]['files'])
table = (run / 'revise' / 'CLIPS.md').read_text()
assert '| 3 | `B.S1` | Scene dB | 1-96 of 96 | 0:06.0 | bar 4 |' in table and 'what S1 of dB is for' in table, table
rows = show['scenes']
assert len(rows) == 4 and show['titles'] == ['Scene dA', 'Scene dB', 'Scene dC', 'The route'] and show['title'] == 'The journey'
assert rows[0]['people'].startswith('two travellers') and 'info' not in rows[0] and rows[0]['kind'] == 'set'
assert rows[1]['info'][0]['form'] == 'onpicture' and rows[1]['info'][0]['says'] == 'The gate, 2 March' and rows[1]['info'][0]['shot'] == 'S1'
assert rows[2] == dict(file='scene_3.md', title='Scene dC', seconds=6.0, kind='set'), rows[2]
assert rows[3]['kind'] == 'graphic' and rows[3]['info'][0]['form'] == 'sequence' and rows[3]['seconds'] == 4.0 and rows[3]['file'] == 'insert_1.md'
assert show['sources'] == f.source_order(4) and all(d for _, d in show['sources'])
assert show['revision'] == dict(notes=1, adopted=['A', 'B'], kept=['C'], sequences=1, trims=1, read=False, fallbacks=1), show['revision']
assert show['words_style'] == STYLE, show.get('words_style')
said = ' | '.join(show['tries'][0]['notes'])
for word in ('A.S9', 'A.S2', "'Q'", 'insert 2', 'a trim', 'dropped fallback 2 of the note for A.S1: a note is tried 2 times at most in this revision'):
    assert word in said, (word, said)
p = f.read_json(run / 'revise' / 'plan.json')
assert p['words_style'] == STYLE and p['scenes'][0]['notes']['S1']['fallbacks'] == [dict(
    candidates=3, stage='shot', risk=['body'], unlock=['camera'], part='GATE',
    note='Show the two from behind and further away, as they pass through the gate, so that their gait is all one sees.')], p['scenes'][0]['notes']['S1']
assert [s['kept'] for s in p['scenes']] == [False, False, True] and p['scenes'][0]['notes']['S1']['kind'] == 'people'
assert p['inserts'] == [dict(file='insert_1.md', title='The route', after=2, bars=2, seconds=4.0, says='the route of 400 km and the date', scene=4)], p['inserts']
four = (run / 'scenes' / '4.md').read_text()
assert four.startswith('"The route"') and 'scene 4 of 4' in four and 'It is 2 bars of the film\'s music long (96 frames)' in four and 'between "Scene dA" and "Scene dB"' in four
assert 'its first frame is on a bar line: counted from there a beat is 12.0 frames and a bar 48.0 frames.' in four, four
assert (run / 'revise' / 'director_revision.json').is_file() and (run / 'revise' / 'BRIEF.md').read_text().strip() == BRIEF
write(run / 'stage/1-show.json', show)

# ---- 2-scenes: notes first, then the scenes that have work are registered; the one without is copied, not started
res, reg = run_scenes(f, show, revised={'rA': ['S1']}, graphic={'rX': [96]})
assert not isinstance(res, Exception), res
assert reg == ['rA', 'rB', 'rX'], reg
note = (root / 'rA' / 'notes' / 'S1.md').read_text()
assert note.startswith('candidates: 2\nstage: motion\nrisk: body, contact\npart: GATE\nunlock: focus\npeople: two travellers walk from the gate to the road\n\nThe two figures at the gate') and 'stays as it is:\n\nThe light of dusk.' in note, note
assert note.rstrip().endswith('Every word a viewer can read in this film is in English.'), note
# what is tried next stands in the same file as a part of its own, with its own first lines; what is to stay and the language go under each part
first, second = note.split('\n\n--- fallback ---\n')
# a risk the fallback names is looked at in the note's work package (the scene level takes nothing over from the part above), people are asked by the note alone
assert second.startswith('candidates: 3\nstage: shot\nrisk: body\npart: GATE\nunlock: camera\n\nShow the two from behind and further away') and 'people:' not in second, second
assert all('stays as it is:\n\nThe light of dusk. The framing of every shot.' in x and x.rstrip().endswith('in this film is in English.') for x in (first, second))
note = first + '\n'                                 # the checks below are about the note itself
# What is to stay goes under every note whole: the words of a note unlock nothing, so a sentence about the
# framing holds it and cannot open it.
import revfilm
assert revfilm.keep_text('The light of dusk. The framing of every shot.\n  Keep the camera of the last shot; the grain.\n') == 'The light of dusk. The framing of every shot. Keep the camera of the last shot; the grain.'
assert 'stays as it is:\n\nThe light of dusk. The framing of every shot.' in note and not hasattr(revfilm, 'named_groups')
# hints that cannot be read are left out and named; the words of a note stay words
old_film = f.REV.old()
bad, said2 = revfilm.check_plan(dict(scenes=[dict(scene='A', notes={'S1': dict(note='Let the camera shake when the engine starts, as a hand-held shot would.',
                                                                                   part='no such part', people=True, unlock='the camera')}),
                                             dict(scene='B', notes={'S1': dict(note='Three porters carry crates along the wall, far from the camera.',
                                                                               people='three porters carry crates along the wall')})]), old_film, f.CFG)
row = bad['scenes'][0]['notes']['S1']
assert not [k for k in ('part', 'people', 'unlock') if k in row] and 'people' not in bad['scenes'][0]['row'], bad['scenes'][0]
assert sum('could not be read and is left out' in x for x in said2) == 3, said2
assert revfilm.note_text(dict(row, unlock=['camera'])).startswith('unlock: camera\n\nLet the camera shake')
# fallbacks: none is worked unless the film says how often a note may be tried (1 to 3 times), and a note file without one is what it was
ways = dict(scenes=[dict(scene='A', notes={'S1': dict(note='The thumb of the hand on the latch is built like a finger: give it a ball and a web to the index.', candidates=3, risk='hand',
                                                      fallbacks=[dict(note='Frame the hand so that the fingers and the latch fill the picture and the thumb is behind the latch.', unlock=['camera', 'focus'], candidates='2'),
                                                                 'Say it without the hand: the latch lifts and the gate opens, seen from the road.',
                                                                 dict(note='too short'), dict(note='A third way, long enough to be read: the gate stands open already.', people='two porters far away', stage='nowhere')])}),
                    dict(scene='B', notes={'S1': dict(note='The flame of the lamp is a flat cone: let it flicker and throw its light on the wall.', fallbacks='Dim the lamp and let the window carry the light of the room.')})])
for cfg2, want, why in ((f.CFG | dict(revise_rounds=None), 0, 'this revision tries each note once'), (f.CFG | dict(revise_rounds=1), 0, 'this revision tries each note once'),
                        (f.CFG, 1, 'a note is tried 2 times at most'), (f.CFG | dict(revise_rounds=3), 2, 'a note is tried 3 times at most'),
                        (f.CFG | dict(revise_rounds=None, scene_cfg=dict(revise_rounds=9)), 2, 'a note is tried 3 times at most'), (f.CFG | dict(revise_rounds='many'), 0, 'tries each note once')):
    got, said3 = revfilm.check_plan(ways, old_film, cfg2)
    a1, b1 = got['scenes'][0]['notes']['S1'], got['scenes'][1]['notes']['S1']
    assert len(a1.get('fallbacks') or []) == want and len(b1.get('fallbacks') or []) == min(want, 1) and revfilm.rounds(cfg2) == want + 1, (cfg2.get('revise_rounds'), a1)
    assert sum(why in x for x in said3) == (3 - want) + (1 - min(want, 1)) and sum('dropped fallback 3 of the note for A.S1: it does not say what is to be tried' in x for x in said3) == 1, said3
    assert ('fallbacks' in a1) == (want > 0) and a1['candidates'] == 3 and a1['risk'] == ['hand']
    if want:
        assert a1['fallbacks'][0] == dict(candidates=2, unlock=['camera', 'focus'], note='Frame the hand so that the fingers and the latch fill the picture and the thumb is behind the latch.')
        assert b1['fallbacks'] == [dict(note='Dim the lamp and let the window carry the light of the room.')]
    if want == 2:
        assert a1['fallbacks'][1] == dict(note='Say it without the hand: the latch lifts and the gate opens, seen from the road.')
    whole = revfilm.note_text(a1, 'The light of dusk.')
    assert whole.count('\n\n--- fallback ---\n') == want and whole.startswith('candidates: 3\nrisk: hand\n\nThe thumb of the hand') and whole.count('stays as it is:') == want + 1
    assert revfilm.note_text({k: v for k, v in a1.items() if k != 'fallbacks'}, 'The light of dusk.').rstrip('\n') == whole.split('\n\n--- fallback ---\n')[0].rstrip('\n')
# a fallback that names a risk keeps the note's work package (the scene level takes nothing over from the part above it); one that names no risk has no part
packs, _ = revfilm.check_plan(dict(scenes=[
    dict(scene='A', notes={'S1': dict(note='The thumb of the hand on the latch is built like a finger: give it a ball and a web.', risk='hand', part='latch',
                                      fallbacks=[dict(note='Frame the hand so that the thumb is behind the latch and out of sight.', risk='hand')])}),
    dict(scene='B', notes={'S1': dict(note='The flame of the lamp is a flat cone: let it flicker and throw its light on the wall.', risk='optics', part='lamp',
                                      fallbacks=['Dim the lamp and let the window carry the light of the room.'])})]), old_film, f.CFG)
assert packs['scenes'][0]['notes']['S1']['fallbacks'][0] == dict(risk=['hand'], part='LATCH', note='Frame the hand so that the thumb is behind the latch and out of sight.'), packs['scenes'][0]
assert packs['scenes'][1]['notes']['S1']['fallbacks'] == [dict(note='Dim the lamp and let the window carry the light of the room.')], packs['scenes'][1]
late, said4 = revfilm.check_plan(dict(scenes=[dict(scene='B', notes={'S1': dict(note='The wall is bare: three porters carry crates along it, far away.',
                                                                              fallbacks=[dict(note='If they cannot be made to walk, let them stand by the crates.', people='three porters by the crates')])})]),
                                 old_film, f.CFG)
assert late['scenes'][1]['notes']['S1']['fallbacks'][0]['people'] == 'three porters by the crates' and sum('scene B: a note asks for people by motion capture' in x for x in said4) == 1, (late['scenes'][1], said4)
# the scheme of the film's words: the director's is used when the film was given none and it is one paragraph of plain text
for given, cfg2, kept, word in (('too short', f.CFG, None, '"words_style" could not be read'), (STYLE + '\n<!--WORDS-->', f.CFG, None, '"words_style" could not be read'),
                                (STYLE, f.CFG | dict(words_style='The scheme given with the film: Inter Bold, upper left, no fades.'), None, 'the film was given its scheme'),
                                (STYLE, f.CFG, STYLE, None), (None, f.CFG, None, None)):
    got, said5 = revfilm.check_plan(dict(ways, words_style=given), old_film, cfg2)
    assert got.get('words_style') == kept and ('words_style' in got) == bool(kept) and sum(bool(word) and word in x for x in said5) == (1 if word else 0), (given, said5)
# a request for people is passed through as it is; the row of the scene is not supplied, and the plan check says so
asks = bad['scenes'][1]
assert asks['notes']['S1']['people'] == 'three porters carry crates along the wall' and 'people' not in asks['row'], asks
assert sum('scene B: a note asks for people by motion capture and the row of the scene does not ask for people' in x for x in said2) == 1, said2
assert revfilm.note_text(asks['notes']['S1']).startswith('people: three porters carry crates along the wall\n\nThree porters')
# the change list says what the scene recorded about such a request, and how the note was read
# which part of a note was kept, as far as the record of the scene says (nothing is said where one part was worked)
assert revfilm.kept_part(dict(state='revised')) == (None, 0) and revfilm.kept_part(dict(state='revised', round=1)) == (1, 1)
assert revfilm.scene_lines('A.S1', dict(state='revised', round=1, candidates=[dict(name='fx_a', round=1, result='kept')])) == ['- `A.S1`: revised', '  - fx_a: kept']
two = dict(state='revised', candidates=[dict(name='fx_a', round=1, result='lost'), dict(name='fx2_a', round=2, result='kept')])
assert revfilm.kept_part(two) == (2, 2) == revfilm.kept_part(dict(two, round=2)) == revfilm.kept_part(dict(state='revised', rounds=[dict(kept=None), dict(kept='fx2_a')]))
assert revfilm.scene_lines('A.S1', two) == ['- `A.S1`: revised', '  - 2 parts of the note were worked, one after the other: kept is what fallback 1 of the note asked for',
                                           '  - fx_a (part 1): lost', '  - fx2_a (part 2): kept'], revfilm.scene_lines('A.S1', two)
none = dict(state='delivered', kept_part=None, rounds=[dict(kept=False), dict(kept=None), dict(kept=False)])
assert revfilm.kept_part(none) == (None, 3) and revfilm.scene_lines('A.S1', none)[1] == '  - 3 parts of the note were worked, one after the other: none was kept, the delivered shot stands'
# the record as the scene level writes it: one entry per round, the kept version's name in the entry of its round
asis = dict(state='revised', version='S1rv2a',
            rounds=[dict(round=1, part='note', candidates=['S1rva', 'S1rvb'], kept=None, why='no candidate passes the keep rule'),
                    dict(round=2, part='fallback 1', candidates=['S1rv2a'], kept='S1rv2a', why='the revision does what the note asks')],
            candidates=[dict(name='S1rva', round=1, result='rejected: the hand passes through the lever'), dict(name='S1rvb', round=1, result='rejected: it fits the film less'),
                        dict(name='S1rv2a', round=2, result='kept')],
            fallbacks=dict(parts=1, tried=1))
assert revfilm.kept_part(asis) == (2, 2), revfilm.kept_part(asis)
got = revfilm.scene_lines('A.S1', asis)
assert got[1] == '  - 2 parts of the note were worked, one after the other: kept is what fallback 1 of the note asked for', got
assert got[2:] == ['  - S1rva (part 1): rejected: the hand passes through the lever', '  - S1rvb (part 1): rejected: it fits the film less', '  - S1rv2a (part 2): kept'], got
once = dict(state='delivered', why='no revision is kept', rounds=[dict(round=1, part='note', candidates=['S1rva'], kept=None)],
            candidates=[dict(name='S1rva', round=1, result='rejected: it fits the film less')], fallbacks=dict(parts=1, tried=0, not_tried='`revise_rounds` is 1'))
assert revfilm.kept_part(once) == (None, 1)
assert revfilm.scene_lines('A.S1', once) == ['- `A.S1`: delivered: no revision is kept', '  - of the 1 fallback part(s) of the note 0 tried; the rest was not: `revise_rounds` is 1',
                                             '  - S1rva: rejected: it fits the film less'], revfilm.scene_lines('A.S1', once)
told = revfilm.scene_lines('B.S1', dict(state='revised', why=None, candidates=[], people=dict(asked='three porters carry crates', state='refused', why='the config of this scene does not have `people` on'),
                                        read=['the hint `people` is refused: the config of this scene does not have `people` on',
                                              'the text speaks of the camera, which holds: only a line `unlock: camera` among the hints lets a revision change it']))
assert told == ['- `B.S1`: revised', '  - people by motion capture ("three porters carry crates"): refused: the config of this scene does not have `people` on',
                '  - how the note was read: the text speaks of the camera, which holds: only a line `unlock: camera` among the hints lets a revision change it'], told
assert revfilm.scene_lines('A.S1', dict(state='revised', people=dict(asked='x', state='on')))[1].endswith('the team was pointed to the people tool')
try:
    import revise                                    # the scene level, when this tree has it: the hints are read as written, and no text unlocks anything
except ImportError:
    revise = None
if revise:
    got = revise.parse(note, 1, 3)                   # the note itself: the first part of the file
    assert (got['candidates'], got['stage'], got['risk'], got['part'], got['unlock']) == (2, 'motion', ['body', 'contact'], 'GATE', ['focus']) and not got['read'], got
    assert got['text'].startswith('The two figures at the gate') and got['people'] == 'two travellers walk from the gate to the road' and got['mentions'] == ['camera'], got
    whole_read = revise.parse((root / 'rA' / 'notes' / 'S1.md').read_text(), 1, 3)
    if 'fallbacks' in whole_read:                    # a scene level that splits a note file: the file as written is the note and its one fallback, each with its own hints
        assert bool(revise.FALLBACK.match(revfilm.FALLBACK)) and whole_read['text'] == got['text'] and not whole_read['read'], whole_read
        (fb,) = whole_read['fallbacks']
        assert (fb['candidates'], fb['stage'], fb['risk'], fb['part'], fb['unlock'], fb['people']) == (3, 'shot', ['body'], 'GATE', ['camera'], None) and not fb['read'], fb
        assert fb['text'].startswith('Show the two from behind and further away') and 'stays as it is:' in fb['text'] and fb['text'].rstrip().endswith('in this film is in English.'), fb
    alone = revise.parse(revfilm.note_text(dict(note='Make the flame of the left engine flicker; it is a flat cone now.'), plan['keep']), 1, 3)
    assert not alone.get('fallbacks'), alone
    assert alone['unlock'] == [] and alone['text'].startswith('Make the flame'), alone
assert [p.name for p in (root / 'rA' / 'notes').iterdir()] == ['S1.md'] and not list((root / 'rB' / 'notes').iterdir())
assert not (root / 'rC' / 'notes').exists() and not (root / 'rX' / 'notes').exists()
ca, cb, cc, cx = (f.read_json(root / n / 'config.json') for n in ('rA', 'rB', 'rC', 'rX'))
assert ca['adopt'] == str(OLD / 'dA') and ca['people'] is True and ca['people_brief'].startswith('two travellers') and ca['scene'] == str(run / 'scenes' / '1.md'), ca
# how often a note is tried is the film's setting, for the scenes it continues; every scene gets the scheme of the film's words, and a
# continued scene where the beats fall in each of its shots as it plays in the delivered cut (120 beats a minute: every 12 frames)
assert ca['revise_rounds'] == 2 == cb['revise_rounds'] and 'revise_rounds' not in cc and 'revise_rounds' not in cx, (ca, cc, cx)
assert all(c['words_style'] == STYLE and c['words_language'] == 'English' for c in (ca, cb, cc, cx)), (ca, cx)
delivered = f.REV.old()['parts']
assert delivered[0]['clip'] == 'A.S1' and ca['words_beats']['S1']['beats'][0] == delivered[0]['from'] == ca['words_beats']['S1']['bars'][0], (delivered[0], ca['words_beats'])
for c, letter in ((ca, 'A'), (cb, 'B')):
    assert sorted(c['words_beats']) == sorted({x['clip'].split('.')[1] for x in delivered if x['clip'].startswith(letter + '.')}), c['words_beats']
    for sid, row in c['words_beats'].items():
        assert set(row['bars']) <= set(row['beats']) and all(b - a in (12, 24, 36, 48) for a, b in zip(row['beats'], row['beats'][1:])), (sid, row)
        assert all((b - a) % 48 == 0 for a, b in zip(row['bars'], row['bars'][1:])) and len(row['beats']) >= 3, (sid, row)
assert 'words_beats' not in cc and 'words_beats' not in cx, (cc, cx)
assert cb['adopt'] == str(OLD / 'dB') and cb['design_info'][0]['says'] == 'The gate, 2 March' and cb['design'] == 'onpicture', cb
assert cc['adopt'] == str(OLD / 'dC') and cc['scene'] == str(run / 'scenes' / '3.md'), cc
# A continued scene is made under the settings its scene was made with (a revised shot is judged as its neighbours
# were), below what the revision's own scene_cfg says; never the old kit, the old film's folders or clocks, what the
# lanes did in the delivered film, or a key this install does not read. A scene that is only copied carries none.
assert ca['budget'] == dict(wide=80, medium=90) and ca['shot_min'] == 24 and ca['fix_min'] == 7 and cb['budget'] == ca['budget'], ca
assert ca['res'] == [256, 144] and cb['res'] == [256, 144] and 'res' not in cc and 'res' not in cx, (ca, cc, cx)       # the size the scene was delivered in
assert 'kit' not in ca and 'a_key_nobody_reads' not in ca and 'nolimit' not in ca and 'time_scale' not in ca and ca.get('ref') != str(FILM / 'ref'), ca
assert 'people' not in cb and cb['design_info'][0]['says'] == 'The gate, 2 March' and 'budget' not in cc and 'budget' not in cx, (cb, cc)
assert 'adopt' not in cx and cx['mode'] == 'solo' and cx['design_seq'] is True and cx['frames_total'] == 96 and cx['scene'] == str(run / 'scenes' / '4.md'), cx
assert res['scenes']['rC'] == dict(state='done', ok=True, partial=False, lost_shots=[], minutes=0.0, failed=None, as_delivered=True), res['scenes']['rC']
assert all(res['scenes'][n]['state'] == 'done' and res['scenes'][n]['ok'] for n in ('rA', 'rB', 'rX')), res
assert not (root / 'rC' / 'stop.flag').exists() and not (root / 'rC' / 'stage').exists(), 'a scene without a note was started'

# the copy of the kept scene: real pictures, receipts made at the copy; the film reads them with the usual check
src, dst = OLD / 'dC' / 'farm/out', root / 'rC' / 'farm/out'
assert len(list(dst.glob('*.png'))) == 144 and not any(p.is_symlink() for p in dst.iterdir())
r = f.read_json(dst / '2096.json')
assert r['sha256'] == hashlib.sha256((src / '2096.png').read_bytes()).hexdigest() and r['adopted_from'] == str(src / '2096.png'), r
assert (r['frame'], r['shot'], r['f'], r['size']) == (2096, 'S2', 96, [256, 144]) and 'blend_sha256' not in r and r['delivered_render_s'] == 2.5, r
clips = f.clips_of(show, res)
assert [c['id'] for c in clips] == ['A.S1', 'A.S2', 'B.S1', 'B.S2', 'C.S1', 'C.S2', 'D.S1'], [c['id'] for c in clips]
good = (dst / '1001.png').read_bytes()
(dst / '1001.png').write_bytes((dst / '1002.png').read_bytes())          # a picture of the copy is not the delivered one any more
try:
    f.clips_of(show, res)
except f.ScenesBlocked as exc:
    assert 'rC invalid farm frame' in str(exc), exc
else:
    raise AssertionError('a changed picture in a scene kept as delivered passed')
(dst / '1001.png').write_bytes(good)
rec = f.read_json(dst / '1001.json')
write(dst / '1001.json', dict(rec, sha256='0' * 64))                   # ... or its receipt
try:
    f.check_sources(show, res)
except f.ScenesBlocked as exc:
    assert 'rC is kept as delivered, but its copy is not what was copied' in str(exc), exc
else:
    raise AssertionError('a changed receipt in a scene kept as delivered passed')
write(dst / '1001.json', rec)
f.check_sources(show, res)

# archive material: a scene's row and a sequence's entry name items of the film's pack; what the pack does not have is named and left out
(run / 'ref' / 'archive').mkdir(parents=True, exist_ok=True)
write(run / 'ref' / 'archive' / 'MANIFEST.json', dict(items=[dict(id='photo', what='the gate in 1931', licence='PD'), dict(id='map-2', what='a map', licence='CC0')], rejected=[]))
out_dir = run / 's' / asked[0]['name'] / 'work' / 'out'
arch = dict(scenes=[dict(scene='A', archive=['photo', 'ghost'], notes={'S1': 'Hang the photograph of the gate on the wall of the lodge, small, left of the door.'}),
                    dict(scene='B', archive=['ghost'])],
            inserts=[dict(file='insert_1.md', title='The route', after=2, bars=2, says='the route of 400 km and the date', archive=['map-2', 'ghost']),
                     ])
was_on = f.CFG.get('archive')
f.CFG['archive'] = True
try:
    got, said6 = revfilm.check_plan(arch, old_film, f.CFG, out_dir, f.REV.grid(), 1, True)
    assert got['inserts'][0]['archive'] == ['map-2', 'ghost'] and got['scenes'][0]['row'] == dict(archive=['photo', 'ghost']), (got['inserts'], got['scenes'][0])
    rows6, more6 = f.REV.rows(got, old_film)
    assert rows6[0]['archive'] == ['photo'] and 'archive' not in rows6[1] and rows6[3]['archive'] == ['map-2'] and rows6[3]['kind'] == 'graphic', rows6
    assert sum('names archive items the pack of this film does not have: ghost' in x for x in more6) == 3 and [s['kept'] for s in got['scenes']] == [False, True, True], (more6, got['scenes'])
    bad6, said7 = revfilm.check_plan(dict(arch, inserts=[dict(arch['inserts'][0], archive='map-2')]), old_film, f.CFG, out_dir, f.REV.grid(), 1, True)
    assert 'archive' not in bad6['inserts'][0] and sum('insert 1: "archive" could not be read' in x for x in said7) == 1, said7
finally:
    f.CFG['archive'] = was_on

# the delivered film: read, never written
assert snapshot(OLD) == before, 'the delivered film was touched'
print('revfilm_plan ok')
