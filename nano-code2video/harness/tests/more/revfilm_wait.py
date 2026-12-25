# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A revision through the film driver's own main(), with scenes in waves of one. A scene that the revision
continues stops to wait (gate.py): the scene of the next wave is still registered and ends, the delivered scene
without a note takes no place in a wave and is never registered, and the film stops with WAITING_FOR_SCENES,
as a new film does. Then the driver is started again in a fresh module (a restart in the middle), after the copy
of the kept scene lost two frames and its record: the director is not asked a second time, no scene is
registered twice, the notes are not written again, the copy is made whole without touching what was there, and
the film is cut, checked and delivered with its change list."""
from _revfilm import *
import gate
import time

nap = time.sleep

cut = delivered_film()
before = snapshot(OLD)
plan = dict(scenes=[dict(scene='A', notes={'S1': 'The two figures at the gate stand like posts: let them walk towards the camera.'}),
                    dict(scene='B', notes={'S2': dict(note='The flame of the engine is a flat orange cone: give it a core and a flicker.', kind='flame')})],
            keep='Everything else.')
names = ('rA', 'rB', 'rC')


def start():
    """The driver as a fresh process would have it, with stand-ins for the judges and for the scenes' schedulers."""
    f, asked = revision(names=names, cfg=dict(wave=1, cut_judges=1), plan=plan)
    lib.init = lambda *args: None
    seats = []
    f.judge = lambda name, prompt, pics, schema, **kw: seats.append(name)
    f.judged = lambda rows, **kw: {r[0]: None for r in rows}
    f.KIT = root / 'no_kit'
    return f, asked, seats


(root / 'runs.txt').write_text(str(run) + '\n')
f, asked, seats = start()
seen, held = [], [True]


def step(_):
    for n in registered():
        if n in names and n not in seen:
            seen.append(n)
            if n == 'rA' and held[0]:
                gate.block(root / 'rA', '5-revise', 'shot S1 needs a second author', ['-'])
            else:
                finish_scene(f, n, revised={'rA': ['S1'], 'rB': ['S2']}[n])


f.time.sleep = step
assert f.main() == 2
m = lib.read_json(run / 'blocked.json')
assert (m['state'], m['stage'], m['reason'], m['scenes'], m['kind']) == ('WAITING_FOR_SCENES', '2-scenes', 'rA HELD', ['rA'], 'ScenesBlocked'), m
assert registered() == ['run', 'rA', 'rB'] and seen == ['rA', 'rB'], (registered(), seen)
assert (root / 'rB' / 'stop.flag').exists() and (root / 'rC' / 'adopt' / 'as_delivered.json').is_file() and not (root / 'rC' / 'stop.flag').exists()
assert len(asked) == 1 and sorted(p.stem for p in (run / 'stage').glob('*.json')) == ['0-adopt', '0-music', '1-show'], sorted(p.name for p in (run / 'stage').iterdir())
assert f.main() == 2 and len(asked) == 1, 'a revision that waits is not started again without a release'

# the scene is released and ends; meanwhile the copy of the kept scene loses its record and two frames
note = root / 'rA' / 'notes' / 'S1.md'
stamp = lambda p: (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
kept = root / 'rC' / 'farm/out'
was = dict(note=stamp(note), frame=stamp(kept / '1001.png'), receipt=stamp(kept / '1001.json'))
for name in ('2050.png', '2050.json', '2051.png'):
    (kept / name).unlink()
(root / 'rC' / 'adopt' / 'as_delivered.json').unlink()
(kept / '.2051.png.part').write_bytes(b'half a picture')             # what a kill in the middle of a copy leaves
finish_scene(f, 'rA', revised=['S1'])
got = gate.resume(root / 'rA')
assert got['released'] == ['run'] and lib.read_json(run / 'blocked.json') is None, got

f, asked, seats = start()                            # the driver starts again: a fresh module, the same run


def no_wait(s):
    """The scenes are all there: the driver's loop over them must not wait once (a child process may)."""
    assert sys._getframe(1).f_code.co_name != 'stage_scenes', 'nothing is left to wait for'
    nap(min(s, .05))


f.time.sleep = no_wait
rc = f.main()
assert rc == 0 and (run / 'stop.flag').exists(), (rc, (run / 'failed.flag').read_text() if (run / 'failed.flag').exists() else lib.read_json(run / 'blocked.json'))
assert asked == [], 'the director was asked again after a restart'
assert registered() == ['run', 'rA', 'rB'], registered()
assert stamp(note) == was['note'] and stamp(kept / '1001.png') == was['frame'] and stamp(kept / '1001.json') == was['receipt'], 'a restart wrote again what was there'
assert len(list(kept.glob('*.png'))) == 144 and (kept / '2051.png').read_bytes() == (OLD / 'dC' / 'farm/out' / '2051.png').read_bytes()
assert lib.read_json(root / 'rC' / 'adopt' / 'as_delivered.json')['frames'] == 144
stages = sorted(p.stem for p in (run / 'stage').glob('*.json'))
assert stages == ['0-adopt', '0-music', '1-show', '2-scenes', '3-cut', '3-edit', '4-revision'], stages
sc = lib.read_json(run / 'stage/2-scenes.json')
assert sc['scenes']['rC']['as_delivered'] and all(sc['scenes'][n]['ok'] for n in names), sc
cutrec = lib.read_json(run / 'stage/3-cut.json')
assert cutrec['frames'] == 480 and cutrec['cut_by'] == 'editor' and [(p['clip'], p['from'], p['to']) for p in cutrec['parts']] == [(p['clip'], p['from'], p['to']) for p in cut]
for name in ('film_4k.mp4', 'film_1080.mp4'):
    v = cutrec['files'][name]
    assert v['rc'] == 0 and v['check']['frames'] == 480 and len(v['sha256']) == 64, v
rev = lib.read_json(run / 'film' / 'revision.json')
assert [(s['clip'], s['kind'], s['revised'], s['in_cut']) for s in rev['shots']] == [('A.S1', 'change', True, True), ('B.S2', 'flame', True, True)], rev['shots']
assert rev['delivered_untouched'] == {'film_1080.mp4': True} and rev['frames'] == dict(delivered=480, now=480) and rev['cut']['trims'] == []
assert rev['shots'][1]['scene_record']['version'] == 'rev_S2_a' and 'flat orange cone' in rev['shots'][1]['note']
for s in rev['shots']:
    assert sorted(s['files']) == ['after_still', 'after_strip', 'before_still', 'before_strip'] and all((run / 'film' / p).stat().st_size > 500 for p in s['files'].values()), s
assert [n for n in seats if n.startswith('recut_')] == ['recut_0', 'recut_1', 'recut_2'] and rev['checks']['against_delivered']['asked'] == 3
text = (run / 'film' / 'REVISION.md').read_text()
assert '| `B.S2` | flame | yes | yes |' in text and BRIEF in text and 'Everything else.' in text, text
assert '- `B.S2`: revised: the revision does what the note asks' in text and '  - rev_S2_a: kept (does what the note asks 0/3/0, fits the film 1/1/1)' in text, text
st = lib.read_json(run / 'stage/4-revision.json')
assert st['ok'] and st['revised'] == 2 and st['noted_unchanged'] == [] and st['delivered_untouched'] is True and not st['problems'], st
assert snapshot(OLD) == before, 'the delivered film was touched'
print('revfilm_wait ok')
