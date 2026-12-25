# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A lock that failed says what failed, on the records a real failure leaves. No Blender, no session: the node's
own code ends the tasks (agent.finish and agent.publish, as tests/core/01-evidence.py runs them), and the reel is the
kit's own program on a clock the test controls (_take_stub.py). The subject is a loom: one shot of 48 frames that
follows the shuttle, a long take from 24 frames on.

A node points a task's `work` at the folder of an attempt only when the task ended well. So what a failed lock said
lies in its attempt, and the diagnosis read `work`: three locks that ran out of their preview clock were reported as
"needs 2 successful authors, got []", and `take.py RUN --locks`, which repeats such locks alone, found none.

1. The reel of a lock does not fit its clock. Its record (q/done) names the attempt and carries the receipt of the
   step that stopped (step, limit, measured against allowed); `work` still shows the inputs; nothing is promoted.
   take.ran_out reads the receipt, the scene waits as a LockClock that names the lock and not the authors, and
   `--locks` finds the lock.
2. A lock that failed on the work, whose scene wrote a clock's sentence into the log: the record has no receipt, and
   the text of a log makes it no clock. The wait is the usual one, and its sentence now says that the author
   delivered and the lock failed, with the step that did not end (by what the attempt left), the lock's exit code,
   its last words and the log they stand in.
3. `timeout` ends a lock at its clock: the node's own receipt says so, and the short shot's wait offers the way to
   repeat that lock alone.
4. A record from before the receipt (no `failed_in`): the attempt is found by the task's list of its passes, and
   the sentence in its log is read as before.
5. A lock that ended well has no receipt and no word of a failure in its record.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixture import *  # noqa: E402,F401,F403
import c2vtree  # noqa: E402,F401

import take  # noqa: E402
from _take_stub import reel_in  # noqa: E402

lib.pace = lambda: None
s = module()
scene(s)
for d in (s.HAND, s.SET):                               # the loom: one long take, and a short shot beside it
    write(d / 'contracts.json', dict(shots=[dict(id='S1', frames=48, size='wide', intent='the shuttle crosses the warp'),
                                            dict(id='S2', frames=12, size='wide', intent='the cloth beam')],
                                     resolution=[256, 144], fps=24, take={'from': 24}))
assert take.plan(48, 'S1', s.HAND, s.CFG) and not take.plan(12, 'S2', s.HAND, s.CFG)

a = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}
argv = sys.argv
sys.argv = ['agent.py', str(run), '10']
exec(compile((c2vtree.find('agent.py', tree)).read_text().split('signal.signal(signal.SIGTERM')[0], str(c2vtree.find('agent.py', tree)), 'exec'), a)
sys.argv = argv
a['free'] = lambda *args: None


def node(name, rc, step=None, deadline=None):
    """What a node does with a code task, by its own code: the task is claimed, runs in a fresh copy of its inputs
    with its clock beside it, and its end is published. step(work): what the command did there. -> the attempt."""
    d = run / 's' / name
    todo = [p for p in (run / 'q/todo').iterdir() if p.name[2:] == name + '.json'][0]
    task = lib.read_json(todo)
    claim = run / 'q/run' / (name + '@' + a['ME'])
    os.rename(todo, claim)
    work = a['fresh_work'](d)
    (work / 'DEADLINE').write_text(str(int(deadline or task['deadline'])))
    (d / 'log').mkdir(exist_ok=True)
    with open(d / 'log' / 'passes.jsonl', 'a') as f:
        f.write(json.dumps(dict(t=time.time(), suffix='', work=work.name, previous=None, node=a['ME'])) + '\n')
    if step:
        step(work)
    a['finish'](name, dict(run=run, file=claim.name, work=work, task=task, gpus=[0], first=time.time() - 90, tries=0), rc, {})
    return work


def version(name, sid):
    """An author who delivered, and the lock of the version handed out."""
    mod = deliver(s, name, sid)
    record(s.S / name, kind='codex')
    return s.lock(name, sid, [mod], 'wide')


def waits(sid, names):
    try:
        s.require_authors(sid, [dict(name=n, valid=False, frames=48 if sid == 'S1' else 12) for n in names])
    except s.Refused as e:
        return e
    raise AssertionError('a shot without a locked version went on')


# ---------------------------------------------------------------- 1. the reel of a lock does not fit its clock
d1 = version('S1a', 'S1')
said = {}


def reel_short(work):                                   # thirteen pictures of 60 s each against a clock of ten minutes
    (work / 'out/build.log').write_text('BUILD saved\n')
    said['rc'], said['text'] = reel_in(take.reel, work, 60.0)


w1 = node('lock_S1a', 3, reel_short, deadline=600)
line = [x for x in said['text'].splitlines() if x.startswith('REEL ERROR')][-1]
assert said['rc'] == 3 and 'needs about 18 minutes and had 9.8' in line, said
done = lib.read_json(run / 'q/done/lock_S1a.json')
assert done['rc'] == 3 and 'generation' not in done and os.readlink(d1 / 'work') == 'inputs', 'a failed lock is not promoted: %s' % done
assert not (d1 / 'work/out/build.log').exists() and (w1 / 'out/build.log').exists()
why = take.ran_out(run, 'S1a')
assert why == line, 'a lock whose reel did not fit its clock is not known as one: ran_out says %r' % (why,)
assert done.get('failed_in') == w1.name and done.get('failure') == dict(step='reel', limit='clock', measured=18.0, allowed=9.8, unit='minutes', said=line), done
assert lib.read_json(d1 / 'log/exit.json')['failure'] == done['failure']
e = waits('S1', ['S1a'])
assert type(e).__name__ == 'LockClock' and 'the authors are not at fault' in str(e) and 'S1a: REEL ERROR' in str(e), (type(e).__name__, str(e))
assert 'min_shot_authors' not in ' '.join(s.ways_on(e)) and '--locks' in e.resume[0], e.resume
assert take.relock(run, dry=True) == ['S1a'], 'the step that repeats a lock alone does not find the lock that ran out of its clock'
print('1. the reel of a lock did not fit:', done['failure'], '|', str(e)[:200], flush=True)

# ---------------------------------------------------------------- 2. a failure of the work, and a log that speaks of a clock
d2 = version('S1b', 'S1')
w2 = node('lock_S1b', 1, lambda work: (work / 'out/build.log').write_text(
    'BUILD region_loom\nREEL ERROR: the reel does not fit its time: a line the scene printed itself\nError: the heddle frame has no warp to lift\n'))
done = lib.read_json(run / 'q/done/lock_S1b.json')
assert done['failed_in'] == w2.name and 'failure' not in done and os.readlink(d2 / 'work') == 'inputs', done
assert take.ran_out(run, 'S1b') is None, 'a sentence in a log made a failed build a clock'
e = waits('S1', ['S1b'])
assert type(e).__name__ == 'Refused' and 'needs 2 successful authors, got []' in str(e), str(e)
assert 'The author delivered and the lock failed for S1b: in its build, exit 1 after' in str(e) and 'the heddle frame has no warp to lift' in str(e), str(e)
assert 's/lock_S1b/%s/out/build.log' % w2.name in str(e) and '--locks' not in ' '.join(e.resume), (str(e), e.resume)
assert take.relock(run, dry=True) == ['S1a']
row = s.locked('S1b', 'S1')                             # the stage's own record of this version, and what its log line adds to it
assert not row['valid'] and row['why'] == 'lock task or proof verification failed', row
assert 'S1b: in its build, exit 1 after' in s.failure.locks(run, [row])[0] and s.failure.locks(run, [dict(row, valid=True)]) == ('', [])
print('2. a lock that failed on the work:', str(e)[:300], flush=True)

# ---------------------------------------------------------------- 3. `timeout` ends the lock of a short shot at its clock
d3 = version('S2a', 'S2')
node('lock_S2a', 124, lambda work: [(work / 'out' / n).write_text('BUILD saved\n') for n in ('build.log', 'scene_s2.blend')])      # the build had saved the file
done = lib.read_json(run / 'q/done/lock_S2a.json')
assert done['failure']['step'] == 'task' and done['failure']['limit'] == 'clock' and done['failure']['allowed'] == lib.read_json(run / 'tasks/lock_S2a.json')['minutes'], done
assert 'stopped at the end of its clock of %g minutes, before its check had ended' % done['failure']['allowed'] in take.ran_out(run, 'S2a')
e = waits('S2', ['S2a'])
assert 'The author delivered and the lock failed for S2a: in its check, exit 124' in str(e) and 'take.py' in e.resume[0] and '--locks' in e.resume[0] and '"lock_min"' in e.resume[0], (str(e), e.resume)
assert 'min_shot_authors' in e.resume[1], e.resume
assert take.relock(run, dry=True) == ['S1a', 'S2a']
print('3. a lock that `timeout` ended:', e.resume[0][:160], flush=True)

# ---------------------------------------------------------------- 4. a record from before the receipt
old = lib.read_json(run / 'q/done/lock_S1a.json')
write(run / 'q/done/lock_S1a.json', {k: v for k, v in old.items() if k not in ('failed_in', 'failure')})
assert take.ran_out(run, 'S1a') == line and take.relock(run, dry=True) == ['S1a', 'S2a']
(w1 / 'out/build.log').write_text('BUILD saved\nError: the shot has no camera\n')
assert take.ran_out(run, 'S1a') is None
write(run / 'q/done/lock_S1a.json', old)
assert take.ran_out(run, 'S1a') == line                  # with the receipt the log is not asked

# ---------------------------------------------------------------- 5. a lock that ended well
d5 = version('S2b', 'S2')
w5 = node('lock_S2b', 0, lambda work: (work / 'out/failed.json').write_text(json.dumps(done['failure'])))
done = lib.read_json(run / 'q/done/lock_S2b.json')
assert done['rc'] == 0 and done['generation'] == w5.name == os.readlink(d5 / 'work') and 'failure' not in done and 'failed_in' not in done, done
assert take.ran_out(run, 'S2b') is None

# the receipt is taken by one rule on both sides: words, numbers, one bounded line; anything else is no receipt
receipt = take.failure.receipt
assert receipt.clean(dict(step='reel', limit='clock', measured='many', allowed=float('inf'), said='a\nb' * 900)) == dict(
    step='reel', limit='clock', measured=None, allowed=None, unit='', said=('a b' * 900)[:600])
for bad in (None, [], dict(step='reel'), dict(step='Reel!', limit='clock'), dict(step='reel', limit=3)):
    assert receipt.clean(bad) is None, bad
(w5 / 'out/failed.json').write_text('x' * 5000)
assert receipt.read(w5 / 'out') is None
# whatever a scene leaves under that name, the node writes the record of the task's end
for text in ('{"step": "reel", "limit": "clock", "measured": 1%s}' % ('0' * 400), '[' * 3000, '\xff\xfe', '{"step": "reel", "limit": "clock", "allowed": NaN}'):
    (w5 / 'out/failed.json').write_bytes(text.encode('latin-1'))
    got = take.failure.record(w5, 3, dict(minutes=16))
    assert got['failed_in'] == w5.name and (got.get('failure') or {}).get('measured') is None and (got.get('failure') or {}).get('allowed') is None, got
(w5 / 'out/failed.json').unlink()
(w5 / 'out/failed.json').mkdir()
assert take.failure.record(w5, 124, dict(minutes=16))['failure'] == dict(step='task', limit='clock', measured=None, allowed=16.0, unit='minutes',
                                                                       said='the task was stopped at the end of its clock')
print('lock_receipt ok')
