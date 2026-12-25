# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A further pass of a session is started only when it fits the time its task has left, with the session's own
hand-in window kept free, and a review pass is told the true clock (passfit.py; the node agent's reap). The subject
is an author of one module of a loom; the session is a stand-in that has just ended. No model session, no GPU.

  1  twelve minutes are left and the author's last pass took 400 s from its last change to its hand-in: no further
     pass, the hand-in is published at once and its record says why
  2  thirty minutes are left: the pass is admitted as before, and the agent remembers the window for the note
  3  an author that delivers no module has no measure: the floor alone decides, as before; under the floor nothing
     is started and nothing is said, as before; a pass that changed nothing counts whole
  4  the note of a review pass states the minutes it has and when to stop, and no longer that there is no deadline
  5  with PILOT_PASS_FIT=0 the rule and the note are the ones of before"""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ['PILOT_NODE_NAME'] = 'nodeA-101'
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import time

DATA = tree / 'tests' / 'data' / 'pool'
lib.pace = lambda: None
old = sys.argv
sys.argv = ['agent.py', str(root), '10']
ag = {'__file__': str(tree / 'node' / 'agent.py'), '__name__': 'agent_head'}
exec(compile((tree / 'node' / 'agent.py').read_text().split('signal.signal(signal.SIGTERM')[0], str(tree / 'node' / 'agent.py'), 'exec'), ag)
sys.argv = old
assert not ag['FAKE'] and ag['HPOOL'] == root
(root / 'runs.txt').write_text(str(run) + '\n')
ag['log'] = lambda *a: None
ag['command'] = lambda task, d, work: (['true'], 'session')     # the session's stand-in: it ends at once, and reads no prompt


class Ended:
    pid = 0

    def poll(self):
        return 0


def handed_in(name, minutes, took=2000.0, changed=None, passes=0):
    """An author's session of this node that has just ended a pass with rc 0: `minutes` are left on its task, the
    pass took `took` seconds, and it changed its module `changed` seconds before the end (None: it delivers none)."""
    d = lib.new_session(name, 'Weave it', 'author', pool=None, warm=False, agents=False)
    lib.submit(name, d, kind='codex', ngpu=0, minutes=minutes, topup=2, nolimit=True)
    fn = 'c_%s.json' % name
    dst = run / 'q/run' / ('%s@%s' % (fn, ag['ME']))
    os.rename(run / 'q/todo' / fn, dst)
    shutil.copyfile(DATA / 'codex_ok.jsonl', d / 'log/events.jsonl')
    work = d / 'attempt-a'
    shutil.copytree(d / 'inputs', work)
    (work / 'out').mkdir(exist_ok=True)
    t = time.time()
    if changed is not None:
        (work / 'out' / 'region_a.py').write_text('WARP = 480\n')
        os.utime(work / 'out' / 'region_a.py', (t - changed, t - changed))
    key = (str(run), name)
    ag['running'][key] = dict(proc=Ended(), task=json.loads(dst.read_text()), gpus=[], start=t - took, first=t - took, file=dst.name, fh=[],
                              claim_stat=dst.stat(), run=run, work=work, previous=None, tries=0, retry_at=None, suffix='', topups=passes,
                              passes=[dict(seconds=900, usage=None)] * passes)
    return key


done = lambda name: lib.read_json(run / 'q/done' / (name + '.json'))       # noqa: E731

# ---------------------------------------------------------------- 1. the pass does not fit: the hand-in is released at once
key = handed_in('tight', 12, changed=400)
ag['reap']()
rec = done('tight')
assert rec is not None and key not in ag['running'], 'twelve minutes left, 400 s of them for the check and the hand-in: no further pass is started'
assert rec['rc'] == 0 and rec['generation'] == 'attempt-a' and 'topup_rc' not in rec, rec
assert rec['topup_skipped'] == ('12 min are left; the last pass took 7 min from its last change to its hand-in, and a further pass '
                                'would have under 7 min to work in before that'), rec['topup_skipped']

# ---------------------------------------------------------------- 2. the pass fits: started as before
key = handed_in('ample', 30, changed=400)
ag['reap']()
r = ag['running'][key]
assert done('ample') is None and r['proc'] is None and r['topup_next'] and 399 <= r['window'] <= 402, 'thirty minutes left: a further pass'
assert (run / 's/ample/attempt-a.snap1/region_a.py').exists(), 'what was handed in is kept beside it'
ag['start_slot'] = lambda: True
ag['reap']()                                        # the agent's own launch: the pass starts in a copy of the files, with its note
r = ag['running'][key]
assert r['proc'] is not None and r['topups'] == 1 and r['previous'].name == 'attempt-a' and r['work'].name != 'attempt-a', r
note = (run / 's/ample/PROMPT.topup.md').read_text()
assert note.startswith('NOTE: you have already worked on this task and handed in') and 'This is review pass 1 of at most 2.' in note, note[:300]
assert 'this pass has 29 minutes' in note and 'when `timeleft` shows under 7 minutes, stop changing things' in note, note[:700]
assert 'no deadline' not in note.split('The task follows.')[0] and note.endswith((run / 's/ample/PROMPT.md').read_text())
r['proc'].wait()
for f in r['fh']:
    f.close()
ag['running'].pop(key)

# ---------------------------------------------------------------- 3. no measure, the floor, a pass without a change
key = handed_in('texts', 12)                        # it delivers no module: nothing is measured
ag['reap']()
assert done('texts') is None and ag['running'][key]['topup_next'] and ag['running'][key]['window'] == 0.0
ag['running'].pop(key)
key = handed_in('seeded', 12, took=600, changed=5000)       # a first pass that changed none of the modules it was given: no measure
ag['reap']()
assert done('seeded') is None and ag['running'][key]['topup_next'] and ag['running'][key]['window'] == 0.0
ag['running'].pop(key)
key = handed_in('late', 6, changed=5)               # six minutes: under the floor of seven
ag['reap']()
assert done('late')['rc'] == 0 and 'topup_skipped' not in done('late'), 'nothing was started under the floor before either: the record is the one of before'
key = handed_in('same', 20, took=500, changed=4000, passes=1)      # its review pass changed nothing: the whole of it was look, check and hand-in
ag['reap']()
assert done('same') is None and 499 <= ag['running'][key]['window'] <= 502
ag['running'].pop(key)
key = handed_in('same2', 15, took=500, changed=4000, passes=1)     # 900 - 500 = 400 s to work in: under the floor
ag['reap']()
assert done('same2')['topup_skipped'].startswith('15 min are left; the last pass took 8 min') and len(done('same2')['passes']) == 2

# ---------------------------------------------------------------- 4. the true clock in the note of a review pass
pf = ag['passfit']
now = time.time()
task = dict(deadline=now + 23 * 60 + 30, hard=now + 23 * 60 + 105, topup=2, nolimit=True)
note = pf.review_note(1, 2, task, 400.0, now, ag['REVIEW_NOTE'])
assert 'review pass 1 of at most 2' in note and 'this pass has 23 minutes' in note and 'under 7 minutes' in note, note
assert 'no deadline' not in note and 'thrown away whole' in note and note.endswith('The task follows.\n\n')
assert 'under 3 minutes' in pf.review_note(2, 2, task, 0.0, now, ag['REVIEW_NOTE']), 'nothing measured: the three minutes of the other note'
assert pf.fits(task, 400.0, now) == (True, '') and not pf.fits(dict(task, deadline=now + 800), 400.0, now)[0]
assert pf.window(root / 'nowhere', now - 50, now) == 0.0 and pf.stop_min(0) == 3 and pf.stop_min(181) == 4
w = root / 'links' / 'out'
w.mkdir(parents=True)
(w / 'region_a.py').write_text('WARP = 480\n')
os.utime(w / 'region_a.py', (now - 300, now - 300))
(root / 'theirs.py').write_text('WEFT = 2\n')         # a collaborator's module, changed this moment, and a link that leads nowhere
os.symlink(root / 'theirs.py', w / 'region_b.py')
os.symlink(root / 'gone.py', w / 'region_c.py')
assert 299 <= pf.window(w.parent, now - 900, now) <= 301, 'the session\'s own module counts, a link to somebody else\'s does not'
assert pf.window(w.parent, now - 100, now) == 0.0 and 99 <= pf.window(w.parent, now - 100, now, first=False) <= 101, 'changed before this pass began'

# ---------------------------------------------------------------- 5. switched off: the rule and the note of before
pf.ON = False
assert pf.review_note(1, 2, task, 400.0, now, ag['REVIEW_NOTE']) == ag['REVIEW_NOTE'] % (1, 2) and 'there is no deadline' in ag['REVIEW_NOTE']
key = handed_in('tight_off', 12, changed=400)
ag['reap']()
assert done('tight_off') is None and ag['running'][key]['topup_next'], 'more than seven minutes left: started, as before'
ag['reap']()
r = ag['running'][key]
assert (run / 's/tight_off/PROMPT.topup.md').read_text() == ag['REVIEW_NOTE'] % (1, 2) + (run / 's/tight_off/PROMPT.md').read_text(), 'the prompt of before, byte for byte'
r['proc'].wait()
for f in r['fh']:
    f.close()
ag['running'].pop(key)
key = handed_in('late_off', 6, changed=5)
ag['reap']()
assert done('late_off')['rc'] == 0 and 'topup_skipped' not in done('late_off')
print('ok')
