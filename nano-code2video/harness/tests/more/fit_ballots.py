# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""No new judges for a decision that is closed. The candidates of a shot are looked at closely while they are
compared (pilots.py); a candidate whose probe comes in after the election has lost before its judges were asked.
The collection at the end of the scene (pilots.finish) and the poll after the election count what was asked and
start nobody for such a version; what it asked for while the election was open is still taken in; the version the
shot went on with is asked as before; and a version that becomes the shot's after all is looked at then.
The subject is a potter at the wheel; judges and probes are fakes."""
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
import draw      # noqa: E402

lib.FF = str(Path.home() / 'bin' / 'ffmpeg')
tmp = Path(tempfile.mkdtemp())
lib.C.S, lib.C.Q = tmp / 's', tmp / 'q'
quiet = lambda *a: None
shot = dict(id='S1', frames=48, targets=[dict(part='WHEEL_Hand', risk='hand', what='the left hand on the clay'),
                                         dict(part='SHELF_Bowl', mode='direct')])
regions = [dict(id='WHEEL', title='The wheel, the clay and the hands'), dict(id='SHELF', title='The shelf of bowls')]
cfg = dict(fable=True, pilot_close_judges=2, pilot_close_wait_min=0)
PER = 4                                             # judges of one look: one element, two families, two judges each


def lock(run, name):
    """A locked version: its proof frames, its strip and a scene file (so that the look starts a probe)."""
    out = run / 's' / ('lock_' + name) / 'work' / 'out'
    (out / 'check').mkdir(parents=True)
    cv = draw.Canvas(640, 360, (40, 40, 40))
    cv.rect(320, 180, 480, 270, (200, 150, 120))
    for f in (1, 24, 48):
        cv.save(str(out / 'check' / ('proof_f%03d.png' % f)))
    cv.save(str(out / 'check' / 'strip.png'))
    cv.save(str(out / 'check' / 'crop_s.png'))        # the lock's crop of the subject: what a look without a probe result is judged on
    (out / 'check' / 'check.json').write_text(json.dumps(dict(blend_sha256=name)))
    (out / 'scene_s1.blend').write_bytes(b'x')
    return out


def probe_in(tag):
    """The probe of a version has ended: where the hand is, and that the bowl is seen."""
    d = lib.C.S / ('pilot_probe_' + tag) / 'work' / 'out' / 'probe'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'probe.json').write_text(json.dumps(dict(
        elements=dict(t0=dict(status='measured', frame=24, share=.08, box=[.5, .5, .75, .75])),
        targets={'1': dict(status='measured', seen=True, samples=[dict(frame=24, share=.02, seen=True)], threshold=dict(share=.001))})))
    ended.add('pilot_probe_' + tag)


def answer(nm):
    """Every judge who was asked and has ended passes the hand."""
    if nm not in ended:
        return None
    return dict(accept='pass', reason='none', checks=[dict(id=i['id'], verdict='pass', note='none') for i in pilots.cards()['hand']['items']])


def scene(name, versions):
    """A scene whose shot has these candidates, each with its look begun while the election is open."""
    run = tmp / name
    outs = {v: lock(run, v) for v in versions}
    for v, out in outs.items():
        st = pilots.close_begin(run, 'S1', out, shot, regions, cfg, task=task, log=quiet, chosen_version=False)
        assert st['tag'] == v and st['stage'] == 'probing', st
    return run, outs


def state(run, tag):
    return json.loads((run / 'pilots' / 'S1' / tag / 'state.json').read_text())


def step(fn, run, *a, **kw):
    return fn(run, *a, ask=note, answer=answer, finished=lambda nm: nm in ended, log=lambda *x: said.append(' '.join(map(str, x))), **kw)


tasks, seen, ended, said = [], [], set(), []
task = lambda name, files, cmd, **kw: tasks.append(name)
note = lambda nm, prompt, pics, schema, minutes=6, model='codex': seen.append(nm)

# ---- 1. the election ends while the probes of two candidates still run: at the end of the scene nobody is asked about them
run, outs = scene('late', ('S1a', 'S1b', 'S1c'))
assert sorted(tasks) == ['pilot_probe_S1a', 'pilot_probe_S1b', 'pilot_probe_S1c']
probe_in('S1a')                                     # one probe is in while the vote is waited for: its judges are asked, as before
assert step(pilots.close_poll, run, cfg) == 3 and len(seen) == PER and all(n.startswith('close_S1a_') for n in seen), seen
pilots.close_begin(run, 'S1', outs['S1b'], shot, regions, cfg, task=task, log=quiet)       # the election: the shot goes on with S1b
assert pilots.chosen(run, 'S1') == 'S1b'
ended.update(seen)                                  # the judges of S1a answer after the election
probe_in('S1c')                                     # ... and the probe of S1c ends after it
out = step(pilots.finish, run, dict(cfg, pilot_motion='off'))
assert 'error' not in out, out
late = [n for n in seen if not n.startswith('close_S1a_')]
lost = [n for n in late if not n.startswith('close_S1b_')]
assert not lost, 'the collection at the end opened judges on a version that lost: %s' % lost
d = pilots.load(run)
assert d['looks']['S1a']['close']['t0']['status'] == 'examined', 'what a candidate asked for while the election was open is counted'
assert state(run, 'S1a')['stage'] == 'done' and 'closed' not in state(run, 'S1a')
st = state(run, 'S1c')                              # its probe is in: the named target is on record, the hand went to no judge
assert st['stage'] == 'asking' and 'S1 went on with S1b' in st['closed'] and st['probe_result'], st
assert d['looks']['S1c']['targets']['1']['seen'] is True and 'close' not in d['looks']['S1c'], d['looks']['S1c']
assert sum('went on with S1b before judges were asked about S1c' in x for x in said) == 1, said
# the version the shot went on with is counted as it was: its probe is not in, so it is judged on the lock's own crop
assert len(late) == PER and state(run, 'S1b')['stage'] == 'done' and state(run, 'S1b')['open'] == PER, (late, state(run, 'S1b'))
assert d['close']['S1']['t0']['status'] == 'not examined' and d['close_election'] == {}, 'a look nobody answered is no pass, and compares with nothing'
# a second collection (python3 pilots.py RUN) asks nobody either, and says nothing twice
n, lines = len(seen), len(said)
ended.update(late)
step(pilots.finish, run, dict(cfg, pilot_motion='off'))
assert len(seen) == n and len(said) == lines, (seen[n:], said[lines:])
d = pilots.load(run)
assert d['close']['S1']['t0']['status'] == 'examined' and d['close_election']['S1'] == dict(elected='S1b', worst=dict(S1a='none', S1b='none'), milder=[])

# ---- 2. the same between the election and the end: the poll after the vote moves the open looks on and asks no loser
run, outs = scene('poll', ('S1a', 'S1b'))
seen.clear(), said.clear(), ended.clear()
assert step(pilots.close_poll, run, cfg) == 2 and not seen
pilots.close_begin(run, 'S1', outs['S1a'], shot, regions, cfg, task=task, log=quiet)
assert step(pilots.close_poll, run, cfg) == 1 and not seen, 'the winner waits for its probe; the loser is not waited for'
assert state(run, 'S1b')['stage'] == 'probing' and state(run, 'S1b')['closed'], 'a probe that still runs is left alone'
probe_in('S1a'), probe_in('S1b')
assert step(pilots.close_poll, run, cfg) == 1 and len(seen) == PER and all(n.startswith('close_S1a_') for n in seen), seen
assert state(run, 'S1a')['stage'] == 'asked' and state(run, 'S1b')['stage'] == 'asking', 'a probe that came in since is kept with the look that was left'

# ---- 3. the shot comes back to a version that had lost (a fix that is not kept, an election made again): it is looked at then
pilots.choose(run, 'S1', 'S1b')
n = len(seen)
assert step(pilots.close_step, run, 'S1', cfg, tag='S1b') == 'asked'
assert len(seen) == n + PER and all(x.startswith('close_S1b_') for x in seen[n:]) and 'closed' not in state(run, 'S1b'), seen[n:]
ended.update(seen)
assert step(pilots.close_step, run, 'S1', cfg, tag='S1b') == 'done'
assert pilots.load(run)['close']['S1']['t0']['status'] == 'examined' and pilots.load(run)['close']['S1']['t0']['frame'] == 24
# and the look at the other version, whose judges were asked while it was the shot's, is collected at the end
step(pilots.finish, run, dict(cfg, pilot_motion='off'))
d = pilots.load(run)
assert len(seen) == n + PER and d['looks']['S1a']['close']['t0']['status'] == 'examined' and d['close_election']['S1']['elected'] == 'S1b', d['close_election']

# ---- 4. a scene with one version, or before any election, is as it was: final counts what is in and asks the rest
run, outs = scene('alone', ('S1a',))
seen.clear(), ended.clear()
assert pilots.went_on(run, 'S1', 'S1a') is None
assert step(pilots.close_step, run, 'S1', cfg, tag='S1a', final=True) == 'done' and len(seen) == PER and state(run, 'S1a')['open'] == PER
# ---- 5. the version the shot goes on with has nothing to look at closely and a version that lost has: the election is
# on record all the same (close_begin), so that the look at the loser asks nobody when its probe ends after it
run, outs = scene('nolook', ('S1a',))
seen.clear(), ended.clear()
bare = dict(id='S1', frames=48)                     # as this version shows it, the shot has no element for a close look
assert pilots.close_begin(run, 'S1', lock(run, 'S1b'), bare, regions, cfg, task=task, log=quiet) is None
assert pilots.chosen(run, 'S1') == 'S1b', 'the shot went on with a version that has no look: that is the election all the same'
probe_in('S1a')
step(pilots.finish, run, dict(cfg, pilot_motion='off'))
assert not seen, 'the collection at the end opened judges on a version that lost to one without a look: %s' % seen
assert 'S1 went on with S1b' in state(run, 'S1a')['closed']
# a shot whose only version has no look records no choice, as before
run = tmp / 'single'
assert pilots.close_begin(run, 'S1', lock(run, 'S1a'), bare, regions, cfg, task=task, log=quiet) is None and pilots.chosen(run, 'S1') is None
print('ok')
