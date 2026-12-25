# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The film's timeline: what a showrunner may declare, and the check of a cut against it. The cuts of the
archived films are replayed: without a timeline every one of them is read as before; with moments declared on
frames that their editor kept, the cut passes, and each way of breaking a pin is caught."""
from _film import *
import c2vtree  # noqa: E402

write(run / 'config.json', dict(scene_runs=['A', 'B', 'C'], fable=False))
f = module('film')
logged = []
f.log = lambda *a: logged.append(' '.join(str(x) for x in a))

# ---- 1. what the showrunner wrote is made valid; what cannot be read is dropped and named
grid = beatlib.grid(120.0, 60.0)                     # one beat is 12 frames, one bar 48
raw = dict(moments=[
    dict(name='the door opens', scene='B', frame=96, pin='hard', what='the latch lifts', at=dict(bar=9, beat=1), hold=[24, 48], not_before=['C']),
    dict(name='the lamp goes out', scene=3, frame=200),                      # a scene by number; soft by default
    dict(name='the door opens', scene='A', frame=5),                         # a name twice
    dict(name='too late', scene='A', frame=5000),                            # outside its scene
    dict(name='nowhere', scene='Q', frame=5),                                # no such scene
    dict(name='odd pin', scene='A', frame=5, pin='firm'),
    dict(name='no such bar', scene='A', frame=5, at=dict(bar=900)),
    'not a moment'],
    intervals=[dict(**{'from': 'the door opens', 'to': 'the lamp goes out'}, frames=344), dict(**{'from': 'the door opens', 'to': 'nobody'}, frames=10)])
tl, notes = timelib.load(raw, [240, 240, 240], grid)
assert [m['name'] for m in tl['moments']] == ['the door opens', 'the lamp goes out'], tl
assert tl['moments'][0] == dict(name='the door opens', scene='B', frame=96, pin='hard', what='the latch lifts', slack=1, at=dict(bar=9, beat=1),
                                hold=[24, 48], not_before=['C'], planned=336), tl['moments'][0]
assert tl['moments'][1]['pin'] == 'soft' and tl['moments'][1]['scene'] == 'C' and len(tl['intervals']) == 1
assert len(notes) == 7, notes
assert timelib.load(dict(moments=[dict(name='x', scene='A', frame=5, at=dict(bar=2))]), [240], None)[0] is None      # a bar without music
assert timelib.load({'moments': 'none'}, [240])[0] is None and timelib.load(None, [240])[0] is None
swapped, notes = timelib.load(dict(moments=[dict(name='late', scene='B', frame=5), dict(name='early', scene='A', frame=5)]), [240, 240])
assert [m['name'] for m in swapped['moments']] == ['early', 'late'] and any('order' in n for n in notes)
text = timelib.for_scene(tl, 'B')
assert 'frame 96' in text and 'the door opens' in text and 'bar 9 beat 1' in text and timelib.for_scene(tl, 'A') == ''

# ---- 2. the check, on a film of three scenes of two shots each (120 + 120 frames)
clips = [dict(id='%s.S%d' % (s, j), scene='run' + s, frames=120, offset=120 * (j - 1)) for s in 'ABC' for j in (1, 2)]
whole = [dict(clip=c['id'], **{'from': 1, 'to': c['frames']}) for c in clips]
when = f.pinned(grid)
assert when(dict(bar=9, beat=1)) == 385 and when(dict(frame=77)) == 77
rep = timelib.check(tl, whole, clips, when, beat_frames=12)
row = rep['moments'][0]
assert row['plays'] == 336 and row['expected'] == 385 and any('moved' in p for p in row['problems']), row     # in order it plays 49 frames early
assert not rep['ok'] and 'hard pin' in rep['problems'][0]
# the same moment pinned where the scenes in order do put it (within its one frame of slack)
tl2 = timelib.load(dict(moments=[dict(raw['moments'][0], at=dict(bar=8, beat=1)), raw['moments'][1]], intervals=raw['intervals']), [240, 240, 240], grid)[0]
rep = timelib.check(tl2, whole, clips, when, beat_frames=12)
assert rep['ok'] and rep['moments'][0]['plays'] == 336 and rep['moments'][0]['expected'] == 337, rep
assert rep['moments'][1]['plays'] == 480 + 200 and rep['intervals'][0]['got'] == 344 and not rep['intervals'][0]['problems']


def cut(*entries):
    return [dict(clip=c, **{'from': a, 'to': b}) for c, a, b in entries]


def problems(parts, t=tl2, reasons=None):
    return ' | '.join(timelib.check(t, parts, clips, when, reasons, 12)['problems'])

lost = cut(('A.S1', 1, 120), ('A.S2', 1, 120), ('B.S1', 1, 60), ('B.S2', 1, 120), ('C.S1', 1, 120), ('C.S2', 1, 120))
assert 'missing' in problems(lost)
twice = cut(('A.S1', 1, 120), ('A.S2', 1, 120), ('B.S1', 1, 120), ('B.S2', 1, 120), ('B.S1', 90, 100), ('C.S1', 1, 120), ('C.S2', 1, 120))
assert 'duplicated' in problems(twice)
early = cut(('A.S1', 1, 120), ('C.S1', 1, 24), ('A.S2', 25, 120), ('B.S1', 1, 120), ('B.S2', 1, 120), ('C.S1', 25, 120), ('C.S2', 1, 120))
assert 'early: C.S1 is seen at film frame 121' in problems(early), problems(early)
held = cut(('A.S1', 1, 120), ('A.S2', 1, 120), ('B.S1', 1, 100), ('B.S2', 21, 120), ('B.S1', 101, 120), ('C.S1', 1, 120), ('C.S2', 1, 120))
assert 'cut inside its hold' in problems(held), problems(held)
late = cut(('A.S1', 1, 120), ('A.S2', 1, 120), ('C.S2', 100, 120), ('B.S1', 1, 120), ('B.S2', 1, 120), ('C.S1', 1, 120))
assert 'moved' in problems(late) and 'early' in problems(late)
# a soft pin: moved without a reason is refused, with one it is accepted and the reason is kept
gone = cut(('A.S1', 1, 120), ('A.S2', 1, 120), ('B.S1', 1, 120), ('B.S2', 1, 120), ('C.S1', 1, 120), ('C.S2', 1, 60))
said = problems(gone)
assert 'the lamp goes out' in said and 'without a reason' in said and 'the door opens' not in said.split('|')[0], said
rep = timelib.check(tl2, gone, clips, when, {'the lamp goes out': 'the shot breaks up after frame 60, so the film ends before it'}, 12)
assert rep['ok'] and len(rep['moved']) == 2 and 'the shot breaks up' in rep['moved'][0], rep       # the moment, and the interval that hangs on it
assert not timelib.check(tl2, lost, clips, when, {'the door opens': 'I liked it better without the door opening at all'}, 12)['ok']      # hard: no reason helps
# the order of two hard moments is itself pinned
order = timelib.load(dict(moments=[dict(name='one', scene='A', frame=10, pin='hard'), dict(name='two', scene='B', frame=10, pin='hard')]), [240, 240, 240])[0]
back = cut(('B.S1', 1, 120), ('A.S1', 1, 120), ('A.S2', 1, 120), ('B.S2', 1, 120), ('C.S1', 1, 120), ('C.S2', 1, 120))
assert 'plays after "two"' in problems(back, order) and problems(whole, order) == ''
# parts that continue each other in their scene are one stretch: a hold may run over the scene's own shot change
over = timelib.load(dict(moments=[dict(name='m', scene='A', frame=118, pin='hard', hold=[10, 10])]), [240])[0]
assert problems(whole, over) == '' and 'hold' in problems(cut(('A.S1', 1, 120), ('B.S1', 1, 120), ('A.S2', 1, 120)), over)
doc = timelib.for_editor(tl2, clips, when)
assert '`B.S1` frame 96' in doc and 'bar 8 beat 1' in doc and 'film frame 337' in doc and '`C`' in doc, doc

# ---- 3. check_edl: the editor's file with a timeline
ok, notes = f.check_edl(dict(clips=whole), clips, None, tl2, when, 12)
assert ok == whole and notes == []
bad, why = f.check_edl(dict(clips=lost), clips, None, tl2, when, 12)
assert bad is None and 'breaks the timeline' in why and 'missing' in why, why
bad, why = f.check_edl(dict(clips=gone), clips, None, tl2, when, 12)
assert bad is None and 'without a reason' in why
ok, notes = f.check_edl(dict(clips=gone, moved={'the lamp goes out': 'the shot breaks up after frame 60'}), clips, None, tl2, when, 12)
assert ok is not None and any(n.startswith('timeline:') for n in notes), notes
# the end of the music is part of the cut: a pinned moment that the trim takes away is missing
bad, why = f.check_edl(dict(clips=whole), clips, 600, tl2, when, 12)
assert bad is None and 'the lamp goes out' in why, why
# extra frames before and after a shot: only when the shot has them
ok, _ = f.check_edl(dict(clips=cut(('A.S1', -1, 122), ('A.S2', 1, 120), ('B.S1', 1, 120), ('B.S2', 1, 120))), clips)
assert ok[0] == dict(clip='A.S1', **{'from': 1, 'to': 120})
spare = [dict(c, handle=2) if c['id'] == 'A.S1' else c for c in clips]
ok, _ = f.check_edl(dict(clips=cut(('A.S1', -5, 125), ('A.S2', 1, 120), ('B.S1', 1, 120), ('B.S2', 1, 120))), spare)
assert ok[0] == dict(clip='A.S1', **{'from': -1, 'to': 122}), ok[0]
pieces, runs, n = timelib.runs_of(ok, spare)
assert n == 124 + 360 and pieces[0]['a'] == 1 and pieces[0]['at'] == 3 and runs[0]['b'] == 120      # the extra frames show no moment

# ---- 4. the archived films: read as before without a timeline, and held to one that their own cut keeps
for name in ARCHIVED:
    fx = archived(name)
    shots = clips_from(fx)
    by = {c['id']: c for c in shots}
    limit = int((fx['show'].get('music_to') or fx['beats']['seconds']) * 24 + 1e-6) if fx['beats'] else None     # as film.music_frames
    if fx['edit']:
        got, notes = f.check_edl(dict(clips=fx['edit']), shots, limit)
        parts, total = f.lay(got, by, limit)
    else:
        parts, total = f.lay(f.default_edl(shots), by, limit)
    if fx['edl']['clips'] and 'clip' in fx['edl']['clips'][0]:
        assert [(p['clip'], p['from'], p['to']) for p in parts] == [(p['clip'], p['from'], p['to']) for p in fx['edl']['clips']], name
    assert total == fx['edl']['frames'], (name, total, fx['edl']['frames'])
    if fx['on_beat']:                                # the count of cuts on a beat that the film's own record holds
        assert beatlib.on_beat(beatlib.starts_of(parts)[0][1:], fx['beats'])['within_1_frame'] == fx['on_beat']['within_1_frame'], name
    # a moment in the middle of the longest part of each scene the cut uses, hard, in the order they play
    seen, moments, k = set(), [], 0
    longest = {}
    for p in parts:
        letter = p['clip'].split('.')[0]
        if p['frames'] > longest.get(letter, (0,))[0]:
            longest[letter] = (p['frames'], p, k)
        k += p['frames']
    grid_x = fx['beats']
    for letter, (n, p, at) in sorted(longest.items(), key=lambda kv: kv[1][2]):
        mid = p['from'] + n // 2
        moments.append(dict(name='middle of ' + letter, scene=letter, frame=by[p['clip']]['offset'] + mid, pin='hard', hold=[min(5, n // 2 - 1), min(5, n // 2 - 1)],
                            at=dict(frame=at + n // 2 + 1)))
    scene_frames = [sum(s['frames'] for s in sc['shots']) for sc in fx['scenes']]
    t, notes = timelib.load(dict(moments=moments), scene_frames, grid_x)
    assert t and len(t['moments']) == len(moments), (name, notes)
    w = f.pinned(grid_x)
    rep = timelib.check(t, parts, shots, w)
    assert all(r['plays'] == r['expected'] for r in rep['moments']), (name, rep['problems'])
    plays = [r['plays'] for r in rep['moments']]     # the timeline is in the order of the scenes: an editor who changed that order moved it
    assert rep['ok'] == (plays == sorted(plays)), (name, rep['problems'])
    if not rep['ok']:
        assert all('it plays' in x for x in rep['problems']), rep['problems']
    if fx['edit']:
        assert (f.check_edl(dict(clips=fx['edit']), shots, limit, t, w)[0] == got) == rep['ok'], name
    if len(parts) > 2:                               # the same cut without its first part: every moment is lost or off its pin
        assert any('missing' in x or 'pinned to' in x for x in timelib.check(t, parts[1:], shots, w)['problems']), name
    short = [dict(p, to=p['from'] + p['frames'] // 2 - 2, frames=p['frames'] // 2 - 1) if p is longest[t['moments'][0]['scene']][1] else p for p in parts]
    assert 'missing' in ' '.join(timelib.check(t, short, shots, w)['problems']), name
    print(name, len(parts), 'parts,', total, 'frames,', len(t['moments']), 'moments,', 'kept' if rep['ok'] else 'their order changed by the editor')

# ---- 5. a film that does not ask for a timeline has none, whatever lies in its folder
(run / 'shared').mkdir(exist_ok=True)
write(run / 'shared' / 'timeline.json', tl2)
assert f.film_timeline() is None
f.CFG['timeline'] = True
assert f.film_timeline()['moments'][0]['name'] == 'the door opens'
roles = (tree / 'roles' / 'EDITOR.md').read_text()
assert 'TIMELINE.md' not in f.variants(roles, timeline=False) and 'TIMELINE.md' in f.variants(roles, timeline=True)
f.CFG['timeline'] = False
assert '<!--' not in f.variants(roles) and 'TIMELINE.md' not in f.variants(roles) and 'timeline.json' not in f.variants((tree / 'roles' / 'SHOWRUNNER.md').read_text())
for word in ('eclipse', 'totality', 'Concorde', 'corona'):          # the mechanism knows no film
    for path in ('timeline.py', 'film.py', 'beats.py', 'master.py', 'roles/EDITOR.md', 'roles/SHOWRUNNER.md', 'roles/SOUND.md'):
        assert word.lower() not in c2vtree.find(path).read_text().lower(), (word, path)
print('ok')
