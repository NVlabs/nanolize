# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""closure.py, what its first tests leave out, on another made-up shot (a lamp room, one take of 720 frames, four
elements of four kinds): the look at a fix through the hook of the scheduler (Closure.second) when one judge of
six answers differently, when an element is seen outside its frames and when it is gone there; what the ledger
and the report say of what the look did not see, also of a delivered version that was never looked at; the notes of
a shot when the triage fails once and the stage is made again; the close look with pictures the probe rendered
inside each element's frames (pilot_close_render); and a later round of fixing on a long take, which gets the reel
as the first fix does. Judges are stand-ins; the looks are the real pilots.py on made-up pictures. No scheduler, no
Blender. (The reviewer's test of the first review round, on the tree as it is after both repairs.)"""
import json
import sys
import tempfile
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
tmp = Path(tempfile.mkdtemp(prefix='closure_more-'))
lib.C.S, lib.C.Q = tmp / 's', tmp / 'q'
rd = lambda p: json.loads(Path(p).read_text())
# The looks of this test are made by the test itself (look, below): the hook finds them made. What the hook checks of
# a saved look against its tasks (a changed question, tests/more/closure_edges.py) has no task here to check.
real_look, pilots.close_look, pilots.check_saved_look = pilots.close_look, lambda *a, **k: None, lambda *a, **k: None
N, PROOFS = 720, (1, 360, 720)
# what, the kind of its card, the frames the plan gives it
PLAN = [('thumb on the wick wheel', 'contact', [200, 260]), ('hand on the brass rail', 'hand', None),
        ('page of the logbook', 'text', [600, 700]), ('face in the lens', 'face', [350, 370])]
raw = dict(id='S1', frames=N, targets=[dict(part='LAMP_part%d' % i, risk=kind, what=what, **({'window': w} if w else {}))
                                       for i, (what, kind, w) in enumerate(PLAN)] + [dict(part='LAMP_flame', mode='direct', window=[10, 40], what='the flame')])
shot = pilots.extend(dict(shots=[raw]), dict(shots=[dict(id='S1', frames=N)]))['shots'][0]
assert len(shot['targets']) == 5, pilots.DROPPED
hand = tmp / 'hand'
hand.mkdir()
(hand / 'contracts.json').write_text(json.dumps(dict(shots=[shot])))
(hand / 'regions.json').write_text('[]')


def lock(name):
    out = tmp / 's' / ('lock_' + name) / 'work' / 'out'
    (out / 'check').mkdir(parents=True)
    cv = draw.Canvas(640, 360, (30, 30, 50))
    cv.rect(320, 180, 400, 200, (210, 180, 90))
    for f in PROOFS:
        cv.save(str(out / 'check' / ('proof_f%03d.png' % f)))
    cv.save(str(out / 'check' / 'strip.png'))
    (out / 'check' / 'mid_small.jpg').write_bytes((out / 'check' / 'strip.png').read_bytes())
    (out / 'check' / 'check.json').write_text(json.dumps(dict(blend_sha256=name)))
    (out / 'scene_s1.blend').write_bytes(b'x')
    return out


def nearest(w):
    inside = [f for f in PROOFS if w and w[0] <= f <= w[1]]
    return inside[0] if inside else min(PROOFS, key=lambda f: abs(f - (w[0] + w[1]) / 2)) if w else 360


def probe(tag, gone=(), rendered=None, at=None):
    """What kit/pilots/probe.py leaves for a version: each element on the proof frame nearest to its frames (`at`
    {element index: frame}: on another proof frame the lock has); with `rendered` {element index: frame}, on that
    frame with a picture of its own (config pilot_close_render)."""
    p = tmp / 's' / ('pilot_probe_' + tag) / 'work' / 'out' / 'probe'
    p.mkdir(parents=True)
    els = {}
    for i, (_, _, w) in enumerate(PLAN):
        els['t%d' % i] = dict(status='measured', frame=(at or {}).get(i, nearest(w)), share=0.0 if i in gone else .03, box=None if i in gone else [.4, .3, .6, .7])
        if rendered and i in rendered:
            cv = draw.Canvas(640, 360, (0, 0, 0))
            cv.rect(320, 180, 200, 200, (90, 200, 120))
            cv.save(str(p / ('look_t%d.png' % i)))
            els['t%d' % i].update(frame=rendered[i], picture='look_t%d.png' % i, rendered=[.33, .18, .67, .82])
    tg = {'4': dict(part='LAMP_flame', mode='direct', status='measured', seen=True, threshold=dict(share=.001), samples=[dict(frame=10, share=.02, seen=True)])}
    (p / 'probe.json').write_text(json.dumps(dict(elements=els, targets=tg, errors=[], frames=[1, N])))


def judges(said):
    """said {version: {element index: (codex judges that reject, claude judges that reject)}}; who is not named passes."""
    def answer(nm):
        _, tag, k, seat = nm.split('_')
        fam, j, i = seat.rstrip('0123456789'), int(seat[-1]), int(k[1:])
        bad = j < said.get(tag, {}).get(i, (0, 0))[0 if fam == 'codex' else 1]
        ids = [c['id'] for c in pilots.cards()[PLAN[i][1]]['items']]
        return dict(accept='fail' if bad else 'pass', reason='it is wrong' if bad else 'none',
                    checks=[dict(id=c, verdict='fail' if bad and c == ids[0] else 'pass', note='wrong here' if bad and c == ids[0] else 'none') for c in ids])
    return answer


def no_sleep(s):
    raise AssertionError('waited')


tasks, logged = [], []
task = lambda name, files, cmd, **kw: tasks.append((name, [(str(p), n) for p, n in files], cmd, kw))
CFG = dict(fable=True, closure='act', fix_min=10, pilot_close_wait_min=0, closure_wait_min=1e-9)       # no wait, and not 0: with 0 nothing is looked at


def look(run, out, said, cfg=CFG):
    return real_look(run, [(shot, out)], [], cfg, task=task, ask=lambda *a, **k: None, answer=judges(said), finished=lambda n: True,
                     sleep=no_sleep, log=lambda *a: None)


def hooks(run, **cfg):
    return closure.Closure(dict(CFG=dict(CFG, **cfg), RUN=str(run), HAND=str(hand), SCENE_LINE='A lamp room above the sea.', read_json=rd, code_task=task,
                                log=lambda *a: logged.append(' '.join(map(str, a)))))


# ---------------------------------------------------------------- 1. the look at a fix, through the scheduler's hook
run = tmp / 'second'
run.mkdir()
a, fix, bad = lock('S1a'), lock('S1fix'), lock('S1bad')
probe('S1a')
probe('S1fix', gone={2})
probe('S1bad')
look(run, a, {})
# In the fix one judge of six answers differently about the rail, which did not change; the thumb, looked at on frame 360
# and so outside the frames 200 to 260 the plan gives it, is rejected by all six; and the page, looked at on frame 720
# outside its frames 600 to 700, is not in that frame any more. None of the three says that the fix made the shot worse.
look(run, fix, dict(S1fix={1: (0, 1), 0: (3, 3)}))
d = pilots.load(run)
assert d['looks']['S1fix']['close']['t0']['frame'] == 360 and d['looks']['S1fix']['close']['t2']['status'] == 'not examined'
h = hooks(run)
assert h.second([('S1', dict(dir=str(a)), dict(dir=str(fix)))]) == {}, 'a fix that made nothing worse where it was looked at inside its frames is kept'
st = rd(run / 'closure/S1/second_S1fix.json')
assert st['worse'] == [] and len(st['unverified']) == 2 and 'thumb on the wick wheel passes 0 of 6 judges, before it passed 6 of 6' in st['unverified'][0], st
assert 'page of the logbook is no longer in the frames it was looked at in (seen outside frames 600 to 700' in st['unverified'][1], st
assert pilots.chosen(run, 'S1') == 'S1fix' and any('saw outside its frames, and did not count' in ln for ln in logged), logged
assert closure.compare_looks(run, 'S1', 'S1a', 'S1fix', drop=1) == ['hand on the brass rail passes 5 of 6 judges, before it passed 6 of 6']
assert closure.summary(run, {})['bounds']['closure_drop'] == 2
# the element that both looks saw inside its frames (the face, on frame 360) and that two judges more reject: not kept
look(run, bad, dict(S1bad={3: (1, 1)}))
got = h.second([('S1', dict(dir=str(fix)), dict(dir=str(bad)))])
assert got == dict(S1='rejected: the close look at the fix: face in the lens passes 4 of 6 judges, before it passed 6 of 6'), got
assert pilots.chosen(run, 'S1') == 'S1fix', 'the look at the version before is the shot\'s again'
# the same again (the stage is made again): the verdicts are read, nobody is asked
n = len(tasks)
assert h.second([('S1', dict(dir=str(a)), dict(dir=str(fix))), ('S1', dict(dir=str(fix)), dict(dir=str(bad)))]) == got and len(tasks) == n
print('the look at a fix: one judge of six, an element seen outside its frames and one gone there refuse nothing; two judges inside the frames do', flush=True)

# ---------------------------------------------------------------- 2. what the look did not see, also of a version nobody looked at
# The fix that was kept: the page was not in the frame the look had for it. The ledger says so, as an item that stands.
un = {x['id']: x for x in closure.items(run, source='unverified')}
assert sorted(un) == ['unverified:S1:close_t2'], sorted(un)
page = un['unverified:S1:close_t2']
assert (page['state'], page['by'], page['version'], page['frames']) == ('left', 'closure', 'S1fix', [600, 700]) and 'covers no pixel' in page['why'], page
assert sorted(closure.gaps(run, 'S1', 'S1a')) == ['unverified:S1:close_t0', 'unverified:S1:close_t2'], 'seen at another moment and passed there: not verified'
assert 'judged on frame 360, outside the frames 200 to 260' in closure.gaps(run, 'S1', 'S1a')['unverified:S1:close_t0']['why']
rep = tmp / 'report'
rep.mkdir()
probe('S1r')
first = lock('S1r')
look(rep, first, {})
kept = lock('S1rfix')           # `closure` "report": the fix that is delivered was never looked at
RCFG0 = dict(CFG, closure='report')
hooks(rep, closure='report').triage([dict(id='S1')], dict(S1=dict(dir=str(first))))       # the fix stage saw the elected version S1r
out = closure.close_scene(rep, RCFG0, dict(S1=str(kept)), sleep=no_sleep, ask=lambda *a, **k: None, answer=lambda nm: None,
                          finished=lambda nm: True, log=lambda *a: None)
un = {x['id']: x for x in out['left'] if x['id'].startswith('unverified:')}
assert sorted(un) == ['unverified:S1:close_t%d' % i for i in range(4)] + ['unverified:S1:targets_4'], sorted(un)
assert all(x['why'] == 'the look at version S1r judged it and the look at version S1rfix has no record of it' for x in un.values()), un
assert out['tally']['open'] == 0 and out['tally']['left'] == 5, out['tally']
lines = closure.report_lines(closure.report(rep))
assert sum('not verified in version S1rfix' in ln and 'has no record of it' in ln for ln in lines) == 5, lines
print('what the look did not see: an element that was not in its frame, one seen at another moment, and every element of a delivered '
      'version without a look are items that stand, in the ledger and in the report', flush=True)

# ---------------------------------------------------------------- 3. the triage fails once, and the stage is made again
once = tmp / 'once'
once.mkdir()
closure.add(once, 'targets', 'S1', '4', 'LAMP_flame (direct) is not visible where and when the contract says', version='S1a', frames=[10, 40], part='LAMP_flame', mode='direct')
asked = []
closure._asker = lambda ask=None: (lambda name, prompt, pics, schema, minutes=6, model='codex': asked.append(name))
wait = closure.triage_wait


def stalled(*a, **k):
    raise OSError('the file system did not answer')


h = hooks(once)
closure.triage_wait = stalled
h.triage([dict(id='S1')], dict(S1=dict(dir=str(a))))
closure.triage_wait = wait
assert asked == ['triage_S1'] and any('left out' in ln and 'did not answer' in ln for ln in logged), logged[-3:]
assert closure.notes_file(once, 'S1').is_file(), 'the notes of the shot are written also when the triage failed: its fix session gets this review for good'
first = h.review('S1', 'the review\n', False)
assert first == ('the review\n', False) and closure.items(once)[0]['state'] == 'open'
# the scheduler is started again; the seat has answered meanwhile. The fix session exists with the review it was given:
# the review must be the same again (another one stops the scene: "session inputs changed"), and the note is not lost
pilots.checked_ballot = lambda run, nm, *a: dict(items=[dict(id='F1', verdict='fault', note='The flame cannot be seen behind the frame of the lens.')]) if nm == 'triage_S1' else None
h.triage([dict(id='S1')], dict(S1=dict(dir=str(a))))
it = closure.items(once)[0]
assert h.review('S1', 'the review\n', False) == first and closure.notes_file(once, 'S1').read_text() == '', 'the review of a session that exists does not change'
assert it['state'] == 'left' and it['by'] == 'triage_S1' and 'reached no author' in it['why'] and it['note'].startswith('The flame cannot be seen'), it
assert asked == ['triage_S1'], 'nobody is asked twice'
print('a triage that failed once: the notes are fixed all the same, the review is the same after a restart, the late note stands as left', flush=True)

# ---------------------------------------------------------------- 4. pictures the probe rendered inside each element's frames
del tasks[:]
off = tmp / 'plain'
off.mkdir()
probe('S1p')
look(off, lock('S1p'), {})
name, files, cmd, kw = tasks[-1]
spec = rd(files[0][0])
assert name == 'pilot_probe_S1p' and sorted(spec) == ['elements', 'optical', 'proofs', 'targets', 'width'] and kw['minutes'] == 6, (sorted(spec), kw)
assert 'render' not in rd(off / 'pilots/S1/S1p/state.json'), 'without the key the probe is asked what it was asked before'
on = tmp / 'render'
on.mkdir()
probe('S1q', rendered={0: 230, 2: 650})
RCFG = dict(CFG, pilot_close_render=True, pilot_render_min=9)
look(on, lock('S1q'), dict(S1q={0: (3, 3)}), RCFG)
name2, files2, cmd2, kw2 = tasks[-1]
spec2 = rd(files2[0][0])
assert (spec2['render'], spec2['full'], spec2['render_s'], kw2['minutes']) == (True, [360], 540, 15) and cmd2 == cmd.replace('S1p', 'S1q'), (spec2, kw2)
assert {k: v for k, v in spec2.items() if k not in ('render', 'full', 'render_s')} == spec
recs = pilots.load(on)['looks']['S1q']['close']
assert recs['t0']['frame'] == 230 and recs['t2']['frame'] == 650 and recs['t1']['frame'] == 360 and all(r['status'] == 'examined' for r in recs.values()), recs
assert Path(recs['t0']['picture']).name == 'crop_t0.png' and Path(recs['t0']['picture']).read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'
found = closure.look_of(on, 'S1', 'S1q')
assert all(f['verified'] for f in found.values()) and found['close:S1:t0']['item']['looked_at'] == 230 and found['close:S1:t0']['item']['level'] == 'address'
closure.follow(on, 'S1', 'S1q')
closure.rules(on, 'S1', 'pre')
it = closure.items(on, 'S1')[0]
assert it['id'] == 'close:S1:t0' and it['state'] == 'note' and it['by'] == 'rule', 'seen inside its frames, the element every family rejects is acted on'
assert closure.gaps(on, 'S1', 'S1q') == {}, 'every element was seen inside its frames: nothing is left unverified'
# an element that is not in its frames: with the key the probe says so of a frame it looked for it in (inside them), and the rule for "gone" counts
probe('S1g', gone={0}, rendered={2: 650}, at={0: 230})
look(on, lock('S1g'), {}, RCFG)
assert closure.compare_looks(on, 'S1', 'S1q', 'S1g') == ['thumb on the wick wheel is no longer in the frames it was looked at in']
# without the key an element that is gone from a proof frame outside its frames says nothing; when the lock has a proof
# frame inside them (the probe's spec names its proof frames), it does
probe('S1n', gone={0})
look(off, lock('S1n'), {})
aside = []
assert closure.compare_looks(off, 'S1', 'S1p', 'S1n', unverified=aside) == [] and 'no longer in the frames' in aside[0] and 'frames 200 to 260' in aside[0], aside


def still(tag, **kw):
    """A version whose lock has one more proof frame, 230, inside the thumb's frames, and whose probe was told so."""
    out = lock(tag)
    (out / 'check' / 'proof_f230.png').write_bytes((out / 'check' / 'proof_f360.png').read_bytes())
    probe(tag, at={0: 230}, **kw)
    look(off, out, {})
    sp = off / 'pilots/S1' / tag / 'spec.json'
    assert rd(sp)['proofs'] == [1, 360, 720]
    sp.write_text(json.dumps(dict(rd(sp), proofs=[1, 230, 360, 720])))


still('S1s')
still('S1h', gone={0})
assert pilots.load(off)['looks']['S1s']['close']['t0']['frame'] == 230
assert closure.compare_looks(off, 'S1', 'S1s', 'S1h') == ['thumb on the wick wheel is no longer in the frames it was looked at in']
# a lock that has more frames at full size than its middle one (it names them in its check): the probe renders no place twice
more = lock('S1m')
(more / 'check' / 'check.json').write_text(json.dumps(dict(blend_sha256='S1m', take=dict(more=[230, 650]))))
probe('S1m')
look(tmp / 'render', more, {}, RCFG)
assert rd(tasks[-1][1][0][0])['full'] == [230, 360, 650] and rd(tasks[-1][1][0][0])['proofs'] == [1, 230, 360, 650, 720], rd(tasks[-1][1][0][0])
print('pilot_close_render: the judges get the picture the probe rendered inside the element\'s frames; all four elements are verified')

# ---------------------------------------------------------------- 5. a later round of fixing on a long take
# The fix stage gives the author of a long take the sheets of its reel, its vote the reel, and puts the reel among the
# dailies (take.py: proof_files, more_keys, daily). A later round is a fix stage of its own and must do the same.
rnd = tmp / 'round'
(rnd / 'reviews').mkdir(parents=True)
got = dict(files=[], keys=[], daily=[])


class Take:
    @staticmethod
    def proof_files(d):
        return [(Path(d) / 'check' / 'reel' / 'sheet.jpg', 'proof/reel_sheet.jpg')]

    @staticmethod
    def more_keys(first, second):
        return ['strip'] if first.get('reel') and second.get('reel') else []

    @staticmethod
    def daily(run, sid, d):
        got['daily'].append((sid, Path(d).parents[1].name))


def module_of(name, sid):
    p = tmp / 'mods' / name / 'shot_s1.py'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('# %s\n' % name)
    return [p]


def compare(tag, sid, pre, post, keys, role, schema):
    got['keys'].append(list(keys))
    return [('%s_%s_0' % (tag, sid), None, None, None, None, False)]


def ns_of(run, **more):
    locked = lambda name, sid: dict(valid=True, dir=str(tmp / 's' / ('lock_' + name) / 'work' / 'out'), check={}, reel=dict(every=4), proof='p', blend='b')
    return dict(CFG=dict(CFG, fix_keep=.5, judge_min=4), RUN=str(run), HAND=str(hand), SET=str(hand), SCENE_LINE='A lamp room above the sea.', read_json=rd,
                code_task=task, log=lambda *a: logged.append(' '.join(map(str, a))), locked=locked, scene=lambda: 'the scene\n', role=lambda name, **kw: 'the role\n',
                handle_of=lambda s: 0, lock_files=lambda sid, mods: [(p, 'out/' + p.name) for p in mods], shot_modules=module_of, prod=lambda name, d, minutes: None, wait=lambda names: {},
                author=lambda name, sid: True, lock=lambda name, sid, mods, size: None, new_failures=lambda a, b: [], compare=compare,
                judged=lambda seats, minutes=6: {s[0]: 'second' for s in seats}, fix_verdict=lambda votes: (True, 'accepted', (0, 3, 0)),
                daily=lambda tag, folder, *a: None, session=lambda name, text, what, files=(): got['files'].append([n for _, n in files]) or tmp, **more)


for with_take in (True, False):
    del got['files'][:], got['keys'][:], got['daily'][:]
    res = dict(shots=dict(S1=dict(version='S1fix', fixed=True)))
    h = closure.Closure(ns_of(rnd, **({'take': Take} if with_take else {})))
    h.again(2, [(dict(id='S1', frames=N, size='close'), dict(base='S1fix', name='S1fix2', text='# Review, round 2\n'))], res, dict(S1=dict(name='S1a')))
    assert res['shots']['S1']['version'] == 'S1fix2' and res['shots']['S1']['closure_rounds'][0]['votes'] == dict(before=0, after=3, tie=0), res
    assert ('proof/reel_sheet.jpg' in got['files'][0]) is with_take and 'REVIEW.md' in got['files'][0], got['files']
    assert got['keys'] == [['f1', 'f2', 'f3'] + (['strip'] if with_take else [])], got['keys']
    assert got['daily'] == ([('S1', 'lock_S1fix2')] if with_take else []), got['daily']
print('a later round on a long take: its author gets the sheets of the reel, its vote the reel, the reel is among the dailies; without take.py nothing is added')
