#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Node agent, version 2. One per Slurm job; it runs on a compute node (with or without GPUs) and pulls work.

    python3 node/agent.py POOL MINUTES

POOL is either one run folder (it has q/) or a pool folder whose runs.txt lists run folders, one per line; the
list is read again every few seconds, so runs can join a pool while nodes are already up. In every run:

  RUN/q/todo/g_NAME.json, c_NAME.json   a session or a code task (g = needs a GPU, c = does not), written by that
                                        run's scheduler; claimed by an atomic rename into RUN/q/run/NAME@NODE; the
                                        result record goes to RUN/q/done/NAME.json
  RUN/farm/todo/                        chunks of frames; once RUN/farm/open exists, GPUs without sessions run farm
                                        workers (pworker.py) until that queue is empty

What version 2 adds to the pilot's agent:
  - kinds of task: codex (a Codex session), claude (a Claude session, same sandbox), cmd (a shell command);
  - several sessions share one GPU (PILOT_MAXPG, default 6: in the pilot the GPUs of session nodes were idle 85 to
    100 % of the time), and they are put together, PILOT_PACK to a GPU, from the start (round 3: half of the GPU
    hours of the night of six scenes were idle, and the GPUs left whole go to frames); a task marked excl gets a
    GPU to itself (timing tests), and so does a farm worker;
  - a task marked web (a research session) may search and read the open web; no other session can;
  - a session that dies within two minutes of its start (login, network, rate limit) is started again, twice at most;
  - when this node is told to stop (time limit, cancel, preemption) its running tasks go back to the queue, and
    tasks held by a node whose heartbeat has stopped are taken back by any other node; a restarted session finds
    the files of the earlier attempt in its work folder and is told so;
  - the login copy of a finished session is blanked at once;
  - free space of the user's home is watched (nothing here writes to it; this is a tripwire) and reported.
Standard library only."""
from contextlib import contextmanager, ExitStack
import fcntl
import shutil
import tempfile
import json
import os
import random
import re
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

POOL = Path(sys.argv[1]).resolve()
MINUTES = float(sys.argv[2])
HERE = Path(__file__).resolve().parent.parent           # the install root (this file is in its folder node/)
JOB = os.environ.get('SLURM_JOB_ID', str(os.getpid()))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import release  # noqa: E402
import runnames  # noqa: E402
import siteconf  # noqa: E402  (this cluster's paths, read from the site file)
import flow
import ahead
import fq  # noqa: E402  (the farm queue: a node returns the chunks of dead workers)
import hold  # noqa: E402  (a pool-wide hold while an account refuses work)
import ask  # noqa: E402  (a judge whose pictures are inside its first message)
import records  # noqa: E402  (the film's event file; GPU use per process)
import usage  # noqa: E402  (the requests of a Codex session, counted once when it ends)
import passfit  # noqa: E402  (does a further pass of a session fit the time that is left, and the clock it is told)
import idle as leave  # noqa: E402  (when nothing is left for this node in the pool; `idle` is a name of the main loop)
import failure  # noqa: E402  (what the record of a failed task says of its end)
HPOOL = POOL.parent if (POOL / 'q').is_dir() else POOL      # the pool folder: where the holds are kept
ME = os.environ.get('PILOT_NODE_NAME') or '%s-%s' % (socket.gethostname(), JOB)      # the name is given only in tests
T_END = time.time() + MINUTES * 60 - 90
MAXPG = int(os.environ.get('PILOT_MAXPG', '6'))        # sessions on one GPU at most
MAXCPU = int(os.environ.get('PILOT_MAXCPU', '60'))     # sessions that need no GPU
MAXCLAUDE = int(os.environ.get('PILOT_MAXCLAUDE', '8'))  # Claude sessions on this node at once
RESERVE = int(os.environ.get('PILOT_RESERVE', '2'))    # GPUs kept free of farm workers while a run still has sessions to come
PACK = int(os.environ.get('PILOT_PACK', '4'))          # sessions put together on one GPU
PACK_ALWAYS = os.environ.get('PILOT_PACK_ALWAYS', '1') == '1'   # ... from the start (otherwise only while frames wait or are due)
FAKE = os.environ.get('PILOT_FAKE', '')
FARM_ONLY = bool(os.environ.get('PILOT_FARM_ONLY'))    # a job that may be preempted: frames and code tasks, no sessions
HOME_MIN = float(os.environ.get('PILOT_HOME_MIN_GB', '1.0'))
DEAD_AFTER = 120.0                                     # seconds without a heartbeat before a node counts as gone
LEASE_STALE = 45.0                                     # seconds without a scheduler heartbeat before another node starts one
NO_HOST = bool(os.environ.get('PILOT_NO_HOST'))        # this node never runs a scheduler
TEST_RETRY = bool(os.environ.get('PILOT_TEST_RETRY'))  # plumbing tests: try the quick-restart path with stand-in sessions
SITE = siteconf.site()
siteconf.pinned(HPOOL)                                 # a pool keeps the site file it was made with
BL, NV = SITE.blender, SITE.gpu_cache                  # Blender's folder; where its GPU compute cache is kept
PY = SITE.blender_py
BW = SITE.bwrap
B = siteconf.HOME                                      # the home a session sees inside the sandbox
LIMIT = re.compile(r'rate.?limit|\b429\b|overloaded|too many requests|quota|usage limit', re.I)
TOPUP_NOTE = ('NOTE: you have already worked on this task in an earlier pass and stopped early. %d minutes of your time '
              'are left, and unused time is lost. Your files are in ~/work as you left them. First copy what works to a '
              'safe place (for example `cp -r ~/work/out /tmp/out_safe`), so that you can go back if a change breaks '
              'it. Then use the time: read your own notes, look again at the picture the judges will see, pick the '
              'weakest thing in it, improve it, check it on a picture, and repeat. Stop only when `timeleft` shows '
              'under 3 minutes, and leave the files in a working state. The task follows.\n\n')
REVIEW_NOTE = ('NOTE: you have already worked on this task and handed in; your files are in ~/work as you left them. '
               'This is review pass %d of at most %d, and there is no deadline. First copy what works to a safe place '
               '(for example `cp -r ~/work/out /tmp/out_safe`). Then look at your result as a stranger would, on '
               'pictures: the whole frame first, then 1:1 crops, then what moves. Write down the three weakest things '
               'you see, the ones that would give the picture away on a cinema screen, and deal with each: change it, '
               'check it on a picture, keep the change only if the picture is better. If, after looking honestly, '
               'nothing is weak any more, say so in your notes and hand in again without changes. Leave the files '
               'in a working state. The task follows.\n\n')
TEST_TOPUP = os.environ.get('PILOT_TEST_TOPUP') == '1'
HOLD_IDLE = float(os.environ.get('PILOT_HOLD_IDLE_MIN', '10'))   # minutes a GPU node stays without work while a hold is open; 0: it stays
FARM_STAY = float(os.environ.get('PILOT_FARM_STAY_MIN', '12'))   # a frames-only node without work stays while a farm is forecast within so many minutes (the supply gives the lead it ordered the node with)
FARM_OVERDUE = float(os.environ.get('PILOT_FARM_OVERDUE_MIN', '20'))   # ... or was forecast and is late by no more than so many


def log(*a):
    print(time.strftime('%H:%M:%S'), 'agent', *a, flush=True)


def gpus():
    if FAKE and os.environ.get('PILOT_TEST_GPUS'):   # plumbing tests on a node without GPUs: stand-in sessions on N pretend GPUs
        return list(range(int(os.environ['PILOT_TEST_GPUS'])))
    try:
        out = subprocess.run(['nvidia-smi', '--query-gpu=index', '--format=csv,noheader'], capture_output=True, text=True, timeout=60).stdout
        return [int(x) for x in out.split()]
    except Exception:
        return []


def write_json(path, obj):
    tmp = path.with_name('.' + path.name + '.' + ME)
    tmp.write_text(json.dumps(obj))
    os.replace(tmp, path)


from fileio import read_json


GPUS = gpus()
on_gpu = {g: set() for g in GPUS}        # (run, name) of the tasks on each GPU
excl = set()                             # GPUs held by a task that wants the GPU to itself
workers = {}                             # gpu -> dict(proc, wid, log, farm)
rejected = set()                         # GPUs whose farm worker gave up
fails = {}
running = {}                             # (run, name) -> dict(proc, task, gpus, start, file, fh, run, tries, retry_at)
scheds = {}                              # run folder -> the scheduler process this node hosts for it
n_cpu = 0
stopping = False
home_free = None
alarms = {}
claude_wait = [0.0]                      # no new Claude session before this time (its login could not be copied)


poll_runs = None


def runs():
    if poll_runs is not None:
        return poll_runs
    out = leave.listed(POOL)
    accepted, batch = [], {}
    for run in out:
        try:
            release.verify(run, batch=batch)
        except release.Mismatch as exc:
            alarm('release-' + run.name, str(exc))
        else:
            accepted.append(run)
    return accepted


from idle import ended


def starts_lately(run, lease, terms, now):
    """How often the scheduler of a run was started without getting anywhere: its terms of the last six hours that
    are newer than the last time a person let the run go on (gate.py --resume leaves previous-block.json with the
    time of the stop, redo.py a folder redo-*). Every start is a term: a run that stops to wait and is released, a
    run that is taken back to a stage, and a long run handed from node to node all collect terms without anything
    being wrong, and must not be failed for it; a scheduler that dies at every start collects twelve within minutes."""
    since = now - 6 * 3600
    for p in [run / 'previous-block.json'] + sorted(run.glob('redo-*')):
        try:
            since = max(since, p.stat().st_mtime)
        except OSError:
            pass
    n = 0
    for t in terms:
        try:
            n += (lease / ('term-%06d' % t)).stat().st_mtime > since
        except OSError:
            pass
    return n


def driver(name):
    """The file of a run's scheduler. RUN/sched.json names it by its bare file name (`sched.py`, `film.py`); it is in
    the root or in a folder of the install. A name the install does not have gives the path it always gave (in the
    root), so the start fails where it did before: in the child, not in this agent."""
    return c2vtree.find(name) if c2vtree.has(name) else HERE / name


def host():
    """Run the scheduler of every run that has none: at the first start, or when the node that ran it went away.
    The next term file is created with O_EXCL, so one node wins; a scheduler that finds a newer term stops."""
    now = time.time()
    for run, p in list(scheds.items()):
        rc = p.poll()
        if rc is not None:
            log('scheduler of', Path(run).name, 'ended rc', rc)
            del scheds[run]
    if stopping or FARM_ONLY or NO_HOST or T_END - now < 600:
        return
    for run in runs():
        spec = read_json(run / 'sched.json')
        if not spec or ended(run) or str(run) in scheds:
            continue
        lease = run / 'lease'
        try:
            lease.mkdir(exist_ok=True)
            hb = read_json(lease / 'hb')
            if hb and now - hb.get('t', 0) < LEASE_STALE:
                continue                               # its scheduler is alive
            terms = sorted(int(n[5:]) for n in os.listdir(lease) if re.match(r'term-\d+$', n))
            if terms and now - (lease / ('term-%06d' % terms[-1])).stat().st_mtime < LEASE_STALE:
                continue                               # one is just starting
            starts = starts_lately(run, lease, terms, now)
            if starts >= 12:
                alarm('sched-' + run.name, 'the scheduler of %s was started %d times: giving up' % (run.name, starts))
                (run / 'failed.flag').write_text('the scheduler was started %d times' % starts)
                continue
            term = (terms[-1] if terms else 0) + 1
            fd = os.open(lease / ('term-%06d' % term), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, ME.encode())
            os.close(fd)
        except OSError:
            continue                                   # another node was faster, or the file system hiccupped
        lf = open(run / 'sched.out', 'a')
        scheds[str(run)] = subprocess.Popen([PY, '-u', str(driver(spec.get('script', 'sched.py'))), str(run), '--term', str(term)],
                                            stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
        log('scheduler of', run.name, 'started here, term', term)


def alarm(key, text, every=600):
    now = time.time()
    if now - alarms.get(key, 0) < every:
        return
    alarms[key] = now
    log('ALARM', text)
    try:
        with open(POOL / 'alarm.log', 'a') as f:
            f.write('%s %s %s\n' % (time.strftime('%F %T'), ME, text))
    except OSError:
        pass


def load(g):
    if g in workers or g in excl:
        return MAXPG
    return len(on_gpu[g])


def n_claude():
    return sum(1 for r in running.values() if r['task']['kind'] == 'claude')


def fresh_work(d, previous=None):
    work = Path(tempfile.mkdtemp(prefix='attempt-', dir=d))
    shutil.copytree(previous or d / 'inputs', work, dirs_exist_ok=True, symlinks=True)
    if previous:
        (d / (work.name + '.parent')).write_text(previous.name)
    return work


def command(task, d, work):
    """The command line of a session or code task, to be run inside the sandbox; and how its streams are wired."""
    box = [str(c2vtree.find('box.sh')), str(work), str(d / 'home'), str(d / 'cache')]
    kind = task['kind']
    if kind == 'cmd':
        if task.get('proof'):
            return flow.command(box, task), 'cmd'
        return box + ['bash', '-c', task['cmd']], 'cmd'
    if FAKE:
        if kind == 'codex' and (HPOOL / 'fake_refuse').exists():      # plumbing test of the hold: the account refuses work
            return ['bash', '-c', 'echo \'{"type":"error","message":"You hit your spend cap set by the owner of your workspace."}\'; exit 1'], 'session'
        return box + [B + '/blender/4.5/python/bin/python3.11', B + '/kit/fake.py'], 'session'
    if kind == 'codex':
        cmd = box + ['codex'] + (['--search'] if task.get('web') else []) + ['exec', '--dangerously-bypass-approvals-and-sandbox',
                                                                            '--skip-git-repo-check', '-C', B + '/work', '--json']
        for im in task.get('images', []):
            cmd += ['-i', B + '/work/' + im]
        if task.get('schema'):
            cmd += ['--output-schema', B + '/work/' + task['schema']]
        return cmd + ['-o', B + '/work/' + task.get('answer', 'LAST_MESSAGE.txt'), '-'], 'session'
    if kind == 'claude':
        cmd = box + ['claude', '-p', '--model', task.get('model', SITE.claude_model), '--no-session-persistence',
                     '--dangerously-skip-permissions', '--output-format', 'stream-json', '--verbose']
        if task.get('effort'):
            cmd += ['--effort', task['effort']]
        if task.get('schema'):
            cmd += ['--json-schema', (d / 'work' / task['schema']).read_text()]
        if inline(task):                                # its one message arrives as stream-json, pictures inside (ask.py)
            cmd += ['--input-format', 'stream-json']
        if task.get('tools') is not None:
            cmd += ['--tools', task['tools']]
        elif task.get('web'):                           # a research session: the only kind that reads the open web
            cmd += ['--disallowedTools', 'Agent']
        else:
            cmd += ['--disallowedTools', 'Agent', 'WebFetch', 'WebSearch']
        return cmd, 'session'
    raise ValueError('unknown kind %r' % kind)


def inline(task):
    """A Claude session whose task names pictures gets them inside its first message, and no tool to open files."""
    return task['kind'] == 'claude' and bool(task.get('images')) and not FAKE


def session_input(task, d, work, prompt, suffix):
    """What a session reads as its standard input: its prompt file, or, for a judge whose pictures go inside the
    message, that message in a file without a name on this node (two pictures are megabytes: it is not kept; what
    is kept is the receipt log/sent[.N].json, which ballot() checks)."""
    if not inline(task):
        return open(prompt)
    line, receipt = ask.first_message(Path(prompt).read_text(), work, task['images'], max_px=int(task.get('max_px') or ask.MAX_PX))
    f = tempfile.TemporaryFile()
    f.write(line.encode())
    f.flush()
    f.seek(0)
    write_json(d / 'log' / ('sent%s.json' % suffix), receipt)
    return f


def login_covers(task, now):
    """False when the Claude login expires before this session could end: the session waits (a hold of the kind
    'login': sessions the login still covers go on, the clocks of the others stand still, hold.py). Asked before
    every start of a session, a second pass and a new try included: what counts is the time the session has left.
    A login whose expiry time cannot be read covers nothing: the session would start on a copy nobody can vouch for."""
    left, need = hold.claude_left(), hold.claude_need(task, now)
    if left is not None and left >= need:
        return True
    why = ('the expiry time of the login cannot be read; session %s needs %.0f minutes' % (task.get('name'), need) if left is None else
           'the login lasts %.0f more minutes; session %s needs %.0f' % (left, task.get('name'), need))
    if hold.open_hold(HPOOL, 'claude', why, ME, auto='login', need=need):
        log('HOLD claude sessions that the login does not cover')
    return False


def leaves(run):
    """What the tasks of this run are given leave for, as variables of their environment; {} for a run without such
    a key. Config `assets`: the scene's code may take pictures and models from the library of external material
    (~/assets). A scene is told so in words; a library of the kit that would reach for that material by itself
    reads this variable, and without it makes its own by code."""
    try:
        cfg = json.loads((Path(run) / 'config.json').read_text())
    except (OSError, ValueError):
        cfg = None
    return {'C2V_ASSETS_ALLOWED': '1'} if isinstance(cfg, dict) and cfg.get('assets') else {}


def launch(key, task, fname, mine, run, tries=0, topup=0):
    release.verify_task(run, task)
    identity = (run / 'q/run' / fname).stat()
    d = Path(task['dir'])
    (d / 'log').mkdir(parents=True, exist_ok=True)
    left = max(45, int(task['hard'] - time.time()))
    previous = running[key]['work'] if topup else None
    work = fresh_work(d, previous)
    if (work / 'ROLE').read_text().startswith(('builder ', 'integrator', 'round2 ')):
        # Live collaborators may read draft modules. No evidence reader follows this link.
        link = work.with_suffix('.live')
        link.symlink_to(work.name)
        os.replace(link, d / 'draft')
    (work / 'DEADLINE').write_text(str(int(task['deadline'])))
    env = dict(os.environ)
    env['CUDA_VISIBLE_DEVICES'] = ','.join(str(g) for g in mine) if mine else '-1'
    env.pop('BOX_PROOF', None)
    proof = flow.prepare(run, task, work, run / 'q/run' / fname) if task.get('proof') and task['kind'] == 'cmd' else None
    if proof:
        env['BOX_PROOF'] = str(proof)
    env.pop('BOX_RO', None)
    env.pop('BOX_KIT', None)
    if task.get('ro'):
        env['BOX_RO'] = ' '.join(task['ro'])
    if task.get('kit'):
        env['BOX_KIT'] = task['kit']
    env.pop('C2V_ASSETS_ALLOWED', None)
    env.update(leaves(run))                             # config `assets`: the leave to take from the library; nothing without the key
    ask.cache_env(task, env)                            # a short Claude call writes its cache at the five-minute price
    if task['kind'] == 'codex' and not FAKE and (d / 'home' / 'config.toml').exists():
        if not hold.session_login(d / 'home'):          # the login as it is now, not the copy made with the run
            log('the login of', task['name'], 'was not renewed: it starts with its prepared copy')
    if task['kind'] == 'claude' and not FAKE:
        p = subprocess.run([PY, str(c2vtree.find('mkchome.py')), str(d / 'home'), '--min-minutes', str(hold.claude_need(task))],
                           capture_output=True, text=True)
        if p.returncode:
            raise RuntimeError('claude login: ' + (p.stdout + p.stderr).strip()[-200:])
    cmd, wiring = command(task, d, work)
    suffix = '' if not tries and not task.get('attempt') else '.%d' % (tries + 10 * int(task.get('attempt', 0)))
    if wiring == 'session':
        prompt = d / 'PROMPT.md'
        if topup:
            note = passfit.review_note(topup, int(task.get('topup') or 1), task, running[key].get('window', 0.0), time.time(), REVIEW_NOTE) \
                if task.get('nolimit') else TOPUP_NOTE % max(1, int((task['deadline'] - time.time()) / 60))
            (d / 'PROMPT.topup.md').write_text(note + prompt.read_text())
            prompt = d / 'PROMPT.topup.md'
        fh = [session_input(task, d, work, prompt, suffix), open(d / 'log' / ('events%s.jsonl' % suffix), 'w'),
              open(d / 'log' / ('stderr%s.txt' % suffix), 'w')]
        io = dict(stdin=fh[0], stdout=fh[1], stderr=fh[2])
    else:
        fh = [open(d / 'log' / ('out%s.txt' % suffix), 'w')]
        io = dict(stdin=subprocess.DEVNULL, stdout=fh[0], stderr=subprocess.STDOUT)
    proc = subprocess.Popen(['timeout', '-k', '10', str(left)] + cmd, env=env, start_new_session=True, **io)
    old = running.get(key, {})
    running[key] = dict(proc=proc, task=task, proof=proof, gpus=mine, start=time.time(), first=old.get('first', time.time()), file=fname, fh=fh, claim_stat=old.get('claim_stat', identity),
                        run=run, work=work, previous=previous, tries=tries, retry_at=None, suffix=suffix, topups=topup, passes=old.get('passes', []))
    if topup and 'handed' in old:                    # a failed extra pass restores this earlier hand-in
        running[key]['handed'] = old['handed']
    for g in mine:
        on_gpu[g].add(key)
        if task.get('excl'):
            excl.add(g)
    log('start', run.name + '/' + task['name'], task['kind'], 'gpus', mine, 'left', left, 's', ('try %d' % (tries + 1)) if tries else '',
        ('attempt %d' % (task['attempt'] + 1)) if task.get('attempt') else '')
    records.event(run, 'start', task=task['name'], kind=task['kind'], node=ME, gpus=len(mine), left=left, attempt=int(task.get('attempt', 0)),
                  **{'try': tries + 1, 'topup': topup})
    try:                                                # which invocation worked in which copy: the usage tool tells kept from void by it
        with open(d / 'log' / 'passes.jsonl', 'a') as f:
            f.write(json.dumps(dict(t=time.time(), suffix=suffix, work=work.name, previous=previous.name if previous else None, node=ME)) + '\n')
    except OSError:
        pass


def after_session(r):
    """Things done outside the sandbox when a session has ended: the answer of a Claude judge, and the login copy."""
    task, d = r['task'], Path(r['task']['dir'])
    extra, err = {}, ''
    try:
        err = (d / 'log' / ('stderr%s.txt' % r['suffix'])).read_text(errors='replace')[-20000:]
        extra['limit_lines'] = len([1 for line in err.split('\n') if LIMIT.search(line)])
    except OSError:
        pass
    if task['kind'] == 'codex':                     # what the service said in the event stream (stderr stays empty)
        msg = hold.refused_in_events(d / 'log' / ('events%s.jsonl' % r['suffix']))
        if msg:
            extra['refused'] = msg
            extra['limit_lines'] = extra.get('limit_lines', 0) + 1
        else:                                       # it ended before its first event because its login was not accepted
            try:
                quiet = (d / 'log' / ('events%s.jsonl' % r['suffix'])).stat().st_size == 0
            except OSError:
                quiet = True
            if quiet and hold.login_failed(err):
                extra['refused'] = 'login: ' + hold.login_failed(err)
        try:                                        # what the session used, by its requests: a turn that was cut is in it too
            req = usage.session_requests(d)         # (the event file's finished turns are not; report.py reads this)
            if req:
                extra['requests'] = req
        except Exception as e:
            log('requests of', task['name'], 'not read:', repr(e))
    if task['kind'] == 'claude' and not FAKE:
        res = None
        try:
            for line in open(d / 'log' / ('events%s.jsonl' % r['suffix']), errors='replace'):
                if '"type":"result"' in line or '"type": "result"' in line:
                    try:
                        res = json.loads(line)
                    except ValueError:
                        pass
        except OSError:
            pass
        if isinstance(res, dict):
            used = res.get('usage')
            extra['usage'] = dict(used if isinstance(used, dict) else {}, cost_usd=res.get('total_cost_usd'), turns=res.get('num_turns'))
            extra['is_error'] = bool(res.get('is_error'))
            try:
                if task.get('schema') and res.get('structured_output') is not None:
                    write_json(r['work'] / task.get('answer', 'answer.json'), res['structured_output'])
                (r['work'] / 'LAST_MESSAGE.txt').write_text(str(res.get('result') or ''))
            except OSError:
                pass
            if LIMIT.search(str(res.get('result') or '')) and res.get('is_error'):
                extra['limit_lines'] = extra.get('limit_lines', 0) + 1
            if res.get('is_error') and hold.refused(str(res.get('result') or '')):
                extra['refused'] = hold.refused(str(res.get('result') or ''))
    if extra.get('limit_lines'):
        alarm('limit-' + task['kind'], '%s session %s: %d lines that look like a usage limit' % (task['kind'], task['name'], extra['limit_lines']))
    if task['kind'] in hold.KINDS and (not FAKE or TEST_RETRY):
        extra['worked'] = hold.worked(task['kind'], d / 'log' / ('events%s.jsonl' % r['suffix']))
    return extra


def snap_out(d, n, work):
    """Before extra pass n: the modules and texts a session has delivered are copied to a place outside its sandbox."""
    src, dst, k = work / 'out', Path(d) / (work.name + '.snap%d' % n), 0
    try:
        dst.mkdir(exist_ok=True)
        for p in src.iterdir():
            if p.is_file() and not p.is_symlink() and p.suffix in ('.py', '.md', '.json') and p.stat().st_size < 2e6:
                (dst / p.name).write_bytes(p.read_bytes())
                k += 1
    except OSError as e:
        log('snapshot of', d, 'failed:', repr(e))
    return k


def restore_broken(d, n, work):
    """After extra pass n: a module that is gone or no longer compiles is put back as the pass before left it."""
    out, back = work / 'out', []
    try:
        previous = (Path(d) / (work.name + '.parent')).read_text()
        snap = Path(d) / (previous + '.snap%d' % n)
        mods = sorted(snap.glob('*.py'))
    except OSError:
        return back
    for p in mods:
        q = out / p.name
        try:
            compile(q.read_text(), q.name, 'exec')
        except Exception:                               # missing, truncated, not Python any more
            try:
                q.write_bytes(p.read_bytes())
                back.append(p.name)
            except OSError:
                pass
    return back


def blank_login(d):
    for name in ('auth.json', '.credentials.json'):
        p = Path(d) / 'home' / name
        try:
            if p.exists() and p.stat().st_size > 2:
                p.write_text('{}')
        except OSError:
            pass


def free(key, r):
    global n_cpu
    flow.close(r.get('proof'))
    for g in r['gpus']:
        on_gpu[g].discard(key)
        if r['task'].get('excl'):
            excl.discard(g)
    if not r['gpus']:
        n_cpu -= 1
    running.pop(key, None)


def reap():
    now = time.time()
    for key, r in list(running.items()):
        task = r['task']
        if r['proc'] is None:                           # waiting for its next try
            if (task['kind'] in hold.held(HPOOL) and not hold.lets(HPOOL, task, now)) or \
                    (task['kind'] == 'claude' and not FAKE and not login_covers(task, now)):     # (the login must cover what is left of the clock at every start)
                # its account is held meanwhile: no next try. A first pass goes back to the queue without a report;
                # a later pass is dropped and what the session has handed in stands
                if r.get('topup_next'):
                    finish(key, r, 0, dict(topup_skipped='sessions of this kind are held'))
                else:
                    send_back(key, r, now, 'its account is held')
                continue
            if now >= r['retry_at'] and not stopping and (FAKE or start_slot()):
                try:
                    launch(key, task, r['file'], r['gpus'], r['run'], tries=r['tries'] + 1,
                           topup=r.get('topups', 0) + (1 if r.get('topup_next') else 0))
                except Exception as e:                  # an extra pass that cannot start: what was delivered stands
                    finish(key, r, 0 if r.get('topup_next') else -1, dict(error=repr(e)))
            continue
        rc = r['proc'].poll()
        if rc is None:
            if r.get('proof') and flow.superseded(r):
                try:
                    os.killpg(r['proc'].pid, 15)
                except ProcessLookupError:
                    pass
            continue
        for f in r['fh']:
            f.close()
        extra = after_session(r) if task['kind'] != 'cmd' else {}
        if rc == 0 and extra.get('is_error'):
            rc = 1
        worked, streak = extra.pop('worked', None), None
        if worked is not None:
            # sessions of one kind that end, one after the other, without the model having done a single step: the
            # account does not work, whatever it says or does not say (hold.ended keeps the count over the whole pool)
            streak = hold.ended(HPOOL, task['kind'], rc == 0 or worked, ME, r['run'].name + '/' + task['name'])
            if rc != 0 and not extra.get('refused'):
                if streak:
                    extra['refused'] = streak
                elif not worked and task['kind'] in hold.held(HPOOL) and not hold.lets(HPOOL, task, now):
                    extra['refused'] = 'ended rc %s without a step of work while sessions of this kind are held' % rc
        if rc == 0 and task['kind'] != 'cmd':
            if task.get('round2_version'):
                r['handed'] = now
            records.event(r['run'], 'handin', task=task['name'], n=r.get('topups', 0) + 1, seconds=round(now - r['start']))
        if rc != 0 and extra.get('refused'):
            # the account refuses work (a spend cap, a usage limit): not a fault of the task. The whole pool holds
            # sessions of this kind, and the task goes back into the queue without a report; its clock stands still
            if hold.open_hold(HPOOL, task['kind'], extra['refused'], ME, auto='streak' if streak and extra['refused'] == streak else None):
                log('HOLD', task['kind'], 'sessions:', extra['refused'])
            records.event(r['run'], 'refused', task=task['name'], kind=task['kind'], node=ME, why=extra['refused'])
            if not r.get('topups'):
                send_back(key, r, now)
                continue
            # a later pass of a session that has handed in: what it handed in stands (below), nothing goes back
        more = (rc == 0 and task['kind'] != 'cmd' and task.get('topup') and (not FAKE or TEST_TOPUP) and not stopping
                and r.get('topups', 0) < int(task['topup']))
        if more:                                        # ... when it fits the time that is left, the session's own hand-in window kept free (passfit.py)
            r['window'] = passfit.window(r['work'], r['start'], now, first=not r.get('topups'))
            more, why = passfit.fits(task, r['window'], now)
            extra.update(dict(topup_skipped=why) if why else {})
        if more:
            # a session that stops early (Claude sessions tend to, "rather than risk the working state") gets the
            # rest of its time in a fresh pass
            r['passes'] = r.get('passes', []) + [dict(seconds=round(now - r['start']), usage=extra.get('usage'))]
            log('session', task['name'], 'stopped %.0f min early: top-up pass %d' % ((task['deadline'] - now) / 60, r.get('topups', 0) + 1))
            if r.get('topups'):
                back = restore_broken(task['dir'], r['topups'], r['work'])
                if back:
                    log('session', task['name'], 'pass', r['topups'], 'left modules that do not compile: put back', back)
            snap_out(task['dir'], r.get('topups', 0) + 1, r['work'])
            r['proc'], r['retry_at'], r['topup_next'] = None, now, True
            continue
        if r.get('topups'):
            back = restore_broken(task['dir'], r['topups'], r['work'])
            if back:
                extra['restored'] = back
                log('session', task['name'], 'pass', r['topups'], 'left modules that do not compile: put back', back)
            if rc != 0:                                 # what the first pass delivered stands
                if r['previous'] is not None:
                    r['work'] = r['previous']
                extra.pop('is_error', None)
                extra['topup_rc'], rc = rc, 0
            extra['passes'] = r.get('passes', []) + [dict(seconds=round(now - r['start']), usage=extra.get('usage'))]
        quick = now - r['start'] < 120 and task['kind'] != 'cmd' and (not FAKE or TEST_RETRY) and not r.get('topups')
        if rc != 0 and quick and r['tries'] < 2 and task['hard'] - now > 240 and not stopping:
            wait = int(random.uniform(15, 45) if r['tries'] == 0 else random.uniform(60, 150))   # spread out: failures come in waves
            log('session', task['name'], 'ended rc', rc, 'after %.0f s: next try in %d s' % (now - r['start'], wait))
            records.event(r['run'], 'retry', task=task['name'], rc=rc, seconds=round(now - r['start']), wait=wait)
            r['proc'], r['retry_at'] = None, now + wait
            continue
        finish(key, r, rc, extra)


def send_back(key, r, now, why='refused by the account'):
    """A session that its account did not take goes back into the queue without a report, with the time it has
    left, however little: the refusal took none of it."""
    task = r['task']
    back = {k: v for k, v in task.items() if k != 'restamp'}
    sh = hold.shift(HPOOL, task['kind'], hold.born(task), run=r['run'])      # the part of the hold it has sat through already
    if sh > float(back.get('shifted') or 0) and back.get('hard'):
        dt = sh - float(back.get('shifted') or 0)
        back.update(deadline=back['deadline'] + dt, hard=back['hard'] + dt, shifted=sh)
    with owned_claim(r) as owned:
        if owned:
            requeue(r['run'], back, r['file'].partition('@')[0], why, again=now - r['first'] >= 120, need=20)
            (r['run'] / 'q/run' / r['file']).unlink(missing_ok=True)
    free(key, r)


@contextmanager
def owned_claim(r):
    # Serialize orphan takeover on the claim and scheduler timeout on the stable journal.
    claim = r['run'] / 'q/run' / r['file']
    with ExitStack() as handles:
        try:
            handle = handles.enter_context(claim.open())
            fcntl.flock(handle, fcntl.LOCK_EX)
            current = os.fstat(handle.fileno())
            task = r['task']
            journal = handles.enter_context((r['run'] / 'tasks' / (task['name'] + '.json')).open())
            fcntl.flock(journal, fcntl.LOCK_EX)
            scheduling = {'attempt', 'deadline', 'hard', 'shifted', 'restamp'}
            ok = (os.path.samestat(current, claim.stat())
                  and os.path.samestat(current, r.get('claim_stat', current))
                  and json.load(handle) == task
                  and all(task.get(k) == v for k, v in json.load(journal).items() if k not in scheduling)
                  and not (r['run'] / 'q/done' / (task['name'] + '.json')).exists())
        except (OSError, ValueError, AttributeError):
            ok = False
        yield ok


def finish(key, r, rc, extra):
    with owned_claim(r) as owned:
        if owned:
            publish(key, r, rc, extra)
            return
    log('discarding superseded attempt', key)
    free(key, r)


def publish(key, r, rc, extra):
    task = r['task']
    release.verify_task(r['run'], task)
    rec = dict(name=task['name'], question=task['question'], node=ME, gpus=r['gpus'], rc=rc, start=r['first'], end=time.time(), kind=task['kind'],
               tries=r['tries'] + 1, attempt=int(task.get('attempt', 0)), **extra)
    if task.get('round2_version'):                # the clock at the node, including any holds before it started
        rec['deadline'] = task['hard'] if task.get('nolimit') else task['deadline']
        if rc == 0:
            rec['handed'] = r.get('handed', rec['end'])
    work = r['work']
    if rc and r.get('proof') and task.get('against'):
        review = read_json(r['proof'] / 'workers/review.json') or {}
        if review.get('question') == task['question'] and review.get('refused'):
            rec['refused'] = review['refused']
            if review.get('look'):
                rec['early_look'] = review['look']
    if rc == 0 and not extra.get('is_error'):
        if task['kind'] == 'cmd' and (work / 'out/check').is_dir():
            rec['proof_files'] = release.proof_files(work / 'out')
        if (task['kind'] == 'cmd' and task['name'].startswith('pilot_probe_') and
                (read_json(work.parent / 'inputs/spec.json') or {}).get('bind_probe')):
            # A post-fix probe can veto the chosen version. Its output is outside out/check.
            probe = work / 'out/probe/probe.json'
            rec['probe_sha256'] = release.file_id(probe) if probe.is_file() else None
        if task['kind'] == 'cmd' and (task['name'].startswith('time_') or task['name'] in ('qc_early', 'qc_again', 'qc_scene2') or
                                      (task['name'] == 'qc_scene' and (work / 'frame_manifest.json').is_file())):
            rec['qc_files'] = release.folder(work / 'out')
        rec['generation'] = work.name
        link = work.with_suffix('.link')
        link.symlink_to(work.name)
        os.replace(link, work.parent / 'work')
    else:                                               # nothing of a failed attempt is published: its record says where it worked and what stopped it
        rec.update(failure.record(work, rc, task))
    try:
        write_json(Path(task['dir']) / 'log' / 'exit.json', rec)
    except OSError:
        pass
    blank_login(task['dir'])
    write_json(r['run'] / 'q' / 'done' / (task['name'] + '.json'), rec)
    try:
        os.unlink(r['run'] / 'q' / 'run' / r['file'])
    except OSError:
        pass
    free(key, r)
    log('end', r['run'].name + '/' + task['name'], 'rc', rc, 'after %.1f min' % ((rec['end'] - rec['start']) / 60))
    records.event(r['run'], 'end', task=task['name'], kind=task['kind'], node=ME, rc=rc, seconds=round(rec['end'] - rec['start']), tries=rec['tries'],
                  attempt=rec['attempt'])


def requeue(run, task, fname_base, why, again=True, need=None):
    """Put a task that was running here (or on a node that is gone) back into the queue, or report it lost when too
    little of its time is left to be of use. again=False: it had not really begun, the next start is a first start.
    need: seconds that must be left (default: what the task asks for, else 45 for a code task and 240 for a session)."""
    q = run / 'q'
    left = task['deadline'] - time.time()
    need = need or float(task.get('min_left', 0)) or (45 if task['kind'] == 'cmd' else 240)
    if left < need:
        write_json(q / 'done' / (task['name'] + '.json'), dict(name=task['name'], question=task['question'], node=ME, gpus=[], rc=-15, lost=True, start=None,
                                                               end=time.time(), kind=task['kind'], error=why + '; too little time left to restart'))
        log('lost', task['name'], why)
        records.event(run, 'end', task=task['name'], kind=task['kind'], node=ME, rc=-15, lost=True, why=why)
        return False
    task = dict(task, attempt=int(task.get('attempt', 0)) + (1 if again else 0))
    tmp = q / ('.' + fname_base + '.' + ME)
    tmp.write_text(json.dumps(task))
    os.replace(tmp, q / 'todo' / fname_base)
    log('requeued', task['name'], why, 'attempt', task['attempt'] + 1)
    records.event(run, 'requeue', task=task['name'], kind=task['kind'], node=ME, why=why, attempt=task['attempt'])
    return True


def orphans():
    """Tasks held by nodes whose heartbeat has stopped go back to the queue."""
    now = time.time()
    for run in runs():
        q = run / 'q'
        try:
            names = os.listdir(q / 'run')
        except OSError:
            continue
        for fn in names:
            base, _, owner = fn.partition('@')
            if not owner or owner == ME or fn.startswith('.'):
                continue
            hb = read_json(q / 'agents' / (owner + '.json'))
            try:
                age = now - (q / 'run' / fn).stat().st_mtime
            except OSError:
                continue
            if age < DEAD_AFTER or (hb and now - hb.get('t', 0) < DEAD_AFTER):
                continue
            mine = q / 'run' / ('.take.%s.%s' % (ME, base))
            try:
                claim = q / 'run' / fn
                with claim.open() as handle:
                    fcntl.flock(handle, fcntl.LOCK_EX)
                    if not os.path.samestat(os.fstat(handle.fileno()), claim.stat()):
                        continue
                    os.rename(claim, mine)
            except OSError:
                continue
            task = read_json(mine)
            if task:
                with owned_claim(dict(run=run, task=task, file=mine.name)) as owned:
                    if owned:
                        requeue(run, task, base, 'node %s stopped answering' % owner)
            try:
                os.unlink(mine)
            except OSError:
                pass


START_GAP = float(os.environ.get('PILOT_START_GAP', '0.7'))   # seconds between session starts, over every pool that shares the slots
hurry = False


def start_slot():
    """Session starts are spaced over the whole pool, and over every pool of the same account when PILOT_STARTS
    names their common folder (hold.starts_dir): a burst of three starts a second lost half of the sessions to
    an error of the service ("Failed to load cloud config bundle"); under 1.6 a second none failed. Each START_GAP
    seconds are one slot, taken by creating its file exclusively. (The first version compared the modification time
    of one stamp file: the shared file system keeps whole seconds, so in the last third of every second every start
    was let through, 23 a second at the worst.)"""
    d = hold.starts_dir(POOL)
    n = int(time.time() / START_GAP)
    try:
        d.mkdir(exist_ok=True)
        os.close(os.open(d / ('a%d' % n), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        return False
    except OSError:
        return True
    for k in range(n - 170, n - 160):               # forget slots of two minutes ago
        try:
            os.unlink(d / ('a%d' % k))
        except OSError:
            pass
    return True


_soon = [0.0, False]


def farm_soon():
    """True while some run of the pool has frames to render or says it will have within 25 minutes. Then new sessions
    go together on GPUs that hold sessions already (measured: three sessions keep a GPU busy 10 to 25 % of the time)
    and the other GPUs stay whole for frames."""
    now = time.time()
    if now - _soon[0] < 10:
        return _soon[1]
    res = False
    for run in runs():
        try:
            f = run / 'farm'
            if ended(run) or (f / 'closed').exists():
                continue
            fc = None if (f / 'open').exists() else read_json(run / 'farm_forecast.json')
            if (f / 'open').exists() or (fc and float(fc.get('at', 0)) - now < 1500):
                res = True
                break
        except (OSError, ValueError, TypeError):
            pass
    _soon[:] = [now, res]
    return res


_due = [0.0, False]


def farm_due(now):
    """True while a run of the pool that has not ended and waits for nobody says that its farm opens within FARM_STAY
    minutes, or should have opened no more than FARM_OVERDUE minutes ago, and no account refuses work. The supply
    orders frames-only nodes ahead of a farm by the time the queue took lately; such a node waits for the farm instead
    of leaving for want of work, and a node that has finished one farm stays for the next if that one is as near."""
    if now - _due[0] < 10:
        return _due[1]
    res = False
    try:
        if not hold.held(HPOOL):
            for run in runs():
                f = run / 'farm'
                if ended(run) or (f / 'open').exists() or (f / 'closed').exists():
                    continue
                fc = read_json(run / 'farm_forecast.json')
                if isinstance(fc, dict) and -FARM_OVERDUE * 60 < float(fc.get('at', 0)) - now < FARM_STAY * 60:
                    res = True
                    break
    except (OSError, ValueError, TypeError):
        pass
    _due[:] = [now, res]
    return res


def pick(task, age):
    """The GPUs for a task that has waited `age` seconds, or None when this node should not take it (yet)."""
    need = int(task.get('ngpu', 1))
    if task.get('kind') != 'cmd' and need == 1 and not task.get('excl') and PACK > 1 and (PACK_ALWAYS or farm_soon()):
        shared = [g for g in GPUS if 0 < load(g) < min(PACK, MAXPG)]
        if shared:
            return [max(shared, key=lambda g: (load(g), -g))]
        if age < 6:
            return None                            # a node with room on a GPU that holds sessions takes it first
    order = sorted(GPUS, key=lambda g: (load(g), g))[:need]
    if len(order) < need or load(order[-1]) >= MAXPG:
        return None
    if task.get('excl') and load(order[-1]) > 0 and age < 90:
        return None                                # wants a GPU of its own; after 90 s it takes the emptiest one
    if load(order[-1]) > 0 and age < 4 * load(order[-1]):
        return None                                # leave it a moment for a node that has an emptier GPU
    return order


def claim():
    global n_cpu, hurry
    hurry = False
    if stopping or time.time() > T_END:
        return
    now = time.time()
    for run in runs():
        q = run / 'q'
        if ended(run):
            continue
        try:
            names = sorted(os.listdir(q / 'todo'))
        except OSError:
            continue
        for fn in names:
            if not fn.endswith('.json') or fn.startswith('.'):
                continue
            src = q / 'todo' / fn
            try:
                age = now - src.stat().st_mtime
                task = json.loads(src.read_text())
            except (OSError, ValueError):
                continue
            if FARM_ONLY and task.get('kind') != 'cmd':
                continue                           # a node that may be preempted takes renders only: frames and code tasks
            task = hold.claim_clock(HPOOL, task, run, now)     # the time a hold or a wait took is added; a clock that starts at the claim starts
            if task.get('kind') in hold.KINDS and task['kind'] in hold.held(HPOOL) and not hold.lets(HPOOL, task, now):
                continue                           # its account refuses work: it waits, and its clock stands still
            if task.get('hard', 0) > T_END + 60:
                continue                           # this node ends before the task may: leave it to another node
            if (not task.get('restamp') or task.get('shifted')) and task.get('hard') and task['hard'] <= now:
                continue                           # its time is over: the scheduler reports it lost
            if task['kind'] == 'claude' and (n_claude() >= MAXCLAUDE or now < claude_wait[0]):
                continue
            if task['kind'] == 'claude' and not FAKE and not login_covers(task, now):
                continue                           # the login ends before this session would: it waits for the renewed login
            need = int(task.get('ngpu', 1)) if fn.startswith('g_') else 0
            mine = []
            if need:
                mine = pick(task, age)
                if mine is None:
                    continue
            elif n_cpu >= MAXCPU:
                continue
            elif GPUS and age < 8 and not FAKE:
                continue                           # a node without GPUs should take it first
            if task['kind'] != 'cmd' and not FAKE and not start_slot():
                hurry = True                       # a session start is due a moment later: look again soon
                continue
            dst = q / 'run' / ('%s@%s' % (fn, ME))
            try:
                os.rename(src, dst)
            except OSError:
                continue                           # another agent took it
            os.utime(dst)
            if (q / 'done' / (task['name'] + '.json')).exists():      # reported already (its node went before it could tidy up)
                try:
                    os.unlink(dst)
                except OSError:
                    pass
                continue
            if task.pop('restamp', None):
                try:
                    write_json(dst, task)          # the scheduler reads the deadline that counts from here
                except OSError:
                    pass
            if not need:
                n_cpu += 1
            key = (str(run), task['name'])
            try:
                identity = dst.stat()
            except OSError:
                identity = None
            try:
                if identity is None:
                    raise FileNotFoundError(dst)
                launch(key, task, dst.name, mine, run)
            except Exception as e:
                log('launch failed', task.get('name'), repr(e))
                # A start failure is also a terminal writer. Check ownership even for login deferral.
                transient = 'claude login' in repr(e) and task['hard'] - now > 300
                if transient:
                    claude_wait[0] = now + 60
                    alarm('claude-login', 'Claude sessions wait: ' + repr(e)[-160:], every=300)
                if identity is not None:
                    with owned_claim(dict(run=run, task=task, file=dst.name, claim_stat=identity)) as owned:
                        if owned and transient:
                            os.rename(dst, src)
                        elif owned:
                            write_json(q / 'done' / (task['name'] + '.json'),
                                       dict(name=task['name'], question=task['question'], node=ME, gpus=mine,
                                            rc=-1, start=now, end=time.time(), kind=task.get('kind'), error=repr(e)))
                            dst.unlink(missing_ok=True)
                for g in mine:
                    on_gpu[g].discard(key)
                    excl.discard(g)
                if not need:
                    n_cpu -= 1


farm_queues = {}                                       # the queue of each farm this node has looked at (it keeps the prices it has read)


def farm_with_work():
    for run in runs():
        if not ended(run):
            free_gpus = [g for g in GPUS if g not in workers and g not in rejected and not on_gpu[g]]
            proof = flow.ready(run, T_END, lambda f: any(fails.get((f, g), 0) < 3 for g in free_gpus))
            if proof:
                return proof
    for run in runs():
        if ended(run):
            continue
        farm = run / 'farm'
        try:
            if (farm / 'open').exists() and not (farm / 'closed').exists():
                queue = farm_queues.setdefault(farm, fq.Queue(farm, 'node-' + ME))
                # a worker is started only for a chunk that it can take: one that fits the time this node has left,
                # by the rule the worker itself claims by (farmfit.py). Frames that wait here without fitting: the next farm
                if queue.takeable(T_END):
                    return farm
                # nothing here for this node, and chunks still claimed by workers that died together (their node was
                # killed): nobody else returns them, so a node that looks for work does (a look every half minute)
                if time.time() - getattr(queue, 'swept', 0) > fq.DEAD_AFTER / 3 and os.listdir(farm / 'claimed'):
                    queue.swept = time.time()
                    if queue.requeue_dead() and queue.takeable(T_END):
                        return farm
        except (OSError, ValueError):
            pass
    for run in runs():
        if not ended(run):
            farm = ahead.ready(run, T_END)
            if farm:
                return farm
    return None


LAST_SESSION_STAGE = dict(runnames.LAST_SESSION_STAGE)   # other programs: until the farm opens


def sessions_to_come():
    """True while some run of the pool may still need GPUs for sessions: a scene until its farm opens, a film driver
    until its opening session is done, a comparison never."""
    for run in runs():
        if ended(run):
            continue
        try:
            script = json.loads((run / 'sched.json').read_text()).get('script', 'sched.py')
        except (OSError, ValueError):
            script = 'sched.py'
        if script in LAST_SESSION_STAGE:
            last = LAST_SESSION_STAGE[script]
            if last and not (run / 'stage' / (last + '.json')).exists():
                return True
        elif not (run / 'farm' / 'open').exists():
            return True
    return False


def farm_workers():
    now = time.time()
    for g, w in list(workers.items()):
        rc = w['proc'].poll()
        if rc is None:
            try:
                farm = w['farm']
                if ((farm.name.startswith('proof-') and not flow.active(farm))
                        or (farm.name.startswith('ahead-') and not ahead.active(farm))):
                    os.killpg(w['proc'].pid, 15)       # no more work here, even if still opening the file
                else:
                    (w['farm'] / 'workers' / (w['wid'] + '.hb')).touch()
            except OSError:
                pass
            continue
        w['log'].close()
        try:
            os.unlink(w['farm'] / 'workers' / (w['wid'] + '.hb'))
        except OSError:
            pass
        del workers[g]
        log('farm worker on GPU', g, 'ended rc', rc)
        if w['farm'].name.startswith(('proof-', 'ahead-')):
            if rc and rc != -15:
                key = w['farm'], g
                fails[key] = fails.get(key, 0) + 1
            continue                                  # failures on private queues belong to that attempt alone
        if rc == 3:
            rejected.add(g)
        elif rc not in (0, 75):
            fails[g] = fails.get(g, 0) + 1
            if fails[g] >= 3:
                rejected.add(g)
    if stopping or now > T_END - 120:
        return
    farm = farm_with_work()
    if farm is None:
        return
    if FARM_ONLY or not sessions_to_come():
        keep = 0                                     # (a render-only node takes code tasks on the GPUs that have no worker yet)
    elif PACK > 1:                                   # three GPUs in eight stay with the sessions (those in use count)
        keep = max(0, max(1, 3 * len(GPUS) // 8) - sum(1 for g in GPUS if on_gpu[g])) if len(GPUS) >= 4 else 0
    else:
        keep = min(RESERVE, len(GPUS) // 4)          # a small node keeps none back
    empty = [g for g in GPUS if g not in workers and g not in rejected and not on_gpu[g]]
    proof = farm.name.startswith('proof-')
    writable = farm / 'queue' if proof else farm
    count = max(0, len(empty) - keep)
    early = farm.name.startswith('ahead-')
    if proof or early:
        empty = [g for g in empty if fails.get((farm, g), 0) < 3]
        count = min(count, flow.slots(farm, T_END) if proof else len(list((farm / 'todo').glob('*.json'))))
    for g in empty[:count]:
        wid = '%sg%d' % (os.environ.get('PILOT_NODE_NAME') or JOB, g)
        if proof:
            wid += '-%d' % time.time_ns()     # a new heartbeat must never revive the previous Blender's ready marker
        (farm / 'workers' / (wid + '.hb')).touch()
        lf = open(farm / 'logs' / ('%s.log' % wid), 'a')
        ev = records.path(farm.parent)                  # the film's event file: the one thing outside the farm a worker may write
        # The worker's programs read the site file as they are loaded (pworker.py -> ahead -> lib). Its environment is
        # cleared, so it is told the file this node goes by; a file under /tmp is shown to it past the empty /tmp.
        sf = str(SITE.path.resolve())
        cmd = [BW, '--ro-bind', '/', '/', '--dev-bind', '/dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
               '--tmpfs', '/var/tmp', '--bind', str(writable), str(writable), '--bind', NV, NV] + (['--bind', str(ev), str(ev)] if ev.exists() else []) + (
               ['--ro-bind', sf, sf] if sf.startswith(('/tmp/', '/var/tmp/')) else []) + [
               '--dir', '/tmp/home',
               '--unshare-pid', '--unshare-ipc', '--die-with-parent', '--clearenv', '--setenv', 'C2V_SITE', sf,
               '--setenv', 'HOME', '/tmp/home', '--setenv', 'USER', siteconf.USER, '--setenv', 'LANG', 'C.UTF-8',
               '--setenv', 'TERM', 'dumb', '--setenv', 'PATH', BL + ':/usr/local/bin:/usr/bin:/bin',
               '--setenv', 'TMPDIR', '/tmp', '--setenv', 'CUDA_CACHE_PATH', NV + '/ComputeCache',
               '--setenv', 'CUDA_VISIBLE_DEVICES', str(g), '--setenv', 'SLURM_JOB_ID', JOB,
               '--setenv', 'PYTHONDONTWRITEBYTECODE', '1', '--setenv', 'PYTHONUNBUFFERED', '1',
               '--setenv', 'OMP_NUM_THREADS', '8', '--setenv', 'OPENBLAS_NUM_THREADS', '1',
               'blender', '-b', '--factory-startup', '-t', '8' if proof or early else '12', '--python-exit-code', '1',
               '-P', str(c2vtree.find('pworker.py')), '--', '--farm', str(farm), '--wid', wid, '--deadline', str(T_END)]
        workers[g] = dict(proc=subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT,
                                                start_new_session=True), wid=wid, log=lf, farm=farm)
        log('farm worker', wid, 'started for', farm.parent.name)


def heartbeat():
    global home_free
    now = time.time()
    try:
        st = os.statvfs(SITE.home)
        home_free = st.f_bavail * st.f_frsize / 1e9
        if home_free < HOME_MIN:
            alarm('home', 'home has only %.2f GB free' % home_free)
    except OSError:
        home_free = None
    rec = dict(t=now, gpus=len(GPUS), sessions={str(g): sorted(k[1] for k in on_gpu[g]) for g in GPUS}, cpu=n_cpu,
               workers=sorted(str(g) for g in workers), end=T_END, farm_only=FARM_ONLY, home_free_gb=home_free, maxpg=MAXPG,
               claude=n_claude(), max_claude=MAXCLAUDE)
    for run in runs():
        try:
            (run / 'q' / 'agents').mkdir(parents=True, exist_ok=True)
            write_json(run / 'q' / 'agents' / (ME + '.json'), rec)
        except OSError:
            pass
    try:
        (POOL / 'nodes').mkdir(exist_ok=True)
        write_json(POOL / 'nodes' / (ME + '.json'), rec)
    except OSError:
        pass


sampler = records.ProcSampler(POOL / 'usage' / 'procs' / (ME + '.csv'))      # (its own folder: poolreport.py reads usage/*.csv)


def minute():
    """Once a minute, for the record: the farm workers this node has alive for each run, and the GPU use of every
    process, attributed to the session or farm worker it belongs to. No scheduler request, one small append each."""
    per = {}
    for w in workers.values():
        per[w['farm']] = per.get(w['farm'], 0) + 1
    for farm, n in per.items():
        records.event(farm.parent, 'workers', node=ME, n=n)
    if GPUS:
        roots = {r['proc'].pid: '%s/%s' % (r['run'].name, r['task']['name']) for r in running.values() if r['proc'] is not None}
        roots.update({w['proc'].pid: '%s/farm:%s' % (w['farm'].parent.name, w['wid']) for w in workers.values()})
        sampler.tick(roots)


def other_host(now):
    """Another node without GPUs that is alive and can take over the schedulers this node hosts."""
    try:
        for p in (POOL / 'nodes').glob('*.json'):
            n = read_json(p) or {}
            if p.stem != ME and not n.get('gpus') and not n.get('farm_only') and now - n.get('t', 0) < 30 and n.get('end', 0) - now > 900:
                return True
    except OSError:
        pass
    return False


def gives_back(now, last_work):
    """True when this node should leave and give its GPUs back to the cluster: an account refuses work (a hold that
    is not about a login that ends soon), the node has had no session, code task or farm worker for HOLD_IDLE
    minutes, and the schedulers it hosts, if any, have a node without GPUs to move to. The supply orders GPUs again
    when the hold is over and work waits."""
    return bool(GPUS and HOLD_IDLE > 0 and not running and not workers and now - last_work > HOLD_IDLE * 60
                and hold.refusing(HPOOL) and (not scheds or other_host(now)))


_spare = dict(at=0.0, since=None, why='not looked at yet', grace=None, said=0.0)


def spare(now, last_busy, worked):
    """The seconds for which nothing has been left for this node, once that is longer than the pool's short grace
    (idle.py: config idle_grace_s), else None. Only a node with GPUs that hosts no scheduler and runs no task and no
    farm worker is asked. The pool is looked at every ten seconds, and once more at the moment of leaving: this
    loop claims nothing between that look and the end, so no task is taken and dropped."""
    if not GPUS or running or workers or scheds:
        return None
    fresh = False
    if now - _spare['at'] >= 10:
        fresh = True
        v = leave.view(HPOOL, now, leave.listed(POOL))
        why, g = leave.keep(v, FARM_ONLY, FARM_STAY * 60, worked), leave.grace(v)
        if why and g is not None and why != _spare['why'] and now - _spare['said'] > 60:
            _spare['said'] = now
            log('without work, and it stays:', why)
        _spare.update(at=now, why=why, grace=g, since=None if why or g is None else (_spare['since'] or now))
    if _spare['since'] is None or _spare['grace'] is None:
        return None
    quiet = now - max(_spare['since'], last_busy)
    if quiet <= _spare['grace']:
        return None
    if not fresh:                                    # the last look before leaving
        _spare['at'] = 0.0
        return spare(now, last_busy, worked)
    return quiet


def stop_now(signum, frame):
    global stopping
    if not stopping:
        stopping = True
        log('signal', signum, ': stopping, running tasks go back to the queue')


signal.signal(signal.SIGTERM, stop_now)
signal.signal(signal.SIGINT, stop_now)
for run in runs():
    for d in ('todo', 'run', 'done', 'agents'):
        (run / 'q' / d).mkdir(parents=True, exist_ok=True)
(POOL / 'usage' / 'procs').mkdir(parents=True, exist_ok=True)
smi = None
if GPUS:
    smi = subprocess.Popen(['stdbuf', '-oL', 'nvidia-smi', '--query-gpu=timestamp,index,utilization.gpu,memory.used',
                            '--format=csv,noheader', '-l', '10'], stdout=open(POOL / 'usage' / (ME + '.csv'), 'w'),
                           stderr=subprocess.DEVNULL)
log('agent', ME, 'GPUs', GPUS, 'until', time.strftime('%H:%M:%S', time.localtime(T_END)), 'fake' if FAKE else '',
    'farm only' if FARM_ONLY else '', 'max per GPU', MAXPG, 'runs', [r.name for r in runs()])
last = last_orphans = last_minute = 0
last_busy, had_work = time.time(), False
last_work = time.time()                             # the last moment this node had a session, a code task or a farm worker
host()
try:
    while not stopping:
        poll_runs = runs()
        reap()
        claim()
        farm_workers()
        now = time.time()
        if now - last > 5:
            last = now
            heartbeat()
        if now - last_minute > 60:
            last_minute = now
            minute()
        if now - last_orphans > 20:
            last_orphans = now
            orphans()
            host()
            if not FAKE:                            # the Claude login: warn once before it ends, lift its hold when it is renewed
                hold.login_watch(HPOOL, ME, live=any(not ended(r) for r in poll_runs))
        rs = runs()
        idle = not running and not workers and not scheds
        if not idle:
            last_busy = now
        if running or workers:
            last_work = now
        if FARM_ONLY and idle and now - last_busy > (360 if had_work else 1500) and not farm_due(now):
            log('frames-only node without work for %d s: leaving' % (now - last_busy))
            break
        quiet = spare(now, last_busy, had_work)
        if quiet:
            log('nothing is left for this node in the pool and nothing is due before another node could be had (%d s without work, grace %d s): it gives its %d GPUs back' % (
                quiet, _spare['grace'], len(GPUS)))
            records.pool_event(HPOOL, 'node', what='gave its GPUs back: nothing left for it', node=ME, gpus=len(GPUS), idle_s=round(quiet), farm_only=FARM_ONLY)
            break
        if gives_back(now, last_work):
            log('a hold is open on %s sessions and this node has had no work for %d min: it gives its %d GPUs back' % (
                ', '.join(sorted(hold.refusing(HPOOL))), (now - last_work) / 60, len(GPUS)))
            records.pool_event(HPOOL, 'node', what='gave its GPUs back during a hold', node=ME, gpus=len(GPUS), idle_min=round((now - last_work) / 60))
            break
        had_work = had_work or bool(workers) or bool(running)
        if idle and ((rs and all(ended(r) for r in rs)) or (POOL / 'stop.flag').exists() or now > T_END):
            break
        if now > T_END + 60:
            break
        poll_runs = None
        time.sleep(0.25 if hurry else 1)
finally:
    poll_runs = None
    if smi:
        smi.terminate()
    sampler.stop()
    for key, r in list(running.items()):
        if r['proc'] is not None:
            try:
                os.killpg(r['proc'].pid, 15)
            except OSError:
                pass
    time.sleep(2 if running else 0)
    for key, r in list(running.items()):
        flow.close(r.get('proof'))
        for f in r['fh']:
            try:
                f.close()
            except OSError:
                pass
        base = r['file'].partition('@')[0]
        with owned_claim(r) as owned:
            if owned:
                requeue(r['run'], r['task'], base, 'node %s stopped' % ME)
                (r['run'] / 'q/run' / r['file']).unlink(missing_ok=True)
    for w in workers.values():
        try:
            os.killpg(w['proc'].pid, 15)
        except OSError:
            pass
    for run, p in scheds.items():                      # the schedulers hosted here: another node takes them over at once
        try:
            os.killpg(p.pid, 15)
            hb = Path(run) / 'lease' / 'hb'
            if hb.exists() and not ended(Path(run)):
                os.replace(hb, Path(run) / 'lease' / 'hb.gone')
            log('scheduler of', Path(run).name, 'stopped with this node')
        except OSError:
            pass
    for run in runs():
        try:
            os.unlink(run / 'q' / 'agents' / (ME + '.json'))
        except OSError:
            pass
    try:
        os.unlink(POOL / 'nodes' / (ME + '.json'))
    except OSError:
        pass
    log('agent', ME, 'ends')
