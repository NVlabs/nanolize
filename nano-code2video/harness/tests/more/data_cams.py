# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The camera election of a data-led scene, on a CPU with stand-in sessions (_scene.py, the faults of _data_cams.py).

A camera proposal that shakes a camera makes the lock refuse every version of the shot it is elected for
(data_noise_ok), and then the scene waits at stage 4 with no candidate. The build says so in its report
(`shots[i].data.noise`), so the election can know it in stage 3:
0. nothing shakes: the proposal of c2 is elected for both shots (config test_cam) and the scene ends;
1. the preview of c2's proposal says the lock will refuse S1: c2 is no candidate for S1, stays one for S2, the log
   says why, and the scene ends;
2. only the set with the chosen cameras together says it: the chosen cameras are dropped, the lead's stay, the scene
   ends;
and the simulation session is told the limit of a run on the line of its own check, and that the clean folder of
the scheduler's run has no `ref/`.
Every failure is listed; the test fails when there is one."""
import json
import os
import subprocess
import sys

from _revise import tree, here, root, rj

base = root('data_cams')
bad = []


def check(ok, what):
    print(('ok    ' if ok else 'FAILED') + ' ' + what, flush=True)
    if not ok:
        bad.append(what)


def scene(name, where):
    run = base / name
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_data_cams.py'), DATA_CAMS=where,
               CONFIG=json.dumps(dict(data=True, dp=2, test_cam=dict(S1='c2', S2='c2'))))
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=700)
    done = p.returncode == 0 and (run / 'stop.flag').exists() and not (run / 'blocked.json').exists() and not (run / 'failed.flag').exists()
    cams = (rj(run / 'stage/3-look.json') or {}).get('cams') or {}
    return run, done, cams, (run / 'sched.log').read_text(), p


def winners(cams):
    return {sid: r.get('winner') for sid, r in (cams.get('shots') or {}).items()}


def valid(run):
    shots = (rj(run / 'stage/4-shots.json') or {}).get('shots') or {}
    return {c['name']: c['valid'] for sid in shots for c in shots[sid]['candidates']}


# ---------------------------------------------------------------- 0. nothing shakes
run, done, cams, log, p = scene('still', '')
check(done, '0. a scene with two camera sessions and data ends (rc %s)' % p.returncode)
check(winners(cams) == dict(S1='c2', S2='c2') and not cams.get('dropped'), '0. the proposal of c2 is elected for both shots: %s' % winners(cams))
check('the lock would refuse' not in log, '0. nothing is said of a lock that would refuse')
text = (run / 's/sim_a/PROMPT.md').read_text()
check('channels.py run out/simulate.py 160\n' in text, 'the simulation session\'s own check line carries the limit of a run (160 s at sim_run_min 6)')
check('has `ref/` where you have one' in text, 'the simulation session is told what the clean folder of the scheduler\'s run holds')

# ---------------------------------------------------------------- 1. the proposal of c2 shakes the camera of S1
run, done, cams, log, p = scene('proposal', 'proposal')
blocked = rj(run / 'blocked.json') or {}
check(done, '1. the scene ends (rc %s%s)' % (p.returncode, '; it waits: ' + str(blocked.get('reason'))[:160] if blocked else ''))
w = winners(cams)
check(w.get('S1') != 'c2' and 'c2' not in ((cams.get('shots') or {}).get('S1') or {}).get('candidates', ['c2']), '1. c2 is no candidate for S1: %s' % w)
check(w.get('S2') == 'c2', '1. c2 is still elected for S2, which its proposal does not spoil')
check('camera proposal c2 has no usable frame of S1 : the lock would refuse shot S1 (CAM_S1 carries a tremble (kit/tremble.py))' in log,
      '1. the log says why c2 is no candidate for S1')
con = rj(run / 'hand/contracts.json') or {}
check([s.get('camera_by') for s in con.get('shots', [])][1:] == ['c2'] and con.get('data'), '1. the contract follows the chosen cameras and keeps the block')
v = valid(run)
check(bool(v) and all(v.values()), '1. every lock is a candidate: %s' % v)

# ---------------------------------------------------------------- 2. only the chosen cameras together shake it
run, done, cams, log, p = scene('set', 'set')
blocked = rj(run / 'blocked.json') or {}
check(done, '2. the scene ends (rc %s%s)' % (p.returncode, '; it waits: ' + str(blocked.get('reason'))[:160] if blocked else ''))
check(cams.get('dropped') is True and 'the chosen cameras are dropped: the lock would refuse shot S1' in log, '2. the chosen cameras are dropped, with the reason')
con = rj(run / 'hand/contracts.json') or {}
check(not list((run / 'set').glob('cams*.py')) and not any(s.get('camera_by') for s in con.get('shots', [{}])) and con.get('data'),
      '2. the set has the lead\'s cameras again and the contract is the lead\'s, with the block')
v = valid(run)
check(bool(v) and all(v.values()), '2. every lock is a candidate: %s' % v)

if bad:
    print('%d FAILED:' % len(bad), *bad, sep='\n  ')
    sys.exit(1)
print('a camera proposal on which the lock would refuse a shot is no candidate for that shot; chosen cameras that spoil the set are dropped')
