# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The entry points against the real queue code (no agent, no model): the sessions and tasks they declare, what a
restart does, and the motion task run for real in the task's own environment."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *      # noqa: E402,F401,F403  (a private run: lib.C.RUN, run, write, record, execute)

sys.path.insert(0, str(tree / 'kit' / 'animatic'))
import animatic   # noqa: E402
import pilots     # noqa: E402
import draw       # noqa: E402

quiet = lambda *a: None
for n in 'abcdefghijklmn':                                # prepared homes for Codex judges, as a pool has them
    (run / 'homes' / 'med' / n).mkdir(parents=True)
for i in range(lib.HOME_RESERVE):                         # and the ones that advisory seats leave to the seats that count
    (run / 'homes' / 'med' / ('z%02d' % i)).mkdir()
d = json.loads((tree / 'tests' / 'data' / 'plan' / 'booth.json').read_text())
write(run / 'hand' / 'contracts.json', d['contract'])
write(run / 'hand' / 'regions.json', d['regions'])
cfg = dict(fable=True, plan_readers=['codex', 'claude'], plan_reel=False)
r = animatic.begin(run, run / 'hand', cfg, log=quiet)
assert [n.rsplit('_', 1)[0] for n in r['readers']] == ['plan_read_codex', 'plan_read_claude'], r
for n in r['readers']:
    assert lib.read_json(run / 'tasks' / (n + '.json')), 'no task for ' + n
    names = {p.name for p in (run / 's' / n).rglob('*') if p.is_file() or p.is_symlink()}
    assert {'STRIPS_01.png', 'CUTS_01.png', 'schema.json'} <= names, names
assert lib.answer(r['readers'][0]) is None and animatic.collect(run, run / 'hand', '2-build', cfg, log=quiet)
assert 'no reading yet' in (run / 'hand' / 'PLANREVIEW.md').read_text()
# a restart that has lost the state builds the same pictures and asks the same question: nothing is asked anew
(run / 'plan' / 'state.json').rename(run / 'plan' / 'state.before')
again = animatic.begin(run, run / 'hand', cfg, log=quiet)
assert again['readers'] == r['readers'], again
# a different plan is a new question under new names; the old state is kept aside
other = json.loads((tree / 'tests' / 'data' / 'plan' / 'bhole.json').read_text())
write(run / 'hand' / 'contracts.json', other['contract'])
changed = animatic.begin(run, run / 'hand', cfg, log=quiet)
assert len(changed['readers']) == 2 and not set(changed['readers']) & set(r['readers']) and 'error' not in changed, changed
# the motion task: declared for the CPU with the frames mounted, then run as the task would run
frames = root / 'farm_out'
frames.mkdir()
for gi in range(2):
    for f in range(1, 7):
        cv = draw.Canvas(320, 180, (60, 60, 60))
        if gi == 1:
            cv.rect(20 * f, 40, 20 * f + 80, 140, (220, 200, 180))
        cv.save(str(frames / ('%04d.png' % ((gi + 1) * 1000 + f))))
write(root / 'plan.json', dict(groups=[dict(sid='S1', frames=6), dict(sid='S2', frames=6)]))
write(root / 'contracts.json', dict(shots=[dict(id='S1'), dict(id='S2')]))
assert pilots.motion_begin(run, frames, root / 'plan.json', root / 'contracts.json', {}, log=quiet) == 'pilot_motion'
t = lib.read_json(run / 'tasks' / 'pilot_motion.json')
assert t['ngpu'] == 0 and t['ro'] == ['%s:frames' % frames] and 'motion.py' in t['cmd'], t
assert pilots.motion_collect(run, {}, log=quiet) is None, 'nothing to read before the task has run'
execute(run / 's' / 'pilot_motion')
m = pilots.motion_collect(run, {}, log=quiet)
assert m['shots']['S1']['flag'] is True and m['shots']['S2']['flag'] is False and m['shots']['S2']['median'] > .05, m
# the close look with real judge sessions: a tagged box, the crop cut from the lock's proof, three judges a family
out = run / 's' / 'lock_S1a' / 'work' / 'out'
(out / 'check').mkdir(parents=True)
cv = draw.Canvas(640, 360, (40, 40, 40))
cv.rect(320, 180, 480, 270, (200, 150, 120))
for name in ('proof_f001.png', 'proof_f024.png', 'proof_f048.png', 'strip.png'):
    cv.save(str(out / 'check' / name))
shot = dict(id='S1', frames=48, targets=[dict(box=[.5, .5, .75, .75], risk='contact', what='the hand on the lever')])
ccfg = dict(fable=True, pilot_close_wait_min=0)
text = pilots.close_look(run, [(shot, out)], [], ccfg, log=quiet)
st = lib.read_json(run / 'pilots' / 'S1' / 'S1a' / 'state.json')
judges = [j['name'] for j in st['elements'][0]['judges']]
assert len(judges) == 6 and judges[0] == 'close_S1a_t0_codex0' and all(lib.read_json(run / 'tasks' / (n + '.json')) for n in judges), st
names = {p.name for p in (run / 's' / judges[0]).rglob('*') if p.is_file() or p.is_symlink()}
assert {'CROP.png', 'SHOT.png', 'schema.json'} <= names, names
rec = pilots.load(run)['close']['S1']['t0']
assert rec['status'] == 'not examined' and rec['level'] == 'none' and text == {'S1': ''}, 'time was up before any judge answered: recorded, nothing claimed'
assert pilots.close_look(run, [(shot, out)], [], ccfg, log=quiet) == {'S1': ''}, 'a restart repeats the text and asks nobody again'
# another version of the same shot is looked at anew, under new names
out2 = run / 's' / 'lock_S1b' / 'work' / 'out'
(out2 / 'check').mkdir(parents=True)
for name in ('proof_f024.png', 'strip.png'):
    cv.save(str(out2 / 'check' / name))
pilots.close_look(run, [(shot, out2)], [], ccfg, log=quiet)
st = lib.read_json(run / 'pilots' / 'S1' / 'S1b' / 'state.json')
assert st['tag'] == 'S1b' and st['elements'][0]['judges'][0]['name'] == 'close_S1b_t0_codex0' and (run / 'pilots' / 'S1' / 'S1a' / 'state.json').exists()
assert pilots.chosen(run, 'S1') == 'S1b' and pilots.load(run)['chosen'] == dict(S1='S1b')
# a candidate of an open election: its own state, the same real judge sessions, nothing chosen
out3 = run / 's' / 'lock_S3a' / 'work' / 'out'
(out3 / 'check').mkdir(parents=True)
for name in ('proof_f024.png', 'strip.png'):
    cv.save(str(out3 / 'check' / name))
st = pilots.close_begin(run, 'S3', out3, dict(shot, id='S3'), [], ccfg, log=quiet, chosen_version=False)
assert st['tag'] == 'S3a' and pilots.chosen(run, 'S3') is None and pilots.close_poll(run, ccfg, log=quiet) == 1
assert len(list((run / 'tasks').glob('close_S3a_t0_*.json'))) == 6 and pilots.close_poll(run, ccfg, log=quiet) == 1, 'asked once'
# the shadows of a comparison, asked through lib.judge. A pair whose two pictures are the same picture is asked of
# nobody (lib.judge returns None and marks the seat): it has no shadow, it is not waited for, and no mark stays
other = draw.Canvas(640, 360, (40, 40, 40))
other.rect(100, 60, 300, 200, (90, 160, 220))
other.save(str(run / 'other.png'))
one, two = out / 'check' / 'strip.png', run / 'other.png'
tuples = [('pj_S1_f1_0', 'Which frame is better?', [(one, 'LEFT.png'), (two, 'RIGHT.png')], 'pair_schema.json', 'codex', False, 'f1'),
          ('pj_S1_f2_0', 'Which frame is better?', [(one, 'LEFT.png'), (one, 'RIGHT.png')], 'pair_schema.json', 'codex', True, 'f2'),
          ('pj_S1_f3_0', 'Which frame is better?', [(two, 'LEFT.png'), (one, 'RIGHT.png')], 'pair_schema.json', 'claude', True, 'f3')]
carded = dict(shots=[dict(id='S1', card=dict(subject='the hand on the lever', light='one lamp from the left'))])
said = []
lib.C.CFG = dict(lib.read_json(run / 'config.json'), control_share=1)       # every pair seat that decides would get a control twin
sh = pilots.card_shadow(run, 'S1', tuples, carded, {}, log=lambda *a: said.append(a))
lib.C.CFG = None
assert [x[0] for x in sh] == ['pj_S1_f1_0_card', 'pj_S1_f3_0_card'] and not said, (sh, said)
assert lib.read_json(run / 'tasks' / 'pj_S1_f1_0_card.json') and not (run / 'tasks' / 'pj_S1_f2_0_card.json').exists()
assert not (run / 's' / 'pj_S1_f2_0_card').exists() and 'pj_S1_f2_0_card' not in lib.C.SAME, 'a pair of the same picture was asked, or stays marked'
assert not list((run / 'tasks').glob('pj_S1_*_cardk.json')), 'a shadow has no control twin'
rec = pilots.load(run)['card']['S1']
assert [x['shadow'] for x in rec['pairs']] == ['pj_S1_f1_0_card', 'pj_S1_f3_0_card'] and rec['status'] == 'asked', rec
binding = {'pj_S1_f1_0': dict(better_frame='L'), 'pj_S1_f2_0': dict(better_frame='tie'), 'pj_S1_f3_0': dict(better_frame='R')}
rec = pilots.card_collect(run, 'S1', binding, log=quiet)
assert rec['status'] == 'pending' and sorted(rec['binding']) == ['pj_S1_f1_0', 'pj_S1_f3_0'], 'nothing is waited for; the seat that was not asked is not compared'
# the probe task of a shot with a named part: declared with the lock mounted
(out / 'scene_s2.blend').write_bytes(b'x')
st = pilots.close_begin(run, 'S2', out, dict(id='S2', frames=48, targets=[dict(part='WALL_Clock', mode='direct')]), [], ccfg, log=quiet)
t = lib.read_json(run / 'tasks' / (st['probe'] + '.json'))
assert st['stage'] == 'probing' and t['ro'] == ['%s:lock' % out] and 'probe.py' in t['cmd'] and t['ngpu'] == 1, t
print('hooks: %d sessions and tasks declared, none run by a model' % len(list((run / 'tasks').glob('*.json'))))
