# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a lock that ran out of its clock is told to do is something the config accepts. No Blender, no session:
the reel is the kit's own program on a clock the test controls (_take_stub.py), the node's own code ends the task
(agent.finish). The subject is a loom: one shot of 48 frames that follows the shuttle, a long take.

The reel of a lock advised `reel_min` of 124 to 139 where the start of a run accepts 1 to 120; raised as far as
it went, the next start refused the pair of clocks for another reason, and the locks were repeated by guesswork.

1. One place knows the range of `reel_min`: kit/reel.REEL_MIN, which take.check_cfg refuses by and the reel words
   its sentence by. A reel that needs more than the largest value names no `reel_min` at all: it says by how many
   minutes the lock's clock is short, and that the two keys make that clock together.
2. The sentence of the wait names values: take.fit raises `reel_min` first and `lock_min` for the rest, and gives a
   pair only when check_cfg and session_clocks, which a start runs, accept it.
3. Where no pair exists (no node of the pool lasts so long) the wait says that the plan does not fit and what
   would make it fit, the step that repeats the lock alone is not offered as the way on, and the general ways on
   (make the stage again) follow.
4. The check of a lock stops when the clock cannot hold the check itself, and leaves a receipt that counts the
   check. It does not stop for the reel after it: its timing renders are full pictures, each in a render session
   of its own, and are no measure of a reel's picture. The reel says what it needs after its two test frames.
"""
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixture import *  # noqa: E402,F401,F403
import c2vtree  # noqa: E402,F401

import take  # noqa: E402
from _take_stub import reel_in  # noqa: E402

reel = take.reel
lib.pace = lambda: None
s = module()
scene(s)
for d in (s.HAND, s.SET):
    write(d / 'contracts.json', dict(shots=[dict(id='S1', frames=48, size='wide', intent='the shuttle crosses the warp')],
                                     resolution=[256, 144], fps=24, take={'from': 24}))
a = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}
argv = sys.argv
sys.argv = ['agent.py', str(run), '10']
exec(compile((c2vtree.find('agent.py', tree)).read_text().split('signal.signal(signal.SIGTERM')[0], str(c2vtree.find('agent.py', tree)), 'exec'), a)
sys.argv = argv
a['free'] = lambda *args: None


def lock_ends(name, cost, deadline):
    """The author delivers, the lock is handed out, a node runs it: its reel costs `cost` seconds a picture against a
    clock that ends at `deadline`. -> (the reel's sentence, the wait of the shot)."""
    mod = deliver(s, name, 'S1')
    record(s.S / name, kind='codex')
    d = s.lock(name, 'S1', [mod], 'wide')
    todo = [p for p in (run / 'q/todo').iterdir() if p.name[2:] == 'lock_%s.json' % name][0]
    task = lib.read_json(todo)
    claim = run / 'q/run' / ('lock_%s@%s' % (name, a['ME']))
    os.rename(todo, claim)
    work = a['fresh_work'](d)
    (work / 'DEADLINE').write_text(str(deadline))
    (d / 'log').mkdir(exist_ok=True)
    rc, text = reel_in(reel, work, cost)
    a['finish'](d.name, dict(run=run, file=claim.name, work=work, task=task, gpus=[0], first=time.time() - 90, tries=0), rc, {})
    line = [x for x in text.splitlines() if x.startswith('REEL ERROR')][-1]
    try:
        s.require_authors('S1', [dict(name=name, valid=False, frames=48)])
    except s.Refused as e:
        return line, e
    raise AssertionError('a shot without a locked version went on')


def accepted(cfg):
    """As the start of a run takes a config (sched.py: take.check_cfg, then take.session_clocks)."""
    take.check_cfg(cfg, s.FREE)
    take.session_clocks(cfg, True)
    return True


def named(text, key):
    return [float(x) for x in re.findall(r'"%s"(?: in the run\'s config)? to (\d+(?:\.\d+)?)' % key, text)]


# ---------------------------------------------------------------- 1. the range is in one place, and the reel keeps to it
def takes(m):
    try:
        take.check_cfg(dict(s.CFG, reel_min=m), s.FREE)
        return True
    except ValueError as e:
        assert '"reel_min" is a number of minutes from' in str(e), str(e)
        return False


lo, hi = min(m for m in range(0, 400) if takes(m)), max(m for m in range(0, 400) if takes(m))
line, e = lock_ends('S1b', 700.0, 3600)
assert 'needs about 199 minutes and had 59.8' in line, line
over = [x for x in named(line, 'reel_min') if x > hi]
assert not over, 'the reel advises "reel_min" %s, and a config is refused over %d' % (over, hi)
assert reel.REEL_MIN == (lo, hi) == (1, 120), reel.REEL_MIN
assert 'No "reel_min" the config accepts is enough alone' in line and 'raise them by 141 together, "reel_min" to %d at most' % hi in line, line

# ---------------------------------------------------------------- 2. the wait names clocks that a start accepts
rm, lm = named(e.resume[0], 'reel_min'), named(e.resume[0], 'lock_min')
assert rm == [float(hi)] and len(lm) == 1 and lm[0] > s.CFG['lock_min'], e.resume
before = take.lock_clock(s.CFG, 0, s.CFG['budget']['wide'])
assert take.lock_clock(dict(s.CFG, reel_min=rm[0], lock_min=lm[0]), 0, s.CFG['budget']['wide']) >= before + 141, (rm, lm, before)
assert accepted(dict(s.CFG, reel_min=rm[0], lock_min=lm[0])) and e.only and type(e).__name__ == 'LockClock'
print('2. a reel that needs 199 minutes:', line[line.index('No "reel_min"'):][:200], '|', e.resume[0][:150], flush=True)

# a reel that needs less than the largest value names it, as before, and the wait names what gives the lock that much
line, e = lock_ends('S1a', 60.0, 600)
assert 'needs about 18 minutes and had 9.8. Set "reel_min" in the run\'s config to 18 or more (every 4th frame 18), then repeat the lock' in line, line
assert named(e.resume[0], 'reel_min') == [22.0] and '"lock_min" to' not in e.resume[0] and 'the 10 more minutes it needs' in e.resume[0], e.resume
assert accepted(dict(s.CFG, reel_min=22)) and e.only and '--locks' in e.resume[0]

# ---------------------------------------------------------------- 3. no clock the config accepts is long enough
line, e = lock_ends('S1c', 2000.0, 3600)
assert not [x for x in named(line, 'reel_min') if x > hi], line
assert type(e).__name__ == 'LockClock' and not e.only and 'the plan does not fit' in e.resume[0] and 'a picture that costs less' in e.resume[0] \
    and 'a shorter shot' in e.resume[0] and not named(e.resume[0], 'reel_min') and '--locks' not in e.resume[0], e.resume
s.NOW['stage'] = '4-shots'                              # where this gate stands in a run
ways = s.ways_on(e)
assert ways[0] == e.resume[0] and any('redo.py' in w and '--from 4-shots' in w for w in ways[1:]), ways
assert take.fit(s.CFG, 10, 29) == (22.0, s.CFG['lock_min']) and take.fit(s.CFG, 500, 29) is None
assert take.fit(s.CFG, 10, 13, lock=False) == (22.0, s.CFG['lock_min']) and take.fit(s.CFG, 141, 13, lock=False) is None     # a finish's reel has reel_min alone
print('3. no clock is long enough:', e.resume[0][:260], flush=True)

# ---------------------------------------------------------------- 4. the check of a lock stops for its own time, not for the reel's
timing, p = dict(fixed_s=46.3, est_frame_s=78.0, first_render_s=288.0), dict(reel.plan(480, lib.read_json(s.HAND / 'contracts.json')), more=[])
rest = reel.check_rest(timing, p)
w = root / 'clock_code'
(w / 'out').mkdir(parents=True)
(w / 'ROLE').write_text('code\n')
(w / 'DEADLINE').write_text(str(1000 + int(rest + 600)))          # the check fits, with ten minutes to spare: less than 21 pictures of 46.3 s
lines = []
assert reel.check_clock(timing, p, w, now=1000.0, say=lines.append) is False and len(lines) == 1, lines
assert take.failure.receipt.read(w / 'out') is None
(w / 'DEADLINE').write_text(str(1000 + int(rest * 0.5)))          # the check itself does not fit
assert reel.check_clock(timing, p, w, now=1000.0, say=lines.append) is True, lines
got = take.failure.receipt.read(w / 'out')
assert lines[-1].startswith('LOCK CLOCK: the check of this long take does not fit its clock'), lines
assert got['step'] == 'check' and got['limit'] == 'clock' and abs(got['measured'] - rest / 60.0) < 0.01 and got['measured'] > got['allowed'], got
assert got['said'] == lines[-1], got
print('4. the check of a lock stops for its own time with a receipt, and not for a reel its timing does not measure', flush=True)
print('take_fit ok')
