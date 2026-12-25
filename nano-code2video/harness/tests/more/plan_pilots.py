# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The pilots: the contract extension, the facts card, the close look and the record. Judges are fakes."""
import copy
import json
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
sys.path.insert(0, str(tree / 'kit' / 'animatic'))
import lib       # noqa: E402
import pilots    # noqa: E402
import draw      # noqa: E402

lib.FF = str(Path.home() / 'bin' / 'ffmpeg')
tmp = Path(tempfile.mkdtemp())
quiet = lambda *a: None
base = json.loads((tree / 'tests' / 'data' / 'plan' / 'show_watchmaker.json').read_text())['contract']
norm = lambda: copy.deepcopy(base)
sid, n = base['shots'][0]['id'], base['shots'][0]['frames']

# a contract without the new fields comes back untouched, whatever is passed as the raw one
for raw in (base, None, [], dict(shots='x'), dict(shots=[None, 3])):
    assert pilots.extend(raw, norm()) == base, raw
raw = norm()
raw['card'] = dict(light='one lamp from the left', mood='sad')
raw['shots'][0].update(
    hold=True, events=[dict(frame=3, what='the lid opens', decides=True), dict(frame=n + 5, what='too late'), dict(what='no frame')],
    targets=[dict(part='BENCH_Loupe', mode='direct', window=[1, n]), dict(part='BENCH_Glass', mode='reflection'),
             dict(part='HAND_Left hand', risk='Hand', what='the left hand on the loupe', window=[n, 1]), dict(mode='direct'),
             dict(box=[.2, .2, .6, .7], risk='optics', says='a reflection of the lamp'), dict(part='X')],
    card=dict(subject='the open watch', keep=['the blue cloth'], numbers=[dict(name='lens', value=85, tol=5, unit='mm'), dict(name='bad')]),
    protect=dict(anything=[1, 2]))
raw['shots'][1].update(hold='yes', events=[], targets='all of them')
out = pilots.extend(raw, norm())
s0, s1 = out['shots'][0], out['shots'][1]
assert out['card'] == dict(light='one lamp from the left') and s0['hold'] is True and s0['protect'] == dict(anything=[1, 2])
assert s0['events'] == [dict(frame=3, what='the lid opens', decides=True)]
assert [t.get('part', 'box') for t in s0['targets']] == ['BENCH_Loupe', 'HAND_Left hand', 'box'], s0['targets']
assert s0['targets'][0]['window'] == [1, n] and 'window' not in s0['targets'][1] and s0['targets'][1]['risk'] == 'hand'
assert s0['card']['numbers'] == [dict(name='lens', value=85, tol=5, unit='mm')]
assert 'hold' not in s1 and s1['events'] == [] and 'targets' not in s1, 'an empty list is information, a malformed field is none'
assert len(pilots.DROPPED) >= 8, pilots.DROPPED
assert {k: v for k, v in out['shots'][2].items()} == base['shots'][2]
# the card: facts only
c = pilots.extend(dict(raw, card=dict(light='one lamp', subject='the better candidate is the warm one')), norm())
notes = []
text = pilots.card_text(c, sid, notes)
assert 'one lamp' in text and 'candidate' not in text and 'lens: 85 mm (within 5)' in text and notes
assert pilots.card_text(base, sid) is None
run, asked = tmp / 'run', []
ask = lambda name, prompt, pics, schema, minutes=6, model='codex': asked.append((name, prompt, schema, model))
pair = [('pj_S1_f2_0', 'Which is better?', [(tree / 'SCENE.md', 'LEFT.png')], 'pair_schema.json', 'codex', False, 'f2'),
        ('pj_S1_f2_1', 'Which is better?', [(tree / 'SCENE.md', 'LEFT.png')], 'pair_schema.json', 'codex', True, 'f2'),
        ('pj_S1_f2_2', 'Which is better?', [(tree / 'SCENE.md', 'LEFT.png')], 'pair_schema.json', 'claude', False, 'f2')]
assert pilots.card_shadow(run, sid, pair, base, {}, ask=ask, log=quiet) == [] and not asked, 'no card, no session'
assert pilots.card_shadow(run, sid, pair, c, dict(pilots='off'), ask=ask, log=quiet) == [] and not asked
sh = pilots.card_shadow(run, sid, pair, c, {}, ask=ask, log=quiet)
assert [a[0] for a in asked] == [p[0] + '_card' for p in pair] and all(a[1].startswith('Which is better?') and 'one lamp' in a[1] for a in asked)
assert all(a[2] == 'pair_schema.json' for a in asked) and len(sh) == 3
vote = lambda v: dict(better_frame=v, reason='a long reason that is not a choice')
binding = {'pj_S1_f2_0': vote('L'), 'pj_S1_f2_1': vote('R'), 'pj_S1_f2_2': vote('L')}        # the second judge saw them swapped: all three for the first
shadow = {'pj_S1_f2_0_card': vote('R'), 'pj_S1_f2_1_card': vote('L'), 'pj_S1_f2_2_card': vote('R')}   # with the card: all three for the second
assert pilots.card_collect(run, sid, binding, answer=lambda nm: None, log=quiet)['status'] == 'pending'
rec = pilots.card_collect(run, sid, binding, answer=shadow.get, log=quiet)
assert rec['changed'] == ['better_frame'] and rec['fields']['better_frame'] == dict(binding='first', shadow='second', n=[3, 3]), rec
assert pilots.tally(run)['card'] == dict(flagged=1, confirmed=0, wrongly_flagged=0, open=1)
late = pilots.card_shadow(tmp / 'late', sid, pair, c, {}, ask=ask, log=quiet) and pilots.card_collect(tmp / 'late', sid, binding, answer=lambda nm: None, log=quiet)
assert late['status'] == 'pending' and pilots.finish(tmp / 'late', dict(pilot_motion='off'), log=quiet, answer=shadow.get)['tally']['card']['flagged'] == 1, 'late shadows are taken in at the end'
# the same when only some shadows had answered as the vote came in: compared as far as they went, and again at the end
some = pilots.card_shadow(tmp / 'some', sid, pair, c, {}, ask=ask, log=quiet) and pilots.card_collect(
    tmp / 'some', sid, binding, answer=lambda nm: shadow[nm] if nm == 'pj_S1_f2_2_card' else None, log=quiet)
assert some['status'] == 'compared' and some['answered'] == 1 and some['fields']['better_frame']['n'] == [3, 1], some
pilots.finish(tmp / 'some', dict(pilot_motion='off'), log=quiet, answer=shadow.get)
some = pilots.load(tmp / 'some')['card'][sid]
assert some['answered'] == 3 and some['fields']['better_frame'] == dict(binding='first', shadow='second', n=[3, 3]), some
# the close look: which elements, from the tag or from their share of the frame
regions = [dict(id='TOUCH', title='The working left hand and polishing cloth'), dict(id='LAMP', title='A hand-made lamp'),
           dict(id='WALL', title='The far wall'), dict(id='SIGN', title='Shop lettering')]
check = dict(visible=dict(by_package=dict(TOUCH=dict(pixel_share=.21), LAMP=dict(pixel_share=.3), WALL=dict(pixel_share=.4),
                                          SIGN=dict(pixel_share=.01))))
shot = dict(id='S1', frames=48)
els = pilots.elements(shot, regions, check, {})
assert [(e['k'], e['kind'], e['source']) for e in els] == [('ptouch', 'hand', 'share')], els      # 'hand-made' is not a hand; the sign is small
assert pilots.elements(shot, regions, check, dict(pilot_close_share=.5)) == [] and pilots.elements(shot, regions, check, dict(pilot_close_auto=False)) == []
tagged = dict(shot, targets=[dict(part='TOUCH_Hand', risk='hand', what='the left hand'), dict(box=[.5, .5, .75, .75], risk='gears', what='the train of wheels'),
                             dict(part='WALL_Clock', mode='direct')])
els = pilots.elements(tagged, regions, check, {})
assert [(e['k'], e['kind'], e['named']) for e in els] == [('t0', 'hand', 'hand'), ('t1', 'other', 'gears')], 'a tag replaces the guess; an unknown kind gets the general list'
# a run with nothing to look at starts nothing and waits for nothing


def no_sleep(s):
    raise AssertionError('waited')


def lock(name, sid='S1'):
    out = tmp / 's' / ('lock_' + name) / 'work' / 'out'
    (out / 'check').mkdir(parents=True)
    cv = draw.Canvas(640, 360, (40, 40, 40))
    cv.rect(320, 180, 480, 270, (200, 150, 120))
    for f in (1, 24, 48):
        cv.save(str(out / 'check' / ('proof_f%03d.png' % f)))
    cv.save(str(out / 'check' / 'strip.png'))
    (out / 'check' / 'check.json').write_text(json.dumps(check))
    return out


tasks = []
task = lambda name, files, cmd, **kw: tasks.append((name, cmd, kw))
plain = lock('plain_S1')
assert pilots.close_look(run, [(shot, plain)], [dict(id='WALL', title='The far wall')], dict(fable=True), task=task, ask=ask, sleep=no_sleep, log=quiet) == {}
assert not tasks and len(asked) == 9 and not (run / 'pilots').exists()       # the nine shadows asked above, nobody since


def look(name, verdicts, cfg=None):
    """One shot with one tagged element, judged by fakes: verdicts {judge suffix: (accept, failed item ids)}."""
    r, out = tmp / name, lock(name + '_S1')
    seen, cfg = [], dict(dict(fable=True, pilot_probe=False, pilot_close_wait_min=0), **(cfg or {}))
    one = dict(shot, targets=[dict(box=[.5, .5, .75, .75], risk='hand', what='the left hand', says='a hand on the glass')])

    def answer(nm):
        v = verdicts.get(nm.rsplit('_', 1)[-1])
        ids = [i['id'] for i in pilots.cards()['hand']['items']]
        return v and dict(accept=v[0], reason='thumb joins through a slit' if v[0] == 'fail' else 'none',
                          checks=[dict(id=i, verdict='fail' if i in v[1] else 'pass', note='thumb: a slit' if i in v[1] else 'none') for i in ids])
    text = pilots.close_look(r, [(one, out)], [], cfg, task=task, log=quiet, sleep=no_sleep,
                             ask=lambda nm, prompt, pics, schema, minutes=6, model='codex': seen.append((nm, prompt, [p[1] for p in pics], schema, model)),
                             answer=answer, finished=lambda nm: True)
    return r, seen, text.get('S1', ''), pilots.load(r)


F, P = ('fail', ['thumb', 'grip']), ('pass', [])
r, seen, text, d = look('both', dict(codex0=F, codex1=F, codex2=P, claude0=F, claude1=F, claude2=F))
assert len(seen) == 6 and {s[4] for s in seen} == {'codex', 'claude'} and all(s[2] == ['CROP.png', 'SHOT.png'] and s[3] == 'close_schema.json' for s in seen)
q = seen[0][1]
assert all((i['id'] + ': ') in q for i in pilots.cards()['hand']['items']) and 'accept:' in q and 'a hand on the glass' in q and '@' not in q
rec = d['close']['S1']['t0']
assert rec['level'] == 'address' and rec['votes']['codex'] == dict(asked=3, answered=3, fail=2, majority_fail=True, reasons=['thumb joins through a slit'] * 2)
assert rec['items']['thumb']['fail'] == 5 and rec['items']['thumb']['by_family'] == dict(codex=2, claude=3) and rec['items']['digits']['fail'] == 0
assert 'To address in this fix' in text and 'thumb (5 of 6 judges)' in text and 'Remarks for' not in text and pilots.must_address(r, 'S1')
assert (r / 'pilots' / 'S1' / 'both_S1' / 'crop_t0.png').read_bytes()[:4] == b'\x89PNG' and rec['frame'] == 24 and rec['picture'].endswith('crop_t0.png')
assert d['flagged'][0]['level'] == 'address' and d['flagged'][0]['confirmed'] is None
_, _, text, d = look('one', dict(codex0=P, codex1=P, codex2=P, claude0=F, claude1=F, claude2=P))
assert d['close']['S1']['t0']['level'] == 'advise' and 'Remarks for' in text and 'To address' not in text and not pilots.must_address(tmp / 'one', 'S1')
_, _, text, d = look('repeat', dict(codex0=('pass', ['grip']), codex1=P, codex2=P, claude0=('pass', ['grip']), claude1=P, claude2=P))
assert d['close']['S1']['t0']['level'] == 'advise' and 'grip (2 of 6 judges)' in text, 'the same remark twice is handed on'
_, _, text, d = look('fine', dict(codex0=P, codex1=P, codex2=('fail', ['grip']), claude0=P, claude1=P, claude2=P))
assert d['close']['S1']['t0']['level'] == 'none' and text == '' and d['flagged'] == []
_, _, text, d = look('silent', {})
assert d['close']['S1']['t0']['status'] == 'not examined' and d['close']['S1']['t0']['level'] == 'none' and text == '', 'no answer is not a pass'
_, seen, text, d = look('solo', dict(codex0=F, codex1=F, codex2=F), dict(fable=False))
assert len(seen) == 3 and d['close']['S1']['t0']['level'] == 'advise', 'one family alone never reaches the first level'
# the candidates of a shot are looked at while they are compared: each has its own state and crops, nothing is flagged
# and nothing is handed on; the look at the version that is chosen then becomes the shot's, without one more judge
r = tmp / 'cands'
one = dict(shot, targets=[dict(box=[.5, .5, .75, .75], risk='hand', what='the left hand')])
ccfg = dict(fable=True, pilot_probe=False, pilot_close_wait_min=0)
outs = {v: lock(v, 'S1') for v in ('S1a', 'S1b')}
said = dict(S1a=F, S1b=P)                                # every judge rejects the hand of version a and passes that of b


def answer(nm):
    v = said[nm.split('_')[1]]
    ids = [i['id'] for i in pilots.cards()['hand']['items']]
    return dict(accept=v[0], reason='thumb joins through a slit' if v[0] == 'fail' else 'none',
                checks=[dict(id=i, verdict='fail' if i in v[1] else 'pass', note='thumb: a slit' if i in v[1] else 'none') for i in ids])


seen = []
note = lambda nm, prompt, pics, schema, minutes=6, model='codex': seen.append(nm)
for v, out in outs.items():
    assert pilots.close_begin(r, 'S1', out, one, [], ccfg, task=task, log=quiet, chosen_version=False)['tag'] == v
assert pilots.chosen(r, 'S1') is None and pilots.close_poll(r, ccfg, ask=note, answer=lambda nm: None, finished=lambda nm: False, log=quiet) == 2
assert len(seen) == 12 and {n.split('_')[1] for n in seen} == {'S1a', 'S1b'}, seen
assert pilots.close_poll(r, ccfg, ask=note, answer=answer, finished=lambda nm: True, log=quiet) == 0 and len(seen) == 12
d = pilots.load(r)
assert sorted(d['looks']) == ['S1a', 'S1b'] and d['looks']['S1a']['close']['t0']['level'] == 'address' and d['looks']['S1b']['close']['t0']['level'] == 'none'
assert d['close'] == {} and d['flagged'] == [] and d['close_election'] == {} and not pilots.must_address(r, 'S1'), 'a candidate is recorded and nothing more'
assert (r / 'pilots/S1/S1a/crop_t0.png').is_file() and (r / 'pilots/S1/S1b/crop_t0.png').is_file()
text = pilots.close_look(r, [(one, outs['S1a'])], [], ccfg, task=task, ask=note, answer=answer, finished=lambda nm: True, sleep=no_sleep, log=quiet)
d = pilots.load(r)
assert len(seen) == 12 and 'To address in this fix' in text['S1'] and pilots.must_address(r, 'S1') and pilots.chosen(r, 'S1') == 'S1a'
assert [f['id'] for f in d['flagged']] == ['close:S1:t0'] and d['flagged'][0]['version'] == 'S1a' and d['close']['S1'] == d['looks']['S1a']['close']
assert d['close_election']['S1'] == dict(elected='S1a', worst=dict(S1a='address', S1b='none'), milder=['S1b']), d['close_election']
# had the election gone the other way, the shot's look is the other version's and the finding of the first is not the shot's
pilots.close_look(r, [(one, outs['S1b'])], [], ccfg, task=task, ask=note, answer=answer, finished=lambda nm: True, sleep=no_sleep, log=quiet)
d = pilots.load(r)
assert d['flagged'] == [] and d['close']['S1']['t0']['level'] == 'none' and d['close_election']['S1']['milder'] == [] and len(seen) == 12
# judges that are still out when the time is up are counted when they have answered: late, never waited for
r = tmp / 'late_look'
out = lock('late_S1')
late = dict(fable=True, pilot_probe=False, pilot_close_wait_min=0)
text = pilots.close_look(r, [(one, out)], [], late, task=task, ask=note, answer=lambda nm: None, finished=lambda nm: False, sleep=no_sleep, log=quiet)
st = json.loads((r / 'pilots/S1/late_S1/state.json').read_text())
assert text == {'S1': ''} and st['stage'] == 'done' and st['open'] == 6 and pilots.load(r)['close']['S1']['t0']['status'] == 'not examined'
said['late'] = F
pilots.finish(r, dict(late, pilot_motion='off'), log=quiet, answer=answer, finished=lambda nm: True)
d = pilots.load(r)
assert d['close']['S1']['t0']['level'] == 'address' and [f['id'] for f in d['flagged']] == ['close:S1:t0'], 'the late answers are in the record'
assert (r / 'pilots/S1/late_S1/fix.md').read_text() == '', 'what the fix stage was handed is not rewritten'
assert not pilots.must_address(r, 'S1'), 'a fix stage that is run again decides as it did: by what it was handed, not by the late answers'
# a look belongs to the locked file: when the version is locked again, the look at the earlier file is put aside
r, out = tmp / 'relock', lock('re_S1')
said['re'] = P
(out / 'check' / 'check.json').write_text(json.dumps(dict(check, blend_sha256='first')))
seen = []
assert pilots.close_begin(r, 'S1', out, one, [], ccfg, task=task, log=quiet, chosen_version=False)['file'] == 'first'
assert pilots.close_poll(r, ccfg, ask=note, answer=answer, finished=lambda nm: True, log=quiet) == 0 and len(seen) == 6
assert pilots.close_begin(r, 'S1', out, one, [], ccfg, task=task, log=quiet, chosen_version=False)['stage'] == 'done', 'the same file: the same look'
(out / 'check' / 'check.json').write_text(json.dumps(dict(check, blend_sha256='second')))
st = pilots.close_begin(r, 'S1', out, one, [], ccfg, task=task, log=quiet, chosen_version=False)
assert st['file'] == 'second' and st['stage'] == 'asking' and 're_S1' not in pilots.load(r)['looks'], st
kept = list((r / 'pilots/S1/.old').glob('re_S1.*/state.json'))
assert len(kept) == 1 and json.loads(kept[0].read_text())['file'] == 'first'
assert pilots.close_poll(r, ccfg, ask=note, answer=answer, finished=lambda nm: True, log=quiet) == 0 and len(seen) == 12, 'looked at anew, the old one left alone'
# the same for the version that was chosen: what its look gave the shot leaves the record with it
said['re'] = F
(out / 'check' / 'check.json').write_text(json.dumps(dict(check, blend_sha256='third')))
pilots.close_look(r, [(one, out)], [], ccfg, task=task, ask=note, answer=answer, finished=lambda nm: True, sleep=no_sleep, log=quiet)
d = pilots.load(r)
assert pilots.chosen(r, 'S1') == 're_S1' and [f['id'] for f in d['flagged']] == ['close:S1:t0'] and pilots.must_address(r, 'S1') and len(seen) == 18
(out / 'check' / 'check.json').write_text(json.dumps(dict(check, blend_sha256='fourth')))
st = pilots.close_begin(r, 'S1', out, one, [], ccfg, task=task, log=quiet, chosen_version=False)
d = pilots.load(r)
assert st['file'] == 'fourth' and pilots.chosen(r, 'S1') is None and not pilots.must_address(r, 'S1'), 'the look at the earlier file is still the shot\'s'
assert d['chosen'] == {} and d['close'] == {} and d['flagged'] == [] and d['looks'] == {} and d['close_election'] == {}, d
assert len(list((r / 'pilots/S1/.old').glob('re_S1.*/fix.md'))) == 1 and len(list((r / 'pilots/S1/.old').glob('chosen.re_S1.*.json'))) == 1
# looks that were moved away from RUN/pilots (a redo of the shot stage keeps the record) leave the record as well
r = tmp / 'moved'
for v, o in outs.items():
    pilots.close_begin(r, 'S1', o, one, [], ccfg, task=task, log=quiet, chosen_version=False)
assert pilots.close_poll(r, ccfg, ask=note, answer=answer, finished=lambda nm: True, log=quiet) == 0
pilots.close_look(r, [(one, outs['S1a'])], [], ccfg, task=task, ask=note, answer=answer, finished=lambda nm: True, sleep=no_sleep, log=quiet)
assert sorted(pilots.load(r)['looks']) == ['S1a', 'S1b'] and pilots.load(r)['chosen'] == dict(S1='S1a')
(r / 'pilots').rename(r / 'pilots.moved')
st = pilots.close_begin(r, 'S1', outs['S1b'], one, [], ccfg, task=task, log=quiet, chosen_version=False)
d = pilots.load(r)
assert st['stage'] == 'asking' and d['looks'] == {} and d['chosen'] == {} and d['close'] == {} and d['flagged'] == [], d
# with the probe: a task is started on the locked scene, its result places the crop and reports the named target
r, out = tmp / 'probe', lock('probe_S1')
(out / 'scene_s1.blend').write_bytes(b'x')
lib.C.S, lib.C.Q = tmp / 'ps', tmp / 'pq'
cfg = dict(fable=False, pilot_close_judges=1, pilot_close_wait_min=0)
st = pilots.close_begin(r, 'S1', out, tagged, regions, cfg, task=task, log=quiet)
name, cmd, kw = tasks[-1]
assert st['stage'] == 'probing' and name == 'pilot_probe_probe_S1' and 'lock/scene_s1.blend' in cmd and kw['ro'] == ['%s:lock' % out]
spec = json.loads((r / 'pilots' / 'S1' / 'probe_S1' / 'spec.json').read_text())
assert [e['k'] for e in spec['elements']] == ['t0'] and spec['targets'][0]['part'] == 'WALL_Clock' and spec['proofs'] == [1, 24, 48]
assert pilots.close_step(r, 'S1', cfg, finished=lambda nm: False, log=quiet) == 'probing'
(tmp / 'ps' / name / 'work' / 'out' / 'probe').mkdir(parents=True)
(tmp / 'ps' / name / 'work' / 'out' / 'probe' / 'probe.json').write_text(json.dumps(dict(
    elements=dict(t0=dict(status='measured', frame=24, share=.08, box=[.5, .5, .75, .75])),
    targets={'2': dict(status='measured', seen=False, samples=[dict(frame=1, share=0.0, seen=False)], threshold=dict(share=.001))})))
seen = []
state = pilots.close_step(r, 'S1', cfg, finished=lambda nm: nm.startswith('pilot_probe'), log=quiet, answer=lambda nm: None,
                          ask=lambda nm, prompt, pics, schema, minutes=6, model='codex': seen.append(nm))
d = pilots.load(r)
assert state == 'asked' and seen == ['close_probe_S1_t0_codex0', 'close_probe_S1_t1_codex0'], (state, seen)
assert d['targets']['S1']['2']['seen'] is False and [f['id'] for f in d['flagged']] == ['targets:S1:2']
# the record: someone marks an item, the tally follows; the motion measure is taken in as it stands
d['flagged'][0]['confirmed'] = False
pilots.save(r, d)
assert pilots.tally(r)['targets'] == dict(flagged=1, confirmed=0, wrongly_flagged=1, open=0)
(tmp / 'motion.json').write_text(json.dumps(dict(floor=.03, width=480, pairs=8, shots=dict(
    S1=dict(status='measured', median=.004, low=True, hold=False, flag=True), S2=dict(status='measured', median=.004, low=True, hold=True, flag=False),
    S3=dict(status='failed', error='cannot read 3001.png', low=None, flag=None)))))
m = pilots.motion_collect(r, {}, result=tmp / 'motion.json', log=quiet)
d = pilots.load(r)
assert m['shots']['S3']['status'] == 'failed' and [f['id'] for f in d['flagged'] if f['pilot'] == 'motion'] == ['motion:S1:low']
assert next(f for f in d['flagged'] if f['id'] == 'targets:S1:2')['confirmed'] is False, 'a mark survives later writes'
assert pilots.motion_collect(r, dict(pilot_motion='off'), result=tmp / 'motion.json') is None
assert pilots.motion_begin(r, tmp, tmp / 'p.json', tmp / 'c.json', {}, task=task, log=quiet) == 'pilot_motion' and tasks[-1][2]['ngpu'] == 0
print('pilots: %d fake judges, %d fake tasks, no model and no GPU' % (len(asked), len(tasks)))
