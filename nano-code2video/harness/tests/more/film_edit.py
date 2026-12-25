# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The timeline from the showrunner's file to the editor's cut, without a model: stand-in sessions. The
showrunner writes a timeline with one moment that cannot be read; the valid ones are published and each scene is
told its own. The first editor writes a cut that breaks a hard pin; it is refused, and the second is told why,
writes a cut that keeps the pin and moves a soft one with a reason; the stage keeps the reason. A film without
a timeline gives its showrunner and its editor the same task and material as before."""
from _film import *

f, show, sc = film_run([[48, 36], [36, 48]], cfg=dict(tempo=120, music_seconds=20, editor=True, timeline=True))
f.log = lambda *a: print(*a)
assert f.stage_music()['ok']
grid = f.read_json(f.MUSIC / 'beats.json')
declared = dict(moments=[dict(name='first', scene='A', frame=49, pin='hard', at=dict(bar=2, beat=1), what='the second shot begins'),
                         dict(name='second', scene='B', frame=20),
                         dict(name='third', scene='C', frame=20, pin='hard')])          # the film has two scenes
part = lambda c, a, b: dict(clip=c, **{'from': a, 'to': b})
answers = [dict(clips=[part('A.S1', 1, 48), part('B.S1', 1, 36), part('A.S2', 1, 36), part('B.S2', 1, 48)], note='a shot of B first'),
           dict(clips=[part('A.S1', 1, 48), part('A.S2', 1, 36), part('B.S1', 25, 36), part('B.S2', 1, 48)], note='in order',
                moved={'second': 'the first second of that shot is a dead frame, so the scene opens later'})]
seen = []


def session(name, text, role, files=(), **kw):
    d = run / 's' / name
    out = d / 'work' / 'out'
    out.mkdir(parents=True)
    if role == 'showrunner':
        showtext.append(text)
        (out / 'BIBLE.md').write_text('One evening, two rooms.\n')
        for i in (1, 2):
            (out / ('scene_%d.md' % i)).write_text('"Room %d"\n\n' % i + 'A room with a table, a lamp and a window; dust in the light. ' * 4 + '\n')
        (out / 'shared.py').write_text('LAMP = (1.0, 0.8, 0.6)\n')
        write(out / 'film.json', dict(title='Two rooms', scenes=[dict(id='A', file='scene_1.md', title='Room 1'), dict(id='B', file='scene_2.md', title='Room 2')]))
        if f.CFG['timeline']:
            write(out / 'timeline.json', declared)
    else:
        seen.append(dict(name=name, text=text, files=[rel for _, rel in files]))
        write(out / 'edit.json', answers[len(seen) - 1])
    return d

showtext = []
f.new_session = session
f.submit = lambda *a, **k: None
f.wait = lambda names: {n: dict(rc=0) for n in names}
f.code_task = lambda name, *a, **k: run / 's' / name
f.evidence.admit = lambda d, *a: True

# the showrunner stage: the valid moments are published, the unreadable one is named, each scene is told its own
show = f.stage_show()
assert 'timeline.json' in showtext[0] and 'the door opens' in showtext[0] and '@' not in showtext[0], [w for w in showtext[0].split() if '@' in w]
assert show['timeline']['moments'] == [['first', 'A', 49, 'hard'], ['second', 'B', 20, 'soft']] or show['timeline']['moments'] == [('first', 'A', 49, 'hard'), ('second', 'B', 20, 'soft')]
assert len(show['timeline']['notes']) == 1 and 'third' in show['timeline']['notes'][0], show['timeline']
tl = f.film_timeline()
assert [m['name'] for m in tl['moments']] == ['first', 'second'] and tl['moments'][0]['at'] == dict(bar=2, beat=1)
one, two = (run / 'scenes' / '1.md').read_text(), (run / 'scenes' / '2.md').read_text()
assert 'frame 49 (2.00 s into the scene): "first": the second shot begins' in one and 'bar 2 beat 1' in one and '"second"' not in one
assert 'frame 20' in two and '"second"' in two and '"first"' not in two
json.dumps(show)

res = f.stage_edit(show, sc)
json.dumps(res)
assert res['ok'] and [t['valid'] for t in res['tries']] == [False, True], res['tries']
assert 'breaks the timeline' in res['tries'][0]['notes'] and 'pinned to 49' in res['tries'][0]['notes']
assert 'TIMELINE.md' in seen[0]['files'] and 'BEATS.md' in seen[0]['files'] and 'A cut before yours was refused' not in seen[0]['text']
assert 'A cut before yours was refused' in seen[1]['text'] and 'pinned to 49' in seen[1]['text']
for text in (seen[0]['text'], seen[1]['text']):
    assert 'The timeline binds the cut' in text and '"moved"' in text and '@' not in text.replace('@ ', ''), [w for w in text.split() if '@' in w]
doc = (run / 'edit' / 'TIMELINE.md').read_text()
assert '`A.S2` frame 1' in doc and 'film frame 49' in doc and 'hard' in doc
assert res['timeline']['ok'] and len(res['timeline']['moved']) == 1 and 'dead frame' in res['timeline']['moved'][0]
assert [m['plays'] for m in res['timeline']['moments']] == [49, None] and res['timeline']['moments'][1]['reason']
assert any(n.startswith('timeline:') for n in res['tries'][1]['notes'])
f.KIT = root / 'no_kit'
cut, _ = f.make_cut(show, sc, res, only='4k')                 # the cut keeps the editor's reason with the film
assert cut['timeline']['ok'] and 'dead frame' in cut['timeline']['moved'][0] and cut['cut_by'] == 'editor'
json.dumps(cut)

# without a timeline: no TIMELINE.md, the old table, no word of it in the task, and one valid cut is enough
f.CFG['timeline'] = False
seen.clear()
answers[0] = answers[1] = dict(clips=[part('A.S1', 1, 48), part('B.S1', 1, 36), part('A.S2', 1, 36), part('B.S2', 1, 48)])
for d in (run / 's' / 'edit', run / 's' / 'edit2'):
    d.rename(run / 's' / (d.name + '.first'))
(run / 's' / 'show').rename(run / 's' / 'show.first')
before = (run / 'scenes' / '1.md').read_text()
show = f.stage_show()
assert f.film_timeline() is None
assert 'timeline' not in show and 'imeline' not in showtext[1]
assert (run / 'scenes' / '1.md').read_text() == before.split('\n\nThe film has a timeline')[0].rstrip('\n') + '\n'
res = f.stage_edit(show, sc)
assert res['ok'] and len(res['tries']) == 1 and 'timeline' not in res
assert 'TIMELINE.md' not in seen[0]['files'] and 'imeline' not in seen[0]['text'] and 'moved' not in seen[0]['text']
table = (run / 'edit' / 'CLIPS.md').read_text()
assert '| clip | scene | size | frames | seconds | what the shot is for |\n|---|---|---|---|---|---|\n' in table and 'spare' not in table
print('ok')
