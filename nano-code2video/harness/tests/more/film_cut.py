# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The cut of a film, end to end on a small fake film (pictures and sound as the farm leaves them, no session):
the masters and their check, a film planned on a tempo whose music file arrives before the cut, the mix and
what fails it, the timeline in the cut's record, the quality-check hook and shots with extra frames."""
from _film import *

# two scenes of two shots; planned on 120 beats a minute (one beat is 12 frames), no music file yet
f, show, sc = film_run([[48, 36], [36, 48]], cfg=dict(tempo=120, music_seconds=20, editor=True), levels=[-20.0, -32.0])
f.log = lambda *a: print(*a)
f.KIT = root / 'no_kit'                              # whatever kits the install has: this film is cut without one, until part 8
st = f.stage_music()
assert st['ok'] and not st['analysed'] and st['sha256'] is None and f.has_music()
assert 'a plan' in (f.MUSIC / 'BEATS.md').read_text()
clips = f.clips_of(show, sc)
assert [c['id'] for c in clips] == ['A.S1', 'A.S2', 'B.S1', 'B.S2'] and all('handle' not in c for c in clips)
edit = dict(clips=[dict(clip='A.S1', **{'from': 1, 'to': 48}), dict(clip='B.S1', **{'from': 1, 'to': 36}), dict(clip='A.S2', **{'from': 1, 'to': 36}),
                   dict(clip='B.S2', **{'from': 1, 'to': 48})])
edl, notes = f.check_edl(edit, clips, f.music_frames(show))
ed = dict(ok=True, edl=edl)

# ---- 1. no music file: cut on the plan, ambience only, both masters as meant
res, by = f.make_cut(show, sc, ed)
assert res['frames'] == 168 and res['cut_by'] == 'editor' and res['on_beat'] == dict(cuts=3, within_1_frame=3, on_bar=1, median_frames=0.0), res['on_beat']
assert 'conform' not in res and 'qc' not in res and 'timeline' not in res and res['encode_failed'] == [] and not res['sound']['music']
for name in ('film_4k.mp4', 'film_1080.mp4'):
    v = res['files'][name]
    assert v['rc'] == 0 and v['check']['frames'] == 168 and v['check']['pairs'] == 336000 and v['check']['colour'] == master.WANT_COLOUR and len(v['sha256']) == 64, v
    assert pairs_in(run / 'film' / name) == 336000
assert res['files']['film_4k.mp4']['check']['size'] == [256, 144] and res['files']['film_1080.mp4']['check']['size'] == [1920, 1080]
steps = res['sound']['steps']
assert len(steps) == 3 and all(not s['joined'] for s in steps) and 9 < abs(steps[0]['step_db']) < 15 and all(s['lowest_db'] > -40 for s in steps), steps
assert len(master.read_wav(run / 'film' / 'ambience.wav')) == 336000
assert json.loads((run / 'film' / 'edl.json').read_text())['conformed'] is False
plain = [(p['clip'], p['from'], p['to']) for p in res['parts']]

# ---- 2. the music arrives, a little faster than planned: found, the cut moved onto it, mixed, three masters
true = clicks(root / 'song.wav', 126.0, 20.0)
f.CFG['music'] = str(root / 'song.wav')
res, by = f.make_cut(show, sc, ed)
c = res['conform']
assert c['done'] and c['shift'] == 0 and c['analysed'] and abs(c['tempo'] - 126) < 1.5, {k: v for k, v in c.items() if k != 'rows'}
assert c['frames_after'] == res['frames'] < c['frames_before'] == 168
assert c['on_planned_grid']['within_1_frame'] == 3 and c['after']['within_1_frame'] >= 2 and c['before']['within_1_frame'] < 2, (c['before'], c['after'])
assert all(n['from'] == o[1] and n['to'] <= o[2] for n, o in zip(res['parts'], plain)) and res['parts'][-1]['to'] == 48
cuts = beatlib.starts_of(res['parts'])[0][1:]
assert all(min(abs(s - t * 24) for t in true) <= 1.5 for s in cuts), (cuts, [round(t * 24, 1) for t in true[:16]])
assert res['on_beat'] == c['after'] and (run / 'film' / 'music' / 'beats.json').exists()
assert json.loads((run / 'film' / 'edl.json').read_text())['conformed'] is True
assert res['sound']['music'] and res['sound']['mix']['ambience_db'] == -14.0 and set(res['files']) == {'film_4k.mp4', 'film_1080.mp4', 'film_1080_no_music.mp4'}
n = res['frames']
for name, v in res['files'].items():
    assert v['rc'] == 0 and v['check']['frames'] == n and v['check']['pairs'] == n * 2000, (name, v)
assert len(master.read_wav(run / 'film' / 'mix.wav')) == n * 2000
assert not (run / 'film' / 'seq' / ('%06d.png' % (n + 1))).exists() and (run / 'film' / 'seq' / ('%06d.png' % n)).exists()

# ---- 3. switches: no conform; a level for the ambience; null means the default
f.CFG.update(conform=False, ambience_db=None)
res, _ = f.make_cut(show, sc, ed, only='4k')
assert not res['conform']['done'] and 'switched off' in res['conform']['why'] and [(p['clip'], p['from'], p['to']) for p in res['parts']] == plain
assert res['sound']['mix']['ambience_db'] == -14.0 and set(res['files']) == {'film_4k.mp4'}      # `only` picks the files; the small one keeps this test quick
f.CFG.update(conform=True, ambience_db=-8)
assert f.make_cut(show, sc, ed, only='4k')[0]['sound']['mix']['ambience_db'] == -8.0

# ---- 4. music that is slower than the plan: the cut stays, the record says why, the film is still made
clicks(root / 'slow.wav', 112.0, 20.0)
f.CFG['music'] = str(root / 'slow.wav')
res, _ = f.make_cut(show, sc, ed, only='4k')
assert not res['conform']['done'] and 'grow' in res['conform']['why'] and [(p['clip'], p['from'], p['to']) for p in res['parts']] == plain
assert res['files']['film_4k.mp4']['rc'] == 0 and res['sound']['music']

# ---- 5. a film that asks for music and cannot have it does not pass as mixed
f.CFG['music'] = str(root / 'not_there.mp3')
try:
    f.make_cut(show, sc, ed, only='4k')
except RuntimeError as e:
    assert 'film mix failed' in str(e) and 'could not be decoded' in str(e), e
else:
    raise AssertionError('a film without its music passed')
(root / 'broken.mp3').write_bytes(b'not music' * 100)
f.CFG['music'] = str(root / 'broken.mp3')
try:
    f.make_cut(show, sc, ed, only='4k')
except RuntimeError as e:
    assert 'film mix failed' in str(e), e
else:
    raise AssertionError('a film with unreadable music passed')
f.CFG['music'] = None

# ---- 6. a master that fails its check is a failed encode: the cut stage has nothing to flag as done
real = master.check
master.check = lambda *a, **k: dict(real(*a, **k), ok=False, problems=['sound of 1 sample pairs'])
try:
    f.make_cut(show, sc, ed)
except RuntimeError as e:
    assert 'encoding failed' in str(e) and 'not the master that was meant' in str(e), e
else:
    raise AssertionError('masters that failed their check passed')
master.check = lambda ff_, path, *a, **k: dict(real(ff_, path, *a, **k), ok=False, problems=['x']) if '4k' in str(path) else real(ff_, path, *a, **k)
res, _ = f.make_cut(show, sc, ed)
assert res['encode_failed'] == ['film_4k.mp4'] and 'sha256' not in res['files']['film_4k.mp4']      # film.main fails the stage on this list
master.check = real

# ---- 7. the timeline in the cut: where each moment plays; the planned order may break it, and that is recorded
f.CFG['timeline'] = True
tl, _ = timelib.load(dict(moments=[dict(name='first', scene='A', frame=49, pin='hard', at=dict(bar=2, beat=1)),
                                    dict(name='second', scene='B', frame=20, pin='soft')]), [84, 84], f.read_json(f.MUSIC / 'beats.json'))
write(f.SHARED / 'timeline.json', tl)
when = f.pinned(f.read_json(f.MUSIC / 'beats.json'))
assert when(dict(bar=2, beat=1)) == 49
bad, why = f.check_edl(edit, clips, None, tl, when, 12)
assert bad is None and 'hard pin' in why and 'pinned to 49' in why, why      # this edit puts a shot of B before the moment: it plays at 85
edit2 = dict(clips=[edit['clips'][0], edit['clips'][2], edit['clips'][1], edit['clips'][3]])
got, notes = f.check_edl(edit2, clips, None, tl, when, 12)
assert got is not None, notes
res, _ = f.make_cut(show, sc, dict(ok=True, edl=got), only='4k')
assert res['timeline']['ok'] and [m['plays'] for m in res['timeline']['moments']] == [49, 104], res['timeline']
res, _ = f.make_cut(show, sc, ed, only='4k')            # a cut that breaks it (as the planned order may): made, and said
assert not res['timeline']['ok'] and res['files']['film_4k.mp4']['rc'] == 0
# with the faster music the pin moves with its bar, and the conformed cut still keeps it
f.CFG['music'] = str(root / 'song.wav')
res, _ = f.make_cut(show, sc, dict(ok=True, edl=got), only='4k')
json.dumps(res)                                      # what a stage keeps must be plain data
m = res['timeline']['moments'][0]
assert res['conform']['done'] and res['timeline']['ok'] and m['plays'] == m['expected'] < 49, (m, res['conform'].get('why'))
f.CFG.update(music=None, timeline=False)

# ---- 8. the quality-check kit: called when the install has one, a report only
fake = root / 'fakekit'
(fake / 'qc').mkdir(parents=True)
(fake / 'qc' / 'qc.py').write_text('import json, sys, pathlib\nassert sys.argv[1] == "film"\nout = pathlib.Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)\n'
                                   'edl = json.loads((pathlib.Path(sys.argv[2]) / "edl.json").read_text())\n'
                                   '(out / "qc.json").write_text(json.dumps(dict(ok=False, frames=edl["frames"], findings=[1, 2])))\nsys.exit(3)\n')
f.KIT = fake
res, _ = f.make_cut(show, sc, ed, only='4k')
assert res['qc']['rc'] == 3 and res['qc']['summary'] == dict(ok=False, frames=168) and res['encode_failed'] == [], res['qc']     # its verdict does not fail the cut
f.CFG['qc'] = False
assert 'qc' not in f.make_cut(show, sc, ed, only='4k')[0]
f.CFG['qc'] = True
f.KIT = tree / 'kit'

# ---- 9. shots with extra frames before and after: usable by the cut when they are there, ignored when the plan has none
f2, show2, sc2 = film_run([[48, 36], [36, 48]], cfg=dict(editor=True), handle=3, prefix='h')
f2.KIT = root / 'no_kit'
clips2 = f2.clips_of(show2, sc2)
assert all(c['handle'] == 3 for c in clips2)
got, _ = f2.check_edl(dict(clips=[dict(clip='A.S1', **{'from': -9, 'to': 99}), dict(clip='A.S2', **{'from': 1, 'to': 36}), dict(clip='B.S1', **{'from': 0, 'to': 36}),
                                  dict(clip='B.S2', **{'from': 1, 'to': 48})]), clips2)
assert (got[0]['from'], got[0]['to'], got[2]['from']) == (-2, 51, 0), got
res, by2 = f2.make_cut(show2, sc2, dict(ok=True, edl=got), only='4k')
assert res['frames'] == 54 + 36 + 37 + 48 and res['files']['film_4k.mp4']['rc'] == 0
first = os.path.realpath(run / 'film' / 'seq' / '000001.png')
assert first.endswith('/hA/farm/out/0998.png'), first      # frame -2 of the shot: two pictures before its first
(root / 'hA' / 'farm' / 'out' / '0998.png').rename(root / 'hA' / 'farm' / 'out' / '0998.away')     # extra frames that are not all there: as many as are, on both sides
assert [c.get('handle') for c in f2.clips_of(show2, sc2)][:2] == [2, 3]
print('ok')
