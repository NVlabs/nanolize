# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A pool-wide hold on one kind of session (codex or claude) while its account refuses work.

An account can refuse every new session when it reaches its spending limit. If each refusal counts as a failed
task, stages advance without the work. Pause new sessions for that account and freeze the clocks of waiting
tasks until the account accepts work again.

Files, all in the pool folder:
  hold.<kind>                        the open hold: {"start": t, "why": text, "by": who}
  holds/<kind>-<start>-<end>.json    holds that are over
  holds/probe-*                      the folders and logs of probes

While a hold is open
  - a node agent starts no session of that kind, and puts a session that was refused back into the queue (agent.py);
  - a deadline counts the hold out: shift() is the number of seconds to add to a deadline that was set at `since`,
    and both sides (agent.py when it claims, lib.py when it decides that a task is lost) compute it from the same files;
  - the supply does not order nodes for the waiting tasks of that kind, and submits a small CPU job every few
    minutes that asks the account one word (supply.py -> `hold.py POOL probe KIND`); the first probe that gets an
    answer closes the hold;
  - a GPU node that has had nothing to run for PILOT_HOLD_IDLE_MIN minutes gives its GPUs back (agent.py); the
    supply orders GPUs again when the hold is over and work waits;
  - the owner is told at once (notify.py reads the holds and the alarms).

Who opens a hold. Nobody has to: the node agents do, in three ways (the field `auto` of the hold says which):
  (none)   a session ended with the account's own words for "no" (REFUSED, LOGIN below);
  streak   STREAK different tasks of a kind ended in a row, anywhere in the pool, within STREAK_MIN minutes, without
           the model having done a single step, whatever the service said or did not say (ended(), worked()). The
           probe is sent at once. If the account answers the probe and sessions go on ending like that, the second
           such hold within REPEAT_MIN minutes stays until the owner lifts it: something else is wrong;
  login    the Claude login expires before a session could end (claude_left(), claude_need(): all the time the
           session has left, however long), or its expiry time cannot be read. Sessions that the login still
           covers go on; the others wait and their clocks stand still. No probe: every node and the supply read
           the login's expiry time, and the hold ends when the login has been renewed and lasts as long as the
           session that opened the hold asked for (`need` of the hold). A warning is written once, CLAUDE_WARN
           minutes before the login ends (login_watch).
A hold is never worked around with another account or key.

A person's hold. `hold.py POOL open KIND "why"` (tools/launch.sh POOL pause) opens a hold that says `by: by-hand`.
It is the person's: the supply sends no probe for it, a probe that is run all the same does not lift it whatever the
account answers, and a renewed login does not lift it either. It stays until a person closes it (`close`, launch.sh
POOL go). Opening by hand a hold that was found automatically and is still open makes it the person's (it keeps its
start; what it was is kept in `was`). `close` by hand lifts either kind.

By hand:
  python3 node/hold.py POOL status
  python3 node/hold.py POOL open KIND "why"
  python3 node/hold.py POOL close KIND
  python3 node/hold.py POOL probe KIND        one probe now, in this process (meant for a compute node)
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import records  # noqa: E402  (holds are part of every film's record)
import ask as askmod  # noqa: E402  (the price of a short call's cache write; `ask` is a local name in probe())
import gate  # noqa: E402  (the time a run waits for a person stops its clocks like a hold)
import siteconf  # noqa: E402  (this cluster's logins, models and paths, read from the site file)

SITE = siteconf.site()

KINDS = ('codex', 'claude')
# what an account says when it will not work for a long time (a rate limit or an overloaded service is not that:
# those pass in seconds and the agent tries again by itself)
REFUSED = re.compile(r'spend(ing)? cap|usage limit|insufficient[_ ](quota|credits?|balance|funds)|exceeded your current quota|'
                     r'credit balance is too low|out of credits|billing|payment required|account (is|has been) (suspended|deactivated|disabled)|'
                     r'(5-hour|weekly|session|daily|monthly) limit|hit your limit', re.I)
LOGIN = re.compile(r'Failed to load cloud config bundle|not logged in|401 Unauthorized|invalid[_ ](api[_ ]key|token)|'
                   r'token (is |has )?expired|please (log ?in|sign in)', re.I)
_cache = {}


def login_failed(stderr_text):
    """The line with which a session's client says that its login was not accepted, or None. For a session that ended
    before its first event: the account did not take it, the task itself has not been tried (seen 2026-12-19 20:31,
    when the login had been renewed after the runs were made and every prepared copy carried the old access token)."""
    m = LOGIN.search(stderr_text or '')
    if not m:
        return None
    line = [x for x in (stderr_text or '').split('\n') if LOGIN.search(x)][-1]
    return re.sub(r'\s+', ' ', line).strip()[:220]


def session_login(home):
    """Give a Codex session the login as it is now (the copy prepared with the run goes stale when the login is renewed
    afterwards). The refresh token is left out, as in mkrun.py: a session can never renew or change the real login.
    False, and the prepared copy stays as it is, when the login cannot be read."""
    try:
        auth = json.loads(Path(SITE.codex_login).read_text())
        if not auth['tokens']['access_token']:
            return False
        auth['tokens']['refresh_token'] = ''
        home = Path(home)
        tmp = home / '.auth.json.new'
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.write(fd, json.dumps(auth).encode())
        os.close(fd)
        os.replace(tmp, home / 'auth.json')
        return True
    except Exception:
        return False


def starts_dir(pool):
    """The folder in which session starts take their slots (agent.start_slot, lib.pace: one file per slot, created
    exclusively). What the slots protect is on the account's side: the service refuses starts that come faster than
    it has been seen to take, whichever pool they come from. Every pool that works on the same account therefore
    takes its slots from one folder, named in PILOT_STARTS (tools/launch.sh sets it for a real start; the nodes and
    the schedulers they host inherit it). Without the variable, or when that folder cannot be made, the pool's own
    folder as before: such pools pace alone, and two of them together start twice as fast."""
    d = os.environ.get('PILOT_STARTS')
    if d:
        try:
            Path(d).mkdir(parents=True, exist_ok=True)
            return Path(d)
        except OSError:
            pass
    return Path(pool) / 'starts'


def refused(text):
    """The sentence in which an account refuses work, or None. `text` is what the service said, not what a model wrote."""
    m = REFUSED.search(text or '')
    if not m:
        return None
    a = max(0, text.rfind('"', 0, m.start()) + 1, m.start() - 160)
    return re.sub(r'\s+', ' ', text[a:m.end() + 140]).split('"')[0].strip()[:220]


def refused_in_events(path, tail=30000):
    """Look at the end of a Codex session's event stream: only its error lines count."""
    try:
        with open(path, 'rb') as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - tail))
            text = f.read().decode('utf-8', 'replace')
    except OSError:
        return None
    for line in reversed(text.split('\n')):
        if '"type":"error"' in line or '"type": "error"' in line or 'turn.failed' in line:
            r = refused(line)
            if r:
                return r
    return None


def _load(pool, fresh=False):
    """[(kind, start, end or None)], read at most every 5 s."""
    pool = Path(pool)
    now = time.time()
    c = _cache.get(str(pool))
    if c and not fresh and now - c[0] < 5:
        return c[1]
    out = []
    for k in KINDS:
        try:
            o = json.loads((pool / ('hold.' + k)).read_text())
            out.append((k, float(o['start']), None))
        except (OSError, ValueError, KeyError, TypeError):
            pass
    try:
        for n in os.listdir(pool / 'holds'):
            m = re.match(r'(%s)-(\d+)-(\d+)\.json$' % '|'.join(KINDS), n)
            if m:
                out.append((m.group(1), float(m.group(2)), float(m.group(3))))
    except OSError:
        pass
    _cache[str(pool)] = (now, out)
    return out


def active(pool, kind, fresh=False):
    """The open hold of this kind as a dict, or None."""
    if not any(k == kind and e is None for k, s, e in _load(pool, fresh)):
        return None
    try:
        return json.loads((Path(pool) / ('hold.' + kind)).read_text())
    except (OSError, ValueError):
        return dict(start=time.time(), why='?')


def held(pool):
    return {k for k, s, e in _load(pool) if e is None}


def _waits(run):
    """The waits of a run (gate.waits), read at most every 5 s."""
    now = time.time()
    c = _cache.get('waits:' + str(run))
    if c and now - c[0] < 5:
        return c[1]
    out = gate.waits(run)
    _cache['waits:' + str(run)] = (now, out)
    return out


def shift(pool, kind, since, run=None):
    """Seconds after the moment `since` in which a clock stood still: what to add to a deadline that was set then.
    That is the time of the holds of this kind on the account (kind None: of every kind, for a clock that runs over
    sessions of all kinds, like a scene's in its film) and, with `run`, the time this run stopped to wait for a
    person (gate.py). Time that is both, or a hold of two kinds at once, counts once."""
    now = time.time()
    spans = [(s, now if e is None else e) for k, s, e in _load(pool) if kind is None or k == kind]
    if run is not None:
        spans += [(s, now if e is None else e) for s, e in _waits(run)]
    tot, upto = 0.0, float(since)
    for s, e in sorted(spans):
        s = max(s, upto)
        if e > s:
            tot, upto = tot + e - s, e
    return tot


def born(task):
    """When a task's deadline was set."""
    if task.get('born'):
        return float(task['born'])
    return float(task.get('hard', 0)) - float(task.get('minutes') or 0) * 60 - float(task.get('grace') or 0) - float(task.get('shifted') or 0)


def claim_clock(pool, task, run, now):
    """The task with the deadlines the node that takes it now will hold it to. The node asks this when it claims
    (agent.claim) and the supply when it chooses a node (supply.demand): both go by the same clock."""
    if task.get('hard') and task.get('deadline'):
        # a hold on its account is over, or its run stopped to wait and was released (a task of any kind sat
        # in the queue meanwhile): its time counts on from here
        sh = shift(pool, task.get('kind'), born(task), run=run)
        if sh > float(task.get('shifted') or 0) + 1:
            dt = sh - float(task.get('shifted') or 0)
            task = dict(task, deadline=task['deadline'] + dt, hard=task['hard'] + dt, shifted=sh, restamp=True)
    if task.get('clock') == 'start' and task.get('minutes'):      # its minutes count from the moment it starts
        task = dict(task, deadline=now + task['minutes'] * 60, hard=now + task['minutes'] * 60 + task.get('grace', 30), restamp=True)
    return task


def note(pool, text):
    try:
        with open(Path(pool) / 'alarm.log', 'a') as f:
            f.write('%s %s\n' % (time.strftime('%F %T'), text))
    except OSError:
        pass


HOW = {None: 'the account refuses work (%s). Sessions of this kind wait, their clocks stand still, nothing is written off; '
             'a probe asks again every few minutes',
       'streak': 'sessions end without a step of work (%s). Sessions of this kind wait, their clocks stand still, nothing is '
                 'written off; a probe asks the account now',
       'login': '%s. Sessions that the login still covers go on; the others wait and their clocks stand still, until the login is renewed',
       'hand': 'held by hand (%s). Sessions of this kind wait, their clocks stand still, nothing is written off; no probe '
               'and no renewed login lifts it, only a person does (hold.py POOL close KIND)'}
BY_HAND = 'by-hand'            # the `by` of a hold that a person opened


def by_hand(h):
    """Is this hold a person's (opened or taken over by hand)? Such a hold is lifted by a person only."""
    return bool(h) and h.get('by') == BY_HAND


def open_hold(pool, kind, why, by, auto=None, need=None):
    """True when this call opened the hold (somebody else may have been first). auto: how it was found (see above).
    need: a login hold keeps the minutes of login the session that opened it asked for (login_enough)."""
    pool = Path(pool)
    try:
        fd = os.open(pool / ('hold.' + kind), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except OSError:
        return False
    rec = dict(start=time.time(), why=str(why)[:300], by=str(by))
    if auto:
        rec['auto'] = auto
    if need:
        rec['need'] = round(float(need), 1)
    os.write(fd, json.dumps(rec).encode())
    os.close(fd)
    _cache.pop(str(pool), None)
    note(pool, '%s HOLD %s: %s' % (by, kind, HOW.get('hand' if by == BY_HAND else auto, HOW[None]) % str(why)[:200]))
    records.pool_event(pool, 'hold', what='open', kind=kind, why=str(why)[:200], by=str(by), auto=auto)
    return True


def hold_by_hand(pool, kind, why):
    """A person holds this kind of session. Opens the hold; or, when one that was found automatically is open, makes
    it the person's, so that it no longer ends by itself (it keeps its start: the clocks have stood still since then;
    it is a whole hold from now on, also when it was a login hold that let short sessions through).
    -> 'opened', 'taken over', 'held by hand already', or None when the hold could not be written."""
    pool = Path(pool)
    if open_hold(pool, kind, why, BY_HAND):
        return 'opened'
    path = pool / ('hold.' + kind)
    try:
        o = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if by_hand(o):
        return 'held by hand already'
    rec = dict({k: v for k, v in o.items() if k != 'auto'}, by=BY_HAND, why=str(why)[:300], taken=time.time(),
               was=dict(by=o.get('by'), auto=o.get('auto'), why=o.get('why')))
    try:
        tmp = path.with_name('.hold.%s.%d.tmp' % (kind, os.getpid()))
        tmp.write_text(json.dumps(rec))
        os.replace(tmp, path)
    except OSError:
        return None
    _cache.pop(str(pool), None)
    note(pool, '%s HOLD %s: %s (it was open since %s: %s)' % (BY_HAND, kind, HOW['hand'] % str(why)[:200],
                                                              time.strftime('%H:%M', time.localtime(float(o.get('start') or 0))), str(o.get('why'))[:120]))
    records.pool_event(pool, 'hold', what='taken over by hand', kind=kind, why=str(why)[:200], by=BY_HAND, was=o.get('auto') or 'refused')
    return 'taken over'


def close_hold(pool, kind, by):
    pool = Path(pool)
    try:
        o = json.loads((pool / ('hold.' + kind)).read_text())
        start = float(o['start'])
    except (OSError, ValueError, KeyError, TypeError):
        return False
    end = time.time()
    try:
        (pool / 'holds').mkdir(exist_ok=True)
        dst = pool / 'holds' / ('%s-%d-%d.json' % (kind, start, end))
        os.rename(pool / ('hold.' + kind), dst)
    except OSError:
        return False
    _cache.pop(str(pool), None)
    try:                                            # who ended it, for the record and for repeated()
        tmp = dst.with_name('.' + dst.name)
        tmp.write_text(json.dumps(dict(o, end=end, closed_by=str(by))))
        os.replace(tmp, dst)
    except OSError:
        pass
    note(pool, '%s HOLD %s is over after %.0f min: sessions start again' % (by, kind, (end - start) / 60))
    records.pool_event(pool, 'hold', what='close', kind=kind, by=str(by), minutes=(end - start) / 60)
    return True


def kind_of(h):
    """Which hold this is, for a status line: who lifts it."""
    if by_hand(h):
        return 'by hand: it stays until it is lifted by hand'
    auto = (h or {}).get('auto')
    return 'automatic, %s: %s' % (auto or 'refused', 'lifted when the login is renewed' if auto == 'login' else 'lifted by a probe when the account answers')


def refusing(pool):
    """The kinds held because their account does not work (a hold for a login that ends soon is not one of them)."""
    return {k for k in held(pool) if (active(pool, k) or {}).get('auto') != 'login'}


# ---------------------------------------------------------------- sessions that end without having worked
# The defaults were measured on the archived sessions of two pools (tests/more/_calibrate.py; SCENE.md has the numbers).
STREAK = int(os.environ.get('PILOT_HOLD_STREAK', '6'))             # different tasks in a row ...
STREAK_MIN = float(os.environ.get('PILOT_HOLD_STREAK_MIN', '10'))  # ... within this many minutes
REPEAT_MIN = 30.0


def worked(kind, events, head=65536):
    """True when the event stream of a session shows that its model did something: a finished item or turn of a
    Codex session, a message of the model in a Claude session. It looks at what happened, not at any wording."""
    try:
        with open(events, 'rb') as f:
            text = f.read(head)
            if f.read(1):
                return True                         # more than a refusal ever writes
    except OSError:
        return False
    if kind == 'codex':
        return b'"item.completed"' in text or b'"turn.completed"' in text
    for line in text.split(b'\n'):
        if (b'"type":"assistant"' in line or b'"type": "assistant"' in line) and b'<synthetic>' not in line:
            return True
    return False


def _tail(path, size=6000):
    try:
        with open(path, 'rb') as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - size))
            lines = f.read().decode('utf-8', 'replace').split('\n')
    except OSError:
        return []
    return [x for x in (lines[1:] if n > size else lines) if x.strip()]


def streak(lines, now, need=None, minutes=None):
    """The tasks of the last unbroken run of sessions that ended without work (newest first), from the lines of the
    pool's log of endings: 'time who Q|W task'. The run is broken by a session that worked and by a gap of `minutes`."""
    need, minutes = need or STREAK, minutes or STREAK_MIN
    names = []
    for line in reversed(lines):
        x = line.split(None, 3)
        if len(x) < 4 or x[2] != 'Q':
            break
        try:
            if now - float(x[0]) > minutes * 60:
                break
        except ValueError:
            break
        if x[3] not in names:
            names.append(x[3])
    return names


def ended(pool, kind, ok, who, name, now=None):
    """Every node tells here how each session of a kind ended: ok (the model did something) or not. Returns a
    sentence when the last STREAK different tasks, over the whole pool, all ended without work: the caller opens a
    hold. The log POOL/holds/ends.KIND.log grows only by the endings without work and the ending that breaks a run."""
    pool = Path(pool)
    p = pool / 'holds' / ('ends.%s.log' % kind)
    now = now or time.time()
    lines = _tail(p)
    if ok and not (lines and lines[-1].split(None, 3)[2:3] == ['Q']):
        return None
    try:
        (pool / 'holds').mkdir(exist_ok=True)
        fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        os.write(fd, ('%.1f %s %s %s\n' % (now, who, 'W' if ok else 'Q', name)).encode())
        os.close(fd)
    except OSError:
        return None
    if ok:
        return None
    names = streak(lines + ['%.1f %s Q %s' % (now, who, name)], now)
    if len(names) < STREAK:
        return None
    return '%d %s sessions in a row ended without a step of work within %.0f min (the last: %s)' % (len(names), kind, STREAK_MIN, name)


def repeated(pool, kind):
    """True when the open hold of this kind is a streak hold that follows, within REPEAT_MIN minutes, a streak hold
    that a probe had closed: the account answers, and sessions still end without work."""
    pool = Path(pool)
    h = active(pool, kind, fresh=True) or {}
    if h.get('auto') != 'streak':
        return False
    try:
        names = os.listdir(pool / 'holds')
    except OSError:
        return False
    for n in names:
        m = re.match(r'%s-(\d+)-(\d+)\.json$' % kind, n)
        if m and 0 <= float(h.get('start') or 0) - float(m.group(2)) < REPEAT_MIN * 60:
            try:
                o = json.loads((pool / 'holds' / n).read_text())
            except (OSError, ValueError):
                continue
            if o.get('auto') == 'streak' and o.get('closed_by') == 'probe':
                return True
    return False


# ---------------------------------------------------------------- the Claude login
CLAUDE_LOGIN = Path(os.environ.get('PILOT_CLAUDE_LOGIN') or SITE.claude_login)
CLAUDE_MAX = 45.0          # minutes of login a session of ordinary length asks for: the warning below names the time from which those wait
CLAUDE_FULL = CLAUDE_MAX + 5       # a login hold is lifted when the login lasts this long again, and as long as the session it was opened for needs
CLAUDE_WARN = float(os.environ.get('PILOT_CLAUDE_WARN_MIN', '75'))     # the warning comes this long before the login ends
_login = [0.0, None]


def claude_expiry():
    """When the access token of the Claude login ends (epoch seconds), or None when it cannot be read. Read at most
    every 20 s; nothing secret is kept."""
    now = time.time()
    if now - _login[0] > 20:
        try:
            _login[1] = float(json.loads(CLAUDE_LOGIN.read_text())['claudeAiOauth']['expiresAt']) / 1000
        except (OSError, ValueError, KeyError, TypeError):
            _login[1] = None
        _login[0] = now
    return _login[1]


def claude_left(now=None):
    """Minutes until the Claude login ends, or None."""
    e = claude_expiry()
    return None if e is None else (e - (now or time.time())) / 60


def claude_need(task, now=None):
    """Minutes of login a Claude session must have when it starts or starts again: the time it has left (to its hard
    end, the grace included) and two more, 5 at least. No upper bound: the copy of the login a session gets cannot
    be renewed, so a session of three hours that starts on a login of one hour is cut off after that hour. A session
    that asks for more than a new login lasts (about eight hours) waits for ever, and the hold says what it asks."""
    left = max(45.0, float(task.get('hard') or 0) - (now or time.time()))
    return max(5.0, left / 60 + 2)


def login_enough(h, left):
    """Is the login long enough again for a login hold to end? It lasts CLAUDE_FULL minutes, and what the session
    that opened the hold asked for (`need` of the hold): else the hold would close and open again at once."""
    try:
        need = float((h or {}).get('need') or 0)
    except (TypeError, ValueError):
        need = 0.0
    return left is not None and left >= max(CLAUDE_FULL, need)


def lets(pool, task, now=None):
    """True when a task may start although a hold of its kind is open: only a Claude session during a login hold,
    when the login still lasts long enough for it."""
    h = active(pool, task.get('kind'))
    if not h:
        return True
    if task.get('kind') != 'claude' or h.get('auto') != 'login':
        return False
    left = claude_left(now)
    return left is not None and left >= claude_need(task, now)


def login_watch(pool, by, live=True):
    """Called every few seconds by every node and by the supply. Lifts a login hold when the login has been renewed,
    and writes one warning per expiry time, CLAUDE_WARN minutes before it (the first caller writes it: the marker
    file is created exclusively)."""
    pool = Path(pool)
    left, e = claude_left(), claude_expiry()
    if left is None:
        return None
    h = active(pool, 'claude')
    if h and h.get('auto') == 'login' and not by_hand(h) and login_enough(h, left):
        close_hold(pool, 'claude', by)
        return 'renewed'
    if live and 0 < left < CLAUDE_WARN:
        try:
            (pool / 'holds').mkdir(exist_ok=True)
            os.close(os.open(pool / 'holds' / ('warn-claude-%d' % (e // 60)), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except OSError:
            return None
        note(pool, '%s claude login: it ends at %s, in %.0f min. A Claude session starts only while the login covers all the time it has '
                   'left: longer ones wait already, and from %s on those of %.0f minutes too (their clocks stand still) until the login of '
                   'the Claude account is renewed' % (
                       by, time.strftime('%H:%M', time.localtime(e)), left, time.strftime('%H:%M', time.localtime(e - CLAUDE_MAX * 60)), CLAUDE_MAX))
        return 'warned'
    return None


# ---------------------------------------------------------------- the probe
HERE = Path(__file__).resolve().parent.parent           # the install root
B = siteconf.HOME


def probe(pool, kind, model=None):
    """Ask the account one word, inside the sandbox, with a login copy of its own. Returns 'ok', 'refused: ...' or
    'unclear: ...'. Closes the hold on 'ok', unless a person holds it (by_hand): then the answer is only said. A test
    pool (file fake_refuse present or absent) answers without a model."""
    pool = Path(pool)
    h = active(pool, kind, fresh=True) or {}
    if kind == 'claude' and h.get('auto') == 'login':     # nothing to ask: the login's expiry time says it
        left = claude_left()
        res = 'ok' if login_enough(h, left) else 'refused: the login lasts %s more minutes' % ('?' if left is None else '%.0f' % left)
    elif (pool / 'fake').exists() or os.environ.get('PILOT_FAKE'):
        res = 'refused: stand-in' if (pool / 'fake_refuse').exists() else 'ok'
    else:
        d = pool / 'holds' / ('probe-%s-%d' % (kind, time.time()))
        for s in ('work', 'home', 'cache', 'log'):
            (d / s).mkdir(parents=True, exist_ok=True)
        box = [str(c2vtree.find('box.sh')), str(d / 'work'), str(d / 'home'), str(d / 'cache')]
        ask = 'Reply with the single word OK and nothing else.'
        try:
            if kind == 'codex':
                auth = json.loads(Path(SITE.codex_login).read_text())
                auth['tokens']['refresh_token'] = ''                 # a session can never renew or change the real login
                fd = os.open(d / 'home' / 'auth.json', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                os.write(fd, json.dumps(auth).encode())
                os.close(fd)
                (d / 'home' / 'config.toml').write_text(
                    'model = "%s"\nmodel_reasoning_effort = "low"\napproval_policy = "never"\nsandbox_mode = "danger-full-access"\n\n'
                    '[projects."%s/work"]\ntrust_level = "trusted"\n' % (model or SITE.codex_model, B))
                cmd = box + ['codex', 'exec', '--dangerously-bypass-approvals-and-sandbox', '--skip-git-repo-check', '-C', B + '/work', '--json', '-']
            else:
                py = SITE.blender_py
                p = subprocess.run([py if os.path.exists(py) else sys.executable, str(c2vtree.find('mkchome.py')), str(d / 'home'), '--min-minutes', '5'],
                                   capture_output=True, text=True)
                if p.returncode:
                    return 'unclear: no login copy (%s)' % (p.stdout + p.stderr).strip()[-120:]
                cmd = box + ['claude', '-p', '--model', SITE.claude_model, '--no-session-persistence', '--dangerously-skip-permissions',
                             '--output-format', 'stream-json', '--verbose', '--tools', 'Read']
            env = dict(os.environ)
            env.pop('BOX_KIT', None)
            env.pop('BOX_RO', None)
            # the probe is one short call (four minutes at most, a tool that only reads): its cache write at the lower price
            askmod.cache_env(dict(kind=kind, tools='Read', minutes=4, grace=0, cache_5m=True), env)
            with open(d / 'log' / 'events.jsonl', 'w') as out, open(d / 'log' / 'stderr.txt', 'w') as err:
                p = subprocess.run(['timeout', '-k', '10', '240'] + cmd, input=ask, text=True, stdout=out, stderr=err, env=env)
            text = (d / 'log' / 'events.jsonl').read_text(errors='replace')[-30000:]
            errt = (d / 'log' / 'stderr.txt').read_text(errors='replace')[-5000:]
            bad = None
            for line in text.split('\n'):
                if ('"type":"error"' in line or 'turn.failed' in line or '"is_error":true' in line) and refused(line):
                    bad = refused(line)
            bad = bad or refused(errt)
            if bad:
                res = 'refused: ' + bad
            elif p.returncode == 0 and ('turn.completed' in text or '"is_error":false' in text):
                res = 'ok'
            else:
                res = 'unclear: rc %s %s' % (p.returncode, re.sub(r'\s+', ' ', (errt or text)[-160:]))
        finally:
            for name in ('auth.json', '.credentials.json'):          # the login copy is blanked after use
                q = d / 'home' / name
                try:
                    if q.exists():
                        q.write_text('{}')
                except OSError:
                    pass
    if res == 'ok' and by_hand(active(pool, kind, fresh=True)):       # (read again: it may have been taken over meanwhile)
        res = 'ok, and the hold stays: it was opened by hand and is lifted by hand only (hold.py POOL close %s)' % kind
    elif res == 'ok' and repeated(pool, kind):
        res = 'ok, but sessions keep ending without a step of work: the hold stays until it is closed by hand (hold.py POOL close %s)' % kind
        note(pool, 'probe: the %s account answers, and sessions of that kind still end without a step of work. Their hold is not lifted '
                   'by a probe any more: look at a session log, then `hold.py POOL close %s`' % (kind, kind))
    elif res == 'ok':
        close_hold(pool, kind, 'probe')
    try:
        (pool / 'holds').mkdir(exist_ok=True)
        with open(pool / 'holds' / 'probes.log', 'a') as f:
            f.write('%s %s %s\n' % (time.strftime('%F %T'), kind, res))
    except OSError:
        pass
    return res


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    pool, what = Path(sys.argv[1]).resolve(), sys.argv[2]
    if what == 'status':
        now = time.time()
        for k, s, e in sorted(_load(pool, True), key=lambda x: x[1]):
            print('%-6s %s -> %s  %.0f min%s' % (k, time.strftime('%m-%d %H:%M:%S', time.localtime(s)),
                                               time.strftime('%H:%M:%S', time.localtime(e)) if e else 'OPEN', ((e or now) - s) / 60,
                                               '' if e else '  (%s) why: %s' % (kind_of(active(pool, k)), (active(pool, k) or {}).get('why'))))
        if not _load(pool):
            print('no holds')
        left = claude_left()
        print('claude login: %s' % ('cannot be read' if left is None else 'ends in %.0f min' % left))
        import horizon                              # (it reads this module: imported here, not above)
        for line in horizon.status(pool):           # what was said ahead about a login that still ends at that time
            print(line)
    elif what == 'open' and len(sys.argv) >= 4 and sys.argv[3] in KINDS:
        ok = hold_by_hand(pool, sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else 'by hand')
        if ok in ('opened', 'taken over'):
            records.pool_event(pool, 'hand', what='hold on %s sessions %s by hand: %s' % (sys.argv[3], ok, sys.argv[4] if len(sys.argv) > 4 else ''))
        print({'opened': 'opened: it stays until it is closed by hand', 'taken over': 'a hold of this kind was open: it is held by hand now and stays until it is closed by hand',
               'held by hand already': 'a hold of this kind is open already, by hand'}.get(ok, 'the hold could not be written'))
    elif what == 'close' and len(sys.argv) >= 4 and sys.argv[3] in KINDS:
        ok = close_hold(pool, sys.argv[3], 'by-hand')
        if ok:
            records.pool_event(pool, 'hand', what='hold on %s sessions lifted by hand' % sys.argv[3])
        print('closed' if ok else 'no open hold of this kind')
    elif what == 'probe' and len(sys.argv) >= 4 and sys.argv[3] in KINDS:
        print(probe(pool, sys.argv[3]))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
