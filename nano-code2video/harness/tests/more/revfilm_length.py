# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A note that gives its shot another length, at the film level. First the rule of the cut by itself
(revfilm.revised_cut with `was`, the delivered lengths) on a film of six parts at 120 beats a minute (one bar is 48
frames): a shot that is longer now plays its new length where it played and the film keeps its length, the frames
coming off other parts (the director's trims marked `for` the shot first, then the program, never off the longer
shot); the same plan with no version of the new length kept gives the delivered cut, part for part, and the trims
marked `for` the shot are not made; the film may grow instead; a longer shot that cannot be paid plays as many
frames as it played; a shorter shot makes the film shorter or pays for a longer one; a part that played a piece of
the shot keeps its first frame and its distance from the shot's last frame. Then the plan check: `frames` stays
only with the stage `motion` or `shot` and inside the bounds, and the reason is said. Then through the film
driver, both ways (a version of the new length kept; not kept): the cut, every other picture, the sound of the
scene, and what film/REVISION.md and revision.json say about the length."""
import re

from _revfilm import *
import revfilm

grid = beatlib.grid(120.0, 30.0)
shots = [('A.S1', 96), ('A.S2', 48), ('B.S1', 96), ('B.S2', 96), ('C.S1', 48), ('C.S2', 96)]
parts = [part(c, 1, n) for c, n in shots]
clips = [dict(id=c, frames=n, scene='r' + c[0]) for c, n in shots] + [dict(id='D.S1', frames=96, scene='rX')]
WAS = dict(shots)
flat = lambda edl: [(p['clip'], p['from'], p['to']) for p in edl]
begins = lambda edl: dict(zip([p['clip'] for p in edl], revfilm.starts(edl)))
now = lambda **kw: [dict(c, frames=kw.get(c['id'].replace('.', '_'), c['frames'])) for c in clips]
pay = dict(part=6, n=1, end='tail', **{'for': 'B.S1'})

# nothing has another length: the delivered cut, and nothing said about lengths
edl, rep = revfilm.revised_cut(parts, clips, grid=grid, was=WAS)
assert flat(edl) == flat(parts) and rep['frames'] == 480 and rep['lengths'] == [] and not rep['trims'] and not rep['notes'], rep

# B.S1 is 144 frames long now: it plays all of them where it played, one bar comes off another part, the film keeps its length
edl, rep = revfilm.revised_cut(parts, now(B_S1=144), grid=grid, was=WAS)
assert ('B.S1', 1, 144) in flat(edl) and begins(edl)['B.S1'] == 144 and rep['frames'] == rep['delivered_frames'] == 480, (flat(edl), rep)
assert sum(t['frames'] for t in rep['trims']) == 48 and all(t['by'] == 'program' and t['clip'] != 'B.S1' for t in rep['trims']), rep['trims']
assert rep['lengths'] == [dict(clip='B.S1', part=3, was=96, now=144, played=[1, 96], plays=[1, 144], frames=48)] and not rep['left_out'], rep['lengths']
assert all(s % 48 == 0 for s in revfilm.starts(edl)), revfilm.starts(edl)

# the director names the trim that pays for it: that one is made, and no other
edl, rep = revfilm.revised_cut(parts, now(B_S1=144), [], [pay], grid=grid, was=WAS)
assert flat(edl) == flat(parts[:2]) + [('B.S1', 1, 144)] + flat(parts[3:5]) + [('C.S2', 1, 48)] and rep['frames'] == 480, flat(edl)
assert [(t['part'], t['frames'], t['end'], t['by']) for t in rep['trims']] == [(6, 48, 'tail', 'director')], rep['trims']

# the same plan, and no version of the new length was kept: the delivered cut, and the trim that was to pay is not made
edl, rep = revfilm.revised_cut(parts, clips, [], [pay], grid=grid, was=WAS)
assert flat(edl) == flat(parts) and rep['frames'] == 480 and not rep['trims'] and rep['lengths'] == [], rep
# ... while a trim that is for no shot is a trim like any other, and a sequence is paid without the trim that was for the shot
edl, rep = revfilm.revised_cut(parts, clips, [dict(name='insert_1.md', clips=['D.S1'], after=2, bars=1)], [pay], grid=grid, was=WAS)
assert rep['frames'] == 480 and ('C.S2', 1, 96) in flat(edl) and [t['by'] for t in rep['trims']] == ['program'], rep

# the film may grow by one bar: nothing comes off
edl, rep = revfilm.revised_cut(parts, now(B_S1=144), grid=grid, grow=1, was=WAS)
assert flat(edl) == flat(parts[:2]) + [('B.S1', 1, 144)] + flat(parts[3:]) and rep['frames'] == 528 and not rep['trims'], rep


def pinned(clip, at):
    def valid(edl):
        got = begins(edl).get(clip)
        return (edl, None) if got == at else (None, '%s begins at %s, pinned to %d' % (clip, got, at))
    return valid


def both(*checks):
    def valid(edl):
        for v in checks:
            if v(edl)[0] is None:
                return v(edl)
        return edl, None
    return valid


# the shot after it is pinned to its place: the director's trim would move it, so the bar comes off before the longer shot
edl, rep = revfilm.revised_cut(parts, now(B_S1=144), [], [pay], grid=grid, valid=pinned('B.S2', 240), was=WAS)
assert flat(edl) == [('A.S1', 1, 48), ('A.S2', 1, 48), ('B.S1', 1, 144)] + flat(parts[3:]) and rep['frames'] == 480 and [t['by'] for t in rep['trims']] == ['program'], (flat(edl), rep)
# no trim can pay for it (the shots before and after it are pinned): the shot plays as many frames as it played, and the reason is kept
edl, rep = revfilm.revised_cut(parts, now(B_S1=144), [], [pay], grid=grid, valid=both(pinned('A.S2', 96), pinned('B.S2', 240)), was=WAS)
assert flat(edl) == flat(parts) and rep['frames'] == 480 and not rep['trims'], (flat(edl), rep)
assert rep['left_out'][0]['name'] == 'the new length of B.S1' and 'pinned to' in rep['left_out'][0]['why'] and 'plays 96 frames from frame 1, as it did' in rep['left_out'][0]['why'], rep['left_out']
assert rep['lengths'] == [dict(clip='B.S1', part=3, was=96, now=144, played=[1, 96], plays=[1, 96], frames=0, taken=False)], rep['lengths']
# a pin before the shot leaves room after it
edl, rep = revfilm.revised_cut(parts, now(B_S1=144), grid=grid, valid=pinned('A.S2', 96), was=WAS)
assert ('B.S1', 1, 144) in flat(edl) and rep['frames'] == 480 and all(t['part'] > 3 for t in rep['trims']), rep

# a shorter shot: the film is that much shorter and nothing else moves; with a longer shot beside it, it pays for that one
edl, rep = revfilm.revised_cut(parts, now(B_S1=48), grid=grid, was=WAS)
assert flat(edl) == flat(parts[:2]) + [('B.S1', 1, 48)] + flat(parts[3:]) and rep['frames'] == 432 and rep['delivered_frames'] == 480 and not rep['trims'], rep
assert rep['lengths'] == [dict(clip='B.S1', part=3, was=96, now=48, played=[1, 96], plays=[1, 48], frames=-48)] and not rep['notes'], rep
edl, rep = revfilm.revised_cut(parts, now(B_S1=48, C_S2=144), grid=grid, was=WAS)
assert ('B.S1', 1, 48) in flat(edl) and ('C.S2', 1, 144) in flat(edl) and rep['frames'] == 480 and not rep['trims'] and len(rep['lengths']) == 2, rep

# a part that played a piece of the shot (frames 1-80 of 96): it keeps its first frame and ends 16 frames before the last one, as it did
piece = parts[:2] + [part('B.S1', 1, 80)] + parts[3:]
edl, rep = revfilm.revised_cut(piece, now(B_S1=144), grow=48, was=WAS)             # (no beat grid: lengths in frames)
assert ('B.S1', 1, 128) in flat(edl) and rep['frames'] == 464 + 48 and not rep['trims'] and rep['lengths'][0]['plays'] == [1, 128], rep
edl, rep = revfilm.revised_cut(piece, now(B_S1=144), was=WAS)
assert ('B.S1', 1, 128) in flat(edl) and rep['frames'] == 464 and sum(t['frames'] for t in rep['trims']) == 48, rep
edl, rep = revfilm.revised_cut(piece, now(B_S1=48), was=WAS)
assert ('B.S1', 1, 32) in flat(edl) and rep['frames'] == 464 - 48 and rep['lengths'][0]['frames'] == -48, rep
# a shot that plays in two parts: the part with its latest frames takes the new length, the other plays what it played
two = [parts[0], part('B.S1', 1, 48), parts[1], part('B.S1', 49, 96)] + parts[3:]
edl, rep = revfilm.revised_cut(two, now(B_S1=144), grid=grid, grow=1, was=WAS)
assert flat(edl)[1] == ('B.S1', 1, 48) and flat(edl)[3] == ('B.S1', 49, 144) and rep['frames'] == 528 and rep['lengths'][0]['part'] == 4, flat(edl)
# without the delivered lengths (a caller of before): a shot with more frames plays what it played
edl, rep = revfilm.revised_cut(parts, now(B_S1=144), grid=grid)
assert flat(edl) == flat(parts) and not rep.get('lengths'), rep

# ---- the plan check, on a delivered film with these six shots
cut = delivered_film()
before = snapshot(OLD)
LONG = 'The aircraft leaves the shadow too quickly: hold it and the Sun in one frame before the film goes on.'
plan = dict(scenes=[dict(scene='B', notes={'S1': dict(note=LONG, kind='longer', stage='motion', frames=144)})], trims=[dict(part=6, bars=1, **{'for': 'B.S1'})], keep='The light.')
f, asked = revision(cfg=dict(cut_judges=0), plan=plan)
f.KIT = root / 'no_kit'
f.judge = lambda name, prompt, pics, schema, **kw: None
f.judged = lambda rows, **kw: {r[0]: None for r in rows}
f.REV.adopt()
write(run / 'stage/0-music.json', f.REV.music())
old = f.REV.old()
check = lambda raw, cfg=None: revfilm.check_plan(raw, old, f.CFG | (cfg or {}), None, f.REV.grid())
note = lambda p, letter='B', sid='S1': next(s for s in p['scenes'] if s['letter'] == letter)['notes'][sid]
got, said = check(plan)
assert note(got)['frames'] == 144 and note(got)['stage'] == 'motion' and got['trims'] == [dict(part=6, n=1, end='tail', **{'for': 'B.S1'})] and not said, (got['trims'], said)
text = revfilm.note_text(note(got), got['keep'])
assert text.startswith('stage: motion\nframes: 144\n\nThe aircraft leaves'), text
with_note = lambda **kw: dict(plan, scenes=[dict(scene='B', notes={'S1': dict(dict(note=LONG, kind='longer', stage='motion', frames=144), **kw)})])
got, said = check(with_note(stage='shot'))
assert note(got)['frames'] == 144 and not said, said
# a stage that cannot change the length, no stage at all, a length out of bounds, one that cannot be read: the note stays, the length does not, and the trim is one like any other
for kw, why in ((dict(stage='fix'), 'only a note of the stage `motion` or `shot` can change the length'), (dict(stage=None), 'only a note of the stage'),
                (dict(frames=2000), 'a shot of 96 frames can get 12 to 288 frames'), (dict(frames=6), 'can get 12 to 288 frames'), (dict(frames='long'), '"frames" could not be read')):
    got, said = check(with_note(**kw))
    assert 'frames' not in note(got) and note(got)['note'] == LONG and 'for' not in got['trims'][0], (kw, note(got), got['trims'])
    assert any(why in x for x in said) and any('it is a trim like any other' in x for x in said), (kw, said)
    assert 'frames:' not in revfilm.note_text(note(got)), kw
got, said = check(with_note(frames=96))                                           # the length it has: nothing to say
assert 'frames' not in note(got) and not [x for x in said if 'trim' not in x], said
got, said = check(with_note(frames=288), dict(revise_length_max=2))               # the film sets how much longer a note may make a shot
assert 'frames' not in note(got) and any('can get 12 to 192 frames' in x for x in said), said
got, said = check(with_note(frames=400), dict(revise_length_max=5))
assert note(got)['frames'] == 400, said
# trims that do not pay for all of it: the plan stands, and it is said that a program takes the rest
got, said = check(with_note(frames=192))
assert note(got)['frames'] == 192 and len(said) == 1 and 'the new length of B.S1 adds 96 frames and the trims marked for it take 48 off' in said[0], said
got, said = check(with_note(frames=900, fallbacks=[dict(note='Or hold the two for one bar only: ' + LONG, stage='motion', frames=120)]), dict(revise_rounds=2))
assert 'frames' not in note(got) and note(got)['fallbacks'][0]['frames'] == 120 and got['trims'][0]['for'] == 'B.S1', (note(got), said)
assert '--- fallback ---\nstage: motion\nframes: 120\n' in revfilm.note_text(note(got)), revfilm.note_text(note(got))

# ---- through the film: the director is told, the scene keeps a version of 144 frames, and the cut plays it
show = f.REV.show()
told = asked[0]['text']
about = told[told.find('A shot that gets another length'):][:1800]
for line in ('A shot that gets another length', 'up to 3 times the delivered', 'one bar is 48.0 frames', '(the film keeps its length)', 'each with `"for"` and the shot'):
    assert line in re.sub(r'\s+', ' ', about), (line, about)
assert '@LENGTH' not in told and '"frames": 196' in told and '"for": "D.S1"' in told
write(run / 'stage/1-show.json', show)
sc, reg = run_scenes(f, show, revised={'rB': ['S1']}, frames={'rB': {'S1': 144}})
assert not isinstance(sc, Exception) and reg == ['rB'], (sc, reg)
assert (root / 'rB' / 'notes' / 'S1.md').read_text().startswith('stage: motion\nframes: 144\n\nThe aircraft'), (root / 'rB' / 'notes' / 'S1.md').read_text()[:200]
ed = f.REV.edit(show, sc)
edl = ed['edl']
assert flat(edl) == flat(cut[:2]) + [('B.S1', 1, 144)] + flat(cut[3:5]) + [('C.S2', 1, 48)] and ed['revision']['frames'] == 480, flat(edl)
assert [(t['part'], t['frames'], t['by']) for t in ed['revision']['trims']] == [(6, 48, 'director')] and ed['revision']['lengths'][0]['plays'] == [1, 144], ed['revision']
new, was_pics = pictures_of(f, show, sc, edl), delivered_pictures(cut)
assert len(new) == 480 and new[:144] == was_pics[:144] and new[288:432] == was_pics[240:384] and new[432:] == was_pics[384:432], 'an untouched shot does not play its delivered frames'
assert not set(new[144:288]) & set(was_pics) and len(set(new[144:288])) == 144, 'the longer shot does not play 144 pictures of its own'
write(run / 'stage/3-edit.json', ed)
res, by = f.make_cut(show, sc, ed, only='4k')
f.check_cut(show, res['parts'])
write(run / 'stage/3-cut.json', res)
assert res['frames'] == 480 and [p['frames'] for p in res['parts']] == [96, 48, 144, 96, 48, 48], res['parts']
with wave.open(str(root / 'rB' / 'sound' / 'ambience.wav')) as w:               # the scene's track: 144 and 96 frames, and the second shot's sound in its new place
    assert w.getnframes() == 240 * 2000, w.getnframes()
    w.setpos(144 * 2000)
    moved = w.readframes(96 * 2000)
with wave.open(str(OLD / 'dB' / 'sound' / 'ambience.wav')) as w:
    w.setpos(96 * 2000)
    assert moved == w.readframes(96 * 2000), 'the sound of the shot after the longer one is not its delivered sound'
out = f.REV.deliver(show, sc, res)
assert out['ok'] and not out['problems'] and out['revised'] == 1, out
rev = f.read_json(run / 'film' / 'revision.json')
assert [(s['clip'], s['revised'], s['length']) for s in rev['shots']] == [('B.S1', True, dict(delivered=96, asked=[144], now=144))], rev['shots']
assert rev['cut']['lengths'] == ed['revision']['lengths'] and rev['frames'] == dict(delivered=480, now=480), rev['frames']
text = (run / 'film' / 'REVISION.md').read_text()
for line in ('`B.S1` is 144 frames long now (delivered: 96; asked: 144): part 3 of the cut plays its frames 1-144 where it played 1-96, 48 frames more.', 'The time came from the trims below.'):
    assert line in text, (line, text)

# ---- the same plan, and the scene keeps the delivered shot (no version of the new length passed the vote): the delivered cut
shutil.move(str(root / 'rB' / 'farm' / 'out'), str(root / 'rB_out_144'))
finish_scene(f, 'rB')
ed2 = f.REV.edit(show, sc)
assert flat(ed2['edl']) == flat(cut) and ed2['revision']['frames'] == 480 and not ed2['revision']['trims'] and ed2['revision']['lengths'] == [], ed2['revision']
assert pictures_of(f, show, sc, ed2['edl']) == was_pics, 'the film is not the delivered film, picture for picture'
write(run / 'stage/3-edit.json', ed2)
res2, by = f.make_cut(show, sc, ed2, only='4k')
write(run / 'stage/3-cut.json', res2)
out = f.REV.deliver(show, sc, res2)
assert out['ok'] and out['revised'] == 0, out
rev = f.read_json(run / 'film' / 'revision.json')
assert [(s['clip'], s['revised'], s['length']) for s in rev['shots']] == [('B.S1', False, dict(delivered=96, asked=[144], now=96))], rev['shots']
text = (run / 'film' / 'REVISION.md').read_text()
assert '`B.S1`: another length was asked (144 frames; delivered: 96). No version of another length was kept: the shot plays its delivered length, and nothing was taken off elsewhere for it.' in text, text
assert {k: v[0] for k, v in snapshot(OLD).items()} == {k: v[0] for k, v in before.items()}, 'the delivered film was touched'
print('revfilm_length ok')
