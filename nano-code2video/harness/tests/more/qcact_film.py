# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The quality check of a cut film is read (qcact.film, config qc_act; row 44 of the list: the film's check listed
68 findings, nobody sorted the planned ones from the faults, and three faults of one frame went out).

A small fake film (pictures and sound as the farm leaves them, no session), cut by film.py's own stage with the
editor's cut; the kit is a stand-in that writes a made-up report in the kit's shape, so that the test knows every
finding. The scenes' contracts carry events, the film has a timeline, one scene has data events.

1. Off (no key; `qc: false`): the cut's record has no `qc_read`, no file is written.
2. "act": each finding is set against the plan of the scene and shot it plays in, through the editor's trim (a
   frame of the film is a frame of the shot); the record lists what is explained (count, by rule, by kind) and
   what is not (time code, scene, shot, frames, sentence, crop); every scene with a picture finding that nothing
   explains gets a repair order, and the command that starts the repair is given. The orders are a revision plan
   that revfilm.check_plan accepts whole, and the note it makes is one that revise.parse reads as a fix note.
3. "report": the same lists, no repair order. The seat: asked once, its "planned" takes the finding off the list
   and off the repair orders.
"""
from _film import *

import time       # noqa: E402

try:
    import qcact  # noqa: E402
except ImportError:   # a tree before this package: the cut is made and checked and nobody reads the check, which the first line of part 2 says
    qcact = None
import revfilm    # noqa: E402
import revise     # noqa: E402

f, show, sc = film_run([[48], [60, 48]], cfg=dict(editor=True))
f.log = lambda *a: print(*a)
f.judge_cuts = lambda film, parts, by: dict(cuts=[], continuity='not judged here', cuts_not_judged=[])       # the joins are not this test's matter
clips = f.clips_of(show, sc)
assert [c['id'] for c in clips] == ['A.S1', 'B.S1', 'B.S2']
edl, notes = f.check_edl(dict(clips=[dict(clip='A.S1', **{'from': 1, 'to': 48}), dict(clip='B.S1', **{'from': 13, 'to': 60}), dict(clip='B.S2', **{'from': 1, 'to': 48})]),
                         clips, f.music_frames(show))
ed = dict(ok=True, edl=edl)

# what the scenes planned
for name, events in (('A', {'S1': [dict(frame=11, what='the lamp goes out')]}), ('B', {'S1': [dict(frame=22, what='the door slams shut')]})):
    c = lib.read_json(root / name / 'hand' / 'contracts.json')
    for s in c['shots']:
        if s['id'] in events:
            s['events'] = events[s['id']]
    write(root / name / 'hand' / 'contracts.json', c)
(root / 'B' / 'hand' / 'data').mkdir()
(root / 'B' / 'hand' / 'data' / 'events.jsonl').write_text(json.dumps(dict(t=(60 + 22 - 1) / 24.0, kind='gust', shows='switch')) + '\nnot json\n')
tline = dict(moments=[dict(name='the fire', scene='B', frame=66, pin='soft', what='the fire in the stove flickers', slack=1)])
if qcact:
    real_read = qcact.film
    qcact.film = lambda ns, res, by: real_read(dict(ns, film_timeline=lambda: tline), res, by)      # the cut is made without a timeline; the reading is given one

# the stand-in kit: film frames 1-48 play A.S1 1-48, 49-96 play B.S1 13-60, 97-144 play B.S2 1-48
FINDINGS = [
    dict(id='Q001', kind='step', severity='review', shot='A.S1', frames=[10, 11], shot_frames=[10, 11], where=[.1, .1, .4, .4], why='the level of this place steps by 9 codes'),
    dict(id='Q002', kind='flash', severity='review', shot='B.S1', frames=[58, 58], shot_frames=[10, 10], where=[.5, .2, .8, .6], why='one frame is 14 codes brighter here'),
    dict(id='Q003', kind='flash', severity='review', shot='B.S1', frames=[69, 69], shot_frames=[21, 21], where=[.5, .2, .8, .6], why='one frame is 30 codes brighter here'),
    dict(id='Q004', kind='flicker', severity='review', shot='B.S2', frames=[98, 108], shot_frames=[2, 12], where=[0, .5, .5, 1], why='this place goes up and down'),
    dict(id='Q005', kind='sound_jump', severity='review', time=[2.4, 2.4], at_cut=False, why='the level rises by 14 dB within a tenth of a second'),
    dict(id='Q006', kind='sound_gap', severity='review', time=[5.0, 5.2], at_cut=False, why='the sound drops by 40 dB for 200 ms'),
    dict(id='Q007', kind='master_colour_shift', severity='review', master='film_1080.mp4', why='the master is 3 codes darker than its frames'),
    dict(id='Q008', kind='step', severity='review', shot='B.S2', frames=[118, 119], shot_frames=[22, 23], where=[.6, .6, .9, .9], why='the level of this place steps by 6 codes'),
    dict(id='Q009', kind='hold', severity='info', shot='A.S1', frames=[30, 44], shot_frames=[30, 44], why='the picture holds'),
]
fake = root / 'fakekit'
(fake / 'qc').mkdir(parents=True)
write(fake / 'report.json', dict(use='film', frames=144, shots=3, review=8, information=1, sheet=None, findings=FINDINGS))
(fake / 'qc' / 'qc.py').write_text('import pathlib, shutil, sys\nassert sys.argv[1] == "film"\nout = pathlib.Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)\n'
                                   'shutil.copyfile(%r, out / "qc.json")\n' % str(fake / 'report.json'))
f.KIT = fake

# ---------------------------------------------------------------- 1. off
res = f.stage_cut(show, sc, ed)
assert res['qc']['rc'] == 0 and 'qc_read' not in res and not (run / 'repair').exists() and not (run / 'findings.json').exists() and not (run / 'qcact').exists()
assert [(p['clip'], p['from'], p['to']) for p in res['parts']] == [('A.S1', 1, 48), ('B.S1', 13, 60), ('B.S2', 1, 48)]
f.CFG.update(qc_act='act', qc=False)
res = f.stage_cut(show, sc, ed)
assert 'qc' not in res and 'qc_read' not in res and not (run / 'repair').exists(), 'no check, nothing to read'
print('off: the cut\'s record has no qc_read and nothing is written')

# ---------------------------------------------------------------- 2. act
f.CFG.update(qc_act='act', qc=True, qc_judge=0)
res = f.stage_cut(show, sc, ed)
assert 'qc_read' in res, 'the check of the cut lists %d findings and nobody has read them: the record of the cut has no qc_read' % len(FINDINGS)
r = res['qc_read']
assert r['mode'] == 'act' and r['state'] == 'done' and r['left'] == [], r
assert r['explained'] == dict(count=5, by_rule=dict(switch=2, impact=1, flicker=1, sound=1), by_kind=dict(step=2, flash=1, flicker=1, sound_jump=1)), r['explained']
un = {u['id']: u for u in r['unexplained']}
assert sorted(un) == ['Q003', 'Q006', 'Q007'], sorted(un)
u = un['Q003']
assert (u['timecode'], u['scene'], u['run'], u['shot'], u['frames'], u['film_frames'], u['kind'], u['class']) == ('0:02.8', 'B', 'B', 'B.S1', [33, 33], [69, 69], 'flash', 'content'), u
assert u['text'].startswith('shot B.S1, frame 33: flash. one frame is 30 codes brighter here') and 'the door slams shut' in u['text'] and 'does not explain it' in u['text'], u['text']
assert Path(u['crop']) == run / 'film' / 'qc' / 'crops' / 'Q003.jpg' and Path(u['crop']).stat().st_size > 300
assert (un['Q006']['class'], un['Q006']['timecode'], un['Q006']['shot'], un['Q006']['crop']) == ('sound', '0:05.0', 'B.S2', None), un['Q006']
assert (un['Q007']['class'], un['Q007']['frames'], un['Q007'].get('timecode')) == ('delivery', None, None), un['Q007']
rep = r['repair']
assert rep['orders'] == [dict(scene='B', run='B', shots=['S1'], file=str(run / 'repair' / 'B.json'))], rep['orders']
assert rep['command'] == '%s %s film run_repair %s' % (tree / 'tools' / 'launch.sh', root, run / 'repair' / 'rev.json') and (tree / 'tools' / 'launch.sh').is_file(), rep['command']
order = lib.read_json(run / 'repair' / 'B.json')
assert order['scene'] == 'B' and order['run'] == 'B' and list(order['notes']) == ['S1'] and order['findings'] == [dict(id='Q003', timecode='0:02.8', crop=u['crop'])], order
assert order['notes']['S1']['kind'] == 'qc' and order['notes']['S1']['stage'] == 'fix' and 'frame 33: flash' in order['notes']['S1']['note'] and 'film time 0:02.8' in order['notes']['S1']['note']
cfg = lib.read_json(run / 'repair' / 'rev.json')
assert cfg == dict(adopt=str(run), revise_text=str(run / 'repair' / 'brief.md'), scene_runs=['run_repair_1', 'run_repair_2']), cfg
brief = (run / 'repair' / 'brief.md').read_text()
assert '## B.S1' in brief and str(run / 'repair' / 'revision.json') in brief and order['notes']['S1']['note'] in brief
text = (run / 'film' / 'qc' / 'READ.md').read_text()
assert '5 findings are explained' in text and '0:02.8  Q003' in text and rep['command'] in text, text
# the revision path takes the orders as they are
old = dict(scenes=[dict(letter='A', groups=[dict(sid='S1', frames=48)]), dict(letter='B', groups=[dict(sid='S1', frames=60), dict(sid='S2', frames=48)])], parts=res['parts'])
plan, said = revfilm.check_plan(lib.read_json(run / 'repair' / 'revision.json'), old, f.CFG)
assert said == [] and plan is not None and [(s['letter'], sorted(s['notes'])) for s in plan['scenes']] == [('A', []), ('B', ['S1'])], (plan, said)
row = plan['scenes'][1]['notes']['S1']
assert row == dict(note=order['notes']['S1']['note'], kind='qc', stage='fix') and plan['inserts'] == [] and plan['trims'] == [], row
one, said = revfilm.check_plan(dict(scenes=[{k: order[k] for k in ('scene', 'notes')}]), old, f.CFG)
assert said == [] and one['scenes'][1]['notes']['S1'] == row, 'one order alone is a plan too'
note = revise.parse(revfilm.note_text(row), 1, 3)
assert note['stage'] == 'fix' and note['candidates'] == 1 and note['read'] == [] and note['unlock'] == [] and note['frames'] is None and 'frame 33: flash' in note['text'], note
book = {i['id']: (i['source'], i['level'], i['state'], i['shot'], i['version']) for i in lib.read_json(run / 'findings.json')['items']}
assert book == {'filmqc:B.S1:flash_33-33': ('filmqc', 'address', 'repair', 'B.S1', 'B'), 'filmqc:B.S2:sound_gap_25-30': ('filmqc', 'report', 'open', 'B.S2', 'B'),
                'filmqc:-:master_colour_shift_Q007': ('filmqc', 'report', 'open', None, 'the cut')}, book
assert res['parts'] and lib.fingerprint(res) == lib.fingerprint(json.loads(json.dumps(res))), 'the record is the same after it was written and read (the cut\'s receipt holds)'
print('act: 5 of 8 findings explained by the scenes\' plans (%s); 3 listed; one repair order (scene B, shot S1) that the revision path accepts' % r['explained']['by_rule'])
print('   ', rep['command'])

# ---------------------------------------------------------------- 3. report; the seat
shutil.rmtree(run / 'repair')
(run / 'findings.json').unlink()
f.CFG.update(qc_act='report')
r2 = f.stage_cut(show, sc, ed)['qc_read']
assert 'repair' not in r2 and not (run / 'repair').exists() and r2['explained'] == r['explained'] and [u['id'] for u in r2['unexplained']] == ['Q003', 'Q006', 'Q007']
assert {i['id']: (i['level'], i['state']) for i in lib.read_json(run / 'findings.json')['items']}['filmqc:B.S1:flash_33-33'] == ('report', 'open')
asked = []


def judge(name, prompt, pictures, schema, minutes=6, model='codex', advisory=False):
    asked.append((name, prompt, [n for _, n in pictures]))
    lib.C.SUB[name] = dict(hard=time.time())
    write(run / 'q' / 'done' / (name + '.json'), dict(name=name, rc=0))
    return run / 's' / name


lib.judge, lib.ballot = judge, lambda name, prompt, pictures, schema, model: dict(verdict='planned', reason='a lantern is swung past the window')
f.CFG.update(qc_act='act', qc_judge=1)
r3 = f.stage_cut(show, sc, ed)['qc_read']
assert [a[0] for a in asked] == ['qcj_c_BS1_flash'] and asked[0][2] == ['BEFORE.png', 'AT.png', 'AFTER.png'], asked
assert 'FINDING: shot B.S1, frame 33: flash.' in asked[0][1] and 'planned, frame 22: the door slams shut' in asked[0][1], asked[0][1]
assert r3['judge']['asked'] == 1 and r3['judge']['planned'] == 1 and r3['explained']['by_rule'].get('seat') == 1 and [u['id'] for u in r3['unexplained']] == ['Q006', 'Q007'], r3
assert r3['repair']['orders'] == [] and not (run / 'repair' / 'B.json').exists(), 'what the seat reads as planned is not sent to repair'
print('report: lists only; the seat: one question, and what it reads as planned leaves the list and the orders')
print('PASS')
