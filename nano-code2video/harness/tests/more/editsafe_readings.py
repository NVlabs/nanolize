# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Readings that run: what a shot shows of something that only goes one way (a clock, a counter, a level), from the
showrunner's declaration to the editor's cut, without a model.

1. The rules (timeline.py): what a declaration and a shot's readings may hold; a cut in which a later reading plays
   before an earlier one is refused with both shots and both values; a step back in plan order is also
   refused; a free run ("any"), a slack and a place to start again are honoured; a run only a scene names is
   that scene's own.
2. A film with `timeline_runs`: the showrunner is told how to declare runs and declares one; every scene's
   config gets it; the shots' readings reach the list of sources and the editor's list; the first stand-in
   editor puts a later reading first and is refused, the second is told why and edits again; the record of the
   edit says where each run stands.
3. The same cut with the run declared free is taken. A timeline that holds moments and runs: the runs are added
   to the published moments, and the moments are read as before.
4. A film without `timeline_runs`: nothing of this is in its sources, its tasks or its checks."""
from _film import *

part = lambda c, a, b: dict(clip=c, **{'from': a, 'to': b})
rd = lambda run, a, b, **kw: dict(dict(run=run, **{'from': float(a), 'to': float(b)}), **kw)

# ---------------------------------------------------------------- 1. the rules
runs, notes = timelib.load_runs(dict(runs=[dict(name='Wall  Clock', order='up', unit='s', what='the clock over the door', resets=['c']),
                                           dict(name='fuel', order='down', slack=0.5), dict(name='needle', order='any'), dict(name='wall clock'),
                                           dict(name='odd', order='sideways'), dict(name='far', resets=['Q']), 'no run']), 3)
assert [r['name'] for r in runs] == ['wall clock', 'fuel', 'needle'] and runs[0]['resets'] == ['C'] and runs[1]['slack'] == 0.5 and len(notes) == 4, (runs, notes)
assert timelib.load_runs(None) == ([], []) and timelib.load_runs(dict(moments=[])) == ([], [])
got, notes = timelib.shot_readings([dict(run='Wall clock', **{'from': 30, 'to': 32.5}, shows=' 0:00:30 '), dict(run='fuel', **{'from': 9}), dict(run='speed', channel='speed'),
                                    dict(run='fuel', **{'from': 8}), dict(run='x'), dict(run='y', **{'from': 'soon'}), dict(**{'from': 1})])
assert got == [rd('wall clock', 30, 32.5, shows='0:00:30'), rd('fuel', 9, 9), dict(run='speed', channel='speed')] and len(notes) == 4, (got, notes)
r = rd('wall clock', 30, 32.5)
assert timelib.value_at(r, 1, 61) == 30.0 and timelib.value_at(r, 61, 61) == 32.5 and timelib.value_at(r, 31, 61) == 31.25
assert abs(timelib.value_at(r, 0, 61) - (30 - 2.5 / 60)) < 1e-12 and timelib.value_at(r, 5, 1) == 30.0

film = [dict(name='wall clock', order='up', unit='s', what='the clock over the door', slack=0.0)]
clips = [dict(id='%s.S%d' % (s, j), scene='run' + s, frames=120, offset=120 * (j - 1), readings=[rd('wall clock', 10 * i + 5 * (j - 1), 10 * i + 5 * j)])
         for i, s in enumerate('ABC') for j in (1, 2)]
whole = [part(c['id'], 1, 120) for c in clips]
rep = timelib.check_readings(whole, clips, film)
assert rep['ok'] and not rep['planned'] and rep['runs'] == [dict(name='wall clock', scene=None, order='up', shots=[c['id'] for c in clips])], rep
swapped = [whole[0], whole[1], whole[3], whole[2], whole[4], whole[5]]         # B.S2, which shows the later reading, before B.S1
rep = timelib.check_readings(swapped, clips, film)
assert not rep['ok'] and len(rep['problems']) == 1, rep
assert rep['problems'][0] == ('"wall clock" runs back: `B.S1` reads 10 s at its frame 1 and plays after `B.S2`, which had reached 20 s at its frame 120; '
                              'in the plan `B.S1` comes before `B.S2`: a later reading may not play before an earlier one'), rep['problems'][0]
halves = [whole[0], part('A.S2', 61, 120), part('A.S2', 1, 60)] + whole[2:]    # two parts of one shot, the later one first
said = timelib.check_readings(halves, clips, film)['problems']
assert len(said) == 1 and 'earlier frames of the same shot' in said[0] and '`A.S2` reads 5 s at its frame 1' in said[0], said
assert timelib.check_readings([whole[0], part('A.S2', 1, 60), part('A.S2', 61, 120)] + whole[2:], clips, film)['ok']
assert timelib.check_readings(swapped, clips, [dict(film[0], order='any')])['ok']                       # a free run
assert timelib.check_readings(swapped, clips, [dict(film[0], slack=10.0)])['ok']                        # a step back of ten is allowed
assert not timelib.check_readings(swapped, clips, [dict(film[0], slack=9.5)])['ok']
assert not timelib.check_readings(swapped, clips, None)['ok']                # nobody declared it: each scene's own run, and B's is played backwards
# a step back that the plan itself has: the third scene begins again at 0. Listed and refused until a reset is declared
again = [dict(c, readings=[rd('wall clock', 5 * (j - 1), 5 * j)]) if c['id'][0] == 'C' else c for c, j in zip(clips, (1, 2, 1, 2, 1, 2))]
rep = timelib.check_readings(whole, again, film)
assert not rep['ok'] and len(rep['planned']) == 1 and rep['planned'][0]['clip'] == 'C.S1' and rep['planned'][0]['after'] == 'B.S2' and 'runs back' in rep['problems'][0], rep
assert timelib.plan_readings(again, film) == ['"wall clock" runs back: `C.S1` reads 0 s at its frame 1 and plays after `B.S2`, which had reached 20 s at its frame 120']
rep = timelib.check_readings(whole, again, [dict(film[0], resets=['C'])])                               # declared: the run may start again at scene C
assert rep['ok'] and not rep['planned']
assert len(timelib.check_readings(whole, again, [dict(film[0], resets=['C.S2'])])['planned']) == 1  # ... declared for another shot, it is still a step back
# a run that goes down, declared so
down = [dict(id='A.S1', frames=48, readings=[rd('fuel', 9, 8)]), dict(id='B.S1', frames=48, readings=[rd('fuel', 8, 7)])]
assert timelib.check_readings([part('A.S1', 1, 48), part('B.S1', 1, 48)], down, [dict(name='fuel', order='down')])['ok']
said = timelib.check_readings([part('B.S1', 1, 48), part('A.S1', 1, 48)], down, [dict(name='fuel', order='down')])['problems']
assert len(said) == 1 and '`A.S1` reads 9 at its frame 1 and plays after `B.S1`, which had reached 7 at its frame 48' in said[0], said
# a run only scenes name is each scene's own: nothing is compared across scenes; inside a scene its values say which way it goes
own = [dict(id='A.S1', frames=48, readings=[rd('count', 7, 9)]), dict(id='B.S1', frames=48, readings=[rd('count', 1, 2)]), dict(id='B.S2', frames=48, readings=[rd('count', 2, 3)])]
rep = timelib.check_readings([part('B.S1', 1, 48), part('A.S1', 1, 48), part('B.S2', 1, 48)], own, None)
assert rep['ok'] and not rep['planned'] and sorted((x['scene'], x['order']) for x in rep['runs']) == [('A', 'up'), ('B', 'up')], rep
assert not timelib.check_readings([part('B.S2', 1, 48), part('B.S1', 1, 48)], own, None)['ok']
# what a scene's contract declares of its own run travels in the readings
free = [dict(c, readings=[dict(x, order='any') for x in c['readings']]) for c in own]
assert timelib.check_readings([part('B.S2', 1, 48), part('B.S1', 1, 48)], free, None)['ok']
doc = '\n'.join(timelib.readings_for_editor(clips, film))
assert '## Readings that run' in doc and '| wall clock: the clock over the door | up only, through the whole film | `B.S1` | 10 s | 15 s |' in doc, doc
assert timelib.readings_for_editor([dict(id='A.S1', frames=48)], film) == [] and 'In the order of the plan itself' in '\n'.join(timelib.readings_for_editor(again, film))

# ---------------------------------------------------------------- 2. a film with timeline_runs
f, show, sc = film_run([[48, 36], [36, 48]], cfg=dict(editor=True, timeline_runs=True, plan_review='off'))
es = f.editsafe
f.log = lambda *a: print(*a)
declared = dict(runs=[dict(name='Wall clock', order='up', unit='s', what='the clock over the door, in seconds'), dict(name='broken', order='round')])
answers = [dict(clips=[part('B.S1', 1, 36), part('A.S1', 1, 48), part('A.S2', 1, 36), part('B.S2', 1, 48)], note='the second room first'),
           dict(clips=[part('A.S1', 1, 48), part('A.S2', 1, 36), part('B.S1', 1, 36), part('B.S2', 1, 48)], note='in order')]
seen, showtext = [], []


def session(name, text, role, files=(), **kw):
    d = run / 's' / name
    out = d / 'work' / 'out'
    out.mkdir(parents=True)
    if role == 'showrunner':
        showtext.append(text)
        (out / 'BIBLE.md').write_text('One evening, two rooms.\n')
        for i in (1, 2):
            (out / ('scene_%d.md' % i)).write_text('"Room %d"\n\n' % i + 'A room with a table, a lamp and a clock over the door; dust in the light. ' * 4 + '\n')
        (out / 'shared.py').write_text('LAMP = (1.0, 0.8, 0.6)\n')
        write(out / 'film.json', dict(title='Two rooms', scenes=[dict(id='A', file='scene_1.md', title='Room 1'), dict(id='B', file='scene_2.md', title='Room 2')]))
        write(out / 'timeline.json', declared)
    else:
        seen.append(dict(name=name, text=text, files=[rel for _, rel in files]))
        write(out / 'edit.json', answers[len(seen) - 1])
    return d


f.new_session = session
f.submit = lambda *a, **k: None
f.wait = lambda names: {n: dict(rc=0) for n in names}
f.code_task = lambda name, *a, **k: run / 's' / name
f.evidence.admit = lambda d, *a: True
show = f.stage_show()
assert '## Readings that run' in showtext[0] and '"runs"' in showtext[0] and '@' not in showtext[0], [w for w in showtext[0].split() if '@' in w]
want = [dict(name='wall clock', order='up', unit='s', what='the clock over the door, in seconds', slack=0.0)]
assert show['runs']['declared'] == want and len(show['runs']['notes']) == 1 and 'broken' in show['runs']['notes'][0], show['runs']
assert lib.read_json(f.SHARED / 'timeline.json') == dict(moments=[], intervals=[], runs=want) and f.film_timeline() is None      # a timeline that holds only runs
assert es.film_runs(f.CFG, f.SHARED) == want and 'timeline' not in show
# the scene runs as mkrun.py leaves them: every scene's config gets the declaration
own = [dict(name='kettle', order='down'), dict(name='wall clock', order='any')]
for n in ('A', 'B'):
    write(root / n / 'config.json', {} if n == 'A' else dict(shot_readings=own))
    (root / n / 'stop.flag').unlink()


def step(_):
    for x in (root / 'runs.txt').read_text().split() if (root / 'runs.txt').exists() else []:
        (Path(x) / 'stop.flag').touch()


f.time.sleep = step
sc = f.stage_scenes(show)
kettle = dict(name='kettle', order='down', unit='', what='', slack=0.0)
assert lib.read_json(root / 'A/config.json')['shot_readings'] == want
assert lib.read_json(root / 'B/config.json')['shot_readings'] == want + [kettle], 'the film lost the direction of a scene timer'
assert es.scene_cfg(f.CFG, root / 'empty', 'B', dict(shot_readings=[kettle]))['shot_readings'] == [kettle]
# what the scenes' leads registered (as sched.norm_contracts hands it on)
values = dict(A=[(0, 2), (2, 3.5)], B=[(10, 11.5), (11.5, 13.5)])
for n in ('A', 'B'):
    con = lib.read_json(root / n / 'hand' / 'contracts.json')
    for k, (s, (a, b)) in enumerate(zip(con['shots'], values[n])):
        s['readings'] = [rd('wall clock', a, b, shows='0:00:%02d' % a)] + ([rd('kettle', 5 - k, 4 - k)] if n == 'B' else [])
    con['runs'] = lib.read_json(root / n / 'config.json')['shot_readings']
    write(root / n / 'hand' / 'contracts.json', con)
clips = f.clips_of(show, sc)
assert [c['readings'][0]['from'] for c in clips] == [0.0, 2.0, 10.0, 11.5] and clips[2]['readings'][1] == rd('kettle', 5, 4, order='down'), clips[2]
assert f.slate(show, clips) == f.slate(show, f.clips_of(show, sc))

res = f.stage_edit(show, sc)
json.dumps(res)
assert res['ok'] and [t['valid'] for t in res['tries']] == [False, True], res['tries']
why = res['tries'][0]['notes']
assert why == ('the cut plays a reading backwards: "wall clock" runs back: `A.S1` reads 0 s ("0:00:00") at its frame 1 and plays after `B.S1`, which had '
               'reached 11.5 s at its frame 36; in the plan `A.S1` comes before `B.S1`: a later reading may not play before an earlier one'), why
assert 'A cut before yours was refused' not in seen[0]['text'] and 'A cut before yours was refused' in seen[1]['text'] and 'reached 11.5 s at its frame 36' in seen[1]['text']
for x in seen:
    assert 'no such thing may go back in the film' in x['text'] and '@' not in x['text'].replace('@ ', ''), [w for w in x['text'].split() if '@' in w]
doc = (run / 'edit' / 'CLIPS.md').read_text()
assert '## Readings that run' in doc and '| wall clock: the clock over the door, in seconds | up only, through the whole film | `B.S1` | 10 s | 11.5 s | 0:00:10 |' in doc, doc
assert '| kettle | down only, inside scene B | `B.S2` | 4 | 3 |' in doc, doc
assert res['readings']['ok'] and not res['readings']['planned'] and [x['name'] for x in res['readings']['runs']] == ['wall clock', 'kettle'], res['readings']
assert res['edl'] == answers[1]['clips']
bad, why = f.check_edl(answers[0], clips)
assert bad is None and 'plays a reading backwards' in why

# ---------------------------------------------------------------- 3. the run declared free: the same cut is taken
write(f.SHARED / 'timeline.json', dict(moments=[], intervals=[], runs=[dict(want[0], order='any')]))
ok, notes = f.check_edl(answers[0], clips)
assert ok == answers[0]['clips'] and not notes, (ok, notes)
assert 'either way (free: not checked), through the whole film' in '\n'.join(es.editor_lines(clips, f.CFG, f.SHARED))
write(f.SHARED / 'timeline.json', dict(moments=[], intervals=[], runs=want))
assert f.check_edl(answers[0], clips)[0] is None

# ---------------------------------------------------------------- 3b. moments and runs in one timeline (`timeline` and `timeline_runs`)
f.CFG['timeline'] = True
raw = dict(moments=[dict(name='the lamp goes out', scene='B', frame=40, pin='soft')], runs=declared['runs'])
tl, notes = timelib.load(raw, [84, 84])
tl = json.loads(json.dumps(tl))
assert tl and len(tl['moments']) == 1 and 'runs' not in tl, (tl, notes)
out = run / 's' / 'show' / 'work' / 'out'
write(out / 'timeline.json', raw)
write(f.SHARED / 'timeline.json', tl)                # as film.py publishes the moments, just before it asks for the runs
got = es.show_runs(f.CFG, out, f.SHARED, 2, lambda *a: None)
both = lib.read_json(f.SHARED / 'timeline.json')
assert got['runs']['declared'] == want and both == dict(tl, runs=want) and f.film_timeline() == both, both
whole = [part(c['id'], 1, c['frames']) for c in clips]
assert timelib.check(both, whole, clips) == timelib.check(tl, whole, clips) and timelib.for_editor(both, clips) == timelib.for_editor(tl, clips)      # the moments are read as before
assert all(timelib.for_scene(both, x) == timelib.for_scene(tl, x) for x in (0, 1, 'A', 'B')) and es.film_runs(f.CFG, f.SHARED) == want
write(out / 'timeline.json', dict(moments=raw['moments']))                    # a showrunner who declares no run: the moments stay as they were published
write(f.SHARED / 'timeline.json', tl)
assert es.show_runs(f.CFG, out, f.SHARED, 2, lambda *a: None) == dict(runs=dict(declared=[], notes=[])) and lib.read_json(f.SHARED / 'timeline.json') == tl
f.CFG['timeline'] = False
write(out / 'timeline.json', declared)
write(f.SHARED / 'timeline.json', dict(moments=[], intervals=[], runs=want))

# ---------------------------------------------------------------- 4. a film without timeline_runs
f.CFG['timeline_runs'] = False
plain = f.clips_of(show, sc)
assert all('readings' not in c for c in plain) and [{k: v for k, v in c.items() if k != 'readings'} for c in clips] == plain
assert f.check_edl(answers[0], clips)[0] == answers[0]['clips']                # even handed clips with readings: the film does not look
assert es.show_tail(f.CFG) == '' and es.scene_cfg(f.CFG, f.SHARED) == {} and es.editor_lines(clips, f.CFG, f.SHARED) == [] and es.editor_note(clips, f.CFG) == ''
assert es.edit_record(answers[1]['clips'], clips, f.CFG, f.SHARED) == {} and es.show_runs(f.CFG, run / 's' / 'show' / 'work' / 'out', f.SHARED, 2) == {}
print('ok')
