# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The rules that set a finding of the quality check against what a scene planned (qcsort.py). No run, no kit:
made-up findings in the kit's shape and made-up contracts (a keeper's room in a lighthouse: a lamp, a storm, a
shutter, a door).

1. Each rule: what a planned moment shows decides what it explains (switch, flash, flicker, impact, cut, hold,
   silence; a jump of the sound by any event and by a cut), from `shows` or from the words of the event.
2. The margin: inside, at its edge, outside, with another margin, with the event's own slack.
3. A finding at a cut inside a shot; a finding one frame beside an event; two findings and one event.
4. What no plan can explain: render faults and what only the delivery repairs are never explained.
5. The film's timeline and the scene's data events are planned moments too; attach() carries the fields into the
   handed contract and changes nothing else.
6. A cut film like the one that showed the fault (row 44 of the list): a level that steps at a planned switch is
   explained, a flash one frame after it is not, a flash at a planned flash is, a flash where nothing is planned
   is not; the tally and the sentences say so.
7. What qcact.py does with them that needs no run: the plan a seat reads is the moments near its finding and a
   bounded number of them; two findings of one kind at the same frames are two items of the ledger; a ledger that
   cannot be read is left as it is and an item its owner refuses is not written past the owner, and both are told;
   all crops of one reading share one bound of time and a missing crop is said; frames are rendered again as whole
   findings, the shortest first; each finding a rule explains is listed with its moment; repair orders of an earlier
   reading do not stay beside a reading that orders nothing.
"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import qcsort  # noqa: E402


def find(kind, a, b=None, shot='S1', **kw):
    return dict(kind=kind, severity='review', shot=shot, shot_frames=[a, a if b is None else b], why='measured', **kw)


def sort(findings, contract, **kw):
    return qcsort.sort(copy.deepcopy(findings), qcsort.planned(contract), **kw)


def verdicts(findings, contract, **kw):
    return [(f['verdict'], f.get('rule')) for f in sort(findings, contract, **kw)]


def one(shot_fields, n=96):
    return dict(fps=24, shots=[dict(id='S1', frames=n, **shot_fields)])


EXP, NOT = 'explained', 'unexplained'

# ---------------------------------------------------------------- 1. each rule
lamp = one(dict(events=[dict(frame=40, what='the lamp goes out')]))
assert qcsort.planned(lamp)['S1'][0]['shows'] == ['switch'], 'an event whose words say nothing more is a switch'
assert verdicts([find('step', 40, 41)], lamp) == [(EXP, 'switch')]
assert verdicts([find('flash', 40)], lamp) == [(NOT, None)], 'a lamp that goes out does not explain a frame that flashes'
assert verdicts([find('flicker', 38, 44)], lamp) == [(NOT, None)]
assert verdicts([find('soft_frame', 40)], lamp) == [(NOT, None)]
storm = one(dict(events=[dict(frame=20, what='lightning over the sea'), dict(frame=60, what='the beam sweeps the window', shows='flash')]))
assert [m['shows'] for m in qcsort.planned(storm)['S1']] == [['flash'], ['flash']], 'from the words, and from `shows`'
assert verdicts([find('flash', 20), find('colour_flash', 61), find('step', 20, 21)], storm) == [(EXP, 'flash')] * 3
assert verdicts([find('soft_frame', 20)], storm) == [(NOT, None)]
fire = one(dict(events=[dict(frame=10, what='the fire in the stove', shows='flicker', span=[10, 80])]))
# a long flickering passage explains flicker inside it; a single flash or step only where it begins or ends (a span
# over a whole take would otherwise explain every pop inside it). A short one (LONG frames at most) explains them too.
assert verdicts([find('flicker', 12, 30), find('flash', 50), find('periodic_step', 60, 78), find('step', 33, 34), find('step', 10, 11), find('flash', 81)], fire) == [
    (EXP, 'flicker'), (NOT, None), (EXP, 'flicker'), (NOT, None), (EXP, 'flicker'), (EXP, 'flicker')]
spark = one(dict(events=[dict(frame=10, what='the wire sparks', shows='flicker', span=[10, 30])]))
assert verdicts([find('flash', 20), find('step', 24, 25), find('flicker', 12, 28)], spark) == [(EXP, 'flicker')] * 3
spray = one(dict(events=[dict(frame=1, what='spray on the pane', shows='flicker', span=[1, 96])]))
assert [v for v, _ in verdicts([find('step', t, t + 1) for t in range(10, 90, 10)], spray)] == [NOT] * 8, 'one span over the shot explains no pop inside it'
# a passage that is black on purpose: black frames that begin at the moment, or lie inside its span; no other black frame
dark = one(dict(events=[dict(frame=20, what='the lamp is out: the room goes dark', span=[20, 35]), dict(frame=60, what='the lights go out')]))
assert [m['shows'] for m in qcsort.planned(dark)['S1']] == [['switch', 'dark'], ['switch', 'dark']]
f = qcsort.sort([find('black_frame', 20, 35), find('black_frame', 45), find('black_frame', 60, 90), find('black_frame', 10, 35), find('step', 59, 60)], qcsort.planned(dark))
assert [(x['verdict'], x.get('rule'), x['class']) for x in f] == [(EXP, 'dark', 'render'), (NOT, None, 'render'), (EXP, 'dark', 'render'), (NOT, None, 'render'), (EXP, 'switch', 'content')], f
assert verdicts([find('black_frame', 40)], lamp) == [(NOT, None)] and verdicts([find('missing_frame', 20)], dark) == [(NOT, None)]
assert verdicts([find('flicker', 84, 90)], fire) == [(NOT, None)], 'after the span'
door = one(dict(events=[dict(frame=30, what='the door slams shut')]))
assert qcsort.planned(door)['S1'][0]['shows'] == ['impact']
assert verdicts([find('soft_frame', 30), find('flash', 31), find('step', 30, 31), find('sharp_frame', 29)], door) == [(EXP, 'impact')] * 4
assert verdicts([find('flicker', 28, 34)], door) == [(NOT, None)]
still = one(dict(hold=True, events=[]))
assert verdicts([find('repeated_frame', 5, 7), find('hold', 20, 40)], still) == [(EXP, 'hold')] * 2
assert verdicts([find('hold', 20, 40)], one({})) == [(NOT, None)], 'a picture that stands still in a shot that is no hold'
quiet = one(dict(events=[dict(frame=50, what='the wind drops and the room falls silent')]))
assert 'silence' in qcsort.planned(quiet)['S1'][0]['shows']
assert verdicts([find('sound_gap', 49.5, 52.0, time=[2.0, 2.1])], quiet) == [(EXP, 'silence')]
assert verdicts([find('sound_gap', 49.5, 52.0, time=[2.0, 2.1])], lamp) == [(NOT, None)], 'a hole in the sound is not a lamp'
assert verdicts([find('sound_jump', 40.4, time=[1.64, 1.64])], lamp) == [(EXP, 'sound')], 'what happens is heard'
mute = one(dict(events=[dict(frame=40, what='the lamp goes out', sound=False)]))
assert verdicts([find('sound_jump', 40.4, time=[1.64, 1.64])], mute) == [(NOT, None)]
assert verdicts([find('sound_jump', 70.0, time=[2.9, 2.9], at_cut=True)], lamp) == [(EXP, 'cut')], 'the kit says the jump sits on a cut'
print('rules: switch, flash, flicker, impact, hold, silence, sound and cut each explain their kinds and no other')

# ---------------------------------------------------------------- 2. the margin
for a, want in ((36, NOT), (37, EXP), (38, EXP), (40, EXP), (41, EXP), (42, EXP), (43, NOT)):
    assert verdicts([find('step', a, a + 1)], lamp)[0][0] == want, (a, want)            # frames a and a+1 against frame 40, margin 2
assert verdicts([find('step', 43, 44)], lamp, margin=3)[0][0] == EXP and verdicts([find('step', 41, 42)], lamp, margin=0)[0][0] == NOT
assert verdicts([find('step', 40, 41)], lamp, margin=0)[0][0] == EXP, 'at the event itself with no margin at all'
loose = one(dict(events=[dict(frame=40, what='the lamp goes out', slack=4)]))
assert verdicts([find('step', 45, 46)], loose)[0][0] == EXP and verdicts([find('step', 47, 48)], loose)[0][0] == NOT, 'the event\'s own slack is added'
f = sort([find('step', 44, 45)], lamp)[0]
assert f['verdict'] == NOT and f['near']['what'] == 'the lamp goes out' and f['near']['frames_away'] == 4.0, f
assert 'near' not in sort([find('step', 80, 81)], lamp)[0], 'a moment forty frames away is not named'
print('margin: 2 frames by default, the edge counts, slack is added, and the closest moment is named beside what stays open')

# ---------------------------------------------------------------- 3. a cut, one frame beside, two findings and one event
cut = one(dict(cuts=[49], events=[]))
assert verdicts([find('step', 48, 49), find('soft_frame', 49), find('flash', 48)], cut) == [(EXP, 'cut')] * 3, 'the picture may jump at a planned cut'
assert verdicts([find('flicker', 45, 52), find('step', 60, 61)], cut) == [(NOT, None)] * 2
assert verdicts([find('step', 41, 42)], lamp) == [(EXP, 'switch')], 'one frame beside the event'
two = sort([find('step', 40, 41), find('sound_jump', 40.2, time=[1.63, 1.63])], lamp)
assert [x['verdict'] for x in two] == [EXP, EXP] and two[0]['event']['what'] == two[1]['event']['what'], 'the picture and the sound of one event'
same = sort([find('step', 40, 41, where=[0, 0, .3, .3]), find('step', 40, 41, where=[.6, .6, 1, 1])], lamp)
assert [x['verdict'] for x in same] == [EXP, EXP], 'two places that step at the same frames are one event'
twice = sort([find('step', 41, 42), find('step', 39, 40)], lamp)
assert [x['verdict'] for x in twice] == [NOT, EXP], 'a lamp goes out once: the closer step is the event, the other one is not'
pair = one(dict(events=[dict(frame=40, what='the lamp goes out'), dict(frame=42, what='the shutter bangs open')]))
assert [x['verdict'] for x in sort([find('step', 41, 42), find('step', 39, 40)], pair)] == [EXP, EXP], 'two events, two steps'
print('a cut explains a jump of the picture; one frame beside an event is the event; one event explains one place in time for each kind')

# ---------------------------------------------------------------- 4. what no plan explains
for kind in qcsort.RENDER:
    f = sort([find(kind, 40)], lamp)[0]
    assert f['verdict'] == NOT and f['class'] == 'render', kind
for kind in ('master_frame_slip', 'sound_length', 'sound_clipping', 'edit_list_differs'):
    f = sort([find(kind, 40)], lamp)[0]
    assert f['verdict'] == NOT and f['class'] == 'delivery', kind
assert [sort([find(k, 40)], one({}))[0]['class'] for k in ('flash', 'step', 'sound_jump')] == ['content', 'content', 'sound']
assert sort([dict(kind='step', severity='review', shot='S9', shot_frames=[3, 4])], lamp)[0]['verdict'] == NOT, 'a shot the contract does not know'
assert sort([dict(kind='step', severity='review', shot='S1')], lamp)[0]['verdict'] == NOT, 'a finding without frames'
print('render faults and delivery faults are never set against a plan')

# ---------------------------------------------------------------- 5. timeline, data events, attach
two_shots = dict(fps=24, shots=[dict(id='S1', frames=48), dict(id='S2', frames=48)])
tline = dict(moments=[dict(name='the light fails', scene='B', frame=60, what='the lamp goes out', slack=1), dict(name='elsewhere', scene='A', frame=60, what='x')])
m = qcsort.planned(two_shots, timeline=tline, letter='B')
assert m['S1'] == [] and [(x['frame'], x['source'], x['slack']) for x in m['S2']] == [(12, 'timeline', 1)], m
assert qcsort.sort([find('step', 12, 13, shot='S2')], m)[0]['rule'] == 'switch'
data = [dict(t=0.5, kind='gust'), dict(t=2.5, kind='impact', what='a wave hits the wall'), dict(kind='broken')]
m = qcsort.planned(two_shots, data=data)
assert [(x['frame'], x['shows']) for x in m['S1']] == [(13, [])] and [(x['frame'], x['shows']) for x in m['S2']] == [(13, ['impact'])], m
# an event of the data that does not say what it shows explains nothing (a simulation writes hundreds: with a switch at
# each, a level that steps anywhere near one would be explained, and every jump of the sound); it is named as the closest
# moment. With `shows` it explains what an event of the contract with that word explains; with `sound: true` a jump of the sound.
f = qcsort.sort([find('step', 12, 13), find('sound_jump', 13)], m)
assert [(x['verdict'], x['near']['what'], x['near']['frames_away']) for x in f] == [(NOT, 'gust (the scene\'s data)', 0.0)] * 2, f
said = qcsort.planned(two_shots, data=[dict(t=0.5, kind='gust', shows='switch'), dict(t=1.0, kind='thud', sound=True)])
f = qcsort.sort([find('step', 12, 13), find('sound_jump', 13), find('sound_jump', 25), find('step', 24, 25)], said)
assert [(x['verdict'], x.get('rule')) for x in f] == [(EXP, 'switch'), (EXP, 'sound'), (EXP, 'sound'), (NOT, None)], f
# (the clockwork that turns the lamp ticks ten times a second, and its program writes every tick down)
dense = qcsort.planned(dict(fps=24, shots=[dict(id='S1', frames=720)]), data=[dict(t=k / 10.0, kind='tick') for k in range(300)])
assert len(dense['S1']) == 300 and not [t for t in range(2, 721) if qcsort.sort([find('step', t - 1, t), find('sound_jump', t)], dense)[0]['verdict'] == EXP], 'dense data events explain no step'
assert not [t for t in range(2, 721, 7) if qcsort.sort([find('sound_jump', t)], dense)[0]['verdict'] == EXP], 'and no jump of the sound'
# twenty thousand events that say what they show: a finding is set only against the moments near it (well under a second, not a minute)
import time as _time
many = qcsort.planned(dict(fps=24, shots=[dict(id='S1', frames=720)]), data=[dict(t=k * 30 / 20000.0, kind='sample', shows='switch') for k in range(20000)])
t0 = _time.time()
f = qcsort.sort([find('step', t - 1, t) for t in range(2, 721)], many)
assert _time.time() - t0 < 20 and len(many['S1']) == 20000, _time.time() - t0
assert qcsort.sort([find('soft_frame', 13, shot='S2'), find('soft_frame', 13)], m)[0]['rule'] == 'impact'
raw = dict(shots=[dict(id='S1', frames=48, hold=True, cuts=[25, 1, 99, 'x'], events=[
    dict(frame=10, what='the  beam passes', shows='flash', sound=False, span=[10, 14], slack=1, colour='red'), dict(frame=99, what='outside'), dict(what='no frame')]),
    dict(id='S2', frames=48, events=[dict(frame=5, what='kept', shows=['impact', 'nonsense'])])])
con = dict(title='t', shots=[dict(id='S1', frames=48, intent='i'), dict(id='S2', frames=48, events=[dict(frame=5, what='kept', id='e1')])])
was = copy.deepcopy(con)
qcsort.attach(raw, con)
assert con['shots'][0] == dict(id='S1', frames=48, intent='i', hold=True, cuts=[25],
                               events=[dict(frame=10, what='the beam passes', span=[10, 14], slack=1, shows=['flash'], sound=False)]), con['shots'][0]
assert con['shots'][1]['events'] == [dict(frame=5, what='kept', id='e1', shows=['impact'])] and con['title'] == 't'
again = copy.deepcopy(was)
qcsort.attach(dict(shots=[dict(id='S1'), dict(id='S2')]), again)
assert again == was, 'a contract whose author wrote none of the fields is not changed'
print('timeline moments and data events are planned moments; attach() carries events, shows, sound, cuts and hold and nothing else')

# ---------------------------------------------------------------- 6. a cut film, as the one that showed the fault
contracts = {
    'C': dict(fps=24, shots=[dict(id='S2', frames=60, events=[dict(frame=36, what='the lamp in the gallery goes out')]),
                             dict(id='S3', frames=60, events=[dict(frame=37, what='the four lamps of the stair go out')])]),
    'F': dict(fps=24, shots=[dict(id='S3', frames=72, events=[dict(frame=19, what='the far light answers', shows='flash'), dict(frame=55, what='the far light answers again', shows='flash')])]),
    'J': dict(fps=24, shots=[dict(id='S4', frames=48, events=[dict(frame=14, what='the engine below stops')])]),
}
moments = {}
for letter, c in contracts.items():
    for sid, ms in qcsort.planned(c).items():
        moments['%s.%s' % (letter, sid)] = ms
found = [find('step', 36, 37, shot='C.S2', id='Q007'), find('flash', 14, shot='C.S2', id='Q005'), find('flash', 38, shot='C.S3', id='Q010'),
         find('step', 37, 38, shot='C.S3', id='Q009'), find('flash', 19, shot='F.S3', id='Q032'), find('flash', 55, shot='F.S3', id='Q033'),
         find('flicker', 30, 41, shot='J.S4', id='Q066'), find('sound_jump', 14.5, shot='J.S4', id='Q067', time=[193.5, 193.5]),
         find('sound_gap', 20.0, 24.8, shot='J.S4', id='Q023', time=[194.0, 194.2]), find('sound_jump', 1.0, shot='C.S2', id='Q001', time=[46.0, 46.0], at_cut=True)]
qcsort.sort(found, moments)
got = {f['id']: f['verdict'] for f in found}
assert [k for k, v in sorted(got.items()) if v == EXP] == ['Q001', 'Q007', 'Q009', 'Q032', 'Q033', 'Q067'], got
assert [k for k, v in sorted(got.items()) if v == NOT] == ['Q005', 'Q010', 'Q023', 'Q066'], got
by = {f['id']: f for f in found}
assert by['Q010']['near']['what'] == 'the four lamps of the stair go out' and 'near' not in by['Q005'], 'the fault beside the event names the event; the other has none'
t = qcsort.tally(found)
assert t['explained'] == dict(count=6, by_rule=dict(switch=2, flash=2, sound=1, cut=1), by_kind=dict(step=2, flash=2, sound_jump=2)), t
assert t['unexplained'] == dict(count=4, by_kind=dict(flash=2, flicker=1, sound_gap=1), by_class=dict(content=3, sound=1)), t
s = qcsort.sentence(by['Q010'])
assert s.startswith('shot C.S3, frame 38: flash. measured') and 'the four lamps of the stair go out' in s and 'does not explain' in s, s
assert 'Planned: the lamp in the gallery goes out (frame 36)' in qcsort.sentence(by['Q007']) and 'Nothing is planned near it' in qcsort.sentence(by['Q005'])
assert 'about frame 20' in qcsort.sentence(by['Q023'])
print('a cut film: 6 of 10 findings explained by planned moments (%s), 4 left for a person or a repair' % t['explained']['by_rule'])
# ---------------------------------------------------------------- two flashes that mirror each other are one step
def fl(i, a, b, codes, sid='S1', **more):
    return dict(dict(id='Q%03d' % i, kind='flash', severity='review', shot=sid, shot_frames=[a, b], files=['f%04d.jpg' % a, 'f%04d.jpg' % b], where=[.1, .2, .5, .6],
                     measure=dict(codes=codes, z=20.0), why='x'), **more)


got = qcsort.mirror([fl(1, 53, 57, 28.4), fl(2, 61, 65, -21.7, where=[.3, .1, .9, .5]), fl(3, 81, 81, 30.0)], gap=4)
assert [(f['kind'], f['shot_frames']) for f in got] == [('step', [57, 61]), ('flash', [81, 81])], got
assert got[0]['merged'] == ['Q001', 'Q002'] and got[0]['files'] == ['f0057.jpg', 'f0061.jpg'] and got[0]['where'] == [.1, .1, .9, .6] and got[0]['measure']['codes'] == -50.1, got[0]
assert 'changes by about 50 codes and stays' in got[0]['why']
con = dict(shots=[dict(id='S1', frames=96, events=[dict(frame=60, what='the lamp is turned down')])])
st, other = qcsort.sort(got, qcsort.planned(con), margin=2)
assert (st['verdict'], st['rule'], other['verdict']) == ('explained', 'switch', 'unexplained'), (st, other)
for pair, why in (([fl(1, 53, 57, 28.4), fl(2, 61, 65, 21.7)], 'the same direction twice'), ([fl(1, 53, 57, 28.4), fl(2, 69, 73, -21.7)], 'not neighbours'),
                  ([fl(1, 53, 57, 28.4), fl(2, 61, 65, -4.0)], 'one far smaller than the other'), ([fl(1, 53, 57, 28.4), fl(2, 61, 65, -21.7, sid='S2')], 'two shots'),
                  ([fl(1, 14, 14, 28.4), fl(2, 16, 16, -21.7)], 'two frames apart in a film of every frame')):
    assert [f['kind'] for f in qcsort.mirror(pair, gap=4 if pair[0]['shot_frames'][0] > 20 else 1)] == ['flash', 'flash'], why
assert [f['kind'] for f in qcsort.mirror([fl(1, 14, 15, 9.0), fl(2, 16, 17, -8.0)])] == ['step']
print('mirror: two flashes before and after a step are the one step, which a planned switch explains; pairs that are not one stay two')

# ---------------------------------------------------------------- 7. qcact.py, without a run
import json  # noqa: E402
import tempfile  # noqa: E402
import types  # noqa: E402
import qcact  # noqa: E402

room = dict(id='S1', frames=720, title='the lamp room')
ms = qcsort.planned(dict(fps=24, shots=[dict(room, events=[dict(frame=500, what='the lamp goes out')])]), data=[dict(t=k * 30 / 2000.0, kind='sample') for k in range(2000)])['S1']
text = qcact.plan_text(room, ms, (500.0, 501.0))
assert len(ms) == 2001 and text.count('planned, frame') == qcact.PLAN_MOST and 'the lamp goes out' in text and len(text) < 4000, text
assert '(%d more planned moments of this shot are not listed here' % (2001 - qcact.PLAN_MOST) in text.splitlines()[-1], text.splitlines()[-1]
assert 'the lamp goes out' not in qcact.plan_text(room, ms, (100.0, 100.0)) and 'not listed' not in qcact.plan_text(room, ms[:5], (100.0, 100.0))
for good in ({}, dict(qc_act='off'), dict(qc_act='act', qc_early_wait_min=0, qc_wait_min=.2, qc_again_min=1), dict(qc_act='report', qc_wait_min=3, qc_judge=0, qc_again=8, qc_margin=2),
             dict(qc=False, qc_act='act', qc_early_set=dict(pop_z=9.0)), dict(qc_act='act', qc_early_set=None, qc_wait_min=None)):
    qcact.validate(good)
for wrong in (dict(qc_act='active'), dict(qc_act=None), dict(qc_act=True), dict(qc_wait_min='inf'), dict(qc_wait_min=float('inf')), dict(qc_wait_min=float('nan')), dict(qc_again=-1),
              dict(qc_judge='6'), dict(qc_margin=True), dict(qc_again_min=10 ** 400), dict(qc_early_set=[1])):
    try:
        qcact.validate(wrong)
        raise AssertionError('not refused: %r' % wrong)
    except ValueError as e:
        assert list(wrong)[0] in str(e), e
quiet = lambda *a: None  # noqa: E731
flash = lambda why: dict(kind='flash', shot='S1', shot_frames=[5, 5], why=why)  # noqa: E731
pair = lambda: [qcact.item('qc', flash(w), 'report', 'open', 'qcsort', 'no plan explains it', 'v1', 'farm_') for w in ('at the left', 'at the right')]  # noqa: E731
had = sys.modules.get('closure')
with tempfile.TemporaryDirectory() as d:
    run = Path(d)
    sys.modules['closure'] = None                                   # this package's own writer (an install without closure.py)
    assert qcact.ledger(run, pair(), log=quiet) == [] and qcact.ledger(run, pair(), log=quiet) == []
    book = json.loads((run / 'findings.json').read_text())['items']
    assert sorted((i['id'], i['text'].split('. ')[-1].rstrip('.')) for i in book) == [('qc:S1:farm_flash_5-5', 'Nothing is planned near it'), ('qc:S1:farm_flash_5-5_2', 'Nothing is planned near it')], book
    assert sorted('left' in i['text'] for i in book) == [False, True], 'two places at the same frames are two items'
    (run / 'findings.json').write_text('{"items": [{"source": "another"')
    bad = qcact.ledger(run, pair(), log=quiet)
    assert len(bad) == 1 and 'not written' in bad[0] and (run / 'findings.json').read_text() == '{"items": [{"source": "another"', bad
    rec = dict(left=[])
    qcact._told(rec, bad)
    assert rec['left'] == [dict(what='the ledger (RUN/findings.json)', why=bad[0])]
    (run / 'findings.json').unlink()

    def refuse(*a, **kw):
        raise ValueError('not this one')
    sys.modules['closure'] = types.SimpleNamespace(add=refuse)      # the owner refuses: nothing is written past it, and it is told
    bad = qcact.ledger(run, pair(), log=quiet)
    assert len(bad) == 2 and all('closure.py did not take it' in b for b in bad) and not (run / 'findings.json').exists(), bad
    found = [dict(id='Q%d' % k, verdict='unexplained', kind='flash', pics=dict(dir=d, fmt='%04d.png', a=k, b=k)) for k in (1, 2)]
    rec = {}
    assert qcact.crops(found, run / 'crops', '/bin/false', rec=rec) == {} and rec['crops']['failed'] == ['Q1', 'Q2'] and rec['crops']['not_tried'] == [], rec
    rec = {}
    assert qcact.crops(found, run / 'crops', '/bin/false', rec=rec, budget=0) == {} and rec['crops']['not_tried'] == ['Q1', 'Q2'] and 'were not tried' in rec['crops']['why'], rec
    told = []
    f = qcsort.sort([find('flicker', 12, 30), find('periodic_step', 40, 50), find('flicker', 52, 60), find('periodic_step', 62, 70), find('flash', 50)], qcsort.planned(fire))
    by = qcact.explained_by(f, log=lambda *a: told.append(' '.join(map(str, a))))
    assert [(x['kind'], x['frames'], x['rule'], x['event']['what'], x['event']['frame'], x['event']['last']) for x in by] == [
        ('flicker', [12, 30], 'flicker', 'the fire in the stove', 10, 80), ('periodic_step', [40, 50], 'flicker', 'the fire in the stove', 10, 80),
        ('flicker', [52, 60], 'flicker', 'the fire in the stove', 10, 80), ('periodic_step', [62, 70], 'flicker', 'the fire in the stove', 10, 80)], by
    assert len(told) == 1 and 'one planned moment explains 4 findings: shot S1, frame 10 to 80, "the fire in the stove"' in told[0], told
    assert qcact.explained_by(f * 60, most=200)[-1] == dict(more=40)
    # frames to render again: whole findings, the shortest first; a passage that does not fit the bound is left whole
    class Stop(Exception):
        pass

    def no_task(*a, **kw):
        raise Stop()
    off = types.SimpleNamespace(on=lambda: False)
    QC = qcact.Scene(dict(RUN=run, FARM=run / 'farm', CFG={}, RX=384, RY=216, REVISE=off, LANES=off, code_task=no_task, log=quiet))
    plan = dict(groups=[dict(sid='S1', frames=400, blend='/nowhere/s1.blend', sha256='0' * 64)])
    again = lambda a, b, kind, klass: dict(kind=kind, verdict=NOT, shot='S1', shot_frames=[a, b], farm=[1000 + a, 1000 + b], **{'class': klass})  # noqa: E731
    found = [again(200, 215, 'black_frame', 'render'), again(230, 230, 'flash', 'content'), again(100, 101, 'colour_flash', 'content'), again(300, 304, 'black_frame', 'render')]
    rec = dict(left=[], spent={})
    try:
        QC.again(found, plan, dict(again=8, again_min=20), rec)
        raise AssertionError('the render task was not handed out')
    except Stop:
        pass
    spec = json.loads((run / 'qcact' / 'farm' / 'again_spec.json').read_text())
    assert spec['groups'][0]['frames'] == [100, 101, 230, 300, 301, 302, 303, 304], spec
    assert len(rec['left']) == 1 and rec['left'][0]['what'] == 'rendering again frames %s' % list(range(1200, 1216)) and 'qc_again (8 frames)' in rec['left'][0]['why'], rec['left']
    assert found[0]['again'].startswith('not rendered again') and 'again' not in found[1], found[0]
    (run / 'repair').mkdir()
    for name in ('B.json', 'revision.json', 'rev.json', 'brief.md'):
        (run / 'repair' / name).write_text('{}')
    assert qcact.repair_orders(dict(RUN=run), [], {}, []) == dict(orders=[]) and list((run / 'repair').iterdir()) == [], 'orders of an earlier reading are gone'
if had is None:
    sys.modules.pop('closure', None)
else:
    sys.modules['closure'] = had
print('qcact without a run: a seat reads the %d moments nearest its finding of %d; two places at the same frames are two items; an unreadable ledger and an owner\'s refusal are left alone and told; '
      'crops share one bound; frames are rendered again as whole findings, the shortest first; old repair orders do not stay' % (qcact.PLAN_MOST, len(ms)))
print('PASS')
