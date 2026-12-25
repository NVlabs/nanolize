# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""closure.py without a scheduler: the ledger, the rule for "worse than before", what the pilots found on its way into
the ledger, the triage seat (asked once, asked again, silent, late, no home), the notes, the end of a scene, what
arrives after it, and the report. Judges are stand-ins; the looks are the real pilots.py on made-up pictures.

The shot is one long take of 960 frames with ten tagged elements, the shape of a film made in one take: its lock
has proofs of three frames, so most elements are looked at outside the frames the plan gives them."""
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
sys.path.insert(0, str(tree / 'kit' / 'animatic'))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lib       # noqa: E402
import pilots    # noqa: E402
import closure   # noqa: E402
import draw      # noqa: E402

lib.FF = str(Path.home() / 'bin' / 'ffmpeg')
tmp = Path(tempfile.mkdtemp(prefix='closure_ledger-'))
lib.C.S = tmp / 's'
quiet = lambda *a: None
rd = lambda p: json.loads(Path(p).read_text())

# ---------------------------------------------------------------- 1. the ledger
run = tmp / 'ledger'
run.mkdir()
assert closure.mode({}) == 'off' and closure.mode(dict(closure='act')) == 'act' and closure.mode(dict(closure='report')) == 'report'
assert closure.mode(dict(closure='act', adopt='/some/run')) == 'off' and closure.mode(dict(closure='yes')) == 'off'
a = closure.add(run, 'qc', 'S2', 'flicker_40', 'the lamp flickers', frames=[40, 52], version='S2a', fact='the plan has a steady lamp')
assert a['id'] == 'qc:S2:flicker_40' and a['state'] == 'open' and a['frames'] == [40, 52] and a['level'] == 'report' and a['by'] is None
closure.add(run, 'real', 'S1', 'sky', 'the sky is flat', level='address')
assert [x['id'] for x in closure.open_items(run)] == ['qc:S2:flicker_40', 'real:S1:sky'] and [x['id'] for x in closure.open_items(run, 'S2')] == ['qc:S2:flicker_40']
at = closure.items(run, 'S2')[0]['at']
again = closure.add(run, 'qc', 'S2', 'flicker_40', 'the lamp flickers', frames=[40, 52], version='S2a', fact='the plan has a steady lamp')
assert again['at'] == at, 'the same finding again changes nothing'
s = closure.settle(run, 'qc:S2:flicker_40', 'explained', 'rule', 'the contract plans a lamp that fails at frame 40')
assert s['state'] == 'explained' and s['by'] == 'rule' and closure.open_items(run, 'S2') == [] and closure.settle(run, 'qc:S9:none', 'left', 'x', 'y') is None
kept = closure.add(run, 'qc', 'S2', 'flicker_40', 'the lamp flickers', frames=[40, 52], version='S2a', fact='the plan has a steady lamp')
assert kept['state'] == 'explained', 'found again on the same version: what became of it stays'
back = closure.add(run, 'qc', 'S2', 'flicker_40', 'the lamp flickers', frames=[41, 50], version='S2fix')
assert back['state'] == 'open' and back['history'][0]['state'] == 'explained' and back['history'][0]['version'] == 'S2a' and back['frames'] == [41, 50]
try:
    closure.settle(run, 'real:S1:sky', 'open', 'x', 'y')
    raise SystemExit('settle accepted "open"')
except ValueError:
    pass
closure.settle(run, 'real:S1:sky', 'dismissed', 'triage_S1', 'the sky is meant to be overcast')
t = closure.tally(run)
assert t['items'] == 2 and t['open'] == 1 and t['dismissed'] == 1 and t['by_source'] == dict(qc=dict(open=1), real=dict(dismissed=1)), t
assert rd(run / 'findings.json')['version'] == 1 and set(rd(run / 'findings.json')['items'][0]) >= {
    'id', 'source', 'shot', 'frames', 'text', 'level', 'state', 'by', 'why', 'version', 'at'}

# several programs write at the same time: nothing is lost and the file is never half written
many = tmp / 'many'
many.mkdir()
code = ('import sys; sys.path.insert(0, %r); import c2vtree, closure\n'
        'for i in range(40):\n'
        '    closure.add(%r, "qc", "S%%s" %% sys.argv[1], "k%%d" %% i, "finding %%d" %% i)\n'
        '    if i %% 2: closure.settle(%r, "qc:S%%s:k%%d" %% (sys.argv[1], i), "dismissed", "p" + sys.argv[1], "odd")\n' % (str(tree), str(many), str(many)))
procs = [subprocess.Popen([sys.executable, '-B', '-c', code, str(n)]) for n in range(6)]
seen = set()
while any(p.poll() is None for p in procs):
    seen.add(len(closure.load(many)['items']))       # a reader in between always gets a whole file
    time.sleep(.01)
assert all(p.returncode == 0 for p in procs), [p.returncode for p in procs]
t = closure.tally(many)
assert t['items'] == 240 and t['dismissed'] == 120 and t['open'] == 120, t
print('ledger: add, settle, found again, the tally; six programs wrote 240 items at once (a reader saw %d sizes on the way)' % len(seen), flush=True)

# ---------------------------------------------------------------- 2. the one rule for "worse than before"
rec = lambda fc, ff, answered=3, what='the left hand', **kw: dict(dict(status='examined', what=what, votes=dict(
    codex=dict(asked=3, answered=answered, fail=fc), claude=dict(asked=3, answered=answered, fail=ff))), **kw)
assert closure.seats(rec(0, 1)) == (5, 1) and closure.seats(dict(status='not examined')) is None and closure.seats(None) is None
w = closure.regression(rec(0, 1), rec(1, 3))
assert w == 'the left hand passes 2 of 6 judges, before it passed 5 of 6', w       # the numbers of the revision that was kept by mistake
assert closure.regression(rec(0, 0), rec(1, 1)) and closure.regression(rec(1, 3), rec(1, 3)) is None and closure.regression(rec(1, 3), rec(0, 1)) is None
assert closure.regression(rec(0, 0), rec(0, 0, answered=2)) is None, 'a judge who did not answer makes nothing worse'
assert closure.regression(rec(0, 0), dict(status='not examined', what='x')) is None and closure.regression(None, rec(3, 3)) is None
assert closure.regression(rec(0, 1), rec(0, 2), drop=2) is None and closure.regression(rec(0, 1), rec(1, 2), drop=2)
assert closure.regression(rec(0, 0), rec(0, 1, answered=1), drop=1) and closure.regression(rec(0, 0), rec(0, 1, answered=1), drop=2) is None, 'four silent judges are not four rejections'
assert closure.regression(rec(0, 0), rec(0, 1)) is None and closure.regression(rec(0, 0), rec(0, 1), drop=1), 'one judge of six who answers differently refuses nothing by default'
gone = dict(status='not examined', what='the left hand', error="ValueError('the element covers no pixel of the proof frames in its window')")
assert closure.regression(rec(0, 0), gone) == 'the left hand is no longer in the frames it was looked at in'
print('the rule: fewer judges pass and more reject; a silent judge and a look nobody answered prove nothing', flush=True)

# ---------------------------------------------------------------- 3. one long take: what the pilots found, into the ledger
N, PROOFS = 960, (1, 480, 960)
# ten elements; where the plan places each, how many of the three judges of each family reject it in the elected version
PLAN = [('hand on the lever', [470, 490], (3, 3)), ('index on the key', [95, 97], (3, 3)), ('glove on the switch', [112, 114], (2, 3)),
        ('gauge needle', [1, 20], (0, 3)), ('caption with the date', None, (0, 0)), ('face at the window', [900, 940], (0, 2)),
        ('strap buckle', [300, 310], (0, 0)), ('wheel on the rail', [955, 960], (3, 2)), ('pump shaft', [600, 640], (0, 0)),
        ('second hand', [480, 480], (0, 3))]
shot = dict(id='S1', frames=N, targets=[dict(part='RIG_part%d' % i, risk='contact', what=what, **({'window': w} if w else {}))
                                        for i, (what, w, _) in enumerate(PLAN)] +
            [dict(part='RIG_lamp', mode='direct', window=[200, 260], what='the warning lamp'), dict(part='RIG_dial', mode='direct', what='the dial')])
shot = pilots.extend(dict(shots=[shot]), dict(shots=[dict(id='S1', frames=N)]))['shots'][0]
assert len(shot['targets']) == 12, pilots.DROPPED


def lock(name, sid='S1'):
    out = tmp / 's' / ('lock_' + name) / 'work' / 'out'
    (out / 'check').mkdir(parents=True)
    cv = draw.Canvas(640, 360, (40, 40, 40))
    cv.rect(320, 180, 480, 270, (200, 150, 120))
    for f in PROOFS:
        cv.save(str(out / 'check' / ('proof_f%03d.png' % f)))
    cv.save(str(out / 'check' / 'strip.png'))
    (out / 'check' / 'mid_small.jpg').write_bytes((out / 'check' / 'strip.png').read_bytes())      # a stand-in: nobody decodes it here
    (out / 'check' / 'check.json').write_text(json.dumps(dict(blend_sha256=name)))
    (out / ('scene_%s.blend' % sid.lower())).write_bytes(b'x')
    return out


def nearest(w):
    inside = [f for f in PROOFS if w and w[0] <= f <= w[1]]
    return inside[0] if inside else min(PROOFS, key=lambda f: abs(f - (w[0] + w[1]) / 2)) if w else 480


def probe(tag, unseen=(), gone=()):
    """What kit/pilots/probe.py would leave for a version: each element on the proof frame nearest to its frames."""
    p = tmp / 's' / ('pilot_probe_' + tag) / 'work' / 'out' / 'probe'
    p.mkdir(parents=True)
    els = {'t%d' % i: dict(status='measured', frame=nearest(w), share=0.0 if i in gone else .03, box=None if i in gone else [.5, .5, .75, .75])
           for i, (_, w, _) in enumerate(PLAN)}
    tg = {str(i): dict(part=t['part'], mode='direct', status='measured', seen=i not in unseen, threshold=dict(share=.001),
                       samples=[dict(frame=1, share=.0 if i in unseen else .02, seen=i not in unseen)]) for i, t in enumerate(shot['targets']) if t.get('mode')}
    (p / 'probe.json').write_text(json.dumps(dict(elements=els, targets=tg, errors=[], frames=[1, N])))


def judges(said):
    """An answer function for the close-look judges: said {version: {element index: (codex rejects, claude rejects)}}."""
    def answer(nm):
        _, tag, k, seat = nm.split('_')
        fam, j = seat.rstrip('0123456789'), int(seat[-1])
        bad = j < said[tag].get(int(k[1:]), PLAN[int(k[1:])][2])[0 if fam == 'codex' else 1]
        ids = [i['id'] for i in pilots.cards()['contact']['items']]
        return dict(accept='fail' if bad else 'pass', reason='it does not touch' if bad else 'none',
                    checks=[dict(id=i, verdict='fail' if bad and i == ids[0] else 'pass', note='a gap at the fingertip' if bad and i == ids[0] else 'none') for i in ids])
    return answer


def no_sleep(s):
    raise AssertionError('waited')


tasks, asked = [], []
task = lambda name, files, cmd, **kw: tasks.append(name)
ask = lambda name, prompt, pics, schema, minutes=6, model='codex': asked.append((name, prompt, [(str(p), n) for p, n in pics], schema, minutes, model))
CFG = dict(fable=True, closure='act', pilot_close_wait_min=0, closure_triage_min=8)
run = tmp / 'take'
run.mkdir()
elected = lock('S1a')
probe('S1a', unseen={10})
look = lambda out, said: pilots.close_look(run, [(shot, out)], [], CFG, task=task, ask=lambda *a, **k: None, answer=judges(said), finished=lambda n: True,
                                           sleep=no_sleep, log=quiet)
text = look(elected, dict(S1a={}))['S1']
d = pilots.load(run)
levels = {k: r['level'] for k, r in d['close']['S1'].items()}
assert levels == dict(t0='address', t1='address', t2='address', t3='advise', t4='none', t5='advise', t6='none', t7='address', t8='none', t9='advise'), levels
assert d['close']['S1']['t1']['frame'] == 1 and d['close']['S1']['t7']['frame'] == 960 and d['close']['S1']['t0']['frame'] == 480
assert sorted(f['id'] for f in d['flagged']) == sorted(['close:S1:t%d' % i for i in (0, 1, 2, 3, 5, 7, 9)] + ['targets:S1:10']), d['flagged']
closure.follow(run, 'S1', 'S1a')
got = {x['id']: x for x in closure.items(run)}
assert sorted(got) == sorted(f['id'] for f in d['flagged']) and all(x['state'] == 'open' and x['version'] == 'S1a' for x in got.values())
assert got['close:S1:t1']['frames'] == [95, 97] and got['close:S1:t1']['looked_at'] == 1 and got['close:S1:t1']['level'] == 'address'
assert got['close:S1:t3']['level'] == 'report' and got['close:S1:t3']['look_level'] == 'advise' and got['close:S1:t3']['passes'] == [3, 3]
assert got['targets:S1:10']['frames'] == [200, 260] and got['targets:S1:10']['what'] == 'the warning lamp'
assert got['close:S1:t0']['picture'].endswith('pilots/S1/S1a/crop_t0.png') and 'a gap at the fingertip' in got['close:S1:t0']['wrote']
before = (run / 'findings.json').read_bytes()
closure.follow(run, 'S1', 'S1a')
assert (run / 'findings.json').read_bytes() == before, 'the same look again changes nothing'
closure.rules(run, 'S1', 'pre')
got = {x['id']: x for x in closure.items(run)}
# every family rejects four elements; two of them were looked at inside the frames the plan gives them: those are notes by rule
assert {k for k, x in got.items() if x['state'] == 'note'} == {'close:S1:t0', 'close:S1:t7'} and got['close:S1:t0']['by'] == 'rule', got['close:S1:t0']
assert got['close:S1:t1']['state'] == 'open' and got['close:S1:t2']['state'] == 'open', 'a look outside its frames is no verdict: it goes to the seat'

# ---------------------------------------------------------------- 4. the triage seat
st = closure.triage_begin(run, CFG, 'S1', 'pre', 'S1a', elected, 'A machine room at night.', ask=ask, log=quiet)
assert st['stage'] == 'asked' and len(asked) == 1, st
name, prompt, pics, schema, minutes, model = asked[0]
assert name == 'triage_S1' and schema == 'triage_schema.json' and model == 'claude' and minutes == 8
todo = ['close:S1:t1', 'close:S1:t2', 'close:S1:t3', 'close:S1:t5', 'close:S1:t9', 'targets:S1:10']
assert st['ids'] == {'F%d' % (i + 1): fid for i, fid in enumerate(todo)}, st['ids']
assert [n for _, n in pics] == ['SHOT.png', 'MID.jpg', 'F1.png', 'F2.png', 'F3.png', 'F4.png', 'F5.png'], [n for _, n in pics]
assert '@' not in prompt and 'A machine room at night.' in prompt and all(('\nF%d' % i) in prompt for i in range(1, 7)) and '\nF7' not in prompt
assert 'index on the key (contact)' in prompt and 'The plan places this in frames 95 to 97; the cut-out is of frame 1, outside them' in prompt
assert 'RIG_lamp (the warning lamp)' in prompt and 'in frames 200 to 260, is not visible there' in prompt and 'a gap at the fingertip' in prompt
assert 'hand on the lever' not in prompt and 'wheel on the rail' not in prompt, 'what a rule settled is not asked about'
# the scheduler is killed and started again in the middle: the same seat gets the same question, so nobody is asked twice
(run / 'closure/S1/pre.json').write_text(json.dumps(dict(rd(run / 'closure/S1/pre.json'), stage='asking')))
closure.add(run, 'qc', 'S1', 'late', 'something that came after the question was written')
st = closure.triage_begin(run, CFG, 'S1', 'pre', 'S1a', elected, 'Another line.', ask=ask, log=quiet)
assert asked[1] == asked[0] and st['stage'] == 'asked' and 'F7' not in st['ids'], 'a restart asks the question that was written down'
closure.settle(run, 'qc:S1:late', 'dismissed', 'test', 'not part of this')
waiting = dict(ask=ask, answer=lambda nm: None, finished=lambda nm: False, log=quiet)
assert closure.triage_step(run, CFG, 'S1', 'pre', **waiting) is False and len(asked) == 2 and len(closure.open_items(run, 'S1')) == 6
# the seat ends without an answer in its form: asked once more, the same question
assert closure.triage_step(run, CFG, 'S1', 'pre', ask=ask, answer=lambda nm: dict(items='nothing'), finished=lambda nm: True, log=quiet) is False
assert len(asked) == 3 and asked[2][0] == 'triage_S1r' and asked[2][1:] == asked[0][1:] and rd(run / 'closure/S1/pre.json')['again'] is True
VERDICT = dict(F1=('cannot tell', 'The picture is of the first frame; the key is pressed later.'),
               F2=('fault', 'The glove stops short of the switch: there is air between the fingertip and the lever from the moment it reaches out until it lets go.'),
               F3=('no fault', 'The needle is small and sharp; nothing a viewer would notice.'),
               F4=('fault', 'The face at the window has no eyes when it turns to the camera near the end.'),
               F5=('no fault', 'It reads as a second hand.'), F6=('fault', 'The warning lamp is hidden behind the pipe while it should be seen blinking.'))
reply = dict(items=[dict(id=k + '.', verdict=v, note=n) for k, (v, n) in VERDICT.items()])
assert closure.triage_step(run, CFG, 'S1', 'pre', ask=ask, answer=lambda nm: reply if nm == 'triage_S1r' else None, finished=lambda nm: True, log=quiet) is True
assert len(asked) == 3 and closure.triage_step(run, CFG, 'S1', 'pre', **waiting) is True, 'done is done'
got = {x['id']: x for x in closure.items(run, 'S1')}
assert got['close:S1:t1']['state'] == 'left' and got['close:S1:t1']['by'] == 'triage_S1r' and 'could not tell' in got['close:S1:t1']['why']
assert got['close:S1:t2']['state'] == 'note' and got['close:S1:t2']['note'].startswith('The glove stops short') and got['close:S1:t2']['by'] == 'triage_S1r'
assert got['close:S1:t3']['state'] == 'dismissed' and got['close:S1:t3']['why'] == VERDICT['F3'][1] and got['targets:S1:10']['state'] == 'note'
assert closure.open_items(run) == []
notes = closure.notes_text(run, 'S1')
assert notes.count('\n- ') == 3 and 'The glove stops short' in notes and '(frames 112 to 114)' in notes and '(frames 200 to 260)' in notes and 'needle' not in notes
assert 'hand on the lever' not in notes, 'what the judges of every family rejected is in the look\'s own part of the review, not twice'
assert not [w for w in ('judge', '6 of 6', 'triage') if w in notes.split('\n\n', 2)[2]], notes
print('long take: 8 findings of 12 named things; 2 notes by rule, 6 to one seat (asked again once): 3 notes, 2 dismissed, 1 left', flush=True)


def fresh(name, cfg, ids=('close:S1:t3', 'targets:S1:10'), back=0):
    """A run with two open findings whose seat has been asked `back` seconds ago."""
    r = tmp / name
    r.mkdir()
    closure.add(r, 'close', 'S1', 't3', 'gauge needle: touches (3 of 6 judges)', version='S1a', frames=[1, 20], looked_at=1, what='gauge needle', kind='contact')
    closure.add(r, 'targets', 'S1', '10', 'RIG_lamp (direct) is not visible where and when the contract says', version='S1a', part='RIG_lamp', mode='direct')
    s = closure.triage_begin(r, cfg, 'S1', 'pre', 'S1a', elected, ask=ask, log=quiet)
    if back:
        (r / 'closure/S1/pre.json').write_text(json.dumps(dict(s, at=s['at'] - back)))
    return r


# "report": the seat is asked, a fault is written down and goes nowhere
r = fresh('report', dict(CFG, closure='report'))
two = dict(items=[dict(id='F1', verdict='fault', note='The needle floats.'), dict(id='F2', verdict='no fault', note='It is behind glass on purpose.')])
assert closure.triage_step(r, dict(CFG, closure='report'), 'S1', 'pre', ask=ask, answer=lambda nm: two, finished=lambda nm: True, log=quiet)
got = {x['id']: x for x in closure.items(r)}
assert got['close:S1:t3']['state'] == 'left' and got['close:S1:t3']['note'] == 'The needle floats.' and '"report"' in got['close:S1:t3']['why']
assert got['targets:S1:10']['state'] == 'dismissed' and closure.notes_text(r, 'S1') == ''
# a seat that never answers: asked twice, then its findings stand with the reason
r = fresh('silent', CFG)
n0 = len(asked)
for _ in range(3):
    closure.triage_step(r, CFG, 'S1', 'pre', ask=ask, answer=lambda nm: None, finished=lambda nm: True, log=quiet)
assert len(asked) == n0 + 1 and all(x['state'] == 'left' and x['by'] == 'closure' and 'asked twice' in x['why'] for x in closure.items(r)), closure.items(r)
# a seat that is still out when the time is up: its findings stand; its answer is taken in when it comes
r = fresh('slow', CFG, back=2 * 8 * 60 + 61)
closure.triage_wait(r, CFG, ['S1'], 'pre', sleep=no_sleep, ask=ask, answer=lambda nm: None, finished=lambda nm: False, log=quiet)
assert all(x['state'] == 'left' and 'did not answer within its time' in x['why'] for x in closure.items(r)) and rd(r / 'closure/S1/pre.json')['open'] is True
closure.late_answers(r, CFG, answer=lambda nm: two if nm == 'triage_S1' else None, log=quiet)
got = {x['id']: x for x in closure.items(r)}
assert got['targets:S1:10']['state'] == 'dismissed' and got['targets:S1:10']['by'] == 'triage_S1' and got['close:S1:t3']['state'] == 'left'
assert 'answered after its time' in got['close:S1:t3']['why'] and got['close:S1:t3']['note'] == 'The needle floats.' and rd(r / 'closure/S1/pre.json')['open'] is False
assert got['close:S1:t3']['history'][0]['by'] == 'closure', 'what stood before is kept'
r = fresh('wait', CFG, back=5)
try:
    closure.triage_wait(r, CFG, ['S1'], 'pre', sleep=no_sleep, ask=ask, answer=lambda nm: None, finished=lambda nm: False, log=quiet)
    raise SystemExit('did not wait for a seat that has time left')
except AssertionError:
    pass


# no prepared home to spare for an advisory seat: nobody is asked, the findings stand with the reason
def no_home(*a, **k):
    raise lib.NoHome('3 prepared homes left in pool med, kept for the seats that count')


r = tmp / 'nohome'
r.mkdir()
closure.add(r, 'motion', 'S1', 'low', 'little visible motion')
st = closure.triage_begin(r, dict(CFG, fable=False), 'S1', 'pre', 'S1a', elected, ask=no_home, log=quiet)
assert st['stage'] == 'done' and closure.items(r)[0]['state'] == 'left' and 'was not asked' in closure.items(r)[0]['why'] and 'NoHome' in closure.items(r)[0]['why']
assert closure.seat_model(dict(fable=False)) == 'codex' and closure.seat_model(dict(fable=True, closure_seat='codex')) == 'codex'
# more findings with pictures than a seat is sent: the first twelve keep theirs, the others are asked about in words
r = tmp / 'manypics'
r.mkdir()
for i in range(15):
    closure.add(r, 'qc', 'S1', 'k%02d' % i, 'finding %d' % i, pictures=[str(elected / 'check' / 'strip.png')])
n0 = len(asked)
closure.triage_begin(r, CFG, 'S1', 'pre', 'S1a', elected, ask=ask, log=quiet)
assert len(asked[n0][2]) == 2 + closure.MAX_PICTURES and len(re.findall(r'^F\d+', asked[n0][1], re.M)) == 15 and 'F12 (F12.png)' in asked[n0][1] and 'F13.' in asked[n0][1]
# a long take with a reel: a finding about frames gets the reel's frame nearest to them
reel = lock('S1reel')
(reel / 'check' / 'reel').mkdir()
for f in (1, 97, 193, 225, 960):
    (reel / 'check' / 'reel' / ('f%04d.jpg' % f)).write_bytes(b'jpeg')
(reel / 'check' / 'reel.json').write_text(json.dumps(dict(frames=[1, 97, 193, 225, 960], every=96)))
assert closure.reel_picture(reel, [200, 260])[1] == 225 and closure.reel_picture(reel, None) is None and closure.reel_picture(elected, [200, 260]) is None
pics, ids, text = closure.evidence_of([closure.items(run, 'S1', source='targets')[0], got['close:S1:t3']], reel)
assert [n for _, n in pics] == ['SHOT.png', 'MID.jpg', 'F1.jpg'] and 'F1.jpg is frame 225 of the shot' in text, text
print('the seat: "report" hands nothing on; silent, slow and unasked seats leave their findings with the reason; a late answer is taken in', flush=True)

# ---------------------------------------------------------------- 5. the fix version is looked at
fix = lock('S1fix')
probe('S1fix', unseen=set(), gone={9})
# in the fix: the lever is cured; the wheel and the glove are rejected as before (the glove still out of its frames); the buckle
# that passed is now rejected by a family; the second hand is gone from its frame; the lamp is seen
FIXED = {0: (0, 0), 6: (0, 3)}
look(fix, dict(S1fix=FIXED))
worse = closure.compare_looks(run, 'S1', 'S1a', 'S1fix')
# The buckle was judged at frame 480, outside its 300..310 window. It cannot veto this fix.
assert worse == ['second hand is no longer in the frames it was looked at in'], worse
assert closure.compare_looks(run, 'S1', 'S1a', 'S1fix', drop=4) == worse and closure.compare_looks(run, 'S1', 'S1fix', 'S1a') == [
    'hand on the lever passes 0 of 6 judges, before it passed 6 of 6', 'RIG_lamp (direct) was visible where the plan says and no longer is']
probe('S1lost', unseen={11})
lost = lock('S1lost')
look(lost, dict(S1lost={}))
assert closure.compare_looks(run, 'S1', 'S1a', 'S1lost') == ['RIG_dial (direct) was visible where the plan says and no longer is']
pilots.choose(run, 'S1', 'S1fix')
before = closure.items(run, 'S1')
closure.follow(run, 'S1', 'S1fix')
got = {x['id']: x for x in closure.items(run, 'S1')}
assert got['close:S1:t0']['state'] == 'note' and got['close:S1:t0']['after'] == 'cured' and got['close:S1:t0']['after_version'] == 'S1fix'
assert got['close:S1:t7']['after'] == 'still' and got['close:S1:t7']['after_level'] == 'address' and got['close:S1:t7']['after_passes'] == [1, 5]
assert got['close:S1:t2']['after'] == 'unverified' and 'frame 1, outside the frames 112 to 114' in got['close:S1:t2']['after_why']
assert got['targets:S1:10']['after'] == 'cured' and got['close:S1:t3']['state'] == 'dismissed' and got['close:S1:t3']['after'] == 'still'
assert got['close:S1:t6']['state'] == 'open' and got['close:S1:t6']['version'] == 'S1fix', 'what the fix made worse is a finding of its own'
assert all(got[x['id']]['state'] == x['state'] for x in before), 'nothing that was settled is opened again'
assert closure.tally(run)['notes'] == dict(cured=2, still=1, unverified=2, unchecked=0), closure.tally(run)['notes']      # the glove and the face: looked at outside their frames
snap = (run / 'findings.json').read_bytes()
closure.follow(run, 'S1', 'S1fix')
assert (run / 'findings.json').read_bytes() == snap
print('the fix version: worse elements are named; beside each note stands what the look at the fix found (cured, still, not verified)', flush=True)

# ---------------------------------------------------------------- 6. the facts card: what needs no judge
cr = tmp / 'card'
(cr / 'stage').mkdir(parents=True)
(cr / 'stage' / '4-shots.json').write_text(json.dumps(dict(shots=dict(S1=dict(winner='S1b', candidates=[
    dict(name='S1a', valid=True), dict(name='S1b', valid=True), dict(name='S1c', valid=True)]), S2=dict(winner='S2a', candidates=[
        dict(name='S2a', valid=True), dict(name='S2b', valid=False), dict(name='S2c', valid=True)])))))
pd = pilots.load(cr)
for key, shadow in (('S1_01', 'second'), ('S1_02', 'second'), ('S1_12', 'second'), ('S2', 'second')):
    pd['card'][key] = dict(shot=key[:2], text='- this shot, light: one lamp from the left', changed=['better_frame'],
                           fields=dict(better_frame=dict(binding='first', shadow=shadow, n=[3, 3])))
    pilots.flag(pd, 'card', key[:2], 'vote' + key[2:], 'with the facts card the majority differs on: better_frame (first without, second with)')
pilots.save(cr, pd)
closure.take_in(cr)
assert sorted(x['id'] for x in closure.open_items(cr)) == ['card:S1:vote_01', 'card:S1:vote_02', 'card:S1:vote_12', 'card:S2:vote']
assert closure.items(cr, 'S1')[0]['fact'] == '- this shot, light: one lamp from the left'
closure.rules(cr)
got = {x['id']: x for x in closure.items(cr)}
assert got['card:S1:vote_01']['state'] == 'dismissed' and 'lean to the version that was elected (S1b)' in got['card:S1:vote_01']['why']       # a against b: the facts speak for b
assert got['card:S1:vote_02']['state'] == 'dismissed' and 'S1a and S1c' in got['card:S1:vote_02']['why'] and got['card:S1:vote_02']['by'] == 'rule'
assert got['card:S1:vote_12']['state'] == 'open', 'b against c, and the facts speak for c, which lost: a seat looks at it'
assert got['card:S2:vote']['state'] == 'open', 'the two usable versions of S2 are a and c; the facts speak for c, which lost'
n0 = len(asked)
closure.triage_begin(cr, CFG, 'S1', 'pre', 'S1b', elected, ask=ask, log=quiet)
assert 'one lamp from the left' in asked[n0][1] and 'does it contradict one of these facts' in asked[n0][1]
print('facts card: a flag about two versions that lost, or one whose facts speak for the elected version, is dismissed without a judge', flush=True)

# ---------------------------------------------------------------- 7. the end of a scene, and what arrives after it
assert closure.late(run, CFG) is None, 'a scene that has not ended is left alone'
pd = pilots.load(run)
pilots.flag(pd, 'motion', 'S1', 'low', 'little visible motion: a median of 0.2 % of the picture changes between neighbouring frames (floor 1.0 %)')
pilots.save(run, pd)
closure.add(run, 'filmqc', 'S7', 'cut', 'a jump at the cut')
n0 = len(asked)
end = dict(items=[dict(id='F1', verdict='fault', note='The buckle hangs open.'), dict(id='F2', verdict='no fault', note='A still moment by intent.')])
out = closure.close_scene(run, CFG, dict(S1=str(fix)), 'A machine room at night.', sleep=no_sleep, ask=ask, answer=lambda nm: end, finished=lambda nm: True, log=quiet)
assert len(asked) == n0 + 1 and asked[n0][0] == 'triage_S1_end' and 'strap buckle' in asked[n0][1] and 'little visible motion' in asked[n0][1]
got = {x['id']: x for x in closure.items(run)}
assert closure.open_items(run) == [] and out['tally']['open'] == 0
assert got['close:S1:t6']['state'] == 'left' and 'after the last author session' in got['close:S1:t6']['why'] and got['close:S1:t6']['note'] == 'The buckle hangs open.'
assert got['motion:S1:low']['state'] == 'dismissed' and got['motion:S1:low']['by'] == 'triage_S1_end'
assert got['filmqc:S7:cut']['state'] == 'left' and 'no delivered shot' in got['filmqc:S7:cut']['why']
assert {x['id'] for x in out['left'] if x['id'].split(':')[0] != 'unverified'} == {'close:S1:t1', 'close:S1:t6', 'filmqc:S7:cut'} and out['left'][0]['frames'] == [95, 97], out['left']
# what the look at the delivered version could not say is told, not passed over: each such element stands as not verified, with the reason
unv = {x['id']: x for x in closure.items(run, source='unverified')}
assert unv and all(x['state'] == 'left' and x['by'] == 'closure' and x['version'] == 'S1fix' and x['why'] for x in unv.values()), unv
assert all(('outside the frames' in x['why']) or ('no judge answered' in x['why']) or ('could be cut' in x['why']) or ('did not measure' in x['why']) for x in unv.values()), unv
print('not verified in the delivered version:', {k: v['why'][:70] for k, v in sorted(unv.items())}, flush=True)
assert rd(run / 'findings.json')['scene']['tally'] == out['tally'] and out['spent']['author_sessions'] == [] and out['bounds']['closure_rounds'] == 1
# the scene's last step again (a restart after it): nobody is asked again and nothing changes but the time it was made
snap = {x['id']: (x['state'], x['at']) for x in closure.items(run)}
closure.close_scene(run, CFG, dict(S1=str(fix)), sleep=no_sleep, ask=no_home, answer=lambda nm: end, finished=lambda nm: True, log=quiet)
assert {x['id']: (x['state'], x['at']) for x in closure.items(run)} == snap and len(asked) == n0 + 1
# after the scene: a late judge of the look and a new flag. They settle, nothing is opened
pd = pilots.load(run)
pilots.flag(pd, 'motion', 'S1', 'late', 'a measure that came after the scene')
pilots.save(run, pd)
found = closure.late(run, CFG, answer=lambda nm: None, log=quiet)
got = {x['id']: x for x in closure.items(run)}
assert found['tally']['open'] == 0 and got['motion:S1:late']['state'] == 'left' and 'after the scene had ended' in got['motion:S1:late']['why']
assert all(got[k][0 if False else 'state'] == v[0] for k, v in snap.items()), 'what was settled stays settled'
print('the end: one seat for what came after the fix stage, nothing open; a restart asks nobody; a late arrival settles and opens nothing', flush=True)

# ---------------------------------------------------------------- 8. the hooks with `closure` off or out of sessions, and the report
logged = []
ns = lambda r, **cfg: dict(CFG=dict(dict(fix_min=10), **cfg), RUN=str(r), SCENE_LINE='A room.', log=lambda *a: logged.append(' '.join(map(str, a))))
off = tmp / 'off'
off.mkdir()
h = closure.Closure(ns(off))
assert h.mode() == 'off' and h.triage([dict(id='S1')], dict(S1=dict(dir=str(elected)))) is None and h.review('S1', 'text', False) == ('text', False) and h.look('S1', 'text', True) == ('text', True)
assert h.second([('S1', dict(dir=str(elected)), dict(dir=str(fix)))]) == {} and h.rounds(dict(shots={}), [], {}) == {} and h.end(dict(shots=dict(S1=dict(dir=str(fix))))) is None
assert list(off.iterdir()) == [] and not logged, 'off: no file and no line'
own = tmp / 'own'
own.mkdir()
h = closure.Closure(ns(own, closure='act', closure_sessions=1))
for sid in ('S1', 'S2'):
    closure.add(own, 'targets', sid, '0', 'a thing is not visible')
    closure.settle(own, 'targets:%s:0' % sid, 'note', 'triage_' + sid, 'a viewer would see a fault', note='The thing is hidden behind the door.')
    closure.notes_file(own, sid).parent.mkdir(parents=True)
    closure.notes_file(own, sid).write_text(closure.notes_text(own, sid))
text, found = h.review('S1', 'the review\n', False)
assert found is True and text.startswith('the review\n\n## Findings of the checks that a reviewer confirmed') and 'hidden behind the door' in text
assert rd(own / 'closure/spent.json') == dict(sessions=['S1fix']) and h.review('S1', 'the review\n', False) == (text, True), 'the same after a restart'
assert h.review('S2', 'the review\n', False) == ('the review\n', False), 'no author session left: the review is as it was'
got = closure.items(own, 'S2')[0]
assert got['state'] == 'left' and 'closure_sessions' in got['why'] and closure.items(own, 'S1')[0]['state'] == 'note'
assert h.review('S2', 'the review\n', True)[1] is True and rd(own / 'closure/spent.json') == dict(sessions=['S1fix']), 'decided once'
h2 = closure.Closure(ns(own, closure='act'))
assert h2.review('S3', 'the review\n', True) == ('the review\n', True), 'a shot without notes'
# the report of a scene, and of a film that gathers its scenes
rep = closure.report(run)
assert rep['tally']['items'] == len(closure.items(run)) and rep['ended'] is True and len(rep['left']) == rep['tally']['left'] and closure.report(off) is None
film = tmp / 'film'
film.mkdir()
(film / 'config.json').write_text(json.dumps(dict(scene_runs=['take', 'own', 'off'])))
frep = closure.report(film)
assert sorted(frep['scenes']) == ['own', 'take'] and frep['tally']['items'] == rep['tally']['items'] + 2 and frep['tally']['left'] == rep['tally']['left'] + 1
assert {x['scene'] for x in frep['left']} == {'take', 'own'} and all(x.get('shot') for x in frep['left'])
lines = closure.report_lines(frep)
assert lines[0].startswith('findings of the report-only checks: %d (' % frep['tally']['items']) and any('take S1 frames 95 to 97' in ln for ln in lines), lines[:4]
p = subprocess.run([sys.executable, '-B', str(tree / 'report.py'), str(run), '--out', str(tmp / 'report.json')], capture_output=True, text=True)
assert p.returncode == 0 and 'findings of the report-only checks' in p.stdout and rd(tmp / 'report.json')['findings']['tally']['open'] == 0, p.stdout[-600:] + p.stderr[-600:]
p = subprocess.run([sys.executable, '-B', str(tree / 'report.py'), str(off), '--out', str(tmp / 'report_off.json')], capture_output=True, text=True)
assert p.returncode == 0 and 'findings' not in p.stdout and 'findings' not in rd(tmp / 'report_off.json'), p.stdout[-600:] + p.stderr[-600:]
print('hooks: off writes nothing; a shot without other findings gets its fix session within closure_sessions; the report of a scene and of a film')
