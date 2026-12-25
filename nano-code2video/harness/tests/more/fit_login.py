# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A login whose end is known is compared with the sessions of the stages to come when a stage starts: the alarm
names the stage the login does not cover, with the minutes needed and left, before any session of it is due. A
login that covers everything, a kind of session whose login tells no end, a pool of stand-in sessions and the
switch PILOT_LOGIN_AHEAD=0 say nothing, and nothing is ever held here."""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import inspect
import subprocess
import time
import hold

cred = root / 'login.json'


def login(minutes):
    write(cred, dict(claudeAiOauth=dict(expiresAt=int((time.time() + minutes * 60) * 1000))))
    hold.CLAUDE_LOGIN, hold._login[0] = cred, 0


def alarms():
    return (root / 'alarm.log').read_text().split('\n')[:-1] if (root / 'alarm.log').exists() else []


# a small subject that is none of the films: a loom weaving one length of cloth. Its authors are Claude sessions; the
# shots are the long ones (160 minutes), the stage before them has sessions of 34.
write(run / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1, authors='claude', scene_line='a loom weaves one length of cloth',
                                lead_min=17, build_min=28, light_min=34, integ_min=8, r2_min=60, shot_min=160, fix_min=40))
s = module('sched')
lib.guard = lambda: None
login(124)
t0 = time.time()
assert s.stage('3-look', lambda: dict(ok=True))['ok'], 'the stage itself runs as it did'
got = alarms()
assert len(got) == 1, 'the login ends before the shots of the next stage could: said when the stage before it starts: %r' % got
assert ' run claude login: it ends at %s, in 124 min. The sessions of stage 4-shots run up to 160 minutes and need 163 minutes of login' % (
    time.strftime('%H:%M', time.localtime(t0 + 124 * 60))) in got[0] and 'seen at the start of stage 3-look' in got[0], got[0]
assert not hold.held(root) and not (root / 'hold.claude').exists(), 'nothing is held: the hold stays at the start of the session'

import horizon
assert horizon.GRACE == inspect.signature(lib.submit).parameters['grace'].default, 'the hard end of a session, as lib.submit sets it'
assert all(k in s.CFG for _, _, keys in horizon.CLOCKS for k in keys), 'the table names config keys of the scheduler'
# the same stage is not said twice for one end of the login, by its own start either; the status shows it
assert s.stage('4-shots', lambda: dict(ok=True))['ok'] and len(alarms()) == 1
p = subprocess.run([sys.executable, str(tree / 'node' / 'hold.py'), str(root), 'status'], capture_output=True, text=True,
                   env=dict(os.environ, PILOT_CLAUDE_LOGIN=str(cred)))
assert p.returncode == 0 and 'claude login: stage 4-shots of run needs 163 min of it when its sessions start' in p.stdout, p.stdout + p.stderr
# the need is the node's own: what agent.login_covers asks of a session of that length that starts now
now = time.time()
found = horizon.short(run, '5-fix', s.CFG, 'claude', now)
assert found is None, 'the stages that are done are not asked about, and 43 minutes for the fix are covered: %r' % found
login(30)
found = horizon.short(run, '5-fix', s.CFG, 'claude', now)
assert found['stage'] == '5-fix' and found['need'] == hold.claude_need(dict(hard=now + 40 * 60 + 75), now) and 29 < found['left'] <= 30, found
assert horizon.short(run, '6-farm', s.CFG, 'claude') is None and horizon.short(run, 'cut', s.CFG, 'claude') is None, 'no session that writes is to come'
# a renewed login: what was said is over, and a login that covers every stage to come says nothing
login(8 * 60)
(run / 'stage' / '4-shots.json').unlink()
assert s.stage('3-look', lambda: {}) and s.stage('4-shots', lambda: dict(ok=True))['ok'] and len(alarms()) == 1
assert horizon.status(root) == []
# a login that is short again is a new end: said again, once, for the first stage it does not cover
(run / 'stage' / '4-shots.json').unlink()
login(50)
assert s.stage('4-shots', lambda: dict(ok=True))['ok'] and len(alarms()) == 2 and 'stage 4-shots run up to 160 minutes' in alarms()[1], alarms()
# a login whose end cannot be read, and a kind of session whose login tells no end: nothing to compare
hold.CLAUDE_LOGIN, hold._login[0] = root / 'no-login.json', 0
assert horizon.short(run, '1-lead', s.CFG, 'claude') is None
login(30)
found = horizon.short(run, '1-lead', s.CFG, 'claude')
assert horizon.short(run, '1-lead', s.CFG, 'codex') is None and found['stage'] == '2-build' and found['minutes'] == 34, \
    'the lead of 17 minutes is covered by 30, the lighting of 34 is not: %r' % found
# a solo run has its one long session, and none of the team's
solo = dict(s.CFG, mode='solo', solo_min=110)
assert horizon.short(run, '0-ref', solo, 'claude')['stage'] == '1-solo' and horizon.to_come(run, '0-ref', solo) == [('1-solo', 110.0)]
# as before: the switch off, and a pool of stand-in sessions (its nodes ask the login nothing either)
for name in ('4-shots', '5-fix'):
    (run / 'stage' / (name + '.json')).unlink(missing_ok=True)
n = len(alarms())
horizon.AHEAD = False
assert horizon.stage_starts(run, '4-shots', s.CFG, 'claude') is None and len(alarms()) == n
horizon.AHEAD = True
os.environ['PILOT_FAKE'] = '1'
assert horizon.stage_starts(run, '4-shots', s.CFG, 'claude') is None and len(alarms()) == n
del os.environ['PILOT_FAKE']
(root / 'fake').write_text('')
assert horizon.stage_starts(run, '4-shots', s.CFG, 'claude') is None and len(alarms()) == n
(root / 'fake').unlink()
assert horizon.stage_starts(run, '4-shots', s.CFG, 'claude')['stage'] == '4-shots' and len(alarms()) == n + 1
print('fit_login ok')
