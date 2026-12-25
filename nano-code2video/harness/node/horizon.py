# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A login whose end is known is compared with the sessions still to come, when a stage starts.

A node asks before every start of a Claude session whether the login covers the time the session has left
(agent.login_covers); a session that it does not cover waits (a hold of the kind 'login', hold.py). That question
comes when the session is due, so the person who can renew the login hears of it when the wait has begun. But the
end of the login is known long before, and so are the clocks of the sessions of the stages to come: they are the
run's configuration. So at the start of every stage the scheduler asks the node's own question (hold.claude_need)
for the longest session of that stage and of every stage after it, and says at once which stage the login does not
cover: one line in POOL/alarm.log, which the notifier posts, and a line of `hold.py POOL status`.

Nothing is held here and no clock changes: the hold stays where it is, at the start of the session. Only a login
whose end can be read is compared (ENDS), and a pool of stand-in sessions asks nothing, as its nodes ask nothing.
PILOT_LOGIN_AHEAD=0: nothing is asked ahead, as before."""
import json
import os
import re
import time
from pathlib import Path

import hold

AHEAD = os.environ.get('PILOT_LOGIN_AHEAD', '1') == '1'      # 0: a login that ends is only met when a session is due
GRACE = 75.0            # seconds from a session's deadline to its hard end (the default of lib.submit, which sched.prod leaves)
ENDS = {'claude': hold.claude_expiry}                         # when the login of a kind ends (epoch seconds, or None); other kinds tell no end
# The sessions that write, by the stage that starts them: the config keys of their minutes (the prod() calls of
# sched.py). The first key says in which mode of a run the stage exists.
CLOCKS = (('team', '1-lead', ('lead_min',)), ('solo', '1-solo', ('solo_min',)),
          ('team', '2-build', ('build_min', 'light_min', 'sound_min', 'integ_min')),
          ('team', '4-shots', ('r2_min', 'shot_min')), ('team', '5-fix', ('fix_min',)))


def number(stage):
    """The place of a stage in the order of a run: the number its name begins with, or None."""
    m = re.match(r'\d+', str(stage))
    return int(m.group()) if m else None


def to_come(run, stage, cfg):
    """[(stage, minutes of its longest session)] for `stage` and the stages after it that are not done yet."""
    at, out = number(stage), []
    for mode, name, keys in CLOCKS if at is not None else ():
        if (mode == 'solo') != (cfg.get('mode') == 'solo') or number(name) < at or (Path(run) / 'stage' / (name + '.json')).exists():
            continue
        mins = [float(cfg[k]) for k in keys if isinstance(cfg.get(k), (int, float)) and not isinstance(cfg.get(k), bool) and cfg[k] > 0]
        if mins:
            out.append((name, max(mins)))
    return out


def short(run, stage, cfg, kind, now=None):
    """The first stage to come whose longest session the login of `kind` does not cover if it is not renewed, as
    dict(stage, minutes, need, left, end), or None: every stage is covered, or the login tells no end. The need is the
    node's own (hold.claude_need) for a session that started this moment: a later start finds a shorter login."""
    end = ENDS[kind]() if kind in ENDS else None
    if end is None:
        return None
    now = now or time.time()
    left = (end - now) / 60
    for name, minutes in to_come(run, stage, cfg):
        need = hold.claude_need(dict(hard=now + minutes * 60 + GRACE), now)
        if left < need:
            return dict(stage=name, minutes=minutes, need=need, left=left, end=end)
    return None


def stage_starts(run, stage, cfg, kind, log=None):
    """The scheduler's hook at the start of a stage (sched.stage). kind: what the sessions that write are in this
    run (lib.seat). Says once per end of the login, run and stage found what `short` finds; returns it, or None."""
    run = Path(run)
    pool = run.parent
    if not AHEAD or os.environ.get('PILOT_FAKE') or (pool / 'fake').exists():
        return None
    try:
        s = short(run, stage, cfg, kind)
        if not s:
            return None
        (pool / 'holds').mkdir(exist_ok=True)
        mark = pool / 'holds' / ('ahead-%s-%d-%s-%s.json' % (kind, s['end'] // 60, run.name, s['stage']))
        fd = os.open(mark, os.O_CREAT | os.O_EXCL | os.O_WRONLY)       # said once for this end of the login, run and stage
        os.write(fd, json.dumps(dict(s, kind=kind, run=run.name, at=time.time(), seen=str(stage))).encode())
        os.close(fd)
    except (OSError, ValueError, TypeError, KeyError):              # said already, or nothing that can be compared: the stage starts as it would
        return None
    text = ('%s %s login: it ends at %s, in %.0f min. The sessions of stage %s run up to %g minutes and need %.0f minutes of login when '
            'they start: unless the login is renewed before, they wait there and their clocks stand still (seen at the start of stage %s)' % (
                run.name, kind, time.strftime('%H:%M', time.localtime(s['end'])), s['left'], s['stage'], s['minutes'], s['need'], stage))
    hold.note(pool, text)
    if log:
        log('LOGIN AHEAD', text)
    return s


def status(pool):
    """Lines for `hold.py POOL status`: what was said ahead about a login that still ends at that time."""
    out = []
    try:
        names = sorted(os.listdir(Path(pool) / 'holds'))
    except OSError:
        return out
    for n in names:
        m = re.match(r'ahead-(\w+)-(\d+)-', n)
        end = ENDS[m.group(1)]() if m and m.group(1) in ENDS else None
        if end is None or end // 60 != int(m.group(2)):
            continue                                # the login was renewed since: what was said is over
        try:
            s = json.loads((Path(pool) / 'holds' / n).read_text())
            out.append('%s login: stage %s of %s needs %.0f min of it when its sessions start (said %s)' % (
                m.group(1), s['stage'], s['run'], s['need'], time.strftime('%H:%M', time.localtime(s['at']))))
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return out
